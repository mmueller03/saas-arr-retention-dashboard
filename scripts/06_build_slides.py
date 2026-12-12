"""Phase 7: build the presentation: slide pictures (slides/slide-NN.png), a PDF and the web page (index.html).

Every number comes from the SQL results in data/answer_key/, the same numbers the
Python results and the Tableau dashboards were checked against. Run from any folder:

    python scripts/06_build_slides.py

Needs Playwright with a Chromium-based browser (it falls back to Microsoft Edge) and Pillow.
"""
from __future__ import annotations

import csv
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY = ROOT / "data" / "answer_key"
OUT = ROOT / "slides"
REPO = "https://github.com/mmueller03/saas-arr-retention-dashboard"
PAGES = "https://mmueller03.github.io/saas-arr-retention-dashboard/"

BLUE, LIGHT_BLUE, ORANGE, DARK_ORANGE, GREY = "#1f5a8c", "#6b9bc8", "#e0915c", "#a8410c", "#7a8794"
CLASSIC = "#c8581a"
INK, MUTED, FAINT, LINE = "#1a1a1a", "#404040", "#595959", "#d9dde2"
NAVY = "#13324d"
AUTHOR = "Michael Mueller"
W, H = 1600, 900


def rows(name: str) -> list[dict]:
    with open(KEY / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def m(v: float, d: int = 1) -> str:
    """Money in millions, or thousands under a million."""
    v = float(v)
    if abs(v) >= 1e6:
        return f"{'-' if v < 0 else ''}${abs(v) / 1e6:,.{d}f}M"
    if abs(v) >= 1e3:
        return f"{'-' if v < 0 else ''}${abs(v) / 1e3:,.0f}K"
    return f"${v:,.0f}"


def pct(x: float, d: int = 1) -> str:
    return f"{float(x) * 100:.{d}f}%"


# ---------- numbers from the answer key ----------
wf = {int(r["year"]): {k: float(v) for k, v in r.items()} for r in rows("waterfall.csv")}
fnd = {r["finding"]: r["value"] for r in rows("findings.csv")}
F = lambda k: float(fnd[k])
monthly = [(r["month"], float(r["arr"])) for r in rows("monthly_arr.csv")]
starts = {int(r["start_year"]): {k: int(v) for k, v in r.items()} for r in rows("contract_starts.csv")}
fam = {(int(r["year"]), r["product_family"]): float(r["arr"]) for r in rows("jan_arr_by_family.csv")}
reg = {(int(r["year"]), r["region"]): float(r["arr"]) for r in rows("jan_arr_by_region.csv")}
checks = rows("data_checks.csv")[0]
month_starts = [(r["start_month"], int(r["contracts"])) for r in rows("contract_starts_by_month.csv")]
peak_start_month = fnd["peak_contract_start_month"]
val = (ROOT / "reports" / "validation_report.txt").read_text(encoding="utf-8").splitlines()[2]
n_pass, n_total = int(val.split()[0]), int(val.split()[2])
assert n_pass == n_total, "Validation is not all green; fix that before building slides."

arr22, arr24 = F("arr_jan_2022"), F("arr_jan_2024")
decline = F("decline_jan_2022_to_jan_2024")
peak_arr, peak_month = F("peak_month_arr"), fnd["peak_month"]
YEARS = sorted(wf)


# ---------- small SVG chart helpers ----------
def trend(points, width=1440, height=500):
    left, right, top, bottom = 90, 40, 30, 50
    pw, ph = width - left - right, height - top - bottom
    vmax = 14e6
    n = len(points)
    x = lambda i: left + pw * i / (n - 1)
    y = lambda v: top + ph * (1 - v / vmax)
    parts = []
    for t in range(0, 15, 2):
        parts.append(f"<line x1='{left}' x2='{left + pw}' y1='{y(t * 1e6):.1f}' y2='{y(t * 1e6):.1f}' stroke='{LINE}' />")
        parts.append(f"<text x='{left - 14}' y='{y(t * 1e6) + 6:.1f}' class='lab' text-anchor='end'>${t}M</text>")
    for i, (d, _) in enumerate(points):
        if d.endswith("-01-01"):
            parts.append(f"<text x='{x(i):.1f}' y='{height - 12}' class='lab' text-anchor='middle'>{d[:4]}</text>")
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(points))
    parts.append(f"<polyline points='{pts}' fill='none' stroke='{BLUE}' stroke-width='5' stroke-linejoin='round' />")
    marks = {peak_month: (f"Peak {m(peak_arr)}", "Nov 1, 2021", -48), "2022-01-01": (m(arr22), "Jan 1, 2022", -26),
             "2024-01-01": (m(arr24), "Jan 1, 2024", -30)}
    for i, (d, v) in enumerate(points):
        if d in marks:
            big, small, dy = marks[d]
            parts.append(f"<circle cx='{x(i):.1f}' cy='{y(v):.1f}' r='8' fill='{BLUE}' stroke='#fff' stroke-width='3' />")
            tx = x(i) + (24 if d != peak_month else -24)
            anchor = "start" if d != peak_month else "end"
            parts.append(f"<text x='{tx:.1f}' y='{y(v) + dy:.1f}' class='val' text-anchor='{anchor}'>{big}</text>")
            parts.append(f"<text x='{tx:.1f}' y='{y(v) + dy + 26:.1f}' class='lab' text-anchor='{anchor}'>{small}</text>")
    return f"<svg width='{width}' height='{height}' class='chart'>{''.join(parts)}</svg>"


