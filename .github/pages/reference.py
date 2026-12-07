"""Render reference tables from the kernel's JSON Schema and Python type catalog."""

import json
from html import escape
from io import StringIO
from tokenize import OP, generate_tokens

from game_model.explain import ALL_TYPES, field_docs, meaning

DESIGN_TYPES = {
    "group": "A set of solids that move together. A group can be carried by another group.",
    "solid": "A named member of one group, defined by a shape or a referenced STEP solid.",
    "mount": "Records where a member attaches to another solid.",
    "contact": "Records intended contact between two solids over specified poses or motions.",
    "joint": "Defines how a drive can move its group.",
    "motion": "Specifies travel between poses, a direct movement, or an ordered series of motions.",
    "shape": "A shape's kind selects the fields that describe its geometry.",
}
DESIGN_FIELDS = {
    "$schema": "Optional JSON Schema location for editors and validators.",
    "schema": "Identifies the format of the kernel design source.",
    "name": "The design's display name.",
    "units": "The source uses mm for length and kg for mass.",
    "parameters": "Named values that expressions can use in dimensions and placements.",
    "groups": "Named groups whose members move together.",
    "custom": "Declares a custom shape, why the design uses it, and its limits.",
    "solids": "The robot's named geometry. Each solid belongs to a group.",
    "fixtures": "Geometry outside the robot, such as a stand, field element, or game piece.",
    "mounts": "Where a member attaches to another solid.",
    "contacts": "Pairs of solids that are meant to touch.",
    "poses": "Named configurations that place groups.",
    "motions": "Named paths that move one or more groups.",
    "trials": "Named physics trial cases.",
    "pieces": "Game piece shapes and physical properties used in trials.",
    "materials": "Contact properties used by physics trials.",
    "motors": "Motor properties used in drive and voltage calculations.",
    "battery": "The supply's open-circuit voltage and internal resistance.",
    "drives": "Connects motors and transmissions to mechanical joints.",
}
CONCEPT_TYPES = {
    "quantity": "One dimensioned concept quantity or range with its authored unit, epistemic label and basis.",
    "body": "Robot plan-view frame, bumper thickness, vertical envelope and horizontal extension.",
    "drive": "Drivetrain architecture and mobility bounds.",
    "inputPort": "An intake port that acquires game pieces on a named robot face.",
    "storage": "Piece holding capacity and internal transfer latency.",
    "outputPort": "A scoring or passing output port on a named robot face.",
    "rangedOutput": "Ballistic launch parameters for a ranged output port.",
    "placeOutput": "Direct-placement parameters for a placer output port.",
    "endgame": "Optional endgame climb or latch capability.",
}
CONCEPT_FIELDS = {
    "$schema": "Optional JSON Schema location for editors and validators.",
    "schema": "Identifies the format of the kernel robot concept source.",
    "id": "Short lower-case slug identifying this candidate.",
    "name": "Human-readable name for the candidate concept.",
    "basis": "Why this concept exists and what match role or hypothesis it represents.",
    "body": "Physical envelope: frame footprint, bumpers, stowed/max height and reach.",
    "mass": "Estimated or budgeted robot mass range (kg or lb).",
    "drive": "Drivetrain type and mobility bounds (speed, acceleration, yaw rate).",
    "inputs": "Intake ports on named robot faces.",
    "storage": "Piece holding capacity and internal transfer time.",
    "outputs": "Scoring or passing output ports (ranged or direct placement).",
    "endgame": "Optional climb or latch capability.",
    "concurrency": "Whether intake and scoring can run simultaneously.",
}
GAME_TYPES = (
    ("Rules and field", ("Game", "Document", "Source", "Period", "Thing", "Zone", "GeometryItem")),
    ("Supply, scoring and limits", ("Piece", "Supply", "Achievement", "Award", "Limit", "Requirement")),
    ("Match observations and credit", ("Snapshot", "RobotFacts", "PieceFacts", "FieldEvent", "StateFact", "Credit")),
)


def code(value):
    return f"<code>{escape(value)}</code>"


def json_block(value):
    return code_block(json.dumps(value, indent=2, ensure_ascii=False))


def code_block(text):
    return f'<pre tabindex="0"><code>{escape(text)}</code></pre>'


def example_panel(label, block, *, expanded=False):
    opening = " open" if expanded else ""
    return f'<details class="example-panel"{opening}><summary>{label}</summary>{block}</details>'


