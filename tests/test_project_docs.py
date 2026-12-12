import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from project_docs import build_index, classify, match_plan, parse_plan, plan_check, read_text  # noqa: E402
from report_mail import session_text  # noqa: E402

FIX = ROOT / "benchmarks" / "fixtures"


def index():
    return build_index([(p.name, read_text(p)) for p in sorted(FIX.iterdir())])


class ProjectDocsTest(unittest.TestCase):
    def test_classify_by_name_and_content(self):
        kinds = {d["name"]: d["kind"] for d in index()["documents"]}
        self.assertEqual(kinds, {"Produktionsplan.csv": "plan", "notes_week2.md": "plan",
                                 "Folge_12.txt": "script", "ideas.md": "outline"})
        self.assertEqual(classify("random.txt", "just a sentence"), "other")

    def test_parse_plan(self):
        e = parse_plan("Datum;Gäste;Moderation;Spuren\n07.11.26;Guest B;Host A;2\n")[0]
        self.assertEqual((e["date"], e["planned_tracks"], e["kind"]), ("2026-11-07", 2, "interview"))
        self.assertEqual(e["people"], [{"name": "Host A", "role": "host"}, {"name": "Guest B", "role": "guest"}])

    def test_missing_track_and_names(self):
        rep = {"file": "ZOOM0003_Tr1.WAV", "device": "ZOOM F6", "recorded_at": "2026-11-07T14:05:00",
               "content": "speech", "duration_s": 900.0, "session": {"kind": "single"}, "cut_off": False}
        check = plan_check([rep], match_plan([rep], index()["plan"]))
        self.assertEqual(check["missing"], [{"code": "missing_tracks", "planned": 2, "found": 1}])
        text = session_text([rep], {"episode_dir": "X"}, [""], lang="en", plan=check)
        self.assertIn("The ZOOM F6 files belong to the planned interview at Studio B: Host A's track (Tr1) is there", text)
        self.assertIn("Heads-up: the interview was planned with 2 tracks, only 1 arrived", text)
        self.assertIsNone(match_plan([dict(rep, recorded_at="2026-12-01")], index()["plan"]))


if __name__ == "__main__":
    unittest.main()
