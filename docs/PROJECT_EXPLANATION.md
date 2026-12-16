# InclusiScript: Project Explanation

**Option 1:** AI-powered media inclusivity analysis tool for film and TV scripts.

---

## 1. Technology stack

| Layer | Technology | Why |
|---|---|---|
| Language | **Python 3.12** | Strongest NLP/AI ecosystem; readable |
| Backend API | **FastAPI** + **Uvicorn** (ASGI server) | Async, fast, auto-generated Swagger docs, Pydantic validation built in |
| Data validation | **Pydantic v2** | Validates API requests *and* the AI's JSON output against a schema |
| NLP engine | **Regex-based rules engine** + custom **screenplay parser** | Deterministic, explainable, instant, free, works offline |
| AI layer | **Claude (Anthropic API)** via the official `anthropic` Python SDK, with **structured outputs** | Understands subtext, character arcs and framing that keywords miss |
| File parsing | **pypdf** | Reads PDF screenplays |
| Frontend | **HTML5 + CSS3 + vanilla JavaScript** (Fetch API) | No build step, loads instantly, easy to host |
| Testing | **pytest** + FastAPI **TestClient** | 37 automated tests across parser, rules, scoring, file import and API |
| DevOps | **Docker**, **GitHub Actions CI**, **Render / Google Cloud Run** | Reproducible builds, a test run on every push, one-click cloud deploy |

**Knowledge base sources:** NCDJ Disability Language Style Guide, APA bias-free language guidelines, Autistic Self Advocacy Network guidance on identity-first language, and documented disability tropes from media-representation research.

---

## 2. Core programming concepts

1. **Parsing and tokenisation.** A line-by-line state machine classifies every screenplay line as a scene heading, action, character cue, parenthetical, dialogue or transition. It tracks state (who is speaking now) and keeps line numbers.
2. **Regular expressions.** Over 50 compiled patterns with word boundaries, alternation and **negative lookaheads**, so "the class laughs *with* her" is not flagged as mockery.
3. **Context-aware analysis.** Every match is tagged with its **voice**: the writer (action lines) or a character (dialogue). A slur in a bully's mouth may be deliberate characterisation, so it is weighted less and comes with a note. The same slur in the writer's own description is weighted fully.
4. **Entity attribution.** A nearest-name algorithm attributes each condition to the right person. In "Kabir mimics **Dev's** stutter", the stutter belongs to Dev, not Kabir.
5. **Data structures.** Dataclasses (`Scene`, `Element`, `Rule`), dictionaries, sets and `defaultdict` are used for character metrics. Findings are **deduplicated** on overlapping spans.
6. **Scoring algorithm.** Weighted penalties (high 12, medium 6, low 2), multiplied by 0.75 for a character's voice, feed an **exponential decay curve**: `score = 100 × e^(−penalty / 100)`. Unlike plain subtraction, the score never hits a hard floor at 0, so a script with 25 issues still scores differently from one with 60. Strengths close part of the remaining gap but can never hide an issue. Two guard rails apply: only a script with zero issues can score 100, and any high-severity issue (such as a slur) caps the score at 74, because a clean script can't outweigh a slur. The four category scores use the same curve.
7. **The Spotlight Test.** A custom algorithm inspired by the Bechdel test. Is the disabled character named? Do they speak? Do they talk about anything other than their disability?
8. **REST API design.** JSON and multipart endpoints, HTTP status codes (413 for files that are too large, 415 for unsupported types, 422 for invalid input), CORS, and path-traversal protection.
9. **Async and concurrency.** CPU-bound analysis runs in a thread pool (`run_in_threadpool`), so the event loop never blocks.
10. **Graceful degradation.** The AI call never raises an error. With no key, a network error or a refusal, the user still gets the complete rules-based report.
11. **Structured LLM output.** Claude's answer is constrained to a Pydantic schema (`AIReport`), so it merges into the same report format as the rules engine's results.
12. **Security.** HTML escaping in the UI prevents XSS from script text, upload size limits apply, and the API key stays server-side in environment variables and never reaches the browser.

