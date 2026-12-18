"""Field geometry from a field's CAD file: the items a map names, as convex pieces with height bands, points and poses.

    extract(cad_path, map_path, meter) -> the record (DESIGN.md section 12.6d)
    part_list(cad_path) -> (SHA-256, [(name, rough box or None, why it is empty or "")]), for writing a map

The STEP file's SHA-256 is checked against the map before the file is read, and a file that differs is refused,
naming both. Every part is then read, and every pattern of the map checked, before anything slow is measured. A part
is named by its own name after those of the assemblies holding it, joined by "/" ("Yard/Bin/Bin body"); where two
parts would share a name, each gets its place in the file's assembly tree as well ("Yard/Bin/Bin body [1.10.1]").
Only the parts an item names are moved into the field frame (field_map) and measured. Every part the CAD kernel reads
as holding no solid, and every named part whose solids enclose no volume, is listed under "skipped" with the reason;
an item whose every part is skipped is listed there too, to be authored instead. Nothing is kept between runs: the record is committed,
and the extraction runs again only when the map or the CAD file changes.

The record holds the map's file name and the CAD file's SHA-256, and no kernel commit, library version or date, so it
changes only when the map or the CAD file changes (or the extraction's own code does).

Lengths are millimetres inside and metres in the record, rounded to 0.01 mm; angles are degrees, a heading in
(-180, 180].
"""
import difflib
import hashlib
import json
import math
from importlib import metadata
from pathlib import Path

from ..errors import DesignError
from ..kernel import footprint, props
from ..kernel.between import faces
from ..kernel.split import convex_pieces
from ..kernel.step_read import leaves, leaves_with_colors
from ..kernel.transform import moved
from ..workers import silent
from . import field_map

SCHEMA = "frc-design-kernel/field-geometry@1"
NO_VOLUME_MM3 = 1e-6
PLACES_M, PLACES_DEG = 5, 3
AUTHOR = "every part it names was read as empty, so it must be authored instead"
BIG_FACE_SHARE = 0.5        # a pose's front face is among the flat faces at least this share of the largest one's area
SAME = 1e-6                 # faces whose normals, centres (mm) or share of area differ by less are alike
PLANE_MM = 0.01             # faces looking one way whose planes are nearer than this lie in one plane
IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)


def kernel_version():
    """The CAD kernel package the extraction runs with, for the map's author to note: another version's mesher can move
    outline corners. It is said, never written into the record."""
    try:
        return f"cadquery-ocp {metadata.version('cadquery-ocp')}"
    except metadata.PackageNotFoundError:
        return "cadquery-ocp (version not known)"


def digest(path):
    found = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            found.update(block)
    return found.hexdigest()


class Part:
    """One part of the CAD file, in the field frame once its solids are asked for. Lengths in millimetres.

    Whether it holds any solid is known when the file is read. Its solids' volumes and fitted box, which take minutes
    over a whole field, are worked out only for the parts an item names; reason then says why any solid was left out.
    """

    def __init__(self, name, path, shape, transform, solid_colors=None):
        self.name, self.path, self.shape, self.transform = name, path, shape, transform
        self.solid_colors = list(solid_colors) if solid_colors is not None else None
        self.held = not shape.IsNull() and bool(props.solids(shape))
        self.reason, self._solids, self._colored_solids, self._box = None if self.held else emptiness(shape), None, None, None

    def solids(self):
        if self._solids is None:
            raw = props.solids(self.shape) if self.held else []
            raw_cols = self.solid_colors if self.solid_colors is not None and len(self.solid_colors) == len(raw) else [None] * len(raw)
            kept_pairs = [(moved(s, self.transform), c) for s, c in zip(raw, raw_cols) if abs(props.volume(s)) > NO_VOLUME_MM3]
            if raw and not kept_pairs:
                self.reason = "its solids enclose no volume"
            elif len(kept_pairs) < len(raw):
                self.reason = f"{len(raw) - len(kept_pairs)} of its {len(raw)} solids enclose no volume; the rest are used"
            self._solids = [s for s, _ in kept_pairs]
            self._colored_solids = kept_pairs
        return self._solids

    def colored_solids(self):
        if self._colored_solids is None:
            self.solids()
        return self._colored_solids

    def centre(self):
        """The middle of a quick box round its solids: enough to tell where it stands."""
        box = footprint.rough_box(self.solids())
        return [(box[k] + box[k + 3]) / 2 for k in range(3)]

    def box(self):
        """The box fitted to its solids' true surfaces."""
        if self._box is None:
            boxes = [props.bounds(s) for s in self.solids()]
            self._box = [min(b[k] for b in boxes) for k in range(3)] + [max(b[k] for b in boxes) for k in range(3, 6)]
        return self._box


def emptiness(shape):
    """Why a part holds no solid: no shape at all, or only faces, or nothing."""
    if shape.IsNull():
        return "the file gives it no shape"
    count = sum(1 for _ in faces(shape))
    return f"it holds no solid, only {count} face{'s' if count != 1 else ''}" if count else "it holds no solid"


def read_parts(path, transform, *, include_colors=False):
    """{name: Part} for every part of the STEP file, in the file's order."""
    found = leaves_with_colors(path) if include_colors else [(n, o, s, None) for n, o, s in leaves(path)]
    paths = ["/".join(name or "(no name)" for name in names) for names, _, _, _ in found]
    counts = {}
    for name in paths:
        counts[name] = counts.get(name, 0) + 1
    parts = {}
    for path_name, (_, occurrence, shape, solid_colors) in zip(paths, found):
        name = path_name if counts[path_name] == 1 else f"{path_name} [{occurrence}]"
        parts[name] = Part(name, path_name, shape, transform, solid_colors=solid_colors)
    return parts


def part_list(path):
    """(the file's SHA-256, [(name, rough box in the file's own frame in mm or None, why it is empty or "")]) for every
    part of a STEP file, in the file's order, named as a map's patterns match them. No volume is worked out."""
    found = []
    for name, part in read_parts(path, IDENTITY).items():
        found.append((name, footprint.rough_box([part.shape]) if part.held else None, part.reason or ""))
    return digest(path), found


def matching(chosen, parts, where):
    """The names of the parts a selector's patterns match; refuses a pattern that matches none."""
    names, hits = sorted(parts), set()
    for text, expression in chosen["parts"]:
        matched = [n for n in names if expression.fullmatch(parts[n].path) or expression.fullmatch(n)]
        if not matched:
            close = difflib.get_close_matches(text.replace("*", ""), names, 3, 0.4)
            raise DesignError(where, f'the pattern "{text}" matches no part', f"Close names: {', '.join(close)}" if close else "Check the part names")
        hits.update(matched)
    return hits


def selectors(entry):
    """(selector, where) for every selector of a map item."""
    if entry["kind"] != "shape":
        return [(entry["select"], entry["where"])]
    found = []
    for name, how in entry["configurations"].items():
        where = entry["where"] + (f" configuration {name}" if name else "")
        found += [(s, f"{where}.pieces[{i}]") for i, s in enumerate(how["listed"])] if "listed" in how else [(how["grouped"], where)]
    return found


def select(chosen, parts, where):
    """(sorted names of the parts with solids a selector keeps, sorted names of the empty parts its patterns match).

    A pattern matches a part by its path alone ("Yard/Bin/Bin body") or by its whole name, place included. An empty
    part has no place, so a region cannot leave it out."""
    hits = matching(chosen, parts, where)
    lost = sorted(n for n in hits if not parts[n].solids())
    kept = [n for n in hits if parts[n].solids() and all(low <= parts[n].centre()["xyz".index(axis)] <= high
                                                         for axis, (low, high) in chosen["within"].items())]
    if not kept and len(lost) < len(hits):     # parts with solids matched, and the region left out every one
        spans = ", ".join(f"{axis} {low / 1000:g} to {high / 1000:g} m" for axis, (low, high) in chosen["within"].items())
        raise DesignError(where, f"keeps no part within {spans}", "Widen the region, or check where the parts stand")
    return sorted(kept), lost


def metres(value):
    return round(value / 1000, PLACES_M) + 0.0


def piece(solids, tolerance_mm, rough=False):
    outline, band = footprint.footprint(solids, tolerance_mm)
    found = {"plan": [[metres(x), metres(y)] for x, y in outline], "band": [metres(band[0]), metres(band[1])]}
    if rough:
        found["rough"] = True
    return found


def grouped_pieces(how, solids, tolerance_mm):
    """The pieces of solids cut at the stated heights, then each split at its own faces or each level band taken whole."""
    found, whole = [], []
    if how["cutAtMm"]:
        levels = [(s, footprint.sliced(s, how["cutAtMm"])) for s in solids]
        whole = [s for s, cut in levels if cut is None]       # a cut that lost material: kept uncut, and said so
        solids = [part for _, cut in levels if cut is not None for part in cut]
        found = [piece([s], tolerance_mm, True) for s in whole]
    if how["split"] == "convex":
        for solid in solids:
            done, rough, _ = convex_pieces(solid)
            found += [piece([p], tolerance_mm) for p in done] + [piece([p], tolerance_mm, True) for p in rough]
        return found
    levels = [-math.inf, *how["cutAtMm"], math.inf]
    bands = {}
    for solid in solids:
        box = props.bounds(solid)
        middle = (box[2] + box[5]) / 2
        bands.setdefault(next(k for k in range(len(levels) - 1) if levels[k] <= middle < levels[k + 1]), []).append(solid)
    return found + [piece(bands[k], tolerance_mm) for k in sorted(bands)]


