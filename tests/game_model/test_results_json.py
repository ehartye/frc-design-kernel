"""`score` and `robot` as data (--json), robot claims that name part roles, and batch scoring of many logs in one
process with the season and its dispute readings built once."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import asdict
from pathlib import Path
from unittest import mock

from game_model import *
from game_model import batch
from game_model.cli import Stop, run
from game_model.score import MatchLog

from .helpers import EXAMPLE, example, log, happened, main_match, penalty, plus, without_gaps


ROOT = Path(__file__).resolve().parents[2]


def log_json(m: MatchLog) -> dict:
    """A match log in its JSON form (`explain MatchLog`)."""
    na = lambda v: None if isinstance(v, Blank) else v  # noqa: E731
    return {"level": m.level.name, "events": list(m.events), "alliances": [
        {"alliance": a.alliance.name,
         "happened": [{"achievement": h.achievement, "period": na(h.period), "robot": na(h.robot), "count": h.count}
                      for h in a.happened],
         "penalties": [{"penalty": p.penalty, "robot": na(p.robot), "count": p.count} for p in a.penalties]}
        for a in m.alliances]}


def dispute(s: Season) -> Dispute:
    """An open dispute on how the perch setting is judged (as in the scorer-fault tests)."""
    a, b, state = s.get("src.x142"), s.get("src.x105"), s.get("ach.perch-set-high")
    other = Observed(nature=Nature.STATE, judged_by=Judge.FIELD_SYSTEM, involves=state.test.involves)
    return Dispute(id="dispute.setting", label="who sets it", sources=(a, b), about=state, field_name="test",
                   followed=a, overruled=b, overruled_says="the field sets it", treatment=Treatment.UNRESOLVED,
                   overruled_value=other)


class Files(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.folder = Path(self.dir.name)

    def tearDown(self):
        self.dir.cleanup()

    def write(self, name: str, text: str) -> str:
        path = self.folder / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def season_file(self, season: Season) -> str:
        """A snapshot of a changed example season, so the command line can read it."""
        from game_model.snapshots import snapshot_text
        return self.write("season.json", snapshot_text(season))


class ScoreJson(Files):
    def test_score_as_data(self):
        """Catches `score --json` missing or lossy: totals as amounts per alliance, each line with its award's
        term, the result, and the notes (an unpaid period's note among them). Control: the text form stays."""
        season = self.season_file(without_gaps())
        blue = list(main_match().alliances[0].happened) + [happened("ach.left-start", "period.main", robot=3)]
        path = self.write("log.json", json.dumps(log_json(log(blue, list(main_match().alliances[1].happened),
                                                             red_penalties=(penalty("pen.minor", robot=2),)))))
        doc = json.loads(run(["score", season, path, "--json"]))
        self.assertEqual(doc["format"], "game_model score")
        result = doc["readings"][0]
        self.assertIsNone(result["reading"])
        blue_score = result["alliances"]["BLUE"]
        self.assertEqual(blue_score["match_points"]["si"], 79)
        self.assertEqual(blue_score["result"], "WIN")
        self.assertTrue(any(x["term"] == "crate in bin" and x["amount"]["q"] == "Points" for x in blue_score["lines"]))
        self.assertTrue(any("no award pays it" in n for n in blue_score["notes"]), blue_score["notes"])
        self.assertIn("79 match points", run(["score", season, path]))  # control

    def test_incomplete_is_data(self):
        """Catches an incomplete score given as numbers: with the example's gap on perch points, the result names
        the rows that cannot be scored and gives no alliance totals. Control: the same log on the example without
        its gap gives totals and nothing incomplete."""
        path = self.write("log.json", json.dumps(log_json(main_match())))
        result = json.loads(run(["score", "example", path, "--json"]))["readings"][0]
        self.assertEqual(result["alliances"], {})
        self.assertTrue(result["incomplete"])
        whole = json.loads(run(["score", self.season_file(without_gaps()), path, "--json"]))["readings"][0]
        self.assertEqual((sorted(whole["alliances"]), whole["incomplete"]), (["BLUE", "RED"], []))  # control


class Batch(Files):
    def lines(self, *logs):
        return self.write("logs.jsonl", "\n".join(json.dumps(log_json(m)) for m in logs) + "\n")

    def test_every_line_is_scored(self):
        """Catches a batch that scores only the first log, or stops at a bad line (criterion 6): three lines give
        three results in order, the bad one an error naming its line. Control: one log file still gives one
        document."""
        bad = log_json(main_match())
        bad["alliances"][0]["happened"][0]["achievement"] = "ach.no-such"
        path = self.write("logs.jsonl", "\n".join(json.dumps(x) for x in (log_json(main_match()), bad,
                                                                         log_json(main_match()))) + "\n")
        out = [json.loads(x) for x in run(["score", self.season_file(without_gaps()), path, "--json"]).splitlines()]
        self.assertEqual([x["line"] for x in out], [1, 2, 3])
        self.assertIn("error", out[1])
        self.assertEqual(out[0]["readings"][0]["alliances"]["BLUE"]["match_points"]["si"], 79)
        self.assertEqual(out[0]["readings"], out[2]["readings"])
        single = self.write("one.json", json.dumps(log_json(main_match())))
        self.assertEqual(json.loads(run(["score", "example", single, "--json"]))["format"], "game_model score")

    def test_a_batch_with_an_error_line_exits_non_zero(self):
        """Catches a batch that exits 0 when a log was not scored, so a caller checking only the exit code takes it
        as done (F4): `score SEASON LOGS.jsonl` with one bad line prints every line (the good ones scored, the bad
        one its error) and exits 3, with --json and in text. Control: the same batch without the bad line exits 0.
        """
        season = self.season_file(without_gaps())
        good = json.dumps(log_json(main_match()))
        mixed = self.write("mixed.jsonl", "\n".join((good, '{"broken": 1}', good)) + "\n")
        clean = self.write("clean.jsonl", "\n".join((good, good)) + "\n")

        def cli(*args):
            return subprocess.run([sys.executable, "-m", "game_model", "score", *args], cwd=ROOT, capture_output=True,
                                  text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        done = cli(season, mixed, "--json")
        self.assertEqual(done.returncode, 3, done.stderr)
        lines = [json.loads(x) for x in done.stdout.splitlines()]
        self.assertEqual([x["line"] for x in lines], [1, 2, 3])
        self.assertEqual(["error" in x for x in lines], [False, True, False])
        self.assertIn("line 2", done.stderr)
        text = cli(season, mixed)
        self.assertEqual(text.returncode, 3)
        self.assertIn("=== log 3", text.stdout)
        self.assertEqual(cli(season, clean, "--json").returncode, 0)  # control

    def test_a_log_that_cannot_be_read_stops_cleanly(self):
        """Catches a missing or unreadable log file shown as a Python traceback (F5): for a single log and a batch,
        a file that is not there, a folder in its place and bytes that are not UTF-8 each stop with a "log problem"
        message naming the file. Control: a readable log in the same folder scores."""
        season = self.season_file(without_gaps())
        (self.folder / "folder.jsonl").mkdir()
        (self.folder / "folder.json").mkdir()
        for name in ("missing.json", "missing.jsonl", "folder.json", "folder.jsonl", "bytes.json", "bytes.jsonl"):
            if name.startswith("bytes"):
                (self.folder / name).write_bytes(b"\xff\xfe not utf-8")
            with self.subTest(log=name), self.assertRaisesRegex(Stop, rf"log problem.*{name}"):
                run(["score", season, str(self.folder / name), "--json"])
        good = self.write("good.json", json.dumps(log_json(main_match())))
        self.assertIn("readings", json.loads(run(["score", season, good, "--json"])))  # control

    def test_a_log_that_is_not_an_object_stops_cleanly(self):
        """Catches a log whose JSON is not a log object (a list, a number, an alliance or a line that is not an
        object) shown as a Python traceback, and in a batch losing every other line: a single log stops with a "log
        problem" message, in JSON and in text, and in a batch each such line is an error entry while the other
        lines are scored. Control: the good line in the same batch scores 79 for Blue."""
        season = self.season_file(without_gaps())
        good = log_json(main_match())
        bad_alliance = {**good, "alliances": [1, good["alliances"][1]]}
        bad_line = {**good, "alliances": [{**good["alliances"][0], "happened": [2]}, good["alliances"][1]]}
        bad_penalty = {**good, "alliances": [good["alliances"][0], {**good["alliances"][1], "penalties": ["x"]}]}
        shapes = {"list": [1], "number": 7, "text": "log", "alliance": bad_alliance, "line": bad_line,
                  "penalty": bad_penalty}
        for name, raw in shapes.items():
            path = self.write(f"{name}.json", json.dumps(raw))
            for json_flag in (["--json"], []):
                with self.subTest(log=name, json=bool(json_flag)), self.assertRaisesRegex(Stop, "log problem"):
                    run(["score", season, path, *json_flag])
        path = self.write("mixed.jsonl", "\n".join(json.dumps(x) for x in (good, *shapes.values())) + "\n")
        out = [json.loads(x) for x in run(["score", season, path, "--json"]).splitlines()]
        self.assertEqual([x["line"] for x in out], list(range(1, 8)))
        self.assertEqual(["error" in x for x in out], [False] + [True] * 6)
        self.assertTrue(all(x["error"].startswith("log problem") for x in out[1:]))
        self.assertEqual(out[0]["readings"][0]["alliances"]["BLUE"]["match_points"]["si"], 79)  # control

    def test_readings_are_built_once(self):
        """Catches a batch that rebuilds the dispute readings for every log (the cost the probe measured):
        `readings` runs once for three logs, and each result carries both readings. Control: three one-log calls
        build them three times."""
        s = plus(without_gaps(), dispute(without_gaps()))
        logs = [main_match()] * 3
        real = batch.readings
        with mock.patch.object(batch, "readings", side_effect=real) as built:
            results = batch.score_logs(s, logs)
        self.assertEqual(built.call_count, 1)
        self.assertEqual([len(r["readings"]) for r in results], [2, 2, 2])
        self.assertEqual(results[0]["disputed"], ["dispute.setting"])
        with mock.patch.object(batch, "readings", side_effect=real) as built:
            for m in logs:
                batch.score_logs(s, [m])
        self.assertEqual(built.call_count, 3)  # control

    def test_python_function_matches_the_command(self):
        """Catches the Python caller and the command line giving different results for the same logs. Control: a
        log with one line changed gives a result that differs, so the comparison can fail."""
        s = without_gaps()
        path = self.lines(main_match(), main_match())
        from_cli = [json.loads(x) for x in run(["score", self.season_file(s), path, "--json"]).splitlines()]
        from_python = batch.score_logs(s, [main_match(), main_match()])
        for i, (a, b) in enumerate(zip(from_cli, from_python), 1):
            self.assertEqual(a, {"line": i, **json.loads(json.dumps(b))})
        fewer = log([happened("ach.crate-in-bin", "period.main", 2)], [])
        other = batch.score_logs(s, [fewer])[0]
        self.assertNotEqual(from_cli[0], {"line": 1, **json.loads(json.dumps(other))})  # control

    def test_text_batch(self):
        """Catches the text form of a batch hiding which log a result is for. Control: a batch of one log names no
        second."""
        season = self.season_file(without_gaps())
        text = run(["score", season, self.lines(main_match(), main_match())])
        self.assertIn("log 2", text)
        self.assertNotIn("log 2", run(["score", season, self.lines(main_match())]))  # control


class RobotJson(Files):
    def claims(self, items):
        return self.write("claims.json", json.dumps(items))

    def test_robot_as_data(self):
        """Catches `robot --json` missing: each rule's status and margin as an amount, and the needed fact each
        rule answers. Control: the text form stays."""
        path = self.claims([{"subject": "thing.robot", "measure": "HEIGHT", "value": ["1.35", "m"], "when": []}])
        doc = json.loads(run(["robot", "example", path, "--json"]))
        found = {f["rule"]: f for f in doc["readings"][0]["findings"]}
        self.assertEqual(found["limit.height"]["status"], "FAIL")
        self.assertEqual((found["limit.height"]["margin"]["num"], found["limit.height"]["margin"]["den"]), (-3, 20))
        self.assertEqual(found["limit.height"]["answers"], ["height in play"])
        self.assertIsNone(found["req.perch-protection"]["margin"])
        self.assertIn("FAIL", run(["robot", "example", path]))  # control

    def test_claims_name_roles(self):
        """Catches claims that must know a season's ids (Decision 2): a claim's subject and excludes may name a
        part role, which the season's Thing that plays it answers. Control: a role no Thing plays is refused with
        the season's reason."""
        path = self.claims([{"subject": "ROBOT", "measure": "MASS", "value": ["45", "kg"], "when": ["INSPECTION"],
                             "excludes": ["BATTERY"]}])
        found = {f["rule"]: f for f in json.loads(run(["robot", "example", path, "--json"]))["readings"][0]["findings"]}
        self.assertEqual(found["limit.mass"]["status"], "PASS")
        bad = self.claims([{"subject": "ROBOT", "measure": "EXTENSION", "value": ["0.1", "m"], "when": [],
                            "reference": "PERIMETER"}])
        with self.assertRaisesRegex(Stop, "PERIMETER.*frame outline"):
            run(["robot", "example", bad, "--json"])


if __name__ == "__main__":
    unittest.main()
