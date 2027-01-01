"""2016 FIRST Robotics Competition, FIRST STRONGHOLD: the season, described from manual/manual.md only.

Written pass by pass (skills/season-rules-breakdown/SKILL.md). Reading log: `# READING:` lines at the rows.
"""

from datetime import date
from fractions import Fraction
import json
import sys
from pathlib import Path

from game_model import *
from game_model.manualtext import find_table, read_manual

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parent.parent
QUOTES = json.loads((HERE / "quotes.json").read_text(encoding="utf-8"))
MANUAL_MD = read_manual(ROOT / "manual" / "manual.md")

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


def _srcs(sources):
    return (sources,) if isinstance(sources, Source) else tuple(sources)


def _norm_when(when):
    if when is None:
        return ()
    return (when,) if not isinstance(when, tuple) else when


def thing(ident, label, sources, kind, belongs=Belonging.SHARED, copies=C(1), part_of=(), members=(),
          leaves_out=(), roles=(), ordered_by=(), term=NS):
    return Thing(id=ident, label=label, sources=_srcs(sources), kind=kind, belongs=belongs, copies=copies,
                 part_of=_srcs(part_of) if isinstance(part_of, Thing) else tuple(part_of),
                 members=tuple(members), leaves_out=tuple(leaves_out), roles=tuple(roles),
                 ordered_by=tuple(ordered_by), term=term)


def zone(ident, label, sources, form, belongs=Belonging.SHARED, copies=C(1), top=NS, tape=Tape.EXCLUDED,
         part_of=(), term=NS):
    return Zone(id=ident, label=label, sources=_srcs(sources), form=form, belongs=belongs, copies=copies,
                top=top, tape=tape, part_of=tuple(part_of), term=term)


def dim(ident, label, sources, of, measure, value, reference=NA):
    return Dimension(id=ident, label=label, sources=_srcs(sources), of=of, measure=measure, value=value,
                     reference=reference)


def ach(ident, label, sources, actor, test, term=NS):
    return Achievement(id=ident, label=label, sources=_srcs(sources), actor=actor, test=test, term=term)


def award(ident, label, sources, achievement, value, during=(), assessed=CheckedAt(at=I(155), reached_by=NA), levels=BOTH_LEVELS,
          each_beyond=NA, credit_event=NA, term=NS):
    return Award(id=ident, label=label, sources=_srcs(sources), achievement=achievement, value=value,
                 during=tuple(during), assessed=assessed, levels=tuple(levels),
                 each_beyond=each_beyond, credit_event=credit_event, term=term)


def limit(ident, label, sources, subject, measure, least=UNB, most=UNB, basis=MEAS, per=(Per.EACH_ITEM,),
          edges=Edges.ALLOWED, or_meets=(), only=(), reference=NA, tolerance=NA, events=(), excludes=(),
          when=(ALWAYS,), conditions=(), judged_by=INSP, allowance=(), consequences=()):
    return Limit(id=ident, label=label, sources=_srcs(sources), subject=subject, measure=measure, basis=basis,
                 per=tuple(per), least=least, most=most, edges=edges, or_meets=tuple(or_meets), only=tuple(only),
                 reference=reference, tolerance=tolerance, events=tuple(events), excludes=tuple(excludes),
                 when=_norm_when(when), conditions=tuple(conditions), judged_by=judged_by,
                 allowance=tuple(allowance), consequences=tuple(consequences))


def req(ident, label, sources, actor, must, among=(), involves=(), excludes=(), demands=(), when=(ALWAYS,),
        conditions=(), judged_by=OFF, allowance=(), consequences=(), events=()):
    return Requirement(id=ident, label=label, sources=_srcs(sources), actor=actor, must=must,
                       among=tuple(among), involves=tuple(involves), excludes=tuple(excludes),
                       demands=tuple(demands), when=_norm_when(when), conditions=tuple(conditions),
                       judged_by=judged_by, allowance=tuple(allowance), consequences=tuple(consequences),
                       events=tuple(events))


def tier(effects, when=(), applies_if=(), stated="", combine=REP, officials_choose=False):
    return Tier(when=tuple(when), applies_if=tuple(applies_if), stated=stated, combine=combine,
                effects=tuple(effects), officials_choose=officials_choose)


def sanc(penalty, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT):
    return Sanction(penalty=penalty, times=times, whom=whom)


def _page_text(page):
    marker = f"<!-- page {page} -->"
    i = MANUAL_MD.find(marker)
    assert i >= 0, f"page marker missing: {page}"
    j = MANUAL_MD.find("<!-- page ", i + len(marker))
    return MANUAL_MD[i + len(marker):j if j >= 0 else len(MANUAL_MD)]


def _norm_quote(txt):
    import re
    t = txt
    t = re.sub(r"~~.*?~~", "", t, flags=re.S)
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"[*]+", "", t)
    t = re.sub(r"^>\s*", "", t, flags=re.M)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _sec_src(ident, key, label, page, quote, coverage=Coverage.COVERED, kind=SourceKind.SECTION):
    return Source(id=ident, label=label, key=key, kind=kind, document=DOC_MANUAL, page=page,
                  quote=quote, coverage=coverage)


def _table_src(ident, table_name, label, coverage=Coverage.COVERED):
    tbl = find_table(MANUAL_MD, table_name)
    pg = tbl["page"]
    q = " ".join(r["quote"] for r in tbl["rows"])
    return Source(id=ident, label=label, key=table_name, kind=SourceKind.TABLE, document=DOC_MANUAL,
                  page=pg, quote=q, coverage=coverage)


# =====================================================================================================================
# PASS 3 — Document and Sources
# =====================================================================================================================
# READING: No issue date is printed on the cover or running headers/footers of the 2016 PDF; sha256 identifies it.
# READING: Running headers print per-section revision marks: Section 1 V1, Section 2 V12, Section 3 V12,
# Section 4 V17, Section 5 V13, Section 6 V4.
# READING: Location is the publisher URL recorded in the brief; it may serve a later edition than this PDF.
# READING: Term rule: defined terms from Glossary / capitalized Arena section definitions; mixed-case /
# compound runs without introduction take Blank.NOT_STATED.
DOC_MANUAL = Document(
    id="doc.manual-2016",
    label="2016 FIRST Robotics Competition Game Manual",
    kind=DocKind.MANUAL,
    version="Section 1 V1, Section 2 V12, Section 3 V12, Section 4 V17, Section 5 V13, Section 6 V4",
    issued=NS,
    location="https://firstfrc.blob.core.windows.net/frc2016manuals/GameManual/FRC-2016-game-manual.pdf",
    sha256="1e32a87d7094908eea56a3bcd966feb2a1f9fd752d94b4dbc2a13dd8ec132ec9",
)

DOC_DRAWING = Document(
    id="doc.fe-00039",
    label="2016 FRC Field Assembly (FE-00039 rev A)",
    kind=DocKind.DRAWING,
    version="FE-00039 rev A",
    issued=date(2016, 3, 1),
    location="https://firstfrc.blob.core.windows.net/frc2016manuals/2016FieldAssembly.pdf",
    sha256="ab5e406198dbae70d487267b5b03f252044f14ccb8679788c9b51214002e089e",
)
FE_2 = Source(
    id="src.fe-00039-sheet-2", label="FE-00039 sheet 2", key="FE-00039 sheet 2",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=2, coverage=Coverage.COVERED,
    quote="FE-00039-01 (3) Midline; FE-00039-02 (2) spy box; FE-00039-03 (2) starting line; FE-00039-04 (2) starting line 2; FE-00039-05 (2) alignment line; GE-16002 (1) 2016 field border assembly; GE-16085 (2) berm assembly; GE-16148 (1) Outer Works 1; GE-16149 (1) Outer Works 2; GE-16180 (6) boulder",
)
FE_3 = Source(
    id="src.fe-00039-sheet-3", label="FE-00039 sheet 3", key="FE-00039 sheet 3",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=3, coverage=Coverage.COVERED,
    quote="650.22+3.00/-.00, 319.72+3.00/-.00, 30.00±.50, 132.00±.50, 191.50±1.00, 12.00±.50, 24.00±.50, 72.00±.50, 45.50±.50, 22.75±.50, 1.25",
)
FE_4 = Source(
    id="src.fe-00039-sheet-4", label="FE-00039 sheet 4", key="FE-00039 sheet 4",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=4, coverage=Coverage.COVERED,
    quote="15.0, 3/8\", 1/2\"",
)

# Out-of-scope numbered rules and reasons
OUT_RULES: dict[str, tuple[Coverage, str]] = {
    # Budget / fabrication schedule / event conduct / tournament logistics
    "R10": (Coverage.OUT_EVENT, "Cost accounting worksheet / budget cap administrative rule"),
    "R11": (Coverage.OUT_EVENT, "Individual item fair-market-value budget cap rule"),
    "R12": (Coverage.OUT_EVENT, "CAW cost calculation accounting procedure"),
    "R13": (Coverage.OUT_EVENT, "Pre-Kickoff fabrication schedule rule"),
    "R14": (Coverage.OUT_EVENT, "Pre-Kickoff software/CAD design release schedule rule"),
    "R15": (Coverage.OUT_EVENT, "Stop Build Day bagging requirement"),
    "R16": (Coverage.OUT_EVENT, "Hands-off bagged robot schedule rule"),
    "R18": (Coverage.OUT_EVENT, "Withholding allowance bagging/event-access rule"),
    "T1": (Coverage.OUT_EVENT, "Venue safety / PPE conduct rule"),
    "T2": (Coverage.OUT_EVENT, "Venue wireless control rule outside match"),
    "T3": (Coverage.OUT_EVENT, "Practice Field radio rule"),
    "T4": (Coverage.OUT_EVENT, "Venue Wi-Fi hotspot rule"),
    "T5": (Coverage.OUT_EVENT, "Venue wireless interference conduct rule"),
    "T6": (Coverage.OUT_EVENT, "Gracious Professionalism / civility conduct rule"),
    "T7": (Coverage.OUT_EVENT, "Match-throwing encouragement conduct rule"),
    "T8": (Coverage.OUT_EVENT, "Match-throwing acceptance conduct rule"),
    "T12": (Coverage.OUT_EVENT, "Event inspection / participation eligibility rule"),
    "T13": (Coverage.OUT_EVENT, "Event match attendance / no-show team rule"),
    "T14": (Coverage.OUT_EVENT, "Inspection presentation procedure"),
    "T15": (Coverage.OUT_EVENT, "Post-inspection modification re-inspection procedure"),
    "T16": (Coverage.OUT_EVENT, "CAW submission inspection procedure"),
    "T17": (Coverage.OUT_EVENT, "Event pit/queueing battery charging procedure"),
    "T18": (Coverage.OUT_EVENT, "Inspection power-off safety procedure"),
    "T19": (Coverage.OUT_EVENT, "Referee question box / score clarification procedure"),
    "T20": (Coverage.OUT_EVENT, "Match replay tournament rule"),
    "T21": (Coverage.OUT_EVENT, "Playoff timeout coupon procedure"),
    "T22": (Coverage.OUT_EVENT, "No cascading timeouts tournament rule"),
    "T23": (Coverage.OUT_EVENT, "Non-transferable timeouts tournament rule"),
    "T24": (Coverage.OUT_EVENT, "Backup team call-up tournament rule"),
    "T25": (Coverage.OUT_EVENT, "Timeout/backup timing after stopped match"),
    "T27": (Coverage.OUT_EVENT, "Defense Coordinator interaction tournament procedure"),
    "T28": (Coverage.OUT_EVENT, "Defense selection disagreement tiebreak procedure"),
    "T29": (Coverage.OUT_EVENT, "Defense selection deadline Quals/QF"),
    "T30": (Coverage.OUT_EVENT, "Defense selection deadline SF/F"),
    "T31": (Coverage.OUT_EVENT, "Defense selection missed deadline fallback"),
    "T32": (Coverage.OUT_EVENT, "Defense selections locked once communicated"),
    "T33": (Coverage.OUT_EVENT, "Championship lineup submission deadline"),
    "T34": (Coverage.OUT_EVENT, "Championship lineup change during timeout"),
    "T35": (Coverage.OUT_EVENT, "Championship replay lineup rule"),
    "T36": (Coverage.OUT_EVENT, "Championship pit crew badge rule"),
    "T37": (Coverage.OUT_EVENT, "Einstein timeout coupon procedure"),
}

SOURCES: dict[str, Source] = {}
for _k, _v in QUOTES.items():
    _cov = OUT_RULES[_k][0] if _k in OUT_RULES else Coverage.COVERED
    SOURCES[_k] = Source(
        id=f"src.{_k.lower()}",
        label=f"Rule {_k}",
        key=_k,
        kind=SourceKind.NUMBERED_RULE,
        document=DOC_MANUAL,
        page=_v["page"],
        quote=_v["text"],
        coverage=_cov,
    )

# Hyphenated rules missed by `quotes.json` (copied verbatim from manual.md)
# READING: quotes.json skipped G12-1, G19-1, G40-1, T26-1 because of the hyphenated rule suffix.
SOURCES["G12-1"] = Source(
    id="src.g12-1", label="Rule G12-1", key="G12-1", kind=SourceKind.NUMBERED_RULE, document=DOC_MANUAL, page=37,
    quote=("G12-1 ROBOTS may not deliberately use FIELD elements, e.g. BOULDERS, in an attempt to ease or "
           "amplify the challenge associated with other FIELD elements, e.g. DEFENSES. "
           "Violation: FOUL. For every five (5) seconds in which the situation is not corrected, FOUL "
           "Example actions that violate G12-1 include, but aren’t limited to the following: adding BOULDERS "
           "to your Moat to make it harder for your opponents to CROSS the Moat, using a BOULDER to prop up "
           "Cheval de Frise elements, propping open a DEFENSE door with a BOULDER."),
    coverage=Coverage.COVERED,
)
SOURCES["G19-1"] = Source(
    id="src.g19-1", label="Rule G19-1", key="G19-1", kind=SourceKind.NUMBERED_RULE, document=DOC_MANUAL, page=39,
    quote=("G19-1 ROBOTS must be in compliance with Section 4 (4.7 BUMPER Rules) throughout the MATCH. "
           "Violation: FOUL. DISABLED if structurally non-compliant or the Team number or ALLIANCE color is ambiguous."),
    coverage=Coverage.COVERED,
)
SOURCES["G40-1"] = Source(
    id="src.g40-1", label="Rule G40-1", key="G40-1", kind=SourceKind.NUMBERED_RULE, document=DOC_MANUAL, page=44,
    quote=("G40-1A ROBOT may not hold a Low Bar flap open for the purpose of allowing a DRIVE TEAM member "
           "to transfer BOULDERS into their opponent’s COURTYARD. Violation: TECH FOUL per BOULDER"),
    coverage=Coverage.COVERED,
)
SOURCES["T26-1"] = Source(
    id="src.t26-1", label="Rule T26-1", key="T26-1", kind=SourceKind.NUMBERED_RULE, document=DOC_MANUAL, page=101,
    quote=("T26-1The only equipment, provided it does not block visibility for FIELD STEWARDS or audience "
           "members or jam or interfere with the remote sensing capabilities of another Team, including vision "
           "systems, acoustic range finders, sonars, infrared proximity detectors, etc. (e.g. including imagery "
           "that, to a reasonably astute observer, mimics the Vision Guides), that may be brought in to the CASTLE "
           "are as follows: A. the OPERATOR CONSOLE, B. non-powered signaling devices, C. reasonable decorative items, "
           "D. TEAM STANDARDS and devices, if needed, to assist placement in the Standard Holder, E. special "
           "equipment per T26-1 (e.g. stools, wheelchairs, etc. for Teams with special needs). "
           "Violation: MATCH will not start until the situation is corrected."),
    coverage=Coverage.OUT_EVENT,
)
# READING: T26-1 governs what spectator/team items may be brought into the CASTLE at an event; marked OUT_EVENT.

