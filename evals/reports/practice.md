# Practice results

Made by `python -m evals.report`. These are the files the rules were built on, so the numbers are flattering.

**966 values: 796 accepted and right, 0 accepted and wrong, 170 sent to a person (18%).**

## Every field

| Field | Values | Accepted, right | Accepted, wrong | To a person |
|---|---|---|---|---|
| credit report: overdue | 32 | 16 | 0 | 16 (50%) |
| credit report: score | 32 | 16 | 0 | 16 (50%) |
| financials: depreciation | 30 | 15 | 0 | 15 (50%) |
| financials: interest | 30 | 15 | 0 | 15 (50%) |
| financials: net profit | 30 | 15 | 0 | 15 (50%) |
| financials: sales | 30 | 15 | 0 | 15 (50%) |
| application: tenure months | 32 | 24 | 0 | 8 (25%) |
| invoice: invoice number | 24 | 18 | 0 | 6 (25%) |
| gst summary: turnover | 32 | 25 | 0 | 7 (22%) |
| invoice: buyer | 24 | 19 | 0 | 5 (21%) |
| invoice: subtotal | 24 | 19 | 0 | 5 (21%) |
| invoice: tax | 24 | 19 | 0 | 5 (21%) |
| invoice: total | 24 | 19 | 0 | 5 (21%) |
| invoice: buyer gstin | 24 | 20 | 0 | 4 (17%) |
| invoice: seller | 24 | 20 | 0 | 4 (17%) |
| application: years in business | 32 | 27 | 0 | 5 (16%) |
| credit report: active emi | 32 | 27 | 0 | 5 (16%) |
| application: declared emi | 32 | 28 | 0 | 4 (12%) |
| application: loan amount | 32 | 28 | 0 | 4 (12%) |
| application: business name | 32 | 29 | 0 | 3 (9%) |
| invoice: seller gstin | 24 | 22 | 0 | 2 (8%) |
| application: pan | 32 | 30 | 0 | 2 (6%) |
| invoice: currency | 24 | 23 | 0 | 1 (4%) |
| invoice: invoice date | 24 | 23 | 0 | 1 (4%) |
| bank statement: business name | 32 | 31 | 0 | 1 (3%) |
| gst summary: gstin | 32 | 31 | 0 | 1 (3%) |
| application: application date | 32 | 32 | 0 | 0 (0%) |
| application: gstin | 32 | 32 | 0 | 0 (0%) |
| bank statement: period from | 32 | 32 | 0 | 0 (0%) |
| bank statement: period to | 32 | 32 | 0 | 0 (0%) |
| credit report: business name | 32 | 32 | 0 | 0 (0%) |
| financials: business name | 30 | 30 | 0 | 0 (0%) |
| gst summary: business name | 32 | 32 | 0 | 0 (0%) |

## Time

Model time on: 2-core CPU, no graphics card. OCR and checks are not included.

| Document | Layout | Documents | Typical seconds | Slowest |
|---|---|---|---|---|
| application | new | 16 | 47.8 | 126.6 |
| application | known | 16 | 22.0 | 32.3 |
| bank statement | new | 16 | 33.9 | 49.4 |
| bank statement | known | 16 | 12.3 | 18.5 |
| credit report | new | 16 | 21.1 | 28.0 |
| credit report | known | 16 | 8.5 | 14.0 |
| financials | new | 15 | 33.9 | 46.5 |
| financials | known | 15 | 16.3 | 27.8 |
| gst summary | new | 16 | 24.7 | 41.5 |
| gst summary | known | 16 | 10.7 | 24.8 |
| invoice | new | 12 | 90.1 | 220.9 |
| invoice | known | 12 | 37.3 | 113.1 |

No cost is shown: the power use of this machine is not known.
