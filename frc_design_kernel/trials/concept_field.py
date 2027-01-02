"""Season-neutral field-geometry, piece-dimension, launch-zone, FMS-store and placement helpers.

Keeps ``concept_kinematic.py``, ``concept_mujoco.py`` and ``concept_spec.py`` concise while reading
every physical surface, opening, support solid, launch-zone rule and piece dimension straight from
``game_model`` without hardcoding any season.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import ceil, hypot

from game_model import plane
from game_model.answers import answers
from game_model.field import Piece, Thing, Zone
from game_model.geometry_types import GeometryKind
from game_model.referee_index import Index, role_of
from game_model.rules import Causes, Requirement
from game_model.scoring import Achievement, Copy, CreditLead, InState, InZone, Observed, unwrap
from game_model.sizes import Dimension
from game_model.stores import Store
from game_model.vocab import Actor, Alliance, Belonging, Blank, Judge, Measure, Must, Nature, Side, ThingKind, ZoneTest

from .traffic import StaticObstacle

NA = Blank.NOT_APPLICABLE


@dataclass(frozen=True, slots=True)
class PieceDimensions:
    """Resolved physical radius (m), mass (kg), shape and height (m) for one native Piece id."""

    kind: str
    radius_m: float
    mass_kg: float
    shape: str = "ball"
    height_m: float = 0.15


def _band_si(band: Mapping | None) -> float | None:
    if not isinstance(band, Mapping):
        return None
    for key in ("nominal", "exact"):
        v = band.get(key)
        if isinstance(v, Mapping) and isinstance(v.get("si"), (int, float)) and v["si"] > 0:
            return float(v["si"])
    lo = band.get("least")
    hi = band.get("most")
    lo_v = float(lo["si"]) if isinstance(lo, Mapping) and isinstance(lo.get("si"), (int, float)) else None
    hi_v = float(hi["si"]) if isinstance(hi, Mapping) and isinstance(hi.get("si"), (int, float)) else None
    if lo_v is not None and hi_v is not None and (lo_v + hi_v) > 0:
        return 0.5 * (lo_v + hi_v)
    return lo_v if (lo_v is not None and lo_v > 0) else (hi_v if (hi_v is not None and hi_v > 0) else None)


def piece_belongs_each_alliance(season, piece_kind: str) -> bool:
    """Return True when ``piece_kind`` is a native Piece owned separately by each alliance."""
    rows = getattr(season, "rows", None)
    if not rows:
        return False
    row = rows.get(piece_kind)
    return isinstance(row, Piece) and row.belongs is Belonging.EACH_ALLIANCE


def resolve_piece_specs(
    season,
    default_radius_m: float = 0.075,
    default_mass_kg: float = 0.22,
    overrides: Mapping[str, tuple[float, float]] | None = None,
) -> dict[str, PieceDimensions]:
    """Resolve per-piece radius (m) and mass (kg) from native ``answers(season)``."""
    out: dict[str, PieceDimensions] = {}
    ans = answers(season)
    raw_pieces = (ans.get("supply") or {}).get("pieces") or ()
    group_mass: dict[str, float] = {}
    parsed: list[tuple[str, list[float], list[float], list[float], float | None]] = []
    for row in raw_pieces:
        pid = ((row.get("trace") or {}).get("rows") or [None])[0]
        if not pid:
            continue
        diameters, lengths, heights = [], [], []
        for s_row in row.get("sizes") or ():
            meas = s_row.get("measure")
            val = _band_si(s_row.get("value"))
            if val is None:
                continue
            if meas in ("DIAMETER", "WIDTH"):
                diameters.append(val)
            elif meas == "LENGTH":
                lengths.append(val)
            elif meas in ("HEIGHT", "THICKNESS"):
                heights.append(val)
        mass_raw = row.get("mass")
        mass = None
        if isinstance(mass_raw, list):
            masses = [_band_si(m.get("value")) for m in mass_raw if isinstance(m, Mapping)]
            masses = [m for m in masses if m is not None]
            if masses:
                mass = masses[0]
        parsed.append((pid, diameters, lengths, heights, mass))
    for grp in season.of_type(Thing):
        if grp.kind is ThingKind.GROUPING and grp.members:
            member_objs = [m for m in grp.members if isinstance(m, Piece)]
            shapes = {getattr(m, "shape", None) for m in member_objs}
            if len(member_objs) < 2 or len(shapes) != 1:
                continue
            member_ids = {m.id for m in member_objs}
            found_m = next((m for pid, _, _, _, m in parsed if pid in member_ids and m is not None), None)
            if found_m is not None:
                for mid in member_ids:
                    group_mass.setdefault(mid, found_m)
    for pid, diameters, lengths, heights, mass in parsed:
        row_obj = season.rows.get(pid)
        shape_name = row_obj.shape.name.lower() if isinstance(row_obj, Piece) and getattr(row_obj, "shape", None) is not None else "ball"
        if shape_name in ("cylinder", "tube", "cone") and diameters:
            radius = 0.5 * max(diameters)
            height = max(heights) if heights else (max(lengths) if lengths else 2.0 * radius)
        else:
            extents = diameters + lengths
            radius = 0.5 * max(extents) if extents else None
            height = max(heights) if heights else None
        r_m = radius if radius is not None else float(default_radius_m)
        raw_m = mass if mass is not None else group_mass.get(pid, float(default_mass_kg))
        m_kg = raw_m if (raw_m is not None and raw_m > 0.0) else float(default_mass_kg)
        if overrides and pid in overrides:
            r_m, m_kg = float(overrides[pid][0]), float(overrides[pid][1])
        h_m = height if height is not None else (0.05 if shape_name == "ring" else 2.0 * r_m)
        out[pid] = PieceDimensions(pid, r_m, m_kg, shape=shape_name, height_m=h_m)
    if overrides:
        for pid, (r_m, m_kg) in overrides.items():
            if pid not in out:
                out[pid] = PieceDimensions(pid, float(r_m), float(m_kg), shape="ball", height_m=2.0 * float(r_m))
    return out


def floor_support_key(season, field) -> str | None:
    """Return the native field key for the floor/carpet surface if present in ``field``."""
    if field is None:
        return None
    for item in getattr(field, "items", ()):
        if item.kind != GeometryKind.SHAPE or item.alliance is not NA:
            continue
        row = season.rows.get(item.of)
        if not isinstance(row, Thing) or row.belongs is not Belonging.SHARED:
            continue
        if item.of.endswith("carpet"):
            return f"{item.of} none {item.copy}"
    for item in getattr(field, "items", ()):
        if item.kind != GeometryKind.SHAPE or item.alliance is not NA or not item.pieces:
            continue
        row = season.rows.get(item.of)
        if not isinstance(row, Thing) or row.kind is not ThingKind.FIXED_STRUCTURE:
            continue
        xs = [pt[0] for p in item.pieces for pt in p.plan]
        ys = [pt[1] for p in item.pieces for pt in p.plan]
        top_z = max(float(p.band[1]) for p in item.pieces)
        if top_z <= 0.025 and (max(xs) - min(xs)) > 4.0 and (max(ys) - min(ys)) > 3.0:
            return f"{item.of} none {item.copy}"
    return None


def extract_static_obstacles(
    field,
    *,
    max_bottom_m: float = 0.25,
    bounds_xy: tuple[float, float, float, float] | None = None,
) -> tuple[StaticObstacle, ...]:
    """Build local circular keepout pillars from low solid field structures in ``field``."""
    if field is None:
        return ()
    from .concept_season_env import is_traversable_ramp_piece

    boundary = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ()))
    out: list[StaticObstacle] = []
    for item in getattr(field, "items", ()):
        if item.kind != GeometryKind.SHAPE or not item.of.startswith("thing."):
            continue
        if item.of.endswith("carpet") or "tape" in item.of or "mark" in item.of or "cable-protector" in item.of:
            continue
        for piece in item.pieces:
            z0, z1 = float(piece.band[0]), float(piece.band[1])
            if z0 > max_bottom_m or z1 <= 0.05:
                continue
            plan_xy = tuple((float(pt[0]), float(pt[1])) for pt in piece.plan)
            if is_traversable_ramp_piece(item.of, plan_xy, z0, z1, boundary):
                continue
            xs = [pt[0] for pt in piece.plan]
            ys = [pt[1] for pt in piece.plan]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            sx, sy = x1 - x0, y1 - y0
            if sx < 0.04 or sy < 0.04 or (sx > 12.0 and sy > 5.0):
                continue
            if bounds_xy is not None:
                bx0, bx1, by0, by1 = bounds_xy
                if x1 <= bx0 + 0.05 or x0 >= bx1 - 0.05 or y1 <= by0 + 0.05 or y0 >= by1 - 0.05:
                    continue
            cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            short = min(sx, sy)
            long_span = max(sx, sy)
            r = max(0.06, 0.5 * short)
            if long_span <= 1.35 * short:
                out.append(StaticObstacle(cx, cy, r))
            else:
                n = min(7, max(2, int(ceil(long_span / max(short, 0.25)))))
                for k in range(n):
                    frac = (k + 0.5) / n
                    ox = x0 + frac * sx if sx >= sy else cx
                    oy = cy if sx >= sy else y0 + frac * sy
                    out.append(StaticObstacle(ox, oy, r))
    return tuple(out)


def footprint_overlaps_obstacles(
    pos_xy: tuple[float, float],
    robot_radius_m: float,
    obstacles: Sequence[StaticObstacle],
) -> bool:
    """Return True when a robot's circular body envelope overlaps any static field obstacle."""
    px, py = pos_xy
    for obs in obstacles:
        if hypot(px - obs.x_m, py - obs.y_m) < (robot_radius_m + obs.radius_m - 0.03):
            return True
    return False