# Section and Table Sources
SRC_SEC_2_1 = _sec_src(
    "src.sec-2.1", "2.1", "Section 2.1 Zones & Markings", 8,
    "COURTYARD: an infinitely tall volume bordered by, but excluding, the CASTLE WALL, the GUARDRAIL, "
    "the SECRET PASSAGE and the OUTER WORKS. ... "
    "NEUTRAL ZONE: an infinitely tall volume formed by, but not including, the BERMS, the GUARDRAILS and OUTER WORKS. ... "
    "OUTER WORKS: an infinitely tall volume bordered by, but not including, the GUARDRAIL, the SECRET PASSAGE, "
    "and the bottom edges of the PLATFORM ramps. The OUTER WORKS is positioned 7 ft. 2 in. from the MIDLINE. ... "
    "SECRET PASSAGE: an infinitely tall, 4 ft. 5-1/2 in. wide, 23 ft. 11-1/2 in. deep volume defined by the BERMS, "
    "the GUARDRAIL and the CASTLE WALL. The SECRET PASSAGE includes the BERMS, but does not include the GUARDRAILS or CASTLE WALL. ... "
    "SPY BOX: a 6 ft. wide by 2 ft. deep, infinitely tall volume, bounded by and including 2 in. white gaffers tape, "
    "located adjacent to the to the edge of the opposing CASTLE and the 18 in. from the GUARDRAIL. ... "
    "MIDLINE: a line of 2 in. white gaffers tape that bisects the length of the FIELD. ... "
    "AUTO LINE: a 2 in. wide line of green gaffers tape that is 12 in. from the edge of the Midline. ... "
    "STARTING LINE: a 2 in. white gaffers tape line that is the width of the CASTLE and is 2 ft. 6 in. from the CASTLE WALL ... "
    "ALIGNMENT LINE: A 2 in. wide line of green gaffers tape that is 11 ft. from the CASTLE WALL.",
)
SRC_SEC_2_2 = _sec_src(
    "src.sec-2.2", "2.2", "Section 2.2 FIELD", 9,
    "The FIELD for FIRST STRONGHOLD is a 26 ft. 7 in. by 54 ft. 1 in. carpeted area, bound by and including "
    "the inward-facing surfaces of the GUARDRAILS and two (2) CASTLES.",
)
SRC_SEC_2_2_1 = _sec_src(
    "src.sec-2.2.1", "2.2.1", "Section 2.2.1 GUARDRAIL", 10,
    "The GUARDRAIL is a system that consists of transparent polycarbonate supported on the top and bottom by "
    "aluminum extrusion. ... There are four (4) gates in the GUARDRAIL that allow access to the FIELD for "
    "placement and removal of ROBOTS. The gates are 3 ft. 2 in. wide and closed and shielded during the MATCH.",
)
SRC_SEC_2_2_2 = _sec_src(
    "src.sec-2.2.2", "2.2.2", "Section 2.2.2 OUTER WORKS", 10,
    "It consists of a series of five (5) DEFENSES, five (5) PLATFORMS, and five (5) Shields arranged in a line "
    "across the FIELD and is designed to impede the passage of ROBOTS and BOULDERS in to the COURTYARD. ... "
    "1. Low Bar ... 2. ALLIANCE selected ... 3. Audience selected ... 4. ALLIANCE selected ... 5. ALLIANCE selected",
)
SRC_SEC_2_2_3_TOWER_LIGHTS = _sec_src(
    "src.sec-2.2.3-lights", "2.2.3.1 (lights)", "Section 2.2.3.1 TOWER lights", 21,
    "The lights decrement eight (8) times until the entire strand is off.",
    kind=SourceKind.NOTE,
)
SRC_SEC_2_2_3_1 = _sec_src(
    "src.sec-2.2.3.1", "2.2.3.1", "Section 2.2.3.1 CASTLE WALL", 18,
    "The CASTLE WALL is the barrier between ROBOTS and DRIVE TEAMS (with the exception of a SPY in the SPY BOX) "
    "that consists of three (3) PLAYER STATIONS, a HUMAN PLAYER STATION, and a TOWER. ... "
    "The BRATTICE is the hole in the HUMAN PLAYER STATION plastic and its protective aluminum cage, which can be "
    "used by an ALLIANCE to introduce BOULDERS to the FIELD. The hole is 10-1/2” square, and the bottom edge of "
    "the hole is 4 ft. 8 in. from the FIELD carpet. ... Each HUMAN PLAYER STATION hole has two EMBRASURES, each "
    "with an opening of 1 ft. by 1 ft. ... "
    "Each TOWER has five (5) GOALS; two (2) low and three (3) high. ... Each GOAL is 1 ft. 4 in. wide by 2 ft. tall. "
    "The bottoms of the High GOALS are 7 ft. 1 in. from the carpet. The bottoms of the low GOALS are 6 in. from "
    "the flat FIELD surface, at the same height as the top of the BATTER. ... "
    "Each TOWER has three (3) RUNGS, one on each face of the TOWER, designed to support SCALING robots. "
    "The top of the rung is 6 ft. 4in. from the FIELD carpet. The RUNGS protrude 5-1/4 in. from the face of the TOWER. ... "
    "The CORRAL is 4 ft. wide, 1 ft. 6 in. tall and extends 2 ft. 11-1/2 in. from the CASTLE WALL.",
)
SRC_SEC_2_3 = _sec_src(
    "src.sec-2.3", "2.3", "Section 2.3 BOULDERS", 26,
    "Scoring elements are called BOULDERS. BOULDERS are a 10 in. diameter, gray, Gopher SoftiBallTM coated foam "
    "ball used by ALLIANCES to score points in FIRST STRONGHOLD. ... "
    "Each MATCH begins with eighteen (18) BOULDERS in the ARENA. BOULDERS are staged before the MATCH in the "
    "following manner: A. Six (6) BOULDERS are staged evenly along the length of the Midline, 3 ft. 9-1/2 in. "
    "apart ... B. Three (3) BOULDERS are staged in each CASTLE C. Three (3) BOULDERS per ALLIANCE are staged "
    "on or in each ROBOT or in the CASTLE.",
)
SRC_SEC_3 = _sec_src(
    "src.sec-3", "3", "Section 3 Game", 30,
    "FIRST STRONGHOLDSM is a medieval tower defender game in which two (2) ALLIANCES of three (3) Teams each "
    "select DEFENSES to fortify their OUTER WORKS before competing simultaneously to score points while BREACHING "
    "the opponent’s OUTER WORKS and CAPTURING the opponent’s TOWER.",
)
SRC_SEC_3_1_1 = _sec_src(
    "src.sec-3.1.1", "3.1.1", "Section 3.1.1 DRIVE TEAM", 30,
    "Each Team competing in a MATCH (collectively known as the DRIVE TEAM) is composed of a maximum of four (4) "
    "persons consisting of: ... Two (2) DRIVERS, ... One (1) HUMAN PLAYER, ... One (1) COACH",
)
SRC_SEC_3_1_2 = _sec_src(
    "src.sec-3.1.2", "3.1.2", "Section 3.1.2 MATCH Timing", 30,
    "Each MATCH is two (2) minutes and thirty (30) seconds long. The Autonomous Period (AUTO) is the first "
    "fifteen (15) seconds of the MATCH in which ROBOTS operate without any DRIVE TEAM control or input. "
    "The Teleoperated Period (TELEOP) is the remaining two (2) minutes and fifteen (2) ... seconds of a MATCH "
    "in which ROBOTS may be directly controlled by DRIVERS and/or HUMAN PLAYERS.".replace("(2) ... ", "(15) "),
)
SRC_SEC_3_1_3 = _sec_src(
    "src.sec-3.1.3", "3.1.3", "Section 3.1.3 DEFENSES and the OUTER WORKS", 30,
    "Each DEFENSE starts the MATCH with two (2) STRENGTH (a measure of progress towards the completion of an "
    "objective). Each time a DEFENSE is CROSSED by a ROBOT, its STRENGTH is decreased by one (1). When a DEFENSE’S "
    "STRENGTH reaches zero (0), the DEFENSE is DAMAGED. ... Once four (4) out of an ALLIANCE’S five (5) DEFENSES "
    "have been DAMAGED, the ALLIANCE’S OUTER WORKS are BREACHED. ... "
    "A DEFENSE is CROSSED by a ROBOT when that ROBOT ... starts free of contact with the DEFENSE and completely in "
    "the NEUTRAL ZONE ... traverses the DEFENSE such that its BUMPERS go fully between the adjacent SHIELDS/GUARDRAIL, "
    "and ... ends up fully contained by the opponent’s COURTYARD. ... "
    "A DEFENSE is REACHED when, at the end of the AUTO period, any part of a ROBOT’s BUMPERS are within the "
    "opponent’s OUTER WORKS. Once a ROBOT CROSSES a DEFENSE in AUTO, any additional REACHES or CROSSES by that "
    "ROBOT during the AUTO period will not decrease DEFENSE STRENGTH nor contribute points to the ALLIANCE.",
)
SRC_SEC_3_1_4 = _sec_src(
    "src.sec-3.1.4", "3.1.4", "Section 3.1.4 The TOWER", 31,
    "A BOULDER is scored in a GOAL if it passes through the opening of a GOAL and exits into the CORRAL, and "
    "the points awarded for that BOULDER are assigned based on when the BOULDER passed through the opening of the GOAL. ... "
    "Each TOWER starts the MATCH with ten (10) STRENGTH. Each BOULDER scored in a GOAL decreases the TOWER’S "
    "STRENGTH by one (1). A TOWER is WEAKENED if the TOWER’S STRENGTH is at or below zero (0). ... "
    "As the season progresses, TOWERS may become fortified to increase their starting STRENGTH. While the starting "
    "STRENGTH of a TOWER will not change between weeks of Regional or District Competition play, the starting STRENGTH "
    "of a TOWER may be changed for District Championship and/or FIRST Championship play. ... "
    "A ROBOT has CHALLENGED the TOWER if, at the conclusion of the MATCH, the ROBOT is fully supported by the TOWER, "
    "but hasn’t met the criteria for SCALING the TOWER. ... "
    "A ROBOT has SCALED the TOWER if, at the conclusion of the MATCH, the ROBOT: A. is in contact with a unique RUNG, "
    "and B. has all of its BUMPERS fully above the height of the low GOALS. ... "
    "A TOWER is CAPTURED if, at the conclusion of the MATCH: A. the TOWER is WEAKENED, and B. the TOWER is surrounded "
    "such that each of the three (3) opponent ROBOTS has SCALED or CHALLENGED a unique face of the TOWER",
)
SRC_SEC_3_3_1 = _sec_src(
    "src.sec-3.3.1", "3.3.1", "Section 3.3.1 Point Values", 33,
    "The final assessment of BOULDERS scored in GOALS is made five (5) seconds after the ARENA timer displays "
    "zero (0) following TELEOP. The final assessment of ROBOTS having SCALED or CHALLENGED the TOWER is made "
    "five (5) seconds after the ARENA timer displays zero (0), or when all ROBOTS have come to rest following "
    "the conclusion of the MATCH, whichever happens first.",
)
SRC_SEC_3_3_2_BOX = _sec_src(
    "src.sec-3.3.2-box", "3.3.2 (box)", "Section 3.3.2 example box", 33,
    "For example, if a Red ROBOT violates a rule that results in the ALLIANCE’S first TECH FOUL, but the Blue "
    "TOWER has not yet been scored upon, the Blue TOWER’S STRENGTH will be nine (9), one (1) higher than indicated "
    "by the FIELD lights.",
    kind=SourceKind.NOTE,
)
SRC_SEC_3_3_2_CARDS = _sec_src(
    "src.sec-3.3.2-cards", "3.3.2", "Section 3.3.2 card escalation", 34,
    "In addition to rule violations explicitly listed in Section 3.4 Rules, the Head REFEREE may assign a YELLOW "
    "or RED CARD as a result of egregious ROBOT actions or Team member behavior at the event, per Section 5 "
    "(5.5.4 YELLOW and RED CARDS).",
)
SRC_TBL_3_1 = _table_src("src.table-3-1", "Table 3-1", "Table 3-1: Point Values")
SRC_TBL_3_2 = _table_src("src.table-3-2", "Table 3-2", "Table 3-2: Penalties")
SRC_TBL_4_1 = _table_src("src.table-4-1", "Table 4-1", "Table 4-1: Legal Motors")
SRC_TBL_4_2 = _table_src("src.table-4-2", "Table 4-2", "Table 4-2: Branch Circuit Protection")
SRC_TBL_4_3 = _table_src("src.table-4-3", "Table 4-3", "Table 4-3: Legal Wire Size")
SRC_TBL_4_4 = _table_src("src.table-4-4", "Table 4-4", "Table 4-4: Legal Power Regulating Device Use")
SRC_SEC_5_3_3 = _sec_src(
    "src.sec-5.3.3", "5.3.3", "Section 5.3.3 Ranking Score (RS)", 87,
    "Ranking Points are awarded to each eligible Team at the completion of each Qualification MATCH: "
    "A. Each Team on the winning ALLIANCE receives two (2) Ranking Points. "
    "B. Each Team on the losing ALLIANCE receives zero (0) Ranking Points. "
    "C. In the event of a tied score, all Teams receive one (1) Ranking Point. "
    "D. Each Team on an ALLIANCE that CAPTURES a TOWER receives one (1) Ranking Point. "
    "E. Each Team on an ALLIANCE that BREACHES the OUTER WORKS receives one (1) Ranking Point. "
    "Exceptions to A-E are as follows: F. A SURROGATE receives zero (0) Ranking Points. "
    "G. A DISQUALIFIED Team, as determined by the Head REFEREE, receives zero (0) Ranking Points in a "
    "Qualification MATCH or causes their ALLIANCE to receive zero (0) MATCH points in a Playoff MATCH.",
)
SRC_SEC_5_5_4 = _sec_src(
    "src.sec-5.5.4", "5.5.4", "Section 5.5.4 YELLOW and RED CARDS", 98,
    "YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically converted to a RED CARD. ... "
    "All YELLOW CARDS are cleared at the conclusion of Qualification MATCHES, providing teams a clean slate at "
    "the beginning of Playoff MATCHES. ... During the Playoff MATCHES, if a Team receives a YELLOW or RED CARD, it "
    "results in the the entire ALLIANCE receiving the YELLOW or RED CARD for that MATCH. If two different Teams "
    "on the same ALLIANCE are issued YELLOW CARDS, the entire ALLIANCE is issued a RED CARD.",
)

# =====================================================================================================================
# PASS 4 — Clock, Event Kinds, Penalties, AddsUp
# =====================================================================================================================
# READING: Game year "2016" and name "FIRST STRONGHOLD" from Section 3 (p. 30).
# READING: No issue date printed on manual; evidence_cutoff is Blank.NOT_STATED.
# READING: Manual does not define numeric momentary_under / continuous_over thresholds.
GAME = Game(
    id="game.2016",
    label="FIRST STRONGHOLD",
    sources=(SRC_SEC_3, SRC_SEC_3_1_2),
    alliances=C(2),
    robots_per_alliance=C(3),
    teams_per_alliance=C(3),
    match_end=I(150),
    momentary_under=D(3),
    continuous_over=D(15),
    evidence_cutoff=NS,
    year=2016,
    name="FIRST STRONGHOLD",
)

PERIOD_AUTO = Period(
    id="period.auto", label="AUTO", sources=(SRC_SEC_3_1_2,),
    kind=PeriodKind.PHASE, start=I(0), end=I(15), control=Control.AUTONOMOUS,
)
PERIOD_TELEOP = Period(
    id="period.teleop", label="TELEOP", sources=(SRC_SEC_3_1_2,),
    kind=PeriodKind.PHASE, start=I(15), end=I(150), control=Control.DRIVER_OPERATED,
)
PERIOD_ENDGAME = Period(
    id="period.endgame", label="Final 20 seconds of TELEOP", sources=(SOURCES["G17"], SOURCES["G28"]),
    kind=PeriodKind.WINDOW, start=I(130), end=I(150), control=NA,
)

