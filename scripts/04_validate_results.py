"""Phase 5: data validation. Compare the Python results with the SQL answer key and the course.

Three sources have to agree:
  1. data/processed/       Python loops over bookings and dates (scripts/02)
  2. data/answer_key/      SQL over the course's own Row ARR column (scripts/03)
  3. the course's published summary table and quarterly totals

Plus rules that must hold on every row (the bridge adds up, one year's end is the next
year's start, gross retention never passes 100%, the parts add up to the total).

Writes reports/validation_report.txt. Exit code 1 if any check fails.

Usage: python scripts/04_validate_results.py            run the checks
       python scripts/04_validate_results.py --self-test   change one number on purpose and
                                                         confirm the checks catch it
"""

import collections
import csv
import sys

from config import ANSWER_KEY_DIR, PROCESSED, REPORTS

MONEY_TOL = 0.01    # Python rounds each result to the cent
RATE_TOL = 0.0001   # Python rounds rates to four places
PUBLISHED_TOL = 0.01


def read(folder, name):
    with open(folder / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


class Checks:
    def __init__(self):
        self.lines, self.failed, self.total = [], 0, 0

    def check(self, name, ok, detail=""):
        self.total += 1
        self.failed += not ok
        self.lines.append(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))

    def section(self, title):
        self.lines += ["", title, "-" * len(title)]


