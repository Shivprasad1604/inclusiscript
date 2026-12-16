"""Turn (almost) any script file into plain screenplay text.

Supported
  PDF (text)          pypdf, layout mode so indentation survives
  PDF (scanned)       page images -> OCR
  Images              PNG, JPG, GIF, BMP, TIFF, WebP -> OCR
  Word .docx          read from the .docx zip (no Word needed)
  Final Draft .fdx    XML paragraphs with their screenplay types
  OpenDocument .odt   read from the .odt zip
  RTF                 control words stripped
  HTML                tags stripped
  Text / Fountain     any encoding (UTF-8, UTF-16, Windows-1252...)
  Legacy .doc / other binary files: best-effort text recovery

Screenplays exported from PDF, Word or OCR often lose their blank lines, which the
parser relies on to tell dialogue from action. `restore_screenplay_spacing` puts
them back using indentation and screenplay conventions.
"""
from __future__ import annotations

import io
import re
import unicodedata
import zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

MAX_OCR_PAGES = 60

SCENE = re.compile(r"^\s*(INT\.?|EXT\.?|INT\./EXT\.?|EXT\./INT\.?|I/E\.?|EST\.?)[\s.]", re.I)
CUE = re.compile(r"^[A-Z][A-Z0-9 .'\-]{0,38}(\s*\([^)]*\))?$")
TRANSITION = re.compile(r"^[A-Z\s]+(TO:|OUT\.|IN:)$")


class ExtractionError(ValueError):
    pass


# --------------------------------------------------------------------------
# entry point
# --------------------------------------------------------------------------
def extract_text(filename: str, data: bytes) -> tuple[str, list[str]]:
    """Return (text, notes). Raise ExtractionError with a user-facing message."""
    name = (filename or "").lower()
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    notes: list[str] = []
    if not data:
        raise ExtractionError("The file is empty.")

    if data[:5] == b"%PDF-" or ext == "pdf":
        text = _pdf(data, notes)
    elif _is_image(data) or ext in {"png", "jpg", "jpeg", "gif", "bmp", "tif", "tiff", "webp"}:
        text = _ocr_image_bytes(data)
        notes.append("Read with OCR from an image. Check the text for recognition errors.")
    elif data[:2] == b"PK" or ext in {"docx", "odt", "docm", "dotx"}:
        text = _zip_document(data, ext)
    elif data.lstrip()[:5] == b"{\\rtf" or ext == "rtf":
        text = _rtf(_decode(data))
    elif ext == "fdx" or b"<FinalDraft" in data[:2000]:
        text = _fdx(data)
    elif ext in {"html", "htm", "xhtml"} or re.match(rb"\s*(<!doctype html|<html)", data[:200], re.I):
        text = _html(_decode(data))
    elif _looks_binary(data):
        text = _recover_binary_text(data)
        notes.append("This looks like a binary file (for example an old .doc). Text was recovered on a "
                     "best-effort basis; saving it as .docx or PDF gives cleaner results.")
    else:
        text = _decode(data)

    text = _tidy(text)
    if len(re.sub(r"\s", "", text)) < 20:
        raise ExtractionError("No readable text was found in this file.")
    return text, notes


# --------------------------------------------------------------------------
# helpers: encodings and binary detection
# --------------------------------------------------------------------------
def _decode(data: bytes) -> str:
    if data[:3] == b"\xef\xbb\xbf":
        return data[3:].decode("utf-8", errors="replace")
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    # UTF-16 without BOM: lots of NUL bytes in alternating positions
    if len(data) > 8 and data[1::2].count(0) > len(data) * 0.4:
        return data.decode("utf-16-le", errors="replace")
    if len(data) > 8 and data[0::2].count(0) > len(data) * 0.4:
        return data.decode("utf-16-be", errors="replace")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _looks_binary(data: bytes) -> bool:
    sample = data[:4096]
    if sample[:2] in (b"\xff\xfe", b"\xfe\xff") or sample[:3] == b"\xef\xbb\xbf":
        return False
    if sample[1::2].count(0) > len(sample) * 0.4 or sample[0::2].count(0) > len(sample) * 0.4:
        return False  # UTF-16 text
    controls = sum(1 for b in sample if b < 9 or 13 < b < 32)
    return controls > len(sample) * 0.1


