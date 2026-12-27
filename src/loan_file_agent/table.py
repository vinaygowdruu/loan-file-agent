"""Invoice lines -> rows with numbers. All code, no model. Follows a table onto the next page."""

import re
from dataclasses import asdict, dataclass
from typing import Any

from loan_file_agent.fields import well_formed
from loan_file_agent.reading import Doc, Word, lines, page_text

_HEAD = {  # scans often join two words: "Unitprice"
    "text": re.compile(r"^(description|particulars|goods|item|items|details|maal|saman|vastu)$", re.I),
    "hsn": re.compile(r"^(hsn|sac|hsn/sac)$", re.I),
    "qty": re.compile(r"^(qty|quantity|nos|nag|matra)\.?$", re.I),
    "rate": re.compile(r"^(?:unit)?(rate|price|bhav|dar)$", re.I),
    "amount": re.compile(r"^(?:line|taxable|net)?(amount|value|total|rakam)$", re.I),
    "other": re.compile(r"^(?:disc(?:ount)?|gst|tax)\.?\s*%?$", re.I),  # known, so its figures do not land in the text
}
_NUMBER = re.compile(r"^\d[\d,]*(?:\.\d+)?$")
_MEASURE = re.compile(
    r"^(?:nos?|pcs|pieces|units?|kgs?|gms?|mtrs?|ltrs?|sets?|box(?:es)?|pkts?|pairs?|dozen|bags?|rolls?)\.?$", re.I
)
_CARRIED = re.compile(r"\b(?:carried|brought) (?:forward|over)\b|\b[bc]/[fd]\b", re.I)


@dataclass
class Line:
    text: str
    qty: float
    rate: float
    amount: float
    page: int
    box: list[float]

    @property
    def right(self) -> bool:
        return abs(self.qty * self.rate - self.amount) <= 1


def _header(row: list[Word]) -> dict[str, tuple[float, float]] | None:
    """Column name -> left and right edge, when this row is the heading of the table."""
    found: dict[str, tuple[float, float]] = {}
    for w in row:
        for name, rx in _HEAD.items():
            if rx.match(w[0]) and (name not in found or name == "amount"):
                found[name] = (w[1], w[3])
                break
            if rx.match(w[0]) and w[1] - found[name][1] < 0.03:
                found[name] = (found[name][0], w[3])  # one heading in two languages: "Nag / Qty"
                break
    return found if {"text", "qty", "rate", "amount"} <= set(found) else None


def _value(printed: str) -> float | None:
    return float(printed.replace(",", "")) if _NUMBER.match(printed) and well_formed(printed) else None


def line_items(doc: Doc) -> tuple[list[Line], str]:
    """The rows of the invoice table, and the text of the document without them."""
    out: list[Line] = []
    rest: list[str] = []
    done = False
    for page in doc.pages:
        left_over: list[list[Word]] = []
        head: dict[str, tuple[float, float]] | None = None
        last_bottom = 0.0
        for row in lines(page.words):
            found = None if done else _header(row)
            if found:
                head, last_bottom = found, max(w[4] for w in row)
                continue
            printed = " ".join(w[0] for w in row)
            if head is None:
                left_over.append(row)
                continue
            left = head["text"][0]
            cells: dict[str, str] = {}
            words = []
            for i, w in enumerate(row):
                before, after = row[i - 1] if i else None, row[i + 1] if i + 1 < len(row) else None
                if _MEASURE.match(w[0]) and before and w[1] > head["text"][1] and _NUMBER.match(before[0]):
                    continue  # "44 Nos": the unit belongs to the number before it
                if after and _MEASURE.match(after[0]) and _NUMBER.match(w[0]) and after[1] - w[3] < 0.02:
                    w = (w[0], w[1], w[2], after[3], w[4])  # so the cell ends where the unit ends
                near = min((k for k in head if k != "text"), key=lambda k: abs(w[3] - head[k][1]))  # noqa: B023
                if _NUMBER.match(w[0]) and abs(w[3] - head[near][1]) < 0.03:
                    cells[near] = w[0]
                elif w[1] >= left - 0.01:
                    words.append(w[0])
            numbers = [_value(cells.get(k, "")) for k in ("qty", "rate", "amount")]
            top, bottom = min(w[2] for w in row), max(w[4] for w in row)
            if all(n is not None for n in numbers):
                box = [round(b, 4) for b in (row[0][1], top, row[-1][3], bottom)]
                out.append(Line(" ".join(words), *numbers, page.number, box))  # type: ignore[arg-type]
                last_bottom = bottom
            elif _CARRIED.search(printed):
                last_bottom = bottom
            elif not cells and out and abs(row[0][1] - left) < 0.01 and top - last_bottom < 0.01:
                out[-1].text += " " + printed  # a long description on two lines
                last_bottom = bottom
            else:
                head = None  # the totals start here, or the page ends
                done = "amount" in cells
                left_over.append(row)
        if left_over:
            rest.append(page_text(left_over))
    return out, "\n".join(rest)


def as_dicts(items: list[Line]) -> list[dict[str, Any]]:
    return [{**asdict(x), "right": x.right} for x in items]
