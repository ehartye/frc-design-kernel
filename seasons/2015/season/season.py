"""2015 FIRST Robotics Competition, RECYCLE RUSH: the season, described from manual/manual.md only.

Written pass by pass (skills/season-rules-breakdown/SKILL.md). Reading log: `# READING:` lines at the rows.
"""

from datetime import date
from fractions import Fraction
import json
import sys
from pathlib import Path

from game_model import *
from game_model.manualtext import read_manual, tables

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = ROOT.parent.parent
QUOTES = json.loads((HERE / "quotes.json").read_text(encoding="utf-8"))
MANUAL_MD = read_manual(ROOT / "manual" / "manual.md")
ALL_TABLES = tables(MANUAL_MD)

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
    if isinstance(kw.get("consequence"), dict):
        c = kw["consequence"]
        kw["consequence"] = (c["kind"], c["words"])
    if isinstance(kw.get("number"), dict):
        n = kw["number"]
        kw["number"] = num(n["least"], n["most"], n["unit"], n["edges"])
    ST.append(st(sid, rule, quote, modality, subject, act, **kw))
    return sid


def own(x):
    return Copy(of=x, side=OWN)


def opp(x):
    return Copy(of=x, side=OPP)


def anyc(x):
    return Copy(of=x, side=ANY)


def L(val, unit="in"):
    return Length(Fraction(val) if isinstance(val, str) else val, unit)


def M(val, unit="lb"):
    return Mass(Fraction(val) if isinstance(val, str) else val, unit)


def D(val, unit="s"):
    return Duration(Fraction(val) if isinstance(val, str) else val, unit)


def I(val):
    return Instant(val)


def C(val):
    return Count(val)


def P(val):
    return Points(val)


def band(nom, lo=None, hi=None, exact=Exactness.NOMINAL):
    return Band(nominal=nom, least=nom if lo is None else lo, most=nom if hi is None else hi, exactness=exact)


def thing(ident, label, sources, kind, belongs=Belonging.SHARED, copies=C(1), part_of=(), members=(),
          leaves_out=(), roles=(), term=NS, ordered_by=()):
    return Thing(id=ident, label=label, sources=sources, term=term, kind=kind, belongs=belongs,
                 copies=copies, part_of=part_of, members=members, leaves_out=leaves_out,
                 roles=roles, ordered_by=ordered_by)


def zone(ident, label, sources, form=ZoneForm.VOLUME, belongs=Belonging.SHARED, copies=C(1),
         top=UNB, tape=Tape.EXCLUDED, part_of=(), term=NS):
    return Zone(id=ident, label=label, sources=sources, term=term, form=form, belongs=belongs,
                copies=copies, top=top, tape=tape, part_of=part_of)


def tier(effects, applies_if=(), when=(), stated="", combine=REP, officials_choose=False):
    if Trigger.OTHER_STATED not in applies_if:
        stated = ""
    return Tier(when=when, applies_if=applies_if, stated=stated, combine=combine,
                effects=effects, officials_choose=officials_choose)


def sanc(penalty, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT):
    return Sanction(penalty=penalty, times=times, whom=whom)


def req(ident, label, sources, actor, must, among=(), involves=(), excludes=(), demands=(),
        when=(), conditions=(), judged_by=OFF, allowance=(), consequences=(), events=()):
    return Requirement(id=ident, label=label, sources=sources, actor=actor, must=must, among=among,
                       involves=own_all(involves), excludes=own_all(excludes), demands=demands, when=when,
                       conditions=conditions, judged_by=judged_by, allowance=allowance,
                       consequences=consequences, events=events)


def own_all(items):
    return tuple(x if isinstance(x, Copy) or not hasattr(x, "belongs") or x.belongs == Belonging.SHARED else own(x) for x in items)


def lim(ident, label, sources, subject, measure, least=UNB, most=UNB, basis=MEAS, per=(Per.EACH_ITEM,),
        edges=Edges.ALLOWED, or_meets=(), only=(), reference=NA, tolerance=NA, events=(),
        excludes=(), when=(), conditions=(), judged_by=INSP, allowance=(), consequences=()):
    return Limit(id=ident, label=label, sources=sources, subject=subject, measure=measure, basis=basis,
                 per=per, least=least, most=most, edges=edges, or_meets=or_meets, only=only,
                 reference=reference, tolerance=tolerance, events=events, excludes=excludes,
                 when=when, conditions=conditions, judged_by=judged_by, allowance=allowance,
                 consequences=consequences)


def in_zone(robot, part, test, zones):
    return InZone(robot=robot, part=part, test=test, zones=zones)


def touches(robot, part, things=(), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT):
    return Touches(robot=robot, part=part, things=things, excludes=excludes, via=via,
                   within=within, touching=touching, support=support)


def in_state(robot, state, holds=True):
    return InState(robot=robot, state=state, holds=holds)


def measured(subject, measure, basis, per, least=UNB, most=UNB, edges=Edges.ALLOWED, groups=Groups.WHOLE):
    return Measured(subject=subject, measure=measure, basis=basis, per=per,
                    least=least, most=most, edges=edges, groups=groups)


# =====================================================================================================================
# PASS 3: Document, Sources and scope
# =====================================================================================================================
# READING: Terms follow references/needed-facts.md: defined glossary terms or section-introduced capitalized names.
# READING: The PDF prints no version mark and no issue date (checked cover, footers, p. 65); sha256 identifies it.
DOC = Document(
    id="doc.manual-2015",
    label="2015 FIRST Robotics Competition Game Manual",
    kind=DocKind.MANUAL,
    version="not printed",
    issued=NS,
    location="https://firstfrc.blob.core.windows.net/frcarchive/2015/2015-game-manual.pdf",
    sha256="fb0f1666040aba8353339674f240f81f1fbbe2ca1f565ea08aaf5a403eec9786",
)

DOC_DRAWING = Document(
    id="doc.fe-00038",
    label="2015 FRC Field Assembly (FE-00038 Rev 1)",
    kind=DocKind.DRAWING,
    version="FE-00038 Rev 1",
    issued=date(2015, 1, 12),
    location="https://firstfrc.blob.core.windows.net/frcarchive/2015/2015-layout-markings.pdf",
    sha256="a552a54e1e7903c76d738a239d3b55775dda71d797936e53997f6769728195bc",
)
FE_2 = Source(
    id="src.fe-00038-sheet-2", label="FE-00038 sheet 2", key="FE-00038 sheet 2",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=2, coverage=Coverage.COVERED,
    quote="FE-00038-01 (2) Driver's Station End Panel; FE-00038-02 (2) Guardrail; FE-00038-03 (2) 2015 Carpet, Red; FE-00038-04 (2) 2015 Carpet, Blue; FE-00038-10 (2) Driver's Station Starting Line; FE-00038-13 (2) Landmark Tape, Red, Blue; GE-15000 (2) Angle Wall Assembly; GE-15001 (2) Angle Wall Assembly; GE-15014 (7) Step Assembly; GE-15017 (2) Chute Plastic, Red; GE-15018 (2) Chute Plastic, Blue; GE-15021 (4) Backstop Bracket; GE-15022 (4) Backstop Base; GE-15023 (4) Backstop; GE-15025 (4) Scoring Platform Assembly; GE-15040 (2) Litter Bin",
)
FE_5 = Source(
    id="src.fe-00038-sheet-5", label="FE-00038 sheet 5", key="FE-00038 sheet 5",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=5, coverage=Coverage.COVERED,
    quote="646.88+3.00/-.00; 324.00+3.00/-.00; 163.00±1.00; 39.00±.50; 189.29±1.00; 12.50±.50",
)
FE_6 = Source(
    id="src.fe-00038-sheet-6", label="FE-00038 sheet 6", key="FE-00038 sheet 6",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=6, coverage=Coverage.COVERED,
    quote="2X 102.81; 2X 30.00±.50; 2X 37.00; 2X 51.00±.50; 2X 163.00; 6X 21.00±.50; 6X 48.00±.50; 4X 33.00±.50; 6X 107.00±.50; 2X 4.00",
)
FE_7 = Source(
    id="src.fe-00038-sheet-7", label="FE-00038 sheet 7", key="FE-00038 sheet 7",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=7, coverage=Coverage.COVERED,
    quote="21.50±.25; 59.17±.25; 33.75±.25; 18.50±.25; 12.25±.25; 30.75±.25; 112.0°±2.0°; 1.500",
)


def src(ident, label, key, kind, page, quote, coverage=Coverage.COVERED):
    return Source(id=ident, label=label, key=key, kind=kind, document=DOC,
                  page=page, quote=quote, coverage=coverage)


OUT_EVENT_RULES = {
    "G15": "Event conduct/civility rule across an FRC event; not play or robot construction.",
    "G28": "Event identification/attire rule (buttons, captain hat/armband).",
    "R14": "Bag-and-seal schedule on Stop Build Day outside match play and robot specs.",
    "R15": "Hands-off bagged robot schedule between Stop Build Day, events, and outside pit hours.",
    "R17": "Event load-in spare-parts withholding allowance weight limit, not the robot itself.",
    "T1": "Event venue safety eyewear/footwear rule.",
    "T2": "Practice field / pit wireless control policy outside matches.",
    "T3": "Practice field radio policy.",
    "T4": "Venue Wi-Fi / access point policy.",
    "T5": "Venue wireless interference/security policy.",
    "T7": "Team entry limit (one robot per team per competition season).",
    "T8": "Inspection eligibility rule before entering matches.",
    "T9": "Inspection presentation rule (bring all mechanisms to inspection).",
    "T10": "Re-inspection rule after modifications at an event.",
    "T11": "Bill of Materials presentation at inspection.",
    "T12": "Pit/machine-shop fabrication location rule at an event.",
    "T13": "Powered-off inspection safety procedure.",
    "T14": "Post-match Question Box clarification procedure.",
    "T15": "ARENA fault match replay procedure.",
    "T16": "Playoff timeout coupon submission procedure.",
    "T17": "Non-cascading timeout tournament procedure.",
    "T18": "Non-transferable timeout coupon rule.",
    "T19": "Backup team coupon tournament procedure.",
    "T20": "No timeout/backup request after stopped playoff match.",
}

RULES: dict[str, Source] = {}
for _k, _entry in QUOTES.items():
    _cov = Coverage.OUT_EVENT if _k in OUT_EVENT_RULES else Coverage.COVERED
    RULES[_k] = src(f"src.{_k.lower()}", f"Rule {_k}", _k, SourceKind.NUMBERED_RULE,
                    _entry["page"], _entry["text"], _cov)

# Non-rule sources (sections, tables, figures, glossary)
S1_1 = src("src.1.1", "Section 1.1 Game Summary", "1.1", SourceKind.SECTION, 3,
           "RECYCLE RUSH is a recycling-themed game designed for the 2015 FIRST Robotics Competition (FRC). ... "
           "The 27 ft. by 54 ft. playing Field is bisected by a small Step ... "
           "Each RECYCLE RUSH Match begins with a 15-second Autonomous Period ... "
           "remaining 2 minutes and 15 seconds of the Match, called the Teleop Period ... "
           "Except for the final matches, winners of individual matches will not be declared")
S2_1 = src("src.2.1", "Section 2.1 FIELD", "2.1", SourceKind.SECTION, 7,
           "The FIELD for RECYCLE RUSH is a 27 ft. by 54 ft. carpeted area, bound by and including GUARDRAILS and two (2) ALLIANCE WALLS. "
           "The FIELD is bisected by a STEP. ... dimensions stated in the manual are nominal.")
S2_1_1 = src("src.2.1.1", "Section 2.1.1 GUARDRAIL", "2.1.1", SourceKind.SECTION, 7,
             "The GUARDRAIL is a system that consists of a transparent polycarbonate shields supported on the top and the bottom by aluminum extrusion. ... "
             "There are four (4) gates in the GUARDRAIL ... minimum of 3 ft. 2 in. wide")
S2_1_2 = src("src.2.1.2", "Section 2.1.2 ALLIANCE WALL", "2.1.2", SourceKind.SECTION, 8,
             "Each end of the FIELD has an ALLIANCE WALL that is 6 ft. 6 in. tall, and consists of three (3) PLAYER STATIONS and two (2) HUMAN PLAYER STATIONS.")
S2_1_3 = src("src.2.1.3", "Section 2.1.3 SCORING PLATFORMS", "2.1.3", SourceKind.SECTION, 8,
             "Each ALLIANCE has two (2) SCORING PLATFORMS. Each SCORING PLATFORM is 1 ft. 8 in. wide, 2 in. tall, and 15 ft. 7 in. long. ... "
             "Platform Ramps are also made from White HDPE, but are not considered part of the SCORING PLATFORM. ... "
             "16-degree, 7.125 in. incline. ... "
             "Each SCORING PLATFORM is adjacent to a BACKSTOP and positioned such that the bottom edge of the Platform Ramp is 3 ft. 3 in. from the center of the Landmark. ... "
             "The BACKSTOP ... is 6 ft. 6 in. tall and 1 ft. 5 in. wide. ... "
             "The lowest graduating is such that the top edge of the tape is 9.375 in. from the top surface of the SCORING PLATFORM and then spaced every 11.875 in.")
S2_1_4 = src("src.2.1.4", "Section 2.1.4 STEP", "2.1.4", SourceKind.SECTION, 9,
             "The STEP is a wooden platform that bisects the FIELD. It is painted white and is 6.25 in. tall and 2 ft. 1 in. wide. "
             "Mounted to the sides of the STEP facing each ALLIANCE WALL is a 0.25 in. thick by 6.625 in. tall HDPE sheet (colored to match the ALLIANCE). "
             "This HDPE forms a .375 in. lip along both sides of the STEP.")
S2_1_5 = src("src.2.1.5", "Section 2.1.5 Zone Markings", "2.1.5", SourceKind.SECTION, 10,
             "AUTO ZONE: Marked by, but does not include, 2 in. lines of Burgundy or Navy gaffers tape corresponding to the ALLIANCE COLOR, "
             "each AUTO ZONE is a 6 ft. 2 in. wide infinitely tall volume that spans the width of the field and is located between each ALLIANCE’S Platform Ramps (each edge is 3 ft. 1 in. from the Landmark). ... "
             "LANDFILL ZONE: Bounded by, but does not include, the STEP, GUARDRAILS, and a 2 in. line of White gaffers tape ... "
             "Each LANDFILL ZONE is an infinitely tall volume that extends 4 ft. 3 in. from the edge of the STEP towards their ALLIANCE WALL. ... "
             "STAGING ZONES: Each ALLIANCE has three (3) STAGING ZONES ... include the tape, and are 4 ft. long by 1 ft. 9 in. wide.")
S2_1_6 = src("src.2.1.6", "Section 2.1.6 The Landmark", "2.1.6", SourceKind.SECTION, 10,
             "Each AUTO ZONE contains one (1) Landmark, which is centered across the width of the zone and located 13 ft. 7 in. from the ALLIANCE WALL. "
             "The Landmark is a 4 in. by 4 in. “+” sign defined by 2 in. gaffers tape that matches the ALLIANCE color.")
S2_2 = src("src.2.2", "Section 2.2 ALLIANCE STATIONS", "2.2", SourceKind.SECTION, 11,
           "Red and Blue ALLIANCE STATIONS are located on each end of the FIELD, behind the ALLIANCE WALLS ... "
           "The STARTING LINE is the width of the ALLIANCE STATION and is marked with 2 in. White gaffers tape that is 2 ft. 4 in. from the PLAYER STATIONS. ... "
           "Each ALLIANCE STATION contains one (1) Bin which contains LITTER.")
S2_2_1 = src("src.2.2.1", "Section 2.2.1 PLAYER STATIONS", "2.2.1", SourceKind.SECTION, 11,
             "Each ALLIANCE WALL includes three (3) PLAYER STATIONS. ... "
             "The shelf is 5 ft. 9 in. wide and 1 ft. deep. ... "
             "One Emergency Stop (E-Stop) button.")
S2_2_2 = src("src.2.2.2", "Section 2.2.2 HUMAN PLAYER STATION", "2.2.2", SourceKind.SECTION, 12,
             "The HUMAN PLAYER STATIONS connect the end PLAYER STATIONS to the GUARDRAILS. ... "
             "Each TOTE CHUTE opening is 1 ft. 3.25 in. tall by 1 ft. 6.5 in. wide, with the bottom of the opening located 1 ft. 6.5 in. above the carpet. ... "
             "A clear polycarbonate CHUTE DOOR is installed over the TOTE CHUTE opening ... "
             "The LITTER CHUTE is a 6 in. by 6 in. opening, with the bottom of the opening located 4 ft. 6 in. above the carpet. ... "
             "2.875 in. diameter hole in the shield.")
S2_2_3 = src("src.2.2.3", "Section 2.2.3 HUMAN PLAYER ZONE", "2.2.3", SourceKind.SECTION, 13,
             "The Red and Blue HUMAN PLAYER ZONES are located on each end of the FIELD, behind the ALLIANCE WALLS and each are bounded by the edge of the carpet, the HUMAN PLAYER STATION, the STARTING LINE, and White gaffers tape.")
S2_3_1 = src("src.2.3.1", "Section 2.3.1 TOTES", "2.3.1", SourceKind.SECTION, 13,
             "Each ALLIANCE has access to two (2) types of TOTES; Yellow TOTES (Pantone 109M) and Gray TOTES (Pantone 423M). "
             "Each TOTE is 26.9 in. long,16.9 in. wide, 12.1 in. tall, and made of a rigid plastic. Each TOTE weighs approximately 7.8 lbs. ... "
             "Each MATCH begins with 128 Gray TOTES and six (6) Yellow TOTES. ... "
             "A. Twelve (12) Gray TOTES are placed on the STEP. "
             "B. Twenty-eight (28) Gray TOTES are placed in each LANDFILL ZONE. "
             "C. Thirty (30) Gray TOTES are placed in each ALLIANCE STATION. "
             "D. One (1) Yellow TOTE is placed in each of the six (6) Taped Boxes")
S2_3_2 = src("src.2.3.2", "Section 2.3.2 RECYCLING CONTAINERS", "2.3.2", SourceKind.SECTION, 15,
             "Each RECYCLING CONTAINER is 28.8 in. tall (height includes lid), has a diameter of 21.9 in., and weighs approximately 8.65 lbs. ... "
             "There are ten (10) RECYCLING CONTAINERS on the FIELD at the start of the MATCH. There are four (4) on the STEP and one (1) in each STAGING ZONE.")
