"""The input `score` reads: a match log, what happened in one match (typed like the rows)."""

import json
from dataclasses import field
from pathlib import Path

from .base import Checked, record
from .vocab import Alliance, Blank, MatchLevel


class LogError(ValueError):
    """The match log does not fit the season."""


@record
class Happened(Checked):
    """One line of a match log: an achievement and how many times it happened or held."""
    achievement: str = field(doc="Id of the Achievement. A threshold listed here is treated as reached (deemed).")
    period: str | Blank = field(doc="Id of the Period it is credited to. Blank.NOT_APPLICABLE for thresholds.")
    robot: int | Blank = field(doc="Which robot (1, 2, 3...) for robot achievements; Blank.NOT_APPLICABLE for alliance ones.")
    count: int = field(doc="How many times, in items. 1 or more.")
    counted: int | Blank = field(
        doc="For a state an Award pays per counted item (Award.each_beyond): how many items the state counted in "
            "each of these occurrences, in items ('3 robots on one bar': 3; two bars with different numbers: one "
            "line each). For a state counted in SETS (Measured.groups): the items counted on one holder copy (7 "
            "crates in one bin), and `count` the sets they make. Blank.NOT_APPLICABLE (the default) otherwise.",
        default=Blank.NOT_APPLICABLE)
    copies: tuple[int, ...] = field(
        doc="For a state counted in RUNS (Measured.groups): the numbers, along one holder copy, of the copies in "
            "the counted state ('slots 1, 2, 3, 5, 6, 7 of one rack hold a crate'), one line per holder copy; "
            "`count` is the runs they make, which `score` works out and checks. Empty (the default) otherwise.",
        default=())
    deemed_by: str | Blank = field(
        doc="For an occurrence a violation gives (a Deem: 'the contacted robot is awarded the top-bar points'): "
            "the id of the rule row (Requirement or Limit) whose tiers hold that Deem; the officials' call that it "
            "was given. `score` counts it like any other, checks that the rule deems an Award of this achievement "
            "credited to this period, and does not ask for the states the achievement needs (the robot was not "
            "in them). Blank.NOT_APPLICABLE (the default): it happened.", default=Blank.NOT_APPLICABLE)
    copy: int | Blank = field(
        doc="For an achievement a ceiling in each copy covers (Cap.each_copy_of): which copy of that Thing or Zone "
            "these occurrences are in, numbered 1 up to the copies its owner has; one line per copy. In JSON the key "
            "\"copy\". Blank.NOT_APPLICABLE (the default) otherwise.", default=Blank.NOT_APPLICABLE)


@record
class PenaltyGiven(Checked):
    """Penalties given to this alliance, as the rules broken give them: a second card is listed as a second card
    of the same kind, and `score` applies the season's AddsUp rows. Their points go to the opponent."""
    penalty: str = field(doc="Id of the Penalty.")
    robot: int | Blank = field(doc="Which robot's team received it, or Blank.NOT_APPLICABLE for the alliance.")
    count: int = field(doc="How many, in items. 1 or more.")


@record
class AllianceLog(Checked):
    """What one alliance did in a match. List each occurrence under the alliance it is credited to."""
    alliance: Alliance = field(doc="Which alliance.")
    happened: tuple[Happened, ...] = field(doc="Achievements credited to this alliance.")
    penalties: tuple[PenaltyGiven, ...] = field(doc="Penalties given to this alliance.")


@record
class MatchLog(Checked):
    """Everything a scorer needs about one match. Estimates belong to the caller, never to the model.
    As JSON: {"level": "QUALIFICATION", "events": ["event.x"], "alliances": [{"alliance": "RED", "happened":
    [{"achievement": "ach.x", "period": "period.y" or null, "robot": 1 or null, "count": 1, "counted": 3 (only for
    a state paid per counted item), "deemed_by": "req.x" (only for an award a rule's Deem gave)}], "penalties":
    [{"penalty": "pen.z", "robot": 2 or null, "count": 1}]}, {"alliance": "BLUE", ...}]}. Leave out what did not
    happen. List a state an achievement needs (its Observed.conditions) for the alliance or robot in it. Add
    "first_disqualified": "RED" when both alliances are disqualified in a playoff match."""
    level: MatchLevel = field(doc="Qualification or playoff.")
    alliances: tuple[AllianceLog, ...] = field(doc="One entry per alliance.")
    events: tuple[str, ...] = field(doc="Ids of the EventKind rows the match's event is of, one for each way the "
                                        "sources sort events. Empty: not stated; a threshold that differs by kind "
                                        "of event then gives no number.", default=())
    first_disqualified: Alliance | Blank = field(
        doc="In a playoff match where both alliances are disqualified: the alliance whose disqualifying penalty came "
            "first, which alone is disqualified and loses (`explain PenaltyEffect`). Blank.NOT_APPLICABLE (the "
            "default) otherwise.", default=Blank.NOT_APPLICABLE)


def read_log(path: str | Path) -> MatchLog:
    """A match log from a JSON file (the form is in MatchLog's meaning)."""
    return log_from_json(json.loads(Path(path).read_text(encoding="utf-8")))


def _objects(items: object, what: str) -> list[dict]:
    """A list of JSON objects, or a LogError naming what was not one."""
    if not isinstance(items, list) or not all(isinstance(x, dict) for x in items):
        raise LogError(f"{what} must be a list of JSON objects, not {json_kind(items)}")
    return items


def json_kind(x: object) -> str:
    """What a parsed JSON value is, in the words a log writer knows."""
    if isinstance(x, list):
        return "a list with " + (", ".join(sorted({json_kind(v) for v in x})) or "nothing") + " in it"
    return {dict: "an object", str: "text", bool: "true or false", type(None): "null"}.get(type(x), "a number")


def log_from_json(raw: dict) -> MatchLog:
    """A match log from its JSON form, already parsed (one line of a JSON Lines file of logs). A log that is not a
    JSON object, or whose alliances, happenings or penalties are not lists of objects, is a LogError."""
    na = Blank.NOT_APPLICABLE
    if not isinstance(raw, dict):
        raise LogError(f"a match log is a JSON object (`explain MatchLog`), not {json_kind(raw)}")

    def opt(x):
        return na if x is None else x
    first = raw.get("first_disqualified")
    return MatchLog(level=MatchLevel[raw["level"]], events=tuple(raw.get("events", ())),
                    first_disqualified=na if first is None else Alliance[first], alliances=tuple(
        AllianceLog(alliance=Alliance[a["alliance"]],
                    happened=tuple(Happened(achievement=h["achievement"], period=opt(h.get("period")),
                                            robot=opt(h.get("robot")), count=h.get("count", 1),
                                            counted=opt(h.get("counted")), copies=tuple(h.get("copies", ())),
                                            deemed_by=opt(h.get("deemed_by")), copy=opt(h.get("copy")))
                                   for h in _objects(a.get("happened", []), "an alliance's happened")),
                    penalties=tuple(PenaltyGiven(penalty=p["penalty"], robot=opt(p.get("robot")), count=p.get("count", 1))
                                    for p in _objects(a.get("penalties", []), "an alliance's penalties")))
        for a in _objects(raw["alliances"], "alliances")))
