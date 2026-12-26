import json
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from loan_file_agent import memo, readers, reading, statement
from loan_file_agent.api import create_app
from loan_file_agent.checks import emi, run_checks, suggest
from loan_file_agent.fields import FIELDS, inr, money, page_unit, parse, plain_name, same, well_formed
from loan_file_agent.store import Store
from loan_file_agent.synth import SCENARIOS, make_case, make_files
from loan_file_agent.workflow import build

KEY = {"X-API-Key": "k"}


class Perfect:
    """Stands in for a model that reads well: it knows the answers of the files it is given."""

    name = "test-double"

    def __init__(self, *cases, change=None):
        self.cases, self.change = cases, change or {}

    def chat(self, system, user, schema):
        kind = next(k for k, n in readers.DOC_NAMES.items() if f"Document type: {n}" in user)
        text = user.split("<document>")[1]
        case = next(
            c
            for c in self.cases
            if c.truth["application"]["business_name"][:8] in text or c.truth["bank_statement"]["business_name"] in text
        )
        out = {}
        for name, (value_kind, _) in FIELDS[kind].items():
            true = case.truth[kind][name]
            unit = page_unit(text)
            printed = next(
                (
                    t
                    for t in re.findall(r"Rs\. [\d.]+ lakh|\d{2} [A-Z][a-z]+ \d{4}|[\w,./-]+", text)
                    if value_kind != "text" and same(value_kind, parse(value_kind, t, unit), true)
                ),
                None,
            )
            out[name] = self.change.get(name, str(true) if value_kind == "text" else printed)
        return json.dumps(out), 10, 5


def run(case, files, model, tmp_path):
    store = Store(tmp_path)
    store.add_file(case.id, "t", [(k, b) for k, b in files.items()])
    config = {"configurable": {"thread_id": case.id}}
    graph = build(store, model, InMemorySaver())
    graph.invoke({"file_id": case.id}, config)
    return graph.get_state(config).values


# ------------------------------------------------------------ values
@pytest.mark.parametrize(
    ("printed", "unit", "value"),
    [
        ("Rs. 12,34,567.00", 1, 1234567),
        ("84.50", 100_000, 8_450_000),
        ("Rs. 15 lakh", 1, 1_500_000),
        ("1.2 crore", 100_000, 12_000_000),
        ("(4.20)", 100_000, -420_000),
        ("Rs. 5,000/-", 1, 5000),
        ("none", 1, None),
    ],
)
def test_money(printed, unit, value):
    assert money(printed, unit) == value


@pytest.mark.parametrize(
    ("printed", "ok"),
    [
        ("Rs. 1,87,92,300.00", True),
        ("187,923,000", True),
        ("84.50", True),
        ("Rs. 15 lakh", True),
        ("Rs. 5,000/-", True),
        ("1,87", False),
        ("38.300", False),
        ("1,87 92 2,300", False),
        ("2,03, 1,600", False),
    ],
)
def test_numbers_damaged_by_a_scan_are_refused(printed, ok):
    assert well_formed(printed) is ok


def test_text_helpers():
    assert inr(12345678) == "Rs 1,23,45,678" and inr(950) == "Rs 950"
    assert page_unit("(Rs. in lakhs)") == 100_000 and page_unit("worth 5 lakhs") == 1
    assert plain_name("M/s Kaveri Textiles Pvt. Ltd.") == plain_name("KaveriTextilesPvtLtd")
    assert parse("date", "05-Jun-2026") == parse("date", "05 June 2026") == "2026-06-05"


def test_emi_matches_the_standard_formula():
    assert emi(1_000_000, 18, 36) == pytest.approx(36_152.4, abs=0.5)
    assert emi(1200, 0, 12) == 100


# ------------------------------------------------------------ whole files
@pytest.mark.parametrize("scenario", SCENARIOS)
def test_every_scenario_gets_the_right_suggestion(scenario, tmp_path):
    case, files = make_files(1, scenario, "A")
    assert run(case, files, Perfect(case), tmp_path)["suggestion"] == case.expected


@pytest.mark.parametrize("layout", "ABCD")
def test_statement_table_in_every_layout(layout):
    case, files = make_files(3, "clean", layout)
    _, extra = make_case(3, "clean", layout)
    got = statement.transactions(reading.read_pdf("s", files["bank_statement"]))
    assert [(t.on, t.debit, t.credit, t.balance) for t in got] == [
        (on, dr, cr, bal) for on, _, dr, cr, bal in extra["rows"]
    ]


def test_scan_is_read(tmp_path):
    case, files = make_files(4, "clean", "A", ("credit_report",))
    s = run(case, files, None, tmp_path)
    assert s["docs"]["credit_report"]["scanned"]
    assert s["docs"]["credit_report"]["fields"]["score"]["value"] == case.truth["credit_report"]["score"]


