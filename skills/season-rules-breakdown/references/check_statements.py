"""Check a statement ledger against a season file (and, optionally, the manual's text).

    python skills/season-rules-breakdown/references/check_statements.py STATEMENTS.jsonl SEASON.py
        [--manual manual/manual.md]
        [--rules KEY ...]   (a probe: NO_STATEMENTS and UNTRACED only for these rules)
        [--only KIND ...]   (list only these kinds, each item in full; the counts stay whole)

The ledger is JSON Lines: one statement per line, every key present (references/statements.md defines them).
It reports, by kind: FORMAT (a key missing, a word outside its list, a number or unit the package refuses),
NO_STATEMENTS (an in-scope numbered rule with none), NO_ROWS (an in-scope statement naming no rows and no finding),
UNKNOWN_ROW, ROW_NOT_CITING (a row named that does not cite the statement's rule), SCOPE_MISMATCH (an in-scope
statement of a rule marked out of scope), OUT_WITH_ROWS, QUOTE_NOT_IN_TEXT (read_from TEXT, but the words are not in the
converted manual's text, markup removed), ROW_DIFFERS (a statement's number is the bound of none of its Limits, an allow-list's `among`
differs from its Requirement's, a state's `holds`, STARTS, PAUSES, RESUMES or ENDS differs from its row's time, a SUPPORT
condition has no Touches with `support` in its rows, conditions in two or more cases have no AnyOf in theirs, its
`groups` differs from its row's Measured.groups, or its `demand` from its Requirements' demands), and, for information,
UNTRACED (rows citing an in-scope rule that none of its statements names in rows, subject, object or when),
LABEL_NARROWS (a robot, person or piece state whose label narrows but which has no conditions; a part, equipment,
person or group whose label narrows which items it is), UNQUOTED (with --manual: a paragraph, item, box or table of a
section that rows cite which no statement quotes), DEMAND_UNSTATED (a MUST or MUST_NOT with no number that became a
Requirement and has no `demand`) and FINDINGS per layer. A quote may be cut with '...'.
Exit code 1 when any problem kind but the information kinds is found.
"""

import argparse
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import game_model as gm  # noqa: E402
from game_model.coverage import page_text, read_manual  # noqa: E402
from game_model.manualtext import RULE_KEY, blocks  # noqa: E402
from game_model.quantities import QUANTITY_TYPES  # noqa: E402
from game_model.measures import MEASURE_QUANTITY  # noqa: E402
from game_model.scoring import leaves  # noqa: E402

WORDS = {
    "modality": {"MUST", "MUST_NOT", "MAY", "ONLY_THESE", "IS", "EARNS"},
    "scope": {c.name for c in gm.Coverage},
    "read_from": {"TEXT", "IMAGE"},
    "condition": {"PLACE", "CONTACT", "SUPPORT", "AMOUNT", "STATE", "TIME", "STARTS", "PAUSES", "RESUMES", "ENDS",
                  "MATCH_LEVEL", "EVENT_KIND"},
    "groups": {g.name for g in gm.Groups},
    "holds": {"WHILE", "ONLY_IN", "EVER_IN", "FIXED_AT"},
    "exception": {"LEFT_OUT", "EXCUSED", "ELSEWHERE"},
    "consequence": {"STATED", "NONE", "ELSEWHERE"},
    "layer": {"READING", "STATEMENT", "PLACEMENT", "GUIDANCE"},
    "edges": {e.name for e in gm.Edges},
    "demand": {"PLACE", "CONTACT", "SUPPORT", "STATE", "EFFECT", "JUDGED"},
}
KEYS = ("id", "rule", "item", "quote", "read_from", "modality", "subject", "act", "measure", "number", "object",
        "conditions", "exceptions", "consequence", "when", "scope", "rows", "finding")
OPTIONAL = ("among", "holds", "groups", "demand")
"""Keys a statement may leave out: `among` (left out: []), `holds` (a state's time; left out: not compared),
`groups` (how a counted state holds: WHOLE, SETS or RUNS; left out: not compared) and `demand` (what the words of a
MUST or MUST_NOT with no number demand or forbid; left out: DEMAND_UNSTATED)."""
FAILING = ("FORMAT", "NO_STATEMENTS", "NO_ROWS", "UNKNOWN_ROW", "ROW_NOT_CITING", "SCOPE_MISMATCH", "OUT_WITH_ROWS",
           "QUOTE_NOT_IN_TEXT", "ROW_DIFFERS")
