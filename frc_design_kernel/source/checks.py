"""Checks across a plain design: names exist, nothing is counted twice, nothing loops. Each raises a DesignError."""
import re

from ..errors import DesignError, unknown
from ..motion import ops as motion_ops
from . import motions
from .schema import step
from .sourced import check_sourced, span

FIXTURE_GROUP = "fixtures"


def custom_uses(shape):
    """Every custom shape name used inside a shape entry."""
    if shape.get("kind") == "custom":
        return [shape["use"]]
    inner = [*shape.get("of", []), *shape.get("cut", []), *([shape["from"]] if isinstance(shape.get("from"), dict) else [])]
    return [name for part in inner for name in custom_uses(part)]


def check_solids(design):
    seen = {}
    for section in ("solids", "fixtures"):
        for i, solid in enumerate(design[section]):
            where = step(section, i, solid)
            if re.search(r"\{\w+\}", solid["name"]):
                raise DesignError(where, "the name still has a { } placeholder", 'Add an "each" row that fills it, or remove the braces')
            if solid["name"] in seen:
                raise DesignError(where, f"has the same name as {seen[solid['name']]}", "Give every solid and fixture its own name")
            seen[solid["name"]] = where
            if ("shape" in solid) == ("part" in solid):
                raise DesignError(where, 'needs exactly one of "shape" or "part"', "Draw it with a shape, or take it from a STEP file with a part")
            if "part" in solid and ("file" in solid["part"]) == ("field" in solid["part"]):
                raise DesignError(f"{where} part", 'needs "file" or "field", one of them',
                                  'Give "file" for a part of the design\'s own folder, or "field" for a file of the field folder')
            if section == "fixtures":
                solid.setdefault("group", FIXTURE_GROUP)
            elif "group" not in solid:
                raise DesignError(where, 'is missing "group"', f"Add one of the groups: {', '.join(design['groups'])}")
            if solid["group"] not in design["groups"]:
                raise unknown(where, "group", solid["group"], design["groups"])
            check_mass(solid, design["groups"][solid["group"]], where)
            motion_ops.check(solid.get("place", []), f"{where} place")
    return seen


def check_weight(entry, key, where):
    """A mass or density, plain or sourced, that states its source properly and is not below zero at its low end."""
    if key not in entry:
        return
    check_sourced(entry[key], f"{where} {key}")
    if span(entry[key])[1] < 0:
        raise DesignError(where, f"{key} is negative", "Give zero or more, and an assumed range whose low end is zero or more")


def check_mass(solid, group, where):
    if "massKg" in solid and "densityKgM3" in solid:
        raise DesignError(where, "has both massKg and densityKgM3", "Keep one: a known mass, or a density to weigh the drawn volume")
    for key in ("massKg", "densityKgM3"):
        check_weight(solid, key, where)
        if key in solid and "massKg" in group:
            raise DesignError(where, f'has {key}, but its group "{solid["group"]}" already has one lump massKg',
                              "Remove the mass from the solid or from the group, so nothing is counted twice")


def check_extra_mass(design):
    """Weight with no solid: named once, in a group that holds at least one robot solid, so it has a place to sit."""
    robot, seen = {solid["group"] for solid in design["solids"]}, {}
    for i, entry in enumerate(design["extraMass"]):
        where = step("extraMass", i, entry)
        if entry["name"] in seen:
            raise DesignError(where, f"has the same name as {seen[entry['name']]}", "Give every extra mass its own name")
        seen[entry["name"]] = f"extraMass[{i}]"
        if entry["group"] not in design["groups"]:
            raise unknown(where, "group", entry["group"], design["groups"])
        if entry["group"] not in robot:
            raise DesignError(where, f'the group "{entry["group"]}" holds no robot solid', "Put the weight in a group of the robot, which places it at that group's centre")
        check_weight(entry, "massKg", where)


def check_groups(design):
    groups = design["groups"]
    if design["fixtures"]:
        groups.setdefault(FIXTURE_GROUP, {"role": "fixture"})
    for name, group in groups.items():
        where = f'groups "{name}"'
        check_weight(group, "massKg", where)
        motion_ops.check(group.get("place", []), f"{where} place")
        trail = [name]
        while "carriedBy" in groups[trail[-1]]:
            carrier = groups[trail[-1]]["carriedBy"]
            if carrier not in groups:
                raise unknown(f'groups "{trail[-1]}" carriedBy', "group", carrier, groups)
            if carrier in trail:
                raise DesignError(where, f"is carried in a circle: {' -> '.join([*trail, carrier])}", "Remove one carriedBy so the chain ends at a group nothing carries")
            trail.append(carrier)