def bridge(width=980, height=520):
    comps = [("new_arr", BLUE), ("expansion_arr", LIGHT_BLUE), ("contraction_arr", ORANGE), ("churn_arr", DARK_ORANGE)]
    vmax, vmin = 8e6, -9e6
    top, bottom, left = 30, 50, 80
    ph = height - top - bottom
    y = lambda v: top + ph * (vmax - v) / (vmax - vmin)
    step = (width - left) / len(YEARS)
    bw = step * 0.56
    parts = []
    for t in range(-8, 9, 4):
        parts.append(f"<line x1='{left}' x2='{width}' y1='{y(t * 1e6):.1f}' y2='{y(t * 1e6):.1f}' stroke='{LINE}' />")
        parts.append(f"<text x='{left - 12}' y='{y(t * 1e6) + 6:.1f}' class='lab' text-anchor='end'>{'-' if t < 0 else ''}${abs(t)}M</text>")
    for i, yr in enumerate(YEARS):
        cx = left + step * i + (step - bw) / 2
        up = down = 0.0
        for k, col in comps:
            v = wf[yr][k]
            if v >= 0:
                parts.append(f"<rect x='{cx:.1f}' y='{y(up + v):.1f}' width='{bw:.1f}' height='{y(up) - y(up + v):.1f}' fill='{col}' />")
                up += v
            else:
                parts.append(f"<rect x='{cx:.1f}' y='{y(down):.1f}' width='{bw:.1f}' height='{y(down + v) - y(down):.1f}' fill='{col}' />")
                down += v
        parts.append(f"<text x='{cx + bw / 2:.1f}' y='{y(up) - 10:.1f}' class='sm' text-anchor='middle'>+{m(up)}</text>")
        parts.append(f"<text x='{cx + bw / 2:.1f}' y='{y(down) + 24:.1f}' class='sm' text-anchor='middle'>{m(down)}</text>")
        parts.append(f"<text x='{cx + bw / 2:.1f}' y='{height - 12}' class='lab' text-anchor='middle'>{yr}</text>")
    return f"<svg width='{width}' height='{height}' class='chart'>{''.join(parts)}</svg>"


def starts_chart(width=1000, height=500):
    yrs = list(range(2018, 2024))
    vmax = 4000
    top, bottom = 50, 50
    ph = height - top - bottom
    y = lambda v: top + ph * (1 - v / vmax)
    step = width / len(yrs)
    bw = step * 0.56
    parts = [f"<line x1='0' x2='{width}' y1='{y(0)}' y2='{y(0)}' stroke='{LINE}' stroke-width='1.5' />"]
    for i, yr in enumerate(yrs):
        s = starts[yr]
        cx = i * step + (step - bw) / 2
        a, b = s["contracts_first_time_customers"], s["contracts_existing_customers"]
        parts.append(f"<rect x='{cx:.1f}' y='{y(a):.1f}' width='{bw:.1f}' height='{y(0) - y(a):.1f}' fill='{BLUE}' />")
        parts.append(f"<rect x='{cx:.1f}' y='{y(a + b):.1f}' width='{bw:.1f}' height='{y(a) - y(a + b):.1f}' fill='{GREY}' />")
        parts.append(f"<text x='{cx + bw / 2:.1f}' y='{y(a + b) - 12:.1f}' class='val' text-anchor='middle'>{a + b:,}</text>")
        parts.append(f"<text x='{cx + bw / 2:.1f}' y='{height - 12}' class='lab' text-anchor='middle'>{yr}</text>")
    return f"<svg width='{width}' height='{height}' class='chart'>{''.join(parts)}</svg>"


def hbars(items, vmax, fmt, width=700, label_w=190, bar_h=40, gap=10, group_gap=30):
    """items: list of (group label, [(series label, value, colour)])."""
    y, parts = 0, []
    plot_w = width - label_w - 90
    for gi, (glabel, bars) in enumerate(items):
        if gi:
            y += group_gap
        ly = y + bar_h * (1.15 if len(bars) > 1 else 0.62)
        parts.append(f"<text x='{label_w - 14}' y='{ly}' class='grp' text-anchor='end'>{escape(glabel)}</text>")
        for slabel, v, col in bars:
            w = max(2, plot_w * v / vmax)
            parts.append(f"<rect x='{label_w}' y='{y}' width='{w:.1f}' height='{bar_h}' rx='3' fill='{col}' />")
            parts.append(f"<text x='{label_w + w + 8:.1f}' y='{y + bar_h * 0.75}' class='sm'>{escape(fmt(v))}</text>")
            y += bar_h + gap
    return f"<svg width='{width}' height='{y}' class='chart'>{''.join(parts)}</svg>"


def key(items):
    return "<div class='legend'>" + "".join(f"<span><i style='background:{c}'></i>{escape(n)}</span>" for n, c in items) + "</div>"


def month_starts_chart(width=700, height=500, first="2021-01", last="2023-12"):
    """Contracts started each month: the fade is gradual, with no single cut-off date."""
    pts = [(mo, n) for mo, n in month_starts if first <= mo <= last]
    vmax = 450
    top, bottom, left = 50, 50, 10
    ph = height - top - bottom
    y = lambda v: top + ph * (1 - v / vmax)
    step = (width - left) / len(pts)
    bw = step * 0.72
    parts = [f"<line x1='{left}' x2='{width}' y1='{y(0)}' y2='{y(0)}' stroke='{LINE}' stroke-width='1.5' />"]
    label = {peak_start_month, "2022-12", "2023-12"}
    for i, (mo, n) in enumerate(pts):
        cx = left + i * step + (step - bw) / 2
        parts.append(f"<rect x='{cx:.1f}' y='{y(n):.1f}' width='{bw:.1f}' height='{max(1, y(0) - y(n)):.1f}' fill='{BLUE}' />")
        if mo in label:
            parts.append(f"<text x='{cx + bw / 2:.1f}' y='{y(n) - 12:.1f}' class='val' text-anchor='middle'>{n}</text>")
        if mo.endswith("-01"):
            parts.append(f"<text x='{cx:.1f}' y='{height - 12}' class='lab'>{mo[:4]}</text>")
    return f"<svg width='{width}' height='{height}' class='chart'>{''.join(parts)}</svg>"