INFORMATION = ("UNTRACED", "LABEL_NARROWS", "UNQUOTED", "DEMAND_UNSTATED", "FINDINGS")
DEMAND_KINDS = {"PLACE": "InZone", "CONTACT": "Touches", "SUPPORT": "Touches with support", "STATE": "InState",
                "EFFECT": "Causes"}
"""Each typed `demand` word and the kind of Requirement demand it becomes; JUDGED becomes none (the contact a
judged act needs is in the row's `conditions`)."""
UNITS = {u: q for q in QUANTITY_TYPES for u in q.units}
SIDES = {"OWN", "OPPONENT", "ANY"}
NARROWING = re.compile(r"\b(not|never|only|unless|until|except|exclud(?:ing|ed)|besides|other than|without|untouched|"
                       r"no longer|solely|nothing else)\b", re.I)
"""Words in a state's label that narrow which pieces, robots or people are in it."""
NARROWING_KIND = re.compile(NARROWING.pattern + r"|\bnon-?[a-z]|[≤≥<>]|\b(or less|or more|at most|at least|or "
                            r"lower|or higher|maximum|minimum)\b|\b(max|min)\.", re.I)
"""Words in a part's, equipment's, person's or group's label that narrow which items it is ('non-powered',
'used solely to record', 'other than the robot', '1 A or less', 'excluding its bumpers'); a thing whose
leaves_out holds the exception is typed, so not listed."""
CUT = re.compile(r"\s*(?:\.\.\.|…)\s*")
"""A cut in a quote: each piece must be in the text, in order (a quote over a page break, or a long rule)."""


def exact(text: str) -> Fraction:
    """'52', '1.25', '9/8' or '1 3/4' as an exact number."""
    parts = str(text).split()
    if len(parts) == 2:
        return Fraction(parts[0]) + Fraction(parts[1])
    return Fraction(parts[0])


def read_ledger(path: Path) -> tuple[list[dict], list[tuple[str, str, str]]]:
    rows, problems = [], []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as e:
            problems.append(("FORMAT", f"line {n}", f"not JSON: {e}"))
    return rows, problems


def _word(st: dict, key: str, value: object, words: str) -> list[str]:
    return [] if value in WORDS[words] else [f"{key} {value!r} is not one of {sorted(WORDS[words])}"]


def _number(st: dict) -> list[str]:
    num, measure = st["number"], st["measure"]
    if num is None:
        return []
    if not isinstance(num, dict) or set(num) != {"least", "most", "unit", "edges"}:
        return ["number is null or {least, most, unit, edges}"]
    out = _word(st, "number.edges", num["edges"], "edges")
    kind = MEASURE_QUANTITY[gm.Measure[measure]] if measure else UNITS.get(num["unit"])
    if kind is None or num["unit"] not in kind.units:
        out.append(f"unit {num['unit']!r} is not a unit of {kind.__name__ if kind else 'any kind'}"
                   + (f" (known: {', '.join(kind.units)})" if kind else ""))
    for side in ("least", "most"):
        if num[side] is not None and kind not in (gm.Version, None):
            try:
                kind(exact(num[side]), num["unit"]) if num["unit"] in kind.units else exact(num[side])
            except (ValueError, ZeroDivisionError, TypeError) as e:
                out.append(f"number.{side} {num[side]!r}: {e}")
    if num["least"] is None and num["most"] is None:
        out.append("number gives least, most or both")
    return out


