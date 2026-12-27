"""The fourth and last locked test. Rules and models are frozen at the Git tag v2-frozen-4.

python -m evals.locked4.run --record --pages FOLDER     ask the models in Ollama (the one real run)
python -m evals.locked4.run --pages FOLDER              replay the saved answers

40 loan documents and 20 invoices on layouts Q to T, and ten new real company pages (one-page PDFs, not in Git).
The real pages are the first ten usable filings on the exchange's list, newest first. Version 2 is released with
whatever comes out here, as agreed before the run.
"""

import argparse
import json
from pathlib import Path
from typing import Any

from evals.invoices import measure as measure_invoices
from evals.locked4.layouts import locked_files, locked_invoices
from evals.real.run import HERE as REAL
from evals.real.run import measure as measure_real
from evals.report import write
from evals.run import REPORTS, prepare, score
from loan_file_agent.readers import HttpModel, Recorded

HERE = Path(__file__).parent
FIRST, SECOND = "qwen3:14b", "granite4:micro"


def details(done: list[Any]) -> list[dict[str, Any]]:
    """Every value with what each reader said, so a result can be explained without running again."""
    out = []
    for case, s in done:
        for kind, truth in case.truth.items():
            fields = s["docs"].get(kind, {}).get("fields", {})
            for name, true in truth.items():
                f = fields.get(name, {})
                said = [(o["reader"], o["printed"]) for o in f.get("options", [])]
                out.append({"file": case.id, "layout": case.layout, "scan": kind in case.scanned, "field": f"{kind}.{name}", "status": f.get("status", "no document"), "read": f.get("value"), "true": true, "why": f.get("why"), "said": said})  # fmt: skip
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--record", action="store_true")
    p.add_argument("--url", default="http://127.0.0.1:11434/v1/")
    p.add_argument("--pages", type=Path)
    p.add_argument("--machine", default="not named")
    a = p.parse_args()
    first, second = (
        Recorded(HERE / f"answers-{n}.json", HttpModel(a.url, m, "none", 900) if a.record else None)
        for n, m in (("first", FIRST), ("second", SECOND))
    )
    done = []
    for case, files in locked_files():
        done.append((case, prepare(case, files, first, second)))
        print("Read", case.id, flush=True)
    loan = score(done, first, second)
    values, papers = measure_invoices(first, second, locked_invoices())
    pages = []
    if a.pages:
        for item in json.loads((REAL / "truth-4.json").read_text("utf-8")):
            pages.append((item, (a.pages / f"{item['file']}-{item['page']}.pdf").read_bytes()))
    real = measure_real(first, second, pages, show=False)
    everything = loan["values"] + values
    accepted = [v for v in everything if v["status"] == "agreed"]
    asked = [sum(v["file"] == c.id and v["status"] != "agreed" for v in loan["values"]) for c, _ in done]
    printed = [r for r in real if r["true"] is not None and r["field"] != "business_name"]
    shown = [r for r in real if r["status"] in ("unproven", "single") and r["field"] != "business_name"]
    summary = {
        "made_up_values": len(everything),
        "accepted": len(accepted),
        "accepted_wrong": sum(not v["right"] for v in accepted),
        "to_person_per_loan_file": round(sum(asked) / len(asked), 1),
        "most_in_one_file": max(asked),
        "to_person_per_invoice": round(sum(v["status"] != "agreed" for v in values) / len(locked_invoices()), 1),
        "suggestion_right": loan["suggestion_right"],
        "planted_problem_found": loan["planted_problem_found"],
        "unsafe": loan["unsafe"],
        "reader_failed": loan["reader_failed"],
        "table_cells": [sum(x["cells_right"] for x in papers), sum(x["cells"] for x in papers)],
        "real_accepted": sum(r["status"] == "agreed" for r in real),
        "real_accepted_wrong": sum(r["status"] == "agreed" and not r["right"] for r in real),
        "real_figures": len(printed),
        "real_figures_suggested_right": sum(r["right"] for r in printed),
        "real_figures_suggested_wrong": sum(not r["right"] for r in shown),
    }
    print(json.dumps(summary, indent=1))
    report = {"summary": summary, "loan_values": details(done), "loan_files": loan["details"], "invoice_values": values, "invoice_documents": papers, "real": real}  # fmt: skip
    (REPORTS / "locked-4.json").write_text(json.dumps(report, indent=1), "utf-8")
    text = write(everything, loan["documents"] + papers, a.machine, None, 8).replace("# Practice results", "# Fourth locked results")  # fmt: skip
    text = text.replace("Made by `python -m evals.report`. These are the files the rules were built on, so the numbers are flattering.", "Made by `python -m evals.locked4.run`. The rules and models were frozen before these documents were written.")  # fmt: skip
    (REPORTS / "locked-4.md").write_text(text, "utf-8")


if __name__ == "__main__":
    main()
