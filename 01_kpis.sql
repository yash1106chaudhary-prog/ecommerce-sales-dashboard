-- Headline KPIs, counted on delivered orders only.
-- Revenue = item price + freight, from order_items.
-- "Late" = delivered after the estimated delivery DATE (time of day ignored).
-- Concepts: CTEs, LEFT JOIN, scalar subqueries, conditional averages.

WITH delivered AS (
    SELECT order_id, customer_id, order_purchase_timestamp,
           order_delivered_customer_date, order_estimated_delivery_date
    FROM orders
    WHERE order_status = 'delivered'
      AND order_delivered_customer_date IS NOT NULL
),
order_value AS (
    SELECT order_id,
           SUM(price)         AS product_value,
           SUM(freight_value) AS freight_value
    FROM order_items
    GROUP BY order_id
),
review_per_order AS (          -- a few orders have more than one review
    SELECT order_id, AVG(review_score) AS review_score
    FROM order_reviews
    GROUP BY order_id
),
orders_per_person AS (         -- customer_unique_id is the real person
    SELECT c.customer_unique_id, COUNT(*) AS n_orders
    FROM delivered d
    JOIN customers c ON c.customer_id = d.customer_id
    GROUP BY c.customer_unique_id
)
SELECT
    COUNT(*)                                                          AS delivered_orders,
    (SELECT COUNT(*) FROM orders_per_person)                          AS unique_customers,
    ROUND(SUM(v.product_value + v.freight_value), 2)                  AS revenue,
    ROUND(SUM(v.product_value + v.freight_value) / COUNT(*), 2)       AS avg_order_value,
    ROUND(100.0 * SUM(v.freight_value)
          / SUM(v.product_value + v.freight_value), 2)                AS freight_share_pct,
    ROUND(AVG(julianday(d.order_delivered_customer_date)
              - julianday(d.order_purchase_timestamp)), 1)            AS avg_delivery_days,
    ROUND(100.0 * AVG(DATE(d.order_delivered_customer_date)
                      > DATE(d.order_estimated_delivery_date)), 2)    AS late_delivery_pct,
    ROUND(AVG(r.review_score), 2)                                     AS avg_review_score,
    ROUND(100.0 * (SELECT COUNT(*) FROM orders_per_person WHERE n_orders > 1)
          / (SELECT COUNT(*) FROM orders_per_person), 2)              AS repeat_customer_pct
FROM delivered d
JOIN order_value v           ON v.order_id = d.order_id
LEFT JOIN review_per_order r ON r.order_id = d.order_id;
