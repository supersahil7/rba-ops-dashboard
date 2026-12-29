from app.main import get_conn, POOL_SIZE

def test_pool_reuses_connections():
    # borrow and return many times: should never run out
    for _ in range(POOL_SIZE * 3):
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        assert cur.fetchone()[0] == 1
        cur.close()
        conn.close()

def test_pool_overflow_falls_back():
    # hold more connections than the pool has: extras should still work
    conns = [get_conn() for _ in range(POOL_SIZE + 5)]
    for c in conns:
        assert c.is_connected()
    for c in conns:
        c.close()

def test_failed_queries_give_connections_back():
    # a query that fails must still return its connection to the pool
    import mysql.connector
    from app.main import run_query, _get_pool
    for _ in range(POOL_SIZE * 2):
        try:
            run_query("SELECT * FROM no_such_table")
        except mysql.connector.Error:
            pass
    conn = _get_pool().get_connection()   # raises PoolError if connections leaked
    conn.close()

def test_db_calls_have_timeouts():
    from app.main import _db_config
    cfg = _db_config()
    assert cfg["connection_timeout"] and cfg["read_timeout"] and cfg["write_timeout"]