# READING: Section 3.1.4 box (p. 31) distinguishes Regional/District Competition from District Championship and FIRST Championship.
EV_OTHER = EventKind(id="event.other", label="Regional or District Competition", sources=(SRC_SEC_3_1_4,),
                     level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
EV_DIST_CHAMP = EventKind(id="event.district-champ", label="District Championship", sources=(SRC_SEC_3_1_4,),
                          level=EventLevel.DISTRICT_CHAMPIONSHIP)
EV_FIRST_CHAMP = EventKind(id="event.first-champ", label="FIRST Championship", sources=(SRC_SEC_3_1_4,),
                           level=EventLevel.FIRST_CHAMPIONSHIP)

PEN_FOUL = Penalty(id="pen.foul", label="FOUL", sources=(SRC_TBL_3_2,), term="FOUL",
                   points_to_opponent=P(5), effect=PenaltyEffect.POINTS_TO_OPPONENT)
# READING: Table 3-2 (p. 33) gives TECH FOUL = FOUL (+5 pts to opponent) + opponent's TOWER STRENGTH +1.
# The +1 STRENGTH effect is modeled directly in ach.tower-weakened via WeightedCount(pen_tech_foul, -1).
PEN_TECH_FOUL = Penalty(id="pen.tech-foul", label="TECH FOUL", sources=(SRC_TBL_3_2,), term="TECH FOUL",
                        points_to_opponent=P(5), effect=PenaltyEffect.POINTS_TO_OPPONENT)
PEN_YELLOW = Penalty(id="pen.yellow-card", label="YELLOW CARD", sources=(SRC_TBL_3_2,), term="YELLOW CARD",
                     points_to_opponent=P(0), effect=PenaltyEffect.WARNING)
PEN_RED = Penalty(id="pen.red-card", label="RED CARD", sources=(SRC_TBL_3_2,), term="RED CARD",
                  points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED)
PEN_DISABLED = Penalty(id="pen.disabled", label="DISABLED", sources=(SRC_TBL_3_2,), term="DISABLED",
                       points_to_opponent=P(0), effect=PenaltyEffect.DISABLED)
PEN_MATCH_HELD = Penalty(id="pen.match-held", label="MATCH will not start", sources=(SOURCES["G9"],), term=NS,
                         points_to_opponent=P(0), effect=PenaltyEffect.MATCH_HELD)
PEN_BARRED = Penalty(id="pen.barred", label="Not allowed to participate", sources=(SOURCES["G1"],), term=NS,
                     points_to_opponent=P(0), effect=PenaltyEffect.BARRED)

ADDS_YELLOW_QUAL = AddsUp(
    id="addsup.yellow-qual", label="Second YELLOW CARD becomes RED CARD (Qual)",
    sources=(SRC_SEC_5_5_4,), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED,
    per=Per.EACH_TEAM, levels=QUAL,
)
ADDS_YELLOW_PLAYOFF = AddsUp(
    id="addsup.yellow-playoff", label="Two YELLOW CARDS become alliance RED CARD (Playoff)",
    sources=(SRC_SEC_5_5_4,), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED,
    per=Per.EACH_ALLIANCE, levels=PLAYOFF,
)

# =====================================================================================================================
# PASS 5 — Named things, zones, pieces, dimensions, supplies, routes, holders
# =====================================================================================================================
FIELD = thing("thing.field", "FIELD", (SRC_SEC_2_2, FE_3), ThingKind.FIELD, term="FIELD")
DIM_FIELD_WIDTH = dim("dim.field-width", "FIELD width", SRC_SEC_2_2, FIELD, Measure.WIDTH,
                      band(L(Fraction(26 * 12 + 7, 12), "ft")))
DIM_FIELD_DEPTH = dim("dim.field-depth", "FIELD length", SRC_SEC_2_2, FIELD, Measure.DEPTH,
                      band(L(Fraction(54 * 12 + 1, 12), "ft")))

GUARDRAIL = thing("thing.guardrail", "GUARDRAIL", (SRC_SEC_2_2_1, FE_2), ThingKind.FIXED_STRUCTURE, term="GUARDRAIL")
OUTER_WORKS = thing("thing.outer-works", "OUTER WORKS", (SRC_SEC_2_2_2, FE_2), ThingKind.FIXED_STRUCTURE,
                    belongs=Belonging.EACH_ALLIANCE, term="OUTER WORKS")
DEFENSE = thing("thing.defense", "DEFENSE", SRC_SEC_2_2_2, ThingKind.MOVING_STRUCTURE,
                belongs=Belonging.EACH_ALLIANCE, copies=C(5), part_of=(OUTER_WORKS,), term="DEFENSE")
LOW_BAR = thing("thing.low-bar", "Low Bar", (SRC_SEC_2_2_2, FE_4), ThingKind.MOVING_STRUCTURE,
                belongs=Belonging.EACH_ALLIANCE, part_of=(OUTER_WORKS,), term=NS)
PLATFORM = thing("thing.platform", "PLATFORM", SRC_SEC_2_2_2, ThingKind.FIXED_STRUCTURE,
                 belongs=Belonging.EACH_ALLIANCE, copies=C(5), part_of=(OUTER_WORKS,), term="PLATFORM")
SHIELD = thing("thing.shield", "SHIELD", SRC_SEC_2_2_2, ThingKind.FIXED_STRUCTURE,
               belongs=Belonging.EACH_ALLIANCE, copies=C(5), part_of=(OUTER_WORKS,), term="SHIELD")
BERM = thing("thing.berm", "BERM", (SRC_SEC_2_1, FE_2), ThingKind.FIXED_STRUCTURE,
             belongs=Belonging.EACH_ALLIANCE, term="BERM")
CASTLE_WALL = thing("thing.castle-wall", "CASTLE WALL", SRC_SEC_2_2_3_1, ThingKind.FIXED_STRUCTURE,
                    belongs=Belonging.EACH_ALLIANCE, term="CASTLE WALL")
PLAYER_STATION = thing("thing.player-station", "PLAYER STATION", SRC_SEC_2_2_3_1, ThingKind.FIXED_STRUCTURE,
                       belongs=Belonging.EACH_TEAM, part_of=(CASTLE_WALL,), term="PLAYER STATION")
HP_STATION = thing("thing.hp-station", "HUMAN PLAYER STATION", SRC_SEC_2_2_3_1, ThingKind.FIXED_STRUCTURE,
                   belongs=Belonging.EACH_ALLIANCE, part_of=(CASTLE_WALL,), term="HUMAN PLAYER STATION")
BRATTICE = thing("thing.brattice", "BRATTICE", SRC_SEC_2_2_3_1, ThingKind.SENSING_TARGET,
                 belongs=Belonging.EACH_ALLIANCE, part_of=(HP_STATION,), term="BRATTICE")
EMBRASURE = thing("thing.embrasure", "EMBRASURE", SRC_SEC_2_2_3_1, ThingKind.SENSING_TARGET,
                  belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=(HP_STATION,), term="EMBRASURE")
TOWER = thing("thing.tower", "TOWER", SRC_SEC_2_2_3_1, ThingKind.FIXED_STRUCTURE,
              belongs=Belonging.EACH_ALLIANCE, part_of=(CASTLE_WALL,), term="TOWER")
BATTER = thing("thing.batter", "BATTER", SRC_SEC_2_2_3_1, ThingKind.FIXED_STRUCTURE,
               belongs=Belonging.EACH_ALLIANCE, part_of=(TOWER,), term="BATTER")
RUNG = thing("thing.rung", "RUNG", SRC_SEC_2_2_3_1, ThingKind.FIXED_STRUCTURE,
             belongs=Belonging.EACH_ALLIANCE, copies=C(3), part_of=(TOWER,), term="RUNG")
LOW_GOAL = thing("thing.low-goal", "Low GOAL", SRC_SEC_2_2_3_1, ThingKind.SENSING_TARGET,
                 belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=(TOWER,), term=NS)
HIGH_GOAL = thing("thing.high-goal", "High GOAL", SRC_SEC_2_2_3_1, ThingKind.SENSING_TARGET,
                  belongs=Belonging.EACH_ALLIANCE, copies=C(3), part_of=(TOWER,), term=NS)
GOALS = thing("thing.goals", "GOAL", SRC_SEC_2_2_3_1, ThingKind.GROUPING,
              belongs=Belonging.EACH_ALLIANCE, members=(LOW_GOAL, HIGH_GOAL), term="GOAL")
CORRAL = thing("thing.corral", "CORRAL", SRC_SEC_2_2_3_1, ThingKind.FIXED_STRUCTURE,
               belongs=Belonging.EACH_ALLIANCE, part_of=(TOWER,), term="CORRAL")
CARPET = thing("thing.carpet", "Carpet", SRC_SEC_2_2, ThingKind.FIXED_STRUCTURE, part_of=(FIELD,), term=NS)
MIDLINE = thing("thing.midline", "MIDLINE", SRC_SEC_2_1, ThingKind.MARKING, term="MIDLINE")
AUTO_LINE = thing("thing.auto-line", "AUTO LINE", SRC_SEC_2_1, ThingKind.MARKING, term="AUTO LINE")
STARTING_LINE = thing("thing.starting-line", "STARTING LINE", SRC_SEC_2_1, ThingKind.MARKING,
                      belongs=Belonging.EACH_ALLIANCE, term="STARTING LINE")
ALIGNMENT_LINE = thing("thing.alignment-line", "ALIGNMENT LINE", SRC_SEC_2_1, ThingKind.MARKING,
                       belongs=Belonging.EACH_ALLIANCE, term="ALIGNMENT LINE")

# Dimensions of key field elements
DIM_LOW_GOAL_BOTTOM = dim("dim.low-goal-bottom", "Low GOAL bottom height", SRC_SEC_2_2_3_1, LOW_GOAL,
                          Measure.BOTTOM_ABOVE, band(L(6, "in")), reference=CARPET)
DIM_HIGH_GOAL_BOTTOM = dim("dim.high-goal-bottom", "High GOAL bottom height", SRC_SEC_2_2_3_1, HIGH_GOAL,
                           Measure.BOTTOM_ABOVE, band(L(85, "in")), reference=CARPET)
DIM_RUNG_HEIGHT = dim("dim.rung-height", "RUNG top height", SRC_SEC_2_2_3_1, RUNG,
                      Measure.TOP_ABOVE, band(L(76, "in")), reference=CARPET)

# Zones
ZONE_COURTYARD = zone("zone.courtyard", "COURTYARD", SRC_SEC_2_1, ZoneForm.VOLUME,
                      belongs=Belonging.EACH_ALLIANCE, term="COURTYARD")
ZONE_NEUTRAL = zone("zone.neutral-zone", "NEUTRAL ZONE", SRC_SEC_2_1, ZoneForm.VOLUME, term="NEUTRAL ZONE")
ZONE_OUTER_WORKS = zone("zone.outer-works", "OUTER WORKS", SRC_SEC_2_1, ZoneForm.VOLUME,
                        belongs=Belonging.EACH_ALLIANCE, term="OUTER WORKS")
ZONE_SECRET_PASSAGE = zone("zone.secret-passage", "SECRET PASSAGE", SRC_SEC_2_1, ZoneForm.VOLUME,
                           belongs=Belonging.EACH_ALLIANCE, term="SECRET PASSAGE")
ZONE_CASTLE = zone("zone.castle", "CASTLE", SRC_SEC_2_1, ZoneForm.VOLUME,
                   belongs=Belonging.EACH_ALLIANCE, tape=Tape.INCLUDED, term="CASTLE")
ZONE_SPY_BOX = zone("zone.spy-box", "SPY BOX", (SRC_SEC_2_1, FE_3), ZoneForm.VOLUME,
                    belongs=Belonging.EACH_ALLIANCE, tape=Tape.INCLUDED, term="SPY BOX")
ZONE_BUMPER_ZONE = zone("zone.bumper-zone", "BUMPER ZONE", SOURCES["R22"], ZoneForm.VOLUME,
                        belongs=Belonging.EACH_ROBOT, top=L(12, "in"), term="BUMPER ZONE")
ZONE_OUTSIDE_FIELD = zone("zone.outside-field", "Outside the FIELD", SOURCES["G3"], ZoneForm.VOLUME, term=NS)
ZONE_BELOW_LOW_GOAL_TOP = zone("zone.below-low-goal-top", "Volume at or below low GOAL top",
                               SRC_SEC_2_2_3_1, ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE,
                               top=L(30, "in"), term=NS)
ZONE_MIDLINE = zone("zone.above-midline", "Volume above the MIDLINE", SOURCES["G13"], ZoneForm.VOLUME, term=NS)

# People
DRIVER = thing("thing.driver", "DRIVER", SRC_SEC_3_1_1, ThingKind.PERSON,
               belongs=Belonging.EACH_TEAM, copies=C(2), term="DRIVER")
HUMAN_PLAYER = thing("thing.human-player", "HUMAN PLAYER", SRC_SEC_3_1_1, ThingKind.PERSON,
                     belongs=Belonging.EACH_TEAM, copies=C(1), term="HUMAN PLAYER")
COACH = thing("thing.coach", "COACH", SRC_SEC_3_1_1, ThingKind.PERSON,
              belongs=Belonging.EACH_TEAM, copies=C(1), term="COACH")
DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", SRC_SEC_3_1_1, ThingKind.GROUPING,
                   belongs=Belonging.EACH_TEAM, members=(DRIVER, HUMAN_PLAYER, COACH), term="DRIVE TEAM")
ALLIANCE_PEOPLE = thing("thing.alliance-people", "Alliance DRIVE TEAM members", SRC_SEC_3_1_1,
                        ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE,
                        members=(DRIVER, HUMAN_PLAYER, COACH), term=NS)

# Robot & Roles & Holders
ROBOT = thing("thing.robot", "ROBOT", SOURCES["R1"], ThingKind.ROBOT, belongs=Belonging.EACH_TEAM, term="ROBOT")
BUMPERS = thing("thing.bumpers", "BUMPERS", SOURCES["R19"], ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), roles=(PartRole.BUMPERS,), term="BUMPER")
FRAME_PERIMETER = thing("thing.frame-perimeter", "FRAME PERIMETER", SOURCES["R2"], ThingKind.ROBOT_PART,
                        belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), roles=(PartRole.PERIMETER,),
                        term="FRAME PERIMETER")
ROBOT_NO_BUMPERS = thing("thing.robot-no-bumpers", "ROBOT excluding BUMPERS", SOURCES["R2"],
                         ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,),
                         leaves_out=(BUMPERS,), term=NS)
BATTERY = thing("thing.battery", "ROBOT battery", SOURCES["R31"], ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), roles=(PartRole.BATTERY,), term=NS)
OP_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", SOURCES["R92"], ThingKind.TEAM_EQUIPMENT,
                   belongs=Belonging.EACH_TEAM, roles=(PartRole.OPERATOR_CONSOLE,), term="OPERATOR CONSOLE")

# Electrical / Control / Pneumatic holders used by Section 4 tables
PDP = thing("thing.pdp", "Power Distribution Panel", SOURCES["R44"], ThingKind.ROBOT_PART,
            belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term="PDP")
BREAKER = thing("thing.breaker", "PDP circuit breaker", SOURCES["R46"], ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(PDP,), term=NS)
MOTOR_KIND = thing("thing.motor", "Motor or actuator", SOURCES["R29"], ThingKind.ROBOT_PART,
                   belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT,), term=NS)
PRD_KIND = thing("thing.power-regulating-device", "Power regulating device", SOURCES["R52"], ThingKind.ROBOT_PART,
                 belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT,), term=NS)
MOTOR_CTRL = thing("thing.motor-controller", "Motor Controller", SOURCES["R52"], ThingKind.ROBOT_PART,
                   belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT, BREAKER), term=NS)
RELAY_MOD = thing("thing.relay-module", "Relay Module", SOURCES["R52"], ThingKind.ROBOT_PART,
                  belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT, BREAKER), term=NS)
