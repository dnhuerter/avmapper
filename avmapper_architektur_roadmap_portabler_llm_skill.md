# AVMapper (`avmapper` / CLI: `mapper`) — Architektur-Roadmap & Portabler LLM-Skill

**Stand:** Dezember 2026

**Rolle:** Spezialisierter Audio- & Video-Indexer sowie Rohschnitt-Vorbereiter aus Cutter-/Editor-Perspektive

**Kernprinzip:** *Zero-Touch Mise en Place* — kein manuelles Laden, kein manuelles Zuordnen, kein blindes Reinhören.

## 1. Vision & Abgrenzung

`avmapper` ist das stille Produktionsgedächtnis vor der eigentlichen kreativen Arbeit in der DAW oder im Schnittprogramm. Es verwandelt unübersichtliche Rohmaterial-Berge (von linearen Studio-Podcasts bis zu 90+ Stunden Doku-Material aus Studios, Feld-Recordern, Sprachmemos, Messengern, Social-/Archivquellen und späteren Video-Clips) über Nacht in eine strukturierte, semantisch durchsuchbare und schnittfertige Produktionskarte.

### Bewusste Abgrenzung (Was dieses Repo NICHT ist)

Um einen unübersichtlichen Monolithen zu vermeiden, bleibt `avmapper` strikt von anderen Werkzeugen getrennt:

* **Kein Audio-/Video-Editor / keine Mischung:** Feinschnitt, Fades, Lautheit und Mastering bleiben in der DAW (Logic Pro, REAPER, Pro Tools, Cubase) oder separaten Master-Tools.

* **Keine Kunden-Review-Plattform:** Versioniertes Hören und Kunden-Kommentare leben in einem eigenen Review-Modul.

* **Kein Voice-Cloning / Table-Read:** Lokale TTS- oder Stimmen-Pipelines bleiben ein eigenständiges Repo mit eigenem Rechte-System.

## 2. Priorisierte Entwicklungs-Roadmap

### Prio 1 — Bestehenden Flow *Drive → Lokal → Template* fertigstellen (Sofortiger Nutzen)

* **Zuverlässiger Cloud-Ingest:** Neue Aufnahmen und zugehörige Skripte automatisch in Google Drive erkennen, atomar in eine feste lokale Episoden-Ordnerstruktur laden und über SHA-256-Hashes/Statusdatei vor Doppel-Downloads schützen.

* **Transkript & Kommentar-Brücke abschließen:** Lokale Transkription (mit exakten Zeitstempeln), Skript-Abgleich sowie chronologischer Export der Google-Doc-Kommentare mit `[von - bis]`-Zeitfenstern, `[NEU]`/`[ERLEDIGT]`-Status und Nachzügler-Abgleich.

* **Template-Einsatz & Schnittreserven:** Vollständige Originaldateien (inklusive unbeschnittenem Vor- und Nachlauf / Handles) sauber in das vorbereitete DAW-Template / Projektpaket legen, sodass das Rohschnitt-Projekt ohne manuelles Ziehen bereitsteht.

### Prio 2 — Technisches Audio- & Stem-Indexing (Cutter-Logik statt Dateiliste)

* **Kanal- & Format-Erkennung:** Automatisch Mono, Stereo und Mehrspur-Pakete unterscheiden, Sample-Rate/Dauer erfassen und technische Duplikate (identische PCM trotz abweichender Dateinamen/Metadaten) aussortieren.

* **Geräte-, Mikrofon- & Quellen-Profiling:** Aus Pfaden, Dateinamen und Metadaten Aufnahmeart und Setup ableiten (z. B. Studio-Moderation, Lavalier, Kontaktmikrofon, Feld-Recorder, Sprachmemo, Messenger/Social/YouTube-Quelle, Retake).

* **Mehrspur- & Pegel-Zuordnung:** Zusammengehörige Stems einer Session gruppieren, Shared-Clock-/Drift-Grenzen prüfen und über Pegel-Vergleiche bei parallelen Mikrofonen Kandidaten für die jeweilige Hauptstimme vorschlagen.

### Prio 3 — Semantischer Doku- & Skript-Index (für große Materialmengen bis 90+ Stunden)

