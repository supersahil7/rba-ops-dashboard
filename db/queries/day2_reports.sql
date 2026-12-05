-- best selling in each store
SELECT * FROM (
  SELECT s.name AS store, m.name AS item,
         SUM(oi.quantity) AS units,
         RANK() OVER (PARTITION BY s.name
                      ORDER BY SUM(oi.quantity) DESC) AS rnk
  FROM orders o
  JOIN stores s       ON s.store_id = o.store_id
  JOIN order_items oi ON oi.order_id = o.order_id
  JOIN menu_items m   ON m.item_id = oi.item_id
  WHERE o.status <> 'CANCELLED'
  GROUP BY s.name, m.name
) ranked
WHERE rnk = 1;

-- store rank
SELECT s.name AS store,
       SUM(oi.quantity * oi.unit_price) AS revenue,
       RANK() OVER (ORDER BY SUM(oi.quantity * oi.unit_price) DESC) AS store_rank
FROM orders o
JOIN stores s       ON s.store_id = o.store_id
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'CANCELLED'
GROUP BY s.name;

-- busiest hr
SELECT HOUR(created_at) AS hour,
       COUNT(*) AS orders
FROM orders
WHERE status <> 'CANCELLED'
GROUP BY HOUR(created_at)
ORDER BY hour;