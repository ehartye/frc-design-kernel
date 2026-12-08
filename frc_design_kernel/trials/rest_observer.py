"""Post-match full-roster rest observer for native `CheckedAt.rest_from` assessment."""

from __future__ import annotations

from math import hypot

from game_model.field import Game


class RosterRestObserver:
    """Measures chassis and mechanism motion across the complete roster during post-match rest windows."""

    def __init__(
        self,
        season,
        schedule: dict,
        is_solo: bool,
        *,
        linear_mps: float = 0.05,
        angular_radps: float = 0.10,
        mechanism_mps: float = 0.05,
        dwell_s: float = 0.20,
    ) -> None:
        game = season.of_type(Game)[0]
        self.full_count = int(game.alliances.si) * int(game.robots_per_alliance.si)
        self.is_solo = is_solo
        self.linear_mps = float(linear_mps)
        self.angular_radps = float(angular_radps)
        self.mechanism_mps = float(mechanism_mps)
        self.dwell_s = float(dwell_s)
        seen_w: set[tuple[float, float]] = set()
        for rd in schedule.get("readings", ()):
            for rc in rd.get("rest_checks", ()):
                seen_w.add((float(rc["from"]), float(rc["deadline"])))
        self.windows = sorted(seen_w)
        self.triggered_windows: set[tuple[float, float]] = set()
        self.dwell_elapsed = 0.0
        self.triggered_at_s: float | None = None
        self.measured_at_trigger: dict[str, dict[str, float]] = {}

    def _active_window(self, t: float) -> tuple[float, float] | None:
        for win in self.windows:
            if win not in self.triggered_windows and win[0] <= t < win[1] - 1e-6:
                return win
        return None

    def _evaluate(self, t: float, dt: float, roster_ids: list[str], speeds: dict[str, dict[str, float]]) -> list[str] | None:
        win = self._active_window(t)
        if win is None or self.is_solo or len(roster_ids) != self.full_count:
            self.dwell_elapsed = 0.0
            return None
        all_rest = all(
            s["linearMps"] <= self.linear_mps
            and s["angularRadps"] <= self.angular_radps
            and s["mechanismMps"] <= self.mechanism_mps
            for s in speeds.values()
        )
        if not all_rest:
            self.dwell_elapsed = 0.0
            return None
        self.dwell_elapsed += max(0.0, float(dt))
        if self.dwell_elapsed + 1e-9 < self.dwell_s:
            return None
        self.triggered_windows.add(win)
        self.triggered_at_s = round(t, 6)
        self.measured_at_trigger = speeds
        return list(roster_ids)

    def observe_3d(self, t: float, dt: float, scenario, data, drivers: dict) -> list[str] | None:
        """Measure 3D MuJoCo chassis and mechanism speeds across every robot."""
        if not self.windows:
            return None
        roster_ids = [e.id for e in scenario.robots]
        speeds: dict[str, dict[str, float]] = {}
        for e in scenario.robots:
            drv = drivers[e.id]
            v = data.cvel[drv.root]
            ang = hypot(float(v[0]), float(v[1]), float(v[2]))
            lin = hypot(float(v[3]), float(v[4]), float(v[5]))
            mech = 0.0
            if getattr(drv, "intake_act", None) is not None and drv.intake_act >= 0:
                mech = max(mech, abs(float(data.ctrl[drv.intake_act])))
            speeds[e.id] = {
                "linearMps": round(lin, 5),
                "angularRadps": round(ang, 5),
                "mechanismMps": round(mech, 5),
            }
        return self._evaluate(t, dt, roster_ids, speeds)

    def observe_kinematic(self, t: float, dt: float, scenario, st: dict) -> list[str] | None:
        """Measure kinematic chassis and mechanism speeds across every robot."""
        if not self.windows:
            return None
        roster_ids = [e.id for e in scenario.robots]
        speeds: dict[str, dict[str, float]] = {}
        vel_map = st.get("vel") or {}
        for e in scenario.robots:
            vx, vy = vel_map.get(e.id, (0.0, 0.0))
            lin = hypot(float(vx), float(vy))
            speeds[e.id] = {"linearMps": round(lin, 5), "angularRadps": 0.0, "mechanismMps": 0.0}
        return self._evaluate(t, dt, roster_ids, speeds)

    def summary(self) -> dict:
        return {
            "thresholds": {
                "linearMps": self.linear_mps,
                "angularRadps": self.angular_radps,
                "mechanismMps": self.mechanism_mps,
                "dwellS": self.dwell_s,
            },
            "completeRoster": not self.is_solo,
            "windows": [{"from": w[0], "deadline": w[1]} for w in self.windows],
            "triggeredAtS": self.triggered_at_s,
            "measuredAtTrigger": self.measured_at_trigger,
        }
