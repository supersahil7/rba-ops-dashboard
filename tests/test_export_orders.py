import csv, io
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
COLUMNS = ["order_id", "store", "channel", "status", "created_at", "items", "amount"]

def test_orders_csv_columns_and_rows():
    r = client.get("/export/orders.csv")
    assert r.status_code == 200
    assert "rba_orders_all_time.csv" in r.headers["content-disposition"]
    reader = csv.DictReader(io.StringIO(r.text))
    assert reader.fieldnames == COLUMNS
    rows = list(reader)
    # LEFT JOIN keeps orders with no items, so this can be >= the KPI count
    assert len(rows) >= client.get("/reports/kpis").json()["total_orders"] > 0

def test_orders_csv_follows_date_range():
    r = client.get("/export/orders.csv", params={"start": "2099-01-01", "end": "2099-01-31"})
    assert r.status_code == 200
    assert r.text == ""