S2_3_3 = src("src.2.3.3", "Section 2.3.3 LITTER", "2.3.3", SourceKind.SECTION, 17,
             "Each LITTER is a solid core, green Pool Noodle, manufactured by Tundra (Part Number: SR20C). "
             "They are between 4 ft 7 in. and 4 ft. 11 in. in length and have an outside diameter of 2.6 in. ... "
             "Each ALLIANCE starts the MATCH with ten (10) LITTER, all of which are located in a white Bin. ... "
             "It is 30.5 in. tall with a diameter of 17.75 in.")
S3_1_1 = src("src.3.1.1", "Section 3.1.1 MATCH Timing", "3.1.1", SourceKind.SECTION, 19,
             "A MATCH is two (2) minutes and thirty (30) seconds long. "
             "The Autonomous Period (AUTO) is the first fifteen (15) seconds of the MATCH. "
             "The Teleoperated Period (TELEOP) is the remaining two (2) minutes and fifteen (15) seconds.")
S3_1_2 = src("src.3.1.2", "Section 3.1.2 Scoring", "3.1.2", SourceKind.SECTION, 19,
             "With the exception of UNPROCESSED LITTER, if the actions of one ALLIANCE cause any of the other ALLIANCE’S game elements that are in scoring position to no longer be in scoring position, the affected ALLIANCE will be credited points for the displaced game elements at the conclusion of the MATCH.",
             coverage=Coverage.OUT_NOT_A_RULE)
S3_1_2_1 = src("src.3.1.2.1", "Section 3.1.2.1 AUTO", "3.1.2.1", SourceKind.SECTION, 19,
               "A ROBOT SET occurs when all ROBOTS on an ALLIANCE move themselves to, and are fully contained by, their AUTO ZONE at the end of AUTO. "
               "A TOTE SET exists if all three (3) Yellow TOTES from an ALLIANCE are fully contained by the AUTO ZONE, but do not meet the requirements of a STACKED TOTE SET, at the end of AUTO. ... "
               "A CONTAINER SET exists if any three (3) RECYCLING CONTAINERS are fully contained by the AUTO ZONE at the end of AUTO. ... "
               "A STACKED TOTE SET exists if all three (3) Yellow TOTES from an ALLIANCE are arranged such that, at the end of AUTO: "
               "A. t he Yellow TOTES are stacked one on top of another in a single column, "
               "B. only the bottom-most Yellow TOTE is in contact with carpet in the AUTO ZONE, "
               "C. the entire structure is fully contained by the AUTO ZONE, and "
               "D. the entire structure is free of contact from ROBOTS")
S3_1_2_2 = src("src.3.1.2.2", "Section 3.1.2.2 Coopertition", "3.1.2.2", SourceKind.SECTION, 20,
               "A COOPERTITION SET exists when at least four (4) Yellow TOTES are fully supported by the STEP, but do not meet the requirements of a COOPERTITION STACK. ... "
               "A COOPERTITION STACK exists if at least four (4) Yellow TOTES are arranged such that: "
               "A. they are stacked one on top of another in a single column, "
               "B. the structure is fully supported by the STEP, and "
               "C. the entire structure is free of contact from ROBOTS for at least three (3) seconds ... "
               "“Support”, in reference to TOTES, for COOPERTITION, AUTO, and TELEOP, is transitive through other TOTES. ... "
               "ALLIANCES can earn points for either a COOPERTITION STACK or a COOPERTITION SET in a MATCH, but not both.")
S3_1_2_3 = src("src.3.1.2.3", "Section 3.1.2.3 TELEOP", "3.1.2.3", SourceKind.SECTION, 21,
               "A Gray TOTE is scored if it is fully supported by a SCORING PLATFORM and no portion of the TOTE extends above the top of the BACKSTOP. ... "
               "A RECYCLING CONTAINER is scored if it is fully supported by only scored Gray TOTES. Points for a scored RECYCLING CONTAINER are awarded based on the lowest LEVEL in which any portion of the RECYCLING CONTAINER resides. ... "
               "When a scored RECYCLING CONTAINER fully supports a LITTER, that LITTER is considered scored in or on that RECYCLING CONTAINER ... A maximum of one (1) LITTER will be scored per RECYCLING CONTAINER. ... "
               "LITTER is considered scored in a LANDFILL ZONE when it is fully contained within a LANDFILL ZONE, with each ALLIANCE credited for the LITTER scored in the LANDFILL ZONE on their side of the FIELD. ... "
               "ALLIANCES earn an UNPROCESSED LITTER Bonus for each LITTER that is fully contained by the opposite side of the FIELD, marked in their ALLIANCE’S color, and not scored in the LANDFILL ZONE or scored in a RECYCLING CONTAINER.")
S3_1_2_4 = src("src.3.1.2.4", "Section 3.1.2.4 Point Values", "3.1.2.4", SourceKind.SECTION, 23,
               "Point values for the tasks in RECYCLE RUSH are detailed in Table 3-1 and Table 3-2. ... "
               "COOPERTITION SETS and COOPERTITION STACKS will not receive points during the Playoff MATCHES. ... "
               "FIRST may alter each scoring value at the FIRST Championship. ... "
               "AUTO scores are assessed when the ARENA timer displays zero (0) at the conclusion of AUTO. "
               "TELEOP scores, with the exception of Coopertition, are assessed based on the state of the FIELD when the ARENA timer displays zero (0), or, if not all elements have come to rest, five (5) seconds after the ARENA timer displays zero (0).")
S3_1_3 = src("src.3.1.3", "Section 3.1.3 Penalty Assignment", "3.1.3", SourceKind.SECTION, 23,
             "Upon a rule violation, a FOUL will be issued and six (6) points will be decremented from the offending ALLIANCE’S score. "
             "The minimum score for an ALLIANCE in a MATCH is zero (0).")
S4_1_BUMPERS = src("src.4.1-bumpers", "Section 4.1 optional bumpers note", "4.1 (box)", SourceKind.NOTE, 31,
                   "Bumpers for Recycle Rush robots are optional. ... Bumpers, if present, are considered part of the robot, and are included as part of the robot size constraints per R3 and weight limit per R4.")
S5_3_3 = src("src.5.3.3", "Section 5.3.3 Qualification Average (QA)", "5.3.3", SourceKind.SECTION, 52,
             "A. Each Team receives MATCH Points equal to their ALLIANCE’s final score. ... "
             "B. A SURROGATE receives zero (0) MATCH Points. "
             "C. A DISQUALIFIED Team (including via a RED CARD) receives zero (0) MATCH Points. ... "
             "D. A “no-show” Team is DISQUALIFIED from that MATCH and receives zero (0) MATCH Points.",
             coverage=Coverage.OUT_EVENT)
S5_5_4 = src("src.5.5.4", "Section 5.5.4 YELLOW and RED CARDS", "5.5.4", SourceKind.SECTION, 58,
             "YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically converted to a RED CARD. ... "
             "A RED CARD results in DISQUALIFICATION. ... "
             "If a Team receives a RED CARD during the Playoff MATCHES, the entire ALLIANCE receives a RED CARD for that MATCH which results in zero (0) points for that MATCH. If in a Finals MATCH, the ALLIANCE loses the MATCH.")
S_GLOS_STARTING = src("src.glossary-starting-line", "Glossary STARTING LINE", "Glossary STARTING LINE", SourceKind.GLOSSARY, 65,
                      "STARTING LINE – the line, marked in white tape, located 2 ft. 6 in. behind the ALLIANCE WALL behind which DRIVE TEAM members must stay during AUTO.")
S_TABLE_3_1 = src("src.table-3-1", "Table 3-1: AUTO Point Values", "Table 3-1", SourceKind.TABLE, 23,
                  " ".join(r["quote"] for r in ALL_TABLES[3]["rows"]))
S_TABLE_3_2 = src("src.table-3-2", "Table 3-2: TELEOP Point Values", "Table 3-2", SourceKind.TABLE, 23,
                  " ".join(r["quote"] for r in ALL_TABLES[4]["rows"]))
S_TABLE_4_1 = src("src.table-4-1", "Table 4-1: Legal Motors", "Table 4-1", SourceKind.TABLE, 37,
                  " ".join(r["quote"] for r in ALL_TABLES[5]["rows"]))
S_TABLE_4_2 = src("src.table-4-2", "Table 4-2: Branch Circuit Protection", "Table 4-2", SourceKind.TABLE, 41,
                  " ".join(r["quote"] for r in ALL_TABLES[6]["rows"]))
S_TABLE_4_3 = src("src.table-4-3", "Table 4-3: Legal Wire Size", "Table 4-3", SourceKind.TABLE, 41,
                  " ".join(r["quote"] for r in ALL_TABLES[7]["rows"]))
S_TABLE_4_4 = src("src.table-4-4", "Table 4-4: Legal Power Regulating Device Use", "Table 4-4", SourceKind.TABLE, 42,
                  " ".join(r["quote"] for r in ALL_TABLES[8]["rows"]))
S_FIG_3_4 = src("src.fig-3-4", "Figure 3-4: RECYCLING CONTAINER scoring LEVELS", "Figure 3-4", SourceKind.FIGURE, 21,
                "Level 1 Level 2 Level 3 Level 4 Level 5 Level 6")

# Out-of-scope rule statements
for _k, _reason in OUT_EVENT_RULES.items():
    # READING: OUT_EVENT: {_k} — {_reason}
    S(f"st.{_k.lower()}-1", _k, RULES[_k].quote[:120], "IS", "game.2015", "govern event",
      scope="OUT_EVENT", consequence={"kind": "NONE", "words": ""})

# =====================================================================================================================
# PASS 4: Game, Periods, EventKinds, Penalties, AddsUp
# =====================================================================================================================
# READING: Game.name="RECYCLE RUSH", Game.year=2015 from cover page title and Section 1.1.
# READING: Game.momentary_under=D(3), Game.continuous_over=D(10): the 2015 manual uses "Momentary" (e.g. G18) without defining durations.
GAME = Game(
    id="game.2015",
    label="RECYCLE RUSH",
    sources=(S1_1, S3_1_1),
    alliances=C(2),
    robots_per_alliance=C(3),
    teams_per_alliance=C(3),
    match_end=I(150),
    momentary_under=D(3),
    continuous_over=D(10),
    evidence_cutoff=NS,
    year=2015,
    name="RECYCLE RUSH",
)

P_AUTO = Period(id="period.auto", label="AUTO", sources=(S3_1_1,), kind=PeriodKind.PHASE,
                start=I(0), end=I(15), control=Control.AUTONOMOUS)
P_TELEOP = Period(id="period.teleop", label="TELEOP", sources=(S3_1_1,), kind=PeriodKind.PHASE,
                  start=I(15), end=I(150), control=Control.DRIVER_OPERATED)
W_BEFORE_FINAL_20 = Period(id="period.before-final-20", label="TELEOP prior to final 20 seconds",
                           sources=(RULES["G33"],), kind=PeriodKind.WINDOW,
                           start=I(15), end=I(130), control=NA)

EV_OTHER = EventKind(id="event.other", label="Regional and District events",
                     sources=(S3_1_2_4,), level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
EV_CHAMP = EventKind(id="event.championship", label="FIRST Championship",
                     sources=(S3_1_2_4,), level=EventLevel.FIRST_CHAMPIONSHIP)

PEN_FOUL = Penalty(
    id="pen.foul",
    label="FOUL",
    sources=(S3_1_3,),
    term="FOUL",
    points_to_opponent=P(0),
    effect=PenaltyEffect.POINTS_DEDUCTED,
    points_deducted=P(6),
)
PEN_YELLOW = Penalty(
    id="pen.yellow-card",
    label="YELLOW CARD",
    sources=(S5_5_4,),
    term="YELLOW CARD",
    points_to_opponent=P(0),
    effect=PenaltyEffect.WARNING,
)
PEN_RED = Penalty(
    id="pen.red-card",
    label="RED CARD",
    sources=(S5_5_4,),
    term="RED CARD",
    points_to_opponent=P(0),
    effect=PenaltyEffect.DISQUALIFIED,
)
PEN_DISABLED = Penalty(
    id="pen.disabled",
    label="DISABLED",
    sources=(RULES["G1"],),
    term="DISABLED",
    points_to_opponent=P(0),
    effect=PenaltyEffect.DISABLED,
)
PEN_MATCH_HELD = Penalty(
    id="pen.match-held",
    label="MATCH held until corrected",
    sources=(RULES["G7"],),
    term=NS,
    points_to_opponent=P(0),
    effect=PenaltyEffect.MATCH_HELD,
)
PEN_BARRED = Penalty(
    id="pen.barred",
    label="Barred from match",
    sources=(RULES["G1"],),
    term=NS,
    points_to_opponent=P(0),
    effect=PenaltyEffect.BARRED,
)

ADDS_YELLOW_QUAL = AddsUp(
    id="adds.yellow-qual",
    label="Second YELLOW CARD becomes RED CARD (Qual)",
    sources=(S5_5_4,),
    penalty=PEN_YELLOW,
    count=C(2),
    becomes=PEN_RED,
    per=Per.EACH_TEAM,
    levels=QUAL,
)
ADDS_YELLOW_PLAYOFF = AddsUp(
    id="adds.yellow-playoff",
    label="Second YELLOW CARD becomes RED CARD (Playoff)",
    sources=(S5_5_4,),
    penalty=PEN_YELLOW,
    count=C(2),
    becomes=PEN_RED,
    per=Per.EACH_ALLIANCE,
    levels=PLAYOFF,
)

S("st.1.1-1", "1.1", "RECYCLE RUSH is a recycling-themed game designed for the 2015 FIRST Robotics Competition (FRC).",
  "IS", GAME, "be named", rows=[GAME], consequence={"kind": "NONE", "words": ""})
S("st.3.1.1-1", "3.1.1", "A MATCH is two (2) minutes and thirty (30) seconds long.",
  "IS", GAME, "last", measure="DURATION", number=num("150", "150", "s", "ALLOWED"),
  rows=[GAME], consequence={"kind": "NONE", "words": ""})
S("st.3.1.1-2", "3.1.1", "The Autonomous Period (AUTO) is the first fifteen (15) seconds of the MATCH.",
  "IS", P_AUTO, "last", measure="DURATION", number=num("15", "15", "s", "ALLOWED"),
  rows=[P_AUTO], consequence={"kind": "NONE", "words": ""})
S("st.3.1.1-3", "3.1.1", "The Teleoperated Period (TELEOP) is the remaining two (2) minutes and fifteen (15) seconds.",
  "IS", P_TELEOP, "last", measure="DURATION", number=num("135", "135", "s", "ALLOWED"),
  rows=[P_TELEOP], consequence={"kind": "NONE", "words": ""})
S("st.3.1.3-1", "3.1.3", "Upon a rule violation, a FOUL will be issued and six (6) points will be decremented from the offending ALLIANCE’S score.",
  "IS", PEN_FOUL, "decrement score by 6",
  rows=[PEN_FOUL], consequence={"kind": "NONE", "words": ""})
S("st.3.1.3-2", "3.1.3", "The minimum score for an ALLIANCE in a MATCH is zero (0).",
  "IS", PEN_FOUL, "floor score at zero", rows=[PEN_FOUL], consequence={"kind": "NONE", "words": ""})
S("st.5.5.4-1", "5.5.4", "YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically converted to a RED CARD.",
  "IS", ADDS_YELLOW_QUAL, "convert cards", rows=[PEN_YELLOW, PEN_RED, ADDS_YELLOW_QUAL, ADDS_YELLOW_PLAYOFF],
  consequence={"kind": "NONE", "words": ""})
S("st.3.1.2.4-ev", "3.1.2.4", "FIRST may alter each scoring value at the FIRST Championship.",
  "IS", EV_CHAMP, "be event kind", rows=[EV_OTHER, EV_CHAMP], consequence={"kind": "NONE", "words": ""})

# =====================================================================================================================
# PASS 5: Things, Zones, Pieces, Dimensions, Supplies, Routes, NotStated
# =====================================================================================================================
FIELD = thing("thing.field", "FIELD", (S2_1, FE_5), ThingKind.FIELD, term="FIELD")
CARPET = thing("thing.carpet", "Carpet", (S2_1, FE_2), ThingKind.FIXED_STRUCTURE, part_of=(FIELD,), term=NS)
GUARDRAIL = thing("thing.guardrail", "GUARDRAIL", (S2_1_1, FE_2), ThingKind.FIXED_STRUCTURE, part_of=(FIELD,), term="GUARDRAIL")
ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", (S2_1_2, FE_2), ThingKind.FIXED_STRUCTURE,
                      belongs=Belonging.EACH_ALLIANCE, part_of=(FIELD,), term="ALLIANCE WALL")
PLAYER_STATION = thing("thing.player-station", "PLAYER STATION", (S2_2_1,), ThingKind.FIXED_STRUCTURE,
                       belongs=Belonging.EACH_TEAM, part_of=(ALLIANCE_WALL,), term="PLAYER STATION")
HP_STATION = thing("thing.human-player-station", "HUMAN PLAYER STATION", (S2_2_2, FE_7), ThingKind.FIXED_STRUCTURE,
                   belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=(ALLIANCE_WALL,), term="HUMAN PLAYER STATION")
TOTE_CHUTE = thing("thing.tote-chute", "TOTE CHUTE", (S2_2_2, FE_7), ThingKind.FIXED_STRUCTURE,
                   belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=(HP_STATION,), term="TOTE CHUTE")
CHUTE_DOOR = thing("thing.chute-door", "CHUTE DOOR", (S2_2_2,), ThingKind.MOVING_STRUCTURE,
                   belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=(HP_STATION,), term="CHUTE DOOR")
LITTER_CHUTE = thing("thing.litter-chute", "LITTER CHUTE", (S2_2_2, FE_7), ThingKind.FIXED_STRUCTURE,
                     belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=(HP_STATION,), term="LITTER CHUTE")
SCORING_PLATFORM = thing("thing.scoring-platform", "SCORING PLATFORM", (S2_1_3, FE_5), ThingKind.FIXED_STRUCTURE,
                         belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=(FIELD,), term="SCORING PLATFORM")