# ---------- the slides ----------
SLIDES: list[dict] = []


def slide(kicker, title, body, notes, alt, full=""):
    """full: a picture the web page offers at full size under the slide (dashboard screenshots)."""
    SLIDES.append({"n": len(SLIDES) + 1, "kicker": kicker, "title": title, "body": body, "full": full,
                   "notes": "\n\n".join(" ".join(p.split()) for p in notes.strip().split("\n\n")), "alt": alt})


lost22 = -(wf[2022]["churn_arr"] + wf[2022]["contraction_arr"])
gain21 = wf[2021]["new_arr"] + wf[2021]["expansion_arr"]
gain22 = wf[2022]["new_arr"] + wf[2022]["expansion_arr"]
lost21 = -(wf[2021]["churn_arr"] + wf[2021]["contraction_arr"])
beg22 = wf[2022]["beginning_arr"]
s = starts
n_contracts, n_customers = int(checks["contracts"]), int(checks["customers"])

# 1 ---------------------------------------------------------------
slide("", "SaaS ARR and Retention Analysis", f"""
<div class='cover'>
  <p class='kick'>Optima Life Graduate Capstone &middot; University of Wisconsin-Madison &middot; {AUTHOR}</p>
  <h1>SaaS ARR and Retention Analysis</h1>
  <p class='sub'>{n_contracts:,} subscription contracts and {n_customers:,} customers, December 2017 to August 2024</p>
  <p class='sub'>Python &middot; SQL &middot; data validation &middot; Tableau</p>
  <p class='sub note'>Synthetic course case data covering two of the company's five product families</p>
  <div class='strip'><span style='background:{BLUE}'></span><span style='background:{LIGHT_BLUE}'></span><span style='background:{ORANGE}'></span><span style='background:{DARK_ORANGE}'></span></div>
</div>""", f"""
For my graduate capstone at UW-Madison, I analyzed annual recurring revenue (ARR) and customer retention for Optima Life,
the made-up subscription software company in the course case.

The data is synthetic. It has {n_contracts:,} contracts from {n_customers:,} customers in two of the company's five product families.

I rebuilt ARR from the raw contracts in Python, validated it in SQL and against the course's published numbers,
and built two Tableau dashboards to explain why revenue fell.
""", f"Title slide: SaaS ARR and Retention Analysis, Optima Life Graduate Capstone, UW-Madison, by Michael Mueller. "
     f"{n_contracts:,} contracts, {n_customers:,} customers. Python, SQL, data validation, Tableau. Synthetic course case data, two of five product families.")

# 2 ---------------------------------------------------------------
drop_new = 1 - F("scenario_2022_end_with_2021_new") / beg22
slide("Executive summary", f"ARR fell {pct(decline, 0)} in two years: churn rose, sales and upgrades fell", f"""
<div class='cards'>
  <div class='card'><div class='big'>{m(arr22)} <small>to</small> {m(arr24)}</div>
    <p><b>Total ARR</b>, January 2022 to January 2024: down <b>{pct(decline, 0)}</b>.</p></div>
  <div class='card'><div class='big'>{m(-F('churn_2021'))} <small>to</small> {m(-F('churn_2022'))}</div>
    <p><b>ARR lost to churn</b>, 2021 vs. 2022. The 2022 loss was {pct(F('churn_2022_share_of_beginning'), 0)} of the year's starting ARR.</p></div>
  <div class='card'><div class='big'>{m(gain21)} <small>to</small> {m(gain22)}</div>
    <p><b>ARR gained</b>, 2021 vs. 2022. New-customer ARR fell from {m(F('new_arr_2021'))} to {m(F('new_arr_2022'))}, and upgrades from {m(F('expansion_2021'))} to {m(F('expansion_2022'))}.</p></div>
</div>
<p class='take'><b>Recommendation:</b> put renewals of high-value accounts first, and find out why new sales and upgrades fell.
Restoring 2021's new sales alone would still have left 2022 ARR down {pct(drop_new, 0)}.</p>""", f"""
ARR fell from {m(arr22)} in January 2022 to {m(arr24)} in January 2024, an {pct(decline, 0)} drop.

Three things changed between 2021 and 2022. ARR lost to churn rose from {m(-F('churn_2021'))} to {m(-F('churn_2022'), 2)},
which is {pct(F('churn_2022_share_of_beginning'), 0)} of the year's starting ARR.
ARR from upgrades fell from {m(F('expansion_2021'), 2)} to {m(F('expansion_2022'))}.
New-customer ARR fell from {m(F('new_arr_2021'), 2)} to about {m(F('new_arr_2022'))}, as first-time customers went from
{int(F('first_time_customers_2021'))} to {int(F('first_time_customers_2022'))}.

Churn was the largest of the three. Even with 2021's level of new sales, ARR would have ended 2022 down {pct(drop_new, 0)}.
So I recommend putting renewals of high-value accounts first, while finding out why new sales and upgrades fell.
""", f"Executive summary. ARR {m(arr22)} in Jan 2022 to {m(arr24)} in Jan 2024, down {pct(decline, 0)}. ARR lost to churn "
     f"{m(-F('churn_2021'))} in 2021 to {m(-F('churn_2022'))} in 2022. ARR gained {m(gain21)} in 2021 to {m(gain22)} in 2022.")

