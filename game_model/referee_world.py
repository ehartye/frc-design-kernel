"""What the referee holds of a match: the bodies its snapshots report (`explain Snapshot`), read and checked, each
later snapshot applied over what is held (a sparse snapshot gives only the bodies whose values changed)."""

from dataclasses import dataclass, field, fields
from math import isfinite

from .quantities import Count
from .referee_types import (CrossingDirection, DeliveryCrossing, FieldEvent, PartPlace, PassageEntry, PersonFacts, PersonHandling,
                            PieceDelivery,
                            PieceFacts, RobotFacts, Snapshot, StateFact, Touch)
from .scoring import CreditLead
from .vocab import Alliance, Belonging, Blank, Handling, ThingKind
from .vocab_select import PartRole

NA = Blank.NOT_APPLICABLE
SETTINGS = " settings"
"""In World.changed: some field thing's setting was given (a body id has no spaces, so no body is named this)."""
KEY_ALLIANCE = {"blue": Alliance.BLUE, "red": Alliance.RED, "none": NA}


class RefereeInputError(ValueError):
    """A snapshot that does not fit the format or the season; the message names the place."""


def key_text(of: str, alliance: object, copy: int) -> str:
    """A field thing's key in the geometry's words: 'thing.bin blue 1'."""
    return f"{of} {alliance.name.lower() if isinstance(alliance, Alliance) else 'none'} {copy}"


def parse_key(text: object, where: str, rows: dict) -> tuple:
    """(row id, Alliance or NOT_APPLICABLE, copy) of a key '<row id> <blue|red|none> <copy>' naming a Thing or Zone."""
    parts = text.split(" ") if isinstance(text, str) else []
    if len(parts) != 3 or parts[1] not in KEY_ALLIANCE or not parts[2].isdigit() or int(parts[2]) < 1:
        raise RefereeInputError(f"{where}: {text!r} is not a field thing's key '<row id> <blue|red|none> <copy>'")
    if type(rows.get(parts[0])).__name__ not in ("Thing", "Zone"):
        raise RefereeInputError(f"{where}: {parts[0]!r} is not a Thing or Zone of the season")
    return parts[0], KEY_ALLIANCE[parts[1]], int(parts[2])


@dataclass(slots=True)
class Part:
    plan: tuple | None
    band: tuple | None
    upright_height_m: float | None


@dataclass(slots=True)
class Edge:
    """One side of a touch, seen from `body`: what it touches, whether that bears its weight, and the parts."""
    other: str
    held_up: bool
    part: str
    other_part: str
    at: tuple | None


@dataclass(slots=True)
class Robot:
    alliance: Alliance
    slot: int
    parts: dict
    touches: tuple


@dataclass(slots=True)
class PersonNow:
    role: str
    alliance: object
    team_slot: int | None


@dataclass(slots=True)
class PieceNow:
    kind: str
    alliance: object
    at: tuple
    holder: str | None
    person_custody: PersonHandling | None
    borne_by: str | None
    touches: tuple


@dataclass(slots=True)
class Event:
    key: str
    of: str
    alliance: object
    copy: int
    piece: str | None
    piece_facts: PieceNow | None
    robot: str | None
    person: str | None
    at: float
    direction: CrossingDirection | None
    entry: PassageEntry | None


def _names(record: type) -> set[str]:
    return {f.name for f in fields(record)}


def _keys(value: object, where: str, record: type, required: tuple) -> dict:
    if not isinstance(value, dict):
        raise RefereeInputError(f"{where}: is not a JSON object (`explain {record.__name__}`)")
    unknown = sorted(set(value) - _names(record))
    if unknown:
        raise RefereeInputError(f"{where}.{unknown[0]}: is not a field of {record.__name__} (`explain "
                                f"{record.__name__}`)")
    lacking = [k for k in required if k not in value]
    if lacking:
        raise RefereeInputError(f"{where}.{lacking[0]}: is missing")
    return value


