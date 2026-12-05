import os
import mysql.connector
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse

app = FastAPI(title="RBA Ops Dashboard API")


# ---------- helpers ----------
def get_conn():
    return mysql.connector.connect(option_files=os.path.expanduser("~/.my.cnf"))

def run_query(sql, params=()):
    conn = get_conn()
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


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
def revenue_by_channel():
    sql = """
        SELECT o.channel, COUNT(DISTINCT o.order_id) AS orders,
               SUM(oi.quantity * oi.unit_price) AS revenue
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status <> 'CANCELLED'
        GROUP BY o.channel
        ORDER BY revenue DESC
    """
    return run_query(sql)

@app.get("/reports/hours")
def busiest_hours(store_id: int | None = None):
    sql = """
        SELECT HOUR(created_at) AS hour, COUNT(*) AS orders
        FROM orders
        WHERE status <> 'CANCELLED'
          AND (%s IS NULL OR store_id = %s)
        GROUP BY HOUR(created_at)
        ORDER BY hour
    """
    return run_query(sql, (store_id, store_id))

@app.get("/reports/stores")
def store_ranking():
    sql = """
        SELECT s.name AS store,
               SUM(oi.quantity * oi.unit_price) AS revenue,
               RANK() OVER (ORDER BY SUM(oi.quantity * oi.unit_price) DESC) AS store_rank
        FROM orders o
        JOIN stores s       ON s.store_id = o.store_id
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status <> 'CANCELLED'
        GROUP BY s.name
    """
    return run_query(sql)

@app.post("/orders", status_code=201)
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

@app.get("/")
def dashboard():
    return FileResponse("static/index.html")
