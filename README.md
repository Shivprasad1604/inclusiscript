# InclusiScript 🎬

**AI-powered inclusivity analysis for film and television scripts.**

It reads a screenplay and flags three things:

1. **Insensitive language**: slurs, outdated terms ("wheelchair-bound", "suffers from autism") and casual ableism ("I'm so OCD").
2. **Stereotypical portrayals**: 9 documented disability tropes (inspiration porn, magical cure, autistic savant, dangerous madman, emotionless robot, disability as punchline, and more).
3. **Neurodiverse communication styles**: whether other characters police eye contact, suppress stimming, call literal speech "weird", or talk *about* a neurodivergent character instead of *with* them. It also rewards respectful portrayals: AAC, sign language, accommodations, and patience.

It also scores **representation and agency**: dialogue share for each character, silent disabled characters, and the **Spotlight Test**, a Bechdel-style test for disability representation.

---

## Quick start (Windows)

Double-click **`run.bat`**. The first run installs everything, then the app opens at **http://localhost:8000**.

Manual setup, on any OS:

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.app:app --reload
```

Deep links for demos:
- `http://localhost:8000/?demo=01_first_draft` opens the first draft's overview
- `http://localhost:8000/?demo=01_first_draft&view=workspace` opens the annotated script
- `http://localhost:8000/?compare=1&view=compare` compares the two sample drafts

### Optional: Deep AI analysis (Claude)

```bash
set ANTHROPIC_API_KEY=your_key      # macOS/Linux: export ANTHROPIC_API_KEY=your_key
```

Restart the server, then switch on **Deep review with Claude** on the Import page. Without a key the rules engine still works fully, and the AI layer is simply switched off.

### Supported files

| Format | Notes |
|---|---|
| PDF | Text PDFs keep their screenplay layout. Scanned PDFs are read with OCR. |
| Word `.docx`, OpenDocument `.odt`, `.rtf` | Indentation is used to recover cues and dialogue. |
| Final Draft `.fdx`, Fountain, `.txt`, `.md` | Any common encoding (UTF-8, UTF-16, Windows-1252). |
| HTML | Text and line breaks are kept; styling is ignored. |
| Images (`.png`, `.jpg`, …) | Photos or screenshots of script pages, read with OCR. |
| Old Word `.doc` | Best effort. Saving as `.docx` or PDF gives cleaner results. |

OCR quality depends on the scan, so check the imported text before relying on the score. Analysis is English only.

### Run the tests

```bash
pytest -q        # 37 tests: parser, language, tropes, communication, scoring, API, file import
```

## Project structure

```
backend/
  app.py              FastAPI REST API + serves the dashboard
  engine/
    parser.py         Screenplay parser (scenes, characters, dialogue, action)
    lexicon.py        Knowledge base: 50+ patterns (NCDJ / APA / self-advocate guidance)
    analyzer.py       Rules engine, character detection, Spotlight Test, scoring
    extract.py        File import: PDF (incl. scanned, via OCR), Word, Final Draft,
                      OpenDocument, RTF, HTML, images, text in any common encoding
    ai.py             Claude layer with Pydantic-validated structured output
frontend/index.html   Workspace UI (vanilla JS, no build step): Import, Overview,
                      Workspace (3 resizable panels) and Compare drafts
samples/              Demo scripts: problematic first draft vs revised draft
tests/                pytest suite (37 tests)
docs/                 Project explanation
index.py              Root entry point for hosts that look for an app there (e.g. Vercel)
Dockerfile, render.yaml   Deployment
```

## Deploy

**Render (recommended, free tier):** sign in at render.com with GitHub, choose **New → Blueprint** and pick this repository. `render.yaml` builds the `Dockerfile`, so every feature works, including OCR. Add `ANTHROPIC_API_KEY` in the service's environment settings to turn on the Claude layer.

**Any Docker host:**

```bash
docker build -t inclusiscript .
docker run -p 8000:8000 -e ANTHROPIC_API_KEY=your_key inclusiscript
```

## API

| Method | Path | Body |
|---|---|---|
| GET | `/api/health` | none |
| POST | `/api/analyze` | `{"text": "...", "use_ai": false}` |
| POST | `/api/extract` | multipart: `file`; returns `{name, text, notes}` |
| POST | `/api/analyze-file` | multipart: `file` (any supported format, up to 25 MB), `use_ai` |
| GET | `/api/samples`, `/api/samples/{name}` | none |

Interactive API docs are at `/docs` (Swagger UI, generated automatically by FastAPI).

> InclusiScript supports writers. It does not replace sensitivity readers or consultants with lived experience.
