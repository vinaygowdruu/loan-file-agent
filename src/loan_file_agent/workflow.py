"""The workflow, as a LangGraph graph that stops and waits for a person.

read -> extract -> check -> note -> officer --(correct a value)--> check
                                           --(decide)-----------> end
"""

import time
from typing import Any, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from loan_file_agent.checks import run_checks, suggest, to_confirm
from loan_file_agent.fields import FIELDS, OPTIONAL, kind_of
from loan_file_agent.memo import write_note
from loan_file_agent.proof import known_layout, prove_across, prove_invoice, prove_names
from loan_file_agent.readers import Model, combine, read_with_model, read_with_patterns, sort_paper
from loan_file_agent.reading import Doc, read_pdf
from loan_file_agent.statement import facts, transactions
from loan_file_agent.store import Store
from loan_file_agent.table import as_dicts, line_items


class State(TypedDict, total=False):
    file_id: str
    docs: dict[str, dict[str, Any]]  # document type -> what was read
    extra: list[str]  # files we could not place
    checks: list[dict[str, Any]]
    figures: dict[str, Any]
    suggestion: str
    confirm: list[str]
    note: dict[str, Any]
    steps: list[dict[str, Any]]
    decision: dict[str, Any] | None


def build(store: Store, model: Model | None, saver: BaseCheckpointSaver[Any], second: Model | None = None) -> Any:
    def timed(state: State, name: str, started: float, **more: Any) -> list[dict[str, Any]]:
        return [*state.get("steps", []), {"step": name, "ms": round((time.perf_counter() - started) * 1000), **more}]

    def read(state: State) -> dict[str, Any]:
        started = time.perf_counter()
        docs: dict[str, dict[str, Any]] = {}
        extra: list[str] = []
        for position, (name, data) in enumerate(store.pdfs(state["file_id"])):
            try:
                doc = read_pdf(name, data)
            except Exception as exc:  # noqa: BLE001 - a broken PDF must not stop the file
                extra.append(f"{name}: cannot be opened ({type(exc).__name__})")
                continue
            kind = sort_paper(doc, model, second)
            if kind in OPTIONAL:
                same = sum(kind_of(k) == kind for k in docs)
                kind = f"{kind}-{same + 1}" if same else kind
            if kind is None or kind in docs:
                extra.append(
                    f"{name}: "
                    + ("type not recognised" if kind is None else f"second {kind.replace('_', ' ')}, not used")
                )
                continue
            docs[kind] = {
                "name": name,
                "position": position,
                "pages": len(doc.pages),
                "text": doc.text,
                "hidden": doc.hidden,
                "scanned": any(p.scanned for p in doc.pages),
                "routes": [
                    {
                        "page": p.number,
                        "route": p.route,
                        "reason": p.reason,
                        "quality": p.quality,
                        "unread": p.unread,
                        "dpi": p.dpi,
                    }
                    for p in doc.pages
                ],
                "_doc": [p.__dict__ for p in doc.pages],
            }
        return {"docs": docs, "extra": extra, "steps": timed(state, "read", started, documents=len(docs))}

    def extract(state: State) -> dict[str, Any]:
        started = time.perf_counter()
        docs, tokens_in, tokens_out, failed = {}, 0, 0, []
        for key, d in state["docs"].items():
            kind = kind_of(key)
            from loan_file_agent.reading import Page

            doc = Doc(d["name"], [Page(**p) for p in d["_doc"]])
            items, rest = line_items(doc) if kind == "invoice" else ([], doc.text)
            by_pattern = read_with_patterns(kind, doc.text)
            answers: list[dict[str, str | None]] = [{}, {}]
            seconds = 0.0
            for i, reader in enumerate((model, None if known_layout(kind, by_pattern) else second)):
                if not reader:
                    continue
                try:
                    answers[i], used = read_with_model(reader, kind, rest)
                    tokens_in, tokens_out = tokens_in + used["tokens_in"], tokens_out + used["tokens_out"]
                    seconds += used["seconds"]
                except Exception as exc:  # noqa: BLE001 - without the model, a person confirms more
                    failed.append(f"{key}, {reader.name}: {type(exc).__name__}")
            docs[key] = {k: v for k, v in d.items() if k != "_doc"}
            docs[key]["fields"] = combine(kind, doc, by_pattern, *answers)
            docs[key]["model_seconds"] = round(seconds, 2)
            docs[key]["known_layout"] = known_layout(kind, by_pattern)
            if kind == "invoice":
                prove_invoice(doc, docs[key]["fields"])
                docs[key]["lines"] = as_dicts(items)
            if kind == "bank_statement":
                docs[kind]["statement"] = facts(transactions(doc))
        prove_across(docs)
        prove_names(docs)
        return {
            "docs": docs,
            "steps": timed(
                state,
                "extract",
                started,
                model=model.name if model else "none",
                second_model=second.name if second else "none",
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                model_failed=failed,
            ),
        }

    def check(state: State) -> dict[str, Any]:
        started = time.perf_counter()
        checks, figures = run_checks(state["docs"])
        if state.get("extra"):
            checks[0]["detail"] += " Set aside: " + "; ".join(state["extra"]) + "."
        return {
            "checks": checks,
            "figures": figures,
            "suggestion": suggest(checks),
            "confirm": to_confirm(state["docs"]),
            "steps": timed(state, "check", started),
        }

    def note(state: State) -> dict[str, Any]:
        started = time.perf_counter()
        return {"note": write_note(state["checks"], state["figures"]), "steps": timed(state, "note", started)}

    def officer(state: State) -> Command[Any]:
        answer = interrupt("waiting for the credit officer")
        if answer["action"] == "decide":
            return Command(goto=END, update={"decision": answer["decision"]})
        docs = {k: {**d, "fields": dict(d["fields"])} for k, d in state["docs"].items()}
        for ref, value in answer["values"].items():
            kind, name = ref.split(".")
            docs[kind]["fields"][name] = {
                **docs[kind]["fields"][name],
                "status": "confirmed",
                "value": value,
                "proof": "Confirmed by the officer",
                "why": None,
            }
        return Command(goto="check", update={"docs": docs})

    g = StateGraph(State)
    for name, step in (("read", read), ("extract", extract), ("check", check), ("note", note)):
        g.add_node(name, step)
    g.add_node("officer", officer, destinations=("check", END))
    g.add_edge(START, "read")
    g.add_edge("read", "extract")
    g.add_edge("extract", "check")
    g.add_edge("check", "note")
    g.add_edge("note", "officer")
    return g.compile(checkpointer=saver)


def known_field(ref: str) -> bool:
    kind, _, name = ref.partition(".")
    return name in FIELDS.get(kind_of(kind), {})
