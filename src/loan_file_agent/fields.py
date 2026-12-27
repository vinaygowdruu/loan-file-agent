"""What we read from each document, and how printed text becomes a value."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

# document type -> field -> (kind, meaning). The meaning is also what the model is told.
FIELDS: dict[str, dict[str, tuple[str, str]]] = {
    "application": {
        "business_name": ("text", "name of the business asking for the loan"),
        "pan": ("id", "PAN, the 10-character income tax number"),
        "gstin": ("id", "GSTIN, the 15-character GST number"),
        "application_date": ("date", "date of the application"),
        "loan_amount": ("money", "loan amount requested"),
        "tenure_months": ("int", "number of months to repay the new loan"),
        "declared_emi": ("money", "total EMI the business already pays every month"),
        "years_in_business": ("int", "how many years the business has been running"),
    },
    "bank_statement": {
        "business_name": ("text", "name of the account holder"),
        "period_from": ("date", "first day covered by the statement"),
        "period_to": ("date", "last day covered by the statement"),
    },
    "gst_summary": {
        "business_name": ("text", "legal name of the business"),
        "gstin": ("id", "GSTIN, the 15-character GST number"),
        "turnover": ("money", "total taxable turnover for the 12 months, without tax"),
    },
    "financials": {
        "business_name": ("text", "name of the business"),
        "sales": ("money", "sales or revenue for the latest year"),
        "net_profit": ("money", "profit after tax for the latest year"),
        "depreciation": ("money", "depreciation for the latest year"),
        "interest": ("money", "interest or finance cost for the latest year"),
    },
    "credit_report": {
        "business_name": ("text", "name of the borrower"),
        "score": ("int", "credit score"),
        "active_emi": ("money", "total monthly EMI of all active loans"),
        "overdue": ("money", "amount overdue now"),
    },
    "invoice": {
        "seller": ("text", "name of the business that sells and sends the invoice"),
        "seller_gstin": ("id", "GSTIN of the seller"),
        "buyer": ("text", "name of the customer who buys"),
        "buyer_gstin": ("id", "GSTIN of the buyer"),
        "invoice_number": ("id", "number of the invoice"),
        "invoice_date": ("date", "date of the invoice"),
        "currency": ("currency", "currency of the amounts"),
        "subtotal": ("money", "value of all goods before tax"),
        "tax": ("money", "total tax, only if it is printed as one amount"),
        "total": ("money", "final amount to pay, with tax"),
    },
}
OPTIONAL = ("invoice",)  # a loan file is complete without these, and may hold several
BY_CODE = ("currency",)  # kinds of value that no model is asked for
DOC_NAMES = {
    "application": "Loan application",
    "bank_statement": "Bank statement",
    "gst_summary": "GST summary",
    "financials": "Profit and loss",
    "credit_report": "Credit report",
    "invoice": "Invoice",
}


def kind_of(key: str) -> str:
    """'invoice-2' -> 'invoice'. Only invoices can come more than once."""
    return key.split("-")[0]


def doc_name(key: str) -> str:
    _, _, number = key.partition("-")
    return DOC_NAMES[kind_of(key)] + (f" {number}" if number else "")


_UNITS = {"thousand": 1_000, "lakh": 100_000, "lac": 100_000, "million": 1_000_000, "crore": 10_000_000}
_UNIT = "thousand|lakh|lac|million|crore"
# "(Rs. in lakhs)", "₹ in Lacs", "(All amounts in ₹ Millions, unless ...)", "(Amount in Indian rupees lakhs, ...)".
# Some PDFs lose the rupee sign, so "( In lakh )" on its own counts too. "worth 5 lakhs" does not.
_PAGE_UNIT = re.compile(
    rf"(?:\(|₹|`|\brs\b\.?|\binr\b|\bamounts?\b|\bfigures\b|\brupees\b)[^()\n\d]{{0,30}}?\bin\b[^()\n\d]{{0,20}}?\b({_UNIT})s?\b"
    rf"|^\W*\w{{0,2}}\W*in\s*({_UNIT})s?\W*$",
    re.I | re.M,
)
# "(Rs. in '000)", "Amount in ₹ '000", "₹ in 000's". Three zeros on their own, so "Rs. 5,000" does not count.
_PAGE_THOUSANDS = re.compile(
    r"(?:₹|`|\brs\b\.?|\binr\b|\brupees\b)\s*(?:in\b)?\s*(?:['’‘`]\s*000|(?<=\s)000['’‘]\s*s)(?!\d)", re.I
)
_DATES = ("%d/%m/%Y", "%d-%m-%Y", "%d-%b-%Y", "%d %b %Y", "%d %B %Y", "%Y-%m-%d", "%d/%m/%y", "%d.%m.%Y", "%d-%m-%y")
_DATES += ("%b %d %Y", "%B %d %Y", "%d-%b-%y")  # commas and "18th" are cleaned first


def page_unit(text: str) -> int:
    """'(Rs. in lakhs)' at the top of a page multiplies every bare number on it."""
    if _PAGE_THOUSANDS.search(text):
        return 1_000
    found = _PAGE_UNIT.search(text)
    return _UNITS[(found.group(1) or found.group(2)).lower()] if found else 1


def without_unit(printed: str, unit: int) -> str:
    """A model may add the unit of the page to a number: '4.81 crore' for a printed 4.81."""
    m = re.fullmatch(rf"(.*\d\)?)\s*({_UNIT})s?\.?", printed.strip(), re.I)
    return m.group(1) if m and unit > 1 and _UNITS[m.group(2).lower()] == unit else printed


def money(printed: str, unit: int = 1) -> float | None:
    s = printed.lower().replace(",", "")
    number = re.search(r"\d+(?:\.\d+)?", s)
    if not number:
        return None
    try:
        value = Decimal(number.group())
    except InvalidOperation:  # pragma: no cover
        return None
    own = re.search(rf"({_UNIT})", s)
    value *= _UNITS[own.group(1)] if own else unit
    negative = bool(re.search(r"\(\s*[\d.]+\s*\)|-\s*\d|\d\s*-$", s))
    return float(-value if negative else value)


_WHOLE = re.compile(r"\d+|\d{1,3}(,\d{2})*,\d{3}|\d{1,3}(,\d{3})+")


def well_formed(printed: str) -> bool:
    """False for '1,87', '1,87 92 2,300' or '38.300': a scan damaged the number, so nobody should use it."""
    if re.search(r"\d\.\d{3}", printed):
        return False  # money has two decimals, so this dot was a comma
    number = re.search(r"\d[\d, ]*", printed)
    return bool(number and _WHOLE.fullmatch(number.group().strip()))


_CURRENCY = {
    "INR": r"₹|\brs\b\.?|\binr\b|\brupees?\b",
    "USD": r"\$|\busd\b|\bdollars?\b",
    "EUR": r"€|\beur\b|\beuros?\b",
    "GBP": r"£|\bgbp\b|\bpounds?\b",
    "AED": r"\baed\b|\bdirhams?\b",
}


def currencies(text: str) -> list[str]:
    """Every currency named on the page. More than one, or none, is for a person."""
    text = re.sub(r"(?<=[a-z.])(?=\d)", " ", text, flags=re.I)  # 'Rs.1,000' and 'USD500' in scans
    return [code for code, rx in _CURRENCY.items() if re.search(rx, text, re.I)]


_IDS = {
    "gstin": re.compile(r"(?<!\d)\d{2}[A-Z]{5}\d{4}[A-Z][0-9A-Z]Z[0-9A-Z](?![0-9A-Z])"),
    "pan": re.compile(r"(?<![0-9A-Z])[A-Z]{5}\d{4}[A-Z](?![0-9A-Z])"),
}


def only_id(name: str, printed: str) -> str | None:
    """A GSTIN has 15 characters and a PAN 10, in a fixed pattern. 'Kaveri Traders 29ABCDE1234F1Z5' -> the number alone.
    None when the pattern is not there once. Other numbers, such as an invoice number, stay as they are."""
    rx = next((rx for k, rx in _IDS.items() if name == k or name.endswith(f"_{k}")), None)
    if rx is None:
        return printed
    s = printed.upper()
    found = set(rx.findall(s)) or set(rx.findall(re.sub(r"\s+", "", s)))
    return found.pop() if len(found) == 1 else None


def only_number(printed: str) -> str:
    """'48 months' -> '48'. Two numbers, as in '300 to 900', stay as they are."""
    found = re.findall(r"\d[\d,]*", printed)
    return found[0] if len(found) == 1 else printed


def day(printed: str) -> date | None:
    s = re.sub(r"\s*,\s*|\s+", " ", printed.strip().rstrip("."))
    s = re.sub(r"\b(\d{1,2})(?:st|nd|rd|th)\b", r"\1", s, flags=re.I)
    for fmt in _DATES:
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse(kind: str, printed: str | None, unit: int = 1) -> str | int | float | None:
    """Turn printed text into a plain value. None means it could not be understood."""
    if printed is None or not str(printed).strip():
        return None
    s = str(printed).strip()
    if kind == "money":
        return money(s, unit)
    if kind == "int":
        found = re.search(r"\d+", s.replace(",", ""))
        return int(found.group()) if found else None
    if kind == "date":
        d = day(s)
        return d.isoformat() if d else None
    if kind == "currency":
        found = currencies(s)
        return found[0] if len(found) == 1 else None
    if kind == "id":
        return re.sub(r"[^A-Z0-9]", "", s.upper()) or None
    return re.sub(r"\s+", " ", s)[:80]


def same(kind: str, a: object, b: object) -> bool:
    if a is None or b is None:
        return a is b
    if kind == "money":
        x, y = float(a), float(b)  # type: ignore[arg-type]
        return abs(x - y) <= max(1.0, 0.001 * max(abs(x), abs(y)))
    if kind == "text":
        return plain_name(str(a)) == plain_name(str(b))
    return a == b


def plain_name(name: str) -> str:
    """'M/s Kaveri Textiles Pvt. Ltd.' and 'KaveriTextilesPvtLtd' (scans lose spaces) -> 'kaveritextiles'."""
    s = re.sub(r"^\s*m\s*/\s*s\b", "", name.lower())
    s = re.sub(r"[^a-z0-9]", "", s)
    return re.sub(r"(private|pvt|limited|ltd|llp|company)+$", "", s)


def inr(value: float) -> str:
    """12345678 -> 'Rs 1,23,45,678' (Indian grouping)."""
    n = round(abs(value))
    s = str(n)
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    return ("-" if value < 0 else "") + "Rs " + (head + "," + tail if head else tail)
