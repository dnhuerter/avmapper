"""Dateierkennung und Skript-Zuordnung: Metadaten per ffprobe, Quelltyp, Aufnahmezeit, Konfidenzstufe."""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

FFPROBE = os.environ.get("AVMAPPER_FFPROBE") or shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
# Eigene venv für die Geräuscherkennung (PANNs), Einrichtung siehe TAGGER_CODE
TAGGER_PYTHON = Path(os.environ.get("AVMAPPER_TAGGER_PYTHON") or Path(__file__).resolve().parent / ".venv-geraeusche/bin/python")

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


# Läuft in TAGGER_PYTHON. Einrichtung einmalig:
#   python3 -m venv .venv-geraeusche && .venv-geraeusche/bin/pip install panns_inference torch
# Modell (ca. 330 MB) und Klassenliste lädt der erste Lauf nach ~/panns_data.
TAGGER_CODE = r"""
import json, sys, urllib.request
from pathlib import Path
d = Path.home() / "panns_data"; d.mkdir(exist_ok=True)
for name, url in [("class_labels_indices.csv", "http://storage.googleapis.com/us_audioset/youtube_corpus/v1/csv/class_labels_indices.csv"),
                  ("Cnn14_mAP=0.431.pth", "https://zenodo.org/record/3987831/files/Cnn14_mAP%3D0.431.pth?download=1")]:
    if not (d / name).exists() or (name.endswith(".pth") and (d / name).stat().st_size < 3e8):
        urllib.request.urlretrieve(url, d / name)
import librosa
from panns_inference import AudioTagging
audio, _ = librosa.load(sys.argv[1], sr=32000, mono=True, duration=600)
scores, _ = AudioTagging(device="cpu").inference(audio[None, :])
from panns_inference.config import labels
print(json.dumps(sorted([(l, round(float(x), 3)) for l, x in zip(labels, scores[0]) if x >= 0.02], key=lambda x: -x[1])))
"""


def tag_sounds(audio_path: Path) -> list[tuple[str, float]]:
    """AudioSet-Geräuschklassen (englisch) mit Score, beste zuerst. Leer, wenn die venv fehlt."""
    if not TAGGER_PYTHON.exists():
        return []
    try:
        out = subprocess.run([str(TAGGER_PYTHON), "-c", TAGGER_CODE, str(audio_path)],
                             capture_output=True, text=True, check=True, timeout=1800).stdout
        return [tuple(x) for x in json.loads(out.strip().splitlines()[-1])]
    except Exception:
        return []


def speech_ratio(segments: list[dict], duration_s: float | None) -> float | None:
    """Anteil der Länge mit erkannter Sprache. Whisper-Segmente mit hoher no_speech_prob zählen nicht."""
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
        return "unbekannt"
    if ratio < 0.1 and (speech_tag is None or speech_tag < 0.3):
        return "atmo"
    return "sprache"


# AudioSet-Klassen zur akustischen Umgebung → Raumhinweis
ROOM_LABELS = {
    "Inside, small room": "kleinem Raum oder Studio",
    "Inside, large room or hall": "Halle oder großem Raum",
    "Inside, public space": "öffentlichem Innenraum",
    "Outside, urban or manmade": "draußen in der Stadt",
    "Outside, rural or natural": "draußen in der Natur",
}


FFMPEG = os.environ.get("AVMAPPER_FFMPEG") or shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


def levels(path: Path) -> list[tuple[float, float]]:
    """(Zeit, RMS in dB) je halbe Sekunde per ffmpeg astats. Leer, wenn ffmpeg fehlt."""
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


