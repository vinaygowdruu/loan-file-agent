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


def _seen(page: Any, data: bytes, index: int) -> set[int]:
    """Light characters that a person can still see, such as a white title on a dark bar.

    Colour numbers mislead: a printer's ink of 1.0 can be orange. So the page is drawn and looked at.
    Text printed over other text does not count, or a hidden line could borrow the contrast of a visible one."""
    import numpy as np

    light = [c for c in page.chars if not _visible(c) and c.get("size", 10) >= MIN_FONT]
    if not any(c["text"].strip() for c in light):
        return set()
    with _pdfium, pypdfium2.PdfDocument(data) as pdf:
        gray = np.asarray(pdf[index].render(scale=2).to_pil().convert("L")).astype(int)
    fy, fx = gray.shape[0] / float(page.height), gray.shape[1] / float(page.width)
    dark = [c for c in page.chars if _visible(c) and c["text"].strip()]
    runs: dict[tuple[int, str], list[dict[str, Any]]] = {}
    for c in light:
        runs.setdefault((round(c["top"]), str(c.get("fontname"))), []).append(c)
    out: set[int] = set()
    for run in runs.values():
        good = 0
        letters = [c for c in run if c["text"].strip()]
        for c in letters:
            box = gray[int(c["top"] * fy) : int(c["bottom"] * fy) + 1, int(c["x0"] * fx) : int(c["x1"] * fx) + 1]
            covered = any(
                min(c["x1"], d["x0"] + d["width"]) - max(c["x0"], d["x0"]) > 0.3 * c["width"]
                and min(c["bottom"], d["bottom"]) - max(c["top"], d["top"]) > 0.3 * c["height"]
                for d in dark
            )
            good += box.size > 0 and int(box.max()) - int(box.min()) >= 45 and not covered
        if letters and good >= 0.7 * len(letters):
            out |= {id(c) for c in run}
    return out


def _join_figures(words: list[Word], width: float) -> list[Word]:
    """Wide letter spacing cuts a figure: '9' '59.02' or '2' ',549.91'. Only a gap far smaller than a column is closed."""
    out: list[Word] = []
    for w in words:
        last = out[-1] if out else None
        if (
            last
            and re.fullmatch(r"\(?-?\d{1,3}(?:,\d{2,3})*,?", last[0])
            and re.fullmatch(r"(?:,?\d[\d,]*)?\.\d{2}\)?", w[0])
            and abs(w[2] - last[2]) < 0.003
            and 0 <= (w[1] - last[3]) * width < 0.62 * (w[4] - w[2]) * width
            and re.fullmatch(r"\(?-?(?:\d{1,3}|\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+)\.\d{2}\)?", last[0] + w[0])
        ):
            out[-1] = (last[0] + w[0], last[1], min(last[2], w[2]), w[3], max(last[4], w[4]))
        else:
            out.append(w)
    return out


def segments(words: list[Word]) -> list[str]:
    """Lines of the page, cut where a wide gap separates two columns."""
    out = []
    for row in lines(words):
        text = row[0][0]
        for a, b in zip(row, row[1:], strict=False):
            text += ("\n" if b[1] - a[3] > 0.03 else " ") + b[0]
        out += text.split("\n")
    return out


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


def _pieces(row: list[Word]) -> list[Word]:
    """One line cut at wide gaps, each piece with its own box."""
    out = [row[0]]
    for w in row[1:]:
        text, x0, top, x1, bottom = out[-1]
        if w[1] - x1 > 0.03:
            out.append(w)
        else:
            out[-1] = (f"{text} {w[0]}", x0, min(top, w[2]), w[3], max(bottom, w[4]))
    return out


def _cards(above: list[Word], below: list[Word], going: str) -> tuple[str, list[str]] | None:
    """Cards and dashboards print a small label over or under a larger value, several side by side.
    Read straight across, the values of neighbours mix. Returns which line holds the labels, and 'label: value' lines."""
    a, b = _pieces(above), _pieces(below)
    if len(a) != len(b) or (len(a) < 2 and not going):
        return None
    if any(abs(p[1] - q[1]) > 0.012 and abs(p[1] + p[3] - q[1] - q[3]) > 0.024 for p, q in zip(a, b, strict=True)):
        return None
    ha, hb = [p[4] - p[2] for p in a], [p[4] - p[2] for p in b]
    if min(q[2] for q in b) - max(p[4] for p in a) > 1.6 * max(ha + hb):
        return None
    where = "above" if max(ha) * 1.2 <= min(hb) else "below" if max(hb) * 1.2 <= min(ha) else ""
    labels, values = (a, b) if where == "above" else (b, a)
    if not where or (going and going != where) or not all(re.search(r"^\D*[A-Za-z]{2}\D*$", p[0]) for p in labels):
        return None
    return where, [f"{p[0]}: {q[0]}" for p, q in zip(labels, values, strict=True)]


