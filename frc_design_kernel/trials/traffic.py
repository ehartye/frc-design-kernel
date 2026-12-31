"""Season-neutral multi-agent local traffic steering and anti-wedge escape.

Combines a deterministic right-hand passing rule (breaking exact head-on
symmetry between moving agents), open-side passing around stationary agents,
narrow-corridor single-file yielding, static obstacle deflection and a rolling
progress watchdog that evaluates candidate escape headings against boundaries
and solid obstacles before backing out of physical wedges.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import cos, hypot, radians, sin

from .corridor_cache import _obs_bbox, _pt_in_poly, dist_pt_seg


@dataclass(frozen=True, slots=True)
class AgentState:
    """Planar pose, velocity and priority of one simulated robot."""

    agent_id: str
    x_m: float
    y_m: float
    vx_mps: float = 0.0
    vy_mps: float = 0.0
    radius_m: float = 0.48
    priority: int = 0
    corridor_yield: float = 1.0


@dataclass(frozen=True, slots=True)
class StaticObstacle:
    """Circular static keepout pillar used for smooth local corner clearance."""

    x_m: float
    y_m: float
    radius_m: float


@dataclass(frozen=True, slots=True)
class StuckState:
    """Rolling displacement watchdog state for anti-wedge escape."""

    anchor_x_m: float = 0.0
    anchor_y_m: float = 0.0
    anchor_s: float = 0.0
    escape_until_s: float = 0.0
    escape_dir: tuple[float, float] = (0.0, 0.0)
    last_escape_s: float = -1e9


def _normalize(vx: float, vy: float) -> tuple[float, float]:
    n = hypot(vx, vy)
    return (vx / n, vy / n) if n > 1e-6 else (0.0, 0.0)


def _rotate(ux: float, uy: float, deg: float) -> tuple[float, float]:
    r = radians(deg)
    c, s = cos(r), sin(r)
    return _normalize(c * ux - s * uy, s * ux + c * uy)


def _choose_tangent(
    self_agent: AgentState,
    nb: AgentState,
    desired_dir: tuple[float, float],
    ux: float,
    uy: float,
    bounds_xy: tuple[float, float, float, float],
    dist_m: float = 0.0,
) -> tuple[float, float]:
    # Right-hand tangent relative to vector toward neighbor: head-on agents always veer opposite ways
    tx, ty = uy, -ux
    stationary = hypot(nb.vx_mps, nb.vy_mps) < 0.25 or nb.priority > self_agent.priority
    if stationary:
        cross = desired_dir[0] * uy - desired_dir[1] * ux
        if cross < -0.12:
            tx, ty = -tx, -ty
    if dist_m < 1.25:
        v_mag = hypot(self_agent.vx_mps, self_agent.vy_mps)
        if v_mag >= 0.25 and ((self_agent.vx_mps * tx + self_agent.vy_mps * ty) / v_mag) < -0.15:
            tx, ty = -tx, -ty
    x_min, x_max, y_min, y_max = bounds_xy
    margin = max(0.55, self_agent.radius_m + 0.08)
    px, py = self_agent.x_m + tx * 0.70, self_agent.y_m + ty * 0.70
    if px < x_min + margin or px > x_max - margin or py < y_min + margin or py > y_max - margin:
        fx, fy = -tx, -ty
        qx, qy = self_agent.x_m + fx * 0.70, self_agent.y_m + fy * 0.70
        if x_min + margin <= qx <= x_max - margin and y_min + margin <= qy <= y_max - margin:
            tx, ty = fx, fy
    return tx, ty


def _nearest_blocker_dir(
    self_agent: AgentState,
    desired_dir: tuple[float, float],
    neighbors: Sequence[AgentState],
    obstacles: Sequence[StaticObstacle],
    bounds_xy: tuple[float, float, float, float],
    solid_polygons: Sequence,
) -> tuple[float, float]:
    bx, by, best_d = desired_dir[0], desired_dir[1], 1e9
    for nb in neighbors:
        if nb.agent_id == self_agent.agent_id:
            continue
        rx, ry = nb.x_m - self_agent.x_m, nb.y_m - self_agent.y_m
        d = hypot(rx, ry)
        if 1e-6 < d < best_d:
            best_d, bx, by = d, rx / d, ry / d
    for obs in obstacles:
        rx, ry = obs.x_m - self_agent.x_m, obs.y_m - self_agent.y_m
        raw = hypot(rx, ry)
        d = max(1e-6, raw - obs.radius_m)
        if raw > 1e-6 and d < best_d:
            best_d, bx, by = d, rx / raw, ry / raw
    sx, sy = self_agent.x_m, self_agent.y_m
    best_d_sq = best_d * best_d
    for poly_obs in solid_polygons:
        if getattr(poly_obs, "z0", 0.0) > 0.35:
            continue
        plan = getattr(poly_obs, "plan", ())
        n = len(plan)
        if n == 0:
            continue
        ox0, ox1, oy0, oy1 = _obs_bbox(poly_obs)
        bdx = (ox0 - sx) if sx < ox0 else ((sx - ox1) if sx > ox1 else 0.0)
        bdy = (oy0 - sy) if sy < oy0 else ((sy - oy1) if sy > oy1 else 0.0)
        if bdx * bdx + bdy * bdy >= best_d_sq:
            continue
        for i in range(n):
            c, d_pt = plan[i], plan[(i + 1) % n]
            ex, ey = d_pt[0] - c[0], d_pt[1] - c[1]
            l2 = ex * ex + ey * ey
            t = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((sx - c[0]) * ex + (sy - c[1]) * ey) / l2))
            qx, qy = c[0] + t * ex, c[1] + t * ey
            d = hypot(qx - sx, qy - sy)
            if 1e-6 < d < best_d:
                best_d, best_d_sq, bx, by = d, d * d, (qx - sx) / d, (qy - sy) / d
    x_min, x_max, y_min, y_max = bounds_xy
    wall_dists = (
        (self_agent.x_m - x_min, (-1.0, 0.0)),
        (x_max - self_agent.x_m, (1.0, 0.0)),
        (self_agent.y_m - y_min, (0.0, -1.0)),
        (y_max - self_agent.y_m, (0.0, 1.0)),
    )
    for wd, wdir in wall_dists:
        if wd < self_agent.radius_m + 0.30 and wd < best_d:
            best_d, bx, by = wd, wdir[0], wdir[1]
    return bx, by


def _probe_clearance(
    self_agent: AgentState,
    cand_dir: tuple[float, float],
    neighbors: Sequence[AgentState],
    obstacles: Sequence[StaticObstacle],
    bounds_xy: tuple[float, float, float, float],
    solid_polygons: Sequence,
) -> float:
    x_min, x_max, y_min, y_max = bounds_xy
    rad = self_agent.radius_m
    worst = float("inf")
    for step_m in (0.25, 0.55, 0.85):
        px = self_agent.x_m + cand_dir[0] * step_m
        py = self_agent.y_m + cand_dir[1] * step_m
        wall_c = min(px - x_min, x_max - px, py - y_min, y_max - py) - rad
        worst = min(worst, wall_c)
        for nb in neighbors:
            if nb.agent_id == self_agent.agent_id:
                continue
            worst = min(worst, hypot(px - nb.x_m, py - nb.y_m) - (rad + nb.radius_m))
        for obs in obstacles:
            worst = min(worst, hypot(px - obs.x_m, py - obs.y_m) - (rad + obs.radius_m))
        for poly_obs in solid_polygons:
            if getattr(poly_obs, "z0", 0.0) > 0.35:
                continue
            plan = getattr(poly_obs, "plan", ())
            if len(plan) < 3:
                continue
            lim = worst + rad
            if lim <= 0.0:
                continue
            ox0, ox1, oy0, oy1 = _obs_bbox(poly_obs)
            bdx = (ox0 - px) if px < ox0 else ((px - ox1) if px > ox1 else 0.0)
            bdy = (oy0 - py) if py < oy0 else ((py - oy1) if py > oy1 else 0.0)
            if lim < float("inf") and bdx * bdx + bdy * bdy >= lim * lim:
                continue
            if bdx == 0.0 and bdy == 0.0 and _pt_in_poly((px, py), plan):
                worst = min(worst, -rad)
                continue
            for i in range(len(plan)):
                c, d_pt = plan[i], plan[(i + 1) % len(plan)]
                worst = min(worst, dist_pt_seg(px, py, c[0], c[1], d_pt[0], d_pt[1]) - rad)
    return worst


def _trigger_escape(
    self_agent: AgentState,
    desired_dir: tuple[float, float],
    neighbors: Sequence[AgentState],
    obstacles: Sequence[StaticObstacle],
    bounds_xy: tuple[float, float, float, float],
    now_s: float,
    solid_polygons: Sequence = (),
    prior_escape_s: float = -1e9,
) -> StuckState:
    bx, by = _nearest_blocker_dir(self_agent, desired_dir, neighbors, obstacles, bounds_xy, solid_polygons)
    away = (-bx, -by)
    blk_cross = desired_dir[0] * by - desired_dir[1] * bx
    pref_sgn = -1.0 if blk_cross >= 0.0 else 1.0
    cands = [
        _rotate(desired_dir[0], desired_dir[1], 60.0 * pref_sgn),
        _rotate(desired_dir[0], desired_dir[1], -60.0 * pref_sgn),
        _rotate(desired_dir[0], desired_dir[1], 90.0 * pref_sgn),
        _rotate(desired_dir[0], desired_dir[1], -90.0 * pref_sgn),
        _rotate(desired_dir[0], desired_dir[1], 125.0 * pref_sgn),
        _rotate(desired_dir[0], desired_dir[1], -125.0 * pref_sgn),
        _rotate(desired_dir[0], desired_dir[1], 45.0 * pref_sgn),
        _rotate(desired_dir[0], desired_dir[1], -45.0 * pref_sgn),
        _rotate(desired_dir[0], desired_dir[1], 180.0),
        away,
    ]
    best_score = (-1e9, -1e9)
    best_dir = away
    for cx, cy in cands:
        if cx == 0.0 and cy == 0.0:
            continue
        clr = _probe_clearance(self_agent, (cx, cy), neighbors, obstacles, bounds_xy, solid_polygons)
        fwd_dot = cx * desired_dir[0] + cy * desired_dir[1]
        away_dot = cx * (-bx) + cy * (-by)
        cand_cross = desired_dir[0] * cy - desired_dir[1] * cx
        side_bonus = 0.01 if cand_cross * pref_sgn > 0.0 else 0.0
        clear_flag = 1.0 if clr > 0.0 else 0.0
        clr_term = min(clr, 1.45)
        lateral_bonus = 0.28 if (clr >= 0.75 and -0.60 <= fwd_dot <= 0.73) else 0.0
        prog = 0.35 * max(-0.5, fwd_dot) if clr > 0.20 else 0.0
        not_rev = 0.20 if (clr > 0.20 and fwd_dot > -0.90) else 0.0
        score = (clear_flag, clr_term + lateral_bonus + prog + not_rev + 0.05 * away_dot + side_bonus)
        if score > best_score:
            best_score = score
            best_dir = (cx, cy)
    dur = 1.15 if (now_s - prior_escape_s) <= 3.0 else 0.70
    until = now_s + dur
    return StuckState(self_agent.x_m, self_agent.y_m, until, until, best_dir, now_s)


def steer_around_traffic(
    self_agent: AgentState,
    desired_dir: tuple[float, float],
    desired_speed_mps: float,
    neighbors: Sequence[AgentState],
    obstacles: Sequence[StaticObstacle],
    bounds_xy: tuple[float, float, float, float],
    now_s: float,
    stuck: StuckState,
    *,
    in_narrow_corridor: bool = False,
    solid_polygons: Sequence = (),
) -> tuple[tuple[float, float], StuckState, bool]:
    """Compute deconflicted planar velocity, updated watchdog state and replan flag."""
    dx, dy = _normalize(desired_dir[0], desired_dir[1])
    if desired_speed_mps <= 1e-4 or (dx == 0.0 and dy == 0.0):
        return (0.0, 0.0), StuckState(self_agent.x_m, self_agent.y_m, now_s, 0.0, (0.0, 0.0), stuck.last_escape_s), False

    if now_s < stuck.escape_until_s:
        spd = min(desired_speed_mps, 1.45)
        return (stuck.escape_dir[0] * spd, stuck.escape_dir[1] * spd), stuck, False

    if stuck.anchor_s == 0.0 or hypot(self_agent.x_m - stuck.anchor_x_m, self_agent.y_m - stuck.anchor_y_m) > 0.18:
        stuck = StuckState(self_agent.x_m, self_agent.y_m, now_s, 0.0, (0.0, 0.0), stuck.last_escape_s)
    elif desired_speed_mps > 0.20 and now_s - stuck.anchor_s >= 1.15:
        esc = _trigger_escape(self_agent, (dx, dy), neighbors, obstacles, bounds_xy, now_s, solid_polygons, stuck.last_escape_s)
        spd = min(desired_speed_mps, 1.45)
        return (esc.escape_dir[0] * spd, esc.escape_dir[1] * spd), esc, True

    steer_x, steer_y = 0.0, 0.0
    speed_scale = 1.0
    yield_scale = 0.35 + 0.65 * max(0.0, min(1.0, self_agent.corridor_yield))
    for nb in neighbors:
        if nb.agent_id == self_agent.agent_id:
            continue
        rx, ry = nb.x_m - self_agent.x_m, nb.y_m - self_agent.y_m
        d = hypot(rx, ry)
        min_sep = self_agent.radius_m + nb.radius_m + 0.14
        sense_r = min_sep + 0.75 * yield_scale
        if d >= sense_r or d < 1e-6:
            continue
        ux, uy = rx / d, ry / d
        fwd = dx * ux + dy * uy
        if fwd < -0.25 and d > min_sep:
            continue
        if in_narrow_corridor and d < min_sep + 0.25 and fwd > 0.25:
            must_yield = (
                (nb.priority, nb.agent_id) > (self_agent.priority, self_agent.agent_id) or fwd > 0.55
            ) if self_agent.corridor_yield >= 0.4 else (nb.priority > self_agent.priority + 1)
            if must_yield:
                speed_scale = min(speed_scale, max(0.0, (d - min_sep) / 0.35))
        tx, ty = _choose_tangent(self_agent, nb, (dx, dy), ux, uy, bounds_xy, dist_m=d)
        w_tan = ((sense_r - d) / (sense_r - min_sep + 0.20)) * (1.65 if fwd > 0.10 else 0.75) * yield_scale
        w_rad = max(0.0, (min_sep + 0.15 - d) / 0.45) * 1.90
        steer_x += w_tan * tx - w_rad * ux
        steer_y += w_tan * ty - w_rad * uy
        closing = (self_agent.vx_mps - nb.vx_mps) * ux + (self_agent.vy_mps - nb.vy_mps) * uy
        if d < min_sep + 0.35 and (fwd > 0.35 or closing > 0.35):
            gap = max(0.0, d - (self_agent.radius_m + nb.radius_m))
            speed_scale = min(speed_scale, max(0.18, gap / 0.45))

    for obs in obstacles:
        rx, ry = obs.x_m - self_agent.x_m, obs.y_m - self_agent.y_m
        d = hypot(rx, ry)
        safe = obs.radius_m + self_agent.radius_m + 0.12
        if 1e-6 < d < safe:
            ux, uy = rx / d, ry / d
            w = (safe - d) / safe * 2.2
            tx, ty = (uy, -ux) if (dx * uy - dy * ux) >= 0.0 else (-uy, ux)
            steer_x += w * (-ux + 0.55 * tx)
            steer_y += w * (-uy + 0.55 * ty)

    fx, fy = _normalize(dx + steer_x, dy + steer_y)
    spd = desired_speed_mps * speed_scale
    return (fx * spd, fy * spd), stuck, False
