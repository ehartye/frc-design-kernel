"""2018 FIRST Robotics Competition, FIRST POWER UP: the season, described from manual/manual.md only.

Written pass by pass (skills/season-rules-breakdown/SKILL.md). Reading log: `# READING:` lines at the rows.
"""

import datetime
import json
import re
import sys
from fractions import Fraction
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


def ids(*rows) -> list[str]:
    out = []
    for r in rows:
        if isinstance(r, (list, tuple)):
            out.extend(ids(*r))
        elif hasattr(r, "id"):
            out.append(r.id)
        elif isinstance(r, str):
            out.append(r)
    return out


def S(sid, rule, quote, modality, subject, act, **kw):
    row_list = kw.pop("rows", ())
    kw["rows"] = [r.id if hasattr(r, "id") else r for r in row_list]
    if "subject" not in kw and hasattr(subject, "id"):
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


def thing(ident, label, sources, kind, belongs=Belonging.SHARED, copies=C(1), part_of=(), members=(),
          leaves_out=(), roles=(), term=NS, ordered_by=()):
    return Thing(id=ident, label=label[:100], sources=tuple(sources), term=term, kind=kind,
                 belongs=belongs, copies=copies, part_of=tuple(part_of), members=tuple(members),
                 leaves_out=tuple(leaves_out), roles=tuple(roles), ordered_by=tuple(ordered_by))


def zone(ident, label, sources, form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=C(1),
         top=UNB, tape=NA, part_of=(), term=NS):
    return Zone(id=ident, label=label[:100], sources=tuple(sources), term=term, form=form,
                belongs=belongs, copies=copies, top=top, tape=tape, part_of=tuple(part_of))


def dim(ident, label, sources, of, measure, value, reference=NA):
    return Dimension(id=ident, label=label[:100], sources=tuple(sources), of=of,
                     measure=measure, value=value, reference=reference)


def ach(ident, label, sources, actor, test, term=NS):
    return Achievement(id=ident, label=label[:100], sources=tuple(sources), term=term, actor=actor, test=test)


def awd(ident, label, sources, achievement, value, during=(), assessed=None, levels=BOTH_LEVELS,
        term=NS, each_beyond=NA, credit_event=NA, competition=NA):
    return Award(id=ident, label=label[:100], sources=tuple(sources), term=term, achievement=achievement,
                 value=value, during=tuple(during), assessed=assessed, levels=tuple(levels),
                 each_beyond=each_beyond, credit_event=credit_event, competition=competition)


def give(pen, times=Times.ONCE, whom=Whom.VIOLATING_ALLIANCE):
    return Sanction(penalty=pen, times=times, whom=whom)


def tier(*effects, when=(), if_any=(), stated="", combine=ADD, choice=False):
    return Tier(when=tuple(when), applies_if=tuple(if_any), stated=stated, combine=combine,
                effects=tuple(effects), officials_choose=choice)


def touches(part, things=(), excludes=(), via=(), within=(), touching=True, support=Support.CONTACT, robot=ACT):
    return Touches(robot=robot, part=part, things=tuple(things), excludes=tuple(excludes),
                   via=tuple(via), within=tuple(within), touching=touching, support=support)


def in_zone(part, zones, test=ZoneTest.PARTLY_IN, robot=ACT):
    return InZone(robot=robot, part=part, test=test, zones=tuple(zones))


def in_state(state, holds=True, robot=ACT):
    return InState(robot=robot, state=state, holds=holds)


def meas(subject, measure, least=UNB, most=UNB, per=(Per.EACH_ROBOT,), basis=MEAS, edges=Edges.ALLOWED, groups=Groups.WHOLE):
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


def rule_text(key: str, start: str, end: str = "") -> str:
    text = QUOTES[key]["text"]
    i = text.index(start)
    if end:
        j = text.index(end, i) + len(end)
        return text[i:j]
    return text[i:]


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


# =====================================================================================================================
# PASS 3: Document, Sources, and Scope
# =====================================================================================================================
# READING: Terms copied as printed in Section 11 Glossary or the defining section in capitals (needed-facts.md).
# READING: Document.location may now serve a later edition than the copy read; sha256 identifies the exact PDF.
# READING: 2018FRCGameSeasonManual.pdf prints per-section revision marks (V0..V11) in running footers and no issue date.
DOC_MANUAL = Document(
    id="doc.manual-2018",
    label="2018 FIRST POWER UP Game & Season Manual",
    kind=DocKind.MANUAL,
    version="S1 V1, S2 V0, S3 V8, S4 V4, S5 V0, S6 V2, S7 V8, S8 V11, S10 V9, S11 V2",
    issued=NS,
    location="https://firstfrc.blob.core.windows.net/frc2018/Manual/2018FRCGameSeasonManual.pdf",
    sha256="e1dac45e5d2277f0e88222330458ebb3fdf2579700444218279e4a56235035c7",
)
DOC_DRAWING = Document(
    id="doc.fe-00041",
    label="2018 Field Layout and Marking (FE-00041 rev 1)",
    kind=DocKind.DRAWING,
    version="FE-00041 rev 1 (plus FE-00041-02, FE-00041-03)",
    issued=datetime.date(2018, 2, 12),
    location="https://firstfrc.blob.core.windows.net/frc2018/Drawings/LayoutandMarkingDiagram.pdf",
    sha256="931831d3b28f5086845529f37c701bd31a31623bf5bf669af8522d1933b17da9",
)
FE_3 = Source(
    id="src.fe-00041-sheet-3", label="FE-00041 sheet 3", key="FE-00041 sheet 3",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=3, coverage=Coverage.COVERED,
    quote="105.75, 168.00, (85.25), (12.00), (29.69), (71.57), (140.00), (196.00), (261.47), (299.65)",
)
FE_4 = Source(
    id="src.fe-00041-sheet-4", label="FE-00041 sheet 4", key="FE-00041 sheet 4",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=4, coverage=Coverage.COVERED,
    quote="2x 155.00, 3x 120.00, 264.00, 48.00, 30.00, 288.00, 72.00, 95.25, 120.00, (98.00), 42.00, 45.00, 36.00, 48.00",
)
FE_02 = Source(
    id="src.fe-00041-02", label="FE-00041-02", key="FE-00041-02",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=5, coverage=Coverage.COVERED,
    quote="FE-00041-02 Side Border: FE-00029 Field Gate, Assembly (2), FE-00047 Gate Plastic Assembly (2)",
)
FE_03 = Source(
    id="src.fe-00041-03", label="FE-00041-03", key="FE-00041-03",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=6, coverage=Coverage.COVERED,
    quote="FE-00041-03 End Wall: Drivers Station Support (3), Assembly, Exchange, GE-18100",
)

# Out-of-scope numbered rules with reasons (event/tournament/conduct/pit-schedule/inspection-process rules).
OUT_SCOPE = {
    # Conduct rules governing event behavior / match throwing / single robot per season / question box / pit work
    "C02": (Coverage.OUT_EVENT, "Event civility and personal conduct rule (no match or robot design rule)."),
    "C03": (Coverage.OUT_EVENT, "Tournament conduct rule prohibiting encouraging other alliances to throw matches."),
    "C04": (Coverage.OUT_EVENT, "Tournament conduct rule prohibiting accepting coercion to throw matches."),
    "C05": (Coverage.OUT_EVENT, "Event/season eligibility rule limiting each team to entering one robot per season."),
    "C06": (Coverage.OUT_EVENT, "Event attendance rule requiring teams to show up to assigned matches."),
    "C08": (Coverage.OUT_EVENT, "Event procedure rule governing who may address the Head Referee in the question box."),
    "C10": (Coverage.OUT_EVENT, "Event pit-hours rule governing where and when teams may fabricate items at an event."),
    # Bag-and-tag / Stop Build Day / Robot Access Period / Withholding Allowance (event/schedule logistics)
    "R16": (Coverage.OUT_EVENT, "Stop Build Day bag-and-tag schedule rule (not a robot design property)."),
    "R17": (Coverage.OUT_EVENT, "Bag-and-tag transport procedure allowing up to three sealed bags."),
    "R18": (Coverage.OUT_EVENT, "Between-event re-bagging procedure."),
    "R19": (Coverage.OUT_EVENT, "Hands-off schedule rule between Stop Build Day, events, and pit hours."),
    "R20": (Coverage.OUT_EVENT, "2-day event Robot Access Period schedule rule (6-hour unlock allowance)."),
    "R21": (Coverage.OUT_EVENT, "Event load-in unbagging procedure requiring Inspector lock-up form approval."),
    "R22": (Coverage.OUT_EVENT, "Event load-in Withholding Allowance (30 lb spare fabricated items brought to venue)."),
    # Inspection process rules (I01 is in-scope as the robot definition/systems rule)
    "I02": (Coverage.OUT_EVENT, "Event eligibility rule requiring initial complete inspection before competing."),
    "I03": (Coverage.OUT_EVENT, "Event inspection procedure requiring all mechanisms to be presented at inspection."),
    "I04": (Coverage.OUT_EVENT, "Event re-inspection procedure after post-inspection robot modifications."),
    "I05": (Coverage.OUT_EVENT, "Event inspection procedure requiring presentation of the Cost Accounting Worksheet."),
    "I06": (Coverage.OUT_EVENT, "Event inspection safety procedure requiring robots to be powered off during inspection."),
    "I07": (Coverage.OUT_EVENT, "Event inspection procedure requiring at least one student team member present."),
    # Tournament scheduling, practice, timeouts, backup teams, lineups, championship/district advancement
    "T01": (Coverage.OUT_EVENT, "Practice match filler-line eligibility rule."),
    "T02": (Coverage.OUT_EVENT, "Pre-event field measurement period procedure."),
    "T04": (Coverage.OUT_EVENT, "Playoff tournament timeout allocation rule."),
    "T05": (Coverage.OUT_EVENT, "Playoff timeout coupon submission procedure."),
    "T06": (Coverage.OUT_EVENT, "Playoff timeout non-cascading procedure."),
    "T07": (Coverage.OUT_EVENT, "Playoff timeout non-transferability rule."),
    "T08": (Coverage.OUT_EVENT, "Playoff backup team call-up procedure."),
    "T09": (Coverage.OUT_EVENT, "Playoff timeout/backup request cutoff after match stop."),
    "T11": (Coverage.OUT_EVENT, "Playoff match lineup submission procedure."),
    "T12": (Coverage.OUT_EVENT, "Playoff lineup lock rule unless a timeout is called."),
    "T13": (Coverage.OUT_EVENT, "Playoff replay lineup rule."),
    "T14": (Coverage.OUT_EVENT, "Championship/Subdivision floor button access rule."),
    "T15": (Coverage.OUT_EVENT, "Einstein Finals tiebreaker replay tournament rule."),
    "T16": (Coverage.OUT_EVENT, "FIRST Championship pre-qualification definition."),
    "T17": (Coverage.OUT_EVENT, "Regional event FIRST Championship qualification criteria."),
    "T18": (Coverage.OUT_EVENT, "Regional Wild Card slot generation rule."),
    "T19": (Coverage.OUT_EVENT, "Regional Finalist Wild Card skipping rule."),
    "T20": (Coverage.OUT_EVENT, "Unused Wild Card slot policy."),
    "T21": (Coverage.OUT_EVENT, "FIRST Championship Waitlist Wild Card policy."),
    "T22": (Coverage.OUT_EVENT, "District Championship qualification criteria."),
}

RULES: dict[str, Source] = {}
for _key, _info in QUOTES.items():
    _cov = OUT_SCOPE[_key][0] if _key in OUT_SCOPE else Coverage.COVERED
    RULES[_key] = Source(
        id=f"src.{_key.lower()}",
        label=_key,
        document=DOC_MANUAL,
        kind=SourceKind.NUMBERED_RULE,
        key=_key,
        page=_info["page"],
        quote=_info["text"],
        coverage=_cov,
    )
    if _key in OUT_SCOPE:
        # READING: Out-of-scope rule recorded in OUT_SCOPE above.
        S(f"st.{_key.lower()}-1", _key, _info["text"][:160], "IS", "", OUT_SCOPE[_key][1], scope="OUT_EVENT")


def sec(ident, key, page, quote):
    return Source(id=ident, label=key, document=DOC_MANUAL, kind=SourceKind.SECTION, key=key, page=page, quote=quote, coverage=Coverage.COVERED)


def tbl(ident, key, page, quote):
    return Source(id=ident, label=key, document=DOC_MANUAL, kind=SourceKind.TABLE, key=key, page=page, quote=quote, coverage=Coverage.COVERED)


def glos(ident, key, page, quote):
    return Source(id=ident, label=key, document=DOC_MANUAL, kind=SourceKind.GLOSSARY, key=key, page=page, quote=quote, coverage=Coverage.COVERED)


# Section & Table Sources used in Passes 4–6
SEC_2 = sec(
    "src.sec-2", "2", 13,
    "FIRST® POWER UPSM, the 2018 FIRST® Robotics Competition game, includes two alliances of video game characters "
    "and their human operators who are trapped in an arcade game. ... Each three-team alliance prepares to defeat "
    "the boss in three ways:",
)
SEC_3 = sec(
    "src.sec-3", "3", 15,
    "The ARCADE includes all elements of the game infrastructure that are required to play FIRST® POWER UPSM: "
    "the FIELD, SWITCHES, the SCALE, VAULTS, carpet, the POWER CUBES, and all equipment needed for FIELD control, "
    "ROBOT control, and scorekeeping. ... dimensions included in the manual are nominal.",
)
SEC_3_1 = sec(
    "src.sec-3-1", "3.1", 16,
    "ALLIANCE STATION: a 22 ft. (~671 cm) wide by 10 ft. (~305 cm) deep by 10 ft. (~305 cm) tall volume formed by, "
    "and including three (3) PLAYER STATIONS, an EXCHANGE wall, and 2 in. ALLIANCE colored gaffers tape. ... "
    "AUTO LINE: a line of 2 in. (~5 cm), black gaffers tape that is the width of the FIELD and is 10 ft. (~305 cm) "
    "from each ALLIANCE WALL to the leading edge of the tape. ... "
    "EXCHANGE ZONE: A rectangular area 4 ft. (~122 cm) wide by 3 ft. (~91 cm) deep and infinitely tall volume "
    "bounded by the EXCHANGE wall and 2 in. (~5 cm) ALLIANCE colored gaffers tape. The EXCHANGE ZONE includes the "
    "tape, but excludes the wall. ... "
    "NULL TERRITORY: one of two, 7 ft. 11 ¼ in. (~242 cm) wide by 6 ft. (~183 cm) deep and infinitely tall volumes "
    "formed by 2 in. (~5 cm), white gaffers tape and the GUARDRAILS. The NULL TERRITORY includes the gaffers tape, "
    "but excludes the GUARDRAILS. The ALLIANCE’S NULL TERRITORY for a MATCH corresponds to the SCALE PLATE color "
    "in that NULL TERRITORY and does not change when the FORCE POWER UP is played. ... "
    "PLATFORM ZONE: a 11 ft. 1 ½ in. (~339 cm) wide by 9 ft. 11 ¾ in. (~304 cm) deep and infinitely tall volume "
    "bounded by 2 in. (~5 cm) ALLIANCE colored gaffers tape, the faces of the OUTRIGGERS, TOWER, and the SWITCH. "
    "The PLATFORM ZONE includes the gaffers tape, but excludes the SWITCH and the faces of the OUTRIGGERS AND TOWER. ... "
    "PORTAL: a 4 ft. (~122 cm) wide by 12 ft. 11 in. (~394 cm) deep infinitely tall volume bounded by, and including, "
    "2 in. (~5 cm). ALLIANCE colored gaffers tape and the PORTAL wall. ... "
    "POWER CUBE ZONE: A rectangular area 3 ft. 9 in. (~114 cm) wide by 3 ft. 6 in. (~107 cm) deep, bounded by the "
    "SWITCH and 2 in. (~5 cm) ALLIANCE colored gaffers tape. The POWER CUBE ZONE includes the gaffers tape, but "
    "excludes the SWITCH. ... "
    "STARTING LINE: a line of 2 in. (~5 cm), white gaffers tape that runs the width of the carpet and is 2 ft. 6 in. "
    "(~76 cm) behind the ALLIANCE WALL diamond plate, which includes the tape.",
)
SEC_3_2 = sec(
    "src.sec-3-2", "3.2", 17,
    "The FIELD for FIRST® POWER UPSM is a 27 ft. (~823 cm) by 54 ft. (~1646 cm) carpeted area, bound by and including "
    "the inward-facing surfaces of the GUARDRAILS, PORTALS, EXCHANGE walls and ALLIANCE WALLS. ... "
    "The GUARDRAIL is a system that consists of transparent polycarbonate supported on the top and bottom by "
    "aluminum extrusion. ... There are four (4) gates in the GUARDRAIL that allow access to the FIELD for placement "
    "and removal of ROBOTS. The gates are 3 ft. 2 in. (~97 cm) wide and closed and shielded during the MATCH.",
)
SEC_3_3 = sec(
    "src.sec-3-3", "3.3", 18,
    "There is one (1) SCALE centered in the field, and oriented so that the SCALE arm is parallel to the ALLIANCE "
    "WALL. The SCALE features an arm, RUNGS, PLATES, OUTRIGGERS, PLATFORMS, and TOWER. ... A cable protector extends "
    "from the center of each side of the PLATFORM and is 3 in. (~8 cm) wide and ¾ in. (~2 cm) high ... The cable "
    "protector is attached to the field with hook fastener, increasing the height to approximately ⅞ in. (~2 cm). ... "
    "The BRICKS are graphics depicting golden squares surrounded by a black outline that extends 12 in. (~30cm) "
    "above the horizontal surface of the PLATFORM. ... "
    "Each SCALE features two (2) PLATES which are 3 ft. (~91 cm) wide and 4 ft. (~122 cm) deep. The outside edges "
    "of the two PLATES are 15 ft. (~457 cm) apart. ... The wall closest to the center of the FIELD extends 1 ft. 3 in. "
    "(~38 cm) above the PLATE surface. The other walls extend up 3 ½ in (~9 cm) above the PLATE surface. ... "
    "At the start of the MATCH the PLATES are even, such that the outside edges of each PLATE are 5 ft. (~152 cm) "
    "+/- 1 in. (~2.5 cm) above the FIELD carpet. ... "
    "If the outside edge of an ALLIANCE colored PLATE is positioned between 4 ft. (~122 cm) and 4 ft. 8 in. (~142 cm) "
    "above the FIELD carpet then the ALLIANCE has OWNERSHIP of the SCALE. ... "
    "At the top of each SCALE there are two RUNGS, one per ALLIANCE. ... RUNGS consist of a 1 ft. 1 in. (~33 cm) long "
    "1 ¼ in. Schedule 40 aluminum pipe supported by 2 in. (~5 cm) box tubing. Each RUNG extends 8 ¼ in. (~21 cm). "
    "from the vertical face of the SCALE supports and 7 ft. (~213 cm) from the carpet to the top of the RUNG. ... "
    "The OUTRIGGERS are supports for the TOWER constructed from aluminum shielded by polycarbonate ... "
    "The TOWER is the central structure of the SCALE constructed from aluminum shielded by polycarbonate which "
    "supports the RUNGS and SCALE PLATES. The tower is 17 in. (~43 cm) wide and extends 2 in. (~5 cm) from the face "
    "of the OUTRIGGERS. ... "
    "Located at the base of the SCALE, on each side, is a PLATFORM covered with ALLIANCE colored HDPE. ... "
    "Each PLATFORM top is 8 ft. 8 in. (~264 cm) wide by 3 ft. 5 ¼ in. (~105 cm) deep and 3 ½ in. (~9 cm) tall. "
    "The PLATFORM includes ramps which are 1 ft. 1 in. (~33 cm) long with a 15.35 deg. angle.",
)
SEC_3_4 = sec(
    "src.sec-3-4", "3.4", 24,
    "There are two (2) SWITCHES on the FIELD, one per ALLIANCE. Each SWITCH is centered across the width of the "
    "FIELD, with the center of the SWITCH located 14 ft. (~427 cm) from the ALLIANCE STATION. Each SWITCH is "
    "surrounded by a FENCE. ... Each SWITCH features two (2) PLATES which are 3 ft. (~91 cm) wide and 4 ft. (~122 cm) "
    "deep. The outside edges of the two PLATES are 12 ft. (~366 cm) apart. ... The wall closest to the center of the "
    "FIELD extends 1 ft. 3 in. (~38 cm) above the PLATE surface. The other walls extend up 3 ½ in (~9 cm) above the "
    "PLATE surface ... The PLATES are 9 in. (~23 cm) above the carpet when the SWITCH is level. ... "
    "If the outside edge of an ALLIANCE’S colored PLATE is positioned between 3 in. (~8 cm) and 6 in. (~15 cm) "
    "above the FIELD carpet then the ALLIANCE has OWNERSHIP of its SWITCH. ... "
    "Each SWITCH is surrounded by a FENCE constructed from aluminum shielded by polycarbonate. The FENCE is "
    "12 ft. 9 ½ in. (~390 cm) wide by 4 ft. 8 in. (~142 cm) deep by 1 ft. 6 ¾ in. (~48 cm) tall.",
)
SEC_3_6 = sec(
    "src.sec-3-6", "3.6", 28,
    "The ALLIANCE WALL is the structure that separates ROBOTS from DRIVE TEAMS (except the TECHNICIAN) and consists "
    "of three (3) PLAYER STATIONS, and an EXCHANGE wall. ... A PLAYER STATION is one (1) of three (3) assigned "
    "positions in an ALLIANCE WALL from where a DRIVE TEAM operates their ROBOT. ... The shelf is 5 ft. 9 in. "
    "(~175 cm) wide and 1 ft. (~30 cm) deep. There is a 4 ft. 6 in. (~137 cm) long by 2 in. (nominal) wide strip of "
    "hook-and-loop tape (“loop” side) along the center of the support shelf ... "
    "An EXCHANGE is a polycarbonate wall 6 ft. 5 ¾ in. (~197 cm) tall by 4 ft. (~122 cm) wide located between PLAYER "
    "STATION 1 and PLAYER STATION 2 and used by ROBOTS to deliver POWER CUBES to HUMAN PLAYERS. ... Each EXCHANGE "
    "has a lower opening 1 ft. 4 ¼ in. (~41 cm) tall and is 1 ft. 9 in. (~53 cm) wide ... A small ramp, 1 ¾ in. "
    "(~4 cm) tall by 6 ½ in. (~17 cm) deep, leads to a series of conveyor rollers. ... tunnel that is 1 ft. 11 ¾ in. "
    "(~60 cm) deep. ... The RETURN opening is a 1ft. 2 in. (~36 cm) square, centered above the lower opening and is "
    "located 1 ft. 8 in. (~51 cm) above the carpet. Behind the RETURN opening is a 1 ft. 6 ½ in. (~47 cm) deep "
    "polycarbonate chute. ... The VAULT is an aluminum and plastic structure used by HUMAN PLAYERS to turn POWER "
    "CUBES in to POWER UPS. There are three (3) columns within the VAULT. Each column is 1 ft. 1-1/2 in. (~34 cm) "
    "wide by 3 ft. 3-1/4 in. (~100 cm) tall with the bottom located 1 ft. 3-1/2 in. (~39 cm) above the carpet.",
)
SEC_3_7 = sec(
    "src.sec-3-7", "3.7", 32,
    "HUMAN PLAYERS may deliver POWER CUBES to ROBOTS through either of the PORTAL walls. Each PORTAL wall features "
    "a 1 ft. 2 in. (~36 cm) square opening, centered across the width of the panel and located 1 ft. 8 in. (~51 cm) "
    "from the carpet. Behind the opening is a 1 ft. 6 ½ in. (~47 cm) polycarbonate chute.",
)
SEC_3_8 = sec(
    "src.sec-3-8", "3.8", 33,
    "POWER CUBES are used to affect the position of the SCALE and SWITCH PLATES, and can be traded in for POWER UPS. "
    "A POWER CUBE is a 1 ft. 1 in. (~33 cm) wide by 1 ft. 1 in. (~33 cm) deep by 11 in. (~27 cm) tall HDPE milk "
    "crate covered in a yellow nylon (600 Denier) cover. ... Each POWER CUBE weighs approximately 3 ¼ lbs (~1.5 kg).",
)
SEC_3_9 = sec(
    "src.sec-3-9", "3.9", 33,
    "Vision targets are located on the SWITCH FENCE facing the ALLIANCE WALL using 2 in. (~5 cm) strips of 3M 8830 "
    "Scotchlite Reflective Material ... Each vision target consists of two vertical, 16 in. (~41 cm) tall strips of "
    "reflective material, with a 4 in. (~10 cm) gap between them. ... approximately 15.3 in. (~39 cm) of viewable "
    "height when viewed straight on. The center of each target is located 51 7/8” in. (~132 cm) from the center of "
    "the SWITCH.",
)
SEC_4 = sec(
    "src.sec-4", "4", 37,
    "Each MATCH is divided in to two stages. The first stage, called Autonomous (AUTO), is the first fifteen (0:15) "
    "seconds of a MATCH in which ROBOTS operate without any DRIVE TEAM control or input. ... Teleoperated (TELEOP) "
    "is the second stage in a MATCH and is two minutes and fifteen seconds (2:15) long. ... The final thirty (30) "
    "seconds of the TELEOP stage is considered the ENDGAME ... "
    "A. Seven (7) in each PORTAL (on the carpet between the PORTAL wall and the STARTING LINE), minus any preloaded "
    "POWER CUBES, ... B. Six (6) next to each SWITCH. ... C. Ten (10) located in each ALLIANCE POWER CUBE PILE ... "
    "When a DRIVE TEAM loads their ROBOT onto the FIELD for a MATCH they may elect to preload up to one (1) POWER "
    "CUBE in or on their ROBOT such that it is fully and only supported by the ROBOT. A minimum of five (5) POWER "
    "CUBES must remain in each of their two (2) PORTALS after any preloads.",
)
SEC_4_2 = sec(
    "src.sec-4-2", "4.2", 39,
    "OWNERSHIP is a state of the ALLIANCE’S SWITCH or SCALE where it is tilted in favor of an ALLIANCE colored "
    "PLATE, such that the outside edge of the ALLIANCE colored PLATE is at or less than a specified height above "
    "the carpet. ALLIANCES earn points when OWNERSHIP is established and additional points for each additional "
    "second of OWNERSHIP. ... An ALLIANCE has OWNERSHIP of their SWITCH when: A. the SWITCH is tilted in favor of "
    "their ALLIANCE colored PLATE, such that the outside edge of the ALLIANCE colored PLATE is at or less than 6 in. "
    "(~15 cm) from the floor for at least one (1) second, or B. they have played the FORCE POWER UP at level 1 or 3 "
    "... An ALLIANCE has OWNERSHIP of the SCALE when: A. the SCALE is tilted in favor of their ALLIANCE colored "
    "PLATE, such that the outside edge of the ALLIANCE’S colored PLATE is at or lower than 4 ft. 8 in. (~142 cm) "
    "from the floor for at least one (1) second and there isn’t an active opponent’s Level 2 or 3 FORCE, or "
    "B. they have played the FORCE POWER UP at level 2 or 3 ... "
    "An ALLIANCE can earn up to four (4) Ranking Points (RP) per Qualification MATCH, as described in Table 4-1. "
    "There are no RP, or comparable point bonuses, in Playoff MATCHES.",
)
SEC_4_3 = sec(
    "src.sec-4-3", "4.3", 41,
    "POWER UPS are advantages an ALLIANCE can earn and play throughout the TELEOP stage of the MATCH. ... "
    "If LEVITATE is played the CLIMB is credited randomly to any ROBOT on the ALLIANCE who is not PARKING or "
    "CLIMBING at the end of the MATCH. If all ROBOTS on the ALLIANCE are either PARKING or CLIMBING, one randomly "
    "chosen PARKING ROBOT will be upgraded from PARKING to CLIMBING. ... "
    "Only one (1) instance of the FORCE or BOOST POWER UP can be active at a time. ... "
    "The LEVITATE POWER UP can be played at any time during the TELEOP stage. ... "
    "an ALLIANCE may only play each POWER UP one time in the MATCH. Additional POWER CUBES placed into the FORCE "
    "or BOOST columns after the activation of the corresponding POWER UP do earn points for the ALLIANCE.",
)
SEC_4_5 = sec(
    "src.sec-4-5", "4.5", 43,
    "A DRIVE TEAM is a set of up to five (5) people from the same FIRST Robotics Competition Team responsible for "
    "Team performance for a specific a MATCH.",
)
SEC_8_1 = sec(
    "src.sec-8-1", "8.1", 64,
    "ROBOTS are made up of COMPONENTS and MECHANISMS. A COMPONENT is any part in its most basic configuration ... "
    "A MECHANISM is a COTS or custom assembly of COMPONENTS that provide specific functionality on the ROBOT.",
)
SEC_10_7 = sec(
    "src.sec-10-7", "10.7", 114,
    "YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically converted to a RED CARD. ... "
    "During the Playoff MATCHES, if a Team receives a YELLOW or RED CARD, it results in the entire ALLIANCE "
    "receiving the YELLOW or RED CARD for that MATCH. If two different Teams on the same ALLIANCE are issued "
    "YELLOW CARDS, the entire ALLIANCE is issued a RED CARD.",
)

