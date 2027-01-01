"""2017 FIRST Robotics Competition, FIRST STEAMWORKS: the season, described from manual/manual.md only.

Written pass by pass (skills/season-rules-breakdown/SKILL.md). Reading log: `# READING:` lines at the rows.
Uses MODEL_VERSION = 34 (`WeightedCount` + `CountAtLeast(repeats=True)`) for fractional kPa boiler pressure.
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

ST: list[dict] = []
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
# READING: Terms copied as printed in Section 11 Glossary or defining section in capitals (needed-facts.md).
# READING: Document.location may now serve a later edition than the copy read; sha256 identifies the exact PDF.
# READING: 2017FRCGameSeasonManual.pdf prints no issue date or unified manual version on cover/footers (only
# isolated section marks V12 p.21, V6 p.49, V4 p.135); issued and evidence_cutoff are Blank.NOT_STATED.
DOC_MANUAL = Document(
    id="doc.manual-2017",
    label="2017 FIRST STEAMWORKS Game & Season Manual",
    kind=DocKind.MANUAL,
    version="not printed (isolated marks: p.21 V12, p.49 V6, p.135 V4)",
    issued=NS,
    location="https://firstfrc.blob.core.windows.net/frc2017/Manual/2017FRCGameSeasonManual.pdf",
    sha256="80042839c16f60b405a4b686fb8d4823c79f8558c4565337cac729dee9ca6105",
)

DOC_DRAWING = Document(
    id="doc.fe-00040",
    label="2017 Field Assembly And Marking (FE-00040 rev A)",
    kind=DocKind.DRAWING,
    version="FE-00040 rev A (plus FE-00040-01, FE-00040-02, FE-00040-04, FE-00040-10)",
    issued=datetime.date(2017, 2, 24),
    location="https://firstfrc.blob.core.windows.net/frc2017/Drawings/2017FieldAssembly.pdf",
    sha256="5b1852871e236788418cdd69a67106618f33f8cb5cc6eeaa9ecb7617e746d32f",
)
FE_2 = Source(
    id="src.fe-00040-sheet-2", label="FE-00040 sheet 2", key="FE-00040 sheet 2",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=2, coverage=Coverage.COVERED,
    quote="FE-00003 (4), FE-00040-01 (1), FE-00040-02 (1), FE-00040-04 (1), FE-00040-10 (1), GE-17025 (2), GE-17241 (1), GE-17242 (1), GE-17261 (5), GE-17298 (1), GE-17303 (1)",
)
FE_3 = Source(
    id="src.fe-00040-sheet-3", label="FE-00040 sheet 3", key="FE-00040 sheet 3",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=3, coverage=Coverage.COVERED,
    quote="2X 165.5, 114.3, 49.0, 78.5, 284.8",
)
FE_4 = Source(
    id="src.fe-00040-sheet-4", label="FE-00040 sheet 4", key="FE-00040 sheet 4",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=4, coverage=Coverage.COVERED,
    quote="2X 105.7, 30.0, 2X 277.4, 2X 385.0, 2X 93.3, 2X 185.3, 2X 42.0, 2X 52.0",
)
FE_01 = Source(
    id="src.fe-00040-01", label="FE-00040-01", key="FE-00040-01",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=5, coverage=Coverage.COVERED,
    quote="FE-00040-01 End Wall: FE-00001 (3), FE-00004 (3), FE-00012 (3), GE-17307 (1)",
)
FE_02 = Source(
    id="src.fe-00040-02", label="FE-00040-02", key="FE-00040-02",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=6, coverage=Coverage.COVERED,
    quote="FE-00040-02 Side Border: FE-00029 (2), FE-00047 (2), FE-00050 (7)",
)
FE_04 = Source(
    id="src.fe-00040-04", label="FE-00040-04", key="FE-00040-04",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=7, coverage=Coverage.COVERED,
    quote="FE-00040-04 End Wall: FE-00001 (3), FE-00004 (3), FE-00012 (3), GE-17270 (3), GE-17307 (1)",
)
FE_10 = Source(
    id="src.fe-00040-10", label="FE-00040-10", key="FE-00040-10",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=8, coverage=Coverage.COVERED,
    quote="FE-00040-10 Side Border: FE-00047 (2), FE-00050 (6), FE-00051 (1), FE-00052 (1)",
)

# Out-of-scope numbered rules with reasons (event/tournament/conduct/bag-and-tag/inspection-process/safety dress code).
OUT_SCOPE = {
    "S01": (Coverage.OUT_EVENT, "Venue safety glasses dress-code rule for all event attendees."),
    "S02": (Coverage.OUT_EVENT, "Venue closed-toed shoes dress-code rule for all event attendees."),
    "S10": (Coverage.OUT_EVENT, "Venue/practice-field wireless vs tether operation rule outside matches."),
    "S11": (Coverage.OUT_EVENT, "Practice Field radio requirement outside competition matches."),
    "C01": (Coverage.OUT_EVENT, "Event civility and personal conduct rule (no match or robot design rule)."),
    "C02": (Coverage.OUT_EVENT, "Tournament conduct rule prohibiting encouraging other alliances to throw matches."),
    "C03": (Coverage.OUT_EVENT, "Tournament conduct rule prohibiting accepting coercion to throw matches."),
    "C04": (Coverage.OUT_EVENT, "Season eligibility rule limiting each team to entering one robot per season."),
    "C05": (Coverage.OUT_EVENT, "Venue wireless access point prohibition."),
    "C06": (Coverage.OUT_EVENT, "Venue wireless network interference/hacking conduct rule."),
    "C07": (Coverage.OUT_EVENT, "Event attendance rule requiring teams to show up to assigned matches."),
    "C09": (Coverage.OUT_EVENT, "Event procedure rule governing who may address the Head Referee in the question box."),
    "C13": (Coverage.OUT_EVENT, "Event pit-hours rule governing where teams may fabricate items at an event."),
    "R15": (Coverage.OUT_EVENT, "Stop Build Day bag-and-tag schedule rule (not a robot design property)."),
    "R16": (Coverage.OUT_EVENT, "Bag-and-tag transport procedure allowing up to two sealed bags."),
    "R17": (Coverage.OUT_EVENT, "Between-event re-bagging procedure."),
    "R18": (Coverage.OUT_EVENT, "Hands-off schedule rule between Stop Build Day, events, and pit hours."),
    "R19": (Coverage.OUT_EVENT, "2-day event Robot Access Period schedule rule (6-hour unlock allowance)."),
    "R20": (Coverage.OUT_EVENT, "Event load-in unbagging procedure requiring Inspector lock-up form approval."),
    "R21": (Coverage.OUT_EVENT, "Event load-in Withholding Allowance (30 lb spare fabricated items brought to venue)."),
    "I02": (Coverage.OUT_EVENT, "Event eligibility rule requiring initial complete inspection before competing."),
    "I03": (Coverage.OUT_EVENT, "Event inspection procedure requiring all mechanisms to be presented at inspection."),
    "I05": (Coverage.OUT_EVENT, "Event re-inspection procedure after post-inspection robot modifications."),
    "I06": (Coverage.OUT_EVENT, "Event re-inspection procedure after post-inspection rope modifications."),
    "I07": (Coverage.OUT_EVENT, "Event inspection procedure requiring presentation of the Cost Accounting Worksheet."),
    "I08": (Coverage.OUT_EVENT, "Event inspection safety procedure requiring robots to be powered off during inspection."),
    "I09": (Coverage.OUT_EVENT, "Event inspection procedure requiring at least one student team member present."),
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
    "T14": (Coverage.OUT_EVENT, "Championship/Subdivision floor badge access rule."),
    "T15": (Coverage.OUT_EVENT, "Championship Playoffs round-robin tournament scoring rule."),
    "T16": (Coverage.OUT_EVENT, "Einstein Finals tiebreaker replay tournament rule."),
    "T17": (Coverage.OUT_EVENT, "Deleted rule."),
    "T18": (Coverage.OUT_EVENT, "FIRST Championship pre-qualification definition."),
    "T19": (Coverage.OUT_EVENT, "Regional event FIRST Championship qualification criteria."),
    "T20": (Coverage.OUT_EVENT, "Regional Wild Card slot generation rule."),
    "T21": (Coverage.OUT_EVENT, "Regional Finalist Wild Card skipping rule."),
    "T22": (Coverage.OUT_EVENT, "Unused Wild Card slot policy."),
    "T23": (Coverage.OUT_EVENT, "FIRST Championship Waitlist Wild Card policy."),
    "T24": (Coverage.OUT_EVENT, "District Championship qualification criteria."),
    "T25": (Coverage.OUT_EVENT, "Festival of Champions robot configuration continuity rule."),
    "T26": (Coverage.OUT_EVENT, "Festival of Champions robot rule compliance."),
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
        S(f"st.{_key.lower()}-1", _key, _info["text"][:140], "IS", "", OUT_SCOPE[_key][1], scope="OUT_EVENT")


def sec(ident, key, page, quote):
    return Source(id=ident, label=key, document=DOC_MANUAL, kind=SourceKind.SECTION, key=key, page=page, quote=quote, coverage=Coverage.COVERED)


def tbl(ident, key, page, quote):
    return Source(id=ident, label=key, document=DOC_MANUAL, kind=SourceKind.TABLE, key=key, page=page, quote=quote, coverage=Coverage.COVERED)


# Section & Table Sources used in Passes 4-6
SEC_2 = sec(
    "src.sec-2", "2", 13,
    "FIRST® STEAMWORKSSM, the 2017 FIRST® Robotics Competition game, invites two adventurers’ clubs, in an era "
    "where steam power reigns, to prepare their airships for a long distance race. ... Each three-team alliance prepares in three ways:",
)
SEC_3 = sec(
    "src.sec-3", "3", 15,
    "The ARENA includes all elements and areas of the game infrastructure that are required to play FIRST STEAMWORKSSM: "
    "the FIELD, AIRSHIPS, carpet, scoring elements, and all equipment and areas needed for FIELD control, ROBOT control, "
    "and scorekeeping. ... dimensions included in the manual are nominal.",
)
SEC_3_1 = sec(
    "src.sec-3-1", "3.1", 16,
    "ALLIANCE STATION: an 8 ft. 9¾ in. (~269 cm) by 23 ft. 1½ in. (~705 cm) infinitely tall volume bounded by the "
    "ALLIANCE WALL and ALLIANCE colored tape. ... BASE LINE: a green line that spans the width of the FIELD and is "
    "7 ft. 9¼ in. (~237 cm) from the ALLIANCE WALL diamond plate. ... KEY: an infinitely tall volume in the ALLIANCE’S "
    "LAUNCHPAD bounded by the ALLIANCE WALL, GUARDRAIL, and ALLIANCE colored tape. ... "
    "LAUNCHPAD: an infinitely tall volume in the FIELD bounded by the GUARDRAILS, the ALLIANCE WALL, and the "
    "LAUNCHPAD LINE. ... LAUNCHPAD LINE: a tape line that is the width of the FIELD and collinear with the edge of "
    "the AIRSHIP deck that is closest to the center of the FIELD. ... LOADING LANE: an area bounded by and including "
    "ALLIANCE colored tape, edge of the carpet, the RETURN BIN Table, and the opponent’s ALLIANCE WALL. ... "
    "NEUTRAL ZONE: an infinitely tall volume on the FIELD bounded by the GUARDRAILS and the LAUNCHPAD LINES. ... "
    "RETRIEVAL ZONE: an infinitely tall volume inside the FIELD bounded by the ALLIANCE WALL, GUARDRAIL and ALLIANCE "
    "colored tape. ... STARTING LINE: a white tape line that runs the width of the carpet and is 2 ft. 6 in. (~76 cm) "
    "behind the ALLIANCE WALL diamond plate.",
)
SEC_3_2 = sec(
    "src.sec-3-2", "3.2", 18,
    "The FIELD for FIRST STEAMWORKS is a 27 ft. by 54 ft. 4 in. (~823 cm by ~1656 cm) area, bounded by and including "
    "the upward- and inward-facing surfaces of the GUARDRAILS and ALLIANCE WALLS.",
)
SEC_3_3 = sec(
    "src.sec-3-3", "3.3", 18,
    "The GUARDRAIL is a system that consists of transparent polycarbonate supported on the top and bottom by aluminum "
    "extrusion. ... There are four (4) gates in the GUARDRAIL that allow access to the FIELD for placement and removal "
    "of ROBOTS. The gates are 3 ft. 2 in. (~97 cm) wide and closed and shielded during the MATCH.",
)
SEC_3_4 = sec(
    "src.sec-3-4", "3.4", 19,
    "The AIRSHIP is a structure that features an elevated hexagonal deck, slanted walls, rails with AXLES to mount "
    "GEARS, four (4) ROTORS, three (3) LIFTS, a STEAM TANK, and three (3) ROPES attached to DAVITS. ... "
    "The hexagonal deck is 5 ft. 10½ in. (~179 cm) wide and 3 ft. ½ in. (~93 cm) above the FIELD carpet. "
    "The rail forms an 8 ft. 5 in. (~257 cm) wide hexagon that is 3 ft. 6½ in. (~108 cm) above the deck. ... "
    "PORTS, 13 in. (~33 cm) wide by 19½ in. (~50 cm) holes next to each LIFT",
)
SEC_3_4_1 = sec(
    "src.sec-3-4-1", "3.4.1", 20,
    "A ROTOR is one of four (4) rotating airfoils mounted to each AIRSHIP. There is one (1) central ROTOR "
    "(modeled after the Da Vinci Aerial Screw) that protrudes from the center of the STEAM TANK. It starts "
    "8 ft. 5 in. (~257 cm) above the deck. Three (3) smaller ROTORS are mounted to the rail, 8 ft. ¾ in. (~246 cm) "
    "above the deck",
)
SEC_3_4_2 = sec(
    "src.sec-3-4-2", "3.4.2", 22,
    "A GEAR set is a series of meshed GEARS that correspond to a specific ROTOR. ... "
    "The number of pre-populated GEARS may change for District Championships or the FIRST Championship. ... "
    "One GEAR, the Reserve GEAR, is staged on the AIRSHIP at the start of the MATCH at the base of the STEAM TANK ... "
    "Once a ROTOR is started, it remains turning for the duration of the MATCH. ROTORS only start in order: 1, 2, 3, and then 4. ... "
    "It takes three (3) full rotations to engage the ROTOR.",
)
SEC_3_5 = sec(
    "src.sec-3-5", "3.5", 24,
    "LIFTS are used to transfer GEARS from the ROBOTS to the PILOTS. One (1) LIFT is mounted to each of the three (3) "
    "sides of the deck that face the PLAYER STATIONS. ... The peg is 1 ft. 1 in. (~33 cm) from the FIELD carpet when the "
    "carriage is all the way down, protrudes 10½ in. (~27 cm) from the carriage and is 1⅜ in. (~3 cm) wide.",
)
SEC_3_6 = sec(
    "src.sec-3-6", "3.6", 25,
    "The STEAM TANK is a 6-ft. (~183 cm) tall hexagonal container with a diagonal dimension of 2 ft. (~61 cm) centrally "
    "mounted on the deck.",
)
SEC_3_7 = sec(
    "src.sec-3-7", "3.7", 26,
    "A DAVIT is one of three steel frames that attaches a ROPE to the AIRSHIP. Each DAVIT extends 11 in. (~28 cm) from "
    "the railing of the AIRSHIP.",
)
SEC_3_8 = sec(
    "src.sec-3-8", "3.8", 27,
    "A ROPE is a strong, thick string composed of twisted or braided strands of manila, hemp, flax, or the like, secured "
    "to the AIRSHIP, and used to secure ROBOTS for flight at the end of the MATCH.",
)
SEC_3_9 = sec(
    "src.sec-3-9", "3.9", 27,
    "Each TOUCHPAD is a 10 in. (~25 cm) polycarbonate plate mounted 4 ft. 10 in. (~147 cm) above the carpet and used to "
    "determine if a ROBOT has successfully latched on to the AIRSHIP (i.e. ready for takeoff) at the end of the MATCH. ... "
    "it’s minimally displaced by ½ in. (~1 cm), ... it’s pressed for a duration of at least one (1) sec, and ... "
    "it’s pressed when the Teleop Period ends at T = 0",
)
SEC_3_10 = sec(
    "src.sec-3-10", "3.10", 29,
    "A HOPPER is a pair of containers located just outside the FIELD and used to store FUEL at the start of the MATCH. "
    "There are five (5) HOPPERS located alongside and outside the GUARDRAIL. ... Each HOPPER container is an aluminum "
    "framed polycarbonate box that is 2 ft. 2½ in. (~67 cm) wide by 1 ft. 11¼ in. (~59 cm) deep by 3 ft. 10 in. (~117 cm) high.",
)
SEC_3_11 = sec(
    "src.sec-3-11", "3.11", 31,
    "The ALLIANCE WALL is the physical structure that separates ROBOTS from DRIVE TEAMS (except the PILOT) and consists "
    "of a BOILER, three (3) PLAYER STATIONS, an Overflow LOADING STATION and a Return LOADING STATION.",
)
SEC_3_11_1 = sec(
    "src.sec-3-11-1", "3.11.1", 31,
    "A PLAYER STATION is one (1) of three (3) assigned positions in an ALLIANCE WALL from where a DRIVE TEAM operates "
    "their ROBOT. ... The shelf is 5 ft. 9 in. (~175 cm) wide and 1 ft. (~30 cm) deep. There is a 4 ft. 6 in. (~137 cm) "
    "long by 2 in. (nominal) wide strip of hook-and-loop tape (“loop” side) ... One Ethernet Cable ... "
    "One 120VAC NEMA 5-15R power outlet ... One Emergency Stop (E-Stop) button",
)
SEC_3_11_2 = sec(
    "src.sec-3-11-2", "3.11.2", 33,
    "An Overflow LOADING STATION is used to feed FUEL from the OVERFLOW BIN on to the FIELD. Each Overflow LOADING "
    "STATION includes a 6 ft. 6 in. (~198 cm) in. tall and 2 ft. 6 in. (~76 cm) wide polycarbonate panel",
)
SEC_3_11_3 = sec(
    "src.sec-3-11-3", "3.11.3", 34,
    "A Return LOADING STATION is used to feed FUEL and GEARS on to the FIELD. Each Return LOADING STATION includes a "
    "6 ft. 6 in. (~198 cm) in. tall and 6 ft. 3½ in. (~192 cm) wide polycarbonate panel with two (2) openings",
)
SEC_3_11_4 = sec(
    "src.sec-3-11-4", "3.11.4", 35,
    "A BOILER is a FIELD element which converts FUEL to steam. There is a BOILER on each corner of the FIELD opposite "
    "the scoring table. The base of each BOILER is 3 ft. 6 in. wide (~107 cm) by 3 ft. 6 in. (~107 cm) deep by 8 ft. 1 in. "
    "(~246 cm) tall. There are two (2) openings, or GOALS, for loading FUEL into the BOILER: the High Efficiency GOAL and "
    "the Low Efficiency GOAL. ... The High Efficiency GOAL is a 1 ft. 9½ in. (~55 cm) diameter vertical cylinder. The "
    "opening is 8 ft. 1in. (~246 cm) from the carpet. ... The Low Efficiency GOAL is 2 ft. 1 in. (~64 cm) wide by "
    "8¾ in. (~22 cm) tall. The bottom edge of the GOAL is 1 ft. 6 in. (46 cm) above the carpet.",
)
SEC_3_12_1 = sec(
    "src.sec-3-12-1", "3.12.1", 37,
    "FUEL is used to generate steam for the AIRSHIP and is represented by “Screamin’ Yellow,” 5 in. (nominal) diameter "
    "Gopher ResisDent™ polyethylene balls (Item Number 42-555). Each FUEL weighs 2.6 oz. (~74 g.).",
)
SEC_3_12_2 = sec(
    "src.sec-3-12-2", "3.12.2", 37,
    "A GEAR is a toothed wheel used to start ROTORS on the AIRSHIP. Each GEAR is made from gold (Pantone PMC 124C) "
    "polypropylene, has 10 teeth, an 11 in. (~28 cm) diameter, 10 in. (~25 cm) pitch diameter, and is 2 in. (~5 cm) thick. "
    "Each GEAR weighs 18.4 oz. (~0.5 kg.)",
)
SEC_4_1 = sec(
    "src.sec-4-1", "4.1", 41,
    "Each MATCH is divided in to two periods. The first period, called AUTO, is the first fifteen (15) seconds of a MATCH "
    "in which ROBOTS operate without any DRIVE TEAM control or input. ... TELEOP is the second period in a MATCH and is "
    "two minutes and fifteen seconds (2:15) long.",
)
SEC_4_2 = sec(
    "src.sec-4-2", "4.2", 41,
    "Each MATCH consists of two (2) minutes and thirty (30) seconds of game play ... "
    "A. Ten (10) available for each TEAM to preload in their ROBOT ... B. Twenty (20) in each LOADING LANE ... "
    "C. One hundred (100) plus or minus four (4) in each HOPPER ... "
    "D. One (1) available to each team to preload in their ROBOT ... E. Eighteen (18) in each LOADING LANE ... "
    "F. One (1) in each AIRSHIP",
)
SEC_4_3 = sec(
    "src.sec-4-3", "4.3", 43,
    "Fractions of kilopascals accumulate as an ALLIANCE stokes the BOILER with FUEL in the High and Low Efficiency GOALS. ... "
    "MATCH points increment as whole unit kilopascals are achieved. ... "
    "Fractions of kilopascals generated in AUTO carry over and contribute to the TELEOP pressure. ... "
    "there is no limit on the Pressure an ALLIANCE can accumulate.",
)
SEC_4_5 = sec(
    "src.sec-4-5", "4.5", 45,
    "A DRIVE TEAM is a set of up to five (5) people from the same FIRST Robotics Competition Team responsible for Team "
    "performance during a MATCH.",
)
SEC_8_1 = sec(
    "src.sec-8-1", "8.1", 66,
    "ROBOTS are made up of COMPONENTS and MECHANISMS. A COMPONENT is any part in its most basic configuration ... "
    "A MECHANISM is a COTS or custom assembly of COMPONENTS that provide specific functionality on the ROBOT.",
)
SEC_10_7 = sec(
    "src.sec-10-7", "10.7", 116,
    "YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically converted to a RED CARD. ... "
    "During the Playoff MATCHES, if a Team receives a YELLOW or RED CARD, it results in the entire ALLIANCE receiving "
    "the YELLOW or RED CARD for that MATCH. If two different Teams on the same ALLIANCE are issued YELLOW CARDS, "
    "the entire ALLIANCE is issued a RED CARD.",
)

TBL_3_1 = tbl("src.table-3-1", "Table 3-1", 22, " ... ".join(r["quote"] for r in find_table(MANUAL_MD, "Table 3-1")["rows"][1:]))
TBL_4_1 = tbl("src.table-4-1", "Table 4-1", 44, " ... ".join(r["quote"] for r in find_table(MANUAL_MD, "Table 4-1")["rows"][2:]))
TBL_4_2 = tbl("src.table-4-2", "Table 4-2", 45, " ... ".join(r["quote"] for r in find_table(MANUAL_MD, "Table 4-2")["rows"][1:]))
TBL_4_3 = tbl("src.table-4-3", "Table 4-3", 45, " ... ".join(r["quote"] for r in find_table(MANUAL_MD, "Table 4-3")["rows"][1:]))
TBL_8_1 = tbl("src.table-8-1", "Table 8-1", 84, "Motor Name Part Numbers Available CIM ... Motors integral to a COTS sensor")
TBL_8_2 = tbl("src.table-8-2", "Table 8-2", 86, "Electrical Load Motor Controller Relay Module Pneumatics Controller")
TBL_8_3 = tbl("src.table-8-3", "Table 8-3", 91, "Branch Circuit Circuit Breaker Value Quantity Allowed Per Breaker")
TBL_8_4 = tbl("src.table-8-4", "Table 8-4", 92, "Application Minimum Wire Size")

# =====================================================================================================================
# PASS 4: Clock, EventKind, and Penalties
# =====================================================================================================================
# READING: Game.year=2017 from title "2017 Game & Season Manual"; Game.name="FIRST STEAMWORKS" from Section 2 p. 13.
# READING: 2017 manual omits a general continuous-foul cadence (G11/G17 specify 5 s); using 10 s default.
GAME = Game(
    id="game.2017",
    label="FIRST STEAMWORKS (2017)",
    sources=(SEC_2, SEC_4_1, SEC_4_2),
    alliances=C(2),
    robots_per_alliance=C(3),
    teams_per_alliance=C(4),
    match_end=I(150),
    momentary_under=D(3),
    continuous_over=D(10),
    evidence_cutoff=NS,
    year=2017,
    name="FIRST STEAMWORKS",
)

P_AUTO = Period(id="period.auto", label="AUTO", sources=(SEC_4_1,), kind=PeriodKind.PHASE, start=I(0), end=I(15), control=Control.AUTONOMOUS)
P_TELEOP = Period(id="period.teleop", label="TELEOP", sources=(SEC_4_1,), kind=PeriodKind.PHASE, start=I(15), end=I(150), control=Control.DRIVER_OPERATED)
P_ENDGAME = Period(id="period.endgame", label="Final 30 seconds", sources=(RULES["G20"], RULES["H11"]), kind=PeriodKind.WINDOW, start=I(120), end=I(150), control=NA)

# Event kinds (Section 3.4.2 p. 22 & Table 4-1 box p. 44: pressure threshold / pre-populated gears may change for District Champ / FIRST Champ).
EVT_REGULAR = EventKind(id="event.regular", label="Regional and District Qualifier events", sources=(SEC_3_4_2, TBL_4_1), level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
EVT_DISTRICT_CHAMP = EventKind(id="event.district-champ", label="District Championship events", sources=(SEC_3_4_2, TBL_4_1), level=EventLevel.DISTRICT_CHAMPIONSHIP)
EVT_CHAMP = EventKind(id="event.championship", label="FIRST Championship events", sources=(SEC_3_4_2, TBL_4_1), level=EventLevel.FIRST_CHAMPIONSHIP)

PEN_FOUL = Penalty(id="pen.foul", label="FOUL", sources=(TBL_4_2,), term="FOUL", points_to_opponent=P(5), effect=PenaltyEffect.POINTS_TO_OPPONENT)
PEN_TECH = Penalty(id="pen.tech-foul", label="TECH FOUL", sources=(TBL_4_2,), term="TECH FOUL", points_to_opponent=P(25), effect=PenaltyEffect.POINTS_TO_OPPONENT)
PEN_YELLOW = Penalty(id="pen.yellow-card", label="YELLOW CARD", sources=(TBL_4_2,), term="YELLOW CARD", points_to_opponent=P(0), effect=PenaltyEffect.WARNING)
PEN_RED = Penalty(id="pen.red-card", label="RED CARD", sources=(TBL_4_2,), term="RED CARD", points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED)
PEN_DISABLE = Penalty(id="pen.disabled", label="DISABLED", sources=(TBL_4_2,), term="DISABLED", points_to_opponent=P(0), effect=PenaltyEffect.DISABLED)
PEN_DQ = Penalty(id="pen.disqualified", label="DISQUALIFIED", sources=(TBL_4_2,), term="DISQUALIFIED", points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED)
PEN_WARN = Penalty(id="pen.verbal-warning", label="Verbal warning", sources=(RULES["S12"],), term=NS, points_to_opponent=P(0), effect=PenaltyEffect.WARNING)
PEN_HELD = Penalty(id="pen.match-held", label="MATCH held until corrected", sources=(RULES["G01"],), term=NS, points_to_opponent=P(0), effect=PenaltyEffect.MATCH_HELD)
PEN_BARRED = Penalty(id="pen.barred", label="Not allowed to participate in MATCH", sources=(RULES["S03"],), term=NS, points_to_opponent=P(0), effect=PenaltyEffect.BARRED)

ADD_TEAM = AddsUp(id="addup.yellow-to-red-team", label="Second YELLOW CARD converts to RED CARD (team)",
                  sources=(TBL_4_2, SEC_10_7), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED, per=Per.EACH_TEAM, levels=QUAL)
ADD_ALLIANCE = AddsUp(id="addup.yellow-to-red-alliance", label="Two YELLOW CARDS convert to RED CARD (playoff alliance)",
                      sources=(SEC_10_7,), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED, per=Per.EACH_ALLIANCE, levels=PLAYOFF)

# =====================================================================================================================
# PASS 5: Named Things, Zones, and Pieces
# =====================================================================================================================
T_ARENA = thing("thing.arena", "ARENA", [SEC_3], ThingKind.FIELD, term="ARENA")
T_FIELD = thing("thing.field", "FIELD", [SEC_3_2, FE_3], ThingKind.FIELD, part_of=[T_ARENA], term="FIELD")
T_CARPET = thing("thing.carpet", "FIELD carpet", [SEC_3_2], ThingKind.FIXED_STRUCTURE, part_of=[T_FIELD], term=NS)
T_GUARDRAIL = thing("thing.guardrail", "GUARDRAIL", [SEC_3_3, FE_02, FE_10], ThingKind.FIXED_STRUCTURE, part_of=[T_FIELD], term="GUARDRAIL")
T_GATE = thing("thing.gate", "GUARDRAIL gate", [SEC_3_3, FE_02, FE_10], ThingKind.MOVING_STRUCTURE, copies=C(4), part_of=[T_GUARDRAIL], term=NS)

D_FIELD_W = dim("dim.field-width", "FIELD width", [SEC_3_2], T_FIELD, Measure.WIDTH, band(L(27, "ft")))
D_FIELD_D = dim("dim.field-depth", "FIELD depth", [SEC_3_2], T_FIELD, Measure.DEPTH, band(L(Fraction(163, 3), "ft")))
D_GATE_W = dim("dim.gate-width", "Gate width", [SEC_3_3], T_GATE, Measure.WIDTH, band(L(38)))

# AIRSHIP and its elements
T_AIRSHIP = thing("thing.airship", "AIRSHIP", [SEC_3_4, FE_2, FE_3], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_ARENA], term="AIRSHIP")
T_PORT = thing("thing.port", "PORT", [SEC_3_4], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(3), part_of=[T_AIRSHIP], term="PORT")
T_ROTOR = thing("thing.rotor", "ROTOR", [SEC_3_4_1], ThingKind.MOVING_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(4), part_of=[T_AIRSHIP], term="ROTOR")
T_LIFT = thing("thing.lift", "LIFT", [SEC_3_5], ThingKind.MOVING_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(3), part_of=[T_AIRSHIP], term="LIFT")
T_STEAM_TANK = thing("thing.steam-tank", "STEAM TANK", [SEC_3_6], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_AIRSHIP], term="STEAM TANK")
T_DAVIT = thing("thing.davit", "DAVIT", [SEC_3_7], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(3), part_of=[T_AIRSHIP], term="DAVIT")
T_ROPE = thing("thing.rope", "ROPE", [SEC_3_8], ThingKind.MOVING_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(3), part_of=[T_AIRSHIP], term="ROPE")
T_TOUCHPAD = thing("thing.touchpad", "TOUCHPAD", [SEC_3_9], ThingKind.MOVING_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(3), part_of=[T_AIRSHIP], term="TOUCHPAD")
T_CRANK = thing("thing.crank", "CRANK", [SEC_3_4_2], ThingKind.MOVING_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, copies=C(3), part_of=[T_AIRSHIP], term="CRANK")
T_AXLE = thing("thing.axle", "AXLE", [SEC_3_4_2], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_AIRSHIP], term="AXLE")
T_HOPPER = thing("thing.hopper", "HOPPER", [SEC_3_10, FE_2, FE_3], ThingKind.MOVING_STRUCTURE, belongs=Belonging.SHARED, copies=C(5), part_of=[T_ARENA], term="HOPPER")

D_PORT_W = dim("dim.port-width", "PORT width", [SEC_3_4], T_PORT, Measure.WIDTH, band(L(13)))
D_PORT_H = dim("dim.port-height", "PORT height", [SEC_3_4], T_PORT, Measure.HEIGHT, band(L(Fraction(39, 2))))
D_TP_H = dim("dim.touchpad-height", "TOUCHPAD height above carpet", [SEC_3_9], T_TOUCHPAD, Measure.BOTTOM_ABOVE, band(L(58)), reference=T_CARPET)
D_HOP_W = dim("dim.hopper-width", "HOPPER container width", [SEC_3_10], T_HOPPER, Measure.WIDTH, band(L(Fraction(53, 2))))
D_HOP_D = dim("dim.hopper-depth", "HOPPER container depth", [SEC_3_10], T_HOPPER, Measure.DEPTH, band(L(Fraction(93, 4))))
D_HOP_H = dim("dim.hopper-height", "HOPPER container height", [SEC_3_10], T_HOPPER, Measure.HEIGHT, band(L(46)))

# ALLIANCE WALL, PLAYER STATION, LOADING STATIONS, BOILER
T_ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", [SEC_3_11, FE_01, FE_04], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_FIELD], term="ALLIANCE WALL")
T_PLAYER_STATION = thing("thing.player-station", "PLAYER STATION", [SEC_3_11_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_ALLIANCE_WALL], term="PLAYER STATION")
T_PS_SHELF = thing("thing.player-station-shelf", "PLAYER STATION shelf", [SEC_3_11_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PLAYER_STATION], term=NS)
T_HOOK_LOOP = thing("thing.hook-and-loop", "PLAYER STATION hook-and-loop tape", [SEC_3_11_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PS_SHELF], term=NS)
T_OUTLET = thing("thing.power-outlet", "PLAYER STATION 120VAC power outlet", [SEC_3_11_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PLAYER_STATION], term=NS)
T_ETHERNET = thing("thing.ethernet-cable", "PLAYER STATION Ethernet cable", [SEC_3_11_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PLAYER_STATION], term=NS)
T_ESTOP = thing("thing.estop", "Emergency Stop (E-Stop) button", [SEC_3_11_1], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_TEAM, part_of=[T_PLAYER_STATION], term=NS)
T_BANNER = thing("thing.banner", "Team BANNER", [RULES["C10"], RULES["C11"]], ThingKind.TEAM_EQUIPMENT, belongs=Belonging.EACH_TEAM, term="BANNER")

T_OVERFLOW_LS = thing("thing.overflow-loading-station", "Overflow LOADING STATION", [SEC_3_11_2], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_ALLIANCE_WALL], term="Overflow LOADING STATION")
T_RETURN_LS = thing("thing.return-loading-station", "Return LOADING STATION", [SEC_3_11_3], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_ALLIANCE_WALL], term="Return LOADING STATION")
T_LOADING_STATION = thing("thing.loading-station", "LOADING STATION", [SEC_3_11_2, SEC_3_11_3], ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE, members=[T_OVERFLOW_LS, T_RETURN_LS], term="LOADING STATION")

T_BOILER = thing("thing.boiler", "BOILER", [SEC_3_11_4, FE_2, FE_3], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_ALLIANCE_WALL], term="BOILER")
T_HIGH_GOAL = thing("thing.high-goal", "High Efficiency GOAL", [SEC_3_11_4], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_BOILER], term=NS)
T_LOW_GOAL = thing("thing.low-goal", "Low Efficiency GOAL", [SEC_3_11_4], ThingKind.FIXED_STRUCTURE, belongs=Belonging.EACH_ALLIANCE, part_of=[T_BOILER], term=NS)
T_GOAL = thing("thing.goal", "GOAL", [SEC_3_11_4], ThingKind.GROUPING, belongs=Belonging.EACH_ALLIANCE, members=[T_HIGH_GOAL, T_LOW_GOAL], term="GOAL")

D_SHELF_W = dim("dim.shelf-width", "PLAYER STATION shelf width", [SEC_3_11_1], T_PS_SHELF, Measure.WIDTH, band(L(69)))
D_SHELF_D = dim("dim.shelf-depth", "PLAYER STATION shelf depth", [SEC_3_11_1], T_PS_SHELF, Measure.DEPTH, band(L(12)))
D_BOILER_W = dim("dim.boiler-width", "BOILER base width", [SEC_3_11_4], T_BOILER, Measure.WIDTH, band(L(42)))
D_BOILER_D = dim("dim.boiler-depth", "BOILER base depth", [SEC_3_11_4], T_BOILER, Measure.DEPTH, band(L(42)))
D_BOILER_H = dim("dim.boiler-height", "BOILER height", [SEC_3_11_4], T_BOILER, Measure.HEIGHT, band(L(97)))
D_HG_DIA = dim("dim.high-goal-diameter", "High Efficiency GOAL diameter", [SEC_3_11_4], T_HIGH_GOAL, Measure.DIAMETER, band(L(Fraction(43, 2))))
D_HG_H = dim("dim.high-goal-height", "High Efficiency GOAL opening height", [SEC_3_11_4], T_HIGH_GOAL, Measure.BOTTOM_ABOVE, band(L(97)), reference=T_CARPET)
D_LG_W = dim("dim.low-goal-width", "Low Efficiency GOAL width", [SEC_3_11_4], T_LOW_GOAL, Measure.WIDTH, band(L(25)))
D_LG_H = dim("dim.low-goal-height", "Low Efficiency GOAL height", [SEC_3_11_4], T_LOW_GOAL, Measure.HEIGHT, band(L(Fraction(35, 4))))
D_LG_BOT = dim("dim.low-goal-bottom", "Low Efficiency GOAL bottom height", [SEC_3_11_4], T_LOW_GOAL, Measure.BOTTOM_ABOVE, band(L(18)), reference=T_CARPET)

# Zones (Section 3.1)
Z_FIELD = zone("zone.field", "FIELD", [SEC_3_2], belongs=Belonging.SHARED, term="FIELD")
Z_OUTSIDE_FIELD = zone("zone.outside-field", "Outside the FIELD", [RULES["S05"]], belongs=Belonging.SHARED, term=NS)
Z_ALLIANCE_STATION = zone("zone.alliance-station", "ALLIANCE STATION", [SEC_3_1, FE_4], tape=Tape.INCLUDED, term="ALLIANCE STATION")
Z_BASE_LINE = zone("zone.base-line", "BASE LINE", [SEC_3_1], form=ZoneForm.PLANE, tape=Tape.INCLUDED, term="BASE LINE")
Z_KEY = zone("zone.key", "KEY", [SEC_3_1], tape=Tape.INCLUDED, term="KEY")
Z_LAUNCHPAD = zone("zone.launchpad", "LAUNCHPAD", [SEC_3_1], tape=Tape.INCLUDED, term="LAUNCHPAD")
Z_LAUNCHPAD_LINE = zone("zone.launchpad-line", "LAUNCHPAD LINE", [SEC_3_1], form=ZoneForm.PLANE, tape=Tape.INCLUDED, term="LAUNCHPAD LINE")
Z_LOADING_LANE = zone("zone.loading-lane", "LOADING LANE", [SEC_3_1], tape=Tape.INCLUDED, term="LOADING LANE")
Z_NEUTRAL_ZONE = zone("zone.neutral-zone", "NEUTRAL ZONE", [SEC_3_1], belongs=Belonging.SHARED, tape=Tape.EXCLUDED, term="NEUTRAL ZONE")
Z_RETRIEVAL_ZONE = zone("zone.retrieval-zone", "RETRIEVAL ZONE", [SEC_3_1], tape=Tape.INCLUDED, term="RETRIEVAL ZONE")
Z_STARTING_LINE = zone("zone.starting-line", "STARTING LINE", [SEC_3_1], form=ZoneForm.PLANE, tape=Tape.INCLUDED, term="STARTING LINE")
Z_CHUTE = zone("zone.loading-chute", "LOADING STATION chute", [RULES["S08"]], term=NS)

D_AS_W = dim("dim.alliance-station-width", "ALLIANCE STATION width", [SEC_3_1], Z_ALLIANCE_STATION, Measure.WIDTH, band(L(Fraction(555, 2))))
D_AS_D = dim("dim.alliance-station-depth", "ALLIANCE STATION depth", [SEC_3_1], Z_ALLIANCE_STATION, Measure.DEPTH, band(L(Fraction(423, 4))))

# Game Pieces: FUEL & GEAR (Section 3.12, Section 4.2)
PC_FUEL = Piece(id="piece.fuel", label="FUEL", sources=(SEC_3_12_1,), term="FUEL", shape=Shape.BALL, firmness=Firmness.RIGID, belongs=Belonging.SHARED)
PC_GEAR = Piece(id="piece.gear", label="GEAR", sources=(SEC_3_12_2,), term="GEAR", shape=Shape.CYLINDER, firmness=Firmness.RIGID, belongs=Belonging.SHARED)
T_GAME_PIECE = thing("thing.game-piece", "GAME PIECE", [SEC_3_12_1, SEC_3_12_2], ThingKind.GROUPING, members=[PC_FUEL, PC_GEAR], term="GAME PIECE")

D_FUEL_DIA = dim("dim.fuel-diameter", "FUEL diameter", [SEC_3_12_1], PC_FUEL, Measure.DIAMETER, band(L(5)))
D_FUEL_M = dim("dim.fuel-mass", "FUEL mass", [SEC_3_12_1], PC_FUEL, Measure.MASS, band(M(Fraction(13, 5), "oz")))
D_GEAR_DIA = dim("dim.gear-diameter", "GEAR diameter", [SEC_3_12_2], PC_GEAR, Measure.DIAMETER, band(L(11)))
D_GEAR_T = dim("dim.gear-thickness", "GEAR thickness", [SEC_3_12_2], PC_GEAR, Measure.HEIGHT, band(L(2)))
D_GEAR_M = dim("dim.gear-mass", "GEAR mass", [SEC_3_12_2], PC_GEAR, Measure.MASS, band(M(Fraction(92, 5), "oz")))

# READING: FUEL total = 6*10 (preload pool) + 2*20 (loading lanes) + 5*(100 +/- 4) (hoppers) = 580 to 620 (600 nominal).
SUP_FUEL_TOTAL = Supply(id="supply.fuel-total", label="Total FUEL in ARENA", sources=(SEC_4_2,),
                        piece=PC_FUEL, at=T_ARENA, whose=Belonging.SHARED, least=C(580), most=C(620), chosen=Choice.FIXED, share_of=())
SUP_FUEL_LANE = Supply(id="supply.fuel-lane", label="FUEL staged in each LOADING LANE", sources=(SEC_4_2,),
                       piece=PC_FUEL, at=own(Z_LOADING_LANE), whose=Belonging.EACH_ALLIANCE, least=C(20), most=C(50),
                       chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_FUEL_TOTAL,))
SUP_FUEL_HOPPER = Supply(id="supply.fuel-hopper", label="FUEL staged in each HOPPER", sources=(SEC_4_2,),
                         piece=PC_FUEL, at=T_HOPPER, whose=Belonging.SHARED, least=C(96), most=C(104),
                         chosen=Choice.FIXED, share_of=(SUP_FUEL_TOTAL,))

# READING: GEAR total = 6 (preload pool) + 2*18 (loading lanes) + 2*1 (reserve) + 2*3 (pre-populated Table 3-1) = 50.
SUP_GEAR_TOTAL = Supply(id="supply.gear-total", label="Total GEARS in ARENA", sources=(SEC_4_2, TBL_3_1),
                        piece=PC_GEAR, at=T_ARENA, whose=Belonging.SHARED, least=C(50), most=C(50), chosen=Choice.FIXED, share_of=())
SUP_GEAR_LANE = Supply(id="supply.gear-lane", label="GEARS staged in each LOADING LANE", sources=(SEC_4_2,),
                       piece=PC_GEAR, at=own(Z_LOADING_LANE), whose=Belonging.EACH_ALLIANCE, least=C(18), most=C(21),
                       chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_GEAR_TOTAL,))
SUP_GEAR_RESERVE = Supply(id="supply.gear-reserve", label="Reserve GEAR on each AIRSHIP", sources=(SEC_3_4_2, SEC_4_2),
                          piece=PC_GEAR, at=own(T_AIRSHIP), whose=Belonging.EACH_ALLIANCE, least=C(1), most=C(1),
                          chosen=Choice.FIXED, share_of=(SUP_GEAR_TOTAL,))

# People (Section 4.5, Table 4-3)
T_COACH = thing("thing.coach", "COACH", [TBL_4_3], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term="COACH")
T_DRIVER = thing("thing.driver", "DRIVER", [TBL_4_3], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term="DRIVER")
T_HUMAN = thing("thing.human-player", "HUMAN PLAYER", [TBL_4_3], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term="HUMAN PLAYER")
T_PILOT = thing("thing.pilot", "PILOT", [TBL_4_3], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term="PILOT")
T_DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", [SEC_4_5, TBL_4_3], ThingKind.GROUPING, belongs=Belonging.EACH_TEAM,
                     members=[T_COACH, T_DRIVER, T_HUMAN, T_PILOT], term="DRIVE TEAM")
T_DRIVERS_HPS = thing("thing.drivers-and-hps", "DRIVERS and HUMAN PLAYERS", [TBL_4_3], ThingKind.GROUPING,
                      belongs=Belonging.EACH_TEAM, members=[T_DRIVER, T_HUMAN], term=NS)
T_DRIVERS_COACHES = thing("thing.drivers-and-coaches", "DRIVERS and COACHES", [RULES["G03"]], ThingKind.GROUPING,
                          belongs=Belonging.EACH_TEAM, members=[T_DRIVER, T_COACH], term=NS)
T_ALLIANCE_PEOPLE = thing("thing.alliance-drive-teams", "ALLIANCE DRIVE TEAM members", [SEC_4_5], ThingKind.GROUPING,
                          belongs=Belonging.EACH_ALLIANCE, members=[T_COACH, T_DRIVER, T_HUMAN, T_PILOT], term=NS)
T_PIT_CREW = thing("thing.pit-crew", "Pit Crew member", [RULES["T10"]], ThingKind.PERSON, belongs=Belonging.EACH_TEAM, term=NS)

# Robot & Core Parts
T_ROBOT = thing("thing.robot", "ROBOT", [RULES["I01"]], ThingKind.ROBOT, belongs=Belonging.EACH_ROBOT, term="ROBOT")
SUP_FUEL_PRELOAD = Supply(id="supply.fuel-preload", label="FUEL preloaded on each ROBOT", sources=(SEC_4_2, RULES["G01"]),
                          piece=PC_FUEL, at=own(T_ROBOT), whose=Belonging.EACH_ROBOT, least=C(0), most=C(10),
                          chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_FUEL_TOTAL,))
SUP_GEAR_PRELOAD = Supply(id="supply.gear-preload", label="GEAR preloaded on each ROBOT", sources=(SEC_4_2, RULES["G01"]),
                          piece=PC_GEAR, at=own(T_ROBOT), whose=Belonging.EACH_ROBOT, least=C(0), most=C(1),
                          chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_GEAR_TOTAL,))

R_LOADING_OUT = Route(id="route.loading-station-out", label="Feed GAME PIECES through LOADING STATION slot",
                      sources=(SEC_3_11_2, SEC_3_11_3, RULES["H08"]), pieces=(PC_FUEL, PC_GEAR),
                      from_place=own(Z_LOADING_LANE), to_place=Z_FIELD, through=(own(T_LOADING_STATION),),
                      moved_by=T_DRIVERS_HPS, during=(P_TELEOP,), takes=NS)
R_GEAR_LIFT = Route(id="route.gear-via-lift", label="Transfer GEAR from ROBOT to PILOT via LIFT",
                    sources=(SEC_3_5, RULES["G26"]), pieces=(PC_GEAR,), from_place=Z_FIELD,
                    to_place=own(T_AIRSHIP), through=(own(T_LIFT),), moved_by=T_ROBOT, during=(WMATCH,), takes=NS)

T_FRAME_PERIM = thing("thing.frame-perimeter", "FRAME PERIMETER", [RULES["R01"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], roles=[PartRole.PERIMETER], term="FRAME PERIMETER")
T_BUMPERS = thing("thing.bumpers", "BUMPERS", [RULES["R22"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], roles=[PartRole.BUMPERS], term="BUMPER")
T_BATTERY = thing("thing.battery", "ROBOT battery", [RULES["R37"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], roles=[PartRole.BATTERY], term=NS)
T_BATT_CONN = thing("thing.battery-connector", "Anderson SB battery connector", [RULES["R04"], RULES["R44"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BATTERY], roles=[PartRole.BATTERY_CONNECTOR], term=NS)
T_OP_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", [RULES["R97"]], ThingKind.TEAM_EQUIPMENT, belongs=Belonging.EACH_TEAM, roles=[PartRole.OPERATOR_CONSOLE], term="OPERATOR CONSOLE")

T_ROBOT_NO_BUMPERS = thing("thing.robot-excluding-bumpers", "ROBOT (excluding BUMPERS)", [RULES["R01"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], leaves_out=[T_BUMPERS], term=NS)
T_MINOR_PROTRUSION = thing("thing.minor-protrusion", "Minor protrusion", [RULES["R01"], RULES["R02"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_COMPONENT = thing("thing.component", "COMPONENT", [SEC_8_1], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term="COMPONENT")
T_MECHANISM = thing("thing.mechanism", "MECHANISM", [SEC_8_1], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term="MECHANISM")
Z_BUMPER_ZONE = zone("zone.bumper-zone", "BUMPER ZONE", [RULES["R23"]], belongs=Belonging.EACH_ROBOT, top=L(7), term="BUMPER ZONE")

# Electrical/Pneumatic holders (Pass 5: created before Pass 7 tables)
T_PDP = thing("thing.pdp", "Power Distribution Panel (PDP)", [RULES["R44"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term="PDP")
T_BREAKER_CH = thing("thing.pdp-breaker", "PDP branch circuit breaker", [RULES["R56"], TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_PDP], term=NS)
T_MOTOR_CTRL = thing("thing.motor-controller", "Motor Controller", [RULES["R34"], TBL_8_2, TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH], term=NS)
T_RELAY_MOD = thing("thing.relay-module", "Relay Module", [RULES["R34"], TBL_8_2, TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH], term=NS)
T_PCM = thing("thing.pcm", "Pneumatics Control Module (PCM)", [RULES["R34"], TBL_8_2, TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH], term="PCM")
T_PCM_CH = thing("thing.pcm-channel", "PCM solenoid channel", [TBL_8_2], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_PCM], term=NS)
T_VRM = thing("thing.vrm", "Voltage Regulator Module (VRM)", [RULES["R51"], TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH], term="VRM")
T_ROBORIO = thing("thing.roborio", "roboRIO", [RULES["R61"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_RADIO = thing("thing.radio", "Wireless Bridge (Radio)", [RULES["R62"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_RSL = thing("thing.rsl", "Robot Signal Light (RSL)", [RULES["R70"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term="RSL")
T_MAIN_BREAKER = thing("thing.main-breaker", "120A main circuit breaker", [RULES["R44"], RULES["R47"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_CUSTOM_CIRCUIT = thing("thing.custom-circuit", "CUSTOM CIRCUIT", [RULES["R49"], TBL_8_2, TBL_8_3], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BREAKER_CH, T_MOTOR_CTRL, T_RELAY_MOD, T_PCM_CH], term="CUSTOM CIRCUIT")
T_ACTUATOR = thing("thing.actuator", "Motor or actuator", [RULES["R32"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_PNEUM = thing("thing.pneumatic-item", "Pneumatic component", [RULES["R79"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
T_TEAM_ROPE = thing("thing.team-rope", "Team-supplied ROPE", [RULES["I04"]], ThingKind.TEAM_EQUIPMENT, belongs=Belonging.EACH_TEAM, term=NS)

# NotStated facts for 2017 robot envelope (R03 bounds full box including bumpers/extensions)
NS_START_PERIM = NotStated(
    id="ns.starting-perimeter", label="No starting perimeter length limit stated",
    role=PartRole.PERIMETER, measure=Measure.PERIMETER, stage=MSTART,
    reason="R03 bounds the overall robot volume to either 36x40x24 in. or 30x32x36 in. rather than a perimeter length; searched Sections 7 and 8.",
)
NS_START_EXT = NotStated(
    id="ns.starting-extension", label="No fixed numeric starting extension bound beyond zero",
    role=PartRole.ROBOT, measure=Measure.EXTENSION, stage=MSTART,
    reason="R02 forbids extension outside FRAME PERIMETER at MATCH start except BUMPERS and minor protrusions (no fixed numeric tolerance printed in R02); searched Sections 7 and 8.",
)
NS_PLAY_EXT = NotStated(
    id="ns.play-extension", label="No extension limit beyond FRAME PERIMETER in play stated",
    role=PartRole.ROBOT, measure=Measure.EXTENSION, stage=WMATCH,
    reason="G04 and R03 constrain the robot during play to its inspected volume box (36x40x24 in. or 30x32x36 in.) rather than an extension beyond FRAME PERIMETER; searched Sections 7 and 8.",
)

# =====================================================================================================================
# PASS 6: States, Boiler Fractional kPa, Rotors, Awards, and Caps
# =====================================================================================================================
# 1. Boiler FUEL events (NO direct Points Award — accumulated via WeightedCount in ninths of kPa!)
ACH_AUTO_FUEL_HIGH = ach(
    "ach.auto-fuel-high", "FUEL scored in High Efficiency GOAL (AUTO)", [SEC_4_3, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(PC_FUEL, own(T_HIGH_GOAL)), when=(P_AUTO,)), term=NS,
)
ACH_AUTO_FUEL_LOW = ach(
    "ach.auto-fuel-low", "FUEL scored in Low Efficiency GOAL (AUTO)", [SEC_4_3, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(PC_FUEL, own(T_LOW_GOAL)), when=(P_AUTO,)), term=NS,
)
ACH_TELEOP_FUEL_HIGH = ach(
    "ach.teleop-fuel-high", "FUEL scored in High Efficiency GOAL (TELEOP)", [SEC_4_3, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(PC_FUEL, own(T_HIGH_GOAL)), when=(P_TELEOP,)), term=NS,
)
ACH_TELEOP_FUEL_LOW = ach(
    "ach.teleop-fuel-low", "FUEL scored in Low Efficiency GOAL (TELEOP)", [SEC_4_3, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(PC_FUEL, own(T_LOW_GOAL)), when=(P_TELEOP,)), term=NS,
)

# READING: MODEL_VERSION = 34 exact integer ninths-of-kPa accumulator carrying over from AUTO to TELEOP:
#   AUTO High = 1 kPa (9/9), AUTO Low = 1/3 kPa (3/9), TELEOP High = 1/3 kPa (3/9), TELEOP Low = 1/9 kPa (1/9).
#   Each full 9 ninths = 1 whole kPa = 1 match point (floor division). Unbounded total kPa (Section 4.3 p. 44).
ACH_BOILER_KPA = ach(
    "ach.boiler-kpa", "Accumulated pressure (whole kPa)", [SEC_4_3, TBL_4_1], Actor.ALLIANCE,
    CountAtLeast(
        counts=(
            WeightedCount(item=ACH_AUTO_FUEL_HIGH, weight=9),
            WeightedCount(item=ACH_AUTO_FUEL_LOW, weight=3),
            WeightedCount(item=ACH_TELEOP_FUEL_HIGH, weight=3),
            WeightedCount(item=ACH_TELEOP_FUEL_LOW, weight=1),
        ),
        at_least=C(9),
        whose=Whose.OWN,
        repeats=True,
    ),
    term="Pressure accumulation",
)
AW_BOILER_KPA = awd(
    "award.boiler-kpa", "Pressure accumulation", [SEC_4_3, TBL_4_1], ACH_BOILER_KPA, P(1),
    during=(), assessed=CheckedAt(at=I(150), reached_by=I(150)), credit_event=NA, term="Pressure accumulation",
)

# 40 kPa threshold bonus (1 RP Quals / 20 match points Playoffs; may increase at District/FIRST Championships)
ACH_KPA_BONUS = ach(
    "ach.kpa-bonus", "40 kPa pressure threshold", [SEC_4_3, TBL_4_1], Actor.ALLIANCE,
    CountAtLeast(
        counts=(ACH_BOILER_KPA,),
        at_least=C(40),
        instead=(OtherThreshold(at_least=NS, if_reached=(), events=(EVT_DISTRICT_CHAMP, EVT_CHAMP)),),
        whose=Whose.OWN,
    ),
    term=NS,
)
AW_KPA_BONUS_RP = awd("award.kpa-bonus-rp", "Pressure threshold RP", [TBL_4_1], ACH_KPA_BONUS, RP(1),
                      during=(), assessed=CheckedAt(at=I(150), reached_by=I(150)), levels=QUAL, credit_event=NA, term=NS)
AW_KPA_BONUS_PLAYOFF = awd("award.kpa-bonus-playoff", "Pressure threshold bonus (Playoffs)", [TBL_4_1], ACH_KPA_BONUS, P(20),
                           during=(), assessed=CheckedAt(at=I(150), reached_by=I(150)), levels=PLAYOFF, credit_event=NA, term=NS)

# 2. AUTO mobility (5 pts per robot breaking BASE LINE vertical plane with bumpers during AUTO)
ACH_AUTO_MOBILITY = ach(
    "ach.auto-mobility", "AUTO mobility", [TBL_4_1], Actor.ROBOT,
    Observed(nature=STATE, judged_by=OFF, ever_in=(P_AUTO,),
             conditions=(in_zone(T_BUMPERS, [own(Z_BASE_LINE)], ZoneTest.PARTLY_IN),)),
    term="AUTO mobility",
)
AW_AUTO_MOBILITY = awd(
    "award.auto-mobility", "AUTO mobility", [TBL_4_1], ACH_AUTO_MOBILITY, P(5),
    during=(P_AUTO,), assessed=CheckedAt(at=I(15), reached_by=NA, any_moment=True), credit_event=CreditEvent.REACHED, term="AUTO mobility",
)
CAP_AUTO_MOBILITY = Cap(id="cap.auto-mobility", label="At most 1 AUTO mobility per ROBOT", sources=(TBL_4_1,),
                        over=(AW_AUTO_MOBILITY,), per=CapScope.EACH_ROBOT, most=C(1))

# 3. ROTOR engagement (60 AUTO / 40 TELEOP, max 4 total per alliance; all 4 = 1 RP Quals / 100 pts Playoffs)
ACH_ROTOR_TURNING = ach(
    "ach.rotor-turning", "ROTOR engaged and turning", [SEC_3_4_2, TBL_4_1], Actor.ALLIANCE,
    Observed(nature=EVENT, judged_by=FSYS, involves=(own(T_ROTOR),)),
    term="ROTOR engagement",
)
AW_ROTOR_AUTO = awd(
    "award.rotor-auto", "ROTOR engagement (AUTO)", [TBL_4_1], ACH_ROTOR_TURNING, P(60),
    during=(P_AUTO,), assessed=CountedUntil(until=I(15)), credit_event=CreditEvent.SENSED, term="ROTOR engagement",
)
AW_ROTOR_TELEOP = awd(
    "award.rotor-teleop", "ROTOR engagement (TELEOP)", [TBL_4_1], ACH_ROTOR_TURNING, P(40),
    during=(P_TELEOP,), assessed=CountedUntil(until=I(150)), credit_event=CreditEvent.SENSED, term="ROTOR engagement",
)
CAP_ROTORS = Cap(id="cap.rotors-4", label="At most 4 ROTORS scored per ALLIANCE", sources=(SEC_3_4_2, TBL_4_1),
                 over=(AW_ROTOR_AUTO, AW_ROTOR_TELEOP), per=CapScope.EACH_ALLIANCE, most=C(4))

ACH_FOUR_ROTORS = ach(
    "ach.four-rotors", "All four ROTORS turning", [TBL_4_1], Actor.ALLIANCE,
    CountAtLeast(counts=(AW_ROTOR_AUTO, AW_ROTOR_TELEOP), at_least=C(4), whose=Whose.OWN),
    term=NS,
)
AW_FOUR_ROTORS_RP = awd("award.four-rotors-rp", "Four ROTORS RP", [TBL_4_1], ACH_FOUR_ROTORS, RP(1),
                        during=(), assessed=CheckedAt(at=I(150), reached_by=I(150)), levels=QUAL, credit_event=NA, term=NS)
AW_FOUR_ROTORS_PLAYOFF = awd("award.four-rotors-playoff", "Four ROTORS bonus (Playoffs)", [TBL_4_1], ACH_FOUR_ROTORS, P(100),
                             during=(), assessed=CheckedAt(at=I(150), reached_by=I(150)), levels=PLAYOFF, credit_event=NA, term=NS)

# 4. Ready for Takeoff (50 pts per TOUCHPAD triggered by a ROBOT at T=0)
ACH_READY_TAKEOFF = ach(
    "ach.ready-for-takeoff", "Ready for Takeoff", [SEC_3_9, TBL_4_1], Actor.ROBOT,
    Observed(nature=STATE, judged_by=FSYS, conditions=(touches(T_ROBOT, [own(T_TOUCHPAD)]),)),
    term="Ready for Takeoff",
)
AW_READY_TAKEOFF = awd(
    "award.ready-for-takeoff", "Ready for Takeoff", [TBL_4_1], ACH_READY_TAKEOFF, P(50),
    during=(P_TELEOP,), assessed=CheckedAt(at=I(150), reached_by=I(150)), credit_event=CreditEvent.CHECKED, term="Ready for Takeoff",
)
CAP_TAKEOFF_ROBOT = Cap(id="cap.takeoff-per-robot", label="At most 1 Ready for Takeoff per ROBOT", sources=(TBL_4_1,),
                        over=(AW_READY_TAKEOFF,), per=CapScope.EACH_ROBOT, most=C(1))

# 5. Match result Ranking Points (Quals only)
ACH_WIN = ach("ach.win", "Win", [TBL_4_1], Actor.ALLIANCE, Result.WIN, term="Win")
ACH_TIE = ach("ach.tie", "Tie", [TBL_4_1], Actor.ALLIANCE, Result.TIE, term="Tie")
AW_WIN = awd("award.win", "Win RP", [TBL_4_1], ACH_WIN, RP(2), assessed=CheckedAt(at=I(150), reached_by=I(150)), levels=QUAL, credit_event=NA, term="Win")
AW_TIE = awd("award.tie", "Tie RP", [TBL_4_1], ACH_TIE, RP(1), assessed=CheckedAt(at=I(150), reached_by=I(150)), levels=QUAL, credit_event=NA, term="Tie")


# =====================================================================================================================
# PASS 7 (PART A): Sections 5, 6, 7 (S03-S09, S12, C08, C10-C12, G01-G28, A01-A05, H01-H15) & T03, T10
# =====================================================================================================================
# --- Section 5: Safety Rules (S03-S09, S12; S01/S02/S10/S11 OUT_EVENT) ---
S03 = req("req.s03", "ROBOTS whose operation or design is dangerous or unsafe are not permitted", [RULES["S03"]],
          T_ROBOT, Must.MUST_NOT, when=(MSTART, WMATCH),
          consequences=(tier(give(PEN_BARRED), when=(MSTART,), combine=REP), tier(give(PEN_DISABLE), when=(WMATCH,), combine=REP)))
S("st.s03-1", "S03", rule_text("S03", "ROBOTS whose", "not permitted."), "MUST_NOT", T_ROBOT,
  "be dangerous or unsafe", demand=["JUDGED"], when=[MSTART, WMATCH],
  consequence=("STATED", "If before MATCH, barred; if during MATCH, DISABLED."), rows=[S03])

ACH_LED_GREEN = ach("ach.led-green", "LED strings are green", [RULES["S04"]], Actor.ELEMENT,
                    Observed(nature=STATE, judged_by=FSYS, involves=(T_ARENA,)), term=NS)
S04 = req("req.s04", "DRIVE TEAMS enter FIELD and PILOTS exit AIRSHIP only when LED strings are green", [RULES["S04"]],
          T_DRIVE_TEAM, Must.MUST_NOT, when=(MSTART, AMATCH),
          conditions=(in_state(ACH_LED_GREEN, False),),
          demands=(in_zone(T_DRIVE_TEAM, [Z_FIELD], ZoneTest.PARTLY_IN),),
          allowance=(Allowance.PERMITTED,),
          consequences=(tier(give(PEN_YELLOW), combine=REP),))
S("st.s04-1", "S04", rule_text("S04", "DRIVE TEAMS", "an FTA."), "MUST_NOT", T_DRIVE_TEAM,
  "enter FIELD or exit AIRSHIP unless LEDs green", demand=["PLACE"], object=[Z_FIELD, ACH_LED_GREEN],
  when=[MSTART, AMATCH], consequence=("STATED", "YELLOW CARD."), rows=[S04, ACH_LED_GREEN])

S05 = req("req.s05", "ROBOTS may not contact anything outside FIELD except brief GOAL incursions", [RULES["S05"]],
          T_ROBOT, Must.MUST_NOT, excludes=(own(T_GOAL),), when=(WMATCH,),
          demands=(in_zone(T_ROBOT, [Z_OUTSIDE_FIELD], ZoneTest.PARTLY_IN),),
          consequences=(tier(give(PEN_DISABLE), combine=REP),))
S("st.s05-1", "S05", rule_text("S05", "ROBOTS and", "GOALS."), "MUST_NOT", T_ROBOT,
  "contact anything outside FIELD", demand=["PLACE"], object=[Z_OUTSIDE_FIELD, "thing.goal:OWN"],
  when=[WMATCH], consequence=("STATED", "Offending ROBOT will be DISABLED."), rows=[S05])

S06 = req("req.s06", "DRIVE TEAMS (except PILOTS) may not extend body parts into FIELD during MATCH", [RULES["S06"]],
          T_DRIVERS_HPS, Must.MUST_NOT, when=(WMATCH,),
          demands=(in_zone(T_DRIVERS_HPS, [Z_FIELD], ZoneTest.PARTLY_IN),),
          consequences=(tier(give(PEN_YELLOW), combine=REP),))
S("st.s06-1", "S06", rule_text("S06", "DRIVE TEAMS", "during the MATCH."), "MUST_NOT", T_DRIVERS_HPS,
  "extend body part into FIELD", demand=["PLACE"], object=[Z_FIELD],
  when=[WMATCH], consequence=("STATED", "YELLOW CARD"), rows=[S06])

for _item, _lbl, _act, _obj, _q in (
    ("A", "PILOT may not contact ROTORS", "contact ROTORS", [own(T_ROTOR)], "A. contact ROTORS,"),
    ("B", "PILOT may not contact DAVITS", "contact DAVITS", [own(T_DAVIT)], "B. contact DAVITS,"),
    ("C", "PILOT may not reach outside any PORT", "reach outside any PORT", [own(T_PORT)], "C. reach outside any PORT"),
    ("D", "PILOT may not contact any deployed ROPE", "contact any deployed ROPE", [own(T_ROPE)], "D. contact any part of a deployed"),
):
    _r = req(f"req.s07-{_item.lower()}", _lbl, [RULES["S07"]], T_PILOT, Must.MUST_NOT,
             involves=tuple(_obj), when=(WMATCH,), consequences=(tier(give(PEN_YELLOW), combine=REP),))
    globals()[f"S07_{_item}"] = _r
    S(f"st.s07-{_item.lower()}-1", "S07", _q, "MUST_NOT", T_PILOT, _act, item=_item, demand=["JUDGED"],
      object=[f"{o.of.id}:{o.side.name}" for o in _obj], when=[WMATCH],
      consequence=("STATED", "YELLOW CARD"), rows=[_r])

S08 = req("req.s08", "DRIVE TEAMS may not contact chute interior or GAME PIECES inside chute", [RULES["S08"]],
          T_DRIVE_TEAM, Must.MUST_NOT, when=(WMATCH,),
          demands=(in_zone(T_DRIVE_TEAM, [own(Z_CHUTE)], ZoneTest.PARTLY_IN),),
          allowance=(Allowance.MOMENTARY,), consequences=(tier(give(PEN_FOUL), combine=REP),))
S("st.s08-1", "S08", rule_text("S08", "DRIVE TEAMS", "this rule."), "MUST_NOT", T_DRIVE_TEAM,
  "contact chute interior or piece in chute", demand=["PLACE"], object=["zone.loading-chute:OWN"],
  exceptions=[("EXCUSED", "momentary contact while feeding")], when=[WMATCH],
  consequence=("STATED", "FOUL."), rows=[S08, Z_CHUTE])

S09 = req("req.s09", "DRIVE TEAMS may only enter or exit FIELD through open gates", [RULES["S09"]],
          T_DRIVE_TEAM, Must.MUST, involves=(T_GATE, Z_FIELD), when=(MSTART, AMATCH),
          consequences=(tier(give(PEN_YELLOW), combine=REP),))
S("st.s09-1", "S09", rule_text("S09", "DRIVE TEAMS", "open gates."), "MUST", T_DRIVE_TEAM,
  "enter or exit FIELD only through open gates", demand=["JUDGED"], object=[T_GATE, Z_FIELD],
  when=[MSTART, AMATCH], consequence=("STATED", "YELLOW CARD."), rows=[S09])

S12 = req("req.s12", "PILOTS enter and exit AIRSHIP facing ladder, one rung at a time, after release", [RULES["S12"]],
          T_PILOT, Must.MUST, involves=(own(T_AIRSHIP),), when=(MSTART, AMATCH),
          consequences=(
              tier(give(PEN_WARN), combine=REP),
              tier(give(PEN_YELLOW), if_any=(Trigger.OTHER_STATED,), stated="jumped off AIRSHIP", combine=REP),
          ))
S("st.s12-1", "S12", rule_text("S12", "PILOTS may only", "your AIRSHIP."), "MUST", T_PILOT,
  "climb AIRSHIP ladder properly", demand=["JUDGED"], object=["thing.airship:OWN"],
  when=[MSTART, AMATCH], consequence=("STATED", "Verbal warning; YELLOW CARD if jumped off."), rows=[S12])

# --- Section 6: Conduct Rules in scope (C08, C10-C12) ---
C08 = req("req.c08", "Strategies aimed solely at forcing opponent to violate a rule are not allowed", [RULES["C08"]],
          T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
          consequences=(
              tier(give(PEN_FOUL), combine=REP),
              tier(give(PEN_YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), combine=REP),
              tier(Waive(rules=()), combine=ADD),
          ))
S("st.c08-1", "C08", rule_text("C08", "Strategies aimed", "targeted ALLIANCE."), "MUST_NOT", T_ROBOT,
  "force opponent to violate a rule", demand=["JUDGED"], when=[WMATCH],
  consequence=("STATED", "FOUL; if egregious or repeated, YELLOW CARD; forced violation waived."), rows=[C08])

C10 = req("req.c10", "Team BANNER must be installed properly in assigned PLAYER STATION holder", [RULES["C10"]],
          T_BANNER, Must.MUST, involves=(own(T_PLAYER_STATION),), when=(MSTART,),
          consequences=(tier(give(PEN_HELD), combine=REP),))
S("st.c10-1", "C10", rule_text("C10", "If brought to", "WALL."), "MUST", T_BANNER,
  "install BANNER properly in assigned PLAYER STATION", demand=["JUDGED"], object=["thing.player-station:OWN"],
  when=[MSTART], consequence=("STATED", "MATCH held until corrected or removed."), rows=[C10, T_BANNER])

C11 = req("req.c11", "Team BANNER may not be touched by any member of the ALLIANCE during a MATCH", [RULES["C11"]],
          T_ALLIANCE_PEOPLE, Must.MUST_NOT, when=(WMATCH,),
          demands=(touches(T_ALLIANCE_PEOPLE, [own(T_BANNER)]),),
          allowance=(Allowance.DAMAGE,), consequences=(tier(give(PEN_FOUL), combine=REP),))
S("st.c11-1", "C11", rule_text("C11", "During a MATCH,", "ALLIANCE"), "MUST_NOT", T_ALLIANCE_PEOPLE,
  "touch Team BANNER during MATCH", demand=["CONTACT"], object=["thing.banner:OWN"],
  exceptions=[("EXCUSED", "damaged or dangling BANNER")], when=[WMATCH],
  consequence=("STATED", "FOUL."), rows=[C11])

C12 = req("req.c12", "OPERATOR CONSOLE must be used in the Team's assigned PLAYER STATION", [RULES["C12"]],
          T_OP_CONSOLE, Must.MUST, involves=(own(T_PLAYER_STATION),), when=(MSTART, WMATCH),
          consequences=(tier(give(PEN_HELD), when=(MSTART,), combine=REP), tier(give(PEN_YELLOW), when=(WMATCH,), combine=REP)))
S("st.c12-1", "C12", rule_text("C12", "The OPERATOR CONSOLE", "Team sign."), "MUST", T_OP_CONSOLE,
  "be used in assigned PLAYER STATION", demand=["JUDGED"], object=["thing.player-station:OWN"],
  when=[MSTART, WMATCH], consequence=("STATED", "MATCH held before start; YELLOW CARD during MATCH."), rows=[C12])

# --- Section 7.1: Before the MATCH (G01, G01-1, G02, G03) ---
G01_START = req("req.g01-start", "ROBOT starts on FIELD carpet contacting ALLIANCE WALL diamond plate", [RULES["G01"]],
                T_ROBOT, Must.MUST, when=(MSTART,),
                demands=(
                    in_zone(T_ROBOT, [Z_FIELD], ZoneTest.ENTIRELY_IN),
                    touches(T_ROBOT, [T_CARPET], support=Support.SOME),
                    touches(T_ROBOT, [own(T_ALLIANCE_WALL)]),
                ),
                consequences=(tier(give(PEN_HELD), combine=REP), tier(give(PEN_DISABLE), if_any=(Trigger.NOT_QUICK_FIX,), combine=REP)))
G01_PRELOAD_FUEL = lim("limit.g01-f-fuel", "ROBOT supports at most 10 preloaded FUEL at MATCH start", [RULES["G01"], SEC_4_2],
                       PC_FUEL, Measure.COUNT, most=C(10), per=(Per.EACH_ROBOT,), when=(MSTART,), judged_by=OFF,
                       consequences=(tier(give(PEN_HELD), combine=REP), tier(give(PEN_DISABLE), if_any=(Trigger.NOT_QUICK_FIX,), combine=REP)))
G01_PRELOAD_GEAR = lim("limit.g01-f-gear", "ROBOT supports at most 1 preloaded GEAR at MATCH start", [RULES["G01"], SEC_4_2],
                       PC_GEAR, Measure.COUNT, most=C(1), per=(Per.EACH_ROBOT,), when=(MSTART,), judged_by=OFF,
                       consequences=(tier(give(PEN_HELD), combine=REP), tier(give(PEN_DISABLE), if_any=(Trigger.NOT_QUICK_FIX,), combine=REP)))
G01_ROPE = req("req.g01-1-rope", "Team-supplied ROPE must be stowed using retention strap/loop pad before MATCH", [RULES["G01"]],
               T_TEAM_ROPE, Must.MUST, when=(MSTART,), consequences=(tier(give(PEN_HELD), combine=REP),))
S("st.g01-1", "G01", rule_text("G01", "When placed on", "Section 4.2 MATCH Setup)."), "MUST", T_ROBOT,
  "meet MATCH start setup requirements", demand=["PLACE", "CONTACT", "SUPPORT"],
  object=[Z_FIELD, T_CARPET, "thing.alliance-wall:OWN"], when=[MSTART],
  consequence=("STATED", "MATCH held if quick remedy, else DISABLED."), rows=[G01_START])
S("st.g01-f-1", "G01", "supporting not more than 10 FUEL and 1 GEAR", "MUST", PC_FUEL,
  "preload count at most 10 FUEL and 1 GEAR", item="F", measure="COUNT", number=num(None, "10", "items"),
  object=[PC_GEAR], when=[MSTART], consequence=("STATED", "MATCH held if quick remedy, else DISABLED."),
  rows=[G01_PRELOAD_FUEL, G01_PRELOAD_GEAR])
S("st.g01-rope-1", "G01", rule_text("G01", "If a Team is using their own ROPE", "not deployed."), "MUST",
  T_TEAM_ROPE, "stow team ROPE before MATCH", demand=["JUDGED"], when=[MSTART],
  consequence=("STATED", "MATCH held or default ROPE installed."), rows=[G01_ROPE])

G02 = req("req.g02", "DRIVE TEAMS may not cause significant or repeated delays to MATCH start or reset", [RULES["G02"]],
          T_DRIVE_TEAM, Must.MUST_NOT, when=(MSTART, AMATCH),
          consequences=(tier(give(PEN_DISABLE), when=(MSTART,), combine=REP), tier(give(PEN_YELLOW), when=(AMATCH,), combine=REP)))
S("st.g02-1", "G02", rule_text("G02", "DRIVE TEAMS may not", "the MATCH."), "MUST_NOT", T_DRIVE_TEAM,
  "delay MATCH start or FIELD reset", demand=["JUDGED"], when=[MSTART, AMATCH],
  consequence=("STATED", "DISABLED before MATCH; YELLOW CARD after MATCH."), rows=[G02])

G03_A = req("req.g03-a", "DRIVERS and COACHES start in ALLIANCE STATION behind STARTING LINE", [RULES["G03"]],
            T_DRIVERS_COACHES, Must.MUST, when=(MSTART,),
            demands=(in_zone(T_DRIVERS_COACHES, [own(Z_ALLIANCE_STATION)], ZoneTest.ENTIRELY_IN),),
            consequences=(tier(give(PEN_HELD), combine=REP),))
G03_B = req("req.g03-b", "At least one PILOT must start on their AIRSHIP", [RULES["G03"]],
            T_PILOT, Must.MUST, when=(MSTART,),
            demands=(touches(T_PILOT, [own(T_AIRSHIP)], support=Support.SOME),),
            consequences=(tier(give(PEN_HELD), combine=REP),))
G03_C = req("req.g03-c", "HUMAN PLAYERS start behind STARTING LINE in ALLIANCE STATION or LOADING LANE", [RULES["G03"]],
            T_HUMAN, Must.MUST, when=(MSTART,),
            demands=(in_zone(T_HUMAN, [own(Z_ALLIANCE_STATION), own(Z_LOADING_LANE)], ZoneTest.ENTIRELY_IN),),
            consequences=(tier(give(PEN_HELD), combine=REP),))
S("st.g03-a-1", "G03", "DRIVERS and COACHES must be in their ALLIANCE STATION and behind the STARTING LINE", "MUST",
  T_DRIVERS_COACHES, "start in ALLIANCE STATION behind STARTING LINE", item="A", demand=["PLACE"],
  object=["zone.alliance-station:OWN", "zone.starting-line:OWN"], when=[MSTART],
  consequence=("STATED", "MATCH held until corrected."), rows=[G03_A])
S("st.g03-b-1", "G03", "At least one (1) PILOT must be on their AIRSHIP", "MUST",
  T_PILOT, "start on AIRSHIP", item="B", demand=["SUPPORT"], object=["thing.airship:OWN"], when=[MSTART],
  consequence=("STATED", "MATCH held until corrected."), rows=[G03_B])
S("st.g03-c-1", "G03", "HUMAN PLAYERS (that are not PILOTS) must be behind the STARTING LINE and in their ALLIANCE STATION or LOADING LANE", "MUST",
  T_HUMAN, "start behind STARTING LINE in ALLIANCE STATION or LOADING LANE", item="C", demand=["PLACE"],
  object=["zone.alliance-station:OWN", "zone.loading-lane:OWN", "zone.starting-line:OWN"], when=[MSTART],
  consequence=("STATED", "MATCH held until corrected."), rows=[G03_C])

# --- Section 7.2: ROBOT Restrictions (G04-G06) ---
# READING: R03 and G04 both constrain ROBOT to one of two volumes: A = 36x40x24 in., B = 30x32x36 in.
# Height bound uses max of the two volumes (36 in.) with or_meets for 24 in.; full volume box described in R03.
R03_H = lim("limit.r03-height", "ROBOT height constrained to inspected volume (36 in. max for B, 24 in. for A)",
            [RULES["R03"], RULES["G04"]], T_ROBOT, Measure.HEIGHT, most=L(36),
            when=(MSTART, WMATCH), judged_by=INSP,
            consequences=(tier(give(PEN_FOUL), when=(WMATCH,), combine=REP),
                          tier(give(PEN_RED), when=(WMATCH,), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP)))
R03_W = lim("limit.r03-width", "ROBOT width constrained to inspected volume (36 in. max for A, 30 in. for B)",
            [RULES["R03"], RULES["G04"]], T_ROBOT, Measure.WIDTH, most=L(36),
            when=(MSTART, WMATCH), judged_by=INSP)
R03_D = lim("limit.r03-depth", "ROBOT depth constrained to inspected volume (40 in. max for A, 32 in. for B)",
            [RULES["R03"], RULES["G04"]], T_ROBOT, Measure.DEPTH, most=L(40),
            when=(MSTART, WMATCH), judged_by=INSP)
S("st.g04-1", "G04", "A ROBOT may not exceed the volume for which it passed Inspection during the MATCH.", "MUST_NOT",
  T_ROBOT, "exceed inspected volume during MATCH", measure="HEIGHT", number=num(None, "36", "in"),
  when=[MSTART, WMATCH], consequence=("STATED", "FOUL. If strategic, RED CARD."), rows=[R03_H, R03_W, R03_D])
S("st.r03-1", "R03", rule_text("R03", "Maximum ROBOT size", "re-inspected)."), "MUST",
  T_ROBOT, "fit within 36x40x24 in. or 30x32x36 in. volume", measure="HEIGHT", number=num(None, "36", "in"),
  when=[MSTART, WMATCH], consequence=("NONE", ""), rows=[R03_H, R03_W, R03_D])

G05 = req("req.g05", "ROBOTS must remain in compliance with BUMPER rules throughout the MATCH", [RULES["G05"]],
          T_ROBOT, Must.MUST, involves=(own(T_BUMPERS),), when=(WMATCH,),
          consequences=(
              tier(give(PEN_FOUL), combine=REP),
              tier(give(PEN_DISABLE), if_any=(Trigger.OTHER_STATED,), stated="BUMPER segment detached or number/color indeterminate", combine=REP),
          ))
S("st.g05-1", "G05", rule_text("G05", "ROBOTS must be", "the MATCH."), "MUST", T_ROBOT,
  "comply with BUMPER rules during MATCH", demand=["JUDGED"], object=["thing.bumpers:OWN"],
  when=[WMATCH], consequence=("STATED", "FOUL; DISABLED if detached or indeterminate."), rows=[G05])

G06 = req("req.g06", "ROBOTS must not be re-enabled or tethered after MATCH without permission", [RULES["G06"]],
          T_DRIVE_TEAM, Must.MUST_NOT, involves=(own(T_ROBOT),), when=(AMATCH,),
          allowance=(Allowance.PERMITTED,), consequences=(tier(give(PEN_YELLOW), combine=REP),))
S("st.g06-1", "G06", rule_text("G06", "ROBOTS will not", "or a REFEREE."), "MUST_NOT", T_DRIVE_TEAM,
  "re-enable or tether ROBOT after MATCH", demand=["JUDGED"], object=["thing.robot:OWN"],
  when=[AMATCH], consequence=("STATED", "YELLOW CARD."), rows=[G06])

# --- Section 7.3: ROBOT to ROBOT Interaction (G07-G14) ---
ACH_TOUCHING_ROPE = ach("ach.touching-own-rope", "ROBOT contacting one of its own ALLIANCE'S ROPES", [RULES["G07"]],
                        Actor.ROBOT, Observed(nature=STATE, judged_by=OFF, conditions=(touches(T_ROBOT, [own(T_ROPE)]),)), term=NS)
G07 = req("req.g07", "ROBOTS may not contact opponent ROBOT touching its own ROPE", [RULES["G07"]],
          T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
          demands=(touches(T_ROBOT, [opp(ACH_TOUCHING_ROPE)]),),
          consequences=(tier(Deem(award=AW_READY_TAKEOFF, whom=Whom.AFFECTED_OPPONENT_ROBOTS, among=NA, at_violation=(), regardless=False), combine=ADD),))
S("st.g07-1", "G07", rule_text("G07", "ROBOTS may not", "ALLIANCE'S ROPES."), "MUST_NOT", T_ROBOT,
  "contact opponent touching its own ROPE", demand=["CONTACT"], object=["ach.touching-own-rope:OPPONENT", AW_READY_TAKEOFF],
  when=[WMATCH], consequence=("STATED", "Opposing ROBOT deemed to have triggered an un-triggered TOUCHPAD."), rows=[G07, ACH_TOUCHING_ROPE])

G08 = req("req.g08", "No destruction/inhibition via attachment, damage, tipping, entanglement, or GEAR on opponent", [RULES["G08"]],
          T_ROBOT, Must.MUST_NOT, involves=(opp(T_ROBOT), PC_GEAR), when=(WMATCH,),
          consequences=(tier(give(PEN_FOUL), give(PEN_YELLOW), combine=REP),
                        tier(give(PEN_RED), if_any=(Trigger.OTHER_STATED,), stated="harm or incapacitation occurs", combine=REP)))
S("st.g08-1", "G08", rule_text("G08", "Strategies aimed", "not allowed."), "MUST_NOT", T_ROBOT,
  "destroy or inhibit opponent ROBOTS", demand=["JUDGED"], object=["thing.robot:OPPONENT", PC_GEAR],
  when=[WMATCH], consequence=("STATED", "FOUL and YELLOW CARD; RED CARD if harm or incapacitation."), rows=[G08])

G09 = req("req.g09", "No deliberate or damaging contact inside opponent FRAME PERIMETER", [RULES["G09"]],
          T_ROBOT, Must.MUST_NOT, involves=(opp(T_ROBOT),), when=(WMATCH,),
          consequences=(tier(give(PEN_FOUL), give(PEN_YELLOW), combine=REP),))
S("st.g09-1", "G09", rule_text("G09", "Initiating deliberate", "not allowed."), "MUST_NOT", T_ROBOT,
  "initiate deliberate/damaging contact inside opponent FRAME PERIMETER", demand=["JUDGED"],
  object=["thing.robot:OPPONENT"], when=[WMATCH], consequence=("STATED", "FOUL and YELLOW CARD."), rows=[G09])

G10 = req("req.g10", "Two or more ROBOTS may not collude to shut down major parts of game play", [RULES["G10"]],
          T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
          consequences=(tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ALLIANCE), combine=REP),))
S("st.g10-1", "G10", rule_text("G10", "Two or more", "FIELD, etc."), "MUST_NOT", T_ROBOT,
  "collude to shut down major parts of gameplay", demand=["JUDGED"], when=[WMATCH],
  consequence=("STATED", "YELLOW CARD for the ALLIANCE."), rows=[G10])

ACH_PINNING = ach("ach.pinning", "Pinning an opponent ROBOT", [RULES["G11"]], Actor.ROBOT,
                  Observed(nature=STATE, judged_by=OFF, involves=(opp(T_ROBOT),)), term=NS)
G11_LIM = lim("limit.g11-pin-duration", "ROBOT may not pin an opponent ROBOT for more than 5 seconds", [RULES["G11"]],
              ACH_PINNING, Measure.DURATION, most=D(5), when=(WMATCH,), judged_by=OFF,
              consequences=(
                  tier(give(PEN_FOUL), give(PEN_FOUL, times=Every(interval=D(5))), combine=REP),
                  tier(give(PEN_TECH), give(PEN_TECH, times=Every(interval=D(5))), if_any=(in_zone(T_ROBOT, [opp(Z_KEY)], ZoneTest.PARTLY_IN),), combine=REP),
                  tier(give(PEN_RED), if_any=(AllOf(parts=(Trigger.OTHER_STATED, Trigger.EGREGIOUS)),), stated="extended and egregious (>15 s)", combine=ADD),
              ))
G11_SEP = lim("limit.g11-separation", "Pinning ROBOT must separate at least 6 ft. to end pin", [RULES["G11"]],
              T_ROBOT, Measure.DISTANCE, least=L(6, "ft"), reference=opp(T_ROBOT), when=(WMATCH,), judged_by=OFF,
              conditions=(in_state(ACH_PINNING, True),), consequences=(tier(give(PEN_FOUL), combine=REP),))
G11_WAIT = lim("limit.g11-repin-wait", "Pinning ROBOT must wait at least 3 s before pinning same ROBOT again", [RULES["G11"]],
               T_ROBOT, Measure.DURATION, least=D(3), when=(WMATCH,), judged_by=OFF,
               consequences=(tier(give(PEN_FOUL), combine=REP),))
S("st.g11-1", "G11", "ROBOTS may not pin an opponent’s ROBOT for more than five (5) seconds.", "MUST_NOT",
  ACH_PINNING, "pin opponent more than 5 s", measure="DURATION", number=num(None, "5", "s"),
  object=["thing.robot:OPPONENT", "zone.key:OPPONENT"], when=[WMATCH],
  consequence=("STATED", "FOUL (+FOUL/5s); TECH FOUL (+TECH/5s) in opponent KEY; RED CARD if extended and egregious."),
  rows=[G11_LIM, ACH_PINNING])
S("st.g11-2", "G11", "A ROBOT will be considered pinned until the ROBOTS have separated by at least six (6) feet.", "MUST",
  T_ROBOT, "separate at least 6 ft", measure="DISTANCE", number=num("6", None, "ft"),
  object=["thing.robot:OPPONENT"], when=[WMATCH], consequence=("ELSEWHERE", "G11"), rows=[G11_SEP])
S("st.g11-3", "G11", "The pinning ROBOT(s) must then wait for at least three (3) seconds before attempting to pin the same ROBOT again.", "MUST",
  T_ROBOT, "wait at least 3 s before re-pinning", measure="DURATION", number=num("3", None, "s"),
  when=[WMATCH], consequence=("ELSEWHERE", "G11"), rows=[G11_WAIT])

ACH_FALLEN_RIGHTING = ach("ach.fallen-righting", "Fallen ROBOT attempting to right itself", [RULES["G12"]], Actor.ROBOT,
                          Observed(nature=STATE, judged_by=OFF), term=NS)
D_G12_GRACE = dim("dim.g12-grace", "Fallen ROBOT righting protection duration", [RULES["G12"]],
                  ACH_FALLEN_RIGHTING, Measure.DURATION, band(D(10)))
G12 = req("req.g12", "Fallen opponent ROBOT attempting to right itself has 10 s contact protection", [RULES["G12"]],
          T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
          demands=(touches(T_ROBOT, [opp(ACH_FALLEN_RIGHTING)]),),
          consequences=(tier(give(PEN_FOUL), combine=REP), tier(give(PEN_YELLOW), if_any=(Trigger.OTHER_STATED,), stated="intentional", combine=REP)))
S("st.g12-1", "G12", rule_text("G12", "Fallen (i.e. tipped", "comes first."), "MUST_NOT", T_ROBOT,
  "contact fallen opponent ROBOT during 10 s righting grace", demand=["CONTACT"],
  object=["ach.fallen-righting:OPPONENT"], when=[WMATCH],
  consequence=("STATED", "FOUL. If intentional, YELLOW CARD."), rows=[G12, ACH_FALLEN_RIGHTING, D_G12_GRACE])

G13 = req("req.g13", "ROBOT with any part in opponent RETRIEVAL ZONE may not contact opponent ROBOT", [RULES["G13"]],
          T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
          conditions=(in_zone(T_ROBOT, [opp(Z_RETRIEVAL_ZONE)], ZoneTest.PARTLY_IN),),
          demands=(touches(T_ROBOT, [opp(T_ROBOT)]),),
          consequences=(tier(give(PEN_TECH), combine=REP),))
S("st.g13-1", "G13", rule_text("G13", "A ROBOT with", "initiates the contact."), "MUST_NOT", T_ROBOT,
  "contact opponent while in opponent RETRIEVAL ZONE", demand=["CONTACT"],
  object=["thing.robot:OPPONENT", "zone.retrieval-zone:OPPONENT"], when=[WMATCH],
  consequence=("STATED", "TECH FOUL."), rows=[G13])

G14 = req("req.g14", "ROBOTS may not strategically or repeatedly support partner ROBOTS", [RULES["G14"]],
          T_ROBOT, Must.MUST_NOT, when=(WMATCH,),
          conditions=(in_state(ACH_FALLEN_RIGHTING, False),),
          demands=(touches(T_ROBOT, [own(T_ROBOT)], support=Support.SOME),),
          consequences=(tier(give(PEN_RED), combine=REP),))
S("st.g14-1", "G14", rule_text("G14", "Unless attempting", "or repeatedly."), "MUST_NOT", T_ROBOT,
  "support partner ROBOT strategically or repeatedly", demand=["SUPPORT"], object=["thing.robot:OWN"],
  when=[WMATCH], consequence=("STATED", "RED CARD."), rows=[G14])

# --- Section 7.4: FIELD Interaction (G15-G20, G20-1) ---
T_G15_ACTORS = thing("thing.g15-actors", "DRIVE TEAMS, ROBOTS, and OPERATOR CONSOLES", [RULES["G15"]],
                     ThingKind.GROUPING, belongs=Belonging.EACH_TEAM, members=[T_DRIVE_TEAM, T_ROBOT, T_OP_CONSOLE], term=NS)
G15_CONS = (
    tier(give(PEN_HELD), when=(MSTART,), combine=REP),
    tier(give(PEN_FOUL), when=(WMATCH,), combine=REP),
    tier(give(PEN_YELLOW), when=(WMATCH,), if_any=(Trigger.OTHER_STATED, Trigger.REPEATED), stated="extended", combine=REP),
    tier(give(PEN_DISABLE), when=(WMATCH,), if_any=(Trigger.OTHER_STATED,), stated="further damage likely", combine=ADD),
)
for _item, _verb, _ex in (
    ("A", "grabbing", (T_GAME_PIECE, own(T_ROPE))),
    ("B", "grasping", (T_GAME_PIECE, own(T_ROPE))),
    ("C", "attaching to", (T_GAME_PIECE, own(T_ROPE), own(T_HOOK_LOOP), own(T_OUTLET), own(T_ETHERNET))),
    ("D", "grappling", (T_GAME_PIECE, own(T_ROPE))),
    ("E", "hanging from", (T_GAME_PIECE, own(T_ROPE))),
    ("F", "deforming", (own(T_ROPE),)),
    ("G", "becoming entangled with", (own(T_ROPE),)),
    ("H", "damaging", ()),
):
    _r = req(f"req.g15-{_item.lower()}", f"Prohibited from {_verb} ARENA elements", [RULES["G15"]],
             T_G15_ACTORS, Must.MUST_NOT, excludes=_ex, when=(MSTART, WMATCH),
             conditions=(touches(T_G15_ACTORS, [T_ARENA]),), consequences=G15_CONS)
    globals()[f"G15_{_item}"] = _r
    S(f"st.g15-{_item.lower()}-1", "G15",
      f"DRIVE TEAMS, ROBOTS, and OPERATOR CONSOLES are prohibited from ... {_item}. {_verb.split()[0].capitalize()}",
      "MUST_NOT", T_G15_ACTORS, f"{_verb} ARENA elements", item=_item, demand=["JUDGED"],
      object=[T_ARENA], when=[MSTART, WMATCH],
      rows=[_r] + ([T_G15_ACTORS] if _item == "A" else []))

G16 = req("req.g16", "ROBOTS may not intentionally detach or leave parts on FIELD", [RULES["G16"]],
          T_ROBOT, Must.MUST_NOT, involves=(Z_FIELD,), when=(WMATCH,),
          consequences=(tier(give(PEN_RED), combine=REP),))
S("st.g16-1", "G16", rule_text("G16", "ROBOTS may not", "on the FIELD."), "MUST_NOT", T_ROBOT,
  "intentionally detach or leave parts on FIELD", demand=["JUDGED"], object=[Z_FIELD],
  when=[WMATCH], consequence=("STATED", "RED CARD"), rows=[G16])

ACH_IN_OPP_KEY = ach("ach.in-opponent-key", "ROBOT with BUMPERS in opponent's KEY", [RULES["G17"]], Actor.ROBOT,
                     Observed(nature=STATE, judged_by=OFF, conditions=(in_zone(T_BUMPERS, [opp(Z_KEY)], ZoneTest.PARTLY_IN),)), term=NS)
G17_LIM = lim("limit.g17-key-duration", "ROBOT may not stay in opponent KEY for more than 5 seconds", [RULES["G17"]],
              ACH_IN_OPP_KEY, Measure.DURATION, most=D(5), when=(WMATCH,), judged_by=OFF,
              conditions=(in_state(opp(ACH_PINNING), False),),
              consequences=(tier(give(PEN_FOUL), give(PEN_FOUL, times=Every(interval=D(5))), combine=REP),))
S("st.g17-1", "G17", rule_text("G17", "A ROBOT may not", "in the KEY)."), "MUST_NOT", ACH_IN_OPP_KEY,
  "stay in opponent KEY more than 5 s", measure="DURATION", number=num(None, "5", "s"),
  object=["zone.key:OPPONENT"], when=[WMATCH],
  consequence=("STATED", "FOUL, plus FOUL every 5 s not corrected."), rows=[G17_LIM, ACH_IN_OPP_KEY])

G18 = lim("limit.g18-robots-per-rope", "At most 1 ROBOT fully supported by a ROPE", [RULES["G18"]],
          T_ROBOT, Measure.COUNT, most=C(1), per=(Per.EACH_ITEM,), when=(WMATCH,), judged_by=OFF,
          conditions=(touches(T_ROBOT, [own(T_ROPE)], support=Support.ALL),),
          consequences=(tier(give(PEN_RED), combine=REP),))
S("st.g18-1", "G18", "No more than one (1) ROBOT may be fully supported by a ROPE.", "MUST_NOT", T_ROBOT,
  "more than 1 ROBOT fully supported by one ROPE", measure="COUNT", number=num(None, "1", "items"),
  object=["thing.rope:OWN"], when=[WMATCH], consequence=("STATED", "RED CARD."), rows=[G18])

G19 = req("req.g19", "ROBOT may only pull on a deployed ROPE supported only by DAVIT/carpet/ROBOT", [RULES["G19"]],
          T_ROBOT, Must.MUST, involves=(own(T_ROPE), own(T_DAVIT), T_CARPET), when=(WMATCH,),
          consequences=(tier(give(PEN_RED), combine=REP),))
S("st.g19-1", "G19", rule_text("G19", "A ROBOT may only", "combination thereof."), "MUST", T_ROBOT,
  "pull only on deployed ROPE", demand=["JUDGED"], object=["thing.rope:OWN", "thing.davit:OWN", T_CARPET],
  when=[WMATCH], consequence=("STATED", "RED CARD."), rows=[G19])

G20 = req("req.g20", "During final 30 s ROBOTS may not contact opposing ALLIANCE'S ROPE", [RULES["G20"]],
          T_ROBOT, Must.MUST_NOT, when=(P_ENDGAME,),
          demands=(touches(T_ROBOT, [opp(T_ROPE)]),),
          consequences=(
              tier(give(PEN_FOUL), combine=REP),
              tier(Deem(award=AW_READY_TAKEOFF, whom=Whom.AFFECTED_OPPONENT_ROBOTS, among=NA, at_violation=(), regardless=False),
                   if_any=(touches(T_ROBOT, [opp(T_ROBOT)]),), combine=ADD),
          ))
G20_1 = req("req.g20-1-climb", "ROBOT may only signal Ready for Takeoff by climbing a ROPE", [RULES["G20"]],
            T_ROBOT, Must.MUST, involves=(own(T_ROPE), own(T_TOUCHPAD)), when=(WMATCH,),
            consequences=(tier(give(PEN_RED), combine=REP),))
S("st.g20-1", "G20", rule_text("G20", "During the final", "ALLIANCE’S ROPE."), "MUST_NOT", T_ROBOT,
  "contact opponent ROPE during final 30 s", demand=["CONTACT"], object=["thing.rope:OPPONENT", AW_READY_TAKEOFF],
  when=[P_ENDGAME], consequence=("STATED", "FOUL; opponent deemed Ready for Takeoff if contact."), rows=[G20])
S("st.g20-climb-1", "G20", rule_text("G20", "A ROBOT may only signal", "climbing a ROPE."), "MUST", T_ROBOT,
  "trigger TOUCHPAD only by climbing a ROPE", demand=["JUDGED"], object=["thing.rope:OWN", "thing.touchpad:OWN"],
  when=[WMATCH], consequence=("STATED", "RED CARD"), rows=[G20_1])

# --- Section 7.5: GAME PIECE Interaction (G21-G28) ---
G21 = req("req.g21", "ROBOTS may not use GAME PIECES to ease or amplify FIELD element challenges", [RULES["G21"]],
          T_ROBOT, Must.MUST_NOT, involves=(T_GAME_PIECE, T_ARENA), when=(WMATCH,),
          consequences=(tier(give(PEN_YELLOW), combine=REP),))
S("st.g21-1", "G21", rule_text("G21", "ROBOTS may not", "or ROPES."), "MUST_NOT", T_ROBOT,
  "misuse GAME PIECES on FIELD elements", demand=["JUDGED"], object=[T_GAME_PIECE, T_ARENA],
  when=[WMATCH], consequence=("STATED", "YELLOW CARD."), rows=[G21])

G22 = req("req.g22", "ROBOTS may not intentionally eject GAME PIECES from FIELD except through BOILERS", [RULES["G22"]],
          T_ROBOT, Must.MUST_NOT, involves=(T_GAME_PIECE, Z_FIELD), excludes=(own(T_BOILER),), when=(WMATCH,),
          consequences=(tier(give(PEN_FOUL), combine=REP),))
S("st.g22-1", "G22", rule_text("G22", "ROBOTS may not", "BOILERS."), "MUST_NOT", T_ROBOT,
  "eject GAME PIECES from FIELD except via BOILERS", demand=["JUDGED"], object=[T_GAME_PIECE, Z_FIELD, "thing.boiler:OWN"],
  when=[WMATCH], consequence=("STATED", "FOUL."), rows=[G22])

G23 = req("req.g23", "ROBOT may only LAUNCH FUEL while in its LAUNCHPAD", [RULES["G23"]],
          T_ROBOT, Must.MUST_NOT, involves=(PC_FUEL,), when=(WMATCH,),
          conditions=(in_zone(T_BUMPERS, [own(Z_LAUNCHPAD)], ZoneTest.NOT_IN),),
          consequences=(tier(give(PEN_FOUL), combine=REP),))
S("st.g23-1", "G23", rule_text("G23", "A ROBOT may only", "with BUMPERS)."), "MUST_NOT", T_ROBOT,
  "LAUNCH FUEL outside own LAUNCHPAD", demand=["JUDGED"], object=[PC_FUEL, "zone.launchpad:OWN"],
  when=[WMATCH], consequence=("STATED", "FOUL."), rows=[G23])

G24 = req("req.g24", "ROBOT may not LAUNCH a GEAR", [RULES["G24"]], T_ROBOT, Must.MUST_NOT, involves=(PC_GEAR,),
          when=(WMATCH,), consequences=(tier(give(PEN_YELLOW), combine=REP),))
S("st.g24-1", "G24", "A ROBOT may not LAUNCH a GEAR.", "MUST_NOT", T_ROBOT,
  "LAUNCH a GEAR", demand=["JUDGED"], object=[PC_GEAR], when=[WMATCH], consequence=("STATED", "YELLOW CARD."), rows=[G24])

G25 = req("req.g25", "ROBOTS may not intentionally put FUEL in an AIRSHIP", [RULES["G25"]], T_ROBOT, Must.MUST_NOT,
          involves=(PC_FUEL, anyc(T_AIRSHIP)), when=(WMATCH,), consequences=(tier(give(PEN_YELLOW), combine=REP),))
S("st.g25-1", "G25", "ROBOTS may not intentionally put FUEL in an AIRSHIP.", "MUST_NOT", T_ROBOT,
  "put FUEL in an AIRSHIP", demand=["JUDGED"], object=[PC_FUEL, "thing.airship:ANY"],
  when=[WMATCH], consequence=("STATED", "YELLOW CARD."), rows=[G25])

G26 = req("req.g26", "Any GEAR transferred from ROBOT to PILOT must be done via a LIFT", [RULES["G26"]],
          T_ROBOT, Must.ONLY_THESE, among=(PC_GEAR,), involves=(R_GEAR_LIFT,), when=(WMATCH,),
          consequences=(tier(give(PEN_TECH), give(PEN_YELLOW), combine=REP),))
S("st.g26-1", "G26", rule_text("G26", "Any GEAR transferred", "via a LIFT."), "ONLY_THESE", T_ROBOT,
  "transfer GEARS to PILOT only via LIFT", among=[PC_GEAR], object=["route.gear-via-lift:OWN"],
  when=[WMATCH], consequence=("STATED", "TECH FOUL and YELLOW CARD."), rows=[G26])

G27 = lim("limit.g27", "ROBOTS may not control more than 1 GEAR at a time", [RULES["G27"]],
          PC_GEAR, Measure.COUNT, most=C(1), per=(Per.EACH_ROBOT,), when=(WMATCH,), judged_by=OFF,
          consequences=(tier(give(PEN_FOUL), combine=REP),
                        tier(give(PEN_TECH), give(PEN_YELLOW), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP)))
S("st.g27-1", "G27", "ROBOTS may not control more than one GEAR at a time.", "MUST_NOT", PC_GEAR,
  "control more than 1 GEAR", measure="COUNT", number=num(None, "1", "items"), when=[WMATCH],
  consequence=("STATED", "FOUL. If strategic, TECH FOUL and YELLOW CARD."), rows=[G27])

G28 = req("req.g28", "ROBOTS may not use forced air to affect FUEL outside volume of ROBOT", [RULES["G28"]],
          T_ROBOT, Must.MUST_NOT, involves=(PC_FUEL,), when=(WMATCH,),
          consequences=(tier(give(PEN_RED), combine=REP),))
S("st.g28-1", "G28", rule_text("G28", "ROBOTS may not", "of the ROBOT."), "MUST_NOT", T_ROBOT,
  "use forced air on FUEL outside ROBOT", demand=["JUDGED"], object=[PC_FUEL],
  when=[WMATCH], consequence=("STATED", "RED CARD."), rows=[G28])

# --- Section 7.6: AUTO Period Rules (A01-A05) ---
A01 = req("req.a01", "During AUTO DRIVE TEAM may not contact anything in front of STARTING LINES", [RULES["A01"]],
          T_DRIVE_TEAM, Must.MUST_NOT, involves=(own(Z_STARTING_LINE),), when=(P_AUTO,),
          allowance=(Allowance.SAFETY,), consequences=(tier(give(PEN_FOUL), combine=REP),))
S("st.a01-1", "A01", rule_text("A01", "During AUTO,", "equipment safety."), "MUST_NOT", T_DRIVE_TEAM,
  "contact anything in front of STARTING LINES in AUTO", demand=["JUDGED"], object=["zone.starting-line:OWN"],
  exceptions=[("EXCUSED", "personal or equipment safety")], when=[P_AUTO], consequence=("STATED", "FOUL."), rows=[A01])

A02 = req("req.a02", "During AUTO DRIVE TEAMS may not interact with ROBOTS or OPERATOR CONSOLES", [RULES["A02"]],
          T_DRIVE_TEAM, Must.MUST_NOT, involves=(own(T_ROBOT), own(T_OP_CONSOLE), own(T_ESTOP)), when=(P_AUTO,),
          allowance=(Allowance.SAFETY,), consequences=(tier(give(PEN_FOUL), give(PEN_YELLOW), combine=REP),))
S("st.a02-1", "A02", rule_text("A02", "During AUTO,", "ROBOT safety."), "MUST_NOT", T_DRIVE_TEAM,
  "interact with ROBOTS or OPERATOR CONSOLES in AUTO", demand=["JUDGED"],
  object=["thing.robot:OWN", "thing.operator-console:OWN", "thing.estop:OWN"],
  exceptions=[("EXCUSED", "personal, console, or E-Stop safety")], when=[P_AUTO],
  consequence=("STATED", "FOUL and YELLOW CARD."), rows=[A02])

A03 = req("req.a03", "During AUTO worn/held control devices must be disconnected from OPERATOR CONSOLE", [RULES["A03"]],
          T_DRIVERS_HPS, Must.MUST, involves=(own(T_OP_CONSOLE),), when=(P_AUTO,),
          consequences=(tier(give(PEN_FOUL), combine=REP),))
S("st.a03-1", "A03", rule_text("A03", "During AUTO,", "OPERATOR CONSOLE."), "MUST", T_DRIVERS_HPS,
  "disconnect worn or held control devices in AUTO", demand=["JUDGED"], object=["thing.operator-console:OWN"],
  when=[P_AUTO], consequence=("STATED", "FOUL."), rows=[A03])

A04 = req("req.a04", "During AUTO no part of ROBOT BUMPERS may enter opponent's LAUNCHPAD", [RULES["A04"]],
          T_ROBOT, Must.MUST_NOT, when=(P_AUTO,),
          demands=(in_zone(T_BUMPERS, [opp(Z_LAUNCHPAD)], ZoneTest.PARTLY_IN),),
          consequences=(
              tier(give(PEN_FOUL), combine=REP),
              tier(give(PEN_TECH), if_any=(touches(T_ROBOT, [opp(T_ROBOT)]),), combine=REP),
          ))
S("st.a04-1", "A04", rule_text("A04", "During AUTO,", "LAUNCHPAD."), "MUST_NOT", T_ROBOT,
  "enter opponent LAUNCHPAD with BUMPERS in AUTO", demand=["PLACE"],
  object=["thing.bumpers:OWN", "zone.launchpad:OPPONENT"], when=[P_AUTO],
  consequence=("STATED", "FOUL; TECH FOUL if contact with opponent ROBOT."), rows=[A04])

A05 = req("req.a05", "During AUTO PILOTS may not remove reserve GEAR from starting position", [RULES["A05"]],
          T_PILOT, Must.MUST_NOT, involves=(PC_GEAR, own(T_AIRSHIP)), when=(P_AUTO,),
          consequences=(tier(give(PEN_TECH), combine=REP),))
S("st.a05-1", "A05", rule_text("A05", "During AUTO,", "the MATCH."), "MUST_NOT", T_PILOT,
  "remove reserve GEAR during AUTO", demand=["JUDGED"], object=[PC_GEAR, "thing.airship:OWN"],
  when=[P_AUTO], consequence=("STATED", "TECH FOUL."), rows=[A05])

# --- Section 7.7: Human Action Rules (H01-H15) & T03, T10 ---
H01 = req("req.h01", "ROBOT operated solely by DRIVERS and/or HUMAN PLAYERS of that Team", [RULES["H01"]],
          T_ROBOT, Must.MUST, involves=(own(T_DRIVERS_HPS),), when=(WMATCH,),
          consequences=(tier(give(PEN_DISABLE), combine=REP),))
S("st.h01-1", "H01", rule_text("H01", "A ROBOT shall be", "of that Team."), "MUST", T_ROBOT,
  "be operated solely by Team DRIVERS and HUMAN PLAYERS", demand=["JUDGED"], object=["thing.drivers-and-hps:OWN"],
  when=[WMATCH], consequence=("STATED", "Offending ROBOT will be DISABLED."), rows=[H01])

H02 = req("req.h02", "During MATCH DRIVE TEAMS may not use wireless devices receiving outside comms", [RULES["H02"]],
          T_DRIVE_TEAM, Must.MUST_NOT, when=(WMATCH,), consequences=(tier(give(PEN_YELLOW), combine=REP),))
S("st.h02-1", "H02", rule_text("H02", "During a MATCH,", "technology)."), "MUST_NOT", T_DRIVE_TEAM,
  "use outside wireless communication devices", demand=["JUDGED"], when=[WMATCH],
  consequence=("STATED", "YELLOW CARD."), rows=[H02])

H03 = req("req.h03", "Teams may not interfere with any automated scoring hardware", [RULES["H03"]],
          T_DRIVE_TEAM, Must.MUST_NOT, involves=(T_ARENA,), when=(WMATCH,),
          consequences=(tier(give(PEN_RED, whom=Whom.VIOLATING_ALLIANCE), combine=REP),))
S("st.h03-1", "H03", rule_text("H03", "Teams may not", "scoring hardware."), "MUST_NOT", T_DRIVE_TEAM,
  "interfere with automated scoring hardware", demand=["JUDGED"], object=[T_ARENA],
  when=[WMATCH], consequence=("STATED", "RED CARD for the ALLIANCE."), rows=[H03])

H04 = req("req.h04", "Only DRIVE TEAMS for current MATCH allowed in ALLIANCE STATIONS, LOADING LANES, AIRSHIPS", [RULES["H04"]],
          T_DRIVE_TEAM, Must.MUST, involves=(own(Z_ALLIANCE_STATION), own(Z_LOADING_LANE), own(T_AIRSHIP)),
          when=(MSTART, WMATCH), consequences=(tier(give(PEN_HELD), combine=REP),))
S("st.h04-1", "H04", rule_text("H04", "Only DRIVE TEAMS", "AIRSHIPS."), "MUST", T_DRIVE_TEAM,
  "restrict ARENA area access to current MATCH DRIVE TEAMS", demand=["JUDGED"],
  object=["zone.alliance-station:OWN", "zone.loading-lane:OWN", "thing.airship:OWN"],
  when=[MSTART, WMATCH], consequence=("STATED", "MATCH held until corrected."), rows=[H04])

H05 = req("req.h05", "DRIVE TEAMS must wear proper identification buttons while in ARENA", [RULES["H05"]],
          T_DRIVE_TEAM, Must.MUST, involves=(T_ARENA,), when=(MSTART, WMATCH),
          consequences=(tier(give(PEN_HELD), combine=REP),))
S("st.h05-1", "H05", rule_text("H05", "DRIVE TEAMS must wear", "the ARENA."), "MUST", T_DRIVE_TEAM,
  "wear proper identification in ARENA", demand=["JUDGED"], object=[T_ARENA],
  when=[MSTART, WMATCH], consequence=("STATED", "MATCH held until corrected."), rows=[H05])

H06 = req("req.h06", "COACHES may not touch GEARS or FUEL unless for safety purposes", [RULES["H06"]],
          T_COACH, Must.MUST_NOT, when=(WMATCH,),
          demands=(touches(T_COACH, [T_GAME_PIECE]),),
          allowance=(Allowance.SAFETY,), consequences=(tier(give(PEN_FOUL), combine=REP),))
S("st.h06-1", "H06", "COACHES may not touch GEARS or FUEL unless for safety purposes.", "MUST_NOT", T_COACH,
  "touch GEARS or FUEL", demand=["CONTACT"], object=[T_GAME_PIECE],
  exceptions=[("EXCUSED", "safety purposes")], when=[WMATCH], consequence=("STATED", "FOUL."), rows=[H06])

H07 = req("req.h07", "DRIVE TEAM may not contact anything outside starting zone during MATCH", [RULES["H07"]],
          T_DRIVE_TEAM, Must.MUST_NOT, involves=(own(Z_ALLIANCE_STATION), own(Z_LOADING_LANE), own(T_AIRSHIP)),
          when=(WMATCH,),
          allowance=(Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL)), Allowance.SAFETY),
          consequences=(tier(give(PEN_FOUL), combine=REP), tier(give(PEN_RED), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP)))
S("st.h07-1", "H07", rule_text("H07", "DRIVE TEAM members", "during the MATCH."), "MUST_NOT", T_DRIVE_TEAM,
  "contact anything outside starting zone", demand=["JUDGED"],
  object=["zone.alliance-station:OWN", "zone.loading-lane:OWN", "thing.airship:OWN"],
  exceptions=[("EXCUSED", "inadvertent, momentary, and inconsequential; or safety")], when=[WMATCH],
  consequence=("STATED", "FOUL. If strategic, RED CARD."), rows=[H07])

H08 = req("req.h08", "GAME PIECES may only leave ALLIANCE STATION/LOADING LANE in TELEOP via LOADING STATION slot", [RULES["H08"]],
          T_DRIVE_TEAM, Must.ONLY_THESE, among=(T_GAME_PIECE,), involves=(R_LOADING_OUT,), when=(P_TELEOP,),
          consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM), combine=REP),
                        tier(give(PEN_RED), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP)))
S("st.h08-1", "H08", rule_text("H08", "ALLIANCES may only", "slot."), "ONLY_THESE", T_DRIVE_TEAM,
  "feed GAME PIECES only via LOADING STATION slot in TELEOP", among=[T_GAME_PIECE],
  object=["route.loading-station-out:OWN"], when=[P_TELEOP],
  consequence=("STATED", "FOUL per GAME PIECE. If strategic, RED CARD."), rows=[H08])

H09 = req("req.h09", "PILOTS may not throw GEARS from AIRSHIP", [RULES["H09"]], T_PILOT, Must.MUST_NOT,
          involves=(PC_GEAR, own(T_AIRSHIP)), when=(WMATCH,), consequences=(tier(give(PEN_RED), combine=REP),))
S("st.h09-1", "H09", "PILOTS may not throw GEARS from the AIRSHIP.", "MUST_NOT", T_PILOT,
  "throw GEARS from AIRSHIP", demand=["JUDGED"], object=[PC_GEAR, "thing.airship:OWN"],
  when=[WMATCH], consequence=("STATED", "RED CARD."), rows=[H09])

H10 = req("req.h10", "Once a ROTOR is started, PILOT may not remove GEARS used to start it", [RULES["H10"]],
          T_PILOT, Must.MUST_NOT, involves=(PC_GEAR, own(T_ROTOR)), when=(WMATCH,),
          consequences=(tier(give(PEN_RED), combine=REP),))
S("st.h10-1", "H10", rule_text("H10", "Once a ROTOR", "to start it."), "MUST_NOT", T_PILOT,
  "remove GEARS from started ROTOR", demand=["JUDGED"], object=[PC_GEAR, "thing.rotor:OWN"],
  when=[WMATCH], consequence=("STATED", "RED CARD."), rows=[H10])

H11 = req("req.h11", "PILOTS may not deploy ROPES until 30 or fewer seconds left in MATCH", [RULES["H11"]],
          T_PILOT, Must.MUST_NOT, involves=(own(T_ROPE),), when=(P_AUTO, P_TELEOP),
          consequences=(
              tier(give(PEN_FOUL), combine=REP),
              tier(give(PEN_TECH), if_any=(Trigger.OTHER_STATED,), stated="deployed with more than 35 s left", combine=REP),
          ))
S("st.h11-1", "H11", rule_text("H11", "PILOTS may not", "the MATCH."), "MUST_NOT", T_PILOT,
  "deploy ROPES before final 30 s", demand=["JUDGED"], object=["thing.rope:OWN"],
  when=[P_AUTO, P_TELEOP], consequence=("STATED", "FOUL; TECH FOUL if >35 s left."), rows=[H11])

H12 = req("req.h12", "Only permitted equipment may be brought to ARENA and used by DRIVE TEAMS", [RULES["H12"]],
          T_DRIVE_TEAM, Must.MUST, involves=(own(T_OP_CONSOLE), T_ARENA), when=(MSTART, WMATCH),
          consequences=(tier(give(PEN_HELD), when=(MSTART,), combine=REP), tier(give(PEN_TECH), when=(WMATCH,), combine=REP)))
S("st.h12-1", "H12", rule_text("H12", "The only equipment", "is listed below."), "MUST", T_DRIVE_TEAM,
  "bring and use only permitted equipment in ARENA", demand=["JUDGED"],
  object=["thing.operator-console:OWN", T_ARENA], when=[MSTART, WMATCH],
  consequence=("STATED", "MATCH held before start; TECH FOUL during MATCH."), rows=[H12])

H13 = req("req.h13", "FUEL inside AIRSHIP may only be removed by dropping through PORT", [RULES["H13"]],
          T_PILOT, Must.MUST, involves=(PC_FUEL, own(T_PORT)), when=(WMATCH,),
          consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM), combine=REP),))
S("st.h13-1", "H13", rule_text("H13", "In a circumstance", "the PORT."), "MUST", T_PILOT,
  "remove FUEL from AIRSHIP only through PORT", demand=["JUDGED"], object=[PC_FUEL, "thing.port:OWN"],
  when=[WMATCH], consequence=("STATED", "FOUL per FUEL."), rows=[H13])

H14 = req("req.h14", "PILOTS may only start ROTORS 2, 3, and 4 by turning the CRANK", [RULES["H14"]],
          T_PILOT, Must.MUST, involves=(own(T_CRANK), own(T_ROTOR)), when=(WMATCH,),
          consequences=(tier(give(PEN_YELLOW), combine=REP),))
S("st.h14-1", "H14", rule_text("H14", "PILOTS may only", "in the set."), "MUST", T_PILOT,
  "start ROTORS 2-4 only by turning CRANK", demand=["JUDGED"], object=["thing.crank:OWN", "thing.rotor:OWN"],
  when=[WMATCH], consequence=("STATED", "YELLOW CARD."), rows=[H14])

H15 = req("req.h15", "Pre-populated GEAR may not be removed from its AXLE", [RULES["H15"]],
          T_PILOT, Must.MUST_NOT, involves=(PC_GEAR, own(T_AXLE)), when=(WMATCH,),
          consequences=(tier(give(PEN_RED), combine=REP),))
S("st.h15-1", "H15", "A pre-populated GEAR may not be removed from its AXLE.", "MUST_NOT", T_PILOT,
  "remove pre-populated GEAR from AXLE", demand=["JUDGED"], object=[PC_GEAR, "thing.axle:OWN"],
  when=[WMATCH], consequence=("STATED", "RED CARD."), rows=[H15])

T03_COST = CostOnRules(
    id="cost.t03", label="Egregious or repeated violations carry YELLOW or RED CARD",
    sources=(RULES["T03"],), rules=(),
    consequences=(
        tier(give(PEN_YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), combine=ADD, choice=True),
        tier(give(PEN_RED), if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), combine=ADD, choice=True),
    ),
)
S("st.t03-1", "T03", rule_text("T03", "Egregious or repeated", "is prohibited."), "MUST_NOT", T_ROBOT,
  "commit egregious or repeated violations", consequence=("STATED", "YELLOW CARD or RED CARD."), rows=[T03_COST])

T10 = req("req.t10", "Pit Crew members may not be in ALLIANCE STATION during a MATCH", [RULES["T10"]],
          T_PIT_CREW, Must.MUST_NOT, when=(MSTART, WMATCH),
          demands=(in_zone(T_PIT_CREW, [own(Z_ALLIANCE_STATION)], ZoneTest.PARTLY_IN),),
          consequences=(tier(give(PEN_HELD), combine=REP),))
S("st.t10-1", "T10", "Pit Crew members may not be in the ALLIANCE STATION during a MATCH.", "MUST_NOT", T_PIT_CREW,
  "be in ALLIANCE STATION during MATCH", demand=["PLACE"], object=["zone.alliance-station:OWN"],
  when=[MSTART, WMATCH], consequence=("STATED", "MATCH held until corrected."), rows=[T10, T_PIT_CREW])


# =====================================================================================================================
# PASS 7 (PART B): Section 8 (R01-R14, R22-R101) & Section 9 (I01, I04)
# =====================================================================================================================
# --- Section 8.2: General ROBOT Design (R01-R04; R03 already entered with G04) ---
R01_REQ = req("req.r01", "ROBOT (excluding BUMPERS) must have fixed FRAME PERIMETER in BUMPER ZONE", [RULES["R01"]],
              T_ROBOT_NO_BUMPERS, Must.MUST, involves=(own(T_FRAME_PERIM), own(Z_BUMPER_ZONE)),
              when=(INSPECT, WMATCH), judged_by=INSP)
R01_MINOR = lim("limit.r01-minor-protrusion", "Minor protrusions excluded from FRAME PERIMETER at most 1/4 in.",
                [RULES["R01"]], T_MINOR_PROTRUSION, Measure.EXTENSION, most=L(Fraction(1, 4)),
                reference=own(T_FRAME_PERIM), when=(INSPECT,), judged_by=INSP)
S("st.r01-1", "R01", rule_text("R01", "The ROBOT (excluding BUMPERS)", "of the ROBOT."), "MUST", T_ROBOT_NO_BUMPERS,
  "have fixed FRAME PERIMETER in BUMPER ZONE", demand=["JUDGED"],
  object=["thing.frame-perimeter:OWN", "zone.bumper-zone:OWN"], when=[INSPECT, WMATCH],
  consequence=("NONE", ""), rows=[R01_REQ, T_FRAME_PERIM, T_ROBOT_NO_BUMPERS])
S("st.r01-2", "R01", "Minor protrusions no greater than ¼ in. (~6.3 mm)", "IS", T_MINOR_PROTRUSION,
  "minor protrusion extension at most 1/4 in.", measure="EXTENSION", number=num(None, "1/4", "in"),
  object=["thing.frame-perimeter:OWN"], when=[INSPECT], consequence=("NONE", ""), rows=[R01_MINOR, T_MINOR_PROTRUSION])

R02_REQ = req("req.r02", "In STARTING CONFIGURATION no part extends outside FRAME PERIMETER except BUMPERS/minor",
              [RULES["R02"]], T_ROBOT, Must.MUST_NOT, excludes=(own(T_BUMPERS), own(T_MINOR_PROTRUSION)),
              involves=(own(T_FRAME_PERIM),), when=(MSTART,), judged_by=INSP)
S("st.r02-1", "R02", rule_text("R02", "In the STARTING CONFIGURATION", "rivets, etc."), "MUST_NOT", T_ROBOT,
  "extend outside FRAME PERIMETER at MATCH start", demand=["JUDGED"],
  object=["thing.frame-perimeter:OWN", "thing.bumpers:OWN", "thing.minor-protrusion:OWN"],
  when=[MSTART], consequence=("NONE", ""), rows=[R02_REQ])

R04_MASS = lim("limit.r04-mass", "ROBOT weight must not exceed 120 lbs (excluding BUMPERS and battery/connector)",
               [RULES["R04"]], T_ROBOT, Measure.MASS, most=M(120), excludes=(own(T_BUMPERS), own(T_BATTERY)),
               when=(INSPECT,), judged_by=INSP)
R04_LEAD = lim("limit.r04-b-cable", "Excluded battery connector cable at most 12 in. per leg", [RULES["R04"]],
               T_BATT_CONN, Measure.LENGTH, most=L(12), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
S("st.r04-1", "R04", "The ROBOT weight must not exceed 120 lbs.", "MUST", T_ROBOT,
  "weigh at most 120 lb", measure="MASS", number=num(None, "120", "lb"),
  object=["thing.bumpers:OWN", "thing.battery:OWN"], when=[INSPECT], consequence=("NONE", ""), rows=[R04_MASS])
S("st.r04-b-1", "R04", "including no more than 12 in. (~30 cm) of cable per leg", "MUST", T_BATT_CONN,
  "battery cable at most 12 in. per leg", item="B", measure="LENGTH", number=num(None, "12", "in"),
  when=[INSPECT], consequence=("NONE", ""), rows=[R04_LEAD, T_BATT_CONN])

# --- Section 8.3: ROBOT Safety & Damage Prevention (R05-R09) ---
for _rk, _lbl, _must, _act, _qs, _qe in (
    ("R05", "Traction devices must not have surface features that could damage ARENA", Must.MUST_NOT, "have damaging traction surfaces", "Traction devices", "the ARENA."),
    ("R06", "Protrusions and exposed surfaces shall not pose hazards to ARENA or people", Must.MUST_NOT, "pose hazards via protrusions/surfaces", "Protrusions from", "or people."),
    ("R07", "ROBOT parts shall not be hazardous, unsafe, or interfere with other ROBOTS", Must.MUST_NOT, "be hazardous, unsafe, or interfering", "ROBOT parts", "other ROBOTS."),
    ("R08", "ROBOTS must allow removal of GAME PIECES and ROBOT while DISABLED/powered off", Must.MUST, "allow removal while DISABLED", "ROBOTS must allow", "powered off."),
    ("R09", "Lubricants may be used only inside ROBOT and must not contaminate ARENA/ROBOTS", Must.MUST_NOT, "contaminate ARENA or ROBOTS with lubricants", "Lubricants may be", "other ROBOTS."),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], T_ROBOT, _must, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qs, _qe), "MUST" if _must == Must.MUST else "MUST_NOT",
      T_ROBOT, _act, demand=["JUDGED"], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[_r])

# --- Section 8.4: Budget Constraints & Fabrication Schedule (R10-R14; R15-R21 OUT_EVENT) ---
R10_COST = lim("limit.r10-total-cost", "Total cost of non-KOP items on ROBOT ($5+ each) at most $4000 USD",
               [RULES["R10"]], T_ROBOT, Measure.COST, most=Money(4000), when=(INSPECT,), judged_by=INSP)
S("st.r10-1", "R10", "The total cost of all items on the ROBOT shall not exceed $4000 USD.", "MUST", T_ROBOT,
  "total cost at most $4000 USD", measure="COST", number=num(None, "4000", "USD"),
  exceptions=[("LEFT_OUT", "individual COTS items < $5 USD and KOP items")],
  when=[INSPECT], consequence=("NONE", ""), rows=[R10_COST])

R11_COST = lim("limit.r11-item-cost", "Individual non-KOP item value must not exceed $400 USD",
               [RULES["R11"]], T_COMPONENT, Measure.COST, most=Money(400), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
S("st.r11-1", "R11", "No individual, non-KOP item shall have a value that exceeds $400 USD.", "MUST", T_COMPONENT,
  "individual non-KOP item cost at most $400 USD", measure="COST", number=num(None, "400", "USD"),
  when=[INSPECT], consequence=("NONE", ""), rows=[R11_COST])

R12_REQ = req("req.r12", "CAW cost of each non-KOP item based on fair market value", [RULES["R12"]],
              T_COMPONENT, Must.MUST, when=(INSPECT,), judged_by=INSP)
S("st.r12-1", "R12", rule_text("R12", "The CAW cost", "and shipping."), "MUST", T_COMPONENT,
  "calculate CAW cost by fair market value", demand=["JUDGED"], when=[INSPECT], consequence=("NONE", ""), rows=[R12_REQ])

R13_REQ = req("req.r13", "Physical ROBOT elements created before Kickoff not permitted (exceptions A-D)", [RULES["R13"]],
              T_ROBOT, Must.MUST_NOT, excludes=(own(T_OP_CONSOLE), own(T_BUMPERS), own(T_BATTERY)),
              when=(INSPECT,), judged_by=INSP)
S("st.r13-1", "R13", rule_text("R13", "Physical ROBOT elements", "not permitted."), "MUST_NOT", T_ROBOT,
  "use pre-Kickoff physical elements", demand=["JUDGED"],
  object=["thing.operator-console:OWN", "thing.bumpers:OWN", "thing.battery:OWN"],
  when=[INSPECT], consequence=("NONE", ""), rows=[R13_REQ])

R14_REQ = req("req.r14", "Pre-Kickoff software/designs permitted only if publicly available before Kickoff", [RULES["R14"]],
              T_ROBOT, Must.MUST, when=(INSPECT,), judged_by=INSP)
S("st.r14-1", "R14", rule_text("R14", "Software and mechanical", "prior to Kickoff."), "MUST", T_ROBOT,
  "use only public pre-Kickoff software/designs", demand=["JUDGED"],
  when=[INSPECT], consequence=("NONE", ""), rows=[R14_REQ])

# --- Section 8.5: BUMPER Rules (R22-R31) ---
R22_CORNER = lim("limit.r22-corner-coverage", "At least 6 in. of BUMPER on each side of each outside corner",
                 [RULES["R22"]], T_BUMPERS, Measure.LENGTH, least=L(6), per=(Per.EACH_ITEM,), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r22-1", "R22", "at least 6 in. (~16 cm) of BUMPER must be placed on each side of each outside corner",
  "MUST", T_BUMPERS, "cover at least 6 in. per side of outside corners", measure="LENGTH",
  number=num("6", None, "in"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R22_CORNER, T_BUMPERS])

R23_TOP = lim("limit.r23-top", "BUMPERS top height within BUMPER ZONE (at most 7 in. above floor)",
              [RULES["R23"]], T_BUMPERS, Measure.TOP_ABOVE, most=L(7), reference=T_CARPET, when=(INSPECT, WMATCH), judged_by=INSP)
R23_BOT = lim("limit.r23-bottom", "BUMPERS bottom height within BUMPER ZONE (at least 0 in. above floor)",
              [RULES["R23"]], T_BUMPERS, Measure.BOTTOM_ABOVE, least=L(0), reference=T_CARPET, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r23-1", "R23", rule_text("R23", "BUMPERS must be located", "a flat floor."), "MUST", T_BUMPERS,
  "stay within BUMPER ZONE (0 to 7 in. above floor)", measure="TOP_ABOVE",
  number=num(None, "7", "in"), object=[T_CARPET, "zone.bumper-zone:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R23_TOP, R23_BOT, Z_BUMPER_ZONE])

R24_REQ = req("req.r24", "BUMPERS must not be articulated relative to FRAME PERIMETER", [RULES["R24"]],
              T_BUMPERS, Must.MUST_NOT, involves=(own(T_FRAME_PERIM),), when=(INSPECT, WMATCH), judged_by=INSP)
R25_REQ = req("req.r25", "BUMPERS must allow quick and easy installation and removal", [RULES["R25"]],
              T_BUMPERS, Must.MUST, when=(INSPECT,), judged_by=INSP)
R26_REQ = req("req.r26", "ROBOT must display Red or Blue BUMPERS with only permitted markings", [RULES["R26"]],
              T_BUMPERS, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r24-1", "R24", "BUMPERS must not be articulated (relative to the FRAME PERIMETER).", "MUST_NOT", T_BUMPERS,
  "be articulated", demand=["JUDGED"], object=["thing.frame-perimeter:OWN"], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R24_REQ])
S("st.r25-1", "R25", rule_text("R25", "BUMPERS (the entire", "and weighing."), "MUST", T_BUMPERS,
  "allow quick removal", demand=["JUDGED"], when=[INSPECT], consequence=("NONE", ""), rows=[R25_REQ])
S("st.r26-1", "R26", rule_text("R26", "Each ROBOT must be", "are prohibited:"), "MUST", T_BUMPERS,
  "display alliance color and permitted markings only", demand=["JUDGED"], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R26_REQ])

T_TEAM_NUM = thing("thing.team-number", "BUMPER Team number", [RULES["R27"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BUMPERS], term=NS)
R27_H = lim("limit.r27-height", "Team number numerals at least 4 in. high", [RULES["R27"]],
            T_TEAM_NUM, Measure.HEIGHT, least=L(4), per=(Per.EACH_ITEM,), when=(INSPECT, WMATCH), judged_by=INSP)
R27_W = lim("limit.r27-stroke", "Team number stroke width at least 1/2 in.", [RULES["R27"]],
            T_TEAM_NUM, Measure.WIDTH, least=L(Fraction(1, 2)), per=(Per.EACH_ITEM,), when=(INSPECT, WMATCH), judged_by=INSP)
R27_REQ = req("req.r27", "Team numbers clearly visible on BUMPERS, not wrapping <160 deg corners, no icons", [RULES["R27"]],
              T_TEAM_NUM, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r27-a-1", "R27", "consist of numerals at least 4 in. (~11 cm) high, at least ½ in. (~12.7 mm) in stroke width",
  "MUST", T_TEAM_NUM, "numerals at least 4 in. high and 1/2 in. stroke", item="A", measure="HEIGHT",
  number=num("4", None, "in"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R27_H, R27_W, R27_REQ, T_TEAM_NUM])

R28_MASS = lim("limit.r28-bumper-mass", "Each set of BUMPERS must weigh no more than 20 lbs", [RULES["R28"]],
               T_BUMPERS, Measure.MASS, most=M(20), when=(INSPECT,), judged_by=INSP)
S("st.r28-1", "R28", rule_text("R28", "Each set of BUMPERS", "20 lbs"), "MUST", T_BUMPERS,
  "weigh at most 20 lb", measure="MASS", number=num(None, "20", "lb"), when=[INSPECT], consequence=("NONE", ""), rows=[R28_MASS])

T_BUMPER_WOOD = thing("thing.bumper-backing", "BUMPER wood backing", [RULES["R29"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BUMPERS], term=NS)
T_BUMPER_NOODLE = thing("thing.bumper-noodle", "BUMPER pool noodle cushion", [RULES["R29"]], ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_BUMPERS], term=NS)
R29_WOOD_H = lim("limit.r29-a-height", "BUMPER wood backing height 5 in. +/- 1/2 in.", [RULES["R29"]],
                 T_BUMPER_WOOD, Measure.HEIGHT, least=L(Fraction(9, 2)), most=L(Fraction(11, 2)),
                 per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R29_HARD_EXT = lim("limit.r29-b-hard-ext", "Hard BUMPER parts extend at most 1 in. beyond FRAME PERIMETER", [RULES["R29"]],
                   T_BUMPER_WOOD, Measure.EXTENSION, most=L(1), reference=own(T_FRAME_PERIM),
                   excludes=(own(T_MINOR_PROTRUSION),), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R29_NOODLE_EXT = lim("limit.r29-c-noodle-ext", "Pool noodle cushion extends at most 2 1/2 in. beyond plywood", [RULES["R29"]],
                     T_BUMPER_NOODLE, Measure.EXTENSION, most=L(Fraction(5, 2)), reference=own(T_BUMPER_WOOD),
                     per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R29_REQ = req("req.r29", "BUMPER construction: 3/4 in. wood, pair of 2.5 in. noodles, rugged solid cloth, rigid mount",
              [RULES["R29"]], T_BUMPERS, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r29-a-1", "R29", "be backed by ¾ in. (nominal) thick (~19mm) by 5 in. ± ½ in. (~127 mm ± 12.7 mm) tall plywood or solid, robust wood.",
  "MUST", T_BUMPER_WOOD, "be 5 in. +/- 1/2 in. tall wood backing", item="A", measure="HEIGHT",
  number=num("4 1/2", "5 1/2", "in"), when=[INSPECT], consequence=("NONE", ""), rows=[R29_WOOD_H, R29_REQ, T_BUMPER_WOOD])
S("st.r29-b-1", "R29", "hard BUMPER parts allowed per R29-A, R29-E, R29-F, and R29-G must not extend more than 1 in. (~25 mm) beyond the FRAME PERIMETER",
  "MUST_NOT", T_BUMPER_WOOD, "extend more than 1 in. beyond FRAME PERIMETER", item="B", measure="EXTENSION",
  number=num(None, "1", "in"), object=["thing.frame-perimeter:OWN"], when=[INSPECT], consequence=("NONE", ""), rows=[R29_HARD_EXT])
S("st.r29-c-1", "R29", "Cushion material may extend up to 2½ in. (~63 mm) beyond the end of the plywood",
  "MUST", T_BUMPER_NOODLE, "extend at most 2 1/2 in. beyond plywood", item="C", measure="EXTENSION",
  number=num(None, "2 1/2", "in"), object=["thing.bumper-backing:OWN"], when=[INSPECT], consequence=("NONE", ""), rows=[R29_NOODLE_EXT, T_BUMPER_NOODLE])

R30_REQ = req("req.r30", "Corner joints between BUMPERS must be filled with pool noodle material", [RULES["R30"]],
              T_BUMPERS, Must.MUST, involves=(own(T_BUMPER_NOODLE),), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r30-1", "R30", "Corner joints between BUMPERS must be filled with pool noodle material.", "MUST", T_BUMPERS,
  "fill corner joints with pool noodle material", demand=["JUDGED"], object=["thing.bumper-noodle:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R30_REQ])

R31_END = lim("limit.r31-end-backing", "At least 1/2 in. at each end of BUMPER wood segment backed by FRAME PERIMETER",
              [RULES["R31"]], T_BUMPER_WOOD, Measure.LENGTH, least=L(Fraction(1, 2)), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R31_GAP = lim("limit.r31-gap", "Gap between BUMPER backing and frame at most 1/4 in. deep when >8 in. wide",
              [RULES["R31"]], T_BUMPER_WOOD, Measure.DISTANCE, most=L(Fraction(1, 4)), reference=own(T_FRAME_PERIM),
              conditions=(meas(T_BUMPER_WOOD, Measure.WIDTH, least=L(8), edges=Edges.BREAKS),),
              per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
S("st.r31-1", "R31", "a minimum of ½ in. (~12.7 mm) at each end of each BUMPER wood segment must be backed by the FRAME PERMIETER",
  "MUST", T_BUMPER_WOOD, "at least 1/2 in. backed at each end", measure="LENGTH", number=num("1/2", None, "in"),
  when=[INSPECT], consequence=("NONE", ""), rows=[R31_END])
S("st.r31-2", "R31", "any gap between the backing material and the frame: A. must not be greater than ¼ in. (~6 mm) deep, or B. not more than 8 in. (~20 cm) wide",
  "MUST_NOT", T_BUMPER_WOOD, "gap > 1/4 in. deep and > 8 in. wide", measure="DISTANCE", number=num(None, "1/4", "in"),
  object=["thing.frame-perimeter:OWN"], when=[INSPECT], consequence=("NONE", ""), rows=[R31_GAP])

# --- Section 8.6: Motors & Actuators (R32-R36) ---
_T81_SHORT = {14: "PWM COTS servo", 15: "Motor integral to COTS sensor"}
T_MOTOR_LIST: list[Thing] = []
for _idx, _row in enumerate(find_table(MANUAL_MD, "Table 8-1")["rows"][1:], 1):
    _mname = _T81_SHORT.get(_idx, _row["values"][0])
    _mt = thing(f"thing.motor-{_idx}-{slug(_mname)[:36]}", _mname, [RULES["R32"], TBL_8_1],
                ThingKind.ROBOT_PART, belongs=Belonging.EACH_ROBOT, part_of=[T_ROBOT], term=NS)
    T_MOTOR_LIST.append(_mt)
    S(f"st.table-8-1-{_idx}", "Table 8-1", _row["quote"], "IS", _mt, "permitted motor/actuator", rows=[_mt])

R32_CIM_QTY = lim("limit.r32-cim-count", "At most 6 CIM motors per ROBOT", [RULES["R32"], TBL_8_1],
                  T_MOTOR_LIST[0], Measure.COUNT, most=C(6), per=(Per.EACH_ROBOT,), when=(INSPECT, WMATCH), judged_by=INSP)
R32_SERVO_COST = lim("limit.r32-servo-cost", "PWM COTS servo retail cost less than $75 USD", [RULES["R32"], TBL_8_1],
                     T_MOTOR_LIST[13], Measure.COST, most=Money(75), edges=Edges.BREAKS, per=(Per.EACH_ITEM,),
                     when=(INSPECT,), judged_by=INSP)
R32_ALLOW = req("req.r32", "Only motors and actuators listed in Table 8-1 are permitted on 2017 ROBOTS",
                [RULES["R32"], TBL_8_1], T_ROBOT, Must.ONLY_THESE, among=(T_ACTUATOR,),
                involves=tuple(own(m) for m in T_MOTOR_LIST), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r32-1", "R32", "The only motors and actuators permitted on 2017 ROBOTS include the following:",
  "ONLY_THESE", T_ROBOT, "use only Table 8-1 motors and actuators", among=[T_ACTUATOR],
  object=[f"{m.id}:OWN" for m in T_MOTOR_LIST], when=[INSPECT, WMATCH], consequence=("NONE", ""),
  rows=[R32_ALLOW, R32_CIM_QTY, R32_SERVO_COST, T_ACTUATOR])

R33_REQ = req("req.r33", "Motors, servos, and electric solenoids shall not be modified except per R33 A-E",
              [RULES["R33"]], T_ACTUATOR, Must.MUST_NOT, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r33-1", "R33", "Motors, servos, and electric solenoids used on the ROBOT shall not be modified in any way, except as follows:",
  "MUST_NOT", T_ACTUATOR, "be modified except per R33 A-E", demand=["JUDGED"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R33_REQ])

R34_ALLOW = req("req.r34", "Only listed motor controllers, relay modules, and PCMs permitted as power regulating devices",
                [RULES["R34"]], T_ROBOT, Must.ONLY_THESE, among=(T_MOTOR_CTRL, T_RELAY_MOD, T_PCM),
                involves=(own(T_MOTOR_CTRL), own(T_RELAY_MOD), own(T_PCM)), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r34-1", "R34", "The only power regulating devices for actuators permitted on the ROBOT include:",
  "ONLY_THESE", T_ROBOT, "use only R34 power regulating devices", among=[T_MOTOR_CTRL, T_RELAY_MOD, T_PCM],
  object=["thing.motor-controller:OWN", "thing.relay-module:OWN", "thing.pcm:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R34_ALLOW, T_MOTOR_CTRL, T_RELAY_MOD, T_PCM])

R35_DEFAULT = lim("limit.r35-default", "Each power regulating device controls at most 1 load unless Table 8-2 notes otherwise",
                  [RULES["R35"], TBL_8_2], T_ACTUATOR, Measure.COUNT, most=C(1), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R35_REQ = req("req.r35", "Each power regulating device may control electrical loads only per Table 8-2",
              [RULES["R35"], TBL_8_2], T_ROBOT, Must.MUST, involves=(own(T_MOTOR_CTRL), own(T_RELAY_MOD), own(T_PCM), own(T_PCM_CH)),
              when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r35-1", "R35", "Each power regulating device may control electrical loads per Table 8-2. Unless otherwise noted, each power regulating device shall control one and only one electrical load.",
  "MUST", T_ACTUATOR, "at most 1 electrical load per power regulating device (Table 8-2)",
  measure="COUNT", number=num(None, "1", "items"), object=["thing.motor-controller:OWN", "thing.relay-module:OWN", "thing.pcm:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R35_DEFAULT, R35_REQ])
for _idx, _row in enumerate(find_table(MANUAL_MD, "Table 8-2")["rows"][1:], 1):
    S(f"st.table-8-2-{_idx}", "Table 8-2", _row["quote"], "IS", T_ROBOT, "Table 8-2 load allotment",
      rows=[R35_REQ] + ([T_PCM_CH] if _idx == 4 else []))

R36_REQ = req("req.r36", "Servos must connect only to roboRIO PWM, WCP Spartan Sensor Board PWM, or REV Servo Power Module",
              [RULES["R36"]], T_ACTUATOR, Must.MUST, involves=(own(T_ROBORIO),), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r36-1", "R36", "Servos must be connected to, and only to, one of the following:", "MUST", T_ACTUATOR,
  "connect servos only to permitted PWM/power sources", demand=["JUDGED"], object=["thing.roborio:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R36_REQ])

# --- Section 8.7: Power Distribution (R37-R60) ---
R37_V = lim("limit.r37-voltage", "ROBOT battery nominal voltage 12V", [RULES["R37"]],
            T_BATTERY, Measure.VOLTAGE, least=Voltage(12), most=Voltage(12), basis=MAKER, when=(INSPECT,), judged_by=INSP)
R37_MASS = lim("limit.r37-mass", "ROBOT battery nominal weight 11 lb to 14.5 lb", [RULES["R37"]],
               T_BATTERY, Measure.MASS, least=M(11), most=M(Fraction(29, 2)), basis=MAKER, when=(INSPECT,), judged_by=INSP)
R37_REQ = req("req.r37", "ROBOT battery must be 12V 17-18.2Ah rectangular SLA battery with nut-and-bolt terminals",
              [RULES["R37"]], T_BATTERY, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r37-1", "R37", "Nominal voltage: 12V ... Nominal weight: 11lbs. to 14.5 lbs.", "MUST", T_BATTERY,
  "be 12V SLA battery weighing 11 to 14.5 lb", measure="MASS", number=num("11", "14.5", "lb"),
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R37_V, R37_MASS, R37_REQ, T_BATTERY])

T_CHARGER = thing("thing.battery-charger", "ROBOT battery charger", [RULES["R38"], RULES["R39"]], ThingKind.TEAM_EQUIPMENT, belongs=Belonging.EACH_TEAM, term=NS)
R38_REQ = req("req.r38", "Battery charger must have corresponding Anderson SB connector installed", [RULES["R38"]],
              T_CHARGER, Must.MUST, involves=(own(T_BATT_CONN),), when=(ALWAYS,), judged_by=INSP)
R39_CURR = lim("limit.r39-charge-current", "Battery charger may not exceed 6A charge current", [RULES["R39"]],
               T_CHARGER, Measure.CURRENT, most=Current(6), per=(Per.EACH_ITEM,), when=(ALWAYS,), judged_by=INSP)
S("st.r38-1", "R38", "Any battery charger used to charge a ROBOT battery must have the corresponding Anderson SB connector installed.",
  "MUST", T_CHARGER, "have Anderson SB connector", demand=["JUDGED"], object=["thing.battery-connector:OWN"],
  when=[ALWAYS], consequence=("NONE", ""), rows=[R38_REQ, T_CHARGER])
S("st.r39-1", "R39", "Any battery charger used to charge a ROBOT battery may not be used such that it exceeds 6-Amp charge current.",
  "MUST_NOT", T_CHARGER, "exceed 6 A charge current", measure="CURRENT", number=num(None, "6", "A"),
  when=[ALWAYS], consequence=("NONE", ""), rows=[R39_CURR])

R40_REQ = req("req.r40", "No batteries other than those allowed per R37 allowed on ROBOT", [RULES["R40"]],
              T_ROBOT, Must.MUST_NOT, excludes=(own(T_BATTERY),), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r40-1", "R40", "No batteries other than those allowed per R37 are allowed on the ROBOT, whether or not they are being used to supply power.",
  "MUST_NOT", T_ROBOT, "carry batteries other than R37", demand=["JUDGED"], object=["thing.battery:OWN"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R40_REQ])

for _rk, _lbl, _must, _act, _qs, _qe, _subj in (
    ("R41", "ROBOT battery must be secured against dislodging in any orientation", Must.MUST, "be secured against dislodging", "The ROBOT battery", "arbitrary orientation.", T_BATTERY),
    ("R42", "Electrical terminals on battery, main breaker, and connections must be fully insulated", Must.MUST, "insulate terminals at all times", "Each electrical terminal", "at all times.", T_ROBOT),
    ("R43", "Non-electrical stored energy limited to compressed air, gravity, part deformation, gas shocks, wheels", Must.ONLY_THESE, "use only listed non-electrical energy sources", "Non-electrical sources", "following sources:", T_ROBOT),
    ("R44", "Battery, Anderson SB, 120A breaker, PDP connected with 6 AWG or larger wire", Must.MUST, "wire main power path with 6 AWG or larger", "The one (1) ROBOT", "Figure 8-8.", T_PDP),
    ("R45", "All circuits except R50/R52 must source power from single protected PDP WAGO pair", Must.MUST, "source circuits from PDP WAGO Load Terminals", "All circuits,", "M6 cap screws.", T_PDP),
    ("R46", "All wiring and electrical devices electrically isolated from ROBOT frame", Must.MUST, "isolate wiring and electronics from frame", "All wiring and", "electrical current.", T_ROBOT),
    ("R47", "120A circuit breaker quickly and safely accessible from exterior; only one allowed", Must.MUST, "keep single 120A breaker accessible", "The 120A circuit", "on the ROBOT.", T_MAIN_BREAKER),
    ("R48", "PDP, associated wiring, and all circuit breakers easily visible for Inspection", Must.MUST, "keep PDP and breakers visible", "The PDP,", "for Inspection.", T_PDP),
    ("R49", "CUSTOM CIRCUITS shall not produce voltages exceeding 24V", Must.MUST_NOT, "produce voltages >24V", "CUSTOM CIRCUITS", "exceeding 24V.", T_CUSTOM_CIRCUIT),
    ("R50", "roboRIO power input connected to dedicated supply terminals on PDP alone", Must.MUST, "power roboRIO from dedicated PDP terminals", "The roboRIO power", "these terminals.", T_ROBORIO),
    ("R51", "Wireless Bridge powered directly by 12V 2A output of VRM alone", Must.MUST, "power Wireless Bridge from VRM 12V 2A", "The Wireless Bridge", "those terminals.", T_RADIO),
    ("R52", "VRM supplying Wireless Bridge connected to designated PDP end terminals (with optional PCM)", Must.MUST, "power radio VRM from designated PDP terminals", "The VRM supplying", "PDP terminals.", T_VRM),
    ("R53", "Only one wire connected to each WAGO connector on PDP", Must.MUST, "connect only one wire per PDP WAGO", "Only one wire", "on the PDP.", T_PDP),
    ("R54", "Only Snap Action VB3-A (F57) or MX5-A (<=40A) circuit breakers permitted in PDP", Must.ONLY_THESE, "use only permitted PDP circuit breakers", "The only circuit", "in the PDP are:", T_BREAKER_CH),
    ("R55", "PDP fuses replaced only with functionally identical mini automotive blade fuses", Must.MUST, "replace PDP fuses with identical values", "The fuses in", "on the PDP)", T_PDP),
    ("R58", "Branch circuits may include intermediate elements only if entire path appropriately rated", Must.MUST, "rate entire branch circuit path appropriately", "Branch circuits may", "rated elements.", T_BREAKER_CH),
    ("R59", "Non-SIGNAL LEVEL constant-polarity wiring must be color-coded along entire length", Must.MUST, "color-code constant-polarity wiring", "All non-SIGNAL", "are exempt from R59.", T_ROBOT),
    ("R60", "CUSTOM CIRCUITS shall not directly alter power pathways of core control/power systems", Must.MUST_NOT, "alter core power pathways", "CUSTOM CIRCUITS", "is acceptable,", T_CUSTOM_CIRCUIT),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], _subj, _must, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    _mod = "ONLY_THESE" if _must == Must.ONLY_THESE else ("MUST" if _must == Must.MUST else "MUST_NOT")
    _extra = {} if _mod == "ONLY_THESE" else {"demand": ["JUDGED"]}
    _rows = [_r]
    if _rk == "R44":
        _rows += [T_PDP, T_MAIN_BREAKER]
    elif _rk == "R49":
        _rows += [T_CUSTOM_CIRCUIT]
    elif _rk == "R51":
        _rows += [T_VRM]
    elif _rk == "R54":
        _rows += []
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qs, _qe), _mod, _subj, _act, when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=_rows, **_extra)

# Table 8-3 (R56) & Table 8-4 (R57)
R56_MAX_A = lim("limit.r56-max-breaker", "Branch circuit breaker at most 40A (Table 8-3)", [RULES["R56"], TBL_8_3],
                T_BREAKER_CH, Measure.CURRENT, most=Current(40), basis=MAKER, per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R56_REQ = req("req.r56", "Each branch circuit protected by one circuit breaker per Table 8-3", [RULES["R56"], TBL_8_3],
              T_BREAKER_CH, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r56-1", "R56", "Each branch circuit must be protected by one and only one circuit breaker on the PDP per Table 8-3.",
  "MUST", T_BREAKER_CH, "protect each branch circuit with 1 breaker up to 40A (Table 8-3)",
  measure="CURRENT", number=num(None, "40", "A"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R56_MAX_A, R56_REQ])
for _idx, _row in enumerate(find_table(MANUAL_MD, "Table 8-3")["rows"][1:], 1):
    S(f"st.table-8-3-{_idx}", "Table 8-3", _row["quote"], "IS", T_BREAKER_CH, "Table 8-3 branch circuit breaker", rows=[R56_REQ])

R57_REQ = req("req.r57", "All circuits wired with minimum insulated wire size per Table 8-4", [RULES["R57"], TBL_8_4],
              T_ROBOT, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r57-1", "R57", "All circuits shall be wired with appropriately sized insulated wire:",
  "MUST", T_ROBOT, "use minimum wire sizes per Table 8-4", demand=["JUDGED"], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R57_REQ])
for _idx, _row in enumerate(find_table(MANUAL_MD, "Table 8-4")["rows"][1:], 1):
    S(f"st.table-8-4-{_idx}", "Table 8-4", _row["quote"], "IS", T_ROBOT, "Table 8-4 minimum wire size", rows=[R57_REQ])

# --- Section 8.8: Control, Command & Signals System (R61-R78) ---
R65_BW = lim("limit.r65-b-bandwidth", "ROBOT-to-OPERATOR CONSOLE bandwidth at most 7 Mbit/s", [RULES["R65"]],
             T_RADIO, Measure.DATA_RATE, most=DataRate(7, "Mbit/s"), per=(Per.EACH_ROBOT,), when=(WMATCH,), judged_by=FSYS)
S("st.r65-b-1", "R65", "Bandwidth: no more than 7 Mbits/second.", "MUST_NOT", T_RADIO,
  "exceed 7 Mbit/s bandwidth", item="B", measure="DATA_RATE", number=num(None, "7", "Mbit/s"),
  when=[WMATCH], consequence=("NONE", ""), rows=[R65_BW])

R70_CNT = lim("limit.r70-rsl-count", "ROBOT must use 1 to 2 Robot Signal Lights (RSL)", [RULES["R70"]],
              T_RSL, Measure.COUNT, least=C(1), most=C(2), per=(Per.EACH_ROBOT,), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r70-1", "R70", "ROBOTS must use at least one (1), but no more than two (2), diagnostic Robot Signal Lights (RSL)",
  "MUST", T_RSL, "use 1 to 2 RSLs", measure="COUNT", number=num("1", "2", "items"),
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R70_CNT, T_RSL])

for _rk, _lbl, _must, _act, _qs, _qe, _subj in (
    ("R61", "ROBOTS controlled via one NI roboRIO with image FRC_2017_v8", Must.MUST, "use one roboRIO with FRC_2017_v8", "ROBOTS must be", "FRC_2017_v8.", T_ROBORIO),
    ("R62", "One OpenMesh Wireless Bridge (OM5P-AN/OM5P-AC) is only permitted comms device", Must.ONLY_THESE, "use only one OpenMesh Wireless Bridge", "One (1) OpenMesh", "during the MATCH.", T_RADIO),
    ("R63", "roboRIO Ethernet connected to Wireless Bridge 18-24 vPOE port", Must.MUST, "connect roboRIO to radio 18-24 vPOE port", "The roboRIO Ethernet", "Ethernet pigtail).", T_ROBORIO),
    ("R64", "Other Ethernet devices may not use UDP ports 1100-1200 except 1130 and 1140", Must.MUST_NOT, "transmit/receive UDP 1100-1200 except 1130/1140", "Ethernet-connected", "1130 and 1140.", T_RADIO),
    ("R65", "Only Table 3-2 network ports permitted between ROBOT and OPERATOR CONSOLE", Must.ONLY_THESE, "use only allowed network ports", "Network Ports:", "bi-directional", T_RADIO),
    ("R66", "roboRIO, Driver Station, and Wireless Bridge configured to correct Team number", Must.MUST, "configure Team number on control system", "The roboRIO,", "2017 Control System.", T_ROBORIO),
    ("R67", "All signals originate from OPERATOR CONSOLE via ARENA Ethernet network", Must.MUST, "send signals via ARENA Ethernet network", "All signals must", "Ethernet network.", T_OP_CONSOLE),
    ("R68", "No other wireless communication to/from/within ROBOT", Must.MUST_NOT, "use unauthorized wireless communication", "No form of", "R62 and R67.", T_ROBOT),
    ("R69", "Wireless Bridge mounted with diagnostic lights visible to ARENA personnel", Must.MUST, "mount radio with visible lights", "The Wireless Bridge", "ARENA personnel.", T_RADIO),
    ("R71", "Core control system items must not be tampered with or modified except A-N", Must.MUST_NOT, "modify core control system items", "The Driver Station", "following exceptions:", T_ROBOT),
    ("R72", "No 12VDC power, relay, or motor controller outputs directly to roboRIO", Must.MUST_NOT, "connect 12VDC/actuator outputs directly to roboRIO", "Neither 12VDC", "12VDC input).", T_ROBORIO),
    ("R73", "Relays, servo controllers, PWM motor controllers connected to roboRIO or legal MXP", Must.MUST, "connect relays/PWM controllers to roboRIO or MXP", "Every relay module", "any other source.", T_ROBORIO),
    ("R74", "MXP motor control directly, via passive conductors, or approved active device", Must.ONLY_THESE, "use only approved MXP connection methods", "If a motor is", "ACTIVE DEVICE:", T_ROBORIO),
    ("R75", "Jaguar/Talon SRX controlled via PWM or CAN (not both) with min firmware version", Must.MUST, "control Jaguar/Talon SRX properly with min firmware", "Each Jaguar or", "the same device.", T_MOTOR_CTRL),
    ("R76", "Each PCM controlled via CAN-bus from roboRIO with firmware >= 1.62", Must.MUST, "control PCM via CAN with firmware >=1.62", "Each PCM must", "version 1.62.", T_PCM),
    ("R77", "PDP CAN interface connected to roboRIO CAN-bus", Must.MUST, "connect PDP CAN to roboRIO CAN-bus", "The PDP CAN", "CAN-bus device).", T_PDP),
    ("R78", "CAN-bus connected to roboRIO CAN port without blocking communications", Must.MUST, "connect CAN-bus cleanly to roboRIO", "The CAN-bus must", "roboRIO CAN port.", T_ROBORIO),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], _subj, _must, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    _mod = "ONLY_THESE" if _must == Must.ONLY_THESE else ("MUST" if _must == Must.MUST else "MUST_NOT")
    _extra = {} if _mod == "ONLY_THESE" else {"demand": ["JUDGED"]}
    _rows = [_r] + ([T_ROBORIO] if _rk == "R61" else ([T_RADIO] if _rk == "R62" else []))
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qs, _qe), _mod, _subj, _act, when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=_rows, **_extra)

# --- Section 8.9: Pneumatic System (R79-R95) ---
R80_P = lim("limit.r80-rating", "Pneumatic items rated for burst/max pressure >= 125 psi", [RULES["R80"]],
            T_PNEUM, Measure.PRESSURE, least=Pressure(125, "psi"), basis=MAKER, per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP)
R84_F = lim("limit.r84-compressor-flow", "Single compressor flow rate at most 1.10 cfm at 12VDC", [RULES["R84"]],
            T_PNEUM, Measure.FLOW, most=Flow(Fraction(11, 10), "cfm"), basis=MAKER, per=(Per.EACH_ROBOT,), when=(INSPECT,), judged_by=INSP)
R86_P = lim("limit.r86-stored-pressure", "Stored air pressure on ROBOT at most 120 psi", [RULES["R86"]],
            T_PNEUM, Measure.PRESSURE, most=Pressure(120, "psi"), per=(Per.EACH_ROBOT,), when=(INSPECT, WMATCH), judged_by=INSP)
R87_P = lim("limit.r87-working-pressure", "Working air pressure on ROBOT at most 60 psi", [RULES["R87"]],
            T_PNEUM, Measure.PRESSURE, most=Pressure(60, "psi"), per=(Per.EACH_ROBOT,), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r80-1", "R80", rule_text("R80", "All pneumatic items", "125psi"), "MUST", T_PNEUM,
  "be rated >= 125 psi", measure="PRESSURE", number=num("125", None, "psi"), when=[INSPECT], consequence=("NONE", ""), rows=[R80_P])
S("st.r84-1", "R84", rule_text("R84", "Compressed air", "@ 12VDC."), "MUST", T_PNEUM,
  "single compressor <= 1.10 cfm at 12VDC", measure="FLOW", number=num(None, "1.1", "cfm"), when=[INSPECT], consequence=("NONE", ""), rows=[R84_F])
S("st.r86-1", "R86", "“Stored” air pressure on the ROBOT must be no greater than 120 psi (~827 kPa).", "MUST", T_PNEUM,
  "stored air pressure <= 120 psi", measure="PRESSURE", number=num(None, "120", "psi"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R86_P])
S("st.r87-1", "R87", "“Working” air pressure on the ROBOT must be no greater than 60 psi (~413 kPa)", "MUST", T_PNEUM,
  "working air pressure <= 60 psi", measure="PRESSURE", number=num(None, "60", "psi"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R87_P])

for _rk, _lbl, _must, _act, _qs, _qe in (
    ("R79", "No pneumatic parts other than those explicitly permitted in Section 8.9", Must.ONLY_THESE, "use only Section 8.9 pneumatic parts", "To satisfy multiple", "on the ROBOT."),
    ("R81", "All pneumatic COMPONENTS used in original unaltered condition except A-E", Must.MUST_NOT, "alter pneumatic components except A-E", "All pneumatic", "Exceptions are as follows:"),
    ("R82", "Only listed pneumatic system items A-L permitted on ROBOTS", Must.ONLY_THESE, "use only listed pneumatic items A-L", "The only pneumatic", "listed below."),
    ("R83", "If pneumatics used, required components A-G must be present per Figure 8-13", Must.MUST, "include required pneumatic circuit items A-G", "If pneumatic", "Figure 8-13."),
    ("R85", "Off-board compressor must still be controlled and powered by ROBOT when used", Must.MUST, "power/control off-board compressor via ROBOT", "The compressor", "when used."),
    ("R88", "Only listed components permitted upstream from primary regulator", Must.ONLY_THESE, "place only listed items upstream of regulator", "Only the compressor,", "from the regulator."),
    ("R89", "Pressure gauges easily visible upstream and downstream of regulator", Must.MUST, "mount pressure gauges visibly", "Pressure gauges must", "“working” pressures."),
    ("R90", "Off-board compressor: stored gauge and pressure switch must be together", Must.MUST, "keep stored gauge and pressure switch together", "If the compressor", "are satisfied."),
    ("R91", "If stored gauge off-board, only <=60 psi stored on ROBOT with working gauge on-board", Must.MUST, "store only working air if stored gauge off-board", "If the stored", "at all times"),
    ("R92", "Relief valve attached directly/hard-fitted to compressor, set to 125 psi", Must.MUST, "mount and set relief valve to 125 psi", "The relief valve", "the ROBOT."),
    ("R93", "Pressure switch must be Nason SM-2B-115R/443 wired to PCM or roboRIO", Must.MUST, "use Nason SM-2B-115R/443 pressure switch", "The pressure switch", "requirements are:"),
    ("R94", "Pressure vent plug must manually vent all stored pressure and be accessible", Must.MUST, "install accessible manual pressure vent plug", "Any pressure vent", "must be:"),
    ("R95", "Outputs from multiple solenoid valves must not be plumbed together", Must.MUST_NOT, "plumb multiple solenoid outputs together", "The outputs from", "plumbed together."),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], T_PNEUM, _must, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    _mod = "ONLY_THESE" if _must == Must.ONLY_THESE else ("MUST" if _must == Must.MUST else "MUST_NOT")
    _extra = {} if _mod == "ONLY_THESE" else {"demand": ["JUDGED"]}
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qs, _qe), _mod, T_PNEUM, _act, when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[_r], **_extra)

# --- Section 8.10: OPERATOR CONSOLE (R96-R101) ---
R99_L = lim("limit.r99-a-length", "OPERATOR CONSOLE length at most 60 in.", [RULES["R99"]], T_OP_CONSOLE, Measure.LENGTH, most=L(60), when=(INSPECT, WMATCH), judged_by=INSP)
R99_D = lim("limit.r99-b-depth", "OPERATOR CONSOLE depth at most 14 in.", [RULES["R99"]], T_OP_CONSOLE, Measure.DEPTH, most=L(14), when=(INSPECT, WMATCH), judged_by=INSP)
R99_H = lim("limit.r99-c-height", "OPERATOR CONSOLE height at most 6 ft. 6 in. above floor", [RULES["R99"]], T_OP_CONSOLE, Measure.TOP_ABOVE, most=L(78), reference=T_CARPET, when=(INSPECT, WMATCH), judged_by=INSP)
R99_D_REQ = req("req.r99-d", "OPERATOR CONSOLE must not attach to FIELD except per G15", [RULES["R99"]], T_OP_CONSOLE, Must.MUST_NOT, involves=(T_FIELD,), excludes=(own(T_HOOK_LOOP), own(T_OUTLET), own(T_ETHERNET)), when=(INSPECT, WMATCH), judged_by=INSP)
S("st.r99-a-1", "R99", "A. be longer than 60 in. (~152 cm)", "MUST_NOT", T_OP_CONSOLE, "be longer than 60 in.", item="A", measure="LENGTH", number=num(None, "60", "in"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R99_L])
S("st.r99-b-1", "R99", "B. be deeper than 14 in. (~35 cm)", "MUST_NOT", T_OP_CONSOLE, "be deeper than 14 in.", item="B", measure="DEPTH", number=num(None, "14", "in"), when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R99_D])
S("st.r99-c-1", "R99", "C. extend more than 6 ft. 6 in. (~198 cm) above the floor", "MUST_NOT", T_OP_CONSOLE, "extend more than 6 ft. 6 in. above floor", item="C", measure="TOP_ABOVE", number=num(None, "78", "in"), object=[T_CARPET], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R99_H])
S("st.r99-d-1", "R99", "D. attach to the FIELD (except as permitted by G15)", "MUST_NOT", T_OP_CONSOLE, "attach to FIELD except per G15", item="D", demand=["JUDGED"], object=[T_FIELD, "thing.hook-and-loop:OWN", "thing.power-outlet:OWN", "thing.ethernet-cable:OWN"], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[R99_D_REQ])

for _rk, _lbl, _must, _act, _qs, _qe in (
    ("R96", "Only NI Driver Station software rev 17.0.1+ permitted", Must.MUST, "use NI DS software rev 17.0.1+", "The Driver Station", "17.0.1 or newer."),
    ("R97", "OPERATOR CONSOLE must include visible graphic display for DS diagnostics", Must.MUST, "include visible DS diagnostic display", "The OPERATOR CONSOLE,", "in a MATCH."),
    ("R98", "DS device connects to FMS only via PLAYER STATION Ethernet cable", Must.MUST, "connect DS to FMS via Ethernet cable", "Devices hosting", "quickly accessible."),
    ("R100", "No wireless comms to/from/within OPERATOR CONSOLE other than ARENA", Must.MUST_NOT, "use wireless comms on OPERATOR CONSOLE", "Other than the system", "OPERATOR CONSOLE."),
    ("R101", "OPERATOR CONSOLES shall not be hazardous, unsafe, or interfere", Must.MUST_NOT, "be hazardous, unsafe, or interfering", "OPERATOR CONSOLES", "other ROBOTS."),
):
    _r = req(f"req.{_rk.lower()}", _lbl, [RULES[_rk]], T_OP_CONSOLE, _must, when=(INSPECT, WMATCH), judged_by=INSP)
    globals()[f"{_rk}_REQ"] = _r
    S(f"st.{_rk.lower()}-1", _rk, rule_text(_rk, _qs, _qe), "MUST" if _must == Must.MUST else "MUST_NOT",
      T_OP_CONSOLE, _act, demand=["JUDGED"], when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[_r] + ([T_OP_CONSOLE] if _rk == "R97" else []))

# --- Section 9: I01 (robot definition) & I04 (team-supplied ROPE specs) ---
I01_REQ = req("req.i01", "ROBOT must be built by Team to play FIRST STEAMWORKS with all basic systems", [RULES["I01"]],
              T_ROBOT, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
S("st.i01-1", "I01", rule_text("I01", "The ROBOT is an", "FIRST STEAMWORKS"), "MUST", T_ROBOT,
  "be built by Team with basic systems to play FIRST STEAMWORKS", demand=["JUDGED"],
  when=[INSPECT, WMATCH], consequence=("NONE", ""), rows=[I01_REQ, T_ROBOT])

I04_W = lim("limit.i04-a-width", "Team-supplied ROPE max width 1 in. (nominal)", [RULES["I04"]], T_TEAM_ROPE, Measure.WIDTH, most=L(1), when=(INSPECT,), judged_by=INSP)
I04_MIN_L = lim("limit.i04-b-min-len", "Team-supplied ROPE length at least 5 ft. 3 in.", [RULES["I04"]], T_TEAM_ROPE, Measure.LENGTH, least=L(63), when=(INSPECT,), judged_by=INSP)
I04_MAX_L = lim("limit.i04-c-max-len", "Team-supplied ROPE length at most 8 ft.", [RULES["I04"]], T_TEAM_ROPE, Measure.LENGTH, most=L(96), when=(INSPECT,), judged_by=INSP)
I04_REQ = req("req.i04", "Team-supplied ROPE must be flexible non-metallic fiber with retaining feature per I04 D-I",
              [RULES["I04"]], T_TEAM_ROPE, Must.MUST, when=(INSPECT,), judged_by=INSP)
S("st.i04-a-1", "I04", "A. have a maximum width (W) of 1 in. (nominal)", "MUST", T_TEAM_ROPE, "width at most 1 in.", item="A", measure="WIDTH", number=num(None, "1", "in"), when=[INSPECT], consequence=("NONE", ""), rows=[I04_W])
S("st.i04-b-1", "I04", "B. be designed/configured to be at least 5 ft. 3 in. (~160 cm) long", "MUST", T_TEAM_ROPE, "length at least 5 ft. 3 in.", item="B", measure="LENGTH", number=num("63", None, "in"), when=[INSPECT], consequence=("NONE", ""), rows=[I04_MIN_L])
S("st.i04-c-1", "I04", "C. be designed/configured to not exceed a length of 8 ft. (~244 cm)", "MUST_NOT", T_TEAM_ROPE, "length exceed 8 ft.", item="C", measure="LENGTH", number=num(None, "96", "in"), when=[INSPECT], consequence=("NONE", ""), rows=[I04_MAX_L])
S("st.i04-d-1", "I04", rule_text("I04", "D. consist entirely", "activate the TOUCHPAD."), "MUST", T_TEAM_ROPE, "meet material, retaining feature, and flexibility rules", item="D", demand=["JUDGED"], when=[INSPECT], consequence=("NONE", ""), rows=[I04_REQ])


# =====================================================================================================================
# Statements for Passes 4-6 (Sections & Tables)
# =====================================================================================================================
S("st.2-1", "2", SEC_2.quote, "IS", GAME, "game name and 3-team alliance overview", rows=[GAME])
S("st.3-1", "3", SEC_3.quote, "IS", T_ARENA, "ARENA overview and nominal dimensions", rows=[T_ARENA])
S("st.3.1-1", "3.1", SEC_3_1.quote, "IS", Z_ALLIANCE_STATION, "FIELD zones and markings",
  rows=[Z_ALLIANCE_STATION, Z_BASE_LINE, Z_KEY, Z_LAUNCHPAD, Z_LAUNCHPAD_LINE, Z_LOADING_LANE, Z_NEUTRAL_ZONE, Z_RETRIEVAL_ZONE, Z_STARTING_LINE, D_AS_W, D_AS_D])
S("st.3.2-1", "3.2", SEC_3_2.quote, "IS", T_FIELD, "FIELD and carpet", rows=[T_FIELD, Z_FIELD, T_CARPET, D_FIELD_W, D_FIELD_D])
S("st.3.3-1", "3.3", SEC_3_3.quote, "IS", T_GUARDRAIL, "GUARDRAIL and gates", rows=[T_GUARDRAIL, T_GATE, D_GATE_W])
S("st.3.4-1", "3.4", SEC_3_4.quote, "IS", T_AIRSHIP, "AIRSHIP and PORTS", rows=[T_AIRSHIP, T_PORT, D_PORT_W, D_PORT_H])
S("st.3.4.1-1", "3.4.1", SEC_3_4_1.quote, "IS", T_ROTOR, "ROTORS", rows=[T_ROTOR])
S("st.3.4.2-1", "3.4.2", SEC_3_4_2.quote, "IS", T_AXLE, "GEAR sets, CRANK, AXLE, Reserve GEAR, and event-level note",
  rows=[T_AXLE, T_CRANK, SUP_GEAR_RESERVE, EVT_REGULAR, EVT_DISTRICT_CHAMP, EVT_CHAMP, ACH_ROTOR_TURNING, CAP_ROTORS])
S("st.3.5-1", "3.5", SEC_3_5.quote, "IS", T_LIFT, "LIFTS", rows=[T_LIFT, R_GEAR_LIFT])
S("st.3.6-1", "3.6", SEC_3_6.quote, "IS", T_STEAM_TANK, "STEAM TANK", rows=[T_STEAM_TANK])
S("st.3.7-1", "3.7", SEC_3_7.quote, "IS", T_DAVIT, "DAVIT", rows=[T_DAVIT])
S("st.3.8-1", "3.8", SEC_3_8.quote, "IS", T_ROPE, "ROPE", rows=[T_ROPE])
S("st.3.9-1", "3.9", SEC_3_9.quote, "IS", T_TOUCHPAD, "TOUCHPAD geometry and Ready for Takeoff", rows=[T_TOUCHPAD, D_TP_H, ACH_READY_TAKEOFF])
S("st.3.10-1", "3.10", SEC_3_10.quote, "IS", T_HOPPER, "HOPPERS", rows=[T_HOPPER, D_HOP_W, D_HOP_D, D_HOP_H])
S("st.3.11-1", "3.11", SEC_3_11.quote, "IS", T_ALLIANCE_WALL, "ALLIANCE WALL", rows=[T_ALLIANCE_WALL])
S("st.3.11.1-1", "3.11.1", SEC_3_11_1.quote, "IS", T_PLAYER_STATION, "PLAYER STATION components",
  rows=[T_PLAYER_STATION, T_PS_SHELF, T_HOOK_LOOP, T_OUTLET, T_ETHERNET, T_ESTOP, D_SHELF_W, D_SHELF_D])
S("st.3.11.2-1", "3.11.2", SEC_3_11_2.quote, "IS", T_OVERFLOW_LS, "Overflow LOADING STATION", rows=[T_OVERFLOW_LS, T_LOADING_STATION, R_LOADING_OUT])
S("st.3.11.3-1", "3.11.3", SEC_3_11_3.quote, "IS", T_RETURN_LS, "Return LOADING STATION", rows=[T_RETURN_LS, T_LOADING_STATION, R_LOADING_OUT])
S("st.3.11.4-1", "3.11.4", SEC_3_11_4.quote, "IS", T_BOILER, "BOILER and GOALS",
  rows=[T_BOILER, T_HIGH_GOAL, T_LOW_GOAL, T_GOAL, D_BOILER_W, D_BOILER_D, D_BOILER_H, D_HG_DIA, D_HG_H, D_LG_W, D_LG_H, D_LG_BOT])
S("st.3.12.1-1", "3.12.1", SEC_3_12_1.quote, "IS", PC_FUEL, "FUEL dimensions and mass", rows=[PC_FUEL, T_GAME_PIECE, D_FUEL_DIA, D_FUEL_M])
S("st.3.12.2-1", "3.12.2", SEC_3_12_2.quote, "IS", PC_GEAR, "GEAR dimensions and mass", rows=[PC_GEAR, T_GAME_PIECE, D_GEAR_DIA, D_GEAR_T, D_GEAR_M])
S("st.4.1-1", "4.1", SEC_4_1.quote, "IS", P_AUTO, "MATCH periods (AUTO and TELEOP)", rows=[GAME, P_AUTO, P_TELEOP])
S("st.4.2-1", "4.2", SEC_4_2.quote, "IS", SUP_FUEL_TOTAL, "GAME PIECE staging and preloads",
  rows=[GAME, SUP_FUEL_TOTAL, SUP_FUEL_LANE, SUP_FUEL_HOPPER, SUP_FUEL_PRELOAD, SUP_GEAR_TOTAL, SUP_GEAR_LANE, SUP_GEAR_RESERVE, SUP_GEAR_PRELOAD, G01_PRELOAD_FUEL, G01_PRELOAD_GEAR])
S("st.4.3-1", "4.3", SEC_4_3.quote, "IS", ACH_BOILER_KPA, "Fractional kPa pressure accumulation and carryover",
  rows=[ACH_AUTO_FUEL_HIGH, ACH_AUTO_FUEL_LOW, ACH_TELEOP_FUEL_HIGH, ACH_TELEOP_FUEL_LOW, ACH_BOILER_KPA, AW_BOILER_KPA, ACH_KPA_BONUS])
S("st.4.5-1", "4.5", SEC_4_5.quote, "IS", T_DRIVE_TEAM, "DRIVE TEAM composition", rows=[T_DRIVE_TEAM, T_ALLIANCE_PEOPLE])
S("st.8.1-1", "8.1", SEC_8_1.quote, "IS", T_COMPONENT, "COMPONENT and MECHANISM definitions", rows=[T_COMPONENT, T_MECHANISM])
S("st.10.7-1", "10.7", SEC_10_7.quote, "IS", ADD_TEAM, "YELLOW CARD additive conversion to RED CARD", rows=[ADD_TEAM, ADD_ALLIANCE])

S("st.table-3-1-1", "Table 3-1", TBL_3_1.quote, "IS", SUP_GEAR_TOTAL, "Table 3-1 pre-populated and pilot-placed GEARS", rows=[SUP_GEAR_TOTAL])
S("st.table-4-1-1", "Table 4-1", TBL_4_1.quote, "EARNS", AW_BOILER_KPA, "Table 4-1 match point and RP awards",
  rows=[ACH_AUTO_MOBILITY, AW_AUTO_MOBILITY, CAP_AUTO_MOBILITY,
        ACH_AUTO_FUEL_HIGH, ACH_AUTO_FUEL_LOW, ACH_TELEOP_FUEL_HIGH, ACH_TELEOP_FUEL_LOW,
        ACH_BOILER_KPA, AW_BOILER_KPA, ACH_KPA_BONUS, AW_KPA_BONUS_RP, AW_KPA_BONUS_PLAYOFF,
        EVT_REGULAR, EVT_DISTRICT_CHAMP, EVT_CHAMP,
        ACH_ROTOR_TURNING, AW_ROTOR_AUTO, AW_ROTOR_TELEOP, CAP_ROTORS,
        ACH_FOUR_ROTORS, AW_FOUR_ROTORS_RP, AW_FOUR_ROTORS_PLAYOFF,
        ACH_READY_TAKEOFF, AW_READY_TAKEOFF, CAP_TAKEOFF_ROBOT,
        ACH_WIN, AW_WIN, ACH_TIE, AW_TIE])
S("st.table-4-2-1", "Table 4-2", TBL_4_2.quote, "IS", PEN_FOUL, "Table 4-2 penalties",
  rows=[PEN_FOUL, PEN_TECH, PEN_YELLOW, PEN_RED, PEN_DISABLE, PEN_DQ, ADD_TEAM])
S("st.table-4-3-1", "Table 4-3", TBL_4_3.quote, "IS", T_DRIVE_TEAM, "Table 4-3 DRIVE TEAM roles",
  rows=[T_COACH, T_DRIVER, T_HUMAN, T_PILOT, T_DRIVE_TEAM, T_DRIVERS_HPS])

# Helper references used by rule statements
for _sid, _helpers in (
    ("st.s03-1", [PEN_BARRED]),
    ("st.s05-1", [Z_OUTSIDE_FIELD]),
    ("st.s12-1", [PEN_WARN]),
    ("st.g01-1", [PEN_HELD, SUP_FUEL_PRELOAD, SUP_GEAR_PRELOAD]),
    ("st.g03-a-1", [T_DRIVERS_COACHES]),
    ("st.g20-1", [P_ENDGAME]),
    ("st.h11-1", [P_ENDGAME]),
    ("st.g26-1", [R_GEAR_LIFT]),
    ("st.h08-1", [R_LOADING_OUT]),
    ("st.r04-1", [T_BATTERY, T_BATT_CONN]),
    ("st.r44-1", [T_BATT_CONN]),
    ("st.r35-1", [T_PCM_CH]),
    ("st.table-8-1-1", [R32_ALLOW, R32_CIM_QTY, R32_SERVO_COST]),
    ("st.table-8-2-1", [R35_DEFAULT, T_CUSTOM_CIRCUIT, T_MOTOR_CTRL, T_PCM, T_RELAY_MOD]),
    ("st.table-8-3-1", [R56_MAX_A, T_CUSTOM_CIRCUIT, T_MOTOR_CTRL, T_PCM, T_RELAY_MOD, T_VRM]),
):
    USES.setdefault(_sid, []).extend(ids(_helpers))

# Section background prose already read (facts live in rows above)
for _sec, _snippet in (
    ("3.1", "There are several areas on the FIELD relevant"),
    ("3.2", "There are two versions of GUARDRAILS and PLAYER"),
    ("3.4", "The deck is accessed by a step ladder. The st"),
    ("3.4.2", "When a GEAR set for ROTORS 2, 3, or 4 is complete ... A yellow stack light is installed next to ROT"),
    ("3.5", "The center LIFT is flanked by two ½-in."),
    ("3.6", "Three windows in the STEAM TANK contain Phili"),
    ("3.9", "The TOUCHPAD plate must be pressed such that ... The force required to activate the TOUCHPAD ... The force required to move the TOUCHPAD throu ... While a force less than 75 lbs ... Teams may wish to consider a reasonable ... Figure 3-22 shows the two extreme states of t ... Figure 3-23 shows examples where the TOUCHPAD ... A plastic dome is mounted above each TOUCHPAD"),
    ("3.11.1", "Each PLAYER STATION supports one (1) BANNER H ... Each PLAYER STATION contains the following el ... Note: The power outlet circuit breaker has be ... One Team sign: displays the Team number and l ... One Team LED: indicates ALLIANCE color, ROBOT ... Solid: indicates that the ROBOT is connected ... Blinking: indicates that either the Field Man ... Off: indicates that the MATCH has not started ... If the amber LED is on, the E-stop button has ... One Timer: displays the official time remaini ... Competition ARENA hardware and wiring: mostly"),
    ("3.11.2", "An Overflow LOADING STATION is located two (2 ... The Overflow LOADING STATION shelf is 2 ft."),
    ("3.11.3", "Return LOADING STATIONS are located in each o ... There are two (2) shelves, 2 ft."),
    ("3.11.4", "The High Efficiency GOAL geometry can be simu ... A series of nets is installed behind the BOILER ... The capacity of the Low Efficiency GOAL is se ... A BOILER processes FUEL in to steam at an ave ... FIRST instructs FTAs to test BOILER counting"),
    ("4.2", "Each MATCH begins with GAME PIECES, elements ... When a DRIVE TEAM loads their ROBOT onto the FIELD ... pre-load one (1) GEAR in or on their ROBOT ... pre-load up to ten (10) FUEL in or on ... in reference to pre-loaded GAME PIECES ... A DRIVE TEAM may elect to switch one of the R ... If order placement of ROBOTS or ROPES matters"),
    ("4.3", "ALLIANCES are rewarded for accomplishing various actions ... FUEL contributes to an ALLIANCE ... Like the reduction of prepopulated GEARS for"),
    ("4.5", "There may be up to two (2) PILOTS per ALLIANCE ... PILOTS are strongly encouraged to make sure s"),
    ("8.1", "The rules listed below explicitly address legal parts ... Another intent of these rules is to have all ... Many rules in this section reference Commerci ... Example 1: A Team orders two (2) ROBOT grippe ... Example 2: A Team obtains openly available bl ... Example 3: A Team obtains openly available de ... Example 4: A COTS part that has non-functiona ... Example 5: A team has a COTS single-board pro ... Example 6: A team has a COTS gearbox which ha ... A VENDOR is a legitimate business source for ... has a Federal Tax Identification number ... wholly owned subsidiary ... must be able to ship any general ... should maintain sufficient stock or produc ... makes their products available to all FIRS ... The intent of this definition it to be as inc ... FIRST desires to permit Teams to have the bro ... Ideally, chosen VENDORS should have national ... A FABRICATED ITEM is any COMPONENT or MECHANI ... Note that it is possible for an item ... Teams may be asked to provide documentation p ... Some of these rules make use of English unit ... Teams should acknowledge the support provided ... FIRST Robotics Competition can be a full-cont"),
    ("10.7", "In addition to rule violations explicitly listed ... As noted in Section 4.4 Rule Violations and C"),
):
    S(f"st.{_sec}-bg-1", _sec, _snippet, "IS", "", "section description, examples, or background prose", scope="OUT_NOT_A_RULE")

# Drawing sources (read_from IMAGE: numbers and short BOM labels only, FE-00040 rev A)
S("st.fe-00040-sheet-2-1", "FE-00040 sheet 2", FE_2.quote, "IS", T_AIRSHIP, "drawn field assembly BOM quantities",
  read_from="IMAGE", rows=[T_AIRSHIP, T_HOPPER, T_BOILER])
S("st.fe-00040-sheet-3-1", "FE-00040 sheet 3", FE_3.quote, "IS", T_FIELD, "drawn structure placement dimensions",
  read_from="IMAGE", rows=[T_FIELD, T_AIRSHIP, T_HOPPER, T_BOILER])
S("st.fe-00040-sheet-4-1", "FE-00040 sheet 4", FE_4.quote, "IS", Z_ALLIANCE_STATION, "drawn zone and tape line dimensions",
  read_from="IMAGE", rows=[Z_ALLIANCE_STATION])
S("st.fe-00040-01-1", "FE-00040-01", FE_01.quote, "IS", T_ALLIANCE_WALL, "drawn end wall BOM",
  read_from="IMAGE", rows=[T_ALLIANCE_WALL])
S("st.fe-00040-02-1", "FE-00040-02", FE_02.quote, "IS", T_GUARDRAIL, "drawn side border and gate BOM",
  read_from="IMAGE", rows=[T_GUARDRAIL, T_GATE])
S("st.fe-00040-04-1", "FE-00040-04", FE_04.quote, "IS", T_ALLIANCE_WALL, "drawn end wall BOM",
  read_from="IMAGE", rows=[T_ALLIANCE_WALL])
S("st.fe-00040-10-1", "FE-00040-10", FE_10.quote, "IS", T_GUARDRAIL, "drawn side border and gate BOM",
  read_from="IMAGE", rows=[T_GUARDRAIL, T_GATE])
