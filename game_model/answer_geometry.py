"""The answers' field.geometry: a season's field geometry (geometry.py), each item naming its row the way every other
answer names one (term, group, part_of and copies: answer_values.ref), never by id, with its alliance, copy, kind and
numbers in the field frame (metres, degrees). Where an item came from (its CAD parts, the Sources it cites, its note)
is in its trace. A season with no field files answers {"not_stated": NO_GEOMETRY}."""

from .answer_values import canon, ordered, ref, value
from .field import Thing, Zone
from .geometry import NO_GEOMETRY, UNITS, GeometryError, label, season_geometry
from .geometry_types import FieldGeometry, GeometryItem, GeometryKind, PlanPiece
from .season import Season


def _pieces(pieces: tuple[PlanPiece, ...]) -> list[dict]:
    out = [{"plan": [list(c) for c in p.plan], "band": list(p.band), **({"rough": True} if p.rough else {})}
           for p in pieces]
    return sorted(out, key=canon)


def item_entry(season: Season, item: GeometryItem) -> dict:
    """One item as the answers write it. A row the season does not have is refused: `geometry` names it."""
    row = season.rows.get(item.of)
    if not isinstance(row, (Thing, Zone)):
        raise GeometryError(f"the field geometry's item {label(item.of, item.alliance, item.copy)} names no Thing or "
                            f"Zone of the season; run `geometry` on the season")
    out = {"of": ref(row), "alliance": value(item.alliance), "copy": item.copy, "kind": item.kind.name}
    if item.configurations:
        out["configurations"] = {c.name: {"pieces": _pieces(c.pieces)} for c in item.configurations}
    elif item.kind is GeometryKind.SHAPE:
        out["pieces"] = _pieces(item.pieces)
    if item.kind in (GeometryKind.POINT, GeometryKind.POSE):
        out["at"] = list(item.at)
    if item.kind is GeometryKind.POSE:
        out.update(heading=item.heading, pitch=item.pitch)
    if item.kind is GeometryKind.OPENING:
        out.update(outline=[list(c) for c in item.outline], through=list(item.through))
    keys = sorted(season.rows[s].key for s in item.source.cited if s in season.rows and hasattr(season.rows[s], "key"))
    out["trace"] = {"rows": [row.id], "labels": [row.label], "sources": keys, "cad_parts": list(item.source.cad_parts),
                    **({"note": item.note} if item.note else {})}
    return out


def geometry_answer(season: Season, geometry: FieldGeometry | None = None) -> dict:
    """field.geometry: the units, the field's boundary and every item, in content order; not stated when the season
    has no field files. `geometry` is the season's own (season_geometry) unless given."""
    geometry = season_geometry(season) if geometry is None else geometry
    if geometry is None:
        return {"not_stated": NO_GEOMETRY}
    return {"units": dict(UNITS), "boundary": [list(c) for c in geometry.boundary],
            "items": ordered(item_entry(season, i) for i in geometry.items)}
