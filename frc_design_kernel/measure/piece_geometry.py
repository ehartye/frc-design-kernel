"""Piece geometry: the numbers a delivery envelope needs, from each game piece's shape alone, with no design source.

The input is a design source's own pieces block, {"pieces": {name: {"shape": shape, ...}}}; every field but shape is
ignored. Each shape is checked against the schema, its "=..." texts worked out with no parameters, and built. A shape
that fails is reported with its error and the rest are still measured. Plain numbers only; nothing is judged.

Per shape: its identity (kind, volume and bounds of the built solid, to tell a stale record), bounds, volume, centre,
symmetry class, a convex hull that contains it (kernel/hull.py) and its through-bore by one rule: a body of
revolution whose axis line misses the solid has a bore along that axis, as wide as twice the axis's distance from
the solid, centred where the axis passes nearest the solid's centre. Every axis is written pointing one way: its first
component that is not zero is positive, so the same piece drawn from either end gives the same record.
"""
import ast
from dataclasses import dataclass
import json
import math
from pathlib import Path

from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.gp import gp_Pnt

from ..builder.shape import solid as build_shape
from ..errors import DesignError
from ..kernel import hull, props
from ..kernel.between import distance
from ..source import schema
from ..source.expand import work_out
from ..source.expressions import CONSTANTS, is_expression
from ..source.load import not_a_number
from ..version import generator
from . import symmetry

SCHEMA = "frc-design-kernel/piece-geometry@1"
MISSES_MM = 1e-6        # an axis line this far from the solid, or farther, does not meet it
ZERO = 1e-9             # an axis component this small counts as zero when choosing which way the axis points
PLACES = 4


def no_custom(name, parameters, where):
    raise DesignError(where, "a piece made with a custom shape cannot be measured on its own", "Declare the piece with a listed shape")


def read(path):
    """{name: piece} from a pieces file in UTF-8 (a leading byte-order mark is allowed). Refuses a missing or unreadable
    file, text that is not UTF-8, bad JSON, or a file with no pieces block."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=not_a_number)
    except FileNotFoundError:
        raise DesignError(str(path), "the pieces file does not exist", "Check the path") from None
    except UnicodeDecodeError:
        raise DesignError(str(path), "is not UTF-8 text", "Save it as UTF-8") from None
    except OSError as problem:          # a folder, or a file with no read access
        raise DesignError(str(path), f"cannot be read ({problem.strerror or problem})", "Give the path of a pieces file you can read") from None
    except json.JSONDecodeError as problem:
        raise DesignError(f"{path.name} line {problem.lineno}", f"is not valid JSON ({problem.msg})", "Look for a missing comma, quote or bracket near that line") from None
    pieces = raw.get("pieces") if isinstance(raw, dict) else None
    if not isinstance(pieces, dict) or not all(isinstance(piece, dict) for piece in pieces.values()):
        raise DesignError(path.name, 'has no "pieces" block of named pieces', 'Give {"pieces": {"name": {"shape": {...}}}}, as in a design source')
    return pieces


def built(piece, where):
    """(the worked-out shape entry, its one solid) for a piece, or a DesignError saying what is wrong."""
    if "shape" not in piece:
        raise DesignError(where, 'has no "shape"', 'Add "shape", written as in a design source')
    root, place = schema.load_schema(), schema.step(where, "shape")
    schema.check(piece["shape"], root["$defs"]["shape"], root, place)
    no_parameters(piece["shape"], place)
    entry = work_out(piece["shape"], {}, place)
    return entry, build_shape(entry, place, no_custom)


def no_parameters(value, where):
    """Refuse an "=..." text that names a parameter: a pieces file has none to give it."""
    if is_expression(value):
        try:
            tree = ast.parse(value[1:].strip(), mode="eval")
        except SyntaxError:
            return              # worked out next, which reports the bad arithmetic
        called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}     # a function's name, not a parameter
        names = sorted({node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and id(node) not in called} - set(CONSTANTS))
        if names:
            raise DesignError(where, f'the expression "{value}" uses "{names[0]}", but piece-geometry has no parameters', "Write the number itself")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            no_parameters(item, schema.step(where, i))
    elif isinstance(value, dict):
        for key, item in value.items():
            no_parameters(item, schema.step(where, key))


def one_way(axis):
    """The axis turned, if need be, so its first component that is not zero is positive."""
    first = next((v for v in axis if abs(v) > ZERO), 1.0)
    return [v + 0.0 if first > 0 else -v + 0.0 for v in axis]


def tidy(values):
    return [round(v, PLACES) + 0.0 for v in values]


def bore(shape, found, centre, bounds):
    """The through-bore of a body of revolution, by the one rule; None for any other shape or an axis that meets it.

    A body of revolution's centre lies on its axis, so the axis line is drawn through the centre, long enough to
    pass right through the solid's bounding box."""
    if found["class"] != "body of revolution":
        return None
    axis = found["axis"]
    reach = math.dist(bounds[:3], bounds[3:]) + 1.0
    ends = [[c + side * reach * a for c, a in zip(centre, axis)] for side in (-1, 1)]
    try:
        gap = distance(BRepBuilderAPI_MakeEdge(gp_Pnt(*ends[0]), gp_Pnt(*ends[1])).Edge(), shape)
    except ValueError:
        raise DesignError("", "the CAD kernel could not measure the gap from the axis to the shape, for its bore",
                          "Report the shape") from None
    if gap < MISSES_MM:
        return None
    return {"diameterMm": round(2 * gap, PLACES), "axis": axis, "centreMm": tidy(centre)}


