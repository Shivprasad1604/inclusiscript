"""Rules-based inclusivity analyser.

Pipeline:
  1. parse_script()            -> scenes / characters / dialogue
  2. detect_conditions()       -> which characters are disabled or neurodivergent
  3. scan language + tropes    -> every line, tagged with WHO is speaking
                                  (writer's voice vs a character's voice)
  4. scan communication        -> only in scenes where a neurodivergent/disabled
                                  character is present, only lines aimed AT them
  5. representation metrics    -> dialogue share, agency, the "Spotlight Test"
  6. scoring                   -> 0-100 overall + per-category sub-scores
"""
from __future__ import annotations

import math
import re
from collections import defaultdict

from .lexicon import (
    COMMUNICATION_POLICING,
    CONDITION_PATTERNS,
    LANGUAGE_RULES,
    POSITIVE_MARKERS,
    SEVERITY_WEIGHT,
    TROPE_RULES,
    Rule,
)
from .parser import ParsedScript, parse_script

CATEGORY_RULES = (("language", LANGUAGE_RULES), ("stereotype", TROPE_RULES))
SEV_RANK = {"high": 3, "medium": 2, "low": 1}
OVERALL_K = 100   # penalty points that reduce the score to ~37%
CATEGORY_K = 60
HIGH_CAP = 74     # any high-severity issue caps the score inside "Needs work"


def _name_regex(name: str) -> re.Pattern:
    # Match "MAYA", "Maya", "Maya's" - first word of multi-word names too ("DR. SHAH" -> "Shah").
    parts = [p for p in re.split(r"[\s.]+", name) if len(p) > 1 and p.upper() not in {"DR", "MR", "MRS", "MS", "MISS"}]
    alts = {re.escape(name)} | {re.escape(p) for p in parts}
    return re.compile(r"\b(" + "|".join(sorted(alts, key=len, reverse=True)) + r")\b", re.IGNORECASE)


INTRO = re.compile(r"\b([A-Z][A-Z'\-]+(?:\.?\s[A-Z][A-Z'\-]+){0,2})\s*\(\s*\d")


def find_all_characters(parsed: ParsedScript) -> list[str]:
    """Speaking characters + characters introduced in action lines ('DEV (17)') who never speak."""
    names = list(parsed.characters)
    for scene in parsed.scenes:
        for el in scene.elements:
            if el.type == "action":
                for m in INTRO.finditer(el.text):
                    n = m.group(1).strip()
                    if n not in names and not any(n in x or x in n for x in names):
                        names.append(n)
    return names


def _nearest_name(text: str, pos: int, name_res: dict[str, re.Pattern]) -> str | None:
    """The character named closest BEFORE position pos (fallback: closest after)."""
    best_before, best_after = None, None
    for c, rx in name_res.items():
        for m in rx.finditer(text):
            if m.start() <= pos and (best_before is None or m.start() > best_before[1]):
                best_before = (c, m.start())
            elif m.start() > pos and (best_after is None or m.start() < best_after[1]):
                best_after = (c, m.start())
    return (best_before or best_after or (None,))[0]


def detect_conditions(parsed: ParsedScript, names: list[str]) -> dict[str, set[str]]:
    """Return {CHARACTER: {condition labels}} using descriptions and self-identification.

    Each condition word is attributed to the character named nearest before it, so
    "Kabir mimics Dev's stutter" tags DEV, not KABIR.
    """
    found: dict[str, set[str]] = defaultdict(set)
    name_res = {c: _name_regex(c) for c in names}
    self_id = re.compile(r"\b(i'?m|i am|i have|i've got)\b", re.IGNORECASE)

    for scene in parsed.scenes:
        for el in scene.elements:
            hits = [(m.start(), label) for rx, label in CONDITION_PATTERNS for m in rx.finditer(el.text)]
            if not hits:
                continue
            if el.type == "action":
                for pos, label in hits:
                    who = _nearest_name(el.text, pos, name_res)
                    if who:
                        found[who].add(label)
            elif el.type == "dialogue" and el.character:
                if self_id.search(el.text):
                    found[el.character].update(label for _, label in hits)
                else:  # "Maya is autistic" said by someone else
                    for pos, label in hits:
                        who = _nearest_name(el.text, pos, {c: r for c, r in name_res.items() if c != el.character})
                        if who:
                            found[who].add(label)
    return {k: v for k, v in found.items() if v}


