from fastapi.testclient import TestClient
from app.main import app, run_query

client = TestClient(app)


def count_orders():
    return run_query("SELECT COUNT(*) AS n FROM orders")[0]["n"]


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_channels_report_has_all_four_channels():
    res = client.get("/reports/channels")
    assert res.status_code == 200
    channels = {row["channel"] for row in res.json()}
    assert channels == {"POS", "KIOSK", "APP", "QR_DINEIN"}


def test_hours_filter_returns_fewer_orders_for_one_store():
    all_stores = sum(r["orders"] for r in client.get("/reports/hours").json())
    one_store = sum(r["orders"] for r in client.get("/reports/hours?store_id=2").json())
    assert 0 < one_store < all_stores


def test_store_ranking_starts_at_one():
    rows = client.get("/reports/stores").json()
    assert rows[0]["store_rank"] == 1
    assert len(rows) == 5


def test_good_order_is_created():
    before = count_orders()
    res = client.post("/orders", json={
        "store_id": 1, "channel": "APP",
        "items": [{"item_id": 1, "quantity": 2}],
    })
    assert res.status_code == 201
    assert "order_id" in res.json()
    assert count_orders() == before + 1


def test_zero_quantity_is_rejected_by_api():
    res = client.post("/orders", json={
        "store_id": 1, "channel": "APP",
        "items": [{"item_id": 1, "quantity": 0}],
    })
    assert res.status_code == 422


def test_unknown_item_rolls_back_whole_order():
    before = count_orders()
    res = client.post("/orders", json={
        "store_id": 1, "channel": "APP",
        "items": [{"item_id": 99, "quantity": 1}],
    })
    assert res.status_code == 400
    assert count_orders() == before   # nothing was saved