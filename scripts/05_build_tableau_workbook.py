"""Phase 6: write the Tableau workbook (workbook/saas_arr_retention.twb and .twbx).

The workbook is generated as XML, so it can be rebuilt in one command if the data
changes. It reads three files from data/processed/, all of which passed
scripts/04_validate_results.py:

    arr_waterfall_long.csv       the ARR bridge, one row per year and component
    arr_monthly_by_segment.csv   ARR on the 1st of each month, by product family and region
    subscription_transactions.csv  the 8,259 cleaned contracts

The retention rates, headline numbers and "first-time customer" split are calculated
inside Tableau (calculated fields and a FIXED level-of-detail expression), not read
from a file, so the dashboard numbers are a real check against the answer key.

The .twb points at data/processed on this computer and stays out of git. The .twbx is
a zip holding the workbook and its data, so it opens anywhere. Open it in Tableau
Desktop or Tableau Public (free).

Usage: python scripts/05_build_tableau_workbook.py
"""

import csv
import uuid
import zipfile
from xml.sax.saxutils import escape, quoteattr

from config import PROCESSED, WORKBOOK_DIR

OUT = WORKBOOK_DIR / "saas_arr_retention.twb"
FCP = "_.fcp.ObjectModelEncapsulateLegacy."

# One font family, heavier than Tableau's thin default so text reads well on white.
FONT, FONT_BOLD = "Tableau Medium", "Tableau Bold"
# Near-black numbers and titles, dark grey labels: both pass WCAG AA contrast on white (4.5:1 or more).
INK, MUTED, FAINT = "#1A1A1A", "#404040", "#595959"

# Bridge colours: blues add ARR, oranges take it away. Darker than Tableau's defaults.
COMPONENT_COLOURS = {"New": "#1f5a8c", "Expansion": "#6b9bc8", "Contraction": "#e0915c", "Churn": "#a8410c"}
FAMILY_COLOURS = {"Elite Plus": "#1f5a8c", "Classic": "#c8581a"}
CUSTOMER_COLOURS = {"First-time customer": "#1f5a8c", "Existing customer": "#7a8794"}

MILLIONS = 'n"$"#,##0,,.0M;-"$"#,##0,,.0M'  # Tableau's own way: the ",," divides by a million
DOLLARS = 'n"$"#,##0;-"$"#,##0'
THOUSANDS = 'n"$"#,##0,K;-"$"#,##0,K'


def kpi_sum(cond):
    return f"SUM(IF {cond} THEN [amount] END)"


BEGIN_2022 = kpi_sum('[year] = 2022 AND [component] = "Beginning ARR"')