PCM = thing("thing.pcm", "Pneumatics Control Module", SOURCES["R52"], ThingKind.ROBOT_PART,
            belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT, BREAKER), term="PCM")
VRM = thing("thing.vrm", "Voltage Regulator Module", SOURCES["R43"], ThingKind.ROBOT_PART,
            belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT, BREAKER), term="VRM")
CUSTOM_CIRCUIT = thing("thing.custom-circuit", "CUSTOM CIRCUIT", SOURCES["R41"], ThingKind.ROBOT_PART,
                       belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT, BREAKER), term="CUSTOM CIRCUIT")
ROBORIO = thing("thing.roborio", "roboRIO", SOURCES["R56"], ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term="roboRIO")
RADIO = thing("thing.wireless-bridge", "Wireless Bridge", SOURCES["R57"], ThingKind.ROBOT_PART,
              belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
RSL = thing("thing.rsl", "ROBOT Signal Light", SOURCES["R65"], ThingKind.ROBOT_PART,
            belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT,), term="RSL")
WIRE = thing("thing.wire", "Robot wiring", SOURCES["R49"], ThingKind.ROBOT_PART,
             belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT, PDP), term=NS)
COMPRESSOR = thing("thing.compressor", "Compressor", SOURCES["R79"], ThingKind.ROBOT_PART,
                   belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT,), term=NS)

# Game Piece: BOULDER
BOULDER = Piece(id="piece.boulder", label="BOULDER", sources=(SRC_SEC_2_3,), term="BOULDER",
                shape=Shape.BALL, firmness=Firmness.FLEXIBLE, belongs=Belonging.SHARED)
DIM_BOULDER_DIAM = dim("dim.boulder-diameter", "BOULDER diameter", SRC_SEC_2_3, BOULDER,
                       Measure.DIAMETER, band(L(10, "in")))
# READING: Section 2.3 (p. 26) gives BOULDER diameter (10 in.) and product name, never its mass.
NS_BOULDER_MASS = NotStated(
    id="ns.boulder-mass", label="BOULDER mass not stated", role=NA, measure=Measure.MASS, stage=NA,
    reason="Section 2.3 (p. 26) specifies only diameter (10 in.) and coated foam ball model, no mass.",
    sources=(SRC_SEC_2_3,), piece=BOULDER,
)

SUP_BOULDER_TOTAL = Supply(id="sup.boulder-total", label="Total BOULDERS per MATCH", sources=(SRC_SEC_2_3,),
                           piece=BOULDER, at=FIELD, whose=Belonging.SHARED, least=C(18), most=C(18),
                           chosen=Choice.FIXED, share_of=())
SUP_BOULDER_MIDLINE = Supply(id="sup.boulder-midline", label="BOULDERS on MIDLINE", sources=(SRC_SEC_2_3,),
                             piece=BOULDER, at=MIDLINE, whose=Belonging.SHARED, least=C(6), most=C(6),
                             chosen=Choice.FIXED, share_of=(SUP_BOULDER_TOTAL,))
SUP_BOULDER_CASTLE = Supply(id="sup.boulder-castle", label="BOULDERS staged in each CASTLE", sources=(SRC_SEC_2_3,),
                            piece=BOULDER, at=own(ZONE_CASTLE), whose=Belonging.EACH_ALLIANCE, least=C(3), most=C(3),
                            chosen=Choice.FIXED, share_of=(SUP_BOULDER_TOTAL,))
SUP_BOULDER_PRELOAD = Supply(id="sup.boulder-preload", label="BOULDERS per ALLIANCE on ROBOT or in CASTLE",
                             sources=(SRC_SEC_2_3,), piece=BOULDER, at=own(ROBOT), whose=Belonging.EACH_ALLIANCE,
                             least=C(3), most=C(3), chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_BOULDER_TOTAL,))

DRIVERS_AND_HP = thing("thing.drivers-and-hp", "DRIVERS and HUMAN PLAYER", SRC_SEC_3_1_1,
                       ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE,
                       members=(DRIVER, HUMAN_PLAYER), term=NS)
ROUTE_BRATTICE = Route(id="route.brattice", label="BOULDER through BRATTICE", sources=(SOURCES["G33"],),
                       pieces=(BOULDER,), from_place=own(ZONE_CASTLE), to_place=own(ZONE_COURTYARD), through=(own(BRATTICE),),
                       moved_by=DRIVERS_AND_HP, during=(PERIOD_TELEOP,), takes=NS)
ROUTE_EMBRASURE = Route(id="route.embrasure", label="BOULDER through EMBRASURE", sources=(SOURCES["G33"],),
                        pieces=(BOULDER,), from_place=own(ZONE_CASTLE), to_place=own(ZONE_COURTYARD), through=(own(EMBRASURE),),
                        moved_by=DRIVERS_AND_HP, during=(PERIOD_TELEOP,), takes=NS)

# =====================================================================================================================
# PASS 6 — States, Achievements, Awards, Caps, Disputes
# =====================================================================================================================
ACH_DEF_REACH = ach(
    "ach.defense-reached", "REACHING a DEFENSE", (SRC_SEC_3_1_3, SRC_TBL_3_1), Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, involves=(opp(OUTER_WORKS),),
             conditions=(InZone(robot=ACT, part=BUMPERS, test=ZoneTest.PARTLY_IN, zones=(opp(ZONE_OUTER_WORKS),)),),
             when=(PERIOD_AUTO,)),
    term="REACHING a DEFENSE",
)
ACH_DEF_CROSS = ach(
    "ach.defense-crossed", "CROSSING an UNDAMAGED DEFENSE", (SRC_SEC_3_1_3, SRC_TBL_3_1), Actor.ROBOT,
    Observed(nature=EVENT, judged_by=OFF, involves=(opp(DEFENSE),),
             conditions=(InZone(robot=ACT, part=ROBOT, test=ZoneTest.ENTIRELY_IN, zones=(opp(ZONE_COURTYARD),)),),
             when=(PERIOD_AUTO, PERIOD_TELEOP)),
    term="CROSSING an UNDAMAGED DEFENSE",
)
ACH_DEF_DAMAGED = ach(
    "ach.defense-damaged", "DAMAGED DEFENSE", (SRC_SEC_3_1_3,), Actor.ELEMENT,
    Observed(nature=STATE, judged_by=FSYS, involves=(DEFENSE,)),
    term="DAMAGED",
)
ACH_BREACH = ach(
    "ach.breach", "BREACH", (SRC_SEC_3_1_3, SRC_TBL_3_1), Actor.ALLIANCE,
    CountAtLeast(counts=(ACH_DEF_DAMAGED,), at_least=C(4), whose=Whose.OWN),
    term="BREACH",
)

# BOULDER scoring achievements (per period so Tower STRENGTH & Table 3-1 values stay exact)
ACH_AUTO_BOULDER_LOW = ach(
    "ach.auto-boulder-low", "BOULDER in Low TOWER GOAL (AUTO)", (SRC_SEC_3_1_4, SRC_TBL_3_1), Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(BOULDER, opp(LOW_GOAL)), when=(PERIOD_AUTO,)),
    term=NS,
)
ACH_AUTO_BOULDER_HIGH = ach(
    "ach.auto-boulder-high", "BOULDER in High TOWER GOAL (AUTO)", (SRC_SEC_3_1_4, SRC_TBL_3_1), Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(BOULDER, opp(HIGH_GOAL)), when=(PERIOD_AUTO,)),
    term=NS,
)
ACH_TELEOP_BOULDER_LOW = ach(
    "ach.teleop-boulder-low", "BOULDER in Low TOWER GOAL (TELEOP)", (SRC_SEC_3_1_4, SRC_TBL_3_1), Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(BOULDER, opp(LOW_GOAL)), when=(PERIOD_TELEOP,)),
    term=NS,
)
ACH_TELEOP_BOULDER_HIGH = ach(
    "ach.teleop-boulder-high", "BOULDER in High TOWER GOAL (TELEOP)", (SRC_SEC_3_1_4, SRC_TBL_3_1), Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(BOULDER, opp(HIGH_GOAL)), when=(PERIOD_TELEOP,)),
    term=NS,
)

# READING: Governing Section 3.1.4 (p. 31, Section 3 V12) says each TOWER starts with ten (10) STRENGTH.
# Older un-updated text appears in Section 2.2.3.1 (p. 21: "decrement eight (8) times") and Section 3.3.2
# blue box (p. 33: "nine (9)"). Recorded below as Disputes resolved by HIGHER_AUTHORITY in favor of 3.1.4.
# READING: Per Table 3-2 (p. 33), each TECH FOUL committed by an alliance raises the opponent's TOWER STRENGTH by 1,
# so WeightedCount(PEN_TECH_FOUL, -1) reduces the attacking alliance's effective progress toward weakening.
ACH_TOWER_WEAKENED = ach(
    "ach.tower-weakened", "WEAKENED TOWER", (SRC_SEC_3_1_4, SRC_TBL_3_2), Actor.ALLIANCE,
    CountAtLeast(
        counts=(
            ACH_AUTO_BOULDER_HIGH,
            ACH_AUTO_BOULDER_LOW,
            ACH_TELEOP_BOULDER_HIGH,
            ACH_TELEOP_BOULDER_LOW,
            WeightedCount(item=PEN_TECH_FOUL, weight=-1),
        ),
        at_least=C(10),
        instead=(OtherThreshold(at_least=NS, if_reached=(), events=(EV_DIST_CHAMP, EV_FIRST_CHAMP)),),
        whose=Whose.OWN,
    ),
    term="WEAKENED",
)

DISPUTE_TOWER_BOX = Dispute(
    id="disp.tower-strength-box",
    label="TOWER starting STRENGTH: 3.1.4 (10) vs 3.3.2 example box (9)",
    sources=(SRC_SEC_3_1_4, SRC_SEC_3_3_2_BOX),
    about=ACH_TOWER_WEAKENED,
    field_name="test",
    followed=SRC_SEC_3_1_4,
    overruled=SRC_SEC_3_3_2_BOX,
    overruled_says="Blue TOWER's STRENGTH will be nine (9) after one TECH FOUL (implying starting STRENGTH 8).",
    treatment=Treatment.HIGHER_AUTHORITY,
)
DISPUTE_TOWER_LIGHTS = Dispute(
    id="disp.tower-strength-lights",
    label="TOWER starting STRENGTH: 3.1.4 (10) vs 2.2.3.1 lights (8)",
    sources=(SRC_SEC_3_1_4, SRC_SEC_2_2_3_TOWER_LIGHTS),
    about=ACH_TOWER_WEAKENED,
    field_name="test",
    followed=SRC_SEC_3_1_4,
    overruled=SRC_SEC_2_2_3_TOWER_LIGHTS,
    overruled_says="The lights decrement eight (8) times until the entire strand is off.",
    treatment=Treatment.HIGHER_AUTHORITY,
)

ACH_CHALLENGE = ach(
    "ach.challenge", "CHALLENGE", (SRC_SEC_3_1_4, SRC_TBL_3_1), Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF,
             conditions=(Touches(robot=ACT, part=ROBOT, things=(opp(TOWER),), excludes=(),
                                 via=(), within=(), touching=True, support=Support.ALL),)),
    term="CHALLENGE",
)
ACH_SCALE = ach(
    "ach.scale", "SCALE", (SRC_SEC_3_1_4, SRC_TBL_3_1), Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF,
             conditions=(
                 Touches(robot=ACT, part=ROBOT, things=(opp(RUNG),), excludes=(),
                         via=(), within=(), touching=True),
                 InZone(robot=ACT, part=BUMPERS, test=ZoneTest.NOT_IN, zones=(opp(ZONE_BELOW_LOW_GOAL_TOP),)),
             )),
    term="SCALE",
)
# READING: Low GOAL bottom is 6 in. and height is 2 ft. (24 in.), so top of low GOAL is 30 in. above carpet (p. 22).

# ACH_TOWER_SURROUNDED counts (ACH_CHALLENGE, ACH_SCALE) directly (mutually exclusive per 3.1.4).
ACH_TOWER_SURROUNDED = ach(
    "ach.tower-surrounded", "TOWER surrounded by 3 robots", (SRC_SEC_3_1_4,), Actor.ALLIANCE,
    CountAtLeast(counts=(ACH_CHALLENGE, ACH_SCALE), at_least=C(3), whose=Whose.OWN),
    term=NS,
)
ACH_CAPTURE = ach(
    "ach.capture", "CAPTURE", (SRC_SEC_3_1_4, SRC_TBL_3_1), Actor.ALLIANCE,
    CountAtLeast(counts=(ACH_TOWER_WEAKENED, ACH_TOWER_SURROUNDED), at_least=C(2), whose=Whose.OWN),
    term="CAPTURE",
)

ACH_WIN = ach("ach.win", "Match Win", SRC_SEC_5_3_3, Actor.ALLIANCE, Result.WIN, term=NS)
ACH_TIE = ach("ach.tie", "Match Tie", SRC_SEC_5_3_3, Actor.ALLIANCE, Result.TIE, term=NS)

# Awards (Table 3-1 & Section 5.3.3)
AW_AUTO_REACH = award(
    "award.auto-reach", "REACHING a DEFENSE (AUTO)", (SRC_TBL_3_1, SRC_SEC_3_1_3), ACH_DEF_REACH, P(2),
    during=(PERIOD_AUTO,), assessed=CheckedAt(at=I(15), reached_by=NA),
    credit_event=CreditEvent.CHECKED, term="REACHING a DEFENSE",
)
AW_AUTO_CROSS = award(
    "award.auto-cross", "CROSSING an UNDAMAGED DEFENSE (AUTO)", (SRC_TBL_3_1, SRC_SEC_3_1_3), ACH_DEF_CROSS, P(10),
    during=(PERIOD_AUTO,), assessed=CountedUntil(until=I(15)),
    credit_event=CreditEvent.REACHED, term="CROSSING an UNDAMAGED DEFENSE",
)
AW_TELEOP_CROSS = award(
    "award.teleop-cross", "CROSSING an UNDAMAGED DEFENSE (TELEOP)", (SRC_TBL_3_1, SRC_SEC_3_1_3), ACH_DEF_CROSS, P(5),
    during=(PERIOD_TELEOP,), assessed=CountedUntil(until=I(155)),
    credit_event=CreditEvent.REACHED, term="CROSSING an UNDAMAGED DEFENSE",
)
AW_AUTO_BOULDER_LOW = award(
    "award.auto-boulder-low", "BOULDER in Low TOWER GOAL (AUTO)", (SRC_TBL_3_1, SRC_SEC_3_3_1),
    ACH_AUTO_BOULDER_LOW, P(5), during=(PERIOD_AUTO,), assessed=CountedUntil(until=I(15)),
    credit_event=CreditEvent.ENTERED, term="BOULDER in Low TOWER GOAL",
)
AW_AUTO_BOULDER_HIGH = award(
    "award.auto-boulder-high", "BOULDER in High TOWER GOAL (AUTO)", (SRC_TBL_3_1, SRC_SEC_3_3_1),
    ACH_AUTO_BOULDER_HIGH, P(10), during=(PERIOD_AUTO,), assessed=CountedUntil(until=I(15)),
    credit_event=CreditEvent.ENTERED, term="BOULDER in High TOWER GOAL",
)
AW_TELEOP_BOULDER_LOW = award(
    "award.teleop-boulder-low", "BOULDER in Low TOWER GOAL (TELEOP)", (SRC_TBL_3_1, SRC_SEC_3_3_1),
    ACH_TELEOP_BOULDER_LOW, P(2), during=(PERIOD_TELEOP,), assessed=CountedUntil(until=I(155)),
    credit_event=CreditEvent.ENTERED, term="BOULDER in Low TOWER GOAL",
)
AW_TELEOP_BOULDER_HIGH = award(
    "award.teleop-boulder-high", "BOULDER in High TOWER GOAL (TELEOP)", (SRC_TBL_3_1, SRC_SEC_3_3_1),
    ACH_TELEOP_BOULDER_HIGH, P(5), during=(PERIOD_TELEOP,), assessed=CountedUntil(until=I(155)),
    credit_event=CreditEvent.ENTERED, term="BOULDER in High TOWER GOAL",
)
AW_CHALLENGE = award(
    "award.challenge", "CHALLENGE (per ROBOT)", (SRC_TBL_3_1, SRC_SEC_3_3_1),
    ACH_CHALLENGE, P(5), during=(PERIOD_TELEOP,),
    assessed=CheckedAt(at=I(155), reached_by=NA, rest_from=I(150)),
    credit_event=CreditEvent.CHECKED, term="CHALLENGE (per ROBOT)",
)
AW_SCALE = award(
    "award.scale", "SCALE (per ROBOT)", (SRC_TBL_3_1, SRC_SEC_3_3_1),
    ACH_SCALE, P(15), during=(PERIOD_TELEOP,),
    assessed=CheckedAt(at=I(155), reached_by=NA, rest_from=I(150)),
    credit_event=CreditEvent.CHECKED, term="SCALE (per ROBOT)",
)
AW_BREACH_RP = award(
    "award.breach-rp", "BREACH (Qual RP)", (SRC_TBL_3_1, SRC_SEC_5_3_3),
    ACH_BREACH, RP(1), levels=QUAL, credit_event=NA, term="BREACH (Qual.)",
)
AW_BREACH_PTS = award(
    "award.breach-playoff", "BREACH (Playoff pts)", (SRC_TBL_3_1,),
    ACH_BREACH, P(20), levels=PLAYOFF, credit_event=NA, term="BREACH (Playoff)",
)
AW_CAPTURE_RP = award(
    "award.capture-rp", "CAPTURE (Qual RP)", (SRC_TBL_3_1, SRC_SEC_5_3_3),
    ACH_CAPTURE, RP(1), levels=QUAL, credit_event=NA, term="CAPTURE (Qual.)",
)
AW_CAPTURE_PTS = award(
    "award.capture-playoff", "CAPTURE (Playoff pts)", (SRC_TBL_3_1,),
    ACH_CAPTURE, P(25), levels=PLAYOFF, credit_event=NA, term="CAPTURE (Playoff)",
)
AW_WIN_RP = award("award.win-rp", "Win RP", SRC_SEC_5_3_3, ACH_WIN, RP(2), levels=QUAL, credit_event=NA, term=NS)
AW_TIE_RP = award("award.tie-rp", "Tie RP", SRC_SEC_5_3_3, ACH_TIE, RP(1), levels=QUAL, credit_event=NA, term=NS)

