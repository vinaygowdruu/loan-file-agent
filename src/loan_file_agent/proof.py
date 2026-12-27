"""When may a value be used without a person? Only with proof, and the proof depends on the value.

ordinary   two different readers agree
sum        two readers agree, and the sum printed on the page is right
sensitive  known layout: patterns and model agree. New layout: always a person,
           because one added line on the page can fool every model at once
"""

import re
from typing import Any

from loan_file_agent.columns import Columns
from loan_file_agent.fields import FIELDS, currencies, inr, money, page_unit, plain_name, same, well_formed
from loan_file_agent.reading import Doc, Word, find, lines

SENSITIVE = {
    "financials": ("sales", "net_profit", "depreciation", "interest"),
    "credit_report": ("score", "active_emi", "overdue"),
}
SUMS = {"gst_summary": ("turnover",), "invoice": ("subtotal", "tax", "total")}
# Papers made by a lender, bank or bureau. The name at the top is theirs, not the customer's.
ISSUED = ("application", "bank_statement", "credit_report")

# From evals/scans.py: good scans score 0.956 or more with at most 0.036 unread.
POOR = 0.94  # OCR is less sure than this
UNREAD = 0.05  # more print than this was skipped
DPI = 120  # a scan with fewer dots than this loses commas and letters while OCR stays sure
_NUMBER = r"(?:Rs\.?\s*)?\(?-?\d[\d,]*(?:\.\d+)?\)?(?:\s*(?:lakh|crore)s?)?"
# Words that announce a sensitive value. Used only to find rivals, never to accept a value.
_ABOUT = {
    "sales": r"\b(?:sales|turnover|revenue)\b",
    "net_profit": r"\bprofit\b|\bkept\b",
    "depreciation": r"\bdepreciation\b",
    "interest": r"\binterest\b|\bfinance costs?\b",
    "score": r"\bscore\b|\brating\b",
    "active_emi": r"\bemis?\b|\binstalments?\b",
    "overdue": r"\boverdue\b|\bpast (?:its )?due\b",
}


# Lines that use the same words for something else.
_OTHER = re.compile(r"\bbefore\b|\bcomprehensive\b|\bgross\b|\breclassified\b|\bper share\b|\bdefined benefit\b", re.I)


def level(kind: str, name: str) -> str:
    if name in SENSITIVE.get(kind, ()):
        return "sensitive"
    return "sum" if name in SUMS.get(kind, ()) else "ordinary"


def known_layout(kind: str, by_pattern: dict[str, str | None]) -> bool:
    """The patterns know a layout when they read all of it, or all but one value."""
    return sum(v is not None for v in by_pattern.values()) >= len(by_pattern) - 1


def tidy_name(printed: str | None) -> str | None:
    """'M/s Kaveri Traders | A/c XXXX5502' -> 'Kaveri Traders'."""
    if printed is None:
        return None
    s = re.split(r"\s*\|\s*|,?\s+(?:A/c|account)\b", printed, maxsplit=1, flags=re.I)[0]
    return re.sub(r"^\s*M\s*/\s*s\.?\s+", "", s, flags=re.I).strip() or None


def is_issuer(kind: str, doc: Doc, name: str) -> bool:
    top = next((x for x in doc.text.split("\n") if x.strip()), "")
    return kind in ISSUED and bool(plain_name(name)) and plain_name(name) == plain_name(top)


_AUDITOR = re.compile(r"\bchartered accountants?\b|\bstatutory auditors?\b|\bfirm (?:reg|registration)\b|\bFRN\b", re.I)


def _places(row: list[Word], want: str) -> list[tuple[float, float]]:
    """Left and right edge of every place in this line that prints the name."""
    out = []
    for start in range(len(row)):
        got = ""
        for w in row[start:]:
            got = plain_name(got + w[0])
            if got == want:
                out.append((row[start][1], w[3]))
                break
            if len(got) > len(want) + 12:
                break
    return out


def signs_as_auditor(doc: Doc, name: str) -> bool:
    """The auditor signs the accounts: 'For A B & Associates', and below it 'Chartered Accountants'.
    True when the name is printed only there. The directors sign beside the auditor, so only the same column counts."""
    want, seen = plain_name(name), 0
    for page in doc.pages if want else []:
        rows = lines(page.words)
        for i, row in enumerate(rows):
            for left, right in _places(row, want):
                seen += 1  # "For" stands before the name, so the next lines start a little to the left
                after = [w[0] for w in row if right <= w[1] < right + 0.25]
                below = [w[0] for r in rows[i + 1 : i + 3] for w in r if w[1] < right and w[3] > left - 0.06]
                if not (_AUDITOR.search(" ".join(after)) or _AUDITOR.search(" ".join(below))):
                    return False
    return seen > 0


