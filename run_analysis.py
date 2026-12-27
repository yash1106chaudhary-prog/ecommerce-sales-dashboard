"""
Step 2: run the SQL analyses on olist.db and build the outputs.

Outputs in results/:
  *.csv           one table per SQL file in sql/
  *.png           charts
  findings.md     key numbers written out in plain sentences
  dashboard.html  one-page dashboard (KPI tiles, charts, tables); open it in a browser

Run:  python load_data.py   (once)
      python run_analysis.py
"""

import base64
import html
import sqlite3
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # write image files, no window
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.ticker import FuncFormatter

HERE = Path(__file__).resolve().parent
DB = HERE / "olist.db"
SQL = HERE / "sql"
RESULTS = HERE / "results"

# Colours (validated categorical slots 1-3 and a single-hue sequential ramp)
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e5e5e5"
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

MIN_ORDERS_PER_MONTH = 100   # the first and last months of the data are incomplete
MIN_COHORT_SIZE = 100
COHORT_MONTHS_SHOWN = 12


# ---------------------------------------------------------------------------
# Run the SQL files
# ---------------------------------------------------------------------------
def run_queries(con):
    tables = {}
    for path in sorted(SQL.glob("0*.sql")):
        name = path.stem  # e.g. "02_monthly_trend"
        tables[name] = pd.read_sql_query(path.read_text(), con)
        tables[name].to_csv(RESULTS / f"{name}.csv", index=False)
        print(f"{name:<26} {len(tables[name]):>5} rows")
    return tables


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def style_axes(ax, grid_axis="y"):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=TEXT_2, labelsize=9)
    ax.grid(True, axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def title(ax, text):
    ax.set_title(text, color=TEXT, fontsize=11, loc="left", pad=12)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(RESULTS / name, dpi=150)
    plt.close(fig)


def chart_monthly(monthly):
    m = monthly[monthly["orders"] >= MIN_ORDERS_PER_MONTH].copy()
    m["date"] = pd.to_datetime(m["month"] + "-01")
    fig, ax = plt.subplots(figsize=(8, 4.2))
    style_axes(ax)
    ax.plot(m["date"], m["revenue"] / 1e3, color=BLUE, linewidth=2, marker="o", markersize=5,
            markeredgecolor="white", markeredgewidth=1, label="Monthly revenue")
    ax.plot(m["date"], m["revenue_3m_moving_avg"] / 1e3, color=ORANGE, linewidth=2,
            label="3-month moving average")

    peak = m.loc[m["revenue"].idxmax()]
    ax.annotate(f"Peak: {pd.Timestamp(peak['date']):%b %Y}\nR$ {peak['revenue'] / 1e3:,.0f}k",
                (peak["date"], peak["revenue"] / 1e3), xytext=(-8, 8), textcoords="offset points",
                ha="right", va="bottom", color=TEXT, fontsize=9)

    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_ylabel("Revenue (R$ thousand)", color=TEXT_2, fontsize=10)
    ax.legend(frameon=False, fontsize=9, labelcolor=TEXT, loc="upper left")
    ax.set_ylim(0, m["revenue"].max() / 1e3 * 1.2)
    title(ax, "Monthly revenue, delivered orders")
    ax.text(0, -0.16, f"Months with fewer than {MIN_ORDERS_PER_MONTH} orders are left out "
            "(the start and end of the data are incomplete).",
            transform=ax.transAxes, color=TEXT_2, fontsize=8)
    save(fig, "monthly_revenue.png")


def chart_categories(cats, top_n=15):
    top = cats.head(top_n).iloc[::-1]
    colors = top["abc_class"].map({"A": BLUE, "B": ORANGE, "C": AQUA})
    fig, ax = plt.subplots(figsize=(8, 5.2))
    style_axes(ax, grid_axis="x")
    ax.barh(top["category"].str.replace("_", " "), top["revenue_share_pct"], color=colors,
            height=0.7, edgecolor="white", linewidth=2)
    for y, (share, cum) in enumerate(zip(top["revenue_share_pct"], top["cumulative_share_pct"])):
        ax.text(share + 0.15, y, f"{share:.1f}%  (cum. {cum:.0f}%)", va="center", fontsize=8, color=TEXT_2)

    n_a = int((cats["abc_class"] == "A").sum())
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, ORANGE, AQUA)]
    ax.legend(handles, ["A: first 80% of revenue", "B: next 15%", "C: last 5%"],
              frameon=False, fontsize=8, labelcolor=TEXT, loc="lower right")
    ax.set_xlabel("Share of revenue (%)", color=TEXT_2, fontsize=10)
    ax.set_xlim(0, top["revenue_share_pct"].max() * 1.35)
    title(ax, f"Top {top_n} categories: {n_a} of {len(cats)} categories make 80% of revenue")
    save(fig, "category_abc.png")