def _finding(rule: Rule, category: str, el, scene, match: re.Match, voice: str) -> dict:
    note = ""
    if voice != "WRITER" and category in ("language", "stereotype"):
        note = (f"Spoken by {voice}. If this is deliberate characterisation (e.g. a bully), "
                "make sure the story challenges it rather than endorses it.")
    return {
        "rule_id": rule.id,
        "category": category,
        "severity": rule.severity,
        "title": rule.title,
        "why": rule.why,
        "suggestion": rule.suggestion,
        "line": el.line,
        "text": el.text,
        "match": match.group(0),
        "start": match.start(),
        "end": match.end(),
        "voice": voice,
        "context_note": note,
        "scene": scene.index,
        "scene_heading": scene.heading,
        "source": "rules",
    }


def _dedupe(findings: list[dict]) -> list[dict]:
    """Per line: one finding per rule, and only the most severe one for overlapping spans."""
    findings.sort(key=lambda f: (f["line"], -SEV_RANK.get(f["severity"], 0), f["start"]))
    kept: list[dict] = []
    for f in findings:
        clash = any(
            k["line"] == f["line"] and (
                k["rule_id"] == f["rule_id"]
                or (k["category"] == f["category"] and not (f["end"] <= k["start"] or f["start"] >= k["end"]))
            )
            for k in kept
        )
        if not clash:
            kept.append(f)
    return kept