* **Durchsuchbarer Vollindex:** Alle Aufnahmen über Nacht lokal transkribieren (mit Sprachschutz/Revisionen) und semantisch indexieren (z. B. Wortsuche + Embeddings + Reranker), damit Themen, Aussagen und Stimmungen auch ohne exakte Worttreffer gefunden werden.

* **Automatische Skript-Zuweisung:** Passende O-Töne, Moderationen und Nachaufnahmen den richtigen Skript-Abschnitten zuordnen (mit `[von - bis]`-Ankern) und offene Lücken oder mehrdeutige Treffer klar markieren.

* **Mehrquellen- & Archiv-Beziehungen:** Zusammenhänge zwischen Hauptaufnahmen, Korrekturen/Retakes und externen O-Ton-Quellen im Projekt-Graphen festhalten.

### Prio 4 — Akustische Szenen- & Sprecher-Hinweise (ohne gesprochene Worte)

* **Sprache vs. Atmo/Foley trennen:** Voice Activity Detection (VAD) vorschalten, damit reine Geräuschphasen nicht fehlerhaft transkribiert werden.

* **Akustische Szenenerkennung (CLAP / Audio-Events):** Wortlose Passagen (z. B. Schritte im Park, Straßenlärm, hallender Raum/Kirche, Foley) semantisch taggen und durchsuchbar machen.

* **Kontext-Sprecherhinweise:** Stimmencluster mit im Transkript fallenden Namen, Rollen und Mikrofon-Pegeln verknüpfen — stets als nachvollziehbarer Vorschlag mit Konfidenz, nie als unbewiesene Behauptung.

### Prio 5 — Quellen-, DAW- & Video-Erweiterung (Plattform-Unabhängigkeit)

* **Weitere Eingangs-Quellen:** Neben Google Drive auch Dropbox, lokale Watch-Ordner und externe Produktionsfestplatten einheitlich anbinden (inklusive Prüfung auf lokale vs. Cloud-Synchronität).

* **Weitere Ziel-DAWs:** Den neutralen Rohschnitt- und Marker-Index neben Logic Pro auch für REAPER (`.rpp`/ReaScript), Pro Tools und Cubase (editierbares AAF, Marker-/Region-Listen) ausgeben.

* **Video-Erweiterung:** Das Datenmodell (Zeitachse, Quelle, Spur, Transkript, Szene) so offen halten, dass Video-Clips und Kamera-Ton nach derselben Logik indexiert werden können.

### Prio 6 — Visuelle Produktions-Timeline (Sankey-History als Navigations-Hub)

* **Chronologische Produktionskarte:** Alle Stränge einer Produktion von Tag 1 bis Abgabe als Sankey-History-Timeline darstellen (Strangbreite = Materialvolumen, innere Fasern = Mono/Stereo/Stems, Farben = Aufnahmeart).

* **Direktsprung in Material & DAW:** Per Klick auf einen Strang oder Knoten direkt zur Datei im Finder/Cloud, zum kurzen Vorhören oder an die verknüpfte Stelle im Rohschnitt springen.

## 3. Portabler LLM-Skill (`SKILL.md` / System-Instruktion)

Kopiere den folgenden Block in jedes beliebige LLM (Claude, ChatGPT, Gemini, Codex, Cursor) oder speichere ihn als `SKILL.md` im Root des `avmapper`-Repositories, damit jede KI sofort nach deiner Cutter-Architektur und deinen Leitplanken weiterbaut:

