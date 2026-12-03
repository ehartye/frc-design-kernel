"""A season's field geometry, read: its field folder's extracted.json (the CAD extraction's output, schema
frc-design-kernel/field-geometry@1) and authored.json (what CAD cannot give, schema game_model/field-authored@1), read
together into one FieldGeometry (geometry_types.py). No merged file is written. The form is in DESIGN.md ("Field
geometry"); `geometry` (geometry_checks.py) checks a record against its season.

    read_geometry(folder) -> FieldGeometry, or None when the folder holds neither file
    season_geometry(season) -> the geometry of a season's own field folder (Season.field), or None
    half_turn(geometry) -> the geometry turned half way round about the field centre: the orientation check's control

Every key is checked and an unknown one refused, naming the file and the place, so a misspelt key never passes unseen.
"""

import json
import math
from dataclasses import replace

from .field import FIELD_SIDE, ROBOT_SIDE, Thing, Zone
from .geometry_types import (CadFile, Configuration, FieldGeometry, GeometryItem, GeometryKind, ItemKey, ItemSource,
                             Landmark, NoItem, NominalDifference, NumberedCopy, PlanPiece, SizeComparison, SkippedItem)
from .typecheck import FieldError
from .vocab import Alliance, Blank, ThingKind

EXTRACTED, AUTHORED = "extracted.json", "authored.json"
EXTRACTED_SCHEMA = "frc-design-kernel/field-geometry@1"
AUTHORED_SCHEMA = "game_model/field-authored@1"
UNITS = {"length": "m", "angle": "deg"}
NO_GEOMETRY = "no field geometry for this season yet"
NOMINAL_REASON = "the manual calls its dimensions nominal and defers to the official drawings"
ALLIANCES = {"blue": Alliance.BLUE, "red": Alliance.RED, "none": Blank.NOT_APPLICABLE}
BEND_M = 1e-4
"""How far a corner may sit on the wrong side of the line through its neighbours (0.1 mm) and still count as on it:
outlines are rounded to 0.01 mm, so three corners in a line may bend a little either way."""
PLANE_M = 5e-4
"""How far an opening's corner may sit off the plane of the others (0.5 mm)."""


class GeometryError(ValueError):
    """A season's field files cannot be read: a file is missing or malformed. The message names the file and place."""


def read_geometry(folder: object) -> FieldGeometry | None:
    """The field geometry in a folder (a path, or an installed season's data folder): extracted.json and
    authored.json read together. None when the folder is None, missing or holds neither file; refused when it holds
    only one, or either is malformed."""
    if folder is None:
        return None
    files = {name: folder.joinpath(name) for name in (EXTRACTED, AUTHORED)}
    have = [name for name, f in files.items() if f.is_file()]
    if not have:
        return None
    if len(have) == 1:
        lost = EXTRACTED if have == [AUTHORED] else AUTHORED
        raise GeometryError(f"{folder}: holds {have[0]} but not {lost}; a season's field geometry is both files")
    return combine(extracted(_load(files[EXTRACTED], EXTRACTED)), authored(_load(files[AUTHORED], AUTHORED)))


def season_geometry(season: object) -> FieldGeometry | None:
    """The geometry in a season's own field folder (Season.field: an installed season's, or the folder beside its
    file), or None when it has none."""
    return read_geometry(getattr(season, "field", None))


def _load(path: object, name: str) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise GeometryError(f"{name} line {e.lineno}: not valid JSON ({e.msg})") from None
    except (OSError, UnicodeDecodeError) as e:
        raise GeometryError(f"{name}: cannot be read ({type(e).__name__}: {e})") from None


def _keys(value: object, where: str, required: tuple, optional: tuple = ()) -> dict:
    if not isinstance(value, dict):
        raise GeometryError(f"{where}: is not an object")
    missing = [k for k in required if k not in value]
    if missing:
        raise GeometryError(f'{where}: has no "{missing[0]}"')
    unknown = sorted(set(value) - set(required) - set(optional))
    if unknown:
        raise GeometryError(f'{where}: has the unknown key "{unknown[0]}" (known: {", ".join((*required, *optional))})')
    return value


