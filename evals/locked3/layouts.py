"""The third locked set: layouts M to P, written after the Git tag v2-frozen-3.

M  cards: a small label above each value, two or three side by side, dates like 18.12.2026
N  a letter in sentences, amounts also in words, last year in the FIRST column of the accounts
O  a numbered form with questions, accounts in lakhs with notes
P  dashboard: big figures with the caption below, quantity as the first column of the invoice
"""

from __future__ import annotations

import io
import random
from datetime import date

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas

from evals.locked.layouts import _fonts
from loan_file_agent.fields import inr
from loan_file_agent.synth import Case, make_case, scan
from loan_file_agent.synth_invoice import Invoice, make_invoice

W, H = A4
FILES = (
    (501, "clean", "M", ("gst_summary",)),
    (502, "pan_mismatch", "M", ()),
    (503, "low_cover", "N", ()),
    (504, "undeclared_loan", "N", ("credit_report",)),
    (505, "clean", "O", ()),
    (506, "bounces", "O", ("financials",)),
    (507, "overdue", "P", ("application",)),
    (508, "edited_statement", "P", ()),
)
INVOICES = ("clean", "long", "wrong_total", "foreign", "scan")
Rows = list[tuple[str, str]]
_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()  # fmt: skip
_TENS = "- - twenty thirty forty fifty sixty seventy eighty ninety".split()


