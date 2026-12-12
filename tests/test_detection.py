import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import detection  # noqa: E402
from detection import (content_kind, describe, group_sessions, looks_cut_off, match_script,  # noqa: E402
                       quality, recorded_at, room_hint, source_type, speech_ratio, tips)
from report_mail import mail_text, session_text  # noqa: E402

SCRIPTS = [{"name": "Episode 12 Station.gdoc"}, {"name": "Episode 13 Airport.gdoc"}]


class MatchTest(unittest.TestCase):
    def test_name_hit_is_stage_c(self):
        r = match_script("Episode 12 Station Take2.wav", SCRIPTS)
        self.assertEqual((r["script"]["name"], r["stage"]), ("Episode 12 Station.gdoc", "C"))

    def test_generic_words_do_not_match(self):
        self.assertIsNone(match_script("Neue Aufnahme 12.m4a", [{"name": "Neue Aufnahme Skript.gdoc"}])["script"])
        self.assertIsNone(match_script("New Recording 12.m4a", SCRIPTS)["script"])

    def test_tie_is_stage_d(self):
        r = match_script("Episode Interview.wav", SCRIPTS)
        self.assertEqual((r["script"], r["stage"], r["reason"]["code"]), (None, "D", "tie"))


class MetaTest(unittest.TestCase):
    def test_messenger_by_name_and_date(self):
        self.assertEqual(source_type("PTT-20261103-WA0001.opus", {})[0], "messenger")
        self.assertEqual(recorded_at("PTT-20261103-WA0001.opus", {}), ("2026-11-03", "file_name"))

    def test_mp4_creation_time(self):
        info = {"tags": {"creation_time": "2026-11-03T14:22:05.000000Z"}}
        self.assertEqual(recorded_at("x.m4a", info), ("2026-11-03T14:22:05", "embedded"))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg missing")
    def test_bwf_file(self):
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "ZOOM0001_Tr1.WAV"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=1", "-ar", "48000",
                            "-c:a", "pcm_s24le", "-write_bext", "1", "-metadata", "originator=ZOOM F6",
                            "-metadata", "origination_date=2026-11-03", "-metadata", "origination_time=14:22:05",
                            str(wav)], check=True)
            r = describe(wav, SCRIPTS)
        self.assertEqual((r["source_type"], r["device"]), ("field_recorder", "ZOOM F6"))
        self.assertEqual((r["recorded_at"], r["time_source"]), ("2026-11-03T14:22:05", "bwf"))
        self.assertEqual((r["duration_s"], r["sample_rate"], r["stage"]), (1.0, 48000, "D"))


class AppTest(unittest.TestCase):
    def test_apps(self):
        cases = {"PTT-20261103-WA0001.opus": ("whatsapp", "messenger"), "AUD-20261103-WA0002.m4a": ("whatsapp", "messenger"),
                 "WhatsApp Audio 2026-11-03 at 14.22.05.ogg": ("whatsapp", "messenger"),
                 "audio_2026-11-03_14-22-05.ogg": ("telegram", "messenger"), "x.oga": ("telegram", "messenger"),
                 "Audio Message.caf": ("imessage", "messenger"), "signal-2026-11-03-142205.m4a": ("signal", "messenger"),
                 "New Recording 3.m4a": ("iphone_memo", "voice_memo"), "Recording_20261103_142205.m4a": ("android_recorder", "voice_memo"),
                 "riverside_guest_raw.wav": ("riverside", "remote"), "GMT20261103-142205_Recording.m4a": ("zoom", "remote"),
                 "ZOOM0001_Tr1.WAV": (None, None)}
        for name, want in cases.items():
            self.assertEqual(detection.source_app(name, {}), want, name)
        self.assertEqual(detection.source_app("x.m4a", {"tags": {"encoder": "com.apple.VoiceMemos (iPhone)"}})[0], "iphone_memo")

    def test_mobile_and_remote_heads_up(self):
        lv = [(i * 0.5, -20.0) for i in range(8)] + [(4 + i * 0.5, -45.0) for i in range(8)]
        seg = [{"start": 0, "end": 4, "text": "Hallo Welt"}]
        self.assertEqual(quality(lv, seg, kind="messenger")["score"], 5)  # -45 dBFS is fine for a phone
        self.assertEqual(quality(lv, seg)["score"], 4)
        long_memo = {"source_type": "messenger", "duration_s": 3600, "content": "speech"}
        self.assertEqual(tips(long_memo), [{"code": "mobile_long", "minutes": 60}])
        reps = [{"file": "riverside_guest.wav", "source_type": "remote", "recorded_at": "2026-11-03T10:00:00",
                 "duration_s": 1800, "tips": [{"code": "remote"}]},
                {"file": "ZOOM0001.WAV", "source_type": "field_recorder", "recorded_at": "2026-11-03T09:58:00", "duration_s": 1850}]
        detection.link_double_enders(reps)
        self.assertEqual(reps[0]["tips"][-1], {"code": "remote_local", "files": ["ZOOM0001.WAV"]})
        text = mail_text(dict(reps[0], source_app="riverside", content="speech"), {"episode_dir": "X"}, "", lang="en")
        self.assertIn("Probably a Riverside remote recording from 2026-11-03.", text)
        self.assertIn("Heads-up: remote interview: check the guest's mic; local recording of the same length found", text)