def page_text(rows: list[list[Word]]) -> str:
    """The text of a page, line by line. Cards are read one by one, when at least two rows of them follow each other."""

    def cards(i: int, going: str) -> tuple[str, list[str]] | None:
        return _cards(rows[i], rows[i + 1], going) if i + 1 < len(rows) else None

    out: list[str] = []
    i, going = 0, ""
    while i < len(rows):
        found = cards(i, going)
        if not going and i:
            # The first row may hold one card only. Then the next row decides.
            after = cards(i + 2, "")
            found = cards(i, after[0]) if after else None
        elif not going:
            found = None  # the first line is a title
        if found:
            going = found[0]
            out += found[1]
            i += 2
        else:
            going = ""
            out.append(" ".join(w[0] for w in rows[i]))
            i += 1
    return "\n".join(out)


_ocr: Any = None
_pdfium = threading.RLock()  # PDFium crashes the whole process if two threads use it at once


def _unread(gray: Any, boxes: list[Word]) -> float:
    """Share of the dark ink on the page that lies outside everything OCR returned.

    OCR can skip a whole line and still be sure about the rest, so its own confidence does not show this."""

    import cv2

    h, w = gray.shape
    _, marks, stats, _ = cv2.connectedComponentsWithStats((gray < 128).astype("uint8"), connectivity=8)
    # Letters are small. A dark bar, a border or a picture is one big mark, and dust is a tiny one.
    wide, high, area = stats[:, 2], stats[:, 3], stats[:, 4]
    letter = (wide < 0.12 * w) & (high < 0.035 * h) & (area >= 6) & (high >= 5)
    letter[0] = False
    ink = letter[marks]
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
    if not page.images:
        return 0  # letters drawn as shapes: as sharp as we like
    big = max(page.images, key=lambda i: i["x1"] - i["x0"])
    return round(big["srcsize"][0] / max(big["x1"] - big["x0"], 1) * 72)


def _route(page: Any, visible: str) -> tuple[str, str]:
    """Text or OCR? A page that is mostly a picture is read as a picture, whatever text lies under it."""
    area = float(page.width) * float(page.height)
    picture = max(((i["x1"] - i["x0"]) * (i["bottom"] - i["top"]) for i in page.images), default=0) / area
    if not page.chars and page.images:
        return "ocr", "The page is a picture without text"
    if len(visible.strip()) < 20:
        return "ocr", "The file holds almost no text for this page, so it is read as people see it"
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
            shown = _seen(page, data, i)
            see = lambda o, shown=shown: _visible(o) or id(o) in shown  # noqa: E731
            seen = page.filter(see)
            words = [
                (x["text"], x["x0"] / w, x["top"] / h, x["x1"] / w, x["bottom"] / h)
                for x in seen.extract_words(keep_blank_chars=False)
            ]
            words = _join_figures(words, w / h)
            unseen = page.filter(lambda o, see=see: o["object_type"] == "char" and not see(o))
            hidden = " ".join((unseen.extract_text() or "").split()) if unseen.chars else ""
            route, reason = _route(page, " ".join(w[0] for w in words))
            quality, unread = 1.0, 0.0
            if route == "ocr":
                words, quality, unread = _ocr_words(data, i)
            text = page_text(lines(words))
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
    """Words can be joined: 'Rs.1,04,240.10' or 'dated23-11-2026.'. The value must still be whole:
    '240.10' or '104,240' inside that number is not a match."""
    want = re.sub(r"\s+", "", printed).strip(_EDGE)
    want = re.sub(r"^Rs\.?(?=\d)", "", want, flags=re.I)
    if len(want) < 6 or not re.search(r"\d", want):
        return None
    before = r"(?:(?<=[Rr]s\.)|(?<![\d.,/-]))" if want[0].isdigit() else r"(?<![A-Z\d/-])"
    rx = re.compile(before + re.escape(want) + r"(?![\dA-Z]|[.,/-]\d)")
    for page in doc.pages:
        for text, x0, top, x1, bottom in page.words:
            if rx.search(text):
                return {"page": page.number, "box": [round(b, 4) for b in (x0, top, x1, bottom)]}
    return None


def _find_wrapped(doc: Doc, printed: str) -> dict[str, Any] | None:
    """A name inside a sentence can go on in the next line: '... for Vistara Engineering Works / Enterprises, to be'."""
    want = _plain(printed)
    if re.search(r"\d", printed) or len(printed.split()) < 2:
        return None
    for page in doc.pages:
        rows = lines(page.words)
        for row, after in zip(rows, rows[1:], strict=False):
            if abs(row[0][1] - after[0][1]) > 0.03 or row[-1][3] < 0.6 or after[0][2] - row[0][4] > 0.02:
                continue
            for start in range(max(0, len(row) - 6), len(row)):
                got = "".join(w[0] for w in row[start:]).lower()
                for w in after[:6]:
                    got += w[0].lower()
                    if _plain(got) == want:
                        part = row[start:]
                        box = [part[0][1], min(p[2] for p in part), part[-1][3], max(p[4] for p in part)]
                        return {"page": page.number, "box": [round(b, 4) for b in box]}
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
    return _find_joined(doc, printed) or _find_wrapped(doc, printed)


def render(data: bytes, page: int, scale: float = 1.7) -> bytes:
    with _pdfium, pypdfium2.PdfDocument(data) as pdf:
        if not 1 <= page <= len(pdf):
            raise IndexError(page)
        image = pdf[page - 1].render(scale=scale).to_pil().convert("RGB")
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()
