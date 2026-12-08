from app.main import get_conn
from app import simulator

def test_simulator_copies_a_seed_basket():
    conn = get_conn(); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM orders WHERE status IN ('PLACED','PREPARING','READY')")
    if cur.fetchone()[0] >= simulator.MAX_ACTIVE:      # board full: tick() won't place an order
        cur.execute("UPDATE orders SET status = 'COMPLETED' WHERE status IN ('PLACED','PREPARING','READY')")
        conn.commit()
    cur.execute("SELECT COALESCE(MAX(order_id), 0) FROM orders")
    before = cur.fetchone()[0]
    cur.close(); conn.close()

    simulator.tick(get_conn)

    conn = get_conn(); cur = conn.cursor()
    try:
        cur.execute("SELECT order_id FROM orders WHERE order_id > %s AND source = 'sim'", (before,))
        oid = cur.fetchone()[0]
        cur.execute("SELECT item_id, quantity FROM order_items WHERE order_id = %s ORDER BY item_id", (oid,))
        new_basket = cur.fetchall()
        # the same items + quantities exist on at least one seed order
        cur.execute("""SELECT o.order_id FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
                       WHERE o.source = 'live' GROUP BY o.order_id
                       HAVING GROUP_CONCAT(CONCAT(oi.item_id, 'x', oi.quantity) ORDER BY oi.item_id) = %s
                       LIMIT 1""", (",".join(f"{i}x{q}" for i, q in new_basket),))
        assert cur.fetchone() is not None
    finally:
        cur.close(); conn.close()
