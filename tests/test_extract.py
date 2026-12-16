"""Every supported file format must come out as screenplay text the analyser understands."""
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from backend.app import app
from backend.engine import analyze
from backend.engine.extract import ExtractionError, extract_text

client = TestClient(app)

HEADING, CUE, SPEECH = "INT. CLASSROOM - DAY", "MR. SHARMA", "Maya, stop flapping and look me in the eye."
ACTION = "MAYA (16), autistic, sits at the back."


def check(text):
    """The extracted text must parse into the right scene, speaker and findings."""
    r = analyze(text)
    assert "MR. SHARMA" in {c["name"] for c in r["characters"]}, text
    ids = {f["rule_id"] for f in r["findings"]}
    assert {"comm.stop-stimming", "comm.eye-contact"} <= ids, (ids, text)


def docx_bytes(paras, indent_speech=True):
    body = ""
    for kind, t in paras:
        ind = '<w:pPr><w:ind w:left="1440"/></w:pPr>' if indent_speech and kind == "speech" else ""
        body += f'<w:p>{ind}<w:r><w:t xml:space="preserve">{t}</w:t></w:r></w:p>'
    xml = ('<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
           f'wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


PARAS = [("h", HEADING), ("a", ACTION), ("cue", CUE), ("speech", SPEECH), ("a", "Everyone waits.")]


@pytest.mark.parametrize("indent", [True, False])
def test_docx_without_blank_paragraphs(indent):
    text, _ = extract_text("script.docx", docx_bytes(PARAS, indent))
    check(text)
    assert "Everyone waits." not in analyze(text)["lines"][analyze(text)["lines"].index(SPEECH) + 1]


def test_odt():
    xml = ('<?xml version="1.0"?><office:document-content xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
           'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"><office:body><office:text>'
           + "".join(f"<text:p>{t}</text:p>" for _, t in PARAS) + "</office:text></office:body></office:document-content>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("content.xml", xml)
    check(extract_text("script.odt", buf.getvalue())[0])


def test_final_draft_fdx():
    fdx = f"""<?xml version="1.0" encoding="UTF-8"?><FinalDraft DocumentType="Script"><Content>
      <Paragraph Type="Scene Heading"><Text>{HEADING}</Text></Paragraph>
      <Paragraph Type="Action"><Text>{ACTION}</Text></Paragraph>
      <Paragraph Type="Character"><Text>{CUE}</Text></Paragraph>
      <Paragraph Type="Dialogue"><Text>Maya, stop flapping </Text><Text>and look me in the eye.</Text></Paragraph>
    </Content></FinalDraft>""".encode()
    check(extract_text("script.fdx", fdx)[0])


def test_rtf():
    rtf = ("{\\rtf1\\ansi{\\fonttbl{\\f0 Courier;}}\\f0 " + HEADING + "\\par " + ACTION + "\\par "
           + CUE + "\\par " + SPEECH + "\\par Caf\\'e9 scene.\\par}")
    text, _ = extract_text("script.rtf", rtf.encode())
    check(text)
    assert "Café" in text and "fonttbl" not in text and "Courier" not in text


def test_html():
    html = f"<html><head><style>p{{}}</style></head><body><p>{HEADING}</p><p>{ACTION}</p><p>{CUE}</p><p>{SPEECH}</p></body></html>"
    check(extract_text("script.html", html.encode())[0])


@pytest.mark.parametrize("enc", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_text_encodings(enc):
    raw = f"{HEADING}\n\n{ACTION} Café.\n\n{CUE}\n{SPEECH}\n"
    text, _ = extract_text("script.txt", raw.encode(enc))
    check(text)
    assert "Café" in text


def test_unknown_extension_but_text():
    check(extract_text("script.screenplay", f"{HEADING}\n\n{ACTION}\n\n{CUE}\n{SPEECH}\n".encode())[0])


def test_binary_word_doc_recovery():
    # Old .doc files store text as UTF-16LE runs inside binary data.
    blob = b"\xd0\xcf\x11\xe0" + b"\x00\x01\x02" * 300
    for line in (HEADING, "", ACTION, "", CUE, SPEECH):
        blob += (line + "\r").encode("utf-16-le") + b"\x00\x05\x00"
    text, notes = extract_text("old.doc", blob)
    assert notes and "comm.stop-stimming" in {f["rule_id"] for f in analyze(text)["findings"]}


def test_garbage_is_rejected_cleanly():
    import random
    with pytest.raises(ExtractionError):
        extract_text("x.bin", random.Random(7).randbytes(20000))


def _page_image():
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (1300, 520), "white")
    d = ImageDraw.Draw(img)
    # Screenplays are set in Courier; fall back to a common monospace font, then Pillow's own.
    for name in ("cour.ttf", "Courier New.ttf", "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf"):
        try:
            f = ImageFont.truetype(name, 30); break
        except OSError:
            continue
    else:
        f = ImageFont.load_default(size=30)
    for y, x, t in [(30, 40, HEADING), (110, 40, ACTION), (200, 520, CUE), (245, 260, SPEECH), (330, 40, "Everyone waits.")]:
        d.text((x, y), t, fill="black", font=f)
    return img


def test_image_ocr():
    buf = io.BytesIO(); _page_image().save(buf, "PNG")
    text, notes = extract_text("page.png", buf.getvalue())
    assert notes and "OCR" in notes[0]
    check(text)


def test_scanned_pdf_ocr():
    buf = io.BytesIO(); _page_image().save(buf, "PDF")
    text, notes = extract_text("scan.pdf", buf.getvalue())
    assert any("scanned" in n for n in notes)
    check(text)


def test_extract_endpoint_returns_notes():
    buf = io.BytesIO(); _page_image().save(buf, "PNG")
    r = client.post("/api/extract", files={"file": ("page.png", buf.getvalue(), "image/png")})
    assert r.status_code == 200 and r.json()["notes"] and "MR. SHARMA" in r.json()["text"]


def test_prose_paragraphs_still_checked():
    prose = ("Maya is autistic. Her teacher told her to stop flapping and look him in the eye. "
             "The doctor said she suffers from autism.")
    ids = {f["rule_id"] for f in analyze(prose)["findings"]}
    assert {"comm.stop-stimming", "comm.eye-contact", "lang.suffers"} <= ids
