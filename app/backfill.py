"""Generate realistic past orders so the forecast has history to learn from.

Fills every day between START and END (default: yesterday) that has no orders at all,
so it never overlaps the seed data or the simulator, and re-running it adds nothing new.
With --top-up it also tops up "thin" days (under half the usual number of orders).
Baskets (which items, how many) are copied from real seed orders, so order values match the seed.
Backfilled orders get source='backfill', which the simulator's prune never deletes.

Usage (from the repo root):
    python -m app.backfill --dry-run --top-up   # show what it would add, write nothing
    python -m app.backfill --top-up             # write to the database in ~/.tidb.cnf
"""
import argparse, os, random
from collections import defaultdict
from datetime import date, datetime, timedelta

import mysql.connector

CHANNELS = ["POS", "APP", "KIOSK", "QR_DINEIN"]
CANCEL_RATE = 0.05
THIN = 0.5          # with --top-up, a day under half the usual orders gets topped up
# Mon..Sun: weekends are busier
DOW_FACTOR = [0.90, 0.85, 0.90, 0.95, 1.10, 1.30, 1.20]
# opening hours 10:00-22:59, with lunch and dinner peaks
HOUR_WEIGHT = {10: 2, 11: 4, 12: 9, 13: 10, 14: 6, 15: 3, 16: 3, 17: 4, 18: 6, 19: 9, 20: 10, 21: 7, 22: 3}


def load_reference(cur):
    """Stores, menu prices, real baskets and typical volume, read from the seed data."""
    cur.execute("SELECT store_id FROM stores")
    stores = [r[0] for r in cur.fetchall()]
    cur.execute("SELECT store_id, COUNT(*) FROM orders WHERE source = 'live' GROUP BY store_id")
    share = dict(cur.fetchall())
    store_weights = [share.get(s, 1) for s in stores]
    cur.execute("SELECT item_id, item_price FROM menu_items")
    menu = cur.fetchall()
    price = dict(menu)
    # every seed order's basket: [(item_id, quantity), ...]
    cur.execute("SELECT oi.order_id, oi.item_id, oi.quantity FROM order_items oi "
                "JOIN orders o ON o.order_id = oi.order_id WHERE o.source = 'live'")
    by_order = defaultdict(list)
    for oid, item_id, qty in cur.fetchall():
        if item_id in price:
            by_order[oid].append((item_id, qty))
    baskets = list(by_order.values())
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT DATE(created_at)) FROM orders WHERE source = 'live'")
    n, days = cur.fetchone()
    per_day = round(n / days) if days else 90
    return stores, store_weights, menu, price, baskets, per_day


def days_to_fill(cur, start, end, per_day, top_up):
    """{day: orders already there} for empty days (and thin days if top_up)."""
    cur.execute("SELECT DATE(created_at), COUNT(*) FROM orders WHERE created_at >= %s AND created_at < %s "
                "GROUP BY DATE(created_at)", (start, end + timedelta(days=1)))
    have = dict(cur.fetchall())
    out, d = {}, start
    while d <= end:
        n = have.get(d, 0)
        if n == 0 or (top_up and n < per_day * THIN):
            out[d] = n
        d += timedelta(days=1)
    return out


def plan_day(day, per_day, ramp, stores, store_weights, rng, existing=0):
    """Orders for one day: list of (store_id, channel, status, created_at)."""
    target = max(1, round(per_day * ramp * DOW_FACTOR[day.weekday()] * rng.gauss(1, 0.08)))
    n = max(0, target - existing)
    hours, weights = list(HOUR_WEIGHT), list(HOUR_WEIGHT.values())
    times = set()
    while len(times) < n:            # unique timestamps, so we can find each order again after inserting
        h = rng.choices(hours, weights)[0]
        times.add(datetime(day.year, day.month, day.day, h, rng.randrange(60), rng.randrange(60)))
    return [(rng.choices(stores, store_weights)[0], rng.choice(CHANNELS),
             "CANCELLED" if rng.random() < CANCEL_RATE else "COMPLETED", t) for t in sorted(times)]


def pick_basket(rng, baskets, menu):
    if baskets:
        return rng.choice(baskets)                      # copy a real seed order's basket
    return [(item_id, rng.randint(1, 2)) for item_id, _ in rng.sample(menu, rng.randint(1, min(2, len(menu))))]


def backfill(conn, start, end, dry_run=False, top_up=False, seed=42):
    rng = random.Random(seed)
    cur = conn.cursor()
    stores, store_weights, menu, price, baskets, per_day = load_reference(cur)
    todo = days_to_fill(cur, start, end, per_day, top_up)
    total_days = max((end - start).days, 1)
    added = 0
    for day, existing in todo.items():
        ramp = 0.8 + 0.2 * (day - start).days / total_days      # business grows ~20% over the period
        orders = plan_day(day, per_day, ramp, stores, store_weights, rng, existing)
        added += len(orders)
        if dry_run or not orders:
            continue
        cur.executemany("INSERT INTO orders (store_id, channel, status, created_at, source) "
                        "VALUES (%s, %s, %s, %s, 'backfill')", orders)
        cur.execute("SELECT order_id, created_at FROM orders WHERE source = 'backfill' "
                    "AND created_at >= %s AND created_at < %s", (day, day + timedelta(days=1)))
        ids = {created: oid for oid, created in cur.fetchall()}
        lines = [(ids[t], item_id, qty, price[item_id])
                 for _, _, _, t in orders for item_id, qty in pick_basket(rng, baskets, menu)]
        cur.executemany("INSERT INTO order_items (order_id, item_id, quantity, unit_price) "
                        "VALUES (%s, %s, %s, %s)", lines)
        conn.commit()
        print(f"{day}  {len(orders):4d} orders" + (f"  (topped up, had {existing})" if existing else ""))
    cur.close()
    return {"days_filled": len(todo), "orders_added": added, "typical_orders_per_day": per_day}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=date.fromisoformat, default=date(2026, 8, 1))
    ap.add_argument("--end", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    ap.add_argument("--cnf", default=os.path.expanduser("~/.tidb.cnf"))
    ap.add_argument("--database", default="rba_ops")
    ap.add_argument("--top-up", action="store_true", help="also top up days with under half the usual orders")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    conn = mysql.connector.connect(option_files=a.cnf, database=a.database)
    result = backfill(conn, a.start, a.end, dry_run=a.dry_run, top_up=a.top_up)
    conn.close()
    print(("DRY RUN, nothing written: " if a.dry_run else "Done: ") + str(result))
