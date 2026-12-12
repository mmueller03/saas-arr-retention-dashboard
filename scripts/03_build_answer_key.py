"""Phase 5: build the answer key a second, separate way, in SQL.

scripts/02_prep_arr_data.py computes everything in Python loops from bookings and
contract dates. This script does not import or read anything from it. It loads the raw
rows into an in-memory SQLite database, uses the course's own "Row ARR" column instead
of recomputing ARR, and answers each question with a SQL query (window functions, CTEs,
a recursive month calendar).

It also reads the course's published summary table and its quarterly ARR totals, so
scripts/04_validate_results.py can compare three sources: Python, SQL and the course.

Writes data/answer_key/*.csv and reports/answer_key.txt.

Usage: python scripts/03_build_answer_key.py
"""

import csv
import sqlite3

import openpyxl

from config import ANSWER_KEY_DIR, PUBLISHED_XLSX, RAW_XLSX, REPORTS, check_raw

QUERIES = {
    # Each customer's ARR on January 1, 2018 to 2024 (contracts active on the day, both ends included).
    "customer_arr_by_year": """
        WITH RECURSIVE years(y) AS (SELECT 2018 UNION ALL SELECT y + 1 FROM years WHERE y < 2024)
        SELECT c.customer_name, y AS year, SUM(c.row_arr) AS arr
        FROM years JOIN contracts c
          ON c.start_date <= printf('%d-01-01', y) AND c.end_date >= printf('%d-01-01', y)
        GROUP BY c.customer_name, y
        HAVING SUM(c.row_arr) > 0
        ORDER BY y, c.customer_name""",

    # The ARR bridge: compare each customer's ARR on one January 1 with the next.
    "waterfall": """
        WITH snap AS ({customer_arr_by_year}),
        pairs AS (
            SELECT y.year AS year,
                   COALESCE((SELECT arr FROM snap s WHERE s.customer_name = y.customer_name AND s.year = y.year), 0) AS before,
                   COALESCE((SELECT arr FROM snap s WHERE s.customer_name = y.customer_name AND s.year = y.year + 1), 0) AS after
            FROM (SELECT DISTINCT s.customer_name, yy.year
                  FROM snap s JOIN (SELECT DISTINCT year FROM snap WHERE year < 2024) yy
                    ON s.year IN (yy.year, yy.year + 1)) y
        )
        SELECT year,
               SUM(before) AS beginning_arr,
               SUM(CASE WHEN before = 0 THEN after ELSE 0 END) AS new_arr,
               SUM(CASE WHEN before > 0 AND after > before THEN after - before ELSE 0 END) AS expansion_arr,
               SUM(CASE WHEN before > 0 AND after > 0 AND after < before THEN after - before ELSE 0 END) AS contraction_arr,
               SUM(CASE WHEN before > 0 AND after = 0 THEN -before ELSE 0 END) AS churn_arr,
               SUM(after) AS ending_arr,
               SUM(CASE WHEN before > 0 THEN 1 ELSE 0 END) AS customers_beginning,
               SUM(CASE WHEN after > 0 THEN 1 ELSE 0 END) AS customers_ending
        FROM pairs GROUP BY year ORDER BY year""",

    # Total ARR on the 1st of every month, January 2018 to August 2024.
    "monthly_arr": """
        WITH RECURSIVE m(d) AS (SELECT '2018-01-01' UNION ALL
                                SELECT date(d, '+1 month') FROM m WHERE d < '2024-08-01')
        SELECT m.d AS month, COALESCE(SUM(c.row_arr), 0) AS arr,
               COUNT(DISTINCT CASE WHEN c.row_arr > 0 THEN c.customer_name END) AS customers
        FROM m LEFT JOIN contracts c ON c.start_date <= m.d AND c.end_date >= m.d
        GROUP BY m.d ORDER BY m.d""",

    # January 1 ARR by product family and by region (contract level).
    "jan_arr_by_family": """
        WITH RECURSIVE years(y) AS (SELECT 2018 UNION ALL SELECT y + 1 FROM years WHERE y < 2024)
        SELECT y AS year, c.product_family, SUM(c.row_arr) AS arr
        FROM years JOIN contracts c
          ON c.start_date <= printf('%d-01-01', y) AND c.end_date >= printf('%d-01-01', y)
        GROUP BY y, c.product_family ORDER BY y, c.product_family""",
    "jan_arr_by_region": """
        WITH RECURSIVE years(y) AS (SELECT 2018 UNION ALL SELECT y + 1 FROM years WHERE y < 2024)
        SELECT y AS year, c.region, SUM(c.row_arr) AS arr
        FROM years JOIN contracts c
          ON c.start_date <= printf('%d-01-01', y) AND c.end_date >= printf('%d-01-01', y)
        GROUP BY y, c.region ORDER BY y, c.region""",

    # Contracts started each year, split by whether the customer was new that day.
    "contract_starts": """
        WITH firsts AS (
            SELECT *, MIN(start_date) OVER (PARTITION BY customer_name) AS first_start FROM contracts)
        SELECT CAST(substr(start_date, 1, 4) AS INTEGER) AS start_year,
               COUNT(*) AS contracts,
               SUM(start_date = first_start) AS contracts_first_time_customers,
               SUM(start_date > first_start) AS contracts_existing_customers,
               COUNT(DISTINCT CASE WHEN start_date = first_start THEN customer_name END) AS first_time_customers
        FROM firsts GROUP BY start_year ORDER BY start_year""",

    # Contracts started each month. A steady fade (not a sudden stop) is evidence against a cut-off export.
    "contract_starts_by_month": """
        SELECT substr(start_date, 1, 7) AS start_month, COUNT(*) AS contracts
        FROM contracts GROUP BY start_month ORDER BY start_month""",

    # Data checks used in the write-up.
    "data_checks": """
        SELECT
          (SELECT COUNT(*) FROM contracts) AS contracts,
          (SELECT COUNT(DISTINCT customer_name) FROM contracts) AS customers,
          (SELECT COUNT(DISTINCT account_owner) FROM contracts) AS account_owners,
          (SELECT MIN(start_date) FROM contracts) AS first_start,
          (SELECT MAX(start_date) FROM contracts) AS last_start,
          (SELECT MAX(end_date) FROM contracts) AS last_end,
          (SELECT COUNT(*) FROM contracts WHERE days = 0) AS same_day_contracts,
          (SELECT COUNT(*) FROM contracts WHERE bookings = 0) AS zero_booking_contracts,
          (SELECT COUNT(*) FROM contracts WHERE end_date > '2024-01-01') AS contracts_ending_after_jan_2024""",
}


