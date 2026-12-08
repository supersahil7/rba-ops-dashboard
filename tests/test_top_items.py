from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_top_items_shape_and_order():
    r = client.get("/reports/top-items")
    assert r.status_code == 200
    rows = r.json()
    assert 0 < len(rows) <= 10
    assert {"item", "qty_sold", "revenue"} <= rows[0].keys()
    qty = [float(x["qty_sold"]) for x in rows]
    assert qty == sorted(qty, reverse=True)

def test_top_items_limit():
    assert len(client.get("/reports/top-items", params={"limit": 3}).json()) <= 3

def test_top_items_bad_limit():
    assert client.get("/reports/top-items", params={"limit": 0}).status_code == 422
    assert client.get("/reports/top-items", params={"limit": 51}).status_code == 422

def test_top_items_date_filter():
    future = {"start": "2099-01-01", "end": "2099-01-31"}
    assert client.get("/reports/top-items", params=future).json() == []
    bad = {"start": "2026-12-08", "end": "2026-12-01"}
    assert client.get("/reports/top-items", params=bad).status_code == 400