def _recover_binary_text(data: bytes) -> str:
    """Pull readable runs out of a binary file (UTF-16LE and 8-bit), keeping the longer result."""
    u16 = re.findall(rb"(?:[\x20-\x7e\x0d\x0a\x09]\x00){4,}", data)
    t16 = "\n".join(m.decode("utf-16-le", errors="ignore") for m in u16)
    t8 = "\n".join(m.decode("cp1252", errors="ignore") for m in re.findall(rb"[\x20-\x7e\x0d\x0a\x09\x80-\xff]{6,}", data))
    best = t16 if len(t16) >= len(t8) * 0.6 else t8
    # keep only lines that look like prose or screenplay text
    def wordy(l: str) -> bool:
        s = l.strip()
        return (len(s) >= 2 and sum((c.isascii() and c.isalpha()) or c in " .,'!?-():" for c in s) / len(s) >= 0.9
                and bool(re.search(r"[A-Za-z]*[aeiouAEIOU][A-Za-z]*", s)) and bool(re.search(r"[A-Za-z]{3,}", s)))
    lines = [l for l in best.replace("\r", "\n").split("\n") if wordy(l)]
    # Random bytes can produce a few word-like fragments; real documents produce many.
    common = re.compile(r"\b(the|and|you|to|of|is|it|in|that|what|was|for|on|with|at|this|me|my|her|his|they|we|are|not|but|int|ext|day|night)\b", re.I)
    if sum(len(common.findall(l)) for l in lines) < 5:
        return ""
    return "\n".join(lines)


