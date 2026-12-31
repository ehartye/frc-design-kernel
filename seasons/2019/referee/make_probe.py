"""Write the 2019 DESTINATION: DEEP SPACE scoring probe as referee snapshots (qualification match)."""

import json
import sys
from pathlib import Path


def robot(side, slot, x, y, other="thing.carpet none 1"):
    sign = 1 if side == "BLUE" else -1
    plan = [
        [round(sign * (x + dx), 4), round(sign * (y + dy), 4)]
        for dx, dy in ((-0.33, -0.33), (0.33, -0.33), (0.33, 0.33), (-0.33, 0.33))
    ]
    return {
        "alliance": side,
        "slot": slot,
        "touches": [{"other": other, "kind": "SUPPORT", "part": "ROBOT"}],
        "parts": {
            "ROBOT": {"plan": plan, "band": [0.0, 0.8], "upright_height_m": 0.8},
            "BUMPERS": {"plan": plan, "band": [0.05, 0.17], "upright_height_m": 0.12},
        },
    }


def snapshots():
    yield {
        "t": 0,
        "robots": {
            f"{side[0]}{i}": robot(side, i, 6.8, float(i - 2), f"thing.hab-level-1 {side.lower()} 1")
            for side in ("RED", "BLUE")
            for i in (1, 2, 3)
        },
    }
    yield {
        "t": 60,
        "states": [
            {"state": "ach.hatch-panel-scored", "holder": "RED", "holds": True},
            {"state": "ach.cargo-scored", "holder": "RED", "holds": True},
            {"state": "ach.complete-rocket", "holder": "RED", "holds": True},
        ],
    }
    yield {
        "t": 152,
        "robots": {
            "R1": robot("RED", 1, 6.8, 0.0, "thing.hab-level-3 red 1"),
            "B1": robot("BLUE", 1, 6.8, 0.0, "thing.hab-level-1 blue 1"),
        },
    }
    yield {"t": 158}


if __name__ == "__main__":
    match = {"level": "QUALIFICATION", "events": [], "snapshots": list(snapshots())}
    Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