SOURCES = {
    "bridge": {
        "caption": "ARR bridge", "csv": "arr_waterfall_long.csv",
        "types": {"year": "integer", "component": "string", "sort_order": "integer",
                  "direction": "string", "amount": "real"},
        "dims": {"year", "sort_order"},
        "calcs": {
            "Calc_Amount": ("ARR", "real", "measure", "SUM([amount])", DOLLARS),
            # Same sum, read in millions, for the bridge chart's axis (the table keeps every dollar).
            "Calc_Change": ("Change in ARR", "real", "measure", "SUM([amount])", MILLIONS),
            # Retention, worked out from the bridge components for each year.
            "Calc_GRR": ("Gross retention", "real", "measure",
                         'SUM(IF [component] = "Beginning ARR" OR [component] = "Contraction" OR [component] = "Churn" '
                         'THEN [amount] END) / SUM(IF [component] = "Beginning ARR" THEN [amount] END)', "p0.0%"),
            "Calc_NRR": ("Net retention", "real", "measure",
                         'SUM(IF [component] = "Beginning ARR" OR [component] = "Expansion" OR [component] = "Contraction" '
                         'OR [component] = "Churn" THEN [amount] END) / SUM(IF [component] = "Beginning ARR" THEN [amount] END)',
                         "p0.0%"),
            # Headline tiles: text built from the data, so a reader sees $11.4M rather than 11435764.
            "Calc_KPI_ARR2022": ("ARR Jan 2022", "string", "measure",
                                 f'"$" + STR(ROUND({BEGIN_2022} / 1000000, 1)) + "M"', None),
            "Calc_KPI_ARR2024": ("ARR Jan 2024", "string", "measure",
                                 '"$" + STR(ROUND(' + kpi_sum('[year] = 2023 AND [component] = "Ending ARR"')
                                 + ' / 1000000, 1)) + "M"', None),
            "Calc_KPI_New2022": ("New ARR 2022", "string", "measure",
                                 '"$" + STR(INT(ROUND(' + kpi_sum('[year] = 2022 AND [component] = "New"')
                                 + ' / 1000))) + "K"', None),
            "Calc_KPI_NRR2022": ("Net retention 2022", "string", "measure",
                                 'STR(INT(ROUND(100 * ' + kpi_sum('[year] = 2022 AND [component] <> "New" AND '
                                                                   '[component] <> "Ending ARR"')
                                 + f' / {BEGIN_2022}))) + "%"', None),
        },
        "aliases": {"sort_order": {1: "Beginning ARR", 2: "New", 3: "Expansion", 4: "Contraction",
                                   5: "Churn", 6: "Ending ARR"}},
        "colours": {"component": COMPONENT_COLOURS},
    },
    "monthly": {
        "caption": "Monthly ARR", "csv": "arr_monthly_by_segment.csv",
        "types": {"month": "date", "year": "integer", "month_num": "integer", "product_family": "string",
                  "region": "string", "arr": "real"},
        "dims": {"year", "month_num"},
        "calcs": {
            "Calc_ARR": ("ARR", "real", "measure", "SUM([arr])", MILLIONS),
            "Calc_ARR_K": ("ARR ($K)", "real", "measure", "SUM([arr])", THOUSANDS),
        },
        "aliases": {},
        "colours": {"product_family": FAMILY_COLOURS},
    },
    "contracts": {
        "caption": "Contracts", "csv": "subscription_transactions.csv",
        "types": {"transaction_id": "integer", "customer_name": "string", "start_date": "date", "end_date": "date",
                  "start_year": "integer", "product_family": "string", "region": "string", "account_owner": "string",
                  "bookings": "integer", "term_days": "integer", "arr": "real", "customer_type": "string"},
        "dims": {"transaction_id", "start_year"},
        "calcs": {
            "Calc_Contracts": ("Contracts", "integer", "measure", "COUNT([transaction_id])", "n#,##0"),
            # Level-of-detail expression: each customer's first start date, so a contract that starts
            # that day belongs to a first-time customer. Checked against the SQL answer key.
            "Calc_CustType": ("Customer Type", "string", "dimension",
                              'IF [start_date] = {FIXED [customer_name] : MIN([start_date])} '
                              'THEN "First-time customer" ELSE "Existing customer" END', None),
        },
        "aliases": {},
        "colours": {"Calc_CustType": CUSTOMER_COLOURS},
    },
}
REMOTE = {"integer": 20, "string": 129, "date": 133, "real": 5}
HEADER_WIDTH = {"region": 120, "sort_order": 120, "Calc_CustType": 150}


def ds_name(key):
    return f"federated.arr{key}"


def obj_id(key):
    return f"{SOURCES[key]['csv']}_{uuid.uuid5(uuid.NAMESPACE_URL, key).hex.upper()}"


def uid():
    return "{" + str(uuid.uuid4()).upper() + "}"


def ref(ds, field, kind):
    """Shelf reference. kind: nk (discrete), usr (calculated measure), tmn (month, continuous)."""
    d = ds_name(ds)
    if kind == "usr":
        return f"[{d}].[usr:{field}:qk]"
    if kind == "usrn":  # a calculated measure that returns text (headline tiles)
        return f"[{d}].[usr:{field}:nk]"
    if kind == "tmn":
        return f"[{d}].[tmn:{field}:qk]"
    return f"[{d}].[none:{field}:{kind}]"


def aliases(ds, name):
    a = SOURCES[ds]["aliases"].get(name)
    if not a:
        return ""
    return "<aliases>" + "".join(f"<alias key='{k}' value={quoteattr(v)} />" for k, v in a.items()) + "</aliases>"


