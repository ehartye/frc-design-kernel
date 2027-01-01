"""2014 FIRST Robotics Competition, AERIAL ASSIST: the season, described from manual/manual.md only.

Written pass by pass (skills/season-rules-breakdown/SKILL.md). Reading log: `# READING:` lines at the rows.
"""

import json
import re
import sys
from datetime import date
from fractions import Fraction
from pathlib import Path

from game_model import *
from game_model.manualtext import find_table, read_manual

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parent.parent
QUOTES = json.loads((HERE / "quotes.json").read_text(encoding="utf-8"))
MANUAL_MD = read_manual(ROOT / "manual" / "manual.md")
RAW_MD = (ROOT / "manual" / "manual.md").read_text(encoding="utf-8")

sys.path.insert(0, str(REPO / "skills" / "season-rules-breakdown" / "references"))
from statement_kit import num, st  # noqa: E402

# =====================================================================================================================
# Helpers
# =====================================================================================================================
NS = Blank.NOT_STATED
NA = Blank.NOT_APPLICABLE
UNB = Unbounded.UNBOUNDED
OFF = Judge.OFFICIALS
FSYS = Judge.FIELD_SYSTEM
INSP = Judge.INSPECTORS
OWN = Side.OWN
OPP = Side.OPPONENT
ANY = Side.ANY
ACT = Tested.ACTOR
OTHER = Tested.OTHER_ROBOT
RCV = Tested.RECEIVER
STATE = Nature.STATE
EVENT = Nature.EVENT
ADD = Combine.ADD
REP = Combine.REPLACE
QUAL = (MatchLevel.QUALIFICATION,)
PLAYOFF = (MatchLevel.PLAYOFF,)
BOTH_LEVELS = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
ALWAYS = Stage.ALWAYS
INSPECT = Stage.INSPECTION
MSTART = Stage.MATCH_START
WMATCH = Stage.WHOLE_MATCH
AMATCH = Stage.AFTER_MATCH
MEAS = Basis.MEASURED
MAKER = Basis.STATED_BY_MAKER
SET = Basis.SETTING

ST: list[dict] = []
CITING: dict[str, str] = {}
USES: dict[str, list[str]] = {}


def _clean_md(chunk: str) -> str:
    """Strip markdown/HTML markup the same way check_statements reads manual.md."""
    chunk = re.sub(r"<!--\s*page\s+\d+\s*-->", " ", chunk)
    chunk = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", chunk)
    chunk = re.sub(r"^> \*\*Image description:\*\*.*$", " ", chunk, flags=re.M)
    chunk = re.sub(r"~~.*?~~", " ", chunk, flags=re.S)
    chunk = re.sub(r"</?(?:table|tr|td|th|br|sup|sub)(?:\s[^>]*)?>", " ", chunk)
    chunk = chunk.replace("&amp;", "&").replace("&gt;", ">").replace("&lt;", "<")
    chunk = re.sub(r"^#+\s*", "", chunk, flags=re.M)
    chunk = re.sub(r"^>\s*", "", chunk, flags=re.M)
    chunk = chunk.replace("**", "")
    return re.sub(r"\s+", " ", chunk).strip()


def _md_slice(start_heading: str, end_heading: str | None = None) -> tuple[int, str]:
    """Return (pdf_page, cleaned_text) between two exact markdown heading lines."""
    lines = RAW_MD.splitlines()
    page = 0
    start_idx = None
    start_page = 0
    end_idx = len(lines)
    for i, ln in enumerate(lines):
        m = re.match(r"<!--\s*page\s+(\d+)\s*-->", ln)
        if m:
            page = int(m.group(1))
        elif start_idx is None and ln.strip() == start_heading.strip():
            start_idx = i + 1
            start_page = page
        elif start_idx is not None and end_heading is not None and ln.strip() == end_heading.strip():
            end_idx = i
            break
    if start_idx is None:
        raise ValueError(f"Heading not found: {start_heading!r}")
    return start_page, _clean_md("\n".join(lines[start_idx:end_idx]))


def _snippet(text: str, phrase: str, max_len: int = 240) -> str:
    """Return an exact substring of text starting at phrase (trimmed cleanly)."""
    idx = text.find(phrase)
    if idx < 0:
        raise ValueError(f"Phrase not found in text: {phrase!r}")
    end = min(len(text), idx + max_len)
    return text[idx:end].strip()


def _align_piece(haystack: str, needle: str) -> str:
    """Find needle in haystack ignoring whitespace-only differences (PDF wrap joins) and return verbatim text."""
    needle = re.sub(r"\s+", " ", needle).strip()
    if not needle or needle in haystack:
        return needle
    ns = re.sub(r"\s+", "", needle)
    hs_chars = []
    hs_idx = []
    for idx, ch in enumerate(haystack):
        if not ch.isspace():
            hs_chars.append(ch)
            hs_idx.append(idx)
    hs = "".join(hs_chars)
    pos = hs.find(ns)
    if pos < 0:
        return needle
    return haystack[hs_idx[pos]:hs_idx[pos + len(ns) - 1] + 1]


def _align_quote(rule: str, quote: str) -> str:
    src = SRC.get(rule)
    if src is None:
        return quote
    hay = _clean_md(src.quote)
    parts = [p.strip() for p in quote.split("...")]
    aligned = [_align_piece(hay, p) for p in parts if p]
    return " ... ".join(aligned)


def S(sid, rule, quote, modality, subject, act, **kw):
    row_list = kw.pop("rows", ())
    kw["rows"] = [r.id if hasattr(r, "id") else r for r in row_list]
    if hasattr(subject, "id"):
        subject = subject.id
    if "object" in kw:
        kw["object"] = [o.id if hasattr(o, "id") else o for o in kw["object"]]
    if "among" in kw:
        kw["among"] = [o.id if hasattr(o, "id") else o for o in kw["among"]]
    if "when" in kw:
        kw["when"] = [w.id if hasattr(w, "id") else (w.name if hasattr(w, "name") else w) for w in kw["when"]]
    if "consequence" in kw and isinstance(kw["consequence"], dict):
        kw["consequence"] = (kw["consequence"]["kind"], kw["consequence"]["words"])
    if "conditions" in kw:
        kw["conditions"] = [
            (c["kind"], c["words"], c["case"]) if isinstance(c, dict) and "case" in c
            else ((c["kind"], c["words"]) if isinstance(c, dict) else c)
            for c in kw["conditions"]
        ]
    if kw.get("read_from", "TEXT") == "TEXT":
        quote = _align_quote(rule, quote)
    ST.append(st(sid, rule, quote, modality, subject, act, **kw))
    return sid


def own(x):
    return Copy(of=x, side=OWN)


def opp(x):
    return Copy(of=x, side=OPP)


def anyc(x):
    return Copy(of=x, side=ANY)


def L(val, unit="in"):
    return Length(val, unit)


def M(val, unit="lb"):
    return Mass(val, unit)


def D(val, unit="s"):
    return Duration(val, unit)


def I(val):
    return Instant(val)


def C(val):
    return Count(val)


def P(val):
    return Points(val)


def RP(val):
    return RankingPoints(val)


def band(nom, lo=None, hi=None, exact=Exactness.NOMINAL):
    return Band(nominal=nom, least=nom if lo is None else lo, most=nom if hi is None else hi, exactness=exact)


def thing(ident, label, sources, kind, belongs=Belonging.SHARED, copies=C(1), part_of=(), members=(),
          leaves_out=(), roles=(), term=NS, ordered_by=()):
    return Thing(id=ident, label=label[:100], sources=tuple(sources), term=term, kind=kind,
                 belongs=belongs, copies=copies, part_of=tuple(part_of), members=tuple(members),
                 leaves_out=tuple(leaves_out), roles=tuple(roles), ordered_by=tuple(ordered_by))


def zone(ident, label, sources, form=ZoneForm.VOLUME, belongs=Belonging.SHARED, copies=C(1),
         top=UNB, tape=Tape.INCLUDED, part_of=(), term=NS):
    return Zone(id=ident, label=label[:100], sources=tuple(sources), term=term, form=form,
                belongs=belongs, copies=copies, top=top, tape=tape, part_of=tuple(part_of))


def dim(ident, label, sources, of, measure, value, reference=NA):
    return Dimension(id=ident, label=label[:100], sources=tuple(sources), of=of, measure=measure,
                     value=value, reference=reference)


def ach(ident, label, sources, actor, test, term=NS):
    return Achievement(id=ident, label=label[:100], sources=tuple(sources), term=term, actor=actor, test=test)


def award(ident, label, sources, achievement, value, *, during=(), assessed=None, levels=BOTH_LEVELS,
          each_beyond=NA, credit_event=NA, term=NS):
    if assessed is None:
        assessed = CheckedAt(at=I(150), reached_by=NA, any_moment=False)
    return Award(id=ident, label=label[:100], sources=tuple(sources), term=term, achievement=achievement,
                 value=value, during=tuple(during), assessed=assessed, levels=tuple(levels),
                 each_beyond=each_beyond, credit_event=credit_event)


def sanc(pen, times=Times.ONCE, whom=Whom.OPPONENT_ALLIANCE):
    return Sanction(penalty=pen, times=times, whom=whom)


def tier(*effects, when=(), if_any=(), stated="", combine=REP, choice=False):
    return Tier(when=tuple(when), applies_if=tuple(if_any), stated=stated, combine=combine,
                effects=tuple(effects), officials_choose=choice)


def touches(part, things=(), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT, robot=ACT):
    return Touches(robot=robot, part=part, things=tuple(things), excludes=tuple(excludes),
                   via=tuple(via), within=tuple(within), touching=touching, support=support)


def in_zone(part, zones, test=ZoneTest.PARTLY_IN, robot=ACT):
    return InZone(robot=robot, part=part, test=test, zones=tuple(zones))


def in_state(state, holds=True, robot=ACT):
    return InState(robot=robot, state=state, holds=holds)


def meas(subject, measure, least=UNB, most=UNB, per=(Per.EACH_ROBOT,), basis=MEAS, edges=Edges.ALLOWED,
         groups=Groups.WHOLE):
    return Measured(subject=subject, measure=measure, basis=basis, per=tuple(per),
                    least=least, most=most, edges=edges, groups=groups)


def lim(ident, label, sources, subject, measure, least=UNB, most=UNB, *, basis=MEAS, per=(Per.EACH_ROBOT,),
        edges=Edges.ALLOWED, or_meets=(), only=(), reference=NA, tolerance=NA, events=(), excludes=(),
        when=(INSPECT,), conditions=(), judged_by=INSP, allowance=(), consequences=()):
    return Limit(id=ident, label=label[:100], sources=tuple(sources), subject=subject, measure=measure,
                 basis=basis, per=tuple(per), least=least, most=most, edges=edges, or_meets=tuple(or_meets),
                 only=tuple(only), reference=reference, tolerance=tolerance, events=tuple(events),
                 excludes=tuple(excludes), when=tuple(when), conditions=tuple(conditions),
                 judged_by=judged_by, allowance=tuple(allowance), consequences=tuple(consequences))


def req(ident, label, sources, actor, must, *, among=(), involves=(), excludes=(), demands=(),
        when=(WMATCH,), conditions=(), judged_by=OFF, allowance=(), consequences=(), events=()):
    return Requirement(id=ident, label=label[:100], sources=tuple(sources), actor=actor, must=must,
                       among=tuple(among), involves=tuple(involves), excludes=tuple(excludes),
                       demands=tuple(demands), when=tuple(when), conditions=tuple(conditions),
                       judged_by=judged_by, allowance=tuple(allowance), consequences=tuple(consequences),
                       events=tuple(events))


# =====================================================================================================================
# Pass 3. Sources and scope
# =====================================================================================================================
# READING: issued Blank.NOT_STATED. No edition mark or issue date is printed on the cover or running headers/footers.
# Each section carries its own Revision History table (latest entry: 4/08/2014 in Section 5.7, 3/20/2014 in 3.3,
# 3/18/2014 in 4.12, 3/4/2014 in 2.3, 2/18/2014 in 6.2). The PDF's sha256 identifies the exact copy read.
# Location URL may now serve a later edition than the copy whose sha256 is recorded.
MANUAL = Document(
    id="doc.manual",
    label="2014 FRC Game Manual (AERIAL ASSIST)",
    kind=DocKind.MANUAL,
    version="not printed",
    issued=NS,
    location="https://firstfrc.blob.core.windows.net/frcarchive/2014/2014-game-manual.pdf",
    sha256="b7b8fcf4df25b416d643ec7ab1b08ebcb3ec71a53c8b88256338435f28bdb088",
)

DOC_DRAWING = Document(
    id="doc.fe-00037",
    label="2014 - Arena Layout and Marking (FE-00037 Rev B)",
    kind=DocKind.DRAWING,
    version="FE-00037 Rev B",
    issued=date(2014, 2, 18),
    location="https://web.archive.org/web/20140910152420id_/http://www.usfirst.org/sites/default/files/uploadedFiles/Robotics_Programs/FRC/Game_and_Season__Info/2014/fe-00037_RevB.pdf",
    sha256="9bee914a083188e802f7108d792b1e5159562f2c575bab0fc8cfae7b725d9c30",
)
FE_2 = Source(
    id="src.fe-00037-sheet-2", label="FE-00037 sheet 2", key="FE-00037 sheet 2",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=2, coverage=Coverage.COVERED,
    quote="FE-00037-01 (2) Drivers Station; FE-00037-02 (2) Guardrail Assembly; GE-14000 (1) Truss Assembly; GE-14020 (2) Top Goal Assembly; GE-14046 (4) ge-14045.asm; GE-14056 (4) Vertical Reflector; GE-14063 (2) Pedestal",
)
FE_3 = Source(
    id="src.fe-00037-sheet-3", label="FE-00037 sheet 3", key="FE-00037 sheet 3",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=3, coverage=Coverage.COVERED,
    quote="648.0+4.0/-.0; (318.0)",
)
FE_4 = Source(
    id="src.fe-00037-sheet-4", label="FE-00037 sheet 4", key="FE-00037 sheet 4",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=4, coverage=Coverage.COVERED,
    quote="138.00±.25; 37.00±.25; 82.75±.25; 29.00±.25; 28.00±.25; 7.00±.25; 32.50±.25; 296.0±1.0; 62.0±.5; 74.0±.5; 9.12; 23.50; 8.00; 32.00; 37.50; 68.00",
)
FE_5 = Source(
    id="src.fe-00037-sheet-5", label="FE-00037 sheet 5", key="FE-00037 sheet 5",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=5, coverage=Coverage.COVERED,
    quote="216.0; 2X 400.0; 2X 196.0; 2X 30.0; 4X 79.0; 2X 81.0; 4X 154.0; 4X 30.0; (4X 62.8); 8.0",
)

OUT_EVENT_RULES = {
    # READING: G1 entering the FIELD only when LED strings are green (between matches): event rule.
    "G1": "entering the FIELD between matches when LEDs turn green",
    # READING: G13 civility toward teams, personnel, and event attendees: event conduct rule.
    "G13": "civility at the event",
    # READING: R14 bagging/crating robot by Stop Build Day: build-season event logistics rule.
    "R14": "bag and tag by Stop Build Day",
    # READING: R15 hands-off bagged robot between events and outside pit hours: event schedule rule.
    "R15": "hands-off bagged robot and pit hours",
    # READING: R18 45 lbs static fabricated items brought into pits at initial load-in: event pit logistics.
    "R18": "withheld fabricated items brought into pits at load-in",
    # READING: T1 safety glasses and closed-toed shoes in ARENA: event safety attire rule.
    "T1": "safety glasses and closed-toed shoes at the event",
    # READING: T2 wireless robot control only on field/practice field: event venue rule.
    "T2": "wireless control outside field and practice field",
    # READING: T3 practice field radio: event practice-field rule.
    "T3": "practice field radio",
    # READING: T4 no team 802.11 wireless access points in venue: event venue rule.
    "T4": "venue wireless access points",
    # READING: T5 no interfering with wireless communications in venue: event venue rule.
    "T5": "interfering with event wireless communications",
    # READING: T6 pass inspection before competing in Qualification/Elimination: event eligibility.
    "T6": "inspection eligibility before matches",
    # READING: T7 rectify non-compliance before competing: event inspection procedure.
    "T7": "rectifying non-compliance before competing",
    # READING: T8 presenting all mechanisms at inspection: event inspection procedure.
    "T8": "presenting all mechanisms at inspection",
    # READING: T9 presenting BOM at inspection: event inspection procedure.
    "T9": "presenting BOM at inspection",
    # READING: T10 re-inspection after post-inspection modification: event inspection procedure.
    "T10": "re-inspection procedure",
    # READING: T11 fabricating items only in pit areas/machine shops at events: event pit rule.
    "T11": "fabricating only in pits or machine shops at events",
    # READING: T12 powered-off/unpressurized inspection safety procedure: event inspection procedure.
    "T12": "powered-off inspection procedure",
    # READING: T13 student question box after match reset: event referee interaction procedure.
    "T13": "question box procedure after match",
    # READING: T14 remain in station/HP area until green reset signal: post-match event procedure.
    "T14": "remaining in station until green reset signal",
    # READING: T15 robots not re-enabled after match conclusion: post-match event procedure.
    "T15": "not re-enabling robot after match",
    # READING: T16 arena fault replay determination: tournament match replay rule.
    "T16": "arena fault replay procedure",
    # READING: T17 requesting timeout with coupon: tournament procedure.
    "T17": "timeout coupon procedure",
    # READING: T18 no cascading timeouts: tournament procedure.
    "T18": "cascading timeouts",
    # READING: T19 timeouts not transferrable: tournament procedure.
    "T19": "timeout transferability",
    # READING: T20 backup team coupon procedure: tournament procedure.
    "T20": "backup team coupon procedure",
    # READING: T21 no timeout/backup after stopped elimination match: tournament procedure.
    "T21": "timeout/backup after stopped match",
}

SRC: dict[str, Source] = {}
for _k, _q in QUOTES.items():
    SRC[_k] = Source(
        id=f"src.{_k.lower()}",
        label=f"rule {_k}",
        key=_k,
        kind=SourceKind.NUMBERED_RULE,
        document=MANUAL,
        page=_q["page"],
        quote=_q["text"],
        coverage=Coverage.OUT_EVENT if _k in OUT_EVENT_RULES else Coverage.COVERED,
    )


def add_sec_src(key: str, start_h: str, end_h: str | None, *, kind=SourceKind.SECTION,
                coverage=Coverage.COVERED, label: str | None = None, quote_override: str | None = None,
                page_override: int | None = None):
    p, txt = _md_slice(start_h, end_h)
    SRC[key] = Source(
        id=f"src.{re.sub(r'[^a-z0-9.]+', '-', key.lower()).strip('-')}",
        label=(label or f"Section {key}")[:100],
        key=key,
        kind=kind,
        document=MANUAL,
        page=p if page_override is None else page_override,
        quote=txt if quote_override is None else quote_override,
        coverage=coverage,
    )
    return SRC[key], txt


_, _sec1_txt = add_sec_src("1", "# 1 Summary", "# 2 The Arena", label="Section 1 Summary")
# READING: Section 2.1 is an introductory visual overview; 5.3.4/Table 5-1/5.4.4/5.6 describe tournament
# seeding, tiebreakers, elimination scoring, and Championship format (event/tournament procedures).
_, _sec21_txt = add_sec_src("2.1", "## 2.1 Overview", "## 2.2 The ARENA", coverage=Coverage.OUT_NOT_A_RULE, label="Section 2.1 Overview")
_, _sec221_txt = add_sec_src("2.2.1", "### 2.2.1 The FIELD", "### 2.2.2 FIELD Markings", label="Section 2.2.1 The FIELD")
_, _sec222_txt = add_sec_src("2.2.2", "### 2.2.2 FIELD Markings", "### 2.2.3 The GOALS", label="Section 2.2.2 FIELD Markings")
_, _sec223_txt = add_sec_src("2.2.3", "### 2.2.3 The GOALS", "### 2.2.4 The VISION TARGETS", label="Section 2.2.3 The GOALS")
_, _sec224_txt = add_sec_src("2.2.4", "### 2.2.4 The VISION TARGETS", "### 2.2.5 The TRUSS", label="Section 2.2.4 The VISION TARGETS")
_, _sec225_txt = add_sec_src("2.2.5", "### 2.2.5 The TRUSS", "### 2.2.6 The ALLIANCE STATIONS", label="Section 2.2.5 The TRUSS")
_, _sec226_txt = add_sec_src("2.2.6", "### 2.2.6 The ALLIANCE STATIONS", "### 2.2.7 The HUMAN PLAYER AREAS", label="Section 2.2.6 The ALLIANCE STATIONS")
_, _sec227_txt = add_sec_src("2.2.7", "### 2.2.7 The HUMAN PLAYER AREAS", "### 2.2.8 The PLAYER STATIONS", label="Section 2.2.7 The HUMAN PLAYER AREAS")
_, _sec228_txt = add_sec_src("2.2.8", "### 2.2.8 The PLAYER STATIONS", "### 2.2.9 The BALLS", label="Section 2.2.8 The PLAYER STATIONS")
_, _sec229_txt = add_sec_src("2.2.9", "### 2.2.9 The BALLS", "## 2.3 Revision History", label="Section 2.2.9 The BALLS")
_, _sec311_txt = add_sec_src("3.1.1", "### 3.1.1 MATCH Timing", "### 3.1.2 MATCH Logistics", label="Section 3.1.1 MATCH Timing")
_, _sec312_txt = add_sec_src("3.1.2", "### 3.1.2 MATCH Logistics", "### 3.1.3 Penalty Assignment", label="Section 3.1.2 MATCH Logistics")
_, _sec313_txt = add_sec_src("3.1.3", "### 3.1.3 Penalty Assignment", "### 3.1.4 Scoring", label="Section 3.1.3 Penalty Assignment")
_, _sec314_txt = add_sec_src("3.1.4", "### 3.1.4 Scoring", "## 3.2 Game Rules", label="Section 3.1.4 Scoring")
_, _sec4_txt = add_sec_src("4", "# 4 The Robot", "## 4.1 General ROBOT Design", label="Section 4 The Robot")
_, _sec533_txt = add_sec_src("5.3.3", "### 5.3.3 Qualification Score (QS)", "### 5.3.4 Qualification Seeding", label="Section 5.3.3 Qualification Score")
_, _sec534_txt = add_sec_src("5.3.4", "### 5.3.4 Qualification Seeding", "## 5.4 Elimination MATCHES", coverage=Coverage.OUT_EVENT, label="Section 5.3.4 Qualification Seeding")
_, _sec544_txt = add_sec_src("5.4.4", "### 5.4.4 Elimination Scoring", "### 5.4.5 Pit Crews", coverage=Coverage.OUT_EVENT, label="Section 5.4.4 Elimination Scoring")
_, _sec554_txt = add_sec_src("5.5.4", "### 5.5.4 YELLOW and RED CARDS", "### 5.5.5 ARENA Reset Rules", label="Section 5.5.4 YELLOW and RED CARDS")
_, _sec56_txt = add_sec_src("5.6", "## 5.6 Championship Additions and Exceptions", "### 5.6.1 Four ROBOT ALLIANCES", coverage=Coverage.OUT_EVENT, label="Section 5.6 Championship Additions")
_, _sec61_txt = add_sec_src("6.1", "## 6.1 Glossary", "## 6.2 Revision History", kind=SourceKind.GLOSSARY, label="Section 6.1 Glossary")
_, _g261_txt = add_sec_src("G26-1", "#### 3.2.5.10 G26-1", "### 3.2.6 ROBOT-ROBOT Interaction", kind=SourceKind.NUMBERED_RULE, label="rule G26-1")

