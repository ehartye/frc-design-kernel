"""The skill's agreement tool (compare_seasons.py) on invented seasons of the example's invented rule book: two
authors who write the same outcomes agree, and each kind of difference is reported exactly where it is."""

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

from game_model import Blank, InState, Instant, Observed, PartRole, PiecePassage, Support, Thing, ThingKind, Touches
from game_model.answers import answers
from game_model.season import Season
from game_model.serial import season_from_json, season_to_json
from game_model.vocab import Judge, Nature, Tested
from game_model.vocab_select import CreditEvent

from . import referee_yard as yard
from .helpers import example, plus, swap

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "skills" / "season-rules-breakdown" / "references" / "compare_seasons.py"
_spec = importlib.util.spec_from_file_location("compare_seasons", TOOL)
cs = importlib.util.module_from_spec(_spec)
_write, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # keep the skill folder free of caches
_spec.loader.exec_module(cs)
sys.dont_write_bytecode = _write

# The example's rule book, read by hand (X104, X105, X107, X108, X110): what a designer claims and a scorer logs,
# by the book's own names, with the results the book gives.
BOOK = [{"page": 1, "lines": "X108"}]
CLAIMS = {"about": "invented designs of the example's robot", "designs": [
    {"design": "inside every limit",
     "claims": [{"subject": "ROBOT", "measure": "HEIGHT", "value": ["1.1", "m"], "when": []},
                {"subject": "ROBOT", "measure": "MASS", "value": ["45", "kg"], "when": ["INSPECTION"],
                 "excludes": ["BATTERY"]}],
     "expected": [{"need": "height in play", "manual": BOOK,  # 1.2 m tall, or 1.6 m in its own dock
                   "verdicts": [{"status": "PASS", "margin": ["0.1", "m"]},
                                {"status": "PASS", "margin": ["0.5", "m"]}]},
                  {"need": "robot mass", "manual": [{"page": 1, "lines": "X110"}],
                   "verdicts": [{"status": "PASS", "margin": ["5", "kg"]}]}]},
    {"design": "too tall and too heavy",
     "claims": [{"subject": "ROBOT", "measure": "HEIGHT", "value": ["1.3", "m"], "when": []},
                {"subject": "ROBOT", "measure": "MASS", "value": ["52", "kg"], "when": ["INSPECTION"],
                 "excludes": ["BATTERY"]}],
     "expected": [{"need": "height in play", "manual": BOOK,
                   "verdicts": [{"status": "FAIL", "margin": ["-0.1", "m"]},
                                {"status": "PASS", "margin": ["0.3", "m"]}]},
                  {"need": "robot mass", "manual": [{"page": 1, "lines": "X110"}],
                   "verdicts": [{"status": "FAIL", "margin": ["-2", "kg"]}]}]}]}
OPENING, MAIN = {"start": 0, "end": 20}, {"start": 20, "end": 120}
EVENTS = [{"level": "REGIONAL_OR_DISTRICT_EVENT"}]


class PassageAgreement(unittest.TestCase):
    def test_an_entry_link_uses_each_authors_field_key(self):
        """Catches an authored stream's earlier field key being left untranslated after resolving the detector."""
        from agreement_streams import _snapshot

        entry = replace(yard.MOUTH, term="Entry mouth")
        detector = replace(yard.TARGET_MOUTH, term="Counting beam")
        season = Season([entry, detector])
        raw = {"t": 12, "events": [{"key": {"name": detector.term, "alliance": "BLUE", "copy": 1}, "piece": "o",
                                    "direction": "FORWARD",
                                    "entry": {"key": {"name": entry.term, "alliance": "BLUE", "copy": 1}, "at": 11}}]}
        for candidate in (season, other_author(season)):
            translated = _snapshot(cs.Names(candidate), raw, "linked passage")["events"][0]
            by_term = {row.term: row.id for row in candidate if getattr(row, "term", None)}
            self.assertEqual(translated["key"], by_term[detector.term] + " blue 1")
            self.assertEqual(translated["entry"], {"key": by_term[entry.term] + " blue 1", "at": 11})
        self.assertIsInstance(raw["events"][0]["entry"]["key"], dict)

    def test_reversing_a_passages_stages_changes_the_answers(self):
        """Catches treating required crossings as an unordered collection or dropping a stage from answers."""
        detector = replace(yard.TARGET_MOUTH, part_of=(yard.GOAL,), term="Counting beam")
        entry = replace(yard.MOUTH, term="Entry mouth")
        route = PiecePassage(entry=yard.own(entry), detector=yard.own(detector), within=yard.GOAL)
        ach = replace(yard.ORB_IN, test=replace(yard.ORB_IN.test, involves=(yard.ORB,), passage=route))
        award = yard._sensed("award.passage", ach, 1, yard.MAIN)

        def shape(passage):
            event = replace(ach, test=replace(ach.test, passage=passage))
            original = Season([replace(award, achievement=event)])
            return cs.bare(answers(original), top=True)

        normal = shape(route)
        self.assertEqual(cs.diff(normal, shape(route)), [])
        reversed_route = replace(route, entry=route.detector, detector=route.entry)
        changes = [path for path, _, _ in cs.diff(normal, shape(reversed_route))]
        self.assertTrue(any(path.endswith(".passage.entry.term") for path in changes), changes)
        self.assertTrue(any(path.endswith(".passage.detector.term") for path in changes), changes)


