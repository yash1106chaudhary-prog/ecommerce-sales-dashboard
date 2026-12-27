-- Indexes on the columns used in joins and filters, created after loading
CREATE INDEX idx_customers_unique   ON customers (customer_unique_id);
CREATE INDEX idx_orders_customer    ON orders (customer_id);
CREATE INDEX idx_orders_status      ON orders (order_status);
CREATE INDEX idx_items_product      ON order_items (product_id);
CREATE INDEX idx_items_seller       ON order_items (seller_id);
CREATE INDEX idx_payments_order     ON order_payments (order_id);
CREATE INDEX idx_reviews_order      ON order_reviews (order_id);
CREATE INDEX idx_geolocation_prefix ON geolocation (geolocation_zip_code_prefix);
