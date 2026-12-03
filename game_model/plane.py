"""Plan-view tests on convex outlines (corners [x, y] in metres, field frame), for the referee's zone tests: area, the
overlap of two outlines, whether one is covered by others, and whether a point lies in one. Standard library only."""

from typing import NamedTuple

AREA_EPS = 1e-9
"""Overlaps smaller than this many square metres are none: two outlines sharing only an edge do not overlap."""


def area(plan: tuple) -> float:
    """The signed area of an outline: above 0 when its corners turn anticlockwise seen from above."""
    n = len(plan)
    return sum(plan[i][0] * plan[(i + 1) % n][1] - plan[(i + 1) % n][0] * plan[i][1] for i in range(n)) / 2


def anticlockwise(plan: tuple) -> tuple:
    """The outline with its corners turning anticlockwise."""
    return tuple(plan) if area(plan) >= 0 else tuple(reversed(plan))


def _side(a: tuple, b: tuple, p: tuple) -> float:
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _cross_point(p: tuple, q: tuple, a: tuple, b: tuple) -> tuple:
    sp, sq = _side(a, b, p), _side(a, b, q)
    k = sp / (sp - sq)
    return p[0] + k * (q[0] - p[0]), p[1] + k * (q[1] - p[1])


def clip(subject: tuple, clipper: tuple) -> tuple:
    """The part of a convex outline inside another convex outline (Sutherland-Hodgman), possibly empty."""
    out = list(anticlockwise(subject))
    edges = anticlockwise(clipper)
    for i in range(len(edges)):
        a, b = edges[i], edges[(i + 1) % len(edges)]
        given, out = out, []
        for j in range(len(given)):
            p, q = given[j], given[(j + 1) % len(given)]
            p_in, q_in = _side(a, b, p) >= 0, _side(a, b, q) >= 0
            if p_in:
                out.append(p)
            if p_in != q_in:
                out.append(_cross_point(p, q, a, b))
        if not out:
            return ()
    return tuple(out)


def overlap(a: tuple, b: tuple) -> float:
    """The area two convex outlines share, in square metres."""
    shared = clip(a, b)
    return abs(area(shared)) if len(shared) >= 3 else 0.0


def overlaps(a: tuple, b: tuple) -> bool:
    """Whether two convex outlines share some area."""
    return overlap(a, b) > AREA_EPS


def covered(plan: tuple, pieces: list) -> bool:
    """Whether a convex outline lies inside the union of convex pieces that do not overlap each other (a zone's
    pieces): the areas it shares with them add up to its own."""
    return sum(overlap(plan, p) for p in pieces) >= abs(area(plan)) - AREA_EPS


def contains(plan: tuple, point: tuple) -> bool:
    """Whether a point [x, y] lies in a convex outline, its edge included."""
    ring = anticlockwise(plan)
    return all(_side(ring[i], ring[(i + 1) % len(ring)], point) >= -1e-12 for i in range(len(ring)))


def middle(plan: tuple) -> tuple:
    """The middle of an outline's corners."""
    return sum(p[0] for p in plan) / len(plan), sum(p[1] for p in plan) / len(plan)


class Outline(NamedTuple):
    """An outline made ready for many tests: its corners turning anticlockwise, its box (x0, x1, y0, y1) and its
    area. The tests on outlines give the same answers as the functions above, for less work."""
    ring: tuple
    box: tuple
    size: float


def ready(plan: tuple) -> Outline:
    """An outline (corners [x, y]) made ready."""
    ring = anticlockwise(plan)
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    return Outline(ring, (min(xs), max(xs), min(ys), max(ys)), abs(area(plan)))


def _apart(a: tuple, b: tuple) -> bool:
    """Whether two boxes are strictly apart: their outlines then share no area."""
    return a[1] < b[0] or b[1] < a[0] or a[3] < b[2] or b[3] < a[2]


def _shared(a: Outline, b: Outline) -> float:
    """overlap(a, b) for ready outlines: the same clip, without turning the corners again."""
    out = list(a.ring)
    edges = b.ring
    for i in range(len(edges)):
        p0, p1 = edges[i], edges[(i + 1) % len(edges)]
        given, out = out, []
        for j in range(len(given)):
            p, q = given[j], given[(j + 1) % len(given)]
            p_in, q_in = _side(p0, p1, p) >= 0, _side(p0, p1, q) >= 0
            if p_in:
                out.append(p)
            if p_in != q_in:
                out.append(_cross_point(p, q, p0, p1))
        if not out:
            return 0.0
    return abs(area(tuple(out))) if len(out) >= 3 else 0.0


def overlaps_ready(a: Outline, b: Outline) -> bool:
    """overlaps(a, b) for ready outlines."""
    return not _apart(a.box, b.box) and _shared(a, b) > AREA_EPS


def covered_ready(a: Outline, pieces: list) -> bool:
    """covered(a, pieces) for ready outlines: a piece whose box is apart adds no area."""
    return sum(_shared(a, p) for p in pieces if not _apart(a.box, p.box)) >= a.size - AREA_EPS


def contains_ready(a: Outline, point: tuple) -> bool:
    """contains(a, point) for a ready outline."""
    ring, n = a.ring, len(a.ring)
    return all(_side(ring[i], ring[(i + 1) % n], point) >= -1e-12 for i in range(n))
