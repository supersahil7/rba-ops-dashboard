import os, random, threading, time

NEXT = {"PLACED": "PREPARING", "PREPARING": "READY", "READY": "COMPLETED"}
CHANNELS = ["POS", "APP", "KIOSK", "QR_DINEIN"]
MAX_ACTIVE = 25      # never more than this many open orders
INTERVAL = 30        # seconds between ticks
CANCEL_RATE = 0.05   # share of new orders that get cancelled before prep

def tick(get_conn):
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("SELECT order_id, status FROM orders WHERE status IN ('PLACED','PREPARING','READY')")
        active = cur.fetchall()
        # move up to 3 random open orders one step forward
        # (a PLACED order is sometimes cancelled instead, like a real customer backing out)
        for oid, st in random.sample(active, min(3, len(active))):
            if st == "PLACED" and random.random() < CANCEL_RATE:
                new_st = "CANCELLED"
            else:
                new_st = NEXT[st]
            cur.execute("UPDATE orders SET status=%s WHERE order_id=%s", (new_st, oid))
        # place one new order, unless the board is already full
        if len(active) < MAX_ACTIVE:
            cur.execute("SELECT DISTINCT store_id FROM orders")
            stores = [r[0] for r in cur.fetchall()]
            cur.execute("SELECT item_id FROM menu_items")
            items = [r[0] for r in cur.fetchall()]
            cur.execute("INSERT INTO orders (store_id, channel, status) VALUES (%s, %s, 'PLACED')",
                        (random.choice(stores), random.choice(CHANNELS)))
            oid = cur.lastrowid
            for item in random.sample(items, random.randint(1, min(3, len(items)))):
                cur.execute("""INSERT INTO order_items (order_id, item_id, quantity, unit_price)
                               SELECT %s, item_id, %s, item_price FROM menu_items WHERE item_id=%s""",
                            (oid, random.randint(1, 3), item))
        # keep only the last 24h of simulated orders (seed orders are id <= 3005)
        cur.execute("""DELETE oi FROM order_items oi JOIN orders o ON o.order_id = oi.order_id
                       WHERE o.order_id > 3005 AND o.created_at < NOW() - INTERVAL 1 DAY""")
        cur.execute("DELETE FROM orders WHERE order_id > 3005 AND created_at < NOW() - INTERVAL 1 DAY")
        conn.commit()
    finally:
        cur.close()
        conn.close()

def _loop(get_conn):
    while True:
        try:
            tick(get_conn)
        except Exception as e:
            print("simulator error:", e)
        time.sleep(INTERVAL)

def start(get_conn):
    if os.environ.get("SIMULATOR") == "1":
        threading.Thread(target=_loop, args=(get_conn,), daemon=True).start()
        print("order simulator started")
