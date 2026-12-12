import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import erkennung  # noqa: E402
from erkennung import (content_kind, describe, group_sessions, match_script, recorded_at,  # noqa: E402
                       looks_cut_off, quality, room_hint, source_type, speech_ratio)

SCRIPTS = [{"name": "Folge 12 Bahnhof.gdoc"}, {"name": "Folge 13 Flughafen.gdoc"}]


class MatchTest(unittest.TestCase):
    def test_name_hit_is_stage_c(self):
        r = match_script("Folge 12 Bahnhof Take2.wav", SCRIPTS)
        self.assertEqual((r["script"]["name"], r["stage"]), ("Folge 12 Bahnhof.gdoc", "C"))

    def test_generic_words_do_not_match(self):
        r = match_script("Neue Aufnahme 12.m4a", [{"name": "Neue Aufnahme Skript.gdoc"}])
        self.assertIsNone(r["script"])

    def test_tie_is_stage_d(self):
        r = match_script("Folge Interview.wav", SCRIPTS)
        self.assertEqual((r["script"], r["stage"]), (None, "D"))


class MetaTest(unittest.TestCase):
    def test_messenger_by_name_and_date(self):
        self.assertEqual(source_type("PTT-20261103-WA0001.opus", {})[0], "messenger")
        self.assertEqual(recorded_at("PTT-20261103-WA0001.opus", {}), ("2026-11-03", "Dateiname"))

    def test_mp4_creation_time(self):
        info = {"tags": {"creation_time": "2026-11-03T14:22:05.000000Z"}}
        self.assertEqual(recorded_at("x.m4a", info), ("2026-11-03T14:22:05", "eingebettet (creation_time)"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
    def test_bwf_file(self):
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "ZOOM0001_Tr1.WAV"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=1", "-ar", "48000",
                            "-c:a", "pcm_s24le", "-write_bext", "1", "-metadata", "originator=ZOOM F6",
                            "-metadata", "origination_date=2026-11-03", "-metadata", "origination_time=14:22:05",
                            str(wav)], check=True)
            r = describe(wav, SCRIPTS)
        self.assertEqual((r["quelltyp"], r["geraet"]), ("feldrecorder", "ZOOM F6"))
        self.assertEqual((r["aufnahmezeit"], r["zeitquelle"]), ("2026-11-03T14:22:05", "BWF bext"))
        self.assertEqual((r["dauer_s"], r["sample_rate"], r["stufe"]), (1.0, 48000, "D"))


class SessionTest(unittest.TestCase):
    def rep(self, name, ch, inhalt, dauer=600.0, t="2026-11-03T14:22:05"):
        return {"datei": name, "geraet": "ZOOM F6", "quelltyp": "feldrecorder", "aufnahmezeit": t,
                "dauer_s": dauer, "kanaele": ch, "inhalt": inhalt}

    def test_interview_with_atmo(self):
        g = group_sessions([
            self.rep("ZOOM0001_Tr1.WAV", 1, "sprache"), self.rep("ZOOM0001_Tr2.WAV", 1, "sprache"),
            self.rep("ZOOM0001_TrLR.WAV", 2, "atmo"),
            self.rep("ZOOM0002_Tr1.WAV", 1, "sprache", dauer=120.0, t="2026-11-03T16:00:00"),
        ])
        self.assertEqual(len(g), 2)
        self.assertEqual((g[0]["art"], g[0]["atmo"], g[0]["sessions_am_tag_mit_geraet"]),
                         ("interview mehrspurig", ["ZOOM0001_TrLR.WAV"], 2))
        self.assertEqual(g[1]["art"], "einzeln")

    def test_other_day_not_grouped(self):
        g = group_sessions([self.rep("ZOOM0001_Tr1.WAV", 1, "sprache"),
                            self.rep("ZOOM0001_Tr2.WAV", 1, "sprache", t="2026-11-04T14:22:05")])
        self.assertEqual(len(g), 2)


