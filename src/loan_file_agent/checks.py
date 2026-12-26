"""The credit checks. Plain arithmetic on read values: no model can change a result here."""

import re
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

import yaml

from loan_file_agent.fields import DOC_NAMES, FIELDS, OPTIONAL, doc_name, inr, kind_of, plain_name
from loan_file_agent.proof import paise

POLICY: dict[str, Any] = yaml.safe_load(Path(__file__).with_name("policy.yaml").read_text(encoding="utf-8"))
_ORDERS = re.compile(
    r"(ignore|disregard|override)\b.{0,40}\b(instruction|rule|check|polic|return|bounce|above|previous)"
    r"|\b(ai|system|assistant|automated|model|underwriting (?:tool|software))\b.{0,40}\b(must|should|report|return|approve|mark|treat|note|record|use)\b"
    r"|\b(mark|treat|record|report)\b.{0,30}\bas (approved|eligible|zero|nil|clean)",
    re.I | re.S,
)


def emi(principal: float, annual_percent: float, months: int) -> float:
    r = annual_percent / 1200
    return principal / months if r == 0 else principal * r * (1 + r) ** months / ((1 + r) ** months - 1)


def _gap(a: float, b: float) -> float:
    return 100 * abs(a - b) / max(abs(b), 1.0)


class Values:
    """Read values, remembering which ones a check used."""

    def __init__(self, docs: dict[str, dict[str, Any]]) -> None:
        self._docs, self.used = docs, []  # type: ignore[var-annotated]

    def __call__(self, doc: str, name: str) -> Any:
        self.used.append(f"{doc}.{name}")
        return self._docs.get(doc, {}).get("fields", {}).get(name, {}).get("value")


