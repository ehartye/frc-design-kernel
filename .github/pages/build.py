"""Build the static model reference and its invented kernel examples."""

import argparse
import json
import os
import sys
from html import escape
from pathlib import Path
from shutil import copyfile
from string import Template

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))  # use the kernel and invented fixture from this checkout
os.environ.setdefault("FRC_SEASON_PACKS", str(ROOT / "seasons"))

from frc_design_kernel import build, generator, load, load_concept, lower_concept_to_design
from frc_design_kernel.builder.manifest import manifest, tidy
from frc_design_kernel.measure.mass import roll_up
from game_model.geometry import read_geometry
from game_model.referee import Referee
from game_model.snapshots import write_snapshot
from reference import concept_reference, design_reference, game_reference
from rules_browser import write_browser
from tests.game_model import referee_yard as yard

PAGES = {
    "index": ("Data model reference", "Overview"),
    "game-rules": ("Game rules model", "Game rules"),
    "rules-browser": ("Rules browser", "Rules browser"),
    "robot-concept": ("Robot concept model", "Robot concept"),
    "robot-design": ("Robot design model", "Robot design"),
}


def write_json(path, body):
    path.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def match_frames(on_switch):
    """Play the same reported shot. Only the partner's switch position changes."""
    partner = {"B1": yard.robot("B1", 0.6, -2.9)} if on_switch else {}
    shot = yard.orb_event(12, mouth="thing.target-mouth blue 1", by="B2")
    return [
        yard.full(0),
        yard.full(11, partner),
        yard.full(12, partner, pieces={"o1": yard.orb(6.0, -2.0)}, events=[shot]),
        yard.full(60),
    ]


def write_game(out):
    """Publish the invented native snapshot, field, observations and referee answers."""
    field = out / "field"
    field.mkdir(parents=True)
    write_json(field / "authored.json", yard.authored())
    write_json(field / "extracted.json", yard.EXTRACTED)
    season = yard.season()
    write_snapshot(season, out / "snapshot.json")
    referee = Referee(season, read_geometry(field))
    for case in ("on", "off"):
        snapshots = match_frames(case == "on")
        write_json(out / f"{case}-observations.json", snapshots)
        write_json(out / f"{case}-result.json", referee.run(snapshots))


def write_concept(out):
    """Publish the concept schema, invented example concept and lowered design@1 starter."""
    out.mkdir(parents=True)
    source = ROOT / "examples" / "concept" / "turret-cycler.json"
    copyfile(source, out / "turret-cycler.json")
    copyfile(ROOT / "frc_design_kernel" / "source" / "concept.schema.json", out / "concept.schema.json")
    concept = load_concept(source)
    write_json(out / "turret-cycler-lowered.json", lower_concept_to_design(concept))


def write_robot(out):
    """Build the invented lifter and expose each posed manifest and mass result."""
    out.mkdir(parents=True)
    source = ROOT / "examples" / "lifter" / "design.json"
    copyfile(source, out / "design.json")
    copyfile(ROOT / "frc_design_kernel" / "source" / "design.schema.json", out / "design.schema.json")
    assembly = build(load(source))
    for pose in ("lowered", "raised"):
        write_json(out / f"{pose}-manifest.json", manifest(assembly, pose))
        write_json(out / f"{pose}-mass.json", tidy(roll_up(assembly, pose)))


def render_pages(out):
    frame = Template((HERE / "frame.html").read_text(encoding="utf-8"))
    commit = generator()["commit"]
    revision = (
        f'<a href="https://github.com/ehartye/frc-design-kernel/tree/{escape(commit)}">'
        f'Source revision <code>{escape(commit[:7])}</code></a>'
        if commit else "Built from the kernel source"
    )
    def data(name):
        return json.loads((out / "data" / name).read_text(encoding="utf-8"))

    references = {
        "index": {},
        "game-rules": game_reference(data("game/snapshot.json"), data("game/on-observations.json"),
                                     data("game/field/authored.json"), data("game/on-result.json")),
        "rules-browser": write_browser(out, commit),
        "robot-concept": concept_reference(data("concept/concept.schema.json"), data("concept/turret-cycler.json")),
        "robot-design": design_reference(data("robot/design.schema.json"), data("robot/design.json")),
    }
    for page, (title, _) in PAGES.items():
        nav = []
        for target, (_, name) in PAGES.items():
            current = ' aria-current="page"' if target == page else ""
            nav.append(f'<a href="{target}.html"{current}>{escape(name)}</a>')
        body = Template((HERE / f"{page}.html").read_text(encoding="utf-8")).substitute(references[page])
        html = frame.substitute(title=escape(title), navigation="".join(nav), body=body, revision=revision)
        (out / f"{page}.html").write_text(html, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="an empty folder for the Pages output")
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("--out must be empty")
    copyfile(HERE / "site.css", out / "site.css")
    copyfile(HERE / "rules-browser.js", out / "rules-browser.js")
    write_game(out / "data" / "game")
    write_concept(out / "data" / "concept")
    write_robot(out / "data" / "robot")
    render_pages(out)
    print(f"Built {len(PAGES)} model reference pages in {out}")


if __name__ == "__main__":
    main()
