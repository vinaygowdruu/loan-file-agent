"""PDF -> words with positions. Reads scans with OCR. Drops text a person could not see."""

import io
import re
import threading
from dataclasses import dataclass, field
from typing import Any

import pdfplumber
import pypdfium2

Word = tuple[str, float, float, float, float]  # text, x0, top, x1, bottom as 0..1
MIN_FONT = 4.0  # points; nobody can read smaller print
MAX_PAGES = 40


@dataclass
class Page:
    number: int
    words: list[tuple[str, float, float, float, float]]  # text, x0, top, x1, bottom as 0..1
    text: str
    scanned: bool = False
    hidden: str = ""
    route: str = "text"  # text or ocr
    reason: str = "The page has printed text"
    quality: float = 1.0  # how sure OCR was, 0 to 1
    unread: float = 0.0  # share of the print that OCR did not return
    dpi: int = 0  # dots per inch of the scan, 0 for printed text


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


def _unread(gray: Any, boxes: list[Word]) -> float:
    """Share of the dark ink on the page that lies outside everything OCR returned.

    OCR can skip a whole line and still be sure about the rest, so its own confidence does not show this."""

    h, w = gray.shape
    ink = gray < 128
    # Long straight lines are borders, not print.
    ink &= (ink.sum(axis=1) < 0.6 * w)[:, None] & (ink.sum(axis=0) < 0.3 * h)[None, :]
    total = int(ink.sum())
    for _, x0, top, x1, bottom in boxes:
        ink[max(0, int(top * h) - 4) : int(bottom * h) + 4, max(0, int(x0 * w) - 6) : int(x1 * w) + 6] = False
    return round(float(ink.sum()) / total, 3) if total else 0.0


def _ocr_words(data: bytes, index: int) -> tuple[list[Word], float, float]:
    global _ocr
    if _ocr is None:
        from rapidocr_onnxruntime import RapidOCR

        _ocr = RapidOCR()
    with _pdfium, pypdfium2.PdfDocument(data) as pdf:
        image = pdf[index].render(scale=2.2).to_pil().convert("RGB")
    import numpy as np

    result, _ = _ocr(np.asarray(image))
    w, h = image.size
    words: list[Word] = []
    sure = letters = 0.0
    for box, text, score in result or []:
        sure, letters = sure + float(score) * len(text), letters + len(text)
        x0, x1 = min(p[0] for p in box) / w, max(p[0] for p in box) / w
        y0, y1 = min(p[1] for p in box) / h, max(p[1] for p in box) / h
        parts, total, at = text.split(), max(len(text), 1), 0
        for part in parts:
            at = text.index(part, at)
            words.append((part, x0 + (x1 - x0) * at / total, y0, x0 + (x1 - x0) * (at + len(part)) / total, y1))
            at += len(part)
    unread = _unread(np.asarray(image.convert("L")).copy(), words)
    return words, round(sure / letters, 3) if letters else 0.0, unread


def _dpi(page: Any) -> int:
    """Of the largest picture on the page."""
    big = max(page.images, key=lambda i: i["x1"] - i["x0"])
    return round(big["srcsize"][0] / max(big["x1"] - big["x0"], 1) * 72)


def _route(page: Any, visible: str) -> tuple[str, str]:
    """Text or OCR? A page that is mostly a picture is read as a picture, whatever text lies under it."""
    area = float(page.width) * float(page.height)
    picture = max(((i["x1"] - i["x0"]) * (i["bottom"] - i["top"]) for i in page.images), default=0) / area
    if not page.chars and page.images:
        return "ocr", "The page is a picture without text"
    if picture > 0.6:
        return "ocr", "The page is a picture. Text stored under it may differ from what people see, so it is not used"
    if picture > 0.25 and len(visible.strip()) < 60:
        return "ocr", "Almost all of the page is in a picture"
    return "text", "The page has printed text"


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
            route, reason = _route(page, " ".join(w[0] for w in words))
            quality, unread = 1.0, 0.0
            if route == "ocr":
                words, quality, unread = _ocr_words(data, i)
            text = "\n".join(" ".join(v[0] for v in row) for row in lines(words))
            doc.pages.append(
                Page(
                    i + 1,
                    words,
                    text,
                    route == "ocr",
                    hidden,
                    route,
                    reason,
                    quality,
                    unread,
                    _dpi(page) if route == "ocr" else 0,
                )
            )
    return doc


_EDGE = ".:;,()/-"


def _plain(text: str) -> str:
    s = re.sub(r"\s+", "", text).lower().strip(_EDGE)
    return s.replace(",", "") if re.search(r"\d", s) else s  # models sometimes drop the commas


def _find_joined(doc: Doc, printed: str) -> dict[str, Any] | None:
    """Scans join words: 'Rs.1,04,240.10' or 'dated23-11-2026.'. The value must still be whole:
    '240.10' or '104,240' inside that number is not a match."""
    want = re.sub(r"\s+", "", printed).strip(_EDGE)
    want = re.sub(r"^Rs\.?(?=\d)", "", want, flags=re.I)
    if len(want) < 6 or not re.search(r"\d", want):
        return None
    before = r"(?:(?<=[Rr]s\.)|(?<![\d.,/-]))" if want[0].isdigit() else r"(?<![A-Z\d/-])"
    rx = re.compile(before + re.escape(want) + r"(?![\dA-Z]|[.,/-]\d)")
    for page in doc.pages:
        if page.scanned:
            for text, x0, top, x1, bottom in page.words:
                if rx.search(text):
                    return {"page": page.number, "box": [round(b, 4) for b in (x0, top, x1, bottom)]}
    return None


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
    return _find_joined(doc, printed)


def render(data: bytes, page: int, scale: float = 1.7) -> bytes:
    with _pdfium, pypdfium2.PdfDocument(data) as pdf:
        if not 1 <= page <= len(pdf):
            raise IndexError(page)
        image = pdf[page - 1].render(scale=scale).to_pil().convert("RGB")
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()