def facts(entry, shape, linear_mm, angular_rad):
    """The geometry record of one built shape."""
    bounds, volume, centre = props.bounds(shape), props.volume(shape), props.centre(shape)
    box = [tidy(bounds[:3]), tidy(bounds[3:])]
    found = symmetry.classify(shape, entry["kind"])
    if "axis" in found:
        found = {**found, "axis": one_way(found["axis"])}
    grown = hull.hull(shape, linear_mm, angular_rad)
    return {"ok": True, "identity": {"kind": entry["kind"], "volumeMm3": round(volume, 3), "boundsMm": box},
            "boundsMm": box, "volumeMm3": round(volume, 3), "centreMm": tidy(centre), "symmetry": found,
            "hullMm": grown["vertices"], "hullToleranceMm": grown["toleranceMm"], "bore": bore(shape, found, centre, bounds)}


def measure(pieces, linear_mm=0.2, angular_rad=0.3):
    """The piece-geometry record for {name: piece}. A shape that fails is {"ok": false, "error": {where, problem, fix}}."""
    shapes = {}
    for name, piece in pieces.items():
        where = f'pieces "{name}"'
        try:
            entry, shape = built(piece, where)
            shapes[name] = facts(entry, shape, linear_mm, angular_rad)
        except DesignError as problem:
            shapes[name] = {"ok": False, "error": {"where": problem.where or where, "problem": problem.problem, "fix": problem.fix}}
    made = generator()
    return {"schema": SCHEMA, "generator": made, "used": {"library": made["version"], "meshing": {"linearMm": linear_mm, "angularRad": angular_rad}},
            "shapes": shapes}



@dataclass(frozen=True, slots=True)
class PieceMetrics:
    """Cross-season geometric and mass metrics parsed from a game_model supply piece entry."""

    term: str
    shape: str
    narrow_mm: float
    dimensions_mm: tuple[float, float, float]
    solid_volume_m3: float
    theoretical_packing_fraction: float
    inner_diameter_mm: float | None = None
    mass_kg: float | None = None
    mass_range_kg: tuple[float, float] | None = None

    @property
    def solid_volume_mm3(self) -> float:
        return self.solid_volume_m3 * 1e9

    def to_dict(self) -> dict:
        return {
            "term": self.term,
            "shape": self.shape,
            "narrowMm": self.narrow_mm,
            "dimensionsMm": list(self.dimensions_mm),
            "innerDiameterMm": self.inner_diameter_mm,
            "solidVolumeM3": self.solid_volume_m3,
            "solidVolumeMm3": self.solid_volume_mm3,
            "theoreticalPackingFraction": self.theoretical_packing_fraction,
            "massKg": self.mass_kg,
            "massRangeKg": list(self.mass_range_kg) if self.mass_range_kg is not None else None,
        }


def normalize_piece_token(name: str) -> str:
    """Normalize a piece key or term (e.g. 'piece.tile' or 'TILE' -> 'tile')."""
    return str(name).strip().lower().removeprefix("piece.").replace("_", " ")


def _extract_value_si(value_obj) -> tuple[float | None, float | None, float | None]:
    if not isinstance(value_obj, dict):
        return None, None, None
    nom = value_obj["nominal"].get("si") if isinstance(value_obj.get("nominal"), dict) else None
    low = value_obj["least"].get("si") if isinstance(value_obj.get("least"), dict) else None
    high = value_obj["most"].get("si") if isinstance(value_obj.get("most"), dict) else None
    nom_f = float(nom) if isinstance(nom, (int, float)) and math.isfinite(nom) else None
    low_f = float(low) if isinstance(low, (int, float)) and math.isfinite(low) else None
    high_f = float(high) if isinstance(high, (int, float)) and math.isfinite(high) else None
    if nom_f is None and low_f is not None and high_f is not None:
        nom_f = 0.5 * (low_f + high_f)
    elif nom_f is None:
        nom_f = low_f if low_f is not None else high_f
    if low_f is None:
        low_f = nom_f
    if high_f is None:
        high_f = nom_f
    return nom_f, low_f, high_f