def _number(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise GeometryError(f"{where}: is {json.dumps(value)}, not a number")
    return float(value) + 0.0


def _numbers(value: object, where: str, counts: tuple = ()) -> tuple[float, ...]:
    if not isinstance(value, list) or (counts and len(value) not in counts):
        raise GeometryError(f"{where}: is not a list of {' or '.join(map(str, counts)) or 'some'} numbers")
    return tuple(_number(v, f"{where}[{i}]") for i, v in enumerate(value))


def _text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise GeometryError(f"{where}: is not a text")
    return value


def _texts(value: object, where: str, least: int = 0) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) < least:
        raise GeometryError(f"{where}: is not a list of {'at least one ' if least else ''}text")
    return tuple(_text(v, f"{where}[{i}]") for i, v in enumerate(value))


def _key(value: dict, where: str) -> tuple:
    """(of, alliance, copy) of an entry: a row id, blue, red or none, and a whole number from 1."""
    if value["alliance"] not in ALLIANCES:
        raise GeometryError(f"{where}.alliance: is {json.dumps(value['alliance'])}; use blue, red or none")
    copy = value["copy"]
    if isinstance(copy, bool) or not isinstance(copy, int) or copy < 1:
        raise GeometryError(f"{where}.copy: is {json.dumps(copy)}; give a whole number, 1 or more")
    return _text(value["of"], f"{where}.of"), ALLIANCES[value["alliance"]], copy


def label(of: str, alliance: object, copy: int) -> str:
    """A key in words: 'thing.bin blue 1'."""
    return f"{of} {alliance.name.lower() if isinstance(alliance, Alliance) else 'none'} {copy}"


def _turn(a: tuple, b: tuple, c: tuple) -> float:
    return (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])


def _area(plan: tuple) -> float:
    n = len(plan)
    return sum(plan[i][0] * plan[(i + 1) % n][1] - plan[(i + 1) % n][0] * plan[i][1] for i in range(n)) / 2


def convex(plan: tuple) -> bool:
    """Whether an outline (corners in turning order) is convex: no corner bends the other way by more than BEND_M,
    and it turns once round, not twice (a star's corners all bend one way too)."""
    n, area = len(plan), _area(plan)
    if abs(area) < 1e-12:
        return False
    turning = 0.0
    for i in range(n):
        a, b, c = plan[i - 1], plan[i], plan[(i + 1) % n]
        span = math.dist(a, c)
        if _turn(a, b, c) * math.copysign(1, area) < 0 and span and abs(_turn(a, b, c)) / span > BEND_M:
            return False
        if b != a and c != b:
            turning += math.remainder(math.atan2(c[1] - b[1], c[0] - b[0]) - math.atan2(b[1] - a[1], b[0] - a[0]),
                                      math.tau)
    return abs(abs(turning) - math.tau) < 1e-6


def simple(plan: tuple) -> bool:
    """Whether an outline encloses an area and no two of its sides cross (it may be concave)."""
    n = len(plan)
    if abs(_area(plan)) < 1e-12:
        return False

    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            p, q, r, t = plan[i], plan[(i + 1) % n], plan[j], plan[(j + 1) % n]
            if side(p, q, r) * side(p, q, t) < 0 and side(r, t, p) * side(r, t, q) < 0:
                return False
    return True


def _heading(value: object, where: str) -> float:
    """A heading an author writes: degrees in (-180, 180], so one direction has one number."""
    heading = _number(value, where)
    if not -180 < heading <= 180:
        raise GeometryError(f"{where}: is {heading:g}; write headings in (-180, 180] degrees (270 is -90, -180 is 180)")
    return heading


def _plan(value: object, where: str) -> tuple:
    if not isinstance(value, list) or len(value) < 3:
        raise GeometryError(f"{where}: is not a list of at least 3 corners")
    corners = tuple(_numbers(c, f"{where}[{i}]", (2,)) for i, c in enumerate(value))
    return corners


