"""Recording detection and script matching: metadata, source type, recording time, content, quality, sessions."""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

FFPROBE = os.environ.get("AVMAPPER_FFPROBE") or shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
FFMPEG = os.environ.get("AVMAPPER_FFMPEG") or shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
# Separate venv for the analysis models (PANNs, Brouhaha, DNSMOS), setup in the README
ANALYSIS_PYTHON = Path(os.environ.get("AVMAPPER_ANALYSIS_PYTHON")
                       or Path(__file__).resolve().parent / ".venv-analysis/bin/python")
# Thresholds, overridable via environment: noise floor in dBFS (stricter for studio), C50 in dB (below = audible room)
NOISE_FLOOR_STUDIO = float(os.environ.get("AVMAPPER_NOISE_FLOOR_STUDIO", "-60"))
NOISE_FLOOR_OTHER = float(os.environ.get("AVMAPPER_NOISE_FLOOR", "-50"))
C50_MIN = float(os.environ.get("AVMAPPER_C50_MIN", "15"))

# Words that devices and apps put into file names; they say nothing about the episode
GENERIC_TOKENS = {
    "neue", "aufnahme", "new", "recording", "audio", "ptt", "voice", "memo", "sprachmemo",
    "zoom", "tascam", "wav", "m4a", "mp3", "opus", "final", "export", "bounce", "mix",
}


def tokenize_name(text: str) -> set[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9äöüÄÖÜß]+", " ", (text or "").lower())
    return {tok for tok in cleaned.split() if len(tok) >= 2}


def _name_tokens(name: str) -> set[str]:
    # Default names of voice memo apps: the number is a counter, not an episode number
    if re.fullmatch(r"(neue aufnahme|new recording|recording|voice memo|sprachmemo)\s*\d*", Path(name).stem.lower()):
        return set()
    # Device words, counters like tr1/wa0001 and long digit runs (date, time) are no episode signals
    return {
        t for t in tokenize_name(Path(name).stem)
        if t not in GENERIC_TOKENS and not re.fullmatch(r"(tr|wa|take)?\d{4,}|tr\d+", t)
    }


def probe(path: Path) -> dict:
    """ffprobe data as a flat dict. Empty if ffprobe is missing or fails."""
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
    """Recording time as ISO text and where it came from. Deliberately never the file system date."""
    tags = info.get("tags") or {}
    date, ctime = tags.get("date", ""), tags.get("creation_time", "")
    # For BWF, ffprobe puts origination_date into "date" and origination_time into "creation_time"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        return (f"{date}T{ctime}" if re.fullmatch(r"\d{2}:\d{2}:\d{2}", ctime) else date), "bwf"
    if re.match(r"\d{4}-\d{2}-\d{2}T", ctime):
        return ctime[:19], "embedded"
    m = re.search(r"(20\d{2})-?(\d{2})-?(\d{2})(?:[-_ ]?(\d{2})-?(\d{2})-?(\d{2}))?", Path(name).stem)
    if m:
        y, mo, d, h, mi, s = m.groups()
        return (f"{y}-{mo}-{d}" + (f"T{h}:{mi}:{s}" if h else "")), "file_name"
    return None, "unknown"


def source_type(name: str, info: dict) -> tuple[str, str]:
    """(source type, device). Order: embedded device data, technical profile, file name."""
    tags = info.get("tags") or {}
    stem = Path(name).stem.lower()
    device = tags.get("encoded_by") or tags.get("originator") or ""
    codec, channels, rate = info.get("codec"), info.get("channels"), info.get("bit_rate") or 0
    if device and re.search(r"zoom|tascam|sound ?devices|roland|marantz|sony|olympus|h[1-6]n?\b|f[3-8]\b|dr-", device.lower()):
        return "field_recorder", device
    if codec == "opus" and channels == 1 and rate and rate < 64000:
        return "messenger", device
    if re.match(r"(ptt-\d{8}|audio-\d{4}-\d{2}-\d{2})", stem):
        return "messenger", device
    if re.match(r"(zoom\d{4}|\d{6}_\d{3}$|dr\d{4}|tascam)", stem):
        return "field_recorder", device
    if re.match(r"(neue aufnahme|new recording|recording_\d{8}|voice ?\d+)", stem) or (codec == "aac" and channels == 1):
        return "voice_memo", device
    if codec and codec.startswith("pcm") and (info.get("sample_rate") or 0) >= 44100:
        return "studio", device
    return "unknown", device


