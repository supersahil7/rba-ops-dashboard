-- Replace random data with realistic patterns:
-- lunch (12-2 PM) and dinner (7-9 PM) rush, busier flagship stores
SET SESSION cte_max_recursion_depth = 5000;

-- Remove generated orders, keep the 5 hand-written ones
DELETE FROM order_items WHERE order_id > 5;
DELETE FROM orders      WHERE order_id > 5;

INSERT INTO orders (store_id, channel, status, created_at)
WITH RECURSIVE seq (n) AS (
  SELECT 1 UNION ALL SELECT n + 1 FROM seq WHERE n < 3000
)
SELECT
  -- Bandra (2) and Lower Parel (5) get more orders
  ELT(1 + FLOOR(RAND() * 8), 1, 2, 2, 3, 4, 5, 5, 2),
  ELT(1 + FLOOR(RAND() * 10), 'POS','POS','POS','KIOSK','KIOSK',
      'APP','APP','APP','QR_DINEIN','QR_DINEIN'),
  ELT(1 + FLOOR(RAND() * 10), 'COMPLETED','COMPLETED','COMPLETED','COMPLETED',
      'COMPLETED','COMPLETED','COMPLETED','COMPLETED','CANCELLED','PREPARING'),
  TIMESTAMP('2026-11-01')
    + INTERVAL FLOOR(RAND() * 30) DAY
    -- Rush hours appear more often in this list, so they get picked more
    + INTERVAL ELT(1 + FLOOR(RAND() * 20),
        10, 11, 12, 12, 12, 13, 13, 13, 14, 15,
        16, 17, 18, 19, 19, 19, 20, 20, 21, 22) HOUR
    + INTERVAL FLOOR(RAND() * 60) MINUTE
FROM seq;

INSERT INTO order_items (order_id, item_id, quantity, unit_price)
SELECT o.order_id, m.item_id, 1 + FLOOR(RAND() * 2), m.item_price
FROM orders o
JOIN menu_items m
WHERE o.order_id > 5 AND RAND() < 0.35;

INSERT INTO order_items (order_id, item_id, quantity, unit_price)
SELECT o.order_id, m.item_id, 1, m.item_price
FROM orders o
JOIN menu_items m ON m.item_id = 1 + (o.order_id % 6)
WHERE NOT EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.order_id);