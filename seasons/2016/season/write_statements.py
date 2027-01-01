"""Write season/statements.jsonl from the ST list the season file builds beside its rows."""
import json
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "skills" / "season-rules-breakdown" / "references"))
from statement_kit import citing  # noqa: E402

ns = runpy.run_path(str(HERE / "season.py"))
ST = ns["ST"]
CITING = ns.get("CITING", {})
USES = ns.get("USES", {})

by_id = {s["id"]: s for s in ST}
for sid, key in CITING.items():
    if sid in by_id:
        s = by_id[sid]
        s["rows"] = list(dict.fromkeys(s["rows"] + citing(HERE / "season.py", key)))
for sid, extra in USES.items():
    if sid in by_id:
        s = by_id[sid]
        s["object"] = list(dict.fromkeys(s["object"] + [x for x in extra if x not in s["rows"]]))

seen = set()
for s in ST:
    assert s["id"] not in seen, f"duplicate statement id: {s['id']}"
    seen.add(s["id"])

out = HERE / "statements.jsonl"
out.write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in ST), encoding="utf-8")
print(f"{len(ST)} statements -> {out}")
