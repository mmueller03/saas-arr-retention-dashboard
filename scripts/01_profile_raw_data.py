"""Phase 3: profile the raw contract file before changing anything.

Reads the course workbook as it is, counts every oddity the cleaning log has to
decide on, and writes reports/raw_data_profile.txt. Nothing in data/raw is changed.

Usage: python scripts/01_profile_raw_data.py
"""

import collections
import datetime

import openpyxl

from config import RAW_ROWS, RAW_XLSX, REPORTS, check_raw


def main():
    check_raw()
    wb = openpyxl.load_workbook(RAW_XLSX, read_only=True, data_only=True)
    sheet_names = wb.sheetnames
    rows = list(wb["data"].iter_rows(values_only=True))
    header, body = [str(h).strip() for h in rows[0]], rows[1:]
    recs = [dict(zip(header, r)) for r in body]
    out = []
    say = out.append

    say("RAW DATA PROFILE: subscription data with customer ARR.xlsx")
    say("=" * 64)
    say(f"Sheets in the workbook: {', '.join(sheet_names)}")
    say(f"Rows on the 'data' sheet: {len(recs):,} (expected {RAW_ROWS:,}): "
        f"{'matches' if len(recs) == RAW_ROWS else 'DIFFERENT'}")
    say(f"Columns: {', '.join(header)}")

    say("\nMissing values per column")
    for h in header:
        n = sum(1 for r in recs if r[h] is None or (isinstance(r[h], str) and not r[h].strip()))
        say(f"  {h:<16} {n}")

    say("\nTypes")
    bad_dates = sum(1 for r in recs if not isinstance(r["Start Date"], datetime.datetime)
                    or not isinstance(r["End Date"], datetime.datetime))
    say(f"  rows where a date is not a real date: {bad_dates}")
    say(f"  rows where Bookings is not a number: {sum(1 for r in recs if not isinstance(r['Bookings'], (int, float)))}")

    ids = collections.Counter(r["Transaction ID"] for r in recs)
    say("\nDuplicates")
    say(f"  repeated Transaction IDs: {sum(1 for c in ids.values() if c > 1)}")
    rest = collections.Counter(tuple(r[h] for h in header if h != "Transaction ID") for r in recs)
    twins = [k for k, c in rest.items() if c > 1]
    say(f"  rows identical in every column except Transaction ID: {sum(rest[k] for k in twins)} "
        f"({len(twins)} pairs)")
    for k in twins:
        r = dict(zip([h for h in header if h != "Transaction ID"], k))
        say(f"    {r['Customer Name']}: {r['Start Date']:%Y-%m-%d} to {r['End Date']:%Y-%m-%d}, "
            f"bookings {r['Bookings']:,}, ARR {r['Row ARR']:,.2f}")

    days = [(r["End Date"] - r["Start Date"]).days for r in recs]
    say("\nContract length (End Date minus Start Date, in days)")
    say(f"  matches the '# of days' column on every row: {all(d == r['# of days'] for d, r in zip(days, recs))}")
    say(f"  negative: {sum(d < 0 for d in days)}   zero (same-day): {sum(d == 0 for d in days)}")
    say(f"  under 32 days (monthly plans): {sum(0 < d < 32 for d in days):,}")
    say(f"  32 to 366 days: {sum(32 <= d <= 366 for d in days):,}")
    say(f"  over 366 days (multi-year): {sum(d > 366 for d in days):,}")
    say(f"  most common: " + ", ".join(f"{d} ({c:,})" for d, c in collections.Counter(days).most_common(6)))

    say("\nBookings")
    b = [r["Bookings"] for r in recs]
    say(f"  min {min(b):,}   max {max(b):,}   zero: {sum(x == 0 for x in b)}   negative: {sum(x < 0 for x in b)}")

    say("\nRow ARR (the course's own column) against bookings x 365 / days")
    worst = max(abs((r["Bookings"] * 365 / d if d else 0) - r["Row ARR"]) for r, d in zip(recs, days))
    say(f"  largest difference: {worst:.6f}")

    say("\nDates")
    say(f"  Start Date {min(r['Start Date'] for r in recs):%Y-%m-%d} to {max(r['Start Date'] for r in recs):%Y-%m-%d}")
    say(f"  End Date   {min(r['End Date'] for r in recs):%Y-%m-%d} to {max(r['End Date'] for r in recs):%Y-%m-%d}")
    starts = collections.Counter(r["Start Date"].year for r in recs)
    say("  contracts by start year: " + ", ".join(f"{y} {c:,}" for y, c in sorted(starts.items())))

    say("\nCategories")
    for h in ("Product Family", "Location"):
        say(f"  {h}: " + ", ".join(f"{k} {c:,}" for k, c in collections.Counter(r[h] for r in recs).most_common()))
    say(f"  Account Owner: {len(set(r['Account Owner'] for r in recs))} names")
    names = [r["Customer Name"] for r in recs]
    say(f"  Customer Name: {len(set(names)):,} names; with spaces at either end: "
        f"{sum(n != n.strip() for n in names)}; extra names if case is ignored: "
        f"{len(set(names)) - len(set(n.strip().lower() for n in names))}")

    per_cust = collections.defaultdict(lambda: (set(), set(), set()))
    for r in recs:
        p, l, o = per_cust[r["Customer Name"]]
        p.add(r["Product Family"]); l.add(r["Location"]); o.add(r["Account Owner"])
    say(f"  customers with more than one product family: {sum(len(v[0]) > 1 for v in per_cust.values())}")
    say(f"  customers in more than one region: {sum(len(v[1]) > 1 for v in per_cust.values())}")
    say(f"  customers with more than one account owner: {sum(len(v[2]) > 1 for v in per_cust.values())}")

    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "raw_data_profile.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