def check_format(st: dict) -> list[str]:
    missing = [k for k in KEYS if k not in st]
    if missing:
        return [f"missing keys {missing}"]
    extra = set(st) - set(KEYS) - set(OPTIONAL)
    out = [f"unknown keys {sorted(extra)}"] if extra else []
    if not str(st["id"]).startswith("st.") or not str(st["quote"]).strip() or not str(st["rule"]).strip():
        out.append("id starts 'st.'; rule and quote are not empty")
    for key, words in (("modality", "modality"), ("scope", "scope"), ("read_from", "read_from")):
        out += _word(st, key, st[key], words)
    if st["measure"] and st["measure"] not in gm.Measure.__members__:
        out.append(f"measure {st['measure']!r} is not a Measure word (`python -m game_model explain Measure`)")
    elif not out:
        out += _number(st)
    for key, words in (("conditions", "condition"), ("exceptions", "exception")):
        for c in st[key] if isinstance(st[key], list) else [None]:
            case_ok = key == "conditions" and isinstance(c, dict) and str(c.get("case", "")).strip()
            if not isinstance(c, dict) or set(c) - ({"case"} if case_ok else set()) != {"kind", "words"}:
                out.append(f"each of {key} is {{kind, words}}" + (", with \"case\" for one of several cases joined "
                                                                 "by 'or'" if key == "conditions" else ""))
            else:
                out += _word(st, f"{key}.kind", c["kind"], words)
    cons = st["consequence"]
    if not isinstance(cons, dict) or set(cons) != {"kind", "words"}:
        out.append("consequence is {kind, words}")
    else:
        out += _word(st, "consequence.kind", cons["kind"], "consequence")
    if "holds" in st:
        out += _word(st, "holds", st["holds"], "holds")
    if "groups" in st:
        out += _word(st, "groups", st["groups"], "groups")
    if "demand" in st:
        if not isinstance(st["demand"], list) or not st["demand"]:
            out.append(f"demand is a list of one or more of {sorted(WORDS['demand'])}")
        else:
            out += [m for d in st["demand"] for m in _word(st, "demand", d, "demand")]
    for key in ("object", "when", "rows", "among"):
        if not isinstance(st.get(key, []), list) or not all(isinstance(x, str) for x in st.get(key, [])):
            out.append(f"{key} is a list of ids or words")
    sides = [x for x in st["object"] if isinstance(x, str) and ":" in x and x.split(":", 1)[1] not in SIDES]
    if sides:
        out.append(f"object {sides}: an id, or id:SIDE with SIDE one of {sorted(SIDES)}")
    bad_when = [w for w in st["when"] if isinstance(w, str) and not w.startswith("period.")
                and w not in gm.Stage.__members__]
    if bad_when:
        out.append(f"when {bad_when}: a Stage word or a period id")
    f = st["finding"]
    if f is not None and (not isinstance(f, dict) or set(f) != {"layer", "note"}):
        out.append("finding is null or {layer, note}")
    elif f is not None:
        out += _word(st, "finding.layer", f["layer"], "layer")
    return out


def package_word(x: str) -> bool:
    """'Trigger.REPEATED': a word of the package's own lists, which a definition the manual repeats may become."""
    kind, _, member = x.partition(".")
    words = getattr(gm, kind, None)
    return isinstance(words, type) and issubclass(words, gm.Word) and member in words.__members__


def _amount(kind, text, unit):
    return gm.Unbounded.UNBOUNDED if text is None else kind(exact(text), unit)


def differs(st: dict, season, ids: set) -> list[str]:
    """Where a statement's typed answer and its rows disagree: a bound no Limit of that measure among its rows has
    (own bounds or an or_meets way), or an allow-list whose kinds differ from its Requirement's `among`."""
    rows = [season.get(r) for r in st["rows"] if r in ids]
    out = []
    num, measure = st["number"], st["measure"]
    limits = [r for r in rows if isinstance(r, gm.Limit) and measure and r.measure.name == measure]
    if st["modality"] in ("MUST", "MUST_NOT") and num and limits:
        kind = MEASURE_QUANTITY[gm.Measure[measure]]
        if kind is not gm.Version and num["unit"] in kind.units:
            want = (_amount(kind, num["least"], num["unit"]), _amount(kind, num["most"], num["unit"]))
            floor = lambda x: gm.Unbounded.UNBOUNDED if isinstance(x, gm.Quantity) and x.si == 0 else x  # 'least 0'
            if not any((floor(w.least), w.most) == (floor(want[0]), want[1]) for r in limits for w in (r, *r.or_meets)):
                out.append(f"no Limit among its rows ({', '.join(r.id for r in limits)}) has the bounds "
                           f"{num['least']} to {num['most']} {num['unit']}")
    for r in rows:
        if st["modality"] == "ONLY_THESE" and isinstance(r, gm.Requirement) and r.must is gm.Must.ONLY_THESE:
            if set(st.get("among", [])) != {k.id for k in r.among}:
                out.append(f"`among` {sorted(st.get('among', []))} but {r.id} ranges over "
                           f"{sorted(k.id for k in r.among)}")
    return (out + _time_differs(st, rows) + _support_differs(st, rows) + _cases_differ(st, rows)
            + _demand_differs(st, rows))