def match_script(audio_name: str, scripts: list[dict], min_score: float = 0.4) -> dict:
    """Best script match by file name. Stage C = file name only, D = tie or no match."""
    audio_tokens = _name_tokens(audio_name)
    scored = []
    for s in scripts:
        overlap = audio_tokens & _name_tokens(s.get("name", ""))
        if overlap:
            scored.append((len(overlap) / len(audio_tokens), s, sorted(overlap)))
    scored.sort(key=lambda x: x[0], reverse=True)
    if not scored or scored[0][0] < min_score:
        return {"script": None, "stage": "D", "score": scored[0][0] if scored else 0.0,
                "reason": {"code": "no_match"}}
    best_score, best, words = scored[0]
    rivals = [s.get("name") for sc, s, _ in scored[1:] if sc == best_score]
    if rivals:
        return {"script": None, "stage": "D", "score": best_score,
                "reason": {"code": "tie", "names": [best.get("name"), *rivals]}}
    return {"script": best, "stage": "C", "score": round(best_score, 2),
            "reason": {"code": "file_name", "score": round(best_score, 2), "words": words}}


def analyse(audio_path: Path) -> dict:
    """Models from analyse_audio.py (PANNs, Brouhaha, DNSMOS) in their venv. Empty if the venv is missing."""
    if not ANALYSIS_PYTHON.exists():
        return {}
    try:
        out = subprocess.run([str(ANALYSIS_PYTHON), "-I", str(Path(__file__).resolve().parent / "analyse_audio.py"),
                              str(audio_path), FFMPEG], capture_output=True, text=True, check=True, timeout=3600).stdout
        return json.loads(out.strip().splitlines()[-1])
    except Exception:
        return {}


def speech_ratio(segments: list[dict], duration_s: float | None) -> float | None:
    """Share of the duration with detected speech. Whisper segments with a high no_speech_prob do not count."""
    if not duration_s:
        return None
    spoken = sum(
        float(s.get("end", 0)) - float(s.get("start", 0))
        for s in segments or []
        if len((s.get("text") or "").strip()) >= 3 and float(s.get("no_speech_prob", 0) or 0) < 0.6
    )
    return round(min(1.0, spoken / duration_s), 2)


def content_kind(ratio: float | None, tags: list[tuple[str, float]]) -> str:
    speech_tag = next((sc for lb, sc in tags if lb == "Speech"), None)
    if ratio is None:
        return "unknown"
    if ratio < 0.1 and (speech_tag is None or speech_tag < 0.3):
        return "ambience"
    return "speech"


# AudioSet acoustic environment classes → place code
ROOM_LABELS = {
    "Inside, small room": "small_room",
    "Inside, large room or hall": "hall",
    "Inside, public space": "public_space",
    "Outside, urban or manmade": "outdoors_urban",
    "Outside, rural or natural": "outdoors_nature",
}


def levels(path: Path) -> list[tuple[float, float]]:
    """(time, RMS in dB) per half second via ffmpeg astats. Empty if ffmpeg is missing."""
    try:
        out = subprocess.run(
            [FFMPEG, "-v", "error", "-i", str(path), "-af",
             "aresample=16000,asetnsamples=8000,astats=metadata=1:reset=1,"
             "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-", "-f", "null", "-"],
            capture_output=True, text=True, check=True, timeout=1800,
        ).stdout
    except Exception:
        return []
    times = [float(m) for m in re.findall(r"pts_time:([\d.]+)", out)]
    dbs = [float(m) if m not in ("-inf", "inf", "nan") else -120.0 for m in re.findall(r"RMS_level=(\S+)", out)]
    return list(zip(times, dbs))


