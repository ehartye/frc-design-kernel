"""Write a statement ledger from Python, every key present (the format is references/statements.md).

    import sys; sys.path.insert(0, "skills/season-rules-breakdown/references")
    from statement_kit import st, num, write
    ST = [st("st.x108-3", "X108", "A robot may be at most 1.2 m tall", "MUST", "thing.robot", "be tall",
             measure="HEIGHT", number=num(None, "1.2", "m"), when=["INSPECTION"], rows=["limit.height"])]
    write("season/statements.jsonl", ST)

Pairs are (kind, words): conditions=[("PLACE", "in its start zone")], consequence=("STATED", "MINOR"); a case of an
'or' is a triple, ("CONTACT", "touching the shelf", "A"). The kit fills defaults only (read_from TEXT, scope
COVERED, no finding); it decides nothing. Run the check afterwards.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
"""The folder that holds game_model (this file is in skills/season-rules-breakdown/references)."""


def num(least=None, most=None, unit="", edges="ALLOWED") -> dict:
    """A statement's number: least and most as text ('1.2', '1 3/4') or None, the manual's unit, the edges word."""
    return {"least": least, "most": most, "unit": unit, "edges": edges}


def _pairs(items) -> list[dict]:
    return [{"kind": x[0], "words": x[1], **({"case": x[2]} if len(x) > 2 else {})} for x in items]


def citing(season_file, key) -> list[str]:
    """Ids of every row that cites the Source with this key (group members and helpers included), for a section
    sentence's statement ("every rule in this section applies at all times": its `rows`). Load the season with
    the package, never a walker of your own."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    import game_model as gm
    season = gm.load(str(season_file))
    src = next(s for s in season.of_type(gm.Source) if s.key == key)
    return [r.id for r in season.citing(src) if not isinstance(r, gm.Source)]


def st(id, rule, quote, modality, subject, act, *, item="", read_from="TEXT", measure="", number=None, object=(),
       among=(), conditions=(), exceptions=(), consequence=("NONE", ""), when=(), scope="COVERED", rows=(),
       finding=None, holds=None, groups=None, demand=()) -> dict:
    """One statement. `finding` is (layer, note) or None; `holds` (a state's time), `groups` (WHOLE, SETS or
    RUNS: how a counted state holds) and `demand` (what a MUST or MUST_NOT's words demand: ["JUDGED"],
    ["CONTACT"], ...) are left out when empty."""
    out = {"id": id, "rule": rule, "item": item, "quote": quote, "read_from": read_from, "modality": modality,
           "subject": subject, "act": act, "measure": measure, "number": number, "object": list(object),
           "conditions": _pairs(conditions), "exceptions": _pairs(exceptions),
           "consequence": {"kind": consequence[0], "words": consequence[1]}, "when": list(when), "scope": scope,
           "rows": list(rows), "finding": None if finding is None else {"layer": finding[0], "note": finding[1]}}
    if among:
        out["among"] = list(among)
    if holds:
        out["holds"] = holds
    if groups:
        out["groups"] = groups
    if demand:
        out["demand"] = list(demand)
    return out


def write(path, statements) -> None:
    """The ledger as JSON Lines, one statement per line."""
    Path(path).write_text("".join(json.dumps(s, ensure_ascii=False) + "\n" for s in statements), encoding="utf-8")
    print(f"{len(statements)} statements -> {path}")
