"""PDF -> words with positions. Reads scans with OCR. Drops text a person could not see."""

import io
import re
import threading
from dataclasses import dataclass, field
from typing import Any

import pdfplumber
import pypdfium2

MIN_FONT = 4.0  # points; nobody can read smaller print
MAX_PAGES = 40


@dataclass
class Page:
    number: int
    words: list[tuple[str, float, float, float, float]]  # text, x0, top, x1, bottom as 0..1
    text: str
    scanned: bool = False
    hidden: str = ""


@dataclass
class Doc:
    name: str
    pages: list[Page] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(p.text for p in self.pages)

    @property
    def hidden(self) -> str:
        return " ".join(p.hidden for p in self.pages if p.hidden).strip()


def _light(color: Any) -> bool:
    """Nearly white ink on a white page."""
    if color is None:
        return False
    c = list(color) if isinstance(color, (list, tuple)) else [color]
    if len(c) == 4:
        return max(c) < 0.08
    return bool(c) and min(c) > 0.92


def _visible(obj: dict[str, Any]) -> bool:
    return obj["object_type"] != "char" or (
        obj.get("size", 10) >= MIN_FONT and not _light(obj.get("non_stroking_color"))
    )


def lines(words: list[tuple[str, float, float, float, float]]) -> list[list[tuple[str, float, float, float, float]]]:
    """Group words that sit on the same line, left to right."""
    out: list[list[tuple[str, float, float, float, float]]] = []
    for w in sorted(words, key=lambda w: ((w[2] + w[4]) / 2, w[1])):
        mid = (w[2] + w[4]) / 2
        if out:
            last = out[-1]
            ref = sum((v[2] + v[4]) / 2 for v in last) / len(last)
            if abs(mid - ref) < 0.0065:
                last.append(w)
                continue
        out.append([w])
    return [sorted(row, key=lambda w: w[1]) for row in out]


_ocr: Any = None
_pdfium = threading.RLock()  # PDFium crashes the whole process if two threads use it at once


def _ocr_words(data: bytes, index: int) -> list[tuple[str, float, float, float, float]]:
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR

        _ocr = RapidOCR()
    with _pdfium, pypdfium2.PdfDocument(data) as pdf:
        image = pdf[index].render(scale=2.2).to_pil().convert("RGB")
    import numpy as np

    result, _ = _ocr(np.asarray(image))
    w, h = image.size
    words = []
    for box, text, _score in result or []:
        x0, x1 = min(p[0] for p in box) / w, max(p[0] for p in box) / w
        y0, y1 = min(p[1] for p in box) / h, max(p[1] for p in box) / h
        parts, total, at = text.split(), max(len(text), 1), 0
        for part in parts:
            at = text.index(part, at)
            words.append((part, x0 + (x1 - x0) * at / total, y0, x0 + (x1 - x0) * (at + len(part)) / total, y1))
            at += len(part)
    return words


def read_pdf(name: str, data: bytes) -> Doc:
    doc = Doc(name)
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        if len(pdf.pages) > MAX_PAGES:
            raise ValueError(f"{name} has more than {MAX_PAGES} pages")
        for i, page in enumerate(pdf.pages):
            w, h = float(page.width), float(page.height)
            seen = page.filter(_visible)
            words = [
                (x["text"], x["x0"] / w, x["top"] / h, x["x1"] / w, x["bottom"] / h)
                for x in seen.extract_words(keep_blank_chars=False)
            ]
            unseen = page.filter(lambda o: o["object_type"] == "char" and not _visible(o))
            hidden = " ".join((unseen.extract_text() or "").split()) if unseen.chars else ""
            scanned = not page.chars and bool(page.images)
            if scanned:
                words = _ocr_words(data, i)
            text = "\n".join(" ".join(v[0] for v in row) for row in lines(words))
            doc.pages.append(Page(i + 1, words, text, scanned, hidden))
    return doc


_EDGE = ".:;,()/-"


def _plain(text: str) -> str:
    s = re.sub(r"\s+", "", text).lower().strip(_EDGE)
    return s.replace(",", "") if re.search(r"\d", s) else s  # models sometimes drop the commas


def find(doc: Doc, printed: str) -> dict[str, Any] | None:
    """Where on the page is this printed value? None means it is not there (made up)."""
    want = _plain(printed)
    if not want:
        return None
    for page in doc.pages:
        for row in lines(page.words):
            for start in range(len(row)):
                got = ""
                for end in range(start, len(row)):
                    got += row[end][0].lower()
                    if _plain(got) == want:
                        part = row[start : end + 1]
                        box = [
                            min(p[1] for p in part),
                            min(p[2] for p in part),
                            max(p[3] for p in part),
                            max(p[4] for p in part),
                        ]
                        return {"page": page.number, "box": [round(b, 4) for b in box]}
                    if len(_plain(got)) > len(want) + 4:
                        break
    return None


def render(data: bytes, page: int, scale: float = 1.7) -> bytes:
    with _pdfium, pypdfium2.PdfDocument(data) as pdf:
        if not 1 <= page <= len(pdf):
            raise IndexError(page)
        image = pdf[page - 1].render(scale=scale).to_pil().convert("RGB")
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()
