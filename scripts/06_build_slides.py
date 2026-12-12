"""Phase 7: build the presentation: slide pictures (slides/slide-NN.png), a PDF and the web page (index.html).

Every number comes from the SQL answer key in data/answer_key/, the same numbers the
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
    marks = {peak_month: (f"Peak {m(peak_arr)}", "Nov 1, 2021", -48), "2022-01-01": (m(arr22), "Jan 1, 2022", 0),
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
        parts.append(f"<text x='{label_w - 14}' y='{y + bar_h * 1.15}' class='grp' text-anchor='end'>{escape(glabel)}</text>")
        for slabel, v, col in bars:
            w = max(2, plot_w * v / vmax)
            parts.append(f"<rect x='{label_w}' y='{y}' width='{w:.1f}' height='{bar_h}' rx='3' fill='{col}' />")
            parts.append(f"<text x='{label_w + w + 8:.1f}' y='{y + bar_h * 0.75}' class='sm'>{escape(fmt(v))}</text>")
            y += bar_h + gap
    return f"<svg width='{width}' height='{y}' class='chart'>{''.join(parts)}</svg>"


def key(items):
    return "<div class='legend'>" + "".join(f"<span><i style='background:{c}'></i>{escape(n)}</span>" for n, c in items) + "</div>"


# ---------- the slides ----------
SLIDES: list[dict] = []


def slide(kicker, title, body, notes, alt):
    SLIDES.append({"n": len(SLIDES) + 1, "kicker": kicker, "title": title, "body": body,
                   "notes": "\n\n".join(" ".join(p.split()) for p in notes.strip().split("\n\n")), "alt": alt})


lost22 = -(wf[2022]["churn_arr"] + wf[2022]["contraction_arr"])

# 1 ---------------------------------------------------------------
slide("", "SaaS ARR and Retention Analysis", f"""
<div class='cover'>
  <p class='kick'>Optima Life Graduate Capstone &middot; University of Wisconsin-Madison &middot; {AUTHOR}</p>
  <h1>SaaS ARR and Retention Analysis</h1>
  <p class='sub'>{int(checks['contracts']):,} subscription contracts and {int(checks['customers']):,} customers, December 2017 to August 2024</p>
  <p class='sub'>Python &middot; SQL &middot; data validation &middot; Tableau</p>
  <div class='strip'><span style='background:{BLUE}'></span><span style='background:{LIGHT_BLUE}'></span><span style='background:{ORANGE}'></span><span style='background:{DARK_ORANGE}'></span></div>
</div>""", f"""
This project looks at annual recurring revenue, or ARR, for a subscription software business called Optima Life.
It's the course case company from my graduate capstone at UW-Madison, and the data is synthetic course data.

The file has {int(checks['contracts']):,} contracts from {int(checks['customers']):,} customers, for two of the company's five product families.
I rebuilt ARR from the raw contracts in Python, checked it against SQL and the course's own published numbers,
and built two Tableau dashboards to explain what happened.
""", "Title slide: SaaS ARR and Retention Analysis, Optima Life Graduate Capstone, UW-Madison, by Michael Mueller. "
     "8,259 contracts, 1,704 customers. Python, SQL, data validation, Tableau.")

# 2 ---------------------------------------------------------------
slide("Executive summary", "ARR fell 82% in two years because new business stopped, and churn did the rest", f"""
<div class='cards'>
  <div class='card'><div class='big'>{m(arr22)} <small>to</small> {m(arr24)}</div>
    <p>ARR on <b>January 1, 2022</b> against <b>January 1, 2024</b>: down <b>{pct(decline, 0)}</b>.</p></div>
  <div class='card'><div class='big'>{m(F('new_arr_2021'))} <small>to</small> {m(F('new_arr_2022'))}</div>
    <p>ARR from <b>new customers</b> in 2021 against 2022. First-time customers fell from <b>{int(F('first_time_customers_2021'))}</b> to <b>{int(F('first_time_customers_2022'))}</b>.</p></div>
  <div class='card'><div class='big'>{m(-F('churn_2022'), 2)}</div>
    <p>ARR lost to customers who <b>left in 2022</b>, {pct(F('churn_2022_share_of_beginning'), 0)} of the year's {m(wf[2022]['beginning_arr'], 2)} starting base.</p></div>
