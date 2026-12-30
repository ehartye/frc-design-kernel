"""Per-group mass summary primitives shared between the builder manifest and measure layer.

Standard library plus source.sourced and errors (no CAD kernel, no motion, no measure imports).
"""
from dataclasses import dataclass

from ..errors import DesignError
from ..source.sourced import span

ZERO = (0.0, 0.0, 0.0)


def add(*weights):
    """The sum of (nominal, low, high) weights, end by end."""
    return tuple(sum(weight[i] for weight in weights) for i in range(3)) if weights else ZERO


def present_names(assembly, absent=()):
    """Sorted solid names present in assembly, refusing any unknown absent solid."""
    for name in absent:
        if name not in assembly.solids:
            raise DesignError(
                "",
                f'the absent solid "{name}" is not in the design',
                f"Known solids: {', '.join(sorted(assembly.solids))}",
            )
    excluded = set(absent)
    return tuple(sorted(name for name in assembly.solids if name not in excluded))


@dataclass(frozen=True)
class Weight:
    """What one robot group weighs, and how the weight is spread over it. Each weight is (nominal, low, high)."""

    members: list           # its robot solids present, in source order
    solids: dict            # {solid: weight} of the solids that carry their own
    lump: tuple | None      # the group's one lump figure, spread over its solids by volume
    extra: dict             # {extra mass name: weight}, a point at the centre of the group's volume
    unweighed: list         # members that no figure covers

    @property
    def total(self):
        return add(*self.solids.values(), *([self.lump] if self.lump else []), *self.extra.values())

    def row(self):
        nominal, low, high = self.total
        return {
            "massKg": nominal,
            "rangeKg": [low, high],
            "from": "group massKg" if self.lump else "solids",
            "extra": list(self.extra),
        }

    def per_solid(self, volume):
        """{solid: weight} with a lump shared out by volume ({solid: mm3})."""
        if self.lump is None:
            return dict(self.solids)
        whole = sum(volume[name] for name in self.members)
        return {name: tuple(end * volume[name] / whole for end in self.lump) for name in self.members}


def weights(assembly, absent=()):
    """{group: Weight} for every group with a robot solid present, in source order."""
    present = set(present_names(assembly, absent))
    extra = {}
    for entry in assembly.data["extraMass"]:
        extra.setdefault(entry["group"], {})[entry["name"]] = span(entry["massKg"])
    found = {}
    for group, entry in assembly.data["groups"].items():
        members = [
            name for name, solid in assembly.solids.items()
            if solid.group == group and not solid.fixture and name in present
        ]
        if not members:
            continue
        own = {
            name: (assembly.solids[name].mass_kg, *assembly.solids[name].mass_range_kg)
            for name in members if assembly.solids[name].mass_kg is not None
        }
        lump = span(entry["massKg"]) if "massKg" in entry else None
        found[group] = Weight(
            members, own, lump, extra.get(group, {}),
            [] if lump else [name for name in members if name not in own],
        )
    return found


def totals(found):
    """{"totalKg", "rangeKg", "groups", "unweighed"} of {group: Weight}: robot mass for manifest and roll-up."""
    nominal, low, high = add(*(weight.total for weight in found.values()))
    return {
        "totalKg": nominal,
        "rangeKg": [low, high],
        "groups": {group: weight.row() for group, weight in found.items()},
        "unweighed": sorted(name for weight in found.values() for name in weight.unweighed),
    }
