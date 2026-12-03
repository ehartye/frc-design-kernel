"""Criterion 9: the answers document's field.geometry, each item named in the answers' reference form (term, group,
part_of and copies), never by a row id; a season with no field files answers it as not stated."""

import random
import tempfile
import unittest
from pathlib import Path

from game_model.answers import ANSWERS_VERSION, answers
from game_model.geometry import NO_GEOMETRY
from game_model.snapshots import read_snapshot
from tests.game_model import geometry_yard as yard
from tests.game_model.helpers import example


def ids_named(answer: object, ids: set[str], path: str = "") -> list[str]:
    """The paths in an answer (traces left out) whose text is a row id: what the reference form never prints."""
    if isinstance(answer, dict):
        return [p for k, v in answer.items() if k != "trace" for p in ids_named(v, ids, f"{path}.{k}")]
    if isinstance(answer, list):
        return [p for i, v in enumerate(answer) for p in ids_named(v, ids, f"{path}[{i}]")]
    return [path] if isinstance(answer, str) and answer in ids else []


def geometry_answer(extracted: dict | None = None) -> dict:
    """field.geometry of the invented season, read from a snapshot with its field folder beside it."""
    with tempfile.TemporaryDirectory() as d:
        return answers(read_snapshot(yard.write_season(Path(d), extracted=extracted)))["field"]["geometry"]


def entry(geometry: dict, term: object, alliance: str | None, copy: int = 1) -> dict:
    return next(e for e in geometry["items"] if e["of"].get("term") == term and e["alliance"] == alliance
                and e["copy"] == copy)


class GeometryAnswers(unittest.TestCase):
    def test_each_item_is_named_by_its_reference_never_by_id(self):
        """Catches an item named by its row id, or an unnamed row named bare: every entry names its row as other
        answers do (a term; a FEATURE through its wholes and copies), with its alliance, copy, kind and numbers.
        Control: an entry named by a row id is found by the same search."""
        geometry = geometry_answer()
        season = yard.season()
        self.assertEqual(ids_named(geometry, set(season.rows)), [])
        self.assertEqual(len(geometry["items"]), len(yard.extracted()["items"]) + len(yard.authored()["items"]))
        bin_ = entry(geometry, "bin", "BLUE")
        self.assertEqual(bin_["of"], {"term": "bin", "roles": []})
        self.assertEqual((bin_["kind"], bin_["pieces"][0]["band"]), ("SHAPE", [0.0, 0.9]))
        mouth = next(e for e in geometry["items"] if e["kind"] == "OPENING" and e["alliance"] == "RED")
        self.assertEqual(mouth["of"]["part_of"], [{"term": "bin", "roles": []}])
        self.assertEqual(mouth["through"], [0.0, 0.0, -1.0])
        marker = entry(geometry, "marker", None, 3)
        self.assertEqual((marker["at"], marker["heading"], marker["pitch"]), ([-7.9, -1.0, 0.5], 0.0, 0.0))
        gate = entry(geometry, "gate", "RED")
        self.assertEqual(sorted(gate["configurations"]), ["closed", "open"])
        self.assertEqual(entry(geometry, "dock zone", "BLUE")["of"], {"term": "dock zone"})
        self.assertEqual(geometry["units"], {"length": "m", "angle": "deg"})
        named_by_id = {**bin_, "of": "thing.bin"}
        self.assertEqual(ids_named({"items": [named_by_id]}, set(season.rows)), [".items[0].of"])  # control

    def test_where_an_item_came_from_is_in_its_trace(self):
        """Catches an answer that loses its source, or prints it where a reader of the manual alone could not
        write it: the CAD parts and the cited sources are in the trace, with the row's id. Control: the rest of the
        entry holds neither."""
        geometry = geometry_answer()
        bin_ = entry(geometry, "bin", "BLUE")
        self.assertEqual((bin_["trace"]["rows"], bin_["trace"]["cad_parts"]), (["thing.bin"], ["Yard/Bin [1]"]))
        vault = entry(geometry, "vault", "BLUE")
        self.assertEqual(vault["trace"]["sources"], ["X119"])
        self.assertNotIn("Yard/Bin [1]", str({k: v for k, v in bin_.items() if k != "trace"}))  # control

    def test_the_order_of_the_files_never_shows(self):
        """Catches entries listed in the order the files hold them: shuffled items give the same answer. Control:
        one coordinate changed gives another."""
        shuffled = yard.extracted()
        random.Random(7).shuffle(shuffled["items"])
        self.assertEqual(geometry_answer(shuffled), geometry_answer())
        moved = yard.changed(yard.extracted(), "items.9.at", [7.9, 1.0, 0.6])
        self.assertNotEqual(geometry_answer(moved), geometry_answer())  # control

    def test_a_season_with_no_field_files_answers_not_stated(self):
        """Catches a season with no field files answering an empty list or a missing key: field.geometry is
        {"not_stated": "no field geometry for this season yet"}. Control: with field files it is the geometry."""
        self.assertEqual(answers(example())["field"]["geometry"], {"not_stated": NO_GEOMETRY})
        self.assertEqual(NO_GEOMETRY, "no field geometry for this season yet")
        self.assertIn("items", geometry_answer())  # control

    def test_the_document_version_names_the_new_form(self):
        """Catches field.geometry added without raising the answers document's own version: the version is 2.
        Control: the document carries the version it states."""
        self.assertEqual(ANSWERS_VERSION, 2)
        self.assertEqual(answers(example())["answers_version"], ANSWERS_VERSION)  # control


if __name__ == "__main__":
    unittest.main()
