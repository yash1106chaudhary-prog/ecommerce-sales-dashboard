-- Data model for the Olist Brazilian e-commerce dataset (9 tables).
--
-- Grain of each table:
--   orders          one row per order
--   customers       one row per customer_id. Olist gives a NEW customer_id to every order,
--                   so the real person is customer_unique_id.
--   order_items     one row per item in an order (order_id + order_item_id)
--   order_payments  one row per payment of an order (an order can be paid in parts)
--   order_reviews   one row per review (a few orders have more than one review,
--                   and a few review_ids repeat, so this table has no primary key)
--   products        one row per product
--   sellers         one row per seller
--   category_translation  Portuguese -> English category names
--   geolocation     zip-code prefix -> lat/lng (many rows per prefix, no primary key)

DROP TABLE IF EXISTS geolocation;
DROP TABLE IF EXISTS category_translation;
DROP TABLE IF EXISTS order_reviews;
DROP TABLE IF EXISTS order_payments;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS sellers;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id              TEXT PRIMARY KEY,
    customer_unique_id       TEXT NOT NULL,
    customer_zip_code_prefix TEXT,
    customer_city            TEXT,
    customer_state           TEXT
);

CREATE TABLE sellers (
    seller_id              TEXT PRIMARY KEY,
    seller_zip_code_prefix TEXT,
    seller_city            TEXT,
    seller_state           TEXT
);

CREATE TABLE products (
    product_id                 TEXT PRIMARY KEY,
    product_category_name      TEXT,
    product_name_lenght        REAL,   -- spelling as in the source data
    product_description_lenght REAL,
    product_photos_qty         REAL,
    product_weight_g           REAL,
    product_length_cm          REAL,
    product_height_cm          REAL,
    product_width_cm           REAL
);

CREATE TABLE orders (
    order_id                      TEXT PRIMARY KEY,
    customer_id                   TEXT NOT NULL REFERENCES customers (customer_id),
    order_status                  TEXT,
    order_purchase_timestamp      TEXT,   -- 'YYYY-MM-DD HH:MM:SS'
    order_approved_at             TEXT,
    order_delivered_carrier_date  TEXT,
    order_delivered_customer_date TEXT,
    order_estimated_delivery_date TEXT
);

CREATE TABLE order_items (
    order_id            TEXT NOT NULL REFERENCES orders (order_id),
    order_item_id       INTEGER NOT NULL,
    product_id          TEXT REFERENCES products (product_id),
    seller_id           TEXT REFERENCES sellers (seller_id),
    shipping_limit_date TEXT,
    price               REAL,
    freight_value       REAL,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE order_payments (
    order_id             TEXT NOT NULL REFERENCES orders (order_id),
    payment_sequential   INTEGER,
    payment_type         TEXT,
    payment_installments INTEGER,
    payment_value        REAL
);

CREATE TABLE order_reviews (
    review_id               TEXT,
    order_id                TEXT NOT NULL REFERENCES orders (order_id),
    review_score            INTEGER,
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    TEXT,
    review_answer_timestamp TEXT
);

CREATE TABLE category_translation (
    product_category_name         TEXT PRIMARY KEY,
    product_category_name_english TEXT
);

CREATE TABLE geolocation (
    geolocation_zip_code_prefix TEXT,
    geolocation_lat             REAL,
    geolocation_lng             REAL,
    geolocation_city            TEXT,
    geolocation_state           TEXT
);