def demand_kind(c: object) -> str:
    """The `demand` word a Requirement demand is: PLACE, CONTACT, SUPPORT, STATE or EFFECT."""
    if isinstance(c, gm.Touches):
        return "CONTACT" if c.support is gm.Support.CONTACT else "SUPPORT"
    return {gm.InZone: "PLACE", gm.InState: "STATE", gm.Causes: "EFFECT"}.get(type(c), "?")


def _demand_differs(st: dict, rows: list) -> list[str]:
    """What the words demand or forbid (`demand`) against the demands of the Requirements it became. A typed demand
    the words do not state makes the row wider than the rule: under MUST_NOT it forbids every such contact, place
    or effect ('may not grab a field element' typed as contact forbids driving on the carpet)."""
    words = set(st.get("demand") or ())
    reqs = [r for r in rows if isinstance(r, gm.Requirement) and r.must is not gm.Must.ONLY_THESE]
    if not words or not reqs or st["modality"] not in ("MUST", "MUST_NOT"):
        return []
    out = []
    allowed = words | ({"STATE"} if "JUDGED" in words else set())  # a judged act may be a judged state of its own
    for r in reqs:
        extra = sorted({demand_kind(c) for c in r.demands} - allowed)
        if extra:
            out.append(f"{r.id} demands {', '.join(extra)} the words do not ({sorted(words)}): a demand wider than "
                       f"the rule; what a judged act needs goes in `conditions`, never `demands` (`patterns grab`)")
    have = {demand_kind(c) for r in reqs for c in r.demands}
    missing = sorted((words - {"JUDGED"}) - have)
    if missing:
        out.append(f"the words demand {', '.join(missing)} but no Requirement among its rows "
                   f"({', '.join(r.id for r in reqs)}) has such a demand "
                   f"({', '.join(DEMAND_KINDS[m] for m in missing)})")
    return out


def demand_unstated(good: list[dict], season) -> list[tuple[str, str, str]]:
    """MUST and MUST_NOT statements with no number that became a Requirement, with no `demand` word."""
    ids = {r.id for r in season}
    out = []
    for st in good:
        reqs = [season.get(r) for r in st["rows"] if r in ids and isinstance(season.get(r), gm.Requirement)]
        if st["modality"] in ("MUST", "MUST_NOT") and not st["number"] and reqs and "demand" not in st:
            out.append(("DEMAND_UNSTATED", st["id"], "no `demand`: say what the words themselves demand or forbid "
                                                    "(PLACE, CONTACT, SUPPORT, STATE, EFFECT, or JUDGED for an act "
                                                    "only officials tell apart)"))
    return out


def _cases_differ(st: dict, rows: list) -> list[str]:
    """Conditions in two or more cases ('A. touching the shelf, or B. held up by ...': "case" A, B) need an AnyOf
    in the rows they became, or a row per case; one state holding them all as one list ANDs them."""
    cases = {c["case"] for c in st["conditions"] if c.get("case")}
    if len(cases) < 2 or len(rows) >= len(cases):
        return []
    def conds(row):
        test = getattr(row, "test", None)
        return tuple(getattr(row, "conditions", ())) + (tuple(test.conditions) if isinstance(test, gm.Observed) else ())
    if any(isinstance(c, gm.AnyOf) for r in rows for c in conds(r)):
        return []
    return [f"conditions in {len(cases)} cases joined by 'or', but no AnyOf in its rows: one AnyOf of the cases "
            f"(`patterns any of`)"]


