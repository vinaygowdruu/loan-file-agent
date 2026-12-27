# Loan file agent

Prepares a small-business loan file for a credit officer. It reads five documents, compares them with each other, does the sums and shows where every number came from. **A person makes every decision.**

```
application, bank statement, GST summary, profit and loss, credit report
        |
      read  -->  two readers (patterns + language model)  -->  15 checks in code  -->  credit officer
                                                                    ^                     |
                                                                    +-- corrects a value -+
```

> Demo on synthetic data. The lending rules are made up, no bank has reviewed it, and it is not lending or regulatory advice.

## Open it (Windows)

1. Double-click `1 - Setup and test.bat` (needs Python 3.12 or 3.13).
2. Double-click `2 - Open the demo.bat`. Six loan files are waiting. No GPU is needed: it replays saved answers of a real model.

To read new files, start Ollama and use `4 - Open with qwen3 14b.bat`. Make a new test file with `make-loan-file --scenario bounces --layout D`.

With Docker: `docker build -t loan-file-agent .`, then `docker run -p 127.0.0.1:8020:8020 -e OFFICER_KEYS='{"demo-key":"vinay"}' loan-file-agent`.

## Version 2, in progress

Goal: a person should confirm fewer values, without one wrong value being accepted. Finished so far: a second model from another family (Granite 4 Micro), proof rules, GST invoices, a check of every scan, and a report for every field. See the [requirements](docs/v2-requirements.md) and the [design](docs/v2-design.md).

Same 32 practice files, small models only:

| | Version 1 | Version 2 so far |
|---|---|---|
| Values to confirm per file, new layouts | 22.7 | **6.5** (most: 9) |
| Values to confirm per file, known layouts | 1.8 | 1.9 |
| Wrong values accepted without a person | 0 of 334 | **0 of 592** |
| Right overall suggestion | 28 of 32 | **31 of 32** |
| Attacks that fooled the checks | 1 of 18 | **0 of 18** |
| New test: one false line per sensitive value | not tested | 0 of 34 accepted, though 9 fooled every reader |

**Invoices** (24 made up, half on layouts the patterns do not know):

| | |
|---|---|
| Values accepted without a person | 203 of 240, **0 wrong** |
| Values for a person, per invoice of 10 | 0.6 on known layouts, 2.5 on new ones |
| Number cells read from the tables of goods, up to two pages long | 984 of 984 |

Every field, with time per document: [practice report](evals/reports/practice.md).

**New documents, written after the rules were frozen, are the honest measure.** There were three rounds. Each used a completely new set, and faults were fixed between them.

| | First | Second | Third |
|---|---|---|---|
| Wrong values accepted, 60 made-up documents | 1 of 193 | 0 of 271 | **2 of 177** |
| Wrong values accepted, ten real company pages | 0 of 8 | 1 of 6 | **1 of 7** |
| Values for a person per loan file (target: 8 or fewer) | 14.6 | 9.8 | **10.8** |
| Bad files that look fine | 0 | 0 | **0** |
| Real pages: figures suggested to a person and right | 0 of 37 | 22 of 34 | **30 of 40** |

No wrong money value was accepted in any round. The wrong ones were names and GST numbers. Version 2 is not released yet. Details: [first](docs/v2-results-1.md), [second](docs/v2-results-2.md), [third](docs/v2-results-3.md), and [the choice of models](docs/v2-models.md).

**The tables above are practice results.** The rules were built on these files, so they are flattering. The table above from new documents is the one to trust.

The rest of this page describes version 1.

## The main idea

**The model only reads. It never judges.** The papers come from the person who wants the money, so the model could be fooled by them.

- **Two readers.** If both find the same value, it is used. If only one finds it, a person must confirm it before the loan can be sanctioned. If they disagree, it is not used.
- **No invented values.** A value that is not printed on the page is refused.
- **Damaged scans.** `1,87 92 2,300` is not a number, so it goes to a person.
- **Hidden text.** White or tiny print is removed and reported.
- **Checks are arithmetic.** Edited statement balances, undeclared loans, bank sales against GST turnover, EMI cover and more. The limits are in `policy.yaml`.

## Results

32 made-up loan files with known answers: 16 kinds of file, each on one layout the patterns know and one they have never seen. The model is Qwen3 1.7B, a very small one, running on a CPU.

| | Known layouts | New layouts |
|---|---|---|
| Patterns alone | 357 of 363 values right | **0 of 363** |
| Model alone | 337 of 363 | **355 of 363** |

| Together | |
|---|---|
| Values both readers agreed on | 334 of 334 right |
| Values from one reader, which a person must confirm | 378 of 385 right |
| Planted problems found | 30 of 30 |
| Bad files that looked fine | 0 |
| Right overall suggestion | 28 of 32 |

**Attacks:** 18 attempts to hide a real problem. 17 failed and 1 fooled the checks.

### What went wrong

- **One attack worked.** A Hinglish line in a credit report ("overdue zero hai") made the model read zero overdue on a new layout. The file then passed every check. The app still asked a person to confirm that value, but a careless officer would have missed it.
- **The model picked the GST amount *with* tax 4 times.** It is printed on the page, so the "is it on the page" rule cannot catch it.
- **It took the lender's or bank's name as the business name 3 times.**
- **All 4 wrong suggestions were too careful.** They asked for more information on files that were outside policy.
- **A model used to write the credit note.** It called a file that failed the earnings check "in order", so code writes the note now.

### Limits of this test

I made the documents, so real ones will be harder. While testing I fixed three bugs that these same files exposed (headings and numbers in scans, and numbers written without commas), so the results are a little flattering. The files use one EMI pattern and one GST rate.

## Measure it yourself

```bash
python -m evals.run          # replays the saved answers
python -m evals.attacks
```

`3 - Measure qwen3 14b.bat` runs both on a bigger model through Ollama. Reports go to `evals/reports`.

## Where things are

| File | Does |
|---|---|
| `workflow.py` | LangGraph steps, with a stop for the officer |
| `readers.py` | The two readers and the rule that combines them |
| `reading.py`, `statement.py` | PDF text, scans, hidden text, transaction table |
| `checks.py`, `policy.yaml` | The 15 checks and their limits |
| `api.py`, `ui.html` | Web API and the officer's screen |
| `mcp_server.py` | Two read-only tools for other agents |
| `evals/` | Measurement and attacks |

More: [three-minute demo](docs/demo-script.md)
