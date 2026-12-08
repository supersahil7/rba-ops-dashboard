from datetime import date
from app.main import get_conn
from app.backfill import backfill

START, END = date(2020, 1, 1), date(2020, 1, 3)
WINDOW = "o.source = 'backfill' AND o.created_at >= '2020-01-01' AND o.created_at < '2020-01-04'"

def count(cur, sql):
    cur.execute(sql)
    return cur.fetchone()[0]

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
        cur.execute(f"DELETE oi FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE {WINDOW}")
        cur.execute(f"DELETE o FROM orders o WHERE {WINDOW}")
        conn.commit()
        cur.close()
        conn.close()
