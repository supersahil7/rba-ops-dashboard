# RBA Store Ops Dashboard

A small, end-to-end operations dashboard for a multi-store quick-service restaurant chain (5 Mumbai stores). It covers order capture, sales reporting and a live chart dashboard.

**Stack:** MySQL 8 · Python 3 · FastAPI · Chart.js

![Dashboard](docs/dashboard.png)

## What it does

- **Database:** a normalised schema (stores, menu items, orders, order lines) with primary keys, foreign keys, UNIQUE, CHECK and ENUM constraints, plus an index for time-based queries.
- **Data:** a pure-SQL generator (recursive CTE) that creates about 2,000 orders for a month.
- **Reports:** revenue by channel, best sellers, busiest hours, store ranking and top item per store, using joins, aggregates and window functions (`RANK`, `PARTITION BY`).
- **Safe order placement:** each order is written in a transaction. If any line fails (bad quantity, unknown item), the whole order is rolled back.
- **REST API (FastAPI):** report endpoints and `POST /orders`, with request validation (Pydantic) and parameterised queries to block SQL injection.
- **Dashboard:** one web page that calls the API and draws charts, with a store filter.

## Architecture

```
Browser (Chart.js)  →  FastAPI (app/main.py)  →  MySQL (rba_ops)
```

## Project structure

```
db/
  01_schema.sql          tables and constraints
  02_seed_small.sql      small hand-written sample data
  03_seed_bulk.sql       ~2,000 generated orders
  queries/               reports, constraint tests, transaction examples
app/
  main.py                FastAPI app (API + dashboard route)
  place_order.py         transaction example in plain Python
  db_test.py             connection check
static/
  index.html             dashboard page
```

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Dashboard page |
| GET | `/health` | Health check |
| GET | `/reports/channels` | Revenue and order count by channel |
| GET | `/reports/hours?store_id=` | Orders per hour, optionally for one store |
| GET | `/reports/stores` | Store revenue ranking |
| POST | `/orders` | Place an order (validated, transactional) |

Interactive API docs are at `/docs` while the server runs.

## Run it locally

1. Create a MySQL database and user, then load the schema and data:
   ```
   mysql -u <user> -p rba_ops < db/01_schema.sql
   mysql -u <user> -p rba_ops < db/02_seed_small.sql
   mysql -u <user> -p rba_ops < db/03_seed_bulk.sql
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

## What I learned

- Designing constraints so the database itself rejects bad data
- Choosing which rows should count (excluding cancelled orders from revenue)
- Why `COUNT(DISTINCT ...)` is needed after a join
- Transactions and rollback, in SQL and in Python
- Catching silent bugs (an insert that affects 0 rows is not an error)
- Honest charts (starting the y-axis at zero)