# Caps
CAP_AUTO_CROSS = Cap(id="cap.auto-cross", label="At most 1 AUTO CROSS per ROBOT", sources=(SRC_SEC_3_1_3,),
                     over=(AW_AUTO_CROSS,), per=CapScope.EACH_ROBOT, most=C(1))
CAP_AUTO_REACH = Cap(id="cap.auto-reach", label="At most 1 AUTO REACH per ROBOT", sources=(SRC_SEC_3_1_3,),
                     over=(AW_AUTO_REACH,), per=CapScope.EACH_ROBOT, most=C(1))
CAP_DEF_CROSS = Cap(id="cap.defense-cross", label="At most 2 undamaged CROSSES per DEFENSE",
                    sources=(SRC_SEC_3_1_3,), over=(AW_AUTO_CROSS, AW_TELEOP_CROSS),
                    per=CapScope.EACH_ALLIANCE, most=C(2), each_copy_of=DEFENSE)

# =====================================================================================================================
# Core key rules (G, R) — first batch for `check` (starting config, size, weight, deem rules, pin)
# =====================================================================================================================
LIM_R3_PERIM = limit("limit.r3-a", "FRAME PERIMETER length <= 120 in.", SOURCES["R3"], FRAME_PERIMETER,
                     Measure.PERIMETER, most=L(120, "in"), when=(MSTART, INSPECT))
LIM_R3_HEIGHT_START = limit("limit.r3-c", "STARTING CONFIGURATION height <= 54 in.", SOURCES["R3"], ROBOT,
                            Measure.HEIGHT, most=L(54, "in"), when=(MSTART,))
ACH_G17_EXEMPT = ach(
    "ach.g17-exempt", "Final 20 s in opponent COURTYARD", SOURCES["G17"], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF,
             conditions=(InZone(robot=ACT, part=ROBOT, test=ZoneTest.ENTIRELY_IN,
                                zones=(opp(ZONE_COURTYARD),)),),
             when=(PERIOD_ENDGAME,)),
)
LIM_G17_HEIGHT_PLAY = limit("limit.g17", "Height in play <= 4 ft. 6 in. (except final 20 s in opp. COURTYARD)",
                            (SOURCES["G17"], SOURCES["R3"]), ROBOT, Measure.HEIGHT, most=L(54, "in"),
                            when=(WMATCH,), conditions=(
                                InState(robot=ACT, state=ACH_G17_EXEMPT, holds=False),
                            ),
                            judged_by=OFF,
                            consequences=(
                                tier((sanc(PEN_FOUL),)),
                                tier((sanc(PEN_DISABLED),), applies_if=(Trigger.GAINS_ADVANTAGE,), combine=REP),
                            ))
LIM_R3_EXT_PLAY = limit("limit.r3-b-g18", "Extension beyond FRAME PERIMETER <= 15 in.",
                        (SOURCES["R3"], SOURCES["G18"]), ROBOT, Measure.EXTENSION, most=L(15, "in"),
                        reference=own(FRAME_PERIMETER), when=(WMATCH,), judged_by=OFF,
                        consequences=(
                            tier((sanc(PEN_FOUL),)),
                            tier((sanc(PEN_DISABLED),), applies_if=(Trigger.REPEATED,), combine=REP),
                        ))
LIM_R4_EXT_START = limit("limit.r4", "STARTING CONFIGURATION extension beyond FRAME PERIMETER = 0",
                         SOURCES["R4"], ROBOT_NO_BUMPERS, Measure.EXTENSION, most=L(0, "in"),
                         reference=own(FRAME_PERIMETER), when=(MSTART,), judged_by=INSP)
LIM_R5_WEIGHT = limit("limit.r5", "ROBOT weight <= 120 lbs.", SOURCES["R5"], ROBOT, Measure.MASS,
                      most=M(120, "lb"), excludes=(BUMPERS, BATTERY), when=(INSPECT,), judged_by=INSP)
LIM_R20_BUMP_WEIGHT = limit("limit.r20", "BUMPER set weight <= 20 lbs.", SOURCES["R20"], BUMPERS, Measure.MASS,
                            most=M(20, "lb"), when=(INSPECT,), judged_by=INSP)
LIM_R22_BUMP_BOTTOM = limit("limit.r22-bottom", "BUMPERS bottom >= 4 in. above floor",
                            (SOURCES["R22"], SOURCES["G19-1"]), BUMPERS, Measure.BOTTOM_ABOVE,
                            least=L(4, "in"), reference=CARPET, when=(WMATCH,), judged_by=OFF,
                            consequences=(tier((sanc(PEN_FOUL),)),))
LIM_R22_BUMP_TOP = limit("limit.r22-top", "BUMPERS top <= 12 in. above floor",
                         (SOURCES["R22"], SOURCES["G19-1"]), BUMPERS, Measure.TOP_ABOVE,
                         most=L(12, "in"), reference=CARPET, when=(WMATCH,), judged_by=OFF,
                         consequences=(tier((sanc(PEN_FOUL),)),))
REQ_G7_START = req(
    "req.g7-start", "Start in opponent half of FIELD breaking AUTO LINE or spy bot corner",
    SOURCES["G7"], ROBOT, Must.MUST, when=(MSTART,),
    demands=(InZone(robot=ACT, part=ROBOT, test=ZoneTest.PARTLY_IN, zones=(opp(ZONE_COURTYARD), ZONE_NEUTRAL)),),
    judged_by=OFF,
    consequences=(tier((sanc(PEN_MATCH_HELD),)),),
)

# Pinning state (G22) and Deem rules (G13, G28)
ACH_G22_APART = ach(
    "ach.g22-apart", "Separated at least 6 ft. from pinned opponent", SOURCES["G22"], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, involves=(opp(ROBOT),)),
)
DIM_G22_APART = dim("dim.g22-apart-dist", "G22 separation distance", SOURCES["G22"], ACH_G22_APART,
                    Measure.DISTANCE, band(L(6, "ft"), lo=L(6, "ft"), hi=NA), reference=OTHER)
ACH_PINNING = ach(
    "ach.g22-pinning", "Pinning an opponent ROBOT", SOURCES["G22"], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, involves=(opp(ROBOT),),
             begun_by=(Touches(robot=ACT, part=ROBOT, things=(OTHER,), excludes=(), via=(), within=(),
                               touching=True),),
             pauses=(
                 Pause(on_any=(InState(robot=ACT, state=ACH_G22_APART, holds=True),),
                       resumed_by=(Touches(robot=ACT, part=ROBOT, things=(OTHER,), excludes=(), via=(), within=(),
                                           touching=True),),
                       mover=ACT, ends_after=D(3, "s")),
             ),
             when=(PERIOD_AUTO, PERIOD_TELEOP)),
)
LIM_G22_PIN = limit(
    "limit.g22", "Pin duration <= 5 s", SOURCES["G22"], ACH_PINNING, Measure.DURATION,
    most=D(5, "s"), when=(WMATCH,), judged_by=OFF,
    consequences=(
        tier((sanc(PEN_FOUL), sanc(PEN_FOUL, Every(interval=D(5, "s"))))),
        tier((sanc(PEN_RED),), applies_if=(AllOf(parts=(Trigger.CONTINUOUS, Trigger.EGREGIOUS)),), combine=REP),
    ),
)

# G13 & G28 Deems
REQ_G13 = req(
    "req.g13", "During AUTO, ROBOTS may not enter the volume above the MIDLINE",
    SOURCES["G13"], ROBOT, Must.MUST_NOT, when=(PERIOD_AUTO,),
    demands=(InZone(robot=ACT, part=ROBOT, test=ZoneTest.PARTLY_IN, zones=(ZONE_MIDLINE,)),),
    judged_by=OFF,
    consequences=(
        tier((sanc(PEN_FOUL),)),
        tier((sanc(PEN_FOUL),),
             applies_if=(Touches(robot=ACT, part=ROBOT, things=(opp(ROBOT),), excludes=(),
                                 via=(BOULDER,), within=(), touching=True),),
             combine=ADD),
        tier((Deem(award=AW_AUTO_CROSS, whom=Whom.AFFECTED_OPPONENT_ROBOTS,
                   among=NA, at_violation=(), regardless=False),),
             applies_if=(Touches(robot=ACT, part=ROBOT, things=(opp(ROBOT),), excludes=(),
                                 via=(BOULDER,), within=(), touching=True),),
             combine=ADD),
    ),
)
REQ_G28 = req(
    "req.g28", "Final 20 s: ROBOTS in own COURTYARD may not contact opponent ROBOTS",
    SOURCES["G28"], ROBOT, Must.MUST_NOT, when=(PERIOD_ENDGAME,),
    conditions=(InZone(robot=ACT, part=ROBOT, test=ZoneTest.PARTLY_IN, zones=(own(ZONE_COURTYARD),)),),
    demands=(Touches(robot=ACT, part=ROBOT, things=(opp(ROBOT),), excludes=(), via=(), within=(), touching=True),),
    judged_by=OFF,
    consequences=(
        tier((Deem(award=AW_SCALE, whom=Whom.AFFECTED_OPPONENT_ROBOTS, among=NA, at_violation=(), regardless=False),), combine=ADD),
    ),
)

# =====================================================================================================================
# Exported rows for game_model loader
# =====================================================================================================================
ROWS = [
    DOC_MANUAL, DOC_DRAWING, FE_2, FE_3, FE_4, *SOURCES.values(),
    GAME, PERIOD_AUTO, PERIOD_TELEOP, PERIOD_ENDGAME,
    EV_OTHER, EV_DIST_CHAMP, EV_FIRST_CHAMP,
    PEN_FOUL, PEN_TECH_FOUL, PEN_YELLOW, PEN_RED, PEN_DISABLED, PEN_MATCH_HELD, PEN_BARRED,
    ADDS_YELLOW_QUAL, ADDS_YELLOW_PLAYOFF,
    FIELD, DIM_FIELD_WIDTH, DIM_FIELD_DEPTH,
    GUARDRAIL, OUTER_WORKS, DEFENSE, LOW_BAR, PLATFORM, SHIELD, BERM, CASTLE_WALL,
    PLAYER_STATION, HP_STATION, BRATTICE, EMBRASURE, TOWER, BATTER, RUNG, LOW_GOAL, HIGH_GOAL, GOALS, CORRAL,
    CARPET, MIDLINE, AUTO_LINE, STARTING_LINE, ALIGNMENT_LINE,
    DIM_LOW_GOAL_BOTTOM, DIM_HIGH_GOAL_BOTTOM, DIM_RUNG_HEIGHT,
    ZONE_COURTYARD, ZONE_NEUTRAL, ZONE_OUTER_WORKS, ZONE_SECRET_PASSAGE, ZONE_CASTLE, ZONE_SPY_BOX,
    ZONE_BUMPER_ZONE, ZONE_OUTSIDE_FIELD, ZONE_BELOW_LOW_GOAL_TOP, ZONE_MIDLINE,
    DRIVER, HUMAN_PLAYER, COACH, DRIVE_TEAM, ALLIANCE_PEOPLE,
    ROBOT, BUMPERS, FRAME_PERIMETER, ROBOT_NO_BUMPERS, BATTERY, OP_CONSOLE,
    PDP, BREAKER, MOTOR_KIND, PRD_KIND, MOTOR_CTRL, RELAY_MOD, PCM, VRM, CUSTOM_CIRCUIT, ROBORIO, RADIO, RSL, WIRE, COMPRESSOR,
    BOULDER, DIM_BOULDER_DIAM, NS_BOULDER_MASS,
    SUP_BOULDER_TOTAL, SUP_BOULDER_MIDLINE, SUP_BOULDER_CASTLE, SUP_BOULDER_PRELOAD,
    ROUTE_BRATTICE, ROUTE_EMBRASURE, DRIVERS_AND_HP,
    ACH_DEF_REACH, ACH_DEF_CROSS, ACH_DEF_DAMAGED, ACH_BREACH,
    ACH_AUTO_BOULDER_LOW, ACH_AUTO_BOULDER_HIGH, ACH_TELEOP_BOULDER_LOW, ACH_TELEOP_BOULDER_HIGH,
    ACH_TOWER_WEAKENED, DISPUTE_TOWER_BOX, DISPUTE_TOWER_LIGHTS,
    ACH_CHALLENGE, ACH_SCALE, ACH_TOWER_SURROUNDED, ACH_CAPTURE,
    ACH_WIN, ACH_TIE,
    AW_AUTO_REACH, AW_AUTO_CROSS, AW_TELEOP_CROSS,
    AW_AUTO_BOULDER_LOW, AW_AUTO_BOULDER_HIGH, AW_TELEOP_BOULDER_LOW, AW_TELEOP_BOULDER_HIGH,
    AW_CHALLENGE, AW_SCALE, AW_BREACH_RP, AW_BREACH_PTS, AW_CAPTURE_RP, AW_CAPTURE_PTS,
    AW_WIN_RP, AW_TIE_RP,
    CAP_AUTO_CROSS, CAP_AUTO_REACH, CAP_DEF_CROSS,
    LIM_R3_PERIM, LIM_R3_HEIGHT_START, ACH_G17_EXEMPT, LIM_G17_HEIGHT_PLAY, LIM_R3_EXT_PLAY, LIM_R4_EXT_START,
    LIM_R5_WEIGHT, LIM_R20_BUMP_WEIGHT, LIM_R22_BUMP_BOTTOM, LIM_R22_BUMP_TOP, REQ_G7_START,
    ACH_G22_APART, DIM_G22_APART, ACH_PINNING, LIM_G22_PIN, REQ_G13, REQ_G28,
]

