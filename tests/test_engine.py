from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import app
from backend.engine import analyze
from backend.engine.parser import parse_script

ROOT = Path(__file__).resolve().parent.parent
DRAFT = (ROOT / "samples" / "01_first_draft.txt").read_text(encoding="utf-8")
REVISED = (ROOT / "samples" / "02_revised_draft.txt").read_text(encoding="utf-8")
client = TestClient(app)


def ids(report):
    return {f["rule_id"] for f in report["findings"]}


# ---------- parser ----------
def test_parser_finds_scenes_and_speakers():
    p = parse_script(DRAFT)
    assert len(p.scenes) == 5
    assert {"MAYA", "KABIR", "JOE", "MR. SHARMA", "MOTHER", "PRINCIPAL RAO"} <= set(p.characters)


def test_parser_ignores_transitions_as_characters():
    p = parse_script("FADE IN:\n\nINT. ROOM - DAY\n\nCUT TO:\n\nANA\nHello.\n")
    assert "CUT TO" not in p.characters and p.characters == {"ANA": 1}


# ---------- language ----------
def test_detects_slurs_and_outdated_terms():
    r = analyze(DRAFT)
    assert {"lang.r-slur", "lang.cripple", "lang.wheelchair-bound", "lang.suffers", "lang.normal"} <= ids(r)


def test_self_identification_is_not_flagged():
    r = analyze("INT. ROOM - DAY\n\nMAYA (16) reads.\n\nMAYA\nI'm autistic, and I like trains.\n")
    assert "lang.casual-dx" not in ids(r)
    assert any(p["rule_id"] == "pos.identity-first" for p in r["positives"])


def test_casual_diagnosis_is_flagged():
    r = analyze("INT. ROOM - DAY\n\nJOE\nI'm so OCD about my desk.\n")
    assert "lang.casual-dx" in ids(r)


def test_character_voice_vs_writer_voice():
    r = analyze("INT. ROOM - DAY\n\nDEV (17), wheelchair-bound, waits.\n\nJOE\nHe's wheelchair-bound.\n")
    voices = {f["voice"] for f in r["findings"] if f["rule_id"] == "lang.wheelchair-bound"}
    assert voices == {"WRITER", "JOE"}


# ---------- tropes ----------
def test_detects_tropes():
    r = analyze(DRAFT)
    assert {"trope.inspiration", "trope.cure", "trope.savant", "trope.dangerous", "trope.robot", "trope.pity"} <= ids(r)


def test_laughing_with_is_not_mockery():
    r = analyze("INT. ROOM - DAY\n\nMAYA (16), autistic, jokes.\n\nThe class laughs with her.\n")
    assert "trope.mockery" not in ids(r)


# ---------- communication ----------
def test_communication_policing_only_when_nd_character_present():
    with_nd = analyze("INT. ROOM - DAY\n\nMAYA (16), autistic, rocks.\n\nTEACHER\nLook me in the eye.\n")
    without = analyze("INT. ROOM - DAY\n\nSAM (16) slouches.\n\nTEACHER\nLook me in the eye.\n")
    assert "comm.eye-contact" in ids(with_nd)
    assert "comm.eye-contact" not in ids(without)


def test_condition_attributed_to_correct_character():
    r = analyze(DRAFT)
    assert "Stutter" in r["neurodivergent_or_disabled"]["DEV"]
    assert "KABIR" not in r["neurodivergent_or_disabled"]


# ---------- representation ----------
def test_silent_disabled_character_flagged():
    r = analyze(DRAFT)
    assert any(f["rule_id"].startswith("rep.silent") for f in r["findings"])


def test_spotlight_test():
    assert all(s["passed"] for s in analyze(REVISED)["spotlight_test"])
    assert not any(s["passed"] for s in analyze(DRAFT)["spotlight_test"])


# ---------- scoring ----------
def test_revision_scores_higher():
    bad, good = analyze(DRAFT), analyze(REVISED)
    assert bad["score"] < 50 and good["score"] >= 85
    assert bad["grade"] == "High risk" and good["grade"] in ("Good", "Excellent")


def test_score_has_no_hard_floor():
    # Doubling the problems must still lower the score: no clamping at 0.
    one, two = analyze(DRAFT)["score"], analyze(DRAFT + "\n" + DRAFT)["score"]
    assert 0 < two < one


def test_only_a_clean_script_scores_100():
    assert analyze("INT. ROOM - DAY\n\nANA (30) reads.\n\nANA\nMorning.\n")["score"] == 100
    assert analyze(REVISED)["score"] < 100  # three slips remain


def test_high_severity_caps_score():
    r = analyze("INT. ROOM - DAY\n\nJOE\nLook at the retard.\n")
    assert r["score"] <= 74 and r["grade"] != "Excellent"


# ---------- API ----------
def test_api_health_and_samples():
    assert client.get("/api/health").json()["status"] == "ok"
    assert "01_first_draft" in client.get("/api/samples").json()
    assert client.get("/api/samples/..%2Fbackend%2Fapp").status_code == 404


def test_api_analyze_text_and_file():
    r = client.post("/api/analyze", json={"text": DRAFT})
    assert r.status_code == 200 and r.json()["score"] < 50
    r = client.post("/api/analyze-file", files={"file": ("s.txt", REVISED.encode(), "text/plain")})
    assert r.status_code == 200 and r.json()["score"] >= 85


def test_api_rejects_bad_input():
    assert client.post("/api/analyze", json={"text": ""}).status_code == 422
    r = client.post("/api/analyze-file", files={"file": ("x.exe", b"\x00\x01\x02abc", "application/octet-stream")})
    assert r.status_code == 422 and "No readable text" in r.json()["detail"]


def test_ai_layer_degrades_gracefully_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    r = client.post("/api/analyze", json={"text": DRAFT, "use_ai": True}).json()
    assert r["ai"]["used"] is False and "ANTHROPIC_API_KEY" in r["ai"]["error"]
    assert r["findings"]  # rules results still returned
