import os
import time
from datetime import date, timedelta
import threading
import mysql.connector
from mysql.connector import pooling, errors as mysql_errors
from mysql.connector.optionfiles import read_option_files
from fastapi import FastAPI, HTTPException, Header, Depends, Query
import csv, io
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

app = FastAPI(title="RBA Ops Dashboard API")


# ---------- security ----------
API_KEY = os.environ.get("RBA_API_KEY")

def require_key(x_api_key: str | None = Header(default=None)):
    if not API_KEY or x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


# ---------- helpers ----------
POOL_SIZE = int(os.environ.get("DB_POOL_SIZE", 10))
_pool = None
_pool_lock = threading.Lock()

# Without these, a dropped database connection blocks a worker thread forever.
# Once every worker is stuck, even /health stops answering and Render shows 502.
DB_TIMEOUTS = dict(connection_timeout=10, read_timeout=30, write_timeout=30)

def _db_config():
    """Same settings as before: env vars on Render, ~/.my.cnf locally and in CI."""
    if os.environ.get("DB_HOST"):
        cfg = dict(
            host=os.environ["DB_HOST"],
            port=int(os.environ.get("DB_PORT", 3306)),
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            database=os.environ["DB_NAME"],
        )
    else:
        cfg = read_option_files(option_files=os.path.expanduser("~/.my.cnf"))
    return {**cfg, **DB_TIMEOUTS}

def _get_pool():
    """Create the pool once, the first time it's needed (thread-safe)."""
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = pooling.MySQLConnectionPool(
                    pool_name="rba_pool",
                    pool_size=POOL_SIZE,
                    pool_reset_session=True,
                    **_db_config(),
                )
    return _pool

def get_conn():
    """Borrow a connection from the pool. conn.close() gives it back."""
    try:
        conn = _get_pool().get_connection()
    except mysql_errors.PoolError:
        # all pooled connections are busy: use a one-off connection instead
        return mysql.connector.connect(**_db_config())
    # the database may have closed an idle pooled connection: reconnect it if so
    try:
        conn.ping(reconnect=True, attempts=2, delay=1)
    except mysql.connector.Error:
        conn.close()   # give it back to the pool before failing
        raise
    return conn