def side(alliance: str, happened: list, penalties: list = ()) -> dict:
    return {"alliance": alliance, "happened": happened, "penalties": list(penalties)}


LOGS = {"about": "invented matches of the example game", "logs": [
    {"case": "crates in both periods, a robot leaves its start zone, a minor to blue",
     "manual": [{"page": 1, "lines": "X104"}, {"page": 1, "lines": "X105"}, {"page": 1, "lines": "X107"}, BOOK[0]],
     "log": {"level": "QUALIFICATION", "events": EVENTS, "alliances": [
         side("RED", [{"achievement": "crate in bin", "period": OPENING, "count": 2},
                      {"achievement": "crate in bin", "period": MAIN, "count": 3},
                      {"achievement": "left start zone", "period": OPENING, "robot": 1}]),
         side("BLUE", [{"achievement": "crate in bin", "period": MAIN}], [{"penalty": "minor", "robot": 2}])]},
     "expected": {"RED": {"match_points": 24, "ranking_points": 2, "result": "WIN"},  # 10 + 9 + 2 + 3
                  "BLUE": {"match_points": 3, "ranking_points": 0, "result": "LOSS"}}},
    {"case": "a tie at 15",
     "manual": [{"page": 1, "lines": "X104"}, {"page": 1, "lines": "X107"}],
     "log": {"level": "QUALIFICATION", "events": EVENTS, "alliances": [
         side("RED", [{"achievement": "crate in bin", "period": MAIN, "count": 5}]),
         side("BLUE", [{"achievement": "crate in bin", "period": OPENING, "count": 3}])]},
     "expected": {"RED": {"match_points": 15, "ranking_points": 1, "result": "TIE"},
                  "BLUE": {"match_points": 15, "ranking_points": 1, "result": "TIE"}}}]}


def other_author(season):
    """The same rows as another author writes them: every id and label different, the rows in another order."""
    rows = season_to_json(season)
    new = {r["id"]: f"{r['id'].split('.')[0]}.other-{n}" for n, r in enumerate(rows)}

    def renamed(x):
        if isinstance(x, dict):
            return {k: (new[v] if k == "ref" else renamed(v)) for k, v in x.items()}
        return [renamed(v) for v in x] if isinstance(x, list) else x
    out = []
    for n, r in enumerate(rows):
        r = renamed(r)
        r["id"], r["label"] = new[r["id"]], f"another author's words {n}"
        out.append(r)
    return season_from_json(out[::-1])


def resting_start(season, start_id: str, robot_id: str, floor_id: str, support: Support):
    """The invented book plus one more word in X112: each robot starts the match entirely inside its own start
    zone, resting on the floor ('resting on' is support, Support.SOME)."""
    rule = season.get(start_id)
    inside = rule.demands[0]
    return swap(season, start_id, demands=(inside, Touches(
        robot=Tested.ACTOR, part=season.get(robot_id), things=(season.get(floor_id),), excludes=(), via=(), within=(),
        touching=True, support=support)))


def tall_limit(season) -> str:
    """The id of X108's plain height bound, 1.2 m (the other, 1.6 m, holds in the robot's own dock)."""
    return next(r.id for r in season if type(r).__name__ == "Limit" and r.measure.name == "HEIGHT"
                and r.most.si == Fraction(6, 5))


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def anchor(self, season=None, claims=CLAIMS, logs=LOGS, answers_doc=None) -> Path:
        """An anchor folder: the expected answers, and agreement/ with the claims and logs."""
        folder = Path(self.tmp.name) / f"anchor-{len(list(Path(self.tmp.name).iterdir()))}"
        (folder / "agreement").mkdir(parents=True)
        doc = answers_doc if answers_doc is not None else answers(season or example())
        (folder / "answers.json").write_text(json.dumps(doc), encoding="utf-8")
        (folder / "agreement" / "claims.json").write_text(json.dumps(claims), encoding="utf-8")
        (folder / "agreement" / "logs.json").write_text(json.dumps(logs), encoding="utf-8")
        return folder


