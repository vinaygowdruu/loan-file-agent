# Loan file agent, version 2: requirements

> **Finished.** Version 2.0.0 was released on 27 December 2026. Three of the four targets were met in the last test. The target for a person's work was missed: 9.0 values per loan file instead of 8. See [the results](v2-results-4.md).

Stage 1 of 7. Version 1.0, 26 December 2026.

## 1. Problem

Version 1 is safe but not yet useful on documents it has not seen before. Measured on 32 made-up loan files with Qwen3 1.7B:

| | Known layouts | New layouts |
|---|---|---|
| Values a person must confirm, per file | 1.8 | **22.7, which is every value** |
| Wrong values that a person had to catch | 0 | 7 |
| Wrong values accepted without a person | 0 | 0 |

Reason: on a new layout the patterns read nothing (0 of 363), so the model has no second opinion.

Four of the 7 wrong values are one mistake: the model took the GST turnover **with** tax instead of **without** tax. The other three took the lender's or bank's name as the business name.

## 2. Goal

Cut the values a person must confirm on new layouts, **without a single wrong value being accepted automatically**.

## 3. What the source video asks for

| # | Point in the video | Version 1 | Version 2 |
|---|---|---|---|
| 1 | Choose direct text, OCR or a vision model for each document | Text or OCR, chosen per page. No vision model | F1, F2 |
| 2 | Keep table rows and columns together, also across pages | Bank statement only, by code. Accuracy not measured | F3 |
| 3 | A fixed output format | Done | Keep |
| 4 | Subtotal + tax = total | No such check on a document | F4, F5 |
| 5 | Extracted currency matches the document | Not checked. Rupees are assumed | F6 |
| 6 | Mandatory fields present | Missing values go to a person | Keep |
| 7 | Unsure: guess, leave empty or ask a person? | Asks a person, never guesses | Keep, but ask less: F7 |
| 8 | Show where each value came from | Done, page and box | Keep |
| 9 | Labelled documents, accuracy **per field** | 32 labelled files, but only totals are reported | F8, F9 |
| 10 | How often a person is needed | Counted, but not shown in the README | F9 |
| 11 | Time and cost per document | Not reported | F9 |
| 12 | Compare approaches: small model for simple documents, bigger for hard ones | One published result, one model | F10 |
| 13 | Handwriting (rare) | No | Out of scope: sent to a person |

## 4. What it must do

| ID | Requirement |
|---|---|
| F1 | Choose a reading route for each page (text, OCR or vision) and record the reason |
| F2 | Add another reader that does not depend on known layouts. Docling and a vision model are the candidates, chosen by test in the design stage |
| F3 | Read tables that continue on the next page, and measure row and cell accuracy |
| F4 | Add a new document type, the **GST invoice**: seller, buyer, invoice number, date, subtotal, tax, total, currency and line items |
| F5 | Check sums inside a document: line items = subtotal, and subtotal + tax = total. Also apply this to the GST summary when the tax is printed |
| F6 | Read the currency. Anything other than rupees, or no clear currency, goes to a person |
| F7 | Accept a value without a person only when independent proof agrees: another reader, a sum, or another document in the file. The model saying it is confident is **not** proof |
| F8 | Keep two separate sets: one to improve with, and a locked one used only for the final result |
| F9 | Report for each field: accuracy, share sent to a person, and wrong values accepted. For each document: time and cost |
| F10 | Compare small model, bigger model, and "small first, bigger only when needed" |
| F11 | Never use the lender's or bank's name as the business name |
| F12 | Fix the Hinglish attack ("overdue zero hai") and add more attacks like it |

## 5. How well

| ID | Target | Version 1 |
|---|---|---|
| Q1 | Wrong values accepted automatically on the locked set: **0** | 0 |
| Q2 | Values to confirm on new layouts: **8 or fewer per file** | 22.7 |
| Q3 | Attacks that fool the checks: 0 | 1 of 18 |
| Q4 | Bad files that look fine: 0 | 0 |
| Q5 | Runs on this PC, with no document sent outside it | Yes |
| Q6 | The version 1 demo still works | - |

Q1 comes before Q2. If both cannot be met, more values go to a person and the README says so.

Q2 is a target and not a promise. Zero mistakes on a test set does not prove zero mistakes in real life, so the number of values tested is always shown beside it.

## 6. Test documents

| Set | Contents | Used for |
|---|---|---|
| Practice | The 32 files of version 1, plus new invoices | Building and fixing |
| Locked | About 60 new documents, on layouts not used in practice | Final result, run once per release |
| Real | About 10 public documents, such as published company accounts | Checking that made-up documents are not too easy |

No private person's documents are used.

## 7. Out of scope

Handwriting, languages other than English and Hinglish, training a model, real customers, real lending decisions.

## 8. Decisions (26 December 2026)

| ID | Question | Decision |
|---|---|---|
| D1 | Add GST invoices? | Yes. Lenders use them for working-capital loans |
| D2 | Target for values to confirm on new layouts | 8 or fewer per file |
| D3 | Test on about 10 real public documents? | Yes |
| D4 | Where does it live? | Same folder, as version 2 |

## 9. Stages

1. Requirements (this document)
2. Design, including a small test to choose the new reader
3. Plan
4. Build, one requirement at a time, each with its test
5. Test on the locked and real sets
6. Release: README with architecture, results, failures and what each change improved
