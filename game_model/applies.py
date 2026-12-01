"""Every rule that bears on one thing, zone or piece, sorted by how: `python -m game_model applies FILE ID`.
It follows structure (what the thing is part of, the groups it is in, its own parts), not only direct pointers."""

from dataclasses import dataclass, fields

from .base import Checked, Record
from .field import Piece, Thing, Zone
from .pieces import Route
from .rules import Limit, Requirement
from .scoring import Achievement, Copy, is_kind
from .season import Season
from .sizes import Dimension
from .vocab import Actor, Judge, Must, ThingKind

HOW = {
    "APPLIES": "The rule is about it: its subject or actor is this row, a group it is a member of, or a whole it "
               "is part of when the rule is a Limit or an inspectors' rule (a size or build rule binds the parts; "
               "how the whole robot plays does not). An allow-list with `among` binds only items of those kinds "
               "and the items it names.",
    "LEAVES_OUT": "The rule is about a whole it is part of, but excludes it (or a whole between), or about a thing "
                  "that leaves it out ('the robot excluding its bumpers', Thing.leaves_out). An allow-list's "
                  "`excludes` takes an item off the list instead: that rule APPLIES (the item is not allowed).",
    "ON_ITS_PARTS": "The rule is about one of its own parts (or their parts).",
    "CONDITION": "It is named only in the rule's conditions: the rule applies while it is in that place, state or "
                 "contact, or while its value is in a range.",
    "NAMED": "It is named elsewhere in the rule: what is touched, caused, allowed, involved or measured from, "
             "directly, through one of its parts, or through a state it helps define ('a crate leaving through the "
             "bin's exit'). A rule naming a whole it is part of, and no state of that whole, is listed under the "
             "whole.",
}
"""Each way a rule can bear on a row, in the order `applies` prints them."""


@dataclass
class Bearing:
    """One rule and how it bears on the row asked about."""
    how: str
    rule: Record
    why: str


def wholes(season: Season, row: Record) -> dict[str, str]:
    """Every row this one is part of or a member of, directly or through others, with the path ('robot <- arm'),
    and every thing that is all of one of those wholes but some parts the row is not among (Thing.leaves_out)."""
    out: dict[str, str] = {}
    todo = [(row, row.id)]
    while todo:
        r, path = todo.pop()
        groups = [g for g, name in season.referrers(r.id) if name == "members"]
        for w in (*getattr(r, "part_of", ()), *groups):
            if w.id not in out:
                out[w.id] = f"{w.id} <- {path}"
                todo.append((w, out[w.id]))
        if not todo:
            todo = _remainders(season, row, out)
    return out


def _remainders(season: Season, row: Record, out: dict[str, str]) -> list[tuple[Record, str]]:
    """Things that are a whole of the row less some parts (leaves_out), when the row is not one of those parts nor
    in one; a thing placed by where it is (a Dimension EXTENSION) is left to the design, never assumed."""
    found = []
    for t in season.of_type(Thing):
        whole = next((w for w in t.part_of if w.id in out), None)
        if not t.leaves_out or whole is None or t.id in out or t.id == row.id:
            continue
        if {x.id for x in t.leaves_out} & {row.id, *out} or any(
                d.of.id == t.id and d.measure.name == "EXTENSION" for d in season.of_type(Dimension)):
            continue
        out[t.id] = f"{t.id} (all of {whole.id} but {', '.join(x.id for x in t.leaves_out)}) <- {out[whole.id]}"
        found.append((t, out[t.id]))
    return found


def parts(season: Season, row: Record) -> set[str]:
    """Every row that is part of this one (or a member of it, for a group), directly or through others."""
    out: set[str] = set()
    todo = [row]
    while todo:
        r = todo.pop()
        below = [p for p, name in season.referrers(r.id) if name == "part_of"] + list(getattr(r, "members", ()))
        for p in below:
            if p.id not in out:
                out.add(p.id)
                todo.append(p)
    return out


def mentions(value: object, target: str, path: str = "") -> list[str]:
    """Field paths inside a rule where the target row is named (inside values and Copies, not inside other rows)."""
    if isinstance(value, Copy):
        return mentions(value.of, target, path)
    if isinstance(value, Record):
        return [path] if value.id == target else []
    if isinstance(value, tuple):
        return [p for i, v in enumerate(value) for p in mentions(v, target, f"{path}[{i}]")]
    if isinstance(value, Checked):
        return [p for f in fields(value) for p in mentions(getattr(value, f.name), target, f"{path}.{f.name}")]
    return []


def _about(rule: Limit | Requirement) -> Record:
    who = rule.subject if isinstance(rule, Limit) else rule.actor
    return who.of if isinstance(who, Copy) else who


def _excluded(rule: Limit | Requirement, chain: set[str]) -> str | None:
    hit = [e.of.id if isinstance(e, Copy) else e.id for e in rule.excludes]
    return next((e for e in hit if e in chain), None)


def parts_of(season: Season, down: set[str]) -> tuple[str, ...]:
    """Ids of the row's parts that are field things (a rule naming one of them bears on the whole)."""
    return tuple(i for i in sorted(down) if isinstance(season.get(i), (Thing, Zone)))


