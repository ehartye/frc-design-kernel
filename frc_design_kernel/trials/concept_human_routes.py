"""Season-neutral human delivery routes, two-way off-field banking, and Referee emission.

Derives human-assisted feed routes (elevated ramp, floor opening, over-barrier throws) and
robot-to-off-field storage banking routes purely from native ``game_model`` ``Route``, ``Supply``,
``Limit``, ``Achievement``, ``Thing``, ``Zone``, and ``FieldGeometry`` rows.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from math import copysign, cos, hypot, sin, sqrt

from game_model import plane
from game_model.field import Piece, Thing, Zone
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route, Supply
from game_model.rules import Limit
from game_model.scoring import Achievement, unwrap
from game_model.sizes import Dimension
from game_model.vocab import Alliance, Belonging, Measure, ThingKind, ZoneForm

from .concept_metrics import StaffedSupplySpec

GRAVITY = 9.81
_DEFAULT_BUFFER_CAP = 25


@dataclass(frozen=True, slots=True)
class BankingTargetSpec:
    """Season-neutral off-field storage target reached by a robot through a perimeter opening."""

    alliance: str
    route_id: str
    key: str
    opening_key: str
    opening_through: tuple[float, float, float]
    approach_xy: tuple[float, float]
    drop_xyz: tuple[float, float, float]
    capacity_pieces: int = _DEFAULT_BUFFER_CAP
    during_periods: tuple[str, ...] = ()
    lane_drops_xyz: tuple[tuple[float, float, float], ...] = ()


@dataclass(slots=True)
class _BufferedItem:
    idx: int
    piece_id: str
    pose_xyz: tuple[float, float, float] | None
    robot_id: str
    t_deposit: float


class OffFieldBufferPool:
    """FIFO off-field storage pool linking robot banking to human retrieval without duplicating piece IDs."""

    def __init__(self, targets: Sequence[BankingTargetSpec] = ()) -> None:
        self._targets: dict[tuple[str, str], BankingTargetSpec] = {}
        self._queues: dict[tuple[str, str], list[_BufferedItem]] = {}
        self._active_indices: set[int] = set()
        self._active_pieces: set[str] = set()
        self._banked_by_robot: dict[str, int] = {}
        self._banked_by_key: dict[tuple[str, str], int] = {}
        self.deposit_log: list[dict] = []
        for tgt in targets:
            self.register_target(tgt)

    def register_target(self, target: BankingTargetSpec) -> None:
        key = (target.alliance.upper(), target.key)
        self._targets[key] = target
        self._queues.setdefault(key, [])

    def capacity(self, alliance: str, buffer_key: str) -> int:
        tgt = self._targets.get((alliance.upper(), buffer_key))
        return int(tgt.capacity_pieces) if tgt is not None else _DEFAULT_BUFFER_CAP

    def count(self, alliance: str, buffer_key: str) -> int:
        return len(self._queues.get((alliance.upper(), buffer_key), ()))

    def remaining_capacity(self, alliance: str, buffer_key: str) -> int:
        return max(0, self.capacity(alliance, buffer_key) - self.count(alliance, buffer_key))

    def has_space(self, alliance: str, buffer_key: str) -> bool:
        return self.remaining_capacity(alliance, buffer_key) > 0

    def contains_idx(self, idx: int) -> bool: return idx in self._active_indices
    def contains_piece(self, piece_id: str) -> bool: return piece_id in self._active_pieces

    def storage_pose(self, alliance: str, buffer_key: str, slot_offset: int = 0) -> tuple[float, float, float] | None:
        tgt = self._targets.get((alliance.upper(), buffer_key))
        if tgt is None:
            return None
        lanes = tgt.lane_drops_xyz or (tgt.drop_xyz,)
        k = self.count(alliance, buffer_key) + max(0, slot_offset)
        base, layer, row = lanes[k % len(lanes)], k // max(1, len(lanes) * 3), (k // len(lanes)) % 3
        nx, ny = float(tgt.opening_through[0]), float(tgt.opening_through[1])
        hn = hypot(nx, ny) or 1.0
        return (round(float(base[0]) + (nx / hn) * (0.12 * row), 4), round(float(base[1]) + (ny / hn) * (0.12 * row), 4), round(max(0.06, float(base[2])) + 0.08 * layer, 4))

    def deposit(
        self, alliance: str, buffer_key: str, idx: int, piece_id: str, *,
        t: float = 0.0, robot_id: str = "", route_id: str = "", pose_xyz: tuple[float, float, float] | None = None,
    ) -> bool:
        al = alliance.upper()
        if idx in self._active_indices or piece_id in self._active_pieces or not self.has_space(al, buffer_key):
            return False
        stored_pose = pose_xyz if pose_xyz is not None else self.storage_pose(al, buffer_key)
        self._queues.setdefault((al, buffer_key), []).append(_BufferedItem(idx, piece_id, stored_pose, robot_id, t))
        self._active_indices.add(idx)
        self._active_pieces.add(piece_id)
        self._banked_by_key[(al, buffer_key)] = self._banked_by_key.get((al, buffer_key), 0) + 1
        if robot_id:
            self._banked_by_robot[robot_id] = self._banked_by_robot.get(robot_id, 0) + 1
        self.deposit_log.append({"t": round(float(t), 4), "alliance": al, "bufferKey": buffer_key, "routeId": route_id, "robot": robot_id, "piece": piece_id, "idx": idx})
        return True

    def peek(self, alliance: str, buffer_key: str) -> tuple[int, str, tuple[float, float, float] | None] | None:
        q = self._queues.get((alliance.upper(), buffer_key))
        return (q[0].idx, q[0].piece_id, q[0].pose_xyz) if q else None

    def pop(self, alliance: str, buffer_key: str) -> tuple[int, str, tuple[float, float, float] | None] | None:
        q = self._queues.get((alliance.upper(), buffer_key))
        if not q:
            return None
        item = q.pop(0)
        self._active_indices.discard(item.idx)
        self._active_pieces.discard(item.piece_id)
        return (item.idx, item.piece_id, item.pose_xyz)

    def available_for_supply(self, sup: StaffedSupplySpec, supply_queues: Mapping[str, Sequence[int]]) -> int:
        bkey = getattr(sup, "buffer_key", "")
        return len(supply_queues.get(sup.supply_id, ())) + (self.count(sup.alliance, bkey) if bkey else 0)

    def pop_for_supply(self, sup: StaffedSupplySpec, supply_queues: dict[str, list[int]]) -> tuple[int, tuple[float, float, float] | None] | None:
        q = supply_queues.get(sup.supply_id)
        if q:
            return (q.pop() if sup.rack_xyz is not None else q.pop(0), None)
        bkey = getattr(sup, "buffer_key", "")
        if bkey and (res := self.pop(sup.alliance, bkey)) is not None:
            return (res[0], res[2])
        return None

    def total_banked(self, alliance: str | None = None) -> int:
        if alliance is None:
            return sum(self._banked_by_key.values())
        al = alliance.upper()
        return sum(v for (a, _), v in self._banked_by_key.items() if a == al)

    def banked_by_robot(self) -> dict[str, int]: return dict(self._banked_by_robot)
    def snapshot_counts(self) -> dict[tuple[str, str], int]: return {k: len(v) for k, v in self._queues.items()}


def _pt_in_poly(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y, inside, n = float(xy[0]), float(xy[1]), False, len(poly)
    for i in range(n):
        x0, y0 = float(poly[i][0]), float(poly[i][1])
        x1, y1 = float(poly[(i + 1) % n][0]), float(poly[(i + 1) % n][1])
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def resolve_person_role_id(season) -> str | None:
    """Resolve the native ``ThingKind.PERSON`` piece-handling role ID from ``season``."""
    if season is None or not hasattr(season, "of_type"):
        return None
    for ach in season.of_type(Achievement):
        custody = getattr(getattr(ach, "test", None), "person_custody", None)
        role = unwrap(getattr(custody, "role", None)) if custody is not None else None
        if isinstance(role, Thing) and role.kind is ThingKind.PERSON:
            return role.id
    for rt in season.of_type(Route):
        if not any(isinstance(unwrap(p), Piece) for p in rt.pieces):
            continue
        mover = unwrap(rt.moved_by)
        if mover.kind is ThingKind.PERSON and getattr(mover, "belongs", None) is not Belonging.SHARED:
            return mover.id
        if mover.kind is ThingKind.GROUPING:
            persons = [unwrap(m) for m in getattr(mover, "members", ()) if getattr(unwrap(m), "kind", None) is ThingKind.PERSON and getattr(unwrap(m), "belongs", None) is not Belonging.SHARED]
            if persons:
                return persons[-1].id
    return None


def clamp_outside_tape_planes(xy: tuple[float, float], field, season, alliance: Alliance | str, margin_m: float = 0.18) -> tuple[float, float]:
    """Ensure an off-field human coordinate stays outside native tape-plane reach boundaries."""
    px, py = float(xy[0]), float(xy[1])
    if field is None or season is None or not hasattr(season, "of_type"):
        return (round(px, 3), round(py, 3))
    al_enum = alliance if isinstance(alliance, Alliance) else Alliance[str(alliance).upper()]
    plane_ids = {
        unwrap(lim.reference).id for lim in season.of_type(Limit)
        if getattr(lim, "measure", None) is Measure.EXTENSION and isinstance(unwrap(getattr(lim, "reference", None)), Zone) and getattr(unwrap(lim.reference), "form", None) is ZoneForm.PLANE
    }
    if not plane_ids:
        return (round(px, 3), round(py, 3))
    for it in getattr(field, "items", ()):
        if it.kind != GeometryKind.OPENING or it.of not in plane_ids or it.alliance != al_enum:
            continue
        pts, thr = getattr(it, "outline", ()), getattr(it, "through", ())
        if len(pts) < 3 or len(thr) < 3:
            continue
        xs, ys = [float(p[0]) for p in pts], [float(p[1]) for p in pts]
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        hn = hypot(float(thr[0]), float(thr[1]))
        if hn < 1e-6 or not (min(xs) - 0.35 <= px <= max(xs) + 0.35 and min(ys) - 0.35 <= py <= max(ys) + 0.35):
            continue
        ux, uy = float(thr[0]) / hn, float(thr[1]) / hn
        signed = (px - cx) * ux + (py - cy) * uy
        if signed > -margin_m:
            px, py = px - ux * (signed + margin_m), py - uy * (signed + margin_m)
    return (round(px, 3), round(py, 3))


def build_people_roster(human_mannequins: Sequence[dict], active_robots: Sequence | Mapping, *, season=None, field=None) -> dict[str, dict]:
    """Build ``snapshot['people']`` for active alliances, matching active ``team_slot`` and tape limits."""
    slots_by_al: dict[str, list[int]] = {}
    items = active_robots.values() if isinstance(active_robots, Mapping) else active_robots
    for r in items:
        al = str(r.get("alliance", "") if isinstance(r, Mapping) else getattr(r, "alliance", "")).upper()
        slot = r.get("slot") if isinstance(r, Mapping) else getattr(r, "slot", None)
        if al in ("BLUE", "RED") and isinstance(slot, int) and not isinstance(slot, bool) and slot >= 1:
            if slot not in slots_by_al.setdefault(al, []):
                slots_by_al[al].append(slot)
    for lst in slots_by_al.values():
        lst.sort()
    season_role = resolve_person_role_id(season)
    per_al_idx: dict[str, int] = {}
    roster: dict[str, dict] = {}
    for m in human_mannequins or ():
        if m.get("role") != "human_player":
            continue
        al = str(m.get("alliance", "")).upper()
        al_slots = slots_by_al.get(al)
        role_id = str(m.get("personRole") or season_role or "")
        if not al_slots or not role_id:
            continue
        pos = m.get("pos", ())
        if field is not None and season is not None and len(pos) >= 2 and isinstance(pos, list):
            pos[0], pos[1] = clamp_outside_tape_planes((float(pos[0]), float(pos[1])), field, season, al)
        idx = per_al_idx.get(al, 0)
        per_al_idx[al] = idx + 1
        raw_slot = m.get("teamSlot")
        team_slot = int(raw_slot) if isinstance(raw_slot, int) and raw_slot in al_slots else al_slots[idx % len(al_slots)]
        roster[str(m["id"])] = {"role": role_id, "alliance": al, "team_slot": team_slot}
    return roster


def clamp_point_to_opening_plane(
    release_xyz: Sequence[float], arrival_xyz: Sequence[float], opening_outline: Sequence[Sequence[float]], opening_through: Sequence[float],
) -> tuple[float, float, float]:
    """Intersect ``release -> arrival`` with the opening plane and clamp inside ``opening_outline``."""
    nx, ny, nz = float(opening_through[0]), float(opening_through[1]), float(opening_through[2])
    n_len = sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    ux, uy, uz = nx / n_len, ny / n_len, nz / n_len
    rx, ry, rz = float(release_xyz[0]), float(release_xyz[1]), float(release_xyz[2])
    ax, ay, az = float(arrival_xyz[0]), float(arrival_xyz[1]), float(arrival_xyz[2])
    if len(opening_outline) < 3:
        return (round(0.5 * (rx + ax), 6), round(0.5 * (ry + ay), 6), round(0.5 * (rz + az), 6))
    pts = [(float(p[0]), float(p[1]), float(p[2])) for p in opening_outline]
    piv = pts[0]
    d0 = (rx - piv[0]) * ux + (ry - piv[1]) * uy + (rz - piv[2]) * uz
    d1 = (ax - piv[0]) * ux + (ay - piv[1]) * uy + (az - piv[2]) * uz
    alpha = max(0.0, min(1.0, -d0 / (d1 - d0))) if abs(d1 - d0) > 1e-9 else 0.5
    px, py, pz = rx + alpha * (ax - rx), ry + alpha * (ay - ry), rz + alpha * (az - rz)
    dist = (px - piv[0]) * ux + (py - piv[1]) * uy + (pz - piv[2]) * uz
    px, py, pz = px - dist * ux, py - dist * uy, pz - dist * uz
    drop = max(range(3), key=lambda i: abs((ux, uy, uz)[i]))
    keep = [i for i in range(3) if i != drop]
    ring = tuple((pt[keep[0]], pt[keep[1]]) for pt in pts)
    ctr_2d = (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))
    pt_2d = ((px, py, pz)[keep[0]], (px, py, pz)[keep[1]])
    if not plane.contains(ring, pt_2d):
        lo, hi = 0.0, 1.0
        for _ in range(28):
            mid = 0.5 * (lo + hi)
            if plane.contains(ring, (ctr_2d[0] + mid * (pt_2d[0] - ctr_2d[0]), ctr_2d[1] + mid * (pt_2d[1] - ctr_2d[1]))):
                lo = mid
            else:
                hi = mid
        s = max(0.0, lo * 0.96)
        pt_2d = (ctr_2d[0] + s * (pt_2d[0] - ctr_2d[0]), ctr_2d[1] + s * (pt_2d[1] - ctr_2d[1]))
    coords = [px, py, pz]
    coords[keep[0]], coords[keep[1]] = pt_2d[0], pt_2d[1]
    coords[drop] = piv[drop] - sum((coords[i] - piv[i]) * (ux, uy, uz)[i] for i in keep) / ((ux, uy, uz)[drop] or 1.0)
    return (round(coords[0], 6), round(coords[1], 6), round(coords[2], 6))


def solve_over_barrier_arc(
    release_xyz: Sequence[float], target_xyz: Sequence[float], barrier_top_z: float, *, n: int = 14,
) -> tuple[tuple[float, float, float], float, list[list[float]]]:
    """Compute a ballistic velocity and sampled arc from ``release_xyz`` clearing ``barrier_top_z + 0.18``."""
    rx, ry, rz = float(release_xyz[0]), float(release_xyz[1]), float(release_xyz[2])
    tx, ty, tz = float(target_xyz[0]), float(target_xyz[1]), float(target_xyz[2])
    z_peak = max(rz + 0.25, tz + 0.30, float(barrier_top_z) + 0.18)
    flight_s = max(0.35, sqrt(2.0 * max(0.10, z_peak - rz) / GRAVITY) + sqrt(2.0 * max(0.02, z_peak - tz) / GRAVITY))
    vx, vy, vz = (tx - rx) / flight_s, (ty - ry) / flight_s, (tz - rz + 0.5 * GRAVITY * flight_s * flight_s) / flight_s
    arc = [[round(rx + vx * (tau := flight_s * k / max(1, n)), 3), round(ry + vy * tau, 3), round(rz + vz * tau - 0.5 * GRAVITY * tau * tau, 3)] for k in range(n + 1)]
    return (round(vx, 4), round(vy, 4), round(vz, 4)), round(flight_s, 4), arc


def emit_human_delivery(
    *, piece_id: str, piece_kind: str, person_id: str, release_xyz: Sequence[float], arrival_xyz: Sequence[float],
    opening_key: str, opening_through: Sequence[float], t_rel: float, t_cross: float, t_arrive: float | None = None,
    opening_outline: Sequence[Sequence[float]] = (), route_kind: str = "chute", wall_top_z: float | None = None,
    target: object | None = None, throw_succeeded: bool = False, events_out: list[dict] | None = None, deliveries_out: list[dict] | None = None,
) -> dict:
    """Emit direction-verified crossing event, Referee ``PieceDelivery``, and optional throw passage."""
    rel = (float(release_xyz[0]), float(release_xyz[1]), float(release_xyz[2]))
    arr = (float(arrival_xyz[0]), float(arrival_xyz[1]), float(arrival_xyz[2]))
    thr = (float(opening_through[0]), float(opening_through[1]), float(opening_through[2]))
    direction = "FORWARD" if ((arr[0] - rel[0]) * thr[0] + (arr[1] - rel[1]) * thr[1] + (arr[2] - rel[2]) * thr[2]) >= 0.0 else "REVERSE"
    cross_xyz = clamp_point_to_opening_plane(rel, arr, opening_outline, thr)
    t_c, t_r = round(float(t_cross), 6), round(float(t_rel), 6)
    crossing_ev = {"key": opening_key, "at": t_c, "piece": piece_id, "person": person_id, "direction": direction}
    delivery = {"piece": piece_id, "person": person_id, "released_at": t_r, "released_from": [round(v, 4) for v in rel], "crossings": [{"key": opening_key, "at": t_c}]}
    if events_out is not None:
        events_out.append(crossing_ev)
    if deliveries_out is not None:
        deliveries_out.append(delivery)
    arc, passage_events = None, []
    if route_kind in ("over_wall", "over_wall_score"):
        aim = getattr(target, "center_xyz", arr) if (route_kind == "over_wall_score" and throw_succeeded and target is not None) else arr
        _, flight_s, arc = solve_over_barrier_arc(rel, aim, float(wall_top_z) if wall_top_z is not None else max(rel[2] + 0.5, 2.0))
        if route_kind == "over_wall_score" and throw_succeeded and target is not None:
            t_entry = round(max(t_c + 0.04, (float(t_arrive) + 0.04) if t_arrive is not None else (t_c + max(0.05, flight_s * 0.65))), 6)
            tgt_op, tgt_sen = getattr(target, "opening_key", ""), getattr(target, "sensor_key", "")
            if tgt_op:
                passage_events.append({"key": tgt_op, "at": t_entry, "piece": piece_id, "robot": None, "direction": "FORWARD"})
                if tgt_sen:
                    passage_events.append({"key": tgt_sen, "at": round(t_entry + 0.12, 6), "piece": piece_id, "robot": None, "direction": "FORWARD", "entry": {"key": tgt_op, "at": t_entry}})
    return {
        "direction": direction, "cross_xyz": cross_xyz, "crossing_event": crossing_ev, "delivery": delivery,
        "crossing_piece": {"kind": piece_kind, "at": list(cross_xyz)},
        "arrival_piece": {"kind": piece_kind, "at": [round(v, 4) for v in arr]},
        "ballistic_arc": arc, "passage_events": passage_events,
    }


def _mover_matches(mover, kind: ThingKind) -> bool:
    if getattr(mover, "kind", None) is kind:
        return kind is ThingKind.ROBOT or getattr(mover, "belongs", None) is not Belonging.SHARED
    if getattr(mover, "kind", None) is ThingKind.GROUPING:
        return any(_mover_matches(unwrap(m), kind) for m in getattr(mover, "members", ()))
    return False


def _find_item(field, of_id: str, kind: GeometryKind | None, alliance: Alliance):
    return next((it for it in getattr(field, "items", ()) if it.of == of_id and (kind is None or it.kind == kind) and it.alliance == alliance), None)


def _shape_bounds(item) -> tuple[float, float, float, float, float, float] | None:
    pts = [(float(p[0]), float(p[1])) for pc in getattr(item, "pieces", ()) for p in pc.plan]
    if not pts:
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return (min(xs), max(xs), min(ys), max(ys), min(float(pc.band[0]) for pc in item.pieces), max(float(pc.band[1]) for pc in item.pieces))


def _divider_offset(field, opening_item, alliance: Alliance) -> float:
    pts = [(float(p[0]), float(p[1])) for p in getattr(opening_item, "outline", ())]
    if len(pts) < 3 or field is None:
        return 0.0
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    for it in getattr(field, "items", ()):
        if it.kind == GeometryKind.SHAPE and it.alliance == alliance and it.of != opening_item.of and (b := _shape_bounds(it)) is not None:
            if max(b[1] - b[0], b[3] - b[2]) <= 0.20 and hypot(0.5 * (b[0] + b[1]) - cx, 0.5 * (b[2] + b[3]) - cy) <= 0.45:
                return 0.21
    return 0.0


def _supply_count_and_cap(season, place_id: str, piece_id: str) -> tuple[int, int]:
    sup_count, cap = 0, _DEFAULT_BUFFER_CAP
    for s in season.of_type(Supply):
        if unwrap(s.at).id == place_id and isinstance(unwrap(s.piece), Piece) and unwrap(s.piece).id == piece_id:
            sup_count = max(sup_count, int(getattr(s.least, "si", None) or getattr(s.most, "si", None) or 0))
    for d in season.of_type(Dimension):
        if unwrap(d.of).id == place_id and getattr(d, "measure", None) is Measure.HOLDS:
            if hasattr(nom := getattr(getattr(d, "value", None), "nominal", None), "si") and nom.si:
                cap = int(round(float(nom.si)))
    return sup_count, cap


def _inward_unit(cx: float, cy: float, boundary: Sequence[tuple[float, float]]) -> tuple[float, float]:
    bx = sum(float(p[0]) for p in boundary) / len(boundary) if boundary else 0.0
    by = sum(float(p[1]) for p in boundary) / len(boundary) if boundary else 0.0
    dx, dy = bx - cx, by - cy
    hn = hypot(dx, dy) or 1.0
    return (dx / hn, dy / hn)


def _best_from_xy(from_sh, cx: float, cy: float, ix: float, iy: float, dy_lat: float) -> tuple[float, float, float, float]:
    pcs = [pc for pc in getattr(from_sh, "pieces", ()) if len(pc.plan) >= 3] if from_sh is not None else []
    if not pcs:
        return cx - ix * 0.45, cy - iy * 0.45 + dy_lat, 0.08, 0.16
    best_pc = max(pcs, key=lambda pc: (max(p[0] for p in pc.plan) - min(p[0] for p in pc.plan)) * (max(p[1] for p in pc.plan) - min(p[1] for p in pc.plan)))
    xs, ys = [float(p[0]) for p in best_pc.plan], [float(p[1]) for p in best_pc.plan]
    rx, ry = max(min(xs) + 0.15, min(max(xs) - 0.15, cx - ix * 0.45)), max(min(ys) + 0.15, min(max(ys) - 0.15, cy - iy * 0.45 + dy_lat))
    if not _pt_in_poly((rx, ry), best_pc.plan):
        rx, ry = sum(xs) / len(xs), sum(ys) / len(ys)
    return rx, ry, float(best_pc.band[0]), float(best_pc.band[1])


def _build_banking_target(rt, season, field, boundary: Sequence[tuple[float, float]], alliance: Alliance) -> BankingTargetSpec | None:
    al_name, to_row, thr_row = alliance.name, unwrap(rt.to_place), (unwrap(rt.through[0]) if rt.through else None)
    if thr_row is None:
        return None
    op, to_sh = _find_item(field, thr_row.id, GeometryKind.OPENING, alliance), _find_item(field, to_row.id, GeometryKind.SHAPE, alliance)
    if op is None or not getattr(op, "outline", ()) or to_sh is None:
        return None
    pts = [(float(p[0]), float(p[1]), float(p[2])) for p in op.outline]
    ox, oy, oz = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), sum(p[2] for p in pts) / len(pts)
    thr = getattr(op, "through", (1.0, 0.0, 0.0))
    tn = sqrt(sum(float(v) ** 2 for v in thr[:3])) or 1.0
    n_vec = (round(float(thr[0]) / tn, 4), round(float(thr[1]) / tn, 4), round(float(thr[2]) / tn, 4))
    hn = hypot(n_vec[0], n_vec[1]) or 1.0
    ux, uy, tx, ty = n_vec[0] / hn, n_vec[1] / hn, -n_vec[1] / hn, n_vec[0] / hn
    lat, sgn_clear = _divider_offset(field, op, alliance), (-copysign(1.0, oy) if abs(oy) > 0.25 else 1.0)
    z_mid = round(max(0.06, min(0.18, oz)), 3)
    lane_drops = ((round(ox + ux * 0.38 + tx * lat * sgn_clear, 3), round(oy + uy * 0.38 + ty * lat * sgn_clear, 3), z_mid), (round(ox + ux * 0.38 - tx * lat * sgn_clear, 3), round(oy + uy * 0.38 - ty * lat * sgn_clear, 3), z_mid)) if lat > 0.0 else ((round(ox + ux * 0.38, 3), round(oy + uy * 0.38, 3), z_mid),)
    app_x, app_y = ox - ux * 0.62 + tx * (lat * 0.5 * sgn_clear), oy - uy * 0.62 + ty * (lat * 0.5 * sgn_clear)
    if boundary and not _pt_in_poly((app_x, app_y), boundary):
        ix, iy = _inward_unit(ox, oy, boundary)
        app_x, app_y = ox + ix * 0.62, oy + iy * 0.62
    pid = next((unwrap(p).id for p in rt.pieces if isinstance(unwrap(p), Piece)), "")
    return BankingTargetSpec(
        alliance=al_name, route_id=rt.id, key=f"{to_row.id} {al_name.lower()} {to_sh.copy}",
        opening_key=f"{op.of} {al_name.lower()} {op.copy}", opening_through=n_vec,
        approach_xy=(round(app_x, 3), round(app_y, 3)), drop_xyz=lane_drops[0],
        capacity_pieces=_supply_count_and_cap(season, to_row.id, pid)[1],
        during_periods=tuple(p.id for p in getattr(rt, "during", ())), lane_drops_xyz=lane_drops,
    )


def _build_person_route_spec(
    rt, season, field, boundary: Sequence[tuple[float, float]], alliance: Alliance, robot_bank_places: set[str], route_modes: set[str] | None,
) -> StaffedSupplySpec | None:
    pid = next((unwrap(p).id for p in rt.pieces if isinstance(unwrap(p), Piece)), None)
    thr_row = unwrap(rt.through[0]) if rt.through else None
    if not pid or thr_row is None:
        return None
    al_name, from_row = alliance.name, unwrap(rt.from_place)
    op = _find_item(field, thr_row.id, GeometryKind.OPENING, alliance)
    sh_thr = op if op is not None else _find_item(field, thr_row.id, GeometryKind.SHAPE, alliance)
    from_sh = _find_item(field, from_row.id, GeometryKind.SHAPE, alliance)
    if sh_thr is None:
        return None
    if op is not None and getattr(op, "outline", ()):
        pts = [(float(p[0]), float(p[1]), float(p[2])) for p in op.outline]
        cx, cy, z_lo = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), min(p[2] for p in pts)
        thr = getattr(op, "through", (-1.0, 0.0, 0.0))
        tn = sqrt(sum(float(v) ** 2 for v in thr[:3])) or 1.0
        n_vec = (round(float(thr[0]) / tn, 4), round(float(thr[1]) / tn, 4), round(float(thr[2]) / tn, 4))
        route_kind, op_key, lat = ("chute" if z_lo >= 0.35 else "floor_feed"), f"{op.of} {al_name.lower()} {op.copy}", _divider_offset(field, op, alliance)
        ix0, iy0 = _inward_unit(cx, cy, boundary)
        oh = hypot(n_vec[0], n_vec[1])
        sgn_n = 1.0 if (n_vec[0] * ix0 + n_vec[1] * iy0) >= 0.0 else -1.0
        ix, iy = (sgn_n * n_vec[0] / oh, sgn_n * n_vec[1] / oh) if oh > 0.25 else (ix0, iy0)
    else:
        if (b := _shape_bounds(sh_thr)) is None:
            return None
        cx, cy = 0.5 * (b[0] + b[1]), 0.5 * (b[2] + b[3])
        ix, iy = _inward_unit(cx, cy, boundary)
        n_vec = (round(ix, 4), round(iy, 4), 0.0)
        route_kind = "over_wall_score" if (route_modes and "over_wall_score" in route_modes and "over_wall" not in route_modes) else "over_wall"
        op_key, lat = f"{sh_thr.of} {al_name.lower()} {sh_thr.copy}", 0.0
    if route_modes is not None and route_kind not in route_modes:
        if not (route_kind == "over_wall" and "over_wall_score" in route_modes):
            return None
        route_kind = "over_wall_score"
    tx, ty = -iy, ix
    sgn_clear = 1.0 if ((ty * cy) <= 0.0 or abs(cy) <= 0.25) else -1.0
    dx_lat, dy_lat = tx * lat * sgn_clear, ty * lat * sgn_clear
    rx, ry, bz0, bz1 = _best_from_xy(from_sh, cx, cy, ix, iy, dy_lat)
    rx += dx_lat if route_kind not in ("over_wall", "over_wall_score") else 0.0
    if route_kind in ("over_wall", "over_wall_score"):
        rx, ry = clamp_outside_tape_planes((rx, ry), field, season, alliance, 0.22) if boundary else (rx, ry)
        rel_xyz, drop_x, drop_y = (round(rx, 3), round(ry, 3), 1.25), cx + ix * 1.65, ry
    else:
        rz = 0.5 * (bz0 + bz1) if route_kind == "chute" else max(0.08, min(0.16, 0.5 * (bz0 + bz1)))
        rel_xyz, drop_x, drop_y = (round(rx, 3), round(ry, 3), round(rz, 3)), cx + ix * 0.58 + dx_lat, cy + iy * 0.58 + dy_lat
    if boundary:
        bys = [float(p[1]) for p in boundary]
        drop_y = max(min(bys) + 0.45, min(max(bys) - 0.45, drop_y))
    drop_xyz = (round(drop_x, 3), round(drop_y, 3), 0.12)
    bkey = f"{from_row.id} {al_name.lower()} {from_sh.copy}" if (from_row.id in robot_bank_places and from_sh is not None) else ""
    area_key = next((f"{it.of} {al_name.lower()} {it.copy}" for it in getattr(field, "items", ()) if it.kind == GeometryKind.SHAPE and it.of.startswith("zone.") and it.alliance == alliance and any(len(pc.plan) >= 3 and _pt_in_poly((drop_xyz[0], drop_xyz[1]), pc.plan) for pc in it.pieces)), f"zone.field {al_name.lower()} 1")
    return StaffedSupplySpec(
        supply_id=f"{route_kind.replace('_', '-')}-{al_name.lower()}", alliance=al_name, kind=pid, count=_supply_count_and_cap(season, from_row.id, pid)[0],
        drop_xyz=drop_xyz, area=area_key, interval_s=1.85, max_uncollected=3, rack_xyz=None, chute_top_xyz=None,
        chute_dir_xyz=(round(ix, 4), round(iy, 4), 0.0), blocked_in_auto=False, station_humans=1,
        route_id=rt.id, route_kind=route_kind, opening_key=op_key, opening_through=n_vec, release_xyz=rel_xyz, buffer_key=bkey,
    )


def extract_season_human_routes(
    season, field, scenario_robots: Sequence | None = None, *, route_modes: Sequence[str] | str | None = None,
    polygons: Sequence = (), boundary: Sequence[tuple[float, float]] = (),
) -> tuple[list[StaffedSupplySpec], list[BankingTargetSpec]]:
    """Season-neutrally extract human delivery ``StaffedSupplySpec``s and ``BankingTargetSpec``s from ``Route`` rows."""
    if season is None or field is None or not hasattr(season, "of_type"):
        return [], []
    del scenario_robots, polygons
    b_pts = tuple((float(p[0]), float(p[1])) for p in (boundary or getattr(field, "boundary", ())))
    modes = None if route_modes is None or "all" in (raw := (route_modes,) if isinstance(route_modes, str) else tuple(route_modes)) else set(raw)
    routes, robot_bank_places, banking, supplies = list(season.of_type(Route)), set(), [], []
    for rt in routes:
        if _mover_matches(rt.moved_by, ThingKind.ROBOT) and any(isinstance(unwrap(p), Piece) for p in rt.pieces):
            to_row = unwrap(rt.to_place)
            if getattr(to_row, "kind", None) is not ThingKind.FIELD:
                robot_bank_places.add(to_row.id)
                for al in (Alliance.BLUE, Alliance.RED):
                    if (bt := _build_banking_target(rt, season, field, b_pts, al)) is not None:
                        banking.append(bt)
    for rt in routes:
        if _mover_matches(rt.moved_by, ThingKind.PERSON) and any(isinstance(unwrap(p), Piece) for p in rt.pieces):
            to_row = unwrap(rt.to_place)
            if getattr(to_row, "kind", None) is ThingKind.FIELD or "field" in to_row.id:
                for al in (Alliance.BLUE, Alliance.RED):
                    if (spec := _build_person_route_spec(rt, season, field, b_pts, al, robot_bank_places, modes)) is not None:
                        supplies.append(spec)
    return supplies, banking


def merge_route_supplies(
    base_chutes: list[StaffedSupplySpec], season, field, route_modes: Sequence[str] | str | None, polygons: Sequence, boundary: Sequence[tuple[float, float]],
) -> list[StaffedSupplySpec]:
    """Enrich existing chute supplies with native route metadata and append requested ``route_modes``."""
    extra_sups, _ = extract_season_human_routes(season, field, route_modes=route_modes, polygons=polygons, boundary=boundary)
    by_al_kind = {(s.alliance, s.route_kind): s for s in extra_sups}
    merged = [
        replace(s, route_id=s.route_id or es.route_id, opening_key=s.opening_key or es.opening_key,
                opening_through=es.opening_through if not s.opening_key else s.opening_through,
                release_xyz=s.release_xyz or es.release_xyz, buffer_key=s.buffer_key or es.buffer_key)
        if (es := by_al_kind.get((s.alliance, s.route_kind))) is not None else s
        for s in base_chutes
    ]
    if route_modes is not None:
        seen = {(s.alliance, s.route_kind) for s in merged}
        merged.extend(es for es in extra_sups if (es.alliance, es.route_kind) not in seen)
    return merged


def audit_human_players_qc(
    scenario, mannequins: Sequence[Mapping] | None = None, visual_frames: Sequence[Mapping] | None = None,
) -> tuple[list[dict], dict]:
    """Verify active human players belong to an active robot alliance and face toward the play field."""
    mans = list(mannequins or ())
    active_als = {str(getattr(e, "alliance", "")).upper() for e in getattr(scenario, "robots", ())}
    x_lo, x_hi, y_lo, y_hi = getattr(scenario, "bounds_xy", (-8.0, 8.0, -4.0, 4.0))

    def _inward_dot(px: float, py: float, yaw: float) -> float:
        tx, ty = max(x_lo + 0.6, min(x_hi - 0.6, px)), max(y_lo + 0.6, min(y_hi - 0.6, py))
        if hypot(tx - px, ty - py) < 1e-4:
            tx, ty = 0.0, 0.0
        dn = hypot(tx - px, ty - py) or 1.0
        return (cos(yaw) * (tx - px) + sin(yaw) * (ty - py)) / dn

    failures, man_al, base_xy, min_dot, facing_bad = [], {}, {}, 1.0, set()
    for m in mans:
        mid, al, pos = str(m.get("id", "")), str(m.get("alliance", "")).upper(), m.get("pos") or (0.0, 0.0)
        px, py = float(pos[0]), float(pos[1])
        man_al[mid], base_xy[mid] = al, (px, py)
        if active_als and al not in active_als:
            failures.append({"code": "inactive_alliance_human_present", "human": mid, "alliance": al, "detail": f"Mannequin {mid} ({al}) spawned despite active alliances {sorted(active_als)}."})
        d0 = _inward_dot(px, py, float(m.get("yawRad", 0.0)))
        min_dot = min(min_dot, d0)
        if d0 < 0.25 and mid not in facing_bad:
            facing_bad.add(mid)
            failures.append({"code": "human_facing_away_from_field", "human": mid, "alliance": al, "inwardDot": round(d0, 3), "detail": f"Mannequin {mid} ({al}) faces away from field (dot={d0:.2f})."})
    activated, bad_active = set(), set()
    for fr in (visual_frames or ()):
        for mid, pose in (fr.get("humanPoses") or {}).items():
            if not isinstance(pose, (list, tuple)) or len(pose) < 4:
                continue
            px, py, yaw = float(pose[0]), float(pose[1]), float(pose[3])
            bx, by = base_xy.get(mid, (px, py))
            if (len(pose) >= 5 and float(pose[4]) > 0.0) or hypot(px - bx, py - by) > 0.20:
                activated.add(mid)
                al = man_al.get(mid, "")
                if active_als and al and al not in active_als and mid not in bad_active:
                    bad_active.add(mid)
                    failures.append({"code": "inactive_alliance_human_activated", "human": mid, "alliance": al, "detail": f"Human {mid} ({al}) activated with active alliances {sorted(active_als)}."})
            d_f = _inward_dot(px, py, yaw)
            min_dot = min(min_dot, d_f)
            if d_f < 0.25 and mid not in facing_bad:
                facing_bad.add(mid)
                failures.append({"code": "human_facing_away_from_field", "human": mid, "alliance": man_al.get(mid, ""), "inwardDot": round(d_f, 3), "detail": f"Human {mid} faced away from field at t={fr.get('t', 0)}s (dot={d_f:.2f})."})
    return failures, {"mannequinAlliances": sorted(set(man_al.values())), "activatedHumanIds": sorted(activated), "minInwardFacingDot": round(min_dot, 3) if mans else 1.0}