def field_viewer_meshes(field) -> list[dict]:
    """Build world box meshes from ``field`` shapes for 3D kinematic replay rendering."""
    if field is None:
        return []
    meshes: list[dict] = []
    for idx, item in enumerate(getattr(field, "items", ())):
        if item.kind != GeometryKind.SHAPE or not item.of.startswith("thing."):
            continue
        if item.of.endswith("carpet"):
            continue
        for p_idx, piece in enumerate(item.pieces):
            z0, z1 = float(piece.band[0]), float(piece.band[1])
            if z1 <= 0.03 or z1 > 8.0 or (z1 - z0) <= 0.01:
                continue
            xs = [pt[0] for pt in piece.plan]
            ys = [pt[1] for pt in piece.plan]
            hx, hy, hz = 0.5 * (max(xs) - min(xs)), 0.5 * (max(ys) - min(ys)), 0.5 * (z1 - z0)
            if hx > 10.0 and hy > 5.0:
                continue
            meshes.append({
                "name": f"field_{idx}_{p_idx}",
                "body": "world",
                "type": 6,
                "size": [round(max(0.015, hx), 4), round(max(0.015, hy), 4), round(max(0.015, hz), 4)],
                "pos": [round(0.5 * (min(xs) + max(xs)), 4), round(0.5 * (min(ys) + max(ys)), 4), round(0.5 * (z0 + z1), 4)],
            })
    return meshes


