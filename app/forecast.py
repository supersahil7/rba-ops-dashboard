"""Daily revenue forecast: a small scikit-learn model compared with a simple baseline.

Model:    Ridge regression on day-of-week, trend (day number), revenue 7 and 14 days ago,
          and the average of the previous 7 days. Forecasts one day at a time, feeding each
          prediction back in as "recent sales" for the next day.
Baseline: the average revenue of the same weekday over the last 4 weeks.
Both are scored on the last 14 days (trained only on the days before), then retrained on
everything to forecast the days ahead.
"""
from datetime import date, timedelta

from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HOLDOUT = 14        # days held back to score the model
MIN_DAYS = 42       # need lags (14) + some training days + the holdout
HISTORY_SHOWN = 60  # days of actual revenue returned for the chart


def make_series(rows, today):
    """rows = [(day, revenue)] -> continuous daily lists up to yesterday; missing days count as 0."""
    data = {d: float(r) for d, r in rows if d < today}
    if not data:
        return [], []
    start, end = min(data), today - timedelta(days=1)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    return days, [data.get(d, 0.0) for d in days]


def features(days, values, i):
    """Features for day i, using only values from before day i."""
    dow = [1.0 if days[i].weekday() == k else 0.0 for k in range(7)]
    return dow + [float(i), values[i - 7], values[i - 14], sum(values[i - 7:i]) / 7]


def fit(days, values):
    X = [features(days, values, i) for i in range(14, len(values))]
    model = make_pipeline(StandardScaler(), Ridge(alpha=1.0))
    model.fit(X, values[14:])
    return model


def predict(model, days, values, n):
    days, values = list(days), list(values)
    out = []
    for _ in range(n):
        days.append(days[-1] + timedelta(days=1))
        values.append(0.0)                      # placeholder; features() never reads day i itself
        i = len(days) - 1
        values[i] = max(0.0, float(model.predict([features(days, values, i)])[0]))
        out.append(values[i])
    return out


def baseline(days, values, n):
    last4w = list(zip(days[-28:], values[-28:]))
    out = []
    for k in range(1, n + 1):
        wd = (days[-1] + timedelta(days=k)).weekday()
        same = [v for d, v in last4w if d.weekday() == wd]
        out.append(sum(same) / len(same))
    return out


def mae(pred, actual):
    return sum(abs(p - a) for p, a in zip(pred, actual)) / len(actual)


def run_forecast(rows, today, horizon=14):
    days, values = make_series(rows, today)
    history = [{"day": d.isoformat(), "revenue": round(v, 2)} for d, v in zip(days, values)][-HISTORY_SHOWN:]
    if len(days) < MIN_DAYS:
        return {"history": history, "forecast": [], "evaluation": None,
                "note": f"Need at least {MIN_DAYS} days of history to forecast; have {len(days)}."}

    # 1) score both methods on the last HOLDOUT days, trained only on the days before
    tr_days, tr_vals, actual = days[:-HOLDOUT], values[:-HOLDOUT], values[-HOLDOUT:]
    model_mae = mae(predict(fit(tr_days, tr_vals), tr_days, tr_vals, HOLDOUT), actual)
    base_mae = mae(baseline(tr_days, tr_vals, HOLDOUT), actual)

    # 2) retrain on everything and forecast ahead
    model_pred = predict(fit(days, values), days, values, horizon)
    base_pred = baseline(days, values, horizon)
    future = [days[-1] + timedelta(days=k) for k in range(1, horizon + 1)]
    return {
        "history": history,
        "forecast": [{"day": d.isoformat(), "model": round(m, 2), "baseline": round(b, 2)}
                     for d, m, b in zip(future, model_pred, base_pred)],
        "evaluation": {
            "holdout_days": HOLDOUT,
            "model_mae": round(model_mae, 2),
            "baseline_mae": round(base_mae, 2),
            "improvement_pct": round(100 * (base_mae - model_mae) / base_mae, 1) if base_mae else 0.0,
            "model": "Ridge regression (scikit-learn): day of week, trend, lag 7/14, 7-day average",
        },
        "next_total_model": round(sum(model_pred), 2),
        "next_total_baseline": round(sum(base_pred), 2),
    }
