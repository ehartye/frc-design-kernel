"""The answers document: one JSON document per season, one section per family, selected by role, measure and stage,
naming things by term, and written so that someone reading only the manual could write the same document."""

import ast
import json
import re
import unittest
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from game_model import *
from game_model.answers import ANSWERS_VERSION, answers
from game_model.answer_values import untraced
from game_model.catalog import MODEL_VERSION
from game_model.cli import run

from .helpers import example, plus, swap

ROOT = Path(__file__).resolve().parents[2]
FAMILIES = ("season", "clock", "limits", "scoring", "supply", "field")


def without(season, *ids):
    return Season([r for r in season if r.id not in ids])


def stated_envelope() -> Season:
    """The example with a perimeter and bumper heights stated instead of NotStated: a frame outline that plays
    PERIMETER, at most 4 m around at the start, an extension of at most 0.3 m beyond it in play, and the bumpers
    between 0 and 0.2 m above the floor."""
    s = example()
    x108, robot, bumpers = s.get("src.x108"), s.get("thing.robot"), s.get("thing.bumpers")
    frame = Thing(id="thing.frame", label="frame outline", term="frame perimeter", sources=(x108,),
                  kind=ThingKind.FEATURE, belongs=Belonging.EACH_ROBOT, copies=Count(1), part_of=(robot,),
                  roles=(PartRole.PERIMETER,))

    def limit(ident, subject, measure, least, most, when, reference=Blank.NOT_APPLICABLE):
        return Limit(id=ident, label=ident, sources=(x108,), subject=subject, measure=measure, basis=Basis.MEASURED,
                     per=(Per.EACH_ITEM,), least=least, most=most, edges=Edges.ALLOWED, or_meets=(),
                     reference=reference, excludes=(), when=when, conditions=(), judged_by=Judge.INSPECTORS,
                     allowance=(), consequences=())
    U = Unbounded.UNBOUNDED
    rows = (frame,
            limit("limit.start-perimeter", frame, Measure.PERIMETER, U, Length(4), (Stage.MATCH_START,)),
            limit("limit.start-reach", robot, Measure.EXTENSION, U, Length(0), (Stage.MATCH_START,), Copy(of=frame, side=Side.OWN)),
            limit("limit.reach", robot, Measure.EXTENSION, U, Length(Fraction(3, 10)), (Stage.WHOLE_MATCH,), Copy(of=frame, side=Side.OWN)),
            limit("limit.start-height", robot, Measure.HEIGHT, U, Length(1), (Stage.MATCH_START,)),
            limit("limit.bumper-top", bumpers, Measure.TOP_ABOVE, U, Length(Fraction(1, 5)), (Stage.WHOLE_MATCH,),
                  Datum.FLAT_FLOOR),
            limit("limit.bumper-bottom", bumpers, Measure.BOTTOM_ABOVE, Length(0), U, (Stage.WHOLE_MATCH,),
                  Datum.FLAT_FLOOR))
    return plus(without(s, *(r.id for r in s.of_type(NotStated))), *rows)


def entry(doc, what):
    return next(e for e in doc["limits"]["envelope"] if e["what"] == what)


def strings(value, skip=("trace",)):
    """Every string in a JSON value, outside the keys in `skip`."""
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in skip for s in strings(v, skip)] + [
            k for k in value if k not in skip]
    if isinstance(value, list):
        return [s for v in value for s in strings(v, skip)]
    return [value] if isinstance(value, str) else []


