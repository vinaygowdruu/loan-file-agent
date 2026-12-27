# Locked results

Made by `python -m evals.locked.run`. The rules were frozen before these documents were written.

**384 values: 221 accepted and right, 0 accepted and wrong, 163 sent to a person (42%).**

## Every field

| Field | Values | Accepted, right | Accepted, wrong | To a person |
|---|---|---|---|---|
| credit report: overdue | 8 | 0 | 0 | 8 (100%) |
| credit report: score | 8 | 0 | 0 | 8 (100%) |
| financials: depreciation | 8 | 0 | 0 | 8 (100%) |
| financials: interest | 8 | 0 | 0 | 8 (100%) |
| financials: net profit | 8 | 0 | 0 | 8 (100%) |
| financials: sales | 8 | 0 | 0 | 8 (100%) |
| application: tenure months | 8 | 2 | 0 | 6 (75%) |
| gst summary: turnover | 8 | 2 | 0 | 6 (75%) |
| application: years in business | 8 | 3 | 0 | 5 (62%) |
| credit report: active emi | 8 | 3 | 0 | 5 (62%) |
| bank statement: business name | 8 | 4 | 0 | 4 (50%) |
| bank statement: period from | 8 | 4 | 0 | 4 (50%) |
| invoice: subtotal | 20 | 12 | 0 | 8 (40%) |
| invoice: tax | 20 | 12 | 0 | 8 (40%) |
| invoice: total | 20 | 12 | 0 | 8 (40%) |
| bank statement: period to | 8 | 5 | 0 | 3 (38%) |
| gst summary: business name | 8 | 5 | 0 | 3 (38%) |
| invoice: buyer | 20 | 13 | 0 | 7 (35%) |
| invoice: invoice date | 20 | 13 | 0 | 7 (35%) |
| invoice: invoice number | 20 | 13 | 0 | 7 (35%) |
| invoice: seller | 20 | 13 | 0 | 7 (35%) |
| application: application date | 8 | 6 | 0 | 2 (25%) |
| application: business name | 8 | 6 | 0 | 2 (25%) |
| application: declared emi | 8 | 6 | 0 | 2 (25%) |
| application: gstin | 8 | 6 | 0 | 2 (25%) |
| application: loan amount | 8 | 6 | 0 | 2 (25%) |
| application: pan | 8 | 6 | 0 | 2 (25%) |
| credit report: business name | 8 | 6 | 0 | 2 (25%) |
| financials: business name | 8 | 6 | 0 | 2 (25%) |
| invoice: buyer gstin | 20 | 15 | 0 | 5 (25%) |
| invoice: seller gstin | 20 | 16 | 0 | 4 (20%) |
| gst summary: gstin | 8 | 7 | 0 | 1 (12%) |
| invoice: currency | 20 | 19 | 0 | 1 (5%) |

## Time

Model time on: 2-core CPU, no graphics card. OCR and checks are not included.

| Document | Layout | Documents | Typical seconds | Slowest |
|---|---|---|---|---|
| application | new | 8 | 70.1 | 97.4 |
| bank statement | new | 8 | 36.5 | 46.7 |
| credit report | new | 8 | 30.5 | 44.3 |
| financials | new | 8 | 38.7 | 67.7 |
| gst summary | new | 8 | 34.0 | 49.0 |
| invoice | new | 20 | 72.7 | 90.0 |

No cost is shown: the power use of this machine is not known.
