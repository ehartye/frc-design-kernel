"""The answers' field.geometry: a season's field geometry (geometry.py), each item naming its row the way every other
answer names one (term, group, part_of and copies: answer_values.ref), never by id, with the sizes the season states
for that row (`stated`), so two unnamed parts of one whole are told apart by what the manual says of each; then its
alliance, copy, kind and numbers in the field frame (metres, degrees; a top of null is none). Where an item came from
(its CAD parts, the Sources it cites, its note) is in its trace, and the CAD file is named once (`cad`).

A season with no field files answers {"not_stated": NO_GEOMETRY}; one whose files cannot be read, or whose items name
rows it does not have, answers not stated with the reason, and `geometry` reports it: the rest of the answers, and
`check`, never stop for it."""

import math

from .answer_values import band, canon, naming, ordered, ref, value
from .geometry import NO_GEOMETRY, UNITS, GeometryError, label, placeable, season_geometry
from .geometry_types import CadFile, FieldGeometry, GeometryItem, GeometryKind, PlanPiece
from .needed import reading
from .scoring import unwrap
from .season import Season
from .sizes import Dimension


def _number(v: float) -> float | None:
    return None if math.isinf(v) else v


def _pieces(pieces: tuple[PlanPiece, ...]) -> list[dict]:
    out = [{"plan": [list(c) for c in p.plan], "band": [_number(z) for z in p.band],
            **({"rough": True} if p.rough else {})} for p in pieces]
    return sorted(out, key=canon)


def stated(season: Season) -> dict[int, list]:
    """For each row, the sizes the season states of it (its own Dimensions): measure, band and reference."""
    out: dict[int, list] = {}
    for d in season.of_type(Dimension):
        out.setdefault(id(unwrap(d.of)), []).append(
            {"measure": d.measure.name, "value": band(d.value), "reference": value(d.reference)})
    return {k: ordered(v) for k, v in out.items()}


def name(season: Season, item: GeometryItem, sizes: dict[int, list]) -> dict:
    """What tells an entry apart from the others: its row's reference and stated sizes, its alliance, copy and kind."""
    row = season.rows[item.of]
    return {"of": ref(row), "stated": sizes.get(id(row), []), "alliance": value(item.alliance), "copy": item.copy,
            "kind": item.kind.name}


def item_entry(season: Season, item: GeometryItem, sizes: dict[int, list]) -> dict:
    """One item as the answers write it."""
    row = season.rows[item.of]
    out = name(season, item, sizes)
    if item.configurations:
        out["configurations"] = {c.name: {"pieces": _pieces(c.pieces),
                                          **({"trace": {"note": c.note}} if c.note else {})}
                                 for c in item.configurations}
    elif item.kind is GeometryKind.SHAPE:
        out["pieces"] = _pieces(item.pieces)
    if item.kind in (GeometryKind.POINT, GeometryKind.POSE):
        out["at"] = list(item.at)
    if item.kind is GeometryKind.POSE:
        out.update(heading=item.heading, pitch=item.pitch)
    if item.kind is GeometryKind.OPENING:
        out.update(outline=[[x, y, _number(z)] for x, y, z in item.outline], through=list(item.through))
    keys = sorted(season.rows[s].key for s in item.source.cited if s in season.rows and hasattr(season.rows[s], "key"))
    out["trace"] = {"rows": [row.id], "labels": [row.label], "sources": keys, "cad_parts": list(item.source.cad_parts),
                    **({"note": item.note} if item.note else {})}
    return out


def misfit(season: Season, geometry: FieldGeometry) -> str | None:
    """Why the geometry cannot be answered for this season (an item names a row it lacks, or one that is no field
    thing or zone), or None when every item's row is there."""
    for item in geometry.items:
        why = placeable(season.rows.get(item.of))
        if why:
            return f"its item {label(item.of, item.alliance, item.copy)} names {item.of}, which {why}"
    return None


def coinciding(season: Season, geometry: FieldGeometry) -> list[tuple[list[str], str]]:
    """Entries of different rows that the answers would name alike (the same reference, stated sizes, alliance, copy
    and kind): (the rows' ids, the shared alliance, copy and kind in words)."""
    sizes, groups = stated(season), {}
    with reading(season), naming(season):
        for item in geometry.items:
            groups.setdefault(canon(name(season, item, sizes)), []).append(item)
    return [(sorted({i.of for i in items}), f"{items[0].kind.name}, {label('', items[0].alliance, items[0].copy)[1:]}")
            for items in groups.values() if len({i.of for i in items}) > 1]


def _cad(cad: object) -> dict:
    return {"url": cad.url, "file": cad.file, "sha256": cad.sha256} if isinstance(cad, CadFile) else value(cad)


def geometry_answer(season: Season, geometry: FieldGeometry | None = None) -> dict:
    """field.geometry: the units, the CAD file, the field's boundary and every item, in content order; not stated
    when the season has no field files, or when they cannot be read or do not fit it (with the reason). `geometry`
    is the season's own (season_geometry) unless given."""
    if geometry is None:
        try:
            geometry = season_geometry(season)
        except GeometryError as e:
            return {"not_stated": f"the field geometry cannot be read ({e}); `geometry` reports it"}
    if geometry is None:
        return {"not_stated": NO_GEOMETRY}
    why = misfit(season, geometry)
    if why:
        return {"not_stated": f"the field geometry does not fit the season: {why}; `geometry` reports it"}
    sizes = stated(season)
    return {"units": dict(UNITS), "cad": _cad(geometry.cad), "boundary": [list(c) for c in geometry.boundary],
            "items": ordered(item_entry(season, i, sizes) for i in geometry.items)}
