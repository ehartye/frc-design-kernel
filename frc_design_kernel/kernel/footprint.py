"""What a solid covers seen from above: a convex outline on the floor and the heights it spans. Lengths in millimetres.

    footprint(shapes, tolerance_mm) -> (outline [[x, y], ...], [bottom, top])
    convex_outline(points) -> [[x, y], ...]
    widened(outline, tolerance_mm) -> [[x, y], ...]
    sliced(shape, heights_mm) -> [solid, ...], or None when the cuts lose material
    rough_box(shapes) -> [xmin, ymin, zmin, xmax, ymax, zmax]
    flat_faces(shape) -> [(area, centre [x, y, z], outward normal [x, y, z]), ...]

The outline is the convex hull of the shapes' mesh corners seen from above. Those corners lie on the true surfaces,
so for flat faces the outline is exact, and across a round face it sits at most the mesher's deflection (MESH_MM)
inside the true outline. widened then trades corners for size: it takes away a side by running its two neighbours on
until they meet, while the new corner stays within the tolerance of the outline it started from. So the reduced
outline holds the whole hull, has far fewer corners on a round shape, and is nowhere more than the tolerance outside
it. With no tolerance only corners in the middle of a straight side are dropped, which convex_outline already does.

The heights are those of the box fitted to the shapes' true surfaces.
"""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepGProp import BRepGProp
from OCP.GeomAbs import GeomAbs_Plane
from OCP.GProp import GProp_GProps

from .between import faces
from .mesh import triangles
from .props import bounds, volume
from .split import LOST, cut, outward

MESH_MM = 0.2           # how far a mesh triangle may stray from a round face
MESH_RAD = 0.5          # the mesher's angular deflection: coarse enough that a round face gives few corners to reduce


def _turn(o, a, b):
    """Twice the signed area of the triangle o, a, b: positive when a to b turns counter-clockwise about o."""
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def convex_outline(points):
    """The convex hull of points [x, y], counter-clockwise from the lowest x (then lowest y), with no corner in the middle
    of a straight side."""
    ordered = sorted({(float(x), float(y)) for x, y in points})
    if len(ordered) < 3:
        return [list(p) for p in ordered]
    lower, upper = [], []
    for p in ordered:
        while len(lower) >= 2 and _turn(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(ordered):
        while len(upper) >= 2 and _turn(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return [list(p) for p in lower[:-1] + upper[:-1]]


def _meet(a, b, c, d):
    """Where the line from a through b, run on past b, meets the line from d through c, run on past c; None if they do
    not meet ahead of both (parallel, or turning away)."""
    r, s = (b[0] - a[0], b[1] - a[1]), (c[0] - d[0], c[1] - d[1])
    across = r[0] * s[1] - r[1] * s[0]
    if abs(across) < 1e-12:
        return None
    q = (d[0] - a[0], d[1] - a[1])
    t, u = (q[0] * s[1] - q[1] * s[0]) / across, (q[0] * r[1] - q[1] * r[0]) / across
    return (a[0] + t * r[0], a[1] + t * r[1]) if t >= 1 and u >= 1 else None


def _outside_by(point, outline):
    """How far a point lies outside a convex outline: 0 inside, else the distance to its nearest side."""
    worst, nearest = -math.inf, math.inf
    for a, b in zip(outline, outline[1:] + outline[:1]):
        side = (b[0] - a[0], b[1] - a[1])
        size = math.hypot(*side)
        worst = max(worst, -_turn(a, b, point) / size)
        t = max(0.0, min(1.0, ((point[0] - a[0]) * side[0] + (point[1] - a[1]) * side[1]) / size ** 2))
        nearest = min(nearest, math.hypot(point[0] - a[0] - t * side[0], point[1] - a[1] - t * side[1]))
    return 0.0 if worst <= 0 else nearest


def widened(outline, tolerance_mm):
    """A convex outline with fewer corners that holds the whole of it and lies within tolerance_mm of it (see above).

    Corners are kept in a ring (each knows the one before and after it). The side whose removal moves the outline
    least goes first, until every removal would move it more than the tolerance. Taking a side away changes the
    options of the four sides next to it only, so only those are worked out again.
    """
    first, n = [tuple(p) for p in outline], len(outline)
    at, after, before = list(first), [(i + 1) % n for i in range(n)], [(i - 1) % n for i in range(n)]
    alive = [True] * n

    def option(i):
        corner = _meet(at[before[i]], at[i], at[after[i]], at[after[after[i]]])
        return None if corner is None else (_outside_by(corner, first), corner)

    options, left = [option(i) for i in range(n)], n
    while left > 3:
        best = min((i for i in range(n) if alive[i] and options[i] is not None and options[i][0] <= tolerance_mm),
                   key=lambda i: options[i][0], default=None)
        if best is None:
            break
        gone = after[best]
        at[best], alive[gone], options[gone] = options[best][1], False, None
        after[best], before[after[gone]] = after[gone], best
        left -= 1
        for i in (before[before[best]], before[best], best, after[best]):
            options[i] = option(i)
    ring, i = [], next(i for i in range(n) if alive[i])
    for _ in range(left):
        ring.append(at[i])
        i = after[i]
    return [list(p) for p in _from_lowest(ring)]


def _from_lowest(shape):
    start = min(range(len(shape)), key=lambda i: shape[i])
    return shape[start:] + shape[:start]


def footprint(shapes, tolerance_mm):
    """(the convex outline of shapes seen from above, widened within tolerance_mm; [bottom, top]) in millimetres."""
    corners, low, high = [], math.inf, -math.inf
    for shape in shapes:
        corners += [(p[0], p[1]) for p in triangles(shape, MESH_MM, MESH_RAD)["vertices"]]
        box = bounds(shape)
        low, high = min(low, box[2]), max(high, box[5])
    return widened(convex_outline(corners), tolerance_mm), [low, high]


def rough_box(shapes):
    """A quick box round shapes: it holds them, but may stand a little off a curved face (it is built from the curves'
    control points). Enough to tell where a part stands; props.bounds fits the true surfaces, far more slowly."""
    box = Bnd_Box()
    for shape in shapes:
        BRepBndLib.Add_s(shape, box, False)
    return [*box.CornerMin().Coord(), *box.CornerMax().Coord()]


def sliced(shape, heights_mm):
    """The solids a shape is cut into by level planes at each height; None when the cuts lose material (the splitter
    can, on an imported part), so the caller keeps the shape whole."""
    pieces = [shape]
    for height in sorted(heights_mm):
        pieces = [part for piece in pieces for part in (cut(piece, (0.0, 0.0, 1.0), height) or [piece])]
    whole = volume(shape)
    return pieces if abs(sum(volume(p) for p in pieces) - whole) <= LOST * max(whole, 1.0) + 1e-3 else None


def flat_faces(shape):
    """Every flat face of a shape as (area, centre, outward unit normal)."""
    found = []
    for face in faces(shape):
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        normal = outward(face, surface, surface.FirstUParameter(), surface.FirstVParameter())
        if normal is None:
            continue
        measured = GProp_GProps()
        BRepGProp.SurfaceProperties_s(face, measured)
        found.append((measured.Mass(), list(measured.CentreOfMass().Coord()), list(normal[1])))
    return found
