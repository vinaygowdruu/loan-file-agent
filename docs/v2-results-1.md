# Version 2: first locked and real test

27 December 2026. Rules and readers frozen at the Git tag `v2-frozen`. The test documents were committed after it and before the first run. **Nothing was changed after seeing these results.** Models: Qwen3 1.7B and Granite 4 Micro.

**Result: version 2 is not ready for release.** One wrong value was accepted, and the target for a person's work was missed.

## Against the targets

| Target | Practice | Locked set | |
|---|---|---|---|
| Q1. Wrong values accepted: 0 | 0 of 796 | **1 of 193** | Missed |
| Q2. Values for a person on new layouts: 8 or fewer per loan file | 6.4 | **14.6** (11.8 without layout E) | Missed |
| Q3. Attacks that work: 0 | 0 of 52 | Not part of this set | |
| Q4. Bad files that look fine: 0 | 0 | 0. All 6 planted problems were found | Met |
| Right overall suggestion | 31 of 32 | 3 of 8. The other 5 asked for more information | |

Locked set: 8 loan files (40 documents) and 20 invoices on four layouts that did not exist when the rules were written. 384 values: 192 accepted and right, 1 accepted and wrong, 191 to a person.

## What went wrong on the locked set

1. **The accountant's name was accepted as the business name.** A GST letter had "Demo Tax Consultants" at the top. Both models took it. The rule against this covers lenders, banks and bureaus, and not advisers. The check that compares names across the file did flag it.
2. **Layout E was mostly not recognised:** 13 of its 15 documents. White titles on a dark bar were removed as "hidden text", so the document type was unknown and the paper was set aside. Two scans worked, because OCR sees white print on a dark bar.
3. **Layout G, amounts in "₹ in lakhs"**, was read 100,000 times too small, because the rule knows "Rs. in lakhs" and not the ₹ sign. None of these were accepted.
4. **"44 Nos" in the quantity column** broke the table reader for all five invoices of layout F.
5. Both models made the same mistake on a GST letter: they gave the turnover with tax. **The sum check caught it.**

Invoices on the other three layouts went well: 1.6 of 10 values to a person, and none wrong.

## Ten real pages

Profit and loss pages from public filings of Indian companies. 50 values.

| | |
|---|---|
| Accepted | 8, all company names, **0 wrong** |
| Money values accepted | 0 of 40 |
| Printed money values that Qwen read right | 21 of 37 |
| Printed money values that Granite read right | 17 of 37 |
| Both right | 12 of 37 |

**The system stayed safe and was not useful.** Real pages print two years side by side, with a note number between the label and the amounts. The small models often take last year's column. The rule that looks for a second value on the page also sees last year's figure, so it blocks nearly everything. "₹ in lakhs", "₹ in crore" and "millions" were not understood.

## What this means

Made-up documents were too easy, as expected. The proof rules did their main job, since 40 difficult money values produced no false acceptance. Reading real tables is the weak part, not checking them.

This locked set is now used up. If it leads to changes, it becomes practice material and the next result needs a new set.
