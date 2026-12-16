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
    ai.py             Claude layer with Pydantic-validated structured output
frontend/index.html   Workspace UI (vanilla JS, no build step): Import, Overview,
                      Workspace (3 resizable panels) and Compare drafts
samples/              Demo scripts: problematic first draft vs revised draft
tests/                pytest suite
docs/                 Project explanation + video script
Dockerfile, render.yaml, .github/workflows/ci.yml   Deployment + CI
```

## API

| Method | Path | Body |
|---|---|---|
| GET | `/api/health` | none |
| POST | `/api/analyze` | `{"text": "...", "use_ai": false}` |
| POST | `/api/analyze-file` | multipart: `file` (any supported format, up to 25 MB), `use_ai` |
| GET | `/api/samples`, `/api/samples/{name}` | none |

Interactive API docs are at `/docs` (Swagger UI, generated automatically by FastAPI).

> InclusiScript supports writers. It does not replace sensitivity readers or consultants with lived experience.
