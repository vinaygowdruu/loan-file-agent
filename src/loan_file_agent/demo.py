"""Fill the app with six demo files. Uses saved answers of a real model, so no GPU is needed."""

import argparse
import os
import tempfile
from pathlib import Path

from loan_file_agent.api import create_app
from loan_file_agent.readers import RECORDED, RECORDED_SECOND, Model, Recorded, model_from_env
from loan_file_agent.synth import make_files
from loan_file_agent.synth_invoice import make_invoice

# (number, scenario, layout, scanned documents, label)
DEMO = [
    (507, "clean", "A", (), "7. Two invoices, one does not add up"),
    (502, "undeclared_loan", "D", (), "6. Model made up a PAN"),
    (501, "low_cover", "B", (), "5. Earnings too low"),
    (506, "undeclared_loan", "B", (), "4. Loan not declared"),
    (503, "edited_statement", "A", (), "3. Edited bank statement"),
    (504, "clean", "C", (), "2. Good file, new layout"),
    (505, "clean", "A", ("credit_report",), "1. Good file, one scan"),
]


def papers(number: int, scenario: str, layout: str, scanned: tuple[str, ...]) -> tuple[str, list[tuple[str, bytes]]]:
    case, files = make_files(number, scenario, layout, scanned)
    pdfs = [(f"{k.replace('_', '-')}.pdf", b) for k, b in files.items()]
    if number == 507:
        owner = (case.truth["application"]["business_name"], case.truth["application"]["gstin"])
        pdfs += [
            ("invoice-1.pdf", make_invoice(1, "A", "clean", owner)[1]),
            ("invoice-2.pdf", make_invoice(2, "B", "wrong_total", owner)[1]),
        ]
    return case.id, pdfs


def load(folder: Path, model: Model | None, second: Model | None = None) -> int:
    app = create_app(folder, model, {}, second)
    if app.state.store.files():
        return 0
    for number, scenario, layout, scanned, label in DEMO:
        file_id, pdfs = papers(number, scenario, layout, scanned)
        app.state.start(label, pdfs, "demo", file_id)
    return len(DEMO)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--record", action="store_true", help="ask the live model and save its answers for the demo")
    p.add_argument("--record-second", action="store_true", help="save only the second model's missing demo answers")
    a = p.parse_args()
    model, second = model_from_env(), model_from_env(second=True)
    if a.record:
        os.environ["LLM_MODE"] = "live"
        model = Recorded(RECORDED, model_from_env())
        second = Recorded(RECORDED_SECOND, model_from_env(second=True))
    if a.record_second:
        os.environ["LLM_MODE"] = "live"
        second = Recorded(RECORDED_SECOND, model_from_env(second=True))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            print(f"Saved the second model's answers for {load(Path(folder), model, second)} demo files.")
        return
    n = load(Path(os.environ.get("DATA_DIR", "data")), model, second)
    print(f"Loaded {n} demo files." if n else "Demo files are already there.")


if __name__ == "__main__":
    main()