# 3 ---------------------------------------------------------------
steps = [
    ("01", "Data profiling", f"Checked all {n_contracts:,} contracts for missing values, duplicates and unusual values."),
    ("02", "Data cleaning", "Documented 10 decisions, such as how to treat same-day and $0 contracts."),
    ("03", "ARR rebuild", "Rebuilt ARR, the yearly ARR bridge and retention in Python."),
    ("04", "Data validation", f"Calculated the results again in SQL and compared both with the course's published table: {n_pass} of {n_total} checks passed."),
    ("05", "Visualization", "Built two Tableau dashboards and checked every number on them."),
]
slide("Methodology", "Data preparation and validation", "<div class='steps'>" + "".join(
    f"<div class='step'><div class='num'>{n}</div><h3>{t}</h3><p>{escape(d)}</p></div>" for n, t, d in steps
) + "</div><p class='take'>Python (openpyxl) &middot; SQL (SQLite: window functions, CTEs) &middot; Tableau Desktop (calculated fields, level-of-detail expressions)</p>", f"""
I profiled all {n_contracts:,} contracts for missing values, duplicates and unusual values before cleaning anything,
and documented ten cleaning decisions with the reason for each.

Then I rebuilt ARR from the raw contracts in Python. ARR converts each contract's bookings to a yearly rate over its term,
and counts it on the days the contract is active.

To validate, I calculated the same results independently in SQL, using the ARR column supplied with the data,
and compared both with the course's published summary table. All {n_total} checks passed, and the totals matched to the cent.

Last, I built two Tableau dashboards and checked every number on them against the SQL results.
""", f"Methodology: profiling, 10 cleaning decisions, ARR rebuilt in Python, validated in SQL and against the course table "
     f"({n_pass} of {n_total} checks passed), two Tableau dashboards.")

# 4 ---------------------------------------------------------------
slide("ARR trend", f"ARR peaked at {m(peak_arr)} in November 2021 and fell to {m(arr24)} by January 2024", f"""
<h3>Total ARR on the first of each month, January 2018 to August 2024</h3>
{trend(monthly)}
<p class='take'>ARR nearly quadrupled during 2020 ({m(wf[2020]['beginning_arr'])} to {m(wf[2020]['ending_arr'])}). It then fell {pct(F('decline_peak_month_to_jan_2024'), 0)} from the November 2021 peak,
or {pct(decline, 0)} from January 1, 2022, the yearly comparison used in the rest of this deck.</p>""", f"""
ARR nearly quadrupled during 2020, from {m(wf[2020]['beginning_arr'])} to {m(wf[2020]['ending_arr'])}, and peaked at {m(peak_arr)} on November 1, 2021.
By January 2024 it was {m(arr24)}.

Two percentages appear in this deck. The fall is {pct(F('decline_peak_month_to_jan_2024'), 0)} from the November 2021 peak and {pct(decline, 0)} from January 1, 2022.
I use the January figures elsewhere because the yearly ARR bridge runs from January to January.
""", f"Line chart of monthly ARR: grows to a peak of {m(peak_arr)} on Nov 1, 2021, {m(arr22)} on Jan 1, 2022, {m(arr24)} on Jan 1, 2024.")

# 5 ---------------------------------------------------------------
slide("ARR bridge", f"In 2022, Optima Life lost ${lost22 / gain22:.0f} of ARR for every $1 it gained", f"""
<div class='two wide-left'>
  <div><h3>What added and removed ARR each year (January 1 to January 1)</h3>{bridge()}
  {key([("New", BLUE), ("Expansion", LIGHT_BLUE), ("Contraction", ORANGE), ("Churn", DARK_ORANGE)])}</div>
  <div class='aside'>
    <p class='cap'>2021 vs. 2022</p>
    <div class='big'>{m(-F('churn_2021'))} <small>to</small> {m(-F('churn_2022'))}</div><p>ARR lost to churn</p>
    <div class='big'>{m(F('expansion_2021'))} <small>to</small> {m(F('expansion_2022'))}</div><p>expansion ARR (upgrades)</p>
    <div class='big'>{m(F('new_arr_2021'))} <small>to</small> {m(F('new_arr_2022'))}</div><p>new-customer ARR</p>
  </div>
</div>""", f"""
The ARR bridge splits each year's change into four parts.
New is ARR from customers who had no ARR a year earlier. Expansion is existing customers paying more.
Contraction is existing customers paying less. Churn is customers who left.

Through 2021, gains were larger than losses. In 2022, gains were {m(gain22)} and losses were {m(lost22)}.

All three drivers moved the wrong way. Churn rose by {m(F('churn_increase_2021_to_2022'))}, expansion fell by {m(F('expansion_drop_2021_to_2022'))}
and new-customer ARR fell by {m(F('new_arr_drop_2021_to_2022'))}. The fall in expansion was larger in dollars than the fall in new sales.
2023 followed the same pattern, with no new-customer ARR.
""", f"Stacked bar chart of the ARR bridge by year, 2018 to 2023: gains above zero, losses below. "
     f"2022 gains {m(gain22)} against losses of {m(lost22)}.")