def check_custom(design):
    used = {}
    for section in ("solids", "fixtures"):
        for i, solid in enumerate(design[section]):
            for name in custom_uses(solid.get("shape", {})):
                if name not in design["custom"]:
                    raise unknown(step(section, i, solid), "custom shape", name, design["custom"])
                used.setdefault(name, []).append(solid["name"])
    for trial, entry in design["trials"].items():
        for kind, uses in (("force", entry.get("forces", [])), ("criterion", [entry["pass"]["custom"]] if "custom" in entry["pass"] else [])):
            for use in uses:
                if use["use"] not in design["custom"]:
                    raise unknown(f'trials "{trial}"', f"custom {kind}", use["use"], design["custom"])
                if design["custom"][use["use"]].get("kind", "shape") != kind:
                    raise DesignError(f'trials "{trial}"', f'uses "{use["use"]}" as a custom {kind}, but it is registered as another kind',
                                      f'Register it with "kind": "{kind}"')
                used.setdefault(use["use"], []).append(f"trial {trial}")
    for name in design["custom"]:
        if name not in used:
            raise DesignError(f'custom "{name}"', "is registered but no solid uses it", "Remove it, or use it in a shape")
    return used


def check_mounts(design, solids):
    members = {s["name"]: s["group"] for section in ("solids", "fixtures") for s in design[section]}
    for i, mount in enumerate(design["mounts"]):
        where = f"mounts[{i}]"
        if mount["group"] not in design["groups"]:
            raise unknown(where, "group", mount["group"], design["groups"])
        if mount["on"] not in solids:
            raise unknown(f"{where} on", "solid", mount["on"], solids)
        if "member" in mount and members.get(mount["member"]) != mount["group"]:
            raise DesignError(where, f'member "{mount["member"]}" is not a solid of the group "{mount["group"]}"', "Name a solid that belongs to the mounted group")


def check_contacts(design, solids):
    for i, contact in enumerate(design["contacts"]):
        where = f"contacts[{i}]"
        a, b = contact["pair"]
        for name in (a, b):
            if name not in solids:
                raise unknown(where, "solid", name, solids)
        if a == b:
            raise DesignError(where, "names the same solid twice", "A contact is between two different solids")
        for motion in contact.get("during", []):
            if motion not in design["motions"]:
                raise unknown(f"{where} during", "motion", motion, design["motions"])


def check_group_ops(table, where, groups):
    for group, ops in table.items():
        if group not in groups:
            raise unknown(where, "group", group, groups)
        motion_ops.check(ops, f"{where}.{group}")


def check_poses_and_motions(design):
    groups, poses = design["groups"], design["poses"]
    for name, pose in poses.items():
        check_group_ops(pose, f'poses "{name}"', groups)
    for name, motion in design["motions"].items():
        where = f'motions "{name}"'
        motions.check_motion(design, name, motion)
        named = [motion.get("from"), motion.get("to")]
        for pose in [*motion.get("through", []), *(pose for pose in named if isinstance(pose, str))]:
            if pose not in poses:
                raise unknown(where, "pose", pose, poses)
        check_group_ops(motion.get("moves", {}), f"{where} moves", groups)
    motions.check_chains(design)


SOURCED_TABLES = ("pieces", "materials", "motors", "drives")


def check_tables(design, solids):
    for table in SOURCED_TABLES:
        check_sourced(design[table], table)
    motions.check_drives(design)
    for name, drive in design["drives"].items():
        where = f'drives "{name}"'
        for turn in drive.get("turns", []):
            if turn["solid"] not in solids:
                raise unknown(where, "solid", turn["solid"], solids)


def check_adjustments(design):
    for name, entry in design["adjustments"].items():
        where = f'adjustments "{name}"'
        if not entry["range"][0] < entry["range"][1]:
            raise DesignError(where, "its range is not [low, high] with low below high", "Give the two ends the built robot can be set to")
        if entry["input"].startswith("parameters."):
            if entry["input"][len("parameters."):] not in design["parameters"]:
                raise unknown(where, "parameter", entry["input"][len("parameters."):], design["parameters"])
        elif entry["kind"] == "mechanical":
            raise DesignError(where, "a mechanical adjustment must change a design parameter", 'Write its input as "parameters.NAME", so the solids move with it')