def column_def(ds, name):
    src = SOURCES[ds]
    if name in src["calcs"]:
        cap, dt, role, formula, fmt = src["calcs"][name]
        typ = "quantitative" if role == "measure" and dt != "string" else "nominal"
        fmt_attr = f" default-format={quoteattr(fmt)}" if fmt else ""
        return (f"<column caption={quoteattr(cap)} datatype='{dt}'{fmt_attr} name='[{name}]' role='{role}' type='{typ}'>"
                f"<calculation class='tableau' formula={quoteattr(formula)} />{aliases(ds, name)}</column>")
    dt = src["types"][name]
    role = "dimension" if dt in ("string", "date") or name in src["dims"] else "measure"
    typ = {"string": "nominal", "date": "ordinal"}.get(dt, "ordinal" if role == "dimension" else "quantitative")
    cap = name.replace("_", " ").title()
    return f"<column caption={quoteattr(cap)} datatype='{dt}' name='[{name}]' role='{role}' type='{typ}'>{aliases(ds, name)}</column>" \
        if aliases(ds, name) else f"<column caption={quoteattr(cap)} datatype='{dt}' name='[{name}]' role='{role}' type='{typ}' />"


def instance(field, kind):
    if kind == "usrn":
        return f"<column-instance column='[{field}]' derivation='User' name='[usr:{field}:nk]' pivot='key' type='nominal' />"
    if kind == "usr":
        return f"<column-instance column='[{field}]' derivation='User' name='[usr:{field}:qk]' pivot='key' type='quantitative' />"
    if kind == "tmn":
        return (f"<column-instance column='[{field}]' derivation='Month-Trunc' name='[tmn:{field}:qk]' "
                f"pivot='key' type='quantitative' />")
    typ = "nominal" if kind == "nk" else "quantitative"
    return f"<column-instance column='[{field}]' derivation='None' name='[none:{field}:{kind}]' pivot='key' type='{typ}' />"


def one_filter(ds, f, v):
    """(field, value) keeps only value; (field, '!value') leaves it out. Numbers are written bare."""
    exclude = v.startswith("!")
    v = v.lstrip("!")
    member = v if v.lstrip("-").isdigit() else f'"{v}"'
    lvl = f"[none:{f}:nk]"
    if exclude:
        return (f"<filter class='categorical' column='{ref(ds, f, 'nk')}'>"
                f"<groupfilter function='except' user:ui-domain='database' user:ui-enumeration='exclusive' "
                f"user:ui-marker='enumerate'><groupfilter function='level-members' level='{lvl}' />"
                f"<groupfilter function='member' level='{lvl}' member={quoteattr(member)} /></groupfilter></filter>")
    return (f"<filter class='categorical' column='{ref(ds, f, 'nk')}'>"
            f"<groupfilter function='member' level='{lvl}' member={quoteattr(member)} "
            f"user:ui-domain='database' user:ui-enumeration='inclusive' user:ui-marker='enumerate' /></filter>")


