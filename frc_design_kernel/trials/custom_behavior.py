"""Narrow-door AST-checked custom simulation behavior loader and stepper.

Modeled on ``builder/custom.py`` and ``DESIGN.md`` sections 6 and 13:
- Each custom behavior lives in ``custom_behaviors/<name>.py`` under the policy's base directory.
- Imports are restricted to ``("math", "frc_design_kernel")`` and dangerous built-ins are refused
  at AST parse time before the module is ever executed.
- The policy JSON must record both ``reason`` and ``limits`` (>= 20 characters each).
- Every decision is capability-checked, bounded by a per-tick wall-time guard, keeps JSON-serializable
  per-bot memory, and records SHA-256 provenance rows for match summaries.
"""

import ast
from collections.abc import Iterable, Mapping
import copy
from dataclasses import replace
import hashlib
import importlib.util
import json
from math import isfinite
from pathlib import Path
import re
import time
from types import MappingProxyType
from typing import Any

from ..builder.custom import refused
from ..errors import DesignError
from .role_types import (
    VALID_ACTIONS,
    VALID_OUTCOMES,
    BehaviorSpec,
    CustomBehaviorDecl,
    RoleDecision,
    RolePolicy,
    RoleState,
    WorldObservation,
)

BEHAVIOR_ALLOWED_IMPORTS = ("math", "frc_design_kernel")
MAX_STEP_WALL_S = 0.05
MIN_JUSTIFICATION_LEN = 20
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")

_ACTION_CAPABILITY_REQUIREMENTS: Mapping[str, frozenset[str]] = MappingProxyType({
    "collect": frozenset({"intake"}),
    "deliver": frozenset({"output"}),
    "ferry_release": frozenset({"output"}),
    "climb": frozenset({"climber"}),
})


def _resolve_custom_file(base_dir: Path, rel_path: str, where: str) -> Path:
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise DesignError(where, "missing file path", 'Set "file" to "custom_behaviors/<name>.py"')
    norm = rel_path.replace("\\", "/")
    if norm.startswith("/") or ".." in Path(norm).parts or not norm.startswith("custom_behaviors/") or not norm.endswith(".py"):
        raise DesignError(
            where,
            f'file "{rel_path}" must be a relative .py file under custom_behaviors/',
            'Place the file in custom_behaviors/<name>.py with no ".." segments',
        )
    root = base_dir.resolve()
    full = (root / norm).resolve()
    try:
        full.relative_to(root)
    except ValueError:
        raise DesignError(where, f'file "{rel_path}" escapes the policy directory', "Keep custom behaviors inside custom_behaviors/") from None
    if not full.is_file():
        raise DesignError(where, f'file "{rel_path}" does not exist', "Create the file or fix its relative path")
    return full