def check_interactions(design, solids):
    for name, entry in design["interactions"].items():
        where = f'interactions "{name}"'
        if entry["piece"] not in design["pieces"]:
            raise unknown(where, "piece", entry["piece"], design["pieces"])
        for solid in [*entry["solids"], *entry.get("guides", []), *([entry["pieceSolid"]] if "pieceSolid" in entry else [])]:
            if solid not in solids:
                raise unknown(where, "solid", solid, solids)
        for motion in [*entry.get("motions", []), *([entry["squeezeMotion"]] if "squeezeMotion" in entry else [])]:
            if motion not in design["motions"]:
                raise unknown(where, "motion", motion, design["motions"])
        if "pose" in entry and entry["pose"] not in design["poses"]:
            raise unknown(where, "pose", entry["pose"], design["poses"])


def check_trials(design, solids):
    trials = design["trials"]
    for name, trial in trials.items():
        where = f'trials "{name}"'
        check_sourced(trial.get("flaps", []), f"{where} flaps")
        for label, use in [("piece", trial["piece"]["use"])] + [(f'others "{other["name"]}"', other["use"]) for other in trial.get("others", [])]:
            if use not in design["pieces"]:
                raise unknown(f"{where} {label}", "piece", use, design["pieces"])
        if trial.get("others") and trial.get("betweenPieces") not in design["materials"]:
            raise DesignError(f"{where} betweenPieces", "a trial with more than one piece must name the material of piece against piece",
                              'Add "betweenPieces" with the name of a material')
        for i, surface in enumerate([*trial["surfaces"], *trial.get("flaps", [])]):
            label = f'{where} surface "{surface.get("name", surface.get("solid", i))}"'
            if "hingeMm" not in surface:
                if "solid" in surface and surface["solid"] not in solids:
                    raise unknown(label, "solid", surface["solid"], solids)
                if sum(key in surface for key in ("solid", "segmentsMm", "circleMm")) != 1:
                    raise DesignError(label, 'needs exactly one of "solid", "segmentsMm" or "circleMm"', "Say where the surface is, once")
            if surface["material"] not in design["materials"]:
                raise unknown(label, "material", surface["material"], design["materials"])
            if "drive" in surface and surface["drive"] not in design["drives"]:
                raise unknown(label, "drive", surface["drive"], design["drives"])
        for adjustment in trial.get("adjustments", []):
            if adjustment not in design["adjustments"]:
                raise unknown(where, "adjustment", adjustment, design["adjustments"])
        for drive in [*trial.get("commands", {}), *(s["drive"] for s in trial["surfaces"] if "drive" in s)]:
            if drive not in design["drives"]:
                raise unknown(f"{where} commands", "drive", drive, design["drives"])
            if "radiusMm" not in design["drives"][drive]:
                raise DesignError(where, f'uses the drive "{drive}", which has no "radiusMm" for a surface to run at', 'Give the drive the radius of the surface it runs')
        if "pose" in trial and trial["pose"] not in design["poses"]:
            raise unknown(where, "pose", trial["pose"], design["poses"])
        start = trial["piece"]["start"]
        if ("after" in start) == ("atMm" in start):
            raise DesignError(f"{where} piece.start", 'needs exactly one of "atMm" or "after"', "Give a start point, or the trial whose end state this one starts from")
        trail = [name]
        while "after" in trials[trail[-1]]["piece"]["start"]:
            before = trials[trail[-1]]["piece"]["start"]["after"]
            if before not in trials:
                raise unknown(f'trials "{trail[-1]}" piece.start', "trial", before, trials)
            if before in trail:
                raise DesignError(where, f"starts after itself: {' -> '.join([*trail, before])}", "Give one trial in the chain a start point")
            trail.append(before)


