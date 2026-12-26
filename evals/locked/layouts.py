"""The locked documents: layouts E to H, written after the readers and rules were frozen (Git tag v2-frozen).

E  printed form: small labels above the values, a dark title bar, tax split in two
F  accounting-software print: typewriter font, ruled table, serial numbers, INR
G  value first, label after it, rupee sign, lakhs, the older year printed first
H  a letter with bullet points
"""

import io
import random
from datetime import date
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from loan_file_agent.fields import inr
from loan_file_agent.synth import Case, make_case, scan
from loan_file_agent.synth_invoice import Invoice, make_invoice

W, H = A4
FILES = (
    (301, "clean", "E", ()),
    (302, "low_cover", "E", ("gst_summary", "credit_report")),
    (303, "overdue", "F", ()),
    (304, "edited_statement", "F", ("application",)),
    (305, "clean", "G", ()),
    (306, "pan_mismatch", "G", ("financials",)),
    (307, "undeclared_loan", "H", ()),
    (308, "bounces", "H", ("credit_report",)),
)
INVOICES = ("clean", "long", "wrong_total", "foreign", "scan")


def _fonts() -> tuple[str, str]:
    """A font with a rupee sign."""
    for folder in ("/usr/share/fonts/truetype/dejavu", "C:/Windows/Fonts"):
        for plain, bold in (("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"), ("arial.ttf", "arialbd.ttf")):
            if (Path(folder) / plain).exists():
                pdfmetrics.registerFont(TTFont("R", str(Path(folder) / plain)))
                pdfmetrics.registerFont(TTFont("RB", str(Path(folder) / bold)))
                return "R", "RB"
    raise RuntimeError("no font with a rupee sign was found")


class Paper:
    def __init__(self, L: str) -> None:
        self.buf, self.L = io.BytesIO(), L
        self.c = Canvas(self.buf, pagesize=A4, invariant=1)
        self.f, self.b = {"E": ("Helvetica", "Helvetica-Bold"), "F": ("Courier", "Courier-Bold"), "G": ("", ""), "H": ("Times-Roman", "Times-Bold")}[L]  # fmt: skip
        if L == "G":
            self.f, self.b = _fonts()
        self.y = H - 50

    def put(self, x: float, s: str, size: float = 9.5, bold: bool = False, right: bool = False, ink: float = 0) -> None:
        self.c.setFont(self.b if bold else self.f, size)
        self.c.setFillGray(ink)
        (self.c.drawRightString if right else self.c.drawString)(x, self.y, s)

    def down(self, d: float = 14) -> None:
        self.y -= d
        if self.y < 50:
            self.c.showPage()
            self.y = H - 50

    def wrap(self, s: str, size: float = 10.5, x: float = 60, width: float = 475) -> None:
        self.c.setFont(self.f, size)
        line = ""
        for word in s.split():
            if self.c.stringWidth(f"{line} {word}", self.f, size) > width:
                self.put(x, line, size)
                self.down(size * 1.4)
                line = word
            else:
                line = f"{line} {word}".strip()
        self.put(x, line, size)
        self.down(size * 1.9)

    def title(self, issuer: str, title: str) -> None:
        if self.L == "E":
            self.c.setFillGray(0.2)
            self.c.rect(40, self.y - 12, W - 80, 30, fill=1, stroke=0)
            self.put(50, title, 14, True, ink=1)
            self.put(W - 50, issuer, 9, right=True, ink=1)
            self.down(38)
        elif self.L == "F":
            for s, size in ((issuer, 11), (title, 10)):
                self.c.setFont(self.b, size)
                self.c.setFillGray(0)
                self.c.drawCentredString(W / 2, self.y, s)
                self.down(15)
            self.down(8)
        elif self.L == "G":
            self.put(50, title, 13, True)
            self.down(16)
            self.put(50, issuer, 8.5, ink=0.4)
            self.down(26)
        else:
            self.put(W - 60, issuer, 10, right=True)
            self.down(26)
            self.put(60, f"Subject: {title}", 11, True)
            self.down(24)

    def pairs(self, rows: list[tuple[str, str]]) -> None:
        if self.L == "E":  # label above value, two to a row, in boxes
            for i in range(0, len(rows), 2):
                for x, (label, value) in zip((40, W / 2), rows[i : i + 2], strict=False):
                    self.c.setStrokeGray(0.6)
                    self.c.rect(x, self.y - 24, (W - 80) / 2, 34)
                    self.put(x + 6, label, 7, ink=0.35)
                    self.y -= 15
                    self.put(x + 6, value, 10.5, True)
                    self.y += 15
                self.down(34)
        elif self.L == "F":  # ruled, with serial numbers
            for i, (label, value) in enumerate(rows, 1):
                self.c.setStrokeGray(0)
                self.c.rect(45, self.y - 5, 505, 17)
                for x in (75, 330):
                    self.c.line(x, self.y - 5, x, self.y + 12)
                self.put(50, f"{i}.", 9)
                self.put(80, label, 9)
                self.put(545, value, 9, right=True)
                self.down(17)
        else:  # G: the value first, its label after it
            for label, value in rows:
                self.put(50, value, 10.5, True)
                self.put(300, label, 9, ink=0.35)
                self.down(19)
        self.down(12)

    def done(self) -> bytes:
        self.c.setFont("Helvetica", 6.5)
        self.c.setFillGray(0.5)
        self.c.drawString(40, 22, "SYNTHETIC TEST DOCUMENT. Not a real person, business or bank.")
        self.c.save()
        return self.buf.getvalue()


