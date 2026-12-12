import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from erkennung import describe, match_script, recorded_at, source_type  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