TBL_4_1 = tbl(
    "src.table-4-1", "Table 4-1", 40,
    " ... ".join(r["quote"] for r in find_table(MANUAL_MD, "Table 4-1")["rows"][1:]),
)
TBL_4_2 = tbl(
    "src.table-4-2", "Table 4-2", 41,
    " ... ".join(r["quote"] for r in find_table(MANUAL_MD, "Table 4-2")["rows"][1:]),
)
TBL_4_3 = tbl(
    "src.table-4-3", "Table 4-3", 43,
    " ... ".join(r["quote"] for r in find_table(MANUAL_MD, "Table 4-3")["rows"][1:]),
)
TBL_4_4 = tbl(
    "src.table-4-4", "Table 4-4", 43,
    " ... ".join(r["quote"] for r in find_table(MANUAL_MD, "Table 4-4")["rows"][1:]),
)
TBL_8_1 = tbl("src.table-8-1", "Table 8-1", 83, "Motor Name Part Numbers Available CIM ... Motors integral to a COTS sensor")
TBL_8_2 = tbl("src.table-8-2", "Table 8-2", 85, "Electrical Load Motor Controller Relay Module Pneumatics Controller")
TBL_8_3 = tbl("src.table-8-3", "Table 8-3", 90, "Branch Circuit Circuit Breaker Value Quantity Allowed Per Breaker")
TBL_8_4 = tbl("src.table-8-4", "Table 8-4", 91, "Application Minimum Wire Size")

# =====================================================================================================================
# PASS 4: Clock, EventKind, and Penalties
# =====================================================================================================================
# READING: Game.year=2018 from title "2018 Game & Season Manual"; Game.name="FIRST POWER UP" from Section 2 p. 13.
# READING: 2018 manual omits a general continuous-foul cadence (G14/G15/G25 state 5 s specifically); using 10 s default.
GAME = Game(
    id="game.2018",
    label="FIRST POWER UP (2018)",
    sources=(SEC_2, SEC_4),
    alliances=C(2),
    robots_per_alliance=C(3),
    teams_per_alliance=C(4),
    match_end=I(150),
    momentary_under=D(3),
    continuous_over=D(10),
    evidence_cutoff=NS,
    year=2018,
    name="FIRST POWER UP",
)

P_AUTO = Period(
    id="period.auto", label="AUTO", sources=(SEC_4,),
    kind=PeriodKind.PHASE, start=I(0), end=I(15), control=Control.AUTONOMOUS,
)
P_TELEOP = Period(
    id="period.teleop", label="TELEOP", sources=(SEC_4,),
    kind=PeriodKind.PHASE, start=I(15), end=I(150), control=Control.DRIVER_OPERATED,
)
P_ENDGAME = Period(
    id="period.endgame", label="ENDGAME", sources=(SEC_4,),
    kind=PeriodKind.WINDOW, start=I(120), end=I(150), control=NA,
)

PEN_FOUL = Penalty(
    id="pen.foul", label="FOUL", sources=(TBL_4_3,),
    term="FOUL", points_to_opponent=P(5), effect=PenaltyEffect.POINTS_TO_OPPONENT,
)
PEN_TECH = Penalty(
    id="pen.tech-foul", label="TECH FOUL", sources=(TBL_4_3,),
    term="TECH FOUL", points_to_opponent=P(25), effect=PenaltyEffect.POINTS_TO_OPPONENT,
)
PEN_YELLOW = Penalty(
    id="pen.yellow-card", label="YELLOW CARD", sources=(TBL_4_3,),
    term="YELLOW CARD", points_to_opponent=P(0), effect=PenaltyEffect.WARNING,
)
PEN_RED = Penalty(
    id="pen.red-card", label="RED CARD", sources=(TBL_4_3,),
    term="RED CARD", points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED,
)
PEN_DISABLE = Penalty(
    id="pen.disabled", label="DISABLED", sources=(TBL_4_3,),
    term="DISABLED", points_to_opponent=P(0), effect=PenaltyEffect.DISABLED,
)
PEN_DQ = Penalty(
    id="pen.disqualified", label="DISQUALIFIED", sources=(TBL_4_3,),
    term="DISQUALIFIED", points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED,
)
PEN_WARN = Penalty(
    id="pen.verbal-warning", label="Verbal warning", sources=(RULES["S02"],),
    term=NS, points_to_opponent=P(0), effect=PenaltyEffect.WARNING,
)
PEN_HELD = Penalty(
    id="pen.match-held", label="MATCH held until corrected", sources=(RULES["G01"],),
    term=NS, points_to_opponent=P(0), effect=PenaltyEffect.MATCH_HELD,
)
PEN_BARRED = Penalty(
    id="pen.barred", label="Not allowed to participate in MATCH", sources=(RULES["S01"],),
    term=NS, points_to_opponent=P(0), effect=PenaltyEffect.BARRED,
)

ADD_TEAM = AddsUp(
    id="addup.yellow-to-red-team", label="Second YELLOW CARD converts to RED CARD (team)",
    sources=(TBL_4_3, SEC_10_7), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED,
    per=Per.EACH_TEAM, levels=QUAL,
)
ADD_ALLIANCE = AddsUp(
    id="addup.yellow-to-red-alliance", label="Two YELLOW CARDS convert to RED CARD (playoff alliance)",
    sources=(SEC_10_7,), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED,
    per=Per.EACH_ALLIANCE, levels=PLAYOFF,
)

# =====================================================================================================================
# PASS 5: Named Things, Zones, and Pieces
# =====================================================================================================================
# Field & Arcade structures
T_ARCADE = thing("thing.arcade", "ARCADE", [SEC_3], ThingKind.FIELD, term="ARCADE")
T_FIELD = thing("thing.field", "FIELD", [SEC_3_2, FE_3], ThingKind.FIELD, part_of=[T_ARCADE], term="FIELD")
T_CARPET = thing("thing.carpet", "FIELD carpet", [SEC_3_2], ThingKind.FIXED_STRUCTURE, part_of=[T_FIELD], term=NS)
T_GUARDRAIL = thing("thing.guardrail", "GUARDRAIL", [SEC_3_2, FE_02], ThingKind.FIXED_STRUCTURE, part_of=[T_FIELD], term="GUARDRAIL")
T_GATE = thing("thing.gate", "GUARDRAIL gate", [SEC_3_2, FE_02], ThingKind.MOVING_STRUCTURE, copies=C(4), part_of=[T_GUARDRAIL], term=NS)

D_FIELD_W = dim("dim.field-width", "FIELD width", [SEC_3_2], T_FIELD, Measure.WIDTH, band(L(27, "ft")))
D_FIELD_D = dim("dim.field-depth", "FIELD depth", [SEC_3_2], T_FIELD, Measure.DEPTH, band(L(54, "ft")))
D_GATE_W = dim("dim.gate-width", "Gate width", [SEC_3_2], T_GATE, Measure.WIDTH, band(L(38, "in")))

# SCALE and its parts
T_SCALE = thing("thing.scale", "SCALE", [SEC_3_3], ThingKind.MOVING_STRUCTURE, part_of=[T_ARCADE], term="SCALE")
T_SCALE_ARM = thing("thing.scale-arm", "SCALE arm", [SEC_3_3], ThingKind.MOVING_STRUCTURE, part_of=[T_SCALE], term=NS)
T_SCALE_PLATE = thing("thing.scale-plate", "SCALE PLATE", [SEC_3_3], ThingKind.MOVING_STRUCTURE, copies=C(2), part_of=[T_SCALE], term=NS)
T_TOWER = thing("thing.tower", "TOWER", [SEC_3_3], ThingKind.FIXED_STRUCTURE, part_of=[T_SCALE], term="TOWER")
T_OUTRIGGER = thing("thing.outriggers", "OUTRIGGERS", [SEC_3_3], ThingKind.FIXED_STRUCTURE, part_of=[T_SCALE], term="OUTRIGGERS")
T_BRICKS = thing("thing.bricks", "BRICKS", [SEC_3_3], ThingKind.MARKING, part_of=[T_SCALE], term="BRICKS")
T_RUNG = thing("thing.rung", "RUNG", [SEC_3_3], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_SCALE], term="RUNG")
T_PLATFORM = thing("thing.platform", "PLATFORM", [SEC_3_3], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_SCALE], term="PLATFORM")
# READING: Figure 3-4 explicitly notes cable protectors are NOT part of the SCALE.
T_CABLE_PROT = thing("thing.cable-protector", "Cable protector", [SEC_3_3], ThingKind.FIXED_STRUCTURE, part_of=[T_FIELD], term=NS)

D_BRICKS_H = dim("dim.bricks-height", "BRICKS height above PLATFORM", [SEC_3_3], T_BRICKS, Measure.HEIGHT, band(L(12)))
D_SP_W = dim("dim.scale-plate-width", "SCALE PLATE width", [SEC_3_3], T_SCALE_PLATE, Measure.WIDTH, band(L(3, "ft")))
D_SP_D = dim("dim.scale-plate-depth", "SCALE PLATE depth", [SEC_3_3], T_SCALE_PLATE, Measure.DEPTH, band(L(4, "ft")))
D_RUNG_LEN = dim("dim.rung-length", "RUNG length", [SEC_3_3], T_RUNG, Measure.LENGTH, band(L(13)))
D_RUNG_H = dim("dim.rung-height", "RUNG top height above carpet", [SEC_3_3], T_RUNG, Measure.TOP_ABOVE, band(L(7, "ft")), reference=T_CARPET)
D_TOWER_W = dim("dim.tower-width", "TOWER width", [SEC_3_3], T_TOWER, Measure.WIDTH, band(L(17)))
D_PLAT_W = dim("dim.platform-width", "PLATFORM top width", [SEC_3_3], T_PLATFORM, Measure.WIDTH, band(L(104)))
D_PLAT_D = dim("dim.platform-depth", "PLATFORM top depth", [SEC_3_3], T_PLATFORM, Measure.DEPTH, band(L(Fraction(165, 4))))
D_PLAT_H = dim("dim.platform-height", "PLATFORM height", [SEC_3_3], T_PLATFORM, Measure.HEIGHT, band(L(Fraction(7, 2))))
D_CABLE_W = dim("dim.cable-protector-width", "Cable protector width", [SEC_3_3], T_CABLE_PROT, Measure.WIDTH, band(L(3)))
D_CABLE_H = dim("dim.cable-protector-height", "Cable protector height", [SEC_3_3], T_CABLE_PROT, Measure.HEIGHT, band(L(Fraction(7, 8))))

# SWITCH and its parts
T_SWITCH = thing("thing.switch", "SWITCH", [SEC_3_4], ThingKind.MOVING_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_ARCADE], term="SWITCH")
T_SWITCH_PLATE = thing("thing.switch-plate", "SWITCH PLATE", [SEC_3_4], ThingKind.MOVING_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=[T_SWITCH], term=NS)
T_FENCE = thing("thing.fence", "FENCE", [SEC_3_4], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_SWITCH], term="FENCE")
T_VISION_TARGET = thing("thing.vision-target", "Vision Target", [SEC_3_9], ThingKind.SENSING_TARGET, belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=[T_FENCE], term=NS)

# Grouping of all PLATES (SCALE PLATES and SWITCH PLATES)
T_PLATES = thing("thing.plate", "PLATE", [SEC_3_3, SEC_3_4], ThingKind.GROUPING, members=[T_SCALE_PLATE, T_SWITCH_PLATE], term="PLATE")

D_SWP_W = dim("dim.switch-plate-width", "SWITCH PLATE width", [SEC_3_4], T_SWITCH_PLATE, Measure.WIDTH, band(L(3, "ft")))
D_SWP_D = dim("dim.switch-plate-depth", "SWITCH PLATE depth", [SEC_3_4], T_SWITCH_PLATE, Measure.DEPTH, band(L(4, "ft")))
D_FENCE_W = dim("dim.fence-width", "FENCE width", [SEC_3_4], T_FENCE, Measure.WIDTH, band(L(Fraction(307, 2))))
D_FENCE_D = dim("dim.fence-depth", "FENCE depth", [SEC_3_4], T_FENCE, Measure.DEPTH, band(L(56)))
D_FENCE_H = dim("dim.fence-height", "FENCE height", [SEC_3_4], T_FENCE, Measure.HEIGHT, band(L(Fraction(75, 4))))
D_VT_H = dim("dim.vision-target-height", "Vision target strip height", [SEC_3_9], T_VISION_TARGET, Measure.HEIGHT, band(L(16)))

# ALLIANCE WALL, PLAYER STATION, EXCHANGE, VAULT, PORTAL wall
T_ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", [SEC_3_6, FE_03], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_FIELD], term="ALLIANCE WALL")
# READING: C09 says "in the PLAYER STATION to which the Team is assigned", so each TEAM owns 1 PLAYER STATION.
T_PLAYER_STATION = thing("thing.player-station", "PLAYER STATION", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_ALLIANCE_WALL], term="PLAYER STATION")
T_PS_SHELF = thing("thing.player-station-shelf", "PLAYER STATION shelf", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PLAYER_STATION], term=NS)
T_HOOK_LOOP = thing("thing.hook-and-loop", "PLAYER STATION hook-and-loop tape", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PS_SHELF], term=NS)
T_OUTLET = thing("thing.power-outlet", "PLAYER STATION 120VAC power outlet", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PLAYER_STATION], term=NS)
T_ETHERNET = thing("thing.ethernet-cable", "PLAYER STATION Ethernet cable", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PLAYER_STATION], term=NS)
T_ESTOP = thing("thing.estop", "Emergency Stop (E-Stop) button", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PLAYER_STATION], term=NS)

T_EXCHANGE = thing("thing.exchange", "EXCHANGE", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_ALLIANCE_WALL], term="EXCHANGE")
T_EXCHANGE_LOWER = thing("thing.exchange-lower", "EXCHANGE lower opening", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_EXCHANGE], term=NS)
T_RETURN = thing("thing.return", "RETURN", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_EXCHANGE], term="RETURN")
T_VAULT = thing("thing.vault", "VAULT", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_ARCADE], term="VAULT")
T_VAULT_FORCE = thing("thing.vault-force", "VAULT FORCE column", [SEC_3_6, SEC_4_3], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_VAULT], term=NS)
T_VAULT_BOOST = thing("thing.vault-boost", "VAULT BOOST column", [SEC_3_6, SEC_4_3], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_VAULT], term=NS)
T_VAULT_LEVITATE = thing("thing.vault-levitate", "VAULT LEVITATE column", [SEC_3_6, SEC_4_3], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_VAULT], term=NS)
T_SWITCH_EST = thing("thing.switch-est", "SWITCH OWNERSHIP established", [SEC_4_2, TBL_4_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_SWITCH], term=NS)
T_SWITCH_SEC = thing("thing.switch-sec", "SWITCH OWNERSHIP per second", [SEC_4_2, TBL_4_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_SWITCH], term=NS)
T_SCALE_EST = thing("thing.scale-est", "SCALE OWNERSHIP established", [SEC_4_2, TBL_4_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.SHARED, part_of=[T_SCALE], term=NS)
T_SCALE_SEC = thing("thing.scale-sec", "SCALE OWNERSHIP per second", [SEC_4_2, TBL_4_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.SHARED, part_of=[T_SCALE], term=NS)
T_PORTAL_WALL = thing("thing.portal-wall", "PORTAL wall", [SEC_3_7], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(2), part_of=[T_FIELD], term=NS)

D_SHELF_W = dim("dim.shelf-width", "PLAYER STATION shelf width", [SEC_3_6], T_PS_SHELF, Measure.WIDTH, band(L(69)))
D_SHELF_D = dim("dim.shelf-depth", "PLAYER STATION shelf depth", [SEC_3_6], T_PS_SHELF, Measure.DEPTH, band(L(12)))
D_EXCH_H = dim("dim.exchange-height", "EXCHANGE wall height", [SEC_3_6], T_EXCHANGE, Measure.HEIGHT, band(L(Fraction(311, 4))))
D_EXCH_W = dim("dim.exchange-width", "EXCHANGE wall width", [SEC_3_6], T_EXCHANGE, Measure.WIDTH, band(L(4, "ft")))
D_EXCH_LO_H = dim("dim.exchange-lower-height", "EXCHANGE lower opening height", [SEC_3_6], T_EXCHANGE_LOWER, Measure.HEIGHT, band(L(Fraction(65, 4))))
D_EXCH_LO_W = dim("dim.exchange-lower-width", "EXCHANGE lower opening width", [SEC_3_6], T_EXCHANGE_LOWER, Measure.WIDTH, band(L(21)))
D_RET_W = dim("dim.return-width", "RETURN opening width", [SEC_3_6], T_RETURN, Measure.WIDTH, band(L(14)))
D_RET_H = dim("dim.return-height", "RETURN opening height", [SEC_3_6], T_RETURN, Measure.HEIGHT, band(L(14)))
D_RET_BOT = dim("dim.return-bottom", "RETURN opening height above carpet", [SEC_3_6], T_RETURN, Measure.BOTTOM_ABOVE, band(L(20)), reference=T_CARPET)

# Zones (Section 3.1)
Z_FIELD = zone("zone.field", "FIELD", [SEC_3_2], belongs=Belonging.SHARED, term="FIELD")
Z_OUTSIDE_FIELD = zone("zone.outside-field", "Outside the FIELD", [RULES["S05"]], belongs=Belonging.SHARED, term=NS)
Z_ALLIANCE_STATION = zone("zone.alliance-station", "ALLIANCE STATION", [SEC_3_1, FE_4], top=L(10, "ft"), tape=Tape.INCLUDED, term="ALLIANCE STATION")
Z_AUTO_LINE = zone("zone.auto-line", "AUTO LINE", [SEC_3_1, FE_4], form=ZoneForm.PLANE, tape=Tape.INCLUDED, term="AUTO LINE")
Z_EXCHANGE_ZONE = zone("zone.exchange-zone", "EXCHANGE ZONE", [SEC_3_1, FE_4], tape=Tape.INCLUDED, term="EXCHANGE ZONE")
Z_NULL_TERRITORY = zone("zone.null-territory", "NULL TERRITORY", [SEC_3_1, FE_4], tape=Tape.INCLUDED, term="NULL TERRITORY")
Z_PLATFORM_ZONE = zone("zone.platform-zone", "PLATFORM ZONE", [SEC_3_1, FE_4], tape=Tape.INCLUDED, term="PLATFORM ZONE")
Z_PORTAL = zone("zone.portal", "PORTAL", [SEC_3_1, FE_4], copies=C(2), tape=Tape.INCLUDED, term="PORTAL")
Z_POWER_CUBE_ZONE = zone("zone.power-cube-zone", "POWER CUBE ZONE", [SEC_3_1, FE_4], tape=Tape.INCLUDED, term="POWER CUBE ZONE")
Z_STARTING_LINE = zone("zone.starting-line", "STARTING LINE", [SEC_3_1, FE_4], form=ZoneForm.PLANE, tape=Tape.INCLUDED, term="STARTING LINE")
Z_EXCHANGE_TUNNEL = zone("zone.exchange-tunnel", "EXCHANGE tunnel", [SEC_3_6, RULES["S06"]], term=NS)
Z_RETURN_CHUTE = zone("zone.return-chute", "RETURN chute", [SEC_3_6, RULES["S06"]], term=NS)
Z_PORTAL_CHUTE = zone("zone.portal-chute", "PORTAL chute", [SEC_3_7, RULES["S06"]], copies=C(2), term=NS)
Z_TECH_AREA = zone("zone.technician-area", "TECHNICIAN designated area", [RULES["G03"]], term=NS)
Z_ALLIANCE_HALF = zone("zone.alliance-half", "Alliance side of the FIELD", [RULES["A04"]], term=NS)

D_AS_W = dim("dim.alliance-station-width", "ALLIANCE STATION width", [SEC_3_1], Z_ALLIANCE_STATION, Measure.WIDTH, band(L(22, "ft")))
D_AS_D = dim("dim.alliance-station-depth", "ALLIANCE STATION depth", [SEC_3_1], Z_ALLIANCE_STATION, Measure.DEPTH, band(L(10, "ft")))
D_EZ_W = dim("dim.exchange-zone-width", "EXCHANGE ZONE width", [SEC_3_1], Z_EXCHANGE_ZONE, Measure.WIDTH, band(L(4, "ft")))
D_EZ_D = dim("dim.exchange-zone-depth", "EXCHANGE ZONE depth", [SEC_3_1], Z_EXCHANGE_ZONE, Measure.DEPTH, band(L(3, "ft")))
D_NT_W = dim("dim.null-territory-width", "NULL TERRITORY width", [SEC_3_1], Z_NULL_TERRITORY, Measure.WIDTH, band(L(Fraction(381, 4))))
D_NT_D = dim("dim.null-territory-depth", "NULL TERRITORY depth", [SEC_3_1], Z_NULL_TERRITORY, Measure.DEPTH, band(L(6, "ft")))
D_PZ_W = dim("dim.platform-zone-width", "PLATFORM ZONE width", [SEC_3_1], Z_PLATFORM_ZONE, Measure.WIDTH, band(L(Fraction(267, 2))))
D_PZ_D = dim("dim.platform-zone-depth", "PLATFORM ZONE depth", [SEC_3_1], Z_PLATFORM_ZONE, Measure.DEPTH, band(L(Fraction(479, 4))))
D_PORTAL_W = dim("dim.portal-width", "PORTAL width", [SEC_3_1], Z_PORTAL, Measure.WIDTH, band(L(4, "ft")))
D_PORTAL_D = dim("dim.portal-depth", "PORTAL depth", [SEC_3_1], Z_PORTAL, Measure.DEPTH, band(L(155)))
D_PCZ_W = dim("dim.power-cube-zone-width", "POWER CUBE ZONE width", [SEC_3_1], Z_POWER_CUBE_ZONE, Measure.WIDTH, band(L(45)))
D_PCZ_D = dim("dim.power-cube-zone-depth", "POWER CUBE ZONE depth", [SEC_3_1], Z_POWER_CUBE_ZONE, Measure.DEPTH, band(L(42)))

# Game Piece: POWER CUBE (60 total: 4*7 in portals + 2*6 by switches + 2*10 in power cube piles)
PC_CUBE = Piece(id="piece.power-cube", label="POWER CUBE", sources=(SEC_3_8,), term="POWER CUBE",
                shape=Shape.CUBE, firmness=Firmness.RIGID, belongs=Belonging.SHARED)
D_CUBE_W = dim("dim.power-cube-width", "POWER CUBE width", [SEC_3_8], PC_CUBE, Measure.WIDTH, band(L(13)))
D_CUBE_D = dim("dim.power-cube-depth", "POWER CUBE depth", [SEC_3_8], PC_CUBE, Measure.DEPTH, band(L(13)))
D_CUBE_H = dim("dim.power-cube-height", "POWER CUBE height", [SEC_3_8], PC_CUBE, Measure.HEIGHT, band(L(11)))
D_CUBE_M = dim("dim.power-cube-mass", "POWER CUBE mass", [SEC_3_8], PC_CUBE, Measure.MASS, band(M(Fraction(13, 4))))

SUP_CUBE_TOTAL = Supply(id="supply.power-cube-total", label="Total POWER CUBES on FIELD", sources=(SEC_4,),
                        piece=PC_CUBE, at=T_FIELD, whose=Belonging.SHARED, least=C(60), most=C(60), chosen=Choice.FIXED, share_of=())
SUP_CUBE_PORTAL = Supply(id="supply.power-cube-portal", label="POWER CUBES staged in each ALLIANCE's 2 PORTALS", sources=(SEC_4,),
                         piece=PC_CUBE, at=own(Z_PORTAL), whose=Belonging.EACH_ALLIANCE, least=C(11), most=C(14),
                         chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_CUBE_TOTAL,))
SUP_CUBE_SWITCH = Supply(id="supply.power-cube-switch", label="POWER CUBES staged next to each SWITCH", sources=(SEC_4,),
                         piece=PC_CUBE, at=own(T_SWITCH), whose=Belonging.EACH_ALLIANCE, least=C(6), most=C(6),
                         chosen=Choice.FIXED, share_of=(SUP_CUBE_TOTAL,))
SUP_CUBE_PILE = Supply(id="supply.power-cube-pile", label="POWER CUBES staged in each POWER CUBE PILE", sources=(SEC_4,),
                       piece=PC_CUBE, at=own(Z_POWER_CUBE_ZONE), whose=Belonging.EACH_ALLIANCE, least=C(10), most=C(10),
                       chosen=Choice.FIXED, share_of=(SUP_CUBE_TOTAL,))

# People (Section 4.5, Table 4-4)
T_COACH = thing("thing.coach", "COACH", [TBL_4_4], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term="COACH")
T_DRIVER = thing("thing.driver", "DRIVER", [TBL_4_4], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term="DRIVER")
T_HUMAN = thing("thing.human-player", "HUMAN PLAYER", [TBL_4_4], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term="HUMAN PLAYER")
T_TECH = thing("thing.technician", "TECHNICIAN", [TBL_4_4], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term="TECHNICIAN")
T_DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", [SEC_4_5, TBL_4_4], ThingKind.GROUPING, belongs=Belonging.EACH_TEAM, members=[T_COACH, T_DRIVER, T_HUMAN, T_TECH], term="DRIVE TEAM")
T_DRIVERS_HPS = thing("thing.drivers-and-hps", "DRIVERS and HUMAN PLAYERS", [TBL_4_4], ThingKind.GROUPING, belongs=Belonging.EACH_TEAM, members=[T_DRIVER, T_HUMAN], term=NS)
T_DRIVERS_COACHES = thing("thing.drivers-and-coaches", "DRIVERS and COACHES", [RULES["G03"]], ThingKind.GROUPING, belongs=Belonging.EACH_TEAM, members=[T_DRIVER, T_COACH], term=NS)
T_ALLIANCE_PEOPLE = thing("thing.alliance-drive-teams", "ALLIANCE DRIVE TEAM members", [SEC_4_5], ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE, members=[T_COACH, T_DRIVER, T_HUMAN, T_TECH], term=NS)
T_PIT_CREW = thing("thing.pit-crew", "Pit Crew member", [RULES["T10"]], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term=NS)

# Robot & Core Parts (with PartRoles for `check` needed)
T_ROBOT = thing("thing.robot", "ROBOT", [RULES["I01"]], ThingKind.ROBOT, belongs=Belonging.EACH_ROBOT, term="ROBOT")
SUP_CUBE_PRELOAD = Supply(id="supply.power-cube-preload", label="POWER CUBE preloaded on each ROBOT", sources=(SEC_4, RULES["G01"]),
                          piece=PC_CUBE, at=own(T_ROBOT), whose=Belonging.EACH_ROBOT, least=C(0), most=C(1),
                          chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_CUBE_TOTAL,))
