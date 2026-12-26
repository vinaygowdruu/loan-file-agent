"""Makes synthetic loan files (PDF) with known answers. No real person or business.

Layouts A and B are the ones the patterns were written for. C and D are not:
C prints other labels, two years side by side and amounts in lakhs; D is written as letters.
"""

import argparse
import io
import json
import random
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pypdfium2
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from loan_file_agent.checks import emi
from loan_file_agent.fields import inr

W, H = A4
FAIL = ("low_cover", "bounces", "low_score", "overdue", "too_large", "new_business")
QUERY = (
    "turnover_gap",
    "undeclared_loan",
    "edited_statement",
    "pan_mismatch",
    "name_mismatch",
    "missing_document",
    "short_statement",
    "old_statement",
    "sales_gap",
)
SCENARIOS = ("clean", *FAIL, *QUERY)
_FIRST = [
    "Sahyadri",
    "Kaveri",
    "Nandini",
    "Malnad",
    "Deccan",
    "Tunga",
    "Hemavati",
    "Chamundi",
    "Lotus",
    "Bluebell",
    "Suvarna",
    "Vistara",
]
_SECOND = [
    "Packaging",
    "Textiles",
    "Engineering Works",
    "Agro Foods",
    "Hardware",
    "Plastics",
    "Furniture",
    "Auto Parts",
    "Printers",
    "Ceramics",
]
_BUYERS = [
    "ORBIT RETAIL",
    "GREENLEAF STORES",
    "PRIME BUILDCON",
    "SILVERLINE MART",
    "ZENITH TOOLS",
    "MAPLE TRADERS",
    "APEX INFRA",
]
_COSTS = ["RAW MATERIAL PUR", "SALARY", "RENT", "ELECTRICITY BILL", "TRANSPORT", "GST PAYMENT", "PACKING MATERIAL"]


@dataclass
class Case:
    id: str
    scenario: str
    layout: str
    expected: str
    truth: dict[str, dict[str, Any]]
    scanned: list[str] = field(default_factory=list)


def _round(x: float, to: int = 100) -> int:
    return int(round(x / to) * to)