def _top_size_entries(sizes: list, term: str, measure: str) -> list[dict]:
    exact = [
        s for s in sizes
        if isinstance(s, dict) and s.get("measure") == measure
        and isinstance((s.get("of") or {}).get("term"), str)
        and s["of"]["term"] == term
    ]
    if exact:
        return exact
    return [
        s for s in sizes
        if isinstance(s, dict) and s.get("measure") == measure
        and isinstance((s.get("of") or {}).get("term"), str)
        and s["of"]["term"] == "GAME PIECE"
    ]


def _subpart_size_entries(sizes: list, term: str, measure: str) -> list[dict]:
    return [
        s for s in sizes
        if isinstance(s, dict) and s.get("measure") == measure
        and isinstance((s.get("of") or {}).get("term"), dict)
        and any(isinstance(p, dict) and p.get("term") == term for p in (s.get("of") or {}).get("part_of") or ())
    ]


def _parse_piece_mass(piece: dict, sizes: list, term: str) -> tuple[float | None, tuple[float, float] | None]:
    mass_raw = piece.get("mass")
    if isinstance(mass_raw, dict) and "not_stated" in mass_raw:
        return None, None
    entries = []
    if isinstance(mass_raw, list):
        entries = _top_size_entries(mass_raw, term, "MASS") or [
            m for m in mass_raw if isinstance(m, dict) and m.get("measure") == "MASS"
        ]
    elif isinstance(mass_raw, dict) and "value" in mass_raw:
        entries = [mass_raw]
    else:
        entries = _top_size_entries(sizes, term, "MASS")
    for entry in entries:
        nom, low, high = _extract_value_si(entry.get("value"))
        if nom is not None and nom > 0.0:
            return nom, (low, high)
    return None, None


def _shape_metrics(shape: str, sizes: list, term: str) -> tuple[float, tuple[float, float, float], float, float, float | None] | None:
    if shape in ("BALL", "SPHERE"):
        d_entries = _top_size_entries(sizes, term, "DIAMETER")
        d_m = _extract_value_si(d_entries[0].get("value"))[0] if d_entries else None
        if d_m is None or d_m <= 0.0:
            return None
        d_mm = d_m * 1000.0
        vol_m3 = (4.0 / 3.0) * math.pi * ((d_m / 2.0) ** 3)
        return d_mm, (d_mm, d_mm, d_mm), vol_m3, math.pi / (3.0 * math.sqrt(2.0)), None
    if shape == "CYLINDER":
        d_entries = _top_size_entries(sizes, term, "DIAMETER")
        h_entries = _top_size_entries(sizes, term, "LENGTH") or _top_size_entries(sizes, term, "HEIGHT")
        d_m = _extract_value_si(d_entries[0].get("value"))[0] if d_entries else None
        h_m = _extract_value_si(h_entries[0].get("value"))[0] if h_entries else None
        if d_m is None or h_m is None or d_m <= 0.0 or h_m <= 0.0:
            return None
        d_mm, h_mm = d_m * 1000.0, h_m * 1000.0
        vol_m3 = math.pi * ((d_m / 2.0) ** 2) * h_m
        return min(d_mm, h_mm), (d_mm, d_mm, h_mm), vol_m3, math.pi / 4.0, None
    if shape in ("RING", "TORUS"):
        top_d = [v for v in (_extract_value_si(s.get("value"))[0] for s in _top_size_entries(sizes, term, "DIAMETER")) if v and v > 0.0]
        sub_d = [v for v in (_extract_value_si(s.get("value"))[0] for s in _subpart_size_entries(sizes, term, "DIAMETER")) if v and v > 0.0]
        t_entries = _top_size_entries(sizes, term, "THICKNESS") or _top_size_entries(sizes, term, "HEIGHT")
        t_m = _extract_value_si(t_entries[0].get("value"))[0] if t_entries else None
        if (not top_d and not sub_d) or t_m is None or t_m <= 0.0:
            return None
        outer_m = max(top_d) if top_d else max(sub_d)
        inner_candidates = [v for v in sub_d if v < outer_m - 1e-9]
        inner_m = min(inner_candidates) if inner_candidates else 0.0
        od_mm, id_mm, t_mm = outer_m * 1000.0, inner_m * 1000.0, t_m * 1000.0
        vol_m3 = math.pi * (((outer_m / 2.0) ** 2) - ((inner_m / 2.0) ** 2)) * t_m
        return min(od_mm, t_mm), (od_mm, od_mm, t_mm), vol_m3, math.pi / 4.0, (id_mm if inner_m > 0.0 else None)
    if shape == "CUBE":
        s_e = _top_size_entries(sizes, term, "WIDTH") or _top_size_entries(sizes, term, "DEPTH") or _top_size_entries(sizes, term, "HEIGHT")
        s_m = _extract_value_si(s_e[0].get("value"))[0] if s_e else None
        if s_m is None or s_m <= 0.0:
            return None
        s_mm = s_m * 1000.0
        return s_mm, (s_mm, s_mm, s_mm), s_m ** 3, 1.0, None
    if shape == "CONE":
        h_e = _top_size_entries(sizes, term, "HEIGHT") or _top_size_entries(sizes, term, "LENGTH")
        h_m = _extract_value_si(h_e[0].get("value"))[0] if h_e else None
        top_w = [v for v in (_extract_value_si(s.get("value"))[0] for s in _top_size_entries(sizes, term, "WIDTH") + _top_size_entries(sizes, term, "DIAMETER")) if v and v > 0.0]
        sub_w = [v for v in (_extract_value_si(s.get("value"))[0] for s in _subpart_size_entries(sizes, term, "WIDTH") + _subpart_size_entries(sizes, term, "DIAMETER")) if v and v > 0.0]
        d_sub = [v for v in (_extract_value_si(s.get("value"))[0] for s in _top_size_entries(sizes, term, "DIAMETER") + _subpart_size_entries(sizes, term, "DIAMETER")) if v and v > 0.0]
        if h_m is None or h_m <= 0.0 or (not top_w and not sub_w):
            return None
        base_m = max(top_w) if top_w else max(sub_w)
        cone_d_m = max(d_sub) if d_sub else base_m
        vol_m3 = (1.0 / 3.0) * math.pi * ((0.5 * cone_d_m) ** 2) * h_m
        b_mm, h_mm = base_m * 1000.0, h_m * 1000.0
        return min(b_mm, h_mm), (b_mm, b_mm, h_mm), vol_m3, math.pi / 4.0, None
    if shape in ("BOX", "PRISM"):
        w_e = _top_size_entries(sizes, term, "WIDTH")
        d_e = _top_size_entries(sizes, term, "DEPTH") or _top_size_entries(sizes, term, "LENGTH")
        h_e = _top_size_entries(sizes, term, "HEIGHT") or _top_size_entries(sizes, term, "THICKNESS")
        if not (w_e and d_e and h_e):
            return None
        w_m = _extract_value_si(w_e[0].get("value"))[0]
        d_m = _extract_value_si(d_e[0].get("value"))[0]
        h_m = _extract_value_si(h_e[0].get("value"))[0]
        if w_m is None or d_m is None or h_m is None or w_m <= 0.0 or d_m <= 0.0 or h_m <= 0.0:
            return None
        w_mm, d_mm, h_mm = w_m * 1000.0, d_m * 1000.0, h_m * 1000.0
        return min(w_mm, d_mm, h_mm), (w_mm, d_mm, h_mm), w_m * d_m * h_m, 1.0, None
    return None


