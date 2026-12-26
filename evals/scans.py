"""How bad may a scan be? Makes the same documents worse step by step and compares what is read with the truth.

python -m evals.scans
"""

import io
import random
from collections import defaultdict

import numpy as np
import pypdfium2
from PIL import Image, ImageFilter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from loan_file_agent.fields import FIELDS, page_unit, parse, same, well_formed
from loan_file_agent.proof import poor_scan
from loan_file_agent.readers import read_with_patterns
from loan_file_agent.reading import find, read_pdf
from loan_file_agent.synth import make_files
from loan_file_agent.synth_invoice import make_invoice

LEVELS = ("good", "faint", "low", "blurred", "noisy", "terrible")


def worse(pdf: bytes, level: str, seed: int) -> bytes:
    r = random.Random(seed)  # noqa: S311 - test data
    scale = {"low": 1.1, "terrible": 1.0}.get(level, 2.0)
    image = pypdfium2.PdfDocument(pdf)[0].render(scale=scale).to_pil().convert("L")
    image = image.rotate(r.uniform(-0.5, 0.5), fillcolor=250, resample=3)
    if level == "blurred":
        image = image.filter(ImageFilter.GaussianBlur(2.2))
    if level == "faint":
        image = image.point(lambda x: int(175 + x * 0.3))
    if level in ("noisy", "terrible"):
        noise = np.random.default_rng(seed).normal(0, 38 if level == "noisy" else 30, (image.height, image.width))
        image = Image.fromarray(np.clip(np.asarray(image) + noise, 0, 255).astype("uint8"))
    jpg, out = io.BytesIO(), io.BytesIO()
    image.save(jpg, "JPEG", quality=60)
    jpg.seek(0)
    c = Canvas(out, pagesize=(595, 842), invariant=1)
    c.drawImage(ImageReader(jpg), 0, 0, 595, 842)
    c.save()
    return out.getvalue()


def main() -> None:
    print("level     document        sure  unread  right wrong missing   (patterns, before any second reader)")
    total: dict[tuple[str, bool], np.ndarray] = defaultdict(lambda: np.zeros(3, int))
    for level in LEVELS:
        for seed in range(8):
            case, files = make_files(60 + seed, "clean", "AB"[seed % 2])
            invoice, data = make_invoice(60 + seed, "AB"[seed % 2])
            papers = [
                (k, files[k], case.truth[k]) for k in ("application", "financials", "credit_report", "gst_summary")
            ]
            for kind, pdf, truth in [*papers, ("invoice", data, invoice.truth)]:
                doc = read_pdf(kind, worse(pdf, level, seed))
                got, unit = read_with_patterns(kind, doc.text), page_unit(doc.text)
                right = wrong = 0
                for name, printed in got.items():
                    k = FIELDS[kind][name][0]
                    damaged = k == "money" and printed and not well_formed(printed)
                    value = parse(k, printed, unit) if printed and not damaged and find(doc, printed) else None
                    true = parse(k, truth[name]) if k == "id" else truth[name]
                    right += value is not None and same(k, value, true)
                    wrong += value is not None and not same(k, value, true)
                p = doc.pages[0]
                poor = bool(poor_scan(doc, 1))
                missing = len(got) - right - wrong
                print(f"{level:9} {kind:14} {p.quality:.3f}  {p.unread:.3f}  {right:4} {wrong:5} {missing:7}   {'to a person' if poor else ''}")  # fmt: skip
                total[level, poor] += np.array([1, right, wrong])
    print("\nlevel     goes to a person   pages right wrong")
    for (level, poor), (pages, right, wrong) in total.items():
        print(f"{level:9} {str(poor):16} {pages:6} {right:5} {wrong:5}")


if __name__ == "__main__":
    main()
