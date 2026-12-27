"""The fourth and last locked set: layouts Q to T, written after the Git tag v2-frozen-4.

Q  landscape, label and value twice on one line, with ruled lines
R  an official form: one box for each letter of the PAN and GSTIN, dates like 18-DEC-2026
S  plain e-mail style, "label = value", the loan amount in lakh
T  coloured bands and unusual titles, such as "Funding request" and "Trading results"
"""

from __future__ import annotations

import io
import random
from datetime import date

from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen.canvas import Canvas

from evals.locked.layouts import _fonts
from loan_file_agent.fields import inr
from loan_file_agent.synth import Case, make_case, scan
from loan_file_agent.synth_invoice import Invoice, make_invoice

FILES = (
    (601, "clean", "Q", ()),
    (602, "low_score", "Q", ("gst_summary",)),
    (603, "undeclared_loan", "R", ()),
    (604, "bounces", "R", ("credit_report",)),
    (605, "name_mismatch", "S", ()),
    (606, "clean", "S", ("application",)),
    (607, "low_cover", "T", ()),
    (608, "edited_statement", "T", ("financials",)),
)
INVOICES = ("clean", "long", "wrong_total", "foreign", "scan")
Rows = list[tuple[str, str]]


class Sheet4:
    def __init__(self, L: str) -> None:
        self.w, self.h = landscape(A4) if L == "Q" else A4
        self.buf, self.L, self.y = io.BytesIO(), L, self.h - 50.0
        self.c = Canvas(self.buf, pagesize=(self.w, self.h), invariant=1)
        self.f, self.b = {"Q": ("Helvetica", "Helvetica-Bold"), "R": ("Times-Roman", "Times-Bold"), "S": ("Courier", "Courier"), "T": _fonts()}[L]  # fmt: skip

    def put(self, x: float, s: str, size: float = 10, bold: bool = False, how: str = "left", white: bool = False) -> None:  # fmt: skip
        self.c.setFont(self.b if bold else self.f, size)
        self.c.setFillGray(1 if white else 0)
        {"left": self.c.drawString, "right": self.c.drawRightString, "mid": self.c.drawCentredString}[how](x, self.y, s)

    def title(self, issuer: str, name: str) -> None:
        if self.L == "Q":
            self.put(40, name, 15, True)
            self.put(self.w - 40, issuer, 10, how="right")
        elif self.L == "R":
            self.put(self.w / 2, issuer.upper(), 12, True, "mid")
            self.y -= 18
            self.put(self.w / 2, name, 14, True, "mid")
            self.y -= 14
            self.put(self.w / 2, "(Please read the notes before use)", 8, how="mid")
        elif self.L == "S":
            self.put(50, f"From:    {issuer}", 9.5)
            self.y -= 13
            self.put(50, f"Subject: {name}", 9.5)
        else:
            self.c.setFillColorRGB(0.45, 0.16, 0.36)
            self.c.rect(0, self.y - 22, self.w, 56, fill=1, stroke=0)
            self.put(45, name, 17, True, white=True)
            self.y -= 14
            self.put(45, issuer, 9, white=True)
        self.y -= 34

    def _boxes(self, x: float, s: str) -> None:
        for i, ch in enumerate(s):
            self.c.setStrokeGray(0.5)
            self.c.rect(x + 14 * i, self.y - 4, 14, 15)
            self.put(x + 14 * i + 7, ch, 10, how="mid")

    def facts(self, rows: Rows) -> None:
        if self.L == "Q":
            for i in range(0, len(rows), 2):
                self.c.setStrokeGray(0.6)
                self.c.line(40, self.y - 7, self.w - 40, self.y - 7)
                for k, (label, value) in enumerate(rows[i : i + 2]):
                    x = 45 + k * 385
                    self.put(x, label, 9.5)
                    self.put(x + 185, value, 10, True)
                self.y -= 23
        elif self.L == "R":
            for i, (label, value) in enumerate(rows):
                self.put(50, f"({chr(97 + i)}) {label}", 10.5)
                if label.split()[0] in ("PAN", "GSTIN"):
                    self._boxes(300, value)
                else:
                    self.c.setStrokeGray(0.5)
                    self.c.rect(296, self.y - 5, 250, 17)
                    self.put(300, value, 10.5)
                self.y -= 24
        elif self.L == "S":
            for label, value in rows:
                self.put(50, f"{label} = {value}", 9.5)
                self.y -= 14
        else:
            for i, (label, value) in enumerate(rows):
                if i % 2 == 0:
                    self.c.setFillColorRGB(0.96, 0.92, 0.95)
                    self.c.rect(40, self.y - 7, self.w - 80, 21, fill=1, stroke=0)
                self.put(50, label, 9.5)
                self.put(self.w - 50, value, 10, True, "right")
                self.y -= 21
        self.y -= 14

    def note(self, text: str) -> None:
        self.put(50, text, 8.5)
        self.y -= 18

    def table(self, heads: Rows, body: list[list[str]], xs: tuple[float, ...], size: float = 9) -> None:
        def top() -> None:
            for (name, how), x in zip(heads, xs, strict=True):
                self.put(x, name, size, True, how)
            self.y -= 15

        top()
        for row in body:
            if self.y < 62:
                self.c.showPage()
                self.y = self.h - 50
                top()
            for cell, (_, how), x in zip(row, heads, xs, strict=True):
                if cell:
                    self.put(x, cell, size - 0.5, how=how)
            self.y -= 12.5

    def done(self) -> bytes:
        self.c.setFont("Helvetica", 6.5)
        self.c.setFillGray(0.5)
        self.c.drawString(40, 18, "SYNTHETIC TEST DOCUMENT. Not a real person, business or bank.")
        self.c.save()
        return self.buf.getvalue()