def _zone_outlines(field, zone_id: str, alliance: Alliance, side: Side | None) -> tuple:
    wanted = {alliance}
    if side is Side.OPPONENT:
        wanted = {Alliance.RED if alliance is Alliance.BLUE else Alliance.BLUE}
    elif side is Side.ANY:
        wanted = {Alliance.BLUE, Alliance.RED, NA}
    out = []
    for item in getattr(field, "items", ()):
        if item.of == zone_id and (item.alliance in wanted or item.alliance is NA):
            for piece in item.pieces:
                out.append(plane.ready(piece.plan))
    return tuple(out)


def extract_launch_zone_guards(season, field) -> dict[tuple[str, str], tuple[tuple[str, tuple], ...]]:
    """Derive required launch zones from native ``Requirement`` rules with ``Causes`` + ``NOT_IN``."""
    if field is None:
        return {}
    ix = Index(season, field)
    guards: dict[tuple[str, str], list[tuple[str, tuple]]] = {}
    for req in season.of_type(Requirement):
        if req.must is not Must.MUST_NOT or getattr(req.actor, "kind", None) is not ThingKind.ROBOT:
            continue
        target_places: set[str] = set()
        for dem in req.demands:
            if not isinstance(dem, Causes) or dem.prevents:
                continue
            ach = unwrap(dem.change)
            if not isinstance(ach, Achievement) or not isinstance(ach.test, Observed):
                continue
            if ach.test.nature is not Nature.EVENT:
                continue
            for inv in ach.test.involves:
                row = unwrap(inv)
                if isinstance(row, (Thing, Zone)):
                    target_places.add(row.id)
            passage = ach.test.passage
            if getattr(passage, "entry", None) is not None:
                target_places.add(unwrap(passage.entry).id)
            if getattr(passage, "within", None) is not None:
                target_places.add(unwrap(passage.within).id)
        if not target_places:
            continue
        expanded = {tid for tp in target_places for tid, wholes in ix.wholes.items() if tp in wholes}
        for cond in req.conditions:
            if not isinstance(cond, InZone) or cond.test is not ZoneTest.NOT_IN:
                continue
            part_role = role_of(cond.part) or "BUMPERS"
            for alliance in (Alliance.BLUE, Alliance.RED):
                polys = []
                for z_ref in cond.zones:
                    z_row = unwrap(z_ref)
                    z_side = z_ref.side if isinstance(z_ref, Copy) else Side.OWN
                    polys.extend(_zone_outlines(field, z_row.id, alliance, z_side))
                if not polys:
                    continue
                for place_id in expanded:
                    guards.setdefault((alliance.name, place_id), []).append((part_role, tuple(polys)))
    return {k: tuple(v) for k, v in guards.items()}


