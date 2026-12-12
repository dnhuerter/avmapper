"""Benchmark: measures avmapper on synthetic, labeled test audio with no real content.

Usage: python3 benchmarks/run.py   → table on stdout and in benchmarks/RESULTS.md
Needs ffmpeg and a speech synthesizer (macOS `say` or `espeak-ng`). Without the analysis venv
(.venv-analysis) the audio cases are counted as skipped.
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
import detection as e  # noqa: E402
import project_docs as pd  # noqa: E402

TEXTS = [
    "Hallo und herzlich willkommen zu einer neuen Folge. Heute geht es um Aufnahmen im Studio und unterwegs.",
    "Ich war gestern im Park und habe mit den Leuten gesprochen. Das war ein spannender Nachmittag.",
]
SCRIPTS = [{"name": n} for n in ["Episode 12 Station.gdoc", "Episode 13 Airport.gdoc", "Interview Harbour.gdoc"]]
NAME_CASES = [  # (file name, expected script or None)
    ("Episode 12 Station Take2.wav", "Episode 12 Station.gdoc"),
    ("E13 Airport final.wav", "Episode 13 Airport.gdoc"),
    ("Interview_Harbour_Tr1.WAV", "Interview Harbour.gdoc"),
    ("Neue Aufnahme 12.m4a", None),
    ("ZOOM0001_Tr1.WAV", None),
    ("Episode Interview.wav", None),
]
META_CASES = [  # (file name, source type, date)
    ("PTT-20261103-WA0001.opus", "messenger", "2026-11-03"),
    ("AUDIO-2026-11-03-14-22-05.m4a", "messenger", "2026-11-03T14:22:05"),
    ("Recording_20261103_142205.m4a", "voice_memo", "2026-11-03T14:22:05"),
    ("ZOOM0007.WAV", "field_recorder", None),
    ("260311_001.WAV", "field_recorder", None),
]
APP_CASES = [  # (file name, app)
    ("WhatsApp Audio 2026-11-03 at 14.22.05.ogg", "whatsapp"), ("AUD-20261103-WA0002.m4a", "whatsapp"),
    ("audio_2026-11-03_14-22-05.ogg", "telegram"), ("Audio Message.caf", "imessage"),
    ("signal-2026-11-03-142205.m4a", "signal"), ("New Recording 3.m4a", "iphone_memo"),
    ("riverside_guest_raw.wav", "riverside"), ("GMT20261103-142205_Recording.m4a", "zoom"),
    ("ZOOM0001_Tr1.WAV", None),
]


def ff(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def tts(text: str, out: Path) -> None:
    raw = out.with_suffix(".tts.aiff" if shutil.which("say") else ".tts.wav")
    if shutil.which("say"):
        subprocess.run(["say", "-v", "Anna", "-o", str(raw), text], check=True)
    else:
        subprocess.run(["espeak-ng", "-v", "de", "-w", str(raw), text], check=True)
    # 2 s of silence in front, padded to 20 s
    ff("-i", str(raw), "-af", "adelay=2000,apad=whole_dur=20,highpass=f=60", "-ar", "48000", "-ac", "1",
       "-c:a", "pcm_s24le", str(out))


def bwf(src: Path, out: Path, extra_af: str = "", channels: int = 1) -> None:
    af = ["-af", extra_af] if extra_af else []
    ff("-i", str(src), *af, "-ar", "48000", "-ac", str(channels), "-c:a", "pcm_s24le", "-write_bext", "1",
       "-metadata", "originator=ZOOM F6", "-metadata", "origination_date=2026-11-03",
       "-metadata", "origination_time=14:22:05", str(out))


def audio_cases(d: Path) -> list[tuple[str, str, bool]]:
    """(case, expectation, passed) for the audio cases."""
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
    # church-like reverb: impulse response from decaying noise (RT60 about 1 s)
    ir = d / "ir.wav"
    ff("-f", "lavfi", "-i", "anoisesrc=d=1.5:a=0.5:r=48000", "-af", "volume='exp(-6*t)':eval=frame", str(ir))
    ff("-i", str(a), "-i", str(ir), "-filter_complex", "[0][1]afir=dry=3:wet=10", str(d / "r.wav"))
    bwf(d / "r.wav", files["reverb"])
    r = {k: e.describe(p, []) for k, p in files.items()}
    groups = e.group_sessions([r["clean"], r["second"], r["atmo"]])
    q = lambda k: (r[k].get("quality") or {}).get("score") or 0  # noqa: E731
    return [
        ("Speech detected (clean)", "speech", r["clean"]["content"] == "speech"),
        ("Ambience detected (stereo noise)", "ambience", r["atmo"]["content"] == "ambience"),
        ("Quality, clean", "score ≥ 4", q("clean") >= 4),
        ("Quality, noisy", "score ≤ 3", 0 < q("noisy") <= 3),
        ("Reverb detected", "reverberant", (r["reverb"].get("room") or {}).get("reverb", "").endswith("reverberant")),
        ("Reverb, clean", "dry", (r["clean"].get("room") or {}).get("reverb") == "dry"),
        ("Multitrack interview grouped", "1 session, 3 tracks",
         len(groups) == 1 and groups[0]["kind"] == "multitrack_interview" and groups[0]["ambience"] == [files["atmo"].name]),
    ]


def main() -> None:
    rows = []
    for name, want in NAME_CASES:
        got = (e.match_script(name, SCRIPTS)["script"] or {}).get("name")
        rows.append(("Script matching", f"{name} → {want or 'none'}", got == want))
    for name, kind, when in META_CASES:
        got = (e.source_type(name, {})[0], e.recorded_at(name, {})[0])
        rows.append(("Source type and date", f"{name} → {kind}, {when or '-'}", got == (kind, when)))
    for name, app in APP_CASES:
        rows.append(("Messenger and remote apps", f"{name} → {app or 'none'}", e.source_app(name, {})[0] == app))
    tr1 = [(i * 0.5, -20.0) for i in range(10)] + [(5 + i * 0.5, -45.0) for i in range(10)]
    tr2 = [(i * 0.5, -28.0) for i in range(10)] + [(5 + i * 0.5, -20.0) for i in range(10)]
    mt = e.multitrack_check([{"file": "Tr1", "content": "speech", "_levels": tr1}, {"file": "Tr2", "content": "speech", "_levels": tr2}])
    rows.append(("Multitrack bleed", "Tr1 8 dB into Tr2 → bleed; Tr2 25 dB into Tr1 → clean",
                 [b["source"] for b in mt.get("bleed", [])] == ["Tr1"]))
    # Project documents: made-up plan, script and outline in benchmarks/fixtures
    fix = Path(__file__).parent / "fixtures"
    idx = pd.build_index([(p.name, pd.read_text(p)) for p in sorted(fix.iterdir())])
    want = {"Produktionsplan.csv": "plan", "notes_week2.md": "plan", "Folge_12.txt": "script", "ideas.md": "outline"}
    for d in idx["documents"]:
        rows.append(("Project documents", f"{d['name']} → {want.get(d['name'])}", d["kind"] == want.get(d["name"])))
    rows.append(("Project documents", "plan parsed → 4 entries, interview with 2 people and 2 tracks",
                 len(idx["plan"]) == 4 and len(idx["plan"][0]["people"]) == 2 and idx["plan"][0]["planned_tracks"] == 2))
    one = {"file": "ZOOM0003_Tr1.WAV", "device": "ZOOM F6", "recorded_at": "2026-11-07T14:05:00", "content": "speech"}
    check = pd.plan_check([one], pd.match_plan([one], idx["plan"]))
    rows.append(("Plan check", "1 of 2 planned interview tracks → heads-up 'missing tracks'",
                 check.get("missing") == [{"code": "missing_tracks", "planned": 2, "found": 1}]))
    rows.append(("Plan check", "recording on an unplanned day → no plan match",
                 pd.match_plan([dict(one, recorded_at="2026-12-01")], idx["plan"]) is None))

    can_audio = shutil.which("ffmpeg") and (shutil.which("say") or shutil.which("espeak-ng")) and e.ANALYSIS_PYTHON.exists()
    if can_audio:
        with tempfile.TemporaryDirectory() as d:
            rows += [("Audio", f"{case} → {want}", ok) for case, want, ok in audio_cases(Path(d))]
    else:
        rows.append(("Audio", "skipped (ffmpeg, speech synthesizer or .venv-analysis missing)", None))

    lines = [f"# Benchmark results ({date.today().isoformat()})", "", "| Area | Case | Result |", "|---|---|---|"]
    lines += [f"| {a} | {c} | {'pass' if ok else 'skip' if ok is None else 'FAIL'} |" for a, c, ok in rows]
    scored = [ok for *_, ok in rows if ok is not None]
    lines += ["", f"**{sum(scored)} / {len(scored)} passed**"]
    text = "\n".join(lines) + "\n"
    print(text)
    (Path(__file__).parent / "RESULTS.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
