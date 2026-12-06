"""The referee: it decides states, scorings and violations from what an engine reports a match did (snapshots), on an
invented season and field (referee_yard.py). Each test names the failure it catches and has a control."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from game_model import Datum, Length, Measure, Season
from game_model.cli import run
from game_model.referee import Referee, RefereeInputError, begin
from tests.game_model import referee_yard as yard

_REFEREES: dict[bool, Referee] = {}


def referee(grace: bool = True) -> Referee:
    """One referee per season variant, held across the tests' matches (as an engine holds it across a study)."""
    if grace not in _REFEREES:
        _REFEREES[grace] = Referee(yard.season(grace), yard.geometry())
    return _REFEREES[grace]


def reading(result: dict) -> dict:
    """The only reading: the invented season has no open dispute."""
    assert len(result["readings"]) == 1 and result["readings"][0]["reading"] is None, result["readings"]
    return result["readings"][0]


def credited(result: dict) -> dict:
    """(achievement, robot or alliance) -> count, from the credits."""
    out: dict = {}
    for c in reading(result)["credits"]:
        key = (c["achievement"], c["robot"] or c["alliance"])
        out[key] = out.get(key, 0) + c["count"]
    return out


def still(robots: dict, end: float = 60.0) -> list:
    """A match where nothing moves: one full snapshot at 0, one at the end (the check at 60 s reads it)."""
    return [yard.full(0.0, robots), yard.full(end, robots)]


class ZonesFromGeometry(unittest.TestCase):
    """Criterion 2: a footprint over a zone's boundary is in or out as the test's own words say."""

    def credits_at(self, x: float) -> dict:
        return credited(referee().run(still({"B1": yard.robot("B1", x, -0.4)})))

    def test_partly_in_by_10_mm(self):
        """Catches PARTLY_IN read from the footprint's centre or corners instead of its area: 10 mm of the footprint
        over the yard's edge (x = 2.0) is partly in, and not entirely in. Control: moved 20 mm out, 10 mm short of
        the edge, it is not in at all."""
        found = self.credits_at(2.01 - 0.8)
        self.assertEqual(found.get(("ach.in-yard", "B1")), 1)
        self.assertNotIn(("ach.all-in-yard", "B1"), found)
        self.assertNotIn(("ach.in-yard", "B1"), self.credits_at(1.99 - 0.8))  # control

    def test_entirely_in_by_10_mm(self):
        """Catches ENTIRELY_IN that accepts a footprint 10 mm over the edge: 10 mm inside the yard's edge is entirely
        in. Control: 10 mm the other way it is partly in only."""
        found = self.credits_at(2.01)
        self.assertEqual(found.get(("ach.all-in-yard", "B1")), 1)
        control = self.credits_at(1.99)
        self.assertNotIn(("ach.all-in-yard", "B1"), control)
        self.assertEqual(control.get(("ach.in-yard", "B1")), 1)

    def test_the_red_copy_is_the_red_robots(self):
        """Catches a zone named Copy(zone, OWN) read as any alliance's copy: a red robot in the blue yard is not in
        its own yard. Control: in the red yard (the blue one turned half way round), it is."""
        blue_yard = credited(referee().run(still({"R1": yard.robot("R1", 2.5, -0.4)})))
        self.assertNotIn(("ach.in-yard", "R1"), blue_yard)
        red_yard = credited(referee().run(still({"R1": yard.robot("R1", -3.5, -0.4)})))
        self.assertEqual(red_yard.get(("ach.in-yard", "R1")), 1)  # control


class SupportIsNotContact(unittest.TestCase):
    """Criterion 3: support versus contact."""

    def ledge(self, kind: str) -> dict:
        touch = {"other": "thing.ledge blue 1", "kind": kind}
        return referee().run(still({"B1": yard.robot("B1", touches=[touch])}))

    def test_support_earns_and_is_marked_asserted(self):
        """Catches a supported state credited on a plain touch: touching the ledge earns nothing. Control: with
        SUPPORT it earns, marked as resting on asserted facts."""
        self.assertNotIn(("ach.on-ledge", "B1"), credited(self.ledge("CONTACT")))
        supported = self.ledge("SUPPORT")
        self.assertEqual(credited(supported).get(("ach.on-ledge", "B1")), 1)
        line = [c for c in reading(supported)["credits"] if c["achievement"] == "ach.on-ledge"]
        self.assertEqual([c["asserted"] for c in line], [True])
        zone_line = [c for c in reading(referee().run(still({"B1": yard.robot("B1", 2.5, -0.4)})))["credits"]
                     if c["achievement"] == "ach.in-yard"]
        self.assertEqual([c["asserted"] for c in zone_line], [False])  # control: a computed place is not asserted


