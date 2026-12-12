"""Project folder: classify documents (plan, script, outline), parse the production plan, match sessions to it.

Everything extracted here (names, dates, places) is private project data: it is cached locally in
.cache/project_index.json (gitignored) and never written to the repo.
"""
from __future__ import annotations

import csv
import io
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

NAME_HINTS = {
    "plan": r"plan|dispo|schedule|call ?sheet|termin|drehbuch-?plan|aufnahmeplan|produktionsplan",
    "script": r"skript|script|manuskript|moderation|sprechertext|vo[-_ ]?text",
    "outline": r"outline|expos[eé]|treatment|konzept|gliederung|struktur",
}
# Header words per plan column (German and English)
COLUMNS = {
    "date": r"^(date|datum|tag|day)$",
    "time": r"^(time|zeit|uhrzeit|start)$",
    "location": r"^(location|ort|place|studio)$",
    "guests": r"(guest|gast|gäste|interviewee|gesprächspartner|protagonist|speaker|sprecher)",
    "host": r"(host|moderation|moderator|interviewer|reporter)",
    "tracks": r"(tracks|spuren|mics|mikrofone|channels)",
    "device": r"(device|gerät|recorder|equipment|technik)",
    "kind": r"^(type|kind|art|format|typ)$",
}


def read_text(path: Path) -> str:
    """Plain text from txt/md/csv/docx/pdf. Empty if the format is not readable here."""
    suffix = path.suffix.lower()
    try:
        if suffix in {".txt", ".md", ".csv", ".tsv"}:
            return path.read_text(encoding="utf-8", errors="ignore")
        if suffix == ".docx":
            xml = zipfile.ZipFile(path).read("word/document.xml").decode("utf-8", errors="ignore")
            xml = re.sub(r"</w:p>", "\n", xml)
            return re.sub(r"<[^>]+>", "", xml)
        if suffix == ".pdf" and shutil.which("pdftotext"):
            return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True,
                                  check=True, timeout=120).stdout
    except Exception:
        return ""
    return ""


def _rows(text: str) -> list[list[str]]:
    """Table rows from CSV/TSV or a Markdown table."""
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if lines and lines[0].count("|") >= 2:
        return [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines
                if ln.count("|") >= 2 and not re.fullmatch(r"[\s|:-]+", ln)]
    if not lines or not re.search(r"[,;\t]", lines[0]):
        return []
    try:
        dialect = csv.Sniffer().sniff("\n".join(lines[:5]), delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return [r for r in csv.reader(io.StringIO("\n".join(lines)), dialect) if any(c.strip() for c in r)]


def _columns(header: list[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for i, h in enumerate(header):
        for key, rx in COLUMNS.items():
            if key not in found and re.search(rx, h.strip().lower()):
                found[key] = i
                break
    return found


def classify(name: str, text: str) -> str:
    """plan, script, outline or other. File name first, then content."""
    low = name.lower()
    for kind, rx in NAME_HINTS.items():
        if re.search(rx, low):
            return kind
    rows = _rows(text)
    if rows and {"date"} <= set(_columns(rows[0])) and len(_columns(rows[0])) >= 2:
        return "plan"
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines:
        return "other"
    speaker_lines = sum(bool(re.match(r"^[A-ZÄÖÜ][\wÄÖÜäöüß .]{0,20}:", ln)) for ln in lines)
    bullets = sum(bool(re.match(r"^([-*•]|\d+[.)])\s", ln)) for ln in lines)
    if speaker_lines >= max(3, len(lines) // 5):
        return "script"
    if bullets >= max(3, len(lines) // 3):
        return "outline"
    return "other"


def _date(value: str) -> str | None:
    v = value.strip()
    if m := re.match(r"(\d{4})-(\d{2})-(\d{2})", v):
        return "-".join(m.groups())
    if m := re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{2,4})", v):
        d, mo, y = m.groups()
        return f"{int(y) + 2000 if len(y) == 2 else int(y):04d}-{int(mo):02d}-{int(d):02d}"
    return None


def parse_plan(text: str) -> list[dict]:
    """Plan entries from a table: date, time, location, people with roles, planned tracks, device, kind."""
    rows = _rows(text)
    if not rows:
        return []
    cols = _columns(rows[0])
    if "date" not in cols:
        return []
    get = lambda r, k: r[cols[k]].strip() if k in cols and cols[k] < len(r) else ""  # noqa: E731
    split = lambda v: [p.strip() for p in re.split(r"[,;/&+]| und | and ", v) if p.strip()]  # noqa: E731
    entries = []
    for r in rows[1:]:
        day = _date(get(r, "date"))
        if not day:
            continue
        people = [{"name": n, "role": "host"} for n in split(get(r, "host"))]
        people += [{"name": n, "role": "guest"} for n in split(get(r, "guests"))]
        tracks = re.search(r"\d+", get(r, "tracks"))
        kind = get(r, "kind").lower()
        entries.append({
            "date": day, "time": get(r, "time") or None, "location": get(r, "location") or None,
            "people": people, "planned_tracks": int(tracks.group()) if tracks else None,
            "device": get(r, "device") or None,
            "kind": "interview" if re.search(r"interview|gespräch", kind) or (not kind and len(people) >= 2)
            else "host" if re.search(r"moderation|host|sprecher|narration|vo\b", kind) else kind or None,
        })
    return entries


def build_index(docs: list[tuple[str, str]]) -> dict:
    """docs = [(name, text)]. Returns {"documents": [{name, kind}], "plan": [entries]}."""
    index = {"documents": [], "plan": []}
    for name, text in docs:
        kind = classify(name, text)
        index["documents"].append({"name": name, "kind": kind})
        if kind == "plan":
            index["plan"] += parse_plan(text)
    return index


def match_plan(session_reports: list[dict], plan: list[dict]) -> dict | None:
    """Plan entry for a session: same day, and same device if the plan names one."""
    when = next((r.get("recorded_at") for r in session_reports if r.get("recorded_at")), None)
    if not when:
        return None
    device = next((r.get("device") for r in session_reports if r.get("device")), "") or ""
    same_day = [e for e in plan if e["date"] == when[:10]]
    fits = [e for e in same_day if not e.get("device") or e["device"].lower() in device.lower()
            or device.lower() in e["device"].lower()]
    # shortcut: with several entries on one day we take the first fitting one; time of day comes later
    return (fits or same_day or [None])[0]


def plan_check(session_reports: list[dict], entry: dict | None) -> dict:
    """Display names per voice track and what is missing compared to the plan."""
    if not entry:
        return {}
    voices = [r for r in session_reports if r.get("content") == "speech"]
    people = entry.get("people") or []
    # shortcut: tracks get people in plan order (host first, then guests); level/voice matching comes later
    names = {r["file"]: p for r, p in zip(voices, people)}
    missing = []
    planned = entry.get("planned_tracks") or (len(people) if entry.get("kind") == "interview" else None)
    if planned and len(voices) < planned:
        missing.append({"code": "missing_tracks", "planned": planned, "found": len(voices)})
    return {"entry": entry, "names": names, "missing": missing, "kind": entry.get("kind")}
