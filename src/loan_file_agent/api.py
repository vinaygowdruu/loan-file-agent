"""Web API and the officer's screen."""

import json
import os
import sqlite3
import uuid
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from pydantic import BaseModel, Field

from loan_file_agent.checks import POLICY
from loan_file_agent.fields import FIELDS, doc_name, kind_of, parse
from loan_file_agent.readers import Model, model_from_env
from loan_file_agent.reading import render
from loan_file_agent.store import Store
from loan_file_agent.workflow import build, known_field

MAX_BYTES = 10_000_000
HERE = Path(__file__).parent


class Values(BaseModel):
    values: dict[str, str] = Field(min_length=1, max_length=30)


class Decision(BaseModel):
    outcome: Literal["sanction", "decline", "ask_customer"]
    reason: str = Field(min_length=10, max_length=1000)


def create_app(folder: Path, model: Model | None, keys: dict[str, str], second: Model | None = None) -> FastAPI:
    """keys: officer key -> officer name."""
    app = FastAPI(title="Loan file agent", version="2.0.0a2")
    store = Store(folder)
    saver = SqliteSaver(sqlite3.connect(folder / "workflow.db", check_same_thread=False))
    graph = build(store, model, saver, second)

    def officer(x_api_key: Annotated[str, Header()] = "") -> str:
        if x_api_key not in keys:
            raise HTTPException(401, "Unknown officer key")
        return keys[x_api_key]

    Who = Annotated[str, Depends(officer)]

    def config(file_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": file_id}}

    def load(file_id: str) -> dict[str, Any]:
        state = graph.get_state(config(file_id)).values
        if not state:
            raise HTTPException(404, "No such file")
        return state  # type: ignore[no-any-return]

    def start(label: str, pdfs: list[tuple[str, bytes]], who: str, file_id: str | None = None) -> str:
        file_id = file_id or f"LF-{uuid.uuid4().hex[:8]}"
        store.add_file(file_id, label, pdfs)
        store.log(file_id, who, "uploaded", {"documents": [n for n, _ in pdfs]})
        graph.invoke({"file_id": file_id}, config(file_id))
        s = load(file_id)
        store.log(
            file_id,
            "system",
            "prepared",
            {
                "suggestion": s["suggestion"],
                "to_confirm": s["confirm"],
                "policy": POLICY["version"],
                "model": model.name if model else "none",
                "second_model": second.name if second else "none",
            },
        )
        return file_id

    app.state.start, app.state.store = start, store

    @app.get("/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(HERE / "ui.html", headers={"Cache-Control": "no-store"})

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "ok": True,
            "audit_intact": store.audit_ok(),
            "model": model.name if model else "none",
            "second_model": second.name if second else "none",
        }

    @app.get("/files")
    def files(who: Who) -> list[dict[str, Any]]:
        out = []
        for f in store.files():
            s = graph.get_state(config(f["id"])).values
            if not s or "checks" not in s:
                continue
            out.append(
                {
                    **f,
                    "suggestion": s["suggestion"],
                    "decision": s.get("decision"),
                    "confirm": len(s["confirm"]),
                    "loan": s["docs"].get("application", {}).get("fields", {}).get("loan_amount", {}).get("value"),
                }
            )
        return out

    @app.post("/files", status_code=201)
    async def upload(who: Who, documents: list[UploadFile], label: str = "") -> dict[str, str]:
        if not 1 <= len(documents) <= 10:
            raise HTTPException(422, "Send 1 to 10 PDFs")
        pdfs = []
        for d in documents:
            data = await d.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise HTTPException(413, f"{d.filename} is larger than 10 MB")
            if not data.startswith(b"%PDF"):
                raise HTTPException(415, f"{d.filename} is not a PDF")
            pdfs.append((Path(d.filename or "document.pdf").name[:100], data))
        from starlette.concurrency import run_in_threadpool

        return {"id": await run_in_threadpool(start, label[:80] or "Uploaded file", pdfs, who)}

    @app.get("/files/{file_id}")
    def one(file_id: str, who: Who) -> dict[str, Any]:
        s = load(file_id)
        docs = {k: {x: y for x, y in d.items() if x != "text"} for k, d in s["docs"].items()}
        kinds = {k: {n: {"kind": v[0]} for n, v in FIELDS[kind_of(k)].items()} for k in docs}
        return {
            **{
                k: s.get(k)
                for k in ("checks", "figures", "suggestion", "confirm", "note", "steps", "decision", "extra")
            },
            "id": file_id,
            "docs": docs,
            "kinds": kinds,
            "names": {k: doc_name(k) for k in docs},
            "audit": store.audit(file_id),
        }

    @app.get("/files/{file_id}/documents/{position}/pages/{page_no}")
    def picture(file_id: str, position: int, page_no: int, who: Who) -> Response:
        pdfs = store.pdfs(file_id)
        if not 0 <= position < len(pdfs):
            raise HTTPException(404, "No such document")
        try:
            return Response(render(pdfs[position][1], page_no), media_type="image/jpeg")
        except IndexError:
            raise HTTPException(404, "No such page") from None

    @app.post("/files/{file_id}/values")
    def correct(file_id: str, body: Values, who: Who) -> dict[str, str]:
        """Confirm or correct read values. Every check then runs again."""
        s = load(file_id)
        if s.get("decision"):
            raise HTTPException(409, "This file is already decided")
        clean, changes = {}, {}
        for ref, printed in body.values.items():
            kind, _, name = ref.partition(".")
            if not known_field(ref) or kind not in s["docs"]:
                raise HTTPException(422, f"Unknown field {ref}")
            value = parse(FIELDS[kind_of(kind)][name][0], printed)
            if value is None:
                raise HTTPException(422, f"Cannot understand the value for {name.replace('_', ' ')}")
            clean[ref] = value
            changes[ref] = {"before": s["docs"][kind]["fields"][name]["value"], "after": value}
        graph.invoke(Command(resume={"action": "correct", "values": clean}), config(file_id))
        store.log(file_id, who, "confirmed values", changes)
        return {"suggestion": load(file_id)["suggestion"]}

    @app.post("/files/{file_id}/decision")
    def decide(file_id: str, body: Decision, who: Who) -> dict[str, Any]:
        s = load(file_id)
        if s.get("decision"):
            raise HTTPException(409, "This file is already decided")
        if body.outcome == "sanction" and s["confirm"]:
            raise HTTPException(409, f"Confirm {len(s['confirm'])} value(s) first")
        if body.outcome == "sanction" and any(c["result"] == "query" for c in s["checks"]):
            raise HTTPException(409, "Settle the open questions first")
        decision = {
            "outcome": body.outcome,
            "reason": body.reason,
            "by": who,
            "against_suggestion": (body.outcome == "sanction" and s["suggestion"] != "within_policy")
            or (body.outcome == "decline" and s["suggestion"] == "within_policy"),
        }
        graph.invoke(Command(resume={"action": "decide", "decision": decision}), config(file_id))
        store.log(file_id, who, "decided", decision)
        return decision

    return app


def production_app() -> FastAPI:
    keys = json.loads(os.environ.get("OFFICER_KEYS", "{}"))
    if not keys:
        raise RuntimeError('Set OFFICER_KEYS, for example {"demo-key":"vinay"}')
    return create_app(Path(os.environ.get("DATA_DIR", "data")), model_from_env(), keys, model_from_env(second=True))