def _goes_on(a: Word, b: Word) -> bool:
    """Do two neighbouring words look like parts of one name? 'Trial' 'Wholesale' yes, 'by' 'Kaveri' no."""
    return b[1] - a[3] < 0.012 and a[0][-1].isalnum() and a[0][0].isupper() and b[0][0].isupper()


def broken_name(doc: Doc, printed: str) -> str | None:
    """Two models can make the same cut: join two columns into one name, or keep half of a name."""
    want = plain_name(printed)
    trouble = None
    for page in doc.pages:
        rows = lines(page.words)
        for r, row in enumerate(rows):
            for start in range(len(row)):
                got = ""
                for end in range(start, len(row)):
                    got += row[end][0]
                    if len(plain_name(got)) > len(want) + 12:
                        break
                    if plain_name(got) != want or (end + 1 < len(row) and plain_name(got + row[end + 1][0]) == want):
                        continue
                    part = row[start : end + 1]
                    if any(b[1] - a[3] > 0.03 for a, b in zip(part, part[1:], strict=False)):
                        trouble = "Readers agree, but this joins words from two columns"
                    elif start and _goes_on(row[start - 1], part[0]) and row[start - 1][0].lower() != "m/s":
                        trouble = "Readers agree, but the name seems to start earlier"
                    elif end + 1 < len(row) and _goes_on(part[-1], row[end + 1]):
                        trouble = "Readers agree, but the name seems to go on"
                    elif r and _continues(rows[r - 1], row, start):
                        trouble = "Readers agree, but the name seems to start on the line above"
                    elif start == 0 and r and _wraps(rows[r - 1], row):
                        trouble = "Readers agree, but the name seems to start on the line above"
                    else:
                        return None  # printed whole at least once
    return trouble


_NOT_IN_ID = re.compile(
    r",\s*\w|\d\W*(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?"
    r"|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\W*20\d\d(?!\d)|(?<!\d)\d{1,2}([/.-])\d{1,2}\1\d{4}(?![\d-])",
    re.I,
)


def joined_id(printed: str) -> bool:
    """'SB/26-27/7221,18Nov2026': a scan closed the gap between the number and the date beside it."""
    return bool(_NOT_IN_ID.search(printed))


_NOT_NAME = re.compile(
    r"\b(?:name|holder|borrower|applicant|sellers?|buyer|customer|supplier|client|firm|entity|taxpayer|bill(?:ed)?|sold|ship(?:ped)?"
    r"|from|to|for|dear|statement|report|account|invoice|summary|profit|loss|application|original|copy|bank|bureau|date|year)\b",
    re.I,
)


def _continues(above: list[Word], row: list[Word], start: int) -> bool:
    """'Bombay Metrics' over 'Supply Chain Limited': same place, same size, close together, and no label."""
    first = row[start]
    if start and first[1] - row[start - 1][3] < 0.03:
        return False
    over = [w for w in above if first[1] - 0.004 <= w[1] < first[1] + 0.35]
    piece = over[:1]
    for w in over[1:]:
        if w[1] - piece[-1][3] > 0.03:
            break
        piece.append(w)
    if not piece or abs(piece[0][1] - first[1]) > 0.004 or len(piece) > 4:
        return False
    high, tall = piece[0][4] - piece[0][2], first[4] - first[2]
    text = " ".join(w[0] for w in piece)
    return (
        abs(high - tall) < 0.08 * tall
        and first[2] - piece[0][4] < 0.8 * tall
        and all(w[0][0].isupper() or w[0] in "&-" for w in piece)
        and not re.search(r"\d|:$", text)
        and not _NOT_NAME.search(text)
    )


def _wraps(above: list[Word], row: list[Word]) -> bool:
    """A sentence that runs to the right edge and ends in a capital word goes on below."""
    last = above[-1]
    return last[3] > 0.75 and row[0][1] < 0.15 and last[0][0].isupper() and last[0][-1].isalnum() and len(above) > 5


