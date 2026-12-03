"""An invented season and an invented field-geometry record for it, for the geometry tests. The season is the example
season with a moving gate, four numbered markers that Location rows place, FEATUREs for the bin's mouth and its hatch,
a two-tier step, a lane marked by two lines, and stated sizes. The record is what a season's field folder holds:
extracted.json (the extraction's output) and authored.json. Nothing here copies a real field; every number is made up."""

import copy
import json
from fractions import Fraction
from pathlib import Path

from game_model import (Angle, Band, Belonging, Blank, Count, Datum, Dimension, DocKind, Document, Exactness, Length,
                        Location, Measure, Season, Thing, ThingKind, Unbounded, Zone, ZoneForm)
from game_model.snapshots import write_snapshot
from tests.game_model.helpers import example, plus

NA = Blank.NOT_APPLICABLE
NOMINAL = "the manual calls its dimensions nominal and defers to the official drawings"
MARKERS = {1: ([7.9, 1.0, 0.5], 180.0), 2: ([7.9, -2.0, 0.5], 180.0), 3: ([-7.9, -1.0, 0.5], 0.0),
           4: ([-7.9, 3.0, 0.5], 0.0)}
"""Where each numbered marker is (metres) and which way it faces (degrees): no two are a half turn apart, so a record
turned half way round cannot match them."""
_CACHE: dict[str, Season] = {}


def _size(ident: str, of: Thing, measure: Measure, metres: str, reference: object = NA) -> Dimension:
    return Dimension(id=ident, label=ident.split(".", 1)[1], sources=(example().get("src.x102"),), of=of,
                     measure=measure, reference=reference,
                     value=Band(nominal=Length(Fraction(metres)), least=Blank.NOT_STATED, most=Blank.NOT_STATED,
                                exactness=Exactness.NOMINAL))


def season() -> Season:
    """The example season plus a gate, the markers and their Location rows, the bin's mouth and three sizes."""
    if "s" in _CACHE:
        return _CACHE["s"]
    base = example()
    src, field, bin_ = base.get("src.x102"), base.get("thing.field"), base.get("thing.bin")
    gate = Thing(id="thing.gate", label="gate", term="gate", sources=(src,), kind=ThingKind.MOVING_STRUCTURE,
                 belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field,))
    marker = Thing(id="thing.marker", label="marker", term="marker", sources=(src,), kind=ThingKind.SENSING_TARGET,
                   belongs=Belonging.SHARED, copies=Count(4), part_of=(field,))
    mouth = Thing(id="thing.bin-mouth", label="bin's mouth", term=Blank.NOT_STATED, sources=(src,),
                  kind=ThingKind.FEATURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(bin_,))
    places = [Location(id=f"loc.marker-{n}", label=f"marker {n}", sources=(src,), of=marker, alliance=NA, copy=n,
                       x=Length(Fraction(str(at[0]))), y=Length(Fraction(str(at[1]))), z=Length(Fraction(str(at[2]))),
                       heading=Angle(Fraction(str(heading)))) for n, (at, heading) in MARKERS.items()]
    sizes = [_size("dim.bin-width", bin_, Measure.WIDTH, "1.2"), _size("dim.bin-height", bin_, Measure.HEIGHT, "0.9"),
             _size("dim.perch-top", base.get("thing.perch"), Measure.TOP_ABOVE, "0.5", Datum.FIELD_CARPET)]
    hatch = Thing(id="thing.bin-hatch", label="bin's hatch", term=Blank.NOT_STATED, sources=(src,),
                  kind=ThingKind.FEATURE, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(bin_,))
    step = Thing(id="thing.step", label="step", term="step", sources=(src,), kind=ThingKind.FIXED_STRUCTURE,
                 belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field,))
    lane = Thing(id="thing.lane", label="lane", term="lane", sources=(src,), kind=ThingKind.MARKING,
                 belongs=Belonging.EACH_ALLIANCE, copies=Count(1), part_of=(field,))
    line = Thing(id="thing.lane-line", label="lane line", term=Blank.NOT_STATED, sources=(src,), kind=ThingKind.MARKING,
                 belongs=Belonging.EACH_ALLIANCE, copies=Count(2), part_of=(lane,))
    sizes += [_size("dim.hatch-width", hatch, Measure.WIDTH, "0.3"),
              _size("dim.hatch-bottom", hatch, Measure.BOTTOM_ABOVE, "0.2", Datum.FIELD_CARPET),
              _size("dim.step-width", step, Measure.WIDTH, "0.8"), _size("dim.lane-width", lane, Measure.WIDTH, "1"),
              _size("dim.dock-width", base.get("zone.dock"), Measure.WIDTH, "1"),
              _size("dim.marker-diameter", marker, Measure.DIAMETER, "0.2")]
    plane = Zone(id="zone.gate-plane", label="gate plane", term="gate plane", sources=(src,), form=ZoneForm.PLANE,
                 belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Blank.NOT_APPLICABLE,
                 part_of=(field,))
    _CACHE["s"] = plus(base, gate, marker, mouth, hatch, step, lane, line, plane, *places, *sizes)
    return _CACHE["s"]


