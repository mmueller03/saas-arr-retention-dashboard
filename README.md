# SaaS ARR and retention analysis: Python, SQL and Tableau

By Michael Mueller. Optima Life Graduate Capstone (GB895, M.S. Business Analytics, University of Wisconsin-Madison).

**[View the presentation (slides with speaker notes)](https://mmueller03.github.io/saas-arr-retention-dashboard/)** ·
**[Download the Tableau workbook (.twbx)](workbook/saas_arr_retention.twbx)**

**Business question.** Annual recurring revenue (ARR) for a subscription software business fell hard after 2021. Did existing customers leave, or did new customers stop signing?

**Data.** 8,259 subscription contracts from 1,704 customers, starting December 2017 to August 2024, for two of the company's five product families. Synthetic course data: the company and every name are made up.

**Tools.** Python (openpyxl) to profile, clean and rebuild ARR. SQL (SQLite: CTEs, window functions, a recursive calendar) to rebuild every result a second way. Tableau Desktop for two dashboards (calculated fields, a FIXED level-of-detail expression).

## The finding

| | |
|---|---|
| ARR, Jan 1, 2022 to Jan 1, 2024 | **$11.4M to $2.1M, down 82%** (the monthly peak was $12.6M on Nov 1, 2021) |
| New-customer ARR, 2021 to 2022 | **$2.13M to $12K** |
| First-time customers, 2020 / 2021 / 2022 / 2023 | **657 / 419 / 1 / 0** |
| ARR lost to churn in 2022 | **$6.46M of an $11.44M starting base** (57%) |
| Net retention, 2020 / 2021 / 2022 | **106.0% / 111.5% / 37.0%** |

The decline started as an acquisition collapse: contracts started fell 86% in one year and first-time customers stopped. While new customers were arriving, upgrades from existing customers more than covered churn (net retention above 100%). Once they stopped, churn had nothing to offset it. Every product family and region fell by 79% to 90%, which points to something company-wide rather than one product or market.

## Project status

| Phase | What it covers | Where | Status |
|---|---|---|---|
| 1. Project setup | Question, audience, scope, definitions | `docs/01_project_brief.md` | Done |
| 2. Data setup | Source, fingerprints, limits | `docs/02_data_sources.md`, `data/raw/README.md` | Done |
| 3. Data profiling | Measure the raw file before changing anything | `scripts/01_profile_raw_data.py`, `reports/raw_data_profile.txt` | Done |
| 4. Data cleaning | Ten numbered decisions, each with a reason | `docs/04_data_cleaning_log.md`, `scripts/02_prep_arr_data.py` | Done |
| 5. Data validation | SQL answer key; Python against SQL against the course's published table | `scripts/03_build_answer_key.py`, `scripts/04_validate_results.py`, `reports/validation_report.txt` | Done, 74 of 74 checks pass |
| 6. Dashboard | Two Tableau dashboards, every number checked against the answer key | `scripts/05_build_tableau_workbook.py`, `workbook/saas_arr_retention.twbx`, `reports/screenshots/` | Done |
| 7. Presentation | 13 slides with speaker notes | `scripts/06_build_slides.py`, `slides/`, `index.html` | Done |

## Dashboards

![ARR Overview dashboard](reports/screenshots/arr_overview.png)

![Why ARR Fell dashboard](reports/screenshots/why_arr_fell.png)

The workbook can't run on GitHub. Download `workbook/saas_arr_retention.twbx` and open it in Tableau Desktop or the free Tableau Public app; the data is packed inside.

## Folder layout

```
README.md, requirements.txt
docs/              brief, data sources, data dictionary, cleaning log, dashboard build guide
scripts/           01 profile, 02 clean and rebuild ARR (Python), 03 SQL answer key, 04 validate,
                   05 build the Tableau workbook, 06 build the slides; config.py holds paths and fingerprints
data/raw/          the two course files (not in Git; see the README there)
data/processed/    clean contracts, customer ARR by year, the ARR bridge, monthly ARR by segment
data/answer_key/   the same results rebuilt in SQL, plus the course's published numbers
reports/           profile, answer key, validation report, dashboard screenshots
workbook/          the packaged Tableau workbook (.twbx)
slides/, index.html  the presentation
```

## How to reproduce

1. Put the two course files in `data/raw/` (see `docs/02_data_sources.md`).
2. `pip install -r requirements.txt`
3. Run in order:

```
python scripts/01_profile_raw_data.py
python scripts/02_prep_arr_data.py
python scripts/03_build_answer_key.py
python scripts/04_validate_results.py
python scripts/04_validate_results.py --self-test
python scripts/05_build_tableau_workbook.py
python scripts/06_build_slides.py
```

The self-test changes one number by two cents and confirms the checks catch it.

## Definitions

- **ARR**: contract bookings x 365 / contract length in days. A same-day contract carries no ARR.
- **Snapshot**: a customer's ARR on a date is the sum over their contracts active that day.
- **ARR bridge**: each customer's ARR on one January 1 against the next, split into new, expansion, contraction and churn.
- **Gross retention**: (start + contraction + churn) / start. Cannot pass 100%.
- **Net retention**: (start + expansion + contraction + churn) / start. Above 100% means existing customers grew.

This extract covers two of five product families, so its retention runs lower than the company-wide figures in the capstone team deck. The churn prediction model from the same capstone is at [github.com/mmueller03/model_deploy_test](https://github.com/mmueller03/model_deploy_test).
