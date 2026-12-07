"""Write the scoring probe's qualification match as referee snapshots.

The BUMPERS start fully in their own TARMAC. Three Red robots and Blue 1 leave
in AUTO. The field reports CARGO by color through the HUB openings and shared detector.
At the HANGAR check, an elevated ROBOT touches only its listed rung.
"""

import json
import sys
from pathlib import Path


START = ((0.0, 2.15), (1.55, 1.65), (1.85, -0.72))
SHOTS = [(3, "RED", "upper", 4), (3, "BLUE", "upper", 2), (4, "RED", "lower", 1),
         (31, "RED", "upper", 5), (42, "BLUE", "upper", 4), (53, "RED", "lower", 3),
         (64, "RED", "upper", 5), (75, "BLUE", "upper", 4), (86, "BLUE", "lower", 2)]
RUNGS = {"low": (4.95, -2.6, 0.55), "mid": (6.02, -2.6, 0.85),
         "high": (6.63, -2.6, 1.22), "traversal": (7.24, -2.6, 1.62)}


def robot(side, slot, x, y, rung=None):
    sign = 1 if side == "BLUE" else -1
    bottom = RUNGS[rung][2] if rung else 0
    plan = [[round(sign * (x + dx), 4), round(sign * (y + dy), 4)]
            for dx, dy in ((-0.33, -0.33), (0.33, -0.33), (0.33, 0.33), (-0.33, 0.33))]
    support = f"thing.{rung}-rung {side.lower()} 1" if rung else "thing.carpet none 1"
    return {"alliance": side, "slot": slot, "touches": [{"other": support, "kind": "SUPPORT", "part": "ROBOT"}],
            "parts": {"ROBOT": {"plan": plan, "band": [bottom, round(bottom + 0.8, 4)], "upright_height_m": 0.8},
                      "BUMPERS": {"plan": plan, "band": [round(bottom + 0.07, 4), round(bottom + 0.14, 4)],
                                  "upright_height_m": 0.07}}}


def snapshots():
    sides = ("RED", "BLUE")
    yield {"t": 0, "robots": {f"{side[0]}{i}": robot(side, i, *point)
                               for side in sides for i, point in enumerate(START, 1)}}
    yield {"t": 2, "robots": {f"{side[0]}{i}": robot(side, i, 3.7, y)
                               for side, i, y in (("RED", 1, 2.15), ("RED", 2, 1.05),
                                                  ("RED", 3, -0.72), ("BLUE", 1, 2.15))}}
    entries, detectors, removals = {}, {}, {}
    for t, side, goal, count in SHOTS:
        opening_frame = entries.setdefault(t - 0.5, {"t": t - 0.5, "pieces": {}, "events": []})
        sensor_frame = detectors.setdefault(t, {"t": t, "events": []})
        removed = removals.setdefault(t + 0.25, {"t": t + 0.25, "pieces": {}})
        for i in range(count):
            ident = f"cargo-{side.lower()}-{t}-{i + 1}"
            sensed = round(t - i / 10, 1)
            entry = {"key": f"thing.{goal}-hub-opening none 1", "at": round(sensed - 0.5, 1)}
            opening_frame["pieces"][ident] = {"kind": "piece.cargo", "alliance": side,
                                               "at": [0.0, 0.0, 2.64161 if goal == "upper" else 1.04141]}
            opening_frame["events"].append({**entry, "piece": ident, "direction": "FORWARD"})
            sensor_frame["events"].append({"key": "thing.hub-sensor-array none 1", "piece": ident, "at": sensed,
                                           "direction": "FORWARD", "entry": entry})
            removed["pieces"][ident] = None
    controls = [
        {"t": 7, "pieces": {"partial-entry": {"kind": "piece.cargo", "alliance": "RED", "at": [0, 0, 2.64161]},
                           "partial-detector": {"kind": "piece.cargo", "alliance": "BLUE", "at": [0, 0, 0.8]}},
         "events": [{"key": "thing.upper-hub-opening none 1", "piece": "partial-entry", "direction": "FORWARD"},
                    {"key": "thing.hub-sensor-array none 1", "piece": "partial-detector", "direction": "FORWARD"}]},
        {"t": 7.25, "pieces": {"partial-entry": None, "partial-detector": None}},
    ]
    yield from sorted([*entries.values(), *detectors.values(), *removals.values(), *controls], key=lambda f: f["t"])
    yield {"t": 148, "robots": {f"{side[0]}{i}": robot(side, i, *RUNGS[rung][:2], rung)
                                 for side, rungs in (("RED", ("traversal", "high", "mid")), ("BLUE", ("low", "mid")))
                                 for i, rung in enumerate(rungs, 1)}}
    yield {"t": 160}


if __name__ == "__main__":
    match = {"level": "QUALIFICATION", "events": [], "snapshots": list(snapshots())}
    Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
