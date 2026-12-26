"""Bank statement table -> transactions, then facts. All code, no model."""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from loan_file_agent.fields import day
from loan_file_agent.reading import Doc, lines

_AMOUNT = re.compile(r"^-?[\d,]+\.\d{2}$")
_START = re.compile(r"^(\d{2}[/-]\d{2}[/-]\d{4}|\d{2}-[A-Za-z]{3}-\d{4}|\d{2}/\d{2}/\d{2})$")
_DEBIT = re.compile(r"^(debit|withdrawals?|paid-?out)$", re.I)
_CREDIT = re.compile(r"^(credit|deposits?|paid-?in)$", re.I)
_RETURN = re.compile(r"\b(rtn|return(ed)?|bounce[d]?|dishonou?r\w*)\b", re.I)
_CHARGE = re.compile(r"\b(chg|chgs|charges?|fee)\b", re.I)
_NOT_SALES = re.compile(r"\b(self|own a/c|loan disb\w*|disbursement|reversal|interest credit|int\.? ?cr)\b", re.I)
_EMI = re.compile(r"\b(emi|loan|nach dr|ach d|ecs dr)\b", re.I)


@dataclass
class Txn:
    on: date
    text: str
    debit: float
    credit: float
    balance: float
    page: int
    box: list[float]


def transactions(doc: Doc) -> list[Txn]:
    out: list[Txn] = []
    debit_x = credit_x = None
    for page in doc.pages:
        for row in lines(page.words):
            for w in row:
                if _DEBIT.match(w[0]):
                    debit_x = w[3]
                elif _CREDIT.match(w[0]):
                    credit_x = w[3]
            if not _START.match(row[0][0]):
                continue
            on = day(row[0][0])
            amounts = [w for w in row[1:] if _AMOUNT.match(w[0])]
            if on is None or len(amounts) < 2:
                continue
            amount, balance = amounts[-2], amounts[-1]
            value = float(amount[0].replace(",", ""))
            side = next((w[0].lower() for w in row if w[1] > amount[1] and w[0].lower() in ("dr", "cr")), None)
            if side is None:
                if debit_x is None or credit_x is None:
                    continue
                side = "dr" if abs(amount[3] - debit_x) < abs(amount[3] - credit_x) else "cr"
            text = " ".join(w[0] for w in row[1:] if w[1] < amount[1])
            box = [row[0][1], min(w[2] for w in row), row[-1][3], max(w[4] for w in row)]
            out.append(
                Txn(
                    on,
                    text,
                    value if side == "dr" else 0.0,
                    value if side == "cr" else 0.0,
                    float(balance[0].replace(",", "")),
                    page.number,
                    [round(b, 4) for b in box],
                )
            )
    if len(out) > 1 and out[0].on > out[-1].on:
        out.reverse()  # some banks print the newest first
    return out


def facts(txns: list[Txn]) -> dict[str, object]:
    """Everything the credit checks need from the statement."""
    breaks = []
    for before, now in zip(txns, txns[1:], strict=False):
        expected = before.balance + now.credit - now.debit
        if abs(expected - now.balance) > 0.05:
            breaks.append(
                {
                    "date": now.on.isoformat(),
                    "text": now.text,
                    "off_by": round(now.balance - expected, 2),
                    "page": now.page,
                    "box": now.box,
                }
            )
    returns = [t for t in txns if t.debit and _RETURN.search(t.text) and _CHARGE.search(t.text)]
    sales = [t for t in txns if t.credit and not _NOT_SALES.search(t.text) and not _RETURN.search(t.text)]
    groups: dict[float, set[tuple[int, int]]] = defaultdict(set)
    where: dict[float, Txn] = {}
    for t in txns:
        if t.debit and _EMI.search(t.text) and not _RETURN.search(t.text):
            groups[t.debit].add((t.on.year, t.on.month))
            where.setdefault(t.debit, t)
    emis = [a for a, months in groups.items() if len(months) >= 3]
    return {
        "count": len(txns),
        "sales_credits": round(sum(t.credit for t in sales), 2),
        "ignored_credits": round(sum(t.credit for t in txns if t.credit) - sum(t.credit for t in sales), 2),
        "returns": [{"date": t.on.isoformat(), "text": t.text, "page": t.page, "box": t.box} for t in returns],
        "emi_seen": round(sum(emis), 2),
        "emi_rows": [{"text": where[a].text, "amount": a, "page": where[a].page, "box": where[a].box} for a in emis],
        "breaks": breaks,
    }