---

## 3. Implementation approach (hybrid AI)

```
 Script (PDF incl. scans, Word, Final Draft, Fountain, RTF, ODT, HTML, image, text / paste)
          │
          ▼
 ┌──────────────────┐
 │ Screenplay parser│  scenes · characters · dialogue · action · line numbers
 └────────┬─────────┘
          ▼
 ┌──────────────────┐
 │ Character &      │  who is disabled / neurodivergent?
 │ condition finder │  (descriptions + self-identification + nearest-name)
 └────────┬─────────┘
          ▼
 ┌─────────────────────────── Layer 1: Rules engine (instant, explainable) ──┐
 │  Language rules  │  Trope rules  │  Communication rules  │  Strengths     │
 │  (all lines)     │  (all lines)  │  (only scenes with an │  (AAC, sign,   │
 │                  │               │   ND character, only  │   stimming,    │
 │                  │               │   lines aimed AT them)│   patience)    │
 └────────┬──────────────────────────────────────────────────────────────────┘
          ▼
 ┌──────────────────┐
 │ Representation   │  dialogue share · silent characters · agency · Spotlight Test
 └────────┬─────────┘
          ▼
 ┌──────────────────┐   optional
 │ Layer 2: Claude  │  subtext, arcs, framing → structured JSON (Pydantic)
 └────────┬─────────┘
          ▼
 Scoring  →  JSON report  →  Dashboard (score ring, breakdown, findings,
                                        annotated script, export, print-to-PDF)
```

**Why hybrid?** Rules are fast, free, consistent and fully explainable: each flag cites the exact rule and the reason for it. An LLM understands context: a character arc whose only purpose is to inspire others contains no "bad word", but Claude can still spot it. Combining the two gives explainability and depth, and the tool never depends on a single point of failure.

**Build steps followed:**
1. Researched the guidelines and built the knowledge base (`lexicon.py`).
2. Built the screenplay parser and tested it against real screenplay formatting.
3. Built the rules engine, then fixed false positives found during testing (self-identification such as "I'm autistic" is a strength, not an insult).
4. Added representation metrics and the Spotlight Test.
5. Added the Claude layer with structured output and graceful fallback.
6. Built the dashboard and wrote the tests.
7. Validated it with a before/after pair: the first draft scores **29/100 (High risk)** and the rewrite of the same scene scores **92/100 (Excellent)**. The rewrite deliberately keeps three realistic slips (a casual "insane", "such an inspiration", and "overcame his disability"), because real revisions are rarely perfect and the tool should still catch what remains.

---

## 4. Deployment plan

| Stage | What | Tools |
|---|---|---|
| **1. Local** | `run.bat`, or `uvicorn backend.app:app` | venv, pip |
| **2. Containerise** | `Dockerfile` (python:3.12-slim), reads `$PORT` | Docker |
| **3. CI** | Run all tests on every push or PR; block merges that fail | GitHub Actions (`.github/workflows/ci.yml`) |
| **4. Cloud deploy** | `render.yaml` blueprint (free tier, health check on `/api/health`), or `gcloud run deploy --source .` | Render / Google Cloud Run |
| **5. Secrets** | `ANTHROPIC_API_KEY` stored as an environment secret, never in code or in the browser | Render env vars / Google Secret Manager |
| **6. Scale** | Stateless containers scale horizontally; add Redis caching of reports by script hash, plus rate limiting | Cloud Run autoscaling, Redis |
| **7. Monitor** | Health endpoint, request logs, error alerts | Cloud logging, UptimeRobot |

**Privacy:** unreleased scripts are confidential intellectual property. The app does not store scripts; analysis happens in memory and nothing is written to disk. The AI layer is opt-in for each analysis.

**Roadmap:** multilingual scripts, including Hindi and other Indian languages; scene-by-scene timeline charts; a writers'-room collaboration mode; a plugin for screenwriting software; and a fine-tuned classifier trained on consultant-labelled scripts.