# 6 ---------------------------------------------------------------
ms = dict(month_starts)
slide("Acquisition", f"First-time customers fell from {s[2021]['first_time_customers']} in 2021 to {s[2022]['first_time_customers']} in 2022", f"""
<div class='two'>
  <div><h3>Contracts started each year</h3>{starts_chart(width=680, height=470)}
  {key([("First-time customers", BLUE), ("Existing customers", GREY)])}</div>
  <div><h3>Contracts started each month, 2021 to 2023</h3>{month_starts_chart(height=470)}</div>
</div>
<p class='take'>Contract starts fell {pct(F('contract_drop_2021_to_2022'), 0)} in one year. They faded month by month from mid-2021 and did not stop on one date,
so a cut-off export is unlikely. The file alone can't confirm that every new contract was captured.</p>""", f"""
Contract starts fell {pct(F('contract_drop_2021_to_2022'), 0)} in one year, from {s[2021]['contracts']:,} in 2021 to {s[2022]['contracts']} in 2022, and to {s[2023]['contracts']} in 2023.
First-time customers fell faster: {s[2020]['first_time_customers']} in 2020, {s[2021]['first_time_customers']} in 2021, {s[2022]['first_time_customers']} in 2022 and none in 2023.
After 2021, nearly every contract came from an existing customer.

A drop this steep could mean the export left out recent contracts, so I looked at starts by month.
They peaked at {ms[peak_start_month]} in June 2021 and fell steadily to {ms['2022-12']} by December 2022, and {s[2024]['contracts']} contracts still start in 2024.
A cut-off export would stop on one date. That makes a cutoff unlikely, but sales records would be needed to confirm that every new contract is in the file.

The contract data doesn't say why new sales fell. I would review the sales pipeline, product availability and whether customers moved to other products.

One note on terms: new ARR in the bridge counts any customer with no ARR a year earlier, including customers who came back.
First-time customers are counted separately, from each customer's earliest contract.
""", f"Two bar charts. Contracts started per year, first-time against existing customers: 597, 1,088, 2,356, 3,578, 491, 138 "
     f"for 2018 to 2023. Contracts started per month, 2021 to 2023: a peak of {ms[peak_start_month]} in June 2021, fading to {ms['2022-12']} by December 2022.")

# 7 ---------------------------------------------------------------
ret_rows = "".join(
    f"<tr><td><b>{y}</b></td><td>{m(wf[y]['beginning_arr'], 2)}</td><td>{pct(wf[y]['gross_retention_rate'])}</td>"
    f"<td class='{'yes' if wf[y]['net_retention_rate'] >= 1 else 'no'}'>{pct(wf[y]['net_retention_rate'])}</td></tr>"
    for y in YEARS if y >= 2019)
slide("Retention", f"Net retention fell from {pct(wf[2021]['net_retention_rate'])} to {pct(wf[2022]['net_retention_rate'])} in 2022", f"""
<div class='two'>
  <div><table class='tbl'><tr><th>Year</th><th>Starting ARR</th><th>Gross retention</th><th>Net retention</th></tr>{ret_rows}</table></div>
  <div class='aside'>
    <p><b>Gross retention</b> is the share of starting ARR kept, counting only losses. It cannot exceed 100%.</p>
    <p><b>Net retention</b> also counts upgrades. Above 100% means ARR from existing customers grew overall.</p>
    <p>2018 is left out because it started with one customer. 2019's small starting base makes its rates less stable.</p>
  </div>
</div>""", f"""
Net retention was above 100% in 2020 and 2021, at {pct(wf[2020]['net_retention_rate'])} and {pct(wf[2021]['net_retention_rate'])}.
Upgrades from existing customers more than covered churn and contraction.

In 2022, net retention fell to {pct(wf[2022]['net_retention_rate'])}, and gross retention fell from {pct(wf[2021]['gross_retention_rate'])} to {pct(wf[2022]['gross_retention_rate'])}.

Gross retention was only {pct(wf[2020]['gross_retention_rate'])} in 2020, so the business was already losing most of its starting ARR that year.
Upgrades covered the loss in 2020 and 2021. Growth depended on existing customers spending more,
and when upgrades slowed in 2022 there was nothing to cover the churn.
""", "Table of retention by year: gross 9.4%, 30.8%, 67.5%, 31.4%, 44.3% and net 21.6%, 106.0%, 111.5%, 37.0%, 49.4% for 2019 to 2023.")

# 8 ---------------------------------------------------------------
def drop(a, b):
    return 1 - b / a


fams = ("Elite Plus", "Classic")
fam_items = [(f, [("2022", fam[(2022, f)], BLUE), ("2024", fam[(2024, f)], ORANGE)]) for f in fams]
regions = ["North America", "Europe", "Asia", "Latin America"]
reg_items = [(r, [("2022", reg[(2022, r)], BLUE), ("2024", reg[(2024, r)], ORANGE)]) for r in regions]
reg_drops = [drop(reg[(2022, r)], reg[(2024, r)]) for r in regions]
fam_loss = {f: fam[(2022, f)] - fam[(2024, f)] for f in fams}
ep_share = fam_loss["Elite Plus"] / sum(fam_loss.values())
slide("Products and regions", "ARR declined across both product families and all four regions", f"""
<div class='two'>
  <div><h3>By product family</h3>{hbars(fam_items, 8.5e6, m)}</div>
  <div><h3>By region</h3>{hbars(reg_items, 7.5e6, m)}</div>
</div>
{key([("Jan 1, 2022", BLUE), ("Jan 1, 2024", ORANGE)])}
<p class='take'>Elite Plus lost {m(fam_loss['Elite Plus'])}, {pct(ep_share, 0)} of the dollar decline. Classic fell further in percentage terms ({pct(drop(fam[(2022, 'Classic')], fam[(2024, 'Classic')]), 0)}).
The data covers two of five product families, so a customer who moved to another family would look like churn here.</p>""", f"""
Both product families fell. Elite Plus went from {m(fam[(2022, 'Elite Plus')])} to {m(fam[(2024, 'Elite Plus')])}, a loss of {m(fam_loss['Elite Plus'])}
and {pct(ep_share, 0)} of the total dollar decline. Classic went from {m(fam[(2022, 'Classic')])} to {m(fam[(2024, 'Classic')])},
the larger percentage drop at {pct(drop(fam[(2022, 'Classic')], fam[(2024, 'Classic')]), 0)}.

All four regions fell by {pct(min(reg_drops), 0)} to {pct(max(reg_drops), 0)}, so no single product or market explains the decline.

This file covers two of the company's five product families. If customers were moved to the other three,
that would show up here as churn and as missing new sales. I would check that first, along with changes to pricing and the sales team.
""", f"Bar charts of ARR on Jan 1, 2022 and 2024 by product family and region. Elite Plus {m(fam[(2022, 'Elite Plus')])} to {m(fam[(2024, 'Elite Plus')])}, "
     f"Classic {m(fam[(2022, 'Classic')])} to {m(fam[(2024, 'Classic')])}; regions fell {pct(min(reg_drops), 0)} to {pct(max(reg_drops), 0)}.")

