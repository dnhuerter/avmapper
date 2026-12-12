"""Benchmark: misst avmapper an synthetischem, gelabeltem Testmaterial ohne echte Inhalte.

Aufruf: python3 benchmarks/run.py   → Tabelle auf stdout und in benchmarks/RESULTS.md
Braucht ffmpeg und eine Sprachausgabe (macOS `say` oder `espeak-ng`). Ohne Analyse-venv
(.venv-analyse) werden die Audio-Fälle als übersprungen gezählt.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import erkennung as e  # noqa: E402

TEXTS = [
    "Hallo und herzlich willkommen zu einer neuen Folge. Heute geht es um Aufnahmen im Studio und unterwegs.",
    "Ich war gestern im Park und habe mit den Leuten gesprochen. Das war ein spannender Nachmittag.",
]
SCRIPTS = [{"name": n} for n in ["Folge 12 Bahnhof.gdoc", "Folge 13 Flughafen.gdoc", "Interview Hafen.gdoc"]]
NAME_CASES = [  # (Dateiname, erwartetes Skript oder None)
    ("Folge 12 Bahnhof Take2.wav", "Folge 12 Bahnhof.gdoc"),
    ("F13 Flughafen final.wav", "Folge 13 Flughafen.gdoc"),
    ("Interview_Hafen_Tr1.WAV", "Interview Hafen.gdoc"),
    ("Neue Aufnahme 12.m4a", None),
    ("ZOOM0001_Tr1.WAV", None),
    ("Folge Interview.wav", None),
]
META_CASES = [  # (Dateiname, Quelltyp, Datum)
    ("PTT-20261103-WA0001.opus", "messenger", "2026-11-03"),
    ("AUDIO-2026-11-03-14-22-05.m4a", "messenger", "2026-11-03T14:22:05"),
    ("Recording_20261103_142205.m4a", "sprachmemo", "2026-11-03T14:22:05"),
    ("ZOOM0007.WAV", "feldrecorder", None),
    ("260311_001.WAV", "feldrecorder", None),
]


def ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def tts(text: str, out: Path) -> None:
    raw = out.with_suffix(".tts.aiff" if shutil.which("say") else ".tts.wav")
    if shutil.which("say"):
        subprocess.run(["say", "-v", "Anna", "-o", str(raw), text], check=True)
    else:
        subprocess.run(["espeak-ng", "-v", "de", "-w", str(raw), text], check=True)
    # 2 s Pause vorn, auf 20 s auffüllen, BWF wie ein Feld-Recorder
    ff("-i", str(raw), "-af", "adelay=2000,apad=whole_dur=20,highpass=f=60", "-ar", "48000", "-ac", "1",
       "-c:a", "pcm_s24le", str(out))


def bwf(src: Path, out: Path, extra_af: str = "", channels: int = 1) -> None:
    af = ["-af", extra_af] if extra_af else []
    ff("-i", str(src), *af, "-ar", "48000", "-ac", str(channels), "-c:a", "pcm_s24le", "-write_bext", "1",
       "-metadata", "originator=ZOOM F6", "-metadata", "origination_date=2026-11-03",
       "-metadata", "origination_time=14:22:05", str(out))


def audio_cases(d: Path) -> list[tuple[str, str, bool]]:
    """(Fall, Erwartung, bestanden) für die Audio-Fälle."""
    a, b = d / "a.wav", d / "b.wav"
    tts(TEXTS[0], a)
    tts(TEXTS[1], b)
    noise = d / "noise.wav"
    ff("-f", "lavfi", "-i", "anoisesrc=d=20:c=pink:a=0.08", "-ar", "48000", str(noise))
    files = {
        "clean": d / "ZOOM0001_Tr1.WAV", "second": d / "ZOOM0001_Tr2.WAV", "atmo": d / "ZOOM0001_TrLR.WAV",
        "noisy": d / "noisy.wav", "reverb": d / "reverb.wav",
    }
    bwf(a, files["clean"])
    bwf(b, files["second"])
    bwf(noise, files["atmo"], channels=2)
    ff("-i", str(a), "-i", str(noise), "-filter_complex", "[0][1]amix=inputs=2:weights=1 0.8", str(d / "n.wav"))
    bwf(d / "n.wav", files["noisy"])
    # Hall wie in einer Kirche: Impulsantwort aus abklingendem Rauschen (RT60 ca. 1 s)
    ir = d / "ir.wav"
    ff("-f", "lavfi", "-i", "anoisesrc=d=1.5:a=0.5:r=48000", "-af", "volume='exp(-6*t)':eval=frame", str(ir))
    ff("-i", str(a), "-i", str(ir), "-filter_complex", "[0][1]afir=dry=3:wet=10", str(d / "r.wav"))
    bwf(d / "r.wav", files["reverb"])
    r = {k: e.describe(p, []) for k, p in files.items()}
    groups = e.group_sessions([r["clean"], r["second"], r["atmo"]])
    q = lambda k: (r[k].get("qualitaet") or {}).get("note") or 0  # noqa: E731
    return [
        ("Sprache erkannt (sauber)", "sprache", r["clean"]["inhalt"] == "sprache"),
        ("Atmo erkannt (Stereo-Rauschen)", "atmo", r["atmo"]["inhalt"] == "atmo"),
        ("Qualität sauber", "Note ≥ 4", q("clean") >= 4),
        ("Qualität verrauscht", "Note ≤ 3", 0 < q("noisy") <= 3),
        ("Hall erkannt", "verhallt", (r["reverb"].get("raum_hinweis") or {}).get("hall", "").endswith("verhallt")),
        ("Hall sauber", "eher trocken", (r["clean"].get("raum_hinweis") or {}).get("hall") == "eher trocken"),
        ("Mehrspur-Interview gruppiert", "1 Session, 3 Spuren",
         len(groups) == 1 and groups[0]["art"] == "interview mehrspurig" and groups[0]["atmo"] == [files["atmo"].name]),
    ]


def main() -> None:
    rows = []
    for name, want in NAME_CASES:
        got = (e.match_script(name, SCRIPTS)["script"] or {}).get("name")
        rows.append(("Skript-Zuordnung", f"{name} → {want or 'keins'}", got == want))
    for name, kind, when in META_CASES:
        got = (e.source_type(name, {})[0], e.recorded_at(name, {})[0])
        rows.append(("Quelltyp und Datum", f"{name} → {kind}, {when or '-'}", got == (kind, when)))
    can_audio = shutil.which("ffmpeg") and (shutil.which("say") or shutil.which("espeak-ng")) and e.ANALYSE_PYTHON.exists()
    if can_audio:
        with tempfile.TemporaryDirectory() as d:
            rows += [("Audio", f"{case} → {want}", ok) for case, want, ok in audio_cases(Path(d))]
    else:
        rows.append(("Audio", "übersprungen (ffmpeg, Sprachausgabe oder .venv-analyse fehlt)", None))

    lines = [f"# Benchmark results ({date.today().isoformat()})", "", "| Area | Case | Result |", "|---|---|---|"]
    lines += [f"| {a} | {c} | {'pass' if ok else 'skip' if ok is None else 'FAIL'} |" for a, c, ok in rows]
    scored = [ok for *_, ok in rows if ok is not None]
    lines += ["", f"**{sum(scored)} / {len(scored)} passed**"]
    text = "\n".join(lines) + "\n"
    print(text)
    (Path(__file__).parent / "RESULTS.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
