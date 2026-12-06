"""Run every committed referee stream against its independently worked result."""

import json
import unittest
from pathlib import Path

from game_model.referee import Referee
from game_model.snapshots import read_snapshot


SEASONS = Path(__file__).resolve().parents[2] / "seasons"


def source(path):
    return json.loads(path.read_text(encoding="utf-8"))


class SeasonMatches(unittest.TestCase):
    def test_all_committed_streams_pay_the_worked_result_under_every_reading(self):
        """Catches missing streams or a disagreement with the independently worked scoring totals."""
        snapshots = sorted(SEASONS.glob("*/snapshot.json"))
        self.assertTrue(snapshots)
        for snapshot in snapshots:
            folder = snapshot.parent / "referee"
            expected_files = sorted(folder.glob("*.expected.json"))
            self.assertEqual({source(p)["stream"] for p in expected_files}, {p.name for p in folder.glob("*.jsonl")})
            self.assertTrue(expected_files, snapshot.parent.name)
            ref = Referee(read_snapshot(snapshot))
            for path in expected_files:
                expected = source(path)
                stream = folder / expected["stream"]
                matches = [json.loads(line) for line in stream.read_text(encoding="utf-8").splitlines() if line.strip()]
                self.assertEqual(len(matches), 1, path.name)
                match = matches[0]
                self.assertEqual((match["level"], match["events"]), (expected["level"], expected["events"]))
                result = ref.run(match["snapshots"], match["level"], tuple(match["events"]))
                for reading in result["readings"]:
                    with self.subTest(stream=stream.relative_to(SEASONS), reading=reading["reading"]):
                        self._matches(reading, expected)

    def _matches(self, reading, expected):
        self.assertNotIn("error", reading["score"])
        self.assertEqual(reading["violations"], [])
        event_credits = {(row["piece"], row["at"]): row["credited"] for row in reading["events"]}
        for event in expected.get("event_credits", []):
            self.assertEqual(event_credits.get((event["piece"], event["at"])), event["credited"], event)
        if "credits" in expected:
            names = {row["achievement"] for row in expected["credits"]}
            fields = ("achievement", "alliance", "period", "count")
            actual_credits = [tuple(row[k] for k in fields) for row in reading["credits"] if row["achievement"] in names]
            self.assertCountEqual(actual_credits, [tuple(row[k] for k in fields) for row in expected["credits"]])
        actual = reading["score"]["alliances"]
        for key in ("match_points", "ranking_points", "result"):
            values = {side: row[key] if key == "result" else row[key]["si"] for side, row in actual.items()}
            self.assertEqual(values, expected[key], key)
        other = [values for key, values in expected.items()
                 if key == "other_credit" or (key.endswith("_points") and key not in ("match_points", "ranking_points"))]
        if other:
            self.assertEqual(other, [{side: row["other_credit"]["si"] for side, row in actual.items()}])
