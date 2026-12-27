# Which models are worth it?

Made by `python -m evals.compare` on: RTX 4070 Ti Super, 16 GB. 140 documents on layouts the patterns do not know. They are practice documents, so compare the rows with each other and not with the locked results.

| Way | Made-up values right | Real figures right | Accepted | Accepted, wrong | To a person per loan file | Per invoice of 10 | Suggestion right | Seconds per document | Electricity for 1,000 documents |
|---|---|---|---|---|---|---|---|---|---|
| Only qwen3:1.7b | 656 of 768 | 59 of 71 | never, by rule | - | all | all | - | 0.4 | Rs 0.1 |
| Only granite4:micro | 721 of 768 | 58 of 71 | never, by rule | - | all | all | - | 0.4 | Rs 0.2 |
| Only qwen3:14b | 738 of 768 | 62 of 71 | never, by rule | - | all | all | - | 1.7 | Rs 0.9 |
| qwen3:1.7b + granite4:micro | 714 of 768 | 59 of 71 | 559 | 0 | 9.5 | 1.8 | 6/16 | 0.8 | Rs 0.3 |
| The two small ones, qwen3:14b when they differ | 733 of 768 | 59 of 71 | 616 | 1 | 7.7 | 1.1 | 8/16 | 1.9 | Rs 0.9 |
| qwen3:14b + granite4:micro | 733 of 768 | 59 of 71 | 616 | 1 | 7.7 | 1.1 | 8/16 | 2.1 | Rs 1.1 |

The bigger model was needed for 93 of 140 documents.

Electricity is the average power of the graphics card while a model works, at Rs 8 for one unit. The rest of the PC is not counted. Reading scans is not in the time.
