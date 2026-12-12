"""Readable mail text per recording, in English or German (AVMAPPER_MAIL_LANG=en|de)."""
from __future__ import annotations

import os
from datetime import date

from detection import _track_base

LANG = os.environ.get("AVMAPPER_MAIL_LANG", "en")

TEXT = {
    "en": {
        "kind": {"studio": "a studio recording", "field_recorder": "a field recording", "voice_memo": "a voice memo",
                 "messenger": "a messenger voice message", "remote": "a remote recording",
                 "unknown": "a recording of unknown origin"},
        "app": {"whatsapp": "a WhatsApp voice message", "telegram": "a Telegram voice message",
                "signal": "a Signal voice message", "imessage": "an iMessage audio message",
                "iphone_memo": "an iPhone voice memo", "android_recorder": "an Android recording",
                "riverside": "a Riverside remote recording", "zencastr": "a Zencastr remote recording",
                "squadcast": "a SquadCast remote recording", "cleanfeed": "a Cleanfeed remote recording",
                "zoom": "a Zoom call recording", "teams": "a Teams call recording"},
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
        "tie": "tie between {names}", "new": "New recording “{file}”", "tip": "Heads-up: ",
        "folder": "I created the folder for you: {path}", "folder_error": "Folder missing: {error}",
        "weekdays": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "update": "Update on the recording from {day}: new files have landed.",
        "update_nodate": "New files have landed.",
        "interview_files": "The {device} files belong to an interview: {n} voice tracks are there ({tracks})",
        "planned_interview": "The {device} files belong to the planned interview{place}: {tracks} {are} there",
        "track_of": "{name}'s track ({track})", "are": ["is", "are"], "at": " at {place}",
        "ambience_ok": ", and the ambience runs alongside and is complete ({file}).",
        "ambience_short": ", but the ambience is shorter than the interview ({file}).",
        "no_ambience": ", no ambience track.",
        "track_quality": "Quality: {items}.", "device_files": "the", "lead": "In front: {items}.",
        "subject_one": "[avmapper] New recording: {file}", "subject_many": "[avmapper] {n} new recordings",
        "ded": {"snr": "SNR {value} dB", "noise_floor": "noise floor {value} dBFS", "level_spread": "level spread {value} dB",
                "reverberant": "reverberant", "very_reverberant": "very reverberant", "dnsmos": "DNSMOS {value}"},
        "tips": {
            "noise_floor": "noise floor {value} dBFS (target ≤ {limit:.0f}): check gain staging, denoise with DeepFilterNet if needed",
            "snr": "little distance between voice and noise: move the mic closer, DeepFilterNet if needed",
            "reverb": "the room is clearly audible: get closer to the mic or treat the room, de-reverb in the edit if needed",
            "disturbance": "outside noise ({sounds}): listen to that passage before editing",
            "level_spread": "voice level varies a lot: keep a constant distance to the mic, clip gain or leveler in the edit",
            "missing_tracks": "the interview was planned with {planned} tracks, only {found} arrived",
            "mobile_long": "phone/messenger audio, {minutes} min long: fine for short inserts, not for long stretches on air",
            "remote": "remote interview: check the guest's mic",
            "bleed": "{source} bleeds into {tracks} (only {db} dB apart): check gating or phase in the edit",
            "remote_local": "local recording of the same length found ({files}), use it as double-ender if it sounds better",
            "remote_no_local": "no local recording of the guest found, ask for a double-ender if possible",
        },
    },
    "de": {
        "kind": {"studio": "eine Studioaufnahme", "field_recorder": "eine Feldaufnahme", "voice_memo": "ein Sprachmemo",
                 "messenger": "eine Messenger-Sprachnachricht", "remote": "eine Remote-Aufnahme",
                 "unknown": "eine Aufnahme unbekannter Herkunft"},
        "app": {"whatsapp": "eine WhatsApp-Sprachnachricht", "telegram": "eine Telegram-Sprachnachricht",
                "signal": "eine Signal-Sprachnachricht", "imessage": "eine iMessage-Audionachricht",
                "iphone_memo": "ein iPhone-Sprachmemo", "android_recorder": "eine Android-Aufnahme",
                "riverside": "eine Riverside-Remote-Aufnahme", "zencastr": "eine Zencastr-Remote-Aufnahme",
                "squadcast": "eine SquadCast-Remote-Aufnahme", "cleanfeed": "eine Cleanfeed-Remote-Aufnahme",
                "zoom": "eine Zoom-Call-Aufnahme", "teams": "eine Teams-Call-Aufnahme"},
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
        "tie": "Gleichstand zwischen {names}", "new": "Neue Aufnahme „{file}“", "tip": "Heads-up: ",
        "folder": "Ich habe dir den Ordner angelegt: {path}", "folder_error": "Ordner fehlt: {error}",
        "weekdays": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"],
        "update": "Update zur Aufnahme vom {day}: Neue Files sind gelandet.",
        "update_nodate": "Neue Files sind gelandet.",
        "interview_files": "Die {device}-Dateien gehören zu einem Interview: {n} Sprecherspuren sind da ({tracks})",
        "planned_interview": "Die {device}-Dateien gehören zum geplanten Interview{place}: {tracks} {are} da",
        "track_of": "die Spur von {name} ({track})", "are": ["ist", "sind"], "at": " in {place}",
        "ambience_ok": ", die Atmo läuft mit und ist komplett ({file}).",
        "ambience_short": ", aber die Atmo ist kürzer als das Interview ({file}).",
        "no_ambience": ", keine Atmo-Spur.",
        "track_quality": "Qualität: {items}.", "device_files": "", "lead": "Im Vordergrund: {items}.",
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
            "missing_tracks": "Interview war mit {planned} Spuren geplant, nur {found} ist da",
            "mobile_long": "Handy-/Messenger-Audio, {minutes} Min. lang: gut für kurze Einspieler, nicht für lange Strecken sendefähig",
            "remote": "Remote-Interview: Mikro des Gastes prüfen",
            "bleed": "{source} spricht in {tracks} über (nur {db} dB Abstand): im Schnitt Gate oder Phase prüfen",
            "remote_local": "lokale Aufnahme gleicher Länge gefunden ({files}), als Double-Ender nutzen, wenn sie besser klingt",
            "remote_no_local": "keine lokale Aufnahme des Gastes gefunden, wenn möglich Double-Ender anfragen",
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
        kind = t["app"].get(rep.get("source_app")) or t["kind"].get(rep.get("source_type"), t["kind"]["unknown"])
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


def _day(when: str, t: dict, lang: str) -> str:
    d = date.fromisoformat(when[:10])
    return f"{t['weekdays'][d.weekday()]}, " + (t["date"](when).replace(" vom ", "").strip() if lang == "de" else when[:10])


def _track(name: str) -> str:
    """Short track label: ZOOM0001_Tr1.WAV → Tr1 (whole name if there is no track suffix)."""
    stem = name.rsplit(".", 1)[0]
    return stem[len(_track_base(name)):].lstrip("_- ") or name


def session_text(reps: list[dict], ws: dict, links: list[str], lang: str = LANG, plan: dict | None = None) -> str:
    """One update per session. Interviews get no script check: scripts only matter for host/narration takes.
    plan = project_docs.plan_check() result: names per track and what is missing."""
    t, plan = TEXT[lang], plan or {}
    g = reps[0].get("session") or {}
    if g.get("kind") != "multitrack_interview" and plan.get("kind") != "interview":
        return "\n\n".join(mail_text(r, ws, link, lang) for r, link in zip(reps, links))
    when = next((r["recorded_at"] for r in reps if r.get("recorded_at")), None)
    voices = [r for r in reps if r.get("content") == "speech"]
    amb = [r for r in reps if r.get("content") == "ambience"]
    dev = next((r["device"] for r in reps if r.get("device")), "") or ""
    out = [t["update"].format(day=_day(when, t, lang)) if when else t["update_nodate"]]
    names = plan.get("names") or {}
    if names:
        place = (plan.get("entry") or {}).get("location")
        tracks = [t["track_of"].format(name=names[r["file"]]["name"], track=_track(r["file"])) if r["file"] in names
                  else _track(r["file"]) for r in voices]
        line = t["planned_interview"].format(device=dev or "Zoom", place=t["at"].format(place=place) if place else "",
                                             tracks=" & ".join(tracks), are=t["are"][len(voices) > 1])
    else:
        line = t["interview_files"].format(device=dev or "Zoom", n=len(voices), tracks=", ".join(_track(r["file"]) for r in voices))
    if amb:
        longest = max(r.get("duration_s") or 0 for r in voices) if voices else 0
        short = (amb[0].get("duration_s") or 0) < longest - 1
        line += t["ambience_short" if short else "ambience_ok"].format(file=_track(amb[0]["file"]))
    else:
        line += t["no_ambience"]
    out.append(line)
    items = []
    for r in voices:
        q = r.get("quality")
        if q:
            ded = [_fmt(t["ded"][d["code"]], d) for d in q["deductions"]]
            items.append(f"{_track(r['file'])} {t['score'].get(q['score'], t['score_low'])}" + (f" ({', '.join(ded)})" if ded else ""))
    if items:
        out.append(t["track_quality"].format(items=", ".join(items)))
    if g.get("lead_share"):
        out.append(t["lead"].format(items=", ".join(f"{_track(f)} {v:.0%}" for f, v in g["lead_share"].items())))
    r0 = next((r.get("room") for r in voices if r.get("room")), None)
    if r0 and (r0.get("place") or r0.get("reverb")):
        place = t["place"].get(r0.get("place")) if r0.get("place") else None
        reverb = t["reverb"].get(r0.get("reverb")) if r0.get("reverb") else None
        out.append(t["sounds_like"] + (t["like"].format(place=place) if place else "") + ("," if place and reverb else "")
                   + (f" {reverb}" if reverb else "") + ".")
    cut = [_track(r["file"]) for r in voices if r.get("cut_off")]
    if voices and all(r.get("cut_off") is False for r in voices):
        out.append(t["complete"])
    lines = [" ".join(out[:1]), "", " ".join(out[1:]), ""]
    heads = [_fmt(t["tips"][x["code"]], x) for x in plan.get("missing") or []]
    heads += [_fmt(t["tips"]["bleed"], dict(x, source=_track(x["source"]), tracks=[_track(f) for f in x["tracks"]]))
              for x in g.get("bleed") or []]
    heads += [f"{_track(r['file'])}: " + _fmt(t["tips"][x["code"]], x) for r in reps for x in r.get("tips") or []]
    if cut:
        heads.insert(0, f"{', '.join(cut)}: " + t["cut_off"].rstrip(".").lower())
    if heads:
        lines += [t["tip"] + "; ".join(heads) + ".", ""]
    lines += [f"Link: {link}" for link in links if link]
    lines.append(t["folder_error"].format(error=ws["error"]) if ws.get("error") else t["folder"].format(path=ws.get("episode_dir")))
    return "\n".join(lines)
