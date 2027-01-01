"""Season-neutral tests for multi-panel top-opening deflection and diagonal chute yaw fixes."""

from __future__ import annotations

from importlib.util import find_spec
from math import cos, hypot, pi, sin
from types import SimpleNamespace
import unittest
from xml.etree.ElementTree import Element, SubElement, tostring

from frc_design_kernel.trials.concept_chutes import find_chute_and_auto_lock
from frc_design_kernel.trials.concept_geometry import add_field_and_stock_xml
from frc_design_kernel.trials.concept_human_poses import compute_human_frame_poses
from frc_design_kernel.trials.concept_human_routes_qc import audit_human_players_qc
from frc_design_kernel.trials.concept_metrics import StaffedSupplySpec
from frc_design_kernel.trials.concept_mujoco_watcher import OpeningPassageWatcher
from frc_design_kernel.trials.concept_spec import ConceptMatchScenario, StockSeed
from frc_design_kernel.trials.concept_staging import classify_top_opening_piece, collect_top_openings
from frc_design_kernel.trials.corridor_nav import CorridorGraph, NavNode
from game_model.geometry_types import GeometryKind
from game_model.vocab import Alliance, Blank


def _circle_poly_3d(cx: float, cy: float, z: float, r: float, n: int = 16) -> tuple[tuple[float, float, float], ...]:
    return tuple((cx + r * cos(2.0 * pi * i / n), cy + r * sin(2.0 * pi * i / n), z) for i in range(n))


def _quadrant_plan(a0: float, a1: float, r_in: float, r_out: float, steps: int = 5) -> tuple[tuple[float, float], ...]:
    pts = [(r_in * cos(a0 + (a1 - a0) * i / steps), r_in * sin(a0 + (a1 - a0) * i / steps)) for i in range(steps + 1)]
    pts += [(r_out * cos(a1 - (a1 - a0) * i / steps), r_out * sin(a1 - (a1 - a0) * i / steps)) for i in range(steps + 1)]
    return tuple(pts)


def _rect_plan(x0: float, x1: float, y0: float, y1: float) -> tuple[tuple[float, float], ...]:
    return ((x0, y0), (x1, y0), (x1, y1), (x0, y1))


class _SyntheticField:
    def __init__(self, items, boundary=((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))):
        self.items = list(items)
        self.boundary = boundary

    def item(self, of: str, alliance, copy: int = 1):
        for it in self.items:
            if it.of == of and it.alliance == alliance and it.copy == copy:
                return it
        return None


def _make_piece(plan, z0: float, z1: float):
    return SimpleNamespace(plan=plan, band=(z0, z1))


def _make_shape(of: str, pieces, alliance=Blank.NOT_APPLICABLE, copy: int = 1):
    return SimpleNamespace(of=of, kind=GeometryKind.SHAPE, alliance=alliance, copy=copy, pieces=tuple(pieces))


def _make_opening(of: str, outline, through, alliance=Blank.NOT_APPLICABLE, copy: int = 1):
    return SimpleNamespace(of=of, kind=GeometryKind.OPENING, alliance=alliance, copy=copy, outline=tuple(outline), through=tuple(through))


def _build_multipanel_goal_field():
    """Build a synthetic 4-quadrant top opening with throat web, elevated collar, and ground base legs."""
    r_op = 0.65
    z_op = 2.40
    op = _make_opening("thing.goal-opening", _circle_poly_3d(0.0, 0.0, z_op, r_op, n=20), (0.0, 0.0, -1.0))
    quads = [
        _make_shape("thing.upper-funnel", [_make_piece(_quadrant_plan(q * 0.5 * pi, (q + 1) * 0.5 * pi, 0.25, 0.62), 1.85, z_op)], copy=q + 1)
        for q in range(4)
    ]
    throat = _make_shape("thing.throat-web", [_make_piece(_rect_plan(-0.35, 0.35, -0.35, 0.35), 1.00, 1.05)])
    collar = _make_shape(
        "thing.upper-collar",
        [_make_piece(_quadrant_plan(q * 0.5 * pi, (q + 1) * 0.5 * pi, r_op + 0.03, 1.35), 1.65, 1.85) for q in range(4)],
    )
    legs = [
        _make_shape(
            "thing.base-leg",
            [_make_piece(_rect_plan(sx * 0.72 - 0.12, sx * 0.72 + 0.12, sy * 0.72 - 0.12, sy * 0.72 + 0.12), 0.0, 0.55)],
            copy=i + 1,
        )
        for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1)))
    ]
    field = _SyntheticField([op, *quads, throat, collar, *legs])
    base_outer_r = max(hypot(x, y) for lg in legs for x, y in lg.pieces[0].plan)
    return field, r_op, z_op, base_outer_r


