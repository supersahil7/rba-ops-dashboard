import random
from datetime import date, timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.forecast import run_forecast, make_series, MIN_DAYS

client = TestClient(app)
TODAY = date(2026, 12, 8)
DOW = [0.90, 0.85, 0.90, 0.95, 1.10, 1.30, 1.20]

def synthetic(n_days, seed=0):
    rng = random.Random(seed)
    start = TODAY - timedelta(days=n_days)
    return [(start + timedelta(days=i),
             30000 * (1 + 0.003 * i) * DOW[(start + timedelta(days=i)).weekday()] * rng.gauss(1, 0.05))
            for i in range(n_days)]

def test_forecast_shape_and_scores():
    r = run_forecast(synthetic(120), TODAY, horizon=14)
    assert len(r["forecast"]) == 14
    assert r["forecast"][0]["day"] == TODAY.isoformat()
    assert all(f["model"] >= 0 and f["baseline"] >= 0 for f in r["forecast"])
    e = r["evaluation"]
    assert e["holdout_days"] == 14 and e["model_mae"] > 0 and e["baseline_mae"] > 0
    # with a steady trend the model should beat the weekday-average baseline
    assert e["model_mae"] < e["baseline_mae"]

def test_not_enough_history():
    r = run_forecast(synthetic(MIN_DAYS - 1), TODAY)
    assert r["forecast"] == [] and r["evaluation"] is None and "Need at least" in r["note"]

def test_missing_days_count_as_zero():
    days, values = make_series([(date(2026, 1, 1), 10), (date(2026, 1, 3), 30)], date(2026, 1, 4))
    assert values == [10.0, 0.0, 30.0]

def test_forecast_endpoint():
    r = client.get("/reports/forecast")
    assert r.status_code == 200
    assert {"history", "forecast", "evaluation"} <= r.json().keys()
    assert client.get("/reports/forecast", params={"days": 0}).status_code == 422
    assert client.get("/reports/forecast", params={"days": 29}).status_code == 422