def load(con):
    wb = openpyxl.load_workbook(RAW_XLSX, read_only=True, data_only=True)
    rows = list(wb["data"].iter_rows(values_only=True))
    con.execute("""CREATE TABLE contracts (transaction_id INTEGER PRIMARY KEY, customer_name TEXT,
                   start_date TEXT, end_date TEXT, product_family TEXT, region TEXT, bookings REAL,
                   account_owner TEXT, days INTEGER, row_arr REAL)""")
    con.executemany("INSERT INTO contracts VALUES (?,?,?,?,?,?,?,?,?,?)",
                    [(r[0], r[1], r[2].strftime("%Y-%m-%d"), r[3].strftime("%Y-%m-%d"), r[4], r[5], r[6], r[7], r[8], r[9])
                     for r in rows[1:]])


def published():
    """The course's finished summary table, one row per year, plus its quarterly totals."""
    wb = openpyxl.load_workbook(PUBLISHED_XLSX, read_only=True, data_only=True)
    grid = list(wb["C"].iter_rows(min_row=1, max_row=25, values_only=True))
    by_label = {r[0]: r[1:8] for r in grid if r and r[0]}
    years = [d.year for d in by_label["ARR Summary"]]
    names = {"Beginning ARR": "beginning_arr", "New ARR": "new_arr", "Expansion ARR": "expansion_arr",
             "Contraction ARR": "contraction_arr", "Churn ARR": "churn_arr", "Ending ARR": "ending_arr",
             "Gross Retention Rate": "gross_retention_rate", "Net Retention Rate": "net_retention_rate"}
    table = []
    for i, y in enumerate(years):
        row = {"year": y}
        for label, col in names.items():
            v = by_label[label][i]
            row[col] = "" if v is None else v
        table.append(row)
    raw = openpyxl.load_workbook(RAW_XLSX, read_only=True, data_only=True)
    q = list(raw["customer_arr"].iter_rows(min_row=1, max_row=5, values_only=True))
    totals = next(r for r in q if r[0] == "Total ARR")
    dates = next(r for r in q if r[0] == "Customer Name")
    quarterly = [{"month": d.strftime("%Y-%m-%d"), "arr": v} for d, v in zip(dates[1:], totals[1:]) if d]
    return table, quarterly


