"""Write the 2021 INFINITE RECHARGE scoring probe as referee snapshots (qualification match).

Uses POWER PORT entry events for AUTO and TELEOP POWER CELLS, field-system states for Stage
ACTIVATION / CONTROL PANEL / LEVEL switch range, and SUPPORT contact on the GENERATOR SWITCH
for HANGING. Leaves out InZone-dependent states because seasons/2021/field/ is not yet present.
"""

import json
import sys
from pathlib import Path

SHOTS = [
    (4, "RED", "outer", 2),
    (5, "RED", "inner", 1),
    (6, "RED", "bottom", 1),
    (4, "BLUE", "outer", 1),
    (6, "BLUE", "bottom", 1),
    (40, "RED", "outer", 3),
    (45, "RED", "inner", 1),
    (48, "RED", "bottom", 2),
    (55, "BLUE", "outer", 2),
    (60, "BLUE", "inner", 1),
]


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
            f"{side[0]}{i}": robot(side, i, 6.5, float(i - 2))
            for side in ("RED", "BLUE")
            for i in (1, 2, 3)
        },
    }
    frames = {}
    for t, side, port, count in SHOTS:
        ev_frame = frames.setdefault(t, {"t": t})
        ev_frame.setdefault("pieces", {})
        ev_frame.setdefault("events", [])
        rm_frame = frames.setdefault(t + 1, {"t": t + 1})
        rm_frame.setdefault("pieces", {})
        for i in range(count):
            cid = f"cell-{side.lower()}-{port}-{t}-{i + 1}"
            ev_frame["pieces"][cid] = {"kind": "piece.power-cell", "at": [0.0, 0.0, 2.0]}
            ev_frame["events"].append({
                "key": f"thing.{port}-port {side.lower()} 1",
                "piece": cid,
                "direction": "FORWARD",
            })
            rm_frame["pieces"][cid] = None
    # Assert only ach.stage-1-activated (no typed conditions); Referee derives Rotation Control,
    # Stage 2 Activated, Position Control, and Energized from it.
    frames.setdefault(30, {"t": 30})["states"] = [
        {"state": "ach.stage-1-activated", "holder": "RED", "holds": True},
    ]
    yield from (frames[t] for t in sorted(frames))
    yield {
        "t": 148,
        "robots": {
            "R1": robot("RED", 1, 0.0, -1.0, "thing.generator-switch red 1"),
            "R2": robot("RED", 2, 0.0, 1.0, "thing.generator-switch red 1"),
            "B1": robot("BLUE", 1, 0.0, -1.0, "thing.generator-switch blue 1"),
        },
        "states": [
            {"state": "ach.switch-level-range", "holder": "thing.generator-switch red 1", "holds": True},
        ],
    }
    yield {"t": 160}


if __name__ == "__main__":
    match = {"level": "QUALIFICATION", "events": ["event.other"], "snapshots": list(snapshots())}
    Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
