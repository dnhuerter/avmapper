# avmapper

**avmapper is the archive brain for audio post.** It cross-references every recording against your scripts, production plan and transcripts, groups multitrack sessions, separates dialogue from atmos and Foley, grades noise floor and reverb per track, flags missing tracks, cut-off takes and poor quality before you open the DAW, and emails you a clear update on the project and archive status whenever new material lands, across clouds and external drives.

## The problem

Big audio productions drown in raw material. A documentary easily collects 90+ hours from studio sessions, field recorders, lavaliers, voice memos, messenger audio and archive sources, spread over several clouds and a stack of external drives. Before anyone can edit, someone has to listen through it all to work out what each file is, which tracks belong together, whether a take is complete and usable, where it fits in the script, and on which drive it lives. That work is slow, repetitive and easy to get wrong.

## The solution

avmapper does that groundwork automatically, in the background or overnight. It is an indexer that understands every recording on several levels at once:

- **What it is:** studio, field recorder, voice memo or messenger audio, which device, mono, stereo or multitrack.
- **When and where:** recording time from BWF, embedded metadata or the file name, and an estimate of the room (studio, hall, outdoors) and how reverberant it is.
- **What is in it:** transcript first, then speech vs. ambience/Foley, and which sounds are audible (waves, birds, traffic).
- **How good it is:** a per-track score that only looks at the speech passages: SNR, noise floor, reverb, level spread, DNSMOS.
- **Where it belongs:** the script and episode, the other tracks of the same session, and later the production plan and the people scheduled.

From that it builds a production map, makes the archive searchable, notifies you when pieces of the puzzle are missing or turn up, and sets up rough-cut sessions in your DAW. It works as an editing assistant for audio engineers and producers. Audio first; video comes later.

### A typical Monday

You are responsible for the project and were not at the weekend recording. At 6 a.m. avmapper scans for new material, and when you start work there is one short update waiting. If nothing new arrived, there is no mail.

> Update on the recording from Saturday, 2026-11-07: new files have landed.
>
> The ZOOM F6 files belong to an interview: 2 voice tracks are there (Tr1, Tr2), and the ambience runs alongside and is complete (TrLR). Quality: Tr1 good (noise floor -48.2 dBFS), Tr2 very good. Sounds like a small room or studio, fairly dry. Complete.
>
> Heads-up: Tr1: noise floor -48.2 dBFS (target ≤ -50): check gain staging, denoise with DeepFilterNet if needed.
>
> I created the folder for you: …

With a production plan in the project folder it names the scheduled people ("Host A's track (Tr1) & Guest B's track (Tr2) are there") and says things like *"the interview was planned with 2 tracks, only 1 arrived"*.

## What it does today

- Scans your recordings source once a day at 06:00 local time (launchd, configurable) and only mails you when something new arrived. Today the source is a Google Drive folder; Dropbox, OneDrive and external drives are next.
- **Transcribes every new recording first** (Whisper). Without a transcript, Brouhaha's voice activity detection stands in.
- **Reads metadata** with ffprobe: source type, device (e.g. a Zoom recorder from BWF `bext`), duration, codec, channels, recording time (BWF, MP4 `creation_time` or the file name, never the file system date).
- **Reads your project folder** (a Drive folder and/or a local folder): Google Docs, Sheets, PDFs, Word, text and Markdown files. It decides on its own what is a production plan, a script or an outline, and pulls dates, places, hosts and guests, planned tracks and devices out of the plan. Nothing extracted leaves your machine; the index is cached locally in `.cache/`.
- **Checks every session against the plan**: names the tracks after the scheduled people ("Guest B's track") and gives a heads-up when something is missing ("the interview was planned with 2 tracks, only 1 arrived").
- **Recognizes messenger, phone and remote audio**: WhatsApp, Telegram, Signal, iMessage, iPhone and Android voice memos, and call recordings from Riverside, Zencastr, SquadCast, Cleanfeed, Zoom and Teams (file name patterns, extensions, encoder tags). Phone and messenger audio is judged by milder standards, with a heads-up when it runs too long for broadcast. Remote recordings get a heads-up to check the guest's mic, and avmapper looks for a local recording of the same length as a double-ender.
- **Checks multitrack interviews for bleed**: compares the parallel tracks every half second, shows who is in front how often, and warns when one voice is too loud on another mic (less than 15 dB apart).
- **Matches a script** by file name, ignoring device words, counters and voice memo default names. Every match carries a confidence stage and a reason. A name-only match (stage C) still creates the episode folder; a tie between scripts becomes stage D and gets no script.
- **Measures script fidelity** for host and narration takes: how closely the transcript follows the script. Interviews get no script check, because they are not read from a script.
- **Groups sessions and multitracks**: same device, same day, same length and same start time or file name stem. Two mono speech tracks become a multitrack interview; a parallel stereo track without speech is flagged as ambience.
- **Detects ambience and Foley** (no speech) and tags sounds with PANNs (AudioSet classes).
- **Estimates room and reverb**: place from PANNs environment classes, reverb from Brouhaha's C50. A weighted hint, not a fact.
- **Scores quality per track from 1 to 5** over speech passages only: Brouhaha SNR, noise floor measured in the pauses (ffmpeg), level spread, reverb, DNSMOS. Studio recordings get stricter limits (noise floor ≤ -60 dBFS, otherwise -50; C50 ≥ 15 dB). All limits are configurable.
- **Flags takes that seem to end mid-sentence.**
- **Gives a concrete heads-up** when something stands out: noise floor, room, outside noise, level swings, cut-off takes, ambience shorter than the interview.
- Creates the episode folder with a copy of the Logic template, the audio, the script and `avmapper_report.json` with everything it detected.
- Places comments from the script Google Doc on the timeline via the transcript (`Feedback_Marker.txt`).
- Sends one short, personal update per session (not per file), in English or German (`AVMAPPER_MAIL_LANG=en|de`).