def rivals(doc: Doc, name: str, value: object, columns: Columns | None = None) -> list[dict[str, Any]]:
    """Other lines that announce the same sensitive value but print a different one."""
    unit, out = page_unit(doc.text), []
    this_year = {r.text: columns.figure(r) for r in columns.rows} if columns else {}
    for about in re.finditer(_ABOUT[name], doc.text, re.I):
        rest = doc.text[about.end() :]
        line, _, after = rest.partition("\n")
        whole = doc.text[doc.text.rfind("\n", 0, about.start()) + 1 : about.end()] + line
        if name == "net_profit" and _OTHER.search(whole):
            continue
        if name != "score" and re.search(r"\b(?:ended|ending|as at|as on)\b", whole, re.I) and whole not in this_year:
            continue  # a title: "for the year ended 31 March 2026"
        if whole in this_year and name == "sales" and re.match(r"\W*(?:[ivx]+\b\W*)?total\b", whole, re.I):
            continue  # "Total revenue" also counts other income
        if whole in this_year:  # a row with two years: last year's figure is not a rival
            figure = this_year[whole]
            line, after = (figure[0] if figure else ""), ""
        line = re.sub(r"\(?\b\d+ ?(?:to|-) ?\d+\b\)?|\bout of \d+", "", line)  # "300 to 900" is a scale, not a score
        ahead = re.search(r"\d", whole[: len(whole) - len(line)])  # the value stands before its label
        found = re.search(_NUMBER, line) or (
            re.match(rf"\W*{_NUMBER}", after) if len(line) < 12 and not ahead else None
        )
        if not found or not well_formed(found.group()):
            continue
        printed = found.group().strip()
        other = money(printed, 1 if name == "score" else unit)
        if other is None or same("money", other, value) or any(same("money", other, o["value"]) for o in out):
            continue
        where = find(doc, printed)
        if where:
            out.append({"reader": "another line", "printed": printed, "value": other, **where})
    return out


def printed_amounts(doc: Doc) -> list[float]:
    """Whole printed numbers only: digits inside a GSTIN or a date are not amounts."""
    unit = page_unit(doc.text)
    seen = {money(m, unit) for m in re.findall(rf"(?<![\w/.,-]){_NUMBER}(?![\w])", doc.text) if well_formed(m)}
    return sorted(a for a in seen if a)


def sum_on_page(doc: Doc, value: float) -> str | None:
    """'1,00,000 + 18,000 = 1,18,000' when value is the part before tax. None when no such sum is printed."""
    amounts = printed_amounts(doc)
    for tax in amounts:
        if value / 100 <= tax <= value / 2:  # a tax, not a stray small number
            total = next((a for a in amounts if abs(a - value - tax) <= 1), None)
            if total:
                return f"{inr(value)} + {inr(tax)} = {inr(total)}"
    return None


def judge(
    kind: str, doc: Doc, name: str, field: dict[str, Any], known: bool, columns: Columns | None = None
) -> dict[str, Any]:
    """Add the level, the proof or the reason a person is needed. May lower a status, never raise it."""
    f = {**field, "level": level(kind, name), "proof": None, "why": None}
    if f["status"] == "missing":
        f["why"] = "A reader gave a value that is not in the document" if f["invented"] else "Not found"
        return f
    by_column = next((o for o in f["options"] if o["reader"] == "column"), None)
    apart = f["status"] == "conflict" or (by_column and not same("money", f["value"], by_column["value"]))
    if by_column and apart and not known:
        # Code read the column of the latest year. Still for a person, but with a proposal instead of an empty box.
        others = " or ".join(dict.fromkeys(o["printed"] for o in f["options"] if o is not by_column))
        proposal = {k: by_column.get(k) for k in ("value", "printed", "page", "box")}
        seen = rivals(doc, name, by_column["value"], columns)
        if not seen:
            why = f"Read from the column of the latest year. A model says {others}"
            return f | proposal | {"status": "unproven", "why": why}
    if f["level"] == "sensitive" and f["status"] in ("agreed", "single"):
        others = rivals(doc, name, f["value"], columns)
        if others:
            f["options"] = [*f["options"], *others]
            f |= {"status": "conflict", "value": None, "printed": None}
            f["why"] = "The page shows different values: " + " or ".join(
                dict.fromkeys(o["printed"] for o in f["options"])
            )
            return f
    if f["status"] == "conflict":
        f["why"] = "Readers disagree: " + " or ".join(dict.fromkeys(o["printed"] for o in f["options"]))
        return f
    if f["status"] == "single":
        f["why"] = "Only one reader found this"
        return f
    poor = poor_scan(doc, f["page"])
    if poor:
        f |= {"status": "unproven", "why": poor}
    elif FIELDS[kind][name][0] == "text" and (cut := broken_name(doc, f["printed"])):
        f |= {"status": "unproven", "why": cut}
    elif FIELDS[kind][name][0] == "id" and joined_id(f["printed"]):
        f |= {"status": "unproven", "why": "Readers agree, but this looks like two values joined together"}
    elif f["level"] == "sensitive" and not known:
        f |= {"status": "unproven", "why": "Readers agree, but an added line could fool them all. Look at the page"}
    elif kind == "invoice" and f["level"] == "sum":
        f |= {"status": "unproven", "why": NOT_PROVEN}  # prove_invoice needs all three amounts
    elif f["level"] == "sum":
        shown = sum_on_page(doc, f["value"])
        if shown:
            f["proof"] = f"Two readers agree, and {shown} on the page"
        else:
            f |= {"status": "unproven", "why": "Readers agree, but no sum on the page proves it"}
    else:
        f["proof"] = "Patterns and model agree" if known else "Two models agree"
    return f