class Agreement(Fixture):
    def test_duplicate_anchor_labels_cannot_hide_a_case(self):
        """Catches two declared cases with one name when the later case would replace the earlier result."""
        claims = {"designs": [CLAIMS["designs"][0]] * 2}
        logs = {"logs": [LOGS["logs"][0]] * 2}
        for folder, label in ((self.anchor(claims=claims), "design"), (self.anchor(logs=logs), "case")):
            with self.subTest(label=label), self.assertRaisesRegex(cs.AnchorError, f"duplicate {label}"):
                cs.compare(example(), folder)

    def test_two_authors_with_the_same_outcomes_agree(self):
        """Catches a tool that keys anything by row id, label or row order: another author's season with the same
        outcomes would show differences. The anchors are hand-worked from the book, so this also catches a claim
        or log the tool translates or reads wrongly. Controls: every test below that changes one thing."""
        folder = self.anchor()
        b = other_author(example())
        self.assertEqual(cs.compare(example(), folder), [])
        self.assertEqual(cs.compare(b, folder), [])
        self.assertEqual(cs.compare(example(), folder, against=b), [])

    def test_two_seasons_that_cannot_score_a_log_alike_agree(self):
        """Catches a season-to-season comparison that counts the same unscored log as a difference: both seasons
        withhold the perch points the book's own gap touches. Control: against the anchor, which expects points,
        the withheld total is a difference."""
        perch = {"case": "robot 1 on its perch", "log": {"level": "QUALIFICATION", "events": EVENTS, "alliances": [
            side("RED", [{"achievement": "on perch", "period": MAIN, "robot": 1}]), side("BLUE", [])]},
            "expected": {"RED": {"match_points": 6}}}
        found = cs.compare(example(), self.anchor(claims={"designs": []}, logs={"logs": [perch]}),
                           against=other_author(example()))
        self.assertEqual([(d["compared"], d["where"]) for d in found], [("anchor", "complete")])

    def test_an_unexpected_robot_verdict_is_a_difference(self):
        """Catches a robot verdict the tool would silently discard because its selector is absent from the anchor."""
        claims = json.loads(json.dumps(CLAIMS))
        claims["designs"][0]["expected"].pop()
        found = cs.compare(example(), self.anchor(claims=claims))
        self.assertEqual(found, [{"compared": "anchor", "outcome": "robot", "case": "inside every limit",
                                  "where": "robot mass", "expected": [], "got": [["PASS", "5 kg"]]}])
        self.assertEqual(cs.compare(example(), self.anchor()), [])

    def test_unscorable_logs_agree_even_when_the_error_names_different_row_ids(self):
        """Catches a false score difference between two authors when neither author can score the same log."""
        logs = json.loads(json.dumps(LOGS))
        log = logs["logs"][0]
        log["log"]["alliances"][0]["happened"][0]["copy"] = 1
        season = example()
        found = cs.compare(season, self.anchor(logs=logs), against=other_author(season))
        self.assertEqual([(d["compared"], d["outcome"], d["where"]) for d in found],
                         [("anchor", "score", "log")])

    def test_one_support_word_is_exactly_one_difference(self):
        """Catches a tool that compares only the form and the numbers: one word ('resting on' read as a touch),
        with every row, field and number the same, must be reported, and nothing else. Control: the same two
        seasons with the same word agree."""
        def book(season, support):
            robot = next(r.id for r in season if getattr(r, "term", None) == "robot")
            floor = next(r.id for r in season if getattr(r, "term", None) == "floor")
            start = next(r.id for r in season if type(r).__name__ == "Requirement"
                         and any(s.key == "X112" for s in r.sources))
            return resting_start(season, start, robot, floor, support)
        a = book(example(), Support.SOME)
        b = other_author(example())
        folder = self.anchor(a)
        self.assertEqual(cs.compare(book(b, Support.SOME), folder), [])  # control
        found = cs.compare(book(b, Support.CONTACT), folder)
        self.assertEqual(len(found), 1, found)
        self.assertEqual((found[0]["outcome"], found[0]["expected"], found[0]["got"]), ("answers", "SOME", "CONTACT"))
        self.assertIn("field.starting", found[0]["where"])
        self.assertEqual(len(cs.compare(a, folder, against=book(b, Support.CONTACT))), 1)

    def test_a_ceiling_only_score_sees_is_a_score_difference(self):
        """Catches changed totals the anchor or a second season comparison fails to report.

        A 6-point ceiling in place of 60 changes the score alone. The agreeing seasons test is the control.
        """
        b = other_author(example())
        cap = next(r.id for r in b if type(r).__name__ == "Cap" and any(s.key == "X104" for s in r.sources)
                   and "Points" in type(r.most).__name__)
        changed = swap(b, cap, most=type(b.get(cap).most)(6))
        folder = self.anchor()
        found = cs.compare(changed, folder)
        self.assertTrue(found)
        self.assertEqual({d["outcome"] for d in found}, {"score"})
        red = [d for d in found if d["where"] == "RED match_points"]
        self.assertEqual([(d["case"], d["expected"], d["got"]) for d in red],
                         [("crates in both periods, a robot leaves its start zone, a minor to blue", 24, 11),
                          ("a tie at 15", 15, 6)])
        self.assertCountEqual(cs.compare(example(), folder, against=changed),
                              [{**difference, "compared": "against"} for difference in found])

    def test_a_changed_bound_is_a_robot_difference(self):
        """Catches a tool that does not run the claims, or keys verdicts by rule id: 1.25 m in place of 1.2 m
        changes each design's height verdict (and the answer). Control: the first test."""
        b = other_author(example())
        height = tall_limit(b)
        found = cs.compare(swap(b, height, most=type(b.get(height).most)(125, "cm")), self.anchor())
        robot = [d for d in found if d["outcome"] == "robot"]
        self.assertEqual([(d["case"], d["where"]) for d in robot],
                         [("inside every limit", "height in play"), ("too tall and too heavy", "height in play")])
        self.assertEqual(robot[1]["expected"], [["FAIL", "-1/10 m"], ["PASS", "3/10 m"]])
        self.assertEqual(robot[1]["got"], [["FAIL", "-1/20 m"], ["PASS", "3/10 m"]])
        self.assertEqual({d["outcome"] for d in found}, {"robot", "answers"})


