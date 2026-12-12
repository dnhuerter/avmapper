"""Dateierkennung und Skript-Zuordnung: Metadaten per ffprobe, Quelltyp, Aufnahmezeit, Konfidenzstufe."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

FFPROBE = os.environ.get("AVMAPPER_FFPROBE") or shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

# Wörter, die Geräte und Apps in Dateinamen schreiben; sie sagen nichts über die Folge
GENERIC_TOKENS = {
    "neue", "aufnahme", "recording", "audio", "ptt", "voice", "memo", "sprachmemo",
    "zoom", "tascam", "wav", "m4a", "mp3", "opus", "final", "export", "bounce", "mix",
}


def tokenize_name(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9äöüÄÖÜß]+", " ", (text or "").lower())
    return {tok for tok in cleaned.split() if len(tok) >= 2}


def _name_tokens(name: str) -> set[str]:
    # Gerätewörter, Zähler wie tr1/wa0001 und lange Ziffernfolgen (Datum, Uhrzeit) sind keine Folgensignale
    return {
        t for t in tokenize_name(Path(name).stem)
        if t not in GENERIC_TOKENS and not re.fullmatch(r"(tr|wa|take)?\d{4,}|tr\d+", t)
    }


def probe(path: Path) -> dict:
    """ffprobe-Rohdaten als flaches dict. Leeres dict, wenn ffprobe fehlt oder scheitert."""
    try:
        out = subprocess.run(
            [FFPROBE, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
            capture_output=True, text=True, check=True, timeout=60,
        ).stdout
        data = json.loads(out)
    except Exception:
        return {}
    fmt = data.get("format") or {}
    audio = next((s for s in data.get("streams") or [] if s.get("codec_type") == "audio"), {})
    tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
    return {
        "codec": audio.get("codec_name"),
        "sample_rate": int(audio["sample_rate"]) if audio.get("sample_rate") else None,
        "channels": audio.get("channels"),
        "bit_rate": int(fmt["bit_rate"]) if fmt.get("bit_rate") else None,
        "duration_s": round(float(fmt["duration"]), 2) if fmt.get("duration") else None,
        "tags": tags,
    }


def recorded_at(name: str, info: dict) -> tuple[str | None, str]:
    """Aufnahmezeit als ISO-Text und woher sie stammt. Dateisystem-Datum bewusst nicht."""
    tags = info.get("tags") or {}
    date, ctime = tags.get("date", ""), tags.get("creation_time", "")
    # ffprobe legt bei BWF origination_date in "date" und origination_time in "creation_time"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        return (f"{date}T{ctime}" if re.fullmatch(r"\d{2}:\d{2}:\d{2}", ctime) else date), "BWF bext"
    if re.match(r"\d{4}-\d{2}-\d{2}T", ctime):
        return ctime[:19], "eingebettet (creation_time)"
    m = re.search(r"(20\d{2})-?(\d{2})-?(\d{2})(?:[-_ ]?(\d{2})-?(\d{2})-?(\d{2}))?", Path(name).stem)
    if m:
        y, mo, d, h, mi, s = m.groups()
        return (f"{y}-{mo}-{d}" + (f"T{h}:{mi}:{s}" if h else "")), "Dateiname"
    return None, "unbekannt"


def source_type(name: str, info: dict) -> tuple[str, str]:
    """(Quelltyp, Gerät). Rangfolge: eingebettete Gerätedaten, technisches Profil, Dateiname."""
    tags = info.get("tags") or {}
    stem = Path(name).stem.lower()
    device = tags.get("encoded_by") or tags.get("originator") or ""
    codec, channels, rate = info.get("codec"), info.get("channels"), info.get("bit_rate") or 0
    if device and re.search(r"zoom|tascam|sound ?devices|roland|marantz|sony|olympus|h[1-6]n?\b|f[3-8]\b|dr-", device.lower()):
        return "feldrecorder", device
    if codec == "opus" and channels == 1 and rate and rate < 64000:
        return "messenger", device
    if re.match(r"(ptt-\d{8}|audio-\d{4}-\d{2}-\d{2})", stem):
        return "messenger", device
    if re.match(r"(zoom\d{4}|\d{6}_\d{3}$|dr\d{4}|tascam)", stem):
        return "feldrecorder", device
    if re.match(r"(neue aufnahme|recording_\d{8}|voice ?\d+)", stem) or (codec == "aac" and channels == 1):
        return "sprachmemo", device
    if codec and codec.startswith("pcm") and (info.get("sample_rate") or 0) >= 44100:
        return "studio", device
    return "unbekannt", device


def match_script(audio_name: str, scripts: list[dict], min_score: float = 0.4) -> dict:
    """Bester Skript-Treffer per Dateinamen. Stufe C = nur Dateiname, D = Gleichstand oder kein Treffer."""
    audio_tokens = _name_tokens(audio_name)
    scored = []
    for s in scripts:
        overlap = audio_tokens & _name_tokens(s.get("name", ""))
        if overlap:
            scored.append((len(overlap) / len(audio_tokens), s, sorted(overlap)))
    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored or scored[0][0] < min_score:
        return {"script": None, "stage": "D", "score": scored[0][0] if scored else 0.0,
                "reason": ["kein Skriptname passt"]}
    best_score, best, words = scored[0]
    rivals = [s.get("name") for sc, s, _ in scored[1:] if sc == best_score]
    if rivals:
        return {"script": None, "stage": "D", "score": best_score,
                "reason": [f"Gleichstand: {best.get('name')}, {', '.join(rivals)}"]}
    return {"script": best, "stage": "C", "score": round(best_score, 2),
            "reason": [f"Dateiname {best_score:.0%} ({', '.join(words)})"]}


def describe(audio_path: Path, scripts: list[dict]) -> dict:
    """Alles, was avmapper zu einer Aufnahme weiß, als Bericht-dict (ohne Skript-Objekt)."""
    info = probe(audio_path)
    kind, device = source_type(audio_path.name, info)
    when, when_src = recorded_at(audio_path.name, info)
    match = match_script(audio_path.name, scripts)
    return {
        "datei": audio_path.name,
        "quelltyp": kind,
        "geraet": device or None,
        "aufnahmezeit": when,
        "zeitquelle": when_src,
        "dauer_s": info.get("duration_s"),
        "codec": info.get("codec"),
        "kanaele": info.get("channels"),
        "sample_rate": info.get("sample_rate"),
        "skript": (match["script"] or {}).get("name"),
        "stufe": match["stage"],
        "score": match["score"],
        "begruendung": match["reason"],
        "_script": match["script"],
    }
