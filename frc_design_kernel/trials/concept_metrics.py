"""Numeric time-budget tracker, rate limits, staffed supplies and match-outcome summarizer.

Separated from ``concept_spec.py`` to keep every module well below the 600-line ceiling while
re-exporting all symbols from ``concept_spec.py`` for callers.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from .concept_outcome import build_extended_outcome
from .custom_behavior import custom_behavior_report_rows

TIME_BUCKETS = (
    "travelEmptyS",
    "acquireS",
    "travelLoadedS",
    "windowWaitS",
    "deliverS",
    "defendS",
    "endgameS",
    "idleOrDisabledS",
)


@dataclass(frozen=True, slots=True)
class RateLimits:
    """Optional match- or study-wide cap on firing and intake rates (pieces/s)."""

    fire_per_s: float | None = None
    intake_per_s: float | None = None
    basis: str = ""

    def effective_fire_s(self, port_s: float) -> tuple[float, bool]:
        if self.fire_per_s is None or self.fire_per_s <= 0.0:
            return float(port_s), False
        floor_s = 1.0 / float(self.fire_per_s)
        return (floor_s, True) if floor_s > port_s + 1e-9 else (float(port_s), False)

    def effective_intake_s(self, port_s: float) -> tuple[float, bool]:
        if self.intake_per_s is None or self.intake_per_s <= 0.0:
            return float(port_s), False
        floor_s = 1.0 / float(self.intake_per_s)
        return (floor_s, True) if floor_s > port_s + 1e-9 else (float(port_s), False)

    def to_dict(self) -> dict:
        return {
            "firePerS": self.fire_per_s,
            "intakePerS": self.intake_per_s,
            **({"basis": self.basis} if self.basis else {}),
        }


@dataclass(frozen=True, slots=True)
class StaffedSupplySpec:
    """Off-field reserve supply released via a staffed station or chute."""

    supply_id: str
    alliance: str
    kind: str
    count: int
    drop_xyz: tuple[float, float, float]
    area: str
    interval_s: float = 2.0
    max_uncollected: int = 3
    rack_xyz: tuple[float, float, float] | None = None
    chute_top_xyz: tuple[float, float, float] | None = None
    chute_dir_xyz: tuple[float, float, float] = (0.0, 0.0, -1.0)
    blocked_in_auto: bool = False
    station_humans: int = 1
    chute_width_m: float = 0.84
    chute_slots: int = 1
    slot_drops_xy: tuple[tuple[float, float], ...] = ()
    route_id: str = ""
    route_kind: str = "chute"
    opening_key: str = ""
    opening_through: tuple[float, float, float] = (-1.0, 0.0, 0.0)
    target_key: str = ""
    throw_success: float = 0.70
    release_xyz: tuple[float, float, float] | None = None
    buffer_key: str = ""


def chute_slot_lateral_offsets(chute_width_m: float, chute_slots: int) -> tuple[float, ...]:
    """Return lateral offsets along a chute's wall tangent for each physical pickup slot."""
    n = max(1, int(chute_slots or 1))
    if n <= 1:
        return (0.0,)
    span = min(max(0.0, float(chute_width_m) - 0.52), 0.62 * (n - 1))
    step = span / max(1, n - 1)
    return tuple(round((i - 0.5 * (n - 1)) * step, 4) for i in range(n))


def resolve_chute_slots_xy(sup: StaffedSupplySpec) -> tuple[tuple[float, float], ...]:
    """Return field-side robot pickup XY coordinates for each slot of ``sup``."""
    if sup.slot_drops_xy:
        return sup.slot_drops_xy
    offsets = chute_slot_lateral_offsets(sup.chute_width_m, sup.chute_slots)
    if len(offsets) <= 1:
        return ((float(sup.drop_xyz[0]), float(sup.drop_xyz[1])),)
    dx, dy = float(sup.chute_dir_xyz[0]), float(sup.chute_dir_xyz[1])
    hn = (dx * dx + dy * dy) ** 0.5
    ux, uy = (dx / hn, dy / hn) if hn > 1e-6 else (1.0, 0.0)
    tx, ty = -uy, ux
    bx, by = float(sup.drop_xyz[0]), float(sup.drop_xyz[1])
    return tuple((round(bx + tx * lat, 3), round(by + ty * lat, 3)) for lat in offsets)