class Names(Fixture):
    def test_a_deeming_rule_must_identify_one_row(self):
        """Catches an ambiguous numbered deeming rule that silently chooses whichever row comes first."""
        season = example()
        rule = season.get("req.perch-protection")
        names = cs.Names(season)
        self.assertEqual(names.deeming_rule("X109", "ach.on-perch", "case"), rule.id)
        twice = cs.Names(plus(season, replace(rule, id="req.second-perch-protection")))
        self.assertIsNone(twice.deeming_rule("X109", "ach.on-perch", "case"))
        self.assertEqual([problem["got"] for problem in twice.problems], ["2 rows"])

    def test_a_term_a_season_lacks_or_holds_twice_is_a_difference(self):
        """Catches a tool that drops a log line or claim it cannot name, or names one of two rows at random: a
        term missing from a season, or held by two rows, is a difference of its own (and the totals then differ).
        Control: the first test, where every name is found once."""
        b = other_author(example())
        bin_ = next(r.id for r in b if type(r).__name__ == "Achievement" and r.term == "crate in bin")
        found = cs.compare(swap(b, bin_, term="crate put in the bin"), self.anchor())
        names = [d for d in found if d["outcome"] == "names"]
        self.assertTrue(names and all("crate in bin" in d["where"] and d["got"] == "no row" for d in names))
        self.assertIn("score", {d["outcome"] for d in found})
        left = next(r.id for r in b if type(r).__name__ == "Achievement" and r.term == "chain")
        twice = cs.compare(swap(b, left, term="left start zone"), self.anchor())
        self.assertTrue(any(d["outcome"] == "names" and d["got"] == "2 rows" for d in twice))

    def test_a_role_no_part_plays_is_a_difference(self):
        """Catches claims whose role is silently dropped: a season where no part plays BATTERY cannot read the
        mass claim's exclusion, which is a difference. Control: the first test."""
        b = other_author(example())
        battery = next(r.id for r in b if type(r).__name__ == "Thing" and "BATTERY" in {x.name for x in r.roles})
        found = cs.compare(swap(b, battery, roles=()), self.anchor(claims=CLAIMS, logs={"logs": []}))
        self.assertTrue(any(d["outcome"] == "names" and "BATTERY" in d["where"] for d in found), found)

    def test_a_part_with_no_term_is_named_by_its_whole_or_its_answers_reference(self):
        """Catches a part a designer must name but the manual does not ('the robot, bumpers excluded', a part the
        answers name only by what it is part of): it is found by its whole and what it leaves out, or by the whole
        reference the answers write for it. Control: a season whose part leaves out nothing has no such row."""
        body = {"whole": "ROBOT", "leaves_out": ["BUMPERS"]}
        battery = {"term": "battery", "roles": ["BATTERY"]}  # a named Thing: its term and roles
        claims = {"designs": [{"design": "names", "expected": [], "claims": [
            {"subject": body, "measure": "EXTENSION", "value": ["0", "m"], "when": ["MATCH_START"],
             "reference": "PERIMETER", "excludes": [battery]}]}]}
        b = other_author(example())
        names = lambda s: [d for d in cs.compare(s, self.anchor(claims=claims, logs={"logs": []}))
                           if d["outcome"] == "names"]
        self.assertEqual([d["where"] for d in names(b)], ["claim EXTENSION: reference PERIMETER"])  # no perimeter
        part = next(r.id for r in b if type(r).__name__ == "Thing" and r.leaves_out)
        self.assertIn("ROBOT", [d["where"] for d in names(swap(b, part, leaves_out=()))][0])

    def test_a_numbered_rule_and_part_kind_name_the_same_exception_under_different_parents(self):
        """Catches an unnamed exception that becomes unresolvable when two authors use different parent rows."""
        season = example()
        first = replace(season.get("thing.battery"), id="thing.first-exception", term=Blank.NOT_STATED, roles=())
        second = replace(first, id="thing.second-exception", part_of=(season.get("thing.robot-less-bumpers"),))
        token = {"rule": "X110", "kind": "ROBOT_PART"}
        for part in (first, second):
            names = cs.Names(plus(season, part))
            self.assertEqual(names.row(token, cs.CLAIM_PLACES, "design", "exception"), part.id)
        names = cs.Names(plus(plus(season, first), second))
        self.assertIsNone(names.row(token, cs.CLAIM_PLACES, "design", "exception"))
        self.assertIsNone(names.row({**token, "rule": "X104"}, cs.CLAIM_PLACES, "design", "exception"))
        self.assertEqual([problem["got"] for problem in names.problems], ["2 rows", "no row"])

    def test_a_whole_less_some_parts_is_the_one_that_plays_what_the_whole_plays(self):
        """Catches a name that finds two rows where the manual means one: 'the robot, bumpers excluded' and a part
        of the robot that also leaves out its bumpers but plays a role of its own (as one picked out by place
        plays none of the robot's) are both the robot less its bumpers; the name means the one that is the robot
        in all else, playing what the robot plays. Control: with both playing it, the name is held twice."""
        s = example()
        robot, bumpers = s.get("thing.robot"), s.get("thing.bumpers")
        other = Thing(id="thing.tag-less-bumpers", label="a part of the robot leaving out its bumpers",
                      term=Blank.NOT_STATED, sources=s.get("thing.robot-less-bumpers").sources,
                      kind=ThingKind.ROBOT_PART, belongs=bumpers.belongs, copies=Blank.NOT_APPLICABLE, part_of=(robot,),
                      leaves_out=(bumpers,), roles=(PartRole.LOCATION_TAG,))
        claims = {"designs": [{"design": "names", "expected": [], "claims": [
            {"subject": {"whole": "ROBOT", "leaves_out": ["BUMPERS"]}, "measure": "EXTENSION", "value": ["0", "m"],
             "when": ["MATCH_START"]}]}]}
        folder = self.anchor(claims=claims, logs={"logs": []})
        names = lambda season: [d["got"] for d in cs.compare(season, folder) if d["outcome"] == "names"]
        self.assertEqual(names(plus(s, other)), [])
        self.assertEqual(names(plus(s, replace(other, roles=()))), ["2 rows"])

    def test_a_state_with_no_term_is_listed_with_what_needs_it(self):
        """Catches a log that cannot name a needed state: a state the manual gives no name can be in no
        term-keyed log, so the tool lists it with the achievement that needs it. Control: a state with a term is
        not added, so a log that leaves it out is refused by `score`, a difference."""
        s = example()
        left = s.get("ach.left-start")
        needs = Observed(nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(), conditions=(
            *left.test.conditions, InState(robot=Tested.ACTOR, state=s.get("ach.loaded"), holds=True)))
        unnamed = swap(s, "ach.left-start", test=needs)
        logs = {"logs": [LOGS["logs"][0]]}
        folder = self.anchor(claims={"designs": []}, logs=logs)
        self.assertEqual([d for d in cs.compare(unnamed, folder) if d["outcome"] != "answers"], [])
        named = swap(unnamed, "ach.loaded", term="loaded")
        refused = [d for d in cs.compare(named, folder) if d["outcome"] == "score"]
        self.assertTrue(refused and "loaded" in str(refused[0]["got"]), refused)


