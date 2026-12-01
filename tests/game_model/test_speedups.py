"""The two speed-ups batch scoring needed (criterion 6): rows indexed by type, and a type check that writes no
reason for the union alternatives that do not fit. Each must give what the slow form gave."""

import unittest

from game_model import *
from game_model.typecheck import fits, problem

from .helpers import example


class TypeIndex(unittest.TestCase):
    def test_of_type_is_the_rows_of_that_type_in_order(self):
        """Catches an index that drops, reorders or shares rows: of_type gives exactly the rows of that type, in
        the season's order, as a new list each time. Control: a subclass's rows are not its base's."""
        s = example()
        for cls in (Award, Limit, Thing, Period):
            self.assertEqual(s.of_type(cls), [r for r in s if type(r) is cls])
        got = s.of_type(Award)
        got.clear()
        self.assertTrue(s.of_type(Award))
        self.assertEqual(s.of_type(Fact), [])  # control: exact type, as before


class Fits(unittest.TestCase):
    def test_fits_agrees_with_problem(self):
        """Catches the fast check and the reasoned one disagreeing on a union, a tuple or a plain type."""
        cases = [(Length(1), Length | Blank), (Blank.NOT_STATED, Length | Blank), (Count(1), Length | Blank),
                 ((Length(1),), tuple[Length, ...]), ((Length(1), Count(2)), tuple[Length, ...]), (3, int),
                 (True, int), ("x", str), ((), tuple[Thing | Zone, ...])]
        for value, t in cases:
            self.assertEqual(fits(value, t), problem(value, t) is None, (value, t))
        self.assertFalse(fits(Count(1), Length | Blank))  # control: a misfit is still refused


if __name__ == "__main__":
    unittest.main()
