# Dashboard build guide

The workbook is written by `scripts/05_build_tableau_workbook.py`, so it can be rebuilt in one command. Do not edit the workbook by hand: change the script and run it again.

```
python scripts/05_build_tableau_workbook.py
```

It writes `workbook/saas_arr_retention.twbx`, a packaged workbook with its data inside. Open it in Tableau Desktop or the free Tableau Public app.

## Data sources

| Source | File | Used for |
|---|---|---|
| ARR bridge | `arr_waterfall_long.csv` | Headline numbers, bridge chart, bridge table, retention |
| Monthly ARR | `arr_monthly_by_segment.csv` | ARR trend, product family lines, region table |
| Contracts | `subscription_transactions.csv` | Contracts started by customer type |

## Calculated fields

| Field | Formula (shortened) | Note |
|---|---|---|
| Gross retention | SUM of Beginning, Contraction and Churn / SUM of Beginning | Worked out in Tableau from the bridge, then checked against the answer key |
| Net retention | SUM of Beginning, Expansion, Contraction and Churn / SUM of Beginning | Same |
| Customer Type | `IF [start_date] = {FIXED [customer_name] : MIN([start_date])} THEN "First-time customer" ELSE "Existing customer" END` | A level-of-detail expression: each customer's first start date |
| Headline tiles | e.g. `"$" + STR(ROUND(SUM(IF [year] = 2022 AND [component] = "Beginning ARR" THEN [amount] END) / 1000000, 1)) + "M"` | Text built from the data |

## Dashboards

**ARR Overview** (1440 x 860): ARR on Jan 1, 2022 and 2024, new-customer ARR in 2022, net retention in 2022; monthly ARR; the ARR bridge as stacked bars (blues add ARR, oranges remove it); and a table with every bridge number to the dollar.

**Why ARR Fell**: contracts started each year, first-time against existing customers; gross and net retention; ARR by product family each month; ARR by region on each January 1.

## Look

- One font family: Tableau Medium for text, Tableau Bold for titles and headline numbers.
- Near-black (#1A1A1A) numbers and titles, dark grey (#404040) labels: both pass WCAG AA contrast on white.
- Darker colours than Tableau's defaults: New #1F5A8C, Expansion #6B9BC8, Contraction #E0915C, Churn #A8410C; Elite Plus #1F5A8C, Classic #C8581A.
- No field-name headers, no repeated value axis where the bars carry their numbers, axes in $M, tables to the dollar.

## Checked against the answer key

Every number on both dashboards was read off the pictures in `reports/screenshots/` and matched to `reports/answer_key.txt`: the four headline numbers, all 36 bridge-table cells, all 10 retention rates, all 14 contract-start bars and all 25 region cells.

## Tableau file-format notes

- A calculated field that returns text, used as a measure, is referenced as `[usr:Field:nk]` (nominal). As `:qk` it draws nothing.
- Tableau's million format is `"$"#,##0,,.0M`: the two commas divide by a million.
- Fixed colours live in the data source's own style, keyed by the field as sheets use it (for example `[none:component:nk]`).