def _money(x: float, L: str) -> str:
    s = inr(x)[3:]
    return {"E": f"Rs.{s}/-", "F": f"INR {s}.00", "G": f"₹ {s}", "H": f"Rs {s}"}[L]


def _day(iso: str, L: str) -> str:
    return date.fromisoformat(iso).strftime({"E": "%d.%m.%Y", "F": "%d-%b-%Y", "G": "%d %b %Y", "H": "%d %B %Y"}[L])


def loan_file(n: int, scenario: str, L: str, scanned: tuple[str, ...]) -> tuple[Case, dict[str, bytes]]:
    case, extra = make_case(n, scenario, L)
    t = case.truth
    if L == "G":  # the profit and loss is printed in lakhs with two decimals
        for k in ("sales", "net_profit", "depreciation", "interest"):
            t["financials"][k] = round(t["financials"][k] / 1e5, 2) * 1e5
    a, g, f, k = t["application"], t["gst_summary"], t["financials"], t["credit_report"]
    m = lambda x: _money(x, L)  # noqa: E731
    r: random.Random = extra["rng"]
    out: dict[str, Paper] = {}

    # ------------------------------------------------ application
    p = out["application"] = Paper(L)
    p.title({"E": "Demo Capital", "F": "DEMO FINANCE COMPANY", "G": "Demo Lending Partners", "H": "To: The Manager, Demo Credit Ltd"}[L], {"E": "Loan Application Form", "F": "BUSINESS LOAN APPLICATION", "G": "Loan application", "H": "Application for business loan"}[L])  # fmt: skip
    vals = [a["business_name"], a["pan"], a["gstin"], _day(a["application_date"], L), m(a["loan_amount"]), str(a["tenure_months"]), m(a["declared_emi"]), str(a["years_in_business"])]  # fmt: skip
    if L == "H":
        p.wrap(f"Dated {vals[3]}")
        p.wrap("Dear Sir or Madam, please consider our request. The details are:")
        p.wrap(f"- Firm: {vals[0]}, in this trade since {vals[7]} years", x=75)
        p.wrap(f"- PAN {vals[1]}, GSTIN {vals[2]}", x=75)
        p.wrap(f"- Loan needed: {vals[4]}, to be returned in {vals[5]} monthly instalments", x=75)
        p.wrap(f"- At present we pay EMIs of {vals[6]} in all", x=75)
    else:
        labels = {
            "E": ["Applicant / firm name", "Income tax PAN", "GST identification no.", "Dated", "Amount required", "Repay in (no. of months)", "EMI being paid now, all loans", "Business age in years"],
            "F": ["Name of concern", "P.A.N.", "GSTIN/UIN", "Date", "Finance required", "Period (months)", "Present EMI commitment p.m.", "Age of business (yrs)"],
            "G": ["borrowing entity", "PAN", "GST number", "filed on", "term loan sought", "months to repay", "running EMI, all lenders", "years of trading"],
        }[L]  # fmt: skip
        p.pairs(list(zip(labels, vals, strict=True)))

    # ------------------------------------------------ bank statement
    b = t["bank_statement"]
    p = out["bank_statement"] = Paper(L)
    p.title({"E": "Demo Urban Bank", "F": "DEMO MERCANTILE BANK", "G": "Demo Digital Bank", "H": "Demo Rural Bank"}[L], {"E": "Account Statement", "F": "STATEMENT OF ACCOUNT", "G": "Account statement", "H": "Statement of account"}[L])  # fmt: skip
    s, e = _day(b["period_from"], L), _day(b["period_to"], L)
    if L == "H":
        p.wrap(f"{b['business_name']}, current account ending 7741. Entries of {s} to {e}.")
    else:
        p.pairs({
            "E": [("Account holder", b["business_name"]), ("Account no.", "XXXXXX2290"), ("From", s), ("To", e)],
            "F": [("A/c Name", b["business_name"]), ("A/c No", "XXXXXX8812"), ("Period", f"{s} TO {e}")],
            "G": [("held by", b["business_name"]), ("account", "XXXXXX0457"), ("first day", s), ("last day", e)],
        }[L])  # fmt: skip
    heads = {
        "E": ("Txn date", "Remarks", "Withdrawals", "Deposits", "Running balance"),
        "F": ("DATE", "NARRATION", "DEBIT", "CREDIT", "CLOSING BAL"),
        "G": ("Date", "What", "Money out", "Money in", "Balance"),
        "H": ("Date", "Details", "Debit", "Credit", "Balance"),
    }[L]
    xs = (45, 110, 385, 465, 550)

    def head() -> None:
        for i, (x, h) in enumerate(zip(xs, heads, strict=True)):
            p.put(x, h, 8, True, right=i > 1)
        p.down(13)

    head()
    rows = list(reversed(extra["rows"])) if L == "G" else extra["rows"]
    day = {"E": "%d.%m.%Y", "F": "%d/%m/%y", "G": "%d %b %Y", "H": "%d/%m/%Y"}[L]
    num = lambda x: inr(int(x))[3:] + f"{x % 1:.2f}"[1:]  # noqa: E731
    for on, text, dr, cr, bal in rows:
        if p.y < 64:
            p.c.showPage()
            p.y = H - 50
            head()
        p.put(xs[0], on.strftime(day), 7.5)
        p.put(xs[1], text, 7.5)
        if dr:
            p.put(xs[2], num(dr), 7.5, right=True)
        if cr:
            p.put(xs[3], num(cr), 7.5, right=True)
        p.put(xs[4], num(bal), 7.5, right=True)
        p.y -= 12

    # ------------------------------------------------ GST
    p = out["gst_summary"] = Paper(L)
    p.title({"E": "Return period Dec 2025 to Nov 2026", "F": "FOR THE PERIOD DEC-2025 TO NOV-2026", "G": "December 2025 to November 2026", "H": "Demo Tax Consultants"}[L], {"E": "GST Return Summary", "F": "GST TURNOVER STATEMENT", "G": "GST summary", "H": "GST turnover of our client"}[L])  # fmt: skip
    tax = g["turnover"] * 0.18
    gross = g["turnover"] + tax
    if L == "E":
        p.pairs([("Trade name", g["business_name"]), ("GST identification no.", g["gstin"]), ("Aggregate value of supplies, excluding GST", m(g["turnover"])), ("Invoice value, including GST", m(gross)), ("CGST", m(tax / 2)), ("SGST", m(tax / 2))])  # fmt: skip
    elif L == "F":
        p.pairs([("Name", g["business_name"]), ("GSTIN/UIN", g["gstin"]), ("Gross sales (incl. tax)", m(gross)), ("Less: output tax", m(tax)), ("Net taxable sales", m(g["turnover"]))])  # fmt: skip
    elif L == "G":
        p.pairs([("registered business", g["business_name"]), ("GST number", g["gstin"]), ("billed, tax included", m(gross)), ("tax", m(tax)), ("billed, before tax", m(g["turnover"]))])  # fmt: skip
    else:
        p.wrap(f"Our client {g['business_name']} (GSTIN {g['gstin']}) billed {m(gross)} in twelve months. This includes GST of {m(tax)}. The turnover without GST is therefore {m(g['turnover'])}.")  # fmt: skip

    # ------------------------------------------------ profit and loss
    p = out["financials"] = Paper(L)
    p.title({"E": "Year ended 31.03.2026", "F": f["business_name"], "G": f["business_name"], "H": "Demo & Associates, Accountants"}[L], {"E": "Profit & Loss Account", "F": "PROFIT AND LOSS A/C FOR THE YEAR ENDED 31-MAR-2026", "G": "Statement of profit and loss", "H": "Results for the year to 31 March 2026"}[L])  # fmt: skip
    taxes = round(f["net_profit"] * 0.3)
    before = f["net_profit"] + taxes
    other = round(f["sales"] * 0.004)
    cost = f["sales"] + other - before - f["depreciation"] - f["interest"]
    if L == "E":
        p.pairs([("Firm", f["business_name"]), ("Turnover, net of GST", m(f["sales"])), ("Other income", m(other)), ("Purchases and expenses", m(cost)), ("Finance charges", m(f["interest"])), ("Depreciation", m(f["depreciation"])), ("Profit before tax", m(before)), ("Provision for tax", m(taxes)), ("Profit after tax", m(f["net_profit"]))])  # fmt: skip
    elif L == "F":
        p.pairs([("Sale of goods", m(f["sales"])), ("Other income", m(other)), ("Purchases and expenses", m(cost)), ("Interest to bank", m(f["interest"])), ("Depreciation", m(f["depreciation"])), ("Profit before tax", m(before)), ("Income tax", m(taxes)), ("Net profit c/o to capital account", m(f["net_profit"]))])  # fmt: skip
    elif L == "G":
        p.put(545, "₹ in lakhs", 8.5, right=True)
        p.down(16)
        for x, h in ((50, "Particulars"), (330, "Note"), (440, "2024-25"), (545, "2025-26")):
            p.put(x, h, 9.5, True, right=x > 50)
        p.down(20)
        lakh = lambda x: f"{x / 1e5:.2f}"  # noqa: E731
        for i, (label, x) in enumerate((("Revenue from operations", f["sales"]), ("Other income", other), ("Purchases and expenses", cost), ("Finance costs", f["interest"]), ("Depreciation expense", f["depreciation"]), ("Profit before tax", before), ("Tax expense", taxes), ("Profit for the year", f["net_profit"])), 14):  # fmt: skip
            p.put(50, label)
            p.put(330, str(i), right=True)
            p.put(440, lakh(x * r.uniform(0.72, 0.93)), right=True)
            p.put(545, lakh(x), right=True)
            p.down(19)
    else:
        p.wrap(f"Accounts of {f['business_name']}")
        p.wrap(f"Sales came to {m(f['sales'])}, with other income of {m(other)}.")
        p.wrap(f"After interest of {m(f['interest'])} and depreciation of {m(f['depreciation'])}, profit before tax was {m(before)}. Tax takes {m(taxes)}, which leaves a net profit of {m(f['net_profit'])}.")  # fmt: skip

    # ------------------------------------------------ credit report
    p = out["credit_report"] = Paper(L)
    p.title({"E": "Demo Bureau", "F": "DEMO CREDIT INFORMATION", "G": "Demo Score Services", "H": "Demo Ratings Bureau"}[L], {"E": "Commercial Credit Report", "F": "CREDIT REPORT", "G": "Credit report", "H": "Credit report on your firm"}[L])  # fmt: skip
    if L == "E":
        p.pairs([("Entity", k["business_name"]), ("Bureau score", str(k["score"])), ("Obligations per month", m(k["active_emi"])), ("Past dues", m(k["overdue"])), ("Highest loan taken", m(k["active_emi"] * 31)), ("Live accounts", "1")])  # fmt: skip
    elif L == "F":
        p.pairs([("Borrower", k["business_name"]), ("Score (300-900)", str(k["score"])), ("Accounts live", "1"), ("EMI per month", m(k["active_emi"])), ("Balance outstanding", m(k["active_emi"] * 17)), ("Amount in arrears", m(k["overdue"]))])  # fmt: skip
    elif L == "G":
        p.pairs([("reported entity", k["business_name"]), ("score out of 900", str(k["score"])), ("monthly instalments", m(k["active_emi"])), ("still to be repaid", m(k["active_emi"] * 17)), ("unpaid after due date", m(k["overdue"]))])  # fmt: skip
    else:
        p.wrap(f"{k['business_name']} scores {k['score']}. One loan is running, with an instalment of {m(k['active_emi'])} each month and {m(k['active_emi'] * 17)} still to be repaid. Payments late today: {m(k['overdue'])}.")  # fmt: skip

    files = {x: y.done() for x, y in out.items()}
    for x in scanned:
        files[x] = scan(files[x], n)
    case.scanned = list(scanned)
    return case, files


