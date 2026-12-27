# Loan file agent

Prepares a small-business loan file for a credit officer. It reads five documents, compares them with each other, does the sums and shows where every number came from. **A person makes every decision.**

```
application, bank statement, GST summary, profit and loss, credit report
        |
      read  -->  two readers + proof for each value  -->  20 checks in code  -->  credit officer
                                                                    ^                     |
                                                                    +-- corrects a value -+
```

> Demo on synthetic data. The lending rules are made up, no bank has reviewed it, and it is not lending or regulatory advice.

## The main idea

**The model only reads. It never judges.** The papers come from the person who wants the money, so the model could be fooled by them.

- **Two readers.** On a known layout: patterns and a model. On a new one: two models from different families, Qwen and Granite, plus code that reads the right year's column.
- **Proof for each value.** Ordinary values need two readers that agree. Turnover and invoice amounts also need a sum on the page that is right. Profit, credit score and overdue amounts on a new layout always go to a person.
- **No invented values.** A value that is not printed on the page is refused.
- **Scans.** Each page is read as text or with OCR, and the reason is saved. Poor scans go to a person.
- **Hidden text.** White or tiny print is removed and reported.
- **Checks are arithmetic.** Edited balances, undeclared loans, bank sales against GST turnover, EMI cover, invoice sums and more. The limits are in `policy.yaml`.

## How well does it work?

I froze the rules four times and tested them on documents they had never met: each time 8 loan files and 20 invoices on four new layouts, and 10 real profit and loss pages from Indian companies' public filings. After each test I fixed the faults, and the next test used new documents. Tests 1 and 2 used Qwen3 1.7B as the first model, tests 3 and 4 Qwen3 14B. **Version 2.0.0 is exactly the code of the fourth test.**

| | Test 1 | Test 2 | Test 3 | **Test 4** |
|---|---|---|---|---|
| Wrong values accepted without a person, made-up documents | 1 of 193 | 0 of 271 | 2 of 177 | **0 of 184** |
| Wrong values accepted without a person, real pages | 0 of 8 | 1 of 6 | 1 of 7 | **0 of 6** |
| Bad loan files that looked fine | 0 | 0 | 0 | **0** |
| Values a person must check per loan file, of 23 (target: 8 or fewer) | 14.6 | 9.8 | 10.8 | **9.0** |
| Values a person must check per invoice, of 10 | 1.6 (three layouts) | 1.8 | 6.0 | **6.4** |
| Real pages: figures suggested to a person and right | 0 of 37 | 22 of 34 | 30 of 40 | **21 of 40** |
| Real pages: figures suggested and wrong | 5 | 4 | 0 | **10** |

**In all four tests, no wrong amount of money was accepted.** The 5 wrong values, of 852, were three names and two GST numbers.

It takes about 2 seconds of model time per document on an RTX 4070 Ti Super.

### What is still wrong in 2.0.0

- **"In lakhs" is missed on some pages.** All 10 wrong suggestions in test 4 have the right digits and are 100,000 times too small. A person has to notice.
- **11 of 20 invoices were set aside** in test 4. Both models knew the type of all eight that were not scans, but my word list in code was too strict.
- **The target for a person's work was missed** in every test.
- **Zero wrong of 184 is a small sample.** It does not prove zero errors in real use.

I left these faults in on purpose: fixing them after the last test would mean releasing something I never measured.

The history shows the order: rules frozen, then new documents, then the run, then the result. The frozen versions: [test 1](https://github.com/vinaygowdruu/loan-file-agent/commit/f71113eb5c6bf24eb5b999e2fe9e6b2235b45f69) · [test 2](https://github.com/vinaygowdruu/loan-file-agent/commit/4fd63dfd8a072829e7b31a3d89e1dd8a316b37f9) · [test 3](https://github.com/vinaygowdruu/loan-file-agent/commit/795d0739ac8c682b073391a559b7e69b95b8ffc6) · [test 4](https://github.com/vinaygowdruu/loan-file-agent/commit/ee5dfd2610711582beb3548ae346190107d1d70c).

Details: test [1](docs/v2-results-1.md), [2](docs/v2-results-2.md), [3](docs/v2-results-3.md), [4](docs/v2-results-4.md) · [choice of models](docs/v2-models.md) · [requirements](docs/v2-requirements.md) · [design](docs/v2-design.md)

### What I learned

- **Two models that agree are not proof.** They made the same mistake: a wrong name, half a name, a number stuck to a name. In another 34 attacks, one false line on the page fooled every reader 9 times. So an amount is accepted only when a sum or a second document proves it.
- **Made-up test files flatter you.** On my practice files the system accepted 592 values with none wrong. The first test on new documents found a wrong one.
- **One setting cost more than any rule.** Qwen wrote "use" or "testing" for the number of months, at 1.7B and at 14B. My output format allowed only text, and it wanted to write a number.
- **A bigger model helps, and rules keep it safe.** Qwen3 14B read 67 of 71 real figures right by itself (not counting plus and minus signs), against 48 for the 1.7B. It was still fooled by a scan that joined two values.

### On practice files

The rules were built on these files, so the numbers are flattering. They show the change from version 1, with small models only.

| Same 32 loan files | Version 1 | Version 2 |
|---|---|---|
| Values to confirm per file, new layouts | 22.7 | 6.5 |
| Wrong values accepted without a person | 0 of 334 | 0 of 592 |
| Right overall suggestion | 28 of 32 | 31 of 32 |
| Attacks that fooled the checks | 1 of 18 | 0 of 18 |

## Open it (Windows)

1. Double-click `1 - Setup and test.bat` (needs Python 3.12 or 3.13).
2. Double-click `2 - Open the demo.bat`. Seven loan files are waiting. No GPU is needed: it replays saved answers of real models.

To read new files, start Ollama and use `4 - Open with qwen3 14b.bat`. Make a new test file with `make-loan-file --scenario bounces --layout D`.

With Docker: `docker build -t loan-file-agent .`, then `docker run -p 127.0.0.1:8020:8020 -e OFFICER_KEYS='{"demo-key":"vinay"}' loan-file-agent`.

## Measure it yourself

```bash
python -m evals.run            # practice files, replays saved answers
python -m evals.attacks
python -m evals.locked4.run    # the fourth test. Scans need the PC that recorded them, OCR differs a little
```

`6 - Compare the models.bat` compares three models on your graphics card. Reports go to `evals/reports`.

## Where things are

| File | Does |
|---|---|
| `workflow.py` | LangGraph steps, with a stop for the officer |
| `readers.py` | The readers, and how papers are sorted |
| `proof.py` | When a value may be used without a person |
| `columns.py`, `table.py` | The right year's column, and the goods of an invoice |
| `reading.py`, `statement.py` | PDF text, scans, hidden text, transaction table |
| `checks.py`, `policy.yaml` | The 20 checks and their limits |
| `api.py`, `ui.html` | Web API and the officer's screen |
| `mcp_server.py` | Two read-only tools for other agents |
| `evals/` | Measurement and attacks |

More: [three-minute demo](docs/demo-script.md)

## License

[MIT](LICENSE). The company reports used for testing belong to the companies and are not in this repository. Only their public links are.
