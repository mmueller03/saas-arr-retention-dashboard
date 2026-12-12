# Data cleaning log

Every decision between the raw course file and the clean files is listed here, with what the profile showed, what was done and why. The raw file is never edited. The evidence is in `reports/raw_data_profile.txt`, and each rule in `scripts/02_prep_arr_data.py` carries its decision number in a comment.

## What the profile found

| Check | Result |
|---|---|
| Rows and columns | 8,259 rows, 10 columns, as expected |
| Missing values | None in any column |
| Dates | Every date is a real date. Starts 2017-12-27 to 2024-08-24, ends 2018-04-22 to 2026-10-07. |
| Repeated Transaction IDs | None |
| Rows identical except for the ID | 2 pairs (Volkman-Sipes 2018, Shields-Keebler 2019) |
| Contract length | Matches the `# of days` column on every row. 1 same-day contract, 866 monthly contracts (under 32 days), 890 multi-year contracts. |
| Bookings | 10 contracts with $0 bookings; none negative |
| Course's Row ARR | Equal to bookings x 365 / days on every row |
| Names | 1,704 customers; no stray spaces or case differences. 108 customers bought both product families, 65 appear in more than one region, each has exactly one account owner. |

## Decisions

| # | Issue | Decision | Rows | Why |
|---|---|---|---|---|
| C1 | One contract starts and ends on the same day | ARR = $0; it never counts as active | 1 | A same-day contract is a cancellation. Dividing by 0 days is impossible anyway. |
| C2 | 10 contracts have $0 bookings | Keep them with ARR $0. A customer whose only active contract is $0 is not counted as a paying customer. | 10 | They are real records but carry no revenue. The first validation run caught this: Python counted 240 customers on Jan 1, 2019 and SQL 239. |
| C3 | Contracts run from 29 days to 5 years | Spread each contract's bookings evenly and scale to a year: bookings x 365 / days | All | The standard ARR rule, and the one the course uses, so results compare directly. |
| C4 | 2 pairs of contracts identical except for the ID | Keep both | 4 | They have different IDs, so they may be two real purchases. The course's published totals include them. The effect is at most $695 on any January 1. |
| C5 | Does a contract count on its last day? | Yes: active if start <= date <= end | All | Matches the course's published totals to the cent. |
| C6 | Customers with several contracts or products | Add up all of a customer's active contracts before sorting them into new, expansion, contraction or churn | All | Retention is about customers. A customer who swaps one product for another with no change in total is not churn. |
| C7 | Is a contract from a new or an existing customer? | First-time if it starts on the customer's first start date, otherwise existing | All | No "new customer" flag exists. The rule is simple to check; SQL and Tableau (a FIXED level-of-detail calculation) both rebuild it. |
| C8 | Customers in two product families or regions | Product and region views split ARR at the contract level | 108 and 65 customers | A customer's ARR in each family or region is exactly the contracts they hold there. The bridge stays at customer level (C6). |
| C9 | 2024 is a part year (starts up to Aug 24) | Bridge stops at Jan 1, 2024; monthly trend stops at Aug 1, 2024; 2024 contract starts marked "to August" | - | A part year would look like a collapse that is only the end of the file. |
| C10 | 2017 has 2 contracts (Dec 27) | Left out of the contract-starts chart; kept everywhere else | 2 | Two contracts in the last days of a year are not a year of sales. |

## Considered and left alone

- **Was the data cut off?** A fall this steep can be a sign of a truncated export. The evidence is against it: contract starts fade month by month from a peak of 400 in June 2021 to 20 in December 2022 and do not stop on one date, contracts still start up to August 2024, and 505 contracts end after January 1, 2024 (the latest in October 2026). The file alone can't confirm that every new contract was captured; sales records would be needed for that.
- **2018 and 2019 retention.** On January 1, 2018 there was one customer ($4,931), and on January 1, 2019 there were 239. Retention on bases that small swings wildly, so the dashboard leaves 2018 out and the notes say so.
- **Monthly contracts.** 866 contracts are 29 to 31 days long. Annualizing them multiplies their bookings by about 12. That is the correct ARR for a monthly subscriber, so it was kept.
- **The ARR peak.** The January snapshots peak at $11.4M (Jan 2022), but the monthly snapshots peak at $12.6M on Nov 1, 2021. The write-up uses January-to-January numbers for the bridge and names the true monthly peak.
