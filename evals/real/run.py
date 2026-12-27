"""Ten real pages: the profit and loss of small and mid-size Indian companies, from public filings.

The PDFs belong to the companies and are not in this repository. truth.json has the link and the page.
Download each file into one folder under the name in truth.json, then:

python -m evals.real.run --folder real-pdfs [--record]              the first ten pages, now practice
python -m evals.real.run --folder real-pdfs-2 --set=-2 [--record]   the second ten pages

The answers were copied from the printed pages by eye, before the system read them. A value that the page
does not show, or shows as "-", is null: the right behaviour is to give nothing.
"""

import argparse
import io
import json
from pathlib import Path
from typing import Any

import pypdfium2

from evals.run import REPORTS
from loan_file_agent.fields import FIELDS, same
from loan_file_agent.proof import known_layout
from loan_file_agent.readers import HttpModel, Model, Recorded, combine, read_with_model, read_with_patterns, sort_paper
from loan_file_agent.reading import read_pdf

HERE = Path(__file__).parent


def one_page(path: Path, page: int) -> bytes:
    with pypdfium2.PdfDocument(path) as source, pypdfium2.PdfDocument.new() as out:
        out.import_pages(source, [page - 1])
        buf = io.BytesIO()
        out.save(buf)
        return buf.getvalue()


def measure(first: Model, second: Model | None, pages: list[tuple[dict[str, Any], bytes]], show: bool = True) -> list[dict[str, Any]]:  # fmt: skip
    """One row for each value."""
    rows: list[dict[str, Any]] = []
    for item, data in pages:
        doc = read_pdf(item["file"], data)
        by_pattern = read_with_patterns("financials", doc.text)
        kind = sort_paper(doc, first, second)
        both = [read_with_model(m, "financials", doc.text) if m else ({}, {"seconds": 0.0}) for m in (first, second)]
        answers = [x[0] for x in both]
        fields = combine("financials", doc, by_pattern, *answers)
        if show:
            print(f"\n{item['file']} p{item['page']}: type {kind}, known layout {known_layout('financials', by_pattern)}")  # fmt: skip
        for name, f in fields.items():
            true, k = item["truth"][name], FIELDS["financials"][name][0]
            right = f["value"] is None if true is None else same(k, f["value"], true)
            rows.append({"file": f"{item['file']}-{item['page']}", "field": name, "recognised": kind == "financials", "status": f["status"], "right": bool(right), "read": f["value"], "true": true, "said": [x.get(name) for x in answers], "why": f["why"], "seconds": sum(x[1]["seconds"] for x in both)})  # fmt: skip
            if show:
                print(f"  {name:14} {f['status']:9} {'right' if right else 'WRONG'}  read {f['value']}  true {true}  said {[x.get(name) for x in answers]}")  # fmt: skip
    return rows


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--set", default="", choices=["", "-2"])
    p.add_argument("--record", action="store_true")
    p.add_argument("--url", default="http://127.0.0.1:11434/v1/")
    a = p.parse_args()
    first, second = (
        Recorded(HERE / f"answers{a.set}-{n}.json", HttpModel(a.url, name, "none", 900) if a.record else None)
        for n, name in (("first", "qwen3:1.7b"), ("second", "granite4:micro"))
    )
    items = json.loads((HERE / f"truth{a.set}.json").read_text("utf-8"))
    rows = measure(first, second, [(x, one_page(a.folder / f"{x['file']}.pdf", x["page"])) for x in items])
    accepted = [r for r in rows if r["status"] == "agreed"]
    print(f"\n{len(rows)} values, {len(accepted)} accepted, {sum(not r['right'] for r in accepted)} of those wrong")
    shown = [r for r in rows if r["status"] in ("unproven", "single")]
    print(f"{len(shown)} suggested to a person, {sum(not r['right'] for r in shown)} of those wrong")
    print(f"type recognised on {len({r['file'] for r in rows if r['recognised']})} of {len({r['file'] for r in rows})} pages")  # fmt: skip
    (REPORTS / f"real{a.set}-practice.json").write_text(json.dumps(rows, indent=1), "utf-8")


if __name__ == "__main__":
    main()
