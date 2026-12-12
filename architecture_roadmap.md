# avmapper (CLI: `mapper`): architecture roadmap and portable LLM skill

**As of:** December 2026

**Role:** Specialized audio indexer and rough-cut preparer, built from an editor's point of view

**Core principle:** *Zero-touch mise en place*: no manual loading, no manual matching, no blind listening.

## 1. Vision and scope

`avmapper` is the production memory that runs before the creative work in the DAW starts. Overnight it turns unwieldy piles of raw material (from linear studio podcasts to 90+ hours of documentary material from studios, field recorders, voice memos, messengers, social and archive sources) into a structured, semantically searchable production map that is ready for editing. Audio comes first; video is a later extension.

### What this repo is NOT

To avoid a sprawling monolith, `avmapper` stays strictly separate from other tools:

* **No audio editor, no mixing:** fine editing, fades, loudness and mastering stay in the DAW (Logic Pro, REAPER, Pro Tools, Cubase) or dedicated mastering tools.
* **No client review platform:** versioned listening and client comments live in a separate review module.
* **No voice cloning or table reads:** local TTS or voice pipelines stay in their own repo with their own rights system.

## 2. Prioritized roadmap

### Priority 1: finish the existing *cloud → local → template* flow (immediate value)

* **Reliable ingest:** detect new recordings and their scripts, load them atomically into a fixed local episode folder structure, and prevent duplicate downloads via SHA-256 hashes and a state file.
* **Transcript and comment bridge:** local transcription with exact timestamps, script matching, and a chronological export of script comments with `[from - to]` windows, `[NEW]`/`[RESOLVED]` status and late-comer matching.
* **Template and handles:** place complete original files (with untrimmed head and tail handles) into the prepared DAW template or project package, so the rough-cut project is ready without manual dragging.

### Priority 2: technical audio and stem indexing (editor logic instead of a file list)

* **Channel and format detection:** tell mono, stereo and multitrack packages apart, capture sample rate and duration, and sort out technical duplicates (identical PCM despite different names or metadata).
* **Device, mic and source profiling:** derive the recording type and setup from paths, file names and metadata (e.g. studio host, lavalier, contact mic, field recorder, voice memo, messenger/social source, retake).
* **Multitrack and level matching:** group the stems of a session, check shared clock and drift limits, and propose the main voice per parallel mic by comparing levels.

### Priority 3: semantic documentary and script index (for 90+ hours of material)

* **Searchable full index:** transcribe all recordings locally overnight and index them semantically (keyword search + embeddings + reranker), so topics, statements and moods can be found without exact word hits.
* **Automatic script assignment:** assign takes, host parts and pickups to the right script sections (with `[from - to]` anchors) and clearly flag gaps or ambiguous matches.
* **Multi-source and archive relations:** keep the relations between main recordings, corrections/retakes and external sources in a project graph.

### Priority 4: acoustic scene and speaker hints (without spoken words)

* **Separate speech from ambience and Foley:** run voice activity detection first, so pure noise passages are not transcribed wrongly.
* **Acoustic scene detection (CLAP / audio events):** tag wordless passages (footsteps in a park, street noise, a reverberant room or church, Foley) and make them searchable.
* **Context speaker hints:** link voice clusters to names, roles and mic levels from the transcript and production plan, always as a traceable suggestion with confidence, never as an unproven claim.

### Priority 5: sources and DAWs (platform independence)

* **More input sources:** besides Google Drive, connect Dropbox, OneDrive, local watch folders and external production drives the same way, and remember on which drive each recording lives, even when that drive is not connected.
* **More target DAWs:** export the neutral rough-cut and marker index for REAPER (`.rpp`/ReaScript), Pro Tools and Cubase (editable AAF, marker/region lists) next to Logic Pro.
* **Video later:** keep the data model (timeline, source, track, transcript, scene) open enough that video clips and camera audio can be indexed with the same logic.

### Priority 6: visual production timeline (as a navigation hub)

* **Chronological production map:** show all strands of a production from day 1 to delivery as a family-tree timeline (strand width = material volume, inner fibers = mono/stereo/stems, colors = recording type). New material shows up as a highlighted fiber, also as a small image in the update mail.
* **Jump to material and DAW:** click a strand or node to open the file in Finder or the cloud, preview it, or jump to the linked spot in the rough cut.

## 3. Portable LLM skill (`SKILL.md` / system instruction)

Copy the block below into any LLM, or save it as `SKILL.md` in the repo root, so any AI keeps building along this architecture and its guardrails:

```
---
name: avmapper-architect
description: Development and architecture skill for the specialized audio index and rough-cut preparation repository (avmapper / CLI: mapper). Use it for cloud/local ingest, audio metadata, multitrack/stem detection, transcription, semantic search (incl. CLAP) and DAW handoffs.
---

# Skill: avmapper, audio indexer and rough-cut preparer

## 1. Role and goal
You act as a senior post-production workflow architect and Python developer for an experienced podcast, audio and documentary editor. The goal of the repository (`avmapper`, CLI: `mapper`) is **zero-touch mise en place**: raw material from cloud and local sources is analysed in the background (e.g. overnight), transcribed, semantically indexed, matched against scripts and prepared as a clean, rough-cut-ready project package for the DAW.

## 2. Binding guardrails (engineering and post-production practice)
1. **Source integrity and handles:** original recordings are never overwritten destructively or hard-trimmed to sentence boundaries. Every edit plan or AAF export points to the untrimmed original files including head and tail handles.
2. **No blind trust in names:** file names and folder structures are hints, not proof. Multitrack stems and supposed mic variants are verified technically (sample rate, channel count, duration, PCM duplicate check).
3. **Hints vs. certainty:** speaker assignments (from level comparison, names in the text or diarization) and acoustic scene tags are always kept as traceable candidates with confidence and reason, never as unproven facts or invented quotes.
4. **Honest DAW limits:**
   - **Logic Pro:** has no stable live API; handoff happens via template projects (`.logicx`), well-structured asset folders, editable AAFs (with handles) and chronological marker/cue lists (`[from - to]`).
   - **REAPER / Pro Tools / Cubase:** use open formats (`.rpp` / ReaScript, AAF, CSV/MIDI markers) on top of the same neutral index model.
5. **Strict repo boundaries:** do not build an editor, a mastering tool, a review portal or voice cloning into this repo. Keep the system modular, runnable locally and free of hard-coded secrets or private production data.

## 3. Current priority order
Work strictly along these stages and propose the next small, testable step:
- **Priority 1:** finish *cloud → local → template* (atomic ingest, hash protection, transcript, chronological script comments with `[from - to]`, placing into the local DAW template).
- **Priority 2:** technical audio and stem indexing (mono/stereo/multitrack, PCM duplicate protection, device/mic profiling, level candidates for parallel tracks).
- **Priority 3:** semantic full index and script matcher for large documentary archives (90h+ overnight, gap detection).
- **Priority 4:** acoustic scene detection (VAD + CLAP for wordless ambience/Foley/room sound) and context speaker hints.
- **Priority 5:** sources and DAWs (Dropbox, OneDrive, local disks, external drives, REAPER/Pro Tools/Cubase), video later.
- **Priority 6:** visual family-tree timeline as a navigation hub (width = volume, inner fibers = tracks/stems) with jumps to file and DAW.

## 4. Working style
- Discuss architecture and decisions clearly and practically, in the user's language; code, identifiers and docs are in English.
- Always separate **done**, **tested** and **planned**.
- Keep every step small, traceable and easy to verify in daily work.
```
