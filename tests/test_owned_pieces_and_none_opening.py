"""Season-neutral tests for alliance-owned pieces and shared ``none`` openings."""

from __future__ import annotations

from dataclasses import replace
from datetime import date
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from game_model.base import Coverage, DocKind, Document, Source, SourceKind
from game_model.field import Piece
from game_model.geometry_types import GeometryKind
from game_model.vocab import Alliance, Belonging, Blank, Firmness, Shape

from frc_design_kernel.trials.concept_field import PlacementLedger, piece_belongs_each_alliance
from frc_design_kernel.trials.concept_kinematic import _build_snapshot, _init_state
from frc_design_kernel.trials.concept_mujoco_snapshot import build_3d_snapshot, build_3d_stock_list
from frc_design_kernel.trials.concept_mujoco_watcher import OpeningPassageWatcher
from frc_design_kernel.trials.role_ai import load_role_policy
from frc_design_kernel.trials.concept_spec import (
    ConceptMatchScenario,
    ConceptRobotSpec,
    CorridorGraph,
    IntakePortSpec,
    OutputPortSpec,
    RobotEntry,
    StaffedSupplySpec,
    StockSeed,
)
from frc_design_kernel.trials.concept_spec_scenario import snapshot_piece_dict


def _make_robot_spec() -> ConceptRobotSpec:
    return ConceptRobotSpec(
        id="bot-a",
        name="Bot A",
        frame_x_m=0.70,
        frame_y_m=0.70,
        bumper_m=0.08,
        stowed_height_m=0.80,
        max_height_m=1.20,
        max_reach_m=0.30,
        mass_kg=45.0,
        top_speed_mps=4.0,
        accel_mps2=4.0,
        rot_rad_s=6.0,
        capacity=2,
        transfer_s=0.1,
        inputs=(IntakePortSpec("in", "front", 0.50, 0.15, 0.5, 0.25),),
        outputs=(OutputPortSpec("out", "front", "ranged", 0.25),),
    )


def _make_piece_row(pid: str, belongs: Belonging) -> Piece:
    doc = Document(
        id="doc.unit", label="unit", kind=DocKind.MANUAL, version="1",
        issued=date(2000, 1, 1), location="unit", sha256="0" * 64,
    )
    src = Source(
        id=f"src.{pid}", label=pid, key="U1", kind=SourceKind.NUMBERED_RULE,
        document=doc, page=1, quote="synthetic piece", coverage=Coverage.COVERED,
    )
    return Piece(id=pid, label=pid, sources=(src,), term=pid, shape=Shape.BALL, firmness=Firmness.RIGID, belongs=belongs)


def _make_fake_season(piece_belongs: dict[str, Belonging]):
    rows = {pid: _make_piece_row(pid, bel) for pid, bel in piece_belongs.items()}
    return SimpleNamespace(rows=rows, of_type=lambda _cls: ())


def _make_scenario(
    stock: tuple[StockSeed, ...],
    *,
    preload_ids: tuple[str, ...] = (),
    staffed_supplies: tuple[StaffedSupplySpec, ...] = (),
) -> ConceptMatchScenario:
    entry = RobotEntry(
        id="B1",
        alliance="BLUE",
        slot=1,
        spec=_make_robot_spec(),
        policy=load_role_policy(
            {"format": 1, "id": "p", "name": "P", "behaviors": [{"id": "score", "module": "score_target", "priority": 10}]},
            native_areas=frozenset(),
        ),
        start_xy=(-2.0, 0.0),
        start_yaw_rad=0.0,
        preload_ids=preload_ids,
    )
    return ConceptMatchScenario(
        id="scen-owned",
        title="Owned piece synthetic scenario",
        scope="unit",
        robots=(entry,),
        stock=stock,
        piece_radius_m=0.09,
        piece_mass_kg=0.25,
        graph=CorridorGraph(points={}, edges=()),
        scoring_targets={},
        staffed_supplies=staffed_supplies,
    )


class _DummyData:
    def __init__(self, n_bodies: int):
        import numpy as np

        self.xpos = np.zeros((n_bodies, 3), dtype=float)
        self.xmat = np.tile(np.eye(3, dtype=float).reshape(9), (n_bodies, 1))
        self.qpos = np.zeros(16, dtype=float)