def launch_zone_allows(
    guards: Mapping[tuple[str, str], tuple[tuple[str, tuple], ...]],
    alliance: str,
    target_key: str,
    robot_parts: Mapping[str, Mapping],
) -> bool:
    """Return True when the robot's required part overlaps every launch zone guarding ``target_key``."""
    if not guards or not target_key:
        return True
    place_id = target_key.split(" ", 1)[0]
    reqs = guards.get((alliance.upper(), place_id))
    if not reqs:
        return True
    for part_role, polys in reqs:
        part = robot_parts.get(part_role) or robot_parts.get("ROBOT")
        plan = part.get("plan") if isinstance(part, Mapping) else None
        if not plan:
            return False
        ready_plan = plane.ready(plan)
        if not any(plane.overlaps_ready(ready_plan, z_poly) for z_poly in polys):
            return False
    return True


def initial_fms_assertions(season, field=None, scenario=None) -> list[dict]:
    """Initialize non-defining FMS/officials alliance and element states needed at t=0."""
    from .concept_prematch_states import initial_fms_assertions as _init_prematch

    return _init_prematch(season, field, scenario=scenario)


from .fms_store import FmsStoreTracker  # noqa: F401


class PlacementLedger:
    """Tracks placed pieces on modeled field solids and emits matching native Referee state facts."""

    def __init__(self, season, field, *, scenario=None):
        from .concept_preloads import apply_initial_placements, compute_thing_piece_capacities
        from .placement_rules import discover_placement_rule_graph

        self.season = season
        self.field = field
        self.shape_keys: set[str] = set()
        for item in getattr(field, "items", ()):
            if item.kind == GeometryKind.SHAPE:
                side = item.alliance.name.lower() if isinstance(item.alliance, Alliance) else "none"
                self.shape_keys.add(f"{item.of} {side} {item.copy}")
        self.rules = discover_placement_rule_graph(season, field)
        self.element_states: dict[str, str] = dict(self.rules.element_states)
        self.alliance_states: dict[str, str] = dict(self.rules.alliance_states)
        self.occupied: dict[str, int] = {}
        self.alliance_counts: dict[tuple[str, str], int] = {}
        self.piece_support: dict[str, str] = {}
        self.support_piece_counts: dict[tuple[str, str], int] = {}
        self.blocker_piece_counts: dict[tuple[str, str], int] = {}
        self.support_piece_capacities: dict[tuple[str, str], int] = compute_thing_piece_capacities(season)
        self.stack_heights: dict[str, float] = {}
        self.stack_counts: dict[str, int] = {}
        self.max_release_by_support: dict[str, float] = {}
        self.completed_supports: set[str] = set()
        self.scored_primary_by_alliance: dict[tuple[str, str], int] = {}
        self.bonus_used_by_alliance: dict[tuple[str, str], int] = {}
        self.initial_assertions: list[dict] = apply_initial_placements(self, scenario) if scenario is not None else []

    def is_target_saturated(self, tgt, held_kinds: Sequence[str] = ()) -> bool:
        """Return True when ``tgt`` has reached ``max_pieces`` or native ``(support, piece)`` capacity."""
        from .concept_preloads import target_bay_saturated

        return target_bay_saturated(tgt, self, held_kinds)

    def remaining_bay_capacity(self, support_key: str, piece_kinds: Sequence[str] = ()) -> int | None:
        """Return remaining native bay slots for ``(support_key, piece_kinds)``, or ``None`` if unbounded."""
        from .concept_preloads import support_bay_remaining

        return support_bay_remaining(self, support_key, piece_kinds)

    def validate_support(self, support_key: str) -> None:
        """Raise ValueError when a placement target names a support solid missing from ``field``."""
        if support_key and self.field is not None and support_key not in self.shape_keys:
            raise ValueError(f"placement target support '{support_key}' has no SHAPE solid in field geometry")

    def next_stack_z(self, support_key: str, base_z_m: float, piece_height_m: float = 0.30, *, max_height_m: float | None = None) -> float:
        """Return vertical placement center for the next piece stacked on ``support_key``."""
        z = float(base_z_m) + self.stack_counts.get(support_key, 0) * max(0.05, float(piece_height_m))
        return round(min(z, max(float(base_z_m), float(max_height_m))) if max_height_m is not None else z, 4)

    def record_placement(
        self, target_id: str, alliance: str, piece_id: str, support_key: str, *,
        piece_kind: str = "", release_height_max_m: float | None = None, piece_height_m: float | None = None,
    ) -> list[dict]:
        """Record a placed piece and return non-defining element/alliance state assertions for Referee."""
        from .placement_rules import apply_ledger_placement

        return apply_ledger_placement(
            self, target_id, alliance, piece_id, support_key,
            piece_kind=piece_kind, release_height_max_m=release_height_max_m, piece_height_m=piece_height_m,
        )


