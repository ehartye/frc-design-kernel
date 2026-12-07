"""Write the qualification match planned in match.expected.json.

The snapshots use the committed regions for CONE tip containment, CUBE shelf
support, and carpet contact in the HYBRID NODES. LEVEL and the CO-OP GRID
piece counts are officials' calls in this model.
"""

import json
import sys
from pathlib import Path


SIDES = ("RED", "BLUE")
CARPET = "thing.carpet none 1"
START = ((6.35, 3.45), (6.35, 2.55), (6.35, -0.8))
AUTO = {"RED": (("top", 1), ("top", 2), ("bottom", 5)),
        "BLUE": (("middle", 4), ("bottom", 1))}
TELEOP = {"RED": ([("top", n) for n in range(3, 10)] + [("middle", n) for n in range(1, 10)]
                  + [("bottom", n) for n in (1, 2, 3, 4, 6, 7, 8, 9)]),
          "BLUE": ([("bottom", n) for n in range(2, 10)] + [("middle", n) for n in (1, 2, 3, 5, 6)])}


def robot(side, slot, x, y, deck=None):
    sign = 1 if side == "BLUE" else -1
    bottom = {"RED": 0.2413, "BLUE": 0.27}[side] if deck else 0
    plan = [[round(sign * x + dx, 4), round(y + dy, 4)]
            for dx, dy in ((-0.31, -0.31), (0.31, -0.31), (0.31, 0.31), (-0.31, 0.31))]
    support = f"thing.charge-station-top {side.lower()} 1" if deck else CARPET
    return {"alliance": side, "slot": slot, "touches": [{"other": support, "kind": "SUPPORT", "part": "ROBOT"}],
            "parts": {"ROBOT": {"plan": plan, "band": [bottom, round(bottom + 0.7, 4)], "upright_height_m": 0.7},
                      "BUMPERS": {"plan": plan, "band": [round(bottom + 0.07, 4), round(bottom + 0.14, 4)],
                                  "upright_height_m": 0.07}}}


def piece(field, side, row, number, extra=False):
    if row == "bottom":
        shape = "cube"
        zone = "hybrid-node-outermost" if number in (1, 9) else "hybrid-node-other"
    else:
        shape = "cube" if number in (2, 5, 8) else "cone"
        zone = f"cube-shelf-{row}" if shape == "cube" else f"cone-node-tip-{row}"
    regions = field[(f"zone.{zone}", side.lower(), number)]["pieces"]
    coords = regions[0]
    if row != "bottom" and shape == "cube":
        height = 0.5223 if row == "middle" else 0.8858
        coords = min(regions, key=lambda p: abs(p["band"][1] - height))
    x, y = (sum(v) / len(v) for v in zip(*coords["plan"]))
    if row == "bottom":
        # Put the two pieces on opposite sides of the wider outer HYBRID NODE.
        y += (0.135 if extra else -0.135) * (1 if side == "BLUE" else -1) if number == 1 else 0
        at = [x, y, 0.0]
        edges = [{"other": CARPET, "kind": "CONTACT", "at": at}]
        if extra:
            shape = "cone"
    else:
        z = sum(coords["band"]) / 2
        at = [x, y + (0.001 if extra else 0), z]
        edges = ([{"other": f"thing.node-{row} {side.lower()} {number}", "kind": "SUPPORT", "at": at}]
                 if shape == "cube" else [])
    return {"kind": f"piece.{shape}", "at": at, "touches": edges}


def level_calls():
    return [{"state": "ach.charge-station-level", "holder": f"thing.charge-station {side.lower()} 1",
             "holds": side == "RED"} for side in SIDES]


def snapshots(field):
    yield {"t": 0, "robots": {f"{side[0]}{i}": robot(side, i, *xy)
                              for side in SIDES for i, xy in enumerate(START, 1)}, "states": level_calls()}
    yield {"t": 7, "robots": {f"{side[0]}{i}": robot(side, i, 2.5, y)
                              for side, i, y in (("RED", 1, 3.45), ("RED", 2, 2.55), ("BLUE", 1, 3.45))}}
    yield {"t": 13, "pieces": {f"{side[0]}-{row}-{n}": piece(field, side, row, n)
                               for side, nodes in AUTO.items() for row, n in nodes},
           "robots": {f"{side[0]}3": robot(side, 3, 4.4, 1.25, deck=True) for side in SIDES}}
    yield {"t": 18}
    yield {"t": 20, "robots": {f"{side[0]}3": robot(side, 3, *START[2]) for side in SIDES}}
    for round_start in range(0, len(TELEOP["RED"]), 3):
        yield {"t": 27 + round_start * 4, "pieces": {
            f"{side[0]}-{row}-{n}": piece(field, side, row, n)
            for side, nodes in TELEOP.items() for row, n in nodes[round_start:round_start + 3]}}
    yield {"t": 123, "pieces": {f"R-{row}-{n}-extra": piece(field, "RED", row, n, extra=True)
                                for row, n in (("top", 1), ("bottom", 1))},
           "states": [{"state": "ach.piece-on-coop-grid", "holder": side, "count": count}
                      for side, count in (("RED", 9), ("BLUE", 6))]}
    yield {"t": 147, "robots": {f"{side[0]}{i}": robot(side, i, *xy, deck=deck)
                                for side, i, xy, deck in (
                                    ("RED", 1, (4.4, 0.65), True), ("RED", 2, (4.4, 1.85), True),
                                    ("BLUE", 2, (4.4, 0.65), True), ("BLUE", 3, (4.4, 1.85), True),
                                    ("BLUE", 1, START[0], False))}}
    yield {"t": 156}


if __name__ == "__main__":
    authored = Path(__file__).resolve().parents[1] / "field" / "authored.json"
    rows = json.loads(authored.read_text(encoding="utf-8"))["items"]
    field = {(item["of"], item["alliance"], item["copy"]): item for item in rows}
    match = {"level": "QUALIFICATION", "events": [], "snapshots": list(snapshots(field))}
    Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