R_EXCHANGE_IN = Route(id="route.exchange-in", label="Deliver POWER CUBE through EXCHANGE lower opening",
                      sources=(SEC_3_6, RULES["G21"]), pieces=(PC_CUBE,), from_place=Z_FIELD,
                      to_place=own(Z_ALLIANCE_STATION), through=(own(T_EXCHANGE_LOWER),),
                      moved_by=T_ROBOT, during=(WMATCH,), takes=NS)
R_RETURN_OUT = Route(id="route.return-out", label="Return POWER CUBE through RETURN opening",
                     sources=(SEC_3_6, RULES["H13"]), pieces=(PC_CUBE,), from_place=own(Z_ALLIANCE_STATION),
                     to_place=Z_FIELD, through=(own(T_RETURN),),
                     moved_by=T_DRIVERS_HPS, during=(P_TELEOP,), takes=NS)
R_PORTAL_OUT = Route(id="route.portal-out", label="Deliver POWER CUBE through PORTAL wall opening",
                     sources=(SEC_3_7, RULES["H13"]), pieces=(PC_CUBE,), from_place=own(Z_PORTAL),
                     to_place=Z_FIELD, through=(own(T_PORTAL_WALL),),
                     moved_by=T_DRIVERS_HPS, during=(P_TELEOP,), takes=NS)
