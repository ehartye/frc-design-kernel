"""Season-neutral polygon obstacle collision, triangulation, viewer meshes and supply extraction.

Reads exact 2D plan polygons, height bands, field boundary perimeters, and native ``Supply``/``Route``
definitions from ``game_model`` without hardcoding any season or game names.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import atan2, degrees, hypot, sqrt
from xml.etree.ElementTree import Element, SubElement

from game_model.field import Piece, Thing, Zone
from game_model.geometry_types import GeometryKind
from game_model.pieces import Route, Supply
from game_model.scoring import unwrap
from game_model.vocab import Alliance, Belonging, Choice, ThingKind

from .concept_hopper import compute_concept_hopper_bounds, hopper_panel_specs
from .concept_metrics import StaffedSupplySpec
from .concept_spec import StockSeed
from .concept_staging import (
    append_base_pocket_deflectors_xml,
    append_hollow_opening_rim_xml,
    append_sloped_collar_xml,
    classify_top_opening_piece,
    collect_top_openings,
    find_staging_subzone_items,
    pack_zone_stock,
)


@dataclass(frozen=True, slots=True)
class PolygonObstacle:
    """One solid field obstacle piece with its exact 2D plan polygon and height band."""

    key: str
    plan: tuple[tuple[float, float], ...]
    z0: float
    z1: float
    bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)

    def __post_init__(self) -> None:
        if self.plan:
            ox0 = ox1 = self.plan[0][0]
            oy0 = oy1 = self.plan[0][1]
            for px, py in self.plan[1:]:
                if px < ox0:
                    ox0 = px
                elif px > ox1:
                    ox1 = px
                if py < oy0:
                    oy0 = py
                elif py > oy1:
                    oy1 = py
            object.__setattr__(self, "bbox", (ox0, ox1, oy0, oy1))


def _poly_area2(pts: Sequence[tuple[float, float]]) -> float:
    s = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        s += x0 * y1 - x1 * y0
    return s


def _normalize_ccw(plan: Sequence[Sequence[float]]) -> tuple[tuple[float, float], ...]:
    pts = [(float(p[0]), float(p[1])) for p in plan]
    clean: list[tuple[float, float]] = []
    for p in pts:
        if not clean or hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-6:
            clean.append(p)
    if len(clean) >= 2 and hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 1e-6:
        clean.pop()
    if len(clean) >= 3 and _poly_area2(clean) < 0.0:
        clean.reverse()
    return tuple(clean)


def _point_in_tri(p, a, b, c) -> bool:
    def _sign(u, v, w):
        return (u[0] - w[0]) * (v[1] - w[1]) - (v[0] - w[0]) * (u[1] - w[1])

    d1, d2, d3 = _sign(p, a, b), _sign(p, b, c), _sign(p, c, a)
    has_neg = (d1 < -1e-9) or (d2 < -1e-9) or (d3 < -1e-9)
    has_pos = (d1 > 1e-9) or (d2 > 1e-9) or (d3 > 1e-9)
    return not (has_neg and has_pos)


def ear_clip_triangulate(plan: Sequence[Sequence[float]]) -> list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]]:
    """Triangulate any simple 2D polygon into CCW triangles via ear clipping."""
    verts = list(_normalize_ccw(plan))
    if len(verts) < 3:
        return []
    tris: list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]] = []
    guard = 0
    while len(verts) > 3 and guard < len(verts) * len(verts) + 8:
        guard += 1
        clipped = False
        n = len(verts)
        for i in range(n):
            a, b, c = verts[(i - 1) % n], verts[i], verts[(i + 1) % n]
            cross = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if cross <= 1e-9:
                continue
            if any(_point_in_tri(verts[j], a, b, c) for j in range(n) if j not in ((i - 1) % n, i, (i + 1) % n)):
                continue
            tris.append((a, b, c))
            verts.pop(i)
            clipped = True
            break
        if not clipped:
            break
    if len(verts) == 3:
        a, b, c = verts
        if abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) > 1e-9:
            tris.append((a, b, c))
    return tris


def _closest_point_on_edges(xy: tuple[float, float], poly: Sequence[tuple[float, float]]) -> tuple[float, float, float]:
    px, py = xy
    best_d2, bx, by = float("inf"), px, py
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        cx, cy = poly[(i + 1) % n]
        dx, dy = cx - ax, cy - ay
        l2 = dx * dx + dy * dy
        t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
        qx, qy = ax + t * dx, ay + t * dy
        d2 = (px - qx) ** 2 + (py - qy) ** 2
        if d2 < best_d2:
            best_d2, bx, by = d2, qx, qy
    return bx, by, sqrt(best_d2)


def extract_polygon_obstacles(field) -> tuple[PolygonObstacle, ...]:
    """Extract every solid ``thing.*`` piece from ``field`` preserving its exact plan polygon."""
    if field is None:
        return ()
    from .concept_season_env import LOW_FLOOR_RAIL_MAX_Z_M, is_platform_fascia_piece, is_traversable_ramp_piece

    boundary = _normalize_ccw(getattr(field, "boundary", ()))
    out: list[PolygonObstacle] = []
    for item in getattr(field, "items", ()):
        if item.kind != GeometryKind.SHAPE or not item.of.startswith("thing."):
            continue
        if item.of.endswith("carpet") or "tape" in item.of or "mark" in item.of or "cable-protector" in item.of:
            continue
        side = item.alliance.name.lower() if isinstance(item.alliance, Alliance) else "none"
        key = f"{item.of} {side} {item.copy}"
        for piece in item.pieces:
            z0, z1 = float(piece.band[0]), float(piece.band[1])
            if z1 <= LOW_FLOOR_RAIL_MAX_Z_M or (z1 - z0) <= 0.01 or is_platform_fascia_piece(item, piece):
                continue
            plan = _normalize_ccw(piece.plan)
            if len(plan) < 3:
                continue
            if is_traversable_ramp_piece(item.of, plan, z0, z1, boundary):
                continue
            xs, ys = [p[0] for p in plan], [p[1] for p in plan]
            if (max(xs) - min(xs)) > 12.0 and (max(ys) - min(ys)) > 5.0:
                continue
            out.append(PolygonObstacle(key, plan, z0, z1))
    return tuple(out)


def polygon_footprint_overlaps(
    xy: tuple[float, float],
    radius_m: float,
    z_low_m: float,
    z_high_m: float,
    polygons: Sequence[PolygonObstacle],
    tol_m: float = 0.015,
) -> bool:
    """Return True when a robot cylinder overlaps any polygon obstacle in both XY and Z."""
    for obs in polygons:
        if obs.z0 >= z_high_m - 0.01 or obs.z1 <= z_low_m + 0.01:
            continue
        if point_in_polygon(xy, obs.plan):
            return True
        _, _, dist = _closest_point_on_edges(xy, obs.plan)
        if dist < radius_m - tol_m:
            return True
    return False


def push_out_of_polygons_and_boundary(
    xy: tuple[float, float],
    radius_m: float,
    z_low_m: float,
    z_high_m: float,
    polygons: Sequence[PolygonObstacle],
    boundary_xy: Sequence[tuple[float, float]],
) -> tuple[tuple[float, float], bool]:
    """Push ``xy`` outside colliding polygon obstacles and inside ``boundary_xy``."""
    nx, ny = float(xy[0]), float(xy[1])
    overlapped = False
    for _ in range(2):
        for obs in polygons:
            if obs.z0 >= z_high_m - 0.01 or obs.z1 <= z_low_m + 0.01:
                continue
            inside = point_in_polygon((nx, ny), obs.plan)
            qx, qy, dist = _closest_point_on_edges((nx, ny), obs.plan)
            if inside:
                overlapped = True
                dx, dy = qx - nx, qy - ny
                d = hypot(dx, dy)
                if d > 1e-6:
                    nx = qx + (dx / d) * (radius_m + 0.005)
                    ny = qy + (dy / d) * (radius_m + 0.005)
                else:
                    nx += radius_m + 0.005
            elif dist < radius_m:
                overlapped = True
                dx, dy = nx - qx, ny - qy
                d = hypot(dx, dy)
                if d > 1e-6:
                    nx = qx + (dx / d) * (radius_m + 0.002)
                    ny = qy + (dy / d) * (radius_m + 0.002)
        if len(boundary_xy) >= 3:
            b_inside = point_in_polygon((nx, ny), boundary_xy)
            qx, qy, dist = _closest_point_on_edges((nx, ny), boundary_xy)
            if not b_inside:
                dx, dy = qx - nx, qy - ny
                d = hypot(dx, dy)
                if d > 1e-6:
                    nx = qx + (dx / d) * (radius_m + 0.005)
                    ny = qy + (dy / d) * (radius_m + 0.005)
            elif dist < radius_m:
                dx, dy = nx - qx, ny - qy
                d = hypot(dx, dy)
                if d > 1e-6:
                    nx = qx + (dx / d) * (radius_m + 0.002)
                    ny = qy + (dy / d) * (radius_m + 0.002)
    return (nx, ny), overlapped


def build_world_viewer_meshes(field, robots=()) -> list[dict]:
    """Build identical polygon-prism world meshes and robot box meshes for kinematic and 3D viewers."""
    meshes: list[dict] = []
    if field is not None:
        for idx, item in enumerate(getattr(field, "items", ())):
            if item.kind != GeometryKind.SHAPE or not item.of.startswith("thing.") or item.of.endswith("carpet"):
                continue
            side = item.alliance.name.lower() if isinstance(item.alliance, Alliance) else "none"
            for p_idx, piece in enumerate(item.pieces):
                z0, z1 = float(piece.band[0]), float(piece.band[1])
                if z1 <= 0.015 or z1 > 8.0 or (z1 - z0) <= 0.005:
                    continue
                plan = _normalize_ccw(piece.plan)
                if len(plan) < 3:
                    continue
                xs, ys = [pt[0] for pt in plan], [pt[1] for pt in plan]
                hx, hy, hz = 0.5 * (max(xs) - min(xs)), 0.5 * (max(ys) - min(ys)), 0.5 * (z1 - z0)
                if hx > 10.0 and hy > 5.0:
                    continue
                meshes.append({
                    "name": f"field_{idx}_{p_idx}",
                    "body": "world",
                    "type": 7,
                    "thing": item.of,
                    "alliance": side,
                    "plan": [[round(x, 4), round(y, 4)] for x, y in plan],
                    "band": [round(z0, 4), round(z1, 4)],
                    "pos": [round(0.5 * (min(xs) + max(xs)), 4), round(0.5 * (min(ys) + max(ys)), 4), round(0.5 * (z0 + z1), 4)],
                    "size": [round(max(0.015, hx), 4), round(max(0.015, hy), 4), round(max(0.015, hz), 4)],
                })
    for entry in robots:
        spec = entry.spec
        meshes.append({
            "name": f"{entry.id}_chassis",
            "body": entry.id,
            "type": 6,
            "pos": [0.0, 0.0, round(spec.ground_clearance_m + 0.06, 4)],
            "size": [round(spec.frame_x_m * 0.5, 4), round(spec.frame_y_m * 0.5, 4), 0.055],
        })
        for suf, p_pos, p_size in hopper_panel_specs(spec):
            meshes.append({
                "name": f"{entry.id}_{suf}",
                "body": entry.id,
                "type": 6,
                "pos": [round(v, 4) for v in p_pos],
                "size": [round(v, 4) for v in p_size],
            })
    return meshes


def _is_axis_aligned_rect(plan: Sequence[tuple[float, float]]) -> bool:
    return len(plan) == 4 and len({round(p[0], 4) for p in plan}) == 2 and len({round(p[1], 4) for p in plan}) == 2


def add_field_and_stock_xml(xml: Element, world: Element, field, scenario, piece_specs: dict, all_stock=None) -> None:
    """Append true polygon field fixtures, sloped ramps, windowed perimeter walls, and typed piece geoms to MJCF XML."""
    from .concept_season_env import LOW_FLOOR_RAIL_MAX_Z_M, build_ramp_mjcf_vertices, is_platform_fascia_piece, is_traversable_ramp_piece
    from .concept_station_physics import append_windowed_perimeter_walls, detect_and_append_sloped_aprons
    from .concept_stations import build_station_and_chute_mjcf

    def _vec(vals) -> str:
        return " ".join(f"{float(v):.6g}" for v in vals)

    boundary = _normalize_ccw(getattr(field, "boundary", ())) if field is not None else ()
    if boundary:
        bxs, bys = [p[0] for p in boundary], [p[1] for p in boundary]
        cx, cy = 0.5 * (min(bxs) + max(bxs)), 0.5 * (min(bys) + max(bys))
        hx, hy = max(6.0, 0.5 * (max(bxs) - min(bxs)) + 1.5), max(4.0, 0.5 * (max(bys) - min(bys)) + 1.5)
        SubElement(world, "geom", name="carpet", type="plane", pos=_vec((cx, cy, 0.0)), size=_vec((hx, hy, 0.1)), friction="0.85 0.010 0.014", contype="7", conaffinity="7")
        append_windowed_perimeter_walls(world, boundary, field, scenario)
    else:
        SubElement(world, "geom", name="carpet", type="plane", size="12 8 0.1", friction="0.85 0.010 0.014", contype="7", conaffinity="7")

    asset = xml.find("asset")
    if asset is None:
        asset = SubElement(xml, "asset")
    top_openings = collect_top_openings(field)
    robot_only_pieces, _ = build_station_and_chute_mjcf(world, field, scenario) if getattr(scenario, "use_field_obstacles", True) else (set(), {})
    if getattr(scenario, "use_field_obstacles", True):
        robot_only_pieces |= detect_and_append_sloped_aprons(asset, world, field, boundary)
    if getattr(scenario, "use_field_obstacles", True):
        for idx, item in enumerate(getattr(field, "items", ())):
            if item.kind != GeometryKind.SHAPE or not item.of.startswith("thing.") or item.of.endswith("carpet") or "tape" in item.of or "mark" in item.of or "cable-protector" in item.of:
                continue
            for p_idx, piece in enumerate(item.pieces):
                z0, z1 = float(piece.band[0]), float(piece.band[1])
                if z1 <= LOW_FLOOR_RAIL_MAX_Z_M or (z1 - z0) <= 0.005 or is_platform_fascia_piece(item, piece):
                    continue
                plan = _normalize_ccw(piece.plan)
                if len(plan) < 3:
                    continue
                xs, ys = [pt[0] for pt in plan], [pt[1] for pt in plan]
                if (max(xs) - min(xs)) > 12.0 and (max(ys) - min(ys)) > 5.0:
                    continue
                ct = "6" if (idx, p_idx) in robot_only_pieces else "7"
                op_kind, matched_op = classify_top_opening_piece(plan, z0, z1, top_openings)
                if op_kind == "throat":
                    ct = "6"
                elif op_kind == "rim" and matched_op is not None:
                    append_hollow_opening_rim_xml(
                        world, idx, p_idx, matched_op[1], z0, z1, wall_thick=0.055, clip_plan=plan,
                    )
                    continue
                elif op_kind == "collar" and matched_op is not None:
                    ct = "6"
                    append_sloped_collar_xml(asset, world, idx, p_idx, plan, z1, matched_op[0], ear_clip_triangulate)
                if is_traversable_ramp_piece(item.of, plan, z0, z1, boundary):
                    m_name = f"ramp_{idx}_{p_idx}"
                    SubElement(asset, "mesh", name=m_name, vertex=build_ramp_mjcf_vertices(plan, z0, z1))
                    SubElement(world, "geom", name=f"field_{idx}_{p_idx}", type="mesh", mesh=m_name, friction="0.95 0.005 0.001", contype="7", conaffinity="7")
                elif _is_axis_aligned_rect(plan):
                    SubElement(
                        world, "geom", name=f"field_{idx}_{p_idx}", type="box",
                        pos=_vec((0.5 * (min(xs) + max(xs)), 0.5 * (min(ys) + max(ys)), 0.5 * (z0 + z1))),
                        size=_vec((max(0.015, 0.5 * (max(xs) - min(xs))), max(0.015, 0.5 * (max(ys) - min(ys))), max(0.015, 0.5 * (z1 - z0)))),
                        contype=ct, conaffinity=ct,
                    )
                else:
                    for t_idx, (a, b, c) in enumerate(ear_clip_triangulate(plan)):
                        m_name = f"fm_{idx}_{p_idx}_{t_idx}"
                        verts = f"{a[0]:.5f} {a[1]:.5f} {z0:.5f} {b[0]:.5f} {b[1]:.5f} {z0:.5f} {c[0]:.5f} {c[1]:.5f} {z0:.5f} {a[0]:.5f} {a[1]:.5f} {z1:.5f} {b[0]:.5f} {b[1]:.5f} {z1:.5f} {c[0]:.5f} {c[1]:.5f} {z1:.5f}"
                        SubElement(asset, "mesh", name=m_name, vertex=verts)
                        SubElement(world, "geom", name=f"field_{idx}_{p_idx}_{t_idx}", type="mesh", mesh=m_name, contype=ct, conaffinity=ct)
        append_base_pocket_deflectors_xml(asset, world, field, top_openings)

    for seed in (scenario.stock if all_stock is None else all_stock):
        pdim = piece_specs.get(seed.kind)
        rad = pdim.radius_m if pdim is not None else scenario.piece_radius_m
        mass = pdim.mass_kg if pdim is not None else scenario.piece_mass_kg
        shape = pdim.shape if pdim is not None else "ball"
        height = pdim.height_m if pdim is not None else 2.0 * rad
        sb = SubElement(world, "body", name=f"piece_{seed.piece_id}", pos=_vec(seed.at_xyz))
        SubElement(sb, "freejoint", name=f"piece_{seed.piece_id}_free")
        if shape == "cube":
            SubElement(sb, "geom", name=f"piece_{seed.piece_id}_geom", type="box", size=_vec((rad, rad, max(0.02, 0.5 * height))), mass=f"{mass:.6g}")
        elif shape in ("ring", "cylinder", "cone"):
            SubElement(sb, "geom", name=f"piece_{seed.piece_id}_geom", type="cylinder", size=_vec((rad, max(0.015, 0.5 * height))), mass=f"{mass:.6g}", friction="0.42 0.005 0.002")
        else:
            SubElement(sb, "geom", name=f"piece_{seed.piece_id}_geom", type="sphere", size=f"{rad:.6g}", mass=f"{mass:.6g}", friction="0.80 0.010 0.014", condim="6")


from ..geometry.polygons import _item_centroid, overlapping_rule_zone_ids, point_in_polygon

def _enclosing_zone_key(field, xy: tuple[float, float]) -> str:
    skip_zones = overlapping_rule_zone_ids(field)
    best_key, best_rank = "", (float("inf"), 2)
    for item in getattr(field, "items", ()):
        if item.kind != GeometryKind.SHAPE or not item.of.startswith("zone.") or item.of in skip_zones:
            continue
        for piece in item.pieces:
            if getattr(piece, "band", None) and float(piece.band[0]) > 0.10:
                continue
            plan = _normalize_ccw(piece.plan)
            if len(plan) >= 3 and point_in_polygon(xy, plan):
                area = abs(_poly_area2(plan))
                side = item.alliance.name.lower() if isinstance(item.alliance, Alliance) else "none"
                rank = (round(area, 3), 0 if side == "none" else 1)
                if rank < best_rank:
                    best_key, best_rank = f"{item.of} {side} {item.copy}", rank
    return best_key


def _robot_route_pieces(season) -> set[str]:
    pieces: set[str] = set()
    for rt in season.of_type(Route):
        mover = rt.moved_by
        is_robot = mover.kind is ThingKind.ROBOT or (
            mover.kind is ThingKind.GROUPING and any(getattr(m, "kind", None) is ThingKind.ROBOT for m in getattr(mover, "members", ()))
        )
        if not is_robot:
            continue
        for p in rt.pieces:
            pid = _resolve_piece_id(unwrap(p))
            if pid:
                pieces.add(pid)
    return pieces


def _person_fed_places(season) -> set[str]:
    places: set[str] = set()
    for rt in season.of_type(Route):
        mover = rt.moved_by
        is_person = mover.kind is ThingKind.PERSON or (
            mover.kind is ThingKind.GROUPING and any(getattr(m, "kind", None) is ThingKind.PERSON for m in getattr(mover, "members", ()))
        )
        if not is_person or not any(isinstance(p, Piece) for p in rt.pieces):
            continue
        fp = unwrap(rt.from_place)
        if fp.id != "zone.outside-field":
            places.add(fp.id)
        for thr in rt.through:
            places.add(unwrap(thr).id)
    return places


def _resolve_piece_id(piece_row) -> str | None:
    if isinstance(piece_row, Piece):
        return piece_row.id
    if isinstance(piece_row, Thing) and piece_row.kind is ThingKind.GROUPING:
        for m in getattr(piece_row, "members", ()):
            if isinstance(m, Piece):
                return m.id
    return None


def extract_season_supplies(
    season, field, *, max_zone_pieces: int | None = None, route_modes: Sequence[str] | str | None = None,
) -> dict:
    """Derive staged stock, staffed human-player feeds and preload cap from native ``Supply``/``Route`` rows."""
    from .concept_human_routes import extract_season_human_routes
    from .concept_season_env import build_parent_grouped_stock, build_staffed_station_specs, resolve_person_route_through_items

    boundary = _normalize_ccw(getattr(field, "boundary", ())) if field is not None else ()
    polygons = extract_polygon_obstacles(field) if field is not None else ()
    person_places = _person_fed_places(season)
    items_by_of: dict[str, list] = {}
    for it in getattr(field, "items", ()):
        items_by_of.setdefault(it.of, []).append(it)
    child_points: dict[str, list] = {}
    child_shapes: dict[str, list] = {}
    for row in season.of_type(Thing):
        for parent in getattr(row, "part_of", ()):
            if row.id in items_by_of:
                pts_it = [it for it in items_by_of[row.id] if it.kind == GeometryKind.POINT]
                if pts_it:
                    child_points.setdefault(parent.id, []).extend(pts_it)
                sh_it = [it for it in items_by_of[row.id] if it.kind == GeometryKind.SHAPE]
                if sh_it:
                    child_shapes.setdefault(parent.id, []).extend(sh_it)

    supplies = list(season.of_type(Supply))
    robot_pieces = _robot_route_pieces(season)
    default_parents = {
        p.id for s in supplies if s.chosen is Choice.DEFAULT
        for p in getattr(unwrap(s.at), "part_of", ())
    }
    stock: list[StockSeed] = []
    staffed: list[StaffedSupplySpec] = []
    warnings: list[dict] = []
    preload: tuple[str, int] | None = None
    occupied_xy: dict[tuple[int, int], int] = {}

    for sup in supplies:
        pid = _resolve_piece_id(sup.piece)
        if not pid or (robot_pieces and pid not in robot_pieces):
            continue
        at = unwrap(sup.at)
        if getattr(at, "kind", None) is ThingKind.FIELD:
            continue
        if getattr(at, "kind", None) is ThingKind.ROBOT or sup.whose is Belonging.EACH_ROBOT:
            cap = int(sup.most.si) if hasattr(sup.most, "si") else 1
            if preload is None and cap > 0:
                preload = (pid, cap)
            continue
        if isinstance(sup.piece, Thing) and sup.piece.kind is ThingKind.GROUPING and at.id in default_parents:
            continue

        routed = resolve_person_route_through_items(season, at.id, pid, items_by_of) if at.id in person_places else []
        matched = routed or child_points.get(at.id) or (find_staging_subzone_items(at, sup, items_by_of) if isinstance(at, Zone) else []) or items_by_of.get(at.id) or []
        if not matched and isinstance(at, Zone):
            matched = [it for k, lst in items_by_of.items() if k.startswith(f"{at.id}-") for it in lst if it.kind == GeometryKind.SHAPE]
        piece_row = season.rows.get(pid) if getattr(season, "rows", None) else None
        owned_piece = isinstance(piece_row, Piece) and piece_row.belongs is Belonging.EACH_ALLIANCE
        if not matched and at.id in child_shapes:
            count_per = int(sup.least.si or sup.most.si) if hasattr(sup.least, "si") else 6
            stock.extend(build_parent_grouped_stock(sup.id, pid, count_per, child_shapes[at.id], field, _enclosing_zone_key, owned_piece=owned_piece))
            continue
        if not matched:
            continue

        count_per = int(sup.least.si or sup.most.si) if hasattr(sup.least, "si") else len(matched)
        is_staffed = at.id in person_places or (
            len(boundary) >= 3 and all((c := _item_centroid(it)) is not None and not point_in_polygon(c, boundary) for it in matched)
        )
        if is_staffed:
            staffed.extend(build_staffed_station_specs(
                sup.id, pid, count_per, matched, field, boundary, polygons,
                _item_centroid, _enclosing_zone_key, push_out_of_polygons_and_boundary,
                season=season, route_modes=route_modes,
            ))
            continue

        if len(matched) >= count_per or (sup.whose is Belonging.EACH_ALLIANCE and len(matched) >= 2 * count_per):
            shared_ring_al: dict[int, str] = {}
            if (
                owned_piece
                and sup.whose is Belonging.EACH_ALLIANCE
                and len(matched) >= 2 * count_per
                and count_per > 0
                and all(not isinstance(it.alliance, Alliance) for it in matched)
            ):
                valid_ring = [(idx, c) for idx, it in enumerate(matched) if (c := _item_centroid(it)) is not None]
                if valid_ring:
                    mx = sum(c[0] for _, c in valid_ring) / len(valid_ring)
                    my = sum(c[1] for _, c in valid_ring) / len(valid_ring)
                    valid_ring.sort(key=lambda pair: atan2(pair[1][1] - my, pair[1][0] - mx))
                    for rank, (orig_idx, _) in enumerate(valid_ring):
                        shared_ring_al[orig_idx] = ("BLUE", "RED")[(rank + (rank // count_per if count_per % 2 == 0 else 0)) % 2]
            for idx, it in enumerate(matched):
                c = _item_centroid(it)
                if c is None:
                    continue
                bucket = (round(c[0] * 10), round(c[1] * 10))
                stack_n = occupied_xy.get(bucket, 0)
                occupied_xy[bucket] = stack_n + 1
                z = 0.08 + 0.18 * stack_n
                al_tag = it.alliance.name if (owned_piece and isinstance(it.alliance, Alliance)) else shared_ring_al.get(idx)
                stock.append(StockSeed(f"st-{sup.id.split('.', 1)[-1]}-{idx + 1}", pid, (round(c[0], 4), round(c[1], 4), round(z, 3)), _enclosing_zone_key(field, c), alliance=al_tag))
        else:
            pack_zone_stock(season, matched, sup, pid, count_per, max_zone_pieces, field, stock, warnings, _enclosing_zone_key, owned_piece=owned_piece)
    banking_targets = ()
    if route_modes is not None:
        extra_sups, extra_bank = extract_season_human_routes(season, field, route_modes=route_modes, polygons=polygons, boundary=boundary)
        seen_kinds = {(s.alliance, getattr(s, "route_kind", "chute")) for s in staffed}
        for es in extra_sups:
            if (es.alliance, getattr(es, "route_kind", "chute")) not in seen_kinds:
                staffed.append(es)
        banking_targets = tuple(extra_bank)
    out = {"stock": tuple(stock), "staffed_supplies": tuple(staffed), "preload": preload, "stock_warnings": tuple(warnings)}
    if banking_targets:
        out["banking_targets"] = banking_targets
    return out