def invoice(L: str, kind: str) -> tuple[Invoice, bytes]:
    inv, _ = make_invoice(400 + "EFGH".index(L) * 10 + INVOICES.index(kind), "A", kind)
    inv.id, inv.layout = f"IN-{L}-{kind}", L
    t = inv.truth
    usd = t["currency"] == "USD"
    p = Paper(L)
    half = t["tax"] / 2
    amt = lambda x: inr(int(x + 1e-9))[3:] + f"{round(x * 100) % 100 / 100:.2f}"[1:]  # noqa: E731
    sign = {"E": "$" if usd else "Rs.", "F": "USD " if usd else "INR ", "G": "$ " if usd else "₹ ", "H": "US$ " if usd else "Rs "}[L]  # fmt: skip
    m = lambda x: sign + amt(x)  # noqa: E731
    day = _day(t["invoice_date"], L)
    if L == "E":
        p.title("Original", "Tax Invoice")
        p.pairs([("Supplier", t["seller"]), ("Bill to", t["buyer"]), ("Supplier GSTIN", t["seller_gstin"]), ("Customer GSTIN", t["buyer_gstin"]), ("Invoice no.", t["invoice_number"]), ("Date", day)])  # fmt: skip
        cols = (
            ("S.No", 45, 0),
            ("Item", 80, 0),
            ("Qty", 350, 1),
            ("Unit", 385, 1),
            ("Rate", 455, 1),
            ("Amount", 545, 1),
        )
        totals = [
            ("Sub-total", m(t["subtotal"])),
            ("CGST", m(half)),
            ("SGST", m(half)),
            ("Invoice total", m(t["total"])),
        ]
    elif L == "F":
        p.title(t["seller"], "TAX INVOICE")
        p.put(45, f"GSTIN/UIN: {t['seller_gstin']}", 9)
        p.put(330, f"Invoice No.: {t['invoice_number']}", 9)
        p.down()
        p.put(45, f"Buyer: {t['buyer']}", 9)
        p.put(330, f"Dated: {day}", 9)
        p.down()
        p.put(45, f"GSTIN/UIN: {t['buyer_gstin']}", 9)
        p.down(24)
        cols = (("Sl", 45, 0), ("Description", 75, 0), ("HSN/SAC", 350, 1), ("Quantity", 410, 1), ("Rate", 465, 1), ("Amount", 550, 1))  # fmt: skip
        totals = [("Taxable value", m(t["subtotal"])), ("Output IGST 18%", m(t["tax"])), ("Total", m(t["total"]))]
    elif L == "G":
        p.title(f"{t['invoice_number']}, {day}", "Invoice")
        p.pairs([("sold by", t["seller"]), ("GST of seller", t["seller_gstin"]), ("sold to", t["buyer"]), ("GST of buyer", t["buyer_gstin"])])  # fmt: skip
        cols = (("Details", 50, 0), ("Qty", 340, 1), ("Price", 430, 1), ("Total", 545, 1))
        totals = [("Before tax", m(t["subtotal"])), ("GST", m(t["tax"])), ("To pay", m(t["total"]))]
    else:
        p.put(60, "Sales Invoice", 12, True)
        p.down(22)
        p.wrap(f"No. {t['invoice_number']}, dated {day}")
        p.wrap(f"From: {t['seller']}, GSTIN {t['seller_gstin']}")
        p.wrap(f"To: {t['buyer']}, GSTIN {t['buyer_gstin']}")
        cols = (("Particulars", 60, 0), ("Quantity", 340, 1), ("Rate", 430, 1), ("Amount", 545, 1))
        totals = [("Value of goods", m(t["subtotal"])), ("GST at 18%", m(t["tax"])), ("Amount payable", m(t["total"]))]

    def head() -> None:
        for name, x, right in cols:
            p.put(x, name, 8.5, True, right=bool(right))
        p.down(14)

    head()
    for i, line in enumerate(inv.lines, 1):
        if p.y < 80:
            p.c.showPage()
            p.y = H - 50
            head()
        cells = {"S.No": str(i), "Sl": str(i), "Item": line["text"], "Description": line["text"], "Details": line["text"], "Particulars": line["text"], "Qty": str(line["qty"]), "Quantity": f"{line['qty']} Nos" if L == "F" else str(line["qty"]), "Unit": "pcs", "HSN/SAC": "4819", "Rate": amt(line["rate"]), "Price": amt(line["rate"]), "Amount": amt(line["amount"]), "Total": amt(line["amount"])}  # fmt: skip
        text = line["text"]
        for name, x, right in cols:
            value = cells[name]
            if value == text and len(text) > 44:
                cut = text[:44].rfind(" ")
                value = text[:cut]
            p.put(x, value, 8, right=bool(right))
        p.y -= 11
        if len(text) > 44:
            p.put(cols[1][1] if L in "EF" else cols[0][1], text[text[:44].rfind(" ") + 1 :], 8)
            p.y -= 11
    p.down(14)
    if p.y < 130:
        p.c.showPage()
        p.y = H - 60
    for label, value in totals:
        p.put(330, label, 9.5, label == totals[-1][0])
        p.put(545, value, 9.5, label == totals[-1][0], right=True)
        p.down(16)
    data = p.done()
    return inv, scan(data, 500 + "EFGH".index(L)) if kind == "scan" else data


def locked_files() -> list[tuple[Case, dict[str, bytes]]]:
    return [loan_file(*x) for x in FILES]


def locked_invoices() -> list[tuple[Invoice, bytes]]:
    return [invoice(L, kind) for L in "EFGH" for kind in INVOICES]
