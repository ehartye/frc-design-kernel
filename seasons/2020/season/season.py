"""2020 FIRST Robotics Competition, INFINITE RECHARGE: the season, described from manual/manual.md only.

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


def awd(ident, label, sources, achievement, value, during, assessed, levels=BOTH_LEVELS,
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
        return text[i:text.index(end, i) + len(end)]
    j = text.find(". ", i)
    return text[i:] if j < 0 else text[i:j + 1]


# =====================================================================================================================
# Pass 3. Sources and scope
# =====================================================================================================================
# READING: issued Blank.NOT_STATED. The official 2020 PDF prints no issue date on its cover, running headers/footers,
# or revision table. The PDF's metadata CreationDate is not printed on the document. sha256 identifies the exact edition read.
# version copies the revision marks printed in each section's running footer (V0 to V9).
MANUAL = Document(
    id="doc.manual", label="2020 FRC Game and Season Manual (INFINITE RECHARGE)", kind=DocKind.MANUAL,
    version="V0 to V9, per section in the running footers: section 5 V0, sections 1, 2, 6 V1, section 12 V2, section 11 V3, sections 8, 10 V4, section 3 V5, section 4 V6, section 9 V8, section 7 V9",
    issued=NS,
    location="https://firstfrc.blob.core.windows.net/frc2020/Manual/2020FRCGameSeasonManual.pdf",
    sha256="8f18b8f3fa258326eb9803190c393ecb4b2d50cbd0c6fa3094a9a5405d48ab7e",
)

FIELD_LAYOUT = Document(
    id="doc.field-layout", label="2020 Field Layout and Marking (FE-2020)", kind=DocKind.DRAWING,
    version="FE-2020 rev C (plus FE-2020-02, FE-2020-03)",
    issued=datetime.date(2020, 2, 6),
    location="https://firstfrc.blob.core.windows.net/frc2020/PlayingField/LayoutandMarkingDiagram.pdf",
    sha256="7595a13bbe2107bc30f1af235309e8d0ba08f50aa76ebaf372fbe8d8998c6e24",
)

FE_3 = Source(id="src.fe-2020-sheet-3", label="FE-2020 sheet 3: zones and tape markings", key="FE-2020 sheet 3",
              kind=SourceKind.FIGURE, document=FIELD_LAYOUT, page=3, coverage=Coverage.COVERED,
              quote='120.0; 30.0; 60.0; 48.0; 28.0; 55.5; 216.0; 108.0; 27.75 ±.25; 36.0 ±.25; 2" Red; 2" Blue; 2" White')
FE_4 = Source(id="src.fe-2020-sheet-4", label="FE-2020 sheet 4: controlled field dimensions", key="FE-2020 sheet 4",
              kind=SourceKind.FIGURE, document=FIELD_LAYOUT, page=4, coverage=Coverage.COVERED,
              quote='198.75±1.0; (116.00); (51.06); 21.63; (43.75); (112.88)')
FE_5 = Source(id="src.fe-2020-sheet-5", label="FE-2020 sheet 5: reference layout", key="FE-2020 sheet 5",
              kind=SourceKind.FIGURE, document=FIELD_LAYOUT, page=5, coverage=Coverage.COVERED,
              quote='(258.90); (194.63); (122.63); (86.63); (130.36); (206.57); (374.59)')
FE_02 = Source(id="src.fe-2020-02", label="FE-2020-02: Side Border", key="FE-2020-02",
               kind=SourceKind.FIGURE, document=FIELD_LAYOUT, page=7, coverage=Coverage.COVERED,
               quote='FE-00047; FE-00051; FE-00052; FE-2020-02')
FE_03 = Source(id="src.fe-2020-03", label="FE-2020-03: End Wall", key="FE-2020-03",
               kind=SourceKind.FIGURE, document=FIELD_LAYOUT, page=8, coverage=Coverage.COVERED,
               quote='FE-00004; GE-20200; GE-20300; GE-20329; GE-20330; FE-2020-03')

OUT_EVENT_RULES = {
    # READING: S2 entering the FIELD between matches (green lights): event rule.
    "S2": "entering the FIELD between matches",
    # READING: S3 entering/exiting FIELD through open gates: event rule.
    "S3": "entering/exiting FIELD through gates",
    # READING: S7 team members staying off SHIELD GENERATOR / CONTROL PANELS: event conduct/safety.
    "S7": "staying off field structures as event participants",
    # READING: C2 civility: conduct at the event.
    "C2": "civility",
    # READING: C3 encouraging another alliance to throw a match: conduct.
    "C3": "asking others to throw a match",
    # READING: C4 agreeing to throw a match: conduct.
    "C4": "agreeing to throw a match",
    # READING: C5 entering only one ROBOT at an event: event eligibility.
    "C5": "entering robots at the event",
    # READING: C6 showing up to assigned matches: participation.
    "C6": "participation",
    # READING: C7 prompt arrival/removal / event schedule delays: event rule.
    "C7": "event delays",
    # READING: C9 addressing the Head REFEREE: event procedure.
    "C9": "addressing the Head REFEREE",
    # READING: H11 only current match DRIVE TEAMS in ALLIANCE STATIONS: who may be in areas.
    "H11": "who may be in the ALLIANCE STATIONS",
    # READING: H12 identification buttons and captain identifiers: event identification.
    "H12": "identification badges",
    # READING: H13 restricted-area team members coaching/signaling: event access rule.
    "H13": "restricted-area access conduct",
    # READING: R16 working on/practicing with robot only during pit hours: event rule.
    "R16": "work on the robot only in pit hours",
    # READING: R34 battery charger connector: charger is pit equipment, not robot.
    "R34": "battery charger",
    # READING: R35 battery charger peak current: charging is what teams do at event.
    "R35": "battery charging",
    # READING: I2 pass initial inspection before playing: eligibility.
    "I2": "eligibility",
    # READING: I4 re-inspection procedure: event inspection rule.
    "I4": "re-inspection",
    # READING: I5 exploiting re-inspection: event inspection rule.
    "I5": "re-inspection",
    # READING: I6 presenting a Bill of Materials (BOM) at Inspection: event inspection procedure.
    "I6": "presenting BOM at inspection",
    # READING: I7 presenting robot powered off for inspection: inspection procedure.
    "I7": "presenting for inspection",
    # READING: I8 student present at inspection: inspection procedure.
    "I8": "inspection attendance",
    # READING: T1 measurement period: tournament procedure.
    "T1": "measurement period",
    # READING: T2 submitting timeout coupon: tournament procedure.
    "T2": "tournament timeouts",
    # READING: T3 requesting timeout/backup team after stopped playoff match: tournament procedure.
    "T3": "tournament timeouts and backup teams",
    # READING: T4 wearing proper buttons on ARENA floor during Division/Championship Playoff matches: event access rule.
    "T4": "playoff floor identification buttons",
}

OUT_NOT_RULE: dict[str, str] = {}


def _coverage(key: str) -> Coverage:
    if key in OUT_EVENT_RULES:
        return Coverage.OUT_EVENT
    if key in OUT_NOT_RULE:
        return Coverage.OUT_NOT_A_RULE
    return Coverage.COVERED


SRC: dict[str, Source] = {}
for _k, _q in QUOTES.items():
    SRC[_k] = Source(id=f"src.{_k.lower()}", label=f"rule {_k}", key=_k, kind=SourceKind.NUMBERED_RULE,
                     document=MANUAL, page=_q["page"], quote=_q["text"], coverage=_coverage(_k))

for _k, _why in OUT_EVENT_RULES.items():
    _t = QUOTES[_k]["text"]
    S(f"st.{_k.lower()}-1", _k, _t, "IS", "", _why, scope="OUT_EVENT")
for _k, _why in OUT_NOT_RULE.items():
    S(f"st.{_k.lower()}-1", _k, QUOTES[_k]["text"], "IS", "", _why, scope="OUT_NOT_A_RULE")


def section(key: str, page: int, quote: str, kind: SourceKind = SourceKind.SECTION, ident: str = "") -> Source:
    return Source(id=ident or "src." + re.sub(r"[^a-z0-9.]+", "-", key.lower()).strip("-"),
                  label=key[:100], key=key, kind=kind, document=MANUAL, page=page,
                  quote=quote, coverage=Coverage.COVERED)


def table_rows(caption: str) -> list[dict]:
    return find_table(MANUAL_MD, caption)["rows"]


def table_source(caption: str, key: str) -> Source:
    t = find_table(MANUAL_MD, caption)
    return section(key, t["page"], " ... ".join(r["quote"] for r in t["rows"]), SourceKind.TABLE)


GLOSSARY_ROWS = table_rows("12 GLOSSARY")[1:]
GLOSSARY = {r["values"][0]: r for r in GLOSSARY_ROWS}
_GLOSS_CACHE: dict[str, Source] = {}


def gloss(term: str) -> Source:
    if term not in _GLOSS_CACHE:
        r = GLOSSARY[term]
        _GLOSS_CACHE[term] = section(f"Glossary: {term}", r["page"], r["quote"], SourceKind.GLOSSARY,
                                     ident="src.glossary-" + re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-"))
    return _GLOSS_CACHE[term]


SEC_3_1 = section("3.1", 14, "Each FIELD for INFINITE RECHARGE is 26 ft. 11¼ in. (~821 cm) by 52 ft. 5¼ in. "
                  "(~1598 cm) carpeted area bound by and including the inward- and upward-facing surfaces of the "
                  "guardrails and inward-facing surfaces of the ALLIANCE WALLS (except Chute surfaces and any "
                  "surface beyond the face of the POWER PORT). It is populated with a SHIELD GENERATOR, TRENCHES, "
                  "LOADING BAYS, and POWER PORTS. ... Guardrails form the long edges of the FIELD and are a 1 ft. "
                  "7 in. (~48 cm) tall system ... There are four (4) gates in the guardrail ... The gate passthrough, "
                  "when open, is 3 ft. 2 in. (~97 cm) wide.")
SEC_3_2 = section("3.2", 16, "Unless otherwise specified, the tape used to mark lines and zones throughout the FIELD "
                  "is 2-in. (~5cm) 3M™ Premium Matte Cloth (Gaffers) Tape (GT2) or comparable gaffers tape. ... "
                  "ALLIANCE STATION: a 30-ft. (~914 cm) wide by 10 ft. 9⅛ in. (~328 cm) to 12 ft. 10⅞ in. (~393 cm) "
                  "deep infinitely tall volume ... INITIATION LINE: a white tape line spanning the width of the FIELD "
                  "and located 10 ft. (~305 cm) from the face of PLAYER STATION 2 to the near edge of the tape. An "
                  "ALLIANCE’S INITIATION LINE is located in the opponent’s SECTOR. ... LOADING ZONE: a 5 ft. (~152 cm) "
                  "wide, 2 ft. 6 in. (~76 cm) deep infinitely tall volume with a triangular base ... The LOADING ZONE "
                  "includes the ALLIANCE colored tape. ... RENDEZVOUS POINT: a 5 ft. 6¾ in. (~170 cm) wide, 12 ft. "
                  "6¾ in. (~383 cm) deep, infinitely tall volume formed by the ALLIANCE colored BOUNDARIES and the "
                  "black BOUNDARY pair that divides the Red and the Blue BOUNDARIES. The RENDEZVOUS POINT includes "
                  "the ALLIANCE colored BOUNDARIES. ... SECTOR: A 26 ft. 11¼ in. (~821 cm) wide by 10 ft. 2 in. "
                  "(~310 cm) deep infinitely tall volume ... The SECTOR includes the INITIATION LINE. ... "
                  "STARTING LINE: a white tape line spanning the width of the carpet and located 2 ft. 4 in. (~71 cm) "
                  "from the back of the PLAYER STATION 2 diamond plate panel to the near edge of the tape. ... "
                  "TARGET ZONE: a 4 ft. (~122 cm) wide, 2 ft. 6 in. (~76 cm) deep infinitely tall volume with a "
                  "triangular base ... The TARGET ZONE includes the ALLIANCE colored tape. ... TRENCH RUN: a 4 ft. "
                  "7 ½ in. (~141 cm) wide, 18 ft. (~549 cm) deep, infinitely tall volume ... The TRENCH RUN includes "
                  "the ALLIANCE colored tape.")
SEC_3_3 = section("3.3", 18, "The SHIELD GENERATOR is a 14 ft. 1½ in. (~431 cm) wide, 15 ft. ¾ in. (~459 cm) deep, "
                  "and 9 ft. 6½ in. (~291 cm) tall structure located in the center of the field, oriented at a 22.5 "
                  "degree angle relative to the guardrails. The SHIELD GENERATOR has one (1) GENERATOR SWITCH per "
                  "ALLIANCE. BOUNDARIES divide the floor of the SHIELD GENERATOR into sections. Spaces between "
                  "BOUNDARIES include flooring protection to prevent floor damage. All flooring between BOUNDARIES "
                  "is part of the SHIELD GENERATOR.")
SEC_3_3_1 = section("3.3.1", 19, "The SHIELD GENERATOR structure consists of 1 ft. x 1 ft. (~30 cm x ~30 cm) square "
                    "truss. The truss structure is 13 ft. 1½ in. (~400 cm) wide, 14 ft. ¾ in. (~429 cm) deep, and "
                    "9 ft. 2¼ in. (~280 cm) tall. Each of the four vertical truss legs sits on a base. The baseplate "
                    "extends 6 in. (~15 cm) from each square face and is ⅛ in. (~3 mm) thick.")
SEC_3_3_2 = section("3.3.2", 19, "Each SHIELD GENERATOR has one (1) GENERATOR SWITCH per ALLIANCE. A GENERATOR SWITCH "
                    "is a 7 ft. 6 in. (~229 cm) wide, 10 ft. 1½ in. deep (~309 cm), and 4 ft. 6 in. (~137 cm) tall "
                    "assembly that swings from the top of the SHIELD GENERATOR. Each GENERATOR SWITCH has a HANDLE. "
                    "The HANDLE is a structure that consists of a RUNG and the supporting structure below the "
                    "horizontal beam of the GENERATOR SWITCH. A RUNG is a 1¼ in. schedule 40 aluminum pipe (1.66 in. "
                    "(~4 cm) outer diameter) with two (2) exposed 4 ft. 7⅝ in. (~141 cm) long sections. ... At the "
                    "start of the MATCH, the top of the RUNG is parallel to and 5 ft 3 in. (~160 cm) above the floor "
                    "protection carpet. ... The GENERATOR SWITCH is LEVEL if the RUNG is within 8 degrees of "
                    "horizontal. Hard stops prevent the GENERATOR SWITCH from rotating more than 14.5 degrees in "
                    "either direction. The rotating portion of the GENERATOR SWITCH has a weight of approximately "
                    "93 lbs. (~42 kg) and a center of mass approximately 2 ft. 2 in. (~66 cm) below the center of "
                    "the shaft from which it is suspended.")
SEC_3_3_3 = section("3.3.3", 21, "BOUNDARIES are 3 in. (~8 cm) wide, 1 in. (~3 cm) tall steel barriers that divide "
                    "the area inside the SHIELD GENERATOR into four (4) equal sized rectangles that are 5 ft. 3¾ in. "
                    "(~162 cm) wide by 5 ft. 10⅞ in. (~180 cm) deep. BOUNDARIES are secured to the carpet using hook "
                    "fastener which increases the height to approximately 1¹⁄₁₆ in. (~3 cm). ... A layer of ⅛ in. "
                    "(~3 mm) thick hardboard is installed on top of the FIELD carpet and covered with another layer "
                    "of carpet to protect venue flooring. This flooring protection adds approximately ⅜ in. (~10 mm) "
                    "of height to the this area.")
SEC_3_4_1 = section("3.4.1", 22, "The ALLIANCE WALL is the structure that separates ROBOTS from DRIVERS, COACHES, "
                    "and HUMAN PLAYERS. It consists of three (3) PLAYER STATIONS, the LOADING BAY, and the POWER PORT.")
SEC_3_4_1_1 = section("3.4.1.1", 23, "Each PLAYER STATION is made from a 3 ft. (~91 cm) tall diamond plate base "
                      "topped with a 3 ft. 6 in. (~107 cm) tall transparent plastic sheet and a top rail. ... The "
                      "shelf is 5 ft. 9 in. (~175 cm) wide and 1 ft. ¼ in. (~31 cm) deep.")
SEC_3_4_1_2 = section("3.4.1.2", 24, "The LOADING BAY is a 6 ft. 6 in. (~198 cm) tall by 5 ft. (~152 cm) wide "
                      "structure located between PLAYER STATIONS 2 and 3. ... There are two (2) low Chutes and three "
                      "(3) high Chutes. Low Chute openings are 3 in. (~8 cm) above the carpet, and high Chute openings "
                      "are 2 ft. (~61 cm) above the carpet. ... The LOADING BAY also includes two (2) racks for POWER "
                      "CELL storage. Each rack contains openings for seven (7) POWER CELLS.")
SEC_3_4_1_3 = section("3.4.1.3", 25, "There are two (2) POWER PORTS on the FIELD. The Red POWER PORT is part of the "
                      "Blue ALLIANCE WALL and the Blue POWER PORT is part of the Red ALLIANCE WALL. Each POWER PORT "
                      "is a 10 ft. 2¼ in. (~310 cm) tall by 4 ft. (~122 cm) wide (excluding backboards) structure and "
                      "is located between PLAYER STATIONS 1 and 2. ... The BOTTOM PORT is a 10 in. (~25 cm) tall, "
                      "2 ft. 10 in. (~86 cm) wide rectangle. The bottom edge is 1 ft. 6 in. (~46 cm) above the carpet. "
                      "... The OUTER PORT is a regular hexagon that measures 2 ft. 6 in. (~76 cm) in height. The "
                      "center of the OUTER PORT is 8 ft. 2¼ in. (~249 cm) above the carpet. ... The INNER PORT is a "
                      "1 ft. 1 in. (~33 cm) diameter circle concentric with and 2 ft. 5¼ in. (~74 cm) behind (i.e. on "
                      "the ALLIANCE STATION side of) the OUTER PORT. The center is 8 ft. 2¼ in. (~249 cm) above the "
                      "carpet. ... Backboards are 6 ft. (~183 cm) wide and extend 3 ft. 8 in. (~112 cm) above the "
                      "PLAYER STATIONS.")
SEC_3_5 = section("3.5", 29, "Each TRENCH is a 3 ft. ½ in. (~93 cm) tall, 4 ft. 8 in. (~142 cm) wide, and 3 ft. "
                  "5½ in. (~105 cm) deep structure that forms a 4 ft. 4 in. (~132 cm) wide, 2 ft. 4 in. (~71 cm) "
                  "tall, and 2 ft. 6 in. (~76 cm) deep tunnel.")
SEC_3_5_1 = section("3.5.1", 30, "The CONTROL PANEL is a 2 in. (~5 cm) tall, 2 ft. 8 in. (~81 cm) diameter disk ... "
                    "The bottom edge of the CONTROL PANEL is located 2 ft. 6¼ in. (~77 cm) above the carpet. ... "
                    "The CONTROL PANEL is divided into 8 equal size wedges. ... ROTATION CONTROL: Rotate "
                    "CONTROL PANEL at least three (3) (but no more than five (5)) complete revolutions in the same "
                    "direction. ... POSITION CONTROL: Rotate CONTROL PANEL so a specified color aligns with the "
                    "sensor for at least five (5) seconds.")
SEC_3_6 = section("3.6", 33, "A POWER CELL is a yellow 7 in. (~18 cm) diameter Medium Bounce Dino-Skin foam ball. "
                  "The FIRST logo is printed on each ball in black ink. The ball is made by Flaghouse "
                  "(PN 1892 YEL) and sold by AndyMark (PN AM-4200).")
SEC_3_7 = section("3.7", 33, "On the POWER PORT, they target the location of the INNER and OUTER PORTS and trace the "
                  "bottom perimeter of the OUTER PORT. The target has an overall height of 1 ft. 5 in. (~43 cm), and "
                  "a width of 3 ft. 3¼ in. (~100 cm). The bottom of the target is 6 ft. 9¼ in. (~206 cm) above the "
                  "carpet. ... The LOADING BAY target is a 7 in. (~18 cm) wide by 11 in. (~28 cm) tall rectangle. The "
                  "target is centered on the width of the LOADING BAY and located 11 in. (~28 cm) above the carpet.")
SEC_4 = section("4", 37, "During INFINITE RECHARGE, two (2) ALLIANCES (an ALLIANCE is a cooperative of up to four "
                "(4) FIRST Robotics Competition teams) play MATCHES, set up and executed per the details described "
                "below.")
SEC_4_1_1 = section("4.1.1", 37, "Forty-eight (48) POWER CELLS are staged as follows: A. five (5) POWER CELLS in "
                    "each of the two (2) TRENCH RUNS ... B. five (5) POWER CELLS placed on the BOUNDARIES "
                    "inside each ALLIANCE’S RENDEZVOUS POINT as shown in Figure 4-2. C. five (5) POWER CELLS on the "
                    "racks in each ALLIANCE STATION’S LOADING BAY, D. each of the three (3) teams may preload up to "
                    "three (3) POWER CELLS in their ROBOT, such that they are fully and solely supported by that "
                    "ROBOT, and E. remaining POWER CELLS (zero (0) to nine (9) per ALLIANCE, depending on decisions "
                    "made in D) in the holes on the BOUNDARIES in the corresponding ALLIANCE’S RENDEZVOUS POINT as "
                    "shown in Figure 4-2.")
SEC_4_1_2 = section("4.1.2", 38, "Each TEAM stages their ROBOT such that at least part of its BUMPERS are "
                    "intersecting the infinite vertical volume created by the corresponding ALLIANCE’S INITIATION LINE.")
SEC_4_1_3 = section("4.1.3", 38, "DRIVERS, COACHES, and HUMAN PLAYERS stage behind the STARTING LINE inside their "
                    "ALLIANCE STATION. TECHNICIANS stage in the event-designated area near the FIELD.")
SEC_4_2 = section("4.2", 38, "The first phase of each MATCH is called Autonomous (AUTO) and consists of the first "
                  "fifteen (0:15) seconds. During AUTO, ROBOTS operate without any DRIVE TEAM control or input.")
SEC_4_3 = section("4.3", 39, "The second phase of each MATCH is called the Teleoperated Period (TELEOP) and consists "
                  "of the remaining two minutes and fifteen seconds (2:15). ... The final thirty (0:30) seconds of "
                  "TELEOP is the ENDGAME, during which ROBOTS attempt to ENERGIZE the SHIELD GENERATOR.")
SEC_4_4_1 = section("4.4.1", 39, "To be considered scored, the POWER CELL must pass through the BOTTOM, OUTER, or "
                    "INNER PORTS and exit through the respective scoring sensors during the MATCH or within five (5) "
                    "seconds after the MATCH ... The final assessment of POWER CELLS scored in POWER PORTS is made "
                    "five (5) seconds after the ARENA timer displays zero (0) following AUTO and TELEOP, respectively. "
                    "POWER CELLS scored during the five (5) seconds after the ARENA timer displays zero (0) following "
                    "AUTO earn AUTO points and, if STAGE 1 has been ACTIVATED, count towards STAGE 2 CAPACITY.")
SEC_4_4_2 = section("4.4.2", 39, "The SHIELD GENERATOR has three (3) stages that need to be charged to CAPACITY and "
                    "ACTIVATED consecutively. CAPACITY is the number of POWER CELLS, defined in Table 4-1, that must "
                    "be scored to charge each stage. Each POWER CELL, regardless of the POWER PORT opening in which it "
                    "scores, counts equally toward CAPACITY. ... POWER CELLS scored after a stage is at CAPACITY "
                    "generate MATCH points but do not contribute to the next stage’s CAPACITY. POWER CELLS scored "
                    "after Stage 3 is ACTIVATED continue to generate MATCH points.")
SEC_4_4_3 = section("4.4.3", 40, "CONTROL PANEL requirements (i.e. ROTATION CONTROL AND POSITION CONTROL) are not "
                    "evaluated until the respective stage is at CAPACITY. A stage may be ACTIVATED once it reaches "
                    "CAPACITY, and a stage must be ACTIVATED before the next stage can begin charging. Once all three "
                    "(3) stages are ACTIVATED, the SHIELD GENERATOR is ENERGIZED")
SEC_4_4_4 = section("4.4.4", 40, "A ROBOT is considered PARKED if, five (5) seconds after the ARENA timer displays "
                    "zero (0) following TELEOP, it is fully supported (either directly or transitively) by the SHIELD "
                    "GENERATOR and not in contact with any carpet outside its ALLIANCE’S RENDEZVOUS POINT, but without "
                    "having met the criteria for HANGING. A ROBOT is considered HANGING if, five (5) seconds after "
                    "the ARENA timer displays zero (0) following TELEOP, it is fully supported (either directly or "
                    "transitively) by its GENERATOR SWITCH. A GENERATOR SWITCH is considered LEVEL if, five (5) "
                    "seconds after the ARENA timer displays zero (0) following TELEOP, both following criteria are "
                    "met: A. it is in the LEVEL range, and B. all ALLIANCE ROBOTS contacting the GENERATOR SWITCH "
                    "are HANGING. ... The SHIELD GENERATOR is considered to be OPERATIONAL when the ALLIANCE’S "
                    "ENDGAME SCORE is ≥ 65 points.")
SEC_4_5 = section("4.5", 42, "Upon a rule violation, one or more of the penalties listed in Table 4-3 will be "
                  "assessed. Some rule violations escalate if the REFEREE determines an action was “repeated.” While "
                  "there’s no official FIRST Robotics Competition definition of repeated, it’s meant to apply to rule "
                  "violations that occur more than once within a MATCH. The official FIRST Robotics Competition "
                  "definition of momentary is fewer than three (3) seconds.")
SEC_4_6 = section("4.6", 43, "A DRIVE TEAM is a set of up to five (5) people from the same FIRST Robotics "
                  "Competition team responsible for team performance for a specific MATCH. There are four (4) "
                  "specific roles on a DRIVE TEAM ... Only one (1) of five (5) DRIVE TEAM members is permitted to be "
                  "an adult mentor.")
SEC_9_1 = section("9.1", 67, "ROBOTS are made up of COMPONENTS and MECHANISMS. ... A COTS item must be a standard "
                  "(i.e. not custom order) part commonly available from a VENDOR for all teams for purchase.")
SEC_9_7 = section("9.7", 87, "In order to maintain safety, the rules in this section apply at all times while at the "
                  "event, not just while the ROBOT is on the FIELD for MATCHES.")
SEC_9_9 = section("9.9", 98, "In order to maintain safety, the rules in this section apply at all times while at the "
                  "event, not just while the ROBOT is on the FIELD for MATCHES.")
SEC_11_2_1 = section("11.2.1", 108, "YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically "
                     "converted to a RED CARD. A team is issued a RED CARD for any subsequent incident in which they "
                     "receive an additional YELLOW CARD, including earning a second YELLOW CARD during a single "
                     "MATCH. ... During the Playoff MATCHES, a team receives a YELLOW or RED CARD for their entire "
                     "ALLIANCE. If two (2) YELLOW CARDS are accrued by an ALLIANCE, the entire ALLIANCE is issued a "
                     "RED CARD. A RED CARD results in DISQUALIFICATION and the ALLIANCE loses the MATCH.")
T_3_6 = table_source("Table 3-6", "Table 3-6")
T_4_1 = table_source("Table 4-1", "Table 4-1")
T_4_1_BOX = section("Table 4-1 (box)", 40, "As the season progresses, the CAPACITY required for each Stage of the "
                    "SHIELD GENERATOR may increase. While Stage CAPACITY will not change between weeks of Regional "
                    "or District Competition play, the Stage CAPACITY may be changed for District Championship and/or "
                    "FIRST Championship play.", SourceKind.NOTE)
T_4_2 = table_source("Table 4-2", "Table 4-2")
T_4_3 = table_source("Table 4-3", "Table 4-3")
T_4_5 = table_source("Table 4-5", "Table 4-5")
T_9_1 = table_source("Table 9-1", "Table 9-1")
T_9_2 = table_source("Table 9-2", "Table 9-2")
T_9_3 = table_source("Table 9-3", "Table 9-3")
T_9_4 = table_source("Table 9-4", "Table 9-4")

# =====================================================================================================================
# Pass 4. Clock, event kinds, and penalties
# =====================================================================================================================
# READING: Game.continuous_over=Duration(10): 2020 defines momentary (<3 s) and repeated (>1 in a match), but
# never defines CONTINUOUS. game_model requires a Duration for continuous_over; no 2020 rule uses Trigger.CONTINUOUS.
GAME = Game(id="game", label="MATCH", sources=(SEC_4, SEC_4_2, SEC_4_3, SEC_4_5, gloss("MATCH")),
            alliances=C(2), robots_per_alliance=C(3), teams_per_alliance=C(4),
            match_end=I(150), momentary_under=D(3), continuous_over=D(10),
            evidence_cutoff=NS, year=2020, name="INFINITE RECHARGE")

AUTO = Period(id="period.auto", label="AUTO", sources=(SEC_4_2, T_3_6, gloss("AUTO")),
              kind=PeriodKind.PHASE, start=I(0), end=I(15), control=Control.AUTONOMOUS)
TELEOP = Period(id="period.teleop", label="TELEOP", sources=(SEC_4_3, T_3_6, gloss("TELEOP")),
                kind=PeriodKind.PHASE, start=I(15), end=I(150), control=Control.DRIVER_OPERATED)
ENDGAME = Period(id="period.endgame", label="ENDGAME", sources=(SEC_4_3, T_3_6, gloss("ENDGAME")),
                 kind=PeriodKind.WINDOW, start=I(120), end=I(150), control=NA)
AUTO_GRACE = Period(id="period.auto-grace", label="5 s after AUTO", sources=(SEC_4_4_1,),
                    kind=PeriodKind.WINDOW, start=I(15), end=I(20), control=NA)
POST_MATCH = Period(id="period.post-match-5s", label="5 s after TELEOP", sources=(SEC_4_4_1, SEC_4_4_4),
                    kind=PeriodKind.WINDOW, start=I(150), end=I(155), control=NA)
PLAY = (AUTO, TELEOP)

EV_OTHER = EventKind(id="event.other", label="Regional or District Competition play", sources=(T_4_1_BOX,),
                     level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
EV_DIST = EventKind(id="event.district-championship", label="District Championship play", sources=(T_4_1_BOX,),
                    level=EventLevel.DISTRICT_CHAMPIONSHIP)
EV_CHAMP = EventKind(id="event.championship", label="FIRST Championship play", sources=(T_4_1_BOX,),
                     level=EventLevel.FIRST_CHAMPIONSHIP)

PEN_FOUL = Penalty(id="pen.foul", label="FOUL", sources=(T_4_3, gloss("FOUL")),
                   term="FOUL", points_to_opponent=P(3), effect=PenaltyEffect.POINTS_TO_OPPONENT)
PEN_TECH = Penalty(id="pen.tech-foul", label="TECH FOUL", sources=(T_4_3, gloss("TECH FOUL")),
                   term="TECH FOUL", points_to_opponent=P(15), effect=PenaltyEffect.POINTS_TO_OPPONENT)
PEN_YELLOW = Penalty(id="pen.yellow-card", label="YELLOW CARD", sources=(T_4_3, gloss("YELLOW CARD")),
                     term="YELLOW CARD", points_to_opponent=P(0), effect=PenaltyEffect.WARNING)
PEN_RED = Penalty(id="pen.red-card", label="RED CARD", sources=(T_4_3, gloss("RED CARD")),
                  term="RED CARD", points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED)
PEN_DISABLED = Penalty(id="pen.disabled", label="DISABLED", sources=(T_4_3, gloss("DISABLED")),
                       term="DISABLED", points_to_opponent=P(0), effect=PenaltyEffect.DISABLED)
PEN_DQ = Penalty(id="pen.disqualified", label="DISQUALIFIED", sources=(T_4_3, gloss("DISQUALIFIED")),
                 term="DISQUALIFIED", points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED)
PEN_WARN = Penalty(id="pen.verbal-warning", label="verbal warning", sources=(SRC["H15"],),
                   term=NS, points_to_opponent=P(0), effect=PenaltyEffect.WARNING)
PEN_HELD = Penalty(id="pen.match-held", label="MATCH will not start until corrected", sources=(SRC["G1"], SRC["H2"]),
                   term=NS, points_to_opponent=P(0), effect=PenaltyEffect.MATCH_HELD)
PEN_BARRED = Penalty(id="pen.not-allowed", label="not allowed to participate", sources=(SRC["S1"],),
                     term=NS, points_to_opponent=P(0), effect=PenaltyEffect.BARRED)

ADD_TEAM = AddsUp(id="addsup.qual-two-yellow", label="second YELLOW CARD to a team in Qualification",
                  sources=(SEC_11_2_1, T_4_3), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED,
                  per=Per.EACH_TEAM, levels=QUAL)
ADD_ALLIANCE = AddsUp(id="addsup.playoff-two-yellow", label="two YELLOW CARDS to an ALLIANCE in Playoffs",
                      sources=(SEC_11_2_1,), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED,
                      per=Per.EACH_ALLIANCE, levels=PLAYOFF)

S("st.4-1", "4", "two (2) ALLIANCES (an ALLIANCE is a cooperative of up to four (4) FIRST Robotics Competition teams) play MATCHES",
  "IS", GAME, "play", measure="COUNT", number=num("2", "2", "items"), rows=[GAME])
S("st.4.2-1", "4.2", "The first phase of each MATCH is called Autonomous (AUTO) and consists of the first fifteen (0:15) seconds.",
  "IS", AUTO, "consists of", measure="DURATION", number=num("15", "15", "s"), rows=[AUTO, GAME])
S("st.4.3-1", "4.3", "The second phase of each MATCH is called the Teleoperated Period (TELEOP) and consists of the remaining two minutes and fifteen seconds (2:15).",
  "IS", TELEOP, "consists of", measure="DURATION", number=num("135", "135", "s"), rows=[TELEOP, GAME])
S("st.4.3-2", "4.3", "The final thirty (0:30) seconds of TELEOP is the ENDGAME",
  "IS", ENDGAME, "is", measure="DURATION", number=num("30", "30", "s"), rows=[ENDGAME])
S("st.4.5-1", "4.5", "The official FIRST Robotics Competition definition of momentary is fewer than three (3) seconds.",
  "IS", GAME, "momentary", measure="DURATION", number=num(None, "3", "s", "BREAKS"), rows=[GAME])
S("st.4.5-2", "4.5", "it’s meant to apply to rule violations that occur more than once within a MATCH.",
  "IS", "Trigger.REPEATED", "repeated", rows=["Trigger.REPEATED"])
S("st.11.2.1-1", "11.2.1", "a second YELLOW CARD is automatically converted to a RED CARD.",
  "IS", ADD_TEAM, "converts", object=[PEN_YELLOW, PEN_RED], rows=[ADD_TEAM])
S("st.11.2.1-2", "11.2.1", "If two (2) YELLOW CARDS are accrued by an ALLIANCE, the entire ALLIANCE is issued a RED CARD.",
  "IS", ADD_ALLIANCE, "converts", object=[PEN_YELLOW, PEN_RED], conditions=[("MATCH_LEVEL", "During the Playoff MATCHES")], rows=[ADD_ALLIANCE])
for _pn, _row in (("FOUL", PEN_FOUL), ("TECH FOUL", PEN_TECH), ("YELLOW CARD", PEN_YELLOW),
                  ("RED CARD", PEN_RED), ("DISABLED", PEN_DISABLED), ("DISQUALIFIED", PEN_DQ)):
    _tr = next(r for r in table_rows("Table 4-3")[1:] if r["values"][0] == _pn)
    S(f"st.table-4-3-{_pn.lower().replace(' ', '-')}", "Table 4-3", _tr["quote"], "IS", _row, "is", rows=[_row])
S("st.table-4-1-box-1", "Table 4-1 (box)", T_4_1_BOX.quote, "IS", EV_OTHER, "event levels",
  rows=[EV_OTHER, EV_DIST, EV_CHAMP])

# =====================================================================================================================
# Pass 5. Named things, zones, pieces, holders, dimensions, supplies, routes, NotStated
# =====================================================================================================================
SH = Belonging.SHARED
EA = Belonging.EACH_ALLIANCE
ET = Belonging.EACH_TEAM
ER = Belonging.EACH_ROBOT

T_FIELD = thing("thing.field", "FIELD", (SEC_3_1, gloss("FIELD"), FE_5), ThingKind.FIELD, SH, term="FIELD")
T_CARPET = thing("thing.carpet", "carpet", (SEC_3_1,), ThingKind.FIXED_STRUCTURE, SH, part_of=(T_FIELD,))
T_GUARDRAIL = thing("thing.guardrail", "guardrail", (SEC_3_1, FE_02), ThingKind.FIXED_STRUCTURE, SH, copies=C(2), part_of=(T_FIELD,))
T_GATE = thing("thing.gate", "gate", (SEC_3_1, FE_02), ThingKind.MOVING_STRUCTURE, SH, copies=C(4), part_of=(T_GUARDRAIL,))
T_ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", (SEC_3_4_1, gloss("ALLIANCE WALL"), FE_03),
                        ThingKind.FIXED_STRUCTURE, EA, part_of=(T_FIELD,), term="ALLIANCE WALL")
T_PLAYER_STATION = thing("thing.player-station", "PLAYER STATION", (SEC_3_4_1_1, gloss("PLAYER STATION")),
                         ThingKind.FIXED_STRUCTURE, ET, part_of=(T_ALLIANCE_WALL,), term="PLAYER STATION")
T_PS_WINDOW = thing("thing.player-station-window", "PLAYER STATION plastic window", (SEC_3_4_1_1, SRC["H15"]),
                    ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PLAYER_STATION,))
T_PS_SHELF = thing("thing.player-station-shelf", "PLAYER STATION shelf", (SEC_3_4_1_1,),
                   ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PLAYER_STATION,))
T_HOOK_LOOP = thing("thing.player-station-hook-loop", "PLAYER STATION hook-and-loop tape", (SEC_3_4_1_1, SRC["G26"]),
                    ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PS_SHELF,))
T_ETHERNET = thing("thing.player-station-ethernet", "Ethernet cable", (SEC_3_4_1_1, SRC["G26"], SRC["R90"]),
                   ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PLAYER_STATION,))
T_OUTLET = thing("thing.player-station-outlet", "120VAC power outlet", (SEC_3_4_1_1, SRC["G26"]),
                 ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PLAYER_STATION,))
T_ESTOP = thing("thing.e-stop", "E-Stop button", (SEC_3_4_1_1, SRC["G5"]),
                ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PLAYER_STATION,))

# READING: §3.4.1.3 p. 26: "The Red POWER PORT is part of the Blue ALLIANCE WALL and the Blue POWER PORT is part
# of the Red ALLIANCE WALL." Belonging is EACH_ALLIANCE (the alliance that scores into it).
T_POWER_PORT = thing("thing.power-port", "POWER PORT", (SEC_3_4_1_3, gloss("POWER PORT")),
                     ThingKind.FIXED_STRUCTURE, EA, part_of=(T_FIELD,), term="POWER PORT")
T_BOTTOM_PORT = thing("thing.bottom-port", "BOTTOM PORT", (SEC_3_4_1_3, gloss("BOTTOM PORT")),
                      ThingKind.FIXED_STRUCTURE, EA, part_of=(T_POWER_PORT,), term="BOTTOM PORT")
T_OUTER_PORT = thing("thing.outer-port", "OUTER PORT", (SEC_3_4_1_3, gloss("OUTER PORT")),
                     ThingKind.FIXED_STRUCTURE, EA, part_of=(T_POWER_PORT,), term="OUTER PORT")
T_INNER_PORT = thing("thing.inner-port", "INNER PORT", (SEC_3_4_1_3, gloss("INNER PORT")),
                     ThingKind.FIXED_STRUCTURE, EA, part_of=(T_POWER_PORT,), term="INNER PORT")
T_BACKBOARD = thing("thing.backboard", "POWER PORT backboard", (SEC_3_4_1_3,),
                    ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_POWER_PORT,))
T_CORRAL = thing("thing.corral", "CORRAL", (SEC_3_4_1_3, gloss("CORRAL")),
                 ThingKind.FIXED_STRUCTURE, EA, part_of=(T_POWER_PORT,), term="CORRAL")
T_PP_VISION = thing("thing.power-port-vision-target", "POWER PORT vision target", (SEC_3_7,),
                    ThingKind.SENSING_TARGET, EA, part_of=(T_POWER_PORT,))

T_LOADING_BAY = thing("thing.loading-bay", "LOADING BAY", (SEC_3_4_1_2, gloss("LOADING BAY")),
                      ThingKind.FIXED_STRUCTURE, EA, part_of=(T_ALLIANCE_WALL,), term="LOADING BAY")
T_CHUTE_LOW = thing("thing.chute-low", "low Chute", (SEC_3_4_1_2,), ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_LOADING_BAY,))
T_CHUTE_HIGH = thing("thing.chute-high", "high Chute", (SEC_3_4_1_2,), ThingKind.FIXED_STRUCTURE, EA, copies=C(3), part_of=(T_LOADING_BAY,))
T_CHUTES = thing("thing.chutes", "LOADING BAY Chutes", (SEC_3_4_1_2,), ThingKind.GROUPING, EA, NA, members=(T_CHUTE_LOW, T_CHUTE_HIGH))
T_LB_RACK = thing("thing.loading-bay-rack", "LOADING BAY rack", (SEC_3_4_1_2, SRC["H10"]),
                  ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_LOADING_BAY,))
T_LB_VISION = thing("thing.loading-bay-vision-target", "LOADING BAY vision target", (SEC_3_7,),
                    ThingKind.SENSING_TARGET, EA, part_of=(T_LOADING_BAY,))

T_SG = thing("thing.shield-generator", "SHIELD GENERATOR", (SEC_3_3, gloss("SHIELD GENERATOR"), FE_4),
             ThingKind.FIXED_STRUCTURE, SH, part_of=(T_FIELD,), term="SHIELD GENERATOR")
T_SG_TRUSS = thing("thing.shield-generator-structure", "SHIELD GENERATOR truss structure", (SEC_3_3_1,),
                   ThingKind.FIXED_STRUCTURE, SH, part_of=(T_SG,))
T_FLOOR_PROT = thing("thing.floor-protection", "floor protection", (SEC_3_3_3,),
                     ThingKind.FIXED_STRUCTURE, SH, part_of=(T_SG,))
T_BOUND_BLACK = thing("thing.boundary-black", "black BOUNDARY divider", (SEC_3_3_3,),
                      ThingKind.FIXED_STRUCTURE, SH, copies=C(2), part_of=(T_SG,))
T_BOUND_ALLIANCE = thing("thing.boundaries", "BOUNDARIES", (SEC_3_3_3, gloss("BOUNDARIES")),
                         ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_SG,), term="BOUNDARIES")
T_GEN_SWITCH = thing("thing.generator-switch", "GENERATOR SWITCH", (SEC_3_3_2, gloss("GENERATOR SWITCH")),
                     ThingKind.MOVING_STRUCTURE, EA, part_of=(T_SG,), term="GENERATOR SWITCH")
T_HANDLE = thing("thing.handle", "HANDLE", (SEC_3_3_2, gloss("HANDLE")),
                 ThingKind.MOVING_STRUCTURE, EA, part_of=(T_GEN_SWITCH,), term="HANDLE")
T_RUNG = thing("thing.rung", "RUNG", (SEC_3_3_2, gloss("RUNG")),
               ThingKind.MOVING_STRUCTURE, EA, part_of=(T_HANDLE,), term="RUNG")

T_TRENCH = thing("thing.trench", "TRENCH", (SEC_3_5, gloss("TRENCH")),
                 ThingKind.FIXED_STRUCTURE, EA, part_of=(T_FIELD,), term="TRENCH")
T_TRENCH_BASE = thing("thing.trench-baseplate", "TRENCH baseplate", (SEC_3_5,),
                      ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_TRENCH,))
T_CONTROL_PANEL = thing("thing.control-panel", "CONTROL PANEL", (SEC_3_5_1, gloss("CONTROL PANEL")),
                        ThingKind.MOVING_STRUCTURE, EA, part_of=(T_TRENCH,), term="CONTROL PANEL")

# Robot, parts & roles
T_ROBOT = thing("thing.robot", "ROBOT", (gloss("ROBOT"),), ThingKind.ROBOT, ER, term="ROBOT")
T_PERIMETER = thing("thing.frame-perimeter", "FRAME PERIMETER", (SRC["R1"], gloss("FRAME PERIMETER")),
                    ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), roles=(PartRole.PERIMETER,), term="FRAME PERIMETER")
T_BUMPERS = thing("thing.bumpers", "BUMPERS", (SRC["R17"], SRC["R18"], gloss("BUMPERS")),
                  ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), roles=(PartRole.BUMPERS,), term="BUMPERS")
T_ROBOT_NO_BUMPERS = thing("thing.robot-excl-bumpers", "ROBOT (excluding BUMPERS)", (SRC["R1"], SRC["G24"]),
                           ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), leaves_out=(T_BUMPERS,))
T_COMPONENT = thing("thing.component", "COMPONENT", (SEC_9_1, gloss("COMPONENT")),
                    ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,), term="COMPONENT")
T_MECHANISM = thing("thing.mechanism", "MECHANISM", (SEC_9_1, gloss("MECHANISM")),
                    ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,), term="MECHANISM")
T_MAJOR_MECH = thing("thing.major-mechanism", "MAJOR MECHANISM", (SRC["I1"], gloss("MAJOR MECHANISM")),
                     ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,), term="MAJOR MECHANISM")
T_BATTERY = thing("thing.battery", "ROBOT battery", (SRC["R5"], SRC["R32"]),
                  ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), roles=(PartRole.BATTERY,))
T_BATT_CONN = thing("thing.battery-connector", "Anderson SB connector", (SRC["R5"], SRC["R40"]),
                    ThingKind.ROBOT_PART, ER, part_of=(T_BATTERY,), roles=(PartRole.BATTERY_CONNECTOR,))
T_LOC_TAG = thing("thing.location-tag", "location detection tag", (SRC["R5"], SRC["R63"]),
                  ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,), roles=(PartRole.LOCATION_TAG,))
T_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", (SRC["R89"], gloss("OPERATOR CONSOLE")),
                  ThingKind.TEAM_EQUIPMENT, ET, roles=(PartRole.OPERATOR_CONSOLE,), term="OPERATOR CONSOLE")

# People
T_COACH = thing("thing.coach", "COACH", (T_4_5, SEC_4_6, gloss("COACH")), ThingKind.PERSON, ET, NA, term="COACH")
T_DRIVER = thing("thing.driver", "DRIVER", (T_4_5, SEC_4_6, gloss("DRIVER")), ThingKind.PERSON, ET, NA, term="DRIVER")
T_HP = thing("thing.human-player", "HUMAN PLAYER", (T_4_5, SEC_4_6, gloss("HUMAN PLAYER")), ThingKind.PERSON, ET, NA, term="HUMAN PLAYER")
T_TECH = thing("thing.technician", "TECHNICIAN", (T_4_5, SEC_4_6, gloss("TECHNICIAN")), ThingKind.PERSON, ET, NA, term="TECHNICIAN")
T_DRIVERS_HPS = thing("thing.drivers-and-hps", "DRIVERS and HUMAN PLAYERS", (T_4_5, SEC_4_6, SRC["H4"], SRC["H6"]),
                      ThingKind.GROUPING, ET, NA, members=(T_DRIVER, T_HP))
T_DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", (SEC_4_6, T_4_5, gloss("DRIVE TEAM")),
                     ThingKind.GROUPING, EA, NA, members=(T_COACH, T_DRIVER, T_HP, T_TECH), term="DRIVE TEAM")
T_STATION_CREW = thing("thing.station-crew", "HUMAN PLAYERS, DRIVERS, and COACHES", (SEC_4_6, SRC["H2"], SRC["H5"]),
                       ThingKind.GROUPING, ET, NA, members=(T_COACH, T_DRIVER, T_HP))

# Holders (declared in Pass 5 before R27-R53 item tables)
T_PDP = thing("thing.pdp", "PDP", (SRC["R40"], gloss("PDP")), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), term="PDP")
T_BREAKER_CH = thing("thing.pdp-breaker", "PDP circuit breaker", (SRC["R50"], SRC["R52"]),
                     ThingKind.ROBOT_PART, ER, NA, part_of=(T_PDP,))
T_MOTOR_CTRL = thing("thing.motor-controller", "Motor Controller", (SRC["R29"], SRC["R30"]),
                     ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
T_RELAY_MOD = thing("thing.relay-module", "Relay Module", (SRC["R29"], SRC["R30"]),
                    ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
T_PCM = thing("thing.pcm", "PCM", (SRC["R29"], SRC["R30"], gloss("PCM")),
              ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,), term="PCM")
T_PCM_CH = thing("thing.pcm-channel", "PCM solenoid channel", (SRC["R30"], T_9_2),
                 ThingKind.ROBOT_PART, ER, NA, part_of=(T_PCM,))
T_VRM = thing("thing.vrm", "VRM", (SRC["R47"], gloss("VRM")),
              ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,), term="VRM")
T_VRM_RADIO_OUT = thing("thing.vrm-12v-2a", "VRM 12V 2A output", (SRC["R47"],),
                        ThingKind.ROBOT_PART, ER, NA, part_of=(T_VRM,))
T_ROBORIO = thing("thing.roborio", "roboRIO", (SRC["R57"],),
                  ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_PDP_ROBORIO_OUT = thing("thing.pdp-roborio-terminals", "PDP roboRIO supply terminals", (SRC["R46"],),
                          ThingKind.ROBOT_PART, ER, part_of=(T_PDP,))
T_PDP_VRM_OUT = thing("thing.pdp-vrm-pcm-terminals", "PDP VRM/PCM supply terminals", (SRC["R48"],),
                      ThingKind.ROBOT_PART, ER, part_of=(T_PDP,))
T_POWER_REG_HOLDER = thing("thing.power-regulating-device", "power regulating device", (SRC["R29"], SRC["R30"]),
                           ThingKind.GROUPING, ER, NA, members=(T_MOTOR_CTRL, T_RELAY_MOD, T_PCM))
T_ARENA_ELEMENTS = thing("thing.arena-elements", "ARENA elements", (SRC["G26"], SRC["H16"], gloss("ARENA")),
                         ThingKind.GROUPING, SH, NA, members=(T_FIELD, T_GUARDRAIL, T_GATE, T_SG, T_TRENCH))

# Zones
Z_FIELD = zone("zone.field", "FIELD", (SEC_3_1, gloss("FIELD")), form=ZoneForm.VOLUME, belongs=SH, top=UNB, tape=NA, term="FIELD")
Z_OUTSIDE_FIELD = zone("zone.outside-field", "outside the FIELD", (SRC["S4"], SRC["G7"]), form=ZoneForm.VOLUME, belongs=SH, top=UNB)
Z_ALLIANCE_STATION = zone("zone.alliance-station", "ALLIANCE STATION", (SEC_3_2, gloss("ALLIANCE STATION")),
                          belongs=EA, top=UNB, tape=Tape.INCLUDED, term="ALLIANCE STATION")
Z_INIT_LINE = zone("zone.initiation-line", "INITIATION LINE", (SEC_3_2, gloss("INITIATION LINE"), FE_3),
                   form=ZoneForm.PLANE, belongs=EA, top=UNB, tape=Tape.INCLUDED, term="INITIATION LINE")
Z_START_LINE = zone("zone.starting-line", "STARTING LINE", (SEC_3_2, gloss("STARTING LINE"), FE_3),
                    form=ZoneForm.PLANE, belongs=EA, top=UNB, tape=Tape.INCLUDED, term="STARTING LINE")
Z_LOADING_ZONE = zone("zone.loading-zone", "LOADING ZONE", (SEC_3_2, gloss("LOADING ZONE"), FE_3),
                      belongs=EA, top=UNB, tape=Tape.INCLUDED, term="LOADING ZONE")
# READING: §3.2 p. 17: 2020 RENDEZVOUS POINT is bounded by the ALLIANCE colored BOUNDARIES and black BOUNDARY pair (no tape).
Z_RENDEZVOUS = zone("zone.rendezvous-point", "RENDEZVOUS POINT", (SEC_3_2, gloss("RENDEZVOUS POINT"), FE_3),
                    belongs=EA, top=UNB, tape=NA, part_of=(T_SG,), term="RENDEZVOUS POINT")
Z_CARPET_OUTSIDE_RP = zone("zone.carpet-outside-rp", "carpet outside own RENDEZVOUS POINT", (SEC_4_4_4,),
                           belongs=EA, top=L(0, "m"))
Z_SECTOR = zone("zone.sector", "SECTOR", (SEC_3_2, gloss("SECTOR"), FE_3),
                belongs=EA, top=UNB, tape=Tape.INCLUDED, term="SECTOR")
Z_TARGET_ZONE = zone("zone.target-zone", "TARGET ZONE", (SEC_3_2, gloss("TARGET ZONE"), FE_3),
                     belongs=EA, top=UNB, tape=Tape.INCLUDED, term="TARGET ZONE")
Z_TRENCH_RUN = zone("zone.trench-run", "TRENCH RUN", (SEC_3_2, gloss("TRENCH RUN"), FE_3),
                    belongs=EA, top=UNB, tape=Tape.INCLUDED, term="TRENCH RUN")
Z_TECH_AREA = zone("zone.technician-area", "TECHNICIAN designated area", (SEC_4_1_3, SRC["H2"], SRC["H5"]),
                   belongs=EA, top=UNB)
Z_BUMPER_ZONE = zone("zone.bumper-zone", "BUMPER ZONE", (SRC["R18"], gloss("BUMPER ZONE")),
                     belongs=ER, top=L(Fraction(15, 2)), term="BUMPER ZONE")
Z_FRAME_PROJ = zone("zone.frame-projection", "vertical projection of FRAME PERIMETER", (SRC["R2"], SRC["G24"], SRC["G25"]),
                    belongs=ER, top=UNB)
Z_BOTTOM_CHUTE_OPENING = zone("zone.bottom-port-chute", "BOTTOM PORT opening", (SEC_3_4_1_3, SRC["S4"]),
                              form=ZoneForm.VOLUME, belongs=EA, top=UNB, part_of=(T_BOTTOM_PORT,))
Z_LB_CHUTE_OPENING = zone("zone.loading-bay-chute", "LOADING BAY Chute", (SEC_3_4_1_2, SRC["S4"], SRC["S6"]),
                          form=ZoneForm.VOLUME, belongs=EA, top=UNB, part_of=(T_LOADING_BAY,))

# Piece
P_CELL = Piece(id="piece.power-cell", label="POWER CELL", sources=(SEC_3_6, gloss("POWER CELL")),
               term="POWER CELL", shape=Shape.BALL, firmness=Firmness.FLEXIBLE, belongs=SH)

# Key Dimensions (§3)
D_FIELD_W = dim("dim.field-width", "FIELD width", (SEC_3_1, gloss("FIELD")), T_FIELD, Measure.WIDTH,
                band(L(Fraction(1293, 4))))  # 26 ft 11 1/4 in = 323.25 in
D_FIELD_D = dim("dim.field-depth", "FIELD depth", (SEC_3_1, gloss("FIELD")), T_FIELD, Measure.DEPTH,
                band(L(Fraction(2517, 4))))  # 52 ft 5 1/4 in = 629.25 in
D_CELL_DIA = dim("dim.power-cell-diameter", "POWER CELL diameter", (SEC_3_6, gloss("POWER CELL")), P_CELL,
                 Measure.DIAMETER, band(L(7)))
D_GUARDRAIL_H = dim("dim.guardrail-height", "guardrail height", (SEC_3_1,), T_GUARDRAIL, Measure.HEIGHT, band(L(19)))
D_GATE_W = dim("dim.gate-width", "gate passthrough width", (SEC_3_1,), T_GATE, Measure.WIDTH, band(L(38)))
D_SG_W = dim("dim.sg-width", "SHIELD GENERATOR width", (SEC_3_3, gloss("SHIELD GENERATOR")), T_SG, Measure.WIDTH, band(L(Fraction(339, 2))))
D_SG_D = dim("dim.sg-depth", "SHIELD GENERATOR depth", (SEC_3_3, gloss("SHIELD GENERATOR")), T_SG, Measure.DEPTH, band(L(Fraction(723, 4))))
D_SG_H = dim("dim.sg-height", "SHIELD GENERATOR height", (SEC_3_3, gloss("SHIELD GENERATOR")), T_SG, Measure.HEIGHT, band(L(Fraction(229, 2))))
D_FLOOR_PROT_TH = dim("dim.floor-protection-height", "floor protection height", (SEC_3_3_3,), T_FLOOR_PROT, Measure.HEIGHT, band(L(Fraction(3, 8))))
D_SW_W = dim("dim.sw-width", "GENERATOR SWITCH width", (SEC_3_3_2, gloss("GENERATOR SWITCH")), T_GEN_SWITCH, Measure.WIDTH, band(L(90)))
D_SW_D = dim("dim.sw-depth", "GENERATOR SWITCH depth", (SEC_3_3_2, gloss("GENERATOR SWITCH")), T_GEN_SWITCH, Measure.DEPTH, band(L(Fraction(243, 2))))
D_SW_H = dim("dim.sw-height", "GENERATOR SWITCH height", (SEC_3_3_2, gloss("GENERATOR SWITCH")), T_GEN_SWITCH, Measure.HEIGHT, band(L(54)))
D_SW_LEVEL = dim("dim.sw-level-angle", "LEVEL tilt angle", (SEC_3_3_2, gloss("LEVEL")), T_GEN_SWITCH, Measure.ANGLE,
                 band(Angle(8, "deg"), Angle(-8, "deg"), Angle(8, "deg"), Exactness.STATED if hasattr(Exactness, "STATED") else Exactness.EXACT))
D_SW_STOP = dim("dim.sw-max-tilt", "GENERATOR SWITCH hard stop angle", (SEC_3_3_2,), T_GEN_SWITCH, Measure.ANGLE,
                band(Angle(Fraction(29, 2), "deg"), Angle(Fraction(-29, 2), "deg"), Angle(Fraction(29, 2), "deg")))
D_RUNG_OD = dim("dim.rung-od", "RUNG outer diameter", (SEC_3_3_2, gloss("RUNG")), T_RUNG, Measure.DIAMETER, band(L(Fraction(83, 50))))
D_RUNG_START_H = dim("dim.rung-start-height", "RUNG starting height", (SEC_3_3_2,), T_RUNG, Measure.TOP_ABOVE, band(L(63)), reference=T_FLOOR_PROT)
D_CP_DIA = dim("dim.cp-diameter", "CONTROL PANEL diameter", (SEC_3_5_1, gloss("CONTROL PANEL")), T_CONTROL_PANEL, Measure.DIAMETER, band(L(32)))
D_CP_H = dim("dim.cp-height", "CONTROL PANEL height", (SEC_3_5_1, gloss("CONTROL PANEL")), T_CONTROL_PANEL, Measure.HEIGHT, band(L(2)))
D_CP_BOT = dim("dim.cp-bottom", "CONTROL PANEL bottom above carpet", (SEC_3_5_1,), T_CONTROL_PANEL, Measure.BOTTOM_ABOVE, band(L(Fraction(121, 4))), reference=T_CARPET)
D_TRENCH_W = dim("dim.trench-width", "TRENCH width", (SEC_3_5, gloss("TRENCH")), T_TRENCH, Measure.WIDTH, band(L(56)))
D_TRENCH_D = dim("dim.trench-depth", "TRENCH depth", (SEC_3_5, gloss("TRENCH")), T_TRENCH, Measure.DEPTH, band(L(Fraction(83, 2))))
D_TRENCH_H = dim("dim.trench-height", "TRENCH height", (SEC_3_5, gloss("TRENCH")), T_TRENCH, Measure.HEIGHT, band(L(Fraction(73, 2))))
D_PP_W = dim("dim.pp-width", "POWER PORT width", (SEC_3_4_1_3, gloss("POWER PORT")), T_POWER_PORT, Measure.WIDTH, band(L(48)))
D_PP_H = dim("dim.pp-height", "POWER PORT height", (SEC_3_4_1_3, gloss("POWER PORT")), T_POWER_PORT, Measure.HEIGHT, band(L(Fraction(489, 4))))
D_BP_W = dim("dim.bp-width", "BOTTOM PORT width", (SEC_3_4_1_3, gloss("BOTTOM PORT")), T_BOTTOM_PORT, Measure.WIDTH, band(L(34)))
D_BP_H = dim("dim.bp-height", "BOTTOM PORT height", (SEC_3_4_1_3, gloss("BOTTOM PORT")), T_BOTTOM_PORT, Measure.HEIGHT, band(L(10)))
D_BP_BOT = dim("dim.bp-bottom", "BOTTOM PORT bottom above carpet", (SEC_3_4_1_3, gloss("BOTTOM PORT")), T_BOTTOM_PORT, Measure.BOTTOM_ABOVE, band(L(18)), reference=T_CARPET)
D_OP_H = dim("dim.op-height", "OUTER PORT height", (SEC_3_4_1_3, gloss("OUTER PORT")), T_OUTER_PORT, Measure.HEIGHT, band(L(30)))
D_IP_DIA = dim("dim.ip-diameter", "INNER PORT diameter", (SEC_3_4_1_3, gloss("INNER PORT")), T_INNER_PORT, Measure.DIAMETER, band(L(13)))
D_IP_DEPTH = dim("dim.ip-behind-op", "INNER PORT behind OUTER PORT", (SEC_3_4_1_3, gloss("INNER PORT")), T_INNER_PORT, Measure.DISTANCE, band(L(Fraction(117, 4))), reference=own(T_OUTER_PORT))
D_LB_W = dim("dim.lb-width", "LOADING BAY width", (SEC_3_4_1_2, gloss("LOADING BAY")), T_LOADING_BAY, Measure.WIDTH, band(L(60)))
D_LB_H = dim("dim.lb-height", "LOADING BAY height", (SEC_3_4_1_2, gloss("LOADING BAY")), T_LOADING_BAY, Measure.HEIGHT, band(L(78)))
D_RP_W = dim("dim.rp-width", "RENDEZVOUS POINT width", (SEC_3_2, gloss("RENDEZVOUS POINT")), Z_RENDEZVOUS, Measure.WIDTH, band(L(Fraction(267, 4))))  # 5 ft 6 3/4 in = 66.75 in
D_RP_D = dim("dim.rp-depth", "RENDEZVOUS POINT depth", (SEC_3_2, gloss("RENDEZVOUS POINT")), Z_RENDEZVOUS, Measure.DEPTH, band(L(Fraction(603, 4))))
D_SEC_W = dim("dim.sector-width", "SECTOR width", (SEC_3_2, gloss("SECTOR")), Z_SECTOR, Measure.WIDTH, band(L(Fraction(1293, 4))))
D_SEC_D = dim("dim.sector-depth", "SECTOR depth", (SEC_3_2, gloss("SECTOR")), Z_SECTOR, Measure.DEPTH, band(L(122)))
D_TR_W = dim("dim.trench-run-width", "TRENCH RUN width", (SEC_3_2, gloss("TRENCH RUN")), Z_TRENCH_RUN, Measure.WIDTH, band(L(Fraction(111, 2))))
D_TR_D = dim("dim.trench-run-depth", "TRENCH RUN depth", (SEC_3_2, gloss("TRENCH RUN")), Z_TRENCH_RUN, Measure.DEPTH, band(L(216)))
D_TZ_W = dim("dim.tz-width", "TARGET ZONE width", (SEC_3_2, gloss("TARGET ZONE")), Z_TARGET_ZONE, Measure.WIDTH, band(L(48)))
D_TZ_D = dim("dim.tz-depth", "TARGET ZONE depth", (SEC_3_2, gloss("TARGET ZONE")), Z_TARGET_ZONE, Measure.DEPTH, band(L(30)))
D_LZ_W = dim("dim.lz-width", "LOADING ZONE width", (SEC_3_2, gloss("LOADING ZONE")), Z_LOADING_ZONE, Measure.WIDTH, band(L(60)))
D_LZ_D = dim("dim.lz-depth", "LOADING ZONE depth", (SEC_3_2, gloss("LOADING ZONE")), Z_LOADING_ZONE, Measure.DEPTH, band(L(30)))
D_RACK_CAP = dim("dim.lb-rack-capacity", "LOADING BAY rack capacity", (SEC_3_4_1_2,), T_LB_RACK, Measure.HOLDS, band(C(7)))

# NotStated: POWER CELL mass is never stated in §3.6 or Glossary.
NS_CELL_MASS = NotStated(id="notstated.power-cell-mass", label="POWER CELL mass not stated",
                         role=NA, measure=Measure.MASS, stage=NA, piece=P_CELL,
                         reason="Section 3.6 and the Glossary specify the POWER CELL diameter and product number but give no weight.",
                         sources=(SEC_3_6, gloss("POWER CELL")))

# Supplies (48 POWER CELLS total, §4.1.1)
SUP_TOTAL = Supply(id="supply.power-cells-total", label="total POWER CELLS", sources=(SEC_4_1_1,),
                   piece=P_CELL, at=Z_FIELD, whose=SH, least=C(48), most=C(48), chosen=Choice.FIXED, share_of=())
SUP_TRENCH = Supply(id="supply.power-cells-trench", label="POWER CELLS in each TRENCH RUN", sources=(SEC_4_1_1,),
                    piece=P_CELL, at=own(Z_TRENCH_RUN), whose=EA, least=C(5), most=C(5), chosen=Choice.FIXED, share_of=(SUP_TOTAL,))
SUP_RP_FIXED = Supply(id="supply.power-cells-rp-fixed", label="fixed POWER CELLS in each RENDEZVOUS POINT", sources=(SEC_4_1_1,),
                      piece=P_CELL, at=own(Z_RENDEZVOUS), whose=EA, least=C(5), most=C(5), chosen=Choice.FIXED, share_of=(SUP_TOTAL,))
SUP_LB = Supply(id="supply.power-cells-loading-bay", label="POWER CELLS on LOADING BAY racks", sources=(SEC_4_1_1,),
                piece=P_CELL, at=own(Z_ALLIANCE_STATION), whose=EA, least=C(5), most=C(5), chosen=Choice.FIXED, share_of=(SUP_TOTAL,))
SUP_PRELOAD = Supply(id="supply.power-cells-preload", label="preloaded POWER CELLS per ROBOT", sources=(SEC_4_1_1,),
                     piece=P_CELL, at=own(T_ROBOT), whose=ER, least=C(0), most=C(3), chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_TOTAL,))
SUP_RP_REM = Supply(id="supply.power-cells-rp-remaining", label="remaining POWER CELLS in RENDEZVOUS POINT", sources=(SEC_4_1_1,),
                    piece=P_CELL, at=own(Z_RENDEZVOUS), whose=EA, least=C(0), most=C(9), chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_TOTAL,))

# Routes
R_LB_CHUTES = Route(id="route.loading-bay-chutes", label="LOADING BAY Chutes", sources=(SEC_3_4_1_2, SRC["H6"]),
                    pieces=(P_CELL,), from_place=own(Z_ALLIANCE_STATION), to_place=Z_FIELD, through=(own(T_LOADING_BAY),),
                    moved_by=T_DRIVERS_HPS, during=(TELEOP,), takes=NS)
R_PP_CORRAL = Route(id="route.power-port-corral", label="POWER PORT to CORRAL", sources=(SEC_3_4_1_3,),
                    pieces=(P_CELL,), from_place=Z_FIELD, to_place=opp(Z_ALLIANCE_STATION), through=(own(T_POWER_PORT),),
                    moved_by=T_ROBOT, during=PLAY, takes=NS)

# Statements for Pass 5 core definitions
S("st.3.1-1", "3.1", "Each FIELD for INFINITE RECHARGE is 26 ft. 11¼ in. (~821 cm) by 52 ft. 5¼ in. (~1598 cm) carpeted area",
  "IS", T_FIELD, "measures", measure="WIDTH", number=num("26 11 1/4", "26 11 1/4", "ft"),
  rows=[T_FIELD, T_CARPET, T_GUARDRAIL, T_GATE, Z_FIELD, D_FIELD_W, D_FIELD_D, D_GUARDRAIL_H, D_GATE_W])
S("st.3.2-1", "3.2", "ALLIANCE STATION ... INITIATION LINE ... LOADING ZONE ... RENDEZVOUS POINT ... SECTOR ... STARTING LINE ... TARGET ZONE ... TRENCH RUN",
  "IS", Z_FIELD, "zones", rows=[Z_ALLIANCE_STATION, Z_INIT_LINE, Z_START_LINE, Z_LOADING_ZONE, Z_RENDEZVOUS,
                                Z_SECTOR, Z_TARGET_ZONE, Z_TRENCH_RUN, D_RP_W, D_RP_D, D_SEC_W, D_SEC_D,
                                D_TR_W, D_TR_D, D_TZ_W, D_TZ_D, D_LZ_W, D_LZ_D])
S("st.3.3-1", "3.3", "The SHIELD GENERATOR is a 14 ft. 1½ in. (~431 cm) wide, 15 ft. ¾ in. (~459 cm) deep, and 9 ft. 6½ in. (~291 cm) tall structure",
  "IS", T_SG, "measures", rows=[T_SG, D_SG_W, D_SG_D, D_SG_H])
S("st.3.3.1-1", "3.3.1", "The SHIELD GENERATOR structure consists of 1 ft. x 1 ft. (~30 cm x ~30 cm) square truss.",
  "IS", T_SG_TRUSS, "is", rows=[T_SG_TRUSS])
S("st.3.3.2-1", "3.3.2", "A GENERATOR SWITCH is a 7 ft. 6 in. (~229 cm) wide, 10 ft. 1½ in. deep (~309 cm), and 4 ft. 6 in. (~137 cm) tall assembly ... LEVEL if the RUNG is within 8 degrees of horizontal.",
  "IS", T_GEN_SWITCH, "is", rows=[T_GEN_SWITCH, T_HANDLE, T_RUNG, D_SW_W, D_SW_D, D_SW_H, D_SW_LEVEL, D_SW_STOP, D_RUNG_OD, D_RUNG_START_H])
S("st.3.3.3-1", "3.3.3", "BOUNDARIES are 3 in. (~8 cm) wide, 1 in. (~3 cm) tall steel barriers ... flooring protection",
  "IS", T_BOUND_ALLIANCE, "is", rows=[T_FLOOR_PROT, T_BOUND_BLACK, T_BOUND_ALLIANCE, D_FLOOR_PROT_TH])
S("st.3.4.1-1", "3.4.1", "The ALLIANCE WALL is the structure that separates ROBOTS from DRIVERS, COACHES, and HUMAN PLAYERS.",
  "IS", T_ALLIANCE_WALL, "is", rows=[T_ALLIANCE_WALL])
S("st.3.4.1.1-1", "3.4.1.1", "Each PLAYER STATION is made from a 3 ft. (~91 cm) tall diamond plate base",
  "IS", T_PLAYER_STATION, "is", rows=[T_PLAYER_STATION, T_PS_WINDOW, T_PS_SHELF, T_HOOK_LOOP, T_ETHERNET, T_OUTLET, T_ESTOP])
S("st.3.4.1.2-1", "3.4.1.2", "The LOADING BAY is a 6 ft. 6 in. (~198 cm) tall by 5 ft. (~152 cm) wide structure ... two (2) racks",
  "IS", T_LOADING_BAY, "is", rows=[T_LOADING_BAY, T_CHUTE_LOW, T_CHUTE_HIGH, T_CHUTES, T_LB_RACK, D_LB_W, D_LB_H, D_RACK_CAP, Z_LB_CHUTE_OPENING])
S("st.3.4.1.3-1", "3.4.1.3", "Each POWER PORT is a 10 ft. 2¼ in. (~310 cm) tall by 4 ft. (~122 cm) wide (excluding backboards) structure",
  "IS", T_POWER_PORT, "is", rows=[T_POWER_PORT, T_BOTTOM_PORT, T_OUTER_PORT, T_INNER_PORT, T_BACKBOARD, T_CORRAL,
                                  D_PP_W, D_PP_H, D_BP_W, D_BP_H, D_BP_BOT, D_OP_H, D_IP_DIA, D_IP_DEPTH, Z_BOTTOM_CHUTE_OPENING, R_PP_CORRAL])
S("st.3.5-1", "3.5", "Each TRENCH is a 3 ft. ½ in. (~93 cm) tall, 4 ft. 8 in. (~142 cm) wide, and 3 ft. 5½ in. (~105 cm) deep structure",
  "IS", T_TRENCH, "is", rows=[T_TRENCH, T_TRENCH_BASE, D_TRENCH_W, D_TRENCH_D, D_TRENCH_H])
S("st.3.5.1-1", "3.5.1", "The CONTROL PANEL is a 2 in. (~5 cm) tall, 2 ft. 8 in. (~81 cm) diameter disk",
  "IS", T_CONTROL_PANEL, "is", rows=[T_CONTROL_PANEL, D_CP_DIA, D_CP_H, D_CP_BOT])
S("st.3.6-1", "3.6", "A POWER CELL is a yellow 7 in. (~18 cm) diameter Medium Bounce Dino-Skin foam ball.",
  "IS", P_CELL, "measures", measure="DIAMETER", number=num("7", "7", "in"), rows=[P_CELL, D_CELL_DIA, NS_CELL_MASS])
S("st.3.7-1", "3.7", "The target has an overall height of 1 ft. 5 in. (~43 cm), and a width of 3 ft. 3¼ in. (~100 cm). ... The LOADING BAY target is a 7 in. (~18 cm) wide by 11 in. (~28 cm) tall rectangle.",
  "IS", T_PP_VISION, "is", rows=[T_PP_VISION, T_LB_VISION])
S("st.4.1.1-1", "4.1.1", "Forty-eight (48) POWER CELLS are staged",
  "IS", SUP_TOTAL, "staged", measure="COUNT", number=num("48", "48", "items"),
  rows=[SUP_TOTAL, SUP_TRENCH, SUP_RP_FIXED, SUP_LB, SUP_PRELOAD, SUP_RP_REM])
S("st.4.6-1", "4.6", "A DRIVE TEAM is a set of up to five (5) people",
  "IS", T_DRIVE_TEAM, "is", rows=[T_COACH, T_DRIVER, T_HP, T_TECH, T_DRIVERS_HPS, T_DRIVE_TEAM, T_STATION_CREW])

# =====================================================================================================================
# Pass 6. States, thresholds, awards, and caps
# =====================================================================================================================
END_CHECK = CheckedAt(at=I(155), reached_by=NA)
AUTO_COUNT_UNTIL = CountedUntil(until=I(20))
TELE_COUNT_UNTIL = CountedUntil(until=I(155))
CHAMPS = (EV_DIST, EV_CHAMP)

ACH_INIT_EXIT = ach("ach.initiation-line-exit", "exit INITIATION LINE", (SEC_4_2, T_4_2), Actor.ROBOT,
                    Observed(nature=STATE, judged_by=OFF, ever_in=(AUTO,),
                             conditions=(in_zone(T_BUMPERS, (own(Z_INIT_LINE),), ZoneTest.NOT_IN),)),
                    term="INITIATION LINE")
ACH_CELL_BOTTOM = ach("ach.cell-bottom", "POWER CELL in BOTTOM PORT", (SEC_4_4_1, T_4_2), Actor.ALLIANCE,
                      Observed(nature=EVENT, judged_by=FSYS, involves=(P_CELL, own(T_BOTTOM_PORT))))
ACH_CELL_OUTER = ach("ach.cell-outer", "POWER CELL in OUTER PORT", (SEC_4_4_1, T_4_2), Actor.ALLIANCE,
                     Observed(nature=EVENT, judged_by=FSYS, involves=(P_CELL, own(T_OUTER_PORT))))
ACH_CELL_INNER = ach("ach.cell-inner", "POWER CELL in INNER PORT", (SEC_4_4_1, T_4_2), Actor.ALLIANCE,
                     Observed(nature=EVENT, judged_by=FSYS, involves=(P_CELL, own(T_INNER_PORT))))

# READING: Consecutive Shield Generator Stages (Table 4-1 & §§4.4.2-4.4.3). Because `InState` rejects CountAtLeast
# thresholds and `Store.most` cannot hold event-level `OtherThreshold(NOT_STATED)`, the capacity counts (9, 15, 15)
# live on CountAtLeast thresholds with `OtherThreshold(NOT_STATED)` for District Champ / FIRST Champ, matching 2024/2025;
# the activated / Control Panel states are Observed(STATE, FIELD_SYSTEM).
STG1_CAP = ach("ach.stage-1-capacity", "Stage 1 CAPACITY", (T_4_1, T_4_1_BOX, SEC_4_4_2), Actor.ALLIANCE,
               CountAtLeast(counts=(ACH_CELL_BOTTOM, ACH_CELL_OUTER, ACH_CELL_INNER), at_least=C(9), whose=Whose.OWN,
                            instead=(OtherThreshold(at_least=NS, if_reached=(), events=CHAMPS),)))
STG1_ACT = ach("ach.stage-1-activated", "Stage 1 ACTIVATED", (T_4_1, SEC_4_4_2), Actor.ALLIANCE,
               Observed(nature=STATE, judged_by=FSYS))
CELL_S2 = ach("ach.cell-stage-2", "POWER CELL scored in Stage 2", (T_4_1, SEC_4_4_2), Actor.ALLIANCE,
              Observed(nature=EVENT, judged_by=FSYS, conditions=(in_state(STG1_ACT),)))
STG2_CAP = ach("ach.stage-2-capacity", "Stage 2 CAPACITY", (T_4_1, T_4_1_BOX, SEC_4_4_2), Actor.ALLIANCE,
               CountAtLeast(counts=(CELL_S2,), at_least=C(15), whose=Whose.OWN,
                            instead=(OtherThreshold(at_least=NS, if_reached=(), events=CHAMPS),)))
ACH_ROT_CTRL = ach("ach.rotation-control", "ROTATION CONTROL", (SEC_3_5_1, SEC_4_4_3, T_4_2), Actor.ALLIANCE,
                   Observed(nature=STATE, judged_by=FSYS, ever_in=(TELEOP,), conditions=(in_state(STG1_ACT),)),
                   term="ROTATION CONTROL")
STG2_ACT = ach("ach.stage-2-activated", "Stage 2 ACTIVATED", (T_4_1, SEC_4_4_2, SEC_4_4_3), Actor.ALLIANCE,
               Observed(nature=STATE, judged_by=FSYS, ever_in=(TELEOP,), conditions=(in_state(ACH_ROT_CTRL),)))
CELL_S3 = ach("ach.cell-stage-3", "POWER CELL scored in Stage 3", (T_4_1, SEC_4_4_2), Actor.ALLIANCE,
              Observed(nature=EVENT, judged_by=FSYS, conditions=(in_state(STG2_ACT),)))
STG3_CAP = ach("ach.stage-3-capacity", "Stage 3 CAPACITY", (T_4_1, T_4_1_BOX, SEC_4_4_2), Actor.ALLIANCE,
               CountAtLeast(counts=(CELL_S3,), at_least=C(15), whose=Whose.OWN,
                            instead=(OtherThreshold(at_least=NS, if_reached=(), events=CHAMPS),)))
ACH_POS_CTRL = ach("ach.position-control", "POSITION CONTROL", (SEC_3_5_1, SEC_4_4_3, T_4_2), Actor.ALLIANCE,
                   Observed(nature=STATE, judged_by=FSYS, ever_in=(TELEOP,), conditions=(in_state(STG2_ACT),)),
                   term="POSITION CONTROL")
ACH_ENERGIZED = ach("ach.energized", "ENERGIZED", (T_4_1, SEC_4_4_3, T_4_2, gloss("ENERGIZED")), Actor.ALLIANCE,
                    Observed(nature=STATE, judged_by=FSYS, ever_in=(TELEOP,), conditions=(in_state(ACH_POS_CTRL),)),
                    term="ENERGIZED")

# Endgame states (§4.4.4)
ACH_HANGING = ach("ach.hanging", "HANGING", (SEC_4_4_4, gloss("HANGING")), Actor.ROBOT,
                  Observed(nature=STATE, judged_by=OFF,
                           conditions=(touches(T_ROBOT, (own(T_GEN_SWITCH),), support=Support.ALL),)),
                  term="HANGING")
ACH_PARK = ach("ach.park", "PARK", (SEC_4_4_4,), Actor.ROBOT,
               Observed(nature=STATE, judged_by=OFF,
                        conditions=(touches(T_ROBOT, (T_SG,), support=Support.ALL),
                                    in_state(ACH_HANGING, False),
                                    in_zone(T_ROBOT, (own(Z_CARPET_OUTSIDE_RP),), ZoneTest.NOT_IN))),
               term="PARK")
ACH_SW_LEVEL_RANGE = ach("ach.switch-level-range", "GENERATOR SWITCH in LEVEL range", (SEC_3_3_2, SEC_4_4_4),
                         Actor.ELEMENT, Observed(nature=STATE, judged_by=FSYS, involves=(T_GEN_SWITCH,)))
ACH_ON_SW_NOT_HANGING = ach("ach.on-switch-not-hanging", "ROBOT contacting GENERATOR SWITCH not HANGING", (SEC_4_4_4,),
                            Actor.ROBOT, Observed(nature=STATE, judged_by=OFF,
                                                  conditions=(touches(T_ROBOT, (own(T_GEN_SWITCH),)),
                                                              in_state(ACH_HANGING, False))))
ACH_LEVEL = ach("ach.level", "LEVEL", (SEC_4_4_4, T_4_2, gloss("LEVEL")), Actor.ALLIANCE,
                Observed(nature=STATE, judged_by=OFF,
                         conditions=(in_state(own(ACH_SW_LEVEL_RANGE)),
                                     meas(ACH_ON_SW_NOT_HANGING, Measure.COUNT, most=C(0), per=(Per.EACH_ALLIANCE,)),
                                     meas(ACH_HANGING, Measure.COUNT, least=C(1), most=C(3), per=(Per.EACH_ALLIANCE,)))),
                term="LEVEL")

# Awards (Table 4-2)
AW_INIT = awd("award.initiation-line", "INITIATION LINE", (T_4_2,), ACH_INIT_EXIT, P(5), (AUTO,),
              CheckedAt(at=I(15), reached_by=NA, any_moment=True), term="INITIATION LINE", credit_event=CreditEvent.REACHED)
AW_BOT_AUTO = awd("award.bottom-auto", "BOTTOM PORT AUTO", (T_4_2,), ACH_CELL_BOTTOM, P(2), (AUTO,),
                  AUTO_COUNT_UNTIL, term="scored in BOTTOM PORT", credit_event=CreditEvent.SENSED)
AW_BOT_TELE = awd("award.bottom-tele", "BOTTOM PORT TELEOP", (T_4_2,), ACH_CELL_BOTTOM, P(1), (TELEOP,),
                  TELE_COUNT_UNTIL, term="scored in BOTTOM PORT", credit_event=CreditEvent.SENSED)
AW_OUT_AUTO = awd("award.outer-auto", "OUTER PORT AUTO", (T_4_2,), ACH_CELL_OUTER, P(4), (AUTO,),
                  AUTO_COUNT_UNTIL, term="scored in OUTER PORT", credit_event=CreditEvent.SENSED)
AW_OUT_TELE = awd("award.outer-tele", "OUTER PORT TELEOP", (T_4_2,), ACH_CELL_OUTER, P(2), (TELEOP,),
                  TELE_COUNT_UNTIL, term="scored in OUTER PORT", credit_event=CreditEvent.SENSED)
AW_IN_AUTO = awd("award.inner-auto", "INNER PORT AUTO", (T_4_2,), ACH_CELL_INNER, P(6), (AUTO,),
                 AUTO_COUNT_UNTIL, term="scored in INNER PORT", credit_event=CreditEvent.SENSED)
AW_IN_TELE = awd("award.inner-tele", "INNER PORT TELEOP", (T_4_2,), ACH_CELL_INNER, P(3), (TELEOP,),
                 TELE_COUNT_UNTIL, term="scored in INNER PORT", credit_event=CreditEvent.SENSED)
AW_ROT = awd("award.rotation-control", "ROTATION CONTROL", (T_4_2,), ACH_ROT_CTRL, P(10), (TELEOP,),
             CheckedAt(at=I(150), reached_by=NA, any_moment=True), term="ROTATION CONTROL", credit_event=CreditEvent.REACHED)
AW_POS = awd("award.position-control", "POSITION CONTROL", (T_4_2,), ACH_POS_CTRL, P(20), (TELEOP,),
             CheckedAt(at=I(150), reached_by=NA, any_moment=True), term="POSITION CONTROL", credit_event=CreditEvent.REACHED)
AW_HANG = awd("award.hang", "HANG", (T_4_2,), ACH_HANGING, P(25), (TELEOP,),
              END_CHECK, term="HANG", credit_event=CreditEvent.CHECKED)
AW_PARK = awd("award.park", "PARK", (T_4_2,), ACH_PARK, P(5), (TELEOP,),
              END_CHECK, term="PARK", credit_event=CreditEvent.CHECKED)
AW_LEVEL = awd("award.level", "LEVEL", (T_4_2,), ACH_LEVEL, P(15), (TELEOP,),
               END_CHECK, term="LEVEL with 1-3 ROBOTS HANGING", credit_event=CreditEvent.CHECKED)

ACH_OPERATIONAL = ach("ach.operational", "OPERATIONAL", (SEC_4_4_4, T_4_2, gloss("OPERATIONAL")), Actor.ALLIANCE,
                      PointsAtLeast(sums=(AW_HANG, AW_PARK, AW_LEVEL), at_least=P(65)), term="OPERATIONAL")
ACH_TIE = ach("ach.tie", "Tie", (T_4_2,), Actor.ALLIANCE, Result.TIE, term="Tie")
ACH_WIN = ach("ach.win", "Win", (T_4_2,), Actor.ALLIANCE, Result.WIN, term="Win")

AW_OP_RP = awd("award.operational-rp", "SHIELD GENERATOR OPERATIONAL", (T_4_2,), ACH_OPERATIONAL, RP(1), (),
               END_CHECK, QUAL, term="SHIELD GENERATOR OPERATIONAL")
AW_EN_RP = awd("award.energized-rp", "SHIELD GENERATOR ENERGIZED", (T_4_2,), ACH_ENERGIZED, RP(1), (TELEOP,),
               END_CHECK, QUAL, term="SHIELD GENERATOR ENERGIZED", credit_event=CreditEvent.REACHED)
AW_TIE = awd("award.tie", "Tie", (T_4_2,), ACH_TIE, RP(1), (), END_CHECK, QUAL, term="Tie")
AW_WIN = awd("award.win", "Win", (T_4_2,), ACH_WIN, RP(2), (), END_CHECK, QUAL, term="Win")

# Caps
CAP_INIT = Cap(id="cap.initiation-line", label="1 INITIATION LINE per ROBOT", sources=(T_4_2,),
               over=(AW_INIT,), per=CapScope.EACH_ROBOT, most=C(1))
CAP_ROT = Cap(id="cap.rotation-control", label="1 ROTATION CONTROL per ALLIANCE", sources=(T_4_2,),
              over=(AW_ROT,), per=CapScope.EACH_ALLIANCE, most=C(1))
CAP_POS = Cap(id="cap.position-control", label="1 POSITION CONTROL per ALLIANCE", sources=(T_4_2,),
              over=(AW_POS,), per=CapScope.EACH_ALLIANCE, most=C(1))
CAP_HANG = Cap(id="cap.hang", label="1 HANG per ROBOT", sources=(T_4_2,),
               over=(AW_HANG,), per=CapScope.EACH_ROBOT, most=C(1))
CAP_PARK = Cap(id="cap.park", label="1 PARK per ROBOT", sources=(T_4_2,),
               over=(AW_PARK,), per=CapScope.EACH_ROBOT, most=C(1))
CAP_LEVEL = Cap(id="cap.level", label="1 LEVEL per ALLIANCE", sources=(T_4_2,),
                over=(AW_LEVEL,), per=CapScope.EACH_ALLIANCE, most=C(1))
CAP_EN_RP = Cap(id="cap.energized-rp", label="1 ENERGIZED RP per ALLIANCE", sources=(T_4_2,),
                over=(AW_EN_RP,), per=CapScope.EACH_ALLIANCE, most=C(1))

S("st.table-4-1-1", "Table 4-1", T_4_1.quote, "IS", STG1_CAP, "stage requirements",
  rows=[STG1_CAP, STG1_ACT, CELL_S2, STG2_CAP, STG2_ACT, CELL_S3, STG3_CAP])
S("st.4.4.4-1", "4.4.4", SEC_4_4_4.quote, "IS", ACH_HANGING, "defines endgame states",
  rows=[ACH_HANGING, ACH_PARK, ACH_SW_LEVEL_RANGE, ACH_ON_SW_NOT_HANGING, ACH_LEVEL, ACH_OPERATIONAL, Z_CARPET_OUTSIDE_RP])
S("st.table-4-2-1", "Table 4-2", T_4_2.quote, "EARNS", AW_INIT, "point values",
  rows=[ACH_INIT_EXIT, ACH_CELL_BOTTOM, ACH_CELL_OUTER, ACH_CELL_INNER, ACH_ROT_CTRL, ACH_POS_CTRL,
        ACH_ENERGIZED, ACH_TIE, ACH_WIN, AW_INIT, AW_BOT_AUTO, AW_BOT_TELE, AW_OUT_AUTO, AW_OUT_TELE,
        AW_IN_AUTO, AW_IN_TELE, AW_ROT, AW_POS, AW_HANG, AW_PARK, AW_LEVEL, AW_OP_RP, AW_EN_RP, AW_TIE, AW_WIN,
        CAP_INIT, CAP_ROT, CAP_POS, CAP_HANG, CAP_PARK, CAP_LEVEL, CAP_EN_RP])

# =====================================================================================================================
# Pass 7a. Safety (S1, S4-S6), Conduct (C1, C8, C10-C11), Game: Robots (G1-G26 + G15-A), Game: Humans (H1-H7, H9-H10, H14-H16)
# =====================================================================================================================
MATCH_WHEN = (WMATCH,)
AUTO_WHEN = (AUTO,)
TELEOP_WHEN = (TELEOP,)
ENDGAME_WHEN = (ENDGAME,)
START_WHEN = (MSTART,)
ALWAYS_WHEN = (ALWAYS,)

# Helper for rule statements: keeps statement right beside its rule row(s)
def RS(key, modality, subject, act, rows, **kw):
    kw.setdefault("when", ())
    return S(f"st.{key.lower()}-{len([x for x in ST if x['rule'] == key]) + 1}", key, QUOTES[key]["text"],
             modality, subject, act, rows=rows, **kw)

# ---- Section 5: Safety
S1_REQ = req("req.s1", "Dangerous ROBOTS: not allowed", (SRC["S1"],), T_ROBOT, Must.MUST_NOT,
             when=(MSTART, WMATCH),
             consequences=(tier(give(PEN_BARRED, whom=Whom.VIOLATING_ROBOT), when=(MSTART,)),
                           tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT), when=(WMATCH,))))
RS("S1", "MUST_NOT", T_ROBOT, "be dangerous or unsafe", [S1_REQ], demand=["JUDGED"],
   consequence=("STATED", "before MATCH not allowed; during MATCH DISABLED"), when=[MSTART, WMATCH])

S4_REQ = req("req.s4", "ROBOTS, stay on the FIELD during the MATCH", (SRC["S4"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN,
             excludes=(own(Z_BOTTOM_CHUTE_OPENING), opp(Z_BOTTOM_CHUTE_OPENING),
                       own(Z_LB_CHUTE_OPENING), opp(Z_LB_CHUTE_OPENING)),
             demands=(in_zone(T_ROBOT, (Z_OUTSIDE_FIELD,), ZoneTest.PARTLY_IN),),
             allowance=(Allowance.MOMENTARY,),
             consequences=(tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT)),))
RS("S4", "MUST_NOT", T_ROBOT, "extend outside the FIELD", [S4_REQ], demand=["PLACE"],
   object=[Z_OUTSIDE_FIELD], exceptions=[("LEFT_OUT", "BOTTOM PORT or LOADING BAY Chutes"), ("EXCUSED", "momentary")],
   consequence=("STATED", "DISABLED"), when=MATCH_WHEN)

S5_REQ = req("req.s5", "Humans, stay off the FIELD during the MATCH", (SRC["S5"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=MATCH_WHEN,
             demands=(in_zone(T_DRIVE_TEAM, (Z_FIELD,), ZoneTest.NOT_IN),),
             consequences=(tier(give(PEN_YELLOW)),
                           tier(give(PEN_RED), if_any=(Trigger.EGREGIOUS,), combine=REP, choice=True)))
RS("S5", "MUST_NOT", T_DRIVE_TEAM, "extend body part into the FIELD", [S5_REQ], demand=["PLACE"],
   object=[Z_FIELD], consequence=("STATED", "YELLOW CARD"), when=MATCH_WHEN)

S6_REQ = req("req.s6", "Stay out of the Chutes", (SRC["S6"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=MATCH_WHEN,
             demands=(in_zone(T_DRIVE_TEAM, (own(Z_LB_CHUTE_OPENING),), ZoneTest.NOT_IN),),
             allowance=(Allowance.MOMENTARY,),
             consequences=(tier(give(PEN_FOUL)),))
RS("S6", "MUST_NOT", T_DRIVE_TEAM, "extend body part into LOADING BAY Chute", [S6_REQ], demand=["PLACE"],
   object=[Z_LB_CHUTE_OPENING], exceptions=[("EXCUSED", "momentary encroachment")],
   consequence=("STATED", "FOUL"), when=MATCH_WHEN)

# ---- Section 6: Conduct
C1_ROBOT = req("req.c1-robot", "Egregious ROBOT actions", (SRC["C1"],), T_ROBOT, Must.MUST_NOT,
               when=ALWAYS_WHEN, consequences=(tier(give(PEN_YELLOW), choice=True), tier(give(PEN_RED), choice=True)))
C1_TEAM = req("req.c1-team", "Egregious team member behavior", (SRC["C1"],), T_DRIVE_TEAM, Must.MUST_NOT,
              when=ALWAYS_WHEN, consequences=(tier(give(PEN_YELLOW), choice=True), tier(give(PEN_RED), choice=True)))
C1_COST = CostOnRules(id="cost.c1-any-rule", label="YELLOW or RED CARD for egregious or repeated rule violations",
                      sources=(SRC["C1"],), rules=(),
                      consequences=(tier(give(PEN_YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), combine=ADD, choice=True),
                                    tier(give(PEN_RED), if_any=(Trigger.EGREGIOUS,), combine=ADD, choice=True)))
RS("C1", "MUST_NOT", T_ROBOT, "egregious or repeated violations", [C1_ROBOT, C1_TEAM, C1_COST], demand=["JUDGED"],
   consequence=("STATED", "YELLOW or RED CARD"), when=ALWAYS_WHEN)

C8_REQ = req("req.c8", "Don't force opponent to violate a rule", (SRC["C8"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN,
             consequences=(tier(give(PEN_FOUL), combine=REP),
                           tier(give(PEN_TECH), if_any=(Trigger.REPEATED,), combine=REP),
                           tier(Waive(rules=()), combine=ADD)))
RS("C8", "MUST_NOT", T_ROBOT, "force opponent to violate a rule", [C8_REQ], demand=["JUDGED"],
   consequence=("STATED", "FOUL; TECH FOUL if repeated"), when=MATCH_WHEN)

C10_REQ = req("req.c10", "Use OPERATOR CONSOLE in assigned PLAYER STATION", (SRC["C10"],), T_CONSOLE, Must.MUST,
              when=(MSTART, WMATCH),
              demands=(in_zone(T_CONSOLE, (own(Z_ALLIANCE_STATION),), ZoneTest.PARTLY_IN),),
              consequences=(tier(give(PEN_HELD), when=(MSTART,)),
                            tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT), when=(WMATCH,))))
RS("C10", "MUST", T_CONSOLE, "be used in assigned PLAYER STATION", [C10_REQ], demand=["PLACE"],
   object=[T_PLAYER_STATION], consequence=("STATED", "held before MATCH; DISABLED during MATCH"), when=[MSTART, WMATCH])

# H8 (in Section 8 in 2020; renumbered to C11 in 2021) is entered under Section 8 below.

# ---- Section 7: Game Rules: ROBOTS
G1_COST = (tier(give(PEN_HELD), when=(MSTART,)),
           tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.NOT_QUICK_FIX,), when=(MSTART,), combine=REP))
G1_START_ZONE = req("req.g1-d", "BUMPERS intersecting own INITIATION LINE at MATCH start", (SRC["G1"], SEC_4_1_2),
                    T_ROBOT, Must.MUST, when=START_WHEN,
                    demands=(in_zone(T_BUMPERS, (own(Z_INIT_LINE),), ZoneTest.PARTLY_IN),),
                    consequences=G1_COST)
G1_ONLY_ITEM = req("req.g1-b", "ROBOT is only team-provided item left on FIELD", (SRC["G1"],),
                   T_ROBOT, Must.MUST, when=START_WHEN, consequences=G1_COST)
G1_PRELOAD = lim("limit.g1-e", "at most 3 preloaded POWER CELLS", (SRC["G1"], SEC_4_1_1),
                 P_CELL, Measure.COUNT, most=C(3), per=(Per.EACH_ROBOT,), when=START_WHEN,
                 judged_by=OFF, consequences=G1_COST)
# G1-A (all robot rules at match start) and G1-C (starting configuration) wired as CostOnRules in Pass 8 below
RS("G1", "MUST", T_ROBOT, "setup requirements A-E", [G1_START_ZONE, G1_ONLY_ITEM, G1_PRELOAD], demand=["PLACE", "JUDGED"],
   object=[Z_INIT_LINE, P_CELL], consequence=("STATED", "held until corrected; DISABLED if not quick fix"), when=START_WHEN)

G2_REQ = req("req.g2", "Teams may not enable ROBOTS on the FIELD", (SRC["G2"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=(MSTART, AMATCH),
             consequences=(tier(give(PEN_YELLOW)),))
RS("G2", "MUST_NOT", T_DRIVE_TEAM, "enable or tether to ROBOT on FIELD", [G2_REQ], demand=["JUDGED"],
   consequence=("STATED", "YELLOW CARD"), when=[MSTART, AMATCH])

G3_REQ = req("req.g3", "During AUTO, BUMPERS may not break plane of own SECTOR", (SRC["G3"],), T_ROBOT, Must.MUST_NOT,
             when=AUTO_WHEN,
             demands=(in_zone(T_BUMPERS, (own(Z_SECTOR),), ZoneTest.NOT_ENTIRELY_IN),),
             consequences=(tier(give(PEN_FOUL)),
                           tier(give(PEN_TECH, times=Times.PER_ITEM),
                                if_any=(touches(T_ROBOT, (opp(T_ROBOT),), via=(anyc(T_ROBOT), P_CELL)),), combine=ADD)))
RS("G3", "MUST_NOT", T_ROBOT, "break plane of own SECTOR during AUTO", [G3_REQ], demand=["PLACE"],
   object=[Z_SECTOR], consequence=("STATED", "FOUL; TECH FOUL per instance if contact with opponent"), when=AUTO_WHEN)

G4_REQ = req("req.g4", "During AUTO, no contact in front of STARTING LINE", (SRC["G4"],), T_STATION_CREW, Must.MUST_NOT,
             when=AUTO_WHEN,
             conditions=(in_zone(T_STATION_CREW, (own(Z_ALLIANCE_STATION),), ZoneTest.PARTLY_IN),),
             allowance=(Allowance.SAFETY,),
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("G4", "MUST_NOT", T_STATION_CREW, "contact anything in front of STARTING LINE during AUTO", [G4_REQ], demand=["JUDGED"],
   object=[Z_START_LINE], exceptions=[("EXCUSED", "personal or equipment safety")],
   consequence=("STATED", "FOUL per item contacted"), when=AUTO_WHEN)

G5_REQ = req("req.g5", "During AUTO, no interaction with ROBOTS or OPERATOR CONSOLES", (SRC["G5"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=AUTO_WHEN,
             demands=(touches(T_DRIVE_TEAM, (own(T_ROBOT), own(T_CONSOLE)), excludes=(own(T_ESTOP),)),),
             allowance=(Allowance.SAFETY,),
             consequences=(tier(give(PEN_FOUL), give(PEN_YELLOW)),))
RS("G5", "MUST_NOT", T_DRIVE_TEAM, "interact with ROBOTS or OPERATOR CONSOLES during AUTO", [G5_REQ], demand=["CONTACT"],
   object=[T_ROBOT, T_CONSOLE], exceptions=[("EXCUSED", "personal safety, OPERATOR CONSOLE safety, or pressing an E-Stop")],
   consequence=("STATED", "FOUL and YELLOW CARD"), when=AUTO_WHEN)

# G6: CONTROL of POWER CELLS (≤5)
ACH_CTRL_CELL = ach("ach.power-cell-controlled", "POWER CELL in CONTROL", (SRC["G6"], gloss("CONTROL")), Actor.PIECE,
                    Observed(nature=STATE, judged_by=OFF, involves=(P_CELL,),
                             conditions=(AnyOf(cases=(
                                 touches(P_CELL, (T_ROBOT,), support=Support.ALL),
                                 touches(P_CELL, (T_ROBOT,)),
                             )),)))
G6_LIM = lim("limit.g6", "at most 5 POWER CELLS in CONTROL", (SRC["G6"],), ACH_CTRL_CELL, Measure.COUNT,
             most=C(5), per=(Per.EACH_ROBOT,), when=MATCH_WHEN, judged_by=OFF,
             allowance=(Allowance.MOMENTARY,),
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM_OVER_LIMIT)),
                           tier(give(PEN_YELLOW), if_any=(Trigger.EGREGIOUS,), combine=ADD)))
RS("G6", "MUST_NOT", ACH_CTRL_CELL, "have greater-than-momentary CONTROL of more than 5 POWER CELLS",
   [ACH_CTRL_CELL, G6_LIM], measure="COUNT", number=num(None, "5", "items"),
   exceptions=[("EXCUSED", "momentary")], consequence=("STATED", "FOUL per additional POWER CELL; YELLOW CARD if egregious"), when=MATCH_WHEN)

G7_REQ = req("req.g7", "Keep POWER CELLS in bounds", (SRC["G7"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN, excludes=(own(T_POWER_PORT), opp(T_POWER_PORT)),
             allowance=(Allowance.UNINTENDED,),
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("G7", "MUST_NOT", T_ROBOT, "intentionally eject POWER CELLS from FIELD", [G7_REQ], demand=["JUDGED"],
   object=[P_CELL], exceptions=[("LEFT_OUT", "through the POWER PORT"), ("EXCUSED", "unintended")],
   consequence=("STATED", "FOUL per POWER CELL"), when=MATCH_WHEN)

G8_REQ = req("req.g8", "POWER CELLS: use as directed", (SRC["G8"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN, involves=(P_CELL,),
             consequences=(tier(give(PEN_TECH, times=Times.PER_ITEM)),))
RS("G8", "MUST_NOT", T_ROBOT, "deliberately use POWER CELLS to ease or amplify challenge", [G8_REQ], demand=["JUDGED"],
   object=[P_CELL], consequence=("STATED", "TECH FOUL per POWER CELL"), when=MATCH_WHEN)

ACH_CELL_OPPONENT_SECTOR = ach("ach.power-cell-opp-sector", "POWER CELL travelling into opponent SECTOR", (SRC["G9"],),
                               Actor.PIECE, Observed(nature=STATE, judged_by=OFF, involves=(P_CELL,)))
G9_REQ = req("req.g9", "No full court shots", (SRC["G9"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN,
             conditions=(in_zone(T_BUMPERS, (own(Z_SECTOR),), ZoneTest.ENTIRELY_IN),),
             demands=(Causes(change=ACH_CELL_OPPONENT_SECTOR, within=(opp(Z_SECTOR),), prevents=False),),
             consequences=(tier(give(PEN_TECH, times=Times.PER_ITEM)),))
RS("G9", "MUST_NOT", T_ROBOT, "cause POWER CELLS to travel into opponent SECTOR", [ACH_CELL_OPPONENT_SECTOR, G9_REQ],
   demand=["EFFECT"], object=[P_CELL, Z_SECTOR], consequence=("STATED", "TECH FOUL per POWER CELL"), when=MATCH_WHEN)

G10_REQ = req("req.g10", "Right of way in opponent zones", (SRC["G10"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN,
              conditions=(in_zone(T_BUMPERS, (opp(Z_TARGET_ZONE), opp(Z_TRENCH_RUN), opp(Z_LOADING_ZONE)), ZoneTest.PARTLY_IN),),
              demands=(touches(T_ROBOT, (opp(T_ROBOT),)),),
              consequences=(tier(give(PEN_TECH, times=Times.PER_ITEM)),))
RS("G10", "MUST_NOT", T_ROBOT, "contact opponent ROBOT while intersecting opponent protected zone", [G10_REQ],
   demand=["CONTACT"], object=[Z_TARGET_ZONE, Z_TRENCH_RUN, Z_LOADING_ZONE],
   consequence=("STATED", "TECH FOUL per instance"), when=MATCH_WHEN)

ACH_IN_PROTECTED = ach("ach.in-own-protected-zone", "BUMPERS intersecting own TARGET or LOADING ZONE", (SRC["G11"],),
                       Actor.ROBOT, Observed(nature=STATE, judged_by=OFF,
                                             conditions=(in_zone(T_BUMPERS, (own(Z_TARGET_ZONE), own(Z_LOADING_ZONE)), ZoneTest.PARTLY_IN),)))
G11_REQ = req("req.g11", "Give opponents space in their TARGET/LOADING ZONE", (SRC["G11"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN,
              demands=(touches(T_ROBOT, (opp(ACH_IN_PROTECTED),)),),
              consequences=(tier(give(PEN_TECH, times=Times.PER_ITEM)),))
RS("G11", "MUST_NOT", T_ROBOT, "contact opponent intersecting its TARGET ZONE or LOADING ZONE",
   [ACH_IN_PROTECTED, G11_REQ], demand=["CONTACT"], object=[Z_TARGET_ZONE, Z_LOADING_ZONE],
   consequence=("STATED", "TECH FOUL per instance"), when=MATCH_WHEN)

# G12: opponent CONTROL PANEL (2020 text does not restrict to TELEOP)
G12_REQ = req("req.g12", "Leave opponent CONTROL PANEL alone", (SRC["G12"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN,
              demands=(touches(T_ROBOT, (opp(T_CONTROL_PANEL),), via=(P_CELL,)),),
              consequences=(tier(Deem(award=AW_EN_RP, whom=Whom.OPPONENT_ALLIANCE, among=NA, at_violation=(), regardless=False),
                                 if_any=(Trigger.OTHER_STATED,), stated="in Qualification MATCHES if opponent contacting CONTROL PANEL and at CAPACITY"),
                            tier(give(PEN_TECH),
                                 if_any=(Trigger.OTHER_STATED,), stated="in Playoff MATCHES if opponent contacting CONTROL PANEL and at CAPACITY")))
RS("G12", "MUST_NOT", T_ROBOT, "contact opponent CONTROL PANEL", [G12_REQ], demand=["CONTACT"],
   object=[T_CONTROL_PANEL], consequence=("STATED", "Qual: opponent ENERGIZED RP; Playoff: TECH FOUL"), when=MATCH_WHEN)

G13_REQ = req("req.g13", "Don't climb on partners outside RENDEZVOUS POINT", (SRC["G13"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN,
              demands=(touches(T_ROBOT, (own(T_ROBOT),), support=Support.ALL),),
              conditions=(in_zone(T_BUMPERS, (own(Z_RENDEZVOUS),), ZoneTest.NOT_IN),),
              consequences=(tier(give(PEN_TECH, times=Times.PER_ITEM)),))
RS("G13", "MUST_NOT", T_ROBOT, "be fully supported by partner outside RENDEZVOUS POINT", [G13_REQ],
   demand=["SUPPORT"], object=[Z_RENDEZVOUS], consequence=("STATED", "TECH FOUL per instance"), when=MATCH_WHEN)

ACH_IN_RP_NO_SW = ach("ach.in-rp-not-on-switch", "in own RENDEZVOUS POINT not contacting GENERATOR SWITCH", (SRC["G14"],),
                      Actor.ROBOT, Observed(nature=STATE, judged_by=OFF,
                                            conditions=(in_zone(T_BUMPERS, (own(Z_RENDEZVOUS),), ZoneTest.ENTIRELY_IN),
                                                        touches(T_ROBOT, (own(T_GEN_SWITCH),), touching=False))))
G14_REQ = req("req.g14", "During ENDGAME, don't touch ROBOTS in their RENDEZVOUS POINT", (SRC["G14"],), T_ROBOT, Must.MUST_NOT,
              when=ENDGAME_WHEN,
              demands=(touches(T_ROBOT, (opp(ACH_IN_RP_NO_SW),), via=(P_CELL,)),),
              consequences=(tier(give(PEN_TECH)),))
RS("G14", "MUST_NOT", T_ROBOT, "contact opponent in its RENDEZVOUS POINT during ENDGAME",
   [ACH_IN_RP_NO_SW, G14_REQ], demand=["CONTACT"], object=[Z_RENDEZVOUS],
   consequence=("STATED", "TECH FOUL"), when=ENDGAME_WHEN)

ACH_ON_SW_G15 = ach("ach.contacting-own-switch", "contacting own GENERATOR SWITCH", (SRC["G15"], SRC["G15-A"]),
                    Actor.ROBOT, Observed(nature=STATE, judged_by=OFF,
                                          conditions=(touches(T_ROBOT, (own(T_GEN_SWITCH),)),)))
G15_REQ = req("req.g15", "During ENDGAME, don't mess with HANGING opponents", (SRC["G15"],), T_ROBOT, Must.MUST_NOT,
              when=ENDGAME_WHEN,
              demands=(touches(T_ROBOT, (opp(ACH_ON_SW_G15),), via=(P_CELL,)),),
              consequences=(tier(Deem(award=AW_HANG, whom=Whom.AFFECTED_OPPONENT_ROBOTS, among=NA, at_violation=(), regardless=False),
                                 Deem(award=AW_LEVEL, whom=Whom.OPPONENT_ALLIANCE, among=NA, at_violation=(), regardless=False)),))
RS("G15", "MUST_NOT", T_ROBOT, "contact opponent on its GENERATOR SWITCH during ENDGAME",
   [ACH_ON_SW_G15, G15_REQ], demand=["CONTACT"], object=[T_GEN_SWITCH],
   consequence=("STATED", "contacted opponent HANGING and opponent switch LEVEL"), when=ENDGAME_WHEN)

G15A_REQ = req("req.g15-a", "During ENDGAME, don't mess with opponent GENERATOR SWITCH", (SRC["G15-A"],), T_ROBOT, Must.MUST_NOT,
               when=ENDGAME_WHEN,
               demands=(touches(T_ROBOT, (opp(T_GEN_SWITCH),), via=(P_CELL,)),),
               consequences=(tier(Deem(award=AW_HANG, whom=Whom.OPPONENT_ALLIANCE, among=NA,
                                       at_violation=(touches(T_ROBOT, (own(T_GEN_SWITCH),), robot=RCV),), regardless=False),
                                  Deem(award=AW_LEVEL, whom=Whom.OPPONENT_ALLIANCE, among=NA, at_violation=(), regardless=False)),))
RS("G15-A", "MUST_NOT", T_ROBOT, "contact opponent GENERATOR SWITCH during ENDGAME", [G15A_REQ],
   demand=["CONTACT"], object=[T_GEN_SWITCH],
   consequence=("STATED", "opponent robots on switch HANGING and switch LEVEL"), when=ENDGAME_WHEN)

# G16: BUMPERS in BUMPER ZONE during match
G16_TOP = lim("limit.g16-top", "BUMPERS top within BUMPER ZONE during MATCH", (SRC["G16"], SRC["R18"]),
              T_BUMPERS, Measure.TOP_ABOVE, most=L(Fraction(15, 2)), reference=Datum.FLAT_FLOOR,
              when=MATCH_WHEN, judged_by=OFF,
              consequences=(tier(give(PEN_FOUL)), tier(give(PEN_RED), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP)))
G16_BOT = lim("limit.g16-bottom", "BUMPERS bottom within BUMPER ZONE during MATCH", (SRC["G16"], SRC["R18"]),
              T_BUMPERS, Measure.BOTTOM_ABOVE, least=L(0), reference=Datum.FLAT_FLOOR,
              when=MATCH_WHEN, judged_by=OFF,
              consequences=(tier(give(PEN_FOUL)), tier(give(PEN_RED), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP)))
RS("G16", "MUST", T_BUMPERS, "stay in BUMPER ZONE during MATCH", [G16_TOP, G16_BOT],
   measure="TOP_ABOVE", number=num(None, "7 1/2", "in"),
   exceptions=[("ELSEWHERE", "ENDGAME intersecting own RENDEZVOUS POINT or supported by partner doing so")],
   consequence=("STATED", "FOUL; RED CARD if strategic"), when=MATCH_WHEN)

# G17: ROBOT height ≤ 45 in. during match (except own RP during ENDGAME)
G17_LIM = lim("limit.g17", "ROBOT height at most 45 in. during MATCH", (SRC["G17"],),
              T_ROBOT, Measure.HEIGHT, most=L(45), reference=NA,
              when=MATCH_WHEN, judged_by=OFF,
              consequences=(tier(give(PEN_TECH)),
                            tier(give(PEN_TECH, times=Times.PER_ITEM), if_any=(Trigger.IT_SCORES,), combine=ADD)))
RS("G17", "MUST_NOT", T_ROBOT, "exceed 45 in. height during MATCH", [G17_LIM],
   measure="HEIGHT", number=num(None, "45", "in"),
   exceptions=[("ELSEWHERE", "intersecting own RENDEZVOUS POINT during ENDGAME")],
   consequence=("STATED", "TECH FOUL; additional TECH FOUL per instance if blocks/scores"), when=MATCH_WHEN)

# G18 (and R4 share the same 12 in. bound; G18 has play cost, R4 is build/inspection)
G18_LIM = lim("limit.g18", "extend at most 12 in. beyond FRAME PERIMETER during MATCH", (SRC["G18"],),
              T_ROBOT, Measure.EXTENSION, most=L(12), reference=own(T_PERIMETER),
              when=MATCH_WHEN, judged_by=OFF,
              consequences=(tier(give(PEN_FOUL)), tier(give(PEN_RED), if_any=(Trigger.EGREGIOUS,), combine=REP)))
RS("G18", "MUST_NOT", T_ROBOT, "extend more than 12 in. beyond FRAME PERIMETER", [G18_LIM],
   measure="EXTENSION", number=num(None, "12", "in"), object=[T_PERIMETER],
   consequence=("STATED", "FOUL; RED CARD if egregious"), when=MATCH_WHEN)

G19_REQ = req("req.g19", "Don't intentionally detach or leave parts on FIELD", (SRC["G19"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN, allowance=(Allowance.UNINTENDED,),
              consequences=(tier(give(PEN_RED)),))
RS("G19", "MUST_NOT", T_ROBOT, "intentionally detach or leave parts on FIELD", [G19_REQ],
   demand=["JUDGED"], exceptions=[("EXCUSED", "unintended")], consequence=("STATED", "RED CARD"), when=MATCH_WHEN)

G20_REQ = req("req.g20", "Keep BUMPERS intact and legible", (SRC["G20"],), T_BUMPERS, Must.MUST_NOT,
              when=MATCH_WHEN, consequences=(tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT)),))
RS("G20", "MUST_NOT", T_BUMPERS, "detach, expose perimeter, or hide number/color", [G20_REQ],
   demand=["JUDGED"], consequence=("STATED", "DISABLED"), when=MATCH_WHEN)

# G21: PINNING (5 s limit, 6 ft separation or moved 6 ft, 3 s wait)
ACH_PIN_APART = ach("ach.pin-apart", "separated by at least 6 ft from each other", (SRC["G21"],), Actor.ROBOT,
                    Observed(nature=STATE, judged_by=OFF, involves=(opp(T_ROBOT),)))
ACH_PIN_MOVED = ach("ach.pin-moved", "moved 6 ft from where PIN initiated", (SRC["G21"],), Actor.ROBOT,
                    Observed(nature=STATE, judged_by=OFF))
D_PIN_APART = dim("dim.g21-apart", "6 ft separation", (SRC["G21"],), ACH_PIN_APART, Measure.DISTANCE,
                  band(L(6, "ft"), L(6, "ft"), NS, Exactness.EXACT), reference=OTHER)
D_PIN_MOVED = dim("dim.g21-moved", "6 ft travel", (SRC["G21"],), ACH_PIN_MOVED, Measure.TRAVEL,
                  band(L(6, "ft"), L(6, "ft"), NS, Exactness.EXACT))
PIN_CONTACT = touches(T_ROBOT, (OTHER,), via=(anyc(T_ROBOT), P_CELL, T_ARENA_ELEMENTS))
ACH_PINNING = ach("ach.pinning", "PINNING", (SRC["G21"], gloss("PINNING")), Actor.ROBOT,
                  Observed(nature=STATE, judged_by=OFF, involves=(opp(T_ROBOT),),
                           begun_by=(PIN_CONTACT,),
                           pauses=(Pause(on_any=(in_state(ACH_PIN_APART),), resumed_by=(PIN_CONTACT,),
                                         mover=ACT, ends_after=D(3)),
                                   Pause(on_any=(in_state(ACH_PIN_MOVED), in_state(ACH_PIN_MOVED, robot=OTHER)),
                                         resumed_by=(PIN_CONTACT,), mover=NA, ends_after=D(3)))),
                  term="PINNING")
G21_LIM = lim("limit.g21", "PINNING at most 5 s", (SRC["G21"],), ACH_PINNING, Measure.DURATION,
              most=D(5), when=MATCH_WHEN, judged_by=OFF,
              consequences=(tier(give(PEN_FOUL), give(PEN_TECH, times=Every(interval=D(5)))),))
G21_C1_LIM = lim("limit.c1-pin-15s", "PINNING over 15 s escalates to card", (SRC["C1"], SRC["G21"]),
                 ACH_PINNING, Measure.DURATION, most=D(15), when=MATCH_WHEN, judged_by=OFF,
                 consequences=(tier(give(PEN_YELLOW), choice=True), tier(give(PEN_RED), choice=True)))
RS("G21", "MUST_NOT", ACH_PINNING, "PIN opponent for more than 5 s",
   [ACH_PIN_APART, ACH_PIN_MOVED, D_PIN_APART, D_PIN_MOVED, ACH_PINNING, G21_LIM, G21_C1_LIM],
   measure="DURATION", number=num(None, "5", "s"),
   consequence=("STATED", "FOUL plus TECH FOUL every 5 s"), when=MATCH_WHEN)

G22_REQ = req("req.g22", "Don't collude to shut down major parts of game play", (SRC["G22"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN, involves=(own(T_ROBOT),),
              consequences=(tier(give(PEN_TECH), give(PEN_TECH, times=Every(interval=D(5)))),))
RS("G22", "MUST_NOT", T_ROBOT, "collude with partners to isolate major component of play", [G22_REQ],
   demand=["JUDGED"], consequence=("STATED", "TECH FOUL plus TECH FOUL every 5 s"), when=MATCH_WHEN)

G23_REQ = req("req.g23", "Don't damage/inhibit opponent via attaching, tipping, entangling", (SRC["G23"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN, conditions=(touches(T_ROBOT, (opp(T_ROBOT),)),),
              allowance=(Allowance.UNINTENDED,),
              consequences=(tier(give(PEN_TECH), give(PEN_YELLOW)),
                            tier(give(PEN_RED), if_any=(Trigger.OPPONENT_CANNOT_DRIVE,), combine=ADD)))
RS("G23", "MUST_NOT", T_ROBOT, "deliberately damage/inhibit opponent via attaching, tipping, entangling", [G23_REQ],
   demand=["JUDGED"], exceptions=[("EXCUSED", "unintended")],
   consequence=("STATED", "TECH FOUL and YELLOW CARD; RED CARD if incapacitation"), when=MATCH_WHEN)

G24_REQ = req("req.g24", "Stay out of opponent FRAME PERIMETER with extensions", (SRC["G24"],), T_ROBOT_NO_BUMPERS, Must.MUST_NOT,
              when=MATCH_WHEN,
              conditions=(touches(T_ROBOT_NO_BUMPERS, (opp(T_ROBOT),), within=(opp(Z_FRAME_PROJ),)),),
              consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("G24", "MUST_NOT", T_ROBOT_NO_BUMPERS, "initiate contact inside opponent FRAME PERIMETER", [G24_REQ],
   demand=["JUDGED"], object=[Z_FRAME_PROJ], consequence=("STATED", "FOUL per contact"), when=MATCH_WHEN)

ACH_OPP_IMPAIRED = ach("ach.opponent-impaired", "damaged or functionally impaired", (SRC["G25"],), Actor.ROBOT,
                       Observed(nature=STATE, judged_by=OFF))
G25_REQ = req("req.g25", "Don't damage opponents inside their FRAME PERIMETER", (SRC["G25"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN,
              demands=(Causes(change=opp(ACH_OPP_IMPAIRED), within=(opp(Z_FRAME_PROJ),), prevents=False),),
              consequences=(tier(give(PEN_TECH), give(PEN_YELLOW)),))
RS("G25", "MUST_NOT", T_ROBOT, "cause damage inside opponent FRAME PERIMETER", [ACH_OPP_IMPAIRED, G25_REQ],
   demand=["EFFECT"], object=[Z_FRAME_PROJ], consequence=("STATED", "TECH FOUL and YELLOW CARD"), when=MATCH_WHEN)

# G26: field interaction A-G
G26_COST = (tier(give(PEN_HELD), when=(MSTART,)),
            tier(give(PEN_TECH), when=(WMATCH,)),
            tier(give(PEN_YELLOW), when=(WMATCH,), if_any=(Trigger.LONGER_THAN_MOMENTARY, Trigger.REPEATED), combine=ADD),
            tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT), when=(WMATCH,), if_any=(Trigger.OTHER_STATED,),
                 stated="if offense is via a ROBOT and further damage is likely", combine=ADD))
G26_ITEMS = []
for _letter, _act, _excl in (
    ("A", "Grabbing", (P_CELL, own(T_HANDLE), own(T_CONTROL_PANEL))),
    ("B", "Grasping", (P_CELL, own(T_HANDLE), own(T_CONTROL_PANEL))),
    ("C", "Attaching", (P_CELL, own(T_HANDLE), own(T_CONTROL_PANEL), own(T_HOOK_LOOP), own(T_OUTLET), own(T_ETHERNET))),
    ("D", "Deforming", ()),
    ("E", "Becoming Entangled", ()),
    ("F", "Damaging", ()),
):
    _r = req(f"req.g26-{_letter.lower()}", f"G26-{_letter}: {_act} ARENA elements", (SRC["G26"],),
             T_ROBOT, Must.MUST_NOT, excludes=_excl, when=(MSTART, WMATCH),
             conditions=(touches(T_ROBOT, (T_ARENA_ELEMENTS,)),), consequences=G26_COST)
    G26_ITEMS.append(_r)
    S(f"st.g26-{_letter.lower()}-1", "G26", f"{_letter}. {_act}", "MUST_NOT", T_ROBOT, _act.lower(),
      item=_letter, demand=["JUDGED"], object=[T_ARENA_ELEMENTS], rows=[_r],
      consequence=("STATED", "held; TECH FOUL; YELLOW CARD if >momentary/repeated; DISABLED if damage likely"), when=[MSTART, WMATCH])
G26_G = req("req.g26-g", "G26-G: Suspending from ARENA elements", (SRC["G26"],), T_ROBOT, Must.MUST_NOT,
            when=(MSTART, WMATCH),
            demands=(touches(T_ROBOT, (T_ARENA_ELEMENTS,), excludes=(own(T_HANDLE),), support=Support.HANGING),),
            consequences=G26_COST)
G26_ITEMS.append(G26_G)
S("st.g26-g-1", "G26", "G. Suspending from", "MUST_NOT", T_ROBOT, "suspend from", item="G",
  demand=["SUPPORT"], object=[T_ARENA_ELEMENTS], exceptions=[("LEFT_OUT", "HANDLE")], rows=[G26_G],
  consequence=("STATED", "held; TECH FOUL; YELLOW CARD if >momentary/repeated; DISABLED if damage likely"), when=[MSTART, WMATCH])

# ---- Section 8: Game Rules: Humans
H1_REQ = req("req.h1", "Equipment brought/used by DRIVE TEAMS", (SRC["H1"],), T_DRIVE_TEAM, Must.ONLY_THESE,
             when=(MSTART, WMATCH), involves=(own(T_CONSOLE),),
             consequences=(tier(give(PEN_HELD), when=(MSTART,)), tier(give(PEN_YELLOW), when=(WMATCH,))))
RS("H1", "ONLY_THESE", T_DRIVE_TEAM, "bring or use equipment at ARENA", [H1_REQ],
   consequence=("STATED", "held before MATCH; YELLOW CARD during MATCH"), when=[MSTART, WMATCH])

H2_A = req("req.h2-a", "Pre-MATCH crew in ALLIANCE STATION", (SRC["H2"], SEC_4_1_3), T_STATION_CREW, Must.MUST,
           when=START_WHEN, demands=(in_zone(T_STATION_CREW, (own(Z_ALLIANCE_STATION),), ZoneTest.ENTIRELY_IN),),
           consequences=(tier(give(PEN_HELD)),))
H2_B = req("req.h2-b", "Pre-MATCH TECHNICIAN in designated area", (SRC["H2"], SEC_4_1_3), T_TECH, Must.MUST,
           when=START_WHEN, demands=(in_zone(T_TECH, (own(Z_TECH_AREA),), ZoneTest.ENTIRELY_IN),),
           consequences=(tier(give(PEN_HELD)),))
H2_C = req("req.h2-c", "Pre-MATCH DRIVE TEAM not contacting OPERATOR CONSOLE", (SRC["H2"],), T_DRIVE_TEAM, Must.MUST_NOT,
           when=START_WHEN, demands=(touches(T_DRIVE_TEAM, (own(T_CONSOLE),)),),
           consequences=(tier(give(PEN_HELD)),))
RS("H2", "MUST", T_DRIVE_TEAM, "pre-MATCH positions A-C", [H2_A, H2_B, H2_C], demand=["PLACE", "CONTACT"],
   object=[Z_ALLIANCE_STATION, Z_TECH_AREA, T_CONSOLE], consequence=("STATED", "MATCH will not start until corrected"), when=START_WHEN)

H3_REQ = req("req.h3", "Leave POWER CELLS alone before MATCH", (SRC["H3"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=START_WHEN, involves=(P_CELL,), consequences=(tier(give(PEN_HELD)),))
RS("H3", "MUST_NOT", T_DRIVE_TEAM, "rearrange POWER CELLS before MATCH", [H3_REQ], demand=["JUDGED"],
   object=[P_CELL], consequence=("STATED", "MATCH will not start until corrected"), when=START_WHEN)

H4_REQ = req("req.h4", "ROBOT operated only by DRIVERS/HUMAN PLAYERS of that team", (SRC["H4"],), T_ROBOT, Must.ONLY_THESE,
             when=MATCH_WHEN, involves=(own(T_DRIVERS_HPS),), consequences=(tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT)),))
RS("H4", "ONLY_THESE", T_ROBOT, "be operated by", [H4_REQ], object=[T_DRIVERS_HPS],
   consequence=("STATED", "DISABLED"), when=MATCH_WHEN)

H5_CREW = req("req.h5-crew", "No wandering: station crew", (SRC["H5"],), T_STATION_CREW, Must.MUST_NOT,
              when=MATCH_WHEN, demands=(in_zone(T_STATION_CREW, (own(Z_ALLIANCE_STATION),), ZoneTest.NOT_ENTIRELY_IN),),
              allowance=(Allowance.SAFETY, Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL))),
              consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
H5_TECH = req("req.h5-tech", "No wandering: TECHNICIAN", (SRC["H5"],), T_TECH, Must.MUST_NOT,
              when=MATCH_WHEN, demands=(in_zone(T_TECH, (own(Z_TECH_AREA),), ZoneTest.NOT_ENTIRELY_IN),),
              allowance=(Allowance.SAFETY, Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL))),
              consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("H5", "MUST_NOT", T_STATION_CREW, "leave ALLIANCE STATION or TECHNICIAN area", [H5_CREW, H5_TECH],
   demand=["PLACE"], exceptions=[("EXCUSED", "safety or inadvertent, momentary, inconsequential")],
   consequence=("STATED", "FOUL per instance"), when=MATCH_WHEN)

H6_REQ = req("req.h6", "POWER CELLS introduced through LOADING BAYS only", (SRC["H6"],), T_DRIVE_TEAM, Must.ONLY_THESE,
             among=(P_CELL,), involves=(R_LB_CHUTES,), when=TELEOP_WHEN,
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("H6", "ONLY_THESE", T_DRIVE_TEAM, "introduce POWER CELLS", [H6_REQ, R_LB_CHUTES], among=[P_CELL],
   object=[R_LB_CHUTES], consequence=("STATED", "FOUL per POWER CELL"), when=TELEOP_WHEN)

H7_REQ = req("req.h7", "COACHES, no POWER CELLS", (SRC["H7"],), T_COACH, Must.MUST_NOT,
             when=MATCH_WHEN, demands=(touches(T_COACH, (P_CELL,)),),
             allowance=(Allowance.SAFETY,), consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("H7", "MUST_NOT", T_COACH, "touch POWER CELLS during MATCH", [H7_REQ], demand=["CONTACT"],
   object=[P_CELL], exceptions=[("EXCUSED", "safety")], consequence=("STATED", "FOUL per POWER CELL"), when=MATCH_WHEN)

H8_REQ = req("req.h8", "Don't interfere with automated scoring hardware", (SRC["H8"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=ALWAYS_WHEN,
             consequences=(tier(give(PEN_RED, whom=Whom.VIOLATING_ALLIANCE)),))
RS("H8", "MUST_NOT", T_DRIVE_TEAM, "interfere with automated scoring hardware", [H8_REQ], demand=["JUDGED"],
   consequence=("STATED", "RED CARD for the ALLIANCE"), when=ALWAYS_WHEN)

ACH_CELL_IN_STATION = ach("ach.power-cell-in-station", "POWER CELL in ALLIANCE STATION", (SRC["H9"],), Actor.PIECE,
                          Observed(nature=STATE, judged_by=OFF, involves=(P_CELL,),
                                   conditions=(in_zone(P_CELL, (own(Z_ALLIANCE_STATION),), ZoneTest.PARTLY_IN),)))
H9_LIM = lim("limit.h9", "at most 15 POWER CELLS in ALLIANCE STATION", (SRC["H9"],), ACH_CELL_IN_STATION, Measure.COUNT,
             most=C(15), per=(Per.EACH_ALLIANCE,), when=TELEOP_WHEN, judged_by=OFF,
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM_OVER_LIMIT)),))
RS("H9", "MUST_NOT", ACH_CELL_IN_STATION, "have more than 15 POWER CELLS in ALLIANCE STATION",
   [ACH_CELL_IN_STATION, H9_LIM], measure="COUNT", number=num(None, "15", "items"),
   consequence=("STATED", "FOUL per POWER CELL"), when=TELEOP_WHEN)

H10_REQ = req("req.h10", "POWER CELLS stored on LOADING BAY racks", (SRC["H10"],), T_DRIVE_TEAM, Must.MUST,
              when=MATCH_WHEN, involves=(P_CELL, own(T_LB_RACK)),
              consequences=(tier(give(PEN_FOUL)), tier(give(PEN_TECH), if_any=(Trigger.REPEATED,), combine=REP)))
RS("H10", "MUST", T_DRIVE_TEAM, "store POWER CELLS on LOADING BAY racks", [H10_REQ], demand=["JUDGED"],
   object=[T_LB_RACK, P_CELL], consequence=("STATED", "FOUL; TECH FOUL if repeated"), when=MATCH_WHEN)

H14_REQ = req("req.h14", "Don't modify POWER CELLS", (SRC["H14"],), T_DRIVE_TEAM, Must.MUST_NOT,
              when=ALWAYS_WHEN, involves=(P_CELL,), consequences=(tier(give(PEN_RED)),))
RS("H14", "MUST_NOT", T_DRIVE_TEAM, "modify POWER CELLS", [H14_REQ], demand=["JUDGED"],
   object=[P_CELL], exceptions=[("EXCUSED", "temporary deformation to pre-load a ROBOT")],
   consequence=("STATED", "RED CARD"), when=ALWAYS_WHEN)

H15_REQ = req("req.h15", "Don't strike PLAYER STATION plastic windows", (SRC["H15"],), T_DRIVE_TEAM, Must.MUST_NOT,
              when=ALWAYS_WHEN, conditions=(touches(T_DRIVE_TEAM, (anyc(T_PS_WINDOW),)),),
              consequences=(tier(give(PEN_WARN)), tier(give(PEN_YELLOW), if_any=(Trigger.LATER_MATCH,), combine=REP)))
RS("H15", "MUST_NOT", T_DRIVE_TEAM, "strike or hit PLAYER STATION plastic windows", [H15_REQ], demand=["JUDGED"],
   object=[T_PS_WINDOW], consequence=("STATED", "verbal warning; YELLOW CARD in subsequent MATCH"), when=ALWAYS_WHEN)

H16_ITEMS = []
for _letter, _act in (("A", "Climbing"), ("B", "Hanging"), ("C", "Deforming"), ("D", "Damaging")):
    _r = req(f"req.h16-{_letter.lower()}", f"H16-{_letter}: DRIVE TEAMS {_act} ARENA elements", (SRC["H16"],),
             T_DRIVE_TEAM, Must.MUST_NOT, when=(MSTART, WMATCH),
             conditions=(touches(T_DRIVE_TEAM, (T_ARENA_ELEMENTS,)),),
             consequences=(tier(give(PEN_HELD), when=(MSTART,)), tier(give(PEN_TECH), when=(WMATCH,))))
    H16_ITEMS.append(_r)
    S(f"st.h16-{_letter.lower()}-1", "H16", f"{_letter}. {_act}", "MUST_NOT", T_DRIVE_TEAM, _act.lower(),
      item=_letter, demand=["JUDGED"], object=[T_ARENA_ELEMENTS], rows=[_r],
      consequence=("STATED", "held before MATCH; TECH FOUL during MATCH"), when=[MSTART, WMATCH])

# =====================================================================================================================
# Pass 7b. Robot Construction Rules (R1-R10, R12, R17-R33, R36-R93) and Inspection Rules (I1, I3)
# =====================================================================================================================
R_BUILD_RULES: list = []


def reg_build(row):
    R_BUILD_RULES.append(row)
    return row


def RS_item(key, item_label, quote_snippet, modality, subject, act, rows, **kw):
    kw.setdefault("when", [INSPECT])
    kw["item"] = item_label
    return S(f"st.{key.lower()}-{item_label.lower()}-{len([x for x in ST if x['rule'] == key and x.get('item') == item_label]) + 1}",
             key, quote_snippet, modality, subject, act, rows=rows, **kw)


def RS_R(key, modality, subject, act, rows, **kw):
    kw.setdefault("when", [INSPECT])
    return RS(key, modality, subject, act, rows, **kw)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48]


# ---- Section 9.2: Robot Construction & Design (R1-R10, R12)
# READING: R1 minor protrusions (<=1/4 in.) are judged exclusions (bolt heads, fastener ends, weld beads, rivets).
R1_MINOR = thing("thing.r1-minor-protrusions", "minor protrusions", (SRC["R1"],),
                 ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
R1_MINOR_LIM = dim("dim.r1-minor-protrusions", "minor protrusion limit", (SRC["R1"],),
                   R1_MINOR, Measure.LENGTH, band(L(Fraction(1, 4)), L(0), L(Fraction(1, 4))))
R1_REQ = reg_build(req("req.r1", "FRAME PERIMETER in BUMPER ZONE of fixed elements", (SRC["R1"],),
                       T_PERIMETER, Must.MUST, when=(INSPECT,),
                       demands=(in_zone(T_PERIMETER, (own(Z_BUMPER_ZONE),), ZoneTest.ENTIRELY_IN),),
                       excludes=(own(R1_MINOR),), judged_by=INSP))
RS_R("R1", "MUST", T_PERIMETER, "be fixed, non-articulated, and inside BUMPER ZONE", [R1_MINOR, R1_REQ],
     demand=["PLACE"], object=[Z_BUMPER_ZONE], exceptions=[("LEFT_OUT", "minor protrusions <=1/4 in.")])

R2_EXT = reg_build(lim("limit.r2-start-extension", "no extension outside FRAME PERIMETER at start", (SRC["R2"],),
                       T_ROBOT, Measure.EXTENSION, most=L(0), reference=own(T_PERIMETER),
                       excludes=(own(T_BUMPERS), own(R1_MINOR)), when=(MSTART, INSPECT), judged_by=INSP))
RS_R("R2", "MUST_NOT", T_ROBOT, "extend outside FRAME PERIMETER in STARTING CONFIGURATION", [R2_EXT],
     measure="EXTENSION", number=num(None, "0", "in"), object=[T_PERIMETER],
     exceptions=[("LEFT_OUT", "BUMPERS and minor protrusions")], when=[MSTART, INSPECT])

R3_PERIM = reg_build(lim("limit.r3-perimeter", "FRAME PERIMETER at most 120 in.", (SRC["R3"],),
                         T_PERIMETER, Measure.PERIMETER, most=L(120), when=(MSTART, INSPECT), judged_by=INSP))
R3_HEIGHT = reg_build(lim("limit.r3-height", "STARTING CONFIGURATION height at most 45 in.", (SRC["R3"],),
                          T_ROBOT, Measure.HEIGHT, most=L(45), reference=NA,
                          when=(MSTART, INSPECT), judged_by=INSP))
RS_R("R3", "MUST_NOT", T_ROBOT, "exceed 120 in. FRAME PERIMETER or 45 in. height at start", [R3_PERIM, R3_HEIGHT],
     measure="PERIMETER", number=num(None, "120", "in"), when=[MSTART, INSPECT])

# READING: R4 (build/inspection 12 in. extension) and G18 (play 12 in. extension with FOUL/RED CARD) share the
# same bound at different times and costs (patterns same bound).
R4_EXT = reg_build(lim("limit.r4-extension", "extend at most 12 in. beyond FRAME PERIMETER", (SRC["R4"],),
                       T_ROBOT, Measure.EXTENSION, most=L(12), reference=own(T_PERIMETER),
                       when=(INSPECT,), judged_by=INSP))
RS_R("R4", "MUST_NOT", T_ROBOT, "extend more than 12 in. beyond FRAME PERIMETER", [R4_EXT],
     measure="EXTENSION", number=num(None, "12", "in"), object=[T_PERIMETER])

R5_MASS = reg_build(lim("limit.r5-mass", "ROBOT mass at most 125 lb", (SRC["R5"],),
                        T_ROBOT, Measure.MASS, most=M(125),
                        excludes=(own(T_BUMPERS), own(T_BATTERY), own(T_BATT_CONN), own(T_LOC_TAG)),
                        when=(INSPECT, WMATCH), judged_by=INSP))
RS_R("R5", "MUST_NOT", T_ROBOT, "weigh more than 125 lb excluding BUMPERS, battery, connector, tag", [R5_MASS],
     measure="MASS", number=num(None, "125", "lb"),
     exceptions=[("LEFT_OUT", "BUMPERS, ROBOT battery + Anderson connector, location detection tag")],
     when=[INSPECT, WMATCH])

T_TRACTION = thing("thing.traction-devices", "traction devices", (SRC["R6"],), ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
R6_REQ = reg_build(req("req.r6", "Traction devices may not damage ARENA", (SRC["R6"],), T_TRACTION, Must.MUST_NOT,
                       when=(INSPECT,), judged_by=INSP))
RS_R("R6", "MUST_NOT", T_TRACTION, "have surface features that could damage ARENA", [T_TRACTION, R6_REQ], demand=["JUDGED"])

R7_REQ = reg_build(req("req.r7", "Protrusions/surfaces pose no hazards", (SRC["R7"],), T_ROBOT, Must.MUST_NOT,
                       when=(INSPECT,), judged_by=INSP))
RS_R("R7", "MUST_NOT", T_ROBOT, "have protrusions or exposed surfaces posing hazards", [R7_REQ], demand=["JUDGED"])

R8_REQ = reg_build(req("req.r8", "No hazardous materials or unsafe parts", (SRC["R8"],), T_ROBOT, Must.MUST_NOT,
                       when=(INSPECT,), judged_by=INSP))
RS_R("R8", "MUST_NOT", T_ROBOT, "use hazardous materials, be unsafe, or interfere with other ROBOTS", [R8_REQ], demand=["JUDGED"])

R9_REQ = reg_build(req("req.r9", "Allow removal of game pieces/ROBOT when DISABLED", (SRC["R9"],), T_ROBOT, Must.MUST,
                       when=(INSPECT,), judged_by=INSP))
RS_R("R9", "MUST", T_ROBOT, "allow removal of game pieces and ROBOT while DISABLED and powered off", [R9_REQ], demand=["JUDGED"])

T_LUBRICANT = thing("thing.lubricant", "lubricants", (SRC["R10"],), ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
R10_REQ = reg_build(req("req.r10", "Lubricants only for internal friction", (SRC["R10"],), T_LUBRICANT, Must.MUST_NOT,
                        when=(INSPECT,), judged_by=INSP))
RS_R("R10", "MUST_NOT", T_LUBRICANT, "contaminate FIELD or other ROBOTS", [T_LUBRICANT, R10_REQ], demand=["JUDGED"])

# ---- Section 9.4: Budget Constraints & Fabrication Schedule (R11-R15; active in 2020)
# READING: R11 excludes items <$5 USD, current-year KOP items (up to KOP qty), one IMU, FIRST Choice Rockwell sensors,
# and event-provided location detection tags. R13 defines how BOM Fair Market Value (Measure.COST) is calculated.
ACH_KOP_ITEM = ach("ach.kop-item", "current year KOP item", (SRC["R11"], SRC["R12"], SEC_9_1),
                   Actor.PART, Observed(nature=STATE, judged_by=INSP, involves=(T_COMPONENT,)))
ACH_UNDER_5_USD = ach("ach.under-5-usd", "item under $5 USD", (SRC["R11"],),
                      Actor.PART, Observed(nature=STATE, judged_by=INSP, involves=(T_COMPONENT,),
                                           conditions=(meas(T_COMPONENT, Measure.COST, most=Money(5, "USD"),
                                                            per=(Per.EACH_ITEM,), edges=Edges.BREAKS),)))
T_EXEMPT_IMU = thing("thing.exempt-imu", "exempt Inertial Measurement Unit", (SRC["R11"],),
                     ThingKind.ROBOT_PART, ER, C(1), part_of=(T_ROBOT,))
T_ROCKWELL_SENSOR = thing("thing.rockwell-sensor", "FIRST Choice Rockwell Automation sensor", (SRC["R11"],),
                          ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
R11_COST = reg_build(lim("limit.r11-cost", "total ROBOT cost at most $5000 USD", (SRC["R11"], SRC["R13"]),
                         T_ROBOT, Measure.COST, most=Money(5000, "USD"), per=(Per.EACH_ROBOT,),
                         excludes=(own(ACH_UNDER_5_USD), own(ACH_KOP_ITEM), own(T_EXEMPT_IMU), own(T_ROCKWELL_SENSOR), own(T_LOC_TAG)),
                         when=(INSPECT,), judged_by=INSP))
RS_R("R11", "MUST_NOT", T_ROBOT, "exceed $5000 USD total cost of all inspected items",
     [ACH_KOP_ITEM, ACH_UNDER_5_USD, T_EXEMPT_IMU, T_ROCKWELL_SENSOR, R11_COST],
     measure="COST", number=num(None, "5000", "USD"),
     object=[T_LOC_TAG],
     exceptions=[("LEFT_OUT", "items <$5 USD, current year KOP items, one IMU, FIRST Choice Rockwell sensors, location tags")])

R12_COST = reg_build(lim("limit.r12-fmv", "non-KOP item Fair Market Value at most $500 USD", (SRC["R12"], SRC["R13"]),
                         T_COMPONENT, Measure.COST, most=Money(500, "USD"), per=(Per.EACH_ITEM,),
                         excludes=(own(ACH_KOP_ITEM),),
                         when=(INSPECT,), judged_by=INSP))
RS_R("R12", "MUST_NOT", T_COMPONENT, "exceed $500 USD FMV per individual non-KOP item or software", [R12_COST],
     measure="COST", number=num(None, "500", "USD"), object=[ACH_KOP_ITEM])

RS_R("R13", "IS", T_COMPONENT, "BOM cost calculated from unit Fair Market Value (Measure.COST)", [R11_COST, R12_COST])

T_FABRICATED = thing("thing.fabricated-item", "FABRICATED ITEM", (SRC["R14"], SEC_9_1, gloss("FABRICATED ITEM")),
                     ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,), term="FABRICATED ITEM")
# READING: R14 prohibits FABRICATED ITEMS created before Kickoff (exceptions A-E). game_model has no calendar,
# so "created before Kickoff" is judged at inspection.
R14_REQ = reg_build(req("req.r14", "No FABRICATED ITEMS created before Kickoff", (SRC["R14"],),
                        T_ROBOT, Must.MUST_NOT, involves=(own(T_FABRICATED),),
                        excludes=(own(T_CONSOLE), own(T_BUMPERS), own(T_BATTERY)),
                        when=(INSPECT,), judged_by=INSP))
RS_R("R14", "MUST_NOT", T_ROBOT, "use FABRICATED ITEMS created before Kickoff", [T_FABRICATED, R14_REQ],
     demand=["JUDGED"], object=[T_CONSOLE, T_BUMPERS, T_BATTERY],
     exceptions=[("LEFT_OUT", "OPERATOR CONSOLE, BUMPERS, battery assemblies, modified COTS electrical/COTS items per R14 A-E")])

T_PRE_KICKOFF_DESIGN = thing("thing.robot-software-and-designs", "software and mechanical/electrical designs",
                             (SRC["R15"],), ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
ACH_PUBLIC_BEFORE_KICKOFF = ach("ach.source-files-public-before-kickoff", "source files available publicly prior to Kickoff",
                                (SRC["R15"],), Actor.PART,
                                Observed(nature=STATE, judged_by=INSP, involves=(T_PRE_KICKOFF_DESIGN,)))
R15_REQ = reg_build(req("req.r15", "Pre-Kickoff software/designs must be public before Kickoff", (SRC["R15"],),
                        T_ROBOT, Must.MUST_NOT, involves=(own(T_PRE_KICKOFF_DESIGN),),
                        excludes=(own(ACH_PUBLIC_BEFORE_KICKOFF),),
                        when=(INSPECT,), judged_by=INSP))
RS_R("R15", "MUST_NOT", T_ROBOT, "use software or designs created before Kickoff unless public prior to Kickoff",
     [T_PRE_KICKOFF_DESIGN, ACH_PUBLIC_BEFORE_KICKOFF, R15_REQ], demand=["JUDGED"],
     exceptions=[("LEFT_OUT", "source files available publicly prior to Kickoff")])

# ---- Section 9.4: BUMPERS (R17-R26)
R17_REQ = reg_build(req("req.r17", "BUMPERS protect all outside FRAME PERIMETER corners", (SRC["R17"],),
                        T_BUMPERS, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R17", "MUST", T_BUMPERS, "protect all outside corners (>=6 in. each side, within 1/4 in. of corner)", [R17_REQ], demand=["JUDGED"])

# READING: R18 (build/inspection) and G16 (play with FOUL/RED CARD) share the 0-7.5 in. BUMPER ZONE bound (patterns same bound).
R18_TOP = reg_build(lim("limit.r18-top", "BUMPERS top at most 7.5 in. above flat floor", (SRC["R18"],),
                        T_BUMPERS, Measure.TOP_ABOVE, most=L(Fraction(15, 2)), reference=Datum.FLAT_FLOOR,
                        when=(INSPECT,), judged_by=INSP))
R18_BOT = reg_build(lim("limit.r18-bottom", "BUMPERS bottom at least 0 in. above flat floor", (SRC["R18"],),
                        T_BUMPERS, Measure.BOTTOM_ABOVE, least=L(0), reference=Datum.FLAT_FLOOR,
                        when=(INSPECT,), judged_by=INSP))
RS_R("R18", "MUST", T_BUMPERS, "be located entirely within BUMPER ZONE (0 to 7 1/2 in.)", [R18_TOP, R18_BOT],
     measure="TOP_ABOVE", number=num(None, "7 1/2", "in"))

R19_REQ = reg_build(req("req.r19", "BUMPERS must not be articulated", (SRC["R19"],), T_BUMPERS, Must.MUST_NOT,
                        when=(INSPECT,), judged_by=INSP))
RS_R("R19", "MUST_NOT", T_BUMPERS, "be articulated relative to FRAME PERIMETER", [R19_REQ], demand=["JUDGED"])

R20_REQ = reg_build(req("req.r20", "BUMPERS quickly installable and removable", (SRC["R20"],), T_BUMPERS, Must.MUST,
                        when=(INSPECT,), judged_by=INSP))
RS_R("R20", "MUST", T_BUMPERS, "be designed for quick installation and removal", [R20_REQ], demand=["JUDGED"])

R21_REQ = reg_build(req("req.r21", "BUMPERS display Red or Blue alliance color", (SRC["R21"],), T_BUMPERS, Must.MUST,
                        when=(INSPECT,), judged_by=INSP))
RS_R("R21", "MUST", T_BUMPERS, "display Red or Blue with only permitted markings", [R21_REQ], demand=["JUDGED"])

R22_H = reg_build(lim("limit.r22-height", "team number height at least 4 in.", (SRC["R22"],),
                      T_BUMPERS, Measure.HEIGHT, least=L(4), when=(INSPECT,), judged_by=INSP))
R22_REQ = reg_build(req("req.r22-display", "team numbers legible from any angle on BUMPERS", (SRC["R22"],),
                        T_BUMPERS, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R22", "MUST", T_BUMPERS, "display team numbers (>=4 in. tall, >=1/2 in. stroke)", [R22_H, R22_REQ],
     measure="HEIGHT", number=num("4", None, "in"))

R23_MASS = reg_build(lim("limit.r23-mass", "BUMPER set mass at most 15 lb", (SRC["R23"],),
                         T_BUMPERS, Measure.MASS, most=M(15), per=(Per.EACH_ROBOT,), when=(INSPECT,), judged_by=INSP))
RS_R("R23", "MUST_NOT", T_BUMPERS, "weigh more than 15 lb per set including fasteners", [R23_MASS],
     measure="MASS", number=num(None, "15", "lb"))

T_BUMPER_WOOD = thing("thing.bumper-backing", "BUMPER wood backing", (SRC["R24"],), ThingKind.ROBOT_PART, ER, NA, part_of=(T_BUMPERS,))
R24_H = reg_build(lim("limit.r24-height", "BUMPER wood backing height 4.5 to 5.5 in.", (SRC["R24"],),
                      T_BUMPER_WOOD, Measure.HEIGHT, least=L(Fraction(9, 2)), most=L(Fraction(11, 2)),
                      when=(INSPECT,), judged_by=INSP))
R24_TH = reg_build(lim("limit.r24-thickness", "BUMPER wood backing 3/4 in. nominal", (SRC["R24"],),
                       T_BUMPER_WOOD, Measure.THICKNESS, basis=MAKER, least=L(Fraction(3, 4)), most=L(Fraction(3, 4)),
                       when=(INSPECT,), judged_by=INSP))
R24_REQ = reg_build(req("req.r24-construction", "BUMPER construction materials and pool noodles", (SRC["R24"],),
                        T_BUMPERS, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R24", "MUST", T_BUMPERS, "meet backing, pool noodle, and fabric construction requirements",
     [T_BUMPER_WOOD, R24_H, R24_TH, R24_REQ], measure="HEIGHT", number=num("4 1/2", "5 1/2", "in"))

R25_REQ = reg_build(req("req.r25", "BUMPER corners filled with pool noodle", (SRC["R25"],), T_BUMPERS, Must.MUST,
                        when=(INSPECT,), judged_by=INSP))
RS_R("R25", "MUST", T_BUMPERS, "fill corner joints with pool noodle material", [R25_REQ], demand=["JUDGED"])

R26_REQ = reg_build(req("req.r26", "BUMPERS supported by FRAME PERIMETER", (SRC["R26"],), T_BUMPERS, Must.MUST,
                        when=(INSPECT,), judged_by=INSP))
RS_R("R26", "MUST", T_BUMPERS, "be supported by frame (>=1/2 in. at each end, gap <=1/4 in. deep or <=8 in. wide)",
     [R26_REQ], demand=["JUDGED"])

# ---- Section 9.5: Motors & Actuators (R27-R31, Table 9-1, Table 9-2)
T_ACTUATOR = thing("thing.actuator", "motor or actuator", (SRC["R27"], T_9_1), ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
T_MOTOR_LIST = []
_MOTOR_SHORT = {
    21: "PWM COTS servos",
    22: "COTS sensor motors",
}
for _i, _row in enumerate(table_rows("Table 9-1")[1:], 1):
    _name = _row["values"][0]
    _label = _MOTOR_SHORT.get(_i, _name)
    _m = thing(f"thing.motor-{_i}-{slug(_name)}", _label, (SRC["R27"], T_9_1),
               ThingKind.ROBOT_PART, ER, NA, part_of=(T_ACTUATOR,))
    T_MOTOR_LIST.append(_m)
    S(f"st.table-9-1-{_i}", "Table 9-1", _row["quote"], "IS", _m, "permitted actuator", rows=[_m])

R27_ALLOW = reg_build(req("req.r27", "Only Table 9-1 motors and actuators permitted", (SRC["R27"], T_9_1),
                          T_ROBOT, Must.ONLY_THESE, among=(T_ACTUATOR,), involves=tuple(own(m) for m in T_MOTOR_LIST),
                          when=(INSPECT,), judged_by=INSP))
RS_R("R27", "ONLY_THESE", T_ROBOT, "use motors and actuators from Table 9-1", [T_ACTUATOR, R27_ALLOW], among=[T_ACTUATOR])

R28_REQ = reg_build(req("req.r28", "Motors/servos/solenoids not modified except A-D", (SRC["R28"],),
                        T_ACTUATOR, Must.MUST_NOT, when=(INSPECT,), judged_by=INSP))
RS_R("R28", "MUST_NOT", T_ACTUATOR, "modify integral mechanical or electrical system except A-D", [R28_REQ], demand=["JUDGED"])

R29_ALLOW = reg_build(req("req.r29", "Only listed power regulating devices permitted", (SRC["R29"],),
                          T_ROBOT, Must.ONLY_THESE, among=(T_POWER_REG_HOLDER,),
                          involves=(own(T_MOTOR_CTRL), own(T_RELAY_MOD), own(T_PCM)), when=(INSPECT,), judged_by=INSP))
RS_R("R29", "ONLY_THESE", T_ROBOT, "control actuators with listed power regulating devices", [R29_ALLOW], among=[T_POWER_REG_HOLDER])

# Table 9-2 loop (R30): electrical load allotments per power regulating device
R30_ROWS = []
for _i, _row in enumerate(table_rows("Table 9-2")[1:], 1):
    _load_name, _mc_cell, _rel_cell, _pcm_cell = _row["values"]
    _holders = tuple(h for h, c in ((T_MOTOR_CTRL, _mc_cell), (T_RELAY_MOD, _rel_cell), (T_PCM_CH, _pcm_cell))
                     if c.lower().startswith("yes")) or (T_ROBOT,)
    _load = thing(f"thing.load-{_i}-{slug(_load_name)}", _load_name, (SRC["R30"], T_9_2),
                  ThingKind.ROBOT_PART, ER, NA, part_of=_holders)
    _made = [_load]
    if "up to 2 per controller" in _mc_cell.lower():
        _lim = reg_build(lim(f"limit.r30-mc-{_i}", f"R30: <=2 {_load_name[:40]} per Motor Controller", (SRC["R30"], T_9_2),
                             _load, Measure.COUNT, most=C(2), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP))
        _made.append(_lim)
    elif _mc_cell.lower().startswith("no"):
        _req = reg_build(req(f"req.r30-no-mc-{_i}", f"R30: {_load_name[:40]} not on Motor Controller", (SRC["R30"], T_9_2),
                             _load, Must.MUST_NOT, involves=(own(T_MOTOR_CTRL),), when=(INSPECT,), judged_by=INSP))
        _made.append(_req)
    if _pcm_cell.lower().startswith("no"):
        _req = reg_build(req(f"req.r30-no-pcm-{_i}", f"R30: {_load_name[:40]} not on PCM", (SRC["R30"], T_9_2),
                             _load, Must.MUST_NOT, involves=(own(T_PCM),), when=(INSPECT,), judged_by=INSP))
        _made.append(_req)
    elif "1 per channel" in _pcm_cell.lower():
        _lim = reg_build(lim(f"limit.r30-pcm-{_i}", f"R30: <=1 {_load_name[:40]} per PCM channel", (SRC["R30"], T_9_2),
                             _load, Measure.COUNT, most=C(1), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP))
        _made.append(_lim)
    R30_ROWS.extend(_made)
    S(f"st.table-9-2-{_i}", "Table 9-2", _row["quote"], "MUST", _load, "power regulating device allotment",
      demand=["JUDGED"], rows=_made, when=[INSPECT])

R30_DEFAULT = reg_build(lim("limit.r30-default", "1 electrical load per power regulating device unless noted", (SRC["R30"], T_9_2),
                            T_ACTUATOR, Measure.COUNT, most=C(1), per=(Per.EACH_ITEM,), when=(INSPECT,), judged_by=INSP))
RS_R("R30", "MUST", T_POWER_REG_HOLDER, "control electrical loads per Table 9-2 (default 1 per device)", [R30_DEFAULT])

T_SERVO = thing("thing.servo", "servo", (SRC["R31"],), ThingKind.ROBOT_PART, ER, NA, part_of=(T_ACTUATOR,))
R31_REQ = reg_build(req("req.r31", "Servos connected only to roboRIO PWM, Spartan, or REV SPM", (SRC["R31"],),
                        T_SERVO, Must.ONLY_THESE, when=(INSPECT,), judged_by=INSP))
RS_R("R31", "ONLY_THESE", T_SERVO, "connect to roboRIO PWM, WCP Spartan, or REV Servo Power Module", [T_SERVO, R31_REQ])

# ---- Section 9.6: Power Distribution (R32-R33, R36-R56, Table 9-3, Table 9-4)
R32_COUNT = reg_build(lim("limit.r32-count", "exactly 1 ROBOT SLA battery", (SRC["R32"],),
                          T_BATTERY, Measure.COUNT, least=C(1), most=C(1), per=(Per.EACH_ROBOT,), when=(INSPECT,), judged_by=INSP))
R32_VOLT = reg_build(lim("limit.r32-voltage", "ROBOT battery nominal 12V", (SRC["R32"],),
                         T_BATTERY, Measure.VOLTAGE, basis=MAKER, least=Voltage(12, "V"), most=Voltage(12, "V"),
                         when=(INSPECT,), judged_by=INSP))
R32_CHG = reg_build(lim("limit.r32-capacity", "ROBOT battery 17 to 18.2 Ah at 20-hr rate", (SRC["R32"],),
                        T_BATTERY, Measure.CHARGE, basis=MAKER, least=Charge(17, "Ah"), most=Charge(Fraction(91, 5), "Ah"),
                        when=(INSPECT,), judged_by=INSP))
R32_MASS = reg_build(lim("limit.r32-mass", "ROBOT battery nominal 11 to 14.5 lb", (SRC["R32"],),
                         T_BATTERY, Measure.MASS, basis=MAKER, least=M(11), most=M(Fraction(29, 2)),
                         when=(INSPECT,), judged_by=INSP))
RS_R("R32", "MUST", T_BATTERY, "be one 12V 17-18.2Ah rectangular SLA battery (11-14.5 lb)",
     [R32_COUNT, R32_VOLT, R32_CHG, R32_MASS], measure="VOLTAGE", number=num("12", "12", "V"))

T_USB_BATT = thing("thing.usb-battery-pack", "COTS USB battery pack", (SRC["R33"],), ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
R33_EN = reg_build(lim("limit.r33-energy", "USB battery pack at most 100 Wh", (SRC["R33"],),
                       T_USB_BATT, Measure.ENERGY, basis=MAKER, most=Energy(100, "Wh"), when=(INSPECT,), judged_by=INSP))
R33_CUR = reg_build(lim("limit.r33-current", "USB battery pack at most 2.5 A per port", (SRC["R33"],),
                        T_USB_BATT, Measure.CURRENT, basis=MAKER, most=Current(Fraction(5, 2), "A"), when=(INSPECT,), judged_by=INSP))
RS_R("R33", "MUST", T_USB_BATT, "be <=100 Wh, <=2.5 A per port, secured, unmodified cables", [T_USB_BATT, R33_EN, R33_CUR],
     measure="ENERGY", number=num(None, "100", "Wh"))

R36_REQ = reg_build(req("req.r36", "No batteries other than R32 and R33 on ROBOT", (SRC["R36"],),
                        T_ROBOT, Must.MUST_NOT, excludes=(own(T_BATTERY), own(T_USB_BATT)), when=(INSPECT,), judged_by=INSP))
RS_R("R36", "MUST_NOT", T_ROBOT, "carry batteries other than R32 and R33", [R36_REQ], demand=["JUDGED"])

R37_REQ = reg_build(req("req.r37", "ROBOT battery secured in any orientation", (SRC["R37"],),
                        T_BATTERY, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R37", "MUST", T_BATTERY, "be secured so it will not dislodge", [R37_REQ], demand=["JUDGED"])

R38_REQ = reg_build(req("req.r38", "Battery and main breaker terminals insulated", (SRC["R38"],),
                        T_BATTERY, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R38", "MUST", T_BATTERY, "keep electrical terminals fully insulated at all times", [R38_REQ], demand=["JUDGED"])

R39_REQ = reg_build(req("req.r39", "Only listed non-electrical stored energy sources", (SRC["R39"],),
                        T_ROBOT, Must.ONLY_THESE, when=(INSPECT,), judged_by=INSP))
RS_R("R39", "ONLY_THESE", T_ROBOT, "use non-electrical energy sources A-E", [R39_REQ])

T_MAIN_BREAKER = thing("thing.main-breaker", "120A main circuit breaker", (SRC["R40"], SRC["R43"]),
                       ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_MAIN_WIRE = thing("thing.main-power-wire", "main power wiring", (SRC["R40"],), ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
R40_WIRE = reg_build(lim("limit.r40-wire-gauge", "main power wire 6 AWG or larger", (SRC["R40"],),
                         T_MAIN_WIRE, Measure.WIRE_GAUGE, most=WireGauge(6, "AWG"), when=(INSPECT,), judged_by=INSP))
R40_PDP_CNT = reg_build(lim("limit.r40-pdp-count", "exactly 1 PDP", (SRC["R40"],),
                            T_PDP, Measure.COUNT, least=C(1), most=C(1), per=(Per.EACH_ROBOT,), when=(INSPECT,), judged_by=INSP))
RS_R("R40", "MUST", T_MAIN_WIRE, "connect battery, APP SB, 120A breaker, and 1 PDP with >=6 AWG copper",
     [T_MAIN_BREAKER, T_MAIN_WIRE, R40_WIRE, R40_PDP_CNT], measure="WIRE_GAUGE", number=num(None, "6", "AWG"))

R41_REQ = reg_build(req("req.r41", "All circuits sourced from protected PDP WAGO pair", (SRC["R41"],),
                        T_PDP, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R41", "MUST", T_PDP, "source all circuits except R46/R48 from single protected 12VDC WAGO pair", [R41_REQ], demand=["JUDGED"])

R42_RES = reg_build(lim("limit.r42-isolation", "electrical isolation >3 kohm from frame", (SRC["R42"],),
                        T_BATT_CONN, Measure.RESISTANCE, least=Resistance(3, "kohm"), edges=Edges.BREAKS,
                        reference=own(T_ROBOT), when=(INSPECT,), judged_by=INSP))
RS_R("R42", "MUST", T_BATT_CONN, "be electrically isolated (>3 kohm) from ROBOT frame", [R42_RES],
     measure="RESISTANCE", number=num("3", None, "kohm", "BREAKS"))

R43_REQ = reg_build(req("req.r43", "120A breaker accessible from exterior; only 1", (SRC["R43"],),
                        T_MAIN_BREAKER, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R43", "MUST", T_MAIN_BREAKER, "be quickly and safely accessible from exterior (only one 120A breaker)", [R43_REQ], demand=["JUDGED"])

R44_REQ = reg_build(req("req.r44", "PDP, wiring, and breakers visible for Inspection", (SRC["R44"],),
                        T_PDP, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R44", "MUST", T_PDP, "keep PDP, wiring, and circuit breakers visible for Inspection", [R44_REQ], demand=["JUDGED"])

T_CUSTOM_CIRC = thing("thing.custom-circuit", "CUSTOM CIRCUIT", (SRC["R45"], gloss("CUSTOM CIRCUIT")),
                      ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,), term="CUSTOM CIRCUIT")
R45_VOLT = reg_build(lim("limit.r45-voltage", "CUSTOM CIRCUIT voltage at most 24V", (SRC["R45"],),
                         T_CUSTOM_CIRC, Measure.VOLTAGE, most=Voltage(24, "V"), when=(INSPECT,), judged_by=INSP))
RS_R("R45", "MUST_NOT", T_CUSTOM_CIRC, "produce voltages exceeding 24V", [T_CUSTOM_CIRC, R45_VOLT],
     measure="VOLTAGE", number=num(None, "24", "V"))

R46_REQ = reg_build(req("req.r46", "roboRIO powered solely from dedicated PDP terminals", (SRC["R46"],),
                        T_ROBORIO, Must.MUST, involves=(own(T_PDP_ROBORIO_OUT),), when=(INSPECT,), judged_by=INSP))
RS_R("R46", "MUST", T_ROBORIO, "connect power to dedicated PDP terminals with no other load", [R46_REQ], demand=["JUDGED"])

T_RADIO = thing("thing.wireless-bridge", "Wireless Bridge (Radio)", (SRC["R47"], SRC["R58"]),
                ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
R47_REQ = reg_build(req("req.r47", "Wireless Bridge powered solely by VRM 12V 2A output", (SRC["R47"],),
                        T_RADIO, Must.MUST, involves=(own(T_VRM_RADIO_OUT),), when=(INSPECT,), judged_by=INSP))
RS_R("R47", "MUST", T_RADIO, "be supplied directly by VRM 12V 2A output (only load)", [T_RADIO, R47_REQ], demand=["JUDGED"])

R48_REQ = reg_build(req("req.r48", "Radio VRM on dedicated PDP end terminals", (SRC["R48"],),
                        T_VRM, Must.MUST, involves=(own(T_PDP_VRM_OUT),), when=(INSPECT,), judged_by=INSP))
RS_R("R48", "MUST", T_VRM, "connect to designated PDP end terminals (only optional 1 PCM allowed)", [R48_REQ], demand=["JUDGED"])

R49_REQ = reg_build(req("req.r49", "Only one wire per PDP WAGO connector", (SRC["R49"],),
                        T_PDP, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R49", "MUST", T_PDP, "connect only one wire to each WAGO connector", [R49_REQ], demand=["JUDGED"])

# ---- Section 9.7: Circuit Protection & Wiring (R50-R56) — Stage.ALWAYS per SEC_9_7
R50_ALLOW = reg_build(req("req.r50", "Only listed PDP circuit breakers (<=40A) permitted", (SRC["R50"], SEC_9_7),
                          T_BREAKER_CH, Must.ONLY_THESE, when=(ALWAYS,), judged_by=INSP))
R50_MAX = reg_build(lim("limit.r50-max-amps", "PDP circuit breaker rated at most 40A", (SRC["R50"], SEC_9_7),
                        T_BREAKER_CH, Measure.CURRENT, basis=MAKER, most=Current(40, "A"), when=(ALWAYS,), judged_by=INSP))
RS_R("R50", "ONLY_THESE", T_BREAKER_CH, "use Snap Action VB3-A F57 or MX5-A/L <=40A breakers",
     [R50_ALLOW, R50_MAX], measure="CURRENT", number=num(None, "40", "A"), when=[ALWAYS])

R51_REQ = reg_build(req("req.r51", "PDP fuses replaced only with identical values", (SRC["R51"], SEC_9_7),
                        T_PDP, Must.MUST, when=(ALWAYS,), judged_by=INSP))
RS_R("R51", "MUST", T_PDP, "replace fuses only with functionally identical mini blade fuses", [R51_REQ], demand=["JUDGED"], when=[ALWAYS])

# Table 9-3 loop (R52): branch circuit protection requirements
_BRANCH_SHORT = {
    4: "Table 9-1 fans",
    8: "additional VRM or PCM",
}
R52_ROWS = []
for _i, _row in enumerate(table_rows("Table 9-3")[1:], 1):
    _branch, _brk_txt, _qty_txt = _row["values"]
    _b = thing(f"thing.branch-{_i}-{slug(_branch)}", _BRANCH_SHORT.get(_i, _branch), (SRC["R52"], T_9_3, SEC_9_7),
               ThingKind.ROBOT_PART, ER, NA, part_of=(T_BREAKER_CH,))
    _made = [_b]
    _m_amp = re.search(r"(\d+)\s*A", _brk_txt)
    if _m_amp:
        _amps = int(_m_amp.group(1))
        _lim_a = reg_build(lim(f"limit.r52-amps-{_i}", f"R52: {_branch[:40]} breaker {_brk_txt}", (SRC["R52"], T_9_3, SEC_9_7),
                               _b, Measure.CURRENT, basis=MAKER,
                               least=Current(_amps, "A") if "up to" not in _brk_txt.lower() else UNB,
                               most=Current(_amps, "A"), when=(ALWAYS,), judged_by=INSP))
        _made.append(_lim_a)
    if _qty_txt.strip().isdigit():
        _lim_q = reg_build(lim(f"limit.r52-qty-{_i}", f"R52: {_qty_txt} {_branch[:40]} per breaker", (SRC["R52"], T_9_3, SEC_9_7),
                               _b, Measure.COUNT, most=C(int(_qty_txt.strip())), per=(Per.EACH_ITEM,),
                               when=(ALWAYS,), judged_by=INSP))
        _made.append(_lim_q)
    elif "3 total" in _qty_txt.lower():
        _lim_q = reg_build(lim(f"limit.r52-qty-{_i}", "R52: 3 total additional VRM/PCM per breaker", (SRC["R52"], T_9_3, SEC_9_7),
                               _b, Measure.COUNT, most=C(3), per=(Per.EACH_ITEM,), when=(ALWAYS,), judged_by=INSP))
        _made.append(_lim_q)
    R52_ROWS.extend(_made)
    S(f"st.table-9-3-{_i}", "Table 9-3", _row["quote"], "MUST", _b, "branch circuit protection", rows=_made, when=[ALWAYS])

R52_REQ = reg_build(req("req.r52", "Each branch circuit protected by one PDP breaker per Table 9-3", (SRC["R52"], T_9_3, SEC_9_7),
                        T_BREAKER_CH, Must.MUST, when=(ALWAYS,), judged_by=INSP))
RS_R("R52", "MUST", T_BREAKER_CH, "protect each branch circuit with one breaker per Table 9-3", [R52_REQ], demand=["JUDGED"], when=[ALWAYS])

# Table 9-4 loop (R53): minimum wire size
_WIRE_SHORT = {
    7: "5A protected circuit",
    10: "SIGNAL LEVEL circuits",
}
R53_ROWS = []
for _i, _row in enumerate(table_rows("Table 9-4")[1:], 1):
    _app, _awg_txt = _row["values"]
    _w = thing(f"thing.wire-{_i}-{slug(_app)}", _WIRE_SHORT.get(_i, _app), (SRC["R53"], T_9_4, SEC_9_7),
               ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
    _m_awg = re.search(r"(\d+)\s*AWG", _awg_txt)
    _made = [_w]
    if _m_awg:
        _awg = int(_m_awg.group(1))
        _made.append(reg_build(lim(f"limit.r53-awg-{_i}", f"R53: {_app[:40]} wire <= {_awg} AWG", (SRC["R53"], T_9_4, SEC_9_7),
                                   _w, Measure.WIRE_GAUGE, most=WireGauge(_awg, "AWG"), when=(ALWAYS,), judged_by=INSP)))
    R53_ROWS.extend(_made)
    S(f"st.table-9-4-{_i}", "Table 9-4", _row["quote"], "MUST", _w, "minimum wire size", rows=_made, when=[ALWAYS])

R53_REQ = reg_build(req("req.r53", "Circuits wired with appropriately sized insulated copper", (SRC["R53"], T_9_4, SEC_9_7),
                        T_ROBOT, Must.MUST, when=(ALWAYS,), judged_by=INSP))
RS_R("R53", "MUST", T_ROBOT, "wire all circuits per Table 9-4 insulated copper sizes", [R53_REQ], demand=["JUDGED"], when=[ALWAYS])

R54_REQ = reg_build(req("req.r54", "Intermediate wiring elements properly rated", (SRC["R54"], SEC_9_7),
                        T_ROBOT, Must.MUST, when=(ALWAYS,), judged_by=INSP))
RS_R("R54", "MUST", T_ROBOT, "rate all intermediate branch-circuit elements appropriately", [R54_REQ], demand=["JUDGED"], when=[ALWAYS])

R55_REQ = reg_build(req("req.r55", "Constant polarity wiring color-coded", (SRC["R55"], SEC_9_7),
                        T_ROBOT, Must.MUST, when=(ALWAYS,), judged_by=INSP))
RS_R("R55", "MUST", T_ROBOT, "color-code non-SIGNAL LEVEL constant polarity wiring", [R55_REQ], demand=["JUDGED"], when=[ALWAYS])

R56_REQ = reg_build(req("req.r56", "CUSTOM CIRCUITS may not alter power/control pathways", (SRC["R56"], SEC_9_7),
                        T_CUSTOM_CIRC, Must.MUST_NOT, when=(ALWAYS,), judged_by=INSP))
RS_R("R56", "MUST_NOT", T_CUSTOM_CIRC, "alter power pathways between battery, PDP, controllers, actuators", [R56_REQ], demand=["JUDGED"], when=[ALWAYS])

# ---- Section 9.8: Control System & Communications (R57-R73)
R57_CNT = reg_build(lim("limit.r57-count", "exactly 1 roboRIO", (SRC["R57"],),
                        T_ROBORIO, Measure.COUNT, least=C(1), most=C(1), per=(Per.EACH_ROBOT,), when=(INSPECT,), judged_by=INSP))
R57_REQ = reg_build(req("req.r57-image", "roboRIO image FRC_roboRIO_2020_v10 or later", (SRC["R57"],),
                        T_ROBORIO, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R57", "MUST", T_ROBORIO, "control ROBOT via one roboRIO with image FRC_roboRIO_2020_v10+", [R57_CNT, R57_REQ], demand=["JUDGED"])

R58_CNT = reg_build(lim("limit.r58-count", "exactly 1 OpenMesh Wireless Bridge", (SRC["R58"],),
                        T_RADIO, Measure.COUNT, least=C(1), most=C(1), per=(Per.EACH_ROBOT,), when=(INSPECT,), judged_by=INSP))
RS_R("R58", "MUST", T_RADIO, "use one OpenMesh OM5P-AN/AC Wireless Bridge", [R58_CNT],
     measure="COUNT", number=num("1", "1", "items"))

R59_REQ = reg_build(req("req.r59", "roboRIO Ethernet connected to Wireless Bridge 18-24 vPOE port", (SRC["R59"],),
                        T_ROBORIO, Must.MUST, involves=(own(T_RADIO),), when=(INSPECT,), judged_by=INSP))
RS_R("R59", "MUST", T_ROBORIO, "connect Ethernet to Wireless Bridge 18-24 vPOE port", [R59_REQ], demand=["JUDGED"])

R60_BW = reg_build(lim("limit.r60-bandwidth", "ROBOT-console bandwidth at most 4 Mbits/s", (SRC["R60"],),
                       T_RADIO, Measure.DATA_RATE, most=DataRate(4, "Mbit/s"), when=(INSPECT, WMATCH), judged_by=FSYS))
R60_PORTS = reg_build(req("req.r60-ports", "Only listed network ports permitted", (SRC["R60"],),
                          T_RADIO, Must.ONLY_THESE, when=(INSPECT, WMATCH), judged_by=FSYS))
RS_R("R60", "MUST", T_RADIO, "restrict network ports and bandwidth <=4 Mbits/s", [R60_BW, R60_PORTS],
     measure="DATA_RATE", number=num(None, "4", "Mbit/s"), when=[INSPECT, WMATCH])

R61_REQ = reg_build(req("req.r61", "Control system configured with correct team number", (SRC["R61"],),
                        T_ROBORIO, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R61", "MUST", T_ROBORIO, "configure roboRIO, DS, and Wireless Bridge with team number", [R61_REQ], demand=["JUDGED"])

R62_REQ = reg_build(req("req.r62", "All signals originate from OPERATOR CONSOLE via ARENA Ethernet", (SRC["R62"],),
                        T_CONSOLE, Must.MUST, when=(WMATCH,), judged_by=OFF))
RS_R("R62", "MUST", T_CONSOLE, "originate all control signals via ARENA Ethernet network", [R62_REQ], demand=["JUDGED"], when=[WMATCH])

R63_REQ = reg_build(req("req.r63", "No unauthorized wireless communication on ROBOT", (SRC["R63"],),
                        T_ROBOT, Must.MUST_NOT, excludes=(own(T_RADIO), own(T_LOC_TAG)), when=(INSPECT, WMATCH), judged_by=INSP))
RS_R("R63", "MUST_NOT", T_ROBOT, "use wireless communication other than R58, R62, location tags", [R63_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

R64_REQ = reg_build(req("req.r64", "Wireless Bridge diagnostic lights visible", (SRC["R64"],),
                        T_RADIO, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R64", "MUST", T_RADIO, "mount Wireless Bridge with diagnostic lights visible", [R64_REQ], demand=["JUDGED"])

T_RSL = thing("thing.rsl", "ROBOT Signal Light (RSL)", (SRC["R65"],), ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
R65_CNT = reg_build(lim("limit.r65-count", "1 to 2 diagnostic RSLs", (SRC["R65"],),
                        T_RSL, Measure.COUNT, least=C(1), most=C(2), per=(Per.EACH_ROBOT,), when=(INSPECT,), judged_by=INSP))
R65_REQ = reg_build(req("req.r65-mount", "RSL visible at 3 ft, connected to roboRIO RSL, solid jumper", (SRC["R65"],),
                        T_RSL, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R65", "MUST", T_RSL, "use 1-2 RSLs mounted visibly and wired for solid light", [T_RSL, R65_CNT, R65_REQ],
     measure="COUNT", number=num("1", "2", "items"))

R66_REQ = reg_build(req("req.r66", "Control system components not modified except A-O", (SRC["R66"],),
                        T_ROBORIO, Must.MUST_NOT, when=(INSPECT,), judged_by=INSP))
RS_R("R66", "MUST_NOT", T_ROBORIO, "tamper with, modify, or adjust core control system devices except exceptions", [R66_REQ], demand=["JUDGED"])

R67_REQ = reg_build(req("req.r67", "No direct 12VDC or controller output to roboRIO", (SRC["R67"],),
                        T_ROBORIO, Must.MUST_NOT, when=(INSPECT,), judged_by=INSP))
RS_R("R67", "MUST_NOT", T_ROBORIO, "connect 12VDC power, relay, or motor controller output directly to roboRIO", [R67_REQ], demand=["JUDGED"])

R68_REQ = reg_build(req("req.r68", "Relays, servos, PWM controllers driven by roboRIO ports", (SRC["R68"],),
                        T_MOTOR_CTRL, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R68", "MUST", T_MOTOR_CTRL, "connect relay/servo/PWM controllers to corresponding roboRIO or MXP ports", [R68_REQ], demand=["JUDGED"])

R69_REQ = reg_build(req("req.r69", "MXP motor control only directly, passive, or listed active device", (SRC["R69"],),
                        T_MOTOR_CTRL, Must.ONLY_THESE, when=(INSPECT,), judged_by=INSP))
RS_R("R69", "ONLY_THESE", T_MOTOR_CTRL, "connect via MXP directly, passive conductors, or approved active device", [R69_REQ])

R70_REQ = reg_build(req("req.r70", "CAN motor controller via PWM or CAN-bus, not both", (SRC["R70"],),
                        T_MOTOR_CTRL, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R70", "MUST", T_MOTOR_CTRL, "control CAN motor controller via PWM or CAN-bus, not both simultaneously", [R70_REQ], demand=["JUDGED"])

R71_REQ = reg_build(req("req.r71", "PCM controlled via roboRIO CAN-bus", (SRC["R71"],), T_PCM, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R71", "MUST", T_PCM, "be controlled via CAN-bus from roboRIO", [R71_REQ], demand=["JUDGED"])

R72_REQ = reg_build(req("req.r72", "PDP CAN interface connected to roboRIO CAN-bus", (SRC["R72"],), T_PDP, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R72", "MUST", T_PDP, "connect PDP CAN interface to roboRIO CAN-bus", [R72_REQ], demand=["JUDGED"])

R73_REQ = reg_build(req("req.r73", "CAN-bus connected to roboRIO with no interfering device", (SRC["R73"],), T_ROBORIO, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("R73", "MUST", T_ROBORIO, "connect CAN-bus without interfering devices", [R73_REQ], demand=["JUDGED"])

# ---- Section 9.9: Pneumatics (R74-R87) — Stage.ALWAYS per SEC_9_9
T_PNEUM = thing("thing.pneumatic-item", "pneumatic item", (SRC["R74"], SRC["R75"], SEC_9_9), ThingKind.ROBOT_PART, ER, NA, part_of=(T_ROBOT,))
T_COMPRESSOR = thing("thing.compressor", "onboard compressor", (SRC["R79"], SEC_9_9), ThingKind.ROBOT_PART, ER, NA, part_of=(T_PNEUM,))
T_RELIEF = thing("thing.pressure-relief-valve", "pressure relief valve", (SRC["R84"], SEC_9_9), ThingKind.ROBOT_PART, ER, NA, part_of=(T_PNEUM,))
T_REGULATOR = thing("thing.pressure-regulator", "primary pressure regulator", (SRC["R81"], SEC_9_9), ThingKind.ROBOT_PART, ER, NA, part_of=(T_PNEUM,))
T_PNEUM_HIGH = thing("thing.pneumatic-high-side", "high-pressure pneumatic circuit", (SRC["R75"], SRC["R80"], SRC["R82"], SEC_9_9), ThingKind.ROBOT_PART, ER, NA, part_of=(T_PNEUM,))
T_PNEUM_LOW = thing("thing.pneumatic-low-side", "working-pressure pneumatic circuit", (SRC["R75"], SRC["R81"], SEC_9_9), ThingKind.ROBOT_PART, ER, NA, part_of=(T_PNEUM,))

R74_REQ = reg_build(req("req.r74", "No pneumatic parts except explicitly permitted in 9.9", (SRC["R74"], SEC_9_9),
                        T_PNEUM, Must.ONLY_THESE, when=(ALWAYS,), judged_by=INSP))
RS_R("R74", "ONLY_THESE", T_PNEUM, "use only pneumatic parts permitted in section 9.9", [T_PNEUM, R74_REQ], when=[ALWAYS])

R75_HIGH = reg_build(lim("limit.r75-high", "upstream pneumatic items rated >=125 psi", (SRC["R75"], SEC_9_9),
                         T_PNEUM_HIGH, Measure.PRESSURE, basis=MAKER, least=Pressure(125, "psi"), when=(ALWAYS,), judged_by=INSP))
R75_LOW = reg_build(lim("limit.r75-low", "downstream pneumatic items rated >=70 psi", (SRC["R75"], SEC_9_9),
                        T_PNEUM_LOW, Measure.PRESSURE, basis=MAKER, least=Pressure(70, "psi"), when=(ALWAYS,), judged_by=INSP))
RS_R("R75", "MUST", T_PNEUM, "be COTS rated >=125 psi (or >=70 psi downstream of regulator)",
     [T_PNEUM_HIGH, T_PNEUM_LOW, R75_HIGH, R75_LOW], measure="PRESSURE", number=num("125", None, "psi"), when=[ALWAYS])

R76_REQ = reg_build(req("req.r76", "Pneumatic components unaltered except A-E", (SRC["R76"], SEC_9_9),
                        T_PNEUM, Must.MUST_NOT, when=(ALWAYS,), judged_by=INSP))
RS_R("R76", "MUST_NOT", T_PNEUM, "alter pneumatic COMPONENTS except A-E", [R76_REQ], demand=["JUDGED"], when=[ALWAYS])

R77_REQ = reg_build(req("req.r77", "Only listed pneumatic system items A-M permitted", (SRC["R77"], SEC_9_9),
                        T_ROBOT, Must.ONLY_THESE, among=(T_PNEUM,), when=(ALWAYS,), judged_by=INSP))
RS_R("R77", "ONLY_THESE", T_ROBOT, "use pneumatic items listed in R77 A-M", [R77_REQ], among=[T_PNEUM], when=[ALWAYS])

R78_REQ = reg_build(req("req.r78", "Required pneumatic circuit elements A-G if pneumatics used", (SRC["R78"], SEC_9_9),
                        T_PNEUM, Must.MUST, when=(ALWAYS,), judged_by=INSP))
RS_R("R78", "MUST", T_PNEUM, "include compressor, relief valve, pressure switch, vent plug, gauges, regulator", [R78_REQ], demand=["JUDGED"], when=[ALWAYS])

R79_CNT = reg_build(lim("limit.r79-count", "at most 1 onboard compressor", (SRC["R79"], SEC_9_9),
                        T_COMPRESSOR, Measure.COUNT, most=C(1), per=(Per.EACH_ROBOT,), when=(ALWAYS,), judged_by=INSP))
R79_FLOW = reg_build(lim("limit.r79-flow", "compressor nominal flow at most 1.1 cfm at 12VDC", (SRC["R79"], SEC_9_9),
                         T_COMPRESSOR, Measure.FLOW, basis=MAKER, most=Flow(Fraction(11, 10), "cfm"), when=(ALWAYS,), judged_by=INSP))
RS_R("R79", "MUST_NOT", T_COMPRESSOR, "exceed 1 onboard compressor or nominal 1.1 cfm @ 12VDC",
     [T_COMPRESSOR, R79_CNT, R79_FLOW], measure="FLOW", number=num(None, "1.1", "cfm"), when=[ALWAYS])

R80_PRES = reg_build(lim("limit.r80-stored", "stored air pressure at most 120 psi", (SRC["R80"], SEC_9_9),
                         T_PNEUM_HIGH, Measure.PRESSURE, most=Pressure(120, "psi"), when=(ALWAYS,), judged_by=INSP))
RS_R("R80", "MUST_NOT", T_PNEUM_HIGH, "exceed 120 psi stored air pressure or store off-board", [R80_PRES],
     measure="PRESSURE", number=num(None, "120", "psi"), when=[ALWAYS])

R81_PRES = reg_build(lim("limit.r81-working", "working air pressure at most 60 psi", (SRC["R81"], SEC_9_9),
                         T_PNEUM_LOW, Measure.PRESSURE, most=Pressure(60, "psi"), when=(ALWAYS,), judged_by=INSP))
RS_R("R81", "MUST_NOT", T_PNEUM_LOW, "exceed 60 psi working air pressure via primary regulator",
     [T_REGULATOR, R81_PRES], measure="PRESSURE", number=num(None, "60", "psi"), when=[ALWAYS])

R82_REQ = reg_build(req("req.r82", "Only listed items upstream of primary regulator", (SRC["R82"], SEC_9_9),
                        T_PNEUM_HIGH, Must.ONLY_THESE, when=(ALWAYS,), judged_by=INSP))
RS_R("R82", "ONLY_THESE", T_PNEUM_HIGH, "place only listed items in high-pressure circuit upstream of regulator", [R82_REQ], when=[ALWAYS])

R83_REQ = reg_build(req("req.r83", "Visible pressure gauges upstream and downstream of regulator", (SRC["R83"], SEC_9_9),
                        T_PNEUM, Must.MUST, when=(ALWAYS,), judged_by=INSP))
RS_R("R83", "MUST", T_PNEUM, "place visible pressure gauges upstream and downstream of regulator", [R83_REQ], demand=["JUDGED"], when=[ALWAYS])

R84_REL = reg_build(lim("limit.r84-relief", "relief valve set to release at 125 psi", (SRC["R84"], SEC_9_9),
                        T_RELIEF, Measure.PRESSURE, basis=SET, least=Pressure(125, "psi"), most=Pressure(125, "psi"),
                        when=(ALWAYS,), judged_by=INSP))
RS_R("R84", "MUST", T_RELIEF, "attach relief valve rigidly and set to release at 125 psi",
     [T_RELIEF, R84_REL], measure="PRESSURE", number=num("125", "125", "psi"), when=[ALWAYS])

R85_REQ = reg_build(req("req.r85", "Nason SM-2B-115R/443 pressure switch on high side", (SRC["R85"], SEC_9_9),
                        T_PNEUM_HIGH, Must.MUST, when=(ALWAYS,), judged_by=INSP))
RS_R("R85", "MUST", T_PNEUM_HIGH, "use Nason SM-2B-115R/443 pressure switch wired per A-D", [R85_REQ], demand=["JUDGED"], when=[ALWAYS])

R86_REQ = reg_build(req("req.r86", "Pressure vent plug vents all stored pressure and accessible", (SRC["R86"], SEC_9_9),
                        T_PNEUM, Must.MUST, when=(ALWAYS,), judged_by=INSP))
RS_R("R86", "MUST", T_PNEUM, "have visible, accessible manual vent plug relieving all stored pressure", [R86_REQ], demand=["JUDGED"], when=[ALWAYS])

R87_REQ = reg_build(req("req.r87", "Multiple solenoid valve outputs not plumbed together", (SRC["R87"], SEC_9_9),
                        T_PNEUM, Must.MUST_NOT, when=(ALWAYS,), judged_by=INSP))
RS_R("R87", "MUST_NOT", T_PNEUM, "plumb outputs from multiple solenoid valves together", [R87_REQ], demand=["JUDGED"], when=[ALWAYS])

# ---- Section 9.10: Operator Console (R88-R93)
R88_VER = reg_build(lim("limit.r88-ds-version", "Driver Station software revision 20.0 or newer", (SRC["R88"],),
                        T_CONSOLE, Measure.VERSION, least=Version(20, 0), when=(INSPECT, WMATCH), judged_by=INSP))
RS_R("R88", "MUST", T_CONSOLE, "use NI Driver Station software revision 20.0 or newer", [R88_VER],
     measure="VERSION", number=num("20.0", None, "version"), when=[INSPECT, WMATCH])

R89_REQ = reg_build(req("req.r89", "OPERATOR CONSOLE includes visible Driver Station display", (SRC["R89"],),
                        T_CONSOLE, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP))
RS_R("R89", "MUST", T_CONSOLE, "include graphic display showing Driver Station diagnostics", [R89_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

R90_REQ = reg_build(req("req.r90", "DS interfaces with FMS only via PLAYER STATION Ethernet cable", (SRC["R90"],),
                        T_CONSOLE, Must.ONLY_THESE, involves=(own(T_ETHERNET),), when=(WMATCH,), judged_by=OFF))
RS_R("R90", "ONLY_THESE", T_CONSOLE, "interface with FMS via PLAYER STATION Ethernet cable", [R90_REQ], when=[WMATCH])

R91_LEN = reg_build(lim("limit.r91-length", "OPERATOR CONSOLE length at most 60 in.", (SRC["R91"],),
                        T_CONSOLE, Measure.LENGTH, most=L(60), when=(INSPECT, WMATCH), judged_by=INSP))
R91_DEP = reg_build(lim("limit.r91-depth", "OPERATOR CONSOLE depth at most 14 in.", (SRC["R91"],),
                        T_CONSOLE, Measure.DEPTH, most=L(14), when=(INSPECT, WMATCH), judged_by=INSP))
R91_HGT = reg_build(lim("limit.r91-height", "OPERATOR CONSOLE top at most 78 in. above floor", (SRC["R91"],),
                        T_CONSOLE, Measure.TOP_ABOVE, most=L(78), reference=Datum.FLAT_FLOOR, when=(INSPECT, WMATCH), judged_by=INSP))
R91_ATT = reg_build(req("req.r91-attach", "OPERATOR CONSOLE not attached to FIELD except hook-and-loop", (SRC["R91"],),
                        T_CONSOLE, Must.MUST_NOT, excludes=(own(T_HOOK_LOOP),), when=(INSPECT, WMATCH), judged_by=INSP))
RS_R("R91", "MUST_NOT", T_CONSOLE, "exceed 60 in. long, 14 in. deep, 6 ft 6 in. high, or attach to FIELD",
     [R91_LEN, R91_DEP, R91_HGT, R91_ATT], measure="LENGTH", number=num(None, "60", "in"), when=[INSPECT, WMATCH])

R92_REQ = reg_build(req("req.r92", "No unauthorized wireless on OPERATOR CONSOLE", (SRC["R92"],),
                        T_CONSOLE, Must.MUST_NOT, when=(INSPECT, WMATCH), judged_by=INSP))
RS_R("R92", "MUST_NOT", T_CONSOLE, "use wireless communications on OPERATOR CONSOLE", [R92_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

R93_REQ = reg_build(req("req.r93", "OPERATOR CONSOLE safe and non-hazardous", (SRC["R93"],),
                        T_CONSOLE, Must.MUST_NOT, when=(INSPECT, WMATCH), judged_by=INSP))
RS_R("R93", "MUST_NOT", T_CONSOLE, "use hazardous materials or cause unsafe condition", [R93_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

# ---- Section 10: Inspection & Eligibility (I1, I3)
I1_REQ = reg_build(req("req.i1", "ROBOT and MAJOR MECHANISMS built by team", (SRC["I1"],),
                       T_MAJOR_MECH, Must.MUST, when=(INSPECT,), judged_by=INSP))
RS_R("I1", "MUST", T_MAJOR_MECH, "be built by the FIRST Robotics Competition team", [I1_REQ], demand=["JUDGED"])

I3_MASS = reg_build(lim("limit.i3-mass", "total presented ROBOT and mechanisms at most 150 lb", (SRC["I3"],),
                        T_ROBOT, Measure.MASS, most=M(150),
                        excludes=(own(T_CONSOLE), own(T_BUMPERS), own(T_BATTERY), own(T_BATT_CONN), own(T_LOC_TAG)),
                        when=(INSPECT,), judged_by=INSP))
RS_R("I3", "MUST_NOT", T_ROBOT, "exceed 150 lb total presented mass excluding console and R5 exclusions", [I3_MASS],
     measure="MASS", number=num(None, "150", "lb"),
     exceptions=[("LEFT_OUT", "OPERATOR CONSOLE and R5 exclusions")])

# =====================================================================================================================
# Pass 8. Cross-references and costs on many rules
# =====================================================================================================================
# G1-A: at match setup, a robot must comply with all robot construction rules (held until corrected; disabled if not quick fix).
G1_A_COST = CostOnRules(id="cost.g1-a-build-rules", label="G1-A: all robot rules enforced at MATCH start",
                        sources=(SRC["G1"],), rules=tuple(R_BUILD_RULES), consequences=G1_COST)
S("st.g1-a-1", "G1", "A. in compliance with all ROBOT rules, i.e. has passed Inspection", "MUST", T_ROBOT, "comply with all robot rules at MATCH start",
  item="A", rows=[G1_A_COST], consequence=("STATED", "held until corrected; DISABLED if not quick fix"), when=[MSTART])

# Trace helper rows referenced across rules into USES so check_statements UNTRACED = 0.
for _sid, _helpers in (
    ("st.s1-1", [PEN_BARRED]),
    ("st.s4-1", [Z_BOTTOM_CHUTE_OPENING, Z_LB_CHUTE_OPENING]),
    ("st.c1-1", [G21_C1_LIM]),
    ("st.g1-1", [PEN_HELD]),
    ("st.g5-1", [T_ESTOP]),
    ("st.g7-1", [Z_OUTSIDE_FIELD]),
    ("st.g15-a-1", [ACH_ON_SW_G15]),
    ("st.g26-c-1", [T_ETHERNET, T_HOOK_LOOP, T_OUTLET]),
    ("st.h2-1", [PEN_HELD, T_STATION_CREW]),
    ("st.h5-1", [Z_TECH_AREA]),
    ("st.h6-1", [T_DRIVERS_HPS]),
    ("st.h15-1", [PEN_WARN]),
    ("st.r1-1", [T_ROBOT_NO_BUMPERS, R1_MINOR_LIM]),
    ("st.r2-1", [Z_FRAME_PROJ]),
    ("st.r5-1", [T_BATTERY, T_BATT_CONN, T_LOC_TAG]),
    ("st.r18-1", [G16_BOT, G16_TOP, Z_BUMPER_ZONE]),
    ("st.r27-1", T_MOTOR_LIST),
    ("st.r29-1", [T_MOTOR_CTRL, T_PCM, T_POWER_REG_HOLDER, T_RELAY_MOD]),
    ("st.r30-1", [*R30_ROWS, T_MOTOR_CTRL, T_PCM, T_PCM_CH, T_RELAY_MOD]),
    ("st.r40-1", [T_BATT_CONN, T_PDP]),
    ("st.r46-1", [T_PDP_ROBORIO_OUT]),
    ("st.r47-1", [T_VRM, T_VRM_RADIO_OUT]),
    ("st.r48-1", [T_PDP_VRM_OUT]),
    ("st.r52-1", R52_ROWS),
    ("st.r53-1", R53_ROWS),
    ("st.r63-1", [T_LOC_TAG]),
    ("st.r90-1", [T_ETHERNET]),
    ("st.3.3.2-1", [ACH_SW_LEVEL_RANGE]),
    ("st.3.4.1.2-1", [R_LB_CHUTES]),
    ("st.3.5.1-1", [ACH_POS_CTRL, ACH_ROT_CTRL]),
    ("st.4.1.1-1", [G1_PRELOAD]),
    ("st.4.2-1", [ACH_INIT_EXIT]),
    ("st.4.4.4-1", [POST_MATCH]),
    ("st.table-4-1-1", [ACH_ENERGIZED]),
    ("st.table-4-1-box-1", [STG1_CAP, STG2_CAP, STG3_CAP]),
    ("st.table-4-2-1", [ACH_LEVEL, ACH_OPERATIONAL]),
    ("st.table-4-3-yellow-card", [ADD_TEAM]),
    ("st.table-9-1-1", [R27_ALLOW, T_ACTUATOR]),
    ("st.table-9-2-1", [R30_DEFAULT, T_PCM_CH]),
    ("st.table-9-3-1", [R52_REQ]),
    ("st.table-9-4-1", [R53_REQ]),
):
    USES.setdefault(_sid, []).extend(ids(_helpers))

# Section-wide timing sentences (§§9.7 and 9.9 apply at all times at the event).
SID_9_7 = S("st.9.7-1", "9.7", SEC_9_7.quote, "IS", T_BREAKER_CH, "applies at all times", when=[ALWAYS])
SID_9_9 = S("st.9.9-1", "9.9", SEC_9_9.quote, "IS", T_PNEUM, "applies at all times", when=[ALWAYS])
CITING[SID_9_7] = "9.7"
CITING[SID_9_9] = "9.9"

# Section background / descriptive / example paragraphs already read (facts live in the rows above).
for _sec, _snippet in (
    ("3.1", 'The SHIELD GENERATOR is located in the center of ... One (1) Red TRENCH and one (1) Blue TRENCH are l ... One (1) Red POWER PORT and one (1) Blue POWER PO ... One (1) Red LOADING BAY and one (1) Blue LOADING ... The surface of the FIELD is low pile carpet, Sha ... Guardrails form the long edges of the FIELD and ... There are two versions of guardrails and PLAYER'),
    ("3.2", 'FIELD Zones and markings of consequence are desc ... TARGET ZONE: a 4 ft. (~122 cm) wide, 2 ft. 6 in. ... TRENCH RUN: a 4 ft. 7 ½ in. (~141 cm) wide, 18 f'),
    ("3.3.2", 'ALLIANCE colored stack lights on the SHIELD GENE'),
    ("3.4.1.1", 'Each PLAYER STATION contains the following compo ... one (1) Ethernet cable: attaches to the Ethernet ... one (1) 120VAC NEMA 5-15R power outlet: located ... one (1) Emergency Stop (E-Stop) button: located ... one (1) team sign: displays the team number and ... one (1) team LED: indicates ALLIANCE color, ROBO ... o Solid: indicates that the ROBOT is connected a ... o Blinking: indicates that either the Field Mana ... o Off: indicates that the ROBOT is linked and DI ... o Amber LED Solid: the team or FIELD E-stop butt ... one (1) timer (in PLAYER STATION 2): displays th ... FMS hardware and wiring: mostly located below th'),
    ("3.4.1.2", 'There are two (2) low Chutes and three (3) high'),
    ("3.4.1.3", 'The BOTTOM PORT is a 10 in. (~25 cm) tall, 2 ft. ... The OUTER PORT is a regular hexagon that measure ... The INNER PORT is a 1 ft. 1 in. (~33 cm) diamete ... Each POWER PORT releases scored POWER CELLS into ... The POWER PORT features two (2) polycarbonate ba ... Around the OUTER PORT a Phillips Color Kinetics ... A Phillips Color Kinetics LED light string aroun ... CAPACITY Stage 1 nodes ON Stage 2 and 3 nodes ON ... Light strings also indicate other FIELD states a ... Light State Criteria Off Outside of a MATCH: FIE'),
    ("3.5", 'Each ALLIANCE has a TRENCH in their TRENCH RUN t'),
    ("3.5.1", "The CONTROL PANEL is divided into 8 equal size w ... CONTROL PANEL color Cyan Magenta Yellow Black Bl ... A swatch of identical material and colors to tho ... Each CONTROL PANEL has two (2) requirements in o ... ROTATION CONTROL: Rotate CONTROL PANEL at least ... A CONTROL PANEL spun faster than 60 revolutions ... POSITION CONTROL: Rotate CONTROL PANEL so a spec ... Specific details on the format of the data can b ... In the unlikely event that the sensor isn't curr ... Each TRENCH has a yellow stack light to indicate ... Light State SHIELD GENERATOR Stage Criteria Off ... 1 If a color change is detected during the two ("),
    ("4.1.1", 'A. five (5) POWER CELLS in each of the two (2) T ... i. two (2) POWER CELLS are placed on each of the ... ii. three (3) POWER CELLS are placed centered in ... B. five (5) POWER CELLS placed on the BOUNDARIES ... C. five (5) POWER CELLS on the racks in each ALL ... D. each of the three (3) teams may preload up to ... E. remaining POWER CELLS (zero (0) to nine (9) p'),
    ("4.5", 'Upon a rule violation, one or more of the penalt ... See YELLOW and RED CARDS for additional details.'),
    ("4.6", "The intent of the definition of DRIVE TEAM and D ... The definition isn't stricter for two (2) main r ... Role Description Max./ DRIVE TEAM Criteria COACH ... The TECHNICIAN provides teams with a technical r ... location of the ROBOT radio, its power connectio ... location of the roboRIO and understanding of its ... username and password for the OPERATOR CONSOLE ... restarting the Driver Station and Dashboard soft ... changing the bandwidth utilization (e.g. camera ... changing a battery ... charging pneumatics ... While the TECHNICIAN may be the primary technica"),
    ("11.2.1", 'In addition to rule violations explicitly listed ... As noted in Rule Violations and C1, the Head REF ... A YELLOW or RED CARD is indicated by the Head RE ... Once a team receives a YELLOW or RED CARD, its t ... All YELLOW CARDS are cleared in FMS at the concl ... YELLOW and RED CARDS are applied based on the fo ... Time YELLOW or RED CARD earned: MATCH to which C ... Please see examples of the application of YELLOW'),
):
    S(f"st.{_sec}-bg-1", _sec, _snippet, "IS", "", "section description, lights, examples, or event prose", scope="OUT_NOT_A_RULE")

S("st.4.1.2-1", "4.1.2", SEC_4_1_2.quote, "IS", G1_START_ZONE, "ROBOT starting position", rows=[G1_START_ZONE])
S("st.4.1.3-1", "4.1.3", SEC_4_1_3.quote, "IS", Z_TECH_AREA, "DRIVE TEAM starting areas", rows=[Z_TECH_AREA, H2_A, H2_B])
S("st.4.4.1-1", "4.4.1", SEC_4_4_1.quote, "IS", ACH_CELL_BOTTOM, "POWER PORT scoring and 5 s assessment",
  rows=[ACH_CELL_BOTTOM, ACH_CELL_OUTER, ACH_CELL_INNER, AUTO_GRACE, POST_MATCH])
S("st.4.4.2-1", "4.4.2", SEC_4_4_2.quote, "IS", STG1_CAP, "consecutive Stage CAPACITY and ACTIVATION",
  rows=[STG1_CAP, STG1_ACT, CELL_S2, STG2_CAP, STG2_ACT, CELL_S3, STG3_CAP])
S("st.4.4.3-1", "4.4.3", SEC_4_4_3.quote.replace(". Once all three", ". ... Once all three"), "IS", ACH_ENERGIZED, "CONTROL PANEL activation and ENERGIZED",
  rows=[ACH_ROT_CTRL, STG2_ACT, ACH_POS_CTRL, ACH_ENERGIZED])
S("st.9.1-1", "9.1", SEC_9_1.quote, "IS", T_COMPONENT, "ROBOTS are made up of COMPONENTS and MECHANISMS",
  rows=[T_COMPONENT, T_MECHANISM, ACH_KOP_ITEM, T_FABRICATED])
for _sec, _snippet in (
    ("4.1.2", 'If order placement matters to either or both ALL'),
    ("4.4.1", 'ALLIANCES generate energy by scoring POWER CELLS ... If a POWER CELL becomes jammed in the BOTTOM, IN ... Lights on the POWER PORT indicate progress towar'),
    ("4.4.2", 'The SHIELD GENERATOR stores energy generated by ... As the season progresses, the CAPACITY required ... SHIELD GENERATOR lights indicate ACTIVATED Stage'),
    ("4.4.3", 'CONTROL PANELS ACTIVATE SHIELD GENERATOR stages'),
    ("4.4.4", 'ALLIANCES use their GENERATOR SWITCH to earn MAT ... The final assessment of a LEVEL GENERATOR SWITCH'),
    ("9.1", 'The rules listed below explicitly address legal ... There are many reasons for the structure of the ... Another intent of these rules is to have all ene ... Many rules in this section reference Commercial- ... Example 1: A team orders two (2) ROBOT grippers ... Example 2: A team obtains openly available bluep ... Example 3: A team obtains openly available desig ... Example 4: A COTS part that has non-functional l ... Example 5: A team has a COTS single-board proces ... Example 6: A team has a COTS gearbox which has b ... A VENDOR is a legitimate business source for COT ... A. has a Federal Tax Identification number. In c ... B. is not a "wholly owned subsidiary" of a FIRST ... C. must be able to ship any general (i.e., non-F ... D. should maintain sufficient stock or productio ... E. makes their products available to all FIRST R ... The intent of this definition it to be as inclus ... FIRST desires to permit teams to have the broade ... Ideally, chosen VENDORS should have national dis ... A FABRICATED ITEM is any COMPONENT or MECHANISM ... Note that it is possible for an item (typically ... Teams may be asked to provide documentation prov ... Some of these rules make use of English unit req ... Teams should acknowledge the support provided by ... FIRST Robotics Competition can be a full-contact'),
):
    S(f"st.{_sec}-bg-1", _sec, _snippet, "IS", "", "section description, lights, examples, or event prose", scope="OUT_NOT_A_RULE")

# Drawing sources (read_from IMAGE: numbers and short labels only, FE-2020 rev C)
S("st.fe-2020-sheet-3-1", "FE-2020 sheet 3", FE_3.quote, "IS", Z_SECTOR, "drawn zone dimensions",
  read_from="IMAGE", rows=[Z_INIT_LINE, Z_START_LINE, Z_LOADING_ZONE, Z_RENDEZVOUS, Z_SECTOR, Z_TARGET_ZONE, Z_TRENCH_RUN])
S("st.fe-2020-sheet-4-1", "FE-2020 sheet 4", FE_4.quote, "IS", T_SG, "drawn controlled placement dimensions",
  read_from="IMAGE", rows=[T_SG])
S("st.fe-2020-sheet-5-1", "FE-2020 sheet 5", FE_5.quote, "IS", T_FIELD, "drawn reference layout",
  read_from="IMAGE", rows=[T_FIELD])
S("st.fe-2020-02-1", "FE-2020-02", FE_02.quote, "IS", T_GUARDRAIL, "drawn side border and gate assemblies",
  read_from="IMAGE", rows=[T_GUARDRAIL, T_GATE])
S("st.fe-2020-03-1", "FE-2020-03", FE_03.quote, "IS", T_ALLIANCE_WALL, "drawn end wall assemblies",
  read_from="IMAGE", rows=[T_ALLIANCE_WALL])

# ==== END ====
