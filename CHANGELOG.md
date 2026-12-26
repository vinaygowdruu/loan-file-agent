# Changelog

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