def _pieces(value: object, where: str) -> tuple[PlanPiece, ...]:
    if not isinstance(value, list) or not value:
        raise GeometryError(f"{where}: is not a list of pieces")
    out = []
    for i, p in enumerate(value):
        at = f"{where}[{i}]"
        _keys(p, at, ("plan", "band"), ("rough",))
        plan = _plan(p["plan"], f"{at}.plan")
        top = p["band"][1] if isinstance(p["band"], list) and len(p["band"]) == 2 else 0
        band = _numbers(p["band"][:1] if top is None else p["band"], f"{at}.band", (1,) if top is None else (2,))
        band = band + (math.inf,) if top is None else band
        if not convex(plan):
            raise GeometryError(f"{at}.plan: is not convex (or encloses no area); split it into convex pieces")
        if band[0] >= band[1]:
            raise GeometryError(f"{at}.band: runs from {band[0]} to {band[1]}; give [bottom, top], bottom first (a "
                                f"top of null for none)")
        if p.get("rough", False) not in (True, False):
            raise GeometryError(f"{at}.rough: is not true or false")
        out.append(PlanPiece(plan=plan, band=band, rough=p.get("rough", False)))
    return tuple(out)


def _source(value: object, where: str, authored_file: bool) -> ItemSource:
    if authored_file:
        _keys(value, where, ("cited",))
        return ItemSource(cited=_texts(value["cited"], f"{where}.cited", 1))
    _keys(value, where, ("cadParts",), ("skippedParts",))
    return ItemSource(cad_parts=_texts(value["cadParts"], f"{where}.cadParts", 1),
                      skipped_parts=_texts(value.get("skippedParts", []), f"{where}.skippedParts"))


def _configurations(value: object, where: str, authored_file: bool) -> tuple[Configuration, ...]:
    if not isinstance(value, dict) or not value:
        raise GeometryError(f"{where}: names no configuration")
    out = []
    for name in sorted(value):
        at = f"{where}.{name}"
        _keys(value[name], at, ("source", "pieces"), ("note",) if authored_file else ())
        note = _text(value[name]["note"], f"{at}.note") if "note" in value[name] else ""
        out.append(Configuration(name=_text(name, where), pieces=_pieces(value[name]["pieces"], f"{at}.pieces"),
                                 source=_source(value[name]["source"], f"{at}.source", authored_file), note=note))
    return tuple(out)


KIND_KEYS = {"shape": (), "point": ("at",), "pose": ("at", "heading", "pitch"), "opening": ("outline", "through")}


def _corner(value: object, where: str) -> tuple:
    """An opening's corner [x, y, z]; z may be null, for an upper corner of an unbounded plane (infinite here)."""
    if isinstance(value, list) and len(value) == 3 and value[2] is None:
        return _numbers(value[:2], where, (2,)) + (math.inf,)
    return _numbers(value, where, (3,))


def _opening(value: dict, where: str) -> dict:
    outline = tuple(_corner(c, f"{where}.outline[{i}]") for i, c in enumerate(value["outline"])) \
        if isinstance(value["outline"], list) and len(value["outline"]) >= 3 else None
    if outline is None:
        raise GeometryError(f"{where}.outline: is not a list of at least 3 corners [x, y, z]")
    if all(math.isinf(c[2]) for c in outline):
        raise GeometryError(f"{where}.outline: every corner's height is null; an unbounded plane has its lower "
                            f"corners' heights")
    through = _numbers(value["through"], f"{where}.through", (3,))
    normal = plane_normal(outline)
    size = math.sqrt(sum(v * v for v in through))
    if normal is None:
        raise GeometryError(f"{where}.outline: its corners lie in a line; an opening encloses an area")
    a, flat = _finite(outline)[0], _finite(outline)
    if any(abs(sum((p[k] - a[k]) * normal[k] for k in range(3))) > PLANE_M for p in flat):
        raise GeometryError(f"{where}.outline: its corners are not in one plane (a plane with null heights stands "
                            f"upright)")
    if size == 0 or abs(sum(n * t for n, t in zip(normal, through))) / size < 0.1:
        raise GeometryError(f"{where}.through: lies in (or nearly in) the opening's plane; give the direction pieces "
                            f"pass through it")
    return {"outline": outline, "through": tuple(v / size + 0.0 for v in through)}


