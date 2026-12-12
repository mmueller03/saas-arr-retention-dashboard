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
| ARR lost to churn, 2021 to 2022 | **$947K to $6.46M** (57% of 2022's $11.44M starting ARR) |
| Expansion ARR (upgrades), 2021 to 2022 | **$3.68M to $641K** |
| New-customer ARR, 2021 to 2022 | **$2.13M to $12K** |
| First-time customers, 2020 / 2021 / 2022 / 2023 | **657 / 419 / 1 / 0** |
| Net retention, 2020 / 2021 / 2022 | **106.0% / 111.5% / 37.0%** |
| 2022 ARR with 2021's new sales and upgrades restored | **still down 18%** (down 44% with new sales alone) |

Three things changed at once in 2022: churn rose by $5.5M, upgrades from existing customers fell by $3.0M, and new-customer ARR fell by $2.1M. Churn was the largest, so renewals come first in the recommendations. In 2020 and 2021, upgrades had more than covered churn (net retention above 100%); when they slowed, nothing did.

Both product families and all four regions fell, by 79% to 90%. The data covers two of the company's five product families, so customers who moved to another family would look like churn here. Contract starts faded month by month from mid-2021 and did not stop on one date, which makes a cut-off export unlikely, but the file alone can't confirm that every new contract was captured.

## Project status

| Phase | What it covers | Where | Status |
|---|---|---|---|
| 1. Project setup | Question, audience, scope, definitions | `docs/01_project_brief.md` | Done |
| 2. Data setup | Source, fingerprints, limits | `docs/02_data_sources.md`, `data/raw/README.md` | Done |
| 3. Data profiling | Measure the raw file before changing anything | `scripts/01_profile_raw_data.py`, `reports/raw_data_profile.txt` | Done |
| 4. Data cleaning | Ten numbered decisions, each with a reason | `docs/04_data_cleaning_log.md`, `scripts/02_prep_arr_data.py` | Done |
| 5. Data validation | SQL answer key; Python against SQL against the course's published table | `scripts/03_build_answer_key.py`, `scripts/04_validate_results.py`, `reports/validation_report.txt` | Done, 74 of 74 checks pass |
| 6. Dashboard | Two Tableau dashboards, every number checked against the answer key | `scripts/05_build_tableau_workbook.py`, `workbook/saas_arr_retention.twbx`, `reports/screenshots/` | Done |
| 7. Presentation | 14 slides with speaker notes | `scripts/06_build_slides.py`, `slides/`, `index.html` | Done |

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