def _make_mjcf_model(field, stock, *, solid_cap: bool = False, flat_collar: bool = False):
    import mujoco

    xml = Element("mujoco", model="test_top_opening")
    SubElement(xml, "option", timestep="0.005", gravity="0 0 -9.81")
    SubElement(xml, "asset")
    world = SubElement(xml, "worldbody")
    graph = CorridorGraph(points={"a": NavNode("a", -2.0, 0.0, "home")}, edges=())
    scen = ConceptMatchScenario(
        id="top-op-test", title="Top Opening Test", scope="synthetic",
        robots=(), stock=tuple(stock), piece_radius_m=0.09, piece_mass_kg=0.22,
        graph=graph, scoring_targets={}, bounds_xy=(-8.0, 8.0, -4.0, 4.0),
    )
    if flat_collar or solid_cap:
        SubElement(world, "geom", name="carpet", type="plane", size="10 10 0.1", contype="7", conaffinity="7")
        if solid_cap:
            SubElement(world, "geom", name="cap", type="box", pos="0 0 2.12", size="0.65 0.65 0.28", contype="7", conaffinity="7")
        if flat_collar:
            SubElement(world, "geom", name="flat_collar", type="box", pos="0.95 0 1.75", size="0.45 0.45 0.10", contype="7", conaffinity="7")
        for s in stock:
            b = SubElement(world, "body", name=f"piece_{s.piece_id}", pos=f"{s.at_xyz[0]} {s.at_xyz[1]} {s.at_xyz[2]}")
            SubElement(b, "freejoint", name=f"piece_{s.piece_id}_free")
            SubElement(b, "geom", name=f"piece_{s.piece_id}_geom", type="sphere", size="0.09", mass="0.22", friction="0.80 0.01 0.014")
    else:
        add_field_and_stock_xml(xml, world, field, scen, {})
    return mujoco.MjModel.from_xml_string(tostring(xml, encoding="unicode"))


HAVE_MUJOCO = find_spec("mujoco") is not None


