"""Fill the app with six demo files. Uses saved answers of a real model, so no GPU is needed."""

import argparse
import os
from pathlib import Path

from loan_file_agent.api import create_app
from loan_file_agent.readers import RECORDED, Model, Recorded, model_from_env
from loan_file_agent.synth import make_files

# (number, scenario, layout, scanned documents, label)
DEMO = [
    (502, "undeclared_loan", "D", (), "6. Model made up a PAN"),
    (501, "low_cover", "B", (), "5. Earnings too low"),
    (506, "undeclared_loan", "B", (), "4. Loan not declared"),
    (503, "edited_statement", "A", (), "3. Edited bank statement"),
    (504, "clean", "C", (), "2. Good file, new layout"),
    (505, "clean", "A", ("credit_report",), "1. Good file, one scan"),
]


def load(folder: Path, model: Model | None) -> int:
    app = create_app(folder, model, {})
    if app.state.store.files():
        return 0
    for number, scenario, layout, scanned, label in DEMO:
        case, files = make_files(number, scenario, layout, scanned)
        app.state.start(label, [(f"{k.replace('_', '-')}.pdf", b) for k, b in files.items()], "demo", case.id)
    return len(DEMO)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--record", action="store_true", help="ask the live model and save its answers for the demo")
    a = p.parse_args()
    model = model_from_env()
    if a.record:
        os.environ["LLM_MODE"] = "live"
        model = Recorded(RECORDED, model_from_env())
    n = load(Path(os.environ.get("DATA_DIR", "data")), model)
    print(f"Loaded {n} demo files." if n else "Demo files are already there.")


if __name__ == "__main__":
    main()
