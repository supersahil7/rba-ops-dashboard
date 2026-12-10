from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_stores_lists_ids_and_names():
    res = client.get("/stores")
    assert res.status_code == 200
    rows = res.json()
    assert len(rows) == 5
    assert [r["store_id"] for r in rows] == sorted(r["store_id"] for r in rows)
    assert all(r["name"] for r in rows)
