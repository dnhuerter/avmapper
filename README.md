# avmapper

The quiet production memory that runs before the creative work starts in your DAW or editor.

avmapper is an indexer for all the raw material of a podcast or video editing project, whatever its size, from a casual talk podcast to an elaborate documentary. It looks through every recording on many levels and understands it, so it can tell you clearly where, how and what was recorded. It makes the material fast to search, notifies you when pieces of the puzzle are missing or turn up, and on that basis sets up rough-cut sessions in your DAW.

In practice, avmapper turns piles of raw material (linear studio podcasts, 90+ hours of documentary footage, field recorders, voice memos, messenger audio, social and archive sources, and later video clips) into a structured, searchable production map, ready for editing, overnight. It works out what each file is, when and where it was recorded, and what it belongs to, using metadata, recorder type, file names, transcripts, scripts and production plans.

## What it does today

- Watches a Google Drive recordings folder (every 5 minutes via launchd) and downloads new audio.
- **Transcribes every new recording first** (Whisper). The transcript drives everything below.
- **Reads metadata** with ffprobe: source type (studio, field recorder, voice memo, messenger), device (e.g. a Zoom recorder from BWF `bext`), duration, codec, channels, recording time (BWF, MP4 `creation_time` or the file name, never the file system date).
- **Matches a script** by file name, ignoring device words and counters. Every match carries a confidence stage and a reason. A name-only match (stage C) still creates the episode folder; a tie between scripts becomes stage D and gets no script.
- **Checks how closely the recording follows the script** (transcript vs. script text).
- **Groups sessions and multitracks**: same device, same day, same length and same start time or file name stem. Two mono speech tracks become a multitrack interview; a parallel stereo track without speech is flagged as ambience.
- **Detects ambience and Foley**: no speech in the transcript, plus sound event tagging with PANNs (AudioSet classes such as waves, birds, traffic).
- **Estimates the room** (small room/studio, hall, outdoors) and how reverberant it sounds. This is a weighted hint, not a fact.
- **Rates quality per track** from 1 to 5, using speech passages only (silence and pauses are left out): signal-to-noise ratio, level fluctuation, reverb.
- **Flags incomplete recordings** that seem to end mid-sentence.
- Creates an episode folder with a copy of the Logic template, the audio and the script, plus `Zuordnung.json` with everything it detected.
- Places comments from the script Google Doc on the timeline via the transcript (`Feedback_Marker.txt`).
- Sends a short, readable email per recording, e.g. *"Probably a studio recording from 03.11.2026. Quality good. Complete. Matches script X almost word for word. Link. I created the folder for you."*

## Planned

- Speaker roles (host, interviewer, guest) from scripts and production plans, so recordings can be assigned more reliably to who was scheduled.
- Matching against production plans (date, location, device, interviewee).
- Multitrack sessions in one episode folder instead of one per file.
- iXML (scene, take, track names) from field recorders.
- Semantic completeness check (not just punctuation) and duplicate detection (original vs. messenger copy).
- Searching the whole archive, and notifications when expected pieces are missing.
- Rough-cut sessions in the DAW built from the map, not just an empty template.
- More sources beyond Drive, and video later.

The rules behind the matching: [architecture & roadmap](avmapper_architektur_roadmap_portabler_llm_skill.md).

## Setup (macOS)

1. Python 3.11 with `google-api-python-client` and `google-auth`. For transcription, a venv `.venv-whisper` with `mlx-whisper`.
2. ffmpeg for metadata, levels and quality: `brew install ffmpeg`. Without it everything still runs, just without those fields.
3. Optional sound tagging: `python3 -m venv .venv-geraeusche && .venv-geraeusche/bin/pip install panns_inference torch`. The first run downloads the model (about 330 MB) to `~/panns_data`.
4. Put the service account key (JSON) in `Credentials/` and share the Drive folders with the service account.
5. Copy `avmapper.config.example.json` to `avmapper.local.json` and fill it in (Drive folder IDs, editing folder, mail addresses). This file stays local.
6. Adjust `com.avmapper.checkrecordings.plist.example` (paths, SMTP app password), copy it to `~/Library/LaunchAgents/` and load it:
   `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.avmapper.checkrecordings.plist`

Run once by hand: `python3 check_new_recordings.py`. Tests: `python3 -m unittest tests/test_erkennung.py`.

Environment variables override `avmapper.local.json` (`AVMAPPER_FFPROBE`, `AVMAPPER_FFMPEG` and `AVMAPPER_ANALYSE_PYTHON` set tool paths).
