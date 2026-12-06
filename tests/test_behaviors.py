"""Deterministic bot decisions given independent project settings and supplied observations."""

import copy
import unittest

from frc_design_kernel.trials.behavior import (
    BehaviorState, Delivery, Observation, Route, Stock, decide, load_behavior,
)
import frc_design_kernel.trials.behavior as behavior


AREAS = ("area.near", "area.far")
CAPABILITIES = ("drive", "collect", "deliver", "recover")


def settings(retrieval="nearest"):
    return {
        "format": 1,
        "retrieval": retrieval,
        "decision_interval_s": 0.5,
        "confirm_s": 1.0,
        "recovery_s": 1.0,
        "cooldown_s": 2.0,
        "areas": {
            "area.near": {"priority": 1, "max_route_m": 3.0},
            "area.far": {"priority": 3, "max_route_m": 4.0, "max_pursuit_s": 5.0},
        },
    }


def load(data):
    return load_behavior(data, native_areas=AREAS, capabilities=CAPABILITIES)


def stock(id, area, distance, **changes):
    values = dict(target_id=id, area_id=area, available=True, route=Route("reachable", distance, distance / 2),
                  score_reserve_s=2.0, at_intake=False)
    return Stock(**(values | changes))


def observe(t=0.0, **changes):
    values = dict(now_s=t, distance_m=0.0, phase="phase.open", enabled=True, safe=True,
                  remaining_s=20.0 - t, held=(), jammed=False, delivery=None,
                  stock=(stock("a", AREAS[0], 2.0), stock("b", AREAS[1], 3.0)))
    return Observation(**(values | changes))