PLATFORM_RAMP = thing("thing.platform-ramp", "Platform Ramp", (S2_1_3,), ThingKind.FIXED_STRUCTURE,
                      belongs=Belonging.EACH_ALLIANCE, copies=C(4), part_of=(FIELD,), term=NS)
BACKSTOP = thing("thing.backstop", "BACKSTOP", (S2_1_3,), ThingKind.FIXED_STRUCTURE,
                 belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=(FIELD,), term="BACKSTOP")
STEP = thing("thing.step", "STEP", (S2_1_4,), ThingKind.FIXED_STRUCTURE, part_of=(FIELD,), term="STEP")
LANDMARK = thing("thing.landmark", "Landmark", (S2_1_6,), ThingKind.MARKING,
                 belongs=Belonging.EACH_ALLIANCE, part_of=(FIELD,), term=NS)
STARTING_LINE = thing("thing.starting-line", "STARTING LINE", (S2_2, S_GLOS_STARTING), ThingKind.MARKING,
                      belongs=Belonging.EACH_ALLIANCE, term="STARTING LINE")
LITTER_BIN = thing("thing.litter-bin", "Bin", (S2_3_3,), ThingKind.FIXED_STRUCTURE,
                   belongs=Belonging.EACH_ALLIANCE, term=NS)

# Zones
Z_FIELD = zone("zone.field", "FIELD volume", (S2_1,), term="FIELD")
Z_ALLIANCE_SIDE = zone("zone.alliance-side", "ALLIANCE side of FIELD", (S1_1, S2_1),
                       belongs=Belonging.EACH_ALLIANCE, part_of=(Z_FIELD,), term=NS)
Z_AUTO = zone("zone.auto", "AUTO ZONE", (S2_1_5,), belongs=Belonging.EACH_ALLIANCE,
              part_of=(Z_ALLIANCE_SIDE,), term="AUTO ZONE")
Z_LANDFILL = zone("zone.landfill", "LANDFILL ZONE", (S2_1_5,), belongs=Belonging.EACH_ALLIANCE,
                  part_of=(Z_ALLIANCE_SIDE,), term="LANDFILL ZONE")
Z_STAGING = zone("zone.staging", "STAGING ZONE", (S2_1_5, FE_6), belongs=Belonging.EACH_ALLIANCE, copies=C(3),
                 tape=Tape.INCLUDED, part_of=(Z_ALLIANCE_SIDE,), term="STAGING ZONE")
Z_STEP = zone("zone.step", "STEP volume", (S2_1_4,), part_of=(Z_FIELD,), term="STEP")
Z_ALLIANCE_STATION = zone("zone.alliance-station", "ALLIANCE STATION", (S2_2,),
                          belongs=Belonging.EACH_ALLIANCE, term="ALLIANCE STATION")
Z_HP_ZONE = zone("zone.human-player-zone", "HUMAN PLAYER ZONE", (S2_2_3,),
                 belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=(Z_ALLIANCE_STATION,),
                 term="HUMAN PLAYER ZONE")
Z_OUTSIDE_FIELD = zone("zone.outside-field", "Outside the FIELD", (RULES["G23"], RULES["G27"]), term=NS)
Z_BEHIND_STARTING = zone("zone.behind-starting-line", "Behind the STARTING LINE", (S2_2, RULES["G12"]),
                         belongs=Belonging.EACH_ALLIANCE, part_of=(Z_ALLIANCE_STATION,), term=NS)

# RC scoring level zones (1..6 above SCORING PLATFORM, per Section 2.1.3 and Figure 3-4)
RC_LEVEL_ZONES = []
_lvl_tops = (L("9.375"), L("21.25"), L("33.125"), L("45"), L("56.875"), UNB)
for _lvl, _top in enumerate(_lvl_tops, 1):
    RC_LEVEL_ZONES.append(zone(f"zone.rc-level-{_lvl}", f"RECYCLING CONTAINER LEVEL {_lvl}",
                               (S2_1_3, S_FIG_3_4), belongs=Belonging.EACH_ALLIANCE, copies=C(2),
                               top=_top, part_of=(Z_ALLIANCE_SIDE,), term=NS))

# Robot, parts, people, equipment
ROBOT = thing("thing.robot", "ROBOT", (RULES["R1"],), ThingKind.ROBOT,
              belongs=Belonging.EACH_ROBOT, term="ROBOT")
BATTERY = thing("thing.battery", "ROBOT battery", (RULES["R20"], RULES["R4"]), ThingKind.ROBOT_PART,
                belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), roles=(PartRole.BATTERY,), term=NS)
BATT_CONN = thing("thing.battery-connector", "Anderson SB connector", (RULES["R4"], RULES["R25"]),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(BATTERY,),
                  roles=(PartRole.BATTERY_CONNECTOR,), term=NS)
OP_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", (S2_2_1, RULES["R80"], RULES["R83"]),
                   ThingKind.TEAM_EQUIPMENT, belongs=Belonging.EACH_TEAM,
                   roles=(PartRole.OPERATOR_CONSOLE,), term="OPERATOR CONSOLE")
TRACTION = thing("thing.traction", "Traction devices", (RULES["R5"],), ThingKind.ROBOT_PART,
                 belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
TEAM_NUM = thing("thing.team-numbers", "Team numbers", (RULES["R2"],), ThingKind.ROBOT_PART,
                 belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
FRAME = thing("thing.frame", "ROBOT frame", (RULES["R27"],), ThingKind.ROBOT_PART,
              belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
MOTOR = thing("thing.motor", "Motor or actuator", (RULES["R18"],), ThingKind.ROBOT_PART,
              belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
MAIN_BREAKER = thing("thing.main-breaker", "120A circuit breaker", (RULES["R25"], RULES["R28"]),
                     ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
PDP = thing("thing.pdp", "Power Distribution Panel", (RULES["R25"], RULES["R29"], RULES["R61"]),
            ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
PDP_BREAKER = thing("thing.pdp-breaker", "PDP circuit breaker", (RULES["R35"], RULES["R37"]),
                    ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(PDP,), term=NS)
WAGO = thing("thing.wago", "PDP WAGO connector", (RULES["R26"], RULES["R34"]),
             ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(PDP,), term=NS)
POWER_REG = thing("thing.power-regulator", "Power regulating device", (RULES["R41"], RULES["R42"]),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
MOTOR_CTRL = thing("thing.motor-controller", "Motor Controller", (RULES["R41"], S_TABLE_4_2, S_TABLE_4_4),
                   ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PDP_BREAKER), term=NS)
RELAY_MOD = thing("thing.relay-module", "Relay Module", (RULES["R41"], S_TABLE_4_2, S_TABLE_4_4),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PDP_BREAKER), term=NS)
PCM = thing("thing.pcm", "Pneumatics Control Module", (RULES["R41"], RULES["R60"], S_TABLE_4_2, S_TABLE_4_4),
            ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PDP_BREAKER), term=NS)
VRM = thing("thing.vrm", "Voltage Regulator Module", (RULES["R32"], RULES["R33"], S_TABLE_4_2),
            ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PDP_BREAKER), term=NS)
ROBORIO = thing("thing.roborio", "roboRIO", (RULES["R45"], RULES["R56"], RULES["R57"]),
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
RADIO = thing("thing.wireless-bridge", "DAP-1522 Wireless Bridge", (RULES["R46"], RULES["R47"], RULES["R53"]),
              ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
RSL = thing("thing.rsl", "ROBOT Signal Light", (RULES["R54"],), ThingKind.ROBOT_PART,
            belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
CUSTOM_CIRCUIT = thing("thing.custom-circuit", "CUSTOM CIRCUIT", (RULES["R30"], RULES["R44"], S_TABLE_4_2, S_TABLE_4_4),
                       ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PDP_BREAKER),
                       term="CUSTOM CIRCUIT")
WIRE = thing("thing.wire", "Wiring", (RULES["R38"], RULES["R39"], RULES["R40"]), ThingKind.ROBOT_PART,
             belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, WAGO), term=NS)
PNEU_PART = thing("thing.pneumatic-part", "Pneumatic component", (RULES["R63"], RULES["R64"], RULES["R65"], RULES["R66"]),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
COMPRESSOR = thing("thing.compressor", "Compressor", (RULES["R68"], RULES["R69"]), ThingKind.ROBOT_PART,
                   belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEU_PART), term=NS)
PRESSURE_SW = thing("thing.pressure-switch", "Nason pressure switch", (RULES["R67"], RULES["R77"]),
                    ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEU_PART), term=NS)
RELIEF_VALVE = thing("thing.relief-valve", "Pressure relief valve", (RULES["R67"], RULES["R76"]),
                     ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEU_PART), term=NS)
VENT_PLUG = thing("thing.vent-plug", "Pressure vent plug", (RULES["R67"], RULES["R78"]),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEU_PART), term=NS)
REGULATOR = thing("thing.regulator", "Primary pressure regulator", (RULES["R67"], RULES["R71"]),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEU_PART), term=NS)
GAUGE_STORED = thing("thing.gauge-stored", "Stored pressure gauge", (RULES["R67"], RULES["R73"]),
                     ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEU_PART), term=NS)
GAUGE_WORKING = thing("thing.gauge-working", "Working pressure gauge", (RULES["R67"], RULES["R73"]),
                      ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEU_PART), term=NS)
SOLENOID_VALVE = thing("thing.solenoid-valve", "Pneumatic solenoid valve", (RULES["R66"], S_TABLE_4_4),
                       ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEU_PART), term=NS)
TUBING = thing("thing.tubing", "Pneumatic tubing", (RULES["R66"],), ThingKind.ROBOT_PART,
               belongs=Belonging.EACH_ROBOT, part_of=(ROBOT, PNEU_PART), term=NS)

# People
COACH = thing("thing.coach", "COACH", (RULES["G31"],), ThingKind.PERSON,
              belongs=Belonging.EACH_TEAM, copies=C(1), term="COACH")
DRIVER = thing("thing.driver", "DRIVER", (RULES["G32"],), ThingKind.PERSON,
               belongs=Belonging.EACH_TEAM, copies=C(2), term="DRIVER")
HUMAN_PLAYER = thing("thing.human-player", "HUMAN PLAYER", (RULES["G32"],), ThingKind.PERSON,
                     belongs=Belonging.EACH_TEAM, copies=C(1), term="HUMAN PLAYER")
DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", (RULES["G2"], RULES["G4"], RULES["G12"]),
                   ThingKind.GROUPING, belongs=Belonging.EACH_TEAM,
                   members=(COACH, DRIVER, HUMAN_PLAYER), term="DRIVE TEAM")
ALLIANCE_MEMBERS = thing("thing.alliance-members", "ALLIANCE members", (RULES["G5"], RULES["G6"]),
                         ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE,
                         members=(COACH, DRIVER, HUMAN_PLAYER), term=NS)
DRIVERS_AND_HP = thing("thing.drivers-and-hp", "DRIVERS and HUMAN PLAYERS", (RULES["G6"], RULES["G20"], RULES["G32"]),
                       ThingKind.GROUPING, belongs=Belonging.EACH_TEAM,
                       members=(DRIVER, HUMAN_PLAYER), term=NS)

# Game pieces
# READING: Section 2.3.1 introduces "Yellow TOTES" and "Gray TOTES" as the two types of TOTES.
# READING: game_model.vocab.Shape has no BOX/RECTANGULAR_PRISM value; TOTES use Shape.CUBE with exact LENGTH/WIDTH/HEIGHT dimensions.
GRAY_TOTE = Piece(id="piece.gray-tote", label="Gray TOTE", sources=(S2_3_1,), term="Gray TOTE",
                  shape=Shape.CUBE, firmness=Firmness.RIGID, belongs=Belonging.SHARED)
YELLOW_TOTE = Piece(id="piece.yellow-tote", label="Yellow TOTE", sources=(S2_3_1,), term="Yellow TOTE",
                    shape=Shape.CUBE, firmness=Firmness.RIGID, belongs=Belonging.EACH_ALLIANCE)
TOTES = thing("thing.totes", "TOTES", (S2_3_1,), ThingKind.GROUPING,
              members=(GRAY_TOTE, YELLOW_TOTE), term="TOTE")
RC = Piece(id="piece.rc", label="RECYCLING CONTAINER", sources=(S2_3_2,), term="RECYCLING CONTAINER",
           shape=Shape.CYLINDER, firmness=Firmness.RIGID, belongs=Belonging.SHARED)
LITTER = Piece(id="piece.litter", label="LITTER", sources=(S2_3_3,), term="LITTER",
               shape=Shape.CYLINDER, firmness=Firmness.FLEXIBLE, belongs=Belonging.EACH_ALLIANCE)
ALL_PIECES = thing("thing.game-elements", "Game Elements", (S2_3_1, S2_3_2, S2_3_3),
                   ThingKind.GROUPING, members=(GRAY_TOTE, YELLOW_TOTE, RC, LITTER), term=NS)

# Field & piece Dimensions
D_FIELD_W = Dimension(id="dim.field-width", label="FIELD width", sources=(S2_1,), of=FIELD,
                      measure=Measure.WIDTH, value=band(L(27, "ft")), reference=NA)
D_FIELD_D = Dimension(id="dim.field-depth", label="FIELD depth", sources=(S2_1,), of=FIELD,
                      measure=Measure.DEPTH, value=band(L(54, "ft")), reference=NA)
D_WALL_H = Dimension(id="dim.alliance-wall-height", label="ALLIANCE WALL height", sources=(S2_1_2,),
                     of=ALLIANCE_WALL, measure=Measure.HEIGHT, value=band(L("6.5", "ft")), reference=NA)
D_PLAT_W = Dimension(id="dim.platform-width", label="SCORING PLATFORM width", sources=(S2_1_3,),
                     of=SCORING_PLATFORM, measure=Measure.WIDTH, value=band(L(20)), reference=NA)
D_PLAT_D = Dimension(id="dim.platform-depth", label="SCORING PLATFORM length", sources=(S2_1_3,),
                     of=SCORING_PLATFORM, measure=Measure.DEPTH, value=band(L(187)), reference=NA)
D_PLAT_H = Dimension(id="dim.platform-height", label="SCORING PLATFORM height", sources=(S2_1_3,),
                     of=SCORING_PLATFORM, measure=Measure.HEIGHT, value=band(L(2)), reference=NA)
D_BACKSTOP_H = Dimension(id="dim.backstop-height", label="BACKSTOP height", sources=(S2_1_3,),
                         of=BACKSTOP, measure=Measure.HEIGHT, value=band(L(78)), reference=NA)
D_STEP_H = Dimension(id="dim.step-height", label="STEP height", sources=(S2_1_4,),
                     of=STEP, measure=Measure.HEIGHT, value=band(L("6.25")), reference=NA)
D_STEP_W = Dimension(id="dim.step-width", label="STEP width", sources=(S2_1_4,),
                     of=STEP, measure=Measure.WIDTH, value=band(L(25)), reference=NA)
D_START_LINE = Dimension(id="dim.starting-line-dist", label="STARTING LINE distance",
                         sources=(S2_2, S_GLOS_STARTING), of=STARTING_LINE, measure=Measure.DISTANCE,
                         value=band(L(28)), reference=own(PLAYER_STATION))
# READING: Dispute between Section 2.2 (2 ft. 4 in. = 28 in.) and Glossary (2 ft. 6 in. = 30 in.).
# Section 2.2 is the arena specification; Glossary summarizes.
DISPUTE_START_LINE = Dispute(
    id="disp.starting-line-dist",
    label="STARTING LINE distance: Section 2.2 vs Glossary",
    sources=(S2_2, S_GLOS_STARTING),
    about=D_START_LINE,
    field_name="value",
    followed=S2_2,
    overruled=S_GLOS_STARTING,
    overruled_says="2 ft. 6 in. behind the ALLIANCE WALL",
    treatment=Treatment.HIGHER_AUTHORITY,
    overruled_value=band(L(30)),
)

D_GRAY_TOTE_L = Dimension(id="dim.gray-tote-length", label="Gray TOTE length", sources=(S2_3_1,), of=GRAY_TOTE,
                          measure=Measure.LENGTH, value=band(L("26.9")), reference=NA)
D_GRAY_TOTE_W = Dimension(id="dim.gray-tote-width", label="Gray TOTE width", sources=(S2_3_1,), of=GRAY_TOTE,
                          measure=Measure.WIDTH, value=band(L("16.9")), reference=NA)
D_GRAY_TOTE_H = Dimension(id="dim.gray-tote-height", label="Gray TOTE height", sources=(S2_3_1,), of=GRAY_TOTE,
                          measure=Measure.HEIGHT, value=band(L("12.1")), reference=NA)
D_GRAY_TOTE_M = Dimension(id="dim.gray-tote-mass", label="Gray TOTE mass", sources=(S2_3_1,), of=GRAY_TOTE,
                          measure=Measure.MASS, value=band(M("7.8"), exact=Exactness.APPROXIMATE), reference=NA)
D_YELLOW_TOTE_L = Dimension(id="dim.yellow-tote-length", label="Yellow TOTE length", sources=(S2_3_1,), of=YELLOW_TOTE,
                            measure=Measure.LENGTH, value=band(L("26.9")), reference=NA)
D_YELLOW_TOTE_W = Dimension(id="dim.yellow-tote-width", label="Yellow TOTE width", sources=(S2_3_1,), of=YELLOW_TOTE,
                            measure=Measure.WIDTH, value=band(L("16.9")), reference=NA)
D_YELLOW_TOTE_H = Dimension(id="dim.yellow-tote-height", label="Yellow TOTE height", sources=(S2_3_1,), of=YELLOW_TOTE,
                            measure=Measure.HEIGHT, value=band(L("12.1")), reference=NA)
D_YELLOW_TOTE_M = Dimension(id="dim.yellow-tote-mass", label="Yellow TOTE mass", sources=(S2_3_1,), of=YELLOW_TOTE,
                            measure=Measure.MASS, value=band(M("7.8"), exact=Exactness.APPROXIMATE), reference=NA)
D_RC_H = Dimension(id="dim.rc-height", label="RECYCLING CONTAINER height", sources=(S2_3_2,), of=RC,
                   measure=Measure.HEIGHT, value=band(L("28.8")), reference=NA)
