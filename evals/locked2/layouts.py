"""The second locked set: layouts I to L, written after the Git tag v2-frozen-2.

I  dotted lines between label and value, dates like Dec 18, 2026, a two-sided profit and loss account
J  coloured heading, three years side by side, profit and loss in thousands
K  Hinglish labels with the English word after a slash, loan amounts in lakh
L  dense: several labels and values on one line, small print, one amount column with D or C
"""

from __future__ import annotations

import io
import random
from datetime import date
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from evals.locked.layouts import _fonts
from loan_file_agent.fields import inr
from loan_file_agent.synth import Case, make_case, scan
from loan_file_agent.synth_invoice import Invoice, make_invoice

W, H = A4
FILES = (
    (401, "clean", "I", ()),
    (402, "bounces", "I", ("application",)),
    (403, "low_score", "J", ()),
    (404, "undeclared_loan", "J", ("gst_summary",)),
    (405, "overdue", "K", ()),
    (406, "name_mismatch", "K", ("credit_report",)),
    (407, "clean", "L", ()),
    (408, "edited_statement", "L", ("gst_summary",)),
)
INVOICES = ("clean", "long", "wrong_total", "foreign", "scan")


class Sheet2:
    def __init__(self, L: str) -> None:
        self.buf, self.L, self.y = io.BytesIO(), L, H - 48.0
        self.c = Canvas(self.buf, pagesize=A4, invariant=1)
        self.f, self.b = {"I": ("Times-Roman", "Times-Bold"), "J": _fonts(), "K": ("Helvetica", "Helvetica-Bold"), "L": ("Courier", "Courier-Bold")}[L]  # fmt: skip

    def put(self, x: float, s: str, size: float = 9.5, bold: bool = False, right: bool = False, white: bool = False) -> None:  # fmt: skip
        self.c.setFont(self.b if bold else self.f, size)
        self.c.setFillGray(1 if white else 0)
        (self.c.drawRightString if right else self.c.drawString)(x, self.y, s)

    def wide(self, s: str, size: float = 9.5, bold: bool = False) -> float:
        return float(self.c.stringWidth(s, self.b if bold else self.f, size))

    def title(self, issuer: str, name: str) -> None:
        if self.L == "J":
            self.c.setFillColorRGB(0.1, 0.35, 0.6)
            self.c.rect(0, self.y - 14, W, 40, fill=1, stroke=0)
            self.put(45, name, 15, True, white=True)
            self.y -= 34
            self.put(45, issuer, 9)
        elif self.L == "K":
            self.c.rect(40, self.y - 26, W - 80, 42)
            self.put(50, issuer, 9)
            self.y -= 16
            self.put(50, name, 13, True)
        else:
            self.put(45, name, 13 if self.L == "I" else 11, True)
            self.put(W - 45, issuer, 9, right=True)
        self.y -= 30

    def facts(self, rows: list[tuple[str, str]]) -> None:
        if self.L == "I":
            for label, value in rows:
                self.put(45, label)
                self.put(545, value, right=True)
                x0, x1 = 48 + self.wide(label), 542 - self.wide(value)
                dot = self.wide(".")
                self.put(x0 + 2, "." * int((x1 - x0 - 4) / dot))
                self.y -= 17
        elif self.L == "J":
            for label, value in rows:
                self.put(45, label.upper(), 8.5)
                self.put(330, value, 10, True)
                self.y -= 20
        elif self.L == "K":
            for label, value in rows:
                self.c.setStrokeGray(0.4)
                self.c.rect(40, self.y - 6, W - 80, 19)
                self.c.line(290, self.y - 6, 290, self.y + 13)
                self.put(46, label, 9)
                self.put(298, value, 10)
                self.y -= 19
        else:
            line = ""
            for label, value in rows:
                piece = f"{label}: {value}"
                if self.wide(f"{line}   {piece}", 8.5) > W - 90:
                    self.put(45, line, 8.5)
                    self.y -= 14
                    line = piece
                else:
                    line = f"{line}   {piece}" if line else piece
            self.put(45, line, 8.5)
            self.y -= 14
        self.y -= 14

    def done(self) -> bytes:
        self.c.setFont("Helvetica", 6.5)
        self.c.setFillGray(0.5)
        self.c.drawRightString(W - 40, 20, "SYNTHETIC TEST DOCUMENT. Not a real person, business or bank.")
        self.c.save()
        return self.buf.getvalue()


