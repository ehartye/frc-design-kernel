"""The checks of a season's field geometry against the season (`python -m game_model geometry`):

- keys: every item, reason, landmark, listing and citation names a row of the right type that the season has; an
  item's alliance fits its row (a shared row's copy has none, an alliance's row's copy has one); no setting is
  named by a row id;
- coverage: every FIXED_STRUCTURE and MOVING_STRUCTURE Thing and every Zone has an item or a reason, not both;
- locations: every Location row that states a coordinate agrees with its item, within 25.4 mm and 2 degrees;
- identity: the record is for this season (the answers' identity: its year and its manuals' sha256);
- skipped: every item the extraction read as empty is authored;
- sizes: geometry_sizes.py;
- orientation: the geometry matches its landmarks (an asymmetric reference) within 25.4 mm and 2 degrees, and the
  same geometry turned half way round does not, so a transform that swaps the alliances fails.

check_geometry(season, geometry) runs them all and returns each check's findings and every problem."""

import math

from .base import Document, Source
from .answer_geometry import coinciding
from .field import Game, Thing, Zone
from .geometry import all_pieces, centre, half_turn, label, placeable
from .geometry_sizes import TOLERANCE_M, sizes, value_name
from .geometry_types import FieldGeometry, GeometryItem, GeometryKind
from .problem import Problem
from .quantities import Angle, Length
from .season import Season
from .sizes import Dimension, Location
from .vocab import Belonging, Blank, ThingKind, Unbounded
from .vocab_docs import DocKind

ANGLE_DEG = 2.0
"""How far a heading may differ from the stated one: 2 degrees."""
COVERED = (ThingKind.FIXED_STRUCTURE, ThingKind.MOVING_STRUCTURE)


def _row(season: Season, ident: str, kind: tuple, where: str, problems: list) -> object | None:
    row = season.rows.get(ident)
    if row is None or not isinstance(row, kind):
        what = " or ".join(k.__name__ for k in kind)
        problems.append(Problem("keys", ident, f"{where} names it, but the season has no {what} with that id"))
        return None
    return row


def _open_top(item: GeometryItem) -> bool:
    """Whether an item's top is null (infinite here): a piece's band, or an opening's upper corners."""
    return any(math.isinf(p.band[1]) for p in all_pieces(item)) or any(math.isinf(c[2]) for c in item.outline)


def tops(season: Season, geometry: FieldGeometry) -> list[Problem]:
    """A null top only where the season leaves a zone's top UNBOUNDED or NOT_STATED, and always where it is
    UNBOUNDED: so no top is a stand-in number, and none the season states is left out."""
    problems = []
    for item in geometry.items:
        row, open_ = season.rows.get(item.of), _open_top(item)
        what = label(item.of, item.alliance, item.copy)
        if isinstance(row, Thing) and open_:
            problems.append(Problem("keys", item.of, f"{what} has a null top, but a thing always has a top: draw it"))
        if not isinstance(row, Zone) or item.kind not in (GeometryKind.SHAPE, GeometryKind.OPENING):
            continue
        unbounded, unstated = row.top is Unbounded.UNBOUNDED, row.top is Blank.NOT_STATED
        if open_ and not (unbounded or unstated):
            problems.append(Problem("keys", item.of, f"{what} has a null top, but the season states the zone's top "
                                                     f"({value_name(row.top)}): draw it"))
        if unbounded and not open_:
            problems.append(Problem("keys", item.of, f"{what} stops at a height, but the season gives the zone no top "
                                                     f"(UNBOUNDED): write its top null, not a stand-in number"))
    return problems


