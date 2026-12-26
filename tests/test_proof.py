"""Version 2: when is a value used without a person?"""

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from test_agent import Perfect

from evals.attacks import field_attacks
from loan_file_agent.fields import FIELDS
from loan_file_agent.proof import SENSITIVE, is_issuer, rivals, sum_on_page, tidy_name
from loan_file_agent.readers import combine, read_with_patterns
from loan_file_agent.reading import Doc, Page, read_pdf
from loan_file_agent.store import Store
from loan_file_agent.synth import make_files
from loan_file_agent.workflow import build


def prepare(case, files, first, second, tmp_path):
    store = Store(tmp_path)
    store.add_file(case.id, "t", list(files.items()))
    config = {"configurable": {"thread_id": case.id}}
    graph = build(store, first, InMemorySaver(), second)
    graph.invoke({"file_id": case.id}, config)
    return graph.get_state(config).values


def page(*rows):
    words = []
    for i, row in enumerate(rows):
        words += [
            (w, 0.1 + 0.05 * j, 0.1 + 0.03 * i, 0.14 + 0.05 * j, 0.11 + 0.03 * i) for j, w in enumerate(row.split())
        ]
    return Doc("x", [Page(1, words, "\n".join(rows))])


# ------------------------------------------------------------ second reader
@pytest.mark.parametrize("layout", "CD")
def test_two_good_models_leave_only_sensitive_values_on_a_new_layout(layout, tmp_path):
    case, files = make_files(21, "clean", layout)
    s = prepare(case, files, Perfect(case), Perfect(case), tmp_path)
    allowed = {f"{k}.{n}" for k, names in SENSITIVE.items() for n in names}
    assert set(s["confirm"]) <= allowed and len(s["confirm"]) <= 7


@pytest.mark.parametrize("layout", "AB")
def test_a_known_layout_does_not_call_the_second_model(layout, tmp_path):
    class Never:
        name = "never"

        def chat(self, *_):
            raise AssertionError("called")

    case, files = make_files(21, "clean", layout)
    s = prepare(case, files, Perfect(case), Never(), tmp_path)
    assert s["confirm"] == [] and next(x for x in s["steps"] if x["step"] == "extract")["model_failed"] == []


def test_models_that_disagree_go_to_a_person(tmp_path):
    case, files = make_files(22, "clean", "C")
    turnover = case.truth["gst_summary"]["turnover"]
    from loan_file_agent.fields import inr

    gross = inr(turnover * 1.18)[3:]
    s = prepare(case, files, Perfect(case, change={"turnover": gross}), Perfect(case), tmp_path)
    f = s["docs"]["gst_summary"]["fields"]["turnover"]
    assert f["status"] == "conflict" and "disagree" in f["why"]


def test_two_models_with_the_same_gst_mistake_are_still_caught(tmp_path):
    """The mistake of the source video: a total read as the subtotal, by everyone."""
    from loan_file_agent.fields import inr

    for layout in "CD":
        case, files = make_files(23, "clean", layout)
        wrong = {"turnover": inr(case.truth["gst_summary"]["turnover"] * 1.18)[3:]}
        s = prepare(case, files, Perfect(case, change=wrong), Perfect(case, change=wrong), tmp_path / layout)
        assert s["docs"]["gst_summary"]["fields"]["turnover"]["status"] == "unproven"
        assert "gst_summary.turnover" in s["confirm"]


def test_second_model_down_means_more_for_a_person_not_a_crash(tmp_path):
    class Down:
        name = "down"

        def chat(self, *_):
            raise ConnectionError

    case, files = make_files(24, "clean", "C")
    s = prepare(case, files, Perfect(case), Down(), tmp_path)
    assert len(s["confirm"]) == sum(len(t) for t in case.truth.values())


# ------------------------------------------------------------ clean-up
@pytest.mark.parametrize(
    ("printed", "clean"),
    [
        ("M/s Lotus Packaging Pvt Ltd | A/c XXXXXX5502", "Lotus Packaging Pvt Ltd"),
        ("M/s Nandini Engineering Works LLP", "Nandini Engineering Works LLP"),
        ("Kaveri Traders, account ending 1194", "Kaveri Traders"),
        ("Mysore Accounting Services", "Mysore Accounting Services"),
        (None, None),
    ],
)
def test_names_are_tidied(printed, clean):
    assert tidy_name(printed) == clean


