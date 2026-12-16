"""Optional deep-analysis layer powered by Claude.

The rules engine catches explicit words and phrases. An LLM catches what
keywords cannot: subtext, a character arc that only exists to inspire others,
a joke whose target is a disability, a scene that frames stimming as creepy
through camera direction, etc.

Claude is asked for STRUCTURED output (validated by Pydantic), so the response
can be merged straight into the same report the rules engine produces.

If no API key is configured, or the call fails, the app keeps working with
rules-only results - the AI layer is an enhancement, never a single point of failure.
"""
from __future__ import annotations

import os
from typing import Literal

from pydantic import BaseModel, Field

MODEL = os.getenv("INCLUSISCRIPT_MODEL", "claude-opus-5-5")
MAX_CHARS = 300_000  # ~75k tokens; long feature scripts fit comfortably

SYSTEM_PROMPT = """You are a disability-inclusion script consultant for film and television.
You review screenplays for (1) insensitive or outdated language about disability and
mental health, (2) stereotypical portrayals and tropes (inspiration porn, pity/tragedy,
magical cure, savant, dangerous madman, emotionless robot, disability as punchline,
infantilisation, defined only by disability), and (3) how neurodivergent characters'
communication styles are portrayed (literal speech, info-dumping, stimming, eye contact,
AAC, stutters, tics) and how other characters respond to them.

Ground your guidance in the NCDJ Disability Language Style Guide, APA bias-free language
guidance, and the preferences of disabled and autistic self-advocates (identity-first
language for autistic, Deaf and blind communities unless a character self-identifies otherwise).

Rules:
- Distinguish the WRITER's voice (action lines) from a CHARACTER's voice. A bigoted
  character can be valid storytelling if the narrative challenges them - say so.
- Quote the exact line text in `quote` so it can be located in the script.
- Focus on what keyword matching would miss: subtext, arcs, framing, who gets agency.
- Also note what the script does WELL.
- Be specific and constructive. Writers are your audience, not defendants."""


class AIFinding(BaseModel):
    category: Literal["language", "stereotype", "communication", "representation"]
    severity: Literal["high", "medium", "low"]
    title: str = Field(description="Short label, e.g. 'Trope: Magical cure'")
    quote: str = Field(description="Exact text from the script this refers to")
    why: str = Field(description="Why it is a problem, 1-2 sentences")
    suggestion: str = Field(description="A concrete rewrite or direction")
    voice: str = Field(description="'WRITER' for action lines, otherwise the speaking character")


class AIReport(BaseModel):
    summary: str = Field(description="3-4 sentence overall assessment")
    strengths: list[str]
    findings: list[AIFinding]
    character_notes: list[str] = Field(description="One note per disabled or neurodivergent character")


def ai_available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


def run_ai_analysis(script_text: str) -> dict:
    """Return {"ok": True, ...report} or {"ok": False, "error": "..."}; never raises."""
    if not ai_available():
        return {"ok": False, "error": "AI layer is off: set ANTHROPIC_API_KEY to enable it."}
    if len(script_text) > MAX_CHARS:
        return {"ok": False, "error": f"Script is longer than {MAX_CHARS:,} characters; "
                                       "AI layer skipped (rules results are complete)."}
    try:
        import anthropic

        client = anthropic.Anthropic()
        response = client.messages.parse(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            output_config={"effort": "medium"},
            messages=[{
                "role": "user",
                "content": "Review this screenplay. Line numbers are prefixed for reference.\n\n"
                           + _number_lines(script_text),
            }],
            output_format=AIReport,
        )
        if response.stop_reason == "refusal":
            return {"ok": False, "error": "The model declined to analyse this script."}
        report: AIReport | None = response.parsed_output
        if report is None:
            return {"ok": False, "error": "The model returned no structured report."}
        data = report.model_dump()
        data["model"] = MODEL
        data["ok"] = True
        return data
    except Exception as exc:  # network, auth, rate limit, validation - degrade gracefully
        return {"ok": False, "error": f"AI analysis failed: {type(exc).__name__}: {exc}"}


def _number_lines(text: str) -> str:
    return "\n".join(f"{i:>5}| {line}" for i, line in enumerate(text.splitlines(), 1))


def locate_quotes(ai_findings: list[dict], lines: list[str]) -> list[dict]:
    """Attach a line number to each AI finding by locating its quote in the script."""
    lowered = [l.lower() for l in lines]
    out = []
    for f in ai_findings:
        q = (f.get("quote") or "").strip().lower()
        line_no = None
        if q:
            probe = q[:60]
            for i, l in enumerate(lowered):
                stripped = l.strip()
                if (probe in l) or (len(stripped) > 15 and stripped in q):
                    line_no = i + 1
                    break
        out.append({**f, "line": line_no, "text": lines[line_no - 1].strip() if line_no else f.get("quote", ""),
                    "match": f.get("quote", ""), "source": "ai", "context_note": "",
                    "rule_id": "ai." + f.get("category", "note")})
    return out
