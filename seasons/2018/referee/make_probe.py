"""Write the 2018 FIRST POWER UP scoring probe as referee snapshots (qualification match).

Tests field-system VAULT cubes, BOOST/LEVITATE Power Ups, OWNERSHIP events, and SUPPORT contact
on the SCALE for CLIMBING and PARKING.
"""

import json
import sys
from pathlib import Path


def robot(side, slot, x, y, other="thing.carpet none 1", extra_touches=()):
    sign = 1 if side == "BLUE" else -1
    plan = [
        [round(sign * (x + dx), 4), round(sign * (y + dy), 4)]
        for dx, dy in ((-0.33, -0.33), (0.33, -0.33), (0.33, 0.33), (-0.33, 0.33))
    ]
    return {
        "alliance": side,
        "slot": slot,
        "touches": [{"other": other, "kind": "SUPPORT", "part": "ROBOT"}, *extra_touches],
        "parts": {
            "ROBOT": {"plan": plan, "band": [0.0, 0.8], "upright_height_m": 0.8},
            "BUMPERS": {"plan": plan, "band": [0.05, 0.17], "upright_height_m": 0.12},
        },
    }


def snapshots():
    yield {
        "t": 0,
        "robots": {
            f"{side[0]}{i}": robot(
                side, i, 6.5, float(i - 2),
                extra_touches=({"other": f"thing.alliance-wall {side.lower()} 1", "kind": "CONTACT", "part": "ROBOT"},),
            )
            for side in ("RED", "BLUE")
            for i in (1, 2, 3)
        },
    }
    yield {
        "t": 148,
        "robots": {
            "R1": robot("RED", 1, 0.5, -0.8, "thing.scale none 1"),
            "R2": robot("RED", 2, 0.5, 0.8, "thing.scale none 1"),
            "B1": robot("BLUE", 1, 0.5, -0.8, "thing.scale none 1"),
        },
    }
    yield {"t": 150}


if __name__ == "__main__":
    match = {"level": "QUALIFICATION", "events": [], "snapshots": list(snapshots())}
    Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