D_RC_D = Dimension(id="dim.rc-diameter", label="RECYCLING CONTAINER diameter", sources=(S2_3_2,), of=RC,
                   measure=Measure.DIAMETER, value=band(L("21.9")), reference=NA)
D_RC_M = Dimension(id="dim.rc-mass", label="RECYCLING CONTAINER mass", sources=(S2_3_2,), of=RC,
                   measure=Measure.MASS, value=band(M("8.65"), exact=Exactness.APPROXIMATE), reference=NA)
D_LITTER_L = Dimension(id="dim.litter-length", label="LITTER length", sources=(S2_3_3,), of=LITTER,
                       measure=Measure.LENGTH, value=Band(nominal=NS, least=L(55), most=L(59), exactness=Exactness.NOMINAL), reference=NA)
D_LITTER_D = Dimension(id="dim.litter-diameter", label="LITTER diameter", sources=(S2_3_3,), of=LITTER,
                       measure=Measure.DIAMETER, value=band(L("2.6")), reference=NA)

# NotStated rows required by `check`
NS_PERIMETER = NotStated(
    id="ns.perimeter", label="No frame perimeter defined in 2015",
    role=PartRole.PERIMETER, measure=NA, stage=NA,
    reason="The 2015 manual defines no frame perimeter; R3 bounds only match height (78 in.) and transport configuration (28 in. x 42 in. x 78 in.).",
    sources=(RULES["R3"],),
)
NS_BUMPERS = NotStated(
    id="ns.bumpers", label="Bumpers optional with no bumper rules in 2015",
    role=PartRole.BUMPERS, measure=NA, stage=NA,
    reason="Section 4.1 box (p. 31) states bumpers are optional with no bumper rules, height limits, or bumper zones; if present, they count toward R3 size and R4 weight.",
    sources=(S4_1_BUMPERS,),
)
NS_LITTER_MASS = NotStated(
    id="ns.litter-mass", label="LITTER mass not stated",
    role=NA, measure=Measure.MASS, stage=NA, piece=LITTER,
    reason="Section 2.3.3 states pool noodle length (4 ft 7 in. to 4 ft 11 in.) and diameter (2.6 in.) with variation across production runs, but states no weight.",
    sources=(S2_3_3,),
)

# Supplies (totals drawn from no other + staged breakdowns)
SUP_GRAY_TOTAL = Supply(id="sup.gray-tote-total", label="Total Gray TOTES", sources=(S2_3_1,),
                        piece=GRAY_TOTE, at=Z_FIELD, whose=Belonging.SHARED, least=C(128), most=C(128),
                        chosen=Choice.FIXED, share_of=())
SUP_YELLOW_TOTAL = Supply(id="sup.yellow-tote-total", label="Total Yellow TOTES", sources=(S2_3_1,),
                          piece=YELLOW_TOTE, at=own(Z_STAGING), whose=Belonging.EACH_ALLIANCE, least=C(3), most=C(3),
                          chosen=Choice.FIXED, share_of=())
SUP_RC_TOTAL = Supply(id="sup.rc-total", label="Total RECYCLING CONTAINERS", sources=(S2_3_2,),
                      piece=RC, at=Z_FIELD, whose=Belonging.SHARED, least=C(10), most=C(10),
                      chosen=Choice.FIXED, share_of=())
SUP_LITTER_TOTAL = Supply(id="sup.litter-total", label="Total LITTER per alliance", sources=(S2_3_3,),
                          piece=LITTER, at=own(LITTER_BIN), whose=Belonging.EACH_ALLIANCE, least=C(10), most=C(10),
                          chosen=Choice.FIXED, share_of=())

# Routes
R_TOTE_CHUTE = Route(id="route.tote-chute", label="TOTE through TOTE CHUTE", sources=(S2_2_2, RULES["G34"]),
                     pieces=(GRAY_TOTE, YELLOW_TOTE), from_place=own(Z_ALLIANCE_STATION), to_place=Z_FIELD,
                     through=(own(TOTE_CHUTE),), moved_by=DRIVERS_AND_HP, during=(P_AUTO, P_TELEOP),
                     takes=NS)
R_LITTER_CHUTE = Route(id="route.litter-chute", label="LITTER through LITTER CHUTE", sources=(S2_2_2, RULES["G33"]),
                       pieces=(LITTER,), from_place=own(Z_ALLIANCE_STATION), to_place=Z_FIELD,
                       through=(own(LITTER_CHUTE),), moved_by=DRIVERS_AND_HP, during=(P_TELEOP,),
                       takes=NS)
R_LITTER_WALL = Route(id="route.litter-wall", label="LITTER over ALLIANCE WALL", sources=(RULES["G33"],),
                      pieces=(LITTER,), from_place=own(Z_ALLIANCE_STATION), to_place=Z_FIELD,
                      through=(own(ALLIANCE_WALL),), moved_by=DRIVERS_AND_HP, during=(W_BEFORE_FINAL_20,),
                      takes=NS)

# =====================================================================================================================
# PASS 6: States, Scoring Achievements, Awards, Caps
# =====================================================================================================================
# AUTO assessments happen at t = 15 s; TELEOP (except Coopertition) at t = 150 s (or rest up to 155 s).
CHECK_AUTO = CheckedAt(at=I(15), reached_by=NA)
CHECK_TELEOP = CheckedAt(at=I(155), reached_by=NA, rest_from=I(150))
CHECK_COOP = CheckedAt(at=I(155), reached_by=NA, any_moment=True)

ACH_ROBOT_IN_AUTO = Achievement(
    id="ach.robot-in-auto", label="Robot in AUTO ZONE", sources=(S3_1_2_1,),
    term=NS, actor=Actor.ROBOT,
    test=Observed(nature=STATE, judged_by=OFF,
                  conditions=(in_zone(ACT, ROBOT, ZoneTest.ENTIRELY_IN, (own(Z_AUTO),)),)),
)
ACH_ROBOT_SET = Achievement(
    id="ach.robot-set", label="ROBOT SET", sources=(S3_1_2_1, S_TABLE_3_1),
    term="ROBOT SET", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(own(Z_AUTO),),
                  conditions=(measured(ACH_ROBOT_IN_AUTO, Measure.COUNT, MEAS, (Per.EACH_ALLIANCE,),
                                       C(1), UNB, Edges.ALLOWED),)),
)
ACH_YELLOW_IN_AUTO = Achievement(
    id="ach.yellow-tote-in-auto", label="Yellow TOTE in AUTO ZONE", sources=(S3_1_2_1,),
    term=NS, actor=Actor.PIECE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(YELLOW_TOTE,),
                  conditions=(in_zone(ACT, YELLOW_TOTE, ZoneTest.ENTIRELY_IN, (own(Z_AUTO),)),)),
)
ACH_STACKED_TOTE_SET = Achievement(
    id="ach.stacked-tote-set", label="STACKED TOTE SET", sources=(S3_1_2_1, S_TABLE_3_1),
    term="STACKED TOTE SET", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(own(YELLOW_TOTE), own(Z_AUTO)),
                  conditions=(measured(ACH_YELLOW_IN_AUTO, Measure.COUNT, MEAS, (Per.EACH_ALLIANCE,),
                                       C(3), C(3), Edges.ALLOWED),)),
)
ACH_TOTE_SET = Achievement(
    id="ach.tote-set", label="TOTE SET", sources=(S3_1_2_1, S_TABLE_3_1),
    term="TOTE SET", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(own(YELLOW_TOTE), own(Z_AUTO)),
                  conditions=(measured(ACH_YELLOW_IN_AUTO, Measure.COUNT, MEAS, (Per.EACH_ALLIANCE,),
                                       C(3), C(3), Edges.ALLOWED),)),
)
ACH_RC_IN_AUTO = Achievement(
    id="ach.rc-in-auto", label="RECYCLING CONTAINER in AUTO ZONE", sources=(S3_1_2_1,),
    term=NS, actor=Actor.PIECE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(RC,),
                  conditions=(in_zone(ACT, RC, ZoneTest.ENTIRELY_IN, (own(Z_AUTO),)),)),
)
ACH_CONTAINER_SET = Achievement(
    id="ach.container-set", label="CONTAINER SET", sources=(S3_1_2_1, S_TABLE_3_1),
    term="CONTAINER SET", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(RC, own(Z_AUTO)),
                  conditions=(measured(ACH_RC_IN_AUTO, Measure.COUNT, MEAS, (Per.EACH_ALLIANCE,),
                                       C(3), UNB, Edges.ALLOWED),)),
)

# Coopertition (Qualification only; SET upgraded to STACK via Cap most=1)
ACH_YELLOW_ON_STEP = Achievement(
    id="ach.yellow-tote-on-step", label="Yellow TOTE on STEP", sources=(S3_1_2_2,),
    term=NS, actor=Actor.PIECE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(YELLOW_TOTE,),
                  conditions=(touches(ACT, YELLOW_TOTE, (STEP,), via=(GRAY_TOTE, anyc(YELLOW_TOTE)),
                                      support=Support.ALL),)),
)
ACH_COOP_SET = Achievement(
    id="ach.coopertition-set", label="COOPERTITION SET", sources=(S3_1_2_2, S_TABLE_3_2),
    term="COOPERTITION SET", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(anyc(YELLOW_TOTE), STEP),
                  conditions=(measured(ACH_YELLOW_ON_STEP, Measure.COUNT, MEAS, (Per.EACH_ALLIANCE,),
                                       C(4), UNB, Edges.ALLOWED),)),
)
ACH_COOP_STACK = Achievement(
    id="ach.coopertition-stack", label="COOPERTITION STACK", sources=(S3_1_2_2, S_TABLE_3_2),
    term="COOPERTITION STACK", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(anyc(YELLOW_TOTE), STEP),
                  conditions=(measured(ACH_YELLOW_ON_STEP, Measure.COUNT, MEAS, (Per.EACH_ALLIANCE,),
                                       C(4), UNB, Edges.ALLOWED),)),
)

# TELEOP piece scoring states (helper piece states; Awards pay alliance achievements referencing them)
ACH_GRAY_TOTE_PIECE = Achievement(
    id="ach.gray-tote-piece-scored", label="Gray TOTE in scored position", sources=(S3_1_2_3,),
    term=NS, actor=Actor.PIECE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(GRAY_TOTE,),
                  conditions=(
                      touches(ACT, GRAY_TOTE, (own(SCORING_PLATFORM),),
                              via=(GRAY_TOTE, anyc(YELLOW_TOTE)), support=Support.ALL),
                      in_zone(ACT, GRAY_TOTE, ZoneTest.NOT_IN, (Z_OUTSIDE_FIELD,)),
                  )),
)
ACH_GRAY_TOTE_SCORED = Achievement(
    id="ach.gray-tote-scored", label="Scored Gray TOTE", sources=(S3_1_2_3, S_TABLE_3_2),
    term="Scored Gray TOTE", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF, involves=(ACH_GRAY_TOTE_PIECE,)),
)
ACH_RC_SCORED = Achievement(
    id="ach.rc-scored", label="Scored RECYCLING CONTAINER base", sources=(S3_1_2_3,),
    term=NS, actor=Actor.PIECE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(RC,),
                  conditions=(touches(ACT, RC, (ACH_GRAY_TOTE_PIECE,), support=Support.ALL),)),
)

ACH_RC_LEVEL_PIECES = []
ACH_RC_LEVELS = []
for _lvl in range(1, 7):
    _conds = [
        in_state(ACT, ACH_RC_SCORED, True),
        in_zone(ACT, RC, ZoneTest.PARTLY_IN, (own(RC_LEVEL_ZONES[_lvl - 1]),)),
    ]
    if _lvl > 1:
        _conds.append(in_zone(ACT, RC, ZoneTest.NOT_IN, tuple(own(RC_LEVEL_ZONES[j]) for j in range(_lvl - 1))))
    _pc = Achievement(
        id=f"ach.rc-level-{_lvl}-piece", label=f"RECYCLING CONTAINER at Level {_lvl}",
        sources=(S3_1_2_3, S_FIG_3_4),
        term=NS, actor=Actor.PIECE,
        test=Observed(nature=STATE, judged_by=OFF, involves=(RC,), conditions=tuple(_conds)),
    )
    ACH_RC_LEVEL_PIECES.append(_pc)
    ACH_RC_LEVELS.append(Achievement(
        id=f"ach.rc-level-{_lvl}", label=f"Scored RECYCLING CONTAINER Level {_lvl}",
        sources=(S3_1_2_3, S_TABLE_3_2, S_FIG_3_4),
        term=NS, actor=Actor.ALLIANCE,
        test=Observed(nature=STATE, judged_by=OFF, involves=(_pc,)),
    ))

ACH_LITTER_ON_RC = Achievement(
    id="ach.litter-on-rc", label="LITTER supported by scored RC", sources=(S3_1_2_3,),
    term=NS, actor=Actor.PIECE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(LITTER,),
                  conditions=(touches(ACT, LITTER, (ACH_RC_SCORED,), support=Support.ALL),)),
)
ACH_RC_WITH_LITTER_PIECE = Achievement(
    id="ach.rc-with-litter-piece", label="Scored RC supporting LITTER",
    sources=(S3_1_2_3,), term=NS, actor=Actor.PIECE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(RC, anyc(ACH_LITTER_ON_RC)),
                  conditions=(in_state(ACT, ACH_RC_SCORED, True),)),
)
ACH_RC_WITH_LITTER = Achievement(
    id="ach.rc-with-litter", label="LITTER Scored in/on RECYCLING CONTAINER",
    sources=(S3_1_2_3, S_TABLE_3_2),
    term="LITTER Scored in/on RECYCLING CONTAINER", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF, involves=(ACH_RC_WITH_LITTER_PIECE,)),
)
ACH_LITTER_LANDFILL_PIECE = Achievement(
    id="ach.litter-in-landfill-piece", label="LITTER in LANDFILL ZONE",
    sources=(S3_1_2_3,), term=NS, actor=Actor.PIECE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(LITTER,),
                  conditions=(in_zone(ACT, LITTER, ZoneTest.ENTIRELY_IN, (own(Z_LANDFILL),)),)),
)
ACH_LITTER_LANDFILL = Achievement(
    id="ach.litter-in-landfill", label="LITTER Scored in LANDFILL ZONE",
    sources=(S3_1_2_3, S_TABLE_3_2),
    term="LITTER Scored in LANDFILL ZONE", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF, involves=(anyc(ACH_LITTER_LANDFILL_PIECE),)),
)
ACH_UNPROCESSED_PIECE = Achievement(
    id="ach.unprocessed-litter-piece", label="UNPROCESSED LITTER on opposing side",
    sources=(S3_1_2_3,), term=NS, actor=Actor.PIECE,
    test=Observed(nature=STATE, judged_by=OFF,
                  involves=(LITTER,),
                  conditions=(
                      in_zone(ACT, LITTER, ZoneTest.ENTIRELY_IN, (opp(Z_ALLIANCE_SIDE),)),
                      in_zone(ACT, LITTER, ZoneTest.NOT_ENTIRELY_IN, (opp(Z_LANDFILL),)),
                      in_state(ACT, ACH_LITTER_ON_RC, False),
                  )),
)
ACH_UNPROCESSED_LITTER = Achievement(
    id="ach.unprocessed-litter", label="UNPROCESSED LITTER Bonus",
    sources=(S3_1_2_3, S_TABLE_3_2),
    term="UNPROCESSED LITTER Bonus", actor=Actor.ALLIANCE,
    test=Observed(nature=STATE, judged_by=OFF, involves=(own(ACH_UNPROCESSED_PIECE),)),
)

# Awards (AUTO + TELEOP + Coopertition)
AW_ROBOT_SET = Award(id="award.robot-set", label="ROBOT SET", sources=(S_TABLE_3_1, S3_1_2_4),
                     term="ROBOT SET", achievement=ACH_ROBOT_SET, value=P(4),
                     during=(P_AUTO,), assessed=CHECK_AUTO, levels=BOTH_LEVELS,
                     credit_event=CreditEvent.CHECKED)
AW_TOTE_SET = Award(id="award.tote-set", label="TOTE SET", sources=(S_TABLE_3_1, S3_1_2_4),
                    term="TOTE SET", achievement=ACH_TOTE_SET, value=P(6),
                    during=(P_AUTO,), assessed=CHECK_AUTO, levels=BOTH_LEVELS,
                    credit_event=CreditEvent.CHECKED)
AW_CONTAINER_SET = Award(id="award.container-set", label="CONTAINER SET", sources=(S_TABLE_3_1, S3_1_2_4),
                         term="CONTAINER SET", achievement=ACH_CONTAINER_SET, value=P(8),
                         during=(P_AUTO,), assessed=CHECK_AUTO, levels=BOTH_LEVELS,
                         credit_event=CreditEvent.CHECKED)
AW_STACKED_TOTE_SET = Award(id="award.stacked-tote-set", label="STACKED TOTE SET", sources=(S_TABLE_3_1, S3_1_2_4),
                            term="STACKED TOTE SET", achievement=ACH_STACKED_TOTE_SET, value=P(20),
                            during=(P_AUTO,), assessed=CHECK_AUTO, levels=BOTH_LEVELS,
                            credit_event=CreditEvent.CHECKED)

AW_GRAY_TOTE = Award(id="award.gray-tote", label="Scored Gray TOTE", sources=(S_TABLE_3_2, S3_1_2_4),
                     term="Scored Gray TOTE", achievement=ACH_GRAY_TOTE_SCORED, value=P(2),
                     during=(P_TELEOP,), assessed=CHECK_TELEOP, levels=BOTH_LEVELS,
                     credit_event=CreditEvent.CHECKED)
AW_RC_LEVELS = [
    Award(id=f"award.rc-level-{_lvl}", label=f"Scored RECYCLING CONTAINER Level {_lvl}",
          sources=(S_TABLE_3_2, S3_1_2_4), term=f"Scored RECYCLING CONTAINER Level {_lvl}",
          achievement=ACH_RC_LEVELS[_lvl - 1], value=P(4 * _lvl),
          during=(P_TELEOP,), assessed=CHECK_TELEOP, levels=BOTH_LEVELS,
          credit_event=CreditEvent.CHECKED)
    for _lvl in range(1, 7)
]
AW_RC_LITTER = Award(id="award.rc-litter", label="LITTER Scored in/on RECYCLING CONTAINER",
                     sources=(S_TABLE_3_2, S3_1_2_4), term="LITTER Scored in/on RECYCLING CONTAINER",
                     achievement=ACH_RC_WITH_LITTER, value=P(6),
                     during=(P_TELEOP,), assessed=CHECK_TELEOP, levels=BOTH_LEVELS,
                     credit_event=CreditEvent.CHECKED)