def worksheet(name, ds, title, rows, cols, mark, encodings=(), labels=False, filters=(), axis_titles=None,
              hide_axis=False, fmt=None):
    """rows/cols: lists of (field, kind); encodings: (channel, field, kind); fmt: {field: format} for labels."""
    src = SOURCES[ds]
    used = set(rows) | set(cols) | {(f, k) for _, f, k in encodings} | {(f, "nk") for f, _ in filters}
    deps = "".join(column_def(ds, c) for c in list(src["types"]) + list(src["calcs"]))
    insts = "".join(instance(f, k) for f, k in sorted(used))
    filt = "".join(one_filter(ds, f, v) for f, v in filters)
    slices = ("<slices>" + "".join(f"<column>{ref(ds, f, 'nk')}</column>" for f, _ in filters) + "</slices>") if filters else ""
    enc = "".join(f"<{ch} column='{ref(ds, f, k)}' />" for ch, f, k in encodings)
    # One dark colour for marks that have no colour field (single lines and bars).
    plain = "" if any(ch == "color" for ch, _, _ in encodings) or mark == "Text" else \
        "<format attr='mark-color' value='#1f5a8c' />"
    label_on = ("<format attr='mark-labels-show' value='true' />"
                "<format attr='mark-labels-cull' value='false' />") if labels else ""
    label_style = f"<style><style-rule element='mark'>{plain}{label_on}</style-rule></style>" if plain or label_on else ""
    kpi = mark == "Text" and not rows and not cols
    axis = []
    for items, scope in ((rows, "rows"), (cols, "cols")):
        for f, k in items:
            if k == "nk":
                continue
            r = ref(ds, f, k)
            if hide_axis and k == "usr":
                axis.append(f"<format attr='display' class='0' field='{r}' scope='{scope}' value='false' />")
            title_text = "" if k == "tmn" else (axis_titles or {}).get(f)
            if title_text is not None:
                axis.append(f"<format attr='title' class='0' field='{r}' scope='{scope}' value={quoteattr(title_text)} />"
                            f"<format attr='subtitle' class='0' field='{r}' scope='{scope}' value='' />"
                            f"<format attr='auto-subtitle' class='0' field='{r}' scope='{scope}' value='false' />")
            if f in ("Calc_GRR", "Calc_NRR"):
                axis.append(f"<format attr='text-format' field='{r}' value='p0%' />")

    label_fmt = "".join(f"<format attr='text-format' field='{ref(ds, f, 'usr')}' value={quoteattr(v)} />"
                        for f, v in (fmt or {}).items())
    sheet_style = (
        "<style>"
        f"<style-rule element='worksheet'><format attr='font-family' value='{FONT}' /><format attr='color' value='{INK}' />"
        "<format attr='display-field-labels' scope='cols' value='false' />"
        "<format attr='display-field-labels' scope='rows' value='false' /></style-rule>"
        f"<style-rule element='header'><format attr='font-family' value='{FONT}' /><format attr='font-size' value='10' />"
        f"<format attr='color' value='{MUTED}' />"
        + "".join(f"<format attr='width' field='{ref(ds, f, k)}' value='{HEADER_WIDTH[f]}' />" for f, k in rows if f in HEADER_WIDTH)
        + "</style-rule>"
        f"<style-rule element='axis'><format attr='font-family' value='{FONT}' /><format attr='font-size' value='10' />"
        f"<format attr='color' value='{MUTED}' />{''.join(axis)}</style-rule>"
        f"<style-rule element='label'><format attr='font-family' value='{FONT}' /><format attr='font-size' value='10' />"
        f"<format attr='color' value='{INK}' />{label_fmt}</style-rule>"
        "<style-rule element='gridline'><format attr='line-visibility' scope='cols' value='off' /></style-rule>"
        "<style-rule element='zeroline'><format attr='line-visibility' scope='cols' value='off' /></style-rule>"
        + (f"<style-rule element='cell'><format attr='font-size' value='22' /><format attr='font-family' value='{FONT_BOLD}' />"
           f"<format attr='color' value='{INK}' /><format attr='text-align' value='center' />"
           "<format attr='vertical-align' value='center' /></style-rule>" if kpi else "")
        + (f"<style-rule element='cell'><format attr='font-size' value='10' /><format attr='font-family' value='{FONT}' />"
           f"<format attr='color' value='{INK}' /><format attr='text-align' value='right' />{label_fmt}</style-rule>"
           if mark == "Text" and not kpi else "")
        + "</style>")

    def shelf(items):
        dims = [ref(ds, f, k) for f, k in items if k == "nk"]
        meas = [ref(ds, f, k) for f, k in items if k != "nk"]
        parts = dims + ([meas[0]] if len(meas) == 1 else ["(" + " + ".join(meas) + ")"] if meas else [])
        if not parts:
            return ""
        return parts[0] if len(parts) == 1 else "(" + " / ".join(parts) + ")"

    return f"""
    <worksheet name={quoteattr(name)}>
      <layout-options><title><formatted-text><run fontcolor='{INK}' fontname='{FONT_BOLD}' fontsize='12'>{escape(title)}</run></formatted-text></title></layout-options>
      <table>
        <view>
          <datasources><datasource caption={quoteattr(src['caption'])} name='{ds_name(ds)}' /></datasources>
          <datasource-dependencies datasource='{ds_name(ds)}'>{deps}{insts}</datasource-dependencies>
          {filt}{slices}
          <aggregation value='true' />
        </view>
        {sheet_style}
        <panes>
          <pane selection-relaxation-option='selection-relaxation-allow'>
            <view><breakdown value='auto' /></view>
            <mark class='{mark}' />
            <encodings>{enc}</encodings>
            {label_style}
          </pane>
        </panes>
        <rows>{shelf(rows)}</rows>
        <cols>{shelf(cols)}</cols>
      </table>
      <simple-id uuid='{uid()}' />
    </worksheet>"""