T_FRAME_PERIM = thing("thing.frame-perimeter", "FRAME PERIMETER", [RULES["R01"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], roles=[PartRole.PERIMETER], term="FRAME PERIMETER")
T_BUMPERS = thing("thing.bumpers", "BUMPERS", [RULES["R23"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], roles=[PartRole.BUMPERS], term="BUMPER")
T_BATTERY = thing("thing.battery", "ROBOT battery", [RULES["R38"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], roles=[PartRole.BATTERY], term=NS)
T_BATT_CONN = thing("thing.battery-connector", "Anderson SB battery connector", [RULES["R05"], RULES["R46"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BATTERY], roles=[PartRole.BATTERY_CONNECTOR], term=NS)
T_OP_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", [RULES["R98"]], ThingKind.TEAM_EQUIPMENT, belongs=Belonging.EACH_TEAM, roles=[PartRole.OPERATOR_CONSOLE], term="OPERATOR CONSOLE")

T_ROBOT_NO_BUMPERS = thing("thing.robot-excluding-bumpers", "ROBOT (excluding BUMPERS)", [RULES["R01"], RULES["R03"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], leaves_out=[T_BUMPERS], term=NS)
T_MINOR_PROTRUSION = thing("thing.minor-protrusion", "Minor protrusion", [RULES["R01"], RULES["R02"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_COMPONENT = thing("thing.component", "COMPONENT", [SEC_8_1], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term="COMPONENT")
T_MECHANISM = thing("thing.mechanism", "MECHANISM", [SEC_8_1], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term="MECHANISM")
Z_BUMPER_ZONE = zone("zone.bumper-zone", "BUMPER ZONE", [RULES["R24"]], belongs=Belonging.EACH_ROBOT, top=L(Fraction(15, 2)), term="BUMPER ZONE")

# Electrical/Pneumatic holders (Pass 5: created before Pass 7 tables)
T_PDP = thing("thing.pdp", "Power Distribution Panel (PDP)", [RULES["R46"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term="PDP")
T_BREAKER_CH = thing("thing.pdp-breaker", "PDP branch circuit breaker", [RULES["R58"], TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_PDP], term=NS)
T_MOTOR_CTRL = thing("thing.motor-controller", "Motor Controller", [RULES["R35"], TBL_8_2, TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH], term=NS)
T_RELAY_MOD = thing("thing.relay-module", "Relay Module", [RULES["R35"], TBL_8_2, TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH], term=NS)
T_PCM = thing("thing.pcm", "Pneumatics Control Module (PCM)", [RULES["R35"], TBL_8_2, TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH], term="PCM")
T_PCM_CH = thing("thing.pcm-channel", "PCM solenoid channel", [TBL_8_2], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_PCM], term=NS)
T_VRM = thing("thing.vrm", "Voltage Regulator Module (VRM)", [RULES["R53"], TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH], term="VRM")
T_ROBORIO = thing("thing.roborio", "roboRIO", [RULES["R63"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_RADIO = thing("thing.radio", "Wireless Bridge (Radio)", [RULES["R64"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_RSL = thing("thing.rsl", "Robot Signal Light (RSL)", [RULES["R71"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term="RSL")
T_MAIN_BREAKER = thing("thing.main-breaker", "120A main circuit breaker", [RULES["R46"], RULES["R49"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_CUSTOM_CIRCUIT = thing("thing.custom-circuit", "CUSTOM CIRCUIT", [RULES["R51"], TBL_8_2, TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH, T_MOTOR_CTRL, T_RELAY_MOD, T_PCM_CH], term="CUSTOM CIRCUIT")
T_ACTUATOR = thing("thing.actuator", "Motor or actuator", [RULES["R33"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_PNEUM = thing("thing.pneumatic-item", "Pneumatic component", [RULES["R80"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)

# NotStated facts for 2018 robot envelope (searched whole manual: R01-R05, G05)
NS_START_PERIM = NotStated(
    id="ns.starting-perimeter", label="No starting perimeter length limit stated",
    role=PartRole.PERIMETER, measure=Measure.PERIMETER, stage=MSTART,
    reason="R03 bounds the starting footprint to a 33 in. by 28 in. volume (excluding bumpers) rather than a perimeter length; searched Sections 7 and 8.",
)
NS_PLAY_HEIGHT = NotStated(
    id="ns.height-in-play", label="No height limit in play stated",
    role=PartRole.ROBOT, measure=Measure.HEIGHT, stage=WMATCH,
    reason="R03 bounds starting height to 55 in., and G05/R04 bound extension beyond the frame perimeter to 16 in., with no height limit during play (G05 box advises cognizance of venue height); searched Sections 7 and 8.",
)

# =====================================================================================================================
# PASS 6: States, Stores, Awards, and Caps
# =====================================================================================================================
# 1. Power Up Vault Cubes & Power Up Activations (Section 4.3, Table 4-2)
ACH_VAULT_FORCE_CUBE = ach(
    "ach.vault-force-cube", "POWER CUBE placed in FORCE VAULT column", [SEC_4_3, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(PC_CUBE, own(T_VAULT_FORCE)), when=(P_TELEOP,)),
    term=NS,
)
ACH_VAULT_BOOST_CUBE = ach(
    "ach.vault-boost-cube", "POWER CUBE placed in BOOST VAULT column", [SEC_4_3, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(PC_CUBE, own(T_VAULT_BOOST)), when=(P_TELEOP,)),
    term=NS,
)
ACH_VAULT_LEV_CUBE = ach(
    "ach.vault-levitate-cube", "POWER CUBE placed in LEVITATE VAULT column", [SEC_4_3, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(PC_CUBE, own(T_VAULT_LEVITATE)), when=(P_TELEOP,)),
    term=NS,
)

# Power Up active states (each playable once per match during TELEOP; FORCE & BOOST last 10 s)
ACH_FORCE_1 = ach(
    "ach.force-1", "FORCE Level 1 active (SWITCH)", [SEC_4_3, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=FSYS, involves=(own(T_VAULT), own(T_SWITCH)), when=(P_TELEOP,)),
    term=NS,
)
ACH_FORCE_2 = ach(
    "ach.force-2", "FORCE Level 2 active (SCALE)", [SEC_4_3, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=FSYS, involves=(own(T_VAULT), T_SCALE), when=(P_TELEOP,)),
    term=NS,
)
ACH_FORCE_3 = ach(
    "ach.force-3", "FORCE Level 3 active (SWITCH and SCALE)", [SEC_4_3, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=FSYS, involves=(own(T_VAULT), own(T_SWITCH), T_SCALE), when=(P_TELEOP,)),
    term=NS,
)
ACH_BOOST_1 = ach(
    "ach.boost-1", "BOOST Level 1 active (SWITCH)", [SEC_4_3, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=FSYS, involves=(own(T_VAULT), own(T_SWITCH)), when=(P_TELEOP,)),
    term=NS,
)
ACH_BOOST_2 = ach(
    "ach.boost-2", "BOOST Level 2 active (SCALE)", [SEC_4_3, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=FSYS, involves=(own(T_VAULT), T_SCALE), when=(P_TELEOP,)),
    term=NS,
)
ACH_BOOST_3 = ach(
    "ach.boost-3", "BOOST Level 3 active (SWITCH and SCALE)", [SEC_4_3, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=FSYS, involves=(own(T_VAULT), own(T_SWITCH), T_SCALE), when=(P_TELEOP,)),
    term=NS,
)
ACH_BOOST_SWITCH = ach(
    "ach.boost-switch", "BOOST active on SWITCH", [SEC_4_3, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=FSYS, when=(P_TELEOP,),
             conditions=(AnyOf(cases=(in_state(ACH_BOOST_1, True), in_state(ACH_BOOST_3, True))),)),
    term=NS,
)
ACH_BOOST_SCALE = ach(
    "ach.boost-scale", "BOOST active on SCALE", [SEC_4_3, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=FSYS, when=(P_TELEOP,),
             conditions=(AnyOf(cases=(in_state(ACH_BOOST_2, True), in_state(ACH_BOOST_3, True))),)),
    term=NS,
)
ACH_LEVITATE = ach(
    "ach.levitate", "LEVITATE POWER UP played", [SEC_4_3, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(own(T_VAULT),), when=(P_TELEOP,)),
    term="LEVITATE",
)

D_FORCE_1_DUR = dim("dim.force-1-duration", "FORCE Level 1 duration", [TBL_4_2], ACH_FORCE_1, Measure.DURATION, band(D(10)))
D_FORCE_2_DUR = dim("dim.force-2-duration", "FORCE Level 2 duration", [TBL_4_2], ACH_FORCE_2, Measure.DURATION, band(D(10)))
D_FORCE_3_DUR = dim("dim.force-3-duration", "FORCE Level 3 duration", [TBL_4_2], ACH_FORCE_3, Measure.DURATION, band(D(10)))
D_BOOST_1_DUR = dim("dim.boost-1-duration", "BOOST Level 1 duration", [TBL_4_2], ACH_BOOST_1, Measure.DURATION, band(D(10)))
D_BOOST_2_DUR = dim("dim.boost-2-duration", "BOOST Level 2 duration", [TBL_4_2], ACH_BOOST_2, Measure.DURATION, band(D(10)))
D_BOOST_3_DUR = dim("dim.boost-3-duration", "BOOST Level 3 duration", [TBL_4_2], ACH_BOOST_3, Measure.DURATION, band(D(10)))

# Three VAULT column Stores (up to 3 POWER CUBES each)
STORE_FORCE = Store(
    id="store.vault-force", label="VAULT FORCE column", sources=(SEC_3_6, SEC_4_3, TBL_4_2),
    holder=Actor.ALLIANCE, fills=(ACH_VAULT_FORCE_CUBE,), most=C(3),
    used_by=(Use(achievement=ACH_FORCE_1, count=C(1)), Use(achievement=ACH_FORCE_2, count=C(2)), Use(achievement=ACH_FORCE_3, count=C(3))),
)
STORE_BOOST = Store(
    id="store.vault-boost", label="VAULT BOOST column", sources=(SEC_3_6, SEC_4_3, TBL_4_2),
    holder=Actor.ALLIANCE, fills=(ACH_VAULT_BOOST_CUBE,), most=C(3),
    used_by=(Use(achievement=ACH_BOOST_1, count=C(1)), Use(achievement=ACH_BOOST_2, count=C(2)), Use(achievement=ACH_BOOST_3, count=C(3))),
)
STORE_LEVITATE = Store(
    id="store.vault-levitate", label="VAULT LEVITATE column", sources=(SEC_3_6, SEC_4_3, TBL_4_2),
    holder=Actor.ALLIANCE, fills=(ACH_VAULT_LEV_CUBE,), most=C(3),
    used_by=(Use(achievement=ACH_LEVITATE, count=C(3)),),
)

# 2. Scoring states & events (Table 4-1, Section 4.2)
ACH_AUTO_RUN = ach(
    "ach.auto-run", "AUTO-RUN", [SEC_4_2, TBL_4_1], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, ever_in=(P_AUTO,),
             conditions=(in_zone(T_BUMPERS, [own(Z_AUTO_LINE)], ZoneTest.PARTLY_IN),)),
    term="AUTO-RUN",
)

# SWITCH and SCALE OWNERSHIP states & per-second / establishment events
# READING: Table 4-1 gives "2 + 2/sec" in AUTO and "1 + 1/sec" in TELEOP (doubled while BOOST active).
# Modeled as establishment event + per-second event (split by BOOST state in TELEOP per `patterns boost`).
ACH_SWITCH_OWNED_AUTO_END = ach(
    "ach.switch-owned-auto-end", "OWNERSHIP of SWITCH at T=0 of AUTO", [SEC_4_2, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=STATE, judged_by=FSYS, involves=(own(T_SWITCH),), decided_at=I(15)),
    term=NS,
)
ACH_SWITCH_EST_NORMAL = ach(
    "ach.switch-ownership-est", "SWITCH OWNERSHIP established (unboosted)", [SEC_4_2, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(own(T_SWITCH_EST),),
             conditions=(InState(robot=ACT, state=ACH_BOOST_SWITCH, holds=False),)),
    term=NS,
)
ACH_SWITCH_EST_BOOST = ach(
    "ach.switch-ownership-est-boost", "SWITCH OWNERSHIP established (BOOST active)", [SEC_4_2, SEC_4_3, TBL_4_1, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(own(T_SWITCH_EST),), when=(P_TELEOP,),
             conditions=(InState(robot=ACT, state=ACH_BOOST_SWITCH, holds=True),)),
    term=NS,
)
ACH_SWITCH_SEC_NORMAL = ach(
    "ach.switch-ownership-sec", "SWITCH OWNERSHIP per second (unboosted)", [SEC_4_2, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(own(T_SWITCH_SEC),),
             conditions=(InState(robot=ACT, state=ACH_BOOST_SWITCH, holds=False),)),
    term=NS,
)
ACH_SWITCH_SEC_BOOST = ach(
    "ach.switch-ownership-sec-boost", "SWITCH OWNERSHIP per second (BOOST active)", [SEC_4_2, SEC_4_3, TBL_4_1, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(own(T_SWITCH_SEC),), when=(P_TELEOP,),
             conditions=(InState(robot=ACT, state=ACH_BOOST_SWITCH, holds=True),)),
    term=NS,
)

ACH_SCALE_EST_NORMAL = ach(
    "ach.scale-ownership-est", "SCALE OWNERSHIP established (unboosted)", [SEC_4_2, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(T_SCALE_EST,),
             conditions=(InState(robot=ACT, state=ACH_BOOST_SCALE, holds=False),)),
    term=NS,
)
ACH_SCALE_EST_BOOST = ach(
    "ach.scale-ownership-est-boost", "SCALE OWNERSHIP established (BOOST active)", [SEC_4_2, SEC_4_3, TBL_4_1, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(T_SCALE_EST,), when=(P_TELEOP,),
             conditions=(InState(robot=ACT, state=ACH_BOOST_SCALE, holds=True),)),
    term=NS,
)
ACH_SCALE_SEC_NORMAL = ach(
    "ach.scale-ownership-sec", "SCALE OWNERSHIP per second (unboosted)", [SEC_4_2, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(T_SCALE_SEC,),
             conditions=(InState(robot=ACT, state=ACH_BOOST_SCALE, holds=False),)),
    term=NS,
)
ACH_SCALE_SEC_BOOST = ach(
    "ach.scale-ownership-sec-boost", "SCALE OWNERSHIP per second (BOOST active)", [SEC_4_2, SEC_4_3, TBL_4_1, TBL_4_2], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(T_SCALE_SEC,), when=(P_TELEOP,),
             conditions=(InState(robot=ACT, state=ACH_BOOST_SCALE, holds=True),)),
    term=NS,
)

# CLIMBING & PARKING (Table 4-1, p. 40)
ACH_CLIMB = ach(
    "ach.climbing", "CLIMBING", [SEC_4_2, TBL_4_1], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF,
             conditions=(
                 touches(T_ROBOT, [T_SCALE], support=Support.ALL),
                 touches(T_ROBOT, [own(T_PLATFORM)], touching=False),
                 in_zone(T_ROBOT, [opp(Z_PLATFORM_ZONE)], ZoneTest.NOT_IN),
             )),
    term="CLIMBING",
)
ACH_PARK = ach(
    "ach.parking", "PARKING", [SEC_4_2, TBL_4_1], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF,
             conditions=(
                 touches(T_ROBOT, [T_SCALE], support=Support.ALL),
                 in_zone(T_ROBOT, [opp(Z_PLATFORM_ZONE)], ZoneTest.NOT_IN),
                 in_state(ACH_CLIMB, False),
             )),
    term="PARKING",
)

# Awards (Table 4-1)
AW_AUTO_RUN = awd(
    "award.auto-run", "AUTO-RUN", [TBL_4_1], ACH_AUTO_RUN, P(5),
    during=(P_AUTO,), assessed=CheckedAt(at=I(15), reached_by=NA, any_moment=True), credit_event=CreditEvent.REACHED, term="AUTO-RUN",
)
AW_SW_EST_AUTO = awd(
    "award.switch-est-auto", "SWITCH OWNERSHIP established (AUTO)", [TBL_4_1], ACH_SWITCH_EST_NORMAL, P(2),
    during=(P_AUTO,), assessed=CountedUntil(until=I(15)), credit_event=CreditEvent.SENSED, term=NS,
)
AW_SW_SEC_AUTO = awd(
    "award.switch-sec-auto", "SWITCH OWNERSHIP per second (AUTO)", [TBL_4_1], ACH_SWITCH_SEC_NORMAL, P(2),
    during=(P_AUTO,), assessed=CountedUntil(until=I(15)), credit_event=CreditEvent.SENSED, term="ALLIANCE’S SWITCH",
)
AW_SW_EST_TELEOP = awd(
    "award.switch-est-teleop", "SWITCH OWNERSHIP established (TELEOP)", [TBL_4_1], ACH_SWITCH_EST_NORMAL, P(1),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term=NS,
)
AW_SW_SEC_TELEOP = awd(
    "award.switch-sec-teleop", "SWITCH OWNERSHIP per second (TELEOP)", [TBL_4_1], ACH_SWITCH_SEC_NORMAL, P(1),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term="ALLIANCE’S SWITCH",
)
AW_SW_EST_BOOST = awd(
    "award.switch-est-boost", "SWITCH OWNERSHIP established (BOOST)", [TBL_4_1, TBL_4_2], ACH_SWITCH_EST_BOOST, P(2),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term=NS,
)
AW_SW_SEC_BOOST = awd(
    "award.switch-sec-boost", "SWITCH OWNERSHIP per second (BOOST)", [TBL_4_1, TBL_4_2], ACH_SWITCH_SEC_BOOST, P(2),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term=NS,
)
AW_SC_EST_AUTO = awd(
    "award.scale-est-auto", "SCALE OWNERSHIP established (AUTO)", [TBL_4_1], ACH_SCALE_EST_NORMAL, P(2),
    during=(P_AUTO,), assessed=CountedUntil(until=I(15)), credit_event=CreditEvent.SENSED, term=NS,
)
AW_SC_SEC_AUTO = awd(
    "award.scale-sec-auto", "SCALE OWNERSHIP per second (AUTO)", [TBL_4_1], ACH_SCALE_SEC_NORMAL, P(2),
    during=(P_AUTO,), assessed=CountedUntil(until=I(15)), credit_event=CreditEvent.SENSED, term="SCALE",
)
AW_SC_EST_TELEOP = awd(
    "award.scale-est-teleop", "SCALE OWNERSHIP established (TELEOP)", [TBL_4_1], ACH_SCALE_EST_NORMAL, P(1),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term=NS,
)
AW_SC_SEC_TELEOP = awd(
    "award.scale-sec-teleop", "SCALE OWNERSHIP per second (TELEOP)", [TBL_4_1], ACH_SCALE_SEC_NORMAL, P(1),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term="SCALE",
)
AW_SC_EST_BOOST = awd(
    "award.scale-est-boost", "SCALE OWNERSHIP established (BOOST)", [TBL_4_1, TBL_4_2], ACH_SCALE_EST_BOOST, P(2),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term=NS,
)
AW_SC_SEC_BOOST = awd(
    "award.scale-sec-boost", "SCALE OWNERSHIP per second (BOOST)", [TBL_4_1, TBL_4_2], ACH_SCALE_SEC_BOOST, P(2),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term=NS,
)

AW_VAULT_FORCE = awd(
    "award.vault-force", "VAULT POWER CUBE (FORCE)", [TBL_4_1], ACH_VAULT_FORCE_CUBE, P(5),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term="VAULT",
)
AW_VAULT_BOOST = awd(
    "award.vault-boost", "VAULT POWER CUBE (BOOST)", [TBL_4_1], ACH_VAULT_BOOST_CUBE, P(5),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term=NS,
)
AW_VAULT_LEV = awd(
    "award.vault-levitate", "VAULT POWER CUBE (LEVITATE)", [TBL_4_1], ACH_VAULT_LEV_CUBE, P(5),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term=NS,
)

AW_PARK = awd(
    "award.parking", "PARKING", [TBL_4_1], ACH_PARK, P(5),
    during=(P_TELEOP,), assessed=CheckedAt(at=I(150), reached_by=I(150)), credit_event=CreditEvent.CHECKED, term="PARKING",
)
AW_CLIMB = awd(
    "award.climbing", "CLIMBING", [TBL_4_1], ACH_CLIMB, P(30),
    during=(P_TELEOP,), assessed=CheckedAt(at=I(150), reached_by=I(150)), credit_event=CreditEvent.CHECKED, term="CLIMBING",
)
AW_LEVITATE = awd(
    "award.levitate", "LEVITATE free climb", [SEC_4_3, TBL_4_2], ACH_LEVITATE, P(30),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.REACHED, term="LEVITATE",
)

# Caps
CAP_AUTO_RUN = Cap(
    id="cap.auto-run", label="At most 1 AUTO-RUN per ROBOT", sources=(TBL_4_1,),
    over=(AW_AUTO_RUN,), per=CapScope.EACH_ROBOT, most=C(1),
)
CAP_LEVITATE = Cap(
    id="cap.levitate-once", label="LEVITATE playable at most once per ALLIANCE", sources=(SEC_4_3,),
    over=(AW_LEVITATE,), per=CapScope.EACH_ALLIANCE, most=C(1),
)
CAP_ENDGAME_ROBOT = Cap(
    id="cap.endgame-per-robot", label="At most 1 PARKING or CLIMBING per ROBOT", sources=(TBL_4_1,),
    over=(AW_CLIMB, AW_PARK), per=CapScope.EACH_ROBOT, most=C(1),
)
# READING: Section 4.3: LEVITATE adds 1 climbing robot up to 3 total; if all 3 are parked/climbed, 1 parked upgrades to climbed.
# A count ceiling of 3 over (AW_CLIMB, AW_LEVITATE, AW_PARK) per alliance keeps the 3 most valuable (30 over 5).
CAP_ENDGAME_ALLIANCE = Cap(
    id="cap.endgame-alliance-3", label="At most 3 CLIMBING/LEVITATE/PARKING credits per ALLIANCE",
    sources=(SEC_4_3, TBL_4_2), over=(AW_CLIMB, AW_LEVITATE, AW_PARK), per=CapScope.EACH_ALLIANCE, most=C(3),
)

# Ranking Point Thresholds & Match Results (Qualification only)
ACH_THREE_AUTO_RUNS = ach(
    "ach.three-auto-runs", "Three AUTO-RUNS completed", [TBL_4_1], Actor.ALLIANCE,
    CountAtLeast(counts=(AW_AUTO_RUN,), at_least=C(3), whose=Whose.OWN),
    term=NS,
)
ACH_AUTO_QUEST = ach(
    "ach.auto-quest", "AUTO QUEST", [TBL_4_1], Actor.ALLIANCE,
    CountAtLeast(counts=(ACH_THREE_AUTO_RUNS, ACH_SWITCH_OWNED_AUTO_END), at_least=C(2), whose=Whose.OWN),
    term="AUTO QUEST",
)
ACH_FACE_THE_BOSS = ach(
    "ach.face-the-boss", "FACE THE BOSS", [TBL_4_1], Actor.ALLIANCE,
    CountAtLeast(counts=(AW_CLIMB, AW_LEVITATE), at_least=C(3), whose=Whose.OWN),
    term="FACE THE BOSS",
)
ACH_WIN = ach("ach.win", "Win", [TBL_4_1], Actor.ALLIANCE, Result.WIN, term="Win")
ACH_TIE = ach("ach.tie", "Tie", [TBL_4_1], Actor.ALLIANCE, Result.TIE, term="Tie")

AW_AUTO_QUEST = awd("award.auto-quest", "AUTO QUEST RP", [TBL_4_1], ACH_AUTO_QUEST, RP(1), assessed=CheckedAt(at=I(15), reached_by=I(15)), levels=QUAL, term="AUTO QUEST")
AW_FACE_THE_BOSS = awd("award.face-the-boss", "FACE THE BOSS RP", [TBL_4_1], ACH_FACE_THE_BOSS, RP(1), assessed=CheckedAt(at=I(150), reached_by=I(150)), levels=QUAL, term="FACE THE BOSS")
AW_WIN = awd("award.win", "Win RP", [TBL_4_1], ACH_WIN, RP(2), assessed=CheckedAt(at=I(150), reached_by=I(150)), levels=QUAL, term="Win")
AW_TIE = awd("award.tie", "Tie RP", [TBL_4_1], ACH_TIE, RP(1), assessed=CheckedAt(at=I(150), reached_by=I(150)), levels=QUAL, term="Tie")


# =====================================================================================================================
# PASS 7 (PART A): Sections 5, 6, 7 (S01-S06, C01/C07/C09, G01-G25, A01-A05, H01-H14) & T03, T10
# =====================================================================================================================
# --- Section 5: Safety Rules (S01-S06) ---
S01 = req(
    "req.s01", "ROBOTS whose operation or design is dangerous or unsafe are not permitted", [RULES["S01"]],
    T_ROBOT, Must.MUST_NOT, when=(MSTART, WMATCH),
    consequences=(
        tier(give(PEN_BARRED), when=(MSTART,), combine=REP),
        tier(give(PEN_DISABLE), when=(WMATCH,), combine=REP),
    ),
)
S("st.s01-1", "S01", rule_text("S01", "ROBOTS whose", "not permitted."), "MUST_NOT", T_ROBOT,
  "be dangerous or unsafe", demand=["JUDGED"], when=[MSTART, WMATCH],
  consequence=("STATED", "If before the MATCH, barred; if during the MATCH, DISABLED."), rows=[S01])

ACH_LED_GREEN = ach("ach.led-green", "LED strings are green", [RULES["S02"]], Actor.ELEMENT,
                    Observed(nature=STATE, judged_by=FSYS, involves=(T_PLATES,)), term=NS)
S02 = req(
    "req.s02", "DRIVE TEAMS may only enter the FIELD when LED strings are green", [RULES["S02"]],
    T_DRIVE_TEAM, Must.MUST_NOT, when=(MSTART, AMATCH),
    conditions=(in_state(ACH_LED_GREEN, False),),
    demands=(in_zone(T_DRIVE_TEAM, [Z_FIELD], ZoneTest.PARTLY_IN),),
    consequences=(
        tier(give(PEN_WARN), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED,), combine=REP),
        tier(give(PEN_RED), if_any=(Trigger.EGREGIOUS,), combine=REP),
    ),
)
S("st.s02-1", "S02", rule_text("S02", "DRIVE TEAMS", "an FTA."), "MUST_NOT", T_DRIVE_TEAM,
  "enter FIELD unless LEDs green", demand=["PLACE"], object=[Z_FIELD, ACH_LED_GREEN], when=[MSTART, AMATCH],
  consequence=("STATED", "Verbal warning. If repeated, YELLOW CARD. If egregious, RED CARD."), rows=[S02, ACH_LED_GREEN])

S03 = req(
    "req.s03", "DRIVE TEAMS may only enter or exit the FIELD through open gates", [RULES["S03"]],
    T_DRIVE_TEAM, Must.MUST, involves=(T_GATE, Z_FIELD), when=(MSTART, AMATCH),
    consequences=(
        tier(give(PEN_WARN), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED,), combine=REP),
        tier(give(PEN_RED), if_any=(Trigger.EGREGIOUS,), combine=REP),
    ),
)
S("st.s03-1", "S03", rule_text("S03", "DRIVE TEAMS", "open gates."), "MUST", T_DRIVE_TEAM,
  "enter or exit FIELD only through open gates", demand=["JUDGED"], object=[T_GATE, Z_FIELD], when=[MSTART, AMATCH],
  consequence=("STATED", "Verbal warning. If repeated, YELLOW CARD. If egregious, RED CARD."), rows=[S03])

S04 = req(
    "req.s04", "DRIVE TEAMS may not extend any body part into the FIELD during the MATCH", [RULES["S04"]],
    T_DRIVE_TEAM, Must.MUST_NOT, when=(WMATCH,),
    demands=(in_zone(T_DRIVE_TEAM, [Z_FIELD], ZoneTest.PARTLY_IN),),
    consequences=(
        tier(give(PEN_YELLOW), combine=REP),
        tier(give(PEN_RED), if_any=(Trigger.EGREGIOUS,), combine=REP),
    ),
)
S("st.s04-1", "S04", rule_text("S04", "DRIVE TEAMS", "during the MATCH."), "MUST_NOT", T_DRIVE_TEAM,
  "extend body part into FIELD", demand=["PLACE"], object=[Z_FIELD], when=[WMATCH],
  consequence=("STATED", "YELLOW CARD; RED CARD if egregious."), rows=[S04])

S05 = req(
    "req.s05", "ROBOTS may not contact anything outside the FIELD", [RULES["S05"]],
    T_ROBOT, Must.MUST_NOT, excludes=(own(T_EXCHANGE), own(T_PORTAL_WALL)), when=(WMATCH,),
    demands=(in_zone(T_ROBOT, [Z_OUTSIDE_FIELD], ZoneTest.PARTLY_IN),),
    consequences=(tier(give(PEN_DISABLE), combine=REP),),
)
S("st.s05-1", "S05", rule_text("S05", "ROBOTS and", "PORTAL wall."), "MUST_NOT", T_ROBOT,
  "contact anything outside FIELD", demand=["PLACE"], object=[Z_OUTSIDE_FIELD, "thing.exchange:OWN", "thing.portal-wall:OWN"],
  when=[WMATCH], consequence=("STATED", "Offending ROBOT will be DISABLED."), rows=[S05])

S06 = req(
    "req.s06", "DRIVE TEAMS may not extend body parts into RETURN/PORTAL chutes or EXCHANGE tunnel", [RULES["S06"]],
    T_DRIVE_TEAM, Must.MUST_NOT, when=(WMATCH,),
    demands=(in_zone(T_DRIVE_TEAM, [own(Z_RETURN_CHUTE), own(Z_PORTAL_CHUTE), own(Z_EXCHANGE_TUNNEL)], ZoneTest.PARTLY_IN),),
    allowance=(Allowance.MOMENTARY,),
    consequences=(tier(give(PEN_FOUL), combine=REP),),
)
S("st.s06-1", "S06", rule_text("S06", "DRIVE TEAMS", "this rule"), "MUST_NOT", T_DRIVE_TEAM,
  "extend body part into chutes or tunnel", demand=["PLACE"],
  object=["zone.return-chute:OWN", "zone.portal-chute:OWN", "zone.exchange-tunnel:OWN"],
  exceptions=[("EXCUSED", "Momentary encroachment")], when=[WMATCH],
  consequence=("STATED", "FOUL."), rows=[S06])

# --- Section 6: Conduct Rules (C01, C07, C09; others OUT_EVENT) ---
C01 = CostOnRules(
    id="cost.c01", label="Egregious or exceptional violations carry YELLOW or RED CARD",
    sources=(RULES["C01"], RULES["T03"]), rules=(),
    consequences=(
        tier(give(PEN_YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), combine=ADD, choice=True),
        tier(give(PEN_RED), if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), combine=ADD, choice=True),
    ),
)
S("st.c01-1", "C01", rule_text("C01", "the Head REFEREE", "at the event."), "IS", T_ROBOT,
  "egregious behavior may earn YELLOW or RED CARD", rows=[C01])
S("st.t03-1", "T03", rule_text("T03", "Egregious or repeated", "is prohibited."), "MUST_NOT", T_ROBOT,
  "commit egregious or repeated violations", consequence=("STATED", "YELLOW CARD or RED CARD"), rows=[C01])

C07 = req(
    "req.c07", "Strategies clearly aimed at forcing opponent to violate a rule are not allowed", [RULES["C07"]],
    T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
    consequences=(
        tier(give(PEN_FOUL), combine=REP),
        tier(give(PEN_TECH), give(PEN_YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), combine=REP),
        tier(Waive(rules=()), combine=ADD),
    ),
)
S("st.c07-1", "C07", rule_text("C07", "Strategies clearly", "targeted ALLIANCE."), "MUST_NOT", T_ROBOT,
  "force opponent to violate a rule", demand=["JUDGED"], when=[WMATCH],
  consequence=("STATED", "FOUL; if egregious or repeated, TECH FOUL and YELLOW CARD; forced violation waived."), rows=[C07])

C09 = req(
    "req.c09", "OPERATOR CONSOLE must be used in the Team's assigned PLAYER STATION", [RULES["C09"]],
    T_OP_CONSOLE, Must.MUST, involves=(own(T_PLAYER_STATION),), when=(MSTART, WMATCH),
    consequences=(
        tier(give(PEN_HELD), when=(MSTART,), combine=REP),
        tier(give(PEN_DISABLE), when=(WMATCH,), combine=REP),
    ),
)
S("st.c09-1", "C09", rule_text("C09", "The OPERATOR CONSOLE", "Team sign."), "MUST", T_OP_CONSOLE,
  "be used in assigned PLAYER STATION", demand=["JUDGED"], object=["thing.player-station:OWN"], when=[MSTART, WMATCH],
  consequence=("STATED", "MATCH held before start; DISABLED during MATCH."), rows=[C09])

# --- Section 7.1: Before the MATCH (G01-G04) ---
G01_START_ZONE = req(
    "req.g01-start", "ROBOT starts on FIELD carpet contacting ALLIANCE WALL diamond plate, outside EXCHANGE ZONE",
    [RULES["G01"]], T_ROBOT, Must.MUST, when=(MSTART,),
    demands=(
        in_zone(T_ROBOT, [Z_FIELD], ZoneTest.ENTIRELY_IN),
        touches(T_ROBOT, [T_CARPET], support=Support.SOME),
        touches(T_ROBOT, [own(T_ALLIANCE_WALL)]),
        touches(T_ROBOT, [own(T_EXCHANGE)], touching=False),
        in_zone(T_ROBOT, [own(Z_EXCHANGE_ZONE)], ZoneTest.NOT_IN),
    ),
    consequences=(
        tier(give(PEN_HELD), combine=REP),
        tier(give(PEN_DISABLE), if_any=(Trigger.NOT_QUICK_FIX,), combine=REP),
    ),
)
G01_PRELOAD = lim(
    "limit.g01-h", "ROBOT supports at most 1 preloaded POWER CUBE at MATCH start", [RULES["G01"], SEC_4],
    PC_CUBE, Measure.COUNT, most=C(1), per=(Per.EACH_ROBOT,), when=(MSTART,), judged_by=OFF,
    consequences=(
        tier(give(PEN_HELD), combine=REP),
        tier(give(PEN_DISABLE), if_any=(Trigger.NOT_QUICK_FIX,), combine=REP),
    ),
)
G01_OTHER = req(
    "req.g01-setup", "ROBOT complies with all ROBOT rules, is only item left, and is in STARTING CONFIGURATION",
    [RULES["G01"]], T_ROBOT, Must.MUST, when=(MSTART,),
    consequences=(
        tier(give(PEN_HELD), combine=REP),
        tier(give(PEN_DISABLE), if_any=(Trigger.NOT_QUICK_FIX,), combine=REP),
    ),
)
S("st.g01-1", "G01", rule_text("G01", "When placed on", "Section 4.1.2 MATCH Setup)."), "MUST", T_ROBOT,
  "meet MATCH start setup requirements", demand=["PLACE", "CONTACT", "SUPPORT", "JUDGED"],
  object=[Z_FIELD, T_CARPET, "thing.alliance-wall:OWN", "thing.exchange:OWN", "zone.exchange-zone:OWN"],
  when=[MSTART], consequence=("STATED", "MATCH held if quick remedy, else DISABLED."), rows=[G01_START_ZONE, G01_OTHER])
S("st.g01-h-1", "G01", "supporting not more than one (1) POWER CUBE", "MUST", PC_CUBE,
  "preload count at most 1 per ROBOT", item="H", measure="COUNT", number=num(None, "1", "items"),
  when=[MSTART], consequence=("STATED", "MATCH held if quick remedy, else DISABLED."), rows=[G01_PRELOAD])

G02 = req(
    "req.g02", "DRIVE TEAMS may not cause significant or repeated delays to MATCH start or FIELD reset", [RULES["G02"]],
    T_DRIVE_TEAM, Must.MUST_NOT, when=(MSTART, AMATCH),
    consequences=(
        tier(give(PEN_DISABLE), when=(MSTART,), combine=REP),
        tier(give(PEN_YELLOW), when=(AMATCH,), combine=REP),
    ),
)
S("st.g02-1", "G02", rule_text("G02", "DRIVE TEAMS may not", "after the MATCH."), "MUST_NOT", T_DRIVE_TEAM,
  "delay MATCH start or FIELD reset", demand=["JUDGED"], when=[MSTART, AMATCH],
  consequence=("STATED", "DISABLED before MATCH; YELLOW CARD after MATCH."), rows=[G02])

G03_A = req(
    "req.g03-a", "DRIVERS and COACHES start in ALLIANCE STATION behind STARTING LINE", [RULES["G03"]],
    T_DRIVERS_COACHES, Must.MUST, when=(MSTART,),
    demands=(in_zone(T_DRIVERS_COACHES, [own(Z_ALLIANCE_STATION)], ZoneTest.ENTIRELY_IN),),
    consequences=(tier(give(PEN_HELD), combine=REP),),
)
G03_B = req(
    "req.g03-b", "HUMAN PLAYERS start behind STARTING LINE in ALLIANCE STATION or PORTAL", [RULES["G03"]],
    T_HUMAN, Must.MUST, when=(MSTART,),
    demands=(in_zone(T_HUMAN, [own(Z_ALLIANCE_STATION), own(Z_PORTAL)], ZoneTest.ENTIRELY_IN),),
    consequences=(tier(give(PEN_HELD), combine=REP),),
)
G03_C = req(
    "req.g03-c", "TECHNICIANS start in designated area outside ALLIANCE STATION and PORTALS", [RULES["G03"]],
    T_TECH, Must.MUST, when=(MSTART,),
    demands=(in_zone(T_TECH, [own(Z_TECH_AREA)], ZoneTest.ENTIRELY_IN),),
    consequences=(tier(give(PEN_HELD), combine=REP),),
)
S("st.g03-a-1", "G03", "DRIVERS and COACHES must be in their ALLIANCE STATION and behind the STARTING LINE", "MUST",
  T_DRIVERS_COACHES, "start in ALLIANCE STATION behind STARTING LINE", item="A", demand=["PLACE"],
  object=["zone.alliance-station:OWN", "zone.starting-line:OWN"], when=[MSTART],
  consequence=("STATED", "MATCH will not start until corrected."), rows=[G03_A])
S("st.g03-b-1", "G03", "HUMAN PLAYERS must be behind the STARTING LINE and either in their ALLIANCE STATION or one of their ALLIANCE PORTALS", "MUST",
  T_HUMAN, "start behind STARTING LINE in ALLIANCE STATION or PORTAL", item="B", demand=["PLACE"],
  object=["zone.alliance-station:OWN", "zone.portal:OWN", "zone.starting-line:OWN"], when=[MSTART],
  consequence=("STATED", "MATCH will not start until corrected."), rows=[G03_B])
S("st.g03-c-1", "G03", "TECHNICIANS must be in their designated area outside the ALLIANCE STATION and PORTALS.", "MUST",
  T_TECH, "start in designated area", item="C", demand=["PLACE"], object=["zone.technician-area:OWN"],
  when=[MSTART], consequence=("STATED", "MATCH will not start until corrected."), rows=[G03_C, Z_TECH_AREA])

G04 = req(
    "req.g04", "DRIVE TEAMS may not rearrange staged POWER CUBES prior to MATCH start", [RULES["G04"]],
    T_DRIVE_TEAM, Must.MUST_NOT, involves=(PC_CUBE,), when=(MSTART,),
    consequences=(tier(give(PEN_HELD), combine=REP),),
)
S("st.g04-1", "G04", rule_text("G04", "Prior to the start", "to another."), "MUST_NOT", T_DRIVE_TEAM,
  "rearrange staged POWER CUBES", demand=["JUDGED"], object=[PC_CUBE], when=[MSTART],
  consequence=("STATED", "MATCH will not start until corrected."), rows=[G04])

# --- Section 7.2: ROBOT Restrictions (G05-G09) ---
# READING: G05 and R04 state the same 16 in. extension bound (exempt fully inside own PLATFORM ZONE during ENDGAME).
G05_LIM = lim(
    "limit.g05", "ROBOT extension beyond FRAME PERIMETER at most 16 in. (outside ENDGAME PLATFORM ZONE)",
    [RULES["G05"], RULES["R04"]], T_ROBOT, Measure.EXTENSION, most=L(16), reference=own(T_FRAME_PERIM),
    when=(WMATCH,), judged_by=OFF,
    consequences=(
        tier(give(PEN_FOUL), combine=REP),
        tier(give(PEN_RED), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP),
    ),
)
S("st.g05-1", "G05", "ROBOTS may not extend more than 16 in (41 cm). beyond their FRAME PERIMETER", "MUST_NOT",
  T_ROBOT, "extend more than 16 in. beyond FRAME PERIMETER", measure="EXTENSION", number=num(None, "16", "in"),
  object=["thing.frame-perimeter:OWN"], when=[WMATCH],
  consequence=("STATED", "FOUL. If strategic, RED CARD."), rows=[G05_LIM])
S("st.r04-1", "R04", "ROBOTS may not extend more than 16 in. (~40 cm) beyond their FRAME PERIMETER", "MUST_NOT",
  T_ROBOT, "extend more than 16 in. beyond FRAME PERIMETER", measure="EXTENSION", number=num(None, "16", "in"),
  object=["thing.frame-perimeter:OWN"], when=[WMATCH], consequence=("ELSEWHERE", "see G05"), rows=[G05_LIM])

G06 = req(
    "req.g06", "ROBOTS may not intentionally detach or leave parts on the FIELD", [RULES["G06"]],
    T_ROBOT, Must.MUST_NOT, involves=(Z_FIELD,), when=(WMATCH,),
    consequences=(tier(give(PEN_RED), combine=REP),),
)
S("st.g06-1", "G06", rule_text("G06", "ROBOTS may not", "on the FIELD."), "MUST_NOT", T_ROBOT,
  "intentionally detach or leave parts on FIELD", demand=["JUDGED"], object=[Z_FIELD], when=[WMATCH],
  consequence=("STATED", "RED CARD"), rows=[G06])

G07 = req(
    "req.g07", "ROBOTS must remain in compliance with BUMPER rules throughout the MATCH", [RULES["G07"]],
    T_ROBOT, Must.MUST, involves=(own(T_BUMPERS),), when=(WMATCH,),
    consequences=(
        tier(give(PEN_FOUL), combine=REP),
        tier(give(PEN_DISABLE), if_any=(Trigger.OTHER_STATED,), stated="BUMPER segment detached, side exposed, or Team number/color indeterminate", combine=REP),
    ),
)
S("st.g07-1", "G07", rule_text("G07", "ROBOTS must be", "the MATCH."), "MUST", T_ROBOT,
  "comply with BUMPER rules during MATCH", demand=["JUDGED"], object=["thing.bumpers:OWN"], when=[WMATCH],
  consequence=("STATED", "FOUL; DISABLED if detached, side exposed, or number/color indeterminate."), rows=[G07])

G08 = req(
    "req.g08", "ROBOTS must not be re-enabled or tethered after the MATCH without permission", [RULES["G08"]],
    T_DRIVE_TEAM, Must.MUST_NOT, involves=(own(T_ROBOT),), when=(AMATCH,),
    consequences=(tier(give(PEN_YELLOW), combine=REP),),
)
S("st.g08-1", "G08", rule_text("G08", "ROBOTS will not", "or a REFEREE."), "MUST_NOT", T_DRIVE_TEAM,
  "re-enable or tether ROBOT after MATCH", demand=["JUDGED"], object=["thing.robot:OWN"], when=[AMATCH],
  consequence=("STATED", "YELLOW CARD."), rows=[G08])

G09 = req(
    "req.g09", "ROBOT may not launch POWER CUBES outside designated zones/fence contact", [RULES["G09"]],
    T_ROBOT, Must.MUST_NOT, involves=(PC_CUBE,), when=(WMATCH,),
    conditions=(
        in_zone(T_BUMPERS, [own(Z_NULL_TERRITORY), own(Z_EXCHANGE_ZONE)], ZoneTest.NOT_IN),
        touches(T_BUMPERS, [anyc(T_FENCE)], touching=False),
    ),
    consequences=(
        tier(give(PEN_TECH, times=Times.PER_ITEM), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED,), combine=ADD, choice=True),
        tier(give(PEN_RED), if_any=(Trigger.REPEATED,), combine=ADD, choice=True),
    ),
)
S("st.g09-1", "G09", rule_text("G09", "A ROBOT is not", "EXCHANGE tunnel."), "MUST_NOT", T_ROBOT,
  "launch POWER CUBES outside allowed areas", demand=["JUDGED"],
  object=[PC_CUBE, "zone.null-territory:OWN", "thing.fence:ANY", "zone.exchange-zone:OWN"], when=[WMATCH],
  consequence=("STATED", "TECH FOUL per POWER CUBE; repeated escalates to YELLOW or RED CARD."), rows=[G09])

# --- Section 7.3: ROBOT to ROBOT Interaction (G10-G18) ---
G10 = req(
    "req.g10", "Strategies aimed at destruction/inhibition via attachment, damage, tipping, or entanglement", [RULES["G10"]],
    T_ROBOT, Must.MUST_NOT, involves=(opp(T_ROBOT),), when=(WMATCH,),
    consequences=(
        tier(give(PEN_FOUL), give(PEN_YELLOW), combine=REP),
        tier(give(PEN_FOUL), give(PEN_RED), if_any=(Trigger.OTHER_STATED,), stated="harm or incapacitation occurs", combine=REP),
    ),
)
S("st.g10-1", "G10", rule_text("G10", "Strategies aimed", "not allowed."), "MUST_NOT", T_ROBOT,
  "destroy or inhibit ROBOTS", demand=["JUDGED"], object=["thing.robot:OPPONENT"], when=[WMATCH],
  consequence=("STATED", "FOUL and YELLOW CARD; RED CARD if harm or incapacitation."), rows=[G10])

G11 = req(
    "req.g11", "No deliberate or damaging contact inside opponent FRAME PERIMETER", [RULES["G11"]],
    T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
    conditions=(touches(T_ROBOT, [opp(T_ROBOT)], via=[PC_CUBE]),),
    consequences=(tier(give(PEN_FOUL), give(PEN_YELLOW), combine=REP),),
)
S("st.g11-1", "G11", rule_text("G11", "Initiating deliberate", "not allowed."), "MUST_NOT", T_ROBOT,
  "initiate deliberate/damaging contact inside opponent FRAME PERIMETER", demand=["JUDGED"],
  object=["thing.robot:OPPONENT", PC_CUBE], when=[WMATCH],
  consequence=("STATED", "FOUL and YELLOW CARD."), rows=[G11])

G12 = req(
    "req.g12", "Two or more ROBOTS may not collude to shut down major parts of game play", [RULES["G12"]],
    T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
    consequences=(tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ALLIANCE), combine=REP),),
)
S("st.g12-1", "G12", rule_text("G12", "Two or more", "FIELD, etc."), "MUST_NOT", T_ROBOT,
  "collude to shut down major parts of gameplay", demand=["JUDGED"], when=[WMATCH],
  consequence=("STATED", "YELLOW CARD for the ALLIANCE."), rows=[G12])

ACH_FALLEN_RIGHTING = ach(
    "ach.fallen-righting", "Fallen ROBOT attempting to right itself", [RULES["G13"]], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF), term=NS,
)
D_G13_GRACE = dim("dim.g13-grace", "Fallen ROBOT righting protection duration", [RULES["G13"]],
                  ACH_FALLEN_RIGHTING, Measure.DURATION, band(D(10)))
G13 = req(
    "req.g13", "Fallen opponent ROBOT attempting to right itself may not be contacted during 10 s grace", [RULES["G13"]],
    T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
    demands=(touches(T_ROBOT, [opp(ACH_FALLEN_RIGHTING)]),),
    consequences=(
        tier(give(PEN_FOUL), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.OTHER_STATED,), stated="intentional", combine=REP),
    ),
)
S("st.g13-1", "G13", rule_text("G13", "Fallen (i.e. tipped", "comes first."), "MUST_NOT", T_ROBOT,
  "contact fallen opponent ROBOT during 10 s righting grace", demand=["CONTACT"],
  object=["ach.fallen-righting:OPPONENT"], when=[WMATCH],
  consequence=("STATED", "FOUL. If intentional, YELLOW CARD."), rows=[G13, ACH_FALLEN_RIGHTING, D_G13_GRACE])

ACH_PINNING = ach(
    "ach.pinning", "Pinning an opponent ROBOT", [RULES["G14"]], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, involves=(opp(T_ROBOT),)), term=NS,
)
G14_LIM = lim(
    "limit.g14-pin-duration", "ROBOT may not pin an opponent ROBOT for more than 5 seconds", [RULES["G14"]],
    ACH_PINNING, Measure.DURATION, most=D(5), when=(WMATCH,), judged_by=OFF,
    consequences=(
        tier(give(PEN_FOUL), give(PEN_FOUL, times=Every(interval=D(5))), combine=REP),
        tier(give(PEN_RED), if_any=(Trigger.OTHER_STATED,), stated="extended (generally >15 s)", combine=ADD),
    ),
)
G14_SEP = lim(
    "limit.g14-separation", "Pinning ROBOT must separate at least 6 ft. to end pin", [RULES["G14"]],
    T_ROBOT, Measure.DISTANCE, least=L(6, "ft"), reference=opp(T_ROBOT), when=(WMATCH,), judged_by=OFF,
    conditions=(in_state(ACH_PINNING, True),),
    consequences=(tier(give(PEN_FOUL), combine=REP),),
)
G14_WAIT = lim(
    "limit.g14-repin-wait", "Pinning ROBOT must wait at least 3 s before pinning same ROBOT again", [RULES["G14"]],
    T_ROBOT, Measure.DURATION, least=D(3), when=(WMATCH,), judged_by=OFF,
    consequences=(tier(give(PEN_FOUL), combine=REP),),
)
S("st.g14-1", "G14", "ROBOTS may not pin an opponent’s ROBOT for more than five (5) seconds.", "MUST_NOT",
  ACH_PINNING, "pin opponent more than 5 s", measure="DURATION", number=num(None, "5", "s"),
  object=["thing.robot:OPPONENT"], when=[WMATCH],
  consequence=("STATED", "FOUL plus FOUL every 5 s; RED CARD if extended."), rows=[G14_LIM, ACH_PINNING])
S("st.g14-2", "G14", "A ROBOT will be considered pinned until the ROBOTS have separated by at least six (6) feet.", "MUST",
  T_ROBOT, "separate at least 6 ft", measure="DISTANCE", number=num("6", None, "ft"),
  object=["thing.robot:OPPONENT"], when=[WMATCH], consequence=("ELSEWHERE", "G14"), rows=[G14_SEP])
S("st.g14-3", "G14", "The pinning ROBOT(s) must then wait for at least three (3) seconds before attempting to pin the same ROBOT again.", "MUST",
  T_ROBOT, "wait at least 3 s before re-pinning", measure="DURATION", number=num("3", None, "s"),
  when=[WMATCH], consequence=("ELSEWHERE", "G14"), rows=[G14_WAIT])

ACH_BLOCKING_EXCH = ach(
    "ach.blocking-exchange", "Blocking opponent's EXCHANGE ZONE", [RULES["G15"]], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF,
             conditions=(in_zone(T_ROBOT, [opp(Z_EXCHANGE_ZONE)], ZoneTest.PARTLY_IN),)), term=NS,
)
G15_LIM = lim(
    "limit.g15-block-duration", "ROBOT may not block opponent's EXCHANGE ZONE for more than 5 seconds", [RULES["G15"]],
    ACH_BLOCKING_EXCH, Measure.DURATION, most=D(5), when=(WMATCH,), judged_by=OFF,
    conditions=(in_state(opp(ACH_PINNING), False),),
    consequences=(
        tier(give(PEN_FOUL), give(PEN_FOUL, times=Every(interval=D(5))), combine=REP),
        tier(give(PEN_YELLOW), if_any=(AllOf(parts=(Trigger.OTHER_STATED, Trigger.EGREGIOUS)),), stated="extended and egregious (generally >15 s)", combine=ADD),
    ),
)
G15_CLEAR = lim(
    "limit.g15-clear-distance", "Blocking ROBOT must move at least 6 ft. from EXCHANGE ZONE to clear block", [RULES["G15"]],
    T_ROBOT, Measure.DISTANCE, least=L(6, "ft"), reference=opp(Z_EXCHANGE_ZONE), when=(WMATCH,), judged_by=OFF,
    conditions=(in_state(ACH_BLOCKING_EXCH, True),),
    consequences=(tier(give(PEN_FOUL), combine=REP),),
)
S("st.g15-1", "G15", "A ROBOT may not block their opponent’s EXCHANGE ZONE for more than five (5) seconds.", "MUST_NOT",
  ACH_BLOCKING_EXCH, "block opponent EXCHANGE ZONE more than 5 s", measure="DURATION", number=num(None, "5", "s"),
  object=["zone.exchange-zone:OPPONENT"], when=[WMATCH],
  consequence=("STATED", "FOUL plus FOUL every 5 s; YELLOW CARD if extended and egregious."), rows=[G15_LIM, ACH_BLOCKING_EXCH])
S("st.g15-2", "G15", "until the ROBOT has moved at least six (6) feet from the EXCHANGE ZONE.", "MUST",
  T_ROBOT, "move at least 6 ft from EXCHANGE ZONE", measure="DISTANCE", number=num("6", None, "ft"),
  object=["zone.exchange-zone:OPPONENT"], when=[WMATCH], consequence=("ELSEWHERE", "G15"), rows=[G15_CLEAR])

ACH_IN_NULL = ach(
    "ach.in-own-null-territory", "ROBOT with BUMPERS in own NULL TERRITORY and outside opponent PLATFORM ZONE",
    [RULES["G16"]], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF,
             conditions=(
                 in_zone(T_BUMPERS, [own(Z_NULL_TERRITORY)], ZoneTest.PARTLY_IN),
                 in_zone(T_BUMPERS, [opp(Z_PLATFORM_ZONE)], ZoneTest.NOT_IN),
             )), term=NS,
)
G16 = req(
    "req.g16", "ROBOT may not contact opponent protected in its NULL TERRITORY", [RULES["G16"]],
    T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
    demands=(touches(T_ROBOT, [opp(ACH_IN_NULL)], via=[PC_CUBE]),),
    consequences=(tier(give(PEN_TECH), combine=REP),),
)
S("st.g16-1", "G16", rule_text("G16", "A ROBOT whose BUMPERS", "initiates the contact."), "MUST_NOT", T_ROBOT,
  "contact opponent in its NULL TERRITORY", demand=["CONTACT"],
  object=["ach.in-own-null-territory:OPPONENT", PC_CUBE], when=[WMATCH],
  consequence=("STATED", "TECH FOUL"), rows=[G16, ACH_IN_NULL])

G17 = req(
    "req.g17", "ROBOTS may not strategically support partner ROBOTS before ENDGAME", [RULES["G17"]],
    T_ROBOT, Must.MUST_NOT, when=(P_AUTO, P_TELEOP),
    conditions=(in_state(ACH_FALLEN_RIGHTING, False),),
    demands=(touches(T_ROBOT, [own(T_ROBOT)], support=Support.SOME),),
    consequences=(tier(give(PEN_TECH), combine=REP),),
)
S("st.g17-1", "G17", rule_text("G17", "Unless during the ENDGAME", "partner ROBOTS."), "MUST_NOT", T_ROBOT,
  "strategically support partner ROBOT outside ENDGAME", demand=["SUPPORT"], object=["thing.robot:OWN"],
  when=[P_AUTO, P_TELEOP], consequence=("STATED", "TECH FOUL."), rows=[G17])

ACH_IN_PLAT_ZONE = ach(
    "ach.in-own-platform-zone", "ROBOT completely contained in own PLATFORM ZONE", [RULES["G18"]], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF,
             conditions=(in_zone(T_ROBOT, [own(Z_PLATFORM_ZONE)], ZoneTest.ENTIRELY_IN),)), term=NS,
)
G18 = req(
    "req.g18", "During ENDGAME ROBOTS may not contact opponent completely inside its PLATFORM ZONE", [RULES["G18"]],
    T_ROBOT, Must.MUST_NOT, when=(P_ENDGAME,),
    demands=(touches(T_ROBOT, [opp(ACH_IN_PLAT_ZONE)], via=[PC_CUBE]),),
    consequences=(
        tier(Deem(award=AW_CLIMB, whom=Whom.AFFECTED_OPPONENT_ROBOTS, among=NA, at_violation=(), regardless=False), combine=ADD),
    ),
)
S("st.g18-1", "G18", rule_text("G18", "During the ENDGAME", "initiates the contact."), "MUST_NOT", T_ROBOT,
  "contact opponent in its PLATFORM ZONE during ENDGAME", demand=["CONTACT"],
  object=["ach.in-own-platform-zone:OPPONENT", PC_CUBE, AW_CLIMB], when=[P_ENDGAME],
  consequence=("STATED", "Contacted opponent ROBOT and fully supported partners deemed CLIMBED."), rows=[G18, ACH_IN_PLAT_ZONE])

# --- Section 7.4: FIELD Interaction (G19-G25) ---
T_G19_ACTORS = thing("thing.g19-actors", "DRIVE TEAMS, ROBOTS, and OPERATOR CONSOLES", [RULES["G19"]],
                     ThingKind.GROUPING, belongs=Belonging.EACH_TEAM,
                     members=[T_DRIVE_TEAM, T_ROBOT, T_OP_CONSOLE], term=NS)
G19_CONS = (
    tier(give(PEN_HELD), when=(MSTART,), combine=REP),
    tier(give(PEN_FOUL), when=(WMATCH,), combine=REP),
    tier(give(PEN_YELLOW), when=(WMATCH,), if_any=(Trigger.OTHER_STATED, Trigger.REPEATED), stated="extended", combine=REP),
    tier(give(PEN_DISABLE), when=(WMATCH,), if_any=(Trigger.OTHER_STATED,), stated="Head REFEREE determines further damage likely", combine=ADD),
)
G19_ROWS = []
for _item, _verb, _ex in (
    ("A", "grabbing", (own(T_RUNG), PC_CUBE)),
    ("B", "grasping", (own(T_RUNG), PC_CUBE)),
    ("C", "attaching to", (own(T_RUNG), PC_CUBE, own(T_HOOK_LOOP), own(T_OUTLET), own(T_ETHERNET))),
    ("D", "hanging from", (own(T_RUNG), PC_CUBE)),
    ("E", "deforming", ()),
    ("F", "becoming entangled with", ()),
    ("G", "damaging", ()),
):
    _r = req(
        f"req.g19-{_item.lower()}", f"Prohibited from {_verb} ARCADE elements", [RULES["G19"]],
        T_G19_ACTORS, Must.MUST_NOT, excludes=_ex, when=(MSTART, WMATCH),
        conditions=(touches(T_G19_ACTORS, [T_ARCADE]),),
        consequences=G19_CONS,
    )
    G19_ROWS.append(_r)
    S(f"st.g19-{_item.lower()}-1", "G19",
      f"DRIVE TEAMS, ROBOTS, and OPERATOR CONSOLES are prohibited from ... {_item}. {_verb.split()[0].capitalize()}",
      "MUST_NOT", T_G19_ACTORS, f"{_verb} ARCADE elements", item=_item, demand=["JUDGED"],
      object=[T_ARCADE], when=[MSTART, WMATCH],
      consequence=("STATED", "Held before MATCH; FOUL in MATCH; YELLOW CARD if extended/repeated; DISABLED if damage likely."),
      rows=[_r] + ([T_G19_ACTORS] if _item == "A" else []))

G20 = req(
    "req.g20", "ROBOTS may not use POWER CUBES to ease or amplify FIELD element challenges", [RULES["G20"]],
    T_ROBOT, Must.MUST_NOT, involves=(PC_CUBE, T_ARCADE), when=(WMATCH,),
    consequences=(
        tier(give(PEN_TECH, times=Times.PER_ITEM), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED, Trigger.EGREGIOUS), combine=ADD, choice=True),
        tier(give(PEN_RED), if_any=(Trigger.REPEATED, Trigger.EGREGIOUS), combine=ADD, choice=True),
    ),
)
S("st.g20-1", "G20", rule_text("G20", "With the exception", "FIELD elements."), "MUST_NOT", T_ROBOT,
  "use POWER CUBES to ease or amplify FIELD challenges", demand=["JUDGED"], object=[PC_CUBE, T_ARCADE],
  when=[WMATCH], consequence=("STATED", "TECH FOUL per POWER CUBE; repeated/egregious escalates to cards."), rows=[G20])

G21 = req(
    "req.g21", "ROBOTS may not intentionally eject POWER CUBES from the FIELD except via EXCHANGE", [RULES["G21"]],
    T_ROBOT, Must.MUST_NOT, involves=(PC_CUBE, Z_FIELD), excludes=(R_EXCHANGE_IN,), when=(WMATCH,),
    consequences=(
        tier(give(PEN_FOUL, times=Times.PER_ITEM), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED,), combine=ADD, choice=True),
        tier(give(PEN_RED), if_any=(Trigger.REPEATED,), combine=ADD, choice=True),
    ),
)
S("st.g21-1", "G21", rule_text("G21", "With the exception", "from the FIELD."), "MUST_NOT", T_ROBOT,
  "intentionally eject POWER CUBES from FIELD", demand=["JUDGED"], object=[PC_CUBE, Z_FIELD, "route.exchange-in:OWN"],
  when=[WMATCH], consequence=("STATED", "FOUL per POWER CUBE; repeated escalates to cards."), rows=[G21])

G22 = lim(
    "limit.g22", "ROBOTS may not control more than 1 POWER CUBE at a time", [RULES["G22"]],
    PC_CUBE, Measure.COUNT, most=C(1), per=(Per.EACH_ROBOT,), when=(WMATCH,), judged_by=OFF,
    consequences=(
        tier(give(PEN_FOUL, times=Times.PER_ITEM_OVER_LIMIT), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED,), combine=ADD, choice=True),
        tier(give(PEN_RED), if_any=(Trigger.REPEATED,), combine=ADD, choice=True),
    ),
)
S("st.g22-1", "G22", "ROBOTS may not control more than one (1) POWER CUBE at a time.", "MUST_NOT", PC_CUBE,
  "control more than 1 POWER CUBE", measure="COUNT", number=num(None, "1", "items"), when=[WMATCH],
  consequence=("STATED", "FOUL per additional POWER CUBE; repeated escalates to cards."), rows=[G22])

G23 = req(
    "req.g23", "ROBOTS may not remove POWER CUBES from opponent's POWER CUBE ZONE", [RULES["G23"]],
    T_ROBOT, Must.MUST_NOT, involves=(PC_CUBE, opp(Z_POWER_CUBE_ZONE)), when=(WMATCH,),
    consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM), combine=REP),),
)
S("st.g23-1", "G23", rule_text("G23", "ROBOTS may not", "POWER CUBE ZONE."), "MUST_NOT", T_ROBOT,
  "remove POWER CUBES from opponent POWER CUBE ZONE", demand=["JUDGED"],
  object=[PC_CUBE, "zone.power-cube-zone:OPPONENT"], when=[WMATCH],
  consequence=("STATED", "FOUL per POWER CUBE removed"), rows=[G23])

G24 = req(
    "req.g24", "Strategies aimed at removing POWER CUBES from PLATES are prohibited", [RULES["G24"]],
    T_ROBOT, Must.MUST_NOT, involves=(PC_CUBE, T_PLATES), when=(WMATCH,),
    consequences=(tier(give(PEN_TECH, times=Times.PER_ITEM), combine=REP),),
)
S("st.g24-1", "G24", rule_text("G24", "Strategies aimed", "are prohibited."), "MUST_NOT", T_ROBOT,
  "remove POWER CUBES from PLATES", demand=["JUDGED"], object=[PC_CUBE, T_PLATES], when=[WMATCH],
  consequence=("STATED", "TECH FOUL per POWER CUBE removed"), rows=[G24])

G25 = req(
    "req.g25", "ROBOTS may not directly or transitively cause or prevent movement of PLATES", [RULES["G25"]],
    T_ROBOT, Must.MUST_NOT, involves=(T_PLATES,), when=(WMATCH,),
    allowance=(Excuse(all_of=(Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL)),),
    consequences=(
        tier(give(PEN_FOUL), give(PEN_TECH, times=Every(interval=D(5))), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED, Trigger.OTHER_STATED), stated="extended", combine=ADD, choice=True),
        tier(give(PEN_RED), if_any=(Trigger.REPEATED, Trigger.OTHER_STATED), stated="extended", combine=ADD, choice=True),
    ),
)
S("st.g25-1", "G25", rule_text("G25", "Except via the weight", "movement of PLATES."), "MUST_NOT", T_ROBOT,
  "cause or prevent movement of PLATES", demand=["JUDGED"], object=[T_PLATES],
  exceptions=[("EXCUSED", "momentary action resulting in minimal displacement")], when=[WMATCH],
  consequence=("STATED", "FOUL plus TECH FOUL every 5 s; repeated/extended escalates to cards."), rows=[G25])

# --- Section 7.5: AUTO Period Rules (A01-A05) ---
A01 = req(
    "req.a01", "During AUTO DRIVE TEAM members may not contact anything in front of STARTING LINES", [RULES["A01"]],
    T_DRIVE_TEAM, Must.MUST_NOT, involves=(own(Z_STARTING_LINE),), when=(P_AUTO,),
    allowance=(Allowance.SAFETY,),
    consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM), combine=REP),),
)
S("st.a01-1", "A01", rule_text("A01", "During AUTO,", "equipment safety."), "MUST_NOT", T_DRIVE_TEAM,
  "contact anything in front of STARTING LINES in AUTO", demand=["JUDGED"], object=["zone.starting-line:OWN"],
  exceptions=[("EXCUSED", "personal or equipment safety")], when=[P_AUTO],
  consequence=("STATED", "FOUL per item contacted."), rows=[A01])

