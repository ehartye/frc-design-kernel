"""Season-neutral multi-agent local traffic steering and anti-wedge escape.

Combines a deterministic right-hand passing rule (breaking exact head-on
symmetry between moving agents), open-side passing around stationary agents,
narrow-corridor single-file yielding, static obstacle deflection and a rolling
progress watchdog that backs out of physical wedges.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import hypot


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


def _normalize(vx: float, vy: float) -> tuple[float, float]:
    n = hypot(vx, vy)
    return (vx / n, vy / n) if n > 1e-6 else (0.0, 0.0)


def _choose_tangent(
    self_agent: AgentState,
    nb: AgentState,
    desired_dir: tuple[float, float],
    ux: float,
    uy: float,
    bounds_xy: tuple[float, float, float, float],
) -> tuple[float, float]:
    # Right-hand tangent relative to vector toward neighbor: head-on agents always veer opposite ways
    tx, ty = uy, -ux
    stationary = hypot(nb.vx_mps, nb.vy_mps) < 0.25 or nb.priority > self_agent.priority
    if stationary:
        cross = desired_dir[0] * uy - desired_dir[1] * ux
        if cross < -0.12:
            tx, ty = -tx, -ty
    x_min, x_max, y_min, y_max = bounds_xy
    margin = 0.55
    px, py = self_agent.x_m + tx * 0.70, self_agent.y_m + ty * 0.70
    if px < x_min + margin or px > x_max - margin or py < y_min + margin or py > y_max - margin:
        fx, fy = -tx, -ty
        qx, qy = self_agent.x_m + fx * 0.70, self_agent.y_m + fy * 0.70
        if x_min + margin <= qx <= x_max - margin and y_min + margin <= qy <= y_max - margin:
            tx, ty = fx, fy
    return tx, ty


def _trigger_escape(
    self_agent: AgentState,
    desired_dir: tuple[float, float],
    neighbors: Sequence[AgentState],
    obstacles: Sequence[StaticObstacle],
    bounds_xy: tuple[float, float, float, float],
    now_s: float,
) -> StuckState:
    block_x, block_y, best_d = desired_dir[0], desired_dir[1], 1e9
    for nb in neighbors:
        if nb.agent_id == self_agent.agent_id:
            continue
        rx, ry = nb.x_m - self_agent.x_m, nb.y_m - self_agent.y_m
        d = hypot(rx, ry)
        if 1e-6 < d < best_d:
            best_d, block_x, block_y = d, rx / d, ry / d
    for obs in obstacles:
        rx, ry = obs.x_m - self_agent.x_m, obs.y_m - self_agent.y_m
        d = max(1e-6, hypot(rx, ry) - obs.radius_m)
        if d < best_d:
            best_d, block_x, block_y = d, rx / hypot(rx, ry), ry / hypot(rx, ry)
    tx, ty = block_y, -block_x
    ex, ey = _normalize(-block_x + 0.85 * tx, -block_y + 0.85 * ty)
    x_min, x_max, y_min, y_max = bounds_xy
    if self_agent.x_m + ex * 0.6 < x_min or self_agent.x_m + ex * 0.6 > x_max:
        ex = -ex
    if self_agent.y_m + ey * 0.6 < y_min or self_agent.y_m + ey * 0.6 > y_max:
        ey = -ey
    ex, ey = _normalize(ex, ey)
    until = now_s + 0.70
    return StuckState(self_agent.x_m, self_agent.y_m, until, until, (ex, ey))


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
) -> tuple[tuple[float, float], StuckState, bool]:
    """Compute deconflicted planar velocity, updated watchdog state and replan flag."""
    dx, dy = _normalize(desired_dir[0], desired_dir[1])
    if desired_speed_mps <= 1e-4 or (dx == 0.0 and dy == 0.0):
        return (0.0, 0.0), StuckState(self_agent.x_m, self_agent.y_m, now_s, 0.0, (0.0, 0.0)), False

    if now_s < stuck.escape_until_s:
        spd = min(desired_speed_mps, 1.45)
        return (stuck.escape_dir[0] * spd, stuck.escape_dir[1] * spd), stuck, False

    if stuck.anchor_s == 0.0 or hypot(self_agent.x_m - stuck.anchor_x_m, self_agent.y_m - stuck.anchor_y_m) > 0.18:
        stuck = StuckState(self_agent.x_m, self_agent.y_m, now_s, 0.0, (0.0, 0.0))
    elif desired_speed_mps > 0.20 and now_s - stuck.anchor_s >= 1.15:
        esc = _trigger_escape(self_agent, (dx, dy), neighbors, obstacles, bounds_xy, now_s)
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
        tx, ty = _choose_tangent(self_agent, nb, (dx, dy), ux, uy, bounds_xy)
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
