# Project brief

## Background

Optima Life is a health and wellness company that sells software subscriptions to businesses. It is a course case company from the GB895 capstone (M.S. Business Analytics, University of Wisconsin-Madison); the company and every customer name are made up. Leadership sees that recurring revenue has fallen hard and wants to know why: did existing customers leave, or did new customers stop signing?

This extract holds the subscription contracts for two of the company's five product families (Elite Plus and Classic).

## Audience

A finance or revenue operations lead and the sales leadership team. They know what a subscription is. They do not know this data, and they need a few clear numbers they can repeat in a meeting, plus honest notes on anything that could mislead them.

## Questions the dashboard must answer

1. How large was annual recurring revenue (ARR) each year, and when did it peak?
2. Each year, how much ARR came from new customers, from existing customers buying more, and how much was lost to customers buying less or leaving?
3. How much of their starting ARR did existing customers keep each year (gross and net retention)?
4. Did the number of contracts, and of first-time customers, change?
5. Does the pattern differ by product family or region?

## Scope

| In scope | Out of scope |
|---|---|
| All 8,259 contracts, starting December 2017 to August 2024 | The other three product families (not in this extract) |
| ARR, the ARR bridge, gross and net retention, contract starts | Profit, costs, sales pipeline, marketing spend (not in the data) |
| Product family and region views | A churn prediction model (done separately in the capstone) |

## Definitions agreed before building

| Term | Plain meaning | Exact rule |
|---|---|---|
| ARR (annual recurring revenue) | How much a customer pays per year on their active contracts | Contract bookings x 365 / contract length in days |
| Snapshot | ARR on one date | Sum of ARR over contracts active on that date (start <= date <= end) |
| ARR bridge (waterfall) | How ARR moved from one January 1 to the next | Each customer's total ARR on Jan 1 compared with the next Jan 1 |
| New ARR | ARR from customers who had none a year earlier | Customer had $0 before, more than $0 after |
| Expansion | Existing customers paying more | ARR went up |
| Contraction | Existing customers paying less | ARR went down but stayed above $0 |
| Churn | Customers who left | ARR went from above $0 to $0 |
| Gross retention | Share of starting ARR kept, counting only losses | (start + contraction + churn) / start. Cannot pass 100%. |
| Net retention | Share of starting ARR kept, counting upgrades too | (start + expansion + contraction + churn) / start. Above 100% means existing customers grew. |
| First-time customer contract | A contract signed on a customer's very first start date | Start date = that customer's earliest start date |

## Success criteria

- The rebuilt ARR matches the course's own published summary table.
- Every result matches a second calculation done a separate way (SQL), in `reports/validation_report.txt`.
- Every number on the dashboard matches `reports/answer_key.txt`.
- Every problem found in the data is written down with the decision taken.

## Deliverables

Python and SQL scripts, clean CSV files, a packaged Tableau workbook with two dashboards, a slide presentation with speaker notes, and this folder with reproducible steps.

## Risks and assumptions

- Synthetic course data. It shows the method, not a real company's results.
- Two of five product families, so retention here runs lower than the company-wide numbers in the capstone deck.
- "Bookings" is taken as the full value of a contract over its whole length.