# ------------------------------------------------------------ trust rules
def test_readers_that_disagree_block_the_check(tmp_path):
    case, files = make_files(5, "clean", "A")
    wrong = "Rs. " + inr(case.truth["financials"]["depreciation"])[3:] + ".00"
    s = run(case, files, Perfect(case, change={"net_profit": wrong}), tmp_path)
    assert s["docs"]["financials"]["fields"]["net_profit"]["status"] == "conflict"
    assert next(c for c in s["checks"] if c["id"] == "CAP-1")["result"] == "query"
    assert s["suggestion"] == "needs_information"


def test_a_value_that_is_not_on_the_page_is_never_used(tmp_path):
    case, files = make_files(6, "clean", "C")
    s = run(case, files, Perfect(case, change={"net_profit": "999.99"}), tmp_path)
    f = s["docs"]["financials"]["fields"]["net_profit"]
    assert f["value"] != 99_999_000 and all(o["reader"] != "model" for o in f["options"])


def test_model_failure_leaves_the_file_to_a_person(tmp_path):
    class Down:
        name = "down"

        def chat(self, *_):
            raise ConnectionError

    case, files = make_files(7, "clean", "A")
    s = run(case, files, Down(), tmp_path)
    assert len(s["confirm"]) == sum(len(t) for t in case.truth.values())


def test_broken_unknown_and_second_documents_are_set_aside(tmp_path):
    case, files = make_files(8, "clean", "A")
    store = Store(tmp_path)
    store.add_file("x", "t", [("bad.pdf", b"%PDF-nothing"), *files.items(), ("again.pdf", files["gst_summary"])])
    graph = build(store, None, InMemorySaver())
    graph.invoke({"file_id": "x"}, {"configurable": {"thread_id": "x"}})
    extra = graph.get_state({"configurable": {"thread_id": "x"}}).values["extra"]
    assert len(extra) == 2 and "bad.pdf" in extra[0] and "again.pdf" in extra[1]


def test_note_always_names_every_failure():
    for scenario in ("low_cover", "bounces", "edited_statement"):
        case, files = make_files(11, scenario, "A")
        docs = {}
        for kind, data in files.items():
            doc = reading.read_pdf(kind, data)
            docs[kind] = {
                "fields": {n: {"value": v, "status": "agreed"} for n, v in case.truth[kind].items()},
                "text": doc.text,
            }
            if kind == "bank_statement":
                docs[kind]["statement"] = statement.facts(statement.transactions(doc))
        checks, figures = run_checks(docs)
        text = " ".join(memo.write_note(checks, figures)["paragraphs"])
        assert all(c["title"] in text and c["detail"] in text for c in checks if c["result"] != "pass")
        assert any(c["result"] != "pass" for c in checks)


def test_no_documents_is_a_question_not_a_crash():
    checks, _ = run_checks({})
    assert suggest(checks) == "needs_information"


# ------------------------------------------------------------ API
@pytest.fixture
def web(tmp_path):
    case, files = make_files(9, "clean", "A")
    app = create_app(tmp_path, Perfect(case), {"k": "vinay"})
    with TestClient(app) as client:
        client.docs = [("documents", (f"{k}.pdf", b, "application/pdf")) for k, b in files.items()]
        yield client


def test_full_visit(web):
    fid = web.post("/files", headers=KEY, files=web.docs).json()["id"]
    s = web.get(f"/files/{fid}", headers=KEY).json()
    assert s["suggestion"] == "within_policy" and s["confirm"] == []
    assert web.get(f"/files/{fid}/documents/1/pages/1", headers=KEY).content[:2] == b"\xff\xd8"
    assert web.get(f"/files/{fid}/documents/1/pages/99", headers=KEY).status_code == 404
    done = web.post(
        f"/files/{fid}/decision", headers=KEY, json={"outcome": "decline", "reason": "Sector limit is full"}
    ).json()
    assert done["against_suggestion"] and done["by"] == "vinay"
    assert (
        web.post(
            f"/files/{fid}/decision", headers=KEY, json={"outcome": "sanction", "reason": "changed my mind"}
        ).status_code
        == 409
    )
    assert [a["action"] for a in web.get(f"/files/{fid}", headers=KEY).json()["audit"]] == [
        "uploaded",
        "prepared",
        "decided",
    ]
    assert web.get("/health").json()["audit_intact"]