# Table sources (using find_table so quotes match manual.md exactly)
T_3_1 = find_table(MANUAL_MD, "Table 3-1")
T_3_2 = find_table(MANUAL_MD, "Table 3-2")
T_4_1A = find_table(MANUAL_MD, "Table 4-1")
T_4_1B = find_table(MANUAL_MD, "217-3371")
T_4_2 = find_table(MANUAL_MD, "Table 4-2")
T_4_3B = find_table(MANUAL_MD, "Between the PD Board and the Analog")
T_4_4 = find_table(MANUAL_MD, "Table 4-4")
T_5_1 = find_table(MANUAL_MD, "Table 5-1")

SRC["Table 3-1"] = Source(
    id="src.table-3-1", label="Table 3-1: Penalty Point Values", key="Table 3-1",
    kind=SourceKind.TABLE, document=MANUAL, page=T_3_1["page"],
    quote=" ".join(r["quote"] for r in T_3_1["rows"]), coverage=Coverage.COVERED,
)
SRC["Table 3-2"] = Source(
    id="src.table-3-2", label="Table 3-2: Cummulative Point Values", key="Table 3-2",
    kind=SourceKind.TABLE, document=MANUAL, page=T_3_2["page"],
    quote=" ".join(r["quote"] for r in T_3_2["rows"]), coverage=Coverage.COVERED,
)
SRC["Table 4-1"] = Source(
    id="src.table-4-1", label="Table 4-1: Legal Motors", key="Table 4-1",
    kind=SourceKind.TABLE, document=MANUAL, page=T_4_1A["page"],
    quote=" ".join(r["quote"] for r in T_4_1A["rows"] + T_4_1B["rows"]), coverage=Coverage.COVERED,
)
SRC["Table 4-2"] = Source(
    id="src.table-4-2", label="Table 4-2: Branch Circuit Protection", key="Table 4-2",
    kind=SourceKind.TABLE, document=MANUAL, page=T_4_2["page"],
    quote=" ".join(r["quote"] for r in T_4_2["rows"]), coverage=Coverage.COVERED,
)
SRC["Table 4-3"] = Source(
    id="src.table-4-3", label="Table 4-3: Legal Wire Size", key="Table 4-3",
    kind=SourceKind.TABLE, document=MANUAL, page=T_4_3B["page"],
    quote=" ".join(r["quote"] for r in T_4_3B["rows"]), coverage=Coverage.COVERED,
)
SRC["Table 4-4"] = Source(
    id="src.table-4-4", label="Table 4-4: Legal Power Regulating Device Use", key="Table 4-4",
    kind=SourceKind.TABLE, document=MANUAL, page=T_4_4["page"],
    quote=" ".join(r["quote"] for r in T_4_4["rows"]), coverage=Coverage.COVERED,
)
SRC["Table 5-1"] = Source(
    id="src.table-5-1", label="Table 5-1: Qualification MATCH Ranking Criteria", key="Table 5-1",
    kind=SourceKind.TABLE, document=MANUAL, page=T_5_1["page"],
    quote=" ".join(r["quote"] for r in T_5_1["rows"]), coverage=Coverage.OUT_EVENT,
)

# OUT_EVENT statements
for _ok, _reason in OUT_EVENT_RULES.items():
    S(f"st.{_ok.lower()}-1", _ok, _snippet(QUOTES[_ok]["text"], QUOTES[_ok]["text"][:40], 180),
      "IS", f"src.{_ok.lower()}", _reason, scope="OUT_EVENT", consequence={"kind": "NONE", "words": ""})

# =====================================================================================================================
# Pass 4. Clock, Periods, Penalties
# =====================================================================================================================
# READING: Game.name = "AERIAL ASSIST" (Section 1 p.2: "AERIAL ASSIST is played by two competing Alliances of three Robots each").
# READING: Game.year = 2014 (Section 4 p.45: "the 2014 FRC Game Manual").
# READING: Game.momentary_under = 3 s, Game.continuous_over = 10 s: the 2014 manual does not print numeric definitions
# for "momentary" or "continuous"; these defaults allow Duration-based rules to load cleanly.
# READING: Game.evidence_cutoff = Blank.NOT_STATED (no issue date printed on cover/headers; sha256 identifies copy).
GAME = Game(
    id="game.aerial-assist",
    label="AERIAL ASSIST",
    sources=(SRC["1"], SRC["3.1.1"], SRC["4"]),
    alliances=C(2),
    robots_per_alliance=C(3),
    teams_per_alliance=C(3),
    match_end=I(150),
    momentary_under=D(3),
    continuous_over=D(10),
    evidence_cutoff=NS,
    year=2014,
    name="AERIAL ASSIST",
)

AUTO = Period(
    id="period.auto", label="AUTO", sources=(SRC["3.1.1"],),
    kind=PeriodKind.PHASE, start=I(0), end=I(10), control=Control.AUTONOMOUS,
)
TELEOP = Period(
    id="period.teleop", label="TELEOP", sources=(SRC["3.1.1"],),
    kind=PeriodKind.PHASE, start=I(10), end=I(150), control=Control.DRIVER_OPERATED,
)
# Final score assessment grace (5 s after timer displays 0, or when all elements come to rest)
FINAL_ASSESS = Period(
    id="period.final-assess", label="final score assessment", sources=(SRC["3.1.4"],),
    kind=PeriodKind.WINDOW, start=I(150), end=I(155), control=NA,
)

PEN_FOUL = Penalty(
    id="pen.foul", label="FOUL", sources=(SRC["3.1.3"], SRC["Table 3-1"]),
    term="FOUL", points_to_opponent=P(20), effect=PenaltyEffect.POINTS_TO_OPPONENT,
)
PEN_TECH = Penalty(
    id="pen.tech-foul", label="TECHNICAL FOUL", sources=(SRC["3.1.3"], SRC["Table 3-1"]),
    term="TECHNICAL FOUL", points_to_opponent=P(50), effect=PenaltyEffect.POINTS_TO_OPPONENT,
)
PEN_YELLOW = Penalty(
    id="pen.yellow-card", label="YELLOW CARD", sources=(SRC["5.5.4"],),
    term="YELLOW CARD", points_to_opponent=P(0), effect=PenaltyEffect.WARNING,
)
PEN_RED = Penalty(
    id="pen.red-card", label="RED CARD", sources=(SRC["5.5.4"],),
    term="RED CARD", points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED,
)
PEN_DISABLED = Penalty(
    id="pen.disabled", label="DISABLED", sources=(SRC["6.1"],),
    term="DISABLED", points_to_opponent=P(0), effect=PenaltyEffect.DISABLED,
)
PEN_MATCH_HELD = Penalty(
    id="pen.match-held", label="MATCH held", sources=(SRC["G4"],),
    term=NS, points_to_opponent=P(0), effect=PenaltyEffect.MATCH_HELD,
)

# READING: Section 5.5.4 states YELLOW CARDS carry into SUBSEQUENT matches ("a RED CARD in any subsequent MATCH in
# which they receive an additional YELLOW CARD"), not within a single match, so no within-match AddsUp row applies.
S("st.3.1.1-1", "3.1.1", "A MATCH is two (2) minutes and thirty (30) seconds long.", "IS", GAME,
  "define match length", measure="DURATION", number=num("150", "150", "s"), rows=[GAME])
S("st.3.1.1-2", "3.1.1", "The Autonomous (AUTO) Period is the first ten (10) seconds of the MATCH.", "IS", AUTO,
  "define AUTO period", measure="DURATION", number=num("10", "10", "s"), rows=[AUTO])
S("st.3.1.1-3", "3.1.1", "The Teleoperated Period (TELEOP) is the remaining two (2) minutes and twenty (20) seconds.",
  "IS", TELEOP, "define TELEOP period", measure="DURATION", number=num("140", "140", "s"), rows=[TELEOP])
S("st.3.1.3-1", "3.1.3", "Upon a rule violation, FOUL or TECHNICAL FOUL points will immediately be credited to the opposing ALLIANCE.",
  "IS", PEN_FOUL, "define penalty assignment", object=[PEN_TECH], rows=[PEN_FOUL, PEN_TECH])
S("st.table-3-1-1", "Table 3-1", T_3_1["rows"][0]["quote"], "IS", PEN_FOUL, "define FOUL points (20)",
  rows=[PEN_FOUL])
S("st.table-3-1-2", "Table 3-1", T_3_1["rows"][1]["quote"], "IS", PEN_TECH, "define TECHNICAL FOUL points (50)",
  rows=[PEN_TECH])
S("st.5.5.4-1", "5.5.4", "The Head Referee may assign a YELLOW or RED CARD as a result of egregious ROBOT or Team member behavior at the ARENA. A RED CARD results in DISQUALIFICATION.",
  "IS", PEN_YELLOW, "define YELLOW and RED CARD", object=[PEN_RED], rows=[PEN_YELLOW, PEN_RED])
S("st.5.5.4-2", "5.5.4", "The Team carries their YELLOW CARD into subsequent MATCHES. A Team is issued a RED CARD in any subsequent MATCH in which they receive an additional YELLOW CARD.",
  "IS", PEN_YELLOW, "carryover yellow cards across matches", scope="OUT_EVENT", consequence={"kind": "NONE", "words": ""})
S("st.1-1", "1", "AERIAL ASSIST is played by two competing Alliances of three Robots each on a flat 25’ x 54’ foot field",
  "IS", GAME, "define game overview", rows=[GAME])
S("st.4-1", "4", "This section of the 2014 FRC® Game Manual presents legislation relevant to the construction of a 2014",
  "IS", GAME, "introduce robot rules", scope="COVERED", rows=[GAME], consequence={"kind": "NONE", "words": ""})
S("st.6.1-1", "6.1", "DISABLED: a state in which a ROBOT has been commanded by the Driver Station to deactivate all outputs.",
  "IS", PEN_DISABLED, "define DISABLED", rows=[PEN_DISABLED])

# =====================================================================================================================
# Pass 5. Named things, zones, pieces, dimensions, supplies, routes, holders
# =====================================================================================================================
# Field and structures
FIELD = thing("thing.field", "FIELD", (SRC["2.2.1"], SRC["6.1"]), ThingKind.FIELD, term="FIELD")
CARPET = thing("thing.carpet", "carpet", (SRC["2.2.1"],), ThingKind.FIXED_STRUCTURE, part_of=(FIELD,), term=NS)
ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", (SRC["2.2.1"], SRC["6.1"]),
                      ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(1),
                      part_of=(FIELD,), term="ALLIANCE WALL")
GUARDRAIL = thing("thing.guardrail", "GUARDRAIL", (SRC["2.2.1"], SRC["6.1"]),
                  ThingKind.FIXED_STRUCTURE, copies=C(2), part_of=(FIELD,), term="GUARDRAIL")
HP_BARRIER = thing("thing.human-player-barrier", "HUMAN PLAYER BARRIER", (SRC["2.2.1"], SRC["6.1"]),
                   ThingKind.FIXED_STRUCTURE, copies=C(2), term="HUMAN PLAYER BARRIER")
TRUSS = thing("thing.truss", "TRUSS", (SRC["2.2.5"], SRC["6.1"]),
              ThingKind.FIXED_STRUCTURE, part_of=(FIELD,), term="TRUSS")
TRUSS_POLE = thing("thing.truss-pole", "TRUSS POLE", (SRC["2.2.5"], SRC["6.1"]),
                   ThingKind.FIXED_STRUCTURE, copies=C(2), part_of=(TRUSS,), term="TRUSS POLE")
HIGH_GOAL = thing("thing.high-goal", "HIGH GOAL", (SRC["2.2.3"], SRC["6.1"], FE_4),
                  ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(2),
                  part_of=(FIELD,), term="HIGH GOAL")
LOW_GOAL = thing("thing.low-goal", "LOW GOAL", (SRC["2.2.3"], SRC["6.1"], FE_4),
                 ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(2),
                 part_of=(FIELD,), term="LOW GOAL")
GOAL_GROUP = thing("thing.goal", "GOAL", (SRC["2.2.3"], SRC["6.1"]),
                   ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE, members=(HIGH_GOAL, LOW_GOAL), term="GOAL")
VISION_TARGET = thing("thing.vision-target", "VISION TARGET", (SRC["2.2.4"], SRC["6.1"], FE_4),
                      ThingKind.SENSING_TARGET, belongs=Belonging.EACH_ALLIANCE, copies=C(4), term="VISION TARGET")
PEDESTAL = thing("thing.pedestal", "PEDESTAL", (SRC["2.2.6"], SRC["6.1"]),
                 ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(1), term="PEDESTAL")
FIELD_ELEMENTS = thing("thing.field-elements", "FIELD elements", (SRC["2.2.1"], SRC["G10"], FE_2),
                       ThingKind.GROUPING, members=(CARPET, ALLIANCE_WALL, GUARDRAIL, TRUSS, HIGH_GOAL, LOW_GOAL),
                       term=NS)

# Zones
ZONE_FIELD = zone("zone.field", "FIELD", (SRC["2.2.1"],), form=ZoneForm.VOLUME, belongs=Belonging.SHARED, term="FIELD")
ZONE_BLUE = zone("zone.blue", "Blue ZONE", (SRC["2.2.2"], FE_5), form=ZoneForm.PLANE, belongs=Belonging.SHARED, term="blue ZONE")
ZONE_WHITE = zone("zone.white", "white ZONE", (SRC["2.2.2"], FE_5), form=ZoneForm.PLANE, belongs=Belonging.SHARED, term="white ZONE")
ZONE_RED = zone("zone.red", "Red ZONE", (SRC["2.2.2"], FE_5), form=ZoneForm.PLANE, belongs=Belonging.SHARED, term="red ZONE")
# READING: Each alliance's own ZONE (red for Red, blue for Blue) and own GOALIE ZONE.
ZONE_OWN = zone("zone.alliance-zone", "ZONE", (SRC["2.2.2"], SRC["6.1"]), form=ZoneForm.PLANE,
                belongs=Belonging.EACH_ALLIANCE, term="ZONE")
ZONE_GOALIE = zone("zone.goalie-zone", "GOALIE ZONE", (SRC["2.2.2"], SRC["6.1"], FE_5), form=ZoneForm.PLANE,
                   belongs=Belonging.EACH_ALLIANCE, term="GOALIE ZONE")
ZONE_SAFETY = zone("zone.safety-zone", "SAFETY ZONE", (SRC["2.2.1"], SRC["6.1"]), form=ZoneForm.VOLUME,
                   belongs=Belonging.SHARED, copies=C(2), term="SAFETY ZONE")
ZONE_ALLIANCE_STATION = zone("zone.alliance-station", "ALLIANCE STATION", (SRC["2.2.6"], SRC["6.1"]),
                             form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, term="ALLIANCE STATION")
ZONE_HP_AREA = zone("zone.human-player-area", "HUMAN PLAYER AREA", (SRC["2.2.7"], SRC["6.1"], FE_5),
                    form=ZoneForm.PLANE, belongs=Belonging.EACH_ALLIANCE, copies=C(2), term="HUMAN PLAYER AREA")
ZONE_PLAYER_STATION = zone("zone.player-station", "PLAYER STATION", (SRC["2.2.8"], SRC["6.1"]),
                           form=ZoneForm.PLANE, belongs=Belonging.EACH_TEAM, copies=C(1),
                           part_of=(ZONE_ALLIANCE_STATION,), term="PLAYER STATION")
ZONE_STARTING_LINE = zone("zone.starting-line", "STARTING LINE", (SRC["2.2.6"], SRC["6.1"]),
                          form=ZoneForm.PLANE, belongs=Belonging.EACH_ALLIANCE, term="STARTING LINE")
ZONE_TRUSS_PLANE = zone("zone.truss-scoring-plane", "TRUSS scoring plane", (SRC["3.1.4"],),
                        form=ZoneForm.PLANE, belongs=Belonging.SHARED, term="TRUSS Scoring Plane")
ZONE_LOW_GOAL_OPENING = zone("zone.low-goal-opening", "LOW GOAL opening", (SRC["2.2.3"], SRC["G26-1"]),
                             form=ZoneForm.PLANE, belongs=Belonging.EACH_ALLIANCE, copies=C(2), term=NS)
ZONE_HIGH_GOAL_OPENING = zone("zone.high-goal-opening", "HIGH GOAL opening", (SRC["2.2.3"], SRC["3.1.4"]),
                              form=ZoneForm.PLANE, belongs=Belonging.EACH_ALLIANCE, copies=C(2), term="HIGH GOAL Openings")
ZONE_BEYOND_GUARDRAIL = zone("zone.outside-field", "outside the FIELD", (SRC["G21"],),
                             form=ZoneForm.VOLUME, belongs=Belonging.SHARED, term=NS)
ZONE_HP_GAP = zone("zone.hp-barrier-gap", "space between HUMAN PLAYER BARRIER and GUARDRAIL", (SRC["G40"],),
                   form=ZoneForm.VOLUME, belongs=Belonging.SHARED, term=NS)
ZONE_WHITE_OWN_HALF = zone("zone.white-own-half", "white ZONE between TRUSS and own GOALS", (SRC["G4"],),
                           form=ZoneForm.PLANE, belongs=Belonging.EACH_ALLIANCE, term=NS)
ZONE_OWN_END = zone("zone.own-end", "DRIVERS' end of the FIELD", (SRC["G36"],),
                    form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, term=NS)
ZONE_PRE_TRUSS_STAGING = zone("zone.ball-staging-line", "between TRUSS and ZONE LINE", (SRC["G5"],),
                              form=ZoneForm.PLANE, belongs=Belonging.EACH_ALLIANCE, term=NS)

# People
COACH = thing("thing.coach", "COACH", (SRC["6.1"], SRC["G9"]), ThingKind.PERSON,
              belongs=Belonging.EACH_TEAM, copies=C(1), term="COACH")
DRIVER = thing("thing.driver", "DRIVER", (SRC["6.1"], SRC["G9"]), ThingKind.PERSON,
               belongs=Belonging.EACH_TEAM, copies=C(2), term="DRIVER")
HUMAN_PLAYER = thing("thing.human-player", "HUMAN PLAYER", (SRC["6.1"], SRC["G9"]), ThingKind.PERSON,
                     belongs=Belonging.EACH_TEAM, copies=C(1), term="HUMAN PLAYER")
TEAM_MEMBER = thing("thing.team-member", "TEAM", (SRC["6.1"], SRC["G9"]), ThingKind.GROUPING,
                    belongs=Belonging.EACH_TEAM, members=(COACH, DRIVER, HUMAN_PLAYER), term="TEAM")
ALLIANCE_MEMBERS = thing("thing.alliance-team-members", "ALLIANCE TEAM members", (SRC["6.1"], SRC["G39"]),
                         ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE,
                         members=(COACH, DRIVER, HUMAN_PLAYER), term=NS)

# Game piece: BALL
BALL = Piece(id="piece.ball", label="BALL", sources=(SRC["2.2.9"], SRC["6.1"]),
             term="BALL", shape=Shape.BALL, firmness=Firmness.INFLATED, belongs=Belonging.EACH_ALLIANCE)

# Dimensions of Field and Ball
DIM_FIELD_WIDTH = dim("dim.field-width", "FIELD width", (SRC["2.2.1"],), FIELD, Measure.WIDTH,
                      band(L(Fraction(24 * 12 + 8, 1), "in")))
DIM_FIELD_DEPTH = dim("dim.field-depth", "FIELD length", (SRC["2.2.1"], FE_3), FIELD, Measure.DEPTH,
                      band(L(54, "ft")))
DIM_TRUSS_BOTTOM = dim("dim.truss-bottom", "TRUSS bottom height", (SRC["2.2.5"], FE_4), TRUSS, Measure.BOTTOM_ABOVE,
                       band(L(Fraction(5 * 12 + 2, 1), "in")), reference=Datum.FIELD_CARPET)
DIM_TRUSS_TOP = dim("dim.truss-top", "TRUSS top height", (SRC["2.2.5"], FE_4), TRUSS, Measure.TOP_ABOVE,
                    band(L(Fraction(6 * 12 + 2, 1), "in")), reference=Datum.FIELD_CARPET)
DIM_BALL_DIA = dim("dim.ball-diameter", "BALL diameter", (SRC["2.2.9"],), BALL, Measure.DIAMETER,
                   band(L(2, "ft"), exact=Exactness.APPROXIMATE))