def boost_match(events: list) -> list:
    """B1 sits on the blue pad from 12.0 s to 12.5 s (the boost runs 12-17 s), then leaves; orbs as given."""
    snaps = []
    for k in range(100, 231):
        t = k / 10
        on_pad = 12.0 <= t < 12.5
        here = [e for e in events if abs(e["at"] - t) < 1e-9]
        snaps.append(yard.full(t, {"B1": yard.robot("B1", 0.6, 2.1) if on_pad else yard.robot("B1")},
                               {e["piece"]: yard.orb(6.0, 2.0) for e in here}, events=here))
    return snaps


class TimedStates(unittest.TestCase):
    """Criterion 4: a state with a grace after a timed end."""

    def test_the_grace_credits_after_the_end_and_not_beyond(self):
        """Catches a grace ignored (or unending): the boost ends at 17 s, an orb sensed at 18 s (inside the 2 s grace)
        is boosted and one at 19.5 s is not. Control: without the grace, the orb at 18 s is not boosted."""
        events = [yard.orb_event(18.0, piece="o1"), yard.orb_event(19.5, piece="o2")]
        result = referee().run(boost_match(events))
        found = credited(result)
        self.assertEqual(found.get(("ach.boosted-orb", "BLUE")), 1)
        self.assertEqual(found.get(("ach.orb-in-goal", "BLUE")), 2)
        changes = [(e["change"], e["at"]) for e in reading(result)["timeline"] if e["state"] == "ach.boost"]
        self.assertEqual(changes, [("BEGIN", 12.0), ("END", 17.0)])
        control = credited(referee(grace=False).run(boost_match(events)))
        self.assertNotIn(("ach.boosted-orb", "BLUE"), control)  # control
        self.assertEqual(control.get(("ach.orb-in-goal", "BLUE")), 2)