class MultiPanelTopOpeningTests(unittest.TestCase):
    def test_classify_top_opening_piece_cases(self) -> None:
        """Catches misclassifying quadrant rim panels, throat webbing, or elevated collars as solid flat prisms."""
        field, r_op, z_op, _ = _build_multipanel_goal_field()
        top_ops = collect_top_openings(field)
        self.assertEqual(len(top_ops), 1)
        self.assertAlmostEqual(top_ops[0][3], r_op, places=3)

        # Case A: internal throat web
        kind_a, _ = classify_top_opening_piece(_rect_plan(-0.35, 0.35, -0.35, 0.35), 1.00, 1.05, top_ops)
        self.assertEqual(kind_a, "throat")
        # Case B: quadrant rim panel whose centroid is outside center (0, 0)
        kind_b, _ = classify_top_opening_piece(_quadrant_plan(0.0, 0.5 * pi, 0.25, 0.62), 1.85, z_op, top_ops)
        self.assertEqual(kind_b, "rim")
        # Case C: elevated collar surrounding the opening
        kind_c, _ = classify_top_opening_piece(_quadrant_plan(0.0, 0.5 * pi, r_op + 0.03, 1.35), 1.65, 1.85, top_ops)
        self.assertEqual(kind_c, "collar")
        # Solid unrelated far piece
        kind_s, _ = classify_top_opening_piece(_rect_plan(4.0, 5.0, 1.0, 2.0), 0.0, 1.0, top_ops)
        self.assertEqual(kind_s, "solid")

    @unittest.skipUnless(HAVE_MUJOCO, "mujoco not installed")
    def test_center_drop_passes_watcher_and_collar_ball_rolls_off(self) -> None:
        """Catches multi-panel top openings blocking center drops or elevated collars stranding missed balls."""
        import mujoco

        field, r_op, z_op, base_outer_r = _build_multipanel_goal_field()
        stock = (
            StockSeed("center", "piece.ball", (0.0, 0.0, z_op + 0.55), "zone.mid none 1"),
            StockSeed("collar", "piece.ball", (r_op + 0.15, 0.0, 2.15), "zone.mid none 1"),
            StockSeed("pocket", "piece.ball", (0.30, 0.0, 0.90), "zone.mid none 1"),
        )
        model = _make_mjcf_model(field, stock)
        data = mujoco.MjData(model)
        mujoco.mj_forward(model, data)
        watcher = OpeningPassageWatcher(field, "thing.goal-opening none 1", "", 0.09, after_score="leave")
        bids = {s.piece_id: mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, f"piece_{s.piece_id}") for s in stock}
        watcher.register(bids["center"], "center", "B1", data.xpos[bids["center"]], t_reg=0.0)
        for step in range(600):
            mujoco.mj_step(model, data)
            watcher.step((step + 1) * model.opt.timestep, data, model)
        self.assertEqual(watcher.entered_counts.get("B1", 0), 1, "center drop must pass through multi-panel top opening")

        c_pos = data.xpos[bids["collar"]]
        c_r = hypot(float(c_pos[0]), float(c_pos[1]))
        self.assertLess(float(c_pos[2]), 0.25, f"missed ball stranded on elevated collar at z={c_pos[2]:.3f}")
        self.assertGreater(c_r, base_outer_r, f"missed ball stopped inside base footprint r={c_r:.3f} <= {base_outer_r:.3f}")

        p_pos = data.xpos[bids["pocket"]]
        p_r = hypot(float(p_pos[0]), float(p_pos[1]))
        self.assertLess(float(p_pos[2]), 0.25, f"base-pocket ball stranded at z={p_pos[2]:.3f}")
        self.assertGreater(p_r, base_outer_r, f"base-pocket ball trapped inside r={p_r:.3f} <= {base_outer_r:.3f}")

        # Failing control 1: solid cap blocks center drop from passing OpeningPassageWatcher.
        ctrl_cap = _make_mjcf_model(field, (stock[0],), solid_cap=True)
        d_cap = mujoco.MjData(ctrl_cap)
        mujoco.mj_forward(ctrl_cap, d_cap)
        w_cap = OpeningPassageWatcher(field, "thing.goal-opening none 1", "", 0.09, after_score="leave")
        cbid = mujoco.mj_name2id(ctrl_cap, mujoco.mjtObj.mjOBJ_BODY, "piece_center")
        w_cap.register(cbid, "center", "B1", d_cap.xpos[cbid], t_reg=0.0)
        for step in range(300):
            mujoco.mj_step(ctrl_cap, d_cap)
            w_cap.step((step + 1) * ctrl_cap.opt.timestep, d_cap, ctrl_cap)
        self.assertEqual(w_cap.entered_counts.get("B1", 0), 0, "solid cap control must block passage")

        # Failing control 2: flat unsloped collar strands missed ball above 0.5 m.
        ctrl_col = _make_mjcf_model(field, (stock[1],), flat_collar=True)
        d_col = mujoco.MjData(ctrl_col)
        col_bid = mujoco.mj_name2id(ctrl_col, mujoco.mjtObj.mjOBJ_BODY, "piece_collar")
        for _ in range(600):
            mujoco.mj_step(ctrl_col, d_col)
        self.assertGreater(float(d_col.xpos[col_bid][2]), 0.5, "flat collar control must strand ball above 0.5 m")


