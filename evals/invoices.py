"""Measure invoice reading on the 24 practice invoices.

python -m evals.invoices                    replay saved answers
python -m evals.invoices --record           ask the models for answers that are not saved yet
python -m evals.invoices --gate             fail when a wrong value is accepted
"""

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from evals.run import REPORTS
from loan_file_agent.fields import FIELDS, parse, same
from loan_file_agent.proof import known_layout, prove_invoice
from loan_file_agent.readers import HttpModel, Model, Recorded, combine, read_with_model, read_with_patterns, sort_paper
from loan_file_agent.reading import read_pdf
from loan_file_agent.synth_invoice import Invoice, practice
from loan_file_agent.table import line_items

FIRST = Path(__file__).with_name("answers-invoices-first.json")
SECOND = Path(__file__).with_name("answers-invoices-second.json")


def is_right(name: str, value: Any, inv: Invoice) -> bool:
    """Amounts must be right to the paisa."""
    kind, true = FIELDS["invoice"][name][0], inv.truth[name]
    if value is None:
        return False
    if kind == "money":
        return abs(float(value) - true) < 0.015
    return same(kind, value, parse(kind, true))


def measure(
    first: Model, second: Model, cases: list[tuple[Invoice, bytes]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """One row for each value, and one for each document."""
    values, papers = [], []
    for inv, data in cases:
        doc = read_pdf(inv.id, data)
        items, rest = line_items(doc)
        by_pattern = read_with_patterns("invoice", doc.text)
        known = known_layout("invoice", by_pattern)
        answers: list[dict[str, str | None]] = [{}, {}]
        seconds, failed = 0.0, 0
        kind = sort_paper(doc, first, second)
        for i, reader in enumerate((first, None if known else second)):
            if reader and kind == "invoice":
                try:
                    answers[i], used = read_with_model(reader, "invoice", rest)
                    seconds += used["seconds"]
                except LookupError:
                    failed += 1
        if kind != "invoice":  # the app sets such a paper aside, so none of its values count as read
            by_pattern, answers = dict.fromkeys(by_pattern), [{}, {}]
            print("  type not recognised:", inv.id)
        fields = combine("invoice", doc, by_pattern, *answers)
        if kind != "invoice":
            fields = {n: {**f, "status": "missing", "value": None} for n, f in fields.items()}
        prove_invoice(doc, fields)
        for name, f in fields.items():
            values.append(
                {
                    "file": inv.id,
                    "field": f"invoice.{name}",
                    "status": f["status"],
                    "right": is_right(name, f["value"], inv),
                    "read": f["value"],
                    "true": inv.truth[name],
                    "why": f["why"],
                }
            )
        cells = sum(
            (abs(a.qty - b["qty"]) < 1e-9) + (abs(a.rate - b["rate"]) < 1e-9) + (abs(a.amount - b["amount"]) < 1e-9)
            for a, b in zip(items, inv.lines, strict=False)
        )
        papers.append(
            {"file": inv.id, "kind": "invoice", "known": known, "seconds": seconds, "failed": failed, "rows": len(inv.lines), "cells_right": cells, "cells": 3 * len(inv.lines)}
        )  # fmt: skip
        print(inv.id, dict(Counter(f["status"] for f in fields.values())), flush=True)
    return values, papers


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--record", action="store_true")
    p.add_argument("--first", default="qwen3:1.7b")
    p.add_argument("--second", default="granite4:micro")
    p.add_argument("--url", default="http://127.0.0.1:11434/v1/")
    p.add_argument("--gate", action="store_true")
    a = p.parse_args()
    models = [
        Recorded(path, HttpModel(a.url, name, "none", 600) if a.record else None)
        for path, name in ((FIRST, a.first), (SECOND, a.second))
    ]
    values, papers = measure(*models, practice())
    accepted = [v for v in values if v["status"] == "agreed"]
    wrong = [v for v in accepted if not v["right"]]
    print(f"\n{len(values)} values, {len(accepted)} accepted, {len(wrong)} of those wrong")
    for v in wrong:
        print("  WRONG", v)
    for known in (True, False):
        files = {x["file"] for x in papers if x["known"] == known}
        ask = [v for v in values if v["file"] in files and v["status"] != "agreed"]
        print(f"{'known' if known else 'new'} layouts: {len(files)} invoices, {len(ask) / len(files):.1f} of 10 values to a person each")  # fmt: skip
        print("  " + ", ".join(f"{n} {c}" for n, c in Counter(v["field"].split(".")[1] for v in ask).most_common()))
    rows = sum(x["rows"] for x in papers)
    print(f"table: {sum(x['cells_right'] for x in papers)} of {sum(x['cells'] for x in papers)} number cells right, {rows} rows")  # fmt: skip
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "invoices.json").write_text(json.dumps({"values": values, "documents": papers}, indent=1), "utf-8")
    missing = sum(x["failed"] for x in papers)
    return 1 if a.gate and (wrong or missing) else 0


if __name__ == "__main__":
    raise SystemExit(main())