AW_LITTER_LANDFILL = Award(id="award.litter-landfill", label="LITTER Scored in LANDFILL ZONE",
                           sources=(S_TABLE_3_2, S3_1_2_4), term="LITTER Scored in LANDFILL ZONE",
                           achievement=ACH_LITTER_LANDFILL, value=P(1),
                           during=(P_TELEOP,), assessed=CHECK_TELEOP, levels=BOTH_LEVELS,
                           credit_event=CreditEvent.CHECKED)
AW_UNPROCESSED = Award(id="award.unprocessed-litter", label="UNPROCESSED LITTER Bonus",
                       sources=(S_TABLE_3_2, S3_1_2_4), term="UNPROCESSED LITTER Bonus",
                       achievement=ACH_UNPROCESSED_LITTER, value=P(4),
                       during=(P_TELEOP,), assessed=CHECK_TELEOP, levels=BOTH_LEVELS,
                       credit_event=CreditEvent.CHECKED)
AW_COOP_SET = Award(id="award.coopertition-set", label="COOPERTITION SET",
                    sources=(S_TABLE_3_2, S3_1_2_4), term="COOPERTITION SET",
                    achievement=ACH_COOP_SET, value=P(20),
                    during=(P_AUTO, P_TELEOP), assessed=CHECK_COOP, levels=QUAL,
                    credit_event=CreditEvent.REACHED)
AW_COOP_STACK = Award(id="award.coopertition-stack", label="COOPERTITION STACK",
                      sources=(S_TABLE_3_2, S3_1_2_4), term="COOPERTITION STACK",
                      achievement=ACH_COOP_STACK, value=P(40),
                      during=(P_AUTO, P_TELEOP), assessed=CHECK_COOP, levels=QUAL,
                      credit_event=CreditEvent.REACHED)

# Caps: mutually exclusive AUTO Yellow TOTE set & Coopertition (keeps highest value)
CAP_TOTE_SET = Cap(id="cap.yellow-tote-set", label="TOTE SET or STACKED TOTE SET",
                   sources=(S3_1_2_1,), over=(AW_TOTE_SET, AW_STACKED_TOTE_SET),
                   per=CapScope.EACH_ALLIANCE, most=C(1))
CAP_COOP = Cap(id="cap.coopertition", label="COOPERTITION SET or COOPERTITION STACK",
               sources=(S3_1_2_2,), over=(AW_COOP_SET, AW_COOP_STACK),
               per=CapScope.EACH_ALLIANCE, most=C(1))
CAP_ROBOT_SET = Cap(id="cap.robot-set", label="At most one ROBOT SET per alliance",
                    sources=(S3_1_2_1,), over=(AW_ROBOT_SET,), per=CapScope.EACH_ALLIANCE, most=C(1))
CAP_CONTAINER_SET = Cap(id="cap.container-set", label="At most one CONTAINER SET per alliance",
                        sources=(S3_1_2_1,), over=(AW_CONTAINER_SET,), per=CapScope.EACH_ALLIANCE, most=C(1))

# Scoring statements
S("st.table-3-1-1", "Table 3-1", "ROBOT SET 4", "EARNS", AW_ROBOT_SET, "earn 4 points",
  when=[P_AUTO], rows=[AW_ROBOT_SET, ACH_ROBOT_SET])
S("st.table-3-1-2", "Table 3-1", "TOTE SET 6", "EARNS", AW_TOTE_SET, "earn 6 points",
  when=[P_AUTO], rows=[AW_TOTE_SET, ACH_TOTE_SET])
S("st.table-3-1-3", "Table 3-1", "CONTAINER SET 8", "EARNS", AW_CONTAINER_SET, "earn 8 points",
  when=[P_AUTO], rows=[AW_CONTAINER_SET, ACH_CONTAINER_SET])
S("st.table-3-1-4", "Table 3-1", "STACKED TOTE SET 20", "EARNS", AW_STACKED_TOTE_SET, "earn 20 points",
  when=[P_AUTO], rows=[AW_STACKED_TOTE_SET, ACH_STACKED_TOTE_SET])
S("st.table-3-2-1", "Table 3-2", "Scored Gray TOTE 2 per TOTE", "EARNS", AW_GRAY_TOTE, "earn 2 points per tote",
  when=[P_TELEOP], rows=[AW_GRAY_TOTE, ACH_GRAY_TOTE_SCORED])
S("st.table-3-2-2", "Table 3-2", "Scored RECYCLING CONTAINER 4 per LEVEL", "EARNS", AW_RC_LEVELS[0], "earn 4 points per level",
  when=[P_TELEOP], rows=[*AW_RC_LEVELS, *ACH_RC_LEVELS])
S("st.table-3-2-3", "Table 3-2", "LITTER Scored in/on a RECYCLING CONTAINER 6 per RECYCLING CONTAINER", "EARNS", AW_RC_LITTER, "earn 6 points per container",
  when=[P_TELEOP], rows=[AW_RC_LITTER, ACH_RC_WITH_LITTER])
S("st.table-3-2-4", "Table 3-2", "LITTER Scored in a LANDFILL ZONE 1 per LITTER", "EARNS", AW_LITTER_LANDFILL, "earn 1 point per litter",
  when=[P_TELEOP], rows=[AW_LITTER_LANDFILL, ACH_LITTER_LANDFILL])
S("st.table-3-2-5", "Table 3-2", "UNPROCESSED LITTER Bonus 4 per LITTER", "EARNS", AW_UNPROCESSED, "earn 4 points per litter",
  when=[P_TELEOP], rows=[AW_UNPROCESSED, ACH_UNPROCESSED_LITTER])
S("st.table-3-2-6", "Table 3-2", "COOPERTITION SET* 20 for each ALLIANCE", "EARNS", AW_COOP_SET, "earn 20 points each",
  when=[P_AUTO, P_TELEOP], rows=[AW_COOP_SET, ACH_COOP_SET])
S("st.table-3-2-7", "Table 3-2", "COOPERTITION STACK* 40 for each ALLIANCE", "EARNS", AW_COOP_STACK, "earn 40 points each",
  when=[P_AUTO, P_TELEOP], rows=[AW_COOP_STACK, ACH_COOP_STACK])

# =====================================================================================================================
# PASS 7: Game Rules (G1-G34)
# =====================================================================================================================
FOUL_TIER = (tier((sanc(PEN_FOUL),), stated="FOUL"),)
YELLOW_TIER = (tier((sanc(PEN_YELLOW),), stated="YELLOW CARD"),)
RED_TIER = (tier((sanc(PEN_RED),), stated="RED CARD"),)
DISABLED_TIER = (tier((sanc(PEN_DISABLED),), stated="DISABLED"),)
HELD_TIER = (tier((sanc(PEN_MATCH_HELD),), stated="MATCH will not start until corrected"),)

GAME_RULES = [
    req("req.g1", "Dangerous or unsafe robot", (RULES["G1"],), ROBOT, Must.MUST_NOT,
        when=(MSTART, WMATCH),
        consequences=(
            tier((sanc(PEN_BARRED),), when=(MSTART,), stated="If before MATCH, not allowed to participate"),
            tier((sanc(PEN_DISABLED),), when=(WMATCH,), stated="If during MATCH, DISABLED"),
        )),
    req("req.g2", "Enter field only when LED strings green", (RULES["G2"],), DRIVE_TEAM, Must.MUST,
        when=(ALWAYS,), consequences=YELLOW_TIER),
    req("req.g3", "No climbing on elements/STEP; use open gates", (RULES["G3"],), DRIVE_TEAM, Must.MUST_NOT,
        when=(ALWAYS,),
        consequences=(tier((sanc(PEN_YELLOW),), applies_if=(Trigger.EGREGIOUS, Trigger.REPEATED),
                           stated="If egregious or repeated, YELLOW CARD"),)),
    req("req.g4", "No body part in FIELD during MATCH", (RULES["G4"],), DRIVE_TEAM, Must.MUST_NOT,
        demands=(in_zone(ACT, DRIVE_TEAM, ZoneTest.PARTLY_IN, (Z_FIELD,)),),
        when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL),), stated="FOUL"),
            tier((sanc(PEN_RED),), applies_if=(Trigger.EGREGIOUS, Trigger.REPEATED),
                 stated="If egregious or repeated, RED CARD"),
        )),
    req("req.g5", "One ALLIANCE member per HUMAN PLAYER ZONE/STATION", (RULES["G5"],), ALLIANCE_MEMBERS, Must.MUST,
        involves=(own(Z_HP_ZONE), own(HP_STATION)), when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL),), stated="FOUL"),
            tier((sanc(PEN_FOUL, Times.PER_ITEM),), applies_if=(Trigger.OTHER_STATED,),
                 combine=ADD, stated="Additional FOUL for each TOTE entered while in violation"),
        )),
    req("req.g6", "No single member touching TOTE and CHUTE DOOR", (RULES["G6"],), ALLIANCE_MEMBERS, Must.MUST_NOT,
        involves=(GRAY_TOTE, anyc(YELLOW_TOTE), own(CHUTE_DOOR)), when=(P_AUTO, P_TELEOP),
        consequences=FOUL_TIER),
    req("req.g6-1", "No propping CHUTE DOOR open", (RULES["G6"],), DRIVE_TEAM, Must.MUST_NOT,
        involves=(own(CHUTE_DOOR),), when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL), sanc(PEN_YELLOW)), stated="FOUL and YELLOW CARD"),
            tier((sanc(PEN_RED),), applies_if=(Trigger.EGREGIOUS, Trigger.REPEATED),
                 stated="If egregious or repeated, RED CARD"),
        )),
    req("req.g6-2", "CHUTE DOOR operated only by DRIVER or HUMAN PLAYER", (RULES["G6"],), DRIVERS_AND_HP, Must.MUST,
        involves=(own(CHUTE_DOOR),), when=(P_AUTO, P_TELEOP),
        consequences=RED_TIER),
    req("req.g7", "Robot starting placement and compliance", (RULES["G7"],), ROBOT, Must.MUST,
        demands=(
            touches(ACT, ROBOT, (FIELD, own(SCORING_PLATFORM), own(PLATFORM_RAMP)),
                    within=(own(Z_ALLIANCE_SIDE),), support=Support.ALL),
            in_zone(ACT, ROBOT, ZoneTest.NOT_IN, (own(Z_AUTO), own(Z_LANDFILL))),
        ),
        when=(MSTART,),
        consequences=(
            tier((sanc(PEN_MATCH_HELD),), stated="MATCH won't start until met"),
            tier((sanc(PEN_DISABLED),), applies_if=(Trigger.NOT_QUICK_FIX,),
                 stated="If not quick remedy, DISABLED and re-Inspection"),
        )),
    req("req.g8", "No items other than ROBOT left on FIELD", (RULES["G8"],), DRIVE_TEAM, Must.MUST_NOT,
        involves=(Z_FIELD,), excludes=(own(ROBOT),), when=(MSTART,), consequences=HELD_TIER),
    req("req.g9", "Only hand tools brought onto FIELD", (RULES["G9"],), DRIVE_TEAM, Must.MUST,
        when=(MSTART,),
        consequences=(tier((sanc(PEN_YELLOW),), applies_if=(Trigger.EGREGIOUS, Trigger.REPEATED),
                           stated="If egregious or repeated, YELLOW CARD"),)),
    req("req.g10", "No significant delays to MATCH start", (RULES["G10"],), DRIVE_TEAM, Must.MUST_NOT,
        when=(MSTART,), consequences=DISABLED_TIER),
    req("req.g11", "No significant delays to FIELD reset", (RULES["G11"],), DRIVE_TEAM, Must.MUST_NOT,
        when=(AMATCH,), consequences=YELLOW_TIER),
    req("req.g12", "DRIVE TEAMS behind STARTING LINE at start", (RULES["G12"],), DRIVE_TEAM, Must.MUST,
        demands=(in_zone(ACT, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, (own(Z_BEHIND_STARTING),)),),
        when=(MSTART,), consequences=HELD_TIER),
    req("req.g13", "No rearranging TOTES or LITTER before MATCH", (RULES["G13"],), DRIVE_TEAM, Must.MUST_NOT,
        involves=(GRAY_TOTE, anyc(YELLOW_TOTE), own(LITTER)), when=(MSTART,), consequences=HELD_TIER),
    req("req.g14", "No re-enabling or tethering after MATCH", (RULES["G14"],), ROBOT, Must.MUST_NOT,
        when=(AMATCH,), consequences=RED_TIER),
    req("req.g16-a", "No grabbing FIELD elements", (RULES["G16"],), ROBOT, Must.MUST_NOT,
        conditions=(touches(ACT, ROBOT, (FIELD,), excludes=(GRAY_TOTE, anyc(YELLOW_TOTE), RC, anyc(LITTER))),),
        when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL),), stated="FOUL"),
            tier((sanc(PEN_DISABLED),), applies_if=(Trigger.OTHER_STATED,), combine=ADD,
                 stated="If further damage likely, DISABLED"),
        )),
    req("req.g16-b", "No grasping FIELD elements", (RULES["G16"],), ROBOT, Must.MUST_NOT,
        conditions=(touches(ACT, ROBOT, (FIELD,), excludes=(GRAY_TOTE, anyc(YELLOW_TOTE), RC, anyc(LITTER))),),
        when=(P_AUTO, P_TELEOP), consequences=FOUL_TIER),
    req("req.g16-c", "No grappling FIELD elements", (RULES["G16"],), ROBOT, Must.MUST_NOT,
        conditions=(touches(ACT, ROBOT, (FIELD,), excludes=(GRAY_TOTE, anyc(YELLOW_TOTE), RC, anyc(LITTER))),),
        when=(P_AUTO, P_TELEOP), consequences=FOUL_TIER),
    req("req.g16-d", "No attaching to FIELD elements", (RULES["G16"],), ROBOT, Must.MUST_NOT,
        conditions=(touches(ACT, ROBOT, (FIELD,), excludes=(GRAY_TOTE, anyc(YELLOW_TOTE), RC, anyc(LITTER))),),
        when=(P_AUTO, P_TELEOP), consequences=FOUL_TIER),
    req("req.g16-e", "No becoming entangled with FIELD elements", (RULES["G16"],), ROBOT, Must.MUST_NOT,
        conditions=(touches(ACT, ROBOT, (FIELD,)),), when=(P_AUTO, P_TELEOP), consequences=FOUL_TIER),
    req("req.g16-f", "No hanging from FIELD elements", (RULES["G16"],), ROBOT, Must.MUST_NOT,
        conditions=(touches(ACT, ROBOT, (FIELD,), support=Support.HANGING),), when=(P_AUTO, P_TELEOP), consequences=FOUL_TIER),
    req("req.g16-g", "No damaging FIELD elements", (RULES["G16"],), ROBOT, Must.MUST_NOT,
        involves=(FIELD,), allowance=(Allowance.UNINTENDED,), when=(P_AUTO, P_TELEOP), consequences=FOUL_TIER),
    req("req.g16-h", "No tying FIELD elements", (RULES["G16"],), ROBOT, Must.MUST_NOT,
        involves=(FIELD,), when=(P_AUTO, P_TELEOP), consequences=FOUL_TIER),
    req("req.g16-i", "No removing or repositioning LITTER tape", (RULES["G16"],), ROBOT, Must.MUST_NOT,
        involves=(anyc(LITTER),), when=(P_AUTO, P_TELEOP), consequences=FOUL_TIER),
    req("req.g17", "No pushing or reacting against STEP top", (RULES["G17"],), ROBOT, Must.MUST_NOT,
        conditions=(touches(ACT, ROBOT, (STEP,)),), when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL),), stated="FOUL"),
            tier((sanc(PEN_DISABLED),), applies_if=(Trigger.REPEATED,), stated="If repeated, DISABLED"),
        )),
    req("req.g18", "No contacting objects beyond the STEP", (RULES["G18"],), ROBOT, Must.MUST_NOT,
        demands=(touches(ACT, ROBOT, (), within=(opp(Z_ALLIANCE_SIDE),)),),
        allowance=(Allowance.MOMENTARY,), when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL),), stated="FOUL"),
            tier((sanc(PEN_RED),), applies_if=(Trigger.EGREGIOUS, Trigger.IT_SCORES),
                 stated="If egregious or strategic, RED CARD"),
        )),
    req("req.g19", "Behind STARTING LINE / no console contact in AUTO", (RULES["G19"],), DRIVE_TEAM, Must.MUST,
        demands=(
            in_zone(ACT, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, (own(Z_BEHIND_STARTING),)),
            touches(ACT, DRIVE_TEAM, (own(OP_CONSOLE),), touching=False),
        ),
        allowance=(Allowance.SAFETY,), when=(P_AUTO,),
        consequences=(
            tier((sanc(PEN_FOUL),), stated="FOUL"),
            tier((sanc(PEN_YELLOW),), applies_if=(touches(ACT, DRIVE_TEAM, (own(OP_CONSOLE),)),),
                 stated="If contact with OPERATOR CONSOLE, YELLOW CARD"),
        )),
    req("req.g20", "Worn/held control devices disconnected in AUTO", (RULES["G20"],), DRIVERS_AND_HP, Must.MUST,
        involves=(own(OP_CONSOLE),), when=(P_AUTO,), consequences=FOUL_TIER),
    req("req.g21", "No interaction with ROBOT or OPERATOR CONSOLE in AUTO", (RULES["G21"],), DRIVE_TEAM, Must.MUST_NOT,
        involves=(own(ROBOT), own(OP_CONSOLE)), when=(P_AUTO,),
        consequences=(tier((sanc(PEN_FOUL), sanc(PEN_YELLOW)), stated="FOUL and YELLOW CARD"),)),
    lim("limit.g22", "ROBOT height during MATCH", (RULES["G22"],), ROBOT, Measure.HEIGHT,
        most=L("6.5", "ft"), when=(P_AUTO, P_TELEOP), judged_by=OFF,
        consequences=(
            tier((sanc(PEN_FOUL),), stated="FOUL"),
            tier((sanc(PEN_DISABLED),), applies_if=(Trigger.IT_SCORES,), stated="If strategic, DISABLED"),
        )),
    req("req.g23", "No causing game pieces to leave FIELD", (RULES["G23"],), ROBOT, Must.MUST_NOT,
        involves=(GRAY_TOTE, anyc(YELLOW_TOTE), RC, anyc(LITTER), Z_OUTSIDE_FIELD),
        when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL, Times.PER_ITEM),), stated="FOUL for each item"),
            tier((sanc(PEN_DISABLED),), applies_if=(Trigger.EGREGIOUS,), stated="If egregious, DISABLED"),
        )),
    req("req.g24", "No transferring game pieces to opposing side", (RULES["G24"],), ROBOT, Must.MUST_NOT,
        involves=(GRAY_TOTE, anyc(YELLOW_TOTE), RC, anyc(LITTER), opp(Z_ALLIANCE_SIDE)),
        when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL, Times.PER_ITEM),), stated="FOUL for each item"),
            tier((sanc(PEN_RED), sanc(PEN_DISABLED)), applies_if=(Trigger.EGREGIOUS, Trigger.IT_SCORES),
                 stated="If egregious or strategic, RED CARD and DISABLED"),
        )),
    req("req.g25", "No intentionally detaching or leaving parts", (RULES["G25"],), ROBOT, Must.MUST_NOT,
        involves=(Z_FIELD,), allowance=(Allowance.UNINTENDED,), when=(P_AUTO, P_TELEOP), consequences=RED_TIER),
    req("req.g26", "No destruction/inhibition strategies", (RULES["G26"],), ROBOT, Must.MUST_NOT,
        involves=(opp(ROBOT),), when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL), sanc(PEN_YELLOW)), stated="FOUL and YELLOW CARD"),
            tier((sanc(PEN_RED),), applies_if=(Trigger.EGREGIOUS,), stated="If egregious, RED CARD"),
        )),
    req("req.g27", "No contacting anything outside the FIELD", (RULES["G27"],), ROBOT, Must.MUST_NOT,
        demands=(touches(ACT, ROBOT, (), within=(Z_OUTSIDE_FIELD,)),),
        when=(P_AUTO, P_TELEOP), consequences=DISABLED_TIER),
    req("req.g29", "Only current DRIVE TEAMS in ALLIANCE STATIONS", (RULES["G29"],), DRIVE_TEAM, Must.MUST,
        involves=(own(Z_ALLIANCE_STATION),), when=(MSTART, P_AUTO, P_TELEOP), consequences=HELD_TIER),
    req("req.g30", "DRIVE TEAM must remain in ALLIANCE STATION", (RULES["G30"],), DRIVE_TEAM, Must.MUST,
        demands=(in_zone(ACT, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, (own(Z_ALLIANCE_STATION),)),),
        allowance=(Allowance.SAFETY,), when=(P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_FOUL),), stated="FOUL"),
            tier((sanc(PEN_RED, whom=Whom.VIOLATING_ALLIANCE),), applies_if=(Trigger.IT_SCORES,),
                 stated="If strategic, RED CARD for entire ALLIANCE"),
        )),
    req("req.g31", "COACHES may not touch TOTES or LITTER", (RULES["G31"],), COACH, Must.MUST_NOT,
        demands=(touches(ACT, COACH, (GRAY_TOTE, anyc(YELLOW_TOTE), anyc(LITTER))),),
        allowance=(Allowance.SAFETY,), when=(P_AUTO, P_TELEOP), consequences=FOUL_TIER),
    req("req.g32", "ROBOT operated solely by team's DRIVERS/HP", (RULES["G32"],), DRIVERS_AND_HP, Must.MUST,
        involves=(own(ROBOT),), when=(P_AUTO, P_TELEOP), consequences=DISABLED_TIER),
    req("req.g33", "LITTER introduction routes", (RULES["G33"],), DRIVE_TEAM, Must.ONLY_THESE,
        among=(LITTER,), involves=(R_LITTER_CHUTE, R_LITTER_WALL), when=(P_TELEOP,),
        consequences=(tier((sanc(PEN_FOUL, Times.PER_ITEM),), stated="FOUL per LITTER"),)),
    req("req.g34", "TOTE introduction route", (RULES["G34"],), DRIVE_TEAM, Must.ONLY_THESE,
        among=(TOTES,), involves=(R_TOTE_CHUTE,), when=(P_AUTO, P_TELEOP),
        consequences=(tier((sanc(PEN_FOUL, Times.PER_ITEM),), stated="FOUL per TOTE"),)),
]