def load_custom_behaviors(
    raw_custom: Mapping[str, Any] | None,
    *,
    base_dir: Path | None,
    cap_set: set[str],
) -> Mapping[str, CustomBehaviorDecl]:
    """Validate and load all narrow-door custom behaviors declared on a role policy."""
    if not raw_custom:
        return MappingProxyType({})
    if not isinstance(raw_custom, Mapping):
        raise DesignError("role_policy.custom", "must be an object mapping names to declarations")
    if base_dir is None:
        raise DesignError(
            "role_policy.custom",
            "custom behaviors require a base_dir so custom_behaviors/<name>.py can be resolved safely",
            "Pass base_dir=policy_path.parent to load_role_policy(...)",
        )
    loaded: dict[str, CustomBehaviorDecl] = {}
    for name, decl in raw_custom.items():
        where = f'custom behavior "{name}"'
        if not isinstance(name, str) or not _NAME_RE.match(name):
            raise DesignError(where, "name must match ^[a-z][a-z0-9_]*$", "Use lowercase letters, digits and underscores")
        if not isinstance(decl, Mapping):
            raise DesignError(where, "declaration must be an object")
        reason = str(decl.get("reason", "")).strip()
        limits = str(decl.get("limits", "")).strip()
        if len(reason) < MIN_JUSTIFICATION_LEN:
            raise DesignError(where, f"reason must be at least {MIN_JUSTIFICATION_LEN} characters", "Explain why built-in modules cannot express this tactic")
        if len(limits) < MIN_JUSTIFICATION_LEN:
            raise DesignError(where, f"limits must be at least {MIN_JUSTIFICATION_LEN} characters", "State what assumptions or boundaries limit this custom behavior")
        req_caps = frozenset(str(c) for c in decl.get("capabilities", ("drive",)))
        missing = req_caps - cap_set
        if missing:
            raise DesignError(where, f"requires unsupported capabilities: {', '.join(sorted(missing))}", "Assign this behavior only to robots with those ports")

        path = _resolve_custom_file(base_dir, decl.get("file", ""), where)
        text = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(text)
        except SyntaxError as problem:
            raise DesignError(where, f"has a syntax error on line {problem.lineno}", "Fix the Python syntax") from None
        problem = refused(tree, entry="decide", allowed=BEHAVIOR_ALLOWED_IMPORTS)
        if problem:
            raise DesignError(
                where,
                f"its code {problem}, which a custom behavior may not do",
                f"Import only {', '.join(BEHAVIOR_ALLOWED_IMPORTS)}, avoid restricted built-ins, and define decide(obs, params, memory)",
            )
        mod_id = f"frc_design_kernel_custom_behavior_{name}_{hashlib.sha256(str(path).encode('utf-8')).hexdigest()[:8]}"
        spec = importlib.util.spec_from_file_location(mod_id, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        fn = getattr(module, "decide")
        loaded[name] = CustomBehaviorDecl(
            name=name,
            file=path.relative_to(base_dir.resolve()).as_posix(),
            reason=reason,
            limits=limits,
            capabilities=req_caps,
            fn=fn,
            sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            lines=len(text.splitlines()),
        )
    return MappingProxyType(loaded)


def _coerce_xy(raw: Any, where: str) -> tuple[float, float] | None:
    if raw is None:
        return None
    if not isinstance(raw, (list, tuple)) or len(raw) != 2:
        raise DesignError(where, "target_xy must be a 2-element (x, y) pair")
    x, y = float(raw[0]), float(raw[1])
    if not (isfinite(x) and isfinite(y)):
        raise DesignError(where, "target_xy coordinates must be finite")
    return (x, y)


def _coerce_decision(raw: Any, decl: CustomBehaviorDecl, wake_s: float) -> RoleDecision:
    where = f'custom behavior "{decl.name}"'
    mod_name = f"custom:{decl.name}"
    if isinstance(raw, RoleDecision):
        dec = replace(raw, module=mod_name, wake_s=wake_s)
    elif isinstance(raw, Mapping):
        action = str(raw.get("action", "stop"))
        outcome = str(raw.get("outcome", "running"))
        if action not in VALID_ACTIONS:
            raise DesignError(where, f'returned unsupported action "{action}"', f"Use one of: {', '.join(sorted(VALID_ACTIONS))}")
        if outcome not in VALID_OUTCOMES:
            raise DesignError(where, f'returned unsupported outcome "{outcome}"', f"Use one of: {', '.join(sorted(VALID_OUTCOMES))}")
        sig = raw.get("signal_out")
        if sig is not None:
            if not isinstance(sig, (list, tuple)) or len(sig) != 2 or not isinstance(sig[0], str):
                raise DesignError(where, "signal_out must be a (key, value) pair")
            sig = (sig[0], sig[1])
        tyaw = raw.get("target_yaw")
        if tyaw is not None and (not isinstance(tyaw, (int, float)) or isinstance(tyaw, bool) or not isfinite(tyaw)):
            raise DesignError(where, "target_yaw must be a finite number in radians")
        dec = RoleDecision(
            goal_id=str(raw["goal_id"]) if raw.get("goal_id") is not None else None,
            action=action,  # type: ignore[arg-type]
            outcome=outcome,  # type: ignore[arg-type]
            reason=str(raw.get("reason", decl.name)),
            wake_s=wake_s,
            intake_deployed=bool(raw.get("intake_deployed", False)),
            module=mod_name,
            target_xy=_coerce_xy(raw.get("target_xy"), where),
            target_yaw=float(tyaw) if tyaw is not None else None,
            fault_tag=str(raw["fault_tag"]) if raw.get("fault_tag") is not None else None,
            signal_out=sig,
        )
    else:
        raise DesignError(where, f"decide() returned {type(raw).__name__}, expected dict, RoleDecision or None")

    req = set(_ACTION_CAPABILITY_REQUIREMENTS.get(dec.action, frozenset()))
    if dec.intake_deployed:
        req.add("intake")
    missing = req - set(decl.capabilities)
    if missing:
        raise DesignError(
            where,
            f'action "{dec.action}" uses undeclared capability {", ".join(sorted(missing))}',
            "Declare required capabilities on the custom behavior entry",
        )
    return dec


def tick_custom_behavior(
    decl: CustomBehaviorDecl,
    spec: BehaviorSpec,
    policy: RolePolicy,
    state: RoleState,
    obs: WorldObservation,
) -> tuple[RoleState, RoleDecision] | None:
    """Execute one sandboxed custom behavior step with wall-time guard and JSON memory."""
    where = f'custom behavior "{decl.name}"'
    mem = copy.deepcopy(dict(state.custom_memory.get(decl.name, {})))
    t0 = time.perf_counter()
    try:
        raw = decl.fn(obs, dict(spec.params), mem)
    except Exception as problem:
        raise DesignError(where, f"decide() raised {type(problem).__name__}: {problem}", "Fix the custom behavior code") from None
    elapsed = time.perf_counter() - t0
    if elapsed > MAX_STEP_WALL_S:
        raise DesignError(
            where,
            f"decide() took {elapsed * 1000.0:.1f} ms (limit {MAX_STEP_WALL_S * 1000.0:.0f} ms)",
            "Keep decide() lightweight and O(peers + stock) per tick",
        )
    try:
        json.dumps(mem)
    except TypeError as problem:
        raise DesignError(where, f"memory is not JSON-serializable ({problem})", "Store only JSON-compatible values in memory") from None

    next_mem = dict(state.custom_memory)
    next_mem[decl.name] = mem
    if raw is None:
        return None
    wake = obs.now_s + policy.decision_interval_s
    dec = _coerce_decision(raw, decl, wake)
    nxt = replace(
        state,
        active_module=spec.module,
        commit_until_s=obs.now_s + policy.commitment_s,
        pursuit_id=None,
        pursuit_area=None,
        confirm_until_s=None,
        custom_memory=MappingProxyType(next_mem),
    )
    return nxt, dec


def custom_behavior_report_rows(entries: Iterable[tuple[str, RolePolicy]]) -> list[dict[str, Any]]:
    """Aggregate provenance records for all custom behaviors attached to robots in a match."""
    by_name: dict[str, tuple[CustomBehaviorDecl, set[str]]] = {}
    for robot_id, policy in entries:
        for name, decl in policy.custom.items():
            if name not in by_name:
                by_name[name] = (decl, set())
            by_name[name][1].add(robot_id)
    return [
        {
            "name": decl.name,
            "kind": "behavior",
            "file": decl.file,
            "lines": decl.lines,
            "sha256": decl.sha256,
            "reason": decl.reason,
            "limits": decl.limits,
            "usedBy": sorted(used_by),
        }
        for _, (decl, used_by) in sorted(by_name.items())
    ]
