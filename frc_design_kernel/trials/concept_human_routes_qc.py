"""Programmatic human-player team-membership and inward-facing QC audit helpers."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import cos, hypot, sin

HP_FAIL_CODES: frozenset[str] = frozenset({
    "inactive_alliance_human_present",
    "inactive_alliance_human_activated",
    "human_facing_away_from_field",
})


def audit_human_players_qc(
    scenario,
    mannequins: Sequence[Mapping] | None = None,
    visual_frames: Sequence[Mapping] | None = None,
) -> tuple[list[dict], dict]:
    """Verify active human players belong to an active robot alliance and face toward the play field."""
    mans = list(mannequins or ())
    active_als = sorted({str(getattr(e, "alliance", "")).upper() for e in getattr(scenario, "robots", ())})
    active_set = set(active_als)
    x_lo, x_hi, y_lo, y_hi = getattr(scenario, "bounds_xy", (-8.0, 8.0, -4.0, 4.0))

    def _inward_dot(px: float, py: float, yaw: float) -> float:
        tx, ty = max(x_lo + 0.6, min(x_hi - 0.6, px)), max(y_lo + 0.6, min(y_hi - 0.6, py))
        if hypot(tx - px, ty - py) < 1e-4:
            tx, ty = 0.0, 0.0
        dn = hypot(tx - px, ty - py) or 1.0
        return (cos(yaw) * (tx - px) + sin(yaw) * (ty - py)) / dn

    failures: list[dict] = []
    man_al: dict[str, str] = {}
    man_station: dict[str, str] = {}
    base_xy: dict[str, tuple[float, float]] = {}
    min_dot = 1.0
    facing_bad: set[str] = set()
    for m in mans:
        mid = str(m.get("id", ""))
        al = str(m.get("alliance", "")).upper()
        station = str(m.get("station", ""))
        pos = m.get("pos") or (0.0, 0.0)
        px, py = float(pos[0]), float(pos[1])
        man_al[mid], man_station[mid], base_xy[mid] = al, station, (px, py)
        if active_set and al not in active_set:
            failures.append({
                "code": "inactive_alliance_human_present",
                "violationKind": "human_player_team_violation",
                "human": mid,
                "alliance": al,
                "activeAlliances": active_als,
                "station": station,
                "locationXy": [round(px, 3), round(py, 3)],
                "timestampsS": [0.0],
                "detail": (
                    f"Human {mid} ({al}, station={station or 'unknown'}) at ({px:.2f}, {py:.2f}) "
                    f"spawned despite active alliances {active_als}."
                ),
            })
        d0 = _inward_dot(px, py, float(m.get("yawRad", 0.0)))
        min_dot = min(min_dot, d0)
        if d0 < 0.25 and mid not in facing_bad:
            facing_bad.add(mid)
            failures.append({
                "code": "human_facing_away_from_field",
                "violationKind": "human_player_facing_violation",
                "human": mid,
                "alliance": al,
                "station": station,
                "locationXy": [round(px, 3), round(py, 3)],
                "timestampsS": [0.0],
                "inwardDot": round(d0, 3),
                "minInwardFacingDot": round(d0, 3),
                "detail": (
                    f"Human {mid} ({al}, station={station or 'unknown'}) at ({px:.2f}, {py:.2f}) "
                    f"faces away from field at t=0.0s (minInwardFacingDot={d0:.3f})."
                ),
            })
    activated: set[str] = set()
    bad_active: set[str] = set()
    for fr in (visual_frames or ()):
        t_f = round(float(fr.get("t", 0.0)), 3)
        for mid, pose in (fr.get("humanPoses") or {}).items():
            if not isinstance(pose, (list, tuple)) or len(pose) < 4:
                continue
            px, py, yaw = float(pose[0]), float(pose[1]), float(pose[3])
            bx, by = base_xy.get(mid, (px, py))
            if (len(pose) >= 5 and float(pose[4]) > 0.0) or hypot(px - bx, py - by) > 0.20:
                activated.add(mid)
                al = man_al.get(mid, "")
                if active_set and al and al not in active_set and mid not in bad_active:
                    bad_active.add(mid)
                    failures.append({
                        "code": "inactive_alliance_human_activated",
                        "violationKind": "human_player_team_violation",
                        "human": mid,
                        "alliance": al,
                        "activeAlliances": active_als,
                        "station": man_station.get(mid, ""),
                        "locationXy": [round(px, 3), round(py, 3)],
                        "timestampsS": [t_f],
                        "detail": (
                            f"Human {mid} ({al}) at ({px:.2f}, {py:.2f}) activated at t={t_f:.2f}s "
                            f"with active alliances {active_als}."
                        ),
                    })
            d_f = _inward_dot(px, py, yaw)
            min_dot = min(min_dot, d_f)
            if d_f < 0.25 and mid not in facing_bad:
                facing_bad.add(mid)
                failures.append({
                    "code": "human_facing_away_from_field",
                    "violationKind": "human_player_facing_violation",
                    "human": mid,
                    "alliance": man_al.get(mid, ""),
                    "station": man_station.get(mid, ""),
                    "locationXy": [round(px, 3), round(py, 3)],
                    "timestampsS": [t_f],
                    "inwardDot": round(d_f, 3),
                    "minInwardFacingDot": round(d_f, 3),
                    "detail": (
                        f"Human {mid} ({man_al.get(mid, '')}) at ({px:.2f}, {py:.2f}) "
                        f"faced away from field at t={t_f:.2f}s (minInwardFacingDot={d_f:.3f})."
                    ),
                })
    return failures, {
        "mannequinAlliances": sorted(set(man_al.values())),
        "activatedHumanIds": sorted(activated),
        "minInwardFacingDot": round(min_dot, 3) if mans else 1.0,
    }