A02 = req(
    "req.a02", "During AUTO DRIVE TEAMS may not interact with ROBOTS or OPERATOR CONSOLES", [RULES["A02"]],
    T_DRIVE_TEAM, Must.MUST_NOT, involves=(own(T_ROBOT), own(T_OP_CONSOLE), own(T_ESTOP)), when=(P_AUTO,),
    allowance=(Allowance.SAFETY,),
    consequences=(tier(give(PEN_FOUL), give(PEN_YELLOW), combine=REP),),
)
S("st.a02-1", "A02", rule_text("A02", "During AUTO,", "ROBOT safety."), "MUST_NOT", T_DRIVE_TEAM,
  "interact with ROBOTS or OPERATOR CONSOLES in AUTO", demand=["JUDGED"],
  object=["thing.robot:OWN", "thing.operator-console:OWN", "thing.estop:OWN"],
  exceptions=[("EXCUSED", "personal, console, or E-Stop safety")], when=[P_AUTO],
  consequence=("STATED", "FOUL and YELLOW CARD."), rows=[A02])

A03 = req(
    "req.a03", "During AUTO control devices worn or held by DRIVERS/HUMAN PLAYERS must be disconnected", [RULES["A03"]],
    T_DRIVERS_HPS, Must.MUST, involves=(own(T_OP_CONSOLE),), when=(P_AUTO,),
    consequences=(tier(give(PEN_FOUL), combine=REP),),
)
S("st.a03-1", "A03", rule_text("A03", "During AUTO,", "OPERATOR CONSOLE."), "MUST", T_DRIVERS_HPS,
  "disconnect worn or held control devices in AUTO", demand=["JUDGED"], object=["thing.operator-console:OWN"],
  when=[P_AUTO], consequence=("STATED", "FOUL."), rows=[A03])

A04 = req(
    "req.a04", "During AUTO no part of a ROBOT's BUMPERS may cross into opponent's side of FIELD", [RULES["A04"]],
    T_ROBOT, Must.MUST_NOT, when=(P_AUTO,),
    demands=(in_zone(T_BUMPERS, [opp(Z_ALLIANCE_HALF)], ZoneTest.PARTLY_IN),),
    consequences=(
        tier(give(PEN_FOUL), combine=REP),
        tier(give(PEN_TECH), if_any=(touches(T_ROBOT, [opp(T_ROBOT)], via=[PC_CUBE]),), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED,), combine=ADD, choice=True),
        tier(give(PEN_RED), if_any=(Trigger.REPEATED,), combine=ADD, choice=True),
    ),
)
S("st.a04-1", "A04", rule_text("A04", "During AUTO,", "side of the FIELD."), "MUST_NOT", T_ROBOT,
  "pass BUMPERS into opponent side of FIELD in AUTO", demand=["PLACE"],
  object=["thing.bumpers:OWN", "zone.alliance-half:OPPONENT"], when=[P_AUTO],
  consequence=("STATED", "FOUL; TECH FOUL if contact with opponent ROBOT; escalates to cards."), rows=[A04, Z_ALLIANCE_HALF])

A05 = req(
    "req.a05", "During AUTO DRIVE TEAMS may not contact any POWER CUBES", [RULES["A05"]],
    T_DRIVE_TEAM, Must.MUST_NOT, when=(P_AUTO,),
    demands=(touches(T_DRIVE_TEAM, [PC_CUBE]),),
    allowance=(Allowance.SAFETY,),
    consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM), combine=REP),),
)
S("st.a05-1", "A05", rule_text("A05", "During AUTO,", "personal safety."), "MUST_NOT", T_DRIVE_TEAM,
  "contact POWER CUBES in AUTO", demand=["CONTACT"], object=[PC_CUBE],
  exceptions=[("EXCUSED", "personal safety")], when=[P_AUTO],
  consequence=("STATED", "FOUL per POWER CUBE."), rows=[A05])

# --- Section 7.6: Human Action Rules (H01-H14) & T10 ---
H01 = req(
    "req.h01", "ROBOT shall be operated solely by DRIVERS and/or HUMAN PLAYERS of that Team", [RULES["H01"]],
    T_ROBOT, Must.MUST, involves=(own(T_DRIVERS_HPS),), when=(WMATCH,),
    consequences=(tier(give(PEN_DISABLE), combine=REP),),
)
S("st.h01-1", "H01", rule_text("H01", "A ROBOT shall be", "of that Team."), "MUST", T_ROBOT,
  "be operated solely by Team DRIVERS and HUMAN PLAYERS", demand=["JUDGED"], object=["thing.drivers-and-hps:OWN"],
  when=[WMATCH], consequence=("STATED", "Offending ROBOT will be DISABLED."), rows=[H01])

H02 = req(
    "req.h02", "During a MATCH DRIVE TEAMS may not use wireless devices receiving outside comms", [RULES["H02"]],
    T_DRIVE_TEAM, Must.MUST_NOT, when=(WMATCH,),
    consequences=(tier(give(PEN_YELLOW), combine=REP),),
)
S("st.h02-1", "H02", rule_text("H02", "During a MATCH,", "technology)."), "MUST_NOT", T_DRIVE_TEAM,
  "use outside wireless communication devices", demand=["JUDGED"], when=[WMATCH],
  consequence=("STATED", "YELLOW CARD."), rows=[H02])

H03 = req(
    "req.h03", "Teams may not interfere with any automated scoring hardware", [RULES["H03"]],
    T_DRIVE_TEAM, Must.MUST_NOT, involves=(T_ARCADE, own(T_VAULT)), when=(WMATCH,),
    consequences=(tier(give(PEN_RED, whom=Whom.VIOLATING_ALLIANCE), combine=REP),),
)
S("st.h03-1", "H03", rule_text("H03", "Teams may not", "scoring hardware."), "MUST_NOT", T_DRIVE_TEAM,
  "interfere with automated scoring hardware", demand=["JUDGED"], object=[T_ARCADE, "thing.vault:OWN"],
  when=[WMATCH], consequence=("STATED", "RED CARD for the ALLIANCE."), rows=[H03])

H04 = req(
    "req.h04", "Only DRIVE TEAMS for the current MATCH are allowed in ALLIANCE STATIONS or PORTALS", [RULES["H04"]],
    T_DRIVE_TEAM, Must.MUST, involves=(own(Z_ALLIANCE_STATION), own(Z_PORTAL)), when=(MSTART, WMATCH),
    consequences=(tier(give(PEN_HELD), combine=REP),),
)
S("st.h04-1", "H04", rule_text("H04", "Only DRIVE TEAMS", "or PORTALS."), "MUST", T_DRIVE_TEAM,
  "restrict ALLIANCE STATION and PORTAL access to current MATCH DRIVE TEAMS", demand=["JUDGED"],
  object=["zone.alliance-station:OWN", "zone.portal:OWN"], when=[MSTART, WMATCH],
  consequence=("STATED", "MATCH will not start until corrected."), rows=[H04])

H05 = req(
    "req.h05", "DRIVE TEAMS must wear proper identification buttons while in the ARCADE", [RULES["H05"]],
    T_DRIVE_TEAM, Must.MUST, involves=(T_ARCADE,), when=(MSTART, WMATCH),
    consequences=(tier(give(PEN_HELD), combine=REP),),
)
S("st.h05-1", "H05", rule_text("H05", "DRIVE TEAMS must wear", "in the ARCADE."), "MUST", T_DRIVE_TEAM,
  "wear proper identification in ARCADE", demand=["JUDGED"], object=[T_ARCADE], when=[MSTART, WMATCH],
  consequence=("STATED", "MATCH held until corrected; non-displaying leave ARCADE."), rows=[H05])

H06 = req(
    "req.h06", "DRIVE TEAM members may not contact anything outside their starting zone during MATCH", [RULES["H06"]],
    T_DRIVE_TEAM, Must.MUST_NOT, involves=(own(Z_ALLIANCE_STATION), own(Z_PORTAL), own(Z_TECH_AREA)), when=(WMATCH,),
    allowance=(
        Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL)),
        Allowance.SAFETY,
    ),
    consequences=(
        tier(give(PEN_FOUL), combine=REP),
        tier(give(PEN_RED), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP),
    ),
)
S("st.h06-1", "H06", rule_text("H06", "DRIVE TEAM members", "during the MATCH."), "MUST_NOT", T_DRIVE_TEAM,
  "contact anything outside starting zone during MATCH", demand=["JUDGED"],
  object=["zone.alliance-station:OWN", "zone.portal:OWN", "zone.technician-area:OWN"],
  exceptions=[("EXCUSED", "inadvertent, momentary, and inconsequential; or safety")], when=[WMATCH],
  consequence=("STATED", "FOUL. If strategic, RED CARD."), rows=[H06])

H07 = req(
    "req.h07", "Only permitted DRIVE TEAM equipment may be brought to ARCADE and used during MATCH", [RULES["H07"]],
    T_DRIVE_TEAM, Must.MUST, involves=(own(T_OP_CONSOLE), T_ARCADE), when=(MSTART, WMATCH),
    consequences=(
        tier(give(PEN_HELD), when=(MSTART,), combine=REP),
        tier(give(PEN_YELLOW), when=(WMATCH,), combine=REP),
    ),
)
S("st.h07-1", "H07", rule_text("H07", "The only equipment", "is listed below."), "MUST", T_DRIVE_TEAM,
  "bring and use only permitted equipment in ARCADE", demand=["JUDGED"],
  object=["thing.operator-console:OWN", T_ARCADE], when=[MSTART, WMATCH],
  consequence=("STATED", "MATCH held before start; YELLOW CARD if used inappropriately in MATCH."), rows=[H07])

H08 = req(
    "req.h08", "Restricted-area team members (e.g. TECHNICIAN) may not coach or signal during MATCH", [RULES["H08"]],
    T_TECH, Must.MUST_NOT, when=(WMATCH,),
    allowance=(Allowance.INCONSEQUENTIAL, Allowance.SAFETY),
    consequences=(tier(give(PEN_YELLOW), combine=REP),),
)
S("st.h08-1", "H08", rule_text("H08", "Team members", "during the MATCH."), "MUST_NOT", T_TECH,
  "coach or use signaling devices during MATCH", demand=["JUDGED"],
  exceptions=[("EXCUSED", "inconsequential or safety")], when=[WMATCH],
  consequence=("STATED", "YELLOW CARD"), rows=[H08])

H09 = req(
    "req.h09", "Teams may not modify POWER CUBES in any way", [RULES["H09"]],
    T_DRIVE_TEAM, Must.MUST_NOT, involves=(PC_CUBE,), when=(ALWAYS,),
    consequences=(tier(give(PEN_RED), combine=REP),),
)
S("st.h09-1", "H09", rule_text("H09", "Teams may not", "in any way."), "MUST_NOT", T_DRIVE_TEAM,
  "modify POWER CUBES", demand=["JUDGED"], object=[PC_CUBE], when=[ALWAYS],
  consequence=("STATED", "RED CARD."), rows=[H09])

