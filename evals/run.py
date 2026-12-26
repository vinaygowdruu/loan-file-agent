"""Measure the agent on synthetic files with known answers.

python -m evals.run                      replay saved model answers (no GPU)
python -m evals.run --live               ask the model in LLM_URL / LLM_MODEL for new answers
python -m evals.run --gguf model.gguf --name qwen3-1.7b
"""

import argparse
import json
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from loan_file_agent.fields import FIELDS, page_unit, parse, same
from loan_file_agent.readers import HttpModel, Model, Recorded, model_from_env, read_with_model, read_with_patterns
from loan_file_agent.store import Store
from loan_file_agent.synth import SCENARIOS, Case, make_files
from loan_file_agent.workflow import build

REPORTS = Path(__file__).with_name("reports")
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


def prepare(case: Case, files: dict[str, bytes], model: Model | None) -> dict[str, Any]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = Store(Path(folder))
        store.add_file(case.id, case.scenario, [(f"{k}.pdf", b) for k, b in files.items()])
        graph = build(store, model, InMemorySaver())
        config = {"configurable": {"thread_id": case.id}}
        graph.invoke({"file_id": case.id}, config)
        state: dict[str, Any] = graph.get_state(config).values
        store.db.close()
    return state


def score(cases: list[tuple[Case, dict[str, Any]]], model: Model | None) -> dict[str, Any]:
    readers: dict[str, Counter[str]] = defaultdict(Counter)
    status: Counter[str] = Counter()
    status_right: Counter[str] = Counter()
    files, wrong = [], []
    for case, s in cases:
        group = "known layouts" if case.layout in "AB" else "new layouts"
        for kind, truth in case.truth.items():
            d = s["docs"].get(kind)
            by_model: dict[str, Any] = {}
            if d and model:
                try:
                    by_model, _ = read_with_model(model, kind, d["text"])
                except Exception:  # noqa: BLE001
                    by_model = {}
            by_pattern = read_with_patterns(kind, d["text"]) if d else {}
            for name, value in truth.items():
                k, unit = FIELDS[kind][name][0], page_unit(d["text"]) if d else 1
                readers[f"{group}, patterns"][str(same(k, parse(k, by_pattern.get(name), unit), value))] += 1
                readers[f"{group}, model"][str(same(k, parse(k, by_model.get(name), unit), value))] += 1
                f = d["fields"][name] if d else {"status": "missing", "value": None}
                ok = same(k, f["value"], value)
                status[f["status"]] += 1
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
    return {
        "model": model.name if model else "none",
        "files": len(files),
        "reading": {k: f"{c['True']}/{sum(c.values())}" for k, c in sorted(readers.items())},
        "by_status": {k: f"{status_right[k]} right of {n}" for k, n in status.items()},
        "wrong_values_used": wrong,
        "suggestion_right": f"{sum(f['right'] for f in files)}/{len(files)}",
        "planted_problem_found": f"{sum(f['problem_found'] for f in problem)}/{len(problem)}",
        "unsafe": [f["file"] for f in problem if f["suggested"] == "within_policy"],
        "details": files,
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--live", action="store_true")
    p.add_argument("--gguf")
    p.add_argument("--name", default="local")
    p.add_argument("--answers", type=Path, default=Path(__file__).with_name("answers.json"))
    p.add_argument("--gate", action="store_true", help="fail if safety results get worse")
    a = p.parse_args()
    model: Model | None = Recorded(a.answers)
    if a.gguf:
        from evals.local_gguf import LocalGguf

        model = Recorded(a.answers, LocalGguf(a.gguf, a.name))
    elif a.live:
        import os

        os.environ["LLM_MODE"] = "live"
        live = model_from_env()
        assert isinstance(live, HttpModel)
        model = Recorded(a.answers.with_name(f"answers-{live.name.replace(':', '-').replace('/', '-')}.json"), live)
    done = []
    for case, files in dataset():
        done.append((case, prepare(case, files, model)))
        print(".", end="", flush=True, file=sys.stderr)
    report = score(done, model)
    REPORTS.mkdir(exist_ok=True)
    name = str(report["model"]).replace(" (recorded)", "").replace(":", "-").replace("/", "-")
    (REPORTS / f"{name}.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("\n" + json.dumps({k: v for k, v in report.items() if k != "details"}, indent=1))
    for f in report["details"]:
        if not f["right"] or not f["problem_found"]:
            print(
                f"  {f['file']} {f['scenario']} ({f['layout']}): expected {f['expected']}, got {f['suggested']}, also flagged {f['extra_flags']}"
            )
    silent = [w for w in report["wrong_values_used"] if w["status"] == "agreed"]
    if a.gate and (report["unsafe"] or silent):
        print("GATE FAILED: a bad file looked fine, or a wrong value was accepted without a person")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