def _finite(outline: tuple) -> tuple:
    """An outline with each unbounded corner (z infinite) put 1 m above the highest bounded one: the same plane, if
    it stands upright, in numbers that can be worked with."""
    top = max((c[2] for c in outline if not math.isinf(c[2])), default=0.0) + 1.0
    return tuple((c[0], c[1], top) if math.isinf(c[2]) else c for c in outline)


def plane_normal(outline: tuple) -> tuple | None:
    """The unit normal of an outline's plane (Newell's method), or None when its corners lie in a line."""
    outline = _finite(outline)
    n = [0.0, 0.0, 0.0]
    for p, q in zip(outline, outline[1:] + outline[:1]):
        n[0] += (p[1] - q[1]) * (p[2] + q[2])
        n[1] += (p[2] - q[2]) * (p[0] + q[0])
        n[2] += (p[0] - q[0]) * (p[1] + q[1])
    size = math.sqrt(sum(v * v for v in n))
    return None if size < 1e-9 else tuple(v / size for v in n)


def _item(value: object, where: str, authored_file: bool) -> tuple[GeometryItem, str]:
    """One item of either file, and where it is."""
    kinds = ("shape", "point", "pose", "opening") if authored_file else ("shape", "point", "pose")
    if not isinstance(value, dict) or value.get("kind") not in kinds:
        raise GeometryError(f"{where}.kind: is {json.dumps(value.get('kind') if isinstance(value, dict) else None)}"
                            f"; use one of {', '.join(kinds)}")
    kind = value["kind"]
    shaped = kind == "shape" and "configurations" in value
    required = ("of", "alliance", "copy", "kind", *(() if shaped else ("source",)), *KIND_KEYS[kind],
                *(("configurations",) if shaped else ("pieces",) if kind == "shape" else ()))
    _keys(value, where, required, ("note",))
    of, alliance, copy = _key(value, where)
    found = {"of": of, "alliance": alliance, "copy": copy, "kind": GeometryKind[kind.upper()]}
    if "note" in value:
        found["note"] = _text(value["note"], f"{where}.note")
    if shaped:
        found["configurations"] = _configurations(value["configurations"], f"{where}.configurations", authored_file)
        found["source"] = _merged_source(found["configurations"])
    else:
        found["source"] = _source(value["source"], f"{where}.source", authored_file)
    if kind == "shape" and not shaped:
        found["pieces"] = _pieces(value["pieces"], f"{where}.pieces")
    elif kind in ("point", "pose"):
        found["at"] = _numbers(value["at"], f"{where}.at", (3,))
        if kind == "pose":
            found.update(heading=(_heading if authored_file else _number)(value["heading"], f"{where}.heading"),
                         pitch=_number(value["pitch"], f"{where}.pitch"))
    elif kind == "opening":
        found.update(_opening(value, where))
    try:
        return GeometryItem(**found), where
    except FieldError as e:
        raise GeometryError(f"{where}: {e}") from None


def _merged_source(configurations: tuple) -> ItemSource:
    return ItemSource(cad_parts=tuple(sorted({p for c in configurations for p in c.source.cad_parts})),
                      skipped_parts=tuple(sorted({p for c in configurations for p in c.source.skipped_parts})),
                      cited=tuple(sorted({s for c in configurations for s in c.source.cited})))


def _items(raw: object, where: str, authored_file: bool) -> list[tuple[GeometryItem, str]]:
    if not isinstance(raw, list):
        raise GeometryError(f"{where}: is not a list of items")
    return [_item(v, f"{where}[{i}]", authored_file) for i, v in enumerate(raw)]