# READING: Section 2.2.9 states diameter ("approximately 2 ft.") and material, but no mass for the BALL.
NS_BALL_MASS = NotStated(
    id="ns.ball-mass", label="BALL mass not stated",
    role=NA, measure=Measure.MASS, stage=NA, piece=BALL,
    reason="Section 2.2.9 gives the BALL's approximate diameter and cover material, but states no mass.",
    sources=(SRC["2.2.9"],),
)

# Supplies: each alliance may start with up to 3 BALLS (G5/3.1.2); pedestal re-enters 1 BALL per cycle.
SUPPLY_BALL_START = Supply(
    id="sup.ball-start", label="starting BALLS per alliance", sources=(SRC["3.1.2"], SRC["G5"]),
    piece=BALL, at=ZONE_FIELD, whose=Belonging.EACH_ALLIANCE, least=C(0), most=C(3), chosen=Choice.TEAMS_CHOOSE, share_of=(),
)
ROUTE_INBOUND_SIDE = Route(
    id="route.inbound-guardrail", label="inbounding BALL over GUARDRAIL", sources=(SRC["G37"],),
    pieces=(BALL,), from_place=own(ZONE_HP_AREA), to_place=ZONE_FIELD, through=(GUARDRAIL,),
    moved_by=HUMAN_PLAYER, during=(AUTO, TELEOP), takes=NS,
)

# Robot and core role-bearing parts
ROBOT = thing("thing.robot", "ROBOT", (SRC["R1"], SRC["6.1"]), ThingKind.ROBOT,
              belongs=Belonging.EACH_ROBOT, copies=C(1), term="ROBOT")
FRAME_PERIMETER = thing("thing.frame-perimeter", "FRAME PERIMETER", (SRC["R2"], SRC["6.1"]),
                        ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,),
                        roles=(PartRole.PERIMETER,), term="FRAME PERIMETER")
BUMPERS = thing("thing.bumpers", "BUMPERS", (SRC["R19"], SRC["R20"], SRC["6.1"]),
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,),
                roles=(PartRole.BUMPERS,), term="BUMPER")
BUMPER_HARD = thing("thing.bumper-hard-parts", "hard BUMPER parts", (SRC["R21"],),
                    ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(BUMPERS,), term=NS)
BUMPER_BACKING = thing("thing.bumper-backing", "BUMPER plywood backing", (SRC["R21"],),
                       ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(BUMPERS,), term=NS)
BUMPER_CUSHION = thing("thing.bumper-cushion", "BUMPER pool noodles", (SRC["R21"],),
                       ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(BUMPERS,), term=NS)
BUMPER_NUMBERS = thing("thing.bumper-numbers", "BUMPER team numbers", (SRC["R28"],),
                       ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(BUMPERS,), term=NS)
BUMPER_COVER = thing("thing.bumper-cover", "BUMPER cloth cover", (SRC["R21"], SRC["R27"]),
                     ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(BUMPERS,), term=NS)
BATTERY = thing("thing.battery", "ROBOT battery", (SRC["R5"], SRC["R31"]),
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,),
                roles=(PartRole.BATTERY,), term=NS)
BATTERY_CONNECTOR = thing("thing.battery-connector", "Anderson SB50 connector", (SRC["R5"], SRC["R35"]),
                          ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(BATTERY,),
                          roles=(PartRole.BATTERY_CONNECTOR,), term=NS)
OP_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", (SRC["R91"], SRC["R94"], SRC["6.1"]),
                   ThingKind.TEAM_EQUIPMENT, belongs=Belonging.EACH_TEAM, copies=C(1),
                   roles=(PartRole.OPERATOR_CONSOLE,), term="OPERATOR CONSOLE")
PD_BOARD = thing("thing.pd-board", "Power Distribution Board", (SRC["R35"], SRC["R36"]),
                 ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
MAIN_BREAKER = thing("thing.main-breaker", "120A circuit breaker", (SRC["R35"], SRC["R38"]),
                     ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
BRANCH_BREAKER = thing("thing.branch-breaker", "PD Board circuit breaker", (SRC["R45"], SRC["R46"]),
                       ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(PD_BOARD,), term=NS)
WAGO_CONN = thing("thing.wago-connector", "WAGO connector", (SRC["R36"], SRC["R44"]),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(PD_BOARD,), term=NS)
CRIO = thing("thing.crio", "cRIO", (SRC["R54"], SRC["R70"]),
             ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
WIRELESS_BRIDGE = thing("thing.wireless-bridge", "DAP-1522 Wireless Bridge", (SRC["R55"], SRC["R62"]),
                        ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
RSL = thing("thing.rsl", "ROBOT Signal Light", (SRC["R63"],),
            ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
DSC = thing("thing.digital-sidecar", "Digital Sidecar", (SRC["R46"], SRC["R65"], SRC["R66"]),
            ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
ANALOG_BREAKOUT = thing("thing.analog-breakout", "Analog Breakout Board", (SRC["R46"], SRC["R70"]),
                        ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
SOLENOID_BREAKOUT = thing("thing.solenoid-breakout", "Solenoid Breakout Board", (SRC["R42"], SRC["R69"]),
                          ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
CUSTOM_CIRCUIT = thing("thing.custom-circuit", "CUSTOM CIRCUIT", (SRC["R40"], SRC["6.1"]),
                       ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term="CUSTOM CIRCUIT")
TRACTION_DEVICE = thing("thing.traction-device", "traction device", (SRC["R6"],),
                        ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
ROBOT_PART_GENERIC = thing("thing.robot-part", "ROBOT part", (SRC["R8"], SRC["R19"]),
                           ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
WIRING = thing("thing.wiring", "wiring", (SRC["R37"], SRC["R47"], SRC["R49"]),
               ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, WAGO_CONN), term=NS)
ACTUATOR_ITEM = thing("thing.actuator", "motor or actuator", (SRC["R29"], SRC["R30"]),
                      ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
PWR_REG = thing("thing.power-regulator", "power regulating device", (SRC["R50"], SRC["R51"]),
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, BRANCH_BREAKER), term=NS)
MC_JAG = thing("thing.mc-jaguar", "Jaguar motor controller", (SRC["R50"], SRC["R67"]),
               ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PWR_REG), term=NS)
MC_VIC = thing("thing.mc-victor-talon", "Victor or Talon motor controller", (SRC["R50"],),
               ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PWR_REG), term=NS)
MC_VEX29 = thing("thing.mc-vex29", "VEX Motor Controller 29", (SRC["R50"],),
                 ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PWR_REG), term=NS)
RELAY_SPIKE = thing("thing.relay-spike", "Spike H-Bridge Relay", (SRC["R50"],),
                    ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PWR_REG), term=NS)
NI_9472 = thing("thing.ni-9472", "NI 9472 w/Solenoid Breakout", (SRC["R50"],),
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PWR_REG), term=NS)
CONTROL_DEVICES = thing("thing.control-device", "control system device", (SRC["R64"],),
                        ThingKind.GROUPING, belongs=Belonging.EACH_ROBOT,
                        members=(CRIO, PD_BOARD, DSC, ANALOG_BREAKOUT, SOLENOID_BREAKOUT, RSL,
                                 MAIN_BREAKER, PWR_REG, WIRELESS_BRIDGE, BATTERY),
                        term=NS)
PNEUMATIC_ITEM = thing("thing.pneumatic-item", "pneumatic component", (SRC["R74"], SRC["R75"], SRC["R77"]),
                       ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
COMPRESSOR = thing("thing.compressor", "compressor", (SRC["R78"], SRC["R79"], SRC["R80"]),
                   ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEUMATIC_ITEM), term=NS)
REGULATOR = thing("thing.pressure-regulator", "working pressure regulator", (SRC["R78"], SRC["R82"]),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEUMATIC_ITEM), term=NS)
RELIEF_VALVE = thing("thing.relief-valve", "pressure relief valve", (SRC["R78"], SRC["R87"]),
                     ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEUMATIC_ITEM), term=NS)
PRESSURE_SWITCH = thing("thing.pressure-switch", "pressure switch", (SRC["R78"], SRC["R88"]),
                        ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEUMATIC_ITEM), term=NS)
VENT_PLUG = thing("thing.vent-plug", "pressure vent plug", (SRC["R78"], SRC["R89"]),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEUMATIC_ITEM), term=NS)
GAUGE_STORED = thing("thing.gauge-stored", "stored pressure gauge", (SRC["R78"], SRC["R84"]),
                     ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEUMATIC_ITEM), term=NS)
GAUGE_WORKING = thing("thing.gauge-working", "working pressure gauge", (SRC["R78"], SRC["R84"]),
                      ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEUMATIC_ITEM), term=NS)
SOLENOID_VALVE = thing("thing.solenoid-valve", "pneumatic solenoid valve", (SRC["R77"],),
                       ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEUMATIC_ITEM), term=NS)
ELEC_SOLENOID = thing("thing.electric-solenoid", "electric solenoid", (SRC["R29"], SRC["R51"]),
                      ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, ACTUATOR_ITEM), term=NS)
SERVO = thing("thing.servo", "servo", (SRC["R29"], SRC["R52"]),
              ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, ACTUATOR_ITEM), term=NS)
PNEUMATIC_TUBING = thing("thing.pneumatic-tubing", "pneumatic tubing", (SRC["R77"],),
                         ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEUMATIC_ITEM), term=NS)
STATION_EQUIP = thing("thing.station-equipment", "ALLIANCE STATION equipment", (SRC["T22"],),
                      ThingKind.TEAM_EQUIPMENT, belongs=Belonging.EACH_TEAM, term=NS)
# R3-C covers MATCH_START height; no NotStated row needed.
# Note: R3-C also covers MATCH_START if we put when=(INSPECT, MSTART, WMATCH)! Let's check with `check`.
# Actually let's keep `ns.starting-height` only if `check` asks for it; better yet, set R3-C `when=(INSPECT, MSTART)`
# and G22 `when=(WMATCH,)`, then NO NotStated needed for height!

# Pass 5 statements
S("st.2.2.1-1", "2.2.1", "The FIELD for AERIAL ASSIST is a 24 ft. 8 in. x 54 ft. carpeted area, bounded by and including the GUARDRAILS, ALLIANCE WALLS, and rear faces of the LOW GOALS.",
  "IS", FIELD, "define field size and borders", measure="WIDTH", number=num("296", "296", "in"),
  rows=[FIELD, CARPET, ALLIANCE_WALL, GUARDRAIL, ZONE_FIELD, DIM_FIELD_WIDTH, DIM_FIELD_DEPTH, FIELD_ELEMENTS])
S("st.2.2.1-2", "2.2.1", "The HUMAN PLAYER BARRIER extends 1 ft. 8 in. wider than the GUARDRAIL and creates a barricade between HUMAN PLAYERS and ROBOTS. The SAFETY ZONE is a 2 in. wide, infinitely tall region located 8 in. from the FIELD-side plane of the GUARDRAILS",
  "IS", ZONE_SAFETY, "define HP barrier and safety zone", rows=[HP_BARRIER, ZONE_SAFETY])
S("st.2.2.2-1", "2.2.2", "The FIELD is segmented in to three ZONES of equal length and width; Blue, White, and Red.",
  "IS", ZONE_OWN, "define zones and goalie zone", object=[ZONE_BLUE, ZONE_WHITE, ZONE_RED, ZONE_GOALIE],
  rows=[ZONE_BLUE, ZONE_WHITE, ZONE_RED, ZONE_OWN, ZONE_GOALIE])
S("st.2.2.3-1", "2.2.3", "Each ALLIANCE has two (2) HIGH GOALS located above their opponent’s ALLIANCE WALL.",
  "IS", HIGH_GOAL, "define high and low goals", object=[LOW_GOAL, GOAL_GROUP],
  rows=[HIGH_GOAL, LOW_GOAL, GOAL_GROUP, ZONE_LOW_GOAL_OPENING, ZONE_HIGH_GOAL_OPENING])
S("st.2.2.4-1", "2.2.4", "There are four (4) VISION TARGETS on each end of the FIELD: two (2) dynamic VISION TARGETS and two (2) static VISION TARGETS.",
  "IS", VISION_TARGET, "define vision targets", rows=[VISION_TARGET])
S("st.2.2.5-1", "2.2.5", "The bottom of the TRUSS is located 5 ft. 2 in. off the playing surface of the FIELD. The top surface of the TRUSS is located 6 ft. 2 in. off the playing surface of the FIELD.",
  "IS", TRUSS, "define truss and truss poles", rows=[TRUSS, TRUSS_POLE, DIM_TRUSS_BOTTOM, DIM_TRUSS_TOP])
S("st.2.2.6-1", "2.2.6", "The Red and Blue ALLIANCE STATIONS are located at either end of the FIELD, behind the ALLIANCE WALLS.",
  "IS", ZONE_ALLIANCE_STATION, "define alliance station, starting line, pedestal",
  rows=[ZONE_ALLIANCE_STATION, ZONE_STARTING_LINE, PEDESTAL])
S("st.2.2.7-1", "2.2.7", "There are two (2) rectangular HUMAN PLAYER AREAS per ALLIANCE; each rectangle is 12 ft. 10 in. x 2 ft. 6 in.",
  "IS", ZONE_HP_AREA, "define human player areas", rows=[ZONE_HP_AREA])
S("st.2.2.8-1", "2.2.8", "Attached to the ALLIANCE WALL in each PLAYER STATION is an aluminum shelf to support the OPERATOR CONSOLE for the Team in that PLAYER STATION.",
  "IS", ZONE_PLAYER_STATION, "define player stations", rows=[ZONE_PLAYER_STATION])
S("st.2.2.9-1", "2.2.9", "The BALLS are approximately 2 ft. diameter exercise BALLs with 6-panel 400D nylon red or blue covers.",
  "IS", BALL, "define ball piece and diameter", measure="DIAMETER", number=num("2", "2", "ft"),
  rows=[BALL, DIM_BALL_DIA, NS_BALL_MASS])
S("st.2.1-1", "2.1", "The ARENA includes all elements of the game infrastructure that are required to play AERIAL ASSIST",
  "IS", "", "overview of arena", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})

# =====================================================================================================================
# Pass 6. States, scoring, awards, caps
# =====================================================================================================================
ACH_STARTED_GOALIE = ach(
    "ach.started-goalie-zone", "started in GOALIE ZONE", (SRC["G15"],), Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, decided_at=I(0),
             conditions=(in_zone(ROBOT, (own(ZONE_GOALIE),), ZoneTest.PARTLY_IN),)),
    term=NS,
)
ACH_STARTED_WHITE = ach(
    "ach.started-white-zone", "started in white ZONE", (SRC["G15"],), Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, decided_at=I(0),
             conditions=(in_zone(ROBOT, (ZONE_WHITE,), ZoneTest.PARTLY_IN),)),
    term=NS,
)
ACH_MOBILITY = ach(
    "ach.mobility", "Mobility", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, when=(AUTO,),
             conditions=(in_zone(ROBOT, (own(ZONE_OWN),), ZoneTest.ENTIRELY_IN),)),
    term="Mobility",
)
ACH_LOW_GOAL = ach(
    "ach.low-goal-scored", "LOW GOAL", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=OFF, involves=(own(BALL), own(LOW_GOAL)), when=(AUTO, TELEOP)),
    term="LOW GOAL",
)
ACH_HIGH_GOAL = ach(
    "ach.high-goal-scored", "HIGH GOAL", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=OFF, involves=(own(BALL), own(HIGH_GOAL)), when=(AUTO, TELEOP)),
    term="HIGH GOAL",
)
ACH_AUTO_GOAL = ach(
    "ach.auto-goal-bonus", "AUTO", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=OFF, involves=(own(BALL), own(GOAL_GROUP)), when=(AUTO,)),
    term="AUTO",
)
ACH_AUTO_HOT_GOAL = ach(
    "ach.auto-hot-goal-bonus", "AUTO & HOT", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=OFF, involves=(own(BALL), own(GOAL_GROUP)), when=(AUTO,)),
    term="AUTO & HOT",
)
ACH_TRUSS = ach(
    "ach.truss-score", "TRUSS", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=OFF, involves=(own(BALL), TRUSS), when=(TELEOP,)),
    term="TRUSS",
)
ACH_CATCH = ach(
    "ach.catch", "CATCH", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=OFF, involves=(own(BALL),), when=(TELEOP,)),
    term="CATCH",
)
ACH_ASSIST_1 = ach(
    "ach.assist-1", "1 ASSIST", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=OFF, involves=(own(BALL),), when=(TELEOP,)),
    term="1 ASSIST",
)
ACH_ASSIST_2 = ach(
    "ach.assist-2", "2 ASSISTS", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=OFF, involves=(own(BALL),), when=(TELEOP,)),
    term="2 ASSISTS",
)
ACH_ASSIST_3 = ach(
    "ach.assist-3", "3 ASSISTS", (SRC["3.1.4"], SRC["Table 3-2"]), Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=OFF, involves=(own(BALL),), when=(TELEOP,)),
    term="3 ASSISTS",
)
ACH_WIN = ach("ach.win", "Win", (SRC["5.3.3"],), Actor.ALLIANCE, Result.WIN, term=NS)
ACH_TIE = ach("ach.tie", "Tie", (SRC["5.3.3"],), Actor.ALLIANCE, Result.TIE, term=NS)

# Scoring awards
# READING: Table 3-2 blue box notes FIRST may alter each scoring value at the FIRST Championship by up to 10 pts;
# table values are entered unchanged (patterns may increase).
AW_LOW_GOAL = award("award.low-goal", "LOW GOAL", (SRC["3.1.4"], SRC["Table 3-2"]), ACH_LOW_GOAL, P(1),
                    during=(AUTO, TELEOP), assessed=CheckedAt(at=I(155), reached_by=NA, any_moment=True),
                    credit_event=CreditEvent.ENTERED, term="LOW GOAL")
AW_HIGH_GOAL = award("award.high-goal", "HIGH GOAL", (SRC["3.1.4"], SRC["Table 3-2"]), ACH_HIGH_GOAL, P(10),
                     during=(AUTO, TELEOP), assessed=CheckedAt(at=I(155), reached_by=NA, any_moment=True),
                     credit_event=CreditEvent.ENTERED, term="HIGH GOAL")
AW_AUTO_GOAL = award("award.auto-goal", "AUTO goal bonus", (SRC["3.1.4"], SRC["Table 3-2"]), ACH_AUTO_GOAL, P(5),
                     during=(AUTO,), assessed=CheckedAt(at=I(15), reached_by=NA, any_moment=True),
                     credit_event=CreditEvent.ENTERED, term="AUTO")
AW_AUTO_HOT = award("award.auto-hot-goal", "AUTO & HOT goal bonus", (SRC["3.1.4"], SRC["Table 3-2"]),
                    ACH_AUTO_HOT_GOAL, P(5), during=(AUTO,),
                    assessed=CheckedAt(at=I(15), reached_by=NA, any_moment=True),
                    credit_event=CreditEvent.ENTERED, term="AUTO & HOT")
AW_MOBILITY = award("award.mobility", "Mobility", (SRC["3.1.4"], SRC["Table 3-2"]), ACH_MOBILITY, P(5),
                    during=(AUTO,), assessed=CheckedAt(at=I(10), reached_by=NA, any_moment=True),
                    credit_event=CreditEvent.REACHED, term="Mobility")
AW_TRUSS = award("award.truss", "TRUSS", (SRC["3.1.4"], SRC["Table 3-2"]), ACH_TRUSS, P(10),
                 during=(TELEOP,), assessed=CheckedAt(at=I(155), reached_by=NA, any_moment=True),
                 credit_event=CreditEvent.ENTERED, term="TRUSS")
AW_CATCH = award("award.catch", "CATCH", (SRC["3.1.4"], SRC["Table 3-2"]), ACH_CATCH, P(10),
                 during=(TELEOP,), assessed=CheckedAt(at=I(155), reached_by=NA, any_moment=True),
                 credit_event=CreditEvent.ENTERED, term="CATCH")
AW_ASSIST_1 = award("award.assist-1", "1 ASSIST", (SRC["3.1.4"], SRC["Table 3-2"]), ACH_ASSIST_1, P(0),
                    during=(TELEOP,), assessed=CheckedAt(at=I(155), reached_by=NA, any_moment=True),
                    credit_event=CreditEvent.CHECKED, term="1 ASSIST")
AW_ASSIST_2 = award("award.assist-2", "2 ASSISTS", (SRC["3.1.4"], SRC["Table 3-2"]), ACH_ASSIST_2, P(10),
                    during=(TELEOP,), assessed=CheckedAt(at=I(155), reached_by=NA, any_moment=True),
                    credit_event=CreditEvent.CHECKED, term="2 ASSISTS")
AW_ASSIST_3 = award("award.assist-3", "3 ASSISTS", (SRC["3.1.4"], SRC["Table 3-2"]), ACH_ASSIST_3, P(30),
                    during=(TELEOP,), assessed=CheckedAt(at=I(155), reached_by=NA, any_moment=True),
                    credit_event=CreditEvent.CHECKED, term="3 ASSISTS")
AW_WIN_QP = award("award.win-qp", "Win Qualification Points", (SRC["5.3.3"],), ACH_WIN, RP(2),
                  during=(), assessed=CheckedAt(at=I(155), reached_by=NA), levels=QUAL, term="Win")
AW_TIE_QP = award("award.tie-qp", "Tie Qualification Points", (SRC["5.3.3"],), ACH_TIE, RP(1),
                  during=(), assessed=CheckedAt(at=I(155), reached_by=NA), levels=QUAL, term="Tie")
# Mobility cap: once per robot
CAP_MOBILITY = Cap(id="cap.mobility", label="Mobility once per robot", sources=(SRC["3.1.4"],),
                   over=(AW_MOBILITY,), per=CapScope.EACH_ROBOT, most=C(1))

# Pass 6 statements
S("st.3.1.2-1", "3.1.2", "Although an ALLIANCE may start a MATCH with up to three (3) BALLS, the PEDESTAL will only be illuminated when the last BALL that started the MATCH is SCORED, effectively reducing the number of BALLS in play per ALLIANCE to one (1).",
  "IS", SUPPLY_BALL_START, "define starting ball count", measure="COUNT", number=num("0", "3", "items"),
  rows=[SUPPLY_BALL_START])
