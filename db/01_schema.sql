DROP TABLE IF EXISTS order_items, orders, menu_items, stores;

CREATE TABLE stores (
  store_id    INT AUTO_INCREMENT PRIMARY KEY,
  store_code  VARCHAR(20)  NOT NULL UNIQUE,
  name        VARCHAR(100) NOT NULL,
  city        VARCHAR(50)  NOT NULL
);

CREATE TABLE menu_items (
  item_id      INT AUTO_INCREMENT PRIMARY KEY,
  name         VARCHAR(100) NOT NULL,
  category     ENUM('BURGER','SIDES','BEVERAGE','DESSERT') NOT NULL,
  item_price   DECIMAL(8,2) NOT NULL CHECK (item_price > 0),
  is_available BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE orders (
  order_id   INT AUTO_INCREMENT PRIMARY KEY,
  store_id   INT NOT NULL,
  channel    ENUM('POS','KIOSK','APP','QR_DINEIN') NOT NULL,
  status     ENUM('PLACED','PREPARING','READY','COMPLETED','CANCELLED')
             NOT NULL DEFAULT 'PLACED',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (store_id) REFERENCES stores(store_id),
  INDEX idx_store_time (store_id, created_at)
);

CREATE TABLE order_items (
  order_id   INT NOT NULL,
  item_id    INT NOT NULL,
  quantity   INT NOT NULL CHECK (quantity > 0),
  unit_price DECIMAL(8,2) NOT NULL,
  PRIMARY KEY (order_id, item_id),
  FOREIGN KEY (order_id) REFERENCES orders(order_id),
  FOREIGN KEY (item_id)  REFERENCES menu_items(item_id)
);