def _bucket_for(enabled: bool, latched: bool, action: str | None) -> str:
    if not enabled:
        return "idleOrDisabledS"
    if latched or action in ("drive_to_endgame", "climb", "unlatch"):
        return "endgameS"
    return {
        "drive_to_stock": "travelEmptyS", "collect": "acquireS", "drive_to_point": "travelEmptyS",
        "drive_to_score": "travelLoadedS", "drive_to_ferry": "travelLoadedS", "drive_to_bank": "travelLoadedS",
        "stage_for_window": "windowWaitS", "deliver": "deliverS", "ferry_release": "deliverS", "bank_release": "deliverS",
        "defend_shadow": "defendS", "defend_back_off": "defendS",
        "hold_corridor": "defendS", "intercept_peer": "defendS", "block_shot": "defendS",
    }.get(action or "", "idleOrDisabledS")


class TimeBuckets:
    """Pure numeric per-robot tactical time-budget accumulator (no advice strings)."""

    def __init__(self, robot_ids: Iterable[str]):
        rids = list(robot_ids)
        self.buckets = {rid: {b: 0.0 for b in TIME_BUCKETS} for rid in rids}
        self.counts = {
            rid: {
                "trafficEscapes": 0, "confirmTimeouts": 0, "doubleCommits": 0,
                "hesitations": 0, "pinResets": 0, "corridorBlocks": 0,
                "noSolutions": 0, "launchZoneRefusals": 0,
                "obstacleOverlapFrames": 0, "robotOverlapFrames": 0, "ceilingEscapes": 0, "routeLimitBlocks": 0,
            }
            for rid in rids
        }

    def step(
        self, rid: str, dt: float, enabled: bool, latched: bool, action: str | None,
        *, escaped: bool = False, confirm_timeout: bool = False, double_commit: int = 0,
        hesitation: int = 0, pin_reset: bool = False, corridor_block: bool = False,
        no_solution: bool = False, launch_zone_refusal: bool = False,
        obstacle_overlap: bool = False, robot_overlap: bool = False, ceiling_escape: bool = False, route_limit_block: bool = False,
    ) -> None:
        self.buckets[rid][_bucket_for(enabled, latched, action)] += dt
        c = self.counts[rid]
        c["trafficEscapes"] += int(bool(escaped))
        c["confirmTimeouts"] += int(bool(confirm_timeout))
        c["doubleCommits"] += int(double_commit)
        c["hesitations"] += int(hesitation)
        c["pinResets"] += int(bool(pin_reset))
        c["corridorBlocks"] += int(bool(corridor_block))
        c["noSolutions"] += int(bool(no_solution))
        c["launchZoneRefusals"] += int(bool(launch_zone_refusal))
        c["obstacleOverlapFrames"] += int(bool(obstacle_overlap))
        c["robotOverlapFrames"] += int(bool(robot_overlap))
        c["ceilingEscapes"] += int(bool(ceiling_escape))
        c["routeLimitBlocks"] += int(bool(route_limit_block))

    def summarize(self, rid: str, delivered_count: int) -> dict:
        raw = self.buckets[rid]
        active_s = max(1e-6, sum(raw[b] for b in TIME_BUCKETS if b != "idleOrDisabledS"))
        return {
            **{b: round(raw[b], 1) for b in TIME_BUCKETS},
            **{b.removesuffix("S") + "Pct": round(100.0 * raw[b] / active_s, 1) for b in TIME_BUCKETS if b != "idleOrDisabledS"},
            **self.counts[rid],
            "avgSecPerDeliveredPiece": round(active_s / delivered_count, 2) if delivered_count > 0 else None,
        }

    def report(self, delivered_counts: dict[str, int]) -> dict[str, dict]:
        return {rid: self.summarize(rid, delivered_counts.get(rid, 0)) for rid in self.buckets}