def datasource(key):
    src = SOURCES[key]
    types, d, oid, conn = src["types"], ds_name(key), obj_id(key), f"textscan.arr{key}"
    cols = "".join(f"<column datatype='{dt}' name='{c}' ordinal='{i}' />" for i, (c, dt) in enumerate(types.items()))
    table = src["csv"].replace(".csv", "#csv")
    relation = (f"<relation connection='{conn}' name='{src['csv']}' table='[{table}]' type='table'>"
                f"<columns character-set='UTF-8' header='yes' locale='en_US' separator=','>{cols}</columns></relation>")
    records = "".join(
        f"<metadata-record class='column'><remote-name>{c}</remote-name><remote-type>{REMOTE[dt]}</remote-type>"
        f"<local-name>[{c}]</local-name><parent-name>[{src['csv']}]</parent-name>"
        f"<remote-alias>{c}</remote-alias><ordinal>{i}</ordinal><local-type>{dt}</local-type>"
        f"<aggregation>{'Sum' if dt in ('integer', 'real') else 'Year' if dt == 'date' else 'Count'}</aggregation>"
        f"<contains-null>true</contains-null><object-id>[{oid}]</object-id></metadata-record>"
        for i, (c, dt) in enumerate(types.items()))
    defs = "".join(column_def(key, c) for c in list(types) + list(src["calcs"]))
    colour_fields = "".join(instance(f, "nk") for f in src["colours"])
    colours = "".join(
        f"<style-rule element='mark'><encoding attr='color' field='[none:{f}:nk]' type='palette'>"
        + "".join(f"<map to='{c}'><bucket>&quot;{v}&quot;</bucket></map>" for v, c in m.items())
        + "</encoding></style-rule>" for f, m in src["colours"].items())
    fcp = lambda flag: relation.replace("<relation ", f"<{FCP}{flag}...relation ").replace("</relation>", f"</{FCP}{flag}...relation>")
    return f"""
    <datasource caption={quoteattr(src['caption'])} inline='true' name='{d}' version='18.1'>
      <connection class='federated'>
        <named-connections>
          <named-connection caption={quoteattr(src['csv'][:-4])} name='{conn}'>
            <connection class='textscan' directory={quoteattr(PROCESSED.as_posix())} filename='{src['csv']}' password='' server='' />
          </named-connection>
        </named-connections>
        {fcp('false')}
        {fcp('true')}
        <metadata-records>{records}</metadata-records>
      </connection>
      <aliases enabled='yes' />
      <column caption={quoteattr(src['csv'])} datatype='table' name='[__tableau_internal_object_id__].[{oid}]' role='measure' type='quantitative' />
      {defs}
      {colour_fields}
      <layout dim-ordering='alphabetic' measure-ordering='alphabetic' show-structure='true' />
      <!-- Fixed colours live in the data source, keyed by the field as the sheets use it. -->
      <style>{colours}</style>
      <{FCP}true...object-graph><objects>
        <object caption={quoteattr(src['csv'])} id='{oid}'>
          <properties context=''>{relation}</properties>
        </object>
      </objects></{FCP}true...object-graph>
    </datasource>"""


SHEETS = [
    # name, data source, title, rows, cols, mark, encodings, labels, filters, axis titles, hide value axis, label formats
    ("KPI ARR Jan 2022", "bridge", "ARR on Jan 1, 2022", [], [], "Text", [("text", "Calc_KPI_ARR2022", "usrn")]),
    ("KPI ARR Jan 2024", "bridge", "ARR on Jan 1, 2024", [], [], "Text", [("text", "Calc_KPI_ARR2024", "usrn")]),
    ("KPI New ARR 2022", "bridge", "New-customer ARR added in 2022", [], [], "Text", [("text", "Calc_KPI_New2022", "usrn")]),
    ("KPI Net Retention 2022", "bridge", "Net revenue retention, 2022", [], [], "Text", [("text", "Calc_KPI_NRR2022", "usrn")]),
    ("ARR Trend", "monthly", "ARR on the first of each month, Jan 2018 to Aug 2024",
     [("Calc_ARR", "usr")], [("month", "tmn")], "Line", [], False, (), {"Calc_ARR": "ARR"}),
    ("ARR Bridge", "bridge", "What added and removed ARR each year (Jan 1 to Jan 1)",
     [("Calc_Change", "usr")], [("year", "nk")], "Bar", [("color", "component", "nk")], False,
     [("direction", "!base")], {"Calc_Change": "Change in ARR"}, False, None),
    ("Bridge Table", "bridge", "ARR bridge, every number",
     [("sort_order", "nk")], [("year", "nk")], "Text", [("text", "Calc_Amount", "usr")], False, (), None, False,
     {"Calc_Amount": DOLLARS}),
    ("Retention", "bridge", "Share of starting ARR kept each year",
     [("Calc_GRR", "usr"), ("Calc_NRR", "usr")], [("year", "nk")], "Line",
     [], True, [("year", "!2018")],
     {"Calc_GRR": "Gross retention", "Calc_NRR": "Net retention"}, False, {"Calc_GRR": "p0.0%", "Calc_NRR": "p0.0%"}),
    ("Contract Starts", "contracts", "Contracts started each year, by customer type",
     [("Calc_CustType", "nk"), ("Calc_Contracts", "usr")], [("start_year", "nk")], "Bar",
     [("color", "Calc_CustType", "nk"), ("text", "Calc_Contracts", "usr")], True, [("start_year", "!2017")],
     None, True, None),
    ("ARR by Product", "monthly", "ARR by product family, first of each month",
     [("Calc_ARR", "usr")], [("month", "tmn")], "Line", [("color", "product_family", "nk")], False, (), {"Calc_ARR": "ARR"}),
    ("Region Table", "monthly", "ARR by region on Jan 1 ($ thousands)",
     [("region", "nk")], [("year", "nk")], "Text", [("text", "Calc_ARR_K", "usr")], False, [("month_num", "1")],
     None, False, {"Calc_ARR_K": THOUSANDS}),
]