def last_full_month(monthly):
    """Last month with enough orders to count as complete data."""
    return monthly.loc[monthly["orders"] >= MIN_ORDERS_PER_MONTH, "month"].max()


def cohort_grid(cohorts, end_month):
    """
    Retention table: one row per cohort, one column per month after the first order.
    The SQL returns no row when nobody came back, so those cells become 0.
    Months after the end of the data stay empty (NaN).
    """
    big = cohorts[cohorts["cohort_customers"] >= MIN_COHORT_SIZE]
    grid = (big[big["months_since_first"].between(1, COHORT_MONTHS_SHOWN)]
            .pivot(index="cohort_month", columns="months_since_first", values="retention_pct")
            .reindex(index=sorted(big["cohort_month"].unique()), columns=range(1, COHORT_MONTHS_SHOWN + 1)))
    end = pd.Period(end_month, freq="M")
    for cohort in grid.index:
        months_available = (end - pd.Period(cohort, freq="M")).n
        for m in grid.columns:
            if m <= months_available and pd.isna(grid.at[cohort, m]):
                grid.at[cohort, m] = 0.0
            elif m > months_available:
                grid.at[cohort, m] = float("nan")
    return grid[grid.index < end_month]  # the last month's cohort has no later months yet


def chart_cohorts(grid):
    if grid.empty:
        return
    cmap = LinearSegmentedColormap.from_list("blue_ramp", BLUE_RAMP)
    cmap.set_bad("#f5f5f5")  # months that have not happened yet

    fig, ax = plt.subplots(figsize=(8.5, 0.32 * len(grid) + 1.6))
    vmax = max(float(grid.max().max()), 0.01)
    im = ax.imshow(grid.values, cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
    for i in range(grid.shape[0]):
        for j in range(grid.shape[1]):
            v = grid.iat[i, j]
            if pd.isna(v):
                continue  # month not reached yet
            ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=7,
                    color="white" if v > vmax * 0.55 else TEXT)
    ax.set_xticks(range(len(grid.columns)), grid.columns)
    ax.set_yticks(range(len(grid.index)), grid.index)
    ax.tick_params(colors=TEXT_2, labelsize=8, length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_xlabel("Months after first order", color=TEXT_2, fontsize=10)
    ax.set_ylabel("Cohort (month of first order)", color=TEXT_2, fontsize=10)
    cbar = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cbar.set_label("% of cohort ordering again", color=TEXT_2, fontsize=9)
    cbar.ax.tick_params(colors=TEXT_2, labelsize=8)
    cbar.outline.set_visible(False)
    title(ax, "Cohort retention: share of each cohort that orders again")
    save(fig, "cohort_retention.png")


def chart_delivery(buckets):
    labels = [f"{b.split('. ', 1)[1]}\n({s:.1f}% of orders)"
              for b, s in zip(buckets["delivery_bucket"], buckets["share_of_orders_pct"])]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    style_axes(ax)
    bars = ax.bar(labels, buckets["avg_review_score"], color=BLUE, width=0.6)
    for bar, score in zip(bars, buckets["avg_review_score"]):
        ax.text(bar.get_x() + bar.get_width() / 2, score + 0.08, f"{score:.2f}",
                ha="center", va="bottom", fontsize=9, color=TEXT)
    ax.set_ylim(0, 5.4)
    ax.set_ylabel("Average review score (1-5)", color=TEXT_2, fontsize=10)
    ax.tick_params(axis="x", labelsize=8)
    title(ax, "Late deliveries get much worse reviews")
    save(fig, "delivery_vs_review.png")


def chart_states(states, top_n=12):
    top = states.head(top_n).sort_values("avg_delivery_days")
    fig, ax = plt.subplots(figsize=(8, 4.6))
    style_axes(ax, grid_axis="x")
    ax.barh(top["state"], top["avg_delivery_days"], color=BLUE, height=0.7)
    for y, (days, late) in enumerate(zip(top["avg_delivery_days"], top["late_pct"])):
        ax.text(days + 0.2, y, f"{days:.1f} days  |  {late:.0f}% late", va="center", fontsize=8, color=TEXT_2)
    ax.set_xlim(0, top["avg_delivery_days"].max() * 1.35)
    ax.set_xlabel("Average days from purchase to delivery", color=TEXT_2, fontsize=10)
    title(ax, f"Delivery time in the {top_n} states with the most orders")
    save(fig, "state_delivery.png")


# ---------------------------------------------------------------------------
# Findings and dashboard
# ---------------------------------------------------------------------------
def write_findings(t):
    k = t["01_kpis"].iloc[0]
    monthly = t["02_monthly_trend"]
    full = monthly[monthly["orders"] >= MIN_ORDERS_PER_MONTH]
    peak = full.loc[full["revenue"].idxmax()]
    cats = t["03_category_abc"]
    n_a = int((cats["abc_class"] == "A").sum())
    month1 = cohort_grid(t["04_cohort_retention"], last_full_month(monthly))[1].dropna()
    buckets = t["05_delivery_vs_reviews"].set_index("delivery_bucket")
    on_time, worst = buckets.iloc[0], buckets.iloc[-1]
    states = t["06_state_logistics"].head(10)
    slow, fast = states.loc[states["avg_delivery_days"].idxmax()], states.loc[states["avg_delivery_days"].idxmin()]

    lines = [
        "# Key findings",
        "",
        "_Generated by `run_analysis.py` from the Olist data. Numbers are for delivered orders._",
        "",
        "## Business size",
        f"- {k['delivered_orders']:,.0f} delivered orders from {k['unique_customers']:,.0f} customers, "
        f"R$ {k['revenue']:,.0f} revenue (items + freight).",
        f"- Average order value: R$ {k['avg_order_value']:,.2f}. Freight is {k['freight_share_pct']:.1f}% of revenue.",
        f"- Revenue peaked in {pd.Timestamp(peak['month'] + '-01'):%B %Y} at R$ {peak['revenue']:,.0f} "
        f"({peak['orders']:,.0f} orders).",
        "",
        "## Products",
        f"- {n_a} of {len(cats)} categories make 80% of revenue (class A).",
        f"- The top category, {cats.iloc[0]['category'].replace('_', ' ')}, brings "
        f"{cats.iloc[0]['revenue_share_pct']:.1f}% of revenue.",
        "",
        "## Customers",
        f"- Only {k['repeat_customer_pct']:.1f}% of customers ever placed a second delivered order.",
        f"- On average {month1.mean():.2f}% of a cohort orders again in the month after "
        f"its first order (cohorts with at least {MIN_COHORT_SIZE} customers).",
        "",
        "## Delivery and reviews",
        f"- {k['late_delivery_pct']:.1f}% of orders arrived after the estimated date. "
        f"Average delivery time: {k['avg_delivery_days']:.1f} days.",
        f"- On-time orders average {on_time['avg_review_score']:.2f} stars; orders 15+ days late average "
        f"{worst['avg_review_score']:.2f}.",
        f"- 1-2 star reviews rise from {on_time['pct_1_or_2_star']:.1f}% (on time) to "
        f"{worst['pct_1_or_2_star']:.1f}% (15+ days late).",
        f"- Among the 10 states with the most orders, {slow['state']} is slowest "
        f"({slow['avg_delivery_days']:.1f} days, {slow['late_pct']:.0f}% late) and {fast['state']} fastest "
        f"({fast['avg_delivery_days']:.1f} days).",
        "",
    ]
    (RESULTS / "findings.md").write_text("\n".join(lines), encoding="utf-8")
    return k


def img_tag(name, alt):
    data = base64.b64encode((RESULTS / name).read_bytes()).decode()
    return f'<img src="data:image/png;base64,{data}" alt="{html.escape(alt)}">'


def table_html(df, columns, headers):
    head = "".join(f"<th>{h}</th>" for h in headers)
    rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(str(v))}</td>" for v in r) + "</tr>"
        for r in df[columns].itertuples(index=False)
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>"


