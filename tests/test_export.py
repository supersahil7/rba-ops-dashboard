import csv, io
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
REPORTS = ["kpis", "channels", "stores", "hours", "top-items"]

def read_csv(r):
    return list(csv.DictReader(io.StringIO(r.text)))

def test_every_report_downloads_as_csv():
    for name in REPORTS:
        r = client.get(f"/export/{name}.csv")
        assert r.status_code == 200, name
        assert r.headers["content-type"].startswith("text/csv")
        assert f"rba_{name}_all_time.csv" in r.headers["content-disposition"]
        assert len(read_csv(r)) > 0, name

def test_kpis_csv_matches_json():
    rows = read_csv(client.get("/export/kpis.csv"))
    assert int(rows[0]["total_orders"]) == client.get("/reports/kpis").json()["total_orders"]

def test_export_uses_date_range():
    r = client.get("/export/channels.csv", params={"start": "2099-01-01", "end": "2099-01-31"})
    assert r.status_code == 200
    assert r.text == ""
    assert "2099-01-01_to_2099-01-31" in r.headers["content-disposition"]

def test_export_errors():
    assert client.get("/export/nope.csv").status_code == 404
    bad = {"start": "2026-12-08", "end": "2026-12-01"}
    assert client.get("/export/kpis.csv", params=bad).status_code == 400
