from __future__ import annotations

import io
import json
import os
import re
import shutil
import smtplib
import subprocess
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from detection import describe, group_sessions, link_double_enders, multitrack_check, script_fidelity, tokenize_name
from project_docs import build_index, match_plan, plan_check, read_text
from report_mail import session_text, subject

BASE_DIR = Path(__file__).resolve().parent

# Local configuration (excluded via .gitignore). Template: avmapper.config.example.json
# Order: environment variable > local config file > default
CONFIG_FILE = Path(os.environ.get("AVMAPPER_CONFIG_FILE") or (BASE_DIR / "avmapper.local.json"))


def _load_local_config() -> dict:
    if not CONFIG_FILE.exists():
        return {}
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in data.items() if v not in (None, "")} if isinstance(data, dict) else {}
    except Exception as e:
        print(f"Note: config file {CONFIG_FILE} not readable: {e!r}")
        return {}


LOCAL_CONFIG = _load_local_config()


def _env_first(*names: str, default: str = "") -> str:
    for name in names:
        val = os.environ.get(name)
        if val is not None and val != "":
            return val
    for name in names:
        val = LOCAL_CONFIG.get(name)
        if val:
            return val
    return default


def _default_key_file() -> str:
    # First JSON file in the local Credentials folder (the folder is excluded via .gitignore)
    found = sorted((BASE_DIR / "Credentials").glob("*.json"))
    return str(found[0]) if found else str(BASE_DIR / "Credentials/service-account.json")


KEY_FILE = Path(_env_first("AVMAPPER_KEY_FILE", "PODCAST_HELPER_KEY_FILE", default=_default_key_file()))
SCRIPTS_FOLDER_ID = _env_first("AVMAPPER_SCRIPTS_FOLDER_ID", "PODCAST_HELPER_SCRIPTS_FOLDER_ID")
RECORDINGS_FOLDER_ID = _env_first("AVMAPPER_RECORDINGS_FOLDER_ID", "PODCAST_HELPER_RECORDINGS_FOLDER_ID")
# Project folder with plans, scripts and outlines: a Drive folder ID and/or a local folder
PROJECT_FOLDER_ID = _env_first("AVMAPPER_PROJECT_FOLDER_ID")
PROJECT_DIR = _env_first("AVMAPPER_PROJECT_DIR")
ALLOWED_UPLOADER_EMAIL = _env_first("AVMAPPER_ALLOWED_UPLOADER", "PODCAST_HELPER_ALLOWED_UPLOADER")
STATE_FILE = Path(
    _env_first("AVMAPPER_STATE_FILE", "PODCAST_HELPER_STATE_FILE", default=str(BASE_DIR / "seen_recordings.json"))
)
FEEDBACK_STATE_FILE = Path(
    _env_first(
        "AVMAPPER_FEEDBACK_STATE_FILE",
        "PODCAST_HELPER_FEEDBACK_STATE_FILE",
        default=str(BASE_DIR / ".cache/feedback_state.json"),
    )
)
DOWNLOAD_DIR = Path(
    _env_first("AVMAPPER_DOWNLOAD_DIR", "PODCAST_HELPER_DOWNLOAD_DIR", default=str(BASE_DIR / "downloads"))
)
SCHNITT_DIR = Path(
    _env_first("AVMAPPER_SCHNITT_DIR", "PODCAST_HELPER_SCHNITT_DIR", default=str(Path.home() / "Schnitt"))
)
LOGIC_TEMPLATE_PATH = Path(
    _env_first(
        "AVMAPPER_LOGIC_TEMPLATE",
        "PODCAST_HELPER_LOGIC_TEMPLATE",
        default=str(BASE_DIR / "Template.logicx"),
    )
)

SCOPES = ["https://www.googleapis.com/auth/drive"]
AUDIO_EXTENSIONS = {".aac", ".m4a", ".mp3", ".ogg", ".wav", ".aiff", ".flac"}
SCRIPT_EXTENSIONS = {".txt", ".md", ".rtf", ".docx", ".pdf", ".gdoc"}

