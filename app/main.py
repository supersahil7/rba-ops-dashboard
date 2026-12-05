import os
import mysql.connector
from fastapi import FastAPI

app = FastAPI(title="RBA Ops Dashboard API")

def get_conn():
    return mysql.connector.connect(option_files=os.path.expanduser("~/.my.cnf"))

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/reports/channels")
def revenue_by_channel():
    conn = get_conn()
    cur = conn.cursor(dictionary=True)
    cur.execute("""
        SELECT o.channel, COUNT(DISTINCT o.order_id) AS orders,
               SUM(oi.quantity * oi.unit_price) AS revenue
        FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id
        WHERE o.status <> 'CANCELLED'
        GROUP BY o.channel
        ORDER BY revenue DESC
    """)
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows