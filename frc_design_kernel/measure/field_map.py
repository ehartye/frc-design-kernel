"""The map from a field's CAD file to field items: read, checked and made plain. No CAD kernel is needed.

The map (a season's cad.json) says which CAD file it is for, how to turn the file's frame into the field frame, and
which CAD parts make each item. DESIGN.md section 12.6d gives the whole format. Every key is checked, and an unknown
key is refused, so a misspelt one never passes unseen.

The transform is written as the CAD axis each field axis runs along, with its sign, then a shift in millimetres:
{"axes": ["-X", "+Z", "+Y"], "offsetMm": [4000, 1500, -10]} means field x = 4000 - X, y = Z + 1500, z = Y - 10, in
millimetres as every STEP file is read, whatever unit it was written in. A set of axes that mirrors the field (a
left-handed one) or uses one CAD axis twice is refused: no CAD file needs it, and it would swap left and right.
"""
import json
import math
import re
from pathlib import Path

from ..errors import DesignError
from ..source.load import not_a_number

SCHEMA = "frc-design-kernel/field-cad-map@1"
ALLIANCES = ("blue", "red", "none")
SPLITS = ("whole", "convex")
AT = ("centre", "top", "bottom")
PLAN_TOLERANCE_MM = 1.0
CAD_KEYS = {"url", "file", "sha256", "variant", "units", "axes", "apVersion"}
HEX = re.compile(r"[0-9a-fA-F]{64}")


def keys(value, where, required, optional=()):
    """Refuse a value that is not an object, lacks a required key or has a key that is not known."""
    if not isinstance(value, dict):
        raise DesignError(where, "is not an object", "Write it as {...}")
    missing = [k for k in required if k not in value]
    if missing:
        raise DesignError(where, f'has no "{missing[0]}"', f'Add "{missing[0]}"')
    unknown = sorted(set(value) - set(required) - set(optional))
    if unknown:
        raise DesignError(where, f'has the unknown key "{unknown[0]}"', f"Known: {', '.join(sorted({*required, *optional}))}")


def number(value, where, at_least=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DesignError(where, f"is {json.dumps(value)}, not a number", "Write a plain number")
    if at_least is not None and value < at_least:
        raise DesignError(where, f"is {value}, below {at_least}", f"Give {at_least} or more")
    return float(value)


def numbers(value, where, count=None):
    if not isinstance(value, list) or (count is not None and len(value) != count):
        raise DesignError(where, "is not a list" + (f" of {count} numbers" if count else " of numbers"), "Write [a, b, ...]")
    return [number(v, f"{where}[{i}]") for i, v in enumerate(value)]


def text(value, where):
    if not isinstance(value, str) or not value.strip():
        raise DesignError(where, "is not a text", 'Write it as "..."')
    return value


def matrix(transform):
    """The field-from-CAD transform as 12 numbers (three rows of rotation and shift), in millimetres; refuses a
    mirror and an axis used twice."""
    keys(transform, "transform", ("axes", "offsetMm"))
    axes, offset = transform["axes"], numbers(transform["offsetMm"], "transform.offsetMm", 3)
    if not isinstance(axes, list) or len(axes) != 3 or not all(isinstance(a, str) and re.fullmatch(r"[+-][XYZ]", a) for a in axes):
        raise DesignError("transform.axes", f"is {json.dumps(axes)}", 'Give the CAD axis along each field axis x, y, z, as ["-X", "+Z", "+Y"]')
    if len({a[1] for a in axes}) != 3:
        raise DesignError("transform.axes", f"{json.dumps(axes)} uses one CAD axis twice", "Use each of X, Y and Z once")
    rows = [[(1.0 if a[0] == "+" else -1.0) if "XYZ".index(a[1]) == k else 0.0 for k in range(3)] for a in axes]
    (a, b, c), (d, e, f), (g, h, i) = rows
    if a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g) < 0:
        raise DesignError("transform.axes", f"{json.dumps(axes)} mirrors the field (a left-handed set of axes)",
                          "Flip the sign of one axis: a STEP frame is never a mirror of the field frame")
    return tuple(v for row, shift in zip(rows, offset) for v in (*row, shift))


def pattern(value, where):
    """A part-name pattern as a regular expression: * stands for any run of characters, everything else is itself."""
    text(value, where)
    return re.compile(".*".join(re.escape(piece) for piece in value.split("*")), re.DOTALL)


def selector(value, where, optional=()):
    """{"parts": [pattern, ...], "within": {"x": [lo, hi], ...}} made plain: (texts, expressions) and a region in mm."""
    keys(value, where, ("parts",), ("within", *optional))
    if not isinstance(value["parts"], list) or not value["parts"]:
        raise DesignError(f"{where}.parts", "is not a list of part-name patterns", 'Write ["*/Part name", ...]')
    found = {"parts": [(p, pattern(p, f"{where}.parts[{i}]")) for i, p in enumerate(value["parts"])], "within": {}}
    if "within" in value:
        keys(value["within"], f"{where}.within", (), ("x", "y", "z"))
        for axis, span in value["within"].items():
            low, high = numbers(span, f"{where}.within.{axis}", 2)
            if low >= high:
                raise DesignError(f"{where}.within.{axis}", f"runs from {low} to {high}", "Give [low, high] in metres, low first")
            found["within"][axis] = (low * 1000, high * 1000)
    return found