def _support_differs(st: dict, rows: list) -> list[str]:
    """A SUPPORT condition (weight borne: 'supported by', 'resting on') needs a Touches with `support` in the rows
    it became; support written as contact decides ordinary cases wrongly (`patterns supported`)."""
    if not any(c["kind"] == "SUPPORT" for c in st["conditions"]):
        return []
    def touches(row):
        test = getattr(row, "test", None)
        conds = leaves(tuple(getattr(row, "conditions", ()))) + tuple(getattr(row, "demands", ()))
        conds += tuple(test.defining) if isinstance(test, gm.Observed) else ()
        return [c for c in conds if isinstance(c, gm.Touches)]
    if any(c.support is not gm.Support.CONTACT for r in rows for c in touches(r)):
        return []
    return ["a SUPPORT condition, but no Touches in its rows has `support` (SOME or ALL): support is not contact"]


def _time_differs(st: dict, rows: list) -> list[str]:
    """A defining statement's `holds`, STARTS and ENDS conditions against its state's row (Observed when,
    ever_in, decided_at, begun_by, ended_by)."""
    state = next((r for r in rows if isinstance(r, gm.Achievement) and r.id == st["subject"]
                  and isinstance(r.test, gm.Observed)), None)
    if state is None:
        return []
    group = next((c.groups.name for c in state.test.conditions if isinstance(c, gm.Measured)
                  and c.groups is not gm.Groups.WHOLE), "WHOLE")
    out = [f"groups {st['groups']} but {state.id} counts {group} (Measured.groups)"] \
        if "groups" in st and st["groups"] != group else []
    if st["modality"] != "IS":
        return out
    t = state.test
    row_holds = ("ONLY_IN" if t.when else "EVER_IN" if t.ever_in
                 else "FIXED_AT" if isinstance(t.decided_at, gm.Instant) else "WHILE")
    if "holds" in st and st["holds"] != row_holds:
        out.append(f"holds {st['holds']} but {state.id} is {row_holds} (when / ever_in / decided_at)")
    if any(c["kind"] == "ENDS" for c in st["conditions"]) and not t.ended_by:
        out.append(f"an ENDS condition, but {state.id} has no Observed.ended_by")
    if any(c["kind"] == "STARTS" for c in st["conditions"]) and not t.begun_by:
        out.append(f"a STARTS condition, but {state.id} has no Observed.begun_by")
    if any(c["kind"] in ("PAUSES", "RESUMES") for c in st["conditions"]) and not t.pauses:
        out.append(f"a PAUSES or RESUMES condition, but {state.id} has no Observed.pauses (a plain 'pauses while' "
                   f"is a condition of its own kind, held False)")
    return out


TYPOGRAPHY = str.maketrans({"‘": "'", "’": "'", "‛": "'", "ʼ": "'", "“": '"', "”": '"',
                            "„": '"', "–": "-", "—": "-", "−": "-", "‑": "-", " ": " ",
                            "­": ""})
"""Typographic quotes, dashes and spaces read as their plain forms when a quote is matched (a writer typing ' for
the printed ’ quotes the same words)."""


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(TYPOGRAPHY)).strip()


def in_text(quote: str, text: str) -> bool:
    """Whether the quote's words are in the text, each piece between cuts ('...') in order."""
    at = 0
    for piece in (squash(p) for p in CUT.split(quote)):
        if piece:
            found = text.find(piece, at)
            if found < 0:
                return False
            at = found + len(piece)
    return True