def quality(lv: list[tuple[float, float]], segments: list[dict], hall: str | None) -> dict | None:
    """Einfache Note 1-5 nur über Sprachstellen: Rauschabstand, Pegelschwankung, Hall."""
    speech_spans = [(float(s["start"]), float(s["end"])) for s in segments or []
                    if float(s.get("no_speech_prob", 0) or 0) < 0.6 and len((s.get("text") or "").strip()) >= 3]
    in_speech = [any(a <= t < b for a, b in speech_spans) for t, _ in lv]
    speech = sorted(db for (t, db), sp in zip(lv, in_speech) if sp)
    if len(speech) < 4:
        return None
    median = speech[len(speech) // 2]
    voiced = [db for db in speech if db > median - 20]  # Sprechpausen innerhalb der Segmente raus
    gaps = sorted(db for (t, db), sp in zip(lv, in_speech) if not sp)
    snr = round(median - gaps[len(gaps) // 10], 1) if len(gaps) >= 2 else None  # ohne Pausen kein Rauschboden
    mean = sum(voiced) / len(voiced)
    spread = round((sum((x - mean) ** 2 for x in voiced) / len(voiced)) ** 0.5, 1)
    note, why = 5, []
    if snr is not None and snr < 20:
        note -= 1 if snr >= 10 else 2
        why.append(f"Rauschabstand {snr} dB")
    if spread > 6:
        note -= 1
        why.append(f"Pegelschwankung {spread} dB")
    if hall == "stark verhallt":
        note -= 1
        why.append("stark verhallt")
    return {"note": max(1, note), "rauschabstand_db": snr, "pegelschwankung_db": spread, "abzuege": why}


def looks_cut_off(segments: list[dict], duration_s: float | None) -> bool:
    """Endet die Datei mitten im Satz? Letztes Sprachsegment reicht bis ans Ende und hat kein Satzende.
    shortcut: nur Satzzeichen aus Whisper, kein echtes Sprachverständnis; später per LLM prüfen."""
    spoken = [s for s in segments or [] if len((s.get("text") or "").strip()) >= 3]
    if not spoken or not duration_s:
        return False
    last = spoken[-1]
    return float(last.get("end", 0)) >= duration_s - 1.5 and not re.search(r"[.!?…\"»“]$", last["text"].strip())


def room_hint(tags: list[tuple[str, float]]) -> dict | None:
    """Raumschätzung aus PANNs-Scores. Nur ein Hinweis für die Bewertung, keine Tatsache."""
    t = dict(tags)
    room = max(ROOM_LABELS, key=lambda k: t.get(k, 0.0))
    if t.get(room, 0.0) < 0.05:
        return None
    hall = max(t.get("Reverberation", 0.0), t.get("Echo", 0.0))
    return {"raum": ROOM_LABELS[room], "score": t[room],
            "hall": "stark verhallt" if hall >= 0.2 else "verhallt" if hall >= 0.05 else "eher trocken"}


def _track_base(name: str) -> str:
    # ZOOM0001_Tr1 / _TrLR / -Mic2 / _L → zoom0001
    return re.sub(r"([_\- ](tr\d+|tr[lr]+|ch\d+|mic\d*|[lr]|\d{1,2}))+$", "", Path(name).stem.lower())


def group_sessions(reports: list[dict]) -> list[dict]:
    """Mehrspur-Sessions: gleiches Gerät, gleicher Tag, gleiche Länge (±1 s) und gleicher Startpunkt oder Namensstamm."""
    clusters: list[list[dict]] = []
    for r in reports:
        day = (r.get("aufnahmezeit") or "")[:10]
        for c in clusters:
            o = c[0]
            same_dev = (r.get("geraet") or r.get("quelltyp")) == (o.get("geraet") or o.get("quelltyp"))
            same_len = r.get("dauer_s") and o.get("dauer_s") and abs(r["dauer_s"] - o["dauer_s"]) <= 1.0
            same_start = len(r.get("aufnahmezeit") or "") > 10 and r["aufnahmezeit"] == o.get("aufnahmezeit")
            if day and day == (o.get("aufnahmezeit") or "")[:10] and same_dev and same_len and (
                    same_start or _track_base(r["datei"]) == _track_base(o["datei"])):
                c.append(r)
                break
        else:
            clusters.append([r])
    groups = []
    for c in clusters:
        o = c[0]
        day, dev = (o.get("aufnahmezeit") or "")[:10], o.get("geraet") or o.get("quelltyp")
        speech = [r["datei"] for r in c if r.get("inhalt") == "sprache"]
        art = "einzeln" if len(c) == 1 else ("interview mehrspurig" if len(speech) >= 2 else "mehrspur")
        groups.append({
            "id": f"{day or 'ohne-datum'}_{_track_base(o['datei'])}",
            "art": art,
            "dateien": [r["datei"] for r in c],
            "atmo": [r["datei"] for r in c if r.get("inhalt") == "atmo"],
            "sessions_am_tag_mit_geraet": sum(
                1 for k in clusters if day and (k[0].get("aufnahmezeit") or "")[:10] == day
                and (k[0].get("geraet") or k[0].get("quelltyp")) == dev),
        })
    return groups


def describe(audio_path: Path, scripts: list[dict], segments: list[dict] | None = None) -> dict:
    """Alles, was avmapper zu einer Aufnahme weiß, als Bericht-dict (ohne Skript-Objekt)."""
    info = probe(audio_path)
    ratio = speech_ratio(segments or [], info.get("duration_s"))
    tags = tag_sounds(audio_path)
    room = room_hint(tags)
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
        "sprachanteil": ratio,
        "inhalt": content_kind(ratio, tags),
        "geraeusche": [f"{lb} {sc:.2f}" for lb, sc in tags if sc >= 0.1 and lb not in ROOM_LABELS][:5],
        "raum_hinweis": room,
        "qualitaet": quality(levels(audio_path), segments or [], (room or {}).get("hall")),
        "abgebrochen": looks_cut_off(segments or [], info.get("duration_s")),
        "skript": (match["script"] or {}).get("name"),
        "stufe": match["stage"],
        "score": match["score"],
        "begruendung": match["reason"],
        "_script": match["script"],
    }


def script_fidelity(segments: list[dict], script_text: str | None) -> float | None:
    """Wie wörtlich das Transkript dem Skript folgt, 0-1 (Wortfolge per difflib)."""
    if not script_text or not segments:
        return None
    words = lambda t: re.findall(r"[a-zäöüß0-9]+", t.lower())  # noqa: E731
    spoken = words(" ".join(s.get("text") or "" for s in segments))
    return round(difflib.SequenceMatcher(None, words(script_text), spoken, autojunk=False).ratio(), 2) if spoken else None


KIND_TEXT = {
    "studio": "eine Studioaufnahme", "feldrecorder": "eine Feldaufnahme", "sprachmemo": "ein Sprachmemo",
    "messenger": "eine Messenger-Sprachnachricht", "unbekannt": "eine Aufnahme unbekannter Herkunft",
}


def mail_text(rep: dict, ws: dict, link: str) -> str:
    """Kurzer, lesbarer Absatz je Aufnahme statt einer Datenliste."""
    when = rep.get("aufnahmezeit")
    date = f" vom {when[8:10]}.{when[5:7]}.{when[:4]}" if when else ""
    dev = f" ({rep['geraet']})" if rep.get("geraet") else ""
    if rep.get("inhalt") == "atmo":
        noises = ", ".join(n.rsplit(" ", 1)[0] for n in rep.get("geraeusche") or [])
        first = f"Vermutlich eine Atmo ohne Sprache{dev}{date}" + (f", zu hören: {noises}." if noises else ".")
    else:
        first = f"Vermutlich {KIND_TEXT.get(rep.get('quelltyp'), KIND_TEXT['unbekannt'])}{dev}{date}."
    out = [first]

    g = rep.get("session") or {}
    if g.get("art") and g["art"] != "einzeln":
        others = [d for d in g["dateien"] if d != rep.get("datei")]
        kind = "eines mehrspurigen Interviews" if g["art"] == "interview mehrspurig" else "einer Mehrspur-Session"
        out.append(f"Teil {kind}, zusammen mit {', '.join(others)}" +
                   (f"; Atmo-Spur: {', '.join(g['atmo'])}." if g.get("atmo") else "."))

    q, r = rep.get("qualitaet"), rep.get("raum_hinweis")
    if q:
        word = {5: "sehr gut", 4: "gut", 3: "brauchbar"}.get(q["note"], "schwach")
        out.append(f"Qualität {word}" + (f" ({', '.join(q['abzuege'])})." if q["abzuege"] else "."))
    if r:
        out.append(f"Klingt nach {r['raum']}, {r['hall']}.")
    out.append("Endet möglicherweise mitten im Satz." if rep.get("abgebrochen") else
               ("Vollständig." if rep.get("inhalt") == "sprache" else None))

    fid = rep.get("skripttreue")
    if rep.get("skript"):
        how = (" und folgt ihm fast wörtlich" if fid and fid >= 0.85 else
               f" und folgt ihm zu {fid:.0%}" if fid else "")
        out.append(f"Passt zum Skript „{rep['skript']}“{how}" +
                   (" (nur über den Dateinamen zugeordnet)." if rep.get("stufe") == "C" and not fid else "."))
    else:
        out.append("Kein Skript zugeordnet" + (f": {rep['begruendung'][0]}." if rep.get("begruendung") else "."))

    out = [f"Neue Aufnahme „{rep.get('datei')}“", "", " ".join(x for x in out if x), ""]
    if link:
        out.append(f"Link: {link}")
    out.append(f"Ordner fehlt: {ws['error']}" if ws.get("error") else
               f"Ich habe dir den Ordner angelegt: {ws.get('episode_dir')}")
    return "\n".join(line for line in out if line is not None)
