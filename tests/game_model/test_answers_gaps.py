"""Facts a remaining consumer reads that the answers once left out: each kind of piece's mass (stated, or not
stated with its reason, never a missing key), the game's name as the manual prints it, and limits on how many pieces
anyone may hold or store (a person or an alliance, not only a robot). Each is shown on an invented season, with a
control."""

import unittest

from game_model import *
from game_model.answers import answers
from game_model.typecheck import FieldError
from game_model.validate import validate

from .helpers import example, plus, swap


def needed(season):
    return [p for p in validate(season) if p.check == "needed"]


def without(season, *ids):
    return Season([r for r in season if r.id not in ids])


def crate_mass_said(s):
    """The example's NotStated row for the crate's mass."""
    return next(n for n in s.of_type(NotStated) if n.piece is s.get("piece.crate"))


def mass(s, ident, of):
    return Dimension(id=ident, label=ident, sources=(s.get("src.x103"),), of=of, measure=Measure.MASS,
                     value=Band(nominal=Mass(2), least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                exactness=Exactness.NOMINAL), reference=Blank.NOT_APPLICABLE)


def crate_entry(s):
    return next(p for p in answers(s)["supply"]["pieces"] if p["term"] == "crate")


class PieceMass(unittest.TestCase):
    def setUp(self):
        self.s = example()

    def test_piece_mass_is_needed(self):
        """Catches a kind of piece whose mass the season neither states nor says it does not: the answers would
        leave its mass out with nothing to tell a forgotten weight from one the manual leaves out. Control: the
        example's NotStated row answers it, and so does a MASS Dimension of the piece or of a group it is in; a
        MASS of a part of the piece does not (a part's weight is not the piece's)."""
        self.assertEqual(needed(self.s), [])  # control
        bare = without(self.s, crate_mass_said(self.s).id)
        found = needed(bare)
        self.assertTrue(any("piece's mass" in p.message and "piece.crate" in p.message for p in found), found)
        crate = self.s.get("piece.crate")
        self.assertEqual(needed(plus(bare, mass(self.s, "dim.crate-mass", crate))), [])
        group = Thing(id="thing.crates", label="crates", term="crates", sources=(self.s.get("src.x103"),),
                      kind=ThingKind.GROUPING, belongs=Belonging.SHARED, copies=Blank.NOT_APPLICABLE,
                      part_of=(), members=(crate,))
        self.assertEqual(needed(plus(bare, group, mass(self.s, "dim.crates-mass", group))), [])
        face = Thing(id="thing.crate-lid", label="crate lid", term=Blank.NOT_STATED, sources=(self.s.get("src.x103"),),
                     kind=ThingKind.FEATURE, belongs=Belonging.SHARED, copies=Blank.NOT_APPLICABLE, part_of=(crate,))
        found = needed(plus(bare, face, mass(self.s, "dim.lid-mass", face)))
        self.assertTrue(any("piece's mass" in p.message for p in found), found)

    def test_a_piece_not_stated_row_must_answer_a_need(self):
        """Catches a NotStated row for a piece that answers nothing (a measure of a piece no need asks for) or
        that contradicts a stated mass. Control: the example's row for the crate's mass is clean."""
        said = crate_mass_said(self.s)
        width = swap(self.s, said.id, measure=Measure.WIDTH)
        self.assertTrue(any(p.row == said.id and "no needed fact" in p.message for p in needed(width)))
        stated = plus(self.s, mass(self.s, "dim.crate-mass", self.s.get("piece.crate")))
        self.assertTrue(any(p.row == said.id and "remove the NotStated row" in p.message for p in needed(stated)))
        self.assertEqual(needed(self.s), [])  # control

    def test_not_stated_names_a_role_or_a_piece(self):
        """Catches a NotStated row that names both a part role and a piece, or a piece with no measure or with a
        stage: it would select two needs or none. Control: a piece with a measure and no role or stage loads."""
        crate = self.s.get("piece.crate")
        NA = Blank.NOT_APPLICABLE

        def row(**kw):
            base = dict(id="notstated.x", label="x", role=NA, measure=Measure.MASS, stage=NA, reason="none given",
                        piece=crate)
            return NotStated(**{**base, **kw})
        for bad in (dict(role=PartRole.ROBOT), dict(measure=NA), dict(stage=Stage.ALWAYS)):
            with self.assertRaises(FieldError, msg=bad):
                row(**bad)
        with self.assertRaises(FieldError):
            row(piece=NA)  # neither a role nor a piece
        self.assertIs(row().piece, crate)  # control

    def test_answers_give_each_piece_its_mass(self):
        """Catches a piece whose mass the answers leave out (Decision 1: never a missing key): the mass is the
        piece's MASS sizes, the NotStated reason, or 'missing' when the season has neither. Control: a stated
        mass answers its amount."""
        entry = crate_entry(self.s)
        self.assertEqual(entry["mass"]["not_stated"], crate_mass_said(self.s).reason)
        self.assertEqual(entry["mass"]["trace"]["rows"], [crate_mass_said(self.s).id])
        bare = without(self.s, crate_mass_said(self.s).id)
        self.assertIn("missing", crate_entry(bare)["mass"])
        stated = crate_entry(plus(bare, mass(self.s, "dim.crate-mass", self.s.get("piece.crate"))))["mass"]
        self.assertEqual([m["value"]["nominal"]["si"] for m in stated], [2])  # control