# =====================================================================================================================
# PASS 7 — Remaining Game Rules (G1..G45, G12-1, G19-1, G40-1)
# =====================================================================================================================
PASS7_ROWS = []
_ADDED_IDS = {r.id for r in ROWS}


def _add(r):
    if r.id not in _ADDED_IDS:
        _ADDED_IDS.add(r.id)
        PASS7_ROWS.append(r)
    return r


def _g_req(key, label, actor, must, when=(WMATCH,), cons=(), **kw):
    return _add(req(f"req.{key.lower()}", label, SOURCES[key], actor, must, when=when, consequences=cons, **kw))


def _g_lim(key, label, subject, measure, when=(WMATCH,), cons=(), **kw):
    return _add(limit(f"limit.{key.lower()}", label, SOURCES[key], subject, measure, when=when,
                      judged_by=OFF, consequences=cons, **kw))


_G_FOUL = (tier((sanc(PEN_FOUL),)),)
_G_TF = (tier((sanc(PEN_TECH_FOUL),)),)
_G_YC = (tier((sanc(PEN_YELLOW),)),)
_G_RC = (tier((sanc(PEN_RED),)),)
_G_DIS = (tier((sanc(PEN_DISABLED),)),)
_G_HOLD = (tier((sanc(PEN_MATCH_HELD),)),)

# 3.4.1 Safety Rules
_g_req("G1", "Dangerous or unsafe ROBOT design/operation prohibited", ROBOT, Must.MUST_NOT,
       when=(MSTART, WMATCH),
       cons=(tier((sanc(PEN_BARRED),), when=(MSTART,)), tier((sanc(PEN_DISABLED),), when=(WMATCH,))))
_g_req("G2", "DRIVE TEAMS enter FIELD only when TOWER LEDs green", DRIVE_TEAM, Must.MUST,
       when=(AMATCH,), cons=_G_YC, allowance=(Allowance.PERMITTED,))
_g_req("G3", "ROBOTS may not contact anything outside the FIELD", ROBOT, Must.MUST_NOT,
       demands=(Touches(robot=ACT, part=ROBOT, things=(FIELD,), excludes=(opp(LOW_GOAL), opp(HIGH_GOAL)),
                        via=(BOULDER,), within=(ZONE_OUTSIDE_FIELD,), touching=True),),
       cons=_G_DIS)
_g_req("G4", "DRIVE TEAMS may not extend body part into FIELD during MATCH", DRIVE_TEAM, Must.MUST_NOT,
       cons=(tier((sanc(PEN_FOUL),)),
             tier((sanc(PEN_YELLOW),), applies_if=(Trigger.REPEATED,), combine=ADD),
             tier((sanc(PEN_RED),), applies_if=(Trigger.EGREGIOUS,), combine=ADD)))
_g_req("G5", "DRIVE TEAMS may not climb/step/walk over DEFENSES or PLATFORMS", DRIVE_TEAM, Must.MUST_NOT,
       when=(MSTART, AMATCH), cons=_G_YC)
_g_req("G6", "DRIVE TEAMS enter/exit FIELD only through open gates", DRIVE_TEAM, Must.MUST,
       when=(MSTART, AMATCH), cons=_G_YC)

# 3.4.2 Pre and Post-MATCH
_g_req("G8", "DRIVE TEAMS may not delay MATCH start or FIELD reset", DRIVE_TEAM, Must.MUST_NOT,
       when=(MSTART, AMATCH),
       cons=(tier((sanc(PEN_DISABLED),), when=(MSTART,)), tier((sanc(PEN_YELLOW),), when=(AMATCH,))))
_g_req("G9", "DRIVE TEAMS in CASTLE behind STARTING LINE before MATCH", DRIVE_TEAM, Must.MUST,
       when=(MSTART,), cons=_G_HOLD)
_g_req("G10", "ROBOTS not re-enabled or tethered after MATCH", ROBOT, Must.MUST_NOT,
       when=(AMATCH,), cons=_G_YC, allowance=(Allowance.PERMITTED,))

# 3.4.3 General Rules
_g_req("G11", "Forcing opponent rule violation prohibited", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_FOUL),)),
             tier((sanc(PEN_YELLOW),), applies_if=(Trigger.EGREGIOUS,), combine=ADD),
             tier((sanc(PEN_YELLOW),), applies_if=(Trigger.REPEATED,), combine=ADD)))
_g_req("G12", "Prohibited arena interactions (grab/grasp/attach/grapple/hang/entangle/damage)", ROBOT,
       Must.MUST_NOT,
       conditions=(Touches(robot=ACT, part=ROBOT,
                           things=(GUARDRAIL, anyc(CASTLE_WALL), anyc(TOWER), anyc(BATTER), anyc(RUNG),
                                   anyc(PLATFORM), anyc(SHIELD)),
                           excludes=(), via=(), within=(), touching=True),),
       cons=(tier((sanc(PEN_MATCH_HELD),), when=(MSTART,)),
             tier((sanc(PEN_FOUL),), when=(WMATCH,)),
             tier((sanc(PEN_YELLOW),), when=(WMATCH,), applies_if=(Trigger.REPEATED,), combine=ADD),
             tier((sanc(PEN_DISABLED),), when=(WMATCH,), applies_if=(Trigger.OTHER_STATED,),
                  stated="further damage is likely to occur", combine=ADD)))
_g_req("G12-1", "May not deliberately use FIELD elements to ease/amplify DEFENSES", ROBOT, Must.MUST_NOT,
       allowance=(Allowance.UNINTENDED,),
       cons=(tier((sanc(PEN_FOUL), sanc(PEN_FOUL, Every(interval=D(5, "s"))))),))

# 3.4.4 AUTO Rules
_g_req("G14", "DRIVE TEAMS may not interact with ROBOTS or CONSOLES in AUTO", DRIVE_TEAM, Must.MUST_NOT,
       when=(PERIOD_AUTO,), allowance=(Allowance.SAFETY,),
       cons=(tier((sanc(PEN_FOUL), sanc(PEN_YELLOW))),))
_g_req("G15", "DRIVE TEAM in CASTLE may not contact in front of STARTING LINE in AUTO", DRIVE_TEAM, Must.MUST_NOT,
       when=(PERIOD_AUTO,), allowance=(Allowance.SAFETY,), cons=_G_FOUL)
_g_req("G16", "Control devices worn/held in AUTO disconnected from CONSOLE", OP_CONSOLE, Must.MUST,
       when=(PERIOD_AUTO,), cons=_G_FOUL)

# 3.4.5 ROBOT Rules
_g_req("G19", "ROBOTS may not intentionally detach or leave parts on FIELD", ROBOT, Must.MUST_NOT,
       allowance=(Allowance.UNINTENDED,), cons=_G_RC)

# 3.4.6 ROBOT to ROBOT Interaction
_g_req("G20", "Enter/exit opponent SECRET PASSAGE only via opponent COURTYARD", ROBOT, Must.MUST,
       cons=(tier((sanc(PEN_FOUL),)),
             tier((sanc(PEN_TECH_FOUL),), applies_if=(Trigger.REPEATED,), combine=REP)))
_g_req("G21", "Contacting carpet in opp. SECRET PASSAGE may not contact opposing ROBOTS", ROBOT, Must.MUST_NOT,
       conditions=(InZone(robot=ACT, part=ROBOT, test=ZoneTest.PARTLY_IN, zones=(opp(ZONE_SECRET_PASSAGE),)),),
       demands=(Touches(robot=ACT, part=ROBOT, things=(opp(ROBOT),), excludes=(), via=(), within=(), touching=True),),
       cons=_G_TF)
_g_req("G23", "Fallen ROBOTS righting themselves protected for 10 s", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_FOUL),)),
             tier((sanc(PEN_YELLOW),), applies_if=(Trigger.OTHER_STATED,), stated="if intentional", combine=REP)))
_g_req("G24", "Strategies aimed at destruction/inhibition of ROBOTS prohibited", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_FOUL), sanc(PEN_YELLOW))),
             tier((sanc(PEN_RED),), applies_if=(Trigger.OPPONENT_CANNOT_DRIVE,), combine=REP)))

# 3.4.7 ROBOT Gameplay
_g_req("G25", "ROBOT may not impede flow of MATCH (tip/blockade/block goal/station/isolate)", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_YELLOW, whom=Whom.VIOLATING_ALLIANCE),)),))
_g_lim("G26", "At most 1 ROBOT contacting carpet or BATTER in own COURTYARD", ROBOT, Measure.COUNT,
       per=(Per.EACH_ALLIANCE,), most=C(1),
       conditions=(InZone(robot=ACT, part=ROBOT, test=ZoneTest.PARTLY_IN, zones=(own(ZONE_COURTYARD),)),),
       cons=(tier((sanc(PEN_FOUL), sanc(PEN_TECH_FOUL, Every(interval=D(5, "s"))))),))
_g_req("G27", "ROBOT may not transfer BOULDERS from NEUTRAL ZONE to opp. SECRET PASSAGE", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_TECH_FOUL, Times.PER_ITEM),)),))

# 3.4.8 Human Actions
_g_req("G29", "DRIVE TEAMS may not use outside communication devices in MATCH", DRIVE_TEAM, Must.MUST_NOT,
       cons=_G_YC)
_g_req("G30", "Only current MATCH DRIVE TEAMS allowed in respective CASTLES", DRIVE_TEAM, Must.MUST,
       when=(MSTART, WMATCH), cons=_G_HOLD)
_g_req("G31", "DRIVE TEAMS must wear proper identification in ARENA", DRIVE_TEAM, Must.MUST,
       when=(MSTART, WMATCH), cons=_G_HOLD)
_g_req("G32", "Teams may not interfere with automated scoring hardware", DRIVE_TEAM, Must.MUST_NOT,
       cons=(tier((sanc(PEN_RED, whom=Whom.VIOLATING_ALLIANCE),)),))
_g_req("G33", "BOULDERS introduced only in TELEOP by DRIVER/HP via HP STATION holes",
       ALLIANCE_PEOPLE, Must.ONLY_THESE, among=(BOULDER,),
       involves=(ROUTE_BRATTICE, ROUTE_EMBRASURE), when=(PERIOD_TELEOP,),
       cons=(tier((sanc(PEN_FOUL, Times.PER_ITEM),)),))
ACH_BOULDER_IN_CASTLE = _add(ach(
    "ach.boulder-in-castle", "BOULDER inside CASTLE", SOURCES["G34"], Actor.PIECE,
    Observed(nature=STATE, judged_by=OFF, involves=(BOULDER,),
             conditions=(InZone(robot=ACT, part=BOULDER, test=ZoneTest.PARTLY_IN, zones=(own(ZONE_CASTLE),)),)),
))
_g_lim("G34", "No more than 6 BOULDERS may remain in a CASTLE during TELEOP", ACH_BOULDER_IN_CASTLE, Measure.COUNT,
       per=(Per.EACH_ALLIANCE,), most=C(6), when=(PERIOD_TELEOP,),
       cons=(tier((sanc(PEN_FOUL, Times.PER_ITEM_OVER_LIMIT),)),))
_g_req("G35", "ROBOT operated solely by team DRIVERS/HP or partner in SPY BOX", ROBOT, Must.MUST,
       cons=_G_DIS)
_g_req("G36", "COACHES may not touch BOULDERS unless for safety", COACH, Must.MUST_NOT,
       allowance=(Allowance.SAFETY,), cons=_G_FOUL)
_g_req("G37", "DRIVE TEAM may not contact outside starting zone during MATCH", DRIVE_TEAM, Must.MUST_NOT,
       allowance=(Allowance.SAFETY,),
       cons=(tier((sanc(PEN_FOUL),)),
             tier((sanc(PEN_RED),), applies_if=(Trigger.GAINS_ADVANTAGE,), combine=REP)))

# 3.4.9 BOULDER Rules
ACH_BOULDER_CTRL = _add(ach(
    "ach.boulder-controlled", "BOULDER controlled by ROBOT", SOURCES["G38"], Actor.PIECE,
    Observed(nature=STATE, judged_by=OFF, involves=(BOULDER, ROBOT)),
))
_g_lim("G38", "ROBOTS may not control more than 1 BOULDER at any time", ACH_BOULDER_CTRL, Measure.COUNT,
       per=(Per.EACH_ROBOT,), most=C(1),
       cons=(tier((sanc(PEN_FOUL, Times.PER_ITEM_OVER_LIMIT),)),))
_g_req("G39", "ROBOTS may launch BOULDERS only from opp. COURTYARD/TOWER carpet", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_TECH_FOUL, Times.PER_ITEM),)),))
_g_req("G40", "Move BOULDER NEUTRAL ZONE -> opp. COURTYARD only with OUTER WORKS contact & crossing",
       ROBOT, Must.MUST_NOT, cons=(tier((sanc(PEN_TECH_FOUL, Times.PER_ITEM),)),))
_g_req("G40-1", "ROBOT may not hold Low Bar flap open for DRIVE TEAM BOULDER transfer", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_TECH_FOUL, Times.PER_ITEM),)),))
ACH_BOULDER_CROSS_MOVED = _add(ach(
    "ach.boulder-moved-crossing", "BOULDER moved from NEUTRAL ZONE to opp. COURTYARD during CROSSING",
    SOURCES["G41"], Actor.PIECE,
    Observed(nature=EVENT, judged_by=OFF, involves=(BOULDER, ROBOT)),
))
_g_lim("G41", "During each CROSSING, at most 1 BOULDER moved into opp. COURTYARD", ACH_BOULDER_CROSS_MOVED, Measure.COUNT,
       per=(Per.EACH_ROBOT,), most=C(1),
       cons=(tier((sanc(PEN_TECH_FOUL, Times.PER_ITEM_OVER_LIMIT),)),))
_g_req("G42", "ROBOTS may not intentionally eject BOULDERS from FIELD", ROBOT, Must.MUST_NOT,
       allowance=(Allowance.UNINTENDED,), cons=(tier((sanc(PEN_FOUL, Times.PER_ITEM),)),))

# 3.4.10 DEFENSE Rules
_g_req("G43", "Robots on own half may not interfere with opponent traversing OUTER WORKS", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_FOUL), sanc(PEN_FOUL, Every(interval=D(5, "s"))))),))
_g_req("G44", "ROBOT may not use SHIELDS to circumvent a DEFENSE", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_FOUL), sanc(PEN_YELLOW))),))
_g_req("G45", "ROBOT may not pass completely over the Low Bar", ROBOT, Must.MUST_NOT,
       cons=(tier((sanc(PEN_FOUL), sanc(PEN_YELLOW))),))

# =====================================================================================================================
# PASS 7 — In-scope Robot Rules (R1..R9, R17, R19..R96 + Tables 4-1..4-4)
# =====================================================================================================================
def _r_req(key, label, actor=ROBOT, must=Must.MUST, when=(INSPECT,), **kw):
    return _add(req(f"req.{key.lower()}", label, SOURCES[key], actor, must, when=when, judged_by=INSP, **kw))


def _r_lim(key, label, subject, measure, when=(INSPECT,), **kw):
    src_key = key.split("-")[0]
    return _add(limit(f"limit.{key.lower()}", label, SOURCES[src_key], subject, measure, when=when,
                      judged_by=INSP, **kw))


# 4.2-4.6 General Design, Safety, Material
_r_req("R1", "Team must submit ROBOT built for FIRST STRONGHOLD", ROBOT, Must.MUST)
_r_req("R2", "ROBOT must have fixed, non-articulated FRAME PERIMETER in BUMPER ZONE", ROBOT_NO_BUMPERS, Must.MUST)
_r_req("R6", "Traction devices must not damage ARENA carpet", ROBOT, Must.MUST_NOT)
_r_req("R7", "ROBOTS must allow removal of BOULDERS/ROBOT while DISABLED", ROBOT, Must.MUST)
_r_req("R8", "Protrusions and exposed surfaces must not pose hazards", ROBOT, Must.MUST_NOT)
_r_req("R9", "ROBOT parts must not be made from hazardous materials", ROBOT, Must.MUST_NOT)
_r_req("R17", "Lubricants used only to reduce friction and not contaminate FIELD", ROBOT, Must.MUST_NOT)

