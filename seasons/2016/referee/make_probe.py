"""Write the 2016 FIRST STRONGHOLD scoring probe as referee snapshots (qualification match).

Tests AUTO and TELEOP BOULDER goal-entry events (weakening the opposing TOWER at 10 boulders) and
SUPPORT contact on the opposing TOWER for CHALLENGE, earning CAPTURE RP + Win RP.
"""

import json
import sys
from pathlib import Path

SHOTS = [
    (5, "RED", "high-goal", 2),
    (40, "RED", "high-goal", 4),
    (75, "RED", "high-goal", 4),
    (60, "BLUE", "low-goal", 1),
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
            "BUMPERS": {"plan": plan, "band": [0.12, 0.25], "upright_height_m": 0.13},
        },
    }


def snapshots():
    yield {
        "t": 0,
        "robots": {
            f"{side[0]}{i}": robot(side, i, 2.0, float(i - 2))
            for side in ("RED", "BLUE")
            for i in (1, 2, 3)
        },
    }
    frames = {}
    for t, side, goal, count in SHOTS:
        opp_side = "blue" if side == "RED" else "red"
        ev_frame = frames.setdefault(t, {"t": t})
        ev_frame.setdefault("pieces", {})
        ev_frame.setdefault("events", [])
        rm_frame = frames.setdefault(t + 1, {"t": t + 1})
        rm_frame.setdefault("pieces", {})
        for i in range(count):
            pid = f"boulder-{side.lower()}-{goal}-{t}-{i + 1}"
            ev_frame["pieces"][pid] = {"kind": "piece.boulder", "at": [0.0, 0.0, 2.0]}
            ev_frame["events"].append({
                "key": f"thing.{goal} {opp_side} 1",
                "piece": pid,
                "direction": "FORWARD",
            })
            rm_frame["pieces"][pid] = None
    frames.setdefault(152, {"t": 152})["robots"] = {
        f"R{i}": robot("RED", i, -7.0, float(i - 2), "thing.tower blue 1")
        for i in (1, 2, 3)
    }
    frames.setdefault(158, {"t": 158})
    for t in sorted(frames):
        yield frames[t]


if __name__ == "__main__":
    match = {"level": "QUALIFICATION", "events": ["event.other"], "snapshots": list(snapshots())}
    Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