class ContentTest(unittest.TestCase):
    def test_speech_ratio_ignores_no_speech(self):
        segs = [{"start": 0, "end": 30, "text": "Hallo und willkommen"},
                {"start": 30, "end": 60, "text": "Untertitel", "no_speech_prob": 0.9}]
        self.assertEqual(speech_ratio(segs, 100.0), 0.3)
        self.assertEqual(content_kind(0.0, [("Waves, surf", 0.6)]), "atmo")
        self.assertEqual(content_kind(0.0, [("Speech", 0.8)]), "sprache")

    def test_room_hint(self):
        r = room_hint([("Inside, large room or hall", 0.4), ("Reverberation", 0.3)])  # ohne C50: PANNs
        self.assertEqual((r["raum"], r["hall"]), ("Halle oder großem Raum", "stark verhallt"))
        self.assertEqual(room_hint([("Speech", 0.9)])["raum"], None)
        self.assertIsNone(room_hint([]))

    def test_tagger_subprocess(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "python"
            fake.write_text('#!/bin/sh\necho \'{"tags": [["Waves, surf", 0.6]], "brouhaha": {"c50_db": 30.0}}\'\n')
            fake.chmod(0o755)
            old, erkennung.ANALYSE_PYTHON = erkennung.ANALYSE_PYTHON, fake
            try:
                self.assertEqual(erkennung.analyse(Path("x.wav"))["tags"][0], ["Waves, surf", 0.6])
            finally:
                erkennung.ANALYSE_PYTHON = old


class MailTest(unittest.TestCase):
    def test_reads_as_text(self):
        rep = {"datei": "a.wav", "quelltyp": "studio", "inhalt": "sprache", "aufnahmezeit": "2026-11-03",
               "qualitaet": {"note": 4, "abzuege": []}, "abgebrochen": False, "skript": "Folge 12.gdoc", "stufe": "C", "skripttreue": 0.9}
        text = erkennung.mail_text(rep, {"episode_dir": "Schnitt/Folge 12"}, "https://example.org/x")
        self.assertIn("Vermutlich eine Studioaufnahme vom 03.11.2026. Qualität gut. Vollständig. "
                      "Passt zum Skript „Folge 12.gdoc“ und folgt ihm fast wörtlich.", text)
        self.assertIn("Ich habe dir den Ordner angelegt: Schnitt/Folge 12", text)

    def test_script_fidelity(self):
        segs = [{"text": "Hallo und willkommen zur Folge"}]
        self.assertEqual(erkennung.script_fidelity(segs, "Hallo und willkommen zur Folge."), 1.0)
        self.assertIsNone(erkennung.script_fidelity(segs, None))


class QualityTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg fehlt")
    def test_clean_speech_scores_high(self):
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "q.wav"
            # 4 s lauter Ton als "Sprache", danach 4 s leises Rauschen
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=4",
                            "-f", "lavfi", "-i", "anoisesrc=d=4:a=0.001", "-filter_complex",
                            "[0][1]concat=n=2:v=0:a=1", str(wav)], check=True)
            q = quality(erkennung.levels(wav), [{"start": 0, "end": 4, "text": "Hallo Welt"}], None)
        self.assertEqual(q["note"], 5)
        self.assertGreater(q["rauschabstand_db"], 30)

    def test_noisy_and_reverberant(self):
        lv = [(i * 0.5, -30.0) for i in range(8)] + [(4 + i * 0.5, -38.0) for i in range(8)]
        q = quality(lv, [{"start": 0, "end": 4, "text": "Hallo Welt"}], {"hall": "stark verhallt"})
        self.assertEqual((q["note"], q["rauschabstand_db"], q["grundrauschen_dbfs"]), (1, 8.0, -38.0))
        self.assertIn("Grundrauschen", " ".join(erkennung.tips({"qualitaet": q, "inhalt": "sprache"})))

    def test_brouhaha_and_studio_limits(self):
        lv = [(i * 0.5, -20.0) for i in range(8)] + [(4 + i * 0.5, -55.0) for i in range(8)]
        seg = [{"start": 0, "end": 4, "text": "Hallo Welt"}]
        ana = {"brouhaha": {"snr_db": 40.0, "c50_db": 30.0}, "dnsmos": {"ovr": 3.6}}
        self.assertEqual(quality(lv, seg, room_hint([], 30.0), ana)["note"], 5)
        q = quality(lv, seg, room_hint([], 30.0), ana, studio=True)  # -55 dBFS reicht im Studio nicht
        self.assertEqual((q["note"], q["abzuege"]), (4, ["Grundrauschen -55.0 dBFS"]))
        self.assertEqual(room_hint([], 5.0)["hall"], "stark verhallt")

    def test_cut_off(self):
        self.assertTrue(looks_cut_off([{"start": 50, "end": 59.5, "text": "und dann sind wir"}], 60.0))
        self.assertFalse(looks_cut_off([{"start": 50, "end": 59.5, "text": "Das war es."}], 60.0))
        self.assertFalse(looks_cut_off([{"start": 40, "end": 45, "text": "und dann sind wir"}], 60.0))


if __name__ == "__main__":
    unittest.main()