def _zone_poly_area(poly: Sequence[tuple[float, float]]) -> float:
    s = 0.0
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return 0.5 * abs(s)


def _pt_in_poly(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> bool:
    x, y = xy
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / (y1 - y0 + 1e-18) + x0):
            inside = not inside
    return inside


def build_field_area_classifier(field, candidate_areas: Sequence[str] | set[str] | None = None):
    """Build a dynamic ``(xyz, src_area) -> native_area_key`` classifier from field ``zone.*`` solids."""
    if field is None:
        return None
    zones_by_key: dict[str, tuple[float, list[tuple[tuple[tuple[float, float], ...], float, float]]]] = {}
    for item in getattr(field, "items", ()):
        if item.kind != GeometryKind.SHAPE or not item.of.startswith("zone."):
            continue
        side = item.alliance.name.lower() if isinstance(item.alliance, Alliance) else "none"
        key = f"{item.of} {side} {item.copy}"
        polys: list[tuple[tuple[tuple[float, float], ...], float, float]] = []
        area_m2 = 0.0
        for piece in item.pieces:
            pts = tuple((float(p[0]), float(p[1])) for p in piece.plan)
            if len(pts) < 3:
                continue
            area_m2 += _zone_poly_area(pts)
            polys.append((pts, float(piece.band[0]), float(piece.band[1])))
        if polys:
            prev = zones_by_key.get(key)
            if prev is None:
                zones_by_key[key] = (area_m2, polys)
            else:
                zones_by_key[key] = (prev[0] + area_m2, prev[1] + polys)
    if not zones_by_key:
        return None

    preferred = set(candidate_areas) if candidate_areas else set()
    preferred_bases = {a.split(" ", 1)[0] for a in preferred}
    candidates = [
        (0 if (key in preferred or key.split(" ", 1)[0] in preferred_bases) else 1, 1 if ("-staging" in key or "-line" in key) else 0, area_m2, key, polys)
        for key, (area_m2, polys) in zones_by_key.items()
        if area_m2 >= 1.0 or key in preferred or key.split(" ", 1)[0] in preferred_bases
    ]
    candidates.sort(key=lambda row: (row[0], row[1], row[2], row[3]))

    cache: dict[tuple[int, int, int, str], str] = {}

    def _classify(xyz: tuple[float, float, float], src_area: str) -> str:
        x, y, z = float(xyz[0]), float(xyz[1]), float(xyz[2])
        ck = (round(x * 50.0), round(y * 50.0), round(z * 20.0), src_area)
        hit = cache.get(ck)
        if hit is not None:
            return hit
        if len(cache) > 8192:
            cache.clear()
        src_base = src_area.split(" ", 1)[0].lower() if src_area else ""
        unpref_staging = src_area not in preferred and "staging" in src_base and "-" in src_base
        src_entry = None if unpref_staging else zones_by_key.get(src_area)
        if src_entry is not None:
            for poly, z0, z1 in src_entry[1]:
                if z0 - 0.25 <= z <= z1 + 0.50 and _pt_in_poly((x, y), poly):
                    cache[ck] = src_area
                    return src_area
        for _, _, _, key, polys in candidates:
            for poly, z0, z1 in polys:
                if z0 - 0.25 <= z <= z1 + 0.50 and _pt_in_poly((x, y), poly):
                    cache[ck] = key
                    return key
        cache[ck] = src_area
        return src_area

    return _classify