FOOTER = ("Data: synthetic subscription contracts from the GB895 capstone course case (M.S. Business Analytics, "
          "UW-Madison), 2 of 5 product families. 8,259 contracts, 1,704 customers, starts Dec 2017 to Aug 2024. "
          "Rebuilt in Python, checked against SQL and the course's published totals (74 of 74 checks).")


def legend_runs(colours):
    runs = []
    for name, col in colours.items():
        runs.append(f"<run fontcolor='{col}' fontname='{FONT_BOLD}' fontsize='12'>&#9632; </run>"
                    f"<run fontcolor='{MUTED}' fontname='{FONT}' fontsize='10'>{escape(name)}     </run>")
    return "".join(runs)


DASHBOARDS = [
    ("ARR Overview", "ARR fell 82% in two years after new business stopped",
     "ARR is each contract's bookings spread over a year, counted on the days the contract is active. "
     "The bridge compares each customer's ARR on one January 1 with the next. ARR peaked at $12.6M on Nov 1, 2021.",
     [("KPI ARR Jan 2022", 0, 9, 25, 15), ("KPI ARR Jan 2024", 25, 9, 25, 15),
      ("KPI New ARR 2022", 50, 9, 25, 15), ("KPI Net Retention 2022", 75, 9, 25, 15),
      ("ARR Trend", 0, 24, 46, 63), ("ARR Bridge", 46, 24, 54, 35), ("Bridge Table", 46, 63, 54, 24)],
     [(46, 59, 54, 4, COMPONENT_COLOURS)]),
    ("Why ARR Fell", "First-time customers stopped arriving after 2021, and existing customers could not carry ARR",
     "Gross retention counts only losses (cannot pass 100%). Net retention also counts upgrades: above 100% means "
     "existing customers grew. 2018 has a one-customer base and is left out of retention. 2024 runs to August only.",
     [("Contract Starts", 0, 9, 50, 40), ("Retention", 50, 9, 50, 40),
      ("ARR by Product", 0, 49, 50, 35), ("Region Table", 50, 49, 50, 39)],
     [(0, 84, 50, 4, FAMILY_COLOURS)]),
]


def dashboard(name, title, note, zones, legends):
    z = []
    next_id = [3]

    def zid():
        next_id[0] += 1
        return next_id[0]

    def box(x, y, w, h):
        return f"x='{x * 1000}' y='{y * 1000}' w='{w * 1000}' h='{h * 1000}'"

    z.append(f"<zone id='{zid()}' type-v2='text' {box(0, 0, 100, 9)}><formatted-text>"
             f"<run fontcolor='{INK}' fontname='{FONT_BOLD}' fontsize='17'>{escape(title)}</run></formatted-text></zone>")
    for sheet, x, y, w, h in zones:
        z.append(f"<zone id='{zid()}' name={quoteattr(sheet)} {box(x, y, w, h)} />")
    for x, y, w, h, colours in legends:
        z.append(f"<zone id='{zid()}' type-v2='text' {box(x, y, w, h)}><formatted-text>{legend_runs(colours)}"
                 f"</formatted-text></zone>")
    z.append(f"<zone id='{zid()}' type-v2='text' {box(0, 88, 100, 7)}><formatted-text>"
             f"<run fontcolor='{MUTED}' fontname='{FONT}' fontsize='11'>{escape(note)}</run></formatted-text></zone>")
    z.append(f"<zone id='{zid()}' type-v2='text' {box(0, 95, 100, 5)}><formatted-text>"
             f"<run fontcolor='{FAINT}' fontname='{FONT}' fontsize='9'>{escape(FOOTER)}</run></formatted-text></zone>")
    return f"""
    <dashboard name={quoteattr(name)}>
      <style />
      <size maxheight='860' maxwidth='1440' minheight='860' minwidth='1440' sizing-mode='fixed' />
      <zones>
        <zone id='1' type-v2='layout-basic' x='0' y='0' w='100000' h='100000'>
          {''.join(z)}
        </zone>
      </zones>
      <simple-id uuid='{uid()}' />
    </dashboard>"""