</div>
<p class='take'><b>Recommendation:</b> treat this as an acquisition problem first. Find out why new contracts stopped,
and use renewal-risk scoring to protect the customers who remain.</p>""", f"""
Three numbers tell the story.

First, ARR fell from {m(arr22)} on January 1, 2022 to {m(arr24)} two years later, an 82% drop.

Second, the drop started with new business. New customers brought in {m(F('new_arr_2021'))} of ARR in 2021,
and only about {m(F('new_arr_2022'))} in 2022. First-time customers went from {int(F('first_time_customers_2021'))} to just {int(F('first_time_customers_2022'))}.

Third, churn did the rest. Customers who left in 2022 took {m(-F('churn_2022'), 2)}, more than half of the starting base,
and with no new customers coming in, nothing replaced it.
So my main recommendation is to treat this as an acquisition problem first, and a retention problem second.
""", "Executive summary. ARR $11.4M on Jan 1, 2022 to $2.1M on Jan 1, 2024, down 82%. New-customer ARR $2.1M in 2021 "
     "to $12K in 2022. Customers who left in 2022 took $6.46M, 57% of the starting base.")

# 3 ---------------------------------------------------------------
steps = [
    ("01", "Data profiling", f"Checked all {int(checks['contracts']):,} contracts for gaps, duplicates and odd values."),
    ("02", "Data cleaning", "Documented 10 decisions, such as how to treat same-day and $0 contracts."),
    ("03", "ARR rebuild", "Rebuilt ARR, the yearly ARR bridge and retention in Python."),
    ("04", "Data validation", f"Rebuilt it again in SQL and against the course's published table: {n_pass} of {n_total} checks pass."),
    ("05", "Visualization", "Built two Tableau dashboards and checked every number on them."),
]
slide("Methodology", "Data preparation, analysis and validation", "<div class='steps'>" + "".join(
    f"<div class='step'><div class='num'>{n}</div><h3>{t}</h3><p>{escape(d)}</p></div>" for n, t, d in steps
) + "</div><p class='take'>Python (openpyxl) &middot; SQL (SQLite: window functions, CTEs) &middot; Tableau Desktop (calculated fields, level-of-detail expressions)</p>", f"""
I started by profiling every contract before changing anything, and wrote down ten cleaning decisions, each with a reason.

Then I rebuilt ARR from the raw contracts in Python. ARR for a contract is its bookings spread over a year.
To check it, I rebuilt the same results a second way in SQL, using the course's own ARR column,
and compared both with the course's published summary table. All {n_total} checks pass, and the totals match to the cent.

Finally I built two Tableau dashboards and checked every number on them against the SQL results.
""", f"Methodology: profiling, 10 cleaning decisions, ARR rebuilt in Python, validated in SQL and against the course table "
     f"({n_pass} of {n_total} checks pass), two Tableau dashboards.")

# 4 ---------------------------------------------------------------
slide("ARR trend", f"ARR peaked at {m(peak_arr)} in November 2021, then fell for two and a half years", f"""
<h3>Total ARR on the first of each month, January 2018 to August 2024</h3>
{trend(monthly)}
<p class='take'>ARR roughly quadrupled during 2020 ({m(wf[2020]['beginning_arr'])} to {m(wf[2020]['ending_arr'])}), then lost {pct(F('decline_peak_month_to_jan_2024'), 0)} of its peak value by January 2024.
The data was not cut off: {int(checks['contracts_ending_after_jan_2024'])} contracts run past January 2024, some into 2026.</p>""", f"""
This is total ARR on the first of every month.
It grew slowly through 2019, very quickly through 2020 and 2021, and peaked at {m(peak_arr)} on November 1, 2021.
From there it fell for two and a half years, to {m(arr24)} in January 2024.