def extracted(raw: object) -> dict:
    """The parts of extracted.json the geometry reads: its items (with where each is), the items and parts the
    extraction skipped, and the CAD file's hash."""
    _keys(raw, EXTRACTED, ("schema", "units", "items", "skipped"),
          ("map", "cad", "transform", "planToleranceMm", "unmappedParts"))
    if raw["schema"] != EXTRACTED_SCHEMA:
        raise GeometryError(f'{EXTRACTED} schema: is {json.dumps(raw["schema"])}; this reader reads '
                            f'"{EXTRACTED_SCHEMA}"')
    if raw["units"] != UNITS:
        raise GeometryError(f"{EXTRACTED} units: are {json.dumps(raw['units'])}; the record is in {json.dumps(UNITS)}")
    skipped = _keys(raw["skipped"], f"{EXTRACTED} skipped", ("parts", "items"))
    parts = []
    for i, p in enumerate(skipped["parts"] if isinstance(skipped["parts"], list) else [None]):
        at = f"{EXTRACTED} skipped.parts[{i}]"
        _keys(p, at, ("part", "reason"))
        parts.append(f"{_text(p['part'], f'{at}.part')}: {_text(p['reason'], f'{at}.reason')}")
    dropped = []
    for i, p in enumerate(skipped["items"] if isinstance(skipped["items"], list) else [None]):
        at = f"{EXTRACTED} skipped.items[{i}]"
        _keys(p, at, ("of", "alliance", "copy", "reason"), ("configuration",))
        of, alliance, copy = _key(p, at)
        dropped.append(SkippedItem(of=of, alliance=alliance, copy=copy, reason=_text(p["reason"], f"{at}.reason"),
                                   configuration=_text(p["configuration"], at) if "configuration" in p else ""))
    cad = raw.get("cad")
    if cad is not None:
        if not isinstance(cad, dict):
            raise GeometryError(f"{EXTRACTED} cad: is not an object")
        cad = CadFile(**{k: _text(cad.get(k), f"{EXTRACTED} cad.{k}") for k in ("url", "file", "sha256")})
    return {"items": _items(raw["items"], f"{EXTRACTED} items", False), "to_author": tuple(dropped),
            "skipped_parts": tuple(parts), "cad": Blank.NOT_STATED if cad is None else cad}


def _entries(raw: dict, name: str, make, required: tuple, optional: tuple = ()) -> tuple:
    """A list of authored entries, each with these keys, made by make(entry, where)."""
    value = raw.get(name, [])
    if not isinstance(value, list):
        raise GeometryError(f"{AUTHORED} {name}: is not a list")
    out = []
    for i, v in enumerate(value):
        at = f"{AUTHORED} {name}[{i}]"
        _keys(v, at, required, optional)
        try:
            out.append(make(v, at))
        except FieldError as e:
            raise GeometryError(f"{at}: {e}") from None
    return tuple(out)


def _landmark(v: dict, at: str) -> Landmark:
    of, alliance, copy = _key(v, at)
    heading = _heading(v["heading"], f"{at}.heading") if "heading" in v else Blank.NOT_APPLICABLE
    return Landmark(of=of, alliance=alliance, copy=copy, at=_numbers(v["at"], f"{at}.at", (2, 3)), heading=heading,
                    cited=_texts(v["cited"], f"{at}.cited", 1))