def defined_by(season: Season, targets: set[str], skip: set[str]) -> tuple[str, ...]:
    """Ids of observed states whose own conditions or involves name one of the targets as what is touched, where
    it is or what it concerns (never as the one tested): a rule naming such a state bears on the target."""
    out = []
    for a in season.of_type(Achievement):
        if a.id in skip or not hasattr(a.test, "conditions"):
            continue
        paths = [p for t in targets for p in mentions(a.test, t) if not p.endswith(".part")]
        if paths:
            out.append(a.id)
    return tuple(out)


def bearing(rule: Limit | Requirement, row: Record, up: dict[str, str], down: set[str],
            states: tuple[str, ...] = (), named_parts: tuple[str, ...] = ()) -> Bearing | None:
    """How one rule bears on the row, or None. `states`: ids of piece states of the row's kind and of element
    states of it, which count as naming it ('crates still in place' names crates; 'the gate is open' the gate).
    `named_parts`: its parts; a rule that names one (not about it) is NAMED, through that part."""
    about = _about(rule)
    places = [p + ("" if target == row.id else f" ({target})") for f in fields(rule)
              if f.name not in ("id", "label", "sources") for target in (row.id, *states)
              for p in mentions(getattr(rule, f.name), target, f.name)]
    binds_parts = isinstance(rule, Limit) or rule.judged_by is Judge.INSPECTORS
    group = isinstance(about, Thing) and about.kind is ThingKind.GROUPING
    kinds = {k.id for k in getattr(rule, "among", ())}
    if kinds and about.id != row.id and not kinds & ({row.id} | set(up)) and not places:
        binds_parts = group = False  # an allow-list of another kind: it neither allows nor forbids this
    if about.id == row.id or (about.id in up and (group or binds_parts)):
        left_out = _excluded(rule, {row.id} | set(up))
        if left_out and isinstance(rule, Requirement) and rule.must is Must.ONLY_THESE:
            return Bearing("APPLIES", rule, f"allow-list on {about.id}; excluding {left_out} takes it off the list")
        if left_out:
            return Bearing("LEAVES_OUT", rule, f"about {about.id}, excludes {left_out}")
        how = "directly" if about.id == row.id else f"through {up[about.id]}"
        how += f"; an allow-list of {'/'.join(sorted(kinds))}" if kinds else ""
        named = f"; names it at {', '.join(places)}" if places else ""
        return Bearing("APPLIES", rule, f"{type(rule).__name__} on {about.id}, {how}{named}")
    if about.id in states:
        return Bearing("APPLIES", rule, f"{type(rule).__name__} on its state {about.id}")
    left = sorted({x.id for x in getattr(about, "leaves_out", ())} & ({row.id} | set(up)))
    if left and (binds_parts or group):
        return Bearing("LEAVES_OUT", rule, f"about {about.id}, which leaves out {', '.join(left)}")
    if about.id in down:
        return Bearing("ON_ITS_PARTS", rule, f"about its part {about.id}")
    places += [f"{p} (through {part})" for f in fields(rule) if f.name not in ("id", "label", "sources")
               for part in named_parts for p in mentions(getattr(rule, f.name), part, f.name)]
    if not places:
        return None
    if all(p.startswith("conditions") or ".at_violation" in p for p in places):
        return Bearing("CONDITION", rule, ", ".join(places))
    return Bearing("NAMED", rule, ", ".join(places))


def applies(season: Season, row_id: str) -> list[Bearing]:
    """Every Limit and Requirement that bears on the row, sorted by how (HOW order), then as written."""
    row = season.get(row_id)
    if not isinstance(row, (Thing, Zone, Piece)):
        raise KeyError(f"{row_id} is an {type(row).__name__} row; `applies` takes a Thing, Zone or Piece "
                       f"(for a state, `trace`)")
    up, down = wholes(season, row), parts(season, row)
    states = tuple(a.id for a in season.of_type(Achievement)
                   if (a.actor is Actor.PIECE and any(k.id == row_id for k in a.test.involves if is_kind(k)))
                   or (a.actor in (Actor.ELEMENT, Actor.PART)
                       and any(not isinstance(k, Copy) and k.id in {row_id} | set(up) for k in a.test.involves)))
    states += tuple(r.id for r in season.of_type(Route)  # a route that moves it names it ('may not carry it there')
                    if any(x.id == row_id or x.id in states for x in r.pieces))
    named = parts_of(season, down) + defined_by(season, {row_id} | down, set(states))
    found = [b for rule in season.of_type(Limit) + season.of_type(Requirement)
             if (b := bearing(rule, row, up, down, states, named))]
    order = list(HOW)
    return sorted(found, key=lambda b: order.index(b.how))


def applies_text(season: Season, row_id: str) -> str:
    """The `applies` report: each rule under its heading, then the stated sizes of the row itself."""
    found = applies(season, row_id)
    lines = [f"Rules bearing on {row_id} (`show FILE RULE` for one; `robot` checks a design against them):"]
    for how, meaning in HOW.items():
        group = [b for b in found if b.how == how]
        if group:
            lines.append(f"{how}: {meaning}")
            lines += [f"  {b.rule.id:<36} {b.rule.label}  [{b.why}]" for b in group]
    if not found:
        lines.append("  none")
    sizes = [d for d in season.of_type(Dimension) if d.of.id == row_id]
    if sizes:
        lines.append("Stated sizes of it (Dimension rows):")
        lines += [f"  {d.id:<36} {d.measure.name} {d.value.nominal!r} ({d.value.least!r} to {d.value.most!r})"
                  for d in sizes]
    return "\n".join(lines)
