"""Which models are worth it? The same new-layout documents, read in six ways, on this PC.

python -m evals.compare                                 replay saved answers, no GPU
python -m evals.compare --record                        ask the models in Ollama (about 20 minutes on a 16 GB card)
python -m evals.compare --record --pages FOLDER         also the 20 real company pages (one-page PDFs, not in Git)

One model alone     its values are never accepted by the rules, so the table shows how many it reads right
Two models          a value can be accepted when both agree and the rules are met
Two small + bigger  the bigger model reads a document only when the two small ones differ

These documents are practice: the rules were corrected on them. The comparison between models is fair,
because all of them see the same pages and the same rules.
"""

import argparse
import json
import re
import subprocess
import threading
import time
from pathlib import Path
from statistics import mean
from typing import Any

from evals.invoices import measure as measure_invoices
from evals.locked import layouts as one
from evals.locked2 import layouts as two
from evals.real.run import HERE as REAL
from evals.real.run import measure as measure_real
from evals.run import REPORTS, prepare, score
from loan_file_agent.readers import HttpModel, Model, Recorded

SMALL, OTHER, BIG = "qwen3:1.7b", "granite4:micro", "qwen3:14b"
SAVED = Path(__file__).with_name("compare")


class Watched(HttpModel):
    """Asks the model, and notes the power of the graphics card only while it answers."""

    def __init__(self, url: str, model: str) -> None:
        super().__init__(url, model, "none", 900)
        self.watts: list[float] = []
        self._busy = False
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self) -> None:
        ask = ["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"]
        while True:
            time.sleep(0.5)
            if not self._busy:
                continue
            try:
                out = subprocess.run(ask, capture_output=True, text=True, timeout=5)  # noqa: S603
                if self._busy:
                    self.watts.append(float(out.stdout.split("\n")[0]))
            except (OSError, ValueError, subprocess.SubprocessError):
                return  # no NVIDIA card: no cost is shown

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> tuple[str, int, int]:
        self._busy = True
        try:
            return super().chat(system, user, schema)
        finally:
            self._busy = False


def differ(a: str, b: str) -> bool:
    """Do two JSON answers name different values? Case, spaces and signs do not count."""
    try:
        x, y = json.loads(a), json.loads(b)
    except ValueError:
        return True
    plain = lambda v: re.sub(r"[^a-z0-9]", "", str(v or "").lower())  # noqa: E731
    return any(plain(x.get(k)) != plain(y.get(k)) for k in x.keys() | y.keys())


class BigWhenNeeded:
    """The first small model reads. When the second one differs, the bigger model reads instead of the first."""

    def __init__(self, small: Recorded, other: Recorded, big: Recorded) -> None:
        self.small, self.other, self.big = small, other, big
        self.name, self.last_seconds = f"{small.name}, or {big.name}", 0.0
        self.asked: dict[str, bool] = {}

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> tuple[str, int, int]:
        mine = self.small.chat(system, user, schema)
        self.last_seconds = self.small.last_seconds
        needed = differ(mine[0], self.other.chat(system, user, schema)[0])
        self.asked[user] = needed
        if not needed:
            return mine
        big = self.big.chat(system, user, schema)
        self.last_seconds += self.big.last_seconds
        return big


def run(first: Model, second: Model | None, files: list[Any], invoices: list[Any], pages: list[Any]) -> dict[str, Any]:
    loan = score([(c, prepare(c, f, first, second)) for c, f in files], first, second)
    values, papers = measure_invoices(first, second, invoices)  # type: ignore[arg-type]
    real = measure_real(first, second, pages, show=False)
    made = loan["values"] + values
    printed = [r for r in real if r["true"] is not None and r["field"] != "business_name"]
    seconds = [d["seconds"] for d in loan["documents"] + papers] + [r["seconds"] for r in real if r["field"] == "sales"]
    everything = made + real
    return {
        "values": len(made),
        "right": sum(v["right"] for v in made),
        "accepted": sum(v["status"] == "agreed" for v in everything),
        "accepted_wrong": sum(v["status"] == "agreed" and not v["right"] for v in everything),
        "to_person_per_loan_file": round(sum(v["status"] != "agreed" for v in loan["values"]) / len(files), 1),
        "to_person_per_invoice": round(sum(v["status"] != "agreed" for v in values) / len(invoices), 1),
        "suggestion_right": loan["suggestion_right"],
        "unsafe": loan["unsafe"],
        "real_figures": len(printed),
        "real_figures_right": sum(r["right"] for r in printed),
        "documents": len(seconds),
        "seconds": round(sum(seconds), 1),
        "failed": loan["reader_failed"],
    }


