"""What the robot weighs, where its centre of mass is, and the inertia of its groups, at a pose.

Every weight is three numbers: the nominal value and the low and high ends of its range. A plain or measured number
is exact, so it counts at both ends; only an assumed range widens them. The ends add separately, so a total's range
is the sum of the low ends and the sum of the high ends.

Each solid's mass sits at the centre of its volume. A group with one lump mass has it spread over its solids by
volume. Weight with no solid (`extraMass`) is a point at the centre of its group's volume. Fixtures are not part of
the robot and are left out. A pose only moves solids rigidly, so each solid's volume, centre and second moments are
taken from the solid as drawn and moved by its group's placement: no shape is moved or measured again for a pose.
"""
from ..builder import mass_summary, placement
from ..builder.mass_summary import ZERO, Weight, add, totals, weights
from ..motion import matrix as mx

KG_MM2 = 1e-6       # kg mm^2 in kg m^2


def weighted_centre(items):
    """The centre of [(weight, point)], or None when the weights add to nothing."""
    total = sum(weight for weight, _ in items)
    if total <= 0:
        return None
    return [sum(weight * point[i] for weight, point in items) / total for i in range(3)]


def roll_up(assembly, pose=None, absent=(), places=None):
    """Mass, range and centre of mass of each group and of the whole robot at a named pose (None is as drawn).

    places ({group: transform}) stands in for the pose, for a point along a motion. Centres are of the nominal masses.
    """
    figures = assembly.figures
    places = placement.at_pose(assembly.data, pose) if places is None else places
    found = weights(assembly, absent)
    out = {"pose": pose, **totals(found)}
    whole = []
    for group, weight in found.items():
        centre = {name: list(mx.apply(places[group], figures[name][1])) for name in weight.members}
        volume = {name: figures[name][0] for name in weight.members}
        middle = weighted_centre([(volume[name], centre[name]) for name in weight.members])
        at = weighted_centre([(mass[0], centre[name]) for name, mass in weight.per_solid(volume).items()]
                             + [(mass[0], middle) for mass in weight.extra.values()])
        out["groups"][group].update(centreMm=at, solids=len(weight.members))
        if at is not None:
            whole.append((weight.total[0], at))
    out["centreMm"] = weighted_centre(whole)
    return out


def square_to(vector, axis):
    """The squared distance of a vector from a line along the unit axis."""
    along = mx.dot(vector, axis)
    return mx.dot(vector, vector) - along * along


def spin(moments, transform, axis):
    """A solid's second moment of volume about the unit axis through its centre, after the transform turns it (mm^5)."""
    xx, yy, zz, xy, xz, yz = moments
    m = transform
    u = (m[0] * axis[0] + m[4] * axis[1] + m[8] * axis[2], m[1] * axis[0] + m[5] * axis[1] + m[9] * axis[2],
         m[2] * axis[0] + m[6] * axis[1] + m[10] * axis[2])      # the axis in the solid's drawn directions
    return (xx * u[0] * u[0] + yy * u[1] * u[1] + zz * u[2] * u[2]
            + 2 * (xy * u[0] * u[1] + xz * u[0] * u[2] + yz * u[1] * u[2]))


def placed_masses(weight, figures, move):
    """[(weight, point)] of one group's masses placed by move: each solid's share at its centre, and each extra mass at
    the centre of the group's volume."""
    centre = {name: mx.apply(move, figures[name][1]) for name in weight.members}
    volume = {name: figures[name][0] for name in weight.members}
    middle = weighted_centre([(volume[name], centre[name]) for name in weight.members])
    return [(mass, centre[name]) for name, mass in weight.per_solid(volume).items()] + [(mass, middle) for mass in weight.extra.values()]


def balance(assembly, groups, places, found=None):
    """Mass and first moment of the named groups together at places ({group: transform}), at each end of the range.

    Returns {"kg": (nominal, low, high), "momentKgMm": (vector, vector, vector), "unweighed"}: the first moment is the
    sum of each mass times its point, so it over the mass is the centre of mass at that end. found is weights(assembly)
    when the caller already has it.
    """
    figures, found = assembly.figures, weights(assembly) if found is None else found
    kg, moment, unweighed = [0.0, 0.0, 0.0], [ZERO, ZERO, ZERO], []
    for group in groups:
        if group not in found:
            continue
        for weight, point in placed_masses(found[group], figures, places[group]):
            for end in range(3):
                kg[end] += weight[end]
                moment[end] = mx.add(moment[end], mx.scale(point, weight[end]))
        unweighed += found[group].unweighed
    return {"kg": tuple(kg), "momentKgMm": tuple(tuple(vector) for vector in moment), "unweighed": sorted(unweighed)}


def inertia(assembly, groups, axis, point_mm, pose=None, places=None, found=None):
    """Moment of inertia of the named groups together about the line through point_mm along axis, in kg m^2.

    Each solid is taken as uniform: its mass over its volume times its second moments, moved to the line. Weight
    with no solid is a point at its group's centre of volume. At a named pose, or at places ({group: transform}).
    found is weights(assembly) when the caller already has it.
    Returns {"groups", "axis", "pointMm", "kgM2" (nominal), "rangeKgM2": [low, high], "unweighed"}.
    """
    for group in groups:
        if group not in assembly.data["groups"]:
            raise DesignError("", f'there is no group named "{group}"', f"Known groups: {', '.join(assembly.data['groups'])}")
    figures = assembly.figures
    places = placement.at_pose(assembly.data, pose) if places is None else places
    line, point, found = mx.unit(axis), tuple(point_mm), weights(assembly) if found is None else found
    parts, unweighed = [], []
    for group in groups:
        if group not in found:
            continue
        weight, move = found[group], places[group]
        centre = {name: mx.apply(move, figures[name][1]) for name in weight.members}
        volume = {name: figures[name][0] for name in weight.members}
        for name, mass in weight.per_solid(volume).items():
            reach = spin(figures[name][2], move, line) / volume[name] + square_to(mx.sub(centre[name], point), line)
            parts.append(tuple(end * reach for end in mass))
        middle = weighted_centre([(volume[name], centre[name]) for name in weight.members])
        parts += [tuple(end * square_to(mx.sub(middle, point), line) for end in mass) for mass in weight.extra.values()]
        unweighed += weight.unweighed
    nominal, low, high = add(*parts)
    return {"groups": list(groups), "axis": list(line), "pointMm": list(point), "kgM2": nominal * KG_MM2,
            "rangeKgM2": [low * KG_MM2, high * KG_MM2], "unweighed": sorted(unweighed)}
