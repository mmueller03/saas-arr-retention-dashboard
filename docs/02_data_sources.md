# Data sources

| | |
|---|---|
| File | `subscription data with customer ARR.xlsx` (sheet `data`, 8,259 rows; sheet `customer_arr`, quarterly ARR) |
| Check file | `customer ARR trend - Summary table with retention rates - completed.xlsx` (the course's finished ARR summary table) |
| Source | GB895 capstone course files, M.S. Business Analytics, University of Wisconsin-Madison |
| Licence | Course material. It is not redistributed here, so `data/raw/` is not in Git. The cleaned CSVs in `data/processed/` hold every row needed to rebuild the dashboard. |
| Nature | Synthetic. The company (Optima Life) and all customer and account owner names are generated. |
| SHA-256, contract file | `236c9c9e22b235120249d57b137b5dcdbf55c465286596e1da6784346a229062` |
| SHA-256, summary file | `2e24c9a2cc3e36a2e11872f5a330c4f04838a8ed158f26020b2d61901512133a` |

The scripts check both fingerprints (`scripts/config.py`) and stop if either file differs, so every number in this project traces back to these exact files.

## Columns in the contract file

| Column | Meaning |
|---|---|
| Transaction ID | One per contract |
| Customer Name | The business that bought (generated name) |
| Start Date, End Date | When the contract runs |
| Product Family | Elite Plus or Classic |
| Location | Region: North America, Europe, Latin America, Asia |
| Bookings | Total contract value |
| Account Owner | Salesperson (25 generated names) |
| # of days | End Date minus Start Date |
| Row ARR | The course's own ARR for the row (bookings x 365 / days) |

## What the data cannot do

- No prices, seat counts or discounts, so ARR changes cannot be split into price and volume.
- No reason for cancelling.
- No sales pipeline or marketing data, so it can show that new contracts stopped but not why.
- Contracts start up to August 2024, so 2024 is a part year. The last full January snapshot is January 1, 2024.
