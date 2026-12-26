"""When may a value be used without a person? Only with proof, and the proof depends on the value.

ordinary   two different readers agree
sum        two readers agree, and the sum printed on the page is right
sensitive  known layout: patterns and model agree. New layout: always a person,
           because one added line on the page can fool every model at once
"""

import re
from typing import Any

from loan_file_agent.fields import FIELDS, inr, money, page_unit, plain_name, same, well_formed
from loan_file_agent.reading import Doc, find

SENSITIVE = {
    "financials": ("sales", "net_profit", "depreciation", "interest"),
    "credit_report": ("score", "active_emi", "overdue"),
}
SUMS = {"gst_summary": ("turnover",)}
# Papers made by a lender, bank or bureau. The name at the top is theirs, not the customer's.
ISSUED = ("application", "bank_statement", "credit_report")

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


def level(kind: str, name: str) -> str:
    if name in SENSITIVE.get(kind, ()):
        return "sensitive"
    return "sum" if name in SUMS.get(kind, ()) else "ordinary"


def known_layout(kind: str, by_pattern: dict[str, str | None]) -> bool:
    """The patterns know a layout when they read all of it, or all but one value."""
    return sum(v is not None for v in by_pattern.values()) >= len(FIELDS[kind]) - 1


def tidy_name(printed: str | None) -> str | None:
    """'M/s Kaveri Traders | A/c XXXX5502' -> 'Kaveri Traders'."""
    if printed is None:
        return None
    s = re.split(r"\s*\|\s*|,?\s+(?:A/c|account)\b", printed, maxsplit=1, flags=re.I)[0]
    return re.sub(r"^\s*M\s*/\s*s\.?\s+", "", s, flags=re.I).strip() or None


def is_issuer(kind: str, doc: Doc, name: str) -> bool:
    top = next((x for x in doc.text.split("\n") if x.strip()), "")
    return kind in ISSUED and bool(plain_name(name)) and plain_name(name) == plain_name(top)


def rivals(doc: Doc, name: str, value: object) -> list[dict[str, Any]]:
    """Other lines that announce the same sensitive value but print a different one."""
    unit, out = page_unit(doc.text), []
    for about in re.finditer(_ABOUT[name], doc.text, re.I):
        rest = doc.text[about.end() :]
        line, _, after = rest.partition("\n")
        line = re.sub(r"\(?\b\d+ to \d+\b\)?", "", line)  # "300 to 900" is a scale, not a score
        found = re.search(_NUMBER, line) or (re.match(rf"\W*{_NUMBER}", after) if len(line) < 12 else None)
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


def sum_on_page(doc: Doc, value: float) -> str | None:
    """'1,00,000 + 18,000 = 1,18,000' when value is the part before tax. None when no such sum is printed."""
    unit = page_unit(doc.text)
    # Whole printed numbers only: digits inside a GSTIN or a date are not amounts.
    seen = {money(m, unit) for m in re.findall(rf"(?<![\w/.,-]){_NUMBER}(?![\w])", doc.text) if well_formed(m)}
    amounts = sorted(a for a in seen if a)
    for tax in amounts:
        if value / 100 <= tax <= value / 2:  # a tax, not a stray small number
            total = next((a for a in amounts if abs(a - value - tax) <= 1), None)
            if total:
                return f"{inr(value)} + {inr(tax)} = {inr(total)}"
    return None


def judge(kind: str, doc: Doc, name: str, field: dict[str, Any], known: bool) -> dict[str, Any]:
    """Add the level, the proof or the reason a person is needed. May lower a status, never raise it."""
    f = {**field, "level": level(kind, name), "proof": None, "why": None}
    if f["status"] == "missing":
        f["why"] = "A reader gave a value that is not in the document" if f["invented"] else "Not found"
        return f
    if f["level"] == "sensitive" and f["status"] in ("agreed", "single"):
        others = rivals(doc, name, f["value"])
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
    if f["level"] == "sensitive" and not known:
        f |= {"status": "unproven", "why": "Readers agree, but an added line could fool them all. Look at the page"}
    elif f["level"] == "sum":
        shown = sum_on_page(doc, f["value"])
        if shown:
            f["proof"] = f"Two readers agree, and {shown} on the page"
        else:
            f |= {"status": "unproven", "why": "Readers agree, but no sum on the page proves it"}
    else:
        f["proof"] = "Patterns and model agree" if known else "Two models agree"
    return f


def prove_across(docs: dict[str, dict[str, Any]]) -> None:
    """The active EMI is proven when the credit report, the application and the bank statement show the same one."""
    f = docs.get("credit_report", {}).get("fields", {}).get("active_emi")
    declared = docs.get("application", {}).get("fields", {}).get("declared_emi", {})
    paid = (docs.get("bank_statement", {}).get("statement") or {}).get("emi_seen")
    if not f or f["status"] != "unproven" or declared.get("status") != "agreed" or not paid:
        return
    if same("money", f["value"], declared["value"]) and same("money", f["value"], paid):
        f |= {"status": "agreed", "why": None, "proof": "Credit report, application and bank statement agree"}