def run_query(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()   # always give the connection back, even when the query fails

def date_filter(start, end, col="o.created_at"):
    """Extra SQL + params for an optional date range. Both dates are inclusive.
    No dates -> empty string, so the query is unchanged."""
    if start and end and start > end:
        raise HTTPException(status_code=400, detail="start must be on or before end")
    sql, params = "", []
    if start:
        sql += f" AND {col} >= %s"
        params.append(start)
    if end:
        sql += f" AND {col} < %s"          # < next day, so the whole end day counts
        params.append(end + timedelta(days=1))
    return sql, tuple(params)


# ---------- request shapes ----------
class OrderLine(BaseModel):
    item_id: int
    quantity: int = Field(gt=0)

class NewOrder(BaseModel):
    store_id: int
    channel: str
    items: list[OrderLine]


# ---------- endpoints ----------
@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/reports/channels")
def revenue_by_channel(start: date | None = None, end: date | None = None):
    df, dp = date_filter(start, end)
    sql = f"""
        SELECT o.channel, COUNT(DISTINCT o.order_id) AS orders,
               SUM(oi.quantity * oi.unit_price) AS revenue
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status <> 'CANCELLED'{df}
        GROUP BY o.channel
        ORDER BY revenue DESC
    """
    return run_query(sql, dp)

@app.get("/reports/hours")
def busiest_hours(store_id: int | None = None, start: date | None = None, end: date | None = None):
    df, dp = date_filter(start, end, col="created_at")
    sql = f"""
        SELECT HOUR(created_at) AS hour, COUNT(*) AS orders
        FROM orders
        WHERE status <> 'CANCELLED'
          AND (%s IS NULL OR store_id = %s){df}
        GROUP BY HOUR(created_at)
        ORDER BY hour
    """
    return run_query(sql, (store_id, store_id, *dp))

@app.get("/reports/stores")
def store_ranking(start: date | None = None, end: date | None = None):
    df, dp = date_filter(start, end)
    sql = f"""
        SELECT s.name AS store,
               SUM(oi.quantity * oi.unit_price) AS revenue,
               RANK() OVER (ORDER BY SUM(oi.quantity * oi.unit_price) DESC) AS store_rank
        FROM orders o
        JOIN stores s       ON s.store_id = o.store_id
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status <> 'CANCELLED'{df}
        GROUP BY s.name
    """
    return run_query(sql, dp)

@app.post("/orders", status_code=201, dependencies=[Depends(require_key)])
def create_order(order: NewOrder):
    conn = get_conn()
    cur = conn.cursor()
    try:
        conn.start_transaction()
        cur.execute(
            "INSERT INTO orders (store_id, channel) VALUES (%s, %s)",
            (order.store_id, order.channel),
        )
        order_id = cur.lastrowid
        for line in order.items:
            cur.execute(
                """INSERT INTO order_items (order_id, item_id, quantity, unit_price)
                   SELECT %s, item_id, %s, item_price
                   FROM menu_items WHERE item_id = %s""",
                (order_id, line.quantity, line.item_id),
            )
            if cur.rowcount == 0:
                raise ValueError(f"Item {line.item_id} is not on the menu")
        conn.commit()
        return {"order_id": order_id}
    except (mysql.connector.Error, ValueError) as e:
        conn.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        cur.close()
        conn.close()


# ---------- dashboard page ----------
@app.get("/")
def dashboard():
    return FileResponse("static/index.html")


# ---------- top-selling items ----------
@app.get("/reports/top-items")
def top_items(limit: int = Query(10, ge=1, le=50), start: date | None = None, end: date | None = None):
    df, dp = date_filter(start, end)
    sql = f"""
        SELECT m.name AS item,
               SUM(oi.quantity) AS qty_sold,
               SUM(oi.quantity * oi.unit_price) AS revenue
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        JOIN menu_items m   ON m.item_id = oi.item_id
        WHERE o.status <> 'CANCELLED'{df}
        GROUP BY m.item_id, m.name
        ORDER BY qty_sold DESC, revenue DESC
        LIMIT %s
    """
    return run_query(sql, (*dp, limit))


# ---------- revenue forecast ----------
from app.forecast import run_forecast

_forecast_cache = {}    # (days, date) -> (time computed, result); the forecast only needs a refresh every few minutes

@app.get("/reports/forecast")
def revenue_forecast(days: int = Query(14, ge=1, le=28)):
    key = (days, date.today())
    hit = _forecast_cache.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    rows = run_query("""
        SELECT DATE(o.created_at) AS day, SUM(oi.quantity * oi.unit_price) AS revenue
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status <> 'CANCELLED' AND o.created_at < CURDATE()
        GROUP BY DATE(o.created_at)
        ORDER BY day
    """)
    result = run_forecast([(r["day"], r["revenue"]) for r in rows], date.today(), days)
    _forecast_cache.clear()
    _forecast_cache[key] = (time.time(), result)
    return result


# ---------- KPI cards ----------
@app.get("/reports/kpis")
def kpis(start: date | None = None, end: date | None = None):
    df, dp = date_filter(start, end)
    sql = f"""
        SELECT
          COUNT(DISTINCT o.order_id) AS total_orders,
          SUM(CASE WHEN o.status <> 'CANCELLED' THEN oi.quantity * oi.unit_price ELSE 0 END) AS revenue,
          ROUND(SUM(CASE WHEN o.status <> 'CANCELLED' THEN oi.quantity * oi.unit_price ELSE 0 END)
                / COUNT(DISTINCT CASE WHEN o.status <> 'CANCELLED' THEN o.order_id END), 2) AS avg_bill,
          ROUND(100 * COUNT(DISTINCT CASE WHEN o.status = 'CANCELLED' THEN o.order_id END)
                / COUNT(DISTINCT o.order_id), 1) AS cancel_rate_pct
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE 1=1{df}
    """
    return run_query(sql, dp)[0]


# ---------- order status board ----------
NEXT_STATUS = {"PLACED": "PREPARING", "PREPARING": "READY", "READY": "COMPLETED"}

@app.get("/orders/active")
def active_orders():
    sql = """
        SELECT order_id, store_id, channel, status, created_at
        FROM orders
        WHERE status IN ('PLACED', 'PREPARING', 'READY')
        ORDER BY created_at DESC
        LIMIT 20
    """
    return run_query(sql)

@app.patch("/orders/{order_id}/advance", dependencies=[Depends(require_key)])
def advance_order(order_id: int):
    rows = run_query("SELECT status FROM orders WHERE order_id = %s", (order_id,))
    if not rows:
        raise HTTPException(status_code=404, detail="Order not found")
    current = rows[0]["status"]
    if current not in NEXT_STATUS:
        raise HTTPException(status_code=400, detail=f"Order is already {current}")
    new = NEXT_STATUS[current]
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE orders SET status = %s WHERE order_id = %s", (new, order_id))
        conn.commit()
    finally:
        conn.close()
    return {"order_id": order_id, "from": current, "to": new}


# ---------- CSV export ----------
def order_details(start=None, end=None):
    """One row per order (cancelled ones included, see status), newest first."""
    df, dp = date_filter(start, end)
    sql = f"""
        SELECT o.order_id, s.name AS store, o.channel, o.status, o.created_at,
               COALESCE(SUM(oi.quantity), 0) AS items,
               COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS amount
        FROM orders o
        JOIN stores s            ON s.store_id = o.store_id
        LEFT JOIN order_items oi ON oi.order_id = o.order_id
        WHERE 1=1{df}
        GROUP BY o.order_id, s.name, o.channel, o.status, o.created_at
        ORDER BY o.created_at DESC, o.order_id DESC
    """
    return run_query(sql, dp)

# Each export reuses the report function above, so the CSV always matches the chart.
EXPORTS = {
    "kpis":      lambda start, end, store_id, limit: [kpis(start, end)],
    "channels":  lambda start, end, store_id, limit: revenue_by_channel(start, end),
    "stores":    lambda start, end, store_id, limit: store_ranking(start, end),
    "hours":     lambda start, end, store_id, limit: busiest_hours(store_id, start, end),
    "top-items": lambda start, end, store_id, limit: top_items(limit, start, end),
    "orders":    lambda start, end, store_id, limit: order_details(start, end),
}

@app.get("/export/{report}.csv")
def export_csv(report: str, start: date | None = None, end: date | None = None,
               store_id: int | None = None, limit: int = Query(10, ge=1, le=50)):
    if report not in EXPORTS:
        raise HTTPException(status_code=404, detail=f"Unknown report. Try one of: {', '.join(EXPORTS)}")
    rows = EXPORTS[report](start, end, store_id, limit)
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    when = f"{start or 'start'}_to_{end or 'today'}" if (start or end) else "all_time"
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="rba_{report}_{when}.csv"'},
    )


# ---------- demo order simulator (only runs when SIMULATOR=1) ----------
from app import simulator

@app.on_event("startup")
def _start_simulator():
    simulator.start(get_conn)


# ---------- store list (store picker and order board) ----------
@app.get("/stores")
def stores():
    return run_query("SELECT store_id, name FROM stores ORDER BY store_id")
