"""Tests for season-neutral multi-agent local traffic steering and anti-wedge escape."""

from math import hypot
import random
import unittest

from frc_design_kernel.trials.concept_geometry import PolygonObstacle
from frc_design_kernel.trials.corridor_cache import _pt_in_poly, dist_pt_seg
from frc_design_kernel.trials.traffic import (
    AgentState,
    StaticObstacle,
    StuckState,
    _nearest_blocker_dir,
    _probe_clearance,
    steer_around_traffic,
)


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

    def test_traffic_aabb_pruning_matches_bruteforce_exact_parity(self):
        """Catches traffic AABB lower-bound pruning (including negative worst + rad) returning wrong blocker or clearance."""
        rng = random.Random(20261231)
        bounds = (-8.0, 8.0, -4.0, 4.0)
        polys = [
            PolygonObstacle(
                f"thing.p none {i}",
                ((cx - hx, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy), (cx - hx, cy + hy)),
                rng.uniform(0.0, 0.5),
                1.2,
            )
            for i in range(30)
            for cx, cy, hx, hy in [(rng.uniform(-7.0, 7.0), rng.uniform(-3.0, 3.0), rng.uniform(0.2, 0.8), rng.uniform(0.2, 0.8))]
        ]
        nbs = (AgentState("B", 1.5, 0.5, radius_m=0.45),)
        statics = (StaticObstacle(-2.0, -1.0, 0.4),)

        def _brute_nearest(me, ddir):
            bx, by, best_d = ddir[0], ddir[1], 1e9
            for nb in nbs:
                rx, ry = nb.x_m - me.x_m, nb.y_m - me.y_m
                d = hypot(rx, ry)
                if 1e-6 < d < best_d:
                    best_d, bx, by = d, rx / d, ry / d
            for obs in statics:
                rx, ry = obs.x_m - me.x_m, obs.y_m - me.y_m
                raw = hypot(rx, ry)
                d = max(1e-6, raw - obs.radius_m)
                if raw > 1e-6 and d < best_d:
                    best_d, bx, by = d, rx / raw, ry / raw
            for poly_obs in polys:
                if poly_obs.z0 > 0.35:
                    continue
                plan = poly_obs.plan
                for i in range(len(plan)):
                    c, d_pt = plan[i], plan[(i + 1) % len(plan)]
                    ex, ey = d_pt[0] - c[0], d_pt[1] - c[1]
                    l2 = ex * ex + ey * ey
                    t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((me.x_m - c[0]) * ex + (me.y_m - c[1]) * ey) / l2))
                    qx, qy = c[0] + t * ex, c[1] + t * ey
                    d = hypot(qx - me.x_m, qy - me.y_m)
                    if 1e-6 < d < best_d:
                        best_d, bx, by = d, (qx - me.x_m) / d, (qy - me.y_m) / d
            for wd, wdir in (
                (me.x_m - bounds[0], (-1.0, 0.0)), (bounds[1] - me.x_m, (1.0, 0.0)),
                (me.y_m - bounds[2], (0.0, -1.0)), (bounds[3] - me.y_m, (0.0, 1.0)),
            ):
                if wd < me.radius_m + 0.30 and wd < best_d:
                    best_d, bx, by = wd, wdir[0], wdir[1]
            return bx, by

        def _brute_probe(me, cdir):
            rad = me.radius_m
            worst = float("inf")
            for step_m in (0.25, 0.55, 0.85):
                px, py = me.x_m + cdir[0] * step_m, me.y_m + cdir[1] * step_m
                worst = min(worst, min(px - bounds[0], bounds[1] - px, py - bounds[2], bounds[3] - py) - rad)
                for nb in nbs:
                    worst = min(worst, hypot(px - nb.x_m, py - nb.y_m) - (rad + nb.radius_m))
                for obs in statics:
                    worst = min(worst, hypot(px - obs.x_m, py - obs.y_m) - (rad + obs.radius_m))
                for poly_obs in polys:
                    if poly_obs.z0 > 0.35 or len(poly_obs.plan) < 3:
                        continue
                    if _pt_in_poly((px, py), poly_obs.plan):
                        worst = min(worst, -rad)
                        continue
                    for i in range(len(poly_obs.plan)):
                        c, d_pt = poly_obs.plan[i], poly_obs.plan[(i + 1) % len(poly_obs.plan)]
                        worst = min(worst, dist_pt_seg(px, py, c[0], c[1], d_pt[0], d_pt[1]) - rad)
            return worst

        for _ in range(80):
            me = AgentState("A", rng.uniform(-7.9, 7.9), rng.uniform(-3.9, 3.9), radius_m=0.45)
            ddir = (rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0))
            n = hypot(*ddir) or 1.0
            ddir = (ddir[0] / n, ddir[1] / n)
            self.assertEqual(_nearest_blocker_dir(me, ddir, nbs, statics, bounds, polys), _brute_nearest(me, ddir))
            self.assertEqual(_probe_clearance(me, ddir, nbs, statics, bounds, polys), _brute_probe(me, ddir))

        # Failing control: placing a polygon right on the probe ray sharply reduces clearance vs empty field.
        me_ctrl = AgentState("A", 0.0, 0.0, radius_m=0.45)
        wall = PolygonObstacle("thing.w none 1", ((0.4, -0.3), (0.7, -0.3), (0.7, 0.3), (0.4, 0.3)), 0.0, 1.0)
        self.assertGreater(_probe_clearance(me_ctrl, (1.0, 0.0), (), (), bounds, ()), 2.0)
        self.assertLess(_probe_clearance(me_ctrl, (1.0, 0.0), (), (), bounds, (wall,)), 0.0)


if __name__ == "__main__":
    unittest.main()