def check(ledger: list[dict], season, manual: str | None, rules: tuple = ()) -> list[tuple[str, str, str]]:
    """Every problem, as (kind, where, message). `rules`: a probe's rule keys; coverage only for those."""
    out, seen, good = [], set(), []
    for st in ledger:
        sid = str(st.get("id", "?"))
        msgs = check_format(st)
        if sid in seen:
            msgs.append("id used twice")
        seen.add(sid)
        out += [("FORMAT", sid, m) for m in msgs]
        if not msgs:
            good.append(st)
    sources = {s.key: s for s in season.of_type(gm.Source)}
    ids = {r.id for r in season}
    text = squash("\n".join(line for _, line in page_text(manual))) if manual is not None else None  # no footers
    for st in good:
        sid, src = st["id"], sources.get(st["rule"])
        covered = st["scope"] == "COVERED"
        if src is None:
            out.append(("UNKNOWN_ROW", sid, f"no Source with key {st['rule']!r} in the season"))
        elif covered and src.coverage is not gm.Coverage.COVERED:
            out.append(("SCOPE_MISMATCH", sid, f"scope COVERED but {src.id} is {src.coverage.name}"))
        if covered and not st["rows"] and st["finding"] is None:
            out.append(("NO_ROWS", sid, "names no rows and no finding"))
        if not covered and st["rows"]:
            out.append(("OUT_WITH_ROWS", sid, "an out-of-scope statement names rows"))
        named = st["rows"] + ([st["subject"]] if st["rows"] and "." in st["subject"] else [])
        named += [x.split(":")[0] for x in st["object"] + st["when"] if st["rows"] and "." in x]
        out += [("UNKNOWN_ROW", sid, f"{x!r} is not a row of the season (nor a package word, 'Trigger.REPEATED')")
                for x in named if x not in ids and not package_word(x)]
        for rid in (x for x in st["rows"] if x in ids):
            keys = {s.key for s in getattr(season.get(rid), "sources", ())}
            if st["rule"] not in keys and rid != getattr(src, "id", None):
                out.append(("ROW_NOT_CITING", sid, f"{rid} does not cite {st['rule']}: `rows` holds what this "
                                                   f"statement became; a row of another rule it only uses "
                                                   f"goes in `object` or `when`"))
        out += [("ROW_DIFFERS", sid, m) for m in differs(st, season, ids)]
        if text is not None and st["read_from"] == "TEXT" and not in_text(st["quote"], text):
            out.append(("QUOTE_NOT_IN_TEXT", sid, "the words are not in manual.md's text (markup removed, struck-out "
                                                  "words dropped); fix the quote (mark a cut with '...'), or say "
                                                  "read_from IMAGE for words read only from a figure"))
    return (out + coverage(ledger, good, season, rules) + (unquoted(good, season, manual) if manual else [])
            + demand_unstated(good, season))


HEADING_KEY = re.compile(r"^#+\s+(\d+(?:\.\d+)+)(?!\S)")


def unquoted(good: list[dict], season, manual: str) -> list[tuple[str, str, str]]:
    """Paragraphs, lettered items, boxes and tables of a section that rows cite which no statement quotes: a
    cited section is not thereby entered whole (its other items may state facts no row holds yet)."""
    cited = {s.key for s in season.of_type(gm.Source) if s.kind is gm.SourceKind.SECTION
             and s.coverage is gm.Coverage.COVERED and any(not isinstance(r, gm.Source) for r in season.citing(s))}
    pieces: dict[str, list[str]] = {}  # the section's own statements' quotes, each cut piece
    for st in good:
        pieces.setdefault(st["rule"], []).extend(q for q in (squash(x) for x in CUT.split(st["quote"])) if q)
    out, key = [], None
    for page, raw, words in blocks(manual):
        if raw.startswith("#") or RULE_KEY.match(raw):
            m = HEADING_KEY.match(raw)
            key = m.group(1) if m and m.group(1) in cited else None
            continue
        w = re.sub(r"^[-•▪◦·]\s+", "", squash(words))  # a printed list bullet is not a word
        if key is None or len(w) < 12 or (w.startswith(("Figure ", "Table ")) and len(w) < 120):
            continue
        mine = [q for k in ((key,) if not raw.startswith("<table") else pieces) for q in pieces.get(k, ())]
        if not any(w in q or (q in w and len(q) >= 12) for q in mine):
            out.append(("UNQUOTED", key, f"page {page}: is in a section rows cite and no statement quotes it: "
                                         f"write its statements (or one OUT_NOT_A_RULE statement): '{w}'"))
    return out


def mentioned(st: dict) -> set[str]:
    """Row ids a statement names anywhere: what it became (`rows`), its subject, its object and its times. A row
    the rule defines on the way and the statement only uses (a bare stand-in, a helper state) is traced by being
    named in `object` or `when`."""
    return {*st["rows"], st["subject"], *(x.split(":")[0] for x in st["object"] + st["when"])}