S("st.3.1.4-1", "3.1.4", "Final scores will be assessed five (5) seconds after the ARENA timer displays zero (0) or when all elements come to rest, whichever event happens first.",
  "IS", FINAL_ASSESS, "define final score assessment window", measure="DURATION", number=num("5", "5", "s"),
  rows=[FINAL_ASSESS])
S("st.3.1.4-2", "3.1.4", "LOW GOAL 1", "EARNS", ACH_LOW_GOAL, "earn low goal base points (1)",
  rows=[ACH_LOW_GOAL, AW_LOW_GOAL], when=[AUTO, TELEOP])
S("st.3.1.4-3", "3.1.4", "HIGH GOAL 10", "EARNS", ACH_HIGH_GOAL, "earn high goal base points (10)",
  rows=[ACH_HIGH_GOAL, AW_HIGH_GOAL], when=[AUTO, TELEOP])
S("st.3.1.4-4", "3.1.4", "CATCH 10", "EARNS", ACH_CATCH, "earn catch points (10)",
  rows=[ACH_CATCH, AW_CATCH], when=[TELEOP])
S("st.3.1.4-5", "3.1.4", "TRUSS 10", "EARNS", ACH_TRUSS, "earn truss points (10)",
  rows=[ACH_TRUSS, AW_TRUSS], when=[TELEOP])
S("st.3.1.4-6", "3.1.4", "1 ASSIST +0", "EARNS", ACH_ASSIST_1, "earn 1-assist bonus (+0)",
  rows=[ACH_ASSIST_1, AW_ASSIST_1], when=[TELEOP])
S("st.3.1.4-7", "3.1.4", "2 ASSISTS +10", "EARNS", ACH_ASSIST_2, "earn 2-assist bonus (+10)",
  rows=[ACH_ASSIST_2, AW_ASSIST_2], when=[TELEOP])
S("st.3.1.4-8", "3.1.4", "3 ASSISTS +30", "EARNS", ACH_ASSIST_3, "earn 3-assist bonus (+30)",
  rows=[ACH_ASSIST_3, AW_ASSIST_3], when=[TELEOP])
S("st.3.1.4-9", "3.1.4", "All GOALS SCORED during AUTO will earn a five (5)-point bonus.", "EARNS", ACH_AUTO_GOAL,
  "earn AUTO goal bonus (+5)", rows=[ACH_AUTO_GOAL, AW_AUTO_GOAL], when=[AUTO])
S("st.3.1.4-10", "3.1.4", "If the BALL is SCORED in a HOT GOAL, the ALLIANCE earns an additional five (5)-point bonus.",
  "EARNS", ACH_AUTO_HOT_GOAL, "earn AUTO HOT goal bonus (+5)", rows=[ACH_AUTO_HOT_GOAL, AW_AUTO_HOT], when=[AUTO])
S("st.3.1.4-11", "3.1.4", "ALLIANCES earn an additional five (5)-point Mobility bonus for each ROBOT that fully crosses in to their ZONE",
  "EARNS", ACH_MOBILITY, "earn Mobility bonus (+5)", rows=[ACH_MOBILITY, AW_MOBILITY, CAP_MOBILITY], when=[AUTO])
S("st.3.1.4-12", "3.1.4", "A BALL is considered SCORED over the TRUSS if a ROBOT causes a BALL to pass though the infinitely tall plane that is bounded by the top of the TRUSS and the TRUSS POLES",
  "IS", ZONE_TRUSS_PLANE, "define truss scoring plane", rows=[ZONE_TRUSS_PLANE])
S("st.table-3-2-1", "Table 3-2", T_3_2["rows"][0]["quote"], "IS", ACH_LOW_GOAL, "cumulative scoring table header",
  rows=[AW_LOW_GOAL, AW_HIGH_GOAL, AW_AUTO_GOAL, AW_AUTO_HOT, AW_MOBILITY, AW_TRUSS, AW_CATCH,
        AW_ASSIST_1, AW_ASSIST_2, AW_ASSIST_3], scope="COVERED")
S("st.5.3.3-1", "5.3.3", "Each Team on the winning ALLIANCE receives two (2) Qualification Points.", "EARNS", ACH_WIN,
  "earn win QP (2)", rows=[ACH_WIN, AW_WIN_QP])
S("st.5.3.3-2", "5.3.3", "In the event of a tied score, all Teams receive one (1) Qualification Point.", "EARNS", ACH_TIE,
  "earn tie QP (1)", rows=[ACH_TIE, AW_TIE_QP])
S("st.5.3.4-1", "5.3.4", "The FMS ranks all Teams in decreasing order, using the following sorting criteria:",
  "IS", "", "qualification ranking criteria", scope="OUT_EVENT", consequence={"kind": "NONE", "words": ""})
S("st.table-5-1-1", "Table 5-1", T_5_1["rows"][0]["quote"], "IS", "", "ranking tiebreaker table",
  scope="OUT_EVENT", consequence={"kind": "NONE", "words": ""})
S("st.5.4.4-1", "5.4.4", "In the Elimination MATCHES, Teams do not earn Qualification Points; they earn a Win, Loss or Tie.",
  "IS", "", "elimination scoring", scope="OUT_EVENT", consequence={"kind": "NONE", "words": ""})
S("st.5.6-1", "5.6", "At the 2014 FIRST Championship, Teams are split into four (4) Divisions: Archimedes, Curie, Galileo, and Newton.",
  "IS", "", "championship format", scope="OUT_EVENT", consequence={"kind": "NONE", "words": ""})

# =====================================================================================================================
# Pass 7. Game Rules (G2-G42)
# =====================================================================================================================
# G2
REQ_G2 = req("req.g2", "climbing on any FIELD element", (SRC["G2"],), TEAM_MEMBER, Must.MUST_NOT,
             when=(ALWAYS,), conditions=(touches(TEAM_MEMBER, (FIELD_ELEMENTS,)),),
             consequences=(tier(sanc(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT)),))
S("st.g2-1", "G2", "Teams may not climb on any FIELD element.", "MUST_NOT", TEAM_MEMBER, "climb on field elements",
  object=[FIELD_ELEMENTS], demand=["JUDGED"], conditions=[{"kind": "CONTACT", "words": "FIELD element"}],
  consequence={"kind": "STATED", "words": "YELLOW CARD"}, when=["ALWAYS"], rows=[REQ_G2])

# G3
REQ_G3 = req("req.g3", "unsafe ROBOT operation or design", (SRC["G3"],), ROBOT, Must.MUST_NOT,
             when=(ALWAYS,),
             consequences=(tier(sanc(PEN_FOUL), sanc(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT)),))
S("st.g3-1", "G3", "ROBOTS whose operation or design is unsafe are not permitted.", "MUST_NOT", ROBOT,
  "be unsafe", demand=["JUDGED"], consequence={"kind": "STATED", "words": "FOUL & DISABLED"},
  when=["ALWAYS"], rows=[REQ_G3])

# G4 (Robot starting position - satisfies Need "where a robot starts"!)
REQ_G4 = req("req.g4", "starting position and configuration", (SRC["G4"],), ROBOT, Must.MUST,
             when=(MSTART,),
             demands=(in_zone(ROBOT, (own(ZONE_GOALIE), own(ZONE_WHITE_OWN_HALF)), ZoneTest.PARTLY_IN),
                      touches(ROBOT, (CARPET,), support=Support.ALL)),
             consequences=(tier(sanc(PEN_MATCH_HELD, whom=Whom.VIOLATING_ROBOT)),
                           tier(sanc(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT),
                                if_any=(Trigger.NOT_QUICK_FIX,), combine=REP)))
S("st.g4-1", "G4", "positioned such that the only contact between the ROBOT and the carpet is in their GOALIE ZONE, or positioned such that the only contact between the ROBOT and the carpet is in the white ZONE with the ROBOT between the TRUSS and their GOALS, and D. fully supported by the floor.",
  "MUST", ROBOT, "start in goalie zone or white zone supported by floor",
  object=[ZONE_GOALIE, ZONE_WHITE_OWN_HALF, CARPET], demand=["PLACE", "SUPPORT"],
  consequence={"kind": "STATED", "words": "MATCH held; DISABLED if not quick fix"},
  when=["MATCH_START"], rows=[REQ_G4, ZONE_WHITE_OWN_HALF, PEN_MATCH_HELD])

# G5
LIM_G5 = lim("limit.g5", "preloaded BALLs per ROBOT", (SRC["G5"],), own(BALL), Measure.COUNT,
             least=C(0), most=C(1), per=(Per.EACH_ROBOT,), when=(MSTART,), judged_by=OFF,
             consequences=(tier(sanc(PEN_TECH, times=Times.PER_ITEM_OVER_LIMIT)),))
S("st.g5-1", "G5", "For ROBOTS starting in the white ZONE, the TEAM may preload one (1) of their ALLIANCE’s BALLS such that the BALL is touching their ROBOT.",
  "MUST_NOT", BALL, "preload at most one ball per robot", measure="COUNT",
  number=num("0", "1", "items"), consequence={"kind": "STATED", "words": "TECHNICAL FOUL per BALL improperly staged"},
  when=["MATCH_START"], rows=[LIM_G5, ZONE_PRE_TRUSS_STAGING])

# G6
REQ_G6 = req("req.g6", "significant or repeated MATCH start delays", (SRC["G6"],), TEAM_MEMBER, Must.MUST_NOT,
             when=(MSTART,), consequences=(tier(sanc(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT)),))
S("st.g6-1", "G6", "TEAMS may not cause significant or repeated delays to the start of a MATCH.",
  "MUST_NOT", TEAM_MEMBER, "delay start of match", demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "ROBOT will be DISABLED."}, when=["MATCH_START"], rows=[REQ_G6])

# G7
REQ_G7 = req("req.g7", "leaving non-ROBOT items on FIELD", (SRC["G7"],), TEAM_MEMBER, Must.MUST_NOT,
             when=(MSTART, WMATCH), consequences=(tier(sanc(PEN_MATCH_HELD, whom=Whom.VIOLATING_ROBOT)),))
S("st.g7-1", "G7", "TEAMS may not leave items other than ROBOTS on the FIELD prior to or during the MATCH.",
  "MUST_NOT", TEAM_MEMBER, "leave items other than robots on field", demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "The MATCH will not start until the situation is corrected."},
  when=["MATCH_START", "WHOLE_MATCH"], rows=[REQ_G7])

# G8
REQ_G8_A = req("req.g8-a", "COACHES and DRIVERS in ALLIANCE STATION", (SRC["G8"],),
               COACH, Must.MUST, when=(MSTART,),
               demands=(in_zone(COACH, (own(ZONE_ALLIANCE_STATION),), ZoneTest.ENTIRELY_IN),),
               consequences=(tier(sanc(PEN_MATCH_HELD, whom=Whom.VIOLATING_ROBOT)),))
REQ_G8_B = req("req.g8-b", "HUMAN PLAYERS in designated area", (SRC["G8"],),
               HUMAN_PLAYER, Must.MUST, when=(MSTART,),
               demands=(in_zone(HUMAN_PLAYER, (own(ZONE_HP_AREA), own(ZONE_ALLIANCE_STATION)), ZoneTest.ENTIRELY_IN),),
               consequences=(tier(sanc(PEN_MATCH_HELD, whom=Whom.VIOLATING_ROBOT)),))
S("st.g8-a-1", "G8", "COACHES and DRIVERS must be in the ALLIANCE STATION and behind the STARTING LINE.",
  "MUST", COACH, "be in alliance station behind starting line", object=[ZONE_ALLIANCE_STATION, ZONE_STARTING_LINE],
  demand=["PLACE"], consequence={"kind": "STATED", "words": "MATCH will not start until the situation is corrected."},
  when=["MATCH_START"], rows=[REQ_G8_A])
S("st.g8-b-1", "G8", "HUMAN PLAYERS must be either in one of their HUMAN PLAYER AREAS or in the ALLIANCE STATION and behind the STARTING LINE.",
  "MUST", HUMAN_PLAYER, "be in human player area or alliance station", object=[ZONE_HP_AREA, ZONE_ALLIANCE_STATION],
  demand=["PLACE"], consequence={"kind": "STATED", "words": "MATCH will not start until the situation is corrected."},
  when=["MATCH_START"], rows=[REQ_G8_B])

# G9
LIM_G9_COACH = lim("limit.g9-coach", "COACHES per TEAM at ARENA", (SRC["G9"],), COACH, Measure.COUNT,
                   most=C(1), per=(Per.EACH_TEAM,), when=(MSTART,), judged_by=OFF,
                   consequences=(tier(sanc(PEN_MATCH_HELD, whom=Whom.VIOLATING_ROBOT)),))
LIM_G9_DRIVER = lim("limit.g9-driver", "DRIVERS per TEAM at ARENA", (SRC["G9"],), DRIVER, Measure.COUNT,
                    most=C(2), per=(Per.EACH_TEAM,), when=(MSTART,), judged_by=OFF,
                    consequences=(tier(sanc(PEN_MATCH_HELD, whom=Whom.VIOLATING_ROBOT)),))
LIM_G9_HP = lim("limit.g9-hp", "HUMAN PLAYERS per TEAM at ARENA", (SRC["G9"],), HUMAN_PLAYER, Measure.COUNT,
                most=C(1), per=(Per.EACH_TEAM,), when=(MSTART,), judged_by=OFF,
                consequences=(tier(sanc(PEN_MATCH_HELD, whom=Whom.VIOLATING_ROBOT)),))
S("st.g9-1", "G9", "TEAM members are limited to: A. 1 COACH, B. 2 DRIVERS, and C. 1 HUMAN PLAYER",
  "MUST", COACH, "limit coach count", measure="COUNT", number=num("0", "1", "items"),
  when=["MATCH_START"], consequence={"kind": "STATED", "words": "MATCH will not start until the situation is corrected."},
  rows=[LIM_G9_COACH])
S("st.g9-2", "G9", "B. 2 DRIVERS", "MUST", DRIVER, "limit driver count", measure="COUNT",
  number=num("0", "2", "items"), when=["MATCH_START"],
  consequence={"kind": "STATED", "words": "MATCH will not start until the situation is corrected."},
  rows=[LIM_G9_DRIVER])
S("st.g9-3", "G9", "C. 1 HUMAN PLAYER", "MUST", HUMAN_PLAYER, "limit human player count", measure="COUNT",
  number=num("0", "1", "items"), when=["MATCH_START"],
  consequence={"kind": "STATED", "words": "MATCH will not start until the situation is corrected."},
  rows=[LIM_G9_HP])

# G10 (lettered acts A-F, judged except E damaging)
_g10_tiers = (tier(sanc(PEN_FOUL)), tier(sanc(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT),
                                         if_any=(Trigger.OTHER_STATED,),
                                         stated="if further damage is likely", combine=ADD))
REQ_G10_A = req("req.g10-a", "grabbing FIELD elements", (SRC["G10"],), ROBOT, Must.MUST_NOT,
                conditions=(touches(ROBOT, (FIELD_ELEMENTS,)),), excludes=(anyc(BALL),), consequences=_g10_tiers)
REQ_G10_B = req("req.g10-b", "grasping FIELD elements", (SRC["G10"],), ROBOT, Must.MUST_NOT,
                conditions=(touches(ROBOT, (FIELD_ELEMENTS,)),), excludes=(anyc(BALL),), consequences=_g10_tiers)
REQ_G10_C = req("req.g10-c", "grappling FIELD elements", (SRC["G10"],), ROBOT, Must.MUST_NOT,
                conditions=(touches(ROBOT, (FIELD_ELEMENTS,)),), excludes=(anyc(BALL),), consequences=_g10_tiers)
REQ_G10_D = req("req.g10-d", "attaching to FIELD elements", (SRC["G10"],), ROBOT, Must.MUST_NOT,
                conditions=(touches(ROBOT, (FIELD_ELEMENTS,)),), excludes=(anyc(BALL),), consequences=_g10_tiers)
ACH_FIELD_DAMAGED = ach("ach.field-element-damaged", "damaged FIELD element", (SRC["G10"],), Actor.ELEMENT,
                        Observed(nature=STATE, judged_by=OFF, involves=(FIELD_ELEMENTS,)), term=NS)
REQ_G10_E = req("req.g10-e", "damaging FIELD elements or BALLS", (SRC["G10"],), ROBOT, Must.MUST_NOT,
                demands=(Causes(change=ACH_FIELD_DAMAGED, within=(), prevents=False),),
                involves=(FIELD_ELEMENTS, anyc(BALL)), consequences=_g10_tiers)
REQ_G10_F = req("req.g10-f", "becoming entangled with FIELD elements", (SRC["G10"],), ROBOT, Must.MUST_NOT,
                conditions=(touches(ROBOT, (FIELD_ELEMENTS, anyc(BALL))),), consequences=_g10_tiers)
for _let, _act, _row in (("a", "grabbing", REQ_G10_A), ("b", "grasping", REQ_G10_B),
                         ("c", "grappling", REQ_G10_C), ("d", "attaching to", REQ_G10_D),
                         ("f", "becoming entangled", REQ_G10_F)):
    S(f"st.g10-{_let}-1", "G10", f"prohibited with regards to interaction with FIELD elements ... {_act}",
      "MUST_NOT", ROBOT, _act, object=[FIELD_ELEMENTS], demand=["JUDGED"],
      conditions=[{"kind": "CONTACT", "words": "FIELD elements"}],
      consequence={"kind": "STATED", "words": "FOUL. If further damage likely, DISABLED."},
      when=["WHOLE_MATCH"], rows=[_row])
S("st.g10-e-1", "G10", "prohibited with regards to interaction with FIELD elements ... damaging",
  "MUST_NOT", ROBOT, "damaging", object=[FIELD_ELEMENTS, BALL], demand=["EFFECT"],
  consequence={"kind": "STATED", "words": "FOUL. If further damage likely, DISABLED."},
  when=["WHOLE_MATCH"], rows=[ACH_FIELD_DAMAGED, REQ_G10_E])

# G11
REQ_G11 = req("req.g11", "ejecting BALLS from gameplay", (SRC["G11"],), ROBOT, Must.MUST_NOT,
              involves=(anyc(BALL),), allowance=(Allowance.UNINTENDED,),
              consequences=(tier(sanc(PEN_FOUL, times=Times.PER_ITEM)),))
S("st.g11-1", "G11", "BALLS may not be intentionally or repeatedly ejected from gameplay.", "MUST_NOT", ROBOT,
  "eject balls from gameplay", object=[BALL], demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "FOUL per instance."}, when=["WHOLE_MATCH"], rows=[REQ_G11])

# G12
REQ_G12 = req("req.g12", "possessing opponent's BALLS", (SRC["G12"],), ROBOT, Must.MUST_NOT,
              involves=(opp(BALL),),
              consequences=(
                  tier(sanc(PEN_FOUL)),
                  tier(sanc(PEN_TECH), if_any=(Trigger.CONTINUOUS, Trigger.OTHER_STATED), combine=REP,
                       stated="per consequential or extended instance"),
                  tier(sanc(PEN_RED, whom=Whom.VIOLATING_ALLIANCE), if_any=(Trigger.EGREGIOUS, Trigger.OTHER_STATED),
                       combine=ADD, stated="if strategic"),
              ))
S("st.g12-1", "G12", "An ALLIANCE may not POSSESS their opponent’s BALLS.", "MUST_NOT", ROBOT,
  "possess opponent balls", object=["piece.ball:OPPONENT"], demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "FOUL, if unintentional and inconsequential. TECHNICAL FOUL per consequential/extended instance. If strategic, RED CARD."},
  when=["WHOLE_MATCH"], rows=[REQ_G12])

# G14 (Waive!)
REQ_G14 = req("req.g14", "forcing opponent to violate a rule", (SRC["G14"],), ROBOT, Must.MUST_NOT,
              consequences=(tier(sanc(PEN_TECH)), tier(Waive(rules=()), combine=ADD)))
S("st.g14-1", "G14", "Strategies aimed solely at forcing the opposing ALLIANCE to violate a rule are not in the spirit of FRC and are not allowed. Rule violations forced in this manner will not result in assessment of a penalty on the target ALLIANCE.",
  "MUST_NOT", ROBOT, "force opponent to violate rule", demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G14])

# G15
REQ_G15_A = req("req.g15-a", "white ZONE starters stay behind TRUSS in AUTO", (SRC["G15"],), ROBOT, Must.MUST_NOT,
                when=(AUTO,), conditions=(in_state(ACH_STARTED_WHITE),),
                demands=(in_zone(ROBOT, (ZONE_TRUSS_PLANE,), ZoneTest.ENTIRELY_IN),),
                consequences=(tier(sanc(PEN_FOUL)),
                              tier(sanc(PEN_TECH), if_any=(touches(ROBOT, (opp(ROBOT),)),), combine=REP)))
REQ_G15_B = req("req.g15-b", "GOALIE ZONE starters stay in GOALIE ZONE in AUTO", (SRC["G15"],), ROBOT, Must.MUST,
                when=(AUTO,), conditions=(in_state(ACH_STARTED_GOALIE),),
                demands=(in_zone(ROBOT, (own(ZONE_GOALIE),), ZoneTest.PARTLY_IN),),
                consequences=(tier(sanc(PEN_FOUL)),
                              tier(sanc(PEN_TECH), if_any=(touches(ROBOT, (opp(ROBOT),)),), combine=REP)))
S("st.g15-a-1", "G15", "a ROBOT starting in the white ZONE may not cross fully beyond the TRUSS",
  "MUST_NOT", ROBOT, "cross fully beyond truss in AUTO", object=[ACH_STARTED_WHITE, ZONE_TRUSS_PLANE],
  demand=["PLACE"], consequence={"kind": "STATED", "words": "FOUL. If contact with an opponent ROBOT, TECHNICAL FOUL."},
  when=[AUTO], rows=[REQ_G15_A, ACH_STARTED_WHITE])
S("st.g15-b-1", "G15", "a ROBOT starting in its GOALIE ZONE must remain in contact with the carpet in its GOALIE ZONE.",
  "MUST", ROBOT, "remain in contact with goalie zone carpet", object=[ACH_STARTED_GOALIE, ZONE_GOALIE],
  demand=["PLACE"], consequence={"kind": "STATED", "words": "FOUL. If contact with an opponent ROBOT, TECHNICAL FOUL."},
  when=[AUTO], rows=[REQ_G15_B, ACH_STARTED_GOALIE])