class ComputedViolations(unittest.TestCase):
    """Criterion 5: a phase-limited violation, with its cost."""

    def tall(self, start: float, stop: float) -> dict:
        snaps = [yard.full(t / 2, {"B1": yard.robot("B1", upright_height_m=1.3 if start <= t / 2 < stop else 0.8)})
                 for t in range(0, 61)]
        return referee().run(snaps)

    def test_too_tall_in_main_costs_and_in_opening_does_not(self):
        """Catches a Limit applied outside its periods, or a violation without its cost: 1.3 m tall in Main breaks
        the 1.0 m limit once, a minor foul worth 3 points to red, in the log. Control: the same height in Opening
        yields nothing."""
        result = self.tall(15.0, 20.0)
        found = reading(result)["violations"]
        self.assertEqual([(v["rule"], v["robot"], v["begin"], v["end"]) for v in found],
                         [("limit.height", "B1", 15.0, 20.0)])
        self.assertEqual(found[0]["cost"]["opponent_points"]["si"], 3)
        blue = [a for a in reading(result)["log"]["alliances"] if a["alliance"] == "BLUE"][0]
        self.assertEqual(blue["penalties"], [{"penalty": "pen.minor", "robot": 1, "count": 1}])
        self.assertEqual(reading(result)["score"]["alliances"]["RED"]["match_points"]["si"], 3)
        control = self.tall(2.0, 8.0)
        self.assertEqual(reading(control)["violations"], [])  # control
        self.assertEqual(reading(control)["score"]["alliances"]["RED"]["match_points"]["si"], 0)

    def test_height_uses_the_upright_measurement_in_every_pose(self):
        """Catch imposing a height foul on a tilted short robot or missing a tall robot tilted the other way."""
        for band, upright_height, violates in (((0.2, 1.5), 0.8, False), ((0.3, 0.9), 1.3, True),
                                                (None, 1.3, True), ((0.0, 1.3), 0.0, False)):
            with self.subTest(band=band, upright_height=upright_height):
                bot = yard.robot("B1", band=band)
                bot["parts"]["ROBOT"]["upright_height_m"] = upright_height
                result = reading(referee().run([yard.full(0), yard.full(12, {"B1": bot})]))
                violations = [v for v in result["violations"] if v["rule"] == "limit.height" and v["robot"] == "B1"]
                self.assertEqual([v["value"] for v in violations], [upright_height] if violates else [])
                self.assertTrue(all(v["asserted"] is False for v in violations))
                self.assertFalse(any(u["test"] == "limit.height" and u["holder"] == "B1"
                                     for u in result["undecided"]))

    def test_height_with_world_band_only_is_undecided(self):
        """Catch converting missing upright evidence into either a foul or a quiet pass from the world band."""
        for band in ((0.2, 1.5), (0.3, 0.9)):
            with self.subTest(band=band):
                bot = yard.robot("B1", band=band)
                bot["parts"]["ROBOT"].pop("upright_height_m", None)
                result = reading(referee().run([yard.full(0), yard.full(12, {"B1": bot})]))
                self.assertFalse(any(v["rule"] == "limit.height" and v["robot"] == "B1"
                                     for v in result["violations"]))
                undecided = [u for u in result["undecided"] if u["test"] == "limit.height" and u["holder"] == "B1"]
                self.assertEqual([(u["fact"], u["first"], u["last"]) for u in undecided], [("measure", 12, 12)])
                self.assertIn("upright height", undecided[0]["missing"])

    def test_height_uses_the_part_role_and_carpet_limits_use_the_world_band(self):
        """Catch reading the whole robot for a part HEIGHT or using upright height for carpet-relative limits."""
        constraints = [
            replace(yard.TALL, id="limit.part-height", subject=yard.BUMPERS, most=Length(250, "mm")),
            replace(yard.TALL, id="limit.carpet-top", subject=yard.BUMPERS, measure=Measure.TOP_ABOVE,
                    reference=Datum.FIELD_CARPET),
            replace(yard.TALL, id="limit.carpet-bottom", subject=yard.BUMPERS, measure=Measure.BOTTOM_ABOVE,
                    reference=Datum.FIELD_CARPET),
        ]
        ref = Referee(Season([*yard.season(), *constraints]), yard.geometry())
        bot = yard.robot("B1")
        bot["parts"]["BUMPERS"] = {"band": [0.8, 1.2], "upright_height_m": 0.2}
        result = reading(ref.run([yard.full(0), yard.full(12, {"B1": bot})]))
        self.assertEqual({v["rule"]: v["value"] for v in result["violations"]}, {"limit.carpet-top": 1.2})
        bot["parts"]["BUMPERS"] = {"band": [1.1, 1.2], "upright_height_m": 0.3}
        control = reading(ref.run([yard.full(0), yard.full(12, {"B1": bot})]))
        self.assertEqual({v["rule"]: v["value"] for v in control["violations"]},
                         {"limit.part-height": 0.3, "limit.carpet-top": 1.2, "limit.carpet-bottom": 1.1})


def moving_match() -> list:
    """A full stream: B1 drives into the yard, R1 rests on its ledge from 30 s, an orb is carried, scored at 20 s and
    taken off the field (null) at 21 s."""
    snaps = []
    for k in range(0, 61):
        t = float(k)
        b1 = yard.robot("B1", min(-0.4 + 0.2 * k, 2.6), -0.4)
        r1 = yard.robot("R1", touches=[{"other": "thing.ledge red 1", "kind": "SUPPORT"}] if t >= 30 else [])
        pieces = {"o1": yard.orb(0.0, 0.0, holder="B2" if 5 <= t < 20 else None)} if t <= 20 else {}
        pieces.update({"o1": None} if t == 21 else {})
        events = [yard.orb_event(20.0, by="B2")] if t == 20 else []
        snaps.append(yard.full(t, {"B1": b1, "R1": r1}, pieces, events))
    return snaps


def sparse(stream: list) -> list:
    """The same stream with only what changed: the first full, then each body whose reported values changed."""
    out, held = [stream[0]], {g: dict(stream[0][g]) for g in ("robots", "pieces")}
    for snap in stream[1:]:
        delta = {"t": snap["t"], "events": snap["events"]}
        for group in ("robots", "pieces"):
            changed = {k: v for k, v in snap[group].items() if v != held[group].get(k)}
            for k, v in changed.items():
                held[group].pop(k) if v is None else held[group].__setitem__(k, v)
            if changed:
                delta[group] = changed
        out.append(delta)
    return out