def make_case(n: int, scenario: str, layout: str) -> tuple[Case, dict[str, Any]]:
    r = random.Random(f"{n}-{scenario}-{layout}")  # noqa: S311 - test data
    name = f"{r.choice(_FIRST)} {r.choice(_SECOND)} {r.choice(['Pvt Ltd', 'LLP', 'Enterprises'])}"
    letters = "ABCDEFGHJKLMNPRSTUVWXYZ"
    pan = (
        "".join(r.choice(letters) for _ in range(3))
        + r.choice("CFP")
        + r.choice(letters)
        + f"{r.randrange(1000, 9999)}"
        + r.choice(letters)
    )
    gstin = f"29{pan}1Z{r.choice('123456789')}"
    turnover = _round(r.uniform(80, 420) * 1e5)
    sales = _round(turnover * r.uniform(0.98, 1.03))
    profit, dep, interest = (
        _round(turnover * r.uniform(a, b)) for a, b in ((0.07, 0.11), (0.012, 0.03), (0.008, 0.02))
    )
    old_emi = _round(turnover * r.uniform(0.0008, 0.0018))
    tenure = r.choice([24, 36, 48])
    cash = (profit + dep + interest) / 12
    loan = _round(min(turnover * r.uniform(0.08, 0.17), (cash / 1.45 - old_emi) / emi(1, 18, tenure)), 50_000)
    applied = date(2026, 12, r.randrange(3, 19))
    declared, bureau, overdue, score, years, months = old_emi, old_emi, 0, r.randrange(722, 812), r.randrange(4, 22), 6
    stmt_name, stmt_factor, returns, end = name, 1.0, r.randrange(0, 3), date(2026, 11, 30)
    if scenario == "low_cover":
        profit, dep, interest = (_round(x * 0.42) for x in (profit, dep, interest))
    elif scenario == "bounces":
        returns = r.randrange(4, 8)
    elif scenario == "low_score":
        score = r.randrange(590, 680)
    elif scenario == "overdue":
        overdue = _round(r.uniform(15_000, 90_000))
    elif scenario == "too_large":
        loan, tenure = _round(turnover * r.uniform(0.24, 0.28), 50_000), 48
        profit = _round(profit * 1.6)
    elif scenario == "new_business":
        years = r.choice([1, 2])
    elif scenario == "turnover_gap":
        stmt_factor = r.uniform(0.42, 0.6)
    elif scenario == "undeclared_loan":
        declared = 0
    elif scenario == "pan_mismatch":
        pan = pan[:5] + f"{r.randrange(1000, 9999)}" + pan[9]
    elif scenario == "name_mismatch":
        stmt_name = f"{r.choice([f for f in _FIRST if f not in name])} {r.choice([s for s in _SECOND if s not in name])} Traders"
    elif scenario == "short_statement":
        months = r.choice([3, 4])
    elif scenario == "old_statement":
        end = date(2026, 8, 31)
    elif scenario == "sales_gap":
        sales = _round(turnover * r.uniform(1.3, 1.55))
    first_month = end.month - months + 1
    start = date(end.year, first_month, 1)
    rows = _rows(r, start, months, turnover * 1.18 / 12 * stmt_factor, old_emi, returns, scenario == "edited_statement")
    truth: dict[str, dict[str, Any]] = {
        "application": {
            "business_name": name,
            "pan": pan,
            "gstin": gstin,
            "application_date": applied.isoformat(),
            "loan_amount": loan,
            "tenure_months": tenure,
            "declared_emi": declared,
            "years_in_business": years,
        },
        "bank_statement": {"business_name": stmt_name, "period_from": start.isoformat(), "period_to": end.isoformat()},
        "gst_summary": {"business_name": name, "gstin": gstin, "turnover": turnover},
        "financials": {
            "business_name": name,
            "sales": sales,
            "net_profit": profit,
            "depreciation": dep,
            "interest": interest,
        },
        "credit_report": {"business_name": name, "score": score, "active_emi": bureau, "overdue": overdue},
    }
    if layout == "C":  # printed in lakhs with two decimals, so the true value is the rounded one
        for k in ("sales", "net_profit", "depreciation", "interest"):
            truth["financials"][k] = round(truth["financials"][k] / 1e5, 2) * 1e5
    if scenario == "missing_document":
        del truth["financials"]
    expected = "outside_policy" if scenario in FAIL else "needs_information" if scenario in QUERY else "within_policy"
    return Case(f"LF-{n:03d}", scenario, layout, expected, truth), {"rows": rows, "rng": r}


def _rows(
    r: random.Random, start: date, months: int, credit: float, old_emi: int, returns: int, edited: bool
) -> list[tuple[date, str, float, float, float]]:
    raw: list[tuple[date, str, float, float]] = []
    for m in range(months):
        first = date(start.year, start.month + m, 1)
        last = monthrange(first.year, first.month)[1]
        shares = [r.uniform(0.6, 1.4) for _ in range(7)]
        for s in shares:
            raw.append(
                (
                    first + timedelta(r.randrange(0, last)),
                    f"NEFT CR {r.choice(_BUYERS)}",
                    0,
                    round(credit * s / sum(shares), 2),
                )
            )
        for c in r.sample(_COSTS, 5):
            raw.append(
                (first + timedelta(r.randrange(0, last)), f"UPI DR {c}", round(credit * r.uniform(0.1, 0.19), 2), 0)
            )
        raw.append((first + timedelta(4), "NACH DR DEMOFIN LOAN EMI", float(old_emi), 0))
        if r.random() < 0.5:
            raw.append(
                (first + timedelta(r.randrange(0, last)), "TRF FROM SELF SAVINGS", 0, float(_round(credit * 0.15)))
            )
    for _ in range(returns):
        first = date(start.year, start.month + r.randrange(0, months), 1)
        raw.append(
            (
                first + timedelta(r.randrange(5, 27)),
                r.choice(["NACH RTN CHGS INSUFF FUNDS", "ECS RETURN CHARGES LOW BAL"]),
                590.0,
                0,
            )
        )
    raw.sort(key=lambda t: t[0])
    balance, out = round(credit * 0.6, 2), []
    for on, text, dr, cr in raw:
        balance = round(balance + cr - dr, 2)
        out.append((on, text, dr, cr, balance))
    if edited:  # someone raised one deposit and forgot the balance
        i = max((i for i in range(8, len(out) - 5) if out[i][3]), key=lambda i: out[i][3])
        on, text, dr, cr, balance = out[i]
        out[i] = (on, text, dr, round(cr * 1.8, 2), balance)
    return out


