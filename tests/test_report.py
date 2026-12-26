"""The report must not lose, repeat or prettify a value."""

import pytest

from evals.report import by_field, rupees, write
from evals.run import dataset, prepare, score, second_reader
from loan_file_agent.readers import Recorded


def row(status, right, field="a.b"):
    return {"file": "x", "field": field, "status": status, "right": right}


def test_every_value_is_counted_once():
    rows = by_field([row("agreed", True), row("agreed", False), row("single", True), row("missing", False), row("agreed", True, "c.d")])  # fmt: skip
    assert rows[0] == {"field": "a.b", "values": 4, "accepted_right": 1, "accepted_wrong": 1, "to_person": 2}
    assert all(r["values"] == r["accepted_right"] + r["accepted_wrong"] + r["to_person"] for r in rows)


def test_the_measurement_has_one_row_for_every_true_value():
    from pathlib import Path

    first, second = Recorded(Path("evals/answers.json")), second_reader()
    cases = dataset()[:4]
    report = score([(c, prepare(c, f, first, second)) for c, f in cases], first, second)
    want = [(c.id, f"{k}.{n}") for c, _ in cases for k, t in c.truth.items() for n in t]
    got = [(v["file"], v["field"]) for v in report["values"]]
    assert sorted(got) == sorted(want) and len(set(got)) == len(got)
    assert len(report["documents"]) == sum(len(f) for _, f in cases)


def test_a_wrong_value_is_shown_first_and_never_hidden():
    text = write([row("single", True, "z.z"), row("agreed", False)], [], "test", None, 8)
    assert "1 accepted and wrong" in text and text.index("a: b") < text.index("z: z")


def test_cost():
    assert rupees(3600, 1000, 8) == pytest.approx(8)  # one hour at one kilowatt is one unit
    papers = [{"kind": "invoice", "known": True, "seconds": 3600.0}]
    assert "Rs 8.0000" in write([row("agreed", True)], papers, "test", 1000, 8)
    assert "No cost is shown" in write([row("agreed", True)], papers, "test", None, 8)
