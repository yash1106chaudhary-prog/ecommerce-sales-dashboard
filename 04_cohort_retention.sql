-- Monthly cohort retention.
-- Cohort = month of a person's first delivered order. For each cohort, what share
-- of its customers ordered again 1, 2, 3 ... months later?
-- Uses customer_unique_id (the person), NOT customer_id (which changes every order).
-- Concepts: chained CTEs, MIN() OVER (PARTITION BY ...), date arithmetic, self-join to cohort size.

WITH person_orders AS (
    SELECT c.customer_unique_id,
           strftime('%Y-%m', o.order_purchase_timestamp) AS order_month
    FROM orders o
    JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_status = 'delivered'
),
with_cohort AS (
    SELECT customer_unique_id,
           order_month,
           MIN(order_month) OVER (PARTITION BY customer_unique_id) AS cohort_month
    FROM person_orders
),
activity AS (
    SELECT DISTINCT
           customer_unique_id,
           cohort_month,
           (CAST(substr(order_month, 1, 4) AS INTEGER) - CAST(substr(cohort_month, 1, 4) AS INTEGER)) * 12
         + (CAST(substr(order_month, 6, 2) AS INTEGER) - CAST(substr(cohort_month, 6, 2) AS INTEGER))
             AS months_since_first
    FROM with_cohort
),
cohort_size AS (
    SELECT cohort_month, COUNT(*) AS cohort_customers
    FROM activity
    WHERE months_since_first = 0
    GROUP BY cohort_month
)
SELECT
    a.cohort_month,
    s.cohort_customers,
    a.months_since_first,
    COUNT(*)                                          AS active_customers,
    ROUND(100.0 * COUNT(*) / s.cohort_customers, 2)   AS retention_pct
FROM activity a
JOIN cohort_size s ON s.cohort_month = a.cohort_month
GROUP BY a.cohort_month, s.cohort_customers, a.months_since_first
ORDER BY a.cohort_month, a.months_since_first;
