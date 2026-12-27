"""The locked test. Rules and readers are frozen at the Git tag v2-frozen-2.

python -m evals.locked2.run              replay saved answers
python -m evals.locked2.run --record     ask the models (the one real run)

If a result here leads to a change in the rules, this set becomes practice and a new locked set is needed.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from evals.invoices import measure
from evals.locked2.layouts import locked_files, locked_invoices
from evals.report import write
from evals.run import REPORTS, prepare, score
from loan_file_agent.readers import HttpModel, Recorded

HERE = Path(__file__).parent


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--record", action="store_true")
    p.add_argument("--url", default="http://127.0.0.1:11434/v1/")
    p.add_argument("--machine", default="2-core CPU, no graphics card")
    a = p.parse_args()
    first, second = (
        Recorded(HERE / f"answers-{n}.json", HttpModel(a.url, name, "none", 900) if a.record else None)
        for n, name in (("first", "qwen3:1.7b"), ("second", "granite4:micro"))
    )
    done = []
    for case, files in locked_files():
        done.append((case, prepare(case, files, first, second)))
        s = done[-1][1]
        print(case.id, case.scenario, case.layout, "|", s["suggestion"], "|", len(s["confirm"]), "to confirm |", s["extra"], flush=True)  # fmt: skip
    loan = score(done, first, second)
    values, papers = measure(first, second, locked_invoices())
    everything = loan["values"] + values
    for v in everything:
        if v["status"] == "agreed" and not v["right"]:
            print("WRONG AND ACCEPTED", v)
    for v in loan["wrong_values_accepted"]:
        print("  detail", v)
    for known in (True, False):
        names = {x["file"] for x in papers if x["known"] == known}
        ask = Counter(v["field"] for v in values if v["file"] in names and v["status"] != "agreed")
        if names:
            print("invoices,", "known" if known else "new", "layouts:", len(names), "files,", round(sum(ask.values()) / len(names), 1), "of 10 to a person each", dict(ask))  # fmt: skip
    print("table cells right:", sum(x["cells_right"] for x in papers), "of", sum(x["cells"] for x in papers))
    print("invoice detail:", [(x["file"], x["cells_right"], x["cells"]) for x in papers if x["cells_right"] != x["cells"]])  # fmt: skip
    short = {k: v for k, v in loan.items() if k not in ("details", "values", "documents")}
    print(json.dumps(short, indent=1))
    for f in loan["details"]:
        print(f)
    (REPORTS / "locked-2-practice.json").write_text(json.dumps({"loan": loan, "invoice_values": values, "invoice_documents": papers}, indent=1), "utf-8")  # fmt: skip
    text = write(everything, loan["documents"] + papers, a.machine, None, 8).replace("# Practice results", "# Second locked set, now practice")  # fmt: skip
    text = text.replace("Made by `python -m evals.report`. These are the files the rules were built on, so the numbers are flattering.", "Made by `python -m evals.locked2.run`. The rules were corrected on these documents, so the numbers are flattering. The one honest run is in locked-2.md.")  # fmt: skip
    (REPORTS / "locked-2-practice.md").write_text(text, "utf-8")


if __name__ == "__main__":
    main()