class BehaviorTests(unittest.TestCase):
    def test_selectors_swap_without_mutating_settings_or_shared_state(self):
        """Catch a fixed target or shared state by swapping one field on the same observed robot."""
        nearest = settings()
        weighted = copy.deepcopy(nearest)
        weighted["retrieval"] = "area-weighted"
        base = BehaviorState()
        obs = observe()
        near_state, near = decide(load(nearest), base, obs)
        far_state, far = decide(load(weighted), base, obs)
        self.assertEqual((near.goal, far.goal), ("a", "b"))
        self.assertEqual((near.action, far.action), ("drive_to_stock",) * 2)
        self.assertEqual((near.reason, far.reason), ("nearest", "area_weighted"))
        self.assertEqual(base, BehaviorState())
        self.assertNotEqual(near_state, far_state)
        self.assertEqual(obs, observe())

    def test_area_priority_and_route_cap_can_change_independently(self):
        """Catch a hard-coded preferred area or exclusive cap using priority-only and distance-only edits."""
        data = settings("area-weighted")
        close = stock("a", AREAS[0], 2.0)
        far = stock("b", AREAS[1], 2.0)
        obs = observe(stock=(far, close))
        self.assertEqual(decide(load(data), BehaviorState(), obs)[1].goal, "b")
        data["areas"]["area.near"]["priority"] = 4
        self.assertEqual(decide(load(data), BehaviorState(), obs)[1].goal, "a")
        data["areas"]["area.near"]["priority"] = 1
        obs = observe(stock=(stock("b", AREAS[1], 4.2), close))
        decision = decide(load(data), BehaviorState(), obs)[1]
        self.assertEqual(decision.goal, "a")
        self.assertEqual({row.target_id: row.reason for row in decision.alternatives}["b"], "route_budget")
        data["areas"]["area.far"]["max_route_m"] = 4.2
        self.assertEqual(decide(load(data), BehaviorState(), obs)[1].goal, "b")

    def test_deterministic_ties_and_reachability(self):
        """Catch input-order ties and routes that count unavailable or blocked stock as reachable."""
        config = load(settings())
        a = stock("a", AREAS[0], 2.0)
        b = stock("b", AREAS[0], 2.0)
        for options in ((b, a), (a, b)):
            self.assertEqual(decide(config, BehaviorState(), observe(stock=options))[1].goal, "a")
        blocked = stock("a", AREAS[0], 2.0, route=Route("blocked"))
        depleted = stock("b", AREAS[0], 2.0, available=False)
        decision = decide(config, BehaviorState(), observe(stock=(blocked, depleted)))[1]
        self.assertEqual(decision.action, "stop")
        self.assertEqual({row.target_id: row.reason for row in decision.alternatives},
                         {"a": "route_blocked", "b": "stock_unavailable"})

    def test_replan_counts_travel_and_keeps_original_limits(self):
        """Catch a pursuit restarted from zero by rejecting a reachable detour after actual travel."""
        config = load(settings("area-weighted"))
        initial = observe(distance_m=10.0)
        state, plan = decide(config, BehaviorState(), initial)
        self.assertEqual(plan.goal, "b")
        near = stock("a", AREAS[0], 2.0)
        allowed = observe(1.0, distance_m=11.5, stock=(near, stock("b", AREAS[1], 2.5)))
        next_state, decision = decide(config, state, allowed)
        self.assertEqual(decision.goal, "b")
        self.assertEqual(decision.action, "drive_to_stock")
        detour = observe(1.5, distance_m=12.0, stock=(near, stock("b", AREAS[1], 2.5)))
        _, rejected = decide(config, next_state, detour)
        self.assertEqual((rejected.action, rejected.outcome, rejected.reason),
                         ("stop", "abandoned", "route_budget"))

    def test_pursuit_time_and_score_reserve_are_separate(self):
        """Catch reset or conflated deadlines with paired pursuit and score-clock observations."""
        data = settings("area-weighted")
        far = stock("b", AREAS[1], 2, route=Route("reachable", 2.0, 3.0), score_reserve_s=2.0)
        state, _ = decide(load(data), BehaviorState(), observe(stock=(far,)))
        almost = observe(2.0, distance_m=1.0, stock=(far,), remaining_s=4.9)
        _, result = decide(load(data), state, almost)
        self.assertEqual(result.reason, "score_clock")
        slower = stock("b", AREAS[1], 2, route=Route("reachable", 2.0, 3.1))
        replan = observe(2.0, distance_m=1.0, stock=(slower,), remaining_s=10)
        self.assertEqual(decide(load(data), state, replan)[1].reason, "pursuit_time")
        data["areas"]["area.far"]["max_pursuit_s"] = 5.1
        config = load(data)
        state, _ = decide(config, BehaviorState(), observe(stock=(far,)))
        self.assertEqual(decide(config, state, replan)[1].goal, "b")

    def test_contact_observation_confirms_custody_and_drives_delivery(self):
        """Catch timer-based pickups or scores by driving the lifecycle through observed custody and release."""
        config = load(settings())
        there = stock("a", AREAS[0], 0.0, at_intake=True)
        state, decision = decide(config, BehaviorState(), observe(stock=(there,)))
        self.assertEqual((decision.goal, decision.action), ("a", "collect"))
        state, decision = decide(config, state, observe(0.25, stock=(there,)))
        self.assertEqual((decision.goal, decision.action), ("a", "collect"))
        to_goal = Delivery("goal.one", Route("reachable", 1.0, 0.5), False, 0.2)
        state, decision = decide(config, state, observe(0.5, held=("a",), delivery=to_goal))
        self.assertEqual((decision.goal, decision.action), ("goal.one", "drive_to_delivery"))
        ready = Delivery("goal.one", Route("reachable", 0, 0), True, 0.2)
        state, decision = decide(config, state, observe(0.75, held=("a",), delivery=ready))
        self.assertEqual((decision.goal, decision.action), ("goal.one", "deliver"))
        outlet = behavior.OutletRelease("a", 0.9)
        _, decision = decide(config, state, observe(1.0, held=(), delivery=ready, releases=(outlet,)))
        self.assertEqual((decision.action, decision.outcome), ("stop", "release_observed"))
        self.assertEqual(decision.observed_released, ("a",))

    def test_custody_loss_waits_for_matching_physical_outlet_witness(self):
        """Catch counting a drop as an outlet release and accept only a timely same-piece witness."""
        config = load(settings())
        ready = Delivery("goal.one", Route("reachable", 0, 0), True, 0.25)
        state, decision = decide(config, BehaviorState(), observe(0.5, held=("a",), delivery=ready))
        self.assertEqual(decision.action, "deliver")
        state, pending = decide(config, state, observe(0.75, held=(), delivery=ready))
        self.assertEqual((pending.action, pending.reason), ("stop", "outlet_witness_pending"))
        self.assertEqual(pending.observed_released, ())
        wrong = (behavior.OutletRelease("b", 0.6), behavior.OutletRelease("a", 0.25))
        _, missing = decide(config, state, observe(1.5, held=(), delivery=ready, releases=wrong))
        self.assertEqual((missing.action, missing.reason), ("stop", "custody_lost"))
        self.assertEqual(missing.observed_released, ())
        later = (behavior.OutletRelease("a", 0.6),)
        _, witnessed = decide(config, state, observe(1.0, held=(), delivery=ready, releases=later))
        self.assertEqual((witnessed.outcome, witnessed.observed_released), ("release_observed", ("a",)))

    def test_observations_stay_unknown_until_delivered_and_can_interrupt(self):
        """Catch anticipation of a delayed route and stale driving when a blockage is finally observed."""
        config = load(settings())
        pending = stock("a", AREAS[0], 2, route=Route("unknown"))
        state, decision = decide(config, BehaviorState(), observe(stock=(pending,)))
        self.assertEqual((decision.action, decision.alternatives[0].reason), ("stop", "route_unknown"))
        near = stock("a", AREAS[0], 2)
        state, decision = decide(config, state, observe(0.1, stock=(near,)))
        self.assertEqual((decision.action, decision.reason), ("stop", "waiting_to_choose"))
        state, decision = decide(config, state, observe(0.5, stock=(near,)))
        self.assertEqual(decision.action, "drive_to_stock")
        blocked = stock("a", AREAS[0], 2, route=Route("blocked"))
        _, decision = decide(config, state, observe(0.6, stock=(blocked,)))
        self.assertEqual((decision.action, decision.reason), ("stop", "route_blocked"))

    def test_confirmation_times_out_without_custody_observation(self):
        """Catch endless intake actuation on a piece that never makes it into observed custody."""
        config = load(settings())
        there = stock("a", AREAS[0], 0.0, at_intake=True)
        state, decision = decide(config, BehaviorState(), observe(stock=(there,)))
        self.assertEqual(decision.action, "collect")
        _, decision = decide(config, state, observe(1.0, stock=(there,)))
        self.assertEqual((decision.action, decision.reason), ("recover", "confirm_timeout"))

    def test_recovery_and_disabled_state_are_bounded_and_independent(self):
        """Catch shared cooldown, an endless jam and retained actuation after disable with two bot states."""
        config = load(settings())
        a_state, _ = decide(config, BehaviorState(), observe())
        b_state, _ = decide(config, BehaviorState(), observe())
        a_state, decision = decide(config, a_state, observe(0.25, jammed=True))
        self.assertEqual((decision.action, decision.reason), ("recover", "jam"))
        _, other = decide(config, b_state, observe(0.25))
        self.assertEqual(other.action, "drive_to_stock")
        _, stopped = decide(config, a_state, observe(0.30, jammed=True, enabled=False))
        self.assertEqual((stopped.action, stopped.reason), ("stop", "disabled"))
        a_state, decision = decide(config, a_state, observe(1.25, jammed=True))
        self.assertEqual((decision.action, decision.reason), ("stop", "recovery_timeout"))
        a_state, next_choice = decide(config, a_state, observe(1.75))
        self.assertEqual(next_choice.goal, "b")
        _, other = decide(config, b_state, observe(1.75))
        self.assertEqual(other.goal, "a")

    def test_failed_delivery_cooldown_blocks_only_that_bot_and_target(self):
        """Catch repeated feed failures bypassing cooldown, or a cooldown blocking unrelated actions."""
        config = load(settings())
        ready = Delivery("a", Route("reachable", 0, 0), True, 0.1)
        state, first = decide(config, BehaviorState(), observe(held=("a",), delivery=ready))
        self.assertEqual(first.action, "deliver")
        state, recovering = decide(config, state, observe(1, held=("a",), delivery=ready))
        self.assertEqual((recovering.action, recovering.reason), ("recover", "release_timeout"))
        failed, stopped = decide(config, state, observe(2, held=("a",), delivery=ready))
        self.assertEqual((stopped.action, stopped.outcome, stopped.reason),
                         ("stop", "abandoned", "recovery_timeout"))

        waiting, blocked = decide(config, failed, observe(2.5, held=("a",), delivery=ready))
        self.assertEqual((blocked.action, blocked.reason), ("stop", "delivery_cooldown"))
        waiting, last_wait = decide(config, waiting, observe(3.75, held=("a",), delivery=ready))
        self.assertEqual((last_wait.action, last_wait.wake_s), ("stop", 4))
        _, resumed = decide(config, waiting, observe(4, held=("a",), delivery=ready))
        self.assertEqual((resumed.action, resumed.goal), ("deliver", "a"))

        alternative = Delivery("goal.other", Route("reachable", 0, 0), True, 0.1)
        _, switched = decide(config, failed, observe(2.5, held=("a",), delivery=alternative))
        self.assertEqual((switched.action, switched.goal), ("deliver", "goal.other"))
        _, other_bot = decide(config, BehaviorState(), observe(2.5, held=("a",), delivery=ready))
        self.assertEqual(other_bot.action, "deliver")
        _, disabled = decide(config, failed, observe(2.5, held=("a",), delivery=alternative, enabled=False))
        self.assertEqual((disabled.action, disabled.reason), ("stop", "disabled"))
        _, stock_with_same_id = decide(config, failed, observe(2.5, held=()))
        self.assertEqual((stock_with_same_id.action, stock_with_same_id.goal), ("drive_to_stock", "a"))

    def test_recovery_clear_does_not_renew_pursuit_allowance(self):
        """Catch a retry that extends an old pursuit by comparing remaining travel to distance spent before the jam."""
        config = load(settings("area-weighted"))
        state, _ = decide(config, BehaviorState(), observe())
        state, _ = decide(config, state, observe(0.2, distance_m=1.5, jammed=True))
        _, decision = decide(config, state, observe(0.5, distance_m=2.0,
                             stock=(stock("b", AREAS[1], 2.25),)))
        self.assertEqual((decision.action, decision.reason), ("stop", "route_budget"))

    def test_configuration_rejects_unsupported_data_before_a_run(self):
        """Catch ignored typos, unknown areas, schemas and unsupported capabilities alongside a valid configuration."""
        load(settings())
        bad_inputs = [
            (settings() | {"form": 1}, "form"),
            (settings() | {"format": 2}, "format"),
            (settings() | {"retrieval": "favorite"}, "retrieval"),
            (settings() | {"areas": {"area.typo": {"priority": 1, "max_route_m": 2}}}, "area.typo"),
        ]
        bad_area_data = settings()
        bad_area_data["areas"]["area.near"]["priority"] = float("nan")
        bad_inputs.append((bad_area_data, "priority"))
        for data, message in bad_inputs:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                load(data)
        with self.assertRaisesRegex(ValueError, "deliver"):
            load_behavior(settings(), native_areas=AREAS, capabilities=("drive", "collect", "recover"))

    def test_duplicate_reported_stock_id_is_rejected(self):
        """Catch order-dependent overwrites when two stock rows claim the same identity."""
        near = stock("a", AREAS[0], 1.0)
        far = stock("a", AREAS[1], 2.0)
        observe(stock=(near,))
        with self.assertRaisesRegex(ValueError, "duplicate stock"):
            observe(stock=(near, far))