# G16
REQ_G16_A = req("req.g16-a", "remain behind STARTING LINE during AUTO", (SRC["G16"],), TEAM_MEMBER, Must.MUST,
                when=(AUTO,), demands=(in_zone(TEAM_MEMBER, (own(ZONE_ALLIANCE_STATION),), ZoneTest.ENTIRELY_IN),),
                allowance=(Allowance.SAFETY,),
                consequences=(tier(sanc(PEN_FOUL)),))
REQ_G16_B = req("req.g16-b", "not contact OPERATOR CONSOLE during AUTO", (SRC["G16"],), TEAM_MEMBER, Must.MUST_NOT,
                when=(AUTO,), demands=(touches(TEAM_MEMBER, (own(OP_CONSOLE),)),),
                allowance=(Allowance.SAFETY,),
                consequences=(tier(sanc(PEN_TECH)),))
S("st.g16-a-1", "G16", "During AUTO, TEAM members in the ALLIANCE STATION must remain behind the STARTING LINE",
  "MUST", TEAM_MEMBER, "remain behind starting line", object=[ZONE_ALLIANCE_STATION, ZONE_STARTING_LINE],
  demand=["PLACE"], consequence={"kind": "STATED", "words": "FOUL."}, when=[AUTO], rows=[REQ_G16_A])
S("st.g16-b-1", "G16", "and may not contact the OPERATOR CONSOLE.",
  "MUST_NOT", TEAM_MEMBER, "contact operator console", object=[OP_CONSOLE],
  demand=["CONTACT"], consequence={"kind": "STATED", "words": "If contact with the OPERATOR CONSOLE, TECHNICAL FOUL."},
  when=[AUTO], rows=[REQ_G16_B])

# G17
REQ_G17 = req("req.g17", "worn/held control devices disconnected in AUTO", (SRC["G17"],), DRIVER, Must.MUST_NOT,
              when=(AUTO,), consequences=(tier(sanc(PEN_FOUL)),))
S("st.g17-1", "G17", "During AUTO, any control devices worn or held by the DRIVERS must be disconnected from the OPERATOR CONSOLE.",
  "MUST_NOT", DRIVER, "keep worn/held control devices connected", demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "FOUL"}, when=[AUTO], rows=[REQ_G17])

# G18
REQ_G18 = req("req.g18", "ROBOT supported by other ROBOTS", (SRC["G18"],), ROBOT, Must.MUST_NOT,
              demands=(touches(ROBOT, (anyc(ROBOT),), support=Support.SOME),),
              consequences=(tier(sanc(PEN_TECH), if_any=(Trigger.CONTINUOUS, Trigger.EGREGIOUS, Trigger.REPEATED)),))
S("st.g18-1", "G18", "ROBOTS may be neither fully nor partially supported by other ROBOTS.",
  "MUST_NOT", ROBOT, "be supported by other robots", object=[ROBOT], demand=["SUPPORT"],
  consequence={"kind": "STATED", "words": "If extended, strategic, or repeated, TECHNICAL FOUL."},
  when=["WHOLE_MATCH"], rows=[REQ_G18])

# G19
REQ_G19 = req("req.g19", "intentionally detaching or leaving parts", (SRC["G19"],), ROBOT, Must.MUST_NOT,
              allowance=(Allowance.UNINTENDED,),
              consequences=(tier(sanc(PEN_TECH)),))
S("st.g19-1", "G19", "ROBOTS may not intentionally detach or leave parts on the FIELD.",
  "MUST_NOT", ROBOT, "detach or leave parts on field", demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G19])

# G20
REQ_G20 = req("req.g20", "comply with BUMPER Rules during MATCH", (SRC["G20"],), ROBOT, Must.MUST,
              involves=(own(BUMPERS),), consequences=(tier(sanc(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT)),))
S("st.g20-1", "G20", "ROBOTS must be in compliance with Section 4.6: BUMPER Rules throughout the MATCH.",
  "MUST", ROBOT, "comply with bumper rules", object=[BUMPERS], demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "DISABLED"}, when=["WHOLE_MATCH"], rows=[REQ_G20])

# G21
REQ_G21 = req("req.g21", "ROBOT extending outside the FIELD", (SRC["G21"],), ROBOT, Must.MUST_NOT,
              demands=(in_zone(ROBOT, (ZONE_BEYOND_GUARDRAIL,), ZoneTest.PARTLY_IN),),
              consequences=(
                  tier(sanc(PEN_FOUL), if_any=(in_zone(ROBOT, (ZONE_SAFETY,), ZoneTest.PARTLY_IN), Trigger.OTHER_STATED),
                       stated="if intentional or in SAFETY ZONE"),
                  tier(sanc(PEN_TECH), if_any=(Trigger.CONTINUOUS, Trigger.REPEATED), combine=REP),
                  tier(sanc(PEN_RED, whom=Whom.VIOLATING_ROBOT), sanc(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT),
                       if_any=(Trigger.OTHER_STATED,),
                       stated="if contact with anything outside SAFETY ZONE", combine=ADD),
              ))
S("st.g21-1", "G21", "ROBOTS may not extend outside the FIELD.",
  "MUST_NOT", ROBOT, "extend outside field", object=[ZONE_BEYOND_GUARDRAIL, ZONE_SAFETY], demand=["PLACE"],
  consequence={"kind": "STATED", "words": "FOUL if intentional or in SAFETY ZONE; TECH FOUL if continuous/repeated; RED CARD and DISABLED if contact outside SAFETY ZONE."},
  when=["WHOLE_MATCH"], rows=[REQ_G21, ZONE_BEYOND_GUARDRAIL])

# G22 (Height in play — satisfies Need "height in play"!)
LIM_G22 = lim("limit.g22", "height outside GOALIE ZONE", (SRC["G22"], SRC["R3"]), ROBOT, Measure.HEIGHT,
              most=L(60, "in"), when=(WMATCH,), judged_by=OFF,
              conditions=(in_zone(ROBOT, (own(ZONE_GOALIE),), ZoneTest.NOT_IN),),
              consequences=(tier(sanc(PEN_FOUL)),
                            tier(sanc(PEN_TECH), if_any=(Trigger.CONTINUOUS, Trigger.REPEATED), combine=REP)))
S("st.g22-1", "G22", "If a ROBOT is not in contact with the carpet in its GOALIE ZONE, its height (as defined in relation to the FIELD) must not exceed 5 ft.",
  "MUST", ROBOT, "not exceed 5 ft height outside goalie zone", measure="HEIGHT", number=num(None, "60", "in"),
  consequence={"kind": "STATED", "words": "FOUL. If continuous or repeated violations, TECHNICAL FOUL."},
  when=["WHOLE_MATCH"], rows=[LIM_G22])

# G23
LIM_G23 = lim("limit.g23", "extension diameter above 5 ft in GOALIE ZONE", (SRC["G23"], SRC["R3"]),
              ROBOT, Measure.DIAMETER, most=L(6, "in"), when=(WMATCH, INSPECT), judged_by=OFF,
              conditions=(in_zone(ROBOT, (own(ZONE_GOALIE),), ZoneTest.PARTLY_IN),),
              consequences=(tier(sanc(PEN_FOUL)),
                            tier(sanc(PEN_TECH), if_any=(Trigger.CONTINUOUS, Trigger.REPEATED), combine=REP)))
S("st.g23-1", "G23", "any extension or combination of extensions above 5 ft. may not extend beyond a vertical cylinder with a 6 in. diameter",
  "MUST", ROBOT, "fit vertical extensions above 5 ft in 6 in cylinder", measure="DIAMETER",
  number=num(None, "6", "in"),
  consequence={"kind": "STATED", "words": "FOUL. If continuous or repeated violations, TECHNICAL FOUL."},
  when=["WHOLE_MATCH", "INSPECTION"], rows=[LIM_G23])

# G24 (Extension beyond perimeter in play — satisfies Need "extension beyond the perimeter in play"!)
LIM_G24 = lim("limit.g24", "horizontal extension beyond FRAME PERIMETER", (SRC["G24"], SRC["R3"]),
              ROBOT, Measure.EXTENSION, most=L(20, "in"), reference=own(FRAME_PERIMETER),
              when=(WMATCH, INSPECT), judged_by=OFF,
              consequences=(tier(sanc(PEN_FOUL)),
                            tier(sanc(PEN_TECH), if_any=(Trigger.CONTINUOUS, Trigger.REPEATED), combine=REP)))
S("st.g24-1", "G24", "A ROBOT’S horizontal dimensions may never exceed 20 in. beyond its FRAME PERIMETER",
  "MUST", ROBOT, "not extend over 20 in beyond frame perimeter", measure="EXTENSION",
  number=num(None, "20", "in"),
  consequence={"kind": "STATED", "words": "FOUL. If continuous or repeated violations, TECHNICAL FOUL."},
  when=["WHOLE_MATCH", "INSPECTION"], rows=[LIM_G24])

# G25
REQ_G25 = req("req.g25", "alliance blockading the FIELD", (SRC["G25"],), ROBOT, Must.MUST_NOT,
              consequences=(tier(sanc(PEN_TECH)),))
S("st.g25-1", "G25", "ROBOTS on the same ALLIANCE may not blockade the FIELD in an attempt to stop the flow of the MATCH.",
  "MUST_NOT", ROBOT, "blockade the field", demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G25])

# G26
REQ_G26 = req("req.g26", "intentionally tipping over to block FIELD", (SRC["G26"],), ROBOT, Must.MUST_NOT,
              allowance=(Allowance.UNINTENDED,), consequences=(tier(sanc(PEN_TECH)),))
S("st.g26-1", "G26", "ROBOTS may not intentionally fall down or tip over to block the FIELD.",
  "MUST_NOT", ROBOT, "intentionally fall down to block field", demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G26])

# G26-1
REQ_G26_1 = req("req.g26-1", "breaking opponent LOW GOAL opening planes", (SRC["G26-1"],), ROBOT, Must.MUST_NOT,
                conditions=(in_zone(ROBOT, (opp(ZONE_LOW_GOAL_OPENING),), ZoneTest.PARTLY_IN),),
                consequences=(tier(sanc(PEN_TECH)),))
S("st.g26-1-1", "G26-1", "ROBOTS may not break the planes of the openings of the opponent’s LOW GOAL in an attempt to impede opponent SCORING in that GOAL.",
  "MUST_NOT", ROBOT, "break opponent low goal planes to impede scoring",
  object=["zone.low-goal-opening:OPPONENT"], demand=["JUDGED"],
  conditions=[{"kind": "PLACE", "words": "openings of the opponent’s LOW GOAL"}],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL."}, when=["WHOLE_MATCH"], rows=[REQ_G26_1])

# G27
REQ_G27 = req("req.g27", "ramming, attaching, tipping, entangling opponents", (SRC["G27"],), ROBOT, Must.MUST_NOT,
              conditions=(touches(ROBOT, (opp(ROBOT),)),),
              consequences=(tier(sanc(PEN_FOUL)),
                            tier(sanc(PEN_TECH), if_any=(Trigger.EGREGIOUS,), combine=REP),
                            tier(sanc(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT), choice=True, combine=ADD)))
S("st.g27-1", "G27", "Strategies aimed at and/or game play resulting in the damage, destruction or inhibition of opponent ROBOTS via actions such as high-speed or repeated, aggressive ramming, attachment, tipping, or entanglement of ROBOTS are not allowed.",
  "MUST_NOT", ROBOT, "damage or inhibit opponent robots", object=["thing.robot:OPPONENT"], demand=["JUDGED"],
  conditions=[{"kind": "CONTACT", "words": "opponent ROBOTS"}],
  consequence={"kind": "STATED", "words": "FOUL. If strategic, TECHNICAL FOUL. Potential YELLOW CARD."},
  when=["WHOLE_MATCH"], rows=[REQ_G27])

# G28
REQ_G28 = req("req.g28", "contacting opponent inside FRAME PERIMETER", (SRC["G28"],), ROBOT, Must.MUST_NOT,
              conditions=(touches(ROBOT, (opp(FRAME_PERIMETER),)),),
              consequences=(tier(sanc(PEN_TECH)),))
S("st.g28-1", "G28", "Initiating deliberate or damaging contact with an opponent ROBOT on or inside the vertical extension of its FRAME PERIMETER is not allowed.",
  "MUST_NOT", ROBOT, "initiate deliberate or damaging contact inside frame perimeter",
  object=["thing.frame-perimeter:OPPONENT"], demand=["JUDGED"],
  conditions=[{"kind": "CONTACT", "words": "on or inside vertical extension of FRAME PERIMETER"}],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G28])

# G29 (Pinning: 5 s limit, 6 ft separation, 3 s wait)
ACH_SEPARATED_6FT = ach(
    "ach.pin-separated-6ft", "separated by at least 6 ft", (SRC["G29"],), Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, involves=(opp(ROBOT),)),
    term=NS,
)
DIM_PIN_SEP = dim(
    "dim.g29-separation", "pinning separation distance", (SRC["G29"],),
    ACH_SEPARATED_6FT, Measure.DISTANCE, Band(nominal=L(6, "ft"), least=L(6, "ft"), most=NA, exactness=Exactness.EXACT),
    reference=OTHER,
)
ACH_PINNING = ach(
    "ach.pinning", "pinning opponent ROBOT", (SRC["G29"],), Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, involves=(opp(ROBOT),),
             begun_by=(touches(ROBOT, (OTHER,)),),
             pauses=(Pause(on_any=(in_state(ACH_SEPARATED_6FT),), resumed_by=(touches(ROBOT, (OTHER,)),),
                           mover=ACT, ends_after=D(3)),)),
    term=NS,
)
LIM_G29 = lim("limit.g29", "pinning duration", (SRC["G29"],), ACH_PINNING, Measure.DURATION,
              most=D(5), when=(WMATCH,), judged_by=OFF,
              consequences=(tier(sanc(PEN_TECH)),))
S("st.g29-1", "G29", "An ALLIANCE may not pin an opponent ROBOT for more than five (5) seconds. A ROBOT will be considered pinned until the ROBOTS have separated by at least six (6) ft. The pinning ROBOT(S) must then wait for at least three (3) seconds before attempting to pin the same ROBOT again.",
  "MUST_NOT", ACH_PINNING, "pin opponent robot over 5 seconds", measure="DURATION",
  number=num(None, "5", "s"), object=["thing.robot:OPPONENT"],
  conditions=[{"kind": "STARTS", "words": "pin opponent ROBOT"},
              {"kind": "PAUSES", "words": "separated by at least six (6) ft."},
              {"kind": "RESUMES", "words": "wait for at least three (3) seconds before attempting to pin"}],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"],
  rows=[ACH_SEPARATED_6FT, DIM_PIN_SEP, ACH_PINNING, LIM_G29])

# G30
ACH_FALLEN = ach(
    "ach.fallen-robot", "fallen ROBOT", (SRC["G30"],), Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF), term=NS,
)
REQ_G30 = req("req.g30", "contacting fallen opponent during 10 s grace", (SRC["G30"],), ROBOT, Must.MUST_NOT,
              demands=(touches(ROBOT, (opp(ACH_FALLEN),)),),
              consequences=(tier(sanc(PEN_FOUL), if_any=(Trigger.OTHER_STATED,), stated="if inadvertent"),
                            tier(sanc(PEN_TECH), if_any=(Trigger.OTHER_STATED,), combine=REP, stated="if intentional")))
S("st.g30-1", "G30", "Fallen (i.e. tipped over) ROBOTS attempting to right themselves (either by themselves or with assistance from an ALLIANCE partner) have one (1) ten (10)-second grace period per fallen ROBOT in which the fallen ROBOT may not be contacted by an opposing ROBOT.",
  "MUST_NOT", ROBOT, "contact fallen opponent during grace period", object=["ach.fallen-robot:OPPONENT"],
  demand=["CONTACT"], consequence={"kind": "STATED", "words": "If inadvertent, FOUL. If intentional, TECHNICAL FOUL."},
  when=["WHOLE_MATCH"], rows=[ACH_FALLEN, REQ_G30])

# G31-G42 (Human Actions)
REQ_G31 = req("req.g31", "TEAM member inhibiting ROBOTS", (SRC["G31"],), TEAM_MEMBER, Must.MUST_NOT,
              consequences=(tier(sanc(PEN_TECH)),))
REQ_G32 = req("req.g32", "TEAM member deflecting opponents' BALLS", (SRC["G32"],), TEAM_MEMBER, Must.MUST_NOT,
              involves=(opp(BALL),), consequences=(tier(sanc(PEN_TECH)),))
REQ_G33 = req("req.g33", "COACH wearing COACH button", (SRC["G33"],), COACH, Must.MUST,
              when=(ALWAYS,), consequences=(tier(sanc(PEN_MATCH_HELD, whom=Whom.VIOLATING_ROBOT)),))
REQ_G34 = req("req.g34", "COACH touching BALLS", (SRC["G34"],), COACH, Must.MUST_NOT,
              demands=(touches(COACH, (anyc(BALL),)),),
              allowance=(Excuse(all_of=(Allowance.UNINTENDED, Allowance.INCONSEQUENTIAL)),),
              consequences=(tier(sanc(PEN_FOUL)),))
REQ_G35 = req("req.g35", "retrieving BALL only from lit PEDESTAL", (SRC["G35"],), TEAM_MEMBER, Must.MUST,
              involves=(own(PEDESTAL), own(BALL)),
              consequences=(tier(sanc(PEN_TECH)),
                            tier(sanc(PEN_TECH), if_any=(Trigger.OTHER_STATED,), stated="if BALL entered into FIELD", combine=ADD)))
REQ_G36 = req("req.g36", "inbounded BALL contacts own end before TRUSS", (SRC["G36"],), TEAM_MEMBER, Must.MUST,
              involves=(own(BALL), own(ZONE_OWN_END)), consequences=(tier(sanc(PEN_TECH)),))
REQ_G37 = req("req.g37", "inbound BALL over GUARDRAIL", (SRC["G37"],), TEAM_MEMBER, Must.MUST,
              involves=(ROUTE_INBOUND_SIDE,), consequences=(tier(sanc(PEN_TECH)),))
REQ_G38 = req("req.g38", "passing BALL between HUMAN PLAYER AREAS", (SRC["G38"],), TEAM_MEMBER, Must.MUST_NOT,
              involves=(own(BALL), own(ZONE_HP_AREA)), consequences=(tier(sanc(PEN_FOUL)),))
REQ_G39 = req("req.g39", "TEAM remaining in starting area", (SRC["G39"],), TEAM_MEMBER, Must.MUST,
              involves=(own(ZONE_ALLIANCE_STATION), own(ZONE_HP_AREA)),
              allowance=(Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL)),
                         Allowance.SAFETY),
              consequences=(tier(sanc(PEN_FOUL)),))
REQ_G40_1 = req("req.g40-a", "extending into occupied HP barrier gap", (SRC["G40"],), TEAM_MEMBER, Must.MUST_NOT,
                demands=(in_zone(TEAM_MEMBER, (ZONE_HP_GAP,), ZoneTest.PARTLY_IN),),
                consequences=(tier(sanc(PEN_TECH)),))
REQ_G40_2 = req("req.g40-b", "extending beyond GUARDRAIL", (SRC["G40"],), TEAM_MEMBER, Must.MUST_NOT,
                demands=(in_zone(TEAM_MEMBER, (ZONE_FIELD,), ZoneTest.PARTLY_IN),),
                consequences=(tier(sanc(PEN_TECH)),))
REQ_G41 = req("req.g41", "TEAM contacting ROBOT or BALL on ROBOT", (SRC["G41"],), TEAM_MEMBER, Must.MUST_NOT,
              demands=(touches(TEAM_MEMBER, (anyc(ROBOT), anyc(BALL))),),
              consequences=(tier(sanc(PEN_TECH)),))
REQ_G42 = req("req.g42", "ROBOT operated solely by TEAM DRIVERS", (SRC["G42"],), DRIVER, Must.MUST,
              involves=(own(ROBOT),), consequences=(tier(sanc(PEN_TECH)),))

S("st.g31-1", "G31", "Strategies employing TEAM member actions to inhibit ROBOTS are not allowed.",
  "MUST_NOT", TEAM_MEMBER, "inhibit robots", demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL."}, when=["WHOLE_MATCH"], rows=[REQ_G31])
S("st.g32-1", "G32", "Strategies employing TEAM member actions to deflect opponents’ BALLS are not allowed.",
  "MUST_NOT", TEAM_MEMBER, "deflect opponent balls", object=["piece.ball:OPPONENT"], demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G32])
S("st.g33-1", "G33", "The COACH must wear the designated “COACH” button while in the ARENA.",
  "MUST", COACH, "wear coach button", demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "MATCH will not start until the situation is corrected."},
  when=["ALWAYS"], rows=[REQ_G33])
S("st.g34-1", "G34", "COACHES may not touch BALLS. Inadvertent or inconsequential contact will not be penalized.",
  "MUST_NOT", COACH, "touch balls", object=[BALL], demand=["CONTACT"],
  consequence={"kind": "STATED", "words": "FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G34])
S("st.g35-1", "G35", "BALLS may only be retrieved from the PEDESTAL and only if the PEDESTAL is lit in the ALLIANCE’s color.",
  "MUST", TEAM_MEMBER, "retrieve ball only from lit pedestal", object=[PEDESTAL, BALL], demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL; second TECHNICAL FOUL if entered into FIELD."},
  when=["WHOLE_MATCH"], rows=[REQ_G35])
S("st.g36-1", "G36", "A BALL inbounded after retrieval from the PEDESTAL must first contact a ROBOT or the carpet on its DRIVERS’ end of the FIELD before crossing beyond the TRUSS.",
  "MUST", TEAM_MEMBER, "inbound ball contacting own end before truss", object=[BALL, ZONE_OWN_END],
  demand=["JUDGED"], consequence={"kind": "STATED", "words": "TECHNICAL FOUL"},
  when=["WHOLE_MATCH"], rows=[REQ_G36, ZONE_OWN_END])
S("st.g37-1", "G37", "A BALL inbounded after retrieval from the PEDESTAL must be entered on to the FIELD from the side of the FIELD (i.e. over the GUARDRAIL).",
  "MUST", TEAM_MEMBER, "inbound ball over guardrail", object=[ROUTE_INBOUND_SIDE], demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G37, ROUTE_INBOUND_SIDE])
S("st.g38-1", "G38", "TEAM members may not pass the BALL to a HUMAN PLAYER in another HUMAN PLAYER AREA",
  "MUST_NOT", TEAM_MEMBER, "pass ball to another human player area", object=[BALL, ZONE_HP_AREA], demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G38])
