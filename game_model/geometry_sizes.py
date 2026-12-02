"""The size check of a season's field geometry (`geometry`): each stated Dimension of a field Thing whose measure has
a defined meaning on the record is compared with what the geometry draws, and a difference beyond tolerance must be
listed in authored.json's nominal_differences with both values. The drawings and CAD win for the field: the
Dimension keeps the manual's nominal value, the geometry the drawn one, and the listing records both.

Compared: a WIDTH (along y) or DEPTH (along x), unless a comparison names the other axis: a shape's overall extent, or
the boundary's for the FIELD; a HEIGHT: bottom to top; a TOP_ABOVE or BOTTOM_ABOVE the field carpet: a shape's top or
bottom, a point's height; a HORIZONTAL_DISTANCE (seen from above) or CENTER_DISTANCE (centre to centre) to a
reference Thing, to the nearest of its items on the side the reference names; a DISTANCE between two points. A moving
structure's settings are compared one by one. Anything else is not compared."""

import math

from .field import Thing
from .geometry import NOMINAL_REASON, all_pieces, centre, label
from .geometry_types import FieldGeometry, GeometryItem, GeometryKind
from .problem import Problem
from .quantities import Length
from .scoring import Copy
from .season import Season
from .sizes import Dimension
from .vocab import Alliance, Blank, Datum, Measure, Side, ThingKind

TOLERANCE_M = 0.0254
"""The tolerance where the drawings state none: 25.4 mm, an assumption with no source."""
LISTED_M = 0.001
"""How near a listed drawn value must be to the record's (1 mm), so a listing says what the record holds."""
COMPARED = (Measure.WIDTH, Measure.DEPTH, Measure.HEIGHT, Measure.TOP_ABOVE, Measure.BOTTOM_ABOVE,
            Measure.HORIZONTAL_DISTANCE, Measure.CENTER_DISTANCE, Measure.DISTANCE)


def _metres(q: object) -> float | None:
    return float(q.si) if isinstance(q, Length) else None


def _extent(plans: list, axis: int) -> float:
    values = [c[axis] for plan in plans for c in plan]
    return max(values) - min(values)


def _shape_value(dim: Dimension, pieces: tuple, along: str) -> float | None:
    """What a set of pieces draws for one measure, or None when the measure means nothing on it."""
    plans, bands = [p.plan for p in pieces], [p.band for p in pieces]
    m = dim.measure
    if m in (Measure.WIDTH, Measure.DEPTH):
        return _extent(plans, "xy".index(along or ("y" if m is Measure.WIDTH else "x")))
    if m is Measure.HEIGHT:
        return max(b[1] for b in bands) - min(b[0] for b in bands)
    if m is Measure.TOP_ABOVE and dim.reference is Datum.FIELD_CARPET:
        return max(b[1] for b in bands)
    if m is Measure.BOTTOM_ABOVE and dim.reference is Datum.FIELD_CARPET:
        return min(b[0] for b in bands)
    return None


def _point_segment(p: tuple, a: tuple, b: tuple) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = dx * dx + dy * dy
    t = 0.0 if not length else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length))
    return math.dist(p[:2], (a[0] + t * dx, a[1] + t * dy))


def _inside(p: tuple, plan: tuple) -> bool:
    """Whether a point is inside (or on) a convex outline."""
    turns = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for a, b in zip(plan, plan[1:] + plan[:1])]
    return all(t >= -1e-12 for t in turns) or all(t <= 1e-12 for t in turns)


def _plan_gap(a: tuple, b: tuple) -> float:
    """The shortest distance seen from above between two convex outlines (a point is an outline of one corner)."""
    if (len(b) > 2 and any(_inside(p, b) for p in a)) or (len(a) > 2 and any(_inside(p, a) for p in b)):
        return 0.0
    edges = lambda plan: list(zip(plan, plan[1:] + plan[:1])) if len(plan) > 1 else [(plan[0], plan[0])]
    found = [_point_segment(p, *e) for p in a for e in edges(b)] + [_point_segment(p, *e) for p in b for e in edges(a)]
    if len(a) > 2 and len(b) > 2 and _crossing(a, b):
        return 0.0
    return min(found)


def _crossing(a: tuple, b: tuple) -> bool:
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    for p, q in zip(a, a[1:] + a[:1]):
        for r, s in zip(b, b[1:] + b[:1]):
            if side(p, q, r) * side(p, q, s) < 0 and side(r, s, p) * side(r, s, q) < 0:
                return True
    return False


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
    if dim.measure is Measure.DISTANCE and item.at and other.at:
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