def box(x0: float, x1: float, y0: float, y1: float) -> list:
    """A rectangle's outline, corners turning anticlockwise seen from above."""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def _shape(of: str, alliance: str, plan: list, band: list, part: str) -> dict:
    return {"of": of, "alliance": alliance, "copy": 1, "kind": "shape", "source": {"cadParts": [part]},
            "pieces": [{"plan": plan, "band": band}]}


def extracted() -> dict:
    """The invented extraction output, in the form frc-design-kernel/field-geometry@1."""
    items = [_shape("thing.bin", "blue", box(5.5, 6.5, 1.4, 2.6), [0.0, 0.9], "Yard/Bin [1]"),
             _shape("thing.bin", "red", box(-6.5, -5.5, -2.6, -1.4), [0.0, 0.9], "Yard/Bin [2]"),
             _shape("thing.perch", "blue", box(3.5, 4.5, -2.5, -1.5), [0.0, 0.55], "Yard/Perch [1]"),
             _shape("thing.perch", "red", box(-4.5, -3.5, 1.5, 2.5), [0.0, 0.55], "Yard/Perch [2]"),
             _shape("thing.vault", "red", box(-7.5, -7.0, 3.0, 3.5), [0.0, 0.4], "Yard/Vault [2]")]
    for alliance, sign in (("blue", 1), ("red", -1)):
        closed = {"source": {"cadParts": [f"Yard/Gate {alliance}"]},
                  "pieces": [{"plan": box(*sorted((sign * 7.0, sign * 7.2)), -1.0, 1.0), "band": [0.0, 1.0]}]}
        opened = {"source": {"cadParts": [f"Yard/Gate {alliance}"]},
                  "pieces": [{"plan": box(*sorted((sign * 7.0, sign * 7.2)), *sorted((-sign * 1.0, -sign * 0.6))),
                              "band": [0.0, 1.0]}]}
        items.append({"of": "thing.gate", "alliance": alliance, "copy": 1, "kind": "shape",
                      "configurations": {"closed": closed, "open": opened}, "note": "two settings"})
        items.append({"of": "thing.bin-center", "alliance": alliance, "copy": 1, "kind": "point",
                      "source": {"cadParts": [f"Yard/Bin [{1 if sign > 0 else 2}]"]},
                      "at": [sign * 6.0, sign * 2.0, 0.45]})
    for n, (at, heading) in MARKERS.items():
        items.append({"of": "thing.marker", "alliance": "none", "copy": n, "kind": "pose",
                      "source": {"cadParts": [f"Yard/Marker {n}"]}, "at": at, "heading": heading, "pitch": 0.0})
    for alliance, base, tread in (("blue", box(2.5, 3.0, -1.5, -0.5), box(2.6, 2.9, -1.4, -0.6)),
                                  ("red", box(-3.0, -2.5, 0.5, 1.5), box(-2.9, -2.6, 0.575, 1.425))):
        items.append({"of": "thing.step", "alliance": alliance, "copy": 1, "kind": "shape",
                      "source": {"cadParts": [f"Yard/Step {alliance}"]},
                      "pieces": [{"plan": base, "band": [0.0, 0.1]}, {"plan": tread, "band": [0.1, 0.3]}]})
    return {"schema": "frc-design-kernel/field-geometry@1", "map": "cad.json",
            "cad": {"url": "https://example.invalid/yard.zip", "file": "yard.step", "sha256": "0" * 64,
                    "variant": "welded", "units": "mm", "axes": "Z up", "apVersion": None},
            "transform": {"axes": ["+X", "+Y", "+Z"], "offsetMm": [0, 0, 0]}, "units": {"length": "m", "angle": "deg"},
            "planToleranceMm": 1.0, "items": items,
            "skipped": {"parts": [{"part": "Yard/Vault [1]/Lid", "reason": "it holds no solid"}],
                        "items": [{"of": "thing.vault", "alliance": "blue", "copy": 1,
                                   "reason": "every part it names was read as empty, so it must be authored instead"}]},
            "unmappedParts": 3}


def _zone(of: str, alliance: str, plan: list, top: float | None) -> dict:
    return {"of": of, "alliance": alliance, "copy": 1, "kind": "shape", "source": {"cited": ["src.x102"]},
            "pieces": [{"plan": plan, "band": [0.0, top]}]}