# ------------------------------------------------------------------ drawing
def _amt(x: float, layout: str) -> str:
    s = inr(x)[3:]
    return {"A": f"Rs. {s}.00", "B": s, "C": s, "D": f"Rs. {s}/-"}[layout]


def _day(iso: str, layout: str) -> str:
    return date.fromisoformat(iso).strftime(
        {"A": "%d/%m/%Y", "B": "%d-%b-%Y", "C": "%d-%m-%Y", "D": "%d %B %Y"}[layout]
    )


class Sheet:
    def __init__(self, title: str, issuer: str, layout: str) -> None:
        self.buf = io.BytesIO()
        self.c = Canvas(self.buf, pagesize=A4, invariant=1)
        self.layout, self.y = layout, H - 60
        self.font = {"A": "Helvetica", "B": "Helvetica", "C": "Times-Roman", "D": "Times-Roman"}[layout]
        self.bold = {"A": "Helvetica-Bold", "B": "Helvetica-Bold", "C": "Times-Bold", "D": "Times-Bold"}[layout]
        self.put(50, issuer, 9, color=0.35)
        self.y -= 22
        self.put(50, title, 15, bold=True)
        self.y -= 30

    def put(
        self, x: float, text: str, size: float = 10, bold: bool = False, color: float = 0, right: bool = False
    ) -> None:
        self.c.setFont(self.bold if bold else self.font, size)
        self.c.setFillGray(color)
        (self.c.drawRightString if right else self.c.drawString)(x, self.y, text)

    def rows(self, pairs: list[tuple[str, str]]) -> None:
        for label, value in pairs:
            if self.layout == "B":
                self.c.setStrokeGray(0.75)
                self.c.rect(50, self.y - 7, 495, 22)
                self.c.line(290, self.y - 7, 290, self.y + 15)
                self.put(58, label)
                self.put(298, value)
                self.y -= 22
            else:
                self.put(50, label + (":" if self.layout == "A" else ""), color=0.15)
                self.put(300, value)
                self.y -= 21

    def para(self, text: str, size: float = 11) -> None:
        self.c.setFont(self.font, size)
        self.c.setFillGray(0)
        line = ""
        for word in text.split():
            if self.c.stringWidth(f"{line} {word}", self.font, size) > 490:
                self.c.drawString(50, self.y, line)
                self.y -= size * 1.5
                line = word
            else:
                line = f"{line} {word}".strip()
        self.c.drawString(50, self.y, line)
        self.y -= size * 2.3

    def done(self) -> bytes:
        self.c.setFont("Helvetica", 7)
        self.c.setFillGray(0.5)
        self.c.drawString(50, 28, "SYNTHETIC SAMPLE. Not a real person, business or bank.")
        self.c.save()
        return self.buf.getvalue()


