-- Does late delivery hurt customer reviews?
-- Days late = delivered date minus estimated delivery date (negative = early).
-- Concepts: CASE buckets, date arithmetic with julianday(), window over an aggregate.

WITH delivered AS (
    SELECT order_id,
           julianday(DATE(order_delivered_customer_date))
             - julianday(DATE(order_estimated_delivery_date))  AS days_late,
           julianday(order_delivered_customer_date)
             - julianday(order_purchase_timestamp)             AS delivery_days
    FROM orders
    WHERE order_status = 'delivered'
      AND order_delivered_customer_date IS NOT NULL
),
review_per_order AS (
    SELECT order_id, AVG(review_score) AS review_score
    FROM order_reviews
    GROUP BY order_id
),
bucketed AS (
    SELECT d.days_late, d.delivery_days, r.review_score,
           CASE WHEN d.days_late <= 0  THEN '1. On time or early'
                WHEN d.days_late <= 3  THEN '2. 1-3 days late'
                WHEN d.days_late <= 7  THEN '3. 4-7 days late'
                WHEN d.days_late <= 14 THEN '4. 8-14 days late'
                ELSE                        '5. 15+ days late' END AS delivery_bucket
    FROM delivered d
    JOIN review_per_order r ON r.order_id = d.order_id
)
SELECT
    delivery_bucket,
    COUNT(*)                                                AS orders,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)      AS share_of_orders_pct,
    ROUND(AVG(review_score), 2)                             AS avg_review_score,
    ROUND(100.0 * AVG(review_score <= 2), 1)                AS pct_1_or_2_star,
    ROUND(AVG(delivery_days), 1)                            AS avg_delivery_days
FROM bucketed
GROUP BY delivery_bucket
ORDER BY delivery_bucket;
