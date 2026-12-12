"""Phase 4: clean the contracts and build the Tableau-ready files in data/processed/.

Reads the raw course workbook, applies the decisions in docs/04_data_cleaning_log.md
(C-numbers in the comments), computes annual recurring revenue (ARR) per contract,
takes each customer's ARR on January 1 of every year, and splits each year's change
into new, expansion, contraction and churn.

This is the main calculation, written as plain Python loops. scripts/03_build_answer_key.py
rebuilds the same results a second, separate way (SQL, using the course's own ARR column),
and scripts/04_validate_results.py compares the two and the course's published table.

Usage: python scripts/02_prep_arr_data.py
"""

import collections
import csv
import datetime

import openpyxl

from config import (FIRST_MONTH, LAST_MONTH, PROCESSED, RAW_XLSX, SNAPSHOT_YEARS,
                    WATERFALL_YEARS, check_raw)

COMPONENTS = [  # (name, sort order, direction) in the order a bridge reads
    ("Beginning ARR", 1, "base"), ("New", 2, "increase"), ("Expansion", 3, "increase"),
    ("Contraction", 4, "decrease"), ("Churn", 5, "decrease"), ("Ending ARR", 6, "base"),
]


def load_transactions():
    """One dict per contract, with ARR worked out from bookings and contract length."""
    wb = openpyxl.load_workbook(RAW_XLSX, read_only=True, data_only=True)
    rows = list(wb["data"].iter_rows(values_only=True))
    header = [str(h).strip() for h in rows[0]]
    out = []
    for raw in rows[1:]:
        rec = dict(zip(header, raw))
        start, end = rec["Start Date"].date(), rec["End Date"].date()
        days = (end - start).days
        bookings = rec["Bookings"]
        # C1: a same-day contract (0 days) is a cancellation and carries no recurring revenue.
        # C2: zero-booking contracts are kept; their ARR is simply 0.
        # C3: ARR = bookings spread over the contract, scaled to 365 days (also for monthly
        #     and multi-year contracts).
        arr = bookings * 365 / days if days else 0.0
        out.append({
            "transaction_id": rec["Transaction ID"],
            "customer_name": rec["Customer Name"],
            "start_date": start,
            "end_date": end,
            "start_year": start.year,
            "product_family": rec["Product Family"],
            "region": rec["Location"],
            "account_owner": rec["Account Owner"],
            "bookings": bookings,
            "term_days": days,
            "arr": arr,
        })
    # C4: two pairs of contracts are identical except for the transaction ID. They are kept,
    #     because they have different IDs and the course's published totals include them.
    # C7: a contract is a first-time customer's if it starts on the customer's first start date.
    first = {}
    for t in out:
        c = t["customer_name"]
        first[c] = min(first.get(c, t["start_date"]), t["start_date"])
    for t in out:
        t["customer_type"] = ("First-time customer" if t["start_date"] == first[t["customer_name"]]
                              else "Existing customer")
    return out


def active(t, asof):
    """C5: a contract counts on a date if start <= date <= end (both ends included)."""
    return t["term_days"] > 0 and t["start_date"] <= asof <= t["end_date"]


def snapshot(transactions, asof):
    """{customer: ARR} for contracts active on `asof`."""
    totals = collections.defaultdict(float)
    for t in transactions:
        if active(t, asof):
            totals[t["customer_name"]] += t["arr"]
    return totals


def waterfall(prev, cur):
    """C6: classify each customer by their total ARR on two dates (all products together)."""
    new = expansion = contraction = churn = 0.0
    for cust in set(prev) | set(cur):
        before, after = prev.get(cust, 0.0), cur.get(cust, 0.0)
        if before == 0:
            new += after
        elif after == 0:
            churn -= before
        elif after > before:
            expansion += after - before
        elif after < before:
            contraction -= before - after
    return new, expansion, contraction, churn


def months():
    y, m = FIRST_MONTH
    while (y, m) <= LAST_MONTH:
        yield datetime.date(y, m, 1)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def write(name, header, rows):
    with open(PROCESSED / name, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    print(f"wrote {name}: {len(rows):,} rows")


def main():
    check_raw()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    tx = load_transactions()
    print(f"contracts: {len(tx):,}")

    write("subscription_transactions.csv",
          ["transaction_id", "customer_name", "start_date", "end_date", "start_year", "product_family",
           "region", "account_owner", "bookings", "term_days", "arr", "customer_type"],
          [[t["transaction_id"], t["customer_name"], t["start_date"], t["end_date"], t["start_year"],
            t["product_family"], t["region"], t["account_owner"], t["bookings"], t["term_days"],
            round(t["arr"], 2), t["customer_type"]] for t in tx])

    snaps = {y: snapshot(tx, datetime.date(y, 1, 1)) for y in SNAPSHOT_YEARS}
    write("customer_arr_by_year.csv", ["customer_name", "year", "asof_date", "arr"],
          [[c, y, f"{y}-01-01", round(a, 2)] for y in SNAPSHOT_YEARS for c, a in sorted(snaps[y].items())])

    wide, long = [], []
    for y in WATERFALL_YEARS:
        prev, cur = snaps[y], snaps[y + 1]
        begin, end = sum(prev.values()), sum(cur.values())
        new, exp, con, chn = waterfall(prev, cur)
        grr = (begin + con + chn) / begin
        nrr = (begin + exp + con + chn) / begin
        wide.append([y, round(begin, 2), round(new, 2), round(exp, 2), round(con, 2), round(chn, 2),
                     round(end, 2), round(grr, 4), round(nrr, 4),
                     # A customer whose only contract has $0 of bookings is not counted as a paying customer.
                     sum(a > 0 for a in prev.values()), sum(a > 0 for a in cur.values())])
        for (name, order, direction), amount in zip(COMPONENTS, (begin, new, exp, con, chn, end)):
            long.append([y, name, order, direction, round(amount, 2)])
    write("arr_waterfall_by_year.csv",
          ["year", "beginning_arr", "new_arr", "expansion_arr", "contraction_arr", "churn_arr", "ending_arr",
           "gross_retention_rate", "net_retention_rate", "customers_beginning", "customers_ending"], wide)
    # Long format: one row per year and component, the shape Tableau wants for the bridge.
    write("arr_waterfall_long.csv", ["year", "component", "sort_order", "direction", "amount"], long)

    # Monthly ARR on the 1st of each month, split by product family and region (contract level,
    # C8: a customer with two families or regions is split between them).
    monthly = []
    for d in months():
        parts = collections.defaultdict(float)
        for t in tx:
            if active(t, d):
                parts[(t["product_family"], t["region"])] += t["arr"]
        for (fam, reg), a in sorted(parts.items()):
            monthly.append([d, d.year, d.month, fam, reg, round(a, 2)])
    write("arr_monthly_by_segment.csv", ["month", "year", "month_num", "product_family", "region", "arr"], monthly)


if __name__ == "__main__":
    main()
