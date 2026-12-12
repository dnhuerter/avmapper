"""Readable mail text per recording, in English or German (AVMAPPER_MAIL_LANG=en|de)."""
from __future__ import annotations

import os

LANG = os.environ.get("AVMAPPER_MAIL_LANG", "en")

TEXT = {
    "en": {
        "kind": {"studio": "a studio recording", "field_recorder": "a field recording", "voice_memo": "a voice memo",
                 "messenger": "a messenger voice message", "unknown": "a recording of unknown origin"},
        "place": {"small_room": "a small room or studio", "hall": "a hall or large room", "public_space": "a public indoor space",
                  "outdoors_urban": "outdoors in the city", "outdoors_nature": "outdoors in nature"},
        "reverb": {"dry": "fairly dry", "reverberant": "reverberant", "very_reverberant": "very reverberant"},
        "score": {5: "very good", 4: "good", 3: "usable"}, "score_low": "poor",
        "date": lambda w: f" from {w[:10]}",
        "probably": "Probably {kind}{dev}{date}.",
        "ambience": "Probably ambience without speech{dev}{date}", "audible": ", audible: {sounds}.",
        "session": "Part of {kind}, together with {others}", "session_ambience": "; ambience track: {files}.",
        "interview": "a multitrack interview", "multitrack": "a multitrack session",
        "quality": "Quality {word}", "sounds_like": "Sounds", "like": " like {place}",
        "cut_off": "May end mid-sentence.", "complete": "Complete.",
        "script": "Matches the script “{name}”", "literal": " and follows it almost word for word",
        "partly": " and follows it to {pct}", "name_only": " (matched by file name only).",
        "no_script": "No script assigned", "no_match": "no script name matches",
        "tie": "tie between {names}", "new": "New recording “{file}”", "tip": "Tip: ",
        "folder": "I created the folder for you: {path}", "folder_error": "Folder missing: {error}",
        "subject_one": "[avmapper] New recording: {file}", "subject_many": "[avmapper] {n} new recordings",
        "ded": {"snr": "SNR {value} dB", "noise_floor": "noise floor {value} dBFS", "level_spread": "level spread {value} dB",
                "reverberant": "reverberant", "very_reverberant": "very reverberant", "dnsmos": "DNSMOS {value}"},
        "tips": {
            "noise_floor": "noise floor {value} dBFS (target ≤ {limit:.0f}): check gain staging, denoise with DeepFilterNet if needed",
            "snr": "little distance between voice and noise: move the mic closer, DeepFilterNet if needed",
            "reverb": "the room is clearly audible: get closer to the mic or treat the room, de-reverb in the edit if needed",
            "disturbance": "outside noise ({sounds}): listen to that passage before editing",
            "level_spread": "voice level varies a lot: keep a constant distance to the mic, clip gain or leveler in the edit",
        },
    },
    "de": {
        "kind": {"studio": "eine Studioaufnahme", "field_recorder": "eine Feldaufnahme", "voice_memo": "ein Sprachmemo",
                 "messenger": "eine Messenger-Sprachnachricht", "unknown": "eine Aufnahme unbekannter Herkunft"},
        "place": {"small_room": "kleinem Raum oder Studio", "hall": "Halle oder großem Raum", "public_space": "öffentlichem Innenraum",
                  "outdoors_urban": "draußen in der Stadt", "outdoors_nature": "draußen in der Natur"},
        "reverb": {"dry": "eher trocken", "reverberant": "verhallt", "very_reverberant": "stark verhallt"},
        "score": {5: "sehr gut", 4: "gut", 3: "brauchbar"}, "score_low": "schwach",
        "date": lambda w: f" vom {w[8:10]}.{w[5:7]}.{w[:4]}",
        "probably": "Vermutlich {kind}{dev}{date}.",
        "ambience": "Vermutlich eine Atmo ohne Sprache{dev}{date}", "audible": ", zu hören: {sounds}.",
        "session": "Teil {kind}, zusammen mit {others}", "session_ambience": "; Atmo-Spur: {files}.",
        "interview": "eines mehrspurigen Interviews", "multitrack": "einer Mehrspur-Session",
        "quality": "Qualität {word}", "sounds_like": "Klingt", "like": " nach {place}",
        "cut_off": "Endet möglicherweise mitten im Satz.", "complete": "Vollständig.",
        "script": "Passt zum Skript „{name}“", "literal": " und folgt ihm fast wörtlich",
        "partly": " und folgt ihm zu {pct}", "name_only": " (nur über den Dateinamen zugeordnet).",
        "no_script": "Kein Skript zugeordnet", "no_match": "kein Skriptname passt",
        "tie": "Gleichstand zwischen {names}", "new": "Neue Aufnahme „{file}“", "tip": "Tipp: ",
        "folder": "Ich habe dir den Ordner angelegt: {path}", "folder_error": "Ordner fehlt: {error}",
        "subject_one": "[avmapper] Neue Aufnahme: {file}", "subject_many": "[avmapper] {n} neue Aufnahmen",
        "ded": {"snr": "Rauschabstand {value} dB", "noise_floor": "Grundrauschen {value} dBFS",
                "level_spread": "Pegelschwankung {value} dB", "reverberant": "verhallt",
                "very_reverberant": "stark verhallt", "dnsmos": "DNSMOS {value}"},
        "tips": {
            "noise_floor": "Grundrauschen {value} dBFS (Ziel ≤ {limit:.0f}): Gain-Staging prüfen, im Schnitt notfalls mit DeepFilterNet entrauschen",
            "snr": "wenig Abstand zwischen Stimme und Rauschen: Mikro näher an die Quelle, ggf. DeepFilterNet",
            "reverb": "Raum ist deutlich hörbar: näher ans Mikro oder Raum dämpfen, im Schnitt ggf. De-Reverb",
            "disturbance": "Störgeräusch von außen ({sounds}): Stelle vor dem Schnitt anhören",
            "level_spread": "Stimme schwankt stark im Pegel: Abstand zum Mikro konstant halten, im Schnitt Clip-Gain/Leveler",
        },
    },
}


