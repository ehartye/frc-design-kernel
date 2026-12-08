"""The referee: it decides a match's states, scorings and computed violations from what an engine reports happened
(snapshots, `explain Snapshot`), as the match runs, and writes the match log `score` pays.

    ref = Referee(season, geometry)            # holds the season, its geometry and its dispute readings
    match = ref.begin(level="QUALIFICATION")   # one match
    fixed = match.observation_schedule()       # fixed snapshot times and horizon in seconds
    reply = match.step(snapshot)               # that tick's state changes and violations; apply from the next tick
    result = match.end()                       # the log, its score, credits, timeline, violations, undecided tests
    result = ref.run(snapshots)                # the same in one call; ref.run_matches(matches) for many

The engine never waits on the referee: each step answers that tick's changes, which the engine applies from its next
tick; the referee pays by its own states either way. With open disputes, every answer is given under each reading."""

import json
from math import isfinite

from .batch import match_json, variants
from .catalog import MODEL_VERSION
from .field import EventKind, Game
from .geometry import season_geometry
from .matchlog import LogError, log_from_json
from .readings import open_disputes
from .referee_credit import Credits
from .referee_facts import Facts
from .referee_index import Index
from .referee_passage import passage_stage_roles
from .referee_rules import Rules
from .referee_routes import RouteChecks
from .referee_states import StateBook, Undecided
from .referee_world import RefereeInputError, World
from .score import score
from .season import Season
from .vocab import Alliance, MatchLevel

FORMAT = "game_model referee"
SEASONS_OWN = object()
"""The geometry default: the season's own field geometry (`season_geometry`), None when it has none."""

__all__ = ["FORMAT", "Match", "Referee", "RefereeInputError", "begin", "passage_stage_roles", "referee_match", "referee_matches"]


class _Core:
    """One reading's referee for one match."""

    def __init__(self, ix: Index, level: MatchLevel, events: tuple, world: World, running: bool = True) -> None:
        self.ix, self.undecided = ix, Undecided()
        self.book = StateBook(ix, self.undecided)
        self.facts = Facts(ix, world, self.book, running)
        self.credits = Credits(ix, level, self.facts, self.book, self.undecided)
        self.rules = Rules(ix, self.facts, self.book, self.undecided, events)
        self.routes = RouteChecks(ix, events)

    def tick(self, world: World, first: bool) -> dict:
        t = world.t
        self.facts.new_tick(world.changed)
        self.credits.checks(t, inclusive=False)
        changes = self.book.tick(self.facts, world, t, first)
        past_leads = len(self.credits.credit_leads)
        changes += self.credits.events(world, t)
        violations = self.rules.tick(world, t, first)
        deliveries, route_violations = self.routes.observe(world, self.rules)
        violations.extend(route_violations)
        self.credits.moments(world, t)
        self.credits.checks(t, inclusive=True, full_roster_at_rest=world.full_roster_at_rest)
        result = {"changes": changes, "violations": violations}
        if deliveries:
            result["delivery_verdicts"] = deliveries
        if len(self.credits.credit_leads) > past_leads:
            result["credit_leads"] = self.credits.credit_leads[past_leads:]
        return result

    def end(self, world: World, level: MatchLevel, events: tuple) -> dict:
        self.facts.new_tick()
        self.credits.finish(world.t)
        self.rules.finish(world.t)
        violations = self.rules.violations()
        log = self.credits.log_json(level, events, self.rules.penalties(world, violations), world)
        try:
            paid = match_json(self.ix.season, score(self.ix.season, log_from_json(log)))
        except (LogError, KeyError, ValueError, TypeError) as e:
            paid = {"error": f"log problem ({type(e).__name__}): {e}"}
        result = {"log": log, "score": paid, "credits": self.credits.credits(), "timeline": self.book.timeline,
                  "violations": violations, "undecided": self.undecided.entries(), "events": self.credits.seen}
        self.routes.finish()
        if self.routes.verdicts:
            result["delivery_verdicts"] = list(self.routes.verdicts)
        if self.credits.rest_checks:
            result["rest_checks"] = list(self.credits.rest_checks.values())
        if self.credits.credit_leads:
            result["credit_leads"] = list(self.credits.credit_leads)
        return result