class Document(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = answers(example())

    def test_one_document_from_the_command(self):
        """Catches the missing command (criterion 1): `answers example --json` gives one document with its format,
        its own version, the model version and one section per family. Control: an unknown family name is not a
        section."""
        doc = json.loads(run(["answers", "example", "--json"]))
        self.assertEqual(doc["format"], "game_model answers")
        self.assertEqual((doc["answers_version"], doc["model_version"]), (ANSWERS_VERSION, MODEL_VERSION))
        self.assertIsInstance(ANSWERS_VERSION, int)
        for family in FAMILIES:
            self.assertIsInstance(doc[family], dict, family)
        self.assertIn("identity", doc)
        self.assertNotIn("rules", doc)  # control
        self.assertEqual(doc, json.loads(json.dumps(self.doc)))

    def test_identity_from_the_seasons_own_content(self):
        """Catches an identity that only an installed name fills, so two documents written from files cannot be told
        apart (F6): a document from a season file names the game's year and each manual's sha256, with no installed
        season (null), and two seasons that differ only in their manual's sha256 or their year differ in identity.
        Control: the same season answers the same identity twice."""
        s = example()
        book = s.get("doc.book")
        self.assertEqual(answers(s)["identity"], {"season": None, "year": 2000, "manuals": [book.sha256]})
        self.assertEqual(answers(s)["identity"], answers(example())["identity"])  # control
        other_manual = swap(s, "doc.book", sha256="0" * 64)
        other_year = swap(s, "game", year=2001)
        self.assertNotEqual(answers(other_manual)["identity"], answers(s)["identity"])
        self.assertNotEqual(answers(other_year)["identity"], answers(s)["identity"])

    def test_text_for_people(self):
        """Catches `answers` without --json printing nothing a person can read. Control: the JSON is not the text."""
        text = run(["answers", "example"])
        self.assertIn("clock", text)
        self.assertRaises(json.JSONDecodeError, json.loads, text)

    def test_season_family(self):
        """Catches the provenance a kickoff needs missing: the manual with its edition, location and digest, and
        the evidence cutoff."""
        season = self.doc["season"]
        manual = [d for d in season["documents"] if d["kind"] == "MANUAL"]
        self.assertEqual(len(manual), 1)
        self.assertEqual(manual[0]["edition"], "1")
        self.assertEqual(manual[0]["location"], "game_model/example_season.py")
        self.assertRegex(manual[0]["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(manual[0]["issued"], "2000-01-01")
        self.assertEqual(season["evidence_cutoff"], "2000-01-01")
        blank = answers(swap(example(), "game", evidence_cutoff=Blank.NOT_STATED))["season"]["evidence_cutoff"]
        self.assertIn("not_stated", blank)  # control: a blank is an explicit entry, never a missing key

    def test_an_undated_edition_says_how_it_is_known(self):
        """Catches a document with no printed issue date, and a season whose cutoff is therefore not stated, answered
        with a bare 'the sources state none': the reason must say that no issue date is printed and that the
        document's sha256 identifies the edition (`explain Document.issued`, `explain Game.evidence_cutoff`).
        Control: a printed date is answered as the date, with no reason."""
        s = swap(swap(example(), "doc.book", issued=Blank.NOT_STATED), "game", evidence_cutoff=Blank.NOT_STATED)
        season = answers(s)["season"]
        for reason in (season["documents"][0]["issued"]["not_stated"], season["evidence_cutoff"]["not_stated"]):
            self.assertIn("no issue date", reason)
            self.assertIn("sha256", reason)
        self.assertEqual(self.doc["season"]["documents"][0]["issued"], "2000-01-01")  # control
        self.assertEqual(self.doc["season"]["evidence_cutoff"], "2000-01-01")  # control

    def test_clock_family(self):
        """Catches a clock a caller must interpret: alliances, robots, the match end, phases with who controls the
        robots (in time order), and windows with the phases they lie in."""
        clock = self.doc["clock"]
        self.assertEqual((clock["alliances"]["si"], clock["robots_per_alliance"]["si"]), (2, 3))
        self.assertEqual(clock["match_end"]["si"], 120)
        self.assertEqual([(p["start"]["si"], p["end"]["si"], p["control"]) for p in clock["phases"]],
                         [(0, 20, "AUTONOMOUS"), (20, 120, "DRIVER_OPERATED")])
        self.assertEqual([(w["start"]["si"], w["end"]["si"]) for w in clock["windows"]], [(20, 50), (100, 120)])
        self.assertEqual([p["start"]["si"] for p in clock["windows"][1]["in_phases"]], [20])

    def test_amounts_are_exact(self):
        """Catches an amount written as a rounded number only: each carries q, si, num, den, base and shown.
        Control: the other height (1.6 m) carries its own fraction, so the exact pair tells amounts apart."""
        height = entry(self.doc, "height in play")["limits"]
        most = sorted(x["most"]["si"] for x in height)
        self.assertEqual(most, [1.2, 1.6])
        one = next(x["most"] for x in height if x["most"]["si"] == 1.2)
        self.assertEqual(set(one), {"q", "si", "num", "den", "base", "shown"})
        self.assertEqual((one["num"], one["den"]), (6, 5))
        other = next(x["most"] for x in height if x["most"]["si"] == 1.6)
        self.assertEqual((other["num"], other["den"]), (8, 5))  # control


class Limits(unittest.TestCase):
    def test_not_stated_from_the_season(self):
        """Catches a NotStated row not reaching the answers: the example says it has no perimeter, so the starting
        perimeter and both extensions are 'not stated' with its reason. Control: the height in play is stated, as
        two Limits (in and out of the dock), each with its conditions and periods."""
        doc = answers(example())
        for what in ("starting perimeter", "extension beyond the perimeter in play", "the robot's perimeter"):
            e = entry(doc, what) if what != "the robot's perimeter" else next(
                r for r in doc["limits"]["roles"] if r["what"] == what)
            self.assertEqual(e["not_stated"], "the rule book defines no frame outline", what)
        height = entry(doc, "height in play")
        self.assertNotIn("not_stated", height)
        self.assertEqual(len(height["limits"]), 2)
        self.assertTrue(all(x["conditions"] and x["when"] for x in height["limits"]))

    def test_forgotten_fact_is_missing_not_not_stated(self):
        """Catches a forgotten fact read as the manual's silence: with no NotStated row and no Limit, the entry is
        'missing', never 'not_stated'. Control: the example's NotStated row gives 'not_stated'."""
        doc = answers(without(example(), "notstated.starting-height"))
        e = entry(doc, "starting height")
        self.assertIn("missing", e)
        self.assertNotIn("not_stated", e)
        self.assertIn("not_stated", entry(answers(example()), "starting height"))

    def test_stated_envelope(self):
        """Catches a stated limit not found by role, measure and stage: the perimeter at the start, the extension
        from the perimeter, both bumper bounds (each with least and most, Unbounded explicit). Control: the example
        without those rows states no starting perimeter, so the entry is found by the rows, not given."""
        self.assertNotIn("limits", entry(answers(example()), "starting perimeter"))  # control
        doc = answers(stated_envelope())
        perimeter = entry(doc, "starting perimeter")["limits"]
        self.assertEqual([(x["most"]["si"], x["least"]) for x in perimeter], [(4, {"unbounded": True})])
        self.assertEqual(perimeter[0]["subject"]["roles"], ["PERIMETER"])
        reach = entry(doc, "extension beyond the perimeter in play")["limits"]
        self.assertEqual(reach[0]["reference"]["roles"], ["PERIMETER"])
        self.assertEqual(reach[0]["most"]["num"], 3)
        bottom = entry(doc, "bumper bottom height in play")["limits"][0]
        self.assertEqual((bottom["least"]["si"], bottom["most"], bottom["reference"]), (0, {"unbounded": True},
                                                                                         "FLAT_FLOOR"))
        self.assertEqual(entry(doc, "bumper top height in play")["limits"][0]["most"]["den"], 5)

    def test_mass_limits_name_what_they_leave_out(self):
        """Catches a mass limit whose exclusions a caller must map to its own parts: they are named by role.
        Control: a bumper mass limit (subject the bumpers) is listed too, by its subject's role."""
        s = example()
        bumper_mass = Limit(id="limit.bumper-mass", label="bumper mass", sources=(s.get("src.x110"),),
                            subject=s.get("thing.bumpers"), measure=Measure.MASS, basis=Basis.MEASURED,
                            per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=Mass(7), edges=Edges.ALLOWED,
                            or_meets=(), reference=Blank.NOT_APPLICABLE, excludes=(), when=(Stage.INSPECTION,),
                            conditions=(), judged_by=Judge.INSPECTORS, allowance=(), consequences=())
        mass = answers(plus(s, bumper_mass))["limits"]["mass"]
        robot = next(m for m in mass if m["subject"]["roles"] == ["ROBOT"])
        self.assertEqual((robot["most"]["si"], [x["roles"] for x in robot["excludes"]]), (50, [["BATTERY"]]))
        self.assertEqual(robot["when"], ["INSPECTION"])
        self.assertTrue(any(m["subject"]["roles"] == ["BUMPERS"] and m["most"]["si"] == 7 for m in mass))

    def test_piece_count_limits(self):
        """Catches a limit on how many pieces a robot may hold left out of the envelope. Control: a count of motors
        (a robot part, not a piece) is not a piece count."""
        s = example()
        held = Limit(id="limit.held", label="held", sources=(s.get("src.x142"),),
                     subject=Copy(of=s.get("ach.crate-controlled"), side=Side.ANY),
                     measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Unbounded.UNBOUNDED,
                     most=Count(2), edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE, excludes=(),
                     when=(s.get("period.opening"),), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                     consequences=())
        counts = answers(plus(s, held))["limits"]["piece_counts"]
        self.assertEqual(len(counts), 1)
        self.assertEqual((counts[0]["most"]["si"], counts[0]["pieces"]), (2, [{"term": "crate"}]))
        self.assertEqual(counts[0]["when"][0]["start"]["si"], 0)
        self.assertEqual(answers(s)["limits"]["piece_counts"], [])  # control


class Families(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = answers(example())

    def test_scoring_for_planning_only(self):
        """Catches scoring internals leaking (a second scorer would grow on them): no grace, credit moment or
        ceiling; and catches a planning fact missing: value, periods, pieces, targets and thresholds by event."""
        awards = self.doc["scoring"]["awards"]
        bins = [a for a in awards if a["term"] == "crate in bin"]
        self.assertEqual(sorted((a["value"]["si"], a["periods"][0]["start"]["si"]) for a in bins), [(3, 20), (5, 0)])
        self.assertEqual(bins[0]["pieces"], [{"term": "crate", "side": "ANY"}])
        self.assertEqual([t["term"] for t in bins[0]["targets"]], ["bin"])
        self.assertEqual(bins[0]["credit_event"], "SENSED")
        self.assertEqual(bins[0]["achievement"], {"term": "crate in bin", "actor": "ALLIANCE", "kind": "EVENT", "states": []})
        full = next(a for a in awards if a["term"] == "full bin")["threshold"]
        self.assertEqual(full["at_least"]["si"], 10)
        self.assertEqual(sorted((o["at_least"]["si"], o["events"]) for o in full["instead"]),
                         [(8, []), (10, [{"level": "FIRST_CHAMPIONSHIP"}]), (12, [{"level": "FIRST_CHAMPIONSHIP"}])])
        keys = set(strings(self.doc["scoring"]))
        for internal in ("until", "reached_by", "any_moment", "assessed", "caps", "each_copy_of"):
            self.assertNotIn(internal, keys)
        self.assertIn("value", keys)  # control: the walk sees keys

    def test_scoring_says_the_states_an_award_needs(self):
        """Catches two awards whose achievements differ only in a state they need (points only during a surge,
        or only for the alliance that led) answering alike, so a planner counts them in every period: the scoring
        entry's achievement lists its state conditions, the state named by term, with whether it must hold.
        Control: an achievement that needs no state lists none, and the same award needing the state not to hold
        answers differently."""
        def surged(doc):
            return next(a for a in doc["scoring"]["awards"] if a["trace"]["rows"][0] == "award.surged-crate")
        self.assertEqual(surged(self.doc)["achievement"]["states"],
                         [{"in_state": {"robot": "ACTOR", "state": {"term": "surge"}, "holds": True}}])
        bins = [a for a in self.doc["scoring"]["awards"] if a["term"] == "crate in bin"]
        self.assertEqual(bins[0]["achievement"]["states"], [])  # control
        s = example()
        test = s.get("ach.surged-crate").test
        other = swap(s, "ach.surged-crate", test=Observed(
            nature=test.nature, judged_by=test.judged_by, involves=test.involves,
            conditions=(InState(robot=Tested.ACTOR, state=s.get("ach.surge"), holds=False),)))
        self.assertNotEqual(untraced(surged(answers(other))), untraced(surged(self.doc)))  # control

    def test_a_limit_says_its_penalties_and_what_it_escalates(self):
        """Catches a limit answered without its consequences, so a further threshold that only raises the cost of
        breaking a stricter rule ('a card from 3 items on', beside 'at most 1 item') reads as a second, looser rule
        and its number as allowed: each limit names the penalties its tiers give, by the Penalty's term, and lists
        the bounds of the stricter Limits it lies beyond (same subject, measure, holders, times, conditions and
        exclusions); the rule itself lists none. Control: a looser limit under other conditions (in the dock)
        escalates nothing."""
        s = example()
        height = s.get("limit.height")
        card = Tier(when=(), applies_if=(), stated="", combine=Combine.REPLACE, officials_choose=False,
                    effects=(Sanction(penalty=s.get("pen.card"), times=Times.ONCE, whom=Whom.VIOLATING_ROBOT),))
        far = replace(height, id="limit.height-far-over", label="far over height", most=Length(Fraction(14, 10)),
                      consequences=(card,))
        entries = {l["trace"]["rows"][0]: l for l in entry(answers(plus(s, far)), "height in play")["limits"]}
        self.assertEqual(entries["limit.height"]["penalties"], [{"term": "major"}, {"term": "minor"},
                                                                {"term": "warning card"}])  # the card any rule costs
        self.assertEqual(entries["limit.height"]["escalates"], [])
        self.assertEqual(entries["limit.height-far-over"]["penalties"], [{"term": "warning card"}])  # its own
        self.assertEqual([(b["most"]["num"], b["most"]["den"]) for b in entries["limit.height-far-over"]["escalates"]],
                         [(6, 5)])
        self.assertEqual(entries["limit.height-in-dock"]["escalates"], [])  # control

    def test_a_limit_names_the_penalties_other_rules_put_on_it(self):
        """Catches a limit answered with only its own tiers' penalties while a CostOnRules prices breaking it
        elsewhere ('every build rule: the match is held until it is met; if not a quick fix, disabled'; 'a card
        for breaking any rule again'), so it reads `penalties: []`: each limit also names, by term, the penalties
        of every CostOnRules that lists it or every rule, and its trace names those rows. Control: a limit no
        CostOnRules lists gets only its own penalties and the card every rule can cost."""
        doc = answers(example())
        mass = doc["limits"]["mass"][0]
        self.assertEqual(mass["penalties"], [{"term": "disabled"}, {"term": "match held"}, {"term": "warning card"}])
        self.assertEqual(sorted(mass["trace"]["rows"]),
                         ["cost.later-violation-card", "cost.robot-rules-when-placed", "limit.mass"])
        height = next(l for l in entry(doc, "height in play")["limits"] if l["trace"]["rows"][0] == "limit.height")
        self.assertEqual(height["penalties"], [{"term": "major"}, {"term": "minor"}, {"term": "warning card"}])

    def test_supply_family(self):
        """Catches the pieces and where they start missing: shape, firmness and sizes; the total and its shares
        (the preload marked); stores with what fills and uses them. Control: a changed total is answered."""
        changed = answers(swap(example(), "supply.crates", most=Count(13)))["supply"]["supplies"]
        self.assertEqual([x["most"]["si"] for x in changed if x["total"]], [13])  # control
        supply = self.doc["supply"]
        crate = supply["pieces"][0]
        self.assertEqual((crate["term"], crate["shape"], crate["firmness"]), ("crate", "CUBE", "RIGID"))
        self.assertEqual(crate["sizes"][0]["value"]["nominal"]["si"], 0.3)
        total = [x for x in supply["supplies"] if x["total"]]
        self.assertEqual([(x["most"]["si"], x["whose"]) for x in total], [(12, "EACH_ALLIANCE")])
        preload = [x for x in supply["supplies"] if x["preload"]]
        self.assertEqual([(x["least"]["si"], x["most"]["si"]) for x in preload], [(0, 1)])
        self.assertEqual(preload[0]["share_of"][0]["at"]["term"], "field")
        self.assertEqual(supply["stores"][0]["most"]["si"], 2)
        self.assertEqual(supply["routes"], [])

    def test_field_family(self):
        """Catches the field's stated facts missing: its size, field things with copies and sizes, zones with form
        and tape, and where a robot starts."""
        field = self.doc["field"]
        self.assertEqual([d["value"]["nominal"]["si"] for d in field["size"]["depth"]], [16])
        self.assertEqual([d["value"]["nominal"]["si"] for d in field["size"]["width"]], [8])
        rack = next(t for t in field["things"] if t["term"] == "slot")
        self.assertEqual((rack["copies"]["si"], rack["belongs"]), (7, "EACH_ALLIANCE"))
        perch = next(t for t in field["things"] if t["term"] == "perch")
        self.assertTrue(any(d["measure"] == "HORIZONTAL_DISTANCE" for d in perch["sizes"]) or any(
            d["measure"] == "HORIZONTAL_DISTANCE" for t in field["things"] for d in t["sizes"]))
        dock = next(z for z in field["zones"] if z["term"] == "dock zone")
        self.assertEqual((dock["form"], dock["tape"], dock["top"]), ("VOLUME", "INCLUDED", {"unbounded": True}))
        start = field["starting"]
        self.assertEqual(len(start), 1)
        self.assertEqual(start[0]["demands"][0]["in_zone"]["test"], "ENTIRELY_IN")
        self.assertNotIn("robot", [t["term"] for t in field["things"]])  # control: robot-side things are not field


class StatesAndUnsettled(unittest.TestCase):
    def test_targets_of_a_state_come_from_its_conditions(self):
        """Catches an award for a state (a climb, a leave, a chain) with no target: the state names its perch, zone
        or slots in its conditions, not in `involves`. Control: an event's target still comes from `involves`."""
        awards = answers(example())["scoring"]["awards"]
        by_term = {a["term"]: a for a in awards if isinstance(a["term"], str)}
        self.assertIn("perch", [t["term"] for t in by_term["on perch"]["targets"]])
        self.assertIn("start zone", [t["term"] for t in by_term["left start zone"]["targets"]])
        self.assertIn("slot", [t["term"] for t in by_term["chain"]["targets"]])
        self.assertEqual(by_term["chain"]["pieces"], [{"term": "crate", "side": "ANY"}])
        self.assertNotIn("posts", [t["term"] for t in by_term["on perch"]["targets"]])  # touching none of: no target
        self.assertEqual([t["term"] for t in by_term["full bin"]["targets"]], [])  # control: a threshold has none

    def test_a_state_built_on_a_state_reaches_its_place(self):
        """Catches a climb defined as 'in the climbing state, and ...' answering no target: a state's InState is
        followed to the place that state names. Control: an event's InState (a crate scored while perched) is a
        condition on who scores, not a place, so it adds no target."""
        s = example()
        x105, perched, main = s.get("src.x105"), s.get("ach.on-perch"), s.get("period.main")
        steady = Achievement(id="ach.steady", label="steady on perch", term="steady", sources=(x105,),
                             actor=Actor.ROBOT, test=Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS,
                                                              involves=(), conditions=(
                                 InState(robot=Tested.ACTOR, state=perched, holds=True),)))
        while_up = Achievement(id="ach.crate-while-perched", label="crate while perched", term="perched crate",
                               sources=(x105,), actor=Actor.ROBOT, test=Observed(
                                   nature=Nature.EVENT, judged_by=Judge.OFFICIALS, involves=(Copy(
                                       of=s.get("piece.crate"), side=Side.ANY), Copy(of=s.get("thing.bin"),
                                                                                     side=Side.OWN)),
                                   conditions=(InState(robot=Tested.ACTOR, state=perched, holds=True),)))
        pay = [Award(id=f"award.{a.id[4:]}", label=a.label, term=a.term, sources=(x105,), achievement=a,
                     value=Points(1), during=(main,), levels=(MatchLevel.QUALIFICATION,), credit_event=e,
                     assessed=k) for a, e, k in (
            (steady, CreditEvent.CHECKED, CheckedAt(at=Instant(120), reached_by=Blank.NOT_APPLICABLE)),
            (while_up, CreditEvent.SENSED, CountedUntil(until=Instant(120))))]
        awards = {a["term"]: a for a in answers(plus(s, *pay))["scoring"]["awards"] if isinstance(a["term"], str)}
        self.assertIn("perch", [t["term"] for t in awards["steady"]["targets"]])
        self.assertEqual([t["term"] for t in awards["perched crate"]["targets"]], ["bin"])  # control

    def test_gaps_and_open_disputes_are_marked(self):
        """Catches a fact a Gap or an unresolved Dispute touches answered as if settled: the example's perch award
        (a Gap: points that grow with height) and a disputed mass limit are marked. Control: an award no gap
        touches is not."""
        s = example()
        awards = answers(s)["scoring"]["awards"]
        perch = next(a for a in awards if a["term"] == "on perch")
        self.assertEqual(perch["unsettled"], ["GAP"])
        self.assertTrue(all("unsettled" not in a for a in awards if a["term"] == "crate in bin"))
        mass = s.get("limit.mass")
        disputed = Dispute(id="dispute.mass", label="mass", sources=(s.get("src.x110"), s.get("src.x118")),
                           about=mass, field_name="most", followed=s.get("src.x110"), overruled=s.get("src.x118"),
                           overruled_says="55 kg", treatment=Treatment.UNRESOLVED, overruled_value=Mass(55))
        entry_ = answers(plus(s, disputed))["limits"]["mass"][0]
        self.assertEqual(entry_["unsettled"], ["DISPUTE"])
        self.assertNotIn("unsettled", answers(s)["limits"]["mass"][0])  # control

    def test_answers_built_on_an_unsettled_row_are_marked(self):
        """Catches an answer marked only by its own rows, so one built on a disputed state or counting a gap-touched
        award reads as settled while `score` withholds it: with an unresolved Dispute about the example's state
        "crate that never touched the floor", the award for a clean crate (whose event involves that state) is
        marked DISPUTE, and the perch bonus (which sums the on-perch award a Gap touches) is marked GAP, each
        naming in its trace the row it rests on. Control: the crate-in-bin awards, built on neither, stay
        unmarked, and without the dispute the clean-crate award is unmarked."""
        s = example()
        state = s.get("ach.crate-never-on-floor")
        disputed = Dispute(id="dispute.never-floor", label="never on the floor", sources=(
            s.get("src.x111"), s.get("src.x105")), about=state, field_name="test", followed=s.get("src.x111"),
            overruled=s.get("src.x105"), overruled_says="any crate", treatment=Treatment.UNRESOLVED,
            overruled_value=Blank.NOT_STATED)

        def by_award(season):
            return {a["trace"]["rows"][0]: a for a in answers(season)["scoring"]["awards"]}
        marked = by_award(plus(s, disputed))
        self.assertEqual(marked["award.clean-crate"].get("unsettled"), ["DISPUTE"])
        self.assertTrue(any("ach.crate-never-on-floor" in w for w in marked["award.clean-crate"]["trace"]["unsettled"]))
        self.assertEqual(marked["award.perch-bonus"].get("unsettled"), ["GAP"])
        self.assertTrue(any("award.on-perch" in w for w in marked["award.perch-bonus"]["trace"]["unsettled"]))
        self.assertNotIn("unsettled", marked["award.bin-main"])  # control
        self.assertNotIn("unsettled", marked["award.bin-opening"])  # control
        self.assertNotIn("unsettled", by_award(s)["award.clean-crate"])  # control


class BlindForm(unittest.TestCase):
    def test_no_row_ids_outside_trace(self):
        """Catches a row id in the compared body: a reader of the manual alone cannot know ids. Control: the trace
        holds them, so the walk would find them there."""
        s = example()
        doc = answers(s)
        body = set(strings(doc))
        self.assertEqual(sorted(body & set(s.rows)), [])
        self.assertTrue(set(strings(doc, skip=())) & set(s.rows))  # control

    def test_order_of_rows_does_not_matter(self):
        """Catches an answer that depends on the order the author wrote rows in. Control: a changed value changes
        the document."""
        s = example()
        self.assertEqual(answers(s), answers(Season(list(reversed(list(s))))))
        self.assertNotEqual(answers(s), answers(swap(s, "award.bin-main", value=Points(4))))


class SeasonNeutral(unittest.TestCase):
    ANSWERS = tuple(sorted(p.name for p in (ROOT / "game_model").glob("answer*.py")))
    """Every answers module, found by name, so a new one is scanned too."""

    def literals(self, path):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(
            n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)}
        return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                and id(n) not in docs]

    def test_answers_code_names_no_row_id(self):
        """Catches answers code that selects a season's row by id (criterion 3): no string in it looks like a row
        id ('kind.name'). Control: the scan finds one in a planted line."""
        id_like = re.compile(r"^[a-z]+\.[a-z0-9][a-z0-9_.\-]*$")
        for name in self.ANSWERS:
            found = [x for x in self.literals(ROOT / "game_model" / name) if id_like.match(x)]
            self.assertEqual(found, [], name)
        self.assertTrue(id_like.match("thing.robot"))  # control

    def test_every_season_through_the_same_code(self):
        """Catches a season the answers code cannot read (criterion 3): each season present answers every family.
        Skipped where a season's converted manual is not present (CI); WP4's snapshots run there. Control: a season
        with no rows answers no phases, so the phases check can fail."""
        self.assertEqual(answers(Season([]))["clock"]["phases"], [])  # control
        files = sorted((ROOT / "seasons").glob("*/season/season.py"))
        present = [f for f in files if (f.parents[1] / "manual" / "manual.md").is_file()]
        if not present:
            self.skipTest("no converted manuals here")
        import sys
        sys.path.insert(0, str(ROOT / "skills" / "season-rules-breakdown" / "references"))
        try:
            for f in present:
                doc = answers(load(str(f)))
                self.assertEqual([k for k in FAMILIES if not isinstance(doc[k], dict)], [], f.parents[1].name)
                self.assertTrue(doc["clock"]["phases"], f.parents[1].name)
        finally:
            sys.path.remove(str(ROOT / "skills" / "season-rules-breakdown" / "references"))


def grouped(s: Season, gid: str, term: str, *members) -> Thing:
    """A named GROUPING of the given rows, written for the field-things tests."""
    return Thing(id=gid, label=term, term=term, sources=s.get("thing.field").sources, kind=ThingKind.GROUPING,
                 belongs=Belonging.SHARED, copies=Blank.NOT_APPLICABLE, part_of=(), members=members)


class FieldThingGroups(unittest.TestCase):
    def test_a_group_of_field_things_and_pieces_is_a_field_thing(self):
        """Catches a group whose members are field things and kinds of piece (a venue: 'the field, the scoring
        pieces, ...') left out of the field things because a piece is not field-side, so the manual's group and its
        term vanish from the field family. Controls: a group of pieces only stays a group of pieces, and a group
        with a robot part is not a field thing."""
        s = example()
        loads = grouped(s, "thing.loads", "loads", s.get("piece.crate"))
        venue = grouped(s, "thing.venue", "venue", s.get("thing.field"), loads, s.get("thing.bin"))
        mixed = grouped(s, "thing.kit", "kit", s.get("thing.field"), s.get("thing.battery"))
        things = [t["term"] for t in answers(plus(s, loads, venue, mixed))["field"]["things"]]
        self.assertIn("venue", things)
        self.assertNotIn("loads", things)  # control: pieces only
        self.assertNotIn("kit", things)  # control: a robot part among the members


if __name__ == "__main__":
    unittest.main()
