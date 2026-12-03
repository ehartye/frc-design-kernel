"""The size check of a season's field geometry (`geometry`): each stated Dimension of a field Thing or a Zone whose
measure has a meaning on the record is compared with what the geometry draws, and a difference beyond tolerance must
be listed in authored.json's nominal_differences with both values. The drawings and CAD win for the field: the
Dimension keeps the manual's nominal value, the geometry the drawn one, and the listing records both. Every Dimension
of a field thing or zone that is not compared is listed under `skipped`, with the reason.

What is measured: the items of the Dimension's row, each on its own (the items and pieces a comparison names, if it
names any); a row with no item of its own, the union of its parts' items, per alliance; the FIELD, its boundary.

How: a WIDTH (along y) or DEPTH (along x), unless a comparison names the other axis, is the overall extent; for an
opening in an upright plane the WIDTH runs across the plane and the HEIGHT up it. A HEIGHT runs bottom to top; a
TOP_ABOVE or BOTTOM_ABOVE the field carpet is the top or bottom; a point has a height and no extent. A
HORIZONTAL_DISTANCE (seen from above) or CENTER_DISTANCE (centre to centre) runs to the nearest item of the reference
on the side its Copy names; a DISTANCE runs between two points. A moving structure's settings are compared one by one.
Anything else is skipped, with the reason."""

import math

from .field import Thing, Zone
from .geometry import NOMINAL_REASON, plane_normal, all_pieces, centre, label, placeable
from .geometry_types import FieldGeometry, GeometryItem, GeometryKind, SizeComparison
from .problem import Problem
from .quantities import Length
from .scoring import Copy
from .season import Season
from .sizes import Dimension
from .vocab import Alliance, Belonging, Blank, Datum, Measure, Side, ThingKind

TOLERANCE_M = 0.0254
"""The tolerance where the drawings state none: 25.4 mm, an assumption with no source."""
LISTED_M = 0.001
"""How near a listed drawn value must be to the record's (1 mm), so a listing says what the record holds."""
EXTENTS = (Measure.WIDTH, Measure.DEPTH, Measure.HEIGHT, Measure.TOP_ABOVE, Measure.BOTTOM_ABOVE)
DISTANCES = (Measure.HORIZONTAL_DISTANCE, Measure.CENTER_DISTANCE, Measure.DISTANCE)


def _metres(q: object) -> float | None:
    return float(q.si) if isinstance(q, Length) else None


def _corners(item: GeometryItem, pieces: tuple) -> list[tuple]:
    """Every corner of the parts of an item that are measured, as (x, y, z); a piece gives its plan at both heights."""
    if item.kind is GeometryKind.SHAPE:
        return [(c[0], c[1], z) for p in pieces for c in p.plan for z in p.band]
    if item.outline:
        return list(item.outline)
    return [item.at]


def _upright(item: GeometryItem) -> tuple | None:
    """For an opening in an upright plane, the level direction across it; None otherwise."""
    if not item.outline:
        return None
    n = plane_normal(item.outline)
    if n is None or abs(n[2]) > 0.5:
        return None
    size = math.hypot(n[0], n[1])
    return -n[1] / size, n[0] / size


def _extent(dim: Dimension, items: list[tuple], along: str) -> tuple[float | None, str]:
    """What a set of (item, pieces) draws for an extent measure, or None with the reason it means nothing there."""
    corners = [c for item, pieces in items for c in _corners(item, pieces)]
    zs = [c[2] for c in corners]
    m = dim.measure
    if m in (Measure.TOP_ABOVE, Measure.BOTTOM_ABOVE):
        if dim.reference is not Datum.FIELD_CARPET:
            return None, f"its {m.name} is measured from {value_name(dim.reference)}, not the field carpet"
        found = max(zs) if m is Measure.TOP_ABOVE else min(zs)
        return (None, "its top is unbounded") if math.isinf(found) else (found, "")
    if all(i.kind in (GeometryKind.POINT, GeometryKind.POSE) for i, _ in items):
        return None, f"a {m.name} means nothing on a point"
    across = _upright(items[0][0]) if len(items) == 1 else None
    if m is Measure.HEIGHT:
        span = max(zs) - min(zs)
        return (None, "its top is unbounded") if math.isinf(span) else (span, "")
    if across and m is Measure.WIDTH and not along:
        values = [c[0] * across[0] + c[1] * across[1] for c in corners]
        return max(values) - min(values), ""
    if across:
        return None, f"a {m.name} of an opening in an upright plane is not measured (its WIDTH and HEIGHT are)"
    axis = "xy".index(along or ("y" if m is Measure.WIDTH else "x"))
    return max(c[axis] for c in corners) - min(c[axis] for c in corners), ""


