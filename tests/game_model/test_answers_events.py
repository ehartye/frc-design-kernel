"""Kinds of event named by their level: a word the same in every season (`explain EventLevel`), never the author's
label or a name the manual prints in mixed case. Two thresholds that differ by the level of the event are told
apart in the answers, and `check` asks a level of every kind of event the answers name."""

import json
import unittest
from dataclasses import fields, replace

from game_model import *
from game_model.answer_values import untraced
from game_model.answers import answers
from game_model.validate import validate

from .helpers import example, swap


def problems(season, check):
    return [p for p in validate(season) if p.check == check]


def two_levels() -> Season:
    """The example with a second kind of event, the district title events, and the full bin's threshold set per
    level: 12 at district championships, 14 at the championship (an invented pair, as a manual gives two)."""
    s = example()
    champs = s.get("event.championship")
    district = EventKind(id="event.district-title", label="district title events", sources=champs.sources,
                         level=EventLevel.DISTRICT_CHAMPIONSHIP)
    rows = list(s)
    rows.insert(rows.index(champs) + 1, district)
    s = Season(rows)
    full = s.get("ach.full-bin")
    instead = (OtherThreshold(at_least=Count(12), if_reached=(), events=(s.get("event.district-title"),)),
               OtherThreshold(at_least=Count(14), if_reached=(), events=(s.get("event.championship"),)))
    return swap(s, "ach.full-bin", test=replace(full.test, instead=instead))


def full_bin(doc) -> list:
    return next(a for a in doc["scoring"]["awards"] if a["term"] == "full bin")["threshold"]["instead"]


class KindsOfEventByLevel(unittest.TestCase):
    def test_thresholds_at_two_levels_are_told_apart(self):
        """Catches two thresholds that differ only by the kind of event answered alike ('no name' twice, as when
        the manual prints both names in mixed case): each names its kind by its level. Control: the label changed
        leaves the answers alone; the level changed changes them."""
        s = two_levels()
        by_level = {json.dumps(o["events"]): o["at_least"]["si"] for o in full_bin(answers(s))}
        self.assertEqual(by_level, {json.dumps([{"level": "DISTRICT_CHAMPIONSHIP"}]): 12.0,
                                    json.dumps([{"level": "FIRST_CHAMPIONSHIP"}]): 14.0})
        relabelled = swap(s, "event.district-title", label="x")
        self.assertEqual(untraced(full_bin(answers(relabelled))), untraced(full_bin(answers(s))))  # control
        moved = swap(s, "event.district-title", level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
        self.assertNotEqual(untraced(full_bin(answers(moved))), untraced(full_bin(answers(s))))  # control

    def test_check_asks_a_level_of_each_kind_the_answers_name(self):
        """Catches a kind of event the answers name with no level word (a kind sorted by where it is held, or one
        left not entered): the answers could not tell it from another, so `check` reports it by id. Control: the
        example is clean, and a kind no answer names may have none."""
        self.assertEqual(problems(example(), "needed"), [])  # control
        for blank in (Blank.NOT_APPLICABLE, Blank.NOT_ENTERED):
            found = problems(swap(example(), "event.championship", level=blank), "needed")
            self.assertTrue(any("event.championship" in p.message and "level" in p.message for p in found), found)
        quiet = swap(example(), "event.other", level=Blank.NOT_APPLICABLE)  # no answer names it
        self.assertEqual(problems(quiet, "needed"), [])  # control

    def test_two_kinds_of_one_level_are_reported(self):
        """Catches two kinds of event with one level, which the answers would name alike. Control: two levels pass."""
        self.assertEqual(problems(two_levels(), "term"), [])  # control
        same = swap(two_levels(), "event.district-title", level=EventLevel.FIRST_CHAMPIONSHIP)
        self.assertTrue(any(p.row == "event.district-title" for p in problems(same, "term")))

    def test_a_kind_of_event_has_no_term(self):
        """Catches a second name for a kind of event beside its level (EventKind.term, removed): the level is its
        only identity. Control: the level is a field."""
        self.assertNotIn("term", {f.name for f in fields(EventKind)})
        self.assertIn("level", {f.name for f in fields(EventKind)})  # control


if __name__ == "__main__":
    unittest.main()
