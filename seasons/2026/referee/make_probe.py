"""Write probe.jsonl: the scoring probe's 2026 match (probe.expected.json) as one sparse snapshot stream.

    python seasons/2026/referee/make_probe.py seasons/2026/referee/probe.jsonl
    python -m game_model referee seasons/2026/snapshot.json seasons/2026/referee/probe.jsonl

What an engine would report, and nothing more:
- Robots: a ROBOT and a BUMPERS footprint (0.9 m square) with height bands (the ROBOT 0.7 m tall, inside the
  vertical expansion limit). Each grounded robot lists the carpet as its SUPPORT: a robot touches only what it
  lists, so leaving the carpet out would report it off the floor.
- Start: every robot's BUMPERS overlap its ROBOT STARTING LINE, clear of the BUMP and TRENCH.
- Climbs: a hanging robot lists only the RUNG it hangs from (SUPPORT), so it touches neither the carpet nor the
  TOWER BASE. Its band puts the BUMPERS above the LOW RUNG (LEVEL 2) or the MID RUNG (LEVEL 3) where the plan says.
- FUEL: each reported passage has an entry through its alliance's HUB opening and a later detector event for that
  same piece. The fixture stipulates these witness events, including passages while the target is inactive.
- Asserted state: the field system's AUTO leader (`ach.auto-fuel-leader`, no typed condition, decided once at 23 s):
  at 23 s, RED leads and BLUE does not. The referee refuses it at any other moment.
- Ticks: changes, the match end (163 s), and assessment (166 s).
"""

import json
import sys

LEAD = "ach.auto-fuel-leader"
CARPET = "thing.carpet none 1"
SIDE = {"RED": -1, "BLUE": 1}
START_X, START_Y = 4.7, {1: -2.0, 2: 0.0, 3: 2.0}
HUB_X = 3.645
RUNG = {1: ("thing.rung-low", 0.1), 2: ("thing.rung-mid", 0.68), 3: ("thing.rung-high", 1.13)}
"""Per LEVEL: the RUNG hung from, and the robot's bottom above the carpet (its BUMPERS 0.07 m above that)."""

FUEL = [("RED", 2.0, 30), ("BLUE", 2.0, 20),       # AUTO
        ("RED", 25.0, 10), ("BLUE", 25.0, 8),      # TRANSITION SHIFT
        ("RED", 40.0, 8), ("BLUE", 40.0, 22),      # SHIFT 1 (RED inactive)
        ("RED", 65.0, 25), ("BLUE", 65.0, 5),      # SHIFT 2 (BLUE inactive)
        ("BLUE", 90.0, 18),                        # SHIFT 3
        ("RED", 115.0, 20),                        # SHIFT 4
        ("RED", 140.0, 15), ("BLUE", 140.0, 12)]   # END GAME
"""(alliance, first tick, FUEL scored), from the probe's log."""
CLIMBS = {15.0: [("RED", 1, 1), ("RED", 2, 1), ("RED", 3, 1), ("BLUE", 1, 1)],
          150.0: [("RED", 1, 3), ("RED", 2, 1), ("RED", 3, 2), ("BLUE", 1, 2), ("BLUE", 2, 1)]}
"""Tick: (alliance, slot, LEVEL) of the robots that hang from then on."""
DOWNS = {21.0: [("RED", 1), ("RED", 2), ("RED", 3), ("BLUE", 1)]}
"""Tick: the robots back on the carpet at their start."""


def box(cx: float, cy: float, half: float = 0.45) -> list:
    return [[round(cx - half, 4), round(cy - half, 4)], [round(cx + half, 4), round(cy - half, 4)],
            [round(cx + half, 4), round(cy + half, 4)], [round(cx - half, 4), round(cy + half, 4)]]


def robot(alliance: str, slot: int, cx: float, cy: float, bottom: float, touches: list) -> dict:
    plan = box(cx, cy)
    return {"alliance": alliance, "slot": slot, "touches": touches,
            "parts": {"ROBOT": {"plan": plan, "band": [bottom, round(bottom + 0.7, 4)]},
                      "BUMPERS": {"plan": plan, "band": [round(bottom + 0.07, 4), round(bottom + 0.14, 4)]}}}


def grounded(alliance: str, slot: int) -> dict:
    return robot(alliance, slot, SIDE[alliance] * START_X, SIDE[alliance] * START_Y[slot], 0.0,
                 [{"other": CARPET, "kind": "SUPPORT", "part": "ROBOT"}])


def hanging(alliance: str, slot: int, level: int) -> dict:
    rung, bottom = RUNG[level]
    return robot(alliance, slot, SIDE[alliance] * 7.0, SIDE[alliance] * (0.3 * slot - 0.6), bottom,
                 [{"other": f"{rung} {alliance.lower()} 1", "kind": "SUPPORT", "part": "ROBOT"}])


def rid(alliance: str, slot: int) -> str:
    return f"{alliance[0]}{slot}"


def fuel_by_tick() -> dict:
    ticks, n = {}, 0
    for alliance, first, count in FUEL:
        for i in range(count):
            tick = first + i // 5
            ticks.setdefault(tick, []).append((alliance, f"f{n}", round(tick - 0.05 - 0.1 * (i % 5), 3)))
            n += 1
    return ticks


def frame(snapshots, t):
    return snapshots.setdefault(t, {"t": t})


def witness(snapshots, observation, alliance, z):
    snap = frame(snapshots, observation["at"])
    snap.setdefault("pieces", {})[observation["piece"]] = {
        "kind": "piece.fuel", "alliance": None, "at": [SIDE[alliance] * HUB_X, 0.0, z],
    }
    snap.setdefault("events", []).append(observation)


def passage(snapshots, alliance, piece, entry_at, detector_at=None):
    entry = {"key": f"thing.hub-opening {alliance.lower()} 1", "at": entry_at}
    witness(snapshots, {**entry, "piece": piece, "direction": "FORWARD"}, alliance, 1.8288)
    if detector_at is not None:
        detector = {"key": f"thing.hub-sensor-array {alliance.lower()} 1", "piece": piece,
                    "at": detector_at, "direction": "FORWARD", "entry": entry}
        witness(snapshots, detector, alliance, 0.9)


def stream() -> list:
    snaps = {0.0: {"t": 0.0, "robots": {rid(a, s): grounded(a, s) for a in SIDE for s in START_Y}}}
    fuel = fuel_by_tick()
    for t in sorted(set(CLIMBS) | set(DOWNS) | {23.0, 163.0, 166.0}):
        snap = frame(snaps, t)
        robots = {rid(a, s): hanging(a, s, level) for a, s, level in CLIMBS.get(t, [])}
        robots.update({rid(a, s): grounded(a, s) for a, s in DOWNS.get(t, [])})
        if robots:
            snap["robots"] = robots
        if t == 23.0:
            snap["states"] = [{"state": LEAD, "holder": "RED", "holds": True},
                              {"state": LEAD, "holder": "BLUE", "holds": False}]
    for entries in fuel.values():
        for alliance, piece, at in entries:
            passage(snaps, alliance, piece, round(at - 1.2, 6), at)
            frame(snaps, round(at + 0.001, 6)).setdefault("pieces", {})[piece] = None
    return [snaps[t] for t in sorted(snaps)]


def main(out: str) -> None:
    match = {"level": "QUALIFICATION", "events": ["event.regional-district", "event.other"], "snapshots": stream()}
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(match, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