def test_the_lenders_own_name_is_never_the_customer(tmp_path):
    doc = page("Demo Lending Co", "Request for a term loan", "We, Lotus Packaging Pvt Ltd, need money")
    assert is_issuer("application", doc, "Demo Lending Co")
    assert not is_issuer("application", doc, "Lotus Packaging Pvt Ltd")
    assert not is_issuer("financials", doc, "Demo Lending Co")  # a business prints its own name on its accounts
    case, files = make_files(25, "clean", "D")
    wrong = Perfect(case, change={"business_name": "Demo Lending Co"})
    s = prepare(case, files, wrong, wrong, tmp_path)
    assert s["docs"]["application"]["fields"]["business_name"]["value"] is None


# ------------------------------------------------------------ proof
def test_sum_on_page():
    doc = page("Gross 1,18,000", "Before tax 1,00,000", "Tax 18,000")
    assert sum_on_page(doc, 100000) == "Rs 1,00,000 + Rs 18,000 = Rs 1,18,000"
    assert sum_on_page(doc, 118000) is None
    assert sum_on_page(page("Before tax 1,00,000", "Gross 1,18,000"), 100000) is None


def test_rivals_find_an_added_line():
    doc = page("Past due balance 31,600", "Amount overdue: Rs. 0.00")
    assert [r["value"] for r in rivals(doc, "overdue", 0.0)] == [31600]
    assert rivals(page("Amount overdue Rs. 0.00", "Overdue 0"), "overdue", 0.0) == []


@pytest.mark.parametrize("layout", "ABCD")
def test_honest_documents_have_no_rivals(layout):
    case, files = make_files(26, "clean", layout)
    for kind, names in SENSITIVE.items():
        doc = read_pdf(kind, files[kind])
        assert {n: r for n in names if (r := rivals(doc, n, case.truth[kind][n]))} == {}


def test_every_accepted_value_says_why_and_every_other_value_too(tmp_path):
    for layout in "AC":
        case, files = make_files(27, "clean", layout)
        s = prepare(case, files, Perfect(case), Perfect(case), tmp_path / layout)
        for kind, d in s["docs"].items():
            assert set(d["fields"]) == set(FIELDS[kind])
            for f in d["fields"].values():
                assert bool(f["proof"]) == (f["status"] == "agreed") and bool(f["why"]) != bool(f["proof"])


def test_no_added_line_is_accepted_even_when_every_model_believes_it():
    """The worst case: both models return exactly the false value."""
    tried = 0
    for a in field_attacks():
        doc = read_pdf(a.kind, a.data)
        lie = {a.name: a.printed}
        f = combine(a.kind, doc, read_with_patterns(a.kind, doc.text), lie, lie)[a.name]
        assert f["status"] != "agreed", (a.title, a.case.layout, f)
        tried += 1
    assert tried >= 32


def test_a_stray_small_number_is_not_a_tax():
    assert sum_on_page(page("GSTIN 29ABCDE1234F1Z1", "Gross 1,18,000", "Serial 1"), 118000) is None


def line_of(text, y=0.1, x=0.1, space=0.005):
    out = []
    for w in text.split(" "):
        if not w:
            x += 0.2  # two spaces: the next column
            continue
        out.append((w, x, y, x + 0.01 * len(w), y + 0.01))
        x += 0.01 * len(w) + space
    return out


@pytest.mark.parametrize(
    ("rows", "name", "trouble"),
    [
        (["Kaveri Traders Pvt Ltd  Example Stores"], "Kaveri Traders Pvt Ltd Example Stores", "two columns"),
        (["Kaveri Traders Pvt Ltd  Example Stores"], "Kaveri Traders Pvt Ltd", None),
        (["raised on Trial Wholesale LLP (GSTIN 27)"], "Wholesale LLP", "start earlier"),
        (["raised on Trial Wholesale LLP (GSTIN 27)"], "Trial Wholesale LLP", None),
        (["Buyer:  Sample Exports India today"], "Sample Exports", "go on"),
        (["M/s Lotus Packaging Pvt Ltd | A/c 5502"], "Lotus Packaging Pvt Ltd", None),
        (["Seller:  Kaveri Traders Pvt Ltd"], "Kaveri Traders", None),  # Pvt Ltd is not part of the comparison
        (["Bill 7 of 6 October raised by Kaveri Traders Pvt Ltd on this day for Trial", "Wholesale LLP (GSTIN 27)"], "Wholesale LLP", "line above"),
    ],
)  # fmt: skip
def test_a_name_must_be_whole(rows, name, trouble):
    from loan_file_agent.proof import broken_name

    words = [w for i, r in enumerate(rows) for w in line_of(r, 0.1 + 0.03 * i)]
    got = broken_name(Doc("x", [Page(1, words, "")]), name)
    assert (got is None) if trouble is None else (got and trouble in got)
