-- Logistics performance by customer state: delivery time, late share, freight burden.
-- Concepts: joins across orders, customers and items; RANK() over an aggregate.

WITH delivered AS (
    SELECT o.order_id,
           c.customer_state,
           julianday(o.order_delivered_customer_date)
             - julianday(o.order_purchase_timestamp)                    AS delivery_days,
           DATE(o.order_delivered_customer_date)
             > DATE(o.order_estimated_delivery_date)                    AS is_late
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
),
order_value AS (
    SELECT order_id, SUM(price) AS product_value, SUM(freight_value) AS freight
    FROM order_items
    GROUP BY order_id
)
SELECT
    d.customer_state                                         AS state,
    COUNT(*)                                                 AS orders,
    RANK() OVER (ORDER BY COUNT(*) DESC)                     AS rank_by_orders,
    ROUND(SUM(v.product_value + v.freight), 2)               AS revenue,
    ROUND(AVG(d.delivery_days), 1)                           AS avg_delivery_days,
    ROUND(100.0 * AVG(d.is_late), 1)                         AS late_pct,
    ROUND(100.0 * SUM(v.freight) / SUM(v.product_value), 1)  AS freight_to_price_pct
FROM delivered d
JOIN order_value v ON v.order_id = d.order_id
GROUP BY d.customer_state
ORDER BY orders DESC;