H10 = req(
    "req.h10", "Teams may not sit or stand on POWER CUBES", [RULES["H10"]],
    T_DRIVE_TEAM, Must.MUST_NOT, when=(ALWAYS,),
    demands=(touches(T_DRIVE_TEAM, [PC_CUBE], support=Support.SOME),),
    consequences=(
        tier(give(PEN_WARN), combine=REP),
        tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED, Trigger.EGREGIOUS), combine=ADD, choice=True),
        tier(give(PEN_RED), if_any=(Trigger.REPEATED, Trigger.EGREGIOUS), combine=ADD, choice=True),
    ),
)
S("st.h10-1", "H10", rule_text("H10", "Teams may not", "POWER CUBES."), "MUST_NOT", T_DRIVE_TEAM,
  "sit or stand on POWER CUBES", demand=["SUPPORT"], object=[PC_CUBE], when=[ALWAYS],
  consequence=("STATED", "Discussed; escalates to YELLOW or RED CARDS."), rows=[H10])

H11 = req(
    "req.h11", "During a MATCH COACHES may not touch POWER CUBES unless for safety", [RULES["H11"]],
    T_COACH, Must.MUST_NOT, when=(WMATCH,),
    demands=(touches(T_COACH, [PC_CUBE]),),
    allowance=(Allowance.SAFETY,),
    consequences=(tier(give(PEN_TECH, times=Times.PER_ITEM), combine=REP),),
)
S("st.h11-1", "H11", rule_text("H11", "During a MATCH,", "safety purposes."), "MUST_NOT", T_COACH,
  "touch POWER CUBES during MATCH", demand=["CONTACT"], object=[PC_CUBE],
  exceptions=[("EXCUSED", "safety purposes")], when=[WMATCH],
  consequence=("STATED", "TECH FOUL per instance."), rows=[H11])

H12 = req(
    "req.h12", "During a MATCH COACHES may not touch any component of the VAULT unless for safety", [RULES["H12"]],
    T_COACH, Must.MUST_NOT, when=(WMATCH,),
    demands=(touches(T_COACH, [own(T_VAULT)]),),
    allowance=(Allowance.SAFETY,),
    consequences=(tier(give(PEN_TECH, times=Times.PER_ITEM), combine=REP),),
)
S("st.h12-1", "H12", rule_text("H12", "During a MATCH,", "safety purposes."), "MUST_NOT", T_COACH,
  "touch VAULT during MATCH", demand=["CONTACT"], object=["thing.vault:OWN"],
  exceptions=[("EXCUSED", "safety purposes")], when=[WMATCH],
  consequence=("STATED", "TECH FOUL per instance"), rows=[H12])

H13 = req(
    "req.h13", "POWER CUBES may only enter FIELD during TELEOP by DRIVER/HP through PORTAL or RETURN", [RULES["H13"]],
    T_DRIVE_TEAM, Must.ONLY_THESE, among=(PC_CUBE,), involves=(R_PORTAL_OUT, R_RETURN_OUT),
    when=(P_TELEOP,),
    consequences=(
        tier(give(PEN_FOUL, times=Times.PER_ITEM), combine=REP),
        tier(give(PEN_RED), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP),
    ),
)
S("st.h13-1", "H13", rule_text("H13", "DRIVE TEAMS may only", "or the RETURN"), "ONLY_THESE", T_DRIVE_TEAM,
  "introduce POWER CUBES only via PORTAL or RETURN in TELEOP", among=[PC_CUBE],
  object=["route.portal-out:OWN", "route.return-out:OWN"], when=[P_TELEOP],
  consequence=("STATED", "FOUL per POWER CUBE. If strategic, RED CARD."), rows=[H13])

H14 = req(
    "req.h14", "POWER CUBES may not be removed from the VAULT", [RULES["H14"]],
    T_DRIVE_TEAM, Must.MUST_NOT, involves=(PC_CUBE, own(T_VAULT)), when=(WMATCH,),
    consequences=(
        tier(give(PEN_FOUL), combine=REP),
        tier(give(PEN_RED), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP),
    ),
)
S("st.h14-1", "H14", rule_text("H14", "POWER CUBES may not", "the VAULT."), "MUST_NOT", T_DRIVE_TEAM,
  "remove POWER CUBES from VAULT", demand=["JUDGED"], object=[PC_CUBE, "thing.vault:OWN"], when=[WMATCH],
  consequence=("STATED", "FOUL. If strategic, RED CARD."), rows=[H14])

T10 = req(
    "req.t10", "Pit Crew members may not be in the ALLIANCE STATION or PORTAL during a MATCH", [RULES["T10"]],
    T_PIT_CREW, Must.MUST_NOT, when=(MSTART, WMATCH),
    demands=(in_zone(T_PIT_CREW, [own(Z_ALLIANCE_STATION), own(Z_PORTAL)], ZoneTest.PARTLY_IN),),
    consequences=(tier(give(PEN_HELD), combine=REP),),
)
S("st.t10-1", "T10", rule_text("T10", "Pit Crew members", "during a MATCH."), "MUST_NOT", T_PIT_CREW,
  "be in ALLIANCE STATION or PORTAL during MATCH", demand=["PLACE"],
  object=["zone.alliance-station:OWN", "zone.portal:OWN"], when=[MSTART, WMATCH],
  consequence=("STATED", "MATCH will not start until corrected."), rows=[T10, T_PIT_CREW])


# =====================================================================================================================
# PASS 7 (PART B1): Section 8.2-8.6 & Section 9 (R01-R15, R23-R37, I01)
# =====================================================================================================================
# --- Section 8.2: General ROBOT Design (R01-R05; R04 already entered with G05) ---
R01_REQ = req(
    "req.r01", "ROBOT (excluding BUMPERS) must have a fixed, non-articulated FRAME PERIMETER in BUMPER ZONE",
    [RULES["R01"]], T_ROBOT_NO_BUMPERS, Must.MUST, involves=(own(T_FRAME_PERIM), own(Z_BUMPER_ZONE)),
    when=(INSPECT, WMATCH), judged_by=INSP,
)
R01_MINOR = lim(
    "limit.r01-minor-protrusion", "Minor protrusions excluded from FRAME PERIMETER at most 1/4 in.",
    [RULES["R01"]], T_MINOR_PROTRUSION, Measure.EXTENSION, most=L(Fraction(1, 4)), reference=own(T_FRAME_PERIM),
    when=(INSPECT,), judged_by=INSP,
)
S("st.r01-1", "R01", rule_text("R01", "The ROBOT (excluding BUMPERS)", "of the ROBOT."), "MUST", T_ROBOT_NO_BUMPERS,
  "have fixed FRAME PERIMETER within BUMPER ZONE", demand=["JUDGED"],
  object=["thing.frame-perimeter:OWN", "zone.bumper-zone:OWN"], when=[INSPECT, WMATCH],
  consequence=("NONE", ""), rows=[R01_REQ, T_FRAME_PERIM, T_ROBOT_NO_BUMPERS])
S("st.r01-2", "R01", "Minor protrusions no greater than ¼ in. (~6.3 mm)", "IS", T_MINOR_PROTRUSION,
  "minor protrusion extension at most 1/4 in.", measure="EXTENSION", number=num(None, "1/4", "in"),
  object=["thing.frame-perimeter:OWN"], when=[INSPECT], consequence=("NONE", ""), rows=[R01_MINOR, T_MINOR_PROTRUSION])

R02_LIM = lim(
    "limit.r02", "No part of ROBOT extends outside FRAME PERIMETER at MATCH start (except BUMPERS & minor protrusions)",
    [RULES["R02"]], T_ROBOT, Measure.EXTENSION, most=L(0), reference=own(T_FRAME_PERIM),
    excludes=(own(T_BUMPERS), own(T_MINOR_PROTRUSION)), when=(MSTART,), judged_by=INSP,
)
S("st.r02-1", "R02", rule_text("R02", "In the STARTING CONFIGURATION", "cable ties, etc."), "MUST_NOT", T_ROBOT,
  "extend outside FRAME PERIMETER at MATCH start", measure="EXTENSION", number=num(None, "0", "in"),
  object=["thing.frame-perimeter:OWN", "thing.bumpers:OWN", "thing.minor-protrusion:OWN"],
  when=[MSTART], consequence=("NONE", ""), rows=[R02_LIM])

R03_W = lim(
    "limit.r03-width", "STARTING CONFIGURATION ROBOT width (excluding BUMPERS) at most 33 in.",
    [RULES["R03"]], T_ROBOT_NO_BUMPERS, Measure.WIDTH, most=L(33), excludes=(own(T_MINOR_PROTRUSION),),
    when=(MSTART,), judged_by=INSP,
)
R03_D = lim(
    "limit.r03-depth", "STARTING CONFIGURATION ROBOT depth (excluding BUMPERS) at most 28 in.",
    [RULES["R03"]], T_ROBOT_NO_BUMPERS, Measure.DEPTH, most=L(28), excludes=(own(T_MINOR_PROTRUSION),),
    when=(MSTART,), judged_by=INSP,
)
R03_H = lim(
    "limit.r03-height", "STARTING CONFIGURATION ROBOT height (excluding BUMPERS) at most 55 in.",
    [RULES["R03"]], T_ROBOT, Measure.HEIGHT, most=L(55), excludes=(own(T_BUMPERS),),
    when=(MSTART,), judged_by=INSP,
)
S("st.r03-1", "R03", "In the STARTING CONFIGURATION, the maximum ROBOT size (excluding BUMPERS) must be constrained to a volume of 33 in. by 28 in. by 55 in. tall",
  "MUST", T_ROBOT, "fit within 33 in. by 28 in. by 55 in. tall at MATCH start",
  measure="HEIGHT", number=num(None, "55", "in"), object=["thing.robot-excluding-bumpers:OWN", "thing.bumpers:OWN"],
  when=[MSTART], consequence=("NONE", ""), rows=[R03_W, R03_D, R03_H])

R05_MASS = lim(
    "limit.r05-mass", "ROBOT weight must not exceed 120 lbs (excluding BUMPERS and battery/connector)",
    [RULES["R05"]], T_ROBOT, Measure.MASS, most=M(120), excludes=(own(T_BUMPERS), own(T_BATTERY)),
    when=(INSPECT,), judged_by=INSP,
)
R05_LEAD = lim(
    "limit.r05-b-cable", "Excluded battery connector cable at most 12 in. per leg",
    [RULES["R05"]], T_BATT_CONN, Measure.LENGTH, most=L(12), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP,
)
S("st.r05-1", "R05", "The ROBOT weight must not exceed 120 lbs.", "MUST", T_ROBOT,
  "weigh at most 120 lb", measure="MASS", number=num(None, "120", "lb"),
  object=["thing.bumpers:OWN", "thing.battery:OWN"], when=[INSPECT], consequence=("NONE", ""), rows=[R05_MASS])
S("st.r05-b-1", "R05", "including no more than 12 in. (~30 cm) of cable per leg", "MUST", T_BATT_CONN,
  "battery cable at most 12 in. per leg", item="B", measure="LENGTH", number=num(None, "12", "in"),
  when=[INSPECT], consequence=("NONE", ""), rows=[R05_LEAD, T_BATT_CONN])

# --- Section 8.3: ROBOT Safety & Damage Prevention (R06-R10) ---
for _rk, _lbl, _must, _act, _qstart, _qend in (
    ("R06", "Traction devices must not have surface features that could damage ARCADE", Must.MUST_NOT,
     "have damaging surface features on traction devices", "Traction devices", "the ARCADE."),
    ("R07", "Protrusions and exposed surfaces shall not pose hazards to ARCADE or people", Must.MUST_NOT,
     "pose hazards via protrusions or exposed surfaces", "Protrusions from", "or people."),
    ("R08", "ROBOT parts shall not be hazardous, unsafe, or interfere with other ROBOTS", Must.MUST_NOT,
     "use hazardous materials or unsafe/interfering parts", "ROBOT parts", "other ROBOTS."),
    ("R09", "ROBOTS must allow removal of POWER CUBES and ROBOT from FIELD while DISABLED", Must.MUST,
     "allow removal while DISABLED and powered off", "ROBOTS must allow", "powered off."),
    ("R10", "Lubricants may be used only inside ROBOT and must not contaminate ARCADE or ROBOTS", Must.MUST_NOT,
     "contaminate ARCADE or other ROBOTS with lubricants", "Lubricants may be", "other ROBOTS."),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], T_ROBOT, _must, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qstart, _qend),
      "MUST" if _must == Must.MUST else "MUST_NOT", T_ROBOT, _act, demand=["JUDGED"],
      when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[_r])

# --- Section 8.4: Budget Constraints & Fabrication Schedule (R11-R15; R16-R22 OUT_EVENT) ---
R11_COST = lim(
    "limit.r11-total-cost", "Total cost of all non-KOP items on ROBOT ($5+ each) must not exceed $4000 USD",
    [RULES["R11"]], T_ROBOT, Measure.COST, most=Money(4000), when=(INSPECT,), judged_by=INSP,
)
S("st.r11-1", "R11", "The total cost of all items on the ROBOT shall not exceed $4000 USD.", "MUST", T_ROBOT,
  "total cost at most $4000 USD", measure="COST", number=num(None, "4000", "USD"),
  exceptions=[("LEFT_OUT", "individual items < $5 USD and KOP items")],
  when=[INSPECT], consequence=("NONE", ""), rows=[R11_COST])

R12_COST = lim(
    "limit.r12-item-cost", "No individual non-KOP item shall have a value exceeding $500 USD",
    [RULES["R12"]], T_COMPONENT, Measure.COST, most=Money(500), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP,
)
S("st.r12-1", "R12", "No individual, non-KOP item shall have a value that exceeds $500 USD.", "MUST", T_COMPONENT,
  "individual non-KOP item cost at most $500 USD", measure="COST", number=num(None, "500", "USD"),
  when=[INSPECT], consequence=("NONE", ""), rows=[R12_COST])

R13_REQ = req(
    "req.r13", "CAW cost of each non-KOP item must be calculated using fair market value", [RULES["R13"]],
    T_COMPONENT, Must.MUST, when=(INSPECT,), judged_by=INSP,
)
S("st.r13-1", "R13", rule_text("R13", "The CAW cost", "and shipping."), "MUST", T_COMPONENT,
  "calculate CAW cost by fair market value", demand=["JUDGED"], when=[INSPECT], consequence=("NONE", ""), rows=[R13_REQ])

R14_REQ = req(
    "req.r14", "Physical ROBOT elements created before Kickoff are not permitted (with exceptions A-D)", [RULES["R14"]],
    T_ROBOT, Must.MUST_NOT, excludes=(own(T_OP_CONSOLE), own(T_BUMPERS), own(T_BATTERY)),
    when=(INSPECT,), judged_by=INSP,
)
S("st.r14-1", "R14", rule_text("R14", "Physical ROBOT elements", "not permitted."), "MUST_NOT", T_ROBOT,
  "use physical ROBOT elements created before Kickoff", demand=["JUDGED"],
  object=["thing.operator-console:OWN", "thing.bumpers:OWN", "thing.battery:OWN"],
  when=[INSPECT], consequence=("NONE", ""), rows=[R14_REQ])

R15_REQ = req(
    "req.r15", "Pre-Kickoff software and designs only permitted if publicly available before Kickoff", [RULES["R15"]],
    T_ROBOT, Must.MUST, when=(INSPECT,), judged_by=INSP,
)
S("st.r15-1", "R15", rule_text("R15", "Software and mechanical", "prior to Kickoff."), "MUST", T_ROBOT,
  "use only publicly available pre-Kickoff software/designs", demand=["JUDGED"],
  when=[INSPECT], consequence=("NONE", ""), rows=[R15_REQ])

# --- Section 8.5: BUMPER Rules (R23-R32) ---
R23_CORNER = lim(
    "limit.r23-corner-coverage", "At least 6 in. of BUMPER on each side of each outside corner",
    [RULES["R23"]], T_BUMPERS, Measure.LENGTH, least=L(6), per=(Per.EACH_ITEM,), when=(INSPECT, WMATCH), judged_by=INSP,
)
R23_GAP = lim(
    "limit.r23-corner-gap", "BUMPER must extend to within 1/4 in. of each FRAME PERIMETER corner",
    [RULES["R23"]], T_BUMPERS, Measure.DISTANCE, most=L(Fraction(1, 4)), reference=own(T_FRAME_PERIM),
    per=(Per.EACH_ITEM,), when=(INSPECT, WMATCH), judged_by=INSP,
)
S("st.r23-1", "R23", "at least 6 in. (~16 cm) of BUMPER must be placed on each side of each outside corner",
  "MUST", T_BUMPERS, "cover at least 6 in. on each side of outside corners", measure="LENGTH",
  number=num("6", None, "in"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R23_CORNER, T_BUMPERS])
S("st.r23-2", "R23", "and must extend to within ¼ in. of the FRAME PERIMETER corner.",
  "MUST", T_BUMPERS, "extend within 1/4 in. of corner", measure="DISTANCE",
  number=num(None, "1/4", "in"), object=["thing.frame-perimeter:OWN"], when=[INSPECT, WMATCH],
  consequence=("NONE", ""), rows=[R23_GAP])