def check_cargo(design, solids):
    cargo = design.get("cargo")
    if cargo is None:
        return
    if cargo["group"] not in design["groups"]:
        raise unknown("cargo", "group", cargo["group"], design["groups"])
    if design["groups"][cargo["group"]]["role"] != "payload":
        raise DesignError('cargo.group', f'group "{cargo["group"]}" must have role "payload"', 'Set its group role to "payload"')
    cap = cargo["capacity"]
    if isinstance(cap, bool) or cap < 1 or int(cap) != cap:
        raise DesignError("cargo.capacity", "must be a whole number >= 1", "Give an integer capacity >= 1")
    cargo["capacity"] = int(cap)
    for key in ("pieceNarrowMm", "pieceVolumeMm3"):
        if cargo[key] <= 0:
            raise DesignError(f"cargo.{key}", "must be greater than 0", "Give a positive number")
    if "packingFactor" in cargo and not (0.0 < cargo["packingFactor"] <= 1.0):
        raise DesignError("cargo.packingFactor", "must lie in (0, 1]", "Give a packing factor like 0.55")
    if "pieceDimensionsMm" in cargo:
        dims = cargo["pieceDimensionsMm"]
        vals = dims if isinstance(dims, list) else list(dims.values())
        if any(v <= 0 for v in vals):
            raise DesignError("cargo.pieceDimensionsMm", "every dimension must be greater than 0", "Give positive dimensions in mm")
    check_weight(cargo, "pieceMassKg", "cargo")
    bays = list(cargo.get("bays") or [])
    if "bayBoxMm" in cargo:
        bays.append(cargo["bayBoxMm"])
    if not bays:
        raise DesignError("cargo", 'must declare "bays" or "bayBoxMm"', 'Add "bays": [{"fromMm": [...], "toMm": [...]}]')
    for i, bay in enumerate(bays):
        if any(abs(a - b) <= 1e-9 for a, b in zip(bay["fromMm"], bay["toMm"])):
            raise DesignError(f"cargo.bays[{i}]", "has zero size along an axis", "Give two corners differing in x, y and z")
    seen_passages = set()
    for i, passage in enumerate(cargo["passages"]):
        pname = passage["name"]
        if pname in seen_passages:
            raise DesignError(f'cargo.passages[{i}]', f'repeats passage name "{pname}"', "Give each passage its own name")
        seen_passages.add(pname)
        for s_name in passage.get("ignoreSolids", ()):
            if s_name not in solids:
                raise unknown(f'cargo.passages[{i}] "{pname}" ignoreSolids', "solid", s_name, solids)
    seen_ports = set()
    for i, port in enumerate(cargo.get("launchPorts") or ()):
        pname = port["name"]
        where = f'cargo.launchPorts[{i}] "{pname}"'
        if pname in seen_ports:
            raise DesignError(f"cargo.launchPorts[{i}]", f'repeats launch port name "{pname}"', "Give each launch port its own name")
        seen_ports.add(pname)
        yaw_lo, yaw_hi = port["yawRangeDeg"]
        if yaw_lo > yaw_hi:
            raise DesignError(f"{where}.yawRangeDeg", f"range [{yaw_lo}, {yaw_hi}] is inverted", "Give [minDeg, maxDeg] with minDeg <= maxDeg")
        el_lo, el_hi = port["elevationRangeDeg"]
        if el_lo > el_hi or el_lo < 0.0 or el_hi > 90.0:
            raise DesignError(f"{where}.elevationRangeDeg", f"range [{el_lo}, {el_hi}] must lie in [0, 90] with min <= max", "Give elevation angles in [0, 90] degrees")
        if "launchSpeedMps" in port:
            speed = port["launchSpeedMps"]
            if isinstance(speed, list):
                if any(v <= 0.0 for v in speed):
                    raise DesignError(f"{where}.launchSpeedMps", "every speed must be greater than 0", "Give positive speeds in m/s")
            else:
                check_weight(port, "launchSpeedMps", f"cargo.launchPorts[{i}]")
                _, s_lo, s_hi = span(speed)
                if s_lo <= 0.0 or s_hi <= 0.0:
                    raise DesignError(f"{where}.launchSpeedMps", "must be greater than 0", "Give a positive speed in m/s")


def check_all(design):
    """Run every check on a plain design. Returns {custom shape name: [solids that use it]}."""
    check_groups(design)
    solids = check_solids(design)
    check_extra_mass(design)
    motions.check_battery(design)
    check_cargo(design, solids)
    used = check_custom(design)
    check_mounts(design, solids)
    check_contacts(design, solids)
    check_tables(design, solids)
    check_adjustments(design)
    check_interactions(design, solids)
    check_trials(design, solids)
    check_poses_and_motions(design)
    return used