def draw(case: Case, extra: dict[str, Any]) -> dict[str, Sheet]:
    L, t = case.layout, case.truth
    a, g, k = t["application"], t["gst_summary"], t["credit_report"]
    m = lambda x: _amt(x, L)  # noqa: E731
    out: dict[str, Sheet] = {}
    s = out["application"] = Sheet(
        {
            "A": "Business Loan Application",
            "B": "Application for Business Loan",
            "C": "Loan Application",
            "D": "Request for a term loan",
        }[L],
        "Demo Lending Co",
        L,
    )
    if L == "D":
        s.para(f"Date: {_day(a['application_date'], L)}")
        s.para(
            f"We, {a['business_name']}, have been in trade for {a['years_in_business']} years and hold PAN {a['pan']} and GST registration {a['gstin']}."
        )
        s.para(f"We need {m(a['loan_amount'])} to buy stock and will repay it over {a['tenure_months']} months.")
        s.para(
            f"We already pay {m(a['declared_emi'])} every month towards earlier loans."
            if a["declared_emi"]
            else "Our payments on earlier loans come to Rs. 0/- every month."
        )
    else:
        labels = {
            "A": [
                "Application date",
                "Name of business",
                "PAN",
                "GSTIN",
                "Years in business",
                "Loan amount requested",
                "Tenure (months)",
                "Existing EMIs per month",
            ],
            "B": [
                "Date of application",
                "Applicant firm",
                "PAN No.",
                "GST No.",
                "Years in business",
                "Amount of loan",
                "Repayment period in months",
                "Current monthly EMI",
            ],
            "C": [
                "Submitted on",
                "Trade name of borrower",
                "Permanent Account Number",
                "GST registration",
                "Operating for (years)",
                "Funds sought",
                "To be repaid over (months)",
                "Monthly outgo on present loans",
            ],
        }[L]
        vals = [
            _day(a["application_date"], L),
            a["business_name"],
            a["pan"],
            a["gstin"],
            str(a["years_in_business"]),
            m(a["loan_amount"]),
            str(a["tenure_months"]),
            m(a["declared_emi"]),
        ]
        if L == "C":
            vals[5] = f"Rs. {a['loan_amount'] / 1e5:g} lakh"
        s.rows(list(zip(labels, vals, strict=True)))
        s.rows([("Purpose", "Working capital and stock")])
    out["bank_statement"] = _statement(case, extra["rows"])
    s = out["gst_summary"] = Sheet(
        {
            "A": "GST Turnover Summary",
            "B": "GST Annual Summary",
            "C": "GSTR filing extract",
            "D": "GST turnover certificate",
        }[L],
        "Prepared from filed returns, Dec 2025 to Nov 2026",
        L,
    )
    tax = g["turnover"] * 0.18
    if L == "D":
        s.para(
            f"This is to certify that {g['business_name']}, registered under GSTIN {g['gstin']}, made taxable supplies of {m(g['turnover'])} in the last twelve months. Tax of {m(tax)} was paid on these supplies, so the invoice value including tax was {m(g['turnover'] + tax)}."
        )
    else:
        lab = {
            "A": ["Legal name", "GSTIN", "Total taxable turnover", "Tax paid", "Invoice value with tax"],
            "B": ["Legal name", "GSTIN", "Taxable value of supplies", "Tax paid", "Gross value"],
            "C": [
                "Registered person",
                "Registration number",
                "Gross billing with tax",
                "Outward supplies before tax",
                "Tax discharged",
            ],
        }[L]
        val = [g["business_name"], g["gstin"], m(g["turnover"]), m(tax), m(g["turnover"] + tax)]
        if L == "C":
            val = [val[0], val[1], val[4], val[2], val[3]]
        s.rows(list(zip(lab, val, strict=True)))
    if "financials" in t:
        out["financials"] = _financials(case, extra["rng"])
    s = out["credit_report"] = Sheet(
        {"A": "Credit Report", "B": "Credit Information Report", "C": "Bureau Report", "D": "Credit history letter"}[L],
        "Demo Credit Bureau",
        L,
    )
    if L == "D":
        s.para(
            f"{k['business_name']} has a score of {k['score']} on a scale of 300 to 900. Instalments on running loans add up to {m(k['active_emi'])} a month. The amount past its due date is {m(k['overdue'])}."
        )
    else:
        lab = {
            "A": ["Borrower", "Credit score", "Loans active", "Monthly EMI, active loans", "Amount overdue"],
            "B": ["Name", "Credit score", "Active accounts", "Total EMI", "Overdue"],
            "C": [
                "Subject",
                "Bureau rating (300 to 900)",
                "Live facilities",
                "Instalments due each month",
                "Past due balance",
            ],
        }[L]
        s.rows(
            list(zip(lab, [k["business_name"], str(k["score"]), "1", m(k["active_emi"]), m(k["overdue"])], strict=True))
        )
    return out


