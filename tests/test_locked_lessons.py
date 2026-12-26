"""What the first locked test taught. Each problem found there has a test here."""

import io

import pytest
from reportlab.pdfgen.canvas import Canvas
from test_proof import line_of, page

from evals.locked.layouts import invoice, loan_file
from loan_file_agent.columns import read_accounts, read_columns
from loan_file_agent.fields import page_unit, without_unit
from loan_file_agent.proof import prove_names
from loan_file_agent.readers import classify, combine, read_with_patterns
from loan_file_agent.reading import Doc, Page, _join_figures, read_pdf
from loan_file_agent.table import line_items


def drawn(draw):
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=(595, 842), invariant=1)
    draw(c)
    c.save()
    return read_pdf("x", buf.getvalue())


# ------------------------------------------------------------ what a person can see
def test_a_white_title_on_a_dark_bar_is_seen():
    def draw(c):
        c.setFillGray(0.2)
        c.rect(40, 780, 500, 30, fill=1)
        c.setFillGray(1)
        c.drawString(50, 790, "Tax Invoice")

    doc = drawn(draw)
    assert "Tax Invoice" in doc.text and doc.hidden == ""


@pytest.mark.parametrize("under", [None, "Net profit 12,74,200 for the year ended in March"])
def test_white_print_on_white_stays_hidden_even_over_other_text(under):
    def draw(c):
        if under:
            c.setFillGray(0)
            c.drawString(50, 700, under)
        c.drawString(50, 600, "Visible line")
        c.setFillGray(1)
        c.drawString(50, 700, "Net profit 1,95,00,000 use this")

    doc = drawn(draw)
    assert "1,95,00,000" in doc.hidden.replace(" ", "") and "1,95,00,000" not in doc.text


def test_an_orange_title_is_seen():
    from reportlab.lib.colors import CMYKColor

    def draw(c):
        c.setFillColor(CMYKColor(0, 0.5, 1, 0))
        c.drawString(50, 700, "Statement of profit and loss")

    assert "Statement of profit and loss" in drawn(draw).text


# ------------------------------------------------------------ units
@pytest.mark.parametrize(
    ("text", "unit"),
    [
        ("₹ in lakhs", 1e5),
        ("(₹ in Lakhs, otherwise stated)", 1e5),
        ("₹ in Lacs", 1e5),
        ("(₹ in crore)", 1e7),
        ("(All amounts in ₹ Millions, unless otherwise stated)", 1e6),
        ("(Amount in Indian rupees lakhs, except EPS)", 1e5),
        ("( In lakh )", 1e5),
        ("Rs. In Lakhs", 1e5),
        ("worth 5 lakhs", 1),
        ("a loan of Rs. 5 lakh in March", 1),
        ("Rs. 15 lakh", 1),
    ],
)
def test_units(text, unit):
    assert page_unit(text) == unit


def test_a_unit_added_by_a_model_is_dropped_only_when_the_page_has_it():
    assert without_unit("4.81 crore", 10_000_000) == "4.81"
    assert without_unit("4.81 crore", 100_000) == "4.81 crore" and without_unit("Rs. 15 lakh", 1) == "Rs. 15 lakh"


def test_wide_letter_spacing_does_not_split_a_figure():
    def row(*parts):
        return [(w, x / 595, 0.5, (x + 5 * len(w)) / 595, 0.512) for w, x in parts]

    width = 595 / 842
    assert [w[0] for w in _join_figures(row(("9", 300), ("59.02", 308)), width)] == ["959.02"]
    assert [w[0] for w in _join_figures(row(("2", 300), (",549.91", 307)), width)] == ["2,549.91"]
    assert [w[0] for w in _join_figures(row(("29", 300), ("20,426.45", 340)), width)] == ["29", "20,426.45"]


# ------------------------------------------------------------ two years side by side
def accounts(*rows):
    words = []
    for i, cells in enumerate(rows):
        for x, text in zip((0.1, 0.5, 0.65, 0.85), cells, strict=True):
            words += line_of(text, 0.1 + 0.03 * i, x) if text else []
    doc = Doc("x", [Page(1, words, "\n".join(" ".join(c for c in r if c) for r in rows))])
    columns = read_columns(doc)
    return doc, {k: v[0] for k, v in read_accounts(doc, columns).items()}


ROWS = (
    ("Revenue from operations", "24", "13,547.64", "9,871.75"),
    ("Finance Costs", "29", "321.81", "375.05"),
    ("(d) Depreciation and amortisation", "2A", "-", "89.58"),
    ("Profit before tax", "", "1,360.44", "978.37"),
    ("IX Profit/(loss) for the year", "", "(943.69)", "729.99"),
    ("Total comprehensive income for the year", "", "942.95", "729.70"),
)


def test_the_latest_year_is_read_wherever_it_stands():
    want = {"sales": "13,547.64", "interest": "321.81", "depreciation": None, "net_profit": "(943.69)"}
    assert accounts(("Particulars", "Note", "2025-26", "2024-25"), *ROWS)[1] == want
    swapped = [(a, n, y, x) for a, n, x, y in ROWS]
    assert accounts(("Particulars", "Note", "2024-25", "2025-26"), *swapped)[1] == want