def _number(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RefereeInputError(f"{where}: is {value!r}, not a number")
    return float(value)


def _upright_height(value: object, where: str) -> float | None:
    if value is None:
        return None
    try:
        height = _number(value, where)
    except OverflowError:
        height = float("inf")
    if not isfinite(height) or height < 0:
        raise RefereeInputError(f"{where}: must be a finite nonnegative height in metres")
    return height


def _numbers(value: object, where: str, sizes: tuple) -> tuple | None:
    if value is None or value == []:
        return None
    if not isinstance(value, list) or len(value) not in sizes:
        raise RefereeInputError(f"{where}: is not a list of {' or '.join(map(str, sizes))} numbers")
    return tuple(_number(v, f"{where}[{i}]") for i, v in enumerate(value))


def _plan(value: object, where: str) -> tuple | None:
    if value is None or value == []:
        return None
    if not isinstance(value, list) or len(value) < 3:
        raise RefereeInputError(f"{where}: is not a list of at least 3 corners [x, y]")
    return tuple(_numbers(c, f"{where}[{i}]", (2,)) for i, c in enumerate(value))


def _id(value: object, where: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise RefereeInputError(f"{where}: is not an id (text)")
    return value


def _touches(value: object, where: str) -> tuple:
    if not isinstance(value, list):
        raise RefereeInputError(f"{where}: is not a list of touches")
    out = []
    for i, raw in enumerate(value):
        at = f"{where}[{i}]"
        _keys(raw, at, Touch, ("other", "kind"))
        if raw["kind"] not in ("CONTACT", "SUPPORT"):
            raise RefereeInputError(f"{at}.kind: is {raw['kind']!r}; use CONTACT or SUPPORT")
        parts = [raw.get(k, "") or "" for k in ("part", "other_part")]
        for k, p in zip(("part", "other_part"), parts):
            if p and p not in PartRole.__members__:
                raise RefereeInputError(f"{at}.{k}: {p!r} is not a part role (`explain PartRole`)")
        out.append(Edge(other=_id(raw["other"], f"{at}.other"), held_up=raw["kind"] == "SUPPORT", part=parts[0],
                        other_part=parts[1], at=_numbers(raw.get("at"), f"{at}.at", (3,))))
    return tuple(out)


def _alliance(value: object, where: str) -> Alliance:
    if value not in ("RED", "BLUE"):
        raise RefereeInputError(f"{where}: is {value!r}; use RED or BLUE")
    return Alliance[value]


def read_robot(raw: object, where: str) -> Robot:
    _keys(raw, where, RobotFacts, ("alliance", "slot", "parts"))
    slot = raw["slot"]
    if isinstance(slot, bool) or not isinstance(slot, int) or slot < 1:
        raise RefereeInputError(f"{where}.slot: is {slot!r}, not a robot number 1 or more")
    if not isinstance(raw["parts"], dict):
        raise RefereeInputError(f"{where}.parts: is not a JSON object from part role to its place")
    parts = {}
    for role, place in raw["parts"].items():
        at = f"{where}.parts.{role}"
        if role not in PartRole.__members__:
            raise RefereeInputError(f"{at}: {role!r} is not a part role (`explain PartRole`)")
        _keys(place, at, PartPlace, ())
        parts[role] = Part(plan=_plan(place.get("plan"), f"{at}.plan"),
                           band=_numbers(place.get("band"), f"{at}.band", (2,)),
                           upright_height_m=_upright_height(place.get("upright_height_m"), f"{at}.upright_height_m"))
    return Robot(alliance=_alliance(raw["alliance"], f"{where}.alliance"), slot=slot, parts=parts,
                 touches=_touches(raw.get("touches", []), f"{where}.touches"))


def read_custody(raw: object, where: str, people: dict | None) -> PersonHandling | None:
    if raw is None:
        return None
    _keys(raw, where, PersonHandling, ("person", "mode"))
    person = _id(raw["person"], f"{where}.person")
    if person is None or person not in (people or {}):
        raise RefereeInputError(f"{where}.person: {person!r} is not a registered person")
    mode = raw["mode"]
    if not isinstance(mode, str) or mode not in Handling.__members__:
        raise RefereeInputError(f"{where}.mode: use HELD or IMMEDIATE_TRANSFER")
    return PersonHandling(person=person, mode=Handling[mode])


def read_piece(raw: object, where: str, rows: dict, people: dict | None) -> PieceNow:
    _keys(raw, where, PieceFacts, ("kind", "at"))
    if type(rows.get(raw["kind"])).__name__ != "Piece":
        raise RefereeInputError(f"{where}.kind: {raw['kind']!r} is not a Piece of the season")
    alliance = NA if raw.get("alliance") is None else _alliance(raw["alliance"], f"{where}.alliance")
    at = _numbers(raw["at"], f"{where}.at", (3,))
    if at is None:
        raise RefereeInputError(f"{where}.at: give [x, y, z]")
    holder = _id(raw.get("holder"), f"{where}.holder")
    custody = read_custody(raw.get("person_custody"), f"{where}.person_custody", people)
    if holder is not None and custody is not None:
        raise RefereeInputError(f"{where}: robot and person custody cannot both be reported")
    return PieceNow(kind=raw["kind"], alliance=alliance, at=at, holder=holder, person_custody=custody,
                    borne_by=_id(raw.get("borne_by"), f"{where}.borne_by"),
                    touches=_touches(raw.get("touches", []), f"{where}.touches"))


@dataclass
class World:
    """Every body as the snapshots so far report it, and this tick's events."""
    rows: dict
    robots_in_match: int
    field_keys: dict = field(default_factory=dict)
    occupied_slot: tuple[Alliance, int] | None = None
    t: float | None = None
    robots: dict = field(default_factory=dict)
    people: dict | None = None
    pieces: dict = field(default_factory=dict)
    settings: dict = field(default_factory=dict)
    events: list = field(default_factory=list)
    deliveries: tuple = ()
    full_roster_at_rest: bool = False
    tie_breaks: dict = field(default_factory=dict)
    asserted: dict = field(default_factory=dict)
    previous_piece_calls: dict = field(default_factory=dict)
    """Calls replaced this tick, for events dated before a piece's replacement call."""
    called: dict[str, float] = field(default_factory=dict)
    """First call time by state. Other eligible holders are known not to hold it from that call."""
    moved: set = field(default_factory=set)
    changed: set = field(default_factory=set)
    """The bodies the last snapshot gave, and every body either side of a touch or bearing of theirs before or after
    it (so its touches may differ), plus SETTINGS when it gave a setting: everything else is as the snapshot before
    held it (a referee may carry what it worked out from those through the match)."""
    _edges: dict | None = None

    def apply(self, raw: object) -> None:
        """Read one snapshot and hold it over what was held; refuse it, naming the place, when it does not fit."""
        _keys(raw, "snapshot", Snapshot, ("t",))
        t = _number(raw["t"], "snapshot.t")
        if self.t is not None and t <= self.t:
            raise RefereeInputError(f"snapshot.t: {t} is not later than the snapshot before ({self.t})")
        robots = raw.get("robots", {})
        pieces = raw.get("pieces", {})
        for name, value in (("robots", robots), ("pieces", pieces), ("settings", raw.get("settings", {}))):
            if not isinstance(value, dict):
                raise RefereeInputError(f"snapshot.{name}: is not a JSON object keyed by id")
        if self.t is None:
            if self.occupied_slot is not None and len(robots) != 1:
                raise RefereeInputError("snapshot.robots: the first rehearsal snapshot needs one robot")
            if self.occupied_slot is None and len(robots) != self.robots_in_match:
                raise RefereeInputError(f"snapshot.robots: the first snapshot gives every robot ({self.robots_in_match} "
                                        f"in a match), not {len(robots)}")
        new_robots = {_body_id(k, "snapshot.robots"): read_robot(v, f"snapshot.robots.{k}") for k, v in robots.items()}
        if self.t is None and self.occupied_slot is not None:
            name, robot = next(iter(new_robots.items()))
            alliance, slot = self.occupied_slot
            if (robot.alliance, robot.slot) != (alliance, slot):
                raise RefereeInputError(f"snapshot.robots.{name}: the rehearsal selects {alliance.name} slot {slot}")
        for k, r in new_robots.items():
            old = self.robots.get(k)
            if old is None and self.t is not None:
                raise RefereeInputError(f"snapshot.robots.{k}: is not a robot of the first snapshot")
            if old is not None and (old.alliance, old.slot) != (r.alliance, r.slot):
                raise RefereeInputError(f"snapshot.robots.{k}: its alliance and slot are fixed for the match")
        people = self._people(raw, self.robots or new_robots)
        gone = []
        new_pieces = {}
        for k, v in pieces.items():
            _body_id(k, "snapshot.pieces")
            if v is None:
                gone.append(k)
            else:
                new_pieces[k] = read_piece(v, f"snapshot.pieces.{k}", self.rows, people)
        if people and new_pieces.keys() & people.keys():
            raise RefereeInputError("snapshot.pieces: a piece id is already a registered person")
        events = self._events(raw.get("events", []), t, new_pieces, new_robots, people)
        deliveries = self._deliveries(raw.get("deliveries", []), t, new_pieces, people)
        full_roster_at_rest = self._rest(raw.get("resting_robots", []), self.robots or new_robots)
        ties = self._read_tie_breaks(raw.get("tie_breaks", {}), t)
        for state in raw.get("states", ()) if isinstance(raw.get("states", []), list) else ():
            row = self.rows.get(state.get("state")) if isinstance(state, dict) and isinstance(state.get("state"), str) else None
            if isinstance(getattr(getattr(row, "test", None), "credit_lead", None), CreditLead):
                raise RefereeInputError(f"snapshot.states: {row.id} is computed from credited events")
        self.moved = {k for k, r in new_robots.items() if k in self.robots
                      and _plan_of(self.robots[k]) != _plan_of(r)}
        self.changed = _changed(self.robots, new_robots, self.pieces, pieces, new_pieces, deliveries)
        if raw.get("settings"):
            self.changed.add(SETTINGS)
        self.robots.update(new_robots)
        self._check_slots()
        self.people = people
        for k in gone:
            self.pieces.pop(k, None)
        self.pieces.update(new_pieces)
        for k, v in raw.get("settings", {}).items():
            parse_key(k, f"snapshot.settings.{k}", self.rows)
            if not isinstance(v, str):
                raise RefereeInputError(f"snapshot.settings.{k}: is not a setting's name")
            self.settings[k] = v
        self.t = t
        self.events = events
        self.deliveries = deliveries
        self.full_roster_at_rest = full_roster_at_rest
        self.tie_breaks.update(ties)
        self.previous_piece_calls = {}
        self._states(raw.get("states", []), t)
        self._check_bodies(new_robots, new_pieces)
        self._edges = None

    def _read_tie_breaks(self, raw: object, t: float) -> dict:
        where = "snapshot.tie_breaks"
        if not isinstance(raw, dict):
            raise RefereeInputError(f"{where}: give an object keyed by credit-lead state id")
        result = {}
        for state, name in raw.items():
            test = getattr(self.rows.get(state), "test", None)
            if not isinstance(getattr(test, "credit_lead", None), CreditLead):
                raise RefereeInputError(f"{where}.{state}: the season has no such credit-lead state")
            if t > float(test.decided_at):
                raise RefereeInputError(f"{where}.{state}: a tie break must arrive by the state's decision time")
            if not isinstance(name, str) or name not in ("RED", "BLUE"):
                raise RefereeInputError(f"{where}.{state}: choose RED or BLUE")
            alliance = Alliance[name]
            if state in self.tie_breaks and self.tie_breaks[state] is not alliance:
                raise RefereeInputError(f"{where}.{state}: a different result was already supplied")
            result[state] = alliance
        return result

    @staticmethod
    def _rest(raw: object, roster: dict) -> bool:
        where = "snapshot.resting_robots"
        if not isinstance(raw, list):
            raise RefereeInputError(f"{where}: give a list of observed roster ids")
        names = {_body_id(name, where) for name in raw}
        if len(names) != len(raw) or not names <= roster.keys():
            raise RefereeInputError(f"{where}: every id must be a distinct robot of the match roster")
        return bool(roster) and names == roster.keys()

    def _people(self, snapshot: dict, robots: dict) -> dict | None:
        if "people" not in snapshot:
            return self.people
        where = "snapshot.people"
        if self.t is not None or not isinstance(snapshot["people"], dict):
            raise RefereeInputError(f"{where}: give a roster object in the opening snapshot only")
        teams = {(robot.alliance, robot.slot) for robot in robots.values()}
        people = {}
        for name, person in snapshot["people"].items():
            at = f"{where}.{_body_id(name, where)}"
            _keys(person, at, PersonFacts, ("role", "alliance"))
            role_id = _id(person["role"], f"{at}.role")
            role = self.rows.get(role_id)
            if getattr(role, "kind", None) is not ThingKind.PERSON:
                raise RefereeInputError(f"{at}.role: requires a native person role")
            side = person["alliance"]
            side = NA if side is None else _alliance(side, f"{at}.alliance")
            if (side is NA) != (role.belongs is Belonging.SHARED):
                raise RefereeInputError(f"{at}.alliance: does not agree with the native role's ownership")
            team = person.get("team_slot")
            if role.belongs is Belonging.EACH_TEAM:
                if type(team) is not int or (side, team) not in teams:
                    raise RefereeInputError(f"{at}.team_slot: requires a team of the named alliance")
            elif team is not None:
                raise RefereeInputError(f"{at}.team_slot: only per-team roles refer to a team")
            if name in robots:
                raise RefereeInputError(f"{at}: the id is already a robot")
            people[name] = PersonNow(role_id, side, team)
        return people

    def _check_slots(self) -> None:
        seen = {}
        for k, r in self.robots.items():
            other = seen.setdefault((r.alliance, r.slot), k)
            if other != k:
                raise RefereeInputError(f"snapshot.robots.{k}: {other} already has {r.alliance.name} slot {r.slot}")

    def _events(self, raw: object, t: float, new_pieces: dict, new_robots: dict, people: dict | None) -> list:
        if not isinstance(raw, list):
            raise RefereeInputError("snapshot.events: is not a list of field events")
        out = []
        for i, e in enumerate(raw):
            at = f"snapshot.events[{i}]"
            _keys(e, at, FieldEvent, ("key",))
            of, alliance, copy = parse_key(e["key"], f"{at}.key", self.rows)
            self._event_copy(of, alliance, copy, f"{at}.key")
            piece = _id(e.get("piece"), f"{at}.piece")
            facts = None if piece is None else new_pieces.get(piece, self.pieces.get(piece))
            if piece is not None and facts is None:
                raise RefereeInputError(f"{at}.piece: {piece!r} is not a piece on the field")
            robot = _id(e.get("robot"), f"{at}.robot")
            if robot is not None and robot not in self.robots and robot not in new_robots:
                raise RefereeInputError(f"{at}.robot: {robot!r} is not a robot of the match")
            person = _id(e.get("person"), f"{at}.person")
            if person is not None and (person not in (people or {}) or robot is not None):
                raise RefereeInputError(f"{at}.person: requires one registered person and no robot actor")
            when = _number(e["at"], f"{at}.at") if "at" in e else t
            if not 0 <= when <= t or (self.t is not None and when <= self.t):
                raise RefereeInputError(f"{at}.at: event time {when} must be after the previous snapshot "
                                        f"and at or before its snapshot ({t})")
            direction = e.get("direction")
            if direction is not None and (not isinstance(direction, str) or
                                          direction not in CrossingDirection.__members__):
                raise RefereeInputError(f"{at}.direction: use FORWARD, REVERSE or leave it out")
            entry = self._entry(e.get("entry"), f"{at}.entry")
            out.append(Event(key=e["key"], of=of, alliance=alliance, copy=copy, piece=piece, piece_facts=facts,
                             robot=robot, person=person, at=when, direction=CrossingDirection[direction] if direction else None,
                             entry=entry))
        return out

    def _deliveries(self, raw: object, t: float, new_pieces: dict, people: dict | None) -> tuple:
        if not isinstance(raw, list):
            raise RefereeInputError("snapshot.deliveries: give a list of completed deliveries")
        out = []
        for i, row in enumerate(raw):
            at = f"snapshot.deliveries[{i}]"
            _keys(row, at, PieceDelivery, ("piece", "person", "released_at", "released_from", "crossings"))
            piece = _id(row["piece"], f"{at}.piece")
            person = _id(row["person"], f"{at}.person")
            if piece not in new_pieces or person not in (people or {}):
                raise RefereeInputError(f"{at}: give a fresh piece position and a registered person")
            if not all(map(isfinite, new_pieces[piece].at)):
                raise RefereeInputError(f"{at}: give a finite position on arrival")
            release = _number(row["released_at"], f"{at}.released_at")
            origin = _numbers(row["released_from"], f"{at}.released_from", (3,))
            crossings = row["crossings"]
            if origin is None or not all(map(isfinite, origin)) or not 0 <= release < t:
                raise RefereeInputError(f"{at}: give a finite release position and a release before arrival")
            if not isinstance(crossings, list) or not crossings:
                raise RefereeInputError(f"{at}.crossings: give the observed field crossings in order")
            links = []
            previous = release
            for n, c in enumerate(crossings):
                place = f"{at}.crossings[{n}]"
                _keys(c, place, DeliveryCrossing, ("key", "at"))
                parts = parse_key(c["key"], f"{place}.key", self.rows)
                when = _number(c["at"], f"{place}.at")
                if not previous < when <= t:
                    raise RefereeInputError(f"{place}.at: each crossing follows the preceding observation")
                previous = when
                links.append(DeliveryCrossing(key=key_text(*parts), at=when))
            out.append(PieceDelivery(piece=piece, person=person, released_at=release, released_from=origin,
                                     crossings=tuple(links)))
        return tuple(out)

    def _entry(self, value: object, where: str) -> PassageEntry | None:
        if value is None:
            return None
        _keys(value, where, PassageEntry, ("key", "at"))
        of, alliance, copy = parse_key(value["key"], f"{where}.key", self.rows)
        self._event_copy(of, alliance, copy, f"{where}.key")
        return PassageEntry(key=key_text(of, alliance, copy), at=_number(value["at"], f"{where}.at"))

    def _event_copy(self, of: str, alliance: object, copy: int, where: str) -> None:
        row = self.rows[of]
        if (row.belongs is Belonging.SHARED and alliance is not NA) or (
                row.belongs is Belonging.EACH_ALLIANCE and alliance is NA):
            raise RefereeInputError(f"{where}: {of} has no copy for that alliance key")
        if self.copy_exists(of, alliance, copy) is False:
            raise RefereeInputError(f"{where}: {key_text(of, alliance, copy)!r} names no existing field copy")

    def copy_exists(self, of: str, alliance: object, copy: int) -> bool | None:
        """Whether the geometry or the season's count establishes this copy. None if neither does."""
        placed = self.field_keys.get(of)
        if placed is not None:
            return (alliance, copy) in placed
        count = self.rows[of].copies
        return copy <= count.si if isinstance(count, Count) else None

    def _states(self, raw: object, t: float) -> None:
        """Hold each asserted state (`explain StateFact`): only a state with no typed condition that the field system
        or officials decide, by a holder of its kind, at or before this snapshot; a state decided once at a moment,
        never asserted otherwise later; a state only one alliance can hold, never held by both."""
        if not isinstance(raw, list):
            raise RefereeInputError("snapshot.states: is not a list of asserted states")
        for i, s in enumerate(raw):
            at = f"snapshot.states[{i}]"
            _keys(s, at, StateFact, ("state", "holder"))
            row = self.rows.get(s["state"])
            test = getattr(row, "test", None)
            if type(row).__name__ != "Achievement" or getattr(test, "nature", None) is None or test.nature.name !=                     "STATE" or row.actor.name not in ("ROBOT", "ALLIANCE", "ELEMENT", "PIECE"):
                raise RefereeInputError(f"{at}.state: {s['state']!r} is not an observed state of a robot, an alliance, "
                                        f"a field element or a piece")
            if test.defining:
                raise RefereeInputError(f"{at}.state: the referee decides {row.id} from its typed conditions; assert "
                                        f"only a state with none")
            if test.judged_by.name not in ("FIELD_SYSTEM", "OFFICIALS"):
                raise RefereeInputError(f"{at}.state: {row.id} is decided by {test.judged_by.name}; a snapshot asserts "
                                        f"only a state the field system or officials decide")
            holder = s["holder"]
            fits = {"ROBOT": holder in self.robots, "ALLIANCE": holder in ("RED", "BLUE"),
                    "PIECE": holder in self.pieces}.get(row.actor.name)
            if fits is None:
                parse_key(holder, f"{at}.holder", self.rows)
            elif not fits:
                raise RefereeInputError(f"{at}.holder: {holder!r} cannot hold {row.id} (a {row.actor.name.lower()} "
                                        f"state)")
            holds, count = s.get("holds", True), s.get("count", 1)
            when = _number(s["at"], f"{at}.at") if "at" in s else t
            if not isinstance(holds, bool) or when > t:
                raise RefereeInputError(f"{at}: holds is true or false, and at is not after the snapshot's time")
            if isinstance(count, bool) or not isinstance(count, int) or count < 1:
                raise RefereeInputError(f"{at}.count: is {count!r}; give how many times it holds, 1 or more")
            prior = self.asserted.get((row.id, holder))
            if getattr(test.decided_at, "si", None) is not None and prior is not None and prior[0] != holds:
                raise RefereeInputError(f"{at}: {row.id} is decided once, at {float(test.decided_at.si):g} s "
                                        f"(Observed.decided_at), and holds or not to the end of the match")
            if prior is not None and row.actor.name == "PIECE":
                self.previous_piece_calls.setdefault((row.id, holder), prior)
            self.asserted[(row.id, holder)] = (holds, when, count)
            self.called[row.id] = min(when, self.called.get(row.id, when))
            if test.one_alliance and all(self.asserted.get((row.id, a), (False,))[0] for a in ("RED", "BLUE")):
                raise RefereeInputError(f"{at}: {row.id} is held by one alliance only (Observed.one_alliance), and "
                                        f"both are asserted")

    def _check_bodies(self, robots: dict, pieces: dict) -> None:
        for group, items in (("robots", robots), ("pieces", pieces)):
            for k, body in items.items():
                for i, edge in enumerate(body.touches):
                    self._body(edge.other, f"snapshot.{group}.{k}.touches[{i}].other")
                if group == "pieces" and body.borne_by is not None:
                    self._body(body.borne_by, f"snapshot.pieces.{k}.borne_by")
                if group == "pieces" and body.holder is not None and body.holder not in self.robots:
                    raise RefereeInputError(f"snapshot.pieces.{k}.holder: {body.holder!r} is not a robot of the match")

    def _body(self, name: str, where: str) -> None:
        if name not in self.robots and name not in self.pieces:
            parse_key(name, where, self.rows) if " " in name else _unknown(name, where)

    def edges(self, body: str) -> list:
        """Every touch of a body, from either side, this tick."""
        if self._edges is None:
            found: dict = {}
            for name, item in list(self.robots.items()) + list(self.pieces.items()):
                touches = list(item.touches)
                if isinstance(item, PieceNow) and item.borne_by is not None:
                    touches.append(Edge(other=item.borne_by, held_up=True, part="", other_part="", at=None))
                for e in touches:
                    found.setdefault(name, []).append(e)
                    found.setdefault(e.other, []).append(Edge(other=name, held_up=False, part=e.other_part,
                                                              other_part=e.part, at=e.at))
            self._edges = found
        return self._edges.get(body, [])


def _changed(robots: dict, new_robots: dict, pieces: dict, given: dict, new_pieces: dict, deliveries: tuple = ()) -> set:
    """The bodies whose facts changed, and the bodies on the far side of their touches and bearings, before and after."""
    changed_robots = {k for k, r in new_robots.items() if robots.get(k) != r}
    changed_pieces = {
        k for k, raw_v in given.items()
        if (pieces.get(k) is not None if raw_v is None else pieces.get(k) != new_pieces[k])
    } | {d.piece for d in deliveries}
    out = changed_robots | changed_pieces
    bodies = (
        [robots.get(k) for k in changed_robots]
        + [new_robots[k] for k in changed_robots]
        + [pieces.get(k) for k in changed_pieces]
        + [new_pieces[k] for k in changed_pieces if k in new_pieces]
    )
    for body in bodies:
        if body is not None:
            out.update(e.other for e in body.touches)
            if isinstance(body, PieceNow) and body.borne_by is not None:
                out.add(body.borne_by)
    return out


def _plan_of(robot: Robot) -> tuple | None:
    part = robot.parts.get("ROBOT")
    return None if part is None else part.plan


def _body_id(name: str, where: str) -> str:
    if not name or " " in name:
        raise RefereeInputError(f"{where}: {name!r} is not an id (text without spaces)")
    return name


def _unknown(name: str, where: str) -> None:
    raise RefereeInputError(f"{where}: {name!r} is not a robot or piece of the match, nor a field thing's key")