SMTP_SERVER = _env_first("AVMAPPER_SMTP_SERVER", "PODCAST_HELPER_SMTP_SERVER", default="smtp.gmail.com")
SMTP_PORT = int(_env_first("AVMAPPER_SMTP_PORT", "PODCAST_HELPER_SMTP_PORT", default="465"))
EMAIL_SENDER = _env_first("AVMAPPER_EMAIL_SENDER", "PODCAST_HELPER_EMAIL_SENDER")
EMAIL_PASSWORD = _env_first("AVMAPPER_EMAIL_PASSWORD", "PODCAST_HELPER_EMAIL_PASSWORD")
EMAIL_RECEIVER = _env_first("AVMAPPER_EMAIL_RECEIVER", "PODCAST_HELPER_EMAIL_RECEIVER", default=EMAIL_SENDER)

WHISPER_VENV_PYTHON = Path(
    _env_first(
        "AVMAPPER_WHISPER_PYTHON",
        "PODCAST_HELPER_WHISPER_PYTHON",
        default=str(BASE_DIR / ".venv-whisper/bin/python"),
    )
)
WHISPER_VENV_BIN = Path(
    _env_first(
        "AVMAPPER_WHISPER_BIN",
        "PODCAST_HELPER_WHISPER_BIN",
        default=str(BASE_DIR / ".venv-whisper/bin"),
    )
)
WHISPER_MODEL = _env_first(
    "AVMAPPER_WHISPER_MODEL",
    "PODCAST_HELPER_WHISPER_MODEL",
    default="mlx-community/whisper-small-mlx",
)


def get_drive_service():
    creds = service_account.Credentials.from_service_account_file(str(KEY_FILE), scopes=SCOPES)
    return build("drive", "v3", credentials=creds)


def list_files(service, folder_id: str) -> list[dict]:
    if not folder_id:
        return []
    files: list[dict] = []
    page_token = None
    while True:
        resp = (
            service.files()
            .list(
                q=f"'{folder_id}' in parents and trashed = false",
                pageSize=100,
                pageToken=page_token,
                fields="nextPageToken, files(id, name, mimeType, createdTime, webViewLink, owners(emailAddress, displayName))",
            )
            .execute()
        )
        files.extend(resp.get("files", []) or [])
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return files


