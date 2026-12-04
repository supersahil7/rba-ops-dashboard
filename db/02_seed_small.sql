INSERT INTO stores (store_code, name, city) VALUES
('MUM-AND-01','Andheri West','Mumbai'),
('MUM-BAN-01','Bandra Linking Road','Mumbai'),
('MUM-POW-01','Powai Hiranandani','Mumbai'),
('MUM-THA-01','Thane Viviana','Mumbai'),
('MUM-LOW-01','Lower Parel Phoenix','Mumbai');

INSERT INTO menu_items (name, category, item_price) VALUES
('Whopper','BURGER',199.00),
('Chicken Whopper','BURGER',219.00),
('Veg Burger','BURGER',99.00),
('Medium Fries','SIDES',109.00),
('Coke','BEVERAGE',79.00),
('Chocolate Sundae','DESSERT',89.00);

INSERT INTO orders (store_id, channel, status, created_at) VALUES
(1,'POS','COMPLETED','2026-12-01 12:15:00'),
(1,'KIOSK','COMPLETED','2026-12-01 13:05:00'),
(2,'APP','PREPARING','2026-12-01 19:30:00'),
(3,'QR_DINEIN','PLACED','2026-12-01 20:10:00'),
(4,'POS','CANCELLED','2026-12-01 21:00:00');

INSERT INTO order_items (order_id, item_id, quantity, unit_price) VALUES
(1,1,2,199.00),(1,4,1,109.00),(1,5,2,79.00),
(2,3,1,99.00),(2,5,1,79.00),
(3,2,1,219.00),(3,6,2,89.00),
(4,1,1,199.00),
(5,4,3,109.00);