def value_name(v: object) -> str:
    """A reference in a few words: a word by its name, a row by its id, a Copy by its row's id and side."""
    if isinstance(v, Copy):
        return f"{v.of.id} ({v.side.name})"
    return getattr(v, "id", None) or getattr(v, "name", None) or type(v).__name__


def _point_segment(p: tuple, a: tuple, b: tuple) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    t = 0.0 if not length else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length))
    return math.dist(p[:2], (a[0] + t * dx, a[1] + t * dy))


def _inside(p: tuple, plan: tuple) -> bool:
    """Whether a point is inside (or on) a convex outline."""
    turns = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for a, b in zip(plan, plan[1:] + plan[:1])]
    return all(t >= -1e-12 for t in turns) or all(t <= 1e-12 for t in turns)


def _crossing(a: tuple, b: tuple) -> bool:
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return any(side(p, q, r) * side(p, q, s) < 0 and side(r, s, p) * side(r, s, q) < 0
               for p, q in zip(a, a[1:] + a[:1]) for r, s in zip(b, b[1:] + b[:1]))


def _plan_gap(a: tuple, b: tuple) -> float:
    """The shortest distance seen from above between two convex outlines (a point is an outline of one corner)."""
    if (len(b) > 2 and any(_inside(p, b) for p in a)) or (len(a) > 2 and any(_inside(p, a) for p in b)):
        return 0.0
    if len(a) > 2 and len(b) > 2 and _crossing(a, b):
        return 0.0
    edges = lambda plan: list(zip(plan, plan[1:] + plan[:1])) if len(plan) > 1 else [(plan[0], plan[0])]
    return min([_point_segment(p, *e) for p in a for e in edges(b)]
               + [_point_segment(p, *e) for p in b for e in edges(a)])


def _outlines(item: GeometryItem) -> list[tuple]:
    if item.kind is GeometryKind.SHAPE:
        return [p.plan for p in all_pieces(item)]
    if item.outline:
        return [tuple(c[:2] for c in item.outline)]
    return [(item.at[:2],)]


def _between(dim: Dimension, item: GeometryItem, other: GeometryItem) -> float | None:
    if dim.measure is Measure.CENTER_DISTANCE:
        return math.dist(centre(item), centre(other))
    if dim.measure is Measure.HORIZONTAL_DISTANCE:
        return min(_plan_gap(a, b) for a in _outlines(item) for b in _outlines(other))
    if item.at and other.at:
        return math.dist(item.at, other.at)
    return None


def _references(dim: Dimension, item: GeometryItem, geometry: FieldGeometry) -> list[GeometryItem]:
    """The reference's items on the side the Dimension names, seen from the item's alliance."""
    ref = dim.reference.of if isinstance(dim.reference, Copy) else dim.reference
    found = geometry.items_of(ref.id)
    if not isinstance(dim.reference, Copy) or dim.reference.side is Side.ANY or not isinstance(item.alliance, Alliance):
        return found
    other = Alliance.RED if item.alliance is Alliance.BLUE else Alliance.BLUE
    wanted = item.alliance if dim.reference.side is Side.OWN else other
    return [i for i in found if i.alliance is wanted]


def _sets(item: GeometryItem, pieces: tuple) -> list[tuple[str, tuple]]:
    """(name, the pieces measured) for each setting of an item: the named pieces only, when a comparison names them."""
    sets = [(c.name, c.pieces) for c in item.configurations] or [("", item.pieces)]
    return [(name, tuple(p[k] for k in pieces if k < len(p)) if pieces else p) for name, p in sets]