def save(name, rows):
    ANSWER_KEY_DIR.mkdir(parents=True, exist_ok=True)
    with open(ANSWER_KEY_DIR / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    check_raw()
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    load(con)
    res = {}
    for name, sql in QUERIES.items():
        sql = sql.replace("{customer_arr_by_year}", QUERIES["customer_arr_by_year"].replace("ORDER BY y, c.customer_name", ""))
        res[name] = [dict(r) for r in con.execute(sql)]
        save(name, res[name])
    for w in res["waterfall"]:
        b = w["beginning_arr"]
        w["gross_retention_rate"] = (b + w["contraction_arr"] + w["churn_arr"]) / b
        w["net_retention_rate"] = (b + w["expansion_arr"] + w["contraction_arr"] + w["churn_arr"]) / b
    save("waterfall", res["waterfall"])
    pub, quarterly = published()
    save("published_summary", pub)
    save("published_quarterly", quarterly)

    # Headline findings, from the SQL results only.
    wf = {w["year"]: w for w in res["waterfall"]}
    jan = {y: wf[y]["beginning_arr"] for y in wf} | {2024: wf[2023]["ending_arr"]}
    monthly = res["monthly_arr"]
    peak = max(monthly, key=lambda r: r["arr"])
    starts = {r["start_year"]: r for r in res["contract_starts"]}
    checks = res["data_checks"][0]
    f = [
        ("arr_jan_2022", jan[2022]), ("arr_jan_2024", jan[2024]),
        ("decline_jan_2022_to_jan_2024", 1 - jan[2024] / jan[2022]),
        ("peak_month", peak["month"]), ("peak_month_arr", peak["arr"]),
        ("decline_peak_month_to_jan_2024", 1 - jan[2024] / peak["arr"]),
        ("new_arr_2021", wf[2021]["new_arr"]), ("new_arr_2022", wf[2022]["new_arr"]), ("new_arr_2023", wf[2023]["new_arr"]),
        ("churn_2022", wf[2022]["churn_arr"]), ("contraction_2022", wf[2022]["contraction_arr"]),
        ("lost_2022_churn_plus_contraction", wf[2022]["churn_arr"] + wf[2022]["contraction_arr"]),
        ("churn_2022_share_of_beginning", -wf[2022]["churn_arr"] / wf[2022]["beginning_arr"]),
        ("contracts_2021", starts[2021]["contracts"]), ("contracts_2022", starts[2022]["contracts"]),
        ("contracts_2023", starts[2023]["contracts"]),
        ("contract_drop_2021_to_2022", 1 - starts[2022]["contracts"] / starts[2021]["contracts"]),
        ("first_time_customers_2020", starts[2020]["first_time_customers"]),
        ("first_time_customers_2021", starts[2021]["first_time_customers"]),
        ("first_time_customers_2022", starts[2022]["first_time_customers"]),
        ("first_time_customers_2023", starts.get(2023, {}).get("first_time_customers", 0)),
        ("customers_jan_2022", wf[2022]["customers_beginning"]), ("customers_jan_2024", wf[2023]["customers_ending"]),
        # What changed between 2021 and 2022, and what 2022 would have ended at with 2021's gains
        # (every other 2022 number held fixed: an illustration, not a forecast).
        ("churn_2021", wf[2021]["churn_arr"]),
        ("expansion_2021", wf[2021]["expansion_arr"]), ("expansion_2022", wf[2022]["expansion_arr"]),
        ("churn_increase_2021_to_2022", wf[2021]["churn_arr"] - wf[2022]["churn_arr"]),
        ("expansion_drop_2021_to_2022", wf[2021]["expansion_arr"] - wf[2022]["expansion_arr"]),
        ("new_arr_drop_2021_to_2022", wf[2021]["new_arr"] - wf[2022]["new_arr"]),
        ("scenario_2022_end_actual", wf[2022]["ending_arr"]),
        ("scenario_2022_end_with_2021_new", wf[2022]["ending_arr"] + wf[2021]["new_arr"] - wf[2022]["new_arr"]),
        ("scenario_2022_end_with_2021_expansion", wf[2022]["ending_arr"] + wf[2021]["expansion_arr"] - wf[2022]["expansion_arr"]),
        ("scenario_2022_end_with_2021_new_and_expansion", wf[2022]["ending_arr"] + wf[2021]["new_arr"] - wf[2022]["new_arr"]
         + wf[2021]["expansion_arr"] - wf[2022]["expansion_arr"]),
        ("peak_contract_start_month", max(res["contract_starts_by_month"], key=lambda r: r["contracts"])["start_month"]),
        ("peak_contract_start_month_contracts", max(r["contracts"] for r in res["contract_starts_by_month"])),
    ]
    findings = [{"finding": k, "value": v} for k, v in f]
    save("findings", findings)

    def money(v):
        return f"${v:,.2f}"

    out = ["ANSWER KEY (SQL in SQLite, from the course's Row ARR column)", "=" * 64, ""]
    out.append("Data checks: " + ", ".join(f"{k} {v}" for k, v in checks.items()))
    out += ["", "ARR bridge, January 1 to January 1",
            f"{'year':<6}{'beginning':>15}{'new':>14}{'expansion':>14}{'contraction':>14}{'churn':>15}{'ending':>15}{'gross':>8}{'net':>8}"]
    for w in res["waterfall"]:
        out.append(f"{w['year']:<6}{w['beginning_arr']:>15,.2f}{w['new_arr']:>14,.2f}{w['expansion_arr']:>14,.2f}"
                   f"{w['contraction_arr']:>14,.2f}{w['churn_arr']:>15,.2f}{w['ending_arr']:>15,.2f}"
                   f"{w['gross_retention_rate']:>8.1%}{w['net_retention_rate']:>8.1%}")
    out += ["", "Customers with ARR on January 1: " + ", ".join(
        f"{y} {wf[y]['customers_beginning']:,}" for y in wf) + f", 2024 {wf[2023]['customers_ending']:,}"]
    out += ["", "Contracts started each year (first-time customers' contracts / existing customers' / first-time customers)"]
    for r in res["contract_starts"]:
        out.append(f"  {r['start_year']}  {r['contracts']:>5,}  ({r['contracts_first_time_customers']:,} / "
                   f"{r['contracts_existing_customers']:,} / {r['first_time_customers']:,} customers)")
    out += ["", "January 1 ARR by product family"]
    for r in res["jan_arr_by_family"]:
        out.append(f"  {r['year']}  {r['product_family']:<12}{money(r['arr']):>16}")
    out += ["", "January 1 ARR by region"]
    for r in res["jan_arr_by_region"]:
        out.append(f"  {r['year']}  {r['region']:<14}{money(r['arr']):>16}")
    out += ["", "Monthly ARR, first of the month (every January and the peak)"]
    for r in monthly:
        if r["month"].endswith("-01-01") or r is peak:
            out.append(f"  {r['month']}  {money(r['arr']):>16}  {r['customers']:,} customers" + ("  <- peak" if r is peak else ""))
    out += ["", "Findings"]
    for k, v in f:
        out.append(f"  {k:<36} {v:,.4f}" if isinstance(v, float) else f"  {k:<36} {v}")
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "answer_key.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
