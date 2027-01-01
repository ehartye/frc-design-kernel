"""Write seasons/2015/season/statements.jsonl from season.ST."""

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "skills" / "season-rules-breakdown" / "references"))
from statement_kit import write  # noqa: E402


def main() -> None:
    spec = importlib.util.spec_from_file_location("season_2015", HERE / "season.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = HERE / "statements.jsonl"
    write(out, mod.ST)
    print(f"wrote {len(mod.ST)} statements to {out}")


if __name__ == "__main__":
    main()