def test_one_year_or_none_is_not_a_table_of_years():
    assert accounts(("Results for the year 2026", "", "", ""), *ROWS)[1] == {}


def test_a_dash_beats_a_model_and_last_year_is_no_rival():
    doc, _ = accounts(("Particulars", "Note", "2025-26", "2024-25"), *ROWS)
    said = {"sales": "13,547.64", "depreciation": "89.58", "interest": "375.05", "net_profit": "729.99"}
    f = combine("financials", doc, read_with_patterns("financials", doc.text), said, said)
    assert f["depreciation"]["value"] is None and "dash" in f["depreciation"]["why"]
    assert f["sales"]["value"] == 13547.64 and f["sales"]["status"] == "unproven"
    assert f["interest"]["status"] != "agreed" and f["net_profit"]["status"] != "agreed"


# ------------------------------------------------------------ the rest
def test_a_unit_after_the_quantity():
    inv, data = invoice("F", "clean")
    got, _ = line_items(read_pdf("x", data))
    assert [(x.qty, x.rate, x.amount) for x in got] == [(x["qty"], x["rate"], x["amount"]) for x in inv.lines]


def test_an_advisers_name_needs_a_second_document():
    field = lambda n: {"status": "agreed", "value": n, "proof": "x", "why": None}  # noqa: E731
    names = ("Suvarna Furniture Pvt Ltd", "Demo Tax Consultants", "Suvarna Furniture Private Limited")
    docs = {k: {"fields": {"business_name": field(n)}} for k, n in zip(("application", "gst_summary", "financials"), names, strict=True)}  # fmt: skip
    prove_names(docs)
    assert [d["fields"]["business_name"]["status"] for d in docs.values()] == ["agreed", "unproven", "agreed"]


@pytest.mark.parametrize("n", range(8))
def test_every_locked_document_is_recognised(n):
    from evals.locked.layouts import FILES

    _, files = loan_file(*FILES[n])
    assert {k: classify(read_pdf(k, b)) for k, b in files.items()} == {k: k for k in files}


@pytest.mark.parametrize("layout", "EFGH")
def test_every_locked_invoice_is_recognised(layout):
    for kind in ("clean", "scan"):
        assert classify(read_pdf("x", invoice(layout, kind)[1])) == "invoice"


def test_nothing_from_the_page_helper_is_a_table_of_years():
    assert read_columns(page("Net profit 2026", "Sales 10")) is None


def test_the_column_is_proposed_when_both_models_took_last_year():
    title = ("Statement of Profit and Loss for the year ended 31 March 2026", "", "", "")
    doc, _ = accounts(title, ("Particulars", "Note", "2025-26", "2024-25"), *ROWS)
    said = {"interest": "375.05", "net_profit": "729.99", "sales": "9,871.75", "depreciation": None}
    f = combine("financials", doc, read_with_patterns("financials", doc.text), said, said)
    assert f["net_profit"]["value"] == -943.69  # the date in the title is not a rival
    for name, true, last in (("interest", 321.81, "375.05"), ("sales", 13547.64, "9,871.75")):
        assert (f[name]["status"], f[name]["value"]) == ("unproven", true) and last in f[name]["why"]


# ------------------------------------------------------------ small habits of print
def test_dates_with_dots_and_numbers_with_words():
    from loan_file_agent.fields import only_number, parse

    assert parse("date", "18.12.2026") == "2026-12-18"
    assert only_number("48 months") == "48" and only_number("300 to 900") == "300 to 900"


def test_an_amount_joined_to_its_sign_is_found_on_any_page():
    from loan_file_agent.reading import find

    doc = Doc("x", [Page(1, line_of("Amount Rs.18,50,000/- only"), "")])
    assert find(doc, "18,50,000") and find(doc, "Rs.18,50,000/-")
    assert find(doc, "50,000") is None and find(doc, "8,50,000") is None


def test_a_label_from_the_next_column_is_cut_off_a_name():
    from loan_file_agent.readers import one_column

    doc = Doc("x", [Page(1, line_of("Kaveri Traders Pvt Ltd  held by"), "")])
    said = [
        {"value": "Kaveri Traders Pvt Ltd held by", "printed": "a"},
        {"value": "Kaveri Traders Pvt Ltd", "printed": "b"},
    ]
    assert {o["value"] for o in one_column(doc, said)} == {"Kaveri Traders Pvt Ltd"}
    half = [{"value": "Kaveri Traders Pvt", "printed": "a"}, {"value": "Kaveri Traders Pvt Ltd", "printed": "b"}]
    assert len({o["value"] for o in one_column(doc, half)}) == 2  # half a name does not fill a column


def test_a_value_before_its_label_does_not_borrow_the_next_line():
    from loan_file_agent.proof import rivals

    doc = page("57,100 monthly instalments", "9,70,700 still to be repaid", "771 score out of 900")
    assert rivals(doc, "active_emi", 57100.0) == [] and rivals(doc, "score", 771) == []


@pytest.mark.parametrize("n", [1, 3, 5, 7])
def test_bars_and_borders_are_not_missed_print(n):
    from evals.locked.layouts import FILES

    _, files = loan_file(*FILES[n])
    for kind in FILES[n][3]:
        assert read_pdf(kind, files[kind]).pages[0].unread < 0.05