def quality(lv: list[tuple[float, float]], segments: list[dict], room: dict | None = None,
            ana: dict | None = None, studio: bool = False) -> dict | None:
    """Score 1-5 over speech passages only. SNR preferably from Brouhaha, noise floor from the pauses (ffmpeg)."""
    ana = ana or {}
    spans = [(float(s["start"]), float(s["end"])) for s in segments or []
             if float(s.get("no_speech_prob", 0) or 0) < 0.6 and len((s.get("text") or "").strip()) >= 3]
    in_speech = [any(a <= t < b for a, b in spans) for t, _ in lv]
    speech = sorted(db for (t, db), sp in zip(lv, in_speech) if sp)
    if len(speech) < 4:
        return None
    median = speech[len(speech) // 2]
    voiced = [db for db in speech if db > median - 20]  # drop pauses inside segments
    gaps = sorted(db for (t, db), sp in zip(lv, in_speech) if not sp)
    floor = round(gaps[len(gaps) // 10], 1) if len(gaps) >= 2 else None  # no pauses, no noise floor
    snr = (ana.get("brouhaha") or {}).get("snr_db")
    if snr is None and floor is not None:
        snr = round(median - floor, 1)
    mean = sum(voiced) / len(voiced)
    spread = round((sum((x - mean) ** 2 for x in voiced) / len(voiced)) ** 0.5, 1)
    mos = (ana.get("dnsmos") or {}).get("ovr")
    limit = NOISE_FLOOR_STUDIO if studio else NOISE_FLOOR_OTHER
    score, why = 5, []
    if snr is not None and snr < 20:
        score -= 1 if snr >= 10 else 2
        why.append({"code": "snr", "value": snr})
    if floor is not None and floor > limit:
        score -= 1
        why.append({"code": "noise_floor", "value": floor})
    if spread > 6:
        score -= 1
        why.append({"code": "level_spread", "value": spread})
    reverb = (room or {}).get("reverb")
    if reverb in ("reverberant", "very_reverberant"):
        score -= 2 if reverb == "very_reverberant" else 1
        why.append({"code": reverb})
    if mos is not None and mos < 3:
        score -= 1
        why.append({"code": "dnsmos", "value": mos})
    return {"score": max(1, score), "snr_db": snr, "noise_floor_dbfs": floor,
            "level_spread_db": spread, "dnsmos": mos, "deductions": why}


def looks_cut_off(segments: list[dict], duration_s: float | None) -> bool:
    """Does the file end mid-sentence? Last speech segment runs to the end and has no sentence end.
    shortcut: Whisper punctuation only, no real language understanding; check with an LLM later."""
    spoken = [s for s in segments or [] if len((s.get("text") or "").strip()) >= 3]
    if not spoken or not duration_s:
        return False
    last = spoken[-1]
    return float(last.get("end", 0)) >= duration_s - 1.5 and not re.search(r"[.!?…\"»“]$", last["text"].strip())


def room_hint(tags: list[tuple[str, float]], c50: float | None = None) -> dict | None:
    """Place from PANNs environment classes, reverb from Brouhaha C50 (else PANNs). A hint, not a fact."""
    t = dict(tags)
    label = max(ROOM_LABELS, key=lambda k: t.get(k, 0.0))
    place = ROOM_LABELS[label] if t.get(label, 0.0) >= 0.05 else None
    if c50 is not None:
        reverb = "dry" if c50 >= C50_MIN else "reverberant" if c50 >= C50_MIN - 7 else "very_reverberant"
    elif tags:
        rev = max(t.get("Reverberation", 0.0), t.get("Echo", 0.0))
        reverb = "very_reverberant" if rev >= 0.2 else "reverberant" if rev >= 0.05 else "dry"
    else:
        reverb = None
    if not place and not reverb:
        return None
    return {"place": place, "reverb": reverb, "c50_db": c50}


# Sounds that suggest outside disturbance in a speech recording
DISTURBANCES = {"Traffic noise, roadway noise", "Vehicle", "Siren", "Dog", "Air conditioning", "Mechanical fan",
                "Hum", "Wind noise (microphone)", "Construction", "Jackhammer", "Aircraft", "Telephone", "Buzz"}


def tips(rep: dict) -> list[dict]:
    """Concrete hints for the mail, only when something stands out."""
    q, r, out = rep.get("quality") or {}, rep.get("room") or {}, []
    limit = NOISE_FLOOR_STUDIO if rep.get("source_type") == "studio" else NOISE_FLOOR_OTHER
    if q.get("noise_floor_dbfs") is not None and q["noise_floor_dbfs"] > limit:
        out.append({"code": "noise_floor", "value": q["noise_floor_dbfs"], "limit": limit})
    elif q.get("snr_db") is not None and q["snr_db"] < 20:
        out.append({"code": "snr"})
    speech = rep.get("content") == "speech"
    if r.get("reverb") in ("reverberant", "very_reverberant") and speech:
        out.append({"code": "reverb"})
    noise = [lb for lb, _ in rep.get("sounds") or [] if lb in DISTURBANCES]
    if noise and speech:
        out.append({"code": "disturbance", "sounds": noise})
    if q.get("level_spread_db") and q["level_spread_db"] > 6:
        out.append({"code": "level_spread"})
    return out


def _track_base(name: str) -> str:
    # ZOOM0001_Tr1 / _TrLR / -Mic2 / _L → zoom0001
    return re.sub(r"([_\- ](tr\d+|tr[lr]+|ch\d+|mic\d*|[lr]|\d{1,2}))+$", "", Path(name).stem.lower())


def _device(r: dict) -> str | None:
    return r.get("device") or r.get("source_type")


def group_sessions(reports: list[dict]) -> list[dict]:
    """Multitrack sessions: same device, same day, same length (±1 s) and same start or file name stem."""
    clusters: list[list[dict]] = []
    for r in reports:
        day = (r.get("recorded_at") or "")[:10]
        for c in clusters:
            o = c[0]
            same_len = r.get("duration_s") and o.get("duration_s") and abs(r["duration_s"] - o["duration_s"]) <= 1.0
            same_start = len(r.get("recorded_at") or "") > 10 and r["recorded_at"] == o.get("recorded_at")
            if day and day == (o.get("recorded_at") or "")[:10] and _device(r) == _device(o) and same_len and (
                    same_start or _track_base(r["file"]) == _track_base(o["file"])):
                c.append(r)
                break
        else:
            clusters.append([r])
    groups = []
    for c in clusters:
        o = c[0]
        day = (o.get("recorded_at") or "")[:10]
        speech = [r["file"] for r in c if r.get("content") == "speech"]
        kind = "single" if len(c) == 1 else ("multitrack_interview" if len(speech) >= 2 else "multitrack")
        groups.append({
            "id": f"{day or 'no-date'}_{_track_base(o['file'])}",
            "kind": kind,
            "files": [r["file"] for r in c],
            "ambience": [r["file"] for r in c if r.get("content") == "ambience"],
            "sessions_same_day_device": sum(
                1 for k in clusters if day and (k[0].get("recorded_at") or "")[:10] == day and _device(k[0]) == _device(o)),
        })
    return groups


def describe(audio_path: Path, scripts: list[dict], segments: list[dict] | None = None) -> dict:
    """Everything avmapper knows about a recording, as a report dict (without the script object)."""
    info = probe(audio_path)
    ana = analyse(audio_path)
    bh = ana.get("brouhaha") or {}
    # Without a Whisper transcript, Brouhaha's speech detection provides the speech passages
    spans = segments or [{"start": a, "end": b, "text": "(speech)"} for a, b in bh.get("speech") or []]
    ratio = speech_ratio(spans, info.get("duration_s")) if (segments or bh) else None
    tags = [tuple(t) for t in ana.get("tags") or []]
    room = room_hint(tags, bh.get("c50_db"))
    kind, device = source_type(audio_path.name, info)
    when, when_src = recorded_at(audio_path.name, info)
    match = match_script(audio_path.name, scripts)
    rep = {
        "file": audio_path.name,
        "source_type": kind,
        "device": device or None,
        "recorded_at": when,
        "time_source": when_src,
        "duration_s": info.get("duration_s"),
        "codec": info.get("codec"),
        "channels": info.get("channels"),
        "sample_rate": info.get("sample_rate"),
        "speech_ratio": ratio,
        "content": content_kind(ratio, tags),
        "sounds": [(lb, sc) for lb, sc in tags if sc >= 0.1 and lb not in ROOM_LABELS][:5],
        "room": room,
        "quality": quality(levels(audio_path), spans, room, ana, studio=kind == "studio"),
        "cut_off": looks_cut_off(segments, info.get("duration_s")) if segments else None,  # needs a transcript
        "script": (match["script"] or {}).get("name"),
        "stage": match["stage"],
        "score": match["score"],
        "reason": match["reason"],
        "analysis_errors": ana.get("errors") or None,
        "_script": match["script"],
    }
    rep["tips"] = tips(rep)
    return rep


def script_fidelity(segments: list[dict], script_text: str | None) -> float | None:
    """How literally the transcript follows the script, 0-1 (word sequence via difflib)."""
    if not script_text or not segments:
        return None
    words = lambda t: re.findall(r"[a-zäöüß0-9]+", t.lower())  # noqa: E731
    spoken = words(" ".join(s.get("text") or "" for s in segments))
    return round(difflib.SequenceMatcher(None, words(script_text), spoken, autojunk=False).ratio(), 2) if spoken else None
