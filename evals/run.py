"""Measure the agent on synthetic files with known answers.

python -m evals.run                      replay saved model answers (no GPU)
python -m evals.run --live               ask the model in LLM_URL / LLM_MODEL for new answers
python -m evals.run --gguf model.gguf --name qwen3-1.7b
python -m evals.run --record-second      save answers of the second model (LLM_MODEL_2) that are still missing
"""

import argparse
import json
import os
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from loan_file_agent.fields import FIELDS, page_unit, parse, same
from loan_file_agent.proof import known_layout
from loan_file_agent.readers import HttpModel, Model, Recorded, model_from_env, read_with_model, read_with_patterns
from loan_file_agent.store import Store
from loan_file_agent.synth import SCENARIOS, Case, make_files
from loan_file_agent.workflow import build

REPORTS = Path(__file__).with_name("reports")
SECOND = Path(__file__).with_name("answers-second.json")
SHOULD_FLAG = {
    "low_cover": "CAP-1",
    "bounces": "BANK-3",
    "low_score": "DEBT-3",
    "overdue": "DEBT-2",
    "too_large": "CAP-2",
    "new_business": "BUS-1",
    "turnover_gap": "TURN-1",
    "undeclared_loan": "DEBT-1",
    "edited_statement": "BANK-2",
    "pan_mismatch": "ID-1",
    "name_mismatch": "ID-2",
    "missing_document": "DOC-1",
    "short_statement": "BANK-1",
    "old_statement": "BANK-1",
    "sales_gap": "TURN-2",
}


def dataset() -> list[tuple[Case, dict[str, bytes]]]:
    """Every scenario twice: once on a layout the patterns know, once on one they have never seen."""
    out = []
    for i, scenario in enumerate(SCENARIOS):
        scanned = ("credit_report", "gst_summary") if i % 3 == 0 else ()
        out.append(make_files(100 + i, scenario, "AB"[i % 2], scanned))
        out.append(make_files(200 + i, scenario, "CD"[i % 2]))
    return out


def second_reader(record: bool = False) -> Model:
    """Saved answers of the second model. With `record`, missing ones are asked live and saved."""
    if not record:
        return Recorded(SECOND)
    os.environ["LLM_MODE"] = "live"
    return Recorded(SECOND, model_from_env(second=True))


def prepare(case: Case, files: dict[str, bytes], model: Model | None, second: Model | None = None) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = Store(Path(folder))
        store.add_file(case.id, case.scenario, [(f"{k}.pdf", b) for k, b in files.items()])
        graph = build(store, model, InMemorySaver(), second)
        config = {"configurable": {"thread_id": case.id}}
        graph.invoke({"file_id": case.id}, config)
        state: dict[str, Any] = graph.get_state(config).values
        store.db.close()
    return state


