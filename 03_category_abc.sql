-- Revenue by product category with an ABC (Pareto) classification:
--   A = categories that make up the first 80% of revenue,
--   B = the next 15%, C = the last 5%.
-- Concepts: 4-table join, LEFT JOIN with COALESCE for missing translations,
--           RANK(), share of total with SUM() OVER (), running total.

WITH category_sales AS (
    SELECT COALESCE(t.product_category_name_english,
                    p.product_category_name, 'unknown') AS category,
           COUNT(DISTINCT oi.order_id)                  AS orders,
           COUNT(*)                                     AS items_sold,
           SUM(oi.price)                                AS revenue
    FROM order_items oi
    JOIN orders o   ON o.order_id = oi.order_id AND o.order_status = 'delivered'
    JOIN products p ON p.product_id = oi.product_id
    LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
    GROUP BY category
),
ranked AS (
    SELECT category, orders, items_sold, revenue,
           RANK() OVER (ORDER BY revenue DESC)                  AS revenue_rank,
           revenue / SUM(revenue) OVER ()                       AS revenue_share,
           SUM(revenue) OVER (ORDER BY revenue DESC
                              ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
             / SUM(revenue) OVER ()                             AS cumulative_share
    FROM category_sales
)
SELECT
    category,
    orders,
    items_sold,
    ROUND(revenue, 2)                    AS revenue,
    ROUND(revenue / items_sold, 2)       AS avg_item_price,
    revenue_rank,
    ROUND(100 * revenue_share, 2)        AS revenue_share_pct,
    ROUND(100 * cumulative_share, 2)     AS cumulative_share_pct,
    CASE WHEN cumulative_share - revenue_share < 0.80 THEN 'A'
         WHEN cumulative_share - revenue_share < 0.95 THEN 'B'
         ELSE 'C' END                    AS abc_class
FROM ranked
ORDER BY revenue_rank;