class BleedTest(unittest.TestCase):
    def test_lead_and_bleed(self):
        # Tr1 talks first (Tr2 hears it 8 dB lower = bleed), then Tr2 talks (Tr1 hears it 25 dB lower = clean)
        tr1 = [(i * 0.5, -20.0) for i in range(10)] + [(5 + i * 0.5, -45.0) for i in range(10)]
        tr2 = [(i * 0.5, -28.0) for i in range(10)] + [(5 + i * 0.5, -20.0) for i in range(10)]
        reps = [{"file": "ZOOM0001_Tr1.WAV", "content": "speech", "_levels": tr1},
                {"file": "ZOOM0001_Tr2.WAV", "content": "speech", "_levels": tr2}]
        mt = detection.multitrack_check(reps)
        self.assertEqual(mt["lead_share"], {"ZOOM0001_Tr1.WAV": 0.5, "ZOOM0001_Tr2.WAV": 0.5})
        self.assertEqual(mt["bleed"], [{"code": "bleed", "source": "ZOOM0001_Tr1.WAV", "tracks": ["ZOOM0001_Tr2.WAV"], "db": 8.0}])


class SessionTest(unittest.TestCase):
    def rep(self, name, ch, content, dur=600.0, t="2026-11-03T14:22:05"):
        return {"file": name, "device": "ZOOM F6", "source_type": "field_recorder", "recorded_at": t,
                "duration_s": dur, "channels": ch, "content": content}

    def test_interview_with_ambience(self):
        g = group_sessions([
            self.rep("ZOOM0001_Tr1.WAV", 1, "speech"), self.rep("ZOOM0001_Tr2.WAV", 1, "speech"),
            self.rep("ZOOM0001_TrLR.WAV", 2, "ambience"),
            self.rep("ZOOM0002_Tr1.WAV", 1, "speech", dur=120.0, t="2026-11-03T16:00:00"),
        ])
        self.assertEqual(len(g), 2)
        self.assertEqual((g[0]["kind"], g[0]["ambience"], g[0]["sessions_same_day_device"]),
                         ("multitrack_interview", ["ZOOM0001_TrLR.WAV"], 2))
        self.assertEqual(g[1]["kind"], "single")

    def test_other_day_not_grouped(self):
        g = group_sessions([self.rep("ZOOM0001_Tr1.WAV", 1, "speech"),
                            self.rep("ZOOM0001_Tr2.WAV", 1, "speech", t="2026-11-04T14:22:05")])
        self.assertEqual(len(g), 2)