A drop this steep can be a sign that the data export was cut off, so I checked that first.
It wasn't: {int(checks['contracts_ending_after_jan_2024'])} contracts run past January 2024, and some run into 2026.
The decline is real.
""", f"Line chart of monthly ARR: grows to a peak of {m(peak_arr)} on Nov 1, 2021, {m(arr22)} on Jan 1, 2022, {m(arr24)} on Jan 1, 2024.")

# 5 ---------------------------------------------------------------
gain22 = wf[2022]["new_arr"] + wf[2022]["expansion_arr"]
slide("ARR bridge", f"In 2022, ARR lost was {lost22 / gain22:.0f} times ARR gained", f"""
<div class='two wide-left'>
  <div><h3>What added and removed ARR each year (January 1 to January 1)</h3>{bridge()}
  {key([("New", BLUE), ("Expansion", LIGHT_BLUE), ("Contraction", ORANGE), ("Churn", DARK_ORANGE)])}</div>
  <div class='aside'>
    <div class='big'>{m(F('new_arr_2021'))}</div><p>new-customer ARR in 2021</p>
    <div class='big'>{m(F('new_arr_2022'))}</div><p>new-customer ARR in 2022</p>
    <div class='big'>{m(lost22)}</div><p>lost in 2022 to churn and to customers paying less</p>
  </div>
</div>""", f"""
The ARR bridge splits each year's change into four parts.
New is ARR from customers who weren't paying a year earlier. Expansion is existing customers paying more.
Contraction is customers paying less, and churn is customers who left.

Through 2021, new and expansion ARR were larger than the losses, so ARR grew.
In 2022 that flipped. New ARR almost disappeared, about {m(F('new_arr_2022'))}, while churn and contraction took {m(lost22)}.
2023 looked the same, with no new-customer ARR at all.
""", "Stacked bar chart of the ARR bridge by year, 2018 to 2023: gains above zero, losses below. "
     "2022 gains $0.65M against losses of $7.8M.")

# 6 ---------------------------------------------------------------
s = starts
slide("Acquisition", f"Contracts started fell {pct(F('contract_drop_2021_to_2022'), 0)} in one year, and first-time customers stopped", f"""
<div class='two wide-left'>
  <div><h3>Contracts started each year</h3>{starts_chart()}
  {key([("First-time customers", BLUE), ("Existing customers", GREY)])}</div>
  <div class='aside'>
    <div class='big'>{s[2021]['first_time_customers']} <small>to</small> {s[2022]['first_time_customers']}</div><p>first-time customers, 2021 against 2022</p>
    <div class='big'>{s[2021]['contracts']:,} <small>to</small> {s[2023]['contracts']}</div><p>contracts started, 2021 against 2023</p>
  </div>
</div>
<p class='take' style='bottom:40px'>After 2021, almost every contract was a renewal or add-on from an existing customer. 2024 (not shown) had {s[2024]['contracts']} contracts to August.</p>""", f"""
This chart shows where the drop really began.
Contracts started went from {s[2021]['contracts']:,} in 2021 to {s[2022]['contracts']} in 2022, and {s[2023]['contracts']} in 2023.

The blue part is contracts from first-time customers.
There were {s[2020]['first_time_customers']} new customers in 2020 and {s[2021]['first_time_customers']} in 2021.
In 2022 there was {s[2022]['first_time_customers']}, and in 2023 there were none.