def test_cannot_sanction_before_confirming(tmp_path):
    case, files = make_files(9, "clean", "A")
    with TestClient(create_app(tmp_path, None, {"k": "vinay"})) as web:
        fid = web.post(
            "/files", headers=KEY, files=[("documents", (k, b, "application/pdf")) for k, b in files.items()]
        ).json()["id"]
        yes = {"outcome": "sanction", "reason": "All values are fine"}
        assert web.post(f"/files/{fid}/decision", headers=KEY, json=yes).status_code == 409
        assert (
            web.post(f"/files/{fid}/values", headers=KEY, json={"values": {"application.nope": "1"}}).status_code == 422
        )
        truth = {
            f"{k}.{n}": inr(v) if FIELDS[k][n][0] == "money" else str(v)
            for k, t in case.truth.items()
            for n, v in t.items()
        }
        low = {**truth, "financials.net_profit": "Rs 1,000"}
        assert (
            web.post(f"/files/{fid}/values", headers=KEY, json={"values": low}).json()["suggestion"] == "outside_policy"
        )
        assert (
            web.post(f"/files/{fid}/values", headers=KEY, json={"values": truth}).json()["suggestion"]
            == "within_policy"
        )
        assert web.post(f"/files/{fid}/decision", headers=KEY, json=yes).status_code == 200


def test_bad_requests(web):
    assert web.get("/files").status_code == 401
    assert (
        web.post("/files", headers=KEY, files=[("documents", ("a.pdf", b"hello", "application/pdf"))]).status_code
        == 415
    )
    assert web.get("/files/none", headers=KEY).status_code == 404


def test_audit_log_cannot_be_changed(tmp_path):
    store = Store(tmp_path)
    store.log("a", "x", "did", {"on": date(2026, 12, 22)})
    with pytest.raises(Exception, match="append-only"):
        store.db.execute("update audit set who='y'")
    store.db.execute("drop trigger audit_no_update")
    store.db.execute("update audit set who='y'")
    assert not store.audit_ok()


def test_mcp_tools_only_read(web, tmp_path):
    import asyncio

    from mcp.client import Client

    from loan_file_agent.mcp_server import build_server

    fid = web.post("/files", headers=KEY, files=web.docs).json()["id"]

    async def use():
        async with Client(build_server(tmp_path)) as c:
            tools = (await c.list_tools()).tools
            result = await c.call_tool("get_loan_checks", {"file_id": fid})
            return {t.name for t in tools}, result

    names, result = asyncio.run(use())
    assert names == {"list_loan_files", "get_loan_checks"}
    assert "within_policy" in str(result)


def test_recorded_answers_replay_and_refuse_new_files(tmp_path):
    case, files = make_files(9, "clean", "A")
    path = tmp_path / "r.json"
    text = reading.read_pdf("a", files["credit_report"]).text
    first, _ = readers.read_with_model(readers.Recorded(path, Perfect(case)), "credit_report", text)
    again, _ = readers.read_with_model(readers.Recorded(path), "credit_report", text)
    assert first == again
    with pytest.raises(LookupError):
        readers.read_with_model(readers.Recorded(path), "credit_report", text + "new")


def test_http_model_request(monkeypatch):
    import httpx

    seen = {}

    def server(request):
        seen.update(json.loads(request.content))
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '<think>x</think>{"a":1}'}}], "usage": {"prompt_tokens": 3}}
        )

    m = readers.HttpModel("http://model/v1/", "qwen3", "k", 5)
    m._http = httpx.Client(base_url="http://model/v1/", transport=httpx.MockTransport(server))
    assert m.chat("s", "u", {"type": "object"}) == ('{"a":1}', 3, 0)
    assert seen["response_format"]["type"] == "json_schema"


def test_many_pages_at_once_do_not_crash():
    from concurrent.futures import ThreadPoolExecutor

    _, files = make_files(9, "clean", "A")
    with ThreadPoolExecutor(8) as pool:
        pictures = list(pool.map(lambda i: reading.render(files["bank_statement"], 1 + i % 2), range(40)))
    assert all(p[:2] == b"\xff\xd8" for p in pictures)


def test_questions_never_hint_that_editing_was_found(tmp_path):
    case, files = make_files(10, "edited_statement", "A")
    note = run(case, files, Perfect(case), tmp_path)["note"]
    assert note["questions"] == ["Please send the statement directly from net banking."]


def test_a_made_up_pan_is_refused_but_missing_commas_are_fine():
    page = reading.Page(
        1, [("PAN", 0, 0.1, 0.1, 0.12), ("YWDCS1749H", 0.2, 0.1, 0.3, 0.12), ("40,800/-", 0.4, 0.1, 0.5, 0.12)], ""
    )
    doc = reading.Doc("x", [page])
    assert reading.find(doc, "PYWDCS1749H") is None
    assert reading.find(doc, "YWDCS1749H") and reading.find(doc, "40800")
