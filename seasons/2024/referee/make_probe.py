"""Write the Regional/District probe match described by score-probe-log.json.

AMP and SPEAKER sensors and both Coopertition button presses are field events.
The field system asserts AMPLIFICATION, ending it after Red's fourth SPEAKER
NOTE. Officials call the spotlit microphone and the one scored TRAP NOTE.
Two Red robots are held by the same chain, and neither touches the carpet.
"""

import json
import sys
from pathlib import Path


SIDES = ("RED", "BLUE")
CARPET = "thing.carpet none 1"
START = (-2.0, -0.7, 0.65)
GOALS = {"amp": (5.88, -3.99, 0.9), "speaker": (8.22, -1.92, 2.05)}
NOTES = [
    (3, "RED", "speaker", 3), (5, "BLUE", "speaker", 2), (7, "RED", "amp", 1),
    (24, "RED", "amp", 1), (25, "BLUE", "amp", 1),
    (39, "RED", "amp", 2), (44, "BLUE", "amp", 2),
    (50, "RED", "speaker", 2), (54, "BLUE", "speaker", 3),
    (67, "RED", "amp", 1), (68, "RED", "speaker", 4),
    (85, "RED", "speaker", 3), (96, "BLUE", "speaker", 3),
]


def robot(side, slot, x, y, on=None):
    sign = 1 if side == "BLUE" else -1
    bottom = 0.63 if on else 0
    plan = [[round(sign * x + dx, 4), round(y + dy, 4)]
            for dx, dy in ((-0.3, -0.3), (0.3, -0.3), (0.3, 0.3), (-0.3, 0.3))]
    support = f"thing.chain-{on} {side.lower()} 1" if on else CARPET
    return {"alliance": side, "slot": slot, "touches": [{"other": support, "kind": "SUPPORT", "part": "ROBOT"}],
            "parts": {"ROBOT": {"plan": plan, "band": [bottom, round(bottom + 0.7, 4)], "upright_height_m": 0.7},
                      "BUMPERS": {"plan": plan, "band": [round(bottom + 0.07, 4), round(bottom + 0.14, 4)],
                                  "upright_height_m": 0.07}}}


def note_ticks():
    for t, side, goal, count in NOTES:
        x, y, z = GOALS[goal]
        pieces, events = {}, []
        for i in range(count):
            ident = f"note-{t}-{i + 1}"
            pieces[ident] = {"kind": "piece.note", "at": [x if side == "BLUE" else -x, y, z]}
            events.append({"key": f"thing.{goal} {side.lower()} 1", "piece": ident, "at": round(t - 0.1 * i, 1)})
        yield {"t": t, "pieces": pieces, "events": events}


def snapshots():
    start = {"t": 0, "robots": {f"{side[0]}{i}": robot(side, i, 7.25, y)
                                for side in SIDES for i, y in enumerate(START, 1)},
             "states": [{"state": "ach.amplified", "holder": side, "holds": False} for side in SIDES]}
    leave = {"t": 2, "robots": {"R1": robot("RED", 1, 5.7, START[0]), "R2": robot("RED", 2, 5.7, START[1]),
                                "B1": robot("BLUE", 1, 5.7, START[0])}}
    coop = {"t": 30, "events": [{"key": f"thing.coopertition-button {side.lower()} 1", "at": 30}
                                 for side in SIDES]}
    amplify = {"t": 66, "events": [{"key": "thing.amp-button red 1", "at": 66}],
               "states": [{"state": "ach.amplified", "holder": "RED", "holds": True}]}
    off = {"t": 68.1, "states": [{"state": "ach.amplified", "holder": "RED", "holds": False}]}
    stage = {"t": 149, "robots": {"R1": robot("RED", 1, 3.4, -0.7, "left"),
                                   "R2": robot("RED", 2, 3.4, 0.0, "left"), "R3": robot("RED", 3, 4.4, 0.3),
                                   "B1": robot("BLUE", 1, 3.4, 0, "left"),
                                   "B2": robot("BLUE", 2, 3.5, 0.9), "B3": robot("BLUE", 3, 3.5, -0.9)},
             "states": [{"state": "ach.microphone-left-spotlit", "holder": "thing.microphone-left red 1"},
                        {"state": "ach.trap-holding-note", "holder": "thing.trap red 1"}]}
    clear = {}
    for snapshot in sorted([start, leave, *note_ticks(), coop, amplify, off, stage, {"t": 158}], key=lambda s: s["t"]):
        notes = snapshot.get("pieces", {})
        if clear:
            snapshot["pieces"] = clear | notes
        clear = dict.fromkeys(notes)
        yield snapshot


if __name__ == "__main__":
    match = {"level": "QUALIFICATION", "events": ["event.regional-district"], "snapshots": list(snapshots())}
    Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