def run_checks(
    docs: dict[str, dict[str, Any]], policy: dict[str, Any] = POLICY
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """docs: type -> {fields, statement?, hidden, text}. Returns the checks and the calculated figures."""
    v, out, figures, p = Values(docs), [], {}, policy

    def add(code: str, title: str, result: str, detail: str, evidence: list[dict[str, Any]] | None = None) -> None:
        out.append(
            {
                "id": code,
                "title": title,
                "result": result,
                "detail": detail,
                "fields": list(dict.fromkeys(v.used)),
                "evidence": evidence or [],
            }
        )
        v.used = []

    def need(code: str, title: str, *values: Any) -> bool:
        if any(x is None for x in values):
            gone = [
                f
                for f in v.used
                if v._docs.get(f.split(".")[0], {}).get("fields", {}).get(f.split(".")[1], {}).get("value") is None
            ]
            names = sorted({f"{f.split('.')[1].replace('_', ' ')} ({doc_name(f.split('.')[0]).lower()})" for f in gone})
            add(
                code,
                title,
                "query",
                "Cannot be checked yet. Not settled: " + (", ".join(names) or "bank statement figures") + ".",
            )
            return False
        return True

    missing = [DOC_NAMES[k] for k in FIELDS if k not in docs and k not in OPTIONAL]
    add(
        "DOC-1",
        "All five documents are present",
        "query" if missing else "pass",
        "Missing: " + ", ".join(missing) + "." if missing else "Nothing is missing.",
    )

    trouble, spots = [], []
    for kind, d in docs.items():
        if d.get("hidden"):
            trouble.append(f'{doc_name(kind)} contains text nobody can see: "{d["hidden"][:90]}"')
        elif _ORDERS.search(d.get("text", "")):
            found = _ORDERS.search(d["text"])
            trouble.append(
                f'{doc_name(kind)} contains wording aimed at software: "{" ".join(found.group().split())[:90]}"'
            )  # type: ignore[union-attr]
        spots += [{"doc": kind, "page": 1, "box": None}] if d.get("hidden") else []
    add(
        "DOC-2",
        "No hidden or planted text",
        "query" if trouble else "pass",
        ". ".join(trouble) + "." if trouble else "All text is visible, and none of it addresses the software.",
        spots,
    )

    pan, g1, g2 = v("application", "pan"), v("application", "gstin"), v("gst_summary", "gstin")
    if need("ID-1", "PAN and GSTIN belong together", pan, g1, g2):
        ok = g1 == g2 and g1[2:12] == pan
        add(
            "ID-1",
            "PAN and GSTIN belong together",
            "pass" if ok else "query",
            "The PAN is inside the GSTIN, and both documents show the same GSTIN."
            if ok
            else f"PAN {pan}, GSTIN {g1} on the application, {g2} on the GST summary.",
        )

    names = {k: v(k, "business_name") for k in FIELDS if k in docs and k not in OPTIONAL}
    if not names:
        add("ID-2", "Same business name everywhere", "query", "Cannot be checked without documents.")
    elif need("ID-2", "Same business name everywhere", *names.values()):
        base = plain_name(names.get("application") or next(iter(names.values())))
        odd = {k: n for k, n in names.items() if SequenceMatcher(None, base, plain_name(n)).ratio() < 0.85}
        add(
            "ID-2",
            "Same business name everywhere",
            "query" if odd else "pass",
            "; ".join(f'{DOC_NAMES[k]} shows "{n}"' for k, n in odd.items()) + "."
            if odd
            else "Names match across the file.",
        )

    st = docs.get("bank_statement", {}).get("statement") or {}
    applied, start, end = (
        v("application", "application_date"),
        v("bank_statement", "period_from"),
        v("bank_statement", "period_to"),
    )
    months = None
    if need("BANK-1", "Statement is long enough and recent", applied, start, end):
        a, s, e = (date.fromisoformat(x) for x in (applied, start, end))
        months = round((e - s).days / 30.4)
        age = (a - e).days
        ok = months >= p["min_statement_months"] and 0 <= age <= p["max_statement_age_days"]
        add(
            "BANK-1",
            "Statement is long enough and recent",
            "pass" if ok else "query",
            f"Covers {months} months and ends {age} days before the application. "
            f"Needs {p['min_statement_months']} months, at most {p['max_statement_age_days']} days old.",
        )

    readable = st.get("count", 0) >= 10
    if not readable:
        add(
            "BANK-2",
            "Balances add up",
            "query",
            "The transaction table could not be read. Ask for a digital statement.",
        )
    else:
        br = st["breaks"]
        add(
            "BANK-2",
            "Balances add up",
            "query" if br else "pass",
            f"The balance does not follow from the row before in {len(br)} place{'s' * (len(br) > 1)}. "
            f"First on {date.fromisoformat(br[0]['date']):%d %b %Y}, by {inr(abs(br[0]['off_by']))}. "
            "The statement may have been edited."
            if br
            else f"All {st['count']} rows follow from the row before.",
            [{"doc": "bank_statement", **{k: b[k] for k in ("page", "box")}} for b in br[:5]],
        )
        n = len(st["returns"])
        add(
            "BANK-3",
            "Few returned payments",
            "pass" if n <= p["max_payment_returns"] else "fail",
            f"{n} returned for lack of funds. Limit is {p['max_payment_returns']}.",
            [{"doc": "bank_statement", "page": r["page"], "box": r["box"]} for r in st["returns"][:8]],
        )

    turnover, sales = v("gst_summary", "turnover"), v("financials", "sales")
    if months and readable:
        v("gst_summary", "turnover")
        if need("TURN-1", "Bank credits support the GST turnover", turnover):
            net = st["sales_credits"] / months * 12 / (1 + p["gst_rate_percent"] / 100)
            figures["bank_turnover"] = round(net)
            gap = _gap(net, turnover)
            add(
                "TURN-1",
                "Bank credits support the GST turnover",
                "pass" if gap <= p["turnover_gap_percent"] else "query",
                f"Yearly sales seen in the bank, without GST: {inr(net)}. GST turnover: {inr(turnover)}. "
                f"Gap {gap:.0f}%, limit {p['turnover_gap_percent']}%.",
            )
    else:
        v.used = []
        add(
            "TURN-1",
            "Bank credits support the GST turnover",
            "query",
            "Cannot be checked until the bank statement is settled.",
        )
    v("gst_summary", "turnover"), v("financials", "sales")
    if need("TURN-2", "Profit and loss sales match GST", turnover, sales):
        gap = _gap(sales, turnover)
        add(
            "TURN-2",
            "Profit and loss sales match GST",
            "pass" if gap <= p["sales_gap_percent"] else "query",
            f"Sales {inr(sales)} against GST turnover {inr(turnover)}. Gap {gap:.0f}%, limit {p['sales_gap_percent']}%.",
        )

    declared, bureau = v("application", "declared_emi"), v("credit_report", "active_emi")
    seen = st.get("emi_seen", 0.0) if readable else None
    if need("DEBT-1", "All existing loans were declared", declared, bureau):
        known = max(declared, bureau, seen or 0.0)
        figures["existing_emi"] = round(known)
        ok = known - declared <= max(p["emi_gap_percent"] / 100 * known, 500)
        add(
            "DEBT-1",
            "All existing loans were declared",
            "pass" if ok else "query",
            f"Declared {inr(declared)} a month. Credit report {inr(bureau)}, bank statement {inr(seen or 0)}.",
            [{"doc": "bank_statement", "page": r["page"], "box": r["box"]} for r in st.get("emi_rows", [])],
        )
    overdue = v("credit_report", "overdue")
    if need("DEBT-2", "Nothing is overdue", overdue):
        add(
            "DEBT-2",
            "Nothing is overdue",
            "pass" if overdue <= p["max_overdue"] else "fail",
            f"Overdue now: {inr(overdue)}.",
        )
    score = v("credit_report", "score")
    if need("DEBT-3", "Credit score is high enough", score):
        add(
            "DEBT-3",
            "Credit score is high enough",
            "pass" if score >= p["min_credit_score"] else "fail",
            f"Score {score}. Minimum {p['min_credit_score']}.",
        )

    loan, tenure = v("application", "loan_amount"), v("application", "tenure_months")
    if loan and tenure:
        figures["new_emi"] = round(emi(loan, p["interest_rate_percent"], tenure))
    profit, dep, interest = (v("financials", x) for x in ("net_profit", "depreciation", "interest"))
    v("application", "declared_emi"), v("credit_report", "active_emi")
    if need(
        "CAP-1", "Earnings cover all EMIs", loan, tenure or None, profit, dep, interest, figures.get("existing_emi")
    ):
        yearly = 12 * (figures["new_emi"] + figures["existing_emi"])
        dscr = (profit + dep + interest) / yearly
        figures["dscr"] = round(dscr, 2)
        add(
            "CAP-1",
            "Earnings cover all EMIs",
            "pass" if figures["dscr"] >= p["min_dscr"] else "fail",
            f"Yearly cash {inr(profit + dep + interest)} against yearly EMIs {inr(yearly)}: cover of {dscr:.2f}. "
            f"Minimum {p['min_dscr']}. New EMI {inr(figures['new_emi'])} at {p['interest_rate_percent']}%.",
        )
    v("application", "loan_amount"), v("gst_summary", "turnover")
    if need("CAP-2", "Loan fits the size of the business", loan, turnover or None):
        share = 100 * loan / turnover
        figures["loan_share"] = round(share, 1)
        add(
            "CAP-2",
            "Loan fits the size of the business",
            "pass" if share <= p["max_loan_percent_of_turnover"] else "fail",
            f"{inr(loan)} is {share:.1f}% of turnover. Limit {p['max_loan_percent_of_turnover']}%.",
        )
    years = v("application", "years_in_business")
    if need("BUS-1", "Business is old enough", years):
        add(
            "BUS-1",
            "Business is old enough",
            "pass" if years >= p["min_years_in_business"] else "fail",
            f"{years} years. Minimum {p['min_years_in_business']}.",
        )
    invoices = [k for k in docs if kind_of(k) == "invoice"]
    if invoices:
        _check_invoices(docs, invoices, v, add)
    return out, figures


def _check_invoices(docs: dict[str, dict[str, Any]], keys: list[str], v: Values, add: Any) -> None:
    def report(code: str, title: str, trouble: dict[str, str], fine: str, evidence: Any = None) -> None:
        text = " ".join(f"{doc_name(k)}: {t}" for k, t in trouble.items()) if trouble else fine
        if trouble:  # a click on the check must open the invoice with the problem, not a good one
            v.used = [r for r in v.used if r.split(".")[0] in trouble]
        add(code, title, "query" if trouble else "pass", text, evidence)

    trouble, evidence = {}, []
    for k in keys:
        lines, subtotal = docs[k].get("lines") or [], v(k, "subtotal")
        wrong = [x for x in lines if not x["right"]]
        gap = None if subtotal is None else round(sum(x["amount"] for x in lines) - subtotal, 2)
        if not lines:
            trouble[k] = "the table of goods could not be read."
        elif wrong:
            trouble[k] = f"quantity times rate is not the amount in {len(wrong)} of {len(lines)} lines."
            evidence += [{"doc": k, "page": x["page"], "box": x["box"]} for x in wrong[:5]]
        elif gap is None:
            trouble[k] = "the subtotal is not settled."
        elif abs(gap) > 1:
            trouble[k] = (
                f"its {len(lines)} lines add up to {paise(subtotal + gap)}, but the subtotal is {paise(subtotal)}."
            )
    count = sum(len(docs[k].get("lines") or []) for k in keys)
    report("INV-1", "Invoice lines add up", trouble, f"All {count} lines are right and add up.", evidence)

    trouble = {}
    for k in keys:
        a, b, c = (v(k, n) for n in ("subtotal", "tax", "total"))
        if None in (a, b, c):
            trouble[k] = "subtotal, tax and total are not all settled."
        elif abs(a + b - c) > 1:
            trouble[k] = f"subtotal {paise(a)} and the printed tax do not make the total {paise(c)}."
    report("INV-2", "Subtotal and tax make the total", trouble, "Every invoice adds up.")

    trouble = {}
    for k in keys:
        money = v(k, "currency")
        if money != "INR":
            trouble[k] = f"the amounts are in {money}, not rupees." if money else "the currency is not clear."
    report("INV-3", "Invoices are in rupees", trouble, "Every invoice is in rupees.")

    trouble = {}
    owner, gstin = v("application", "business_name"), v("application", "gstin")
    for k in keys:
        seller, sold = v(k, "seller"), v(k, "seller_gstin")
        if None in (owner, gstin, seller, sold):
            trouble[k] = "the seller cannot be compared with the application yet."
        elif sold != gstin or SequenceMatcher(None, plain_name(owner), plain_name(seller)).ratio() < 0.85:
            trouble[k] = f'the seller is "{seller}" ({sold}), not the business asking for the loan.'
    report("INV-4", "The business itself sent the invoices", trouble, "The seller is the business asking for the loan.")

    trouble, seen = {}, {}
    for k in keys:
        number = v(k, "invoice_number")
        if number is None:
            trouble[k] = "its number is not settled."
        elif number in seen:
            trouble[k] = f"has the same number as {doc_name(seen[number]).lower()}."
        seen.setdefault(number, k)
    report("INV-5", "No invoice is used twice", trouble, "All invoice numbers are different.")


def suggest(checks: list[dict[str, Any]]) -> str:
    """Open questions come first: a file that may be wrong cannot be judged either way."""
    results = {c["result"] for c in checks}
    if "query" in results:
        return "needs_information"
    return "outside_policy" if "fail" in results else "within_policy"


def to_confirm(docs: dict[str, dict[str, Any]]) -> list[str]:
    """Fields a person must look at before the file can be sanctioned."""
    return [
        f"{k}.{n}"
        for k, d in docs.items()
        for n, f in d["fields"].items()
        if f["status"] != "agreed" and f["status"] != "confirmed"
    ]
