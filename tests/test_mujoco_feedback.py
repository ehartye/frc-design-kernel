"""Short feedback loop through the 3D contact law and native referee."""
import importlib.util
import unittest
from unittest import mock

import frc_design_kernel as kernel
from frc_design_kernel.trials import engines, inputs, mujoco_run
from game_model.referee import Referee
from tests.game_model import referee_yard as yard
from tests.game_model.test_referee import reading

from .helpers import load_data
from .trial_cases import ASSUMES, BOX, bench

PIECE = "o1"
MOUTH = "thing.goal-mouth blue 1"
DETECTOR = {"heightMm": -35.0, "xMm": (250.0, 325.0), "yMm": (-40.0, 40.0)}
RADIUS_MM = 20.0


def scene(covered, across_mm):
    solids = [
        {"name": "intake", "group": "bench", "shape": BOX([-180, -60, -20], [0, 60, 0])},
        {"name": "pocket", "group": "bench", "shape": BOX([0, -60, -24], [220, 60, -4])},
    ]
    if covered:
        solids.append({"name": "cover", "group": "bench", "shape": BOX([-180, -60, 0], [10, 60, 4])})
    drives = {name: {"radiusMm": 25, "turns": [{"solid": name, "axis": [0, 1, 0]}]}
              for name in ("intake", "pocket")}
    case = {
        "engine": "mujoco", "assumes": ASSUMES, "plane": {"normal": "y", "atMm": across_mm},
        "stepS": 0.0005, "durationS": 1.5, "piece": {"use": "block", "start": {"atMm": [-100, 24 if covered else 20]}},
        "pass": {"outcomes": ["timeout"]}, "events": [],
        "surfaces": [{"solid": solid["name"], "material": "panel"} for solid in solids],
        "commands": {name: {"mode": "imposed", "speedMps": 0.0} for name in drives},
    }
    design = load_data(bench({"cycle": case}, solids=solids, drives=drives))
    return engines.build(kernel.build(design), "cycle", inputs.case(design.data, design.data["trials"]["cycle"]))


def downward_crossing(before, current):
    t0, x0, y0, z0 = before
    t1, x1, y1, z1 = current
    height = DETECTOR["heightMm"]
    if not z0 > height >= z1:
        return None
    fraction = (height - z0) / (z1 - z0)
    x = x0 + fraction * (x1 - x0)
    y = y0 + fraction * (y1 - y0)
    if all(lower + RADIUS_MM <= at <= upper - RADIUS_MM
           for at, (lower, upper) in ((x, DETECTOR["xMm"]), (y, DETECTOR["yMm"]))):
        return t0 + fraction * (t1 - t0)
    return None


def snapshot(t, signals, holder=None, events=()):
    stock = {"kind": "piece.orb", "at": [signals[name] * 0.001 for name in ("xMm", "yMm", "zMm")], "holder": holder}
    return yard.full(t, pieces={PIECE: stock}, events=events)


def cycle(covered=False, observed_after=0.05, step=None, across_mm=0.0):
    world = mujoco_run.World(scene(covered, across_mm), step=step, speed_limits={"intake": (0.0, 0.45), "pocket": (0.0, 0.65)})
    ref = Referee(yard.season(), yard.geometry())
    match = ref.begin()
    streams, trace = [], []
    first_seen = contact = retained = released = detected = None
    previous = None
    for _ in range(round(1.5 / world.dt)):
        signals, _ = world.observe({})
        signals["yMm"] = across_mm + signals["offPlaneMm"]
        t, x, y, z = (signals[name] for name in ("tS", "xMm", "yMm", "zMm"))
        pose = (t, x, y, z)
        if observed_after is not None and t >= observed_after and first_seen is None and x < 0.0:
            first_seen = t
        notice = first_seen is not None
        if contact is None and notice and signals["drive.intake.speedMps"] > 0.0 and signals["contact.intake.forceN"] > 0.1:
            contact = t
        if retained is None and contact is not None and x > 15.0 and signals["contact.pocket.forceN"] > 0.1 and signals["speedMps"] < 0.04:
            retained = t
            streams.append(snapshot(t, signals, holder="B1"))
            match.step(streams[-1])
        feed = retained is not None and t >= retained + 0.12
        if released is None and feed and x > 220.0 and signals["contact.pocket.forceN"] == 0.0:
            released = t
            streams.append(snapshot(t, signals))
            match.step(streams[-1])
        if detected is None and released is not None and previous is not None:
            detected = downward_crossing(previous, pose)
            if detected is not None:
                streams.append(snapshot(t, signals, events=[yard.orb_event(detected, mouth=MOUTH, piece=PIECE, by="B1")]))
                match.step(streams[-1])
        if not trace:
            streams.append(snapshot(t, signals))
            match.step(streams[-1])
        speeds = {"intake": 0.45 if notice and retained is None else 0.0, "pocket": 0.65 if feed else 0.0}
        trace.append((t, x, z, signals["speedMps"], speeds["intake"], speeds["pocket"]))
        world.advance({}, speeds=speeds)
        previous = pose
    return first_seen, contact, retained, released, detected, trace, reading(match.end()), reading(ref.run(streams))


