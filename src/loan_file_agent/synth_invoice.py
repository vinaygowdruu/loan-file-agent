"""Makes synthetic GST invoices with known answers. Layouts A and B are known to the patterns, C and D are not."""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from loan_file_agent.fields import inr
from loan_file_agent.synth import H, Sheet, scan

KINDS = ("clean", "long", "wrong_total", "lines_off", "foreign", "scan")
_GOODS = (
    "Corrugated box 12 inch", "Steel bracket heavy duty", "Cotton fabric roll", "Packing tape brown", "Printed label sheet",
    "Machine oil 5 litre", "Copper wire bundle", "Wooden pallet standard", "Plastic crate stackable", "Safety gloves pair",
)  # fmt: skip
_EXTRA = "with printed logo as per approved sample"
_BUYERS = ("Demo Retail Mart", "Sample Exports Pvt Ltd", "Trial Wholesale LLP", "Example Stores")


@dataclass
class Invoice:
    id: str
    layout: str
    kind: str
    truth: dict[str, Any]
    lines: list[dict[str, Any]] = field(default_factory=list)


def _amt(x: float) -> str:
    paise = round(abs(x) * 100)
    return f"{inr(paise // 100)[3:]}.{paise % 100:02d}"


def make_invoice(
    n: int, layout: str, kind: str = "clean", seller: tuple[str, str] = ("Kaveri Traders Pvt Ltd", "29ABCDE1234F1Z5"), number: str | None = None
) -> tuple[Invoice, bytes]:  # fmt: skip
    r = random.Random(f"invoice-{n}-{layout}-{kind}")  # noqa: S311 - test data
    lines = []
    for _ in range(r.randrange(52, 60) if kind == "long" else r.randrange(3, 9)):
        qty, rate = r.randrange(2, 90), r.randrange(4000, 90000) / 100
        text = r.choice(_GOODS)
        if r.random() < 0.25:
            text += " " + _EXTRA
        lines.append({"text": text, "qty": qty, "rate": rate, "amount": round(qty * rate, 2)})
    subtotal = round(sum(x["amount"] for x in lines), 2)
    if kind == "lines_off":
        subtotal = round(subtotal + 5000, 2)
    half = round(subtotal * 0.09, 2)
    total = round(subtotal + 2 * half + (9000 if kind == "wrong_total" else 0), 2)
    letters = "".join(r.choice("ABCDEFGHJKLMNPQRSTUVWXYZ") for _ in range(5))
    truth = {
        "seller": seller[0],
        "seller_gstin": seller[1],
        "buyer": r.choice(_BUYERS),
        "buyer_gstin": f"27{letters}{r.randrange(1000, 9999)}K1Z{r.randrange(1, 9)}",
        "invoice_number": number or f"{r.choice(['INV', 'KT', 'SB'])}/26-27/{r.randrange(100, 9999)}",
        "invoice_date": (date(2026, 10, 1) + timedelta(r.randrange(0, 60))).isoformat(),
        "currency": "USD" if kind == "foreign" else "INR",
        "subtotal": subtotal,
        "tax": round(2 * half, 2),
        "total": total,
    }
    inv = Invoice(f"IN-{layout}-{kind}", layout, kind, truth, lines)
    data = _draw(inv, half)
    return inv, scan(data, n) if kind == "scan" else data


