"""Tests for season-neutral multi-agent local traffic steering and anti-wedge escape."""

from math import hypot
import unittest

from frc_design_kernel.trials.concept_geometry import PolygonObstacle
from frc_design_kernel.trials.traffic import AgentState, StaticObstacle, StuckState, steer_around_traffic


class TrafficSteering(unittest.TestCase):
    def test_head_on_collinear_pair_passes_cleanly_without_deadlock(self):
        """Catches pure-radial potential field saddle-point deadlocks on exact head-on paths."""
        bounds = (-8.0, 8.0, -4.0, 4.0)
        ax, ay, avx, avy = -2.2, 0.0, 0.0, 0.0
        bx, by, bvx, bvy = 2.2, 0.0, 0.0, 0.0
        sa, sb = StuckState(), StuckState()
        min_sep = 1e9
        dt = 0.05
        for k in range(100):
            t = k * dt
            a = AgentState("A", ax, ay, avx, avy, radius_m=0.45)
            b = AgentState("B", bx, by, bvx, bvy, radius_m=0.45)
            min_sep = min(min_sep, hypot(ax - bx, ay - by))
            da = (2.2 - ax, 0.0 - ay)
            db = (-2.2 - bx, 0.0 - by)
            (avx, avy), sa, _ = steer_around_traffic(a, da, 2.2, (b,), (), bounds, t, sa)
            (bvx, bvy), sb, _ = steer_around_traffic(b, db, 2.2, (a,), (), bounds, t, sb)
            ax += avx * dt
            ay += avy * dt
            bx += bvx * dt
            by += bvy * dt

        self.assertGreater(min_sep, 0.85)
        self.assertLess(hypot(ax - 2.2, ay), 0.35)
        self.assertLess(hypot(bx + 2.2, by), 0.35)

    def test_moving_agent_passes_around_stationary_higher_priority_agent(self):
        """Catches getting stuck behind a parked teammate occupying a scoring pose."""
        bounds = (-8.0, 8.0, -4.0, 4.0)
        px, py, vx, vy = -2.0, 0.05, 0.0, 0.0
        parked = AgentState("P", 0.0, 0.0, 0.0, 0.0, radius_m=0.45, priority=2)
        st = StuckState()
        dt = 0.05
        for k in range(100):
            t = k * dt
            me = AgentState("M", px, py, vx, vy, radius_m=0.45, priority=0)
            (vx, vy), st, _ = steer_around_traffic(me, (2.2 - px, 0.0 - py), 2.2, (parked,), (), bounds, t, st)
            px += vx * dt
            py += vy * dt

        self.assertLess(hypot(px - 2.2, py), 0.35)

    def test_stuck_watchdog_triggers_escape_and_replan(self):
        """Catches failing to escape when physically pinned in place for over a second."""
        bounds = (-8.0, 8.0, -4.0, 4.0)
        me = AgentState("A", 1.0, 1.0, 0.0, 0.0)
        blocker = AgentState("B", 1.85, 1.0, 0.0, 0.0)
        st = StuckState(anchor_x_m=1.0, anchor_y_m=1.0, anchor_s=1.0)
        vel, next_st, replan = steer_around_traffic(me, (1.0, 0.0), 2.0, (blocker,), (StaticObstacle(1.0, 2.5, 0.5),), bounds, 2.25, st)
        self.assertTrue(replan)
        self.assertGreater(next_st.escape_until_s, 2.25)
        self.assertLess(vel[0], 0.0)

    def test_candidate_escape_avoids_corner_wall_and_polygon_obstacle(self):
        """Catches blind lateral escape shoves driving a solo robot repeatedly into walls or solid chutes."""
        bounds = (-8.0, 8.0, -4.0, 4.0)
        # Robot pinned near +X/+Y corner (7.45, 3.45) with radius 0.45 and desired dir (+1, +1),
        # plus a solid chute polygon blocking -Y escape below it.
        me = AgentState("A", 7.45, 3.45, 0.0, 0.0, radius_m=0.45)
        chute = PolygonObstacle("thing.chute none 1", ((6.8, 2.0), (7.8, 2.0), (7.8, 2.7), (6.8, 2.7)), 0.0, 1.0)
        st = StuckState(anchor_x_m=7.45, anchor_y_m=3.45, anchor_s=1.0)
        vel, next_st, replan = steer_around_traffic(
            me, (0.7, 0.7), 2.5, (), (), bounds, 2.25, st, solid_polygons=(chute,),
        )
        self.assertTrue(replan)
        self.assertGreater(next_st.escape_until_s, 2.25)
        # Only -X escape keeps 0.6s trajectory inside bounds and clear of the chute polygon!
        self.assertLess(vel[0], -0.5)
        ex, ey = next_st.escape_dir
        end_x, end_y = me.x_m + ex * 0.6, me.y_m + ey * 0.6
        self.assertLessEqual(end_x, bounds[1] - me.radius_m + 1e-6)
        self.assertLessEqual(end_y, bounds[3] - me.radius_m + 1e-6)
        self.assertGreater(end_y, 2.7 + 0.1)


if __name__ == "__main__":
    unittest.main()