# =====================================================================================================================
# PASS 7: Robot Rules (R1-R84) + Tables 4-1 to 4-4
# =====================================================================================================================
COST_GROUP = thing("thing.cost-item", "Robot BOM item", (RULES["R9"], RULES["R10"]),
                   ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term=NS)
FABRICATED_ITEM = thing("thing.fabricated-item", "FABRICATED ITEM", (RULES["R12"],),
                        ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term="FABRICATED ITEMS")
TRANSPORT = thing("thing.transport-config", "TRANSPORT CONFIGURATION", (RULES["R3"],),
                  ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(ROBOT,), term="TRANSPORT CONFIGURATION")

# Table 4-1 legal motors (loop over table rows)
_MOTOR_SHORT_LABELS = {
    10: "Electrical solenoid actuators",
    11: "Hard drive motors or fans",
    12: "PWM COTS servos",
}
MOTORS_T4_1 = []
for _idx, _row in enumerate(ALL_TABLES[5]["rows"][1:], 1):
    _name = _MOTOR_SHORT_LABELS.get(_idx, _row["values"][0][:80])
    _qty = _row["values"][2]
    _parents = (MOTOR, PDP_BREAKER) if _idx == 11 else (MOTOR,)
    _mt = thing(f"thing.motor-t4-1-{_idx}", _name, (RULES["R18"], S_TABLE_4_1),
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=_parents, term=NS)
    MOTORS_T4_1.append((_mt, _row, _qty))

CIM_MOTOR = MOTORS_T4_1[0][0]
LIM_CIM_QTY = lim("limit.r18-cim-qty", "CIM motor quantity", (RULES["R18"], S_TABLE_4_1),
                  CIM_MOTOR, Measure.COUNT, most=C(6), per=(Per.EACH_ROBOT,), when=(INSPECT,))
LIM_ELEC_SOL_STROKE = lim("limit.r18-solenoid-stroke", "Electrical solenoid stroke", (RULES["R18"], S_TABLE_4_1),
                          MOTORS_T4_1[9][0], Measure.TRAVEL, basis=MAKER, most=L(1), when=(INSPECT,))
LIM_ELEC_SOL_POWER = lim("limit.r18-solenoid-power", "Electrical solenoid continuous power at 12 V", (RULES["R18"], S_TABLE_4_1),
                         MOTORS_T4_1[9][0], Measure.POWER, basis=MAKER, most=Power(10, "W"),
                         conditions=(measured(MOTORS_T4_1[9][0], Measure.VOLTAGE, MAKER, (Per.EACH_ITEM,),
                                              Voltage(12, "V"), Voltage(12, "V"), Edges.ALLOWED),),
                         when=(INSPECT,))
LIM_SERVO_POWER = lim("limit.r18-servo-power", "PWM COTS servo power rating at 6 V", (RULES["R18"], S_TABLE_4_1),
                      MOTORS_T4_1[11][0], Measure.OUTPUT_POWER, basis=MAKER, most=Power(4, "W"),
                      conditions=(measured(MOTORS_T4_1[11][0], Measure.VOLTAGE, MAKER, (Per.EACH_ITEM,),
                                           Voltage(6, "V"), Voltage(6, "V"), Edges.ALLOWED),),
                      when=(INSPECT,))
REQ_R18_MOTORS = req("req.r18", "Legal motors and actuators", (RULES["R18"], S_TABLE_4_1),
                     ROBOT, Must.ONLY_THESE, among=(MOTOR,),
                     involves=tuple(own(m) for m, _, _ in MOTORS_T4_1), when=(INSPECT,))

# Table 4-2 branch circuit protection (loop over table rows)
BRANCH_LIMITS = []
_t42_targets = (
    (MOTOR_CTRL, UNB, L(40) if False else Current(40, "A"), C(1)),
    (CUSTOM_CIRCUIT, UNB, Current(40, "A"), C(1)),
    (MOTORS_T4_1[10][0], UNB, Current(20, "A"), UNB),
    (RELAY_MOD, UNB, Current(20, "A"), C(1)),
    (PCM, Current(20, "A"), Current(20, "A"), C(1)),
    (VRM, Current(20, "A"), Current(20, "A"), C(3)),
)
for _idx, ((_subj, _lo_a, _hi_a, _max_q), _row) in enumerate(zip(_t42_targets, ALL_TABLES[6]["rows"][1:]), 1):
    BRANCH_LIMITS.append(lim(f"limit.r37-b{_idx}", f"Branch breaker rating: {_row['values'][0][:50]}",
                             (RULES["R37"], S_TABLE_4_2), PDP_BREAKER, Measure.CURRENT,
                             basis=MAKER, per=(PDP_BREAKER,), least=_lo_a, most=_hi_a,
                             conditions=(measured(_subj, Measure.COUNT, MEAS, (PDP_BREAKER,),
                                                  C(1), UNB, Edges.ALLOWED),),
                             when=(INSPECT,)))
    if _max_q is not UNB:
        BRANCH_LIMITS.append(lim(f"limit.r37-q{_idx}", f"Quantity per breaker: {_row['values'][0][:50]}",
                                 (RULES["R37"], S_TABLE_4_2), _subj, Measure.COUNT,
                                 per=(PDP_BREAKER,), most=_max_q, when=(INSPECT,)))

# Table 4-3 wire sizes (distinct circuit Things per application row)
_WIRE_SHORT_LABELS = {
    8: "Protected branch circuit wire (band 4)",
    10: "SIGNAL LEVEL circuits",
}
WIRE_CIRCUITS = []
WIRE_LIMITS = []
_t43_gauges = (12, 14, 18, 18, 18, 22, 22, 22, 26, 28)
_t43_conds = {
    1: (measured(PDP_BREAKER, Measure.CURRENT, MAKER, (Per.EACH_ITEM,), Current(31, "A"), Current(40, "A")),),
    2: (measured(PDP_BREAKER, Measure.CURRENT, MAKER, (Per.EACH_ITEM,), Current(21, "A"), Current(30, "A")),),
    3: (measured(PDP_BREAKER, Measure.CURRENT, MAKER, (Per.EACH_ITEM,), Current(6, "A"), Current(20, "A")),),
    8: (measured(PDP_BREAKER, Measure.CURRENT, MAKER, (Per.EACH_ITEM,), UNB, Current(5, "A")),),
}
for _idx, (_awg, _row) in enumerate(zip(_t43_gauges, ALL_TABLES[7]["rows"][1:]), 1):
    _lbl = _WIRE_SHORT_LABELS.get(_idx, _row["values"][0][:80])
    _wc = thing(f"thing.wire-t4-3-{_idx}", _lbl, (RULES["R38"], S_TABLE_4_3),
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=(WIRE,), term=NS)
    WIRE_CIRCUITS.append(_wc)
    WIRE_LIMITS.append(lim(f"limit.r38-w{_idx}", f"Minimum wire gauge: {_lbl[:50]}",
                           (RULES["R38"], S_TABLE_4_3), _wc, Measure.WIRE_GAUGE,
                           basis=MAKER, most=WireGauge(_awg, "AWG"),
                           conditions=_t43_conds.get(_idx, ()), when=(INSPECT,)))

# Table 4-4 legal power regulating device use
REQ_R42 = req("req.r42", "Legal power regulating device loads", (RULES["R42"], S_TABLE_4_4),
              POWER_REG, Must.MUST, involves=own_all((MOTOR_CTRL, RELAY_MOD, PCM)), when=(INSPECT,))