# 9 ---------------------------------------------------------------
scen = [
    ("Starting ARR, Jan 2022", beg22, GREY),
    ("Actual ending ARR", F("scenario_2022_end_actual"), DARK_ORANGE),
    ("With 2021's new-customer ARR", F("scenario_2022_end_with_2021_new"), BLUE),
    ("With 2021's expansion ARR", F("scenario_2022_end_with_2021_expansion"), BLUE),
    ("With both", F("scenario_2022_end_with_2021_new_and_expansion"), BLUE),
]
both_drop = 1 - scen[4][1] / beg22


def scen_label(v):
    return m(v, 2) + ("" if v == beg22 else f"  ({-(1 - v / beg22) * 100:.0f}%)")


slide("What-if analysis", f"With 2021's sales and upgrades, 2022 ARR still falls {pct(both_drop, 0)}", f"""
<h3>ARR at the end of 2022 under each scenario, with the change from starting ARR</h3>
{hbars([(name, [("", v, col)]) for name, v, col in scen], 12.5e6, scen_label, width=1440, label_w=400, bar_h=58, group_gap=22)}
<p class='take'>Each scenario swaps in the 2021 figure and holds every other 2022 number fixed, so it is an illustration, not a forecast.
Churn and contraction removed {m(lost22)} in 2022. Only better retention closes the rest of the gap.</p>""", f"""
To test the recommendation, I asked what 2022 would have looked like with 2021's gains.

With 2021's new-customer ARR, 2022 would have ended at {m(scen[2][1])}, still {pct(1 - scen[2][1] / beg22, 0)} down.
With 2021's expansion ARR instead, it would have ended at {m(scen[3][1])}, {pct(1 - scen[3][1] / beg22, 0)} down.
With both, {m(scen[4][1])}, still {pct(both_drop, 0)} down.

So acquisition alone doesn't explain the decline. Churn and contraction removed {m(lost22)} in 2022, and only better retention closes the rest of the gap.

These scenarios hold every other number fixed, so they are an illustration, not a forecast.
""", "Bar chart of 2022 ending ARR under four scenarios against the starting ARR: " + "; ".join(f"{n} {scen_label(v)}" for n, v, _ in scen) + ".")

# 10 --------------------------------------------------------------
recs = [
    ("Put high-value renewals first", "Rank upcoming renewals by contract value and churn risk, and give the largest at-risk accounts to account managers.", "Gross retention; ARR lost to churn"),
    ("Find out why new sales fell", "Review the 2021 to 2022 sales pipeline, pricing, product changes and customer moves to other product families.", "Qualified opportunities, win rate, new-customer ARR"),
    ("Rebuild expansion", "Review past upgrades and list the accounts that fit an added product or a higher tier.", "Expansion ARR; net retention"),
    ("Report the ARR bridge monthly", "Track new, expansion, contraction and churn each month against earlier years.", "Time from a change to a response"),
]
slide("Recommendations", "Recommended actions and how to measure them", f"""
<table class='tbl recs'><tr><th>Recommendation</th><th>Proposed action</th><th>Success metric</th></tr>
{''.join(f"<tr><td><b>{escape(a)}</b></td><td>{escape(b)}</td><td>{escape(c)}</td></tr>" for a, b, c in recs)}
</table>""", f"""
Renewals come first, because churn was the largest loss in 2022.
In the same capstone I built a churn model that ranks subscribers by their risk of leaving.
The same approach, combined with contract value, could help account managers decide which renewals to work on first.
Whether that outreach changes the outcome would need to be tested.

Next is finding out why new sales fell. That needs the sales pipeline, pricing and product changes,
and a check on whether customers were moved to other product families.

Expansion is third. Upgrades covered churn in 2020 and 2021, so I would review which accounts upgraded and which similar accounts have not.

Last, reporting the ARR bridge monthly would show a change like this within weeks, not a year later.
""", "Recommendations table: put high-value renewals first, find out why new sales fell, rebuild expansion, "
     "report the ARR bridge monthly, each with a proposed action and success metric.")

# 11 --------------------------------------------------------------
limits = [
    "Synthetic course data: it shows the method, not a real company's results.",
    "Two of five product families. A customer who moved to another family would look like churn.",
    "No pipeline, pricing or cancellation reasons: the data shows what happened, not why.",
    "The file alone can't confirm that every recent contract was captured.",
    "2024 data runs to August. 2018 and 2019 start from very small bases.",
]
validation = [
    "Python and SQL results agree for every year, customer and month",
    "Totals match the course's published ARR table and quarterly totals to the cent",
    "Each bridge adds up; each year's ending ARR equals the next year's starting ARR",
    "The validation script caught a deliberate $0.02 error",
    "Every dashboard number matches the SQL results",
]
slide("Appendix", "Data validation and limitations", f"""
<div class='two'>
  <div><h3>Data validation ({n_pass} of {n_total} checks passed)</h3><ul class='sm'>{''.join(f'<li>{escape(x)}</li>' for x in validation)}</ul></div>
  <div><h3>Limitations</h3><ul class='sm'>{''.join(f'<li>{escape(x)}</li>' for x in limits)}</ul></div>
</div>""", f"""
I calculated every result independently in Python and in SQL, and compared both with the course's published numbers.
All {n_total} checks passed. I also introduced a $0.02 error on purpose to confirm the validation script would catch it, and it did.

The main limits: the data is synthetic, it covers two of five product families,
and it has no sales pipeline, pricing or cancellation reasons. It shows what happened, not why.
""", "Appendix: data validation checks and limitations.")