def _draw(inv: Invoice, half: float) -> bytes:
    t, L = inv.truth, inv.layout
    usd = t["currency"] == "USD"
    m = lambda x: ("USD " if usd else "Rs. ") + _amt(x)  # noqa: E731
    day = date.fromisoformat(t["invoice_date"])
    title = {"A": "Tax Invoice", "B": "GST Invoice", "C": "TAX INVOICE", "D": "Sales Invoice"}[L]
    s = Sheet(title, {"A": t["seller"], "B": t["seller"], "C": "Original for recipient", "D": t["seller"]}[L], L)
    if L == "A":
        s.rows([
            ("Seller", t["seller"]), ("Seller GSTIN", t["seller_gstin"]), ("Buyer", t["buyer"]), ("Buyer GSTIN", t["buyer_gstin"]),
            ("Invoice number", t["invoice_number"]), ("Invoice date", day.strftime("%d/%m/%Y")),
        ])  # fmt: skip
        cols, x = ("No", "Description", "HSN", "Qty", "Rate", "Amount"), (50, 80, 330, 385, 455, 545)
        totals = [("Subtotal", m(t["subtotal"])), ("GST 18%", m(t["tax"])), ("Total payable", m(t["total"]))]
    elif L == "B":
        s.rows([
            ("Supplier name", t["seller"]), ("Supplier GSTIN", t["seller_gstin"]), ("Customer name", t["buyer"]),
            ("Customer GSTIN", t["buyer_gstin"]), ("Invoice No.", t["invoice_number"]), ("Date of invoice", day.strftime("%d-%b-%Y")),
        ])  # fmt: skip
        s.y -= 12
        cols, x = ("Sl", "Particulars", "HSN", "Quantity", "Unit price", "Line total"), (50, 80, 330, 385, 455, 545)
        totals = [("Taxable amount", m(t["subtotal"])), ("CGST 9%", m(half)), ("SGST 9%", m(half)), ("Grand total", m(t["total"]))]  # fmt: skip
    elif L == "C":
        top = s.y
        for text in ("Sold by", t["seller"], f"GST regn {t['seller_gstin']}"):
            s.put(50, text, 9.5)
            s.y -= 14
        s.y = top
        for text in ("Shipped and billed to", t["buyer"], f"GST regn {t['buyer_gstin']}"):
            s.put(310, text, 9.5)
            s.y -= 14
        s.y -= 6
        s.put(50, f"Ref {t['invoice_number']} dated {day.strftime('%d-%m-%Y')}. All figures in {'US dollars (USD)' if usd else 'Indian rupees (INR)'}.", 9.5)  # fmt: skip
        s.y -= 22
        m = _amt
        cols, x = ("#", "Goods", "Nos", "Price", "Taxable value", ""), (50, 75, 350, 440, 545, 0)
        totals = [("Value before tax", m(t["subtotal"])), ("Central tax @ 9%", m(half)), ("State tax @ 9%", m(half)), ("Amount due", m(t["total"]))]  # fmt: skip
    else:
        s.para(
            f"Bill {t['invoice_number']} of {day.strftime('%d %B %Y')}, raised by {t['seller']} (GSTIN {t['seller_gstin']}) "
            f"on {t['buyer']} (GSTIN {t['buyer_gstin']}).", 10.5,
        )  # fmt: skip
        cols, x = ("Item", "Quantity", "Rate", "Value", "", ""), (50, 330, 430, 545, 0, 0)
        totals = [("Goods total", m(t["subtotal"])), ("Add GST at 18%", m(t["tax"])), ("Please pay", m(t["total"]))]

    def head() -> None:
        for i, c in enumerate(cols):
            if c:
                s.put(x[i], c, 9, bold=True, right=c not in ("No", "Sl", "#", "Description", "Particulars", "Goods", "Item"))  # fmt: skip
        s.y -= 15

    head()
    where = {"A": 1, "B": 1, "C": 1, "D": 0}[L]
    for i, line in enumerate(inv.lines, 1):
        if s.y < 75:
            s.c.showPage()
            s.y = H - 55
            head()
        if where:
            s.put(50, str(i), 8.5)
        text, extra = line["text"], ""
        if text.endswith(_EXTRA):
            text, extra = text[: -len(_EXTRA)].strip(), _EXTRA
        s.put(x[where], text, 8.5)
        n = where + 1
        if L in "AB":
            s.put(x[n], "4819", 8.5, right=True)
            n += 1
        for value in (str(line["qty"]), _amt(line["rate"]), _amt(line["amount"])):
            s.put(x[n], value, 8.5, right=True)
            n += 1
        s.y -= 11
        if extra:
            s.put(x[where], extra, 8.5)
            s.y -= 11
        s.y -= 3
    if s.y < 140:
        s.c.showPage()
        s.y = H - 60
    s.y -= 10
    for label, value in totals:
        s.put(330, label, 9.5)
        s.put(545, value, 9.5, right=True)
        s.y -= 16
    return s.done()


def practice() -> list[tuple[Invoice, bytes]]:
    return [make_invoice(i * 10 + j, layout, kind) for i, layout in enumerate("ABCD") for j, kind in enumerate(KINDS)]