def _money(x: float, L: str) -> str:
    s = inr(x)[3:]
    return {"Q": f"Rs {s}", "R": f"Rs. {s}/-", "S": f"INR {s}.00", "T": f"₹ {s}"}[L]


def _day(iso: str, L: str) -> str:
    d = date.fromisoformat(iso)
    return {"Q": f"{d:%d-%m-%Y}", "R": f"{d:%d-%b-%Y}".upper(), "S": f"{d:%Y-%m-%d}", "T": f"{d:%B} {d.day}, {d.year}"}[L]  # fmt: skip


def loan_file(n: int, scenario: str, L: str, scanned: tuple[str, ...]) -> tuple[Case, dict[str, bytes]]:
    case, extra = make_case(n, scenario, L)
    t = case.truth
    if L == "Q":  # printed in thousands
        for key in ("sales", "net_profit", "depreciation", "interest"):
            t["financials"][key] = round(t["financials"][key] / 1000) * 1000
    a, b, g, f, k = (t[x] for x in ("application", "bank_statement", "gst_summary", "financials", "credit_report"))
    r: random.Random = extra["rng"]
    m = lambda x: _money(x, L)  # noqa: E731
    pick = lambda **x: x[L]  # noqa: E731
    out: dict[str, Sheet4] = {}

    s = out["application"] = Sheet4(L)
    s.title(pick(Q="Demo Coastal Finance", R="Demo Rural Lending Mission", S="desk@demo-loans.example", T="Demo Spark Capital"), pick(Q="Loan request summary", R="Form of application for a business loan", S="Loan application received", T="Funding request"))  # fmt: skip
    labels = pick(
        Q=["Applicant", "Date", "PAN", "GSTIN", "Loan amount", "Period in months", "Existing EMI per month", "Years in operation"],
        R=["Name of the business", "Date of application", "PAN", "GSTIN", "Amount of loan applied for", "Repayment period (months)", "EMI now payable every month", "Business running since (years)"],
        S=["business", "applied_on", "pan", "gstin", "loan_amount", "repay_in_months", "emi_today", "years_in_business"],
        T=["Who is asking", "Date of request", "PAN", "GSTIN", "Loan needed", "Months to pay it back", "EMIs you already pay each month", "Years you have traded"],
    )  # fmt: skip
    loan = f"Rs {a['loan_amount'] / 1e5:g} lakh" if L == "S" else m(a["loan_amount"])
    values = [a["business_name"], _day(a["application_date"], L), a["pan"], a["gstin"], loan, str(a["tenure_months"]), m(a["declared_emi"]), str(a["years_in_business"])]  # fmt: skip
    s.facts(list(zip(labels, values, strict=True)))

    s = out["bank_statement"] = Sheet4(L)
    s.title(pick(Q="Demo Harbour Bank", R="Demo Gramin Vikas Bank", S="statements@demo-bank.example", T="Demo Violet Bank"), pick(Q="Statement of transactions", R="Statement of account", S="Your account statement", T="Money in, money out"))  # fmt: skip
    p, q = _day(b["period_from"], L), _day(b["period_to"], L)
    labels = pick(Q=["Account name", "Account no.", "Period start", "Period end"], R=["Name of the account holder", "Account number", "Statement from", "Statement to"], S=["account_holder", "account", "period_start", "period_end"], T=["Account holder", "Account number", "First day", "Last day"])  # fmt: skip
    s.facts(list(zip(labels, [b["business_name"], "XXXXXX8053", p, q], strict=True)))
    heads = pick(
        Q=("Date", "Narration", "Debit", "Credit", "Closing balance"),
        R=("Date", "Particulars", "Withdrawals", "Deposits", "Balance"),
        S=("DATE", "TEXT", "DEBIT", "CREDIT", "BALANCE"),
        T=("Date", "What", "Paid out", "Paid in", "Balance"),
    )
    fmt = pick(Q="%d-%m-%Y", R="%d-%b-%Y", S="%Y-%m-%d", T="%d %b %Y")
    num = lambda x: inr(int(x))[3:] + f"{x % 1:.2f}"[1:]  # noqa: E731
    body = [[on.strftime(fmt), text, num(dr) if dr else "", num(cr) if cr else "", num(bal)] for on, text, dr, cr, bal in extra["rows"]]  # fmt: skip
    xs = (45, 130, 540, 660, 790) if L == "Q" else (50, 120, 390, 465, 545)
    s.table([(h, "left" if i < 2 else "right") for i, h in enumerate(heads)], body, xs, 8)

    s = out["gst_summary"] = Sheet4(L)
    s.title(pick(Q="1 Dec 2025 to 30 Nov 2026", R="Demo Tax Practitioner", S="returns@demo-gst.example", T="December 2025 to November 2026"), pick(Q="GST turnover statement", R="Certificate of turnover under GST", S="GST returns, 12 months", T="Sales reported for GST"))  # fmt: skip
    x, tax = g["turnover"], g["turnover"] * 0.18
    labels, amounts = pick(
        Q=(["Trade name", "GSTIN", "Taxable supplies", "Tax payable", "Invoice value"], [x, tax, x + tax]),
        R=(["Name of the registered person", "GSTIN", "Turnover excluding tax", "GST on the above", "Turnover including tax"], [x, tax, x + tax]),
        S=(["legal_name", "gstin", "gross_with_tax", "tax", "taxable_turnover"], [x + tax, tax, x]),
        T=(["Registered business", "GSTIN", "Sales before GST", "GST added", "Sales with GST"], [x, tax, x + tax]),
    )  # fmt: skip
    s.facts(list(zip(labels, [g["business_name"], g["gstin"], *map(m, amounts)], strict=True)))
    if L in "RT":
        s.note("Figures are taken from the monthly returns filed for these twelve months.")

    s = out["financials"] = Sheet4(L)
    s.title(pick(Q=f["business_name"], R=f["business_name"], S="accounts@demo-books.example", T="Year to March 31, 2026"), pick(Q="Income statement", R="Profit and loss account", S="Profit and loss for FY 2025-26", T="Trading results"))  # fmt: skip
    taxes, other = round(f["net_profit"] * 0.3), round(f["sales"] * 0.004)
    before = f["net_profit"] + taxes
    cost = f["sales"] + other - before - f["depreciation"] - f["interest"]
    names = pick(
        Q=["Revenue from operations", "Other income", "Operating costs", "Finance costs", "Depreciation expense", "Profit before tax", "Income tax", "Profit after tax"],
        R=["Sales for the year", "Other receipts", "Expenses of the business", "Interest paid on loans", "Depreciation", "Profit before tax", "Provision for tax", "Net profit after tax"],
        S=["sales", "other_income", "running_costs", "interest", "depreciation", "profit_before_tax", "tax", "net_profit"],
        T=["Total sales", "Other income", "Costs of running the business", "Interest on borrowings", "Depreciation", "Profit before tax", "Tax", "Profit after tax"],
    )  # fmt: skip
    amounts = [f["sales"], other, cost, f["interest"], f["depreciation"], before, taxes, f["net_profit"]]
    if L == "Q":
        th = lambda v: inr(round(v / 1000))[3:]  # noqa: E731
        s.put(790, "Rs. in thousands", 9, how="right")
        s.y -= 16
        body = [[label, th(v), th(v * r.uniform(0.74, 0.95))] for label, v in zip(names, amounts, strict=True)]
        s.table([("Particulars", "left"), ("FY 2025-26", "right"), ("FY 2024-25", "right")], body, (45, 640, 790), 10)
    else:
        first = pick(Q="", R="Name of the business", S="business", T="Business")
        s.facts([(first, f["business_name"]), *zip(names, map(m, amounts), strict=True)])

    s = out["credit_report"] = Sheet4(L)
    s.title(pick(Q="Demo Bureau of Credit", R="Demo Central Credit Registry", S="reports@demo-bureau.example", T="Demo Trustmark Bureau"), pick(Q="Commercial credit report", R="Credit information report", S="Credit report", T="Repayment record"))  # fmt: skip
    left = k["active_emi"] * 23
    labels = pick(
        Q=["Entity", "Credit score", "Outstanding balance", "EMI on active loans", "Overdue amount"],
        R=["Name of the borrower", "Credit score", "Loans outstanding", "Total EMI of active loans, monthly", "Amount overdue"],
        S=["borrower", "score", "loan_balance", "active_emi", "overdue"],
        T=["Borrower", "Credit score", "Still to be repaid", "EMI on active loans, each month", "Overdue today"],
    )  # fmt: skip
    s.facts(list(zip(labels, [k["business_name"], str(k["score"]), m(left), m(k["active_emi"]), m(k["overdue"])], strict=True)))  # fmt: skip

    files = {key: v.done() for key, v in out.items()}
    for key in scanned:
        files[key] = scan(files[key], n)
    case.scanned = list(scanned)
    return case, files