def _tidy(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x0c", "\n").replace("\u00a0", " ")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip("\n") + "\n"


# --------------------------------------------------------------------------
# screenplay spacing restoration
# --------------------------------------------------------------------------
def restore_screenplay_spacing(lines: list[tuple[int, str]]) -> str:
    """lines = [(indent_in_chars, text)]. Re-insert the blank lines a screenplay needs.

    Rules: blank line before scene headings, transitions and character cues; a dialogue
    block ends when indentation returns to the action margin.
    """
    rows = [(i, t.strip()) for i, t in lines]
    nonblank = [i for i, t in rows if t]
    if not nonblank:
        return ""
    blank_ratio = sum(1 for _, t in rows if not t) / max(1, len(rows))
    margin = min(nonblank)
    if blank_ratio > 0.15:  # spacing already present: just dedent
        return "\n".join(t for _, t in rows)

    out: list[str] = []
    in_speech = False
    speech_indent: int | None = None   # indent of the first dialogue line after a cue
    spoken = 0                         # dialogue lines in the current speech
    for k, (indent, t) in enumerate(rows):
        if not t:
            out.append(""); in_speech = False; continue
        nxt = next((r for r in rows[k + 1:] if r[1]), None)
        is_heading = bool(SCENE.match(t))
        is_trans = bool(TRANSITION.match(t))
        is_cue = (not is_heading and not is_trans and bool(CUE.match(t)) and len(t) <= 40
                  and nxt is not None and not SCENE.match(nxt[1]) and not CUE.match(nxt[1]))
        is_paren = t.startswith("(")
        ends_speech = False
        if in_speech and not is_paren and not is_cue:
            if speech_indent is not None and speech_indent > margin + 2:
                ends_speech = indent <= margin + 2          # indentation tells us
            else:
                ends_speech = spoken >= 1                   # no indentation: one paragraph per speech
        if (is_heading or is_trans or is_cue or ends_speech) and out and out[-1] != "":
            out.append("")
        out.append(t)
        if is_cue:
            in_speech, speech_indent, spoken = True, None, 0
        elif is_heading or is_trans or ends_speech:
            in_speech = False
            if is_heading or is_trans:
                out.append("")
        elif in_speech and not is_paren:
            if speech_indent is None:
                speech_indent = indent
            spoken += 1
    return "\n".join(out)


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------
def _pdf(data: bytes, notes: list[str]) -> str:
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise ExtractionError("This PDF is password-protected.") from exc
        pages = list(reader.pages)
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(f"Could not open this PDF: {exc}") from exc

    chunks = []
    for page in pages:
        try:
            chunks.append(page.extract_text(extraction_mode="layout") or "")
        except Exception:
            chunks.append(page.extract_text() or "")
    text = "\n".join(chunks)
    letters = len(re.findall(r"[A-Za-z]", text))
    if letters >= 40 * max(1, len(pages)) * 0.3:
        lines = [(len(l) - len(l.lstrip(" ")), l) for l in text.replace("\r", "").split("\n")]
        return restore_screenplay_spacing(lines)

    # Scanned PDF: OCR the page images.
    out = []
    for page in pages[:MAX_OCR_PAGES]:
        for img in getattr(page, "images", []):
            try:
                out.append(_ocr_image_bytes(img.data))
            except ExtractionError:
                continue
    if not out:
        raise ExtractionError("This PDF has no selectable text and no readable page images.")
    notes.append("This PDF is scanned, so it was read with OCR. Check the text for recognition errors.")
    if len(pages) > MAX_OCR_PAGES:
        notes.append(f"Only the first {MAX_OCR_PAGES} pages were read with OCR.")
    return "\n\n".join(out)


# --------------------------------------------------------------------------
# OCR (images, scanned PDFs)
# --------------------------------------------------------------------------
_ocr_engine = None


def _is_image(data: bytes) -> bool:
    return (data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff" or data[:4] in (b"GIF8", b"II*\x00", b"MM\x00*")
            or data[:2] == b"BM" or (data[:4] == b"RIFF" and data[8:12] == b"WEBP"))


def _ocr_image_bytes(data: bytes) -> str:
    global _ocr_engine
    try:
        import numpy as np
        from PIL import Image
        from rapidocr_onnxruntime import RapidOCR
    except ImportError as exc:
        raise ExtractionError("Reading images needs the OCR package: pip install rapidocr_onnxruntime") from exc
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as exc:
        raise ExtractionError("This image could not be opened.") from exc
    if img.width < 1600:  # small or low-resolution pages read far better when enlarged
        scale = 1600 / img.width
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
    if _ocr_engine is None:
        _ocr_engine = RapidOCR()
    result, _ = _ocr_engine(np.array(img))
    if not result:
        raise ExtractionError("No text could be recognised in this image.")

    # result: [[box(4 points), text, score], ...] -> rebuild lines in reading order
    items = []
    for box, txt, _score in result:
        xs = [p[0] for p in box]; ys = [p[1] for p in box]
        items.append({"x": min(xs), "y": (min(ys) + max(ys)) / 2, "h": max(ys) - min(ys), "w": max(xs) - min(xs), "t": txt})
    items.sort(key=lambda i: (i["y"], i["x"]))
    med_h = sorted(i["h"] for i in items)[len(items) // 2] or 10
    lines: list[list[dict]] = []
    for it in items:
        if lines and abs(lines[-1][0]["y"] - it["y"]) < med_h * 0.5:
            lines[-1].append(it)
        else:
            lines.append([it])
    char_w = sum(i["w"] / max(1, len(i["t"])) for i in items) / len(items) or 8
    left = min(i["x"] for i in items)
    rows: list[tuple[int, str]] = []
    prev_y = None
    for ln in lines:
        ln.sort(key=lambda i: i["x"])
        y = ln[0]["y"]
        if prev_y is not None and y - prev_y > med_h * 2.2:
            rows.append((0, ""))  # a visible gap on the page = blank line
        rows.append((int((ln[0]["x"] - left) / char_w), _fix_ocr(" ".join(i["t"] for i in ln))))
        prev_y = y
    return restore_screenplay_spacing(rows)


def _fix_ocr(t: str) -> str:
    """Repair the usual OCR slips in screenplay text."""
    t = unicodedata.normalize("NFKC", t)  # full-width punctuation -> ASCII
    t = re.sub(r"\b(MR|MRS|MS|DR|ST|PROF)\.(?=[A-Z])", r"\1. ", t)  # MR.SHARMA -> MR. SHARMA
    t = re.sub(r"^(INT|EXT|INT\./EXT|EXT\./INT|I/E|EST)\.(?=\S)", r"\1. ", t)  # INT.ROOM -> INT. ROOM
    if SCENE.match(t):
        t = re.sub(r"\s*-\s*(?=(DAY|NIGHT|LATER|CONTINUOUS|MORNING|EVENING|AFTERNOON|DUSK|DAWN|SUNSET|SUNRISE|MOMENTS LATER)\b)", " - ", t)
    # ages and numbers in brackets: (l6) -> (16), (5Os) -> (50s)
    t = re.sub(r"\(([0-9lIO]{1,3})(s?)\)", lambda m: "(" + m.group(1).translate(str.maketrans("lIO", "110")) + m.group(2) + ")", t)
    return t


# --------------------------------------------------------------------------
# Word .docx / OpenDocument .odt
# --------------------------------------------------------------------------
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
TEXT_NS = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"


def _zip_document(data: bytes, ext: str) -> str:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ExtractionError("This file is damaged or is not a supported document.") from exc
    names = set(z.namelist())
    if "word/document.xml" in names:
        return _docx(z.read("word/document.xml"))
    if "content.xml" in names:
        return _odt(z.read("content.xml"))
    raise ExtractionError("This zip-based file isn't a Word or OpenDocument file. Save it as .docx, .pdf or .txt.")


def _paragraphs_to_screenplay(paras: list[tuple[int, str]]) -> str:
    """Word/ODT paragraphs (indent, text) -> screenplay text with blank lines restored."""
    lines: list[tuple[int, str]] = []
    for indent, t in paras:
        for i, part in enumerate(t.split("\n")):
            lines.append((indent, part))
    return restore_screenplay_spacing(lines)


def _docx(xml: bytes) -> str:
    root = ET.fromstring(xml)
    paras = []
    for p in root.iter(W + "p"):
        parts = []
        for node in p.iter():
            if node.tag == W + "t" and node.text:
                parts.append(node.text)
            elif node.tag == W + "tab":
                parts.append("    ")
            elif node.tag in (W + "br", W + "cr"):
                parts.append("\n")
        ind = p.find(f"{W}pPr/{W}ind")
        indent = 0
        if ind is not None:
            twips = ind.get(W + "left") or ind.get(W + "start") or "0"
            try:
                indent = int(int(twips) / 144)  # ~1 character of 12pt Courier = 144 twips
            except ValueError:
                indent = 0
        paras.append((indent, "".join(parts)))
    return _paragraphs_to_screenplay(paras)


def _odt(xml: bytes) -> str:
    root = ET.fromstring(xml)
    paras = []
    for p in root.iter():
        if p.tag in (TEXT_NS + "p", TEXT_NS + "h"):
            parts = []
            def walk(n):
                if n.text: parts.append(n.text)
                for c in n:
                    if c.tag == TEXT_NS + "tab": parts.append("    ")
                    elif c.tag == TEXT_NS + "line-break": parts.append("\n")
                    elif c.tag == TEXT_NS + "s": parts.append(" " * int(c.get(TEXT_NS + "c", "1")))
                    else: walk(c)
                    if c.tail: parts.append(c.tail)
            walk(p)
            paras.append((0, "".join(parts)))
    return _paragraphs_to_screenplay(paras)


# --------------------------------------------------------------------------
# Final Draft .fdx
# --------------------------------------------------------------------------
def _fdx(data: bytes) -> str:
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ExtractionError("This Final Draft file could not be read.") from exc
    out: list[str] = []
    content = root.find("Content")
    paragraphs = (content if content is not None else root).iter("Paragraph")
    for p in paragraphs:
        kind = (p.get("Type") or "Action").lower()
        text = "".join("".join(t.itertext()) for t in p.findall("Text")).strip()
        if not text:
            continue
        if kind in ("character",):
            out += ["", text.upper()]
        elif kind in ("dialogue", "parenthetical"):
            out.append(text)
        elif kind in ("scene heading", "shot", "transition"):
            out += ["", text.upper(), ""]
        else:  # action, general, cast list...
            out += ["", text]
    return "\n".join(out)


# --------------------------------------------------------------------------
# RTF / HTML
# --------------------------------------------------------------------------
def _rtf(rtf: str) -> str:
    """Minimal RTF -> text: drops groups like fonttbl, handles \\par, \\line, \\tab, \\'hh and \\uN."""
    out, stack, ignorable, i = [], [], False, 0
    skip_groups = ("fonttbl", "colortbl", "stylesheet", "info", "pict", "header", "footer", "listtable", "generator")
    token = re.compile(r"\\([a-z]{1,32})(-?\d{1,10})?[ ]?|\\'([0-9a-f]{2})|\\([^a-z])|([{}])|[\r\n]+|(.)", re.I | re.S)
    uc_skip = 0
    for m in token.finditer(rtf):
        word, arg, hexc, sym, brace, char = m.groups()
        if brace == "{":
            stack.append(ignorable)
        elif brace == "}":
            ignorable = stack.pop() if stack else False
        elif sym:
            if sym == "*":
                ignorable = True
            elif not ignorable and sym in "\\{}":
                out.append(sym)
            elif not ignorable and sym == "~":
                out.append(" ")
        elif word:
            w = word.lower()
            if w in skip_groups:
                ignorable = True
            elif ignorable:
                continue
            elif w in ("par", "line", "sect", "page"):
                out.append("\n")
            elif w == "tab":
                out.append("    ")
            elif w == "u" and arg:
                out.append(chr(int(arg) % 65536)); uc_skip = 1
        elif hexc and not ignorable:
            if uc_skip:
                uc_skip = 0
            else:
                out.append(bytes([int(hexc, 16)]).decode("cp1252", errors="replace"))
        elif char and not ignorable:
            if uc_skip:
                uc_skip = 0
            else:
                out.append(char)
    lines = [(len(l) - len(l.lstrip()), l) for l in "".join(out).split("\n")]
    return restore_screenplay_spacing(lines)


class _HTMLText(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "pre", "section", "article"}

    def __init__(self):
        super().__init__(); self.parts = []; self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"): self.skip += 1
        elif tag == "br": self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"): self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK: self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip: self.parts.append(data)


def _html(html: str) -> str:
    p = _HTMLText(); p.feed(html)
    raw = re.sub(r"\n\s*\n+", "\n", "".join(p.parts))  # block tags create spurious blank lines
    lines = [(len(l) - len(l.lstrip()), l) for l in raw.split("\n")]
    return restore_screenplay_spacing(lines)
