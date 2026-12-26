"""One readable page from the last measurements: every field, and time and cost for each document.

python -m evals.report --machine "2-core CPU"
python -m evals.report --machine "RTX 4070 Ti Super" --watts 285 --price 8

Cost is electricity only: seconds x watts x price of one unit (kWh). Without --watts no cost is shown.
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import median
from typing import Any

from evals.run import REPORTS


def rupees(seconds: float, watts: float, price: float) -> float:
    return seconds * watts / 3_600_000 * price


def by_field(values: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each value lands in exactly one of: accepted and right, accepted and wrong, to a person."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for v in values:
        groups[v["field"]].append(v)
    out = []
    for name, rows in groups.items():
        accepted = [v for v in rows if v["status"] == "agreed"]
        out.append(
            {
                "field": name,
                "values": len(rows),
                "accepted_right": sum(v["right"] for v in accepted),
                "accepted_wrong": sum(not v["right"] for v in accepted),
                "to_person": len(rows) - len(accepted),
            }
        )
    return out


def write(values: list[dict[str, Any]], papers: list[dict[str, Any]], machine: str, watts: float | None, price: float) -> str:  # fmt: skip
    rows = by_field(values)
    n, right, wrong, person = (sum(r[k] for r in rows) for k in ("values", "accepted_right", "accepted_wrong", "to_person"))  # fmt: skip
    text = [
        "# Practice results",
        "",
        "Made by `python -m evals.report`. These are the files the rules were built on, so the numbers are flattering.",
        "",
        f"**{n} values: {right} accepted and right, {wrong} accepted and wrong, {person} sent to a person ({person / n:.0%}).**",
        "",
        "## Every field",
        "",
        "| Field | Values | Accepted, right | Accepted, wrong | To a person |",
        "|---|---|---|---|---|",
    ]
    for r in sorted(rows, key=lambda r: (-r["accepted_wrong"], -r["to_person"] / r["values"], r["field"])):
        name = r["field"].replace("_", " ").replace(".", ": ")
        share = f"{r['to_person']} ({r['to_person'] / r['values']:.0%})"
        text.append(f"| {name} | {r['values']} | {r['accepted_right']} | {r['accepted_wrong']} | {share} |")
    text += ["", "## Time" + (" and cost" if watts else ""), "", f"Model time on: {machine}. OCR and checks are not included.", ""]  # fmt: skip
    text += ["| Document | Layout | Documents | Typical seconds | Slowest |" + (" Typical cost |" if watts else "")]
    text += ["|---|---|---|---|---|" + ("---|" if watts else "")]
    kinds: dict[tuple[str, bool], list[float]] = defaultdict(list)
    for p in papers:
        kinds[p["kind"], p["known"]].append(p["seconds"])
    for (kind, known), seconds in sorted(kinds.items()):
        line = f"| {kind.replace('_', ' ')} | {'known' if known else 'new'} | {len(seconds)} | {median(seconds):.1f} | {max(seconds):.1f} |"
        text.append(line + (f" Rs {rupees(median(seconds), watts, price):.4f} |" if watts else ""))
    if watts:
        text += ["", f"Cost is electricity only, at {watts:g} watts and Rs {price:g} for one unit. Both are settings, not measurements."]  # fmt: skip
    else:
        text += ["", "No cost is shown: the power use of this machine is not known."]
    return "\n".join(text) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--machine", default="not stated")
    p.add_argument("--watts", type=float)
    p.add_argument("--price", type=float, default=8.0, help="rupees for one unit of electricity")
    p.add_argument("--loan-files", type=Path, default=REPORTS / "qwen3-1.7b-q4+granite4-micro.json")
    p.add_argument("--out", type=Path, default=REPORTS / "practice.md")
    a = p.parse_args()
    loan = json.loads(a.loan_files.read_text("utf-8"))
    invoices = json.loads((REPORTS / "invoices.json").read_text("utf-8"))
    text = write(loan["values"] + invoices["values"], loan["documents"] + invoices["documents"], a.machine, a.watts, a.price)  # fmt: skip
    a.out.write_text(text, "utf-8")
    print(text)


if __name__ == "__main__":
    main()
