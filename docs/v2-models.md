# Which models?

27 December 2026, measured on an RTX 4070 Ti Super with 16 GB. The full table is in [compare.md](../evals/reports/compare.md). The 140 documents are practice documents, so compare the rows with each other only.

**Choice: Qwen3 14B with Granite 4 Micro.**

| | Qwen3 1.7B + Granite | Qwen3 14B + Granite |
|---|---|---|
| Values for a person per loan file (target: 8 or fewer) | 9.5 | **7.7** |
| Values for a person per invoice of 10 | 1.8 | **1.1** |
| Wrong values accepted | 0 of 559 | 1 of 616, now fixed |
| Seconds per document | 0.8 | 2.1 |
| Electricity for 1,000 documents | Rs 0.3 | Rs 1.1 |

- **The bigger model is worth it.** It costs about one second and a tenth of a paisa more for each document, and saves almost two checks for each loan file.
- **"Bigger model only when the small ones differ" is not worth it.** The small ones differed on 93 of 140 documents, so it saved only a tenth of the time and gave the same values.
- **On real company pages the bigger model reads far better:** 67 of 71 printed figures right by itself, against 48 for Qwen3 1.7B and 43 for Granite. This count ignores the sign. After the rules and the second reader, 59 of 71 reach the person as a right suggestion, because a disagreement leaves the box empty.
- **The wrong value:** a scan joined the invoice number to the date beside it, and both models copied it. Such a number now goes to a person. The table was made before this fix.

Electricity counts the graphics card only, at Rs 8 for one unit.