class AnswersCompared(Fixture):
    def test_a_missing_answer_key_differs_from_an_explicit_null(self):
        """Catches a missing field where the expected answer explicitly states it does not apply."""
        self.assertEqual(cs.diff({"bound": None}, {}), [("bound", None, {"missing": True})])
        self.assertEqual(cs.diff({"bound": None}, {"bound": None}), [])

    def test_identity_citations_and_geometry_are_left_out(self):
        """Catches a comparison that counts what differs between any two authors by design: the identity (each
        season's own file digests), citations (`manual`, `trace`) and the field's geometry. Control: one changed
        clock value is one difference."""
        doc = json.loads(json.dumps(answers(example())))
        doc["identity"] = {"season": "elsewhere", "year": 1999, "manuals": ["0" * 64]}
        doc["clock"]["manual"] = {"match_end": [{"page": 9, "lines": "1"}]}
        self.assertIn("geometry", doc["field"])  # the season's own answers have a geometry to leave out
        doc["field"]["geometry"] = {"anything": True}
        doc["field"]["things"][0]["manual"] = [{"source": "src.drawing", "printed": "16 m"}]  # a drawing citation
        for award in doc["scoring"]["awards"]:
            award["trace"] = {"rows": ["x"]}
        self.assertEqual(cs.compare(example(), self.anchor(answers_doc=doc, claims={"designs": []},
                                                           logs={"logs": []})), [])
        doc["clock"]["match_end"]["num"] = 121
        found = cs.compare(example(), self.anchor(answers_doc=doc, claims={"designs": []}, logs={"logs": []}))
        self.assertEqual([(d["outcome"], d["where"]) for d in found], [("answers", "clock.match_end")])

    def test_amounts_compare_as_exact_si_fractions(self):
        """Catches a comparison by the unit the author wrote or by a rounded float: 1.2 m written as 120 cm is the
        same answer. Control: 121 cm is a difference."""
        b = other_author(example())
        height = tall_limit(b)
        same = swap(b, height, most=type(b.get(height).most)(120, "cm"))
        self.assertEqual(cs.compare(same, self.anchor(claims={"designs": []}, logs={"logs": []})), [])
        off = swap(b, height, most=type(b.get(height).most)(121, "cm"))
        self.assertTrue(cs.compare(off, self.anchor(claims={"designs": []}, logs={"logs": []})))


