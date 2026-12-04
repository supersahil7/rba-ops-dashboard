-- A:revenue by channel
SELECT o.channel, COUNT(DISTINCT o.order_id) AS orders,
       SUM(oi.quantity * oi.unit_price) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'CANCELLED'
GROUP BY o.channel
ORDER BY revenue DESC;

-- B:best selling items
SELECT m.name, SUM(oi.quantity) AS units_sold
FROM order_items oi
JOIN menu_items m ON m.item_id = oi.item_id
JOIN orders o     ON o.order_id = oi.order_id
WHERE o.status <> 'CANCELLED'
GROUP BY m.name
ORDER BY units_sold DESC;

-- C:order volume by store
SELECT s.name, COUNT(o.order_id) AS orders
FROM stores s
LEFT JOIN orders o ON o.store_id = s.store_id
GROUP BY s.name;