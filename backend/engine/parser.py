"""Screenplay parser.

Turns raw script text (standard screenplay / Fountain-like layout) into a
structured list of scenes, each holding typed elements:

    heading       INT. KITCHEN - NIGHT
    action        Maya stims with her fingers while she reads.
    character     MAYA (V.O.)
    parenthetical (quietly)
    dialogue      I counted every tile. There are 212.
    transition    CUT TO:

Every element keeps its original 1-based line number so the frontend can
highlight the exact line a finding refers to.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict

SCENE_HEADING = re.compile(
    r"^\s*(INT\.?|EXT\.?|INT\./EXT\.?|EXT\./INT\.?|I/E\.?|EST\.?)[\s.]", re.IGNORECASE
)
TRANSITION = re.compile(r"^\s*[A-Z\s]+(TO:|OUT\.|IN:)\s*$")
# A character cue: an ALL-CAPS name (letters, spaces, dots, apostrophes, hyphens, digits)
# optionally followed by an extension like (V.O.), (O.S.), (CONT'D).
CHARACTER_CUE = re.compile(r"^\s*([A-Z][A-Z0-9 .'\-]{0,38}?)\s*(\([^)]*\))?\s*$")
PARENTHETICAL = re.compile(r"^\s*\(.*\)\s*$")

# ALL-CAPS lines that are NOT character names.
NON_CHARACTER_WORDS = {
    "FADE IN", "FADE OUT", "THE END", "CONTINUED", "MORE", "BLACK", "SUPER",
    "TITLE", "MONTAGE", "END MONTAGE", "LATER", "INTERCUT", "FLASHBACK",
    "END FLASHBACK", "BACK TO SCENE", "CREDITS",
}


@dataclass
class Element:
    type: str
    text: str
    line: int
    character: str | None = None


@dataclass
class Scene:
    index: int
    heading: str
    line: int
    elements: list[Element] = field(default_factory=list)

    @property
    def characters(self) -> set[str]:
        return {e.character for e in self.elements if e.type == "dialogue" and e.character}


@dataclass
class ParsedScript:
    scenes: list[Scene]
    characters: dict[str, int]  # name -> number of dialogue lines
    total_lines: int

    def to_dict(self) -> dict:
        return {
            "scenes": [
                {**asdict(s), "characters": sorted(s.characters)} for s in self.scenes
            ],
            "characters": self.characters,
            "total_lines": self.total_lines,
        }


def _clean_name(raw: str) -> str:
    name = re.sub(r"\(.*?\)", "", raw).strip().rstrip(":").strip()
    return re.sub(r"\s+", " ", name)


def _is_character_cue(line: str, next_line: str | None) -> bool:
    stripped = line.strip()
    if not stripped or not CHARACTER_CUE.match(stripped):
        return False
    name = _clean_name(stripped)
    if not name or name in NON_CHARACTER_WORDS or not re.search(r"[A-Z]", name):
        return False
    if SCENE_HEADING.match(stripped) or TRANSITION.match(stripped):
        return False
    # A cue must be followed by speech (or a parenthetical) on the next line.
    return bool(next_line and next_line.strip())


def parse_script(text: str) -> ParsedScript:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    lines = text.split("\n")
    scenes: list[Scene] = []
    current = Scene(index=0, heading="OPENING", line=1)
    characters: dict[str, int] = {}
    speaker: str | None = None

    for i, raw in enumerate(lines):
        line_no = i + 1
        line = raw.rstrip()
        stripped = line.strip()
        nxt = lines[i + 1] if i + 1 < len(lines) else None

        if not stripped:
            speaker = None  # a blank line ends a dialogue block
            continue

        if SCENE_HEADING.match(stripped):
            if current.elements:
                scenes.append(current)
            current = Scene(index=len(scenes), heading=stripped, line=line_no)
            current.elements.append(Element("heading", stripped, line_no))
            speaker = None
            continue

        if TRANSITION.match(stripped) or stripped.upper() in ("FADE IN:", "FADE OUT.", "FADE OUT"):
            current.elements.append(Element("transition", stripped, line_no))
            speaker = None
            continue

        if speaker is None and _is_character_cue(stripped, nxt):
            speaker = _clean_name(stripped)
            characters.setdefault(speaker, 0)
            current.elements.append(Element("character", speaker, line_no, speaker))
            continue

        if speaker is not None:
            if PARENTHETICAL.match(stripped):
                current.elements.append(Element("parenthetical", stripped, line_no, speaker))
            else:
                current.elements.append(Element("dialogue", stripped, line_no, speaker))
                characters[speaker] = characters.get(speaker, 0) + 1
            continue

        current.elements.append(Element("action", stripped, line_no))

    if current.elements:
        scenes.append(current)
    for n, s in enumerate(scenes):
        s.index = n
    # Drop cue-only "characters" that never actually spoke.
    characters = {k: v for k, v in characters.items() if v > 0}
    return ParsedScript(scenes=scenes, characters=characters, total_lines=len(lines))