class RefereedAgreement(Fixture):
    def test_scoring_support_word_changes_only_the_refereed_case(self):
        """Catches the comparison missing a support requirement in a state paid at a fixed check."""
        ledge = replace(yard.LEDGE, term="ledge")
        support = replace(yard.ON_LEDGE.test.conditions[0], things=(yard.own(ledge),))
        resting = replace(yard.ON_LEDGE, term="on ledge", test=replace(yard.ON_LEDGE.test, conditions=(support,)))
        award = yard._checked("award.on-ledge", resting, 5)
        season = Season([yard.DOC, yard.SRC, yard.GAME, yard.OPENING, yard.MAIN, yard.FIELD, yard.ROBOT, ledge, resting,
                         award, yard.MINOR, yard.TALL])
        wrong = swap(season, resting.id, test=replace(resting.test,
                                                    conditions=(replace(support, support=Support.CONTACT),)))
        folder = Path(self.tmp.name)
        (folder / "agreement").mkdir()
        claims = {"designs": [{"design": "below the height limit",
                               "claims": [{"subject": "ROBOT", "measure": "HEIGHT", "value": ["0.8", "m"]}],
                               "expected": [{"need": "height in play", "verdicts": [
                                   {"status": "PASS", "margin": ["0.2", "m"]}]}]}]}
        log = {"case": "a reached ledge state", "log": {"level": "PLAYOFF", "alliances": [side("RED", []),
               side("BLUE", [{"achievement": "on ledge", "period": {"start": 10, "end": 60}, "robot": 1}])]},
               "expected": {"RED": {"match_points": 0, "result": "LOSS"},
                            "BLUE": {"match_points": 5, "result": "WIN"}}}
        (folder / "agreement" / "claims.json").write_text(json.dumps(claims), encoding="utf-8")
        (folder / "agreement" / "logs.json").write_text(json.dumps({"logs": [log]}), encoding="utf-8")
        stream = {"case": "touches without resting", "manual": BOOK, "watch": ["on ledge"],
                  "match": {"level": "PLAYOFF", "snapshots": [
                      yard.full(0), {"t": 11, "robots": {"B1": yard.robot("B1", touches=[
                          {"other": {"name": "ledge", "alliance": "BLUE", "copy": 1}, "kind": "CONTACT"}])}},
                      {"t": 60}]},
                  "expected": {"credits": [], "changes": [], "violations": [], "totals": {
                      side: {"match_points": 0, "ranking_points": 0, "result": "TIE"} for side in ("RED", "BLUE")}}}
        (folder / "agreement" / "streams.json").write_text(json.dumps({"streams": [stream]}), encoding="utf-8")
        self.assertEqual(cs.compare(season, folder, other_author(season)), [])
        differences = cs.compare(wrong, folder)
        self.assertEqual([(d["outcome"], d["case"]) for d in differences], [("referee", "touches without resting")])
        self.assertEqual(differences[0]["got"]["totals"]["BLUE"]["match_points"], 5)
        self.assertEqual(differences[0]["got"]["changes"], [
            {"state": "on ledge", "holder": "B1", "change": "BEGIN", "at": 11}])
        self.assertEqual(cs.compare(wrong, folder, other_author(wrong)), differences)
        against = cs.compare(season, folder, wrong)
        self.assertEqual([(d["compared"], d["outcome"]) for d in against], [("against", "referee")])
        changed_check = swap(wrong, award.id, assessed=replace(award.assessed, at=Instant(59)))
        shifted = [d for d in cs.compare(wrong, folder, changed_check) if d["compared"] == "against"]
        self.assertEqual([d["where"] for d in shifted], ["credits"])
        self.assertEqual(shifted[0]["expected"]["credits"][0]["checks"], [60])
        self.assertEqual(shifted[0]["got"]["credits"][0]["checks"], [59])
        reached = swap(wrong, award.id, credit_event=CreditEvent.REACHED)
        shared_check = swap(reached, award.id, assessed=replace(award.assessed, at=Instant(59)))
        reached_diff = [d for d in cs.compare(reached, folder, shared_check) if d["compared"] == "against"]
        self.assertEqual([d["where"] for d in reached_diff], ["credits"])
        self.assertEqual(reached_diff[0]["got"]["credits"][0]["checks"], [59])
        early = replace(wrong.get(award.id), id="award.before-contact", assessed=replace(award.assessed, at=Instant(10)))
        both = cs.stream_outcomes(cs.Names(plus(wrong, early)), [stream], cs.number)[stream["case"]][0]
        self.assertEqual(both["credits"][0]["checks"], [60])
        moment = swap(wrong, award.id, assessed=replace(award.assessed, any_moment=True))
        any_time = cs.stream_outcomes(cs.Names(moment), [stream], cs.number)[stream["case"]][0]
        self.assertNotIn("checks", any_time["credits"][0])

        missing_ledge = swap(season, ledge.id, term="different term")
        missing = cs.compare(missing_ledge, folder)
        self.assertEqual([(d["outcome"], d["got"]) for d in missing], [("names", "no row")])
        self.assertIn("B1 touch ledge", missing[0]["where"])

        named_like_a_role = swap(season, resting.id, term="BUMPERS")
        self.assertEqual(cs.Names(named_like_a_role).row("BUMPERS", (cs.Achievement,), stream["case"], "watch"), resting.id)
        stream["watch"] = ["BUMPERS"]
        log["log"]["alliances"][1]["happened"][0]["achievement"] = "BUMPERS"
        (folder / "agreement" / "logs.json").write_text(json.dumps({"logs": [log]}), encoding="utf-8")
        (folder / "agreement" / "streams.json").write_text(json.dumps({"streams": [stream]}), encoding="utf-8")
        self.assertEqual(cs.compare(named_like_a_role, folder), [])

    def test_incomplete_score_keeps_reported_state_changes(self):
        """Catches two incomplete readings silently agreeing despite a changed referee decision."""
        from agreement_streams import _decisions, stream_diffs

        season = yard.season()
        names = cs.Names(season)
        watched = {yard.ON_LEDGE.id: ("on ledge", 60)}
        reading = {"score": {"complete": False, "incomplete": ["an award needs a ruling"]}, "credits": [],
                   "timeline": [], "events": [], "violations": []}
        before = _decisions(names, season, reading, watched, cs.number)
        reading["timeline"].append({"state": yard.ON_LEDGE.id, "holder": "B1", "change": "BEGIN", "at": 10})
        after = _decisions(names, season, reading, watched, cs.number)
        self.assertEqual(after["error"], before["error"])
        self.assertEqual(stream_diffs("ruling pending", [before], [after], cs.number, cs.canon_text)[0]["where"], "changes")

    def test_exact_times_and_unnumbered_violation_sources_survive_projection(self):
        """Catches decimal clock readings disagreeing with equal fractions or a separately built reading's rule."""
        from agreement_streams import _violation, stream_diffs
        from game_model.vocab_docs import SourceKind

        left = {"credits": [{"checks": [17.95], "period": {"start": 0, "end": 17.95}}]}
        right = {"credits": [{"checks": ["359/20"], "period": {"start": 0, "end": "359/20"}}]}
        self.assertEqual(stream_diffs("same time", left, [right], cs.number, cs.canon_text), [])
        self.assertTrue(stream_diffs("different time", left, [{"credits": [{"checks": [18]}]}],
                                     cs.number, cs.canon_text))

        src = replace(yard.SRC, id="src.height-section", kind=SourceKind.SECTION, key="5.4")
        season = swap(plus(yard.season(), src), yard.TALL.id, sources=(src,))
        reading = season_from_json(season_to_json(season))
        rule = _violation(reading, {"rule": yard.TALL.id, "robot": "B1", "alliance": "BLUE",
                                    "begin": 11, "end": 12, "period": yard.MAIN.id}, cs.number)["rule"]
        self.assertEqual(rule, {"type": "Limit", "sources": [{"kind": "SECTION", "key": "5.4"}]})

    def test_bad_stream_input_and_missing_install_exit_with_diagnostics(self):
        """Catches malformed anchor files passing vacuously or crashing the command."""
        folder = Path(self.tmp.name)
        (folder / "agreement").mkdir()
        path = folder / "agreement" / "streams.json"
        match = {"snapshots": [{"t": 0, "robots": []}]}
        expected = {"totals": {}, "credits": [], "violations": [], "changes": []}
        for data in ({"streamz": [1]}, [1], {"streams": [{"case": "bad robots", "watch": ["on ledge"],
                                                       "match": match, "expected": expected}]}):
            with self.subTest(data=data), contextlib.redirect_stderr(io.StringIO()) as stderr:
                path.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(cs.main(["example", "--anchor", str(folder)]), 2)
                self.assertIn("streams.json", stderr.getvalue())
        with patch.object(cs, "installed_names", side_effect=cs.NotInstalled("season package absent")), \
                contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(cs.main(["example", "--anchor", str(folder), "--against", "unknown"]), 2)
            self.assertIn("season package absent", stderr.getvalue())
        match["snapshots"] = [yard.full(0, robots={"B1": yard.robot("B1", touches=[{
            "other": {"name": "ledge", "alliance": 1, "copy": 1}, "kind": "CONTACT"}])})]
        path.write_text(json.dumps({"streams": [{"case": "bad alliance", "watch": ["on ledge"],
                                                 "match": match, "expected": expected}]}), encoding="utf-8")
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            self.assertEqual(cs.main(["example", "--anchor", str(folder)]), 2)
            self.assertIn("needs a field copy with alliance", stderr.getvalue())