def drawn(dim: Dimension, item: GeometryItem, geometry: FieldGeometry, along: str) -> list[tuple[str, float]]:
    """(what was measured, the value the geometry draws) for one item: one per setting of a moving structure; empty
    when the measure means nothing on this item."""
    if dim.measure in (Measure.HORIZONTAL_DISTANCE, Measure.CENTER_DISTANCE, Measure.DISTANCE):
        ref = dim.reference.of if isinstance(dim.reference, Copy) else dim.reference
        if not isinstance(ref, Thing):
            return []
        values = [v for o in _references(dim, item, geometry) if (v := _between(dim, item, o)) is not None]
        return [(label(item.of, item.alliance, item.copy), min(values))] if values else []
    if item.kind is GeometryKind.SHAPE:
        sets = [(c.name, c.pieces) for c in item.configurations] or [("", item.pieces)]
        found = [(f"{label(item.of, item.alliance, item.copy)} {name}".strip(), _shape_value(dim, pieces, along))
                 for name, pieces in sets]
        return [(what, v) for what, v in found if v is not None]
    if item.at and dim.measure in (Measure.TOP_ABOVE, Measure.BOTTOM_ABOVE) and dim.reference is Datum.FIELD_CARPET:
        return [(label(item.of, item.alliance, item.copy), item.at[2])]
    return []


def _values(dim: Dimension, geometry: FieldGeometry, along: str) -> list[tuple[str, float]]:
    if dim.of.kind is ThingKind.FIELD:
        if dim.measure not in (Measure.WIDTH, Measure.DEPTH):
            return []
        axis = "xy".index(along or ("y" if dim.measure is Measure.WIDTH else "x"))
        return [("the boundary", _extent([geometry.boundary], axis))]
    return [x for item in geometry.items_of(dim.of.id) for x in drawn(dim, item, geometry, along)]


def _off(stated: tuple, value: float) -> float:
    """How far a drawn value is from the stated one (nominal, or the band from least to most): 0 when on it."""
    nominal, least, most = stated
    if nominal is not None:
        return abs(value - nominal)
    return max(0.0, (least if least is not None else value) - value, value - (most if most is not None else value))


def sizes(season: Season, geometry: FieldGeometry) -> dict:
    """Every compared size, each within tolerance, listed, or a problem; and each listing that matches nothing."""
    listed = {}
    for n in geometry.nominal_differences:
        listed.setdefault(n.dimension, []).append(n)
    how = {c.dimension: c for c in geometry.comparisons}
    compared, problems, used = [], [], set()
    for dim in season.of_type(Dimension):
        if not (isinstance(dim.of, Thing) and dim.measure in COMPARED):
            continue
        stated = tuple(_metres(q) for q in (dim.value.nominal, dim.value.least, dim.value.most))
        if stated == (None, None, None):
            continue
        rule = how.get(dim.id)
        tolerance = rule.tolerance if rule and not isinstance(rule.tolerance, Blank) else TOLERANCE_M
        for what, value in _values(dim, geometry, rule.along if rule else ""):
            off = _off(stated, value)
            entry = {"dimension": dim.id, "item": what, "measure": dim.measure.name, "stated": stated[0],
                     "drawn": round(value, 6), "tolerance": tolerance, "status": "within"}
            if off > tolerance:
                match = [n for n in listed.get(dim.id, ()) if abs(n.drawn - value) <= LISTED_M
                         and (stated[0] is None or abs(n.nominal - stated[0]) <= 1e-9)]
                entry["status"] = "listed" if match else "unlisted"
                used.update(map(id, match))
                if not match:
                    problems.append(Problem("sizes", dim.id, _unlisted(what, stated, value, tolerance,
                                                                       listed.get(dim.id, ()))))
            compared.append(entry)
    for n in geometry.nominal_differences:
        if n.reason != NOMINAL_REASON:
            problems.append(Problem("sizes", n.dimension, f'nominal_differences gives the reason "{n.reason}"; the '
                                                          f'reason is always "{NOMINAL_REASON}"'))
        if id(n) not in used:
            problems.append(Problem("sizes", n.dimension, f"nominal_differences lists it (manual {n.nominal:g} m, "
                                                          f"drawn {n.drawn:g} m), but no compared value of it differs "
                                                          f"so beyond tolerance: remove or correct the entry"))
    return {"compared": compared, "problems": problems}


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
