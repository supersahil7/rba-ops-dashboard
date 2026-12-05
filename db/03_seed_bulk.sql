-- Day 2: generate ~2,000 random orders for November 2026
SET SESSION cte_max_recursion_depth = 5000;

INSERT INTO orders (store_id, channel, status, created_at)
WITH RECURSIVE seq (n) AS (
  SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < 2000
)
SELECT
  1 + FLOOR(RAND() * 5),
  ELT(1 + FLOOR(RAND() * 4), 'POS','KIOSK','APP','QR_DINEIN'),
  ELT(1 + FLOOR(RAND() * 10), 'COMPLETED','COMPLETED','COMPLETED','COMPLETED',
      'COMPLETED','COMPLETED','COMPLETED','COMPLETED','CANCELLED','PREPARING'),
  TIMESTAMP('2026-11-01')
    + INTERVAL FLOOR(RAND() * 30) DAY
    + INTERVAL (10 + FLOOR(RAND() * 13)) HOUR
    + INTERVAL FLOOR(RAND() * 60) MINUTE
FROM seq;

-- Each new order gets random items (about 2 per bill)
INSERT INTO order_items (order_id, item_id, quantity, unit_price)
SELECT o.order_id, m.item_id, 1 + FLOOR(RAND() * 2), m.item_price
FROM orders o
JOIN menu_items m
WHERE o.order_id > 5 AND RAND() < 0.35;

-- Safety net: any order that got no items gets one
INSERT INTO order_items (order_id, item_id, quantity, unit_price)
SELECT o.order_id, m.item_id, 1, m.item_price
FROM orders o
JOIN menu_items m ON m.item_id = 1 + (o.order_id % 6)
WHERE NOT EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.order_id);