class ContentTest(unittest.TestCase):
    def test_speech_ratio_ignores_no_speech(self):
        segs = [{"start": 0, "end": 30, "text": "Hallo und willkommen"},
                {"start": 30, "end": 60, "text": "Untertitel", "no_speech_prob": 0.9}]
        self.assertEqual(speech_ratio(segs, 100.0), 0.3)
        self.assertEqual(content_kind(0.0, [("Waves, surf", 0.6)]), "ambience")
        self.assertEqual(content_kind(0.0, [("Speech", 0.8)]), "speech")

    def test_room_hint(self):
        r = room_hint([("Inside, large room or hall", 0.4), ("Reverberation", 0.3)])  # without C50: PANNs
        self.assertEqual((r["place"], r["reverb"]), ("hall", "very_reverberant"))
        self.assertEqual(room_hint([("Speech", 0.9)])["place"], None)
        self.assertIsNone(room_hint([]))

    def test_analysis_subprocess(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "python"
            fake.write_text('#!/bin/sh\necho \'{"tags": [["Waves, surf", 0.6]], "brouhaha": {"c50_db": 30.0}}\'\n')
            fake.chmod(0o755)
            old, detection.ANALYSIS_PYTHON = detection.ANALYSIS_PYTHON, fake
            try:
                self.assertEqual(detection.analyse(Path("x.wav"))["tags"][0], ["Waves, surf", 0.6])
            finally:
                detection.ANALYSIS_PYTHON = old


class MailTest(unittest.TestCase):
    REP = {"file": "a.wav", "source_type": "studio", "content": "speech", "recorded_at": "2026-11-03",
           "quality": {"score": 4, "deductions": []}, "cut_off": False, "script": "Episode 12.gdoc",
           "stage": "C", "script_fidelity": 0.9}

    def test_reads_as_text(self):
        text = mail_text(self.REP, {"episode_dir": "Edit/Episode 12"}, "https://example.org/x", lang="en")
        self.assertIn("Probably a studio recording from 2026-11-03. Quality good. Complete. "
                      "Matches the script “Episode 12.gdoc” and follows it almost word for word.", text)
        self.assertIn("I created the folder for you: Edit/Episode 12", text)

    def test_german(self):
        rep = dict(self.REP, tips=[{"code": "reverb"}])
        text = mail_text(rep, {"episode_dir": "X"}, "", lang="de")
        self.assertIn("Vermutlich eine Studioaufnahme vom 03.11.2026. Qualität gut. Vollständig.", text)
        self.assertIn("Heads-up: Raum ist deutlich hörbar", text)

    def test_interview_session_update(self):
        g = {"kind": "multitrack_interview", "id": "s1"}
        base = {"device": "ZOOM F6", "recorded_at": "2026-11-07T14:22:05", "duration_s": 600.0, "session": g,
                "script": "Episode 12.gdoc", "stage": "C", "cut_off": False}
        reps = [dict(base, file="ZOOM0001_Tr1.WAV", content="speech", quality={"score": 4, "deductions": []}),
                dict(base, file="ZOOM0001_Tr2.WAV", content="speech", quality={"score": 5, "deductions": []},
                     tips=[{"code": "level_spread"}]),
                dict(base, file="ZOOM0001_TrLR.WAV", content="ambience", cut_off=None)]
        text = session_text(reps, {"episode_dir": "X"}, ["", "", ""], lang="en")
        self.assertIn("Update on the recording from Saturday, 2026-11-07: new files have landed.", text)
        self.assertIn("The ZOOM F6 files belong to an interview: 2 voice tracks are there (Tr1, Tr2), "
                      "and the ambience runs alongside and is complete (TrLR).", text)
        self.assertIn("Quality: Tr1 good, Tr2 very good. Complete.", text)
        self.assertIn("Heads-up: Tr2: voice level varies a lot", text)
        self.assertNotIn("script", text.lower())  # interviews need no script check
        de = session_text([dict(reps[0], duration_s=600.0), reps[1], dict(reps[2], duration_s=300.0)], {}, [], lang="de")
        self.assertIn("Update zur Aufnahme vom Samstag, 07.11.2026", de)
        self.assertIn("aber die Atmo ist kürzer als das Interview (TrLR)", de)

    def test_script_fidelity(self):
        segs = [{"text": "Hallo und willkommen zur Folge"}]
        self.assertEqual(detection.script_fidelity(segs, "Hallo und willkommen zur Folge."), 1.0)
        self.assertIsNone(detection.script_fidelity(segs, None))


class QualityTest(unittest.TestCase):
    SEG = [{"start": 0, "end": 4, "text": "Hallo Welt"}]

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg missing")
    def test_clean_speech_scores_high(self):
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "q.wav"
            # 4 s loud tone as "speech", then 4 s of quiet noise
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=4",
                            "-f", "lavfi", "-i", "anoisesrc=d=4:a=0.001", "-filter_complex",
                            "[0][1]concat=n=2:v=0:a=1", str(wav)], check=True)
            q = quality(detection.levels(wav), self.SEG, None)
        self.assertEqual(q["score"], 5)
        self.assertGreater(q["snr_db"], 30)

    def test_noisy_and_reverberant(self):
        lv = [(i * 0.5, -30.0) for i in range(8)] + [(4 + i * 0.5, -38.0) for i in range(8)]
        q = quality(lv, self.SEG, {"reverb": "very_reverberant"})
        self.assertEqual((q["score"], q["snr_db"], q["noise_floor_dbfs"]), (1, 8.0, -38.0))
        self.assertEqual(tips({"quality": q, "content": "speech"})[0]["code"], "noise_floor")

    def test_brouhaha_and_studio_limits(self):
        lv = [(i * 0.5, -20.0) for i in range(8)] + [(4 + i * 0.5, -55.0) for i in range(8)]
        ana = {"brouhaha": {"snr_db": 40.0, "c50_db": 30.0}, "dnsmos": {"ovr": 3.6}}
        self.assertEqual(quality(lv, self.SEG, room_hint([], 30.0), ana)["score"], 5)
        q = quality(lv, self.SEG, room_hint([], 30.0), ana, kind="studio")  # -55 dBFS is not enough for a studio
        self.assertEqual((q["score"], q["deductions"]), (4, [{"code": "noise_floor", "value": -55.0}]))
        self.assertEqual(room_hint([], 5.0)["reverb"], "very_reverberant")

    def test_cut_off(self):
        self.assertTrue(looks_cut_off([{"start": 50, "end": 59.5, "text": "und dann sind wir"}], 60.0))
        self.assertFalse(looks_cut_off([{"start": 50, "end": 59.5, "text": "Das war es."}], 60.0))
        self.assertFalse(looks_cut_off([{"start": 40, "end": 45, "text": "und dann sind wir"}], 60.0))


if __name__ == "__main__":
    unittest.main()
