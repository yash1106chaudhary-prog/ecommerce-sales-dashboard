-- Monthly orders and revenue (delivered orders), with growth and trend.
-- Concepts: window functions LAG, moving average with a ROWS frame, running total.

WITH monthly AS (
    SELECT strftime('%Y-%m', o.order_purchase_timestamp) AS month,
           COUNT(DISTINCT o.order_id)                    AS orders,
           SUM(oi.price + oi.freight_value)              AS revenue
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY month
)
SELECT
    month,
    orders,
    ROUND(revenue, 2)                                                     AS revenue,
    ROUND(revenue / orders, 2)                                            AS avg_order_value,
    ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
          / LAG(revenue) OVER (ORDER BY month), 1)                        AS revenue_mom_growth_pct,
    ROUND(AVG(revenue) OVER (ORDER BY month
                             ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS revenue_3m_moving_avg,
    ROUND(SUM(revenue) OVER (ORDER BY month), 2)                          AS cumulative_revenue
FROM monthly
ORDER BY month;
