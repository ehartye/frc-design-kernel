"""Write and verify boundary matches with hand-worked FUEL credits (Manual §6.4.1 and §6.5 A, B, 6.5.1)."""

import argparse
from collections import Counter
import json
from pathlib import Path

from make_probe import LEAD, SIDE, START_Y, grounded, passage, rid, witness


FREE = "ach.fuel-scored"
LED = "ach.fuel-scored-auto-leader"
TRAILED = "ach.fuel-scored-not-auto-leader"
AUTO = "period.auto"
EVENTS = ["event.regional-district", "event.other"]
FIXED = (0, 20, 23, 33, 36, 58, 61, 83, 86, 108, 111, 133, 136, 163, 166)
FRAME = (
    # piece, alliance, detector time, credit when RED is drawn, credit when BLUE leads
    ("red-auto", "RED", 19.999, (FREE, AUTO), (FREE, AUTO)),
    ("blue-auto", "BLUE", 19.999, (FREE, AUTO), (FREE, AUTO)),
    ("red-auto-tail", "RED", 20, (FREE, AUTO), (FREE, AUTO)),
    ("blue-auto-tail", "BLUE", 20, (FREE, AUTO), (FREE, AUTO)),
    ("late-leader", "BLUE", 22.9, None, (FREE, AUTO)),
    ("at-teleop", "BLUE", 23, (FREE, "period.transition-shift"), (FREE, "period.transition-shift")),
    ("after-teleop", "RED", 23.001, (FREE, "period.transition-shift"), (FREE, "period.transition-shift")),
    ("before-shift", "BLUE", 32.999, (FREE, "period.transition-shift"), (FREE, "period.transition-shift")),
    ("blue-at-shift", "BLUE", 33, (TRAILED, "period.shift-1"), (FREE, "period.transition-shift")),
    ("red-grace-edge", "RED", 36, (FREE, "period.transition-shift"), (TRAILED, "period.shift-1")),
    ("red-after-grace", "RED", 36.001, None, (TRAILED, "period.shift-1")),
    ("blue-shift", "BLUE", 40, (TRAILED, "period.shift-1"), None),
    ("red-shift", "RED", 40, None, (TRAILED, "period.shift-1")),
    ("blue-next-shift", "BLUE", 58, (TRAILED, "period.shift-1"), (LED, "period.shift-2")),
    ("blue-shift-grace", "BLUE", 61, (TRAILED, "period.shift-1"), (LED, "period.shift-2")),
    ("after-shift-grace", "BLUE", 61.001, None, (LED, "period.shift-2")),
    ("red-endgame", "RED", 133, (FREE, "period.end-game"), (FREE, "period.end-game")),
    ("blue-endgame", "BLUE", 133, (FREE, "period.end-game"), (FREE, "period.end-game")),
    ("before-clock-end", "BLUE", 162.999, (FREE, "period.end-game"), (FREE, "period.end-game")),
    ("at-clock-end", "BLUE", 163, (FREE, "period.end-game"), (FREE, "period.end-game")),
    ("at-horizon", "BLUE", 166, (FREE, "period.end-game"), (FREE, "period.end-game")),
    ("after-horizon", "BLUE", 166.001, None, None),
)