def shape_of(how, parts, where, tolerance_mm, claim):
    """({"source", "pieces"} for one configuration, or None when every part it names is empty; the empty part names)."""
    if "listed" in how:
        chosen = [select(s, parts, f"{where}.pieces[{i}]") for i, s in enumerate(how["listed"])]
        names = [n for kept, _ in chosen for n in kept]
        lost = sorted({n for _, l in chosen for n in l})
        for i, (kept, _) in enumerate(chosen):
            claim(kept, i)
        pieces = [piece([s for n in kept for s in parts[n].solids()], tolerance_mm) for kept, _ in chosen if kept]
    else:
        names, lost = select(how["grouped"], parts, where)
        claim(names, 0)
        pieces = grouped_pieces(how, [s for n in names for s in parts[n].solids()], tolerance_mm) if names else []
    if not pieces:
        return None, lost
    pieces.sort(key=lambda p: (p["band"], p["plan"]))
    source = {"cadParts": sorted(set(names))}
    if lost:
        source["skippedParts"] = lost
    return {"source": source, "pieces": pieces}, lost


def point_of(spec, parts, names):
    box = [min(parts[n].box()[k] for n in names) for k in range(3)] + [max(parts[n].box()[k] for n in names) for k in range(3, 6)]
    middle = [(box[k] + box[k + 3]) / 2 for k in range(3)]
    middle[2] = {"centre": middle[2], "top": box[5], "bottom": box[2]}[spec["at"]]
    return {"at": [metres(v) for v in middle]}


def pose_of(spec, parts, names, where):
    """The pose of the big flat face looking most nearly along the map's facing: its centre, heading and pitch.

    Of faces looking equally nearly along the facing, the larger wins when they look the same way from different
    planes. Faces looking different ways, or the same way with one size, are refused: the choice would hang on the order
    the file lists them. So is a front face split into pieces in one plane, however small the other pieces (they need
    not be big faces): the largest piece's centre is not the face's."""
    faces = [face for n in names for s in parts[n].solids() for face in footprint.flat_faces(s)]
    if not faces:
        raise DesignError(where, "names parts with no flat face to take a facing from", "Name the part whose front face is flat")
    largest, look = max(area for area, _, _ in faces), spec["facing"]
    along = lambda face: round(sum(a * b for a, b in zip(face[2], look)), 9)
    big = [f for f in faces if f[0] >= BIG_FACE_SHARE * largest]
    best = max(map(along, big))
    tied = [f for f in big if along(f) == best]
    other = next((f for f in tied if math.dist(f[2], tied[0][2]) > SAME), None)
    if other is not None:
        ways = " and ".join("[" + ", ".join(f"{v:.3g}" for v in f[2]) + "]" for f in (tied[0], other))
        raise DesignError(where, f"has a facing that lies equally between flat faces looking along {ways}",
                          "Give a facing nearer the front face")
    most = max(area for area, _, _ in tied)
    front = [f for f in tied if f[0] >= most * (1 - SAME)]
    flush = [f for f in faces if f is not front[0] and math.dist(f[2], front[0][2]) <= SAME and math.dist(f[1], front[0][1]) > SAME
             and abs(sum((a - b) * n for a, b, n in zip(f[1], front[0][1], front[0][2]))) <= PLANE_MM]     # any size
    if flush:
        raise DesignError(where, f"has its front face in {len(flush) + 1} flat pieces in one plane, so no one piece's centre is the face's",
                          "Name a part whose front face is one face, or author the pose instead")
    if any(math.dist(f[1], front[0][1]) > SAME for f in front):
        raise DesignError(where, f"has {len(front)} flat faces of the same size looking along its facing",
                          "Name only the part whose face gives the pose, or narrow the parts with within")
    area, centre, normal = front[0]
    flat = math.hypot(normal[0], normal[1])
    pitch = math.degrees(math.atan2(normal[2], flat))
    return {"at": [metres(v) for v in centre], "heading": heading_of(normal), "pitch": round(pitch, PLACES_DEG) + 0.0}


def heading_of(normal):
    """The heading of a direction in degrees from +x toward +y, rounded, in (-180, 180]: -180 is written as 180, so one
    facing has one heading whatever the sign of a zero. Straight up or down is 0."""
    if math.hypot(normal[0], normal[1]) <= 1e-9:
        return 0.0
    heading = round(math.degrees(math.atan2(normal[1], normal[0])), PLACES_DEG)
    return (heading + 360.0 if heading <= -180.0 else heading) + 0.0