S("st.g39-1", "G39", "During the MATCH, TEAMS must remain in contact with the area of the FIELD (ALLIANCE STATION or HUMAN PLAYER AREA) in which they started the MATCH.",
  "MUST", TEAM_MEMBER, "remain in starting area", object=[ZONE_ALLIANCE_STATION, ZONE_HP_AREA], demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G39])
S("st.g40-a-1", "G40", "During the MATCH, TEAMS may not extend any body part 1. into a space defined by the Human Player Barrier Brackets, the SAFETY ZONE, and the GUARDRAIL that is either occupied by a ROBOT or adjacent to such a space occupied by a ROBOT",
  "MUST_NOT", TEAM_MEMBER, "extend into occupied hp barrier gap", object=[ZONE_HP_GAP], demand=["PLACE"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL."}, when=["WHOLE_MATCH"], rows=[REQ_G40_1, ZONE_HP_GAP])
S("st.g40-b-1", "G40", "or 2. beyond the GUARDRAIL at any time.",
  "MUST_NOT", TEAM_MEMBER, "extend beyond guardrail", object=[ZONE_FIELD], demand=["PLACE"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL."}, when=["WHOLE_MATCH"], rows=[REQ_G40_2])
S("st.g41-1", "G41", "TEAMS may not contact any ROBOT or any BALL in contact with a ROBOT at any time during the MATCH.",
  "MUST_NOT", TEAM_MEMBER, "contact robot or ball on robot", object=[ROBOT, BALL], demand=["CONTACT"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G41])
S("st.g42-1", "G42", "During a MATCH, the ROBOT shall be operated solely by the DRIVERS of that TEAM.",
  "MUST", DRIVER, "solely operate robot", object=[ROBOT], demand=["JUDGED"],
  consequence={"kind": "STATED", "words": "TECHNICAL FOUL"}, when=["WHOLE_MATCH"], rows=[REQ_G42])

# =====================================================================================================================
# Pass 7 (continued). Robot Rules (R1-R95, except OUT_EVENT R14, R15, R18)
# =====================================================================================================================
# R1-R13
REQ_R1 = req("req.r1", "one ROBOT per team with basic systems", (SRC["R1"],), ROBOT, Must.MUST, when=(INSPECT,))
REQ_R2 = req("req.r2", "fixed FRAME PERIMETER in BUMPER ZONE", (SRC["R2"],), FRAME_PERIMETER, Must.MUST, when=(INSPECT,))
LIM_R3_A = lim("limit.r3-a", "FRAME PERIMETER length", (SRC["R3"],), FRAME_PERIMETER, Measure.PERIMETER,
               most=L(112, "in"), when=(INSPECT, MSTART, WMATCH))
LIM_R3_C = lim("limit.r3-c", "starting ROBOT height", (SRC["R3"],), ROBOT, Measure.HEIGHT,
               most=L(60, "in"), when=(INSPECT, MSTART))
LIM_R4 = lim("limit.r4", "extension beyond FRAME PERIMETER at start", (SRC["R4"],), ROBOT, Measure.EXTENSION,
             most=L(0, "in"), reference=own(FRAME_PERIMETER), when=(INSPECT, MSTART))
LIM_R5 = lim("limit.r5", "ROBOT weight excluding battery and BUMPERS", (SRC["R5"],), ROBOT, Measure.MASS,
             most=M(120, "lb"), excludes=(BATTERY, BUMPERS), when=(INSPECT,))
REQ_R6 = req("req.r6", "prohibited traction surface features", (SRC["R6"],), TRACTION_DEVICE, Must.MUST_NOT,
             when=(INSPECT,))
REQ_R7 = req("req.r7", "BALL and ROBOT removal while powered off", (SRC["R7"],), ROBOT, Must.MUST, when=(INSPECT,))
REQ_R8 = req("req.r8", "no hazardous materials or interference", (SRC["R8"],), ROBOT_PART_GENERIC, Must.MUST_NOT,
             when=(INSPECT,))
REQ_R9 = req("req.r9", "no hazardous protrusions or surfaces", (SRC["R9"],), ROBOT_PART_GENERIC, Must.MUST_NOT,
             when=(INSPECT,))
LIM_R10 = lim("limit.r10", "total ROBOT BOM cost", (SRC["R10"],), ROBOT, Measure.COST,
              most=Money(4000, "USD"), when=(INSPECT,))
LIM_R11 = lim("limit.r11", "individual non-KOP item cost", (SRC["R11"],), ROBOT_PART_GENERIC, Measure.COST,
              most=Money(400, "USD"), per=(Per.EACH_ITEM,), when=(INSPECT,))
REQ_R12 = req("req.r12", "BOM cost based on fair market value", (SRC["R12"],), ROBOT, Must.MUST, when=(INSPECT,))
REQ_R13 = req("req.r13", "no pre-Kickoff ROBOT elements or designs", (SRC["R13"],), ROBOT, Must.MUST_NOT,
              excludes=(own(BUMPERS), own(OP_CONSOLE), own(BATTERY)), when=(INSPECT,))
REQ_R16 = req("req.r16", "obsolete COTS items functionally equivalent", (SRC["R16"],), ROBOT_PART_GENERIC, Must.MUST,
              when=(INSPECT,))
REQ_R17 = req("req.r17", "lubricants must not contaminate ARENA", (SRC["R17"],), ROBOT, Must.MUST_NOT,
              when=(INSPECT, WMATCH))

S("st.r1-1", "R1", "Each registered FRC team may enter only one (1) ROBOT (or ‘Robot’, which to a reasonably astute observer, is a Robot built for FRC) into the 2014 FRC.",
  "MUST", ROBOT, "build one robot with basic systems", demand=["JUDGED"], when=["INSPECTION"],
  rows=[ROBOT, REQ_R1])
S("st.r2-1", "R2", "The ROBOT must have a FRAME PERIMETER, contained within the BUMPER ZONE, that is comprised of fixed, non-articulated structural elements of the ROBOT.",
  "MUST", FRAME_PERIMETER, "have fixed frame perimeter in bumper zone", demand=["JUDGED"], when=["INSPECTION"],
  rows=[FRAME_PERIMETER, REQ_R2])
S("st.r3-a-1", "R3", "the total length of the FRAME PERIMETER sides may not exceed 112 in.", "MUST", FRAME_PERIMETER,
  "bound frame perimeter length", measure="PERIMETER", number=num(None, "112", "in"),
  when=["INSPECTION", "MATCH_START", "WHOLE_MATCH"], rows=[LIM_R3_A])
S("st.r3-b-1", "R3", "a ROBOT may not extend more than 20 in. beyond the FRAME PERIMETER", "MUST", ROBOT,
  "bound extension beyond frame perimeter", measure="EXTENSION", number=num(None, "20", "in"),
  when=["INSPECTION", "WHOLE_MATCH"], rows=[LIM_G24])
S("st.r3-c-1", "R3", "the ROBOT height may not exceed 60 in., except as allowed by G23.", "MUST", ROBOT,
  "bound starting robot height", measure="HEIGHT", number=num(None, "60", "in"),
  when=["INSPECTION", "MATCH_START"], rows=[LIM_R3_C, LIM_G22])
S("st.r3-d-1", "R3", "Any extension above 60 in. may not exceed a 6 in. diameter vertical cylinder", "MUST", ROBOT,
  "bound vertical extension cylinder", measure="DIAMETER", number=num(None, "6", "in"),
  when=["INSPECTION", "WHOLE_MATCH"], rows=[LIM_G23])
S("st.r4-1", "R4", "In the STARTING CONFIGURATION, the ROBOT must constrain itself such that no part of the ROBOT extends outside the vertical projection of the FRAME PERIMETER",
  "MUST", ROBOT, "fit inside frame perimeter at start", measure="EXTENSION", number=num(None, "0", "in"),
  when=["INSPECTION", "MATCH_START"], rows=[LIM_R4])
S("st.r5-1", "R5", "The ROBOT weight may not exceed 120 lbs.", "MUST", ROBOT, "bound robot weight", measure="MASS",
  number=num(None, "120", "lb"), object=[BATTERY, BUMPERS], when=["INSPECTION"],
  rows=[BATTERY, BATTERY_CONNECTOR, LIM_R5])
S("st.r6-1", "R6", "Traction devices may not have surface features such as metal, sandpaper, hard plastic studs, cleats, or similar attachments.",
  "MUST_NOT", TRACTION_DEVICE, "have prohibited traction features", demand=["JUDGED"],
  when=["INSPECTION"], rows=[TRACTION_DEVICE, REQ_R6])
S("st.r7-1", "R7", "ROBOTS must allow removal of BALLS from the ROBOT and the ROBOT from FIELD elements while DISABLED and powered off.",
  "MUST", ROBOT, "allow safe removal while powered off", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R7])
S("st.r8-1", "R8", "ROBOT parts shall not be made from hazardous materials, be unsafe, cause an unsafe condition, or interfere with the operation of other ROBOTS.",
  "MUST_NOT", ROBOT_PART_GENERIC, "use hazardous materials or interfere", demand=["JUDGED"],
  when=["INSPECTION"], rows=[ROBOT_PART_GENERIC, REQ_R8])
S("st.r9-1", "R9", "Protrusions from the ROBOT and exposed surfaces on the ROBOT shall not pose hazards to the ARENA elements (including the BALLS) or people.",
  "MUST_NOT", ROBOT_PART_GENERIC, "pose protrusion hazard", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R9])
S("st.r10-1", "R10", "The total cost of all items on the ROBOT shall not exceed $4000 USD.", "MUST", ROBOT,
  "bound total BOM cost", measure="COST", number=num(None, "4000", "USD"), when=["INSPECTION"], rows=[LIM_R10])
S("st.r11-1", "R11", "No individual, non-KOP item shall have a value that exceeds $400 USD.", "MUST", ROBOT_PART_GENERIC,
  "bound individual item cost", measure="COST", number=num(None, "400", "USD"), when=["INSPECTION"], rows=[LIM_R11])
S("st.r12-1", "R12", "The BOM cost of each non-KOP item must be calculated based on the unit fair market value for the material and/or labor",
  "MUST", ROBOT, "calculate BOM at fair market value", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R12])
S("st.r13-1", "R13", "ROBOT elements created before Kickoff are not permitted. ROBOT elements, including software, that are designed before Kickoff are not permitted.",
  "MUST_NOT", ROBOT, "use pre-kickoff elements or designs", object=[BUMPERS, OP_CONSOLE, BATTERY],
  demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R13])
S("st.r16-1", "R16", "Items that are no longer commercially available but are functionally equivalent to the original condition as delivered from the VENDOR are considered COTS and may be used.",
  "MUST", ROBOT_PART_GENERIC, "obsolete COTS functional equivalence", demand=["JUDGED"], when=["INSPECTION"],
  rows=[REQ_R16])
S("st.r17-1", "R17", "Lubricants may be used only to reduce friction within the ROBOT. Lubricants may not contaminate the ARENA or other ROBOTS.",
  "MUST_NOT", ROBOT, "contaminate arena with lubricants", demand=["JUDGED"],
  when=["INSPECTION", "WHOLE_MATCH"], rows=[REQ_R17])

# R19-R28 (Bumper Rules)
LIM_R19 = lim("limit.r19", "BUMPER length each side of outside corner", (SRC["R19"],), BUMPERS, Measure.LENGTH,
              least=L(8, "in"), when=(INSPECT,))
LIM_R20 = lim("limit.r20", "BUMPERS weight", (SRC["R20"],), BUMPERS, Measure.MASS, most=M(20, "lb"), when=(INSPECT,))
LIM_R21_A_T = lim("limit.r21-a-thick", "BUMPER backing thickness", (SRC["R21"],), BUMPER_BACKING, Measure.THICKNESS,
                  least=L(Fraction(3, 4), "in"), most=L(Fraction(3, 4), "in"), basis=MAKER, when=(INSPECT,))
LIM_R21_A_H = lim("limit.r21-a-height", "BUMPER backing height", (SRC["R21"],), BUMPER_BACKING, Measure.HEIGHT,
                  least=L(Fraction(9, 2), "in"), most=L(Fraction(11, 2), "in"), when=(INSPECT,))
LIM_R21_B = lim("limit.r21-b", "hard BUMPER parts extension", (SRC["R21"],), BUMPER_HARD, Measure.EXTENSION,
                most=L(1, "in"), reference=own(FRAME_PERIMETER), when=(INSPECT,))
LIM_R21_C = lim("limit.r21-c", "pool noodle extension beyond plywood", (SRC["R21"],), BUMPER_CUSHION, Measure.EXTENSION,
                most=L(Fraction(5, 2), "in"), reference=own(BUMPER_BACKING), when=(INSPECT,))
REQ_R21_D = req("req.r21-d", "rugged smooth cloth cover", (SRC["R21"],), BUMPER_COVER, Must.MUST, when=(INSPECT,))
LIM_R22_LO = lim("limit.r22-bottom", "BUMPER bottom height above floor", (SRC["R22"],), BUMPERS,
                 Measure.BOTTOM_ABOVE, least=L(2, "in"), reference=Datum.FLAT_FLOOR, when=(INSPECT, WMATCH))
LIM_R22_HI = lim("limit.r22-top", "BUMPER top height above floor", (SRC["R22"],), BUMPERS,
                 Measure.TOP_ABOVE, most=L(10, "in"), reference=Datum.FLAT_FLOOR, when=(INSPECT, WMATCH))
REQ_R23 = req("req.r23", "BUMPERS may not be articulated", (SRC["R23"],), BUMPERS, Must.MUST_NOT, when=(INSPECT,))
REQ_R24 = req("req.r24", "corner joints filled with pool noodle", (SRC["R24"],), BUMPERS, Must.MUST, when=(INSPECT,))
REQ_R25 = req("req.r25", "quick and easy BUMPER installation", (SRC["R25"],), BUMPERS, Must.MUST, when=(INSPECT,))
LIM_R26_END = lim("limit.r26-end", "FRAME PERIMETER backing at BUMPER ends", (SRC["R26"],), BUMPERS, Measure.LENGTH,
                  least=L(Fraction(1, 2), "in"), when=(INSPECT,))
LIM_R26_GAP = lim("limit.r26-gap", "gap between backing and frame", (SRC["R26"],), BUMPERS, Measure.GAP,
                  most=L(Fraction(1, 4), "in"),
                  or_meets=(Bound(basis=MEAS, least=UNB, most=L(8, "in"), edges=Edges.ALLOWED),), when=(INSPECT,))
REQ_R27 = req("req.r27", "red or blue alliance BUMPER color", (SRC["R27"],), BUMPER_COVER, Must.MUST, when=(INSPECT,))
LIM_R28_H = lim("limit.r28-height", "team number numeral height", (SRC["R28"],), BUMPER_NUMBERS, Measure.HEIGHT,
                least=L(4, "in"), when=(INSPECT,))
LIM_R28_W = lim("limit.r28-stroke", "team number stroke width", (SRC["R28"],), BUMPER_NUMBERS, Measure.WIDTH,
                least=L(Fraction(1, 2), "in"), when=(INSPECT,))

S("st.r19-1", "R19", "at least 8 in. of BUMPER must be placed on each side of each outside corner",
  "MUST", BUMPERS, "cover outside corners at least 8 in", measure="LENGTH", number=num("8", None, "in"),
  when=["INSPECTION"], rows=[BUMPERS, LIM_R19])
S("st.r20-1", "R20", "Each set of BUMPERS (including any fasteners and/or structures that attach them to the ROBOT) shall not weigh more than 20 lbs.",
  "MUST", BUMPERS, "bound bumper weight", measure="MASS", number=num(None, "20", "lb"),
  when=["INSPECTION"], rows=[LIM_R20])
S("st.r21-a-1", "R21", "be backed by ¾ in. (nominal) thick by 5 in. (± ½ in) tall plywood or solid, robust wood.",
  "MUST", BUMPER_BACKING, "bound backing thickness", measure="THICKNESS", number=num("3/4", "3/4", "in"),
  when=["INSPECTION"], rows=[BUMPER_BACKING, LIM_R21_A_T])
S("st.r21-a-2", "R21", "5 in. (± ½ in) tall plywood", "MUST", BUMPER_BACKING, "bound backing height",
  measure="HEIGHT", number=num("9/2", "11/2", "in"), when=["INSPECTION"], rows=[LIM_R21_A_H])
S("st.r21-b-1", "R21", "hard BUMPER parts allowed per R21-A, -E, and -F may not extend more than 1 in. beyond the end of the FRAME PERIMETER",
  "MUST", BUMPER_HARD, "bound hard bumper parts extension", measure="EXTENSION", number=num(None, "1", "in"),
  when=["INSPECTION"], rows=[BUMPER_HARD, LIM_R21_B])
S("st.r21-c-1", "R21", "Cushion material may extend up to 2 ½ in. beyond the end of the plywood",
  "MUST", BUMPER_CUSHION, "bound pool noodle extension", measure="EXTENSION", number=num(None, "5/2", "in"),
  when=["INSPECTION"], rows=[BUMPER_CUSHION, LIM_R21_C])
S("st.r21-d-1", "R21", "be covered with a rugged, smooth cloth", "MUST", BUMPER_COVER, "use rugged smooth cloth cover",
  demand=["JUDGED"], when=["INSPECTION"], rows=[BUMPER_COVER, REQ_R21_D])
S("st.r22-1", "R22", "BUMPERS must be located entirely within the BUMPER ZONE, which is between two (2) and ten (10) in. from the floor",
  "MUST", BUMPERS, "bound bumper bottom height", measure="BOTTOM_ABOVE", number=num("2", None, "in"),
  when=["INSPECTION", "WHOLE_MATCH"], rows=[LIM_R22_LO])
S("st.r22-2", "R22", "between two (2) and ten (10) in. from the floor", "MUST", BUMPERS, "bound bumper top height",
  measure="TOP_ABOVE", number=num(None, "10", "in"), when=["INSPECTION", "WHOLE_MATCH"], rows=[LIM_R22_HI])
S("st.r23-1", "R23", "BUMPERS may not be articulated", "MUST_NOT", BUMPERS, "be articulated",
  demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R23])
S("st.r24-1", "R24", "Corner joints between BUMPERS must be filled with pool noodle material.", "MUST", BUMPERS,
  "fill corner joints with pool noodle", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R24])
S("st.r25-1", "R25", "BUMPERS (the entire BUMPER, not just the cover) must be designed for quick and easy installation and removal.",
  "MUST", BUMPERS, "allow quick installation and removal", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R25])
S("st.r26-1", "R26", "a minimum of ½ in. at each end of the BUMPER must be backed by the FRAME PERIMETER.",
  "MUST", BUMPERS, "bound minimum frame backing at bumper ends", measure="LENGTH", number=num("1/2", None, "in"),
  when=["INSPECTION"], rows=[LIM_R26_END])
S("st.r26-2", "R26", "any gap between the backing material and the frame A. must not be greater than ¼ in. deep, or B. not more than 8 in. wide.",
  "MUST", BUMPERS, "bound gap between backing and frame", measure="GAP", number=num(None, "1/4", "in"),
  when=["INSPECTION"], rows=[LIM_R26_GAP])
S("st.r27-1", "R27", "Each ROBOT must be able to display red or blue BUMPERS to match their ALLIANCE color",
  "MUST", BUMPER_COVER, "display alliance color with only required markings", demand=["JUDGED"],
  when=["INSPECTION"], rows=[REQ_R27])
S("st.r28-1", "R28", "consist of numerals at least 4 in. high, at least ½ in. in stroke width",
  "MUST", BUMPER_NUMBERS, "bound team number height", measure="HEIGHT", number=num("4", None, "in"),
  when=["INSPECTION"], rows=[BUMPER_NUMBERS, LIM_R28_H])
S("st.r28-2", "R28", "at least ½ in. in stroke width", "MUST", BUMPER_NUMBERS, "bound team number stroke width",
  measure="WIDTH", number=num("1/2", None, "in"), when=["INSPECTION"], rows=[LIM_R28_W])

# R29 (Motors & Table 4-1 loop) + R30
REQ_R29 = req("req.r29", "only legal motors and actuators", (SRC["R29"], SRC["Table 4-1"]), ROBOT, Must.ONLY_THESE,
              among=(ACTUATOR_ITEM,), when=(INSPECT,))
MOTOR_LIMITS = []
MOTOR_THINGS = []
for _idx, _row in enumerate(T_4_1A["rows"][1:] + T_4_1B["rows"]):
    _name = _row["values"][0]
    _label = "COTS servos" if _name.startswith("COTS servos") else _name
    _qty_str = _row["values"][2]
    _slug = re.sub(r"[^a-z0-9]+", "-", _label.lower()).strip("-")[:28]
    _mt = thing(f"thing.motor-{_idx + 1}-{_slug}", _label, (SRC["R29"], SRC["Table 4-1"]),
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, ACTUATOR_ITEM), term=NS)
    MOTOR_THINGS.append(_mt)
    if _qty_str.isdigit():
        _ml = lim(f"limit.r29-motor-{_idx + 1}", f"{_label} max quantity", (SRC["R29"], SRC["Table 4-1"]),
                  _mt, Measure.COUNT, most=C(int(_qty_str)), per=(Per.EACH_ROBOT,), when=(INSPECT,))
        MOTOR_LIMITS.append(_ml)
        S(f"st.table-4-1-{_idx + 1}", "Table 4-1", _row["quote"], "MUST", _mt, f"max {_qty_str} {_label}",
          measure="COUNT", number=num(None, _qty_str, "items"), when=["INSPECTION"], rows=[_mt, _ml])
    else:
        S(f"st.table-4-1-{_idx + 1}", "Table 4-1", _row["quote"], "IS", _mt, f"unlimited {_label}",
          when=["INSPECTION"], rows=[_mt])