def recipe(late_leader):
    snapshots = {t: {"t": t} for t in FIXED}
    snapshots[0]["robots"] = {rid(a, s): grounded(a, s) for a in SIDE for s in START_Y}
    declared = "BLUE" if late_leader else "RED"
    snapshots[23]["states"] = [{"state": LEAD, "holder": a, "holds": a == declared} for a in SIDE]
    expected_events, credits = [], Counter()
    points = dict.fromkeys(SIDE, 0)
    for piece, alliance, at, on_tie, on_late in sorted(FRAME, key=lambda row: (row[2], row[0])):
        paid = on_late if late_leader else on_tie
        reports_detector = late_leader or piece != "late-leader"
        entry_at = round(at - 1.2, 6)
        passage(snapshots, alliance, piece, entry_at, at if reports_detector else None)
        expected_events.append({"piece": piece, "at": entry_at, "credited": []})
        if reports_detector:
            expected_events.append({"piece": piece, "at": at, "credited": [paid[0]] if paid else []})
        if paid:
            credits[(*paid, alliance)] += 1
            points[alliance] += 1
    for copy, feature in ((1, "emitter-face"), (4, "reflector-strike")):
        piece = f"geometry-reference-{copy}"
        passage(snapshots, "BLUE", piece, 141.5, 142.1)
        witness(snapshots, {"key": f"thing.hub-counter-{feature} blue {copy}", "piece": piece,
                            "at": 142, "direction": "FORWARD",
                            "entry": {"key": "thing.hub-opening blue 1", "at": 141.5}}, "BLUE", 0.9)
        expected_events.extend(({"piece": piece, "at": 141.5, "credited": []},
                                {"piece": piece, "at": 142, "credited": []},
                                {"piece": piece, "at": 142.1, "credited": [FREE]}))
        credits[FREE, "period.end-game", "BLUE"] += 1
        points["BLUE"] += 1
    ranks = {"RED": 0, "BLUE": 3}
    outcomes = {"RED": "LOSS", "BLUE": "WIN"}
    assert points["RED"] < points["BLUE"], points
    return {"level": "QUALIFICATION", "events": EVENTS, "snapshots": [snapshots[t] for t in sorted(snapshots)]}, {
        "about": "Hand-worked FUEL boundary controls for manual §6.4.1 and §6.5. FMS tie draw is RED. "
                 "A score registered at 23 s belongs to the newly active TRANSITION SHIFT.",
        "level": "QUALIFICATION", "events": EVENTS, "event_credits": expected_events,
        "credits": [{"achievement": a, "alliance": side, "period": p, "count": n}
                    for (a, p, side), n in sorted(credits.items())],
        "match_points": points, "ranking_points": ranks, "result": outcomes,
    }


def verify_fms(referee, match, expected_auto, tie_draw):
    """Obtain the declared AUTO leader from native credits through the cutoff plus the stated tie draw."""
    prefix = [{key: value for key, value in snap.items() if key != "states"}
              for snap in match["snapshots"] if snap["t"] <= 23]
    reading = referee.run(prefix, match["level"], tuple(EVENTS))["readings"][0]
    paid = {a: sum(c["count"] for c in reading["credits"]
                   if (c["alliance"], c["period"], c["achievement"]) == (a, AUTO, FREE)) for a in SIDE}
    assert paid == expected_auto, (paid, expected_auto)
    leader = tie_draw if paid["RED"] == paid["BLUE"] else max(paid, key=paid.__getitem__)
    declared = next(state["holder"] for snapshot in match["snapshots"] for state in snapshot.get("states", [])
                    if state["state"] == LEAD and state["holds"])
    assert leader == declared, (leader, declared)
    print(f"AUTO FUEL {paid}; tie draw {tie_draw}; FMS declares {leader}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", type=Path, help="load a kernel snapshot to verify the FMS declarations")
    args = parser.parse_args()
    for late_leader, name in ((False, "boundary-tie"), (True, "boundary-late-leader")):
        match, expected = recipe(late_leader)
        expected["stream"] = name + ".jsonl"
        (args.output / expected["stream"]).write_text(json.dumps(match, separators=(",", ":")) + "\n",
                                                      encoding="utf-8", newline="\n")
        (args.output / f"{name}.expected.json").write_text(json.dumps(expected, indent=1) + "\n",
                                                           encoding="utf-8", newline="\n")
        if args.verify is not None:
            from game_model.referee import Referee
            from game_model.snapshots import read_snapshot

            verify_fms(Referee(read_snapshot(args.verify)), match, {"RED": 2, "BLUE": 3 if late_leader else 2}, "RED")


if __name__ == "__main__":
    main()