class Match:
    """One match being refereed: `step` each snapshot in time order, then `end`."""

    def __init__(self, referee: "Referee", level: MatchLevel | str, events: tuple, *,
                 occupied_slot: tuple[Alliance | str, int] | None = None) -> None:
        self.level = level if isinstance(level, MatchLevel) else _level(level)
        self.events = _events(referee.season, events)
        game = referee.season.of_type(Game)[0]
        slots = int(game.robots_per_alliance.si)
        full_count = int(game.alliances.si) * slots
        if occupied_slot is not None:
            alliance, slot = occupied_slot
            if isinstance(alliance, str) and alliance in Alliance.__members__:
                alliance = Alliance[alliance]
            if not isinstance(alliance, Alliance):
                raise RefereeInputError("rehearsal.alliance: use RED or BLUE")
            if type(slot) is not int or not 1 <= slot <= slots or full_count < 2:
                raise RefereeInputError("rehearsal.slot: select one native slot from a match with other robots")
            occupied_slot = (alliance, slot)
        self.world = World(rows=referee.season.rows, robots_in_match=full_count,
                           field_keys=referee.field_keys, occupied_slot=occupied_slot)
        self.cores = [(name, _Core(ix, self.level, self.events, self.world, referee.running))
                      for name, ix in referee.built()]
        self.disputed = [d.id for d in open_disputes(referee.season)]
        self.done = False

    def observation_schedule(self) -> dict:
        """Fixed snapshot `times` in seconds, sorted and unique across readings, and their last time, `horizon`.

        Available before the first snapshot. `readings` gives each reading's `match_end` on the game clock.
        Send rule-visible changes and field events as they occur too.
        """
        times, readings = set(), []
        for name, core in self.cores:
            times.update(core.ix.observation_times())
            times.update(core.credits.observation_times())
            reading = {"reading": name, "match_end": core.ix.match_end}
            rest_checks = core.credits.rest_schedule()
            if rest_checks:
                reading["rest_checks"] = rest_checks
            leads = core.credits.lead_schedule()
            if leads:
                reading["credit_leads"] = leads
            readings.append(reading)
        return {"times": sorted(times), "horizon": max(times), "readings": readings}

    def active_credit_windows(self, state_id: str) -> dict:
        """Declared active scoring windows in a credit-lead family's awards, without grace.

        Eligible means the supported state conditions hold. Unknown eligibility stays null. To earn credit
        each event still needs its actual passage and other applicable observations.
        """
        readings = [{"reading": name, "windows": core.credits.active_windows(state_id)}
                    for name, core in self.cores if any(state.id == state_id for state in core.credits.lead_states)]
        if not readings:
            raise RefereeInputError(f"{state_id!r} is not a credit-lead state in this match")
        return {"state": state_id, "readings": readings}

    def forecast_event_credit(self, state_id: str, alliance: str, at: float) -> dict:
        """Check timing and known lead conditions for a qualifying event at a proposed time.

        Scoring grace and competition use the same clock as measured events. This read-only check
        assumes the source event's physical evidence arrives. It neither observes an event nor pays points.
        """
        if type(at) not in (int, float) or not isfinite(at) or at < 0.:
            raise RefereeInputError("forecast time must be a finite nonnegative number")
        if self.world.t is not None and at < self.world.t:
            raise RefereeInputError("forecast time precedes the current observation")
        if alliance not in ("BLUE", "RED"):
            raise RefereeInputError("forecast alliance must be BLUE or RED")
        readings = [{"reading": name, **core.credits.forecast_event_credit(state_id, Alliance[alliance], at)}
                    for name, core in self.cores if any(state.id == state_id for state in core.credits.lead_states)]
        if not readings:
            raise RefereeInputError(f"{state_id!r} is not a credit-lead state in this match")
        return {"state": state_id, "alliance": alliance, "at": at, "readings": readings}

    def step(self, snapshot: dict) -> dict:
        """Read one snapshot (full first, then full or sparse) and decide that tick: {"t", "readings": [{"reading",
        "changes": [StateChange], "violations": [Violation, as it began]}]}, one reading unless a dispute is open."""
        if self.done:
            raise RefereeInputError("the match has ended; begin another")
        first = self.world.t is None
        self.world.apply(snapshot)
        return {"t": self.world.t, "readings": [{"reading": name, **core.tick(self.world, first)}
                                                for name, core in self.cores]}

    def end(self) -> dict:
        """The match result: under each reading, the match log, its score, the credits (asserted or not), the state
        timeline, the violations with their costs, the tests not decided with their missing facts, and the field
        events with what each was credited as."""
        if self.world.t is None:
            raise RefereeInputError("the match has no snapshot")
        self.done = True
        result = {"format": FORMAT, "model_version": MODEL_VERSION, "level": self.level.name,
                  "events": list(self.events), "disputed": self.disputed,
                  "readings": [{"reading": name, **core.end(self.world, self.level, self.events)}
                               for name, core in self.cores]}
        if self.world.occupied_slot is not None:
            alliance, slot = self.world.occupied_slot
            result["rehearsal"] = {"alliance": alliance.name, "slot": slot, "robot": next(iter(self.world.robots)),
                                   "full_match_robot_count": self.world.robots_in_match}
        return result


