"""GST invoices: the table, the sums, the currency, and the way each page is read."""

import io

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from test_agent import Perfect
from test_proof import page

from loan_file_agent.fields import FIELDS, currencies, doc_name, kind_of, parse, same
from loan_file_agent.proof import prove_invoice
from loan_file_agent.readers import classify, combine, read_with_patterns
from loan_file_agent.reading import read_pdf, render
from loan_file_agent.store import Store
from loan_file_agent.synth import make_files
from loan_file_agent.synth_invoice import KINDS, make_invoice, practice
from loan_file_agent.table import line_items
from loan_file_agent.workflow import build

PRACTICE = {inv.id: (inv, data) for inv, data in practice()}


def answers(inv, **change):
    """What a perfect reader returns, with some values changed."""
    t = {**inv.truth, **change}
    out = {n: (f"{v:,.2f}" if isinstance(v, float) else v) for n, v in t.items()}
    text = read_pdf("x", PRACTICE[inv.id][1]).text if inv.id in PRACTICE else ""
    import re

    for token in re.findall(r"\d{2} [A-Z][a-z]+ \d{4}|\d{2}[-/]\w{2,3}[-/]\d{4}", text):
        if parse("date", token) == t["invoice_date"]:
            out["invoice_date"] = token
    from loan_file_agent.synth_invoice import _amt

    for n in ("subtotal", "tax", "total"):
        out[n] = _amt(t[n]) if t[n] is not None else None
    return out


def read(inv, data, one, two):
    doc = read_pdf(inv.id, data)
    fields = combine("invoice", doc, read_with_patterns("invoice", doc.text), one, two)
    prove_invoice(doc, fields)
    return doc, fields


# ------------------------------------------------------------ table
@pytest.mark.parametrize("name", PRACTICE)
def test_every_cell_of_every_table(name):
    inv, data = PRACTICE[name]
    got, _ = line_items(read_pdf(name, data))
    squeeze = lambda s: "".join(s.split())  # noqa: E731 - scans lose spaces
    assert [(squeeze(x.text), x.qty, x.rate, x.amount) for x in got] == [
        (squeeze(x["text"]), x["qty"], x["rate"], x["amount"]) for x in inv.lines
    ]


def test_a_long_table_is_followed_to_the_next_page():
    got, rest = line_items(read_pdf("x", PRACTICE["IN-C-long"][1]))
    assert {x.page for x in got} == {1, 2} and len(got) > 50
    assert "Amount due" in rest and "4819" not in rest


def right(name, value, inv):
    true = inv.truth[name]
    if isinstance(true, float):
        return abs(value - true) <= 0.011
    kind = FIELDS["invoice"][name][0]
    return same(kind, value, parse(kind, true))


@pytest.mark.parametrize("layout", "ABCD")
def test_a_scan_may_need_a_person_but_accepts_nothing_wrong(layout):
    inv, data = PRACTICE[f"IN-{layout}-scan"]
    good = answers(inv)
    _, fields = read(inv, data, good, good)
    accepted = {n: f["value"] for n, f in fields.items() if f["status"] == "agreed"}
    assert all(right(n, v, inv) for n, v in accepted.items())
    assert len(accepted) >= 9 if layout != "D" else accepted == {}  # OCR skips a whole line of D


# ------------------------------------------------------------ sums
@pytest.mark.parametrize("name", [n for n in PRACTICE if n.endswith(("clean", "long"))])
def test_good_invoices_need_no_person(name):
    inv, data = PRACTICE[name]
    good = answers(inv)
    _, fields = read(inv, data, good, good)
    assert {n: f["why"] for n, f in fields.items() if f["status"] != "agreed"} == {}
    for n, f in fields.items():
        assert right(n, f["value"], inv), n


@pytest.mark.parametrize("layout", "ABCD")
def test_a_subtotal_read_as_the_total_is_always_caught(layout):
    """The example of the source video, with every reader making the same mistake."""
    inv, data = PRACTICE[f"IN-{layout}-clean"]
    t = inv.truth
    for wrong in (
        {"total": t["subtotal"]},
        {"subtotal": t["total"]},
        {"subtotal": t["total"], "total": t["subtotal"]},
        {"total": t["subtotal"], "tax": t["total"]},
    ):
        bad = answers(inv, **wrong)
        doc = read_pdf("x", data)
        for patterns in (read_with_patterns("invoice", doc.text), bad):
            fields = combine("invoice", doc, patterns, bad, bad)
            prove_invoice(doc, fields)
            for n in wrong:
                f = fields[n]
                assert f["status"] != "agreed" or abs(f["value"] - t[n]) <= 0.011, (n, f)