class SparseEqualsFull(unittest.TestCase):
    def test_sparse_stream_gives_identical_outputs(self):
        """Catches a referee that forgets a body a delta leaves out, or reads an absent body as gone: the same match
        sent full and sparse gives identical outputs. Control: a sparse stream missing one change differs."""
        full = moving_match()
        thin = sparse(full)
        self.assertLess(sum(len(json.dumps(s)) for s in thin), sum(len(json.dumps(s)) for s in full) / 2)
        a, b = referee().run(full), referee().run(thin)
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        broken = [dict(s) for s in thin]
        broken[30] = {k: v for k, v in broken[30].items() if k != "robots"}  # R1 never reported on its ledge
        self.assertNotEqual(json.dumps(referee().run(broken), sort_keys=True),
                            json.dumps(a, sort_keys=True))  # control


class StepwiseEqualsBatch(unittest.TestCase):
    def test_stepwise_and_the_batch_command_agree(self):
        """Catches the stepwise API and `referee` giving different results for the same matches (a held state
        leaking between matches, or a batch path of its own): two matches through begin/step/end and through the
        batch command, in one process, give identical results. Control: the two matches' results differ."""
        matches = [{"level": "QUALIFICATION", "events": [], "snapshots": moving_match()},
                   {"level": "PLAYOFF", "events": [], "snapshots": boost_match([yard.orb_event(18.0)])}]
        stepwise = []
        for m in matches:
            match = begin(yard.season(), yard.geometry(), level=m["level"], events=m["events"])
            for snap in m["snapshots"]:
                match.step(snap)
            stepwise.append(match.end())
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "matches.jsonl"
            path.write_text("\n".join(json.dumps(m) for m in matches), encoding="utf-8")
            lines = [json.loads(x) for x in run(["referee", str(yard.written()), str(path), "--json"]).splitlines()]
        self.assertEqual([x["line"] for x in lines], [1, 2])
        self.assertEqual([{k: v for k, v in x.items() if k != "line"} for x in lines], stepwise)
        self.assertNotEqual(stepwise[0]["readings"], stepwise[1]["readings"])  # control


def shooter(hold_fire: bool) -> tuple[list, int]:
    """A scripted engine: B1 sits on the blue switch 10-20 s and 30-40 s; B2 fires an orb at the blue target at
    k + 0.5 s for k from 10 to 49. With hold_fire it fires only while the referee's last answer says the target is
    lit, applying each answer from its next tick. Returns the referee's result and the shots fired."""
    match, lit, fired = referee().begin(), False, 0
    for k in range(0, 501):
        t = k / 10
        on_switch = 10 <= t < 20 or 30 <= t < 40
        events = []
        if k % 10 == 5 and 10 <= t < 50 and (lit or not hold_fire):
            fired += 1
            events.append(yard.orb_event(t, mouth="thing.target-mouth blue 1", piece=f"o{k}", by="B2"))
        snap = yard.full(t, {"B1": yard.robot("B1", 0.6, -2.9) if on_switch else yard.robot("B1")},
                         {e["piece"]: yard.orb(6.0, -2.0) for e in events}, events=events)
        for change in match.step(snap)["readings"][0]["changes"]:
            if change["state"] == "ach.lit" and change["holder"] == "BLUE":
                lit = change["change"] in ("BEGIN", "RESUME")
    return match.end(), fired


class StateBackToTheEngine(unittest.TestCase):
    def test_hold_fire_scores_only_while_lit_and_the_control_is_paid_nothing_unlit(self):
        """Catches state changes the engine cannot act on, or a referee that pays by the engine's belief: the engine
        holding fire while the target is unlit fires 20 shots, all paid 3 points. Control: an engine ignoring the
        state fires 40; the 20 unlit shots are listed as events the referee paid nothing for."""
        held, fired = shooter(hold_fire=True)
        self.assertEqual(fired, 20)
        self.assertEqual(credited(held).get(("ach.lit-shot", "BLUE")), 20)
        self.assertEqual(reading(held)["score"]["alliances"]["BLUE"]["match_points"]["si"], 60)
        ignored, fired = shooter(hold_fire=False)
        self.assertEqual(fired, 40)
        self.assertEqual(credited(ignored).get(("ach.lit-shot", "BLUE")), 20)  # control
        unpaid = [e for e in reading(ignored)["events"] if not e["credited"]]
        self.assertEqual(len(unpaid), 20)
        self.assertTrue(all(20 <= e["at"] < 30 or e["at"] >= 40 for e in unpaid))