def analyze(text: str) -> dict:
    parsed = parse_script(text)
    all_names = find_all_characters(parsed)
    conditions = detect_conditions(parsed, all_names)
    nd_names = set(conditions)
    name_res = {c: _name_regex(c) for c in all_names}

    findings: list[dict] = []
    positives: list[dict] = []

    for scene in parsed.scenes:
        # Who is in the scene: speakers + characters named in action lines.
        present = set(scene.characters)
        for el in scene.elements:
            if el.type == "action":
                present |= {c for c, rx in name_res.items() if rx.search(el.text)}
        nd_present = present & nd_names
        # Prose / non-screenplay text has no character cues to detect people from. If the
        # scene itself talks about a disability, still check how others respond to it.
        if not nd_present and any(rx.search(el.text) for el in scene.elements for rx, _ in CONDITION_PATTERNS):
            nd_present = {"(unnamed character)"}

        for el in scene.elements:
            if el.type not in ("action", "dialogue", "parenthetical"):
                continue
            voice = el.character if el.type in ("dialogue", "parenthetical") and el.character else "WRITER"

            for category, rules in CATEGORY_RULES:
                for rule in rules:
                    for m in rule.pattern.finditer(el.text):
                        findings.append(_finding(rule, category, el, scene, m, voice))

            # Communication policing: aimed AT a neurodivergent character by someone else.
            if nd_present and voice not in nd_present:
                for rule in COMMUNICATION_POLICING:
                    m = rule.pattern.search(el.text)
                    if m:
                        f = _finding(rule, "communication", el, scene, m, voice)
                        f["about"] = sorted(nd_present)
                        findings.append(f)

            for rule in POSITIVE_MARKERS:
                m = rule.pattern.search(el.text)
                if m:
                    positives.append({
                        "rule_id": rule.id, "title": rule.title, "why": rule.why,
                        "line": el.line, "text": el.text, "match": m.group(0),
                        "scene": scene.index, "voice": voice,
                    })

    findings = _dedupe(findings)

    # ---------------- Representation metrics ----------------
    total_dialogue = sum(parsed.characters.values()) or 1
    char_scenes: dict[str, set[int]] = defaultdict(set)
    talked_about: dict[str, int] = defaultdict(int)
    for scene in parsed.scenes:
        for el in scene.elements:
            for c, rx in name_res.items():
                if el.type == "dialogue" and el.character == c:
                    char_scenes[c].add(scene.index)
                elif el.type == "action" and rx.search(el.text):
                    char_scenes[c].add(scene.index)
                elif el.type == "dialogue" and el.character != c and rx.search(el.text):
                    talked_about[c] += 1

    characters = []
    every = {c: parsed.characters.get(c, 0) for c in all_names}
    for c, lines in sorted(every.items(), key=lambda kv: -kv[1]):
        characters.append({
            "name": c,
            "dialogue_lines": lines,
            "dialogue_share": round(100 * lines / total_dialogue, 1),
            "scenes": len(char_scenes.get(c, ())),
            "conditions": sorted(conditions.get(c, ())),
            "times_talked_about": talked_about.get(c, 0),
        })

    # Spotlight Test - a Bechdel-style test for disability representation.
    disability_words = re.compile("|".join(rx.pattern for rx, _ in CONDITION_PATTERNS), re.IGNORECASE)
    spotlight = []
    for c in sorted(nd_names):
        own = [el.text for s in parsed.scenes for el in s.elements
               if el.type == "dialogue" and el.character == c]
        other_topics = [t for t in own if not disability_words.search(t)]
        checks = {
            "named_character": True,
            "speaks_for_themselves": len(own) > 0,
            "talks_about_more_than_disability": len(other_topics) >= 2,
        }
        spotlight.append({"name": c, "checks": checks, "passed": all(checks.values())})

        def rep(title, why, suggestion, severity="medium"):
            findings.append({
                "rule_id": "rep." + title.split(":")[0].lower().replace(" ", "-"),
                "category": "representation", "severity": severity, "title": title,
                "why": why, "suggestion": suggestion, "line": None, "text": "", "match": "",
                "start": 0, "end": 0, "voice": "WRITER", "context_note": "",
                "scene": None, "scene_heading": "", "source": "rules", "about": [c],
            })

        if not own:
            rep(f"Silent character: {c} never speaks",
                f"{c} ({', '.join(sorted(conditions[c]))}) appears in the script but has zero lines of dialogue.",
                f"Give {c} a voice - speech, sign, AAC, text or gesture - and something they want.", "high")
        elif talked_about.get(c, 0) >= 2 and talked_about[c] > len(own):
            rep(f"Low agency: {c} is talked about more than they talk",
                f"Others mention {c} {talked_about[c]} times; {c} speaks only {len(own)} line(s).",
                f"Give {c} more of their own dialogue, choices and point of view.")
        if len(own) >= 2 and (len(own) - len(other_topics)) > len(own) / 2:
            rep(f"One-note: {c} only talks about their disability",
                f"Almost all of {c}'s dialogue concerns their condition.",
                f"Give {c} interests, opinions, jokes and goals beyond disability.", "low")

    # ---------------- Scoring ----------------
    def penalty(f: dict) -> float:
        w = SEVERITY_WEIGHT.get(f["severity"], 0)
        return w * (0.75 if f["voice"] != "WRITER" and f["category"] != "representation" else 1.0)

    # Exponential decay instead of subtraction: every extra issue still lowers the
    # score, but it never slams into a floor of 0 - so a script with 25 issues and
    # one with 60 stay distinguishable. A perfect 100 needs zero issues.
    cats = ["language", "stereotype", "communication", "representation"]
    sub = {c: round(100 * math.exp(-sum(penalty(f) for f in findings if f["category"] == c) / CATEGORY_K))
           for c in cats}
    base = 100 * math.exp(-sum(penalty(f) for f in findings) / OVERALL_K)
    # Strengths close part of the remaining gap, but can never hide an issue entirely.
    strengths = len({p["rule_id"] + str(p["line"]) for p in positives})
    if spotlight and all(s["passed"] for s in spotlight):
        strengths += 2
    overall = base + (100 - base) * 0.3 * min(1.0, strengths / 6)
    if findings:
        overall = min(overall, 97)  # only a script with no issues at all can claim 100
    if any(f["severity"] == "high" for f in findings):
        overall = min(overall, HIGH_CAP)  # a slur can't be outweighed by an otherwise clean script
    overall = int(round(overall))

    grade = ("Excellent" if overall >= 90 else "Good" if overall >= 75
             else "Needs work" if overall >= 50 else "High risk")

    counts = {s: sum(1 for f in findings if f["severity"] == s) for s in ("high", "medium", "low")}

    return {
        "score": overall,
        "grade": grade,
        "subscores": sub,
        "counts": counts,
        "findings": findings,
        "positives": positives,
        "characters": characters,
        "neurodivergent_or_disabled": {k: sorted(v) for k, v in conditions.items()},
        "spotlight_test": spotlight,
        "stats": {
            "scenes": len(parsed.scenes),
            "speaking_characters": len(parsed.characters),
            "dialogue_lines": sum(parsed.characters.values()),
            "total_lines": parsed.total_lines,
        },
        "lines": text.replace("\r\n", "\n").replace("\r", "\n").split("\n"),
        # Layout data for the screenplay editor: scene list + the type of each line.
        "scenes": [
            {"index": s.index, "heading": s.heading, "line": s.line, "speakers": sorted(s.characters),
             "end_line": (parsed.scenes[s.index + 1].line - 1) if s.index + 1 < len(parsed.scenes) else parsed.total_lines,
             "characters": sorted({c for c, rx in name_res.items()
                                   if c in s.characters or any(e.type == "action" and rx.search(e.text) for e in s.elements)})}
            for s in parsed.scenes
        ],
        "line_types": {e.line: e.type for s in parsed.scenes for e in s.elements},
    }
