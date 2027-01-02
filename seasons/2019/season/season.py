"""2019 FIRST Robotics Competition, DESTINATION: DEEP SPACE: the season, described from manual/manual.md only.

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


# =====================================================================================================================
# Pass 3. Sources and scope
# =====================================================================================================================
# READING: issued Blank.NOT_STATED. The official PDF prints no issue date on its cover, running headers/footers,
# or revision table. Kickoff date (Jan 5, 2019, p. 5) and Q&A opening (Jan 9, 2019, p. 9) are not issue dates.
# sha256 identifies the exact edition read. Only section 10 prints a revision mark (V14) in its running footers.
# Location URL may now serve a later edition than the exact copy whose sha256 is recorded.
MANUAL = Document(
    id="doc.manual", label="2019 FRC Game and Season Manual (DESTINATION: DEEP SPACE)", kind=DocKind.MANUAL,
    version="Section 10 V14 (other sections print no revision mark)",
    issued=NS,
    location="https://firstfrc.blob.core.windows.net/frc2019/Manual/2019FRCGameSeasonManual.pdf",
    sha256="5fbf42414e55df6afe995df61c288813504c5da157a8dee379ee4f13c3442c6e",
)

DOC_DRAWING = Document(
    id="doc.fe-00042",
    label="2019 Field Layout and Marking (FE-00042 rev A)",
    kind=DocKind.DRAWING,
    version="FE-00042 rev A (plus FE-00042-02, FE-00042-03 rev A)",
    issued=datetime.date(2019, 1, 8),
    location="https://firstfrc.blob.core.windows.net/frc2019/DrawingPackages/LayoutandMarkingDiagram.pdf",
    sha256="2cd33aa51c5cf0354adaf44ddfa8d9c32a0e87e84dc89578399cced0dcf6968c",
)
FE_3 = Source(
    id="src.fe-00042-sheet-3", label="FE-00042 sheet 3", key="FE-00042 sheet 3",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=3, coverage=Coverage.COVERED,
    quote="(94.3), 18.0",
)
FE_4 = Source(
    id="src.fe-00042-sheet-4", label="FE-00042 sheet 4", key="FE-00042 sheet 4",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=4, coverage=Coverage.COVERED,
    quote="(229.13), (220.25), (201.13), (95.28), (75.68), (68.00), 9.00, 96.00, (133.13), (27.44), 36.13, 69.56, (48.28), (166.57), (172.25), (181.28), (212.80)",
)
FE_5 = Source(
    id="src.fe-00042-sheet-5", label="FE-00042 sheet 5", key="FE-00042 sheet 5",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=5, coverage=Coverage.COVERED,
    quote="(2X 27.00), (2X 11.82), (29.85), 20.45, (21.75), (10.88), (2x 40.50), (2x 21.75), (2X 25.72), (18.35)",
)
FE_02 = Source(
    id="src.fe-00042-02", label="FE-00042-02", key="FE-00042-02",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=6, coverage=Coverage.COVERED,
    quote="FE-00042-02 Side Border: FE-00029 Field Gate, Assembly (2), FE-00047 Gate Plastic Assembly (2)",
)
FE_03 = Source(
    id="src.fe-00042-03", label="FE-00042-03", key="FE-00042-03",
    kind=SourceKind.FIGURE, document=DOC_DRAWING, page=7, coverage=Coverage.COVERED,
    quote="FE-00042-03 End Wall: FE-00001 Drivers Station Support (2), GE-19130 Feeder Station Assembly (1), GE-19155 Loading Station Assembly, Left (1)",
)

OUT_EVENT_RULES = {
    # READING: S2 entering the FIELD between matches (green lights): event rule.
    "S2": "entering the FIELD between matches",
    # READING: S3 entering/exiting FIELD through open gates: event rule.
    "S3": "entering/exiting FIELD through gates",
    # READING: C2 civility at event: event conduct.
    "C2": "civility at the event",
    # READING: C3 encouraging another alliance to throw a match: event conduct.
    "C3": "asking others to throw a match",
    # READING: C4 agreeing to throw a match: event conduct.
    "C4": "agreeing to throw a match",
    # READING: C5 entering only one ROBOT in the season/event: event eligibility.
    "C5": "entering robots at the event",
    # READING: C6 showing up to assigned matches: tournament participation.
    "C6": "match participation",
    # READING: C7 prompt arrival/removal / event schedule delays: event rule.
    "C7": "event delays",
    # READING: C9 addressing the Head REFEREE: event procedure.
    "C9": "addressing the Head REFEREE",
    # READING: C11 producing fabricated items only during pit hours / designated areas: event rule.
    "C11": "working on the robot only in pit hours and designated areas",
    # READING: H11 only current match DRIVE TEAMS in ALLIANCE STATIONS: who may be in areas.
    "H11": "who may be in the ALLIANCE STATIONS",
    # READING: H12 identification buttons and captain identifiers: event identification.
    "H12": "identification badges",
    # READING: H13 restricted-area team members coaching/signaling: event access rule.
    "H13": "restricted-area access conduct",
    # READING: R17 bagging and sealing robot by Stop Build Day: event/schedule procedure.
    "R17": "bag and tag by Stop Build Day",
    # READING: R18 disassembling robot into up to three bags: bag and tag procedure.
    "R18": "bag and tag procedure",
    # READING: R19 re-sealing robot in bag between events: event procedure.
    "R19": "re-bagging between events",
    # READING: R20 hands-off bagged robot between events / outside pit hours: event schedule rule.
    "R20": "hands-off bagged robot and pit hours",
    # READING: R21 Robot Access Period hours before 2-day events: event schedule rule.
    "R21": "Robot Access Period schedule",
    # READING: R22 Lock-up Form check and pit opening before un-bagging: event procedure.
    "R22": "un-bagging at event",
    # READING: R23 Withholding Allowance brought to event at load-in: event logistics/pit spares.
    "R23": "withholding allowance brought to event",
    # READING: R41 battery charger Anderson SB connector: pit charger equipment, not robot.
    "R41": "battery charger connector",
    # READING: R42 battery charger 6A peak charge current: charging in pits, not robot.
    "R42": "battery charging current",
    # READING: I2 pass initial inspection before playing: eligibility.
    "I2": "inspection eligibility",
    # READING: I3 presenting all mechanisms at inspection: inspection procedure.
    "I3": "presenting mechanisms at inspection",
    # READING: I4 re-inspection after changes: inspection procedure.
    "I4": "re-inspection procedure",
    # READING: I5 presenting BOM at inspection: inspection procedure.
    "I5": "presenting BOM at inspection",
    # READING: I6 presenting robot powered off for inspection: inspection procedure.
    "I6": "powered off for inspection",
    # READING: I7 student accompanying robot for inspection: inspection attendance.
    "I7": "inspection attendance",
    # READING: T2 field measurement period restrictions: tournament procedure.
    "T2": "measurement period",
    # READING: T3 requesting timeout with coupon: tournament procedure.
    "T3": "tournament timeouts",
    # READING: T4 timeout / backup team request deadline: tournament procedure.
    "T4": "tournament timeouts and backup teams",
    # READING: T5 buttons on arena floor during Championship playoffs: tournament procedure.
    "T5": "championship arena floor buttons",
}

SRC: dict[str, Source] = {}
for _k, _q in QUOTES.items():
    SRC[_k] = Source(
        id=f"src.{_k.lower()}", label=f"rule {_k}", key=_k, kind=SourceKind.NUMBERED_RULE,
        document=MANUAL, page=_q["page"], quote=_q["text"],
        coverage=Coverage.OUT_EVENT if _k in OUT_EVENT_RULES else Coverage.COVERED,
    )

for _k, _why in OUT_EVENT_RULES.items():
    S(f"st.{_k.lower()}-1", _k, QUOTES[_k]["text"], "IS", "", _why, scope="OUT_EVENT")


def section(key: str, page: int, quote: str, kind: SourceKind = SourceKind.SECTION, ident: str = "") -> Source:
    return Source(id=ident or "src." + re.sub(r"[^a-z0-9.]+", "-", key.lower()).strip("-"),
                  label=key[:100], key=key, kind=kind, document=MANUAL, page=page,
                  quote=quote, coverage=Coverage.COVERED)


def table_rows(caption: str) -> list[dict]:
    return find_table(MANUAL_MD, caption)["rows"]


def table_source(caption: str, key: str) -> Source:
    t = find_table(MANUAL_MD, caption)
    return section(key, t["page"], " ... ".join(r["quote"] for r in t["rows"]), SourceKind.TABLE)


GLOSSARY_ROWS = table_rows("There are no TIMEOUTS")[1:]
GLOSSARY = {r["values"][0]: r for r in GLOSSARY_ROWS}
_GLOSS_CACHE: dict[str, Source] = {}


def gloss(term: str) -> Source:
    if term not in _GLOSS_CACHE:
        r = GLOSSARY[term]
        _GLOSS_CACHE[term] = section(f"Glossary: {term}", r["page"], r["quote"], SourceKind.GLOSSARY,
                                     ident="src.glossary-" + re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-"))
    return _GLOSS_CACHE[term]


SEC_4_1 = section("4.1", 14, "Each FIELD for DESTINATION: DEEP SPACE is a 27 ft. (~823 cm) by 54 ft. (~1646 cm) "
                  "carpeted area bound by and including the inward- and upward-facing surfaces of the guardrails, "
                  "inward-facing surfaces of the ALLIANCE WALLS (except Chute surfaces). It is populated with "
                  "ROCKETS, CARGO SHIPS, HAB PLATFORMS, DEPOTS, and LOADING STATIONS. ... Each ROCKET has six (6) "
                  "BAYS and each CARGO SHIP has eight (8) BAYS. ... Each HAB PLATFORM is a 12 ft. 6½ in. (~382 cm) "
                  "by 7 ft. 11½ in. (~243 cm) assembly ... Guardrails form the long edges of the FIELD and are a "
                  "1 ft. 7 in. (~48 cm) tall system ... There are four (4) gates in the guardrail ... The gate "
                  "passthrough, when open, is 3 ft. 2 in. (~97 cm) wide. ... The total length of the cable "
                  "protector run is 11 ft. 11¾ in (~365 cm). The long cable protector segment is a custom steel "
                  "channel that is ⅞ in. tall, 8 in. wide, and 3 ft. 11⅛ in. long")
SEC_4_2 = section("4.2", 16, "Unless otherwise specified, the tape used to mark lines and zones throughout the FIELD "
                  "is 2-in. (~5cm) 3M™ Premium Matte Cloth (Gaffers) Tape (GT2). ... ALIGNMENT LINE: one of "
                  "thirty-two (32) white gaffers tape marks adhered to the carpet that start 1 ft. 6 in. (~46 cm) "
                  "from the outermost face of the assembly ... ALLIANCE STATION: a 30-ft. (~914 cm) wide by 10-ft. "
                  "(~305 cm) deep infinitely tall volume formed by, and including the ALLIANCE WALL, the edge of the "
                  "carpet, and ALLIANCE colored tape. ... CARGO SHIP LINE: one of two (2) tape lines that extend the "
                  "width of the FIELD and are colinear with the stern of each CARGO SHIP. ... CENTER LINE: an "
                  "unmarked reference line that bisects the length of the FIELD. ... HAB LINE: one (1) of two (2) "
                  "tape lines that extend the width of the FIELD and are colinear with and overlap the bottom of the "
                  "HAB ramp by 1 in. ... HAB ZONE: an infinitely tall volume defined by the guardrail, ALLIANCE WALL, "
                  "and the HAB LINE. The HAB ZONE includes the HAB LINE. ... MIDLINE: a reference line that bisects "
                  "the width of the FIELD and is marked by black tape ... STARTING LINE: one (1) of two (2) lines in "
                  "an ALLIANCE STATION, marked by white tape")
SEC_4_3 = section("4.3", 21, "A ROCKET is a 10 ft. 4 in. (~315 cm) tall assembly placed such that its centerline is "
                  "8 ft. (~244 cm) from the CENTER LINE, and its “front” face is parallel to the guardrail, faces its "
                  "CARGO SHIP, and 2 ft. 3½ in. (~70 cm) from the guardrail. The distance from the front of the "
                  "“front” face to the back of the “back” face is 1 ft. 7⅝ in. (~50 cm). The angle of its sides is "
                  "61¼ degrees. ... Each ROCKET has three (3) levels that collectively reach 7 ft. 10 in. tall "
                  "(~239 cm) and are topped by one (1) nosecone. ... A PORT is one of three (3) 1 ft. 4 in. (~41 cm) "
                  "diameter holes in the “front” face of each ROCKET. The center of the lowest PORT is 2 ft. 3½ in. "
                  "(~70 cm) from the carpet, and the distance between the centers of each PORT is 2 ft. 4 in. (~71 cm). "
                  "... A ROCKET HATCH is one (1) of three (3) 2 ft. 1 in. (~64 cm) tall by 1 ft. 4½ in. (~42 cm) "
                  "wide cutouts on each side of a ROCKET. The center of the lowest cutout is 1 ft. 7 in. (~48 cm) "
                  "from the carpet.")
SEC_4_4 = section("4.4", 23, "Each CARGO SHIP is a 7-ft. 11¾-in. (~243 cm) long, 4-ft. 7¾ in. (~142 cm) wide, and "
                  "4 ft. (~122 cm) tall (excluding its fin) assembly with eight (8) BAYS, three (3) on each side and "
                  "two (2) on the front (the front faces its ALLIANCE WALL). CARGO SHIPS are placed back-to-back, "
                  "9 in. (~23 cm) from the middle of the FIELD and centered on the MIDLINE. ... Each CARGO SHIP has "
                  "an 8 in. (~20 cm) tall recess around the bottom.")
SEC_4_5 = section("4.5", 27, "The HAB PLATFORM consists of a ramp, four (4) decks at three levels, the ALLIANCE "
                  "colored tape that traces the intersection of the ramp and the carpet, and all relevant supporting "
                  "structure. ... The Level 1 deck is 3 in. (~8 cm) high by 10 ft. 8 in. (~325 cm) long by 3 ft. "
                  "(~91 cm) deep. The ramps are 11½ in. (~29 cm) long with a 15-degree angle. ... Each Level 2 deck "
                  "is 3 ft. 4 in. (~102 cm) wide by 4 ft. (~122 cm) deep. Level 2 is 6 in. (~15 cm) higher than the "
                  "deck of Level 1. ... The Level 3 deck is 4 ft. (~122 cm) wide by 4 ft. (~122 cm) deep. Level 3 is "
                  "1 ft. 1 in. (~33 cm) higher than Level 2.")
SEC_4_6 = section("4.6", 28, "A DEPOT is an area used to stage CARGO at the start of the MATCH per the Setup section. "
                  "Each DEPOT is bounded by, but does not include, its ALLIANCE’s HAB PLATFORM, ALLIANCE WALL, and "
                  "rails and its inside dimensions are 1 ft. 9¾ in. (~55 cm) wide by 3 ft. 7⅝ in. (~111 cm) deep. A "
                  "rail is a 1⅛-in. (~3 cm) tall and 3-in. (~8 cm) wide steel barrier")
SEC_4_7 = section("4.7", 28, "The SANDSTORM is installed above each ALLIANCE WALL. The SANDSTORM is an assembly that "
                  "features three (3) shutters, each directly above a PLAYER STATION. Each shutter consists of a "
                  "4 ft. 6 in. (~137 cm) tall by 5 ft. 8 in. (~173 cm) wide black out material")
SEC_4_8_1 = section("4.8.1", 29, "The ALLIANCE WALL is a 6-ft. 6-in. (~198 cm) tall structure that separates ROBOTS "
                    "from DRIVE TEAMS (except the TECHNICIAN) and consists of three (3) PLAYER STATIONS, and two (2) "
                    "LOADING STATIONS.")
SEC_4_8_1_1 = section("4.8.1.1", 30, "A PLAYER STATION is one (1) of three (3) assigned positions in an ALLIANCE WALL "
                      "from where a DRIVE TEAM operates their ROBOT. Each PLAYER STATION is made from a 3 ft. (~91 cm) "
                      "tall diamond plate base topped with a 3 ft. 6 in. (~107 cm) tall transparent plastic sheet and "
                      "a top rail. ... The shelf is 5 ft. 9 in. (~175 cm) wide and 1 ft. ¼ in. (~31 cm) deep.")
SEC_4_8_1_2 = section("4.8.1.2", 32, "A LOADING STATION is a FIELD assembly that allows HUMAN PLAYERS to feed GAME "
                      "PIECES to ROBOTS. ... HATCH PANELS placed from the ALLIANCE STATION in the round hole drop down "
                      "onto pins on the FIELD-side of the wall, and rest vertically such that the center of the HATCH "
                      "PANEL is 1 ft. 7 in. (~48 cm) above the carpet. ... A CARGO dropped in to the chute falls out "
                      "the FIELD side of the LOADING STATION through a 1 ft. 2¼ in. (~36 cm) long square hole "
                      "3 ft. 1 in. (~94 cm) from the carpet. Each station has an 8 in. (~20 cm) tall by 3 ft. 9½ in. "
                      "(~116 cm) wide by 5⅛ in. (~13 cm) deep recess at the bottom")
SEC_4_8_2 = section("4.8.2", 32, "A HATCH PANEL Holder is a 1 ft 10 in. (~56 cm) long by 1 ft 7 in. (~48 cm) wide by "
                    "10 in. (~25 cm) tall HDPE rack ... A CARGO Holder is a 6 ft 8 in. (~203 cm) long by 1 ft (~30 cm) "
                    "wide by 2 in. (~5 cm) tall PVC rectangle")
SEC_4_9_1 = section("4.9.1", 33, "Each CARGO is an orange 13-in. (~33 cm) ±½ in. (~1.2 cm) diameter rubber playground "
                    "ball with a FIRST logo as shown in Figure 4-30.")
SEC_4_9_2 = section("4.9.2", 34, "Each HATCH PANEL is a circular 3/16-in. (~5 mm) thick polycarbonate toroid. The "
                    "outside diameter of the toroid is 19 in. (~48 cm) and the diameter of the hole centered in the "
                    "toroid is 6 in. (~15 cm).")
SEC_4_10 = section("4.10", 34, "Vision targets are located on the ROCKETS, CARGO SHIPS, and LOADING STATIONS ... "
                   "A vision target is a pair of 5½ in. (~14 cm) long by 2 in. (~5 cm) wide strips of 3M 8830 "
                   "Scotchlite Reflective Material.")
SEC_4_11 = section("4.11", 35, "Once connected to FMS, the only open ports available are described in Table 4-1. ... "
                   "MATCH start (T-minus 150s) ... SANDSTORM PERIOD ends (T-minus 135s) ... End game warning "
                   "(T-minus 30s) ... End game (T-minus 20s) ... MATCH End (T-minus 0s)")
SEC_5 = section("5", 39, "During each DESTINATION: DEEP SPACE Presented By The Boeing Company MATCH, two (2) ALLIANCES "
                "(an ALLIANCE is a cooperative of up to four (4) FIRST Robotics Competition teams) play MATCHES, setup "
                "and executed per the details described below.")
SEC_5_1_1 = section("5.1.1", 39, "Twenty-four (24) of each GAME PIECE are staged on each side of the ARENA for each "
                    "MATCH as follows: A. one (1) HATCH PANEL is loaded in each of the two (2) LOADING STATIONS, "
                    "B. six (6) CARGO are staged in each of the two (2) DEPOTS, C. each of the three (3) teams may "
                    "preload one (1) HATCH PANEL or one (1) CARGO in their ROBOT such that it is fully supported by "
                    "that ROBOT, and D. remaining HATCH PANELS (quantity 19-22, depending on decisions made in C) and "
                    "CARGO (quantity 9-12, depending on decisions made in C) are staged in the corresponding ALLIANCE "
                    "STATIONS ... E. One (1) CARGO is staged in each of the two (2) ALLIANCE WALL-facing CARGO SHIP "
                    "BAYS F. Each team must prepopulate one (1) CARGO or one (1) Null HATCH PANEL ... in each of their "
                    "two (2) designated CARGO SHIP BAYS")
SEC_5_1_2 = section("5.1.2", 40, "Teams stage their ROBOT on their HAB PLATFORM such that it is fully and only "
                    "supported by HAB PLATFORM Levels 1 or 2.")
SEC_5_1_3 = section("5.1.3", 41, "DRIVERS, COACHES, and HUMAN PLAYERS stage between the STARTING LINES in their "
                    "ALLIANCE STATION. TECHNICIANS stage in the event-designated area near the FIELD.")
SEC_5_2 = section("5.2", 41, "The SANDSTORM PERIOD is a fifteen (15) second period at the start of each MATCH "
                  "(T-minus 150s to T-minus 135s), during which the PLAYER STATION is blocked by the SANDSTORM. Teams "
                  "have the option of their ROBOTS operating autonomously, driving blind, or using visual feedback "
                  "provided by the ROBOT to navigate the FIELD.")
SEC_5_3 = section("5.3", 41, "Except for the SANDSTORM bonuses, scores are based on the state of the FIELD when the "
                  "ARENA timer displays zero. However, if GAME PIECES are in motion when the ARENA timer displays "
                  "zero (0), GAME PIECE scores are assessed once they come to rest. Additionally, if a ROBOT is in "
                  "motion when the ARENA timer displays zero (0) or moves immediately after becoming DISABLED, its "
                  "score is evaluated five (5) seconds after the ARENA timer displays zero (0). ... "
                  "An ALLIANCE can earn up to four (4) Ranking Points (RP) "
                  "per Qualification MATCH, as described in Table 5-1. There are no RP, or comparable point bonuses, "
                  "in Playoff MATCHES.")
SEC_5_4 = section("5.4", 42, "Upon a rule violation, one or more of the penalties listed in Table 5-2 will be "
                  "assessed. ... Several rule violations escalate if the REFEREE determines an action was “strategic.” "
                  "... Some rule violations escalate if the REFEREE determines an action was “repeated.” While there’s "
                  "no official FIRST Robotics Competition definition of repeated, it’s meant to apply to rule "
                  "violations that occur more than once within a MATCH.")
SEC_5_5 = section("5.5", 43, "A DRIVE TEAM is a set of up to five (5) people from the same FIRST Robotics Competition "
                  "team responsible for team performance for a specific MATCH. There are four (4) specific roles on a "
                  "DRIVE TEAM which ALLIANCES can use to assist ROBOTS with DESTINATION: DEEP SPACE.")
SEC_10_7 = section("10.7", 85, "In order to maintain safety, the rules in this section apply at all times while at the "
                   "event, not just while the ROBOT is on the FIELD for MATCHES.")
SEC_10_9 = section("10.9", 95, "In order to maintain safety, the rules in this section apply at all times while at the "
                   "event, not just while the ROBOT is on the FIELD for MATCHES.")
SEC_12_2_1 = section("12.2.1", 106, "YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically "
                     "converted to a RED CARD. A team is issued a RED CARD for any subsequent incident in which they "
                     "receive an additional YELLOW CARD, including earning a second YELLOW CARD during a single MATCH. "
                     "... During the Playoff MATCHES, a team receives a YELLOW or RED CARD for their entire ALLIANCE. "
                     "If two (2) YELLOW CARDS are accrued by an ALLIANCE, the entire ALLIANCE is issued a RED CARD. A "
                     "RED CARD results in zero (0) points for that MATCH, and the ALLIANCE loses the MATCH.")

T_4_1 = table_source("Table 4-1", "Table 4-1")
T_5_1 = table_source("Table 5-1", "Table 5-1")
T_5_2 = table_source("Table 5-2", "Table 5-2")
T_5_3 = table_source("Table 5-3", "Table 5-3")
T_10_1 = table_source("Table 10-1", "Table 10-1")
T_10_2 = table_source("Table 10-2", "Table 10-2")
T_10_3 = table_source("Table 10-3", "Table 10-3")
T_10_4 = table_source("Table 10-4", "Table 10-4")

# =====================================================================================================================
# Pass 4. Clock and penalties
# =====================================================================================================================
# READING: Game.name="DESTINATION: DEEP SPACE" from §5 p. 39 ("During each DESTINATION: DEEP SPACE Presented By The
# Boeing Company MATCH"), presenting sponsor dropped. Game.year=2019 from cover ("2019 GAME MANUAL").
# READING: Game.momentary_under=Duration(3), Game.continuous_over=Duration(10): the 2019 manual uses "momentary" in
# S6, G4, H6, H9 without stating a numeric threshold and never defines continuous cadence; game_model requires Duration
# values for both fields.
GAME = Game(id="game", label="MATCH", sources=(SEC_5, SEC_5_2, SEC_4_11, SEC_5_4, gloss("MATCH")),
            alliances=C(2), robots_per_alliance=C(3), teams_per_alliance=C(4),
            match_end=I(150), momentary_under=D(3), continuous_over=D(10),
            evidence_cutoff=NS, year=2019, name="DESTINATION: DEEP SPACE")

# READING: SANDSTORM PERIOD (0..15 s) allows autonomous, blind driving, or camera-assisted driving (§5.2), so
# Control.DRIVER_OPERATED is permitted from match start.
SANDSTORM = Period(id="period.sandstorm", label="SANDSTORM PERIOD", sources=(SEC_5_2, SEC_4_11, gloss("SANDSTORM PERIOD")),
                   kind=PeriodKind.PHASE, start=I(0), end=I(15), control=Control.DRIVER_OPERATED)
TELEOP = Period(id="period.teleop", label="TELEOP", sources=(SEC_4_11, gloss("MATCH")),
                kind=PeriodKind.PHASE, start=I(15), end=I(150), control=Control.DRIVER_OPERATED)
LAST_30S = Period(id="period.last-30s", label="last 30 seconds", sources=(SEC_4_11, SRC["G13"]),
                  kind=PeriodKind.WINDOW, start=I(120), end=I(150), control=NA)
LAST_20S = Period(id="period.last-20s", label="last 20 seconds", sources=(SEC_4_11, SRC["G16"]),
                  kind=PeriodKind.WINDOW, start=I(130), end=I(150), control=NA)
POST_MATCH = Period(id="period.post-match-5s", label="5 s after timer displays 0", sources=(SEC_5_3,),
                    kind=PeriodKind.WINDOW, start=I(150), end=I(155), control=NA)
PLAY = (SANDSTORM, TELEOP)

PEN_FOUL = Penalty(id="pen.foul", label="FOUL", sources=(T_5_2, gloss("FOUL")),
                   term="FOUL", points_to_opponent=P(3), effect=PenaltyEffect.POINTS_TO_OPPONENT)
PEN_TECH = Penalty(id="pen.tech-foul", label="TECH FOUL", sources=(T_5_2, gloss("TECH FOUL")),
                   term="TECH FOUL", points_to_opponent=P(10), effect=PenaltyEffect.POINTS_TO_OPPONENT)
PEN_YELLOW = Penalty(id="pen.yellow-card", label="YELLOW CARD", sources=(T_5_2, gloss("YELLOW CARD")),
                     term="YELLOW CARD", points_to_opponent=P(0), effect=PenaltyEffect.WARNING)
PEN_RED = Penalty(id="pen.red-card", label="RED CARD", sources=(T_5_2, gloss("RED CARD")),
                  term="RED CARD", points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED)
PEN_DISABLED = Penalty(id="pen.disabled", label="DISABLED", sources=(T_5_2, gloss("DISABLED")),
                       term="DISABLED", points_to_opponent=P(0), effect=PenaltyEffect.DISABLED)
PEN_DQ = Penalty(id="pen.disqualified", label="DISQUALIFIED", sources=(T_5_2, gloss("DISQUALIFIED")),
                 term="DISQUALIFIED", points_to_opponent=P(0), effect=PenaltyEffect.DISQUALIFIED)
PEN_WARN = Penalty(id="pen.verbal-warning", label="verbal warning", sources=(SRC["H16"],),
                   term=NS, points_to_opponent=P(0), effect=PenaltyEffect.WARNING)
PEN_HELD = Penalty(id="pen.match-held", label="MATCH will not start until corrected", sources=(SRC["G1"], SRC["H2"]),
                   term=NS, points_to_opponent=P(0), effect=PenaltyEffect.MATCH_HELD)
PEN_BARRED = Penalty(id="pen.not-allowed", label="not allowed to participate", sources=(SRC["S1"],),
                     term=NS, points_to_opponent=P(0), effect=PenaltyEffect.BARRED)

ADD_TEAM = AddsUp(id="addsup.qual-two-yellow", label="second YELLOW CARD to a team in Qualification",
                  sources=(SEC_12_2_1, T_5_2), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED,
                  per=Per.EACH_TEAM, levels=QUAL)
ADD_ALLIANCE = AddsUp(id="addsup.playoff-two-yellow", label="two YELLOW CARDS to an ALLIANCE in Playoffs",
                      sources=(SEC_12_2_1,), penalty=PEN_YELLOW, count=C(2), becomes=PEN_RED,
                      per=Per.EACH_ALLIANCE, levels=PLAYOFF)

S("st.5-1", "5", "two (2) ALLIANCES (an ALLIANCE is a cooperative of up to four (4) FIRST® Robotics Competition teams) play MATCHES",
  "IS", GAME, "play", measure="COUNT", number=num("2", "2", "items"), rows=[GAME])
S("st.5.2-1", "5.2", "The SANDSTORM PERIOD is a fifteen (15) second period at the start of each MATCH (T-minus 150s to T-minus 135s)",
  "IS", SANDSTORM, "consists of", measure="DURATION", number=num("15", "15", "s"), rows=[SANDSTORM, GAME])
S("st.4.11-1", "4.11", "MATCH start (T-minus 150s) ... SANDSTORM PERIOD ends (T-minus 135s) ... End game warning (T-minus 30s) ... End game (T-minus 20s) ... MATCH End (T-minus 0s)",
  "IS", TELEOP, "match milestones", rows=[TELEOP, LAST_30S, LAST_20S])
S("st.5.4-1", "5.4", "it’s meant to apply to rule violations that occur more than once within a MATCH.",
  "IS", "Trigger.REPEATED", "repeated", rows=["Trigger.REPEATED"])
S("st.12.2.1-1", "12.2.1", "a second YELLOW CARD is automatically converted to a RED CARD.",
  "IS", ADD_TEAM, "converts", object=[PEN_YELLOW, PEN_RED], rows=[ADD_TEAM])
S("st.12.2.1-2", "12.2.1", "If two (2) YELLOW CARDS are accrued by an ALLIANCE, the entire ALLIANCE is issued a RED CARD.",
  "IS", ADD_ALLIANCE, "converts", object=[PEN_YELLOW, PEN_RED], conditions=[("MATCH_LEVEL", "During the Playoff MATCHES")], rows=[ADD_ALLIANCE])
for _pn, _row in (("FOUL", PEN_FOUL), ("TECH FOUL", PEN_TECH), ("YELLOW CARD", PEN_YELLOW),
                  ("RED CARD", PEN_RED), ("DISABLED", PEN_DISABLED), ("DISQUALIFIED", PEN_DQ)):
    _tr = next(r for r in table_rows("Table 5-2")[1:] if r["values"][0] == _pn)
    S(f"st.table-5-2-{_pn.lower().replace(' ', '-')}", "Table 5-2", _tr["quote"], "IS", _row, "is", rows=[_row])

# =====================================================================================================================
# Pass 5. Named things, zones, pieces, holders, dimensions, supplies, routes, NotStated
# =====================================================================================================================
SH = Belonging.SHARED
EA = Belonging.EACH_ALLIANCE
ET = Belonging.EACH_TEAM
ER = Belonging.EACH_ROBOT

T_FIELD = thing("thing.field", "FIELD", (SEC_4_1, gloss("FIELD"), FE_3), ThingKind.FIELD, SH, term="FIELD")
T_CARPET = thing("thing.carpet", "carpet", (SEC_4_1,), ThingKind.FIXED_STRUCTURE, SH, part_of=(T_FIELD,))
T_GUARDRAIL = thing("thing.guardrail", "guardrail", (SEC_4_1, FE_02), ThingKind.FIXED_STRUCTURE, SH, copies=C(2), part_of=(T_FIELD,))
T_GATE = thing("thing.gate", "gate", (SEC_4_1, FE_02), ThingKind.MOVING_STRUCTURE, SH, copies=C(4), part_of=(T_GUARDRAIL,))
T_CABLE_PROT = thing("thing.cable-protector", "cable protector", (SEC_4_1,), ThingKind.FIXED_STRUCTURE, SH, part_of=(T_FIELD,), term="Cable Protector")

T_ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", (SEC_4_8_1, gloss("ALLIANCE WALL"), FE_03),
                        ThingKind.FIXED_STRUCTURE, EA, part_of=(T_FIELD,), term="ALLIANCE WALL")
T_PLAYER_STATION = thing("thing.player-station", "PLAYER STATION", (SEC_4_8_1_1, gloss("PLAYER STATION")),
                         ThingKind.FIXED_STRUCTURE, ET, part_of=(T_ALLIANCE_WALL,), term="PLAYER STATION")
T_PS_WINDOW = thing("thing.player-station-window", "PLAYER STATION plastic window", (SEC_4_8_1_1, SRC["H16"]),
                    ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PLAYER_STATION,))
T_PS_SHELF = thing("thing.player-station-shelf", "PLAYER STATION shelf", (SEC_4_8_1_1,),
                   ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PLAYER_STATION,))
T_HOOK_LOOP = thing("thing.player-station-hook-loop", "PLAYER STATION hook-and-loop tape", (SEC_4_8_1_1, SRC["G15"]),
                    ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PS_SHELF,))
T_ETHERNET = thing("thing.player-station-ethernet", "Ethernet cable", (SEC_4_8_1_1, SRC["G15"], SRC["R97"]),
                   ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PLAYER_STATION,))
T_OUTLET = thing("thing.player-station-outlet", "120VAC power outlet", (SEC_4_8_1_1, SRC["G15"]),
                 ThingKind.FIXED_STRUCTURE, ET, part_of=(T_PLAYER_STATION,))
T_SANDSTORM = thing("thing.sandstorm", "SANDSTORM", (SEC_4_7, gloss("SANDSTORM")),
                    ThingKind.MOVING_STRUCTURE, EA, part_of=(T_ALLIANCE_WALL,), term="SANDSTORM")
T_LOADING_STATION = thing("thing.loading-station", "LOADING STATION", (SEC_4_8_1_2, gloss("LOADING STATION")),
                          ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_ALLIANCE_WALL,), term="LOADING STATION")
T_LS_HATCH = thing("thing.loading-station-hatch", "LOADING STATION HATCH", (SEC_4_8_1_2,),
                   ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_LOADING_STATION,))
T_LS_CHUTE = thing("thing.cargo-chute", "CARGO Chute", (SEC_4_8_1_2, SRC["S5"], SRC["S6"]),
                   ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_LOADING_STATION,))
T_HP_HOLDER = thing("thing.hatch-panel-holder", "HATCH PANEL Holder", (SEC_4_8_2,),
                    ThingKind.FIXED_STRUCTURE, EA, copies=C(2), term="HATCH PANEL Holder")
T_CARGO_HOLDER = thing("thing.cargo-holder", "CARGO Holder", (SEC_4_8_2,),
                       ThingKind.FIXED_STRUCTURE, EA, copies=C(2), term="CARGO Holder")
T_GP_HOLDERS = thing("thing.game-piece-holders", "GAME PIECE holders", (SEC_4_8_2, SRC["G15"]),
                     ThingKind.GROUPING, EA, members=(T_HP_HOLDER, T_CARGO_HOLDER))

# Field scoring structures: ROCKETS, CARGO SHIPS, HAB PLATFORM, DEPOT rails
T_ROCKET = thing("thing.rocket", "ROCKET", (SEC_4_1, SEC_4_3, gloss("ROCKET"), FE_5),
                 ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_FIELD,), term="ROCKET")
T_ROCKET_NOSECONE = thing("thing.rocket-nosecone", "ROCKET nosecone", (SEC_4_3,),
                          ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_ROCKET,))
T_ROCKET_BAY = thing("thing.rocket-bay", "ROCKET BAY", (SEC_4_1, SEC_4_3, gloss("BAY")),
                     ThingKind.FIXED_STRUCTURE, EA, copies=C(12), part_of=(T_ROCKET,))
T_ROCKET_HATCH = thing("thing.rocket-hatch", "ROCKET HATCH", (SEC_4_3, gloss("HATCH")),
                       ThingKind.FIXED_STRUCTURE, EA, copies=C(12), part_of=(T_ROCKET,))
T_ROCKET_PORT = thing("thing.rocket-port", "PORT", (SEC_4_3, gloss("PORT")),
                      ThingKind.FIXED_STRUCTURE, EA, copies=C(6), part_of=(T_ROCKET,), term="PORT")

T_CARGO_SHIP = thing("thing.cargo-ship", "CARGO SHIP", (SEC_4_1, SEC_4_4, gloss("CARGO SHIP"), FE_5),
                     ThingKind.FIXED_STRUCTURE, EA, copies=C(1), part_of=(T_FIELD,), term="CARGO SHIP")
T_CS_BAY = thing("thing.cargo-ship-bay", "CARGO SHIP BAY", (SEC_4_1, SEC_4_4, gloss("BAY")),
                 ThingKind.FIXED_STRUCTURE, EA, copies=C(8), part_of=(T_CARGO_SHIP,))
T_CS_HATCH = thing("thing.cargo-ship-hatch", "CARGO SHIP HATCH", (SEC_4_4, gloss("HATCH")),
                   ThingKind.FIXED_STRUCTURE, EA, copies=C(8), part_of=(T_CARGO_SHIP,))
T_BAYS = thing("thing.bay", "BAY", (SEC_4_1, gloss("BAY")),
               ThingKind.GROUPING, EA, members=(T_ROCKET_BAY, T_CS_BAY), term="BAY")
T_HATCHES = thing("thing.hatch", "HATCH", (SEC_4_3, gloss("HATCH")),
                  ThingKind.GROUPING, EA, members=(T_ROCKET_HATCH, T_CS_HATCH), term="HATCH")
T_SCORING_STRUCT = thing("thing.rocket-or-cargo-ship", "ROCKET or CARGO SHIP", (T_5_1, SRC["G4"], SRC["G5"]),
                         ThingKind.GROUPING, EA, members=(T_ROCKET, T_CARGO_SHIP))

T_HAB = thing("thing.hab-platform", "HAB PLATFORM", (SEC_4_1, SEC_4_5, gloss("HAB PLATFORM")),
              ThingKind.FIXED_STRUCTURE, EA, part_of=(T_FIELD,), term="HAB PLATFORM")
T_HAB_L1 = thing("thing.hab-level-1", "HAB PLATFORM Level 1", (SEC_4_5,),
                 ThingKind.FIXED_STRUCTURE, EA, part_of=(T_HAB,), term="Level 1")
T_HAB_L2 = thing("thing.hab-level-2", "HAB PLATFORM Level 2", (SEC_4_5,),
                 ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_HAB,))
T_HAB_L3 = thing("thing.hab-level-3", "HAB PLATFORM Level 3", (SEC_4_5,),
                 ThingKind.FIXED_STRUCTURE, EA, part_of=(T_HAB,), term="Level 3")
T_HAB_L1_L2 = thing("thing.hab-level-1-or-2", "HAB PLATFORM Levels 1 or 2", (SEC_5_1_2,),
                    ThingKind.GROUPING, EA, members=(T_HAB_L1, T_HAB_L2))
T_HAB_L2_L3 = thing("thing.hab-level-2-or-3", "HAB PLATFORM Levels 2 or 3", (SEC_5_3,),
                    ThingKind.GROUPING, EA, members=(T_HAB_L2, T_HAB_L3))
T_DEPOT_RAIL = thing("thing.depot-rail", "DEPOT rail", (SEC_4_6,),
                     ThingKind.FIXED_STRUCTURE, EA, copies=C(2), part_of=(T_FIELD,))

T_VISION_TARGET = thing("thing.vision-target", "Vision Target", (SEC_4_10,),
                        ThingKind.SENSING_TARGET, EA, copies=C(16), part_of=(T_FIELD,))

# Markings
T_ALIGN_LINE = thing("thing.alignment-line", "ALIGNMENT LINE", (SEC_4_2, gloss("ALIGNMENT LINE")),
                     ThingKind.MARKING, SH, copies=C(32), part_of=(T_FIELD,), term="ALIGNMENT LINE")
T_CS_LINE = thing("thing.cargo-ship-line", "CARGO SHIP LINE", (SEC_4_2, gloss("CARGO SHIP LINE")),
                  ThingKind.MARKING, EA, part_of=(T_FIELD,), term="CARGO SHIP LINE")
T_CENTER_LINE = thing("thing.center-line", "CENTER LINE", (SEC_4_2, gloss("CENTER LINE")),
                      ThingKind.MARKING, SH, part_of=(T_FIELD,), term="CENTER LINE")
T_HAB_LINE = thing("thing.hab-line", "HAB LINE", (SEC_4_2, gloss("HAB LINE")),
                   ThingKind.MARKING, EA, part_of=(T_FIELD,), term="HAB LINE")
T_MIDLINE = thing("thing.midline", "MIDLINE", (SEC_4_2, gloss("MIDLINE")),
                  ThingKind.MARKING, SH, part_of=(T_FIELD,), term="MIDLINE")
T_START_LINE = thing("thing.starting-line", "STARTING LINE", (SEC_4_2, gloss("STARTING LINE")),
                     ThingKind.MARKING, EA, copies=C(2), term="STARTING LINE")

# Zones
Z_FIELD = zone("zone.field", "FIELD", (SEC_4_1, gloss("FIELD")), ZoneForm.VOLUME, SH, top=UNB, term="FIELD")
Z_OUTSIDE_FIELD = zone("zone.outside-field", "outside the FIELD", (SRC["S5"],), ZoneForm.VOLUME, SH, top=UNB)
Z_CARGO_CHUTE = zone("zone.cargo-chute", "CARGO Chute opening", (SEC_4_8_1_2, SRC["S5"], SRC["S6"]),
                     ZoneForm.VOLUME, EA, copies=C(2), top=UNB)
Z_ALLIANCE_STATION = zone("zone.alliance-station", "ALLIANCE STATION", (SEC_4_2, gloss("ALLIANCE STATION"), FE_4),
                          ZoneForm.VOLUME, EA, top=UNB, tape=Tape.INCLUDED, term="ALLIANCE STATION")
Z_OUTSIDE_AS = zone("zone.outside-alliance-station", "outside the ALLIANCE STATION", (SRC["H6"],),
                    ZoneForm.VOLUME, EA, top=UNB)
Z_TECH_AREA = zone("zone.technician-area", "TECHNICIAN designated area", (SEC_5_1_3, SRC["H2"], SRC["H6"]),
                   ZoneForm.VOLUME, EA, top=UNB)
Z_OUTSIDE_TECH = zone("zone.outside-technician-area", "outside the TECHNICIAN designated area", (SRC["H6"],),
                      ZoneForm.VOLUME, EA, top=UNB)
Z_START_LINE_PLANE = zone("zone.starting-line-plane", "STARTING LINE vertical planes", (SEC_4_2, SRC["H9"]),
                          ZoneForm.PLANE, EA, copies=C(2), top=UNB)
Z_BETWEEN_START = zone("zone.between-starting-lines", "between the STARTING LINES", (SEC_5_1_3, SRC["H2"]),
                       ZoneForm.VOLUME, EA, top=UNB, part_of=(Z_ALLIANCE_STATION,))
Z_HAB_ZONE = zone("zone.hab-zone", "HAB ZONE", (SEC_4_2, gloss("HAB ZONE")),
                  ZoneForm.VOLUME, EA, top=UNB, tape=Tape.INCLUDED, part_of=(Z_FIELD,), term="HAB ZONE")
Z_HAB_LINE_PLANE = zone("zone.hab-line-plane", "HAB LINE vertical plane", (SEC_4_2, SRC["G23"]),
                        ZoneForm.PLANE, EA, top=UNB, part_of=(Z_FIELD,), term="HAB LINE")
Z_HAB_L1_ABOVE = zone("zone.hab-level-1-above", "above HAB PLATFORM Level 1", (SEC_4_5, SEC_5_3),
                      ZoneForm.VOLUME, EA, top=UNB, part_of=(Z_HAB_ZONE,), term="Level 1")
Z_HAB_L2_ABOVE = zone("zone.hab-level-2-above", "above HAB PLATFORM Level 2", (SEC_4_5, SEC_5_3),
                      ZoneForm.VOLUME, EA, copies=C(2), top=UNB, part_of=(Z_HAB_ZONE,))
Z_HAB_L3_ABOVE = zone("zone.hab-level-3-above", "above HAB PLATFORM Level 3", (SEC_4_5, SEC_5_3),
                      ZoneForm.VOLUME, EA, top=UNB, part_of=(Z_HAB_ZONE,), term="Level 3")
Z_DEPOT = zone("zone.depot", "DEPOT", (SEC_4_6, gloss("DEPOT")),
               ZoneForm.VOLUME, EA, copies=C(2), top=UNB, part_of=(Z_HAB_ZONE,), term="DEPOT")
Z_CS_LINE_PLANE = zone("zone.cargo-ship-line-plane", "CARGO SHIP LINE vertical plane", (SEC_4_2, SRC["G3"], SRC["G9"]),
                       ZoneForm.PLANE, EA, top=UNB, part_of=(Z_FIELD,), term="CARGO SHIP LINE")
Z_BEYOND_CS_LINE = zone("zone.beyond-cargo-ship-line", "beyond CARGO SHIP LINE", (SRC["G9"], SRC["G10"], SRC["G11"]),
                        ZoneForm.VOLUME, EA, top=UNB, part_of=(Z_FIELD,))

# Pieces
P_CARGO = Piece(id="piece.cargo", label="CARGO", sources=(SEC_4_9_1, gloss("CARGO")), term="CARGO",
                belongs=SH, shape=Shape.BALL, firmness=Firmness.INFLATED)
P_HATCH = Piece(id="piece.hatch-panel", label="HATCH PANEL", sources=(SEC_4_9_2, gloss("HATCH PANEL")),
                term="HATCH PANEL", belongs=SH, shape=Shape.RING, firmness=Firmness.RIGID)
T_GAME_PIECES = thing("thing.game-pieces", "GAME PIECES", (SEC_4_9_1, SEC_4_9_2, gloss("GAME PIECES")),
                      ThingKind.GROUPING, SH, members=(P_CARGO, P_HATCH), term="GAME PIECES")
T_HATCH_HOLE = thing("thing.hatch-panel-hole", "HATCH PANEL center hole", (SEC_4_9_2,),
                     ThingKind.FEATURE, SH, part_of=(P_HATCH,))
P_NULL_HATCH = ach("ach.null-hatch-panel", "Null HATCH PANEL", (SEC_5_1_1, T_5_1), Actor.PIECE,
                   Observed(nature=STATE, judged_by=OFF, involves=(P_HATCH,)))

# People
T_COACH = thing("thing.coach", "COACH", (SEC_5_5, T_5_3, gloss("COACH")), ThingKind.PERSON, ET, term="COACH")
T_DRIVER = thing("thing.driver", "DRIVER", (SEC_5_5, T_5_3, gloss("DRIVER")), ThingKind.PERSON, ET, term="DRIVER")
T_HP = thing("thing.human-player", "HUMAN PLAYER", (SEC_5_5, T_5_3, gloss("HUMAN PLAYER")), ThingKind.PERSON, ET, term="HUMAN PLAYER")
T_TECH = thing("thing.technician", "TECHNICIAN", (SEC_5_5, T_5_3, gloss("TECHNICIAN")), ThingKind.PERSON, ET, term="TECHNICIAN")
T_DRIVERS_HPS = thing("thing.drivers-and-hps", "DRIVERS and HUMAN PLAYERS", (T_5_3, SRC["H4"]),
                      ThingKind.GROUPING, ET, members=(T_DRIVER, T_HP))
T_STATION_CREW = thing("thing.station-crew", "DRIVERS, COACHES, and HUMAN PLAYERS", (SEC_5_1_3, SRC["H2"], SRC["H6"], SRC["H9"], SRC["H10"]),
                       ThingKind.GROUPING, ET, members=(T_DRIVER, T_COACH, T_HP))
T_DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", (SEC_5_5, T_5_3, gloss("DRIVE TEAM")),
                     ThingKind.GROUPING, ET, members=(T_COACH, T_DRIVER, T_HP, T_TECH), term="DRIVE TEAM")
T_TEAM_MEMBERS = thing("thing.team-members", "team members", (SRC["H7"], SRC["H14"], SRC["H15"], SRC["H16"]),
                       ThingKind.GROUPING, ET, members=(T_COACH, T_DRIVER, T_HP, T_TECH))

# Robot, core parts, roles, and holders
T_ROBOT = thing("thing.robot", "ROBOT", (gloss("ROBOT"), SRC["I1"]), ThingKind.ROBOT, ER, term="ROBOT")
T_FRAME_PERIM = thing("thing.frame-perimeter", "FRAME PERIMETER", (SRC["R1"], gloss("FRAME PERIMETER")),
                      ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), roles=(PartRole.PERIMETER,), term="FRAME PERIMETER")
T_BUMPERS = thing("thing.bumpers", "BUMPERS", (SRC["R24"], gloss("BUMPER")),
                  ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), roles=(PartRole.BUMPERS,), term="BUMPER")
T_ROBOT_NO_BUMPERS = thing("thing.robot-excl-bumpers", "ROBOT excluding BUMPERS", (SRC["R1"], SRC["R2"], SRC["G10"]),
                           ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), leaves_out=(T_BUMPERS,))
T_BATTERY = thing("thing.battery", "ROBOT battery", (SRC["R5"], SRC["R39"]),
                  ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), roles=(PartRole.BATTERY,))
T_BATTERY_CONN = thing("thing.battery-connector", "Anderson battery connector half", (SRC["R5"], SRC["R47"]),
                       ThingKind.ROBOT_PART, ER, part_of=(T_BATTERY,), roles=(PartRole.BATTERY_CONNECTOR,))
T_OP_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", (SRC["R96"], gloss("OPERATOR CONSOLE")),
                     ThingKind.TEAM_EQUIPMENT, ET, roles=(PartRole.OPERATOR_CONSOLE,), term="OPERATOR CONSOLE")
Z_BUMPER_ZONE = zone("zone.bumper-zone", "BUMPER ZONE", (SRC["R25"], gloss("BUMPER ZONE")),
                     ZoneForm.VOLUME, ER, top=L(Fraction(15, 2)), term="BUMPER ZONE")
Z_FRAME_PROJ = zone("zone.frame-projection", "vertical projection of FRAME PERIMETER", (SRC["R2"], SRC["G20"]),
                    ZoneForm.VOLUME, ER, top=UNB)

# Holders (declared in Pass 5 before Pass 7 tables)
T_BREAKER_HOLDER = thing("thing.pdp-breaker", "PDP branch circuit breaker", (SRC["R57"], SRC["R59"]),
                         ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_MC_HOLDER = thing("thing.motor-controller-holder", "motor controller output", (SRC["R36"], SRC["R37"]),
                    ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_RELAY_HOLDER = thing("thing.relay-module-holder", "relay module output", (SRC["R36"], SRC["R37"]),
                       ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_PCM_CH_HOLDER = thing("thing.pcm-channel-holder", "PCM channel", (SRC["R36"], SRC["R37"]),
                        ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_WAGO_HOLDER = thing("thing.pdp-wago", "PDP WAGO connector", (SRC["R48"], SRC["R56"]),
                      ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))

# Field & piece Dimensions
D_FIELD_W = dim("dim.field-width", "FIELD width", (SEC_4_1, gloss("FIELD")), T_FIELD, Measure.WIDTH, band(L(27, "ft")))
D_FIELD_D = dim("dim.field-depth", "FIELD length", (SEC_4_1, gloss("FIELD")), T_FIELD, Measure.DEPTH, band(L(54, "ft")))
D_GUARD_H = dim("dim.guardrail-height", "guardrail height", (SEC_4_1,), T_GUARDRAIL, Measure.HEIGHT, band(L(19)))
D_GATE_W = dim("dim.gate-width", "gate passthrough width", (SEC_4_1,), T_GATE, Measure.WIDTH, band(L(38)))
D_AW_H = dim("dim.alliance-wall-height", "ALLIANCE WALL height", (SEC_4_8_1, gloss("ALLIANCE WALL")),
             T_ALLIANCE_WALL, Measure.HEIGHT, band(L(78)))
D_AS_W = dim("dim.alliance-station-width", "ALLIANCE STATION width", (SEC_4_2, gloss("ALLIANCE STATION")),
             Z_ALLIANCE_STATION, Measure.WIDTH, band(L(30, "ft")))
D_AS_D = dim("dim.alliance-station-depth", "ALLIANCE STATION depth", (SEC_4_2, gloss("ALLIANCE STATION")),
             Z_ALLIANCE_STATION, Measure.DEPTH, band(L(10, "ft")))
D_ROCKET_H = dim("dim.rocket-height", "ROCKET height", (SEC_4_3, gloss("ROCKET")), T_ROCKET, Measure.HEIGHT, band(L(124)))
D_PORT_D = dim("dim.port-diameter", "PORT diameter", (SEC_4_3, gloss("PORT")), T_ROCKET_PORT, Measure.DIAMETER, band(L(16)))
D_RHATCH_H = dim("dim.rocket-hatch-height", "ROCKET HATCH height", (SEC_4_3,), T_ROCKET_HATCH, Measure.HEIGHT, band(L(25)))
D_RHATCH_W = dim("dim.rocket-hatch-width", "ROCKET HATCH width", (SEC_4_3,), T_ROCKET_HATCH, Measure.WIDTH, band(L(Fraction(33, 2))))
D_CS_L = dim("dim.cargo-ship-length", "CARGO SHIP length", (SEC_4_4, gloss("CARGO SHIP")),
             T_CARGO_SHIP, Measure.DEPTH, band(L(Fraction(383, 4))))
D_CS_W = dim("dim.cargo-ship-width", "CARGO SHIP width", (SEC_4_4, gloss("CARGO SHIP")),
             T_CARGO_SHIP, Measure.WIDTH, band(L(Fraction(223, 4))))
D_CS_H = dim("dim.cargo-ship-height", "CARGO SHIP height", (SEC_4_4, gloss("CARGO SHIP")),
             T_CARGO_SHIP, Measure.HEIGHT, band(L(48)))
D_HAB_W = dim("dim.hab-width", "HAB PLATFORM width", (SEC_4_1, gloss("HAB PLATFORM")),
              T_HAB, Measure.WIDTH, band(L(Fraction(301, 2))))
D_HAB_D = dim("dim.hab-depth", "HAB PLATFORM depth", (SEC_4_1, gloss("HAB PLATFORM")),
              T_HAB, Measure.DEPTH, band(L(Fraction(191, 2))))
D_DEPOT_W = dim("dim.depot-width", "DEPOT inside width", (SEC_4_6,), Z_DEPOT, Measure.WIDTH, band(L(Fraction(87, 4))))
D_DEPOT_D = dim("dim.depot-depth", "DEPOT inside depth", (SEC_4_6,), Z_DEPOT, Measure.DEPTH, band(L(Fraction(349, 8))))
D_CARGO_DIA = dim("dim.cargo-diameter", "CARGO diameter", (SEC_4_9_1, gloss("CARGO")), P_CARGO, Measure.DIAMETER,
                  band(L(13), L(Fraction(25, 2)), L(Fraction(27, 2)), Exactness.NOMINAL))
D_HATCH_OD = dim("dim.hatch-panel-od", "HATCH PANEL outside diameter", (SEC_4_9_2,), P_HATCH, Measure.DIAMETER, band(L(19)))
D_HATCH_THK = dim("dim.hatch-panel-thickness", "HATCH PANEL thickness", (SEC_4_9_2, gloss("HATCH PANEL")),
                  P_HATCH, Measure.THICKNESS, band(L(Fraction(3, 16))))
D_HATCH_ID = dim("dim.hatch-panel-hole-diameter", "HATCH PANEL hole diameter", (SEC_4_9_2,),
                 T_HATCH_HOLE, Measure.DIAMETER, band(L(6)))

# NotStated facts required by `explain Need`
NS_CARGO_MASS = NotStated(
    id="notstated.cargo-mass", label="CARGO mass not stated", sources=(SEC_4_9_1,),
    role=NA, measure=Measure.MASS, stage=NA, piece=P_CARGO,
    reason="Section 4.9.1 gives CARGO diameter (13 in. +/- 1/2 in.) and notes wall thickness varies, with no mass stated.",
)
NS_HATCH_MASS = NotStated(
    id="notstated.hatch-panel-mass", label="HATCH PANEL mass not stated", sources=(SEC_4_9_2,),
    role=NA, measure=Measure.MASS, stage=NA, piece=P_HATCH,
    reason="Section 4.9.2 gives HATCH PANEL diameters and thickness (3/16 in. polycarbonate toroid) with no mass stated.",
)
NS_HEIGHT_PLAY = NotStated(
    id="notstated.height-in-play", label="general robot height in play not stated", sources=(),
    role=PartRole.ROBOT, measure=Measure.HEIGHT, stage=WMATCH,
    reason="No general height limit applies across the whole FIELD during play; G12 caps height at 6 ft. 6 in. only when BUMPERS are fully in either HAB ZONE.",
)

# Supplies (§5.1.1): 24 of each GAME PIECE per side + 2 front CARGO SHIP CARGO + up to 6 optional CARGO/Null HATCH per side
# READING: §5.1.1 stages 24 CARGO and 24 HATCH PANELS per side (48 each total), plus 1 CARGO in each of the 2 front
# CARGO SHIP BAYS per side (4 total), plus up to 1 CARGO or 1 Null HATCH PANEL in each of the 6 side CARGO SHIP BAYS
# per side (0..12 CARGO / 0..12 Null HATCH PANELS). Total CARGO staged per match: 52..64; total HATCH PANELS: 48..60.
SUP_CARGO_TOTAL = Supply(id="supply.cargo-total", label="total CARGO per MATCH", sources=(SEC_5_1_1,),
                         piece=P_CARGO, at=T_FIELD, whose=SH, least=C(52), most=C(64), chosen=Choice.TEAMS_CHOOSE, share_of=())
SUP_CARGO_DEPOT = Supply(id="supply.cargo-depot", label="6 CARGO per DEPOT", sources=(SEC_5_1_1,),
                         piece=P_CARGO, at=own(Z_DEPOT), whose=EA, least=C(12), most=C(12),
                         chosen=Choice.FIXED, share_of=(SUP_CARGO_TOTAL,))
SUP_CARGO_AS = Supply(id="supply.cargo-alliance-station", label="9-12 CARGO in ALLIANCE STATION", sources=(SEC_5_1_1,),
                      piece=P_CARGO, at=own(Z_ALLIANCE_STATION), whose=EA, least=C(9), most=C(12),
                      chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_CARGO_TOTAL,))
SUP_HATCH_TOTAL = Supply(id="supply.hatch-total", label="total HATCH PANELS per MATCH", sources=(SEC_5_1_1,),
                         piece=P_HATCH, at=T_FIELD, whose=SH, least=C(48), most=C(60), chosen=Choice.TEAMS_CHOOSE, share_of=())
SUP_HATCH_LS = Supply(id="supply.hatch-loading-station", label="1 HATCH PANEL per LOADING STATION", sources=(SEC_5_1_1,),
                      piece=P_HATCH, at=own(T_LOADING_STATION), whose=EA, least=C(2), most=C(2),
                      chosen=Choice.FIXED, share_of=(SUP_HATCH_TOTAL,))
SUP_HATCH_AS = Supply(id="supply.hatch-alliance-station", label="19-22 HATCH PANELS in ALLIANCE STATION", sources=(SEC_5_1_1,),
                      piece=P_HATCH, at=own(Z_ALLIANCE_STATION), whose=EA, least=C(19), most=C(22),
                      chosen=Choice.TEAMS_CHOOSE, share_of=(SUP_HATCH_TOTAL,))

# Route for H7
ROUTE_LS = Route(id="route.loading-station", label="enter GAME PIECES through LOADING STATION",
                 sources=(SEC_4_8_1_2, SRC["H7"]), pieces=(P_CARGO, P_HATCH),
                 from_place=own(Z_ALLIANCE_STATION), to_place=Z_FIELD, through=(own(T_LOADING_STATION),),
                 moved_by=T_TEAM_MEMBERS, during=(WMATCH,), takes=NS)

# Pass 5 statements for sections
S("st.4.1-1", "4.1", "Each FIELD for DESTINATION: DEEP SPACE is a 27 ft. (~823 cm) by 54 ft. (~1646 cm) carpeted area",
  "IS", T_FIELD, "is", rows=[T_FIELD, T_CARPET, T_GUARDRAIL, T_GATE, T_CABLE_PROT, Z_FIELD, D_FIELD_W, D_FIELD_D, D_GUARD_H, D_GATE_W, T_BAYS, D_HAB_W, D_HAB_D])
S("st.4.2-1", "4.2", "ALLIANCE STATION: a 30-ft. (~914 cm) wide by 10-ft. (~305 cm) deep infinitely tall volume ... HAB ZONE: an infinitely tall volume defined by the guardrail, ALLIANCE WALL, and the HAB LINE.",
  "IS", Z_HAB_ZONE, "defines zones and markings",
  rows=[T_ALIGN_LINE, T_CS_LINE, T_CENTER_LINE, T_HAB_LINE, T_MIDLINE, T_START_LINE,
        Z_ALLIANCE_STATION, Z_START_LINE_PLANE, Z_HAB_ZONE, Z_HAB_LINE_PLANE, Z_CS_LINE_PLANE, D_AS_W, D_AS_D])
S("st.4.3-1", "4.3", "A ROCKET is a 10 ft. 4 in. (~315 cm) tall assembly ... A PORT is one of three (3) 1 ft. 4 in. (~41 cm) diameter holes ... A ROCKET HATCH is one (1) of three (3) 2 ft. 1 in. (~64 cm) tall by 1 ft. 4½ in. (~42 cm) wide cutouts",
  "IS", T_ROCKET, "is",
  rows=[T_ROCKET, T_ROCKET_NOSECONE, T_ROCKET_BAY, T_ROCKET_HATCH, T_ROCKET_PORT, T_HATCHES, D_ROCKET_H, D_PORT_D, D_RHATCH_H, D_RHATCH_W])
S("st.4.4-1", "4.4", "Each CARGO SHIP is a 7-ft. 11¾-in. (~243 cm) long, 4-ft. 7¾ in. (~142 cm) wide, and 4 ft. (~122 cm) tall (excluding its fin) assembly with eight (8) BAYS",
  "IS", T_CARGO_SHIP, "is", rows=[T_CARGO_SHIP, T_CS_BAY, T_CS_HATCH, D_CS_L, D_CS_W, D_CS_H])
S("st.4.5-1", "4.5", "The HAB PLATFORM consists of a ramp, four (4) decks at three levels",
  "IS", T_HAB, "is", rows=[T_HAB, T_HAB_L1, T_HAB_L2, T_HAB_L3, Z_HAB_L1_ABOVE, Z_HAB_L2_ABOVE, Z_HAB_L3_ABOVE])
S("st.4.6-1", "4.6", "Each DEPOT is bounded by, but does not include, its ALLIANCE’s HAB PLATFORM, ALLIANCE WALL, and rails and its inside dimensions are 1 ft. 9¾ in. (~55 cm) wide by 3 ft. 7⅝ in. (~111 cm) deep.",
  "IS", Z_DEPOT, "is", rows=[Z_DEPOT, T_DEPOT_RAIL, D_DEPOT_W, D_DEPOT_D])
S("st.4.7-1", "4.7", "The SANDSTORM is an assembly that features three (3) shutters, each directly above a PLAYER STATION.",
  "IS", T_SANDSTORM, "is", rows=[T_SANDSTORM])
S("st.4.8.1-1", "4.8.1", "The ALLIANCE WALL is a 6-ft. 6-in. (~198 cm) tall structure ... consists of three (3) PLAYER STATIONS, and two (2) LOADING STATIONS.",
  "IS", T_ALLIANCE_WALL, "is", rows=[T_ALLIANCE_WALL, D_AW_H])
S("st.4.8.1.1-1", "4.8.1.1", "A PLAYER STATION is one (1) of three (3) assigned positions in an ALLIANCE WALL",
  "IS", T_PLAYER_STATION, "is", rows=[T_PLAYER_STATION, T_PS_WINDOW, T_PS_SHELF, T_HOOK_LOOP, T_ETHERNET, T_OUTLET])
S("st.4.8.1.2-1", "4.8.1.2", "A LOADING STATION is a FIELD assembly that allows HUMAN PLAYERS to feed GAME PIECES to ROBOTS.",
  "IS", T_LOADING_STATION, "is", rows=[T_LOADING_STATION, T_LS_HATCH, T_LS_CHUTE, Z_CARGO_CHUTE, ROUTE_LS])
S("st.4.8.2-1", "4.8.2", "A HATCH PANEL Holder is a 1 ft 10 in. (~56 cm) long by 1 ft 7 in. (~48 cm) wide by 10 in. (~25 cm) tall HDPE rack ... A CARGO Holder is a 6 ft 8 in. (~203 cm) long by 1 ft (~30 cm) wide by 2 in. (~5 cm) tall PVC rectangle",
  "IS", T_GP_HOLDERS, "is", rows=[T_HP_HOLDER, T_CARGO_HOLDER, T_GP_HOLDERS])
S("st.4.9.1-1", "4.9.1", "Each CARGO is an orange 13-in. (~33 cm) ±½ in. (~1.2 cm) diameter rubber playground ball",
  "IS", P_CARGO, "measures", measure="DIAMETER", number=num("13", "13", "in"), rows=[P_CARGO, T_GAME_PIECES, D_CARGO_DIA, NS_CARGO_MASS])
S("st.4.9.2-1", "4.9.2", "Each HATCH PANEL is a circular 3/16-in. (~5 mm) thick polycarbonate toroid. The outside diameter of the toroid is 19 in. (~48 cm) and the diameter of the hole centered in the toroid is 6 in. (~15 cm).",
  "IS", P_HATCH, "measures", measure="DIAMETER", number=num("19", "19", "in"), rows=[P_HATCH, T_HATCH_HOLE, D_HATCH_OD, D_HATCH_THK, D_HATCH_ID, NS_HATCH_MASS])
S("st.4.10-1", "4.10", "Vision targets are located on the ROCKETS, CARGO SHIPS, and LOADING STATIONS",
  "IS", T_VISION_TARGET, "is", rows=[T_VISION_TARGET])
S("st.5.1.1-1", "5.1.1", "Twenty-four (24) of each GAME PIECE are staged on each side of the ARENA for each MATCH",
  "IS", SUP_CARGO_TOTAL, "staged", rows=[SUP_CARGO_TOTAL, SUP_CARGO_DEPOT, SUP_CARGO_AS, SUP_HATCH_TOTAL, SUP_HATCH_LS, SUP_HATCH_AS, P_NULL_HATCH])
S("st.5.1.2-1", "5.1.2", "Teams stage their ROBOT on their HAB PLATFORM such that it is fully and only supported by HAB PLATFORM Levels 1 or 2.",
  "IS", T_HAB_L1_L2, "starting support", rows=[T_HAB_L1_L2])
S("st.5.1.3-1", "5.1.3", "DRIVERS, COACHES, and HUMAN PLAYERS stage between the STARTING LINES in their ALLIANCE STATION. TECHNICIANS stage in the event-designated area near the FIELD.",
  "IS", Z_BETWEEN_START, "staging areas", rows=[Z_BETWEEN_START, Z_TECH_AREA])
S("st.5.5-1", "5.5", "A DRIVE TEAM is a set of up to five (5) people",
  "IS", T_DRIVE_TEAM, "is", rows=[T_COACH, T_DRIVER, T_HP, T_TECH, T_DRIVE_TEAM])

# =====================================================================================================================
# Pass 6. States, thresholds, awards, and caps
# =====================================================================================================================
END_CHECK = CheckedAt(at=I(155), reached_by=NA)
SAND_CHECK = CheckedAt(at=I(15), reached_by=NA, any_moment=True)

# Starting HAB Level states (fixed at t=0, §5.3)
ACH_START_L1 = ach("ach.started-hab-1", "started from HAB Level 1", (SEC_5_3, T_5_1), Actor.ROBOT,
                   Observed(nature=STATE, judged_by=OFF, decided_at=I(0),
                            conditions=(in_zone(T_BUMPERS, (own(Z_HAB_L1_ABOVE),), ZoneTest.ENTIRELY_IN),
                                        touches(T_ROBOT, (own(T_HAB), own(T_ALLIANCE_WALL)), support=Support.ALL))))
ACH_START_L2 = ach("ach.started-hab-2", "started from HAB Level 2", (SEC_5_3, T_5_1), Actor.ROBOT,
                   Observed(nature=STATE, judged_by=OFF, decided_at=I(0),
                            conditions=(in_zone(T_BUMPERS, (own(Z_HAB_L2_ABOVE),), ZoneTest.ENTIRELY_IN),
                                        touches(T_ROBOT, (own(T_HAB_L2_L3), own(T_ALLIANCE_WALL)), support=Support.ALL))))

# Crossing HAB LINE
ACH_CROSSED_HAB_SAND = ach("ach.crossed-hab-line-sandstorm", "crossed HAB LINE in SANDSTORM", (T_5_1,), Actor.ROBOT,
                           Observed(nature=STATE, judged_by=OFF, ever_in=(SANDSTORM,),
                                    conditions=(in_zone(T_BUMPERS, (own(Z_HAB_ZONE),), ZoneTest.NOT_IN),)))
ACH_CROSSED_HAB_MATCH = ach("ach.crossed-hab-line", "crossed HAB LINE during MATCH", (T_5_1,), Actor.ROBOT,
                            Observed(nature=STATE, judged_by=OFF, ever_in=PLAY,
                                     conditions=(in_zone(T_BUMPERS, (own(Z_HAB_ZONE),), ZoneTest.NOT_IN),)))

ACH_SAND_1 = ach("ach.sandstorm-bonus-1", "SANDSTORM Bonus 1", (SEC_5_3, T_5_1), Actor.ROBOT,
                 Observed(nature=STATE, judged_by=OFF, ever_in=(SANDSTORM,),
                          conditions=(in_state(ACH_START_L1), in_state(ACH_CROSSED_HAB_SAND))),
                 term="SANDSTORM Bonus 1")
ACH_SAND_2 = ach("ach.sandstorm-bonus-2", "SANDSTORM Bonus 2", (SEC_5_3, T_5_1), Actor.ROBOT,
                 Observed(nature=STATE, judged_by=OFF, ever_in=(SANDSTORM,),
                          conditions=(in_state(ACH_START_L2), in_state(ACH_CROSSED_HAB_SAND))),
                 term="SANDSTORM Bonus 2")

# Piece scoring states (Table 5-1): max 1 HATCH PANEL per HATCH, max 1 CARGO per BAY
ACH_HATCH_PIECE = ach("ach.hatch-panel-piece-scored", "HATCH PANEL attached to ROCKET or CARGO SHIP", (T_5_1,), Actor.PIECE,
                      Observed(nature=STATE, judged_by=OFF, involves=(P_HATCH,),
                               conditions=(in_state(P_NULL_HATCH, False),
                                           touches(P_HATCH, (own(T_SCORING_STRUCT),), support=Support.ALL))))
ACH_HATCH_SCORED = ach("ach.hatch-panel-scored", "HATCH PANEL scored", (T_5_1,), Actor.ALLIANCE,
                       Observed(nature=STATE, judged_by=OFF, involves=(ACH_HATCH_PIECE, own(T_HATCHES))),
                       term="HATCH PANEL")
ACH_CARGO_PIECE = ach("ach.cargo-piece-scored", "CARGO in sealed BAY not contacting own ROBOT", (T_5_1,), Actor.PIECE,
                      Observed(nature=STATE, judged_by=OFF, involves=(P_CARGO,),
                               conditions=(touches(P_CARGO, (own(T_BAYS),)),
                                           touches(P_CARGO, (own(T_ROBOT),), touching=False))))
ACH_CARGO_SCORED = ach("ach.cargo-scored", "CARGO scored", (T_5_1,), Actor.ALLIANCE,
                       Observed(nature=STATE, judged_by=OFF, involves=(ACH_CARGO_PIECE, own(T_BAYS))),
                       term="CARGO")

# HAB Climb Bonus states (§5.3, Table 5-1)
ACH_CLIMB_1 = ach("ach.hab-climb-1", "HAB Climb Bonus: Level 1", (SEC_5_3, T_5_1), Actor.ROBOT,
                  Observed(nature=STATE, judged_by=OFF,
                           conditions=(in_state(ACH_CROSSED_HAB_MATCH),
                                       in_zone(T_BUMPERS, (own(Z_HAB_L1_ABOVE),), ZoneTest.ENTIRELY_IN),
                                       touches(T_ROBOT, (own(T_HAB), own(T_ALLIANCE_WALL), ThisState(side=OWN)), support=Support.ALL))),
                  term="HAB Climb Bonus: Level 1")
ACH_CLIMB_2 = ach("ach.hab-climb-2", "HAB Climb Bonus: Level 2", (SEC_5_3, T_5_1), Actor.ROBOT,
                  Observed(nature=STATE, judged_by=OFF,
                           conditions=(in_state(ACH_CROSSED_HAB_MATCH),
                                       in_zone(T_BUMPERS, (own(Z_HAB_L2_ABOVE),), ZoneTest.ENTIRELY_IN),
                                       touches(T_ROBOT, (own(T_HAB_L2_L3), own(T_ALLIANCE_WALL), ThisState(side=OWN)), support=Support.ALL))),
                  term="HAB Climb Bonus: Level 2")
ACH_CLIMB_3 = ach("ach.hab-climb-3", "HAB Climb Bonus: Level 3", (SEC_5_3, T_5_1), Actor.ROBOT,
                  Observed(nature=STATE, judged_by=OFF,
                           conditions=(in_state(ACH_CROSSED_HAB_MATCH),
                                       in_zone(T_BUMPERS, (own(Z_HAB_L3_ABOVE),), ZoneTest.ENTIRELY_IN),
                                       touches(T_ROBOT, (own(T_HAB_L3), own(T_ALLIANCE_WALL), ThisState(side=OWN)), support=Support.ALL))),
                  term="HAB Climb Bonus: Level 3")

# Awards (Table 5-1)
AW_SAND_1 = awd("award.sandstorm-bonus-1", "SANDSTORM Bonus 1", (T_5_1,), ACH_SAND_1, P(3), (SANDSTORM,),
                SAND_CHECK, term="SANDSTORM Bonus 1", credit_event=CreditEvent.REACHED)
AW_SAND_2 = awd("award.sandstorm-bonus-2", "SANDSTORM Bonus 2", (T_5_1,), ACH_SAND_2, P(6), (SANDSTORM,),
                SAND_CHECK, term="SANDSTORM Bonus 2", credit_event=CreditEvent.REACHED)
AW_HATCH = awd("award.hatch-panel", "HATCH PANEL", (T_5_1, SEC_5_3), ACH_HATCH_SCORED, P(2), PLAY,
               END_CHECK, term="HATCH PANEL", credit_event=CreditEvent.CHECKED)
AW_CARGO = awd("award.cargo", "CARGO", (T_5_1, SEC_5_3), ACH_CARGO_SCORED, P(3), PLAY,
               END_CHECK, term="CARGO", credit_event=CreditEvent.CHECKED)
AW_CLIMB_1 = awd("award.hab-climb-1", "HAB Climb Bonus: Level 1", (T_5_1, SEC_5_3), ACH_CLIMB_1, P(3), (TELEOP,),
                 END_CHECK, term="HAB Climb Bonus: Level 1", credit_event=CreditEvent.CHECKED)
AW_CLIMB_2 = awd("award.hab-climb-2", "HAB Climb Bonus: Level 2", (T_5_1, SEC_5_3), ACH_CLIMB_2, P(6), (TELEOP,),
                 END_CHECK, term="HAB Climb Bonus: Level 2", credit_event=CreditEvent.CHECKED)
AW_CLIMB_3 = awd("award.hab-climb-3", "HAB Climb Bonus: Level 3", (T_5_1, SEC_5_3), ACH_CLIMB_3, P(12), (TELEOP,),
                 END_CHECK, term="HAB Climb Bonus: Level 3", credit_event=CreditEvent.CHECKED)

# Ranking Point Achievements & Awards (Table 5-1, Qualification only)
ACH_HAB_DOCKING = ach("ach.hab-docking", "HAB Docking", (T_5_1,), Actor.ALLIANCE,
                      PointsAtLeast(sums=(AW_CLIMB_1, AW_CLIMB_2, AW_CLIMB_3), at_least=P(15)), term="HAB Docking")
ACH_COMPLETE_ROCKET = ach("ach.complete-rocket", "One (1) Complete ROCKET", (T_5_1, SEC_4_11), Actor.ALLIANCE,
                          Observed(nature=STATE, judged_by=OFF, involves=(own(T_ROCKET),)), term="One (1) Complete ROCKET")
ACH_TIE = ach("ach.tie", "Tie", (T_5_1,), Actor.ALLIANCE, Result.TIE, term="Tie")
ACH_WIN = ach("ach.win", "Win", (T_5_1,), Actor.ALLIANCE, Result.WIN, term="Win")

AW_HAB_DOCK_RP = awd("award.hab-docking-rp", "HAB Docking", (T_5_1, SEC_5_3), ACH_HAB_DOCKING, RP(1), (),
                     END_CHECK, QUAL, term="HAB Docking")
AW_ROCKET_RP = awd("award.complete-rocket-rp", "One (1) Complete ROCKET", (T_5_1, SEC_5_3), ACH_COMPLETE_ROCKET, RP(1),
                   (TELEOP,), END_CHECK, QUAL, term="One (1) Complete ROCKET", credit_event=CreditEvent.CHECKED)
AW_TIE = awd("award.tie", "Tie", (T_5_1, SEC_5_3), ACH_TIE, RP(1), (), END_CHECK, QUAL, term="Tie")
AW_WIN = awd("award.win", "Win", (T_5_1, SEC_5_3), ACH_WIN, RP(2), (), END_CHECK, QUAL, term="Win")

# Caps
CAP_SAND = Cap(id="cap.sandstorm-bonus", label="1 SANDSTORM Bonus per ROBOT", sources=(T_5_1,),
               over=(AW_SAND_1, AW_SAND_2), per=CapScope.EACH_ROBOT, most=C(1))
CAP_HATCH = Cap(id="cap.hatch-panel", label="1 HATCH PANEL per HATCH (20 per ALLIANCE)", sources=(T_5_1,),
                over=(AW_HATCH,), per=CapScope.EACH_ALLIANCE, most=C(20))
CAP_CARGO = Cap(id="cap.cargo", label="1 CARGO per BAY (20 per ALLIANCE)", sources=(T_5_1,),
                over=(AW_CARGO,), per=CapScope.EACH_ALLIANCE, most=C(20))
CAP_CLIMB = Cap(id="cap.hab-climb", label="1 HAB Climb Bonus per ROBOT", sources=(T_5_1,),
                over=(AW_CLIMB_1, AW_CLIMB_2, AW_CLIMB_3), per=CapScope.EACH_ROBOT, most=C(1))
CAP_ROCKET_RP = Cap(id="cap.complete-rocket-rp", label="1 Complete ROCKET RP per ALLIANCE", sources=(T_5_1,),
                    over=(AW_ROCKET_RP,), per=CapScope.EACH_ALLIANCE, most=C(1))

S("st.5.3-1", "5.3", SEC_5_3.quote, "IS", ACH_START_L1, "defines HAB start and climb levels",
  rows=[POST_MATCH, T_HAB_L2_L3, ACH_START_L1, ACH_START_L2, ACH_SAND_1, ACH_SAND_2, ACH_CLIMB_1, ACH_CLIMB_2, ACH_CLIMB_3])
S("st.table-5-1-1", "Table 5-1", T_5_1.quote, "EARNS", AW_SAND_1, "point values",
  rows=[T_SCORING_STRUCT, ACH_CROSSED_HAB_SAND, ACH_CROSSED_HAB_MATCH, ACH_HATCH_PIECE, ACH_HATCH_SCORED,
        ACH_CARGO_PIECE, ACH_CARGO_SCORED, ACH_HAB_DOCKING, ACH_COMPLETE_ROCKET, ACH_TIE, ACH_WIN,
        AW_SAND_1, AW_SAND_2, AW_HATCH, AW_CARGO, AW_CLIMB_1, AW_CLIMB_2, AW_CLIMB_3,
        AW_HAB_DOCK_RP, AW_ROCKET_RP, AW_TIE, AW_WIN,
        CAP_SAND, CAP_HATCH, CAP_CARGO, CAP_CLIMB, CAP_ROCKET_RP])

# =====================================================================================================================
# Pass 7a. Safety (S1, S4-S6), Conduct (C1, C8, C10), Game: Robots (G1-G24), Game: Humans (H1-H10, H14-H16)
# =====================================================================================================================
MATCH_WHEN = (WMATCH,)
SAND_WHEN = (SANDSTORM,)
TELEOP_WHEN = (TELEOP,)
LAST_30S_WHEN = (LAST_30S,)
LAST_20S_WHEN = (LAST_20S,)
START_WHEN = (MSTART,)
ALWAYS_WHEN = (ALWAYS,)


def RS(key, modality, subject, act, rows, **kw):
    kw.setdefault("when", ())
    return S(f"st.{key.lower()}-{len([x for x in ST if x['rule'] == key]) + 1}", key, QUOTES[key]["text"],
             modality, subject, act, rows=rows, **kw)


# ---- Section 6: Safety Rules (S1, S4-S6)
S1_REQ = req("req.s1", "Dangerous ROBOTS: not allowed", (SRC["S1"],), T_ROBOT, Must.MUST_NOT,
             when=(MSTART, WMATCH),
             consequences=(tier(give(PEN_BARRED, whom=Whom.VIOLATING_ROBOT), when=(MSTART,)),
                           tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT), when=(WMATCH,))))
RS("S1", "MUST_NOT", T_ROBOT, "be dangerous or unsafe", [S1_REQ], demand=["JUDGED"],
   consequence=("STATED", "before MATCH not allowed; during MATCH DISABLED"), when=[MSTART, WMATCH])

S4_REQ = req("req.s4", "Humans, stay off the FIELD during the MATCH", (SRC["S4"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=MATCH_WHEN, demands=(in_zone(T_DRIVE_TEAM, (Z_FIELD,), ZoneTest.PARTLY_IN),),
             consequences=(tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT)),))
RS("S4", "MUST_NOT", T_DRIVE_TEAM, "extend any body part into the FIELD", [S4_REQ], demand=["PLACE"],
   object=[Z_FIELD], consequence=("STATED", "YELLOW CARD"), when=[WMATCH])

S5_REQ = req("req.s5", "ROBOTS, stay on the FIELD during the MATCH", (SRC["S5"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN,
             excludes=(own(Z_CARGO_CHUTE), opp(Z_CARGO_CHUTE)),
             demands=(in_zone(T_ROBOT, (Z_OUTSIDE_FIELD,), ZoneTest.PARTLY_IN),),
             consequences=(tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT)),))
RS("S5", "MUST_NOT", T_ROBOT, "contact anything outside the FIELD", [S5_REQ], demand=["PLACE"],
   object=[Z_OUTSIDE_FIELD], exceptions=[("LEFT_OUT", "brief incursions inside the CARGO Chute")],
   consequence=("STATED", "DISABLED"), when=[WMATCH])

S6_REQ = req("req.s6", "Stay out of the Chutes", (SRC["S6"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=MATCH_WHEN, demands=(in_zone(T_DRIVE_TEAM, (own(Z_CARGO_CHUTE), opp(Z_CARGO_CHUTE)), ZoneTest.PARTLY_IN),),
             allowance=(Allowance.MOMENTARY,),
             consequences=(tier(give(PEN_FOUL)),))
RS("S6", "MUST_NOT", T_DRIVE_TEAM, "extend any body part into the CARGO Chute", [S6_REQ], demand=["PLACE"],
   object=[Z_CARGO_CHUTE], exceptions=[("EXCUSED", "Momentary encroachment")],
   consequence=("STATED", "FOUL"), when=[WMATCH])

# ---- Section 7: Conduct Rules (C1, C8, C10)
C1_COST = CostOnRules(id="cost.c1", label="Egregious or exceptional violations", sources=(SRC["C1"],),
                      rules=(), consequences=(tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.EGREGIOUS,), choice=True),
                                              tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.EGREGIOUS,), choice=True)))
RS("C1", "MUST_NOT", T_ROBOT, "egregious or exceptional violations", [C1_COST],
   consequence=("STATED", "YELLOW or RED CARD"))

C8_REQ = req("req.c8", "Don't expect to gain by doing others harm", (SRC["C8"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN,
             consequences=(tier(give(PEN_FOUL), combine=REP),
                           tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT),
                                if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), combine=REP),
                           tier(Waive(rules=()), combine=ADD)))
RS("C8", "MUST_NOT", T_ROBOT, "force opposing ALLIANCE to violate a rule", [C8_REQ], demand=["JUDGED"],
   consequence=("STATED", "FOUL; if egregious or repeated YELLOW CARD; forced violation waived"), when=[WMATCH])

C10_REQ = req("req.c10", "Plug in to/be in your PLAYER STATION", (SRC["C10"],), T_OP_CONSOLE, Must.MUST,
              when=(MSTART, WMATCH), involves=(own(T_PLAYER_STATION),),
              consequences=(tier(give(PEN_HELD, whom=Whom.VIOLATING_ROBOT), when=(MSTART,)),
                            tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT), when=(WMATCH,))))
RS("C10", "MUST", T_OP_CONSOLE, "be used in assigned PLAYER STATION", [C10_REQ], demand=["JUDGED"],
   object=[T_PLAYER_STATION], consequence=("STATED", "MATCH will not start; during MATCH DISABLED"), when=[MSTART, WMATCH])

# ---- Section 8.1: Before/After the MATCH (G1-G2)
G1_COST = (tier(give(PEN_HELD, whom=Whom.VIOLATING_ROBOT)),
           tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.NOT_QUICK_FIX,), combine=REP))
G1_PLACE = req("req.g1-d", "ROBOT starts on HAB PLATFORM in HAB ZONE", (SRC["G1"], SEC_5_1_2), T_ROBOT, Must.MUST,
               when=START_WHEN,
               demands=(in_zone(T_ROBOT, (own(Z_HAB_ZONE),), ZoneTest.PARTLY_IN),
                        touches(T_ROBOT, (own(T_HAB_L1_L2),), support=Support.ALL)),
               consequences=G1_COST)
G1_LIM = lim("limit.g1-e", "at most 1 preloaded GAME PIECE", (SRC["G1"], SEC_5_1_1), T_GAME_PIECES, Measure.COUNT,
             most=C(1), when=START_WHEN, judged_by=OFF, consequences=G1_COST)
G1_REQ = req("req.g1-bc", "only item left on FIELD, confined to STARTING CONFIGURATION", (SRC["G1"],), T_ROBOT, Must.MUST,
             when=START_WHEN, consequences=G1_COST)
RS("G1", "MUST", T_ROBOT, "start on HAB PLATFORM with at most 1 GAME PIECE", [G1_PLACE, G1_LIM, G1_REQ],
   demand=["PLACE", "SUPPORT", "JUDGED"], measure="COUNT", number=num(None, "1", "items"),
   consequence=("STATED", "MATCH won't start or DISABLED"), when=[MSTART])

G2_REQ = req("req.g2", "ROBOTS must be removed from the FIELD by hand", (SRC["G2"],), T_ROBOT, Must.MUST_NOT,
             when=(AMATCH,), consequences=(tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT)),))
RS("G2", "MUST_NOT", T_ROBOT, "be re-enabled or tethered after MATCH", [G2_REQ], demand=["JUDGED"],
   consequence=("STATED", "YELLOW CARD"), when=[AMATCH])

# ---- Section 8.2.1: Only During the SANDSTORM PERIOD (G3)
G3_REQ = req("req.g3", "No defense during SANDSTORM PERIOD", (SRC["G3"],), T_ROBOT, Must.MUST_NOT,
             when=SAND_WHEN,
             demands=(in_zone(T_BUMPERS, (opp(Z_CS_LINE_PLANE), opp(Z_BEYOND_CS_LINE)), ZoneTest.PARTLY_IN),),
             consequences=(tier(give(PEN_TECH)),))
RS("G3", "MUST_NOT", T_ROBOT, "cross opponent's CARGO SHIP LINE in SANDSTORM", [G3_REQ], demand=["PLACE"],
   object=[Z_CS_LINE_PLANE, Z_BEYOND_CS_LINE], consequence=("STATED", "TECH FOUL"), when=[SANDSTORM])

# ---- Section 8.2.2: GAME PIECE Interaction (G4-G8)
ACH_CONTROLLED_GP = ach("ach.controlled-game-piece", "GAME PIECE controlled by ROBOT", (SRC["G4"],), Actor.PIECE,
                        Observed(nature=STATE, judged_by=OFF, involves=(T_GAME_PIECES,),
                                 conditions=(touches(T_GAME_PIECES, (T_ROBOT,)),
                                             touches(T_GAME_PIECES, (own(T_SCORING_STRUCT), opp(T_SCORING_STRUCT)),
                                                     touching=False, support=Support.SOME),)))
G4_LIM = lim("limit.g4", "One GAME PIECE at a time", (SRC["G4"],), ACH_CONTROLLED_GP, Measure.COUNT,
             most=C(1), when=MATCH_WHEN, judged_by=OFF, allowance=(Allowance.MOMENTARY,),
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM_OVER_LIMIT)),
                           tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.GAINS_ADVANTAGE,))))
RS("G4", "MUST_NOT", ACH_CONTROLLED_GP, "control more than 1 GAME PIECE at a time", [ACH_CONTROLLED_GP, G4_LIM],
   measure="COUNT", number=num(None, "1", "items"), exceptions=[("EXCUSED", "momentary")],
   consequence=("STATED", "FOUL per additional GAME PIECE; if strategic YELLOW CARD"), when=[WMATCH])

G5_REQ = req("req.g5", "Don't mess with opponents' scored GAME PIECES", (SRC["G5"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN, involves=(opp(T_SCORING_STRUCT), P_CARGO, P_HATCH),
             allowance=(Excuse(all_of=(Allowance.UNINTENDED, Allowance.INCONSEQUENTIAL)),),
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM), combine=REP),
                           tier(Deem(award=AW_ROCKET_RP, whom=Whom.OPPONENT_ALLIANCE, among=NA, at_violation=(), regardless=True), combine=ADD)))
RS("G5", "MUST_NOT", T_ROBOT, "remove GAME PIECE from opponent's ROCKET/CARGO SHIP", [G5_REQ], demand=["JUDGED"],
   object=[T_SCORING_STRUCT], exceptions=[("EXCUSED", "incidental contact")],
   consequence=("STATED", "FOUL per GAME PIECE and opponents awarded Complete ROCKET RP"), when=[WMATCH])

G6_REQ = req("req.g6", "No throwing HATCH PANELS", (SRC["G6"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN, involves=(P_HATCH,),
             consequences=(tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT)),))
RS("G6", "MUST_NOT", T_ROBOT, "shoot, kick, or forcefully eject HATCH PANELS", [G6_REQ], demand=["JUDGED"],
   object=[P_HATCH], consequence=("STATED", "RED CARD"), when=[WMATCH])

G7_REQ = req("req.g7", "Keep GAME PIECES in bounds", (SRC["G7"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN, involves=(P_CARGO, P_HATCH), allowance=(Allowance.UNINTENDED,),
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("G7", "MUST_NOT", T_ROBOT, "intentionally eject GAME PIECES from the FIELD", [G7_REQ], demand=["JUDGED"],
   object=[P_CARGO, P_HATCH], exceptions=[("EXCUSED", "unintentional")],
   consequence=("STATED", "FOUL per GAME PIECE"), when=[WMATCH])

G8_REQ = req("req.g8", "GAME PIECES: use as directed", (SRC["G8"],), T_ROBOT, Must.MUST_NOT,
             when=MATCH_WHEN, involves=(P_CARGO, P_HATCH), allowance=(Allowance.UNINTENDED,),
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),
                           tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT),
                                if_any=(Trigger.REPEATED, Trigger.EGREGIOUS), choice=True),
                           tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT),
                                if_any=(Trigger.REPEATED, Trigger.EGREGIOUS), choice=True)))
RS("G8", "MUST_NOT", T_ROBOT, "deliberately use GAME PIECES to ease or amplify FIELD challenges", [G8_REQ],
   demand=["JUDGED"], object=[P_CARGO, P_HATCH],
   consequence=("STATED", "FOUL per GAME PIECE; repeated or egregious YELLOW or RED CARD"), when=[WMATCH])

# ---- Section 8.2.3: Zone Specific Restrictions (G9-G14)
ACH_DEFENDING = ach("ach.defending-robot", "ROBOT across opponent CARGO SHIP LINE", (SRC["G9"],), Actor.ROBOT,
                    Observed(nature=STATE, judged_by=OFF,
                             conditions=(in_zone(T_BUMPERS, (opp(Z_CS_LINE_PLANE), opp(Z_BEYOND_CS_LINE)), ZoneTest.PARTLY_IN),)))
G9_LIM = lim("limit.g9", "One (1) defender at a time", (SRC["G9"],), ACH_DEFENDING, Measure.COUNT,
             most=C(1), per=(Per.EACH_ALLIANCE,), when=MATCH_WHEN, judged_by=OFF, allowance=(Allowance.UNINTENDED,),
             consequences=(tier(give(PEN_FOUL), give(PEN_FOUL, times=Every(interval=D(5)))),
                           tier(give(PEN_TECH, times=Every(interval=D(5))), if_any=(Trigger.OTHER_STATED,), stated="if G10 is also being violated")))
RS("G9", "MUST_NOT", ACH_DEFENDING, "have more than 1 ROBOT across opponent CARGO SHIP LINE", [ACH_DEFENDING, G9_LIM],
   measure="COUNT", number=num(None, "1", "items"), exceptions=[("EXCUSED", "forced by opponent and dedicated effort back")],
   consequence=("STATED", "FOUL plus FOUL every 5 s; TECH FOUL if G10 also violated"), when=[WMATCH])

G10_LIM = lim("limit.g10", "On defense, rein it in", (SRC["G10"],), T_ROBOT_NO_BUMPERS, Measure.EXTENSION,
              most=L(0), reference=own(T_FRAME_PERIM), when=MATCH_WHEN, judged_by=OFF,
              conditions=(in_zone(T_BUMPERS, (opp(Z_BEYOND_CS_LINE),), ZoneTest.ENTIRELY_IN),),
              allowance=(Allowance.UNINTENDED,),
              consequences=(tier(give(PEN_FOUL), give(PEN_FOUL, times=Every(interval=D(5)))),
                            tier(give(PEN_TECH, times=Every(interval=D(5))), if_any=(Trigger.OTHER_STATED,), stated="if G9 is also being violated")))
RS("G10", "MUST_NOT", T_ROBOT_NO_BUMPERS, "extend beyond FRAME PERIMETER when beyond opponent CARGO SHIP LINE", [G10_LIM],
   measure="EXTENSION", number=num(None, "0", "in"),
   conditions=[("PLACE", "BUMPERS completely beyond opponent's CARGO SHIP LINE")],
   consequence=("STATED", "FOUL plus FOUL every 5 s; TECH FOUL if G9 also violated"), when=[WMATCH])

G11_REQ = req("req.g11", "No throwing CARGO on defense", (SRC["G11"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN, involves=(P_CARGO,),
              conditions=(in_zone(T_BUMPERS, (opp(Z_CS_LINE_PLANE), opp(Z_BEYOND_CS_LINE)), ZoneTest.PARTLY_IN),),
              consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("G11", "MUST_NOT", T_ROBOT, "shoot, kick, or forcefully eject CARGO on defense", [G11_REQ], demand=["JUDGED"],
   object=[P_CARGO], conditions=[("PLACE", "BUMPERS breaking or beyond opponent's CARGO SHIP LINE")],
   consequence=("STATED", "FOUL per CARGO"), when=[WMATCH])

G12_LIM = lim("limit.g12", "Duck in the HAB ZONES", (SRC["G12"],), T_ROBOT, Measure.TOP_ABOVE,
              most=L(78), reference=T_CARPET, when=MATCH_WHEN, judged_by=OFF,
              conditions=(in_zone(T_BUMPERS, (own(Z_HAB_ZONE), opp(Z_HAB_ZONE)), ZoneTest.ENTIRELY_IN),),
              consequences=(tier(give(PEN_FOUL), combine=REP),
                            tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT),
                                 if_any=(Trigger.REPEATED, Trigger.OTHER_STATED), stated="while climbing the HAB PLATFORM", combine=REP)))
RS("G12", "MUST_NOT", T_ROBOT, "extend more than 6 ft. 6 in. above carpet in HAB ZONE", [G12_LIM],
   measure="TOP_ABOVE", number=num(None, "78", "in"),
   conditions=[("PLACE", "BUMPERS fully in either HAB ZONE")],
   consequence=("STATED", "FOUL; if repeated or while climbing HAB PLATFORM, YELLOW CARD"), when=[WMATCH])

ACH_IN_OWN_HAB = ach("ach.in-own-hab-zone", "ROBOT BUMPERS fully in own HAB ZONE", (SRC["G13"], SRC["G23"]), Actor.ROBOT,
                     Observed(nature=STATE, judged_by=OFF,
                              conditions=(in_zone(T_BUMPERS, (own(Z_HAB_ZONE),), ZoneTest.ENTIRELY_IN),)))
G13_REQ = req("req.g13", "Opponents in their HAB ZONE are off-limits", (SRC["G13"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN,
              demands=(touches(T_ROBOT, (opp(ACH_IN_OWN_HAB),)),),
              consequences=(tier(give(PEN_FOUL)),
                            tier(Deem(award=AW_CLIMB_3, whom=Whom.AFFECTED_OPPONENT_ROBOTS, among=NA, at_violation=(), regardless=True),
                                 when=LAST_30S_WHEN)))
RS("G13", "MUST_NOT", T_ROBOT, "contact opponent ROBOT whose BUMPERS are fully in their HAB ZONE", [ACH_IN_OWN_HAB, G13_REQ],
   demand=["CONTACT"], object=["ach.in-own-hab-zone:OPPONENT"],
   consequence=("STATED", "FOUL; in last 30 s contacted opponent deemed HAB Climb Level 3"), when=[WMATCH])

ACH_PARTLY_IN_HAB = ach("ach.partly-in-own-hab-zone", "ROBOT at least partially in own HAB ZONE", (SRC["G14"],), Actor.ROBOT,
                        Observed(nature=STATE, judged_by=OFF,
                                 conditions=(in_zone(T_ROBOT, (own(Z_HAB_ZONE),), ZoneTest.PARTLY_IN),)))
ACH_OUTSIDE_HAB = ach("ach.not-in-own-hab-zone", "ROBOT not in own HAB ZONE", (SRC["G14"],), Actor.ROBOT,
                      Observed(nature=STATE, judged_by=OFF,
                               conditions=(in_state(ACH_PARTLY_IN_HAB, False),)))
G14_REQ = req("req.g14", "Don't climb on each other unless in the HAB ZONE", (SRC["G14"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN,
              demands=(touches(T_ROBOT, (own(ACH_OUTSIDE_HAB),), support=Support.ALL),),
              consequences=(tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT)),))
RS("G14", "MUST_NOT", T_ROBOT, "be fully supported by partner ROBOT outside its HAB ZONE",
   [ACH_PARTLY_IN_HAB, ACH_OUTSIDE_HAB, G14_REQ], demand=["SUPPORT"],
   consequence=("STATED", "YELLOW CARD"), when=[WMATCH])

# ---- Section 8.2.4: FIELD Interaction (G15-G16)
T_G15_ACTORS = thing("thing.g15-actors", "DRIVE TEAMS, ROBOTS, and OPERATOR CONSOLES", (SRC["G15"],),
                     ThingKind.GROUPING, ET, members=(T_DRIVE_TEAM, T_ROBOT, T_OP_CONSOLE))
G15_COST = (tier(give(PEN_HELD, whom=Whom.VIOLATING_ROBOT), when=(MSTART,)),
            tier(give(PEN_FOUL), when=(WMATCH,)),
            tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT), when=(WMATCH,), if_any=(Trigger.REPEATED, Trigger.CONTINUOUS)),
            tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT), when=(WMATCH,), if_any=(Trigger.OTHER_STATED,), stated="if further damage likely", choice=True))
G15_A = req("req.g15-a", "G15-A Grabbing ARENA elements", (SRC["G15"],), T_G15_ACTORS, Must.MUST_NOT,
            when=(MSTART, WMATCH), excludes=(P_CARGO, P_HATCH, own(T_HAB), opp(T_HAB)),
            conditions=(touches(T_G15_ACTORS, (T_FIELD,)),), consequences=G15_COST)
G15_B = req("req.g15-b", "G15-B Grasping ARENA elements", (SRC["G15"],), T_G15_ACTORS, Must.MUST_NOT,
            when=(MSTART, WMATCH), excludes=(P_CARGO, P_HATCH, own(T_HAB), opp(T_HAB)),
            conditions=(touches(T_G15_ACTORS, (T_FIELD,)),), consequences=G15_COST)
G15_C = req("req.g15-c", "G15-C Attaching to ARENA elements", (SRC["G15"],), T_G15_ACTORS, Must.MUST_NOT,
            when=(MSTART, WMATCH),
            excludes=(P_CARGO, P_HATCH, own(T_HAB), opp(T_HAB), own(T_HOOK_LOOP), own(T_OUTLET), own(T_ETHERNET)),
            conditions=(touches(T_G15_ACTORS, (T_FIELD,)),), consequences=G15_COST)
G15_D = req("req.g15-d", "G15-D Hanging from ARENA elements", (SRC["G15"],), T_G15_ACTORS, Must.MUST_NOT,
            when=(MSTART, WMATCH), excludes=(P_CARGO, P_HATCH, own(T_HAB), opp(T_HAB)),
            demands=(touches(T_G15_ACTORS, (T_FIELD,), support=Support.HANGING),), consequences=G15_COST)
G15_E = req("req.g15-e", "G15-E Deforming ARENA elements", (SRC["G15"],), T_G15_ACTORS, Must.MUST_NOT,
            when=(MSTART, WMATCH), involves=(T_FIELD,), consequences=G15_COST)
G15_F = req("req.g15-f", "G15-F Becoming entangled with ARENA elements", (SRC["G15"],), T_G15_ACTORS, Must.MUST_NOT,
            when=(MSTART, WMATCH), conditions=(touches(T_G15_ACTORS, (T_FIELD,)),), consequences=G15_COST)
G15_G = req("req.g15-g", "G15-G Damaging ARENA elements", (SRC["G15"],), T_G15_ACTORS, Must.MUST_NOT,
            when=(MSTART, WMATCH), involves=(T_FIELD,), consequences=G15_COST)
G15_H = req("req.g15-h", "G15-H Repositioning GAME PIECE holders", (SRC["G15"],), T_G15_ACTORS, Must.MUST_NOT,
            when=(MSTART, WMATCH), involves=(own(T_GP_HOLDERS),), allowance=(Excuse(all_of=(Allowance.UNINTENDED, Allowance.INCONSEQUENTIAL)),), consequences=G15_COST)
RS("G15", "MUST_NOT", T_G15_ACTORS, "grab, grasp, attach, hang, deform, entangle, damage, or reposition ARENA elements",
   [T_G15_ACTORS, G15_A, G15_B, G15_C, G15_D, G15_E, G15_F, G15_G, G15_H],
   demand=["JUDGED", "SUPPORT"], object=[T_FIELD, T_GP_HOLDERS],
   consequence=("STATED", "MATCH held / FOUL / YELLOW CARD / DISABLED"), when=[MSTART, WMATCH])

G16_REQ = req("req.g16", "Don't touch opponents' ROCKETS at the end of the MATCH", (SRC["G16"],), T_ROBOT, Must.MUST_NOT,
              when=LAST_20S_WHEN, demands=(touches(T_ROBOT, (opp(T_ROCKET),)),),
              allowance=(Excuse(all_of=(Allowance.UNINTENDED, Allowance.INCONSEQUENTIAL)),),
              consequences=(tier(give(PEN_FOUL), combine=REP),
                            tier(Deem(award=AW_ROCKET_RP, whom=Whom.OPPONENT_ALLIANCE, among=NA, at_violation=(), regardless=True), combine=ADD)))
RS("G16", "MUST_NOT", T_ROBOT, "contact opponents' ROCKETS starting at T-minus 20s in Qualification", [G16_REQ],
   demand=["CONTACT"], object=["thing.rocket:OPPONENT"], exceptions=[("EXCUSED", "incidental contact")],
   consequence=("STATED", "FOUL and opponents awarded Complete ROCKET RP"), when=[LAST_20S])

# ---- Section 8.2.5: ROBOT to ROBOT Interaction (G17-G20)
ACH_FALLEN_RIGHTING = ach("ach.fallen-righting", "fallen ROBOT attempting to right itself", (SRC["G17"],), Actor.ROBOT,
                          Observed(nature=STATE, judged_by=OFF))
G17_REQ = req("req.g17", "If an opponent's down, back off", (SRC["G17"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN, demands=(touches(T_ROBOT, (opp(ACH_FALLEN_RIGHTING),)),),
              consequences=(tier(give(PEN_FOUL), combine=REP),
                            tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.OTHER_STATED,), stated="if intentional", combine=REP)))
RS("G17", "MUST_NOT", T_ROBOT, "contact fallen opponent ROBOT during 10 s righting grace period",
   [ACH_FALLEN_RIGHTING, G17_REQ], demand=["CONTACT"], object=["ach.fallen-righting:OPPONENT"],
   consequence=("STATED", "FOUL; if intentional YELLOW CARD"), when=[WMATCH])

ACH_PIN_START = ach("ach.pin-start", "ROBOT pins opponent ROBOT", (SRC["G18"],), Actor.ROBOT,
                    Observed(nature=STATE, judged_by=OFF))
ACH_APART_6FT = ach("ach.apart-6ft", "ROBOTS separated by at least 6 ft", (SRC["G18"],), Actor.ROBOT,
                    Observed(nature=STATE, judged_by=OFF))
ACH_PIN_CHASE = ach("ach.pinned-chases", "pinned ROBOT chases pinning ROBOT", (SRC["G18"],), Actor.ROBOT,
                    Observed(nature=STATE, judged_by=OFF))
ACH_PINNING = ach("ach.pinning", "pinning an opponent ROBOT", (SRC["G18"],), Actor.ROBOT,
                  Observed(nature=STATE, judged_by=OFF, involves=(opp(T_ROBOT),),
                           begun_by=(in_state(ACH_PIN_START),),
                           pauses=(Pause(on_any=(in_state(ACH_APART_6FT),),
                                         mover=ACT, resumed_by=(in_state(ACH_PIN_START),), ends_after=D(3)),),
                           ended_by=(in_state(ACH_PIN_CHASE, True, robot=OTHER),)))
G18_LIM = lim("limit.g18", "There's a 5-count on pins", (SRC["G18"],), ACH_PINNING, Measure.DURATION,
              most=D(5), when=MATCH_WHEN, judged_by=OFF,
              consequences=(tier(give(PEN_FOUL), give(PEN_FOUL, times=Every(interval=D(5)))),
                            tier(give(PEN_TECH, times=Every(interval=D(5))), if_any=(Trigger.OTHER_STATED,), stated="if G9 and/or G10 also violated"),
                            tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.CONTINUOUS,))))
# Exclusive five-count across G9, G10, G18 (G9 blue box)
EXCL_FIVE_COUNT = Exclusive(id="excl.five-count", label="only one 5-count maintained for G9, G10, and G18",
                            sources=(SRC["G9"], SRC["G10"], SRC["G18"]), rules=(G9_LIM, G10_LIM, G18_LIM))
RS("G18", "MUST_NOT", ACH_PINNING, "pin opponent ROBOT for more than 5 s",
   [ACH_PIN_START, ACH_APART_6FT, ACH_PIN_CHASE, ACH_PINNING, G18_LIM, EXCL_FIVE_COUNT],
   measure="DURATION", number=num(None, "5", "s"),
   conditions=[("PAUSES", "separated by at least 6 ft"), ("ENDS", "pinned ROBOT chases")],
   consequence=("STATED", "FOUL plus FOUL every 5 s; TECH FOUL if G9/G10; extended RED CARD"), when=[WMATCH])

G19_REQ = req("req.g19", "Don't tear others down to lift yourself up", (SRC["G19"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN, involves=(opp(T_ROBOT),),
              consequences=(tier(give(PEN_TECH), give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT)),
                            tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.OPPONENT_CANNOT_DRIVE, Trigger.OTHER_STATED), stated="if harm or incapacitation occurs")))
RS("G19", "MUST_NOT", T_ROBOT, "use strategies aimed at destruction or inhibition of ROBOTS", [G19_REQ],
   demand=["JUDGED"], object=["thing.robot:OPPONENT"],
   consequence=("STATED", "TECH FOUL and YELLOW CARD; if harm or incapacitation RED CARD"), when=[WMATCH])

G20_REQ = req("req.g20", "Stay out of other ROBOTS", (SRC["G20"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN,
              conditions=(touches(T_ROBOT, (opp(T_ROBOT),), within=(opp(Z_FRAME_PROJ),)),),
              allowance=(Allowance.UNINTENDED,),
              consequences=(tier(give(PEN_TECH), give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT)),))
RS("G20", "MUST_NOT", T_ROBOT, "initiate deliberate or damaging contact inside opponent FRAME PERIMETER", [G20_REQ],
   demand=["JUDGED"], object=["thing.robot:OPPONENT"],
   conditions=[("CONTACT", "on or inside opponent FRAME PERIMETER")],
   consequence=("STATED", "TECH FOUL and YELLOW CARD"), when=[WMATCH])

# ---- Section 8.2.6: ROBOT Restrictions (G21-G24)
G21_REQ = req("req.g21", "Keep it together", (SRC["G21"],), T_ROBOT, Must.MUST_NOT,
              when=MATCH_WHEN, allowance=(Allowance.UNINTENDED,),
              consequences=(tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT)),))
RS("G21", "MUST_NOT", T_ROBOT, "intentionally detach or leave parts on the FIELD", [G21_REQ], demand=["JUDGED"],
   exceptions=[("EXCUSED", "accidental breakage")], consequence=("STATED", "RED CARD"), when=[WMATCH])

G22_REQ = req("req.g22", "Keep your BUMPERS together", (SRC["G22"],), T_BUMPERS, Must.MUST_NOT,
              when=MATCH_WHEN, consequences=(tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT)),))
RS("G22", "MUST_NOT", T_BUMPERS, "fail such that a segment detaches or frame is exposed", [G22_REQ], demand=["JUDGED"],
   consequence=("STATED", "DISABLED"), when=[WMATCH])

ACH_SUPP_IN_HAB = ach("ach.supported-by-hab-robot", "supported by ROBOT completely in its HAB ZONE", (SRC["G23"],), Actor.ROBOT,
                      Observed(nature=STATE, judged_by=OFF,
                               conditions=(touches(T_ROBOT, (own(ACH_IN_OWN_HAB),), support=Support.SOME),)))
G23_TOP = lim("limit.g23-top", "BUMPERS top at most 7.5 in. above floor", (SRC["G23"], SRC["R25"]),
              T_BUMPERS, Measure.TOP_ABOVE, most=L(Fraction(15, 2)), reference=T_CARPET,
              when=(INSPECT, WMATCH), judged_by=OFF,
              conditions=(in_state(ACH_IN_OWN_HAB, False), in_state(ACH_SUPP_IN_HAB, False)),
              consequences=(tier(give(PEN_FOUL), combine=REP),
                            tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP)))
G23_BOT = lim("limit.g23-bot", "BUMPERS bottom at least 0 in. above floor", (SRC["G23"], SRC["R25"]),
              T_BUMPERS, Measure.BOTTOM_ABOVE, least=L(0), reference=T_CARPET,
              when=(INSPECT, WMATCH), judged_by=OFF,
              conditions=(in_state(ACH_IN_OWN_HAB, False), in_state(ACH_SUPP_IN_HAB, False)),
              consequences=(tier(give(PEN_FOUL), combine=REP),
                            tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP)))
RS("G23", "MUST", T_BUMPERS, "be in BUMPER ZONE during MATCH unless in HAB ZONE", [ACH_SUPP_IN_HAB, G23_TOP, G23_BOT],
   measure="TOP_ABOVE", number=num(None, "7 1/2", "in"),
   consequence=("STATED", "FOUL; if strategic RED CARD"), when=[WMATCH])

G24_LIM = lim("limit.g24", "Don't overextend yourself", (SRC["G24"],), T_ROBOT, Measure.EXTENSION,
              most=L(30), reference=own(T_FRAME_PERIM), when=MATCH_WHEN, judged_by=OFF,
              consequences=(tier(give(PEN_FOUL), combine=REP),
                            tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.GAINS_ADVANTAGE,), combine=REP)))
RS("G24", "MUST_NOT", T_ROBOT, "extend more than 30 in. beyond FRAME PERIMETER", [G24_LIM],
   measure="EXTENSION", number=num(None, "30", "in"),
   consequence=("STATED", "FOUL; if strategic RED CARD"), when=[WMATCH])

# ---- Section 9: Game Rules: Humans (H1-H10, H14-H16)
T_ARENA_EQUIP = thing("thing.arena-equipment", "equipment brought to the ARENA", (SRC["H1"],), ThingKind.TEAM_EQUIPMENT, ET)
T_H1_SIGNAL = thing("thing.h1-signaling", "signaling devices", (SRC["H1"],), ThingKind.TEAM_EQUIPMENT, ET, part_of=(T_ARENA_EQUIP,))
T_H1_DECOR = thing("thing.h1-decorative", "reasonable decorative items", (SRC["H1"],), ThingKind.TEAM_EQUIPMENT, ET, part_of=(T_ARENA_EQUIP,))
T_H1_DISAB = thing("thing.h1-disability", "special clothing/equipment for disability", (SRC["H1"],), ThingKind.TEAM_EQUIPMENT, ET, part_of=(T_ARENA_EQUIP,))
T_H1_STRAT = thing("thing.h1-strategy", "strategy planning/tracking devices", (SRC["H1"],), ThingKind.TEAM_EQUIPMENT, ET, part_of=(T_ARENA_EQUIP,))
T_H1_REC = thing("thing.h1-recording", "gameplay recording devices", (SRC["H1"],), ThingKind.TEAM_EQUIPMENT, ET, part_of=(T_ARENA_EQUIP,))
T_H1_PPE = thing("thing.h1-ppe", "Personal Protective Equipment", (SRC["H1"],), ThingKind.TEAM_EQUIPMENT, ET, part_of=(T_ARENA_EQUIP,))
H1_REQ = req("req.h1", "Equipment allowed in the ARENA", (SRC["H1"],), T_DRIVE_TEAM, Must.ONLY_THESE,
             among=(T_ARENA_EQUIP,),
             involves=(own(T_OP_CONSOLE), own(T_H1_SIGNAL), own(T_H1_DECOR), own(T_H1_DISAB),
                       own(T_H1_STRAT), own(T_H1_REC), own(T_H1_PPE)),
             when=(MSTART, WMATCH),
             consequences=(tier(give(PEN_HELD, whom=Whom.VIOLATING_ROBOT), when=(MSTART,)),
                           tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT), when=(WMATCH,))))
RS("H1", "ONLY_THESE", T_DRIVE_TEAM, "bring only listed equipment to the ARENA",
   [T_ARENA_EQUIP, T_H1_SIGNAL, T_H1_DECOR, T_H1_DISAB, T_H1_STRAT, T_H1_REC, T_H1_PPE, H1_REQ],
   among=[T_ARENA_EQUIP], consequence=("STATED", "MATCH will not start; during MATCH YELLOW CARD"), when=[MSTART, WMATCH])

H2_A = req("req.h2-a", "DRIVERS, COACHES, HUMAN PLAYERS between STARTING LINES", (SRC["H2"], SEC_5_1_3), T_STATION_CREW, Must.MUST,
           when=START_WHEN, demands=(in_zone(T_STATION_CREW, (own(Z_BETWEEN_START),), ZoneTest.ENTIRELY_IN),),
           consequences=(tier(give(PEN_HELD, whom=Whom.VIOLATING_ROBOT)),))
H2_B = req("req.h2-b", "TECHNICIANS in designated area outside ALLIANCE STATION", (SRC["H2"], SEC_5_1_3), T_TECH, Must.MUST,
           when=START_WHEN, demands=(in_zone(T_TECH, (own(Z_TECH_AREA),), ZoneTest.ENTIRELY_IN),),
           consequences=(tier(give(PEN_HELD, whom=Whom.VIOLATING_ROBOT)),))
RS("H2", "MUST", T_DRIVE_TEAM, "be in starting positions prior to MATCH", [H2_A, H2_B], demand=["PLACE"],
   consequence=("STATED", "MATCH will not start"), when=[MSTART])

H3_REQ = req("req.h3", "Leave the GAME PIECES alone prior to MATCH", (SRC["H3"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=START_WHEN, involves=(P_CARGO, P_HATCH),
             consequences=(tier(give(PEN_HELD, whom=Whom.VIOLATING_ROBOT)),))
RS("H3", "MUST_NOT", T_DRIVE_TEAM, "rearrange staged GAME PIECES prior to MATCH", [H3_REQ], demand=["JUDGED"],
   object=[P_CARGO, P_HATCH], consequence=("STATED", "MATCH will not start"), when=[MSTART])

H4_REQ = req("req.h4", "ROBOT operated solely by DRIVERS and/or HUMAN PLAYERS of that team", (SRC["H4"],),
             T_ROBOT, Must.ONLY_THESE, among=(T_DRIVE_TEAM,), involves=(own(T_DRIVERS_HPS),),
             when=MATCH_WHEN, consequences=(tier(give(PEN_DISABLED, whom=Whom.VIOLATING_ROBOT)),))
RS("H4", "ONLY_THESE", T_ROBOT, "be operated solely by team's DRIVERS and HUMAN PLAYERS", [H4_REQ],
   among=[T_DRIVE_TEAM], object=[T_DRIVERS_HPS], consequence=("STATED", "DISABLED"), when=[WMATCH])

H5_REQ = req("req.h5", "Wireless devices not allowed for DRIVE TEAMS", (SRC["H5"],), T_DRIVE_TEAM, Must.MUST_NOT,
             when=MATCH_WHEN, consequences=(tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT)),))
RS("H5", "MUST_NOT", T_DRIVE_TEAM, "use electronic devices able to receive external communications", [H5_REQ],
   demand=["JUDGED"], consequence=("STATED", "YELLOW CARD"), when=[WMATCH])

H6_A = req("req.h6-station", "DRIVERS, COACHES, HPs may not contact outside ALLIANCE STATION", (SRC["H6"],),
           T_STATION_CREW, Must.MUST_NOT, when=MATCH_WHEN,
           demands=(in_zone(T_STATION_CREW, (own(Z_OUTSIDE_AS),), ZoneTest.PARTLY_IN),),
           allowance=(Allowance.SAFETY, Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL))),
           consequences=(tier(give(PEN_FOUL)),))
H6_B = req("req.h6-tech", "TECHNICIANS may not contact outside designated area", (SRC["H6"],),
           T_TECH, Must.MUST_NOT, when=MATCH_WHEN,
           demands=(in_zone(T_TECH, (own(Z_OUTSIDE_TECH),), ZoneTest.PARTLY_IN),),
           allowance=(Allowance.SAFETY, Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL))),
           consequences=(tier(give(PEN_FOUL)),))
RS("H6", "MUST_NOT", T_DRIVE_TEAM, "contact anything outside assigned area during MATCH",
   [Z_OUTSIDE_AS, Z_OUTSIDE_TECH, H6_A, H6_B], demand=["PLACE"],
   consequence=("STATED", "FOUL"), when=[WMATCH])

H7_REQ = req("req.h7", "GAME PIECES through LOADING STATIONS only", (SRC["H7"],), T_TEAM_MEMBERS, Must.ONLY_THESE,
             among=(T_GAME_PIECES,), involves=(ROUTE_LS,), when=MATCH_WHEN,
             consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("H7", "ONLY_THESE", T_TEAM_MEMBERS, "enter GAME PIECES onto FIELD through LOADING STATIONS only", [T_TEAM_MEMBERS, H7_REQ],
   among=[T_GAME_PIECES], object=[ROUTE_LS], consequence=("STATED", "FOUL per GAME PIECE"), when=[WMATCH])

H8_REQ = req("req.h8", "COACHES, no GAME PIECES", (SRC["H8"],), T_COACH, Must.MUST_NOT,
             when=MATCH_WHEN, demands=(touches(T_COACH, (P_CARGO, P_HATCH)),),
             allowance=(Allowance.SAFETY,), consequences=(tier(give(PEN_FOUL, times=Times.PER_ITEM)),))
RS("H8", "MUST_NOT", T_COACH, "touch GAME PIECES during MATCH", [H8_REQ], demand=["CONTACT"],
   object=[P_CARGO, P_HATCH], exceptions=[("EXCUSED", "safety purposes")],
   consequence=("STATED", "FOUL per instance"), when=[WMATCH])

T_H9_ACTORS = thing("thing.h9-actors", "COACHES, DRIVERS, HUMAN PLAYERS, and OPERATOR CONSOLE", (SRC["H9"],),
                    ThingKind.GROUPING, ET, members=(T_STATION_CREW, T_OP_CONSOLE))
H9_REQ = req("req.h9", "Between the STARTING LINES during SANDSTORM", (SRC["H9"],), T_H9_ACTORS, Must.MUST_NOT,
             when=SAND_WHEN, demands=(in_zone(T_H9_ACTORS, (own(Z_START_LINE_PLANE),), ZoneTest.PARTLY_IN),),
             allowance=(Allowance.SAFETY, Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL))),
             consequences=(tier(give(PEN_TECH)),))
RS("H9", "MUST_NOT", T_H9_ACTORS, "break STARTING LINE vertical planes during SANDSTORM", [T_H9_ACTORS, H9_REQ],
   demand=["PLACE"], object=[Z_START_LINE_PLANE], consequence=("STATED", "TECH FOUL"), when=[SANDSTORM])

H10_REQ = req("req.h10", "No peeking over ALLIANCE WALL during SANDSTORM", (SRC["H10"],), T_STATION_CREW, Must.MUST_NOT,
              when=SAND_WHEN, consequences=(tier(give(PEN_TECH)),))
RS("H10", "MUST_NOT", T_STATION_CREW, "look over ALLIANCE WALL during SANDSTORM", [H10_REQ], demand=["JUDGED"],
   consequence=("STATED", "TECH FOUL"), when=[SANDSTORM])

H14_REQ = req("req.h14", "Don't mess with GAME PIECES", (SRC["H14"],), T_TEAM_MEMBERS, Must.MUST_NOT,
              when=ALWAYS_WHEN, involves=(P_CARGO, P_HATCH),
              consequences=(tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT)),))
RS("H14", "MUST_NOT", T_TEAM_MEMBERS, "modify GAME PIECES in any way", [H14_REQ], demand=["JUDGED"],
   object=[P_CARGO, P_HATCH], consequence=("STATED", "RED CARD"), when=[ALWAYS])

H15_REQ = req("req.h15", "No throwing HATCH PANELS by humans", (SRC["H15"],), T_TEAM_MEMBERS, Must.MUST_NOT,
              when=ALWAYS_WHEN, involves=(P_HATCH,),
              consequences=(tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT)),))
RS("H15", "MUST_NOT", T_TEAM_MEMBERS, "throw HATCH PANELS", [H15_REQ], demand=["JUDGED"],
   object=[P_HATCH], consequence=("STATED", "RED CARD"), when=[ALWAYS])

H16_REQ = req("req.h16", "Don't bang on the glass", (SRC["H16"],), T_TEAM_MEMBERS, Must.MUST_NOT,
              when=ALWAYS_WHEN, conditions=(touches(T_TEAM_MEMBERS, (own(T_PS_WINDOW),)),),
              consequences=(tier(give(PEN_WARN, whom=Whom.VIOLATING_ROBOT), combine=REP),
                            tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT), if_any=(Trigger.REPEATED,), combine=REP)))
RS("H16", "MUST_NOT", T_TEAM_MEMBERS, "strike or hit PLAYER STATION plastic windows", [H16_REQ], demand=["JUDGED"],
   object=[T_PS_WINDOW], consequence=("STATED", "verbal warning; subsequent YELLOW CARD"), when=[ALWAYS])

# =====================================================================================================================
# Pass 7b. Robot Construction Rules (R1-R16, R24-R40, R43-R100), I1, T1, and Pass 8 cross-references
# =====================================================================================================================
INSP_WHEN = (INSPECT,)

# ---- Section 10.2: General ROBOT Design (R1-R5)
R1_REQ = req("req.r1", "ROBOT must have a FRAME PERIMETER in BUMPER ZONE", (SRC["R1"],), T_ROBOT_NO_BUMPERS, Must.MUST,
             when=(INSPECT, MSTART), judged_by=INSP,
             demands=(in_zone(T_FRAME_PERIM, (own(Z_BUMPER_ZONE),), ZoneTest.ENTIRELY_IN),))
RS("R1", "MUST", T_ROBOT_NO_BUMPERS, "have FRAME PERIMETER in BUMPER ZONE", [R1_REQ], demand=["PLACE"],
   object=[T_FRAME_PERIM, Z_BUMPER_ZONE], when=[INSPECT, MSTART])

R2_LIM = lim("limit.r2", "no extension outside FRAME PERIMETER in STARTING CONFIGURATION", (SRC["R2"],),
             T_ROBOT, Measure.EXTENSION, most=L(0), reference=own(T_FRAME_PERIM),
             excludes=(T_BUMPERS,), when=(INSPECT, MSTART), judged_by=INSP)
RS("R2", "MUST_NOT", T_ROBOT, "extend outside FRAME PERIMETER in STARTING CONFIGURATION", [R2_LIM],
   measure="EXTENSION", number=num(None, "0", "in"), exceptions=[("LEFT_OUT", "BUMPERS and minor protrusions")],
   when=[INSPECT, MSTART])

R3_PERIM = lim("limit.r3-perimeter", "starting FRAME PERIMETER at most 120 in.", (SRC["R3"],),
               T_FRAME_PERIM, Measure.PERIMETER, most=L(120), when=(INSPECT, MSTART), judged_by=INSP)
R3_HEIGHT = lim("limit.r3-height", "starting ROBOT height at most 4 ft.", (SRC["R3"],),
                T_ROBOT, Measure.HEIGHT, most=L(4, "ft"), when=(INSPECT, MSTART), judged_by=INSP)
RS("R3", "MUST_NOT", T_FRAME_PERIM, "have FRAME PERIMETER > 120 in. in STARTING CONFIGURATION", [R3_PERIM],
   measure="PERIMETER", number=num(None, "120", "in"), when=[INSPECT, MSTART])
RS("R3", "MUST_NOT", T_ROBOT, "be more than 4 ft. tall in STARTING CONFIGURATION", [R3_HEIGHT],
   measure="HEIGHT", number=num(None, "4", "ft"), when=[INSPECT, MSTART])

R4_LIM = lim("limit.r4", "ROBOT extension at most 30 in. beyond FRAME PERIMETER", (SRC["R4"],),
             T_ROBOT, Measure.EXTENSION, most=L(30), reference=own(T_FRAME_PERIM), when=INSP_WHEN, judged_by=INSP)
RS("R4", "MUST_NOT", T_ROBOT, "extend more than 30 in. beyond FRAME PERIMETER", [R4_LIM],
   measure="EXTENSION", number=num(None, "30", "in"), when=[INSPECT])

R5_LIM = lim("limit.r5", "ROBOT weight at most 125 lbs.", (SRC["R5"],), T_ROBOT, Measure.MASS,
             most=M(125), excludes=(T_BUMPERS, T_BATTERY, T_BATTERY_CONN), when=INSP_WHEN, judged_by=INSP)
R5_CABLE = lim("limit.r5-battery-cable", "excluded battery connector cable at most 12 in. per leg", (SRC["R5"],),
               T_BATTERY_CONN, Measure.LENGTH, most=L(12), per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
RS("R5", "MUST_NOT", T_ROBOT, "exceed 125 lbs. excluding BUMPERS and battery", [R5_LIM, R5_CABLE],
   measure="MASS", number=num(None, "125", "lb"), exceptions=[("LEFT_OUT", "BUMPERS, battery and Anderson connector")],
   when=[INSPECT])

# ---- Section 10.3: ROBOT Safety & Damage Prevention (R6-R11)
R6_LIM = lim("limit.r6", "HATCH PANEL launch at most 3 ft. beyond FRAME PERIMETER", (SRC["R6"],),
             T_ROBOT, Measure.DISTANCE, most=L(3, "ft"), reference=own(T_FRAME_PERIM), when=INSP_WHEN, judged_by=INSP)
RS("R6", "MUST_NOT", T_ROBOT, "be designed to shoot a HATCH PANEL > 3 ft. beyond FRAME PERIMETER", [R6_LIM],
   measure="DISTANCE", number=num(None, "3", "ft"), when=[INSPECT])

T_TRACTION = thing("thing.traction-devices", "traction devices", (SRC["R7"],), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
R7_REQ = req("req.r7", "traction devices must not damage ARENA", (SRC["R7"],), T_TRACTION, Must.MUST_NOT,
             when=INSP_WHEN, judged_by=INSP)
RS("R7", "MUST_NOT", T_TRACTION, "have surface features that could damage ARENA", [T_TRACTION, R7_REQ],
   demand=["JUDGED"], when=[INSPECT])

R8_REQ = req("req.r8", "protrusions and exposed surfaces must not pose hazards", (SRC["R8"],), T_ROBOT, Must.MUST_NOT,
             when=INSP_WHEN, judged_by=INSP)
RS("R8", "MUST_NOT", T_ROBOT, "have hazardous protrusions or exposed surfaces", [R8_REQ], demand=["JUDGED"], when=[INSPECT])

R9_REQ = req("req.r9", "no hazardous materials, unsafe parts, or interference", (SRC["R9"],), T_ROBOT, Must.MUST_NOT,
             when=INSP_WHEN, judged_by=INSP)
RS("R9", "MUST_NOT", T_ROBOT, "use hazardous materials or unsafe/interfering parts", [R9_REQ], demand=["JUDGED"], when=[INSPECT])

R10_REQ = req("req.r10", "allow removal of GAME PIECES and ROBOT while DISABLED", (SRC["R10"],), T_ROBOT, Must.MUST,
              when=INSP_WHEN, judged_by=INSP, involves=(P_CARGO, P_HATCH))
RS("R10", "MUST", T_ROBOT, "allow removal of GAME PIECES and ROBOT while powered off", [R10_REQ], demand=["JUDGED"], when=[INSPECT])

T_LUBRICANT = thing("thing.lubricant", "lubricants", (SRC["R11"],), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
R11_REQ = req("req.r11", "lubricants only to reduce friction and not contaminate", (SRC["R11"],), T_LUBRICANT, Must.MUST_NOT,
              when=(INSPECT, WMATCH), judged_by=INSP)
RS("R11", "MUST_NOT", T_LUBRICANT, "contaminate FIELD or other ROBOTS", [T_LUBRICANT, R11_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

# ---- Section 10.4: Budget Constraints & Fabrication Schedule (R12-R16)
T_ROBOT_ITEM = thing("thing.robot-item", "ROBOT item", (SRC["R12"], SRC["R13"], SRC["R14"]), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_KOP_ITEM = thing("thing.kop-item", "current year KOP item", (SRC["R12"], gloss("KOP")), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT_ITEM,), term="KOP")
T_UNDER_5 = thing("thing.item-under-5-usd", "item less than $5 USD", (SRC["R12"],), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT_ITEM,))
R12_LIM = lim("limit.r12", "total ROBOT cost at most $5500 USD", (SRC["R12"],), T_ROBOT, Measure.COST,
              most=Money(5500), excludes=(T_KOP_ITEM, T_UNDER_5), when=INSP_WHEN, judged_by=INSP)
RS("R12", "MUST_NOT", T_ROBOT, "exceed $5500 USD total cost", [T_ROBOT_ITEM, T_KOP_ITEM, T_UNDER_5, R12_LIM],
   measure="COST", number=num(None, "5500", "USD"), when=[INSPECT])

R13_LIM = lim("limit.r13", "individual non-KOP item FMV at most $500 USD", (SRC["R13"],), T_ROBOT_ITEM, Measure.COST,
              most=Money(500), per=(Per.EACH_ITEM,), excludes=(T_KOP_ITEM,), when=INSP_WHEN, judged_by=INSP)
RS("R13", "MUST_NOT", T_ROBOT_ITEM, "exceed $500 USD Fair Market Value", [R13_LIM],
   measure="COST", number=num(None, "500", "USD"), when=[INSPECT])

R14_REQ = req("req.r14", "BOM cost based on unit Fair Market Value", (SRC["R14"],), T_ROBOT_ITEM, Must.MUST,
              when=INSP_WHEN, judged_by=INSP)
RS("R14", "MUST", T_ROBOT_ITEM, "calculate BOM cost from unit FMV", [R14_REQ], demand=["JUDGED"], when=[INSPECT])

R15_REQ = req("req.r15", "physical ROBOT elements created before Kickoff prohibited", (SRC["R15"],), T_ROBOT, Must.MUST_NOT,
              excludes=(own(T_OP_CONSOLE), own(T_BUMPERS), own(T_BATTERY), own(T_BATTERY_CONN)), when=INSP_WHEN, judged_by=INSP)
RS("R15", "MUST_NOT", T_ROBOT, "use physical ROBOT elements created before Kickoff", [R15_REQ], demand=["JUDGED"], when=[INSPECT])

R16_REQ = req("req.r16", "pre-Kickoff software/designs only if publicly available before Kickoff", (SRC["R16"],), T_ROBOT, Must.MUST,
              when=INSP_WHEN, judged_by=INSP)
RS("R16", "MUST", T_ROBOT, "only use pre-Kickoff software/designs if publicly available", [R16_REQ], demand=["JUDGED"], when=[INSPECT])

# ---- Section 10.5: BUMPER Rules (R24-R33)
T_BUMPER_WOOD = thing("thing.bumper-wood", "BUMPER plywood backing", (SRC["R31"],), ThingKind.ROBOT_PART, ER, part_of=(T_BUMPERS,))
T_BUMPER_HARD = thing("thing.bumper-hard-parts", "hard BUMPER parts", (SRC["R31"],), ThingKind.ROBOT_PART, ER, part_of=(T_BUMPERS,))
T_BUMPER_NOODLE = thing("thing.bumper-noodle", "BUMPER pool noodle cushion", (SRC["R31"], SRC["R32"]), ThingKind.ROBOT_PART, ER, part_of=(T_BUMPERS,))
T_BUMPER_CLOTH = thing("thing.bumper-cloth", "BUMPER cloth covering", (SRC["R31"],), ThingKind.ROBOT_PART, ER, part_of=(T_BUMPERS,))
T_BUMPER_NUM = thing("thing.bumper-team-number", "BUMPER team number", (SRC["R28"], SRC["R29"]), ThingKind.ROBOT_PART, ER, part_of=(T_BUMPER_CLOTH,))
T_BUMPER_LOGO = thing("thing.bumper-first-logo", "BUMPER FIRST logo", (SRC["R28"],), ThingKind.ROBOT_PART, ER, part_of=(T_BUMPER_CLOTH,))

R24_LIM = lim("limit.r24-corner", "at least 6 in. of BUMPER on each side of outside corners", (SRC["R24"],),
              T_BUMPERS, Measure.LENGTH, least=L(6), per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R24_GAP = lim("limit.r24-gap", "BUMPER within 1/4 in. of FRAME PERIMETER corner", (SRC["R24"],),
              T_BUMPERS, Measure.DISTANCE, most=L(Fraction(1, 4)), reference=own(T_FRAME_PERIM),
              per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
RS("R24", "MUST", T_BUMPERS, "protect outside corners with >= 6 in. within 1/4 in. of corner", [R24_LIM, R24_GAP],
   measure="LENGTH", number=num("6", None, "in"), when=[INSPECT])

# R25 is entered jointly with G23 (G23_TOP, G23_BOT cite both G23 and R25)
RS("R25", "MUST", T_BUMPERS, "be within BUMPER ZONE (0 to 7 1/2 in.)", [G23_TOP, G23_BOT],
   measure="TOP_ABOVE", number=num(None, "7 1/2", "in"), when=[INSPECT, WMATCH])

R26_REQ = req("req.r26", "BUMPERS must not be articulated", (SRC["R26"],), T_BUMPERS, Must.MUST_NOT,
              when=INSP_WHEN, judged_by=INSP)
RS("R26", "MUST_NOT", T_BUMPERS, "be articulated relative to FRAME PERIMETER", [R26_REQ], demand=["JUDGED"], when=[INSPECT])

R27_REQ = req("req.r27", "BUMPERS designed for quick and easy installation and removal", (SRC["R27"],), T_BUMPERS, Must.MUST,
              when=INSP_WHEN, judged_by=INSP)
RS("R27", "MUST", T_BUMPERS, "be designed for quick and easy installation and removal", [R27_REQ], demand=["JUDGED"], when=[INSPECT])

R28_REQ = req("req.r28", "BUMPERS display Red/Blue and only permitted markings", (SRC["R28"],), T_BUMPERS, Must.MUST,
              when=INSP_WHEN, judged_by=INSP)
R28_LOGO = lim("limit.r28-logo", "FIRST logo width 4 3/4 in. to 5 1/4 in.", (SRC["R28"],),
               T_BUMPER_LOGO, Measure.WIDTH, least=L(Fraction(19, 4)), most=L(Fraction(21, 4)),
               per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
RS("R28", "MUST", T_BUMPERS, "display Red or Blue and only permitted markings", [T_BUMPER_LOGO, R28_REQ, R28_LOGO],
   demand=["JUDGED"], measure="WIDTH", number=num("4 3/4", "5 1/4", "in"), when=[INSPECT])

R29_H = lim("limit.r29-height", "team number numerals at least 4 in. high", (SRC["R29"],),
            T_BUMPER_NUM, Measure.HEIGHT, least=L(4), per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R29_W = lim("limit.r29-stroke", "team number stroke width at least 1/2 in.", (SRC["R29"],),
            T_BUMPER_NUM, Measure.THICKNESS, least=L(Fraction(1, 2)), per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R29_REQ = req("req.r29-display", "team numbers unambiguous, Arabic numerals, not wrapping sharp corners", (SRC["R29"],),
              T_BUMPER_NUM, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R29", "MUST", T_BUMPER_NUM, "display team numbers >= 4 in. tall, >= 1/2 in. stroke",
   [T_BUMPER_NUM, R29_H, R29_W, R29_REQ], demand=["JUDGED"], measure="HEIGHT", number=num("4", None, "in"), when=[INSPECT])

R30_LIM = lim("limit.r30", "each set of BUMPERS weighs at most 15 lbs.", (SRC["R30"],),
              T_BUMPERS, Measure.MASS, most=M(15), when=INSP_WHEN, judged_by=INSP)
RS("R30", "MUST_NOT", T_BUMPERS, "weigh more than 15 lbs. per set", [R30_LIM],
   measure="MASS", number=num(None, "15", "lb"), when=[INSPECT])

R31_WOOD_THK = lim("limit.r31-a-thick", "BUMPER plywood 3/4 in. nominal thick", (SRC["R31"],),
                   T_BUMPER_WOOD, Measure.THICKNESS, least=L(Fraction(3, 4)), most=L(Fraction(3, 4)),
                   basis=MAKER, per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R31_WOOD_H = lim("limit.r31-a-height", "BUMPER plywood 5 in. +/- 1/2 in. tall", (SRC["R31"],),
                 T_BUMPER_WOOD, Measure.HEIGHT, least=L(Fraction(9, 2)), most=L(Fraction(11, 2)),
                 per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R31_HARD_EXT = lim("limit.r31-b-hard-ext", "hard BUMPER parts extend at most 1 in. beyond FRAME PERIMETER", (SRC["R31"],),
                   T_BUMPER_HARD, Measure.EXTENSION, most=L(1), reference=own(T_FRAME_PERIM),
                   per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R31_NOODLE_EXT = lim("limit.r31-c-noodle-ext", "pool noodles extend at most 2 1/2 in. beyond plywood", (SRC["R31"],),
                     T_BUMPER_NOODLE, Measure.EXTENSION, most=L(Fraction(5, 2)), reference=own(T_BUMPER_WOOD),
                     per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R31_REQ = req("req.r31-constr", "BUMPER wood, noodle, cloth, and rigid attachment construction", (SRC["R31"],),
              T_BUMPERS, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R31", "MUST", T_BUMPERS, "be constructed with 3/4 in. plywood, 5 in. tall, <= 1 in. hard ext, <= 2 1/2 in. noodle ext",
   [T_BUMPER_WOOD, T_BUMPER_HARD, T_BUMPER_NOODLE, T_BUMPER_CLOTH,
    R31_WOOD_THK, R31_WOOD_H, R31_HARD_EXT, R31_NOODLE_EXT, R31_REQ],
   demand=["JUDGED"], measure="EXTENSION", number=num(None, "1", "in"), when=[INSPECT])

R32_REQ = req("req.r32", "corner joints between BUMPERS filled with pool noodle", (SRC["R32"],),
              T_BUMPER_NOODLE, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R32", "MUST", T_BUMPER_NOODLE, "fill corner joints between BUMPERS", [R32_REQ], demand=["JUDGED"], when=[INSPECT])

R33_END = lim("limit.r33-end", "at least 1/2 in. at each end of BUMPER wood backed by FRAME PERIMETER", (SRC["R33"],),
              T_BUMPER_WOOD, Measure.LENGTH, least=L(Fraction(1, 2)), per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R33_GAP = lim("limit.r33-gap", "gap between backing and frame <= 1/4 in. deep (or <= 8 in. wide)", (SRC["R33"],),
              T_BUMPER_WOOD, Measure.DEPTH, most=L(Fraction(1, 4)),
              per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
RS("R33", "MUST", T_BUMPER_WOOD, "be supported >= 1/2 in. at ends with gap <= 1/4 in. deep or <= 8 in. wide",
   [R33_END, R33_GAP], measure="LENGTH", number=num("1/2", None, "in"), when=[INSPECT])

# ---- Section 10.6: Motors & Actuators (R34-R38, Tables 10-1 & 10-2)
T_ACTUATOR = thing("thing.actuator", "motor or actuator", (SRC["R34"],), ThingKind.ROBOT_PART, ER,
                   part_of=(T_ROBOT, T_MC_HOLDER))
T_MOTOR_LEGAL = []
_MOTOR_LABELS = {17: "PWM COTS servos", 18: "COTS sensor integral motors"}
for _idx, _row in enumerate(table_rows("Table 10-1")[1:], 1):
    _name = _MOTOR_LABELS.get(_idx, _row["values"][0])
    _m = thing(f"thing.motor-t10-1-{_idx}", _name, (SRC["R34"], T_10_1), ThingKind.ROBOT_PART, ER,
               part_of=(T_ACTUATOR, T_MC_HOLDER, T_RELAY_HOLDER, T_PCM_CH_HOLDER))
    T_MOTOR_LEGAL.append(_m)
    S(f"st.table-10-1-{_idx}", "Table 10-1", _row["quote"], "IS", _m, "permitted motor/actuator", rows=[_m])

T_FAN = T_MOTOR_LEGAL[14]
T_SERVO = T_MOTOR_LEGAL[16]
T_COMPRESSOR = T_MOTOR_LEGAL[18]
T_ELEC_SOL = T_MOTOR_LEGAL[13]

R34_REQ = req("req.r34", "Only permitted motors and actuators from Table 10-1", (SRC["R34"], T_10_1),
              T_ROBOT, Must.ONLY_THESE, among=(T_ACTUATOR,), involves=tuple(own(m) for m in T_MOTOR_LEGAL),
              when=INSP_WHEN, judged_by=INSP)
R34_SOL_STROKE = lim("limit.r34-solenoid-stroke", "electrical solenoid stroke at most 1 in. nominal", (SRC["R34"], T_10_1),
                     T_ELEC_SOL, Measure.LENGTH, most=L(1), basis=MAKER, per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R34_SOL_PWR = lim("limit.r34-solenoid-power", "electrical solenoid input power at most 10 W at 12 VDC", (SRC["R34"], T_10_1),
                  T_ELEC_SOL, Measure.POWER, most=Power(10, "W"), basis=MAKER, per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R34_SERVO_COST = lim("limit.r34-servo-cost", "PWM COTS servo retail cost < $75", (SRC["R34"], T_10_1),
                     T_SERVO, Measure.COST, most=Money(75), edges=Edges.BREAKS, per=(Per.EACH_ITEM,), when=INSP_WHEN, judged_by=INSP)
R34_COMP_COUNT = lim("limit.r34-compressor-count", "at most 1 compressor", (SRC["R34"], T_10_1, SRC["R86"]),
                     T_COMPRESSOR, Measure.COUNT, most=C(1), when=INSP_WHEN, judged_by=INSP)
RS("R34", "ONLY_THESE", T_ROBOT, "use only motors and actuators in Table 10-1",
   [T_ACTUATOR, R34_REQ, R34_SOL_STROKE, R34_SOL_PWR, R34_SERVO_COST, R34_COMP_COUNT],
   among=[T_ACTUATOR], when=[INSPECT])

R35_REQ = req("req.r35", "motors, servos, and electric solenoids must not be modified", (SRC["R35"],),
              T_ACTUATOR, Must.MUST_NOT, when=INSP_WHEN, judged_by=INSP)
RS("R35", "MUST_NOT", T_ACTUATOR, "modify integral mechanical/electrical system of motors", [R35_REQ],
   demand=["JUDGED"], when=[INSPECT])

T_PWR_REG = thing("thing.power-regulator", "power regulating device", (SRC["R36"],), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_MOTOR_CTRL = thing("thing.motor-controller", "Motor Controller", (SRC["R36"], T_10_2, T_10_3),
                     ThingKind.ROBOT_PART, ER, part_of=(T_PWR_REG, T_BREAKER_HOLDER))
T_RELAY_MOD = thing("thing.relay-module", "Relay Module", (SRC["R36"], T_10_2, T_10_3),
                    ThingKind.ROBOT_PART, ER, part_of=(T_PWR_REG, T_BREAKER_HOLDER))
T_PCM = thing("thing.pcm", "Pneumatics Control Module (PCM)", (SRC["R36"], T_10_2, T_10_3, gloss("PCM")),
              ThingKind.ROBOT_PART, ER, part_of=(T_PWR_REG, T_BREAKER_HOLDER), term="PCM")
R36_REQ = req("req.r36", "Only permitted power regulating devices", (SRC["R36"],), T_ROBOT, Must.ONLY_THESE,
              among=(T_PWR_REG,), involves=(own(T_MOTOR_CTRL), own(T_RELAY_MOD), own(T_PCM)), when=INSP_WHEN, judged_by=INSP)
RS("R36", "ONLY_THESE", T_ROBOT, "use only permitted motor controllers, relays, and PCMs",
   [T_PWR_REG, T_MOTOR_CTRL, T_RELAY_MOD, T_PCM, R36_REQ], among=[T_PWR_REG], when=[INSPECT])

R37_LIM = lim("limit.r37-one-load", "one electrical load per power regulating device unless noted", (SRC["R37"], T_10_2),
              T_ACTUATOR, Measure.COUNT, most=C(1), per=(T_MC_HOLDER,), when=INSP_WHEN, judged_by=INSP)
R37_REQ = req("req.r37-table", "power regulating device allotments per Table 10-2", (SRC["R37"], T_10_2),
              T_PWR_REG, Must.MUST, when=INSP_WHEN, judged_by=INSP)
for _idx, _row in enumerate(table_rows("Table 10-2")[1:], 1):
    S(f"st.table-10-2-{_idx}", "Table 10-2", _row["quote"], "IS", T_PWR_REG, "allotment", rows=[R37_LIM, R37_REQ])
RS("R37", "MUST", T_PWR_REG, "control electrical loads per Table 10-2 (1 per device unless noted)",
   [R37_LIM, R37_REQ], demand=["JUDGED"], measure="COUNT", number=num(None, "1", "items"), when=[INSPECT])

R38_REQ = req("req.r38", "servos connected only to roboRIO PWM, WCP Spartan, or REV Servo Power Module", (SRC["R38"],),
              T_SERVO, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R38", "MUST", T_SERVO, "connect only to listed servo ports", [R38_REQ], demand=["JUDGED"], when=[INSPECT])

# ---- Section 10.7: Power Distribution (R39-R40, R43-R63, Tables 10-3 & 10-4) — applies ALWAYS per §10.7
R39_V = lim("limit.r39-voltage", "ROBOT battery nominal 12V", (SRC["R39"], SEC_10_7),
            T_BATTERY, Measure.VOLTAGE, least=Voltage(12), most=Voltage(12), basis=MAKER, when=ALWAYS_WHEN, judged_by=INSP)
R39_CAP = lim("limit.r39-capacity", "ROBOT battery 17Ah to 18.2Ah at 20-hour rate", (SRC["R39"], SEC_10_7),
              T_BATTERY, Measure.CHARGE, least=Charge(17, "Ah"), most=Charge(Fraction(91, 5), "Ah"),
              basis=MAKER, when=ALWAYS_WHEN, judged_by=INSP)
R39_MASS = lim("limit.r39-mass", "ROBOT battery nominal weight 11 to 14.5 lbs.", (SRC["R39"], SEC_10_7),
               T_BATTERY, Measure.MASS, least=M(11), most=M(Fraction(29, 2)), basis=MAKER, when=ALWAYS_WHEN, judged_by=INSP)
R39_REQ = req("req.r39-sla", "ROBOT battery non-spillable SLA, rectangular, nut-and-bolt terminals", (SRC["R39"], SEC_10_7),
              T_BATTERY, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R39", "MUST", T_BATTERY, "be 12V 17-18.2Ah 11-14.5lb SLA battery", [R39_V, R39_CAP, R39_MASS, R39_REQ],
   demand=["JUDGED"], measure="VOLTAGE", number=num("12", "12", "V"), when=[ALWAYS])

T_USB_BATT = thing("thing.usb-battery-pack", "COTS USB battery pack", (SRC["R40"],), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
R40_WH = lim("limit.r40-energy", "USB battery pack capacity <= 100 Wh", (SRC["R40"], SEC_10_7),
             T_USB_BATT, Measure.ENERGY, most=Energy(100, "Wh"), basis=MAKER, per=(Per.EACH_ITEM,), when=ALWAYS_WHEN, judged_by=INSP)
R40_CURR = lim("limit.r40-current", "USB battery pack max 2.5 A per port", (SRC["R40"], SEC_10_7),
               T_USB_BATT, Measure.CURRENT, most=Current(Fraction(5, 2)), basis=MAKER, per=(Per.EACH_ITEM,), when=ALWAYS_WHEN, judged_by=INSP)
R40_REQ = req("req.r40-fasten", "USB battery packs securely fastened and unmodified COTS cables", (SRC["R40"], SEC_10_7),
              T_USB_BATT, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R40", "MUST", T_USB_BATT, "be <= 100 Wh, <= 2.5 A per port, securely fastened", [T_USB_BATT, R40_WH, R40_CURR, R40_REQ],
   demand=["JUDGED"], measure="ENERGY", number=num(None, "100", "Wh"), when=[ALWAYS])

T_ANY_BATT = thing("thing.any-battery", "battery on ROBOT", (SRC["R43"],), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
R43_REQ = req("req.r43", "only batteries allowed per R39 and R40", (SRC["R43"], SEC_10_7),
              T_ROBOT, Must.ONLY_THESE, among=(T_ANY_BATT,), involves=(own(T_BATTERY), own(T_USB_BATT)), when=ALWAYS_WHEN, judged_by=INSP)
RS("R43", "ONLY_THESE", T_ROBOT, "carry only R39 and R40 batteries", [T_ANY_BATT, R43_REQ], among=[T_ANY_BATT], when=[ALWAYS])

R44_REQ = req("req.r44", "ROBOT battery secured against dislodging in any orientation", (SRC["R44"], SEC_10_7),
              T_BATTERY, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R44", "MUST", T_BATTERY, "be secured in any orientation", [R44_REQ], demand=["JUDGED"], when=[ALWAYS])

R45_REQ = req("req.r45", "battery and main breaker terminals fully insulated", (SRC["R45"], SEC_10_7),
              T_BATTERY, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R45", "MUST", T_BATTERY, "have terminals and main breaker connections insulated", [R45_REQ], demand=["JUDGED"], when=[ALWAYS])

T_ENERGY_SRC = thing("thing.non-elec-energy", "stored mechanical or pneumatic energy source", (SRC["R46"],), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_EN_AIR = thing("thing.energy-compressed-air", "compressed air per R86/R87", (SRC["R46"],), ThingKind.ROBOT_PART, ER, part_of=(T_ENERGY_SRC,))
T_EN_GRAV = thing("thing.energy-altitude", "ROBOT center of gravity altitude", (SRC["R46"],), ThingKind.ROBOT_PART, ER, part_of=(T_ENERGY_SRC,))
T_EN_DEF = thing("thing.energy-deformation", "deformation of ROBOT parts", (SRC["R46"],), ThingKind.ROBOT_PART, ER, part_of=(T_ENERGY_SRC,))
T_EN_SHOCK = thing("thing.energy-gas-shock", "closed-loop COTS pneumatic gas shocks", (SRC["R46"],), ThingKind.ROBOT_PART, ER, part_of=(T_ENERGY_SRC,))
T_EN_WHEEL = thing("thing.energy-pneumatic-wheel", "air-filled pneumatic wheels", (SRC["R46"],), ThingKind.ROBOT_PART, ER, part_of=(T_ENERGY_SRC,))
R46_REQ = req("req.r46", "only permitted non-electrical energy sources", (SRC["R46"], SEC_10_7),
              T_ROBOT, Must.ONLY_THESE, among=(T_ENERGY_SRC,),
              involves=(own(T_EN_AIR), own(T_EN_GRAV), own(T_EN_DEF), own(T_EN_SHOCK), own(T_EN_WHEEL)), when=ALWAYS_WHEN, judged_by=INSP)
RS("R46", "ONLY_THESE", T_ROBOT, "use only listed non-electrical energy sources",
   [T_ENERGY_SRC, T_EN_AIR, T_EN_GRAV, T_EN_DEF, T_EN_SHOCK, T_EN_WHEEL, R46_REQ], among=[T_ENERGY_SRC], when=[ALWAYS])

T_MAIN_BREAKER = thing("thing.main-breaker", "120A main circuit breaker", (SRC["R47"], SRC["R50"]), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_PDP = thing("thing.pdp", "Power Distribution Panel (PDP)", (SRC["R47"], SRC["R48"], gloss("PDP")),
              ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), term="PDP")
T_MAIN_WIRE = thing("thing.main-power-wire", "main power copper wire", (SRC["R47"],), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
R47_BATT = lim("limit.r47-battery-count", "exactly 1 ROBOT battery", (SRC["R47"], SEC_10_7),
               T_BATTERY, Measure.COUNT, least=C(1), most=C(1), when=ALWAYS_WHEN, judged_by=INSP)
R47_BRK = lim("limit.r47-breaker-count", "exactly 1 120A main circuit breaker", (SRC["R47"], SRC["R50"], SEC_10_7),
              T_MAIN_BREAKER, Measure.COUNT, least=C(1), most=C(1), when=ALWAYS_WHEN, judged_by=INSP)
R47_PDP = lim("limit.r47-pdp-count", "exactly 1 CTR Electronics PDP", (SRC["R47"], SEC_10_7),
              T_PDP, Measure.COUNT, least=C(1), most=C(1), when=ALWAYS_WHEN, judged_by=INSP)
R47_WIRE = lim("limit.r47-wire-gauge", "main power wire 6 AWG or larger", (SRC["R47"], SEC_10_7),
               T_MAIN_WIRE, Measure.WIRE_GAUGE, most=WireGauge(6), basis=MAKER, per=(Per.EACH_ITEM,), when=ALWAYS_WHEN, judged_by=INSP)
RS("R47", "MUST", T_PDP, "connect 1 battery, SB connector, 1 120A breaker, 1 PDP with >= 6 AWG wire",
   [T_MAIN_BREAKER, T_PDP, T_MAIN_WIRE, R47_BATT, R47_BRK, R47_PDP, R47_WIRE],
   measure="COUNT", number=num("1", "1", "items"), when=[ALWAYS])

R48_REQ = req("req.r48", "all circuits powered by single protected PDP WAGO pair", (SRC["R48"], SEC_10_7),
              T_PDP, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R48", "MUST", T_PDP, "source all circuits from single protected PDP WAGO pair", [R48_REQ], demand=["JUDGED"], when=[ALWAYS])

R49_REQ = req("req.r49", "all wiring and electrical devices isolated from ROBOT frame", (SRC["R49"], SEC_10_7),
              T_ROBOT, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R49", "MUST", T_ROBOT, "electrically isolate all wiring and devices from frame", [R49_REQ], demand=["JUDGED"], when=[ALWAYS])

R50_REQ = req("req.r50", "120A circuit breaker quickly and safely accessible from exterior", (SRC["R50"], SEC_10_7),
              T_MAIN_BREAKER, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R50", "MUST", T_MAIN_BREAKER, "be quickly and safely accessible from exterior", [R50_REQ], demand=["JUDGED"], when=[ALWAYS])

R51_REQ = req("req.r51", "PDP, wiring, and circuit breakers easily visible for Inspection", (SRC["R51"], SEC_10_7),
              T_PDP, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R51", "MUST", T_PDP, "be easily visible with wiring and breakers for Inspection", [R51_REQ], demand=["JUDGED"], when=[ALWAYS])

T_CUSTOM_CIRCUIT = thing("thing.custom-circuit", "CUSTOM CIRCUIT", (SRC["R52"], T_10_2, T_10_3, gloss("CUSTOM CIRCUIT")),
                         ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT, T_BREAKER_HOLDER), term="CUSTOM CIRCUIT")
R52_LIM = lim("limit.r52", "CUSTOM CIRCUITS voltage at most 24V", (SRC["R52"], SEC_10_7),
              T_CUSTOM_CIRCUIT, Measure.VOLTAGE, most=Voltage(24), per=(Per.EACH_ITEM,), when=ALWAYS_WHEN, judged_by=INSP)
RS("R52", "MUST_NOT", T_CUSTOM_CIRCUIT, "produce voltages exceeding 24V", [T_CUSTOM_CIRCUIT, R52_LIM],
   measure="VOLTAGE", number=num(None, "24", "V"), when=[ALWAYS])

T_ROBORIO = thing("thing.roborio", "National Instruments roboRIO", (SRC["R53"], SRC["R64"]), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
R53_REQ = req("req.r53", "roboRIO powered solely from dedicated PDP terminals", (SRC["R53"], SEC_10_7),
              T_ROBORIO, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R53", "MUST", T_ROBORIO, "connect power to dedicated PDP roboRIO terminals", [T_ROBORIO, R53_REQ], demand=["JUDGED"], when=[ALWAYS])

T_RADIO = thing("thing.wireless-bridge", "OpenMesh Wireless Bridge (Radio)", (SRC["R54"], SRC["R65"]), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_VRM = thing("thing.vrm", "Voltage Regulator Module (VRM)", (SRC["R54"], SRC["R55"], T_10_3, gloss("VRM")),
              ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT, T_BREAKER_HOLDER), term="VRM")
R54_REQ = req("req.r54", "Wireless Bridge powered solely from VRM 12V 2A output", (SRC["R54"], SEC_10_7),
              T_RADIO, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R54", "MUST", T_RADIO, "be powered solely by VRM 12V 2A output", [T_RADIO, T_VRM, R54_REQ], demand=["JUDGED"], when=[ALWAYS])

R55_REQ = req("req.r55", "radio VRM connected to dedicated PDP VRM/PCM terminals", (SRC["R55"], SEC_10_7),
              T_VRM, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R55", "MUST", T_VRM, "connect to dedicated PDP VRM/PCM terminals", [R55_REQ], demand=["JUDGED"], when=[ALWAYS])

T_PDP_WIRE = thing("thing.pdp-wago-wire", "wire in PDP WAGO connector", (SRC["R56"],), ThingKind.ROBOT_PART, ER, part_of=(T_WAGO_HOLDER,))
R56_LIM = lim("limit.r56", "only 1 wire per PDP WAGO connector", (SRC["R56"], SEC_10_7),
              T_PDP_WIRE, Measure.COUNT, most=C(1), per=(T_WAGO_HOLDER,), when=ALWAYS_WHEN, judged_by=INSP)
RS("R56", "MUST", T_PDP_WIRE, "connect at most 1 wire per PDP WAGO connector", [T_PDP_WIRE, R56_LIM],
   measure="COUNT", number=num(None, "1", "items"), when=[ALWAYS])

T_BRK_VB3 = thing("thing.breaker-vb3a", "Snap Action VB3-A Series F57 breaker", (SRC["R57"],), ThingKind.ROBOT_PART, ER, part_of=(T_BREAKER_HOLDER,))
T_BRK_MX5 = thing("thing.breaker-mx5", "Snap Action MX5-A or MX5-L Series breaker", (SRC["R57"],), ThingKind.ROBOT_PART, ER, part_of=(T_BREAKER_HOLDER,))
R57_REQ = req("req.r57", "only permitted Snap Action PDP circuit breakers", (SRC["R57"], SEC_10_7),
              T_PDP, Must.ONLY_THESE, among=(T_BREAKER_HOLDER,), involves=(own(T_BRK_VB3), own(T_BRK_MX5)), when=ALWAYS_WHEN, judged_by=INSP)
R57_MAX = lim("limit.r57-mx5-rating", "MX5 breaker rating at most 40A", (SRC["R57"], SEC_10_7),
              T_BRK_MX5, Measure.CURRENT, most=Current(40), basis=MAKER, per=(Per.EACH_ITEM,), when=ALWAYS_WHEN, judged_by=INSP)
RS("R57", "ONLY_THESE", T_PDP, "use only Snap Action VB3-A F57 or MX5-A/L <= 40A breakers",
   [T_BRK_VB3, T_BRK_MX5, R57_REQ, R57_MAX], among=[T_BREAKER_HOLDER], when=[ALWAYS])

T_PDP_FUSE = thing("thing.pdp-fuse", "PDP fuse", (SRC["R58"],), ThingKind.ROBOT_PART, ER, part_of=(T_PDP,))
R58_REQ = req("req.r58", "PDP fuses replaced only with functionally identical mini blade fuses", (SRC["R58"], SEC_10_7),
              T_PDP_FUSE, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R58", "MUST", T_PDP_FUSE, "be replaced only with matching mini automotive blade fuses", [T_PDP_FUSE, R58_REQ],
   demand=["JUDGED"], when=[ALWAYS])

R59_MC = lim("limit.r59-mc", "1 Motor Controller per breaker (up to 40A)", (SRC["R59"], T_10_3, SEC_10_7),
             T_MOTOR_CTRL, Measure.COUNT, most=C(1), per=(T_BREAKER_HOLDER,), when=ALWAYS_WHEN, judged_by=INSP)
R59_CC = lim("limit.r59-custom", "1 CUSTOM CIRCUIT per breaker (up to 40A)", (SRC["R59"], T_10_3, SEC_10_7),
             T_CUSTOM_CIRCUIT, Measure.COUNT, most=C(1), per=(T_BREAKER_HOLDER,), when=ALWAYS_WHEN, judged_by=INSP)
R59_REQ = req("req.r59-table", "each branch circuit protected by 1 PDP breaker per Table 10-3", (SRC["R59"], T_10_3, SEC_10_7),
              T_BREAKER_HOLDER, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
for _idx, _row in enumerate(table_rows("Table 10-3")[1:], 1):
    S(f"st.table-10-3-{_idx}", "Table 10-3", _row["quote"], "IS", T_BREAKER_HOLDER, "branch circuit protection",
      rows=[R59_MC, R59_CC, R59_REQ])
RS("R59", "MUST", T_BREAKER_HOLDER, "protect each branch circuit with 1 breaker per Table 10-3",
   [R59_MC, R59_CC, R59_REQ], demand=["JUDGED"], measure="COUNT", number=num(None, "1", "items"), when=[ALWAYS])

T_CIRCUIT_WIRE = thing("thing.circuit-wire", "circuit wire", (SRC["R60"], T_10_4), ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
R60_REQ = req("req.r60", "all circuits wired with appropriately sized copper wire per Table 10-4", (SRC["R60"], T_10_4, SEC_10_7),
              T_CIRCUIT_WIRE, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
for _idx, _row in enumerate(table_rows("Table 10-4")[1:], 1):
    S(f"st.table-10-4-{_idx}", "Table 10-4", _row["quote"], "IS", T_CIRCUIT_WIRE, "minimum wire size", rows=[R60_REQ])
RS("R60", "MUST", T_CIRCUIT_WIRE, "use minimum wire size per Table 10-4", [T_CIRCUIT_WIRE, R60_REQ],
   demand=["JUDGED"], when=[ALWAYS])

R61_REQ = req("req.r61", "intermediate branch circuit elements appropriately gauged/rated", (SRC["R61"], SEC_10_7),
              T_CIRCUIT_WIRE, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R61", "MUST", T_CIRCUIT_WIRE, "use appropriately gauged/rated intermediate elements", [R61_REQ], demand=["JUDGED"], when=[ALWAYS])

R62_REQ = req("req.r62", "constant-polarity non-SIGNAL LEVEL wiring color-coded", (SRC["R62"], SEC_10_7),
              T_CIRCUIT_WIRE, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R62", "MUST", T_CIRCUIT_WIRE, "color-code constant polarity non-SIGNAL LEVEL wiring", [R62_REQ], demand=["JUDGED"], when=[ALWAYS])

R63_REQ = req("req.r63", "CUSTOM CIRCUITS must not alter power pathways", (SRC["R63"], SEC_10_7),
              T_CUSTOM_CIRCUIT, Must.MUST_NOT, when=ALWAYS_WHEN, judged_by=INSP)
RS("R63", "MUST_NOT", T_CUSTOM_CIRCUIT, "directly alter power pathways", [R63_REQ], demand=["JUDGED"], when=[ALWAYS])

# ---- Section 10.8: Control, Command & Signals System (R64-R80)
R64_LIM = lim("limit.r64", "exactly 1 programmable National Instruments roboRIO", (SRC["R64"],),
              T_ROBORIO, Measure.COUNT, least=C(1), most=C(1), when=INSP_WHEN, judged_by=INSP)
R64_REQ = req("req.r64-image", "roboRIO image version FRC_roboRIO_2019_v14 or later", (SRC["R64"],),
              T_ROBORIO, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R64", "MUST", T_ROBORIO, "control ROBOT via 1 roboRIO with 2019_v14 or later image", [R64_LIM, R64_REQ],
   demand=["JUDGED"], measure="COUNT", number=num("1", "1", "items"), when=[INSPECT])

R65_LIM = lim("limit.r65", "exactly 1 OpenMesh Wireless Bridge (OM5P-AN or OM5P-AC)", (SRC["R65"],),
              T_RADIO, Measure.COUNT, least=C(1), most=C(1), when=(INSPECT, WMATCH), judged_by=INSP)
RS("R65", "MUST", T_RADIO, "use 1 OpenMesh Wireless Bridge configured for team", [R65_LIM],
   measure="COUNT", number=num("1", "1", "items"), when=[INSPECT, WMATCH])

R66_REQ = req("req.r66", "roboRIO Ethernet connected to Wireless Bridge 18-24 vPOE port", (SRC["R66"],),
              T_ROBORIO, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R66", "MUST", T_ROBORIO, "connect Ethernet port to Wireless Bridge 18-24 vPOE port", [R66_REQ], demand=["JUDGED"], when=[INSPECT])

R67_BW = lim("limit.r67-bandwidth", "communication bandwidth at most 4 Mbits/second", (SRC["R67"],),
             T_RADIO, Measure.DATA_RATE, most=DataRate(4, "Mbit/s"), when=MATCH_WHEN, judged_by=FSYS)
R67_PORTS = req("req.r67-ports", "communication restricted to Table 4-1 / R67-A network ports", (SRC["R67"], T_4_1, SEC_4_11),
                T_RADIO, Must.MUST, when=MATCH_WHEN, judged_by=FSYS)
for _idx, _row in enumerate(table_rows("Table 4-1")[1:], 1):
    S(f"st.table-4-1-{_idx}", "Table 4-1", _row["quote"], "IS", T_RADIO, "open FMS port", rows=[R67_PORTS])
RS("R67", "MUST_NOT", T_RADIO, "exceed 4 Mbits/s or use unlisted ports", [R67_BW, R67_PORTS],
   demand=["JUDGED"], measure="DATA_RATE", number=num(None, "4", "Mbit/s"), when=[WMATCH])

R68_REQ = req("req.r68", "roboRIO, Driver Station, Wireless Bridge configured for team number", (SRC["R68"],),
              T_ROBORIO, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R68", "MUST", T_ROBORIO, "be configured to correspond to team number", [R68_REQ], demand=["JUDGED"], when=[INSPECT])

R69_REQ = req("req.r69", "all signals originate from OPERATOR CONSOLE via ARENA Ethernet", (SRC["R69"],),
              T_OP_CONSOLE, Must.MUST, when=MATCH_WHEN, judged_by=OFF)
RS("R69", "MUST", T_OP_CONSOLE, "originate all signals transmitted via ARENA Ethernet", [R69_REQ], demand=["JUDGED"], when=[WMATCH])

R70_REQ = req("req.r70", "no other wireless communication to, from, or within ROBOT", (SRC["R70"],),
              T_ROBOT, Must.MUST_NOT, when=(INSPECT, WMATCH), judged_by=INSP)
RS("R70", "MUST_NOT", T_ROBOT, "use wireless communication except R65/R69", [R70_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

R71_REQ = req("req.r71", "Wireless Bridge diagnostic lights visible to ARENA personnel", (SRC["R71"],),
              T_RADIO, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R71", "MUST", T_RADIO, "be mounted with diagnostic lights visible", [R71_REQ], demand=["JUDGED"], when=[INSPECT])

T_RSL = thing("thing.rsl", "ROBOT Signal Light (RSL)", (SRC["R72"], gloss("RSL")),
              ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,), term="RSL")
R72_LIM = lim("limit.r72-count", "1 or 2 ROBOT Signal Lights (RSL)", (SRC["R72"],),
              T_RSL, Measure.COUNT, least=C(1), most=C(2), when=INSP_WHEN, judged_by=INSP)
R72_REQ = req("req.r72-wire", "RSL visible at 3 ft, connected to roboRIO RSL port, wired solid", (SRC["R72"],),
              T_RSL, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R72", "MUST", T_RSL, "use 1 to 2 RSLs visible from 3 ft and wired to roboRIO", [T_RSL, R72_LIM, R72_REQ],
   demand=["JUDGED"], measure="COUNT", number=num("1", "2", "items"), when=[INSPECT])

T_CORE_CTRL = thing("thing.core-control-system", "core control system devices", (SRC["R73"],), ThingKind.GROUPING, ER,
                    members=(T_ROBORIO, T_PDP, T_PCM, T_VRM, T_RSL, T_MAIN_BREAKER, T_MOTOR_CTRL, T_RELAY_MOD, T_RADIO, T_BATTERY))
R73_REQ = req("req.r73", "core control system devices shall not be tampered with or modified", (SRC["R73"],),
              T_CORE_CTRL, Must.MUST_NOT, when=INSP_WHEN, judged_by=INSP)
RS("R73", "MUST_NOT", T_CORE_CTRL, "be tampered with, modified, or adjusted except R73-A..P", [T_CORE_CTRL, R73_REQ],
   demand=["JUDGED"], when=[INSPECT])

R74_REQ = req("req.r74", "no 12VDC power or relay/motor outputs directly connected to roboRIO", (SRC["R74"],),
              T_ROBORIO, Must.MUST_NOT, when=INSP_WHEN, judged_by=INSP)
RS("R74", "MUST_NOT", T_ROBORIO, "have 12VDC power or outputs connected except designated input", [R74_REQ], demand=["JUDGED"], when=[INSPECT])

R75_REQ = req("req.r75", "relays, servo and PWM motor controllers connected to roboRIO ports or MXP", (SRC["R75"],),
              T_PWR_REG, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R75", "MUST", T_PWR_REG, "connect to corresponding roboRIO ports or legal MXP", [R75_REQ], demand=["JUDGED"], when=[INSPECT])

R76_REQ = req("req.r76", "motors controlled via MXP connected directly, via passive conductors, or approved active device", (SRC["R76"],),
              T_PWR_REG, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R76", "MUST", T_PWR_REG, "connect MXP motor control via approved method", [R76_REQ], demand=["JUDGED"], when=[INSPECT])

R77_REQ = req("req.r77", "CAN motor controller controlled via PWM or CAN-bus from roboRIO, not both", (SRC["R77"],),
              T_MOTOR_CTRL, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R77", "MUST", T_MOTOR_CTRL, "use PWM or CAN-bus from roboRIO, not both simultaneously", [R77_REQ], demand=["JUDGED"], when=[INSPECT])

R78_REQ = req("req.r78", "PCM controlled via CAN-bus from roboRIO", (SRC["R78"],),
              T_PCM, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R78", "MUST", T_PCM, "be controlled via CAN-bus from roboRIO", [R78_REQ], demand=["JUDGED"], when=[INSPECT])

R79_REQ = req("req.r79", "PDP CAN interface connected to roboRIO CAN-bus", (SRC["R79"],),
              T_PDP, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R79", "MUST", T_PDP, "connect CAN interface to roboRIO CAN-bus", [R79_REQ], demand=["JUDGED"], when=[INSPECT])

R80_REQ = req("req.r80", "CAN-bus connected to roboRIO CAN port without interfering devices", (SRC["R80"],),
              T_ROBORIO, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("R80", "MUST", T_ROBORIO, "connect CAN-bus to CAN port with no interfering devices", [R80_REQ], demand=["JUDGED"], when=[INSPECT])

# ---- Section 10.9: Pneumatic System (R81-R94) — applies ALWAYS per §10.9
T_PNEU = thing("thing.pneumatic-item", "pneumatic item", (SRC["R81"], SRC["R82"], SRC["R83"], SRC["R84"]),
               ThingKind.ROBOT_PART, ER, part_of=(T_ROBOT,))
T_PNEU_VENT = thing("thing.pneumatic-vent-plug", "pneumatic pressure vent plug", (SRC["R84"], SRC["R85"], SRC["R93"]),
                    ThingKind.ROBOT_PART, ER, part_of=(T_PNEU,))
T_PNEU_RELIEF = thing("thing.pneumatic-relief-valve", "pressure relief valve", (SRC["R84"], SRC["R85"], SRC["R91"]),
                      ThingKind.ROBOT_PART, ER, part_of=(T_PNEU,))
T_PNEU_SOL = thing("thing.pneumatic-solenoid", "pneumatic solenoid valve", (SRC["R84"], SRC["R94"]),
                   ThingKind.ROBOT_PART, ER, part_of=(T_PNEU, T_RELAY_HOLDER, T_PCM_CH_HOLDER))
T_PNEU_TUBE = thing("thing.pneumatic-tubing", "pneumatic tubing", (SRC["R84"],), ThingKind.ROBOT_PART, ER, part_of=(T_PNEU,))
T_PNEU_GAUGE = thing("thing.pneumatic-gauge", "pressure gauge", (SRC["R84"], SRC["R85"], SRC["R90"]),
                     ThingKind.ROBOT_PART, ER, part_of=(T_PNEU,))
T_PNEU_REG = thing("thing.pneumatic-regulator", "primary pressure regulator", (SRC["R84"], SRC["R85"], SRC["R88"]),
                   ThingKind.ROBOT_PART, ER, part_of=(T_PNEU,))
T_PNEU_SWITCH = thing("thing.pneumatic-switch", "Nason pressure switch", (SRC["R85"], SRC["R92"]),
                      ThingKind.ROBOT_PART, ER, part_of=(T_PNEU,))
T_PNEU_OTHER = thing("thing.pneumatic-other-permitted", "other R84 permitted pneumatic components", (SRC["R84"],),
                     ThingKind.ROBOT_PART, ER, part_of=(T_PNEU,))

R81_REQ = req("req.r81", "no pneumatic parts other than those permitted in Section 10.9", (SRC["R81"], SRC["R84"], SEC_10_9),
              T_ROBOT, Must.ONLY_THESE, among=(T_PNEU,),
              involves=(own(T_PNEU_VENT), own(T_PNEU_RELIEF), own(T_PNEU_SOL), own(T_PNEU_TUBE), own(T_PNEU_GAUGE),
                        own(T_PNEU_REG), own(T_PNEU_SWITCH), own(T_COMPRESSOR), own(T_PNEU_OTHER)),
              when=ALWAYS_WHEN, judged_by=INSP)
RS("R81", "ONLY_THESE", T_ROBOT, "use only permitted pneumatic parts", [T_PNEU, R81_REQ], among=[T_PNEU], when=[ALWAYS])

R82_LIM = lim("limit.r82", "pneumatic items rated >= 125 psi (or >= 70 psi downstream)", (SRC["R82"], SEC_10_9),
              T_PNEU, Measure.PRESSURE, least=Pressure(125, "psi"), basis=MAKER, per=(Per.EACH_ITEM,),
              or_meets=(Bound(basis=MAKER, least=Pressure(70, "psi"), most=UNB, edges=Edges.ALLOWED),),
              when=ALWAYS_WHEN, judged_by=INSP)
RS("R82", "MUST", T_PNEU, "be COTS rated >= 125 psi (or >= 70 psi downstream)", [R82_LIM],
   measure="PRESSURE", number=num("125", None, "psi"), when=[ALWAYS])

R83_REQ = req("req.r83", "pneumatic COMPONENTS used in original unaltered condition", (SRC["R83"], SEC_10_9),
              T_PNEU, Must.MUST_NOT, when=ALWAYS_WHEN, judged_by=INSP)
RS("R83", "MUST_NOT", T_PNEU, "alter pneumatic COMPONENTS except R83-A..E", [R83_REQ], demand=["JUDGED"], when=[ALWAYS])

R84_SOL = lim("limit.r84-c-solenoid", "solenoid port <= 1/8 in. or tubing <= 1/4 in. OD", (SRC["R84"], SEC_10_9),
              T_PNEU_SOL, Measure.DIAMETER, most=L(Fraction(1, 8)),
              or_meets=(Bound(basis=MAKER, least=UNB, most=L(Fraction(1, 4)), edges=Edges.ALLOWED),),
              basis=MAKER, per=(Per.EACH_ITEM,), when=ALWAYS_WHEN, judged_by=INSP)
R84_TUBE = lim("limit.r84-d-tubing", "pneumatic tubing max 1/4 in. OD", (SRC["R84"], SEC_10_9),
               T_PNEU_TUBE, Measure.DIAMETER, most=L(Fraction(1, 4)), basis=MAKER, per=(Per.EACH_ITEM,),
               when=ALWAYS_WHEN, judged_by=INSP)
R84_REG = lim("limit.r84-h-reg", "regulator max outlet pressure <= 60 psi", (SRC["R84"], SRC["R88"], SEC_10_9),
              T_PNEU_REG, Measure.PRESSURE, most=Pressure(60, "psi"), basis=SET, per=(Per.EACH_ITEM,),
              when=ALWAYS_WHEN, judged_by=INSP)
RS("R84", "ONLY_THESE", T_ROBOT, "permitted pneumatic system items R84-A..M",
   [T_PNEU_VENT, T_PNEU_RELIEF, T_PNEU_SOL, T_PNEU_TUBE, T_PNEU_GAUGE, T_PNEU_REG, T_PNEU_OTHER,
    R81_REQ, R84_SOL, R84_TUBE, R84_REG], among=[T_PNEU], when=[ALWAYS])

R85_REQ = req("req.r85", "required pneumatic circuit items when pneumatics are used", (SRC["R85"], SEC_10_9),
              T_ROBOT, Must.MUST,
              conditions=(meas(T_PNEU, Measure.COUNT, least=C(1)),),
              when=ALWAYS_WHEN, judged_by=INSP)
RS("R85", "MUST", T_ROBOT, "include required pneumatic circuit items A-G", [T_PNEU_SWITCH, R85_REQ],
   demand=["JUDGED"], when=[ALWAYS])

R86_FLOW = lim("limit.r86-flow", "compressor flow rate <= 1.10 cfm @ 12VDC", (SRC["R86"], SEC_10_9),
               T_COMPRESSOR, Measure.FLOW, most=Flow(Fraction(11, 10), "cfm"), basis=MAKER,
               when=ALWAYS_WHEN, judged_by=INSP)
RS("R86", "MUST_NOT", T_COMPRESSOR, "exceed 1 onboard compressor or 1.10 cfm @ 12VDC", [R34_COMP_COUNT, R86_FLOW],
   measure="FLOW", number=num(None, "1.10", "cfm"), when=[ALWAYS])

R87_LIM = lim("limit.r87", "stored air pressure <= 120 psi, onboard only", (SRC["R87"], SEC_10_9),
              T_ROBOT, Measure.PRESSURE, most=Pressure(120, "psi"), when=ALWAYS_WHEN, judged_by=INSP)
RS("R87", "MUST_NOT", T_ROBOT, "store air pressure > 120 psi or off-board", [R87_LIM],
   measure="PRESSURE", number=num(None, "120", "psi"), when=[ALWAYS])

R88_REQ = req("req.r88-single-reg", "working pressure <= 60 psi via single primary relieving regulator", (SRC["R88"], SEC_10_9),
              T_PNEU_REG, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R88", "MUST_NOT", T_PNEU_REG, "exceed 60 psi working pressure; single primary regulator", [R84_REG, R88_REQ],
   demand=["JUDGED"], measure="PRESSURE", number=num(None, "60", "psi"), when=[ALWAYS])

R89_REQ = req("req.r89", "only listed items upstream of primary regulator", (SRC["R89"], SEC_10_9),
              T_PNEU, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R89", "MUST", T_PNEU, "place only listed items upstream of regulator", [R89_REQ], demand=["JUDGED"], when=[ALWAYS])

R90_REQ = req("req.r90", "pressure gauges easily visible upstream and downstream", (SRC["R90"], SEC_10_9),
              T_PNEU_GAUGE, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R90", "MUST", T_PNEU_GAUGE, "be placed in easily visible locations upstream and downstream", [R90_REQ],
   demand=["JUDGED"], when=[ALWAYS])

R91_LIM = lim("limit.r91-relief", "relief valve set to release at 125 psi", (SRC["R91"], SEC_10_9),
              T_PNEU_RELIEF, Measure.PRESSURE, most=Pressure(125, "psi"), basis=SET, when=ALWAYS_WHEN, judged_by=INSP)
R91_REQ = req("req.r91-attach", "relief valve attached directly to compressor via hard fittings", (SRC["R91"], SEC_10_9),
              T_PNEU_RELIEF, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R91", "MUST", T_PNEU_RELIEF, "attach directly to compressor and release at 125 psi", [R91_LIM, R91_REQ],
   demand=["JUDGED"], measure="PRESSURE", number=num(None, "125", "psi"), when=[ALWAYS])

R92_REQ = req("req.r92", "pressure switch Nason SM-2B-115R/443 on high-pressure side", (SRC["R92"], SEC_10_9),
              T_PNEU_SWITCH, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R92", "MUST", T_PNEU_SWITCH, "be Nason SM-2B-115R/443 connected to high-pressure side and PCM/roboRIO",
   [R92_REQ], demand=["JUDGED"], when=[ALWAYS])

R93_REQ = req("req.r93", "pressure vent plug vents all stored pressure and is easily accessible", (SRC["R93"], SEC_10_9),
              T_PNEU_VENT, Must.MUST, when=ALWAYS_WHEN, judged_by=INSP)
RS("R93", "MUST", T_PNEU_VENT, "vent all stored pressure and be visible and accessible", [R93_REQ],
   demand=["JUDGED"], when=[ALWAYS])

R94_REQ = req("req.r94", "outputs from multiple solenoid valves must not be plumbed together", (SRC["R94"], SEC_10_9),
              T_PNEU_SOL, Must.MUST_NOT, when=ALWAYS_WHEN, judged_by=INSP)
RS("R94", "MUST_NOT", T_PNEU_SOL, "plumb outputs from multiple solenoid valves together", [R94_REQ],
   demand=["JUDGED"], when=[ALWAYS])

# ---- Section 10.10: OPERATOR CONSOLE (R95-R100)
R95_REQ = req("req.r95", "NI Driver Station software rev 19.0 or newer only", (SRC["R95"],),
              T_OP_CONSOLE, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
RS("R95", "MUST", T_OP_CONSOLE, "use NI Driver Station software rev 19.0 or newer", [R95_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

R96_REQ = req("req.r96", "OPERATOR CONSOLE includes clearly visible graphic display", (SRC["R96"],),
              T_OP_CONSOLE, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
RS("R96", "MUST", T_OP_CONSOLE, "include clearly visible Driver Station diagnostic display", [R96_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

R97_REQ = req("req.r97", "Driver Station interfaces with FMS via PLAYER STATION Ethernet cable only", (SRC["R97"],),
              T_OP_CONSOLE, Must.MUST, when=(INSPECT, WMATCH), judged_by=INSP)
RS("R97", "MUST", T_OP_CONSOLE, "interface with FMS only via PLAYER STATION Ethernet cable", [R97_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

R98_L = lim("limit.r98-a-length", "OPERATOR CONSOLE length <= 60 in.", (SRC["R98"],),
            T_OP_CONSOLE, Measure.WIDTH, most=L(60), when=(INSPECT, WMATCH), judged_by=INSP)
R98_D = lim("limit.r98-b-depth", "OPERATOR CONSOLE depth <= 14 in.", (SRC["R98"],),
            T_OP_CONSOLE, Measure.DEPTH, most=L(14), when=(INSPECT, WMATCH), judged_by=INSP)
R98_H = lim("limit.r98-c-height", "OPERATOR CONSOLE height <= 6 ft. 6 in. above floor", (SRC["R98"],),
            T_OP_CONSOLE, Measure.TOP_ABOVE, most=L(78), reference=T_CARPET, when=(INSPECT, WMATCH), judged_by=INSP)
R98_REQ = req("req.r98-d-attach", "OPERATOR CONSOLE must not attach to FIELD except per G15", (SRC["R98"],),
              T_OP_CONSOLE, Must.MUST_NOT, excludes=(own(T_HOOK_LOOP), own(T_OUTLET), own(T_ETHERNET)),
              when=(INSPECT, WMATCH), judged_by=INSP)
RS("R98", "MUST_NOT", T_OP_CONSOLE, "exceed 60 in. x 14 in. x 6 ft. 6 in. or attach to FIELD",
   [R98_L, R98_D, R98_H, R98_REQ], demand=["JUDGED"], measure="WIDTH", number=num(None, "60", "in"), when=[INSPECT, WMATCH])

R99_REQ = req("req.r99", "no other wireless communications on OPERATOR CONSOLE", (SRC["R99"],),
              T_OP_CONSOLE, Must.MUST_NOT, when=(INSPECT, WMATCH), judged_by=INSP)
RS("R99", "MUST_NOT", T_OP_CONSOLE, "use wireless communications other than FIELD system", [R99_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

R100_REQ = req("req.r100", "OPERATOR CONSOLE no hazardous materials, unsafe conditions, or interference", (SRC["R100"],),
               T_OP_CONSOLE, Must.MUST_NOT, when=(INSPECT, WMATCH), judged_by=INSP)
RS("R100", "MUST_NOT", T_OP_CONSOLE, "use hazardous materials or cause unsafe conditions/interference", [R100_REQ], demand=["JUDGED"], when=[INSPECT, WMATCH])

# ---- Section 11: Inspection (I1) & Section 12: Tournaments (T1)
I1_REQ = req("req.i1", "ROBOT built by team to play DESTINATION: DEEP SPACE with basic systems", (SRC["I1"],),
             T_ROBOT, Must.MUST, when=INSP_WHEN, judged_by=INSP)
RS("I1", "MUST", T_ROBOT, "be built by team with power, comms, control, BUMPERS, movement", [I1_REQ], demand=["JUDGED"], when=[INSPECT])

T1_COST = CostOnRules(id="cost.t1", label="Egregious or repeated violations of any rule", sources=(SRC["T1"],),
                      rules=(), consequences=(tier(give(PEN_YELLOW, whom=Whom.VIOLATING_ROBOT),
                                                   if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), choice=True),
                                              tier(give(PEN_RED, whom=Whom.VIOLATING_ROBOT),
                                                   if_any=(Trigger.EGREGIOUS, Trigger.REPEATED), choice=True)))
RS("T1", "MUST_NOT", T_ROBOT, "commit egregious or repeated violations of any rule", [T1_COST],
   consequence=("STATED", "YELLOW or RED CARD"))

# ---- Section-level statements (Pass 8: §10.7, §10.9, Table 5-3)
S("st.10.7-1", "10.7", SEC_10_7.quote, "IS", T_ROBOT, "Section 10.7 rules apply at all times", when=[ALWAYS])
CITING["st.10.7-1"] = "10.7"
S("st.10.9-1", "10.9", SEC_10_9.quote, "IS", T_ROBOT, "Section 10.9 rules apply at all times", when=[ALWAYS])
CITING["st.10.9-1"] = "10.9"
for _idx, _row in enumerate(table_rows("Table 5-3")[1:], 1):
    S(f"st.table-5-3-{_idx}", "Table 5-3", _row["quote"], "IS", T_DRIVE_TEAM, "drive team role",
      rows=[T_COACH, T_DRIVER, T_HP, T_TECH, T_DRIVERS_HPS, T_DRIVE_TEAM])

# Trace rows that cite a rule as supporting context (used by those rules' statements)
USES.update({
    "st.s1-1": [PEN_BARRED.id],
    "st.s5-1": [T_LS_CHUTE.id, Z_CARGO_CHUTE.id],
    "st.s6-1": [T_LS_CHUTE.id],
    "st.g1-1": [PEN_HELD.id],
    "st.g4-1": [T_SCORING_STRUCT.id],
    "st.g9-1": [EXCL_FIVE_COUNT.id, Z_BEYOND_CS_LINE.id, Z_CS_LINE_PLANE.id],
    "st.g10-1": [EXCL_FIVE_COUNT.id, Z_BEYOND_CS_LINE.id],
    "st.g11-1": [Z_BEYOND_CS_LINE.id],
    "st.g13-1": [LAST_30S.id],
    "st.g15-1": [T_ETHERNET.id, T_HOOK_LOOP.id, T_OUTLET.id],
    "st.g20-1": [Z_FRAME_PROJ.id],
    "st.g23-1": [ACH_IN_OWN_HAB.id, Z_HAB_LINE_PLANE.id],
    "st.h2-1": [PEN_HELD.id, T_STATION_CREW.id, Z_BETWEEN_START.id, Z_TECH_AREA.id],
    "st.h6-1": [T_STATION_CREW.id, Z_TECH_AREA.id],
    "st.h9-1": [T_STATION_CREW.id],
    "st.h16-1": [PEN_WARN.id],
    "st.r2-1": [T_ROBOT_NO_BUMPERS.id, Z_FRAME_PROJ.id],
    "st.r5-1": [T_BATTERY.id, T_BATTERY_CONN.id],
    "st.r25-1": [Z_BUMPER_ZONE.id],
    "st.r28-1": [T_BUMPER_NUM.id],
    "st.r34-1": [m.id for m in T_MOTOR_LEGAL],
    "st.r36-1": [T_MC_HOLDER.id, T_PCM_CH_HOLDER.id, T_RELAY_HOLDER.id],
    "st.r37-1": [T_MC_HOLDER.id, T_PCM_CH_HOLDER.id, T_RELAY_HOLDER.id],
    "st.r47-1": [T_BATTERY_CONN.id],
    "st.r48-1": [T_WAGO_HOLDER.id],
    "st.r50-1": [R47_BRK.id],
    "st.r56-1": [T_WAGO_HOLDER.id],
    "st.r57-1": [T_BREAKER_HOLDER.id],
    "st.r84-1": [T_PNEU.id],
    "st.r85-1": [T_PNEU_GAUGE.id, T_PNEU_REG.id, T_PNEU_RELIEF.id, T_PNEU_VENT.id],
    "st.r97-1": [T_ETHERNET.id],
    "st.4.1-1": [T_CARGO_SHIP.id, T_CS_BAY.id, T_HAB.id, T_ROCKET.id, T_ROCKET_BAY.id],
    "st.4.9.2-1": [T_GAME_PIECES.id],
    "st.4.11-1": [ACH_COMPLETE_ROCKET.id, GAME.id, SANDSTORM.id, R67_PORTS.id],
    "st.5.1.1-1": [G1_LIM.id],
    "st.5.1.2-1": [G1_PLACE.id],
    "st.5.1.3-1": [H2_A.id, H2_B.id, T_STATION_CREW.id],
    "st.5.3-1": [AW_CARGO.id, AW_ROCKET_RP.id, AW_CLIMB_1.id, AW_CLIMB_2.id, AW_CLIMB_3.id,
                 AW_HAB_DOCK_RP.id, AW_HATCH.id, AW_TIE.id, AW_WIN.id,
                 Z_HAB_L1_ABOVE.id, Z_HAB_L2_ABOVE.id, Z_HAB_L3_ABOVE.id],
    "st.5.4-1": [GAME.id],
    "st.table-5-1-1": [ACH_CLIMB_1.id, ACH_CLIMB_2.id, ACH_CLIMB_3.id, P_NULL_HATCH.id,
                       ACH_SAND_1.id, ACH_SAND_2.id, ACH_START_L1.id, ACH_START_L2.id],
    "st.table-5-2-yellow-card": [ADD_TEAM.id],
    "st.table-10-1-1": [R34_COMP_COUNT.id, R34_SERVO_COST.id, R34_SOL_PWR.id, R34_SOL_STROKE.id, R34_REQ.id],
    "st.table-10-2-1": [T_CUSTOM_CIRCUIT.id, T_MOTOR_CTRL.id, T_PCM.id, T_RELAY_MOD.id],
    "st.table-10-3-1": [T_CUSTOM_CIRCUIT.id, T_MOTOR_CTRL.id, T_PCM.id, T_RELAY_MOD.id, T_VRM.id],
})

# Background paragraphs under markdown headings 4.8.1.1 and 4.8.1.2 (in 2019 manual.md, subsequent section
# headings 4.8.2 through 6 are decorative banner PNGs rather than markdown headings, so check_statements.py
# groups their prose under 4.8.1.2; every factual rule/value in them is already entered in its own section
# statement above, and this OUT_NOT_A_RULE statement records the remaining descriptive/background paragraphs).
S("st.4.8.1.1-bg", "4.8.1.1",
  "Three (3) in. (~7.6 cm) of black tape is ... Each PLAYER STATION contains the ... One Ethernet Cable: attaches to ... "
  "One 120VAC NEMA 5-15R power outlet: ... One Emergency Stop (E-Stop) button: ... One Team sign: displays ... "
  "One Team LED: indicates ALLIANCE ... o Solid: indicates that the ROBOT ... o Blinking: indicates that either ... "
  "o Off: indicates that the MATCH ... o If the amber LED is on, the E-stop ... One Timer (in PLAYER STATION 2): ... "
  "Field Management System hardware and",
  "IS", "", "PLAYER STATION background details", scope="OUT_NOT_A_RULE")

S("st.4.8.1.2-bg", "4.8.1.2",
  "HATCH PANELS placed from the ALLIANCE ... Like the CARGO SHIP HATCH, the ... A CARGO dropped in to the chute ... "
  "Each station has an 8 in. (~20 cm) ... Each ALLIANCE STATION has two (2) Panel ... Each ALLIANCE STATION also has two ... "
  "There are two types of GAME PIECES: ... Each CARGO is an orange 13-in. ... These playground balls used as CARGO ... "
  "Each HATCH PANEL is a circular ... The HATCH PANELS that shipped in ... Vision targets are located on ... "
  "Vision targets on the ... Vision targets on the ... Vision targets also highlight ... "
  "The Field Management System (FMS) is ... When a DRIVE TEAM connects ... Teams may use these ports ... "
  "FMS alerts participants to milestones ... MATCH start (T-minus 150s) ... o SANDSTORMS lowered just prior ... "
  "Cavalry Charge ... SANDSTORM PERIOD ends (T-minus 135s) ... o SANDSTORMS retract ... Three Bells” audio cue ... "
  "End game warning (T-minus 30s) ... Space Station Alert ... End game (T-minus 20s) ... Train Whistle ... "
  "MATCH End (T-minus 0s) ... Buzzer” audio cue ... MATCH stopped ... Foghorn” audio cue ... FMS also alerts participants ... "
  "During each DESTINATION: DEEP SPACE ... Twenty-four (24) of each GAME PIECE ... A. one (1) HATCH PANEL ... "
  "B. six (6) CARGO are staged ... C. each of the three (3) teams ... D. remaining HATCH PANELS ... "
  "Additional GAME PIECES are staged ... E. One (1) CARGO is staged ... F. Each team must prepopulate ... "
  "Teams stage their ROBOT on their HAB ... If order placement of ROBOTS ... DRIVERS, COACHES, and HUMAN PLAYERS ... "
  "The SANDSTORM PERIOD is a fifteen ... ALLIANCES are rewarded for ... Rewards are granted either ... "
  "Except for the SANDSTORM bonuses ... For the purposes of assessing ... BUMPERS are fully above ... "
  "2. the ROBOT is only supported by: ... o surfaces of the HAB PLATFORM ... o ALLIANCE WALL, and/or ... "
  "o another ROBOT which has climbed ... SANDSTORM and HAB Climb Bonuses ... An ALLIANCE can earn up to ... "
  "Upon a rule violation, one or more ... Several rule violations escalate ... Some rule violations escalate ... "
  "A DRIVE TEAM is a set of up to ... The intent of the definition ... stricter for two main reasons ... "
  "The TECHNICIAN provides teams ... location of the ROBOT radio ... location of the roboRIO ... "
  "username and password for the ... restarting the DRIVER Station ... changing the bandwidth utilization ... "
  "changing a battery ... charging pneumatics ... While the TECHNICIAN may be ... GAME PIECES that leave the FIELD ... "
  "Note that ROBOTS may not deliberately ... An ARENA FAULT will not be called ... Once the MATCH is over ... "
  "In addition to the two (2) minutes ... Safety is paramount at all times ... Event staff have the final ... "
  "Veterans of the FIRST",
  "IS", "", "descriptive and background paragraphs in sections 4.8.1.2-6", scope="OUT_NOT_A_RULE")

# Drawing sources (read_from IMAGE: numbers and short labels only, FE-00042 rev A)
S("st.fe-00042-sheet-3-1", "FE-00042 sheet 3", FE_3.quote, "IS", T_FIELD, "drawn field tape layout dimensions",
  read_from="IMAGE", rows=[T_FIELD])
S("st.fe-00042-sheet-4-1", "FE-00042 sheet 4", FE_4.quote, "IS", Z_ALLIANCE_STATION, "drawn zone and structure placement dimensions",
  read_from="IMAGE", rows=[Z_ALLIANCE_STATION])
S("st.fe-00042-sheet-5-1", "FE-00042 sheet 5", FE_5.quote, "IS", T_ROCKET, "drawn alignment tape and target dimensions",
  read_from="IMAGE", rows=[T_ROCKET, T_CARGO_SHIP])
S("st.fe-00042-02-1", "FE-00042-02", FE_02.quote, "IS", T_GUARDRAIL, "drawn side border and gate assemblies",
  read_from="IMAGE", rows=[T_GUARDRAIL, T_GATE])
S("st.fe-00042-03-1", "FE-00042-03", FE_03.quote, "IS", T_ALLIANCE_WALL, "drawn end wall and loading station assemblies",
  read_from="IMAGE", rows=[T_ALLIANCE_WALL])