def build_dashboard(t, k):
    tiles = [
        ("Delivered orders", f"{k['delivered_orders']:,.0f}"),
        ("Customers", f"{k['unique_customers']:,.0f}"),
        ("Revenue", f"R$ {k['revenue'] / 1e6:,.2f}M"),
        ("Avg order value", f"R$ {k['avg_order_value']:,.0f}"),
        ("Avg delivery time", f"{k['avg_delivery_days']:.1f} days"),
        ("Late deliveries", f"{k['late_delivery_pct']:.1f}%"),
        ("Avg review", f"{k['avg_review_score']:.2f} / 5"),
        ("Repeat customers", f"{k['repeat_customer_pct']:.1f}%"),
    ]
    tiles_html = "".join(f'<div class="tile"><div class="label">{l}</div><div class="value">{v}</div></div>'
                         for l, v in tiles)

    cats = t["03_category_abc"].head(10).copy()
    cats["category"] = cats["category"].str.replace("_", " ")
    cats["revenue"] = cats["revenue"].map(lambda v: f"{v:,.0f}")
    buckets = t["05_delivery_vs_reviews"].copy()
    buckets["delivery_bucket"] = buckets["delivery_bucket"].str.split(". ", n=1).str[1]
    buckets["orders"] = buckets["orders"].map(lambda v: f"{v:,}")

    charts = [("monthly_revenue.png", "Monthly revenue"), ("category_abc.png", "Revenue by category"),
              ("delivery_vs_review.png", "Delivery delay vs review score"),
              ("state_delivery.png", "Delivery time by state")]
    if (RESULTS / "cohort_retention.png").exists():
        charts.append(("cohort_retention.png", "Cohort retention"))
    charts_html = "".join(f'<div class="card">{img_tag(n, a)}</div>' for n, a in charts)

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>E-commerce Sales &amp; Customer Dashboard</title>
<style>
  body {{ margin: 0; background: #f7f7f7; color: {TEXT};
         font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
  main {{ max-width: 1200px; margin: 0 auto; padding: 32px 24px 48px; }}
  h1 {{ font-size: 24px; margin: 0 0 4px; }}
  h2 {{ font-size: 16px; margin: 32px 0 12px; }}
  .sub {{ color: {TEXT_2}; font-size: 14px; margin: 0 0 24px; }}
  .tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }}
  .tile {{ background: #fff; border: 1px solid {GRID}; border-radius: 8px; padding: 14px 16px; }}
  .label {{ color: {TEXT_2}; font-size: 13px; }}
  .value {{ font-size: 24px; font-weight: 600; margin-top: 4px; font-variant-numeric: tabular-nums; }}
  .charts {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(520px, 1fr)); gap: 16px; }}
  .card {{ background: #fff; border: 1px solid {GRID}; border-radius: 8px; padding: 12px; }}
  .card img {{ width: 100%; height: auto; display: block; }}
  .tables {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 16px; }}
  table {{ width: 100%; border-collapse: collapse; background: #fff; font-size: 13px;
           border: 1px solid {GRID}; border-radius: 8px; }}
  th, td {{ padding: 8px 10px; text-align: left; border-bottom: 1px solid {GRID}; }}
  th {{ color: {TEXT_2}; font-weight: 500; }}
  td {{ font-variant-numeric: tabular-nums; }}
  footer {{ color: {TEXT_2}; font-size: 12px; margin-top: 32px; }}
</style>
</head>
<body>
<main>
  <h1>E-commerce Sales &amp; Customer Dashboard</h1>
  <p class="sub">Olist Brazilian e-commerce data, 2016-2018. Delivered orders only. Currency: Brazilian real (R$).</p>
  <div class="tiles">{tiles_html}</div>
  <h2>Charts</h2>
  <div class="charts">{charts_html}</div>
  <h2>Tables</h2>
  <div class="tables">
    <div>{table_html(cats, ["revenue_rank", "category", "revenue", "revenue_share_pct", "abc_class"],
                     ["Rank", "Category", "Revenue (R$)", "Share %", "ABC"])}</div>
    <div>{table_html(buckets, ["delivery_bucket", "orders", "avg_review_score", "pct_1_or_2_star"],
                     ["Delivery", "Orders", "Avg review", "1-2 star %"])}</div>
  </div>
  <footer>Built with SQL (SQLite) and Python by run_analysis.py. Source tables: results/*.csv.</footer>
</main>
</body>
</html>
"""
    (RESULTS / "dashboard.html").write_text(page, encoding="utf-8")


def main():
    if not DB.exists():
        sys.exit("olist.db not found. Run load_data.py first.")
    RESULTS.mkdir(exist_ok=True)
    con = sqlite3.connect(DB)
    t = run_queries(con)
    con.close()

    chart_monthly(t["02_monthly_trend"])
    chart_categories(t["03_category_abc"])
    chart_cohorts(cohort_grid(t["04_cohort_retention"], last_full_month(t["02_monthly_trend"])))
    chart_delivery(t["05_delivery_vs_reviews"])
    chart_states(t["06_state_logistics"])
    k = write_findings(t)
    build_dashboard(t, k)
    print(f"\nCharts, findings.md and dashboard.html written to {RESULTS}")


if __name__ == "__main__":
    main()