def download_file(service, file_id: str, dest_path: Path) -> Path:
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    request = service.files().get_media(fileId=file_id)
    fh = io.BytesIO()
    downloader = MediaIoBaseDownload(fh, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    dest_path.write_bytes(fh.getvalue())
    return dest_path


def format_mm_ss(seconds: float) -> str:
    sec = max(0, int(round(float(seconds or 0.0))))
    hours = sec // 3600
    minutes = (sec % 3600) // 60
    rem_sec = sec % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{rem_sec:02d}"
    return f"{minutes:02d}:{rem_sec:02d}"


def parse_mm_ss_to_seconds(ts: str) -> float:
    parts = [int(p) for p in (ts or "").strip().split(":") if p.isdigit()]
    if len(parts) == 2:
        return float(parts[0] * 60 + parts[1])
    if len(parts) == 3:
        return float(parts[0] * 3600 + parts[1] * 60 + parts[2])
    return 0.0


def build_episode_names(audio_path: Path, script_path: Path | None = None) -> tuple[str, str]:
    base = script_path.stem if script_path else audio_path.stem
    safe_base = re.sub(r"[^\w\-.äöüÄÖÜß ]+", "_", base).strip(" .") or audio_path.stem
    return f"{safe_base}.logicx", safe_base


def copy_template_with_retry(src: Path, dst: Path, attempts: int = 3) -> tuple[bool, str]:
    last_err = ""
    for _ in range(max(1, attempts)):
        try:
            if dst.exists():
                if dst.is_dir():
                    shutil.rmtree(dst)
                else:
                    dst.unlink()
            if src.is_dir():
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
            return True, ""
        except Exception as exc:
            last_err = str(exc)
    return False, last_err


def create_episode_logic_workspace(episode_dir: Path, audio_path: Path, script_path: Path | None = None) -> dict:
    if not SCHNITT_DIR.exists():
        return {"error": f"Editing folder not found: {SCHNITT_DIR}"}
    template_path = LOGIC_TEMPLATE_PATH
    if not template_path.exists():
        # Fallback: template in the editing folder, e.g. "01 My Template.logicx"
        found = sorted(SCHNITT_DIR.glob("*Template*.logicx"))
        if not found:
            return {"error": f"Template not found: {LOGIC_TEMPLATE_PATH} (and no *Template*.logicx in {SCHNITT_DIR})"}
        template_path = found[0]

    target_logic_name, _ = build_episode_names(audio_path, script_path)
    ep_dir = Path(episode_dir)
    ep_dir.mkdir(parents=True, exist_ok=True)

    staged_dir = ep_dir / ".staging_logic"
    if staged_dir.exists():
        shutil.rmtree(staged_dir)
    staged_dir.mkdir(parents=True, exist_ok=True)

    staged_logic = staged_dir / target_logic_name
    ok, err = copy_template_with_retry(template_path, staged_logic)
    if not ok:
        shutil.rmtree(staged_dir, ignore_errors=True)
        return {"error": f"Template-Kopie fehlgeschlagen: {err}"}

    if staged_logic.is_dir():
        resolved_logic_path = staged_logic
    else:
        logic_candidates = list(staged_dir.rglob("*.logicx"))
        if logic_candidates:
            resolved_logic_path = logic_candidates[0]
        else:
            shutil.rmtree(staged_dir, ignore_errors=True)
            return {"error": f"Unbekanntes Template-Format: {template_path}"}

    final_logic_path = ep_dir / resolved_logic_path.name
    if final_logic_path.exists():
        if final_logic_path.is_dir():
            shutil.rmtree(final_logic_path)
        else:
            final_logic_path.unlink()
    shutil.move(str(resolved_logic_path), str(final_logic_path))
    shutil.rmtree(staged_dir, ignore_errors=True)

    audio_in_episode = ep_dir / audio_path.name
    if audio_path.resolve() != audio_in_episode.resolve():
        shutil.copy2(audio_path, audio_in_episode)

    audio_in_logic: Path | None = None
    if final_logic_path.is_dir():
        logic_audio_dir = final_logic_path / "Media" / "Audio Files"
        logic_audio_dir.mkdir(parents=True, exist_ok=True)
        dest_logic_audio = logic_audio_dir / audio_path.name
        shutil.copy2(audio_path, dest_logic_audio)
        audio_in_logic = dest_logic_audio

    script_in_episode: Path | None = None
    if script_path and Path(script_path).exists():
        src_script = Path(script_path)
        script_in_episode = ep_dir / src_script.name
        if src_script.resolve() != script_in_episode.resolve():
            shutil.copy2(src_script, script_in_episode)

    return {
        "episode_dir": str(ep_dir),
        "logic_path": str(final_logic_path),
        "audio_in_episode": str(audio_in_episode),
        "audio_in_logic": str(audio_in_logic) if audio_in_logic else None,
        "script_in_episode": str(script_in_episode) if script_in_episode else None,
    }


def transcribe_with_segments(audio_path: Path) -> list[dict]:
    cache_dir = BASE_DIR / ".cache" / "transcripts"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{Path(audio_path).stem}.segments.json"
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass

    if not WHISPER_VENV_PYTHON.exists():
        return []

    code = (
        "import json, sys, av, numpy as np, mlx_whisper\n"
        "audio_path, model_repo = sys.argv[1], sys.argv[2]\n"
        "chunks = []\n"
        "with av.open(audio_path) as container:\n"
        "    stream = next((s for s in container.streams if s.type == 'audio'), None)\n"
        "    if stream is not None:\n"
        "        resampler = av.AudioResampler(format='flt', layout='mono', rate=16000)\n"
        "        for frame in container.decode(stream):\n"
        "            for r_frame in resampler.resample(frame):\n"
        "                arr = r_frame.to_ndarray()\n"
        "                chunks.append(np.asarray(arr, dtype=np.float32).reshape(-1))\n"
        "audio_16k = np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)\n"
        "res = mlx_whisper.transcribe(audio_16k, path_or_hf_repo=model_repo, language='de')\n"
        "segs = []\n"
        "for s in (res.get('segments') or []):\n"
        "    segs.append({'start': float(s.get('start', 0.0) or 0.0), 'end': float(s.get('end', 0.0) or 0.0), 'text': str(s.get('text', '') or '').strip(), 'no_speech_prob': float(s.get('no_speech_prob', 0.0) or 0.0)})\n"
        "print(json.dumps(segs, ensure_ascii=False))\n"
    )
    env = os.environ.copy()
    if WHISPER_VENV_BIN.exists():
        env["PATH"] = f"{WHISPER_VENV_BIN}:{env.get('PATH', '')}"

    try:
        proc = subprocess.run(
            [str(WHISPER_VENV_PYTHON), "-c", code, str(audio_path), WHISPER_MODEL],
            capture_output=True,
            text=True,
            env=env,
            check=True,
        )
        last_line = (proc.stdout or "").strip().splitlines()[-1] if (proc.stdout or "").strip() else "[]"
        segments = json.loads(last_line)
        if isinstance(segments, list):
            cache_file.write_text(json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8")
            return segments
    except Exception:
        return []
    return []


def _extract_script_anchor_quote(comment_text: str, script_text: str | None) -> str:
    if not script_text or not comment_text:
        return ""
    comment_tokens = tokenize_name(comment_text)
    if not comment_tokens:
        return ""

    candidates = [
        chunk.strip()
        for chunk in re.split(r"(?:\n\s*\n|(?<=[.!?])\s+)", script_text)
        if len(chunk.strip()) >= 12
    ]
    if not candidates:
        return ""

    best_chunk = ""
    best_score = 0.0
    for chunk in candidates:
        c_tokens = tokenize_name(chunk)
        if not c_tokens:
            continue
        overlap = len(comment_tokens & c_tokens)
        if overlap == 0:
            continue
        score = overlap / max(len(comment_tokens), 1)
        if score > best_score:
            best_score = score
            best_chunk = chunk

    return best_chunk[:240] if best_score >= 0.25 else ""


def estimate_time_window(
    quote_text: str,
    segments: list[dict],
    fallback_comment: str = "",
    script_text: str | None = None,
) -> tuple[str, float, str]:
    effective_quote = (quote_text or "").strip()
    source_tag = "quote"
    if not effective_quote and script_text:
        script_quote = _extract_script_anchor_quote(fallback_comment, script_text)
        if script_quote:
            effective_quote = script_quote
            source_tag = "script match"
    if not effective_quote:
        effective_quote = (fallback_comment or "").strip()
        source_tag = "comment"

    if not effective_quote:
        return "[00:00 - 00:00]", 0.0, "no anchor"

    quote_tokens = tokenize_name(effective_quote)
    total_end = max([float(s.get("end", 0.0) or 0.0) for s in (segments or [])] or [0.0])
    if not quote_tokens or not segments:
        start_s = 0.0
        end_s = min(60.0, total_end) if total_end > 0 else 60.0
        return f"ca. [{format_mm_ss(start_s)} - {format_mm_ss(end_s)}]", start_s, f"ca. ({source_tag})"

    best_idx = -1
    best_score = -1.0
    for idx, seg in enumerate(segments):
        seg_tokens = tokenize_name(seg.get("text", ""))
        if not seg_tokens:
            continue
        overlap = len(quote_tokens & seg_tokens)
        if overlap == 0:
            continue
        neighbor_tokens = set()
        if idx > 0:
            neighbor_tokens |= tokenize_name(segments[idx - 1].get("text", ""))
        if idx + 1 < len(segments):
            neighbor_tokens |= tokenize_name(segments[idx + 1].get("text", ""))
        neighbor_overlap = len(quote_tokens & neighbor_tokens) * 0.25

        ratio = overlap / max(len(quote_tokens), 1)
        score = overlap + neighbor_overlap + ratio
        if score > best_score:
            best_score = score
            best_idx = idx

    if best_idx < 0:
        start_s = 0.0
        end_s = min(60.0, total_end) if total_end > 0 else 60.0
        return f"ca. [{format_mm_ss(start_s)} - {format_mm_ss(end_s)}]", start_s, f"ca. ({source_tag})"

    seg_start = float(segments[best_idx].get("start", 0.0) or 0.0)
    seg_end = float(segments[best_idx].get("end", seg_start) or seg_start)
    if (seg_end - seg_start) < 8.0 and (best_idx + 1) < len(segments):
        next_end = float(segments[best_idx + 1].get("end", seg_end) or seg_end)
        seg_end = max(seg_end, next_end)

    start_s = max(0.0, seg_start - 2.0)
    end_s = max(start_s + 5.0, seg_end + 3.0)
    if total_end > 0:
        end_s = min(end_s, total_end)

    return f"[{format_mm_ss(start_s)} - {format_mm_ss(end_s)}]", start_s, source_tag


def fetch_doc_comments(service, file_id: str) -> list[dict]:
    if not file_id:
        return []
    all_comments: list[dict] = []
    page_token = None
    while True:
        resp = (
            service.comments()
            .list(
                fileId=file_id,
                pageSize=100,
                pageToken=page_token,
                includeDeleted=False,
                fields="nextPageToken,comments(id,content,author(displayName),createdTime,resolved,quotedFileContent(value))",
            )
            .execute()
        )
        all_comments.extend(resp.get("comments", []) or [])
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return all_comments


def format_feedback_block(entry: dict) -> str:
    tags = []
    if entry.get("resolved"):
        tags.append("[RESOLVED]")
    elif entry.get("is_new"):
        tags.append("[NEW]")
    tag_str = f" {' '.join(tags)}" if tags else ""

    author = entry.get("author") or "Author"
    content = (entry.get("content") or "").replace("\r\n", "\n").replace("\n", " ").strip()
    quote = (entry.get("quote") or "").replace("\r\n", "\n").replace("\n", " ").strip()
    window = entry.get("window") or "[00:00 - 00:00]"
    anchor_note = f" [{entry['anchor_source']}]" if entry.get("anchor_source") else ""

    lines = [f'{window}{tag_str}{anchor_note} ({author}) — Comment: "{content}"']
    if quote:
        lines.append(f'  Quoted / matched passage: "{quote}"')
    return "\n".join(lines)


def parse_existing_feedback_blocks(txt_path: Path) -> list[dict]:
    if not txt_path.exists():
        return []
    raw = txt_path.read_text(encoding="utf-8")
    blocks: list[str] = []
    current: list[str] = []
    for line in raw.splitlines():
        if re.match(r"^(?:ca\.\s*)?\[\d{2}:\d{2}(?::\d{2})?\s*-\s*\d{2}:\d{2}(?::\d{2})?\]", line.strip()):
            if current:
                blocks.append("\n".join(current).strip())
                current = []
            current.append(line)
        else:
            if current:
                current.append(line)
    if current:
        blocks.append("\n".join(current).strip())

    parsed: list[dict] = []
    for blk in blocks:
        m_ts = re.search(r"\[(\d{2}:\d{2}(?::\d{2})?)\s*-", blk)
        sort_sec = parse_mm_ss_to_seconds(m_ts.group(1)) if m_ts else 0.0
        parsed.append({"text": blk, "sort_sec": sort_sec})
    return parsed


def write_sorted_feedback_file(txt_path: Path, entries_or_blocks: list) -> None:
    normalized: list[dict] = []
    for item in entries_or_blocks:
        if isinstance(item, dict) and "text" in item:
            m_ts = re.search(r"\[(\d{2}:\d{2}(?::\d{2})?)\s*-", item["text"])
            sort_sec = item.get("sort_sec")
            if sort_sec is None:
                sort_sec = parse_mm_ss_to_seconds(m_ts.group(1)) if m_ts else 0.0
            normalized.append({"text": item["text"].strip(), "sort_sec": float(sort_sec)})
        elif isinstance(item, str) and item.strip():
            m_ts = re.search(r"\[(\d{2}:\d{2}(?::\d{2})?)\s*-", item)
            sort_sec = parse_mm_ss_to_seconds(m_ts.group(1)) if m_ts else 0.0
            normalized.append({"text": item.strip(), "sort_sec": float(sort_sec)})

    normalized.sort(key=lambda x: x["sort_sec"])
    header = (
        "Feedback points from script & transcript (in timeline order)\n"
        "========================================================================\n\n"
    )
    body = "\n\n".join(x["text"] for x in normalized)
    txt_path.parent.mkdir(parents=True, exist_ok=True)
    txt_path.write_text(header + (body + "\n" if body else ""), encoding="utf-8")


def load_feedback_state() -> dict:
    if not FEEDBACK_STATE_FILE.exists():
        return {"episodes": {}}
    try:
        data = json.loads(FEEDBACK_STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("episodes", {})
            return data
    except Exception:
        pass
    return {"episodes": {}}


def save_feedback_state(state: dict) -> None:
    FEEDBACK_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    FEEDBACK_STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def notify_macos(title: str, message: str) -> None:
    safe_title = title.replace('"', '\\"')
    safe_msg = message.replace('"', '\\"')
    try:
        subprocess.run(
            ["osascript", "-e", f'display notification "{safe_msg}" with title "{safe_title}"'],
            check=False,
        )
    except Exception:
        pass


def send_email(subject: str, body: str) -> bool:
    if not (SMTP_SERVER and EMAIL_SENDER and EMAIL_PASSWORD and EMAIL_RECEIVER):
        print("Note: email skipped, AVMAPPER_EMAIL_SENDER / _PASSWORD / _RECEIVER not set.")
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECEIVER
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL(SMTP_SERVER, SMTP_PORT) as smtp:
            smtp.login(EMAIL_SENDER, EMAIL_PASSWORD)
            smtp.send_message(msg)
        print(f"E-Mail gesendet: {subject}")
        return True
    except Exception as exc:
        print(f"FEHLER beim E-Mail-Versand: {exc!r}")
        return False


def load_project_index(service) -> dict:
    """Read the project folder (Drive and/or local), classify the documents, parse the plan.
    The result holds private project data and is cached only locally in .cache/ (gitignored)."""
    docs: list[tuple[str, str]] = []
    exports = {"application/vnd.google-apps.document": "text/plain", "application/vnd.google-apps.spreadsheet": "text/csv"}
    for f in list_files(service, PROJECT_FOLDER_ID):
        name, mime = f.get("name", ""), f.get("mimeType") or ""
        try:
            if mime in exports:
                data = service.files().export(fileId=f["id"], mimeType=exports[mime]).execute()
                text = data.decode("utf-8", errors="ignore") if isinstance(data, bytes) else str(data)
                docs.append((name + (".csv" if mime.endswith("spreadsheet") else ".txt"), text))
            elif Path(name).suffix.lower() in {".txt", ".md", ".csv", ".tsv", ".docx", ".pdf"}:
                local = download_file(service, f["id"], DOWNLOAD_DIR / "project" / name)
                docs.append((name, read_text(local)))
        except Exception as exc:
            print(f"Project document skipped ({name}): {exc!r}")
    if PROJECT_DIR and Path(PROJECT_DIR).is_dir():
        docs += [(p.name, read_text(p)) for p in sorted(Path(PROJECT_DIR).rglob("*")) if p.is_file()]
    index = build_index([d for d in docs if d[1].strip()])
    cache = BASE_DIR / ".cache" / "project_index.json"
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    return index


def notify_new_recordings(processed: list[dict]) -> None:
    by_session: dict[str, list[dict]] = {}
    for p in processed:
        key = ((p.get("report") or {}).get("session") or {}).get("id") or p["file"].get("id") or p["file"].get("name")
        by_session.setdefault(key, []).append(p)
    parts = [session_text([p.get("report") or {"file": p["file"].get("name")} for p in group],
                          group[0].get("workspace") or {}, [p["file"].get("webViewLink", "") for p in group],
                          plan=group[0].get("plan"))
             for group in by_session.values()]
    send_email(subject([p["file"].get("name") for p in processed]), "\n\n――――――――――\n\n".join(parts) + "\n")


def notify_feedback_email(episode_name: str, feedback_file: Path, newly_formatted: list[dict], is_initial: bool = False) -> None:
    if not (SMTP_SERVER and EMAIL_SENDER and EMAIL_PASSWORD and EMAIL_RECEIVER):
        return
    body_lines = [
        f"Episode: {episode_name}",
        f"Marker file: {feedback_file}",
        f"New entries: {len(newly_formatted)}",
        "",
    ]
    for item in newly_formatted:
        body_lines.append(item["text"])
        body_lines.append("")

    send_email(f"[avmapper] Feedback markers for {episode_name}", "\n".join(body_lines))


def sync_episode_feedback(
    service,
    script_file_info: dict | None,
    episode_dir: Path,
    audio_path: Path,
    is_initial_run: bool = False,
    script_text: str | None = None,
) -> dict:
    ep_dir = Path(episode_dir)
    feedback_file = ep_dir / "Feedback_Marker.txt"
    new_count = 0

    if not script_file_info or not script_file_info.get("id"):
        return {"feedback_file": str(feedback_file) if feedback_file.exists() else None, "new_count": 0}

    state = load_feedback_state()
    ep_key = str(ep_dir.resolve())
    ep_state = state.setdefault("episodes", {}).setdefault(ep_key, {"known_comment_ids": []})
    known_ids = set(ep_state.get("known_comment_ids", []))

    raw_comments = fetch_doc_comments(service, script_file_info["id"])
    new_raw = [c for c in raw_comments if c.get("id") and c.get("id") not in known_ids]
    if not new_raw:
        return {"feedback_file": str(feedback_file) if feedback_file.exists() else None, "new_count": 0}

    segments = transcribe_with_segments(audio_path)

    resolved_script_text = script_text
    if not resolved_script_text and ep_dir.exists():
        for candidate in ep_dir.iterdir():
            if candidate.is_file() and candidate.suffix.lower() in {".txt", ".md"} and candidate.name != "Feedback_Marker.txt":
                try:
                    resolved_script_text = candidate.read_text(encoding="utf-8", errors="ignore")
                    break
                except Exception:
                    pass

    newly_formatted: list[dict] = []
    for c in new_raw:
        quote = ((c.get("quotedFileContent") or {}).get("value") or "").strip()
        content = (c.get("content") or "").strip()
        window, sort_sec, anchor_source = estimate_time_window(
            quote,
            segments,
            fallback_comment=content,
            script_text=resolved_script_text,
        )
        entry = {
            "id": c.get("id"),
            "author": ((c.get("author") or {}).get("displayName")) or "Author",
            "content": content,
            "quote": quote,
            "window": window,
            "anchor_source": anchor_source,
            "resolved": bool(c.get("resolved", False)),
            "is_new": not is_initial_run,
            "sort_sec": sort_sec,
        }
        newly_formatted.append({"text": format_feedback_block(entry), "sort_sec": sort_sec})
        known_ids.add(c["id"])
        if not is_initial_run:
            new_count += 1

    ep_state["known_comment_ids"] = sorted(known_ids)
    ep_state["script_id"] = script_file_info["id"]
    ep_state["episode_dir"] = str(ep_dir.resolve())
    save_feedback_state(state)

    existing_blocks = parse_existing_feedback_blocks(feedback_file)
    combined = existing_blocks + newly_formatted
    write_sorted_feedback_file(feedback_file, combined)

    if not is_initial_run and new_count > 0:
        notify_feedback_email(ep_dir.name, feedback_file, newly_formatted, is_initial=False)
        notify_macos("avmapper", f"{new_count} new feedback markers for {ep_dir.name}")

    return {
        "feedback_file": str(feedback_file),
        "new_count": new_count,
    }


def load_seen_state() -> dict:
    if not STATE_FILE.exists():
        return {"seen_ids": []}
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):  # old format: plain list of IDs
            return {"seen_ids": data}
        if isinstance(data, dict):
            data.setdefault("seen_ids", [])
            return data
    except Exception:
        pass
    return {"seen_ids": []}


def save_seen_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    service = get_drive_service()
    recordings = list_files(service, RECORDINGS_FOLDER_ID)
    scripts = list_files(service, SCRIPTS_FOLDER_ID)

    state = load_seen_state()
    seen_ids = set(state.get("seen_ids", []))
    is_initial_run = len(seen_ids) == 0

    audio_items = []
    for f in recordings:
        name = f.get("name", "")
        ext = Path(name).suffix.lower()
        mime = (f.get("mimeType") or "").lower()
        if ext in AUDIO_EXTENSIONS or mime.startswith("audio/"):
            owner_email = ""
            owners = f.get("owners") or []
            if owners:
                owner_email = (owners[0].get("emailAddress") or "").lower()
            if ALLOWED_UPLOADER_EMAIL and owner_email and owner_email != ALLOWED_UPLOADER_EMAIL.lower():
                continue
            audio_items.append(f)

    new_items = [item for item in audio_items if item.get("id") and item["id"] not in seen_ids]
    if not new_items:
        print("No new audio recordings found.")
        return

    processed: list[dict] = []
    for item in new_items:
        file_id = item["id"]
        name = item["name"]
        local_audio = download_file(service, file_id, DOWNLOAD_DIR / name)
        segments = transcribe_with_segments(local_audio)  # transcript first: basis for speech/ambience
        report = describe(local_audio, scripts, segments)
        matched_script = report.pop("_script")
        local_script: Path | None = None
        script_text: str | None = None

        if matched_script and matched_script.get("id"):
            s_name = matched_script.get("name", "script")
            s_ext = Path(s_name).suffix.lower() or ".txt"
            if (matched_script.get("mimeType") or "") == "application/vnd.google-apps.document":
                safe = re.sub(r'[\\/:]+', "_", s_name)
                target_script = DOWNLOAD_DIR / f"{safe}.txt"
                target_script.parent.mkdir(parents=True, exist_ok=True)
                data = service.files().export(fileId=matched_script["id"], mimeType="text/plain").execute()
                target_script.write_bytes(data if isinstance(data, bytes) else str(data).encode("utf-8"))
                local_script = target_script
            else:
                target_script = DOWNLOAD_DIR / (s_name if Path(s_name).suffix else f"{s_name}{s_ext}")
                local_script = download_file(service, matched_script["id"], target_script)
            if local_script.suffix.lower() in {".txt", ".md"}:
                script_text = local_script.read_text(encoding="utf-8", errors="ignore")

        report["script_fidelity"] = script_fidelity(segments, script_text)
        _, episode_slug = build_episode_names(local_audio, local_script)
        timestamp_prefix = datetime.now().strftime("%Y-%m-%d")
        episode_dir = SCHNITT_DIR / f"{timestamp_prefix}_{episode_slug}"
        workspace = create_episode_logic_workspace(episode_dir, local_audio, local_script)
        if workspace.get("error"):
            print(f"Logic setup error for {name}: {workspace['error']}")
        if episode_dir.exists():
            (episode_dir / "avmapper_report.json").write_text(
                json.dumps({k: v for k, v in report.items() if not k.startswith("_")}, ensure_ascii=False, indent=2),
                encoding="utf-8")
        sync_episode_feedback(
            service,
            matched_script,
            episode_dir,
            local_audio,
            is_initial_run=is_initial_run,
            script_text=script_text,
        )

        seen_ids.add(file_id)
        processed.append({"file": item, "script": matched_script, "workspace": workspace, "report": report})

    state["seen_ids"] = sorted(seen_ids)
    save_seen_state(state)

    project = load_project_index(service) if (PROJECT_FOLDER_ID or PROJECT_DIR) else {}
    link_double_enders([p["report"] for p in processed])
    sessions = group_sessions([p["report"] for p in processed])
    plan = project.get("plan") or []
    for g in sessions:
        members = [p for p in processed if p["report"]["file"] in g["files"]]
        check = plan_check([p["report"] for p in members], match_plan([p["report"] for p in members], plan))
        mt = multitrack_check([p["report"] for p in members])
        g["lead_share"], g["bleed"] = mt.get("lead_share"), mt.get("bleed") or []
        for p in members:
            p["report"]["session"], p["plan"] = g, check
            p["report"]["plan_match"] = {"kind": check.get("kind"), "missing": check.get("missing")} if check else None

    if processed:
        names = ", ".join(p["file"].get("name", "") for p in processed)
        notify_macos("avmapper: episode created", names[:180])
        notify_new_recordings(processed)


if __name__ == "__main__":
    main()