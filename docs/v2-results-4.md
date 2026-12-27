# Version 2: fourth and last locked and real test

27 December 2026. Rules and models were frozen at the Git tag `v2-frozen-4`. The new documents and true answers were committed after it and before the only run, on the PC with the RTX 4070 Ti Super. **Nothing was changed after seeing these results, and version 2.0.0 is exactly the code that was tested.** It was agreed before the run that this is the last round and that version 2 is released with these numbers. Models: Qwen3 14B and Granite 4 Micro.

The ten real pages are the first ten usable filings on the National Stock Exchange's list, newest first. One very large file and one without a profit and loss page were skipped.

**Result: no wrong value was accepted. The target for a person's work was missed by a little.**

| Target | First | Second | Third | Fourth | |
|---|---|---|---|---|---|
| Wrong values accepted, made-up documents: 0 | 1 of 193 | 0 of 271 | 2 of 177 | **0 of 184** | Met |
| Wrong values accepted, real pages: 0 | 0 of 8 | 1 of 6 | 1 of 7 | **0 of 6** | Met |
| Bad files that look fine: 0 | 0 | 0 | 0 | **0**, all 6 problems found | Met |
| Values for a person per loan file: 8 or fewer | 14.6 | 9.8 | 10.8 | **9.0** (most: 12) | Missed |
| Values for a person per invoice of 10 | 1.6 on three layouts | 1.8 | 6.0 | **6.4** | |
| Right overall suggestion | 3 of 8 | 3 of 8 | 5 of 8 | 5 of 8 | |
| Real figures suggested and right | 0 of 37 | 22 of 34 | 30 of 40 | **21 of 40** | Worse |
| Real figures suggested wrongly | 5 | 4 | 0 | **10** | Worse |

Each test had different documents, so the rows show a direction and not an exact change. 184 and 6 accepted values are a small sample: zero errors here does not prove zero errors in use.

## Known faults in version 2.0.0

1. **"In lakhs" was missed on three real pages.** "All figures are in ₹ Lakhs" on a scan that lost its spaces and sign, "In ` Lakhs except earning per share", and "Amount in Lakhs" on a scan without spaces. The digits of all 10 wrong suggestions are right, but the amounts are 100,000 times too small. None was accepted, because these figures always go to a person.
2. **11 of 20 invoices were set aside.** Eight of them were printed text, and both models named the type correctly on all eight. The word list in code that must confirm it was too strict: it did not know "seller_gstin" or "Please pay". The other three were scans.
3. **A two-page spread** was read by the models but not by the column reader, so one real page gave no figure.
4. **A bank's name at the side of the title** was taken as the customer's name by one model. The other disagreed, so it went to a person.

## By layout

| Layout | Per loan file | Per invoice of 10 |
|---|---|---|
| Q, landscape form | **7.5** | 0.8 |
| R, official form with letter boxes | 9.0 | 4.8 |
| S, e-mail style | 9.5 | 10.0 |
| T, coloured bands | 10.0 | 10.0 |

## What this means

Over the four tests, 5 of 852 values that were accepted without a person were wrong: three names and two GST numbers. **None was an amount of money.** The rules that send unproven amounts to a person did their job every time.

The reading is less steady. On real pages it went from 0 to 22, to 30, and back to 21 right figures, because each group of companies prints in its own way. A lender would need to measure this on its own documents before using it.

The four known faults are small and can be fixed. They are left in on purpose, because a fix after the last test would mean releasing something that was never measured.