def _parts(season: Season, row: object, geometry: FieldGeometry) -> list[tuple[str, list[GeometryItem]]]:
    """A whole's physical parts' items (Things that are part of it; never a Zone that is, which a rule may draw far
    past the whole), grouped as the whole's copies: per alliance (or one group for a shared whole); none when the whole
    has more than one copy per owner, whose parts' copies could not be matched to its own."""
    parts = {part.id for part, field in season.referrers(row.id) if field == "part_of" and isinstance(part, Thing)}
    items = [i for part in sorted(parts) for i in geometry.items_of(part)]
    copies = getattr(row, "copies", None)
    if not items or (hasattr(copies, "si") and copies.si > 1):
        return []
    groups: dict[object, list[GeometryItem]] = {}
    for i in items:
        groups.setdefault(i.alliance if row.belongs is not Belonging.SHARED else Blank.NOT_APPLICABLE, []).append(i)
    return [(f"{label(row.id, a, 1)} (its parts)", g) for a, g in sorted(groups.items(), key=lambda x: str(x[0]))]


def drawn(season: Season, dim: Dimension, geometry: FieldGeometry, rule: SizeComparison | None,
          problems: list) -> tuple[list[tuple[str, float]], str]:
    """(what was measured, the drawn value) for each measured set, or none and the reason the Dimension is skipped."""
    along, pieces = (rule.along, rule.pieces) if rule else ("", ())
    row = dim.of
    if isinstance(row, Thing) and row.kind is ThingKind.FIELD:
        if dim.measure not in (Measure.WIDTH, Measure.DEPTH):
            return [], f"a {dim.measure.name} of the field is not drawn (its boundary has no height)"
        axis = "xy".index(along or ("y" if dim.measure is Measure.WIDTH else "x"))
        return [("the boundary", max(c[axis] for c in geometry.boundary) - min(c[axis] for c in geometry.boundary))], ""
    items = [geometry.item(k.of, k.alliance, k.copy) for k in rule.items] if rule and rule.items else \
        geometry.items_of(row.id)
    items = [i for i in items if i is not None]
    for i in items:
        for k in pieces:
            if all(k >= len(p) for _, p in _sets(i, ())):
                problems.append(Problem("sizes", dim.id, f"the comparison names piece {k} of "
                                                         f"{label(i.of, i.alliance, i.copy)}, which has none"))
    if dim.measure in DISTANCES:
        ref = dim.reference.of if isinstance(dim.reference, Copy) else dim.reference
        if not isinstance(ref, (Thing, Zone)):
            return [], f"its {dim.measure.name} is measured from {value_name(ref)}, not a field thing or zone"
        found = [(label(i.of, i.alliance, i.copy), min(vs)) for i in items
                 if (vs := [v for o in _references(dim, i, geometry) if (v := _between(dim, i, o)) is not None])]
        return found, "" if found else ("it has no item, or its reference has no item on that side"
                                        if items else "it has no item")
    sets = [(f"{label(i.of, i.alliance, i.copy)} {name}".strip(), [(i, p)]) for i in items
            for name, p in _sets(i, pieces) if p or i.kind is not GeometryKind.SHAPE]
    if not items:
        sets = [(what, [(i, all_pieces(i)) for i in group]) for what, group in _parts(season, row, geometry)]
    if not sets:
        return [], "it has no item, and no part of it has one it could be measured on"
    found, why = [], ""
    for what, measured in sets:
        v, why = _extent(dim, measured, along)
        if v is not None:
            found.append((what, v))
    return found, "" if found else why


def _skip_reason(dim: Dimension) -> str:
    if dim.measure not in EXTENTS + DISTANCES:
        return f"{dim.measure.name} is not compared: the record gives it no meaning"
    if all(_metres(q) is None for q in (dim.value.nominal, dim.value.least, dim.value.most)):
        return "it states no length"
    return ""


def _off(stated: tuple, value: float) -> float:
    """How far a drawn value is from the stated one (nominal, or the band from least to most): 0 when on it."""
    nominal, least, most = stated
    if nominal is not None:
        return abs(value - nominal)
    return max(0.0, (least if least is not None else value) - value, value - (most if most is not None else value))