def authored() -> dict:
    """The invented authored file, in the form game_model/field-authored@1, for season()."""
    sha = sorted(d.sha256 for d in example().of_type(Document) if d.kind is DocKind.MANUAL)
    items = [{**_zone("thing.vault", "blue", box(7.0, 7.5, -3.5, -3.0), 0.4), "source": {"cited": ["src.x119"]}},
             _zone("zone.dock", "blue", box(5.0, 8.0, -4.0, -3.0), None),
             _zone("zone.dock", "red", box(-8.0, -5.0, 3.0, 4.0), None),
             _zone("zone.start", "blue", box(1.0, 2.0, -4.0, 4.0), None),
             _zone("zone.start", "red", box(-2.0, -1.0, -4.0, 4.0), None),
             _zone("zone.station", "blue", box(8.0, 9.0, -4.0, 4.0), 10.0),
             _zone("zone.station", "red", box(-9.0, -8.0, -4.0, 4.0), 10.0)]
    for alliance, sign in (("blue", 1), ("red", -1)):
        corners = [[sign * x, sign * y, 0.9] for x, y in box(5.5, 6.5, 1.4, 2.6)]
        items.append({"of": "thing.bin-mouth", "alliance": alliance, "copy": 1, "kind": "opening",
                      "source": {"cited": ["src.x102"]}, "outline": corners, "through": [0.0, 0.0, -1.0]})
    for alliance, sign in (("blue", 1), ("red", -1)):
        hatch = [[sign * 5.5, sign * y, z] for y, z in ((1.85, 0.2), (2.15, 0.2), (2.15, 0.5), (1.85, 0.5))]
        items.append({"of": "thing.bin-hatch", "alliance": alliance, "copy": 1, "kind": "opening",
                      "source": {"cited": ["src.x102"]}, "outline": hatch, "through": [sign * 1.0, 0.0, 0.0]})
        for copy, (y0, y1) in ((1, (-3.0, -2.95)), (2, (-2.05, -2.0))):
            plan = box(*sorted((sign * 0.5, sign * 1.5)), *sorted((sign * y0, sign * y1)))
            items.append({**_zone("thing.lane-line", alliance, plan, 0.002), "copy": copy})
        plane = [[sign * 6.9, sign * y, z] for y, z in ((-1.0, 0.0), (1.0, 0.0), (1.0, None), (-1.0, None))]
        items.append({"of": "zone.gate-plane", "alliance": alliance, "copy": 1, "kind": "opening",
                      "source": {"cited": ["src.x102"]}, "outline": plane, "through": [sign * 1.0, 0.0, 0.0]})
    reasons = [{"of": of, "reason": "its shape is part of its whole's pieces"}
               for of in ("thing.shelf-1", "thing.shelf-2", "thing.shelf-3", "thing.rack-slot", "thing.perch-posts")]
    reasons += [{"of": "thing.floor", "reason": "the carpet is the field frame's floor, z = 0"},
                {"of": "thing.rack", "reason": "the drawings place no rack"},
                {"of": "thing.call-button", "reason": "the drawings place no button"}]
    marks = [{"of": "thing.marker", "alliance": "none", "copy": n, "at": at, "heading": heading,
              "cited": ["src.x102"]} for n, (at, heading) in MARKERS.items()]
    return {"schema": "game_model/field-authored@1", "identity": {"year": 2000, "manuals": sha},
            "boundary": box(-8.0, 8.0, -4.0, 4.0), "items": items, "reasons": reasons, "landmarks": marks,
            "nominal_differences": [{"dimension": "dim.perch-top", "nominal": 0.5, "drawn": 0.55,
                                     "drawn_from": "Yard/Perch", "reason": NOMINAL}],
            "comparisons": [{"dimension": "dim.bin-height", "tolerance": 0.01, "cited": ["src.x102"]},
                            {"dimension": "dim.step-width", "pieces": [1], "cited": ["src.x102"],
                             "items": [{"of": "thing.step", "alliance": "blue", "copy": 1}]}],
            "numbered": [{"of": "thing.marker", "alliance": "none", "copy": n, "cited": ["src.x102"]}
                         for n in MARKERS]}


def write_field(folder: Path, extracted_doc: dict | None = None, authored_doc: dict | None = None) -> Path:
    """Write the two field files into folder (made if missing); None writes the invented one. Returns folder."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, doc in (("extracted.json", extracted_doc or extracted()), ("authored.json", authored_doc or authored())):
        (folder / name).write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return folder


def write_season(folder: Path, with_field: bool = True, **docs) -> Path:
    """The invented season as a snapshot at folder/yard/snapshot.json, with its field files beside it in
    folder/yard/field (unless with_field is False). Returns the snapshot's path."""
    snap = write_snapshot(season(), Path(folder) / "yard" / "snapshot.json")
    if with_field:
        write_field(snap.parent / "field", docs.get("extracted"), docs.get("authored"))
    return snap


def changed(doc: dict, path: str, value: object) -> dict:
    """A deep copy of doc with the value at a dotted path ("items.0.of") replaced."""
    out = copy.deepcopy(doc)
    *head, last = path.split(".")
    at = out
    for key in head:
        at = at[int(key)] if isinstance(at, list) else at[key]
    if isinstance(at, list):
        at[int(last)] = value
    else:
        at[last] = value
    return out