class _FakeOpeningField:
    def __init__(self, items: dict[tuple[str, object, int], object]):
        self._items = items

    def item(self, of: str, alliance, copy: int = 1):
        return self._items.get((of, alliance, copy))


class OwnedPiecePropagationTests(unittest.TestCase):
    """Tests ensuring alliance ownership propagates on owned pieces without leaking onto shared pieces."""

    def test_stock_seed_normalizes_and_rejects_invalid_alliance(self) -> None:
        """Catches unnormalized or invalid alliance labels slipping into StockSeed."""
        self.assertEqual(StockSeed("p1", "piece.orb", (0.0, 0.0, 0.1), "", alliance="blue").alliance, "BLUE")
        self.assertEqual(StockSeed("p2", "piece.orb", (0.0, 0.0, 0.1), "", alliance="RED").alliance, "RED")
        self.assertIsNone(StockSeed("p3", "piece.orb", (0.0, 0.0, 0.1), "", alliance="").alliance)
        self.assertIsNone(StockSeed("p4", "piece.orb", (0.0, 0.0, 0.1), "", alliance="none").alliance)
        self.assertIsNone(StockSeed("p5", "piece.orb", (0.0, 0.0, 0.1), "").alliance)
        # Failing control: invalid alliance token must raise ValueError.
        with self.assertRaises(ValueError):
            StockSeed("p6", "piece.orb", (0.0, 0.0, 0.1), "", alliance="GREEN")

    def test_snapshot_piece_dict_includes_or_omits_alliance(self) -> None:
        """Catches owned pieces missing 'alliance' or unowned pieces emitting null/extra 'alliance'."""
        owned = StockSeed("p1", "piece.orb", (1.0, 2.0, 0.1), "", alliance="RED")
        unowned = StockSeed("p2", "piece.orb", (1.0, 2.0, 0.1), "")
        self.assertEqual(
            snapshot_piece_dict(owned, [1.0, 2.0, 0.1], holder="R1"),
            {"kind": "piece.orb", "at": [1.0, 2.0, 0.1], "alliance": "RED", "holder": "R1"},
        )
        # Control: unowned piece must omit 'alliance' key entirely.
        d_unowned = snapshot_piece_dict(unowned, [1.0, 2.0, 0.1])
        self.assertNotIn("alliance", d_unowned)
        self.assertEqual(d_unowned, {"kind": "piece.orb", "at": [1.0, 2.0, 0.1]})

    def test_piece_belongs_each_alliance_distinguishes_owned_and_shared(self) -> None:
        """Catches misclassifying SHARED pieces as EACH_ALLIANCE (which would break shared-piece scoring)."""
        season = _make_fake_season({
            "piece.team_ball": Belonging.EACH_ALLIANCE,
            "piece.shared_ring": Belonging.SHARED,
        })
        self.assertTrue(piece_belongs_each_alliance(season, "piece.team_ball"))
        # Controls: SHARED piece and missing season must return False.
        self.assertFalse(piece_belongs_each_alliance(season, "piece.shared_ring"))
        self.assertFalse(piece_belongs_each_alliance(season, "piece.unknown"))
        self.assertFalse(piece_belongs_each_alliance(None, "piece.team_ball"))

    def test_kinematic_emits_alliance_for_owned_and_omits_for_shared_across_all_paths(self) -> None:
        """Catches kinematic snapshots dropping 'alliance' on owned pieces or adding it to SHARED preloads."""
        season = _make_fake_season({
            "piece.team_ball": Belonging.EACH_ALLIANCE,
            "piece.shared_ring": Belonging.SHARED,
        })
        stock = (
            StockSeed("own-free", "piece.team_ball", (0.5, 0.0, 0.1), "", alliance="RED"),
            StockSeed("own-pre", "piece.team_ball", (-2.0, 0.0, 0.25), ""),
            StockSeed("own-placed", "piece.team_ball", (1.0, 1.0, 0.5), "", alliance="BLUE"),
            StockSeed("own-cross", "piece.team_ball", (2.0, 0.0, 0.5), "", alliance="RED"),
            StockSeed("own-arr", "piece.team_ball", (2.2, 0.0, 0.5), "", alliance="BLUE"),
            StockSeed("shr-pre", "piece.shared_ring", (-2.0, 0.0, 0.25), ""),
        )
        sup_own = StaffedSupplySpec("sup-own", "RED", "piece.team_ball", 1, (3.0, 0.0, 0.1), "")
        sup_shr = StaffedSupplySpec("sup-shr", "BLUE", "piece.shared_ring", 1, (3.0, 1.0, 0.1), "")
        scen = _make_scenario(stock, preload_ids=("own-pre", "shr-pre"), staffed_supplies=(sup_own, sup_shr))
        with (
            patch("frc_design_kernel.trials.concept_kinematic.resolve_piece_specs", return_value={}),
            patch("frc_design_kernel.trials.concept_kinematic.FmsStoreTracker", return_value=SimpleNamespace()),
        ):
            st = _init_state(season, None, scen)
        # Verify reserve pieces inherited alliance ONLY for EACH_ALLIANCE kinds.
        by_id = {s.piece_id: s for s in st["all_stock"]}
        self.assertEqual(by_id["sup-own-1"].alliance, "RED")
        self.assertIsNone(by_id["sup-shr-1"].alliance)
        # Exercise placed/inactive, crossing override, and arrival override branches.
        st["inactive_stock"].add(2)
        st["placements"].piece_support["own-placed"] = "thing.tray blue 1"
        st["crossing_piece_overrides"]["own-cross"] = (2.0, 0.0, 0.6)
        st["arrival_piece_overrides"]["own-arr"] = (2.2, 0.0, 0.6)
        events = [{"key": "thing.slot none 1", "at": 0.1, "piece": "own-free", "robot": "B1", "alliance": "BLUE"}]
        snap = _build_snapshot(scen, st, 0.1, events, [], {}, True)
        pcs = snap["pieces"]
        self.assertEqual(pcs["own-free"]["alliance"], "RED")
        self.assertEqual(pcs["own-pre"]["alliance"], "BLUE")
        self.assertEqual(pcs["own-placed"]["alliance"], "BLUE")
        self.assertEqual(pcs["own-cross"]["alliance"], "RED")
        self.assertEqual(pcs["own-arr"]["alliance"], "BLUE")
        # Control: SHARED preload on BLUE robot must NOT carry 'alliance'.
        self.assertNotIn("alliance", pcs["shr-pre"])
        # Control: FieldEvent dicts must keep stripping 'alliance' for Referee schema validity.
        self.assertNotIn("alliance", snap["events"][0])

    def test_mujoco_stock_list_and_snapshot_emit_alliance_for_owned_only(self) -> None:
        """Catches 3D MuJoCo snapshots dropping 'alliance' on owned pieces or adding it to SHARED pieces."""
        season = _make_fake_season({
            "piece.team_ball": Belonging.EACH_ALLIANCE,
            "piece.shared_ring": Belonging.SHARED,
        })
        stock = (
            StockSeed("own-free", "piece.team_ball", (0.5, 0.0, 0.1), "", alliance="RED"),
            StockSeed("own-pre", "piece.team_ball", (-2.0, 0.0, 0.25), ""),
            StockSeed("own-placed", "piece.team_ball", (1.0, 1.0, 0.5), "", alliance="BLUE"),
            StockSeed("own-cross", "piece.team_ball", (2.0, 0.0, 0.5), "", alliance="RED"),
            StockSeed("own-arr", "piece.team_ball", (2.2, 0.0, 0.5), "", alliance="BLUE"),
            StockSeed("shr-pre", "piece.shared_ring", (-2.0, 0.0, 0.25), ""),
        )
        sup_own = StaffedSupplySpec("sup-own", "RED", "piece.team_ball", 1, (3.0, 0.0, 0.1), "")
        sup_shr = StaffedSupplySpec("sup-shr", "BLUE", "piece.shared_ring", 1, (3.0, 1.0, 0.1), "")
        scen = _make_scenario(stock, preload_ids=("own-pre", "shr-pre"), staffed_supplies=(sup_own, sup_shr))
        all_stock, inactive_idx, _ = build_3d_stock_list(scen, season=season)
        by_id = {s.piece_id: s for s in all_stock}
        self.assertEqual(by_id["own-pre"].alliance, "BLUE")
        self.assertEqual(by_id["sup-own-1"].alliance, "RED")
        self.assertIsNone(by_id["shr-pre"].alliance)
        self.assertIsNone(by_id["sup-shr-1"].alliance)
        stock_bids = list(range(1, len(all_stock) + 1))
        stock_bodies = {bid: s.piece_id for bid, s in zip(stock_bids, all_stock)}
        data = _DummyData(len(all_stock) + 2)
        drv = SimpleNamespace(
            intake_ports=((scen.robots[0].spec.intake, 0, 0),),
            has_climber=False,
            root=0,
            held=[2, 6],
            latched_key=None,
            latched_s=None,
            snapped=False,
        )
        placements = PlacementLedger(season, None)
        placements.piece_support["own-placed"] = "thing.tray blue 1"
        inactive_idx.add(2)
        ctx = {
            "drivers": {"B1": drv},
            "all_stock": all_stock,
            "inactive_idx": inactive_idx,
            "placements": placements,
            "crossing_piece_overrides": {"own-cross": (2.0, 0.0, 0.6)},
            "arrival_piece_overrides": {"own-arr": (2.2, 0.0, 0.6)},
        }
        snap = build_3d_snapshot(scen, data, ctx, stock_bodies, stock_bids, 0.2, [], [])
        pcs = snap["pieces"]
        self.assertEqual(pcs["own-free"]["alliance"], "RED")
        self.assertEqual(pcs["own-pre"]["alliance"], "BLUE")
        self.assertEqual(pcs["own-placed"]["alliance"], "BLUE")
        self.assertEqual(pcs["own-cross"]["alliance"], "RED")
        self.assertEqual(pcs["own-arr"]["alliance"], "BLUE")
        # Control: SHARED preload on BLUE robot must NOT emit 'alliance'.
        self.assertNotIn("alliance", pcs["shr-pre"])


