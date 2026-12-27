"""Accounts print two years side by side. This reads the latest year's column by position, without a model."""

import re
from dataclasses import dataclass, field

from loan_file_agent.reading import Doc, Word, lines

_YEAR = re.compile(r"(?<!\d)(20\d\d)(?:\s*[-/]\s*(?:20)?(\d\d))?(?!\d)")
_FIGURE = re.compile(r"^\(?-?(?:\d[\d,]*(?:\.\d+)?|\.\d+)\)?$")
_NIL = re.compile(r"^[-–—]+$")
_PREFIX = re.compile(r"^(?:\(?(?:[a-z]|[ivxl]{1,6}|\d{1,2}[a-z]?)[).]\s*|[ivx]{1,5}\s+|\d{1,2}\s+|[-–•]\s*)+", re.I)
_LABELS = {
    "sales": r"revenue from operations?\b|income from operations?\b|(?:net )?sales?\b|(?:net )?turnover\b|sale of (?:goods|products|services)",
    "net_profit": r"(?:net\s+)?\(?(?:profit|loss)\)?(?:\s*/\s*\(?(?:profit|loss)\)?)?\s*(?:after tax|for the (?:year|period))",
    "depreciation": r"depreciation\b",
    "interest": r"(?:finance|financial|financing) (?:costs?|charges|expenses?)\b|interest\b",
}
_NOT = re.compile(r"\bbefore\b|\bcomprehensive\b|\bgross\b|\bper share\b|\binterest (?:income|received|earned)\b", re.I)


@dataclass
class Row:
    label: str
    text: str
    figures: list[Word]  # one for each year, in the order printed; a dash means nothing


@dataclass
class Columns:
    latest: int  # which of the figures belongs to the latest year
    rows: list[Row] = field(default_factory=list)

    def figure(self, row: Row) -> Word | None:
        w = row.figures[self.latest]
        return None if _NIL.match(w[0]) else w


def _years(row: list[Word]) -> list[tuple[int, float]]:
    """(year, place) for every year in a heading. '2025-26' counts as 2026."""
    out: list[tuple[int, float]] = []
    for w in row:
        for m in _YEAR.finditer(w[0]):
            year = int(m.group(1)) + (1 if m.group(2) else 0)
            out.append((year, (w[1] + w[3]) / 2))
    return out


def read_columns(doc: Doc) -> Columns | None:
    """None unless one heading row names two or more different years, side by side."""
    for page in doc.pages:
        found: Columns | None = None
        rows = lines(page.words)
        for at, row in enumerate(rows):
            if found is None:
                years = _years(row)
                if len(years) == 1 and at + 1 < len(rows):  # "March, 2026" can stand a line above "2025"
                    both = sorted(years + _years(rows[at + 1]), key=lambda y: y[1])
                    if len(both) == 2 and abs(both[0][0] - both[1][0]) == 1:  # not a year inside a company number
                        years = both
                apart = all(b[1] - a[1] > 0.06 for a, b in zip(years, years[1:], strict=False))
                if len(years) >= 2 and len({y for y, _ in years}) == len(years) and apart and years[0][1] > 0.35:
                    found = Columns(max(range(len(years)), key=lambda i: years[i][0]))  # noqa: B023
                    count, places = len(years), [x for _, x in years]
                continue
            tail: list[Word] = []
            for w in reversed(row):
                if (_FIGURE.match(w[0]) or _NIL.match(w[0])) and w[1] > 0.35 and len(tail) < count:
                    tail.insert(0, w)
                else:
                    break
            under = all(abs((w[1] + w[3]) / 2 - x) < 0.09 for w, x in zip(tail, places, strict=False))
            if len(tail) == count and len(row) > count and under:
                text = " ".join(w[0] for w in row)
                label = " ".join(w[0] for w in row[: len(row) - count])
                found.rows.append(Row(_PREFIX.sub("", label), text, tail))
        if found and found.rows:
            return found
    return None


def read_accounts(doc: Doc, columns: Columns | None) -> dict[str, tuple[str | None, Row]]:
    """Field -> printed figure of the latest year (None for a dash), and its row. The first fitting row counts."""
    out: dict[str, tuple[str | None, Row]] = {}
    for row in columns.rows if columns else []:
        if _NOT.search(row.label):
            continue
        for name, rx in _LABELS.items():
            if name not in out and re.match(rx, row.label, re.I):
                w = columns.figure(row) if columns else None
                out[name] = (w[0] if w else None, row)
    return out