class UndecidedTestsAreListed(unittest.TestCase):
    def test_a_missing_height_is_named_and_earns_nothing(self):
        """Catches a test the snapshot cannot decide dropped without notice (or credited): with no height band, the
        robot entirely over the lift's outline earns nothing, and the output names the state and the missing
        height. Control: with its band (0.4-1.0 m, inside 0.3-5 m) it is credited and nothing is listed for it."""
        bare = referee().run(still({"B1": yard.robot("B1", 5.1, -2.9, band=None)}))
        self.assertNotIn(("ach.on-lift", "B1"), credited(bare))
        listed = [u for u in reading(bare)["undecided"] if u["test"] == "ach.on-lift"]
        self.assertEqual([(u["holder"], u["fact"]) for u in listed], [("B1", "conditions.1")])
        self.assertIn("height", listed[0]["missing"])
        banded = referee().run(still({"B1": yard.robot("B1", 5.1, -2.9, band=(0.4, 1.0))}))
        self.assertEqual(credited(banded).get(("ach.on-lift", "B1")), 1)  # control
        self.assertEqual([u for u in reading(banded)["undecided"] if u["holder"] == "B1"], [])


class SnapshotFormat(unittest.TestCase):
    def test_invalid_upright_measurements_name_the_part_field(self):
        """Catch invalid upright heights leaking into a comparison or a valid scalar being rejected."""
        match = referee().begin()
        for bad in (-0.1, float("inf"), float("nan"), True, "1.2", 10 ** 400):
            with self.subTest(bad=bad), self.assertRaisesRegex(
                RefereeInputError, r"parts\.ROBOT\.upright_height_m:.*(finite nonnegative|not a number)"
            ):
                bot = yard.robot("B1")
                bot["parts"]["ROBOT"]["upright_height_m"] = bad
                match.step(yard.full(0, {"B1": bot}))
        bot["parts"]["ROBOT"]["upright_height_m"] = 1
        match.step(yard.full(0, {"B1": bot}))

    def test_events_name_existing_owned_copies_and_stay_in_the_snapshot_interval(self):
        """Catches impossible field copies and events outside the tick; a valid retry must still count."""
        match = referee().begin()
        match.step(yard.full(0))
        match.step({"t": 10})
        for key, when, message in (("thing.goal-mouth blue 999", 12, "copy"),
                                   ("thing.goal-mouth none 1", 12, "alliance"),
                                   ("thing.goal-mouth blue 1", 20, "snapshot.events.*at"),
                                   ("thing.goal-mouth blue 1", 10, "snapshot.events.*at"),
                                   ("thing.goal-mouth blue 1", 9, "snapshot.events.*at")):
            with self.subTest(key=key, when=when):
                tick = {"t": 12, "pieces": {"orb": yard.orb()}, "events": [yard.orb_event(when, key, "orb")]}
                with self.assertRaisesRegex(RefereeInputError, message):
                    match.step(tick)
        match.step({"t": 12, "pieces": {"orb": yard.orb()},
                    "events": [yard.orb_event(11, piece="orb"), yard.orb_event(12, piece="orb")]})
        self.assertEqual(credited(match.end()).get(("ach.orb-in-goal", "BLUE")), 2)

    def test_an_authored_event_place_uses_its_numbered_copy(self):
        """Catches replacing authored numbering with the quantity of copies in the rule book."""
        from dataclasses import replace
        geometry = yard.geometry()
        item = next(i for i in geometry.items if i.alliance.name == "BLUE")
        geometry = replace(geometry, items=(*geometry.items, replace(item, of=yard.MOUTH.id, copy=3)))
        ref = Referee(yard.season(), geometry)
        match = ref.begin()
        match.step(yard.full(0))
        with self.assertRaisesRegex(RefereeInputError, "existing field copy"):
            match.step(yard.full(12, pieces={"o1": yard.orb()}, events=[yard.orb_event(12)]))
        match.step(yard.full(12, pieces={"o1": yard.orb()}, events=[yard.orb_event(12, "thing.goal-mouth blue 3")]))
        self.assertEqual(credited(match.end()).get(("ach.orb-in-goal", "BLUE")), 1)

    def test_an_unknown_or_misplaced_fact_is_refused(self):
        """Catches a snapshot fact the referee would silently ignore (a misspelt key, a delta before a full
        snapshot, a key naming no row): each is refused, naming the place. Control: the same snapshot spelt right
        is taken."""
        match = referee().begin()
        with self.assertRaisesRegex(RefereeInputError, "robots.B1.slott"):
            bad = yard.full(0.0)
            bad["robots"]["B1"]["slott"] = 1
            match.step(bad)
        with self.assertRaisesRegex(RefereeInputError, "first snapshot"):
            referee().begin().step({"t": 0.0, "robots": {"B1": yard.robot("B1")}})
        with self.assertRaisesRegex(RefereeInputError, "thing.nowhere"):
            referee().begin().step(yard.full(0.0, events=[yard.orb_event(0.0, mouth="thing.nowhere blue 1")]))
        self.assertEqual(referee().begin().step(yard.full(0.0))["t"], 0.0)  # control


