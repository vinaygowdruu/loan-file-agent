# Second locked results

Made by `python -m evals.locked2.run`. The rules were frozen before these documents were written.

**384 values: 271 accepted and right, 0 accepted and wrong, 113 sent to a person (29%).**

## Every field

| Field | Values | Accepted, right | Accepted, wrong | To a person |
|---|---|---|---|---|
| credit report: overdue | 8 | 0 | 0 | 8 (100%) |
| credit report: score | 8 | 0 | 0 | 8 (100%) |
| financials: depreciation | 8 | 0 | 0 | 8 (100%) |
| financials: interest | 8 | 0 | 0 | 8 (100%) |
| financials: net profit | 8 | 0 | 0 | 8 (100%) |
| financials: sales | 8 | 0 | 0 | 8 (100%) |
| application: tenure months | 8 | 1 | 0 | 7 (88%) |
| application: years in business | 8 | 2 | 0 | 6 (75%) |
| invoice: subtotal | 20 | 12 | 0 | 8 (40%) |
| invoice: tax | 20 | 12 | 0 | 8 (40%) |
| invoice: total | 20 | 12 | 0 | 8 (40%) |
| credit report: active emi | 8 | 5 | 0 | 3 (38%) |
| gst summary: turnover | 8 | 5 | 0 | 3 (38%) |
| invoice: invoice date | 20 | 14 | 0 | 6 (30%) |
| application: application date | 8 | 6 | 0 | 2 (25%) |
| application: business name | 8 | 6 | 0 | 2 (25%) |
| bank statement: business name | 8 | 6 | 0 | 2 (25%) |
| bank statement: period from | 8 | 6 | 0 | 2 (25%) |
| bank statement: period to | 8 | 6 | 0 | 2 (25%) |
| gst summary: business name | 8 | 7 | 0 | 1 (12%) |
| invoice: buyer | 20 | 19 | 0 | 1 (5%) |
| invoice: buyer gstin | 20 | 19 | 0 | 1 (5%) |
| invoice: currency | 20 | 19 | 0 | 1 (5%) |
| invoice: seller | 20 | 19 | 0 | 1 (5%) |
| invoice: seller gstin | 20 | 19 | 0 | 1 (5%) |
| application: declared emi | 8 | 8 | 0 | 0 (0%) |
| application: gstin | 8 | 8 | 0 | 0 (0%) |
| application: loan amount | 8 | 8 | 0 | 0 (0%) |
| application: pan | 8 | 8 | 0 | 0 (0%) |
| credit report: business name | 8 | 8 | 0 | 0 (0%) |
| financials: business name | 8 | 8 | 0 | 0 (0%) |
| gst summary: gstin | 8 | 8 | 0 | 0 (0%) |
| invoice: invoice number | 20 | 20 | 0 | 0 (0%) |

## Time

Model time on: 2-core CPU, no graphics card. OCR and checks are not included.

| Document | Layout | Documents | Typical seconds | Slowest |
|---|---|---|---|---|
| application | new | 8 | 60.4 | 65.9 |
| bank statement | new | 8 | 38.6 | 42.3 |
| credit report | new | 8 | 29.2 | 33.3 |
| financials | new | 8 | 44.8 | 48.6 |
| gst summary | new | 8 | 32.7 | 36.6 |
| invoice | new | 20 | 76.1 | 139.4 |

No cost is shown: the power use of this machine is not known.
