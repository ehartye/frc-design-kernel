"""Write the qualification match planned in match.expected.json.

Branch occupation, the counts in the trough and net, and the CAGE settings
are officials' calls in this model. PROCESSOR scores are sensor events.
Robot footprints and supports determine LEAVE, PARK, and CAGE eligibility.
"""

import json
import sys
from pathlib import Path


SIDES = ("RED", "BLUE")
CARPET = "thing.carpet none 1"
START = (-2.7, 0.0, 2.7)
CAGES = {"RED": ((1, "deep", 1.08), (2, "shallow", 2.17)),
         "BLUE": ((1, "shallow", -1.03),)}
AUTO_BRANCHES = {"RED": [(4, 1), (4, 2)], "BLUE": [(2, 1)]}
TELEOP_BRANCHES = {"RED": [(4, i) for i in range(3, 8)] + [(3, i) for i in range(1, 8)]
                          + [(2, i) for i in range(1, 4)],
                   "BLUE": [(2, i) for i in range(2, 7)] + [(3, i) for i in range(1, 3)]}


def robot(side, slot, x, y, cage=None):
    bottom = 0 if cage is None else (0.13 if cage[1] == "deep" else 0.85)
    plan = [[round(x + dx, 4), round(y + dy, 4)]
            for dx, dy in ((-0.3, -0.3), (0.3, -0.3), (0.3, 0.3), (-0.3, 0.3))]
    support = f"thing.cage {side.lower()} {cage[0]}" if cage else CARPET
    return {"alliance": side, "slot": slot, "touches": [{"other": support, "kind": "SUPPORT", "part": "ROBOT"}],
            "parts": {"ROBOT": {"plan": plan, "band": [bottom, round(bottom + 0.7, 4)], "upright_height_m": 0.7},
                      "BUMPERS": {"plan": plan, "band": [round(bottom + 0.07, 4), round(bottom + 0.14, 4)],
                                  "upright_height_m": 0.07}}}


def branches(schedule, field):
    states, pieces = [], {}
    for side, spots in schedule.items():
        for level, number in spots:
            states.append({"state": f"ach.branch-l{level}-holding-coral",
                           "holder": f"thing.branch-l{level} {side.lower()} {number}"})
            q = field[(f"zone.branch-l{level}-space", side.lower(), number)]["pieces"][0]
            x, y = (sum(v) / len(v) for v in zip(*q["plan"]))
            pieces[f"{side[0]}-branch-{level}-{number}"] = {
                "kind": "piece.coral", "at": [x, y, sum(q["band"]) / 2],
                "touches": [{"other": f"thing.branch-l{level} {side.lower()} {number}", "kind": "SUPPORT"}]}
    return states, pieces


def calls(side, l1, net):
    return [{"state": "ach.alliance-coral-l1", "holder": side, "count": l1},
            {"state": "ach.alliance-algae-net", "holder": side, "count": net}]


def processor(t, side):
    sign = 1 if side == "BLUE" else -1
    ident = f"algae-{t}"
    return {"t": t, "pieces": {ident: {"kind": "piece.algae", "at": [sign * 1.25, sign * 4.08, 0.45]}},
            "events": [{"key": f"thing.processor-opening {side.lower()} 1", "piece": ident, "at": t}]}


def snapshots(field):
    start = {f"{side[0]}{i}": robot(side, i, 1.18 if side == "BLUE" else -1.18, y)
             for side in SIDES for i, y in enumerate(START, 1)}
    declared = [{"state": "ach.bypassed", "holder": name, "holds": False} for name in start]
    declared += [{"state": f"ach.cage-{setting}", "holder": f"thing.cage {side.lower()} {slot}"}
                 for side, cages in CAGES.items() for slot, setting, _ in cages]
    yield {"t": 0, "robots": start, "states": declared}
    yield {"t": 6, "robots": {name: robot(side, i, 1.95 if side == "BLUE" else -1.95, START[i - 1])
                               for name, side, i in (("R1", "RED", 1), ("R2", "RED", 2), ("R3", "RED", 3),
                                                     ("B1", "BLUE", 1), ("B2", "BLUE", 2))}}
    states, pieces = branches(AUTO_BRANCHES, field)
    yield {"t": 12, "states": states + calls("RED", 1, 1), "pieces": pieces}
    yield {"t": 15}
    yield {"t": 18}
    for t, side in ((33, "RED"), (39, "BLUE"), (65, "RED"), (79, "BLUE")):
        tick = processor(t, side)
        yield tick
        yield {"t": t + 1, "pieces": dict.fromkeys(tick["pieces"])}
    for start in range(0, len(TELEOP_BRANCHES["RED"]), 3):
        states, pieces = branches({side: spots[start:start + 3] for side, spots in TELEOP_BRANCHES.items()}, field)
        yield {"t": 85 + 7 * (start // 3), "states": states, "pieces": pieces}
    yield {"t": 120, "states": calls("RED", 7, 4) + calls("BLUE", 4, 1)}
    final = {f"{side[0]}{slot}": robot(side, slot, 0, y, cage=(slot, setting))
             for side, cages in CAGES.items() for slot, setting, y in cages}
    final.update({"R3": robot("RED", 3, -0.15, 3.1),
                  "B2": robot("BLUE", 2, 0.2, -2.2), "B3": robot("BLUE", 3, 0.2, -3.2)})
    yield {"t": 148, "robots": final}
    yield {"t": 156}


if __name__ == "__main__":
    authored = Path(__file__).resolve().parents[1] / "field" / "authored.json"
    rows = json.loads(authored.read_text(encoding="utf-8"))["items"]
    field = {(item["of"], item["alliance"], item["copy"]): item for item in rows}
    match = {"level": "QUALIFICATION", "events": ["event.other", "event.outside-china"], "snapshots": list(snapshots(field))}
    Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
