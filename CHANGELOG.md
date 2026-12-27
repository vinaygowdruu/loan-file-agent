# Changelog

## 2.0.0 - 27 December 2026

The code of the tag v2-frozen-4, with only the version number and the MIT license added. Fourth test on new documents: 0 of 184 and 0 of 6 accepted values were wrong, 9.0 values per loan file for a person (target 8), and four known faults. Details: docs/v2-results-4.md

## After the third test - 27 December 2026

General fixes, each with a test:

- Whole numbers may be answered as numbers. Before, Qwen wrote "use" or "testing" for months and years, at every size
- A GSTIN and a PAN must have their fixed pattern. A name stuck to the number is cut off
- A paper with an unknown title is sorted by two models that must agree, and code checks that it has the parts of such a paper
- Cards and dashboards are read card by card, not straight across the page
- A page whose letters are drawn as shapes is read with OCR
- A name that starts on the line above goes to a person
- The column reader finds years on two lines, and reads 96 of 111 figures on the 30 real pages used so far, none wrong

The third locked set and its ten real pages are now practice.

## Third locked and real test - 27 December 2026

Frozen as v2-frozen-3 with Qwen3 14B and Granite 4 Micro. Three wrong values were accepted (two GST numbers, one name) and the review target was missed, so there is no release. Details: docs/v2-results-3.md

## After the second test - 27 December 2026

Fixed, each with a test:

- An auditor who signs the accounts is not taken as the business. A name in only one document goes to a person
- Dates such as "Dec 18, 2026" and "18th December 2026"
- Amounts "in '000"
- An invoice number that a scan joined to the date beside it goes to a person. The comparison of models found this
- Tables of goods with headings in two languages ("Nag / Qty"), or with a discount column

New: `6 - Compare the models.bat` reads the same 140 documents in six ways and shows quality, time and electricity.

The second locked set and the second ten real pages are now practice. The next honest result needs new documents.

## Second locked and real test - 27 December 2026

Fixed after the first test, each with a test in the repository: an adviser's name taken as the business name, white titles on dark bars removed as hidden text, amounts in lakh, crore and million with the rupee sign, units inside quantity cells, and last year's column taken for this year's.

Then frozen as v2-frozen-2 and measured on new documents. No wrong value was accepted on the locked set. One was accepted on a real page, and the review target was missed, so there is no release. Details: docs/v2-results-2.md

## First locked and real test - 27 December 2026

No product code changed since the tag v2-frozen. One wrong value was accepted and the review target was missed, so there is no release. Details: docs/v2-results-1.md

## 2.0.0a2 - 27 December 2026

- GST invoices: line items across pages, sums, currency, seller and repeated numbers (checks INV-1 to INV-5)
- Each page is read as text or with OCR, and the reason is saved. Text hidden under a picture is not used
- Poor scans go to a person: OCR unsure, print that OCR skipped, or fewer than 120 dots per inch
- A report for every field, with the time for each document
- Docling was tested for tables and not used, see the design

Problems found by measuring, and fixed:

- Both models joined two columns into one name, or kept half of a name. Three wrong names were accepted
- OCR skipped a whole printed line and was still 97% sure of the page
- OCR read 38,300 as 38.300. Numbers with three decimals are now refused
- A failed invoice check opened a good invoice instead of the bad one

## 2.0.0a1 - 26 December 2026

- Second reader from another model family for new layouts
- Proof rules: ordinary, sum and sensitive values. The officer's screen shows the proof or the reason
- A page that shows two different values for one sensitive field blocks both
- The lender's or bank's own name is never used as the customer's
- 34 new attacks: one false line for every sensitive value, in English and Hinglish
- Fixed: setup failed on Python 3.13
- Fixed while building: the sum check took a stray "1" for the tax and accepted the total as the subtotal. The new tests caught it

The first model's answers to the new attacks were made with Ollama. The older ones were made with llama.cpp, from the same model at 4 bits.

## 1.0 - 22 December 2026

- First version: two readers, 15 checks, officer's screen, measurement and attacks
