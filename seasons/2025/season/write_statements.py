"""Write season/statements.jsonl from the ST list the season file builds beside its rows.

Two additions, each read by hand from the statement check's UNTRACED list:
- CITING: a section sentence ("the rules in this section apply at all times"; "dimensions ... measured with a
  tolerance") or a rule sentence that points at its table ("per Table 8-3") names every row citing that key, listed
  by statement_kit.citing (the sanctioned way; never a walker of our own).
- USES: rows a statement's words use (made by another statement of the same key), named in its `object`.
"""
import json
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "skills" / "season-rules-breakdown" / "references"))
from statement_kit import citing  # noqa: E402

ns = runpy.run_path(str(HERE / "season.py"))
ST = ns["ST"]

CITING = {"st.8.4-1": "8.4", "st.8.6-1": "8.6", "st.8.8-1": "8.8", "st.r501-1": "R501", "st.r505-1": "R505",
          "st.r621-1": "R621", "st.r622-1": "R622"}
USES = {
    "st.g409-3": ["ach.scoring-element-herded", "ach.scoring-element-stuck"],
    "st.g425-1": ["limit.g211-pin"],
    "st.r102-1": ["limit.g303-g-overhang", "thing.minor-protrusion"],
    "st.r104-1": ["limit.g303-g-perimeter"], "st.r104-2": ["limit.g303-g-height"],
    "st.r105-1": ["zone.robot-perimeter-projection"], "st.r303-1": ["thing.robot-software"],
    "st.r401-1": ["thing.bumper-segment"],
    "st.r405-1": ["dim.bumper-zone-bottom", "dim.bumper-zone-top", "limit.g413-e-bottom", "limit.g413-e-top",
                  "limit.g414-bottom", "limit.g414-top", "zone.bumper-zone"],
    "st.r406-1": ["thing.robot-perimeter-corner"], "st.r411-1": ["thing.bumper-cover"],
    "st.r504-2": ["thing.motor-controller", "thing.pneumatics-controller", "thing.relay-module", "thing.servo-controller"],
    "st.r506-1": ["thing.roborio"], "st.r607-1": ["thing.robot-battery-terminal"], "st.r610-1": ["thing.branch-circuit"],
    "st.r612-1": ["thing.main-breaker"], "st.r615-1": ["thing.roborio-power-circuit"], "st.r616-1": ["thing.rpm", "thing.vrm"],
    "st.r617-1": ["thing.pd-radio-ports", "thing.pdh-non-switchable-fused-channel", "thing.pdp2-channel",
                  "thing.radio-supply-circuit"],
    "st.r620-1": ["thing.fuse"], "st.r702-1": ["req.r616-om5p", "thing.vh-109", "thing.wireless-bridge"],
    "st.r704-1": ["thing.port-http", "thing.port-tcp", "thing.port-udp"], "st.r707-1": ["thing.event-location-tag"],
    "st.r713-1": ["thing.mxp-connection"], "st.r803-1": ["thing.pneumatic-cylinder-actuator", "thing.pneumatic-tubing"],
    "st.r804-1": ["thing.pneumatic-part-kind"],
    "st.r805-a-compressor": ["thing.pneumatic-components", "thing.pneumatic-pressure-gauge"],
    "st.r806-1": ["limit.r501-compressor-count"], "st.r808-1": ["thing.pneumatic-pressure-regulator"],
    "st.r809-1": ["thing.pneumatic-filter", "thing.pneumatic-storage-tank"],
    "st.r810-1": ["limit.r805-e-stored-gauge", "limit.r805-e-working-gauge", "thing.pneumatic-pressure-gauge"],
    "st.r813-a-1": ["thing.pneumatic-vent-plug"],
    "st.6.4-1": ["game"], "st.6.8-1": ["ach.controls-2-coral-long"], "st.6.2-1": ["thing.driver", "thing.human-player"],
    "st.5-1": ["thing.arena"], "st.5.2-5": ["zone.behind-human-starting-line"], "st.5.4-1": ["period.last-20"],
    "st.5.4.1-2": ["ach.cage-deep"], "st.5.4.2-1": ["zone.above-net"], "st.5.5-1": ["thing.processor-algae-holder"],
    "st.5.6.1-1": ["zone.driver-station"], "st.6.3.4.1-b-1": ["ach.coral-fully-supported", "limit.g303-h"],
    "st.6.8b-1": ["ach.algae-through-processor"],
    "st.6.5.1-2": ["ach.coral-scored", "award.coral-l2-auto", "award.coral-l2-teleop", "award.coral-l3-auto",
                   "award.coral-l3-teleop", "award.coral-l4-auto", "award.coral-l4-teleop"],
    "st.6.5.2-3": ["ach.on-deep-cage", "ach.on-shallow-cage"], "st.6.5.2-1": ["award.leave"], "st.6.5.2-2": ["award.park"],
    "st.6.3.1-1": ["zone.behind-human-starting-line", "zone.technician-area"],
    "st.table-8-2-head": ["thing.loads-all"], "st.table-8-3-1": ["limit.r621-one-protection"], "st.table-8-5-5": ["thing.port-http"],
}
by_id = {s["id"]: s for s in ST}
for sid, key in CITING.items():
    s = by_id[sid]
    s["rows"] = list(dict.fromkeys(s["rows"] + citing(HERE / "season.py", key)))
for sid, extra in USES.items():
    s = by_id[sid]
    s["object"] = list(dict.fromkeys(s["object"] + [x for x in extra if x not in s["rows"]]))
seen = set()
for s in ST:
    assert s["id"] not in seen, s["id"]
    seen.add(s["id"])
(HERE / "statements.jsonl").write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in ST), encoding="utf-8")
print(f"{len(ST)} statements -> {HERE / 'statements.jsonl'}")