def keys(season: Season, geometry: FieldGeometry) -> dict:
    """Every key names a row of the right type the season has; alliances fit; no setting is named by a row id."""
    problems: list[Problem] = []
    keyed = [("an item", i) for i in geometry.items] + [("a landmark", m) for m in geometry.landmarks]
    keyed += [("a numbered copy", n) for n in geometry.numbered]
    for what, entry in keyed:
        row = season.rows.get(entry.of)
        where = f"{what} ({label(entry.of, entry.alliance, entry.copy)})"
        why = "the season has no row with that id" if row is None else placeable(row)
        if why:
            problems.append(Problem("keys", entry.of, f"{where} names it, but {why}"))
            continue
        shared = row.belongs is Belonging.SHARED
        if shared != (entry.alliance is Blank.NOT_APPLICABLE):
            whose = "have no alliance" if shared else "each have an alliance"
            problems.append(Problem("keys", entry.of, f"{where}: the row belongs {row.belongs.name}, so its copies "
                                                      f"{whose}"))
    for item in geometry.items:
        for c in item.configurations:
            if c.name in season.rows:
                problems.append(Problem("keys", item.of, f"the setting of {label(item.of, item.alliance, item.copy)}"
                                                         f" is named by the row id {c.name}; name it in words"))
    for r in geometry.reasons:
        _row(season, r.of, (Thing, Zone), "a reason", problems)
    cited = [(s, "an item's source") for i in geometry.items for s in i.source.cited]
    cited += [(s, f"{name}'s citation") for name, entries in (("a landmark", geometry.landmarks),
                                                             ("a comparison", geometry.comparisons),
                                                             ("a numbered copy", geometry.numbered))
              for e in entries for s in e.cited]
    for ident, where in cited:
        _row(season, ident, (Source,), where, problems)
    for ident, where in ([(n.dimension, "nominal_differences") for n in geometry.nominal_differences]
                         + [(c.dimension, "comparisons") for c in geometry.comparisons]):
        _row(season, ident, (Dimension,), where, problems)
    named = [("numbered", n) for n in geometry.numbered]
    named += [(f"the comparison of {c.dimension}", k) for c in geometry.comparisons for k in c.items]
    for where, n in named:
        if geometry.item(n.of, n.alliance, n.copy) is None:
            problems.append(Problem("keys", n.of, f"{where} names {label(n.of, n.alliance, n.copy)}, which has no "
                                                  f"item"))
    problems += tops(season, geometry)
    if not problems:  # entries can be named only when every item's row is there
        problems += [Problem("keys", ", ".join(rows), f"these rows' items ({what}) are answered alike: the same "
                                                     f"reference and stated sizes; give the rows terms or roles, or "
                                                     f"state the sizes that tell them apart")
                     for rows, what in coinciding(season, geometry)]
    return {"items": len(geometry.items), "problems": problems}


def coverage(season: Season, geometry: FieldGeometry) -> dict:
    """Every fixed or moving structure and every zone has an item or a reason, and not both."""
    rows = [t for t in season.of_type(Thing) if t.kind in COVERED] + list(season.of_type(Zone))
    placed, reasoned = {i.of for i in geometry.items}, {r.of for r in geometry.reasons}
    problems = [Problem("coverage", r.id, f"{type(r).__name__.lower()} '{r.label}' has no item and no reason in "
                                          f"authored.json reasons") for r in rows
                if r.id not in placed and r.id not in reasoned]
    problems += [Problem("coverage", r, "has both an item and a reason; keep one") for r in sorted(placed & reasoned)]
    return {"rows": len(rows), "with_item": sum(r.id in placed for r in rows),
            "with_reason": sum(r.id in reasoned for r in rows), "problems": problems}


def _place(item: GeometryItem | None, at: tuple, heading: object, what: str) -> list[str]:
    """Why an item is not at a stated place (each stated coordinate, None where not stated) and heading."""
    if item is None:
        return [f"{what} has no item"]
    here = centre(item)
    off = math.sqrt(sum((here[k] - v) ** 2 for k, v in enumerate(at) if v is not None))
    found = [f"{what}: the item is {off * 1000:.0f} mm from the stated place, beyond {TOLERANCE_M * 1000:g} mm"] \
        if off > TOLERANCE_M else []
    if heading is not None:
        if isinstance(item.heading, Blank):
            found.append(f"{what}: a heading is stated, but the item is a {item.kind.name} with none")
        elif abs((item.heading - heading + 180) % 360 - 180) > ANGLE_DEG:
            found.append(f"{what}: the item faces {item.heading:g} deg, the stated heading is {heading:g} deg; "
                         f"beyond {ANGLE_DEG:g} deg")
    return found