So after 2021, the business was only renewing and selling to customers it already had.
The data can't tell us why sales stopped, so that's the first question I'd take to the sales team.
""", "Stacked bars of contracts started per year, first-time against existing customers: 597, 1,088, 2,356, 3,578, 491, 138 "
     "for 2018 to 2023. First-time customers 657 in 2020, 419 in 2021, 1 in 2022, 0 in 2023.")

# 7 ---------------------------------------------------------------
ret_rows = "".join(
    f"<tr><td><b>{y}</b></td><td>{m(wf[y]['beginning_arr'], 2)}</td><td>{pct(wf[y]['gross_retention_rate'])}</td>"
    f"<td class='{'yes' if wf[y]['net_retention_rate'] >= 1 else 'no'}'>{pct(wf[y]['net_retention_rate'])}</td></tr>"
    for y in YEARS if y >= 2019)
slide("Retention", "Existing customers grew in 2020 and 2021, then kept only 37% of ARR in 2022", f"""
<div class='two'>
  <div><table class='tbl'><tr><th>Year</th><th>Starting ARR</th><th>Gross retention</th><th>Net retention</th></tr>{ret_rows}</table></div>
  <div class='aside'>
    <p><b>Gross retention</b> is the share of starting ARR kept, counting only losses. It can't pass 100%.</p>
    <p><b>Net retention</b> also counts upgrades. Above 100% means existing customers grew on their own.</p>
    <p>2018 is left out: it started with one customer. 2019 started small, so its rates swing more.</p>
  </div>
</div>""", f"""
Retention tells the same story from the other side.

Net retention was above 100% in 2020 and 2021: {pct(wf[2020]['net_retention_rate'])} and {pct(wf[2021]['net_retention_rate'])}.
That means customers who stayed spent more, enough to cover everyone who left.
In 2022 net retention fell to {pct(wf[2022]['net_retention_rate'])}, and gross retention to {pct(wf[2022]['gross_retention_rate'])}.

Gross retention was already low in 2020, at {pct(wf[2020]['gross_retention_rate'])}, but new customers hid it.
Once new business stopped, there was nothing left to hide the churn.
""", "Table of retention by year: gross 9.4%, 30.8%, 67.5%, 31.4%, 44.3% and net 21.6%, 106.0%, 111.5%, 37.0%, 49.4% for 2019 to 2023.")

# 8 ---------------------------------------------------------------
def drop(a, b):
    return 1 - b / a


fam_items = [(f, [("2022", fam[(2022, f)], BLUE), ("2024", fam[(2024, f)], ORANGE)]) for f in ("Elite Plus", "Classic")]
regions = ["North America", "Europe", "Asia", "Latin America"]
reg_items = [(r, [("2022", reg[(2022, r)], BLUE), ("2024", reg[(2024, r)], ORANGE)]) for r in regions]
drops = [drop(fam[(2022, f)], fam[(2024, f)]) for f in ("Elite Plus", "Classic")] + [drop(reg[(2022, r)], reg[(2024, r)]) for r in regions]
slide("Products and regions", "The fall hit every product family and every region", f"""
<div class='two'>
  <div><h3>By product family</h3>{hbars(fam_items, 8.5e6, m)}</div>
  <div><h3>By region</h3>{hbars(reg_items, 7.5e6, m)}</div>
</div>
{key([("Jan 1, 2022", BLUE), ("Jan 1, 2024", ORANGE)])}
<p class='take'>Every group lost between {pct(min(drops), 0)} and {pct(max(drops), 0)} of its ARR. A problem this even points to the whole sales engine,
not one product or market.</p>""", f"""
I also checked whether one product or one region caused the decline.
It didn't. Between January 2022 and January 2024, Elite Plus fell from {m(fam[(2022, 'Elite Plus')])} to {m(fam[(2024, 'Elite Plus')])},
and Classic from {m(fam[(2022, 'Classic')])} to {m(fam[(2024, 'Classic')])}.