@unittest.skipUnless(importlib.util.find_spec("mujoco") is not None, "MuJoCo is not installed (the optional extra)")
class FeedbackLoop(unittest.TestCase):
    def test_contact_and_retention_precede_the_native_credit_at_two_steps(self):
        """Catches a command before its observation, a pickup without contact and retention, or a fabricated score."""
        receipts = []
        for step in (0.0005, 0.00025):
            seen, contact, retained, released, detected, trace, live, replay = cycle(step=step)
            self.assertEqual([t[0] for t in trace if t[4]][0], seen)
            self.assertLess(seen, contact)
            self.assertLess(contact, retained)
            self.assertLess(retained, released)
            self.assertLess(released, detected)
            holding = [row for row in trace if retained + 0.04 <= row[0] < retained + 0.11]
            self.assertTrue(holding)
            self.assertTrue(all(15.0 < row[1] < 220.0 and row[3] < 0.05 for row in holding))
            self.assertEqual(live, replay)
            credits = [credit for credit in live["credits"] if credit["achievement"] == "ach.orb-in-goal"]
            self.assertEqual([(credit["alliance"], credit["count"]) for credit in credits], [("BLUE", 1)])
            self.assertEqual(live["score"]["alliances"]["BLUE"]["match_points"]["si"], 1)
            self.assertEqual(live["events"], [{"at": round(detected, 6), "key": MOUTH, "piece": PIECE,
                                               "robot": "B1", "credited": ["ach.orb-in-goal"]}])
            receipts.append((retained, detected))
        self.assertAlmostEqual(receipts[0][0], receipts[1][0], delta=0.025)
        self.assertAlmostEqual(receipts[0][1], receipts[1][1], delta=0.025)

    def test_cover_or_withheld_observation_stops_the_chain(self):
        """Catches pickup through a physical cover or movement and credit from an observation never received."""
        for covered, after in ((True, 0.05), (False, None)):
            seen, contact, retained, released, detected, trace, live, replay = cycle(covered=covered, observed_after=after)
            self.assertIsNone(contact)
            self.assertIsNone(retained)
            self.assertIsNone(released)
            self.assertIsNone(detected)
            self.assertEqual(live, replay)
            self.assertEqual(live["events"], [])
            self.assertEqual(live["score"]["alliances"]["BLUE"]["match_points"]["si"], 0)
            self.assertTrue(all(abs(row[1] + 100.0) < 1e-8 and row[5] == 0.0 for row in trace))
            self.assertEqual(any(row[4] for row in trace), covered)
            self.assertEqual(seen is not None, covered)

    def test_late_observation_delays_action_and_a_lateral_miss_earns_nothing(self):
        """Catches acting before a delayed observation or reporting an out-of-aperture delivery as scored."""
        seen, contact, retained, released, detected, trace, live, replay = cycle(observed_after=0.25)
        self.assertGreaterEqual(seen, 0.25)
        self.assertAlmostEqual(seen, 0.25, delta=0.0005)
        self.assertTrue(all(abs(row[1] + 100.0) < 1e-8 and row[4] == 0.0 for row in trace if row[0] < seen))
        self.assertEqual(next(row[0] for row in trace if row[4]), seen)
        self.assertLess(seen, contact)
        self.assertLess(contact, retained)
        self.assertLess(retained, released)
        self.assertLess(released, detected)
        self.assertEqual(live, replay)
        self.assertEqual(live["score"]["alliances"]["BLUE"]["match_points"]["si"], 1)

        _, _, retained, released, detected, trace, live, replay = cycle(across_mm=45.0)
        self.assertLess(retained, released)
        self.assertTrue(any(row[0] > released and row[2] < DETECTOR["heightMm"] for row in trace))
        self.assertIsNone(detected)
        self.assertEqual(live, replay)
        self.assertEqual(live["events"], [])
        self.assertEqual(live["score"]["alliances"]["BLUE"]["match_points"]["si"], 0)

    def test_speed_commands_must_be_named_and_bounded(self):
        """Catches unknown actuator names, nonfinite speeds, or commands outside the available speed range."""
        world = mujoco_run.World(scene(False, 0.0), speed_limits={"intake": (0.0, 0.45)})
        world.observe({})
        for speeds in ({"pocket": 0.0}, {"intake": 0.46}, {"intake": float("nan")}):
            with self.assertRaisesRegex(kernel.DesignError, "speed"):
                world.advance({}, speeds=speeds)
        self.assertEqual(world.observe({})[0]["tS"], 0.0)
        world.advance({}, speeds={"intake": 0.45})
        self.assertEqual(world.observe({})[0]["tS"], world.dt)

    def test_contact_flags_are_restored_if_integration_raises(self):
        """Catches the collision flag leaking into later steps when MuJoCo fails to integrate."""
        world = mujoco_run.World(scene(False, 0.0))
        flags = int(world.mujoco.mjtDisableBit.mjDSBL_GRAVITY)
        world.model.opt.disableflags = flags
        world.observe({})
        with mock.patch.object(world.mujoco, "mj_step", side_effect=RuntimeError("solver failure")):
            with self.assertRaisesRegex(RuntimeError, "solver failure"):
                world.advance({})
        self.assertEqual(world.model.opt.disableflags, flags)