def summarize_match_outcome(
    mode: str,
    live_outcome: dict,
    scenario,
    elapsed_s: float,
    st: dict,
    tracker: TimeBuckets,
) -> dict:
    """Build a season-neutral numeric summary from a completed Referee outcome."""
    reading0 = live_outcome["readings"][0]
    credit_counts: dict[str, int] = {}
    for row in reading0["credits"]:
        credit_counts[row["achievement"]] = credit_counts.get(row["achievement"], 0) + int(row["count"])
    alliances = reading0["score"]["alliances"]
    all_viols = [v for r in live_outcome["readings"] for a in r["log"]["alliances"] for v in a["penalties"]]
    rids = [e.id for e in scenario.robots]
    shot_counts = {k: sum(1 for e in st["released"][k] if e["kind"] in ("shot", "place")) for k in rids}
    placed_counts = {k: sum(1 for e in st["released"][k] if e["kind"] == "place") for k in rids}
    ferry_counts = {k: sum(1 for e in st["released"][k] if e["kind"] == "ferry") for k in rids}
    opening_passages = {k: int((st.get("opening_passages") or {}).get(k, 0)) for k in rids}
    raw_missed = st.get("missed_shots") or {}
    missed_shots: dict[str, dict[str, int]] = {}
    for k in rids:
        rm = raw_missed.get(k)
        if isinstance(rm, dict):
            roll_m = int(rm.get("accuracyRollMiss", 0))
            rim_m = int(rm.get("rimOrWallCollision", 0))
            missed_shots[k] = {"total": int(rm.get("total", roll_m + rim_m)), "accuracyRollMiss": roll_m, "rimOrWallCollision": rim_m}
        else:
            tot_m = max(0, max(0, shot_counts[k] - placed_counts[k]) - opening_passages[k])
            missed_shots[k] = {"total": tot_m, "accuracyRollMiss": tot_m, "rimOrWallCollision": 0}
    refused = {
        e.id: scenario.graph.diagnose_refusals(e.spec.to_envelope(), margin_m=scenario.clearance_margin_m)
        for e in scenario.robots
    }
    rate_limited: dict[str, list[str]] = {}
    if scenario.rate_limits is not None:
        for e in scenario.robots:
            flags = []
            if any(scenario.rate_limits.effective_fire_s(o.seconds_per_piece)[1] for o in e.spec.outputs):
                flags.append("fire")
            if any(scenario.rate_limits.effective_intake_s(i.seconds_per_piece)[1] for i in e.spec.inputs):
                flags.append("intake")
            if flags:
                rate_limited[e.id] = flags
    ext = build_extended_outcome(reading0, st, rids)
    banked_counts = ext["bankedCounts"]
    return {
        "mode": mode,
        "elapsedSolverS": round(elapsed_s, 3),
        "blueMatchPoints": alliances["BLUE"]["match_points"]["si"] if "BLUE" in alliances else 0,
        "redMatchPoints": alliances["RED"]["match_points"]["si"] if "RED" in alliances else 0,
        "creditCounts": credit_counts,
        "violationCount": len(all_viols),
        "peakPitchDeg": {k: round(st["peak_pitch"][k], 2) for k in rids},
        "sustainedPitchSec": {k: round(float((st.get("sustained_pitch_s") or {}).get(k, 0.0)), 2) for k in rids},
        "peakUprightHeightM": {k: round(st["peak_height"][k], 4) for k in rids},
        "peakExtensionM": {k: round(st["peak_ext"][k], 4) for k in rids},
        "capturedCounts": {k: len(st["captured"][k]) for k in rids},
        "shotCounts": shot_counts,
        "openingPassages": opening_passages,
        "missedShots": missed_shots,
        "selfHitCount": {k: int((st.get("self_hit_count") or {}).get(k, 0)) for k in rids},
        "shotObstructedBySelf": {k: int((st.get("self_hit_count") or {}).get(k, 0)) > 0 for k in rids},
        "placedCounts": placed_counts,
        "ferryCounts": ferry_counts,
        "latchedAtS": {k: st["latched"][k] for k in rids},
        "driverProfiles": {e.id: e.driver.id for e in scenario.robots},
        "customBehaviors": custom_behavior_report_rows((e.id, e.policy) for e in scenario.robots),
        "clearanceMarginM": scenario.clearance_margin_m,
        "refusedCorridors": refused,
        "corridorTagFrames": st.get("tag_frames", {k: {} for k in rids}),
        "rateLimitsInEffect": scenario.rate_limits.to_dict() if scenario.rate_limits is not None else None,
        "rateLimitedRobots": rate_limited,
        "timeBuckets": tracker.report({k: shot_counts[k] + ferry_counts[k] + banked_counts[k] for k in rids}),
        **ext,
    }