Every region dropped by a similar amount, between {pct(min(drops), 0)} and {pct(max(drops), 0)}.
When every group falls together like this, it points to something company-wide, like the sales team or pricing,
rather than one weak product or market.
""", "Bar charts of ARR on Jan 1, 2022 and 2024 by product family and region; every group lost 79% to 90%.")

# 9 ---------------------------------------------------------------
slide("Tableau dashboard", "Dashboard 1: ARR overview", f"""
<img class='shot wide' src='../reports/screenshots/arr_overview.png' alt='' />
<p class='take'>Screenshot from Tableau Desktop. The workbook can't run inside this page: download the .twbx from the links on the last slide and open it in Tableau Desktop or the free Tableau Public app.</p>""", """
To finish, here's what the Tableau workbook looks like. It can't run inside this page, so these are screenshots,
and the download link is on the last slide.

This is the first dashboard.
At the top are the four headline numbers: ARR in January 2022 and 2024, new-customer ARR in 2022, and net retention in 2022.
Below are the monthly ARR trend, the ARR bridge, and a table with every number in the bridge.

The retention rates and headline numbers are calculated inside Tableau from the bridge,
and I checked every one against the SQL results.
""", "Screenshot of the ARR Overview Tableau dashboard: four headline numbers, monthly ARR line, ARR bridge bars and table.")

# 10 --------------------------------------------------------------
slide("Tableau dashboard", "Dashboard 2: why ARR fell", f"""
<img class='shot wide' src='../reports/screenshots/why_arr_fell.png' alt='' />
<p class='take'>First-time customers use a FIXED level-of-detail calculation: a contract that starts on the customer's first start date.</p>""", """
The second dashboard explains the drop.
It shows contracts started by first-time and existing customers, gross and net retention,
ARR by product family each month, and ARR by region every January.

The first-time customer split is a Tableau level-of-detail calculation:
it finds each customer's first start date, and checks whether a contract started that day.
""", "Screenshot of the Why ARR Fell Tableau dashboard: contract starts by customer type, retention, product family and region.")

# 11 --------------------------------------------------------------
recs = [
    ("Find out why new sales stopped", "Review the 2021 to 2022 sales pipeline, pricing changes and sales team capacity.", "New contracts and new-customer ARR per quarter"),
    ("Protect the remaining base", "Score renewals by churn risk and focus account managers on the high-value, high-risk customers.", "Gross retention, ARR lost to churn"),
    ("Grow existing accounts", "Expansion covered churn in 2020 and 2021; rebuild upgrade and cross-sell offers.", "Net retention above 100%"),
    ("Watch the bridge monthly", "Report new, expansion, contraction and churn every month, not once a year.", "Time from a drop to a response"),
]
slide("Recommendations", "Recommendations and how to measure them", f"""
<table class='tbl recs'><tr><th>Recommendation</th><th>Proposed action</th><th>Success metric</th></tr>
{''.join(f"<tr><td><b>{escape(a)}</b></td><td>{escape(b)}</td><td>{escape(c)}</td></tr>" for a, b, c in recs)}
</table>""", f"""
I'd recommend four things.

First, find out why new sales stopped. The data shows that they stopped, not why,
so the next step is the sales pipeline, any pricing changes, and the size of the sales team in 2021 and 2022.

Second, protect the customers who are left. In the same capstone I built a churn model that ranks customers by renewal risk,
which is exactly the tool for deciding where account managers spend their time.

Third, rebuild expansion. In 2020 and 2021, existing customers growing their spend covered all the churn.

And fourth, track the ARR bridge every month, so a drop like this shows up in weeks instead of a year later.
""", "Recommendations table: find out why new sales stopped, protect the remaining base, grow existing accounts, "
     "watch the bridge monthly, each with a proposed action and success metric.")

# 12 --------------------------------------------------------------
limits = [
    "Synthetic course data: it shows the method, not a real company's results.",
    "Two of five product families, so retention runs lower than company-wide figures.",
    "No pipeline, pricing or cancellation reasons: the data shows what happened, not why.",
    "2024 is a part year (contracts start up to August).",
    "2018 and 2019 start from very small bases.",
]
validation = [
    "Python and SQL agree on every year, customer and month",
    "Matches the course's published ARR table and quarterly totals to the cent",
    "Each bridge adds up; each year's end equals the next year's start",
    "Checker tested by changing one number on purpose",
    "Every dashboard number matched to the answer key",
]
slide("Appendix", "Data validation and limitations", f"""
<div class='two'>
  <div><h3>Data validation ({n_pass} of {n_total} checks pass)</h3><ul class='sm'>{''.join(f'<li>{escape(x)}</li>' for x in validation)}</ul></div>
  <div><h3>Limitations</h3><ul class='sm'>{''.join(f'<li>{escape(x)}</li>' for x in limits)}</ul></div>