_STATIC_FIELD_CACHE: dict[tuple, dict] = {}
_AREA_CLASSIFIER_CACHE: dict[tuple, tuple] = {}


def cached_area_classifier(field, candidate_areas: Sequence[str] | set[str] | None = None):
    """Return a cached in-process area classifier for immutable ``field`` and ``candidate_areas``."""
    if field is None:
        return None
    cand_key = frozenset(candidate_areas) if candidate_areas else frozenset()
    key = (id(field), len(getattr(field, "items", ())), cand_key)
    hit = _AREA_CLASSIFIER_CACHE.get(key)
    if hit is not None and hit[0] is field:
        return hit[1]
    clf = build_field_area_classifier(field, candidate_areas=cand_key or None)
    if len(_AREA_CLASSIFIER_CACHE) >= 32:
        _AREA_CLASSIFIER_CACHE.clear()
    _AREA_CLASSIFIER_CACHE[key] = (field, clf)
    return clf


def cached_static_field_geometry(
    season,
    field,
    *,
    bounds_xy: tuple[float, float, float, float] = (-8.0, 8.0, -3.8, 3.8),
    use_field_obstacles: bool = True,
) -> dict:
    """Cache immutable static field geometry and rule guards strictly within the current process."""
    if field is None:
        return {
            "bounds_xy": bounds_xy,
            "polygons": (),
            "prepared_obs": (),
            "obstacles": (),
            "ramps": (),
            "launch_guards": {},
            "forbidden_zones": {},
            "floor_key": None,
            "init_states": (),
            "boundary_xy": (),
        }
    key = (
        id(field),
        len(getattr(field, "items", ())),
        id(season) if season is not None else 0,
        bounds_xy,
        bool(use_field_obstacles),
    )
    hit = _STATIC_FIELD_CACHE.get(key)
    if hit is not None and hit["_field"] is field and hit["_season"] is season:
        return hit

    from .concept_collision import prepare_polygon_obstacles
    from .concept_geometry import extract_polygon_obstacles
    from .concept_season_env import derive_field_bounds_xy, extract_traversable_ramps
    from .phase_zones import extract_phase_forbidden_zones
    from .start_wall import discover_start_wall_contacts

    eff_bounds = derive_field_bounds_xy(field, bounds_xy) if bounds_xy == (-8.0, 8.0, -3.8, 3.8) else bounds_xy
    polygons = extract_polygon_obstacles(field) if use_field_obstacles else ()
    prepared_obs = prepare_polygon_obstacles(polygons)
    obstacles = extract_static_obstacles(field, bounds_xy=eff_bounds) if use_field_obstacles else ()
    ramps = extract_traversable_ramps(field)
    launch_guards = extract_launch_zone_guards(season, field) if season is not None else {}
    forbidden_zones = extract_phase_forbidden_zones(season, field) if season is not None else {}
    floor_key = floor_support_key(season, field) if season is not None else None
    start_wall_targets = discover_start_wall_contacts(season, field, floor_key=floor_key) if season is not None else {}
    init_states = tuple(initial_fms_assertions(season, field)) if season is not None else ()
    boundary_xy = tuple((float(p[0]), float(p[1])) for p in getattr(field, "boundary", ()))
    entry = {
        "_field": field,
        "_season": season,
        "bounds_xy": eff_bounds,
        "polygons": polygons,
        "prepared_obs": prepared_obs,
        "obstacles": obstacles,
        "ramps": ramps,
        "launch_guards": launch_guards,
        "forbidden_zones": forbidden_zones,
        "floor_key": floor_key,
        "start_wall_targets": start_wall_targets,
        "init_states": init_states,
        "boundary_xy": boundary_xy,
    }
    if len(_STATIC_FIELD_CACHE) >= 16:
        _STATIC_FIELD_CACHE.clear()
    _STATIC_FIELD_CACHE[key] = entry
    return entry