class SeasonAnchors(Fixture):
    def test_each_committed_season_passes_its_own_anchors(self):
        """Catches a season amendment, or a change to the model or this tool, that breaks a season's agreement
        anchors (its claims and logs, written from the manual): its committed snapshot must still give every
        expected verdict and total. Control: the same anchors with one expected total changed report exactly
        that total."""
        folders = sorted(f.parent for f in (ROOT / "seasons").glob("*/agreement") if f.is_dir())
        self.assertTrue(folders)
        for folder in folders:
            with self.subTest(season=folder.name):
                season = cs.open_season(str(folder / "snapshot.json"))
                self.assertEqual(cs.compare(season, folder), [])
        folder = folders[0]
        changed = Path(self.tmp.name) / "changed"
        (changed / "agreement").mkdir(parents=True)
        logs = json.loads((folder / "agreement" / "logs.json").read_text(encoding="utf-8"))
        totals = logs["logs"][0]["expected"]["RED"]
        totals["match_points"] += 1
        (changed / "agreement" / "logs.json").write_text(json.dumps(logs), encoding="utf-8")
        found = cs.compare(cs.open_season(str(folder / "snapshot.json")), changed)
        self.assertEqual([(d["outcome"], d["where"], d["expected"] - d["got"]) for d in found],
                         [("score", "RED match_points", 1)])


class CommandLine(Fixture):
    def test_exit_status_and_json(self):
        """Catches a command a caller cannot trust: it exits 0 with no difference and 1 with some, and --json
        gives the differences as data. Control: the changed season exits 1."""
        folder = self.anchor()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cs.main(["example", "--anchor", str(folder), "--json"]), 0)
        self.assertEqual(json.loads(out.getvalue())["differences"], [])
        changed = Path(self.tmp.name) / "changed.json"
        from game_model.snapshots import snapshot_text
        s = swap(example(), "limit.height", most=type(example().get("limit.height").most)(125, "cm"))
        changed.write_text(snapshot_text(s), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cs.main([str(changed), "--anchor", str(folder)]), 1)
        self.assertIn("height in play", out.getvalue())


if __name__ == "__main__":
    unittest.main()