class OpeningPassageWatcherNoneAllianceTests(unittest.TestCase):
    """Tests ensuring OpeningPassageWatcher resolves shared ``none`` openings cleanly."""

    def test_watcher_resolves_shared_none_opening_with_not_applicable(self) -> None:
        """Catches AttributeError when an opening has alliance='none' and field.item expects Blank.NOT_APPLICABLE."""
        geo = SimpleNamespace(
            kind=GeometryKind.OPENING,
            outline=((-0.5, -0.5, 2.0), (0.5, -0.5, 2.0), (0.5, 0.5, 2.0), (-0.5, 0.5, 2.0)),
            through=(0.0, 0.0, -1.0),
        )
        field = _FakeOpeningField({("thing.shared-goal", Blank.NOT_APPLICABLE, 1): geo})
        watcher = OpeningPassageWatcher(field, "thing.shared-goal none 1", "", 0.09)
        self.assertAlmostEqual(watcher.height, 2.0)
        self.assertEqual(watcher.outline.shape, (4, 3))

    def test_watcher_falls_back_to_not_applicable_when_alliance_lookup_misses(self) -> None:
        """Catches lookup failure when an opening key names an alliance but field geometry stores it as shared."""
        geo = SimpleNamespace(
            kind=GeometryKind.OPENING,
            outline=((-0.4, -0.4, 1.5), (0.4, -0.4, 1.5), (0.4, 0.4, 1.5), (-0.4, 0.4, 1.5)),
            through=(0.0, 0.0, -1.0),
        )
        field = _FakeOpeningField({("thing.shared-goal", Blank.NOT_APPLICABLE, 1): geo})
        watcher = OpeningPassageWatcher(field, "thing.shared-goal blue 1", "", 0.09)
        self.assertAlmostEqual(watcher.height, 1.5)

    def test_watcher_missing_opening_raises_contextual_value_error(self) -> None:
        """Failing control: missing opening must raise ValueError naming the key instead of AttributeError."""
        field = _FakeOpeningField({})
        with self.assertRaises(ValueError) as ctx:
            OpeningPassageWatcher(field, "thing.missing-goal none 1", "", 0.09)
        self.assertIn("thing.missing-goal none 1", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