def record_description(doc):
    """Split a documented JSON object from the surrounding prose, including placeholder shapes."""
    description = " ".join(doc.split())
    before, marker, rest = description.partition(" JSON: ")
    if not marker or not rest.startswith("{"):
        return description, ""
    depth, start = 0, 1
    lines = ["{"]
    for token in generate_tokens(StringIO(rest).readline):
        if token.type != OP:
            continue
        word = token.string
        end = token.end[1]
        if word in ("{", "["):
            depth += 1
        elif word in ("}", "]"):
            depth -= 1
            if depth == 0:
                last = rest[start:token.start[1]].strip()
                if last:
                    lines.append("  " + last)
                lines.append("}")
                after = rest[end:].lstrip(".; ")
                if after.startswith("null "):
                    after = "A " + after
                return " ".join(part for part in (before, after) if part), "\n".join(lines)
        elif word == "," and depth == 1:
            lines.append("  " + rest[start:end].strip())
            start = end
    raise ValueError("A documented JSON shape has no closing brace")


def table(label, headings, rows, css_class=""):
    head = "".join(f'<th scope="col">{escape(heading)}</th>' for heading in headings)
    body = "".join(
        f'<tr><th scope="row">{name}</th>' + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"
        for name, *cells in rows
    )
    classes = f' class="{escape(css_class)}"' if css_class else ""
    return f'<table{classes} aria-label="{escape(label)}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def contents(groups):
    lists = []
    for title, entries in groups:
        links = "".join(f'<li><a href="#{target}">{escape(label)}</a></li>' for target, label in entries)
        lists.append(f'<div><h2>{escape(title)}</h2><ul>{links}</ul></div>')
    return "".join(lists)


def schema_type(node, *, prefix="design", known=None):
    known = DESIGN_TYPES if known is None else known
    if "$ref" in node:
        name = node["$ref"].rsplit("/", 1)[-1]
        return f'<a href="#{prefix}-{name}">{code(name)}</a>' if name in known else code(name)
    if "const" in node:
        return code(json.dumps(node["const"]))
    if "enum" in node:
        return ", ".join(code(json.dumps(value)) for value in node["enum"])
    if "oneOf" in node or "anyOf" in node:
        options = node.get("oneOf") or node["anyOf"]
        return " or ".join(dict.fromkeys(schema_type(option, prefix=prefix, known=known) for option in options))
    kind = node.get("type")
    if kind == "array" and isinstance(node.get("items"), dict):
        return f'array of {schema_type(node["items"], prefix=prefix, known=known)}'
    if kind == "object" and isinstance(node.get("additionalProperties"), dict):
        return f'object keyed by name, values {schema_type(node["additionalProperties"], prefix=prefix, known=known)}'
    return code(kind) if kind else "See schema"


def schema_fields(schema, label, descriptions=None, *, prefix="design", known=None):
    required = set(schema.get("required", []))
    rows = []
    for name, field in schema["properties"].items():
        requirement = ' <span class="required">Required</span>' if name in required else ""
        description = field.get("description") or (descriptions or {}).get(name, "—")
        rows.append((code(name), schema_type(field, prefix=prefix, known=known) + requirement, escape(description)))
    return table(label, ("Field", "Schema type", "Description"), rows)


def concept_reference(schema, example):
    definitions = schema["$defs"]
    samples = {
        "quantity": example["body"]["frameLength"],
        "body": example["body"],
        "drive": example["drive"],
        "inputPort": example["inputs"][0],
        "storage": example["storage"],
        "outputPort": example["outputs"][0],
        "rangedOutput": example["outputs"][0]["ranged"],
        "placeOutput": {
            "standOff": {"min": 50, "max": 200, "unit": "mm", "label": "assumed", "basis": "Placer stand-off band."},
            "headingTolerance": {"value": 10, "unit": "deg", "label": "assumed", "basis": "Placer heading tolerance."},
            "releaseHeight": {"min": 250, "max": 1000, "unit": "mm", "label": "assumed", "basis": "Placer release band."},
        },
        "endgame": {
            "climbTime": {"value": 4.0, "unit": "s", "label": "assumed", "basis": "Endgame climb duration."},
        },
    }
    sections = []
    for name, description in CONCEPT_TYPES.items():
        definition = definitions[name]
        sections.append(
            f'<section id="concept-{name}"><h3>{code(name)}</h3><p>{escape(description)}</p>'
            f'{schema_fields(definition, name, prefix="concept", known=CONCEPT_TYPES)}'
            f'{example_panel("Example JSON", json_block(samples[name]))}</section>'
        )
    sample = {
        "schema": example["schema"],
        "id": example["id"],
        "name": example["name"],
        "body": {"frameLength": example["body"]["frameLength"], "stowedHeight": example["body"]["stowedHeight"]},
        "mass": example["mass"],
        "drive": example["drive"],
    }
    return {
        "contents": contents((
            ("Concept source", (("concept-units", "Units & normalization"), ("concept-fields", "Top-level fields"))),
            ("Nested definitions", tuple((f"concept-{name}", name) for name in CONCEPT_TYPES)),
            ("Examples", (("concept-example", "Turret cycler concept"), ("concept-simulation-ai", "Simulation AI & driver profiles"))),
        )),
        "fields": schema_fields(schema, "Robot concept source fields", CONCEPT_FIELDS, prefix="concept", known=CONCEPT_TYPES),
        "definitions": "".join(sections),
        "example": json_block(sample),
    }


