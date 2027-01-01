"""Write the 2015 RECYCLE RUSH scoring probe as referee snapshots (qualification match)."""

import json
import sys
from pathlib import Path


def robot(side, slot, x, y, other="thing.field none 1"):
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
            "ROBOT": {"plan": plan, "band": [0.0, 0.9], "upright_height_m": 0.9},
        },
    }


def snapshots():
    yield {
        "t": 0,
        "robots": {
            f"{side[0]}{i}": robot(side, i, 6.8, float(i - 2))
            for side in ("RED", "BLUE")
            for i in (1, 2, 3)
        },
    }
    yield {
        "t": 152,
        "states": [
            {"state": "ach.gray-tote-scored", "holder": "RED", "holds": True},
            {"state": "ach.rc-level-3", "holder": "RED", "holds": True},
            {"state": "ach.rc-with-litter", "holder": "RED", "holds": True},
            {"state": "ach.litter-in-landfill", "holder": "BLUE", "holds": True},
            {"state": "ach.unprocessed-litter", "holder": "BLUE", "holds": True},
        ],
    }
    yield {"t": 156}


if __name__ == "__main__":
    match = {"level": "QUALIFICATION", "events": [], "snapshots": list(snapshots())}
    Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