def sheet_args(s):
    s = list(s) + [None] * (12 - len(s))
    name, ds, title, rows, cols, mark, enc, labels, filters, axis_titles, hide_axis, fmt = s
    return dict(name=name, ds=ds, title=title, rows=rows, cols=cols, mark=mark, encodings=enc or (),
                labels=bool(labels), filters=filters or (), axis_titles=axis_titles, hide_axis=bool(hide_axis), fmt=fmt)


def main():
    for key, src in SOURCES.items():
        with open(PROCESSED / src["csv"], newline="", encoding="utf-8") as f:
            header = next(csv.reader(f))
        if header != list(src["types"]):
            raise SystemExit(f"Columns in {src['csv']} differ from the workbook definition. Update SOURCES first.")

    sheets = "".join(worksheet(**sheet_args(s)) for s in SHEETS)
    dashboards = "".join(dashboard(*d) for d in DASHBOARDS)
    cards = ("<cards><edge name='left'><strip size='160'><card type='pages' /><card type='filters' />"
             "<card type='marks' /></strip></edge><edge name='top'><strip size='31'><card type='columns' /></strip>"
             "<strip size='31'><card type='rows' /></strip><strip size='31'><card type='title' /></strip></edge></cards>")
    windows = "".join(f"<window class='worksheet' name={quoteattr(s[0])}>{cards}<simple-id uuid='{uid()}' /></window>"
                      for s in SHEETS)
    windows += "".join(
        f"<window class='dashboard'{' maximized=' + chr(39) + 'true' + chr(39) if i == 0 else ''} name={quoteattr(d[0])}><viewpoints>"
        + "".join(f"<viewpoint name={quoteattr(zn[0])}><zoom type='entire-view' /></viewpoint>" for zn in sorted(d[3]))
        + f"</viewpoints><active id='-1' /><simple-id uuid='{uid()}' /></window>" for i, d in enumerate(DASHBOARDS))
    xml = f"""<?xml version='1.0' encoding='utf-8' ?>
<workbook original-version='18.1' source-build='2026.3.0 (20263.26.1120.1648)' source-platform='win' version='18.1' xmlns:user='http://www.tableausoftware.com/xml/user'>
  <document-format-change-manifest>
    <ObjectModelEncapsulateLegacy />
    <ObjectModelTableType />
    <SchemaViewerObjectModel />
    <SheetIdentifierTracking />
    <WindowsPersistSimpleIdentifiers />
  </document-format-change-manifest>
  <preferences />
  <datasources>{''.join(datasource(k) for k in SOURCES)}
  </datasources>
  <worksheets>{sheets}
  </worksheets>
  <dashboards>{dashboards}
  </dashboards>
  <windows source-height='30'>{windows}</windows>
</workbook>
"""
    WORKBOOK_DIR.mkdir(exist_ok=True)
    OUT.write_text(xml, encoding="utf-8")
    print(f"Wrote {OUT}")

    # Packaged workbook (.twbx): inside the zip, the data sources point at Data/processed.
    packed = xml.replace(f"directory={quoteattr(PROCESSED.as_posix())}", "directory='Data/processed'")
    assert packed != xml, "data source path not found"
    twbx = OUT.with_suffix(".twbx")
    with zipfile.ZipFile(twbx, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(OUT.name, packed)
        for src in SOURCES.values():
            zf.write(PROCESSED / src["csv"], f"Data/processed/{src['csv']}")
    print(f"Wrote {twbx}")


if __name__ == "__main__":
    main()
