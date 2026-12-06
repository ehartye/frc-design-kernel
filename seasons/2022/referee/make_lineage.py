"""Write the distinct pre-score attempts and post-exit reentry control for manual §6.4.1."""

import json
from pathlib import Path
import sys

from make_probe import snapshots


def crossing(at, opening, direction="FORWARD"):
    return {"key": f"thing.{opening}-hub-opening none 1", "piece": "lineage-piece",
            "at": at, "direction": direction}


def sensed(at, entry):
    return {"key": "thing.hub-sensor-array none 1", "piece": entry["piece"], "at": at, "direction": "FORWARD",
            "entry": {k: entry[k] for k in ("key", "at")}}


start = next(snapshots())
upper, lower, fresh = crossing(3, "upper"), crossing(4, "lower"), crossing(7, "upper")
events = [upper, lower, sensed(5, lower), sensed(5.1, upper), crossing(6, "lower", "REVERSE"),
          fresh, sensed(8, fresh)]
frames = [{"t": event["at"], "events": [event]} for event in events]
frames[0]["pieces"] = {"lineage-piece": {"kind": "piece.cargo", "alliance": "RED", "at": [0, 0, 2.64161]}}
match = {"level": "QUALIFICATION", "events": [], "snapshots": [start, *frames, {"t": 160}]}
Path(sys.argv[1]).write_text(json.dumps(match, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