def invoice(L: str, kind: str) -> tuple[Invoice, bytes]:
    inv, _ = make_invoice(1000 + "QRST".index(L) * 10 + INVOICES.index(kind), "A", kind)
    inv.id, inv.layout = f"IN-{L}-{kind}", L
    t, usd = inv.truth, inv.truth["currency"] == "USD"
    pick = lambda **x: x[L]  # noqa: E731
    amt = lambda x: inr(int(x + 1e-9))[3:] + f"{round(x * 100) % 100 / 100:.2f}"[1:]  # noqa: E731
    sign = pick(Q="USD " if usd else "Rs ", R="US$ " if usd else "Rs. ", S="USD " if usd else "INR ", T="$ " if usd else "₹ ")  # fmt: skip
    m = lambda x: sign + amt(x)  # noqa: E731
    s = Sheet4(L)
    s.title(pick(Q=t["seller"], R=t["seller"], S="billing@demo-seller.example", T=t["seller"]), pick(Q="Tax invoice", R="Tax invoice (rule 46)", S="Invoice for your order", T="Your bill"))  # fmt: skip
    labels = pick(
        Q=["Seller", "Seller GSTIN", "Buyer", "Buyer GSTIN", "Invoice no.", "Invoice date"],
        R=["Name of the supplier", "GSTIN of the supplier", "Name of the recipient", "GSTIN of the recipient", "Serial number of the invoice", "Date of issue"],
        S=["seller", "seller_gstin", "buyer", "buyer_gstin", "invoice_number", "invoice_date"],
        T=["From", "GSTIN of seller", "To", "GSTIN of buyer", "Invoice number", "Invoice date"],
    )  # fmt: skip
    s.facts(list(zip(labels, [t["seller"], t["seller_gstin"], t["buyer"], t["buyer_gstin"], t["invoice_number"], _day(t["invoice_date"], L)], strict=True)))  # fmt: skip
    body = []
    wide = 60 if L == "Q" else 40
    for i, line in enumerate(inv.lines, 1):
        text, q, rate, amount = line["text"], str(line["qty"]), amt(line["rate"]), amt(line["amount"])
        text = text if len(text) <= wide else text[:wide].rsplit(" ", 1)[0]
        body.append(pick(Q=[str(i), text, "7326", q, rate, amount], R=[text, q, rate, amount], S=[text, q, rate, amount], T=[text, q, rate, amount]))  # fmt: skip
        if len(line["text"]) > len(text):
            tail = line["text"][len(text) + 1 :]
            body.append(pick(Q=["", tail, "", "", "", ""], R=[tail, "", "", ""], S=[tail, "", "", ""], T=[tail, "", "", ""]))  # fmt: skip
    heads, xs = pick(
        Q=([("#", "left"), ("Goods", "left"), ("HSN", "left"), ("Quantity", "right"), ("Unit rate", "right"), ("Taxable value", "right")], (45, 75, 440, 580, 680, 790)),
        R=([("Description", "left"), ("Quantity", "right"), ("Rate", "right"), ("Value", "right")], (50, 350, 440, 545)),
        S=([("item", "left"), ("qty", "right"), ("price", "right"), ("amount", "right")], (50, 340, 435, 545)),
        T=([("Item", "left"), ("Qty", "right"), ("Price", "right"), ("Amount", "right")], (50, 350, 440, 545)),
    )  # fmt: skip
    s.table(heads, body, xs)
    s.y -= 14
    if s.y < 140:
        s.c.showPage()
        s.y = s.h - 55
    totals: Rows = pick(
        Q=[("Total taxable value", m(t["subtotal"])), ("IGST 18%", m(t["tax"])), ("Grand total", m(t["total"]))],
        R=[("Value before tax", m(t["subtotal"])), ("Central tax 9%", m(t["tax"] / 2)), ("State tax 9%", m(t["tax"] / 2)), ("Total invoice value", m(t["total"]))],
        S=[("subtotal", m(t["subtotal"])), ("gst", m(t["tax"])), ("total", m(t["total"]))],
        T=[("Goods", m(t["subtotal"])), ("GST", m(t["tax"])), ("Please pay", m(t["total"]))],
    )  # fmt: skip
    edge = xs[-1]
    for label, value in totals:
        s.put(edge - 140, label, 10, how="right")
        s.put(edge, value, 10, label == totals[-1][0], "right")
        s.y -= 16
    data = s.done()
    return inv, scan(data, 1100 + "QRST".index(L)) if kind == "scan" else data


def locked_files() -> list[tuple[Case, dict[str, bytes]]]:
    return [loan_file(*x) for x in FILES]


def locked_invoices() -> list[tuple[Invoice, bytes]]:
    return [invoice(L, kind) for L in "QRST" for kind in INVOICES]