def table(ways: dict[str, dict[str, Any]], machine: str, price: float) -> str:
    out = [
        "# Which models are worth it?",
        "",
        f"Made by `python -m evals.compare` on: {machine}. {next(iter(ways.values()))['documents']} documents on layouts "
        "the patterns do not know. They are practice documents, so compare the rows with each other and not with the locked results.",
        "",
        "| Way | Made-up values right | Real figures right | Accepted | Accepted, wrong | To a person per loan file | Per invoice of 10 | Suggestion right | Seconds per document | Electricity for 1,000 documents |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, w in ways.items():
        cost = "not measured" if w.get("joules") is None else f"Rs {w['joules'] / w['documents'] * 1000 / 3_600_000 * price:.1f}"  # fmt: skip
        alone = name.startswith("Only")
        real = f"{w['real_figures_right']} of {w['real_figures']}" if w["real_figures"] else "not run"
        cells = [name, f"{w['right']} of {w['values']}", real, "never, by rule" if alone else w["accepted"], "-" if alone else w["accepted_wrong"]]  # fmt: skip
        cells += ["all"] * 2 + ["-"] if alone else [w["to_person_per_loan_file"], w["to_person_per_invoice"], w["suggestion_right"]]  # fmt: skip
        out.append("| " + " | ".join(map(str, [*cells, f"{w['seconds'] / w['documents']:.1f}", cost])) + " |")
    asked = next((w["asked"] for w in ways.values() if "asked" in w), None)
    if asked:
        out += ["", f"The bigger model was needed for {asked[0]} of {asked[1]} documents."]
    out += ["", f"Electricity is the average power of the graphics card while a model works, at Rs {price:g} for one unit. The rest of the PC is not counted. Reading scans is not in the time."]  # fmt: skip
    return "\n".join(out) + "\n"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--record", action="store_true")
    p.add_argument("--url", default="http://127.0.0.1:11434/v1/")
    p.add_argument("--pages", type=Path)
    p.add_argument("--machine", default="not named")
    p.add_argument("--price", type=float, default=8.0, help="rupees for one unit of electricity")
    p.add_argument("--quick", action="store_true", help="a few documents only, to try the program")
    a = p.parse_args()
    SAVED.mkdir(exist_ok=True)
    live = {n: Watched(a.url, n) if a.record else None for n in (SMALL, OTHER, BIG)}
    saved = {n: Recorded(SAVED / f"{n.replace(':', '-')}.json", m) for n, m in live.items()}
    files = one.locked_files() + two.locked_files()
    invoices = one.locked_invoices() + two.locked_invoices()
    pages = []
    if a.pages:
        for n in ("", "-2"):
            for item in json.loads((REAL / f"truth{n}.json").read_text("utf-8")):
                pages.append((item, (a.pages / f"{item['file']}-{item['page']}.pdf").read_bytes()))
    if a.quick:
        files, invoices, pages = files[:1], invoices[:1], pages[:1]
    ways: dict[str, dict[str, Any]] = {}
    power_file = SAVED / "power.json"
    power = json.loads(power_file.read_text("utf-8")) if power_file.exists() else {}
    for n in (SMALL, OTHER, BIG):
        print("Reading with", n, flush=True)
        model = live[n]
        if model:  # load it first, so the wait for loading is not counted as reading
            model.chat("Answer in JSON.", "Say ok.", {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"], "additionalProperties": False})  # fmt: skip
            model.watts.clear()
        ways[f"Only {n}"] = run(saved[n], None, files, invoices, pages)
        if model and len(model.watts) >= 5:  # not when nearly all answers were saved before
            power[n] = round(mean(model.watts), 1)
            power_file.write_text(json.dumps(power, indent=1), "utf-8")
        print("  ", ways[f"Only {n}"], flush=True)
    mixed = BigWhenNeeded(saved[SMALL], saved[OTHER], saved[BIG])
    for name, first in ((f"{SMALL} + {OTHER}", saved[SMALL]), ("The two small ones, qwen3:14b when they differ", mixed), (f"{BIG} + {OTHER}", saved[BIG])):  # fmt: skip
        print(name, flush=True)
        ways[name] = run(first, saved[OTHER], files, invoices, pages)
        print("  ", ways[name], flush=True)
    ways["The two small ones, qwen3:14b when they differ"]["asked"] = [sum(mixed.asked.values()), len(mixed.asked)]
    if set(power) == {SMALL, OTHER, BIG}:
        alone = {n: ways[f"Only {n}"]["seconds"] * power[n] for n in power}
        per_second = power
        for n in power:
            ways[f"Only {n}"]["joules"] = alone[n]
        ways[f"{SMALL} + {OTHER}"]["joules"] = alone[SMALL] + alone[OTHER]
        ways[f"{BIG} + {OTHER}"]["joules"] = alone[BIG] + alone[OTHER]
        w = ways["The two small ones, qwen3:14b when they differ"]
        extra = w["seconds"] - ways[f"{SMALL} + {OTHER}"]["seconds"]
        w["joules"] = alone[SMALL] + alone[OTHER] + extra * per_second[BIG]
    text = table(ways, a.machine, a.price)
    if not a.quick:
        (REPORTS / "compare.json").write_text(json.dumps(ways, indent=1), "utf-8")
        (REPORTS / "compare.md").write_text(text, "utf-8")
    print("\n" + text)


if __name__ == "__main__":
    main()