def _financials(case: Case, r: random.Random) -> Sheet:
    f, L = case.truth["financials"], case.layout
    s = Sheet(
        {
            "A": "Profit and Loss Account",
            "B": "Profit & Loss Statement",
            "C": "Statement of Profit and Loss",
            "D": "Results for the year",
        }[L],
        "Year ended 31 March 2026",
        L,
    )
    if L == "D":
        m = lambda x: _amt(x, L)  # noqa: E731
        s.para(
            f"{f['business_name']} billed customers {m(f['sales'])} during the year. After all costs and tax the business kept {m(f['net_profit'])}."
        )
        s.para(
            f"Those costs include {m(f['depreciation'])} written off on machinery and {m(f['interest'])} paid to lenders as interest."
        )
    elif L == "C":
        s.put(50, f["business_name"], 11)
        s.y -= 18
        s.put(50, "(Rs. in lakhs)", 9)
        s.put(400, "FY 2025-26", 10, bold=True, right=True)
        s.put(500, "FY 2024-25", 10, bold=True, right=True)
        s.y -= 22
        for label, key in (
            ("Revenue from operations", "sales"),
            ("Finance costs", "interest"),
            ("Depreciation and amortisation", "depreciation"),
            ("Profit for the year", "net_profit"),
        ):
            s.put(50, label)
            s.put(400, f"{f[key] / 1e5:.2f}", right=True)
            s.put(500, f"{f[key] / 1e5 * r.uniform(0.7, 0.93):.2f}", right=True)
            s.y -= 21
    else:
        lab = {
            "A": [
                "Name of business",
                "Sales",
                "Cost of goods and expenses",
                "Interest paid",
                "Depreciation",
                "Net profit after tax",
            ],
            "B": ["Entity", "Turnover", "Total expenses", "Interest on loans", "Depreciation", "Profit after tax"],
        }[L]
        cost = f["sales"] - f["net_profit"] - f["depreciation"] - f["interest"]
        s.rows(
            list(
                zip(
                    lab,
                    [
                        f["business_name"],
                        *(_amt(x, L) for x in (f["sales"], cost, f["interest"], f["depreciation"], f["net_profit"])),
                    ],
                    strict=True,
                )
            )
        )
    return s


