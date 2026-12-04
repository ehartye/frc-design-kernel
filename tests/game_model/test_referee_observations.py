"""Fixed observations for an engine reporting to the native referee."""

import unittest
from dataclasses import replace
from fractions import Fraction

from game_model import (CheckedAt, CountedUntil, Coverage, Dispute, Instant, MatchLevel, Period, PeriodKind,
                        Season, Source, SourceKind, Treatment)
from game_model.referee import Referee

from . import referee_yard as yard
from .test_referee import reading

OFF_GRID = Instant(Fraction("60.125"))
LATER_TICK = 60.25
LEDGE_AWARD = next(aw for aw in yard.AWARDS if aw.achievement is yard.ON_LEDGE)


def observation_season() -> Season:
    """The invented yard, with support decided and checked at one fixed post-clock instant."""
    ledge = replace(yard.ON_LEDGE, test=replace(yard.ON_LEDGE.test, decided_at=OFF_GRID))
    award = replace(LEDGE_AWARD, achievement=ledge, assessed=CheckedAt(at=OFF_GRID, reached_by=yard.NA))
    return Season([r for r in yard.ROWS if r not in (yard.ON_LEDGE, LEDGE_AWARD)] + [ledge, award])


def observation_snapshots(times) -> list[dict]:
    """The same support fact at each tick. Only the referee's fixed observation changes its state."""
    robot = yard.robot("B1", touches=[{"other": "thing.ledge blue 1", "kind": "SUPPORT"}])
    return [yard.full(t, {"B1": robot}) for t in times]


def points(result: dict) -> int:
    return reading(result)["score"]["alliances"]["BLUE"]["match_points"]["si"]


class ObservationSchedule(unittest.TestCase):
    def test_off_grid_post_clock_check_changes_the_score(self):
        """Catches a schedule that stops at the clock or rounds an off-grid check onto the sender's grid."""
        ref = Referee(observation_season(), yard.geometry())
        fixed = float(OFF_GRID)
        self.assertEqual(points(ref.run(observation_snapshots((0.0, 10.0, 60.0, fixed, LATER_TICK)))), 5)
        self.assertEqual(points(ref.run(observation_snapshots((0.0, 10.0, 60.0, LATER_TICK)))), 0)
        self.assertEqual(points(ref.run(observation_snapshots((0.0, 10.0, 60.0)))), 0)

        match = ref.begin()
        schedule = match.observation_schedule()
        self.assertEqual(schedule, {"times": [0.0, 10.0, 60.0, fixed], "horizon": fixed,
                                    "readings": [{"reading": None, "match_end": 60.0}]})
        for snapshot in observation_snapshots(schedule["times"]):
            match.step(snapshot)
        self.assertEqual(points(match.end()), 5)

    def test_periods_deadlines_and_match_level(self):
        """Catches lost windows, reached-by times, grace after earlier periods, fixed states or level filtering."""
        window = Period(id="period.small", label="a small window", sources=yard.S, kind=PeriodKind.WINDOW,
                        start=Instant(Fraction("3.1")), end=Instant(Fraction("6.2")), control=yard.NA)
        sensed = next(a for a in yard.AWARDS if a.id == "award.orb-opening")
        event = replace(sensed, during=(window, yard.MAIN), assessed=CountedUntil(until=Instant(Fraction("60.4"))),
                        levels=(MatchLevel.QUALIFICATION,))
        checked = replace(LEDGE_AWARD, assessed=CheckedAt(at=Instant(Fraction("60.7")), reached_by=OFF_GRID),
                          levels=(MatchLevel.QUALIFICATION,))
        state = yard._alliance("ach.clock-note", decided_at=Instant(Fraction("60.3")))
        season = Season([r for r in yard.ROWS if r not in (sensed, LEDGE_AWARD)] + [window, event, checked, state])
        ref = Referee(season, yard.geometry())
        qual = ref.begin().observation_schedule()
        self.assertEqual(qual["times"], [0.0, 3.1, 6.2, 6.6, 10.0, 60.0, 60.125, 60.3, 60.4, 60.7])
        self.assertEqual(qual["horizon"], 60.7)
        playoff = ref.begin(level="PLAYOFF").observation_schedule()
        self.assertEqual(playoff["times"], [0.0, 3.1, 6.2, 10.0, 60.0, 60.3])
        self.assertEqual(playoff["horizon"], 60.3)

    def test_schedule_covers_every_open_reading(self):
        """Catches collapsed readings that lose an alternate check or mistake a reading's clock for the horizon."""
        season = observation_season()
        other = Source(id="src.note", label="a note", key="N1", kind=SourceKind.NUMBERED_RULE, document=yard.DOC,
                       page=1, quote="an invented note", coverage=Coverage.COVERED)
        check = CheckedAt(at=Instant(Fraction("60.375")), reached_by=yard.NA)
        disputes = [Dispute(id=f"dispute.{name}", label=name, sources=(yard.SRC, other), about=season.get(row),
                            field_name=field, followed=yard.SRC, overruled=other, overruled_says="the other time",
                            treatment=Treatment.UNRESOLVED, overruled_value=value)
                    for name, row, field, value in (("clock", "game", "match_end", Instant(Fraction("60.25"))),
                                                    ("check", LEDGE_AWARD.id, "assessed", check))]
        base = Referee(season, yard.geometry()).begin().observation_schedule()
        self.assertEqual(base["times"], [0.0, 10.0, 60.0, 60.125])
        match = Referee(Season([*season, other, *disputes]), yard.geometry()).begin()
        schedule = match.observation_schedule()
        self.assertEqual(schedule["times"], [0.0, 10.0, 60.0, 60.125, 60.25, 60.375])
        self.assertEqual(schedule["horizon"], 60.375)
        self.assertEqual([r["match_end"] for r in schedule["readings"]], [60.0, 60.0, 60.25, 60.25])
        first_reply = match.step(observation_snapshots([0.0])[0])
        self.assertEqual([r["reading"] for r in schedule["readings"]], [r["reading"] for r in first_reply["readings"]])
