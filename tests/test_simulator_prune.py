from app.main import get_conn
from app import simulator

def make_order(cur, source, days_ago):
    cur.execute(
        "INSERT INTO orders (store_id, channel, status, created_at, source) "
        "VALUES (1, 'POS', 'COMPLETED', NOW() - INTERVAL %s DAY, %s)", (days_ago, source))
    return cur.lastrowid

def exists(cur, oid):
    cur.execute("SELECT COUNT(*) FROM orders WHERE order_id = %s", (oid,))
    return cur.fetchone()[0] == 1

def test_prune_keeps_history_and_removes_old_sim_orders():
    conn = get_conn(); cur = conn.cursor()
    old_backfill = make_order(cur, "backfill", 200)
    old_live     = make_order(cur, "live", 200)
    recent_sim   = make_order(cur, "sim", 10)
    old_sim      = make_order(cur, "sim", simulator.KEEP_DAYS + 5)
    conn.commit(); cur.close(); conn.close()

    simulator.tick(get_conn)

    conn = get_conn(); cur = conn.cursor()
    try:
        assert exists(cur, old_backfill)
        assert exists(cur, old_live)
        assert exists(cur, recent_sim)
        assert not exists(cur, old_sim)
        cur.execute("SELECT source FROM orders ORDER BY order_id DESC LIMIT 1")
        assert cur.fetchone()[0] in ("sim",)   # the order tick() just placed (or our recent_sim one)
    finally:
        cur.execute("DELETE FROM orders WHERE order_id IN (%s, %s, %s)", (old_backfill, old_live, recent_sim))
        conn.commit(); cur.close(); conn.close()
