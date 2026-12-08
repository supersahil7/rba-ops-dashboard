from datetime import date
from app.main import get_conn
from app.backfill import backfill

START, END = date(2020, 1, 1), date(2020, 1, 3)
IN_2020 = "o.created_at >= '2020-01-01' AND o.created_at < '2020-01-04'"
WINDOW = f"o.source = 'backfill' AND {IN_2020}"

def count(cur, sql):
    cur.execute(sql)
    return cur.fetchone()[0]

def cleanup(conn, cur):
    cur.execute(f"DELETE oi FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE {IN_2020}")
    cur.execute(f"DELETE o FROM orders o WHERE {IN_2020}")
    conn.commit()

def test_backfill_fills_empty_days_once():
    conn = get_conn()
    cur = conn.cursor()
    try:
        dry = backfill(conn, START, END, dry_run=True)
        assert dry["days_filled"] == 3 and dry["orders_added"] > 0
        assert count(cur, f"SELECT COUNT(*) FROM orders o WHERE {WINDOW}") == 0   # dry run wrote nothing

        r1 = backfill(conn, START, END)
        assert r1["days_filled"] == 3
        assert count(cur, f"SELECT COUNT(*) FROM orders o WHERE {WINDOW}") == r1["orders_added"]
        # every backfilled order has at least one item
        assert count(cur, f"""SELECT COUNT(*) FROM orders o LEFT JOIN order_items oi ON oi.order_id = o.order_id
                              WHERE {WINDOW} AND oi.order_id IS NULL""") == 0

        r2 = backfill(conn, START, END)          # running again adds nothing
        assert r2["days_filled"] == 0 and r2["orders_added"] == 0
    finally:
        cleanup(conn, cur); cur.close(); conn.close()

def test_basket_matches_seed():
    conn = get_conn()
    cur = conn.cursor()
    try:
        backfill(conn, START, END)
        # units per order (items x quantity) should look like the seed's
        units = """SELECT SUM(oi.quantity) / COUNT(DISTINCT o.order_id)
                   FROM orders o JOIN order_items oi ON oi.order_id = o.order_id WHERE {}"""
        seed = float(count(cur, units.format("o.source = 'live'")))
        new = float(count(cur, units.format(WINDOW)))
        assert abs(new - seed) / seed < 0.25      # within 25% of the seed
    finally:
        cleanup(conn, cur); cur.close(); conn.close()

def test_top_up_thin_day():
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO orders (store_id, channel, status, created_at) "
                    "VALUES (1, 'POS', 'COMPLETED', '2020-01-02 12:00:00')")   # a day with just 1 order
        conn.commit()
        assert backfill(conn, START, END, dry_run=True)["days_filled"] == 2                 # thin day skipped
        assert backfill(conn, START, END, dry_run=True, top_up=True)["days_filled"] == 3    # ...unless --top-up
        backfill(conn, START, END, top_up=True)
        assert count(cur, "SELECT COUNT(*) FROM orders o WHERE o.created_at >= '2020-01-02' "
                          "AND o.created_at < '2020-01-03'") > 1
        assert backfill(conn, START, END, top_up=True)["days_filled"] == 0                  # nothing left to do
    finally:
        cleanup(conn, cur); cur.close(); conn.close()
