"""The command line. Each command prints plain one-line messages saying what it did."""
import argparse
import json
import math
import sys
import time
from pathlib import Path

from .errors import DesignError
from .source.load import load
from .version import generator


FIELD = 'the folder of field models, for parts named by "field"'


def count(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def summary(design):
    data = design.data
    parts = [count(len(data["solids"]), "solid"), count(len(data["fixtures"]), "fixture"), count(len(data["groups"]), "group"),
             count(len(data["poses"]), "pose"), count(len(data["motions"]), "motion"), count(len(design.custom_used), "custom shape")]
    return ", ".join(parts)


def write(folder, name, record):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    (out / name).write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8", newline="\n")


def others(folder, name, key):
    """The entries already in a record file in the folder: those a run of only some of them leaves as they are."""
    path = Path(folder) / name
    return json.loads(path.read_text(encoding="utf-8")).get(key, {}) if path.is_file() else {}


def validate(args):
    from .builder import placement      # placements need no CAD kernel
    design = load(args.source, field=args.field)
    placement.check_motions(design.data)
    print(f'OK "{design.data["name"]}": {summary(design)}. Nothing was built.')


def build(args):
    from .builder.assembly import build as build_assembly    # the CAD kernel is needed only from here on
    from .builder.export import export
    design = load(args.source, field=args.field)
    record = export(build_assembly(design), args.out, args.pose)
    written = [name for name in record["files"].values() if name] + ["manifest.json"]
    pose = f'at the pose "{args.pose}"' if args.pose else "as drawn"
    print(f'Built "{design.data["name"]}" {pose}: {summary(design)}.')
    for row in record["custom"]:
        print(f'Custom shape "{row["name"]}" ({row["file"]}, {count(row["lines"], "line")}) is used by {count(len(row["usedBy"]), "solid")}.')
    unweighed = len(record["mass"]["unweighed"])
    print(f'Robot mass {record["mass"]["totalKg"]:.3f} kg' + (f'; {count(unweighed, "solid")} with no mass.' if unweighed else "."))
    print(f'Wrote {", ".join(written)} to {args.out}.')


def clearance_facts(job, found):
    nearest = found["closest"]
    near = [f'closest {nearest["pair"][0]} and {nearest["pair"][1]} at {nearest["gapMm"]:.3f} mm'] if nearest else []
    settled = [f'{count(len(found["unresolved"]), "pair")} not settled'] if "motion" in job else []
    return "; ".join([*near, f'{count(len(found["closer"]), "pair")} closer than the gap', *settled])


FACTS = {
    "clearance": clearance_facts,
    "reach": lambda job, found: (f'reached, {found["gapMm"]:.3f} mm at t = {found["t"]:.3f}' if found["reached"]
                                 else f'not reached; closest {found["gapMm"]:.3f} mm at t = {found["t"]:.3f}'),
    "indentation": lambda job, found: f'deepest {found["deepestMm"]:.3f} mm at t = {found["t"]:.3f}' + ("; deeper than the limit" if found["deeperThanLimit"] else ""),
    "withdrawal": lambda job, found: f'the moved solids end {found["smallestBoxGapMm"]:.3f} mm from the rest, box to box',
    "attachment": lambda job, found: (f'{count(len(found["notConnectedToBase"]), "solid")} not connected to the base; '
                                      f'{count(len(found["fixturesOffFloor"]), "fixture")} off the floor'),
    "mass": lambda job, found: f'{found["totalKg"]:.3f} kg' + (f'; {count(len(found["unweighed"]), "solid")} with no mass' if found["unweighed"] else ""),
    "cargo": lambda job, found: (f'capacity {found["capacity"]} (est {found["packedCapacityEstimate"]}), '
                                 f'clear {found["clearVolumeM3"]:.4f} m3, {"ok" if found["ok"] else "FAILED"}'),
    "electrical": lambda job, found: "; ".join(
        [f'{name} {drive["currentA"]["range"][1]:.1f} A per motor at most' + (" (clamped at its limit)" if drive["clamped"] else "")
         for name, drive in found["drives"].items()]
        + [f'bus {found["bus"]["volts"]["range"][0]:.2f} to {found["bus"]["volts"]["range"][1]:.2f} V under {found["bus"]["loadA"]["range"][1]:.1f} A at most'
           if found["bus"] else "no battery, so no bus voltage"]),
}


def job_line(entry):
    """One line per finished job: what it found, and for a clearance limited to named solids what it left out."""
    held, label = entry["record"], entry["id"]
    facts = FACTS[held["job"]["kind"]](held["job"], held["result"])
    if "focus" in held:
        total, left = held["counts"]["pairs"], held["counts"]["notInFocus"]
        print(f'{label}, pairs with {", ".join(held["focus"])}: {total - left} of {count(total, "pair")} measured; {facts}.')
    else:
        print(f"{label}: {facts}.")


def measure(args):
    from .measure import records, run, summary as measures    # the CAD kernel is needed only from here on
    design = load(args.source, field=args.field)
    part = bool(args.motion or args.pose)
    motions, poses = ((args.motion or []), (args.pose or [])) if part else (None, None)
    jobs = measures.design_jobs(design.data, args.min_gap, args.touch_gap, args.floor_z, args.ignore, args.depth, args.near, motions, poses)
    with run.Bench(design, args.workers) as bench:
        if args.focus:
            records.answers(bench, [job for job in jobs if job["kind"] == "clearance"], args.focus, job_line)
            print("Nothing was written: a measurement of named solids never replaces a full one.")
            return
        if args.adjustment and not args.extremes:
            return extremes(args, bench, motions, poses)
        folder = Path(args.out) / records.FOLDER
        print(f'Measuring "{design.data["name"]}": {count(len(jobs), "job")} against a gap of {args.min_gap:g} mm, touching within {args.touch_gap:g} mm.')
        entries = records.record(bench, jobs, args.out, job_line)
        if args.extremes:
            extremes(args, bench, motions, poses)
    print(f'Wrote {count(len(entries), "job record")} to {folder}.')


def extremes(args, bench, motions, poses):
    """Clearance at both ends of every mechanical adjustment, or of those named, written to adjustments.json."""
    from .measure.extremes import at_extremes
    found = at_extremes(bench, args.min_gap, args.depth, motions, poses, args.adjustment)
    for name, entry in found.items():
        for row in entry["settings"]:
            closer = sum(len(m["closer"]) for m in row["motions"].values()) + sum(len(p["closer"]) for p in row["poses"])
            print(f'Adjustment "{name}" at {row["setting"]:g}: {count(closer, "pair")} closer than the gap over the motions and poses measured.')
    if motions is not None or poses is not None:
        print("Not written: only part of the motions and poses was measured at the ends.")
        return
    kept = others(args.out, "adjustments.json", "adjustments") if args.adjustment else {}
    write(args.out, "adjustments.json", {"schema": "frc-design-kernel/adjustments@2", "generator": generator(), "adjustments": {**kept, **found}})
    print(f"Wrote adjustments.json to {args.out}.")


def screen(args):
    from .builder.assembly import build as build_assembly    # the CAD kernel is needed only from here on
    from .measure.screen import facts
    from .trials import ready
    design = load(args.source, field=args.field)
    assembly = build_assembly(design)
    names = args.interaction or list(design.data["interactions"])
    record = {"schema": "frc-design-kernel/screen@1", "generator": generator(), "design": {"name": design.data["name"], "source": design.path.name},
              "interactions": {name: facts(assembly, name) for name in names}, "readyFor3d": ready.report(assembly)}
    for name, found in record["interactions"].items():
        piece = found["piece"]
        uneven = [f'{solid} by {row["largestDifferenceMm"]:.2f} mm' if row["largestDifferenceMm"] else f"{solid} (it ends inside the width)"
                  for solid, row in found["sections"].items() if row["largestDifferenceMm"] or row["notCutAtLevelsMm"]]
        loose = sum(1 for hold in found["sidewaysHold"] for side in ("plus", "minus") if hold[side] is None)
        ratio = found["squeeze"]["ratio"]
        print(f'Interaction "{name}": the piece "{piece["name"]}" is a {piece["class"]}; sections differ across its width for '
              f'{", ".join(uneven) if uneven else "no solid"}; {count(loose, "side")} unguided; {count(len(found["mechanismOutOfPlane"]), "movement")} out of the plane; '
              f'{count(found["piecesAtOnce"], "piece")} at once; squeeze {"not known" if ratio is None else f"{ratio:.1%} of its thickness"}; '
              f'{count(len(found["notRigid"]), "solid")} not rigid.')
    found = record["readyFor3d"]
    print(f'For a 3D engine: {count(len(found["concaveWithNoBreakdown"]), "trial solid")} concave with no convex breakdown; '
          f'{count(len(found["solidsWithNoMass"]), "solid")} with no mass; {count(len(found["groupsNotOneHingeOrSlider"]), "moving group")} not one hinge or slider; '
          f'{count(len(found["drivesNotOnASolid"]), "drive")} not on a solid; {count(len(found["surfacesNotFromSolids"]), "trial surface")} not from a solid.')
    if args.out:
        write(args.out, "screen.json", record)
        print(f"Wrote screen.json to {args.out}.")


def announce(cost):
    print(f'Campaign: {count(len(cost["trials"]), "trial")}, at most {count(cost["runs"], "run")} and {cost["steps"]} steps, about {cost["aboutSeconds"]:g} s.')


def trials(args):
    from .trials import campaign    # the CAD kernel is needed only from here on
    design = load(args.source, field=args.field)
    if args.estimate:
        announce(campaign.estimate(design, args.trial or None))
        return
    began = time.perf_counter()
    record = campaign.run_campaign(design, args.trial or None, args.max_steps, args.workers or 1, announce)
    spent = time.perf_counter() - began
    for name, found in record["trials"].items():
        control = "no control" if found["control"] is None else ("control rejected" if found["control"]["rejected"] else "control NOT rejected")
        held = sum(1 for r in found["ranges"] if r["held"])
        cover = [row for row in found["coverage"] if row["someSettingPassesEach"]]
        steps = "half step agrees" if found["stepComparison"]["converged"] else "half step differs"
        first = found["sensitivity"][0]["input"] if found["sensitivity"] else "none"
        print(f'Trial "{name}": {found["result"]}. Nominal outcome "{found["nominal"]["outcome"]}"; {control}; '
              f'{held} of {count(len(found["ranges"]), "input")} held across its range; {steps}; most sensitive to {first}'
              + (f'; {len(cover)} of {count(len(found["coverage"]), "input-adjustment pair")} covered.' if found["coverage"] else "."))
    kept = others(args.out, "trials.json", "trials") if args.trial else {}
    record["trials"] = {**kept, **record["trials"]}
    write(args.out, "trials.json", record)
    print(f'Ran {count(record["cost"]["runs"], "run")} and {record["cost"]["stepsRun"]} steps in {spent:.1f} s. Wrote trials.json to {args.out}'
          + (", keeping the trials that were not run." if kept else "."))


def piece_geometry(args):
    from .measure import piece_geometry as geometry    # the CAD kernel is needed only from here on
    out = Path(args.out)
    if out.resolve() == Path(args.source).resolve():
        raise DesignError(str(out), "is the pieces file itself, so the record would be written over it", "Give --out another file")
    record = geometry.measure(geometry.read(args.source), args.linear_mm, args.angular_rad)
    try:
        write(out.parent, out.name, record)
    except OSError as problem:
        raise DesignError(str(out), f"the record cannot be written there ({problem.strerror or problem})",
                          "Give --out as a file path in a folder you can write to") from None
    failed = 0
    for name, found in record["shapes"].items():
        if not found["ok"]:
            failed += 1
            print(f"Error: {DesignError(**found['error'])}", file=sys.stderr)
            continue
        bore = found["bore"]
        print(f'Piece "{name}": {found["symmetry"]["class"]}, {found["volumeMm3"]:.0f} mm3, hull of {count(len(found["hullMm"]), "corner")} '
              f'grown {found["hullToleranceMm"]:g} mm' + (f'; a through-bore {bore["diameterMm"]:g} mm across.' if bore else "."))
    print(f'Measured {len(record["shapes"]) - failed} of {count(len(record["shapes"]), "shape")}. Wrote {out}.')
    return 1 if failed else 0


def list_parts(args, fields):
    """Every part of the CAD file, tab-separated, with a rough box in the file's own frame: what a map is written from."""
    if args.map or args.out:
        raise DesignError("--list-parts", "reads only the CAD file, so a map or an out file is not used", "Leave out --map and --out")
    print(f"Reading {Path(args.cad).name}; a whole field takes about a quarter of a minute.", file=sys.stderr)
    try:
        sha, rows = fields.part_list(args.cad)
    except (OSError, ValueError) as problem:
        raise DesignError(str(args.cad), f"cannot be read as a STEP file ({problem})", "Give the path of the STEP file") from None
    print(f"# {Path(args.cad).name}: {count(len(rows), 'part')}, {sum(1 for _, box, _ in rows if box is None)} empty; "
          f"SHA-256 {sha}; read with {fields.kernel_version()}")
    print("# Rough boxes in the file's own frame, in millimetres; a box may stand a little outside a curved face.")
    print("\t".join(["part", "xmin", "ymin", "zmin", "xmax", "ymax", "zmax", "empty"]))
    for name, box, why in rows:
        cells = [f"{round(v, 1) + 0.0:.1f}" for v in box] if box else [""] * 6
        print("\t".join([name.translate({9: " ", 10: " ", 13: " "}), *cells, why]))


def field_geometry(args):
    from .measure import field_geometry as fields    # the CAD kernel is needed only from here on
    if args.list_parts:
        return list_parts(args, fields)
    if not (args.map and args.out):
        raise DesignError("field-geometry", "needs --map and --out to extract", "Give both, or give --list-parts to list the CAD file's parts")
    out = Path(args.out)
    for given, what in ((args.map, "map"), (args.cad, "CAD file")):
        if out.resolve() == Path(given).resolve():
            raise DesignError(str(out), f"is the {what} itself, so the record would be written over it", "Give --out another file")
    print(f"Checking and reading {Path(args.cad).name} with {fields.kernel_version()} (note it in the map); a whole field can take a minute.")
    record = fields.extract(args.cad, args.map, lambda done, of: print(f"{done} of {count(of, 'item')} extracted."))
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(fields.text(record) + "\n", encoding="utf-8", newline="\n")
    except OSError as problem:
        raise DesignError(str(out), f"the record cannot be written there ({problem.strerror or problem})",
                          "Give --out as a file path in a folder you can write to") from None
    kinds = [item["kind"] for item in record["items"]]
    pieces = sum(len(item["pieces"]) if "pieces" in item else sum(len(c["pieces"]) for c in item.get("configurations", {}).values())
                 for item in record["items"])
    skipped = record["skipped"]
    print(f'Extracted {count(len(kinds), "item")}: {count(kinds.count("shape"), "shape")} in {count(pieces, "piece")}, '
          f'{count(kinds.count("point"), "point")} and {count(kinds.count("pose"), "pose")}. '
          f'{count(len(skipped["parts"]), "part")} and {count(len(skipped["items"]), "item")} skipped; '
          f'{count(record["unmappedParts"], "part")} named by no item. Wrote {out}.')


def season_pack_cmd(args):
    from game_model.installed import names as installed_names
    from . import season_packs as sp
    if args.pack_cmd == "build":
        res = sp.build_packs_from_dir(Path(args.seasons_dir), Path(args.out), args.season or None)
    elif args.pack_cmd == "install":
        res = sp.install_pack(Path(args.source), Path(args.into) if args.into else None, args.sha256)
    elif args.pack_cmd == "verify":
        res = {"packs": sp.verify_installed_packs(Path(args.into) if args.into else None, args.season or None)}
    else:
        res = {"seasons": installed_names(), "installDir": str(sp.default_install_dir())}
    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    elif args.pack_cmd == "build":
        print(f"Built {count(len(res['packs']), 'season pack')} in {args.out}.")
    elif args.pack_cmd == "install":
        print(f"Installed season pack {res['season']} to {res['directory']}.")
    elif args.pack_cmd == "verify":
        print(f"Verified {count(len(res['packs']), 'installed season pack')}.")
    else:
        print("\n".join(res["seasons"]) if res["seasons"] else "No season packs installed.")


def field_assets_cmd(args):
    from .measure import field_assets as assets
    if args.asset_cmd == "viewer-cache":
        res = assets.ensure_cached_viewer_glb(
            map_path=Path(args.map) if args.map else None,
            season_name=args.season,
            cache_dir=Path(args.cache_dir) if args.cache_dir else None,
            cad_file=Path(args.cad_file) if args.cad_file else None,
            linear_mm=args.linear_mm,
            angular_rad=args.angular_rad,
            min_solid_mm=args.min_solid_mm,
            force=args.force,
        )
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            src = "glb cache" if res["glbCacheHit"] else ("step cache" if res["cacheHit"] else "download")
            print(f"Cached viewer field GLB from {src} at {res['glbPath']}.")
        return
    res = assets.hydrate_field_assets(
        map_path=Path(args.map) if args.map else None,
        season_name=args.season,
        out_dir=Path(args.out),
        cache_dir=Path(args.cache_dir) if args.cache_dir else None,
        cad_file=Path(args.cad_file) if args.cad_file else None,
        fmt=args.format,
        linear_mm=args.linear_mm,
        angular_rad=args.angular_rad,
        item_patterns=args.item or None,
        extract_geometry_out=Path(args.extract_geometry) if args.extract_geometry else None,
        combined_only=args.combined_only,
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        src = "cache" if res["cacheHit"] else "download"
        print(f"Hydrated {count(len(res['items']), 'field mesh item')} from {src} into {args.out}.")


def season_compat(args):
    from .trials.season_compatibility import run_cli as run_season_compat

    argv = [args.season]
    if args.field_dir:
        argv.extend(["--field-dir", args.field_dir])
    if args.no_smoke:
        argv.append("--no-smoke")
    if args.as_json:
        argv.append("--json")
    if args.strict:
        argv.append("--strict")
    return run_season_compat(argv)


def _add_pack_and_asset_commands(commands):
    packs = commands.add_parser("season-pack", help="build, install, verify or list decoupled season packs")
    psub = packs.add_subparsers(dest="pack_cmd", required=True)
    pb = psub.add_parser("build", help="build deterministic .pack.zip archives from season folders")
    pb.add_argument("--seasons-dir", required=True, help="directory containing <season>/snapshot.json folders")
    pb.add_argument("--season", action="append", default=[], help="season name to pack (default: all)")
    pb.add_argument("--out", required=True, help="output directory for .pack.zip files and index.json")
    pb.add_argument("--json", action="store_true", help="print JSON output")
    pb.set_defaults(run=season_pack_cmd)
    pi = psub.add_parser("install", help="verify and install a .pack.zip archive or season folder")
    pi.add_argument("source", help="path to a .pack.zip archive or season pack directory")
    pi.add_argument("--into", help="install root directory (default: <sys.prefix>/share/game_model/seasons)")
    pi.add_argument("--sha256", help="expected SHA-256 digest of the .pack.zip archive")
    pi.add_argument("--json", action="store_true", help="print JSON output")
    pi.set_defaults(run=season_pack_cmd)
    pv = psub.add_parser("verify", help="verify installed season packs against digests and model versions")
    pv.add_argument("--into", help="install root directory")
    pv.add_argument("--season", action="append", default=[], help="season name to verify (default: all)")
    pv.add_argument("--json", action="store_true", help="print JSON output")
    pv.set_defaults(run=season_pack_cmd)
    pl = psub.add_parser("list", help="list installed season packs")
    pl.add_argument("--json", action="store_true", help="print JSON output")
    pl.set_defaults(run=season_pack_cmd)

    compat = commands.add_parser("season-compat", help="audit season compatibility across simulation capabilities")
    compat.add_argument("season", help="installed season name, season directory, or snapshot.json path")
    compat.add_argument("--field-dir", metavar="DIR", help="override field geometry directory")
    compat.add_argument("--no-smoke", action="store_true", help="skip kinematic micro-rehearsal smoke check")
    compat.add_argument("--json", action="store_true", dest="as_json", help="print JSON report")
    compat.add_argument("--strict", action="store_true", help="exit 1 on warnings as well as failures")
    compat.set_defaults(run=season_compat)

    assets = commands.add_parser("field-assets", help="hydrate local 3D visual field meshes from publisher STEP CAD")
    asub = assets.add_subparsers(dest="asset_cmd", required=True)
    ah = asub.add_parser("hydrate", help="download/verify STEP CAD and emit local 3D visual meshes (.glb/.obj)")
    src_grp = ah.add_mutually_exclusive_group(required=True)
    src_grp.add_argument("--season", help="installed season name whose field/cad.json to hydrate")
    src_grp.add_argument("--map", help="path to a season field cad.json map")
    ah.add_argument("--out", required=True, help="output directory for meshes and manifest.json")
    ah.add_argument("--cache-dir", help="private STEP cache directory (default: ~/.cache/frc-design-kernel/field-cache)")
    ah.add_argument("--cad-file", help="optional local STEP or ZIP file instead of downloading cad.url")
    ah.add_argument("--format", choices=("glb", "obj", "both"), default="glb", help="visual mesh format (default: glb)")
    ah.add_argument("--linear-mm", type=above_zero, default=2.5, help="mesh linear deflection in mm (default: 2.5)")
    ah.add_argument("--angular-rad", type=above_zero, default=0.35, help="mesh angular deflection in rad (default: 0.35)")
    ah.add_argument("--item", action="append", default=[], help="optional item glob filter (repeatable)")
    ah.add_argument("--extract-geometry", help="optional path to also emit extracted.json")
    ah.add_argument("--combined-only", action="store_true", help="skip per-item mesh files and emit only the combined mesh")
    ah.add_argument("--json", action="store_true", help="print JSON manifest")
    ah.set_defaults(run=field_assets_cmd)

    av = asub.add_parser("viewer-cache", help="ensure a cached viewer-decimated combined .glb in the private field cache")
    vsrc = av.add_mutually_exclusive_group(required=True)
    vsrc.add_argument("--season", help="installed season name whose field/cad.json to hydrate")
    vsrc.add_argument("--map", help="path to a season field cad.json map")
    av.add_argument("--cache-dir", help="private STEP and viewer GLB cache directory (default: ~/.cache/frc-design-kernel/field-cache)")
    av.add_argument("--cad-file", help="optional local STEP or ZIP file instead of downloading cad.url")
    av.add_argument("--linear-mm", type=above_zero, default=12.0, help="mesh linear deflection in mm (default: 12.0)")
    av.add_argument("--angular-rad", type=above_zero, default=0.65, help="mesh angular deflection in rad (default: 0.65)")
    av.add_argument("--min-solid-mm", type=non_negative, default=15.0, help="skip solids smaller than this box size in mm (default: 15.0)")
    av.add_argument("--force", action="store_true", help="rebuild the cached viewer GLB even when the header matches")
    av.add_argument("--json", action="store_true", help="print JSON result")
    av.set_defaults(run=field_assets_cmd)


def above_zero(text):
    """A finite number greater than 0, for the meshing flags; anything else is a usage error."""
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not (math.isfinite(value) and value > 0):
        raise argparse.ArgumentTypeError(f"must be a finite number greater than 0, not {text}")
    return value


def non_negative(text):
    """A finite number >= 0, for size-filter flags; anything else is a usage error."""
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not (math.isfinite(value) and value >= 0):
        raise argparse.ArgumentTypeError(f"must be a finite number >= 0, not {text}")
    return value


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):     # a name the console's code page cannot write is escaped, not a crash
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    made = generator()
    parser = argparse.ArgumentParser(prog="python -m frc_design_kernel", description="Build, measure and try a preliminary robot design from a design source.")
    parser.add_argument("--version", action="version", version=f"{made['library']} {made['version']} (commit {made['commit'] or 'unknown'})")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("validate", help="check a design source without building it")
    check.add_argument("source", help="the design source JSON file")
    check.add_argument("--field", metavar="DIR", help=FIELD)
    check.set_defaults(run=validate)
    make = commands.add_parser("build", help="build the solids and write the STEP files and the manifest")
    make.add_argument("source", help="the design source JSON file")
    make.add_argument("--out", required=True, help="the folder to write into")
    make.add_argument("--pose", help="the named pose to export (default: as drawn)")
    make.add_argument("--field", metavar="DIR", help=FIELD)
    make.set_defaults(run=build)
    gauge = commands.add_parser("measure", help="measure clearance, attachment and mass, one job record each under measurements/")
    gauge.add_argument("source", help="the design source JSON file")
    gauge.add_argument("--out", help="the folder to write into")
    gauge.add_argument("--field", metavar="DIR", help=FIELD)
    gauge.add_argument("--motion", action="append", metavar="NAME", help="measure only this motion; may be repeated")
    gauge.add_argument("--pose", action="append", metavar="NAME", help="measure only this pose; may be repeated")
    gauge.add_argument("--min-gap", type=float, default=0.0, help="the gap in mm to test every pair against (default 0)")
    gauge.add_argument("--touch-gap", type=float, default=0.0, help="how near in mm two surfaces count as touching (default 0)")
    gauge.add_argument("--floor-z", type=float, default=0.0, help="the height of the floor in mm (default 0)")
    gauge.add_argument("--ignore", action="append", default=[], metavar="SOLID", help="a solid to leave out of the attachment record; may be repeated")
    gauge.add_argument("--workers", type=int, help="worker processes (default: half the cores)")
    gauge.add_argument("--depth", type=int, default=9, help="how many times the search may halve the stroke (default 9)")
    gauge.add_argument("--near", type=float, default=0.0, help="also keep the rows of pairs that may come within this many mm of the gap "
                       "(default 0: only pairs closer than the gap, or not settled)")
    gauge.add_argument("--extremes", action="store_true", help="also measure every motion and pose at both ends of every mechanical adjustment, "
                       "and write adjustments.json")
    gauge.add_argument("--adjustment", action="append", metavar="NAME", help="measure only both ends of this adjustment (with --extremes, beside the jobs); "
                       "may be repeated")
    gauge.add_argument("--focus", action="append", metavar="SOLID", help="measure only the clearance of pairs with this solid in them, print it and write "
                       "nothing; may be repeated")
    gauge.set_defaults(run=measure)
    sieve = commands.add_parser("screen", help="report plain facts about each interaction: is it the same in every section?")
    sieve.add_argument("source", help="the design source JSON file")
    sieve.add_argument("--out", help="the folder to write screen.json into")
    sieve.add_argument("--interaction", action="append", metavar="NAME", help="an interaction to report (default: all); may be repeated")
    sieve.add_argument("--field", metavar="DIR", help=FIELD)
    sieve.set_defaults(run=screen)
    attempt = commands.add_parser("try", help="run the design's physics trials and write trials.json")
    attempt.add_argument("source", help="the design source JSON file")
    attempt.add_argument("--out", help="the folder to write into")
    attempt.add_argument("--field", metavar="DIR", help=FIELD)
    attempt.add_argument("--trial", action="append", default=[], metavar="NAME", help="a trial to run, with any it starts after (default: all); may be repeated")
    attempt.add_argument("--max-steps", type=int, help="refuse a campaign whose estimate is above this many steps")
    attempt.add_argument("--workers", type=int, help="worker processes for the runs (default 1)")
    attempt.add_argument("--estimate", action="store_true", help="print the cost and stop")
    attempt.set_defaults(run=trials)
    geometry = commands.add_parser("piece-geometry", help="measure each game piece's shape on its own: bounds, symmetry, hull and bore")
    geometry.add_argument("source", help='a JSON file holding a "pieces" block, as in a design source')
    geometry.add_argument("--out", required=True, help="the JSON file to write the record to")
    geometry.add_argument("--linear-mm", type=above_zero, default=0.2, help="the mesh's linear deflection for the hull, in mm (default 0.2)")
    geometry.add_argument("--angular-rad", type=above_zero, default=0.3, help="the mesh's angular deflection for the hull, in radians (default 0.3)")
    geometry.set_defaults(run=piece_geometry)
    fields = commands.add_parser("field-geometry", help="turn a field's CAD file into field items through its map: convex pieces with "
                                 "height bands, points and poses")
    fields.add_argument("--cad", required=True, help="the field's STEP file, as it comes out of its zip")
    fields.add_argument("--map", help="the map from CAD parts to field items (cad.json)")
    fields.add_argument("--out", help="the JSON file to write the record to")
    fields.add_argument("--list-parts", action="store_true", help="list every part of the CAD file with a rough box, to write a map from")
    fields.set_defaults(run=field_geometry)
    _add_pack_and_asset_commands(commands)
    args = parser.parse_args(argv)
    if args.command == "try" and not (args.out or args.estimate):
        parser.error("try needs --out DIR, or --estimate")
    if args.command == "measure" and bool(args.out) == bool(args.focus):
        parser.error("measure --focus writes nothing, so it takes no --out" if args.focus else "measure needs --out DIR, or --focus SOLID")
    if args.command == "measure" and args.focus and (args.extremes or args.adjustment):
        parser.error("measure --focus is for the motions and poses as drawn, not for the ends of an adjustment")
    try:
        return args.run(args) or 0    # a command that writes its record despite failures returns 1 itself
    except DesignError as problem:
        print(f"Error: {problem}", file=sys.stderr)
        return 1