def words(n: int) -> str:
    """1850000 -> 'eighteen lakh fifty thousand'."""
    out = []
    for size, name in ((10_000_000, "crore"), (100_000, "lakh"), (1000, "thousand"), (100, "hundred"), (1, "")):
        k, n = divmod(n, size)
        if k:
            two = _ONES[k] if k < 20 else (_TENS[k // 10] + ("-" + _ONES[k % 10] if k % 10 else ""))
            out.append(f"{two} {name}".strip())
    return " ".join(out) or "zero"


class Sheet3:
    def __init__(self, L: str) -> None:
        self.buf, self.L, self.y = io.BytesIO(), L, H - 55.0
        self.c = Canvas(self.buf, pagesize=A4, invariant=1)
        self.f, self.b = {"M": _fonts(), "N": ("Times-Roman", "Times-Bold"), "O": ("Courier", "Courier-Bold"), "P": ("Helvetica", "Helvetica-Bold")}[L]  # fmt: skip

    def put(self, x: float, s: str, size: float = 10, bold: bool = False, how: str = "left", gray: float = 0) -> None:
        self.c.setFont(self.b if bold else self.f, size)
        self.c.setFillGray(gray)
        {"left": self.c.drawString, "right": self.c.drawRightString, "mid": self.c.drawCentredString}[how](x, self.y, s)

    def title(self, issuer: str, name: str) -> None:
        if self.L == "M":
            self.put(W - 45, name, 16, True, "right")
            self.put(45, issuer, 10, gray=0.35)
            self.c.setLineWidth(2)
            self.c.line(45, self.y - 10, W - 45, self.y - 10)
        elif self.L == "N":
            self.put(W / 2, issuer, 13, True, "mid")
            self.y -= 34
            self.put(60, f"Subject: {name}", 11, True)
        elif self.L == "O":
            self.put(45, f"*** {name.upper()} ***", 12, True)
            self.y -= 16
            self.put(45, issuer, 9)
        else:
            self.put(W / 2, name, 18, True, "mid")
            self.y -= 18
            self.put(W / 2, issuer, 9, how="mid", gray=0.35)
        self.y -= 36

    def facts(self, rows: Rows, across: int = 2) -> None:
        if self.L == "M":
            wide = (W - 90) / across
            for i in range(0, len(rows), across):
                for k, (label, value) in enumerate(rows[i : i + across]):
                    x = 45 + k * wide
                    self.c.setStrokeGray(0.7)
                    self.c.roundRect(x, self.y - 26, wide - 10, 42, 5)
                    self.put(x + 8, label, 7.5, gray=0.35)
                    self.y -= 17
                    self.put(x + 8, value, 11, True)
                    self.y += 17
                self.y -= 52
        elif self.L == "O":
            for i, (label, value) in enumerate(rows, 1):
                self.put(45, f"{i:>2}. {label}", 9)
                self.y -= 13
                self.put(75, f"Ans: {value}", 9.5, True)
                self.y -= 18
        else:
            wide = (W - 80) / across
            for i in range(0, len(rows), across):
                for k, (label, value) in enumerate(rows[i : i + across]):
                    mid = 40 + (k + 0.5) * wide
                    self.put(mid, value, 13 if len(value) < 26 else 10, True, "mid")
                    self.y -= 13
                    self.put(mid, label, 8, how="mid", gray=0.35)
                    self.y += 13
                self.y -= 46

    def letter(self, text: str) -> None:
        for para in text.split("\n"):
            line = ""
            for w in para.split():
                if self.c.stringWidth(f"{line} {w}", self.f, 11) > W - 120:
                    self.put(60, line, 11)
                    self.y -= 16
                    line = w
                else:
                    line = f"{line} {w}".strip()
            self.put(60, line, 11)
            self.y -= 24

    def table(self, heads: Rows, body: list[list[str]], xs: tuple[float, ...], size: float = 9) -> None:
        """heads: (name, 'left' or 'right')."""

        def top() -> None:
            for (name, how), x in zip(heads, xs, strict=True):
                self.put(x, name, size, True, how)
            self.c.setStrokeGray(0.4)
            self.c.setLineWidth(0.6)
            self.c.line(45, self.y - 4, W - 45, self.y - 4)
            self.y -= 15

        top()
        for row in body:
            if self.y < 70:
                self.c.showPage()
                self.y = H - 55
                top()
            for cell, (_, how), x in zip(row, heads, xs, strict=True):
                if cell:
                    self.put(x, cell, size - 0.5, how=how)
            self.y -= 12.5

    def done(self) -> bytes:
        self.c.setFont("Helvetica", 6.5)
        self.c.setFillGray(0.5)
        self.c.drawCentredString(W / 2, 20, "SYNTHETIC TEST DOCUMENT. Not a real person, business or bank.")
        self.c.save()
        return self.buf.getvalue()


def _money(x: float, L: str) -> str:
    s = inr(x)[3:]
    return {"M": f"₹ {s}", "N": f"Rs. {s}", "O": f"Rs {s}.00", "P": f"INR {s}"}[L]


def _day(iso: str, L: str) -> str:
    d = date.fromisoformat(iso)
    th = "th" if 10 < d.day < 14 else {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10, "th")
    return {"M": f"{d:%d.%m.%Y}", "N": f"{d.day}{th} {d:%B %Y}", "O": f"{d:%d/%m/%Y}", "P": f"{d.day} {d:%b %Y}"}[L]


def loan_file(n: int, scenario: str, L: str, scanned: tuple[str, ...]) -> tuple[Case, dict[str, bytes]]:
    case, extra = make_case(n, scenario, L)
    t = case.truth
    if L == "O":  # printed in lakhs with two decimals
        for key in ("sales", "net_profit", "depreciation", "interest"):
            t["financials"][key] = round(t["financials"][key] / 1000) * 1000
    a, b, g, f, k = (t[x] for x in ("application", "bank_statement", "gst_summary", "financials", "credit_report"))
    r: random.Random = extra["rng"]
    m = lambda x: _money(x, L)  # noqa: E731
    say = lambda x: f"{m(x)} (Rupees {words(int(x))} only)"  # noqa: E731
    pick = lambda **x: x[L]  # noqa: E731
    out: dict[str, Sheet3] = {}

    s = out["application"] = Sheet3(L)
    s.title(pick(M="Demo Sahara Credit", N="Demo Heritage Finance", O="DEMO UDYAM LOANS", P="Demo Quick Capital"), pick(M="Business loan application", N="Application for a business loan", O="Loan application form", P="Loan Application"))  # fmt: skip
    if L == "N":
        s.letter(
            f"Dated {_day(a['application_date'], L)}\n"
            f"We request a loan of {say(a['loan_amount'])} for {a['business_name']}, to be repaid in {a['tenure_months']} equal monthly instalments.\n"
            f"The business has been running for {a['years_in_business']} years. Its PAN is {a['pan']} and its GSTIN is {a['gstin']}.\n"
            f"The total of our present EMIs is {m(a['declared_emi'])} per month."
        )
    else:
        labels = pick(
            M=["Applicant", "Applied on", "PAN", "GSTIN", "Loan amount", "Repay over", "EMIs paid now, per month", "In business for"],
            O=["What is the name of the business?", "Date of this application?", "PAN of the business?", "GSTIN of the business?", "How much loan do you need?", "In how many months will you repay?", "Total EMI you pay now every month?", "Years in business?"],
            P=["Business name", "Application date", "PAN", "GSTIN", "Loan amount asked", "Months to repay", "Monthly EMI today", "Years in business"],
            N=[],
        )  # fmt: skip
        months = f"{a['tenure_months']} months" if L == "M" else str(a["tenure_months"])
        years = f"{a['years_in_business']} years" if L == "M" else str(a["years_in_business"])
        values = [a["business_name"], _day(a["application_date"], L), a["pan"], a["gstin"], m(a["loan_amount"]), months, m(a["declared_emi"]), years]  # fmt: skip
        s.facts(list(zip(labels, values, strict=True)))

    s = out["bank_statement"] = Sheet3(L)
    s.title(pick(M="Demo Lakeside Bank", N="Demo Mercantile Bank", O="DEMO UNION SAHAKARI BANK", P="Demo Neo Bank"), pick(M="Account statement", N="Statement of your current account", O="Bank account statement", P="Bank Statement"))  # fmt: skip
    p, q = _day(b["period_from"], L), _day(b["period_to"], L)
    if L == "N":
        s.letter(f"Account holder: {b['business_name']}\nThis statement covers {p} to {q}. Account XXXXXX2291.")
    else:
        names = pick(M=["Account holder", "Account", "From", "To"], O=["Account holder?", "Account number?", "Statement starts on?", "Statement ends on?"], P=["Account holder", "Account", "Statement from", "Statement to"], N=[])  # fmt: skip
        s.facts(list(zip(names, [b["business_name"], "XXXXXX4470", p, q], strict=True)))
    heads = pick(
        M=("Date", "Details", "Paid out", "Paid in", "Balance"),
        N=("Date", "Particulars", "Withdrawal", "Deposit", "Balance"),
        O=("DATE", "DESCRIPTION", "DEBIT", "CREDIT", "BALANCE"),
        P=("Date", "Transaction", "Debit", "Credit", "Balance"),
    )
    fmt = pick(M="%d.%m.%Y", N="%d-%m-%Y", O="%d/%m/%Y", P="%d %b %Y")
    num = lambda x: inr(int(x))[3:] + f"{x % 1:.2f}"[1:]  # noqa: E731
    body = [[on.strftime(fmt), text, num(dr) if dr else "", num(cr) if cr else "", num(bal)] for on, text, dr, cr, bal in extra["rows"]]  # fmt: skip
    s.table([(h, "left" if i < 2 else "right") for i, h in enumerate(heads)], body, (45, 112, 390, 470, 550), 8)

    s = out["gst_summary"] = Sheet3(L)
    s.title(pick(M="Year to 30 November 2026", N="Demo Filing Services", O="12 months, Dec 2025 to Nov 2026", P="Dec 2025 to Nov 2026"), pick(M="GST summary", N="Summary of GST returns", O="GST return summary", P="GST Summary"))  # fmt: skip
    x, tax = g["turnover"], g["turnover"] * 0.18
    if L == "N":
        s.letter(
            f"To whom it may concern\n{g['business_name']} (GSTIN {g['gstin']}) has filed all twelve GST returns from December 2025 to November 2026.\n"
            f"The taxable turnover for the twelve months was {say(x)}. GST of {m(tax)} was charged on it. Together this makes {m(x + tax)}."
        )
    else:
        names = pick(
            M=["Legal name", "GSTIN", "Taxable turnover", "GST", "Turnover with GST"],
            O=["Legal name of the business?", "GSTIN?", "Sales with GST?", "GST collected?", "Sales without GST (taxable turnover)?"],
            P=["Legal name", "GSTIN", "Gross with GST", "Taxable turnover", "GST charged"],
            N=[],
        )  # fmt: skip
        amounts = pick(M=[x, tax, x + tax], O=[x + tax, tax, x], P=[x + tax, x, tax], N=[])
        s.facts(list(zip(names, [g["business_name"], g["gstin"], *map(m, amounts)], strict=True)))

    s = out["financials"] = Sheet3(L)
    s.title(pick(M=f["business_name"], N=f["business_name"], O=f["business_name"], P="Financial year 2025-26"), pick(M="Profit and loss", N="Profit and loss account for the year ended 31st March 2026", O="Statement of profit and loss", P="Profit and Loss"))  # fmt: skip
    taxes, other = round(f["net_profit"] * 0.3), round(f["sales"] * 0.004)
    before = f["net_profit"] + taxes
    cost = f["sales"] + other - before - f["depreciation"] - f["interest"]
    if L in "NO":
        show = (lambda v: f"{v / 1e5:,.2f}") if L == "O" else (lambda v: inr(v)[3:])
        rows = pick(
            N=[("Sales", f["sales"]), ("Other income", other), ("Purchases and running expenses", cost), ("Interest paid", f["interest"]), ("Depreciation", f["depreciation"]), ("Profit before tax", before), ("Tax", taxes), ("Net profit", f["net_profit"])],
            O=[("Revenue from operations", f["sales"]), ("Other income", other), ("Operating expenses", cost), ("Finance costs", f["interest"]), ("Depreciation and amortisation", f["depreciation"]), ("Profit before tax", before), ("Tax expense", taxes), ("Profit for the year", f["net_profit"])],
            M=[], P=[],
        )  # fmt: skip
        body = []
        for i, (label, v) in enumerate(rows, 1):
            old = show(v * r.uniform(0.72, 0.94))
            body.append([label, "", old, show(v)] if L == "N" else [label, str(i + 11), show(v), old])
        if L == "O":
            s.put(550, "(Rs. in lakhs)", 8.5, how="right")
            s.y -= 16
        years = ("Year 2024-25", "Year 2025-26") if L == "N" else ("31/03/2026", "31/03/2025")
        s.table([("Particulars", "left"), ("Note" if L == "O" else "", "right"), (years[0], "right"), (years[1], "right")], body, (45, 340, 445, 550), 10)  # fmt: skip
    else:
        names = pick(
            M=["Sales", "Other income", "Running expenses", "Interest on loans", "Depreciation", "Profit before tax", "Tax", "Profit after tax"],
            P=["Revenue", "Other income", "Expenses", "Finance cost", "Depreciation", "Profit before tax", "Tax", "Net profit"],
            N=[], O=[],
        )  # fmt: skip
        if L == "P":
            s.facts([("Business", f["business_name"])], 1)
        amounts = [f["sales"], other, cost, f["interest"], f["depreciation"], before, taxes, f["net_profit"]]
        s.facts(list(zip(names, map(m, amounts), strict=True)))

    s = out["credit_report"] = Sheet3(L)
    s.title(pick(M="Demo Score Bureau", N="Demo National Credit Bureau", O="DEMO CREDIT RECORDS", P="Demo Credit Insights"), pick(M="Business credit report", N="Credit report", O="Credit information report", P="Credit Report"))  # fmt: skip
    left = k["active_emi"] * 21
    if L == "N":
        late = f"An amount of {m(k['overdue'])} is overdue." if k["overdue"] else "The overdue amount is Rs. 0."
        s.letter(
            f"Borrower: {k['business_name']}\nThe credit score is {k['score']}, on a scale of 300 to 900.\n"
            f"The borrower has one active loan with a balance of {m(left)}. The EMI of this loan is {m(k['active_emi'])} per month.\n{late}"
        )
    else:
        names = pick(
            M=["Borrower", "Credit score", "Loan balance", "Active EMI per month", "Overdue now"],
            O=["Name of the borrower?", "Credit score (300 to 900)?", "Balance of active loans?", "EMI of active loans, per month?", "Amount overdue?"],
            P=["Borrower", "Credit score", "Loans outstanding", "Active EMI per month", "Overdue amount"],
            N=[],
        )  # fmt: skip
        s.facts(list(zip(names, [k["business_name"], str(k["score"]), m(left), m(k["active_emi"]), m(k["overdue"])], strict=True)))  # fmt: skip

    files = {key: v.done() for key, v in out.items()}
    for key in scanned:
        files[key] = scan(files[key], n)
    case.scanned = list(scanned)
    return case, files


def invoice(L: str, kind: str) -> tuple[Invoice, bytes]:
    inv, _ = make_invoice(800 + "MNOP".index(L) * 10 + INVOICES.index(kind), "A", kind)
    inv.id, inv.layout = f"IN-{L}-{kind}", L
    t, usd = inv.truth, inv.truth["currency"] == "USD"
    pick = lambda **x: x[L]  # noqa: E731
    amt = lambda x: inr(int(x + 1e-9))[3:] + f"{round(x * 100) % 100 / 100:.2f}"[1:]  # noqa: E731
    sign = pick(M="$ " if usd else "₹ ", N="USD " if usd else "Rs. ", O="USD " if usd else "Rs ", P="US$ " if usd else "INR ")  # fmt: skip
    m = lambda x: sign + amt(x)  # noqa: E731
    day, half = _day(t["invoice_date"], L), t["tax"] / 2
    s = Sheet3(L)
    s.title(pick(M=t["seller"], N=t["seller"], O="ORIGINAL FOR RECIPIENT", P=t["seller"]), pick(M="Tax invoice", N="Tax invoice for goods supplied", O="Tax invoice", P="Invoice"))  # fmt: skip
    if L == "N":
        s.letter(
            f"Invoice {t['invoice_number']} dated {day}\nSold to {t['buyer']}, GSTIN {t['buyer_gstin']}.\n"
            f"Sold by {t['seller']}, GSTIN {t['seller_gstin']}."
        )
    else:
        names = pick(
            M=["Sold by", "Seller GSTIN", "Billed to", "Buyer GSTIN", "Invoice number", "Invoice date"],
            O=["Seller?", "GSTIN of the seller?", "Buyer?", "GSTIN of the buyer?", "Invoice number?", "Invoice date?"],
            P=["Seller", "Seller GSTIN", "Customer", "Customer GSTIN", "Invoice no.", "Issue date"],
            N=[],
        )  # fmt: skip
        s.facts(list(zip(names, [t["seller"], t["seller_gstin"], t["buyer"], t["buyer_gstin"], t["invoice_number"], day], strict=True)))  # fmt: skip
    body = []
    for i, line in enumerate(inv.lines, 1):
        text, q = line["text"], str(line["qty"])
        rate, amount = amt(line["rate"]), amt(line["amount"])
        text = text if len(text) <= 44 else text[:44].rsplit(" ", 1)[0]
        body.append(pick(M=[text, q, rate, amount], N=[str(i), text, q, rate, amount], O=[text, q, "PCS", rate, amount], P=[q, text, rate, amount]))  # fmt: skip
        if len(line["text"]) > len(text):
            tail = line["text"][len(text) + 1 :]
            body.append(pick(M=[tail, "", "", ""], N=["", tail, "", "", ""], O=[tail, "", "", "", ""], P=["", tail, "", ""]))  # fmt: skip
    heads, xs = pick(
        M=([("Item", "left"), ("Quantity", "right"), ("Rate", "right"), ("Amount", "right")], (45, 350, 445, 550)),
        N=([("No.", "left"), ("Particulars", "left"), ("Qty", "right"), ("Rate", "right"), ("Amount", "right")], (45, 75, 360, 450, 550)),
        O=([("DESCRIPTION", "left"), ("QTY", "right"), ("UOM", "left"), ("RATE", "right"), ("AMOUNT", "right")], (45, 335, 350, 450, 550)),
        P=([("Qty", "right"), ("Item", "left"), ("Price", "right"), ("Total", "right")], (70, 95, 440, 550)),
    )  # fmt: skip
    s.table(heads, body, xs)
    s.y -= 14
    if s.y < 150:
        s.c.showPage()
        s.y = H - 60
    totals: Rows = pick(
        M=[("Subtotal", m(t["subtotal"])), ("CGST 9%", m(half)), ("SGST 9%", m(half)), ("Total", m(t["total"]))],
        N=[("Value of goods", m(t["subtotal"])), ("GST at 18%", m(t["tax"])), ("Amount payable", m(t["total"]))],
        O=[("TAXABLE VALUE", m(t["subtotal"])), ("GST 18%", m(t["tax"])), ("INVOICE TOTAL", m(t["total"]))],
        P=[("Before tax", m(t["subtotal"])), ("GST", m(t["tax"])), ("To pay", m(t["total"]))],
    )
    for label, value in totals:
        s.put(400, label, 10, how="right")
        s.put(550, value, 10, label == totals[-1][0], "right")
        s.y -= 17
    data = s.done()
    return inv, scan(data, 900 + "MNOP".index(L)) if kind == "scan" else data


def locked_files() -> list[tuple[Case, dict[str, bytes]]]:
    return [loan_file(*x) for x in FILES]


def locked_invoices() -> list[tuple[Invoice, bytes]]:
    return [invoice(L, kind) for L in "MNOP" for kind in INVOICES]
