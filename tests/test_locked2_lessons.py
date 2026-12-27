"""What the second locked and real test taught. Each problem found there has a test here."""

import pytest
from test_proof import line_of, page

from evals.locked2.layouts import FILES, INVOICES, invoice, loan_file
from loan_file_agent.fields import FIELDS, page_unit, parse
from loan_file_agent.proof import joined_id, prove_names, signs_as_auditor
from loan_file_agent.readers import classify, combine
from loan_file_agent.reading import Doc, Page, read_pdf
from loan_file_agent.table import line_items


def named(*names):
    field = lambda n: {"status": "agreed" if n else "missing", "value": n, "proof": "x", "why": None}  # noqa: E731
    keys = ("application", "gst_summary", "financials")
    docs = {k: {"fields": {"business_name": field(n)}} for k, n in zip(keys, names, strict=False)}
    prove_names(docs)
    return [d["fields"]["business_name"]["status"] for d in docs.values()]


def test_a_name_in_only_one_document_goes_to_a_person():
    assert named("Sample & Associates") == ["unproven"]
    assert named("Tunga Textiles LLP", None) == ["unproven", "missing"]
    assert named("Tunga Textiles LLP", "Tunga Textiles") == ["agreed", "agreed"]


@pytest.mark.parametrize(
    ("lines", "name", "found"),
    [
        (["For Sample Gupta & Associates", "Chartered Accountants", "FRN 012345N"], "SAMPLE GUPTA & ASSOCIATES", True),
        (["For Sample & Co.", "Firm Registration No. 012345N", "Chartered Accountants"], "Sample & Co.", True),
        (["For Tunga Textiles LLP", "Partner"], "Tunga Textiles LLP", False),
        (["Tunga Textiles LLP", "Profit and loss", "Sales 10", "For Sample & Co.", "Chartered Accountants"], "Tunga Textiles LLP", False),
    ],
)  # fmt: skip
def test_an_auditor_who_signs_is_not_the_business(lines, name, found):
    assert signs_as_auditor(page(*lines), name) is found


def test_directors_who_sign_beside_the_auditor_are_the_business():
    words = line_of("For Sample & Co.", 0.8, 0.1) + line_of("For Tunga Textiles LLP", 0.8, 0.6)
    words += line_of("Chartered Accountants", 0.82, 0.1) + line_of("Director", 0.82, 0.6)
    long = "On behalf of the Board of Directors of Tunga Textiles LLP"  # reaches over the auditor's column
    words += line_of(long, 0.78, 0.3)
    doc = Doc("x", [Page(1, words, "")])
    assert signs_as_auditor(doc, "Sample & Co.") and not signs_as_auditor(doc, "Tunga Textiles LLP")


@pytest.mark.parametrize(
    ("printed", "iso"),
    [
        ("Dec 18, 2026", "2026-12-18"),
        ("Dec 18 2026", "2026-12-18"),
        ("December 1, 2026", "2026-12-01"),
        ("18-Dec-26", "2026-12-18"),
        ("18th December 2026", "2026-12-18"),
        ("1st Dec, 2026", "2026-12-01"),
        ("Dec 2026", None),
        ("31 Feb 2026", None),
    ],
)
def test_dates(printed, iso):
    assert parse("date", printed) == iso


@pytest.mark.parametrize(
    ("text", "unit"),
    [
        ("(Rs. in '000)", 1e3),
        ("(₹ in ’000s)", 1e3),
        ("Amount in Rs. '000", 1e3),
        ("(Rs. '000)", 1e3),
        ("₹ in 000's", 1e3),
        ("(INR in thousands)", 1e3),
        ("Rs. 5,000 in cash", 1),
        ("Paid Rs. 1,000", 1),
        ("Rs. in hand 000123", 1),
    ],
)
def test_thousands(text, unit):
    assert page_unit(text) == unit


@pytest.mark.parametrize("layout", "IJKL")
def test_tables_of_goods(layout):
    for kind in (k for k in INVOICES if k != "scan"):
        inv, data = invoice(layout, kind)
        got, rest = line_items(read_pdf("x", data))
        assert [(x.qty, x.rate, x.amount) for x in got] == [(x["qty"], x["rate"], x["amount"]) for x in inv.lines], kind
        assert got[-1].text.split()[-1] == inv.lines[-1]["text"].split()[-1]


@pytest.mark.parametrize("n", range(len(FILES)))
def test_every_document_is_recognised(n):
    _, files = loan_file(*FILES[n])
    assert {k: classify(read_pdf(k, b)) for k, b in files.items()} == {k: k for k in files}


@pytest.mark.parametrize(
    ("printed", "joined"),
    [
        ("SB/26-27/7221,18NoV2026", True),
        ("SB/26-27/7221 18 Nov 2026", True),
        ("INV-88 05/11/2026", True),
        ("SB/26-27/7221", False),
        ("INV/2026-27/0414", False),
        ("29ABCDE1234F1Z5", False),
        ("29MARKP1234F1Z5", False),
        ("29ABCDE1234F1Z5,", False),
        ("KT-MAR-0012", False),
        ("12/11/2026-27", False),
    ],
)
def test_a_number_joined_to_the_date_goes_to_a_person(printed, joined):
    assert joined_id(printed) is joined
    said = {"invoice_number": printed}
    f = combine("invoice", page(printed), dict.fromkeys(FIELDS["invoice"]), said, said)["invoice_number"]
    assert f["status"] == ("unproven" if joined else "agreed")


# ------------------------------------------------------------ choosing between models
class Says:
    def __init__(self, name, answer, seconds):
        self.name, self.answer, self.last_seconds, self.calls = name, answer, seconds, 0

    def chat(self, system, user, schema):
        self.calls += 1
        return self.answer, 1, 1


@pytest.mark.parametrize(
    ("other", "asked"), [('{"a": "rs 1,000"}', 0), ('{"a": "2,000"}', 1), ('{"a": null}', 1), ("?", 1)]
)
def test_the_bigger_model_reads_only_when_the_small_ones_differ(other, asked):
    from evals.compare import BigWhenNeeded

    big = Says("big", '{"a": "3"}', 5.0)
    both = BigWhenNeeded(Says("small", '{"a": "Rs 1,000"}', 1.0), Says("other", other, 1.0), big)
    answer = both.chat("", "", {})[0]
    assert big.calls == asked and answer == ('{"a": "3"}' if asked else '{"a": "Rs 1,000"}')
    assert both.last_seconds == (6.0 if asked else 1.0)
