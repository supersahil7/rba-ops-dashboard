import random
from datetime import date, timedelta
from app.forecast import run_forecast, clean

TODAY = date(2026, 12, 8)
DOW = [0.90, 0.85, 0.90, 0.95, 1.10, 1.30, 1.20]


def synthetic(n_days, seed=0):
    rng = random.Random(seed)
    start = TODAY - timedelta(days=n_days)
    return [(start + timedelta(days=i),
             30000 * (1 + 0.003 * i) * DOW[(start + timedelta(days=i)).weekday()] * rng.gauss(1, 0.05))
            for i in range(n_days)]


def with_day(rows, day, factor):
    return [(d, v * factor if d == day else v) for d, v in rows]


def test_steady_data_has_no_unusual_days():
    _, flags = clean([v for _, v in synthetic(120)])
    assert not any(flags)


def test_spike_and_dead_day_are_flagged_and_replaced():
    values = [v for _, v in synthetic(120)]
    values[100] *= 6      # simulator bug: 6x a normal day
    values[110] = 0.0     # app asleep all day
    cleaned, flags = clean(values)
    assert flags[100] and flags[110] and sum(flags) == 2
    assert cleaned[100] < 2 * values[93] and cleaned[110] > 0


def test_unusual_days_are_not_scored_and_do_not_wreck_the_forecast():
    rows = synthetic(120)
    normal = run_forecast(rows, TODAY)
    spike_day = TODAY - timedelta(days=3)          # inside the 14-day holdout
    broken = run_forecast(with_day(rows, spike_day, 6), TODAY)
    e = broken["evaluation"]
    assert e["outlier_days"] == 1 and e["scored_days"] == 13
    assert e["model_mae"] < 2 * normal["evaluation"]["model_mae"]
    # the spike barely moves the next 14 days
    assert abs(broken["next_total_model"] - normal["next_total_model"]) < 0.05 * normal["next_total_model"]
    assert all(f["model"] >= 0 for f in broken["forecast"])
    flagged = [h for h in broken["history"] if h["outlier"]]
    assert [h["day"] for h in flagged] == [spike_day.isoformat()]
    assert flagged[0]["revenue"] > flagged[0]["normal"]