# Plain-text row between Table 4-1 parts on pages 62-63: VEX BAG and/or mini-CIM (217-3351, 217-3371) max 4
MOTOR_BAG = thing("thing.motor-bag-minicim", "VEX BAG and/or mini-CIM", (SRC["R29"],),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, ACTUATOR_ITEM), term=NS)
LIM_R29_BAG = lim("limit.r29-bag-minicim", "VEX BAG and/or mini-CIM max quantity", (SRC["R29"],),
                  MOTOR_BAG, Measure.COUNT, most=C(4), per=(Per.EACH_ROBOT,), when=(INSPECT,))
REQ_R30 = req("req.r30", "motors, servos, solenoids not modified", (SRC["R30"],), ACTUATOR_ITEM, Must.MUST_NOT,
              when=(INSPECT,))
S("st.r29-1", "R29", "The only motors and actuators permitted on 2014 FRC ROBOTS include the following:",
  "ONLY_THESE", ROBOT, "use only legal motors and actuators", among=[ACTUATOR_ITEM],
  when=["INSPECTION"], rows=[ACTUATOR_ITEM, REQ_R29, MOTOR_BAG, LIM_R29_BAG])
S("st.r30-1", "R30", "The integral mechanical and electrical system of any motor may not be modified. Motors, servos, and electric solenoids used on the ROBOT shall not be modified in any way, except as follows:",
  "MUST_NOT", ACTUATOR_ITEM, "modify integral motor/servo/solenoid systems", demand=["JUDGED"],
  when=["INSPECTION"], rows=[REQ_R30])

# R31-R53 (Power Distribution)
REQ_R31 = req("req.r31", "only approved 12VDC lead acid battery", (SRC["R31"],), ROBOT, Must.ONLY_THESE,
              among=(BATTERY,), when=(INSPECT,))
REQ_R32 = req("req.r32", "battery secured in any orientation", (SRC["R32"],), BATTERY, Must.MUST, when=(INSPECT,))
REQ_R33 = req("req.r33", "battery terminals and connections insulated", (SRC["R33"],), BATTERY, Must.MUST,
              when=(INSPECT,))
REQ_R34 = req("req.r34", "only allowed non-electrical stored energy", (SRC["R34"],), ROBOT, Must.MUST, when=(INSPECT,))
REQ_R35 = req("req.r35", "main power wiring and SB50/120A/PD Board", (SRC["R35"],), ROBOT, Must.MUST,
              involves=(own(BATTERY), own(BATTERY_CONNECTOR), own(MAIN_BREAKER), own(PD_BOARD)), when=(INSPECT,))
REQ_R36 = req("req.r36", "circuits powered solely from PD Board", (SRC["R36"],), WIRING, Must.MUST,
              involves=(own(PD_BOARD), own(WAGO_CONN)), when=(INSPECT,))
REQ_R37 = req("req.r37", "electrical isolation from ROBOT frame", (SRC["R37"],), WIRING, Must.MUST, when=(INSPECT,))
REQ_R38 = req("req.r38", "120A breaker quickly accessible externally", (SRC["R38"],), MAIN_BREAKER, Must.MUST,
              when=(INSPECT,))
REQ_R39 = req("req.r39", "PD Board and breakers easily visible", (SRC["R39"],), PD_BOARD, Must.MUST, when=(INSPECT,))
LIM_R40 = lim("limit.r40", "CUSTOM CIRCUIT max voltage", (SRC["R40"],), CUSTOM_CIRCUIT, Measure.VOLTAGE,
              most=Voltage(24, "V"), when=(INSPECT,))
REQ_R41 = req("req.r41", "cRIO powered from 24VDC PD terminals", (SRC["R41"],), CRIO, Must.MUST,
              involves=(own(PD_BOARD),), when=(INSPECT,))
REQ_R42 = req("req.r42", "24VDC terminals only cRIO and Solenoid Breakout", (SRC["R42"],), PD_BOARD, Must.MUST_NOT,
              when=(INSPECT,))
REQ_R43 = req("req.r43", "Wireless Bridge powered via 12V-to-5V converter", (SRC["R43"],), WIRELESS_BRIDGE,
              Must.MUST, involves=(own(PD_BOARD),), when=(INSPECT,))
LIM_R44 = lim("limit.r44", "wires per WAGO connector", (SRC["R44"],), WIRING, Measure.COUNT,
              most=C(1), per=(Per.EACH_ROBOT, WAGO_CONN), when=(INSPECT,))
REQ_R45 = req("req.r45", "only Snap Action VB3-A or MX5-A40 breakers", (SRC["R45"],), PD_BOARD, Must.ONLY_THESE,
              among=(BRANCH_BREAKER,), when=(INSPECT,))
# Table 4-2 loop (R46)
BRANCH_ROWS = []
for _idx, _row in enumerate(T_4_2["rows"][1:]):
    _name, _brk, _qty = _row["values"]
    _bt = thing(f"thing.branch-{_idx + 1}", _name, (SRC["R46"], SRC["Table 4-2"]), ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, BRANCH_BREAKER), term=NS)
    _bl = lim(f"limit.r46-branch-{_idx + 1}", f"{_name} per breaker", (SRC["R46"], SRC["Table 4-2"]),
              _bt, Measure.COUNT, most=C(int(_qty)), per=(Per.EACH_ROBOT, BRANCH_BREAKER), when=(INSPECT,))
    BRANCH_ROWS.extend([_bt, _bl])
    S(f"st.table-4-2-{_idx + 1}", "Table 4-2", _row["quote"], "MUST", _bt, f"at most {_qty} per breaker ({_brk})",
      measure="COUNT", number=num(None, _qty, "items"), when=["INSPECTION"], rows=[_bt, _bl])
REQ_R46 = req("req.r46", "each branch circuit protected per Table 4-2", (SRC["R46"], SRC["Table 4-2"]),
              BRANCH_BREAKER, Must.MUST, when=(INSPECT,))
# Table 4-3 (R47)
REQ_R47 = req("req.r47", "wire sizes per Table 4-3", (SRC["R47"], SRC["Table 4-3"]), WIRING, Must.MUST,
              when=(INSPECT,))
for _idx, _row in enumerate(T_4_3B["rows"]):
    S(f"st.table-4-3-{_idx + 1}", "Table 4-3", _row["quote"], "IS", WIRING,
      f"minimum wire gauge {_row['values'][1]}", when=["INSPECTION"], rows=[REQ_R47])
REQ_R48 = req("req.r48", "intermediate branch elements properly rated", (SRC["R48"],), WIRING, Must.MUST,
              when=(INSPECT,))
REQ_R49 = req("req.r49", "non-signal wiring color coding", (SRC["R49"],), WIRING, Must.MUST, when=(INSPECT,))
REQ_R50 = req("req.r50", "only legal power regulating devices", (SRC["R50"],), ROBOT, Must.ONLY_THESE,
              among=(PWR_REG,), when=(INSPECT,))
# Table 4-4 loop (R51)
REQ_R51 = req("req.r51", "power regulating device loads per Table 4-4", (SRC["R51"], SRC["Table 4-4"]),
              PWR_REG, Must.MUST, when=(INSPECT,))
for _idx, _row in enumerate(T_4_4["rows"][1:]):
    S(f"st.table-4-4-{_idx + 1}", "Table 4-4", _row["quote"], "IS", PWR_REG,
      "allowed electrical load pairing", when=["INSPECTION"], rows=[REQ_R51])
REQ_R52 = req("req.r52", "servos connected directly to DSC PWM", (SRC["R52"],), SERVO, Must.MUST,
              involves=(own(DSC),), when=(INSPECT,))
REQ_R53 = req("req.r53", "CUSTOM CIRCUITS not altering power pathways", (SRC["R53"],), CUSTOM_CIRCUIT,
              Must.MUST_NOT, when=(INSPECT,))

S("st.r31-1", "R31", "The only legal source of electrical energy for the ROBOT during the competition, the ROBOT battery, is one of the following approved 12VDC non-spillable lead acid batteries:",
  "ONLY_THESE", ROBOT, "use only approved battery", among=[BATTERY], when=["INSPECTION"], rows=[REQ_R31])
S("st.r32-1", "R32", "The ROBOT battery must be secured such that it will not dislodge should the ROBOT be turned over or placed in any arbitrary orientation.",
  "MUST", BATTERY, "secure battery in any orientation", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R32])
S("st.r33-1", "R33", "Each electrical terminal on the ROBOT battery and its connection (lugs, stripped wire ends, etc.) to the 6AWG wire must be fully insulated.",
  "MUST", BATTERY, "insulate battery terminals", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R33])
S("st.r34-1", "R34", "Non-electrical sources of energy used by the ROBOT, (i.e., stored at the start of a MATCH), shall come only from the following sources:",
  "MUST", ROBOT, "use only allowed non-electrical energy", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R34])
S("st.r35-1", "R35", "The one ROBOT battery, Anderson Power Products (or APP) Connectors (p/n SB50), the one main 120-amp (120A) circuit breaker (Cooper Bussman P/N: CB185-120), and the one Power Distribution (PD) Board shall be connected as shown in Figure 4-11.",
  "MUST", ROBOT, "connect battery, SB50, 120A breaker, PD board", object=[BATTERY, BATTERY_CONNECTOR, MAIN_BREAKER, PD_BOARD],
  demand=["JUDGED"], when=["INSPECTION"], rows=[MAIN_BREAKER, PD_BOARD, REQ_R35])
S("st.r36-1", "R36", "All circuits, with the exceptions of those listed in R42 and R45, must connect to, and have power sourced solely by, a single protected 12VDC WAGO connector pair",
  "MUST", WIRING, "source power solely from PD board", object=[WIRING, PD_BOARD, WAGO_CONN],
  demand=["JUDGED"], when=["INSPECTION"], rows=[WAGO_CONN, REQ_R36])
S("st.r37-1", "R37", "All wiring and electrical devices, including all Control System COMPONENTS, shall be electrically isolated from the ROBOT frame.",
  "MUST", WIRING, "isolate electrical devices from frame", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R37])
S("st.r38-1", "R38", "The 120A circuit breaker must be quickly accessible from the exterior of the ROBOT.",
  "MUST", MAIN_BREAKER, "keep 120A breaker accessible", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R38])
S("st.r39-1", "R39", "The PD Board and all circuit breakers must be easily visible for Inspection.",
  "MUST", PD_BOARD, "keep PD board and breakers visible", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R39])
S("st.r40-1", "R40", "CUSTOM CIRCUITS may not produce voltages exceeding 24V when referenced to the negative terminal of the battery.",
  "MUST", CUSTOM_CIRCUIT, "bound custom circuit voltage", measure="VOLTAGE", number=num(None, "24", "V"),
  when=["INSPECTION"], rows=[CUSTOM_CIRCUIT, LIM_R40])
S("st.r41-1", "R41", "The cRIO power input must be connected to the 24VDC supply terminals on the PD Board",
  "MUST", CRIO, "power cRIO from 24VDC PD terminals", object=[CRIO, PD_BOARD], demand=["JUDGED"],
  when=["INSPECTION"], rows=[REQ_R41])
S("st.r42-1", "R42", "With the exception of one (1) cRIO and one (1) Solenoid Breakout Board, no other electrical load may be connected to the 24 VDC supply terminals on the PD Board.",
  "MUST_NOT", PD_BOARD, "connect other loads to 24VDC terminals", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R42])
S("st.r43-1", "R43", "The Wireless Bridge power must be supplied by the 12VDC-to-5VDC converter (P/N: CLL25-24S05) connected to the marked 12VDC supply terminals at the end of the PD Board",
  "MUST", WIRELESS_BRIDGE, "power wireless bridge via 12V-to-5V converter", object=[WIRELESS_BRIDGE, PD_BOARD], demand=["JUDGED"],
  when=["INSPECTION"], rows=[REQ_R43])
S("st.r44-1", "R44", "Only one wire may be connected to each WAGO connector on the PD Board.",
  "MUST", WIRING, "at most one wire per WAGO connector", measure="COUNT", number=num(None, "1", "items"),
  when=["INSPECTION"], rows=[LIM_R44])
S("st.r45-1", "R45", "The only circuit breakers permitted for use in the PD Board are:",
  "ONLY_THESE", PD_BOARD, "use only Snap Action VB3-A or MX5-A40 breakers", among=[BRANCH_BREAKER],
  when=["INSPECTION"], rows=[BRANCH_BREAKER, REQ_R45])
S("st.r46-1", "R46", "Each branch circuit must be protected by one and only one circuit breaker on the PD Board per Table 4-2.",
  "MUST", BRANCH_BREAKER, "protect branch circuits per Table 4-2", demand=["JUDGED"],
  when=["INSPECTION"], rows=[REQ_R46])
S("st.r47-1", "R47", "All circuits shall be wired with appropriately sized insulated wire:",
  "MUST", WIRING, "use appropriate wire gauge per Table 4-3", demand=["JUDGED"],
  when=["INSPECTION"], rows=[REQ_R47])
S("st.r48-1", "R48", "Branch circuits may include intermediate elements such as COTS connectors, splices, COTS flexible/rolling/sliding contacts, and COTS slip rings, as long as the entire electrical pathway is via appropriately gauged/rated elements.",
  "MUST", WIRING, "rate intermediate branch elements", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R48])
S("st.r49-1", "R49", "All non-SIGNAL LEVEL wiring with a constant polarity (i.e., except for outputs of relay modules, motor controllers, or sensor outputs) shall be color-coded as follows:",
  "MUST", WIRING, "color code constant-polarity wiring", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R49])
S("st.r50-1", "R50", "The only power regulating devices for actuators permitted on the ROBOT include:",
  "ONLY_THESE", ROBOT, "use only legal power regulating devices", among=[PWR_REG],
  when=["INSPECTION"], rows=[PWR_REG, MC_JAG, MC_VIC, MC_VEX29, RELAY_SPIKE, NI_9472, REQ_R50])
S("st.r51-1", "R51", "Each power regulating device may control electrical loads per Table 4-4.",
  "MUST", PWR_REG, "pair loads per Table 4-4", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R51])
S("st.r52-1", "R52", "Servos must be directly connected to the PWM ports on the Digital Sidecar. They must not be connected to motor controllers or relay modules.",
  "MUST", SERVO, "connect servos directly to DSC PWM", object=[DSC], demand=["JUDGED"],
  when=["INSPECTION"], rows=[SERVO, REQ_R52])
S("st.r53-1", "R53", "CUSTOM CIRCUITS shall not directly alter the power pathways between the ROBOT battery, PD Board, motor controllers, relays, motors, or other elements of the ROBOT control system",
  "MUST_NOT", CUSTOM_CIRCUIT, "alter main power pathways", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R53])

# R54-R73 (Control, Command & Signals)
REQ_R54 = req("req.r54", "one cRIO with image FRC_2014_v52", (SRC["R54"],), ROBOT, Must.MUST,
              involves=(own(CRIO),), when=(INSPECT,))
REQ_R55 = req("req.r55", "one D-Link DAP-1522 rev B Wireless Bridge", (SRC["R55"],), ROBOT, Must.MUST,
              involves=(own(WIRELESS_BRIDGE),), when=(INSPECT,))
REQ_R56 = req("req.r56", "DAP-1522 connected to cRIO port 1", (SRC["R56"],), WIRELESS_BRIDGE, Must.MUST,
              involves=(own(CRIO),), when=(INSPECT,))
REQ_R57 = req("req.r57", "no UDP 1100-1200 except 1130 and 1140", (SRC["R57"],), CUSTOM_CIRCUIT, Must.MUST_NOT,
              when=(INSPECT, WMATCH))
LIM_R58_BW = lim("limit.r58-bw", "robot-DS bandwidth", (SRC["R58"],), ROBOT, Measure.DATA_RATE,
                 most=DataRate(7, "Mbit/s"), when=(WMATCH,), judged_by=FSYS)
REQ_R59 = req("req.r59", "cRIO/DS/Bridge set to team number", (SRC["R59"],), CRIO, Must.MUST, when=(INSPECT,))
REQ_R60 = req("req.r60", "signals originate from OPERATOR CONSOLE", (SRC["R60"],), ROBOT, Must.MUST,
              involves=(own(OP_CONSOLE),), when=(WMATCH,))
REQ_R61 = req("req.r61", "no unauthorized wireless communication", (SRC["R61"],), ROBOT, Must.MUST_NOT,
              when=(INSPECT, WMATCH))
REQ_R62 = req("req.r62", "Wireless Bridge lights visible", (SRC["R62"],), WIRELESS_BRIDGE, Must.MUST, when=(INSPECT,))
REQ_R63 = req("req.r63", "at least one RSL visible and solid-wired", (SRC["R63"],), RSL, Must.MUST,
              involves=(own(DSC), own(CRIO)), when=(INSPECT,))
REQ_R64 = req("req.r64", "control system devices not tampered with", (SRC["R64"],), CONTROL_DEVICES, Must.MUST_NOT,
              when=(INSPECT,))
REQ_R65 = req("req.r65", "no 12V/relay/MC outputs into breakouts/DSC", (SRC["R65"],), WIRING, Must.MUST_NOT,
              involves=(own(ANALOG_BREAKOUT), own(SOLENOID_BREAKOUT), own(DSC)), when=(INSPECT,))
REQ_R66 = req("req.r66", "relays, servos, PWM MCs driven by cRIO via DSC", (SRC["R66"],), PWR_REG, Must.MUST,
              involves=(own(DSC), own(CRIO)), when=(INSPECT,))
REQ_R67 = req("req.r67", "Jaguar PWM or CAN-bus exclusive configuration", (SRC["R67"],), MC_JAG, Must.MUST,
              when=(INSPECT,))
REQ_R68 = req("req.r68", "CAN-bus connected through cRIO", (SRC["R68"],), MC_JAG, Must.MUST,
              involves=(own(CRIO),), when=(INSPECT,))
LIM_R69_8 = lim("limit.r69-8slot", "Solenoid Breakout load (8-slot cRIO)", (SRC["R69"],), SOLENOID_BREAKOUT,
                Measure.POWER, most=Power(16, "W"), when=(INSPECT,))
LIM_R69_4 = lim("limit.r69-4slot", "Solenoid Breakout load (4-slot cRIO)", (SRC["R69"],), SOLENOID_BREAKOUT,
                Measure.POWER, most=Power(21, "W"), when=(INSPECT,))
REQ_R70 = req("req.r70", "battery voltage reporting via NI 9201", (SRC["R70"],), ANALOG_BREAKOUT, Must.MUST,
              involves=(own(CRIO), own(PD_BOARD)), when=(INSPECT,))
REQ_R71 = req("req.r71", "allowed CUSTOM CIRCUIT output connections", (SRC["R71"],), CUSTOM_CIRCUIT, Must.MUST,
              when=(INSPECT,))
REQ_R72 = req("req.r72", "motor/PWM noise filter specifications", (SRC["R72"],), WIRING, Must.MUST, when=(INSPECT,))
REQ_R73 = req("req.r73", "RF-broadcasting decorations approved by FIRST", (SRC["R73"],), ROBOT_PART_GENERIC,
              Must.MUST, when=(INSPECT,))

for _r, _obj, _txt, _row in (
    ("R54", [CRIO], "ROBOTS must be controlled via one (1) programmable National Instruments cRIO", [REQ_R54]),
    ("R55", [WIRELESS_BRIDGE], "One (1) D-Link Wireless Bridge (P/N: DAP-1522), hardware revision B, is the only permitted device for communicating to and from the ROBOT during the MATCH.", [REQ_R55]),
    ("R56", [CRIO], "The DAP-1522 Wireless Bridge must be connected to the cRIO Ethernet port 1", [REQ_R56]),
    ("R59", [], "The cRIO, Driver Station software, and Wireless Bridge must be configured to correspond to the correct Team number", [REQ_R59]),
    ("R60", [OP_CONSOLE], "All signals must originate from the OPERATOR CONSOLE and be transmitted to the ROBOT via the ARENA Ethernet network.", [REQ_R60]),
    ("R62", [], "The Wireless Bridge must be mounted on the ROBOT such that the diagnostic lights are visible to ARENA personnel.", [REQ_R62]),
    ("R63", [DSC, CRIO], "ROBOTS must use at least one (1) diagnostic ROBOT Signal Light (RSL)", [RSL, REQ_R63]),
    ("R66", [DSC, CRIO], "Every relay module, servo, and PWM motor controller shall be connected to a corresponding port on a Digital Sidecar and be controlled by signals provided from the cRIO.", [DSC, REQ_R66]),
    ("R67", [], "Each Jaguar must be controlled with signal inputs sourced from the cRIO and passed via either a connected PWM cable or a CAN-bus connection.", [REQ_R67]),
    ("R68", [CRIO], "If CAN-bus communication is used, the CAN-bus must be connected to the cRIO", [REQ_R68]),
    ("R70", [CRIO, PD_BOARD], "Control System pieces must be configured to report the ROBOT’S battery voltage.", [ANALOG_BREAKOUT, REQ_R70]),
    ("R71", [], "All outputs from CUSTOM CIRCUITS shall connect to only the following:", [REQ_R71]),
    ("R72", [], "Acceptable signal filters must be fully insulated and must be one of the following:", [REQ_R72]),
    ("R73", [], "Any decorations that involve broadcasting a signal to/from the ROBOT, such as remote cameras, must be approved by FIRST", [REQ_R73]),
):
    S(f"st.{_r.lower()}-1", _r, _txt, "MUST", _row[-1].actor, _row[-1].label, object=_obj, demand=["JUDGED"],
      when=["INSPECTION"], rows=_row)