def run(tamper=False):
    c = Checks()
    py_wf = {int(r["year"]): r for r in read(PROCESSED, "arr_waterfall_by_year.csv")}
    if tamper:  # self-test: nudge one value by a single cent more than the tolerance allows
        py_wf[2022]["new_arr"] = str(float(py_wf[2022]["new_arr"]) + 0.02)
    sql_wf = {int(r["year"]): r for r in read(ANSWER_KEY_DIR, "waterfall.csv")}
    pub = {int(r["year"]): r for r in read(ANSWER_KEY_DIR, "published_summary.csv")}
    money_cols = ["beginning_arr", "new_arr", "expansion_arr", "contraction_arr", "churn_arr", "ending_arr"]
    rate_cols = ["gross_retention_rate", "net_retention_rate"]

    c.section("1. ARR bridge: Python against SQL")
    c.check("same years", sorted(py_wf) == sorted(sql_wf), f"{sorted(py_wf)}")
    for y in sorted(py_wf):
        worst = max(abs(float(py_wf[y][k]) - float(sql_wf[y][k])) for k in money_cols)
        c.check(f"{y} money columns within ${MONEY_TOL}", worst <= MONEY_TOL, f"largest gap ${worst:.4f}")
        worst = max(abs(float(py_wf[y][k]) - float(sql_wf[y][k])) for k in rate_cols)
        c.check(f"{y} retention rates within {RATE_TOL}", worst <= RATE_TOL, f"largest gap {worst:.6f}")
        same = all(int(py_wf[y][k]) == int(sql_wf[y][k]) for k in ("customers_beginning", "customers_ending"))
        c.check(f"{y} customer counts identical", same,
                f"{py_wf[y]['customers_beginning']}->{py_wf[y]['customers_ending']} vs "
                f"{sql_wf[y]['customers_beginning']}->{sql_wf[y]['customers_ending']}")

    c.section("2. ARR bridge: Python against the course's published table")
    for y in sorted(py_wf):
        worst = max(abs(float(py_wf[y][k]) - float(pub[y][k])) for k in money_cols)
        c.check(f"{y} matches published money columns within ${PUBLISHED_TOL}", worst <= PUBLISHED_TOL,
                f"largest gap ${worst:.4f}")
        worst = max(abs(float(py_wf[y][k]) - float(pub[y][k])) for k in rate_cols)
        c.check(f"{y} matches published retention rates", worst <= RATE_TOL, f"largest gap {worst:.6f}")
    c.check("January 2024 ARR matches published", abs(float(py_wf[2023]["ending_arr"]) - float(pub[2024]["beginning_arr"])) <= PUBLISHED_TOL)

    c.section("3. Rules on every year")
    for y in sorted(py_wf):
        r = {k: float(py_wf[y][k]) for k in money_cols + rate_cols}
        gap = r["beginning_arr"] + r["new_arr"] + r["expansion_arr"] + r["contraction_arr"] + r["churn_arr"] - r["ending_arr"]
        c.check(f"{y} bridge adds up (begin + moves = end)", abs(gap) <= 0.05, f"gap ${gap:.4f}")
        c.check(f"{y} signs right (gains >= 0, losses <= 0)",
                r["new_arr"] >= 0 and r["expansion_arr"] >= 0 and r["contraction_arr"] <= 0 and r["churn_arr"] <= 0)
        c.check(f"{y} gross retention between 0 and 100%, net >= gross",
                0 <= r["gross_retention_rate"] <= 1 and r["net_retention_rate"] >= r["gross_retention_rate"])
        if y + 1 in py_wf:
            c.check(f"{y} ending ARR = {y + 1} beginning ARR", py_wf[y]["ending_arr"] == py_wf[y + 1]["beginning_arr"])

    c.section("4. Customer ARR on each January 1: Python against SQL, customer by customer")
    py_c = {(r["customer_name"], int(r["year"])): float(r["arr"]) for r in read(PROCESSED, "customer_arr_by_year.csv")
            if float(r["arr"]) > 0}
    sql_c = {(r["customer_name"], int(r["year"])): float(r["arr"]) for r in read(ANSWER_KEY_DIR, "customer_arr_by_year.csv")}
    c.check("same customer-year pairs", set(py_c) == set(sql_c), f"{len(py_c):,} vs {len(sql_c):,}")
    worst = max(abs(py_c[k] - sql_c[k]) for k in set(py_c) & set(sql_c))
    c.check(f"every customer's ARR within ${MONEY_TOL}", worst <= MONEY_TOL, f"largest gap ${worst:.4f}")

    c.section("5. Monthly ARR (trend line): Python against SQL and the course's quarterly totals")
    seg = read(PROCESSED, "arr_monthly_by_segment.csv")
    py_m = collections.defaultdict(float)
    for r in seg:
        py_m[r["month"]] += float(r["arr"])
    sql_m = {r["month"]: float(r["arr"]) for r in read(ANSWER_KEY_DIR, "monthly_arr.csv")}
    c.check("same months", set(py_m) == set(sql_m), f"{len(py_m)} vs {len(sql_m)}")
    worst = max(abs(py_m[m] - sql_m[m]) for m in sql_m)
    c.check("every month within $0.05 (segments rounded to the cent)", worst <= 0.05, f"largest gap ${worst:.4f}")
    quarterly = read(ANSWER_KEY_DIR, "published_quarterly.csv")
    worst = max(abs(py_m[q["month"]] - float(q["arr"])) for q in quarterly)
    c.check(f"all {len(quarterly)} published quarterly totals matched", worst <= 0.05, f"largest gap ${worst:.4f}")
    jan = {int(m[:4]): v for m, v in py_m.items() if m.endswith("-01-01")}
    worst = max(abs(jan[y] - float(py_wf[y]["beginning_arr"])) for y in py_wf)
    c.check("January months equal the bridge's beginning ARR", worst <= 0.05, f"largest gap ${worst:.4f}")

    c.section("6. January 1 ARR by product family and region: Python against SQL")
    for col, key in (("product_family", "jan_arr_by_family.csv"), ("region", "jan_arr_by_region.csv")):
        py_s = collections.defaultdict(float)
        for r in seg:
            if r["month"].endswith("-01-01"):
                py_s[(int(r["year"]), r[col])] += float(r["arr"])
        sql_s = {(int(r["year"]), r[col]): float(r["arr"]) for r in read(ANSWER_KEY_DIR, key)}
        c.check(f"{col}: same groups", set(py_s) == set(sql_s), f"{len(py_s)} vs {len(sql_s)}")
        worst = max(abs(py_s[k] - sql_s[k]) for k in sql_s)
        c.check(f"{col}: every group within $0.05", worst <= 0.05, f"largest gap ${worst:.4f}")

    c.section("7. Contracts started each year, by customer type: Python against SQL")
    tx = read(PROCESSED, "subscription_transactions.csv")
    c.check("8,259 contracts in the clean file", len(tx) == 8259, f"{len(tx):,}")
    cnt = collections.Counter((int(t["start_year"]), t["customer_type"]) for t in tx)
    firsts = collections.defaultdict(set)
    for t in tx:
        if t["customer_type"] == "First-time customer":
            firsts[int(t["start_year"])].add(t["customer_name"])
    for r in read(ANSWER_KEY_DIR, "contract_starts.csv"):
        y = int(r["start_year"])
        ok = (cnt[(y, "First-time customer")] == int(r["contracts_first_time_customers"])
              and cnt[(y, "Existing customer")] == int(r["contracts_existing_customers"])
              and len(firsts[y]) == int(r["first_time_customers"]))
        c.check(f"{y} contracts and first-time customers identical", ok,
                f"{cnt[(y, 'First-time customer')]}+{cnt[(y, 'Existing customer')]}, {len(firsts[y])} customers")

    c.lines.insert(0, f"DATA VALIDATION REPORT\n{'=' * 64}\n{c.total - c.failed} of {c.total} checks passed")
    c.lines.append("")
    c.lines.append("ALL CHECKS PASSED" if not c.failed else f"{c.failed} CHECK(S) FAILED")
    return c


def main():
    if "--self-test" in sys.argv:
        c = run(tamper=True)
        caught = c.failed > 0
        print(f"Self-test: changed 2022 new ARR by $0.02. Checks failed: {c.failed}. "
              f"{'The checks caught it.' if caught else 'NOT CAUGHT: the checks are too loose.'}")
        sys.exit(0 if caught else 1)
    c = run()
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "validation_report.txt").write_text("\n".join(c.lines) + "\n", encoding="utf-8")
    print("\n".join(c.lines))
    sys.exit(1 if c.failed else 0)


if __name__ == "__main__":
    main()