@pytest.mark.parametrize("layout", "ABCD")
def test_an_invoice_that_does_not_add_up_is_not_accepted(layout):
    inv, data = PRACTICE[f"IN-{layout}-wrong_total"]
    good = answers(inv)
    _, fields = read(inv, data, good, good)
    assert fields["total"]["status"] == "unproven" and fields["subtotal"]["status"] == "unproven"


# ------------------------------------------------------------ currency
def test_currencies():
    assert currencies("Rs.1,000 and INR") == ["INR"] == currencies("₹500") == currencies("Indian rupees")
    assert currencies("USD500") == ["USD"] == currencies("$ 20")
    assert currencies("Rs. 50 or USD 1") == ["INR", "USD"]
    assert currencies("Amounts 1,000 hours, yours") == []


@pytest.mark.parametrize("name", PRACTICE)
def test_currency_of_every_invoice(name):
    inv, data = PRACTICE[name]
    _, fields = read(inv, data, {}, {})
    assert fields["currency"]["value"] == inv.truth["currency"]


# ------------------------------------------------------------ whole loan files
class Reader(Perfect):
    def __init__(self, case, *invoices):
        super().__init__(case)
        self.invoices = invoices

    def chat(self, system, user, schema):
        import json

        if "Document type: Invoice" in user:
            inv = next(i for i in self.invoices if i.truth["buyer_gstin"] in user)
            PRACTICE.setdefault(inv.id, None)
            return json.dumps(inv.said), 10, 5
        return super().chat(system, user, schema)


def loan_file(tmp_path, *kinds, seller=None, number=None):
    case, files = make_files(31, "clean", "A")
    owner = (case.truth["application"]["business_name"], case.truth["application"]["gstin"])
    invoices, pdfs = [], list(files.items())
    for i, kind in enumerate(kinds):
        inv, data = make_invoice(700 + i, "AC"[i % 2], kind, seller or owner, number)
        inv.id = f"extra-{i}"
        PRACTICE[inv.id] = (inv, data)
        inv.said = answers(inv)
        del PRACTICE[inv.id]
        invoices.append(inv)
        pdfs.append((f"invoice {i}.pdf", data))
    store = Store(tmp_path)
    store.add_file("x", "t", pdfs)
    reader = Reader(case, *invoices)
    graph = build(store, reader, InMemorySaver(), reader)
    config = {"configurable": {"thread_id": "x"}}
    graph.invoke({"file_id": "x"}, config)
    s = graph.get_state(config).values
    return s, {c["id"]: c for c in s["checks"]}


def test_a_file_with_two_good_invoices(tmp_path):
    s, checks = loan_file(tmp_path, "clean", "long")
    assert set(s["docs"]) >= {"invoice", "invoice-2"} and s["extra"] == []
    assert s["suggestion"] == "within_policy" and s["confirm"] == []
    assert all(checks[f"INV-{i}"]["result"] == "pass" for i in range(1, 6))


@pytest.mark.parametrize(
    ("kinds", "more", "code"),
    [
        (("lines_off",), {}, "INV-1"),
        (("wrong_total",), {}, "INV-2"),
        (("foreign",), {}, "INV-3"),
        (("clean",), {"seller": ("Somebody Else LLP", "27ZZZZZ9999Z1Z9")}, "INV-4"),
        (("clean", "clean"), {"number": "INV/26-27/500"}, "INV-5"),
    ],
)
def test_each_invoice_problem_is_found_by_its_own_check(kinds, more, code, tmp_path):
    s, checks = loan_file(tmp_path, *kinds, **more)
    assert [c for c in checks if checks[c]["result"] != "pass"] == [code]
    assert s["suggestion"] == "needs_information" and len(s["note"]["questions"]) == 1


def test_a_file_without_invoices_has_no_invoice_checks(tmp_path):
    _, checks = loan_file(tmp_path)
    assert not any(c.startswith("INV") for c in checks)


def test_names_of_documents():
    assert kind_of("invoice-2") == "invoice" and kind_of("bank_statement") == "bank_statement"
    assert doc_name("invoice-2") == "Invoice 2" and doc_name("gst_summary") == "GST summary"