def coverage(ledger: list[dict], good: list[dict], season, rules: tuple = ()) -> list[tuple[str, str, str]]:
    """Rules in scope with no statements; rows citing a rule that none of its statements names; findings."""
    out = []
    by_rule: dict[str, list[dict]] = {}
    for st in ledger:
        by_rule.setdefault(str(st.get("rule")), []).append(st)
    sources = [s for s in season.of_type(gm.Source) if not rules or s.key in rules]
    for src in sources:
        if src.kind is gm.SourceKind.NUMBERED_RULE and src.coverage is gm.Coverage.COVERED and src.key not in by_rule:
            out.append(("NO_STATEMENTS", src.key, f"{src.id} is in scope and has no statements"))
    for src in sources:
        named = {r for st in by_rule.get(src.key, []) if st in good for r in mentioned(st)}
        if src.coverage is not gm.Coverage.COVERED or src.key not in by_rule:
            continue
        loose = sorted(r.id for r in season.citing(src) if r.id not in named and not isinstance(r, gm.Source))
        if loose:
            out.append(("UNTRACED", src.key, f"cited by rows no statement of it names (in rows, subject, object or "
                                             f"when): {', '.join(loose)}"))
    for st in good:
        if st["finding"]:
            out.append(("FINDINGS", st["id"], f"{st['finding']['layer']}: {st['finding']['note']}"))
    return out + label_narrows(season)


def label_narrows(season) -> list[tuple[str, str, str]]:
    """States of a robot, person or piece whose label narrows ('not touching', 'only', 'besides') but whose
    definition has no condition (none in begun_by, conditions, pauses or ended_by): the narrowing may live only in
    the label (`patterns not touching`)."""
    out = []
    for a in season.of_type(gm.Achievement):
        test = a.test
        if (a.actor in (gm.Actor.ROBOT, gm.Actor.PERSON, gm.Actor.PIECE) and isinstance(test, gm.Observed)
                and not test.defining and NARROWING.search(a.label)):
            out.append(("LABEL_NARROWS", a.id, f"label {a.label!r} narrows, but the state has no conditions: type "
                                               f"its place, contact or other states, or log why the words are judged"))
    kinds = (gm.ThingKind.ROBOT_PART, gm.ThingKind.TEAM_EQUIPMENT, gm.ThingKind.PERSON, gm.ThingKind.GROUPING)
    for t in season.of_type(gm.Thing):
        listed = t.kind is gm.ThingKind.GROUPING and t.members  # its members say which items it is
        if t.kind in kinds and NARROWING_KIND.search(t.label) and not t.leaves_out and not listed:
            out.append(("LABEL_NARROWS", t.id, f"label {t.label!r} narrows which items it is: say it in a field (a "
                                               f"part state, a group's members or excludes, leaves_out for 'the whole "
                                               f"except X', a Limit, a Thing per holder) or log why the words are "
                                               f"judged (`patterns label`)"))
    return out


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # quotes hold fractions and signs a console may lack
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("ledger"), p.add_argument("season"), p.add_argument("--manual")
    p.add_argument("--rules", nargs="*", default=(), help="a probe: count coverage only for these rule keys")
    p.add_argument("--only", nargs="*", default=(), help="list only these kinds (the counts stay whole), each "
                                                          "item in full: --only UNTRACED UNQUOTED")
    a = p.parse_args(argv)
    ledger, problems = read_ledger(Path(a.ledger))
    season = gm.load(a.season)
    problems += check(ledger, season, read_manual(a.manual) if a.manual else None, tuple(a.rules))
    kinds = (*FAILING, *INFORMATION)
    print(f"{len(ledger)} statements; " + ", ".join(f"{k} {sum(1 for x in problems if x[0] == k)}" for k in kinds))
    layers = [x[2].split(":")[0] for x in problems if x[0] == "FINDINGS"]
    if layers:
        print("findings by layer: " + ", ".join(f"{l} {layers.count(l)}" for l in sorted(set(layers))))
    for kind, where, msg in problems:
        if not a.only or kind in a.only:
            print(f"  {kind:<17} {where:<24} {msg}")
    return 1 if any(x[0] in FAILING for x in problems) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