def shape(value, where):
    """A shape's pieces: {"listed": [selector, ...]} or {"grouped": selector, "cutAtMm": [...], "split": ...}."""
    if isinstance(value, dict) and "pieces" in value:
        keys(value, where, ("pieces",))
        if not isinstance(value["pieces"], list) or not value["pieces"]:
            raise DesignError(f"{where}.pieces", "is not a list of pieces", 'Write [{"parts": [...]}, ...]')
        return {"listed": [selector(p, f"{where}.pieces[{i}]") for i, p in enumerate(value["pieces"])]}
    found = {"grouped": selector(value, where, ("cutAt", "split")), "cutAtMm": [], "split": value.get("split", "whole")}
    if "cutAt" in value:
        found["cutAtMm"] = sorted(h * 1000 for h in numbers(value["cutAt"], f"{where}.cutAt"))
    if found["split"] not in SPLITS:
        raise DesignError(f"{where}.split", f'is "{found["split"]}"', f"Use one of: {', '.join(SPLITS)}")
    return found


def configurations(value, where):
    """{configuration name or None: pieces}: one entry when the item names no configurations."""
    if isinstance(value, dict) and "configurations" in value:
        keys(value, where, ("configurations",))
        named = value["configurations"]
        if not isinstance(named, dict) or not named:
            raise DesignError(f"{where}.configurations", "names no configuration", 'Write {"lowered": {...}, "raised": {...}}')
        for name in named:
            text(name, f"{where}.configurations")
        return {name: shape(v, f"{where}.configurations.{name}") for name, v in named.items()}
    return {None: shape(value, where)}


def item(value, where):
    keys(value, where, ("of", "alliance", "copy"), ("shape", "point", "pose", "note"))
    kinds = [k for k in ("shape", "point", "pose") if k in value]
    if len(kinds) != 1:
        raise DesignError(where, "gives " + (" and ".join(kinds) or "none of shape, point and pose"), "Give exactly one of shape, point or pose")
    if value["alliance"] not in ALLIANCES:
        raise DesignError(f"{where}.alliance", f"is {json.dumps(value['alliance'])}", f"Use one of: {', '.join(ALLIANCES)}")
    if isinstance(value["copy"], bool) or not isinstance(value["copy"], int) or value["copy"] < 1:
        raise DesignError(f"{where}.copy", f"is {json.dumps(value['copy'])}", "Give a whole number, 1 or more")
    found = {"of": text(value["of"], f"{where}.of"), "alliance": value["alliance"], "copy": value["copy"], "kind": kinds[0]}
    if "note" in value:
        found["note"] = text(value["note"], f"{where}.note")
    place = f'{where} ("{found["of"]}" {found["alliance"]} {found["copy"]})'
    found["where"] = place
    if kinds[0] == "shape":
        found["configurations"] = configurations(value["shape"], f"{place}.shape")
    elif kinds[0] == "point":
        found["select"] = selector(value["point"], f"{place}.point", ("at",))
        found["at"] = value["point"].get("at", "centre")
        if found["at"] not in AT:
            raise DesignError(f"{place}.point.at", f'is "{found["at"]}"', f"Use one of: {', '.join(AT)}")
    else:
        found["select"] = selector(value["pose"], f"{place}.pose", ("facing",))
        facing = numbers(value["pose"].get("facing"), f"{place}.pose.facing", 3)
        size = math.sqrt(sum(v * v for v in facing))
        if size == 0:
            raise DesignError(f"{place}.pose.facing", "is [0, 0, 0]", "Give a direction in the field frame that the front face looks roughly along")
        found["facing"] = [v / size for v in facing]
    return found


def check_cad(cad):
    keys(cad, "cad", tuple(sorted(CAD_KEYS)), ("limits",))
    for key in sorted(CAD_KEYS - {"apVersion"}):
        text(cad[key], f"cad.{key}")
    if cad["apVersion"] is not None:
        text(cad["apVersion"], "cad.apVersion")
    if not HEX.fullmatch(cad["sha256"]):
        raise DesignError("cad.sha256", "is not 64 hexadecimal digits", "Give the SHA-256 of the STEP file as it comes out of the zip")
    if not isinstance(cad.get("limits", []), list) or not all(isinstance(t, str) for t in cad.get("limits", [])):
        raise DesignError("cad.limits", "is not a list of texts", 'Write ["...", ...]')


def read(path):
    """The checked map from a cad.json file: {"cad", "transform", "matrix", "planToleranceMm", "items": [...]}."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=not_a_number)
    except FileNotFoundError:
        raise DesignError(str(path), "the map file does not exist", "Check the path") from None
    except UnicodeDecodeError:
        raise DesignError(str(path), "is not UTF-8 text", "Save it as UTF-8") from None
    except OSError as problem:
        raise DesignError(str(path), f"cannot be read ({problem.strerror or problem})", "Give the path of a map file you can read") from None
    except json.JSONDecodeError as problem:
        raise DesignError(f"{path.name} line {problem.lineno}", f"is not valid JSON ({problem.msg})", "Look for a missing comma, quote or bracket near that line") from None
    keys(raw, path.name, ("schema", "cad", "transform", "items"), ("planToleranceMm", "notes"))
    if raw["schema"] != SCHEMA:
        raise DesignError(f"{path.name} schema", f'is "{raw["schema"]}"', f'Use "{SCHEMA}"')
    check_cad(raw["cad"])
    if not isinstance(raw["items"], list):
        raise DesignError("items", "is not a list", "Write [{...}, ...]")
    items, seen = [item(v, f"items[{i}]") for i, v in enumerate(raw["items"])], {}
    for found in items:
        key = (found["of"], found["alliance"], found["copy"])
        if key in seen:
            raise DesignError(found["where"], f"uses the same thing, alliance and copy as {seen[key]}", "Give each item its own key")
        seen[key] = found["where"]
    return {"cad": raw["cad"], "transform": raw["transform"], "matrix": matrix(raw["transform"]), "items": items,
            "planToleranceMm": number(raw.get("planToleranceMm", PLAN_TOLERANCE_MM), "planToleranceMm", 0)}