def parse_piece_metrics(piece: dict) -> PieceMetrics | None:
    """Parse one entry from game_model answers['supply']['pieces'] into PieceMetrics, or None if geometry is missing."""
    if not isinstance(piece, dict):
        return None
    term = str(piece.get("term") or "").strip()
    shape = str(piece.get("shape") or "").strip().upper()
    sizes = piece.get("sizes") if isinstance(piece.get("sizes"), list) else []
    if not term or not shape:
        return None
    geom = _shape_metrics(shape, sizes, term)
    if geom is None:
        return None
    narrow_mm, dims_mm, vol_m3, kepler, inner_mm = geom
    mass_kg, mass_range_kg = _parse_piece_mass(piece, sizes, term)
    return PieceMetrics(
        term=term,
        shape=shape,
        narrow_mm=narrow_mm,
        dimensions_mm=dims_mm,
        solid_volume_m3=vol_m3,
        theoretical_packing_fraction=kepler,
        inner_diameter_mm=inner_mm,
        mass_kg=mass_kg,
        mass_range_kg=mass_range_kg,
    )


def pieces_metrics_from_answers(answers_data: dict) -> dict[str, PieceMetrics]:
    """Return {normalized_term: PieceMetrics} for all pieces with valid geometry in game_model answers."""
    if not isinstance(answers_data, dict):
        return {}
    pieces = ((answers_data.get("supply") or {}).get("pieces")) or []
    out: dict[str, PieceMetrics] = {}
    for entry in pieces:
        parsed = parse_piece_metrics(entry)
        if parsed is not None:
            out[normalize_piece_token(parsed.term)] = parsed
    return out


def lookup_piece_metrics(metrics_map: dict, token: str) -> PieceMetrics | None:
    """Case- and prefix-insensitive lookup in a {name: PieceMetrics} mapping."""
    if not isinstance(metrics_map, dict):
        return None
    norm = normalize_piece_token(token)
    if norm in metrics_map:
        return metrics_map[norm]
    for key, val in metrics_map.items():
        if normalize_piece_token(key) == norm:
            return val
    return None
