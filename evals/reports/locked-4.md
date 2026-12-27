# Fourth locked results

Made by `python -m evals.locked4.run`. The rules and models were frozen before these documents were written.

**384 values: 184 accepted and right, 0 accepted and wrong, 200 sent to a person (52%).**

## Every field

| Field | Values | Accepted, right | Accepted, wrong | To a person |
|---|---|---|---|---|
| credit report: overdue | 8 | 0 | 0 | 8 (100%) |
| credit report: score | 8 | 0 | 0 | 8 (100%) |
| financials: depreciation | 8 | 0 | 0 | 8 (100%) |
| financials: interest | 8 | 0 | 0 | 8 (100%) |
| financials: net profit | 8 | 0 | 0 | 8 (100%) |
| financials: sales | 8 | 0 | 0 | 8 (100%) |
| invoice: seller gstin | 20 | 4 | 0 | 16 (80%) |
| invoice: buyer gstin | 20 | 5 | 0 | 15 (75%) |
| invoice: subtotal | 20 | 6 | 0 | 14 (70%) |
| invoice: tax | 20 | 6 | 0 | 14 (70%) |
| invoice: total | 20 | 6 | 0 | 14 (70%) |
| credit report: active emi | 8 | 3 | 0 | 5 (62%) |
| invoice: buyer | 20 | 9 | 0 | 11 (55%) |
| invoice: currency | 20 | 9 | 0 | 11 (55%) |
| invoice: invoice date | 20 | 9 | 0 | 11 (55%) |
| invoice: invoice number | 20 | 9 | 0 | 11 (55%) |
| invoice: seller | 20 | 9 | 0 | 11 (55%) |
| application: gstin | 8 | 5 | 0 | 3 (38%) |
| bank statement: business name | 8 | 5 | 0 | 3 (38%) |
| gst summary: gstin | 8 | 5 | 0 | 3 (38%) |
| application: application date | 8 | 7 | 0 | 1 (12%) |
| application: business name | 8 | 7 | 0 | 1 (12%) |
| application: pan | 8 | 7 | 0 | 1 (12%) |
| application: tenure months | 8 | 7 | 0 | 1 (12%) |
| application: years in business | 8 | 7 | 0 | 1 (12%) |
| bank statement: period from | 8 | 7 | 0 | 1 (12%) |
| bank statement: period to | 8 | 7 | 0 | 1 (12%) |
| financials: business name | 8 | 7 | 0 | 1 (12%) |
| gst summary: business name | 8 | 7 | 0 | 1 (12%) |
| gst summary: turnover | 8 | 7 | 0 | 1 (12%) |
| application: declared emi | 8 | 8 | 0 | 0 (0%) |
| application: loan amount | 8 | 8 | 0 | 0 (0%) |
| credit report: business name | 8 | 8 | 0 | 0 (0%) |

## Time

Model time on: RTX 4070 Ti Super, 16 GB. OCR and checks are not included.

| Document | Layout | Documents | Typical seconds | Slowest |
|---|---|---|---|---|
| application | new | 8 | 2.5 | 2.8 |
| bank statement | new | 8 | 1.2 | 1.2 |
| credit report | new | 8 | 1.1 | 1.3 |
| financials | new | 7 | 1.9 | 2.1 |
| gst summary | new | 8 | 1.2 | 1.4 |
| invoice | new | 20 | 0.0 | 3.5 |

No cost is shown: the power use of this machine is not known.