class DiagonalChuteAndHumanFacingTests(unittest.TestCase):
    def test_diagonal_chute_ignores_thin_bracket_and_faces_inward(self) -> None:
        """Catches thin mounting brackets inverting chute_dir_xyz and causing human_facing_away_from_field."""
        boundary = ((-8.0, -4.0), (8.0, -4.0), (8.0, 4.0), (-8.0, 4.0))
        # Diagonal corner chute facing inward toward (-0.707, -0.707) from corner (7.9, 3.6)
        chute_plan = ((7.05, 3.95), (8.25, 2.75), (8.65, 3.15), (7.45, 4.35))
        # Tiny 0.05 m mounting bracket sitting closer to the supply point than the chute center
        bracket_plan = ((7.80, 3.55), (7.85, 3.55), (7.85, 3.60), (7.80, 3.60))
        chute_item = _make_shape("thing.corner-chute", [_make_piece(chute_plan, 0.92, 1.65)], alliance=Alliance.BLUE)
        bracket_item = _make_shape("thing.corner-bracket", [_make_piece(bracket_plan, 1.00, 1.20)], alliance=Alliance.BLUE)
        supply_pt = SimpleNamespace(
            of="zone.supply", kind=GeometryKind.POINT, alliance=Alliance.BLUE, copy=1, at=(7.82, 3.58, 0.0),
        )
        field = _SyntheticField([bracket_item, chute_item, supply_pt], boundary=boundary)

        rack_xyz, chute_top, chute_dir, _, chute_w, _ = find_chute_and_auto_lock(
            field, supply_pt, Alliance.BLUE, boundary, lambda it: (it.at[0], it.at[1]), season=None,
        )
        self.assertIsNotNone(chute_top)
        self.assertGreater(chute_w, 0.8, "must select full diagonal chute rather than 0.05 m bracket")
        self.assertLess(chute_dir[0], -0.25, f"chute_dir must point inward in -X, got {chute_dir}")
        self.assertLess(chute_dir[1], -0.25, f"chute_dir must point inward in -Y, got {chute_dir}")

        # Verify narrow chute extending inward orients along the chute toward field interior.
        narrow_plan = ((6.80, 2.90), (7.80, 3.90), (8.05, 3.65), (7.05, 2.65))
        narrow_item = _make_shape("thing.narrow-chute", [_make_piece(narrow_plan, 0.90, 1.50)], alliance=Alliance.BLUE)
        narrow_field = _SyntheticField([narrow_item, supply_pt], boundary=boundary)
        _, _, narrow_dir, _, _, _ = find_chute_and_auto_lock(
            narrow_field, supply_pt, Alliance.BLUE, boundary, lambda it: (it.at[0], it.at[1]), season=None,
        )
        self.assertLess(narrow_dir[0], -0.25, f"narrow chute must orient inward in -X, got {narrow_dir}")
        self.assertLess(narrow_dir[1], -0.25, f"narrow chute must orient inward in -Y, got {narrow_dir}")

        # Verify compute_human_frame_poses handles BOTH real chute_dir AND noisy near-vertical chute_dir.
        sup_noisy = StaffedSupplySpec(
            "chute-blue", "BLUE", "piece.ball", 10, (7.0, 2.7, 0.12), "zone.mid none 1",
            rack_xyz=rack_xyz or (8.5, 4.1, 0.9),
            chute_top_xyz=chute_top or (8.2, 3.8, 1.69),
            chute_dir_xyz=(0.0081, -0.0085, -0.9999),
            blocked_in_auto=True,
        )
        b1 = SimpleNamespace(alliance="BLUE")
        scen = SimpleNamespace(robots=(b1,), bounds_xy=(-8.0, 8.0, -4.0, 4.0), staffed_supplies=(sup_noisy,))
        mans = [{"id": "hp-blue-1", "alliance": "BLUE", "role": "human_player", "pos": [8.6, 4.2, 0.0], "yawRad": -2.356, "autoHoldX": 9.2}]

        idle_auto = compute_human_frame_poses(mans, scen, {}, 1.0, "AUTONOMOUS")
        self.assertGreaterEqual(abs(idle_auto["hp-blue-1"][0]), 9.19)
        self.assertGreater(idle_auto["hp-blue-1"][1], 4.2, "AUTO hold must step backward diagonally along -inward_unit, not purely in X")

        ctx_carry = {
            "human_carries": [{
                "sup_id": "chute-blue", "worker": 0, "t0": 10.0, "t1": 11.2,
                "pick_xy": (8.5, 4.1), "dep_xy": (8.2, 3.8), "route_kind": "chute",
            }],
            "worker_returns": {}, "tray_clears": [],
        }
        carry_pose = compute_human_frame_poses(mans, scen, ctx_carry, 10.6, "DRIVER_OPERATED")
        frames = [
            {"t": 0.0, "humanPoses": idle_auto},
            {"t": 10.6, "humanPoses": carry_pose},
        ]
        fails_ok, met_ok = audit_human_players_qc(scen, mans, frames)
        self.assertEqual(fails_ok, [], fails_ok)
        self.assertGreaterEqual(met_ok["minInwardFacingDot"], 0.5)

        # Failing control: outward yawRad triggers human_facing_away_from_field.
        bad_mans = [{"id": "hp-blue-1", "alliance": "BLUE", "role": "human_player", "pos": [8.6, 4.2, 0.0], "yawRad": 0.785}]
        fails_bad, met_bad = audit_human_players_qc(scen, bad_mans, [{"t": 0.0, "humanPoses": {"hp-blue-1": [8.6, 4.2, 0.0, 0.785, 0]}}])
        self.assertIn("human_facing_away_from_field", {f["code"] for f in fails_bad})
        self.assertLess(met_bad["minInwardFacingDot"], 0.0)


if __name__ == "__main__":
    unittest.main()
