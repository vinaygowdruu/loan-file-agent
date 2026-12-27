# Version 2: third locked and real test

27 December 2026. Rules and models were frozen at the Git tag `v2-frozen-3`. The new documents and true answers were committed after it and before the only run, which was made on the PC with the RTX 4070 Ti Super. **Nothing was changed after seeing these results.** Models: Qwen3 14B and Granite 4 Micro.

**Result: failed. Not ready for release.** Three wrong values were accepted, and the target for a person's work was missed.

| Target | First test | Second test | Third test | |
|---|---|---|---|---|
| Wrong values accepted, made-up documents: 0 | 1 of 193 | 0 of 271 | **2 of 177** | Missed |
| Wrong values accepted, real pages: 0 | 0 of 8 | 1 of 6 | **1 of 7** | Missed |
| Values for a person per loan file: 8 or fewer | 14.6 | 9.8 | **10.8** (most: 17) | Missed |
| Values for a person per invoice of 10 | 1.6 on three layouts | 1.8 | **6.0** | |
| Bad files that look fine: 0 | 0 | 0 | 0, all 6 problems found | Met |
| Right overall suggestion | 3 of 8 | 3 of 8 | 5 of 8 | |
| Real figures suggested and right | 0 of 37 | 22 of 34 | **30 of 40**, none suggested wrongly | |

Each test had different documents, so the rows show a direction and not an exact change. The second test used the smaller first model.

## The three wrong values

1. **Twice, a seller's GSTIN was accepted with the name stuck to it:** "Kaveri Traders Pvt Ltd 29ABCDE1234F1Z5". A GSTIN always has 15 characters in a fixed pattern, and the rules never checked that.
2. **"Supply Chain Limited" was accepted for Bombay Metrics Supply Chain Limited.** The name is printed on two lines, and both models took only the second. The page test reads one page alone. In a full loan file the name must also appear in a second document.

No wrong money value was accepted in any of the three tests.

## Why a person got so much work

| Layout | Per loan file | Per invoice of 10 |
|---|---|---|
| M, cards | 8.0 | 1.2 |
| N, letters | 13.5 | 10.0 |
| O, numbered form | **6.0** | 10.0 |
| P, dashboard | 15.5 | 3.0 |

- **Titles are matched word by word.** "Tax invoice for goods supplied", "*** TAX INVOICE ***", "Bank Statement" and "Statement of your current account" were not known, so 10 of 20 invoices and 4 of 8 bank statements were set aside.
- **Cards and dashboards are read straight across the page.** The label stands above or below its value, but the text joins neighbouring cards on one line. Both models then took a neighbour's figure. Three such figures were suggested wrongly by both models at once. The rule that sends these values to a person stopped them.
- **Some names and values inside sentences** could not be matched to the page, so they were refused.
- **One real page gave nothing at all.** Its letters are drawn as shapes, so the file holds neither text nor a picture. The system took it for an empty printed page and never tried OCR.

## What this means

The system is only good on layouts that resemble the ones it has met. Fixing each new layout one by one does not end. The better fixes are general: check the pattern of every GSTIN and PAN, use OCR when a page gives no text, let a model decide the document type when the title is unknown, and read cards block by block.

This set is now used up and becomes practice.