def _fmt(template: str, item: dict) -> str:
    return template.format(**{k: ", ".join(v) if isinstance(v, list) else v for k, v in item.items() if k != "code"})


def subject(files: list[str], lang: str = LANG) -> str:
    t = TEXT[lang]
    return t["subject_one"].format(file=files[0]) if len(files) == 1 else t["subject_many"].format(n=len(files))


def mail_text(rep: dict, ws: dict, link: str, lang: str = LANG) -> str:
    """A short readable paragraph per recording instead of a data dump."""
    t = TEXT[lang]
    when = rep.get("recorded_at")
    date = t["date"](when) if when else ""
    dev = f" ({rep['device']})" if rep.get("device") else ""
    if rep.get("content") == "ambience":
        sounds = ", ".join(lb for lb, _ in rep.get("sounds") or [])
        first = t["ambience"].format(dev=dev, date=date) + (t["audible"].format(sounds=sounds) if sounds else ".")
    else:
        kind = t["kind"].get(rep.get("source_type"), t["kind"]["unknown"])
        first = t["probably"].format(kind=kind, dev=dev, date=date)
    out = [first]

    g = rep.get("session") or {}
    if g.get("kind") and g["kind"] != "single":
        others = ", ".join(f for f in g["files"] if f != rep.get("file"))
        kind = t["interview"] if g["kind"] == "multitrack_interview" else t["multitrack"]
        out.append(t["session"].format(kind=kind, others=others) +
                   (t["session_ambience"].format(files=", ".join(g["ambience"])) if g.get("ambience") else "."))

    q, r = rep.get("quality"), rep.get("room")
    if q:
        word = t["score"].get(q["score"], t["score_low"])
        ded = [_fmt(t["ded"][d["code"]], d) for d in q["deductions"]]
        out.append(t["quality"].format(word=word) + (f" ({', '.join(ded)})." if ded else "."))
    if r and (r.get("place") or r.get("reverb")):
        place = t["place"].get(r.get("place")) if r.get("place") else None
        reverb = t["reverb"].get(r.get("reverb")) if r.get("reverb") else None
        out.append(t["sounds_like"] + (t["like"].format(place=place) if place else "") + ("," if place and reverb else "")
                   + (f" {reverb}" if reverb else "") + ".")
    if rep.get("content") == "speech":
        out.append({True: t["cut_off"], False: t["complete"]}.get(rep.get("cut_off")))

    fid = rep.get("script_fidelity")
    if rep.get("script"):
        how = t["literal"] if fid and fid >= 0.85 else t["partly"].format(pct=f"{fid:.0%}") if fid else ""
        out.append(t["script"].format(name=rep["script"]) + how +
                   (t["name_only"] if rep.get("stage") == "C" and not fid else "."))
    else:
        reason = rep.get("reason") or {}
        why = t["tie"].format(names=", ".join(reason["names"])) if reason.get("code") == "tie" else t["no_match"]
        out.append(f"{t['no_script']}: {why}.")

    lines = [t["new"].format(file=rep.get("file")), "", " ".join(x for x in out if x), ""]
    if rep.get("tips"):
        lines += [t["tip"] + "; ".join(_fmt(t["tips"][x["code"]], x) for x in rep["tips"]) + ".", ""]
    if link:
        lines.append(f"Link: {link}")
    lines.append(t["folder_error"].format(error=ws["error"]) if ws.get("error") else
                 t["folder"].format(path=ws.get("episode_dir")))
    return "\n".join(lines)