# 12 --------------------------------------------------------------
slide("Tableau dashboard", "Dashboard 1: ARR overview", """
<img class='shot wide' src='../reports/screenshots/arr_overview.png' alt='' />""", """
The ARR Overview dashboard shows four headline numbers, monthly ARR, the ARR bridge, and a table with every number in the bridge.

The retention rates and headline numbers are calculated in Tableau from the bridge, and each one was checked against the SQL results.

The workbook can be downloaded from the link at the top of this page.
""", "Screenshot of the ARR Overview Tableau dashboard: four headline numbers, monthly ARR line, ARR bridge bars and table.",
      full="reports/screenshots/arr_overview.png")

# 13 --------------------------------------------------------------
slide("Tableau dashboard", "Dashboard 2: acquisition and retention", """
<img class='shot wide' src='../reports/screenshots/why_arr_fell.png' alt='' />""", """
The second dashboard shows contract starts by first-time and existing customers, gross and net retention,
ARR by product family each month, and ARR by region each January.

I used a FIXED level-of-detail expression in Tableau to find each customer's earliest contract date
and separate first-time contracts from later ones.
""", "Screenshot of the second Tableau dashboard: contract starts by customer type, retention, product family and region.",
      full="reports/screenshots/why_arr_fell.png")

# 14 --------------------------------------------------------------
links = [
    ("Tableau workbook (.twbx)", f"{REPO}/raw/main/workbook/saas_arr_retention.twbx", "workbook/saas_arr_retention.twbx", "Opens in Tableau Desktop or the free Tableau Public app"),
    ("GitHub repository", REPO, "README.md", "Overview, findings and how to reproduce every number"),
    ("Data cleaning log", f"{REPO}/blob/main/docs/04_data_cleaning_log.md", "docs/04_data_cleaning_log.md", "10 documented decisions"),
    ("Validation report", f"{REPO}/blob/main/reports/validation_report.txt", "reports/validation_report.txt", f"{n_pass} of {n_total} checks"),
    ("Python and SQL scripts", f"{REPO}/tree/main/scripts", "scripts/", "Profiling, ARR rebuild, SQL validation, Tableau builder"),
    ("Slides (PDF)", f"{REPO}/raw/main/slides/saas_arr_retention_slides.pdf", "slides/saas_arr_retention_slides.pdf", "This deck"),
    ("Churn prediction model (same capstone)", "https://github.com/mmueller03/model_deploy_test", "github.com/mmueller03/model_deploy_test", "ROC-AUC 0.912 model and Streamlit app"),
]
slide("Project files", "Project files and documentation", f"""
<p class='repo'>Repository: <b>{escape(REPO.replace('https://', ''))}</b></p>
<table class='tbl links'><tr><th>File</th><th>Where</th><th>What it is</th></tr>
{''.join(f"<tr><td><b>{escape(a)}</b></td><td><code>{escape(w)}</code></td><td>{escape(c)}</td></tr>" for a, _, w, c in links)}
</table>""", f"""
The GitHub repository holds the Tableau workbook, the Python and SQL scripts, the data cleaning log, the validation report and the processed data.

Download the workbook to explore the dashboards in Tableau Desktop or the free Tableau Public app.

The churn prediction model from the same capstone is linked as well.
""", "Project files: Tableau workbook, GitHub repository, cleaning log, validation report, scripts, slides PDF, churn model repository.")
LINKS = [(a, u, c) for a, u, _, c in links]


