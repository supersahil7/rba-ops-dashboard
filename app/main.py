import os
import mysql.connector
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="RBA Ops Dashboard API")

def get_conn():
    return mysql.connector.connect(option_files=os.path.expanduser("~/.my.cnf"))

class OrderLine(BaseModel):
    item_id: int
    quantity: int = Field(gt=0)

class NewOrder(BaseModel):
    store_id: int
    channel: str
    items: list[OrderLine]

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