ROBOT_RULES = [
    req("req.r1", "ROBOT built by team with basic systems", (RULES["R1"],), ROBOT, Must.MUST, when=(INSPECT,)),
    lim("limit.r2-h", "Team number height", (RULES["R2"],), TEAM_NUM, Measure.HEIGHT,
        least=L("3.5"), when=(INSPECT,)),
    lim("limit.r2-stroke", "Team number stroke width", (RULES["R2"],), TEAM_NUM, Measure.WIDTH,
        least=L("0.5"), when=(INSPECT,)),
    lim("limit.r3-a", "ROBOT height during MATCH", (RULES["R3"],), ROBOT, Measure.HEIGHT,
        most=L(78), when=(INSPECT, MSTART, WMATCH)),
    lim("limit.r3-b-w", "TRANSPORT CONFIGURATION width", (RULES["R3"],), TRANSPORT, Measure.WIDTH,
        most=L(28), when=(INSPECT,)),
    lim("limit.r3-b-d", "TRANSPORT CONFIGURATION length", (RULES["R3"],), TRANSPORT, Measure.DEPTH,
        most=L(42), when=(INSPECT,)),
    lim("limit.r3-b-h", "TRANSPORT CONFIGURATION height", (RULES["R3"],), TRANSPORT, Measure.HEIGHT,
        most=L(78), when=(INSPECT,)),
    lim("limit.r4", "ROBOT weight", (RULES["R4"],), ROBOT, Measure.MASS,
        most=M(120), per=(Per.EACH_ROBOT,), excludes=(BATTERY, BATT_CONN), when=(INSPECT,)),
    req("req.r5", "No prohibited traction surface features", (RULES["R5"],), TRACTION, Must.MUST_NOT, when=(INSPECT,)),
    req("req.r6", "Game piece removal while DISABLED", (RULES["R6"],), ROBOT, Must.MUST, when=(INSPECT,)),
    req("req.r7", "No hazardous protrusions or exposed surfaces", (RULES["R7"],), ROBOT, Must.MUST_NOT, when=(INSPECT,)),
    req("req.r8", "No hazardous materials or interference", (RULES["R8"],), ROBOT, Must.MUST_NOT, when=(INSPECT,)),
    lim("limit.r9", "Total robot BOM cost", (RULES["R9"],), COST_GROUP, Measure.COST,
        most=Money(4000, "USD"), per=(Per.EACH_ROBOT,), when=(INSPECT,)),
    lim("limit.r10", "Individual non-KOP item cost", (RULES["R10"],), COST_GROUP, Measure.COST,
        most=Money(400, "USD"), per=(Per.EACH_ITEM,), when=(INSPECT,)),
    req("req.r11", "BOM fair market value calculation", (RULES["R11"],), COST_GROUP, Must.MUST, when=(INSPECT,)),
    req("req.r12", "No pre-Kickoff fabricated items", (RULES["R12"],), FABRICATED_ITEM, Must.MUST_NOT,
        excludes=(OP_CONSOLE, BATTERY), when=(INSPECT,)),
    req("req.r13", "Pre-Kickoff designs must be public", (RULES["R13"],), ROBOT, Must.MUST, when=(INSPECT,)),
    req("req.r16", "Lubricants restricted to internal friction", (RULES["R16"],), ROBOT, Must.MUST, when=(INSPECT, WMATCH)),
    req("req.r19", "No modification of integral motor/actuator systems", (RULES["R19"],), MOTOR, Must.MUST_NOT, when=(INSPECT,)),
    lim("limit.r20-v", "Battery nominal voltage", (RULES["R20"],), BATTERY, Measure.VOLTAGE,
        basis=MAKER, least=Voltage(12, "V"), most=Voltage(12, "V"), when=(INSPECT,)),
    lim("limit.r20-cap", "Battery nominal capacity", (RULES["R20"],), BATTERY, Measure.CHARGE,
        basis=MAKER, least=Charge(17, "Ah"), most=Charge(Fraction("18.2"), "Ah"), when=(INSPECT,)),
    lim("limit.r20-m", "Battery nominal mass", (RULES["R20"],), BATTERY, Measure.MASS,
        basis=MAKER, least=M(11), most=M("14.5"), when=(INSPECT,)),
    lim("limit.r20-l", "Battery length", (RULES["R20"],), BATTERY, Measure.LENGTH,
        basis=MAKER, least=L("7.0"), most=L("7.2"), tolerance=L("0.1"), when=(INSPECT,)),
    lim("limit.r20-w", "Battery width", (RULES["R20"],), BATTERY, Measure.WIDTH,
        basis=MAKER, least=L("2.9"), most=L("3.1"), tolerance=L("0.1"), when=(INSPECT,)),
    lim("limit.r20-h", "Battery height", (RULES["R20"],), BATTERY, Measure.HEIGHT,
        basis=MAKER, least=L("6.5"), most=L("6.7"), tolerance=L("0.1"), when=(INSPECT,)),
    req("req.r21", "No unauthorized batteries on ROBOT", (RULES["R21"],), ROBOT, Must.MUST_NOT,
        excludes=(BATTERY,), when=(INSPECT,)),
    req("req.r22", "Battery securely fastened", (RULES["R22"],), BATTERY, Must.MUST, when=(INSPECT,)),
    req("req.r23", "Battery and breaker terminals insulated", (RULES["R23"],), BATTERY, Must.MUST,
        involves=(MAIN_BREAKER,), when=(INSPECT,)),
    req("req.r24", "Allowed non-electrical stored energy sources", (RULES["R24"],), ROBOT, Must.ONLY_THESE, when=(INSPECT,)),
    req("req.r25", "Main power distribution components and 6 AWG wiring", (RULES["R25"],), ROBOT, Must.MUST,
        involves=(BATTERY, BATT_CONN, MAIN_BREAKER, PDP), when=(INSPECT,)),
    lim("limit.r25-wire", "Main power wire gauge", (RULES["R25"],), WIRE, Measure.WIRE_GAUGE,
        basis=MAKER, most=WireGauge(6, "AWG"), when=(INSPECT,)),
    req("req.r26", "All branch circuits on single PDP WAGO pair", (RULES["R26"],), PDP, Must.MUST,
        involves=(WAGO,), when=(INSPECT,)),
    req("req.r27", "Electrical isolation from ROBOT frame", (RULES["R27"],), FRAME, Must.MUST, when=(INSPECT,)),
    lim("limit.r28-qty", "One 120A main breaker", (RULES["R28"],), MAIN_BREAKER, Measure.COUNT,
        least=C(1), most=C(1), per=(Per.EACH_ROBOT,), when=(INSPECT,)),
    req("req.r29", "PDP and breakers easily visible", (RULES["R29"],), PDP, Must.MUST,
        involves=(PDP_BREAKER,), when=(INSPECT,)),
    lim("limit.r30-v", "CUSTOM CIRCUIT max voltage", (RULES["R30"],), CUSTOM_CIRCUIT, Measure.VOLTAGE,
        most=Voltage(24, "V"), when=(INSPECT,)),
    req("req.r31", "roboRIO connected to dedicated PDP terminals", (RULES["R31"],), ROBORIO, Must.MUST,
        involves=(PDP,), when=(INSPECT,)),
    req("req.r32", "Wireless Bridge powered by VRM 5V 2A Radio output", (RULES["R32"],), RADIO, Must.MUST,
        involves=(VRM,), when=(INSPECT,)),
    req("req.r33", "Radio VRM on dedicated PDP terminals", (RULES["R33"],), VRM, Must.MUST,
        involves=(PDP, PCM), when=(INSPECT,)),
    lim("limit.r34", "One wire per PDP WAGO connector", (RULES["R34"],), WIRE, Measure.COUNT,
        per=(WAGO,), most=C(1), when=(INSPECT,)),
    req("req.r35", "Only Snap Action VB3-A or MX5-A40 PDP breakers", (RULES["R35"],), PDP_BREAKER, Must.ONLY_THESE, when=(INSPECT,)),
    req("req.r36", "PDP fuses replaced with identical values", (RULES["R36"],), PDP, Must.MUST, when=(INSPECT,)),
    req("req.r39", "Intermediate branch circuit connectors rated", (RULES["R39"],), WIRE, Must.MUST, when=(INSPECT,)),
    req("req.r40", "Wiring polarity color coding", (RULES["R40"],), WIRE, Must.MUST, when=(INSPECT,)),
    req("req.r41", "Legal power regulating devices", (RULES["R41"],), POWER_REG, Must.ONLY_THESE,
        involves=(MOTOR_CTRL, RELAY_MOD, PCM), when=(INSPECT,)),
    req("req.r43", "Servos connected directly to roboRIO or MXP PWM", (RULES["R43"],), ROBORIO, Must.MUST, when=(INSPECT,)),
    req("req.r44", "CUSTOM CIRCUITS may not alter power pathways", (RULES["R44"],), CUSTOM_CIRCUIT, Must.MUST_NOT, when=(INSPECT,)),
    lim("limit.r45-qty", "One roboRIO", (RULES["R45"],), ROBORIO, Measure.COUNT,
        least=C(1), most=C(1), per=(Per.EACH_ROBOT,), when=(INSPECT,)),
    lim("limit.r46-qty", "One DAP-1522 Wireless Bridge rev B", (RULES["R46"],), RADIO, Measure.COUNT,
        least=C(1), most=C(1), per=(Per.EACH_ROBOT,), when=(INSPECT,)),
    req("req.r47", "Wireless Bridge connected to roboRIO Ethernet", (RULES["R47"],), RADIO, Must.MUST,
        involves=(ROBORIO,), when=(INSPECT,)),
    req("req.r48", "Ethernet devices may not use UDP 1100-1200 except 1130/1140", (RULES["R48"],), RADIO, Must.MUST_NOT, when=(INSPECT, WMATCH)),
    lim("limit.r49-bw", "Robot-to-console bandwidth", (RULES["R49"],), RADIO, Measure.DATA_RATE,
        most=DataRate(7, "Mbit/s"), when=(WMATCH,)),
    req("req.r50", "Control system configured to team number", (RULES["R50"],), ROBORIO, Must.MUST,
        involves=(RADIO,), when=(INSPECT,)),
    req("req.r51", "All signals originate from OPERATOR CONSOLE via ARENA", (RULES["R51"],), ROBOT, Must.MUST,
        involves=(OP_CONSOLE,), when=(WMATCH,)),
    req("req.r52", "No unauthorized wireless communication", (RULES["R52"],), ROBOT, Must.MUST_NOT,
        excludes=(RADIO,), when=(WMATCH,)),
    req("req.r53", "Wireless Bridge lights visible", (RULES["R53"],), RADIO, Must.MUST, when=(INSPECT,)),
    lim("limit.r54-qty", "RSL count", (RULES["R54"],), RSL, Measure.COUNT,
        least=C(1), most=C(2), per=(Per.EACH_ROBOT,), when=(INSPECT,)),
    req("req.r54", "RSL visibility, wiring, and jumper", (RULES["R54"],), RSL, Must.MUST,
        involves=(ROBORIO,), when=(INSPECT,)),
    req("req.r55", "No tampering with control/power devices", (RULES["R55"],), ROBOT, Must.MUST_NOT,
        involves=(ROBORIO, PDP, PCM, VRM, RSL, MAIN_BREAKER, MOTOR_CTRL, RELAY_MOD, RADIO, BATTERY),
        when=(INSPECT,)),
    req("req.r56", "No 12V/relay/controller outputs to roboRIO", (RULES["R56"],), ROBORIO, Must.MUST_NOT, when=(INSPECT,)),
    req("req.r57", "Relays/servos/PWM controllers on matching ports", (RULES["R57"],), ROBORIO, Must.MUST,
        involves=(RELAY_MOD, MOTOR_CTRL), when=(INSPECT,)),
    req("req.r58", "MXP motor/servo connection methods", (RULES["R58"],), ROBORIO, Must.ONLY_THESE, when=(INSPECT,)),
    req("req.r59", "Jaguar/Talon SRX PWM or CAN control and firmware", (RULES["R59"],), MOTOR_CTRL, Must.MUST,
        involves=(ROBORIO,), when=(INSPECT,)),
    req("req.r60", "PCM CAN-bus control and firmware 1.62+", (RULES["R60"],), PCM, Must.MUST,
        involves=(ROBORIO,), when=(INSPECT,)),
    req("req.r61", "PDP CAN-bus connection and firmware 1.37+", (RULES["R61"],), PDP, Must.MUST,
        involves=(ROBORIO,), when=(INSPECT,)),
    req("req.r62", "CAN-bus connected to roboRIO CAN port", (RULES["R62"],), ROBORIO, Must.MUST, when=(INSPECT,)),
    req("req.r63", "Only permitted pneumatic parts", (RULES["R63"],), PNEU_PART, Must.ONLY_THESE, when=(INSPECT,)),
    lim("limit.r64-p", "Pneumatic component pressure rating", (RULES["R64"],), PNEU_PART, Measure.PRESSURE,
        basis=MAKER, least=Pressure(125, "psi"), when=(INSPECT,)),
    req("req.r65", "Pneumatic components unaltered", (RULES["R65"],), PNEU_PART, Must.MUST_NOT, when=(INSPECT,)),
    req("req.r66", "Allowed pneumatic system items", (RULES["R66"],), PNEU_PART, Must.ONLY_THESE, when=(INSPECT,)),
    lim("limit.r66-npt", "Solenoid valve max port diameter", (RULES["R66"],), SOLENOID_VALVE, Measure.DIAMETER,
        most=L("0.125"), when=(INSPECT,)),
    lim("limit.r66-tube", "Pneumatic tubing max ID", (RULES["R66"],), TUBING, Measure.DIAMETER,
        most=L("0.160"), when=(INSPECT,)),
    req("req.r67", "Required pneumatic circuit components", (RULES["R67"],), PNEU_PART, Must.MUST,
        involves=(COMPRESSOR, RELIEF_VALVE, PRESSURE_SW, VENT_PLUG, GAUGE_STORED, GAUGE_WORKING, REGULATOR),
        when=(INSPECT,)),
    lim("limit.r68-qty", "One compressor", (RULES["R68"],), COMPRESSOR, Measure.COUNT,
        least=C(1), most=C(1), per=(Per.EACH_ROBOT,), when=(INSPECT,)),
    lim("limit.r68-flow", "Compressor max flow rate", (RULES["R68"],), COMPRESSOR, Measure.FLOW,
        basis=MAKER, most=Flow(Fraction("1.05"), "cfm"), when=(INSPECT,)),
    req("req.r69", "Off-board compressor still powered/controlled by ROBOT", (RULES["R69"],), COMPRESSOR, Must.MUST, when=(INSPECT,)),
    lim("limit.r70-p", "Stored air pressure max", (RULES["R70"],), PNEU_PART, Measure.PRESSURE,
        most=Pressure(120, "psi"), when=(INSPECT, WMATCH)),
    lim("limit.r71-p", "Working air pressure max", (RULES["R71"],), REGULATOR, Measure.PRESSURE,
        most=Pressure(60, "psi"), when=(INSPECT, WMATCH)),
    req("req.r72", "High-pressure pneumatic circuit components", (RULES["R72"],), PNEU_PART, Must.ONLY_THESE, when=(INSPECT,)),
    req("req.r73", "Pressure gauges easily visible", (RULES["R73"],), GAUGE_STORED, Must.MUST,
        involves=(GAUGE_WORKING,), when=(INSPECT,)),
    req("req.r74", "Off-board compressor regulator/gauge/switch grouping", (RULES["R74"],), COMPRESSOR, Must.MUST,
        involves=(REGULATOR, GAUGE_STORED, PRESSURE_SW), when=(INSPECT,)),
    lim("limit.r75-p", "Low-pressure only stored on-board when regulator off-board", (RULES["R75"],), PNEU_PART, Measure.PRESSURE,
        most=Pressure(60, "psi"), when=(INSPECT,)),
    req("req.r76", "Relief valve directly on compressor", (RULES["R76"],), RELIEF_VALVE, Must.MUST,
        involves=(COMPRESSOR,), when=(INSPECT,)),
    req("req.r77", "Pressure switch requirements", (RULES["R77"],), PRESSURE_SW, Must.MUST,
        involves=(PCM, ROBORIO), when=(INSPECT,)),
    req("req.r78", "Pressure vent plug accessible and vents to atmosphere", (RULES["R78"],), VENT_PLUG, Must.MUST, when=(INSPECT,)),
    req("req.r79", "Valve outputs may not be plumbed together", (RULES["R79"],), SOLENOID_VALVE, Must.MUST_NOT, when=(INSPECT,)),
    req("req.r80", "NI Driver Station software rev 08021500+", (RULES["R80"],), OP_CONSOLE, Must.MUST, when=(INSPECT,)),
    req("req.r81", "OPERATOR CONSOLE diagnostic display visible", (RULES["R81"],), OP_CONSOLE, Must.MUST, when=(INSPECT, WMATCH)),
    req("req.r82", "Driver Station Ethernet connected directly to FMS", (RULES["R82"],), OP_CONSOLE, Must.MUST, when=(INSPECT, WMATCH)),
    lim("limit.r83-l", "OPERATOR CONSOLE max length", (RULES["R83"],), OP_CONSOLE, Measure.LENGTH,
        most=L(60), when=(INSPECT,)),
    lim("limit.r83-d", "OPERATOR CONSOLE max depth", (RULES["R83"],), OP_CONSOLE, Measure.DEPTH,
        most=L(14), when=(INSPECT,)),
    req("req.r84", "No unauthorized wireless on OPERATOR CONSOLE", (RULES["R84"],), OP_CONSOLE, Must.MUST_NOT, when=(WMATCH,)),
]

# Tournament rules that carry in-match rules (T6-1 inside T6, T21 alliance station equipment)
TOURNAMENT_RULES = [
    req("req.t6-1", "OPERATOR CONSOLE used in assigned PLAYER STATION", (RULES["T6"],), OP_CONSOLE, Must.MUST,
        involves=(own(PLAYER_STATION),), when=(MSTART, P_AUTO, P_TELEOP),
        consequences=(
            tier((sanc(PEN_MATCH_HELD),), when=(MSTART,), stated="MATCH will not start until corrected"),
            tier((sanc(PEN_YELLOW),), applies_if=(Trigger.REPEATED, Trigger.EGREGIOUS),
                 when=(P_AUTO, P_TELEOP), stated="If during MATCH and repeated or egregious, YELLOW CARD"),
        )),
    req("req.t21", "Allowed ALLIANCE STATION equipment", (RULES["T21"],), DRIVE_TEAM, Must.ONLY_THESE,
        involves=(own(Z_ALLIANCE_STATION), own(OP_CONSOLE)), when=(P_AUTO, P_TELEOP)),
]

# CostOnRules: Section 5.5.4 authorizes Head Referee cards for egregious violations of any game rule
COST_EGREGIOUS = CostOnRules(
    id="cost.egregious-card",
    label="YELLOW or RED CARD for egregious rule violation",
    sources=(S5_5_4,),
    rules=tuple(GAME_RULES),
    consequences=(
        tier((sanc(PEN_YELLOW),), applies_if=(Trigger.EGREGIOUS,), combine=ADD,
             officials_choose=True, stated="YELLOW CARD for egregious behavior"),
        tier((sanc(PEN_RED),), applies_if=(Trigger.EGREGIOUS,), combine=ADD,
             officials_choose=True, stated="RED CARD for egregious behavior"),
    ),
)

# =====================================================================================================================
# Statements for all rows (Passes 5, 7, 8)
# =====================================================================================================================
_SECTION_ROWS = {
    "1.1": [Z_ALLIANCE_SIDE],
    "2.1": [FIELD, CARPET, Z_FIELD, Z_ALLIANCE_SIDE, D_FIELD_W, D_FIELD_D],
    "2.1.1": [GUARDRAIL],
    "2.1.2": [ALLIANCE_WALL, D_WALL_H],
    "2.1.3": [SCORING_PLATFORM, PLATFORM_RAMP, BACKSTOP, D_PLAT_W, D_PLAT_D, D_PLAT_H, D_BACKSTOP_H, *RC_LEVEL_ZONES],
    "2.1.4": [STEP, Z_STEP, D_STEP_H, D_STEP_W],
    "2.1.5": [Z_AUTO, Z_LANDFILL, Z_STAGING],
    "2.1.6": [LANDMARK],
    "2.2": [Z_ALLIANCE_STATION, Z_BEHIND_STARTING, STARTING_LINE, D_START_LINE, DISPUTE_START_LINE],
    "2.2.1": [PLAYER_STATION, OP_CONSOLE],
    "2.2.2": [HP_STATION, TOTE_CHUTE, CHUTE_DOOR, LITTER_CHUTE, R_TOTE_CHUTE, R_LITTER_CHUTE],
    "2.2.3": [Z_HP_ZONE],
    "2.3.1": [GRAY_TOTE, YELLOW_TOTE, TOTES, ALL_PIECES,
              D_GRAY_TOTE_L, D_GRAY_TOTE_W, D_GRAY_TOTE_H, D_GRAY_TOTE_M,
              D_YELLOW_TOTE_L, D_YELLOW_TOTE_W, D_YELLOW_TOTE_H, D_YELLOW_TOTE_M,
              SUP_GRAY_TOTAL, SUP_YELLOW_TOTAL],
    "2.3.2": [RC, ALL_PIECES, D_RC_H, D_RC_D, D_RC_M, SUP_RC_TOTAL],
    "2.3.3": [LITTER, ALL_PIECES, LITTER_BIN, D_LITTER_L, D_LITTER_D, SUP_LITTER_TOTAL, NS_LITTER_MASS],
    "3.1.2.1": [ACH_ROBOT_IN_AUTO, ACH_ROBOT_SET, ACH_YELLOW_IN_AUTO, ACH_TOTE_SET, ACH_STACKED_TOTE_SET,
                ACH_RC_IN_AUTO, ACH_CONTAINER_SET, CAP_TOTE_SET, CAP_ROBOT_SET, CAP_CONTAINER_SET],
    "3.1.2.2": [ACH_YELLOW_ON_STEP, ACH_COOP_SET, ACH_COOP_STACK, CAP_COOP],
    "3.1.2.3": [ACH_GRAY_TOTE_PIECE, ACH_GRAY_TOTE_SCORED, ACH_RC_SCORED, *ACH_RC_LEVEL_PIECES, *ACH_RC_LEVELS,
                ACH_LITTER_ON_RC, ACH_RC_WITH_LITTER_PIECE, ACH_RC_WITH_LITTER,
                ACH_LITTER_LANDFILL_PIECE, ACH_LITTER_LANDFILL, ACH_UNPROCESSED_PIECE, ACH_UNPROCESSED_LITTER],
    "3.1.2.4": [AW_ROBOT_SET, AW_TOTE_SET, AW_CONTAINER_SET, AW_STACKED_TOTE_SET, AW_GRAY_TOTE,
                *AW_RC_LEVELS, AW_RC_LITTER, AW_LITTER_LANDFILL, AW_UNPROCESSED, AW_COOP_SET, AW_COOP_STACK],
    "4.1 (box)": [NS_BUMPERS],
}
_SEC_SRC = {
    "1.1": S1_1,
    "2.1": S2_1, "2.1.1": S2_1_1, "2.1.2": S2_1_2, "2.1.3": S2_1_3, "2.1.4": S2_1_4,
    "2.1.5": S2_1_5, "2.1.6": S2_1_6, "2.2": S2_2, "2.2.1": S2_2_1, "2.2.2": S2_2_2,
    "2.2.3": S2_2_3, "2.3.1": S2_3_1, "2.3.2": S2_3_2, "2.3.3": S2_3_3,
    "3.1.2.1": S3_1_2_1, "3.1.2.2": S3_1_2_2, "3.1.2.3": S3_1_2_3, "3.1.2.4": S3_1_2_4,
    "4.1 (box)": S4_1_BUMPERS,
}
for _sec_key, _rows in _SECTION_ROWS.items():
    _sid = "st.1.1-2" if _sec_key == "1.1" else f"st.{_sec_key.replace(' ', '-')}-1"
    S(_sid, _sec_key, _SEC_SRC[_sec_key].quote[:120],
      "IS", _rows[0], "define section items", rows=_rows, consequence={"kind": "NONE", "words": ""})

S("st.glossary-starting-1", "Glossary STARTING LINE", S_GLOS_STARTING.quote,
  "IS", DISPUTE_START_LINE, "dispute starting line distance",
  rows=[STARTING_LINE, D_START_LINE, DISPUTE_START_LINE], consequence={"kind": "NONE", "words": ""})
