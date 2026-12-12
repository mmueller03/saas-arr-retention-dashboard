# Data dictionary (data/processed)

## subscription_transactions.csv (8,259 rows, one per contract)

| Column | Type | Meaning |
|---|---|---|
| transaction_id | integer | Contract ID from the source |
| customer_name | text | Customer (generated name) |
| start_date, end_date | date | Contract dates |
| start_year | integer | Year the contract started |
| product_family | text | Elite Plus or Classic |
| region | text | North America, Europe, Latin America, Asia |
| account_owner | text | Salesperson |
| bookings | integer | Contract value |
| term_days | integer | Contract length in days |
| arr | number | bookings x 365 / term_days; 0 for a same-day contract |
| customer_type | text | "First-time customer" if the contract starts on the customer's first start date, else "Existing customer" |

## customer_arr_by_year.csv (3,028 rows)

Each customer's ARR on January 1 of each year, 2018 to 2024 (`customer_name`, `year`, `asof_date`, `arr`).

## arr_waterfall_by_year.csv (6 rows)

One row per year, 2018 to 2023, covering January 1 of that year to January 1 of the next: `beginning_arr`, `new_arr`, `expansion_arr`, `contraction_arr` (negative), `churn_arr` (negative), `ending_arr`, `gross_retention_rate`, `net_retention_rate`, `customers_beginning`, `customers_ending` (customers with ARR above $0).

## arr_waterfall_long.csv (36 rows, used by Tableau)

The same bridge with one row per year and component: `year`, `component` (Beginning ARR, New, Expansion, Contraction, Churn, Ending ARR), `sort_order` (1 to 6), `direction` (base, increase, decrease), `amount`.

## arr_monthly_by_segment.csv (616 rows, used by Tableau)

ARR on the first of each month, January 2018 to August 2024, split by `product_family` and `region`: `month`, `year`, `month_num`, `product_family`, `region`, `arr`.

## Answer key (data/answer_key)

Built separately in SQL by `scripts/03_build_answer_key.py`: `waterfall.csv`, `customer_arr_by_year.csv`, `monthly_arr.csv`, `jan_arr_by_family.csv`, `jan_arr_by_region.csv`, `contract_starts.csv`, `data_checks.csv`, `findings.csv`, plus the course's own numbers copied out of its files: `published_summary.csv` and `published_quarterly.csv`.