</div>""", f"""
For data validation, I built every result two separate ways, in Python and in SQL, and compared both with the course's published numbers.
All {n_total} checks pass. I also changed one number by two cents on purpose to make sure the checker would catch it, and it did.

The main limits: this is synthetic course data covering two of five product families,
and it has no sales pipeline or pricing data, so it shows what happened but not why.
""", "Appendix: data validation checks and limitations.")

# 13 --------------------------------------------------------------
links = [
    ("Tableau workbook (.twbx)", f"{REPO}/raw/main/workbook/saas_arr_retention.twbx", "Opens in Tableau Desktop or the free Tableau Public app"),
    ("GitHub repository", REPO, "README, every script, data and report"),
    ("Data cleaning log", f"{REPO}/blob/main/docs/04_data_cleaning_log.md", "10 documented decisions"),
    ("Validation report", f"{REPO}/blob/main/reports/validation_report.txt", f"{n_pass} of {n_total} checks"),
    ("Python and SQL scripts", f"{REPO}/tree/main/scripts", "Profile, prep, SQL answer key, validation, Tableau builder"),
    ("Slides (PDF)", f"{REPO}/raw/main/slides/saas_arr_retention_slides.pdf", "This deck"),
    ("Churn prediction model (same capstone)", "https://github.com/mmueller03/model_deploy_test", "ROC-AUC 0.912 model and Streamlit app"),
]
slide("Project files", "Project files and links", f"""
<table class='tbl links'><tr><th>File</th><th>Where</th><th>What it is</th></tr>
{''.join(f"<tr><td><b>{escape(a)}</b></td><td><code>{escape(u.replace('https://', ''))}</code></td><td>{escape(c)}</td></tr>" for a, u, c in links)}
</table>""", f"""
Everything behind this presentation is in the GitHub repository: the Tableau workbook, the Python and SQL scripts,
the cleaning log, the validation report and the data.
The Tableau workbook can't play inside this page, so download the .twbx file and open it in Tableau Desktop or the free Tableau Public app.

The churn prediction model from the same capstone is linked too.
""", "Links: Tableau workbook, GitHub repository, cleaning log, validation report, scripts, slides PDF, churn model repository.")
LINKS = links

# The Tableau dashboards are shown near the end as a demonstration, just before the links slide,
# because the workbook itself can't run inside this page.
demo = [x for x in SLIDES if x["kicker"] == "Tableau dashboard"]
SLIDES = [x for x in SLIDES if x not in demo[:]][:-1] + demo + [SLIDES[-1]]
for i, x in enumerate(SLIDES, 1):
    x["n"] = i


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
.shot.wide {{ height: 570px; margin: -14px auto 0; }}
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
    data = json.dumps([{k: s[k] for k in ("n", "kicker", "title", "notes", "alt")} for s in SLIDES], ensure_ascii=False)
    links = "".join(f"<li><a href='{escape(u)}'>{escape(a)}</a>: {escape(c)}</li>" for a, u, c in LINKS)
    html = (ROOT / "scripts" / "slides_template.html").read_text(encoding="utf-8")
    html = html.replace("/*SLIDES*/[]", data).replace("<!--LINKS-->", links)
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    print("Wrote index.html")


if __name__ == "__main__":
    render()
    write_pdf()
    write_index()
