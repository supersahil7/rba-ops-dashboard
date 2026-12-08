"""Generate realistic past orders so the forecast has history to learn from.

Fills every day between START and END (default: yesterday) that has no orders at all,
so it never overlaps the seed data or the simulator, and re-running it adds nothing new.
Backfilled orders get source='backfill', which the simulator's prune never deletes.

Usage (from the repo root):
    python -m app.backfill --dry-run          # show what it would add, write nothing
    python -m app.backfill                    # write to the database in ~/.tidb.cnf
"""
import argparse, os, random
from datetime import date, datetime, timedelta

import mysql.connector

CHANNELS = ["POS", "APP", "KIOSK", "QR_DINEIN"]
CANCEL_RATE = 0.05
# Mon..Sun: weekends are busier
DOW_FACTOR = [0.90, 0.85, 0.90, 0.95, 1.10, 1.30, 1.20]
# opening hours 10:00-22:59, with lunch and dinner peaks
HOUR_WEIGHT = {10: 2, 11: 4, 12: 9, 13: 10, 14: 6, 15: 3, 16: 3, 17: 4, 18: 6, 19: 9, 20: 10, 21: 7, 22: 3}


def load_reference(cur):
    """Stores, menu prices and typical volume, read from the existing data."""
    cur.execute("SELECT store_id FROM stores")
    stores = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT store_id, COUNT(*) FROM orders WHERE source = 'live' GROUP BY store_id")
    share = dict(cur.fetchall())
    store_weights = [share.get(s, 1) for s in stores]
    cur.execute("SELECT item_id, item_price FROM menu_items")
    menu = cur.fetchall()
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT DATE(created_at)) FROM orders WHERE source = 'live'")
    n, days = cur.fetchone()
    per_day = round(n / days) if days else 90
    return stores, store_weights, menu, per_day


def empty_days(cur, start, end):
    cur.execute("SELECT DISTINCT DATE(created_at) FROM orders WHERE created_at >= %s AND created_at < %s",
                (start, end + timedelta(days=1)))
    taken = {r[0] for r in cur.fetchall()}
    d, out = start, []
    while d <= end:
        if d not in taken:
            out.append(d)
        d += timedelta(days=1)
    return out


def plan_day(day, per_day, ramp, stores, store_weights, rng):
    """Orders for one day: list of (store_id, channel, status, created_at)."""
    n = max(1, round(per_day * ramp * DOW_FACTOR[day.weekday()] * rng.gauss(1, 0.08)))
    hours, weights = list(HOUR_WEIGHT), list(HOUR_WEIGHT.values())
    times = set()
    while len(times) < n:            # unique timestamps, so we can find each order again after inserting
        h = rng.choices(hours, weights)[0]
        times.add(datetime(day.year, day.month, day.day, h, rng.randrange(60), rng.randrange(60)))
    return [(rng.choices(stores, store_weights)[0], rng.choice(CHANNELS),
             "CANCELLED" if rng.random() < CANCEL_RATE else "COMPLETED", t) for t in sorted(times)]


def backfill(conn, start, end, dry_run=False, seed=42):
    rng = random.Random(seed)
    cur = conn.cursor()
    stores, store_weights, menu, per_day = load_reference(cur)
    days = empty_days(cur, start, end)
    total_days = max((end - start).days, 1)
    added = 0
    for day in days:
        ramp = 0.8 + 0.2 * (day - start).days / total_days      # business grows ~20% over the period
        orders = plan_day(day, per_day, ramp, stores, store_weights, rng)
        added += len(orders)
        if dry_run:
            continue
        cur.executemany("INSERT INTO orders (store_id, channel, status, created_at, source) "
                        "VALUES (%s, %s, %s, %s, 'backfill')", orders)
        cur.execute("SELECT order_id, created_at FROM orders WHERE source = 'backfill' "
                    "AND created_at >= %s AND created_at < %s", (day, day + timedelta(days=1)))
        ids = {created: oid for oid, created in cur.fetchall()}
        lines = []
        for _, _, _, t in orders:
            for item_id, price in rng.sample(menu, rng.randint(1, min(3, len(menu)))):
                lines.append((ids[t], item_id, rng.randint(1, 3), price))
        cur.executemany("INSERT INTO order_items (order_id, item_id, quantity, unit_price) "
                        "VALUES (%s, %s, %s, %s)", lines)
        conn.commit()
        print(f"{day}  {len(orders):4d} orders")
    cur.close()
    return {"days_filled": len(days), "orders_added": added, "typical_orders_per_day": per_day}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=date.fromisoformat, default=date(2026, 8, 1))
    ap.add_argument("--end", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    ap.add_argument("--cnf", default=os.path.expanduser("~/.tidb.cnf"))
    ap.add_argument("--database", default="rba_ops")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    conn = mysql.connector.connect(option_files=a.cnf, database=a.database)
    result = backfill(conn, a.start, a.end, dry_run=a.dry_run)
    conn.close()
    print(("DRY RUN, nothing written: " if a.dry_run else "Done: ") + str(result))