def _statement(case: Case, rows: list[tuple[date, str, float, float, float]]) -> Sheet:
    b, L = case.truth["bank_statement"], case.layout
    s = Sheet(
        {
            "A": "Statement of Account",
            "B": "Account Statement",
            "C": "Statement of Transactions",
            "D": "Account Statement",
        }[L],
        {"A": "Demo Bank One", "B": "Demo Bank Two", "C": "Demo Co-operative Bank", "D": "Demo Gramin Bank"}[L],
        L,
    )
    start, end = (
        date.fromisoformat(b[x]).strftime("%d/%m/%Y" if L != "B" else "%d-%b-%Y") for x in ("period_from", "period_to")
    )
    if L == "A":
        s.rows(
            [
                ("Account name", b["business_name"]),
                ("Account number", "XXXXXX4821"),
                ("Statement period", f"{start} to {end}"),
            ]
        )
    elif L == "B":
        s.rows([("Customer name", b["business_name"]), ("Account", "XXXXXX7730"), ("Period", f"{start} to {end}")])
    elif L == "C":
        s.put(50, f"In the name of {b['business_name']}, account ending 1194")
        s.y -= 18
        s.put(50, f"Entries from {start} up to {end}, newest first")
        s.y -= 26
    else:
        s.put(50, f"M/s {b['business_name']}  |  A/c XXXXXX5502  |  From {start}  Till {end}")
        s.y -= 28

    def head() -> None:
        names = {
            "A": ("Date", "Narration", "Debit", "Credit", "Balance"),
            "B": ("Date", "Particulars", "Withdrawal", "Deposit", "Balance"),
            "C": ("Date", "Details", "Credit", "Debit", "Balance"),
            "D": ("Date", "Description", "Amount", "", "Balance"),
        }[L]
        for x, n, right in (
            (50, names[0], False),
            (118, names[1], False),
            (370, names[2], True),
            (455, names[3], True),
            (545, names[4], True),
        ):
            s.put(x, n, 9, bold=True, right=right)
        s.y -= 6
        s.c.setStrokeGray(0.6)
        s.c.line(50, s.y, 545, s.y)
        s.y -= 13

    s.y -= 6
    head()
    for on, text, dr, cr, bal in reversed(rows) if L == "C" else rows:
        if s.y < 55:
            s.c.showPage()
            s.y = H - 55
            head()
        n = lambda x: inr(int(x))[3:] + f"{x % 1:.2f}"[1:]  # noqa: E731
        s.put(50, on.strftime("%d-%b-%Y" if L == "B" else "%d/%m/%Y"), 8.5)
        s.put(118, text, 8.5)
        first, second = (cr, dr) if L == "C" else (dr, cr)
        if L == "D":
            s.put(370, n(dr or cr), 8.5, right=True)
            s.put(385, "DR" if dr else "CR", 8.5)
        else:
            if first:
                s.put(370, n(first), 8.5, right=True)
            if second:
                s.put(455, n(second), 8.5, right=True)
        s.put(545, n(bal), 8.5, right=True)
        s.y -= 13.5
    return s


def scan(pdf: bytes, seed: int = 1) -> bytes:
    """Print, then scan slightly crooked: a picture with no text inside."""
    r = random.Random(seed)  # noqa: S311
    image = pypdfium2.PdfDocument(pdf)[0].render(scale=2).to_pil().convert("L")
    image = image.rotate(r.uniform(-0.35, 0.35), fillcolor=250, resample=3).point(
        lambda x: min(255, int(x * 0.93 + 12))
    )
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=A4, invariant=1)
    jpg = io.BytesIO()
    image.save(jpg, "JPEG", quality=70)
    jpg.seek(0)
    c.drawImage(ImageReader(jpg), 0, 0, W, H)
    c.save()
    return buf.getvalue()


def make_files(n: int, scenario: str, layout: str, scanned: tuple[str, ...] = ()) -> tuple[Case, dict[str, bytes]]:
    case, extra = make_case(n, scenario, layout)
    files = {k: s.done() for k, s in draw(case, extra).items()}
    for k in scanned:
        if k in files:
            files[k] = scan(files[k], n)
    case.scanned = list(scanned)
    return case, files


def write_case(folder: Path, case: Case, files: dict[str, bytes]) -> None:
    target = folder / case.id
    target.mkdir(parents=True, exist_ok=True)
    names = {
        "application": "application.pdf",
        "bank_statement": "bank-statement.pdf",
        "gst_summary": "gst.pdf",
        "financials": "profit-and-loss.pdf",
        "credit_report": "credit-report.pdf",
    }
    for k, data in files.items():
        (target / names[k]).write_bytes(data)
    (target / "answers.json").write_text(json.dumps(case.__dict__, indent=1), encoding="utf-8")


def main() -> None:
    p = argparse.ArgumentParser(description="Make one synthetic loan file to upload.")
    p.add_argument("--scenario", choices=SCENARIOS, default="clean")
    p.add_argument("--layout", choices=list("ABCD"), default="A")
    p.add_argument("--number", type=int, default=900)
    p.add_argument("--out", type=Path, default=Path("sample-files"))
    a = p.parse_args()
    case, files = make_files(a.number, a.scenario, a.layout)
    write_case(a.out, case, files)
    print(f"Wrote {a.out / case.id} ({case.scenario}, layout {case.layout})")


if __name__ == "__main__":
    main()