def design_reference(schema, example):
    definitions = schema["$defs"]
    carriage_plate = next(solid for solid in example["solids"] if solid["name"] == "carriage plate")
    samples = {
        "group": example["groups"]["carriage"],
        "solid": carriage_plate,
        "mount": example["mounts"][0],
        "contact": example["contacts"][0],
        "joint": example["drives"]["hoist"]["joint"],
        "motion": example["motions"]["lift"],
        "shape": carriage_plate["shape"],
    }
    sections = []
    for name, description in DESIGN_TYPES.items():
        if name == "shape":
            continue
        definition = definitions[name]
        sections.append(f'<section id="design-{name}"><h3>{code(name)}</h3><p>{escape(description)}</p>'
                        f'{schema_fields(definition, name)}{example_panel("Example JSON", json_block(samples[name]))}</section>')
    shape_rows = []
    for variant in definitions["shape"]["oneOf"]:
        kind = variant["properties"]["kind"]["const"]
        shape_rows.append((code(kind), ", ".join(code(key) for key in variant["required"] if key != "kind")))
    variants = table("Shape variants", ("kind", "Required fields besides kind"), shape_rows)
    sections.append(f'<section id="design-shape"><h3>Shape variants</h3><p>{escape(DESIGN_TYPES["shape"])}</p>'
                    f'{variants}{example_panel("Example JSON", json_block(samples["shape"]))}</section>')
    sample = {
        "schema": example["schema"],
        "groups": {"carriage": example["groups"]["carriage"]},
        "solids": [carriage_plate],
        "poses": {"raised": example["poses"]["raised"]},
    }
    return {
        "contents": contents((
            ("Design source", (("design-phases", "Design phases"), ("design-versions", "Versions and drafts"),
                               ("design-fields", "Top-level fields"))),
            ("Nested definitions", tuple((f"design-{name}", name) for name in DESIGN_TYPES)),
            ("Examples", (("bench", "Bench lifter source"),)),
        )),
        "fields": schema_fields(schema, "Robot design source fields", DESIGN_FIELDS),
        "definitions": "".join(sections),
        "example": json_block(sample),
    }


def game_reference(snapshot, frames, field, result):
    index = [("Game model", (("snapshot-format", "Snapshot format"),))]
    observed = next(frame for frame in frames if frame["events"])
    examples = {}
    for row in snapshot["rows"]:
        examples.setdefault(row["type"], row)
    examples.update({
        "GeometryItem": field["items"][0],
        "Credit": result["readings"][0]["credits"][0],
    })
    sections = []
    for number, (title, types) in enumerate(GAME_TYPES):
        category = f"game-types-{number}"
        index.append((title, tuple((name, name) for name in types)))
        records = []
        for name in types:
            cls = ALL_TYPES[name]
            rows = [
                (code(field), "<code>" + escape(typ).replace("[", "[<wbr>") + "</code>",
                 escape(unit) if unit != "no unit" else "—", escape(doc) or "—")
                for field, typ, unit, doc in field_docs(cls)
            ]
            description, shape = record_description(meaning(cls))
            panel = ""
            if shape:
                panel = example_panel("JSON shape", code_block(shape), expanded=True)
            elif name in examples:
                panel = example_panel("Example JSON", json_block(examples[name]))
            records.append(f'<section id="{name}"><h3>{code(name)}</h3><p>{escape(description)}</p>'
                           f'{table(name + " fields", ("Field", "Python type", "Unit", "Description"), rows, "python-fields")}'
                           f'{panel}</section>')
        sections.append(f'<section class="type-family" id="{category}"><h2>{escape(title)}</h2>{"".join(records)}</section>')
    index.append(("Examples", (("bench", "Rule and input examples"),)))
    award = next(row for row in snapshot["rows"] if row["id"] == "award.lit-shot")
    return {
        "contents": contents(index),
        "format": code(snapshot["format"]),
        "model_version": code(str(snapshot["model_version"])),
        "types": "".join(sections),
        "award": json_block(award),
        "event": json_block({"t": observed["t"], "events": observed["events"]}),
    }
