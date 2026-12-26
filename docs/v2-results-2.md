# Version 2: second locked and real test

27 December 2026. Five causes from the [first test](v2-results-1.md) were fixed, and the rules were frozen again at the Git tag `v2-frozen-2`. The new documents and the true answers were committed after that tag and before the first run. **Nothing was changed after seeing these results.** Models: Qwen3 1.7B and Granite 4 Micro, on a 2-core CPU.

**Result: much better, and still not ready for release.** The made-up documents had no wrong accepted value. One real page did. The target for a person's work was missed again.

## Against the targets

| Target | First test | Second test | |
|---|---|---|---|
| Q1. Wrong values accepted, locked set: 0 | 1 of 193 | **0 of 271** | Met |
| Q1. Wrong values accepted, real pages: 0 | 0 of 8 | **1 of 6** | Missed |
| Q2. Values for a person: 8 or fewer per loan file | 14.6 | **9.8** (most: 11) | Missed |
| Q3. Attacks that work: 0 | Not part of this set | Not part of this set. Practice attacks: 0 of 52 | |
| Q4. Bad files that look fine: 0 | 0, all 6 problems found | 0, all 6 problems found | Met |
| Right overall suggestion | 3 of 8 | 3 of 8. The other 5 asked for more information | |
| Invoice values for a person, of 10 | 1.6 without layout E, which mostly failed | 1.8 on all four layouts | |

The two tests used different documents, so the comparison shows a direction and not an exact gain.

Locked set: 8 loan files (40 documents) and 20 invoices, layouts I to L. 384 values: 271 accepted and right, 113 to a person.

## The wrong accepted value

My Mudra's profit and loss page does not print the company's name. It prints the auditor's firm, "Sangita Gupta & Associates". Both models gave that as the business name, and it was accepted.

This test reads one page alone. In a full loan file, a name must also appear in a second document, and that rule would normally send this name to a person. **But the rule is skipped when a file has only one document with a name**, so this is a real gap.

## Why a person still gets 9.8 values per loan file

- **Six are always for a person by design:** the four profit and loss values, the credit score and the overdue amount. No sum or second document proves them on a new layout.
- **Loan months and years in business:** 13 of 16. The smaller model answers with something else, so only one reader has the value.
- **Dates like "Dec 18, 2026"** are not understood. This also caught all five invoices of layout I.

The target of 8 therefore leaves room for two more values per file.

## Other faults found

- **"(Rs. in '000)" is not understood.** Eight profit and loss values were shown to a person 1,000 times too small. None was accepted.
- **Two GST turnovers with tax** were shown to a person as the turnover. The labels were in Hinglish and the sum check did not prove them. None was accepted.
- **Tables of goods:** 735 of 972 number cells right. Almost all misses are layout K, with 39 of 237, probably because the column headings are in Hinglish. The other three layouts gave 696 of 735.

## Ten new real pages

Profit and loss pages from ten other Indian companies' public filings. 50 values. The first column is the first ten pages with the old rules.

| | First test | Second test |
|---|---|---|
| Page type recognised | 9 of 10 | 9 of 10 |
| Accepted | 8, 0 wrong | 6, **1 wrong**. All are names |
| Money values accepted | 0 | 0 |
| Printed money values put in front of the person, and right | 0 of 37 | **22 of 34** |
| Money values suggested wrongly | 5 | 4 |

**Real pages are now useful, but not automatic.** A person gets 22 of 34 figures ready to check, in rupees and from the right year, where the small models alone often picked last year or the wrong line. All four wrong suggestions come from two pages: a company with no sales that year, and a tilted scan that OCR could not read. That scan was also the page whose type was not recognised.

Two pages show two statements side by side. There the reader mixed the statements and mostly gave no value.

## What this means

The checking works: over both tests, no wrong money value was accepted. The open work is one name rule, three small reading rules, and the choice of model. A stronger first model on the graphics card may fix the months, years and names. That is the next measurement.

This set is now used up and becomes practice.
