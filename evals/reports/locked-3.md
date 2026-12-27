# Third locked results

Made by `python -m evals.locked3.run`. The rules and models were frozen before these documents were written.

**384 values: 175 accepted and right, 2 accepted and wrong, 207 sent to a person (54%).**

## Every field

| Field | Values | Accepted, right | Accepted, wrong | To a person |
|---|---|---|---|---|
| invoice: seller gstin | 20 | 4 | 2 | 14 (70%) |
| credit report: overdue | 8 | 0 | 0 | 8 (100%) |
| credit report: score | 8 | 0 | 0 | 8 (100%) |
| financials: depreciation | 8 | 0 | 0 | 8 (100%) |
| financials: interest | 8 | 0 | 0 | 8 (100%) |
| financials: net profit | 8 | 0 | 0 | 8 (100%) |
| financials: sales | 8 | 0 | 0 | 8 (100%) |
| credit report: active emi | 8 | 2 | 0 | 6 (75%) |
| invoice: buyer gstin | 20 | 6 | 0 | 14 (70%) |
| invoice: subtotal | 20 | 7 | 0 | 13 (65%) |
| invoice: tax | 20 | 7 | 0 | 13 (65%) |
| invoice: total | 20 | 7 | 0 | 13 (65%) |
| application: tenure months | 8 | 3 | 0 | 5 (62%) |
| bank statement: business name | 8 | 3 | 0 | 5 (62%) |
| invoice: invoice date | 20 | 8 | 0 | 12 (60%) |
| invoice: currency | 20 | 9 | 0 | 11 (55%) |
| invoice: invoice number | 20 | 9 | 0 | 11 (55%) |
| application: years in business | 8 | 4 | 0 | 4 (50%) |
| bank statement: period from | 8 | 4 | 0 | 4 (50%) |
| bank statement: period to | 8 | 4 | 0 | 4 (50%) |
| invoice: buyer | 20 | 10 | 0 | 10 (50%) |
| invoice: seller | 20 | 10 | 0 | 10 (50%) |
| application: business name | 8 | 6 | 0 | 2 (25%) |
| application: declared emi | 8 | 6 | 0 | 2 (25%) |
| gst summary: turnover | 8 | 6 | 0 | 2 (25%) |
| application: application date | 8 | 7 | 0 | 1 (12%) |
| application: gstin | 8 | 7 | 0 | 1 (12%) |
| application: loan amount | 8 | 7 | 0 | 1 (12%) |
| credit report: business name | 8 | 7 | 0 | 1 (12%) |
| application: pan | 8 | 8 | 0 | 0 (0%) |
| financials: business name | 8 | 8 | 0 | 0 (0%) |
| gst summary: business name | 8 | 8 | 0 | 0 (0%) |
| gst summary: gstin | 8 | 8 | 0 | 0 (0%) |

## Time

Model time on: RTX 4070 Ti Super, 16 GB. OCR and checks are not included.

| Document | Layout | Documents | Typical seconds | Slowest |
|---|---|---|---|---|
| application | new | 8 | 2.6 | 9.2 |
| bank statement | new | 4 | 1.2 | 1.3 |
| credit report | new | 8 | 1.2 | 1.2 |
| financials | new | 8 | 1.7 | 1.9 |
| gst summary | new | 8 | 1.2 | 1.3 |
| invoice | new | 20 | 1.5 | 3.4 |

No cost is shown: the power use of this machine is not known.
