"""Limits on the package itself: size, imports, names, and the command line."""

import ast
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from game_model.cli import run

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / "game_model"
MODULES = sorted(PACKAGE.glob("*.py"))


def imports_of(path: Path) -> set[str]:
    """Package modules imported by one module."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 1:
            out.add(node.module or "__init__")
    return out - {path.stem}


def find_loop(graph: dict[str, set[str]]) -> list[str] | None:
    """The first import loop found, as a path of module names, or None."""
    state: dict[str, int] = {}

    def visit(n: str, path: list[str]) -> list[str] | None:
        if state.get(n) == 1:
            return path[path.index(n):] + [n]
        if state.get(n) == 2:
            return None
        state[n] = 1
        for dep in sorted(graph.get(n, ())):
            found = visit(dep, path + [n])
            if found:
                return found
        state[n] = 2
        return None
    for n in sorted(graph):
        found = visit(n, [])
        if found:
            return found
    return None


class PackageLimits(unittest.TestCase):
    def test_module_size(self):
        """Catches a regression where module size no longer holds."""
        for m in MODULES:
            self.assertLessEqual(len(m.read_text(encoding="utf-8").splitlines()), 600, m.name)

    def test_function_size(self):
        """Catches a regression where function size no longer holds."""
        for m in MODULES:
            for node in ast.walk(ast.parse(m.read_text(encoding="utf-8"))):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.assertLessEqual(node.end_lineno - node.lineno + 1, 120, f"{m.name}:{node.name}")

    def test_no_circular_imports(self):
        """Catches a regression where no circular imports no longer holds."""
        self.assertEqual(find_loop({"a": {"b"}, "b": {"a"}}), ["a", "b", "a"])  # control
        self.assertIsNone(find_loop({m.stem: imports_of(m) for m in MODULES}))

    def test_no_game_or_season_names(self):
        """Catches a regression where no game or season names no longer holds."""
        banned = re.compile(r"rapid react|charged up|\bcargo\b|\bhangar\b|charge station|\b20(1|2)\d\b|\btarmac|"
                            r"quintet|coopertition|supercharg|\bdocked\b|\bengaged\b|roborio|\bchute\b|\bportal|"
                            r"noodle|tech foul|yellow card|red card|kickoff|transitively|substation|staging mark|apriltag|"
                            r"\bnodes?\b|\brungs?\b|\bgrids?\b|\bterminals?\b|\bhub\b|purple plane|\bguard\b|"
                            r"center of gravity|altitude|subsequent violation|regardless of intent|divided evenly|"
                            r"in excess of 15|qualified for any|1 and only 1|any single rule|could escalate|"
                            r"radio|majority of the stroke|any pressure|non-powered|continuous duty|"
                            r"not already part of|compressor|serifs|placed on the field for|all robot rules|"
                            r"further damage|blocking all access|another alliance member|exception of a single|"
                            r"only 120|at all times while at the event|up to 2 per controller|1 per channel|"
                            r"partner's bumpers|solenoid|crescendo|reefscape|rebuilt|amplif|spotlit|melody|ensemble|"
                            r"harmony|onstage|microphone|\bspeaker|\bfuel\b|\bcoral\b|\balgae\b|"
                            r"\bbarge\b|\bcages?\b|\btower\b|energized|traversal|openmesh|vivid hosting|china|taipei|"
                            r"strategic benefit|scoring purposes|twice in a match|up to 600|non-bypassed|"
                            r"per additional robot|bank up to|whichever comes first, and|\btrench|\bdepot|"
                            r"excess fuel|e-stop|a-stop|per instance of contact|times per second|chute door|corral|"
                            r"outpost|visible damage|\bstage chain|drive coach|coopertition button|\bcoach\b|"
                            r"smallest value fuse|proper device operation|dip switch|\bspike\b|kraken|downstream of|"
                            r"canivore|good.faith|bumper zone|unable to drive|controlled by either|on that alliance|"
                            r"transitive|\bshift [1-4]\b|exempt from this rule|any point on the robot|"
                            r"may be added|in an active|any other level|\btrough|impedes or enables|lowest scoring|"
                            r"working together|downstream and|approximately 90|leave a part on|first 45 seconds|"
                            r"more than 1 note|sustainability|re-pins the same|\b6 ?ft\b|initial pin", re.I)
        converter = ("manual-conversion.md", "manual-format.md")  # the coordinator's converter docs, not ours
        for m in [*MODULES, PACKAGE / "meanings.json", PACKAGE / "START.md", PACKAGE / "DESIGN.md",
                  *sorted(p for p in (ROOT / "skills").rglob("*.md") if p.name not in converter)]:
            hit = banned.search(m.read_text(encoding="utf-8"))
            self.assertIsNone(hit, f"{m.name}: {hit and hit.group(0)}")
        self.assertIsNotNone(banned.search("the 2022 HANGAR"))  # control


class CommandLine(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "-m", "game_model", *args], cwd=ROOT, capture_output=True,
                              text=True, encoding="utf-8")

    def test_start_command(self):
        """Catches a regression where start command no longer holds."""
        r = self.run_cli("guide")
        self.assertEqual(r.returncode, 0)
        self.assertIn("HOW THE ROW TYPES CONNECT", r.stdout)

    def test_check_and_bad_season(self):
        """Catches a regression where check and bad season no longer holds."""
        self.assertIn("No cross-row problems", self.run_cli("check", "example").stdout)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "bad.py"
            bad.write_text("from game_model import *\nX = Length('5 in')\n", encoding="utf-8")
            r = self.run_cli("check", str(bad))
            self.assertEqual(r.returncode, 1)
            self.assertIn("line 2", r.stderr)

    def test_score_robot_and_snapshot_from_files(self):  # in-process: the entry point is tested above
        """Catches a regression where score robot and snapshot from files no longer holds."""
        with tempfile.TemporaryDirectory() as d:
            log = Path(d) / "log.json"
            log.write_text(json.dumps({"level": "PLAYOFF", "alliances": [
                {"alliance": "RED", "happened": [{"achievement": "ach.on-perch", "period": "period.main", "robot": 1},
                                                 {"achievement": "ach.crate-in-bin", "period": "period.main"}]},
                {"alliance": "BLUE"}]}), encoding="utf-8")
            self.assertIn("INCOMPLETE", run(["score", "example", str(log)]))
            claims = Path(d) / "c.json"
            claims.write_text(json.dumps([{"subject": "thing.robot", "measure": "HEIGHT", "value": ["1.35", "m"]}]),
                              encoding="utf-8")
            self.assertIn("FAIL", run(["robot", "example", str(claims)]))
            circuit = ["EACH_ITEM", "thing.circuit"]  # claims that name a copy are judged copy by copy
            claims.write_text(json.dumps([
                {"subject": "thing.wire", "measure": "WIRE_GAUGE", "value": [14, "AWG"], "per": circuit, "copy": "a",
                 "excludes": ["ach.maker-wire-smallest-breaker"]},
                {"subject": "thing.breaker", "measure": "CURRENT", "value": [40, "A"], "basis": "STATED_BY_MAKER",
                 "per": ["thing.circuit"], "copy": "a"}]), encoding="utf-8")
            line = next(x for x in run(["robot", "example", str(claims)]).splitlines()
                        if "limit.wire-gauge" in x)
            self.assertIn("FAIL", line)
            self.assertIn("copy by copy", line)
            out = run(["snapshot", "example", "--out", str(Path(d) / "snapshot.json")])
            self.assertIn("wrote", out)
            self.assertIn("ach.on-perch", run(["show", str(Path(d) / "snapshot.json"), "ach.on-perch"]))


if __name__ == "__main__":
    unittest.main()
