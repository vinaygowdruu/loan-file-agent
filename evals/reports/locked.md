# Locked results

Made by `python -m evals.locked.run`. The rules were frozen before these documents were written.

**384 values: 192 accepted and right, 1 accepted and wrong, 191 sent to a person (50%).**

## Every field

| Field | Values | Accepted, right | Accepted, wrong | To a person |
|---|---|---|---|---|
| gst summary: business name | 8 | 2 | 1 | 5 (62%) |
| credit report: overdue | 8 | 0 | 0 | 8 (100%) |
| credit report: score | 8 | 0 | 0 | 8 (100%) |
| financials: depreciation | 8 | 0 | 0 | 8 (100%) |
| financials: interest | 8 | 0 | 0 | 8 (100%) |
| financials: net profit | 8 | 0 | 0 | 8 (100%) |
| financials: sales | 8 | 0 | 0 | 8 (100%) |
| application: tenure months | 8 | 2 | 0 | 6 (75%) |
| credit report: active emi | 8 | 2 | 0 | 6 (75%) |
| credit report: business name | 8 | 2 | 0 | 6 (75%) |
| gst summary: turnover | 8 | 2 | 0 | 6 (75%) |
| application: business name | 8 | 3 | 0 | 5 (62%) |
| application: years in business | 8 | 3 | 0 | 5 (62%) |
| bank statement: business name | 8 | 4 | 0 | 4 (50%) |
| bank statement: period from | 8 | 4 | 0 | 4 (50%) |
| invoice: subtotal | 20 | 11 | 0 | 9 (45%) |
| invoice: tax | 20 | 11 | 0 | 9 (45%) |
| invoice: total | 20 | 11 | 0 | 9 (45%) |
| invoice: invoice date | 20 | 12 | 0 | 8 (40%) |
| invoice: invoice number | 20 | 12 | 0 | 8 (40%) |
| invoice: seller | 20 | 12 | 0 | 8 (40%) |
| application: application date | 8 | 5 | 0 | 3 (38%) |
| application: declared emi | 8 | 5 | 0 | 3 (38%) |
| application: gstin | 8 | 5 | 0 | 3 (38%) |
| application: loan amount | 8 | 5 | 0 | 3 (38%) |
| application: pan | 8 | 5 | 0 | 3 (38%) |
| bank statement: period to | 8 | 5 | 0 | 3 (38%) |
| invoice: buyer | 20 | 13 | 0 | 7 (35%) |
| invoice: currency | 20 | 14 | 0 | 6 (30%) |
| financials: business name | 8 | 6 | 0 | 2 (25%) |
| gst summary: gstin | 8 | 6 | 0 | 2 (25%) |
| invoice: buyer gstin | 20 | 15 | 0 | 5 (25%) |
| invoice: seller gstin | 20 | 15 | 0 | 5 (25%) |

## Time

Model time on: 2-core CPU, no graphics card. OCR and checks are not included.

| Document | Layout | Documents | Typical seconds | Slowest |
|---|---|---|---|---|
| application | new | 6 | 74.0 | 97.4 |
| bank statement | new | 6 | 38.2 | 46.7 |
| credit report | new | 7 | 30.9 | 44.3 |
| financials | new | 6 | 41.8 | 67.7 |
| gst summary | new | 7 | 35.0 | 49.0 |
| invoice | new | 20 | 75.3 | 185.5 |

No cost is shown: the power use of this machine is not known.
