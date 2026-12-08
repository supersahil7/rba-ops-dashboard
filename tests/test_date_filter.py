from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
WIDE = {"start": "2000-01-01", "end": "2100-01-01"}
FUTURE = {"start": "2099-01-01", "end": "2099-01-31"}

def test_no_dates_same_as_wide_range():
    a = client.get("/reports/kpis").json()
    b = client.get("/reports/kpis", params=WIDE).json()
    assert a["total_orders"] == b["total_orders"] > 0

def test_future_range_is_empty():
    assert client.get("/reports/kpis", params=FUTURE).json()["total_orders"] == 0
    assert client.get("/reports/channels", params=FUTURE).json() == []
    assert client.get("/reports/stores", params=FUTURE).json() == []
    assert client.get("/reports/hours", params=FUTURE).json() == []

def test_hours_with_store_and_dates():
    r = client.get("/reports/hours", params={"store_id": 1, **WIDE})
    assert r.status_code == 200

def test_start_after_end_is_400():
    r = client.get("/reports/kpis", params={"start": "2026-12-08", "end": "2026-12-01"})
    assert r.status_code == 400

def test_bad_date_is_422():
    assert client.get("/reports/kpis", params={"start": "not-a-date"}).status_code == 422