def sizes(season: Season, geometry: FieldGeometry) -> dict:
    """Every compared size, each within tolerance, listed, or a problem; every field Dimension skipped, with why; and
    each listing that matches nothing."""
    listed: dict[str, list] = {}
    for n in geometry.nominal_differences:
        listed.setdefault(n.dimension, []).append(n)
    how: dict[str, SizeComparison] = {}
    problems: list[Problem] = []
    for c in geometry.comparisons:
        if c.dimension in how:
            problems.append(Problem("sizes", c.dimension, "two comparisons for one Dimension; keep one (the first is "
                                                          "used)"))
        how.setdefault(c.dimension, c)
    compared, skipped, used = [], [], set()
    for dim in season.of_type(Dimension):
        if not isinstance(dim.of, (Thing, Zone)) or placeable(dim.of):
            continue
        rule = how.get(dim.id)
        if rule and rule.skip:
            skipped.append({"dimension": dim.id, "measure": dim.measure.name, "reason": rule.skip, "by": "comparison"})
            continue
        why = _skip_reason(dim)
        found, why = ([], why) if why else drawn(season, dim, geometry, rule, problems)
        if not found:
            skipped.append({"dimension": dim.id, "measure": dim.measure.name, "reason": why})
            continue
        stated = tuple(_metres(q) for q in (dim.value.nominal, dim.value.least, dim.value.most))
        tolerance = rule.tolerance if rule and not isinstance(rule.tolerance, Blank) else TOLERANCE_M
        for what, value in found:
            entry = {"dimension": dim.id, "item": what, "measure": dim.measure.name, "stated": stated[0],
                     "drawn": round(value, 6), "tolerance": tolerance, "status": "within"}
            if _off(stated, value) > tolerance:
                match = [n for n in listed.get(dim.id, ()) if abs(n.drawn - value) <= LISTED_M
                         and (stated[0] is None or abs(n.nominal - stated[0]) <= 1e-9)]
                entry["status"] = "listed" if match else "unlisted"
                used.update(map(id, match))
                if not match:
                    problems.append(Problem("sizes", dim.id, _unlisted(what, stated, value, tolerance,
                                                                       listed.get(dim.id, ()))))
            compared.append(entry)
    measured = {c["dimension"] for c in compared}
    why_not = {s["dimension"]: s["reason"] for s in skipped}
    for dim, rule in how.items():
        if rule.skip and dim not in why_not:
            problems.append(Problem("sizes", dim, "a comparison skips it, but it is not a size of a field thing or "
                                                  "zone, so the check would never compare it; remove the comparison"))
        if dim not in measured and not rule.skip:
            because = why_not.get(dim, "it is not a size of a field thing or zone")
            problems.append(Problem("sizes", dim, f"a comparison names it, but the check compares nothing for it "
                                                  f"({because}); remove the comparison"))
    for n in geometry.nominal_differences:
        if n.reason != NOMINAL_REASON:
            problems.append(Problem("sizes", n.dimension, f'nominal_differences gives the reason "{n.reason}"; the '
                                                          f'reason is always "{NOMINAL_REASON}"'))
        if id(n) not in used:
            problems.append(Problem("sizes", n.dimension, f"nominal_differences lists it (manual {n.nominal:g} m, "
                                                          f"drawn {n.drawn:g} m), but no compared value of it differs "
                                                          f"so beyond tolerance: remove or correct the entry"))
    return {"compared": compared, "skipped": skipped, "problems": problems}


def _unlisted(what: str, stated: tuple, value: float, tolerance: float, entries: tuple) -> str:
    if stated[0] is not None:
        text = (f"{what}: the record draws {value:.4g} m, the manual states {stated[0]:g} m; "
                f"{abs(value - stated[0]) * 1000:.0f} mm off, beyond {tolerance * 1000:g} mm")
    else:
        text = (f"{what}: the record draws {value:.4g} m, outside the manual's {stated[1]} to {stated[2]} m by more "
                f"than {tolerance * 1000:g} mm")
    if entries:
        return text + "; nominal_differences lists it with other values (" + "; ".join(
            f"manual {n.nominal:g} m, drawn {n.drawn:g} m" for n in entries) + ")"
    return text + "; list it in nominal_differences with both values, or correct the record"
