import os
import mysql.connector

def place_order(store_id, channel, items):
    """items = list of (item_id, quantity)"""
    conn = mysql.connector.connect(option_files=os.path.expanduser("~/.my.cnf"))
    cur = conn.cursor()
    try:
        conn.start_transaction()
        cur.execute(
            "INSERT INTO orders (store_id, channel) VALUES (%s, %s)",
            (store_id, channel),
        )
        order_id = cur.lastrowid
        for item_id, qty in items:
            cur.execute(
                """INSERT INTO order_items (order_id, item_id, quantity, unit_price)
                   SELECT %s, item_id, %s, item_price
                   FROM menu_items WHERE item_id = %s""",
                (order_id, qty, item_id),
            )
            if cur.rowcount == 0:
                raise ValueError(f"Item {item_id} is not on the menu")
        conn.commit()
        print(f"Order {order_id} placed")
    except (mysql.connector.Error, ValueError) as e:
        conn.rollback()
        print(f"Order failed, rolled back: {e}")
    finally:
        cur.close()
        conn.close()

place_order(1, "APP", [(1, 2), (4, 1)])   # good order
place_order(2, "KIOSK", [(1, 0)])          # bad quantity
place_order(3, "APP", [(99, 1)])           # item not on menu