class DisputedReadings(unittest.TestCase):
    def test_a_state_in_dispute_is_decided_under_each_reading(self):
        """Catches a referee that settles an open dispute itself (or ignores it): with the ledge state's definition
        disputed (resting on the ledge, or only touching it), a robot touching the ledge earns under the second
        reading only, and each step answers under both. Control: the season without the dispute has one reading."""
        from dataclasses import replace
        from game_model import Coverage, Dispute, Season, Source, SourceKind, Treatment
        other = Source(id="src.note", label="a note", key="N1", kind=SourceKind.NUMBERED_RULE, document=yard.DOC,
                       page=1, quote="an invented note", coverage=Coverage.COVERED)
        touching = replace(yard.ON_LEDGE.test, conditions=(replace(yard.ON_LEDGE.test.conditions[0], support=
                                                                   yard.Support.CONTACT),))
        dispute = Dispute(id="dispute.ledge", label="resting or touching", sources=(yard.SRC, other),
                          about=yard.ON_LEDGE, field_name="test", followed=yard.SRC, overruled=other,
                          overruled_says="touching its ledge", treatment=Treatment.UNRESOLVED,
                          overruled_value=touching)
        disputed = Referee(Season(yard.ROWS + [other, dispute]), yard.geometry())
        snaps = still({"B1": yard.robot("B1", touches=[{"other": "thing.ledge blue 1", "kind": "CONTACT"}])})
        match = disputed.begin()
        self.assertEqual(len(match.step(snaps[0])["readings"]), 2)
        match.step(snaps[1])
        result = match.end()
        self.assertEqual(result["disputed"], ["dispute.ledge"])
        earned = [any(c["achievement"] == "ach.on-ledge" for c in r["credits"]) for r in result["readings"]]
        self.assertEqual(earned, [False, True])
        self.assertEqual(len(referee().run(snaps)["readings"]), 1)  # control


class RefereeTypesExplained(unittest.TestCase):
    def test_each_snapshot_and_output_type_is_explained_with_frozen_meanings(self):
        """Catches a referee type (the snapshot's form, an output entry) or word that `explain` and `types` do not
        know, or whose meanings are not frozen. Control: a name that is no type is not explained."""
        from dataclasses import fields
        from game_model.explain import all_meanings, explain_type
        from game_model.referee_types import REFEREE_TYPES, ContactKind, Transition
        index, frozen = run(["types"]), json.loads((Path(__file__).resolve().parents[2] / "game_model" /
                                                    "meanings.json").read_text(encoding="utf-8"))
        self.assertEqual(set(all_meanings()) - set(frozen), set())
        for t in REFEREE_TYPES:
            self.assertIn(t.__name__, index)
            self.assertIn("Referee type", explain_type(t.__name__))
            self.assertTrue(all(f"{t.__name__}.{f.name}" in frozen for f in fields(t)))
        for word in (*Transition, *ContactKind):
            self.assertIn(f"{type(word).__name__}.{word.name}", frozen)
        self.assertIn("No type", explain_type("SnapshotX"))  # control


if __name__ == "__main__":
    unittest.main()