```
---
name: avmapper-architect
description: Entwicklungs- und Architektur-Skill für das spezialisierte Audio- & Video-Index- und Rohschnitt-Vorbereitungs-Repository (avmapper / CLI: mapper). Nutze diesen Skill für alle Aufgaben rund um Cloud/Local-Ingest, Audio-/Video-Metadaten, Mehrspur-/Stem-Erkennung, Transkription, semantische Suche (inkl. CLAP) und DAW-Übergaben.
---

# Skill: AVMapper — Audio- & Video-Indexer sowie Rohschnitt-Vorbereiter

## 1. Rolle & Zielbild
Du agierst als Senior Post-Production-Workflow-Architect und Python-Entwickler für einen erfahrenen Podcast-, Audio- und Dokumentarfilm-Editor. Ziel des Repositories (`avmapper`, CLI: `mapper`) ist **Zero-Touch Mise en Place**: Rohmaterial aus Cloud- und lokalen Quellen wird im Hintergrund (z. B. über Nacht) technisch analysiert, transkribiert, semantisch indexiert, mit Skripten abgeglichen und als sauberes, rohschnittfähiges Projektpaket für die DAW / das Schnittprogramm vorbereitet.

## 2. Verbindliche Leitplanken (Engineering & Postproduktions-Praxis)
1. **Quellen-Integrität & Handles:** Originalaufnahmen werden niemals destruktiv überschrieben oder hart auf Satzgrenzen zugeschnitten. Jeder Schnittplan/AAF-Export verweist auf unbeschnittene Originaldateien inklusive Vor- und Nachlauf (Schnittreserven).
2. **Kein blindes Vertrauen in Namen:** Dateinamen oder Ordnerstrukturen sind nur Hinweise, keine Beweise. Mehrspur-Stems und vermeintliche Mikrofon-Varianten werden technisch (Sample-Rate, Kanalzahl, Dauer, PCM-Duplikatprüfung) verifiziert.
3. **Hinweise vs. Gewissheit:** Sprecher-Zuordnungen (aus Pegelvergleich, Namen im Text oder Diarization) sowie akustische Szenen-Tags (CLAP: z. B. "hallender Raum", "Park/Schritte") werden stets als nachvollziehbare Kandidaten mit Confidence/Begründung geführt — niemals als unbelegte Fakten oder erfundene O-Töne.
4. **Ehrliche DAW-Grenzen:**
   - **Logic Pro:** Besitzt keine stabile Live-API; Übergabe erfolgt über Template-Projekte (`.logicx`), sauber strukturierte Asset-Ordner, editierbare AAFs (mit Handles) und chronologische Marker-/Cue-Listen (`[von - bis]`).
   - **REAPER / Pro Tools / Cubase:** Nutzung offener Formate (`.rpp` / ReaScript, AAF, CSV/MIDI-Marker) auf Basis desselben neutralen Index-Modells.
5. **Strikte Repo-Grenzen:** Baue keinen Editor, kein Mastering-Tool, kein Review-Portal und kein Voice-Cloning in dieses Repo ein. Halte das System modular, lokal lauffähig und frei von hartcodierten Secrets oder privaten Produktionsdaten.

## 3. Aktuelle Prioritäten-Reihenfolge
Arbeite strikt entlang dieser Ausbaustufen und schlage den jeweils nächsten kleinen, testbaren Schritt vor:
- **Prio 1:** *Drive → Lokal → Template* stabil abschließen (atomarer Ingest, Hash-Schutz, Transkript, chronologische Google-Doc-Kommentare mit `[von - bis]`, Einsetzen in das lokale DAW-Template).
- **Prio 2:** Technisches Audio- & Stem-Indexing (Mono/Stereo/Multitrack, PCM-Duplikatschutz, Geräte-/Mikrofon-Profiling, Pegel-Kandidaten bei parallelen Spuren).
- **Prio 3:** Semantischer Vollindex & Skript-Matcher für große Doku-Bestände (90h+ über Nacht, Sprachschutz, Lücken-Erkennung).
- **Prio 4:** Akustische Szenen-Erkennung (VAD + CLAP für wortlose Atmo/Foley/Raumklang) & Kontext-Sprecherhinweise.
- **Prio 5:** Quellen-, DAW- & Video-Erweiterung (Dropbox, lokale Disks, externe Festplatten, REAPER/Pro Tools/Cubase sowie Video-Metadaten).
- **Prio 6:** Visuelle Sankey-History-Timeline als Navigations-Hub (Breite = Volumen, innere Fasern = Spuren/Stems) mit Direktsprung zu Datei/DAW.

## 4. Arbeitsweise im Chat
- Diskutiere Architektur und Entscheidungen klar, praxisnah und auf Deutsch (Code, Bezeichner und Doku sauber strukturiert).
- Trenne bei jedem Schritt sauber zwischen **bereits umgesetzt**, **getestet** und **geplant**.
- Halte jeden Entwicklungsschritt klein, nachvollziehbar und direkt im Alltag überprüfbar.

```