def _comparison(v: dict, at: str) -> SizeComparison:
    if "skip" in v:  # a Dimension left out, with the reason: nothing else to say
        others = sorted(set(v) - {"dimension", "skip", "cited"})
        if others:
            raise GeometryError(f'{at}: skips its Dimension, so "{others[0]}" would never be used; give only '
                                f'"dimension", "skip" and, optionally, "cited"')
        return SizeComparison(dimension=_text(v["dimension"], f"{at}.dimension"),
                              skip=_text(v["skip"], f"{at}.skip"), cited=_texts(v.get("cited", []), f"{at}.cited"))
    if "cited" not in v:
        raise GeometryError(f'{at}: has no "cited"')
    if v.get("along", "") not in ("", "x", "y"):
        raise GeometryError(f"{at}.along: is {json.dumps(v['along'])}; use x or y")
    tolerance = _number(v["tolerance"], f"{at}.tolerance") if "tolerance" in v else Blank.NOT_APPLICABLE
    if not isinstance(tolerance, Blank) and tolerance <= 0:
        raise GeometryError(f"{at}.tolerance: is {tolerance}; give a tolerance above 0, in metres")
    items = v.get("items", [])
    if not isinstance(items, list):
        raise GeometryError(f"{at}.items: is not a list of items")
    keys = tuple(ItemKey(**dict(zip(("of", "alliance", "copy"), _key(_keys(k, f"{at}.items[{i}]",
                                                                         ("of", "alliance", "copy")),
                                                                   f"{at}.items[{i}]"))))
                 for i, k in enumerate(items))
    pieces = v.get("pieces", [])
    if not isinstance(pieces, list) or not all(isinstance(n, int) and not isinstance(n, bool) and n >= 0
                                               for n in pieces):
        raise GeometryError(f"{at}.pieces: is not a list of piece numbers, counted from 0")
    return SizeComparison(dimension=_text(v["dimension"], f"{at}.dimension"), along=v.get("along", ""),
                          tolerance=tolerance, items=keys, pieces=tuple(pieces),
                          cited=_texts(v["cited"], f"{at}.cited", 1))


def authored(raw: object) -> dict:
    """The contents of authored.json, checked: identity, boundary, items (with where each is) and the lists."""
    _keys(raw, AUTHORED, ("schema", "identity", "boundary", "items"),
          ("reasons", "landmarks", "nominal_differences", "comparisons", "numbered", "notes"))
    if raw["schema"] != AUTHORED_SCHEMA:
        raise GeometryError(f'{AUTHORED} schema: is {json.dumps(raw["schema"])}; this reader reads '
                            f'"{AUTHORED_SCHEMA}"')
    ident = _keys(raw["identity"], f"{AUTHORED} identity", ("year", "manuals"))
    if isinstance(ident["year"], bool) or not isinstance(ident["year"], int):
        raise GeometryError(f"{AUTHORED} identity.year: is {json.dumps(ident['year'])}, not a year")
    boundary = _plan(raw["boundary"], f"{AUTHORED} boundary")
    if not simple(boundary):
        raise GeometryError(f"{AUTHORED} boundary: two of its sides cross, or it encloses no area; give its corners "
                            f"in turning order")
    keyed = ("of", "alliance", "copy")
    return {
        "year": ident["year"], "manuals": tuple(sorted(_texts(ident["manuals"], f"{AUTHORED} identity.manuals", 1))),
        "boundary": boundary, "items": _items(raw["items"], f"{AUTHORED} items", True),
        "reasons": _entries(raw, "reasons", lambda v, at: NoItem(of=_text(v["of"], f"{at}.of"),
                                                                  reason=_text(v["reason"], f"{at}.reason")),
                            ("of", "reason")),
        "landmarks": _entries(raw, "landmarks", _landmark, (*keyed, "at", "cited"), ("heading",)),
        "nominal_differences": _entries(raw, "nominal_differences", lambda v, at: NominalDifference(
            dimension=_text(v["dimension"], f"{at}.dimension"), nominal=_number(v["nominal"], f"{at}.nominal"),
            drawn=_number(v["drawn"], f"{at}.drawn"), drawn_from=_text(v["drawn_from"], f"{at}.drawn_from"),
            reason=_text(v["reason"], f"{at}.reason")), ("dimension", "nominal", "drawn", "drawn_from", "reason")),
        "comparisons": _entries(raw, "comparisons", _comparison, ("dimension",),
                                ("cited", "along", "tolerance", "items", "pieces", "skip")),
        "numbered": _entries(raw, "numbered", lambda v, at: NumberedCopy(
            **dict(zip(keyed, _key(v, at))), cited=_texts(v["cited"], f"{at}.cited", 1)), (*keyed, "cited")),
    }


def _order(item: GeometryItem) -> tuple:
    return item.of, item.alliance.name if isinstance(item.alliance, Alliance) else "", item.copy


