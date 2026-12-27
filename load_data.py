"""
Step 1: load the 9 Olist CSV files into a SQLite database (olist.db).

Download the dataset first (free Kaggle account needed):
  https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
and put the 9 CSV files in data/raw/.

Run:  python load_data.py
"""

import sqlite3
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RAW = HERE / "data" / "raw"
DB = HERE / "olist.db"
SQL = HERE / "sql"

# table name in our database -> CSV file name in the Olist download
FILES = {
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
    "geolocation": "olist_geolocation_dataset.csv",
}


def main():
    missing = [f for f in FILES.values() if not (RAW / f).exists()]
    if missing:
        sys.exit("Missing files in data/raw/:\n  " + "\n  ".join(missing)
                 + "\nDownload them from https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce")

    con = sqlite3.connect(DB)
    con.executescript((SQL / "schema.sql").read_text())

    for table, filename in FILES.items():
        # Read everything as text so IDs and zip codes keep their leading zeros.
        # SQLite converts numbers to REAL/INTEGER based on the column types in schema.sql.
        # utf-8-sig drops the byte-order mark that one of the Olist files starts with.
        df = pd.read_csv(RAW / filename, dtype=str, encoding="utf-8-sig")
        columns = [row[1] for row in con.execute(f"PRAGMA table_info({table})")]
        df[columns].to_sql(table, con, if_exists="append", index=False, chunksize=10_000)
        print(f"{table:<22} {len(df):>9,} rows")

    con.executescript((SQL / "indexes.sql").read_text())
    con.commit()

    # Quick data-quality checks
    checks = {
        "orders without any items":
            "SELECT COUNT(*) FROM orders o WHERE NOT EXISTS "
            "(SELECT 1 FROM order_items i WHERE i.order_id = o.order_id)",
        "delivered orders without a delivery date":
            "SELECT COUNT(*) FROM orders WHERE order_status = 'delivered' "
            "AND order_delivered_customer_date IS NULL",
        "products without a category":
            "SELECT COUNT(*) FROM products WHERE product_category_name IS NULL",
        "customers (people) with more than one order":
            "SELECT COUNT(*) FROM (SELECT customer_unique_id FROM customers "
            "GROUP BY customer_unique_id HAVING COUNT(*) > 1)",
    }
    print("\nData-quality checks")
    for label, query in checks.items():
        print(f"  {label:<45} {con.execute(query).fetchone()[0]:>7,}")

    con.close()
    print(f"\nDatabase written to {DB}")


if __name__ == "__main__":
    main()