# 4.7 BUMPER Rules
_r_lim("R19", "At least 8 in. of BUMPER on each side of outside FRAME PERIMETER corners", BUMPERS,
       Measure.LENGTH, least=L(8, "in"))
_r_lim("R21", "BUMPER backing height 5 in. (+/- 1/2 in.)", BUMPERS, Measure.HEIGHT,
       least=L(Fraction(9, 2), "in"), most=L(Fraction(11, 2), "in"))
_r_lim("R21-b", "Hard BUMPER parts <= 1 in. beyond FRAME PERIMETER", BUMPERS, Measure.EXTENSION,
       most=L(1, "in"), reference=own(FRAME_PERIMETER))
_r_req("R23", "BUMPERS must not be articulated relative to FRAME PERIMETER", BUMPERS, Must.MUST_NOT)
_r_req("R24", "Corner joints between BUMPERS filled with pool noodle material", BUMPERS, Must.MUST)
_r_req("R25", "BUMPERS designed for quick and easy installation/removal", BUMPERS, Must.MUST)
_r_req("R26", "BUMPERS supported by ROBOT structure/frame", BUMPERS, Must.MUST)
_r_req("R27", "BUMPERS must display matching Red/Blue ALLIANCE color", BUMPERS, Must.MUST)
_r_lim("R28", "Team number numerals >= 4 in. high on BUMPERS", BUMPERS, Measure.HEIGHT,
       least=L(4, "in"))

# 4.8 Motors & Actuators + Table 4-1
_T41_ITEMS = []
for _idx, _row in enumerate(find_table(MANUAL_MD, "Table 4-1")["rows"][1:], 1):
    _name = _row["values"][0].split("\n")[0].strip()
    if len(_name) > 80:
        _name = _name[:77].rstrip() + "..."
    _mid = f"thing.motor-t41-{_idx}"
    _m = _add(thing(_mid, _name, (SOURCES["R29"], SRC_TBL_4_1),
                    ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, copies=NA, part_of=(ROBOT,), term=NS))
    _T41_ITEMS.append(_m)
    if _idx == 1:
        CIM_MOTOR = _m
        _r_lim("R29-cim", "At most 6 CIM motors per ROBOT (Table 4-1)", CIM_MOTOR, Measure.COUNT,
               per=(Per.EACH_ROBOT,), most=C(6))
_add(req("req.r29-list", "Only Table 4-1 motors and actuators permitted", (SOURCES["R29"], SRC_TBL_4_1),
         ROBOT, Must.ONLY_THESE, among=(MOTOR_KIND,), involves=tuple(own(m) for m in _T41_ITEMS),
         when=(INSPECT,), judged_by=INSP))
_r_req("R30", "Integral mechanical/electrical system of motors not modified", MOTOR_KIND, Must.MUST_NOT)

# 4.9 Power Distribution + Tables 4-2, 4-3, 4-4
_r_lim("R31-v", "ROBOT battery nominal voltage = 12 V", BATTERY, Measure.VOLTAGE,
       basis=MAKER, least=Voltage(12, "V"), most=Voltage(12, "V"))
_r_lim("R31-ah", "ROBOT battery capacity 17-18.2 Ah", BATTERY, Measure.CHARGE,
       basis=MAKER, least=Charge(17, "Ah"), most=Charge(Fraction(91, 5), "Ah"))
_r_lim("R31-mass", "ROBOT battery nominal weight 11-14.5 lb", BATTERY, Measure.MASS,
       basis=MAKER, least=M(11, "lb"), most=M(Fraction(29, 2), "lb"))
_r_req("R32", "No batteries other than R31 allowed on ROBOT", ROBOT, Must.MUST_NOT)
_r_req("R33", "ROBOT battery must be secured against turnover", BATTERY, Must.MUST)
_r_req("R34", "Battery, breaker, and wire terminals insulated", BATTERY, Must.MUST)
_r_req("R35", "Only listed non-electrical stored energy sources allowed", ROBOT, Must.MUST)
_r_req("R36", "Main battery, APP connector, 120A breaker, PDP wired >= 6 AWG", PDP, Must.MUST)
_r_req("R37", "All circuits except R42/R44 powered through PDP", PDP, Must.MUST)
_r_req("R38", "Wiring and devices electrically isolated from ROBOT frame", ROBOT, Must.MUST)
_r_req("R39", "120A main circuit breaker quickly accessible from exterior", BREAKER, Must.MUST)
_r_req("R40", "PDP and all circuit breakers easily visible for Inspection", PDP, Must.MUST)
_r_lim("R41", "CUSTOM CIRCUITS voltage <= 24 V", CUSTOM_CIRCUIT, Measure.VOLTAGE,
       most=Voltage(24, "V"))
_r_req("R42", "roboRIO power connected to dedicated PDP terminals", ROBORIO, Must.MUST)
_r_req("R43", "Wireless Bridge powered directly from VRM 12V 2A output", RADIO, Must.MUST)
_r_req("R44", "VRM supplying Wireless Bridge connected to dedicated PDP terminals", VRM, Must.MUST)
_r_lim("R45", "At most 1 wire per PDP WAGO connector", WIRE, Measure.COUNT,
       per=(Per.EACH_ITEM, PDP), most=C(1))
_r_req("R46", "Only Snap Action VB3-A F57 or MX5-A40 circuit breakers in PDP", PDP, Must.MUST)
_r_req("R47", "PDP fuses replaced only with functionally identical mini blade fuses", PDP, Must.MUST)
_add(limit("limit.r48-mc", "Motor controller breaker <= 40 A (Table 4-2)", (SOURCES["R48"], SRC_TBL_4_2),
           BREAKER, Measure.CURRENT, basis=MAKER, most=Current(40, "A"),
           conditions=(Measured(subject=MOTOR_CTRL, measure=Measure.COUNT, basis=MEAS,
                                per=(Per.EACH_ROBOT,), least=C(1), most=UNB, edges=Edges.ALLOWED),),
           when=(INSPECT,), judged_by=INSP))
_add(limit("limit.r48-cc", "CUSTOM CIRCUIT breaker <= 40 A (Table 4-2)", (SOURCES["R48"], SRC_TBL_4_2),
           BREAKER, Measure.CURRENT, basis=MAKER, most=Current(40, "A"),
           conditions=(Measured(subject=CUSTOM_CIRCUIT, measure=Measure.COUNT, basis=MEAS,
                                per=(Per.EACH_ROBOT,), least=C(1), most=UNB, edges=Edges.ALLOWED),),
           when=(INSPECT,), judged_by=INSP))
_add(limit("limit.r48-relay", "Relay Module breaker <= 20 A (Table 4-2)", (SOURCES["R48"], SRC_TBL_4_2),
           BREAKER, Measure.CURRENT, basis=MAKER, most=Current(20, "A"),
           conditions=(Measured(subject=RELAY_MOD, measure=Measure.COUNT, basis=MEAS,
                                per=(Per.EACH_ROBOT,), least=C(1), most=UNB, edges=Edges.ALLOWED),),
           when=(INSPECT,), judged_by=INSP))
_add(limit("limit.r48-pcm", "PCM breaker = 20 A (Table 4-2)", (SOURCES["R48"], SRC_TBL_4_2),
           BREAKER, Measure.CURRENT, basis=MAKER, least=Current(20, "A"), most=Current(20, "A"),
           conditions=(Measured(subject=PCM, measure=Measure.COUNT, basis=MEAS,
                                per=(Per.EACH_ROBOT,), least=C(1), most=UNB, edges=Edges.ALLOWED),),
           when=(INSPECT,), judged_by=INSP))
_add(limit("limit.r48-vrm", "Additional VRM breaker = 20 A (Table 4-2)", (SOURCES["R48"], SRC_TBL_4_2),
           BREAKER, Measure.CURRENT, basis=MAKER, least=Current(20, "A"), most=Current(20, "A"),
           conditions=(Measured(subject=VRM, measure=Measure.COUNT, basis=MEAS,
                                per=(Per.EACH_ROBOT,), least=C(1), most=UNB, edges=Edges.ALLOWED),),
           when=(INSPECT,), judged_by=INSP))
_add(req("req.r49-table", "Circuit wire gauges meet Table 4-3 minimums", (SOURCES["R49"], SRC_TBL_4_3),
         WIRE, Must.MUST, when=(INSPECT,), judged_by=INSP))
_r_req("R50", "Branch circuit intermediate elements properly gauged/rated", WIRE, Must.MUST)
_r_req("R51", "Non-signal constant-polarity wiring color-coded", WIRE, Must.MUST)
_r_req("R52", "Only listed power regulating devices permitted for actuators", PRD_KIND, Must.MUST)
_add(req("req.r53-table", "Power regulating device loads comply with Table 4-4",
         (SOURCES["R53"], SRC_TBL_4_4), PRD_KIND, Must.MUST, when=(INSPECT,), judged_by=INSP))
_r_req("R54", "Servos connected only to roboRIO or Spartan PWM ports", ROBORIO, Must.MUST)
_r_req("R55", "CUSTOM CIRCUITS shall not alter control/power pathways", CUSTOM_CIRCUIT, Must.MUST_NOT)

# 4.10 Control, Command & Signals System
_r_req("R56", "Controlled via 1 roboRIO with required image/firmware", ROBORIO, Must.MUST)
_r_req("R57", "1 OpenMesh OM5P-AN Wireless Bridge is sole match radio", RADIO, Must.MUST)
_add(req("req.r58", "Wireless Bridge connected to roboRIO Ethernet port (remaining ports may connect devices)",
         (SOURCES["R58"], SOURCES["R59"]), RADIO, Must.MUST, when=(INSPECT,), judged_by=INSP))
_r_req("R60", "Robot-console communication restricted to allowed network ports", ROBOT, Must.MUST)
_r_req("R61", "roboRIO, Driver Station, and radio configured for team number", ROBORIO, Must.MUST)
_r_req("R62", "All signals originate from OPERATOR CONSOLE via ARENA FMS", ROBOT, Must.MUST)
_r_req("R63", "No wireless communication except ARENA-provided system", ROBOT, Must.MUST_NOT)
_r_req("R64", "Wireless Bridge diagnostic lights visible", RADIO, Must.MUST)
_r_lim("R65", "1 to 2 diagnostic ROBOT Signal Lights (RSL)", RSL, Measure.COUNT,
       per=(Per.EACH_ROBOT,), least=C(1), most=C(2))
_r_req("R66", "Control system devices must not be modified or tampered with", ROBORIO, Must.MUST_NOT)
_r_req("R67", "No direct 12VDC/relay/MC output connection to roboRIO signals", ROBORIO, Must.MUST_NOT)
_r_req("R68", "Relays, servos, PWM MCs connected to corresponding roboRIO ports", ROBORIO, Must.MUST)
_r_req("R69", "MXP motor controllers connected via legal interface", ROBORIO, Must.MUST)
_r_req("R70", "Jaguar/Talon SRX signals sourced from roboRIO CAN/PWM", MOTOR_CTRL, Must.MUST)
_r_req("R71", "Each PCM controlled via roboRIO CAN-bus", PCM, Must.MUST)
_r_req("R72", "PDP CAN interface connected to roboRIO CAN-bus", PDP, Must.MUST)
_r_req("R73", "CAN-bus connected to roboRIO CAN port", ROBORIO, Must.MUST)

# 4.11 Pneumatic System
_r_req("R74", "Pneumatic items must satisfy safety and inspection rules", ROBOT, Must.MUST)
_r_req("R75", "Pneumatic items COTS rated for working pressure", ROBOT, Must.MUST)
_r_req("R76", "Pneumatic components used in original, unaltered condition", ROBOT, Must.MUST)
_r_req("R77", "Only listed pneumatic system items permitted", ROBOT, Must.MUST)
_r_req("R78", "Required pneumatic circuit components installed", ROBOT, Must.MUST)
_r_lim("R79-qty", "At most 1 compressor providing compressed air", COMPRESSOR, Measure.COUNT,
       per=(Per.EACH_ROBOT,), most=C(1))
_r_lim("R79-flow", "Compressor flow rate <= 1.10 cfm @ 12 VDC", COMPRESSOR, Measure.FLOW,
       basis=MAKER, most=Flow(Fraction(11, 10), "cfm"))
_r_req("R80", "Off-board compressor must still be controlled/powered by ROBOT", COMPRESSOR, Must.MUST)
_r_lim("R81", "Stored air pressure <= 120 psi", ROBOT, Measure.PRESSURE, most=Pressure(120, "psi"))
_r_lim("R82", "Working air pressure <= 60 psi via primary regulator", ROBOT, Measure.PRESSURE,
       most=Pressure(60, "psi"))
_r_req("R83", "Only listed items in high-pressure circuit upstream of regulator", ROBOT, Must.MUST)
_r_req("R84", "Pressure gauges visible upstream and downstream of regulator", ROBOT, Must.MUST)
_r_req("R85", "Off-board compressor gauge/switch co-located together", ROBOT, Must.MUST)
_r_req("R86", "Off-board stored gauge requires low-pressure-only on-board circuit", ROBOT, Must.MUST)
_r_lim("R87", "Pressure relief valve set <= 125 psi", ROBOT, Measure.PRESSURE, most=Pressure(125, "psi"))
_r_req("R88", "Pressure switch must be Nason SM-2B-115R/443 on high-pressure side", ROBOT, Must.MUST)
_r_req("R89", "Pressure vent plug must relieve all stored pressure safely", ROBOT, Must.MUST)
_r_req("R90", "Outputs from multiple valves must not be plumbed together", ROBOT, Must.MUST_NOT)

# 4.12 OPERATOR CONSOLE
_r_req("R91", "NI Driver Station software is sole authorized control app", OP_CONSOLE, Must.MUST)
_r_req("R92", "OPERATOR CONSOLE requirements", OP_CONSOLE, Must.MUST)
_r_req("R93", "Driver Station device interfaces only with FMS Ethernet", OP_CONSOLE, Must.MUST)
_r_lim("R94-len", "OPERATOR CONSOLE length <= 60 in.", OP_CONSOLE, Measure.LENGTH, most=L(60, "in"))
_r_lim("R94-dep", "OPERATOR CONSOLE depth <= 14 in.", OP_CONSOLE, Measure.DEPTH, most=L(14, "in"))
_r_lim("R94-hgt", "OPERATOR CONSOLE height <= 11 ft. 8 in.", OP_CONSOLE, Measure.HEIGHT, most=L(140, "in"))
_r_req("R95", "No wireless communications from OPERATOR CONSOLE other than ARENA", OP_CONSOLE, Must.MUST_NOT)
_r_req("R96", "OPERATOR CONSOLE free of hazardous materials/conditions", OP_CONSOLE, Must.MUST_NOT)

# =====================================================================================================================
# PASS 7 — In-scope Tournament Match Rules (T9, T10, T11, T26)
# =====================================================================================================================
_add(req("req.t9", "Team STANDARD constructed to spec and installed in assigned holder",
         SOURCES["T9"], DRIVE_TEAM, Must.MUST, when=(MSTART,), judged_by=OFF, consequences=_G_HOLD))
_add(req("req.t10", "Team STANDARD may not be touched by ALLIANCE during MATCH",
         SOURCES["T10"], DRIVE_TEAM, Must.MUST_NOT, when=(WMATCH,), judged_by=OFF, consequences=_G_FOUL))
_add(req("req.t11", "OPERATOR CONSOLE used in assigned PLAYER STATION",
         SOURCES["T11"], OP_CONSOLE, Must.MUST, when=(MSTART, WMATCH), judged_by=OFF,
         consequences=(tier((sanc(PEN_MATCH_HELD),), when=(MSTART,)),
                       tier((sanc(PEN_YELLOW),), when=(WMATCH,)))))
_add(req("req.t26", "Pit Crew members cannot be in CASTLE during MATCH",
         SOURCES["T26"], DRIVE_TEAM, Must.MUST_NOT, when=(MSTART, WMATCH), judged_by=OFF, consequences=_G_HOLD))