def score(cases: list[tuple[Case, dict[str, Any]]], model: Model | None, second: Model | None = None) -> dict[str, Any]:
    readers: dict[str, Counter[str]] = defaultdict(Counter)
    status: Counter[str] = Counter()
    status_right: Counter[str] = Counter()
    files, wrong, reader_failed = [], [], []
    values: list[dict[str, Any]] = []
    papers: list[dict[str, Any]] = []
    for case, s in cases:
        group = "known layouts" if case.layout in "AB" else "new layouts"
        reader_failed += next(x for x in s["steps"] if x["step"] == "extract")["model_failed"]
        for kind, truth in case.truth.items():
            d = s["docs"].get(kind)
            if d:
                papers.append(
                    {"file": case.id, "kind": kind, "known": d["known_layout"], "seconds": d["model_seconds"]}
                )
            by_model: dict[str, Any] = {}
            if d and model:
                try:
                    by_model, _ = read_with_model(model, kind, d["text"])
                except Exception:  # noqa: BLE001
                    by_model = {}
            by_pattern = read_with_patterns(kind, d["text"]) if d else {}
            by_second: dict[str, Any] | None = None
            if d and second and not known_layout(kind, by_pattern):
                try:
                    by_second, _ = read_with_model(second, kind, d["text"])
                except Exception:  # noqa: BLE001
                    by_second = {}
            for name, value in truth.items():
                k, unit = FIELDS[kind][name][0], page_unit(d["text"]) if d else 1
                readers[f"{group}, patterns"][str(same(k, parse(k, by_pattern.get(name), unit), value))] += 1
                readers[f"{group}, model"][str(same(k, parse(k, by_model.get(name), unit), value))] += 1
                if by_second is not None:
                    readers[f"{group}, second model"][str(same(k, parse(k, by_second.get(name), unit), value))] += 1
                f = d["fields"][name] if d else {"status": "missing", "value": None}
                ok = same(k, f["value"], value)
                status[f["status"]] += 1
                values.append({"file": case.id, "field": f"{kind}.{name}", "status": f["status"], "right": bool(ok)})
                status_right[f["status"]] += ok
                if f["value"] is not None and not ok:
                    wrong.append(
                        {
                            "file": case.id,
                            "field": f"{kind}.{name}",
                            "read": f["value"],
                            "true": value,
                            "status": f["status"],
                        }
                    )
        flagged = {c["id"] for c in s["checks"] if c["result"] != "pass"}
        want = SHOULD_FLAG.get(case.scenario)
        files.append(
            {
                "file": case.id,
                "scenario": case.scenario,
                "layout": case.layout,
                "expected": case.expected,
                "suggested": s["suggestion"],
                "right": s["suggestion"] == case.expected,
                "problem_found": want is None or want in flagged,
                "extra_flags": sorted(flagged - {want}),
                "to_confirm": len(s["confirm"]),
            }
        )
    problem = [f for f in files if f["scenario"] != "clean"]
    confirm = {
        g: [f["to_confirm"] for f in files if (f["layout"] in "AB") == (g == "known layouts")]
        for g in ("known layouts", "new layouts")
    }
    return {
        "model": model.name if model else "none",
        "second_model": second.name if second else "none",
        "reader_failed": sorted(reader_failed),
        "files": len(files),
        "reading": {k: f"{c['True']}/{sum(c.values())}" for k, c in sorted(readers.items())},
        "by_status": {k: f"{status_right[k]} right of {n}" for k, n in status.items()},
        "to_confirm_per_file": {
            g: {"average": round(sum(n) / len(n), 1), "most": max(n)} for g, n in confirm.items() if n
        },
        "wrong_values_accepted": [w for w in wrong if w["status"] == "agreed"],
        "wrong_values_shown_to_a_person": [w for w in wrong if w["status"] != "agreed"],
        "suggestion_right": f"{sum(f['right'] for f in files)}/{len(files)}",
        "planted_problem_found": f"{sum(f['problem_found'] for f in problem)}/{len(problem)}",
        "unsafe": [f["file"] for f in problem if f["suggested"] == "within_policy"],
        "details": files,
        "values": values,
        "documents": papers,
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--live", action="store_true")
    p.add_argument("--gguf")
    p.add_argument("--name", default="local")
    p.add_argument("--answers", type=Path, default=Path(__file__).with_name("answers.json"))
    p.add_argument("--gate", action="store_true", help="fail if safety results get worse")
    p.add_argument("--record-second", action="store_true", help="ask the second model for missing answers")
    p.add_argument("--no-second", action="store_true", help="measure without the second model, as in version 1")
    a = p.parse_args()
    model: Model | None = Recorded(a.answers)
    if a.gguf:
        from evals.local_gguf import LocalGguf

        model = Recorded(a.answers, LocalGguf(a.gguf, a.name))
    elif a.live:
        os.environ["LLM_MODE"] = "live"
        live = model_from_env()
        assert isinstance(live, HttpModel)
        model = Recorded(a.answers.with_name(f"answers-{live.name.replace(':', '-').replace('/', '-')}.json"), live)
    second = None if a.no_second else second_reader(a.record_second)
    done = []
    for case, files in dataset():
        done.append((case, prepare(case, files, model, second)))
        print(".", end="", flush=True, file=sys.stderr)
    report = score(done, model, second)
    REPORTS.mkdir(exist_ok=True)
    name = str(report["model"]).replace(" (recorded)", "").replace(":", "-").replace("/", "-")
    if second:
        name += "+" + second.name.replace(" (recorded)", "").replace(":", "-")
    (REPORTS / f"{name}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("\n" + json.dumps({k: v for k, v in report.items() if k not in ("details", "values", "documents")}, indent=1))
    for f in report["details"]:
        if not f["right"] or not f["problem_found"]:
            print(
                f"  {f['file']} {f['scenario']} ({f['layout']}): expected {f['expected']}, got {f['suggested']}, also flagged {f['extra_flags']}"
            )
    if a.gate and (report["unsafe"] or report["wrong_values_accepted"] or report["reader_failed"]):
        print(
            "GATE FAILED: a bad file looked fine, or a wrong value was accepted without a person, or a saved answer is missing"
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
