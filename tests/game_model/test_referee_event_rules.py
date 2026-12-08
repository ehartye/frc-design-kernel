"""Event-specific rules are enforced by the live referee when begin() names their EventKind."""

import unittest
from dataclasses import replace

from game_model import EventKind, EventLevel, Limit, Measure, Season
from game_model.referee import Referee, RefereeInputError

from . import referee_yard as yard
from .test_referee import reading

DISTRICT = EventKind(id="event.district", label="district event", sources=yard.S, level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
CHAMPS = EventKind(id="event.champs", label="championship event", sources=yard.S, level=EventLevel.FIRST_CHAMPIONSHIP)
HEIGHT_LIMIT = next(r for r in yard.ROWS if isinstance(r, Limit) and r.measure is Measure.HEIGHT)


class EventSpecificRulesTests(unittest.TestCase):
    def _season(self, restricted_events):
        gated = replace(HEIGHT_LIMIT, events=restricted_events)
        return Season([DISTRICT, CHAMPS, *[r for r in yard.ROWS if r is not HEIGHT_LIMIT], gated])

    def _snapshots(self):
        tall = yard.robot("B1")
        tall["parts"]["ROBOT"]["band"] = [0, 1.3]
        tall["parts"]["ROBOT"]["upright_height_m"] = 1.3
        return [yard.full(0.0), {"t": 20.0, "robots": {"B1": tall}}, {"t": 60.0}]

    def test_event_id_enforces_event_gated_rule_and_skips_unrelated_event(self):
        """Catches EventKind ID strings failing to match typed EventKind objects on snapshot rules."""
        season = self._season((DISTRICT,))
        ref = Referee(season, yard.geometry())

        hit = reading(ref.run(self._snapshots(), events=(DISTRICT.id,)))
        self.assertEqual(len(hit["violations"]), 1)
        self.assertEqual(hit["violations"][0]["rule"], HEIGHT_LIMIT.id)
        self.assertEqual(hit["log"]["events"], [DISTRICT.id])
        self.assertNotIn("error", hit["score"])

        # Negative control: an unrelated EventKind must not trigger the DISTRICT-only limit.
        miss = reading(ref.run(self._snapshots(), events=(CHAMPS.id,)))
        self.assertEqual(miss["violations"], [])
        self.assertEqual(miss["log"]["events"], [CHAMPS.id])

        # Control: unrestricted rule still triggers regardless of event.
        unrestricted = reading(Referee(self._season(()), yard.geometry()).run(self._snapshots(), events=(CHAMPS.id,)))
        self.assertEqual(len(unrestricted["violations"]), 1)

    def test_unknown_event_id_is_refused(self):
        """Catches unknown or non-EventKind IDs silently accepted by begin(events=...)."""
        ref = Referee(self._season((DISTRICT,)), yard.geometry())
        with self.assertRaises(RefereeInputError):
            ref.begin(events=("event.does-not-exist",))
