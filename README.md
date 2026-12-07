# RBA Ops Dashboard

![tests](https://github.com/supersahil7/rba-ops-dashboard/actions/workflows/tests.yml/badge.svg)

A small, end-to-end operations dashboard for a multi-store quick-service restaurant chain (5 Mumbai stores). It covers order capture, sales reporting and a live chart dashboard.

**Stack:** MySQL 8 · Python 3 · FastAPI · Chart.js

![Dashboard](docs/dashboard.png)

![Live order board](docs/order-board.png)

## What it does

- **Database:** a normalised schema (stores, menu items, orders, order lines) with primary keys, foreign keys, UNIQUE, CHECK and ENUM constraints, plus an index for time-based queries.
- **Data:** a pure-SQL generator (recursive CTE) that creates about 3,000 orders for a month, with realistic lunch (12 to 2 PM) and dinner (7 to 9 PM) rush hours and busier flagship stores.
- **Reports:** revenue by channel, best sellers, busiest hours, store ranking and top item per store, using joins, aggregates and window functions (`RANK`, `PARTITION BY`).
- **Safe order placement:** each order is written in a transaction. If any line fails (bad quantity, unknown item), the whole order is rolled back.
- **REST API (FastAPI):** report endpoints and `POST /orders`, with request validation (Pydantic) and parameterised queries to block SQL injection.
- **Order status flow:** orders move PLACED → PREPARING → READY → COMPLETED through a small state machine (`PATCH /orders/{id}/advance`).
- **Dashboard:** KPI cards (revenue, orders, average bill, cancellation rate), charts with a store filter, and a live order board that refreshes every 10 seconds.
- **Automated tests:** a pytest suite covering the reports, validation and transaction rollback.

## Architecture

```
Browser (Chart.js)  →  FastAPI (app/main.py)  →  MySQL (rba_ops)
```

## Project structure

```
db/
  01_schema.sql          tables and constraints
  02_seed_small.sql      small hand-written sample data
  03_seed_bulk.sql       random generated orders
  04_seed_realistic.sql  ~3,000 orders with rush-hour patterns
  queries/               reports, constraint tests, transaction examples
app/
  main.py                FastAPI app (API + dashboard route)
  place_order.py         transaction example in plain Python
  db_test.py             connection check
static/
  index.html             dashboard page
tests/
  test_api.py            pytest suite
docs/
  dashboard.png, order-board.png   screenshots
```

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Dashboard page |
| GET | `/health` | Health check |
| GET | `/reports/channels` | Revenue and order count by channel |
| GET | `/reports/hours?store_id=` | Orders per hour, optionally for one store |
| GET | `/reports/stores` | Store revenue ranking |
| GET | `/reports/kpis` | Revenue, orders, average bill, cancellation rate |
| GET | `/orders/active` | Open orders for the order board |
| PATCH | `/orders/{id}/advance` | Move an order to its next status |
| POST | `/orders` | Place an order (validated, transactional) |

Interactive API docs are at `/docs` while the server runs.

## Run it locally

1. Create a MySQL database and user, then load the schema and data:
   ```
   mysql -u <user> -p rba_ops < db/01_schema.sql
   mysql -u <user> -p rba_ops < db/02_seed_small.sql
   mysql -u <user> -p rba_ops < db/04_seed_realistic.sql
   ```
2. Put your login in `~/.my.cnf` (never in the code):
   ```
   [client]
   user=<user>
   password=<password>
   database=rba_ops
   ```
3. Install and start:
   ```
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```
4. Open http://127.0.0.1:8000/
5. Run the tests:
   ```
   python -m pytest -v
   ```

## What I learned

- Designing constraints so the database itself rejects bad data
- Choosing which rows should count (excluding cancelled orders from revenue)
- Why `COUNT(DISTINCT ...)` is needed after a join
- Transactions and rollback, in SQL and in Python
- Catching silent bugs (an insert that affects 0 rows is not an error)
- Honest charts (starting the y-axis at zero)
- Modelling an order's life as a state machine
- Writing automated tests that check the database, not just the API response

## Run with Docker

1. Put your MySQL login in ~/.my.cnf under [client]: host=127.0.0.1, user, password, database=rba_ops
2. Set your API key: export RBA_API_KEY=your-key
3. Start: docker compose up --build -d
4. Open http://localhost:8000 (API docs at /docs)
5. Stop: docker compose down