# ---------- render ----------
CSS = f"""
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: #888; font-family: 'Segoe UI', Arial, sans-serif; color: {INK}; }}
.slide {{ width: {W}px; height: {H}px; background: #fff; position: relative; overflow: hidden; margin: 0 0 20px; padding: 60px 80px 56px; }}
.slide::before {{ content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 14px; background: linear-gradient({BLUE} 0 50%, {DARK_ORANGE} 50% 100%); }}
.slide > .k {{ font-size: 18px; letter-spacing: .16em; text-transform: uppercase; font-weight: 700; color: {BLUE}; margin: 0 0 10px; }}
.slide > h2 {{ font-size: 42px; line-height: 1.18; margin: 0 0 28px; font-weight: 700; color: {NAVY}; max-width: 1400px; }}
.slide .foot {{ position: absolute; right: 80px; bottom: 22px; font-size: 16px; color: {FAINT}; }}
h3 {{ font-size: 22px; margin: 0 0 16px; color: {INK}; font-weight: 600; }}
p, li {{ font-size: 24px; line-height: 1.5; color: {MUTED}; }}
b {{ color: {INK}; }}
.take {{ position: absolute; left: 80px; right: 80px; bottom: 56px; margin: 0; padding-top: 14px; border-top: 2px solid {LINE}; font-size: 21px; }}
.chart text {{ font-family: 'Segoe UI', Arial, sans-serif; }}
.chart .val {{ font-size: 21px; font-weight: 700; fill: {INK}; }}
.chart .sm {{ font-size: 17px; font-weight: 600; fill: {INK}; }}
.chart .lab {{ font-size: 18px; fill: {MUTED}; }}
.chart .grp {{ font-size: 19px; font-weight: 600; fill: {INK}; }}
.legend {{ display: flex; gap: 26px; font-size: 19px; color: {MUTED}; margin-top: 10px; }}
.legend i {{ display: inline-block; width: 18px; height: 18px; border-radius: 4px; margin-right: 8px; vertical-align: -3px; }}
.two {{ display: grid; grid-template-columns: 1fr 1fr; gap: 60px; }}
.two.wide-left {{ grid-template-columns: auto 1fr; gap: 50px; }}
.aside .big, .card .big {{ font-size: 50px; font-weight: 700; color: {NAVY}; line-height: 1.1; white-space: nowrap; }}
.big small {{ font-size: 26px; color: {MUTED}; font-weight: 600; }}
.aside p {{ margin: 6px 0 30px; }}
.cover {{ padding-top: 130px; }}
.cover .kick {{ font-size: 21px; letter-spacing: .12em; text-transform: uppercase; font-weight: 700; color: {BLUE}; }}
.cover h1 {{ font-size: 70px; line-height: 1.12; color: {NAVY}; margin: 10px 0 30px; }}
.cover .sub {{ font-size: 26px; color: {MUTED}; }}
.cover .sub + .sub {{ margin-top: -6px; font-weight: 600; color: {BLUE}; }}
.cover .sub.note {{ font-weight: 400; color: {MUTED}; font-size: 22px; margin-top: 4px; }}
.aside .cap {{ font-size: 20px; font-weight: 700; color: {BLUE}; letter-spacing: .08em; text-transform: uppercase; margin: 0 0 18px; }}
.repo {{ margin: -8px 0 14px; font-size: 24px; }}
.strip {{ display: flex; gap: 10px; margin-top: 60px; }}
.strip span {{ width: 120px; height: 12px; border-radius: 6px; }}
.cards {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 36px; margin-top: 6px; }}
.card {{ border: 2px solid {LINE}; border-radius: 14px; padding: 38px 34px; min-height: 400px; }}
.card p {{ font-size: 26px; margin: 16px 0 0; }}
.steps {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 22px; margin-top: 30px; }}
.step {{ border-top: 6px solid {BLUE}; background: #f4f6f8; border-radius: 0 0 12px 12px; padding: 24px 22px 28px; min-height: 380px; }}
.step:nth-child(even) {{ border-top-color: {DARK_ORANGE}; }}
.step .num {{ font-size: 40px; font-weight: 700; color: {NAVY}; }}
.step h3 {{ font-size: 27px; margin: 6px 0 12px; }}
.step p {{ margin: 0; font-size: 23px; }}
.shot {{ display: block; border: 2px solid {LINE}; border-radius: 8px; }}
.shot.wide {{ height: 668px; margin: -16px auto 0; }}
ul {{ margin: 0; padding-left: 30px; }} li {{ margin-bottom: 14px; }}
ul.sm li {{ font-size: 23px; }}
code {{ font-size: 18px; color: {BLUE}; }}
.tbl {{ border-collapse: collapse; width: 100%; font-size: 24px; color: {MUTED}; }}
.tbl th {{ text-align: left; font-size: 20px; color: {INK}; border-bottom: 3px solid {NAVY}; padding: 10px 14px; }}
.tbl td {{ padding: 18px 14px; border-bottom: 1px solid {LINE}; vertical-align: top; line-height: 1.35; }}
.tbl td.yes {{ color: {BLUE}; font-weight: 700; }}
.tbl td.no {{ color: {DARK_ORANGE}; font-weight: 700; }}
.tbl.recs td {{ font-size: 23px; padding: 20px 14px; }}
.tbl.links td {{ font-size: 21px; padding: 13px 14px; }}
"""


def deck_html() -> str:
    body = "".join(
        f"<section class='slide' id='s{s['n']}'>"
        + (f"<p class='k'>{escape(s['kicker'])}</p><h2>{escape(s['title'])}</h2>" if s["kicker"] else "")
        + s["body"] + f"<div class='foot'>{s['n']} / {len(SLIDES)}</div></section>"
        for s in SLIDES)
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"


def render() -> None:
    from playwright.sync_api import sync_playwright
    OUT.mkdir(exist_ok=True)
    deck = OUT / "deck.html"
    deck.write_text(deck_html(), encoding="utf-8")
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1.2)
        page.goto(deck.as_uri())
        page.wait_for_load_state("networkidle")
        for s in SLIDES:
            page.locator(f"#s{s['n']}").screenshot(path=str(OUT / f"slide-{s['n']:02d}.png"))
        browser.close()
    print(f"Wrote {len(SLIDES)} slides to {OUT}")


def write_pdf() -> None:
    from PIL import Image
    pages = [Image.open(OUT / f"slide-{s['n']:02d}.png").convert("RGB") for s in SLIDES]
    pages[0].save(OUT / "saas_arr_retention_slides.pdf", save_all=True, append_images=pages[1:], resolution=144)
    print("Wrote the PDF")


def write_index() -> None:
    data = json.dumps([{k: s[k] for k in ("n", "kicker", "title", "notes", "alt", "full")} for s in SLIDES], ensure_ascii=False)
    links = "".join(f"<li><a href='{escape(u)}'>{escape(a)}</a>: {escape(c)}</li>" for a, u, c in LINKS)
    html = (ROOT / "scripts" / "slides_template.html").read_text(encoding="utf-8")
    html = html.replace("/*SLIDES*/[]", data).replace("<!--LINKS-->", links)
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    print("Wrote index.html")


if __name__ == "__main__":
    render()
    write_pdf()
    write_index()
