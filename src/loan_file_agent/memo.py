"""The credit note, written by code.

A model wrote this at first. In testing, a small model described a file that failed the earnings
check as "in order" and left the failure out. Its numbers could be checked, but not what it omitted.
"""

from typing import Any

from loan_file_agent.fields import inr

# Fixed wording for the customer. It must not tip off someone who edited a statement.
_ASK = {
    "DOC-1": "Please send the missing document.",
    "DOC-2": "Please send a fresh copy straight from the issuer.",
    "ID-1": "Please send the PAN card and GST certificate.",
    "ID-2": "Why is the business name different, and is it the same firm?",
    "BANK-1": "Please send the latest six months of bank statements.",
    "BANK-2": "Please send the statement directly from net banking.",
    "TURN-1": "Do you use other bank accounts? Please send those statements too.",
    "TURN-2": "Why do sales in the accounts differ from the GST returns?",
    "INV-1": "Please send a corrected invoice, or explain the difference in its amounts.",
    "INV-2": "Please send a corrected invoice with the right total.",
    "INV-3": "In which currency was the invoice paid, and how much came in rupees?",
    "INV-4": "How is the seller on the invoice related to your business?",
    "INV-5": "Two invoices have the same number. Please send the right one.",
    "DEBT-1": "Please list every running loan with its EMI.",
}


def write_note(checks: list[dict[str, Any]], figures: dict[str, Any]) -> dict[str, Any]:
    failed = [c for c in checks if c["result"] == "fail"]
    unread = [c for c in checks if c["result"] == "query" and c["detail"].startswith("Cannot be checked")]
    asks = [c for c in checks if c["result"] == "query" and c not in unread]
    parts = []
    if failed:
        parts.append("Outside policy: " + " ".join(f"{c['title']}: no. {c['detail']}" for c in failed))
    if asks:
        parts.append("To settle: " + " ".join(f"{c['title']}: not yet. {c['detail']}" for c in asks))
    if unread:
        parts.append(f"{len(unread)} check(s) wait for values that could not be read safely.")
    passed = sum(c["result"] == "pass" for c in checks)
    parts.append(f"{passed} of {len(checks)} checks passed.")
    if "dscr" in figures:
        total = inr(figures["new_emi"] + figures["existing_emi"])
        parts.append(
            f"With this loan, EMIs come to {total} a month and earnings cover them {figures['dscr']:.2f} times."
        )
    return {"paragraphs": parts, "questions": [_ASK[c["id"]] for c in asks if c["id"] in _ASK]}