class Claims:
    """Which shape item each part belongs to, and which piece of each of its configurations: a part makes one shape item
    and one piece in each configuration of it."""

    def __init__(self):
        self.item, self.piece = {}, {}

    def for_item(self, where, configuration):
        def claim(names, piece_index):
            for name in names:
                item = self.item.setdefault(name, where)
                piece = self.piece.setdefault((name, configuration), piece_index) if item == where else piece_index
                if item != where or piece != piece_index:
                    held = item if item != where else f"piece {piece} of the same configuration"
                    raise DesignError(where, f'takes the part "{name}", which {held} already takes',
                                      "Give each part to one shape item and one piece; narrow a pattern or a region")
        return claim


def item_record(entry, parts, tolerance_mm, claims):
    """(the record of one map item, or None when every part it names is empty; the names of its configurations whose
    every part is empty)."""
    head = {"of": entry["of"], "alliance": entry["alliance"], "copy": entry["copy"], "kind": entry["kind"]}
    if entry["kind"] == "shape":
        made = {}
        for name, how in entry["configurations"].items():
            where = entry["where"] + (f" configuration {name}" if name else "")
            made[name], _ = shape_of(how, parts, where, tolerance_mm, claims.for_item(entry["where"], name))
        if all(v is None for v in made.values()):
            return None, []
        if None in entry["configurations"]:
            head.update(made[None])
        else:
            head["configurations"] = {name: found for name, found in made.items() if found is not None}
    else:
        names, lost = select(entry["select"], parts, entry["where"])
        if not names:
            return None, []
        head["source"] = {"cadParts": names, **({"skippedParts": lost} if lost else {})}
        head.update(point_of(entry, parts, names) if entry["kind"] == "point" else pose_of(entry, parts, names, entry["where"]))
    if "note" in entry:
        head["note"] = entry["note"]
    return head, [name for name, found in made.items() if found is None] if entry["kind"] == "shape" else []


def extract(cad_path, map_path, meter=silent):
    """The field-geometry record for a CAD file and its map. meter hears (items done, items in all)."""
    plan = field_map.read(map_path)
    try:
        found, wanted = digest(cad_path), plan["cad"]["sha256"].lower()
    except OSError as problem:
        raise DesignError(str(cad_path), f"the CAD file cannot be read ({problem.strerror or problem})", "Give the path of the STEP file") from None
    if found != wanted:
        raise DesignError(str(Path(cad_path).name), f"has the SHA-256 {found}, but the map is for the file with {wanted}",
                          "Use the CAD file the map was written for, or update the map's cad block after checking every item")
    try:
        parts = read_parts(cad_path, plan["matrix"])
    except ValueError as problem:
        raise DesignError(str(Path(cad_path).name), str(problem), "Give a STEP file the CAD kernel can read") from None
    for entry in plan["items"]:         # every pattern is checked before anything slow is measured
        for chosen, where in selectors(entry):
            matching(chosen, parts, where)
    claims, items, dropped, used = Claims(), [], [], set()
    for done, entry in enumerate(plan["items"], 1):
        record, empty = item_record(entry, parts, plan["planToleranceMm"], claims)
        key = {"of": entry["of"], "alliance": entry["alliance"], "copy": entry["copy"]}
        dropped += [{**key, **({"configuration": name} if name else {}), "reason": AUTHOR} for name in empty]
        if record is None:
            dropped.append({**key, "reason": AUTHOR})
        else:
            items.append(record)
            sources = [c["source"] for c in record["configurations"].values()] if "configurations" in record else [record["source"]]
            used.update(n for s in sources for n in s["cadParts"])
        meter(done, len(plan["items"]))
    order = lambda row: (row["of"], row["alliance"], row["copy"], row.get("configuration", ""))
    skipped = [{"part": name, "reason": part.reason} for name, part in sorted(parts.items()) if part.reason]
    return {"schema": SCHEMA, "map": Path(map_path).name, "cad": plan["cad"], "transform": plan["transform"],
            "units": {"length": "m", "angle": "deg"}, "planToleranceMm": plan["planToleranceMm"],
            "items": sorted(items, key=order), "skipped": {"parts": skipped, "items": sorted(dropped, key=order)},
            "unmappedParts": sum(1 for name, part in parts.items() if part.held and name not in used)}


def _numbers(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) or isinstance(value, list) and all(map(_numbers, value))


def text(value, indent=0):
    """The record as JSON text, one entry to a line but each list of numbers (a point, an outline, a band) on one line,
    so a reviewer can read the committed record."""
    pad = " " * indent
    if isinstance(value, dict) and value:
        rows = [f"{pad} {json.dumps(key)}: {text(item, indent + 1)}" for key, item in value.items()]
        return "{\n" + ",\n".join(rows) + "\n" + pad + "}"
    if isinstance(value, list) and value and not _numbers(value):
        return "[\n" + ",\n".join(f"{pad} {text(item, indent + 1)}" for item in value) + "\n" + pad + "]"
    return json.dumps(value)