@pytest.mark.parametrize("layout", "ABCD")
def test_classification(layout):
    case, files = make_files(32, "clean", layout)
    assert {k: classify(read_pdf(k, b)) for k, b in files.items()} == {k: k for k in files}
    for kind in KINDS:
        assert classify(read_pdf("x", PRACTICE[f"IN-{layout}-{kind}"][1])) == "invoice"


# ------------------------------------------------------------ how a page is read
def picture_page(data, under="", footer=""):
    """The document as a picture, with optional text stored under it or printed below it."""
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=(595, 842), invariant=1)
    if under:
        c.setFont("Helvetica", 10)
        for i, line in enumerate(under.split("\n")):
            c.drawString(50, 800 - 14 * i, line)
    c.drawImage(ImageReader(Image.open(io.BytesIO(render(data, 1, 2.2)))), 0, 0, 595, 842)
    if footer:
        c.setFont("Helvetica", 7)
        c.drawString(50, 12, footer)
    c.save()
    return buf.getvalue()


def test_printed_text_is_not_sent_to_ocr():
    p = read_pdf("x", PRACTICE["IN-A-clean"][1]).pages[0]
    assert (p.route, p.quality) == ("text", 1.0) and p.reason


def test_a_scan_with_a_footer_is_still_read():
    p = read_pdf("x", picture_page(PRACTICE["IN-A-clean"][1], footer="Printed by ScanApp")).pages[0]
    assert p.route == "ocr" and "Subtotal" in p.text and p.quality > 0.9


def test_text_stored_under_a_picture_is_not_believed():
    """A person sees the picture. A false text layer under it must not reach the readers."""
    data = picture_page(PRACTICE["IN-A-clean"][1], under="Tax Invoice\nTotal payable: Rs. 99,99,999.00")
    p = read_pdf("x", data).pages[0]
    assert p.route == "ocr" and "99,99,999" not in p.text and "differ" in p.reason


def test_a_poor_page_is_never_accepted(monkeypatch):
    from loan_file_agent import proof

    inv, data = PRACTICE["IN-A-clean"]
    monkeypatch.setattr(proof, "POOR", 1.1)  # now every page counts as poor
    good = answers(inv)
    _, fields = read(inv, data, good, good)
    assert all(f["status"] != "agreed" for f in fields.values()) and "poor scan" in fields["total"]["why"]


def test_no_currency_is_for_a_person():
    doc = page("Tax Invoice", "Total 500")
    assert combine("invoice", doc, read_with_patterns("invoice", doc.text), {}, {})["currency"]["status"] == "missing"


def test_a_value_inside_a_joined_word_must_be_whole():
    from loan_file_agent.reading import Doc, Page, find

    words = [
        (w, 0.1, 0.1 + i / 50, 0.3, 0.11 + i / 50)
        for i, w in enumerate(["Rs.1,04,240.10", "GSTregn29ABCDE1234F1Z5", "dated23-11-2026."])
    ]
    doc = Doc("x", [Page(1, words, "", scanned=True)])
    for whole in ("1,04,240.10", "Rs. 1,04,240.10", "29ABCDE1234F1Z5", "23-11-2026"):
        assert find(doc, whole), whole
    for part in ("04,240.10", "1,04,240", "9ABCDE1234F1Z5", "ABCDE1234F", "3-11-2026"):
        assert find(doc, part) is None, part


def test_a_line_that_ocr_skipped_is_noticed():
    """OCR is 97% sure of this page, although it did not return the sentence with the names and numbers."""
    p = read_pdf("x", PRACTICE["IN-D-scan"][1]).pages[0]
    assert p.quality > 0.96 and p.unread > 0.1
    assert all(read_pdf("x", PRACTICE[f"IN-{x}-scan"][1]).pages[0].unread < 0.03 for x in "ABC")


def test_a_failed_check_points_only_at_the_bad_invoice(tmp_path):
    _, checks = loan_file(tmp_path, "clean", "wrong_total")
    assert {f.split(".")[0] for f in checks["INV-2"]["fields"]} == {"invoice-2"}
    assert checks["INV-2"]["detail"].startswith("Invoice 2:")


def test_a_scan_with_too_few_dots_goes_to_a_person():
    from evals.scans import worse
    from loan_file_agent.proof import poor_scan

    data = PRACTICE["IN-A-clean"][1]
    low, good = (read_pdf("x", worse(data, level, 1)) for level in ("low", "good"))
    assert low.pages[0].dpi < 100 and "dots per inch" in poor_scan(low, 1)
    assert good.pages[0].dpi > 130 and poor_scan(good, 1) is None