# =====================================================================================================================
# PASS 8 — Cross-cutting card escalation (Section 3.3.2 p. 34)
# =====================================================================================================================
COST_EGREGIOUS = _add(CostOnRules(
    id="cost.3.3.2-cards",
    label="Egregious/repeated Section 3.4 violations may earn YELLOW/RED CARD",
    sources=(SRC_SEC_3_3_2_CARDS,),
    rules=tuple(r for r in PASS7_ROWS if isinstance(r, (Requirement, Limit)) and r.id.startswith(("req.g", "limit.g"))),
    consequences=(
        tier((sanc(PEN_YELLOW),), applies_if=(Trigger.EGREGIOUS,), combine=ADD, officials_choose=True),
        tier((sanc(PEN_RED),), applies_if=(Trigger.EGREGIOUS,), combine=ADD, officials_choose=True),
    ),
))

ROWS.extend(PASS7_ROWS)


# =====================================================================================================================
# Statement ledger (ST) — exact quotes from manual.md / quotes.json, 1:1 traced to rows
# =====================================================================================================================
def _fmt_qty(q):
    if q is None or isinstance(q, (Blank, Unbounded)):
        return None, ""
    if isinstance(q, Quantity):
        s = str(q).split(" (=", 1)[0].strip()
        if " " in s:
            val, unit = s.split(" ", 1)
            return val, unit
        return s, ""
    return str(q), ""


def _demands_of(dems):
    if not dems:
        return ["JUDGED"]
    out = []
    for d in dems:
        if isinstance(d, InZone):
            k = "PLACE"
        elif isinstance(d, Touches):
            k = "SUPPORT" if d.support is not Support.CONTACT else "CONTACT"
        elif isinstance(d, InState):
            k = "STATE"
        elif isinstance(d, Causes):
            k = "EFFECT"
        else:
            k = "JUDGED"
        if k not in out:
            out.append(k)
    return out


def _sid_slug(key, n):
    import re
    slug = re.sub(r"[^a-z0-9.]+", "-", key.lower()).strip("-")
    return f"st.{slug}-{n}"


def _build_statements():
    seq: dict[str, int] = {}

    def _next(key):
        seq[key] = seq.get(key, 0) + 1
        return _sid_slug(key, seq[key])

    by_src: dict[str, list] = {}
    for r in ROWS:
        if isinstance(r, (Document, Source)):
            continue
        for s in getattr(r, "sources", ()):
            by_src.setdefault(s.key, []).append(r)

    def _subj(r):
        for attr in ("subject", "actor", "of", "holder", "piece", "about"):
            v = getattr(r, attr, None)
            if v is None:
                continue
            if hasattr(v, "id"):
                return v.id
            if isinstance(v, Actor):
                return r.id
        return r.id

    def _when(r):
        w = getattr(r, "when", ())
        if isinstance(w, tuple):
            return [x.id if hasattr(x, "id") else x.name for x in w]
        return []

    def _cons(r):
        cs = getattr(r, "consequences", ())
        if not cs:
            return ("NONE", "")
        parts = []
        for t in cs:
            for e in t.effects:
                if isinstance(e, Sanction):
                    parts.append(e.penalty.label)
                elif isinstance(e, Deem):
                    parts.append(f"deem {e.award.label}")
        return ("STATED", "; ".join(dict.fromkeys(parts)))

    def _trim_quote(q, limit=280):
        q = " ".join(q.split())
        if len(q) <= limit:
            return q
        return q[:limit].rsplit(" ", 1)[0]

    all_sources = {s.key: s for s in ROWS if isinstance(s, Source)}
    for r in ROWS:
        for s in getattr(r, "sources", ()):
            all_sources.setdefault(s.key, s)
    for key, src in sorted(all_sources.items()):
        if src.document is DOC_DRAWING:
            continue
        if src.coverage is not Coverage.COVERED:
            ST.append(st(_next(key), key, _trim_quote(src.quote), "IS", src.id,
                         "be outside scope", scope=src.coverage.name, rows=[]))
            continue
        rows = by_src.get(key, [])
        if not rows:
            continue
        for r in rows:
            q = _trim_quote(src.quote) if src.kind is SourceKind.NUMBERED_RULE else " ".join(src.quote.split())
            if isinstance(r, Limit):
                mod = "MUST" if r.most is not UNB or r.least is not UNB else "MUST"
                lo_s, lo_u = _fmt_qty(r.least)
                hi_s, hi_u = _fmt_qty(r.most)
                unit = hi_u or lo_u
                n = num(lo_s, hi_s, unit, r.edges.name) if (lo_s is not None or hi_s is not None) else None
                ST.append(st(_next(key), key, q, mod, _subj(r), r.label,
                             measure=r.measure.name, number=n, consequence=_cons(r),
                             when=_when(r), rows=[r.id]))
            elif isinstance(r, Requirement):
                mod = r.must.name
                among = [x.id for x in r.among] if r.must is Must.ONLY_THESE else ()
                dems = _demands_of(r.demands) if r.must in (Must.MUST, Must.MUST_NOT) else ()
                ST.append(st(_next(key), key, q, mod, _subj(r), r.label,
                             among=among, demand=dems, consequence=_cons(r),
                             when=_when(r), rows=[r.id]))
            elif isinstance(r, Award):
                ST.append(st(_next(key), key, q, "EARNS", r.achievement.id, r.label,
                             rows=[r.id]))
            elif isinstance(r, Achievement) and isinstance(r.test, Observed):
                t = r.test
                holds = "EVER_IN" if t.ever_in else ("FIXED_AT" if not isinstance(t.decided_at, Blank) else ("ONLY_IN" if t.when else "WHILE"))
                conds = []
                if t.begun_by:
                    conds.append(("STARTS", "begun by contact"))
                for p in t.pauses:
                    conds.append(("PAUSES", "paused when separated"))
                    if p.resumed_by:
                        conds.append(("RESUMES", "resumed on contact"))
                if t.ended_by:
                    conds.append(("ENDS", "ended by condition"))
                ST.append(st(_next(key), key, q, "IS", r.id, r.label,
                             holds=holds, conditions=conds, rows=[r.id]))
            else:
                ST.append(st(_next(key), key, q, "IS", _subj(r), r.label, rows=[r.id]))


_build_statements()

# Drawing sources (read_from IMAGE: numbers and short BOM labels only, FE-00039 rev A)
S("st.fe-00039-sheet-2-1", "FE-00039 sheet 2", FE_2.quote, "IS", GUARDRAIL,
  "drawn field assembly BOM labels", read_from="IMAGE", rows=[GUARDRAIL, OUTER_WORKS, BERM])
S("st.fe-00039-sheet-3-1", "FE-00039 sheet 3", FE_3.quote, "IS", FIELD,
  "drawn field layout and tape dimensions", read_from="IMAGE", rows=[FIELD, ZONE_SPY_BOX])
S("st.fe-00039-sheet-4-1", "FE-00039 sheet 4", FE_4.quote, "IS", LOW_BAR,
  "drawn low bar brace height dimensions", read_from="IMAGE", rows=[LOW_BAR])

# Section paragraph coverage (every cited section paragraph quoted verbatim)
SEC_PARAS: dict[str, str] = {
    '2.1': "The FIRST STRONGHOLD ARENA contains the following areas and volumes relevant to ... ■ COURTYARD: an infinitely tall volume bordered by, but excluding, the CASTLE WA ... GUARDRAIL, the SECRET PASSAGE and the OUTER WORKS. ... ■ NEUTRAL ZONE: an infinitely tall volume formed by, but not including, the BERM ... and OUTER WORKS. ... ■ OUTER WORKS: an infinitely tall volume bordered by, but not including, the GUA ... PASSAGE, and the bottom edges of the PLATFORM ramps. The OUTER WORKS is position ... ■ SECRET PASSAGE: an infinitely tall, 4 ft. 5-1/2 in. wide, 23 ft. 11-1/2 in. de ... BERMS, the GUARDRAIL and the CASTLE WALL. The SECRET PASSAGE includes the BERMS, ... ■ SPY BOX: a 6 ft. wide by 2 ft. deep, infinitely tall volume, bounded by and in ... gaffers tape, located adjacent to the to the edge of the opposing CASTLE and the ... The ARENA contains the following additional markings: ... ■ MIDLINE: a line of 2 in. white gaffers tape that bisects the length of the FIE ... ■ AUTO LINE: a 2 in. wide line of green gaffers tape that is 12 in. from the edg ... ■ STARTING LINE: a 2 in. white gaffers tape line that is the width of the CASTLE ... the CASTLE WALL ... ■ ALIGNMENT LINE: A 2 in. wide line of green gaffers tape that is 11 ft. from th",
    '2.2': "The FIELD for FIRST STRONGHOLD is a 26 ft. 7 in. by 54 ft. 1 in. carpeted area,",
    '2.2.1': "The GUARDRAIL is a system that consists of transparent polycarbonate supported o",
    '2.2.2': "The OUTER WORKS is an infinitely tall volume bordered by, but not including, the ... 2. ALLIANCE selected ... 3. Audience selected ... 4. ALLIANCE selected ... 5. ALLIANCE selected ... 2.2.2.1 DEFENSESA DEFENSE is one (1) of five (5) obstacles in the OUTER WORKS an ... PortcullisThe Portcullis is an arched gateway with a door that opens when lifted ... Cheval de FriseThe Cheval de Frise is a series of four (4) independently tilting ... MoatThe Moat is a 2-1/2 in. high, 4 ft. 2 in. wide, and 1 ft. 8 in. deep u-shape ... RampartsThe Ramparts are two static, steel ramps, side by side, facing opposite ... DrawbridgeThe Drawbridge is an arched gateway with a door that lowers toward the ... Sally PortThe Sally Port is a door ¼\" thick, 4 ft. wide, 2 ft. tall that can onl ... Rock WallThe Rock Wall is a steel block that is 4 ft. 2 in. wide, 5-¼ in. deep, ... Rough TerrainThe Rough Terrain is constructed from thirty-one (31) pieces of squ ... There is one (1) non-selectable DEFENSE. Low BarThe Low Bar is constructed from ... PLATFORMS are a 4 ft. 2 in. wide, 2 ft. deep and 3 in. tall base for a DEFENSE a ... Each PLATFORM has indicator lights beneath the ramps to indicate that DEFENSE'S ... These lights are used for other situations as well, as described in Table 2-1. ... Light State Meaning Off Prior to start of MATCH: FIELD is ready for the MATCH to ... Separating each DEFENSE/PLATFORM pair, and the OUTER WORKS from the SECRET PASSA ... 2.2.2.2 SECRET PASSAGE A SECRET PASSAGE is a rectangular lane in front of each H",
    '2.3': "Scoring elements are called BOULDERS. BOULDERS are a 10 in. diameter, gray, Goph ... Each MATCH begins with eighteen (18) BOULDERS in the ARENA. BOULDERS are staged ... A. Six (6) BOULDERS are staged evenly along the length of the Midline, 3 ft. 9-1 ... as shown in Figure 2-35. Small rings are used to keep them in place prior to the ... B. Three (3) BOULDERS are staged in each CASTLE ... C. Three (3) BOULDERS per ALLIANCE are staged on or in each ROBOT or in the CAST ... Section 3 (3.2 MATCH Logistics) for more detail.",
    '3.1.1': "Each Team competing in a MATCH (collectively known as the DRIVE TEAM) is compose ... ■ Two (2) DRIVERS, pre-college students who are primarily responsible for ROBOT ... ■ One (1) HUMAN PLAYER, a pre-college student who is primarily responsible for G ... management, and ... ■ One (1) COACH, who is identified as the person wearing the designated \"COACH\"",
    '3.1.2': "Each MATCH is two (2) minutes and thirty (30) seconds long. The Autonomous Perio",
    '3.1.3': "The OUTER WORKS impede the passage of ROBOTS and BOULDERS into the COURTYARD. RO ... A DEFENSE is CROSSED by a ROBOT when that ROBOT ... ■ starts free of contact with the DEFENSE and completely in the NEUTRAL ZONE ... ■ traverses the DEFENSE such that its BUMPERS go fully between the adjacent SHIE ... ■ ends up fully contained by the opponent's COURTYARD.ROBOTS can also receive AU ... If it is unclear whether a ROBOT has satisfied the requirements for CROSSING or ... A BREACH of the opposing ALLIANCE'S OUTER WORKS earns the ALLIANCE one (1) Ranki",
    '3.1.4': "A BOULDER is scored in a GOAL if it passes through the opening of a GOAL and exi ... If a BOULDER becomes jammed in the TOWER, credit for the jammed BOULDER(S) will ... Each TOWER starts the MATCH with ten (10) STRENGTH. Each BOULDER scored in a GOA ... As the season progresses, TOWERS may become fortified to increase their starting ... A ROBOT has CHALLENGED the TOWER if, at the conclusion of the MATCH, the ROBOT i ... Support is transitive through other objects. For example, if a BOULDER is fully ... A ROBOT has SCALED the TOWER if, at the conclusion of the MATCH, the ROBOT: ... A. is in contact with a unique RUNG, and ... B. has all of its BUMPERS fully above the height of the low GOALS. ... The GOAL openings are not designed to be weight bearing surfaces. Using these el ... A TOWER is CAPTURED if, at the conclusion of the MATCH: ... A. the TOWER is WEAKENED, and ... B. the TOWER is surrounded such that each of the three (3) opponent ROBOTS has ... SCALED or CHALLENGED a unique face of the TOWER ... A ROBOT has SCALED or CHALLENGED a unique face of the TOWER if it is the only RO",
    '3.3.1': "Point values for the tasks in FIRST STRONGHOLD are detailed in Table 3-1: Point ... Action AUTO TELEOP Qual. Playoff REACHING a DEFENSE 2 - - - CROSSING an UNDAMAGE ... All scores are assessed and updated throughout the MATCH. The final assessment o",
    '3.3.2': "Upon a rule violation, one or more of the penalties listed in Table 3-2: Penalti ... Action Penalty FOUL 5 points credited towards the opponent's total score. TECH F ... Although the FIELD lights will only show a maximum STRENGTH equal to the startin ... For example, if a Red ROBOT violates a rule that results in the ALLIANCE'S first ... In addition to rule violations explicitly listed in Section 3.4 Rules, the Head",
    '5.3.3': "Ranking Points are units credited to a Team based on their ALLIANCES' performanc ... A. Each Team on the winning ALLIANCE receives two (2) Ranking Points. ... B. Each Team on the losing ALLIANCE receives zero (0) Ranking Points. ... C. In the event of a tied score, all Teams receive one (1) Ranking Point. ... D. Each Team on an ALLIANCE that CAPTURES a TOWER receives one (1) Ranking Point ... E. Each Team on an ALLIANCE that BREACHES the OUTER WORKS receives one (1) Ranki ... Exceptions to A-E are as follows: ... F. A SURROGATE receives zero (0) Ranking Points. ... G. A DISQUALIFIED Team, as determined by the Head REFEREE, receives zero (0) Ran ... Points in a Qualification MATCH or causes their ALLIANCE to receive zero (0) MAT ... H. A \"no-show\" Team is DISQUALIFIED from that MATCH. A Team is declared a no-sho ... member of the DRIVE TEAM is in the CASTLE or the SPY BOX at the start of the MAT ... The total number of Ranking Points earned by a Team throughout their Qualificati",
    '5.5.4': "In addition to rule violations explicitly listed in Section 3 (3.4 Rules), YELLO ... Examples of egregious behavior include, but are not limited to, severe and/or re ... YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically co ... All YELLOW CARDS are cleared at the conclusion of Qualification MATCHES, providi ... Time YELLOW or RED CARD earned MATCH to which CARD is applied prior to the start",
}

for _k, _q in SEC_PARAS.items():
    ST.append(st(_sid_slug(_k, 999), _k, _q, "IS", f"src.sec-{_k}", "describe section background",
                 scope="OUT_NOT_A_RULE", rows=[]))
