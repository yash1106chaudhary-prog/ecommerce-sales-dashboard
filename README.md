# E-commerce Sales & Customer Dashboard (SQL)

SQL analysis of about **100,000 real e-commerce orders across 9 relational tables** from the [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (2016–2018). The data is loaded into SQLite, analysed with six SQL queries (joins, CTEs, window functions, cohort analysis), and turned into charts and a one-page dashboard with Python.

Author: Yash Chaudhary, B.Tech Mechanical Engineering, IIT Delhi

![Monthly revenue](results/monthly_revenue.png)

---

## Questions answered

| # | SQL file | Question | SQL concepts used |
|---|---|---|---|
| 1 | `01_kpis.sql` | How big is the business? Orders, customers, revenue, delivery time, late share, reviews, repeat rate | CTEs, `LEFT JOIN`, scalar subqueries, conditional averages |
| 2 | `02_monthly_trend.sql` | How did revenue grow month by month? | `LAG()`, moving average with a `ROWS` frame, running total |
| 3 | `03_category_abc.sql` | Which categories bring the revenue? (ABC / Pareto analysis) | 4-table join, `COALESCE`, `RANK()`, `SUM() OVER ()`, running share |
| 4 | `04_cohort_retention.sql` | Do customers come back? | Chained CTEs, `MIN() OVER (PARTITION BY ...)`, date arithmetic |
| 5 | `05_delivery_vs_reviews.sql` | Does late delivery hurt reviews? | `CASE` buckets, `julianday()`, window over an aggregate |
| 6 | `06_state_logistics.sql` | Which states get slow or late deliveries? | Multi-table joins, `RANK()` over an aggregate |

## Key findings

The key numbers are written to [`results/findings.md`](results/findings.md) every time `run_analysis.py` runs, so they always match the data.

## Dashboard

`run_analysis.py` writes `results/dashboard.html`: KPI tiles, five charts and two tables on one page. Open it in any browser.

| | |
|---|---|
| ![Categories](results/category_abc.png) | ![Delivery vs reviews](results/delivery_vs_review.png) |
| ![States](results/state_delivery.png) | ![Cohorts](results/cohort_retention.png) |

---

## Data model

The 9 CSV files become 9 tables (`sql/schema.sql`):

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    ORDERS ||--o{ ORDER_PAYMENTS : "paid by"
    ORDERS ||--o{ ORDER_REVIEWS : "reviewed in"
    PRODUCTS ||--o{ ORDER_ITEMS : "sold as"
    SELLERS ||--o{ ORDER_ITEMS : ships
    CATEGORY_TRANSLATION ||--o{ PRODUCTS : names
    GEOLOCATION }o--o{ CUSTOMERS : "zip prefix"
```

| Table | One row per | Key |
|---|---|---|
| `orders` | order | `order_id` |
| `customers` | order's customer record | `customer_id` (the person is `customer_unique_id`) |
| `order_items` | item in an order | `order_id` + `order_item_id` |
| `order_payments` | payment of an order | none (an order can be paid in parts) |
| `order_reviews` | review | none (a few duplicates in the source) |
| `products` | product | `product_id` |
| `sellers` | seller | `seller_id` |
| `category_translation` | category | `product_category_name` |
| `geolocation` | zip-prefix location point | none (many points per prefix) |

## Data quirks handled

- **`customer_id` is not the customer.** Olist creates a new `customer_id` for every order. Repeat-purchase and cohort analysis use `customer_unique_id`, otherwise every customer looks like a one-time buyer.
- **Some orders have more than one review**, so reviews are averaged per order before joining. Joining them directly would double-count those orders.
- **"Late" compares dates, not timestamps.** The estimated delivery date has no time of day, so a parcel delivered at 3 pm on the promised day counts as on time.
- **Missing category translations:** a few categories have no English name and some products have no category. `COALESCE` keeps them as their Portuguese name or `unknown` instead of dropping their revenue.
- **Incomplete months:** the first months of 2016 and the last weeks of 2018 have very few orders. Charts leave out months with fewer than 100 orders.
- **Revenue** = item price + freight, delivered orders only.

---

## How to run

1. Download the dataset from [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (free account needed) and put the 9 CSV files in `data/raw/`.
2. Install the two packages (SQLite comes with Python):
   ```bash
   pip install -r requirements.txt
   ```
3. Load the data, then run the analysis:
   ```bash
   python load_data.py      # builds olist.db and prints data-quality checks
   python run_analysis.py   # writes CSVs, charts, findings.md and dashboard.html to results/
   ```

You can also open `olist.db` in [DB Browser for SQLite](https://sqlitebrowser.org/) and run the `.sql` files one by one.

## Project structure

```
├── data/raw/              the 9 Olist CSV files go here (not committed)
├── sql/
│   ├── schema.sql         table definitions and keys
│   ├── indexes.sql        indexes for the join columns
│   └── 01_ ... 06_*.sql   the six analyses
├── load_data.py           CSV -> SQLite, with data-quality checks
├── run_analysis.py        runs the SQL, makes charts, findings and dashboard
└── results/               outputs (generated)
```

## Ideas to extend

- Rebuild the dashboard in Power BI using the CSVs in `results/`.
- Seller performance: which sellers cause most late deliveries?
- RFM segmentation of customers with `NTILE()`.
- Forecast monthly demand for the top categories.