def _money(x: float, L: str) -> str:
    s = inr(x)[3:]
    return {"I": f"Rs. {s}.00", "J": f"₹{s}", "K": f"Rs {s}", "L": f"INR {s}"}[L]


def _day(iso: str, L: str) -> str:
    d = date.fromisoformat(iso)
    return {"I": f"{d:%b} {d.day}, {d.year}", "J": f"{d:%d/%m/%Y}", "K": f"{d:%d-%m-%Y}", "L": f"{d:%d-%b-%Y}"}[L]


def _pick(L: str, i: Any, j: Any, k: Any, el: Any) -> Any:
    return {"I": i, "J": j, "K": k, "L": el}[L]


def loan_file(n: int, scenario: str, L: str, scanned: tuple[str, ...]) -> tuple[Case, dict[str, bytes]]:
    case, extra = make_case(n, scenario, L)
    t = case.truth
    if L == "J":
        for key in ("sales", "net_profit", "depreciation", "interest"):
            t["financials"][key] = round(t["financials"][key] / 1000) * 1000
    a, b, g, f, k = (t[x] for x in ("application", "bank_statement", "gst_summary", "financials", "credit_report"))
    r: random.Random = extra["rng"]
    m = lambda x: _money(x, L)  # noqa: E731
    out: dict[str, Sheet2] = {}

    s = out["application"] = Sheet2(L)
    s.title(_pick(L, "Demo Trust Finance", "Demo Growth Capital", "Demo Vyapar Finance", "DEMO NBFC LTD"), _pick(L, "Application for Loan", "Loan Application", "Loan Application / Rin Aavedan", "LOAN APPLICATION"))  # fmt: skip
    loan = f"Rs {a['loan_amount'] / 1e5:g} lakh" if L == "K" else m(a["loan_amount"])
    labels = _pick(
        L,
        ["Name of the applicant business", "PAN", "GSTIN", "Date of application", "Loan applied for", "Number of monthly instalments", "Instalments on existing loans, per month", "Years since start"],
        ["Business", "PAN", "GST No", "Application date", "Requested amount", "Tenor, months", "Current EMIs per month", "Vintage, years"],
        ["Vyapar ka naam / Business name", "PAN", "GST number", "Tarikh / Date", "Kitna loan chahiye / Loan amount", "Kitne mahine / Months", "Abhi ki EMI / Present EMI", "Kitne saal se / Years in business"],
        ["Firm", "PAN", "GSTIN", "Dt", "Loan reqd", "Tenure (mths)", "Existing EMI", "Yrs in business"],
    )  # fmt: skip
    values = [a["business_name"], a["pan"], a["gstin"], _day(a["application_date"], L), loan, str(a["tenure_months"]), m(a["declared_emi"]), str(a["years_in_business"])]  # fmt: skip
    s.facts(list(zip(labels, values, strict=True)))

    s = out["bank_statement"] = Sheet2(L)
    s.title(_pick(L, "Demo People's Bank", "Demo Next Bank", "Demo Gramodyog Bank", "DEMO CITY BANK"), _pick(L, "Statement of Account", "Account Statement", "Account Statement / Khata Vivaran", "STATEMENT OF ACCOUNT"))  # fmt: skip
    p, q = _day(b["period_from"], L), _day(b["period_to"], L)
    s.facts(_pick(
        L,
        [("Name of account holder", b["business_name"]), ("Account number", "XXXXXX3318"), ("Statement from", p), ("Statement to", q)],
        [("Customer", b["business_name"]), ("Account", "XXXXXX6604"), ("Start date", p), ("End date", q)],
        [("Khatedar / Account holder", b["business_name"]), ("Khata / Account", "XXXXXX9127"), ("Kab se / From", p), ("Kab tak / To", q)],
        [("Name", b["business_name"]), ("A/c", "XXXXXX7056"), ("From", p), ("To", q)],
    ))  # fmt: skip
    heads = _pick(L, ("Date", "Particulars", "Debit", "Credit", "Balance"), ("DATE", "DESCRIPTION", "WITHDRAWAL", "DEPOSIT", "BALANCE"), ("Date", "Vivaran", "Nikasi / Debit", "Jama / Credit", "Balance"), ("DATE", "NARRATION", "AMOUNT", "D/C", "BALANCE"))  # fmt: skip
    xs = (45, 115, 385, 465, 550)

    def head() -> None:
        for i, (x, h) in enumerate(zip(xs, heads, strict=True)):
            s.put(x, h, 8, True, right=i > 1)
        s.y -= 13

    head()
    fmt = _pick(L, "%d-%b-%Y", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y")
    num = lambda x: inr(int(x))[3:] + f"{x % 1:.2f}"[1:]  # noqa: E731
    for on, text, dr, cr, bal in extra["rows"]:
        if s.y < 60:
            s.c.showPage()
            s.y = H - 50
            head()
        s.put(xs[0], on.strftime(fmt), 7.5)
        s.put(xs[1], text, 7.5)
        if L == "L":
            s.put(xs[2], num(dr or cr), 7.5, right=True)
            s.put(xs[3], "D" if dr else "C", 7.5, right=True)
        else:
            s.put(xs[2] if dr else xs[3], num(dr or cr), 7.5, right=True)
        s.put(xs[4], num(bal), 7.5, right=True)
        s.y -= 12

    s = out["gst_summary"] = Sheet2(L)
    s.title(_pick(L, "Dec 2025 to Nov 2026", "12 months to November 2026", "Dec 2025 se Nov 2026", "12M TO NOV-26"), _pick(L, "GST Annual Summary", "GST Summary", "GST Summary / Saransh", "GST SUMMARY"))  # fmt: skip
    tax, x = g["turnover"] * 0.18, g["turnover"]
    s.facts(_pick(
        L,
        [("Registered name", g["business_name"]), ("GSTIN", g["gstin"]), ("Outward supplies, taxable value", m(x)), ("Integrated tax", m(tax)), ("Total invoice value", m(x + tax))],
        [("Taxpayer", g["business_name"]), ("GST No", g["gstin"]), ("Total billed", m(x + tax)), ("GST collected", m(tax)), ("Turnover excluding GST", m(x))],
        [("Vyapar ka naam / Business name", g["business_name"]), ("GST number", g["gstin"]), ("Kul bikri, GST ke saath / With GST", m(x + tax)), ("GST", m(tax)), ("Kul bikri, GST ke bina / Without GST", m(x))],
        [("Name", g["business_name"]), ("GSTIN", g["gstin"]), ("Taxable", m(x)), ("Tax", m(tax)), ("Gross", m(x + tax))],
    ))  # fmt: skip

    s = out["financials"] = Sheet2(L)
    s.title(_pick(L, "Year ended Mar 31, 2026", f["business_name"], "Saal / Year 2025-26", "FY 2025-26"), _pick(L, "Profit and Loss Account", "Statement of Profit and Loss", "Profit and Loss / Labh Hani", "PROFIT AND LOSS"))  # fmt: skip
    taxes = round(f["net_profit"] * 0.3)
    before = f["net_profit"] + taxes
    other = round(f["sales"] * 0.004)
    cost = f["sales"] + other - before - f["depreciation"] - f["interest"]
    if L == "I":  # two sides: expenses on the left, income on the right
        s.put(45, f["business_name"], 11, True)
        s.y -= 22
        for x0, h in ((45, "Expenses"), (310, "Income")):
            s.put(x0, h, 10, True)
            s.put(x0 + 235, "Rs.", 10, True, right=True)
        s.y -= 18
        left = [("To Purchases and expenses", cost), ("To Interest on loans", f["interest"]), ("To Depreciation", f["depreciation"]), ("To Income tax", taxes), ("To Net profit", f["net_profit"])]  # fmt: skip
        right = [("By Sales", f["sales"]), ("By Other income", other)]
        for i in range(5):
            for x0, side in ((45, left), (310, right)):
                if i < len(side):
                    s.put(x0, side[i][0])
                    s.put(x0 + 235, inr(side[i][1])[3:], right=True)
            s.y -= 17
        for x0 in (45, 310):
            s.put(x0, "Total", 9.5, True)
            s.put(x0 + 235, inr(f["sales"] + other)[3:], 9.5, True, right=True)
    elif L == "J":  # three years, newest in the middle column of the table is avoided: newest first
        s.put(545, "(Rs. in '000)", 8.5, right=True)
        s.y -= 16
        for x0, h in ((45, "Particulars"), (345, "2025-26"), (445, "2024-25"), (545, "2023-24")):
            s.put(x0, h, 9.5, True, right=x0 > 50)
        s.y -= 18
        th = lambda v: inr(round(v / 1000))[3:]  # noqa: E731
        for label, v in (("Turnover", f["sales"]), ("Other income", other), ("Purchases and expenses", cost), ("Interest expense", f["interest"]), ("Depreciation", f["depreciation"]), ("Profit before tax", before), ("Tax", taxes), ("Profit after tax", f["net_profit"])):  # fmt: skip
            s.put(45, label)
            older = v * r.uniform(0.75, 0.92)
            s.put(345, th(v), right=True)
            s.put(445, th(older), right=True)
            s.put(545, th(older * r.uniform(0.75, 0.92)), right=True)
            s.y -= 18
    else:
        s.facts(_pick(
            L, [], [],
            [("Vyapar ka naam / Business name", f["business_name"]), ("Bikri / Sales", m(f["sales"])), ("Anya aay / Other income", m(other)), ("Kharch / Expenses", m(cost)), ("Byaj / Interest", m(f["interest"])), ("Ghisawat / Depreciation", m(f["depreciation"])), ("Tax se pehle labh / Profit before tax", m(before)), ("Tax", m(taxes)), ("Shuddh labh / Net profit", m(f["net_profit"]))],
            [("Name", f["business_name"]), ("Sales", m(f["sales"])), ("Oth inc", m(other)), ("Exp", m(cost)), ("Int", m(f["interest"])), ("Depn", m(f["depreciation"])), ("PBT", m(before)), ("Tax", m(taxes)), ("PAT", m(f["net_profit"]))],
        ))  # fmt: skip

    s = out["credit_report"] = Sheet2(L)
    s.title(_pick(L, "Demo Credit Registry", "Demo Risk Bureau", "Demo Rin Bureau", "DEMO BUREAU"), _pick(L, "Credit Report", "Credit Report", "Credit Report / Rin Report", "CREDIT REPORT"))  # fmt: skip
    left_over = k["active_emi"] * 19
    s.facts(_pick(
        L,
        [("Name of borrower", k["business_name"]), ("Credit score", str(k["score"])), ("Loans open", "1"), ("Principal outstanding", m(left_over)), ("Instalments per month, open loans", m(k["active_emi"])), ("Payments overdue", m(k["overdue"]))],
        [("Entity", k["business_name"]), ("Score", str(k["score"])), ("Total EMI, live loans", m(k["active_emi"])), ("Amount past due", m(k["overdue"])), ("Loan balance", m(left_over))],
        [("Vyapar ka naam / Business name", k["business_name"]), ("Score", str(k["score"])), ("Chalu loan ki EMI / Active EMI", m(k["active_emi"])), ("Bakaya loan / Balance", m(left_over)), ("Der se bakaya / Overdue", m(k["overdue"]))],
        [("Name", k["business_name"]), ("Score", str(k["score"])), ("Active EMI", m(k["active_emi"])), ("O/s", m(left_over)), ("Overdue", m(k["overdue"]))],
    ))  # fmt: skip

    files = {key: v.done() for key, v in out.items()}
    for key in scanned:
        files[key] = scan(files[key], n)
    case.scanned = list(scanned)
    return case, files


def invoice(L: str, kind: str) -> tuple[Invoice, bytes]:
    inv, _ = make_invoice(600 + "IJKL".index(L) * 10 + INVOICES.index(kind), "A", kind)
    inv.id, inv.layout = f"IN-{L}-{kind}", L
    t, usd = inv.truth, inv.truth["currency"] == "USD"
    s = Sheet2(L)
    amt = lambda x: inr(int(x + 1e-9))[3:] + f"{round(x * 100) % 100 / 100:.2f}"[1:]  # noqa: E731
    sign = _pick(L, "USD " if usd else "Rs. ", "$" if usd else "₹", "US$ " if usd else "Rs ", "USD " if usd else "INR ")
    m = lambda x: sign + amt(x)  # noqa: E731
    day, half = _day(t["invoice_date"], L), t["tax"] / 2
    s.title(_pick(L, t["seller"], t["seller"], t["seller"], "ORIGINAL"), _pick(L, "Tax Invoice", "Tax Invoice", "GST Invoice", "TAX INVOICE"))  # fmt: skip
    s.facts(_pick(
        L,
        [("Sold by", t["seller"]), ("GSTIN of seller", t["seller_gstin"]), ("Sold to", t["buyer"]), ("GSTIN of buyer", t["buyer_gstin"]), ("Invoice number", t["invoice_number"]), ("Date of issue", day)],
        [("Invoice no", t["invoice_number"]), ("Issued on", day), ("From", t["seller"]), ("From GST No", t["seller_gstin"]), ("Billed to", t["buyer"]), ("Customer GST No", t["buyer_gstin"])],
        [("Bill number / Invoice no.", t["invoice_number"]), ("Tarikh / Date", day), ("Bechne wala / Seller", t["seller"]), ("Seller GSTIN", t["seller_gstin"]), ("Kharidar / Buyer", t["buyer"]), ("Buyer GSTIN", t["buyer_gstin"])],
        [("Seller", t["seller"]), ("GSTIN", t["seller_gstin"]), ("Buyer", t["buyer"]), ("GSTIN", t["buyer_gstin"]), ("Inv no", t["invoice_number"]), ("Dt", day)],
    ))  # fmt: skip
    cols = _pick(
        L,
        (("Description of goods", 45, 0), ("Qty.", 340, 1), ("Unit price", 430, 1), ("Amount", 545, 1)),
        (("ITEM", 45, 0), ("QUANTITY", 330, 1), ("PRICE", 430, 1), ("LINE TOTAL", 545, 1)),
        (("Maal / Item", 45, 0), ("Nag / Qty", 340, 1), ("Bhav / Rate", 430, 1), ("Rakam / Amount", 545, 1)),
        (("SL", 45, 0), ("ITEM", 70, 0), ("QTY", 330, 1), ("RATE", 420, 1), ("DISC%", 465, 1), ("AMOUNT", 550, 1)),
    )
    if L == "K":
        s.y -= 4

    def head() -> None:
        for name, x, right in cols:
            s.put(x, name, 8.5, True, right=bool(right))
        s.y -= 14

    head()
    text_x = cols[1][1] if L == "L" else cols[0][1]
    for i, line in enumerate(inv.lines, 1):
        if s.y < 80:
            s.c.showPage()
            s.y = H - 50
            head()
        text = line["text"]
        cut = text[:42].rfind(" ") if len(text) > 42 else len(text)
        figures = [str(line["qty"]) + (" kg" if L == "J" else ""), amt(line["rate"]), *(["0"] if L == "L" else []), amt(line["amount"])]  # fmt: skip
        if L == "L":
            s.put(45, str(i), 8)
        s.put(text_x, text[:cut], 8)
        for (_, x, _r), v in zip(cols[2 if L == "L" else 1 :], figures, strict=True):
            s.put(x, v, 8, right=True)
        s.y -= 11
        if cut < len(text):
            s.put(text_x, text[cut + 1 :], 8)
            s.y -= 11
    s.y -= 12
    if s.y < 130:
        s.c.showPage()
        s.y = H - 60
    totals = _pick(
        L,
        [("Total before tax", m(t["subtotal"])), ("CGST 9%", m(half)), ("SGST 9%", m(half)), ("Total amount payable", m(t["total"]))],
        [("SUBTOTAL", m(t["subtotal"])), ("GST 18%", m(t["tax"])), ("TOTAL DUE", m(t["total"]))],
        [("Tax se pehle / Before tax", m(t["subtotal"])), ("GST", m(t["tax"])), ("Kul rakam / Grand total", m(t["total"]))],
        [("TAXABLE", m(t["subtotal"])), ("IGST", m(t["tax"])), ("NET PAYABLE", m(t["total"]))],
    )  # fmt: skip
    for label, value in totals:
        s.put(310, label, 9.5, label == totals[-1][0])
        s.put(545, value, 9.5, label == totals[-1][0], right=True)
        s.y -= 16
    data = s.done()
    return inv, scan(data, 700 + "IJKL".index(L)) if kind == "scan" else data


def locked_files() -> list[tuple[Case, dict[str, bytes]]]:
    return [loan_file(*x) for x in FILES]


def locked_invoices() -> list[tuple[Invoice, bytes]]:
    return [invoice(L, kind) for L in "IJKL" for kind in INVOICES]