def _level(name: str) -> MatchLevel:
    if name not in MatchLevel.__members__:
        raise RefereeInputError(f"level: {name!r} is not a match level ({', '.join(MatchLevel.__members__)})")
    return MatchLevel[name]


def _events(season: Season, events: tuple) -> tuple[str, ...]:
    out = []
    for raw in events:
        eid = raw.id if isinstance(raw, EventKind) else raw
        row = season.rows.get(eid) if isinstance(eid, str) else None
        if not isinstance(row, EventKind):
            raise RefereeInputError(f"events: {raw!r} is not an EventKind of this season")
        out.append(row.id)
    return tuple(out)


class Referee:
    """A season and its field geometry, held across matches; each reading of an open dispute is built the first time
    a match needs it, and kept."""

    def __init__(self, season: Season, geometry: object = SEASONS_OWN, running: bool = True) -> None:
        """`running`: keep piece-state counts running through each match (referee_running); False works every
        count out in full at every snapshot, the oracle the running counts are checked against."""
        self.season, self.running = season, running
        self.geometry = season_geometry(season) if geometry is SEASONS_OWN else geometry
        self.field_keys: dict = {}
        for item in getattr(self.geometry, "items", ()):
            self.field_keys.setdefault(item.of, set()).add((item.alliance, item.copy))
        self._built: list | None = None

    def built(self) -> list[tuple]:
        """(reading name, Index) for each reading: (None, the season) when no dispute is open."""
        if self._built is None:
            self._built = [(name, Index(s, self.geometry)) for name, s in variants(self.season)]
        return self._built

    def begin(self, level: MatchLevel | str = MatchLevel.QUALIFICATION, events: tuple = ()) -> Match:
        """A new match; `events`: ids of the EventKind rows of the event it is played at (MatchLog.events)."""
        return Match(self, level, events)

    def begin_rehearsal(self, alliance: Alliance | str, slot: int, level: MatchLevel | str = MatchLevel.QUALIFICATION,
                        events: tuple = ()) -> Match:
        """Judge one declared occupied slot with the season's rules and clock."""
        return Match(self, level, events, occupied_slot=(alliance, slot))

    def run(self, snapshots, level: MatchLevel | str = MatchLevel.QUALIFICATION, events: tuple = ()) -> dict:
        """Referee one match from an iterable of snapshots: what `end` gives."""
        return self._run(self.begin(level, events), snapshots)

    def run_rehearsal(self, snapshots, alliance: Alliance | str, slot: int,
                      level: MatchLevel | str = MatchLevel.QUALIFICATION, events: tuple = ()) -> dict:
        """Replay a declared rehearsal through the same referee as live stepping."""
        return self._run(self.begin_rehearsal(alliance, slot, level, events), snapshots)

    @staticmethod
    def _run(match: Match, snapshots) -> dict:
        for snap in snapshots:
            match.step(snap)
        return match.end()

    def run_matches(self, matches) -> list[dict]:
        """Referee many recorded matches, each {"level", "events", "snapshots"} (or one line of JSON text of it); a
        match that cannot be refereed gives {"error": ...} and the others go on."""
        out = []
        for raw in matches:
            try:
                m = json.loads(raw) if isinstance(raw, str) else raw
                if not isinstance(m, dict) or not isinstance(m.get("snapshots"), list):
                    raise RefereeInputError('a match is a JSON object {"level", "events", "snapshots": [...]}')
                out.append(self.run(m["snapshots"], m.get("level", "QUALIFICATION"), tuple(m.get("events", ()))))
            except (RefereeInputError, LogError, KeyError, ValueError, TypeError) as e:
                out.append({"error": f"match problem ({type(e).__name__}): {e}"})
        return out


def begin(season: Season, geometry: object = SEASONS_OWN, level: MatchLevel | str = MatchLevel.QUALIFICATION,
          events: tuple = ()) -> Match:
    """One match on a season and its geometry (a Referee made for it alone)."""
    return Referee(season, geometry).begin(level, events)


def referee_match(season: Season, snapshots, geometry: object = SEASONS_OWN,
                  level: MatchLevel | str = MatchLevel.QUALIFICATION, events: tuple = ()) -> dict:
    """The one-call form: one match from an iterable of snapshots."""
    return Referee(season, geometry).run(snapshots, level, events)


def referee_matches(season: Season, matches, geometry: object = SEASONS_OWN) -> list[dict]:
    """Many recorded matches in one process, the season, geometry and readings built once."""
    return Referee(season, geometry).run_matches(matches)