class GameName(unittest.TestCase):
    def setUp(self):
        self.s = example()

    def test_game_name_is_needed(self):
        """Catches a Game row with no name entered: the answers could not title the game as the manual prints
        it. Control: the example's name, and Blank.NOT_STATED (the sources print none), are clean."""
        self.assertEqual(needed(self.s), [])  # control
        found = needed(swap(self.s, "game", name=Blank.NOT_ENTERED))
        self.assertTrue(any(p.row == "Game.name" for p in found), found)
        self.assertEqual(needed(swap(self.s, "game", name=Blank.NOT_STATED)), [])  # control

    def test_answers_give_the_game_name(self):
        """Catches the game's name left out of the season family, so a reader titles a page from an author's
        label. Control: a name not stated is the explicit not-stated entry."""
        self.assertEqual(answers(self.s)["season"]["game_name"], self.s.get("game").name)
        self.assertIn("not_stated", answers(swap(self.s, "game", name=Blank.NOT_STATED))["season"]["game_name"])


class PieceCountsOnAnyone(unittest.TestCase):
    def test_limits_on_pieces_a_person_or_alliance_holds(self):
        """Catches piece-count limits left out because they bind a person or an alliance, not a robot: how many
        crates a driver may hold, and how many an alliance may keep in its station. Each answers whose count it
        bounds (`per`) in the robots' form. Control: a count of something that is not a piece, per driver, is not
        a piece count."""
        s = example()
        driver, crate, station = s.get("thing.driver"), s.get("piece.crate"), s.get("zone.station")
        held = Achievement(id="ach.crate-held-by-driver", label="crate a driver holds", sources=(s.get("src.x116"),),
                           actor=Actor.PIECE, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                                                            involves=(crate,), conditions=(Touches(
                               robot=Tested.ACTOR, part=crate, things=(Copy(of=driver, side=Side.OWN),), excludes=(),
                               via=(), within=(), touching=True, support=Support.CONTACT),)))
        kept = Achievement(id="ach.crate-in-station", label="crate in a station", sources=(s.get("src.x116"),),
                           actor=Actor.PIECE, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                                                            involves=(crate,), conditions=(InZone(
                               robot=Tested.ACTOR, part=crate, test=ZoneTest.PARTLY_IN,
                               zones=(Copy(of=station, side=Side.OWN),)),)))
        stays = s.get("req.driver-stays")

        def count(ident, subject, per, most):
            return Limit(id=ident, label=ident, sources=(s.get("src.x116"),), subject=subject, measure=Measure.COUNT,
                         basis=Basis.MEASURED, per=per, least=Unbounded.UNBOUNDED, most=Count(most),
                         edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE, excludes=(),
                         when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                         consequences=stays.consequences)
        season = plus(s, held, kept, count("limit.driver-holds", Copy(of=held, side=Side.ANY), (driver,), 2),
                      count("limit.station-keeps", Copy(of=kept, side=Side.ANY), (Per.EACH_ALLIANCE,), 4),
                      count("limit.driver-count", driver, (driver,), 1))
        counts = {e["trace"]["rows"][0]: e for e in answers(season)["limits"]["piece_counts"]}
        self.assertEqual(sorted(counts), ["limit.driver-holds", "limit.station-keeps"])
        per = counts["limit.driver-holds"]["per"]
        self.assertEqual((len(per), per[0]["roles"]), (1, []))  # the driver, by name: not a robot
        self.assertEqual(counts["limit.station-keeps"]["per"], ["EACH_ALLIANCE"])
        self.assertEqual([counts[k]["most"]["si"] for k in sorted(counts)], [2, 4])
        self.assertEqual(counts["limit.driver-holds"]["pieces"], [{"term": "crate"}])
        self.assertIn("penalties", counts["limit.driver-holds"])
        self.assertIn("escalates", counts["limit.driver-holds"])


if __name__ == "__main__":
    unittest.main()