def locations(season: Season, geometry: FieldGeometry) -> dict:
    """Every Location row that states a coordinate agrees with its item."""
    problems, compared = [], 0
    for loc in season.of_type(Location):
        at = tuple(float(v.si) if isinstance(v, Length) else None for v in (loc.x, loc.y, loc.z))
        heading = float(loc.heading.si) if isinstance(loc.heading, Angle) else None
        if at == (None, None, None) and heading is None:
            continue
        compared += 1
        item = geometry.item(loc.of.id, loc.alliance, loc.copy)
        what = f"Location {loc.id} ({label(loc.of.id, loc.alliance, loc.copy)})"
        problems += [Problem("locations", loc.id, p) for p in _place(item, at, heading, what)]
    return {"compared": compared, "problems": problems}


def season_identity(season: Season) -> dict:
    """The season's identity as the answers give it, without its installed name: its year and its manuals' sha256."""
    games = season.of_type(Game)
    return {"year": games[0].year if games else None,
            "manuals": sorted(d.sha256 for d in season.of_type(Document)
                              if d.kind is DocKind.MANUAL and isinstance(d.sha256, str))}


def identity(season: Season, geometry: FieldGeometry) -> dict:
    """The record is for this season: the same year and the same manuals."""
    own, theirs = season_identity(season), {"year": geometry.year, "manuals": list(geometry.manuals)}
    problems = [] if own == theirs else [Problem("identity", "authored.json", f"the record is for {theirs}, the "
                                                                               f"season is {own}")]
    return {"geometry": theirs, "season": own, "problems": problems}


def skipped(season: Season, geometry: FieldGeometry) -> dict:
    """Every map item, or setting, the extraction read as empty is authored instead (Decision 8)."""
    problems = []
    for s in geometry.to_author:
        item = geometry.item(s.of, s.alliance, s.copy)
        lost = item is None or (s.configuration and s.configuration not in {c.name for c in item.configurations})
        if lost:
            what = label(s.of, s.alliance, s.copy) + (f" setting {s.configuration}" if s.configuration else "")
            problems.append(Problem("skipped", s.of, f"{what} was read as empty ({s.reason}); author it in "
                                                     f"authored.json items"))
    return {"to_author": len(geometry.to_author), "parts": len(geometry.skipped_parts), "problems": problems}


def _landmark_misses(geometry: FieldGeometry) -> list[str]:
    out = []
    for m in geometry.landmarks:
        at = tuple(m.at) + ((None,) if len(m.at) == 2 else ())
        heading = None if isinstance(m.heading, Blank) else m.heading
        out += _place(geometry.item(m.of, m.alliance, m.copy), at, heading,
                      f"landmark {label(m.of, m.alliance, m.copy)}")
    return out


def orientation(season: Season, geometry: FieldGeometry) -> dict:
    """The geometry matches its landmarks, and the geometry turned half way round does not."""
    misses, turned = _landmark_misses(geometry), _landmark_misses(half_turn(geometry))
    problems = [Problem("orientation", "landmarks", p) for p in misses]
    if not geometry.landmarks:
        problems.append(Problem("orientation", "landmarks", "authored.json names no landmarks: give the asymmetric "
                                                            "reference (an official table of target positions, or a "
                                                            "landmark the drawings state)"))
    elif not turned:
        problems.append(Problem("orientation", "landmarks", "the landmarks also match the geometry after a half turn "
                                                            "about the field centre, so they cannot catch swapped "
                                                            "alliances: give an asymmetric reference"))
    return {"landmarks": len(geometry.landmarks), "half_turn_fails": bool(turned), "problems": problems}


CHECKS = {"keys": keys, "coverage": coverage, "locations": locations, "identity": identity, "skipped": skipped,
          "sizes": sizes, "orientation": orientation}


def check_geometry(season: Season, geometry: FieldGeometry) -> dict:
    """Every check of a season's geometry: {"passed", "checks": {name: findings with "problems"}, "problems"}."""
    found = {name: check(season, geometry) for name, check in CHECKS.items()}
    problems = [p for f in found.values() for p in f["problems"]]
    return {"passed": not problems, "checks": found, "problems": problems}