for _r, _txt, _row in (
    ("R57", "Ethernet-connected COTS devices or CUSTOM CIRCUITS may connect to any remaining Ethernet port but must not transmit or receive UDP packets using ports 1100-1200 with the exception of ports 1130 and 1140.", [REQ_R57]),
    ("R61", "No form of wireless communication shall be used to communicate to, from, or within the ROBOT, except those required per R55 and R60", [REQ_R61]),
    ("R64", "The Driver Station software, cRIO, Power Distribution Board, Digital Sidecars, Analog Breakouts, Solenoid Breakouts, RSL, 120A breaker, motor controllers, relay modules, Wireless Bridge, 12VDC-5VDC converter, and batteries shall not be tampered with, modified, or adjusted in any way", [CONTROL_DEVICES, REQ_R64]),
    ("R65", "Neither 12VDC power nor relay module or motor controller outputs may be connected to the Analog/Solenoid Breakout Boards or the Digital Sidecar", [REQ_R65]),
):
    S(f"st.{_r.lower()}-1", _r, _txt, "MUST_NOT", _row[-1].actor, _row[-1].label, demand=["JUDGED"],
      when=["INSPECTION"], rows=_row)
S("st.r58-1", "R58", "B. Bandwidth: no more than 7 Mbits/second.", "MUST", ROBOT, "bound bandwidth",
  measure="DATA_RATE", number=num(None, "7", "Mbit/s"), when=["WHOLE_MATCH"], rows=[LIM_R58_BW])
S("st.r69-1", "R69", "loads on each Solenoid Breakout shall not cumulatively exceed 16W if using the cRIO-FRC (8-slot) and 21W if using the cRIO-FRC II (4-slot).",
  "MUST", SOLENOID_BREAKOUT, "bound solenoid breakout power (8-slot)", measure="POWER",
  number=num(None, "16", "W"), when=["INSPECTION"], rows=[SOLENOID_BREAKOUT, LIM_R69_8])
S("st.r69-2", "R69", "21W if using the cRIO-FRC II (4-slot).", "MUST", SOLENOID_BREAKOUT,
  "bound solenoid breakout power (4-slot)", measure="POWER", number=num(None, "21", "W"),
  when=["INSPECTION"], rows=[LIM_R69_4])

# R74-R90 (Pneumatics)
REQ_R74 = req("req.r74", "only permitted pneumatic parts", (SRC["R74"],), ROBOT, Must.ONLY_THESE,
              among=(PNEUMATIC_ITEM,), when=(INSPECT,))
LIM_R75 = lim("limit.r75", "pneumatic component rating min 125 psi", (SRC["R75"],), PNEUMATIC_ITEM,
              Measure.PRESSURE, least=Pressure(125, "psi"), basis=MAKER, when=(INSPECT,))
REQ_R76 = req("req.r76", "pneumatic components unaltered", (SRC["R76"],), PNEUMATIC_ITEM, Must.MUST_NOT,
              when=(INSPECT,))
LIM_R77_SOL = lim("limit.r77-solenoid-port", "solenoid valve port max 1/8 in NPT", (SRC["R77"],), SOLENOID_VALVE,
                  Measure.DIAMETER, most=L(Fraction(1, 8), "in"), when=(INSPECT,))
LIM_R77_TUBE = lim("limit.r77-tubing-id", "pneumatic tubing max 0.160 in ID", (SRC["R77"],), PNEUMATIC_TUBING,
                   Measure.DIAMETER, most=L(Fraction(160, 1000), "in"), when=(INSPECT,))
REQ_R78 = req("req.r78", "required pneumatic circuit components", (SRC["R78"],), PNEUMATIC_ITEM, Must.MUST,
              when=(INSPECT,))
LIM_R79_QTY = lim("limit.r79-qty", "exactly one compressor", (SRC["R79"],), COMPRESSOR, Measure.COUNT,
                  least=C(1), most=C(1), per=(Per.EACH_ROBOT,), when=(INSPECT,))
LIM_R79_FLOW = lim("limit.r79-flow", "compressor max 1.05 cfm", (SRC["R79"],), COMPRESSOR, Measure.FLOW,
                   most=Flow(Fraction(105, 100), "cfm"), basis=MAKER, when=(INSPECT,))
REQ_R80 = req("req.r80", "off-board compressor powered/controlled by ROBOT", (SRC["R80"],), COMPRESSOR,
              Must.MUST, when=(INSPECT,))
LIM_R81 = lim("limit.r81", "stored air pressure max 120 psi", (SRC["R81"],), PNEUMATIC_ITEM, Measure.PRESSURE,
              most=Pressure(120, "psi"), when=(INSPECT, WMATCH))
LIM_R82 = lim("limit.r82", "working air pressure max 60 psi", (SRC["R82"], SRC["R77"]), REGULATOR, Measure.PRESSURE,
              most=Pressure(60, "psi"), when=(INSPECT, WMATCH))
REQ_R83 = req("req.r83", "allowed high-pressure circuit items", (SRC["R83"],), PNEUMATIC_ITEM, Must.MUST,
              when=(INSPECT,))
REQ_R84 = req("req.r84", "visible stored and working pressure gauges", (SRC["R84"],), GAUGE_STORED, Must.MUST,
              involves=(own(GAUGE_WORKING),), when=(INSPECT,))
REQ_R85 = req("req.r85", "off-board compressor component placement", (SRC["R85"],), COMPRESSOR, Must.MUST,
              when=(INSPECT,))
REQ_R86 = req("req.r86", "off-board regulator allows only 60 psi on-board", (SRC["R86"],), REGULATOR, Must.MUST,
              when=(INSPECT,))
REQ_R87 = req("req.r87", "relief valve attached directly to compressor", (SRC["R87"],), RELIEF_VALVE, Must.MUST,
              involves=(own(COMPRESSOR),), when=(INSPECT,))
REQ_R88 = req("req.r88", "pressure switch wired to DSC and cRIO", (SRC["R88"],), PRESSURE_SWITCH, Must.MUST,
              involves=(own(DSC), own(CRIO)), when=(INSPECT,))
REQ_R89 = req("req.r89", "accessible manual pressure vent plug", (SRC["R89"],), VENT_PLUG, Must.MUST, when=(INSPECT,))
REQ_R90 = req("req.r90", "multiple valve outputs not plumbed together", (SRC["R90"],), SOLENOID_VALVE,
              Must.MUST_NOT, when=(INSPECT,))

S("st.r74-1", "R74", "no pneumatic parts other than those explicitly permitted in Section 4.10: Pneumatic System may be used on the ROBOT.",
  "ONLY_THESE", ROBOT, "use only permitted pneumatic parts", among=[PNEUMATIC_ITEM],
  when=["INSPECTION"], rows=[PNEUMATIC_ITEM, REQ_R74])
S("st.r75-1", "R75", "All pneumatic items must be COTS pneumatic devices rated by their manufacturers for working pressure of at least 125psi",
  "MUST", PNEUMATIC_ITEM, "min 125 psi working pressure rating", measure="PRESSURE",
  number=num("125", None, "psi"), when=["INSPECTION"], rows=[LIM_R75])
S("st.r76-1", "R76", "All pneumatic COMPONENTS must be used in their original, unaltered condition.",
  "MUST_NOT", PNEUMATIC_ITEM, "alter pneumatic components", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R76])
S("st.r77-1", "R77", "C. Solenoid valves with a maximum 1/8 in. NPT port diameter", "MUST", SOLENOID_VALVE,
  "bound solenoid valve port diameter", measure="DIAMETER", number=num(None, "1/8", "in"),
  when=["INSPECTION"], rows=[SOLENOID_VALVE, LIM_R77_SOL])
S("st.r77-2", "R77", "E. Additional pneumatic tubing, with a maximum 0.160 in. inside diameter", "MUST",
  PNEUMATIC_TUBING, "bound tubing ID", measure="DIAMETER", number=num(None, "0.160", "in"),
  when=["INSPECTION"], rows=[PNEUMATIC_TUBING, LIM_R77_TUBE])
S("st.r77-3", "R77", "G. Pressure regulators with a maximum outlet pressure of no more than 60 psi", "MUST",
  REGULATOR, "bound regulator outlet pressure", measure="PRESSURE", number=num(None, "60", "psi"),
  object=[REGULATOR], when=["INSPECTION"], rows=[LIM_R82])
S("st.r78-1", "R78", "If pneumatic COMPONENTS are used, the following items are required as part of the pneumatic circuit",
  "MUST", PNEUMATIC_ITEM, "include required pneumatic components", demand=["JUDGED"],
  when=["INSPECTION"], rows=[COMPRESSOR, RELIEF_VALVE, PRESSURE_SWITCH, VENT_PLUG, GAUGE_STORED, GAUGE_WORKING, REQ_R78])
S("st.r79-1", "R79", "Compressed air on the ROBOT must be provided by one and only one compressor.", "MUST",
  COMPRESSOR, "exactly one compressor", measure="COUNT", number=num("1", "1", "items"),
  when=["INSPECTION"], rows=[LIM_R79_QTY])
S("st.r79-2", "R79", "Compressor specifications may not exceed nominal 12VDC, 1.05 cfm flow rate.", "MUST",
  COMPRESSOR, "bound compressor flow rate", measure="FLOW", number=num(None, "1.05", "cfm"),
  when=["INSPECTION"], rows=[LIM_R79_FLOW])
S("st.r80-1", "R80", "Off-board compressors are permitted, however the compressor must be controlled and powered by the ROBOT.",
  "MUST", COMPRESSOR, "power and control off-board compressor from robot", demand=["JUDGED"],
  when=["INSPECTION"], rows=[REQ_R80])
S("st.r81-1", "R81", "“Stored” air pressure on the ROBOT must be no greater than 120 psi.", "MUST", PNEUMATIC_ITEM,
  "bound stored air pressure", measure="PRESSURE", number=num(None, "120", "psi"),
  when=["INSPECTION", "WHOLE_MATCH"], rows=[LIM_R81])
S("st.r82-1", "R82", "“Working” air pressure on the ROBOT must be no greater than 60 psi", "MUST", REGULATOR,
  "bound working air pressure", measure="PRESSURE", number=num(None, "60", "psi"),
  when=["INSPECTION", "WHOLE_MATCH"], rows=[LIM_R82])
for _r, _txt, _row in (
    ("R83", "Only the compressor, relief valve (P/N: 16-004-011), pressure switch, pressure vent plug, pressure gauge, storage tanks, tubing, pressure transducers, and connecting fittings may be in the high-pressure pneumatic circuit upstream from the regulator.", REQ_R83),
    ("R84", "Pressure gauges must be placed in easily visible locations upstream and downstream of the regulator", REQ_R84),
    ("R85", "If the compressor is not included on the ROBOT (under the provisions of Rule R79), the “Working” Pressure Regulator, ”Stored” Pressure Gauge, and pressure switch may be located on-board (Figure 4- 16) or off-board (Figure 4-17)", REQ_R85),
    ("R86", "If the regulator is kept off-board the ROBOT with the compressor, then only low-pressure (60 psi or less) “working” air can be stored on the ROBOT.", REQ_R86),
    ("R87", "The relief valve must be attached directly to the compressor or attached by legal fittings connected to the compressor output port.", REQ_R87),
    ("R88", "The pressure switch requirements are:", REQ_R88),
    ("R89", "The pressure vent plug must be:", REQ_R89),
):
    S(f"st.{_r.lower()}-1", _r, _txt, "MUST", _row.actor, _row.label, demand=["JUDGED"], when=["INSPECTION"], rows=[_row])
S("st.r90-1", "R90", "The outputs from multiple valves may not be plumbed together.", "MUST_NOT", SOLENOID_VALVE,
  "plumb multiple valve outputs together", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R90])

# R91-R95 (Operator Console)
REQ_R91 = req("req.r91", "Driver Station software rev 01.04.14.00 or newer", (SRC["R91"],), OP_CONSOLE,
              Must.MUST, when=(INSPECT,))
REQ_R92 = req("req.r92", "visible Driver Station diagnostic display", (SRC["R92"],), OP_CONSOLE, Must.MUST,
              when=(INSPECT, WMATCH))
REQ_R93 = req("req.r93", "FMS Ethernet connected directly to DS device", (SRC["R93"],), OP_CONSOLE, Must.MUST,
              when=(INSPECT,))
LIM_R94_L = lim("limit.r94-length", "OPERATOR CONSOLE max length", (SRC["R94"],), OP_CONSOLE, Measure.LENGTH,
                most=L(60, "in"), when=(INSPECT,))
LIM_R94_D = lim("limit.r94-depth", "OPERATOR CONSOLE max depth", (SRC["R94"],), OP_CONSOLE, Measure.DEPTH,
                most=L(14, "in"), when=(INSPECT,))
REQ_R95 = req("req.r95", "no unauthorized wireless on OPERATOR CONSOLE", (SRC["R95"],), OP_CONSOLE, Must.MUST_NOT,
              when=(INSPECT, WMATCH))

S("st.r91-1", "R91", "The Driver Station software provided on the Kit of Parts website is the only application permitted to specify and communicate the operating mode",
  "MUST", OP_CONSOLE, "use official Driver Station software", demand=["JUDGED"],
  when=["INSPECTION"], rows=[OP_CONSOLE, REQ_R91])
S("st.r92-1", "R92", "The OPERATOR CONSOLE must include a graphic display to present the Driver Station disgnostic information.",
  "MUST", OP_CONSOLE, "include visible diagnostic display", demand=["JUDGED"],
  when=["INSPECTION", "WHOLE_MATCH"], rows=[REQ_R92])
S("st.r93-1", "R93", "Devices hosting the Driver Station software may only interface with the Field Management System (FMS) via the Ethernet cable provided at the PLAYER STATION",
  "MUST", OP_CONSOLE, "connect directly to FMS Ethernet", demand=["JUDGED"], when=["INSPECTION"], rows=[REQ_R93])
S("st.r94-1", "R94", "The OPERATOR CONSOLE must not exceed 60 in. long by 14 in. deep", "MUST", OP_CONSOLE,
  "bound operator console length", measure="LENGTH", number=num(None, "60", "in"),
  when=["INSPECTION"], rows=[LIM_R94_L])
S("st.r94-2", "R94", "14 in. deep", "MUST", OP_CONSOLE, "bound operator console depth", measure="DEPTH",
  number=num(None, "14", "in"), when=["INSPECTION"], rows=[LIM_R94_D])
S("st.r95-1", "R95", "Other than the system provided by the ARENA, no other form of wireless communications shall be used to communicate to, from, or within the OPERATOR CONSOLE.",
  "MUST_NOT", OP_CONSOLE, "use unauthorized wireless", demand=["JUDGED"],
  when=["INSPECTION", "WHOLE_MATCH"], rows=[REQ_R95])

# T22 (Special Equipment in ALLIANCE STATION)
REQ_T22 = req("req.t22", "only permitted ALLIANCE STATION equipment", (SRC["T22"],), TEAM_MEMBER, Must.ONLY_THESE,
              among=(STATION_EQUIP,), when=(MSTART, WMATCH))
S("st.t22-1", "T22", "The only equipment, provided it does not jam or interfere with the remote sensing capabilities of another Team",
  "ONLY_THESE", TEAM_MEMBER, "bring only permitted equipment into alliance station", among=[STATION_EQUIP],
  when=["MATCH_START", "WHOLE_MATCH"], rows=[STATION_EQUIP, REQ_T22])

# Keep ELEC_SOLENOID and helper lists referenced at top level
EXTRA_ROWS = [ELEC_SOLENOID, MOTOR_THINGS, MOTOR_LIMITS, BRANCH_ROWS]

# READING: Map section/rule-wide statements to all rows citing them for exact traceability.
# Glossary (6.1), Scoring (3.1.4, Table 3-2, 5.3.3), Penalty (Table 3-1), and Table 4-1/4-2/4-4 links.
S("st.6.1-2", "6.1", "ALLIANCE: a set of up to four (4) Teams who play AERIAL ASSIST together.", "IS", "",
  "glossary definitions for named field, piece, robot, and zone terms", scope="COVERED", rows=[])
for _sid, _key in (
    ("st.6.1-2", "6.1"), ("st.table-3-2-1", "Table 3-2"), ("st.table-3-1-1", "Table 3-1"),
    ("st.3.1.4-2", "3.1.4"), ("st.5.3.3-1", "5.3.3"), ("st.r29-1", "R29"), ("st.r46-1", "R46"),
    ("st.r51-1", "R51"), ("st.table-4-1-1", "Table 4-1"), ("st.table-4-2-1", "Table 4-2"),
    ("st.g5-1", "G5"), ("st.g9-1", "G9"), ("st.g39-1", "G39"), ("st.r19-1", "R19"),
    ("st.r31-1", "R31"), ("st.r42-1", "R42"), ("st.r44-1", "R44"), ("st.r65-1", "R65"),
    ("st.r77-1", "R77"), ("st.r78-1", "R78"), ("st.r84-1", "R84"),
):
    CITING[_sid] = _key

# Background/descriptive paragraphs in cited sections (reviewed individually in Pass 7/10 UNQUOTED audit).
for _sec_key, _bg_quote in (
    ("2.2.1", "The ALLIANCE WALLS are 6 ft. 6 in. high ... The GUARDRAIL is a system ... Four (4) gates in the GUARDRAIL ... The HUMAN PLAYER BARRIER is a system"),
    ("2.2.2", "FIELD markings are shown in Figure 2-3"),
    ("2.2.3", "outside edge of each HIGH GOAL is semi-circular ... Horizontal pipes are installed ... The perimeter of each HIGH GOAL is surrounded ... A.The perimeter of a HOT GOAL ... B.The inside third ... C.The inside two-thirds ... (2) ASSISTS. ... D.The full GOAL perimeters ... The back of each HIGH GOAL ... Each ALLIANCE has two (2) LOW GOALS"),
    ("2.2.4", "Before the MATCH starts and throughout TELEOP ... The static VISION TARGET is mounted ... The retro-reflective material on the dynamic VISION TARGET"),
    ("2.2.5", "There are two (2) TRUSS POLES mounted ... Stack lights, one of each ALLIANCE color"),
    ("2.2.6", "Each ALLIANCE has a PEDESTAL used to stage ... Each ALLIANCE STATION has one (1) flat panel display"),
    ("2.2.8", "Each PLAYER STATION also includes a single 120VAC ... There is no longer a Classmate ... Emergency Stop (E-Stop) buttons ... Each PLAYER STATION includes one (1) Phillips ... During the MATCH, the string indicates ... POSSESSION. Each string is segmented ... Once plugged in to the Field Management System ... This port is typically used for camera data from the cRIO ... camera is connected to port 2 ... SmartDashboard, bidirectional ... Teams may use these ports as they wish"),
    ("3.1.2", "BALLS that are ejected from gameplay ... If the Head Ref determines that a BALL is damaged ... If an ALLIANCE’S BALL becomes stuck ... ALLIANCE has not yet begun a CYCLE ... If an ALLIANCE’S BALL becomes stuck in or permanently trapped by an opposing ... If a BALL becomes stuck on the TRUSS"),
    ("3.1.4", "For BALLS with which the ALLIANCE started the MATCH ... Points are awarded once per CYCLE ... A BALL is considered SCORED in an ALLIANCE’S GOAL if ... A.a ROBOT causes one (1) ... opening(s) of one (1) ... B.the ALLIANCE ROBOT last in contact ... HIGH GOALS, and ... C.the BALL is not in contact ... A CYCLE is the series of events ... The Red ALLIANCE’S eight (8) GOAL openings ... An opponent ROBOT that contacts ... A CATCH occurs when a BALL SCORED ... An ALLIANCE receives CATCH points only ... TRUSS SCORE. This means that an ALLIANCE ... Base point values are as follows: ... ASSISTS are earned when a unique ... ALLIANCEs earn one bonus for each BALL ... Each pair of an ALLIANCE’S LOW and HIGH GOALS are sequentially HOT for five (5) seconds during AUTO ... Cumulative point values are included in Table 3-2. ... LOW GOAL161111131 ... HIGH GOAL101520102040 ... As competition at the FIRST Championship"),
    ("5.3.3", "Qualification Points are awarded to each eligible Team ... Exceptions to these scenarios are as follows: ... D.A SURROGATE receives zero ... Qualification MATCHES, Teams may be individually DISQUALIFIED ... The total number of Qualification Points earned"),
    ("5.5.4", "A YELLOW or RED CARD is indicated ... Once a Team receives a YELLOW or RED CARD ... Examples of egregious behavior ... YELLOW CARDS do not carry forward ... If a Team receives a RED CARD during the Elimination MATCHES"),
):
    S(f"st.{_sec_key}-bg", _sec_key, _bg_quote, "IS", "",
      f"descriptive and background paragraphs in Section {_sec_key}", scope="OUT_NOT_A_RULE",
      consequence={"kind": "NONE", "words": ""})

# Drawing sources (read_from IMAGE: numbers and short BOM labels only, FE-00037 Rev B)
S("st.fe-00037-sheet-2-1", "FE-00037 sheet 2", FE_2.quote, "IS", FIELD_ELEMENTS,
  "drawn field assembly BOM labels", read_from="IMAGE", rows=[FIELD_ELEMENTS])
S("st.fe-00037-sheet-3-1", "FE-00037 sheet 3", FE_3.quote, "IS", FIELD,
  "drawn field overall length and truss reference", read_from="IMAGE", rows=[DIM_FIELD_DEPTH])
S("st.fe-00037-sheet-4-1", "FE-00037 sheet 4", FE_4.quote, "IS", TRUSS,
  "drawn high goal, low goal, truss, and vision target dimensions", read_from="IMAGE",
  rows=[HIGH_GOAL, LOW_GOAL, VISION_TARGET, DIM_TRUSS_BOTTOM, DIM_TRUSS_TOP])
S("st.fe-00037-sheet-5-1", "FE-00037 sheet 5", FE_5.quote, "IS", ZONE_BLUE,
  "drawn field tape layout and zone dimensions", read_from="IMAGE",
  rows=[ZONE_BLUE, ZONE_WHITE, ZONE_RED, ZONE_GOALIE, ZONE_HP_AREA])