## Benchmarks

Claims need proof. `benchmarks/run.py` generates labeled test audio with no real content (synthetic speech, noise, reverb, a multitrack session) and uses made-up project documents in `benchmarks/fixtures`, runs avmapper on them and checks the results. It writes [`benchmarks/RESULTS.md`](benchmarks/RESULTS.md).

| Area | Cases | Result (2026-12-12) |
|---|---|---|
| Script matching by file name | 6 | 6 pass |
| Source type and date from file names | 5 | 5 pass |
| Speech vs. ambience | 2 | 2 pass |
| Quality score, clean vs. noisy | 2 | 2 pass |
| Reverb, church-like vs. dry | 2 | 2 pass |
| Multitrack interview grouping | 1 | 1 pass |
| Project documents: plan, script, outline detection and plan parsing | 5 | 5 pass |
| Plan check: missing tracks, unplanned day | 2 | 2 pass |
| Messenger and remote apps from file names | 9 | 9 pass |
| Multitrack bleed | 1 | 1 pass |
| **Total** | **35** | **35 pass** |

The first run found two real bugs (voice memo counters matched episode numbers, and a synthetic echo was not flagged as reverb), which are fixed. PANNs sound tags are not covered yet because the model download was blocked in the test environment. Synthetic audio is a start; the next step is a small labeled set of real recordings, kept outside the repo.

Run it: `python3 benchmarks/run.py` (needs ffmpeg, a speech synthesizer such as macOS `say` or `espeak-ng`, and `.venv-analysis`).

## Roadmap

Audio first. Video comes later.

- **Production plans, next steps:** plans written as free text (not only tables), several sessions on one day told apart by time, voice matching instead of track order for speaker names, and a heads-up when a scheduled recording never arrived.
- **Project communication (stage 2):** pick up changes to the plan from the conversations around it, read-only and only from the labels, channels or projects you allow. Everything stays local and never lands in the repo.
  1. Gmail first: Google is already connected, so it only needs read access filtered by label or sender.
  2. Slack and Linear next: each needs its own app with a token, set up once.
  3. Extract agreements such as "interview moved to Tuesday" with a language model, with a benchmark for the error rate.
- **Index, not copies:** originals are never renamed, moved or copied; 90+ hours of audio (let alone video) are too big for that. Instead the index gives every track a readable display name such as "Speaker A, voice track, studio, mic 1" that links to the original file and where it lives. Timeline, mail and search only show these names; one click opens the original. (Today the episode folder still gets a copy of the audio; that will be replaced by links.)
- **Every source, one memory:** Google Drive, Dropbox, OneDrive and external hard drives. avmapper remembers where each file lives ("this take is on drive B2"), even when that drive is not connected, so nobody has to search through drives.
- **Archive timeline:** a family-tree style timeline of all recording and archive material, with strands for sessions and fibers for tracks. New material appears as a highlighted fiber, also as a small image in the update mail.
- **Search and status:** a searchable full index of the whole archive, and the project and archive status in each mail, not just the new file.
- **Rough-cut sessions:** set up rough-cut sessions in the DAW from the map, referencing the original files by path, with multitrack sessions in one session.
- **Speakers per track:** voice-based speaker recognition (diarization) so names come from the voice, not from track order, and bleed checked per speaker instead of per track; real double-ender alignment (offset and drift) between a remote recording and the local one.
- **Deeper analysis:** iXML (scene, take, track names), semantic completeness check, duplicate detection (original vs. messenger copy), CLAP for free-text sound search.
- **Video**, once audio is solid.

The principles behind the matching: [architecture & roadmap](architecture_roadmap.md).

## Setup (macOS)

1. Python 3.11 with `google-api-python-client` and `google-auth`. For transcription, a venv `.venv-whisper` with `mlx-whisper`.
2. ffmpeg for metadata, levels and quality: `brew install ffmpeg`. Without it everything still runs, just without those fields.
3. Analysis models (optional, each one works on its own): create `.venv-analysis` with Python 3.11 and install
   `pip install "torch<2.6" "torchaudio<2.6" "numpy<2" panns_inference onnxruntime soundfile librosa git+https://github.com/marianne-m/brouhaha-vad.git`.
   The first run downloads the models (PANNs about 330 MB, Brouhaha 47 MB, DNSMOS 1 MB) to `~/panns_data` and `~/.cache/avmapper`.
4. Put the service account key (JSON) in `Credentials/` and share the Drive folders with the service account.
5. Copy `avmapper.config.example.json` to `avmapper.local.json` and fill it in (Drive folder IDs for recordings, scripts and the project folder, or a local project folder, editing folder, mail addresses, mail language). This file stays local.
6. Adjust `com.avmapper.checkrecordings.plist.example` (paths, SMTP app password; it runs daily at 06:00, change `StartCalendarInterval` for another time), copy it to `~/Library/LaunchAgents/` and load it:
   `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.avmapper.checkrecordings.plist`

Run once by hand: `python3 check_new_recordings.py`. Tests: `python3 -m unittest discover tests`.

Environment variables override `avmapper.local.json`. Tool paths: `AVMAPPER_FFPROBE`, `AVMAPPER_FFMPEG`, `AVMAPPER_ANALYSIS_PYTHON`. Limits: `AVMAPPER_NOISE_FLOOR_STUDIO`, `AVMAPPER_NOISE_FLOOR`, `AVMAPPER_C50_MIN`.
