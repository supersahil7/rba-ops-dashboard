-- Day 1 break-it tests: each INSERT must FAIL

INSERT INTO stores (store_code, name, city) VALUES ('MUM-AND-01','Fake','Mumbai');
-- ERROR 1062: Duplicate entry 'MUM-AND-01' (UNIQUE)

INSERT INTO orders (store_id, channel) VALUES (99,'POS');
-- ERROR 1452: foreign key fails (store 99 does not exist)

INSERT INTO orders (store_id, channel) VALUES (1,'ZOMATO');
-- ERROR 1265: Data truncated for column 'channel' (ENUM)

INSERT INTO order_items VALUES (1,1,0,199.00);
-- ERROR 3819: Check constraint violated (quantity > 0)

INSERT INTO order_items VALUES (1,1,1,199.00);
-- ERROR 1062: Duplicate entry '1-1' for PRIMARY (order_id, item_id)