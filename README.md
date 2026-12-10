# RBA Ops Dashboard

[![tests](https://github.com/supersahil7/rba-ops-dashboard/actions/workflows/tests.yml/badge.svg)](https://github.com/supersahil7/rba-ops-dashboard/actions/workflows/tests.yml)

An end-to-end operations dashboard for a multi-store quick-service restaurant chain (5 Mumbai stores): order capture, a live order board, sales reporting, CSV exports and a machine-learning revenue forecast.

**Live demo:** https://rba-ops-dashboard.onrender.com (free tier, so the first load can take ~30 seconds while it wakes up)

![Dashboard](docs/dashboard.png)

![Revenue forecast](docs/forecast.png)

> **About the data:** everything here is synthetic. About 3,000 seed orders (Nov 2026), ~3 months of generated history, and a simulator that places and progresses orders around the clock. No real restaurant or customer data is used.

> **Not affiliated:** this is a portfolio project. It is not affiliated with, endorsed by or connected to Restaurant Brands Asia Ltd or Burger King; store names and menu items are only there to make the demo realistic.

## Features

- **KPI cards:** revenue, orders, average bill and cancellation rate (cancelled orders are excluded from revenue).
- **Date range filter:** From/To pickers plus Today / Last 7 days / Last 30 days / All time. Every KPI, chart and export follows the range; with no range picked, results are all-time.
- **Charts:** revenue by channel, store ranking (window function `RANK()`), orders by hour with a store picker, and top-selling menu items.
- **CSV exports:** download any report, or every order (store, channel, status, time, items, amount), for the selected date range.
- **Live order board:** open orders refresh every 10 seconds; staff can move an order PLACED → PREPARING → READY → COMPLETED (protected by an API key).
- **Order simulator:** a background thread places a new order and advances a few open ones every 30 seconds, cancels ~5% like real customers, and copies real seed baskets so order values stay realistic. Simulator orders are kept for 90 days.
- **Revenue forecast (scikit-learn):** a Ridge regression model forecasts the next 14 days of revenue and is compared against a simple baseline (average of the same weekday over the last 4 weeks). Both are scored honestly on the last 14 days, which the models never saw during training, using MAE (average rupees off per day). Unusual days (such as a simulator bug, or the free server being asleep) are flagged by comparing each day with the same weekday in nearby weeks; they are replaced by a normal value for training and left out of the score. The live scores are shown under the chart.
- **Safe order placement:** `POST /orders` validates input with Pydantic and writes each order in a transaction, so a bad line rolls back the whole order.
- **Connection pool:** database connections are reused (mysql-connector pooling) instead of opening a new TLS connection per request.
- **Automated tests + CI:** a pytest suite runs against a real MySQL 8 database on every push via GitHub Actions; only green builds get merged to `main`.

## Tech stack

| Layer | Tools |
|---|---|
| Database | TiDB Cloud Serverless (MySQL-compatible, TLS) in production, MySQL 8 in CI |
| Backend | Python 3.12, FastAPI, Pydantic, mysql-connector-python (pooling) |
| ML | scikit-learn (Ridge regression, StandardScaler pipeline) |
| Frontend | Plain HTML/JS, Chart.js |
| DevOps | Docker, GitHub Actions (pytest + keep-alive ping), Render (auto-deploy from `main`) |

## Architecture

```
Browser (Chart.js dashboard)
     |  fetch JSON / CSV
     v
FastAPI app on Render (Docker)  <-- background order simulator (every 30 s)
     |  pooled TLS connections
     v
TiDB Cloud Serverless (MySQL-compatible)

GitHub: push -> Actions runs pytest against MySQL 8 -> merge to main -> Render auto-deploys
```

Every order has a `source`: `live` (seed and real API orders), `sim` (simulator) or `backfill` (generated history). The simulator only ever prunes its own orders, so history used by the forecast is never deleted.

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Dashboard page |
| GET | `/health` | Health check |
| GET | `/stores` | Store IDs and names (store picker and order board) |
| GET | `/reports/kpis?start=&end=` | Revenue, orders, average bill, cancellation rate |
| GET | `/reports/channels?start=&end=` | Revenue and orders by channel |
| GET | `/reports/stores?start=&end=` | Store revenue ranking |
| GET | `/reports/hours?store_id=&start=&end=` | Orders per hour, optionally for one store |
| GET | `/reports/top-items?limit=10&start=&end=` | Best-selling menu items (units and revenue) |
| GET | `/reports/forecast?days=14` | Revenue history, ML + baseline forecast, holdout MAE |
| GET | `/export/{report}.csv?start=&end=` | CSV for `kpis`, `channels`, `stores`, `hours`, `top-items` or `orders` |
| GET | `/orders/active` | Open orders for the live board |
| PATCH | `/orders/{id}/advance` | Move an order to its next status (needs `X-API-Key`) |
| POST | `/orders` | Place an order: validated and transactional (needs `X-API-Key`) |

`start` and `end` are optional dates (`YYYY-MM-DD`, both inclusive). Interactive API docs are at `/docs`.

## Project structure

```
app/
  main.py          FastAPI app: reports, exports, forecast endpoint, order flow, dashboard route
  simulator.py     background order simulator (runs when SIMULATOR=1)
  forecast.py      scikit-learn model + weekday baseline + holdout scoring
  backfill.py      one-off script that generates realistic past orders
db/
  01_schema.sql ... 04_seed_realistic.sql   schema and seed data
  05_add_source.sql                        order source column (live / sim / backfill)
static/index.html  dashboard page (Chart.js)
tests/             pytest suite (reports, date filter, exports, forecast, simulator, backfill)
.github/workflows/tests.yml   CI: MySQL 8 service + pytest
.github/workflows/keep-alive.yml   pings /health every 10 minutes so the free server stays awake
```

## Run it locally

1. Create a MySQL database and load the schema and data:
   ```
   for f in db/01_schema.sql db/02_seed_small.sql db/03_seed_bulk.sql db/04_seed_realistic.sql db/05_add_source.sql; do
     mysql -u <user> -p rba_ops < "$f"
   done
   ```
2. Put your login in `~/.my.cnf` (never in the code):
   ```
   [client]
   user=<user>
   password=<password>
   database=rba_ops
   ```
3. Install and start (add `SIMULATOR=1` to run the order simulator):
   ```
   pip install -r requirements.txt
   RBA_API_KEY=dev-key uvicorn app.main:app --reload
   ```
4. Open http://127.0.0.1:8000/
5. Optional: generate ~3 months of history for the forecast:
   ```
   python -m app.backfill --cnf ~/.my.cnf --top-up --dry-run   # preview
   python -m app.backfill --cnf ~/.my.cnf --top-up             # write
   ```

## Run with Docker

```
docker build -t rba-ops-dashboard .
docker run -p 8000:8000 \
  -e DB_HOST=... -e DB_PORT=4000 -e DB_USER=... -e DB_PASSWORD=... -e DB_NAME=rba_ops \
  -e RBA_API_KEY=... -e SIMULATOR=1 \
  rba-ops-dashboard
```

Environment variables (the same ones are set on Render):

| Variable | Purpose |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Database connection (without `DB_HOST`, the app reads `~/.my.cnf`) |
| `RBA_API_KEY` | Key required for placing and advancing orders |
| `SIMULATOR` | `1` to run the background order simulator |
| `DB_POOL_SIZE` | Optional, connection pool size (default 10) |

## Tests

```
python -m pytest -v
```

The suite needs a database loaded as in step 1. In CI, GitHub Actions starts a MySQL 8 service, loads the SQL files and runs the same command on every push and pull request.

## What I learned

- Designing constraints so the database itself rejects bad data
- Choosing which rows should count (excluding cancelled orders from revenue)
- Why `COUNT(DISTINCT ...)` is needed after a join
- Transactions and rollback, in SQL and in Python
- Optional filters with parameterised SQL (no string-pasted user input)
- Connection pooling and why per-request TLS handshakes are slow
- Feature branches with CI as a gate before merging to production
- Safe schema changes on a live database (add the column first, deploy code second)
- Generating realistic synthetic data, and checking it against the real distribution
- Evaluating an ML model honestly: holdout data and a simple baseline to beat
- Cleaning time-series data before training: flagging unusual days instead of letting them skew the model
- Writing automated tests that check the database, not just the API response

## License

MIT, see [LICENSE](LICENSE).
