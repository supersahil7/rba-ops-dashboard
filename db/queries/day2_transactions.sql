-- Test 1: good order, COMMIT
START TRANSACTION;
INSERT INTO orders (store_id, channel) VALUES (1, 'APP');
SET @new_id = LAST_INSERT_ID();
INSERT INTO order_items VALUES (@new_id, 1, 2, 199.00), (@new_id, 5, 1, 79.00);
COMMIT;
SELECT * FROM order_items WHERE order_id = @new_id;

-- Test 2: bad quantity, ROLLBACK
START TRANSACTION;
INSERT INTO orders (store_id, channel) VALUES (2, 'KIOSK');
SET @bad_id = LAST_INSERT_ID();
INSERT INTO order_items VALUES (@bad_id, 1, 0, 199.00);
-- ERROR 3819: Check constraint violated
ROLLBACK;
SELECT * FROM orders WHERE order_id = @bad_id;
-- Empty set: the half-made order is gone