S("st.fig-3-4-1", "Figure 3-4", S_FIG_3_4.quote, "IS", RC_LEVEL_ZONES[0], "define RC levels",
  read_from="IMAGE", rows=[*RC_LEVEL_ZONES, *ACH_RC_LEVEL_PIECES, *ACH_RC_LEVELS], consequence={"kind": "NONE", "words": ""})

# Collect all numbered-rule statements automatically from rows citing RULES[k]
_ALL_RULE_ROWS = [*GAME_RULES, *ROBOT_RULES, *TOURNAMENT_RULES, REQ_R18_MOTORS, LIM_CIM_QTY,
                  LIM_ELEC_SOL_STROKE, LIM_ELEC_SOL_POWER, LIM_SERVO_POWER,
                  *BRANCH_LIMITS, *WIRE_CIRCUITS, *WIRE_LIMITS, REQ_R42, COST_EGREGIOUS,
                  *[m for m, _, _ in MOTORS_T4_1],
                  ROBOT, BATTERY, BATT_CONN, OP_CONSOLE, TRACTION, TEAM_NUM, FRAME, MOTOR,
                  MAIN_BREAKER, PDP, PDP_BREAKER, WAGO, POWER_REG, MOTOR_CTRL, RELAY_MOD, PCM,
                  VRM, ROBORIO, RADIO, RSL, CUSTOM_CIRCUIT, WIRE, PNEU_PART, COMPRESSOR,
                  PRESSURE_SW, RELIEF_VALVE, VENT_PLUG, REGULATOR, GAUGE_STORED, GAUGE_WORKING,
                  SOLENOID_VALVE, TUBING, COACH, DRIVER, HUMAN_PLAYER, DRIVE_TEAM,
                  ALLIANCE_MEMBERS, DRIVERS_AND_HP, COST_GROUP, FABRICATED_ITEM, TRANSPORT,
                  Z_OUTSIDE_FIELD, Z_BEHIND_STARTING, R_TOTE_CHUTE, R_LITTER_CHUTE, R_LITTER_WALL,
                  NS_PERIMETER, PEN_DISABLED, PEN_MATCH_HELD, PEN_BARRED, W_BEFORE_FINAL_20]

for _k, _src in RULES.items():
    if _k in OUT_EVENT_RULES:
        continue
    _citing = [r for r in _ALL_RULE_ROWS if _src in r.sources]
    if _citing:
        S(f"st.{_k.lower()}-1", _k, _src.quote[:120], "IS", _citing[0], f"rule {_k}",
          rows=_citing, consequence={"kind": "STATED", "words": ""})
    else:
        S(f"st.{_k.lower()}-1", _k, _src.quote[:120], "IS", GAME, f"rule {_k}",
          scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})

# Table statements
S("st.table-4-1-1", "Table 4-1", ALL_TABLES[5]["rows"][1]["quote"], "IS", REQ_R18_MOTORS,
  "list legal motors", rows=[REQ_R18_MOTORS, LIM_CIM_QTY, LIM_ELEC_SOL_STROKE, LIM_ELEC_SOL_POWER, LIM_SERVO_POWER, *(m for m, _, _ in MOTORS_T4_1)],
  consequence={"kind": "NONE", "words": ""})
S("st.table-4-2-1", "Table 4-2", ALL_TABLES[6]["rows"][1]["quote"], "IS", BRANCH_LIMITS[0],
  "define branch protection", rows=[MOTOR_CTRL, CUSTOM_CIRCUIT, RELAY_MOD, PCM, VRM, *BRANCH_LIMITS], consequence={"kind": "NONE", "words": ""})
S("st.table-4-3-1", "Table 4-3", ALL_TABLES[7]["rows"][1]["quote"], "IS", WIRE_LIMITS[0],
  "define wire sizes", rows=[*WIRE_CIRCUITS, *WIRE_LIMITS], consequence={"kind": "NONE", "words": ""})
S("st.table-4-4-1", "Table 4-4", ALL_TABLES[8]["rows"][1]["quote"], "IS", REQ_R42,
  "define power regulator loads", rows=[MOTOR_CTRL, RELAY_MOD, PCM, SOLENOID_VALVE, CUSTOM_CIRCUIT, REQ_R42], consequence={"kind": "NONE", "words": ""})
S("st.5.5.4-eg", "5.5.4", "the Head REFEREE may assign a YELLOW or RED CARD as a result of egregious ROBOT or Team member behavior",
  "IS", COST_EGREGIOUS, "apply egregious card", rows=[COST_EGREGIOUS], consequence={"kind": "STATED", "words": ""})

# Remaining cited-section paragraphs (IS for facts/rules, OUT_NOT_A_RULE for background prose)
S("st.1.1-bg", "1.1",
  "During the remaining 2 minutes and 15 seconds of the Match ... "
  "Alliances have an opportunity to earn “Coopertition Points” ... "
  "*COOPERTITION SETS and COOPERTITION STACKS will not receive points during the Playoff MATCHES. ... "
  "To rank well during qualification matches",
  "IS", GAME, "summarize game play", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})
S("st.2.1.1-bg", "2.1.1",
  "There are four (4) gates in the GUARDRAIL that allow access to the FIELD",
  "IS", GUARDRAIL, "describe guardrail gates", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})
S("st.2.1.3-2", "2.1.3",
  "Each SCORING PLATFORM is adjacent to a BACKSTOP and positioned such that the bottom edge of the Platform Ramp is 3 ft. 3 in. from the center of the Landmark. ... "
  "The BACKSTOP is meant to prevent TOTES and RECYCLING CONTAINERS from falling outside of the FIELD ... "
  "The lowest graduating is such that the top edge of the tape is 9.375 in. from the top surface of the SCORING PLATFORM and then spaced every 11.875 in.",
  "IS", BACKSTOP, "describe backstop and graduations", rows=[BACKSTOP, D_BACKSTOP_H, *RC_LEVEL_ZONES], consequence={"kind": "NONE", "words": ""})
S("st.2.1.5-2", "2.1.5",
  "Each ALLIANCE’S side of the FIELD contains the following zones: ... "
  "each AUTO ZONE is a 6 ft. 2 in. wide infinitely tall volume ... "
  "LANDFILL ZONE: Bounded by, but does not include, the STEP, GUARDRAILS, and a 2 in. line of White gaffers tape running between ... "
  "the GUARDRAILS on either side of the FIELD. ... "
  "STAGING ZONES: Each ALLIANCE has three (3) STAGING ZONES ... "
  "and Yellow TOTES on their half of the FIELD.",
  "IS", Z_AUTO, "define alliance zones", rows=[Z_AUTO, Z_LANDFILL, Z_STAGING], consequence={"kind": "NONE", "words": ""})
S("st.2.1.6-bg", "2.1.6",
  "The Landmark is not intended to be a vision target.",
  "IS", LANDMARK, "note landmark purpose", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})
S("st.2.2-bg", "2.2",
  "Each ALLIANCE STATION contains one (1) Bin which contains LITTER.",
  "IS", Z_ALLIANCE_STATION, "note alliance station contents", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})
S("st.2.2.1-bg", "2.2.1",
  "Each PLAYER STATION contains the following electronic components for Teams: ... "
  "One Ethernet Cable. ... One 120VAC NEMA 5-15R power outlet. ... 3-Amp circuit breaker ... "
  "One Emergency Stop (E-Stop) button. ... a ROBOT if necessary. ... "
  "One Team sign. ... One Team LED. ... STATION. Team LED states include: ... "
  "Solid - indicates that the ROBOT is connected ... Blinking - indicates ... ROBOT has lost connectivity. ... "
  "Off – indicates that MATCH has not started yet ... One Timer (in the middle PLAYER STATION only). ... "
  "Competition ARENA hardware and wiring. ... One (1) Phillips Color Kinetics iColor Flex LMX LED light string. ... "
  "Light State Meaning Green FIELD is safe to enter",
  "IS", PLAYER_STATION, "describe player station hardware and LEDs", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})
S("st.2.2.2-2", "2.2.2",
  "Centered above the TOTE CHUTE is the LITTER CHUTE. The LITTER CHUTE is a 6 in. by 6 in. opening",
  "IS", LITTER_CHUTE, "describe litter chute", rows=[LITTER_CHUTE, R_LITTER_CHUTE], consequence={"kind": "NONE", "words": ""})
S("st.2.3.1-2", "2.3.1",
  "Each MATCH begins with 128 Gray TOTES and six (6) Yellow TOTES. ... "
  "A. Twelve (12) Gray TOTES are placed on the STEP. ... "
  "B. Twenty-eight (28) Gray TOTES are placed in each LANDFILL ZONE. ... "
  "C. Thirty (30) Gray TOTES are placed in each ALLIANCE STATION. ... "
  "D. One (1) Yellow TOTE is placed in each of the six (6) Taped Boxes",
  "IS", SUP_GRAY_TOTAL, "stage totes", rows=[SUP_GRAY_TOTAL, SUP_YELLOW_TOTAL], consequence={"kind": "NONE", "words": ""})
S("st.2.3.1-bg", "2.3.1",
  "Kit of Parts totes used from 2011 through 2013 ... "
  "Teams may elect to move some or all of the Yellow TOTES ... "
  "The Gray TOTES on the STEP are positioned right side up ... "
  "There are twenty-eight (28) Gray TOTES in each ALLIANCE LANDFILL ZONE ... "
  "TOTES in each ALLIANCE STATION are stacked in ten (10) stacks ... "
  "TOTES will be removed from play at the end of the MATCH ... "
  "Damaged TOTES count for scoring purposes",
  "IS", GRAY_TOTE, "describe tote staging and wear", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})
S("st.2.3.2-2", "2.3.2",
  "There are ten (10) RECYCLING CONTAINERS on the FIELD at the start of the MATCH.",
  "IS", SUP_RC_TOTAL, "stage recycling containers", rows=[SUP_RC_TOTAL], consequence={"kind": "NONE", "words": ""})
S("st.2.3.2-bg", "2.3.2",
  "Each RECYCLING CONTAINER is oriented such that the handles point ... "
  "RECYCLING CONTAINERS are ineligible for scoring and will be removed from play",
  "IS", RC, "describe container staging and wear", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})
S("st.2.3.3-2", "2.3.3",
  "Each ALLIANCE starts the MATCH with ten (10) LITTER, all of which are located in a white Bin.",
  "IS", SUP_LITTER_TOTAL, "stage litter", rows=[SUP_LITTER_TOTAL, LITTER_BIN], consequence={"kind": "NONE", "words": ""})
S("st.2.3.3-bg", "2.3.3",
  "LITTER will be removed from play if, in the judgment of the Head REFEREE",
  "IS", LITTER, "describe litter wear", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})
S("st.5.5.4-2", "5.5.4",
  "If a Team receives a RED CARD during the Playoff MATCHES, the entire ALLIANCE receives a RED CARD for that MATCH",
  "IS", PEN_RED, "apply playoff red card to alliance", rows=[PEN_RED, ADDS_YELLOW_PLAYOFF], consequence={"kind": "NONE", "words": ""})
S("st.5.5.4-bg", "5.5.4",
  "YELLOW CARDS and RED CARDS are used in FRC to manage team and ROBOT behavior ... "
  "Examples of egregious behavior include ... "
  "Once a Team receives a YELLOW or RED CARD, its Team number will be presented ... "
  "All YELLOW CARDS are cleared at the conclusion of Qualification MATCHES ... "
  "YELLOW and RED CARDS are applied based on the following: ... "
  "Time YELLOW or RED CARD earned: MATCH to which CARD is applied:",
  "IS", PEN_YELLOW, "describe card display and event carryover", scope="OUT_NOT_A_RULE", consequence={"kind": "NONE", "words": ""})

# Drawing sources (read_from IMAGE: numbers and short BOM labels only, FE-00038 Rev 1)
S("st.fe-00038-sheet-2-1", "FE-00038 sheet 2", FE_2.quote, "IS", GUARDRAIL,
  "drawn field assembly BOM labels", read_from="IMAGE", rows=[CARPET, GUARDRAIL, ALLIANCE_WALL])
S("st.fe-00038-sheet-5-1", "FE-00038 sheet 5", FE_5.quote, "IS", FIELD,
  "drawn field overall, step, and platform layout dimensions", read_from="IMAGE",
  rows=[FIELD, SCORING_PLATFORM])
S("st.fe-00038-sheet-6-1", "FE-00038 sheet 6", FE_6.quote, "IS", Z_STAGING,
  "drawn field tape, zone, and landmark dimensions", read_from="IMAGE", rows=[Z_STAGING])
S("st.fe-00038-sheet-7-1", "FE-00038 sheet 7", FE_7.quote, "IS", HP_STATION,
  "drawn human player station chute dimensions", read_from="IMAGE",
  rows=[HP_STATION, TOTE_CHUTE, LITTER_CHUTE])

ALL_ROWS = [
    DOC, DOC_DRAWING, FE_2, FE_5, FE_6, FE_7, *RULES.values(),
    S1_1, S2_1, S2_1_1, S2_1_2, S2_1_3, S2_1_4, S2_1_5, S2_1_6, S2_2, S2_2_1, S2_2_2, S2_2_3,
    S2_3_1, S2_3_2, S2_3_3, S3_1_1, S3_1_2, S3_1_2_1, S3_1_2_2, S3_1_2_3, S3_1_2_4, S3_1_3,
    S4_1_BUMPERS, S5_3_3, S5_5_4, S_GLOS_STARTING, S_TABLE_3_1, S_TABLE_3_2,
    S_TABLE_4_1, S_TABLE_4_2, S_TABLE_4_3, S_TABLE_4_4, S_FIG_3_4,
    GAME, P_AUTO, P_TELEOP, W_BEFORE_FINAL_20, EV_OTHER, EV_CHAMP,
    PEN_FOUL, PEN_YELLOW, PEN_RED, PEN_DISABLED, PEN_MATCH_HELD, PEN_BARRED,
    ADDS_YELLOW_QUAL, ADDS_YELLOW_PLAYOFF,
    FIELD, CARPET, GUARDRAIL, ALLIANCE_WALL, PLAYER_STATION, HP_STATION, TOTE_CHUTE, CHUTE_DOOR,
    LITTER_CHUTE, SCORING_PLATFORM, PLATFORM_RAMP, BACKSTOP, STEP, LANDMARK, STARTING_LINE, LITTER_BIN,
    Z_FIELD, Z_ALLIANCE_SIDE, Z_AUTO, Z_LANDFILL, Z_STAGING, Z_STEP, Z_ALLIANCE_STATION, Z_HP_ZONE,
    Z_OUTSIDE_FIELD, Z_BEHIND_STARTING, *RC_LEVEL_ZONES,
    ROBOT, BATTERY, BATT_CONN, OP_CONSOLE, TRACTION, TEAM_NUM, FRAME, MOTOR, MAIN_BREAKER,
    PDP, PDP_BREAKER, WAGO, POWER_REG, MOTOR_CTRL, RELAY_MOD, PCM, VRM, ROBORIO, RADIO, RSL,
    CUSTOM_CIRCUIT, WIRE, PNEU_PART, COMPRESSOR, PRESSURE_SW, RELIEF_VALVE, VENT_PLUG, REGULATOR,
    GAUGE_STORED, GAUGE_WORKING, SOLENOID_VALVE, TUBING,
    COACH, DRIVER, HUMAN_PLAYER, DRIVE_TEAM, ALLIANCE_MEMBERS, DRIVERS_AND_HP,
    GRAY_TOTE, YELLOW_TOTE, TOTES, RC, LITTER, ALL_PIECES,
    D_FIELD_W, D_FIELD_D, D_WALL_H, D_PLAT_W, D_PLAT_D, D_PLAT_H, D_BACKSTOP_H, D_STEP_H, D_STEP_W,
    D_START_LINE, DISPUTE_START_LINE,
    D_GRAY_TOTE_L, D_GRAY_TOTE_W, D_GRAY_TOTE_H, D_GRAY_TOTE_M,
    D_YELLOW_TOTE_L, D_YELLOW_TOTE_W, D_YELLOW_TOTE_H, D_YELLOW_TOTE_M,
    D_RC_H, D_RC_D, D_RC_M, D_LITTER_L, D_LITTER_D,
    NS_PERIMETER, NS_BUMPERS, NS_LITTER_MASS,
    SUP_GRAY_TOTAL, SUP_YELLOW_TOTAL, SUP_RC_TOTAL, SUP_LITTER_TOTAL,
    R_TOTE_CHUTE, R_LITTER_CHUTE, R_LITTER_WALL,
    ACH_ROBOT_IN_AUTO, ACH_ROBOT_SET, ACH_YELLOW_IN_AUTO, ACH_STACKED_TOTE_SET, ACH_TOTE_SET,
    ACH_RC_IN_AUTO, ACH_CONTAINER_SET, ACH_YELLOW_ON_STEP, ACH_COOP_SET, ACH_COOP_STACK,
    ACH_GRAY_TOTE_PIECE, ACH_GRAY_TOTE_SCORED, ACH_RC_SCORED, *ACH_RC_LEVEL_PIECES, *ACH_RC_LEVELS,
    ACH_LITTER_ON_RC, ACH_RC_WITH_LITTER_PIECE, ACH_RC_WITH_LITTER,
    ACH_LITTER_LANDFILL_PIECE, ACH_LITTER_LANDFILL, ACH_UNPROCESSED_PIECE, ACH_UNPROCESSED_LITTER,
    AW_ROBOT_SET, AW_TOTE_SET, AW_CONTAINER_SET, AW_STACKED_TOTE_SET, AW_GRAY_TOTE, *AW_RC_LEVELS,
    AW_RC_LITTER, AW_LITTER_LANDFILL, AW_UNPROCESSED, AW_COOP_SET, AW_COOP_STACK,
    CAP_TOTE_SET, CAP_COOP, CAP_ROBOT_SET, CAP_CONTAINER_SET,
    COST_GROUP, FABRICATED_ITEM, TRANSPORT,
    *(m for m, _, _ in MOTORS_T4_1), REQ_R18_MOTORS, LIM_CIM_QTY,
    LIM_ELEC_SOL_STROKE, LIM_ELEC_SOL_POWER, LIM_SERVO_POWER,
    *BRANCH_LIMITS, *WIRE_CIRCUITS, *WIRE_LIMITS, REQ_R42,
    *GAME_RULES, *ROBOT_RULES, *TOURNAMENT_RULES, COST_EGREGIOUS,
]
