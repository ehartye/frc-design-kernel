"""Writes season/statements.jsonl from the STATEMENTS list the season file builds beside its rows."""
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "skills" / "season-rules-breakdown" / "references"))
sys.path.insert(0, str(HERE.parent))
from statement_kit import citing, write  # noqa: E402

ns = runpy.run_path(str(HERE / "season.py"))
# A section sentence that times every rule of its section names the rows citing that section (statement_kit.citing).
for s in ns["STATEMENTS"]:
    if s["rows"] == ["@citing"]:
        s["rows"] = citing(HERE / "season.py", s["rule"])
ids = [s["id"] for s in ns["STATEMENTS"]]
dupes = sorted({i for i in ids if ids.count(i) > 1})
assert not dupes, dupes
write(HERE / "statements.jsonl", ns["STATEMENTS"])
