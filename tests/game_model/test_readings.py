"""Unresolved disputes with a typed overruled reading: every calculation is worked under each reading and every
result is reported, marked as disputed. Fixtures: the invented example game."""

import unittest

from game_model import *
from game_model.comply import Claim, check_robot
from game_model.readings import each_reading, readings
from game_model.score import score
from game_model.typecheck import FieldError

from .helpers import happened, log, plus, without_gaps


class Readings(unittest.TestCase):
    def setUp(self):
        self.s = without_gaps()
        self.a, self.b = self.s.get("src.x104"), self.s.get("src.x105")

    def dispute(self, about, field_name, value, treatment=Treatment.UNRESOLVED):
        return Dispute(id="dispute.x", label="x", sources=(self.a, self.b), about=about, field_name=field_name,
                       followed=self.a, overruled=self.b, overruled_says="the other value", treatment=treatment,
                       overruled_value=value)

    def test_score_under_each_reading(self):
        """Catches a regression where score under each reading no longer holds."""
        award = self.s.get("award.bin-main")
        s = plus(self.s, self.dispute(award, "value", award.value + Points(1)))
        two = log([happened("ach.crate-in-bin", "period.main", 2)], [])
        text = each_reading(s, lambda x: score(x, two).text())
        self.assertIn("DISPUTED", text)
        self.assertIn("reading 1 of 2", text)
        per = award.value.si
        self.assertIn(f"BLUE: {Points(2 * per)!r}", text)  # as written
        self.assertIn(f"BLUE: {Points(2 * (per + 1))!r}", text)  # as the overruled source says
        none = log([], [])
        same = each_reading(s, lambda x: score(x, none).text())
        self.assertIn("every reading gives this result", same)  # a dispute that does not change it: one line
        self.assertNotIn("DISPUTED", same)

    def test_untyped_reading_still_refuses(self):
        """Catches a regression where untyped reading still refuses no longer holds."""
        award = self.s.get("award.bin-main")
        s = plus(self.s, self.dispute(award, "value", Blank.NOT_STATED))
        self.assertEqual(readings(s), [])
        self.assertTrue(score(s, log([happened("ach.crate-in-bin", "period.main", 2)], [])).incomplete)
        settled = plus(self.s, self.dispute(award, "value", award.value + Points(1)))
        self.assertTrue(all(not score(x, log([], [])).incomplete for _, x in readings(settled)))  # control

    def test_untold_only_where_the_level_has_such_awards(self):
        """Catches a regression where untold only where the level has such awards no longer holds."""
        full = self.s.get("ach.full-bin")  # its ranking point is given in qualification matches only
        s = plus(self.s, self.dispute(full, "test", Blank.NOT_STATED))
        qual = score(s, log([], []))
        self.assertIn("ranking points", qual.untold)  # control
        playoff = score(s, log([], [], level=MatchLevel.PLAYOFF))
        self.assertNotIn("ranking points", playoff.untold)

    def test_overruled_value_is_typed_as_the_field(self):
        """Catches a regression where overruled value is typed as the field no longer holds."""
        award = self.s.get("award.bin-main")
        with self.assertRaisesRegex(FieldError, "overruled_value"):
            self.dispute(award, "value", Count(4))
        with self.assertRaisesRegex(FieldError, "not valid"):  # a reading the row cannot hold
            self.dispute(award, "levels", ())

    def test_robot_under_each_reading(self):
        """Catches a regression where robot under each reading no longer holds."""
        mass = self.s.get("limit.mass")
        s = plus(self.s, self.dispute(mass, "most", mass.most + Mass(5)))
        claim = [Claim(subject="thing.robot", measure=Measure.MASS, basis=Basis.MEASURED, value=mass.most + Mass(2),
                       when=("INSPECTION",), excludes=("thing.battery",))]
        status = [{f.rule: f.status for f in check_robot(x, claim)}["limit.mass"] for _, x in readings(s)]
        self.assertEqual(status, ["FAIL", "PASS"])
        self.assertEqual({f.rule: f.status for f in check_robot(s, claim)}["limit.mass"], "INCOMPLETE")  # control


if __name__ == "__main__":
    unittest.main()
