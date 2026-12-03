"""2023 FIRST Robotics Competition (CHARGED UP), described with game_model from manual/manual.md only.

Rows are written pass by pass (the skill's order); each provision's statements sit beside its rows in
STATEMENTS. `python season/season.py` writes season/statements.jsonl. Reading lines are `# READING:` comments.
"""

import json
import sys
from datetime import date
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from game_model import *  # noqa: E402
from game_model import manualtext

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "season-rules-breakdown" / "references"))
from statement_kit import num, st, write  # noqa: E402

MD = manualtext.read_manual(ROOT / "manual" / "manual.md")
QUOTES = json.loads((ROOT / "season" / "quotes.json").read_text(encoding="utf-8"))
BLOCKS = manualtext.blocks(MD)
STATEMENTS: list[dict] = []


def S(*a, **k) -> None:
    STATEMENTS.append(st(*a, **k))


# =====================================================================================================
# Pass 3. Sources and scope
# =====================================================================================================
# READING (amended): issued Blank.NOT_STATED. The PDF at `location` was downloaded on 2026-12-01 and its SHA-256
# matches `sha256` below. It prints no issue date: not on its cover, in its running headers or footers, nor in
# a revision table (it has none). The only dates it prints are the Kickoff (p. 7) and the Q&A opening (p. 12),
# which are not issue dates; the PDF's own metadata is not printed on it (`explain Document.issued`: never guess
# it from another date). The sha256 identifies the edition. version: as printed in its running headers
# (the converted manual drops running headers). location: the official address FIRST publishes the manual at;
# FIRST replaces the file there with later editions, so it may later serve another edition than the hashed copy.
MANUAL = Document(id="doc.manual", label="2023 FIRST Robotics Competition Game Manual (CHARGED UP)",
                  kind=DocKind.MANUAL, version="V0 to V12, per section in the running headers: section 1 V1, 2-4 V0, 5 V9, 6 V4, 7 V12, 8 V8, 9 V11, 10 V2, 11 V9, 12 V2",
                  issued=Blank.NOT_STATED,
                  location="https://firstfrc.blob.core.windows.net/frc2023/Manual/2023FRCGameManual.pdf",
                  sha256="b97e41fc77db8f67bd7f3c77c6f859825f58df92b08699a4bd6d192a1997fcc8")
# FIRST 2023 field-drawings archive, member 2023LayoutMarkingDiagram.pdf, FE-2023 rev A.
FIELD_DRAWING = Document(id="doc.field-layout", label="2023 Field Layout and Marking (FE-2023)", kind=DocKind.DRAWING,
                         version="FE-2023 rev A", issued=date(2023, 1, 9), location='https://firstfrc.blob.core.windows.net/frc2023/FieldAssets/2023FieldDrawings.zip',
                         sha256='304851bc433c12c287c86d324cbbb085824ef77709a968576eb12126fc6b30e8')
FE_3 = Source(id="src.fe-2023-sheet-3", label="FE-2023 sheet 3: zones and tape", key="FE-2023 sheet 3",
              kind=SourceKind.FIGURE, document=FIELD_DRAWING, page=3, coverage=Coverage.COVERED,
              quote='24.00; 61.36; 2" Blue; 2" Red; 2" Black; 4.00')
FE_4 = Source(id="src.fe-2023-sheet-4", label="FE-2023 sheet 4: AprilTag Coordinates", key="FE-2023 sheet 4",
              kind=SourceKind.FIGURE, document=FIELD_DRAWING, page=4, coverage=Coverage.COVERED,
              quote="AprilTag Coordinates: ID, X, Y, Z, Z-rotation")
FE_5 = Source(id="src.fe-2023-sheet-5", label="FE-2023 sheet 5: outside field lines", key="FE-2023 sheet 5",
              kind=SourceKind.FIGURE, document=FIELD_DRAWING, page=5, coverage=Coverage.COVERED,
              quote="95.25; 85.13; 224.00")

# FIRST's CHARGED UP-specific drawing package, member 2023FieldDrawings-CHARGEDUPSpecific.pdf.
SPECIFIC_DRAWINGS = Document(id="doc.specific-field-drawings", label="2023 Game-Specific Field Drawings",
                          kind=DocKind.DRAWING, version='GE-23080, GE-23240, GE-23246 and GE-23290 (revision blank)', issued=Blank.NOT_STATED,
                          location='https://firstfrc.blob.core.windows.net/frc2023/FieldAssets/2023FieldDrawings.zip',
                          sha256='9a594e392d31601feb7e2fb4f081d82cee7fef41de06bfc9329ec62e0f045444')
SHELF_DRAWING = Source(id="src.ge-23080-sheet-1", label="GE-23080 sheet 1: Cube Shelf",
    key="GE-23080 sheet 1", kind=SourceKind.FIGURE, document=SPECIFIC_DRAWINGS, page=92,
    coverage=Coverage.COVERED, quote='6; GE-23089; Cube Shelf Side Poly')
BLUE_CHUTE_DRAWING = Source(id="src.ge-23240-sheet-1", label="GE-23240 sheet 1: Blue Chute", key="GE-23240 sheet 1",
    kind=SourceKind.FIGURE, document=SPECIFIC_DRAWINGS, page=210, coverage=Coverage.COVERED,
    quote='6; GE-23246; Chute Door')
CHUTE_DOOR_DRAWING = Source(id="src.ge-23246-sheet-1", label="GE-23246 sheet 1: Chute Door", key="GE-23246 sheet 1",
    kind=SourceKind.FIGURE, document=SPECIFIC_DRAWINGS, page=221, coverage=Coverage.COVERED,
    quote='23.00; 23.00; 0.25" Polycarbonate')
RED_CHUTE_DRAWING = Source(id="src.ge-23290-sheet-1", label="GE-23290 sheet 1: Red Chute", key="GE-23290 sheet 1",
    kind=SourceKind.FIGURE, document=SPECIFIC_DRAWINGS, page=262, coverage=Coverage.COVERED,
    quote='3; GE-23246; Chute Door')

# READING (amended, B3): terms. A Thing, Zone or Piece carries a defined term only: the glossary's as printed (BUMPER,
# FMS, HYBRID NODE) or a capitalised name a section introduces or defines (the owner's ruling of 2026-12-02: SUBSTATION
# AREA, the DOUBLE SUBSTATION PORTAL, l.845 "The DOUBLE SUBSTATION PORTAL is ...", the CO-OP GRID, l.751 "a
# Coopertition (CO-OP) GRID", l.761 "The CO-OP GRID is ...") when the row is what the term names; the FIELD ("a
# carpeted area") names its Zone too. A name used only inside a rule (SINGLE SUBSTATION PORTAL, only in H505), a
# capitalised run of defined words no line introduces, and a mixed-case name (AprilTags) are not terms: NOT_STATED. A
# part, a space, or one ROW's NODES of a kind ("middle ROW CUBE NODE") is NOT_STATED. An award carries its row's own
# cell of Table 6-2.
# READING (amended, C1): an achievement an award pays carries the term the manual defines for it; failing that, when
# it is the only one its row's awards pay, that row's cell; otherwise none (the owner's ruling of 2026-12-02).

OUT = {
    # READING: H101 governs conduct at the event (civility); its only cost is a talk with the team.
    "H101": "conduct at the event (civility)",
    # READING: H102 governs entering a robot into an event (registration), not what the robot is.
    "H102": "entering a robot into an event",
    # READING: H103 governs when people may walk onto the field between matches (green lights).
    "H103": "walking onto the field between matches",
    # READING: H104 governs entering or leaving the field through gates.
    "H104": "entering or leaving the field through gates",
    # READING: H105-H107 govern conduct: asking others to lose, being coerced, throwing a match.
    "H105": "conduct: asking another alliance to play beneath its ability",
    "H106": "conduct: agreeing to play beneath its ability",
    "H107": "conduct: intentionally losing a match",
    # READING: H108 governs who may assist from restricted areas (badge holders): who may fill a role.
    "H108": "who may assist from restricted areas (badges)",
    # READING: H202 governs who addresses the Head REFEREE.
    "H202": "who addresses the Head REFEREE",
    # READING: H301 governs delays to the start of a match (event schedule); its cost lands on an upcoming match.
    "H301": "delays to the start of a match; cost applied to an upcoming match",
    # READING: H304 governs who may be in the ALLIANCE and SUBSTATION AREAS (who may fill a role).
    "H304": "who may be in the ALLIANCE and SUBSTATION AREAS",
    # READING: H305 governs participation in scheduled matches.
    "H305": "participation in scheduled matches",
    # READING: H306 governs identification buttons (badges).
    "H306": "identification buttons (badges)",
    # READING: H312 governs delays to later matches and event activities.
    "H312": "delays to later matches and event activities",
    # READING: R304 governs when teams may work on the robot during an event (pit hours).
    "R304": "working on the robot only during pit hours",
    # READING: R603, R604 govern battery chargers and charging in the pits, not the robot.
    "R603": "battery chargers used at the event",
    "R604": "charging batteries at the event",
    # READING: I102 governs eligibility to play (passing inspection); I104-I107 how inspection is run.
    "I102": "eligibility to play: passing inspection",
    "I104": "re-inspection after changes",
    "I105": "re-inspection process",
    "I106": "presenting the robot for inspection powered off",
    "I107": "a student accompanies the robot at inspection",
    # READING: T rules are tournament rules (replays, measurement period, alliance selection, backups, lineups).
    **{k: "tournament rule" for k in ("T301", "T401", "T701", "T702", "T703", "T704", "T705", "T706", "T707",
                                       "T708", "T709", "T710", "T901")},
}


def _rule_source(key: str) -> Source:
    q = QUOTES[key]
    return Source(id=f"src.{key.lower()}", label=f"rule {key}", key=key, kind=SourceKind.NUMBERED_RULE,
                  document=MANUAL, page=q["page"], quote=q["text"],
                  coverage=Coverage.OUT_EVENT if key in OUT else Coverage.COVERED)


SRC = {key: _rule_source(key) for key in QUOTES}
for _key, _why in OUT.items():
    S(f"st.{_key.lower()}-1", _key, QUOTES[_key]["text"][5:5 + 120].rsplit(" ", 1)[0], "IS", "", "governs",
      scope="OUT_EVENT")


def para(start: str) -> tuple[int, str]:
    """The manual's own block (page, plain words) that begins with these words (the package's reader)."""
    hits = [(p, w) for p, _, w in BLOCKS if w.startswith(start) or w.lstrip("•▪ ").startswith(start)
            or (len(w) > 3 and w[1:3] == ". " and w[3:].startswith(start))]
    assert len(hits) == 1, (start, len(hits))
    return hits[0]


def section(key: str, label: str, *starts: str, coverage=Coverage.COVERED) -> Source:
    found = [para(s) for s in starts]
    return Source(id=f"src.{key}", label=label, key=key, kind=SourceKind.SECTION, document=MANUAL,
                  page=found[0][0], quote=" ... ".join(w for _, w in found), coverage=coverage)


TABLES = {}


def table_source(caption: str) -> Source:
    t = manualtext.find_table(MD, caption)
    TABLES[caption] = t
    return Source(id="src." + caption.lower().replace(" ", "-"), label=t["caption"][:100], key=caption,
                  kind=SourceKind.TABLE, document=MANUAL, page=t["page"],
                  quote=" ".join(r["quote"] for r in t["rows"]), coverage=Coverage.COVERED)


GLOSSARY = manualtext.find_table(MD, "12 GLOSSARY")
GLOSS = {}


def gloss(term: str) -> Source:
    if term not in GLOSS:
        row = next(r for r in GLOSSARY["rows"] if r["values"][0] == term)
        GLOSS[term] = Source(id="src.glossary-" + term.lower().replace(" ", "-"), label=f"glossary: {term}",
                             key=term, kind=SourceKind.GLOSSARY, document=MANUAL, page=row["page"],
                             quote=row["quote"], coverage=Coverage.COVERED)
    return GLOSS[term]


def gquote(term: str) -> str:
    return gloss(term).quote


# ---- small helpers used everywhere
def own(row): return Copy(of=row, side=Side.OWN)
def opp(row): return Copy(of=row, side=Side.OPPONENT)
def anyc(row): return Copy(of=row, side=Side.ANY)


def thing(ident, label, sources, kind, belongs, copies, part_of=(), **kw) -> Thing:
    return Thing(id=ident, label=label, sources=tuple(sources), kind=kind, belongs=belongs,
                 copies=Count(copies) if isinstance(copies, int) else copies, part_of=tuple(part_of), **kw)


def zone(ident, label, sources, belongs, copies, top, tape, part_of=(), form=ZoneForm.VOLUME, **kw) -> Zone:
    return Zone(id=ident, label=label, sources=tuple(sources), form=form, belongs=belongs,
                copies=Count(copies) if isinstance(copies, int) else copies, top=top, tape=tape,
                part_of=tuple(part_of), **kw)


def state(ident, label, sources, actor, *conditions, involves=(), judge=Judge.OFFICIALS, nature=Nature.STATE,
          term=Blank.NOT_ENTERED, **kw) -> Achievement:
    return Achievement(id=ident, label=label, sources=tuple(sources), actor=actor, term=term,
                       test=Observed(nature=nature, judged_by=judge, involves=tuple(involves),
                                     conditions=tuple(conditions), **kw))


def touches(part, things, who=Tested.ACTOR, excludes=(), via=(), within=(), touching=True,
            support=Support.CONTACT) -> Touches:
    return Touches(robot=who, part=part, things=tuple(things), excludes=tuple(excludes), via=tuple(via),
                   within=tuple(within), touching=touching, support=support)


def inzone(part, test, *zones, who=Tested.ACTOR) -> InZone:
    return InZone(robot=who, part=part, test=test, zones=tuple(zones))


def instate(st_, holds=True, who=Tested.ACTOR) -> InState:
    return InState(robot=who, state=st_, holds=holds)


def count(subject, per, least=Unbounded.UNBOUNDED, most=Unbounded.UNBOUNDED, groups=Groups.WHOLE,
          edges=Edges.ALLOWED) -> Measured:
    return Measured(subject=subject, measure=Measure.COUNT, basis=Basis.MEASURED, per=tuple(per),
                    least=Count(least) if isinstance(least, int) else least,
                    most=Count(most) if isinstance(most, int) else most, edges=edges, groups=groups)


def measured(subject, measure, per=(Per.EACH_ITEM,), least=Unbounded.UNBOUNDED, most=Unbounded.UNBOUNDED,
             basis=Basis.MEASURED, edges=Edges.ALLOWED) -> Measured:
    return Measured(subject=subject, measure=measure, basis=basis, per=tuple(per), least=least, most=most,
                    edges=edges)


def band(nominal=Blank.NOT_STATED, least=Blank.NOT_STATED, most=Blank.NOT_STATED, exact=Exactness.NOMINAL) -> Band:
    return Band(nominal=nominal, least=least, most=most, exactness=exact)


def dim(ident, label, sources, of, measure, value, reference=Blank.NOT_APPLICABLE) -> Dimension:
    return Dimension(id=ident, label=label, sources=tuple(sources), of=of, measure=measure, value=value,
                     reference=reference)


def ft(f, i=0):
    """feet and inches as printed, in inches (exact)."""
    return Length(Fraction(f) * 12 + Fraction(i), "in")


def inch(x):
    return Length(Fraction(x), "in")


# ---- section, table and glossary sources a row will cite
# READING 1.7: how to read the manual (a rule outweighs its blue box; imperial values are official). No conflict
# between a rule and its blue box was found; every number is written from the imperial value. No fact of its own.
S1_7 = section("1.7", "This Document & Its Conventions", "While blue boxes are part of the manual",
               "Imperial dimensions are followed by comparable metric", coverage=Coverage.OUT_NOT_A_RULE)
S("st.1.7-1", "1.7", S1_7.quote, "IS", "", "reading conventions", scope="OUT_NOT_A_RULE")
S5 = section("5", "ARENA", "The ARENA includes all elements", "Illustrations included in this section")
S5_1 = section("5.1", "FIELD", "Each FIELD for CHARGED UP is", "The FIELD is populated with",
               "3 red GRIDS and 3 blue GRIDS", "1 red CHARGE STATION", "1 red SINGLE SUBSTATION",
               "1 red DOUBLE SUBSTATION", "2 BARRIERS, 1 separating", "The surface of the FIELD is low pile carpet",
               "Guardrails form the long edges", "There are 2 versions of guardrails",
               "Runs of black HDPE cable protectors")
S5_2 = section("5.2", "Areas, Zones, and Markings", "FIELD areas, zones, and markings of consequence",
               "ALLIANCE AREA: a 20 ft.", "CENTER LINE: a white tape line", "COMMUNITY: an 18 ft.",
               "LOADING ZONE: an 8 ft. 3 in.", "STAGING MARK: 1 of 8 marks", "STARTING LINE: a white tape line",
               "SUBSTATION AREA: a 12 ft.")
S5_3 = section("5.3", "BARRIER", "A BARRIER is a 7 ft. 4 in.")
S5_4 = section("5.4", "CHARGE STATION", "A CHARGE STATION is an 8 ft.", "The main pivoting surface",
               "Polycarbonate ramps are located", "The short edges of the CHARGE STATION")
S5_4_1 = section("5.4.1", "CHARGE STATION lighting", "ALLIANCE colored lights located along the short edges")
S5_5 = section("5.5", "GRIDS", "A collection of 3 GRIDS", "A GRID is a 3 ft. 10 in.", "Each GRID contains 9",
               "3 HYBRID NODES", "2 CUBE NODES, and", "4 CONE NODES.", "Each set of GRIDS is divided",
               "A HYBRID NODE is a 1 ft. 4 in.", "Each CUBE NODE is a polycarbonate shelf",
               "Each CONE NODE is a 1¼ in.")
S5_6 = section("5.6", "SUBSTATIONS", "A SUBSTATION is an assembly used", "Each SUBSTATION contains a PORTAL",
               "Each ALLIANCE’S DOUBLE SUBSTATION is attached")
S5_6_1 = section("5.6.1", "SINGLE SUBSTATION", "A SINGLE SUBSTATION is 8 ft.")
S5_6_2 = section("5.6.2", "DOUBLE SUBSTATION", "A DOUBLE SUBSTATION is a 6 ft. 6 in.", "Grate openings are defined",
                 "The DOUBLE SUBSTATION PORTAL is the volume", "Sliding shelves made of",
                 "Each DOUBLE SUBSTATION is located between")
S5_7 = section("5.7", "ALLIANCE WALLS", "The ALLIANCE WALL separates ROBOTS")
S5_7_1 = section("5.7.1", "DRIVER STATIONS", "A DRIVER STATION is 1 of 3 assemblies",
                 "Each DRIVER STATION contains the following elements", "1 Ethernet cable: attaches",
                 "1 120VAC NEMA 5-15R power outlet", "1 Emergency Stop (E-Stop) button")
S5_8 = section("5.8", "GAME PIECES", "There are 2 types of GAME PIECES")
S5_8_1 = section("5.8.1", "CONE", "Each CONE is a yellow")
S5_8_2 = section("5.8.2", "CUBE", "Each CUBE is made of purple PVC fabric")
S5_8_3 = section("5.8.3", "GAME PIECE Holders", "GAME PIECES that begin the MATCH in the SUBSTATION AREA")
S5_9 = section("5.9", "Vision Targets", "Vision targets are located on each GRID")
S5_9_1 = section("5.9.1", "Reflective Tape", "Reflective tape vision targets are made of",
                 "A 4 in. (~10 cm) tall portion of each CONE NODE")
S5_9_2 = section("5.9.2", "AprilTags", "AprilTags are 8 in. (~20 cm) square targets", "All markers are from the 16h5 tag family",
                 "GRID AprilTags are centered on the width")
S5_10 = section("5.10", "The FIELD Management System", "The FIELD Management System (FMS) is all electronics")
S6 = section("6", "MATCH PLAY", "During CHARGED UP, 2 ALLIANCES")
S6_1_1 = section("6.1.1", "Setup: GAME PIECES", "54 CONES and 44 CUBES", "each ALLIANCE may preload 1 CONE",
                 "each ALLIANCE may stage 4 GAME PIECES", "If no team decision, CUBES will be placed",
                 "depending on decisions made in A and B")
S6_1_2 = section("6.1.2", "Setup: ROBOTS", "Each DRIVE TEAM stages their ROBOT")
S6_1_3 = section("6.1.3", "Setup: Humans", "DRIVERS and COACHES stage inside", "HUMAN PLAYERS stage behind the STARTING LINE")
S6_2 = section("6.2", "Autonomous Period", "The first phase of each MATCH")
S6_3 = section("6.3", "Teleoperated Period", "The second phase of each MATCH", "The final thirty (0:30) seconds")
S6_4 = section("6.4", "Scoring", "ALLIANCES are rewarded for accomplishing", "All scores are assessed",
               "assessment of CHARGE STATION scoring occurs 3 seconds after the ARENA timer displays 0 following AUTO",
               "GAME PIECES scored in the GRID continues for up to 3 seconds after the ARENA timer displays 0 following AUTO",
               "assessment of PARKING and CHARGE STATION scoring",
               "GAME PIECES scored in the GRID continues for up to 3 seconds after the ARENA timer displays 0 following TELEOP",
               "If a GAME PIECE scored in AUTO gets removed")
S6_4_1 = section("6.4.1", "GRID Scoring", "ALLIANCES earn points by scoring GAME PIECES", "An ALLIANCE earns 1 LINK",
                 "To be considered scored", "If all ALLIANCE’S NODES are populated", "On an incomplete set of GRIDS")
S6_4_2 = section("6.4.2", "CHARGE STATION Scoring", "A ROBOT earns points for its ALLIANCE by DOCKING",
                 "A ROBOT is DOCKED if", "A ROBOT is ENGAGED if", "the CHARGE STATION is LEVEL, and",
                 "all ALLIANCE ROBOTS contacting the CHARGE STATION are DOCKED.")
S6_4_3 = section("6.4.3", "Point Values", "An ALLIANCE can earn up to 4 Ranking Points")
S6_5 = section("6.5", "Rule Violations", "Upon any instance of a rule violation", "MOMENTARY describes rule violations",
               "CONTINUOUS describes rule violations", "REPEATED describes rule violations")
S6_6 = section("6.6", "DRIVE TEAM", "A DRIVE TEAM is a set of up to 5 people")
S6_7 = section("6.7", "Other Logistics", "GAME PIECES that leave the FIELD are placed back",
               "In addition to the 2 minutes and 30 seconds")
S9 = section("9", "ROBOT CONSTRUCTION RULES", "The rules listed below explicitly address legal parts",
             "ROBOTS are made up of COMPONENTS and MECHANISMS", "Many rules in this section reference",
             "A FABRICATED ITEM is any COMPONENT")

_ALWAYS = "In order to maintain safety, the rules in this section apply at all times while at the event"
_ALWAYS_HITS = [(p, w) for p, _, w in BLOCKS if w.startswith(_ALWAYS)]   # printed at 9.6 (p94) and 9.8 (p107)
S9_6, S9_8 = (Source(id=f"src.{k}", label=lab, key=k, kind=SourceKind.SECTION, document=MANUAL, page=p, quote=w,
                     coverage=Coverage.COVERED)
              for k, lab, (p, w) in zip(("9.6", "9.8"), ("Power Distribution", "Pneumatic System"), _ALWAYS_HITS))
# READING 10: a ROBOT unable or ineligible to play (decided by the FTA, LRI or Head REFEREE) is BYPASSED; eligibility
# and ranking credit of BYPASSED teams (per I102) are event matters.
S10 = section("10", "INSPECTION & ELIGIBILITY RULES", "Prior to the start of a MATCH, any ROBOT which is unable",
              coverage=Coverage.OUT_EVENT)
S("st.10-1", "10", S10.quote, "IS", "", "BYPASSED", scope="OUT_EVENT")
S11_2_2 = section("11.2.2", "YELLOW and RED CARDS", "Per Section 6.5 Rule Violations YELLOW CARDS are additive")
S11_2_4 = section("11.2.4", "YELLOW and RED CARDS during Playoff MATCHES", "During Playoff MATCHES, YELLOW and RED CARDS")

T5_3 = table_source("Table 5-3")
T6_1 = table_source("Table 6-1")
T6_2 = table_source("Table 6-2")
T6_3 = table_source("Table 6-3")
T6_4 = table_source("Table 6-4")
T6_5 = table_source("Table 6-5")


def words(text: str, start: str, end: str | None = None) -> str:
    """An exact piece of manual text: from `start` up to and including `end` (or to the end)."""
    i = text.index(start)
    j = len(text) if end is None else text.index(end, i) + len(end)
    return text[i:j]


def rq(key: str, start: str, end: str | None = None) -> str:
    return words(QUOTES[key]["text"], start, end)


def rx(key: str, phrase: str) -> str:
    """An exact phrase of a rule's text (checked)."""
    assert phrase in QUOTES[key]["text"], (key, phrase)
    return phrase


def tq(caption: str, n: int) -> str:
    """Row n (0 = header) of a table: its exact quote."""
    return TABLES[caption]["rows"][n]["quote"]


# =====================================================================================================
# Pass 4. Clock and penalties
# =====================================================================================================
# READING (amended): evidence_cutoff Blank.NOT_STATED: the one document these rows were read from prints no
# issue date (the Document row says where it was looked for); its sha256 identifies the edition read.
# READING (amended): Game.year 2023: the year the manual's title names ("2023 FIRST® Robotics Competition" /
# "Game Manual", l.3) and l.271: "This year’s game, and this manual, were presented at the 2023
# FIRST Robotics Competition Kickoff". Like the Document's version it is the document's own title, not a rule.
GAME = Game(id="game", label="MATCH", sources=(S6, S6_2, S6_3, S6_5, S6_7, gloss("MATCH")), alliances=Count(2),
            robots_per_alliance=Count(3), teams_per_alliance=Count(4), match_end=Instant(153),
            momentary_under=Duration(3), continuous_over=Duration(10), evidence_cutoff=Blank.NOT_STATED,
            year=2023, name="CHARGED UP")
# READING (amended, E1): Game.name CHARGED UP: section 6 (p. 43, l.1147) names the game as "During CHARGED UP, 2 ALLIANCES ..."; the
# same name, with a trademark or service mark and its presenting sponsor, is in section 4. Cited by section 6.
# READING 6.2/6.3: AUTO is 15 s, then a 3 s delay "for scoring purposes" (no control), then TELEOP's 2:15; the
# clock counts the delay, so TELEOP runs 18-153 s and ENDGAME (its final 30 s) 123-153 s.
AUTO = Period(id="period.auto", label="AUTO", sources=(S6_2, T5_3, gloss("AUTO")), kind=PeriodKind.PHASE,
              start=Instant(0), end=Instant(15), control=Control.AUTONOMOUS)
DELAY = Period(id="period.auto-teleop-delay", label="3 second delay between AUTO and TELEOP", sources=(S6_2,),
               kind=PeriodKind.PHASE, start=Instant(15), end=Instant(18), control=Control.NO_CONTROL)
TELEOP = Period(id="period.teleop", label="TELEOP", sources=(S6_3, T5_3, gloss("TELEOP")), kind=PeriodKind.PHASE,
                start=Instant(18), end=Instant(153), control=Control.DRIVER_OPERATED)
ENDGAME = Period(id="period.endgame", label="ENDGAME", sources=(S6_3, T5_3), kind=PeriodKind.WINDOW,
                 start=Instant(123), end=Instant(153), control=Blank.NOT_APPLICABLE)
PLAY = (AUTO, DELAY, TELEOP)
BEFORE_TELEOP = (AUTO, DELAY)

_s62 = para("The first phase of each MATCH")[1]
_s63a = para("The second phase of each MATCH")[1]
_s63b = para("The final thirty (0:30) seconds")[1]
S("st.6.2-1", "6.2", words(_s62, "The first phase of each MATCH is 15 seconds long", "(AUTO)."), "IS", "period.auto",
  "is long", measure="DURATION", number=num("15", "15", "s"), rows=["period.auto"])
S("st.6.2-2", "6.2", words(_s62, "During AUTO, ROBOTS operate without", "control or input."), "IS", "period.auto",
  "operate", rows=["period.auto"])
S("st.6.2-3", "6.2", words(_s62, "There is a 3 second delay between AUTO and TELEOP"), "IS",
  "period.auto-teleop-delay", "delay", measure="DURATION", number=num("3", "3", "s"),
  rows=["period.auto-teleop-delay", "game"])
S("st.6.3-1", "6.3", words(_s63a, "The second phase of each MATCH", "(TELEOP)."), "IS", "period.teleop", "is",
  measure="DURATION", number=num("135", "135", "s"), rows=["period.teleop", "game"])
S("st.6.3-2", "6.3", words(_s63a, "During this phase, DRIVERS remotely operate"), "IS", "period.teleop", "operate",
  rows=["period.teleop"])
S("st.6.3-3", "6.3", words(_s63b, "The final thirty (0:30) seconds of the TELEOP stage is the ENDGAME"), "IS",
  "period.endgame", "is", measure="DURATION", number=num("30", "30", "s"), rows=["period.endgame"])
S("st.6.3-4", "6.3", words(_s63b, "during which ROBOTS attempt"), "IS", "period.endgame", "attempt",
  scope="OUT_NOT_A_RULE")
S("st.6-1", "6", para("During CHARGED UP, 2 ALLIANCES")[1], "IS", "game", "play", measure="COUNT",
  number=num("2", "2", "items"), rows=["game"])
S("st.match-1", "MATCH", gquote("MATCH"), "IS", "game", "is", measure="DURATION", number=num("150", "150", "s"),
  object=["period.auto", "period.teleop"], rows=["game"])
S("st.auto-1", "AUTO", gquote("AUTO"), "IS", "period.auto", "is", measure="DURATION", number=num("15", "15", "s"),
  rows=["period.auto"])
S("st.teleop-1", "TELEOP", gquote("TELEOP"), "IS", "period.teleop", "lasting", measure="DURATION",
  number=num("135", "135", "s"), rows=["period.teleop"])
for _i, (_per, _rows) in enumerate((("period.auto", ["period.auto"]), ("period.auto", ["period.auto"]),
                                    ("period.teleop", ["period.teleop"]), ("period.endgame", ["period.endgame"]),
                                    ("period.teleop", ["period.teleop"]), ("", [])), 1):
    S(f"st.table-5-3-{_i}", "Table 5-3", tq("Table 5-3", _i), "IS", _per, "timer value",
      rows=_rows, scope="COVERED" if _per else "OUT_NOT_A_RULE")
S("st.6.7-1", "6.7", words(para("In addition to the 2 minutes and 30 seconds")[1], "In addition to the 2 minutes",
                           "of game play"), "IS", "game", "game play", measure="DURATION",
  number=num("150", "150", "s"), rows=["game"])

# ---- 6.5: MOMENTARY, CONTINUOUS, REPEATED
S("st.6.5-1", "6.5", para("MOMENTARY describes rule violations")[1], "IS", "game", "fewer than", measure="DURATION",
  number=num(None, "3", "s"), rows=["game"])
S("st.6.5-2", "6.5", para("CONTINUOUS describes rule violations")[1], "IS", "game", "more than", measure="DURATION",
  number=num("10", None, "s"), rows=["game"])
S("st.6.5-3", "6.5", para("REPEATED describes rule violations")[1], "IS", "", "more than once",
  rows=["Trigger.REPEATED"])
S("st.6.5-4", "6.5", para("Upon any instance of a rule violation")[1], "IS", "", "are assessed",
  scope="OUT_NOT_A_RULE")

# ---- Table 6-3 penalties
# READING (amended): term: each penalty's name as its penalty table and glossary print it (FOUL, YELLOW CARD,
# ...); a cost the manual gives only in ordinary words (a MATCH held, not allowed to participate, a verbal
# warning where no capitalised term is printed) is NOT_STATED. The answers name a rule's penalties by it.
FOUL = Penalty(id="pen.foul", label="FOUL", term="FOUL", sources=(T6_3, T6_4, gloss("FOUL")), points_to_opponent=Points(5),
               effect=PenaltyEffect.POINTS_TO_OPPONENT)
TECH_FOUL = Penalty(id="pen.tech-foul", label="TECH FOUL", term="TECH FOUL", sources=(T6_3, T6_4, gloss("TECH FOUL")),
                    points_to_opponent=Points(12), effect=PenaltyEffect.POINTS_TO_OPPONENT)
YELLOW = Penalty(id="pen.yellow-card", label="YELLOW CARD", term="YELLOW CARD", sources=(T6_3, T6_4, gloss("YELLOW CARD")),
                 points_to_opponent=Points(0), effect=PenaltyEffect.WARNING)
RED_CARD = Penalty(id="pen.red-card", label="RED CARD", term="RED CARD", sources=(T6_3, T6_4, gloss("RED CARD")),
                   points_to_opponent=Points(0),
                   effect=PenaltyEffect.DISQUALIFIED)
DISABLED = Penalty(id="pen.disabled", label="DISABLED", term="DISABLED", sources=(T6_3, gloss("DISABLED")), points_to_opponent=Points(0),
                   effect=PenaltyEffect.DISABLED)
DISQUALIFIED = Penalty(id="pen.disqualified", label="DISQUALIFIED", term="DISQUALIFIED", sources=(T6_3, gloss("DISQUALIFIED")),
                       points_to_opponent=Points(0), effect=PenaltyEffect.DISQUALIFIED)
for _i, (_pen, _n) in enumerate(((FOUL, "5"), (TECH_FOUL, "12"), (YELLOW, None), (RED_CARD, None), (DISABLED, None),
                                 (DISQUALIFIED, None)), 1):
    _q = tq("Table 6-3", _i)
    if _pen is YELLOW:
        _q = words(_q, "YELLOW CARD a warning", "rule violations.")
    S(f"st.table-6-3-{_i}", "Table 6-3", _q, "IS", _pen.id, "is",
      number=num(_n, _n, "match points") if _n else None, rows=[_pen.id])
# Cards adding up WITHIN one match (the requester put it in scope; cards carried to later matches are out).
CARDS_TEAM = AddsUp(id="addsup.yellow-cards-team", label="a subsequent YELLOW CARD in the MATCH results in a RED CARD",
                    sources=(T6_3, S11_2_2), penalty=YELLOW, count=Count(2), becomes=RED_CARD, per=Per.EACH_TEAM,
                    levels=(MatchLevel.QUALIFICATION,))
CARDS_ALLIANCE = AddsUp(id="addsup.yellow-cards-alliance", label="2 YELLOW CARDS to an ALLIANCE in a Playoff MATCH",
                        sources=(S11_2_4,), penalty=YELLOW, count=Count(2), becomes=RED_CARD, per=Per.EACH_ALLIANCE,
                        levels=(MatchLevel.PLAYOFF,))
S("st.table-6-3-7", "Table 6-3", "A subsequent YELLOW CARD within the same tournament phase results in a RED CARD.",
  "IS", "pen.yellow-card", "results in a RED CARD", measure="COUNT", number=num("2", None, "items"),
  object=["pen.red-card"], conditions=[("MATCH_LEVEL", "within one match (later matches: tournament)")],
  rows=["addsup.yellow-cards-team"])
_s1122 = para("Per Section 6.5 Rule Violations YELLOW CARDS are additive")[1]
S("st.11.2.2-1", "11.2.2", words(_s1122, "A team is issued a RED CARD for any subsequent incident",
                                 "including earning a second YELLOW CARD during a single MATCH."), "IS",
  "pen.yellow-card", "is issued a RED CARD", measure="COUNT", number=num("2", None, "items"),
  object=["pen.red-card"], conditions=[("MATCH_LEVEL", "a single MATCH")], rows=["addsup.yellow-cards-team"])
S("st.11.2.2-2", "11.2.2", words(_s1122, "A team that has received either a YELLOW CARD or a RED CARD carries"),
  "IS", "pen.yellow-card", "carries", scope="OUT_EVENT")
_s1124 = para("During Playoff MATCHES, YELLOW and RED CARDS")[1]
S("st.11.2.4-1", "11.2.4", words(_s1124, "During Playoff MATCHES, YELLOW and RED CARDS are assigned",
                                 "which results in DISQUALIFICATION for the associated MATCH."), "IS",
  "pen.yellow-card", "issued a RED CARD", measure="COUNT", number=num("2", None, "items"),
  object=["pen.red-card"], conditions=[("MATCH_LEVEL", "During Playoff MATCHES")],
  rows=["addsup.yellow-cards-alliance"])
S("st.11.2.4-2", "11.2.4", words(_s1124, "If both ALLIANCES receive a RED CARD"), "IS", "pen.red-card",
  "is DISQUALIFIED and loses", object=["pen.red-card"], rows=["PenaltyEffect.DISQUALIFIED"])

# ---- Table 6-4: how violation wording is assessed (the package's own meanings)
for _i, _rows in enumerate((["Times.ONCE", "pen.foul"], ["Combine.ADD", "pen.tech-foul", "pen.yellow-card"],
                            ["Times.PER_ITEM_OVER_LIMIT", "Trigger.EGREGIOUS", "pen.foul", "pen.yellow-card"],
                            ["Combine.ADD", "pen.tech-foul"], ["Whom.VIOLATING_ALLIANCE", "pen.red-card"]), 1):
    S(f"st.table-6-4-{_i}", "Table 6-4", tq("Table 6-4", _i), "IS", "", "is assessed", rows=_rows)

# ---- penalty kinds that rules name (not in Table 6-3)
MATCH_HELD = Penalty(id="pen.match-held", label="MATCH won't start until the situation is corrected", term=Blank.NOT_STATED,
                     sources=(SRC["G301"],), points_to_opponent=Points(0), effect=PenaltyEffect.MATCH_HELD)
BARRED = Penalty(id="pen.not-allowed-to-participate", label="not allowed to participate in the MATCH", term=Blank.NOT_STATED,
                 sources=(SRC["G101"],), points_to_opponent=Points(0), effect=PenaltyEffect.BARRED)
VERBAL = Penalty(id="pen.verbal-warning", label="Verbal warning", term=Blank.NOT_STATED, sources=(SRC["H109"],), points_to_opponent=Points(0),
                 effect=PenaltyEffect.WARNING)


def give(p, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT) -> Sanction:
    return Sanction(penalty=p, times=times, whom=whom)


def every(p, seconds) -> Sanction:
    return Sanction(penalty=p, times=Every(interval=Duration(seconds)), whom=Whom.VIOLATING_ROBOT)


def tier(*effects, if_any=(), at=(), stated="", combine=Combine.REPLACE, choice=False) -> Tier:
    return Tier(when=tuple(at), applies_if=tuple(if_any), stated=stated, combine=combine, effects=tuple(effects),
                officials_choose=choice)


# =====================================================================================================
# Pass 5. Named things, zones and pieces (field)
# =====================================================================================================
KEPT: list = []   # rows made by helpers, kept here
NOM = (S5,)   # READING 5: "dimensions included in the manual are nominal": field Dimensions are NOMINAL, cite 5.


def D(stid, key, quote, ident, label, sources, of, measure, value, reference=Blank.NOT_APPLICABLE, unit="in",
      least=None, most=None, read_from="TEXT", extra=()) -> Dimension:
    """A stated size and its statement."""
    row = dim(ident, label, tuple(sources) + (NOM if key.startswith("5") else ()), of, measure, value, reference)
    KEPT.append(row)
    nominal = value.nominal if not isinstance(value.nominal, Blank) else value.most
    S(stid, key, quote, "IS", of.id, "measures", measure=measure.name,
      number=num(least, most, unit) if (least or most) else None, rows=[ident, *extra], read_from=read_from)
    return row


def nominal_len(x) -> Band:
    return band(nominal=x)


def fact(stid, key, quote, subject, rows, **kw) -> None:
    S(stid, key, quote, "IS", subject, "is", rows=list(rows), **kw)


_p = {k: para(k)[1] for k in (
    "Each FIELD for CHARGED UP is", "Guardrails form the long edges", "There are 2 versions of guardrails",
    "Runs of black HDPE cable protectors", "The surface of the FIELD is low pile carpet")}
FIELD = thing("thing.field", "FIELD", (S5_1, gloss("FIELD")), ThingKind.FIELD, Belonging.SHARED, 1, term="FIELD")
FIELD_TRAD = thing("thing.field-design-traditional", "traditional FIELD design", (S5_1,), ThingKind.FIELD,
                   Belonging.SHARED, 1, (FIELD,), term=Blank.NOT_STATED)
FIELD_AM = thing("thing.field-design-andymark", "AndyMark FIELD design", (S5_1,), ThingKind.FIELD, Belonging.SHARED,
                 1, (FIELD,), term=Blank.NOT_STATED)
OUTSIDE_FIELD = zone("zone.outside-field", "outside the FIELD", (S5_1, SRC["G102"]), Belonging.SHARED, 1,
                     Unbounded.UNBOUNDED, Blank.NOT_APPLICABLE, term=Blank.NOT_STATED)
CARPET = thing("thing.carpet", "FIELD carpet", (S5_1,), ThingKind.FIXED_STRUCTURE, Belonging.SHARED, 1, (FIELD,),
               term=Blank.NOT_STATED)
GUARDRAIL = thing("thing.guardrail", "guardrail", (S5_1,), ThingKind.FIXED_STRUCTURE, Belonging.SHARED,
                  Blank.NOT_STATED, (FIELD,), term=Blank.NOT_STATED)
GUARDRAIL_TRAD = thing("thing.guardrail-traditional", "guardrail (traditional design)", (S5_1,),
                       ThingKind.FIXED_STRUCTURE, Belonging.SHARED, Blank.NOT_STATED, (GUARDRAIL, FIELD_TRAD),
                       term=Blank.NOT_STATED)
GUARDRAIL_AM = thing("thing.guardrail-andymark", "guardrail (AndyMark design)", (S5_1,), ThingKind.FIXED_STRUCTURE,
                     Belonging.SHARED, Blank.NOT_STATED, (GUARDRAIL, FIELD_AM), term=Blank.NOT_STATED)
# READING (amended, WP4): kind FIXED_STRUCTURE: "Gates are closed and shielded during the MATCH." (5.1); a gate
# closed for the match does not move during it.
GATE = thing("thing.gate", "gate", (S5_1,), ThingKind.FIXED_STRUCTURE, Belonging.SHARED, 4, (GUARDRAIL,),
             term=Blank.NOT_STATED)
# READING (amended, WP4): "The gate passthrough, when open, is 3 ft. 2 in. (~97 cm) wide." (5.1): the width is of
# the passthrough (the opening of each gate), not of the gate: a FEATURE of the gate, one per gate.
GATE_PASSTHROUGH = thing("thing.gate-passthrough", "gate passthrough", (S5_1,), ThingKind.FEATURE, Belonging.SHARED, 4,
                         (GATE,), term=Blank.NOT_STATED)
CABLE_RUN = thing("thing.cable-protector-run", "cable protector run", (S5_1,), ThingKind.FIXED_STRUCTURE,
                  Belonging.EACH_ALLIANCE, 1, (FIELD,), term=Blank.NOT_STATED)
CABLE_FLOOR = thing("thing.cable-protector-floor-segment", "cable protector floor segment", (S5_1,),
                    ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (CABLE_RUN,),
                    term=Blank.NOT_STATED)
CABLE_EXIT = thing("thing.cable-protector-exit-segment", "cable protector exit segment", (S5_1,),
                   ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 1, (CABLE_RUN,), term=Blank.NOT_STATED)
# READING (amended, WP4): "The floor segments are ¾ in. (~19 mm) tall, 7 in. (~18 cm) wide, with ~45° lead in ramps on
# each leading edge" (5.1): the segment lies flat; the ~45° is the slope of its lead-in ramps, a sloped face of each
# segment's leading edges (a FEATURE; how many the manual does not count).
CABLE_RAMP = thing("thing.cable-protector-lead-in-ramp", "lead in ramp on each leading edge of a floor segment", (S5_1,),
                   ThingKind.FEATURE, Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (CABLE_FLOOR,), term=Blank.NOT_STATED)
fact("st.5.1-1", "5.1", words(_p["Each FIELD for CHARGED UP is"], "Each FIELD for CHARGED UP is an approximately",
                              "carpeted area"), "thing.field",
     ["thing.field", "dim.field-width", "dim.field-length", "thing.carpet", "zone.field"])
FIELD_DIMS = (dim("dim.field-width", "FIELD width", (S5_1,) + NOM, FIELD, Measure.WIDTH,
                  band(ft(26, Fraction(7, 2)), exact=Exactness.APPROXIMATE)),
              dim("dim.field-length", "FIELD length", (S5_1,) + NOM, FIELD, Measure.DEPTH,
                  band(ft(54, Fraction(13, 4)), exact=Exactness.APPROXIMATE)))
fact("st.5.1-2", "5.1", words(_p["Each FIELD for CHARGED UP is"], "bound by and including"), "thing.field",
     ["zone.outside-field", "thing.guardrail"], object=["thing.alliance-wall", "thing.single-substation",
                                                         "thing.double-substation"])
fact("st.5.1-3", "5.1", words(_p["The surface of the FIELD is low pile carpet"], "The surface of the FIELD is low pile carpet",
                              "Neyland II 20"), "thing.carpet", ["thing.carpet"])
S("st.5.1-4", "5.1", words(_p["The surface of the FIELD is low pile carpet"], "(please note"), "IS", "thing.carpet",
  "is secured", scope="OUT_NOT_A_RULE")
D("st.5.1-5", "5.1", words(_p["Guardrails form the long edges"], "Guardrails are a 1 ft. 8 in.", "aluminum extrusion."),
  "dim.guardrail-height", "guardrail height", (S5_1,), GUARDRAIL, Measure.HEIGHT, nominal_len(ft(1, 8)),
  least="20", most="20")
fact("st.5.1-6", "5.1", words(_p["Guardrails form the long edges"], "There are 4 gates in the guardrail",
                              "placement and removal of ROBOTS."), "thing.gate", ["thing.gate"],
     measure="COUNT", number=num("4", "4", "items"))
D("st.5.1-7", "5.1", words(_p["Guardrails form the long edges"], "The gate passthrough, when open", "wide."),
  "dim.gate-passthrough", "gate passthrough when open", (S5_1,), GATE_PASSTHROUGH, Measure.WIDTH,
  nominal_len(ft(3, 2)), least="38", most="38", extra=["thing.gate-passthrough"])
# READING (amended, WP4): the sentence decides the gate's kind (FIXED_STRUCTURE), so it names the gate's row.
S("st.5.1-8", "5.1", words(_p["Guardrails form the long edges"], "Gates are closed and shielded during the MATCH."),
  "IS", "thing.gate", "closed", rows=["thing.gate"])
fact("st.5.1-9", "5.1", words(_p["There are 2 versions of guardrails"], "There are 2 versions of guardrails",
                              "the same unless otherwise noted."), "thing.field",
     ["thing.field-design-traditional", "thing.field-design-andymark", "thing.guardrail-traditional",
      "thing.guardrail-andymark"])
S("st.5.1-10", "5.1", words(_p["There are 2 versions of guardrails"], "Detailed drawings for the AndyMark design"),
  "IS", "thing.field", "drawings", scope="OUT_NOT_A_RULE")
fact("st.5.1-11", "5.1", words(_p["Runs of black HDPE cable protectors"], "Runs of black HDPE cable protectors",
                               "an exit segment."), "thing.cable-protector-run",
     ["thing.cable-protector-run", "thing.cable-protector-floor-segment", "thing.cable-protector-exit-segment"],
     object=["thing.charge-station"])
CABLE_DIMS = (
    D("st.5.1-12", "5.1", words(_p["Runs of black HDPE cable protectors"], "The total length of the cable protector run",
                                "(~168 cm)."), "dim.cable-run-length", "cable protector run length", (S5_1,),
      CABLE_RUN, Measure.LENGTH, nominal_len(ft(5, 6)), least="66", most="66"),
    D("st.5.1-13", "5.1", words(_p["Runs of black HDPE cable protectors"], "The floor segments are ¾ in.", "(~19 mm) tall"),
      "dim.cable-floor-height", "floor segment height", (S5_1,), CABLE_FLOOR, Measure.HEIGHT,
      nominal_len(inch(Fraction(3, 4))), least="3/4", most="3/4"),
    D("st.5.1-14", "5.1", words(_p["Runs of black HDPE cable protectors"], "7 in. (~18 cm) wide"),
      "dim.cable-floor-width", "floor segment width", (S5_1,), CABLE_FLOOR, Measure.WIDTH, nominal_len(inch(7)),
      least="7", most="7"),
    D("st.5.1-15", "5.1", words(_p["Runs of black HDPE cable protectors"], "with ~45° lead in ramps on each leading edge"),
      "dim.cable-floor-ramp-angle", "floor segment lead-in ramp angle", (S5_1,), CABLE_RAMP, Measure.ANGLE,
      band(Angle(45), exact=Exactness.APPROXIMATE), least="45", most="45", unit="deg",
      extra=["thing.cable-protector-lead-in-ramp"]),
    D("st.5.1-16", "5.1", words(_p["Runs of black HDPE cable protectors"], "which increases the height to approximately ⅞ in."),
      "dim.cable-floor-height-fastened", "floor segment height on hook fastener", (S5_1,), CABLE_FLOOR,
      Measure.TOP_ABOVE, band(inch(Fraction(7, 8)), exact=Exactness.APPROXIMATE), reference=CARPET,
      least="7/8", most="7/8"),
    D("st.5.1-17", "5.1", words(_p["Runs of black HDPE cable protectors"], "Exit segments mount over the guardrail and are 1 ft. 8¾ in."),
      "dim.cable-exit-height", "exit segment height", (S5_1,), CABLE_EXIT, Measure.HEIGHT,
      nominal_len(ft(1, Fraction(35, 4))), least="20 3/4", most="20 3/4"),
    D("st.5.1-18", "5.1", words(_p["Runs of black HDPE cable protectors"], "6 in. (~15 cm) wide"),
      "dim.cable-exit-width", "exit segment width", (S5_1,), CABLE_EXIT, Measure.WIDTH, nominal_len(inch(6)),
      least="6", most="6"),
    D("st.5.1-19", "5.1", words(_p["Runs of black HDPE cable protectors"], "extend into the field 1¾ in. (~4 cm)."),
      "dim.cable-exit-reach", "exit segment reach into the FIELD", (S5_1,), CABLE_EXIT, Measure.EXTENSION,
      nominal_len(inch(Fraction(7, 4))), reference=GUARDRAIL, least="1 3/4", most="1 3/4"))

# ---- 5.7 ALLIANCE WALL and DRIVER STATIONS come first: the field is bounded by them
ALLIANCE_AREA = zone("zone.alliance-area", "ALLIANCE AREA", (S5_2, gloss("ALLIANCE AREA")), Belonging.EACH_ALLIANCE, 1,
                     Unbounded.UNBOUNDED, Tape.INCLUDED, term="ALLIANCE AREA")
# READING (amended, C1): part of the ALLIANCE AREA, a "volume formed by, and including the ALLIANCE WALL" (5.2), and of
# the FIELD, "bound by and including ... inward-facing surfaces of the ALLIANCE WALLS" (5.1, l.597, p. 17). The
# owner's ruling of 2026-12-02 makes the ARENA's members exactly its definition's items, so the ALLIANCE WALL ("an
# ARENA element", glossary) is an ARENA element as part of the FIELD.
ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", (S5_7, gloss("ALLIANCE WALL"), S5_2, S5_1),
                      ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 1, (ALLIANCE_AREA, FIELD),
                      term="ALLIANCE WALL")
# READING 5.7.1/H307: each team uses the DRIVER STATION "to which the team is assigned": EACH_TEAM, 1 copy.
DRIVER_STATION = thing("thing.driver-station", "DRIVER STATION", (S5_7_1, gloss("DRIVER STATION")),
                       ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM, 1, (ALLIANCE_WALL,), term="DRIVER STATION")
DS_WINDOW = thing("thing.driver-station-window", "DRIVER STATION transparent plastic sheet (window)", (S5_7_1,),
                  ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM, 1, (DRIVER_STATION,), term=Blank.NOT_STATED)
DS_SHELF = thing("thing.driver-station-shelf", "DRIVER STATION aluminum shelf", (S5_7_1,), ThingKind.FIXED_STRUCTURE,
                 Belonging.EACH_TEAM, 1, (DRIVER_STATION,), term=Blank.NOT_STATED)
DS_LOOP_TAPE = thing("thing.driver-station-hook-and-loop", "DRIVER STATION hook-and-loop tape", (S5_7_1,),
                     ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM, 1, (DS_SHELF,), term=Blank.NOT_STATED)
DS_OUTLET = thing("thing.driver-station-power-outlet", "DRIVER STATION 120VAC power outlet", (S5_7_1,),
                  ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM, 1, (DS_SHELF,), term=Blank.NOT_STATED)
DS_ETHERNET = thing("thing.driver-station-ethernet-cable", "DRIVER STATION Ethernet cable", (S5_7_1,),
                    ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM, 1, (DRIVER_STATION,), term=Blank.NOT_STATED)
DS_ESTOP = thing("thing.driver-station-e-stop", "DRIVER STATION Emergency Stop (E-Stop) button", (S5_7_1,),
                 ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM, 1, (DS_SHELF,), term=Blank.NOT_STATED)
_p571 = para("A DRIVER STATION is 1 of 3 assemblies")[1]
fact("st.5.7-1", "5.7", para("The ALLIANCE WALL separates ROBOTS")[1], "thing.alliance-wall",
     ["thing.alliance-wall"], object=["thing.driver-station"])
fact("st.5.7.1-1", "5.7.1", words(_p571, "A DRIVER STATION is 1 of 3 assemblies", "operates their ROBOT."),
     "thing.driver-station", ["thing.driver-station"])
# READING (amended, WP4): "Each DRIVER STATION is made from a 3 ft. ¾ in. (~93 cm) tall diamond plate base topped
# with a 3 ft. 6 in. (~107 cm) tall transparent plastic sheet and a top rail" (5.7.1): the 3 ft. ¾ in. is the
# base's height, a part of the DRIVER STATION (which is taller, with the sheet and rail on top).
DS_BASE = thing("thing.driver-station-base", "DRIVER STATION diamond plate base", (S5_7_1,), ThingKind.FIXED_STRUCTURE,
                Belonging.EACH_TEAM, 1, (DRIVER_STATION,), term=Blank.NOT_STATED)
D("st.5.7.1-2", "5.7.1", words(_p571, "Each DRIVER STATION is made from a 3 ft. ¾ in."), "dim.driver-station-base-height",
  "diamond plate base height", (S5_7_1,), DS_BASE, Measure.HEIGHT, nominal_len(ft(3, Fraction(3, 4))),
  least="36 3/4", most="36 3/4", extra=["thing.driver-station-base"])
fact("st.5.7.1-3", "5.7.1", words(_p571, "topped with a 3 ft. 6 in. (~107 cm) tall transparent plastic sheet"),
     "thing.driver-station-window", ["thing.driver-station-window", "dim.driver-station-window-height"])
KEPT.append(dim("dim.driver-station-window-height", "transparent plastic sheet height", (S5_7_1,) + NOM, DS_WINDOW,
                Measure.HEIGHT, nominal_len(ft(3, 6))))
fact("st.5.7.1-4", "5.7.1", words(_p571, "An aluminum shelf is attached to each DRIVER STATION",
                                  "1 ft. ¼ in. (~31 cm) deep."), "thing.driver-station-shelf",
     ["thing.driver-station-shelf", "dim.driver-station-shelf-width", "dim.driver-station-shelf-depth"])
KEPT.extend((dim("dim.driver-station-shelf-width", "shelf width", (S5_7_1,) + NOM, DS_SHELF, Measure.WIDTH,
                 nominal_len(ft(5, 9))),
             dim("dim.driver-station-shelf-depth", "shelf depth", (S5_7_1,) + NOM, DS_SHELF, Measure.DEPTH,
                 nominal_len(ft(1, Fraction(1, 4))))))
fact("st.5.7.1-5", "5.7.1", words(_p571, "There is a 4 ft. 6 in. (~137 cm) long by 2 in. (nominal) wide strip"),
     "thing.driver-station-hook-and-loop", ["thing.driver-station-hook-and-loop", "dim.ds-loop-tape-length",
                                            "dim.ds-loop-tape-width"])
KEPT.extend((dim("dim.ds-loop-tape-length", "hook-and-loop strip length", (S5_7_1,) + NOM, DS_LOOP_TAPE,
                 Measure.LENGTH, nominal_len(ft(4, 6))),
             dim("dim.ds-loop-tape-width", "hook-and-loop strip width", (S5_7_1,) + NOM, DS_LOOP_TAPE, Measure.WIDTH,
                 nominal_len(inch(2)))))
fact("st.5.7.1-6", "5.7.1", para("1 Ethernet cable: attaches")[1], "thing.driver-station-ethernet-cable",
     ["thing.driver-station-ethernet-cable"])
_out = para("1 120VAC NEMA 5-15R power outlet")[1]
fact("st.5.7.1-7", "5.7.1", words(_out, "1 120VAC NEMA 5-15R power outlet", "2-Amp circuit breaker."),
     "thing.driver-station-power-outlet", ["thing.driver-station-power-outlet", "dim.ds-outlet-breaker"])
KEPT.append(dim("dim.ds-outlet-breaker", "outlet's own circuit breaker", (S5_7_1,), DS_OUTLET, Measure.CURRENT,
                band(Current(2), exact=Exactness.EXACT)))
S("st.5.7.1-8", "5.7.1", words(_out, "It can be used to power the OPERATOR CONSOLE."), "IS",
  "thing.driver-station-power-outlet", "can be used", scope="OUT_NOT_A_RULE")
fact("st.5.7.1-9", "5.7.1", para("1 Emergency Stop (E-Stop) button")[1], "thing.driver-station-e-stop",
     ["thing.driver-station-e-stop"])

# ---- 5.1 elements, 5.2 areas and zones
# READING (amended, C1): the owner's ruling of 2026-12-02. "The FIELD is populated with the following elements: 3 red
# GRIDS and 3 blue GRIDS ..., 1 red CHARGE STATION and 1 blue CHARGE STATION ..., 1 red SINGLE SUBSTATION and 1 Blue
# SINGLE SUBSTATION ..., 1 red DOUBLE SUBSTATION and 1 blue DOUBLE SUBSTATION ..., 2 BARRIERS" (5.1, l.613-623,
# p. 18): every element listed is part of the FIELD, the set of GRIDS and both SUBSTATIONS too (this reverses the
# reading that only the surfaces the FIELD's boundary names make them part of it). The sizes are the full assembly's
# as printed (5.5).
GRIDS = thing("thing.grids", "set of GRIDS", (S5_1, S5_5), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 1,
              (FIELD,), term=Blank.NOT_STATED)
CHARGE_STATION = thing("thing.charge-station", "CHARGE STATION", (S5_1, S5_4, gloss("CHARGE STATION")),
                       ThingKind.MOVING_STRUCTURE, Belonging.EACH_ALLIANCE, 1, (FIELD,), term="CHARGE STATION")
# READING (amended, C1): the SUBSTATIONS are elements the FIELD "is populated with" (5.1, l.619-621, p. 18), so part
# of the FIELD (the owner's ruling of 2026-12-02), though they stand on the guardrail/ALLIANCE WALL line.
SINGLE_SUB = thing("thing.single-substation", "SINGLE SUBSTATION", (S5_1, S5_6_1, gloss("SINGLE SUBSTATION")),
                   ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 1, (FIELD,), term="SINGLE SUBSTATION")
DOUBLE_SUB = thing("thing.double-substation", "DOUBLE SUBSTATION", (S5_1, S5_6_2, gloss("DOUBLE SUBSTATION")),
                   ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 1, (FIELD,), term="DOUBLE SUBSTATION")
SUBSTATION = thing("thing.substation", "SUBSTATION", (S5_6, gloss("SUBSTATION")), ThingKind.GROUPING,
                   Belonging.EACH_ALLIANCE, Blank.NOT_APPLICABLE, members=(SINGLE_SUB, DOUBLE_SUB), term="SUBSTATION")
BARRIER = thing("thing.barrier", "BARRIER", (S5_1, S5_3, gloss("BARRIER")), ThingKind.FIXED_STRUCTURE,
                Belonging.EACH_ALLIANCE, 1, (FIELD,), term="BARRIER")
fact("st.5.1-20", "5.1", para("3 red GRIDS and 3 blue GRIDS")[1], "thing.grids", ["thing.grids"],
     object=["thing.alliance-wall"])
fact("st.5.1-21", "5.1", para("1 red CHARGE STATION and 1 blue CHARGE STATION")[1], "thing.charge-station",
     ["thing.charge-station"], object=["zone.community"])
fact("st.5.1-22", "5.1", para("1 red SINGLE SUBSTATION and 1 Blue SINGLE SUBSTATION")[1], "thing.single-substation",
     ["thing.single-substation"], object=["zone.substation-area"])
fact("st.5.1-23", "5.1", para("1 red DOUBLE SUBSTATION and 1 blue DOUBLE SUBSTATION")[1], "thing.double-substation",
     ["thing.double-substation", "dim.double-substation-to-opponent-wall"])
KEPT.append(dim("dim.double-substation-to-opponent-wall", "in line with and adjacent to the opposing ALLIANCE WALL",
                (S5_1, S5_6) + NOM, DOUBLE_SUB, Measure.HORIZONTAL_DISTANCE, nominal_len(inch(0)),
                opp(ALLIANCE_WALL)))
fact("st.5.1-24", "5.1", para("2 BARRIERS, 1 separating each COMMUNITY")[1], "thing.barrier", ["thing.barrier"],
     object=["zone.community", "zone.loading-zone"])
fact("st.5.1-25", "5.1", para("The FIELD is populated with")[1], "thing.field", [], object=["thing.field"],
     scope="OUT_NOT_A_RULE")

# READING (amended, WP4): part_of none: "the tape used to mark lines and zones throughout the FIELD is 2-in. (~5 cm)
# ... Tape" (5.2): the tape lies on the FIELD; no words make it a portion of the FIELD.
TAPE = thing("thing.field-tape", "tape used to mark lines and zones", (S5_2,), ThingKind.MARKING, Belonging.SHARED,
             Blank.NOT_STATED, (), term=Blank.NOT_STATED)
D("st.5.2-1", "5.2", words(para("FIELD areas, zones, and markings of consequence")[1], "Unless otherwise specified"),
  "dim.field-tape-width", "line and zone tape width", (S5_2,), TAPE, Measure.WIDTH, nominal_len(inch(2)),
  least="2", most="2")
COMMUNITY = zone("zone.community", "COMMUNITY", (S5_2, gloss("COMMUNITY"), FE_3), Belonging.EACH_ALLIANCE, 1,
                 Unbounded.UNBOUNDED, Tape.INCLUDED, (FIELD,), term="COMMUNITY")
LOADING_ZONE = zone("zone.loading-zone", "LOADING ZONE", (S5_2, gloss("LOADING ZONE"), FE_3), Belonging.EACH_ALLIANCE, 1,
                    Unbounded.UNBOUNDED, Tape.INCLUDED, (FIELD,), term="LOADING ZONE")
SUBSTATION_AREA = zone("zone.substation-area", "SUBSTATION AREA", (S5_2, FE_5), Belonging.EACH_ALLIANCE, 1,
                       Unbounded.UNBOUNDED, Tape.INCLUDED, term="SUBSTATION AREA")
CENTER_LINE = thing("thing.center-line", "CENTER LINE", (S5_2, gloss("CENTER LINE")), ThingKind.MARKING,
                    Belonging.SHARED, 1, (FIELD,), term="CENTER LINE")
# READING (amended, B2): the CENTER LINE is "a white tape line" (5.2, l.661, p. 20) and no width is specified for it, so
# it is the 5.2 tape: "Unless otherwise specified, the tape used to mark lines and zones throughout the FIELD is
# 2-in. (~5 cm) ... Tape" (l.651, p. 20): 2 in. wide, nominal.
D("st.5.2-center-line-width", "5.2", words(para("FIELD areas, zones, and markings of consequence")[1],
                                             "Unless otherwise specified"),
  "dim.center-line-width", "CENTER LINE width (the 5.2 tape)", (S5_2, gloss("CENTER LINE")), CENTER_LINE,
  Measure.WIDTH, nominal_len(inch(2)), least="2", most="2")
STARTING_LINE = thing("thing.starting-line", "STARTING LINE", (S5_2, gloss("STARTING LINE")), ThingKind.MARKING,
                      Belonging.EACH_ALLIANCE, 1, term="STARTING LINE")
STAGING_MARK = thing("thing.staging-mark", "STAGING MARK", (S5_2, gloss("STAGING MARK")), ThingKind.MARKING,
                     Belonging.EACH_ALLIANCE, 4, (FIELD,), term="STAGING MARK")
# READING 6.1.1-B-a: the default staging names the 2 outer and the 2 inner marks: positions of the same marks.
MARK_OUTER = thing("thing.staging-mark-outer", "outer STAGING MARK", (S6_1_1,), ThingKind.MARKING,
                   Belonging.EACH_ALLIANCE, 2, (STAGING_MARK,), term=Blank.NOT_STATED)
MARK_INNER = thing("thing.staging-mark-inner", "inner STAGING MARK", (S6_1_1,), ThingKind.MARKING,
                   Belonging.EACH_ALLIANCE, 2, (STAGING_MARK,), term=Blank.NOT_STATED)
GRID_TAPE_FAR_EDGE = thing("thing.grid-tape-far-edge", "far edge of the GRID tape line", (S5_2, S5_4),
                           ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 1, (GRIDS,), term=Blank.NOT_STATED)
WALL_FACE = thing("thing.alliance-wall-face", "face of the ALLIANCE WALL", (S5_2,), ThingKind.FEATURE,
                  Belonging.EACH_ALLIANCE, 1, (ALLIANCE_WALL,), term=Blank.NOT_STATED)
_aa = para("ALLIANCE AREA: a 20 ft.")[1]
_co = para("COMMUNITY: an 18 ft.")[1]
_lz = para("LOADING ZONE: an 8 ft. 3 in.")[1]
_sm = para("STAGING MARK: 1 of 8 marks")[1]
_sl = para("STARTING LINE: a white tape line")[1]
_sa = para("SUBSTATION AREA: a 12 ft.")[1]
for _stid, _q, _z, _w, _d1, _d2, _ws, _ds in (
        ("st.5.2-2", _aa, ALLIANCE_AREA, ft(20), ft(9, Fraction(41, 4)), None, "240", "118 1/4"),
        ("st.5.2-4", _co, COMMUNITY, ft(18), ft(11, Fraction(3, 8)), ft(16, Fraction(5, 4)), "216", "132 3/8"),
        ("st.5.2-5", _lz, LOADING_ZONE, ft(8, 3), ft(11, Fraction(1, 4)), ft(22, Fraction(1, 4)), "99", "132 1/4"),
        ("st.5.2-9", _sa, SUBSTATION_AREA, ft(12), ft(18, 7), None, "144", "223")):
    _zid = _z.id.split(".", 1)[1]
    _rows = [_z.id, f"dim.{_zid}-width", f"dim.{_zid}-depth"]
    if _z is ALLIANCE_AREA:   # "formed by, and including the ALLIANCE WALL": the wall is part_of it (amended, WP4)
        _rows.append("thing.alliance-wall")
    KEPT.append(dim(f"dim.{_zid}-width", f"{_z.label} width", (_z.sources[0],) + NOM, _z, Measure.WIDTH,
                    nominal_len(_w)))
    KEPT.append(dim(f"dim.{_zid}-depth", f"{_z.label} depth", (_z.sources[0],) + NOM, _z, Measure.DEPTH,
                    band(least=_d1, most=_d2) if _d2 else nominal_len(_d1)))
    fact(_stid, "5.2", _q, _z.id, _rows, measure="WIDTH", number=num(_ws, _ws, "in"))
fact("st.5.2-3", "5.2", para("CENTER LINE: a white tape line")[1], "thing.center-line", ["thing.center-line"])
fact("st.5.2-6", "5.2", words(_sm, "STAGING MARK: 1 of 8 marks", "black tape."), "thing.staging-mark",
     ["thing.staging-mark", "dim.staging-mark-size", "dim.staging-mark-depth"], measure="COUNT",
     number=num("8", "8", "items"))
KEPT.append(dim("dim.staging-mark-size", "4 in. by 4 in. cross", (S5_2,) + NOM, STAGING_MARK, Measure.WIDTH,
                nominal_len(inch(4))))
# READING (amended, WP4): "Marks are 4 in. (~10 cm) by 4 in. (~10 cm) crosses made from black tape." (5.2): two
# sides; for a floor mark WIDTH is across the field and DEPTH along it, so the second 4 in. is the DEPTH.
KEPT.append(dim("dim.staging-mark-depth", "4 in. by 4 in. cross", (S5_2,) + NOM, STAGING_MARK, Measure.DEPTH,
                nominal_len(inch(4))))
D("st.5.2-7", "5.2", words(_sm, "Marks are spaced 4 ft. (~122 cm) apart from each other."), "dim.staging-mark-spacing",
  "STAGING MARK spacing", (S5_2,), STAGING_MARK, Measure.SPACING, nominal_len(ft(4)), least="48", most="48")
D("st.5.2-8", "5.2", words(_sm, "Each set of 4 marks is centered about the width of the COMMUNITY",
                           "as shown in Figure 5-7."), "dim.staging-mark-to-grid-tape",
  "STAGING MARKS from the far edge of the GRID tape", (S5_2,), STAGING_MARK, Measure.HORIZONTAL_DISTANCE,
  nominal_len(ft(18, 8)), own(GRID_TAPE_FAR_EDGE), least="224", most="224", extra=["thing.grid-tape-far-edge"])
S("st.5.2-10", "5.2", words(_sm, "A small, light mark may be added"), "IS", "thing.staging-mark", "may be added",
  scope="OUT_NOT_A_RULE")
# READ FROM IMAGE (Figure 5-7): the STAGING MARK nearest the guardrail is 3 ft. 1/4 in. from it.
D("st.5.2-11", "5.2", "3 ft. ¼ in. (~92 cm)", "dim.staging-mark-to-guardrail",
  "nearest STAGING MARK to the guardrail (Figure 5-7)", (S5_2,), STAGING_MARK, Measure.HORIZONTAL_DISTANCE,
  nominal_len(ft(3, Fraction(1, 4))), GUARDRAIL, least="36 1/4", most="36 1/4", read_from="IMAGE")
D("st.5.2-12", "5.2", _sl, "dim.starting-line-from-wall", "STARTING LINE from the face of the ALLIANCE WALL", (S5_2,),
  STARTING_LINE, Measure.HORIZONTAL_DISTANCE, nominal_len(ft(2, 4)), own(WALL_FACE), least="28", most="28",
  extra=["thing.alliance-wall-face"])

# ---- 5.3 BARRIER
_ba = para("A BARRIER is a 7 ft. 4 in.")[1]
BARRIER_BASE = thing("thing.barrier-base", "BARRIER base", (S5_3,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE,
                     1, (BARRIER,), term=Blank.NOT_STATED)
BARRIER_WALL = thing("thing.barrier-wall", "BARRIER polycarbonate wall", (S5_3,), ThingKind.FIXED_STRUCTURE,
                     Belonging.EACH_ALLIANCE, 1, (BARRIER,), term=Blank.NOT_STATED)
D("st.5.3-1", "5.3", words(_ba, "A BARRIER is a 7 ft. 4 in.", "adjacent LOADING ZONE."), "dim.barrier-length",
  "BARRIER length", (S5_3, gloss("BARRIER")), BARRIER, Measure.LENGTH, nominal_len(ft(7, 4)), least="88", most="88")
for _i, (_s, _e, _of, _m, _v, _n) in enumerate((
        ("The BARRIER has a base that is 1 ft. 4 in.", "wide", BARRIER_BASE, Measure.WIDTH, ft(1, 4), "16"),
        ("and ¼ in. (~6 mm) tall.", None, BARRIER_BASE, Measure.HEIGHT, inch(Fraction(1, 4)), "1/4"),
        ("The base supports a ½ in. (~13 mm) thick", None, BARRIER_WALL, Measure.THICKNESS, inch(Fraction(1, 2)), "1/2"),
        ("1 ft. ¼ in. (~31 cm) tall polycarbonate wall.", None, BARRIER_WALL, Measure.HEIGHT, ft(1, Fraction(1, 4)),
         "12 1/4")), 2):
    D(f"st.5.3-{_i}", "5.3", words(_ba, _s, _e), f"dim.barrier-{_of.id.split('-', 1)[1]}-{_m.name.lower()}",
      f"{_of.label} {_m.name.lower()}", (S5_3,), _of, _m, nominal_len(_v), least=_n, most=_n)
S("st.5.3-6", "5.3", words(_ba, "A strip of white tape traces the top"), "IS", "thing.barrier", "traces",
  scope="OUT_NOT_A_RULE")

# ---- 5.4 CHARGE STATION
_cs1 = para("A CHARGE STATION is an 8 ft.")[1]
_cs2 = para("The main pivoting surface")[1]
_cs3 = para("Polycarbonate ramps are located")[1]
CS_CENTER = thing("thing.charge-station-center", "center of the CHARGE STATION", (S5_4,), ThingKind.FEATURE,
                  Belonging.EACH_ALLIANCE, 1, (CHARGE_STATION,), term=Blank.NOT_STATED)
CS_TOP = thing("thing.charge-station-top", "CHARGE STATION main pivoting frame (top surface)", (S5_4,),
               ThingKind.MOVING_STRUCTURE, Belonging.EACH_ALLIANCE, 1, (CHARGE_STATION,), term=Blank.NOT_STATED)
CS_RAMP = thing("thing.charge-station-ramp", "CHARGE STATION lead-in ramp", (S5_4,), ThingKind.MOVING_STRUCTURE,
                Belonging.EACH_ALLIANCE, 2, (CHARGE_STATION,), term=Blank.NOT_STATED)
CS_SUPPORT = thing("thing.charge-station-support", "CHARGE STATION support structure (base frame)", (S5_4,),
                   ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 1, (CHARGE_STATION,), term=Blank.NOT_STATED)
CS_HINGE = thing("thing.charge-station-hinge", "CHARGE STATION double hinge", (S5_4,), ThingKind.FIXED_STRUCTURE,
                 Belonging.EACH_ALLIANCE, 4, (CHARGE_STATION,), term=Blank.NOT_STATED)
CS_GUARD = thing("thing.charge-station-guard", "CHARGE STATION short-edge guard", (S5_4,), ThingKind.FIXED_STRUCTURE,
                 Belonging.EACH_ALLIANCE, 2, (CHARGE_STATION,), term=Blank.NOT_STATED)
# READING (amended, WP4): kind MOVING_STRUCTURE, not a sensing target: "ALLIANCE colored lights located along the short
# edges of the CHARGE STATION and at the 4 corners of the top surface indicate if it is LEVEL" (5.4.1): the field's
# own indicator for people, part of the CHARGE STATION; the corner lights ride on the pivoting top surface.
CS_LIGHTS = thing("thing.charge-station-lights", "CHARGE STATION lights", (S5_4_1,), ThingKind.MOVING_STRUCTURE,
                  Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (CHARGE_STATION,), term=Blank.NOT_STATED)
D("st.5.4-1", "5.4", words(_cs1, "A CHARGE STATION is an 8 ft. 1¼ in. (~247 cm) wide"), "dim.charge-station-width",
  "CHARGE STATION width", (S5_4, gloss("CHARGE STATION")), CHARGE_STATION, Measure.WIDTH,
  nominal_len(ft(8, Fraction(5, 4))), least="97 1/4", most="97 1/4")
D("st.5.4-2", "5.4", words(_cs1, "6 ft. 4⅛ in. (~193 cm) deep structure"), "dim.charge-station-depth",
  "CHARGE STATION depth", (S5_4, gloss("CHARGE STATION")), CHARGE_STATION, Measure.DEPTH,
  nominal_len(ft(6, Fraction(33, 8))), least="76 1/8", most="76 1/8")
D("st.5.4-3", "5.4", words(_cs1, "that is located in each COMMUNITY such that its center is 8 ft. 2⅝ in.",
                           "centered in the width of the COMMUNITY."), "dim.charge-station-center-to-grid-tape",
  "center from the far edge of the GRID tape line", (S5_4, gloss("CHARGE STATION")), CS_CENTER,
  Measure.HORIZONTAL_DISTANCE, nominal_len(ft(8, Fraction(21, 8))), own(GRID_TAPE_FAR_EDGE), least="98 5/8",
  most="98 5/8", extra=["thing.charge-station-center", "thing.grid-tape-far-edge"])
fact("st.5.4-4", "5.4", words(_cs1, "Each CHARGE STATION consists of"), "thing.charge-station",
     ["thing.charge-station-top", "thing.charge-station-ramp", "thing.charge-station-support",
      "thing.charge-station-hinge"])
KEPT.extend((dim("dim.charge-station-top-width", "main pivoting surface width", (S5_4,) + NOM, CS_TOP, Measure.WIDTH,
                 nominal_len(ft(8))),
             dim("dim.charge-station-top-depth", "main pivoting surface depth", (S5_4,) + NOM, CS_TOP, Measure.DEPTH,
                 nominal_len(ft(4)))))
fact("st.5.4-5", "5.4", words(_cs2, "The main pivoting surface of a CHARGE STATION is 8 ft.", "(~122 cm) deep."),
     "thing.charge-station-top", ["dim.charge-station-top-width", "dim.charge-station-top-depth"])
D("st.5.4-6", "5.4", words(_cs2, "It pivots +/- 15° about its long axis."), "dim.charge-station-top-tilt",
  "main pivoting surface tilt about its long axis", (S5_4,), CS_TOP, Measure.ANGLE,
  band(Angle(0), Angle(-15), Angle(15)), CARPET, least="-15", most="15", unit="deg")
# READING 5.4: the top's height is 9 1/8 in. when parallel and its highest edge 1 ft. 4 in. when pivoted to 15
# deg: one band over its travel (nominal at level), so no condition sits in a label.
D("st.5.4-7", "5.4", words(_cs2, "When parallel to FIELD carpet, the top polycarbonate surface is 9⅛ in.",
                           "1 ft. 4 in. (~41 cm) above FIELD carpet."), "dim.charge-station-top-height",
  "top surface height above carpet (level to fully tilted)", (S5_4,), CS_TOP, Measure.TOP_ABOVE,
  band(inch(Fraction(73, 8)), inch(Fraction(73, 8)), ft(1, 4)), CARPET, least="9 1/8", most="16")
S("st.5.4-8", "5.4", words(_cs2, "In normal operation, a CHARGE STATION will naturally return"), "IS",
  "thing.charge-station", "returns", scope="OUT_NOT_A_RULE")
# (st.5.4-9, LEVEL, is written with the LEVEL state in Pass 6.)
D("st.5.4-10", "5.4", words(_cs3, "Polycarbonate ramps are located", "span the full width of the CHARGE STATION."),
  "dim.charge-station-ramp-length", "ramp length", (S5_4,), CS_RAMP, Measure.LENGTH,
  nominal_len(ft(1, Fraction(25, 8))), least="15 1/8", most="15 1/8", extra=["thing.charge-station-ramp"])
D("st.5.4-11", "5.4", words(_cs3, "When the CHARGE STATION top is LEVEL, the ramps are tilted",
                            "as shown in Figure 5-10."), "dim.charge-station-ramp-angle",
  "ramp angle (approx. 34 1/4 deg at LEVEL, 11 to 71 1/2 deg fully tilted)", (S5_4,), CS_RAMP, Measure.ANGLE,
  band(Angle(Fraction(137, 4)), Angle(11), Angle(Fraction(143, 2)), Exactness.APPROXIMATE), CARPET,
  least="11", most="71 1/2", unit="deg")
S("st.5.4-12", "5.4", words(_cs3, "The ramps pivot and slide as the main pivoting surface moves."), "IS",
  "thing.charge-station-ramp", "pivot and slide", scope="OUT_NOT_A_RULE")
fact("st.5.4-13", "5.4", para("The short edges of the CHARGE STATION")[1], "thing.charge-station-guard",
     ["thing.charge-station-guard"])
fact("st.5.4.1-1", "5.4.1", para("ALLIANCE colored lights located along the short edges")[1],
     "thing.charge-station-lights", ["thing.charge-station-lights"])

# ---- 5.5 GRIDS: GRIDS, ROWS, NODES (numbered 1-9 along each ROW, left to right from the alliance's own
# DRIVER STATIONS, for LINKS), CONE NODES, CUBE NODES, HYBRID NODE carpet zones
_g1 = para("A collection of 3 GRIDS")[1]
_g2 = para("A GRID is a 3 ft. 10 in.")[1]
_g3 = para("Each set of GRIDS is divided")[1]
_g4 = para("A HYBRID NODE is a 1 ft. 4 in.")[1]
_g5 = para("Each CUBE NODE is a polycarbonate shelf")[1]
_g6 = para("Each CONE NODE is a 1¼ in.")[1]
GRID_OUTER = thing("thing.grid-outer", "outer GRID", (S5_5,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 2,
                   (GRIDS,), term=Blank.NOT_STATED)
# READING (amended, B2; was NOT_STATED in B1): term "CO-OP GRID". 5.5 introduces it by name in capitals: "A
# collection of 3 GRIDS consisting of 2 outer GRIDS and a Coopertition (CO-OP) GRID" (l.751, p. 25), and the manual
# prints it on its own wherever it is used: "The CO-OP GRID is 5 ft. 6 in. (~168 cm) wide." (l.761, p. 26), Figures
# 5-12 and 5-13 ("CO-OP GRID"), Table 6-2 "each ALLIANCE'S CO-OP GRID" (l.1303, p. 48). The outer GRIDS ("outer" in
# lower case) stay named through the GRID group. (Blind settlement 2023-S024, judged ambiguous.)
GRID_COOP = thing("thing.grid-coop", "CO-OP GRID", (S5_5,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 1,
                  (GRIDS,), term="CO-OP GRID")
# READING (amended, B1): ordered by 5.5: "A collection of 3 GRIDS consisting of 2 outer GRIDS and a Coopertition
# (CO-OP) GRID" (l.751, p. 25), and again "Outer GRIDS are 6 ft. 3 in. ... The CO-OP GRID is 5 ft. 6 in." (l.761).
GRID = thing("thing.grid", "GRID", (S5_5, gloss("GRID")), ThingKind.GROUPING, Belonging.EACH_ALLIANCE,
             Blank.NOT_APPLICABLE, members=(GRID_OUTER, GRID_COOP), term="GRID", ordered_by=(S5_5,))
GRID_FRONT = thing("thing.grid-front-face", "front face of the GRID (its ALLIANCE-colored tape front plane)", (S5_5,),
                   ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 1, (GRIDS,), term=Blank.NOT_STATED)
GRIDS_SPACE = zone("zone.grids", "space of the GRIDS", (T6_1, S5_5), Belonging.EACH_ALLIANCE, 1, Blank.NOT_STATED,
                   Tape.INCLUDED, (GRIDS,), term=Blank.NOT_STATED)
fact("st.5.5-1", "5.5", words(_g1, "A collection of 3 GRIDS", "adjacent to the guardrail and BARRIER."), "thing.grids",
     ["thing.grid-outer", "thing.grid-coop"], measure="COUNT", number=num("3", "3", "items"))
KEPT.extend(dim(f"dim.grids-{m.name.lower()}", f"full assembly of GRIDS {m.name.lower()}", (S5_5,) + NOM, GRIDS, m,
                nominal_len(v)) for m, v in ((Measure.WIDTH, ft(18, Fraction(1, 2))), (Measure.HEIGHT, ft(4, Fraction(1, 4))),
                                             (Measure.DEPTH, ft(4, Fraction(33, 4)))))
fact("st.5.5-2", "5.5", words(_g1, "The full assembly is 18 ft. ½ in.", "(~143 cm) deep."), "thing.grids",
     ["dim.grids-width", "dim.grids-height", "dim.grids-depth"])
fact("st.5.5-3", "5.5", words(_g1, "A strip of ALLIANCE-colored tape is included"), "thing.grids",
     ["thing.grid-front-face", "zone.grids"])
KEPT.extend((dim("dim.grid-height", "GRID height", (S5_5, gloss("GRID")) + NOM, GRID, Measure.HEIGHT,
                 nominal_len(ft(3, 10))),
             dim("dim.grid-depth", "GRID depth including the tape line", (S5_5, gloss("GRID")) + NOM, GRID,
                 Measure.DEPTH, nominal_len(ft(4, Fraction(33, 4)))),
             dim("dim.grid-outer-width", "outer GRID width", (S5_5,) + NOM, GRID_OUTER, Measure.WIDTH,
                 nominal_len(ft(6, 3))),
             dim("dim.grid-coop-width", "CO-OP GRID width", (S5_5,) + NOM, GRID_COOP, Measure.WIDTH,
                 nominal_len(ft(5, 6)))))
fact("st.5.5-4", "5.5", words(_g2, "A GRID is a 3 ft. 10 in.", "ALLIANCE colored tape line."), "thing.grid",
     ["thing.grid", "dim.grid-height", "dim.grid-depth"])
fact("st.5.5-5", "5.5", words(_g2, "Outer GRIDS are 6 ft. 3 in.", "(~191 cm) wide."), "thing.grid-outer",
     ["dim.grid-outer-width"])
fact("st.5.5-6", "5.5", words(_g2, "The CO-OP GRID is 5 ft. 6 in."), "thing.grid-coop", ["dim.grid-coop-width"])
# READING (amended, C1): "Each set of GRIDS is divided into 3 ROWS. A ROW is a series of 9 horizontally adjacent NODES
# ... The bottom ROW consists of 9 HYBRID NODES. The middle ROW and top ROW each consist of 6 CONE NODES and 3 CUBE
# NODES." (5.5, l.771, p. 26): each ROW is one copy per set of GRIDS (per alliance), part of the set of GRIDS, and is
# named through the ROW group, which that line orders bottom, middle, top ("bottom ROW", "middle ROW" and "top ROW" are
# not defined terms). Each ROW's 9 NODES are a part of it with 9 copies, so its award still counts, and its Cap still
# caps, per NODE ("only 1 GAME PIECE is counted per NODE", 6.4.1, l.1262, p. 46: Cap.each_copy_of): the bottom ROW's
# are the HYBRID NODES (their term); the middle and top ROWS' NODES are unnamed. (B4 made each ROW a 9-copy Thing, so a
# reader counted 9 middle ROWS per alliance.)
ROW_BOTTOM, ROW_MIDDLE, ROW_TOP = (
    thing(f"thing.row-{_w}", f"{_w} ROW", (S5_5, gloss("ROW")), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 1,
          (GRIDS,), term=Blank.NOT_STATED) for _w in ("bottom", "middle", "top"))
NODE_BOTTOM = thing("thing.node-bottom", "HYBRID NODE (the bottom ROW: 9 HYBRID NODES)", (S5_5, gloss("ROW")),
                    ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 9, (GRID_OUTER, GRID_COOP, ROW_BOTTOM),
                    term="HYBRID NODE")
NODE_MIDDLE = thing("thing.node-middle", "NODE of the middle ROW (9 per set of GRIDS)", (S5_5, gloss("ROW")),
                    ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 9, (GRID_OUTER, GRID_COOP, ROW_MIDDLE),
                    term=Blank.NOT_STATED)
NODE_TOP = thing("thing.node-top", "NODE of the top ROW (9 per set of GRIDS)", (S5_5, gloss("ROW")),
                 ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 9, (GRID_OUTER, GRID_COOP, ROW_TOP),
                 term=Blank.NOT_STATED)
ROWS = thing("thing.row", "ROW", (S5_5, gloss("ROW")), ThingKind.GROUPING, Belonging.EACH_ALLIANCE,
             Blank.NOT_APPLICABLE, members=(ROW_BOTTOM, ROW_MIDDLE, ROW_TOP), term="ROW", ordered_by=(S5_5,))
# READING (amended, B2; B4: its ROW is the ROW's own Thing): a middle or top ROW CONE or CUBE NODE is part of its ROW
# (it is one kind of that ROW's NODES): "The middle ROW and top ROW each consist of 6 CONE NODES and 3 CUBE NODES."
# (5.5, l.771, p. 26). The CONE and CUBE NODES are ordered by that line: middle, top.
CONE_NODE_MID = thing("thing.cone-node-middle", "middle ROW CONE NODE", (S5_5,), ThingKind.FIXED_STRUCTURE,
                      Belonging.EACH_ALLIANCE, 6, (NODE_MIDDLE,), term=Blank.NOT_STATED)
CONE_NODE_TOP = thing("thing.cone-node-top", "top ROW CONE NODE", (S5_5,), ThingKind.FIXED_STRUCTURE,
                      Belonging.EACH_ALLIANCE, 6, (NODE_TOP,), term=Blank.NOT_STATED)
CONE_NODE = thing("thing.cone-node", "CONE NODE", (S5_5, gloss("CONE NODE")), ThingKind.GROUPING,
                  Belonging.EACH_ALLIANCE, Blank.NOT_APPLICABLE, members=(CONE_NODE_MID, CONE_NODE_TOP),
                  term="CONE NODE", ordered_by=(S5_5,))
CUBE_NODE_MID = thing("thing.cube-node-middle", "middle ROW CUBE NODE", (S5_5,), ThingKind.FIXED_STRUCTURE,
                      Belonging.EACH_ALLIANCE, 3, (NODE_MIDDLE,), term=Blank.NOT_STATED)
CUBE_NODE_TOP = thing("thing.cube-node-top", "top ROW CUBE NODE", (S5_5,), ThingKind.FIXED_STRUCTURE,
                      Belonging.EACH_ALLIANCE, 3, (NODE_TOP,), term=Blank.NOT_STATED)
CUBE_NODE = thing("thing.cube-node", "CUBE NODE", (S5_5, gloss("CUBE NODE")), ThingKind.GROUPING,
                  Belonging.EACH_ALLIANCE, Blank.NOT_APPLICABLE, members=(CUBE_NODE_MID, CUBE_NODE_TOP),
                  term="CUBE NODE", ordered_by=(S5_5,))
# READING (WP4): §5.5, p. 26, line 771, has one set of nine horizontally adjacent scoring places per ROW.
# Figure 5-14 shows CONE, CUBE, CONE on each of the three GRIDS in each upper ROW. Both alliances use
# positions 1–9 along the ROW from field +y to −y. A CUBE shelf occupies position 2, 5 or 8; a CONE tip
# occupies 1, 3, 4, 6, 7 or 9. The feature geometry uses these same numbers. The physical subtype rows
# carry the manual's dimensions; the NODE group, row awards and per-node ceilings count the row positions.
NODE = thing("thing.node", "NODE", (S5_5, gloss("NODE")), ThingKind.GROUPING, Belonging.EACH_ALLIANCE,
             Blank.NOT_APPLICABLE, members=(NODE_BOTTOM, NODE_MIDDLE, NODE_TOP), term="NODE", ordered_by=(S5_5,))
fact("st.5.5-7", "5.5", para("Each GRID contains 9")[1], "thing.grid", ["thing.node"], measure="COUNT",
     number=num("9", "9", "items"))
fact("st.5.5-8", "5.5", para("3 HYBRID NODES")[1], "thing.grid", ["thing.node-bottom"], measure="COUNT",
     number=num("3", "3", "items"))
fact("st.5.5-9", "5.5", para("2 CUBE NODES, and")[1], "thing.grid", ["thing.cube-node"], measure="COUNT",
     number=num("2", "2", "items"))
fact("st.5.5-10", "5.5", para("4 CONE NODES.")[1], "thing.grid", ["thing.cone-node"], measure="COUNT",
     number=num("4", "4", "items"))
fact("st.5.5-11", "5.5", words(_g3, "Each set of GRIDS is divided into 3 ROWS."), "thing.grids",
     ["thing.row", "thing.row-bottom", "thing.row-middle", "thing.row-top"], measure="COUNT",
     number=num("3", "3", "items"))
fact("st.5.5-12", "5.5", words(_g3, "A ROW is a series of 9 horizontally adjacent NODES", "common number of points."),
     "thing.row", ["thing.node-bottom", "thing.node-middle", "thing.node-top"], measure="COUNT",
     number=num("9", "9", "items"))
fact("st.5.5-13", "5.5", words(_g3, "The bottom ROW consists of 9 HYBRID NODES."), "thing.row-bottom",
     ["thing.node-bottom"], measure="COUNT", number=num("9", "9", "items"))
fact("st.5.5-14", "5.5", words(_g3, "The middle ROW and top ROW each consist of 6 CONE NODES and 3 CUBE NODES."),
     "thing.row-middle", ["thing.node-middle", "thing.node-top", "thing.cone-node-middle", "thing.cone-node-top",
                          "thing.cube-node-middle", "thing.cube-node-top"], object=["thing.row-top"])
# READING 5.5: two widths of HYBRID NODE (the 2 outermost and the rest): the carpeted surfaces are zones of their
# own, so each width is stated once; together they are the 9 HYBRID NODE surfaces of the bottom ROW.
HYBRID_OUTER = zone("zone.hybrid-node-outermost", "outermost HYBRID NODE carpeted surface", (S5_5,),
                    Belonging.EACH_ALLIANCE, 2, Blank.NOT_STATED, Blank.NOT_STATED, (NODE_BOTTOM,),
                    term=Blank.NOT_STATED)
HYBRID_INNER = zone("zone.hybrid-node-other", "other HYBRID NODE carpeted surface", (S5_5,), Belonging.EACH_ALLIANCE,
                    7, Blank.NOT_STATED, Blank.NOT_STATED, (NODE_BOTTOM,), term=Blank.NOT_STATED)
HYBRID_DIVIDER = thing("thing.hybrid-node-divider", "HYBRID NODE divider", (S5_5,), ThingKind.FIXED_STRUCTURE,
                       Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (NODE_BOTTOM,), term=Blank.NOT_STATED)
KEPT.extend((dim("dim.hybrid-node-depth-outermost", "HYBRID NODE depth", (S5_5, gloss("HYBRID NODE")) + NOM,
                 HYBRID_OUTER, Measure.DEPTH, nominal_len(ft(1, 4))),
             dim("dim.hybrid-node-depth-other", "HYBRID NODE depth", (S5_5, gloss("HYBRID NODE")) + NOM, HYBRID_INNER,
                 Measure.DEPTH, nominal_len(ft(1, 4))),
             dim("dim.hybrid-node-width-outermost", "outermost HYBRID NODE width", (S5_5,) + NOM, HYBRID_OUTER,
                 Measure.WIDTH, nominal_len(ft(2, Fraction(7, 4)))),
             dim("dim.hybrid-node-width-other", "other HYBRID NODE width", (S5_5,) + NOM, HYBRID_INNER, Measure.WIDTH,
                 nominal_len(ft(1, Fraction(13, 2)))),
             dim("dim.hybrid-node-divider-height", "HYBRID NODE divider height", (S5_5,) + NOM, HYBRID_DIVIDER,
                 Measure.HEIGHT, nominal_len(inch(5)))))
fact("st.5.5-15", "5.5", words(_g4, "A HYBRID NODE is a 1 ft. 4 in.", "contained within the GRID."),
     "thing.node-bottom", ["zone.hybrid-node-outermost", "zone.hybrid-node-other", "dim.hybrid-node-depth-outermost",
                           "dim.hybrid-node-depth-other"])
fact("st.5.5-16", "5.5", words(_g4, "The 2 outermost HYBRID NODES", "(~47 cm) wide."), "thing.node-bottom",
     ["dim.hybrid-node-width-outermost", "dim.hybrid-node-width-other"])
fact("st.5.5-17", "5.5", words(_g4, "HYBRID NODES have 5 in. (~13 cm) tall dividers between them."),
     "thing.hybrid-node-divider", ["thing.hybrid-node-divider", "dim.hybrid-node-divider-height"])
S("st.5.5-18", "5.5", words(_g4, "A guardrail or BARRIER runs coincident"), "IS", "thing.grids", "limits access",
  scope="OUT_NOT_A_RULE")
CUBE_WALL = thing("thing.cube-node-wall", "CUBE NODE vertical wall", (S5_5,), ThingKind.FIXED_STRUCTURE,
                  Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (CUBE_NODE_MID, CUBE_NODE_TOP), term=Blank.NOT_STATED)
CUBE_REAR_TOP = thing("thing.cube-node-top-rear-wall", "angled rear wall of the top ROW CUBE NODE", (S5_5,),
                      ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 3, (CUBE_NODE_TOP,), term=Blank.NOT_STATED)
KEPT.extend((dim("dim.cube-node-width", "CUBE NODE shelf width", (S5_5, gloss("CUBE NODE")) + NOM, CUBE_NODE,
                 Measure.WIDTH, nominal_len(ft(1, Fraction(25, 4)))),
             dim("dim.cube-node-depth", "CUBE NODE shelf depth", (S5_5, gloss("CUBE NODE")) + NOM, CUBE_NODE,
                 Measure.DEPTH, nominal_len(ft(1, 5))),
             dim("dim.cube-node-wall-height", "CUBE NODE wall height", (S5_5,) + NOM, CUBE_WALL, Measure.HEIGHT,
                 nominal_len(inch(3))),
             dim("dim.cube-node-middle-wall-top", "middle ROW CUBE NODE wall top above carpet", (S5_5,) + NOM,
                 CUBE_NODE_MID, Measure.TOP_ABOVE, nominal_len(ft(1, Fraction(23, 2))), CARPET),
             dim("dim.cube-node-top-wall-top", "top ROW CUBE NODE wall top above carpet", (S5_5,) + NOM,
                 CUBE_NODE_TOP, Measure.TOP_ABOVE, nominal_len(ft(2, Fraction(23, 2))), CARPET),
             dim("dim.cube-node-middle-from-front", "front of a middle ROW CUBE NODE from the GRID front face",
                 (S5_5,) + NOM, CUBE_NODE_MID, Measure.HORIZONTAL_DISTANCE, nominal_len(ft(1, Fraction(9, 4))),
                 own(GRID_FRONT)),
             dim("dim.cube-node-top-from-front", "front of a top ROW CUBE NODE from the GRID front face",
                 (S5_5,) + NOM, CUBE_NODE_TOP, Measure.HORIZONTAL_DISTANCE, nominal_len(ft(2, Fraction(61, 8))),
                 own(GRID_FRONT))))
fact("st.5.5-19", "5.5", words(_g5, "Each CUBE NODE is a polycarbonate shelf", "(~43 cm) deep."), "thing.cube-node",
     ["dim.cube-node-width", "dim.cube-node-depth"])
fact("st.5.5-20", "5.5", words(_g5, "CUBE NODES are surrounded by 3 in.", "which is angled."), "thing.cube-node",
     ["thing.cube-node-wall", "thing.cube-node-top-rear-wall", "dim.cube-node-wall-height"])
fact("st.5.5-21", "5.5", words(_g5, "The distance from the FIELD carpet to the top of a middle ROW CUBE NODE wall",
                               "from the front face of the GRID."), "thing.cube-node",
     ["dim.cube-node-middle-wall-top", "dim.cube-node-top-wall-top", "dim.cube-node-middle-from-front",
      "dim.cube-node-top-from-front"], object=["thing.grid-front-face"])
CONE_NODE_PLUG = thing("thing.cone-node-plug", "CONE NODE plug", (S5_5,), ThingKind.FIXED_STRUCTURE,
                       Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (CONE_NODE_MID, CONE_NODE_TOP), term=Blank.NOT_STATED)
CONE_FIN = thing("thing.cone-node-fin", "polycarbonate fin between CONE NODES", (S5_5,), ThingKind.FIXED_STRUCTURE,
                 Belonging.EACH_ALLIANCE, 6, (GRIDS,), term=Blank.NOT_STATED)
CONE_SLOPE = thing("thing.cone-node-surface", "textured plastic surface beneath the CONE NODES", (S5_5,),
                   ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (GRIDS,),
                   term=Blank.NOT_STATED)
KEPT.extend((dim("dim.cone-node-diameter", "CONE NODE outer diameter (1 1/4 in. Schedule 40 pipe)",
                 (S5_5, gloss("CONE NODE")) + NOM, CONE_NODE, Measure.DIAMETER, nominal_len(inch(Fraction(166, 100)))),
             dim("dim.cone-node-angle", "CONE NODES perpendicular to carpet", (S5_5,) + NOM, CONE_NODE,
                 Measure.ANGLE, band(Angle(90)), CARPET),
             dim("dim.cone-node-middle-top", "middle ROW CONE NODE top above carpet", (S5_5,) + NOM, CONE_NODE_MID,
                 Measure.TOP_ABOVE, nominal_len(ft(2, 10)), CARPET),
             dim("dim.cone-node-top-top", "top ROW CONE NODE top above carpet", (S5_5,) + NOM, CONE_NODE_TOP,
                 Measure.TOP_ABOVE, nominal_len(ft(3, 10)), CARPET),
             dim("dim.cone-node-middle-from-front", "center of a middle ROW CONE NODE from the GRID front face",
                 (S5_5,) + NOM, CONE_NODE_MID, Measure.HORIZONTAL_DISTANCE, nominal_len(ft(1, Fraction(43, 4))),
                 own(GRID_FRONT)),
             dim("dim.cone-node-top-from-front", "center of a top ROW CONE NODE from the GRID front face",
                 (S5_5,) + NOM, CONE_NODE_TOP, Measure.HORIZONTAL_DISTANCE, nominal_len(ft(3, Fraction(15, 4))),
                 own(GRID_FRONT)),
             dim("dim.cone-node-surface-angle", "surface beneath CONE NODES angle from carpet", (S5_5,) + NOM,
                 CONE_SLOPE, Measure.ANGLE, band(Angle(35), exact=Exactness.APPROXIMATE), CARPET)))
fact("st.5.5-22", "5.5", words(_g6, "Each CONE NODE is a 1¼ in. Schedule 40", "(Caplugs part number CCF-RT-13-1)."),
     "thing.cone-node", ["dim.cone-node-diameter", "thing.cone-node-plug"])
fact("st.5.5-23", "5.5", words(_g6, "CONE NODES are perpendicular to FIELD carpet.", "from the front face of the GRID."),
     "thing.cone-node", ["dim.cone-node-angle", "dim.cone-node-middle-top", "dim.cone-node-top-top",
                         "dim.cone-node-middle-from-front", "dim.cone-node-top-from-front"],
     object=["thing.grid-front-face"])
fact("st.5.5-24", "5.5", words(_g6, "A polycarbonate fin runs between each"), "thing.cone-node",
     ["thing.cone-node-fin", "thing.cone-node-surface", "dim.cone-node-surface-angle"])

# ---- 5.6 SUBSTATIONS and PORTALS (two field designs: a FIELD Thing per design, FEATUREs per design)
_su1 = para("A SUBSTATION is an assembly used")[1]
_su2 = para("Each SUBSTATION contains a PORTAL")[1]
_su3 = para("Each ALLIANCE’S DOUBLE SUBSTATION is attached")[1]
_ss = para("A SINGLE SUBSTATION is 8 ft.")[1]
_ds1 = para("A DOUBLE SUBSTATION is a 6 ft. 6 in.")[1]
_ds2 = para("Grate openings are defined")[1]
_ds3 = para("The DOUBLE SUBSTATION PORTAL is the volume")[1]
_ds4 = para("Sliding shelves made of")[1]
_ds5 = para("Each DOUBLE SUBSTATION is located between")[1]
# READING (amended, B1): terms. The manual never prints "SINGLE SUBSTATION PORTAL": 5.6.1 says "The PORTAL for the
# SINGLE SUBSTATION is defined by the flap, ..." (l.829), ordinary words around the glossary's PORTAL (l.4619):
# NOT_STATED. 5.6.2 defines the other in capitals: "The DOUBLE SUBSTATION PORTAL is the volume contained between the
# window and the bent polycarbonate guard" (l.845, p. 37): its term stays.
# READING (amended, B3): the owner's ruling of 2026-12-02: the run is printed once, but only inside a rule, H505 "DRIVE
# TEAMS may not extend any body part into the SINGLE SUBSTATION PORTAL" (l.2296, p. 73); no section introduces or
# defines it, so it is not a term: NOT_STATED stays.
PORTAL_SINGLE = zone("zone.portal-single", "SINGLE SUBSTATION PORTAL", (S5_6, S5_6_1, gloss("PORTAL")),
                     Belonging.EACH_ALLIANCE, 1, Blank.NOT_STATED, Blank.NOT_APPLICABLE, (SINGLE_SUB,),
                     term=Blank.NOT_STATED)
PORTAL_DOUBLE = zone("zone.portal-double", "DOUBLE SUBSTATION PORTAL", (S5_6, S5_6_2, gloss("PORTAL")),
                     Belonging.EACH_ALLIANCE, 1, Blank.NOT_STATED, Blank.NOT_APPLICABLE, (DOUBLE_SUB,),
                     term="DOUBLE SUBSTATION PORTAL")
# Section 5.6 defines PORTAL for both substations. Its two members have no stated order.
PORTAL = thing("thing.portal", "PORTAL", (S5_6, gloss("PORTAL")), ThingKind.GROUPING, Belonging.EACH_ALLIANCE,
               Blank.NOT_APPLICABLE, members=(PORTAL_SINGLE, PORTAL_DOUBLE), term="PORTAL")
fact("st.5.6-1", "5.6", _su1, "thing.substation", ["thing.substation"], object=["zone.substation-area"])
fact("st.5.6-2", "5.6", _su2, "thing.substation", ["thing.portal", "zone.portal-single", "zone.portal-double"])
fact("st.5.6-3", "5.6", words(_su3, "Each ALLIANCE’S DOUBLE SUBSTATION is attached", "ALLIANCE WALL."),
     "thing.double-substation", ["dim.double-substation-to-opponent-wall"])
fact("st.5.6-4", "5.6", words(_su3, "Each SINGLE SUBSTATION is in-line with the guardrail."), "thing.single-substation",
     ["dim.single-substation-face-traditional", "dim.single-substation-face-andymark"])
S("st.5.6-5", "5.6", para("We recognize that some individuals may need an accommodation")[1], "IS", "", "accommodation",
  scope="OUT_NOT_A_RULE")
SS_FACE_T = thing("thing.single-substation-face-traditional", "FIELD-facing wall of the SINGLE SUBSTATION (traditional)",
                  (S5_6_1,), ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 1, (SINGLE_SUB, FIELD_TRAD),
                  term=Blank.NOT_STATED)
SS_FACE_A = thing("thing.single-substation-face-andymark", "FIELD-facing wall of the SINGLE SUBSTATION (AndyMark)",
                  (S5_6_1,), ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 1, (SINGLE_SUB, FIELD_AM),
                  term=Blank.NOT_STATED)
SS_CHUTE = thing("thing.single-substation-chute", "SINGLE SUBSTATION chute assembly", (S5_6_1,),
                 ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, 1, (SINGLE_SUB,), term=Blank.NOT_STATED)
SS_OPENING = thing("thing.single-substation-chute-opening", "FIELD-side opening of the chute", (S5_6_1,),
                   ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 1, (SS_CHUTE,), term=Blank.NOT_STATED)
# The GE-23240 and GE-23290 assemblies both list the Chute Door as a part of their chute.
SS_FLAP = thing("thing.single-substation-flap", "SINGLE SUBSTATION flap",
                (S5_6_1, BLUE_CHUTE_DRAWING, CHUTE_DOOR_DRAWING, RED_CHUTE_DRAWING), ThingKind.MOVING_STRUCTURE,
                Belonging.EACH_ALLIANCE, 1, (SS_CHUTE,), term=Blank.NOT_STATED)
S('st.ge-23240-sheet-1-1', 'GE-23240 sheet 1', '6; GE-23246; Chute Door', "IS", 'thing.single-substation-flap',
  'identify the door on the chute drawing', read_from="IMAGE", rows=['thing.single-substation-flap'])
S('st.ge-23246-sheet-1-1', 'GE-23246 sheet 1', '23.00', "IS", 'thing.single-substation-flap',
  'identify the door on the chute drawing', read_from="IMAGE", rows=['thing.single-substation-flap'])
S('st.ge-23246-sheet-1-2', 'GE-23246 sheet 1', '23.00', "IS", 'thing.single-substation-flap',
  'identify the door on the chute drawing', read_from="IMAGE", rows=['thing.single-substation-flap'])
S('st.ge-23246-sheet-1-3', 'GE-23246 sheet 1', '0.25" Polycarbonate', "IS", 'thing.single-substation-flap',
  'identify the door on the chute drawing', read_from="IMAGE", rows=['thing.single-substation-flap'])
S('st.ge-23290-sheet-1-1', 'GE-23290 sheet 1', '3; GE-23246; Chute Door', "IS", 'thing.single-substation-flap',
  'identify the door on the chute drawing', read_from="IMAGE", rows=['thing.single-substation-flap'])

SS_PANELS = thing("thing.single-substation-wire-panels", "SINGLE SUBSTATION wire panels", (S5_6_1,),
                  ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (SINGLE_SUB,),
                  term=Blank.NOT_STATED)
KEPT.extend((
    dim("dim.single-substation-width", "SINGLE SUBSTATION width", (S5_6_1,) + NOM, SINGLE_SUB, Measure.WIDTH,
        nominal_len(ft(8, Fraction(77, 8)))),
    dim("dim.single-substation-height", "SINGLE SUBSTATION height", (S5_6_1,) + NOM, SINGLE_SUB, Measure.HEIGHT,
        nominal_len(ft(6, Fraction(39, 4)))),
    dim("dim.single-substation-depth", "SINGLE SUBSTATION depth", (S5_6_1,) + NOM, SINGLE_SUB, Measure.DEPTH,
        nominal_len(ft(2, 3))),
    dim("dim.single-substation-face-traditional", "behind the guardrail on a traditional FIELD", (S5_6, S5_6_1) + NOM,
        SS_FACE_T, Measure.HORIZONTAL_DISTANCE, nominal_len(inch(Fraction(25, 8))), GUARDRAIL_TRAD),
    dim("dim.single-substation-face-andymark", "behind the guardrail on an AndyMark field", (S5_6, S5_6_1) + NOM,
        SS_FACE_A, Measure.HORIZONTAL_DISTANCE, nominal_len(inch(Fraction(17, 4))), GUARDRAIL_AM),
    dim("dim.single-substation-opening-bottom", "chute opening off the ground", (S5_6_1,) + NOM, SS_OPENING,
        Measure.BOTTOM_ABOVE, nominal_len(ft(2, Fraction(25, 8))), CARPET),
    dim("dim.single-substation-opening-height", "chute opening height", (S5_6_1,) + NOM, SS_OPENING, Measure.HEIGHT,
        nominal_len(ft(1, 6))),
    dim("dim.single-substation-opening-width", "chute opening width", (S5_6_1,) + NOM, SS_OPENING, Measure.WIDTH,
        nominal_len(ft(1, Fraction(43, 4))))))
fact("st.5.6.1-1", "5.6.1", words(_ss, "A SINGLE SUBSTATION is 8 ft.", "(~69 cm) deep."), "thing.single-substation",
     ["dim.single-substation-width", "dim.single-substation-height", "dim.single-substation-depth"])
fact("st.5.6.1-2", "5.6.1", words(_ss, "The FIELD-facing wall of the SINGLE SUBSTATION sits", "on an AndyMark field."),
     "thing.single-substation", ["thing.single-substation-face-traditional", "thing.single-substation-face-andymark",
                                 "dim.single-substation-face-traditional", "dim.single-substation-face-andymark"],
     object=["thing.guardrail-traditional", "thing.guardrail-andymark"])
fact("st.5.6.1-3", "5.6.1", words(_ss, "Each SINGLE SUBSTATION is comprised of", "through a PORTAL."),
     "thing.single-substation", ["thing.single-substation-chute", "thing.single-substation-wire-panels"])
fact("st.5.6.1-4", "5.6.1", words(_ss, "The FIELD-side opening of the chute is", "(~58 cm) wide."),
     "thing.single-substation-chute", ["thing.single-substation-chute-opening", "dim.single-substation-opening-bottom",
                                       "dim.single-substation-opening-height", "dim.single-substation-opening-width"])
fact("st.5.6.1-5", "5.6.1", words(_ss, "Each SINGLE SUBSTATION includes a flap"), "thing.single-substation",
     ["thing.single-substation-flap", "zone.portal-single"])
DS_GRATE = thing("thing.double-substation-grate", "DOUBLE SUBSTATION grate", (S5_6_2,), ThingKind.FIXED_STRUCTURE,
                 Belonging.EACH_ALLIANCE, 1, (DOUBLE_SUB,), term=Blank.NOT_STATED)
# READING (amended, WP4): "Each DOUBLE SUBSTATION contains a grate with 5 openings" (5.6.2): one grate; the 5 are its
# openings (a COUNT of the grate would say 5 grates): a FEATURE of the grate, 5 per alliance.
DS_GRATE_OPENING = thing("thing.double-substation-grate-opening", "grate opening", (S5_6_2,), ThingKind.FEATURE,
                         Belonging.EACH_ALLIANCE, 5, (DS_GRATE,), term=Blank.NOT_STATED)
DS_PIPE = thing("thing.double-substation-grate-pipe", "grate pipe", (S5_6_2,), ThingKind.FIXED_STRUCTURE,
                Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (DS_GRATE,), term=Blank.NOT_STATED)
DS_RAMP = thing("thing.double-substation-ramp", "DOUBLE SUBSTATION ramp", (S5_6_2,), ThingKind.FIXED_STRUCTURE,
                Belonging.EACH_ALLIANCE, 1, (DOUBLE_SUB,), term=Blank.NOT_STATED)
DS_SLIDE = thing("thing.double-substation-shelf", "DOUBLE SUBSTATION sliding output shelf", (S5_6_2,),
                 ThingKind.MOVING_STRUCTURE, Belonging.EACH_ALLIANCE, 2, (DOUBLE_SUB,), term=Blank.NOT_STATED)
DS_PORTAL_EDGE_T = thing("thing.double-substation-portal-edge-traditional", "edge of the DOUBLE SUBSTATION PORTAL "
                         "(traditional)", (S5_6_2,), ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 1,
                         (DOUBLE_SUB, FIELD_TRAD), term=Blank.NOT_STATED)
DS_PORTAL_EDGE_A = thing("thing.double-substation-portal-edge-andymark", "edge of the DOUBLE SUBSTATION PORTAL "
                         "(AndyMark)", (S5_6_2,), ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 1, (DOUBLE_SUB, FIELD_AM),
                         term=Blank.NOT_STATED)
DS_PORTAL_EDGE = thing("thing.double-substation-portal-edge", "edge of the DOUBLE SUBSTATION PORTAL", (S5_6_2,),
                       ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 1, (DOUBLE_SUB,), term=Blank.NOT_STATED)
KEPT.extend((
    dim("dim.double-substation-height", "DOUBLE SUBSTATION height", (S5_6_2,) + NOM, DOUBLE_SUB, Measure.HEIGHT,
        nominal_len(ft(6, 6))),
    dim("dim.double-substation-width", "DOUBLE SUBSTATION width", (S5_6_2,) + NOM, DOUBLE_SUB, Measure.WIDTH,
        nominal_len(ft(8))),
    dim("dim.double-substation-extends", "extends into the FIELD", (S5_6_2,) + NOM, DOUBLE_SUB, Measure.EXTENSION,
        nominal_len(ft(1, 2)), opp(ALLIANCE_WALL)),
    dim("dim.double-substation-grate-openings", "grate openings", (S5_6_2,) + NOM, DS_GRATE_OPENING, Measure.COUNT,
        band(Count(5), exact=Exactness.EXACT)),
    dim("dim.double-substation-pipe-diameter", "grate pipe outer diameter", (S5_6_2,) + NOM, DS_PIPE,
        Measure.DIAMETER, nominal_len(inch(Fraction(166, 100)))),
    dim("dim.double-substation-pipe-spacing", "distance between grate pipes", (S5_6_2,) + NOM, DS_PIPE,
        Measure.SPACING, nominal_len(ft(1, 3))),
    dim("dim.double-substation-ramp-angle", "ramp slope", (S5_6_2,) + NOM, DS_RAMP, Measure.ANGLE,
        band(Angle(45)), CARPET),
    dim("dim.double-substation-shelf-thickness", "shelf thickness", (S5_6_2,) + NOM, DS_SLIDE, Measure.THICKNESS,
        nominal_len(inch(Fraction(1, 2)))),
    dim("dim.double-substation-shelf-width", "shelf width", (S5_6_2,) + NOM, DS_SLIDE, Measure.WIDTH,
        nominal_len(ft(1, 2))),
    dim("dim.double-substation-shelf-depth", "shelf depth", (S5_6_2,) + NOM, DS_SLIDE, Measure.DEPTH,
        nominal_len(ft(1, 1))),
    dim("dim.double-substation-shelf-top", "shelf top surface above carpet", (S5_6_2,) + NOM, DS_SLIDE,
        Measure.TOP_ABOVE, nominal_len(ft(3, Fraction(11, 8))), CARPET),
    # READING (amended, WP4): "The distance from the edge of the PORTAL to the GRID is 2 ft. 10¼ in. +/- 1 in."
    # (5.6.2): least 2 ft. 9¼ in. (was written 1 ft. 9¼ in., a slip in the feet).
    dim("dim.double-substation-portal-to-grid", "PORTAL edge to the GRID", (S5_6_2,) + NOM, DS_PORTAL_EDGE,
        Measure.HORIZONTAL_DISTANCE, band(ft(2, Fraction(41, 4)), ft(2, Fraction(37, 4)), ft(2, Fraction(45, 4))),
        opp(GRIDS)),
    dim("dim.double-substation-portal-to-guardrail-traditional", "PORTAL edge to the guardrail (traditional FIELD)",
        (S5_6_2,) + NOM, DS_PORTAL_EDGE_T, Measure.HORIZONTAL_DISTANCE, nominal_len(ft(2, Fraction(87, 8))),
        GUARDRAIL_TRAD),
    dim("dim.double-substation-portal-to-guardrail-andymark", "PORTAL edge to the guardrail (AndyMark FIELD)",
        (S5_6_2,) + NOM, DS_PORTAL_EDGE_A, Measure.HORIZONTAL_DISTANCE, nominal_len(ft(2, 10)), GUARDRAIL_AM)))
fact("st.5.6.2-1", "5.6.2", words(_ds1, "A DOUBLE SUBSTATION is a 6 ft. 6 in.", "into the FIELD."),
     "thing.double-substation", ["dim.double-substation-height", "dim.double-substation-width",
                                 "dim.double-substation-extends"])
fact("st.5.6.2-2", "5.6.2", words(_ds1, "Each DOUBLE SUBSTATION contains a grate"), "thing.double-substation",
     ["thing.double-substation-grate", "thing.double-substation-ramp", "thing.double-substation-shelf",
      "zone.portal-double", "dim.double-substation-grate-openings", "thing.double-substation-grate-opening"])
fact("st.5.6.2-3", "5.6.2", words(_ds2, "Grate openings are defined", "(~38 cm)."), "thing.double-substation-grate",
     ["thing.double-substation-grate-pipe", "dim.double-substation-pipe-diameter", "dim.double-substation-pipe-spacing"])
fact("st.5.6.2-4", "5.6.2", words(_ds2, "A polycarbonate ramp spans the width"), "thing.double-substation-ramp",
     ["dim.double-substation-ramp-angle"])
fact("st.5.6.2-5", "5.6.2", _ds3, "zone.portal-double", ["zone.portal-double"])
fact("st.5.6.2-6", "5.6.2", words(_ds4, "Sliding shelves made of ½ in.", "accessible to ROBOTS."),
     "thing.double-substation-shelf", ["dim.double-substation-shelf-thickness"])
S("st.5.6.2-7", "5.6.2", words(_ds4, "Shelves are controlled by HUMAN PLAYERS using handles."), "IS",
  "thing.double-substation-shelf", "controlled", scope="OUT_NOT_A_RULE")
fact("st.5.6.2-8", "5.6.2", words(_ds4, "The shelves are 1 ft. 2 in."), "thing.double-substation-shelf",
     ["dim.double-substation-shelf-width", "dim.double-substation-shelf-depth", "dim.double-substation-shelf-top"])
fact("st.5.6.2-9", "5.6.2", words(_ds5, "Each DOUBLE SUBSTATION is located between", "(~87 cm +/- 25 mm)."),
     "thing.double-substation", ["thing.double-substation-portal-edge", "dim.double-substation-portal-to-grid"],
     object=["thing.grids"])
fact("st.5.6.2-10", "5.6.2", words(_ds5, "The distance from the edge of the PORTAL to the guardrail"),
     "thing.double-substation", ["thing.double-substation-portal-edge-traditional",
                                 "thing.double-substation-portal-edge-andymark",
                                 "dim.double-substation-portal-to-guardrail-traditional",
                                 "dim.double-substation-portal-to-guardrail-andymark"],
     object=["thing.guardrail-traditional", "thing.guardrail-andymark"])

# ---- 5.8 GAME PIECES, 6.1.1 their supply
_cone = para("Each CONE is a yellow")[1]
_cube = para("Each CUBE is made of purple PVC fabric")[1]
CONE = Piece(id="piece.cone", label="CONE", sources=(S5_8, S5_8_1, gloss("CONE")), shape=Shape.CONE,
             firmness=Firmness.FLEXIBLE, belongs=Belonging.SHARED, term="CONE")
CUBE = Piece(id="piece.cube", label="CUBE", sources=(S5_8, S5_8_2, gloss("CUBE")), shape=Shape.CUBE,
             firmness=Firmness.INFLATED, belongs=Belonging.SHARED, term="CUBE")
GAME_PIECE = thing("thing.game-piece", "GAME PIECES", (S5_8, gloss("GAME PIECES")), ThingKind.GROUPING,
                   Belonging.SHARED, Blank.NOT_APPLICABLE, members=(CONE, CUBE), term="GAME PIECES")
fact("st.5.8-1", "5.8", para("There are 2 types of GAME PIECES")[1], "thing.game-piece",
     ["thing.game-piece", "piece.cone", "piece.cube"])
CONE_BASE = thing("thing.cone-base", "CONE square base", (S5_8_1,), ThingKind.FEATURE, Belonging.SHARED, 1, (CONE,),
                  term=Blank.NOT_STATED)
CONE_BODY = thing("thing.cone-body-base", "outer edge of the round CONE body at the base (Figure 5-26)", (S5_8_1,),
                  ThingKind.FEATURE, Belonging.SHARED, 1, (CONE,), term=Blank.NOT_STATED)
CONE_TIP = thing("thing.cone-tip", "CONE tip", (S5_8_1,), ThingKind.FEATURE, Belonging.SHARED, 1, (CONE,),
                 term=Blank.NOT_STATED)
CONE_HOLE = thing("thing.cone-tip-hole", "hole in the CONE tip", (S5_8_1,), ThingKind.FEATURE, Belonging.SHARED, 1,
                  (CONE,), term=Blank.NOT_STATED)
CONE_FEET = thing("thing.cone-feet", "CONE feet", (S5_8_1,), ThingKind.FEATURE, Belonging.SHARED, Blank.NOT_STATED,
                  (CONE,), term=Blank.NOT_STATED)
D("st.5.8.1-1", "5.8.1", words(_cone, "Each CONE is a yellow 1 ft. ¹³⁄₁₆ in.", "rubber marker cone"),
  "dim.cone-height", "CONE height", (S5_8_1, gloss("CONE")), CONE, Measure.HEIGHT,
  nominal_len(ft(1, Fraction(13, 16))), least="12 13/16", most="12 13/16")
D("st.5.8.1-2", "5.8.1", words(_cone, "and weighs 1lb 7oz (~653 g)."), "dim.cone-mass", "CONE weight", (S5_8_1,), CONE,
  Measure.MASS, band(Mass(Fraction(23, 16), "lb")), least="23", most="23", unit="oz")
D("st.5.8.1-3", "5.8.1", words(_cone, "Each CONE has an 8⅜ in. (~21 cm) +/- ⅛in. (~3 mm) square base"),
  "dim.cone-base-width", "CONE square base", (S5_8_1,), CONE_BASE, Measure.WIDTH,
  band(inch(Fraction(67, 8)), inch(Fraction(33, 4)), inch(Fraction(17, 2))), least="8 1/4", most="8 1/2",
  extra=["thing.cone-base"])
D("st.5.8.1-4", "5.8.1", words(_cone, "with ¼ in. (~7 mm) tall feet."), "dim.cone-feet-height", "CONE feet height",
  (S5_8_1,), CONE_FEET, Measure.HEIGHT, nominal_len(inch(Fraction(1, 4))), least="1/4", most="1/4",
  extra=["thing.cone-feet"])
S("st.5.8.1-5", "5.8.1", words(_cone, "The rubber marker cone is made by Flaghouse"), "IS", "piece.cone", "is made by",
  rows=["piece.cone"])
# READ FROM IMAGE (Figure 5-26): body 6 5/8 in., tip 1 3/4 in., tip hole 1 in. diameters.
for _i, (_q, _of, _v, _n) in enumerate((("6⅝ in. (~17 cm)", CONE_BODY, inch(Fraction(53, 8)), "6 5/8"),
                                       ("1¾ in. (~45 mm)", CONE_TIP, inch(Fraction(7, 4)), "1 3/4"),
                                       ("1 in. (~26 mm)", CONE_HOLE, inch(1), "1")), 6):
    D(f"st.5.8.1-{_i}", "5.8.1", _q, f"dim.{_of.id.split('.', 1)[1]}-diameter", f"{_of.label} diameter", (S5_8_1,),
      _of, Measure.DIAMETER, nominal_len(_v), least=_n, most=_n, read_from="IMAGE", extra=[_of.id])
S("st.5.8.2-1", "5.8.2", words(_cube, "Each CUBE is made of purple PVC fabric", "as shown in Figure 5-27."), "IS",
  "piece.cube", "is made of", rows=["piece.cube"])
D("st.5.8.2-2", "5.8.2", words(_cube, "A CUBE is a cube-like shape, inflated to 9 ½ in.", "as measured from face to face."),
  "dim.cube-size", "CUBE face to face", (S5_8_2, gloss("CUBE")), CUBE, Measure.WIDTH,
  band(inch(Fraction(19, 2)), inch(Fraction(37, 4)), inch(Fraction(39, 4))), least="9 1/4", most="9 3/4")
S("st.5.8.2-3", "5.8.2", words(_cube, "A CUBE has rounded corners", "may not be equal dimensions."), "IS", "piece.cube",
  "has", rows=["piece.cube"])
D("st.5.8.2-4", "5.8.2", words(_cube, "A CUBE weighs 2.5 oz (~71 g)."), "dim.cube-mass", "CUBE weight", (S5_8_2,), CUBE,
  Measure.MASS, band(Mass(Fraction(5, 32), "lb")), least="2.5", most="2.5", unit="oz")
S("st.5.8.2-5", "5.8.2", words(_cube, "The inflatable cube is a modified version"), "IS", "piece.cube", "is",
  scope="OUT_NOT_A_RULE")
S("st.5.8.2-6", "5.8.2", para("Note that Flaghouse part number 17810 is not identical")[1], "IS", "piece.cube", "is not",
  scope="OUT_NOT_A_RULE")
# READING (amended, C1): "GAME PIECES that begin the MATCH in the SUBSTATION AREA are stored in containers ... located
# along the back edge each SUBSTATION AREA" (5.8.3, l.1041, p. 37): part of the SUBSTATION AREA, where the manual puts
# them; no ARENA item names them (the ARENA's members are only its definition's items).
HOLDER = thing("thing.game-piece-holder", "GAME PIECE holder (container)", (S5_8_3,), ThingKind.FIXED_STRUCTURE,
               Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (SUBSTATION_AREA,), term=Blank.NOT_STATED)
fact("st.5.8.3-1", "5.8.3", para("GAME PIECES that begin the MATCH in the SUBSTATION AREA")[1],
     "thing.game-piece-holder", ["thing.game-piece-holder"], object=["zone.substation-area"])

CONE_TOTAL = Supply(id="supply.cones", label="CONES", sources=(S6_1_1,), piece=CONE, at=FIELD, whose=Belonging.SHARED,
                    least=Count(54), most=Count(54), chosen=Choice.FIXED, share_of=())
CUBE_TOTAL = Supply(id="supply.cubes", label="CUBES", sources=(S6_1_1,), piece=CUBE, at=FIELD, whose=Belonging.SHARED,
                    least=Count(44), most=Count(44), chosen=Choice.FIXED, share_of=())
# READING (amended, WP4): "54 CONES and 44 CUBES, divided evenly between the 2 ALLIANCES, are staged as follows"
# (6.1.1): each alliance's share is 27 CONES and 22 CUBES; the preload, STAGING MARK and SUBSTATION AREA supplies
# (A-C) are drawn from that alliance's share, not from the shared totals.
ALLIANCE_CONES = Supply(id="supply.alliance-cones", label="each ALLIANCE's half of the CONES", sources=(S6_1_1,),
                        piece=CONE, at=FIELD, whose=Belonging.EACH_ALLIANCE, least=Count(27), most=Count(27),
                        chosen=Choice.FIXED, share_of=(CONE_TOTAL,))
ALLIANCE_CUBES = Supply(id="supply.alliance-cubes", label="each ALLIANCE's half of the CUBES", sources=(S6_1_1,),
                        piece=CUBE, at=FIELD, whose=Belonging.EACH_ALLIANCE, least=Count(22), most=Count(22),
                        chosen=Choice.FIXED, share_of=(CUBE_TOTAL,))
ROBOT = thing("thing.robot", "ROBOT", (S9, gloss("ROBOT")), ThingKind.ROBOT, Belonging.EACH_ALLIANCE, 3, term="ROBOT")
PRELOAD = Supply(id="supply.preload", label="preload 1 CONE or 1 CUBE in each ROBOT", sources=(S6_1_1,),
                 piece=GAME_PIECE, at=own(ROBOT), whose=Belonging.EACH_ROBOT, least=Count(0), most=Count(1),
                 chosen=Choice.TEAMS_CHOOSE, share_of=(ALLIANCE_CONES, ALLIANCE_CUBES))
STAGED = Supply(id="supply.staging-marks", label="4 GAME PIECES of their choice on the STAGING MARKS", sources=(S6_1_1,),
                piece=GAME_PIECE, at=own(STAGING_MARK), whose=Belonging.EACH_ALLIANCE, least=Count(4), most=Count(4),
                chosen=Choice.FIXED, share_of=(ALLIANCE_CONES, ALLIANCE_CUBES))
STAGED_CUBES = Supply(id="supply.staging-default-cubes", label="no team decision: CUBES on the 2 outer marks",
                      sources=(S6_1_1,), piece=CUBE, at=own(MARK_OUTER), whose=Belonging.EACH_ALLIANCE, least=Count(2),
                      most=Count(2), chosen=Choice.DEFAULT, share_of=(ALLIANCE_CUBES,))
STAGED_CONES = Supply(id="supply.staging-default-cones", label="no team decision: CONES on the 2 inner marks",
                      sources=(S6_1_1,), piece=CONE, at=own(MARK_INNER), whose=Belonging.EACH_ALLIANCE, least=Count(2),
                      most=Count(2), chosen=Choice.DEFAULT, share_of=(ALLIANCE_CONES,))
SA_CONES = Supply(id="supply.substation-area-cones", label="remaining CONES in the SUBSTATION AREA", sources=(S6_1_1,),
                  piece=CONE, at=own(SUBSTATION_AREA), whose=Belonging.EACH_ALLIANCE, least=Count(20), most=Count(27),
                  chosen=Choice.TEAMS_CHOOSE, share_of=(ALLIANCE_CONES,))
SA_CUBES = Supply(id="supply.substation-area-cubes", label="remaining CUBES in the SUBSTATION AREA", sources=(S6_1_1,),
                  piece=CUBE, at=own(SUBSTATION_AREA), whose=Belonging.EACH_ALLIANCE, least=Count(15), most=Count(22),
                  chosen=Choice.TEAMS_CHOOSE, share_of=(ALLIANCE_CUBES,))
_611 = para("54 CONES and 44 CUBES")[1]
S("st.6.1.1-1", "6.1.1", words(_611, "54 CONES and 44 CUBES", "divided evenly between the 2 ALLIANCES"), "IS",
  "supply.cones", "staged", measure="COUNT", number=num("54", "54", "items"),
  rows=["supply.cones", "supply.cubes", "supply.alliance-cones", "supply.alliance-cubes"])
S("st.6.1.1-a-1", "6.1.1", para("each ALLIANCE may preload 1 CONE or 1 CUBE")[1], "MAY", "thing.robot", "preload",
  item="A", measure="COUNT", number=num(None, "1", "items"), rows=["supply.preload"],
  object=["ach.piece-fully-and-solely-supported-by-robot"])
S("st.6.1.1-b-1", "6.1.1", para("each ALLIANCE may stage 4 GAME PIECES")[1], "MAY", "thing.staging-mark", "stage",
  item="B", measure="COUNT", number=num("4", "4", "items"), rows=["supply.staging-marks"])
S("st.6.1.1-b-2", "6.1.1", para("If no team decision, CUBES will be placed")[1], "IS", "thing.staging-mark", "placed",
  item="B", measure="COUNT", number=num("2", "2", "items"),
  rows=["supply.staging-default-cubes", "supply.staging-default-cones", "thing.staging-mark-outer",
        "thing.staging-mark-inner"])
S("st.6.1.1-c-1", "6.1.1", para("depending on decisions made in A and B")[1], "IS", "zone.substation-area", "staged",
  item="C", measure="COUNT", number=num("20", "27", "items"),
  rows=["supply.substation-area-cones", "supply.substation-area-cubes"])

# ---- 5.9 vision targets, 5.10 FMS
_rt1 = para("Reflective tape vision targets are made of")[1]
_rt2 = para("A 4 in. (~10 cm) tall portion of each CONE NODE")[1]
_at1 = para("AprilTags are 8 in. (~20 cm) square targets")[1]
_at2 = para("All markers are from the 16h5 tag family")[1]
_at3 = para("GRID AprilTags are centered on the width")[1]
REFLECTIVE = thing("thing.reflective-tape", "reflective tape vision target", (S5_9, S5_9_1), ThingKind.SENSING_TARGET,
                   Belonging.EACH_ALLIANCE, Blank.NOT_STATED, (CONE_NODE_MID, CONE_NODE_TOP), term=Blank.NOT_STATED)
REFLECTIVE_MID = thing("thing.reflective-tape-middle", "reflective tape on a middle ROW CONE NODE", (S5_9_1,),
                       ThingKind.SENSING_TARGET, Belonging.EACH_ALLIANCE, 6, (CONE_NODE_MID, REFLECTIVE),
                       term=Blank.NOT_STATED)
REFLECTIVE_TOP = thing("thing.reflective-tape-top", "reflective tape on a top ROW CONE NODE", (S5_9_1,),
                       ThingKind.SENSING_TARGET, Belonging.EACH_ALLIANCE, 6, (CONE_NODE_TOP, REFLECTIVE),
                       term=Blank.NOT_STATED)
# READING (amended, B1): terms NOT_STATED (B0's reverted). "AprilTags" is a mixed-case product name: the heading
# "5.9.2 AprilTags" (l.1083, p. 40) is a caption and the glossary (12) has no entry for it. "GRID AprilTags are
# centered on the width of the front face of the middle ROW CUBE NODES" (l.1105, p. 41) qualifies it with GRID; no
# line defines it. The DOUBLE SUBSTATION's are only "Markers on the DOUBLE SUBSTATIONS": NOT_STATED.
APRILTAG = thing("thing.apriltag", "AprilTag", (S5_9, S5_9_2), ThingKind.SENSING_TARGET, Belonging.EACH_ALLIANCE, 4,
                 term=Blank.NOT_STATED)
# READING (amended, B4): a GRID AprilTag is part of the middle ROW CUBE NODE whose front face it is centered on, and of
# the GRID (outer or CO-OP) that holds that NODE: "GRID AprilTags are centered on the width of the front face of the
# middle ROW CUBE NODES" (5.9.2, l.1105, p. 41); "Each GRID contains ... 2 CUBE NODES" (5.5, l.763-767, p. 26). It is
# also one of the AprilTags. (Blind row verdict 2023-R07.)
APRILTAG_GRID = thing("thing.apriltag-grid", "GRID AprilTag", (S5_9_2,), ThingKind.SENSING_TARGET,
                      Belonging.EACH_ALLIANCE, 3, (APRILTAG, CUBE_NODE_MID, GRID_OUTER, GRID_COOP),
                      term=Blank.NOT_STATED)
APRILTAG_DS = thing("thing.apriltag-double-substation", "DOUBLE SUBSTATION AprilTag", (S5_9_2,),
                    ThingKind.SENSING_TARGET, Belonging.EACH_ALLIANCE, 1, (APRILTAG, DOUBLE_SUB), term=Blank.NOT_STATED)
# READING (amended, WP4): part_of none: "AprilTags are mounted to and centered on a 10½ in. (~27 cm) square piece of
# polycarbonate" (5.9.2): the panel carries the tag; it is not a part of the tag.
APRILTAG_PANEL = thing("thing.apriltag-panel", "AprilTag polycarbonate panel", (S5_9_2,), ThingKind.FIXED_STRUCTURE,
                       Belonging.EACH_ALLIANCE, 4, (), term=Blank.NOT_STATED)
APRILTAG_SQUARE = thing("thing.apriltag-black-square", "central black square region of the AprilTag", (S5_9_2,),
                        ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 4, (APRILTAG,), term=Blank.NOT_STATED)
VISION = thing("thing.vision-target", "vision targets", (S5_9,), ThingKind.GROUPING, Belonging.EACH_ALLIANCE,
               Blank.NOT_APPLICABLE, members=(REFLECTIVE, APRILTAG), term=Blank.NOT_STATED)
fact("st.5.9-1", "5.9", para("Vision targets are located on each GRID")[1], "thing.vision-target",
     ["thing.vision-target", "thing.reflective-tape", "thing.apriltag"])
fact("st.5.9.1-1", "5.9.1", _rt1, "thing.reflective-tape", ["dim.reflective-tape-strip-width"])
# READING (amended, B2): THICKNESS, the manual's own word: "Reflective tape vision targets are made of 2 in. (~5 cm)
# thick strips" (5.9.1, l.1071, p. 39); `explain Measure.THICKNESS` "how thick a sheet, plate or tape is", WIDTH
# "what the source calls wide". The id keeps its first name (ids are never reused).
KEPT.append(dim("dim.reflective-tape-strip-width", "reflective tape strip (2 in. thick)", (S5_9_1,) + NOM, REFLECTIVE,
                Measure.THICKNESS, nominal_len(inch(2))))
# READING (amended, WP4): "The tape is ³⁄₁₆ in. (~5 mm) from the top of Top ROW CONE NODES and 8 in. (~20 cm) from the
# top of Middle ROW CONE NODES." (5.9.1): measured from the top of the CONE NODE (the tape is wrapped on the CONE
# NODE, 0 from it): the top of each is a FEATURE of that CONE NODE, the reference of the distance.
CONE_NODE_TOP_TOP = thing("thing.cone-node-top-top-end", "top of a top ROW CONE NODE", (S5_9_1,), ThingKind.FEATURE,
                          Belonging.EACH_ALLIANCE, 6, (CONE_NODE_TOP,), term=Blank.NOT_STATED)
CONE_NODE_MID_TOP = thing("thing.cone-node-middle-top-end", "top of a middle ROW CONE NODE", (S5_9_1,),
                          ThingKind.FEATURE, Belonging.EACH_ALLIANCE, 6, (CONE_NODE_MID,), term=Blank.NOT_STATED)
KEPT.extend((
    dim("dim.reflective-tape-height", "reflective tape portion height", (S5_9_1,) + NOM, REFLECTIVE, Measure.HEIGHT,
        nominal_len(inch(4))),
    dim("dim.reflective-tape-top-from-top", "tape from the top of a top ROW CONE NODE", (S5_9_1,) + NOM, REFLECTIVE_TOP,
        Measure.DISTANCE, nominal_len(inch(Fraction(3, 16))), own(CONE_NODE_TOP_TOP)),
    dim("dim.reflective-tape-middle-from-top", "tape from the top of a middle ROW CONE NODE", (S5_9_1,) + NOM,
        REFLECTIVE_MID, Measure.DISTANCE, nominal_len(inch(8)), own(CONE_NODE_MID_TOP)),
    dim("dim.reflective-tape-top-bottom", "bottom of the top ROW target above carpet", (S5_9_1,) + NOM, REFLECTIVE_TOP,
        Measure.BOTTOM_ABOVE, nominal_len(ft(3, Fraction(47, 8))), CARPET),
    dim("dim.reflective-tape-middle-bottom", "bottom of the middle ROW target above carpet", (S5_9_1,) + NOM,
        REFLECTIVE_MID, Measure.BOTTOM_ABOVE, nominal_len(ft(1, Fraction(81, 8))), CARPET)))
fact("st.5.9.1-2", "5.9.1", words(_rt2, "A 4 in. (~10 cm) tall portion", "as shown in Figure 5-30."),
     "thing.reflective-tape", ["thing.reflective-tape-middle", "thing.reflective-tape-top", "dim.reflective-tape-height",
                               "dim.reflective-tape-top-from-top", "dim.reflective-tape-middle-from-top",
                               "dim.reflective-tape-top-bottom", "dim.reflective-tape-middle-bottom",
                               "thing.cone-node-top-top-end", "thing.cone-node-middle-top-end"])
S("st.5.9.1-3", "5.9.1", words(_rt2, "Note that the reflective tape is likely hidden"), "IS", "thing.reflective-tape",
  "hidden", scope="OUT_NOT_A_RULE")
KEPT.extend((
    dim("dim.apriltag-size", "AprilTag square", (S5_9_2,) + NOM, APRILTAG, Measure.WIDTH, nominal_len(inch(8))),
    dim("dim.apriltag-panel-size", "AprilTag panel square", (S5_9_2,) + NOM, APRILTAG_PANEL, Measure.WIDTH,
        nominal_len(inch(Fraction(21, 2)))),
    dim("dim.apriltag-square-above-panel-bottom", "black square bottom above panel bottom", (S5_9_2,) + NOM,
        APRILTAG_SQUARE, Measure.BOTTOM_ABOVE, nominal_len(inch(Fraction(9, 4))), own(APRILTAG_PANEL)),
    dim("dim.apriltag-above-panel-bottom", "tag bottom above panel bottom", (S5_9_2,) + NOM, APRILTAG,
        Measure.BOTTOM_ABOVE, nominal_len(inch(Fraction(5, 4))), own(APRILTAG_PANEL)),
    dim("dim.apriltag-grid-bottom", "GRID AprilTag bottom above carpet", (S5_9_2,) + NOM, APRILTAG_GRID,
        Measure.BOTTOM_ABOVE, nominal_len(ft(1, Fraction(9, 4))), CARPET),
    dim("dim.apriltag-double-substation-bottom", "DOUBLE SUBSTATION AprilTag bottom above carpet", (S5_9_2,) + NOM,
        APRILTAG_DS, Measure.BOTTOM_ABOVE, nominal_len(ft(1, Fraction(91, 8))), CARPET)))
fact("st.5.9.2-1", "5.9.2", words(_at1, "AprilTags are 8 in. (~20 cm) square targets", "as shown in Figure 5-31."),
     "thing.apriltag", ["thing.apriltag-grid", "thing.apriltag-double-substation", "dim.apriltag-size"],
     measure="COUNT", number=num("8", "8", "items"))
fact("st.5.9.2-2", "5.9.2", words(_at2, "All markers are from the 16h5 tag family", "as shown in Figure 5-32."),
     "thing.apriltag", ["thing.apriltag-panel", "thing.apriltag-black-square", "dim.apriltag-panel-size",
                        "dim.apriltag-square-above-panel-bottom", "dim.apriltag-above-panel-bottom"])
S("st.5.9.2-3", "5.9.2", words(_at2, "Each marker has an identifying text label."), "IS", "thing.apriltag", "labelled",
  scope="OUT_NOT_A_RULE")
S("st.5.9.2-4", "5.9.2", para("AprilTags are likely to experience wear")[1], "IS", "thing.apriltag", "repaired",
  scope="OUT_NOT_A_RULE")
fact("st.5.9.2-5", "5.9.2", _at3, "thing.apriltag", ["dim.apriltag-grid-bottom", "dim.apriltag-double-substation-bottom"],
     object=["thing.cube-node-middle"])
# Figure 5-31 identifies the tags. FE-2023 rev A sheet 4 states their centres in a different field frame.
# Its blue diamond plate and scoring-side rail are X = 0 and Y = 0. Of the two pairs of mirrored X
# values, ID 4 and 5 have the common midpoint 325.605 in. The side rail is 157.828 in from the
# lengthwise carpet seam. For field X and Y, subtract table X and Y from these offsets. Heading adds 180°.
TAG_TABLE = {
    1: ("610.77", "42.19", "18.22", 180),
    2: ("610.77", "108.19", "18.22", 180),
    3: ("610.77", "174.19", "18.22", 180),
    4: ("636.96", "265.74", "27.38", 180),
    5: ("14.25", "265.74", "27.38", 0),
    6: ("40.45", "174.19", "18.22", 0),
    7: ("40.45", "108.19", "18.22", 0),
    8: ("40.45", "42.19", "18.22", 0),
}

for _al, _ids in ((Alliance.BLUE, ((APRILTAG_GRID, 6), (APRILTAG_GRID, 7), (APRILTAG_GRID, 8), (APRILTAG_DS, 4))),
                  (Alliance.RED, ((APRILTAG_GRID, 3), (APRILTAG_GRID, 2), (APRILTAG_GRID, 1), (APRILTAG_DS, 5)))):
    for _of, _id in _ids:
        _x, _y, _z, _heading = TAG_TABLE[_id]
        KEPT.append(Location(id=f"loc.apriltag-{_id}", label=f"AprilTag ID {_id}", sources=(S5_9_2, FE_4), of=_of,
                             alliance=_al, copy=_id, x=inch(Fraction("325.605") - Fraction(_x)),
                             y=inch(Fraction("157.828") - Fraction(_y)), z=inch(Fraction(_z)),
                             heading=Angle((_heading + 180) % 360, "deg")))
S("st.5.9.2-6", "5.9.2", "Tag ID 6 Tag ID 7 Tag ID 8 Tag ID 5 Tag ID 3 Tag ID 2 Tag ID 1 Tag ID 4", "IS",
  "thing.apriltag", "carries ID", read_from="IMAGE", rows=[f"loc.apriltag-{i}" for i in range(1, 9)])
for _id, (_x, _y, _z, _heading) in TAG_TABLE.items():
    S(f"st.fe-2023-sheet-4-{_id}", "FE-2023 sheet 4", f"{_id} {_x} in. {_y} in. {_z} in. {_heading}°", "IS",
      "thing.apriltag", "is located", read_from="IMAGE", rows=[f"loc.apriltag-{_id}"])
S("st.fe-2023-sheet-3-1", "FE-2023 sheet 3", '2" Red; 2" Blue', "IS", "zone.community",
  "tape bounds the zone", read_from="IMAGE", rows=["zone.community", "zone.loading-zone"])
S("st.fe-2023-sheet-5-1", "FE-2023 sheet 5", "95.25; 85.13; 224.00", "IS", "zone.substation-area",
  "locates its markings", read_from="IMAGE", rows=["zone.substation-area"])
# READING (amended, C1): 5 "the FIELD, GAME PIECES, and all equipment needed for FIELD control, ROBOT control, and
# scorekeeping" (l.583, p. 17): the equipment is the ARENA's third item, one Thing the manual does not name; the FMS
# ("all electronics that make up the FIELD control system") and the ARENA Ethernet network are parts of it.
ARENA_EQUIPMENT = thing("thing.arena-equipment", "all equipment needed for FIELD control, ROBOT control, and scorekeeping",
                        (S5, gloss("ARENA")), ThingKind.FIXED_STRUCTURE, Belonging.SHARED, Blank.NOT_STATED,
                        term=Blank.NOT_STATED)
FMS = thing("thing.fms", "FIELD Management System (FMS)", (S5_10, gloss("FMS")), ThingKind.FIXED_STRUCTURE,
            Belonging.SHARED, 1, (ARENA_EQUIPMENT,), term="FMS")
FMS_SENSORS = thing("thing.fms-sensors", "FMS sensors (automated scoring hardware)", (S5_10,),
                    ThingKind.FIXED_STRUCTURE, Belonging.SHARED, Blank.NOT_STATED, (FMS,), term=Blank.NOT_STATED)
_fms = para("The FIELD Management System (FMS) is all electronics")[1]
fact("st.5.10-1", "5.10", _fms, "thing.fms", ["thing.fms", "thing.fms-sensors"])
# READING (amended, C1): the owner's ruling of 2026-12-02. Term "ARENA", the glossary's: this row is the ARENA 5
# defines, "The ARENA includes all elements of the game infrastructure that are required to play CHARGED UP presented
# by Haas: the FIELD, GAME PIECES, and all equipment needed for FIELD control, ROBOT control, and scorekeeping."
# (l.583, p. 17; glossary l.4551, p. 137): its members are exactly those three items; every other ARENA element (the
# ALLIANCE WALL, the SUBSTATIONS, the FMS) is part of one of them. Ordered by 5 (ordered_by): that line lists the
# members themselves, one after another, so a reader of the manual alone can number them.
ARENA = thing("thing.arena", "ARENA", (S5, gloss("ARENA")), ThingKind.GROUPING, Belonging.SHARED,
              Blank.NOT_APPLICABLE, members=(FIELD, GAME_PIECE, ARENA_EQUIPMENT), term="ARENA", ordered_by=(S5,))
fact("st.5-1", "5", para("The ARENA includes all elements")[1], "thing.arena", ["thing.arena", "thing.arena-equipment"],
     object=["thing.field", "thing.game-piece", "thing.fms"])
# st.5-2 ("dimensions included in the manual are nominal") names every Dimension citing 5: written at the end.
_S5_NOMINAL = words(para("Illustrations included in this section")[1], "Illustrations included in this section",
                    "dimensions included in the manual are nominal.")
S("st.5-3", "5", words(para("Illustrations included in this section")[1], "Please refer to the official drawings"),
  "IS", "", "refer", scope="OUT_NOT_A_RULE")
S("st.5-4", "5", para("The ARENA is modular and assembled")[1], "IS", "", "variations", scope="OUT_NOT_A_RULE")

# ---- people (6.6, Table 6-5)
COACH = thing("thing.coach", "COACH", (T6_5, gloss("COACH")), ThingKind.PERSON, Belonging.EACH_TEAM, Blank.NOT_STATED)
TECHNICIAN = thing("thing.technician", "TECHNICIAN", (T6_5, gloss("TECHNICIAN")), ThingKind.PERSON, Belonging.EACH_TEAM,
                   Blank.NOT_STATED)
DRIVER = thing("thing.driver", "DRIVER", (T6_5, gloss("DRIVER")), ThingKind.PERSON, Belonging.EACH_TEAM,
               Blank.NOT_STATED)
HUMAN_PLAYER = thing("thing.human-player", "HUMAN PLAYER", (T6_5, gloss("HUMAN PLAYER")), ThingKind.PERSON,
                     Belonging.EACH_TEAM, Blank.NOT_STATED, term="HUMAN PLAYER")
DRIVERS_AND_HP = thing("thing.drivers-and-human-players", "DRIVERS and HUMAN PLAYERS", (T6_5,), ThingKind.GROUPING,
                       Belonging.EACH_TEAM, Blank.NOT_APPLICABLE, members=(DRIVER, HUMAN_PLAYER))
DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", (S6_6, gloss("DRIVE TEAM")), ThingKind.GROUPING,
                   Belonging.EACH_TEAM, Blank.NOT_APPLICABLE, members=(COACH, TECHNICIAN, DRIVER, HUMAN_PLAYER))
OTHER_MEMBER = thing("thing.team-member", "team member", (SRC["H109"],), ThingKind.PERSON,
                     Belonging.EACH_TEAM, Blank.NOT_STATED)
TEAM_MEMBERS = thing("thing.team-members", "team members", (SRC["H109"],), ThingKind.GROUPING, Belonging.EACH_TEAM,
                     Blank.NOT_APPLICABLE, members=(COACH, TECHNICIAN, DRIVER, HUMAN_PLAYER, OTHER_MEMBER))
_s66 = para("A DRIVE TEAM is a set of up to 5 people")[1]


def role_limit(ident, label, subject, most, sources) -> Limit:
    return Limit(id=ident, label=label, sources=tuple(sources), subject=subject, measure=Measure.COUNT,
                 basis=Basis.MEASURED, per=(Per.EACH_TEAM,), least=Unbounded.UNBOUNDED, most=Count(most),
                 edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE, excludes=(),
                 when=(Stage.WHOLE_MATCH,), conditions=(), judged_by=Judge.OFFICIALS, allowance=(), consequences=())


ROLE_LIMITS = (role_limit("limit.drive-team-size", "DRIVE TEAM: up to 5 people", DRIVE_TEAM, 5, (S6_6,)),
               role_limit("limit.coach-count", "1 COACH per DRIVE TEAM", COACH, 1, (T6_5,)),
               role_limit("limit.technician-count", "1 TECHNICIAN per DRIVE TEAM", TECHNICIAN, 1, (T6_5,)),
               role_limit("limit.drivers-and-hp-count", "3 DRIVERS and HUMAN PLAYERS per DRIVE TEAM", DRIVERS_AND_HP,
                          3, (T6_5,)))
S("st.6.6-1", "6.6", words(_s66, "A DRIVE TEAM is a set of up to 5 people", "for a specific MATCH."), "MUST",
  "thing.drive-team", "is a set of", measure="COUNT", number=num(None, "5", "items"), when=["WHOLE_MATCH"],
  rows=["thing.drive-team", "limit.drive-team-size"])
S("st.6.6-2", "6.6", words(_s66, "There are 4 specific roles on a DRIVE TEAM", "with CHARGED UP."), "IS",
  "thing.drive-team", "roles", rows=["thing.drive-team"], object=["thing.coach", "thing.technician", "thing.driver",
                                                                  "thing.human-player"])
S("st.6.6-3", "6.6", words(_s66, "Only 1 of the 5 DRIVE TEAM members is permitted to be a non-STUDENT."), "IS",
  "thing.drive-team", "who may fill a role", scope="OUT_EVENT")
S("st.6.6-4", "6.6", para("The intent of the definition of DRIVE TEAM")[1], "IS", "", "intent", scope="OUT_NOT_A_RULE")
S("st.6.6-5", "6.6", para("The definition isn’t stricter for 2 main reasons")[1], "IS", "", "intent",
  scope="OUT_NOT_A_RULE")
S("st.6.6-6", "6.6", para("A STUDENT is a person who has not completed")[1], "IS", "", "who may fill a role",
  scope="OUT_EVENT")
S("st.6.6-7", "6.6", para("The TECHNICIAN provides teams with a technical resource")[1], "IS", "thing.technician",
  "provides", scope="OUT_NOT_A_RULE")
for _i, (_role, _lim, _n) in enumerate(((COACH, "limit.coach-count", "1"), (TECHNICIAN, "limit.technician-count", "1"),
                                        (DRIVER, "limit.drivers-and-hp-count", "3"), (HUMAN_PLAYER, None, None)), 1):
    _row = TABLES["Table 6-5"]["rows"][_i]
    _desc = " ".join(c["text"] for c in _row["cells"][:3] if c["text"])
    S(f"st.table-6-5-{_i}", "Table 6-5", _desc, "MUST" if _n else "IS", _role.id, "max per DRIVE TEAM",
      measure="COUNT" if _n else "", number=num(None, _n, "items") if _n else None,
      when=["WHOLE_MATCH"] if _n else [],
      rows=[_role.id] + ([_lim, "thing.drivers-and-human-players"] if _lim else []))
    if len(_row["cells"]) > 3:
        S(f"st.table-6-5-{_i}-criteria", "Table 6-5", _row["cells"][3]["text"], "IS", _role.id, "criteria",
          scope="OUT_EVENT")

# ---- the ROBOT and its basic parts (section 9; R101, R402; G-rules name them)
_s9a = para("The rules listed below explicitly address legal parts")[1]
_s9b = para("ROBOTS are made up of COMPONENTS and MECHANISMS")[1]
# READING (amended): roles: BUMPERS (term: the glossary prints BUMPER), PERIMETER (the FRAME PERIMETER), and
# OPERATOR_CONSOLE below.
BUMPERS = thing("thing.bumpers", "BUMPERS", (S9, gloss("BUMPER")), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, 1,
                (ROBOT,), term="BUMPER", roles=(PartRole.BUMPERS,))
FRAME_PERIMETER = thing("thing.frame-perimeter", "FRAME PERIMETER", (SRC["R101"], gloss("FRAME PERIMETER")),
                        ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, 1, (ROBOT,),
                        term="FRAME PERIMETER", roles=(PartRole.PERIMETER,))
ROBOT_LESS_BUMPERS = thing("thing.robot-less-bumpers", "ROBOT (excluding BUMPERS)", (SRC["R101"],),
                           ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, 1, (ROBOT,), leaves_out=(BUMPERS,),
                           term=Blank.NOT_STATED)
BUMPER_ZONE = zone("zone.bumper-zone", "BUMPER ZONE", (SRC["R402"], gloss("BUMPER ZONE")), Belonging.EACH_ROBOT, 1,
                   inch(Fraction(15, 2)), Blank.NOT_APPLICABLE, (ROBOT,), term="BUMPER ZONE")
COMPONENT = thing("thing.component", "COMPONENT", (S9, gloss("COMPONENT")), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT,
                  Blank.NOT_APPLICABLE, (ROBOT,))
MECHANISM = thing("thing.mechanism", "MECHANISM", (S9, gloss("MECHANISM")), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT,
                  Blank.NOT_APPLICABLE, (ROBOT,))
fact("st.9-1", "9", words(_s9a, "A ROBOT is an electromechanical assembly", "movement about the FIELD."), "thing.robot",
     ["thing.robot"])
fact("st.9-2", "9", words(_s9a, "A BUMPER is a protective assembly"), "thing.bumpers", ["thing.bumpers"])
S("st.9-3", "9", words(_s9a, "The rules listed below explicitly address", "on a CHARGED UP ROBOT."), "IS", "", "address",
  scope="OUT_NOT_A_RULE")
fact("st.9-4", "9", words(_s9b, "ROBOTS are made up of COMPONENTS and MECHANISMS.", "altering its fundamental function."),
     "thing.component", ["thing.component"])
fact("st.9-5", "9", words(_s9b, "A MECHANISM is an assembly of COMPONENTS"), "thing.mechanism", ["thing.mechanism"])
OPERATOR_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", (SRC["R902"], gloss("OPERATOR CONSOLE")),
                         ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, 1,
                         term="OPERATOR CONSOLE", roles=(PartRole.OPERATOR_CONSOLE,))
# Places parts are picked out by (G204, G205, G109): what lies outside the FRAME PERIMETER less the BUMPERS; the
# vertical projection of a ROBOT's FRAME PERIMETER; the opening of its BUMPERS and the space above that opening.
BEYOND_FP = thing("thing.beyond-frame-perimeter", "parts outside the FRAME PERIMETER (except BUMPERS)",
                  (SRC["G204"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (ROBOT,),
                  leaves_out=(BUMPERS,), term=Blank.NOT_STATED)
INSIDE_FP = thing("thing.inside-frame-perimeter", "BUMPERS and COMPONENTS inside the FRAME PERIMETER", (SRC["G205"],),
                  ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, 1, (ROBOT,), leaves_out=(BEYOND_FP,),
                  term=Blank.NOT_STATED)
FP_PROJECTION = zone("zone.frame-perimeter-projection", "vertical projection of the FRAME PERIMETER", (SRC["G204"],),
                     Belonging.EACH_ROBOT, 1, Unbounded.UNBOUNDED, Blank.NOT_APPLICABLE, (ROBOT,),
                     term=Blank.NOT_STATED)
BUMPER_OPENING = zone("zone.bumper-opening", "opening of its BUMPERS", (SRC["G204"],), Belonging.EACH_ROBOT,
                      Blank.NOT_STATED, Blank.NOT_STATED, Blank.NOT_APPLICABLE, (ROBOT,), term=Blank.NOT_STATED)
ABOVE_OPENING = zone("zone.above-bumper-opening", "space above the BUMPER opening", (SRC["G204"],), Belonging.EACH_ROBOT,
                     Blank.NOT_STATED, Unbounded.UNBOUNDED, Blank.NOT_APPLICABLE, (ROBOT,), term=Blank.NOT_STATED)
KEPT.append(dim("dim.beyond-frame-perimeter", "outside the FRAME PERIMETER", (SRC["G204"],), BEYOND_FP,
                Measure.EXTENSION, band(least=Length(0)), own(FRAME_PERIMETER)))


def background(stid, key, *starts, scope="OUT_NOT_A_RULE", n=60) -> None:
    """One statement for background paragraphs of a cited section: a piece of each, cut with '...'."""
    pieces = []
    for s_ in starts:
        w = para(s_)[1]
        w = w[w.index(s_):]
        pieces.append(w[:n].rsplit(" ", 1)[0] if len(w) > n else w)
    S(stid, key, " ... ".join(pieces), "IS", "", "background", scope=scope)


background("st.5.4.1-2", "5.4.1", "Light State Criteria Off Outside of a MATCH")
background("st.5.7.1-10", "5.7.1", "There may be a ramp available at events", "This ramp is available at many",
           "Each DRIVER STATION contains the following elements", "1 team sign: displays the team number",
           "1 team LED stack: indicates", "The stack includes 2 identical", "o ROBOT status LEDs",
           "Solid: indicates that the ROBOT is connected", "Blinking: indicates that either the FMS",
           "Off: indicates that the ROBOT is linked", "o E-stop LED", "Solid: the ROBOT is DISABLED due to",
           "Off: the ROBOT is not DISABLED by the FIELD.", "1 string of LED nodes described",
           "1 timer (in DRIVER STATION 2 only)", "FMS hardware and wiring")
background("st.5.9-2", "5.9", "reflective tape, and", "Samples of the reflective tape material")
background("st.5.9.2-7", "5.9.2", "For further marker locating information")
background("st.5.10-2", "5.10", "When a DRIVE TEAM connects the Ethernet cable", "Note that ROBOT code cannot be deployed",
           "The FMS alerts participants to milestones")
background("st.6.5-5", "6.5", "FIRST Robotics Competition uses 3 words", "See Section 11.2.2 YELLOW and RED CARDS")
background("st.6.6-8", "6.6", "location of the ROBOT radio", "location of the roboRIO and understanding",
           "username and password for the OPERATOR CONSOLE", "restarting the Driver Station and Dashboard",
           "changing the bandwidth utilization", "changing a battery, or", "charging pneumatics.",
           "While the TECHNICIAN may be the primary")
background("st.6.7-2", "6.7", "An ARENA FAULT is not called for MATCHES", "Once the MATCH is over and the Head REFEREE")
background("st.11.2.2-3", "11.2.2", "In addition to rule violations explicitly listed throughout",
           "As noted in Section 6.5 Rule Violations and H201", "A YELLOW or RED CARD is indicated by",
           "Once a team receives a YELLOW or RED CARD", "All YELLOW CARDS are cleared in FMS", scope="OUT_EVENT")

# =====================================================================================================
# Pass 6. States and scoring (6.4, Tables 6-1 and 6-2)
# =====================================================================================================
BOTH = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
QUAL = (MatchLevel.QUALIFICATION,)
END_TELEOP = CheckedAt(at=Instant(156), reached_by=Blank.NOT_APPLICABLE)     # 6.4 C, D: 3 s after TELEOP
AFTER_AUTO = CheckedAt(at=Instant(18), reached_by=Blank.NOT_APPLICABLE)      # 6.4 A: 3 s after AUTO
# 6.4 B and the removed/restored sentence: a NODE scored in AUTO (pieces count to 3 s after AUTO) keeps AUTO points
# while it still holds a scored piece at the end; the log credits it to AUTO (patterns removed / restored).
PIECE_AUTO = CheckedAt(at=Instant(156), reached_by=Instant(18))

# ---- Table 6-1: a piece state per row, then ONE 'scored' (patterns either / scored)
FLOOR_IN_HYBRID = state("ach.piece-on-carpet-in-hybrid-node", "touching carpet or BARRIER in a HYBRID NODE", (T6_1,),
                        Actor.PIECE, touches(GAME_PIECE, (CARPET, own(BARRIER)), via=(GAME_PIECE,),
                                             within=(own(HYBRID_OUTER), own(HYBRID_INNER))), involves=(GAME_PIECE,))
SCORED_BOTTOM = state("ach.piece-scored-bottom", "bottom ROW scoring criteria", (T6_1,), Actor.PIECE,
                      inzone(GAME_PIECE, ZoneTest.ENTIRELY_IN, own(GRIDS_SPACE)),
                      count(FLOOR_IN_HYBRID, (Per.EACH_ITEM,), 1, 1), involves=(GAME_PIECE,))
# A region is numbered with the canonical copy of its own ROW. The grid drawing's three groups of
# CONE, CUBE, CONE fix the eligible positions. In the rule, a cone contains the matching tip and a cube
# needs weight-bearing support at a shelf (or from a cube supported by a shelf).
CONE_TIP_MIDDLE = zone("zone.cone-node-tip-middle", "CONE tip positions of the middle ROW", (S5_5, T6_1),
                       Belonging.EACH_ALLIANCE, 6, Blank.NOT_STATED, Blank.NOT_APPLICABLE, (NODE_MIDDLE,),
                       term=Blank.NOT_STATED)
CONE_TIP_TOP = zone("zone.cone-node-tip-top", "CONE tip positions of the top ROW", (S5_5, T6_1),
                    Belonging.EACH_ALLIANCE, 6, Blank.NOT_STATED, Blank.NOT_APPLICABLE, (NODE_TOP,),
                    term=Blank.NOT_STATED)
CUBE_SHELF_MIDDLE = zone("zone.cube-shelf-middle", "CUBE shelf positions of the middle ROW", (S5_5, T6_1, SHELF_DRAWING),
                         Belonging.EACH_ALLIANCE, 3, Blank.NOT_STATED, Blank.NOT_APPLICABLE, (NODE_MIDDLE,),
                         term=Blank.NOT_STATED)
CUBE_SHELF_TOP = zone("zone.cube-shelf-top", "CUBE shelf positions of the top ROW", (S5_5, T6_1, SHELF_DRAWING),
                      Belonging.EACH_ALLIANCE, 3, Blank.NOT_STATED, Blank.NOT_APPLICABLE, (NODE_TOP,),
                      term=Blank.NOT_STATED)
S('st.ge-23080-sheet-1-1', 'GE-23080 sheet 1', '6; GE-23089; Cube Shelf Side Poly', "IS", 'zone.cube-shelf-middle',
  'the stepped side poly is shared by the two CUBE shelves', read_from="IMAGE", rows=['zone.cube-shelf-middle', 'zone.cube-shelf-top'])
SCORED_CONE = state("ach.cone-scored-on-cone-node", "CONE scoring criteria (middle or top ROW)", (T6_1,), Actor.PIECE,
                    inzone(CONE, ZoneTest.PARTLY_IN, own(CONE_TIP_MIDDLE), own(CONE_TIP_TOP)), involves=(CONE,))
CUBE_ON_SHELF = state("ach.cube-supported-by-cube-node", "CUBE at least partially supported by a CUBE NODE", (T6_1,),
                      Actor.PIECE, AnyOf(cases=(
                          touches(CUBE, (own(NODE_MIDDLE),), within=(own(CUBE_SHELF_MIDDLE),), support=Support.SOME),
                          touches(CUBE, (own(NODE_TOP),), within=(own(CUBE_SHELF_TOP),), support=Support.SOME),
                      )), involves=(CUBE,))
SCORED_CUBE = state("ach.cube-scored-on-cube-node", "CUBE scoring criteria (middle or top ROW)", (T6_1,), Actor.PIECE,
                    AnyOf(cases=(instate(CUBE_ON_SHELF), touches(CUBE, (CUBE_ON_SHELF,), support=Support.SOME))),
                    involves=(CUBE,))
SCORED = state("ach.piece-scored", "scored GAME PIECE", (T6_1, S6_4_1), Actor.PIECE,
               AnyOf(cases=tuple(instate(s) for s in (SCORED_BOTTOM, SCORED_CONE, SCORED_CUBE))),
               touches(GAME_PIECE, (own(ROBOT),), via=(GAME_PIECE,), touching=False, support=Support.SOME),
               involves=(GAME_PIECE,))
S("st.table-6-1-1", "Table 6-1", tq("Table 6-1", 1), "IS", "ach.piece-scored-bottom", "scored on the bottom ROW",
  object=["ach.piece-scored", "thing.game-piece", "zone.grids", "thing.carpet", "thing.barrier:OWN", "zone.hybrid-node-outermost:OWN",
          "zone.hybrid-node-other:OWN"],
  conditions=[("PLACE", "Fully contained in GRIDS"),
              ("CONTACT", "touching FIELD carpet, BARRIER ... and/or GAME PIECES touching FIELD carpet and/or BARRIER"),
              ("AMOUNT", "in only 1 HYBRID NODE")], holds="WHILE",
  rows=["ach.piece-on-carpet-in-hybrid-node", "ach.piece-scored-bottom", "ach.piece-scored-bottom-row"])
S("st.table-6-1-2", "Table 6-1", tq("Table 6-1", 2), "IS", "ach.cone-scored-on-cone-node", "scored on a CONE NODE",
  object=["piece.cone", "thing.cone-node:OWN"], holds="WHILE",
  conditions=[("PLACE", "The top of the CONE NODE is contained within the volume defined by the conical surface")],
  rows=["ach.cone-scored-on-cone-node", "zone.cone-node-tip-middle", "zone.cone-node-tip-top", "ach.piece-scored-middle-or-top-row"])
S("st.table-6-1-3", "Table 6-1", tq("Table 6-1", 3), "IS", "ach.cube-scored-on-cube-node", "scored on a CUBE NODE",
  object=["piece.cube", "thing.cube-node:OWN"], holds="WHILE",
  conditions=[("SUPPORT", "partially or completely ... supported by a CUBE NODE and/or by a CUBE at least partially "
                          "supported by a CUBE NODE")],
  rows=["ach.cube-supported-by-cube-node", "ach.cube-scored-on-cube-node", "zone.cube-shelf-middle",
        "zone.cube-shelf-top", "ach.piece-scored-middle-or-top-row"])
S("st.5.5-node-kind-order", "5.5", "Figure 5-14 GRID NODES and ROWS", "IS", "thing.node",
  "the middle and top ROW repeat the CONE, CUBE, CONE arrangement of each GRID",
  read_from="IMAGE", rows=["thing.node", "thing.node-middle", "thing.node-top", "zone.cone-node-tip-middle",
                           "zone.cone-node-tip-top", "zone.cube-shelf-middle", "zone.cube-shelf-top"])
_p641 = {k: para(k)[1] for k in ("ALLIANCES earn points by scoring GAME PIECES", "An ALLIANCE earns 1 LINK",
                                 "To be considered scored", "If all ALLIANCE’S NODES are populated",
                                 "On an incomplete set of GRIDS")}
S("st.6.4.1-1", "6.4.1", _p641["To be considered scored"], "IS", "ach.piece-scored", "may not be supported",
  object=["thing.robot:OWN", "thing.game-piece"], holds="WHILE",
  conditions=[("SUPPORT", "may not be supported directly or transitively by an ALLIANCE ROBOT")],
  rows=["ach.piece-scored", "ach.piece-scored-bottom-row", "ach.piece-scored-middle-or-top-row"])
# A NODE (one copy of the place) holds or does not hold a scored piece: counted once per copy (patterns only 1).
NODE_FILLED = state("ach.node-holding-scored-piece", "NODE containing a scored GAME PIECE", (S6_4_1,), Actor.ELEMENT,
                    count(SCORED, (NODE,), least=1), involves=(NODE, SCORED))
NODE_EMPTY = state("ach.node-empty", "NODE not populated with a scored GAME PIECE", (S6_4_1,), Actor.ELEMENT,
                   count(SCORED, (NODE,), most=0), involves=(NODE, SCORED))
# READING (amended, WP4): involves its own set of GRIDS: "If all ALLIANCE’S NODES are populated with a scored GAME
# PIECE, i.e. the set of GRIDS is complete" (6.4.1); Table 6-2: "each SUPERCHARGED NODE in a completed set of
# ALLIANCE GRIDS".
# READING (amended): term NOT_STATED: the scoring answers name this state (a state an award's achievement needs);
# 6.4.1 says it in ordinary words ("the set of GRIDS is complete").
GRIDS_COMPLETE = state("ach.grids-complete", "set of GRIDS is complete", (S6_4_1,), Actor.ALLIANCE,
                       count(NODE_EMPTY, (Per.EACH_ALLIANCE,), most=0), involves=(own(GRIDS),), term=Blank.NOT_STATED)
# READING (amended, WP4): each ROW's award counts its own Table 6-1 criterion. Table 6-1 gives "Bottom: CONE or CUBE:
# Fully contained in GRIDS and touching FIELD carpet, BARRIER in only 1 HYBRID NODE ..." and "Middle or Top: CONE: The
# top of the CONE NODE is contained within the volume ..." / "CUBE: ... supported by a CUBE NODE ...", and 6.4.1
# "To be considered scored, a GAME PIECE ... may not be supported directly or transitively by an ALLIANCE ROBOT".
# So a piece state per criterion (bottom; middle or top), each with the not-supported condition of 'scored', and a
# NODE state per criterion counting it once per NODE copy ("only 1 GAME PIECE is counted per NODE", 6.4.1); each
# ROW's award counts its criterion's NODE state on that ROW's NODES. The one 'scored' state (all criteria) stays for
# LINK, SUPERCHARGED NODE and the complete set of GRIDS.
SCORED_BOTTOM_ROW = state("ach.piece-scored-bottom-row", "GAME PIECE scored by the bottom ROW criterion",
                          (T6_1, S6_4_1), Actor.PIECE, instate(SCORED_BOTTOM),
                          touches(GAME_PIECE, (own(ROBOT),), via=(GAME_PIECE,), touching=False, support=Support.SOME),
                          involves=(GAME_PIECE,), term=Blank.NOT_STATED)
SCORED_UPPER_ROW = state("ach.piece-scored-middle-or-top-row", "GAME PIECE scored by the middle or top ROW criteria",
                         (T6_1, S6_4_1), Actor.PIECE,
                         AnyOf(cases=(instate(SCORED_CONE), instate(SCORED_CUBE))),
                         touches(GAME_PIECE, (own(ROBOT),), via=(GAME_PIECE,), touching=False, support=Support.SOME),
                         involves=(GAME_PIECE,), term=Blank.NOT_STATED)
NODE_FILLED_BOTTOM = state("ach.node-holding-bottom-scored-piece", "NODE containing a GAME PIECE scored by the bottom ROW "
                           "criterion", (T6_2, S6_4_1), Actor.ELEMENT, count(SCORED_BOTTOM_ROW, (NODE,), least=1),
                           involves=(NODE,), term=Blank.NOT_STATED)
NODE_FILLED_UPPER = state("ach.node-holding-upper-scored-piece", "NODE containing a GAME PIECE scored by the middle or top "
                          "ROW criteria", (T6_2, S6_4_1), Actor.ELEMENT, count(SCORED_UPPER_ROW, (NODE,), least=1),
                          involves=(NODE,), term=Blank.NOT_STATED)
ROW_NODE_FILLED = {"bottom": NODE_FILLED_BOTTOM, "middle": NODE_FILLED_UPPER, "top": NODE_FILLED_UPPER}
ROW_STATES, ROW_AWARDS = {}, []
for _i, (_node, _name, _a, _t) in enumerate(((NODE_BOTTOM, "bottom", 3, 2), (NODE_MIDDLE, "middle", 4, 3),
                                             (NODE_TOP, "top", 6, 5)), 2):
    _ach = state(f"ach.piece-{_name}-row", f"GAME PIECE scored on a {_name} ROW", (T6_2, S6_4_1), Actor.ALLIANCE,
                 count(ROW_NODE_FILLED[_name], (Per.EACH_ALLIANCE, _node), least=1), term=f"scored on a {_name} ROW")
    ROW_STATES[_name] = _ach
    # READING (amended): term: the row's own cell of Table 6-2 ("scored on a bottom ROW"; GAME PIECES spans the three
    # rows). credit_event REACHED: "If a GAME PIECE scored in AUTO gets removed from its NODE during TELEOP, the AUTO
    # points are removed. If a GAME PIECE is scored in that NODE again, the AUTO points ... are restored" (6.4).
    ROW_AWARDS += [Award(id=f"award.piece-{_name}-auto", label=f"GAME PIECES {_name} ROW (AUTO)", sources=(T6_2, S6_4),
                         achievement=_ach, value=Points(_a), during=(AUTO,), assessed=PIECE_AUTO, levels=BOTH,
                         term=f"scored on a {_name} ROW", credit_event=CreditEvent.REACHED),
                   Award(id=f"award.piece-{_name}-teleop", label=f"GAME PIECES {_name} ROW (TELEOP)",
                         sources=(T6_2, S6_4), achievement=_ach, value=Points(_t), during=(TELEOP,),
                         assessed=END_TELEOP, levels=BOTH, term=f"scored on a {_name} ROW",
                         credit_event=CreditEvent.REACHED)]
    S(f"st.table-6-2-{_i}", "Table 6-2", tq("Table 6-2", _i), "EARNS", _ach.id, "earn", measure="",
      number=num(str(_t), str(_a), "match points"), when=["period.auto", "period.teleop"],
      object=[_node.id + ":OWN", ROW_NODE_FILLED[_name].id], groups="WHOLE",
      rows=[_ach.id, f"award.piece-{_name}-auto", f"award.piece-{_name}-teleop", ROW_NODE_FILLED[_name].id])
# READING (amended): 6.4.1 "On an incomplete set of GRIDS, only 1 GAME PIECE is counted per NODE. On a complete set of
# GRIDS, additional GAME PIECES ... do not earn ROW-specific points": each ROW's points (AUTO and TELEOP) pay at most
# 1 in each copy of that ROW's NODE (9 per ALLIANCE), for each alliance; a log names the NODE.
ROW_CAPS = [Cap(id=f"cap.piece-{_name}-row-each-node", label=f"only 1 GAME PIECE counted per NODE, {_name} ROW",
                sources=(S6_4_1,), over=tuple(a for a in ROW_AWARDS if a.achievement is ROW_STATES[_name]),
                per=CapScope.EACH_ALLIANCE, most=Count(1), each_copy_of=_node)
            for _node, _name in ((NODE_BOTTOM, "bottom"), (NODE_MIDDLE, "middle"), (NODE_TOP, "top"))]
S("st.6.4.1-2", "6.4.1", _p641["ALLIANCES earn points by scoring GAME PIECES"], "EARNS", "ach.piece-bottom-row", "earn",
  object=["thing.node:OWN", "thing.row"], rows=["ach.piece-bottom-row", "ach.piece-middle-row", "ach.piece-top-row"])
LINK = state("ach.link", "LINK", (S6_4_1, gloss("LINK"), T6_2), Actor.ALLIANCE,
             count(NODE_FILLED, (Per.EACH_ALLIANCE, ROWS), least=3, groups=Groups.RUNS), term="LINK")
# READING (amended): credit_event CHECKED for LINK and SUPERCHARGED NODE: counted from the GRIDS as they stand when
# GAME PIECES are last assessed (6.4 D), whenever each piece was scored.
LINK_AWARD = Award(id="award.link", label="LINK", sources=(T6_2, S6_4), achievement=LINK, value=Points(5), during=(TELEOP,),
                   assessed=END_TELEOP, levels=BOTH, term="LINK", credit_event=CreditEvent.CHECKED)
S("st.6.4.1-3", "6.4.1", _p641["An ALLIANCE earns 1 LINK"], "IS", "ach.link", "earns 1 LINK", measure="COUNT",
  number=num("3", None, "items"), object=["ach.node-holding-scored-piece", "thing.row"], groups="RUNS",
  conditions=[("AMOUNT", "3 adjacent NODES in a ROW contains a scored GAME PIECE")], rows=["ach.link"])
S("st.link-1", "LINK", gquote("LINK"), "IS", "ach.link", "LINK", measure="COUNT", number=num("3", None, "items"),
  groups="RUNS", rows=["ach.link"])
S("st.table-6-2-5", "Table 6-2", tq("Table 6-2", 5), "EARNS", "ach.link", "earn", number=num("5", "5", "match points"),
  when=["period.teleop"], rows=["award.link"])
SUPERCHARGED = state("ach.supercharged-node", "SUPERCHARGED NODE", (S6_4_1, T6_2), Actor.ALLIANCE,
                     count(SCORED, (Per.EACH_ALLIANCE, NODE), least=2), instate(GRIDS_COMPLETE),
                     term="SUPERCHARGED NODE")
SUPERCHARGED_AWARD = Award(id="award.supercharged-node", label="SUPERCHARGED NODE", sources=(T6_2, S6_4),
                           achievement=SUPERCHARGED, value=Points(3), during=(TELEOP,), assessed=END_TELEOP,
                           levels=BOTH, term="SUPERCHARGED NODE", credit_event=CreditEvent.CHECKED)
_p4 = _p641["If all ALLIANCE’S NODES are populated"]
S("st.6.4.1-4", "6.4.1", words(_p4, "If all ALLIANCE’S NODES are populated", "NODES may become SUPERCHARGED."), "IS",
  "ach.grids-complete", "is complete", measure="COUNT", number=num(None, "0", "items"), object=["thing.grids:OWN"],
  conditions=[("AMOUNT", "all ALLIANCE’S NODES are populated with a scored GAME PIECE")],
  rows=["ach.node-empty", "ach.grids-complete"])
S("st.6.4.1-5", "6.4.1", words(_p4, "A NODE is SUPERCHARGED if it contains more than 1 scored GAME PIECE",
                               "as defined in Table 6-1."), "IS", "ach.supercharged-node", "contains", measure="COUNT",
  number=num("2", None, "items"), groups="WHOLE", object=["ach.piece-scored", "thing.node"],
  conditions=[("AMOUNT", "more than 1 scored GAME PIECE"), ("STATE", "the set of GRIDS is complete")],
  rows=["ach.supercharged-node"])
# READING 6.4.1: "A GAME PIECE may only SUPERCHARGE 1 NODE" needs no row: a piece is in one NODE at a time.
S("st.6.4.1-6", "6.4.1", words(_p4, "A GAME PIECE may only SUPERCHARGE 1 NODE."), "IS", "ach.supercharged-node",
  "only 1 NODE", rows=["ach.supercharged-node"])
_p5 = _p641["On an incomplete set of GRIDS"]
S("st.6.4.1-7", "6.4.1", words(_p5, "On an incomplete set of GRIDS, only 1 GAME PIECE is counted per NODE."), "IS",
  "ach.node-holding-scored-piece", "counted per NODE",
  rows=["ach.node-holding-scored-piece", "ach.node-holding-bottom-scored-piece",
        "ach.node-holding-upper-scored-piece", *(c.id for c in ROW_CAPS)])
S("st.6.4.1-8", "6.4.1", words(_p5, "On a complete set of GRIDS, additional GAME PIECES are only used to SUPERCHARGE NODES",
                               "contribute to LINKS)."), "IS", "ach.supercharged-node", "only used to SUPERCHARGE",
  rows=["ach.supercharged-node", *(c.id for c in ROW_CAPS)], object=["ach.link", "ach.node-holding-scored-piece"])
S("st.6.4.1-9", "6.4.1", words(_p5, "For example, NODES 1, 2, and 4 in Figure 6-3"), "IS", "ach.supercharged-node",
  "example", scope="OUT_NOT_A_RULE")
S("st.table-6-2-9", "Table 6-2", tq("Table 6-2", 9), "EARNS", "ach.supercharged-node", "earn",
  number=num("3", "3", "match points"), when=["period.teleop"], rows=["award.supercharged-node"])
COOP_PIECE = state("ach.piece-on-coop-grid", "GAME PIECE scored on the CO-OP GRID", (T6_2,), Actor.ALLIANCE,
                   involves=(SCORED, own(GRID_COOP)))
COOPERTITION = Achievement(id="ach.coopertition-bonus", label="COOPERTITION BONUS", sources=(T6_2, gloss("COOPERTITION BONUS")),
                           actor=Actor.ALLIANCE, test=CountAtLeast(counts=(COOP_PIECE,), at_least=Count(3),
                                                                   whose=Whose.EACH_ALLIANCE),
                              term="COOPERTITION BONUS")
SUSTAINABILITY = Achievement(id="ach.sustainability-bonus", label="SUSTAINABILITY BONUS",
                             sources=(T6_2, gloss("SUSTAINABILITY BONUS")), actor=Actor.ALLIANCE, test=CountAtLeast(
                                 counts=(LINK_AWARD,), at_least=Count(6), whose=Whose.OWN,
                                 instead=(OtherThreshold(at_least=Count(5), if_reached=(COOPERTITION,), events=()),)),
                                term="SUSTAINABILITY BONUS")
SUSTAINABILITY_AWARD = Award(id="award.sustainability-bonus", label="SUSTAINABILITY BONUS", sources=(T6_2,),
                             achievement=SUSTAINABILITY, value=RankingPoints(1), during=(), assessed=END_TELEOP,
                             levels=QUAL, term="SUSTAINABILITY BONUS", credit_event=Blank.NOT_APPLICABLE)
S("st.table-6-2-10", "Table 6-2", tq("Table 6-2", 10), "EARNS", "ach.sustainability-bonus", "earn",
  measure="COUNT", number=num("6", None, "items"), rows=["ach.sustainability-bonus", "award.sustainability-bonus"],
  object=["award.link"])
S("st.sustainability-bonus-1", "SUSTAINABILITY BONUS", gquote("SUSTAINABILITY BONUS"), "IS", "ach.sustainability-bonus",
  "at least", measure="COUNT", number=num("6", None, "items"), rows=["ach.sustainability-bonus"])
S("st.table-6-2-11", "Table 6-2", tq("Table 6-2", 11), "IS", "ach.coopertition-bonus", "reduces the threshold",
  measure="COUNT", number=num("3", None, "items"),
  rows=["ach.piece-on-coop-grid", "ach.coopertition-bonus", "ach.sustainability-bonus"])
S("st.coopertition-bonus-1", "COOPERTITION BONUS", gquote("COOPERTITION BONUS"), "IS", "ach.coopertition-bonus",
  "at least", measure="COUNT", number=num("3", None, "items"), rows=["ach.coopertition-bonus"])

# ---- MOBILITY
MOBILITY = state("ach.mobility", "MOBILITY", (T6_2, gloss("MOBILITY")), Actor.ROBOT,
                 inzone(BUMPERS, ZoneTest.NOT_IN, own(COMMUNITY)), term="MOBILITY")
# READING (amended): credit_event REACHED: MOBILITY is earned by leaving the COMMUNITY "at any point during AUTO".
MOBILITY_AWARD = Award(id="award.mobility", label="MOBILITY", sources=(T6_2,), achievement=MOBILITY, value=Points(3),
                       during=(AUTO,), assessed=CheckedAt(at=Instant(15), reached_by=Blank.NOT_APPLICABLE,
                                                          any_moment=True), levels=BOTH,
                          term="MOBILITY", credit_event=CreditEvent.REACHED)
S("st.table-6-2-1", "Table 6-2", tq("Table 6-2", 1), "EARNS", "ach.mobility", "earn",
  number=num("3", "3", "match points"), when=["period.auto"], holds="WHILE",
  conditions=[("PLACE", "BUMPERS have completely left its COMMUNITY"), ("TIME", "at any point during AUTO")],
  rows=["ach.mobility", "award.mobility"])
S("st.mobility-1", "MOBILITY", gquote("MOBILITY"), "IS", "ach.mobility", "award given", holds="WHILE",
  conditions=[("PLACE", "BUMPERS have completely left its COMMUNITY")], rows=["ach.mobility"])

# ---- CHARGE STATION: LEVEL, DOCKED, ENGAGED (6.4.2), PARK
CS_LEVEL = state("ach.charge-station-level", "LEVEL", (S5_4, gloss("LEVEL")), Actor.ELEMENT, involves=(CHARGE_STATION,),
                 term="LEVEL")
KEPT.append(dim("dim.charge-station-level", "within approximately 2 1/2 deg of parallel to FIELD carpet",
                (S5_4, gloss("LEVEL")), CS_LEVEL, Measure.ANGLE,
                band(Angle(Fraction(5, 2)), most=Angle(Fraction(5, 2)), exact=Exactness.APPROXIMATE), CARPET))
S("st.5.4-9", "5.4", words(_cs2, "A CHARGE STATION is considered LEVEL if it is within approximately 2½°"), "IS",
  "ach.charge-station-level", "is LEVEL", measure="ANGLE", number=num(None, "2 1/2", "deg"), holds="WHILE",
  rows=["ach.charge-station-level", "dim.charge-station-level"])
S("st.level-1", "LEVEL", gquote("LEVEL"), "IS", "ach.charge-station-level", "is LEVEL", measure="ANGLE",
  number=num(None, "2 1/2", "deg"), holds="WHILE", rows=["ach.charge-station-level", "dim.charge-station-level"])
ON_OWN_CS = state("ach.robot-fully-supported-by-own-cs", "fully supported by its own CHARGE STATION",
                  (S6_4_2, gloss("DOCKED")), Actor.ROBOT,
                  touches(ROBOT, (own(CHARGE_STATION),), via=(GAME_PIECE, anyc(ROBOT)), support=Support.ALL))
ON_OPP_CS = state("ach.robot-fully-supported-by-opponent-cs", "fully supported by the opponent's CHARGE STATION",
                  (S6_4_2, gloss("DOCKED")), Actor.ROBOT,
                  touches(ROBOT, (opp(CHARGE_STATION),), via=(GAME_PIECE, anyc(ROBOT)), support=Support.ALL))
PIECE_ON_CS = state("ach.piece-fully-supported-by-cs", "GAME PIECE fully supported by the CHARGE STATION",
                    (S6_4_2, gloss("DOCKED")), Actor.PIECE,
                    touches(GAME_PIECE, (own(CHARGE_STATION),), via=(GAME_PIECE, anyc(ROBOT)), support=Support.ALL),
                    involves=(GAME_PIECE,))
CS_ITEMS = (own(CHARGE_STATION), own(ON_OWN_CS), opp(ON_OPP_CS), PIECE_ON_CS)
# READING 6.4.2: "items also ... fully supported by the CHARGE STATION" are robots of either alliance and pieces
# (patterns whoever owns); the CHARGE STATION is "their" own (6.4.2 first sentence).
# READING (amended): term: the glossary's DOCKED and ENGAGED (the scoring answers name both states).
DOCKED = state("ach.docked", "DOCKED", (S6_4_2, gloss("DOCKED")), Actor.ROBOT,
               touches(ROBOT, CS_ITEMS), touches(ROBOT, (), excludes=CS_ITEMS, touching=False), term="DOCKED")
CS_NOT_DOCKED = state("ach.contacting-cs-not-docked", "ALLIANCE ROBOT contacting the CHARGE STATION, not DOCKED",
                      (S6_4_2, gloss("ENGAGED")), Actor.ROBOT, touches(ROBOT, (own(CHARGE_STATION),)),
                      instate(DOCKED, False))
ENGAGED = state("ach.engaged", "ENGAGED", (S6_4_2, gloss("ENGAGED")), Actor.ROBOT,
                instate(own(CS_LEVEL)), count(CS_NOT_DOCKED, (Per.EACH_ALLIANCE,), most=0), term="ENGAGED")
DOCKED_ONLY = state("ach.docked-not-engaged", "DOCKED and not ENGAGED", (T6_2, S6_4_2), Actor.ROBOT,
                    instate(DOCKED), instate(ENGAGED, False), term="DOCKED and not ENGAGED")
DOCKED_ENGAGED = state("ach.docked-and-engaged", "DOCKED and ENGAGED", (T6_2, S6_4_2), Actor.ROBOT,
                       instate(DOCKED), instate(ENGAGED), term="DOCKED and ENGAGED")
# READING (amended): term: the row's own cell of Table 6-2 ("DOCKED and not ENGAGED", "DOCKED and ENGAGED").
# credit_event CHECKED: CHARGE STATION scoring is assessed 3 seconds after 0 following AUTO and TELEOP (6.4 A, C).
CS_AWARDS = [Award(id=i, label=lab, sources=(T6_2, S6_4), achievement=a, value=Points(v), during=(p,),
                   assessed=AFTER_AUTO if p is AUTO else END_TELEOP, levels=BOTH, term=a.label,
                   credit_event=CreditEvent.CHECKED)
             for i, lab, a, v, p in (("award.docked-auto", "DOCKED and not ENGAGED (AUTO)", DOCKED_ONLY, 8, AUTO),
                                     ("award.engaged-auto", "DOCKED and ENGAGED (AUTO)", DOCKED_ENGAGED, 12, AUTO),
                                     ("award.docked-teleop", "DOCKED and not ENGAGED (TELEOP)", DOCKED_ONLY, 6, TELEOP),
                                     ("award.engaged-teleop", "DOCKED and ENGAGED (TELEOP)", DOCKED_ENGAGED, 10, TELEOP))]
CS_AUTO_CAP = Cap(id="cap.charge-station-auto", label="1 ROBOT max in AUTO", sources=(T6_2,),
                  over=(CS_AWARDS[0], CS_AWARDS[1]), per=CapScope.EACH_ALLIANCE, most=Count(1))
_p642 = para("A ROBOT is DOCKED if")[1]
S("st.6.4.2-1", "6.4.2", para("A ROBOT earns points for its ALLIANCE by DOCKING")[1], "EARNS", "ach.docked", "earns",
  object=["thing.charge-station:OWN"], rows=["ach.docked-not-engaged", "ach.docked-and-engaged"])
S("st.6.4.2-2", "6.4.2", _p642, "IS", "ach.docked", "is DOCKED", holds="WHILE",
  object=["thing.charge-station:OWN", "ach.robot-fully-supported-by-own-cs:OWN",
          "ach.robot-fully-supported-by-opponent-cs:OPPONENT", "ach.piece-fully-supported-by-cs"],
  conditions=[("CONTACT", "contacting only the CHARGE STATION and/or other items"),
              ("SUPPORT", "also directly or transitively fully supported by the CHARGE STATION")],
  rows=["ach.docked", "ach.robot-fully-supported-by-own-cs", "ach.robot-fully-supported-by-opponent-cs",
        "ach.piece-fully-supported-by-cs"])
S("st.docked-1", "DOCKED", gquote("DOCKED"), "IS", "ach.docked", "is DOCKED", holds="WHILE",
  conditions=[("CONTACT", "contacting only the CHARGE STATION and/or other items"),
              ("SUPPORT", "also directly or transitively fully supported by the CHARGE STATION")],
  rows=["ach.docked", "ach.robot-fully-supported-by-own-cs", "ach.robot-fully-supported-by-opponent-cs",
        "ach.piece-fully-supported-by-cs"])
S("st.6.4.2-3", "6.4.2", para("A ROBOT is ENGAGED if")[1] + " " + para("the CHARGE STATION is LEVEL, and")[1] + " " +
  para("all ALLIANCE ROBOTS contacting the CHARGE STATION are DOCKED.")[1], "IS", "ach.engaged", "is ENGAGED",
  holds="WHILE", object=["ach.charge-station-level:OWN", "ach.docked"], measure="COUNT", number=num(None, "0", "items"),
  conditions=[("STATE", "the CHARGE STATION is LEVEL"),
              ("AMOUNT", "all ALLIANCE ROBOTS contacting the CHARGE STATION are DOCKED")],
  rows=["ach.engaged", "ach.contacting-cs-not-docked"])
S("st.engaged-1", "ENGAGED", gquote("ENGAGED"), "IS", "ach.engaged", "is ENGAGED", holds="WHILE",
  measure="COUNT", number=num(None, "0", "items"), rows=["ach.engaged", "ach.contacting-cs-not-docked"])
for _i, _aw, _lo, _hi in ((6, (0, 2), "6", "8"), (7, (1, 3), "10", "12")):
    S(f"st.table-6-2-{_i}", "Table 6-2", tq("Table 6-2", _i), "EARNS", CS_AWARDS[_aw[0]].achievement.id, "earn",
      number=num(_lo, _hi, "match points"), when=["period.auto", "period.teleop"],
      rows=[CS_AWARDS[_aw[0]].achievement.id, CS_AWARDS[_aw[0]].id, CS_AWARDS[_aw[1]].id, "cap.charge-station-auto"],
      object=["cap.charge-station-teleop-robot"] if _i == 7 else [])
PARK = state("ach.park", "PARK", (T6_2, gloss("PARK")), Actor.ROBOT,
             inzone(BUMPERS, ZoneTest.ENTIRELY_IN, own(COMMUNITY)), instate(DOCKED, False), term="PARK")
# READING (amended): credit_event CHECKED: PARKING is assessed 3 seconds after 0 following TELEOP (6.4 C).
PARK_AWARD = Award(id="award.park", label="PARK", sources=(T6_2, S6_4), achievement=PARK, value=Points(2),
                   during=(TELEOP,), assessed=END_TELEOP, levels=BOTH, term="PARK", credit_event=CreditEvent.CHECKED)
S("st.table-6-2-8", "Table 6-2", tq("Table 6-2", 8), "EARNS", "ach.park", "earn", number=num("2", "2", "match points"),
  when=["period.teleop"], holds="WHILE", conditions=[("PLACE", "BUMPERS are completely contained within its COMMUNITY"),
                                                     ("STATE", "does not meet the criteria for DOCKED")],
  rows=["ach.park", "award.park"])
S("st.park-1", "PARK", gquote("PARK"), "IS", "ach.park", "is PARK", holds="WHILE",
  conditions=[("PLACE", "BUMPERS are completely contained within its COMMUNITY"),
              ("STATE", "does not meet the criteria for DOCKED")], rows=["ach.park"])
ACTIVATION = Achievement(id="ach.activation-bonus", label="ACTIVATION BONUS", sources=(T6_2, gloss("ACTIVATION BONUS")),
                         actor=Actor.ALLIANCE, test=PointsAtLeast(sums=tuple(CS_AWARDS), at_least=Points(26)),
                            term="ACTIVATION BONUS")
ACTIVATION_AWARD = Award(id="award.activation-bonus", label="ACTIVATION BONUS", sources=(T6_2,),
                         achievement=ACTIVATION, value=RankingPoints(1), during=(), assessed=END_TELEOP, levels=QUAL,
                            term="ACTIVATION BONUS", credit_event=Blank.NOT_APPLICABLE)
S("st.table-6-2-12", "Table 6-2", tq("Table 6-2", 12), "EARNS", "ach.activation-bonus", "earn",
  number=num("26", None, "match points"), rows=["ach.activation-bonus", "award.activation-bonus"],
  object=[a.id for a in CS_AWARDS])
S("st.activation-bonus-1", "ACTIVATION BONUS", gquote("ACTIVATION BONUS"), "IS", "ach.activation-bonus", "at least",
  number=num("26", None, "match points"), rows=["ach.activation-bonus"])
WIN = Achievement(id="ach.win", label="Win", sources=(T6_2,), actor=Actor.ALLIANCE, test=Result.WIN, term="Win")
TIE = Achievement(id="ach.tie", label="Tie", sources=(T6_2,), actor=Actor.ALLIANCE, test=Result.TIE, term="Tie")
RESULT_AWARDS = [Award(id=f"award.{a.label.lower()}", label=a.label, sources=(T6_2,), achievement=a,
                       value=RankingPoints(v), during=(), assessed=END_TELEOP, levels=QUAL, term=a.label,
                       credit_event=Blank.NOT_APPLICABLE)
                 for a, v in ((WIN, 2), (TIE, 1))]
S("st.table-6-2-13", "Table 6-2", tq("Table 6-2", 13), "EARNS", "ach.tie", "earn", number=num("1", "1", "ranking points"),
  rows=["ach.tie", "award.tie"])
S("st.table-6-2-14", "Table 6-2", tq("Table 6-2", 14), "EARNS", "ach.win", "earn", number=num("2", "2", "ranking points"),
  rows=["ach.win", "award.win"])
RP_CAP = Cap(id="cap.ranking-points", label="up to 4 Ranking Points per Qualification MATCH", sources=(S6_4_3,),
             over=(SUSTAINABILITY_AWARD, ACTIVATION_AWARD, *RESULT_AWARDS), per=CapScope.EACH_ALLIANCE,
             most=RankingPoints(4))
_p643 = para("An ALLIANCE can earn up to 4 Ranking Points")[1]
S("st.6.4.3-1", "6.4.3", words(_p643, "An ALLIANCE can earn up to 4 Ranking Points", "as described in Table 6-2."),
  "IS", "cap.ranking-points", "up to", number=num(None, "4", "ranking points"), rows=["cap.ranking-points"])
S("st.6.4.3-2", "6.4.3", words(_p643, "There are no Ranking Points in Playoff MATCHES."), "IS", "", "no Ranking Points",
  object=["award.sustainability-bonus", "award.activation-bonus", "award.win", "award.tie"],
  conditions=[("MATCH_LEVEL", "Playoff MATCHES")], rows=["MatchLevel.QUALIFICATION"])
S("st.6.4.3-3", "6.4.3", para("Point values for tasks in CHARGED UP are detailed in Table 6-2.")[1], "IS", "", "detailed",
  scope="OUT_NOT_A_RULE")

# ---- 6.4 assessment times and AUTO credit
_p64 = {k: para(k)[1] for k in (
    "assessment of CHARGE STATION scoring occurs 3 seconds after the ARENA timer displays 0 following AUTO",
    "GAME PIECES scored in the GRID continues for up to 3 seconds after the ARENA timer displays 0 following AUTO",
    "assessment of PARKING and CHARGE STATION scoring",
    "GAME PIECES scored in the GRID continues for up to 3 seconds after the ARENA timer displays 0 following TELEOP",
    "If a GAME PIECE scored in AUTO gets removed")}
_k = list(_p64)
S("st.6.4-a-1", "6.4", _p64[_k[0]], "IS", "award.docked-auto", "assessed", item="A", measure="DURATION",
  number=num("3", "3", "s"), rows=["award.docked-auto", "award.engaged-auto"])
S("st.6.4-b-1", "6.4", _p64[_k[1]], "IS", "award.piece-bottom-auto", "continues", item="B", measure="DURATION",
  number=num("3", "3", "s"), rows=["award.piece-bottom-auto", "award.piece-middle-auto", "award.piece-top-auto"])
S("st.6.4-c-1", "6.4", _p64[_k[2]], "IS", "award.park", "assessed", item="C", measure="DURATION",
  number=num("3", "3", "s"), rows=["award.park", "award.docked-teleop", "award.engaged-teleop"])
S("st.6.4-d-1", "6.4", _p64[_k[3]], "IS", "award.piece-bottom-teleop", "continues", item="D", measure="DURATION",
  number=num("3", "3", "s"), rows=["award.piece-bottom-teleop", "award.piece-middle-teleop", "award.piece-top-teleop",
                                   "award.link", "award.supercharged-node"])
S("st.6.4-2", "6.4", _p64[_k[4]], "IS", "award.piece-bottom-auto", "removed / restored",
  rows=["award.piece-bottom-auto", "award.piece-middle-auto", "award.piece-top-auto"])
background("st.6.4-3", "6.4", "ALLIANCES are rewarded for accomplishing", "Rewards are granted either via MATCH points",
           "All scores are assessed and updated throughout the MATCH", "All points are evaluated and scored by human")


# =====================================================================================================
# Pass 7. Rules, in manual order
# =====================================================================================================
def req(ident, label, sources, actor, must=Must.MUST_NOT, demands=(), when=PLAY, conditions=(), involves=(),
        excludes=(), allowance=(), tiers=(), among=(), judge=Judge.OFFICIALS) -> Requirement:
    return Requirement(id=ident, label=label, sources=tuple(sources), actor=actor, must=must, among=tuple(among),
                       involves=tuple(involves), excludes=tuple(excludes), demands=tuple(demands), when=tuple(when),
                       conditions=tuple(conditions), judged_by=judge, allowance=tuple(allowance),
                       consequences=tuple(tiers))


def lim(ident, label, sources, subject, measure, least=Unbounded.UNBOUNDED, most=Unbounded.UNBOUNDED,
        basis=Basis.MEASURED, per=(Per.EACH_ITEM,), reference=Blank.NOT_APPLICABLE, when=PLAY, conditions=(),
        allowance=(), tiers=(), judge=Judge.OFFICIALS, excludes=(), or_meets=(), edges=Edges.ALLOWED, only=(),
        tolerance=Blank.NOT_APPLICABLE) -> Limit:
    return Limit(id=ident, label=label, sources=tuple(sources), subject=subject, measure=measure, basis=basis,
                 per=tuple(per), least=least, most=most, edges=edges, or_meets=tuple(or_meets), only=tuple(only),
                 reference=reference, tolerance=tolerance, excludes=tuple(excludes), when=tuple(when),
                 conditions=tuple(conditions), judged_by=judge, allowance=tuple(allowance), consequences=tuple(tiers))


MOM_INCONSEQ = Excuse(all_of=(Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL))
G = SRC  # shorthand: SRC["G101"] ...

# ---- 7.1 ROBOT Restrictions
G101 = req("req.g101", "Dangerous ROBOTS: not allowed", (G["G101"],), ROBOT,
           when=(Stage.MATCH_START, Stage.WHOLE_MATCH),
           tiers=(tier(give(BARRED), at=(Stage.MATCH_START,)), tier(give(DISABLED), at=(Stage.WHOLE_MATCH,))))
S("st.g101-1", "G101", rq("G101", "ROBOTS whose operation or design", "are not permitted."), "MUST_NOT", "thing.robot",
  "be dangerous or unsafe", demand=["JUDGED"], when=["MATCH_START", "WHOLE_MATCH"],
  consequence=("STATED", rq("G101", "Violation: If before the MATCH", "will be DISABLED.")), rows=["req.g101"],
  object=["pen.not-allowed-to-participate", "pen.disabled"])
S("st.g101-2", "G101", rq("G101", "Examples include, but are not limited to:"), "IS", "req.g101", "examples",
  scope="OUT_NOT_A_RULE")

# G102: "anything they control" is the CONTROL piece state (glossary; G403 defines it): written here, first used.
HERDED = state("ach.piece-moved-intentionally", "ROBOT intentionally moving a GAME PIECE to a desired location",
               (G["G403"], gloss("CONTROL")), Actor.PIECE, touches(GAME_PIECE, (ROBOT,), via=(GAME_PIECE,)),
               involves=(GAME_PIECE,))
CONTROLLED = state("ach.piece-controlled", "CONTROL", (G["G403"], gloss("CONTROL")), Actor.PIECE,
                   AnyOf(cases=(touches(GAME_PIECE, (ROBOT,), via=(GAME_PIECE,), support=Support.ALL),
                                instate(HERDED))), involves=(GAME_PIECE,), term="CONTROL")
PORTALS = (anyc(PORTAL_SINGLE), anyc(PORTAL_DOUBLE))
G102A = req("req.g102", "ROBOTS, stay on the FIELD during the MATCH", (G["G102"],), ROBOT,
            demands=(touches(ROBOT, (), within=(OUTSIDE_FIELD,), excludes=PORTALS, via=(CONTROLLED,)),),
            tiers=(tier(give(DISABLED)),))
G102B = req("req.g102-portals", "contact inside the PORTALS: MOMENTARY only", (G["G102"],), ROBOT,
            demands=(touches(ROBOT, (), within=PORTALS, via=(CONTROLLED,)),), allowance=(Allowance.MOMENTARY,),
            tiers=(tier(give(DISABLED)),))
S("st.g102-1", "G102", rq("G102", "ROBOTS and anything they control", "except for MOMENTARY contact inside the PORTALS."),
  "MUST_NOT", "thing.robot", "contact", demand=["CONTACT"], when=["period.auto", "period.auto-teleop-delay",
                                                                   "period.teleop"],
  object=["zone.outside-field", "zone.portal-single:ANY", "zone.portal-double:ANY", "ach.piece-controlled"],
  exceptions=[("ELSEWHERE", "except for MOMENTARY contact inside the PORTALS")],
  consequence=("STATED", "Violation: DISABLED."), rows=["req.g102"])
S("st.g102-2", "G102", rq("G102", "except for MOMENTARY contact inside the PORTALS."), "MUST_NOT", "thing.robot",
  "contact", demand=["CONTACT"], when=["period.auto", "period.auto-teleop-delay", "period.teleop"],
  object=["zone.portal-single:ANY", "zone.portal-double:ANY", "ach.piece-controlled"],
  exceptions=[("EXCUSED", "MOMENTARY")], consequence=("STATED", "Violation: DISABLED."), rows=["req.g102-portals"])
S("st.g102-3", "G102", rq("G102", "Please be conscious of REFEREES"), "IS", "", "advice", scope="OUT_NOT_A_RULE")

# G103: BUMPERS in the BUMPER ZONE during the MATCH (R402: floor to 7 1/2 in. above the flat floor): the pair
# of height Limits `robot` checks (patterns within), with the play rule's time and cost.
G103_TIERS = (tier(give(FOUL)), tier(give(DISABLED), if_any=(Trigger.REPEATED, Trigger.LONGER_THAN_MOMENTARY),
                                     combine=Combine.ADD))
G103 = (lim("limit.g103-bottom", "BUMPERS in the BUMPER ZONE (bottom) during the MATCH", (G["G103"], G["R402"]), BUMPERS,
            Measure.BOTTOM_ABOVE, least=Length(0), reference=Datum.FLAT_FLOOR, tiers=G103_TIERS),
        lim("limit.g103-top", "BUMPERS in the BUMPER ZONE (top) during the MATCH", (G["G103"], G["R402"]), BUMPERS,
            Measure.TOP_ABOVE, most=inch(Fraction(15, 2)), reference=Datum.FLAT_FLOOR, tiers=G103_TIERS))
S("st.g103-1", "G103", rq("G103", "BUMPERS must be in the BUMPER ZONE", "during the MATCH."), "MUST", "thing.bumpers",
  "be in the BUMPER ZONE", measure="TOP_ABOVE", number=num(None, "7 1/2", "in"),
  when=["period.auto", "period.auto-teleop-delay", "period.teleop"], object=["zone.bumper-zone"],
  consequence=("STATED", rq("G103", "Violation: FOUL.")), rows=["limit.g103-bottom", "limit.g103-top"])

# G104: BUMPERS may not fail such that A, B or C: three effects, each forbidden (one row each).
BUMPER_SEGMENT = thing("thing.bumper-segment", "BUMPER segment", (G["G104"], G["R410"]), ThingKind.ROBOT_PART,
                       Belonging.EACH_ROBOT, Blank.NOT_STATED, (BUMPERS,))
FP_CORNER = thing("thing.frame-perimeter-corner", "outside corner of the FRAME PERIMETER", (G["G104"], G["R401"]),
                  ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_STATED, (FRAME_PERIMETER,))
SEG_DETACHED = state("ach.bumper-segment-detached", "BUMPER segment completely detached", (G["G104"],), Actor.PART,
                     touches(BUMPER_SEGMENT, (ROBOT,), touching=False), involves=(BUMPER_SEGMENT,))
CORNER_EXPOSED = state("ach.frame-perimeter-corner-exposed", "FRAME PERIMETER corner exposed", (G["G104"],), Actor.PART,
                       touches(FP_CORNER, (own(BUMPERS),), touching=False), involves=(FP_CORNER,))
NUMBER_INDETERMINATE = state("ach.bumper-markings-indeterminate", "team number or ALLIANCE color indeterminate",
                             (G["G104"],), Actor.PART, involves=(BUMPERS,), judge=Judge.OFFICIALS)
G104 = [req(f"req.g104-{n}", f"Keep your BUMPERS together: {lab}", (G["G104"],), ROBOT,
            demands=(Causes(change=own(st_), within=(), prevents=False),), tiers=(tier(give(DISABLED)),))
        for n, lab, st_ in (("a", "no segment detaches", SEG_DETACHED), ("b", "no corner exposed", CORNER_EXPOSED),
                            ("c", "number and color determinate", NUMBER_INDETERMINATE))]
for _n, _q, _rows in (("a", rq("G104", "BUMPERS may not fail such that a segment completely detaches"),
                       ["req.g104-a", "ach.bumper-segment-detached", "thing.bumper-segment"]),
                      ("b", rq("G104", "any corner (as defined in R401) of a ROBOT’S FRAME PERIMETER is exposed"),
                       ["req.g104-b", "ach.frame-perimeter-corner-exposed", "thing.frame-perimeter-corner"]),
                      ("c", rq("G104", "or the team number or ALLIANCE color are indeterminate."),
                       ["req.g104-c", "ach.bumper-markings-indeterminate"])):
    S(f"st.g104-{_n}-1", "G104", _q, "MUST_NOT", "thing.robot", "fail such that", demand=["EFFECT"],
      when=["period.auto", "period.auto-teleop-delay", "period.teleop"],
      consequence=("STATED", "Violation: DISABLED."), rows=_rows)

# G105: intentionally detach or leave parts on the FIELD (patterns came off)
PART_DETACHED = state("ach.part-detached", "part detached from its ROBOT", (G["G105"],), Actor.PART,
                      touches(COMPONENT, (ROBOT,), touching=False), involves=(COMPONENT,))
G105 = req("req.g105", "Keep it together", (G["G105"],), ROBOT, demands=(Causes(change=own(PART_DETACHED),
                                                                                 within=(FIELD,), prevents=False),),
           allowance=(Allowance.UNINTENDED,), tiers=(tier(give(RED_CARD)),))
S("st.g105-1", "G105", rq("G105", "ROBOTS may not intentionally detach or leave parts on the FIELD."), "MUST_NOT",
  "thing.robot", "detach or leave parts", demand=["EFFECT"], object=["thing.field"],
  when=["period.auto", "period.auto-teleop-delay", "period.teleop"], exceptions=[("EXCUSED", "intentionally")],
  consequence=("STATED", "Violation: RED CARD."), rows=["req.g105", "ach.part-detached"])

# G106 height in play
G106 = lim("limit.g106", "Tall ROBOTS not allowed", (G["G106"],), ROBOT, Measure.HEIGHT, most=ft(6, 6),
           tiers=(tier(give(FOUL)),))
S("st.g106-1", "G106", rq("G106", "ROBOT height, as measured", "above the carpet during the MATCH."), "MUST",
  "thing.robot", "be tall", measure="HEIGHT", number=num(None, "78", "in"),
  when=["period.auto", "period.auto-teleop-delay", "period.teleop"], consequence=("STATED", "Violation: FOUL."),
  rows=["limit.g106"])
S("st.g106-2", "G106", rq("G106", "This measurement is intended to be made as if the ROBOT is resting on a flat floor",
                           "compared to the carpet of the FIELD."), "IS", "limit.g106", "measured as if on a flat floor",
  rows=["Measure.HEIGHT"])

# G107 applies to the ROBOT, which includes BUMPERS (section 9 and the glossary).
BLOCKING = state("ach.blocking-all-access-to-field-element", "ROBOT blocking all access to a FIELD ELEMENT",
                 (G["G107"], G["G109"]), Actor.ROBOT, involves=(ARENA,))
G107 = lim("limit.g107", "Don't overextend yourself", (G["G107"],), ROBOT, Measure.EXTENSION,
           most=inch(48), reference=own(FRAME_PERIMETER), allowance=(MOM_INCONSEQ,),
           tiers=(tier(give(FOUL)), tier(give(TECH_FOUL), if_any=(Trigger.IT_SCORES,)),
                  tier(give(RED_CARD), if_any=(instate(BLOCKING),), combine=Combine.ADD)))
S("st.g107-1", "G107", rq("G107", "ROBOTS may not extend beyond their FRAME PERIMETER in more than 48 in.", "(~122 cm)."),
  "MUST", "thing.robot", "extend beyond", measure="EXTENSION", number=num(None, "48", "in"),
  when=["period.auto", "period.auto-teleop-delay", "period.teleop"], object=["thing.frame-perimeter"],
  exceptions=[("EXCUSED", "MOMENTARY and inconsequential extensions")],
  consequence=("STATED", rq("G107", "Violation: FOUL.", "RED CARD")),
  rows=["limit.g107", "ach.blocking-all-access-to-field-element"])
S("st.g107-2", "G107", rq("G107", "MOMENTARY and inconsequential extensions include a wire"), "IS", "limit.g107",
  "examples", scope="OUT_NOT_A_RULE")
G108 = lim("limit.g108", "Opponent's zone, no extension", (G["G108"],), ROBOT_LESS_BUMPERS, Measure.EXTENSION,
           most=Length(0), reference=own(FRAME_PERIMETER),
           conditions=(inzone(BUMPERS, ZoneTest.PARTLY_IN, opp(LOADING_ZONE), opp(COMMUNITY)),),
           allowance=(MOM_INCONSEQ,), tiers=(tier(give(FOUL)), tier(give(TECH_FOUL), if_any=(Trigger.REPEATED,))))
S("st.g108-1", "G108", rq("G108", "A ROBOT whose BUMPERS are intersecting", "may not extend beyond its FRAME PERIMETER."),
  "MUST", "thing.robot-less-bumpers", "extend beyond", measure="EXTENSION", number=num(None, "0", "in"),
  when=["period.auto", "period.auto-teleop-delay", "period.teleop"],
  object=["zone.loading-zone:OPPONENT", "zone.community:OPPONENT", "thing.frame-perimeter"],
  conditions=[("PLACE", "BUMPERS are intersecting the opponent’s LOADING ZONE or COMMUNITY")],
  exceptions=[("EXCUSED", "Violations which are both MOMENTARY and inconsequential")],
  consequence=("STATED", "Violation: FOUL or TECH FOUL if REPEATED."), rows=["limit.g108"])
S("st.g108-2", "G108", rq("G108", "Examples of MOMENTARY and inconsequential extensions"), "IS", "limit.g108",
  "examples", scope="OUT_NOT_A_RULE")
FP_SIDE = thing("thing.frame-perimeter-side", "FRAME PERIMETER side", (G["G109"], G["R401"]), ThingKind.ROBOT_PART,
                Belonging.EACH_ROBOT, Blank.NOT_STATED, (FRAME_PERIMETER,), term=Blank.NOT_STATED)
BEYOND_SIDE = thing("thing.beyond-frame-perimeter-side", "what lies beyond a FRAME PERIMETER side", (G["G109"],),
                    ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_STATED, (FP_SIDE, BEYOND_FP))
SIDE_PROJECTION = zone("zone.frame-perimeter-side-projection", "projection of that side of the FRAME PERIMETER",
                       (G["G109"],), Belonging.EACH_ROBOT, Blank.NOT_STATED, Unbounded.UNBOUNDED, Blank.NOT_APPLICABLE,
                       (FP_SIDE,), term=Blank.NOT_STATED)
KEPT.append(dim("dim.beyond-frame-perimeter-side", "beyond that side", (G["G109"],), BEYOND_SIDE, Measure.EXTENSION,
                band(least=Length(0)), own(FP_SIDE)))
SWEEPING = state("ach.mechanism-moving-to-adjacent-side", "MECHANISM moving from 1 FRAME PERIMETER side to an adjacent side",
                 (G["G109"],), Actor.ROBOT)
SWEEP_MOMENTARY = state("ach.momentary-move-to-adjacent-side", "MOMENTARY movement of a MECHANISM to an adjacent side",
                        (G["G109"],), Actor.ROBOT, instate(SWEEPING),
                        measured(SWEEPING, Measure.DURATION, per=(Per.EACH_ROBOT,), most=Duration(3),
                                 edges=Edges.BREAKS))
NOT_INSIDE_LZ_COMM = inzone(ROBOT, ZoneTest.NOT_ENTIRELY_IN, own(LOADING_ZONE), own(COMMUNITY))
G109_TIERS = (tier(give(FOUL)), tier(give(TECH_FOUL), if_any=(Trigger.IT_SCORES,)),
              tier(give(RED_CARD), if_any=(instate(BLOCKING),), combine=Combine.ADD))
G109 = (lim("limit.g109", "Don't extend in multiple directions", (G["G109"],), BEYOND_SIDE, Measure.COUNT,
            most=Count(1), per=(Per.EACH_ROBOT,), conditions=(NOT_INSIDE_LZ_COMM, instate(SWEEP_MOMENTARY, False)),
            allowance=(MOM_INCONSEQ,), tiers=G109_TIERS),
        lim("limit.g109-projection", "extension within the projection of that side", (G["G109"],), BEYOND_SIDE,
            Measure.EXTENSION, most=Length(0), reference=own(SIDE_PROJECTION), conditions=(NOT_INSIDE_LZ_COMM,),
            tiers=G109_TIERS))
_g109_cost = rq("G109", "Violation: FOUL.", "RED CARD")
S("st.g109-1", "G109", rq("G109", "ROBOTS may not extend beyond their FRAME PERIMETER in more than one direction",
                          "at a time."), "MUST", "thing.beyond-frame-perimeter-side", "extend over sides",
  measure="COUNT", number=num(None, "1", "items"), when=["period.auto", "period.auto-teleop-delay", "period.teleop"],
  exceptions=[("EXCUSED", "MOMENTARY and inconsequential extensions in multiple directions"),
              ("ELSEWHERE", "A ROBOT fully contained within its LOADING ZONE or COMMUNITY"),
              ("ELSEWHERE", "MOMENTARY movement of a MECHANISM from 1 FRAME PERIMETER side to an adjacent")],
  consequence=("STATED", _g109_cost),
  rows=["limit.g109", "thing.frame-perimeter-side", "thing.beyond-frame-perimeter-side",
        "dim.beyond-frame-perimeter-side"], object=["ach.blocking-all-access-to-field-element"])
S("st.g109-2", "G109", rq("G109", "The extension may not reach outside the projection of that side"), "MUST",
  "thing.beyond-frame-perimeter-side", "reach outside the projection", measure="EXTENSION",
  number=num(None, "0", "in"), when=["period.auto", "period.auto-teleop-delay", "period.teleop"],
  consequence=("STATED", _g109_cost), rows=["limit.g109-projection", "zone.frame-perimeter-side-projection"])
S("st.g109-3", "G109", rq("G109", "For the purposes of this rule, a round or circular section",
                          "infinite number of sides."), "IS", "thing.frame-perimeter-side", "is considered",
  rows=["thing.frame-perimeter-side"])
S("st.g109-b-1", "G109", rq("G109", "A ROBOT fully contained within its LOADING ZONE or COMMUNITY"), "IS", "limit.g109",
  "exception", item="B", conditions=[("PLACE", "fully contained within its LOADING ZONE or COMMUNITY")],
  object=["zone.loading-zone:OWN", "zone.community:OWN"], rows=["limit.g109", "limit.g109-projection"])
S("st.g109-c-1", "G109", rq("G109", "MOMENTARY movement of a MECHANISM from 1 FRAME PERIMETER side",
                            "adjacent FRAME PERIMETER side."), "IS", "ach.momentary-move-to-adjacent-side",
  "exception", item="C", holds="WHILE", conditions=[("STATE", "movement of a MECHANISM from 1 side to an adjacent side"),
                                                    ("AMOUNT", "MOMENTARY")],
  rows=["ach.mechanism-moving-to-adjacent-side", "ach.momentary-move-to-adjacent-side", "limit.g109"])
S("st.g109-4", "G109", rq("G109", "MOMENTARY and inconsequential actions include a wire"), "IS", "limit.g109",
  "examples", scope="OUT_NOT_A_RULE")

# ---- 7.2 ROBOT to ROBOT Interaction
PLAY_WHEN = ["period.auto", "period.auto-teleop-delay", "period.teleop"]
G201 = req("req.g201", "Don't expect to gain by doing others harm", (G["G201"],), ROBOT, involves=(opp(ROBOT),),
           tiers=(tier(give(FOUL)), tier(give(TECH_FOUL), if_any=(Trigger.REPEATED,)),
                  tier(Waive(rules=()), combine=Combine.ADD)))
S("st.g201-1", "G201", rq("G201", "Strategies clearly aimed at forcing the opponent ALLIANCE to violate a rule",
                          "not allowed."), "MUST_NOT", "thing.robot", "force the opponent to violate a rule",
  demand=["JUDGED"], when=PLAY_WHEN, consequence=("STATED", "Violation: FOUL. If REPEATED, TECH FOUL."),
  rows=["req.g201"])
S("st.g201-2", "G201", rq("G201", "Rule violations forced in this manner will not result", "to the targeted ALLIANCE."),
  "IS", "req.g201", "no penalty to the targeted ALLIANCE", rows=["req.g201"])
S("st.g201-3", "G201", rq("G201", "This rule does not apply for strategies consistent with standard gameplay"), "IS",
  "req.g201", "examples", scope="OUT_NOT_A_RULE")

PIN_APART = state("ach.pin-apart", "separated by at least 6 ft. from each other", (G["G202"],), Actor.ROBOT,
                  involves=(opp(ROBOT),))
PIN_MOVED = state("ach.pin-moved", "moved 6 ft. from where the PIN initiated", (G["G202"],), Actor.ROBOT)
KEPT.extend((dim("dim.pin-apart", "6 ft. from each other", (G["G202"],), PIN_APART, Measure.DISTANCE,
                 band(ft(6), ft(6), exact=Exactness.EXACT), Tested.OTHER_ROBOT),
             dim("dim.pin-moved", "6 ft. from where the PIN initiated", (G["G202"],), PIN_MOVED, Measure.TRAVEL,
                 band(ft(6), ft(6), exact=Exactness.EXACT))))
PIN_CONTACT = touches(ROBOT, (Tested.OTHER_ROBOT,), via=(GAME_PIECE, anyc(ROBOT)))
PIN = Achievement(id="ach.pin", label="PIN", sources=(G["G202"], gloss("PIN")), actor=Actor.ROBOT, test=Observed(
    nature=Nature.STATE, judged_by=Judge.OFFICIALS, involves=(opp(ROBOT),), begun_by=(PIN_CONTACT,),
    pauses=(Pause(on_any=(instate(PIN_APART), instate(PIN_MOVED), instate(PIN_MOVED, who=Tested.OTHER_ROBOT)),
                  resumed_by=(PIN_CONTACT,), mover=Blank.NOT_APPLICABLE, ends_after=Duration(3)),),
    ended_by=(InState(robot=Tested.ACTOR, state=ThisState(side=Side.OPPONENT), holds=True),)))
G202 = lim("limit.g202", "There's a 5-count on PINS", (G["G202"],), PIN, Measure.DURATION, most=Duration(5),
           tiers=(tier(give(FOUL), every(TECH_FOUL, 5)),))
S("st.g202-1", "G202", rq("G202", "ROBOTS may not PIN an opponent’s ROBOT for more than 5 seconds."), "MUST", "ach.pin",
  "PIN", measure="DURATION", number=num(None, "5", "s"), when=PLAY_WHEN, object=["thing.robot:OPPONENT"],
  consequence=("STATED", rq("G202", "Violation: FOUL, plus an additional TECH FOUL", "is not corrected.")),
  rows=["limit.g202"])
S("st.g202-2", "G202", rq("G202", "A ROBOT is PINNING if it is preventing the movement", "against a FIELD element)."),
  "IS", "ach.pin", "is PINNING", holds="WHILE", object=["thing.robot:OPPONENT", "thing.game-piece"],
  conditions=[("STARTS", "preventing the movement of an opponent ROBOT by contact, either direct or transitive")],
  rows=["ach.pin"])
S("st.pin-1", "PIN", gquote("PIN"), "IS", "ach.pin", "PIN", holds="WHILE",
  conditions=[("STARTS", "preventing the movement of an opponent ROBOT by contact")], rows=["ach.pin"])
S("st.g202-3", "G202", rq("G202", "A ROBOT is considered PINNED until the ROBOTS have separated", "whichever comes first."),
  "IS", "ach.pin", "is considered PINNED until", holds="WHILE", measure="DISTANCE", number=num("6", None, "ft"),
  object=["ach.pin-apart", "ach.pin-moved", "ach.pin:OPPONENT"],
  conditions=[("PAUSES", "the ROBOTS have separated by at least 6 ft. (~183 cm) from each other"),
              ("PAUSES", "either ROBOT has moved 6 ft. from where the PIN initiated"),
              ("ENDS", "the PINNING ROBOT gets PINNED")],
  rows=["ach.pin", "ach.pin-apart", "ach.pin-moved", "dim.pin-apart", "dim.pin-moved"])
S("st.g202-4", "G202", rq("G202", "The PINNING ROBOT(S) must then wait for at least 3 seconds",
                          "before attempting to PIN the same ROBOT again."), "IS", "ach.pin", "wait", holds="WHILE",
  measure="DURATION", number=num(None, "3", "s"), conditions=[("RESUMES", "re-PINS the same ROBOT before the 3 seconds")],
  rows=["ach.pin"])
S("st.g202-5", "G202", rq("G202", "If the PINNING ROBOT gets PINNED, the original PIN count terminates.",
                          "(versus starting at 0)."), "IS", "ach.pin", "count resumes / terminates", holds="WHILE",
  conditions=[("ENDS", "If the PINNING ROBOT gets PINNED"),
              ("RESUMES", "re-PINS the same ROBOT before the 3 seconds")], rows=["ach.pin"])
S("st.g202-6", "G202", rq("G202", "A team’s desired direction of travel is not a consideration"), "IS", "ach.pin",
  "not a consideration", scope="OUT_NOT_A_RULE")

WORKING_TOGETHER = state("ach.robots-working-together", "2 or more ROBOTS that appear to a REFEREE to be working together",
                         (G["G203"],), Actor.ROBOT, involves=(own(ROBOT),))
MAJOR_ISOLATED = state("ach.major-element-isolated", "major element of MATCH play isolated", (G["G203"],),
                       Actor.ELEMENT, involves=(ARENA,), nature=Nature.EVENT)
MAJOR_CLOSED = state("ach.major-element-closed-off", "major element of MATCH play closed off", (G["G203"],),
                     Actor.ELEMENT, involves=(ARENA,), nature=Nature.EVENT)
G203 = [req(f"req.g203-{n}", f"Don't collude with your partners: {n}", (G["G203"],), ROBOT,
            demands=(Causes(change=st_, within=(), prevents=False),), conditions=(instate(WORKING_TOGETHER),),
            tiers=(tier(give(TECH_FOUL), every(TECH_FOUL, 5)),))
        for n, st_ in (("isolate", MAJOR_ISOLATED), ("close-off", MAJOR_CLOSED))]
for _n, _act in (("isolate", "isolate"), ("close-off", "close off")):
    S(f"st.g203-{_n}", "G203", rq("G203", "2 or more ROBOTS that appear to a REFEREE", "any major element of MATCH play."),
      "MUST_NOT", "thing.robot", _act, demand=["EFFECT"], when=PLAY_WHEN,
      conditions=[("STATE", "2 or more ROBOTS that appear to a REFEREE to be working together")],
      consequence=("STATED", rq("G203", "Violation: TECH FOUL, plus", "is not corrected.")),
      rows=[f"req.g203-{_n}", f"ach.major-element-{'isolated' if _n == 'isolate' else 'closed-off'}"] +
           (["ach.robots-working-together"] if _n == "isolate" else []))
S("st.g203-2", "G203", rq("G203", "Examples of violations of this rule include", "is not a violation of this rule."),
  "IS", "req.g203-isolate", "examples", scope="OUT_NOT_A_RULE")

INITIATING = state("ach.initiating-contact", "initiating contact with an opponent ROBOT", (G["G204"], G["G205"]),
                   Actor.ROBOT, touches(ROBOT, (opp(ROBOT),), via=(CONTROLLED,)))
OPENING_EXCL = (opp(BUMPER_OPENING), opp(ABOVE_OPENING))
G204 = req("req.g204", "Stay out of other ROBOTS", (G["G204"],), ROBOT,
           conditions=(instate(INITIATING),
                       touches(BEYOND_FP, (opp(ROBOT),), within=(opp(FP_PROJECTION),), excludes=OPENING_EXCL)),
           tiers=(tier(give(FOUL)),))
S("st.g204-1", "G204", rq("G204", "A ROBOT may not use a COMPONENT outside its FRAME PERIMETER",
                          "that opponent ROBOT’S FRAME PERIMETER."), "MUST_NOT", "thing.robot", "initiate contact",
  demand=["JUDGED"], when=PLAY_WHEN,
  object=["thing.beyond-frame-perimeter", "thing.robot:OPPONENT", "zone.frame-perimeter-projection:OPPONENT"],
  conditions=[("CONTACT", "a COMPONENT outside its FRAME PERIMETER (except its BUMPERS) ... with an opponent ROBOT inside "
                          "the vertical projection of that opponent ROBOT’S FRAME PERIMETER"),
              ("STATE", "initiate contact")],
  exceptions=[("LEFT_OUT", "Contact with an opponent in an opening of their BUMPERS or in the space above the BUMPER opening")],
  consequence=("STATED", "Violation: FOUL."),
  rows=["req.g204", "ach.initiating-contact", "thing.beyond-frame-perimeter", "zone.frame-perimeter-projection",
        "zone.bumper-opening", "zone.above-bumper-opening", "dim.beyond-frame-perimeter"])
S("st.g204-2", "G204", rq("G204", "For the purposes of this rule, “initiate contact” requires movement",
                          "initiate contact."), "IS", "ach.initiating-contact", "requires movement towards",
  holds="WHILE", conditions=[("CONTACT", "movement towards an opponent ROBOT")], rows=["ach.initiating-contact"])

IMPAIRED = state("ach.robot-damaged-or-impaired", "damaged or functionally impaired", (G["G205"],), Actor.ROBOT,
                 nature=Nature.EVENT)
TIPPED = state("ach.robot-tipped-over", "tipped-over ROBOT", (G["G205"], G["G206"]), Actor.ROBOT, nature=Nature.EVENT)
G205_TIERS = (tier(give(TECH_FOUL), give(YELLOW)),
              tier(give(TECH_FOUL), give(RED_CARD), if_any=(Trigger.OPPONENT_CANNOT_DRIVE,)))
G205A = req("req.g205-a", "This isn't combat robotics: deliberately", (G["G205"],), ROBOT,
            demands=(Causes(change=opp(IMPAIRED), within=(), prevents=False),), allowance=(Allowance.UNINTENDED,),
            tiers=G205_TIERS)
G205B = [req(f"req.g205-b-{n}", f"This isn't combat robotics: by initiating contact ({lab})", (G["G205"],), ROBOT,
             demands=(Causes(change=opp(IMPAIRED), within=(), prevents=False),),
             conditions=(instate(INITIATING),
                         touches(part_, (opp(ROBOT),), via=(CONTROLLED,), within=(opp(FP_PROJECTION),), excludes=excl),
                         instate(TIPPED, False, who=Tested.OTHER_ROBOT)),
             tiers=G205_TIERS)
         for n, lab, part_, excl in (("outside", "parts outside its FRAME PERIMETER", BEYOND_FP, ()),
                                     ("inside", "BUMPERS or parts inside its FRAME PERIMETER", INSIDE_FP, OPENING_EXCL))]
_g205_cost = rq("G205", "Violation: TECH FOUL and YELLOW CARD.", "TECH FOUL and RED CARD")
S("st.g205-a-1", "G205", rq("G205", "A ROBOT may not damage or functionally impair an opponent ROBOT",
                            "deliberately, as perceived by a REFEREE."), "MUST_NOT", "thing.robot", "damage or impair",
  item="A", demand=["EFFECT"], when=PLAY_WHEN, object=["ach.robot-damaged-or-impaired:OPPONENT"],
  exceptions=[("EXCUSED", "deliberately")], consequence=("STATED", _g205_cost),
  rows=["req.g205-a", "ach.robot-damaged-or-impaired"])
S("st.g205-b-1", "G205", rq("G205", "B. regardless of intent, by initiating contact", "opponent ROBOT’S FRAME PERIMETER."),
  "MUST_NOT", "thing.robot", "damage or impair", item="B", demand=["EFFECT"], when=PLAY_WHEN,
  object=["ach.robot-damaged-or-impaired:OPPONENT", "ach.piece-controlled", "zone.frame-perimeter-projection:OPPONENT",
          "ach.initiating-contact"],
  conditions=[("STATE", "by initiating contact"),
              ("CONTACT", "either directly or transitively via a GAME PIECE CONTROLLED by the ROBOT, inside the "
                          "vertical projection of an opponent ROBOT’S FRAME PERIMETER")],
  exceptions=[("LEFT_OUT", "Contact between the ROBOT’S BUMPERS or COMPONENTS inside the ROBOT’S FRAME PERIMETER and "
                           "COMPONENTS inside an opening of an opponent’s BUMPERS or in the space above")],
  consequence=("STATED", _g205_cost),
  rows=["req.g205-b-outside", "req.g205-b-inside", "thing.inside-frame-perimeter"])
S("st.g205-2", "G205", rq("G205", "Damage or functional impairment because of contact with a tipped-over opponent ROBOT",
                          "is not a violation of this rule."), "IS", "req.g205-b-outside", "is not a violation",
  conditions=[("STATE", "contact with a tipped-over opponent ROBOT")], rows=["ach.robot-tipped-over"],
  object=["req.g205-b-outside", "req.g205-b-inside"])
S("st.g205-3", "G205", rq("G205", "FIRST Robotics Competition can be a full-contact competition"), "IS", "req.g205-a",
  "examples and advice", scope="OUT_NOT_A_RULE")

G206_TIERS = (tier(give(TECH_FOUL), give(YELLOW)),
              tier(give(TECH_FOUL), give(RED_CARD), if_any=(Trigger.CONTINUOUS, Trigger.OPPONENT_CANNOT_DRIVE)))
G206 = (req("req.g206-attach", "Don't tip or entangle: attach to", (G["G206"],), ROBOT,
            conditions=(touches(ROBOT, (opp(ROBOT),)),), allowance=(Allowance.UNINTENDED,), tiers=G206_TIERS),
        req("req.g206-tip", "Don't tip or entangle: tip", (G["G206"],), ROBOT,
            demands=(Causes(change=opp(TIPPED), within=(), prevents=False),), allowance=(Allowance.UNINTENDED,),
            tiers=G206_TIERS),
        req("req.g206-entangle", "Don't tip or entangle: entangle with", (G["G206"],), ROBOT,
            conditions=(touches(ROBOT, (opp(ROBOT),)),), allowance=(Allowance.UNINTENDED,), tiers=G206_TIERS))
_g206 = rq("G206", "A ROBOT may not deliberately, as perceived by a REFEREE, attach to, tip, or entangle with an opponent ROBOT.")
_g206_cost = rq("G206", "Violation: TECH FOUL and YELLOW CARD.", "TECH FOUL and RED CARD.")
for _n, _d, _rows in (("attach", "JUDGED", ["req.g206-attach"]), ("tip", "EFFECT", ["req.g206-tip"]),
                      ("entangle", "JUDGED", ["req.g206-entangle"])):
    S(f"st.g206-{_n}", "G206", _g206, "MUST_NOT", "thing.robot", _n, demand=[_d], when=PLAY_WHEN,
      object=["thing.robot:OPPONENT"] + (["ach.robot-tipped-over:OPPONENT"] if _n == "tip" else []),
      conditions=[("CONTACT", "an opponent ROBOT")] if _d == "JUDGED" else [],
      exceptions=[("EXCUSED", "deliberately, as perceived by a REFEREE")], consequence=("STATED", _g206_cost),
      rows=_rows)
S("st.g206-2", "G206", rq("G206", "Examples of violations of this rule include"), "IS", "req.g206-tip", "examples",
  scope="OUT_NOT_A_RULE")
G204_206 = Exclusive(id="exclusive.g204-g206", label="G204, G205, and G206 are mutually exclusive", sources=(G["G203"],),
                     rules=(G204, G205A, *G205B, *G206))
S("st.g203-3", "G203", rq("G203", "Note, G204, G205, and G206 are mutually exclusive."), "IS", "exclusive.g204-g206",
  "only the most punitive penalty", rows=["exclusive.g204-g206"], object=["req.g204", "req.g205-a"])

G207 = req("req.g207", "Right of way", (G["G207"],), ROBOT, demands=(touches(ROBOT, (opp(ROBOT),)),),
           conditions=(inzone(ROBOT, ZoneTest.PARTLY_IN, opp(LOADING_ZONE), opp(COMMUNITY)),),
           tiers=(tier(give(FOUL)),))
S("st.g207-1", "G207", rq("G207", "A ROBOT with any part of itself", "regardless of who initiates contact."),
  "MUST_NOT", "thing.robot", "contact", demand=["CONTACT"], when=PLAY_WHEN,
  object=["thing.robot:OPPONENT", "zone.loading-zone:OPPONENT", "zone.community:OPPONENT"],
  conditions=[("PLACE", "any part of itself in their opponent’s LOADING ZONE or COMMUNITY")],
  consequence=("STATED", "Violation: FOUL per instance."), rows=["req.g207"])
S("st.g207-2", "G207", rq("G207", "Teams should take note"), "IS", "req.g207", "advice", scope="OUT_NOT_A_RULE")

OUT_OF_COMMUNITY = state("ach.bumpers-not-intersecting-community", "BUMPERS not intersecting its COMMUNITY",
                         (G["G208"],), Actor.ROBOT, inzone(BUMPERS, ZoneTest.NOT_IN, own(COMMUNITY)))
G208 = req("req.g208", "Don't climb on each other unless in the COMMUNITY", (G["G208"],), ROBOT,
           demands=(touches(ROBOT, (own(OUT_OF_COMMUNITY),), support=Support.ALL),), involves=(own(ROBOT),),
           tiers=(tier(give(TECH_FOUL)),))
S("st.g208-1", "G208", rq("G208", "A ROBOT may not be fully supported by a partner ROBOT",
                          "unless the partner’s BUMPERS intersect its COMMUNITY."), "MUST_NOT", "thing.robot",
  "be fully supported by", demand=["SUPPORT"], when=PLAY_WHEN,
  object=["ach.bumpers-not-intersecting-community:OWN", "zone.community:OWN"],
  exceptions=[("ELSEWHERE", "unless the partner’s BUMPERS intersect its COMMUNITY")],
  consequence=("STATED", "Violation: TECH FOUL per instance."),
  rows=["req.g208", "ach.bumpers-not-intersecting-community"])

TOUCH_OWN_CS = state("ach.contacting-own-cs", "contacting its CHARGE STATION", (G["G209"],), Actor.ROBOT,
                     touches(ROBOT, (own(CHARGE_STATION),)))
G209_CONTACT = state("ach.g209-protected-contacting-cs",
                     "contacting its CHARGE STATION, not partially in its opponent's LOADING ZONE", (G["G209"],),
                     Actor.ROBOT, instate(TOUCH_OWN_CS), inzone(ROBOT, ZoneTest.NOT_IN, opp(LOADING_ZONE)))
G209_HELD = state("ach.supported-by-partner-on-cs", "supported by a partner contacting its CHARGE STATION",
                  (G["G209"],), Actor.ROBOT, touches(ROBOT, (own(TOUCH_OWN_CS),), support=Support.SOME))
# Violation of G209 (and of G304 in the ENDGAME): considered DOCKED, and all DOCKED ROBOTS at the end ENGAGED.
# READING G209/G304: "any partners it's supporting" read as partners supported by a ROBOT contacting its CHARGE
# STATION when the violation occurred.
CS_RECEIVERS = (
    Deem(award=CS_AWARDS[2], whom=Whom.OPPONENT_ALLIANCE, among=Blank.NOT_APPLICABLE,
         at_violation=(touches(ROBOT, (own(CHARGE_STATION),), who=Tested.RECEIVER),), regardless=False),
    Deem(award=CS_AWARDS[2], whom=Whom.OPPONENT_ALLIANCE, among=Blank.NOT_APPLICABLE,
         at_violation=(touches(ROBOT, (own(TOUCH_OWN_CS),), who=Tested.RECEIVER, support=Support.SOME),),
         regardless=False),
    Deem(award=CS_AWARDS[3], whom=Whom.OPPONENT_ALLIANCE, among=DOCKED_ONLY, at_violation=(), regardless=False))
G209 = req("req.g209", "During the ENDGAME, don't touch ROBOTS touching their CHARGE STATION", (G["G209"],), ROBOT,
           demands=(touches(ROBOT, (opp(G209_CONTACT), opp(G209_HELD)), via=(GAME_PIECE,)),), when=(ENDGAME,),
           tiers=(tier(Deem(award=CS_AWARDS[2], whom=Whom.AFFECTED_OPPONENT_ROBOTS, among=Blank.NOT_APPLICABLE,
                            at_violation=(), regardless=False), *CS_RECEIVERS, combine=Combine.ADD),))
CS_TELEOP_CAP = Cap(id="cap.charge-station-teleop-robot", label="DOCKED or ENGAGED: one per ROBOT",
                    sources=(T6_2, G["G209"]), over=(CS_AWARDS[2], CS_AWARDS[3]), per=CapScope.EACH_ROBOT,
                    most=Count(1))
S("st.g209-1", "G209", rq("G209", "During the ENDGAME, a ROBOT may not contact", "regardless of who initiates contact."),
  "MUST_NOT", "thing.robot", "contact", demand=["CONTACT"], when=["period.endgame"],
  object=["ach.g209-protected-contacting-cs:OPPONENT", "ach.supported-by-partner-on-cs:OPPONENT", "thing.game-piece"],
  consequence=("STATED", rq("G209", "Violation: The contacted opponent ROBOT")),
  rows=["req.g209", "ach.contacting-own-cs", "ach.g209-protected-contacting-cs", "ach.supported-by-partner-on-cs"])
S("st.g209-2", "G209", rq("G209", "A ROBOT in contact with its CHARGE STATION and partially in its opponent’s LOADING ZONE",
                          "is not protected by this rule."), "IS", "ach.g209-protected-contacting-cs", "not protected",
  holds="WHILE", conditions=[("PLACE", "partially in its opponent’s LOADING ZONE")],
  rows=["ach.g209-protected-contacting-cs"])
S("st.g209-3", "G209", rq("G209", "Violation: The contacted opponent ROBOT", "are considered ENGAGED."), "IS", "req.g209",
  "considered DOCKED / ENGAGED", object=["award.docked-teleop", "award.engaged-teleop", "ach.docked-not-engaged"],
  rows=["req.g209", "cap.charge-station-teleop-robot"])

# ---- 7.3 FIELD Interaction
ARENA_DEFORMED = state("ach.arena-element-deformed", "ARENA element deformed", (G["G301"],), Actor.ELEMENT,
                       involves=(ARENA,), nature=Nature.EVENT)
ARENA_DAMAGED = state("ach.arena-element-damaged", "ARENA element damaged", (G["G301"],), Actor.ELEMENT,
                      involves=(ARENA,), nature=Nature.EVENT)
PIECES = (CONE, CUBE)
G301_EXCL_C = PIECES + (own(DS_LOOP_TAPE), own(DS_OUTLET), own(DS_ETHERNET))


def g301_tiers(robot: bool) -> tuple:
    t = (tier(give(MATCH_HELD), at=(Stage.MATCH_START,)), tier(give(TECH_FOUL), at=(Stage.WHOLE_MATCH,)),
         tier(give(YELLOW), at=(Stage.WHOLE_MATCH,), if_any=(Trigger.REPEATED, Trigger.LONGER_THAN_MOMENTARY),
              combine=Combine.ADD))
    if robot:
        t += (tier(give(DISABLED), if_any=(Trigger.OTHER_STATED,), combine=Combine.ADD,
                   stated="the Head REFEREE determines that further damage is likely to occur"),)
    return t


G301 = []
_g301_items = (("a", "grabbing", "JUDGED", PIECES), ("b", "grasping", "JUDGED", PIECES),
               ("c", "attaching to", "JUDGED", G301_EXCL_C), ("d", "deforming", "EFFECT", PIECES),
               ("e", "becoming entangled with", "JUDGED", ()), ("f", "suspending from", "SUPPORT", ()),
               ("g", "damaging", "EFFECT", ()))
for _who, _actor in (("robot", ROBOT), ("console", OPERATOR_CONSOLE)):
    for _n, _act, _kind, _excl in _g301_items:
        _dem, _cond = (), ()
        if _kind == "JUDGED":
            _cond = (touches(_actor, (ARENA,), excludes=_excl),)
        elif _kind == "SUPPORT":
            _dem = (touches(_actor, (ARENA,), support=Support.HANGING),)
        else:
            _dem = (Causes(change=ARENA_DEFORMED if _n == "d" else ARENA_DAMAGED, within=(), prevents=False),)
        G301.append(req(f"req.g301-{_n}-{_who}", f"Be careful what you interact with: {_act} ({_who})", (G["G301"],),
                        _actor, demands=_dem, conditions=_cond, excludes=_excl if _kind != "JUDGED" else (),
                        involves=(ARENA,), when=(Stage.MATCH_START, Stage.WHOLE_MATCH),
                        tiers=g301_tiers(_who == "robot")))
_g301_lead = rq("G301", "ROBOTS and OPERATOR CONSOLES are prohibited from the following actions",
                "Items A-D exclude GAME PIECES.")
_g301_cost = rq("G301", "Violation: MATCH won’t start until the situation is corrected.", "will be DISABLED.")
for _n, _act, _kind, _excl in _g301_items:
    _item = rq("G301", f"{_n.upper()}. {_act}", "," if _n != "g" else ".")
    _rows = [f"req.g301-{_n}-robot", f"req.g301-{_n}-console"] + (["pen.match-held"] if _n == "a" else [])
    if _n == "d":
        _rows.append("ach.arena-element-deformed")
    if _n == "g":
        _rows.append("ach.arena-element-damaged")
    S(f"st.g301-{_n}-1", "G301", _g301_lead + " ... " + _item, "MUST_NOT", "thing.robot", _act, item=_n.upper(),
      demand=[_kind], when=["MATCH_START", "WHOLE_MATCH"], object=["thing.arena"],
      conditions=[("CONTACT", "interaction with ARENA elements")] if _kind == "JUDGED" else [],
      exceptions=[("LEFT_OUT", "Items A-D exclude GAME PIECES")] if _n in "abcd" else [],
      consequence=("STATED", _g301_cost), rows=_rows)
S("st.g301-c-2", "G301", rq("G301", "(including the use of a vacuum", "into the OPERATOR CONSOLE)"), "IS",
  "req.g301-c-robot", "including / excluding", item="C",
  object=["thing.carpet", "thing.driver-station-hook-and-loop:OWN", "thing.driver-station-power-outlet:OWN",
          "thing.driver-station-ethernet-cable:OWN"],
  exceptions=[("LEFT_OUT", "excluding use of the DRIVER STATION hook-and-loop tape, plugging in to the provided power "
                           "outlet, and plugging the provided Ethernet cable into the OPERATOR CONSOLE")],
  rows=["req.g301-c-robot", "req.g301-c-console"])
S("st.g301-2", "G301", rq("G301", "Corrective action (such as eliminating sharp edges", "in subsequent MATCHES."), "IS",
  "req.g301-a-robot", "subsequent MATCHES", scope="OUT_EVENT")
S("st.g301-3", "G301", rq("G301", "GAME PIECES are expected to undergo a reasonable amount of wear",
                          "are violations of this rule."), "IS", "ach.arena-element-damaged", "violations",
  object=["thing.game-piece"], rows=["req.g301-g-robot", "req.g301-g-console"])

HALF = zone("zone.alliance-side", "ALLIANCE's side of the FIELD (its ALLIANCE WALL to the CENTER LINE)", (G["G302"],),
            Belonging.EACH_ALLIANCE, 1, Unbounded.UNBOUNDED, Blank.NOT_STATED, (FIELD,), term=Blank.NOT_STATED)
G302 = req("req.g302", "Stay on your side before TELEOP", (G["G302"],), ROBOT, involves=(opp(HALF),),
           demands=(inzone(ROBOT, ZoneTest.PARTLY_IN, opp(HALF)),), when=BEFORE_TELEOP,
           tiers=(tier(give(FOUL)), tier(give(TECH_FOUL), if_any=(touches(ROBOT, (opp(ROBOT),)),)),
                  tier(Deem(award=CS_AWARDS[1], whom=Whom.OPPONENT_ALLIANCE, among=Blank.NOT_APPLICABLE,
                            at_violation=(), regardless=False),
                       if_any=(touches(ROBOT, (opp(CHARGE_STATION),)),), combine=Combine.ADD)))
S("st.g302-1", "G302", rq("G302", "Before TELEOP, a ROBOT may not intersect the infinite vertical volume",
                          "CENTER LINE of the FIELD."), "MUST_NOT", "thing.robot", "intersect", demand=["PLACE"],
  when=["period.auto", "period.auto-teleop-delay"], object=["zone.alliance-side:OPPONENT"],
  consequence=("STATED", rq("G302", "Violation: FOUL.", "at the end of AUTO.")),
  rows=["req.g302", "zone.alliance-side"])
S("st.g302-2", "G302", rq("G302", "If an ALLIANCE uses a GAME PIECE to prevent motion of the CHARGE STATION"), "IS",
  "req.g302", "G402 may also apply", scope="OUT_NOT_A_RULE")

PIECE_MOVED = state("ach.piece-moved-from-starting-location", "GAME PIECE moved from its starting location",
                    (G["G303"],), Actor.PIECE, involves=(GAME_PIECE,), nature=Nature.EVENT)
G303 = req("req.g303", "Do not interfere with opponent GAME PIECES before TELEOP", (G["G303"],), ROBOT,
           demands=(Causes(change=PIECE_MOVED, within=(opp(STAGING_MARK),), prevents=False),), when=BEFORE_TELEOP,
           tiers=(tier(give(TECH_FOUL, Times.PER_ITEM)),))
S("st.g303-1", "G303", rq("G303", "Before TELEOP, a ROBOT action may not cause GAME PIECES staged",
                          "from their starting locations."), "MUST_NOT", "thing.robot", "cause to move",
  demand=["EFFECT"], when=["period.auto", "period.auto-teleop-delay"], object=["thing.staging-mark:OPPONENT"],
  consequence=("STATED", "Violation: TECH FOUL per moved GAME PIECE"),
  rows=["req.g303", "ach.piece-moved-from-starting-location"])

CS_MOVES = state("ach.charge-station-moves", "CHARGE STATION movement", (G["G304"],), Actor.ELEMENT,
                 involves=(CHARGE_STATION,), nature=Nature.EVENT)
G304_MOMENTARY = state("ach.g304-momentary-minimal", "MOMENTARY ROBOT action resulting in minimal CHARGE STATION movement",
                       (G["G304"],), Actor.ROBOT, touches(ROBOT, (opp(CHARGE_STATION),), via=(GAME_PIECE,)))
G304_FORCED = state("ach.g304-forced-onto-opponent-cs", "forced to contact the opponent CHARGE STATION by an opponent",
                    (G["G304"],), Actor.ROBOT, touches(ROBOT, (opp(CHARGE_STATION),)),
                    touches(ROBOT, (opp(ROBOT),), via=(GAME_PIECE, anyc(ROBOT))))
G304_DEEMS = tier(*CS_RECEIVERS, at=(ENDGAME,), combine=Combine.ADD)
G304 = [req(f"req.g304-{n}", f"Don't {n} movement of the opponent's CHARGE STATION", (G["G304"],), ROBOT,
            involves=(opp(CHARGE_STATION),), demands=(Causes(change=opp(CS_MOVES), within=(), prevents=p),),
            conditions=(instate(G304_MOMENTARY, False), instate(G304_FORCED, False)),
            tiers=(tier(give(FOUL)), G304_DEEMS))
        for n, p in (("cause", False), ("prevent", True))]
_g304_cost = rq("G304", "Violation: FOUL per instance.")
for _n in ("cause", "prevent"):
    S(f"st.g304-{_n}", "G304", rq("G304", "ROBOTS, either directly or transitively through a GAME PIECE, may not cause or prevent",
                                  "the opponent CHARGE STATION."), "MUST_NOT", "thing.robot", _n + " the movement",
      demand=["EFFECT"], when=PLAY_WHEN, object=["ach.charge-station-moves:OPPONENT"],
      exceptions=[("ELSEWHERE", "A. ... MOMENTARY ROBOT action resulting in minimal CHARGE STATION movement"),
                  ("ELSEWHERE", "B. a ROBOT forced to contact an opponent’s CHARGE STATION")],
      consequence=("STATED", _g304_cost), rows=[f"req.g304-{_n}"] + (["ach.charge-station-moves"] if _n == "cause" else []))
S("st.g304-a-1", "G304", rq("G304", "A. movement, or prevention of movement, of an opponent CHARGE STATION",
                            "minimal CHARGE STATION movement"), "IS", "ach.g304-momentary-minimal", "exception", item="A",
  holds="WHILE", conditions=[("CONTACT", "an opponent CHARGE STATION ... ROBOT action")],
  rows=["ach.g304-momentary-minimal"], object=["req.g304-cause", "req.g304-prevent"])
S("st.g304-b-1", "G304", rq("G304", "B. a ROBOT forced to contact an opponent’s CHARGE STATION",
                            "either intentionally or accidentally)."), "IS", "ach.g304-forced-onto-opponent-cs",
  "exception", item="B", holds="WHILE",
  conditions=[("CONTACT", "contact an opponent’s CHARGE STATION"),
              ("CONTACT", "because of contact by an opponent ROBOT, either directly or transitively through a GAME "
                          "PIECE or other ROBOT")], rows=["ach.g304-forced-onto-opponent-cs"])
S("st.g304-2", "G304", rq("G304", "During the ENDGAME, any ROBOTS contacting their CHARGE STATION",
                          "are considered ENGAGED."), "IS", "req.g304-cause", "considered DOCKED / ENGAGED",
  when=["period.endgame"], object=["award.docked-teleop", "award.engaged-teleop"],
  rows=["req.g304-cause", "req.g304-prevent"])

TEAM = thing("thing.team", "team (its members, ROBOT and OPERATOR CONSOLE)", (G["G305"],), ThingKind.GROUPING,
             Belonging.EACH_TEAM, Blank.NOT_APPLICABLE, members=(TEAM_MEMBERS, ROBOT, OPERATOR_CONSOLE))
SENSORS_INTERFERED = state("ach.scoring-hardware-interfered", "automated scoring hardware interfered with",
                           (G["G305"],), Actor.ELEMENT, involves=(FMS_SENSORS,), nature=Nature.EVENT)
G305 = req("req.g305", "Don't trick the sensors", (G["G305"],), TEAM,
           demands=(Causes(change=SENSORS_INTERFERED, within=(), prevents=False),), when=(Stage.ALWAYS,),
           tiers=(tier(give(RED_CARD, whom=Whom.VIOLATING_ALLIANCE)),))
S("st.g305-1", "G305", rq("G305", "Teams may not interfere with automated scoring hardware."), "MUST_NOT", "thing.team",
  "interfere", demand=["EFFECT"], when=["ALWAYS"], object=["thing.fms-sensors"],
  consequence=("STATED", "Violation: RED CARD for the ALLIANCE"),
  rows=["req.g305", "thing.team", "ach.scoring-hardware-interfered"])

CS_INTERIOR = zone("zone.charge-station-interior", "volume inside the CHARGE STATION (its ramps and top surface)",
                   (G["G306"],), Belonging.EACH_ALLIANCE, 1, Blank.NOT_STATED, Blank.NOT_APPLICABLE, (CHARGE_STATION,),
                   term=Blank.NOT_STATED)
G306 = req("req.g306", "Don't jam the CHARGE STATION", (G["G306"],), ROBOT,
           demands=(inzone(ROBOT, ZoneTest.PARTLY_IN, anyc(CS_INTERIOR)),), allowance=(Allowance.UNINTENDED,),
           tiers=(tier(give(RED_CARD)),))
S("st.g306-1", "G306", rq("G306", "A ROBOT may not place any part of itself inside the CHARGE STATION assembly",
                          "inhibit CHARGE STATION functionality."), "MUST_NOT", "thing.robot", "place inside",
  demand=["PLACE"], when=PLAY_WHEN, object=["zone.charge-station-interior:ANY"],
  exceptions=[("EXCUSED", "in an attempt to inhibit CHARGE STATION functionality")],
  consequence=("STATED", "Violation: RED CARD"), rows=["req.g306", "zone.charge-station-interior"])

# ---- 7.4 GAME PIECES
PIECE_LEFT_FIELD = state("ach.piece-left-field", "GAME PIECE left the FIELD", (G["G401"], S6_7), Actor.PIECE,
                         involves=(GAME_PIECE, FIELD), nature=Nature.EVENT)
G401 = req("req.g401", "Keep GAME PIECES in bounds", (G["G401"], S6_7), ROBOT,
           demands=(Causes(change=PIECE_LEFT_FIELD, within=(), prevents=False),), allowance=(Allowance.UNINTENDED,),
           tiers=(tier(give(FOUL, Times.PER_ITEM)),))
S("st.g401-1", "G401", rq("G401", "ROBOTS may not intentionally eject GAME PIECES from the FIELD", "or other ROBOT)."),
  "MUST_NOT", "thing.robot", "eject", demand=["EFFECT"], when=PLAY_WHEN, object=["thing.field"],
  exceptions=[("EXCUSED", "intentionally")], consequence=("STATED", "Violation: FOUL per GAME PIECE."),
  rows=["req.g401", "ach.piece-left-field"])
S("st.6.7-3", "6.7", para("Note that ROBOTS may not deliberately cause GAME PIECES to leave the FIELD")[1], "MUST_NOT",
  "thing.robot", "cause to leave", demand=["EFFECT"], when=PLAY_WHEN, exceptions=[("EXCUSED", "deliberately")],
  consequence=("ELSEWHERE", "G401"), rows=["req.g401"], object=["ach.piece-left-field"])
FIELD_STAFF = thing("thing.field-staff", "FIELD STAFF", (S6_7, gloss("FIELD STAFF")), ThingKind.PERSON, Belonging.SHARED,
                    Blank.NOT_STATED, term="FIELD STAFF")
PUT_BACK = Route(id="route.piece-put-back", label="GAME PIECES that leave the FIELD are placed back", sources=(S6_7,),
                 pieces=(PIECE_LEFT_FIELD,), from_place=OUTSIDE_FIELD, to_place=FIELD, through=(), moved_by=FIELD_STAFF,
                 during=PLAY, takes=Blank.NOT_STATED)
S("st.6.7-4", "6.7", para("GAME PIECES that leave the FIELD are placed back")[1], "IS", "route.piece-put-back",
  "placed back", object=["ach.piece-left-field"], rows=["route.piece-put-back", "thing.field-staff"])

G402 = req("req.g402", "GAME PIECES: use as directed", (G["G402"],), ROBOT, conditions=(touches(ROBOT, (GAME_PIECE,)),),
           allowance=(Allowance.UNINTENDED,), tiers=(tier(give(TECH_FOUL, Times.PER_ITEM)),))
S("st.g402-1", "G402", rq("G402", "ROBOTS may not deliberately use GAME PIECES", "associated with FIELD elements."),
  "MUST_NOT", "thing.robot", "use GAME PIECES to ease or amplify challenges", demand=["JUDGED"], when=PLAY_WHEN,
  conditions=[("CONTACT", "GAME PIECES")], exceptions=[("EXCUSED", "deliberately ... in an attempt to")],
  object=["thing.game-piece"], consequence=("STATED", "Violation: TECH FOUL per GAME PIECE."), rows=["req.g402"])
S("st.g402-2", "G402", rq("G402", "Examples include, but are not limited to:"), "IS", "req.g402", "examples",
  scope="OUT_NOT_A_RULE")

OUTSIDE_LZ_COMM = inzone(ROBOT, ZoneTest.NOT_IN, own(LOADING_ZONE), own(COMMUNITY))
G403 = lim("limit.g403", "1 GAME PIECE at a time (except in LOADING ZONE and COMMUNITY)", (G["G403"],), CONTROLLED,
           Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,), conditions=(OUTSIDE_LZ_COMM,),
           tiers=(tier(give(FOUL, Times.PER_ITEM_OVER_LIMIT)),
                  tier(give(YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.CONTINUOUS), combine=Combine.ADD)))
G403_THREE = lim("limit.g403-three", "egregious: simultaneous CONTROL of 3 GAME PIECES", (G["G403"],), CONTROLLED,
                 Measure.COUNT, most=Count(2), per=(Per.EACH_ROBOT,), conditions=(OUTSIDE_LZ_COMM,),
                 tiers=(tier(give(YELLOW)),))
S("st.g403-1", "G403", rq("G403", "ROBOTS completely outside their LOADING ZONE or COMMUNITY", "through other objects."),
  "MUST", "ach.piece-controlled", "have CONTROL of", measure="COUNT", number=num(None, "1", "items"), when=PLAY_WHEN,
  conditions=[("PLACE", "completely outside their LOADING ZONE or COMMUNITY")],
  object=["zone.loading-zone:OWN", "zone.community:OWN"],
  consequence=("STATED", "Violation: FOUL per additional GAME PIECES. If egregious, YELLOW CARD."), rows=["limit.g403"])
S("st.g403-2", "G403", rq("G403", "A ROBOT is in CONTROL of a GAME PIECE if:", "or in a preferred direction"), "IS",
  "ach.piece-controlled", "is in CONTROL", holds="WHILE",
  conditions=[("SUPPORT", "the GAME PIECE is fully supported by the ROBOT", "A"),
              ("STATE", "the ROBOT is intentionally moving a GAME PIECE to a desired location or in a preferred "
                        "direction", "B")],
  rows=["ach.piece-controlled", "ach.piece-moved-intentionally"])
S("st.control-1", "CONTROL", gquote("CONTROL"), "IS", "ach.piece-controlled", "is in CONTROL", holds="WHILE",
  conditions=[("SUPPORT", "the GAME PIECE is fully supported by the ROBOT", "A"),
              ("STATE", "the ROBOT is intentionally moving a GAME PIECE", "B")],
  rows=["ach.piece-controlled", "ach.piece-moved-intentionally"])
S("st.g403-3", "G403", rq("G403", "Moving a GAME PIECE to access an area of the FIELD", "in a preferred direction."), "IS",
  "ach.piece-moved-intentionally", "is not considered", holds="WHILE",
  conditions=[("CONTACT", "a GAME PIECE (moved by the ROBOT)")], rows=["ach.piece-moved-intentionally"])
S("st.g403-4", "G403", rq("G403", "a. simultaneous CONTROL of 3 GAME PIECES"), "MUST", "ach.piece-controlled",
  "egregious", measure="COUNT", number=num(None, "2", "items"), when=PLAY_WHEN,
  conditions=[("PLACE", "completely outside their LOADING ZONE or COMMUNITY")],
  consequence=("STATED", "If egregious, YELLOW CARD."), rows=["limit.g403-three"])
S("st.g403-5", "G403", rq("G403", "b. continuous control of 2 or more GAME PIECES"), "IS", "limit.g403", "egregious",
  rows=["Trigger.CONTINUOUS"])
# READING G403-c: "frequent ... (an approximate count ... more than 3 times)" is an approximate example of
# "egregious": it stays with the EGREGIOUS trigger and the quote (patterns egregious).
S("st.g403-6", "G403", rq("G403", "c. frequent CONTROL of 2 or more GAME PIECES"), "IS", "limit.g403", "egregious",
  rows=["Trigger.EGREGIOUS"])

G404 = req("req.g404", "Launching GAME PIECES is only okay in the COMMUNITY", (G["G404"],), ROBOT,
           conditions=(touches(ROBOT, (GAME_PIECE,)), inzone(ROBOT, ZoneTest.NOT_IN, own(COMMUNITY))),
           tiers=(tier(give(TECH_FOUL, Times.PER_ITEM)),
                  tier(give(YELLOW), if_any=(Trigger.REPEATED,), combine=Combine.ADD, choice=True),
                  tier(give(RED_CARD), if_any=(Trigger.REPEATED,), combine=Combine.ADD, choice=True)))
S("st.g404-1", "G404", rq("G404", "A ROBOT may not launch GAME PIECES", "in its own COMMUNITY."), "MUST_NOT", "thing.robot",
  "launch", demand=["JUDGED"], when=PLAY_WHEN, object=["zone.community:OWN", "thing.game-piece"],
  conditions=[("CONTACT", "GAME PIECES"), ("PLACE", "unless any part of the ROBOT is in its own COMMUNITY")],
  consequence=("STATED", rq("G404", "Violation: TECH FOUL per GAME PIECE.", "YELLOW or RED CARDS.")), rows=["req.g404"])
S("st.g404-2", "G404", rq("G404", "A GAME PIECE is considered launched"), "IS", "req.g404", "launched", rows=["req.g404"])

NOT_SCORED = state("ach.piece-not-scored", "GAME PIECE not scored", (G["G405"],), Actor.PIECE,
                   instate(SCORED, False), involves=(GAME_PIECE,))
G405 = req("req.g405", "Don't mess with the opponents' GRIDS", (G["G405"],), ROBOT,
           demands=(Causes(change=opp(NOT_SCORED), within=(opp(NODE),), prevents=False),),
           tiers=(tier(give(FOUL)),
                  tier(Deem(award=SUSTAINABILITY_AWARD, whom=Whom.OPPONENT_ALLIANCE, among=Blank.NOT_APPLICABLE,
                            at_violation=(), regardless=False), combine=Combine.ADD)))
S("st.g405-1", "G405", rq("G405", "A ROBOT may not move a scored GAME PIECE from an opponent's NODE."), "MUST_NOT",
  "thing.robot", "move a scored GAME PIECE from", demand=["EFFECT"], when=PLAY_WHEN,
  object=["ach.piece-not-scored:OPPONENT", "thing.node:OPPONENT"],
  consequence=("STATED", rq("G405", "Violation: FOUL and opponents are awarded")),
  rows=["req.g405", "ach.piece-not-scored"])

# ---- 8.1 General (in scope: H109, H110, H111)
H = SRC
EVENT_ESCALATION = tier(give(YELLOW), if_any=(Trigger.LATER_OFFENSE,))   # "If subsequent violations ... during the event"
PIECE_TEMP_DEFORMED = state("ach.piece-temporarily-deformed", "GAME PIECE temporarily deformed (e.g. to pre-load)",
                            (H["H109"], H["H110"]), Actor.PIECE, involves=(GAME_PIECE,))
H109 = (req("req.h109-a", "Be careful what you interact with: climbing on or inside", (H["H109"],), TEAM_MEMBERS,
            conditions=(touches(TEAM_MEMBERS, (ARENA,)),), allowance=(Allowance.PERMITTED,), when=(Stage.ALWAYS,),
            tiers=(tier(give(VERBAL)), EVENT_ESCALATION)),
        req("req.h109-b", "Be careful what you interact with: hanging from", (H["H109"],), TEAM_MEMBERS,
            demands=(touches(TEAM_MEMBERS, (ARENA,), support=Support.HANGING),), when=(Stage.ALWAYS,),
            tiers=(tier(give(VERBAL)), EVENT_ESCALATION)),
        req("req.h109-c", "Be careful what you interact with: deforming", (H["H109"],), TEAM_MEMBERS,
            demands=(Causes(change=ARENA_DEFORMED, within=(), prevents=False),), excludes=(PIECE_TEMP_DEFORMED,),
            when=(Stage.ALWAYS,), tiers=(tier(give(VERBAL)), EVENT_ESCALATION)),
        req("req.h109-d", "Be careful what you interact with: damaging", (H["H109"],), TEAM_MEMBERS,
            demands=(Causes(change=ARENA_DAMAGED, within=(), prevents=False),), when=(Stage.ALWAYS,),
            tiers=(tier(give(VERBAL)), EVENT_ESCALATION)))
_h109_lead = rq("H109", "Team members are prohibited from the following actions", "with ARENA elements.")
_h109_cost = rq("H109", "Violation: Verbal warning.", "YELLOW CARD.")
for _n, _q, _d, _rows in (("a", "A. climbing on or inside (unless instructed by FIELD staff),", "JUDGED", ["req.h109-a"]),
                          ("b", "B. hanging from,", "SUPPORT", ["req.h109-b"]),
                          ("c", "C. deforming, and", "EFFECT", ["req.h109-c"]),
                          ("d", "D. damaging.", "EFFECT", ["req.h109-d"])):
    S(f"st.h109-{_n}-1", "H109", _h109_lead + " ... " + rq("H109", _q), "MUST_NOT", "thing.team-members",
      _q[3:].rstrip(",. and"), item=_n.upper(), demand=[_d], when=["ALWAYS"], object=["thing.arena"],
      conditions=[("CONTACT", "ARENA elements")] if _d == "JUDGED" else [],
      exceptions=[("EXCUSED", "unless instructed by FIELD staff")] if _n == "a" else
      ([("LEFT_OUT", "Temporary deformation of a GAME PIECE")] if _n == "c" else []),
      consequence=("STATED", _h109_cost),
      rows=_rows + (["thing.team-members", "thing.team-member", "pen.verbal-warning"] if _n == "a" else []) +
      (["ach.piece-temporarily-deformed"] if _n == "c" else []))
PIECE_MODIFIED = state("ach.piece-modified", "GAME PIECE modified", (H["H110"],), Actor.PIECE, involves=(GAME_PIECE,),
                       nature=Nature.EVENT)
H110 = req("req.h110", "Don't mess with GAME PIECES", (H["H110"],), TEAM,
           demands=(Causes(change=PIECE_MODIFIED, within=(), prevents=False),), excludes=(PIECE_TEMP_DEFORMED,),
           when=(Stage.ALWAYS,), tiers=(tier(give(VERBAL)), EVENT_ESCALATION))
S("st.h110-1", "H110", rq("H110", "Teams may not modify GAME PIECES in any way.", "is an exception to this rule."),
  "MUST_NOT", "thing.team", "modify", demand=["EFFECT"], when=["ALWAYS"], object=["ach.piece-temporarily-deformed"],
  exceptions=[("LEFT_OUT", "Temporary deformation (e.g.to pre-load a ROBOT)")],
  consequence=("STATED", rq("H110", "Violation: Verbal warning.", "YELLOW CARD.")),
  rows=["req.h110", "ach.piece-modified"])
S("st.h110-2", "H110", rq("H110", "Marking or standing on GAME PIECES are examples of violations."), "IS",
  "ach.piece-modified", "examples", rows=["ach.piece-modified"])
S("st.h110-3", "H110", rq("H110", "Egregious violations of H109 or H110"), "IS", "req.h110", "subject to H201",
  scope="OUT_NOT_A_RULE")
H111 = req("req.h111", "Don't violate rules for Ranking Points", (H["H111"],), TEAM, involves=(opp(ROBOT),),
           when=(Stage.WHOLE_MATCH,),
           tiers=(tier(give(YELLOW)),
                  tier(Cancel(achievements=(SUSTAINABILITY, ACTIVATION), whom=Whom.VIOLATING_ALLIANCE,
                              which=CancelScope.WHOLE_MATCH), combine=Combine.ADD)))
S("st.h111-1", "H111", rq("H111", "A Team or ALLIANCE may not collude with their OPPONENT", "a Ranking Point."),
  "MUST_NOT", "thing.team", "collude", demand=["JUDGED"], when=["WHOLE_MATCH"],
  consequence=("STATED", rq("H111", "Violation: YELLOW CARD, and ALLIANCES are ineligible")),
  rows=["req.h111"], object=["ach.sustainability-bonus", "ach.activation-bonus"])
S("st.h111-2", "H111", rq("H111", "For example, if Team A on the blue ALLIANCE"), "IS", "req.h111", "example",
  scope="OUT_NOT_A_RULE")

# ---- 8.2 H201: cards for egregious acts and for later violations of any rule
CARD_CHOICE = (tier(give(YELLOW), choice=True), tier(give(RED_CARD), choice=True))
H201_REQ = req("req.h201", "Egregious behavior beyond what is listed in the rules", (H["H201"],), TEAM,
               when=(Stage.ALWAYS,), tiers=CARD_CHOICE)
H201_COST = CostOnRules(id="cost.h201", label="YELLOW or RED CARD for egregious or subsequent violations of any rule",
                        sources=(H["H201"],), rules=(),
                        consequences=(tier(give(YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.LATER_OFFENSE),
                                           combine=Combine.ADD, choice=True),
                                      tier(give(RED_CARD), if_any=(Trigger.EGREGIOUS, Trigger.LATER_OFFENSE),
                                           combine=Combine.ADD, choice=True)))
S("st.h201-1", "H201", rq("H201", "Egregious behavior beyond what is listed in the rules", "during the event is prohibited."),
  "MUST_NOT", "thing.team", "egregious behavior", demand=["JUDGED"], when=["ALWAYS"],
  consequence=("STATED", "Violation: The Head REFEREE may assign a YELLOW or a RED CARD."),
  rows=["req.h201", "cost.h201"])
S("st.h201-2", "H201", rq("H201", "In addition to rule violations explicitly listed in this manual",
                          "at any time during the event."), "IS", "cost.h201", "may assign",
  consequence=("STATED", "Violation: The Head REFEREE may assign a YELLOW or a RED CARD."), rows=["cost.h201"])
S("st.h201-3", "H201", rq("H201", "This includes violations of the event rules", "for additional detail."), "IS",
  "cost.h201", "event rules", scope="OUT_EVENT")
# Box d (a number on the same amount as G202, with a cost of its own): a second Limit (patterns same).
H201_PIN = lim("limit.h201-pin", "PINNING in excess of 15 seconds: YELLOW or RED CARD", (H["H201"],), PIN,
               Measure.DURATION, most=Duration(15), tiers=CARD_CHOICE)
S("st.h201-d-1", "H201", rq("H201", "There are certain behaviors that automatically result in a YELLOW or RED CARD",
                            "the list below:") + " ... " + rq("H201", "d. PINNING in excess of 15 seconds,"), "MUST",
  "ach.pin", "PIN", item="d", measure="DURATION", number=num(None, "15", "s"), when=PLAY_WHEN,
  consequence=("STATED", "automatically result in a YELLOW or RED CARD"), rows=["limit.h201-pin"])
POST_MATCH = Period(id="period.post-match-window", label="3-second window after a MATCH", sources=(H["H201"],),
                    kind=PeriodKind.WINDOW, start=Instant(153), end=Instant(156), control=Blank.NOT_APPLICABLE)
H201_E = req("req.h201-e", "exploiting the 3-second window after a MATCH to avoid rule violations", (H["H201"],), ROBOT,
             when=(POST_MATCH,), tiers=CARD_CHOICE)
S("st.h201-e-1", "H201", rq("H201", "e. exploiting the 3-second window after a MATCH", "on their CHARGE STATION),"),
  "MUST_NOT", "thing.robot", "exploit", item="e", demand=["JUDGED"], when=["period.post-match-window"],
  consequence=("STATED", "automatically result in a YELLOW or RED CARD"),
  rows=["req.h201-e", "period.post-match-window"])
H201_F = req("req.h201-f", "moving a scored GAME PIECE from an opponent's complete set of GRIDS", (H["H201"],), ROBOT, demands=(Causes(change=opp(NOT_SCORED), within=(opp(NODE),), prevents=False),),
             conditions=(instate(opp(GRIDS_COMPLETE)),), tiers=CARD_CHOICE)
S("st.h201-f-1", "H201", rq("H201", "f. moving a scored GAME PIECE from an opponent’s complete set of GRIDS."), "MUST_NOT",
  "thing.robot", "move a scored GAME PIECE from", item="f", demand=["EFFECT"], when=PLAY_WHEN,
  object=["ach.piece-not-scored:OPPONENT", "thing.node:OPPONENT", "ach.grids-complete:OPPONENT"],
  conditions=[("STATE", "an opponent’s complete set of GRIDS")],
  consequence=("STATED", "automatically result in a YELLOW or RED CARD"), rows=["req.h201-f"])
S("st.h201-4", "H201", rq("H201", "The intent of this rule is to provide the Head REFEREES", "highest priority.") + " ... " +
  rq("H201", "a. inappropriate behavior as outlined", "behaviors listed in the blue box in H103,"), "IS", "", "conduct",
  scope="OUT_EVENT")
S("st.h201-5", "H201", rq("H201", "The Head REFEREE may assign a YELLOW or RED CARD for a single instance"), "IS",
  "cost.h201", "may assign", rows=["cost.h201"])

# ---- 8.3 Before/After the MATCH (in scope: H302, H303, H307-H311)
# READING (amended, WP4): top NOT_STATED, not unbounded: the FIELD is "an approximately 26 ft. 3½ in. (~802 cm) by
# 54 ft. 3¼ in. (~1654 cm) carpeted area bound by and including the inward- and upward-facing surfaces of the
# guardrails ..." (5.1); the manual prints no height for it, where it calls the ALLIANCE AREA, COMMUNITY, LOADING
# ZONE and SUBSTATION AREA "infinitely tall" (5.2).
FIELD_SPACE = zone("zone.field", "space of the FIELD", (H["H302"], S5_1), Belonging.SHARED, 1, Blank.NOT_STATED,
                   Blank.NOT_APPLICABLE, (FIELD,), term="FIELD")
TETHER = thing("thing.tether", "tether (wired or wireless connection to energize or control the ROBOT)", (H["H302"],),
               ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, Blank.NOT_STATED)
H302 = req("req.h302", "Teams may not enable their ROBOTS on the FIELD", (H["H302"],), TEAM,
           demands=(touches(TETHER, (own(ROBOT),)),), conditions=(inzone(ROBOT, ZoneTest.PARTLY_IN, FIELD_SPACE),),
           when=(Stage.MATCH_START, Stage.WHOLE_MATCH, Stage.AFTER_MATCH), allowance=(Allowance.PERMITTED,),
           tiers=(tier(give(YELLOW)),))
S("st.h302-1", "H302", rq("H302", "Teams may not tether to the ROBOT while on the FIELD", "from the FTA or a REFEREE."),
  "MUST_NOT", "thing.team", "tether", demand=["CONTACT"], when=["MATCH_START", "WHOLE_MATCH", "AFTER_MATCH"],
  conditions=[("PLACE", "while on the FIELD")], object=["thing.robot:OWN"],
  exceptions=[("EXCUSED", "with the express permission from the FTA or a REFEREE")],
  consequence=("STATED", "Violation: YELLOW CARD"), rows=["req.h302", "thing.tether", "zone.field"])
S("st.h302-2", "H302", rq("H302", "Tethering includes any wired or wireless connection", "control elements on the ROBOT."),
  "IS", "thing.tether", "includes", rows=["thing.tether"])
S("st.h302-3", "H302", rq("H302", "Teams are encouraged to consider this rule", "after the conclusion of the MATCH.") +
  " ... " + rq("H302", "The safety of teams and volunteers"), "IS", "req.h302", "background", scope="OUT_NOT_A_RULE")

DT_EQUIPMENT = thing("thing.drive-team-equipment", "equipment brought to the ARENA and used by DRIVE TEAMS",
                     (H["H303"],), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, Blank.NOT_APPLICABLE)
POWER_SOURCE = thing("thing.equipment-power-source", "power source of team equipment", (H["H303"],),
                     ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, Blank.NOT_APPLICABLE)
SIGNALING = thing("thing.signaling-device", "signaling device", (H["H303"],), ThingKind.TEAM_EQUIPMENT,
                  Belonging.EACH_TEAM, Blank.NOT_STATED)
DECOR = thing("thing.decorative-item", "decorative item", (H["H303"],), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM,
              Blank.NOT_STATED)
DISABILITY = thing("thing.disability-equipment", "special clothing and/or equipment required due to a disability",
                   (H["H303"],), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, Blank.NOT_STATED)
STRATEGY = thing("thing.strategy-device", "device for planning, tracking, and communicating strategy", (H["H303"],),
                 ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, Blank.NOT_STATED)
RECORDER = thing("thing.recording-device", "device to record gameplay", (H["H303"],), ThingKind.TEAM_EQUIPMENT,
                 Belonging.EACH_TEAM, Blank.NOT_STATED)
PPE = thing("thing.ppe", "Personal Protective Equipment", (H["H303"],), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM,
            Blank.NOT_STATED)
POWER_SOURCE_IN = thing("thing.equipment-power-source-in-item", "power source of a signaling device or PPE",
                        (H["H303"],), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, Blank.NOT_APPLICABLE,
                        (SIGNALING, PPE))
NONPOWERED_SIGNAL = state("ach.signaling-device-non-powered", "non-powered signaling device", (H["H303"],), Actor.PART,
                          count(POWER_SOURCE_IN, (SIGNALING,), most=0), involves=(SIGNALING,),
                          judge=Judge.OFFICIALS)
NONPOWERED_PPE = state("ach.ppe-non-powered", "non-powered PPE", (H["H303"],), Actor.PART,
                       count(POWER_SOURCE_IN, (PPE,), most=0), involves=(PPE,))
# READING H303: "reasonable" and "used solely for ..." are qualities only officials judge: judged part states.
REASONABLE_DECOR = state("ach.decorative-item-reasonable", "reasonable decorative item", (H["H303"],), Actor.PART,
                         involves=(DECOR,))
STRATEGY_SOLELY = state("ach.strategy-device-solely", "used solely for planning, tracking and communicating strategy "
                        "within the same designated area", (H["H303"],), Actor.PART, involves=(STRATEGY,))
RECORDER_SOLELY = state("ach.recording-device-solely", "used solely to record gameplay", (H["H303"],), Actor.PART,
                        involves=(RECORDER,))
H303_TIERS = (tier(give(MATCH_HELD), at=(Stage.MATCH_START,)), tier(give(YELLOW), at=(Stage.WHOLE_MATCH,)))
H303_LIST = req("req.h303", "You can't bring/use anything you want", (H["H303"],), DRIVE_TEAM, must=Must.ONLY_THESE,
                among=(DT_EQUIPMENT,), involves=(own(OPERATOR_CONSOLE), own(NONPOWERED_SIGNAL), own(REASONABLE_DECOR),
                                                own(DISABILITY), own(STRATEGY_SOLELY), own(RECORDER_SOLELY),
                                                own(NONPOWERED_PPE)),
                when=(Stage.MATCH_START, Stage.WHOLE_MATCH), tiers=H303_TIERS)
S("st.h303-1", "H303", rq("H303", "The only equipment that may be brought to the ARENA", "is listed below.") + " ... " +
  rq("H303", "A. the OPERATOR CONSOLE,", "and hearing protection)"), "ONLY_THESE", "thing.drive-team", "bring and use",
  among=["thing.drive-team-equipment"], when=["MATCH_START", "WHOLE_MATCH"],
  object=["thing.operator-console:OWN", "ach.signaling-device-non-powered:OWN", "ach.decorative-item-reasonable:OWN",
          "thing.disability-equipment:OWN", "ach.strategy-device-solely:OWN", "ach.recording-device-solely:OWN",
          "ach.ppe-non-powered:OWN"],
  consequence=("STATED", rq("H303", "Violation: MATCH will not start until situation remedied.", "YELLOW CARD.")),
  rows=["req.h303", "thing.drive-team-equipment", "thing.signaling-device", "thing.decorative-item",
        "thing.disability-equipment", "thing.strategy-device", "thing.recording-device", "thing.ppe",
        "thing.equipment-power-source", "thing.equipment-power-source-in-item", "ach.signaling-device-non-powered",
        "ach.ppe-non-powered", "ach.decorative-item-reasonable", "ach.strategy-device-solely",
        "ach.recording-device-solely"])
H303_GENERAL = [req(f"req.h303-{n}", f"equipment may not be employed in a way that {lab}", (H["H303"],), DT_EQUIPMENT,
                    when=(Stage.MATCH_START, Stage.WHOLE_MATCH), tiers=H303_TIERS)
                for n, lab in (("other-rules", "breaks any other rules"), ("hazard", "introduces a safety hazard"),
                               ("visibility", "blocks visibility for FIELD STAFF or audience"),
                               ("sensing", "jams or interferes with remote sensing"))]
S("st.h303-2", "H303", rq("H303", "Regardless of if equipment fits criteria below", "of another team or the FIELD."),
  "MUST_NOT", "thing.drive-team-equipment", "be employed", demand=["JUDGED"], when=["MATCH_START", "WHOLE_MATCH"],
  consequence=("STATED", rq("H303", "Violation: MATCH will not start until situation remedied.", "YELLOW CARD.")),
  rows=[r.id for r in H303_GENERAL])
S("st.h303-3", "H303", rq("H303", "Use of imagery that, to a reasonably astute observer, mimics the Vision Targets",
                          "is a violation of this rule."), "IS", "req.h303-sensing", "violation",
  rows=["req.h303-sensing"])
S("st.h303-4", "H303", rq("H303", "Examples of equipment that may be considered a safety hazard", "infrared proximity sensors.")
  + " ... " + rq("H303", "Examples of wireless communication include"), "IS", "req.h303", "examples",
  scope="OUT_NOT_A_RULE")
ITEMS_BG = thing("thing.h303-items-b-g", "items brought under allowances B-G", (H["H303"],), ThingKind.GROUPING,
                 Belonging.EACH_TEAM, Blank.NOT_APPLICABLE, members=(SIGNALING, DECOR, DISABILITY, STRATEGY, RECORDER, PPE))
ITEMS_BF = thing("thing.h303-items-b-f", "items brought under allowances B-F (not category G)", (H["H303"],),
                 ThingKind.GROUPING, Belonging.EACH_TEAM, Blank.NOT_APPLICABLE,
                 members=(SIGNALING, DECOR, DISABILITY, STRATEGY, RECORDER))
ALLIANCE_MEMBERS = thing("thing.alliance-members", "ALLIANCE members", (H["H303"],), ThingKind.GROUPING,
                         Belonging.EACH_ALLIANCE, Blank.NOT_APPLICABLE, members=(COACH, TECHNICIAN, DRIVER, HUMAN_PLAYER))
WIRELESS = thing("thing.wireless-communication", "enabled wireless electronic communication", (H["H303"],),
                 ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, Blank.NOT_APPLICABLE,
                 (SIGNALING, DECOR, DISABILITY, STRATEGY, RECORDER, PPE))
MEDICAL = state("ach.medically-required-equipment", "medically required equipment", (H["H303"],), Actor.PART,
                involves=(WIRELESS,))
H303_CONDS = (req("req.h303-i", "do not connect or attach to the OPERATOR CONSOLE, FIELD, or ARENA", (H["H303"],),
                  ITEMS_BG, conditions=(touches(ITEMS_BG, (own(OPERATOR_CONSOLE), ARENA)),),
                  when=(Stage.MATCH_START, Stage.WHOLE_MATCH), tiers=H303_TIERS),
              req("req.h303-ii", "do not connect or attach to another ALLIANCE member", (H["H303"],), ITEMS_BF,
                  conditions=(touches(ITEMS_BF, (own(ALLIANCE_MEMBERS),)),), when=(Stage.MATCH_START, Stage.WHOLE_MATCH),
                  tiers=H303_TIERS),
              req("req.h303-iii", "do not communicate with anything or anyone outside of the ARENA", (H["H303"],),
                  ITEMS_BG, when=(Stage.MATCH_START, Stage.WHOLE_MATCH), tiers=H303_TIERS),
              req("req.h303-iv", "do not communicate with the TECHNICIAN", (H["H303"],), ITEMS_BG,
                  involves=(own(TECHNICIAN),), when=(Stage.MATCH_START, Stage.WHOLE_MATCH), tiers=H303_TIERS),
              lim("limit.h303-v", "no enabled wireless electronic communication", (H["H303"],), WIRELESS, Measure.COUNT,
                  most=Count(0), per=(ITEMS_BG,), excludes=(MEDICAL,), when=(Stage.MATCH_START, Stage.WHOLE_MATCH),
                  tiers=H303_TIERS),
              req("req.h303-vi", "do not in any way affect the outcome of a MATCH", (H["H303"],), ITEMS_BG,
                  when=(Stage.MATCH_START, Stage.WHOLE_MATCH), tiers=H303_TIERS))
_h303_c = rx("H303", "Items brought to the ARENA under allowances B-G must meet all following conditions:")
for _n, _q, _d, _rows in (("i", "I. do not connect or attach to the OPERATOR CONSOLE, FIELD, or ARENA,", "JUDGED",
                           ["req.h303-i", "thing.h303-items-b-g"]),
                          ("ii", "II. do not connect or attach to another ALLIANCE member (other than items in category G),",
                           "JUDGED", ["req.h303-ii", "thing.h303-items-b-f", "thing.alliance-members"]),
                          ("iii", "III. do not communicate with anything or anyone outside of the ARENA,", "JUDGED",
                           ["req.h303-iii"]),
                          ("iv", "IV. do not communicate with the TECHNICIAN,", "JUDGED", ["req.h303-iv"]),
                          ("v", "V. do not include any form of enabled wireless electronic communication", None,
                           ["limit.h303-v", "thing.wireless-communication", "ach.medically-required-equipment"]),
                          ("vi", "VI. do not in any way affect the outcome of a MATCH", "JUDGED", ["req.h303-vi"])):
    _quote = _h303_c + " ... " + rx("H303", _q)
    if _n == "v":
        _quote = _h303_c + " ... " + rq("H303", _q, "medically required equipment, and")
    if _n == "vi":
        _quote = _h303_c + " ... " + rq("H303", _q, "communicate with the ROBOT.")
    S(f"st.h303-{_n}-1", "H303", _quote, "MUST" if _d is None else "MUST_NOT", "thing.h303-items-b-g",
      _q.split(" ", 1)[1][:60], item=_n.upper(), measure="COUNT" if _d is None else "",
      number=num(None, "0", "items") if _d is None else None, demand=[_d] if _d else [],
      conditions=[("CONTACT", "the OPERATOR CONSOLE, FIELD, or ARENA")] if _n == "i" else
      ([("CONTACT", "another ALLIANCE member")] if _n == "ii" else []),
      exceptions=[("LEFT_OUT", "medically required equipment")] if _n == "v" else [],
      when=["MATCH_START", "WHOLE_MATCH"], consequence=("STATED", "MATCH will not start ... YELLOW CARD."), rows=_rows)

DS_SPACE = zone("zone.driver-station-space", "in the DRIVER STATION", (H["H307"],), Belonging.EACH_TEAM, 1,
                Blank.NOT_STATED, Blank.NOT_APPLICABLE, (DRIVER_STATION,), term=Blank.NOT_STATED)
H307 = req("req.h307", "Plug in to/be in your DRIVER STATION", (H["H307"],), OPERATOR_CONSOLE, must=Must.MUST,
           demands=(inzone(OPERATOR_CONSOLE, ZoneTest.PARTLY_IN, own(DS_SPACE)),),
           when=(Stage.MATCH_START, Stage.WHOLE_MATCH),
           tiers=(tier(give(MATCH_HELD), at=(Stage.MATCH_START,)), tier(give(DISABLED), at=(Stage.WHOLE_MATCH,))))
S("st.h307-1", "H307", rq("H307", "The OPERATOR CONSOLE must be used in the DRIVER STATION", "on the team sign."), "MUST",
  "thing.operator-console", "be used in", demand=["PLACE"], when=["MATCH_START", "WHOLE_MATCH"],
  object=["thing.driver-station:OWN"],
  consequence=("STATED", rq("H307", "Violation: MATCH won’t start until the situation is corrected.", "DISABLED.")),
  rows=["req.h307", "zone.driver-station-space"])
S("st.h307-2", "H307", rq("H307", "An intent of this rule is to prevent unsafe situations"), "IS", "req.h307",
  "guideline (approximately half a DRIVER STATION width)", scope="OUT_NOT_A_RULE")

H308 = req("req.h308", "Don't bang on the glass", (H["H308"],), TEAM_MEMBERS,
           conditions=(touches(TEAM_MEMBERS, (anyc(DS_WINDOW),)),), when=(Stage.ALWAYS,),
           tiers=(tier(give(VERBAL)), tier(give(YELLOW), if_any=(Trigger.LATER_MATCH,))))
S("st.h308-1", "H308", rq("H308", "Team members may never strike or hit the DRIVER STATION plastic windows."),
  "MUST_NOT", "thing.team-members", "strike or hit", demand=["JUDGED"], when=["ALWAYS"],
  conditions=[("CONTACT", "the DRIVER STATION plastic windows")],
  consequence=("STATED", rq("H308", "Violation: Verbal warning.", "YELLOW CARD.")), rows=["req.h308"],
  object=["thing.driver-station-window:ANY"])

# ---- H309: the ROBOT when placed on the FIELD (A and C: every ROBOT rule at MATCH_START, a CostOnRules in Pass 8)
H309_TIERS = (tier(give(MATCH_HELD), at=(Stage.MATCH_START,)),
              tier(give(DISABLED), if_any=(Trigger.NOT_QUICK_FIX,), at=(Stage.MATCH_START,)))
TEAM_ITEM = thing("thing.team-provided-item", "team-provided item", (H["H309"],), ThingKind.TEAM_EQUIPMENT,
                  Belonging.EACH_TEAM, Blank.NOT_STATED)
TEAM_ITEM_LEFT = state("ach.team-item-left-on-field", "team-provided item left on the FIELD", (H["H309"],), Actor.PART,
                       inzone(TEAM_ITEM, ZoneTest.PARTLY_IN, FIELD_SPACE), involves=(TEAM_ITEM,))
PIECE_SOLELY = state("ach.piece-fully-and-solely-supported-by-robot", "GAME PIECE fully and solely supported by that ROBOT",
                     (H["H309"], S6_1_1), Actor.PIECE, touches(GAME_PIECE, (ROBOT,), support=Support.ALL),
                     involves=(GAME_PIECE,), term=Blank.NOT_STATED)
H309 = (lim("limit.h309-b", "the only team-provided item left on the FIELD", (H["H309"],), TEAM_ITEM_LEFT, Measure.COUNT,
            most=Count(0), per=(Per.EACH_TEAM,), when=(Stage.MATCH_START,), tiers=H309_TIERS),
        req("req.h309-d", "positioned fully contained within its COMMUNITY", (H["H309"], S6_1_2), ROBOT, must=Must.MUST,
            demands=(inzone(ROBOT, ZoneTest.ENTIRELY_IN, own(COMMUNITY)),
                     inzone(BUMPERS, ZoneTest.ENTIRELY_IN, own(COMMUNITY))), when=(Stage.MATCH_START,),
            tiers=H309_TIERS),
        req("req.h309-e", "not in contact with the CHARGE STATION", (H["H309"],), ROBOT,
            demands=(touches(ROBOT, (anyc(CHARGE_STATION),)),), when=(Stage.MATCH_START,), tiers=H309_TIERS),
        req("req.h309-f", "fully supported by FIELD carpet, gaffers tape, and/or cable protector", (H["H309"],), ROBOT,
            must=Must.MUST, demands=(touches(ROBOT, (CARPET, TAPE, anyc(CABLE_RUN)), support=Support.ALL),),
            when=(Stage.MATCH_START,), tiers=H309_TIERS),
        lim("limit.h309-g", "fully and solely supporting not more than 1 GAME PIECE", (H["H309"],), PIECE_SOLELY,
            Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,), when=(Stage.MATCH_START,), tiers=H309_TIERS))
_h309_lead = rx("H309", "When placed on the FIELD for a MATCH, each ROBOT must be:")
_h309_cost = rq("H309", "Violation: If fix is a quick remedy", "will be DISABLED")
S("st.h309-b-1", "H309", _h309_lead + " ... " + rx("H309", "B. the only team-provided item left on the FIELD by the DRIVE TEAM,"),
  "MUST", "ach.team-item-left-on-field", "be the only team-provided item", item="B", measure="COUNT",
  number=num(None, "0", "items"), when=["MATCH_START"], consequence=("STATED", _h309_cost),
  rows=["limit.h309-b", "thing.team-provided-item", "ach.team-item-left-on-field"], object=["zone.field"])
S("st.h309-d-1", "H309", _h309_lead + " ... " + rx("H309", "D. positioned such that it is fully contained within its COMMUNITY"),
  "MUST", "thing.robot", "be positioned", item="D", demand=["PLACE"], when=["MATCH_START"],
  object=["zone.community:OWN"], consequence=("STATED", _h309_cost), rows=["req.h309-d"])
S("st.6.1.2-1", "6.1.2", para("Each DRIVE TEAM stages their ROBOT")[1], "MUST", "thing.robot", "be staged",
  demand=["PLACE"], when=["MATCH_START"], object=["zone.community:OWN", "thing.bumpers"], rows=["req.h309-d"])
S("st.h309-e-1", "H309", _h309_lead + " ... " + rx("H309", "E. not in contact with the CHARGE STATION"), "MUST_NOT",
  "thing.robot", "contact", item="E", demand=["CONTACT"], when=["MATCH_START"], object=["thing.charge-station:ANY"],
  consequence=("STATED", _h309_cost), rows=["req.h309-e"])
S("st.h309-f-1", "H309", _h309_lead + " ... " + rx("H309", "F. fully supported by FIELD carpet, gaffers tape, and/or cable protector, and"),
  "MUST", "thing.robot", "be fully supported by", item="F", demand=["SUPPORT"], when=["MATCH_START"],
  object=["thing.carpet", "thing.field-tape", "thing.cable-protector-run:ANY"], consequence=("STATED", _h309_cost),
  rows=["req.h309-f"])
S("st.h309-g-1", "H309", _h309_lead + " ... " + rq("H309", "G. fully and solely supporting not more than 1 GAME PIECE",
                                                    "(as described in Section 6.1 Setup)."),
  "MUST", "ach.piece-fully-and-solely-supported-by-robot", "support", item="G", measure="COUNT",
  number=num(None, "1", "items"), when=["MATCH_START"], consequence=("STATED", _h309_cost),
  rows=["limit.h309-g", "ach.piece-fully-and-solely-supported-by-robot"])
S("st.h309-2", "H309", rx("H309", "and, at the discretion of the Head REFEREE, must be re-inspected.") + " ... " +
  rq("H309", "If a ROBOT is BYPASSED prior to the start of the MATCH"), "IS", "", "re-inspection", scope="OUT_EVENT")

BEHIND_LINE = zone("zone.behind-starting-line", "behind the STARTING LINE", (H["H310"], S6_1_3), Belonging.EACH_ALLIANCE,
                   1, Unbounded.UNBOUNDED, Blank.NOT_STATED, term=Blank.NOT_STATED)
IN_FRONT_LINE = zone("zone.in-front-of-starting-line", "in front of the STARTING LINE", (H["H401"],),
                     Belonging.EACH_ALLIANCE, 1, Unbounded.UNBOUNDED, Blank.NOT_STATED, term=Blank.NOT_STATED)
TECH_AREA = zone("zone.technician-area", "event-designated area near the FIELD (TECHNICIAN space)",
                 (H["H310"], S6_1_3), Belonging.SHARED, 1, Blank.NOT_STATED, Blank.NOT_STATED, term=Blank.NOT_STATED)
HP_IN_SA = state("ach.human-player-in-substation-area", "HUMAN PLAYER in its SUBSTATION AREA behind the STARTING LINE",
                 (H["H310"],), Actor.PERSON, inzone(HUMAN_PLAYER, ZoneTest.ENTIRELY_IN, own(SUBSTATION_AREA)),
                 inzone(HUMAN_PLAYER, ZoneTest.ENTIRELY_IN, own(BEHIND_LINE)))
_held = (tier(give(MATCH_HELD)),)
background("st.6.1.2-2", "6.1.2", "If order of placement matters to either or both ALLIANCES", "red DRIVER STATION 1 ROBOT",
           "blue DRIVER STATION 1 ROBOT", "red DRIVER STATION 2 ROBOT", "blue DRIVER STATION 2 ROBOT",
           "red DRIVER STATION 3 ROBOT", "blue DRIVER STATION 3 ROBOT", "In a Playoff MATCH, a similar pattern",
           scope="OUT_EVENT")


def stand(ident, label, actor, *zones_, conditions=()):
    return req(ident, label, (H["H310"], S6_1_3), actor, must=Must.MUST, when=(Stage.MATCH_START,), conditions=conditions,
               demands=tuple(inzone(actor, ZoneTest.ENTIRELY_IN, z) for z in zones_), tiers=_held)


H310 = (stand("req.h310-a", "DRIVERS inside their ALLIANCE AREA and behind the STARTING LINE", DRIVER,
              own(ALLIANCE_AREA), own(BEHIND_LINE)),
        stand("req.h310-b", "COACHES inside their ALLIANCE AREA and behind the STARTING LINE", COACH,
              own(ALLIANCE_AREA), own(BEHIND_LINE)),
        lim("limit.h310-c-a", "at least one HUMAN PLAYER in their SUBSTATION AREA behind the STARTING LINE",
            (H["H310"],), HP_IN_SA, Measure.COUNT, least=Count(1), per=(Per.EACH_ALLIANCE,), when=(Stage.MATCH_START,),
            tiers=_held),
        stand("req.h310-c-b", "remaining HUMAN PLAYERS inside their ALLIANCE AREA behind the STARTING LINE",
              HUMAN_PLAYER, own(ALLIANCE_AREA), own(BEHIND_LINE), conditions=(instate(HP_IN_SA, False),)),
        stand("req.h310-d", "TECHNICIANS in the event-designated area near the FIELD", TECHNICIAN, TECH_AREA))
_h310_lead = rx("H310", "Prior to the start of the MATCH, DRIVE TEAM members must be positioned as follows:")
# READING H310-C-a: "at least one HUMAN PLAYER in their SUBSTATION AREA" counted per ALLIANCE (one SUBSTATION AREA).
for _n, _q, _rows, _subj in (
        ("a", "A. DRIVERS: inside their ALLIANCE AREA and behind the STARTING LINE,", ["req.h310-a", "zone.behind-starting-line"], "thing.driver"),
        ("b", "B. COACHES: inside their ALLIANCE AREA and behind the STARTING LINE, and", ["req.h310-b"], "thing.coach"),
        ("c-a", "a. at least one HUMAN PLAYER in their SUBSTATION AREA and behind the STARTING LINE,",
         ["limit.h310-c-a", "ach.human-player-in-substation-area"], "ach.human-player-in-substation-area"),
        ("c-b", "b. any remaining HUMAN PLAYERS: inside their ALLIANCE AREA and behind the STARTING LINE, and",
         ["req.h310-c-b"], "thing.human-player"),
        ("d", "D. TECHNICIANS: in the event-designated area near the FIELD.", ["req.h310-d", "zone.technician-area"],
         "thing.technician")):
    _is_count = _n == "c-a"
    S(f"st.h310-{_n}-1", "H310", _h310_lead + " ... " + rx("H310", _q), "MUST", _subj, "be positioned",
      item=_n.upper(), demand=[] if _is_count else ["PLACE"], measure="COUNT" if _is_count else "",
      number=num("1", None, "items") if _is_count else None, when=["MATCH_START"],
      consequence=("STATED", "Violation: MATCH won’t start until the situation is corrected."), rows=_rows)
S("st.6.1.3-1", "6.1.3", para("DRIVERS and COACHES stage inside")[1], "MUST", "thing.driver", "stage",
  demand=["PLACE"], when=["MATCH_START"], rows=["req.h310-a", "req.h310-b", "zone.behind-starting-line"])
S("st.6.1.3-2", "6.1.3", para("HUMAN PLAYERS stage behind the STARTING LINE")[1], "MUST", "thing.human-player", "stage",
  demand=["PLACE"], when=["MATCH_START"], rows=["req.h310-c-b"], object=["limit.h310-c-a"])
S("st.6.1.3-3", "6.1.3", para("TECHNICIANS stage in the event-designated area")[1], "MUST", "thing.technician", "stage",
  demand=["PLACE"], when=["MATCH_START"], rows=["req.h310-d", "zone.technician-area"])
S("st.6.1.3-4", "6.1.3", para("Humans stage for the MATCH as follows:")[1], "IS", "", "stage", scope="OUT_NOT_A_RULE")

PIECE_REARRANGED = state("ach.piece-rearranged", "GAME PIECE rearranged", (H["H311"],), Actor.PIECE,
                         involves=(GAME_PIECE,), nature=Nature.EVENT)
H311 = req("req.h311", "Leave the GAME PIECES alone", (H["H311"],), HUMAN_PLAYER,
           demands=(Causes(change=PIECE_REARRANGED, within=(own(SUBSTATION_AREA),), prevents=False),),
           when=(Stage.MATCH_START,), tiers=_held)
S("st.h311-1", "H311", rq("H311", "Prior to the start of the MATCH, HUMAN PLAYERS may not rearrange", "SUBSTATION AREA."),
  "MUST_NOT", "thing.human-player", "rearrange", demand=["EFFECT"], when=["MATCH_START"],
  object=["zone.substation-area:OWN"], consequence=("STATED", "Violation: MATCH won’t start until the situation is corrected."),
  rows=["req.h311", "ach.piece-rearranged"])

# ---- 8.4 During the MATCH: AUTO
H401 = (req("req.h401-alliance-area", "Behind the lines (DRIVE TEAM members in ALLIANCE AREAS)", (H["H401"],), DRIVE_TEAM,
            demands=(touches(DRIVE_TEAM, (), within=(own(IN_FRONT_LINE),)),),
            conditions=(inzone(DRIVE_TEAM, ZoneTest.PARTLY_IN, own(ALLIANCE_AREA)),), when=(AUTO,),
            allowance=(Allowance.SAFETY, Allowance.PERMITTED), tiers=(tier(give(FOUL)),)),
        req("req.h401-substation-area", "Behind the lines (HUMAN PLAYERS in their SUBSTATION AREAS)", (H["H401"],),
            HUMAN_PLAYER, demands=(touches(HUMAN_PLAYER, (), within=(own(IN_FRONT_LINE),)),),
            conditions=(inzone(HUMAN_PLAYER, ZoneTest.PARTLY_IN, own(SUBSTATION_AREA)),), when=(AUTO,),
            allowance=(Allowance.SAFETY, Allowance.PERMITTED), tiers=(tier(give(FOUL)),)))
S("st.h401-1", "H401", rq("H401", "During AUTO, DRIVE TEAM members in ALLIANCE AREAS", "by a Head REFEREE or FTA."),
  "MUST_NOT", "thing.drive-team", "contact", demand=["CONTACT"], when=["period.auto"],
  object=["zone.alliance-area:OWN", "zone.substation-area:OWN"],
  conditions=[("PLACE", "DRIVE TEAM members in ALLIANCE AREAS and HUMAN PLAYERS in their SUBSTATION AREAS")],
  exceptions=[("EXCUSED", "personal or equipment safety"), ("EXCUSED", "granted permission by a Head REFEREE or FTA")],
  consequence=("STATED", "Violation: FOUL."),
  rows=["req.h401-alliance-area", "req.h401-substation-area", "zone.in-front-of-starting-line"])
S("st.h401-2", "H401", rq("H401", "Pointing, gesturing, or otherwise extending across the STARTING LINE",
                          "is not a violation of this rule."), "IS", "req.h401-alliance-area", "not a violation",
  rows=["req.h401-alliance-area"])
S("st.h401-3", "H401", rq("H401", "An example of an exception for equipment safety"), "IS", "req.h401-alliance-area",
  "example", scope="OUT_NOT_A_RULE")
CONTROL_DEVICE = thing("thing.control-device", "control device (any device connected to the OPERATOR CONSOLE)",
                       (H["H402"],), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, Blank.NOT_STATED)
HELD_CONNECTED = state("ach.control-device-held-and-connected", "control device worn or held, connected to the console",
                       (H["H402"],), Actor.PART, touches(CONTROL_DEVICE, (own(DRIVER), own(HUMAN_PLAYER))),
                       touches(CONTROL_DEVICE, (own(OPERATOR_CONSOLE),)), involves=(CONTROL_DEVICE,))
H402 = lim("limit.h402", "Disconnect or set down controllers", (H["H402"],), HELD_CONNECTED, Measure.COUNT,
           most=Count(0), per=(Per.EACH_TEAM,), when=(Stage.MATCH_START,), tiers=(tier(give(MATCH_HELD)),))
S("st.h402-1", "H402", rq("H402", "Prior to the start of the MATCH, any control devices worn or held",
                          "disconnected from the OPERATOR CONSOLE."), "MUST", "ach.control-device-held-and-connected",
  "be disconnected", measure="COUNT", number=num(None, "0", "items"), when=["MATCH_START"],
  consequence=("STATED", "Violation: MATCH won’t start until the situation is corrected."),
  rows=["limit.h402", "ach.control-device-held-and-connected"])
S("st.h402-2", "H402", rq("H402", "For the purposes of FIRST Robotics Competition, any device connected"), "IS",
  "thing.control-device", "is considered a control device", rows=["thing.control-device"])
PRESSING_ESTOP = state("ach.pressing-e-stop", "pressing an E-Stop", (H["H403"],), Actor.PERSON,
                       touches(DRIVE_TEAM, (own(DS_ESTOP),)))
H403 = req("req.h403", "Let the ROBOT do its thing", (H["H403"],), DRIVE_TEAM,
           involves=(anyc(ROBOT), anyc(OPERATOR_CONSOLE)), conditions=(instate(PRESSING_ESTOP, False),), when=(AUTO,),
           allowance=(Allowance.SAFETY,), tiers=(tier(give(FOUL), give(YELLOW)),))
S("st.h403-1", "H403", rq("H403", "During AUTO, DRIVE TEAMS may not directly or indirectly interact",
                          "or pressing an E-Stop."), "MUST_NOT", "thing.drive-team", "interact with", demand=["JUDGED"],
  when=["period.auto"], object=["thing.robot:ANY", "thing.operator-console:ANY"],
  exceptions=[("EXCUSED", "personal safety, OPERATOR CONSOLE safety"), ("ELSEWHERE", "pressing an E-Stop")],
  consequence=("STATED", "Violation: FOUL and YELLOW CARD"), rows=["req.h403", "ach.pressing-e-stop"])

# ---- 8.5 During the MATCH
H501 = req("req.h501", "COACHES and other teams: hands off the controls", (H["H501"],), ROBOT, must=Must.ONLY_THESE,
           involves=(own(DRIVER), own(HUMAN_PLAYER)), when=(Stage.WHOLE_MATCH,), tiers=(tier(give(DISABLED)),))
S("st.h501-1", "H501", rq("H501", "A ROBOT shall be operated only by the DRIVERS and/or HUMAN PLAYERS of that team."),
  "ONLY_THESE", "thing.robot", "be operated by", when=["WHOLE_MATCH"],
  object=["thing.driver:OWN", "thing.human-player:OWN"], consequence=("STATED", "Violation: DISABLED."),
  rows=["req.h501"])
S("st.h501-2", "H501", rq("H501", "Exceptions may be made before a MATCH for major conflicts"), "IS", "req.h501",
  "exceptions before a MATCH", scope="OUT_EVENT")
HP_FEET = thing("thing.human-player-feet", "HUMAN PLAYER's feet", (H["H502"],), ThingKind.PERSON, Belonging.EACH_TEAM,
                Blank.NOT_STATED, (HUMAN_PLAYER,))
HP_LESS_FEET = thing("thing.human-player-less-feet", "HUMAN PLAYER (excluding feet)", (H["H502"],), ThingKind.PERSON,
                     Belonging.EACH_TEAM, Blank.NOT_STATED, (HUMAN_PLAYER,), leaves_out=(HP_FEET,))
START_AA = state("ach.started-in-alliance-area", "started the MATCH in the ALLIANCE AREA", (H["H502"],), Actor.PERSON,
                 inzone(DRIVE_TEAM, ZoneTest.ENTIRELY_IN, own(ALLIANCE_AREA)), decided_at=Instant(0))
START_SA = state("ach.started-in-substation-area", "started the MATCH in the SUBSTATION AREA", (H["H502"],),
                 Actor.PERSON, inzone(HUMAN_PLAYER, ZoneTest.ENTIRELY_IN, own(SUBSTATION_AREA)), decided_at=Instant(0))
START_TECH = state("ach.started-in-technician-space", "started the MATCH in the designated TECHNICIAN space",
                   (H["H502"],), Actor.PERSON, inzone(DRIVE_TEAM, ZoneTest.ENTIRELY_IN, TECH_AREA),
                   decided_at=Instant(0))
H502_ALLOW = (Allowance.SAFETY, Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL)))
H502 = (req("req.h502-alliance-area", "No wandering (started in the ALLIANCE AREA)", (H["H502"],), DRIVE_TEAM,
            demands=(touches(DRIVE_TEAM, (), excludes=(own(ALLIANCE_AREA),)),), conditions=(instate(START_AA),),
            allowance=H502_ALLOW, tiers=(tier(give(FOUL)),)),
        req("req.h502-substation-area", "No wandering (started in the SUBSTATION AREA)", (H["H502"],), HUMAN_PLAYER,
            demands=(touches(HP_LESS_FEET, (), excludes=(own(SUBSTATION_AREA),)),), conditions=(instate(START_SA),),
            allowance=H502_ALLOW, tiers=(tier(give(FOUL)),)),
        req("req.h502-substation-area-feet", "No wandering (a HUMAN PLAYER's feet: not in the opponent ALLIANCE AREA)",
            (H["H502"],), HUMAN_PLAYER, demands=(touches(HP_FEET, (), within=(opp(ALLIANCE_AREA),)),),
            conditions=(instate(START_SA),), allowance=H502_ALLOW, tiers=(tier(give(FOUL)),)),
        req("req.h502-technician-space", "No wandering (started in the TECHNICIAN space)", (H["H502"],), DRIVE_TEAM,
            demands=(touches(DRIVE_TEAM, (), excludes=(TECH_AREA,)),), conditions=(instate(START_TECH),),
            allowance=H502_ALLOW, tiers=(tier(give(FOUL)),)))
S("st.h502-1", "H502", rq("H502", "DRIVE TEAMS may not contact anything outside the area in which they started the MATCH",
                          "designated TECHNICIAN space)."), "MUST_NOT", "thing.drive-team", "contact",
  demand=["CONTACT"], when=PLAY_WHEN,
  object=["zone.alliance-area:OWN", "zone.substation-area:OWN", "zone.technician-area"],
  conditions=[("STATE", "the area in which they started the MATCH")],
  exceptions=[("EXCUSED", "in cases concerning safety"), ("EXCUSED", "inadvertent, MOMENTARY, and inconsequential"),
              ("ELSEWHERE", "a HUMAN PLAYER whose feet are partially outside the SUBSTATION AREA")],
  consequence=("STATED", "Violation: FOUL."),
  rows=["req.h502-alliance-area", "req.h502-substation-area", "req.h502-technician-space",
        "ach.started-in-alliance-area", "ach.started-in-substation-area", "ach.started-in-technician-space",
        "thing.human-player-less-feet"])
S("st.h502-2", "H502", rq("H502", "Exceptions are granted for a HUMAN PLAYER whose feet are partially outside",
                          "(but not in the opponent ALLIANCE AREA)"), "MUST_NOT", "thing.human-player-feet", "contact",
  demand=["CONTACT"], when=PLAY_WHEN, object=["zone.alliance-area:OPPONENT"], consequence=("STATED", "Violation: FOUL."),
  rows=["req.h502-substation-area-feet", "thing.human-player-feet"])
H503 = req("req.h503", "COACHES, GAME PIECES are off limits", (H["H503"],), COACH,
           demands=(touches(COACH, (GAME_PIECE,)),), when=(Stage.WHOLE_MATCH,), allowance=(Allowance.SAFETY,),
           tiers=(tier(give(FOUL, Times.PER_ITEM)),))
S("st.h503-1", "H503", rq("H503", "COACHES may not touch GAME PIECES, unless for safety purposes."), "MUST_NOT",
  "thing.coach", "touch", demand=["CONTACT"], when=["WHOLE_MATCH"], object=["thing.game-piece"],
  exceptions=[("EXCUSED", "unless for safety purposes")], consequence=("STATED", "Violation: FOUL per GAME PIECE."),
  rows=["req.h503"])
INTRODUCE = [Route(id=f"route.h504-{n}", label=f"introduced by a HUMAN PLAYER through the {lab} PORTAL in TELEOP",
                   sources=(H["H504"],), pieces=(CONE, CUBE), from_place=own(SUBSTATION_AREA), to_place=FIELD,
                   through=(own(portal),), moved_by=HUMAN_PLAYER, during=(TELEOP,), takes=Blank.NOT_STATED)
             for n, lab, portal in (("single", "SINGLE SUBSTATION", PORTAL_SINGLE),
                                    ("double", "DOUBLE SUBSTATION", PORTAL_DOUBLE))]
H504 = req("req.h504", "GAME PIECES through PORTALS only", (H["H504"],), DRIVE_TEAM, must=Must.ONLY_THESE,
           among=(CONE, CUBE), involves=tuple(INTRODUCE), when=(Stage.WHOLE_MATCH,),
           tiers=(tier(give(FOUL, Times.PER_ITEM)),))
S("st.h504-1", "H504", rq("H504", "GAME PIECES may only be introduced to the FIELD", "during TELEOP."), "ONLY_THESE",
  "thing.drive-team", "introduce", among=["piece.cone", "piece.cube"], when=["WHOLE_MATCH"],
  object=["thing.human-player", "zone.portal-single:OWN", "zone.portal-double:OWN", "period.teleop"],
  consequence=("STATED", "Violation: FOUL per GAME PIECES."), rows=["req.h504", "route.h504-single", "route.h504-double"])
H505 = req("req.h505", "DRIVE TEAMS, watch your reach", (H["H505"],), DRIVE_TEAM,
           demands=(inzone(DRIVE_TEAM, ZoneTest.PARTLY_IN, anyc(PORTAL_SINGLE)),), when=(Stage.WHOLE_MATCH,),
           allowance=(Allowance.MOMENTARY,), tiers=(tier(give(FOUL)),))
S("st.h505-1", "H505", rq("H505", "DRIVE TEAMS may not extend any body part into the SINGLE SUBSTATION PORTAL",
                          "period of time."), "MUST_NOT", "thing.drive-team", "extend into", demand=["PLACE"],
  when=["WHOLE_MATCH"], object=["zone.portal-single:ANY"], exceptions=[("EXCUSED", "greater-than-MOMENTARY")],
  consequence=("STATED", "Violation: FOUL."), rows=["req.h505"])
PIECE_ON_ROBOT = state("ach.piece-in-contact-with-robot", "GAME PIECE in contact with a ROBOT", (H["H506"],),
                       Actor.PIECE, touches(GAME_PIECE, (anyc(ROBOT),)), involves=(GAME_PIECE,))
H506_TIERS = (tier(give(VERBAL)), EVENT_ESCALATION)
H506 = ([req(f"req.h506-a-{n}", f"DRIVE TEAMS, avoid ROBOTS: not into a {lab} PORTAL a ROBOT is in", (H["H506"],),
             DRIVE_TEAM, demands=(inzone(DRIVE_TEAM, ZoneTest.PARTLY_IN, anyc(portal)),),
             conditions=(inzone(ROBOT, ZoneTest.PARTLY_IN, Copy(of=portal, side=Side.SAME_COPY), who=Tested.OTHER_ROBOT),),
             when=(Stage.WHOLE_MATCH,), tiers=H506_TIERS)
         for n, lab, portal in (("single", "SINGLE SUBSTATION", PORTAL_SINGLE),
                                ("double", "DOUBLE SUBSTATION", PORTAL_DOUBLE))] +
        [req("req.h506-b", "DRIVE TEAMS, avoid ROBOTS: GAME PIECES in contact with a ROBOT", (H["H506"],), DRIVE_TEAM,
             demands=(touches(DRIVE_TEAM, (PIECE_ON_ROBOT,)),), when=(Stage.WHOLE_MATCH,), tiers=H506_TIERS)])
_h506_lead = rx("H506", "A DRIVE TEAM member may neither")
_h506_cost = rq("H506", "Violation: Verbal warning.", "YELLOW CARD.")
S("st.h506-a-1", "H506", _h506_lead + " ... " + rx("H506", "A. extend any body part into a PORTAL while any part of a ROBOT is in that PORTAL"),
  "MUST_NOT", "thing.drive-team", "extend into", item="A", demand=["PLACE"], when=["WHOLE_MATCH"],
  conditions=[("PLACE", "while any part of a ROBOT is in that PORTAL")],
  object=["zone.portal-single:ANY", "zone.portal-double:ANY"], consequence=("STATED", _h506_cost),
  rows=["req.h506-a-single", "req.h506-a-double"])
S("st.h506-b-1", "H506", _h506_lead + " ... " + rx("H506", "B. contact a GAME PIECE in contact with a ROBOT."),
  "MUST_NOT", "thing.drive-team", "contact", item="B", demand=["CONTACT"], when=["WHOLE_MATCH"],
  consequence=("STATED", _h506_cost), rows=["req.h506-b", "ach.piece-in-contact-with-robot"])

# ---- 9 ROBOT CONSTRUCTION RULES: 9.1 General ROBOT Design
R = SRC
INSP = (Stage.INSPECTION,)
START = (Stage.MATCH_START,)
INS = Judge.INSPECTORS


def rlim(*a, when=INSP, judge=INS, **k) -> Limit:
    return lim(*a, when=when, judge=judge, **k)


def rreq(*a, when=INSP, judge=INS, **k) -> Requirement:
    return req(*a, when=when, judge=judge, **k)


MINOR_PROTRUSION = thing("thing.minor-protrusion", "minor protrusion (bolt heads, fastener ends, weld beads, rivets)",
                         (R["R101"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE,
                         (ROBOT,), term=Blank.NOT_STATED)
KEPT.append(dim("dim.minor-protrusion", "minor protrusions no greater than 1/4 in.", (R["R101"],), MINOR_PROTRUSION,
                Measure.EXTENSION, band(most=inch(Fraction(1, 4))), own(FRAME_PERIMETER)))
R101 = (rlim("limit.r101-count", "the ROBOT must have a FRAME PERIMETER", (R["R101"],), FRAME_PERIMETER, Measure.COUNT,
             least=Count(1), per=(Per.EACH_ROBOT,)),
        rreq("req.r101", "FRAME PERIMETER must be fixed, non-articulated structural elements", (R["R101"],), ROBOT,
             must=Must.MUST, involves=(own(FRAME_PERIMETER),)),
        rlim("limit.r101-bottom", "FRAME PERIMETER within the BUMPER ZONE (bottom)", (R["R101"],), FRAME_PERIMETER,
             Measure.BOTTOM_ABOVE, least=Length(0), reference=Datum.FLAT_FLOOR),
        rlim("limit.r101-top", "FRAME PERIMETER within the BUMPER ZONE (top)", (R["R101"],), FRAME_PERIMETER,
             Measure.TOP_ABOVE, most=inch(Fraction(15, 2)), reference=Datum.FLAT_FLOOR))
_r101 = rq("R101", "The ROBOT (excluding BUMPERS) must have a FRAME PERIMETER", "structural elements of the ROBOT.")
S("st.r101-1", "R101", _r101, "MUST", "thing.frame-perimeter", "have", measure="COUNT", number=num("1", None, "items"),
  when=["INSPECTION"], rows=["limit.r101-count", "thing.frame-perimeter", "thing.robot-less-bumpers"])
S("st.r101-2", "R101", _r101, "MUST", "thing.robot", "be fixed, non-articulated", demand=["JUDGED"], when=["INSPECTION"],
  object=["thing.frame-perimeter"], rows=["req.r101"])
S("st.r101-3", "R101", _r101, "MUST", "thing.frame-perimeter", "be contained within the BUMPER ZONE",
  measure="TOP_ABOVE", number=num(None, "7 1/2", "in"), when=["INSPECTION"], object=["zone.bumper-zone"],
  rows=["limit.r101-bottom", "limit.r101-top"])
S("st.r101-4", "R101", rq("R101", "Minor protrusions no greater than ¼ in.", "not considered part of the FRAME PERIMETER."),
  "IS", "thing.minor-protrusion", "not part of the FRAME PERIMETER", measure="EXTENSION",
  number=num(None, "1/4", "in"), rows=["thing.minor-protrusion", "dim.minor-protrusion"])
S("st.r101-5", "R101", rq("R101", "To determine the FRAME PERIMETER, wrap a piece of string"), "IS",
  "thing.frame-perimeter", "taut string", rows=["thing.frame-perimeter"])
# READING (amended): R102's extension "outside the vertical projection of the FRAME PERIMETER" is measured from the
# FRAME PERIMETER itself (one form: an extension beyond the perimeter names the perimeter, as R105 does).
START_MINOR_PROTRUSION = thing("thing.start-minor-protrusion",
                               "starting protrusion minor in extension and cross-sectional area",
                               (R["R102"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE,
                               (ROBOT_LESS_BUMPERS,), term=Blank.NOT_STATED)
R102 = rlim("limit.r102", "STARTING CONFIGURATION: no overhang", (R["R102"],), ROBOT_LESS_BUMPERS, Measure.EXTENSION,
            most=Length(0), reference=own(FRAME_PERIMETER), excludes=(START_MINOR_PROTRUSION,), when=START)
S("st.r102-1", "R102", rq("R102", "In the STARTING CONFIGURATION", "rivets, cable ties, etc."), "MUST",
  "thing.robot-less-bumpers", "extend outside", measure="EXTENSION", number=num(None, "0", "in"), when=["MATCH_START"],
  object=["thing.frame-perimeter", "thing.start-minor-protrusion"],
  exceptions=[("LEFT_OUT", "its BUMPERS and minor protrusions such as bolt heads, fastener ends, rivets, cable ties")],
  rows=["limit.r102"])
S("st.r102-2", "R102", rq("R102", "If a ROBOT is designed as intended", "minor in extension from the FRAME PERIMETER and cross-sectional area."),
  "IS", "thing.start-minor-protrusion", "minor in extension and cross-sectional area",
  rows=["thing.start-minor-protrusion"])
S("st.r102-3", "R102", rq("R102", "If a ROBOT uses interchangeable MECHANISMS per I103"), "IS", "limit.r102",
  "show compliance at inspection", scope="OUT_EVENT")
# READING (amended): roles: LOCATION_TAG on the tag R103 C leaves out of the ROBOT weight; no defined term for it.
# READING (amended, B3): the owner's ruling of 2026-12-02, one form in every season: the battery row itself plays
# BATTERY, and its half of the Anderson pair and the cable counted with it are part_of it, so R103 B's "ROBOT battery and
# its associated half of the Anderson cable quick connect/disconnect pair (including no more than 12 in. (~30 cm) of
# cable per leg ...)" (l.2412, p. 77) leaves out the battery row; no separate assembly row (thing.battery-assembly
# removed; the half, which it stood for, is a row of its own). No defined term for them.
BATTERY = thing("thing.battery", "ROBOT battery", (R["R103"], R["R601"]), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT,
                1, (ROBOT,), term=Blank.NOT_STATED, roles=(PartRole.BATTERY,))
BATTERY_HALF = thing("thing.battery-anderson-half", "battery's half of the Anderson quick connect pair", (R["R103"],),
                     ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, 1, (BATTERY,), term=Blank.NOT_STATED)
BATTERY_LEG = thing("thing.battery-assembly-cable-leg", "cable leg of the battery's Anderson connector half", (R["R103"],),
                    ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, 2, (BATTERY,))
KEPT.append(dim("dim.battery-assembly-cable-leg", "no more than 12 in. of cable per leg", (R["R103"],), BATTERY_LEG,
                Measure.LENGTH, band(most=inch(12))))
LOCATION_TAG = thing("thing.location-tag", "tag used for location detection systems (provided by the event)",
                     (R["R103"], R["R707"]), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_STATED, (ROBOT,),
                     term=Blank.NOT_STATED, roles=(PartRole.LOCATION_TAG,))
R103 = rlim("limit.r103", "ROBOT weight limit", (R["R103"],), ROBOT, Measure.MASS, most=Mass(125, "lb"),
            per=(Per.EACH_ROBOT,), excludes=(BUMPERS, BATTERY, LOCATION_TAG))
S("st.r103-1", "R103", rq("R103", "The ROBOT weight must not exceed 125 lbs.", "(see I103)."), "MUST", "thing.robot",
  "weigh", measure="MASS", number=num(None, "125", "lb"), when=["INSPECTION"],
  exceptions=[("LEFT_OUT", "A. ROBOT BUMPERS, B. ROBOT battery and its associated half of the Anderson cable ... "
                           "C. tags used for location detection systems")], rows=["limit.r103"])
S("st.r103-2", "R103", rq("R103", "For the purposes of determining compliance with the weight limitations"), "IS",
  "limit.r103", "excluded", measure="LENGTH", number=num(None, "12", "in"),
  rows=["thing.battery", "thing.battery-anderson-half", "thing.battery-assembly-cable-leg", "dim.battery-assembly-cable-leg",
        "thing.location-tag"])
R104 = (rlim("limit.r104-perimeter", "STARTING CONFIGURATION: FRAME PERIMETER at most 120 in.", (R["R104"],),
             FRAME_PERIMETER, Measure.PERIMETER, most=inch(120), when=START),
        rlim("limit.r104-height", "STARTING CONFIGURATION: at most 4 ft. 6 in. tall", (R["R104"],), ROBOT, Measure.HEIGHT,
             most=ft(4, 6), when=START))
S("st.r104-1", "R104", rq("R104", "A ROBOT’S STARTING CONFIGURATION may not have a FRAME PERIMETER greater than 120 in.",
                          "(~304 cm)"), "MUST", "thing.frame-perimeter", "be", measure="PERIMETER",
  number=num(None, "120", "in"), when=["MATCH_START"], rows=["limit.r104-perimeter"])
S("st.r104-2", "R104", rq("R104", "and may not be more than 4 ft. 6 in.", "tall."), "MUST", "thing.robot", "be tall",
  measure="HEIGHT", number=num(None, "54", "in"), when=["MATCH_START"], rows=["limit.r104-height"])
S("st.r104-3", "R104", rq("R104", "Be sure to consider the size of the ROBOT on its cart"), "IS", "", "advice",
  scope="OUT_NOT_A_RULE")
R105 = rlim("limit.r105", "ROBOT extension limit", (R["R105"],), ROBOT, Measure.EXTENSION, most=inch(48),
            reference=own(FRAME_PERIMETER))
S("st.r105-1", "R105", rq("R105", "ROBOTS may not extend more than 48 in.", "beyond their FRAME PERIMETER."), "MUST",
  "thing.robot", "extend", measure="EXTENSION", number=num(None, "48", "in"), when=["INSPECTION"],
  object=["thing.frame-perimeter"], rows=["limit.r105"])
S("st.r105-2", "R105", rq("R105", "Teams should expect to have to demonstrate"), "IS", "limit.r105", "demonstrate",
  scope="OUT_EVENT")

# ---- 9.2 ROBOT Safety & Damage Prevention
TRACTION = thing("thing.traction-device", "traction device", (R["R201"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT,
                 Blank.NOT_APPLICABLE, (ROBOT,))
TRACTION_DAMAGING = state("ach.traction-surface-could-damage", "traction device surface features that could damage the ARENA",
                          (R["R201"],), Actor.PART, involves=(TRACTION,), judge=INS)
R201 = rlim("limit.r201", "No digging into carpet", (R["R201"],), TRACTION_DAMAGING, Measure.COUNT, most=Count(0),
            per=(Per.EACH_ROBOT,))
S("st.r201-1", "R201", rq("R201", "Traction devices must not have surface features", "or similar attachments)."), "MUST",
  "ach.traction-surface-could-damage", "have", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=["limit.r201", "ach.traction-surface-could-damage"])
S("st.r201-2", "R201", rq("R201", "Traction devices include all parts of the ROBOT"), "IS", "thing.traction-device",
  "include", rows=["thing.traction-device"])
R202 = rreq("req.r202", "No exposed sharp edges", (R["R202"],), ROBOT, involves=(ARENA, GAME_PIECE))
S("st.r202-1", "R202", rq("R202", "Protrusions from the ROBOT"), "MUST_NOT", "thing.robot", "pose hazards",
  demand=["JUDGED"], when=["INSPECTION"], rows=["req.r202"])
R203 = [rreq(f"req.r203-{n}", f"General safety: {lab}", (R["R203"],), ROBOT)
        for n, lab in (("hazardous", "parts not made from hazardous materials"), ("unsafe", "parts not unsafe"),
                       ("unsafe-condition", "parts do not cause an unsafe condition"),
                       ("interfere", "parts do not interfere with the operation of other ROBOTS"))]
for _n in ("hazardous", "unsafe", "unsafe-condition", "interfere"):
    S(f"st.r203-{_n}", "R203", rq("R203", "ROBOT parts shall not be made from hazardous materials", "operation of other ROBOTS."),
      "MUST_NOT", "thing.robot", _n, demand=["JUDGED"], when=["INSPECTION"], rows=[f"req.r203-{_n}"])
S("st.r203-2", "R203", rq("R203", "Examples of items that will violate this rule"), "IS", "req.r203-unsafe", "examples",
  scope="OUT_NOT_A_RULE")
R204 = rreq("req.r204", "GAME PIECES stay with the FIELD", (R["R204"],), ROBOT, must=Must.MUST,
            involves=(GAME_PIECE, ARENA))
S("st.r204-1", "R204", rq("R204", "ROBOTS must allow removal of GAME PIECES", "while DISABLED and powered off."), "MUST",
  "thing.robot", "allow removal", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r204"])
S("st.r204-2", "R204", rq("R204", "ROBOTS will not be re-enabled after the MATCH"), "IS", "req.r204", "advice",
  scope="OUT_NOT_A_RULE")
LUBRICANT = thing("thing.lubricant", "lubricant", (R["R205"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT,
                  Blank.NOT_APPLICABLE, (ROBOT,))
LUBE_INTERNAL = state("ach.lubricant-reducing-friction-within-robot", "lubricant used to reduce friction within the ROBOT",
                      (R["R205"],), Actor.PART, involves=(LUBRICANT,), judge=INS)
FIELD_CONTAMINATED = state("ach.field-contaminated", "FIELD contaminated", (R["R205"],), Actor.ELEMENT,
                           involves=(FIELD,), nature=Nature.EVENT)
ROBOT_CONTAMINATED = state("ach.robot-contaminated", "ROBOT contaminated", (R["R205"],), Actor.ROBOT, nature=Nature.EVENT)
R205 = (rreq("req.r205-use", "Lubricants only to reduce friction within the ROBOT", (R["R205"],), ROBOT,
             must=Must.ONLY_THESE, among=(LUBRICANT,), involves=(own(LUBE_INTERNAL),)),
        rreq("req.r205-field", "Lubricants must not contaminate the FIELD", (R["R205"],), ROBOT,
             demands=(Causes(change=FIELD_CONTAMINATED, within=(), prevents=False),), when=(Stage.ALWAYS,),
             judge=Judge.OFFICIALS),
        rreq("req.r205-robots", "Lubricants must not contaminate other ROBOTS", (R["R205"],), ROBOT,
             demands=(Causes(change=anyc(ROBOT_CONTAMINATED), within=(), prevents=False),), when=(Stage.ALWAYS,),
             judge=Judge.OFFICIALS))
S("st.r205-1", "R205", rq("R205", "Lubricants may be used only to reduce friction within the ROBOT."), "ONLY_THESE",
  "thing.robot", "use lubricants", among=["thing.lubricant"], when=["INSPECTION"],
  object=["ach.lubricant-reducing-friction-within-robot:OWN"],
  rows=["req.r205-use", "thing.lubricant", "ach.lubricant-reducing-friction-within-robot"])
S("st.r205-2", "R205", rq("R205", "Lubricants must not contaminate the FIELD or other ROBOTS."), "MUST_NOT", "thing.robot",
  "contaminate", demand=["EFFECT"], when=["ALWAYS"],
  rows=["req.r205-field", "req.r205-robots", "ach.field-contaminated", "ach.robot-contaminated"])
R206 = rreq("req.r206", "Don't damage GAME PIECES", (R["R206"],), ROBOT, involves=(GAME_PIECE,))
S("st.r206-1", "R206", rq("R206", "ROBOT elements likely to come in contact with a GAME PIECE", "hazard to the GAME PIECE."),
  "MUST_NOT", "thing.robot", "pose a significant hazard", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r206"])
S("st.r206-2", "R206", rq("R206", "GAME PIECES are expected to undergo a reasonable amount of wear"), "IS", "req.r206",
  "violations", rows=["req.r206"])

# ---- 9.3 Budget Constraints & Fabrication Schedule (R304 is OUT_EVENT)
ROBOT_ITEM = thing("thing.robot-item", "individual item or software on the ROBOT", (R["R301"],), ThingKind.ROBOT_PART,
                   Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (ROBOT,))
KOP_ITEM = state("ach.kop-item", "KOP item", (R["R301"], S9, gloss("KOP")), Actor.PART, involves=(ROBOT_ITEM,), judge=INS)
ADIS16448 = thing("thing.adis16448", "Analog Devices IMU MXP Breakout Board, P/N ADIS16448", (R["R301"],),
                  ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_STATED, (ROBOT,))
R301 = rlim("limit.r301", "Individual item cost limit", (R["R301"],), ROBOT_ITEM, Measure.COST, most=Money(600),
            excludes=(KOP_ITEM, ADIS16448))
S("st.r301-1", "R301", rq("R301", "No individual, non-KOP item or software shall have a Fair Market Value", "$600 USD."),
  "MUST", "thing.robot-item", "have a Fair Market Value", measure="COST", number=num(None, "600", "USD"),
  when=["INSPECTION"], exceptions=[("LEFT_OUT", "non-KOP")], rows=["limit.r301", "thing.robot-item", "ach.kop-item"])
S("st.r301-2", "R301", rq("R301", "The total cost of COMPONENTS purchased in bulk may exceed $600 USD",
                          "does not exceed $600 USD."), "IS", "limit.r301", "each individual COMPONENT",
  rows=["limit.r301"])
S("st.r301-3", "R301", rq("R301", "The Analog Devices IMU MXP Breakout Board", "regardless of its true FMV."), "IS",
  "thing.adis16448", "considered to comply", rows=["thing.adis16448"], object=["limit.r301"])
S("st.r301-4", "R301", rq("R301", "The FMV of a COTS item is its price defined by a VENDOR"), "IS", "limit.r301",
  "how FMV is valued (Measure.COST)", rows=["Measure.COST"])
S("st.r301-5", "R301", rq("R301", "Teams should be ready to show INSPECTORS documentation", "the $600 USD limit."), "IS",
  "limit.r301", "documentation", scope="OUT_EVENT")
FABRICATED = state("ach.fabricated-item", "FABRICATED ITEM", (S9, gloss("FABRICATED ITEM"), R["R302"]), Actor.PART,
                   involves=(COMPONENT,), judge=INS)
FAB_DEVICE_MODS = state("ach.r302-d-electrical-device", "1 COTS electrical device with only R302-D modifications",
                        (R["R302"],), Actor.PART, involves=(COMPONENT,), judge=INS)
FAB_COTS_MODS = state("ach.r302-e-cots-modified", "COTS item with only R302-E modifications", (R["R302"],), Actor.PART,
                      involves=(COMPONENT,), judge=INS)
# READING R302 / R303 (patterns `started`): when a part or design was made is the inspectors' to judge; the model
# has no calendar, so "created before Kickoff" stays in the quote of a judged Requirement on the part kind.
R302 = rreq("req.r302", "Custom parts, generally from this year only", (R["R302"],), ROBOT, involves=(own(FABRICATED),),
            excludes=(own(OPERATOR_CONSOLE), own(BUMPERS), own(BATTERY), own(FAB_DEVICE_MODS),
                      own(FAB_COTS_MODS)))
S("st.r302-1", "R302", rq("R302", "FABRICATED ITEMS created before Kickoff are not permitted.", "holes in a COTS part)."),
  "MUST_NOT", "thing.robot", "use FABRICATED ITEMS created before Kickoff", demand=["JUDGED"], when=["INSPECTION"],
  object=["ach.fabricated-item:OWN"],
  exceptions=[("LEFT_OUT", "A. OPERATOR CONSOLE, B. BUMPERS, C. battery assemblies"),
              ("LEFT_OUT", "D. FABRICATED ITEMS consisting of 1 COTS electrical device ... E. COTS items ... with any "
                           "of the following modifications")],
  rows=["req.r302", "ach.fabricated-item", "ach.r302-d-electrical-device", "ach.r302-e-cots-modified"])
S("st.r302-2", "R302", rq("R302", "Please note that this means FABRICATED ITEMS from ROBOTS entered in previous"), "IS",
  "req.r302", "examples", scope="OUT_NOT_A_RULE")
S("st.9-6", "9", para("A FABRICATED ITEM is any COMPONENT or MECHANISM")[1], "IS", "ach.fabricated-item",
  "is a FABRICATED ITEM", rows=["ach.fabricated-item"])
S("st.9-7", "9", words(para("There are many reasons for the structure of the rules")[1], "The KOP is the collection"), "IS",
  "ach.kop-item", "is the KOP", rows=["ach.kop-item"])
ROBOT_SOFTWARE = thing("thing.robot-software-and-designs", "ROBOT software and designs", (R["R303"],),
                       ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (ROBOT,))
PUBLIC_BEFORE = state("ach.source-files-public-before-kickoff", "source files available publicly prior to Kickoff",
                      (R["R303"],), Actor.PART, involves=(ROBOT_SOFTWARE,), judge=INS)
R303 = rreq("req.r303", "Create new designs and software, unless they're public", (R["R303"],), ROBOT,
            involves=(own(ROBOT_SOFTWARE),), excludes=(own(PUBLIC_BEFORE),))
S("st.r303-1", "R303", rq("R303", "ROBOT software and designs created before Kickoff are only permitted",
                          "available publicly prior to Kickoff."), "MUST_NOT", "thing.robot",
  "use software and designs created before Kickoff", demand=["JUDGED"], when=["INSPECTION"],
  exceptions=[("LEFT_OUT", "if the source files ... are available publicly prior to Kickoff")],
  rows=["req.r303", "thing.robot-software-and-designs", "ach.source-files-public-before-kickoff"])
S("st.r303-2", "R303", rq("R303", "Example 1: A team realizes that the transmission"), "IS", "req.r303", "examples",
  scope="OUT_NOT_A_RULE")

# ---- 9.4 BUMPER Rules
# READING 9.4: the lead repeats the glossary BUMPER entry; that BUMPERS are required is R401's rows; the criteria
# are background.
S9_4 = section("9.4", "BUMPER Rules", "A BUMPER is a required assembly which attaches to the ROBOT frame.",
               coverage=Coverage.OUT_NOT_A_RULE)
background("st.9.4-1", "9.4", "A BUMPER is a required assembly which attaches", "minimize variety of BUMPERS",
           "minimize the amount of design challenge", "minimize cost of BUMPER materials",
           "maximize use of relatively ubiquitous materials")
CORNER_BUMPER = thing("thing.corner-bumper", "BUMPER on a side of an outside FRAME PERIMETER corner", (R["R401"],),
                      ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BUMPERS, FP_CORNER))
SIDE_UNCOVERED = thing("thing.frame-perimeter-side-unprotected", "stretch of a FRAME PERIMETER side not protected by "
                       "a BUMPER", (R["R401"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE,
                       (FP_SIDE,))
ROUND_SEGMENT = thing("thing.frame-perimeter-round-segment", "round or circular FRAME PERIMETER segment", (R["R401"],),
                      ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (FRAME_PERIMETER,))
ROUND_UNCOVERED = thing("thing.frame-perimeter-round-segment-unprotected", "stretch of a round FRAME PERIMETER segment "
                        "not protected by a BUMPER", (R["R401"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT,
                        Blank.NOT_APPLICABLE, (ROUND_SEGMENT,))
# READING R401: "not protected by a BUMPER" picks out stretches by a quality inspectors see (patterns same: 'that
# side fully covered').
R401 = (rlim("limit.r401-corners", "BUMPERS protect all outside corners", (R["R401"],), CORNER_EXPOSED, Measure.COUNT,
             most=Count(0), per=(Per.EACH_ROBOT,)),
        rlim("limit.r401-length", "at least 6 in. of BUMPER on each side of each outside corner", (R["R401"],),
             CORNER_BUMPER, Measure.LENGTH, least=inch(6), per=(Per.EACH_ITEM, FP_CORNER)),
        rlim("limit.r401-gap", "BUMPER extends to within 1/4 in. of the corner", (R["R401"],), CORNER_BUMPER,
             Measure.DISTANCE, most=inch(Fraction(1, 4)), per=(Per.EACH_ITEM, FP_CORNER), reference=own(FP_CORNER)),
        rlim("limit.r401-short-side", "a FRAME PERIMETER side shorter than 12 in. entirely protected", (R["R401"],),
             SIDE_UNCOVERED, Measure.LENGTH, most=Length(0), per=(Per.EACH_ITEM, FP_SIDE),
             conditions=(measured(FP_SIDE, Measure.LENGTH, per=(FP_SIDE,), most=inch(12), edges=Edges.BREAKS),)),
        rlim("limit.r401-round", "a round FRAME PERIMETER segment completely protected", (R["R401"],), ROUND_UNCOVERED,
             Measure.LENGTH, most=Length(0), per=(Per.EACH_ITEM, ROUND_SEGMENT)))
S("st.r401-1", "R401", rq("R401", "ROBOTS are required to use BUMPERS to protect all outside corners", "FRAME PERIMETER."),
  "MUST", "ach.frame-perimeter-corner-exposed", "protect", measure="COUNT", number=num(None, "0", "items"),
  when=["INSPECTION"], rows=["limit.r401-corners"])
S("st.r401-2", "R401", rq("R401", "For adequate protection, at least 6 in.", "(see Figure 9-3)"), "MUST",
  "thing.corner-bumper", "be placed", measure="LENGTH", number=num("6", None, "in"), when=["INSPECTION"],
  rows=["limit.r401-length", "thing.corner-bumper"])
S("st.r401-3", "R401", rq("R401", "and must extend to within ¼ in. (~6 mm) of the FRAME PERIMETER corner."), "MUST",
  "thing.corner-bumper", "extend to within", measure="DISTANCE", number=num(None, "1/4", "in"), when=["INSPECTION"],
  rows=["limit.r401-gap"], object=["thing.frame-perimeter-corner"])
S("st.r401-4", "R401", rq("R401", "If a FRAME PERIMETER side is shorter than 12 in.", "(see Figure 9-4)."), "MUST",
  "thing.frame-perimeter-side-unprotected", "be protected", measure="LENGTH", number=num(None, "0", "in"),
  conditions=[("AMOUNT", "a FRAME PERIMETER side is shorter than 12 in.")], when=["INSPECTION"],
  rows=["limit.r401-short-side", "thing.frame-perimeter-side-unprotected"], object=["thing.frame-perimeter-side"])
S("st.r401-5", "R401", rq("R401", "A round or circular FRAME PERIMETER", "completely protected by BUMPERS."), "MUST",
  "thing.frame-perimeter-round-segment-unprotected", "be protected", measure="LENGTH", number=num(None, "0", "in"),
  when=["INSPECTION"], rows=["limit.r401-round", "thing.frame-perimeter-round-segment",
                             "thing.frame-perimeter-round-segment-unprotected"])
S("st.r401-6", "R401", rq("R401", "The dimension defined in this rule is measured along the FRAME PERIMETER.",
                          "not included in the 6 in. (~16 cm) requirement."), "IS", "limit.r401-length",
  "measured along the FRAME PERIMETER", rows=["limit.r401-length"])
R402 = (rlim("limit.r402-bottom", "BUMPERS within the BUMPER ZONE (bottom)", (R["R402"],), BUMPERS, Measure.BOTTOM_ABOVE,
             least=Length(0), reference=Datum.FLAT_FLOOR),
        rlim("limit.r402-top", "BUMPERS within the BUMPER ZONE (top)", (R["R402"],), BUMPERS, Measure.TOP_ABOVE,
             most=inch(Fraction(15, 2)), reference=Datum.FLAT_FLOOR))
S("st.r402-1", "R402", rq("R402", "BUMPERS must be located entirely within the BUMPER ZONE", "standing normally on a flat floor."),
  "MUST", "thing.bumpers", "be located within", measure="TOP_ABOVE", number=num(None, "7 1/2", "in"),
  when=["INSPECTION"], rows=["limit.r402-bottom", "limit.r402-top", "zone.bumper-zone"],
  object=["limit.g103-bottom", "limit.g103-top"])
S("st.bumper-zone-1", "BUMPER ZONE", gquote("BUMPER ZONE"), "IS", "zone.bumper-zone", "is", measure="TOP_ABOVE",
  number=num(None, "7 1/2", "in"), rows=["zone.bumper-zone"])
S("st.r402-2", "R402", rq("R402", "BUMPERS do not have to be parallel to the floor.", "This violates this rule."), "IS",
  "limit.r402-top", "measured as if on a flat floor", rows=["limit.r402-top", "limit.r402-bottom"])
R403 = rreq("req.r403", "BUMPERS shouldn't move", (R["R403"],), ROBOT, involves=(own(BUMPERS), own(FRAME_PERIMETER)))
S("st.r403-1", "R403", rq("R403", "BUMPERS must not be articulated, relative to the FRAME PERIMETER."), "MUST_NOT",
  "thing.robot", "articulate BUMPERS", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r403"])
R404 = rreq("req.r404", "BUMPERS must come off", (R["R404"],), ROBOT, must=Must.MUST, involves=(own(BUMPERS),))
S("st.r404-1", "R404", rq("R404", "BUMPERS must be designed for quick and easy installation", "inspection and weighing."),
  "MUST", "thing.robot", "be designed for quick removal", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r404"])
S("st.r404-2", "R404", rq("R404", "As a guideline, BUMPERS should be able to be installed"), "IS", "req.r404",
  "guideline", scope="OUT_NOT_A_RULE")
BUMPER_MARKING = thing("thing.bumper-marking", "BUMPER marking visible when installed", (R["R405"],),
                       ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BUMPERS,))
TEAM_NUMBER = thing("thing.team-number", "team number on the BUMPERS", (R["R405"], R["R406"]), ThingKind.ROBOT_PART,
                    Belonging.EACH_ROBOT, Blank.NOT_STATED, (BUMPERS,))
BUMPER_FASTENER = thing("thing.bumper-fastener-marking", "hook-and-loop tape, snap fasteners, or functional equivalents",
                        (R["R405"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_STATED, (BUMPERS,))
FASTENER_BACKED = state("ach.bumper-fastener-backed-by-hard-parts", "backed by the hard parts of the BUMPER",
                        (R["R405"],), Actor.PART, involves=(BUMPER_FASTENER,), judge=INS)
FIRST_LOGO = thing("thing.bumper-first-logo", "FIRST logo on the BUMPERS", (R["R405"],), ThingKind.ROBOT_PART,
                   Belonging.EACH_ROBOT, Blank.NOT_STATED, (BUMPERS,))
FIRST_LOGO_WHITE = state("ach.first-logo-solid-white", "solid white FIRST logo", (R["R405"],), Actor.PART,
                         involves=(FIRST_LOGO,), judge=INS)
EXPOSED_FABRIC = thing("thing.bumper-exposed-fabric", "underlying fabric exposed at seams, corners, or folds",
                       (R["R405"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_STATED, (BUMPERS,))
EXPOSED_NARROW = state("ach.exposed-fabric-narrow", "narrow area of exposed fabric", (R["R405"],), Actor.PART,
                       involves=(EXPOSED_FABRIC,), judge=INS)
R405 = (rreq("req.r405-color", "BUMPERS indicate your ALLIANCE", (R["R405"],), ROBOT, must=Must.MUST,
             involves=(own(BUMPERS),)),
        rreq("req.r405-markings", "only these BUMPER markings", (R["R405"],), ROBOT, must=Must.ONLY_THESE,
             among=(BUMPER_MARKING,), involves=(own(TEAM_NUMBER), own(FASTENER_BACKED), own(FIRST_LOGO_WHITE),
                                                own(EXPOSED_NARROW))),
        rlim("limit.r405-logo", "FIRST logos between 4 3/4 in. and 5 1/4 in. wide", (R["R405"],), FIRST_LOGO,
             Measure.WIDTH, least=inch(Fraction(19, 4)), most=inch(Fraction(21, 4))))
S("st.r405-1", "R405", rq("R405", "Each ROBOT must be able to display red or blue BUMPERS", "MATCH Schedules)."), "MUST",
  "thing.robot", "display ALLIANCE color", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r405-color"])
S("st.r405-2", "R405", rq("R405", "BUMPER markings visible when installed on the ROBOT, other than the following, are prohibited:",
                          "corners, or folds."), "ONLY_THESE", "thing.robot", "display markings",
  among=["thing.bumper-marking"], when=["INSPECTION"],
  object=["thing.team-number:OWN", "ach.bumper-fastener-backed-by-hard-parts:OWN", "ach.first-logo-solid-white:OWN",
          "ach.exposed-fabric-narrow:OWN"],
  rows=["req.r405-markings", "thing.bumper-marking", "thing.team-number", "thing.bumper-fastener-marking",
        "ach.bumper-fastener-backed-by-hard-parts", "thing.bumper-first-logo", "ach.first-logo-solid-white",
        "thing.bumper-exposed-fabric", "ach.exposed-fabric-narrow"])
S("st.r405-c-1", "R405", rq("R405", "C. solid white FIRST logos between 4¾ in.", "CHARGED UP Virtual Kit), and"), "MUST",
  "thing.bumper-first-logo", "be wide", item="C", measure="WIDTH", number=num("4 3/4", "5 1/4", "in"),
  when=["INSPECTION"], rows=["limit.r405-logo"])
S("st.r405-3", "R405", rq("R405", "The FRAME PERIMETER facing surfaces of BUMPERS are not “displayed”"), "IS",
  "thing.bumper-marking", "not displayed", rows=["thing.bumper-marking"])
NUMERAL_STROKE = thing("thing.team-number-stroke", "stroke of a team number numeral", (R["R406"],), ThingKind.ROBOT_PART,
                       Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (TEAM_NUMBER,))
WHITE_ARABIC = state("ach.team-number-white-arabic-numerals", "white Arabic numerals", (R["R406"],), Actor.PART,
                     involves=(TEAM_NUMBER,), judge=INS)
WRAPPED_CORNER = thing("thing.team-number-wrapped-corner", "FRAME PERIMETER corner a team number wraps around",
                       (R["R406"],), ThingKind.FEATURE, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (FRAME_PERIMETER,))
R406 = (rreq("req.r406-visible", "Team number readable from any point of view", (R["R406"],), ROBOT, must=Must.MUST,
             involves=(own(TEAM_NUMBER),)),
        rreq("req.r406-numerals", "only white Arabic numerals", (R["R406"],), ROBOT, must=Must.ONLY_THESE,
             among=(TEAM_NUMBER,), involves=(own(WHITE_ARABIC),)),
        rlim("limit.r406-height", "numerals at least 4 in. high", (R["R406"],), TEAM_NUMBER, Measure.HEIGHT,
             least=inch(4)),
        rlim("limit.r406-stroke", "at least 1/2 in. in stroke width", (R["R406"],), NUMERAL_STROKE, Measure.WIDTH,
             least=inch(Fraction(1, 2))),
        rlim("limit.r406-corner", "not around sharp corners (less than 160 deg)", (R["R406"],), WRAPPED_CORNER,
             Measure.ANGLE, least=Angle(160)))
S("st.r406-1", "R406", rq("R406", "Team numbers must be displayed and positioned on the BUMPERS", "from any point of view"),
  "MUST", "thing.robot", "display team number", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r406-visible"])
S("st.r406-a-1", "R406", rq("R406", "A. consist of only white Arabic numerals"), "ONLY_THESE", "thing.robot",
  "consist of", item="A", among=["thing.team-number"], when=["INSPECTION"],
  object=["ach.team-number-white-arabic-numerals:OWN"],
  rows=["req.r406-numerals", "ach.team-number-white-arabic-numerals"])
S("st.r406-a-2", "R406", rq("R406", "at least 4 in. (~11 cm) high"), "MUST", "thing.team-number", "be high", item="A",
  measure="HEIGHT", number=num("4", None, "in"), when=["INSPECTION"], rows=["limit.r406-height"])
S("st.r406-a-3", "R406", rq("R406", "at least ½ in. (~13 mm) in stroke width,"), "MUST", "thing.team-number-stroke",
  "be wide", item="A", measure="WIDTH", number=num("1/2", None, "in"), when=["INSPECTION"],
  rows=["limit.r406-stroke", "thing.team-number-stroke"])
S("st.r406-a-4", "R406", rq("R406", "The ½ in. (~13 mm) stroke width requirement applies to the majority of the stroke.",
                            "the numbers are unambiguous."), "IS", "limit.r406-stroke", "majority of the stroke",
  rows=["limit.r406-stroke"])
S("st.r406-b-1", "R406", rq("R406", "B. must not wrap around sharp corners", "of the FRAME PERIMETER, and"), "MUST",
  "thing.team-number-wrapped-corner", "be at least", item="B", measure="ANGLE", number=num("160", None, "deg"),
  when=["INSPECTION"], rows=["limit.r406-corner", "thing.team-number-wrapped-corner"])
S("st.r406-c-1", "R406", rq("R406", "C. may not substitute logos or icons for numerals."), "ONLY_THESE", "thing.robot",
  "numerals only", item="C", among=["thing.team-number"], when=["INSPECTION"], rows=["req.r406-numerals"])
S("st.r406-2", "R406", rq("R406", "There is no prohibition against splitting team numbers"), "IS", "req.r406-visible",
  "advice", scope="OUT_NOT_A_RULE")
R407 = rlim("limit.r407", "BUMPER weight limit (each set, with its fasteners and attachment structures)", (R["R407"],),
            BUMPERS, Measure.MASS, most=Mass(15, "lb"))
S("st.r407-1", "R407", rq("R407", "Each set of BUMPERS", "no more than 15 lbs. (~6 kg)."), "MUST", "thing.bumpers",
  "weigh", measure="MASS", number=num(None, "15", "lb"), when=["INSPECTION"], rows=["limit.r407"])
S("st.r407-2", "R407", rq("R407", "If a multi-part attachment system is utilized"), "IS", "thing.bumpers",
  "attachment elements", rows=["limit.r407"], object=["thing.bumpers"])

BACKING = thing("thing.bumper-backing", "BUMPER wood backing", (R["R408"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT,
                Blank.NOT_APPLICABLE, (BUMPERS,))
NOODLE = thing("thing.pool-noodle", "pool noodle (BUMPER cushion)", (R["R408"],), ThingKind.ROBOT_PART,
               Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BUMPERS, BUMPER_SEGMENT))
CLOTH = thing("thing.bumper-cloth", "BUMPER cloth covering", (R["R408"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT,
              Blank.NOT_APPLICABLE, (BUMPERS,))
CLAMP = thing("thing.bumper-cloth-clamp", "metal angle or other fasteners clamping cloth", (R["R408"],),
              ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BUMPERS,))
BRACKET = thing("thing.bumper-bracket", "metal brackets or fasteners joining BUMPER segments", (R["R408"],),
                ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BUMPERS,))
ATTACHMENT = thing("thing.bumper-attachment", "BUMPER fastening system to the FRAME PERIMETER (removable fasteners)",
                   (R["R408"],), ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BUMPERS,))
SOFT_FASTENER = thing("thing.noodle-soft-fastener", "soft fasteners attaching pool noodles to the backing", (R["R408"],),
                      ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BUMPERS,))
HARD_PARTS = thing("thing.bumper-hard-parts", "hard BUMPER parts (A, E, F, G)", (R["R408"],), ThingKind.GROUPING,
                   Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, members=(BACKING, CLAMP, BRACKET, ATTACHMENT))
BUMPER_COMPONENT = thing("thing.bumper-component", "BUMPER construction element", (R["R408"],), ThingKind.ROBOT_PART,
                         Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BUMPERS,))
WOOD = {n: state(f"ach.backing-{n}", lab, (R["R408"],), Actor.PART, involves=(BACKING,), judge=INS)
        for n, lab in (("plywood", "plywood (sold by VENDORS as 3/4 in.)"), ("osb", "Oriented Strand Board (sold as 3/4 in.)"),
                       ("solid-wood", "solid wood"), ("balsa", "balsa"))}
NOODLE_SHAPE = {n: state(f"ach.pool-noodle-{n}", f"{n} pool noodle", (R["R408"],), Actor.PART, involves=(NOODLE,),
                         judge=INS) for n in ("round", "petal", "hex")}
R408 = (rreq("req.r408", "BUMPER construction: only these elements", (R["R408"],), ROBOT, must=Must.ONLY_THESE,
             among=(BUMPER_COMPONENT,), involves=(own(BACKING), own(NOODLE), own(CLOTH), own(CLAMP), own(BRACKET),
                                                  own(ATTACHMENT), own(SOFT_FASTENER), own(BUMPER_MARKING))),
        rreq("req.r408-a-material", "backed by plywood, OSB or solid wood (except balsa)", (R["R408"],), ROBOT,
             must=Must.ONLY_THESE, among=(BACKING,), involves=(own(WOOD["plywood"]), own(WOOD["osb"]),
                                                               own(WOOD["solid-wood"])),
             excludes=(own(WOOD["balsa"]),)),
        rlim("limit.r408-a-thickness", "3/4 in. thick (nominal) backing", (R["R408"],), BACKING, Measure.THICKNESS,
             least=inch(Fraction(3, 4)), most=inch(Fraction(3, 4)), basis=Basis.STATED_BY_MAKER),
        rlim("limit.r408-a-height", "backing 5 in. +/- 1/2 in. tall", (R["R408"],), BACKING, Measure.HEIGHT,
             least=inch(Fraction(9, 2)), most=inch(Fraction(11, 2))),
        rlim("limit.r408-b", "hard BUMPER parts at most 1 in. beyond the FRAME PERIMETER", (R["R408"],), HARD_PARTS,
             Measure.EXTENSION, most=inch(1), reference=own(FRAME_PERIMETER)),
        rlim("limit.r408-c-pair", "a stacked pair of pool noodles", (R["R408"],), NOODLE, Measure.COUNT, least=Count(2),
             most=Count(2), per=(BUMPER_SEGMENT,)),
        rreq("req.r408-c-shape", "round, petal, or hex pool noodles (solid or hollow)", (R["R408"],), ROBOT,
             must=Must.ONLY_THESE, among=(NOODLE,), involves=tuple(own(x) for x in NOODLE_SHAPE.values())),
        rlim("limit.r408-c-diameter", "2 1/2 in. pool noodles", (R["R408"],), NOODLE, Measure.DIAMETER,
             least=inch(Fraction(5, 2)), most=inch(Fraction(5, 2)), basis=Basis.STATED_BY_MAKER,
             or_meets=(Bound(basis=Basis.MEASURED, least=inch(Fraction(9, 4)), most=inch(Fraction(11, 4)),
                             edges=Edges.ALLOWED),)),
        rreq("req.r408-c-unmodified", "pool noodles not modified or deformed", (R["R408"],), ROBOT,
             involves=(own(NOODLE),)),
        rreq("req.r408-c-same", "pool noodles the same diameter, cross section, and density", (R["R408"],), ROBOT,
             must=Must.MUST, involves=(own(NOODLE),)),
        rreq("req.r408-d", "rugged, smooth cloth, no additional coating", (R["R408"],), ROBOT, must=Must.MUST,
             involves=(own(CLOTH),)),
        rreq("req.r408-d-enclose", "cloth completely encloses the wood and pool noodles", (R["R408"],), ROBOT,
             must=Must.MUST, involves=(own(CLOTH), own(BACKING), own(NOODLE))),
        rreq("req.r408-d-color", "fabric solid in color", (R["R408"],), ROBOT, must=Must.MUST, involves=(own(CLOTH),)),
        rreq("req.r408-g", "rigid fastening system to the FRAME PERIMETER", (R["R408"],), ROBOT, must=Must.MUST,
             involves=(own(ATTACHMENT), own(FRAME_PERIMETER))))
_r408 = QUOTES["R408"]["text"]
S("st.r408-1", "R408", rq("R408", "BUMPERS must be constructed as follows"), "ONLY_THESE", "thing.robot", "construct",
  among=["thing.bumper-component"], when=["INSPECTION"],
  rows=["req.r408", "thing.bumper-component", "thing.bumper-cloth", "thing.noodle-soft-fastener"])
S("st.r408-a-1", "R408", rq("R408", "A. be backed by ¾ in. thick (nominal, ~19mm)", "(with the exception of balsa)."),
  "ONLY_THESE", "thing.robot", "be backed by", item="A", among=["thing.bumper-backing"], when=["INSPECTION"],
  exceptions=[("LEFT_OUT", "with the exception of balsa")],
  rows=["req.r408-a-material", "thing.bumper-backing", "ach.backing-plywood", "ach.backing-osb", "ach.backing-solid-wood",
        "ach.backing-balsa"])
S("st.r408-a-2", "R408", rq("R408", "A. be backed by ¾ in. thick (nominal, ~19mm)", "thick (nominal, ~19mm)"), "MUST",
  "thing.bumper-backing", "be thick", item="A", measure="THICKNESS", number=num("3/4", "3/4", "in"),
  when=["INSPECTION"], rows=["limit.r408-a-thickness"])
S("st.r408-a-3", "R408", rq("R408", "by 5 in. ± ½ in. (~127 mm ± 12.7 mm) tall"), "MUST", "thing.bumper-backing",
  "be tall", item="A", measure="HEIGHT", number=num("4 1/2", "5 1/2", "in"), when=["INSPECTION"],
  rows=["limit.r408-a-height"])
S("st.r408-a-4", "R408", rq("R408", "Small clearance pockets to accommodate minor protrusions", "Plywood sold as ²³⁄₃₂” meets the requirements of A."),
  "IS", "limit.r408-a-thickness", "sold as", item="A", rows=["limit.r408-a-thickness", "req.r408-a-material"])
S("st.r408-b-1", "R408", rq("R408", "B. hard BUMPER parts allowed per A, E, F, and G", "(measured as shown in Figure 9-5)."),
  "MUST", "thing.bumper-hard-parts", "extend beyond", item="B", measure="EXTENSION", number=num(None, "1", "in"),
  when=["INSPECTION"], rows=["limit.r408-b", "thing.bumper-hard-parts"])
S("st.r408-c-1", "R408", rq("R408", "C. use a stacked pair of 2½ in.", "as the BUMPER cushion material (see Figure 9-7)."),
  "MUST", "thing.pool-noodle", "use a stacked pair", item="C", measure="COUNT", number=num("2", "2", "items"),
  when=["INSPECTION"], rows=["limit.r408-c-pair", "thing.pool-noodle"])
S("st.r408-c-2", "R408", rq("R408", "C. use a stacked pair of 2½ in.", "as the BUMPER cushion material (see Figure 9-7)."),
  "ONLY_THESE", "thing.robot", "use round, petal, or hex", item="C", among=["thing.pool-noodle"], when=["INSPECTION"],
  rows=["req.r408-c-shape", "ach.pool-noodle-round", "ach.pool-noodle-petal", "ach.pool-noodle-hex"])
S("st.r408-c-3", "R408", rq("R408", "“2½ in. (~63 mm) pool noodles” are pool noodles either sold as", "(~70 mm) diameter."),
  "MUST", "thing.pool-noodle", "be sold as or measure", item="C", measure="DIAMETER", number=num("2 1/2", "2 1/2", "in"),
  when=["INSPECTION"], rows=["limit.r408-c-diameter"])
S("st.r408-c-4", "R408", rq("R408", "All pool noodles used in a BUMPER set", "or deformed"), "MUST_NOT", "thing.robot",
  "modify or deform pool noodles", item="C", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-c-unmodified"])
S("st.r408-c-5", "R408", rq("R408", "and must be the same diameter, cross section, and density",
                            "all round hollow or all hex solid)."), "MUST", "thing.robot", "use the same pool noodles",
  item="C", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-c-same"])
S("st.r408-c-6", "R408", rq("R408", "Per R409 cushion material may extend beyond", "(e.g. tape compressing the pool noodles)."),
  "MAY", "thing.noodle-soft-fastener", "may be used", item="C", rows=["req.r408"])
S("st.r408-c-7", "R408", rq("R408", "All pool noodles used on a ROBOT must be the same in order", "a violation of C."), "IS",
  "req.r408-c-same", "intent", item="C", rows=["req.r408-c-same", "req.r408-c-unmodified"])
S("st.r408-d-1", "R408", rq("R408", "D. be covered with a rugged, smooth cloth", "not significantly altered)."), "MUST",
  "thing.robot", "be covered", item="D", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-d"])
S("st.r408-d-2", "R408", rq("R408", "Silk and bedding are not considered rugged cloths", "accommodate the corners and seams of BUMPERS."),
  "IS", "req.r408-d", "rugged cloth", item="D", rows=["req.r408-d"])
S("st.r408-d-3", "R408", rq("R408", "The cloth must completely enclose all exterior surfaces", "installed on the ROBOT."),
  "MUST", "thing.robot", "enclose", item="D", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-d-enclose"])
S("st.r408-d-4", "R408", rq("R408", "The fabric covering the BUMPERS must be solid in color."), "MUST", "thing.robot",
  "be solid in color", item="D", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-d-color"])
S("st.r408-e-1", "R408", rq("R408", "E. optionally use metal angle", "to clamp cloth."), "MAY", "thing.bumper-cloth-clamp",
  "may be used", item="E", rows=["req.r408", "thing.bumper-cloth-clamp"])
S("st.r408-f-1", "R408", rq("R408", "F. optionally use metal brackets", "(see Figure 9-6)."), "MAY", "thing.bumper-bracket",
  "may be used", item="F", rows=["req.r408", "thing.bumper-bracket"])
S("st.r408-g-1", "R408", rq("R408", "G. must attach to the FRAME PERIMETER of the ROBOT", "withstand vigorous game play."),
  "MUST", "thing.robot", "attach", item="G", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-g"])
S("st.r408-g-2", "R408", rq("R408", "All removable fasteners (e.g. bolts, locking pins, pip-pins, etc.) will be considered part of the BUMPERS."),
  "IS", "thing.bumper-attachment", "part of the BUMPERS", item="G", rows=["thing.bumper-attachment"])
R409 = rreq("req.r409", "Fill BUMPER corners with pool noodle material", (R["R409"],), ROBOT, must=Must.MUST,
            involves=(own(NOODLE), own(FP_CORNER)))
S("st.r409-1", "R409", rq("R409", "Corner joints between BUMPERS must be filled with pool noodle material."), "MUST",
  "thing.robot", "fill corners", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r409"])
BACKED_END = thing("thing.bumper-backed-end", "end of a BUMPER wood segment backed by the FRAME PERIMETER", (R["R410"],),
                   ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BACKING, BUMPER_SEGMENT))
BACKING_GAP = thing("thing.bumper-backing-gap", "gap between the backing material and the frame", (R["R410"],),
                    ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE, (BACKING,))
KEPT.append(dim("dim.bumper-backed-end-gap", "backed: 1/4 in. gap or less", (R["R410"],), BACKED_END, Measure.DISTANCE,
                band(most=inch(Fraction(1, 4))), own(FRAME_PERIMETER)))
R410 = (rreq("req.r410", "BUMPERS must be supported by the structure/frame", (R["R410"],), ROBOT, must=Must.MUST,
             involves=(own(BUMPERS), own(FRAME_PERIMETER))),
        rlim("limit.r410-ends", "at least 1/2 in. at each end of each wood segment backed", (R["R410"],), BACKED_END,
             Measure.LENGTH, least=inch(Fraction(1, 2)), per=(Per.EACH_ITEM, BUMPER_SEGMENT)),
        rlim("limit.r410-gap", "gap not more than 1/4 in. deep, or not more than 8 in. wide", (R["R410"],), BACKING_GAP,
             Measure.DEPTH, most=inch(Fraction(1, 4)), per=(Per.EACH_ITEM, BACKING_GAP),
             conditions=(measured(BACKING_GAP, Measure.WIDTH, per=(BACKING_GAP,), least=inch(8), edges=Edges.BREAKS),)))
S("st.r410-1", "R410", rq("R410", "BUMPERS must be supported by the structure/frame of the ROBOT", "(see Figure 9-9)."),
  "MUST", "thing.robot", "be supported", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r410"])
S("st.r410-2", "R410", rq("R410", "To be considered supported, a minimum of ½ in.", "permitted by R408-B."), "MUST",
  "thing.bumper-backed-end", "be backed", measure="LENGTH", number=num("1/2", None, "in"), when=["INSPECTION"],
  rows=["limit.r410-ends", "thing.bumper-backed-end", "dim.bumper-backed-end-gap"], object=["thing.bumper-segment"])
S("st.r410-3", "R410", rq("R410", "Additionally, any gap between the backing material and the frame:", "not more than 8 in. (~20 cm) wide"),
  "MUST", "thing.bumper-backing-gap", "be deep", measure="DEPTH", number=num(None, "1/4", "in"), when=["INSPECTION"],
  exceptions=[("ELSEWHERE", "B. not more than 8 in. (~20 cm) wide")], rows=["limit.r410-gap", "thing.bumper-backing-gap"])
S("st.r410-4", "R410", rq("R410", "The intent of this rule is to make sure the BUMPER wood"), "IS", "req.r410",
  "structure/frame", rows=["req.r410"])

# =====================================================================================================
# Pass 5 (robot holders): the power and control structure the robot tables count on (written before 9.5)
# =====================================================================================================
T9_1 = table_source("Table 9-1")
T9_2 = table_source("Table 9-2")


def part(ident, label, sources, part_of=(ROBOT,), copies=Blank.NOT_APPLICABLE, kind=ThingKind.ROBOT_PART, **kw) -> Thing:
    return thing(ident, label, sources, kind, Belonging.EACH_ROBOT, copies, part_of, **kw)


def group(ident, label, sources, members, **kw) -> Thing:
    return thing(ident, label, sources, ThingKind.GROUPING, Belonging.EACH_ROBOT, Blank.NOT_APPLICABLE,
                 members=tuple(members), **kw)


MAIN_BREAKER = part("thing.main-breaker", "120A main circuit breaker", (R["R609"], R["R612"]), copies=Blank.NOT_STATED)
ANDERSON = part("thing.anderson-sb-connector", "Anderson Power Products 2-pole SB connector pair", (R["R609"],))
MAIN_WIRE = part("thing.main-power-wire", "wire connecting battery, connectors, main breaker and PDP/PDH", (R["R609"],))
PDP = part("thing.pdp", "Power Distribution Panel (PDP)", (R["R609"], gloss("PDP")), copies=Blank.NOT_STATED)
PDH = part("thing.pdh", "Power Distribution Hub (PDH)", (R["R609"], gloss("PDH")), copies=Blank.NOT_STATED)
POWER_DIST = group("thing.power-distribution-device", "power distribution device (PDP/PDH)", (R["R609"],), (PDP, PDH))
BRANCH = part("thing.branch-circuit", "branch circuit (from a PDP/PDH channel)", (R["R621"], R["R610"]))
BREAKER = part("thing.circuit-breaker", "circuit breaker in the PDP/PDH", (R["R619"], R["R621"]), (BRANCH, PDP, PDH))
PDP_FUSE = part("thing.pdp-fuse", "fuse in the PDP", (R["R620"],), (BRANCH, PDP))
PDH_FUSE = part("thing.pdh-fuse", "fuse in the PDH", (R["R620"],), (BRANCH, PDH))
PROTECTION = group("thing.branch-protection", "circuit breaker or fuse on the PDP/PDH", (R["R621"],),
                   (BREAKER, PDP_FUSE, PDH_FUSE))
WIRE = part("thing.circuit-wire", "circuit wire", (R["R622"],), (BRANCH,))
PD_TERMINAL = part("thing.pd-load-terminal", "PDP/PDH protected 12VDC WAGO load terminal", (R["R610"], R["R618"]),
                   (PDP, PDH, BRANCH))
PDP_RIO_TERMINALS = part("thing.pdp-roborio-terminals", "PDP dedicated roboRIO supply terminals", (R["R615"],), (PDP,))
PDP_VRM_TERMINALS = part("thing.pdp-vrm-pcm-terminals", "PDP designated VRM/PCM/RPM supply terminals", (R["R617"],),
                         (PDP,))
# READING R615/R617: "non-switchable fused channel" names a kind of PDH channel (a product feature), not a quality.
PDH_FUSED = part("thing.pdh-fused-channel", "PDH non-switchable fused channel", (R["R615"], R["R617"]), (PDH,))
PDH_FUSED_FUSE = part("thing.pdh-fused-channel-fuse", "fuse in a PDH non-switchable fused channel", (R["R615"], R["R617"]),
                      (PDH_FUSED,))
PDH_SWITCHED = part("thing.pdh-switched-channel", "Power Distribution Hub (PDH) switched channel", (R["R503"],), (PDH,))
KEPT.append(dim("dim.pdh-fused-channel-numbers", "PDH non-switchable fused channels 20, 21, 22", (R["R615"], R["R617"]),
                PDH_FUSED, Measure.ID_NUMBER, band(least=IdNumber(20), most=IdNumber(22), exact=Exactness.EXACT)))
RIO_SUPPLY = part("thing.roborio-supply-circuit", "circuit powering the roboRIO", (R["R615"],))
RADIO_SUPPLY = part("thing.radio-supply-circuit", "circuit powering the wireless bridge", (R["R616"], R["R617"]))
ROBORIO = part("thing.roborio", "roboRIO", (R["R701"],), (ROBOT, RIO_SUPPLY, PDP_RIO_TERMINALS, PDH_FUSED),
               copies=Blank.NOT_STATED)
VRM = part("thing.vrm", "Voltage Regulator Module (VRM)", (R["R616"], gloss("VRM")),
           (BRANCH, RADIO_SUPPLY, PDP_VRM_TERMINALS, PDH_FUSED), copies=Blank.NOT_STATED)
RPM = part("thing.rpm", "Radio Power Module (RPM)", (R["R616"], gloss("RPM")), (RADIO_SUPPLY, PDP_VRM_TERMINALS, PDH_FUSED),
           copies=Blank.NOT_STATED)
VRM_12V_2A = part("thing.vrm-12v-2a-output", "VRM 12V 2A output", (R["R616"],), (VRM,))
RADIO = part("thing.radio", "wireless bridge (radio)", (R["R702"],), (ROBOT, RADIO_SUPPLY, VRM_12V_2A, RPM),
             copies=Blank.NOT_STATED)
PCM = part("thing.pcm", "Pneumatics Control Module (PCM)", (R["R503"], gloss("PCM")), (BRANCH, PDP_VRM_TERMINALS))
PH = part("thing.ph", "Pneumatic Hub (PH)", (R["R503"], gloss("PH")), (BRANCH, PDP_VRM_TERMINALS))
PNEUMATICS_CONTROLLER = group("thing.pneumatics-controller", "pneumatics controller (PCM/PH)", (R["R503"],), (PCM, PH))
PNEU_CHANNEL = part("thing.pneumatics-controller-channel", "PCM/PH solenoid channel", (R["R504"],), (PCM, PH))
PNEU_COMPRESSOR_OUT = part("thing.pneumatics-compressor-output", "PCM/PH compressor output", (R["R504"], R["R622"]),
                           (PCM, PH))
MC_NAMES = (("dmc-60", "DMC 60/DMC 60c Motor Controller"), ("jaguar", "Jaguar Motor Controller"),
            ("nidec-controller", "Nidec Dynamo, BLDC Motor with Controller (controller)"),
            ("sd540", "SD540 Motor Controller"), ("spark", "Spark Motor Controller"),
            ("spark-max", "Spark MAX Motor Controller"), ("talon-fx", "Talon FX Motor Controller"),
            ("talon", "Talon Motor Controller"), ("talon-srx", "Talon SRX Motor Controller"),
            ("venom-controller", "Venom Motor with Controller (controller)"), ("victor-884", "Victor 884 Motor Controller"),
            ("victor-888", "Victor 888 Motor Controller"), ("victor-sp", "Victor SP Motor Controller"),
            ("victor-spx", "Victor SPX Motor Controller"))
MC = {n: part(f"thing.mc-{n}", lab, (R["R503"],), (BRANCH,), copies=Blank.NOT_STATED) for n, lab in MC_NAMES}
MOTOR_CONTROLLER = group("thing.motor-controller", "motor controller", (R["R503"], R["R621"]), MC.values())
GENERAL_MC = [MC[n] for n, _ in MC_NAMES if n not in ("nidec-controller", "talon-fx", "venom-controller")]
SPIKE = part("thing.relay-spike", "Spike H-Bridge Relay", (R["R503"],), (BRANCH,), copies=Blank.NOT_STATED)
AD_RELAY = {n: part(f"thing.relay-ad-{n}", f"Automation Direct Relay {n}A (*6M{n}*)", (R["R503"], R["R621"]), (BRANCH,),
                    copies=Blank.NOT_STATED) for n in ("12", "25", "40")}
RELAY_MODULE = group("thing.relay-module", "relay module", (R["R503"],), (SPIKE, *AD_RELAY.values(), PDH_SWITCHED))
POWER_REGULATING = group("thing.power-regulating-device", "power regulating device", (R["R503"], R["R504"]),
                         (MOTOR_CONTROLLER, RELAY_MODULE, PNEUMATICS_CONTROLLER))
LOAD_HOLDERS = (*MC.values(), SPIKE, *AD_RELAY.values(), PDH_SWITCHED)
COTS_COMPUTER = part("thing.cots-computing-device", "COTS computing device", (R["R501"], R["R602"], T9_1),
                     copies=Blank.NOT_STATED)
COTS_SENSOR = part("thing.cots-sensor", "COTS sensor", (R["R501"], T9_1), copies=Blank.NOT_STATED)
CUSTOM_CIRCUIT = part("thing.custom-circuit", "CUSTOM CIRCUIT", (R["R614"], gloss("CUSTOM CIRCUIT")),
                      (BRANCH, *LOAD_HOLDERS, PNEU_CHANNEL), copies=Blank.NOT_STATED)
FAN = part("thing.fan", "fan", (R["R501"], R["R621"], T9_1), (BRANCH, *MC.values()), copies=Blank.NOT_STATED)

# ---- 9.5 Motors & Actuators: R501 (Table 9-1)
MOTOR_KIND = part("thing.motor-or-actuator", "motor or actuator", (R["R501"],))
# READING Table 9-2 prints some Table 9-1 motors under other names ("WCP RS775 Pro", "VEXpro BAG", "KOP Automotive
# Motors", "NeveRest", "Snow Blower Motor", "Nidec Dynamo BLDC Motor w/ Controller", "Playing With Fusion Venom",
# "CTR Electronics/VEX Falcon 500"): one Thing per kind, labelled as Table 9-1 prints it (patterns same).
MOTOR_ROWS = {1: "am-9015", 2: "neverest", 3: "am-pg", 4: "redline", 5: "snow-blower", 6: "banebots", 7: "cim",
              8: "falcon-500", 9: "kop-automotive", 10: "nidec-dynamo", 11: "venom", 12: "hd-hex", 13: "neo",
              14: "neo-550", 15: "bag", 16: "mini-cim", 17: "rs775-pro"}
MOTOR_GROUP_OF = {"redline": 1, "banebots": 1, "cim": 1, "neo": 1, "neo-550": 1, "mini-cim": 1, "rs775-pro": 1,
                  "am-9015": 2, "bag": 2, "am-pg": 3, "kop-automotive": 3, "neverest": 3, "snow-blower": 3,
                  "hd-hex": 3, "falcon-500": 5, "nidec-dynamo": 5, "venom": 5}
_MC_FOR = {1: GENERAL_MC, 2: GENERAL_MC, 3: GENERAL_MC + [SPIKE, *AD_RELAY.values()]}
MOTORS = {}
for _i, _n in MOTOR_ROWS.items():
    _row = TABLES["Table 9-1"]["rows"][_i]
    _grp = MOTOR_GROUP_OF[_n]
    _holders = {"falcon-500": [MC["talon-fx"]], "nidec-dynamo": [MC["nidec-controller"]],
                "venom": [MC["venom-controller"]]}.get(_n, _MC_FOR.get(_grp, []))
    MOTORS[_n] = part(f"thing.motor-{_n}", _row["values"][0], (T9_1, R["R501"], T9_2), tuple(_holders) or (ROBOT,),
                      copies=Blank.NOT_STATED)
    S(f"st.table-9-1-{_i}", "Table 9-1", _row["quote"], "IS", f"thing.motor-{_n}", "allowed motor",
      rows=[f"thing.motor-{_n}"], object=["req.r501"])
SOLENOID_ACT = part("thing.electrical-solenoid-actuator", "electrical solenoid actuator", (T9_1, R["R501"], T9_2),
                    (*LOAD_HOLDERS, PNEU_CHANNEL), copies=Blank.NOT_STATED)
HDD_MOTOR = part("thing.hard-drive-motor", "hard drive motor", (T9_1, R["R501"]), (COTS_COMPUTER,), copies=Blank.NOT_STATED)
VIBE_MOTOR = part("thing.vibration-autofocus-motor", "factory installed vibration or autofocus motor", (T9_1, R["R501"]),
                  (COTS_COMPUTER,), copies=Blank.NOT_STATED)
SERVO = part("thing.servo", "PWM COTS servo", (T9_1, R["R501"]), copies=Blank.NOT_STATED)
SENSOR_MOTOR = part("thing.sensor-motor", "motor integral to a COTS sensor", (T9_1, R["R501"]), (COTS_SENSOR,),
                    copies=Blank.NOT_STATED)
SENSOR_UNMODIFIED = state("ach.sensor-motor-unmodified", "its COTS sensor not modified except to facilitate mounting",
                          (T9_1, R["R501"]), Actor.PART, involves=(SENSOR_MOTOR,), judge=INS)
COMPRESSOR = part("thing.compressor", "compressor", (T9_1, R["R501"], T9_2), (SPIKE, *AD_RELAY.values(),
                                                                             PNEU_COMPRESSOR_OUT), copies=Blank.NOT_STATED)
LINEAR = part("thing.linear-actuator", "linear actuator", (T9_1, R["R501"], T9_2), (*GENERAL_MC, SPIKE, *AD_RELAY.values()),
              copies=Blank.NOT_STATED)
VALVE = part("thing.pneumatic-solenoid-valve", "pneumatic solenoid valve", (T9_2, R["R804"]),
             (SPIKE, *AD_RELAY.values(), PDH_SWITCHED, PNEU_CHANNEL), copies=Blank.NOT_STATED)
ALLOWED_ACTUATORS = (*MOTORS.values(), SOLENOID_ACT, FAN, HDD_MOTOR, VIBE_MOTOR, SERVO, COMPRESSOR, LINEAR)
R501 = (rreq("req.r501", "Allowable motors (Table 9-1)", (R["R501"], T9_1), ROBOT, must=Must.ONLY_THESE,
             among=(MOTOR_KIND,), involves=tuple(own(m) for m in ALLOWED_ACTUATORS) + (own(SENSOR_UNMODIFIED),)),
        rlim("limit.r501-solenoid-stroke", "solenoid actuator stroke at most 1 in. (nominal)", (R["R501"], T9_1),
             SOLENOID_ACT, Measure.TRAVEL, most=inch(1), basis=Basis.STATED_BY_MAKER),
        rlim("limit.r501-solenoid-power", "solenoid actuator rated input power at most 10 W at 12 V", (R["R501"], T9_1),
             SOLENOID_ACT, Measure.POWER, most=Power(10), basis=Basis.STATED_BY_MAKER,
             conditions=(measured(SOLENOID_ACT, Measure.VOLTAGE, least=Voltage(12), most=Voltage(12),
                                  basis=Basis.STATED_BY_MAKER),)),
        rreq("req.r501-solenoid-24v", "a solenoid actuator used at 24 V must be approved by the maker for 24 V",
             (R["R501"], T9_1), ROBOT, must=Must.MUST, involves=(own(SOLENOID_ACT),),
             conditions=(measured(SOLENOID_ACT, Measure.VOLTAGE, least=Voltage(24), most=Voltage(24)),)),
        rlim("limit.r501-fan-size", "fans at most 120 mm (nominal)", (R["R501"], T9_1), FAN, Measure.WIDTH,
             most=Length(120, "mm"), basis=Basis.STATED_BY_MAKER),
        rlim("limit.r501-fan-power", "fan rated input power at most 10 W at 12 V", (R["R501"], T9_1), FAN, Measure.POWER,
             most=Power(10), basis=Basis.STATED_BY_MAKER,
             conditions=(measured(FAN, Measure.VOLTAGE, least=Voltage(12), most=Voltage(12),
                                  basis=Basis.STATED_BY_MAKER),)),
        rlim("limit.r501-servo-cost", "PWM COTS servos with a retail cost < $75", (R["R501"], T9_1), SERVO, Measure.COST,
             most=Money(75), edges=Edges.BREAKS),
        rlim("limit.r501-compressor", "1 compressor", (R["R501"], T9_1), COMPRESSOR, Measure.COUNT, most=Count(1),
             per=(Per.EACH_ROBOT,)),
        rlim("limit.r501-linear-voltage", "linear actuators rated for 12 V", (R["R501"], T9_1), LINEAR, Measure.VOLTAGE,
             least=Voltage(12), most=Voltage(12), basis=Basis.STATED_BY_MAKER),
        rlim("limit.r501-linear-breaker", "linear actuator downstream of a breaker 20 A or less", (R["R501"], T9_1, T9_2,
                                                                                                  R["R504"]),
             BREAKER, Measure.CURRENT, most=Current(20), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, BRANCH),
             conditions=(count(LINEAR, (BRANCH,), least=1),)),
        rlim("limit.r501-neo-version", "REV Robotics NEO Brushless v1.0 or v1.1", (R["R501"], T9_1), MOTORS["neo"],
             Measure.VERSION, least=Version(1, 0), most=Version(1, 1)))
S("st.r501-1", "R501", rq("R501", "The only motors and actuators permitted include the following (in any quantity):"),
  "ONLY_THESE", "thing.robot", "use motors and actuators", among=["thing.motor-or-actuator"], when=["INSPECTION"],
  object=[f"{m.id}:OWN" for m in ALLOWED_ACTUATORS] + ["ach.sensor-motor-unmodified:OWN", "limit.r501-compressor",
          "limit.r501-fan-power", "limit.r501-fan-size", "limit.r501-linear-breaker", "limit.r501-linear-voltage",
          "limit.r501-neo-version", "limit.r501-servo-cost", "limit.r501-solenoid-power", "limit.r501-solenoid-stroke",
          "req.r501-solenoid-24v", "thing.cots-computing-device", "thing.cots-sensor", "thing.sensor-motor"],
  rows=["req.r501", "thing.motor-or-actuator"])
_t91 = TABLES["Table 9-1"]["rows"]
S("st.table-9-1-18", "Table 9-1", _t91[18]["quote"], "MUST", "thing.electrical-solenoid-actuator", "be rated",
  measure="POWER", number=num(None, "10", "W"), when=["INSPECTION"],
  rows=["thing.electrical-solenoid-actuator", "limit.r501-solenoid-power", "limit.r501-solenoid-stroke",
        "req.r501-solenoid-24v"])
S("st.table-9-1-19", "Table 9-1", _t91[19]["quote"], "MUST", "thing.fan", "be rated", measure="POWER",
  number=num(None, "10", "W"), when=["INSPECTION"], rows=["thing.fan", "limit.r501-fan-size", "limit.r501-fan-power"])
S("st.table-9-1-20", "Table 9-1", _t91[20]["quote"], "IS", "thing.hard-drive-motor", "allowed",
  rows=["thing.hard-drive-motor", "thing.cots-computing-device"])
S("st.table-9-1-21", "Table 9-1", _t91[21]["quote"], "IS", "thing.vibration-autofocus-motor", "allowed",
  rows=["thing.vibration-autofocus-motor"])
S("st.table-9-1-22", "Table 9-1", _t91[22]["quote"], "MUST", "thing.servo", "cost", measure="COST",
  number=num(None, "75", "USD", "BREAKS"), when=["INSPECTION"], rows=["thing.servo", "limit.r501-servo-cost"])
S("st.table-9-1-23", "Table 9-1", _t91[23]["quote"], "IS", "thing.sensor-motor", "allowed",
  rows=["thing.sensor-motor", "thing.cots-sensor", "ach.sensor-motor-unmodified"])
S("st.table-9-1-24", "Table 9-1", _t91[24]["quote"], "MUST", "thing.compressor", "count", measure="COUNT",
  number=num(None, "1", "items"), when=["INSPECTION"], rows=["thing.compressor", "limit.r501-compressor"])
S("st.table-9-1-25", "Table 9-1", _t91[25]["quote"], "MUST", "thing.circuit-breaker", "be rated", measure="CURRENT",
  number=num(None, "20", "A"), when=["INSPECTION"], object=["thing.branch-circuit"],
  rows=["thing.linear-actuator", "limit.r501-linear-voltage", "limit.r501-linear-breaker"])
S("st.table-9-1-13b", "Table 9-1", "REV-21-1650 (v1.0 or v1.1)", "MUST", "thing.motor-neo", "be version",
  measure="VERSION", number=num("1.0", "1.1", "version"), when=["INSPECTION"], rows=["limit.r501-neo-version"])
S("st.r501-2", "R501", rq("R501", "For servos, note that the roboRIO is limited", "Understanding Current Draw."), "IS",
  "thing.servo", "advice", scope="OUT_NOT_A_RULE")
S("st.r501-3", "R501", rq("R501", "AndyMark PG Gearmotors are sold with labeling"), "IS", "thing.motor-am-pg",
  "assemblies am-3651 through am-3656", rows=["thing.motor-am-pg"])

R502 = rreq("req.r502", "Don't modify motors (mostly)", (R["R502"],), ROBOT,
            involves=(own(MOTOR_KIND), own(SERVO), own(SOLENOID_ACT)))
S("st.r502-1", "R502", rq("R502", "The integral mechanical and electrical system of any motor must not be modified.",
                          "Maintenance recommended by the manufacturer."), "MUST_NOT", "thing.robot", "modify motors",
  demand=["JUDGED"], when=["INSPECTION"], exceptions=[("LEFT_OUT", "A. ... K. (kinds of work allowed: in the quote)")],
  rows=["req.r502"])
S("st.r502-2", "R502", rq("R502", "The intent of this rule is to allow teams to modify mounting tabs"), "IS", "req.r502",
  "intent", scope="OUT_NOT_A_RULE")

# R503: each actuator controlled by a power regulating device; only these devices (members allowed only in one use:
# that use on the list, or an allow-list each way for integral controllers: patterns only / version).
ACTUATORS_CONTROLLED = group("thing.actuators-needing-controller",
                             "actuators (except servos, fans, motors integral to sensors of COTS computing devices)",
                             (R["R503"],), (*MOTORS.values(), SOLENOID_ACT, COMPRESSOR, LINEAR, VALVE))
JAGUAR_PWM = state("ach.jaguar-pwm-only", "Jaguar connected to PWM only", (R["R503"],), Actor.PART,
                   involves=(MC["jaguar"],), judge=INS)
SWITCHED_CUSTOM = state("ach.pdh-switched-channel-non-actuator-custom", "PDH switched channel controlling only "
                        "non-actuator CUSTOM CIRCUITS", (R["R503"],), Actor.PART,
                        count(CUSTOM_CIRCUIT, (PDH_SWITCHED,), least=1), involves=(PDH_SWITCHED,))
REGULATORS = [x for x in (*MC.values(), SPIKE, *AD_RELAY.values(), PCM, PH) if x is not MC["jaguar"]]
R503 = (rreq("req.r503-controlled", "actuators controlled by a power regulating device", (R["R503"],),
             ACTUATORS_CONTROLLED, must=Must.MUST),
        rreq("req.r503", "only these power regulating devices", (R["R503"],), ROBOT, must=Must.ONLY_THESE,
             among=(POWER_REGULATING,), involves=tuple(own(x) for x in REGULATORS) + (own(JAGUAR_PWM),
                                                                                   own(SWITCHED_CUSTOM))),
        rreq("req.r503-falcon", "Falcon 500 only with its integral Talon FX", (R["R503"], T9_2), MOTORS["falcon-500"],
             must=Must.ONLY_THESE, among=(POWER_REGULATING,), involves=(own(MC["talon-fx"]),)),
        rreq("req.r503-talon-fx", "Talon FX controls its integral Falcon 500 only", (R["R503"], T9_2), MC["talon-fx"],
             must=Must.ONLY_THESE, among=(MOTOR_KIND,), involves=(own(MOTORS["falcon-500"]),)),
        rreq("req.r503-nidec", "Nidec Dynamo only with its integral controller", (R["R503"], T9_2), MOTORS["nidec-dynamo"],
             must=Must.ONLY_THESE, among=(POWER_REGULATING,), involves=(own(MC["nidec-controller"]),)),
        rreq("req.r503-nidec-controller", "Nidec controller controls its integral actuator only", (R["R503"], T9_2),
             MC["nidec-controller"], must=Must.ONLY_THESE, among=(MOTOR_KIND,), involves=(own(MOTORS["nidec-dynamo"]),)),
        rreq("req.r503-venom", "Venom only with its integral controller", (R["R503"], T9_2), MOTORS["venom"],
             must=Must.ONLY_THESE, among=(POWER_REGULATING,), involves=(own(MC["venom-controller"]),)),
        rreq("req.r503-venom-controller", "Venom controller controls its integral motor only", (R["R503"], T9_2),
             MC["venom-controller"], must=Must.ONLY_THESE, among=(MOTOR_KIND,), involves=(own(MOTORS["venom"]),)))
S("st.r503-1", "R503", rq("R503", "With the exception of servos, fans, or motors integral to sensors", "power regulating device."),
  "MUST", "thing.actuators-needing-controller", "be controlled by", demand=["JUDGED"], when=["INSPECTION"],
  exceptions=[("LEFT_OUT", "servos, fans, or motors integral to sensors of COTS computing devices")],
  rows=["req.r503-controlled", "thing.actuators-needing-controller"], object=["thing.power-regulating-device"])
S("st.r503-2", "R503", rq("R503", "The only power regulating devices for actuators permitted on the ROBOT include:",
                          "Pneumatic Hub (P/N REV-11-1852)."), "ONLY_THESE", "thing.robot", "use power regulating devices",
  among=["thing.power-regulating-device"], when=["INSPECTION"],
  rows=["req.r503", "thing.power-regulating-device", "thing.motor-controller", "thing.relay-module",
        "thing.pneumatics-controller", "thing.relay-spike", "thing.relay-ad-12", "thing.relay-ad-25", "thing.relay-ad-40",
        "thing.pcm", "thing.ph", "thing.pdh-switched-channel", "ach.jaguar-pwm-only",
        "ach.pdh-switched-channel-non-actuator-custom"] + [f"thing.mc-{n}" for n, _ in MC_NAMES])
for _m, _c, _k in (("falcon-500", "talon-fx", "g. Talon FX Motor Controller"),
                   ("nidec-dynamo", "nidec-controller", "c. Nidec Dynamo, BLDC Motor with Controller"),
                   ("venom", "venom-controller", "j. Venom Motor with Controller")):
    _q = rq("R503", _k, "only")
    _mreq = "req.r503-falcon" if _m == "falcon-500" else f"req.r503-{_m.split('-')[0]}"
    S(f"st.r503-{_m}", "R503", _q, "ONLY_THESE", f"thing.motor-{_m}", "be controlled only by",
      among=["thing.power-regulating-device"], when=["INSPECTION"], rows=[_mreq])
    S(f"st.r503-{_c}", "R503", _q, "ONLY_THESE", f"thing.mc-{_c}", "control only", among=["thing.motor-or-actuator"],
      when=["INSPECTION"], rows=[f"req.r503-{_c}"])
AD_NOT_PAIRED = rreq("req.r503-ad-relays", "Automation Direct Relays not wired together for bi-directional control",
                     (R["R503"],), ROBOT, involves=tuple(own(x) for x in AD_RELAY.values()))
S("st.r503-3", "R503", rq("R503", "Note: The Automation Direct Relays are single directional."), "MUST_NOT",
  "thing.robot", "wire together", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r503-ad-relays"])

# R504 and Table 9-2: what each kind of power regulating device may control (patterns unless / multiple / holder).
ELECTRICAL_LOAD = part("thing.electrical-load", "electrical load", (R["R504"], T9_2))
G1 = [MOTORS[n] for n in ("redline", "banebots", "cim", "neo", "neo-550", "mini-cim", "rs775-pro")]
G2 = [MOTORS[n] for n in ("am-9015", "bag")]
G3 = [MOTORS[n] for n in ("am-pg", "kop-automotive", "neverest", "snow-blower", "hd-hex")]
G5 = [MOTORS[n] for n in ("falcon-500", "nidec-dynamo", "venom")]
ALL_LOADS = group("thing.loads-table-9-2", "electrical loads (Table 9-2)", (T9_2,),
                  (*G1, *G2, *G3, LINEAR, *G5, COMPRESSOR, VALVE, SOLENOID_ACT, CUSTOM_CIRCUIT))
TWO_PER = group("thing.loads-up-to-2-per-controller", "loads up to 2 per controller", (T9_2,), (*G2, *G3))
UNNOTED_MC = group("thing.loads-1-per-motor-controller", "loads a motor controller drives 1 of (not noted)", (T9_2, R["R504"]),
                   (*G1, LINEAR, *G5))
UNNOTED_RM = group("thing.loads-1-per-relay-module", "loads a relay module drives 1 of (not noted)", (T9_2, R["R504"]),
                   (*G3, LINEAR, COMPRESSOR))
PER_CHANNEL = group("thing.loads-1-per-channel", "loads 1 per pneumatics controller channel", (T9_2,), (VALVE, SOLENOID_ACT))
R504 = (rreq("req.r504-mc", "what a motor controller may control (Table 9-2)", (R["R504"], T9_2), MOTOR_CONTROLLER,
             must=Must.ONLY_THESE, among=(ELECTRICAL_LOAD,),
             involves=tuple(own(x) for x in (*G1, *G2, *G3, LINEAR, *G5, SOLENOID_ACT, CUSTOM_CIRCUIT))),
        rreq("req.r504-rm", "what a relay module may control (Table 9-2)", (R["R504"], T9_2), RELAY_MODULE,
             must=Must.ONLY_THESE, among=(ELECTRICAL_LOAD,),
             involves=tuple(own(x) for x in (*G3, LINEAR, COMPRESSOR, VALVE, SOLENOID_ACT, CUSTOM_CIRCUIT))),
        rreq("req.r504-pc", "what a pneumatics controller may control (Table 9-2)", (R["R504"], T9_2),
             PNEUMATICS_CONTROLLER, must=Must.ONLY_THESE, among=(ELECTRICAL_LOAD,),
             involves=tuple(own(x) for x in (COMPRESSOR, VALVE, SOLENOID_ACT, CUSTOM_CIRCUIT))),
        rlim("limit.r504-mc-one", "a motor controller driving an un-noted load drives only 1 load", (R["R504"], T9_2),
             ALL_LOADS, Measure.COUNT, most=Count(1), per=(MOTOR_CONTROLLER,),
             conditions=(count(UNNOTED_MC, (MOTOR_CONTROLLER,), least=1),)),
        rlim("limit.r504-rm-one", "a relay module driving an un-noted load drives only 1 load", (R["R504"], T9_2),
             ALL_LOADS, Measure.COUNT, most=Count(1), per=(RELAY_MODULE,),
             conditions=(count(UNNOTED_RM, (RELAY_MODULE,), least=1),)),
        rlim("limit.r504-two", "up to 2 per controller", (T9_2, R["R504"]), TWO_PER, Measure.COUNT, most=Count(2),
             per=(MOTOR_CONTROLLER,)),
        rlim("limit.r504-channel", "1 per channel", (T9_2, R["R504"]), PER_CHANNEL, Measure.COUNT, most=Count(1),
             per=(PNEU_CHANNEL,)))
S("st.r504-1", "R504", rq("R504", "Each power regulating device may control electrical loads per Table 9-2."), "ONLY_THESE",
  "thing.power-regulating-device", "control", among=["thing.electrical-load"], when=["INSPECTION"],
  rows=["req.r504-mc", "req.r504-rm", "req.r504-pc", "thing.electrical-load"],
  object=["thing.loads-table-9-2", "limit.r501-linear-breaker", "limit.r504-channel", "limit.r504-two",
          "thing.pneumatics-compressor-output", "thing.pneumatics-controller-channel"])
S("st.r504-2", "R504", rq("R504", "Unless otherwise noted, each power regulating device shall control 1 and only 1 electrical load."),
  "MUST", "thing.loads-table-9-2", "control", measure="COUNT", number=num(None, "1", "items"), when=["INSPECTION"],
  rows=["limit.r504-mc-one", "limit.r504-rm-one", "thing.loads-1-per-motor-controller", "thing.loads-1-per-relay-module"])
_t92 = TABLES["Table 9-2"]["rows"]
_t92_rows = {1: ["req.r504-mc", "limit.r504-mc-one"], 2: ["req.r504-mc", "limit.r504-two"],
             3: ["req.r504-mc", "req.r504-rm", "limit.r504-two", "limit.r504-rm-one", "thing.loads-up-to-2-per-controller"],
             4: ["req.r504-mc", "req.r504-rm", "limit.r501-linear-breaker"],
             5: ["req.r504-mc"],
             6: ["req.r504-rm", "req.r504-pc"], 7: ["req.r504-rm", "req.r504-pc", "limit.r504-channel"],
             8: ["req.r504-mc", "req.r504-rm", "req.r504-pc", "limit.r504-channel", "thing.loads-1-per-channel"],
             9: ["req.r504-mc", "req.r504-rm", "req.r504-pc"]}
_t92_objects = {1: [x.id for x in G1] + ["thing.loads-1-per-motor-controller", "thing.loads-table-9-2",
                                         "thing.electrical-load"],
                2: [x.id for x in G2], 3: [x.id for x in G3] + ["thing.loads-1-per-relay-module"],
                4: ["thing.linear-actuator"],
                5: [x.id for x in G5] + ["req.r503-falcon", "req.r503-nidec", "req.r503-venom", "req.r503-talon-fx",
                                         "req.r503-nidec-controller", "req.r503-venom-controller"],
                6: ["thing.compressor"], 7: ["thing.pneumatic-solenoid-valve"],
                8: ["thing.electrical-solenoid-actuator"], 9: ["thing.custom-circuit"]}
for _i, _rows in _t92_rows.items():
    _num = {2: ("2", "items"), 3: ("2", "items"), 4: ("20", "A"), 7: ("1", "items"), 8: ("1", "items")}.get(_i)
    S(f"st.table-9-2-{_i}", "Table 9-2", _t92[_i]["quote"], "ONLY_THESE", "thing.power-regulating-device",
      "may control", among=["thing.electrical-load"], when=["INSPECTION"], rows=_rows,
      object=_t92_objects[_i])

SERVO_CONNECTION = part("thing.servo-connection", "what a servo is connected to", (R["R505"],), (SERVO,))
RIO_PWM = part("thing.roborio-pwm-port", "roboRIO PWM port", (R["R505"], R["R712"]), (ROBORIO,))
SPARTAN = part("thing.spartan-sensor-board", "WCP Spartan Sensor Board (P/N WCP-0045)", (R["R505"], R["R713"]),
               copies=Blank.NOT_STATED)
SPARTAN_PWM = part("thing.spartan-pwm-port", "Spartan Sensor Board PWM port", (R["R505"],), (SPARTAN,))
SERVO_MODULE = part("thing.servo-power-module", "REV Robotics Servo Power Module (P/N REV-11-1144)", (R["R505"],),
                    copies=Blank.NOT_STATED)
R505 = (rreq("req.r505", "Control servos safely: connected only to these", (R["R505"],), SERVO, must=Must.ONLY_THESE,
             among=(SERVO_CONNECTION,), involves=(own(RIO_PWM), own(SPARTAN_PWM), own(SERVO_MODULE))),
        rlim("limit.r505-one", "servo connected to only 1 of these", (R["R505"],), SERVO_CONNECTION, Measure.COUNT,
             most=Count(1), per=(SERVO,)))
S("st.r505-1", "R505", rq("R505", "Servos must be connected to, and only to, 1 of the following:",
                          "REV Robotics Servo Power Module (P/N REV-11-1144)."), "ONLY_THESE", "thing.servo",
  "be connected to", among=["thing.servo-connection"], when=["INSPECTION"],
  rows=["req.r505", "thing.servo-connection", "thing.roborio-pwm-port", "thing.spartan-sensor-board",
        "thing.spartan-pwm-port", "thing.servo-power-module"])
S("st.r505-2", "R505", rq("R505", "Servos must be connected to, and only to, 1 of the following:"), "MUST",
  "thing.servo-connection", "be only 1", measure="COUNT", number=num(None, "1", "items"), when=["INSPECTION"],
  rows=["limit.r505-one"])

# ---- 9.6 Power Distribution ("the rules in this section apply at all times while at the event": ALWAYS, and every
# row cites 9.6; R603 and R604 are OUT_EVENT)
ALWAYS_ = (Stage.ALWAYS,)


def plim(ident, label, key, *a, extra=(), **k) -> Limit:
    return rlim(ident, label, (R[key], S9_6, *extra), *a, when=ALWAYS_, **k)


def preq(ident, label, key, *a, extra=(), **k) -> Requirement:
    return rreq(ident, label, (R[key], S9_6, *extra), *a, when=ALWAYS_, **k)


AW = ["ALWAYS"]
BATTERY_KIND = part("thing.battery-kind", "battery (any)", (R["R605"],))
SLA = state("ach.battery-non-spillable-sla", "non-spillable sealed lead acid (SLA)", (R["R601"],), Actor.PART,
            involves=(BATTERY,), judge=INS)
BATTERY_SIDES = [part(f"thing.battery-side-{n}", f"battery nominal dimension {n}", (R["R601"],), (BATTERY,),
                      kind=ThingKind.FEATURE, copies=1) for n in ("a", "b", "c")]
R601 = (plim("limit.r601-count", "1 and only 1 ROBOT battery", "R601", BATTERY, Measure.COUNT, least=Count(1),
             most=Count(1), per=(Per.EACH_ROBOT,)),
        preq("req.r601-type", "non-spillable sealed lead acid (SLA)", "R601", ROBOT, must=Must.ONLY_THESE,
             among=(BATTERY,), involves=(own(SLA),)),
        plim("limit.r601-voltage", "nominal voltage 12 V", "R601", BATTERY, Measure.VOLTAGE, least=Voltage(12),
             most=Voltage(12), basis=Basis.STATED_BY_MAKER),
        plim("limit.r601-capacity", "nominal capacity at 20-hour rate 17 to 18.2 Ah", "R601", BATTERY, Measure.CHARGE,
             least=Charge(17, "Ah"), most=Charge(Fraction(91, 5), "Ah"), basis=Basis.STATED_BY_MAKER,
             conditions=(measured(BATTERY, Measure.DURATION, least=Duration(20, "h"), most=Duration(20, "h"),
                                  basis=Basis.STATED_BY_MAKER),)),
        preq("req.r601-shape", "shape: rectangular", "R601", ROBOT, must=Must.MUST, involves=(own(BATTERY),)),
        *[plim(f"limit.r601-dimension-{n}", f"nominal dimension {v} in. +/- .1 in.", "R601", side, Measure.LENGTH,
               least=inch(v), most=inch(v), tolerance=inch(Fraction(1, 10)))
          for n, v, side in (("a", Fraction(71, 10), BATTERY_SIDES[0]), ("b", Fraction(3), BATTERY_SIDES[1]),
                             ("c", Fraction(33, 5), BATTERY_SIDES[2]))],
        plim("limit.r601-weight", "nominal weight 11 to 14.5 lb", "R601", BATTERY, Measure.MASS, least=Mass(11, "lb"),
             most=Mass(Fraction(29, 2), "lb"), basis=Basis.STATED_BY_MAKER),
        preq("req.r601-terminals", "terminals: nut and bolt style", "R601", ROBOT, must=Must.MUST, involves=(own(BATTERY),)))
_r601 = rq("R601", "The only legal source of electrical energy", "with the following specifications:")
S("st.r601-1", "R601", _r601, "MUST", "thing.battery", "be 1 and only 1", measure="COUNT", number=num("1", "1", "items"),
  when=AW, rows=["limit.r601-count", "thing.battery"])
S("st.r601-2", "R601", _r601, "ONLY_THESE", "thing.robot", "be SLA", among=["thing.battery"], when=AW,
  rows=["req.r601-type", "ach.battery-non-spillable-sla"])
S("st.r601-a-1", "R601", rx("R601", "A. Nominal voltage: 12V"), "MUST", "thing.battery", "voltage", item="A",
  measure="VOLTAGE", number=num("12", "12", "V"), when=AW, rows=["limit.r601-voltage"])
S("st.r601-b-1", "R601", rx("R601", "B. Nominal capacity at 20-hour discharge rate: minimum 17Ah, maximum 18.2Ah"), "MUST",
  "thing.battery", "capacity", item="B", measure="CHARGE", number=num("17", "18.2", "Ah"), when=AW,
  conditions=[("AMOUNT", "at 20-hour discharge rate")], rows=["limit.r601-capacity"])
S("st.r601-c-1", "R601", rx("R601", "C. Shape: Rectangular"), "MUST", "thing.robot", "battery shape", item="C",
  demand=["JUDGED"], when=AW, rows=["req.r601-shape"])
S("st.r601-d-1", "R601", rx("R601", "D. Nominal Dimensions: 7.1 in. x 3 in. x 6.6 in., +/- .1 in. for each dimension"),
  "MUST", "thing.battery-side-a", "dimension", item="D", measure="LENGTH", number=num("7.1", "7.1", "in"), when=AW,
  rows=["limit.r601-dimension-a", "limit.r601-dimension-b", "limit.r601-dimension-c", "thing.battery-side-a",
        "thing.battery-side-b", "thing.battery-side-c"])
S("st.r601-e-1", "R601", rx("R601", "E. Nominal weight: 11lbs. to 14.5 lbs."), "MUST", "thing.battery", "weigh", item="E",
  measure="MASS", number=num("11", "14.5", "lb"), when=AW, rows=["limit.r601-weight"])
S("st.r601-f-1", "R601", rx("R601", "F. Terminals: Nut and bolt style"), "MUST", "thing.robot", "battery terminals",
  item="F", demand=["JUDGED"], when=AW, rows=["req.r601-terminals"])
S("st.r601-3", "R601", rq("R601", "Examples of batteries which meet these criteria include:", "(P/N DURA12-18NB)."), "IS",
  "req.r601-type", "examples", scope="OUT_NOT_A_RULE")
S("st.r601-4", "R601", rq("R601", "Teams should be aware that they may be asked to provide documentation"), "IS",
  "req.r601-type", "documentation and charging", scope="OUT_EVENT")
USB_PACK = part("thing.usb-battery-pack", "COTS USB battery pack", (R["R602"],), copies=Blank.NOT_STATED)
USB_PORT = part("thing.usb-battery-pack-port", "USB battery pack output port", (R["R602"],), (USB_PACK,))
CAMERA = part("thing.self-contained-camera", "self-contained camera", (R["R602"],), copies=Blank.NOT_STATED)
DEVICE_BATTERY = part("thing.device-battery", "battery integral to a COTS computing device or self-contained camera",
                      (R["R602"],), (COTS_COMPUTER, CAMERA), copies=Blank.NOT_STATED)
PERIPHERAL = part("thing.cots-peripheral", "peripheral COTS input or output device connected to the COTS computing device",
                  (R["R602"],), (COTS_COMPUTER,), copies=Blank.NOT_STATED)
POWERED_KIND = part("thing.battery-powered-device", "device powered by an R602 battery", (R["R602"],))
R602_BATTERIES = group("thing.r602-batteries", "batteries allowed per R602", (R["R602"],), (USB_PACK, DEVICE_BATTERY))
R602 = (plim("limit.r602-capacity", "USB battery pack capacity 100 Wh or less", "R602", USB_PACK, Measure.ENERGY,
             most=Energy(100, "Wh"), basis=Basis.STATED_BY_MAKER),
        plim("limit.r602-port-voltage", "5 V per port", "R602", USB_PORT, Measure.VOLTAGE, least=Voltage(5),
             most=Voltage(5), basis=Basis.STATED_BY_MAKER),
        plim("limit.r602-port-current", "2.5 A max output per port", "R602", USB_PORT, Measure.CURRENT,
             most=Current(Fraction(5, 2)), basis=Basis.STATED_BY_MAKER),
        preq("req.r602-use", "R602 batteries power only COTS computing devices and their peripherals", "R602",
             R602_BATTERIES, must=Must.ONLY_THESE, among=(POWERED_KIND,), involves=(own(COTS_COMPUTER), own(PERIPHERAL))),
        preq("req.r602-a", "securely fastened to the ROBOT", "R602", R602_BATTERIES, must=Must.MUST),
        preq("req.r602-b", "connected only using unmodified COTS cables", "R602", R602_BATTERIES, must=Must.MUST))
S("st.r602-1", "R602", rq("R602", "COTS USB battery packs with a capacity of 100Wh or less", "(20000mAh at 5V)"), "MUST",
  "thing.usb-battery-pack", "capacity", measure="ENERGY", number=num(None, "100", "Wh"), when=AW,
  rows=["limit.r602-capacity", "thing.usb-battery-pack"])
S("st.r602-2", "R602", rq("R602", "and 5V, 2.5 Amp max output per port"), "MUST", "thing.usb-battery-pack-port", "output",
  measure="CURRENT", number=num(None, "2.5", "A"), when=AW,
  rows=["limit.r602-port-voltage", "limit.r602-port-current", "thing.usb-battery-pack-port"])
S("st.r602-3", "R602", rq("R602", "or batteries integral to and part of a COTS computing device", "connected to the COTS computing device"),
  "ONLY_THESE", "thing.r602-batteries", "power", among=["thing.battery-powered-device"], when=AW,
  rows=["req.r602-use", "thing.device-battery", "thing.self-contained-camera", "thing.cots-peripheral",
        "thing.battery-powered-device", "thing.r602-batteries"], object=["thing.cots-computing-device"])
S("st.r602-a-1", "R602", rx("R602", "A. securely fastened to the ROBOT,"), "MUST", "thing.r602-batteries", "be fastened",
  item="A", demand=["JUDGED"], when=AW, rows=["req.r602-a"])
S("st.r602-b-1", "R602", rx("R602", "B. connected only using unmodified COTS cables, and"), "MUST", "thing.r602-batteries",
  "be connected", item="B", demand=["JUDGED"], when=AW, rows=["req.r602-b"])
S("st.r602-c-1", "R602", rx("R602", "C. charged according to manufacturer recommendations."), "MUST",
  "thing.r602-batteries", "be charged", item="C", scope="OUT_EVENT")
S("st.r602-4", "R602", rq("R602", "A COTS computing device is a non-roboRIO device"), "IS", "thing.cots-computing-device",
  "is", rows=["thing.cots-computing-device"])
R605 = preq("req.r605", "Batteries are not ballast: only R601 and R602 batteries", "R605", ROBOT, must=Must.ONLY_THESE,
            among=(BATTERY_KIND,), involves=(own(BATTERY), own(USB_PACK), own(DEVICE_BATTERY)))
S("st.r605-1", "R605", rq("R605", "No batteries other than those allowed per R601 and R602", "to supply power."),
  "ONLY_THESE", "thing.robot", "carry batteries", among=["thing.battery-kind"], when=AW,
  object=["thing.battery:OWN", "thing.usb-battery-pack:OWN", "thing.device-battery:OWN"],
  rows=["req.r605", "thing.battery-kind"])
S("st.r605-2", "R605", rq("R605", "For example, teams may not use additional batteries"), "IS", "req.r605", "example",
  scope="OUT_NOT_A_RULE")
R606 = preq("req.r606", "Secure the battery", "R606", ROBOT, must=Must.MUST, involves=(own(BATTERY),))
S("st.r606-1", "R606", rq("R606", "The ROBOT battery must be secured"), "MUST", "thing.robot", "secure the battery",
  demand=["JUDGED"], when=AW, rows=["req.r606"])
R607 = preq("req.r607", "Insulate battery connections", "R607", ROBOT, must=Must.MUST,
            involves=(own(BATTERY), own(MAIN_BREAKER)))
S("st.r607-1", "R607", rq("R607", "Each electrical terminal on the ROBOT battery"), "MUST", "thing.robot",
  "insulate terminals", demand=["JUDGED"], when=AW, rows=["req.r607"])
# READING R608: "stored at the start of a MATCH" is the moment the allow-list applies (when=MATCH_START), not a quality;
# "non-electrical" is judged by inspectors (the kind of energy, not a measured amount); batteries are R601/R605's list.
ENERGY_KIND = part("thing.stored-energy-source", "non-electrical source of energy",
                   (R["R608"],))
ENERGY = {n: part(f"thing.energy-{n}", lab, (R["R608"],), copies=Blank.NOT_STATED)
          for n, lab in (("compressed-air", "compressed air stored in the pneumatic system (charged per R806, R807)"),
                         ("altitude", "change in the altitude of the ROBOT center of gravity"),
                         ("deformation", "storage achieved by deformation of ROBOT parts"),
                         ("gas-shocks", "closed-loop COTS pneumatic (gas) shocks"),
                         ("pneumatic-wheels", "air-filled (pneumatic) wheels"))}
R608 = rreq("req.r608", "Limit non-battery energy", (R["R608"], S9_6), ROBOT, must=Must.ONLY_THESE,
            among=(ENERGY_KIND,), involves=tuple(own(x) for x in ENERGY.values()), when=START)
S("st.r608-1", "R608", rq("R608", "Non-electrical sources of energy used by the ROBOT", "air-filled (pneumatic) wheels."),
  "ONLY_THESE", "thing.robot", "store energy", among=["thing.stored-energy-source"], when=["MATCH_START"],
  rows=["req.r608", "thing.stored-energy-source"] + [x.id for x in ENERGY.values()])
MAIN_BREAKER_LISTED = part("thing.main-breaker-listed", "Cooper Bussman CB185-120, CB185F-120, CB285-120, CB285F-120, "
                           "CB285120F or Optifuse 153120, 253120", (R["R609"],), copies=Blank.NOT_STATED)
KEPT.append(dim("dim.main-breaker-rating", "120 A", (R["R609"], R["R612"]), MAIN_BREAKER, Measure.CURRENT,
                band(Current(120), Current(120), Current(120), Exactness.EXACT)))
R609 = (plim("limit.r609-anderson", "a single pair of Anderson SB connectors", "R609", ANDERSON, Measure.COUNT,
             least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,)),
        plim("limit.r609-breaker", "the 1 main 120A breaker", "R609", MAIN_BREAKER, Measure.COUNT, least=Count(1),
             most=Count(1), per=(Per.EACH_ROBOT,)),
        preq("req.r609-breaker-model", "main breaker of the listed P/Ns", "R609", ROBOT, must=Must.ONLY_THESE,
             among=(MAIN_BREAKER,), involves=(own(MAIN_BREAKER_LISTED),)),
        plim("limit.r609-pd", "the 1 power distribution device (PDP or PDH)", "R609", POWER_DIST, Measure.COUNT,
             least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,)),
        preq("req.r609-pd-model", "PDP (am-2856, 217-4244, 14-806880) or PDH (REV-11-1850)", "R609", ROBOT,
             must=Must.ONLY_THESE, among=(POWER_DIST,), involves=(own(PDP), own(PDH))),
        plim("limit.r609-wire", "6 AWG copper wire or larger", "R609", MAIN_WIRE, Measure.WIRE_GAUGE, most=WireGauge(6)),
        preq("req.r609-path", "copper; no additional devices or modifications", "R609", ROBOT, must=Must.MUST,
             involves=(own(MAIN_WIRE), own(ANDERSON), own(MAIN_BREAKER), own(POWER_DIST))))
S("st.r609-1", "R609", rq("R609", "The 1 ROBOT battery, a single pair of Anderson Power Products", "2-pole SB type connectors,"),
  "MUST", "thing.anderson-sb-connector", "be a single pair", measure="COUNT", number=num("1", "1", "items"), when=AW,
  rows=["limit.r609-anderson", "thing.anderson-sb-connector"])
S("st.r609-2", "R609", rq("R609", "the 1 main 120-amp (120A) surface mount circuit breaker", "253120),"), "MUST",
  "thing.main-breaker", "be the 1 main breaker", measure="COUNT", number=num("1", "1", "items"), when=AW,
  rows=["limit.r609-breaker", "req.r609-breaker-model", "thing.main-breaker", "thing.main-breaker-listed",
        "dim.main-breaker-rating"])
S("st.r609-3", "R609", rq("R609", "and the 1 power distribution device", "P/N REV-11-1850)"), "MUST",
  "thing.power-distribution-device", "be 1", measure="COUNT", number=num("1", "1", "items"), when=AW,
  rows=["limit.r609-pd", "req.r609-pd-model", "thing.power-distribution-device", "thing.pdp", "thing.pdh"])
S("st.r609-4", "R609", rq("R609", "shall be connected with 6 AWG (7 SWG or 16 mm2) copper wire or larger", "as shown in Figure 9-10."),
  "MUST", "thing.main-power-wire", "be", measure="WIRE_GAUGE", number=num(None, "6", "AWG"), when=AW,
  rows=["limit.r609-wire", "req.r609-path", "thing.main-power-wire"])
S("st.r609-5", "R609", rq("R609", "“SB type” refers to SB type only", "mate with the red SB50 connector."), "IS",
  "thing.anderson-sb-connector", "SB type", rows=["thing.anderson-sb-connector"])
TERMINAL_PAIRS = part("thing.pd-terminal-connection", "connection of a circuit to a PDP/PDH load terminal pair",
                      (R["R610"],), (BRANCH,))
R610 = plim("limit.r610", "1 breaker per circuit: a single protected WAGO load terminal pair", "R610", PD_TERMINAL,
            Measure.COUNT, least=Count(1), most=Count(1), per=(BRANCH,))
S("st.r610-1", "R610", rq("R610", "All circuits, with the exceptions of those listed in R615 and R617", "not the M6 cap screws."),
  "MUST", "thing.pd-load-terminal", "be a single pair", measure="COUNT", number=num("1", "1", "items"), when=AW,
  exceptions=[("ELSEWHERE", "those listed in R615 and R617")],
  rows=["limit.r610", "thing.pd-load-terminal", "thing.pd-terminal-connection", "thing.branch-circuit"])
APP_POST = part("thing.app-connector-post", "(+) or (-) post within the APP connector attached to the PDP/PDH", (R["R611"],),
                (ANDERSON,))
R611 = (preq("req.r611", "wiring and electrical devices isolated from the ROBOT frame", "R611", ROBOT, must=Must.MUST,
             involves=(own(COMPONENT),)),
        preq("req.r611-frame", "the ROBOT frame not used to carry current", "R611", ROBOT),
        plim("limit.r611", "more than 120 ohm from either APP post to any point on the ROBOT", "R611", APP_POST,
             Measure.RESISTANCE, least=Resistance(120), edges=Edges.BREAKS, reference=own(ROBOT)))
S("st.r611-1", "R611", rq("R611", "All wiring and electrical devices shall be electrically isolated from the ROBOT frame."),
  "MUST", "thing.robot", "isolate", demand=["JUDGED"], when=AW, rows=["req.r611"])
S("st.r611-2", "R611", rq("R611", "The ROBOT frame must not be used to carry electrical current."), "MUST_NOT",
  "thing.robot", "carry current", demand=["JUDGED"], when=AW, rows=["req.r611-frame"])
S("st.r611-3", "R611", rq("R611", "Compliance with this rule is checked by observing", "any point on the ROBOT."), "MUST",
  "thing.app-connector-post", "resistance", measure="RESISTANCE", number=num("120", None, "ohm", "BREAKS"), when=AW,
  rows=["limit.r611", "thing.app-connector-post"])
S("st.r611-4", "R611", rq("R611", "All legal motor controllers with metal cases are electrically isolated."), "IS",
  "req.r611", "notes", rows=["req.r611"])
R612 = preq("req.r612", "120A breaker quickly and safely accessible", "R612", ROBOT, must=Must.MUST,
            involves=(own(MAIN_BREAKER),))
S("st.r612-1", "R612", rq("R612", "The 120A circuit breaker must be quickly and safely accessible", "exterior of the ROBOT."),
  "MUST", "thing.robot", "be accessible", demand=["JUDGED"], when=AW, rows=["req.r612"], object=["thing.main-breaker"])
# READING R612: "the only 120A circuit breaker allowed" counts every breaker on the ROBOT rated 120 A (the main one
# among them), not only the one in the main power path, which R609 already counts.
ANY_BREAKER = part("thing.any-circuit-breaker", "circuit breaker (anywhere on the ROBOT)", (R["R612"],))
BREAKER_120 = state("ach.breaker-rated-120a", "circuit breaker rated 120 A", (R["R612"],), Actor.PART,
                    measured(ANY_BREAKER, Measure.CURRENT, least=Current(120), most=Current(120),
                             basis=Basis.STATED_BY_MAKER), involves=(ANY_BREAKER,))
R612_ONLY = plim("limit.r612-only", "the only 120A circuit breaker on the ROBOT", "R612", BREAKER_120, Measure.COUNT,
                 most=Count(1), per=(Per.EACH_ROBOT,))
S("st.r612-2", "R612", rq("R612", "This is the only 120A circuit breaker allowed on the ROBOT."), "MUST",
  "ach.breaker-rated-120a", "be the only", measure="COUNT", number=num(None, "1", "items"), when=AW,
  rows=["limit.r612-only", "ach.breaker-rated-120a", "thing.any-circuit-breaker"], object=["dim.main-breaker-rating"])
S("st.r612-3", "R612", rq("R612", "Examples considered not “quickly and safely accessible”"), "IS", "req.r612",
  "examples", scope="OUT_NOT_A_RULE")
R613 = preq("req.r613", "Electrical system must be inspectable", "R613", ROBOT, must=Must.MUST,
            involves=(own(POWER_DIST), own(BREAKER)))
S("st.r613-1", "R613", rq("R613", "The PDP/PDH, associated wiring, and all circuit breakers must be visible"),
  "MUST", "thing.robot", "be visible for inspection", demand=["JUDGED"], when=AW, rows=["req.r613"])
R614 = plim("limit.r614", "CUSTOM CIRCUITS no more than 24 V", "R614", CUSTOM_CIRCUIT, Measure.VOLTAGE, most=Voltage(24),
            extra=(R["R203"],))
S("st.r614-1", "R614", rq("R614", "Any active electrical item that is not an actuator", "is considered a CUSTOM CIRCUIT."),
  "IS", "thing.custom-circuit", "is", rows=["thing.custom-circuit"])
S("st.r614-2", "R614", rq("R614", "CUSTOM CIRCUITS shall not produce voltages exceeding 24V."), "MUST",
  "thing.custom-circuit", "produce", measure="VOLTAGE", number=num(None, "24", "V"), when=AW, rows=["limit.r614"])
S("st.r203-i-1", "R203", rq("R203", "i. circuitry used to create voltages in excess of 24 Volts,"), "MUST",
  "thing.custom-circuit", "create voltages", measure="VOLTAGE", number=num(None, "24", "V"), when=AW,
  rows=["limit.r614"])
FUSED_LOADS = group("thing.pdh-fused-channel-loads", "loads on a PDH fused channel", (R["R615"], R["R617"]),
                    (ROBORIO, VRM, RPM))
R615 = (preq("req.r615", "roboRIO powered from the PDP dedicated terminals or a PDH fused channel", "R615", ROBORIO,
             must=Must.ONLY_THESE, among=(RIO_SUPPLY,), involves=(own(PDP_RIO_TERMINALS), own(PDH_FUSED))),
        plim("limit.r615-fuse", "10A fuse in the PDH fused channel", "R615", PDH_FUSED_FUSE, Measure.CURRENT,
             least=Current(10), most=Current(10), basis=Basis.STATED_BY_MAKER, extra=(R["R617"],)),
        plim("limit.r615-only-load", "no other electrical load on that channel", "R615", FUSED_LOADS, Measure.COUNT,
             most=Count(1), per=(PDH_FUSED,), extra=(R["R617"],)))
S("st.r615-1", "R615", rq("R615", "The roboRIO power input must be connected to either:", "B. the terminals of 1 of the non-switchable fused channels on the PDH (20,21,22)"),
  "ONLY_THESE", "thing.roborio", "be connected to", among=["thing.roborio-supply-circuit"], when=AW,
  rows=["req.r615", "thing.roborio-supply-circuit", "thing.pdp-roborio-terminals", "thing.pdh-fused-channel",
        "dim.pdh-fused-channel-numbers"])
S("st.r615-2", "R615", rq("R615", "with a 10A fuse installed in the associated fuse holder."), "MUST",
  "thing.pdh-fused-channel-fuse", "be", measure="CURRENT", number=num("10", "10", "A"), when=AW,
  rows=["limit.r615-fuse", "thing.pdh-fused-channel-fuse"])
S("st.r615-3", "R615", rq("R615", "No other electrical load shall be connected to that channel."), "MUST",
  "thing.pdh-fused-channel-loads", "be the only load", measure="COUNT", number=num(None, "1", "items"), when=AW,
  rows=["limit.r615-only-load", "thing.pdh-fused-channel-loads"])
R616 = (preq("req.r616", "radio powered by a VRM 12V 2A output or an RPM", "R616", RADIO, must=Must.ONLY_THESE,
             among=(RADIO_SUPPLY,), involves=(own(VRM_12V_2A), own(RPM))),
        plim("limit.r616-only-load", "the radio the only load on the VRM 12V 2A terminals", "R616", RADIO, Measure.COUNT,
             most=Count(1), per=(VRM_12V_2A,)))
S("st.r616-1", "R616", rq("R616", "The wireless bridge (radio) power must be supplied by either:", "“18-24v POE” Ethernet port on the wireless bridge."),
  "ONLY_THESE", "thing.radio", "be supplied by", among=["thing.radio-supply-circuit"], when=AW,
  rows=["req.r616", "thing.radio-supply-circuit", "thing.vrm-12v-2a-output", "thing.rpm"], object=["thing.vrm"])
S("st.r616-2", "R616", rq("R616", "and must be the only load connected to those terminals"), "MUST", "thing.radio",
  "be the only load", measure="COUNT", number=num(None, "1", "items"), when=AW, rows=["limit.r616-only-load"])
S("st.r616-3", "R616", rq("R616", "Note that this prohibits using any other active POE injector device"), "IS",
  "req.r616", "no other active POE injector", rows=["req.r616"])
R617 = (preq("req.r617", "radio power device on the PDP designated terminals or a PDH fused channel", "R617", RADIO_SUPPLY,
             must=Must.ONLY_THESE, among=(POWER_DIST,), involves=(own(PDP_VRM_TERMINALS), own(PDH_FUSED))),
        preq("req.r617-terminals", "only the radio power device and a single PCM or PH on the PDP designated terminals",
             "R617", PDP_VRM_TERMINALS, must=Must.ONLY_THESE, among=(ELECTRICAL_LOAD,),
             involves=(own(VRM), own(RPM), own(PCM), own(PH))),
        plim("limit.r617-pcm", "a single PCM or PH on the PDP designated terminals", "R617", PNEUMATICS_CONTROLLER,
             Measure.COUNT, most=Count(1), per=(PDP_VRM_TERMINALS,)))
S("st.r617-1", "R617", rq("R617", "The device supplying power to the wireless bridge per R616 must be connected to either:",
                          "the designated supply terminals at the end of the PDP, as shown in Figure 9-14."),
  "ONLY_THESE", "thing.radio-supply-circuit", "be connected to", among=["thing.power-distribution-device"], when=AW,
  rows=["req.r617", "thing.pdp-vrm-pcm-terminals"])
S("st.r617-2", "R617", rq("R617", "With the exception of a single CTR Electronics Pneumatics Control Module", "these PDP terminals."),
  "ONLY_THESE", "thing.pdp-vrm-pcm-terminals", "hold", among=["thing.electrical-load"], when=AW,
  rows=["req.r617-terminals", "limit.r617-pcm"])
S("st.r617-3", "R617", rq("R617", "B. the terminals of 1 of the non-switchable fused channels on the PDH (20,21,22) with a 10A fuse",
                          "No other electrical load shall be connected to that channel."), "MUST",
  "thing.pdh-fused-channel-fuse", "be", measure="CURRENT", number=num("10", "10", "A"), when=AW,
  rows=["limit.r615-fuse", "limit.r615-only-load", "req.r617"],
  object=["dim.pdh-fused-channel-numbers", "thing.pdh-fused-channel", "thing.pdh-fused-channel-loads"])
WIRE_ON_TERMINAL = part("thing.wire-on-pd-terminal", "wire connected to a PDP/PDH terminal", (R["R618"],), (PD_TERMINAL,))
R618 = plim("limit.r618", "only 1 wire to each PDP/PDH terminal", "R618", WIRE_ON_TERMINAL, Measure.COUNT, most=Count(1),
            per=(PD_TERMINAL,))
S("st.r618-1", "R618", rq("R618", "Only 1 wire shall be connected to each terminal on the PDP/PDH."), "MUST",
  "thing.wire-on-pd-terminal", "be connected", measure="COUNT", number=num(None, "1", "items"), when=AW,
  rows=["limit.r618", "thing.wire-on-pd-terminal"], object=["thing.pd-load-terminal"])
S("st.r618-2", "R618", rq("R618", "If multi-point distribution of circuit power is needed"), "IS", "limit.r618", "splice",
  rows=["limit.r618"])
BREAKER_KINDS = {n: part(f"thing.breaker-{n}", lab, (R["R619"],), (BRANCH, PDP, PDH), copies=Blank.NOT_STATED)
                 for n, lab in (("vb3-at2", "Snap Action VB3-A Series or AT2-A, terminal style F57"),
                                ("mx5", "Snap Action MX5-A or MX5-L Series"),
                                ("rev-ato", "REV Robotics ATO auto-resetting breaker"))}
LISTED_BREAKERS = group("thing.listed-breakers", "breakers permitted in the PDP/PDH", (R["R619"],), BREAKER_KINDS.values())
R619 = (preq("req.r619", "only these circuit breakers in the PDP/PDH", "R619", POWER_DIST, must=Must.ONLY_THESE,
             among=(BREAKER,), involves=tuple(own(x) for x in BREAKER_KINDS.values())),
        plim("limit.r619", "40A rating or lower", "R619", LISTED_BREAKERS, Measure.CURRENT, most=Current(40),
             basis=Basis.STATED_BY_MAKER))
S("st.r619-1", "R619", rq("R619", "The only circuit breakers permitted for use in the PDP/PDH are:", "40A rating or lower."),
  "ONLY_THESE", "thing.power-distribution-device", "hold breakers", among=["thing.circuit-breaker"], when=AW,
  rows=["req.r619", "thing.listed-breakers"] + [x.id for x in BREAKER_KINDS.values()], object=["thing.circuit-breaker"])
S("st.r619-2", "R619", rx("R619", "40A rating or lower"), "MUST", "thing.listed-breakers", "be rated",
  measure="CURRENT", number=num(None, "40", "A"), when=AW, rows=["limit.r619"])
ATM_FUSE = part("thing.atm-fuse", "mini automotive blade fuse (ATM style)", (R["R620"],), (BRANCH, PDP, PDH),
                copies=Blank.NOT_STATED)
FUSE_KIND = part("thing.pd-fuse-kind", "fuse in the PDP/PDH", (R["R620"],), (PDP, PDH))
PDH_FUSE_OVER_15 = state("ach.pdh-fuse-over-15a", "PDH fuse rated over 15 A", (R["R620"],), Actor.PART,
                         measured(PDH_FUSE, Measure.CURRENT, least=Current(15), basis=Basis.STATED_BY_MAKER,
                                  edges=Edges.BREAKS), involves=(PDH_FUSE,))
R620 = (preq("req.r620", "only mini automotive blade fuses (ATM style) in the PDP/PDH", "R620", POWER_DIST,
             must=Must.ONLY_THESE, among=(FUSE_KIND,), involves=(own(ATM_FUSE),)),
        preq("req.r620-a", "PDP fuse value matching the value printed on its fuse holder", "R620", ROBOT, must=Must.MUST,
             involves=(own(PDP_FUSE),)),
        plim("limit.r620-b", "PDH fuses 15A or lower (circuit with no PCM or PH)", "R620", PDH_FUSE, Measure.CURRENT,
             most=Current(15), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, BRANCH),
             conditions=(count(PNEUMATICS_CONTROLLER, (BRANCH,), most=0),)),
        plim("limit.r620-b-pcm", "PDH fuse powering a PCM or PH: 20A or lower", "R620", PDH_FUSE, Measure.CURRENT,
             most=Current(20), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, BRANCH),
             conditions=(count(PNEUMATICS_CONTROLLER, (BRANCH,), least=1),)),
        plim("limit.r620-b-single", "a single PDH fuse over 15A", "R620", PDH_FUSE_OVER_15, Measure.COUNT, most=Count(1),
             per=(Per.EACH_ROBOT,)))
S("st.r620-1", "R620", rq("R620", "The only fuses permitted for use in the PDP/PDH are mini automotive blade fuses",
                          "with the following values:"), "ONLY_THESE", "thing.power-distribution-device", "hold fuses",
  among=["thing.pd-fuse-kind"], when=AW, rows=["req.r620", "thing.atm-fuse", "thing.pd-fuse-kind"])
S("st.r620-a-1", "R620", rx("R620", "A. for the PDP, values matching the value printed on the device’s corresponding fuse holder and"),
  "MUST", "thing.robot", "match the printed value", item="A", demand=["JUDGED"], when=AW,
  rows=["req.r620-a", "thing.pdp-fuse"])
S("st.r620-b-1", "R620", rx("R620", "B. for the PDH, 15A or lower"), "MUST", "thing.pdh-fuse", "be rated", item="B",
  measure="CURRENT", number=num(None, "15", "A"), when=AW, rows=["limit.r620-b", "thing.pdh-fuse"])
S("st.r620-b-2", "R620", rx("R620", "with the exception of a single 20A fuse for powering a PCM or PH."), "MUST",
  "thing.pdh-fuse", "be rated", item="B", measure="CURRENT", number=num(None, "20", "A"), when=AW,
  rows=["limit.r620-b-pcm", "limit.r620-b-single", "ach.pdh-fuse-over-15a"])
S("st.r620-2", "R620", rq("R620", "Note that these fuses must be pressed very firmly"), "IS", "req.r620", "advice",
  scope="OUT_NOT_A_RULE")

# R621 and Table 9-3: per branch circuit, its protection's rating by the kind of device on it, how many, and nothing else.
T9_3 = table_source("Table 9-3")
T9_4 = table_source("Table 9-4")
RADIO_ON = RADIO
BRANCH_KINDS = {"mc": tuple(MC.values()), "custom": (CUSTOM_CIRCUIT,), "ad40": (AD_RELAY["40"],), "fan": (FAN,),
                "spike": (SPIKE,), "ad25": (AD_RELAY["25"],), "pcm": (PCM, PH), "extra": (VRM, PCM, PH),
                "ad12": (AD_RELAY["12"],)}
ALL_BRANCH_DEVICES = (*MC.values(), CUSTOM_CIRCUIT, AD_RELAY["40"], FAN, SPIKE, AD_RELAY["25"], PCM, PH, VRM,
                      AD_RELAY["12"])
R621_ROWS = (  # table row, key, rating (A), quantity per breaker, extra conditions
    (1, "mc", 40, 1, ()), (2, "custom", 40, None, ()), (3, "ad40", 40, 1, ()), (4, "fan", 20, None, ()),
    (5, "spike", 20, 1, ()), (6, "ad25", 20, 1, ()),
    (7, "pcm", 20, 1, (count(COMPRESSOR, (BRANCH,), least=1),)),
    (8, "extra", 20, 3, (count(RADIO_ON, (BRANCH,), most=0), count(COMPRESSOR, (BRANCH,), most=0))),
    (9, "ad12", 10, 1, ()))
R621 = [plim("limit.r621-one-protection", "1 and only 1 circuit breaker or fuse per branch circuit", "R621", PROTECTION,
             Measure.COUNT, least=Count(1), most=Count(1), per=(BRANCH,))]
R621_GROUPS = []
for _i, _k, _amps, _qty, _extra in R621_ROWS:
    _kinds = BRANCH_KINDS[_k]
    _kind_group = _kinds[0] if len(_kinds) == 1 else group(f"thing.branch-kind-{_k}", f"Table 9-3 row {_i} devices",
                                                           (T9_3,), _kinds)
    if len(_kinds) > 1:
        R621_GROUPS.append(_kind_group)
    _on = (count(_kind_group, (BRANCH,), least=1), *_extra)
    _others = group(f"thing.branch-not-{_k}", f"other branch circuit loads (Table 9-3 row {_i})", (T9_3,),
                    [x for x in ALL_BRANCH_DEVICES if x not in _kinds])
    R621_GROUPS.append(_others)
    _rows = [plim(f"limit.r621-{_k}-rating", f"{_kind_group.label}: protection up to {_amps}A", "R621", PROTECTION,
                  Measure.CURRENT, most=Current(_amps), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, BRANCH),
                  conditions=_on, extra=(T9_3,)),
             plim(f"limit.r621-{_k}-others", f"no other load on a {_kind_group.label} circuit", "R621", _others,
                  Measure.COUNT, most=Count(0), per=(BRANCH,), conditions=_on, extra=(T9_3,))]
    if _qty:
        _rows.append(plim(f"limit.r621-{_k}-quantity", f"{_kind_group.label}: {_qty} per breaker", "R621", _kind_group,
                          Measure.COUNT, most=Count(_qty), per=(BRANCH,), conditions=_extra, extra=(T9_3,)))
    R621 += _rows
    S(f"st.table-9-3-{_i}", "Table 9-3", tq("Table 9-3", _i), "MUST", "thing.branch-protection", "be rated",
      measure="CURRENT", number=num(None, str(_amps), "A"), when=AW,
      rows=[r.id for r in _rows] + [_others.id] + ([_kind_group.id] if len(_kinds) > 1 else []),
      object=[x.id for x in _kinds])
S("st.r621-1", "R621", rq("R621", "Each branch circuit must be protected by 1 and only 1 circuit breaker or fuse", "per Table 9-3."),
  "MUST", "thing.branch-protection", "protect", measure="COUNT", number=num("1", "1", "items"), when=AW,
  rows=["limit.r621-one-protection", "thing.branch-protection", "thing.branch-circuit", "thing.circuit-breaker"],
  object=[r.id for r in R621[1:]] + ["thing.fan", "thing.motor-controller", "thing.relay-ad-12", "thing.relay-ad-25",
                                     "thing.relay-ad-40"])
S("st.r621-2", "R621", rq("R621", "No other electrical load can be connected to the breaker or fuse supplying this circuit."),
  "MUST", "thing.branch-circuit", "hold no other load", measure="COUNT", number=num(None, "0", "items"), when=AW,
  rows=[r.id for r in R621 if r.id.endswith("-others")])
S("st.r621-3", "R621", rq("R621", "This rule does not prohibit the use of smaller value breakers"), "IS", "limit.r621-mc-rating",
  "smaller breakers allowed", rows=["limit.r621-mc-rating"])

# R622 and Table 9-4: wire size by the protection band, and for named wire runs (a merged cell over named runs is
# one Limit on a GROUPING; over bands, one Limit per band: patterns merged / overlap).
FUSES = group("thing.pd-fuses", "PDP/PDH fuses", (R["R622"],), (PDP_FUSE, PDH_FUSE))
VRM_5V_2A = part("thing.vrm-5v-2a-output", "VRM 5V 2A output", (R["R622"],), (VRM,))
SIGNAL = part("thing.signal-level-circuit", "SIGNAL LEVEL circuit", (R["R622"], gloss("SIGNAL LEVEL")))
SIGNAL_SOURCE = part("thing.signal-level-source", "source of a SIGNAL LEVEL circuit", (R["R622"],), (SIGNAL,))
RUNS = {n: part(f"thing.wire-{n}", lab, (R["R622"], T9_4), holders)
        for n, lab, holders in (("pdp-terminals-to-vrm-pcm", "wire between the PDP dedicated terminals and the VRM/RPM or PCM/PH",
                                 (PDP_VRM_TERMINALS,)),
                                ("compressor-output", "compressor output wire from the PCM/PH", (PNEU_COMPRESSOR_OUT,)),
                                ("pdh-to-pcm", "wire between the PDH and PCM/PH", (PCM, PH)),
                                ("to-roborio", "wire between the PDP/PDH and the roboRIO", (RIO_SUPPLY,)),
                                ("pdh-to-vrm-rpm", "wire between the PDH and VRM/RPM", (VRM, RPM)),
                                ("vrm-2a", "VRM 2A circuit wire", (VRM_12V_2A, VRM_5V_2A)),
                                ("pwm-output", "roboRIO PWM port output wire", (RIO_PWM,)),
                                ("signal", "SIGNAL LEVEL circuit wire", (SIGNAL,)))}
ALL_WIRES = group("thing.robot-wires", "ROBOT wires", (R["R622"],), (WIRE, *RUNS.values(), MAIN_WIRE))
MAKER_WIRE = state("ach.wire-maker-fitted", "wire recommended by the device maker or originally attached to a legal device",
                   (R["R622"], R["R624"]), Actor.PART, involves=(ALL_WIRES,), judge=INS)
RUNS_18 = group("thing.wire-runs-18awg", "named wire runs at 18 AWG (Table 9-4)", (T9_4,),
                (RUNS["pdp-terminals-to-vrm-pcm"], RUNS["compressor-output"], RUNS["pdh-to-pcm"]))
RUNS_22 = group("thing.wire-runs-22awg", "named wire runs at 22 AWG (Table 9-4)", (T9_4,),
                (RUNS["to-roborio"], RUNS["pdh-to-vrm-rpm"]))


def band_on(holder, lo, hi, lo_edge=Edges.ALLOWED):
    if lo is None:
        return (measured(holder, Measure.CURRENT, per=(BRANCH,), most=Current(hi), basis=Basis.STATED_BY_MAKER),)
    return (measured(holder, Measure.CURRENT, per=(BRANCH,), least=Current(lo), most=Current(hi),
                     basis=Basis.STATED_BY_MAKER),)


def wire_lim(ident, label, subject, awg, per=(Per.EACH_ITEM,), conditions=()):
    return plim(ident, label, "R622", subject, Measure.WIRE_GAUGE, most=WireGauge(awg), per=per, conditions=conditions,
                excludes=(MAKER_WIRE,), extra=(T9_4,))


R622 = (wire_lim("limit.r622-31-40", "31-40A breaker protected circuit: 12 AWG", WIRE, 12, (Per.EACH_ITEM, BRANCH),
                 band_on(BREAKER, 31, 40)),
        wire_lim("limit.r622-21-30", "21-30A breaker protected circuit: 14 AWG", WIRE, 14, (Per.EACH_ITEM, BRANCH),
                 band_on(BREAKER, 21, 30)),
        wire_lim("limit.r622-6-20", "6-20A breaker protected circuit: 18 AWG", WIRE, 18, (Per.EACH_ITEM, BRANCH),
                 band_on(BREAKER, 6, 20)),
        wire_lim("limit.r622-fuse-11-20", "11-20A fuse protected circuit: 18 AWG", WIRE, 18, (Per.EACH_ITEM, BRANCH),
                 band_on(FUSES, 11, 20)),
        wire_lim("limit.r622-runs-18", "named runs: 18 AWG", RUNS_18, 18),
        wire_lim("limit.r622-runs-22", "named runs: 22 AWG", RUNS_22, 22),
        wire_lim("limit.r622-5", "5A or less breaker protected circuit: 22 AWG", WIRE, 22, (Per.EACH_ITEM, BRANCH),
                 band_on(BREAKER, None, 5)),
        wire_lim("limit.r622-fuse-10", "10A or less fuse protected circuit: 22 AWG", WIRE, 22, (Per.EACH_ITEM, BRANCH),
                 band_on(FUSES, None, 10)),
        wire_lim("limit.r622-vrm-2a", "VRM 2A circuits: 24 AWG", RUNS["vrm-2a"], 24),
        wire_lim("limit.r622-pwm", "roboRIO PWM port outputs: 26 AWG", RUNS["pwm-output"], 26),
        wire_lim("limit.r622-signal", "SIGNAL LEVEL circuits: 28 AWG", RUNS["signal"], 28, (Per.EACH_ITEM, SIGNAL),
                 (measured(SIGNAL, Measure.CURRENT, per=(SIGNAL,), most=Current(1)),
                  measured(SIGNAL_SOURCE, Measure.CURRENT, per=(SIGNAL,), most=Current(1), basis=Basis.STATED_BY_MAKER))),
        preq("req.r622", "insulated copper wire (SIGNAL LEVEL cables need not be copper)", "R622", ROBOT, must=Must.MUST,
             involves=(own(ALL_WIRES),)))
S("st.r622-1", "R622", rq("R622", "All circuits shall be wired with appropriately sized insulated copper wire",
                          "(SIGNAL LEVEL cables don’t have to be copper):"), "MUST", "thing.robot", "wire",
  demand=["JUDGED"], when=AW, rows=["req.r622", "thing.robot-wires", "thing.circuit-wire"],
  object=[r.id for r in R622[:-1]] + [x.id for x in RUNS.values()] + [
      "thing.pd-fuses", "thing.pneumatics-compressor-output", "thing.signal-level-circuit", "thing.signal-level-source",
      "thing.vrm-5v-2a-output"])
_t94 = TABLES["Table 9-4"]["rows"]
_t94_map = {1: ("limit.r622-31-40", "12"), 2: ("limit.r622-21-30", "14"), 3: ("limit.r622-6-20", "18"),
            4: ("limit.r622-fuse-11-20", "18"), 5: ("limit.r622-runs-18", "18"), 6: ("limit.r622-runs-18", "18"),
            7: ("limit.r622-runs-18", "18"), 8: ("limit.r622-runs-22", "22"), 9: ("limit.r622-runs-22", "22"),
            10: ("limit.r622-5", "22"), 11: ("limit.r622-fuse-10", "22"), 12: ("limit.r622-vrm-2a", "24"),
            13: ("limit.r622-pwm", "26"), 14: ("limit.r622-signal", "28")}
_t94_extra = {5: ["thing.wire-pdp-terminals-to-vrm-pcm", "thing.wire-runs-18awg"],
              6: ["thing.wire-compressor-output"], 7: ["thing.wire-pdh-to-pcm"],
              8: ["thing.wire-to-roborio", "thing.wire-runs-22awg"], 9: ["thing.wire-pdh-to-vrm-rpm"],
              12: ["thing.wire-vrm-2a"], 13: ["thing.wire-pwm-output"], 14: ["thing.wire-signal"]}
for _i, (_lim, _awg) in _t94_map.items():
    S(f"st.table-9-4-{_i}", "Table 9-4", _t94[_i]["quote"], "MUST", "thing.robot-wires", "be at least",
      measure="WIRE_GAUGE", number=num(None, _awg, "AWG"), when=AW, rows=[_lim] + _t94_extra.get(_i, []))
S("st.r622-2", "R622", rq("R622", "Wires that are recommended by the device manufacturer", "exempt from this rule."), "IS",
  "ach.wire-maker-fitted", "exempt", rows=["ach.wire-maker-fitted"])
S("st.r622-3", "R622", rq("R622", "In order to show compliance with these rules"), "IS", "req.r622", "documentation",
  scope="OUT_EVENT")
S("st.signal-level-1", "SIGNAL LEVEL", gquote("SIGNAL LEVEL"), "IS", "thing.signal-level-circuit", "is",
  measure="CURRENT", number=num(None, "1", "A"), rows=["thing.signal-level-circuit"])
INTERMEDIATE = part("thing.intermediate-element", "intermediate element (COTS connector, splice, contact, slip ring)",
                    (R["R623"],), (BRANCH,))
R623 = preq("req.r623", "intermediate elements appropriately gauged/rated", "R623", ROBOT, must=Must.MUST,
            involves=(own(INTERMEDIATE),))
S("st.r623-1", "R623", rq("R623", "Branch circuits may include intermediate elements", "appropriately gauged/rated elements."),
  "MUST", "thing.robot", "be appropriately gauged", demand=["JUDGED"], when=AW,
  rows=["req.r623", "thing.intermediate-element"])
S("st.r623-2", "R623", rq("R623", "Slip rings containing mercury are prohibited per R203."), "IS", "req.r203-hazardous",
  "mercury", scope="OUT_NOT_A_RULE")
# READING R624: constant-polarity non-SIGNAL LEVEL wiring is the wiring of power circuits (branch circuits and the
# roboRIO and radio supplies), not controller, relay or sensor outputs: written as wires part_of those circuits.
POS_WIRE = part("thing.positive-wire", "positive (+) connection wire of a power circuit", (R["R624"],),
                (BRANCH, RIO_SUPPLY, RADIO_SUPPLY))
NEG_WIRE = part("thing.negative-wire", "common or negative (-) connection wire of a power circuit", (R["R624"],),
                (BRANCH, RIO_SUPPLY, RADIO_SUPPLY))
POE_CABLE = part("thing.poe-ethernet-cable", "Ethernet cable used in POE cables", (R["R624"],), (RADIO_SUPPLY,))
POS_COLORS = [state(f"ach.positive-wire-{c}", f"{c.replace('-', ' ')} positive wire", (R["R624"],), Actor.PART,
                    involves=(POS_WIRE,), judge=INS) for c in ("red", "yellow", "white", "brown", "black-with-stripe")]
NEG_COLORS = [state(f"ach.negative-wire-{c}", f"{c} negative wire", (R["R624"],), Actor.PART, involves=(NEG_WIRE,),
                    judge=INS) for c in ("black", "blue")]
R624 = (preq("req.r624-a", "positive connections: red, yellow, white, brown, or black-with-stripe", "R624", ROBOT,
             must=Must.ONLY_THESE, among=(POS_WIRE,), involves=tuple(own(x) for x in POS_COLORS),
             excludes=(own(MAKER_WIRE), own(POE_CABLE))),
        preq("req.r624-b", "negative connections: black or blue", "R624", ROBOT, must=Must.ONLY_THESE, among=(NEG_WIRE,),
             involves=tuple(own(x) for x in NEG_COLORS), excludes=(own(MAKER_WIRE), own(POE_CABLE))))
_r624 = rq("R624", "All non-SIGNAL LEVEL wiring with a constant polarity", "from the manufacturer as follows:")
S("st.r624-a-1", "R624", _r624 + " ... " + rx("R624", "A. red, yellow, white, brown, or black-with-stripe on the positive"),
  "ONLY_THESE", "thing.robot", "color-code", item="A", among=["thing.positive-wire"], when=AW,
  exceptions=[("LEFT_OUT", "C. wires that are originally attached to legal devices"), ("LEFT_OUT", "D. Ethernet cable used in POE cables")],
  rows=["req.r624-a", "thing.positive-wire"] + [x.id for x in POS_COLORS])
S("st.r624-b-1", "R624", _r624 + " ... " + rx("R624", "B. black or blue for the common or negative side (-) of the connections"),
  "ONLY_THESE", "thing.robot", "color-code", item="B", among=["thing.negative-wire"], when=AW,
  exceptions=[("LEFT_OUT", "C. wires that are originally attached to legal devices"), ("LEFT_OUT", "D. Ethernet cable used in POE cables")],
  rows=["req.r624-b", "thing.negative-wire"] + [x.id for x in NEG_COLORS])
S("st.r624-c-1", "R624", rq("R624", "Exceptions to this rule include:"), "IS", "req.r624-a", "exceptions",
  rows=["thing.poe-ethernet-cable"], object=["ach.wire-maker-fitted"])
MONITORING = state("ach.monitoring-circuitry-inconsequential", "voltage or current monitoring circuitry with an "
                   "inconsequential effect on ROBOT outputs", (R["R625"],), Actor.PART, involves=(CUSTOM_CIRCUIT,),
                   judge=INS)
FILTER_KIND = part("thing.signal-filter", "signal filter", (R["R625"],))
FILTER_CAP = part("thing.motor-filter-capacitor", "capacitor across the power leads of a motor", (R["R625"],),
                  (MOTOR_KIND,), copies=Blank.NOT_STATED)
FILTER_CAP_OK = state("ach.filter-capacitor-non-polarized", "non-polarized filter capacitor", (R["R625"],), Actor.PART,
                      involves=(FILTER_CAP,), judge=INS)
SHUNT = part("thing.pwm-shunt-resistor", "resistor as a shunt load for the PWM signal feeding a servo", (R["R625"],),
             (SERVO,), copies=Blank.NOT_STATED)
R625 = (preq("req.r625", "Don't modify critical power paths", "R625", CUSTOM_CIRCUIT, excludes=(own(MONITORING),)),
        preq("req.r625-filters", "acceptable signal filters", "R625", ROBOT, must=Must.ONLY_THESE, among=(FILTER_KIND,),
             involves=(own(FILTER_CAP_OK), own(SHUNT))),
        plim("limit.r625-capacitor", "filter capacitor 1 uF or less", "R625", FILTER_CAP, Measure.CAPACITANCE,
             most=Capacitance(1, "uF"), basis=Basis.STATED_BY_MAKER),
        preq("req.r625-insulated", "signal filters fully insulated", "R625", ROBOT, must=Must.MUST,
             involves=(own(FILTER_CAP), own(SHUNT))))
S("st.r625-1", "R625", rq("R625", "CUSTOM CIRCUITS shall not directly alter the power pathways", "if the effect on the ROBOT outputs is inconsequential."),
  "MUST_NOT", "thing.custom-circuit", "alter power pathways", demand=["JUDGED"], when=AW,
  exceptions=[("LEFT_OUT", "Custom high impedance voltage monitoring or low impedance current monitoring circuitry")],
  rows=["req.r625", "ach.monitoring-circuitry-inconsequential"])
S("st.r625-2", "R625", rq("R625", "A noise filter may be wired across motor leads or PWM leads.", "must be 1 of the following:"),
  "ONLY_THESE", "thing.robot", "use signal filters", among=["thing.signal-filter"], when=AW,
  rows=["req.r625-filters", "req.r625-insulated", "thing.signal-filter"])
S("st.r625-3", "R625", rq("R625", "a 1 microfarad (1 µF) or less, non-polarized, capacitor", "as close to the actual motor leads as reasonably possible) or"),
  "MUST", "thing.motor-filter-capacitor", "be", measure="CAPACITANCE", number=num(None, "1", "uF"), when=AW,
  rows=["limit.r625-capacitor", "thing.motor-filter-capacitor", "ach.filter-capacitor-non-polarized"])
S("st.r625-4", "R625", rq("R625", "a resistor may be used as a shunt load for the PWM control signal feeding a servo."),
  "IS", "thing.pwm-shunt-resistor", "may be used", rows=["thing.pwm-shunt-resistor"])

# ---- 9.7 Control, Command & Signals System
INSPW = ["INSPECTION"]
RIO_MODELS = [part(f"thing.roborio-{n}", lab, (R["R701"],), copies=Blank.NOT_STATED)
              for n, lab in (("am3000", "NI roboRIO (P/N am3000)"), ("am3000a", "roboRIO 2.0 (P/N am3000a)"))]
RIO_IMAGE = part("thing.roborio-image", "roboRIO image", (R["R701"],), (ROBORIO,))
R701 = (rlim("limit.r701-count", "1 programmable roboRIO", (R["R701"],), ROBORIO, Measure.COUNT, least=Count(1),
             most=Count(1), per=(Per.EACH_ROBOT,)),
        rreq("req.r701-model", "roboRIO am3000 or am3000a", (R["R701"],), ROBOT, must=Must.ONLY_THESE, among=(ROBORIO,),
             involves=tuple(own(x) for x in RIO_MODELS)),
        rlim("limit.r701-image", "image version 2023_v3.1 or later", (R["R701"],), RIO_IMAGE, Measure.VERSION,
             least=Version(2023, 3, 1)),
        rreq("req.r701-commands", "commands to enable and disable all power regulating devices originate from the roboRIO",
             (R["R701"],), ROBOT, must=Must.MUST, involves=(own(ROBORIO), own(POWER_REGULATING))))
_r701 = rq("R701", "ROBOTS must be controlled via 1 programmable NI roboRIO", "with image version 2023_v3.1 or later.")
S("st.r701-1", "R701", _r701, "MUST", "thing.roborio", "be 1", measure="COUNT", number=num("1", "1", "items"), when=INSPW,
  rows=["limit.r701-count", "thing.roborio"])
S("st.r701-2", "R701", _r701, "ONLY_THESE", "thing.robot", "be controlled via", among=["thing.roborio"], when=INSPW,
  rows=["req.r701-model"] + [x.id for x in RIO_MODELS])
S("st.r701-3", "R701", _r701, "MUST", "thing.roborio-image", "be version", measure="VERSION",
  number=num("2023_v3.1", None, "version"), when=INSPW, rows=["limit.r701-image", "thing.roborio-image"])
S("st.r701-4", "R701", rq("R701", "There are no rules that prohibit co-processors", "legally wired to the CAN bus."), "MUST",
  "thing.robot", "originate commands from the roboRIO", demand=["JUDGED"], when=INSPW, rows=["req.r701-commands"],
  object=["thing.power-regulating-device"])
RADIO_MODELS = [part(f"thing.radio-{n.lower()}", f"OpenMesh wireless bridge (P/N {n})", (R["R702"],), copies=Blank.NOT_STATED)
                for n in ("OM5P-AN", "OM5P-AC")]
COMM_KIND = part("thing.communication-device", "device communicating to and from the ROBOT", (R["R702"], R["R707"]))
R702 = (rlim("limit.r702-count", "1 wireless bridge", (R["R702"],), RADIO, Measure.COUNT, least=Count(1), most=Count(1),
             per=(Per.EACH_ROBOT,), when=PLAY),
        rreq("req.r702-model", "OpenMesh OM5P-AN or OM5P-AC", (R["R702"],), ROBOT, must=Must.ONLY_THESE, among=(RADIO,),
             involves=tuple(own(x) for x in RADIO_MODELS), when=PLAY),
        rreq("req.r702-only", "the wireless bridge is the only device communicating to and from the ROBOT", (R["R702"],),
             ROBOT, must=Must.ONLY_THESE, among=(COMM_KIND,), involves=(own(RADIO),), when=PLAY),
        rreq("req.r702-key", "wireless bridge configured with the team's encryption key", (R["R702"],), ROBOT,
             must=Must.MUST, involves=(own(RADIO),), when=PLAY))
_r702 = rq("R702", "1 OpenMesh wireless bridge")
S("st.r702-1", "R702", _r702, "MUST", "thing.radio", "be 1", measure="COUNT", number=num("1", "1", "items"),
  when=PLAY_WHEN, rows=["limit.r702-count", "thing.radio"])
S("st.r702-2", "R702", _r702, "ONLY_THESE", "thing.robot", "use a wireless bridge", among=["thing.radio"], when=PLAY_WHEN,
  rows=["req.r702-model"] + [x.id for x in RADIO_MODELS])
S("st.r702-3", "R702", _r702, "ONLY_THESE", "thing.robot", "communicate", among=["thing.communication-device"],
  when=PLAY_WHEN, rows=["req.r702-only", "thing.communication-device"])
S("st.r702-4", "R702", _r702, "MUST", "thing.robot", "configure the encryption key", demand=["JUDGED"], when=PLAY_WHEN,
  rows=["req.r702-key"])
RIO_ETH = part("thing.roborio-ethernet-port", "roboRIO Ethernet port", (R["R703"],), (ROBORIO,))
RADIO_POE = part("thing.radio-poe-port", "wireless bridge port labeled 18-24 vPOE", (R["R703"],), (RADIO,))
ETH_LINK = part("thing.roborio-radio-ethernet-link", "Ethernet connection between the roboRIO and the wireless bridge",
                (R["R703"],))
LINK_ELEMENT = part("thing.ethernet-link-device", "device in the roboRIO-to-wireless-bridge Ethernet connection",
                    (R["R703"],), (ETH_LINK,))
NET_SWITCH = part("thing.network-switch", "network switch", (R["R703"],), copies=Blank.NOT_STATED)
PIGTAIL = part("thing.cat5-pigtail", "CAT5 Ethernet pigtail", (R["R703"],), copies=Blank.NOT_STATED)
R703 = (rreq("req.r703", "roboRIO Ethernet port connected to the wireless bridge 18-24 vPOE port", (R["R703"],), ROBOT,
             must=Must.MUST, involves=(own(RIO_ETH), own(RADIO_POE))),
        rreq("req.r703-way", "directly, via a network switch, via an RPM, or via a CAT5 Ethernet pigtail", (R["R703"],),
             ETH_LINK, must=Must.ONLY_THESE, among=(LINK_ELEMENT,), involves=(own(NET_SWITCH), own(RPM), own(PIGTAIL))))
_r703 = rq("R703", "The roboRIO Ethernet port must be connected", "via a CAT5 Ethernet pigtail).")
S("st.r703-1", "R703", _r703, "MUST", "thing.robot", "connect the ports", demand=["JUDGED"], when=INSPW,
  rows=["req.r703", "thing.roborio-ethernet-port", "thing.radio-poe-port"])
S("st.r703-2", "R703", _r703, "ONLY_THESE", "thing.roborio-radio-ethernet-link", "connect", among=["thing.ethernet-link-device"],
  when=INSPW, rows=["req.r703-way", "thing.roborio-radio-ethernet-link", "thing.ethernet-link-device",
                    "thing.network-switch", "thing.cat5-pigtail"], object=["thing.rpm"])
S("st.r703-3", "R703", rq("R703", "Note: Placing a switch between the roboRIO and radio"), "IS", "req.r703", "note",
  scope="OUT_NOT_A_RULE")
T9_5 = table_source("Table 9-5")
CONSOLE_LINK = part("thing.robot-console-communication", "communication between the ROBOT and the OPERATOR CONSOLE",
                    (R["R704"],))
PORT_KINDS = {n: part(f"thing.network-port-{n.lower()}", f"network port used over {n}", (R["R704"], T9_5), (CONSOLE_LINK,))
              for n in ("UDP", "TCP", "HTTP")}
PORTS = group("thing.network-ports", "network ports used between the ROBOT and the OPERATOR CONSOLE", (R["R704"], T9_5),
              PORT_KINDS.values())
_T95 = [  # table row, least, most, kinds
    (1, 1180, 1190, ("UDP", "TCP")), (2, 1735, 1735, ("TCP",)), (3, 1130, 1130, ("UDP",)), (4, 1140, 1140, ("UDP",)),
    (5, 80, 80, ("HTTP",)), (6, 443, 443, ("HTTP",)), (7, 554, 554, ("UDP", "TCP")), (8, 1250, 1250, ("UDP", "TCP")),
    (9, 5800, 5810, ("UDP", "TCP"))]
R704 = (rlim("limit.r704-rate", "4 Mbits/second or less", (R["R704"],), CONSOLE_LINK, Measure.DATA_RATE,
             most=DataRate(4, "Mbit/s"), when=PLAY),
        rlim("limit.r704-ports", "only the Table 9-5 network ports", (R["R704"], T9_5), PORTS, Measure.ID_NUMBER,
             least=IdNumber(1180), most=IdNumber(1190), basis=Basis.SETTING, when=PLAY,
             only=tuple(PORT_KINDS[k] for k in _T95[0][3]),
             or_meets=tuple(Bound(basis=Basis.SETTING, least=IdNumber(lo), most=IdNumber(hi), edges=Edges.ALLOWED,
                                  only=tuple(PORT_KINDS[k] for k in kinds)) for _, lo, hi, kinds in _T95[1:])))
S("st.r704-1", "R704", rq("R704", "Communication between the ROBOT and the OPERATOR CONSOLE may not exceed 4 Mbits/second"),
  "MUST", "thing.robot-console-communication", "not exceed", measure="DATA_RATE", number=num(None, "4", "Mbit/s"),
  when=PLAY_WHEN, rows=["limit.r704-rate", "thing.robot-console-communication"])
S("st.r704-2", "R704", rq("R704", "and is restricted to network ports listed in Table 9-5."), "MUST", "thing.network-ports",
  "be listed", when=PLAY_WHEN, rows=["limit.r704-ports", "thing.network-ports"] + [x.id for x in PORT_KINDS.values()])
for _i, _lo, _hi, _k in _T95:
    S(f"st.table-9-5-{_i}", "Table 9-5", tq("Table 9-5", _i), "MUST", "thing.network-ports", "use port",
      measure="ID_NUMBER", number=num(str(_lo), str(_hi), "no."), when=PLAY_WHEN, rows=["limit.r704-ports"],
      object=[PORT_KINDS[k].id for k in _k])
S("st.r704-3", "R704", rq("R704", "Teams may use these ports as they wish", "if the team chooses not to use the camera on USB)."),
  "IS", "limit.r704-ports", "designations do not bind", rows=["limit.r704-ports"])
S("st.r704-4", "R704", rq("R704", "Note that the 4 Mbit limit will be strictly enforced by the wireless bridge."), "IS",
  "limit.r704-rate", "enforced by the bridge", rows=["limit.r704-rate"])
S("st.r704-5", "R704", rq("R704", "The FMS Whitepaper has more details"), "IS", "limit.r704-rate", "advice",
  scope="OUT_NOT_A_RULE")
DS_SOFTWARE = thing("thing.driver-station-software", "Driver Station Software", (R["R705"], R["R710"]),
                    ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, 1, (OPERATOR_CONSOLE,))
R705 = rreq("req.r705", "roboRIO, Driver Station Software and wireless bridge configured for the team number",
            (R["R705"],), ROBOT, must=Must.MUST, involves=(own(ROBORIO), own(RADIO), own(DS_SOFTWARE)))
S("st.r705-1", "R705", rq("R705", "The roboRIO, Driver Station Software, and wireless bridge must be configured"), "MUST",
  "thing.robot", "configure for the team number", demand=["JUDGED"], when=INSPW,
  rows=["req.r705", "thing.driver-station-software"])
# READING (amended, WP4): kind FIXED_STRUCTURE, not FIELD: "All signals must originate from the OPERATOR CONSOLE and be
# transmitted to the ROBOT via the ARENA Ethernet network." (R706): equipment of the ARENA, not the playing field or
# a version of it.
ARENA_NET = thing("thing.arena-ethernet-network", "ARENA Ethernet network", (R["R706"], gloss("ARENA")),
                  ThingKind.FIXED_STRUCTURE, Belonging.SHARED, 1, (ARENA_EQUIPMENT,), term=Blank.NOT_STATED)
R706 = rreq("req.r706", "all signals originate from the OPERATOR CONSOLE, through the ARENA Ethernet network",
            (R["R706"],), ROBOT, must=Must.MUST, involves=(own(OPERATOR_CONSOLE), ARENA_NET), when=PLAY)
S("st.r706-1", "R706", rq("R706", "All signals must originate from the OPERATOR CONSOLE"), "MUST", "thing.robot",
  "receive signals only via the ARENA network", demand=["JUDGED"], when=PLAY_WHEN,
  rows=["req.r706", "thing.arena-ethernet-network"], object=["thing.operator-console"])
WIRELESS_KIND = part("thing.robot-wireless-device", "wireless communication to, from, or within the ROBOT", (R["R707"],))
R707 = rreq("req.r707", "no other wireless: only the R702/R706 wireless bridge and event location tags", (R["R707"],),
            ROBOT, must=Must.ONLY_THESE, among=(WIRELESS_KIND,), involves=(own(RADIO), own(LOCATION_TAG)))
S("st.r707-1", "R707", rq("R707", "No form of wireless communication shall be used", "if provided by the event."),
  "ONLY_THESE", "thing.robot", "communicate wirelessly", among=["thing.robot-wireless-device"], when=INSPW,
  rows=["req.r707", "thing.robot-wireless-device", "thing.location-tag"], object=["thing.radio", "req.r706"])
S("st.r707-2", "R707", rq("R707", "Devices that employ signals in the visual spectrum"), "IS", "req.r707",
  "not wireless communication devices", rows=["req.r707"], object=["thing.communication-device"])
R708 = rreq("req.r708", "wireless bridge diagnostic lights visible to FIELD STAFF", (R["R708"],), ROBOT, must=Must.MUST,
            involves=(own(RADIO),))
S("st.r708-1", "R708", rq("R708", "The wireless bridge must be mounted on the ROBOT such that the diagnostic lights are visible"),
  "MUST", "thing.robot", "mount visibly", demand=["JUDGED"], when=INSPW, rows=["req.r708"])
S("st.r708-2", "R708", rq("R708", "Teams are encouraged to mount the wireless bridge away from noise"), "IS", "req.r708",
  "advice", scope="OUT_NOT_A_RULE")
RSL = part("thing.rsl", "ROBOT Signal Light (RSL)", (R["R709"], gloss("RSL")), copies=Blank.NOT_STATED)
RSL_MODELS = {n: part(f"thing.rsl-{n.lower()}", f"RSL P/N {n}", (R["R709"],), copies=Blank.NOT_STATED)
              for n in ("855PB-B12ME522", "am-3583")}
RSL_TERMINALS = part("thing.roborio-rsl-terminals", "roboRIO RSL supply terminals", (R["R709"],), (ROBORIO,))
R709 = (rlim("limit.r709-count", "at least 1, but no more than 2, RSL", (R["R709"],), RSL, Measure.COUNT, least=Count(1),
             most=Count(2), per=(Per.EACH_ROBOT,)),
        rreq("req.r709-model", "RSL P/N 855PB-B12ME522 and/or am-3583", (R["R709"],), ROBOT, must=Must.ONLY_THESE,
             among=(RSL,), involves=tuple(own(x) for x in RSL_MODELS.values())),
        rreq("req.r709-a", "RSL easily visible from 3 ft. away from at least one side", (R["R709"],), ROBOT,
             must=Must.MUST, involves=(own(RSL),)),
        rreq("req.r709-b", "RSL connected to the roboRIO RSL supply terminals", (R["R709"],), ROBOT, must=Must.MUST,
             involves=(own(RSL), own(RSL_TERMINALS))),
        rreq("req.r709-c", "855PB-B12ME522 wired for solid light (jumper La-Lb)", (R["R709"],),
             RSL_MODELS["855PB-B12ME522"], must=Must.MUST))
_r709 = rq("R709", "ROBOTS must use at least 1, but no more than 2", "(P/N 855PB-B12ME522 and/or am-3583).")
S("st.r709-1", "R709", _r709, "MUST", "thing.rsl", "use", measure="COUNT", number=num("1", "2", "items"), when=INSPW,
  rows=["limit.r709-count", "thing.rsl"])
S("st.r709-2", "R709", _r709, "ONLY_THESE", "thing.robot", "use RSL", among=["thing.rsl"], when=INSPW,
  rows=["req.r709-model"] + [x.id for x in RSL_MODELS.values()])
S("st.r709-a-1", "R709", rx("R709", "A. mounted on the ROBOT such that it is easily visible while standing 3 ft. (~ 100 cm) away from at least one side of the ROBOT,"),
  "MUST", "thing.robot", "mount visibly", item="A", demand=["JUDGED"], when=INSPW, rows=["req.r709-a"])
S("st.r709-b-1", "R709", rx("R709", "B. connected to the “RSL” supply terminals on the roboRIO, and"), "MUST", "thing.robot",
  "connect", item="B", demand=["JUDGED"], when=INSPW, rows=["req.r709-b", "thing.roborio-rsl-terminals"])
S("st.r709-c-1", "R709", rq("R709", "C. if using the 855PB-B12ME522", "per Figure 9-16."), "MUST",
  "thing.rsl-855pb-b12me522", "be wired for solid light", item="C", demand=["JUDGED"], when=INSPW, rows=["req.r709-c"])
S("st.rsl-1", "RSL", gquote("RSL"), "IS", "thing.rsl", "is", rows=["thing.rsl"])
# R710: no tampering with the listed devices; exempt parts (L integral wires, Q SD card) and the D relay state are
# `excludes`; the kinds of work allowed (A-C, E-K, M-P, R, S) stay in the quotes (pattern `modified`).
MXP_LINK = part("thing.mxp-motor-connection", "connection from the roboRIO MXP to the power regulating device of a motor "
                "controlled via the MXP", (R["R713"],))
ACTIVE_IN_LINK = part("thing.mxp-active-device", "ACTIVE DEVICE in an MXP motor connection",
                      (R["R713"], gloss("ACTIVE DEVICE")), (MXP_LINK,))
MC_INTEGRAL_WIRE = part("thing.mc-integral-wire", "integral wire on a motor controller", (R["R710"],), MC.values())
SD_CARD = part("thing.roborio-sd-card", "roboRIO 2.0 SD card", (R["R710"],), (RIO_MODELS[1],))
SPIKE_BREAKER = part("thing.spike-vb3a-20a-breaker", "VB3A-20A Snap-Action circuit breaker in a Spike H-Bridge Relay",
                     (R["R710"],), (SPIKE,))
SPIKE_SWAP = state("ach.spike-compressor-breaker-swapped", "Spike powering the compressor, its fuse replaced with a "
                   "VB3A-20A breaker", (R["R710"],), Actor.PART, count(COMPRESSOR, (SPIKE,), least=1),
                   count(SPIKE_BREAKER, (SPIKE,), least=1), involves=(SPIKE,), judge=INS)
R710_DEVICES = (DS_SOFTWARE, ROBORIO, PDP, PDH, PCM, PH, VRM, RPM, RSL, MAIN_BREAKER, MOTOR_CONTROLLER, ACTIVE_IN_LINK,
                RELAY_MODULE, RADIO, BREAKER, PDP_FUSE, PDH_FUSE, BATTERY)
R710 = rreq("req.r710", "no tampering with control system devices except as listed", (R["R710"],), ROBOT,
            involves=tuple(own(x) for x in R710_DEVICES),
            excludes=(own(MC_INTEGRAL_WIRE), own(SD_CARD), own(SPIKE_SWAP)))
S("st.r710-1", "R710", rq("R710", "The Driver Station Software, roboRIO, PDP/PDH", "with the following exceptions:"),
  "MUST_NOT", "thing.robot", "tamper with", demand=["JUDGED"], when=INSPW,
  exceptions=[("LEFT_OUT", "the following exceptions")], rows=["req.r710"],
  object=[x.id for x in R710_DEVICES])
S("st.r710-2", "R710", rq("R710", "Please note that the Driver Station Software is a separate application",
                          "customize their Dashboard code."), "IS", "req.r710", "dashboard", rows=["req.r710"])
_R710_ITEMS = {"A": ([], "A. User programmable code"), "B": ([], "B. Motor controllers may be calibrated"),
               "C": ([], "C. Fans may be attached"), "D": (["ach.spike-compressor-breaker-swapped",
                                                            "thing.spike-vb3a-20a-breaker"], "D. If powering the compressor"),
               "E": ([], "E. Wires, cables, and signal lines"), "F": ([], "F. Fasteners (including adhesives)"),
               "G": ([], "G. Thermal interface material"), "H": ([], "H. Labeling may be applied"),
               "I": ([], "I. Jumpers may be changed"), "J": ([], "J. Limit switch jumpers"),
               "K": ([], "K. Device firmware may be updated"), "L": (["thing.mc-integral-wire"], "L. Integral wires"),
               "M": ([], "M. Devices may be repaired"), "N": ([], "N. The cover may be removed"),
               "O": ([], "O. Electrical tape may be applied"), "P": ([], "P. The input terminal cover from the PDP"),
               "Q": (["thing.roborio-sd-card"], "Q. The roboRIO 2.0 SD card"),
               "R": ([], "R. adding insulating material"), "S": ([], "S. functional equivalents")}
_R710_ENDS = {"A": "may be customized.", "B": "owner's manuals.", "C": "power input terminals.",
              "D": "Snap-Action circuit breaker.", "E": "provided on the devices.", "F": "secure cables to the device.",
              "G": "heat conduction.", "H": "functional performance, etc.", "I": "default location.",
              "J": "may be substituted.", "K": "manufacturer supplied firmware.", "L": "and/or connectorized.",
              "M": "identical to those before the repair.", "N": "Talon SRX data port.", "O": "inside the wireless bridge.",
              "P": "PDP terminal cover).", "Q": "SD card of any capacity.", "R": "PDH/PDP breakers and fuses.",
              "S": "power terminal blocks."}
for _l, (_rows, _start) in _R710_ITEMS.items():
    S(f"st.r710-{_l.lower()}-1", "R710", rq("R710", _start, _R710_ENDS[_l]), "MAY", "thing.robot", "modify", item=_l,
      when=INSPW, rows=["req.r710"] + _rows)
S("st.r710-3", "R710", rq("R710", "Please note that while repairs are permitted"), "IS", "req.r710", "warranty",
  scope="OUT_NOT_A_RULE")
RIO_12V_IN = part("thing.roborio-12v-input", "roboRIO designated 12VDC input", (R["R711"],), (ROBORIO,))
RELAY_OUT = part("thing.relay-module-output", "relay module output", (R["R711"],), (SPIKE, *AD_RELAY.values(), PDH_SWITCHED))
MC_OUT = part("thing.mc-output", "motor controller output", (R["R711"],), MC.values())
# READING R711: "12VDC power" is the robot's 12 V supply wiring, the PDP/PDH branch circuits and the roboRIO supply.
R711 = rreq("req.r711", "no 12VDC power, relay or motor controller outputs directly connected to the roboRIO", (R["R711"],),
            ROBOT, involves=(own(ROBORIO), own(BRANCH), own(RIO_SUPPLY), own(RELAY_OUT), own(MC_OUT)),
            excludes=(own(RIO_12V_IN),))
S("st.r711-1", "R711", rq("R711", "Neither 12VDC power nor relay module or motor controller outputs"), "MUST_NOT",
  "thing.robot", "connect to the roboRIO", demand=["JUDGED"], when=INSPW,
  exceptions=[("LEFT_OUT", "the designated 12VDC input")],
  rows=["req.r711", "thing.roborio-12v-input", "thing.relay-module-output", "thing.mc-output"])
# R712: what may send control signals to each relay module, servo controller and PWM motor controller.
# READING R712: the PDH switched channel (a relay module per R503-B) is switched by the PDH itself over CAN (R716):
# it has no relay signal input, so the Relay-port rule binds the Spike and Automation Direct relays.
SIGNAL_SOURCE_KIND = part("thing.control-signal-source", "source of a control signal", (R["R712"],))
RIO_RELAY = part("thing.roborio-relay-port", "roboRIO Relay port", (R["R712"],), (ROBORIO,))
RIO_DIO = part("thing.roborio-dio-port", "roboRIO Digital I/O port", (R["R712"],), (ROBORIO,))
SERVO_CTRL = part("thing.servo-controller", "servo controller", (R["R712"],), copies=Blank.NOT_STATED)
RELAY_SIG = part("thing.relay-signal-input", "relay module control signal input", (R["R712"],), (SPIKE, *AD_RELAY.values()))
PWM_SIG = part("thing.pwm-signal-input", "PWM control signal input of a motor controller or servo controller",
               (R["R712"],), (*MC.values(), SERVO_CTRL))
NIDEC_DIO = part("thing.nidec-dio-input", "Nidec Dynamo controller Digital I/O input", (R["R712"],),
                 (MC["nidec-controller"],))
R712 = (rreq("req.r712-relay", "relay modules: roboRIO Relay ports (direct or via Spartan) or legal MXP", (R["R712"],),
             RELAY_SIG, must=Must.ONLY_THESE, among=(SIGNAL_SOURCE_KIND,),
             involves=(own(RIO_RELAY), own(SPARTAN), own(MXP_LINK))),
        rreq("req.r712-pwm", "servo and PWM controllers: roboRIO PWM ports (direct or via Spartan) or legal MXP",
             (R["R712"],), PWM_SIG, must=Must.ONLY_THESE, among=(SIGNAL_SOURCE_KIND,),
             involves=(own(RIO_PWM), own(SPARTAN_PWM), own(MXP_LINK))),
        rreq("req.r712-nidec", "Nidec Dynamo controller also connected to the roboRIO Digital I/O", (R["R712"],),
             MC["nidec-controller"], must=Must.MUST, involves=(own(NIDEC_DIO), own(RIO_DIO))))
_r712 = rq("R712", "Every relay module (per R503-B)", "via a legal MXP connection (per R713).")
_r712b = rq("R712", "They shall not be controlled by signals from any other source", "connected to the roboRIO Digital I/O.")
S("st.r712-1", "R712", _r712 + " " + _r712b, "ONLY_THESE", "thing.relay-signal-input", "be controlled from",
  among=["thing.control-signal-source"], when=INSPW,
  rows=["req.r712-relay", "thing.relay-signal-input", "thing.roborio-relay-port", "thing.control-signal-source"],
  object=["thing.spartan-sensor-board", "thing.mxp-motor-connection"])
S("st.r712-2", "R712", _r712 + " " + _r712b, "ONLY_THESE", "thing.pwm-signal-input", "be controlled from",
  among=["thing.control-signal-source"], when=INSPW,
  rows=["req.r712-pwm", "thing.pwm-signal-input", "thing.servo-controller"],
  object=["thing.roborio-pwm-port", "thing.spartan-pwm-port", "thing.mxp-motor-connection"])
S("st.r712-3", "R712", _r712b, "MUST", "thing.mc-nidec-controller", "connect to Digital I/O", demand=["JUDGED"],
  when=INSPW, rows=["req.r712-nidec", "thing.nidec-dio-input", "thing.roborio-dio-port"])
ACTIVE_MODELS = [part(f"thing.mxp-{n}", lab, (R["R713"],), copies=Blank.NOT_STATED)
                 for n, lab in (("navx", "Kauai Labs navX MXP"), ("navx2", "Kauai Labs navX2 MXP"),
                                ("rcal", "RCAL MXP Daughterboard"), ("rioduino", "REV Robotics RIOduino"),
                                ("digit-board", "REV Robotics Digit Board"), ("huskie", "Huskie Robotics HUSKIE 2.0 Board"))]
ACTIVE_MODELS.insert(5, SPARTAN)
PASSIVE = part("thing.passive-conductor", "PASSIVE CONDUCTOR", (R["R713"], gloss("PASSIVE CONDUCTOR")), (MXP_LINK,))
R713 = (rlim("limit.r713-one-active", "at most 1 approved ACTIVE DEVICE", (R["R713"],), ACTIVE_IN_LINK, Measure.COUNT,
             most=Count(1), per=(MXP_LINK,)),
        rreq("req.r713-approved", "approved ACTIVE DEVICES only", (R["R713"],), MXP_LINK, must=Must.ONLY_THESE,
             among=(ACTIVE_IN_LINK,), involves=tuple(own(x) for x in ACTIVE_MODELS)))
S("st.r713-1", "R713", rq("R713", "If a motor is controlled via the MXP", "g. Huskie Robotics HUSKIE 2.0 Board"),
  "ONLY_THESE", "thing.mxp-motor-connection", "use ACTIVE DEVICES", among=["thing.mxp-active-device"], when=INSPW,
  rows=["req.r713-approved", "thing.mxp-motor-connection", "thing.mxp-active-device"]
  + [x.id for x in ACTIVE_MODELS if x is not SPARTAN], object=["thing.spartan-sensor-board"])
S("st.r713-2", "R713", rx("R713", "C. via 1 approved ACTIVE DEVICE:"), "MUST", "thing.mxp-active-device", "be 1",
  item="C", measure="COUNT", number=num(None, "1", "items"), when=INSPW, rows=["limit.r713-one-active"])
S("st.r713-3", "R713", rq("R713", "A PASSIVE CONDUCTOR is any device or circuit", "external electrical stimulus."), "IS",
  "thing.passive-conductor", "definitions", rows=["thing.passive-conductor"], object=["thing.mxp-active-device"])
S("st.r713-4", "R713", rq("R713", "The “network of PASSIVE CONDUCTORS” only applies to the pins"), "IS",
  "thing.passive-conductor", "pins", rows=["thing.passive-conductor"])
S("st.passive-conductor-1", "PASSIVE CONDUCTOR", gquote("PASSIVE CONDUCTOR"), "IS", "thing.passive-conductor", "is",
  rows=["thing.passive-conductor"])
S("st.active-device-1", "ACTIVE DEVICE", gquote("ACTIVE DEVICE"), "IS", "thing.mxp-active-device", "is",
  rows=["thing.mxp-active-device"])
CAN_BUS = part("thing.can-bus", "CAN bus", (R["R714"],))
RIO_CAN = part("thing.roborio-can-bus", "roboRIO built-in CAN bus", (R["R714"], R["R715"], R["R716"]), (ROBORIO,))
CANIVORE = part("thing.canivore", "CTR Electronics CANivore USB-to-CAN adapter (P/N 21-678682)", (R["R718"],),
                copies=Blank.NOT_STATED)
CANIVORE_BUS = part("thing.canivore-can-bus", "CAN bus added through a CANivore", (R["R718"],), (CANIVORE,))
MC_PWM_WIRE = part("thing.mc-pwm-signal-wire", "PWM signal wire to a motor controller", (R["R714"],), MC.values())
MC_CAN_WIRE = part("thing.mc-can-wire", "CAN bus wire to a motor controller", (R["R714"],), MC.values())
R714 = (rreq("req.r714", "CAN motor controllers: CAN signals from the roboRIO (built-in CAN or a CANivore bus)",
             (R["R714"], R["R718"]), MC_CAN_WIRE, must=Must.ONLY_THESE, among=(CAN_BUS,),
             involves=(own(RIO_CAN), own(CANIVORE_BUS))),
        rlim("limit.r714-not-both", "PWM and CAN not wired simultaneously on the same device", (R["R714"],), MC_PWM_WIRE,
             Measure.COUNT, most=Count(0), per=(MOTOR_CONTROLLER,),
             conditions=(count(MC_CAN_WIRE, (MOTOR_CONTROLLER,), least=1),)))
S("st.r714-1", "R714", rq("R714", "Each CAN motor controller must be controlled with signal inputs sourced from the roboRIO",
                          "daisy-chained via another CAN bus device) signal,"), "ONLY_THESE", "thing.mc-can-wire",
  "carry signals from", among=["thing.can-bus"], when=INSPW,
  rows=["req.r714", "thing.mc-can-wire", "thing.can-bus", "thing.roborio-can-bus"], object=["req.r712-pwm", "req.r713-approved"])
S("st.r714-2", "R714", rq("R714", "but both shall not be wired simultaneously on the same device."), "MUST_NOT",
  "thing.mc-pwm-signal-wire", "be wired with CAN", measure="COUNT", number=num(None, "0", "items"), when=INSPW,
  rows=["limit.r714-not-both", "thing.mc-pwm-signal-wire"])
S("st.r714-3", "R714", rq("R714", "As long as the CAN bus is wired legally", "using only PASSIVE CONDUCTORS are permitted.)"),
  "IS", "req.r714", "closed loop features; wired directly", rows=["req.r714"], object=["req.r701-commands"])
R715 = rreq("req.r715", "PCM/PH controlled over the roboRIO built-in CAN bus", (R["R715"],), PNEUMATICS_CONTROLLER,
            must=Must.MUST, involves=(own(RIO_CAN),))
S("st.r715-1", "R715", rq("R715", "Each PCM/PH must be controlled with signal inputs sourced from the roboRIO"), "MUST",
  "thing.pneumatics-controller", "be controlled over CAN", demand=["JUDGED"], when=INSPW, rows=["req.r715"],
  object=["thing.roborio-can-bus"])
R716 = rreq("req.r716", "PDP/PDH CAN interface connected to the roboRIO built-in CAN bus", (R["R716"],), POWER_DIST,
            must=Must.MUST, involves=(own(RIO_CAN),))
S("st.r716-1", "R716", rq("R716", "The PDP/PDH CAN interface must be connected", "daisy-chained via another CAN bus device)."),
  "MUST", "thing.power-distribution-device", "connect to CAN", demand=["JUDGED"], when=INSPW, rows=["req.r716"],
  object=["thing.roborio-can-bus"])
S("st.r716-2", "R716", rq("R716", "For documentation on how to wire the CAN bus connections"), "IS", "req.r716", "docs",
  scope="OUT_NOT_A_RULE")
WEID = part("thing.weidmuller-can-terminal", "Weidmuller CAN connector terminal", (R["R717"],),
            (ROBORIO, PDP, PDH, PCM, PH))
WEID_WIRE = part("thing.weidmuller-terminal-wire", "wire inserted into a Weidmuller CAN connector terminal", (R["R717"],),
                 (WEID,))
R717 = (rreq("req.r717", "no device that interferes with, alters, or blocks CAN communications", (R["R717"],), ROBOT,
             involves=(own(ROBORIO), own(POWER_DIST), own(PNEUMATICS_CONTROLLER), own(MOTOR_CONTROLLER))),
        rlim("limit.r717-one-wire", "1 wire per Weidmuller CAN connector terminal", (R["R717"],), WEID_WIRE, Measure.COUNT,
             most=Count(1), per=(WEID,)))
S("st.r717-1", "R717", rq("R717", "No device that interferes with, alters, or blocks communications", "will be permitted."),
  "MUST_NOT", "thing.robot", "alter CAN communications", demand=["JUDGED"], when=INSPW, rows=["req.r717"])
# READING R717: "Only 1 wire should be inserted" sits in the rule's text, not in its blue box: read as binding.
S("st.r717-2", "R717", rq("R717", "Only 1 wire should be inserted into each Weidmuller CAN connector terminal."), "MUST",
  "thing.weidmuller-terminal-wire", "be 1", measure="COUNT", number=num(None, "1", "items"), when=INSPW,
  rows=["limit.r717-one-wire", "thing.weidmuller-can-terminal", "thing.weidmuller-terminal-wire"])
S("st.r717-3", "R717", rq("R717", "For documentation on how to wire the CAN bus connections"), "IS", "req.r717", "docs",
  scope="OUT_NOT_A_RULE")
S("st.r718-1", "R718", rq("R718", "Additional CAN bus connections may be added", "connect motor controllers to this additional bus)."),
  "MAY", "thing.robot", "add a CAN bus", when=INSPW, rows=["req.r714", "thing.canivore", "thing.canivore-can-bus"])

# ---- 9.8 Pneumatic System ("the rules in this section apply at all times while at the event": ALWAYS, each row
# cites 9.8). The circuit is split by the primary regulator: what is part_of the high-pressure side is upstream of it,
# what is part_of the working side is downstream (place by structure, pattern `where they are`).


def p8lim(ident, label, keys, *a, **k) -> Limit:
    return rlim(ident, label, (*(R[x] for x in keys), S9_8), *a, when=ALWAYS_, **k)


def p8req(ident, label, keys, *a, **k) -> Requirement:
    return rreq(ident, label, (*(R[x] for x in keys), S9_8), *a, when=ALWAYS_, **k)


PSI = lambda v: Pressure(v, "psi")  # noqa: E731
PNEU_CIRCUIT = part("thing.pneumatic-circuit", "pneumatic circuit", (R["R805"],))
HIGH = part("thing.pneumatic-high-pressure-side", "high-pressure pneumatic circuit", (R["R809"], R["R812"]),
            (PNEU_CIRCUIT,))
WORK = part("thing.pneumatic-working-side", "working-pressure pneumatic circuit", (R["R802"], R["R808"]),
            (PNEU_CIRCUIT,))
# READING R801/R804-a-d: "pneumatic part" is an item in the pneumatic circuit (part_of it); devices the box says are
# not pneumatic devices (vacuum makers, closed gas shocks, air-filled wheels, devices that cannot hold pressurized
# air, the vacuum side of a Venturi valve) are not part of it and so not of the allow-list's kind.
PNEU_KIND = part("thing.pneumatic-item", "pneumatic item", (R["R801"], R["R804"]), (PNEU_CIRCUIT,))
HIGH_ITEM = part("thing.high-pressure-item", "item in the high-pressure pneumatic circuit", (R["R802"], R["R809"]), (HIGH,))
WORK_ITEM = part("thing.working-pressure-item", "item in the working-pressure pneumatic circuit", (R["R802"],), (WORK,))
PRIMARY_REG = part("thing.primary-regulator", "primary working pressure regulator", (R["R805"], R["R808"]),
                   (PNEU_CIRCUIT,), copies=Blank.NOT_STATED)
_P = lambda n, lab, keys=("R804",), holders=(ROBOT,): part(f"thing.{n}", lab, tuple(R[k] for k in keys), holders,  # noqa
                                                          copies=Blank.NOT_STATED)
VENT_PLUG = _P("pressure-vent-plug", "pneumatic pressure vent plug valve", ("R804", "R805", "R813"))
RELIEF = _P("pressure-relief-valve", "pressure relief valve", ("R804", "R805", "R811"))
TUBING = _P("pneumatic-tubing", "pneumatic tubing", ("R804", "R803"))
TRANSDUCER = _P("pressure-transducer", "pressure transducer")
GAUGE = _P("pressure-gauge", "pressure gauge", ("R804", "R810"))
STORED_GAUGE = _P("stored-pressure-gauge", "stored pressure gauge", ("R805", "R810"), (HIGH,))
WORK_GAUGE = _P("working-pressure-gauge", "working pressure gauge", ("R805", "R810"), (WORK,))
NEEDLE = _P("needle-valve", "passive flow control valve (needle valve)")
MANIFOLD = _P("pneumatic-manifold", "manifold")
FITTING = _P("pneumatic-fitting", "connecting fitting (including COTS pneumatic U-tubes)")
CHECK_VALVE = _P("check-valve", "check valve")
QUICK_EXHAUST = _P("quick-exhaust-valve", "quick exhaust valve")
SHUTOFF = _P("shutoff-valve", "shutoff valve")
REGULATOR = _P("pressure-regulator", "pressure regulator")
CYLINDER = _P("pneumatic-cylinder", "pneumatic cylinder", ("R804", "R803"))
PNEU_LINEAR = _P("pneumatic-linear-actuator", "pneumatic linear actuator")
ROTARY = _P("pneumatic-rotary-actuator", "pneumatic rotary actuator")
TANK = _P("pneumatic-storage-tank", "pneumatic storage tank")
CLIPPARD_WHITE = _P("clippard-avt-pp-41", "white Clippard tank P/N AVT-PP-41")
FILTER = _P("pneumatic-filter", "debris or coalescing (water) filter")
VENTURI = _P("venturi-valve", "Venturi valve")
VENTURI_VAC = _P("venturi-vacuum-side", "vacuum side of a Venturi valve", holders=(VENTURI,))
NASON = _P("nason-pressure-switch", "Nason pressure switch (P/N SM-2B-115R/443)", ("R805", "R812"))
REV_SENSOR = part("thing.rev-analog-pressure-sensor", "REV Robotics Analog Pressure Sensor (P/N REV-11-1107)",
                  (R["R805"], R["R812"]), (HIGH, PH), copies=Blank.NOT_STATED)
PRESSURE_SENSE = group("thing.pressure-sensing-devices", "pressure switch and/or analog pressure sensor", (R["R805"],),
                       (NASON, REV_SENSOR))
SENSE_KIND = part("thing.pressure-sensing-kind", "pressure switch or sensor", (R["R812"],))
PNEU_ITEMS = group("thing.pneumatic-items", "pneumatic items listed in 9.8", (R["R804"],),
                   (VENT_PLUG, RELIEF, VALVE, TUBING, TRANSDUCER, GAUGE, STORED_GAUGE, WORK_GAUGE, NEEDLE, MANIFOLD,
                    FITTING, CHECK_VALVE, QUICK_EXHAUST, SHUTOFF, REGULATOR, PRIMARY_REG, CYLINDER, PNEU_LINEAR, ROTARY,
                    TANK, COMPRESSOR, FILTER, VENTURI, NASON, REV_SENSOR))
USED = count(PNEU_ITEMS, (Per.EACH_ROBOT,), least=1)
# READING R801/R804/R805/R809/R812: R804's list omits the pressure switch that R805-C requires and R809 and R812
# permit; "explicitly permitted in this section" (R801) is read as the R804 items plus those, so the switch and
# the REV sensor (R805-C) are on the one allow-list.
# READING R804-A/B/G: "functionally equivalent to those provided in the KOP" and "relieve downstream pressure when
# closed" are judged by inspectors (part states); R804-B's flow is typed, its 125 psi setting is R811's Limit.
VENT_EQ = state("ach.vent-plug-kop-equivalent", "vent plug functionally equivalent to the KOP one", (R["R804"],),
                Actor.PART, involves=(VENT_PLUG,), judge=INS)
RELIEF_EQ = state("ach.relief-valve-kop-equivalent", "relief valve functionally equivalent to the KOP one", (R["R804"],),
                  Actor.PART, measured(RELIEF, Measure.FLOW, least=Flow(1, "scfm"), basis=Basis.STATED_BY_MAKER),
                  involves=(RELIEF,), judge=INS)
SHUTOFF_EXH = state("ach.shutoff-valve-exhausting", "shutoff valve relieving downstream pressure to atmosphere when "
                    "closed", (R["R804"],), Actor.PART, involves=(SHUTOFF,), judge=INS)
SV_THREADED = part("thing.solenoid-valve-threaded-port", "solenoid valve threaded port", (R["R804"],), (VALVE,))
SV_QC = part("thing.solenoid-valve-quick-connect", "solenoid valve integrated quick connect tubing connection",
             (R["R804"],), (VALVE,))
SV_THREADS = [state(f"ach.solenoid-port-{t.lower()}", f"{t} solenoid valve port", (R["R804"],), Actor.PART,
                    involves=(SV_THREADED,), judge=INS) for t in ("NPT", "BSPP", "BSPT")]
R804 = (p8req("req.r804", "only explicitly permitted pneumatic items", ("R801", "R804", "R805", "R812"), ROBOT,
              must=Must.ONLY_THESE, among=(PNEU_KIND,),
              involves=(own(VENT_EQ), own(RELIEF_EQ), own(VALVE), own(TUBING), own(TRANSDUCER), own(GAUGE),
                        own(STORED_GAUGE), own(WORK_GAUGE), own(NEEDLE), own(MANIFOLD), own(FITTING), own(CHECK_VALVE),
                        own(QUICK_EXHAUST), own(SHUTOFF_EXH), own(REGULATOR), own(PRIMARY_REG), own(CYLINDER),
                        own(PNEU_LINEAR), own(ROTARY), own(TANK), own(COMPRESSOR), own(FILTER), own(VENTURI),
                        own(NASON), own(REV_SENSOR)),
              excludes=(own(CLIPPARD_WHITE),)),
        p8req("req.r804-c-threads", "solenoid valve ports NPT, BSPP, or BSPT", ("R804",), ROBOT, must=Must.ONLY_THESE,
              among=(SV_THREADED,), involves=tuple(own(x) for x in SV_THREADS)),
        p8lim("limit.r804-c-port", "solenoid valve port diameter at most 1/8 in. (nominal)", ("R804",), SV_THREADED,
              Measure.DIAMETER, most=inch(Fraction(1, 8)), basis=Basis.STATED_BY_MAKER),
        p8lim("limit.r804-c-qc", "quick connect for 1/4 in. (nominal) outside diameter tubing", ("R804",), SV_QC,
              Measure.DIAMETER, most=inch(Fraction(1, 4)), basis=Basis.STATED_BY_MAKER),
        p8lim("limit.r804-d", "tubing at most 1/4 in. (nominal) outside diameter", ("R804",), TUBING, Measure.DIAMETER,
              most=inch(Fraction(1, 4)), basis=Basis.STATED_BY_MAKER),
        p8lim("limit.r804-h", "regulator maximum outlet pressure adjusted to no more than 60 psi", ("R804",),
              group("thing.pressure-regulators", "pressure regulators", (R["R804"],), (REGULATOR, PRIMARY_REG)),
              Measure.PRESSURE, most=PSI(60), basis=Basis.SETTING))
_r804 = rx("R804", "The only pneumatic system items permitted on ROBOTS include the following items:")
S("st.r801-1", "R801", rq("R801", "To satisfy multiple constraints", "shall be used on the ROBOT."), "ONLY_THESE",
  "thing.robot", "use pneumatic parts", among=["thing.pneumatic-item"], when=AW,
  rows=["req.r804", "thing.pneumatic-item"], object=["thing.pneumatic-circuit"])
S("st.r804-1", "R804", _r804, "ONLY_THESE", "thing.robot", "use pneumatic items", among=["thing.pneumatic-item"], when=AW,
  rows=["req.r804", "thing.pneumatic-items"])
_R804_ITEMS = {
    "A": ("A. pneumatic pressure vent plug valves functionally equivalent to those provided in the KOP,",
          ["thing.pressure-vent-plug", "ach.vent-plug-kop-equivalent"], "ONLY_THESE"),
    "B": ("B. pressure relief valves functionally equivalent to those provided in the KOP,",
          ["thing.pressure-relief-valve", "ach.relief-valve-kop-equivalent"], "ONLY_THESE"),
    "E": ("E. pressure transducers, pressure gauges, passive flow control valves (specifically “needle valve”), manifolds, and connecting fittings (including COTS pneumatic U-tubes),",
          ["thing.pressure-transducer", "thing.pressure-gauge", "thing.needle-valve", "thing.pneumatic-manifold",
           "thing.pneumatic-fitting"], "ONLY_THESE"),
    "F": ("F. check and quick exhaust valves, provided that the requirements of R813 are still met.",
          ["thing.check-valve", "thing.quick-exhaust-valve"], "ONLY_THESE"),
    "G": ("G. shutoff valves which relieve downstream pressure to atmosphere when closed (may also be known as 3-way or 3-way exhausting valves),",
          ["thing.shutoff-valve", "ach.shutoff-valve-exhausting"], "ONLY_THESE"),
    "I": ("I. pneumatic cylinders, pneumatic linear actuators, and rotary actuators,",
          ["thing.pneumatic-cylinder", "thing.pneumatic-linear-actuator", "thing.pneumatic-rotary-actuator"], "ONLY_THESE"),
    "J": ("J. pneumatic storage tanks (with the exception of white Clippard tanks P/N AVT-PP-41),",
          ["thing.pneumatic-storage-tank", "thing.clippard-avt-pp-41"], "ONLY_THESE"),
    "L": ("L. debris or coalescing (water) filters, and", ["thing.pneumatic-filter"], "ONLY_THESE"),
}
for _l, (_q, _rows, _mod) in _R804_ITEMS.items():
    S(f"st.r804-{_l.lower()}-1", "R804", _r804 + " ... " + rx("R804", _q), _mod, "thing.robot", "use", item=_l,
      among=["thing.pneumatic-item"], when=AW, rows=["req.r804"] + _rows,
      object=["req.r813-a"] if _l == "F" else [])
S("st.r804-b-2", "R804", rq("R804", "To be considered functionally equivalent the valve must be preset or adjustable to 125 psi",
                            "(~472 cm3/s)."), "MUST", "thing.pressure-relief-valve", "relieve", item="B", measure="FLOW",
  number=num("1", None, "scfm"), when=AW, rows=["ach.relief-valve-kop-equivalent"], object=["limit.r811-setting"])
S("st.r804-ab-3", "R804", rq("R804", "Examples of acceptable valves include Parker PV609-2", "MV709-2.")
  + " ... " + rq("R804", "Examples of acceptable valves include Norgren 16-004-011", "48435K714."), "IS", "req.r804",
  "examples", scope="OUT_NOT_A_RULE")
S("st.r804-c-1", "R804", _r804 + " ... " + rq("R804", "C. solenoid valves with a maximum", "tubing connection,"), "MUST",
  "thing.solenoid-valve-threaded-port", "be at most", item="C", measure="DIAMETER", number=num(None, "1/8", "in"),
  when=AW, rows=["req.r804", "req.r804-c-threads", "limit.r804-c-port", "limit.r804-c-qc", "thing.solenoid-valve-threaded-port",
                 "thing.solenoid-valve-quick-connect"] + [x.id for x in SV_THREADS],
  object=["thing.pneumatic-solenoid-valve"])
S("st.r804-d-1", "R804", _r804 + " ... " + rq("R804", "D. additional pneumatic tubing", "outside diameter,"), "MUST",
  "thing.pneumatic-tubing", "be at most", item="D", measure="DIAMETER", number=num(None, "1/4", "in"), when=AW,
  rows=["req.r804", "limit.r804-d"])
S("st.r804-h-1", "R804", _r804 + " ... " + rq("R804", "H. pressure regulators with the maximum outlet pressure", "(~413 kPa),"),
  "MUST", "thing.pressure-regulators", "be adjusted", item="H", measure="PRESSURE", number=num(None, "60", "psi"),
  when=AW, rows=["req.r804", "limit.r804-h", "thing.pressure-regulators", "thing.pressure-regulator"],
  object=["thing.primary-regulator"])
S("st.r804-k-1", "R804", _r804 + " ... " + rx("R804", "K. 1 compressor that is compliant with R806,"), "MUST",
  "thing.compressor", "be 1", item="K", measure="COUNT", number=num("1", "1", "items"), when=AW,
  rows=["req.r804", "limit.r805-a"])
S("st.r804-m-1", "R804", _r804 + " ... " + rq("R804", "M. Venturi valves (note:", "per “a” in the blue box below)."),
  "ONLY_THESE", "thing.robot", "use", item="M", among=["thing.pneumatic-item"], when=AW,
  rows=["req.r804", "thing.venturi-valve", "thing.venturi-vacuum-side"])
S("st.r804-2", "R804", rq("R804", "The following devices are not considered pneumatic devices",
                          "does not allow them to contain pressurized air)"), "IS", "thing.pneumatic-item",
  "not pneumatic devices", rows=["thing.pneumatic-item"])
R802 = (p8req("req.r802-cots", "all pneumatic items COTS", ("R802",), ROBOT, must=Must.MUST, involves=(own(PNEU_KIND),)),
        p8lim("limit.r802-a", "rated for at least 125 psi (upstream of the primary regulator)", ("R802",), HIGH_ITEM,
              Measure.PRESSURE, least=PSI(125), basis=Basis.STATED_BY_MAKER),
        p8lim("limit.r802-b", "downstream of the primary relieving regulator: rated for at least 70 psi", ("R802",),
              WORK_ITEM, Measure.PRESSURE, least=PSI(70), basis=Basis.STATED_BY_MAKER))
S("st.r802-1", "R802", rq("R802", "All pneumatic items must be COTS pneumatic devices"), "MUST", "thing.robot",
  "use COTS pneumatics", demand=["JUDGED"], when=AW, rows=["req.r802-cots"])
S("st.r802-a-1", "R802", rq("R802", "All pneumatic items must be COTS pneumatic devices", "(~862 kPa) or"), "MUST",
  "thing.high-pressure-item", "be rated", item="A", measure="PRESSURE", number=num("125", None, "psi"), when=AW,
  rows=["limit.r802-a", "thing.high-pressure-item"], object=["thing.pneumatic-high-pressure-side"])
S("st.r802-b-1", "R802", rq("R802", "B. installed downstream of the primary relieving regulator", "(~483 kPa)"), "MUST",
  "thing.working-pressure-item", "be rated", item="B", measure="PRESSURE", number=num("70", None, "psi"), when=AW,
  rows=["limit.r802-b", "thing.working-pressure-item", "thing.pneumatic-working-side"])
S("st.r802-2", "R802", rq("R802", "Any pressure specification such as", "requirements of this rule."), "IS", "limit.r802-a",
  "any specification", rows=["limit.r802-a", "limit.r802-b"])
S("st.r802-3", "R802", rq("R802", "It is recommended that all pneumatic items be rated"), "IS", "limit.r802-a", "advice",
  scope="OUT_NOT_A_RULE")
PNEU_WIRING = part("thing.pneumatic-device-wiring", "wiring for a pneumatic device", (R["R803"],),
                   (VALVE, NASON, REV_SENSOR, COMPRESSOR))
CYL_PIN = part("thing.cylinder-mounting-pin", "mounting pin of a pneumatic cylinder", (R["R803"],), (CYLINDER,))
R803 = p8req("req.r803", "pneumatic COMPONENTS in original, unaltered condition", ("R803",), ROBOT,
             involves=(own(PNEU_KIND),), excludes=(own(TUBING), own(PNEU_WIRING), own(CYL_PIN)))
S("st.r803-1", "R803", rq("R803", "All pneumatic COMPONENTS must be used in their original, unaltered condition.",
                          "Exceptions are as follows:"), "MUST_NOT", "thing.robot", "alter pneumatics", demand=["JUDGED"],
  when=AW, exceptions=[("LEFT_OUT", "Exceptions are as follows")], rows=["req.r803"])
for _l, _s, _e, _rows in (("A", "A. tubing may be cut,", None, []),
                          ("B", "B. wiring for pneumatic devices may be modified", "interface with the control system,",
                           ["thing.pneumatic-device-wiring"]),
                          ("C", "C. assembling and connecting pneumatic COMPONENTS", "quick-connect fittings, etc.,", []),
                          ("D", "D. removing the mounting pin from a pneumatic cylinder", "is not modified, and",
                           ["thing.cylinder-mounting-pin"]),
                          ("E", "E. labeling applied to indicate device purpose", "functional performance, etc.", [])):
    S(f"st.r803-{_l.lower()}-1", "R803", rx("R803", _s) if _e is None else rq("R803", _s, _e), "MAY", "thing.robot",
      "alter", item=_l, when=AW, rows=["req.r803"] + _rows,
      object={"A": ["thing.pneumatic-tubing"], "D": ["thing.pneumatic-cylinder"]}.get(_l, []))
S("st.r803-2", "R803", rq("R803", "Do not, for example, paint, file, machine", "Consider pneumatic COMPONENTS sacred."),
  "IS", "req.r803", "examples", scope="OUT_NOT_A_RULE")
R805 = (p8lim("limit.r805-a", "1 compressor (if pneumatics are used)", ("R804", "R805", "R806"), COMPRESSOR, Measure.COUNT,
              least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,), conditions=(USED,)),
        p8lim("limit.r805-b", "a pressure relief valve", ("R805",), RELIEF, Measure.COUNT, least=Count(1),
              per=(Per.EACH_ROBOT,), conditions=(USED,)),
        p8lim("limit.r805-c", "a Nason pressure switch and/or REV Analog Pressure Sensor", ("R805",), PRESSURE_SENSE,
              Measure.COUNT, least=Count(1), per=(Per.EACH_ROBOT,), conditions=(USED,)),
        p8lim("limit.r805-d", "at least 1 pressure vent plug", ("R805",), VENT_PLUG, Measure.COUNT, least=Count(1),
              per=(Per.EACH_ROBOT,), conditions=(USED,)),
        p8lim("limit.r805-e-stored", "stored pressure gauge", ("R805",), STORED_GAUGE, Measure.COUNT, least=Count(1),
              per=(Per.EACH_ROBOT,), conditions=(USED,)),
        p8lim("limit.r805-e-working", "working pressure gauge", ("R805",), WORK_GAUGE, Measure.COUNT, least=Count(1),
              per=(Per.EACH_ROBOT,), conditions=(USED,)),
        p8lim("limit.r805-f", "1 primary working pressure regulator", ("R805", "R808"), PRIMARY_REG, Measure.COUNT,
              least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,), conditions=(USED,)))
_r805 = rq("R805", "If pneumatic COMPONENTS are used, the following items are required", "as illustrated in Figure 9-17.")
for _l, _q, _lim, _n, _extra in (("A", "A. 1 FIRST Robotics Competition legal compressor (per R806),", "limit.r805-a", ("1", "1"), []),
                                 ("B", "B. a pressure relief valve (per R804-B) connected and calibrated (per R811),", "limit.r805-b", ("1", None), ["req.r811-way"]),
                                 ("C", "C. a Nason pressure switch (P/N SM-2B-115R/443) and/or REV Robotics Analog Pressure Sensor (P/N REV-11-1107) connected and wired per R812,", "limit.r805-c", ("1", None), ["req.r812-a"]),
                                 ("D", "D. at least 1 pressure vent plug plumbed (per R813),", "limit.r805-d", ("1", None), ["req.r813-a"]),
                                 ("E", "E. stored pressure gauge and working pressure gauge (per R810), and", "limit.r805-e-stored", ("1", None), ["req.r810"]),
                                 ("F", "F. 1 primary working pressure regulator (per R808).", "limit.r805-f", ("1", "1"), ["req.r808-regulator"])):
    S(f"st.r805-{_l.lower()}-1", "R805", _r805 + " ... " + rx("R805", _q), "MUST", "thing.robot", "have", item=_l,
      measure="COUNT", number=num(_n[0], _n[1], "items"), when=AW,
      conditions=[("AMOUNT", "If pneumatic COMPONENTS are used")],
      rows=[_lim] + (["limit.r805-e-working", "thing.stored-pressure-gauge", "thing.working-pressure-gauge"] if _l == "E" else [])
      + (["thing.pressure-sensing-devices", "thing.nason-pressure-switch", "thing.rev-analog-pressure-sensor"] if _l == "C" else [])
      + (["thing.primary-regulator"] if _l == "F" else []),
      object=_extra + ["thing.pneumatic-items", "req.r804", "thing.pneumatic-circuit"]
      + {"B": ["thing.pressure-relief-valve"], "D": ["thing.pressure-vent-plug"]}.get(_l, []))
R806 = (p8req("req.r806", "compressed air from the 1 onboard compressor only", ("R806",), ROBOT, must=Must.MUST,
              involves=(own(COMPRESSOR),)),
        p8lim("limit.r806-flow", "nominal 1.1 cfm flow rate @ 12VDC at any pressure", ("R806",), COMPRESSOR, Measure.FLOW,
              most=Flow(Fraction(11, 10), "cfm"), basis=Basis.STATED_BY_MAKER,
              conditions=(measured(COMPRESSOR, Measure.VOLTAGE, least=Voltage(12), most=Voltage(12),
                                   basis=Basis.STATED_BY_MAKER),)))
S("st.r806-1", "R806", rq("R806", "Throughout an event, compressed air on the ROBOT must be provided by its 1 onboard compressor only."),
  "MUST", "thing.robot", "use only its compressor", demand=["JUDGED"], when=AW, rows=["req.r806"])
S("st.r806-2", "R806", rq("R806", "Compressor specifications must not exceed nominal 1.1 cfm"), "MUST", "thing.compressor",
  "not exceed", measure="FLOW", number=num(None, "1.1", "cfm"), when=AW, conditions=[("AMOUNT", "@ 12VDC")],
  rows=["limit.r806-flow"])
S("st.r806-3", "R806", rq("R806", "A ROBOT’S compressor may be substituted by another compressor", "sourced from a single compressor."),
  "MUST", "thing.robot", "use 1 designated compressor at a time", demand=["JUDGED"], when=AW,
  rows=["req.r806"], object=["limit.r805-a"])
S("st.r806-4", "R806", rq("R806", "Note: Viair C-series compressors"), "IS", "limit.r802-a", "Viair C-series meet it",
  scope="OUT_NOT_A_RULE")
R807 = (p8lim("limit.r807", "stored air pressure no greater than 120 psi", ("R807",), HIGH, Measure.PRESSURE,
              most=PSI(120)),
        p8req("req.r807-offboard", "no stored air pressure intended for the ROBOT off-board", ("R807",), ROBOT))
S("st.r807-1", "R807", rq("R807", "Stored air pressure on the ROBOT must be no greater than 120 psi"), "MUST",
  "thing.pneumatic-high-pressure-side", "hold at most", measure="PRESSURE", number=num(None, "120", "psi"), when=AW,
  rows=["limit.r807"])
S("st.r807-2", "R807", rq("R807", "No stored air pressure intended for the ROBOT may be located off-board the ROBOT."),
  "MUST_NOT", "thing.robot", "store air off-board", demand=["JUDGED"], when=AW, rows=["req.r807-offboard"])
R808 = (p8lim("limit.r808", "working air pressure no greater than 60 psi", ("R808",), WORK, Measure.PRESSURE, most=PSI(60)),
        p8req("req.r808-regulator", "through a single primary adjustable, relieving, pressure regulator", ("R808",), ROBOT,
              must=Must.MUST, involves=(own(PRIMARY_REG),)))
_r808 = rq("R808", "Working air pressure (air pressure used to actuate devices)", "relieving, pressure regulator.")
S("st.r808-1", "R808", _r808, "MUST", "thing.pneumatic-working-side", "be at most", measure="PRESSURE",
  number=num(None, "60", "psi"), when=AW, rows=["limit.r808"])
S("st.r808-2", "R808", _r808, "MUST", "thing.primary-regulator", "be single", measure="COUNT",
  number=num("1", "1", "items"), when=AW, rows=["limit.r805-f"])
S("st.r808-3", "R808", _r808, "MUST", "thing.robot", "use an adjustable, relieving regulator", demand=["JUDGED"],
  when=AW, rows=["req.r808-regulator"])
S("st.r808-4", "R808", rq("R808", "Examples of acceptable valves include Norgren regulator"), "IS", "req.r808-regulator",
  "examples", scope="OUT_NOT_A_RULE")
R809 = p8req("req.r809", "only these items upstream from the regulator", ("R809",), HIGH, must=Must.ONLY_THESE,
             among=(HIGH_ITEM,),
             involves=(own(COMPRESSOR), own(RELIEF), own(NASON), own(VENT_PLUG), own(GAUGE), own(STORED_GAUGE),
                       own(TANK), own(TUBING), own(TRANSDUCER), own(REV_SENSOR), own(FILTER), own(FITTING)))
# READING R809: the REV Analog Pressure Sensor (R812-B, on the high-pressure side) is a pressure transducer.
S("st.r809-1", "R809", rq("R809", "Only the compressor, relief valve, pressure switch", "upstream from the regulator."),
  "ONLY_THESE", "thing.pneumatic-high-pressure-side", "hold", among=["thing.high-pressure-item"], when=AW,
  rows=["req.r809", "thing.high-pressure-item"])
S("st.r809-2", "R809", rq("R809", "It is recommended that all COMPONENTS in the high-pressure pneumatic circuit"), "IS",
  "req.r809", "advice", scope="OUT_NOT_A_RULE")
GAUGES = group("thing.pressure-gauges", "pressure gauges", (R["R810"],), (GAUGE, STORED_GAUGE, WORK_GAUGE))
GAUGE_UNITS = [state(f"ach.gauge-shows-{u.lower()}", f"pressure gauge showing {u}", (R["R810"],), Actor.PART,
                     involves=(GAUGES,), judge=INS) for u in ("psi", "kPa")]
R810 = (p8req("req.r810", "pressure gauges in easily visible locations", ("R810",), ROBOT, must=Must.MUST,
              involves=(own(STORED_GAUGE), own(WORK_GAUGE))),
        p8req("req.r810-units", "pressure in psi or kPa", ("R810",), ROBOT, must=Must.ONLY_THESE, among=(GAUGES,),
              involves=tuple(own(x) for x in GAUGE_UNITS)))
S("st.r810-1", "R810", rq("R810", "Pressure gauges must be placed in easily visible locations", "stored and working pressures, respectively."),
  "MUST", "thing.robot", "place gauges visibly", demand=["JUDGED"], when=AW,
  rows=["req.r810", "thing.stored-pressure-gauge", "thing.working-pressure-gauge"], object=["thing.pressure-gauge"])
S("st.r810-2", "R810", rq("R810", "Pressure gauges must show pressure in psi or kPa."), "ONLY_THESE", "thing.robot",
  "show units", among=["thing.pressure-gauges"], when=AW,
  rows=["req.r810-units", "thing.pressure-gauges"] + [x.id for x in GAUGE_UNITS])
COMP_OUT = part("thing.compressor-output-port", "compressor output port", (R["R811"],), (COMPRESSOR,))
RELIEF_LINK = part("thing.relief-valve-attachment", "attachment of the relief valve to the compressor", (R["R811"],),
                   (COMP_OUT,))
RELIEF_LINK_ITEM = part("thing.relief-attachment-item", "item between the relief valve and the compressor output port",
                        (R["R811"],), (RELIEF_LINK,))
HARD = state("ach.fitting-hard", "legal hard fitting (e.g. brass, nylon)", (R["R811"],), Actor.PART, involves=(FITTING,),
             judge=INS)
R811 = (p8req("req.r811-way", "attached directly to the compressor or by legal hard fittings", ("R811",), RELIEF_LINK,
              must=Must.ONLY_THESE, among=(RELIEF_LINK_ITEM,), involves=(own(HARD),)),
        p8lim("limit.r811-setting", "relief valve set to release air at 125 psi", ("R811", "R804"), RELIEF,
              Measure.PRESSURE, least=PSI(125), most=PSI(125), basis=Basis.SETTING))
S("st.r811-1", "R811", rq("R811", "The relief valve must be attached directly to the compressor", "compressor output port."),
  "ONLY_THESE", "thing.relief-valve-attachment", "attach", among=["thing.relief-attachment-item"], when=AW,
  rows=["req.r811-way", "thing.relief-valve-attachment", "thing.relief-attachment-item", "ach.fitting-hard",
        "thing.compressor-output-port"])
S("st.r811-2", "R811", rq("R811", "Teams are required to check and/or adjust the relief valve"), "MUST",
  "thing.pressure-relief-valve", "release at", measure="PRESSURE", number=num("125", "125", "psi"), when=AW,
  rows=["limit.r811-setting"])
S("st.r811-3", "R811", rq("R811", "The valve may or may not have been calibrated"), "IS", "limit.r811-setting", "notes",
  scope="OUT_NOT_A_RULE")
PNEU_SWITCH_IN = part("thing.pneumatics-pressure-switch-input", "PCM/PH pressure switch input", (R["R812"],), (PCM, PH))
NASON_WIRE = part("thing.nason-switch-wire", "pressure switch wire", (R["R812"],), (NASON,))
SWITCH_CONN_KIND = part("thing.pressure-switch-connection", "what a pressure switch wire connects to", (R["R812"],))
RELAY_COMPRESSOR = count(COMPRESSOR, (RELAY_MODULE,), least=1)
RIO_FOR_RELAY = state("ach.roborio-compressor-on-relay", "roboRIO, the compressor controlled using it and a relay",
                      (R["R812"],), Actor.PART, RELAY_COMPRESSOR, involves=(ROBORIO,), judge=INS)
PH_ANALOG0 = part("thing.ph-analog-input-0", "PH analog input 0", (R["R812"],), (PH,))
REV_OUT = part("thing.rev-sensor-analog-output", "REV Analog Pressure Sensor analog output", (R["R812"],), (REV_SENSOR,))
PH_FIRMWARE = part("thing.ph-firmware", "PH firmware", (R["R812"],), (PH,))
R812 = (p8req("req.r812-side", "pressure switch on the high-pressure side, sensing the stored pressure", ("R812",), ROBOT,
              must=Must.MUST, involves=(own(PRESSURE_SENSE), own(HIGH))),
        p8req("req.r812-kind", "Nason SM-2B-115R/443 and/or REV-11-1107", ("R812",), ROBOT, must=Must.ONLY_THESE,
              among=(SENSE_KIND,), involves=(own(NASON), own(REV_SENSOR))),
        p8req("req.r812-a", "Nason wires directly to the PCM/PH pressure switch input, or to the roboRIO with relay control",
              ("R812",), NASON_WIRE, must=Must.ONLY_THESE, among=(SWITCH_CONN_KIND,),
              involves=(own(PNEU_SWITCH_IN), own(RIO_FOR_RELAY))),
        p8req("req.r812-a-program", "roboRIO programmed to sense the switch and operate the compressor relay", ("R812",),
              ROBORIO, must=Must.MUST, conditions=(RELAY_COMPRESSOR,)),
        p8req("req.r812-b", "REV sensor analog output directly to PH analog input 0", ("R812",), REV_OUT, must=Must.MUST,
              involves=(own(PH_ANALOG0),)),
        p8lim("limit.r812-b-firmware", "PH firmware 22.0.2 or newer", ("R812",), PH_FIRMWARE, Measure.VERSION,
              least=Version(22, 0, 2), per=(Per.EACH_ITEM, PH), conditions=(count(REV_SENSOR, (PH,), least=1),)),
        p8lim("limit.r812-b-ph-only", "REV sensor only with PH compressor control", ("R812",), REV_SENSOR, Measure.COUNT,
              most=Count(0), per=(PH,), conditions=(count(COMPRESSOR, (PH,), most=0),)))
S("st.r812-1", "R812", rq("R812", "The pressure switch must be connected to the high-pressure side", "stored pressure of the circuit."),
  "MUST", "thing.robot", "connect to the high-pressure side", demand=["JUDGED"], when=AW, rows=["req.r812-side"],
  object=["thing.pneumatic-high-pressure-side"])
S("st.r812-2", "R812", rq("R812", "It must be either:", "A. Nason P/N SM-2B-115R/443 (wired as described) and/or")
  + " ... " + rx("R812", "B. REV Robotics P/N REV-11-1107 (wired as described)"), "ONLY_THESE", "thing.robot",
  "use a pressure switch", among=["thing.pressure-sensing-kind"], when=AW,
  rows=["req.r812-kind", "thing.pressure-sensing-kind", "thing.nason-pressure-switch"], object=["req.r804"])
S("st.r812-a-1", "R812", rq("R812", "The 2 wires from the pressure switch must be connected directly", "to the roboRIO."),
  "ONLY_THESE", "thing.nason-switch-wire", "connect", item="A", among=["thing.pressure-switch-connection"], when=AW,
  rows=["req.r812-a", "thing.nason-switch-wire", "thing.pressure-switch-connection",
        "thing.pneumatics-pressure-switch-input", "ach.roborio-compressor-on-relay"])
S("st.r812-a-2", "R812", rq("R812", "If connected to the roboRIO, the roboRIO must be programmed", "over-pressuring the system."),
  "MUST", "thing.roborio", "be programmed", item="A", demand=["JUDGED"], when=AW,
  conditions=[("STATE", "If connected to the roboRIO")], rows=["req.r812-a-program"])
S("st.r812-b-1", "R812", rq("R812", "The analog output of the sensor must be connected directly to analog input 0 of the PH",
                            "controlling the compressor."), "MUST", "thing.rev-sensor-analog-output", "connect", item="B",
  demand=["JUDGED"], when=AW, rows=["req.r812-b", "thing.rev-sensor-analog-output", "thing.ph-analog-input-0"])
S("st.r812-b-2", "R812", rx("R812", "(with firmware version 22.0.2 or newer)"), "MUST", "thing.ph-firmware", "be version",
  item="B", measure="VERSION", number=num("22.0.2", None, "version"), when=AW,
  rows=["limit.r812-b-firmware", "thing.ph-firmware"])
S("st.r812-b-3", "R812", rq("R812", "The REV Robotics Analog Pressure Sensor may only be used with PH compressor control"),
  "MUST_NOT", "thing.rev-analog-pressure-sensor", "be used with PCM control", item="B", measure="COUNT",
  number=num(None, "0", "items"), when=AW, rows=["limit.r812-b-ph-only"])
R813 = (p8req("req.r813-a", "vent plug relieves all stored pressure to atmosphere in a reasonable time", ("R813",), ROBOT,
              must=Must.MUST, involves=(own(VENT_PLUG),)),
        p8req("req.r813-b", "vent plug visible and easily accessible", ("R813",), ROBOT, must=Must.MUST,
              involves=(own(VENT_PLUG),)))
S("st.r813-a-1", "R813", rq("R813", "Any pressure vent plug must be:", "in a reasonable amount of time and"), "MUST",
  "thing.robot", "vent", item="A", demand=["JUDGED"], when=AW, rows=["req.r813-a"], object=["thing.pressure-vent-plug"])
S("st.r813-b-1", "R813", rq("R813", "B. placed on the ROBOT so that it is visible and easily accessible."), "MUST",
  "thing.robot", "place", item="B", demand=["JUDGED"], when=AW, rows=["req.r813-b"])
SV_OUTPUT = part("thing.solenoid-valve-output", "solenoid valve output", (R["R814"],), (VALVE,))
R814 = p8req("req.r814", "outputs of multiple solenoid valves not plumbed together", ("R814",), ROBOT,
             involves=(own(SV_OUTPUT),))
S("st.r814-1", "R814", rq("R814", "The outputs from multiple solenoid valves must not be plumbed together."), "MUST_NOT",
  "thing.robot", "plumb together", demand=["JUDGED"], when=AW, rows=["req.r814", "thing.solenoid-valve-output"])

# ---- 9.9 OPERATOR CONSOLE (team equipment: one copy per team)


def console_part(ident, label, sources, part_of=(OPERATOR_CONSOLE,), copies=Blank.NOT_STATED) -> Thing:
    return thing(ident, label, sources, ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, copies, part_of)


MODE_APP = console_part("thing.mode-setting-application", "application specifying and communicating the ROBOT "
                        "operating mode and state", (R["R901"],), copies=Blank.NOT_APPLICABLE)
DS_HOST = console_part("thing.driver-station-host", "device hosting the Driver Station Software", (R["R901"], R["R903"]))
R901 = (rreq("req.r901", "Driver Station Software the only application setting operating mode and state", (R["R901"],),
             OPERATOR_CONSOLE, must=Must.ONLY_THESE, among=(MODE_APP,), involves=(own(DS_SOFTWARE),), when=PLAY),
        rlim("limit.r901-version", "Driver Station Software version 23.1 or newer", (R["R901"],), DS_SOFTWARE,
             Measure.VERSION, least=Version(23, 1)))
S("st.r901-1", "R901", rq("R901", "The Driver Station Software provided by National Instruments", "to the ROBOT."),
  "ONLY_THESE", "thing.operator-console", "set mode and state", among=["thing.mode-setting-application"],
  when=PLAY_WHEN, rows=["req.r901", "thing.mode-setting-application"], object=["thing.driver-station-software"])
S("st.r901-2", "R901", rq("R901", "The Driver Station Software must be version 23.1 or newer."), "MUST",
  "thing.driver-station-software", "be version", measure="VERSION", number=num("23.1", None, "version"), when=INSPW,
  rows=["limit.r901-version"])
S("st.r901-3", "R901", rq("R901", "Teams are permitted to use a portable computing device of their choice"), "IS",
  "thing.driver-station-host", "any portable computing device", rows=["thing.driver-station-host"])
DISPLAY = console_part("thing.console-graphic-display", "OPERATOR CONSOLE graphic display", (R["R902"],))
R902 = (rlim("limit.r902-display", "a graphic display for Driver Station diagnostics", (R["R902"],), DISPLAY,
             Measure.COUNT, least=Count(1), per=(Per.EACH_TEAM,)),
        rreq("req.r902-visible", "screen clearly seen during inspection and in a MATCH", (R["R902"],), OPERATOR_CONSOLE,
             must=Must.MUST, involves=(own(DISPLAY),), when=(Stage.INSPECTION, *PLAY)))
S("st.r902-1", "R902", rq("R902", "The OPERATOR CONSOLE, the set of COMPONENTS and MECHANISMS", "Driver Station Software diagnostic information."),
  "MUST", "thing.console-graphic-display", "include", measure="COUNT", number=num("1", None, "items"), when=INSPW,
  rows=["limit.r902-display", "thing.console-graphic-display"], object=["thing.operator-console"])
S("st.r902-2", "R902", rq("R902", "It must be positioned within the OPERATOR CONSOLE so that the screen display can be clearly seen"),
  "MUST", "thing.operator-console", "position the display", demand=["JUDGED"], when=["INSPECTION"] + PLAY_WHEN,
  rows=["req.r902-visible"])
S("st.operator-console-1", "OPERATOR CONSOLE", gquote("OPERATOR CONSOLE"), "IS", "thing.operator-console", "is",
  rows=["thing.operator-console"])
FMS_LINK = console_part("thing.fms-connection", "connection between the FMS Ethernet cable and the Driver Station host", (R["R903"],), (OPERATOR_CONSOLE,), Blank.NOT_APPLICABLE)
FMS_LINK_ITEM = console_part("thing.fms-connection-item", "item in the FMS Ethernet connection", (R["R903"],), (FMS_LINK,))
CONSOLE_PIGTAIL = console_part("thing.console-ethernet-pigtail", "Ethernet pigtail", (R["R903"],))
CONVERTER = console_part("thing.ethernet-converter", "Ethernet converter (docking station, USB-Ethernet, "
                         "Thunderbolt-Ethernet)", (R["R903"],))
CONVERTER_PORT = console_part("thing.ethernet-converter-port", "Ethernet port of an Ethernet converter", (R["R903"],),
                              (CONVERTER,))
SINGLE_PORT = state("ach.converter-single-port", "single-port Ethernet converter", (R["R903"],), Actor.PART,
                    count(CONVERTER_PORT, (CONVERTER,), most=1), involves=(CONVERTER,), judge=INS)
CONSOLE_ETH_PORT = console_part("thing.console-ethernet-port", "Ethernet port on the OPERATOR CONSOLE", (R["R903"],))
R903 = (rreq("req.r903", "interface with the FMS only via the DRIVER STATION Ethernet cable", (R["R903"],),
             OPERATOR_CONSOLE, must=Must.MUST, involves=(own(DS_HOST), own(DS_ETHERNET)), when=PLAY),
        rreq("req.r903-way", "directly via an Ethernet pigtail, or a single-port Ethernet converter (not a switch)",
             (R["R903"],), FMS_LINK, must=Must.ONLY_THESE, among=(FMS_LINK_ITEM,),
             involves=(own(CONSOLE_PIGTAIL), own(SINGLE_PORT)), when=PLAY),
        rreq("req.r903-port", "OPERATOR CONSOLE Ethernet port easily and quickly accessible", (R["R903"],),
             OPERATOR_CONSOLE, must=Must.MUST, involves=(own(CONSOLE_ETH_PORT),)))
S("st.r903-1", "R903", rq("R903", "Devices hosting the Driver Station Software must only interface with the FMS",
                          "(e.g. not through a switch)."), "MUST", "thing.operator-console", "interface only via the cable",
  demand=["JUDGED"], when=PLAY_WHEN, rows=["req.r903"], object=["thing.driver-station-ethernet-cable:OWN", "thing.driver-station-host"])
S("st.r903-2", "R903", rq("R903", "Teams may connect the FMS Ethernet cable", "Thunderbolt-Ethernet converter, etc.)."),
  "ONLY_THESE", "thing.fms-connection", "connect", among=["thing.fms-connection-item"], when=PLAY_WHEN,
  rows=["req.r903-way", "thing.fms-connection", "thing.fms-connection-item", "thing.console-ethernet-pigtail",
        "thing.ethernet-converter", "thing.ethernet-converter-port", "ach.converter-single-port"])
S("st.r903-3", "R903", rq("R903", "The Ethernet port on the OPERATOR CONSOLE must be easily and quickly accessible."),
  "MUST", "thing.operator-console", "be accessible", demand=["JUDGED"], when=INSPW,
  rows=["req.r903-port", "thing.console-ethernet-port"])
S("st.r903-4", "R903", rq("R903", "Teams are strongly encouraged to use pigtails", "protect the port from accidental damage."),
  "IS", "req.r903-way", "advice", scope="OUT_NOT_A_RULE")
CONSOLE_ITEM = console_part("thing.operator-console-item", "item of the OPERATOR CONSOLE", (R["R904"],))
HELD_WORN = state("ach.console-item-held-or-worn", "held or worn by the DRIVERS during the MATCH", (R["R904"],),
                  Actor.PART, touches(CONSOLE_ITEM, (own(DRIVER),)), involves=(CONSOLE_ITEM,), judge=INS)
R904 = (rlim("limit.r904-a", "not longer than 5 ft.", (R["R904"],), OPERATOR_CONSOLE, Measure.LENGTH, most=ft(5, 0)),
        rlim("limit.r904-b", "not deeper than 1 ft. 2 in. (excluding items held or worn by the DRIVERS)", (R["R904"],),
             OPERATOR_CONSOLE, Measure.DEPTH, most=ft(1, 2), excludes=(HELD_WORN,)),
        rlim("limit.r904-c", "not more than 6 ft. 6 in. above the floor", (R["R904"],), OPERATOR_CONSOLE,
             Measure.TOP_ABOVE, most=ft(6, 6), reference=Datum.FLAT_FLOOR),
        rreq("req.r904-d", "not attach to the FIELD (except as permitted by G301)", (R["R904"],), OPERATOR_CONSOLE,
             involves=(FIELD,), excludes=(own(DS_LOOP_TAPE), own(DS_OUTLET), own(DS_ETHERNET))))
_r904 = rx("R904", "The OPERATOR CONSOLE must not")
S("st.r904-a-1", "R904", _r904 + " ... " + rx("R904", "A. be longer than 5 ft. (~152 cm),"), "MUST_NOT",
  "thing.operator-console", "be longer", item="A", measure="LENGTH", number=num(None, "5", "ft"), when=INSPW,
  rows=["limit.r904-a"])
S("st.r904-b-1", "R904", _r904 + " ... " + rq("R904", "B. be deeper than 1 ft. 2 in.", "during the MATCH),"), "MUST_NOT",
  "thing.operator-console", "be deeper", item="B", measure="DEPTH", number=num(None, "14", "in"), when=INSPW,
  exceptions=[("LEFT_OUT", "any items that are held or worn by the DRIVERS during the MATCH")],
  rows=["limit.r904-b", "thing.operator-console-item", "ach.console-item-held-or-worn"])
S("st.r904-c-1", "R904", _r904 + " ... " + rx("R904", "C. extend more than 6 ft. 6 in. (~198 cm) above the floor, or"),
  "MUST_NOT", "thing.operator-console", "extend above", item="C", measure="TOP_ABOVE", number=num(None, "78", "in"),
  when=INSPW, rows=["limit.r904-c"])
S("st.r904-d-1", "R904", _r904 + " ... " + rx("R904", "D. attach to the FIELD (except as permitted by G301)."), "MUST_NOT",
  "thing.operator-console", "attach to the FIELD", item="D", demand=["JUDGED"], when=INSPW,
  exceptions=[("ELSEWHERE", "except as permitted by G301")], rows=["req.r904-d"],
  object=["thing.field", "req.g301-c-console"])
S("st.r904-2", "R904", rq("R904", "There is a 4 ft. 6 in. (~137 cm) long", "See Section 5.7.1 DRIVER STATIONS for details."),
  "IS", "thing.driver-station-hook-and-loop", "described in 5.7.1", scope="OUT_NOT_A_RULE")
S("st.r904-3", "R904", rq("R904", "Please note that while there is no hard weight limit"), "IS", "limit.r904-a",
  "no weight limit", scope="OUT_NOT_A_RULE")
CONSOLE_WIRELESS = console_part("thing.console-wireless-communication", "wireless communication to, from, or within the "
                                "OPERATOR CONSOLE", (R["R905"],), copies=Blank.NOT_APPLICABLE)
R905 = rreq("req.r905", "FIELD wireless only", (R["R905"],), OPERATOR_CONSOLE, must=Must.ONLY_THESE,
            among=(CONSOLE_WIRELESS,), involves=(ARENA_NET,))
S("st.r905-1", "R905", rq("R905", "Other than the system provided by the FIELD", "within the OPERATOR CONSOLE."),
  "ONLY_THESE", "thing.operator-console", "communicate wirelessly", among=["thing.console-wireless-communication"],
  when=INSPW, rows=["req.r905", "thing.console-wireless-communication"], object=["thing.arena-ethernet-network"])
S("st.r905-2", "R905", rq("R905", "Examples of prohibited wireless systems include", "is not considered wireless communication and is allowed."),
  "IS", "req.r905", "examples; motion sensing devices are not wireless", rows=["req.r905"])
R906 = [rreq(f"req.r906-{n}", f"OPERATOR CONSOLE: {lab}", (R["R906"],), OPERATOR_CONSOLE)
        for n, lab in (("hazardous", "not made using hazardous materials"), ("unsafe", "not unsafe"),
                       ("unsafe-condition", "does not cause an unsafe condition"),
                       ("interfere", "does not interfere with other DRIVE TEAMS or the operation of other ROBOTS"))]
for _n in ("hazardous", "unsafe", "unsafe-condition", "interfere"):
    S(f"st.r906-{_n}", "R906", rq("R906", "OPERATOR CONSOLES shall not be made using hazardous materials", "operation of other ROBOTS."),
      "MUST_NOT", "thing.operator-console", _n, demand=["JUDGED"], when=INSPW, rows=[f"req.r906-{_n}"])

# ---- 10.1 (in scope): I101 built by the team; I103 everything presented at most 150 lb.
MAJOR_MECH = part("thing.major-mechanism", "MAJOR MECHANISM", (R["I101"],), copies=Blank.NOT_STATED)
I101 = rreq("req.i101", "ROBOT and its MAJOR MECHANISMS built by the team", (R["I101"],), ROBOT, must=Must.MUST,
            involves=(own(MAJOR_MECH),))
S("st.i101-1", "I101", rq("I101", "The ROBOT and its MAJOR MECHANISMS must be built by the FIRST Robotics Competition team."),
  "MUST", "thing.robot", "be built by the team", demand=["JUDGED"], when=INSPW, rows=["req.i101"])
S("st.i101-2", "I101", rq("I101", "A MAJOR MECHANISM is a group of COMPONENTS and/or MECHANISMS", "without the assistance of another ROBOT."),
  "IS", "thing.major-mechanism", "is", rows=["thing.major-mechanism"])
S("st.i101-3", "I101", rq("I101", "This rule requires that the ROBOT and its MAJOR MECHANISMS were built by its team",
                          "and providing a small piece."), "IS", "req.i101", "blue box", scope="OUT_NOT_A_RULE")
# READING I103: mechanisms presented for MATCHES but not on the ROBOT are a ROBOT_PART that is part_of nothing (off
# the ROBOT); the total with the ROBOT is per robot (pattern `presented`); the R103 exceptions are `excludes`.
ALT_MECH = thing("thing.alternate-mechanism", "MECHANISM presented at inspection, off the ROBOT", (R["I103"],),
                 ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, Blank.NOT_STATED, ())
INSPECTED = group("thing.inspected-robot-and-mechanisms", "ROBOT and every MECHANISM presented at inspection",
                  (R["I103"],), (ROBOT, ALT_MECH), term=Blank.NOT_STATED)
I103 = rlim("limit.i103", "everything presented at inspection at most 150 lb", (R["I103"],), INSPECTED,
            Measure.MASS, most=Mass(150, "lb"), per=(Per.EACH_ROBOT,),
            excludes=(OPERATOR_CONSOLE, BUMPERS, BATTERY, LOCATION_TAG))
S("st.i103-1", "I103", rq("I103", "At the time of inspection, the OPERATOR CONSOLE and the ROBOT must be presented",
                          "the ROBOT configuration used in a MATCH may not violate R103)."), "MUST",
  "thing.inspected-robot-and-mechanisms", "weigh at most", measure="MASS", number=num(None, "150", "lb"), when=INSPW,
  rows=["limit.i103", "thing.inspected-robot-and-mechanisms", "thing.alternate-mechanism"], object=["limit.r103"])
S("st.i103-2", "I103", rq("I103", "The OPERATOR CONSOLE and exceptions listed in R103 are not included in this weight."),
  "IS", "limit.i103", "excluded", exceptions=[("LEFT_OUT", "The OPERATOR CONSOLE and exceptions listed in R103")],
  rows=["limit.i103"], object=["thing.bumpers", "thing.battery", "thing.location-tag"])

# =====================================================================================================
# Pass 8. Cross-rule costs
# =====================================================================================================
# H309-A ("in compliance with all ROBOT rules") and C ("confined to its STARTING CONFIGURATION (reference R102 and
# R104)"): one CostOnRules over every Limit and Requirement that cites an R-numbered rule (section 9), checked at
# MATCH_START: the MATCH is held until fixed; if not a quick remedy, the ROBOT is DISABLED.
# READING H309-A: "ROBOT rules" are the R-numbered rules of section 9 (R101-R906), 9.9's console rules included,
# since section 9 is titled ROBOT CONSTRUCTION RULES and numbers them all R.


ROBOT_RULE_ROWS = tuple(sorted({r.id: r for r in rule_rows(globals(), "R") + rule_rows(globals(), "H309")}.values(),
                               key=lambda r: r.id))
# READING (amended, B2): a row whose own rule is a game rule (its first source is a G rule pointing to the ROBOT rule
# for its band: G103 "BUMPERS must be in the BUMPER ZONE (see R402) during the MATCH", 7, l.1448, p. 52) is not a
# ROBOT rule; H309 A's "all ROBOT rules" (l.2196, p. 71) are section 9's, so G103's Limits carry FOUL/DISABLED and
# H201's cards only.
# READING (amended, B3): the owner's ruling of 2026-12-02, by rule number. H309 "When placed on the FIELD for a MATCH,
# each ROBOT must be: A. in compliance with all ROBOT rules, i.e. has passed inspection" (l.2194-2196, p. 71), with
# "Violation: If fix is a quick remedy, the MATCH won’t start until all requirements are met. If it is not a quick
# remedy, the offending ROBOT will be DISABLED" (l.2210, p. 71). "ROBOT rules" are section 9's, "9 ROBOT CONSTRUCTION
# RULES" (l.2314, p. 74): each row whose own rule (its first numbered rule, `rule_rows`) is an R rule takes this cost,
# and so do H309's own rows (B, D to G), the rule that states it. Section 10's "INSPECTION & ELIGIBILITY RULES"
# (l.3676, p. 112: I103) are not ROBOT rules and carry only H201's cards.
H309_COST = CostOnRules(id="cost.h309", label="ROBOT rules at MATCH setup: MATCH held; DISABLED if not a quick remedy",
                        sources=(H["H309"],), rules=ROBOT_RULE_ROWS, consequences=H309_TIERS)
S("st.h309-a-1", "H309", _h309_lead + " ... " + rq("H309", "A. in compliance with all ROBOT rules", "Inspection & Eligibility Rules),"),
  "MUST", "thing.robot", "comply with all ROBOT rules", item="A", demand=["JUDGED"], when=["MATCH_START"],
  consequence=("STATED", _h309_cost), rows=["cost.h309"])
S("st.h309-c-1", "H309", _h309_lead + " ... " + rx("H309", "C. confined to its STARTING CONFIGURATION (reference R102 and R104),"),
  "MUST", "thing.robot", "be confined to its STARTING CONFIGURATION", item="C", demand=["JUDGED"], when=["MATCH_START"],
  consequence=("STATED", _h309_cost), rows=["cost.h309"],
  object=sorted(r.id for r in ROBOT_RULE_ROWS if any(s.key in ("R102", "R104") for s in r.sources)))

# ==== END ====
if __name__ == "__main__":
    from statement_kit import citing
    _here = ROOT / "season" / "season.py"
    for _k, _src in (("9.6", S9_6), ("9.8", S9_8)):
        S(f"st.{_k}-always", _k, _src.quote, "IS", "", "apply at all times while at the event",
          rows=["Stage.ALWAYS", *citing(_here, _k)])
    S("st.5-2", "5", _S5_NOMINAL, "IS", "", "are nominal",
      rows=["Exactness.NOMINAL", *[r for r in citing(_here, "5") if r.startswith("dim.")]])
    write(ROOT / "season" / "statements.jsonl", STATEMENTS)