R24_TOP = lim(
    "limit.r24-top", "BUMPERS top height within BUMPER ZONE (at most 7 1/2 in. above floor)",
    [RULES["R24"]], T_BUMPERS, Measure.TOP_ABOVE, most=L(Fraction(15, 2)), reference=T_CARPET,
    when=(INSPECT, WMATCH), judged_by=INSP,
)
R24_BOT = lim(
    "limit.r24-bottom", "BUMPERS bottom height within BUMPER ZONE (at least 0 in. above floor)",
    [RULES["R24"]], T_BUMPERS, Measure.BOTTOM_ABOVE, least=L(0), reference=T_CARPET,
    when=(INSPECT, WMATCH), judged_by=INSP,
)
S("st.r24-1", "R24", rule_text("R24", "BUMPERS must be located", "a flat floor."), "MUST", T_BUMPERS,
  "stay within BUMPER ZONE (0 to 7 1/2 in. above floor)", measure="TOP_ABOVE",
  number=num(None, "7 1/2", "in"), object=[T_CARPET, "zone.bumper-zone:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R24_TOP, R24_BOT, Z_BUMPER_ZONE])

R25_REQ = req("req.r25", "BUMPERS must not be articulated relative to FRAME PERIMETER", [RULES["R25"]],
              T_BUMPERS, Must.MUST_NOT, involves=(own(T_FRAME_PERIM),), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r25-1", "R25", rule_text("R25", "BUMPERS must not", "PERIMETER)."), "MUST_NOT", T_BUMPERS,
  "be articulated relative to FRAME PERIMETER", demand=["JUDGED"], object=["thing.frame-perimeter:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R25_REQ])

R26_REQ = req("req.r26", "BUMPERS must be designed for quick and easy installation and removal", [RULES["R26"]],
              T_BUMPERS, Must.MUST, when=(INSPECT,), judged_by=INSP)
S("st.r26-1", "R26", rule_text("R26", "BUMPERS (the entire", "and weighing."), "MUST", T_BUMPERS,
  "allow quick installation and removal", demand=["JUDGED"], when=[INSPECT], consequence=("NONE", ""), rows=[R26_REQ])

R27_REQ = req("req.r27", "ROBOT must display Red or Blue BUMPERS with only permitted markings", [RULES["R27"]],
              T_BUMPERS, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r27-1", "R27", rule_text("R27", "Each ROBOT must be", "are prohibited:"), "MUST", T_BUMPERS,
  "display alliance color with only permitted markings", demand=["JUDGED"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R27_REQ])

T_TEAM_NUM = thing("thing.team-number", "BUMPER Team number", [RULES["R28"]], ThingKind.ROBOT_PART,
                   belongs=Belonging.EACH_ROBOT, part_of=[T_BUMPERS], term=NS)
R28_H = lim("limit.r28-height", "Team number numerals at least 4 in. high", [RULES["R28"]],
            T_TEAM_NUM, Measure.HEIGHT, least=L(4), per=(Per.EACH_ITEM,), when=(INSPECT, WMATCH), judged_by=INSP)
R28_W = lim("limit.r28-stroke", "Team number stroke width at least 1/2 in.", [RULES["R28"]],
            T_TEAM_NUM, Measure.WIDTH, least=L(Fraction(1, 2)), per=(Per.EACH_ITEM,), when=(INSPECT, WMATCH), judged_by=INSP)
R28_REQ = req("req.r28", "Team numbers clearly visible on BUMPERS, not wrapping <160 deg corners, no icons", [RULES["R28"]],
              T_TEAM_NUM, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r28-a-1", "R28", "consist of Arabic numerals at least 4 in. (~11 cm) high, at least ½ in. (~12.7 mm) in stroke width",
  "MUST", T_TEAM_NUM, "numerals at least 4 in. high and 1/2 in. stroke", item="A", measure="HEIGHT",
  number=num("4", None, "in"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R28_H, R28_W, R28_REQ, T_TEAM_NUM])

R29_MASS = lim("limit.r29-bumper-mass", "Each set of BUMPERS must weigh no more than 20 lbs", [RULES["R29"]],
               T_BUMPERS, Measure.MASS, most=M(20), when=(INSPECT,), judged_by=INSP)
S("st.r29-1", "R29", "Each set of BUMPERS (including any fasteners and/or structures that attach them to the ROBOT) must weigh no more than 20 lbs",
  "MUST", T_BUMPERS, "weigh at most 20 lb", measure="MASS", number=num(None, "20", "lb"),
  when=[INSPECT], consequence=("NONE", ""), rows=[R29_MASS])

T_BUMPER_WOOD = thing("thing.bumper-backing", "BUMPER wood backing", [RULES["R30"]], ThingKind.ROBOT_PART,
                      belongs=Belonging.EACH_ROBOT, part_of=[T_BUMPERS], term=NS)
T_BUMPER_NOODLE = thing("thing.bumper-noodle", "BUMPER pool noodle cushion", [RULES["R30"]], ThingKind.ROBOT_PART,
                        belongs=Belonging.EACH_ROBOT, part_of=[T_BUMPERS], term=NS)
R30_WOOD_H = lim("limit.r30-a-height", "BUMPER wood backing height 5 in. +/- 1/2 in.", [RULES["R30"]],
                 T_BUMPER_WOOD, Measure.HEIGHT, least=L(Fraction(9, 2)), most=L(Fraction(11, 2)),
                 per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R30_HARD_EXT = lim("limit.r30-b-hard-ext", "Hard BUMPER parts extend at most 1 in. beyond FRAME PERIMETER", [RULES["R30"]],
                   T_BUMPER_WOOD, Measure.EXTENSION, most=L(1), reference=own(T_FRAME_PERIM),
                   excludes=(own(T_MINOR_PROTRUSION),), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R30_NOODLE_EXT = lim("limit.r30-c-noodle-ext", "Pool noodle cushion extends at most 2 1/2 in. beyond plywood", [RULES["R30"]],
                     T_BUMPER_NOODLE, Measure.EXTENSION, most=L(Fraction(5, 2)), reference=own(T_BUMPER_WOOD),
                     per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R30_REQ = req("req.r30", "BUMPER construction: 3/4 in. wood, pair of 2.5 in. noodles, rugged solid cloth, rigid mount",
              [RULES["R30"]], T_BUMPERS, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r30-a-1", "R30", "be backed by ¾ in. (nominal) thick (~19mm) by 5 in. ± ½ in. (~127 mm ± 12.7 mm) tall plywood or solid, robust wood.",
  "MUST", T_BUMPER_WOOD, "be 5 in. +/- 1/2 in. tall wood backing", item="A", measure="HEIGHT",
  number=num("4 1/2", "5 1/2", "in"), when=[INSPECT], consequence=("NONE", ""), rows=[R30_WOOD_H, R30_REQ, T_BUMPER_WOOD])
S("st.r30-b-1", "R30", "hard BUMPER parts allowed per R30-A, R30-E, R30-F, and R30-G must not extend more than 1 in. (~25 mm) beyond the FRAME PERIMETER",
  "MUST_NOT", T_BUMPER_WOOD, "extend more than 1 in. beyond FRAME PERIMETER", item="B", measure="EXTENSION",
  number=num(None, "1", "in"), object=["thing.frame-perimeter:OWN"], when=[INSPECT], consequence=("NONE", ""), rows=[R30_HARD_EXT])
S("st.r30-c-1", "R30", "Cushion material may extend up to 2½ in. (~63 mm) beyond the end of the plywood",
  "MUST", T_BUMPER_NOODLE, "extend at most 2 1/2 in. beyond plywood", item="C", measure="EXTENSION",
  number=num(None, "2 1/2", "in"), object=["thing.bumper-backing:OWN"], when=[INSPECT], consequence=("NONE", ""),
  rows=[R30_NOODLE_EXT, T_BUMPER_NOODLE])

R31_REQ = req("req.r31", "Corner joints between BUMPERS must be filled with pool noodle material", [RULES["R31"]],
              T_BUMPERS, Must.MUST, involves=(own(T_BUMPER_NOODLE),), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r31-1", "R31", "Corner joints between BUMPERS must be filled with pool noodle material.", "MUST", T_BUMPERS,
  "fill corner joints with pool noodle material", demand=["JUDGED"], object=["thing.bumper-noodle:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R31_REQ])

R32_END = lim("limit.r32-end-backing", "At least 1/2 in. at each end of BUMPER wood segment backed by FRAME PERIMETER",
              [RULES["R32"]], T_BUMPER_WOOD, Measure.LENGTH, least=L(Fraction(1, 2)), per=(Per.EACH_ITEM,),
              when=(INSPECT,), judged_by=INSP)
R32_GAP = lim("limit.r32-gap", "Gap between BUMPER backing and frame at most 1/4 in. deep when >8 in. wide",
              [RULES["R32"]], T_BUMPER_WOOD, Measure.DISTANCE, most=L(Fraction(1, 4)), reference=own(T_FRAME_PERIM),
              conditions=(meas(T_BUMPER_WOOD, Measure.WIDTH, least=L(8), edges=Edges.BREAKS),),
              per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
S("st.r32-1", "R32", "a minimum of ½ in. (~12.7 mm) at each end of each BUMPER wood segment must be backed by the FRAME PERIMETER",
  "MUST", T_BUMPER_WOOD, "at least 1/2 in. backed at each end", measure="LENGTH", number=num("1/2", None, "in"),
  when=[INSPECT], consequence=("NONE", ""), rows=[R32_END])
S("st.r32-2", "R32", "any gap between the backing material and the frame: A. must not be greater than ¼ in. (~6 mm) deep, or B. not more than 8 in. (~20 cm) wide",
  "MUST_NOT", T_BUMPER_WOOD, "gap > 1/4 in. deep and > 8 in. wide", measure="DISTANCE", number=num(None, "1/4", "in"),
  object=["thing.frame-perimeter:OWN"], when=[INSPECT], consequence=("NONE", ""), rows=[R32_GAP])

# --- Section 8.6: Motors & Actuators (R33-R37) ---
# Table 8-1 Motor allowances (loop over find_table rows)
_T81_SHORT = {16: "PWM COTS servo", 17: "Motor integral to COTS sensor"}
T_MOTOR_LIST: list[Thing] = []
for _idx, _row in enumerate(find_table(MANUAL_MD, "Table 8-1")["rows"][1:], 1):
    _mname = _T81_SHORT.get(_idx, _row["values"][0])
    _mt = thing(f"thing.motor-{_idx}-{slug(_mname)[:36]}", _mname, [RULES["R33"], TBL_8_1],
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
    T_MOTOR_LIST.append(_mt)
    S(f"st.table-8-1-{_idx}", "Table 8-1", _row["quote"], "IS", _mt, "permitted motor/actuator", rows=[_mt])

R33_SERVO_COST = lim(
    "limit.r33-servo-cost", "PWM COTS servo retail cost less than $75 USD", [RULES["R33"], TBL_8_1],
    T_MOTOR_LIST[15], Measure.COST, most=Money(75), edges=Edges.BREAKS, per=(Per.EACH_ITEM,),
    when=(INSPECT,), judged_by=INSP,
)
R33_ALLOW = req(
    "req.r33", "Only motors and actuators listed in Table 8-1 are permitted on 2018 ROBOTS",
    [RULES["R33"], TBL_8_1], T_ROBOT, Must.ONLY_THESE, among=(T_ACTUATOR,),
    involves=tuple(own(m) for m in T_MOTOR_LIST), when=(INSPECT, WMATCH), judged_by=INSP,
)
S("st.r33-1", "R33", "The only motors and actuators permitted on 2018 ROBOTS include the following (in any quantity):",
  "ONLY_THESE", T_ROBOT, "use only Table 8-1 motors and actuators", among=[T_ACTUATOR],
  object=[f"{m.id}:OWN" for m in T_MOTOR_LIST], when=[INSPECT, WMATCH], consequence=("NONE", ""),
  rows=[R33_ALLOW, R33_SERVO_COST, T_ACTUATOR])

R34_REQ = req(
    "req.r34", "Motors, servos, and electric solenoids shall not be modified except per R34 A-F",
    [RULES["R34"]], T_ACTUATOR, Must.MUST_NOT, when=(INSPECT, WMATCH), judged_by=INSP,
)
S("st.r34-1", "R34", "Motors, servos, and electric solenoids used on the ROBOT shall not be modified in any way, except as follows:",
  "MUST_NOT", T_ACTUATOR, "be modified except per R34 A-F", demand=["JUDGED"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R34_REQ])

R35_ALLOW = req(
    "req.r35", "Only listed motor controllers, relay modules, and PCMs permitted as power regulating devices",
    [RULES["R35"]], T_ROBOT, Must.ONLY_THESE, among=(T_MOTOR_CTRL, T_RELAY_MOD, T_PCM),
    involves=(own(T_MOTOR_CTRL), own(T_RELAY_MOD), own(T_PCM)), when=(INSPECT, WMATCH), judged_by=INSP,
)
S("st.r35-1", "R35", "The only power regulating devices for actuators permitted on the ROBOT include:",
  "ONLY_THESE", T_ROBOT, "use only R35 power regulating devices", among=[T_MOTOR_CTRL, T_RELAY_MOD, T_PCM],
  object=["thing.motor-controller:OWN", "thing.relay-module:OWN", "thing.pcm:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R35_ALLOW, T_MOTOR_CTRL, T_RELAY_MOD, T_PCM])

R36_DEFAULT = lim(
    "limit.r36-default", "Each power regulating device controls at most 1 electrical load unless Table 8-2 notes otherwise",
    [RULES["R36"], TBL_8_2], T_ACTUATOR, Measure.COUNT, most=C(1), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP,
)
R36_REQ = req(
    "req.r36", "Each power regulating device may control electrical loads only per Table 8-2",
    [RULES["R36"], TBL_8_2], T_ROBOT, Must.MUST, involves=(own(T_MOTOR_CTRL), own(T_RELAY_MOD), own(T_PCM), own(T_PCM_CH)),
    when=(INSPECT, WMATCH), judged_by=INSP,
)
S("st.r36-1", "R36", "Each power regulating device may control electrical loads per Table 8-2. Unless otherwise noted, each power regulating device shall control one and only one electrical load.",
  "MUST", T_ACTUATOR, "at most 1 electrical load per power regulating device (Table 8-2)",
  measure="COUNT", number=num(None, "1", "items"), object=["thing.motor-controller:OWN", "thing.relay-module:OWN", "thing.pcm:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R36_DEFAULT, R36_REQ])
for _idx, _row in enumerate(find_table(MANUAL_MD, "Table 8-2")["rows"][1:], 1):
    S(f"st.table-8-2-{_idx}", "Table 8-2", _row["quote"], "IS", T_ROBOT, "Table 8-2 load allotment",
      rows=[R36_REQ] + ([T_PCM_CH] if _idx == 5 else []))

R37_REQ = req(
    "req.r37", "Servos must be connected only to roboRIO PWM, WCP Spartan Sensor Board PWM, or REV Servo Power Module",
    [RULES["R37"]], T_ACTUATOR, Must.MUST, involves=(own(T_ROBORIO),), when=(INSPECT, WMATCH), judged_by=INSP,
)
S("st.r37-1", "R37", "Servos must be connected to, and only to, one of the following:", "MUST", T_ACTUATOR,
  "connect servos only to permitted PWM/power sources", demand=["JUDGED"], object=["thing.roborio:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R37_REQ])

# --- Section 9: I01 (I02-I07 OUT_EVENT) ---
I01_REQ = req(
    "req.i01", "ROBOT must be built by the Team to play FIRST POWER UP with all basic systems",
    [RULES["I01"]], T_ROBOT, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP,
)
S("st.i01-1", "I01", rule_text("I01", "The ROBOT is an", "FIRST POWER UP"), "MUST", T_ROBOT,
  "be built by Team with basic systems to play FIRST POWER UP", demand=["JUDGED"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[I01_REQ, T_ROBOT])


# =====================================================================================================================
# PASS 7 (PART B2): Section 8.7-8.10 (R38-R102)
# =====================================================================================================================
# --- Section 8.7: Power Distribution (R38-R62) ---
R38_V = lim("limit.r38-voltage", "ROBOT battery nominal voltage 12V", [RULES["R38"]],
            T_BATTERY, Measure.VOLTAGE, least=Voltage(12), most=Voltage(12), basis=MAKER, when=(INSPECT,), judged_by=INSP)
R38_MASS = lim("limit.r38-mass", "ROBOT battery nominal weight 11 lb to 14.5 lb", [RULES["R38"]],
               T_BATTERY, Measure.MASS, least=M(11), most=M(Fraction(29, 2)), basis=MAKER, when=(INSPECT,), judged_by=INSP)
R38_REQ = req("req.r38", "ROBOT battery must be 12V 17-18.2Ah rectangular SLA battery with nut-and-bolt terminals",
              [RULES["R38"]], T_BATTERY, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r38-1", "R38", "Nominal voltage: 12V ... Nominal weight: 11lbs. to 14.5 lbs.", "MUST", T_BATTERY,
  "be 12V SLA battery weighing 11 to 14.5 lb", measure="MASS", number=num("11", "14.5", "lb"),
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R38_V, R38_MASS, R38_REQ, T_BATTERY])

T_USB_BATT = thing("thing.usb-battery-pack", "COTS USB battery pack", [RULES["R39"]], ThingKind.ROBOT_PART,
                   belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
R39_CURR = lim("limit.r39-current", "COTS USB battery pack max output 2.5A per port", [RULES["R39"]],
               T_USB_BATT, Measure.CURRENT, most=Current(Fraction(5, 2)), basis=MAKER, per=(Per.EACH_ITEM,),
               when=(INSPECT,), judged_by=INSP)
R39_REQ = req("req.r39", "COTS USB battery pack <=100Wh or integral COTS battery securely fastened with unmodified cables",
              [RULES["R39"]], T_USB_BATT, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r39-1", "R39", "COTS USB battery packs with a capacity of 100Wh or less (20000mAh at 5V) and 2.5 Amp max output per port",
  "MUST", T_USB_BATT, "have at most 2.5 A per port and 100 Wh capacity", measure="CURRENT",
  number=num(None, "2.5", "A"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R39_CURR, R39_REQ, T_USB_BATT])

T_CHARGER = thing("thing.battery-charger", "ROBOT battery charger", [RULES["R40"], RULES["R41"]], ThingKind.TEAM_EQUIPMENT,
                  belongs=Belonging.EACH_TEAM, term=NS)
R40_REQ = req("req.r40", "Battery charger must have corresponding Anderson SB connector installed", [RULES["R40"]],
              T_CHARGER, Must.MUST, involves=(own(T_BATT_CONN),), when=(ALWAYS,), judged_by=INSP)
S("st.r40-1", "R40", "Any battery charger used to charge a ROBOT battery must have the corresponding Anderson SB connector installed.",
  "MUST", T_CHARGER, "have Anderson SB connector", demand=["JUDGED"], object=["thing.battery-connector:OWN"],
  when=[ALWAYS], consequence=("NONE", ""), rows=[R40_REQ, T_CHARGER])

R41_CURR = lim("limit.r41-charge-current", "Battery charger may not exceed 6A peak charge current", [RULES["R41"]],
               T_CHARGER, Measure.CURRENT, most=Current(6), per=(Per.EACH_ITEM,), when=(ALWAYS,), judged_by=INSP)
S("st.r41-1", "R41", "Any battery charger used to charge a ROBOT battery may not be used such that it exceeds 6-Amp peak charge current.",
  "MUST_NOT", T_CHARGER, "exceed 6 A peak charge current", measure="CURRENT", number=num(None, "6", "A"),
  when=[ALWAYS], consequence=("NONE", ""), rows=[R41_CURR])

R42_REQ = req("req.r42", "No batteries other than R38 and R39 allowed on the ROBOT", [RULES["R42"]],
              T_ROBOT, Must.MUST_NOT, excludes=(own(T_BATTERY), own(T_USB_BATT)), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r42-1", "R42", "No batteries other than those allowed per R38 and R39 are allowed on the ROBOT, whether or not they are being used to supply power.",
  "MUST_NOT", T_ROBOT, "carry batteries other than R38/R39", demand=["JUDGED"],
  object=["thing.battery:OWN", "thing.usb-battery-pack:OWN"], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R42_REQ])

R43_REQ = req("req.r43", "ROBOT battery must be secured so it will not dislodge in any orientation", [RULES["R43"]],
              T_BATTERY, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r43-1", "R43", rule_text("R43", "The ROBOT battery", "arbitrary orientation."), "MUST", T_BATTERY,
  "be secured against dislodging", demand=["JUDGED"], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R43_REQ])

R44_REQ = req("req.r44", "Electrical terminals on battery, main breaker, and connections must be fully insulated", [RULES["R44"]],
              T_ROBOT, Must.MUST, involves=(own(T_BATTERY), own(T_MAIN_BREAKER)), when=(ALWAYS,), judged_by=INSP)
S("st.r44-1", "R44", rule_text("R44", "Each electrical terminal", "at all times."), "MUST", T_ROBOT,
  "insulate battery and main breaker terminals", demand=["JUDGED"],
  object=["thing.battery:OWN", "thing.main-breaker:OWN"], when=[ALWAYS], consequence=("NONE", ""), rows=[R44_REQ])

R45_REQ = req("req.r45", "Non-electrical stored energy may come only from R45 A-E sources", [RULES["R45"]],
              T_ROBOT, Must.MUST, when=(MSTART, WMATCH), judged_by=INSP)
S("st.r45-1", "R45", "Non-electrical sources of energy used by the ROBOT, (i.e., stored at the start of a MATCH), shall come only from the following sources:",
  "MUST", T_ROBOT, "use only permitted non-electrical energy sources", demand=["JUDGED"],
  when=[MSTART, WMATCH], consequence=("NONE", ""), rows=[R45_REQ])

R46_BATT = lim("limit.r46-battery-count", "Exactly 1 ROBOT battery", [RULES["R46"]],
               T_BATTERY, Measure.COUNT, least=C(1), most=C(1), when=(INSPECT,), judged_by=INSP)
R46_PDP = lim("limit.r46-pdp-count", "Exactly 1 CTR Electronics PDP", [RULES["R46"]],
              T_PDP, Measure.COUNT, least=C(1), most=C(1), when=(INSPECT,), judged_by=INSP)
R46_REQ = req("req.r46", "Battery, APP SB connector, 120A main breaker, and PDP connected with >=6 AWG copper wire",
              [RULES["R46"]], T_ROBOT, Must.MUST, involves=(own(T_BATTERY), own(T_BATT_CONN), own(T_MAIN_BREAKER), own(T_PDP)),
              when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r46-1", "R46", rule_text("R46", "The one (1) ROBOT battery", "Figure 8-9."), "MUST", T_ROBOT,
  "connect 1 battery, APP SB connector, 120A breaker, and 1 PDP with >=6 AWG copper",
  measure="COUNT", number=num("1", "1", "items"),
  object=["thing.battery:OWN", "thing.battery-connector:OWN", "thing.main-breaker:OWN", "thing.pdp:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R46_BATT, R46_PDP, R46_REQ, T_PDP, T_MAIN_BREAKER])

for _rk, _lbl, _must, _act, _qstart, _qend, _inv in (
    ("R47", "All circuits (except R52/R54) must connect to a single protected 12VDC WAGO pair on PDP", Must.MUST,
     "source circuits solely from PDP load terminals", "All circuits,", "cap screws.", (own(T_PDP),)),
    ("R48", "All wiring and electrical devices shall be electrically isolated from ROBOT frame", Must.MUST,
     "electrically isolate wiring and devices from frame", "All wiring and", "electrical current.", ()),
    ("R50", "PDP, associated wiring, and all circuit breakers must be easily visible for Inspection", Must.MUST,
     "keep PDP, wiring, and breakers visible", "The PDP, associated", "for Inspection.", (own(T_PDP), own(T_BREAKER_CH))),
    ("R52", "roboRIO power input must connect solely to dedicated PDP supply terminals", Must.MUST,
     "power roboRIO solely from dedicated PDP terminals", "The roboRIO power", "these terminals.", (own(T_ROBORIO), own(T_PDP))),
    ("R53", "Wireless Bridge power must be supplied solely by 12V 2A output of VRM", Must.MUST,
     "power radio solely from VRM 12V 2A terminals", "The Wireless Bridge", "those terminals.", (own(T_RADIO), own(T_VRM))),
    ("R54", "Radio VRM must connect to dedicated PDP end terminals (only 1 PCM may share)", Must.MUST,
     "power radio VRM from dedicated PDP end terminals", "The VRM supplying", "these PDP terminals.", (own(T_VRM), own(T_PDP), own(T_PCM))),
    ("R55", "Only one wire shall be connected to each WAGO connector on the PDP", Must.MUST,
     "connect only one wire per PDP WAGO connector", "Only one wire", "on the PDP.", (own(T_PDP),)),
    ("R56", "Only Snap Action VB3-A (F57) or MX5-A/MX5-L (<=40A) breakers permitted in PDP", Must.MUST,
     "use only permitted PDP circuit breakers", "The only circuit", "the PDP are:", (own(T_BREAKER_CH),)),
    ("R57", "PDP fuses shall only be replaced with functionally identical mini automotive blade fuses", Must.MUST,
     "replace PDP fuses only with identical fuses", "The fuses in", "on the PDP)", (own(T_PDP),)),
    ("R60", "Branch circuit intermediate elements must be appropriately gauged/rated", Must.MUST,
     "use appropriately rated intermediate elements", "Branch circuits", "rated elements.", ()),
    ("R61", "Non-SIGNAL LEVEL constant-polarity wiring must follow R61 color coding", Must.MUST,
     "color-code constant-polarity wiring", "All non-SIGNAL", "as follows:", ()),
    ("R62", "CUSTOM CIRCUITS shall not directly alter power pathways between core electrical devices", Must.MUST_NOT,
     "alter core power pathways with CUSTOM CIRCUITS", "CUSTOM CIRCUITS", "mentioned in R72).", (own(T_CUSTOM_CIRCUIT),)),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], T_ROBOT, _must, involves=_inv, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qstart, _qend),
      "MUST" if _must == Must.MUST else "MUST_NOT", T_ROBOT, _act, demand=["JUDGED"],
      object=[f"{x.of.id}:OWN" if isinstance(x, Copy) else x.id for x in _inv],
      when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[_r] + ([T_VRM] if _rk == "R53" else []))

R49_COUNT = lim("limit.r49-main-breaker-count", "Only 1 120A circuit breaker allowed on the ROBOT", [RULES["R49"]],
                T_MAIN_BREAKER, Measure.COUNT, least=C(1), most=C(1), when=(INSPECT,), judged_by=INSP)
R49_REQ = req("req.r49", "120A circuit breaker must be quickly and safely accessible from exterior", [RULES["R49"]],
              T_MAIN_BREAKER, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r49-1", "R49", rule_text("R49", "The 120A circuit", "on the ROBOT."), "MUST", T_MAIN_BREAKER,
  "have exactly 1 accessible 120A main breaker", measure="COUNT", number=num("1", "1", "items"),
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R49_COUNT, R49_REQ])

R51_V = lim("limit.r51-voltage", "CUSTOM CIRCUITS shall not produce voltages exceeding 24V", [RULES["R51"]],
            T_CUSTOM_CIRCUIT, Measure.VOLTAGE, most=Voltage(24), per=(Per.EACH_ITEM,), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r51-1", "R51", "CUSTOM CIRCUITS shall not produce voltages exceeding 24V.", "MUST_NOT", T_CUSTOM_CIRCUIT,
  "produce voltages exceeding 24V", measure="VOLTAGE", number=num(None, "24", "V"),
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R51_V, T_CUSTOM_CIRCUIT])

R58_MAX_A = lim("limit.r58-breaker-max", "PDP branch circuit breakers up to 40A per Table 8-3", [RULES["R58"], TBL_8_3],
                T_BREAKER_CH, Measure.CURRENT, most=Current(40), basis=MAKER, per=(Per.EACH_ITEM,),
                when=(INSPECT,), judged_by=INSP)
R58_REQ = req("req.r58", "Each branch circuit protected by one PDP circuit breaker per Table 8-3",
              [RULES["R58"], TBL_8_3], T_ROBOT, Must.MUST, involves=(own(T_BREAKER_CH),), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r58-1", "R58", "Each branch circuit must be protected by one and only one circuit breaker on the PDP per Table 8-3.",
  "MUST", T_BREAKER_CH, "protect branch circuits per Table 8-3 (up to 40A)", measure="CURRENT",
  number=num(None, "40", "A"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R58_MAX_A, R58_REQ, T_BREAKER_CH])
for _idx, _row in enumerate(find_table(MANUAL_MD, "Table 8-3")["rows"][1:], 1):
    S(f"st.table-8-3-{_idx}", "Table 8-3", _row["quote"], "IS", T_BREAKER_CH, "Table 8-3 branch circuit rule", rows=[R58_REQ])

R59_REQ = req("req.r59", "All circuits wired with appropriately sized insulated copper wire per Table 8-4",
              [RULES["R59"], TBL_8_4], T_ROBOT, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r59-1", "R59", "All circuits shall be wired with appropriately sized insulated copper wire (SIGNAL LEVEL cables don’t have to be copper):",
  "MUST", T_ROBOT, "wire circuits per Table 8-4 minimum wire sizes", demand=["JUDGED"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R59_REQ])
for _idx, _row in enumerate(find_table(MANUAL_MD, "Table 8-4")["rows"][1:], 1):
    S(f"st.table-8-4-{_idx}", "Table 8-4", _row["quote"], "IS", T_ROBOT, "Table 8-4 minimum wire size", rows=[R59_REQ])

# --- Section 8.8: Control, Command & Signals System (R63-R79) ---
R63_COUNT = lim("limit.r63-roborio", "Exactly 1 programmable NI roboRIO (image FRC_2018_v16 or later)", [RULES["R63"]],
                T_ROBORIO, Measure.COUNT, least=C(1), most=C(1), when=(INSPECT,), judged_by=INSP)
S("st.r63-1", "R63", "ROBOTS must be controlled via one (1) programmable National Instruments roboRIO (P/N: am3000), with image version FRC_2018_v16 or later.",
  "MUST", T_ROBORIO, "have exactly 1 roboRIO with image FRC_2018_v16+", measure="COUNT", number=num("1", "1", "items"),
  when=[INSPECT], consequence=("NONE", ""), rows=[R63_COUNT, T_ROBORIO])

R64_COUNT = lim("limit.r64-radio", "Exactly 1 OpenMesh Wireless Bridge (OM5P-AN or OM5P-AC)", [RULES["R64"]],
                T_RADIO, Measure.COUNT, least=C(1), most=C(1), when=(INSPECT,), judged_by=INSP)
S("st.r64-1", "R64", rule_text("R64", "One (1) OpenMesh", "the MATCH."), "MUST", T_RADIO,
  "have exactly 1 configured OpenMesh Wireless Bridge", measure="COUNT", number=num("1", "1", "items"),
  when=[INSPECT], consequence=("NONE", ""), rows=[R64_COUNT, T_RADIO])

R66_BW = lim("limit.r66-bandwidth", "ROBOT-to-OPERATOR CONSOLE bandwidth no more than 7 Mbits/second", [RULES["R66"]],
             T_ROBOT, Measure.DATA_RATE, most=DataRate(7, "Mbit/s"), when=(WMATCH,), judged_by=FSYS)
R66_REQ = req("req.r66", "Communication restricted to listed network ports and <=7 Mbit/s", [RULES["R66"]],
              T_ROBOT, Must.MUST, involves=(own(T_OP_CONSOLE),), when=(WMATCH,), judged_by=FSYS)
S("st.r66-1", "R66", "Bandwidth: no more than 7 Mbits/second.", "MUST", T_ROBOT,
  "limit bandwidth to at most 7 Mbits/second", measure="DATA_RATE", number=num(None, "7", "Mbit/s"),
  object=["thing.operator-console:OWN"], when=[WMATCH], consequence=("NONE", ""), rows=[R66_BW, R66_REQ])

R71_COUNT = lim("limit.r71-rsl-count", "At least 1 and no more than 2 Robot Signal Lights (RSL)", [RULES["R71"]],
                T_RSL, Measure.COUNT, least=C(1), most=C(2), when=(INSPECT,), judged_by=INSP)
R71_REQ = req("req.r71", "RSL visible from 3 ft. in front, connected to roboRIO RSL port, jumpered La-Lb",
              [RULES["R71"]], T_RSL, Must.MUST, involves=(own(T_ROBORIO),), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r71-1", "R71", "ROBOTS must use at least one (1), but no more than two (2), diagnostic Robot Signal Lights (RSL)",
  "MUST", T_RSL, "use 1 to 2 RSLs wired per R71 A-C", measure="COUNT", number=num("1", "2", "items"),
  object=["thing.roborio:OWN"], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R71_COUNT, R71_REQ, T_RSL])

for _rk, _lbl, _must, _act, _qstart, _qend, _inv in (
    ("R65", "roboRIO Ethernet port must connect to Wireless Bridge 18-24 vPOE port", Must.MUST,
     "connect roboRIO Ethernet to radio 18-24 vPOE port", "The roboRIO Ethernet", "pigtail).", (own(T_ROBORIO), own(T_RADIO))),
    ("R67", "roboRIO, Driver Station, and Wireless Bridge configured to correct Team number", Must.MUST,
     "configure control system to Team number", "The roboRIO,", "Control System.", (own(T_ROBORIO), own(T_RADIO), own(T_OP_CONSOLE))),
    ("R68", "All signals must originate from OPERATOR CONSOLE via ARCADE Ethernet network", Must.MUST,
     "originate all signals from OPERATOR CONSOLE via FMS", "All signals must", "Ethernet network.", (own(T_OP_CONSOLE),)),
    ("R69", "No wireless communication to/from/within ROBOT except R64 and R68", Must.MUST_NOT,
     "use unauthorized wireless communication", "No form of wireless", "R64 and R68.", (own(T_RADIO),)),
    ("R70", "Wireless Bridge mounted so diagnostic lights are visible to ARCADE personnel", Must.MUST,
     "mount radio with visible diagnostic lights", "The Wireless Bridge", "ARCADE personnel.", (own(T_RADIO),)),
    ("R72", "Core control system components and batteries shall not be tampered with or modified (except A-N)", Must.MUST_NOT,
     "modify core control system devices or batteries", "The Driver Station", "following exceptions:", (own(T_ROBORIO), own(T_PDP), own(T_PCM), own(T_VRM), own(T_RSL), own(T_MAIN_BREAKER), own(T_RADIO), own(T_BATTERY))),
    ("R73", "Neither 12VDC power nor relay/motor controller outputs connected directly to roboRIO", Must.MUST_NOT,
     "connect 12VDC or controller outputs directly to roboRIO", "Neither 12VDC power", "12VDC input).", (own(T_ROBORIO),)),
    ("R74", "Relay modules, servo controllers, and PWM motor controllers connected to roboRIO/MXP ports", Must.MUST,
     "connect controllers to corresponding roboRIO/MXP ports", "Every relay module", "Digital I/O.", (own(T_ROBORIO), own(T_MOTOR_CTRL), own(T_RELAY_MOD))),
    ("R75", "MXP motor control connected directly, via passive conductors, or approved active device", Must.MUST,
     "connect MXP motor control via permitted method", "If a motor is", "following methods:", (own(T_ROBORIO),)),
    ("R76", "CAN motor controllers controlled via PWM or CAN-bus from roboRIO, not both simultaneously", Must.MUST,
     "control CAN motor controllers via PWM or CAN only", "Each CAN motor", "same device.", (own(T_ROBORIO), own(T_MOTOR_CTRL))),
    ("R77", "Each PCM controlled via CAN-bus from roboRIO", Must.MUST,
     "control PCM via CAN-bus from roboRIO", "Each PCM must", "CAN-bus device).", (own(T_ROBORIO), own(T_PCM))),
    ("R78", "PDP CAN interface connected to roboRIO CAN-bus", Must.MUST,
     "connect PDP CAN interface to roboRIO CAN-bus", "The PDP CAN", "CAN-bus device).", (own(T_ROBORIO), own(T_PDP))),
    ("R79", "CAN-bus connected to roboRIO CAN port with no interfering devices", Must.MUST,
     "connect CAN-bus to roboRIO without interference", "The CAN-bus must", "be permitted.", (own(T_ROBORIO),)),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], T_ROBOT, _must, involves=_inv, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qstart, _qend),
      "MUST" if _must == Must.MUST else "MUST_NOT", T_ROBOT, _act, demand=["JUDGED"],
      object=[f"{x.of.id}:OWN" if isinstance(x, Copy) else x.id for x in _inv],
      when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[_r])

# --- Section 8.9: Pneumatic System (R80-R96) ---
T_COMPRESSOR = thing("thing.compressor", "ROBOT pneumatic compressor", [RULES["R84"], RULES["R85"]],
                     ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_PNEUM], term=NS)

R81_P = lim("limit.r81-pressure-rating", "Pneumatic items rated >=125 psi (or >=70 psi downstream of regulator)",
            [RULES["R81"]], T_PNEUM, Measure.PRESSURE, least=Pressure(70, "psi"), basis=MAKER,
            per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
S("st.r81-1", "R81", "rated by their manufacturers for pressure of at least 125psi (~862 kPa), or B. installed downstream of the primary relieving regulator (see R88), and rated for pressure of at least 70psi",
  "MUST", T_PNEUM, "be rated >=125 psi (or >=70 psi downstream)", measure="PRESSURE",
  number=num("70", None, "psi"), when=[INSPECT], consequence=("NONE", ""), rows=[R81_P])

R85_COUNT = lim("limit.r85-compressor-count", "At most 1 compressor providing compressed air on ROBOT", [RULES["R85"]],
                T_COMPRESSOR, Measure.COUNT, most=C(1), when=(INSPECT, WMATCH), judged_by=INSP)
R85_FLOW = lim("limit.r85-compressor-flow", "Compressor flow rate at most 1.10 cfm at 12VDC", [RULES["R85"]],
               T_COMPRESSOR, Measure.FLOW, most=Flow(Fraction(11, 10), "cfm"), basis=MAKER,
               per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
S("st.r85-1", "R85", "Compressor specifications must not exceed nominal 1.10 cfm (~519 cm3/s) flow rate @ 12VDC.",
  "MUST_NOT", T_COMPRESSOR, "exceed 1.10 cfm flow rate and 1 compressor", measure="FLOW",
  number=num(None, "1.10", "cfm"), when=[INSPECT, WMATCH], consequence=("NONE", ""),
  rows=[R85_COUNT, R85_FLOW, T_COMPRESSOR])

R87_P = lim("limit.r87-stored-pressure", "Stored air pressure on ROBOT no greater than 120 psi", [RULES["R87"]],
            T_PNEUM, Measure.PRESSURE, most=Pressure(120, "psi"), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r87-1", "R87", "“Stored” air pressure on the ROBOT must be no greater than 120 psi (~827 kPa).",
  "MUST", T_PNEUM, "stored air pressure at most 120 psi", measure="PRESSURE",
  number=num(None, "120", "psi"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R87_P])

R88_P = lim("limit.r88-working-pressure", "Working air pressure on ROBOT no greater than 60 psi via primary regulator",
            [RULES["R88"]], T_PNEUM, Measure.PRESSURE, most=Pressure(60, "psi"), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r88-1", "R88", "“Working” air pressure on the ROBOT must be no greater than 60 psi (~413 kPa)",
  "MUST", T_PNEUM, "working air pressure at most 60 psi", measure="PRESSURE",
  number=num(None, "60", "psi"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R88_P])

R92_REQ = req("req.r92", "With off-board stored gauge, only <=60 psi working air stored on ROBOT and working gauge on-board",
              [RULES["R92"]], T_PNEUM, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r92-1", "R92", "only low-pressure (60 psi (~413 kPa) or less) “working” air can be stored on the ROBOT. The “working” pressure gauge must be installed on-board the ROBOT at all times",
  "MUST", T_PNEUM, "store only working air on-board and keep working gauge on-board", demand=["JUDGED"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R92_REQ])

R93_P = lim("limit.r93-relief-valve", "Relief valve adjusted to release air at 125 psi", [RULES["R93"]],
            T_PNEUM, Measure.PRESSURE, most=Pressure(125, "psi"), basis=SET, when=(INSPECT,), judged_by=INSP)
R93_REQ = req("req.r93", "Relief valve attached directly to compressor via hard fittings; additional on-board if off-board",
              [RULES["R93"]], T_PNEUM, Must.MUST, involves=(own(T_COMPRESSOR),), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r93-1", "R93", "Teams are required to check and/or adjust the relief valve to release air at 125 psi (~861 kPa).",
  "MUST", T_PNEUM, "set relief valve to 125 psi and mount via hard fittings", measure="PRESSURE",
  number=num(None, "125", "psi"), object=["thing.compressor:OWN"], when=[INSPECT, WMATCH],
  consequence=("NONE", ""), rows=[R93_P, R93_REQ])

for _rk, _lbl, _must, _act, _qstart, _qend in (
    ("R80", "No pneumatic parts other than those explicitly permitted in Section 8.9", Must.MUST_NOT,
     "use unpermitted pneumatic parts", "no pneumatic parts", "on the ROBOT."),
    ("R82", "Pneumatic COMPONENTS must be used in original unaltered condition (except A-E)", Must.MUST,
     "use unaltered pneumatic components", "All pneumatic COMPONENTS", "as follows:"),
    ("R83", "Only pneumatic system items listed in R83 A-L are permitted", Must.MUST,
     "use only R83 A-L pneumatic items", "The only pneumatic", "listed below."),
    ("R84", "Required pneumatic circuit components when pneumatics are used (A-G)", Must.MUST,
     "include required pneumatic circuit items A-G", "If pneumatic COMPONENTS", "Figure 8-14."),
    ("R86", "Off-board compressor must still be controlled and powered by ROBOT when used", Must.MUST,
     "control and power off-board compressor from ROBOT", "The compressor", "when used."),
    ("R89", "Only listed high-pressure components permitted upstream of regulator", Must.MUST,
     "limit high-pressure circuit to listed items", "Only the compressor,", "the regulator."),
    ("R90", "Pressure gauges must be easily visible upstream and downstream of regulator", Must.MUST,
     "mount pressure gauges visibly", "Pressure gauges must", "working” pressures."),
    ("R91", "With off-board compressor, stored gauge and pressure switch must be together", Must.MUST,
     "keep stored gauge and pressure switch together", "If the compressor", "are satisfied."),
    ("R94", "Pressure switch must be Nason SM-2B-115R/443 on high-pressure side wired to PCM/roboRIO", Must.MUST,
     "use Nason SM-2B-115R/443 pressure switch properly wired", "The pressure switch", "requirements are:"),
    ("R95", "Pressure vent plug must manually vent all stored pressure and be visible/accessible", Must.MUST,
     "install accessible manual pressure vent plug", "Any pressure vent", "plug must be:"),
    ("R96", "Outputs from multiple solenoid valves must not be plumbed together", Must.MUST_NOT,
     "plumb multiple solenoid valve outputs together", "The outputs from", "plumbed together."),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], T_PNEUM, _must, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qstart, _qend),
      "MUST" if _must == Must.MUST else "MUST_NOT", T_PNEUM, _act, demand=["JUDGED"],
      when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[_r] + ([T_PNEUM] if _rk == "R80" else []))

# --- Section 8.10: OPERATOR CONSOLE (R97-R102) ---
R100_L = lim("limit.r100-a-length", "OPERATOR CONSOLE length at most 60 in.", [RULES["R100"]],
             T_OP_CONSOLE, Measure.LENGTH, most=L(60), when=(INSPECT, WMATCH), judged_by=INSP)
R100_D = lim("limit.r100-b-depth", "OPERATOR CONSOLE depth at most 14 in.", [RULES["R100"]],
             T_OP_CONSOLE, Measure.DEPTH, most=L(14), when=(INSPECT, WMATCH), judged_by=INSP)
R100_H = lim("limit.r100-c-height", "OPERATOR CONSOLE height at most 6 ft. 6 in. above floor", [RULES["R100"]],
             T_OP_CONSOLE, Measure.TOP_ABOVE, most=L(78), reference=T_CARPET, when=(INSPECT, WMATCH), judged_by=INSP)
R100_D_REQ = req("req.r100-d", "OPERATOR CONSOLE must not attach to ARCADE except per G19", [RULES["R100"]],
                 T_OP_CONSOLE, Must.MUST_NOT, involves=(T_ARCADE,), excludes=(own(T_HOOK_LOOP), own(T_OUTLET), own(T_ETHERNET)),
                 when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r100-a-1", "R100", "A. be longer than 60 in. (~152 cm)", "MUST_NOT", T_OP_CONSOLE,
  "be longer than 60 in.", item="A", measure="LENGTH", number=num(None, "60", "in"),
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R100_L])
S("st.r100-b-1", "R100", "B. be deeper than 14 in. (~35 cm)", "MUST_NOT", T_OP_CONSOLE,
  "be deeper than 14 in.", item="B", measure="DEPTH", number=num(None, "14", "in"),
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R100_D])
S("st.r100-c-1", "R100", "C. extend more than 6 ft. 6 in. (~198 cm) above the floor", "MUST_NOT", T_OP_CONSOLE,
  "extend more than 6 ft. 6 in. above floor", item="C", measure="TOP_ABOVE", number=num(None, "78", "in"),
  object=[T_CARPET], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R100_H])
S("st.r100-d-1", "R100", "D. attach to the ARCADE (except as permitted by G19)", "MUST_NOT", T_OP_CONSOLE,
  "attach to ARCADE except per G19", item="D", demand=["JUDGED"],
  object=[T_ARCADE, "thing.hook-and-loop:OWN", "thing.power-outlet:OWN", "thing.ethernet-cable:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R100_D_REQ])

for _rk, _lbl, _must, _act, _qstart, _qend in (
    ("R97", "Only NI Driver Station software (rev 18.0+) permitted to communicate mode/state", Must.MUST,
     "use NI Driver Station software rev 18.0+", "The Driver Station", "18.0 or newer."),
    ("R98", "OPERATOR CONSOLE must include clearly visible graphic display for DS diagnostics", Must.MUST,
     "include visible DS diagnostic display", "The OPERATOR CONSOLE,", "in a MATCH."),
    ("R99", "DS device must interface with FMS only via PLAYER STATION Ethernet cable", Must.MUST,
     "connect DS to FMS via PLAYER STATION Ethernet cable", "Devices hosting", "quickly accessible."),
    ("R101", "No wireless communications to/from/within OPERATOR CONSOLE other than ARCADE", Must.MUST_NOT,
     "use wireless comms on OPERATOR CONSOLE", "Other than the system", "OPERATOR CONSOLE."),
    ("R102", "OPERATOR CONSOLES shall not be hazardous, unsafe, or interfere with others", Must.MUST_NOT,
     "be hazardous, unsafe, or interfering", "OPERATOR CONSOLES", "other ROBOTS."),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], T_OP_CONSOLE, _must, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qstart, _qend),
      "MUST" if _must == Must.MUST else "MUST_NOT", T_OP_CONSOLE, _act, demand=["JUDGED"],
      when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[_r] + ([T_OP_CONSOLE] if _rk == "R98" else []))

# =====================================================================================================================
# Statements for Passes 4-6 (Sections 2, 3, 4, 8.1, 10.7 and Tables 4-1..4-4)
# =====================================================================================================================
S("st.2-1", "2", SEC_2.quote, "IS", GAME, "game name and 3-team alliance overview", rows=[GAME])
S("st.3-1", "3", SEC_3.quote, "IS", T_ARCADE, "ARCADE overview and nominal dimensions", rows=[T_ARCADE])
S("st.3.1-1", "3.1", SEC_3_1.quote, "IS", Z_ALLIANCE_STATION, "FIELD zones and markings",
  rows=[Z_ALLIANCE_STATION, Z_AUTO_LINE, Z_EXCHANGE_ZONE, Z_NULL_TERRITORY, Z_PLATFORM_ZONE,
        Z_PORTAL, Z_POWER_CUBE_ZONE, Z_STARTING_LINE,
        D_AS_W, D_AS_D, D_EZ_W, D_EZ_D, D_NT_W, D_NT_D, D_PZ_W, D_PZ_D, D_PORTAL_W, D_PORTAL_D, D_PCZ_W, D_PCZ_D])
S("st.3.2-1", "3.2", SEC_3_2.quote, "IS", T_FIELD, "FIELD, carpet, GUARDRAIL, and gates",
  rows=[T_FIELD, Z_FIELD, T_CARPET, T_GUARDRAIL, T_GATE, D_FIELD_W, D_FIELD_D, D_GATE_W])
S("st.3.3-1", "3.3", SEC_3_3.quote, "IS", T_SCALE, "SCALE, PLATES, RUNGS, TOWER, OUTRIGGERS, BRICKS, PLATFORMS",
  rows=[T_SCALE, T_SCALE_ARM, T_SCALE_PLATE, T_TOWER, T_OUTRIGGER, T_BRICKS, T_RUNG, T_PLATFORM, T_CABLE_PROT, T_PLATES,
        D_BRICKS_H, D_SP_W, D_SP_D, D_RUNG_LEN, D_RUNG_H, D_TOWER_W, D_PLAT_W, D_PLAT_D, D_PLAT_H, D_CABLE_W, D_CABLE_H])
S("st.3.4-1", "3.4", SEC_3_4.quote, "IS", T_SWITCH, "SWITCH, SWITCH PLATES, and FENCE",
  rows=[T_SWITCH, T_SWITCH_PLATE, T_FENCE, T_PLATES, D_SWP_W, D_SWP_D, D_FENCE_W, D_FENCE_D, D_FENCE_H])
S("st.3.6-1", "3.6", SEC_3_6.quote, "IS", T_ALLIANCE_WALL, "ALLIANCE WALL, PLAYER STATIONS, EXCHANGE, RETURN, and VAULT",
  rows=[T_ALLIANCE_WALL, T_PLAYER_STATION, T_PS_SHELF, T_HOOK_LOOP, T_OUTLET, T_ETHERNET, T_ESTOP,
        T_EXCHANGE, T_EXCHANGE_LOWER, T_RETURN, T_VAULT, Z_EXCHANGE_TUNNEL, Z_RETURN_CHUTE,
        R_EXCHANGE_IN, R_RETURN_OUT, STORE_FORCE, STORE_BOOST, STORE_LEVITATE,
        D_SHELF_W, D_SHELF_D, D_EXCH_H, D_EXCH_W, D_EXCH_LO_H, D_EXCH_LO_W, D_RET_W, D_RET_H, D_RET_BOT])
S("st.3.7-1", "3.7", SEC_3_7.quote, "IS", T_PORTAL_WALL, "PORTAL wall and chute",
  rows=[T_PORTAL_WALL, Z_PORTAL_CHUTE, R_PORTAL_OUT])
S("st.3.8-1", "3.8", SEC_3_8.quote, "IS", PC_CUBE, "POWER CUBE dimensions and mass",
  rows=[PC_CUBE, D_CUBE_W, D_CUBE_D, D_CUBE_H, D_CUBE_M])
S("st.3.9-1", "3.9", SEC_3_9.quote, "IS", T_VISION_TARGET, "Vision Targets on SWITCH FENCE",
  rows=[T_VISION_TARGET, D_VT_H])
S("st.4-1", "4", SEC_4.quote, "IS", GAME, "MATCH periods (AUTO, TELEOP, ENDGAME) and POWER CUBE staging",
  rows=[GAME, P_AUTO, P_TELEOP, P_ENDGAME, SUP_CUBE_TOTAL, SUP_CUBE_PORTAL, SUP_CUBE_SWITCH, SUP_CUBE_PILE, SUP_CUBE_PRELOAD, G01_PRELOAD])
S("st.4.2-1", "4.2", SEC_4_2.quote, "IS", ACH_AUTO_RUN, "Scoring rules for AUTO-RUN, OWNERSHIP, PARKING, CLIMBING",
  rows=[ACH_AUTO_RUN, ACH_SWITCH_OWNED_AUTO_END, ACH_SWITCH_EST_NORMAL, ACH_SWITCH_EST_BOOST,
        ACH_SWITCH_SEC_NORMAL, ACH_SWITCH_SEC_BOOST, ACH_SCALE_EST_NORMAL, ACH_SCALE_EST_BOOST,
        ACH_SCALE_SEC_NORMAL, ACH_SCALE_SEC_BOOST, ACH_CLIMB, ACH_PARK])
S("st.4.3-1", "4.3", SEC_4_3.quote, "IS", ACH_LEVITATE, "POWER UP rules (FORCE, BOOST, LEVITATE)",
  rows=[ACH_VAULT_FORCE_CUBE, ACH_VAULT_BOOST_CUBE, ACH_VAULT_LEV_CUBE,
        ACH_FORCE_1, ACH_FORCE_2, ACH_FORCE_3, ACH_BOOST_1, ACH_BOOST_2, ACH_BOOST_3,
        ACH_BOOST_SWITCH, ACH_BOOST_SCALE, ACH_LEVITATE,
        STORE_FORCE, STORE_BOOST, STORE_LEVITATE, AW_LEVITATE, CAP_LEVITATE, CAP_ENDGAME_ALLIANCE,
        ACH_SWITCH_EST_BOOST, ACH_SWITCH_SEC_BOOST, ACH_SCALE_EST_BOOST, ACH_SCALE_SEC_BOOST])
S("st.4.5-1", "4.5", SEC_4_5.quote, "IS", T_DRIVE_TEAM, "DRIVE TEAM composition",
  rows=[T_DRIVE_TEAM, T_ALLIANCE_PEOPLE])
S("st.8.1-1", "8.1", SEC_8_1.quote, "IS", T_COMPONENT, "COMPONENT and MECHANISM definitions",
  rows=[T_COMPONENT, T_MECHANISM])
S("st.10.7-1", "10.7", SEC_10_7.quote, "IS", ADD_TEAM, "YELLOW CARD additive conversion to RED CARD",
  rows=[ADD_TEAM, ADD_ALLIANCE])

S("st.table-4-1-1", "Table 4-1", TBL_4_1.quote, "EARNS", AW_AUTO_RUN, "Table 4-1 match point and RP awards",
  rows=[ACH_VAULT_FORCE_CUBE, ACH_VAULT_BOOST_CUBE, ACH_VAULT_LEV_CUBE,
        ACH_AUTO_RUN, ACH_SWITCH_OWNED_AUTO_END, ACH_SWITCH_EST_NORMAL, ACH_SWITCH_EST_BOOST,
        ACH_SWITCH_SEC_NORMAL, ACH_SWITCH_SEC_BOOST, ACH_SCALE_EST_NORMAL, ACH_SCALE_EST_BOOST,
        ACH_SCALE_SEC_NORMAL, ACH_SCALE_SEC_BOOST, ACH_CLIMB, ACH_PARK,
        AW_AUTO_RUN, AW_SW_EST_AUTO, AW_SW_SEC_AUTO, AW_SW_EST_TELEOP, AW_SW_SEC_TELEOP,
        AW_SW_EST_BOOST, AW_SW_SEC_BOOST, AW_SC_EST_AUTO, AW_SC_SEC_AUTO, AW_SC_EST_TELEOP,
        AW_SC_SEC_TELEOP, AW_SC_EST_BOOST, AW_SC_SEC_BOOST, AW_VAULT_FORCE, AW_VAULT_BOOST,
        AW_VAULT_LEV, AW_PARK, AW_CLIMB, CAP_AUTO_RUN, CAP_ENDGAME_ROBOT,
        ACH_THREE_AUTO_RUNS, ACH_AUTO_QUEST, ACH_FACE_THE_BOSS, ACH_WIN, ACH_TIE,
        AW_AUTO_QUEST, AW_FACE_THE_BOSS, AW_WIN, AW_TIE])
S("st.table-4-2-1", "Table 4-2", TBL_4_2.quote, "IS", ACH_LEVITATE, "Table 4-2 POWER UP costs, effects, and durations",
  rows=[ACH_FORCE_1, ACH_FORCE_2, ACH_FORCE_3, ACH_BOOST_1, ACH_BOOST_2, ACH_BOOST_3,
        ACH_BOOST_SWITCH, ACH_BOOST_SCALE, ACH_LEVITATE,
        D_FORCE_1_DUR, D_FORCE_2_DUR, D_FORCE_3_DUR, D_BOOST_1_DUR, D_BOOST_2_DUR, D_BOOST_3_DUR,
        STORE_FORCE, STORE_BOOST, STORE_LEVITATE, AW_LEVITATE, CAP_ENDGAME_ALLIANCE,
        ACH_SWITCH_EST_BOOST, ACH_SWITCH_SEC_BOOST, ACH_SCALE_EST_BOOST, ACH_SCALE_SEC_BOOST,
        AW_SW_EST_BOOST, AW_SW_SEC_BOOST, AW_SC_EST_BOOST, AW_SC_SEC_BOOST])
S("st.table-4-3-1", "Table 4-3", TBL_4_3.quote, "IS", PEN_FOUL, "Table 4-3 penalties",
  rows=[PEN_FOUL, PEN_TECH, PEN_YELLOW, PEN_RED, PEN_DISABLE, PEN_DQ, ADD_TEAM])
S("st.table-4-4-1", "Table 4-4", TBL_4_4.quote, "IS", T_DRIVE_TEAM, "Table 4-4 DRIVE TEAM roles",
  rows=[T_COACH, T_DRIVER, T_HUMAN, T_TECH, T_DRIVE_TEAM, T_DRIVERS_HPS])

# Helper rows used across rules
for _sid, _helpers in (
    ("st.s01-1", [PEN_BARRED]),
    ("st.s02-1", [PEN_WARN]),
    ("st.s05-1", [Z_OUTSIDE_FIELD]),
    ("st.s06-1", [Z_EXCHANGE_TUNNEL, Z_RETURN_CHUTE, Z_PORTAL_CHUTE]),
    ("st.g01-1", [PEN_HELD, SUP_CUBE_PRELOAD]),
    ("st.g03-a-1", [T_DRIVERS_COACHES]),
    ("st.g21-1", [R_EXCHANGE_IN]),
    ("st.h13-1", [R_PORTAL_OUT, R_RETURN_OUT]),
    ("st.r05-1", [T_BATTERY, T_BATT_CONN]),
    ("st.r36-1", [T_PCM_CH]),
    ("st.r84-1", [T_COMPRESSOR]),
    ("st.table-8-1-1", [R33_ALLOW, R33_SERVO_COST]),
    ("st.table-8-2-1", [R36_DEFAULT, T_CUSTOM_CIRCUIT, T_MOTOR_CTRL, T_PCM, T_RELAY_MOD]),
    ("st.table-8-3-1", [R58_MAX_A, T_CUSTOM_CIRCUIT, T_MOTOR_CTRL, T_PCM, T_RELAY_MOD, T_VRM]),
):
    USES.setdefault(_sid, []).extend(ids(_helpers))

# Section background / descriptive / example paragraphs already read (facts live in the rows above).
for _sec, _snippet in (
    ("3.2", "There are two versions of GUARDRAILS and PLAYER"),
    ("4.2", "ALLIANCES are rewarded for accomplishing various ... The SWITCH located closest to its ALLIANCE STATI ... B. they have played the FORCE POWER UP at level 1 or 3 ... The Blue ALLIANCE’S SWITCH accumulates points fo ... The SWITCH does not accumulate points for either ... B. they have played the FORCE POWER UP at level 2 or 3 ... Note that points for the SWITCH and SCALE are ac ... Points are not taken away when OWNERSHIP changes ... ROBOTS deliver POWER CUBES to HUMAN PLAYERS thro ... 1. place the POWER CUBE into the VAULT for point ... 2. return the POWER CUBE to the FIELD using the ... 3. keep the POWER CUBE inside the ALLIANCE STATI ... Points are earned for establishing OWNERSHIP, wi ... The MATCH points listed in Table 4-1 for OWNERSH ... AUTO-RUN and CLIMBING are both evaluated and sco"),
    ("4.3", "A POWER UP is active for the duration listed in ... Example: the Red ALLIANCE plays FORCE with sixty ... The Blue ALLIANCE plays BOOST with fifty-five (5 ... The Red ALLIANCE plays BOOST with forty-eight (4 ... The Blue ALLIANCE plays LEVITATE with thirty-fiv ... Example: the RED ALLIANCE places two (2) POWER C"),
    ("4.5", "The TECHNICIAN is a new role for the 2018 season ... location of the ROBOT radio, its power connectio ... location of the roboRIO and understanding of its ... username and password for the OPERATOR CONSOLE ... restarting the Driver Station and Dashboard soft ... changing the bandwidth utilization (e.g. camera ... changing a battery ... charging pneumatics ... While the TECHNICIAN may be the primary technica"),
    ("8.1", "The rules listed below explicitly address legal ... Another intent of these rules is to have all ene ... Many rules in this section reference Commercial- ... Example 1: A Team orders two (2) ROBOT grippers ... Example 2: A Team obtains openly available bluep ... Example 3: A Team obtains openly available desig ... Example 4: A COTS part that has non-functional l ... Example 5: A team has a COTS single-board proces ... Example 6: A team has a COTS gearbox which has b ... A VENDOR is a legitimate business source for COT ... A. has a Federal Tax Identification number. In c ... B. is not a “wholly owned subsidiary” of a FIRST ... C. must be able to ship any general (i.e., non-F ... D. should maintain sufficient stock or productio ... E. makes their products available to all FIRST R ... The intent of this definition it to be as inclus ... FIRST desires to permit Teams to have the broade ... Ideally, chosen VENDORS should have national dis ... A FABRICATED ITEM is any COMPONENT or MECHANISM ... Note that it is possible for an item (typically ... Teams may be asked to provide documentation prov ... Some of these rules make use of English unit req ... Teams should acknowledge the support provided by ... FIRST Robotics Competition can be a full-contact"),
    ("10.7", "In addition to rule violations explicitly listed ... As noted in Section 4.4 Rule Violations and C01,"),
):
    S(f"st.{_sec}-bg-1", _sec, _snippet, "IS", "", "section description, examples, or background prose", scope="OUT_NOT_A_RULE")

# Drawing sources (read_from IMAGE: numbers and short labels only, FE-00041 rev 1)
S("st.fe-00041-sheet-3-1", "FE-00041 sheet 3", FE_3.quote, "IS", T_FIELD, "drawn field layout dimensions",
  read_from="IMAGE", rows=[T_FIELD])
S("st.fe-00041-sheet-4-1", "FE-00041 sheet 4", FE_4.quote, "IS", Z_ALLIANCE_STATION, "drawn zone and tape dimensions",
  read_from="IMAGE", rows=[Z_ALLIANCE_STATION, Z_AUTO_LINE, Z_EXCHANGE_ZONE, Z_NULL_TERRITORY, Z_PLATFORM_ZONE,
                           Z_PORTAL, Z_POWER_CUBE_ZONE, Z_STARTING_LINE])
S("st.fe-00041-02-1", "FE-00041-02", FE_02.quote, "IS", T_GUARDRAIL, "drawn side border and gate assemblies",
  read_from="IMAGE", rows=[T_GUARDRAIL, T_GATE])
S("st.fe-00041-03-1", "FE-00041-03", FE_03.quote, "IS", T_ALLIANCE_WALL, "drawn end wall assemblies",
  read_from="IMAGE", rows=[T_ALLIANCE_WALL])
