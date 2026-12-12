# avmapper

Produktionsgedächtnis vor dem Schnitt. avmapper beobachtet einen Google-Drive-Ordner mit Aufnahmen, ordnet jeder neuen Aufnahme das passende Skript zu und legt einen schnittfertigen Folgen-Ordner an.

## Was es heute tut

- Neue Audios aus dem Drive-Aufnahme-Ordner laden (alle 5 Minuten per launchd)
- Passendes Skript über den Dateinamen finden (Google Docs werden als Text exportiert)
- Folgen-Ordner im Schnitt-Verzeichnis anlegen: Kopie des Logic-Templates, Audio, Skript
- Kommentare aus dem Skript-Doc per Whisper-Transkript zeitlich verorten (`Feedback_Marker.txt`)
- Benachrichtigung per Mail und macOS-Mitteilung

Wohin es gehen soll: [Architektur & Roadmap](avmapper_architektur_roadmap_portabler_llm_skill.md)

## Setup (macOS)

1. Python 3.11 mit `google-api-python-client` und `google-auth`; für die Transkription ein venv `.venv-whisper` mit `mlx-whisper`.
2. Service-Account-Key als JSON in `Credentials/` ablegen und die Drive-Ordner für den Service-Account freigeben.
3. `avmapper.config.example.json` nach `avmapper.local.json` kopieren und ausfüllen (Drive-Ordner-IDs, Schnitt-Ordner, Mail-Adressen). Die Datei bleibt lokal.
4. `com.avmapper.checkrecordings.plist.example` anpassen (Pfade, SMTP-App-Passwort), nach `~/Library/LaunchAgents/` kopieren und laden:
   `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.avmapper.checkrecordings.plist`

Einmal von Hand laufen lassen: `python3 check_new_recordings.py`

Umgebungsvariablen haben Vorrang vor `avmapper.local.json`.
