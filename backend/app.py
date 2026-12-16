"""InclusiScript API - FastAPI backend.

Endpoints
  GET  /                  -> the web dashboard (frontend/index.html)
  GET  /api/health        -> status + whether the AI layer is enabled
  GET  /api/samples       -> list of bundled demo scripts
  GET  /api/samples/{n}   -> one demo script's text
  POST /api/analyze       -> analyse pasted text   (JSON: {"text": "...", "use_ai": false})
  POST /api/extract       -> any script file -> plain text (PDF, scanned PDF, image, .docx,
                             .fdx, .odt, .rtf, .html, .txt/.fountain in any encoding)
  POST /api/analyze-file  -> extract + analyse in one call

Run:  uvicorn backend.app:app --reload     (from the project root)
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .engine import ai_available, analyze, locate_quotes, run_ai_analysis
from .engine.extract import ExtractionError, extract_text as extract_file_text

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend" / "index.html"
SAMPLES = ROOT / "samples"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25 MB
MAX_TEXT_CHARS = 1_000_000

app = FastAPI(title="InclusiScript", version="1.0.0",
              description="AI-powered inclusivity analysis for film and TV scripts.")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_CHARS)
    use_ai: bool = False


def _run(text: str, use_ai: bool) -> dict:
    if not text.strip():
        raise HTTPException(400, "The script is empty.")
    report = analyze(text)
    report["ai"] = {"enabled": ai_available(), "used": False}
    if use_ai:
        ai = run_ai_analysis(text)
        if ai.get("ok"):
            report["findings"].extend(locate_quotes(ai.get("findings", []), report["lines"]))
            report["ai"] = {"enabled": True, "used": True, "model": ai.get("model"),
                            "summary": ai.get("summary", ""), "strengths": ai.get("strengths", []),
                            "character_notes": ai.get("character_notes", [])}
        else:
            report["ai"] = {"enabled": ai_available(), "used": False, "error": ai.get("error")}
    return report


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(FRONTEND)


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_enabled": ai_available()}


@app.get("/api/samples")
def list_samples():
    return sorted(p.stem for p in SAMPLES.glob("*.txt"))


@app.get("/api/samples/{name}")
def get_sample(name: str):
    path = (SAMPLES / f"{name}.txt").resolve()
    if path.parent != SAMPLES.resolve() or not path.exists():
        raise HTTPException(404, "Sample not found.")
    return {"name": name, "text": path.read_text(encoding="utf-8")}


@app.post("/api/analyze")
async def analyze_text(req: AnalyzeRequest):
    return await run_in_threadpool(_run, req.text, req.use_ai)


async def _read_upload(file: UploadFile) -> tuple[str, list[str]]:
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"File too large (max {MAX_UPLOAD_BYTES // (1024 * 1024)} MB).")
    try:
        # OCR and PDF parsing are CPU-bound: keep them off the event loop.
        return await run_in_threadpool(extract_file_text, file.filename or "", data)
    except ExtractionError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/extract")
async def extract_text(file: UploadFile = File(...)):
    """Return the plain text of any uploaded script file (used for previews before analysis)."""
    text, notes = await _read_upload(file)
    return {"name": file.filename, "text": text, "notes": notes}


@app.post("/api/analyze-file")
async def analyze_file(file: UploadFile = File(...), use_ai: bool = Form(False)):
    text, notes = await _read_upload(file)
    report = await run_in_threadpool(_run, text, use_ai)
    report["import_notes"] = notes
    return report