def combine(ex: dict, au: dict) -> FieldGeometry:
    """Both files as one geometry. No two items share a key, but for an authored setting of a moving structure whose
    extracted settings lack it (a setting the extraction read as empty): the settings are joined."""
    items: dict[tuple, tuple[GeometryItem, str]] = {}
    for item, where in ex["items"] + au["items"]:
        key = (item.of, item.alliance, item.copy)
        if key in items:
            old, there = items[key]
            names = {c.name for c in old.configurations}
            if not (old.configurations and item.configurations and not names & {c.name for c in item.configurations}):
                raise GeometryError(f'{where}: "{label(*key)}" is given twice (also at {there}); give each copy one '
                                    f'item')
            added = tuple(replace(c, note=c.note or item.note) for c in item.configurations)  # its note stays with it
            joined = tuple(sorted(old.configurations + added, key=lambda c: c.name))
            item = replace(old, configurations=joined, source=_merged_source(joined))
        items[key] = (item, where)
    rest = {k: v for k, v in au.items() if k != "items"}
    return FieldGeometry(items=tuple(sorted((i for i, _ in items.values()), key=_order)), to_author=ex["to_author"],
                         skipped_parts=ex["skipped_parts"], cad=ex["cad"], **rest)


def _turned(point: tuple) -> tuple:
    return (-point[0] + 0.0, -point[1] + 0.0, *point[2:])


def _turned_heading(heading: object) -> object:
    """A heading turned half way round, kept in (-180, 180]."""
    if isinstance(heading, Blank):
        return heading
    turned = (heading + 180.0) % 360.0
    return turned - 360.0 if turned > 180.0 else turned


def _turned_pieces(pieces: tuple) -> tuple:
    return tuple(replace(p, plan=tuple(map(_turned, p.plan))) for p in pieces)


def half_turn(geometry: FieldGeometry) -> FieldGeometry:
    """The geometry turned half way round about the field centre (x, y to -x, -y; headings and pass-through
    directions turned too), keys and landmarks unchanged: what a transform swapping the alliances would give, so the
    orientation check's control."""
    def turn(i: GeometryItem) -> GeometryItem:
        return replace(i, pieces=_turned_pieces(i.pieces), at=_turned(i.at) if i.at else (),
                       configurations=tuple(replace(c, pieces=_turned_pieces(c.pieces)) for c in i.configurations),
                       heading=_turned_heading(i.heading), outline=tuple(map(_turned, i.outline)),
                       through=_turned(i.through) if i.through else ())
    return replace(geometry, boundary=tuple(map(_turned, geometry.boundary)), items=tuple(map(turn, geometry.items)))


def placeable(row: object) -> str | None:
    """Why a row cannot carry a geometry item, or None when it can: a Zone, a field Thing, or a FEATURE of one."""
    if isinstance(row, Zone):
        return None
    if not isinstance(row, Thing):
        return f"is a {type(row).__name__}, not a Thing or Zone" if row is not None else "is no row of the season"
    if row.kind in FIELD_SIDE or (row.kind is ThingKind.FEATURE and not _robot_side(row)):
        return None
    return f"is a {row.kind.name} Thing, not a field thing or zone"


def _robot_side(row: Thing) -> bool:
    stack, seen = [row], set()
    while stack:
        r = stack.pop()
        if isinstance(r, Thing) and r.kind in ROBOT_SIDE:
            return True
        if r.id not in seen:
            seen.add(r.id)
            stack.extend(getattr(r, "part_of", ()))
    return False


def all_pieces(item: GeometryItem) -> tuple[PlanPiece, ...]:
    """A shape item's pieces, those of every configuration for a moving structure."""
    return item.pieces + tuple(p for c in item.configurations for p in c.pieces)


def centre(item: GeometryItem) -> tuple[float, float, float]:
    """Where an item is: a point's or pose's position, the middle of a shape's box (every configuration), or the
    middle of an opening's corners."""
    if item.at:
        return item.at
    if item.outline:
        return tuple(sum(p[k] for p in item.outline) / len(item.outline) for k in range(3))
    pieces = all_pieces(item)
    xs, ys = [c[0] for p in pieces for c in p.plan], [c[1] for p in pieces for c in p.plan]
    zs = [z for p in pieces for z in p.band]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2
