"""Time batch scoring from the command line: one `score SEASON LOGS.jsonl --json` process over N copies of one match
log, as a caller would run it (load, dispute readings built once, every log scored, JSON written). Not a test; run:

    python tests/game_model/time_batch.py SEASON LOG [--copies 1000] [--budget 10]

SEASON is a season file or snapshot; LOG one match log (JSON). A season file needs the season's PYTHONPATH,
which the run passes on. Prints the time and exits 1 when it is over the budget or any line was not scored."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("season"), p.add_argument("log")
    p.add_argument("--copies", type=int, default=1000), p.add_argument("--budget", type=float, default=10.0)
    a = p.parse_args()
    line = json.dumps(json.loads(Path(a.log).read_text(encoding="utf-8")))
    with tempfile.TemporaryDirectory() as folder:
        logs = Path(folder) / "logs.jsonl"
        logs.write_bytes(("\n".join([line] * a.copies) + "\n").encode("utf-8"))
        env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
        start = time.perf_counter()
        run = subprocess.run([sys.executable, "-m", "game_model", "score", a.season, str(logs), "--json"],
                             cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8")
        seconds = time.perf_counter() - start
    if run.returncode not in (0, 3):  # 3: every line printed, some not scored (counted below)
        print(run.stderr, file=sys.stderr)
        return 1
    results = [json.loads(x) for x in run.stdout.splitlines()]
    errors = [r for r in results if "error" in r]
    readings = {len(r["readings"]) for r in results if "readings" in r}
    first = results[0]["readings"][0]["alliances"] if results and "readings" in results[0] else {}
    totals = ", ".join(f"{k} {v['match_points']['si']:g}" for k, v in first.items()) or "no totals"
    print(f"{len(results)} logs scored in {seconds:.2f} s (budget {a.budget:g} s) in one process; readings per log "
          f"{sorted(readings)}; errors {len(errors)}; first log: {totals}")
    return 0 if seconds <= a.budget and len(results) == a.copies and not errors else 1


if __name__ == "__main__":
    sys.exit(main())