NOT_PROVEN = "Readers agree, but subtotal and tax do not add up to the total on this page"


def poor_scan(doc: Doc, number: int | None) -> str | None:
    """Why the values of this page must all be compared by a person. None when the page is good enough."""
    page = next((p for p in doc.pages if p.number == number), None)
    if page and page.unread > UNREAD:
        return f"About {page.unread:.0%} of the print on this scan could not be read, so compare every value on it"
    if page and 0 < page.dpi < DPI:
        return f"This scan has only {page.dpi} dots per inch, so compare every value on it"
    if page and page.quality < POOR:
        return "This page is a poor scan, so compare every value on it"
    return None


def judge_currency(doc: Doc) -> dict[str, Any]:
    found = currencies(doc.text)
    f: dict[str, Any] = {"status": "missing", "value": None, "printed": None, "page": 1, "box": None, "options": [], "invented": False, "level": "ordinary", "proof": None, "why": None}  # fmt: skip
    if len(found) == 1:
        f |= {"status": "agreed", "value": found[0], "printed": found[0]}
        poor = poor_scan(doc, 1)
        return f | ({"status": "unproven", "why": poor} if poor else {"proof": "The only currency named on the page"})
    f["why"] = "More than one currency is named: " + ", ".join(found) if found else "No currency is named on the page"
    return f


def prove_invoice(doc: Doc, fields: dict[str, dict[str, Any]]) -> None:
    """Subtotal + tax = total, all printed. The tax may be one amount or two equal halves (CGST and SGST)."""
    sub, tax, total = (fields[k] for k in ("subtotal", "tax", "total"))
    if sub["value"] is None or total["value"] is None or sub["why"] != NOT_PROVEN or total["why"] != NOT_PROVEN:
        return
    seen = printed_amounts(doc)
    need = round(total["value"] - sub["value"], 2)
    if not sub["value"] / 1000 <= need <= sub["value"] / 2:
        return
    if any(abs(a - need) <= 1 for a in seen):
        parts, say = [next(a for a in seen if abs(a - need) <= 1)], "tax"
    elif any(abs(2 * a - need) <= 1 for a in seen):
        half = next(a for a in seen if abs(2 * a - need) <= 1)
        parts, say = [half, half], "CGST and SGST"
    else:
        return
    if tax["value"] is not None and abs(tax["value"] - sum(parts)) > 1 and abs(tax["value"] - parts[0]) > 1:
        return
    proof = (
        f"The page adds up: {paise(sub['value'])} + {' + '.join(map(paise, parts))} ({say}) = {paise(total['value'])}"
    )
    for f in (sub, total):
        f |= {"status": "agreed", "why": None, "proof": "Two readers agree. " + proof}
    where = find(doc, f"{parts[0]:.2f}") or {}
    tax |= {"status": "agreed", "why": None, "proof": proof, "value": round(sum(parts), 2), "printed": f"{sum(parts):.2f}", "page": where.get("page"), "box": where.get("box")}  # fmt: skip


def paise(value: float) -> str:
    whole, part = divmod(round(value * 100), 100)
    return f"{inr(whole)}.{part:02d}"


def nothing_printed(kind: str, name: str, options: list[dict[str, Any]]) -> dict[str, Any]:
    return {"status": "missing", "value": None, "printed": None, "page": 1, "box": None, "options": options, "invented": False, "level": level(kind, name), "proof": None, "why": "The page prints a dash for this year"}  # fmt: skip


def prove_names(docs: dict[str, dict[str, Any]]) -> None:
    """A letter from an adviser has the adviser's name at the top. So a name needs a second document that shows it."""
    names = {k: d["fields"]["business_name"] for k, d in docs.items() if "business_name" in d.get("fields", {})}
    for key, f in names.items():
        others = [x["value"] for k, o in names.items() if k != key for x in o.get("options") or [o] if x["value"]]
        if f["status"] == "agreed" and not any(same("text", f["value"], o) for o in others):
            f |= {"status": "unproven", "proof": None, "why": "No other document in this file shows this name"}


def prove_across(docs: dict[str, dict[str, Any]]) -> None:
    """The active EMI is proven when the credit report, the application and the bank statement show the same one."""
    f = docs.get("credit_report", {}).get("fields", {}).get("active_emi")
    declared = docs.get("application", {}).get("fields", {}).get("declared_emi", {})
    paid = (docs.get("bank_statement", {}).get("statement") or {}).get("emi_seen")
    if not f or f["status"] != "unproven" or declared.get("status") != "agreed" or not paid:
        return
    if same("money", f["value"], declared["value"]) and same("money", f["value"], paid):
        f |= {"status": "agreed", "why": None, "proof": "Credit report, application and bank statement agree"}
