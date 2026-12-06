"""2026 FIRST Robotics Competition, REBUILT presented by Haas: the season described from manual/manual.md.

Written pass by pass as skills/season-rules-breakdown/SKILL.md teaches. Every quote comes from the package's
own readers (quotes.json from `python -m game_model quotes`, `game_model.manualtext.find_table`, `blocks`).
Reading log: `# READING:` comments at the rows.
"""

import json
import re
from datetime import date
from fractions import Fraction
from pathlib import Path

from game_model import *
from game_model.manualtext import blocks, find_table, read_manual

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MD = read_manual(ROOT / "manual" / "manual.md")
QUOTES = json.loads((HERE / "quotes.json").read_text(encoding="utf-8"))
BLOCKS = blocks(MD)

# READING (amended): the converted manual shows no version mark (it drops the running headers, which print one) and
# the PDF prints no issue date (it was "presented at the 2026 FIRST Robotics Competition Kickoff on Saturday,
# January 10, 2026", which is not an issue date).
# READING (amended): issued Blank.NOT_STATED. The PDF at `location` was downloaded on 2026-12-01 and its SHA-256
# matches `sha256` below. It prints no issue date: not on its cover, in its running headers or footers, nor in
# a revision table (it has none). The only dates it prints are the Kickoff (p. 5) and the Q&A opening (p. 11),
# which are not issue dates; the PDF's own metadata is not printed on it (`explain Document.issued`: never guess
# it from another date). The sha256 identifies the edition. version: as printed on its cover and in every running header
# (the converted manual drops running headers). location: the official address FIRST publishes the manual at;
# FIRST replaces the file there with later editions, so it may later serve another edition than the hashed copy.
MANUAL = Document(id="doc.manual", label="2026 FIRST Robotics Competition Game Manual (REBUILT)", kind=DocKind.MANUAL,
                  version="Version: TU22",
                  issued=Blank.NOT_STATED,
                  location="https://firstfrc.blob.core.windows.net/frc2026/Manual/2026GameManual.pdf",
                  sha256="5c67300fc412a1eed8ca9dc37fb6644aee05795a2befed1f69736643cbf95139")
# READING (amended, field geometry): FIRST's Field Dimension Drawings, the package section 5.1 calls "the official
# drawings" and section 5.11 sends readers to "for further marker locating information". The PDF at `location` was
# downloaded on 2026-12-02 and hashed (`sha256`). version: the drawing number and revision in its title block
# (FE-2026, REV. B); issued: revision B's date in the revision table on sheet 1 ("Added open gates and reference
# dimensions", 2026-02-26). Its sheets are Sources (FIGURE) cited by the rows whose numbers they state; the field
# geometry (seasons/2026/field) cites them for every drawn place it holds.
DRAWINGS = Document(id="doc.field-drawings", label="2026 Field Dimension Drawings (FE-2026 REBUILT PLAYING FIELD)",
                    kind=DocKind.DRAWING, version="FE-2026 rev B", issued=date(2026, 2, 26),
                    location="https://firstfrc.blob.core.windows.net/frc2026/FieldAssets/2026-field-dimension-dwgs.pdf",
                    sha256="3e2c1a0c35424a66821186584dda4f6709221ac8eb88036e09091452b8235f82")
FIELD_STEP = Document(id="doc.field-cad", label="FE-2026 REBUILT Playing Field STEP", kind=DocKind.DRAWING,
                      version="Onshape AP242 STEP export", issued=Blank.NOT_STATED,
                      location="https://firstfrc.blob.core.windows.net/frc2026/FieldAssets/FE-2026-rev-rebuilt-playing-field.step",
                      sha256="2ad90e42f2c2db0fab5b22bb65aa0851089e414d568d4ebd127624fa230c7671")
COUNTER_CAD = Source(id="src.field-cad-hub-counter", label="Counter sensor and reflector parts",
                     key="GE-26400 Fuel Counter", kind=SourceKind.FIGURE, document=FIELD_STEP,
                     page=Blank.NOT_APPLICABLE, quote="Counting Sensor; Sensor Reflector", coverage=Coverage.COVERED)
# READING (amended): terms. A Thing, Zone or Piece carries the glossary term as printed (UPRIGHTS, BUMPER) when the row
# is what the term names; a part or a space the manual names in ordinary words ("HUB top opening", "space above the
# LOW RUNG") is NOT_STATED. The FIELD ("a carpeted area") and the ROBOT STARTING LINE (a line the BUMPERS must
# overlap) name the place as well as the thing: their Zones carry the term too. An award carries its row's own cell
# of Table 6-4.
# READING (amended, C1): an achievement an award pays carries the term the manual defines for it; failing that, when
# it is the only one its row's awards pay, that row's cell; otherwise none (the owner's ruling of 2026-12-02).

# ======================================================================================================
# PASS 3. Sources and scope
# ======================================================================================================

# Numbered rules out of scope, each with its reason (the brief: event and tournament rules are out, except cards
# that add up within one match).
OUT = {
    # READING: Q101 who may address the Head REFEREE: conduct with officials at the event.
    "Q101": "who may address the Head REFEREE",
    # READING: Q102 civility toward the Head REFEREE: conduct at the event.
    "Q102": "conduct toward the Head REFEREE",
    # READING: G102 entering and leaving the FIELD through gates when the lights are green: the event's.
    "G102": "entering and leaving the FIELD between matches",
    # READING: G201 civility: conduct at the event.
    "G201": "civility",
    # READING: G203 asking another alliance to play beneath its ability: conduct (asking others to lose).
    "G203": "asking others to lose",
    # READING: G204 agreeing to play beneath its ability at another team's request: conduct.
    "G204": "agreeing to lose",
    # READING: G205 losing on purpose to move rankings: conduct and tournament ranking.
    "G205": "throwing a match",
    # READING: G207 team members granted access by badge (TECHNICIAN button, media badges): who may be where.
    "G207": "badged access",
    # READING: G208 showing up to qualification matches: participation, eligibility.
    "G208": "participation",
    # READING: G212 encouraging a team to be BYPASSED: conduct, eligibility.
    "G212": "conduct, eligibility",
    # READING: G301 delays to the start of a match; its costs land on the upcoming match (queueing).
    "G301": "delays; cost on an upcoming match",
    # READING: G501 delays after the match to the next match or break content: the event's.
    "G501": "delays after the match",
    # READING: R603 the connector on a battery charger: equipment used for charging in the pits, not the robot.
    "R603": "battery chargers",
    # READING: R604 the charge rate of a charger: what teams do with chargers at the event.
    "R604": "charging",
    # READING: I102 passing inspection before playing: inspection procedure and eligibility.
    "I102": "inspection before playing",
    # READING: I104 re-inspection after changes: how inspection is run.
    "I104": "re-inspection",
    # READING: I105 exploiting re-inspection: how inspection is run.
    "I105": "re-inspection",
    # READING: I106 presenting the robot powered off for inspection: how the robot is presented.
    "I106": "presenting the robot",
    # READING: I107 a STUDENT accompanies the robot to inspection: who attends.
    "I107": "who attends inspection",
}
# READING: every T, C and E rule (sections 10, 13 and 14: tournaments, the championship, event rules) is out of
# scope by the brief: replays, measurement time, alliance selection, backup teams, pits, load-in, carts, stands.
for _k in QUOTES:
    if _k[0] in "TCE":
        OUT[_k] = "tournament or event rule"


def _rule(key: str) -> Source:
    q = QUOTES[key]
    return Source(id=f"src.{key.lower()}", label=f"rule {key}", key=key, kind=SourceKind.NUMBERED_RULE,
                  document=MANUAL, page=q["page"], quote=q["text"],
                  coverage=Coverage.OUT_EVENT if key in OUT else Coverage.COVERED)


SRC = {k: _rule(k) for k in QUOTES}


def _section_words(key: str) -> tuple[int, str]:
    """The page and the words printed directly under a section heading (up to the next heading), paragraph by
    paragraph, cut with '...'; figures, image descriptions and tables are left out (tables are Sources of their own)."""
    out, page, inside = [], None, False
    for pg, raw, words in BLOCKS:
        if raw.startswith("#"):
            if inside:
                break
            inside = re.match(rf"^#+\s+{re.escape(key)}\s", raw + " ") is not None
            if inside:
                page = pg
            continue
        if inside and re.match(r"^\*\*[A-Z]\d{3}", raw):
            break  # a numbered rule: it has its own Source
        if not inside or raw.startswith(("![", "<table")) or "Image description" in raw or raw.startswith("Figure "):
            continue
        if raw.startswith("Table ") and len(words) < 120:
            continue
        out.append(words)
    return page, " ... ".join(out)


def section(key: str, label: str) -> Source:
    page, words = _section_words(key)
    return Source(id=f"src.{key}", label=label, key=key, kind=SourceKind.SECTION, document=MANUAL, page=page,
                  quote=words, coverage=Coverage.COVERED)


def table_source(name: str) -> Source:
    t = find_table(MD, name)
    key = t["caption"].split(":")[0].split(" ", 2)
    key = f"{key[0]} {key[1]}"
    return Source(id=f"src.{key.lower().replace(' ', '-')}", label=t["caption"][:100], key=key, kind=SourceKind.TABLE,
                  document=MANUAL, page=t["page"], quote=" ".join(r["quote"] for r in t["rows"]),
                  coverage=Coverage.COVERED)


GLOSSARY = {r["values"][0]: r for r in find_table(MD, "15 Glossary")["rows"][1:]}


def glossary(term: str) -> Source:
    r = GLOSSARY[term]
    return Source(id=f"src.glossary-{term.lower().replace(' ', '-')}", label=f"glossary: {term}",
                  key=f"Glossary {term}", kind=SourceKind.GLOSSARY, document=MANUAL, page=r["page"], quote=r["quote"],
                  coverage=Coverage.COVERED)


SEC = {k: section(k, f"section {k} {lab}") for k, lab in (
    ("5", "ARENA"), ("5.1", "Dimensions and Accuracy"), ("5.2", "FIELD"), ("5.3", "Areas, Zones, & Markings"),
    ("5.4", "HUB"), ("5.5", "BUMP"), ("5.6", "TRENCH"), ("5.7", "DEPOT"), ("5.8", "TOWER"),
    ("5.9", "ALLIANCE WALL"), ("5.9.1", "DRIVER STATIONS"), ("5.9.2", "OUTPOST"), ("5.10", "SCORING ELEMENTS"),
    ("5.10.1", "FUEL"), ("5.11", "AprilTags"), ("6", "Game Details"), ("6.1", "MATCH Overview"),
    ("6.2", "DRIVE TEAM"), ("6.3.4", "SCORING ELEMENTS"), ("6.3.4.1", "NEUTRAL ZONE FUEL ARRANGEMENT"),
    ("6.4", "MATCH Periods"), ("6.4.1", "HUB Status"), ("6.5", "Scoring"),
    ("6.5.1", "SCORING ELEMENT Scoring Criteria"), ("6.5.2", "ROBOT Scoring Criteria"), ("6.5.3", "Point Values"),
    ("6.6", "Violations"), ("6.6.1", "YELLOW and RED CARDS"), ("6.6.3", "YELLOW and RED CARDS during Playoff MATCHES"),
    ("6.6.4", "Violation Details"), ("6.8", "Other Logistics"), ("7.4.1", "AUTO"), ("7.4.4", "Opponent Interaction"),
    ("8", "ROBOT Construction Rules"), ("8.4", "BUMPER Rules"), ("8.6", "Power Distribution"),
    ("8.8", "Pneumatic System"))}



def drawing_sheet(key: str, page: int, label: str, quote: str) -> Source:
    """A sheet of the Field Dimension Drawings. Its quote holds only the numbers and labels the rows use (the sheets
    are marked not to be reproduced): a number in parentheses is a reference dimension, with no tolerance; a
    controlled one carries its tolerance."""
    return Source(id=f"src.{key.lower().replace(' ', '-')}", label=label, key=key, kind=SourceKind.FIGURE,
                  document=DRAWINGS, page=page, quote=quote, coverage=Coverage.COVERED)


DWG = {
    "3": drawing_sheet("FE-2026 sheet 3", 3, "FE-2026 sheet 3: reference dimensions, welded perimeter (plan)",
                       "(325.61) (158.84) (143.50) (120.00) (121.30) (167.00) (156.61) (2.00) (47.00) (44.40) (42.00) "
                       "(26.22) (49.84) (90.95) (35.95)"),
    "4": drawing_sheet("FE-2026 sheet 4", 4, "FE-2026 sheet 4: reference dimensions, welded perimeter (section A-A)",
                       "(41.73) INSIDE (72.00) (120.36) (73.00) (47.00) (12.00) (22.25)"),
    "7": drawing_sheet("FE-2026 sheet 7", 7, "FE-2026 sheet 7: controlled dimensions, welded perimeter (plan)",
                       "2x 27.00 +2.00 -2.00; 2x 24.00 +4.00 -4.00"),
    "8": drawing_sheet("FE-2026 sheet 8", 8, "FE-2026 sheet 8: controlled dimensions, welded perimeter (section C-C)",
                       "HINGED TRENCHES TO BE MEASURED IN THE CLOSED AND LOCKED STATE; 2x 22.25 +.25 -.25; 4x 73.00 "
                       "+1.00 -1.00; 4x 50.34 +2.00 -2.00"),
    "11": drawing_sheet("FE-2026 sheet 11", 11, "FE-2026 sheet 11: AprilTag coordinates",
                        "Welded Perimeter: ID, X, Y, Z, Z-Rotation (origin: the blue diamond plate and the scoring "
                        "table guardrail, at the carpet; +X toward red, +Y away from the scoring table; 0 deg faces "
                        "red); the 32 rows as in TAG_TABLE"),
    "GE-26000": drawing_sheet("GE-26000 sheet 1", 17, "GE-26000 OUTPOST, sheet 1 of 2 (PDF page 17)",
                              "GE-26006 Outpost Chute Door; 8492A078"),
    "GE-26000-2": drawing_sheet("GE-26000 sheet 2", 18, "GE-26000 OUTPOST, sheet 2 of 2 (PDF page 18)",
                                "28.13±.25"),
    "GE-26300-4": drawing_sheet("GE-26300 sheet 4", 25, "GE-26300 HUB, sheet 4 of 4 (PDF page 25)", "72.000±.500"),
    "GE-26500-2": drawing_sheet("GE-26500 sheet 2", 28, "GE-26500 TOWER, sheet 2 of 2 (PDF page 28)",
                                "27.000 +.250 -.250; 45.000 +.250 -.250; 63.000 +.250 -.250"),
}

TAB = {n: table_source(n) for n in ("Table 6-1", "Table 6-2", "Table 6-3", "Table 6-4", "Table 6-5", "Table 6-6",
                                    "Table 6-8", "Table 8-1", "Table 8-2", "Table 8-3", "Table 8-4", "Table 8-5")}
class _Glossary(dict):
    """Glossary Sources, each made the first time a row cites it."""

    def __missing__(self, term):
        self[term] = glossary(term)
        return self[term]


GLO = _Glossary()

# ======================================================================================================
# PASS 4. Clock and penalties
# ======================================================================================================

# READING: a MATCH is "the 2-minute and 40-second MATCH" (6.1): AUTO 20 s and TELEOP 2:20, with "a 3-second delay
# between AUTO and TELEOP for scoring purposes" (6.4). The match clock counts that pause: AUTO 0-20, the delay
# 20-23 (no control), TELEOP 23-163. The timer values of Table 6-2 count down within each period.
# READING: teams_per_alliance is 4 ("an ALLIANCE is a cooperative of up to 4 FIRST Robotics Competition teams");
# 3 robots per alliance play ("LINEUP: the 3 teams participating in the MATCH", 3 DRIVER STATIONS per ALLIANCE WALL).
# READING (amended): evidence_cutoff Blank.NOT_STATED: the one document these rows were read from prints no
# issue date (the Document row says where it was looked for); its sha256 identifies the edition read.
# READING (amended): Game.year 2026: the year the manual's title names ("2026 FIRST® Robotics Competition" /
# "Game Manual", l.3) and l.238: "This year’s game, and this manual, were presented at the 2026
# FIRST Robotics Competition Kickoff". Like the Document's version it is the document's own title, not a rule.
GAME = Game(id="game", label="REBUILT MATCH", sources=(SEC["6"], SEC["6.1"], SEC["6.4"], SEC["6.8"], GLO["LINEUP"]),
            alliances=Count(2), robots_per_alliance=Count(3), teams_per_alliance=Count(4), match_end=Instant(163),
            momentary_under=Duration(3), continuous_over=Duration(10), evidence_cutoff=Blank.NOT_STATED,
            year=2026, name="REBUILT")
# READING (amended, E1): Game.name REBUILT: section 6 (p. 39, l.1124) names the game as "In REBUILT, 2 ALLIANCES ..."; the
# same name, with a trademark or service mark and its presenting sponsor, is in section 4. Cited by section 6.
P_AUTO = Period(id="period.auto", label="AUTO", sources=(SEC["6.4"], TAB["Table 6-2"]), kind=PeriodKind.PHASE,
                start=Instant(0), end=Instant(20), control=Control.AUTONOMOUS)
P_DELAY = Period(id="period.auto-teleop-delay", label="3-second delay between AUTO and TELEOP", sources=(SEC["6.4"],),
                 kind=PeriodKind.PHASE, start=Instant(20), end=Instant(23), control=Control.NO_CONTROL)
P_TELEOP = Period(id="period.teleop", label="TELEOP", sources=(SEC["6.4"], TAB["Table 6-2"]), kind=PeriodKind.PHASE,
                  start=Instant(23), end=Instant(163), control=Control.DRIVER_OPERATED)


def _window(ident: str, label: str, start: int, end: int, *sources) -> Period:
    return Period(id=ident, label=label, sources=(TAB["Table 6-2"], *sources), kind=PeriodKind.WINDOW,
                  start=Instant(start), end=Instant(end), control=Blank.NOT_APPLICABLE)


W_TRANSITION = _window("period.transition-shift", "TRANSITION SHIFT", 23, 33, SEC["6.4"])
W_SHIFT1 = _window("period.shift-1", "SHIFT 1", 33, 58, SEC["6.4"])
W_SHIFT2 = _window("period.shift-2", "SHIFT 2", 58, 83, SEC["6.4"])
W_SHIFT3 = _window("period.shift-3", "SHIFT 3", 83, 108, SEC["6.4"])
W_SHIFT4 = _window("period.shift-4", "SHIFT 4", 108, 133, SEC["6.4"])
# READING: G420's "last 30 seconds of the MATCH" is END GAME (Table 6-2: 30 Seconds, 0:30 - 0:00 of TELEOP).
W_ENDGAME = _window("period.end-game", "END GAME", 133, 163, SEC["6.4"], SRC["G420"])
WHOLE = (P_AUTO, P_DELAY, P_TELEOP)
PLAY = (P_AUTO, P_TELEOP)

# Kinds of event (Table 6-5 columns; 6.3.4; robot rules for events held in China).
# READING (amended, B1): each kind of event by its level (EventKind.level), from Table 6-5's columns "BONUS RP Type |
# Regional/ District Events | District Championships | FIRST Championship" (l.1420, p. 48): REGIONAL_OR_DISTRICT_EVENT,
# DISTRICT_CHAMPIONSHIP, FIRST_CHAMPIONSHIP. The kinds by where they are held (R702) have no level: NOT_APPLICABLE.
# (No kind has a term: the names are mixed case, l.4512, l.4799.)
EV_REG = EventKind(id="event.regional-district", label="Regional/ District Events", sources=(TAB["Table 6-5"],),
                   level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
EV_DCMP = EventKind(id="event.district-championship", label="District Championships",
                    sources=(TAB["Table 6-5"], SEC["6.3.4"]), level=EventLevel.DISTRICT_CHAMPIONSHIP)
EV_CMP = EventKind(id="event.first-championship", label="FIRST Championship", sources=(TAB["Table 6-5"], SEC["6.3.4"]),
                   level=EventLevel.FIRST_CHAMPIONSHIP)
EV_CHINA = EventKind(id="event.china", label="events held in China", sources=(SRC["R702"], SRC["R616"], SRC["R703"]),
                     level=Blank.NOT_APPLICABLE)
# READING: R702 names a radio for every event except those held in China; the general rule has no kind of its own,
# so the rest is event.other ("events not held in China"). A match log names one kind of each pair it belongs to.
EV_OTHER = EventKind(id="event.other", label="events not held in China", sources=(SRC["R702"],), level=Blank.NOT_APPLICABLE)

# Penalties (Table 6-6, glossary).
# READING (amended): term: each penalty's name as its penalty table and glossary print it (FOUL, YELLOW CARD,
# ...); a cost the manual gives only in ordinary words (a MATCH held, not allowed to participate, a verbal
# warning where no capitalised term is printed) is NOT_STATED. The answers name a rule's penalties by it.
PEN_MINOR = Penalty(id="pen.minor-foul", label="MINOR FOUL", term="MINOR FOUL", sources=(TAB["Table 6-6"], GLO["MINOR FOUL"], SEC["6.6"],
                                                             SEC["6.6.4"], TAB["Table 6-8"]),
                    points_to_opponent=Points(5), effect=PenaltyEffect.POINTS_TO_OPPONENT)
PEN_MAJOR = Penalty(id="pen.major-foul", label="MAJOR FOUL", term="MAJOR FOUL", sources=(TAB["Table 6-6"], GLO["MAJOR FOUL"], SEC["6.6"],
                                                             SEC["6.6.4"], TAB["Table 6-8"]),
                    points_to_opponent=Points(15), effect=PenaltyEffect.POINTS_TO_OPPONENT)
PEN_YELLOW = Penalty(id="pen.yellow-card", label="YELLOW CARD", term="YELLOW CARD", sources=(TAB["Table 6-6"], GLO["YELLOW CARD"], SEC["6.6.1"],
                                                                TAB["Table 6-8"]),
                     points_to_opponent=Points(0), effect=PenaltyEffect.WARNING)
PEN_RED = Penalty(id="pen.red-card", label="RED CARD", term="RED CARD", sources=(TAB["Table 6-6"], GLO["RED CARD"], SEC["6.6.1"], SEC["6.6.3"],
                                                       GLO["DISQUALIFIED"], TAB["Table 6-8"]),
                  points_to_opponent=Points(0), effect=PenaltyEffect.DISQUALIFIED)
PEN_DISABLED = Penalty(id="pen.disabled", label="DISABLED", term="DISABLED", sources=(TAB["Table 6-6"], GLO["DISABLED"]),
                       points_to_opponent=Points(0), effect=PenaltyEffect.DISABLED)
PEN_VERBAL = Penalty(id="pen.verbal-warning", label="VERBAL WARNING", term="VERBAL WARNING", sources=(TAB["Table 6-6"], GLO["VERBAL WARNING"]),
                     points_to_opponent=Points(0), effect=PenaltyEffect.WARNING)
# READING: "the MATCH won't start until all requirements are met" (G303), "MATCH will not start until the situation
# is remedied" (G302): the match is held.
PEN_HELD = Penalty(id="pen.match-held", label="MATCH will not start", term=Blank.NOT_STATED, sources=(SRC["G302"], SRC["G303"]),
                   points_to_opponent=Points(0), effect=PenaltyEffect.MATCH_HELD)
# Penalties of one kind adding up within one match (6.6.1, 6.6.3). Cards carried into later matches: out of scope.
ADD_TEAM = AddsUp(id="addsup.second-yellow-in-match", label="second YELLOW CARD in a MATCH becomes a RED CARD",
                  sources=(SEC["6.6.1"],), penalty=PEN_YELLOW, count=Count(2), becomes=PEN_RED, per=Per.EACH_TEAM,
                  levels=(MatchLevel.QUALIFICATION,))
ADD_ALLIANCE = AddsUp(id="addsup.playoff-alliance-two-yellow", label="2 YELLOW CARDS to an ALLIANCE in a Playoff MATCH",
                      sources=(SEC["6.6.3"],), penalty=PEN_YELLOW, count=Count(2), becomes=PEN_RED,
                      per=Per.EACH_ALLIANCE, levels=(MatchLevel.PLAYOFF,))
BOTH_LEVELS = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
QUAL = (MatchLevel.QUALIFICATION,)


def give(penalty: Penalty, times: Times = Times.ONCE, whom: Whom = Whom.VIOLATING_ROBOT) -> Sanction:
    return Sanction(penalty=penalty, times=times, whom=whom)


def tier(*effects, if_any=(), at=(), stated="", combine=Combine.REPLACE, choice=False) -> Tier:
    return Tier(when=tuple(at), applies_if=tuple(if_any), stated=stated, combine=combine, effects=tuple(effects),
                officials_choose=choice)


def own(row) -> Copy: return Copy(of=row, side=Side.OWN)
def opp(row) -> Copy: return Copy(of=row, side=Side.OPPONENT)
def anyc(row) -> Copy: return Copy(of=row, side=Side.ANY)


# ======================================================================================================
# PASS 5. Named things, zones and pieces
# ======================================================================================================
NA = Blank.NOT_APPLICABLE
NS = Blank.NOT_STATED
EA, SH, ET, ER = Belonging.EACH_ALLIANCE, Belonging.SHARED, Belonging.EACH_TEAM, Belonging.EACH_ROBOT
FS, MS, MK, FT, GR = (ThingKind.FIXED_STRUCTURE, ThingKind.MOVING_STRUCTURE, ThingKind.MARKING, ThingKind.FEATURE,
                      ThingKind.GROUPING)
IN = "in"


def thing(ident, label, sources, kind, belongs, copies, part_of=(), members=(), leaves_out=(), **kw) -> Thing:
    return Thing(id=ident, label=label, sources=tuple(sources), kind=kind, belongs=belongs,
                 copies=copies if not isinstance(copies, int) else Count(copies), part_of=tuple(part_of),
                 members=tuple(members), leaves_out=tuple(leaves_out), **kw)


def nominal(q) -> Band:
    """A size the manual states (5.1: "dimensions included in the manual are nominal and no tolerances are implied")."""
    return Band(nominal=q, least=NS, most=NS, exactness=Exactness.NOMINAL)


def approx(q) -> Band:
    return Band(nominal=q, least=NS, most=NS, exactness=Exactness.APPROXIMATE)


def dim(ident, label, sources, of, measure, value, reference=NA) -> Dimension:
    nominal_field = value.exactness is Exactness.NOMINAL and SEC["5.1"] not in sources
    return Dimension(id=ident, label=label, sources=tuple(sources) + ((SEC["5.1"],) if nominal_field else ()), of=of,
                     measure=measure, value=value, reference=reference)


L = lambda x: Length(Fraction(str(x)), IN)  # noqa: E731  a length printed in inches

# ---- the FIELD (5.2) and what bounds it
# READING: 5.1 says the manual's dimensions are nominal with no tolerances implied: every field size is
# Exactness.NOMINAL; those printed "approximately" are APPROXIMATE.
T_FIELD = thing("thing.field", "FIELD", (SEC["5.2"], GLO["FIELD"]), ThingKind.FIELD, SH, 1, term="FIELD")
D_FIELD_W = dim("dim.field-width", "FIELD width", (SEC["5.2"], GLO["FIELD"]), T_FIELD, Measure.WIDTH, approx(L(317.7)))
D_FIELD_D = dim("dim.field-length", "FIELD length", (SEC["5.2"], GLO["FIELD"]), T_FIELD, Measure.DEPTH, approx(L(651.2)))
T_CARPET = thing("thing.carpet", "FIELD carpet", (SEC["5.2"],), FS, SH, 1, (T_FIELD,), term=Blank.NOT_STATED)
# READING: guardrails "form the long edges of the FIELD" and bound it; the manual does not make them part of the
# FIELD, so part_of is empty (G409: "anything outside the FIELD").
T_GUARDRAIL = thing("thing.guardrail", "guardrail", (SEC["5.2"],), FS, SH, 2, term=Blank.NOT_STATED)
D_GUARDRAIL_H = dim("dim.guardrail-height", "guardrail height", (SEC["5.2"],), T_GUARDRAIL, Measure.HEIGHT, nominal(L(20.0)))
# READING (amended, WP4): "Gates are closed and shielded during the MATCH": a gate closed for the match is fixed.
T_GATE = thing("thing.gate", "gate in the guardrail", (SEC["5.2"],), FS, SH, 4, (T_GUARDRAIL,), term=Blank.NOT_STATED)
D_GATE_W = dim("dim.gate-width", "gate passthrough, when open", (SEC["5.2"],), T_GATE, Measure.WIDTH, nominal(L(38.0)))

# ---- ALLIANCE WALL (5.9): 3 DRIVER STATIONS, an OUTPOST, a TOWER WALL
# READING (amended, C1): part of the FIELD: the glossary's ALLIANCE WALL is "A FIELD structure that separates ROBOTS
# from DRIVE TEAM members in the ALLIANCE AREA" (l.5292, p. 161), and the OUTPOST, an element the FIELD "is populated
# with and surrounded by" (5.1, l.626-640, p. 18-19), is part of it (5.9.2).
T_ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", (SEC["5.9"], GLO["ALLIANCE WALL"]), FS, EA, 1,
                        (T_FIELD,), term="ALLIANCE WALL")
T_WALL_TUBE = thing("thing.alliance-wall-bottom-tube", "bottom square tube of the ALLIANCE WALL", (SEC["5.3"],), FT, EA, 1,
                    (T_ALLIANCE_WALL,), term=Blank.NOT_STATED)
# READING: each team operates from the DRIVER STATION it is assigned ("the team's assigned DRIVER STATION", 6.3.2;
# "the DRIVER STATION to which they are assigned", G421-B): EACH_TEAM, one copy (3 per ALLIANCE WALL).
T_DS = thing("thing.driver-station", "DRIVER STATION", (SEC["5.9.1"], GLO["DRIVER STATION"], SEC["5.9"]), FS, ET, 1,
             (T_ALLIANCE_WALL,), term="DRIVER STATION")
T_DS_BASE = thing("thing.driver-station-base", "DRIVER STATION diamond plate base", (SEC["5.9.1"],), FS, ET, 1, (T_DS,),
                  term=Blank.NOT_STATED)
T_DS_WINDOW = thing("thing.driver-station-window", "DRIVER STATION transparent plastic sheet", (SEC["5.9.1"], SRC["G202"]),
                    FS, ET, 1, (T_DS,), term=Blank.NOT_STATED)
T_DS_SHELF = thing("thing.driver-station-shelf", "DRIVER STATION shelf", (SEC["5.9.1"],), FS, ET, 1, (T_DS,),
                   term=Blank.NOT_STATED)
T_DS_LOOP = thing("thing.driver-station-loop-tape", "hook-and-loop tape strip on the shelf", (SEC["5.9.1"],), FS, ET, 1,
                  (T_DS_SHELF,), term=Blank.NOT_STATED)
T_DS_CLIP = thing("thing.driver-station-shelf-clip", "shelf clip tab", (SEC["5.9.1"],), FS, ET, 2, (T_DS_SHELF,),
                  term=Blank.NOT_STATED)
T_DS_PANEL = thing("thing.driver-station-sponsor-panel", "sponsor panel", (SEC["5.9.1"],), FS, ET, 1, (T_DS,),
                   term=Blank.NOT_STATED)
T_ESTOP = thing("thing.e-stop", "Emergency Stop (E-Stop) button", (SEC["5.9.1"],), FS, ET, 1, (T_DS_SHELF,),
                term=Blank.NOT_STATED)
T_ASTOP = thing("thing.a-stop", "Autonomous Stop (A-Stop) button", (SEC["5.9.1"],), FS, ET, 1, (T_DS_SHELF,),
                term=Blank.NOT_STATED)
T_DS_OUTLET = thing("thing.driver-station-outlet", "120VAC NEMA 5-15R power outlet", (SEC["5.9.1"],), FS, ET, 1, (T_DS_SHELF,),
                    term=Blank.NOT_STATED)
T_DS_ETHERNET = thing("thing.driver-station-ethernet", "Ethernet cable to the FMS", (SEC["5.9.1"],), FS, ET, 1, (T_DS,),
                      term=Blank.NOT_STATED)
DS_DIMS = (
    dim("dim.driver-station-base-height", "diamond plate base", (SEC["5.9.1"],), T_DS_BASE, Measure.HEIGHT, nominal(L(36.8))),
    dim("dim.driver-station-window-height", "transparent plastic sheet", (SEC["5.9.1"],), T_DS_WINDOW, Measure.HEIGHT,
        nominal(L(42))),
    # READING: Figure 5-15 (image) prints 78in for the DRIVER STATION from the floor to the top rail.
    dim("dim.driver-station-height", "DRIVER STATION total height (Figure 5-15)", (SEC["5.9.1"],), T_DS, Measure.HEIGHT,
        nominal(L(78))),
    dim("dim.driver-station-shelf-width", "shelf", (SEC["5.9.1"],), T_DS_SHELF, Measure.WIDTH, nominal(L(69))),
    dim("dim.driver-station-shelf-depth", "shelf", (SEC["5.9.1"],), T_DS_SHELF, Measure.DEPTH, nominal(L(12.25))),
    dim("dim.driver-station-loop-length", "hook-and-loop strip", (SEC["5.9.1"],), T_DS_LOOP, Measure.LENGTH,
        nominal(L(54.0))),
    dim("dim.driver-station-loop-width", "hook-and-loop strip (nominal)", (SEC["5.9.1"],), T_DS_LOOP, Measure.WIDTH,
        nominal(L(2.0))),
    dim("dim.driver-station-clip-width", "shelf clip tab", (SEC["5.9.1"],), T_DS_CLIP, Measure.WIDTH, nominal(L(1.0))),
    dim("dim.driver-station-clip-depth", "shelf clip tab", (SEC["5.9.1"],), T_DS_CLIP, Measure.DEPTH, nominal(L(2.0))),
    dim("dim.driver-station-panel-height", "sponsor panel", (SEC["5.9.1"],), T_DS_PANEL, Measure.HEIGHT, nominal(L(6.0))),
    dim("dim.driver-station-panel-top", "top of the sponsor panel", (SEC["5.9.1"],), T_DS_PANEL, Measure.TOP_ABOVE,
        nominal(L(42.9)), Datum.FIELD_CARPET),
    dim("dim.driver-station-outlet-breaker", "outlet's own circuit breaker", (SEC["5.9.1"],), T_DS_OUTLET, Measure.CURRENT,
        nominal(Current(2))),
)
# READING: Figure 5-15 also prints "17.6in" along the shelf and "2in"/"1in" on the top rail; the image does not
# show what the 17.6in or the 1in measure, so they are not entered (the text's clip tab is 1.0in by 2.0in).

# ---- OUTPOST (5.9.2), part of the ALLIANCE WALL
T_OUTPOST = thing("thing.outpost", "OUTPOST", (SEC["5.9.2"], GLO["OUTPOST"], SEC["5.9"]), FS, EA, 1, (T_ALLIANCE_WALL,),
                  term="OUTPOST")
T_OUTPOST_FACE = thing("thing.outpost-field-wall", "FIELD-facing wall of the OUTPOST", (SEC["5.9.2"],), FT, EA, 1, (T_OUTPOST,),
                       term=Blank.NOT_STATED)
T_CHUTE = thing("thing.chute", "CHUTE", (SEC["5.9.2"], GLO["CHUTE"]), FS, EA, 1, (T_OUTPOST,), term="CHUTE")
# READING (amended, WP4): "Each OUTPOST has a ... opening": the openings are FEATUREs of the OUTPOST (an opening the
# manual measures across has no mass); the CHUTE only leads to the upper one.
T_CHUTE_OPENING = thing("thing.chute-opening", "OUTPOST upper opening", (SEC["5.9.2"],), FT, EA, 1, (T_OUTPOST,),
                        term=Blank.NOT_STATED)
T_CHUTE_DOOR = thing("thing.chute-door", "CHUTE DOOR", (SEC["5.9.2"], GLO["CHUTE DOOR"], DWG["GE-26000"]), MS, EA, 1, (T_CHUTE,),
                     term="CHUTE DOOR")
T_OUTPOST_LOW = thing("thing.outpost-bottom-opening", "opening at the base of the OUTPOST", (SEC["5.9.2"],), FT, EA, 1,
                      (T_OUTPOST,), term=Blank.NOT_STATED)
# READING (amended, WP4): "The opening is divided in the center by a vertical ... pipe": a structure of the OUTPOST
# (the opening is a FEATURE, with no mass to be part of).
T_OUTPOST_PIPE = thing("thing.outpost-bottom-opening-divider", "vertical pipe dividing the base opening", (SEC["5.9.2"],),
                       FS, EA, 1, (T_OUTPOST,), term=Blank.NOT_STATED)
T_CORRAL = thing("thing.corral", "CORRAL", (SEC["5.9.2"], GLO["CORRAL"]), FS, EA, 1, (T_OUTPOST,), term="CORRAL")
T_CHUTE_TAPE = thing("thing.chute-tape-line", "CHUTE ALLIANCE-colored tape line", (SEC["5.9.2"],), MK, EA, 1, (T_CHUTE,),
                     term=Blank.NOT_STATED)
T_CORRAL_TAPE = thing("thing.corral-tape-line", "CORRAL ALLIANCE-colored tape line", (SEC["5.9.2"],), MK, EA, 1, (T_CORRAL,),
                      term=Blank.NOT_STATED)
T_CHUTE_TAPE_EDGE = thing("thing.chute-tape-near-edge", "near edge of the CHUTE tape line", (SEC["5.9.2"],), FT, EA, 1,
                          (T_CHUTE_TAPE,), term=Blank.NOT_STATED)
T_CORRAL_TAPE_EDGE = thing("thing.corral-tape-near-edge", "near edge of the CORRAL tape", (SEC["5.9.2"],), FT, EA, 1,
                           (T_CORRAL_TAPE,), term=Blank.NOT_STATED)
OUTPOST_DIMS = (
    dim("dim.chute-opening-width", "OUTPOST opening to the FIELD", (SEC["5.9.2"],), T_CHUTE_OPENING, Measure.WIDTH,
        nominal(L(31.8))),
    dim("dim.chute-opening-height", "OUTPOST opening to the FIELD", (SEC["5.9.2"],), T_CHUTE_OPENING, Measure.HEIGHT,
        nominal(L(7.0))),
    dim("dim.chute-opening-bottom", "bottom of the opening off the floor", (SEC["5.9.2"], DWG["GE-26000-2"]),
        T_CHUTE_OPENING,
        Measure.BOTTOM_ABOVE, nominal(L(28.1)), Datum.FIELD_CARPET),
    dim("dim.chute-slope", "CHUTE slope", (SEC["5.9.2"], GLO["CHUTE"]), T_CHUTE, Measure.ANGLE, nominal(Angle(15))),
    dim("dim.chute-holds", "CHUTE holds approximately 25 FUEL", (SEC["5.9.2"],), T_CHUTE, Measure.HOLDS, approx(Count(25))),
    # READING (amended, WP4): "can be rotated approximately 90 degrees" is how far the door turns, not its angle from
    # level (Measure.ANGLE); the model has no measure for a part's angular travel (finding on st.5.9.2-4).
    dim("dim.outpost-bottom-opening-width", "base opening", (SEC["5.9.2"],), T_OUTPOST_LOW, Measure.WIDTH, nominal(L(32.0))),
    dim("dim.outpost-bottom-opening-height", "base opening", (SEC["5.9.2"],), T_OUTPOST_LOW, Measure.HEIGHT, nominal(L(7.0))),
    dim("dim.outpost-bottom-opening-bottom", "bottom of the base opening off the ground", (SEC["5.9.2"],), T_OUTPOST_LOW,
        Measure.BOTTOM_ABOVE, nominal(L(1.88)), Datum.FIELD_CARPET),
    # READING: "1-1/4in Sch 40 (1.66in (4.216cm) OD) pipe": the pipe's outside diameter is 1.66in; 1-1/4in is its
    # nominal pipe size, a name, not a measure.
    dim("dim.outpost-divider-diameter", "1-1/4in Sch 40 pipe, outside diameter", (SEC["5.9.2"],), T_OUTPOST_PIPE,
        Measure.DIAMETER, nominal(L(1.66))),
    dim("dim.corral-panel-height", "CORRAL panels", (SEC["5.9.2"], GLO["CORRAL"]), T_CORRAL, Measure.HEIGHT, nominal(L(8.13))),
    dim("dim.corral-width", "CORRAL area", (SEC["5.9.2"], GLO["CORRAL"]), T_CORRAL, Measure.WIDTH, nominal(L(35.8))),
    dim("dim.corral-depth", "CORRAL area", (SEC["5.9.2"], GLO["CORRAL"]), T_CORRAL, Measure.DEPTH, nominal(L(37.6))),
    dim("dim.corral-tape-distance", "CORRAL tape near edge from the OUTPOST's FIELD-facing wall", (SEC["5.9.2"],),
        T_CORRAL_TAPE_EDGE, Measure.HORIZONTAL_DISTANCE, nominal(L(12.7)), own(T_OUTPOST_FACE)),
    dim("dim.chute-tape-distance", "CHUTE tape near edge from the OUTPOST's FIELD-facing wall", (SEC["5.9.2"],),
        T_CHUTE_TAPE_EDGE, Measure.HORIZONTAL_DISTANCE, nominal(L(12.9)), own(T_OUTPOST_FACE)),
)

# ---- HUB (5.4)
T_HUB = thing("thing.hub", "HUB", (SEC["5.4"], GLO["HUB"]), FS, EA, 1, (T_FIELD,), term="HUB")
# READING (amended, WP4): the HUB's top opening is a FEATURE of the HUB (an opening measured across); its front edge is
# where the opening meets the HUB, so it is part of both.
T_HUB_OPENING = thing("thing.hub-opening", "HUB top opening", (SEC["5.4"], SEC["6.5.1"]), FT, EA, 1, (T_HUB,),
                      term=Blank.NOT_STATED)
T_HUB_OPENING_FRONT = thing("thing.hub-opening-front-edge", "front edge of the HUB opening", (SEC["5.4"],), FT, EA, 1,
                            (T_HUB_OPENING, T_HUB), term=Blank.NOT_STATED)
T_HUB_SENSORS = thing("thing.hub-sensor-array", "HUB sensor array", (SEC["6.5.1"],), FS, EA, 1, (T_HUB,),
                      term=Blank.NOT_STATED)
# Nominal optical references are HUB features with channel numbers. Report a genuine count on the array's copy 1,
# with the observed channel kept in the physical trace. A pose or reflector point is not a scoring detector.
T_COUNTER_EMITTER = thing("thing.hub-counter-emitter-face", "counter emitter lens face", (COUNTER_CAD,),
                          FT, EA, 4, (T_HUB,), term=Blank.NOT_STATED)
T_COUNTER_REFLECTOR = thing("thing.hub-counter-reflector-strike", "counter reflector axis intersection",
                            (COUNTER_CAD,), FT, EA, 4, (T_HUB,), term=Blank.NOT_STATED)
T_HUB_EXIT = thing("thing.hub-exit", "HUB exit", (SEC["5.4"],), FS, EA, 4, (T_HUB,), term=Blank.NOT_STATED)
T_HUB_NET = thing("thing.hub-net", "HUB net structure", (SEC["5.4"], DWG["4"]), FS, EA, 1, (T_HUB,),
                  term=Blank.NOT_STATED)
# READING (amended, field geometry): FE-2026 sheet 4 (section A-A) draws the net's frame rising to "(120.36)" in off
# the carpet, a reference dimension (no tolerance), so NOMINAL; the manual states no size of the net or the sensor
# array. It is what tells the net from the sensor array, which the manual names alike (unnamed parts of the HUB).
D_HUB_NET_TOP = Dimension(id="dim.hub-net-top", label="top of the HUB net structure off the carpet",
                          sources=(DWG["4"],), of=T_HUB_NET, measure=Measure.TOP_ABOVE, value=nominal(L("120.36")),
                          reference=Datum.FIELD_CARPET)
HUB_DIMS = (
    dim("dim.hub-width", "HUB", (SEC["5.4"], GLO["HUB"], DWG["3"]), T_HUB, Measure.WIDTH, nominal(L(47))),
    dim("dim.hub-depth", "HUB", (SEC["5.4"], GLO["HUB"]), T_HUB, Measure.DEPTH, nominal(L(47))),
    dim("dim.hub-to-alliance-wall", "HUB from its ALLIANCE WALL", (SEC["5.4"],), T_HUB, Measure.HORIZONTAL_DISTANCE,
        nominal(L(158.6)), own(T_ALLIANCE_WALL)),
    dim("dim.hub-opening-width", "hexagonal opening", (SEC["5.4"],), T_HUB_OPENING, Measure.WIDTH, nominal(L(41.7))),
    dim("dim.hub-opening-front-height", "front edge of the opening off the carpet",
        (SEC["5.4"], DWG["4"], DWG["GE-26300-4"]), T_HUB_OPENING_FRONT, Measure.TOP_ABOVE, nominal(L(72)), Datum.FIELD_CARPET),
)

# ---- BUMP (5.5), TRENCH (5.6), DEPOT (5.7)
# READING: 4 BUMPS and 4 TRENCHES, ALLIANCE colored, 2 on either side of each alliance's HUB: each alliance's, 2 copies.
T_BUMP = thing("thing.bump", "BUMP", (SEC["5.5"], GLO["BUMP"], SEC["5.2"]), FS, EA, 2, (T_FIELD,), term="BUMP")
T_BUMP_RAMP = thing("thing.bump-ramp", "BUMP ramp", (SEC["5.5"],), FS, EA, 4, (T_BUMP,), term=Blank.NOT_STATED)
T_TRENCH = thing("thing.trench", "TRENCH", (SEC["5.6"], GLO["TRENCH"], SEC["5.2"]), FS, EA, 2, (T_FIELD,),
                 term="TRENCH")
T_TRENCH_ARM = thing("thing.trench-arm", "TRENCH arm", (SEC["5.6"],), FS, EA, 2, (T_TRENCH,), term=Blank.NOT_STATED)
Z_UNDER_TRENCH = Zone(id="zone.under-trench-arm", label="space underneath a TRENCH arm", sources=(SEC["5.6"], DWG["8"]),
                      form=ZoneForm.VOLUME, belongs=EA, copies=Count(2), top=L(22.25), tape=NA, part_of=(T_FIELD,),
                         term=Blank.NOT_STATED)
T_DEPOT = thing("thing.depot", "DEPOT", (SEC["5.7"], GLO["DEPOT"], SEC["5.2"]), FS, EA, 1, (T_FIELD,), term="DEPOT")
FIELD_DIMS = (
    dim("dim.bump-width", "BUMP", (SEC["5.5"], GLO["BUMP"], DWG["4"], DWG["8"]), T_BUMP, Measure.WIDTH, nominal(L(73.0))),
    dim("dim.bump-depth", "BUMP", (SEC["5.5"], GLO["BUMP"], DWG["3"]), T_BUMP, Measure.DEPTH, nominal(L(44.4))),
    dim("dim.bump-height", "BUMP", (SEC["5.5"], GLO["BUMP"]), T_BUMP, Measure.HEIGHT, nominal(L(6.513))),
    dim("dim.bump-ramp-thickness", "HDPE ramp", (SEC["5.5"],), T_BUMP_RAMP, Measure.THICKNESS, nominal(L(0.5))),
    dim("dim.bump-ramp-angle", "ramp angle", (SEC["5.5"],), T_BUMP_RAMP, Measure.ANGLE, nominal(Angle(15))),
    dim("dim.trench-width", "TRENCH", (SEC["5.6"], GLO["TRENCH"]), T_TRENCH, Measure.WIDTH, nominal(L(65.65))),
    dim("dim.trench-depth", "TRENCH", (SEC["5.6"], GLO["TRENCH"], DWG["3"]), T_TRENCH, Measure.DEPTH, nominal(L(47.0))),
    dim("dim.trench-height", "TRENCH", (SEC["5.6"], GLO["TRENCH"]), T_TRENCH, Measure.HEIGHT, nominal(L(40.25))),
    dim("dim.under-trench-width", "space underneath the TRENCH arm", (SEC["5.6"], DWG["8"]), Z_UNDER_TRENCH, Measure.WIDTH,
        nominal(L(50.34))),
    dim("dim.depot-width", "DEPOT", (SEC["5.7"], GLO["DEPOT"], DWG["3"]), T_DEPOT, Measure.WIDTH, nominal(L(42.0))),
    dim("dim.depot-depth", "DEPOT", (SEC["5.7"], GLO["DEPOT"], DWG["7"]), T_DEPOT, Measure.DEPTH, nominal(L(27.0))),
    dim("dim.depot-height", "DEPOT height with hook fastener", (SEC["5.7"],), T_DEPOT, Measure.HEIGHT, approx(L(1.125))),
)
# READING: the DEPOT barriers are "3.0in wide, 1.0in tall"; with the hook fastener the height is "approximately
# 1.125in". The 1.0in bare height is the barrier's own height.
T_DEPOT_BARRIER = thing("thing.depot-barrier", "DEPOT steel barrier", (SEC["5.7"],), FS, EA, NS, (T_DEPOT,),
                        term=Blank.NOT_STATED)
D_DEPOT_BARRIER = (dim("dim.depot-barrier-width", "DEPOT steel barrier", (SEC["5.7"],), T_DEPOT_BARRIER, Measure.WIDTH,
                       nominal(L(3.0))),
                   dim("dim.depot-barrier-height", "DEPOT steel barrier", (SEC["5.7"],), T_DEPOT_BARRIER, Measure.HEIGHT,
                       nominal(L(1.0))))

# ---- TOWER (5.8)
# READING (amended, C1): the owner's ruling of 2026-12-02. "The FIELD is populated with and surrounded by the following
# elements: 1 OUTPOST per ALLIANCE, 1 HUB per ALLIANCE, 1 TOWER per ALLIANCE, 2 DEPOTS, 4 BUMPS, and 4 TRENCHES." (5.1,
# l.626-640, p. 18-19): every element listed is part of the FIELD, the TOWER too.
T_TOWER = thing("thing.tower", "TOWER", (SEC["5.8"], GLO["TOWER"]), FS, EA, 1, (T_FIELD,), term="TOWER")
T_TOWER_WALL = thing("thing.tower-wall", "TOWER WALL", (SEC["5.8"], GLO["TOWER WALL"], SEC["5.9"]), FS, EA, 1,
                     (T_TOWER, T_ALLIANCE_WALL), term="TOWER WALL")
T_TOWER_BASE = thing("thing.tower-base", "TOWER BASE", (SEC["5.8"], GLO["TOWER BASE"]), FS, EA, 1, (T_TOWER,),
                     term="TOWER BASE")
T_UPRIGHT = thing("thing.upright", "UPRIGHT", (SEC["5.8"], GLO["UPRIGHTS"]), FS, EA, 2, (T_TOWER,), term="UPRIGHTS")
T_RUNG_LOW = thing("thing.rung-low", "LOW RUNG", (SEC["5.8"], GLO["LOW RUNG"]), FS, EA, 1, (T_TOWER,), term="LOW RUNG")
T_RUNG_MID = thing("thing.rung-mid", "MID RUNG", (SEC["5.8"], GLO["MID RUNG"]), FS, EA, 1, (T_TOWER,), term="MID RUNG")
T_RUNG_HIGH = thing("thing.rung-high", "HIGH RUNG", (SEC["5.8"], GLO["HIGH RUNG"]), FS, EA, 1, (T_TOWER,),
                    term="HIGH RUNG")
T_RUNGS = thing("thing.rungs", "RUNGS", (SEC["5.8"], GLO["RUNG"]), GR, EA, 3, members=(T_RUNG_LOW, T_RUNG_MID, T_RUNG_HIGH),
                term="RUNG")
T_TOWER_SUPPORT = thing("thing.tower-support-structure", "TOWER supporting structures", (SEC["5.8"],), FS, EA, NS, (T_TOWER,),
                        term=Blank.NOT_STATED)
RUNG_CENTERS = {}
for _t, _h in ((T_RUNG_LOW, 27.0), (T_RUNG_MID, 45.0), (T_RUNG_HIGH, 63.0)):
    _c = thing(f"{_t.id}-center", f"center of the {_t.label}", (SEC["5.8"],), FT, EA, 1, (_t,), term=NS)
    RUNG_CENTERS[_t.id] = (_c, dim(f"dim.{_t.id[6:]}-center-height", f"center of the {_t.label} from the floor",
                                   (SEC["5.8"], GLO[_t.label], DWG["GE-26500-2"]), _c, Measure.TOP_ABOVE, nominal(L(_h)), Datum.FIELD_CARPET))
# READING (amended, WP4): "The edges of the TOWER BASE are approximately 0.2in ... to 0.3in ... tall": a size of the
# base's edges, not of the whole base.
T_TOWER_BASE_EDGE = thing("thing.tower-base-edge", "edges of the TOWER BASE", (SEC["5.8"],), FT, EA, NS, (T_TOWER_BASE,),
                          term=Blank.NOT_STATED)
TOWER_DIMS = (
    dim("dim.tower-width", "TOWER", (SEC["5.8"], GLO["TOWER"]), T_TOWER, Measure.WIDTH, nominal(L(49.25))),
    dim("dim.tower-depth", "TOWER", (SEC["5.8"], GLO["TOWER"]), T_TOWER, Measure.DEPTH, nominal(L(45.0))),
    dim("dim.tower-height", "TOWER", (SEC["5.8"], GLO["TOWER"]), T_TOWER, Measure.HEIGHT, nominal(L(78.25))),
    dim("dim.tower-base-width", "TOWER BASE", (SEC["5.8"], GLO["TOWER BASE"]), T_TOWER_BASE, Measure.WIDTH, nominal(L(39.0))),
    dim("dim.tower-base-depth", "TOWER BASE", (SEC["5.8"], GLO["TOWER BASE"]), T_TOWER_BASE, Measure.DEPTH,
        nominal(L(45.18))),
    dim("dim.tower-base-edge-height", "TOWER BASE edges", (SEC["5.8"],), T_TOWER_BASE_EDGE, Measure.HEIGHT,
        Band(nominal=NS, least=L(0.2), most=L(0.3), exactness=Exactness.APPROXIMATE)),
    dim("dim.upright-height", "UPRIGHT", (SEC["5.8"], GLO["UPRIGHTS"]), T_UPRIGHT, Measure.HEIGHT, nominal(L(72.1))),
    dim("dim.upright-thickness", "UPRIGHT", (SEC["5.8"], GLO["UPRIGHTS"]), T_UPRIGHT, Measure.THICKNESS, nominal(L(1.5))),
    dim("dim.upright-depth", "UPRIGHT", (SEC["5.8"], GLO["UPRIGHTS"]), T_UPRIGHT, Measure.DEPTH, nominal(L(3.5))),
    # READING: Figure 5-13 draws the 32.25in between the UPRIGHTS' inner faces: a clear distance (GAP).
    dim("dim.upright-gap", "distance between the UPRIGHTS", (SEC["5.8"],), T_UPRIGHT, Measure.GAP, nominal(L(32.25))),
    dim("dim.rung-diameter", "RUNG pipe outside diameter", (SEC["5.8"], GLO["RUNG"]), T_RUNGS, Measure.DIAMETER,
        nominal(L(1.66))),
    dim("dim.rung-extension", "RUNG extends beyond the outer face of the UPRIGHT", (SEC["5.8"], GLO["RUNG"]), T_RUNGS,
        Measure.EXTENSION, nominal(L(5.875)), own(T_UPRIGHT)),
    dim("dim.rung-spacing", "RUNGS center to center", (SEC["5.8"],), T_RUNGS, Measure.SPACING, nominal(L(18.0))),
    dim("dim.tower-support-bottom", "supporting structures, from", (SEC["5.8"],), T_TOWER_SUPPORT, Measure.BOTTOM_ABOVE,
        approx(L(28.40)), Datum.FIELD_CARPET),
    dim("dim.tower-support-top", "supporting structures, to", (SEC["5.8"],), T_TOWER_SUPPORT, Measure.TOP_ABOVE,
        approx(L(43.38)), Datum.FIELD_CARPET),
)

# ---- areas, zones and markings (5.3)
# READING: 5.3: "Unless otherwise specified, the tape ... is 2.0in": one WIDTH on the group of tape lines.
Z_ALLIANCE_AREA = Zone(id="zone.alliance-area", label="ALLIANCE AREA", sources=(SEC["5.3"], GLO["ALLIANCE AREA"]),
                       form=ZoneForm.VOLUME, belongs=EA, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.INCLUDED,
                       part_of=(), term="ALLIANCE AREA")
Z_ALLIANCE_ZONE = Zone(id="zone.alliance-zone", label="ALLIANCE ZONE", sources=(SEC["5.3"], GLO["ALLIANCE ZONE"]),
                       form=ZoneForm.VOLUME, belongs=EA, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.INCLUDED,
                       part_of=(T_FIELD,), term="ALLIANCE ZONE")
# READING (amended, WP4): NEUTRAL ZONE "infinitely tall volume formed by the BUMPS, TRENCHES, HUBS, and guardrails. It
# surrounds and includes the CENTER LINE": structures form its edges, no tape marks them (the CENTER LINE lies inside
# it), so whether edge tape is part of it does not apply (tape NOT_APPLICABLE, as for the space under a TRENCH arm).
Z_NEUTRAL = Zone(id="zone.neutral-zone", label="NEUTRAL ZONE", sources=(SEC["5.3"], GLO["NEUTRAL ZONE"]),
                 form=ZoneForm.VOLUME, belongs=SH, copies=Count(1), top=Unbounded.UNBOUNDED, tape=NA,
                 part_of=(T_FIELD,), term="NEUTRAL ZONE")
Z_OUTPOST_AREA = Zone(id="zone.outpost-area", label="OUTPOST AREA", sources=(SEC["5.3"], GLO["OUTPOST AREA"]),
                      form=ZoneForm.VOLUME, belongs=EA, copies=Count(1), top=Unbounded.UNBOUNDED, tape=NS, part_of=(),
                         term="OUTPOST AREA")
T_CENTER_LINE = thing("thing.center-line", "CENTER LINE", (SEC["5.3"], GLO["CENTER LINE"]), MK, SH, 1, (Z_NEUTRAL,),
                      term="CENTER LINE")
T_ROBOT_LINE = thing("thing.robot-starting-line", "ROBOT STARTING LINE", (SEC["5.3"], GLO["ROBOT STARTING LINE"]), MK,
                     EA, 1, (Z_ALLIANCE_ZONE,), term="ROBOT STARTING LINE")
# READING (amended, WP4): the HUMAN STARTING LINE only "spans" the ALLIANCE AREA; no zone is said to include it.
T_HUMAN_LINE = thing("thing.human-starting-line", "HUMAN STARTING LINE", (SEC["5.3"], GLO["HUMAN STARTING LINE"]), MK,
                     EA, 1, (), term="HUMAN STARTING LINE")
T_HUMAN_LINE_EDGE = thing("thing.human-starting-line-near-edge", "near edge of the HUMAN STARTING LINE tape", (SEC["5.3"],),
                          FT, EA, 1, (T_HUMAN_LINE,), term=Blank.NOT_STATED)
T_TAPE_LINES = thing("thing.field-tape-lines", "tape marking lines and zones", (SEC["5.3"],), GR, SH, NA,
                     members=(T_CENTER_LINE, T_ROBOT_LINE, T_HUMAN_LINE), term=Blank.NOT_STATED)
ZONE_DIMS = (
    dim("dim.alliance-area-width", "ALLIANCE AREA", (SEC["5.3"], GLO["ALLIANCE AREA"]), Z_ALLIANCE_AREA, Measure.WIDTH,
        approx(L(360))),
    dim("dim.alliance-area-depth", "ALLIANCE AREA", (SEC["5.3"], GLO["ALLIANCE AREA"]), Z_ALLIANCE_AREA, Measure.DEPTH,
        approx(L(134))),
    dim("dim.alliance-zone-depth", "ALLIANCE ZONE", (SEC["5.3"], GLO["ALLIANCE ZONE"]), Z_ALLIANCE_ZONE, Measure.DEPTH,
        nominal(L(158.6))),
    dim("dim.alliance-zone-width", "ALLIANCE ZONE (long)", (SEC["5.3"], GLO["ALLIANCE ZONE"]), Z_ALLIANCE_ZONE,
        Measure.WIDTH, nominal(L(317.7))),
    dim("dim.neutral-zone-depth", "NEUTRAL ZONE", (SEC["5.3"], GLO["NEUTRAL ZONE"]), Z_NEUTRAL, Measure.DEPTH,
        nominal(L(283))),
    dim("dim.neutral-zone-width", "NEUTRAL ZONE (long)", (SEC["5.3"], GLO["NEUTRAL ZONE"]), Z_NEUTRAL, Measure.WIDTH,
        nominal(L(317.7))),
    dim("dim.outpost-area-width", "OUTPOST AREA", (SEC["5.3"], GLO["OUTPOST AREA"]), Z_OUTPOST_AREA, Measure.WIDTH,
        nominal(L(71.0))),
    dim("dim.outpost-area-depth", "OUTPOST AREA", (SEC["5.3"], GLO["OUTPOST AREA"]), Z_OUTPOST_AREA, Measure.DEPTH,
        nominal(L(134))),
    dim("dim.human-starting-line-distance", "HUMAN STARTING LINE from the ALLIANCE WALL's bottom square tube",
        (SEC["5.3"], DWG["7"]), T_HUMAN_LINE_EDGE, Measure.HORIZONTAL_DISTANCE, nominal(L(24.0)), own(T_WALL_TUBE)),
    dim("dim.tape-width", "tape width", (SEC["5.3"],), T_TAPE_LINES, Measure.WIDTH, nominal(L(2.0))),
)
# READING: the ALLIANCE ZONE is "158.6in deep by 317.7in long": its long side runs across the FIELD (along y), so
# "long" is the WIDTH of the frame; likewise the NEUTRAL ZONE's 317.7in.

# ---- FUEL (5.10, 5.10.1)
FUEL = Piece(id="piece.fuel", label="FUEL", sources=(SEC["5.10"], SEC["5.10.1"], GLO["FUEL"], GLO["SCORING ELEMENT"]),
             shape=Shape.BALL, firmness=Firmness.FLEXIBLE, belongs=SH, term="FUEL")
# READING: FUEL is a "high density foam ball": FLEXIBLE (foam). Its weight is printed as "between 0.448-0.500lb".
D_FUEL_DIAMETER = dim("dim.fuel-diameter", "FUEL", (SEC["5.10.1"], GLO["FUEL"]), FUEL, Measure.DIAMETER, nominal(L(5.91)))
D_FUEL_MASS = dim("dim.fuel-mass", "FUEL weight", (SEC["5.10.1"],), FUEL, Measure.MASS,
                  Band(nominal=NS, least=Mass(Fraction("0.448"), "lb"), most=Mass(Fraction("0.500"), "lb"),
                       exactness=Exactness.EXACT))

# ---- AprilTags (5.11): one SENSING_TARGET Thing per kind of position, each alliance's; which copy carries which
# official ID, and which way it faces, is a Location (copy = the ID).
# READING (amended, B1): terms NOT_STATED (B0's reverted). "AprilTags" is a mixed-case product name, not a defined
# term: the heading "5.11 AprilTags" (l.1019, p. 33) is a caption and the glossary (15) has no entry for it. "HUB
# AprilTags (IDs 2, 3, ...) are located on all four faces of the HUB." (l.1039), "Figure 5-24 TOWER WALL AprilTags"
# (l.1051), "Figure 5-25 OUTPOST AprilTags" (l.1059) and "TRENCH AprilTags (IDs 1, 6, ...) are attached to mounting
# brackets" (l.1065) qualify it with a defined word; no line defines them. No GROUPING here has a term.
T_TAG_HUB = thing("thing.apriltag-hub", "HUB AprilTag", (SEC["5.11"],), ThingKind.SENSING_TARGET, EA, 8, (T_HUB,),
                  term=Blank.NOT_STATED)
T_TAG_TOWER = thing("thing.apriltag-tower-wall", "TOWER WALL AprilTag", (SEC["5.11"],), ThingKind.SENSING_TARGET, EA, 2,
                    (T_TOWER_WALL,), term=Blank.NOT_STATED)
T_TAG_OUTPOST = thing("thing.apriltag-outpost", "OUTPOST AprilTag", (SEC["5.11"],), ThingKind.SENSING_TARGET, EA, 2,
                      (T_OUTPOST,), term=Blank.NOT_STATED)
T_TAG_TRENCH = thing("thing.apriltag-trench", "TRENCH AprilTag", (SEC["5.11"],), ThingKind.SENSING_TARGET, EA, 4,
                     (T_TRENCH_ARM,), term=Blank.NOT_STATED)
T_TAGS = thing("thing.apriltags", "AprilTags", (SEC["5.11"],), GR, EA, 16,
               members=(T_TAG_HUB, T_TAG_TOWER, T_TAG_OUTPOST, T_TAG_TRENCH), term=Blank.NOT_STATED)
T_TAG_PANEL = thing("thing.apriltag-panel", "AprilTag polycarbonate panel", (SEC["5.11"],), FS, EA, 16, (),
                    term=Blank.NOT_STATED)
T_TAG_PANEL_BOTTOM = thing("thing.apriltag-panel-bottom", "bottom edge of the AprilTag panel", (SEC["5.11"],), FT, EA, 16,
                           (T_TAG_PANEL,), term=Blank.NOT_STATED)
T_TAG_BLACK = thing("thing.apriltag-black-square", "black square of the tag pattern", (SEC["5.11"],), MK, EA, 16, (),
                    term=Blank.NOT_STATED)
TAG_DIMS = [
    dim("dim.apriltag-size", "AprilTag square", (SEC["5.11"],), T_TAGS, Measure.WIDTH, nominal(L(8.125))),
    dim("dim.apriltag-panel-size", "AprilTag panel square", (SEC["5.11"],), T_TAG_PANEL, Measure.WIDTH, nominal(L(10.5))),
    dim("dim.apriltag-ids", "IDs 1-32 (36h11 family)", (SEC["5.11"],), T_TAGS, Measure.ID_NUMBER,
        Band(nominal=NS, least=IdNumber(1), most=IdNumber(32), exactness=Exactness.EXACT)),
    # READING: Figure 5-22 (image) prints 6.5in for the black square, 1.188in from the bottom of the 8.125in tag
    # outline to the bottom of the panel, and 2in from the bottom of the black square to the bottom of the panel.
    dim("dim.apriltag-black-square", "black square (Figure 5-22)", (SEC["5.11"],), T_TAG_BLACK, Measure.WIDTH,
        nominal(L(6.5))),
    dim("dim.apriltag-bottom-on-panel", "tag outline above the panel bottom (Figure 5-22)", (SEC["5.11"],), T_TAGS,
        Measure.BOTTOM_ABOVE, nominal(L(1.188)), own(T_TAG_PANEL_BOTTOM)),
    dim("dim.apriltag-black-bottom-on-panel", "black square above the panel bottom (Figure 5-22)", (SEC["5.11"],),
        T_TAG_BLACK, Measure.BOTTOM_ABOVE, nominal(L(2)), own(T_TAG_PANEL_BOTTOM)),
]
for _t, _h in ((T_TAG_HUB, 44.25), (T_TAG_TOWER, 21.75), (T_TAG_OUTPOST, 21.75), (T_TAG_TRENCH, 35)):
    _c = thing(f"{_t.id}-center", f"center of the {_t.label}", (SEC["5.11"],), FT, EA, _t.copies, (_t,), term=NS)
    TAG_DIMS += [_c, dim(f"dim.{_t.id[6:]}-center-height", f"{_t.label} center off the floor", (SEC["5.11"],), _c,
                         Measure.TOP_ABOVE, nominal(L(_h)), Datum.FIELD_CARPET)]
# READING: Figure 5-21 (image) gives which ID sits where: x points to the blue end, y toward the scoring table (to
# the left of x seen from above), so a face toward the red ALLIANCE WALL faces 180 deg, toward the blue one 0 deg,
# toward the scoring table 90 deg, away from it 270 deg. x, y and z are not printed per tag: NOT_STATED (the
# heights are the Dimensions above). Which tag of a face is the centered one is not readable: not entered.
TAG_PLACES = (
    (T_TAG_HUB, Alliance.RED, ((8, 90), (5, 90), (9, 180), (10, 180), (4, 0), (3, 0), (11, 270), (2, 270))),
    (T_TAG_HUB, Alliance.BLUE, ((18, 90), (27, 90), (19, 180), (20, 180), (26, 0), (25, 0), (21, 270), (24, 270))),
    (T_TAG_TRENCH, Alliance.RED, ((7, 180), (6, 0), (12, 180), (1, 0))),
    (T_TAG_TRENCH, Alliance.BLUE, ((17, 180), (28, 0), (22, 180), (23, 0))),
    (T_TAG_TOWER, Alliance.RED, ((16, 0), (15, 0))),
    (T_TAG_TOWER, Alliance.BLUE, ((31, 180), (32, 180))),
    (T_TAG_OUTPOST, Alliance.RED, ((14, 0), (13, 0))),
    (T_TAG_OUTPOST, Alliance.BLUE, ((29, 180), (30, 180))),
)
# READING (amended, field geometry): x, y and z of each tag come from the welded table of FE-2026 sheet 11 (the
# drawings section 5.11 refers to), turned into the field frame: the sheet's origin is the corner of the blue
# diamond plate and the scoring-table guardrail, +X toward red, +Y away from the scoring table, so x = 325.61 - X and
# y = 158.84 - Y (in; the FIELD's centre on sheet 3 is 325.61 in from the diamond plate and 158.84 in from the
# guardrail), z = Z, each to the centre of the tag's front face. The sheet's Z-rotation (0 deg faces red) agrees with
# the headings above (heading = Z-rotation + 180 deg). The AndyMark table differs by up to 1.4 in: not entered.
TAG_TABLE = {1: ("467.64", "292.31", "35.00"), 2: ("469.11", "182.60", "44.25"), 3: ("445.35", "172.84", "44.25"),
             4: ("445.35", "158.84", "44.25"), 5: ("469.11", "135.09", "44.25"), 6: ("467.64", "25.37", "35.00"),
             7: ("470.59", "25.37", "35.00"), 8: ("483.11", "135.09", "44.25"), 9: ("492.88", "144.84", "44.25"),
             10: ("492.88", "158.84", "44.25"), 11: ("483.11", "182.60", "44.25"), 12: ("470.59", "292.31", "35.00"),
             13: ("650.92", "291.47", "21.75"), 14: ("650.92", "274.47", "21.75"), 15: ("650.90", "170.22", "21.75"),
             16: ("650.90", "153.22", "21.75"), 17: ("183.59", "25.37", "35.00"), 18: ("182.11", "135.09", "44.25"),
             19: ("205.87", "144.84", "44.25"), 20: ("205.87", "158.84", "44.25"), 21: ("182.11", "182.60", "44.25"),
             22: ("183.59", "292.31", "35.00"), 23: ("180.64", "292.31", "35.00"), 24: ("168.11", "182.60", "44.25"),
             25: ("158.34", "172.84", "44.25"), 26: ("158.34", "158.84", "44.25"), 27: ("168.11", "135.09", "44.25"),
             28: ("180.64", "25.37", "35.00"), 29: ("0.30", "26.22", "21.75"), 30: ("0.30", "43.22", "21.75"),
             31: ("0.32", "147.47", "21.75"), 32: ("0.32", "164.47", "21.75")}
TAG_LOCATIONS = [Location(id=f"loc.apriltag-{n}", label=f"AprilTag ID {n}", sources=(SEC["5.11"], DWG["11"]), of=t,
                          alliance=a, copy=n, x=L(Fraction("325.61") - Fraction(TAG_TABLE[n][0])),
                          y=L(Fraction("158.84") - Fraction(TAG_TABLE[n][1])), z=L(TAG_TABLE[n][2]), heading=Angle(h))
                 for t, a, ids in TAG_PLACES for n, h in ids]

# ---- people (6.2, Table 6-1) and team equipment
PERSON = ThingKind.PERSON
T_COACH = thing("thing.drive-coach", "DRIVE COACH", (SEC["6.2"], TAB["Table 6-1"], GLO["DRIVE COACH"]), PERSON, ET, NA)
T_TECHNICIAN = thing("thing.technician", "TECHNICIAN", (SEC["6.2"], TAB["Table 6-1"], GLO["TECHNICIAN"]), PERSON, ET, NA)
T_DRIVER = thing("thing.driver", "DRIVER", (SEC["6.2"], TAB["Table 6-1"], GLO["DRIVER"]), PERSON, ET, NA)
# READING (amended, E1): term HUMAN PLAYER, as the glossary prints it (p. 163, l.5332, "HUMAN PLAYER | a SCORING ELEMENT
# manager"): the answers now name it, as whose count G427's holding limit bounds (`per`).
T_HUMAN_PLAYER = thing("thing.human-player", "HUMAN PLAYER", (SEC["6.2"], TAB["Table 6-1"], GLO["HUMAN PLAYER"]), PERSON,
                       ET, NA, term="HUMAN PLAYER")
T_DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", (SEC["6.2"], GLO["DRIVE TEAM"]), GR, ET, NA,
                     members=(T_COACH, T_TECHNICIAN, T_DRIVER, T_HUMAN_PLAYER))
T_DRIVERS_HP = thing("thing.drivers-and-human-players", "DRIVERS and HUMAN PLAYERS", (TAB["Table 6-1"],), GR, ET, NA,
                     members=(T_DRIVER, T_HUMAN_PLAYER), term=Blank.NOT_STATED)
# READING (amended): roles: OPERATOR_CONSOLE (I103 weighs it apart from the ROBOT).
T_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", (SRC["R902"], GLO["OPERATOR CONSOLE"]),
                  ThingKind.TEAM_EQUIPMENT, ET, 1, term="OPERATOR CONSOLE", roles=(PartRole.OPERATOR_CONSOLE,))


def role_limit(ident, label, sources, subject, most) -> Limit:
    return Limit(id=ident, label=label, sources=tuple(sources), subject=subject, measure=Measure.COUNT,
                 basis=Basis.MEASURED, per=(Per.EACH_TEAM,), least=Unbounded.UNBOUNDED, most=Count(most),
                 edges=Edges.ALLOWED, or_meets=(), reference=NA, excludes=(), when=(Stage.WHOLE_MATCH,), conditions=(),
                 judged_by=Judge.OFFICIALS, allowance=(), consequences=())


# READING: Table 6-1's "Max./DRIVE TEAM" and 6.2's "up to 5 people" bound how many people a team has in each role in
# a MATCH; the manual states no cost of its own for them (6.3.1 sends obstruction to G301, out of scope). Who may
# fill a role (STUDENT, buttons, the TECHNICIAN substitution) is the event's.
ROLE_LIMITS = (
    role_limit("limit.drive-team-size", "DRIVE TEAM up to 5 people", (SEC["6.2"], GLO["DRIVE TEAM"]), T_DRIVE_TEAM, 5),
    role_limit("limit.drive-coach-count", "DRIVE COACH max 1", (TAB["Table 6-1"],), T_COACH, 1),
    role_limit("limit.technician-count", "TECHNICIAN max 1", (TAB["Table 6-1"],), T_TECHNICIAN, 1),
    role_limit("limit.drivers-human-players-count", "DRIVERS and HUMAN PLAYERS max 3", (TAB["Table 6-1"],), T_DRIVERS_HP, 3),
)

# ---- the ROBOT, its BUMPERS, and the holders robot tables count items on (Pass 5: holders before items)
T_ROBOT = thing("thing.robot", "ROBOT", (SEC["8"], GLO["ROBOT"], GLO["LINEUP"]), ThingKind.ROBOT, EA, 3, term="ROBOT")
# READING (amended): roles: BUMPERS. term: the glossary prints BUMPER.
T_BUMPERS = thing("thing.bumpers", "BUMPERS", (SEC["8"], SEC["8.4"], GLO["BUMPER"]), ThingKind.ROBOT_PART, ER, NA, (T_ROBOT,),
                  term="BUMPER", roles=(PartRole.BUMPERS,))
T_ROBOT_NO_BUMPERS = thing("thing.robot-excluding-bumpers", "ROBOT (excluding BUMPERS)", (SRC["R101"],),
                           ThingKind.ROBOT_PART, ER, 1, (T_ROBOT,), leaves_out=(T_BUMPERS,), term=Blank.NOT_STATED)
# Power distribution (8.6): the PD, its protected connector pairs (each a branch circuit with 1 breaker or fuse),
# and the power regulating devices that hold loads (Table 8-2), with the pneumatics controller's channels.
T_PD = thing("thing.pd", "main power distribution device (PD)", (SRC["R609"],), ThingKind.ROBOT_PART, ER, 1, (T_ROBOT,))
# The PD models (R609-D): the fuse kinds R620 allows differ by model, so each model holds its own.
PD_MODELS = {k: thing(f"thing.pd-{k}", lab, (SRC["R609"],), ThingKind.ROBOT_PART, ER, NA, (T_ROBOT,)) for k, lab in (
    ("pdp", "CTR Electronics Power Distribution Panel (PDP)"), ("pdp-2", "CTR Electronics Power Distribution Panel 2.0 (PDP 2.0)"),
    ("pdh", "REV Robotics Power Distribution Hub (PDH)"), ("ampd", "AndyMark Power Distribution (AMPD)"))}
# R617: the PDP 1.0's shared VRM/PCM terminal pairs: a branch circuit of its own kind on that model.
T_PDP_SHARED = thing("thing.pdp-shared-vrm-pcm-branch", "branch circuit on the PDP 1.0 shared VRM/PCM terminals", (SRC["R617"],),
                     ThingKind.ROBOT_PART, ER, NA, (PD_MODELS["pdp"],))
T_PD_TERMINAL = thing("thing.pd-terminal", "terminal on the PD", (SRC["R618"],), ThingKind.ROBOT_PART, ER, NA, (T_PD,))
T_BRANCH = thing("thing.branch-circuit", "branch circuit (a protected connector pair of the PD)", (SRC["R610"], SRC["R621"]),
                 ThingKind.ROBOT_PART, ER, NA, (T_PD,))
# READING: Table 8-4 tells "breaker protected" from "fuse protected" circuits apart: one Thing per kind of protection,
# both on the branch circuit, and their GROUPING for rules on either.
T_PD_CB = thing("thing.pd-circuit-breaker", "circuit breaker in the PD", (SRC["R619"], SRC["R621"], TAB["Table 8-4"]),
                ThingKind.ROBOT_PART, ER, NA, (T_BRANCH, T_PDP_SHARED))
T_PD_FUSE = thing("thing.pd-fuse", "fuse in the PD", (SRC["R620"], SRC["R621"], TAB["Table 8-4"]), ThingKind.ROBOT_PART, ER, NA,
                  (T_BRANCH, T_PDP_SHARED))
T_PD_BREAKER = thing("thing.pd-breaker-or-fuse", "circuit breaker or fuse in the PD", (SRC["R621"], TAB["Table 8-3"]),
                     ThingKind.GROUPING, ER, NA, members=(T_PD_CB, T_PD_FUSE))
T_VRM = thing("thing.vrm", "Voltage Regulator Module (VRM)", (SRC["R616"], TAB["Table 8-3"]), ThingKind.ROBOT_PART, ER, NA,
              (T_BRANCH, T_PDP_SHARED))
T_VRM_12V2A = thing("thing.vrm-12v-2a-terminals", "VRM 12V/2A output terminals", (SRC["R616"],), ThingKind.ROBOT_PART, ER, NA,
                    (T_VRM,))
T_MOTOR_CONTROLLER = thing("thing.motor-controller", "motor controller", (SRC["R504"], TAB["Table 8-2"], TAB["Table 8-3"]),
                           ThingKind.ROBOT_PART, ER, NA, (T_BRANCH,))
T_RELAY = thing("thing.relay-module", "relay module", (SRC["R504"], TAB["Table 8-2"], TAB["Table 8-3"]),
                ThingKind.ROBOT_PART, ER, NA, (T_BRANCH,))
T_PNEU_CONTROLLER = thing("thing.pneumatics-controller", "pneumatics controller (PCM or PH)",
                          (SRC["R504"], TAB["Table 8-2"], TAB["Table 8-3"]), ThingKind.ROBOT_PART, ER, NA, (T_BRANCH, T_PDP_SHARED))
T_PNEU_CHANNEL = thing("thing.pneumatics-controller-channel", "pneumatics controller channel", (TAB["Table 8-2"],),
                       ThingKind.ROBOT_PART, ER, NA, (T_PNEU_CONTROLLER,))
# Pneumatics (8.8): the high-pressure circuit upstream of the primary regulator, and the working circuit downstream.
T_PNEU_SYSTEM = thing("thing.pneumatic-system", "pneumatic system", (SRC["R801"], SRC["R805"]), ThingKind.ROBOT_PART, ER, 1,
                      (T_ROBOT,))
T_HIGH_SIDE = thing("thing.pneumatic-high-pressure-circuit", "high-pressure pneumatic circuit upstream from the regulator",
                    (SRC["R809"], SRC["R812"]), ThingKind.ROBOT_PART, ER, 1, (T_PNEU_SYSTEM,))
T_LOW_SIDE = thing("thing.pneumatic-working-circuit", "working pressure circuit downstream of the primary regulator",
                   (SRC["R802"], SRC["R808"]), ThingKind.ROBOT_PART, ER, 1, (T_PNEU_SYSTEM,))

# ---- FUEL staged for each MATCH (6.3.4)
# READING: 6.3.4's box ("may fluctuate around +/- 24 FUEL") adds a variation staff cannot avoid: the Supplies keep
# the stated numbers and cite it. "may increase up to 600" at District Championship and FIRST Championship events: a
# second total, 504 to 600, EVENT_DECIDES, with those events; the usual total lists the other kind, and the stated
# shares draw from it (`patterns may increase`).
SUP_TOTAL = Supply(id="supply.fuel", label="504 FUEL staged for each MATCH", sources=(SEC["6.3.4"],), piece=FUEL, at=T_FIELD,
                   whose=SH, least=Count(504), most=Count(504), chosen=Choice.FIXED, share_of=(), events=(EV_REG,))
SUP_TOTAL_CHAMP = Supply(id="supply.fuel-championships", label="up to 600 FUEL at championship events",
                         sources=(SEC["6.3.4"],), piece=FUEL, at=T_FIELD, whose=SH, least=Count(504), most=Count(600),
                         chosen=Choice.EVENT_DECIDES, share_of=(), events=(EV_DCMP, EV_CMP))
SUP_DEPOT = Supply(id="supply.depot", label="24 FUEL in each DEPOT", sources=(SEC["6.3.4"],), piece=FUEL, at=own(T_DEPOT),
                   whose=EA, least=Count(24), most=Count(24), chosen=Choice.FIXED, share_of=(SUP_TOTAL,))
SUP_CHUTE = Supply(id="supply.chute", label="24 FUEL in each OUTPOST CHUTE", sources=(SEC["6.3.4"],), piece=FUEL,
                   at=own(T_CHUTE), whose=EA, least=Count(24), most=Count(24), chosen=Choice.FIXED, share_of=(SUP_TOTAL,))
SUP_PRELOAD = Supply(id="supply.preload", label="up to 8 FUEL preloaded in each ROBOT", sources=(SEC["6.3.4"],), piece=FUEL,
                     at=own(T_ROBOT), whose=ER, least=Count(0), most=Count(8), chosen=Choice.TEAMS_CHOOSE,
                     share_of=(SUP_TOTAL,))
# READING (amended, B2): the 360 to 408 is stated for Regional/District events only, as the 504 it is a share of:
# "remaining FUEL are arranged in the NEUTRAL ZONE ... (360 to 408, depending on how many are preloaded in ROBOTS)"
# and "For District Championship and/or FIRST Championship events, the quantity of FUEL staged in a MATCH may
# increase up to 600. If this happens, the additional FUEL will be included as part of an updated FUEL arrangement in
# the NEUTRAL ZONE." (6.3.4, l.1265-1271, p. 43): events (EV_REG,), so no kind of event has two values.
SUP_NEUTRAL = Supply(id="supply.neutral-zone", label="remaining FUEL in the NEUTRAL ZONE", sources=(SEC["6.3.4"], SEC["6.3.4.1"]),
                     piece=FUEL, at=Z_NEUTRAL, whose=SH, least=Count(360), most=Count(408), chosen=Choice.TEAMS_CHOOSE,
                     share_of=(SUP_TOTAL,), events=(EV_REG,))
# READING: the NEUTRAL ZONE count follows from how many FUEL the teams preload ("360 to 408, depending on how many are
# preloaded"): TEAMS_CHOOSE, as the teams' preload decides it.
# READING (amended, WP4): the bounding box and its divider are removed before the MATCH and nothing moves in play
# (fixed); FUEL is only staged within the box, which is not said to be part of the NEUTRAL ZONE.
T_NZ_BOX = thing("thing.neutral-zone-bounding-box", "NEUTRAL ZONE staging bounding box", (SEC["6.3.4.1"],), FS, SH, 1,
                 (), term=Blank.NOT_STATED)
T_NZ_DIVIDER = thing("thing.neutral-zone-divider", "bounding box divider", (SEC["6.3.4.1"],), FS, SH, 1, (T_NZ_BOX,),
                     term=Blank.NOT_STATED)
# READING (amended, field geometry): the space the NEUTRAL ZONE FUEL is staged in, a place of its own: 6.3.4.1 stages
# "all FUEL within a bounding box" that is lifted before the MATCH, and FE-2026 sheet 3 draws the staged FUEL as a
# block "(90.95)" in each side of the long centreline and "(35.95)" in each side of the CENTER LINE: 181.90 in across
# the FIELD by 71.90 in along it (reference dimensions, NOMINAL). Its top is not stated: NOT_STATED. Not said to be
# part of the NEUTRAL ZONE (see the box above), so part of the FIELD.
Z_NZ_STAGING = Zone(id="zone.neutral-zone-fuel-staging", label="space the NEUTRAL ZONE FUEL is staged in",
                    sources=(SEC["6.3.4.1"], DWG["3"]), form=ZoneForm.VOLUME, belongs=SH, copies=Count(1), top=NS,
                    tape=NA, part_of=(T_FIELD,), term=Blank.NOT_STATED)
D_NZ_STAGING = (
    Dimension(id="dim.neutral-zone-fuel-staging-width", label="staged FUEL block, across the FIELD", sources=(DWG["3"],),
              of=Z_NZ_STAGING, measure=Measure.WIDTH, value=nominal(L("181.90")), reference=NA),
    Dimension(id="dim.neutral-zone-fuel-staging-depth", label="staged FUEL block, along the FIELD", sources=(DWG["3"],),
              of=Z_NZ_STAGING, measure=Measure.DEPTH, value=nominal(L("71.90")), reference=NA),
)
NZ_DIMS = (
    dim("dim.neutral-zone-box-width", "bounding box", (SEC["6.3.4.1"],), T_NZ_BOX, Measure.WIDTH, approx(L(206.0))),
    dim("dim.neutral-zone-box-depth", "bounding box", (SEC["6.3.4.1"],), T_NZ_BOX, Measure.DEPTH, approx(L(72.0))),
    dim("dim.neutral-zone-divider-width", "divider", (SEC["6.3.4.1"],), T_NZ_DIVIDER, Measure.WIDTH, nominal(L(2.0))),
)


# ======================================================================================================
# PASS 6. States and scoring
# ======================================================================================================
OBS = Observed
STATE, EVENT = Nature.STATE, Nature.EVENT
OFF, FMS, INSP = Judge.OFFICIALS, Judge.FIELD_SYSTEM, Judge.INSPECTORS
ACT, OTHER = Tested.ACTOR, Tested.OTHER_ROBOT


def ach(ident, label, sources, actor, test, **kw) -> Achievement:
    return Achievement(id=ident, label=label, sources=tuple(sources), actor=actor, test=test, **kw)


def touches(part, things, *, who=ACT, excludes=(), via=(), within=(), touching=True, support=Support.CONTACT) -> Touches:
    return Touches(robot=who, part=part, things=tuple(things), excludes=tuple(excludes), via=tuple(via),
                   within=tuple(within), touching=touching, support=support)


def in_zone(part, test, zones, who=ACT) -> InZone:
    return InZone(robot=who, part=part, test=test, zones=tuple(zones))


def holds(state, value=True, who=ACT) -> InState:
    return InState(robot=who, state=state, holds=value)


# ---- 6.5.1 FUEL scored; 6.4.1 / Table 6-3 / Table 6-4: points only in an active HUB.
# READING: the scoring event once per case of the AUTO result (`patterns active`): an ALLIANCE's HUB is active in
# AUTO, the TRANSITION SHIFT and END GAME whatever the result; in SHIFTS 2 and 4 for the ALLIANCE that led AUTO; in
# SHIFTS 1 and 3 for the other. FUEL scored in an inactive HUB earns nothing (no Award there).
_FUEL_PASSAGE = PiecePassage(entry=own(T_HUB_OPENING), detector=own(T_HUB_SENSORS), within=T_HUB)
ACH_FUEL = ach("ach.fuel-scored", "FUEL scored in its HUB", (SEC["6.5.1"], SEC["6.4.1"], TAB["Table 6-4"]),
               Actor.ALLIANCE, OBS(nature=EVENT, judged_by=FMS, involves=(FUEL,), passage=_FUEL_PASSAGE),
               term=Blank.NOT_STATED)

# ---- 6.4.1 HUB status: which ALLIANCE's HUB is active in each ALLIANCE SHIFT depends on the AUTO result.
# READING: "The ALLIANCE that scores the most FUEL during AUTO" (or, on a tie, the one the FMS selects) is declared
# by the field once, when the FMS relays it "at the start of TELEOP" (23 s; FUEL scored in AUTO is assessed until
# then). The native credited AUTO tally determines the state, using the field's choice on a tie.
# READING (amended): term NOT_STATED: the scoring answers name this state (a state an award's achievement needs);
# 6.4.1 says it in ordinary words ("The ALLIANCE that scores the most FUEL during AUTO").
ACH_AUTO_LEADER = ach("ach.auto-fuel-leader", "ALLIANCE that scored more FUEL during AUTO, or selected by the FMS",
                      (SEC["6.4.1"], TAB["Table 6-3"]), Actor.ALLIANCE,
                      OBS(nature=STATE, judged_by=FMS, decided_at=W_TRANSITION.start, one_alliance=True,
                          credit_lead=CreditLead(achievement=ACH_FUEL, period=P_AUTO)), term=Blank.NOT_STATED)

ACH_FUEL_LED = ach("ach.fuel-scored-auto-leader", "FUEL scored in its HUB, ALLIANCE that led AUTO",
                   (SEC["6.5.1"], SEC["6.4.1"], TAB["Table 6-3"], TAB["Table 6-4"]), Actor.ALLIANCE,
                   OBS(nature=EVENT, judged_by=FMS, involves=(FUEL,), passage=_FUEL_PASSAGE,
                       conditions=(holds(ACH_AUTO_LEADER, True),)),
                   term=Blank.NOT_STATED)
ACH_FUEL_TRAILED = ach("ach.fuel-scored-not-auto-leader", "FUEL scored in its HUB, ALLIANCE that did not lead AUTO",
                       (SEC["6.5.1"], SEC["6.4.1"], TAB["Table 6-3"], TAB["Table 6-4"]), Actor.ALLIANCE,
                       OBS(nature=EVENT, judged_by=FMS, involves=(FUEL,), passage=_FUEL_PASSAGE,
                           conditions=(holds(ACH_AUTO_LEADER, False),)),
                       term=Blank.NOT_STATED)


def award(ident, label, sources, achievement, value, during, assessed, levels=BOTH_LEVELS, **kw) -> Award:
    return Award(id=ident, label=label, sources=tuple(sources), achievement=achievement, value=value,
                 during=tuple(during), assessed=assessed, levels=tuple(levels), **kw)


# READING: 6.5 A and B: FUEL is assessed up to 3 s after 0:00 following AUTO (until 23) and following TELEOP
# (until 166); and "for 3 seconds after the HUB deactivates": one Award per case of the AUTO result, over that case's
# active windows (`patterns active`); each counts until its last active window's end plus 3 s, and a match log credits
# each FUEL to the window the sources credit it to (FUEL sensed within 3 s of a deactivation to the window that ended).
# READING (amended): a HUB that remains active at adjacent windows has one award for the same FUEL. The active
# window takes priority over the grace of the window that just ended. At exactly 23 s TELEOP's TRANSITION SHIFT is
# active. A count before then can affect the AUTO leader, through the FMS observation at the start of TELEOP.
# READING (amended): credit_event SENSED: 6.5.1 "A FUEL is scored in the HUB once it passes through the top
# opening of the HUB and through the sensor array". term: the row's own cell of Table 6-4, shared by the four cases.
_FUEL_SRC = (TAB["Table 6-4"], SEC["6.5"], SEC["6.4.1"], TAB["Table 6-3"], SEC["6.5.3"])
AW_FUEL_AUTO = award("award.fuel-auto", "FUEL scored in an active HUB (AUTO)", _FUEL_SRC, ACH_FUEL, Points(1),
                     (P_AUTO,), CountedUntil(until=Instant(23)),
                     term="FUEL scored in an active HUB", credit_event=CreditEvent.SENSED, competition="hub-fuel")
AW_FUEL_BOTH = award("award.fuel-teleop-both-active", "FUEL scored in an active HUB (TRANSITION SHIFT, END GAME)", _FUEL_SRC,
                     ACH_FUEL, Points(1), (W_TRANSITION, W_ENDGAME), CountedUntil(until=Instant(166)),
                     term="FUEL scored in an active HUB", credit_event=CreditEvent.SENSED, competition="hub-fuel")
AW_FUEL_LED = award("award.fuel-teleop-auto-leader", "FUEL scored in an active HUB (SHIFTS 2 and 4)", _FUEL_SRC, ACH_FUEL_LED,
                    Points(1), (W_SHIFT2, W_SHIFT4), CountedUntil(until=Instant(136)),
                    term="FUEL scored in an active HUB", credit_event=CreditEvent.SENSED, competition="hub-fuel")
AW_FUEL_TRAILED = award("award.fuel-teleop-not-auto-leader", "FUEL scored in an active HUB (SHIFTS 1 and 3)", _FUEL_SRC,
                        ACH_FUEL_TRAILED, Points(1), (W_SHIFT1, W_SHIFT3), CountedUntil(until=Instant(111)),
                        term="FUEL scored in an active HUB", credit_event=CreditEvent.SENSED, competition="hub-fuel")
FUEL_AWARDS = (AW_FUEL_AUTO, AW_FUEL_BOTH, AW_FUEL_LED, AW_FUEL_TRAILED)

# ---- 6.5.2 ROBOT Scoring Criteria: TOWER LEVELS
T_BUMPER_COVER = thing("thing.bumper-cover", "BUMPER cover", (SEC["6.5.2"], SRC["R402"]), ThingKind.ROBOT_PART, ER, NA,
                       (T_BUMPERS,))
# READING: "BUMPER covers are completely above the LOW RUNG" (`patterns above`): a Zone for the space above the RUNG,
# its bottom 0 above the RUNG itself (the manual names no top surface: reading), and the covers ENTIRELY_IN it.
Z_ABOVE_LOW = Zone(id="zone.above-low-rung", label="space above the LOW RUNG", sources=(SEC["6.5.2"],), form=ZoneForm.VOLUME,
                   belongs=EA, copies=Count(1), top=Unbounded.UNBOUNDED, tape=NA, part_of=(T_TOWER,),
                      term=Blank.NOT_STATED)
Z_ABOVE_MID = Zone(id="zone.above-mid-rung", label="space above the MID RUNG", sources=(SEC["6.5.2"],), form=ZoneForm.VOLUME,
                   belongs=EA, copies=Count(1), top=Unbounded.UNBOUNDED, tape=NA, part_of=(T_TOWER,),
                      term=Blank.NOT_STATED)
D_ABOVE = (dim("dim.above-low-rung-bottom", "bottom of the space above the LOW RUNG", (SEC["6.5.2"],), Z_ABOVE_LOW,
               Measure.BOTTOM_ABOVE, Band(nominal=L(0), least=NS, most=NS, exactness=Exactness.EXACT), own(T_RUNG_LOW)),
           dim("dim.above-mid-rung-bottom", "bottom of the space above the MID RUNG", (SEC["6.5.2"],), Z_ABOVE_MID,
               Measure.BOTTOM_ABOVE, Band(nominal=L(0), least=NS, most=NS, exactness=Exactness.EXACT), own(T_RUNG_MID)))
# What every LEVEL needs ("Additionally, a ROBOT must be contacting at least one RUNG and/or UPRIGHT on their TOWER and
# may additionally only contact ..."), written once (_ON_TOWER) and held by each LEVEL beside what differs.
# READING (amended): term NOT_STATED: 6.5.2 states the shared TOWER criteria in ordinary words; LEVEL names each level.
# READING (amended, B2): each LEVEL holds the shared criteria itself, not as a separate state: 6.5.2 states them as part
# of each LEVEL's conditions ("To qualify for TOWER points for a given LEVEL, a ROBOT must meet the following
# conditions: ... Additionally, a ROBOT must be contacting at least one RUNG and/or UPRIGHT on their TOWER and may
# additionally only contact the following elements", l.1366-1374, p. 46) and names no other robot state, so a LEVEL
# award needs no InState. ach.tower-climb stays as the rows that read those words (its statements cite it).
_ON_TOWER = (touches(T_ROBOT, (own(T_RUNGS), own(T_UPRIGHT))),
             touches(T_ROBOT, (), excludes=(own(T_RUNGS), own(T_UPRIGHT), own(T_TOWER_WALL),
                                            own(T_TOWER_SUPPORT), FUEL, anyc(T_ROBOT)), touching=False))
ACH_ON_TOWER = ach("ach.tower-climb", "contacting its TOWER as the TOWER points criteria require", (SEC["6.5.2"],),
                   Actor.ROBOT, term=Blank.NOT_STATED, test=OBS(nature=STATE, judged_by=OFF, conditions=_ON_TOWER))
ACH_LEVEL1 = ach("ach.tower-level-1", "LEVEL 1", (SEC["6.5.2"], GLO["LEVEL"]), Actor.ROBOT, OBS(
    nature=STATE, judged_by=OFF, conditions=(*_ON_TOWER, touches(T_ROBOT, (T_CARPET, own(T_TOWER_BASE)),
                                                                 touching=False))), term="LEVEL 1")
ACH_LEVEL2 = ach("ach.tower-level-2", "LEVEL 2", (SEC["6.5.2"], GLO["LEVEL"]), Actor.ROBOT, OBS(
    nature=STATE, judged_by=OFF, conditions=(*_ON_TOWER,
                                             in_zone(T_BUMPER_COVER, ZoneTest.ENTIRELY_IN, (own(Z_ABOVE_LOW),)))),
                 term="LEVEL 2")
ACH_LEVEL3 = ach("ach.tower-level-3", "LEVEL 3", (SEC["6.5.2"], GLO["LEVEL"]), Actor.ROBOT, OBS(
    nature=STATE, judged_by=OFF, conditions=(*_ON_TOWER,
                                             in_zone(T_BUMPER_COVER, ZoneTest.ENTIRELY_IN, (own(Z_ABOVE_MID),)))),
                 term="LEVEL 3")
# READING: 6.5 C: AUTO TOWER points are assessed "after the ARENA timer displays 0:00 following AUTO" (20 s);
# D: TELEOP TOWER points "3 seconds after the ARENA timer displays 0:00 following TELEOP, or when all ROBOTS have
# come to rest ..., whichever happens first": CheckedAt the latest moment, 166 s.
# READING (amended): credit_event CHECKED: 6.5 C and D assess TOWER points after the ARENA timer displays 0:00 (a
# state found at its check). term: the row's own cell of Table 6-4 ("Each ROBOT at LEVEL 1 (2 ROBOTS max in AUTO)").
_TOWER_SRC = (TAB["Table 6-4"], SEC["6.5.2"], SEC["6.5"])
AT_AUTO_TOWER = CheckedAt(at=Instant(20), reached_by=NA)
AT_TELEOP_TOWER = CheckedAt(at=Instant(166), reached_by=NA, rest_from=P_TELEOP.end)
AW_L1_AUTO = award("award.tower-level-1-auto", "ROBOT at LEVEL 1 (AUTO)", _TOWER_SRC, ACH_LEVEL1, Points(15), (P_AUTO,),
                   AT_AUTO_TOWER, term="Each ROBOT at LEVEL 1 (2 ROBOTS max in AUTO)", credit_event=CreditEvent.CHECKED)
AW_L1_TELEOP = award("award.tower-level-1-teleop", "ROBOT at LEVEL 1 (TELEOP)", _TOWER_SRC, ACH_LEVEL1, Points(10),
                     (P_TELEOP,), AT_TELEOP_TOWER,
                     term="Each ROBOT at LEVEL 1 (2 ROBOTS max in AUTO)", credit_event=CreditEvent.CHECKED)
AW_L2 = award("award.tower-level-2", "ROBOT at LEVEL 2 (TELEOP)", _TOWER_SRC, ACH_LEVEL2, Points(20), (P_TELEOP,),
              AT_TELEOP_TOWER, term="Each ROBOT at LEVEL 2", credit_event=CreditEvent.CHECKED)
AW_L3 = award("award.tower-level-3", "ROBOT at LEVEL 3 (TELEOP)", _TOWER_SRC, ACH_LEVEL3, Points(30), (P_TELEOP,),
              AT_TELEOP_TOWER, term="Each ROBOT at LEVEL 3", credit_event=CreditEvent.CHECKED)
TOWER_AWARDS = (AW_L1_AUTO, AW_L1_TELEOP, AW_L2, AW_L3)
CAP_AUTO_TOWER = Cap(id="cap.tower-auto-two-robots", label="2 ROBOTS max in AUTO", sources=(TAB["Table 6-4"],),
                     over=(AW_L1_AUTO,), per=CapScope.EACH_ALLIANCE, most=Count(2))
CAP_ONE_LEVEL = Cap(id="cap.tower-teleop-single-level", label="TOWER points for a single LEVEL during TELEOP",
                    sources=(SEC["6.5.2"],), over=(AW_L1_TELEOP, AW_L2, AW_L3), per=CapScope.EACH_ROBOT, most=Count(1))

# ---- 6.5.3 Table 6-4, Table 6-5: Ranking Points
# READING: Table 6-5 prints a number for each kind of event; the "may increase" footnote beside printed numbers
# leaves them standing (`patterns may increase`). SUPERCHARGED is 360 at District Championships as at regional and
# district events: the general number, no `instead` entry.
_RP_SRC = (TAB["Table 6-4"], TAB["Table 6-5"])
ACH_ENERGIZED = ach("ach.energized-rp", "ENERGIZED RP", _RP_SRC + (GLO["ENERGIZED RP"], GLO["BONUS RP"]), Actor.ALLIANCE, CountAtLeast(
    counts=FUEL_AWARDS, at_least=Count(100), whose=Whose.OWN, instead=(
        OtherThreshold(at_least=Count(240), if_reached=(), events=(EV_DCMP,)),
        OtherThreshold(at_least=Count(360), if_reached=(), events=(EV_CMP,)))), term="ENERGIZED RP")
ACH_SUPERCHARGED = ach("ach.supercharged-rp", "SUPERCHARGED RP", _RP_SRC + (GLO["SUPERCHARGED RP"], GLO["BONUS RP"]), Actor.ALLIANCE,
                       CountAtLeast(counts=FUEL_AWARDS, at_least=Count(360), whose=Whose.OWN, instead=(
                           OtherThreshold(at_least=Count(500), if_reached=(), events=(EV_CMP,)),)),
                       term="SUPERCHARGED RP")
ACH_TRAVERSAL = ach("ach.traversal-rp", "TRAVERSAL RP", _RP_SRC + (GLO["TRAVERSAL RP"], GLO["BONUS RP"]), Actor.ALLIANCE,
                    PointsAtLeast(sums=TOWER_AWARDS, at_least=Points(50)), term="TRAVERSAL RP")
AT_END = CheckedAt(at=Instant(166), reached_by=NA)
AW_ENERGIZED = award("award.energized-rp", "ENERGIZED RP", _RP_SRC, ACH_ENERGIZED, RankingPoints(1), (), AT_END, QUAL,
                     term="ENERGIZED RP", credit_event=Blank.NOT_APPLICABLE)
AW_SUPERCHARGED = award("award.supercharged-rp", "SUPERCHARGED RP", _RP_SRC, ACH_SUPERCHARGED, RankingPoints(1), (), AT_END,
                        QUAL, term="SUPERCHARGED RP", credit_event=Blank.NOT_APPLICABLE)
AW_TRAVERSAL = award("award.traversal-rp", "TRAVERSAL RP", _RP_SRC, ACH_TRAVERSAL, RankingPoints(1), (), AT_END, QUAL,
                     term="TRAVERSAL RP", credit_event=Blank.NOT_APPLICABLE)
ACH_WIN = ach("ach.win", "Win", (TAB["Table 6-4"],), Actor.ALLIANCE, Result.WIN, term="Win")
ACH_TIE = ach("ach.tie", "Tie", (TAB["Table 6-4"],), Actor.ALLIANCE, Result.TIE, term="Tie")
AW_WIN = award("award.win", "Win", (TAB["Table 6-4"],), ACH_WIN, RankingPoints(3), (), AT_END, QUAL,
               term="Win", credit_event=Blank.NOT_APPLICABLE)
AW_TIE = award("award.tie", "Tie", (TAB["Table 6-4"],), ACH_TIE, RankingPoints(1), (), AT_END, QUAL,
               term="Tie", credit_event=Blank.NOT_APPLICABLE)
BONUS_RP = (ACH_ENERGIZED, ACH_SUPERCHARGED, ACH_TRAVERSAL)


# ======================================================================================================
# PASS 7. Rules, in manual order
# ======================================================================================================
MUST, MUST_NOT, ONLY = Must.MUST, Must.MUST_NOT, Must.ONLY_THESE
WHOLE_MATCH, MATCH_START, INSPECTION, ALWAYS, AFTER = (Stage.WHOLE_MATCH, Stage.MATCH_START, Stage.INSPECTION,
                                                       Stage.ALWAYS, Stage.AFTER_MATCH)
SAFETY, MOMENTARY, INCONSEQ, UNINTENDED, PERMITTED, NO_ADV, DAMAGE = (
    Allowance.SAFETY, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL, Allowance.UNINTENDED, Allowance.PERMITTED,
    Allowance.NO_ADVANTAGE, Allowance.DAMAGE)
REPEATED, LATER, EGREGIOUS = Trigger.REPEATED, Trigger.LATER_OFFENSE, Trigger.EGREGIOUS
ADD = Combine.ADD


def req(ident, label, sources, actor, must, *, involves=(), excludes=(), demands=(), when=(WHOLE_MATCH,), conditions=(),
        judged_by=OFF, allowance=(), consequences=(), among=(), events=()) -> Requirement:
    return Requirement(id=ident, label=label, sources=tuple(sources), actor=actor, must=must, among=tuple(among),
                       involves=tuple(involves), excludes=tuple(excludes), demands=tuple(demands), when=tuple(when),
                       conditions=tuple(conditions), judged_by=judged_by, allowance=tuple(allowance),
                       consequences=tuple(consequences), events=tuple(events))


def limit(ident, label, sources, subject, measure, *, least=Unbounded.UNBOUNDED, most=Unbounded.UNBOUNDED,
          basis=Basis.MEASURED, per=(Per.EACH_ITEM,), edges=Edges.ALLOWED, or_meets=(), reference=NA, excludes=(),
          when=(INSPECTION,), conditions=(), judged_by=INSP, allowance=(), consequences=(), tolerance=NA, only=(),
          events=()) -> Limit:
    return Limit(id=ident, label=label, sources=tuple(sources), subject=subject, measure=measure, basis=basis,
                 per=tuple(per), least=least, most=most, edges=edges, or_meets=tuple(or_meets), only=tuple(only),
                 reference=reference, tolerance=tolerance, events=tuple(events), excludes=tuple(excludes),
                 when=tuple(when), conditions=tuple(conditions), judged_by=judged_by, allowance=tuple(allowance),
                 consequences=tuple(consequences))


WARN_THEN_YELLOW = (tier(give(PEN_VERBAL)), tier(give(PEN_YELLOW), if_any=(LATER,)))

# ---- 7.1 Personal Safety
# READING: "team member" in G101-G103 and G202 is the DRIVE TEAM: during a MATCH the only team members at the FIELD
# are the DRIVE TEAM (6.3.1); a GROUPING of the roles, so the rules bind each role.
T_TEAM_MEMBER = T_DRIVE_TEAM
Z_FIELD = Zone(id="zone.field-space", label="the FIELD (the space over the carpeted area)", sources=(SEC["5.2"], SRC["G101"]),
               form=ZoneForm.VOLUME, belongs=SH, copies=Count(1), top=NS, tape=NA, part_of=(T_FIELD,), term="FIELD")
G101 = req("req.g101", "Humans, remain outside the FIELD", (SRC["G101"],), T_TEAM_MEMBER, MUST_NOT,
           demands=(in_zone(T_TEAM_MEMBER, ZoneTest.PARTLY_IN, (Z_FIELD,)),), consequences=WARN_THEN_YELLOW)

# G103: ARENA elements (5: the FIELD, SCORING ELEMENTS, ...) and the FIELD elements a rule names.
T_FIELD_ELEMENTS = thing("thing.field-elements", "FIELD elements", (SRC["G103"], SRC["G411"], SRC["G412"]), GR, SH, NA,
                         members=(T_FIELD, T_GUARDRAIL, T_ALLIANCE_WALL, T_TOWER), term=Blank.NOT_STATED)
# READING (amended, C1): the owner's ruling of 2026-12-02. 5 "The ARENA includes all elements of the game
# infrastructure that are required to play REBUILT presented by Haas: the FIELD, SCORING ELEMENTS, queue area, team
# media area (when available), designated TECHNICIAN area, and all equipment needed for FIELD control, ROBOT control,
# and scorekeeping." (l.578, p. 17; glossary ARENA, l.5294, p. 161): one GROUPING, term ARENA, whose members are
# exactly those items (the FUEL is the season's SCORING ELEMENT); the queue area, the team media area and the equipment
# are named only in that list (lower case, no definition): NOT_STATED rows; the TECHNICIAN area is 6.3.1's
# event-designated one. Every other ARENA element is part of one of them. Ordered by 5 (ordered_by): that line lists
# the members themselves, one after another, so a reader of the manual alone can number them. G103's "ARENA elements"
# (l.1602, p. 55) are this ARENA's (B4's thing.arena-elements is resolved into it).
Z_TECH_AREA = Zone(id="zone.technician-area", label="event-designated TECHNICIAN area near the FIELD",
                   sources=(SRC["G401"], SRC["G421"], SEC["5"]), form=ZoneForm.VOLUME, belongs=SH, copies=NS, top=NS,
                   tape=NS, part_of=(), term=Blank.NOT_STATED)
Z_QUEUE_AREA = Zone(id="zone.queue-area", label="queue area", sources=(SEC["5"],), form=ZoneForm.VOLUME, belongs=SH,
                    copies=NS, top=NS, tape=NS, part_of=(), term=Blank.NOT_STATED)
Z_MEDIA_AREA = Zone(id="zone.team-media-area", label="team media area (when available)", sources=(SEC["5"],),
                    form=ZoneForm.VOLUME, belongs=SH, copies=NS, top=NS, tape=NS, part_of=(), term=Blank.NOT_STATED)
T_CONTROL_EQUIP = thing("thing.arena-control-equipment", "all equipment needed for FIELD control, ROBOT control, and "
                        "scorekeeping", (SEC["5"],), FS, SH, NS, term=Blank.NOT_STATED)
T_ARENA = thing("thing.arena", "ARENA", (SEC["5"], GLO["ARENA"], SRC["G103"]), GR, SH, NA,
                members=(T_FIELD, FUEL, Z_QUEUE_AREA, Z_MEDIA_AREA, Z_TECH_AREA, T_CONTROL_EQUIP), term="ARENA",
                ordered_by=(SEC["5"],))
ACH_ARENA_DEFORMED = ach("ach.arena-element-deformed", "ARENA element not returning to its original shape without human intervention",
                         (SRC["G103"],), Actor.ELEMENT, OBS(nature=EVENT, judged_by=OFF, involves=(T_ARENA,)))
ACH_ARENA_DAMAGED = ach("ach.arena-element-damaged", "ARENA element damaged", (SRC["G103"],), Actor.ELEMENT,
                        OBS(nature=EVENT, judged_by=OFF, involves=(T_ARENA,)))
# READING: G103 box "Walking over the BUMP is not considered climbing on": a situation of the person, a state of its
# own (standing on a BUMP), held False in G103-A's conditions (`patterns exception`).
ACH_WALKING_BUMP = ach("ach.walking-over-bump", "walking over the BUMP", (SRC["G103"],), Actor.PERSON,
                       OBS(nature=STATE, judged_by=OFF, conditions=(
                           touches(T_TEAM_MEMBER, (anyc(T_BUMP),), support=Support.SOME),)))
G103_A = req("req.g103-a", "climbing on or inside ARENA elements", (SRC["G103"],), T_TEAM_MEMBER, MUST_NOT,
             when=(ALWAYS,), conditions=(touches(T_TEAM_MEMBER, (T_ARENA,)), holds(ACH_WALKING_BUMP, False)),
             consequences=WARN_THEN_YELLOW)
G103_B = req("req.g103-b", "hanging from ARENA elements", (SRC["G103"],), T_TEAM_MEMBER, MUST_NOT, when=(ALWAYS,),
             demands=(touches(T_TEAM_MEMBER, (T_ARENA,), support=Support.HANGING),), consequences=WARN_THEN_YELLOW)
G103_C = req("req.g103-c", "manipulating ARENA elements so they do not return to shape", (SRC["G103"],), T_TEAM_MEMBER,
             MUST_NOT, when=(ALWAYS,), demands=(Causes(change=ACH_ARENA_DEFORMED, within=(), prevents=False),),
             consequences=WARN_THEN_YELLOW)
G103_D = req("req.g103-d", "damaging ARENA elements", (SRC["G103"],), T_TEAM_MEMBER, MUST_NOT, when=(ALWAYS,),
             demands=(Causes(change=ACH_ARENA_DAMAGED, within=(), prevents=False),), consequences=WARN_THEN_YELLOW)

# G104: the connection and express permission are observations of officials.
# The field position is computed from the robot's reported body.
ACH_EXTERNAL_CONNECTION = ach("ach.robot-external-power-or-control",
                              "external wired or wireless connection powers or controls robot elements",
                              (SRC["G104"],), Actor.ROBOT, OBS(nature=STATE, judged_by=OFF))
ACH_TETHER_PERMISSION = ach("ach.robot-tether-permitted", "express FTA or referee permission to tether",
                            (SRC["G104"],), Actor.ROBOT, OBS(nature=STATE, judged_by=OFF))
ACH_TETHERED = ach("ach.robot-tethered-on-field", "ROBOT tethered while on the FIELD", (SRC["G104"],), Actor.ROBOT,
                   OBS(nature=STATE, judged_by=OFF, conditions=(
                       holds(ACH_EXTERNAL_CONNECTION), in_zone(T_ROBOT, ZoneTest.PARTLY_IN, (Z_FIELD,)))))
ACH_UNPERMITTED_TETHER = ach("ach.robot-tethered-without-permission", "ROBOT tethered on the FIELD without permission",
                             (SRC["G104"],), Actor.ROBOT, OBS(nature=STATE, judged_by=OFF, conditions=(
                                 holds(ACH_TETHERED), holds(ACH_TETHER_PERMISSION, False))))
G104 = req("req.g104", "Teams may not enable their ROBOTS on the FIELD", (SRC["G104"],), T_TEAM_MEMBER, MUST_NOT,
           demands=(Causes(change=anyc(ACH_UNPERMITTED_TETHER), within=(), prevents=False),), when=(MATCH_START, AFTER),
           allowance=(PERMITTED,), consequences=WARN_THEN_YELLOW)

# ---- 7.2 Conduct (in scope: G202, G206, G209, G210, G211)
G202 = req("req.g202", "Don't bang on the glass", (SRC["G202"],), T_TEAM_MEMBER, MUST_NOT, when=(ALWAYS,),
           conditions=(touches(T_TEAM_MEMBER, (anyc(T_DS_WINDOW),)),), consequences=WARN_THEN_YELLOW)
# READING: G206 binds "a team or ALLIANCE": the team acts through its members (the DRIVE TEAM GROUPING); the
# collusion is judged. "the ALLIANCE is ineligible for the BONUS RPs" (Table 6-6: "This overrides any RP awarded
# through normal MATCH play or other rule violations"): a Cancel of the three BONUS RP achievements, whole match.
G206 = req("req.g206", "Don't violate rules for RPs", (SRC["G206"], TAB["Table 6-6"]), T_TEAM_MEMBER, MUST_NOT,
           consequences=(tier(give(PEN_YELLOW)),
                         tier(Cancel(achievements=BONUS_RP, whom=Whom.VIOLATING_ALLIANCE, which=CancelScope.WHOLE_MATCH),
                              combine=ADD)))
T_ROBOT_PART = thing("thing.robot-part", "a part of the ROBOT", (SRC["G209"],), ThingKind.ROBOT_PART, ER, NA, (T_ROBOT,))
ACH_PART_OFF = ach("ach.robot-part-detached", "part detached from its ROBOT", (SRC["G209"],), Actor.PART,
                   OBS(nature=STATE, judged_by=OFF, involves=(T_ROBOT_PART,),
                       conditions=(touches(T_ROBOT_PART, (T_ROBOT,), touching=False),)))
G209 = req("req.g209", "Keep your ROBOT together", (SRC["G209"],), T_ROBOT, MUST_NOT,
           demands=(Causes(change=own(ACH_PART_OFF), within=(Z_FIELD,), prevents=False),), allowance=(UNINTENDED,),
           consequences=(tier(give(PEN_RED)),))
G210 = req("req.g210", "Don't expect to gain by doing others harm", (SRC["G210"],), T_ROBOT, MUST_NOT, involves=(opp(T_ROBOT),),
           consequences=(tier(give(PEN_MAJOR)), tier(give(PEN_YELLOW), if_any=(REPEATED,), combine=ADD),
                         tier(Waive(rules=()), combine=ADD)))
# G211: egregious robot actions or team member behaviour (judged), and a card for any rule (CostOnRules).
G211_ROBOT = req("req.g211-robot", "Egregious ROBOT actions", (SRC["G211"],), T_ROBOT, MUST_NOT,
                 consequences=(tier(give(PEN_YELLOW), choice=True), tier(give(PEN_RED), choice=True)))
G211_PEOPLE = req("req.g211-team-member", "Egregious team member behavior", (SRC["G211"],), T_TEAM_MEMBER, MUST_NOT,
                  when=(ALWAYS,), consequences=(tier(give(PEN_YELLOW), choice=True), tier(give(PEN_RED), choice=True)))
G211_ANY = CostOnRules(id="cost.g211-any-rule", label="YELLOW or RED CARD for egregious or subsequent violations of any rule",
                       sources=(SRC["G211"],), rules=(), consequences=(
                           tier(give(PEN_YELLOW), if_any=(EGREGIOUS, LATER), combine=ADD, choice=True),
                           tier(give(PEN_RED), if_any=(EGREGIOUS,), combine=ADD, choice=True)))

# ---- 7.3 Pre-MATCH (in scope: G302, G303)
T_MATCH_ITEM = thing("thing.match-item", "item used during a MATCH", (SRC["G302"],), ThingKind.TEAM_EQUIPMENT, ET, NA)
T_APPAREL = thing("thing.ppe-or-apparel", "PPE or reasonable decorative apparel", (SRC["G302"],), ThingKind.TEAM_EQUIPMENT,
                  ET, NA)
T_MEDICAL = thing("thing.medically-required-equipment", "medically required equipment", (SRC["G302"],),
                  ThingKind.TEAM_EQUIPMENT, ET, NA)
T_MATCH_ITEMS = thing("thing.match-items", "items used during a MATCH", (SRC["G302"],), GR, ET, NA,
                      members=(T_MATCH_ITEM, T_CONSOLE, T_APPAREL, T_MEDICAL))
T_TALL_PERSON = thing("thing.individual-above-78in", "individual above 78.0in", (SRC["G302"],), PERSON, ET, NA,
                      (T_COACH, T_TECHNICIAN, T_DRIVER, T_HUMAN_PLAYER))
D_TALL_PERSON = dim("dim.individual-above-78in", "individual above 78.0in", (SRC["G302"],), T_TALL_PERSON, Measure.HEIGHT,
                    Band(nominal=NS, least=L(78.0), most=NS, exactness=Exactness.EXACT))
ACH_APPAREL_TALL = ach("ach.apparel-worn-by-tall-individual", "PPE or apparel worn by an individual above 78.0in",
                       (SRC["G302"],), Actor.PART, OBS(nature=STATE, judged_by=OFF, involves=(T_APPAREL,),
                                                      conditions=(touches(T_APPAREL, (own(T_TALL_PERSON),)),)))
G302_COST = (tier(give(PEN_HELD), at=(MATCH_START,)), tier(give(PEN_YELLOW), at=PLAY))
# READING: G302's first sentence is a demand met any of three ways (fits on the shelf, worn or held, an
# accommodation): a Requirement with no demands, the ways in the quote (`patterns either`).
G302 = req("req.g302", "Limit what you use during a MATCH", (SRC["G302"],), T_MATCH_ITEMS, MUST,
           involves=(own(T_DS_SHELF), own(T_DRIVE_TEAM)), when=(MATCH_START,) + PLAY, consequences=G302_COST)
G302_A = req("req.g302-a", "equipment employed so as to introduce a safety hazard", (SRC["G302"],), T_MATCH_ITEMS, MUST_NOT,
             when=(MATCH_START,) + PLAY, consequences=G302_COST)
# READING: G302's exception prints "78.0in (1.91m)" where item B prints "78.0in (1.981m)": the metric conversion in
# the exception is a misprint; the imperial value governs (1.6), so 78.0in.
G302_B = limit("limit.g302-b", "equipment extends more than 78.0in above the floor", (SRC["G302"],), T_MATCH_ITEMS,
               Measure.TOP_ABOVE, most=L(78.0), reference=Datum.FLAT_FLOOR, excludes=(own(ACH_APPAREL_TALL),),
               when=(MATCH_START,) + PLAY, judged_by=OFF, allowance=(MOMENTARY,), consequences=G302_COST)
G302_C = req("req.g302-c", "equipment communicating with anything or anyone outside the ARENA", (SRC["G302"],),
             T_MATCH_ITEMS, MUST_NOT, excludes=(own(T_MEDICAL),), when=(MATCH_START,) + PLAY, consequences=G302_COST)
G302_D = req("req.g302-d", "equipment blocking visibility for FIELD STAFF or audience", (SRC["G302"],), T_MATCH_ITEMS,
             MUST_NOT, when=(MATCH_START,) + PLAY, consequences=G302_COST)
G302_E = req("req.g302-e", "equipment jamming or interfering with remote sensing", (SRC["G302"],), T_MATCH_ITEMS, MUST_NOT,
             when=(MATCH_START,) + PLAY, consequences=G302_COST)

# G303 MATCH-start requirements. Violation: held if a quick remedy, else DISABLED (re-inspection: the event's).
G303_COST = (tier(give(PEN_HELD), at=(MATCH_START,)),
             tier(give(PEN_DISABLED), if_any=(Trigger.NOT_QUICK_FIX,), at=(MATCH_START,)))
Z_ROBOT_LINE = Zone(id="zone.robot-starting-line", label="ROBOT STARTING LINE (the space over its tape)",
                    sources=(SRC["G303"], SEC["5.3"]), form=ZoneForm.VOLUME, belongs=EA, copies=Count(1),
                    top=Unbounded.UNBOUNDED, tape=Tape.INCLUDED, part_of=(T_ROBOT_LINE,), term="ROBOT STARTING LINE")
G303_A = req("req.g303-a", "ROBOT poses a hazard at MATCH start", (SRC["G303"],), T_ROBOT, MUST_NOT, when=(MATCH_START,),
             consequences=G303_COST)
# READING (amended, B2): G303 D and E are one MUST whose demands hold together, the ROBOT's placement at MATCH start:
# "A ROBOT must meet all following MATCH-start requirements: ... D. its BUMPERS overlap their ROBOT STARTING LINE, E.
# it's not contacting the BUMP," (7.3, l.1898-1910, p. 63). One row (req.g303-d) with both demands; req.g303-e, E
# alone as a MUST_NOT, is removed (ids are never reused).
G303_D = req("req.g303-d", "BUMPERS overlap their ROBOT STARTING LINE, not contacting the BUMP", (SRC["G303"],), T_ROBOT,
             MUST, when=(MATCH_START,), demands=(in_zone(T_BUMPERS, ZoneTest.PARTLY_IN, (own(Z_ROBOT_LINE),)),
                                                 touches(T_ROBOT, (anyc(T_BUMP),), touching=False)),
             consequences=G303_COST)
ACH_TEAM_ITEM_ON_FIELD = ach("ach.team-item-on-field", "team-provided item on the FIELD", (SRC["G303"],), Actor.PART,
                             OBS(nature=STATE, judged_by=OFF, involves=(T_MATCH_ITEMS,),
                                 conditions=(in_zone(T_MATCH_ITEMS, ZoneTest.PARTLY_IN, (Z_FIELD,)),)))
G303_F = limit("limit.g303-f", "only the ROBOT left on the FIELD", (SRC["G303"],), ACH_TEAM_ITEM_ON_FIELD, Measure.COUNT,
               most=Count(0), per=(Per.EACH_TEAM,), when=(MATCH_START,), judged_by=OFF, consequences=G303_COST)
# G303-G: three acts, each forbidden: attached to and entangled with are judged (the contact they need is a
# condition); suspended from is support from above.
G303_G1 = req("req.g303-g-attached", "attached to a FIELD element at MATCH start", (SRC["G303"],), T_ROBOT, MUST_NOT,
              when=(MATCH_START,), conditions=(touches(T_ROBOT, (T_FIELD_ELEMENTS,)),), consequences=G303_COST)
G303_G2 = req("req.g303-g-entangled", "entangled with a FIELD element at MATCH start", (SRC["G303"],), T_ROBOT, MUST_NOT,
              when=(MATCH_START,), conditions=(touches(T_ROBOT, (T_FIELD_ELEMENTS,)),), consequences=G303_COST)
G303_G3 = req("req.g303-g-suspended", "suspended from a FIELD element at MATCH start", (SRC["G303"],), T_ROBOT, MUST_NOT,
              when=(MATCH_START,), demands=(touches(T_ROBOT, (T_FIELD_ELEMENTS,), support=Support.HANGING),),
              consequences=G303_COST)
# G303-I and 6.3.4-C: FUEL "fully supported by the ROBOT" (fully and solely supports): a piece state of that robot.
ACH_FUEL_ON_ROBOT = ach("ach.fuel-fully-supported-by-robot", "FUEL fully and solely supported by that ROBOT",
                        (SRC["G303"], SEC["6.3.4"]), Actor.PIECE,
                        OBS(nature=STATE, judged_by=OFF, involves=(FUEL,),
                            conditions=(touches(FUEL, (T_ROBOT,), support=Support.ALL),)), term=Blank.NOT_STATED)
G303_I = limit("limit.g303-i", "supports not more than 8 FUEL at MATCH start", (SRC["G303"], SEC["6.3.4"]),
               ACH_FUEL_ON_ROBOT, Measure.COUNT, most=Count(8), per=(Per.EACH_ROBOT,), when=(MATCH_START,), judged_by=OFF,
               consequences=G303_COST)

# ---- 7.4.1 AUTO ("Rules in this section apply only during the AUTO period")
AUTO_SRC = (SEC["7.4.1"],)
Z_BEHIND_HSL = Zone(id="zone.behind-human-starting-line", label="ALLIANCE AREA behind the HUMAN STARTING LINE",
                    sources=(SRC["G401"],), form=ZoneForm.VOLUME, belongs=EA, copies=Count(1),
                    top=Unbounded.UNBOUNDED, tape=NS, part_of=(Z_ALLIANCE_AREA,), term=Blank.NOT_STATED)
Z_FRONT_HSL = Zone(id="zone.front-of-human-starting-line", label="in front of the HUMAN STARTING LINE", sources=(SRC["G401"],),
                   form=ZoneForm.VOLUME, belongs=EA, copies=Count(1), top=Unbounded.UNBOUNDED, tape=NS, part_of=(),
                      term=Blank.NOT_STATED)
# READING: 6.3.1 stages HUMAN PLAYERS in their OUTPOST AREAS or behind the HUMAN STARTING LINE, DRIVERS and DRIVE
# COACHES behind it, TECHNICIANS in the event-designated area. "Remain in their staged areas" binds where each
# started (`patterns started`): a person state per area, decided at the MATCH start.
ACH_STAGED_OA = ach("ach.staged-in-outpost-area", "staged in its OUTPOST AREA", (SRC["G401"],), Actor.PERSON,
                    OBS(nature=STATE, judged_by=OFF, decided_at=Instant(0),
                        conditions=(in_zone(T_DRIVE_TEAM, ZoneTest.ENTIRELY_IN, (own(Z_OUTPOST_AREA),)),)))
ACH_STAGED_HSL = ach("ach.staged-behind-human-starting-line", "staged behind the HUMAN STARTING LINE", (SRC["G401"],),
                     Actor.PERSON, OBS(nature=STATE, judged_by=OFF, decided_at=Instant(0),
                                       conditions=(in_zone(T_DRIVE_TEAM, ZoneTest.ENTIRELY_IN, (own(Z_BEHIND_HSL),)),)))
ACH_STAGED_TECH = ach("ach.staged-in-technician-area", "staged in the TECHNICIAN area", (SRC["G401"],), Actor.PERSON,
                      OBS(nature=STATE, judged_by=OFF, decided_at=Instant(0),
                          conditions=(in_zone(T_DRIVE_TEAM, ZoneTest.ENTIRELY_IN, (Z_TECH_AREA,)),)))
MINOR_ONCE = (tier(give(PEN_MINOR)),)
# READING: a HUMAN PLAYER staged in the OUTPOST AREA works the CHUTE DOOR of the OUTPOST that bounds the area: the
# OUTPOST is left out with the area. For people staged behind the HUMAN STARTING LINE the first sentence is the
# second one (the box: extending across the line without contact is no violation): one row.
G401_OA = req("req.g401-outpost-area", "remain in the OUTPOST AREA (AUTO)", (SRC["G401"],) + AUTO_SRC, T_DRIVE_TEAM, MUST_NOT,
              when=(P_AUTO,), conditions=(holds(ACH_STAGED_OA),),
              demands=(touches(T_DRIVE_TEAM, (), excludes=(own(Z_OUTPOST_AREA), own(T_OUTPOST))),),
              allowance=(SAFETY, PERMITTED), consequences=MINOR_ONCE)
G401_TECH = req("req.g401-technician-area", "remain in the TECHNICIAN area (AUTO)", (SRC["G401"],) + AUTO_SRC, T_DRIVE_TEAM,
                MUST_NOT, when=(P_AUTO,), conditions=(holds(ACH_STAGED_TECH),),
                demands=(touches(T_DRIVE_TEAM, (), excludes=(Z_TECH_AREA,)),), allowance=(SAFETY, PERMITTED),
                consequences=MINOR_ONCE)
G401_HSL = req("req.g401-human-starting-line", "Behind the lines (AUTO)", (SRC["G401"],) + AUTO_SRC, T_DRIVE_TEAM, MUST_NOT,
               when=(P_AUTO,), conditions=(holds(ACH_STAGED_HSL),),
               demands=(touches(T_DRIVE_TEAM, (), excludes=(own(T_ESTOP), own(T_ASTOP)), within=(own(Z_FRONT_HSL),)),),
               allowance=(SAFETY, PERMITTED), consequences=MINOR_ONCE)

# G425's ways FUEL is introduced to the FIELD (written here: G402 names them as its exception).
T_FIELD_STAFF = thing("thing.field-staff", "FIELD STAFF", (SEC["6.8"], GLO["FIELD STAFF"]), PERSON, SH, NA,
                      term="FIELD STAFF")
RT_CHUTE = Route(id="route.g425-a-chute", label="through the CHUTE", sources=(SRC["G425"], SRC["G402"]), pieces=(FUEL,),
                 from_place=own(T_CHUTE), to_place=Z_FIELD, through=(own(T_CHUTE_OPENING),), moved_by=T_DRIVERS_HP,
                 during=PLAY, takes=NS)
RT_BOTTOM = Route(id="route.g425-b-bottom-opening", label="through the bottom opening in the OUTPOST",
                  sources=(SRC["G425"], SRC["G402"]), pieces=(FUEL,), from_place=own(T_CORRAL), to_place=Z_FIELD,
                  through=(own(T_OUTPOST_LOW),), moved_by=T_DRIVERS_HP, during=PLAY, takes=NS)
RT_OVER_WALL = Route(id="route.g425-c-over-alliance-wall", label="thrown over the top of the ALLIANCE WALL from the OUTPOST AREA",
                     sources=(SRC["G425"], SRC["G402"]), pieces=(FUEL,), from_place=own(Z_OUTPOST_AREA), to_place=Z_FIELD,
                     through=(own(T_ALLIANCE_WALL),), moved_by=T_DRIVERS_HP, during=PLAY, takes=NS)
FUEL_ROUTES = (RT_CHUTE, RT_BOTTOM, RT_OVER_WALL)
G402 = req("req.g402", "Let the ROBOT do its thing (AUTO)", (SRC["G402"],) + AUTO_SRC, T_DRIVE_TEAM, MUST_NOT, when=(P_AUTO,),
           demands=(touches(T_DRIVE_TEAM, (anyc(T_ROBOT), anyc(T_CONSOLE)), via=(FUEL,)),),
           excludes=FUEL_ROUTES + (own(T_ESTOP), own(T_ASTOP)), allowance=(SAFETY,),
           consequences=(tier(give(PEN_MINOR), give(PEN_YELLOW)),))
# G403: "completely across when their BUMPERS are completely across the CENTER LINE".
# READING: the far side of the CENTER LINE leaves the line's tape out (BUMPERS over the tape are not yet across).
Z_HALF = Zone(id="zone.robot-starting-line-side-of-center-line", label="side of the CENTER LINE of its ROBOT STARTING LINE",
              sources=(SRC["G403"],), form=ZoneForm.VOLUME, belongs=EA, copies=Count(1), top=Unbounded.UNBOUNDED,
              tape=Tape.EXCLUDED, part_of=(T_FIELD,), term=Blank.NOT_STATED)
ACH_ACROSS = ach("ach.completely-across-center-line", "completely across the CENTER LINE", (SRC["G403"],), Actor.ROBOT,
                 OBS(nature=STATE, judged_by=OFF, conditions=(in_zone(T_BUMPERS, ZoneTest.ENTIRELY_IN, (opp(Z_HALF),)),)))
G403 = req("req.g403", "Limited AUTO opponent interaction", (SRC["G403"],) + AUTO_SRC, T_ROBOT, MUST_NOT, when=(P_AUTO,),
           demands=(holds(ACH_ACROSS),), consequences=(tier(give(PEN_MAJOR)),))
G403_CONTACT = req("req.g403-contact", "contact with an opponent ROBOT while completely across (AUTO)",
                   (SRC["G403"],) + AUTO_SRC, T_ROBOT, MUST_NOT, when=(P_AUTO,), conditions=(holds(ACH_ACROSS),),
                   demands=(touches(T_ROBOT, (opp(T_ROBOT),)),), consequences=(tier(give(PEN_MAJOR)),))

# ---- 7.4.2 SCORING ELEMENTS
G404 = req("req.g404", "ROBOTS: use SCORING ELEMENTS as directed", (SRC["G404"],), T_ROBOT, MUST_NOT,
           involves=(FUEL, T_FIELD_ELEMENTS), consequences=(tier(give(PEN_MAJOR)),))
Z_OUTSIDE = Zone(id="zone.outside-field", label="the space outside the FIELD", sources=(SRC["G405"], SRC["G409"], SEC["6.8"]),
                 form=ZoneForm.VOLUME, belongs=SH, copies=Count(1), top=NS, tape=NA, part_of=(), term=Blank.NOT_STATED)
Z_CORRAL = Zone(id="zone.corral", label="inside the CORRAL", sources=(SRC["G409"], SEC["5.9.2"], SRC["G405"]), form=ZoneForm.VOLUME,
                belongs=EA, copies=Count(1), top=NS, tape=NA, part_of=(T_CORRAL,), term=Blank.NOT_STATED)
Z_CHUTE = Zone(id="zone.chute", label="inside the CHUTE", sources=(SRC["G409"], SEC["5.9.2"]), form=ZoneForm.VOLUME,
               belongs=EA, copies=Count(1), top=NS, tape=NA, part_of=(T_CHUTE,), term=Blank.NOT_STATED)
# READING: FUEL leaving the FIELD "other than through the opening at the base of the OUTPOST" (G405, 6.8): through
# that opening FUEL goes into the CORRAL, so the state is FUEL outside the FIELD and not in a CORRAL.
ACH_FUEL_OUT = ach("ach.fuel-left-field", "FUEL left the FIELD, not into a CORRAL", (SRC["G405"], SEC["6.8"]), Actor.PIECE,
                   OBS(nature=EVENT, judged_by=OFF, involves=(FUEL,), conditions=(
                       in_zone(FUEL, ZoneTest.ENTIRELY_IN, (Z_OUTSIDE,)), in_zone(FUEL, ZoneTest.NOT_IN, (anyc(Z_CORRAL),)))))
RT_RETURN = Route(id="route.fuel-returned-by-field-staff", label="FUEL that left the FIELD placed back by FIELD STAFF",
                  sources=(SEC["6.8"],), pieces=(ACH_FUEL_OUT,), from_place=Z_OUTSIDE, to_place=Z_FIELD, through=(),
                  moved_by=T_FIELD_STAFF, during=PLAY, takes=NS)
# READING (amended, WP4): 5.4 "Each HUB has a set of exits that randomly distributes FUEL into the NEUTRAL ZONE" and
# "FUEL processed through the HUB are distributed into the NEUTRAL ZONE via one of four exits": a way the field moves
# FUEL, from the HUB through its exits (no defined term: thing.hub-exit) to the NEUTRAL ZONE, moved by the HUB.
RT_HUB_EXITS = Route(id="route.hub-exits", label="FUEL processed through the HUB, distributed into the NEUTRAL ZONE",
                     sources=(SEC["5.4"],), pieces=(FUEL,), from_place=own(T_HUB), to_place=Z_NEUTRAL,
                     through=(own(T_HUB_EXIT),), moved_by=T_HUB, during=PLAY, takes=NS)
# READING (amended, WP4): 5.9.2 "At the base of the OUTPOST is an opening ... where ROBOTS can push FUEL into the
# CORRAL" (the OUTPOST: where "ROBOTS can deliver FUEL to their HUMAN PLAYERS", so their own), and G405 excepts "through
# the opening at the base of the OUTPOST" from ejecting FUEL: a way the ROBOT moves FUEL from the FIELD to its CORRAL.
RT_ROBOT_CORRAL = Route(id="route.robot-to-corral", label="FUEL pushed by a ROBOT into the CORRAL",
                        sources=(SEC["5.9.2"], SRC["G405"]), pieces=(FUEL,), from_place=Z_FIELD, to_place=own(T_CORRAL),
                        through=(own(T_OUTPOST_LOW),), moved_by=T_ROBOT, during=PLAY, takes=NS)
G405 = req("req.g405", "Keep SCORING ELEMENTS in bounds", (SRC["G405"], SEC["6.8"]), T_ROBOT, MUST_NOT,
           demands=(Causes(change=ACH_FUEL_OUT, within=(), prevents=False),), allowance=(UNINTENDED,),
           consequences=(tier(give(PEN_MINOR)), tier(give(PEN_MAJOR), if_any=(REPEATED,))))
ACH_FUEL_DAMAGED = ach("ach.fuel-damaged", "FUEL damaged", (SRC["G406"],), Actor.PIECE,
                       OBS(nature=EVENT, judged_by=OFF, involves=(FUEL,)))
# READING: G406 "VERBAL WARNING. MAJOR FOUL if REPEATED in any subsequent MATCHES": the foul named alone replaces the
# warning (LATER_MATCH: only an earlier match's violation counts); "If via a ROBOT": one row per actor, the robot's
# row alone has the DISABLED tier ("the Head REFEREE determines that further damage is likely": words).
G406_COST = (tier(give(PEN_VERBAL)), tier(give(PEN_MAJOR), if_any=(Trigger.LATER_MATCH,)))
G406_ROBOT = req("req.g406-robot", "Don't abuse SCORING ELEMENTS (ROBOT)", (SRC["G406"],), T_ROBOT, MUST_NOT,
                 demands=(Causes(change=ACH_FUEL_DAMAGED, within=(), prevents=False),),
                 consequences=G406_COST + (tier(give(PEN_DISABLED), if_any=(Trigger.OTHER_STATED,), combine=ADD,
                                                stated="the Head REFEREE determines that further damage is likely to occur"),))
G406_HP = req("req.g406-human-player", "Don't abuse SCORING ELEMENTS (HUMAN PLAYER)", (SRC["G406"],), T_HUMAN_PLAYER, MUST_NOT,
              demands=(Causes(change=ACH_FUEL_DAMAGED, within=(), prevents=False),), consequences=G406_COST)
G407 = req("req.g407", "Only score while in your ALLIANCE ZONE", (SRC["G407"],), T_ROBOT, MUST_NOT,
           conditions=(in_zone(T_BUMPERS, ZoneTest.NOT_IN, (own(Z_ALLIANCE_ZONE),)),),
           demands=(Causes(change=own(ACH_FUEL), within=(), prevents=False),), consequences=(tier(give(PEN_MAJOR)),))
# G408: CONTROL (G408, glossary): "fully supported by or stuck in, on, or under the ROBOT": one AnyOf, the typed
# case typed (support ALL), the judged case a judged state needing contact (`patterns alternatives`).
ACH_STUCK = ach("ach.fuel-stuck-in-robot", "FUEL stuck in, on, or under that ROBOT", (SRC["G408"], GLO["CONTROL"]),
                Actor.PIECE, OBS(nature=STATE, judged_by=OFF, involves=(FUEL,), conditions=(touches(FUEL, (T_ROBOT,)),)))
ACH_CONTROLLED = ach("ach.fuel-controlled", "FUEL CONTROLLED by that ROBOT", (SRC["G408"], GLO["CONTROL"]), Actor.PIECE,
                     OBS(nature=STATE, judged_by=OFF, involves=(FUEL,), conditions=(AnyOf(cases=(
                         touches(FUEL, (T_ROBOT,), support=Support.ALL), holds(ACH_STUCK))),)))
# "FUEL released by the HUB unless and until that FUEL contacts anything else besides that ROBOT or FUEL CONTROLLED by
# that ROBOT": a piece state ended for good at that contact (`patterns until`).
# READING: the HUB it leaves through its exits is not "anything else" (the FUEL is being released by it).
ACH_RELEASED = ach("ach.fuel-released-by-hub", "FUEL released by the HUB, not yet in other contact", (SRC["G408"],),
                   Actor.PIECE, OBS(nature=STATE, judged_by=OFF, involves=(FUEL,),
                                    begun_by=(touches(FUEL, (anyc(T_HUB_EXIT),)),),
                                    ended_by=(touches(FUEL, (), excludes=(T_ROBOT, ACH_CONTROLLED, anyc(T_HUB))),)))
ACH_CAUGHT = ach("ach.released-fuel-controlled", "released FUEL CONTROLLED by that ROBOT", (SRC["G408"],), Actor.PIECE,
                 OBS(nature=STATE, judged_by=OFF, involves=(FUEL,), conditions=(holds(ACH_RELEASED), holds(ACH_CONTROLLED))))
G408_COST = (tier(give(PEN_MINOR)), tier(give(PEN_MAJOR), give(PEN_VERBAL), if_any=(Trigger.GAINS_ADVANTAGE,)),
             tier(give(PEN_MAJOR), give(PEN_YELLOW), if_any=(AllOf(parts=(Trigger.GAINS_ADVANTAGE, LATER)),)))
# READING: "greater than MOMENTARY CONTROL" (MOMENTARY: fewer than about 3 s): control of released FUEL lasting 3 s
# or more breaks it; "per instance and not per FUEL CONTROLLED": one violation per catch.
# READING: "Violations of this rule are per instance and not per FUEL CONTROLLED ... Any time flow of FUEL into the robot
# has stopped would be considered a separate instance": the time is the robot's (a robot state while it controls any
# released FUEL, `patterns longer than momentarily`), not each FUEL's.
ACH_CATCHING = ach("ach.robot-controlling-released-fuel", "CONTROLLING FUEL released by the HUB", (SRC["G408"],), Actor.ROBOT,
                   OBS(nature=STATE, judged_by=OFF, conditions=(
                       Measured(subject=ACH_CAUGHT, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,),
                                least=Count(1), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED),)))
G408_A = limit("limit.g408-a", "Don't catch FUEL: greater than MOMENTARY CONTROL", (SRC["G408"], SEC["6.8"]), ACH_CATCHING,
               Measure.DURATION, most=Duration(3), edges=Edges.BREAKS, when=PLAY, judged_by=OFF, consequences=G408_COST)
G408_B = req("req.g408-b", "Don't catch FUEL: push or redirect released FUEL", (SRC["G408"],), T_ROBOT, MUST_NOT,
             conditions=(touches(T_ROBOT, (ACH_RELEASED,)),), consequences=G408_COST)

# ---- 7.4.3 ROBOT
# BUMPER parts (R402) the play rules name first, the ROBOT PERIMETER (R101) and the BUMPER ZONE (R405).
T_BUMPER_SEGMENT = thing("thing.bumper-segment", "BUMPER segment", (SRC["G409"], SRC["R401"]), ThingKind.ROBOT_PART, ER, NA,
                         (T_BUMPERS,))
T_BUMPER_PADDING = thing("thing.bumper-padding", "BUMPER padding", (SRC["R402"], SRC["R405"]), ThingKind.ROBOT_PART, ER, NA,
                         (T_BUMPERS,), term=Blank.NOT_STATED)
T_BUMPER_BACKING = thing("thing.bumper-backing", "BUMPER backing", (SRC["R402"], SRC["G415"]), ThingKind.ROBOT_PART, ER, NA,
                         (T_BUMPERS,))
T_BUMPER_MOUNT = thing("thing.bumper-fastening-system", "BUMPER fastening system (mounting)", (SRC["R402"], SRC["G415"]),
                       ThingKind.ROBOT_PART, ER, NA, (T_BUMPERS,))
# READING (amended): roles: PERIMETER (the outline R104 bounds and R102, R105 measure from).
T_PERIMETER = thing("thing.robot-perimeter", "ROBOT PERIMETER", (SRC["R101"], GLO["ROBOT PERIMETER"], SRC["G409"]),
                    ThingKind.ROBOT_PART, ER, 1, (T_ROBOT_NO_BUMPERS,),
                    term="ROBOT PERIMETER", roles=(PartRole.PERIMETER,))
T_PERIMETER_CORNER = thing("thing.robot-perimeter-corner", "corner of the ROBOT PERIMETER", (SRC["G409"], SRC["R401"]),
                           ThingKind.ROBOT_PART, ER, NA, (T_PERIMETER,))
Z_BUMPER_ZONE = Zone(id="zone.bumper-zone", label="BUMPER ZONE", sources=(SRC["R405"], GLO["BUMPER ZONE"], SRC["G409"]),
                     form=ZoneForm.VOLUME, belongs=ER, copies=Count(1), top=L(5.75), tape=NA, part_of=(T_ROBOT,),
                        term="BUMPER ZONE")
# READING (amended, B2): NOMINAL. R405 states the 2.5in in section 8.4, which says "All dimensions specified in this
# section are nominal and will be measured during inspection with a tolerance of 0.25in (0.63cm) unless otherwise
# specified." (l.2684, p. 85).
D_BUMPER_ZONE = Dimension(id="dim.bumper-zone-bottom", label="BUMPER ZONE from 2.5in",
                          sources=(SRC["R405"], GLO["BUMPER ZONE"], SEC["8.4"]), of=Z_BUMPER_ZONE,
                          measure=Measure.BOTTOM_ABOVE,
                          value=Band(nominal=L(2.5), least=NS, most=NS, exactness=Exactness.NOMINAL),
                          reference=Datum.FLAT_FLOOR)
DISABLED_ONLY = (tier(give(PEN_DISABLED)),)
G409_A1 = req("req.g409-a", "ROBOT or what it CONTROLS contacts anything outside the FIELD or CORRAL", (SRC["G409"],), T_ROBOT,
              MUST_NOT, demands=(touches(T_ROBOT, (), via=(ACH_CONTROLLED,), within=(Z_OUTSIDE,),
                                         excludes=(anyc(Z_CORRAL), anyc(Z_CHUTE))),), when=PLAY, consequences=DISABLED_ONLY)
G409_A2 = req("req.g409-a-chute", "contact inside the CHUTE longer than MOMENTARY", (SRC["G409"],), T_ROBOT, MUST_NOT,
              demands=(touches(T_ROBOT, (), via=(ACH_CONTROLLED,), within=(anyc(Z_CHUTE),)),), when=PLAY,
              allowance=(MOMENTARY,), consequences=DISABLED_ONLY)
ACH_SEGMENT_OFF = ach("ach.bumper-segment-detached", "BUMPER segment completely detached", (SRC["G409"],), Actor.PART,
                      OBS(nature=STATE, judged_by=OFF, involves=(T_BUMPER_SEGMENT,),
                          conditions=(touches(T_BUMPER_SEGMENT, (T_ROBOT,), touching=False),)))
G409_B = limit("limit.g409-b", "BUMPERS fail such that a segment completely detaches", (SRC["G409"],), ACH_SEGMENT_OFF,
               Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=PLAY, judged_by=OFF, consequences=DISABLED_ONLY)
ACH_CORNER_EXPOSED = ach("ach.perimeter-corner-exposed", "corner of the ROBOT PERIMETER exposed", (SRC["G409"],), Actor.PART,
                         OBS(nature=STATE, judged_by=OFF, involves=(T_PERIMETER_CORNER,)))
G409_C = limit("limit.g409-c", "a corner of its ROBOT PERIMETER is exposed", (SRC["G409"],), ACH_CORNER_EXPOSED, Measure.COUNT,
               most=Count(0), per=(Per.EACH_ROBOT,), when=PLAY, judged_by=OFF, consequences=DISABLED_ONLY)
ACH_INDETERMINATE = ach("ach.robot-identity-indeterminate", "team number or ALLIANCE color indeterminate", (SRC["G409"],),
                        Actor.ROBOT, OBS(nature=STATE, judged_by=OFF))
G409_D = req("req.g409-d", "team number or ALLIANCE color indeterminate", (SRC["G409"],), T_ROBOT, MUST_NOT, when=PLAY,
             demands=(holds(ACH_INDETERMINATE),), consequences=DISABLED_ONLY)
# G409-E and G410 point at R405 (BUMPER padding backed by backing entirely filling the BUMPER ZONE): the same pair
# of Limits with the play rule's time and cost (`patterns filling`, `patterns lifted`).
_BZ_SRC = (SRC["R405"], GLO["BUMPER ZONE"])
G409_E = (limit("limit.g409-e-bottom", "BUMPERS leave the BUMPER ZONE (bottom)", (SRC["G409"],) + _BZ_SRC, T_BUMPER_PADDING,
                Measure.BOTTOM_ABOVE, most=L(2.5), reference=Datum.FLAT_FLOOR, when=PLAY, judged_by=OFF,
                consequences=(tier(give(PEN_DISABLED), if_any=(REPEATED, Trigger.LONGER_THAN_MOMENTARY)),)),
          limit("limit.g409-e-top", "BUMPERS leave the BUMPER ZONE (top)", (SRC["G409"],) + _BZ_SRC, T_BUMPER_PADDING,
                Measure.TOP_ABOVE, least=L(5.75), reference=Datum.FLAT_FLOOR, when=PLAY, judged_by=OFF,
                consequences=(tier(give(PEN_DISABLED), if_any=(REPEATED, Trigger.LONGER_THAN_MOMENTARY)),)))
G409_F = req("req.g409-f", "operation or design dangerous or unsafe", (SRC["G409"],), T_ROBOT, MUST_NOT, when=PLAY,
             consequences=DISABLED_ONLY)
T_EXTENSION = thing("thing.robot-extension", "ROBOT extension", (SRC["G410"], SRC["R108"]), ThingKind.ROBOT_PART, ER, NA,
                    (T_ROBOT,), term=Blank.NOT_STATED)
_FLOOR_ITEMS = (T_CARPET, anyc(T_BUMP), anyc(T_TOWER_BASE))
G410 = (limit("limit.g410-bottom", "Keep your BUMPERS low (bottom)", (SRC["G410"],) + _BZ_SRC, T_BUMPER_PADDING,
              Measure.BOTTOM_ABOVE, most=L(2.5), reference=Datum.FLAT_FLOOR, when=PLAY, judged_by=OFF,
              conditions=(touches(T_EXTENSION, _FLOOR_ITEMS),), consequences=MINOR_ONCE),
        limit("limit.g410-top", "Keep your BUMPERS low (top)", (SRC["G410"],) + _BZ_SRC, T_BUMPER_PADDING,
              Measure.TOP_ABOVE, least=L(5.75), reference=Datum.FLAT_FLOOR, when=PLAY, judged_by=OFF,
              conditions=(touches(T_EXTENSION, _FLOOR_ITEMS),), consequences=MINOR_ONCE))
ACH_FIELD_DAMAGED = ach("ach.field-element-damaged", "FIELD element damaged", (SRC["G411"],), Actor.ELEMENT,
                        OBS(nature=EVENT, judged_by=OFF, involves=(T_FIELD_ELEMENTS,)))
G411 = req("req.g411", "Don't damage the FIELD", (SRC["G411"],), T_ROBOT, MUST_NOT,
           demands=(Causes(change=ACH_FIELD_DAMAGED, within=(), prevents=False),),
           consequences=(tier(give(PEN_VERBAL)),
                         tier(give(PEN_DISABLED), if_any=(Trigger.OTHER_STATED,), combine=ADD,
                              stated="the Head REFEREE infers that additional damage is likely"),
                         tier(give(PEN_YELLOW), if_any=(LATER,))))
# G412: lettered acts, each forbidden; RUNGS and UPRIGHTS excepted. Grab, grasp, attach, entangle are judged acts
# needing contact (no demand); suspending from is support from above (HANGING).
G412_COST = (tier(give(PEN_MAJOR)), tier(give(PEN_YELLOW), if_any=(REPEATED, Trigger.LONGER_THAN_MOMENTARY), combine=ADD),
             tier(give(PEN_DISABLED), if_any=(Trigger.OTHER_STATED,), combine=ADD,
                  stated="the Head REFEREE infers that damage is likely"))
_G412_TOUCH = touches(T_ROBOT, (T_FIELD_ELEMENTS,), excludes=(anyc(T_RUNGS), anyc(T_UPRIGHT)))
G412 = tuple(req(f"req.g412-{k}", lab, (SRC["G412"],), T_ROBOT, MUST_NOT, conditions=(_G412_TOUCH,),
                 consequences=G412_COST) for k, lab in (("a", "grabbing FIELD elements"), ("b", "grasping FIELD elements"),
                                                        ("c", "attaching to FIELD elements"),
                                                        ("d", "becoming entangled with FIELD elements"))) + (
    req("req.g412-e", "suspending from FIELD elements", (SRC["G412"],), T_ROBOT, MUST_NOT,
        demands=(touches(T_ROBOT, (T_FIELD_ELEMENTS,), excludes=(anyc(T_RUNGS), anyc(T_UPRIGHT)), support=Support.HANGING),),
        consequences=G412_COST),)

# G413 expansion limits in play (R105, R106, R107 state the bounds; G413 gives their cost in a MATCH). The parts
# the bounds measure are written here, citing the R rules that define them (rows point only at earlier rows).
T_MINOR_PROTRUSION = thing("thing.minor-protrusion", "minor protrusion (bolt heads, fastener ends, weld beads, rivets)",
                           (SRC["R101"], SRC["R106"]), ThingKind.ROBOT_PART, ER, NA, (T_ROBOT_NO_BUMPERS,),
                           term=Blank.NOT_STATED)
D_MINOR_PROTRUSION = dim("dim.minor-protrusion", "minor protrusions no greater than 0.25in", (SRC["R101"],),
                         T_MINOR_PROTRUSION, Measure.EXTENSION,
                         Band(nominal=NS, least=NS, most=L(0.25), exactness=Exactness.EXACT), own(T_PERIMETER))
# READING (amended, WP4): R102 "no part of the ROBOT shall extend outside the vertical projection of the ROBOT
# PERIMETER, with the exception of its BUMPERS and minor protrusions": the bound is on the robot less those parts (a
# whole less some parts), not on the parts beyond the perimeter, which that place picks out (explain Thing.leaves_out).
T_START_MINOR_PROTRUSION = thing("thing.start-minor-protrusion",
                                 "starting protrusion minor in extension and cross-sectional area",
                                 (SRC["R102"],), ThingKind.ROBOT_PART, ER, NA, (T_ROBOT_NO_BUMPERS,),
                                 term=Blank.NOT_STATED)
T_ROBOT_NO_BUMPERS_PROTRUSIONS = thing("thing.robot-excluding-bumpers-and-protrusions",
                                       "ROBOT except its BUMPERS and minor protrusions", (SRC["R102"],),
                                       ThingKind.ROBOT_PART, ER, NA, (T_ROBOT,),
                                       leaves_out=(T_BUMPERS, T_START_MINOR_PROTRUSION), term=Blank.NOT_STATED)
T_BEYOND_PERIM = thing("thing.beyond-robot-perimeter", "what extends beyond the ROBOT PERIMETER", (SRC["R105"], SRC["R106"]),
                       ThingKind.ROBOT_PART, ER, NA, (T_ROBOT,), leaves_out=(T_BUMPERS, T_MINOR_PROTRUSION),
                       term=Blank.NOT_STATED)
D_BEYOND_PERIM = dim("dim.beyond-robot-perimeter", "beyond the vertical projection of the ROBOT PERIMETER", (SRC["R105"],),
                     T_BEYOND_PERIM, Measure.EXTENSION, Band(nominal=NS, least=L(0), most=NS, exactness=Exactness.EXACT),
                     own(T_PERIMETER))
T_PERIM_SIDE = thing("thing.robot-perimeter-side", "side of the ROBOT PERIMETER", (SRC["R106"],), ThingKind.ROBOT_PART, ER, NA,
                     (T_PERIMETER,), term=Blank.NOT_STATED)
T_BEYOND_SIDE = thing("thing.beyond-perimeter-side", "what extends beyond a side of the ROBOT PERIMETER", (SRC["R106"],),
                      ThingKind.ROBOT_PART, ER, NA, (T_PERIM_SIDE, T_BEYOND_PERIM))
D_BEYOND_SIDE = dim("dim.beyond-perimeter-side", "beyond that side", (SRC["R106"],), T_BEYOND_SIDE, Measure.EXTENSION,
                    Band(nominal=NS, least=L(0), most=NS, exactness=Exactness.EXACT), own(T_PERIM_SIDE))
Z_SIDE_PROJ = Zone(id="zone.perimeter-side-projection", label="projection of that side of the ROBOT PERIMETER",
                   sources=(SRC["R106"],), form=ZoneForm.VOLUME, belongs=ER, copies=NA, top=Unbounded.UNBOUNDED, tape=NA,
                   part_of=(T_PERIM_SIDE,), term=Blank.NOT_STATED)
T_FLEX = thing("thing.flex-within-1-5in", "extension from flex of ROBOT components within 1.5in of the ROBOT PERIMETER",
               (SRC["G413"],), ThingKind.ROBOT_PART, ER, NA, (T_BEYOND_PERIM,))
D_FLEX = dim("dim.flex-within-1-5in", "within 1.5in of the ROBOT PERIMETER", (SRC["G413"],), T_FLEX, Measure.EXTENSION,
             Band(nominal=NS, least=NS, most=L(1.5), exactness=Exactness.EXACT), own(T_PERIMETER))
MAJOR_ONCE = (tier(give(PEN_MAJOR)),)
# READING: G413-A (R105, R107: visible damage, not for strategic benefit), G413-C (MOMENTARY and not for strategic
# benefit), G413-B (R106: visible damage), G413-D (R106: flex within 1.5in): excused breaks and a part left out.
_G413_EXC = (Excuse(all_of=(DAMAGE, NO_ADV)), Excuse(all_of=(MOMENTARY, NO_ADV)))
G413_R105 = limit("limit.g413-r105", "Expansion limits: horizontal extension (R105)", (SRC["G413"], SRC["R105"]), T_ROBOT,
                  Measure.EXTENSION, most=L(12), reference=own(T_PERIMETER), when=PLAY, judged_by=OFF, allowance=_G413_EXC,
                  consequences=MAJOR_ONCE)
G413_R106 = limit("limit.g413-r106", "Expansion limits: one direction at a time (R106)", (SRC["G413"], SRC["R106"]),
                  T_BEYOND_SIDE, Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,), excludes=(T_FLEX,), when=PLAY,
                  judged_by=OFF, allowance=(DAMAGE, Excuse(all_of=(MOMENTARY, NO_ADV))), consequences=MAJOR_ONCE)
G413_R106_SIDE = limit("limit.g413-r106-projection", "Expansion limits: within the projection of that side (R106)",
                       (SRC["G413"], SRC["R106"]), T_BEYOND_SIDE, Measure.EXTENSION, most=L(0), per=(Per.EACH_ITEM, T_PERIM_SIDE),
                       reference=own(Z_SIDE_PROJ), excludes=(T_FLEX,), when=PLAY, judged_by=OFF,
                       allowance=(DAMAGE, Excuse(all_of=(MOMENTARY, NO_ADV))), consequences=MAJOR_ONCE)
G413_R107 = limit("limit.g413-r107", "Expansion limits: vertical (R107)", (SRC["G413"], SRC["R107"]), T_ROBOT, Measure.HEIGHT,
                  most=L(30.0), when=PLAY, judged_by=OFF, allowance=_G413_EXC, consequences=MAJOR_ONCE)

# G414: "fully support the weight of other ROBOTS on their ALLIANCE to climb the TOWER".
# READING: "to climb the TOWER": the supported partner touching its TOWER (`patterns hold up another`).
G414 = req("req.g414", "Don't climb on each other", (SRC["G414"],), T_ROBOT, MUST_NOT, involves=(own(T_ROBOT),),
           demands=(touches(T_ROBOT, (ACT,), who=OTHER, support=Support.ALL),),
           conditions=(touches(T_ROBOT, (own(T_TOWER),), who=OTHER),),
           consequences=(tier(Cancel(achievements=(ACH_LEVEL1, ACH_LEVEL2, ACH_LEVEL3), whom=Whom.INVOLVED_PARTNER_ROBOTS,
                                     which=CancelScope.FROM_VIOLATION), combine=ADD),))

# ---- 7.4.4 Opponent Interaction ("G415, G416, G417 are mutually exclusive")
ACH_IMPAIRED = ach("ach.robot-damaged-or-impaired", "damaged or functionally impaired", (SRC["G415"], SRC["G416"]),
                   Actor.ROBOT, OBS(nature=EVENT, judged_by=OFF))
ACH_TIPPED = ach("ach.robot-tipped-over", "tipped over", (SRC["G415"], SRC["G417"]), Actor.ROBOT,
                 OBS(nature=STATE, judged_by=OFF))
# READING: "damage that appears to the REFEREE as cosmetic only" (G415-F) is the referee's judgment of the damage, a
# judged state with no place or contact to type (LABEL_NARROWS answered).
ACH_COSMETIC = ach("ach.damage-cosmetic-only", "damage that appears to the REFEREE as cosmetic only", (SRC["G415"],),
                   Actor.ROBOT, OBS(nature=STATE, judged_by=OFF))
T_INSIDE_PERIM = thing("thing.components-inside-perimeter", "COMPONENTS inside the ROBOT PERIMETER", (SRC["G415"],),
                       ThingKind.ROBOT_PART, ER, NA, (T_ROBOT_NO_BUMPERS,), term=Blank.NOT_STATED)
D_INSIDE_PERIM = dim("dim.components-inside-perimeter", "inside the ROBOT PERIMETER", (SRC["G415"],), T_INSIDE_PERIM,
                     Measure.EXTENSION, Band(nominal=NS, least=NS, most=L(0), exactness=Exactness.EXACT), own(T_PERIMETER))
T_BUMPERS_INSIDE = thing("thing.bumpers-and-inside-components", "BUMPERS or COMPONENTS inside the ROBOT PERIMETER",
                         (SRC["G415"],), GR, ER, NA, members=(T_BUMPERS, T_INSIDE_PERIM))
T_REST = thing("thing.robot-excluding-bumpers-and-inside", "ROBOT excluding BUMPERS and COMPONENTS inside the ROBOT PERIMETER",
               (SRC["G415"],), ThingKind.ROBOT_PART, ER, 1, (T_ROBOT,), leaves_out=(T_BUMPERS, T_INSIDE_PERIM),
               term=Blank.NOT_STATED)
# READING (amended, WP4): G415-C excepts "Contact between the ROBOT’S BUMPERS or COMPONENTS inside the ROBOT PERIMETER",
# so the rest is the parts outside the ROBOT PERIMETER, except BUMPERS: a thing picked out by where it is, which an
# EXTENSION beyond the ROBOT PERIMETER places (as dim.beyond-robot-perimeter does), so it does not play the ROBOT.
D_REST = dim("dim.robot-excluding-bumpers-and-inside", "outside the ROBOT PERIMETER", (SRC["G415"],), T_REST,
             Measure.EXTENSION, Band(nominal=NS, least=L(0), most=NS, exactness=Exactness.EXACT), own(T_PERIMETER))
Z_PERIM_PROJ = Zone(id="zone.robot-perimeter-projection", label="vertical projection of the ROBOT PERIMETER",
                    sources=(SRC["G415"],), form=ZoneForm.VOLUME, belongs=ER, copies=Count(1), top=Unbounded.UNBOUNDED,
                    tape=NA, part_of=(T_ROBOT,), term=Blank.NOT_STATED)
Z_BUMPER_OPENING = Zone(id="zone.bumper-opening", label="inside an opening of its BUMPERS", sources=(SRC["G415"],),
                        form=ZoneForm.VOLUME, belongs=ER, copies=NA, top=NS, tape=NA, part_of=(T_ROBOT,),
                           term=Blank.NOT_STATED)
Z_ABOVE_OPENING = Zone(id="zone.above-bumper-opening", label="space above the BUMPER opening", sources=(SRC["G415"],),
                       form=ZoneForm.VOLUME, belongs=ER, copies=NA, top=Unbounded.UNBOUNDED, tape=NA, part_of=(T_ROBOT,),
                          term=Blank.NOT_STATED)
G415_COST = (tier(give(PEN_MAJOR), give(PEN_YELLOW)),
             tier(give(PEN_MAJOR), give(PEN_RED), if_any=(Trigger.OPPONENT_CANNOT_DRIVE,)))
_OUT_OF_ZONE = in_zone(T_BUMPERS, ZoneTest.NOT_IN, (own(Z_ALLIANCE_ZONE),))
_NOT_COSMETIC = holds(ACH_COSMETIC, False, who=OTHER)
_IMPAIR = (Causes(change=opp(ACH_IMPAIRED), within=(), prevents=False),)


def _g415(key, label, part, things, within=(), excludes=(), auto=False) -> Requirement:
    # E: during AUTO the rule binds only a ROBOT in violation of G403 (completely across the CENTER LINE).
    return req(f"req.g415-{key}{'-auto' if auto else ''}", label + (" (AUTO, across)" if auto else ""),
               (SRC["G415"], SEC["7.4.4"]), T_ROBOT, MUST_NOT, when=(P_AUTO,) if auto else (P_TELEOP,),
               demands=_IMPAIR, conditions=(_OUT_OF_ZONE, _NOT_COSMETIC,
                                            touches(part, things, via=(ACH_CONTROLLED,), within=within,
                                                    excludes=excludes + (opp(ACH_TIPPED),)))
               + ((holds(ACH_ACROSS),) if auto else ()), consequences=G415_COST)


G415 = tuple(r for auto in (False, True) for r in (
    _g415("a-bumpers", "Stay out of other ROBOTS: inside opponent perimeter (BUMPERS, inside COMPONENTS)",
          T_BUMPERS_INSIDE, (opp(T_ROBOT),), within=(opp(Z_PERIM_PROJ),), excludes=(opp(Z_BUMPER_OPENING),
                                                                                    opp(Z_ABOVE_OPENING)), auto=auto),
    _g415("a-other", "Stay out of other ROBOTS: inside opponent perimeter (other parts)", T_REST,
          (opp(T_ROBOT),), within=(opp(Z_PERIM_PROJ),), auto=auto),
    _g415("b", "Stay out of other ROBOTS: opponent BUMPER backing or mounting", T_ROBOT,
          (opp(T_BUMPER_BACKING), opp(T_BUMPER_MOUNT)), auto=auto)))
G416 = req("req.g416", "This isn't combat robotics", (SRC["G416"], SEC["7.4.4"]), T_ROBOT, MUST_NOT, when=PLAY,
           demands=_IMPAIR, allowance=(Excuse(all_of=(UNINTENDED, Allowance.NOT_RECKLESS)),), consequences=G415_COST)
G417_COST = (tier(give(PEN_MAJOR), give(PEN_YELLOW)),
             tier(give(PEN_MAJOR), give(PEN_RED), if_any=(Trigger.CONTINUOUS, Trigger.OPPONENT_CANNOT_DRIVE)))
G417 = (req("req.g417-attach", "Don't tip or entangle: attach to an opponent ROBOT", (SRC["G417"], SEC["7.4.4"]), T_ROBOT,
            MUST_NOT, when=PLAY, conditions=(touches(T_ROBOT, (opp(T_ROBOT),)),), allowance=(UNINTENDED,),
            consequences=G417_COST),
        req("req.g417-tip", "Don't tip or entangle: tip over an opponent ROBOT", (SRC["G417"], SEC["7.4.4"]), T_ROBOT, MUST_NOT,
            when=PLAY, demands=(Causes(change=opp(ACH_TIPPED), within=(), prevents=False),), allowance=(UNINTENDED,),
            consequences=G417_COST),
        req("req.g417-entangle", "Don't tip or entangle: entangle with an opponent ROBOT", (SRC["G417"], SEC["7.4.4"]),
            T_ROBOT, MUST_NOT, when=PLAY, conditions=(touches(T_ROBOT, (opp(T_ROBOT),)),), allowance=(UNINTENDED,),
            consequences=G417_COST))
EXCL_G415_G417 = Exclusive(id="exclusive.g415-g416-g417", label="G415, G416, G417 are mutually exclusive",
                           sources=(SEC["7.4.4"],), rules=G415 + (G416,) + G417)

# G418 PIN: a state between two robots, begun by contact (direct or transitive, "such as against a FIELD element"),
# then running; criterion A pauses it once 72.0in apart until the PINNING ROBOT moves back, and ends it once apart
# for more than 3 s; B pauses it once either has moved 72.0in from where the PIN initiated until both are back, and
# ends it once that has held for more than 3 s; C ends it for good when the pinning robot gets pinned.
ACH_PIN_APART = ach("ach.pin-apart", "separated by at least 72.0in from each other", (SRC["G418"],), Actor.ROBOT,
                    OBS(nature=STATE, judged_by=OFF, involves=(opp(T_ROBOT),)))
ACH_PIN_MOVED = ach("ach.pin-moved", "moved 72.0in from where the PIN initiated", (SRC["G418"],), Actor.ROBOT,
                    OBS(nature=STATE, judged_by=OFF))
D_PIN = (dim("dim.pin-apart", "72.0in from each other", (SRC["G418"],), ACH_PIN_APART, Measure.DISTANCE,
             Band(nominal=L(72.0), least=L(72.0), most=NS, exactness=Exactness.EXACT), OTHER),
         dim("dim.pin-moved", "72.0in from where the PIN initiated", (SRC["G418"],), ACH_PIN_MOVED, Measure.TRAVEL,
             Band(nominal=L(72.0), least=L(72.0), most=NS, exactness=Exactness.EXACT)))
ACH_PIN = ach("ach.pin", "PIN", (SRC["G418"], GLO["PIN"]), Actor.ROBOT, OBS(
    nature=STATE, judged_by=OFF, involves=(opp(T_ROBOT),),
    begun_by=(touches(T_ROBOT, (OTHER,), via=(anyc(T_ROBOT), FUEL, T_FIELD_ELEMENTS)),),
    pauses=(Pause(on_any=(holds(ACH_PIN_APART),), resumed_by=(), mover=ACT, ends_after=Unbounded.UNBOUNDED,
                  ends_after_held=Duration(3)),
            Pause(on_any=(holds(ACH_PIN_MOVED), holds(ACH_PIN_MOVED, who=OTHER)), resumed_by=(), mover=NA,
                  ends_after=Unbounded.UNBOUNDED, ends_after_held=Duration(3))),
    ended_by=(holds(ThisState(side=Side.OPPONENT)),)))
G418 = limit("limit.g418", "There's a 3-count on PINS", (SRC["G418"],), ACH_PIN, Measure.DURATION, most=Duration(3),
             when=PLAY, judged_by=OFF, consequences=(
                 tier(give(PEN_MINOR), Sanction(penalty=PEN_MAJOR, times=Every(interval=Duration(3)),
                                                whom=Whom.VIOLATING_ROBOT)),))
# READING: G211's box lists "a single PIN in excess of 15 seconds" among behaviors for which "the Head REFEREE may
# assign a YELLOW or RED CARD for a single instance": a further number on the same amount with its own cost.
G211_PIN = limit("limit.g211-pin-15s", "a single PIN in excess of 15 seconds", (SRC["G211"], SRC["G418"]), ACH_PIN,
                 Measure.DURATION, most=Duration(15), when=PLAY, judged_by=OFF,
                 consequences=(tier(give(PEN_YELLOW), choice=True), tier(give(PEN_RED), choice=True)))
G419 = req("req.g419", "Don't collude with your partners to shut down major parts of game play", (SRC["G419"],), T_ROBOT,
           MUST_NOT, involves=(own(T_ROBOT),), when=PLAY, consequences=(
               tier(give(PEN_MAJOR), Sanction(penalty=PEN_MAJOR, times=Every(interval=Duration(3)),
                                              whom=Whom.VIOLATING_ROBOT)),))
# G420: an opponent "in contact with an opponent TOWER" (its own TOWER, from its side) is that robot's own state,
# touched through Copy(state, OPPONENT) (`patterns contacted by`); "directly or transitively through a SCORING
# ELEMENT": via FUEL (the box: each robot contacting the same FUEL at once).
ACH_ON_OWN_TOWER = ach("ach.robot-contacting-own-tower", "in contact with its TOWER", (SRC["G420"],), Actor.ROBOT,
                       OBS(nature=STATE, judged_by=OFF, conditions=(touches(T_ROBOT, (own(T_TOWER),)),)))
G420 = req("req.g420", "TOWER protection", (SRC["G420"],), T_ROBOT, MUST_NOT, when=(W_ENDGAME,),
           demands=(touches(T_ROBOT, (opp(ACH_ON_OWN_TOWER),), via=(FUEL,)),),
           consequences=(tier(give(PEN_MAJOR)),
                         tier(Deem(award=AW_L3, whom=Whom.AFFECTED_OPPONENT_ROBOTS, among=NA,
                                   at_violation=(touches(T_ROBOT, (T_CARPET,), who=Tested.RECEIVER, touching=False),),
                                   regardless=False), combine=ADD)))

# ---- 7.4.5 Human
G421_EXC = (SAFETY, Excuse(all_of=(UNINTENDED, MOMENTARY, INCONSEQ)))
T_DRIVERS_COACHES = thing("thing.drivers-and-drive-coaches", "DRIVERS and DRIVE COACHES", (SRC["G421"],), GR, ET, NA,
                          members=(T_DRIVER, T_COACH))
G421_A = req("req.g421-a", "No wandering: DRIVERS and DRIVE COACHES", (SRC["G421"],), T_DRIVERS_COACHES, MUST_NOT,
             demands=(touches(T_DRIVERS_COACHES, (), excludes=(own(Z_ALLIANCE_AREA),)),), allowance=G421_EXC,
             consequences=MINOR_ONCE)
# READING: G421-B "use the OPERATOR CONSOLE in the DRIVER STATION to which they are assigned": whose console and
# station are typed (each team's own); "use" is judged (the box: within about half a DRIVER STATION width).
G421_B = req("req.g421-b", "a DRIVER uses the OPERATOR CONSOLE in its assigned DRIVER STATION", (SRC["G421"],), T_DRIVER,
             MUST, involves=(own(T_CONSOLE), own(T_DS)), allowance=G421_EXC, consequences=MINOR_ONCE)
# READING: G421-E "Exceptions are granted ... for a HUMAN PLAYER partially outside the ALLIANCE AREA": C binds a
# HUMAN PLAYER only when it is not even partly in its ALLIANCE AREA (a STATEMENT-layer reading: the manual does not
# say whether the OUTPOST AREA lies inside the ALLIANCE AREA).
G421_C = req("req.g421-c", "No wandering: HUMAN PLAYER", (SRC["G421"],), T_HUMAN_PLAYER, MUST_NOT,
             conditions=(in_zone(T_HUMAN_PLAYER, ZoneTest.NOT_IN, (own(Z_ALLIANCE_AREA),)),),
             demands=(touches(T_HUMAN_PLAYER, (), excludes=(own(Z_ALLIANCE_AREA),)),), allowance=G421_EXC,
             consequences=MINOR_ONCE)
G421_D = req("req.g421-d", "No wandering: TECHNICIAN", (SRC["G421"],), T_TECHNICIAN, MUST_NOT,
             demands=(touches(T_TECHNICIAN, (), excludes=(Z_TECH_AREA,)),), allowance=G421_EXC, consequences=MINOR_ONCE)
ACH_COACH_STOP = ach("ach.drive-coach-pressing-stop", "DRIVE COACH activating their E-Stop or A-Stop", (SRC["G422"],),
                     Actor.PERSON, OBS(nature=EVENT, judged_by=OFF,
                                       conditions=(touches(T_COACH, (own(T_ESTOP), own(T_ASTOP))),)))
G422 = req("req.g422", "DRIVE COACHES and other teams: hands off the controls", (SRC["G422"],), T_ROBOT, ONLY,
           involves=(own(T_DRIVER), own(T_HUMAN_PLAYER), own(ACH_COACH_STOP)),
           consequences=(tier(give(PEN_MAJOR)), tier(give(PEN_RED), if_any=(Trigger.LONGER_THAN_MOMENTARY,), combine=ADD)))
Z_CHUTE_PLANE = Zone(id="zone.chute-tape-plane", label="CHUTE ALLIANCE-colored tape line (plane)", sources=(SRC["G423"],),
                     form=ZoneForm.PLANE, belongs=EA, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.EXCLUDED,
                     part_of=(T_CHUTE_TAPE,), term=Blank.NOT_STATED)
Z_CORRAL_PLANE = Zone(id="zone.corral-tape-plane", label="CORRAL ALLIANCE-colored tape line (plane)", sources=(SRC["G423"],),
                      form=ZoneForm.PLANE, belongs=EA, copies=Count(1), top=Unbounded.UNBOUNDED, tape=Tape.EXCLUDED,
                      part_of=(T_CORRAL_TAPE,), term=Blank.NOT_STATED)
ACH_DOOR_OPEN = ach("ach.chute-door-open", "CHUTE DOOR open", (SRC["G423"],), Actor.ELEMENT,
                    OBS(nature=STATE, judged_by=OFF, involves=(T_CHUTE_DOOR,)))
G423_A = limit("limit.g423-a", "reach into the CHUTE beyond the tape line while the CHUTE DOOR is open", (SRC["G423"],),
               T_DRIVE_TEAM, Measure.EXTENSION, most=L(0), reference=own(Z_CHUTE_PLANE), when=(WHOLE_MATCH,),
               conditions=(holds(own(ACH_DOOR_OPEN)),), judged_by=OFF, consequences=MINOR_ONCE)
G423_B = limit("limit.g423-b", "reach into the CORRAL beyond the tape line", (SRC["G423"],), T_DRIVE_TEAM, Measure.EXTENSION,
               most=L(0), reference=own(Z_CORRAL_PLANE), when=(WHOLE_MATCH,), judged_by=OFF, consequences=MINOR_ONCE)
G424 = req("req.g424", "Humans: use SCORING ELEMENTS as directed", (SRC["G424"],), T_DRIVE_TEAM, MUST_NOT,
           involves=(FUEL, T_FIELD_ELEMENTS), consequences=MAJOR_ONCE)
G425 = req("req.g425", "SCORING ELEMENT delivery", (SRC["G425"],), T_DRIVERS_HP, ONLY, among=(FUEL,), involves=FUEL_ROUTES,
           consequences=(tier(give(PEN_MAJOR, whom=Whom.VIOLATING_ALLIANCE)),))
G426 = req("req.g426", "DRIVE COACHES, SCORING ELEMENTS are off limits", (SRC["G426"],), T_COACH, MUST_NOT,
           demands=(touches(T_COACH, (FUEL,)),), allowance=(SAFETY,), consequences=MINOR_ONCE)
# READING (amended, E1): terms NOT_STATED for G427's three piece states (held by a HUMAN PLAYER, being moved or
# entered, off-FIELD outside the CHUTE and CORRAL): the answers now name them (limits.piece_counts lists limits on
# anyone), and G427 only uses the words inside a numbered rule; no glossary entry or section defines them.
# G427: off-FIELD FUEL is FUEL in the ALLIANCE's own areas; it may only be stored in the CHUTE and CORRAL. Exception:
# HUMAN PLAYERS holding up to 2 FUEL (counted per HUMAN PLAYER: the copy its contact names), or moving or entering
# FUEL at once in good faith (judged).
ACH_HP_HOLDING = ach("ach.fuel-held-by-human-player", "FUEL held by a HUMAN PLAYER", (SRC["G427"],), Actor.PIECE,
                     OBS(nature=STATE, judged_by=OFF, involves=(FUEL,), person_custody=InPersonCustody(role=T_HUMAN_PLAYER, mode=Handling.HELD)),
                     term=Blank.NOT_STATED)
ACH_FUEL_MOVING = ach("ach.fuel-being-entered", "FUEL a HUMAN PLAYER is immediately moving or entering onto the FIELD",
                      (SRC["G427"],), Actor.PIECE, OBS(nature=STATE, judged_by=OFF, involves=(FUEL,),
                                                      person_custody=InPersonCustody(role=T_HUMAN_PLAYER, mode=Handling.IMMEDIATE_TRANSFER)),
                      term=Blank.NOT_STATED)
ACH_OFF_FIELD = ach("ach.off-field-fuel-outside-storage", "off-FIELD FUEL not in the CHUTE or the CORRAL", (SRC["G427"],),
                    Actor.PIECE, OBS(nature=STATE, judged_by=OFF, involves=(FUEL,), conditions=(
                        in_zone(FUEL, ZoneTest.ENTIRELY_IN, (own(Z_ALLIANCE_AREA), own(Z_OUTPOST_AREA))),
                        in_zone(FUEL, ZoneTest.NOT_IN, (own(Z_CHUTE), own(Z_CORRAL))))), term=Blank.NOT_STATED)
G427_COST = (tier(give(PEN_MINOR, whom=Whom.VIOLATING_ALLIANCE)),
             tier(give(PEN_MAJOR, whom=Whom.VIOLATING_ALLIANCE), if_any=(Trigger.CONTINUOUS,), combine=ADD))
G427 = limit("limit.g427", "The OUTPOST has a storage limit", (SRC["G427"],), ACH_OFF_FIELD, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ALLIANCE,), excludes=(ACH_HP_HOLDING, ACH_FUEL_MOVING), when=(WHOLE_MATCH,), judged_by=OFF,
             consequences=G427_COST)
G427_HELD = limit("limit.g427-held", "HUMAN PLAYERS holding up to 2 FUEL", (SRC["G427"],), ACH_HP_HOLDING, Measure.COUNT,
                  most=Count(2), per=(T_HUMAN_PLAYER,), excludes=(ACH_FUEL_MOVING,), when=(WHOLE_MATCH,), judged_by=OFF,
                  consequences=G427_COST)

# ---- 8 ROBOT Construction Rules: the section's definitions (COMPONENT, MECHANISM, COTS, VENDOR, FABRICATED ITEM, KOP)
RP = ThingKind.ROBOT_PART
T_COMPONENT = thing("thing.component", "COMPONENT", (SEC["8"], GLO["COMPONENT"]), RP, ER, NA, (T_ROBOT,))
T_MECHANISM = thing("thing.mechanism", "MECHANISM", (SEC["8"], GLO["MECHANISM"]), RP, ER, NA, (T_ROBOT,))
T_ITEM = thing("thing.robot-item", "individual item or software on the ROBOT", (SRC["R301"], SEC["8"]), RP, ER, NA, (T_ROBOT,))
# READING: COTS, FABRICATED ITEM and KOP are qualities of one item the inspectors judge (vendor, condition, source):
# part states of the item, never words in a Thing's label.
ACH_COTS = ach("ach.item-cots", "COTS item", (SEC["8"], GLO["COTS"], GLO["VENDOR"]), Actor.PART,
               OBS(nature=STATE, judged_by=INSP, involves=(T_ITEM,)))
ACH_FABRICATED = ach("ach.item-fabricated", "FABRICATED ITEM", (SEC["8"], GLO["FABRICATED ITEM"]), Actor.PART,
                     OBS(nature=STATE, judged_by=INSP, involves=(T_ITEM,)))
ACH_KOP = ach("ach.item-kop", "KOP item", (SEC["8"], GLO["KOP"]), Actor.PART, OBS(nature=STATE, judged_by=INSP, involves=(T_ITEM,)))

# ---- 8.1 General ROBOT Design
ACH_START_CONFIG = ach("ach.robot-in-starting-configuration", "in its STARTING CONFIGURATION",
                       (SRC["R102"], GLO["STARTING CONFIGURATION"], SRC["R101"]), Actor.ROBOT,
                       OBS(nature=STATE, judged_by=INSP), term="STARTING CONFIGURATION")
# READING: R101: the ROBOT PERIMETER is "comprised of fixed, non-articulated structural elements" (the inspectors'
# judgment of what it is made of); where it lies is typed: within the BUMPER ZONE, in the STARTING CONFIGURATION.
R101 = req("req.r101", "ROBOT PERIMETER must be fixed", (SRC["R101"],), T_ROBOT_NO_BUMPERS, MUST, involves=(own(T_PERIMETER),),
           demands=(in_zone(T_PERIMETER, ZoneTest.ENTIRELY_IN, (own(Z_BUMPER_ZONE),)),),
           conditions=(holds(ACH_START_CONFIG),), when=(INSPECTION,), judged_by=INSP)
# READING: R102's box leaves out protrusions minor in extension and cross-sectional area.
# R106 B expressly takes the protrusions excluded by R101 for sideways extension in play.
# READING (amended): R102's STARTING CONFIGURATION is "the physical configuration in which a ROBOT starts a MATCH": the
# bound holds at MATCH_START (one form for the starting configuration: Stage.MATCH_START); G303's cost on every ROBOT
# rule still covers it.
R102 = limit("limit.r102", "STARTING CONFIGURATION - no overhang", (SRC["R102"],), T_ROBOT_NO_BUMPERS_PROTRUSIONS,
             Measure.EXTENSION, most=L(0),
             reference=own(T_PERIMETER), conditions=(holds(ACH_START_CONFIG),), when=(MATCH_START,))
# READING (amended, B3): the owner's ruling of 2026-12-02, one form in every season: the battery row itself plays
# BATTERY, and its half of the Anderson pair is part_of it (as of the pair), so R103 B's "ROBOT battery and its
# associated half of the Anderson cable quick connect/disconnect pair (including wire, the associated cable lugs,
# connecting bolts, and insulation)" (l.2477, p. 79) leaves out the battery row; the half plays no BATTERY_CONNECTOR (a
# role for a half the rules name apart, and no rule here does); no separate assembly row (thing.battery-assembly
# removed). LOCATION_TAG on the tag (R103 C). The manual prints no defined term for them (term NOT_STATED).
T_BATTERY = thing("thing.robot-battery", "ROBOT battery", (SRC["R601"], SRC["R103"]), RP, ER, 1, (T_ROBOT,),
                  term=Blank.NOT_STATED, roles=(PartRole.BATTERY,))
T_APP_PAIR = thing("thing.anderson-sb-connector-pair", "pair of Anderson Power Products 2-pole SB connectors",
                   (SRC["R609"], SRC["R103"]), RP, ER, 1, (T_ROBOT,))
T_APP_BATT_HALF = thing("thing.anderson-battery-half", "battery's half of the Anderson quick connect pair (wire, lugs, bolts, insulation)",
                        (SRC["R103"],), RP, ER, 1, (T_BATTERY, T_APP_PAIR), term=Blank.NOT_STATED)
T_LOC_TAG = thing("thing.event-location-tag", "tag for location detection systems provided by the event", (SRC["R103"], SRC["R707"]),
                  RP, ER, NA, (T_ROBOT,), term=Blank.NOT_STATED, roles=(PartRole.LOCATION_TAG,))
# READING: R402-D lets removable BUMPER fasteners count as part of either the BUMPERS or the ROBOT for weight: part of
# the BUMPERS (the whole the sentence names first); a claim counts them as the team does.
T_BUMPER_FASTENER = thing("thing.bumper-removable-fastener", "removable BUMPER fasteners (bolts, locking pins, quick release pins)",
                          (SRC["R402"],), RP, ER, NA, (T_BUMPER_MOUNT,))
R103 = limit("limit.r103", "ROBOT weight limit", (SRC["R103"],), T_ROBOT, Measure.MASS, most=Mass(Fraction("115.0"), "lb"),
             excludes=(T_BUMPERS, T_BATTERY, T_LOC_TAG))
# READING (amended): R104 "A ROBOT'S STARTING CONFIGURATION may not have a ROBOT PERIMETER greater than 110.0in": at
# MATCH_START, as R102.
R104 = limit("limit.r104", "STARTING CONFIGURATION - max size (ROBOT PERIMETER)", (SRC["R104"],), T_PERIMETER, Measure.PERIMETER,
             most=L(110.0), conditions=(holds(ACH_START_CONFIG),), when=(MATCH_START,))
R105 = limit("limit.r105", "ROBOT horizontal extension limit", (SRC["R105"],), T_ROBOT, Measure.EXTENSION, most=L(12),
             reference=own(T_PERIMETER))
R106 = (limit("limit.r106", "Horizontal extension - one direction at a time", (SRC["R106"],), T_BEYOND_SIDE, Measure.COUNT,
              most=Count(1), per=(Per.EACH_ROBOT,)),
        limit("limit.r106-projection", "extension within the projection of that side", (SRC["R106"],), T_BEYOND_SIDE,
              Measure.EXTENSION, most=L(0), per=(Per.EACH_ITEM, T_PERIM_SIDE), reference=own(Z_SIDE_PROJ)))
# READING (amended): R104's "may not be more than 30in (76.2cm) tall" is the STARTING CONFIGURATION's height: its own
# Limit at MATCH_START, as R104's perimeter and every season's starting height (one stage form for the starting
# configuration). R107 "ROBOTS may not extend such that their total height exceeds 30.0in (76.2cm)" names no
# starting stage: it is checked at INSPECTION, and G413 bounds it during play (limit.g413-r107).
R104_HEIGHT = limit("limit.r104-height", "STARTING CONFIGURATION - max size (height)", (SRC["R104"],), T_ROBOT,
                    Measure.HEIGHT, most=L(30), conditions=(holds(ACH_START_CONFIG),), when=(MATCH_START,))
R107 = limit("limit.r107", "ROBOT vertical extension limit", (SRC["R107"],), T_ROBOT, Measure.HEIGHT, most=L(30.0))
# READING (amended, B3): the owner's ruling of 2026-12-02. R108 "ROBOT extensions may not interact with the carpet,
# BUMPS, or TOWER BASE such that the BUMPERS are lifted out of the BUMPER ZONE (see R405)" (8.1, l.2546, p. 81) applies
# in play (AUTO and TELEOP), not at INSPECTION: what it bounds is an interaction with the carpet, the BUMPS and the
# TOWER BASE, which happens only while the ROBOT plays on the FIELD. It is a ROBOT rule all the same (its own rule is
# R108), so it carries G303-B's cost and G211's cards.
R108 = (limit("limit.r108-bottom", "ROBOT extension floor interaction (bottom)", (SRC["R108"],) + _BZ_SRC, T_BUMPER_PADDING,
              Measure.BOTTOM_ABOVE, most=L(2.5), reference=Datum.FLAT_FLOOR, when=PLAY, judged_by=OFF,
              conditions=(touches(T_EXTENSION, _FLOOR_ITEMS),)),
        limit("limit.r108-top", "ROBOT extension floor interaction (top)", (SRC["R108"],) + _BZ_SRC, T_BUMPER_PADDING,
              Measure.TOP_ABOVE, least=L(5.75), reference=Datum.FLAT_FLOOR, when=PLAY, judged_by=OFF,
              conditions=(touches(T_EXTENSION, _FLOOR_ITEMS),)))

# ---- 8.2 ROBOT Safety & Damage Prevention
T_TRACTION = thing("thing.traction-device", "traction device", (SRC["R201"],), RP, ER, NA, (T_ROBOT,))
ACH_TRACTION_BAD = ach("ach.traction-device-damaging-features", "traction device with surface features that could damage the ARENA",
                       (SRC["R201"],), Actor.PART, OBS(nature=STATE, judged_by=INSP, involves=(T_TRACTION,)))
R201 = limit("limit.r201", "No digging into carpet", (SRC["R201"],), ACH_TRACTION_BAD, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,))
R202 = req("req.r202", "No exposed sharp edges", (SRC["R202"],), T_ROBOT, MUST_NOT, involves=(T_ARENA,),
           when=(INSPECTION,), judged_by=INSP)
R203 = req("req.r203", "General safety", (SRC["R203"],), T_ROBOT, MUST_NOT, when=(INSPECTION,), judged_by=INSP)
# R203's box names items that "will violate this rule": the typed ones are Limits (none allowed), an allow-list of
# lasers, and a flash rate.
_R203_FORBIDDEN = (("flammable-gas", "flammable gasses", "E"), ("flame-device", "device intended to produce flames or pyrotechnics", "F"),
                   ("hydraulic", "hydraulic fluids or hydraulic items", "G"),
                   ("mercury-switch", "switches or contacts containing liquid mercury", "H"),
                   ("hazardous-material", "hazardous materials (e.g. lead)", "K"))
R203_ITEMS = {k: thing(f"thing.{k}", lab, (SRC["R203"],), RP, ER, NA, (T_ROBOT,)) for k, lab, _ in _R203_FORBIDDEN}
R203_LIMITS = tuple(limit(f"limit.r203-{it.lower()}", f"no {lab}", (SRC["R203"],), R203_ITEMS[k], Measure.COUNT, most=Count(0),
                          per=(Per.EACH_ROBOT,)) for k, lab, it in _R203_FORBIDDEN)
T_LASER = thing("thing.laser", "laser", (SRC["R203"],), RP, ER, NA, (T_ROBOT,))
T_LASER_CLASS1 = thing("thing.laser-class-1", "laser listed as IEC/EN 60825-1 Class 1", (SRC["R203"],), RP, ER, NA, (T_ROBOT,))
T_LASER_EXEMPT = thing("thing.laser-exempt", "laser listed as IEC/EN 62471 Exempt", (SRC["R203"],), RP, ER, NA, (T_ROBOT,))
R203_D = req("req.r203-d", "lasers other than Class 1 or Exempt", (SRC["R203"],), T_ROBOT, ONLY, among=(T_LASER,),
             involves=(own(T_LASER_CLASS1), own(T_LASER_EXEMPT)), when=(INSPECTION,), judged_by=INSP)
T_LIGHT = thing("thing.robot-light", "light on the ROBOT", (SRC["R203"],), RP, ER, NA, (T_ROBOT,))
# READING: R203-M "Bright lights which flash more than approximately 5 times per second, per E108": the box names
# them among items that will violate R203 (a robot rule), so the rate is a Limit; E108 itself is an event rule.
R203_M = limit("limit.r203-m", "bright lights flashing more than approximately 5 times per second", (SRC["R203"],), T_LIGHT,
               Measure.FREQUENCY, most=Frequency(5), judged_by=INSP)
R204 = req("req.r204", "Leave SCORING ELEMENTS at the FIELD", (SRC["R204"],), T_ROBOT, MUST, involves=(FUEL, T_FIELD_ELEMENTS),
           when=(INSPECTION,), judged_by=INSP)
ACH_FIELD_CONTAMINATED = ach("ach.field-contaminated", "FIELD contaminated by liquids, gels, greases or fine particles",
                             (SRC["R205"],), Actor.ELEMENT, OBS(nature=EVENT, judged_by=OFF, involves=(T_FIELD_ELEMENTS,)))
ACH_ROBOT_CONTAMINATED = ach("ach.robot-contaminated", "ROBOT contaminated by liquids, gels, greases or fine particles",
                             (SRC["R205"],), Actor.ROBOT, OBS(nature=EVENT, judged_by=OFF))
R205 = (req("req.r205-field", "Don't contaminate the FIELD", (SRC["R205"],), T_ROBOT, MUST_NOT,
            demands=(Causes(change=ACH_FIELD_CONTAMINATED, within=(), prevents=False),), when=(INSPECTION, WHOLE_MATCH),
            judged_by=OFF),
        req("req.r205-robots", "Don't contaminate other ROBOTS", (SRC["R205"],), T_ROBOT, MUST_NOT,
            demands=(Causes(change=anyc(ACH_ROBOT_CONTAMINATED), within=(), prevents=False),), when=(INSPECTION, WHOLE_MATCH),
            judged_by=OFF))
R206 = req("req.r206", "Don't damage SCORING ELEMENTS", (SRC["R206"],), T_ROBOT, MUST_NOT, involves=(FUEL,), when=(INSPECTION,),
           judged_by=INSP)

# ---- 8.3 Budget Constraints & Fabrication Schedule
T_ADIS = thing("thing.adis16448", "Analog Devices IMU MXP Breakout Board, P/N ADIS16448", (SRC["R301"],), RP, ER, NA, (T_ROBOT,))
R301 = limit("limit.r301", "Individual item cost limit", (SRC["R301"],), T_ITEM, Measure.COST, most=Money(600, "USD"),
             excludes=(own(ACH_KOP), T_ADIS))
T_MAJOR_MECH = thing("thing.major-mechanism", "MAJOR MECHANISM", (SRC["I101"], SRC["R302"], GLO["MAJOR MECHANISM"]), RP, ER, NA,
                     (T_ROBOT,))
T_SOFTWARE_DESIGN = thing("thing.robot-software-and-designs", "ROBOT software and designs", (SRC["R303"],), RP, ER, NA, (T_ROBOT,))
R302 = req("req.r302", "MAJOR MECHANISM, from this year only", (SRC["R302"],), T_MAJOR_MECH, MUST, when=(INSPECTION,),
           judged_by=INSP)
R303 = req("req.r303", "Create new designs and software, unless they're public", (SRC["R303"],), T_SOFTWARE_DESIGN, MUST,
           when=(INSPECTION,), judged_by=INSP)

# ---- 8.4 BUMPER Rules. Section sentence: "All dimensions specified in this section are nominal and will be measured
# during inspection with a tolerance of 0.25in ... unless otherwise specified": every Limit below has tolerance 0.25in
# and cites 8.4.
TOL = L(0.25)
S84 = (SEC["8.4"],)


def blim(ident, label, sources, subject, measure, **kw) -> Limit:
    """A Limit of section 8.4: a length bound measured with the section's 0.25in tolerance (counts take none)."""
    is_len = isinstance(kw.get("most", kw.get("least")), Length)
    return limit(ident, label, tuple(sources) + S84, subject, measure, tolerance=TOL if is_len else NA, **kw)


R401 = req("req.r401", "BUMPERS almost all around", (SRC["R401"],) + S84, T_ROBOT, MUST, involves=(own(T_BUMPERS), own(T_PERIMETER)),
           when=(INSPECTION,), judged_by=INSP)
# Gaps between adjacent BUMPER segments: an unprotected stretch of the ROBOT PERIMETER; one larger than 1.25in is
# picked out by its size. An arc "is considered to have infinite corners": no such gap on an arc.
T_PERIM_ARC = thing("thing.robot-perimeter-arc", "arc of the ROBOT PERIMETER", (SRC["R401"],), RP, ER, NA, (T_PERIMETER,))
T_BIG_GAP = thing("thing.bumper-gap-over-1-25in", "gap larger than 1.25in between adjacent BUMPER segments", (SRC["R401"],), RP,
                  ER, NA, (T_PERIMETER, T_PERIM_ARC))
D_BIG_GAP = dim("dim.bumper-gap-over-1-25in", "gap larger than 1.25in", (SRC["R401"],), T_BIG_GAP, Measure.LENGTH,
                Band(nominal=NS, least=L(1.25), most=NS, exactness=Exactness.EXACT))
T_CORNER_COVER = thing("thing.perimeter-protected-beside-corner", "ROBOT PERIMETER protected by BUMPER on each side of a corner",
                       (SRC["R401"],), RP, ER, NA, (T_PERIMETER_CORNER,))
R401_GAPS = (blim("limit.r401-single-gap", "a single gap larger than 1.25in", (SRC["R401"],), T_BIG_GAP, Measure.COUNT,
                  most=Count(1), per=(Per.EACH_ROBOT,)),
             blim("limit.r401-corner-cover", "at least 5.0in protected on each side of each corner, with a gap over 1.25in",
                  (SRC["R401"],), T_CORNER_COVER, Measure.LENGTH, least=L(5.0),
                  conditions=(Measured(subject=T_BIG_GAP, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,),
                                       least=Count(1), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED),)),
             blim("limit.r401-arc", "no gap larger than 1.25in on an arc", (SRC["R401"],), T_BIG_GAP, Measure.COUNT, most=Count(0),
                  per=(T_PERIM_ARC,)))
# R402 construction: A padding (depth, height, materials), B backing (height), C cover, D fastening system.
T_PAD_MATERIAL = thing("thing.bumper-padding-material", "BUMPER padding material", (SRC["R402"],), RP, ER, NA, (T_BUMPER_PADDING,))
PAD_KINDS = {k: thing(f"thing.padding-{k}", lab, (SRC["R402"],), RP, ER, NA, (T_BUMPER_PADDING,)) for k, lab in (
    ("pool-noodle", "solid pool noodles or backer rod"), ("polyethylene", "solid polyethylene closed cell foam"),
    ("eva", "solid EVA closed cell foam"), ("floor-tile", "foam floor tiles"))}
R402 = (req("req.r402", "BUMPER construction: every vertical cross section includes padding, backing and cover", (SRC["R402"],) + S84,
            T_BUMPERS, MUST, involves=(own(T_BUMPER_PADDING), own(T_BUMPER_BACKING), own(T_BUMPER_COVER)), when=(INSPECTION,), judged_by=INSP),
        blim("limit.r402-a-depth", "padding at least 2.25in deep", (SRC["R402"],), T_BUMPER_PADDING, Measure.DEPTH, least=L(2.25)),
        blim("limit.r402-a-height", "padding at least 4.5in tall", (SRC["R402"],), T_BUMPER_PADDING, Measure.HEIGHT, least=L(4.5)),
        req("req.r402-a-materials", "padding of one or more of the listed materials", (SRC["R402"],) + S84, T_BUMPER_PADDING, ONLY,
            among=(T_PAD_MATERIAL,), involves=tuple(own(x) for x in PAD_KINDS.values()), when=(INSPECTION,), judged_by=INSP),
        limit("limit.r402-a-polyethylene-density", "polyethylene foam density 1.5 to 3.0 lb/ft3", (SRC["R402"],) + S84,
              PAD_KINDS["polyethylene"], Measure.DENSITY, least=Density(Fraction("1.5"), "lb/ft3"),
              most=Density(Fraction("3.0"), "lb/ft3"), basis=Basis.STATED_BY_MAKER),
        limit("limit.r402-a-eva-density", "EVA foam density 2.0 to 6.0 lb/ft3", (SRC["R402"],) + S84, PAD_KINDS["eva"],
              Measure.DENSITY, least=Density(Fraction("2.0"), "lb/ft3"), most=Density(Fraction("6.0"), "lb/ft3"),
              basis=Basis.STATED_BY_MAKER),
        blim("limit.r402-b-height", "backing at least 4.5in tall", (SRC["R402"],), T_BUMPER_BACKING, Measure.HEIGHT, least=L(4.5)),
        req("req.r402-b", "backing supports the padding and facilitates installation and removal", (SRC["R402"],) + S84,
            T_BUMPER_BACKING, MUST, involves=(own(T_BUMPER_PADDING),), when=(INSPECTION,), judged_by=INSP),
        req("req.r402-c", "cloth cover over all outward, upward and downward padding surfaces", (SRC["R402"],) + S84,
            T_BUMPER_COVER, MUST, involves=(own(T_BUMPER_PADDING),), when=(INSPECTION,), judged_by=INSP),
        req("req.r402-d", "rigid fastening system to the ROBOT PERIMETER", (SRC["R402"],) + S84, T_BUMPER_MOUNT, MUST,
            involves=(own(T_PERIMETER),), when=(INSPECTION,), judged_by=INSP))
# READING: R402-A's densities are the foam's material property as sold: STATED_BY_MAKER (8.4's tolerance is for
# dimensions in inches, so none here).
R403 = blim("limit.r403", "BUMPER extension limit", (SRC["R403"],), T_BUMPERS, Measure.EXTENSION, most=L(4.0),
            reference=own(T_PERIMETER))
T_BUMPER_HARD = thing("thing.bumper-hard-parts", "hard parts of BUMPERS", (SRC["R404"],), RP, ER, NA, (T_BUMPERS,))
R404 = (blim("limit.r404-hard", "BUMPER hard parts at most 1.25in out from the ROBOT PERIMETER", (SRC["R404"],), T_BUMPER_HARD,
             Measure.EXTENSION, most=L(1.25), reference=own(T_PERIMETER)),
        blim("limit.r404-padding", "padding at least 2.0in beyond any hard parts", (SRC["R404"],), T_BUMPER_PADDING,
             Measure.EXTENSION, least=L(2.0), reference=own(T_BUMPER_HARD)))
ACH_NAVIGATING = ach("ach.robot-navigating-normally", "navigating the FIELD normally", (SRC["R405"],), Actor.ROBOT,
                     OBS(nature=STATE, judged_by=INSP))
R405 = (blim("limit.r405-bottom", "BUMPERS fill the BUMPER ZONE (bottom)", (SRC["R405"], GLO["BUMPER ZONE"]), T_BUMPER_PADDING,
             Measure.BOTTOM_ABOVE, most=L(2.5), reference=Datum.FLAT_FLOOR, conditions=(holds(ACH_NAVIGATING),),
             allowance=(UNINTENDED,)),
        blim("limit.r405-top", "BUMPERS fill the BUMPER ZONE (top)", (SRC["R405"], GLO["BUMPER ZONE"]), T_BUMPER_PADDING,
             Measure.TOP_ABOVE, least=L(5.75), reference=Datum.FLAT_FLOOR, conditions=(holds(ACH_NAVIGATING),),
             allowance=(UNINTENDED,)))
T_CORNER_PADDING = thing("thing.bumper-corner-padding", "padding filling a BUMPER corner joint", (SRC["R406"],), RP, ER, NA,
                         (T_BUMPER_PADDING,))
R406 = (blim("limit.r406", "corner padding at least 2.25in from the corner", (SRC["R406"],), T_CORNER_PADDING, Measure.EXTENSION,
             least=L(2.25), reference=own(T_PERIMETER_CORNER)),
        req("req.r406", "corner joints filled with uncompressed padding, no gaps or voids", (SRC["R406"],) + S84, T_BUMPERS, MUST,
            involves=(own(T_CORNER_PADDING),), when=(INSPECTION,), judged_by=INSP))
R407 = req("req.r407", "BUMPERS shouldn't be wedges", (SRC["R407"],) + S84, T_BUMPERS, MUST_NOT, when=(INSPECTION, WHOLE_MATCH),
           judged_by=INSP)
R408 = limit("limit.r408", "Weight limit with BUMPERS", (SRC["R408"], SRC["R103"]) + S84, T_ROBOT, Measure.MASS,
             most=Mass(Fraction("135.0"), "lb"), excludes=(T_BATTERY, T_LOC_TAG))
ACH_BUMPER_MOVES = ach("ach.bumper-element-moves", "BUMPER element that moves during the MATCH", (SRC["R409"],), Actor.PART,
                       OBS(nature=STATE, judged_by=INSP, involves=(T_BUMPERS,)))
T_ELECTRICAL = thing("thing.electrical-element", "electrical element", (SRC["R409"],), RP, ER, NA, (T_BUMPERS,))
R409 = (req("req.r409", "BUMPERS fixed relative to the ROBOT PERIMETER", (SRC["R409"],) + S84, T_BUMPERS, MUST,
            involves=(own(T_PERIMETER),), when=(INSPECTION,), judged_by=INSP),
        limit("limit.r409-moving", "no BUMPER elements which move during the MATCH", (SRC["R409"],) + S84, ACH_BUMPER_MOVES,
              Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,)),
        limit("limit.r409-electrical", "no electrical elements in BUMPERS", (SRC["R409"],) + S84, T_ELECTRICAL, Measure.COUNT,
              most=Count(0), per=(T_BUMPERS,)))
R410 = req("req.r410", "BUMPERS must come off", (SRC["R410"],) + S84, T_BUMPERS, MUST, when=(INSPECTION,), judged_by=INSP)
# R411: covers red or blue as assigned; contrasting markings only those listed (an allow-list of markings).
T_COVER_MARKING = thing("thing.bumper-cover-marking", "contrasting marking on the BUMPER cover", (SRC["R411"],), RP, ER, NA,
                        (T_BUMPER_COVER,))
T_TEAM_NUMBER = thing("thing.team-number", "team number on the BUMPER cover", (SRC["R412"], SRC["R411"]), RP, ER, NA,
                      (T_BUMPER_COVER,))
T_COVER_FASTENER = thing("thing.cover-hook-loop-or-snaps", "hook-and-loop tape, snap fasteners or equivalents backed by hard parts",
                         (SRC["R411"],), RP, ER, NA, (T_BUMPER_COVER,))
T_FIRST_LOGO = thing("thing.first-logo", "solid white FIRST logo", (SRC["R411"],), RP, ER, NA, (T_BUMPER_COVER,))
T_SEAM_CLOTH = thing("thing.cover-cloth-at-seams", "narrow areas of underlying cloth exposed at seams, corners, or folds",
                     (SRC["R411"],), RP, ER, NA, (T_BUMPER_COVER,))
R411 = (req("req.r411", "BUMPERS indicate your ALLIANCE: red or blue covers as assigned", (SRC["R411"],) + S84, T_BUMPERS, MUST,
            involves=(own(T_BUMPER_COVER),), when=(INSPECTION, MATCH_START), judged_by=INSP),
        req("req.r411-markings", "only the listed contrasting markings", (SRC["R411"],) + S84, T_BUMPER_COVER, ONLY,
            among=(T_COVER_MARKING,), involves=(own(T_TEAM_NUMBER), own(T_COVER_FASTENER), own(T_FIRST_LOGO), own(T_SEAM_CLOTH)), when=(INSPECTION,),
            judged_by=INSP),
        blim("limit.r411-c", "FIRST logos between 4.75in and 5.25in wide", (SRC["R411"],), T_FIRST_LOGO, Measure.WIDTH,
             least=L(4.75), most=L(5.25)))
T_NUMERAL_STROKE = thing("thing.team-number-stroke", "stroke of a team number numeral", (SRC["R412"],), RP, ER, NA, (T_TEAM_NUMBER,))
T_STROKE_DETAIL = thing("thing.team-number-font-detail", "font elements less than 0.5in (serifs, rounded edges, hairlines, gaps)",
                        (SRC["R412"],), RP, ER, NA, (T_NUMERAL_STROKE,))
T_SHARP_CORNER = thing("thing.perimeter-sharp-corner", "sharp corner of the ROBOT PERIMETER (less than 135.0 deg)", (SRC["R412"],),
                       RP, ER, NA, (T_PERIMETER,))
D_SHARP_CORNER = dim("dim.perimeter-sharp-corner", "less than 135.0 deg", (SRC["R412"],), T_SHARP_CORNER, Measure.ANGLE,
                     Band(nominal=NS, least=NS, most=Angle(Fraction("135.0")), exactness=Exactness.EXACT))
R412 = (limit("limit.r412-count", "team numbers in at least 3 locations", (SRC["R412"],) + S84, T_TEAM_NUMBER, Measure.COUNT,
              least=Count(3), per=(Per.EACH_ROBOT,)),
        limit("limit.r412-spacing", "approximately 90 degrees apart", (SRC["R412"],) + S84, T_TEAM_NUMBER,
              Measure.ANGULAR_SPACING, least=Angle(90), per=(Per.EACH_ROBOT,)),
        req("req.r412-readable", "number readable from most points of view from approximately 720.0in", (SRC["R412"],) + S84,
            T_TEAM_NUMBER, MUST, when=(INSPECTION,), judged_by=INSP),
        req("req.r412-a", "only white Arabic numerals", (SRC["R412"],) + S84, T_TEAM_NUMBER, MUST, when=(INSPECTION,), judged_by=INSP),
        blim("limit.r412-a-height", "numerals at least 3.75in high", (SRC["R412"],), T_TEAM_NUMBER, Measure.HEIGHT, least=L(3.75)),
        blim("limit.r412-a-stroke", "stroke width at least 0.5in", (SRC["R412"],), T_NUMERAL_STROKE, Measure.WIDTH, least=L(0.5),
             excludes=(T_STROKE_DETAIL,)),
        req("req.r412-b", "numbers must not wrap around sharp corners", (SRC["R412"],) + S84, T_TEAM_NUMBER, MUST_NOT,
            involves=(own(T_SHARP_CORNER),), when=(INSPECTION,), judged_by=INSP),
        req("req.r412-c", "digits not split so the number is ambiguous", (SRC["R412"],) + S84, T_TEAM_NUMBER, MUST_NOT,
            when=(INSPECTION,), judged_by=INSP),
        req("req.r412-d", "no logos or icons substituted for numerals", (SRC["R412"],) + S84, T_TEAM_NUMBER, MUST_NOT,
            when=(INSPECTION,), judged_by=INSP))

# ---- 8.5 Motors & Actuators
# Holders Table 8-2 counts loads on (Pass 5 wrote the controller kinds): a pneumatics controller's compressor output
# and its channels are separate outputs ("unless noted, one per device" is counted per output).
T_PNEU_COMP_OUT = thing("thing.pneumatics-controller-compressor-output", "pneumatics controller compressor output",
                        (TAB["Table 8-2"], SRC["R505"]), RP, ER, NA, (T_PNEU_CONTROLLER,))
T_MOTOR_ACT = thing("thing.motor-or-actuator", "motor or actuator", (SRC["R501"],), RP, ER, NA, (T_ROBOT,))
T_LOAD = thing("thing.electrical-load", "electrical load", (SRC["R505"], TAB["Table 8-2"]), RP, ER, NA, (T_ROBOT,))
# Table 8-2's names for the kinds of Table 8-1 (READING: the same kind under a second name is one Thing labelled as
# Table 8-1 prints it: "ThriftyBot Pulsar 775" = "Thrifty Bot Pulsar 775", "WCP RS775 Pro" = "West Coast Products RS775
# Pro", "VEXpro BAG" = "VEX BAG", "KOP Automotive Motors" = "Current/former KOP automotive motors", "NeveRest" =
# "AndyMark NeveRest", "Snow Blower Motor" = "AndyMark Snow Blower Motor", "CTR Electronics/VEX Falcon 500" = "CTR
# Electronics/VEX Robotics Falcon 500", "WCP Kraken X44/X60" = "West Coast Products Kraken x44/x60", "Playing With
# Fusion Venom" = "Playing with Fusion Venom").
L1_NAMES = ("AndyMark RedLine Motor", "Banebots", "CIM", "CTR Electronics Minion", "REV Robotics NEO Brushless",
            "REV Robotics NEO 550", "REV Robotics NEO Vortex", "Thrifty Bot Pulsar 775", "VEX Mini-CIM",
            "West Coast Products RS775 Pro")
L2_NAMES = ("AndyMark 9015", "VEX BAG")
L3_NAMES = ("AndyMark PG", "Current/former KOP automotive motors", "AndyMark NeveRest", "AndyMark Snow Blower Motor",
            "REV Robotics HD Hex")
L5_NAMES = ("CTR Electronics/VEX Robotics Falcon 500", "Playing with Fusion Venom", "West Coast Products Kraken x44",
            "West Coast Products Kraken x60")
_HOLDERS = {**{n: (T_MOTOR_CONTROLLER,) for n in L1_NAMES + L2_NAMES + L5_NAMES},
            **{n: (T_MOTOR_CONTROLLER, T_RELAY) for n in L3_NAMES}}


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


T81 = find_table(MD, "Table 8-1")
MOTORS = {}
for _r in T81["rows"][1:]:
    _name = _r["values"][0]
    if _name in _HOLDERS:  # a named motor row: one Thing per allowed kind (its part numbers stay in the table's quote)
        MOTORS[_name] = thing(f"thing.motor-{_slug(_name)}", _name, (SRC["R501"], TAB["Table 8-1"], TAB["Table 8-2"]), RP, ER,
                              NA, _HOLDERS[_name])
# Table 8-1's rows that state conditions (each its own Thing, with the Limits its words give).
T_COTS_COMPUTER = thing("thing.cots-computing-device", "COTS computing device", (SRC["R501"], SRC["R602"], TAB["Table 8-1"]), RP, ER, NA, (T_ROBOT,))
T_COTS_SENSOR = thing("thing.cots-sensor", "COTS sensor", (SRC["R501"], TAB["Table 8-1"]), RP, ER, NA, (T_ROBOT,))
T_FAN = thing("thing.fan", "fan", (SRC["R501"], TAB["Table 8-1"], TAB["Table 8-3"]), RP, ER, NA, (T_BRANCH,))
T_HDD_MOTOR = thing("thing.hard-drive-motor", "hard drive motor of a legal COTS computing device", (SRC["R501"], TAB["Table 8-1"]),
                    RP, ER, NA, (T_COTS_COMPUTER,))
T_VIBRATION_MOTOR = thing("thing.vibration-autofocus-motor", "factory installed vibration or autofocus motor of a COTS computing device",
                          (SRC["R501"], TAB["Table 8-1"]), RP, ER, NA, (T_COTS_COMPUTER,))
T_SERVO_ROT = thing("thing.servo-rotational", "PWM COTS rotational servo", (SRC["R501"], TAB["Table 8-1"]), RP, ER, NA, (T_ROBOT,))
T_SERVO_LIN = thing("thing.servo-linear", "PWM COTS linear servo", (SRC["R501"], TAB["Table 8-1"]), RP, ER, NA, (T_ROBOT,))
T_SENSOR_MOTOR = thing("thing.sensor-integral-motor", "motor integral to a COTS sensor", (SRC["R501"], TAB["Table 8-1"]), RP, ER,
                       NA, (T_COTS_SENSOR,))
T_COMPRESSOR = thing("thing.compressor", "compressor", (SRC["R501"], TAB["Table 8-1"], TAB["Table 8-2"], SRC["R806"]), RP, ER, NA,
                     (T_RELAY, T_PNEU_COMP_OUT))
T_BRUSHED = thing("thing.cots-brushed-motor", "COTS brushed motor (Other Brushed Motor)", (SRC["R501"], TAB["Table 8-1"], TAB["Table 8-2"]),
                  RP, ER, NA, (T_MOTOR_CONTROLLER, T_RELAY))
T_LINEAR = thing("thing.linear-actuator", "linear actuator", (SRC["R501"], TAB["Table 8-1"], TAB["Table 8-2"]), RP, ER, NA,
                 (T_MOTOR_CONTROLLER, T_RELAY))
# READING: Table 8-2 lists "Electric Solenoids" but not electromagnets; R501 names them together ("electrical solenoid
# actuators or electromagnets"): electromagnets sit where electric solenoids may (a STATEMENT-layer reading).
T_E_SOLENOID = thing("thing.electric-solenoid", "electrical solenoid actuator (Electric Solenoids)",
                     (SRC["R501"], TAB["Table 8-1"], TAB["Table 8-2"]), RP, ER, NA, (T_MOTOR_CONTROLLER, T_RELAY, T_PNEU_CHANNEL))
T_ELECTROMAGNET = thing("thing.electromagnet", "electromagnet", (SRC["R501"], TAB["Table 8-1"]), RP, ER, NA,
                        (T_MOTOR_CONTROLLER, T_RELAY, T_PNEU_CHANNEL))
T_SOLENOID_VALVE = thing("thing.pneumatic-solenoid-valve", "pneumatic solenoid valve", (TAB["Table 8-2"], SRC["R804"]), RP, ER, NA,
                         (T_RELAY, T_PNEU_CHANNEL))
T_CUSTOM = thing("thing.custom-circuit", "CUSTOM CIRCUIT", (SRC["R614"], GLO["CUSTOM CIRCUIT"], TAB["Table 8-2"], TAB["Table 8-3"]),
                 RP, ER, NA, (T_MOTOR_CONTROLLER, T_RELAY, T_PNEU_CONTROLLER, T_BRANCH, T_VRM_12V2A))
ACH_SENSOR_UNMODIFIED = ach("ach.sensor-motor-device-unmodified", "COTS sensor not modified except to facilitate mounting",
                            (SRC["R501"], TAB["Table 8-1"]), Actor.PART, OBS(nature=STATE, judged_by=INSP, involves=(T_SENSOR_MOTOR,)))
ACH_ON_ROBOT_PNEU = ach("ach.compressor-for-robot-pneumatics", "compressor used to compress air for the ROBOT'S pneumatic system",
                        (SRC["R501"], TAB["Table 8-1"]), Actor.PART, OBS(nature=STATE, judged_by=INSP, involves=(T_COMPRESSOR, T_PNEU_SYSTEM)))
_R501_ALLOWED = tuple(own(m) for m in MOTORS.values()) + tuple(own(t) for t in (
    T_FAN, T_HDD_MOTOR, T_VIBRATION_MOTOR, T_SERVO_ROT, T_SERVO_LIN, T_BRUSHED, T_LINEAR, T_E_SOLENOID, T_ELECTROMAGNET)) + (
    own(ACH_SENSOR_UNMODIFIED), own(ACH_ON_ROBOT_PNEU))
R501 = req("req.r501", "Allowable motors", (SRC["R501"], TAB["Table 8-1"]), T_ROBOT, ONLY, among=(T_MOTOR_ACT,),
           involves=_R501_ALLOWED, when=(INSPECTION,), judged_by=INSP)
def at_volts(subject, v):
    """'at 12 V', 'at 6V': the rating is stated at that voltage (a Measured condition on the same item)."""
    return Measured(subject=subject, measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,),
                    least=Voltage(v), most=Voltage(v), edges=Edges.ALLOWED)


T_BRUSHED_GROUP = thing("thing.brushed-linear-solenoid-electromagnet",
                        "COTS brushed motors, linear actuators, electrical solenoid actuators, or electromagnets", (SRC["R501"], TAB["Table 8-1"]),
                        GR, ER, NA, members=(T_BRUSHED, T_LINEAR, T_E_SOLENOID, T_ELECTROMAGNET))
T_SOLENOID_GROUP = thing("thing.solenoid-actuators-and-electromagnets", "electrical solenoid actuators or electromagnets",
                         (SRC["R501"], TAB["Table 8-1"]), GR, ER, NA, members=(T_E_SOLENOID, T_ELECTROMAGNET))
_USED_24 = Measured(subject=T_SOLENOID_GROUP, measure=Measure.VOLTAGE, basis=Basis.MEASURED, per=(Per.EACH_ITEM,),
                    least=Voltage(24), most=Voltage(24), edges=Edges.ALLOWED)
_NOT_24 = Measured(subject=T_SOLENOID_GROUP, measure=Measure.VOLTAGE, basis=Basis.MEASURED, per=(Per.EACH_ITEM,),
                   least=Unbounded.UNBOUNDED, most=Voltage(24), edges=Edges.BREAKS)
R501_LIMITS = (
    limit("limit.r501-fan-size", "fans no greater than 120mm (nominal) size", (SRC["R501"], TAB["Table 8-1"]), T_FAN, Measure.WIDTH,
          most=Length(120, "mm"), basis=Basis.STATED_BY_MAKER),
    limit("limit.r501-fan-power", "fans rated no greater than 10 W continuous duty at 12 V", (SRC["R501"], TAB["Table 8-1"]), T_FAN,
          Measure.POWER, most=Power(10), basis=Basis.STATED_BY_MAKER, conditions=(at_volts(T_FAN, 12),)),
    limit("limit.r501-servo-stall", "rotational servos stall current at most 4A", (SRC["R501"], TAB["Table 8-1"]), T_SERVO_ROT,
          Measure.CURRENT, most=Current(4), basis=Basis.STATED_BY_MAKER, conditions=(at_volts(T_SERVO_ROT, 6),)),
    limit("limit.r501-servo-power", "rotational servos mechanical output power at most 8W at 6V", (SRC["R501"], TAB["Table 8-1"]),
          T_SERVO_ROT, Measure.OUTPUT_POWER, most=Power(8), basis=Basis.STATED_BY_MAKER, conditions=(at_volts(T_SERVO_ROT, 6),)),
    limit("limit.r501-linear-servo-stall", "linear servos max stall current at most 1A at 6V", (SRC["R501"], TAB["Table 8-1"]),
          T_SERVO_LIN, Measure.CURRENT, most=Current(1), basis=Basis.STATED_BY_MAKER, conditions=(at_volts(T_SERVO_LIN, 6),)),
    limit("limit.r501-compressor-count", "1 compressor", (SRC["R501"], TAB["Table 8-1"], SRC["R806"], SRC["R805"]), T_COMPRESSOR,
          Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,)),
    limit("limit.r501-brushed-12v", "brushed motors and linear actuators rated for 12V", (SRC["R501"], TAB["Table 8-1"]),
          thing("thing.brushed-motors-and-linear-actuators", "COTS brushed motors or linear actuators", (SRC["R501"], TAB["Table 8-1"]),
                GR, ER, NA,
                members=(T_BRUSHED, T_LINEAR)),
          Measure.VOLTAGE, least=Voltage(12), most=Voltage(12), basis=Basis.STATED_BY_MAKER),
    limit("limit.r501-solenoid-12v", "solenoid actuators and electromagnets rated for 12V", (SRC["R501"], TAB["Table 8-1"]),
          T_SOLENOID_GROUP, Measure.VOLTAGE, least=Voltage(12), most=Voltage(12), basis=Basis.STATED_BY_MAKER,
          conditions=(_NOT_24,)),
    limit("limit.r501-solenoid-24v", "used at 24V must be rated for 24V", (SRC["R501"], TAB["Table 8-1"]), T_SOLENOID_GROUP,
          Measure.VOLTAGE, least=Voltage(24), most=Voltage(24), basis=Basis.STATED_BY_MAKER, conditions=(_USED_24,)),
    # "wired to an approved power regulating device downstream of a breaker 20A or less" (and Table 8-2 "(20A breaker
    # max)" for Other Brushed Motor and Linear Actuator): the breaker of the branch circuit that holds one of them.
    limit("limit.r501-brushed-breaker", "downstream of a breaker 20A or less", (SRC["R501"], TAB["Table 8-1"], SRC["R505"],
                                                                                 TAB["Table 8-2"]),
          T_PD_BREAKER, Measure.CURRENT, most=Current(20), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, T_BRANCH),
          conditions=(Measured(subject=T_BRUSHED_GROUP, measure=Measure.COUNT, basis=Basis.MEASURED, per=(T_BRANCH,),
                               least=Count(1), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED),)),
)
# R502: a propulsion motor is a motor that enables the ROBOT to move around the FIELD surface (a quality of one motor).
ACH_PROPULSION = ach("ach.propulsion-motor", "propulsion motor", (SRC["R502"],), Actor.PART,
                     OBS(nature=STATE, judged_by=INSP, involves=(T_MOTOR_ACT,)))
R502 = limit("limit.r502", "Only 4 propulsion motors", (SRC["R502"],), ACH_PROPULSION, Measure.COUNT, most=Count(4),
             per=(Per.EACH_ROBOT,))
# R503: motors, servos and electric solenoids may not be modified except as A-J: an allow-list of states of the part.
T_MODIFIABLE = thing("thing.motors-servos-solenoids", "motors, servos, and electric solenoids", (SRC["R503"],), GR, ER, NA,
                     members=(T_MOTOR_ACT, T_SERVO_ROT, T_SERVO_LIN, T_E_SOLENOID))
_R503_STATES = (("unmodified", "not modified"),
                ("a", "mounting brackets or output shaft modified to connect it"),
                ("b", "leads trimmed, connectors or splices added"),
                ("c", "window motor locking pins removed"),
                ("d", "KOP automotive motor connector housing modified"),
                ("e", "servo modified as specified by the manufacturer"),
                ("f", "minimal labeling applied"),
                ("g", "#10-32 plug screws removed (Falcon 500, Kraken X60)"),
                ("h", "insulation applied to electrical terminals"),
                ("i", "repaired with original performance and specifications unchanged"),
                ("j", "maintenance recommended by the manufacturer"))
R503_STATES = tuple(ach(f"ach.r503-{k}", lab, (SRC["R503"],), Actor.PART,
                        OBS(nature=STATE, judged_by=INSP, involves=(T_MODIFIABLE,))) for k, lab in _R503_STATES)
R503 = req("req.r503", "Don't modify motors (mostly)", (SRC["R503"],), T_ROBOT, ONLY, among=(T_MODIFIABLE,),
           involves=tuple(own(s) for s in R503_STATES), when=(INSPECTION,), judged_by=INSP)
# R504: the only power regulating devices (an allow-list of models of a kind), with two that control only their own
# integral motor and a PDH switched channel only for CUSTOM CIRCUITS (allow-lists each way).
T_PRD = thing("thing.power-regulating-device", "power regulating device", (SRC["R504"],), RP, ER, NA, (T_ROBOT,))
_PRD_MODELS = (("koors40", "Koors40 Motor Controller"), ("spark-flex", "Spark Flex Motor Controller"),
               ("spark", "Spark Motor Controller"), ("spark-max", "Spark MAX Motor Controller"),
               ("talon-fx", "Talon FX Motor Controller"), ("talon-fxs", "Talon FXS Motor Controller"),
               ("talon", "Talon Motor Controller"), ("talon-srx", "Talon SRX Motor Controller"),
               ("thrifty-nova", "Thrifty Nova"), ("venom-controller", "Venom Motor with Controller (P/N BDC-10001)"),
               ("victor-sp", "Victor SP Motor Controller"), ("victor-spx", "Victor SPX Motor Controller"),
               ("spike", "Spike H-Bridge Relay"), ("ad-relay-12a", "Automation Direct Relay 12A (*6M12*)"),
               ("ad-relay-25a", "Automation Direct Relay 25A (*6M25*)"), ("ad-relay-40a", "Automation Direct Relay 40A (*6M40*)"),
               ("pdh-switched-channel", "Power Distribution Hub (PDH) switched channel"),
               ("pcm", "Pneumatics Control Module"), ("ph", "Pneumatic Hub"), ("servo-hub", "Servo Hub"))
PRD = {k: thing(f"thing.prd-{k}", lab, (SRC["R504"],) + ((TAB["Table 8-3"],) if k.startswith(("ad-", "spike", "servo-hub")) else ()) + ((SRC["R506"],) if k == "servo-hub" else ()), RP, ER,
                NA, (T_BRANCH,) if k.startswith(("ad-", "spike", "servo-hub")) else (T_ROBOT,)) for k, lab in _PRD_MODELS}
# READING: R504-B-b lists three Automation Direct relay part numbers in one item; Table 8-3 tells them apart by
# rating (12A, 25A, 40A): one Thing per part number kind.
_EXEMPT = thing("thing.servos-fans-sensor-motors", "servos, fans, or motors integral to sensors of COTS computing devices",
                (SRC["R504"],), GR, ER, NA, members=(T_SERVO_ROT, T_SERVO_LIN, T_FAN, T_SENSOR_MOTOR))
R504 = (req("req.r504", "Power (most) actuators off of approved devices", (SRC["R504"],), T_ROBOT, ONLY, among=(T_PRD,),
            involves=tuple(own(t) for t in PRD.values()), when=(INSPECTION,), judged_by=INSP),
        req("req.r504-controlled", "each actuator controlled by a power regulating device", (SRC["R504"],), T_MOTOR_ACT, MUST,
            involves=(own(T_PRD),), excludes=(own(_EXEMPT),), when=(INSPECTION,), judged_by=INSP),
        req("req.r504-talon-fx", "Talon FX for controlling integral Falcon 500, Kraken X60, Kraken X44 only", (SRC["R504"],),
            PRD["talon-fx"], ONLY, among=(T_MOTOR_ACT,),
            involves=tuple(own(MOTORS[n]) for n in L5_NAMES if "Venom" not in n), when=(INSPECTION,), judged_by=INSP),
        req("req.r504-venom", "Venom Motor with Controller for controlling integral motor only", (SRC["R504"],),
            PRD["venom-controller"], ONLY, among=(T_MOTOR_ACT,), involves=(own(MOTORS["Playing with Fusion Venom"]),),
            when=(INSPECTION,), judged_by=INSP),
        req("req.r504-pdh-switched", "PDH switched channel for controlling non-actuator CUSTOM CIRCUITS only", (SRC["R504"],),
            PRD["pdh-switched-channel"], ONLY, among=(T_LOAD,), involves=(own(T_CUSTOM),), when=(INSPECTION,), judged_by=INSP),
        req("req.r504-ad-bidirectional", "Automation Direct Relays not wired together for bi-directional control", (SRC["R504"],),
            T_ROBOT, MUST_NOT, involves=(own(PRD["ad-relay-12a"]), own(PRD["ad-relay-25a"]), own(PRD["ad-relay-40a"])),
            when=(INSPECTION,), judged_by=INSP))
# R505 / Table 8-2: each column an allow-list of loads on that controller kind; "(integrated controller only)" an
# allow-list each way; counts per controller output ("unless otherwise noted ... 1 and only 1 electrical load").
_INTEGRAL = {n: (PRD["venom-controller"] if "Venom" in n else PRD["talon-fx"]) for n in L5_NAMES}
_MC_LOADS = tuple(MOTORS[n] for n in L1_NAMES + L2_NAMES + L3_NAMES + L5_NAMES) + (T_BRUSHED, T_LINEAR, T_E_SOLENOID,
                                                                                    T_ELECTROMAGNET, T_CUSTOM)
_RELAY_LOADS = tuple(MOTORS[n] for n in L3_NAMES) + (T_BRUSHED, T_LINEAR, T_COMPRESSOR, T_SOLENOID_VALVE, T_E_SOLENOID,
                                                      T_ELECTROMAGNET, T_CUSTOM)
_PNEU_LOADS = (T_COMPRESSOR, T_SOLENOID_VALVE, T_E_SOLENOID, T_ELECTROMAGNET, T_CUSTOM)
G_MC_ALL = thing("thing.motor-controller-loads", "electrical loads on a motor controller", (TAB["Table 8-2"], SRC["R505"]), GR, ER, NA,
                 members=_MC_LOADS)
G_MC_ONE = thing("thing.motor-controller-single-loads", "loads Table 8-2 allows 1 per motor controller", (TAB["Table 8-2"], SRC["R505"]), GR, ER,
                 NA, members=tuple(MOTORS[n] for n in L1_NAMES + L5_NAMES) + (T_BRUSHED, T_LINEAR))
G_MC_TWO = thing("thing.motor-controller-up-to-2-loads", "loads Table 8-2 allows up to 2 per controller", (TAB["Table 8-2"], SRC["R505"]), GR,
                 ER, NA, members=tuple(MOTORS[n] for n in L2_NAMES + L3_NAMES))
G_RELAY_ALL = thing("thing.relay-module-loads", "electrical loads on a relay module", (TAB["Table 8-2"], SRC["R505"]), GR, ER, NA,
                    members=_RELAY_LOADS)
G_RELAY_ONE = thing("thing.relay-module-single-loads", "loads Table 8-2 allows 1 per relay module", (TAB["Table 8-2"], SRC["R505"]), GR, ER, NA,
                    members=tuple(MOTORS[n] for n in L3_NAMES) + (T_BRUSHED, T_LINEAR, T_COMPRESSOR))
G_CHANNEL = thing("thing.pneumatics-channel-loads", "loads Table 8-2 allows 1 per pneumatics controller channel",
                  (TAB["Table 8-2"], SRC["R505"]), GR, ER, NA, members=(T_SOLENOID_VALVE, T_E_SOLENOID, T_ELECTROMAGNET))


def _count_on(holder, subject, least=Count(1)):
    return Measured(subject=subject, measure=Measure.COUNT, basis=Basis.MEASURED, per=(holder,), least=least,
                    most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED)


_T82 = (SRC["R505"], TAB["Table 8-2"])
R505 = (req("req.r505-motor-controller", "loads a motor controller may control (Table 8-2)", _T82, T_MOTOR_CONTROLLER, ONLY,
            among=(T_LOAD,), involves=tuple(own(x) for x in _MC_LOADS), when=(INSPECTION,), judged_by=INSP),
        req("req.r505-relay", "loads a relay module may control (Table 8-2)", _T82, T_RELAY, ONLY, among=(T_LOAD,),
            involves=tuple(own(x) for x in _RELAY_LOADS), when=(INSPECTION,), judged_by=INSP),
        req("req.r505-pneumatics", "loads a pneumatics controller may control (Table 8-2)", _T82, T_PNEU_CONTROLLER, ONLY,
            among=(T_LOAD,), involves=tuple(own(x) for x in _PNEU_LOADS), when=(INSPECTION,), judged_by=INSP),
        limit("limit.r505-motor-controller-one", "1 and only 1 load on a motor controller driving any load not noted", _T82,
              G_MC_ALL, Measure.COUNT, most=Count(1), per=(T_MOTOR_CONTROLLER,),
              conditions=(_count_on(T_MOTOR_CONTROLLER, G_MC_ONE),)),
        limit("limit.r505-motor-controller-two", "up to 2 per controller", _T82, G_MC_TWO, Measure.COUNT, most=Count(2),
              per=(T_MOTOR_CONTROLLER,)),
        limit("limit.r505-relay-one", "1 and only 1 load on a relay module driving any load not noted", _T82, G_RELAY_ALL,
              Measure.COUNT, most=Count(1), per=(T_RELAY,), conditions=(_count_on(T_RELAY, G_RELAY_ONE),)),
        limit("limit.r505-compressor-output", "1 compressor on a pneumatics controller", _T82, T_COMPRESSOR, Measure.COUNT,
              most=Count(1), per=(T_PNEU_COMP_OUT,)),
        limit("limit.r505-channel", "1 per channel", _T82, G_CHANNEL, Measure.COUNT, most=Count(1), per=(T_PNEU_CHANNEL,)))
R505_INTEGRATED = tuple(req(f"req.r505-integrated-{_slug(n)}", f"{n}: integrated controller only", _T82, MOTORS[n], ONLY,
                            among=(T_PRD,), involves=(own(_INTEGRAL[n]),), when=(INSPECTION,), judged_by=INSP) for n in L5_NAMES)
# R506: servos connected to, and only to, 1 of A-D.
T_SERVO_CONNECTION = thing("thing.servo-connection", "servo connection point", (SRC["R506"],), RP, ER, NA, (T_ROBOT,))
T_SPM = thing("thing.servo-power-module", "REV Robotics Servo Power Module (P/N REV-11-1144)", (SRC["R506"], TAB["Table 8-3"]),
              RP, ER, NA, (T_BRANCH,))
_SERVO_TARGETS = tuple(thing(f"thing.servo-connection-{k}", lab, (SRC["R506"],), RP, ER, NA, (T_ROBOT,)) for k, lab in (
    ("roborio-pwm", "PWM ports on the roboRIO"), ("spartan-pwm", "PWM ports on a WCP Spartan Sensor Board (P/N WCP-0045)"))) + (
    T_SPM, PRD["servo-hub"])
T_SERVOS = thing("thing.servos", "servos", (SRC["R506"],), GR, ER, NA, members=(T_SERVO_ROT, T_SERVO_LIN))
R506 = req("req.r506", "Control servos safely", (SRC["R506"],), T_SERVOS, ONLY, among=(T_SERVO_CONNECTION,),
           involves=tuple(own(t) for t in _SERVO_TARGETS), when=(INSPECTION,), judged_by=INSP)

# ---- 8.6 Power Distribution. Section sentence: "the rules in this section apply at all times while at the event":
# every row below has when=(Stage.ALWAYS,) and cites 8.6 (`patterns section`).
S86 = (SEC["8.6"],)


def plim(ident, label, sources, subject, measure, **kw) -> Limit:
    return limit(ident, label, tuple(sources) + S86, subject, measure, when=(ALWAYS,), **kw)


def preq(ident, label, sources, actor, must, **kw) -> Requirement:
    return req(ident, label, tuple(sources) + S86, actor, must, when=(ALWAYS,), judged_by=INSP, **kw)


# R601: the ROBOT battery.
T_BATT_SIDES = tuple(thing(f"thing.robot-battery-side-{i}", f"ROBOT battery printed dimension {i}", (SRC["R601"],), FT, ER, 1,
                           (T_BATTERY,)) for i in (1, 2, 3))
T_BATT_TERMINAL = thing("thing.robot-battery-terminal", "ROBOT battery terminal", (SRC["R601"],), RP, ER, NA, (T_BATTERY,))
R601 = (preq("req.r601", "Battery limit: one non-spillable sealed lead acid (SLA) battery", (SRC["R601"],), T_BATTERY, MUST),
        plim("limit.r601-count", "1 and only 1 ROBOT battery", (SRC["R601"],), T_BATTERY, Measure.COUNT, least=Count(1),
             most=Count(1), per=(Per.EACH_ROBOT,)),
        plim("limit.r601-a", "Nominal voltage: 12V", (SRC["R601"],), T_BATTERY, Measure.VOLTAGE, least=Voltage(12), most=Voltage(12),
             basis=Basis.STATED_BY_MAKER),
        plim("limit.r601-b", "Nominal capacity at 20-hour discharge rate: 17Ah to 18.2Ah", (SRC["R601"],), T_BATTERY,
             Measure.CHARGE, least=Charge(17, "Ah"), most=Charge(Fraction("18.2"), "Ah"), basis=Basis.STATED_BY_MAKER,
             conditions=(Measured(subject=T_BATTERY, measure=Measure.DURATION, basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,),
                                  least=Duration(20, "h"), most=Duration(20, "h"), edges=Edges.ALLOWED),)),
        preq("req.r601-c", "Shape: Rectangular", (SRC["R601"],), T_BATTERY, MUST),
        *(plim(f"limit.r601-d-{i}", f"Nominal Dimensions: {v}in, +/- 0.1in", (SRC["R601"],), side, Measure.LENGTH, least=L(v),
               most=L(v), tolerance=L(0.1)) for i, (side, v) in enumerate(zip(T_BATT_SIDES, ("7.1", "3.0", "6.6")), 1)),
        plim("limit.r601-e", "Nominal weight: 11.0lb to 14.5lb", (SRC["R601"],), T_BATTERY, Measure.MASS,
             least=Mass(Fraction("11.0"), "lb"), most=Mass(Fraction("14.5"), "lb"), basis=Basis.STATED_BY_MAKER),
        preq("req.r601-f", "Terminals: Nut and bolt style", (SRC["R601"],), T_BATT_TERMINAL, MUST))
# R602, R605: the other batteries allowed (an allow-list of the battery kind), what they may power, and how.
T_BATTERY_KIND = thing("thing.battery", "battery", (SRC["R605"], SRC["R602"]), RP, ER, NA, (T_ROBOT,))
T_USB_PACK = thing("thing.cots-usb-battery-pack", "COTS USB battery pack", (SRC["R602"],), RP, ER, NA, (T_ROBOT,))
T_USB_PORT = thing("thing.cots-usb-battery-pack-port", "USB battery pack output port", (SRC["R602"],), RP, ER, NA, (T_USB_PACK,))
T_DEVICE_BATT = thing("thing.computing-device-or-camera-battery", "battery integral to a COTS computing device or self-contained camera",
                      (SRC["R602"],), RP, ER, NA, (T_COTS_COMPUTER,))
T_CMOS_BATT = thing("thing.cmos-rtc-battery", "battery used to power CMOS/RTC features", (SRC["R602"],), RP, ER, NA, (T_ROBOT,))
T_PERIPHERAL = thing("thing.cots-peripheral", "peripheral COTS input or output device connected to a COTS computing device",
                     (SRC["R602"],), RP, ER, NA, (T_ROBOT,))
T_POWERED = thing("thing.device-powered-by-battery", "device a battery powers", (SRC["R602"],), RP, ER, NA, (T_ROBOT,))
T_OTHER_BATTS = thing("thing.r602-batteries", "batteries allowed by R602", (SRC["R602"],), GR, ER, NA,
                      members=(T_USB_PACK, T_DEVICE_BATT, T_CMOS_BATT))
R602 = (plim("limit.r602-energy", "COTS USB battery packs with a capacity of 100Wh or less", (SRC["R602"],), T_USB_PACK,
             Measure.ENERGY, most=Energy(100, "Wh"), basis=Basis.STATED_BY_MAKER),
        plim("limit.r602-current", "5A max output per port", (SRC["R602"],), T_USB_PORT, Measure.CURRENT, most=Current(5),
             basis=Basis.STATED_BY_MAKER),
        plim("limit.r602-voltage", "5V, or 12V using USB-PD, per port", (SRC["R602"],), T_USB_PORT, Measure.VOLTAGE,
             least=Voltage(5), most=Voltage(5), basis=Basis.STATED_BY_MAKER,
             or_meets=(Bound(basis=Basis.STATED_BY_MAKER, least=Voltage(12), most=Voltage(12), edges=Edges.ALLOWED),)),
        preq("req.r602-powers", "used to power COTS computing devices and peripheral COTS devices only", (SRC["R602"],),
             T_OTHER_BATTS, ONLY, among=(T_POWERED,), involves=(own(T_COTS_COMPUTER), own(T_PERIPHERAL))),
        preq("req.r602-a", "securely fastened to the ROBOT", (SRC["R602"],), T_OTHER_BATTS, MUST),
        preq("req.r602-b", "connected only using unmodified COTS cables", (SRC["R602"],), T_OTHER_BATTS, MUST))
R605 = preq("req.r605", "Batteries are not ballast", (SRC["R605"], SRC["R601"], SRC["R602"]), T_ROBOT, ONLY,
            among=(T_BATTERY_KIND,), involves=(own(T_BATTERY), own(T_USB_PACK), own(T_DEVICE_BATT), own(T_CMOS_BATT)))
R606 = preq("req.r606", "Secure the battery", (SRC["R606"],), T_BATTERY, MUST)
T_MAIN_BREAKER = thing("thing.main-120a-breaker", "main 120A surface mount circuit breaker", (SRC["R609"], SRC["R612"]), RP, ER, NA,
                       (T_ROBOT,))
R607 = preq("req.r607", "Insulate battery connections", (SRC["R607"],), T_ROBOT, MUST,
            involves=(own(T_BATT_TERMINAL), own(T_MAIN_BREAKER)))
# R608: the only non-electrical sources of energy stored at the start of a MATCH.
# READING: "Non-electrical sources of energy used by the ROBOT (i.e., stored at the start of a MATCH)" names the kind
# the allow-list ranges over; the kind is the words' own (LABEL_NARROWS answered).
T_ENERGY_SOURCE = thing("thing.non-electrical-energy-source", "non-electrical source of energy stored at the start of a MATCH",
                        (SRC["R608"],), RP, ER, NA, (T_ROBOT,))
_R608 = tuple(thing(f"thing.energy-{k}", lab, (SRC["R608"],), RP, ER, NA, (T_ROBOT,)) for k, lab in (
    ("compressed-air", "compressed air stored in the pneumatic system, charged in compliance with R806 and R807"),
    ("center-of-gravity", "a change in the altitude of the ROBOT center of gravity"),
    ("deformation", "storage achieved by deformation of ROBOT parts"),
    ("gas-shocks", "closed-loop COTS pneumatic (gas) shocks"), ("pneumatic-wheels", "air-filled (pneumatic) wheels")))
R608 = preq("req.r608", "Limit non-battery energy", (SRC["R608"],), T_ROBOT, ONLY, among=(T_ENERGY_SOURCE,),
            involves=tuple(own(t) for t in _R608))
# R609: the main power path.
T_MAIN_PATH = thing("thing.main-power-path", "main power connection (battery, SB connectors, main breaker, PD)", (SRC["R609"],), RP,
                    ER, 1, (T_ROBOT,))
T_MAIN_WIRE = thing("thing.main-power-wire", "wire connecting the main power devices", (SRC["R609"],), RP, ER, NA, (T_MAIN_PATH,))
T_MAIN_DEVICE = thing("thing.main-power-path-device", "device or modification on the main power path", (SRC["R609"],), RP, ER, NA,
                      (T_MAIN_PATH,))
T_MONITORING = thing("thing.monitoring-circuitry", "custom high impedance voltage or low impedance current monitoring circuitry",
                     (SRC["R625"], SRC["R609"]), RP, ER, NA, (T_ROBOT,))
T_SB_ADAPTER = thing("thing.sb50-to-sb120-adapter", "SB-50 to SB-120 adapter", (SRC["R609"],), RP, ER, NA, (T_MAIN_PATH,))
T_CABLE_LUG = thing("thing.cable-lug", "termination of wires with appropriate cable lugs", (SRC["R609"],), RP, ER, NA, (T_MAIN_PATH,))
R609 = (plim("limit.r609-wire", "6 AWG (7 SWG or 16 mm2) copper wire or larger", (SRC["R609"],), T_MAIN_WIRE, Measure.WIRE_GAUGE,
             most=WireGauge(6)),
        preq("req.r609-copper", "main power devices connected with copper wire", (SRC["R609"],), T_MAIN_WIRE, MUST),
        plim("limit.r609-connector", "a single pair of Anderson Power Products 2-pole SB type connectors", (SRC["R609"],), T_APP_PAIR,
             Measure.COUNT, least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,)),
        plim("limit.r609-breaker", "a single main 120A surface mount circuit breaker", (SRC["R609"], SRC["R612"]), T_MAIN_BREAKER,
             Measure.COUNT, least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,)),
        plim("limit.r609-breaker-rating", "main 120-Amp circuit breaker", (SRC["R609"],), T_MAIN_BREAKER, Measure.CURRENT,
             least=Current(120), most=Current(120), basis=Basis.STATED_BY_MAKER),
        plim("limit.r609-pd", "a single main power distribution device", (SRC["R609"],), T_PD, Measure.COUNT, least=Count(1),
             most=Count(1), per=(Per.EACH_ROBOT,)),
        preq("req.r609-pd-models", "PD models allowed", (SRC["R609"],), T_ROBOT, ONLY, among=(T_PD,),
             involves=tuple(own(m) for m in PD_MODELS.values())),
        preq("req.r609-no-additional", "No additional devices or modifications, with the exceptions E-G", (SRC["R609"],), T_MAIN_PATH,
             ONLY, among=(T_MAIN_DEVICE,), involves=(own(T_BATTERY), own(T_APP_PAIR), own(T_MAIN_BREAKER), own(T_PD),
                                                     own(T_MONITORING), own(T_SB_ADAPTER), own(T_CABLE_LUG))))
# READING: R609-C prints the main breaker's part numbers (Cooper Bussman, Optifuse): a part number is a name, it stays
# in the quote; R609-F "provided they have been presented for Inspection" is the event's (OUT_EVENT statement).
T_ROBORIO = thing("thing.roborio", "roboRIO (NI roboRIO or roboRIO 2.0)", (SRC["R615"], SRC["R701"]), RP, ER, NA, (T_BRANCH,))
T_RADIO_SUPPLY = thing("thing.radio-power-device", "device supplying power to the wireless bridge", (SRC["R617"], SRC["R616"]), RP, ER,
                       NA, (T_BRANCH, T_PDP_SHARED))
R610 = (preq("req.r610", "1 breaker/fuse per circuit: power sourced solely by a single protected connector pair of the PD",
             (SRC["R610"],), T_ROBOT, MUST, involves=(own(T_BRANCH),), excludes=(own(T_ROBORIO), own(T_RADIO_SUPPLY))),
        preq("req.r610-main-input", "circuits must not connect to the main power input of the PD", (SRC["R610"],), T_ROBOT, MUST_NOT,
             involves=(own(T_PD),)))
T_FRAME = thing("thing.robot-frame", "ROBOT frame", (SRC["R611"],), RP, ER, NA, (T_ROBOT,))
T_APP_PD_POST = thing("thing.app-connector-pd-side-post", "(+) or (-) post within the APP connector attached to the PD",
                      (SRC["R611"],), RP, ER, 2, (T_APP_PAIR,))
R611 = (preq("req.r611", "The ROBOT frame is not a wire", (SRC["R611"],), T_ROBOT, MUST, involves=(own(T_FRAME),)),
        plim("limit.r611-resistance", "more than 120 ohm between the APP connector posts and any point on the ROBOT", (SRC["R611"],),
             T_APP_PD_POST, Measure.RESISTANCE, least=Resistance(120), edges=Edges.BREAKS, reference=own(T_FRAME)))
R612 = preq("req.r612", "Must be able to turn ROBOT on and off safely", (SRC["R612"],), T_MAIN_BREAKER, MUST)
R613 = preq("req.r613", "Electrical system must be inspectable", (SRC["R613"],), T_ROBOT, MUST,
            involves=(own(T_PD), own(T_PD_BREAKER)))
# R614 (and R203's box item I): CUSTOM CIRCUITS at most 24V, COTS PoE injector devices with COTS cables and receiving
# devices excepted. READING: R203's box item I (no circuitry creating more than 24 Volts) yields to R614's PoE
# exception: rule text over box.
T_POE = thing("thing.cots-poe-injector", "COTS Power-over-Ethernet injector device used with COTS cables and receiving devices",
              (SRC["R614"],), RP, ER, NA, (T_CUSTOM,))
R614 = plim("limit.r614", "No high voltage allowed", (SRC["R614"], SRC["R203"]), T_CUSTOM, Measure.VOLTAGE, most=Voltage(24),
            excludes=(T_POE,))
# R615 roboRIO power; R617 the radio's power supply device: a 10A breaker or fuse, no other load (PDP 1.0 shared
# VRM/PCM pairs: up to 20A, and a single PCM may share).
G_BRANCH_LOADS = thing("thing.branch-circuit-loads", "electrical loads on a branch circuit", (SRC["R615"], SRC["R617"]), GR, ER, NA,
                       members=(T_MOTOR_CONTROLLER, T_RELAY, T_PNEU_CONTROLLER, T_VRM, T_CUSTOM, T_FAN, T_SPM, PRD["servo-hub"],
                                PRD["spike"], PRD["ad-relay-12a"], PRD["ad-relay-25a"], PRD["ad-relay-40a"]))
R615 = (preq("req.r615", "roboRIO power input connected directly to a non-switched pair of protected PD terminals", (SRC["R615"],),
             T_ROBORIO, MUST, involves=(own(T_BRANCH),)),
        plim("limit.r615-breaker", "roboRIO circuit: 10A fuse or circuit breaker", (SRC["R615"],), T_PD_BREAKER, Measure.CURRENT,
             least=Current(10), most=Current(10), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, T_BRANCH),
             conditions=(_count_on(T_BRANCH, T_ROBORIO),)),
        plim("limit.r615-no-other-load", "no other electrical load on the roboRIO's breaker or fuse", (SRC["R615"],), G_BRANCH_LOADS,
             Measure.COUNT, most=Count(0), per=(T_BRANCH,), conditions=(_count_on(T_BRANCH, T_ROBORIO),)))
# R616: radio power by radio type (VH-109 at every event but China; OM5P at events held in China).
T_RADIO = thing("thing.wireless-bridge", "wireless bridge (radio)", (SRC["R616"], SRC["R702"]), RP, ER, NA, (T_ROBOT,))
T_VH109 = thing("thing.radio-vh-109", "Vivid Hosting wireless bridge VH-109 (P/N VH-109, WCP-1538)", (SRC["R616"], SRC["R702"]), RP,
                ER, NA, (T_ROBOT,))
T_OM5P = thing("thing.radio-om5p", "OpenMesh radio (OM5P-AN or OM5P-AC)", (SRC["R616"], SRC["R702"]), RP, ER, NA, (T_VRM_12V2A,))
T_RADIO_SOURCE = thing("thing.radio-power-source", "radio power source", (SRC["R616"],), RP, ER, NA, (T_ROBOT,))
_VH_SOURCES = (thing("thing.radio-power-rio-port-injector", "passive injector or modified Ethernet cable into the radio's RIO port, from a PD",
                     (SRC["R616"],), RP, ER, NA, (T_VH109,)),
               thing("thing.radio-power-12v-input", "wired directly to the radio's 12V power input from a PD", (SRC["R616"],), RP, ER,
                     NA, (T_VH109,)))
_OM_SOURCES = (thing("thing.radio-power-vrm-12v-2a", "12V/2A output of a CTR Electronics VRM", (SRC["R616"],), RP, ER, NA, (T_OM5P,)),
               thing("thing.radio-power-rpm-poe", "Ethernet cable between a REV Radio Power Module and the 18-24v PoE port",
                     (SRC["R616"],), RP, ER, NA, (T_OM5P,)))
G_VH_SOURCES = thing("thing.vh-109-power-sources", "VH-109 power sources", (SRC["R616"],), GR, ER, NA, members=_VH_SOURCES)
G_OM_SOURCES = thing("thing.om5p-power-sources", "OM5P power sources", (SRC["R616"],), GR, ER, NA, members=_OM_SOURCES)
G_VRM_LOADS = thing("thing.vrm-12v-2a-loads", "loads on the VRM 12V/2A terminals", (SRC["R616"],), GR, ER, NA,
                    members=(T_OM5P, T_CUSTOM))
R616 = (preq("req.r616-a", "VH-109 radio power from one or both of a, b", (SRC["R616"],), T_VH109, ONLY, among=(T_RADIO_SOURCE,),
             involves=tuple(own(t) for t in _VH_SOURCES), events=(EV_OTHER,)),
        plim("limit.r616-a-count", "VH-109 radio power sourced from at least one", (SRC["R616"],), G_VH_SOURCES, Measure.COUNT,
             least=Count(1), per=(T_VH109,), events=(EV_OTHER,)),
        preq("req.r616-b", "OM5P radio power from only one of a, b (China events only)", (SRC["R616"],), T_OM5P, ONLY,
             among=(T_RADIO_SOURCE,), involves=tuple(own(t) for t in _OM_SOURCES), events=(EV_CHINA,)),
        plim("limit.r616-b-count", "only one of a, b", (SRC["R616"],), G_OM_SOURCES, Measure.COUNT, least=Count(1), most=Count(1),
             per=(T_OM5P,), events=(EV_CHINA,)),
        plim("limit.r616-b-only-load", "the radio the only load on the VRM 12V/2A terminals", (SRC["R616"],), G_VRM_LOADS,
             Measure.COUNT, most=Count(1), per=(T_VRM_12V2A,), conditions=(_count_on(T_VRM_12V2A, T_OM5P),), events=(EV_CHINA,)))
G_SHARED_OTHER = thing("thing.pdp-shared-branch-other-loads", "loads other than the radio supply and a PCM on the shared pair",
                       (SRC["R617"],), GR, ER, NA, members=(T_MOTOR_CONTROLLER, T_RELAY, T_CUSTOM, T_FAN, T_SPM))
R617 = (preq("req.r617", "radio supply connected directly to a non-switched pair of protected PD terminals", (SRC["R617"],),
             T_RADIO_SUPPLY, MUST, involves=(own(T_BRANCH),)),
        plim("limit.r617-breaker", "radio supply circuit: 10A fuse or circuit breaker", (SRC["R617"],), T_PD_BREAKER, Measure.CURRENT,
             least=Current(10), most=Current(10), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, T_BRANCH),
             conditions=(_count_on(T_BRANCH, T_RADIO_SUPPLY),)),
        plim("limit.r617-no-other-load", "no other electrical load on the radio supply's breaker or fuse", (SRC["R617"],),
             G_BRANCH_LOADS, Measure.COUNT, most=Count(0), per=(T_BRANCH,), conditions=(_count_on(T_BRANCH, T_RADIO_SUPPLY),)),
        plim("limit.r617-shared-breaker", "PDP 1.0 shared VRM/PCM pairs: 20A fuse or circuit breaker", (SRC["R617"],), T_PD_BREAKER,
             Measure.CURRENT, most=Current(20), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, T_PDP_SHARED),
             conditions=(_count_on(T_PDP_SHARED, T_RADIO_SUPPLY),)),
        plim("limit.r617-shared-pcm", "a single PCM on the shared VRM/PCM ports", (SRC["R617"],), T_PNEU_CONTROLLER, Measure.COUNT,
             most=Count(1), per=(T_PDP_SHARED,), conditions=(_count_on(T_PDP_SHARED, T_RADIO_SUPPLY),)),
        plim("limit.r617-shared-other", "no other load on the shared pair", (SRC["R617"],), G_SHARED_OTHER, Measure.COUNT,
             most=Count(0), per=(T_PDP_SHARED,), conditions=(_count_on(T_PDP_SHARED, T_RADIO_SUPPLY),)))
T_WIRE = thing("thing.wire", "wire", (SRC["R618"], SRC["R622"]), RP, ER, NA, (T_PD_TERMINAL, T_BRANCH))
R618 = plim("limit.r618", "Only 1 wire shall be connected to each terminal on the PD", (SRC["R618"],), T_WIRE, Measure.COUNT,
            most=Count(1), per=(T_PD_TERMINAL,))
# R619 breakers and R620 fuses in the PD: two allow-lists on the PD, each naming its kind.
_CB = {k: thing(f"thing.pd-breaker-{k}", lab, (SRC["R619"],), RP, ER, NA,
               (T_BRANCH, PD_MODELS["pdp"], PD_MODELS["pdh"]) if k == "atm" else (T_BRANCH,)) for k, lab in (
    ("snap-action-vb3a", "Snap Action VB3-A Series or AT2-A, terminal style F57"), ("snap-action-mx5", "Snap Action MX5-A or MX5-L Series"),
    ("rev-ato", "REV Robotics ATO auto-resetting breaker"), ("ctre-ato", "CTR Electronics ATO auto-resetting breaker"),
    ("atm", "ATM circuit breaker"))}
G_CB_40 = thing("thing.pd-breakers-40a", "PD breakers rated 40A or lower (R619 A-D)", (SRC["R619"],), GR, ER, NA,
                members=tuple(_CB[k] for k in ("snap-action-vb3a", "snap-action-mx5", "rev-ato", "ctre-ato")))
T_ATM_FUSE_PDP = thing("thing.pd-fuse-atm-pdp", "ATM style fuse in the PDP", (SRC["R620"],), RP, ER, NA, (PD_MODELS["pdp"], T_BRANCH))
T_ATM_FUSE_PDH = thing("thing.pd-fuse-atm-pdh", "ATM style fuse in the PDH", (SRC["R620"],), RP, ER, NA, (PD_MODELS["pdh"], T_BRANCH))
T_ATC_FUSE = thing("thing.pd-fuse-atc-ato", "ATC/ATO style fuse", (SRC["R620"],), RP, ER, NA, tuple(PD_MODELS.values()) + (T_BRANCH,))
# READING: R620-C "with the exception of a single 20A fuse for powering a PCM or PH": an item beside the general ATM
# kind, picked out by its rating (a Dimension), counted once per robot, and only on a branch that holds a PCM or PH
# (`patterns 15 A if it feeds the pump`). R619-E's ATM breakers "less than or equal to the fuses permitted per R620" share
# those bounds.
T_PDH_20A = thing("thing.pdh-single-20a-fuse", "single 20A fuse in the PDH for powering a PCM or PH", (SRC["R620"],), RP, ER, NA,
                  (PD_MODELS["pdh"], T_BRANCH))
D_PDH_20A = dim("dim.pdh-single-20a-fuse", "20A", (SRC["R620"],), T_PDH_20A, Measure.CURRENT,
                Band(nominal=Current(20), least=NS, most=NS, exactness=Exactness.EXACT))
R619 = (preq("req.r619", "Only use specified circuit breakers in a PD", (SRC["R619"],), T_PD, ONLY, among=(T_PD_CB,),
             involves=tuple(own(t) for t in _CB.values())),
        plim("limit.r619-a-d", "40A rating or lower", (SRC["R619"],), G_CB_40, Measure.CURRENT, most=Current(40),
             basis=Basis.STATED_BY_MAKER),
        plim("limit.r619-e-pdh", "ATM circuit breaker in the PDH: no more than the ATM fuses permitted", (SRC["R619"], SRC["R620"]),
             _CB["atm"], Measure.CURRENT, most=Current(15), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, PD_MODELS["pdh"])),
        preq("req.r619-e-pdp", "ATM circuit breaker in the PDP: no more than the value printed on its fuse holder",
             (SRC["R619"], SRC["R620"]), _CB["atm"], MUST, involves=(own(PD_MODELS["pdp"]),)))
R620 = (preq("req.r620", "Only use specified fuses in PD", (SRC["R620"],), T_PD, ONLY, among=(T_PD_FUSE,),
             involves=(own(T_ATM_FUSE_PDP), own(T_ATM_FUSE_PDH), own(T_ATC_FUSE), own(T_PDH_20A))),
        preq("req.r620-a", "PDP ATM fuses matching the value printed on the corresponding fuse holder", (SRC["R620"],),
             T_ATM_FUSE_PDP, MUST, involves=(own(PD_MODELS["pdp"]),)),
        plim("limit.r620-b", "ATC/ATO style fuses with values 10A or lower", (SRC["R620"],), T_ATC_FUSE, Measure.CURRENT,
             most=Current(10), basis=Basis.STATED_BY_MAKER),
        plim("limit.r620-c", "PDH ATM style fuses with values 15A or lower", (SRC["R620"],), T_ATM_FUSE_PDH, Measure.CURRENT,
             most=Current(15), basis=Basis.STATED_BY_MAKER),
        plim("limit.r620-c-single", "a single 20A fuse", (SRC["R620"],), T_PDH_20A, Measure.COUNT, most=Count(1),
             per=(Per.EACH_ROBOT,)),
        plim("limit.r620-c-pcm", "the 20A fuse powering a PCM or PH", (SRC["R620"],), T_PNEU_CONTROLLER, Measure.COUNT,
             least=Count(1), per=(T_BRANCH,), conditions=(_count_on(T_BRANCH, T_PDH_20A),)))
# R621 / Table 8-3: per branch circuit kind, the largest breaker or fuse and how many devices one breaker supplies
# (`patterns per breaker`): a loop over the table's rows.
T_ADAPTER = thing("thing.motor-power-adapter-board", "motor power adapter board (WCP-1380, WCP-1903, WCP-1904, RF-4003, RF-4004, RF-4005)",
                  (SRC["R621"], TAB["Table 8-4"]), RP, ER, NA, (T_BRANCH,))
T_SERVO_MODULES = thing("thing.servo-power-module-or-hub", "Servo Power Module/Servo Hub", (TAB["Table 8-3"],), GR, ER, NA,
                        members=(T_SPM, PRD["servo-hub"]))
T_VRM_PCM = thing("thing.additional-vrm-pcm-ph", "Additional VRM (non-radio)/Additional PCM/PH (non-compressor)", (TAB["Table 8-3"],),
                  GR, ER, NA, members=(T_VRM, T_PNEU_CONTROLLER))
_T83_KINDS = {"Motor Controller": T_MOTOR_CONTROLLER, "CUSTOM CIRCUIT": T_CUSTOM, "Automation Direct Relay 40A": PRD["ad-relay-40a"],
              "Fans permitted": T_FAN, "Spike Relay Module": PRD["spike"], "Automation Direct Relay 25A": PRD["ad-relay-25a"],
              "PCM/PH": T_PNEU_CONTROLLER, "Servo Power Module": T_SERVO_MODULES, "Additional VRM": T_VRM_PCM,
              "Automation Direct Relay 12A": PRD["ad-relay-12a"]}
_T83 = (SRC["R621"], TAB["Table 8-3"])
R621 = [plim("limit.r621-one-protection", "1 and only 1 circuit breaker or fuse on the PD per branch circuit", _T83, T_PD_BREAKER,
             Measure.COUNT, least=Count(1), most=Count(1), per=(T_BRANCH,))]
for _r in find_table(MD, "Table 8-3")["rows"][1:]:
    _name, _value, _qty = _r["values"][0], _r["values"][1], _r["values"][2]
    _kind = next(v for k, v in _T83_KINDS.items() if _name.startswith(k))
    _amps = int(re.search(r"(\d+)A", _value).group(1))
    _key = _slug(_name)[:40]
    # READING: "PCM/PH – with compressor": the branch holds a pneumatics controller with a compressor on it (a COUNT
    # condition per the branch), not a Thing per label (`patterns holds`).
    _conds = (_count_on(T_BRANCH, _kind),) + ((_count_on(T_BRANCH, T_COMPRESSOR),) if _name.startswith("PCM/PH") else ())
    R621.append(plim(f"limit.r621-{_key}-breaker", f"{_name[:60]}: {_value}", _T83, T_PD_BREAKER, Measure.CURRENT,
                     most=Current(_amps), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, T_BRANCH), conditions=_conds))
    if _qty.strip() != "No limit":
        _n = int(re.match(r"\d+", _qty.strip()).group(0))
        # READING: R621's exception, "devices downstream of a permitted motor power adapter board placed between the PD
        # and a motor controller": the 1-per-breaker count of motor controllers holds on a branch with no such board.
        _extra = (Measured(subject=T_ADAPTER, measure=Measure.COUNT, basis=Basis.MEASURED, per=(T_BRANCH,), least=Unbounded.UNBOUNDED,
                           most=Count(0), edges=Edges.ALLOWED),) if _kind is T_MOTOR_CONTROLLER else ()
        R621.append(plim(f"limit.r621-{_key}-quantity", f"{_name[:60]}: {_qty} per breaker", _T83, _kind, Measure.COUNT,
                         most=Count(_n), per=(T_BRANCH,), conditions=_extra + (
                             (_count_on(T_BRANCH, T_COMPRESSOR),) if _name.startswith("PCM/PH") else ())))
R621 = tuple(R621)
# R622 / Table 8-4: minimum wire size by what protects the circuit. Rows that overlap ("<=10A fuse" and "<=2A fuse")
# are read as disjoint bands, the narrower row governing its band (`patterns overlap`); a merged cell over rows of
# different conditions is one Limit per row (`patterns merged`). Wires "originally attached to legal devices",
# powered by the smallest fuse or breaker that permits proper operation, are left out (a part state, copy by copy).
ACH_DEVICE_WIRE = ach("ach.device-wire-on-smallest-breaker", "wire originally attached to a legal device, on the smallest working breaker",
                      (SRC["R622"],), Actor.PART, OBS(nature=STATE, judged_by=INSP, involves=(T_WIRE, T_PD_BREAKER)))
T_SIGNAL_CIRCUIT = thing("thing.signal-level-circuit", "SIGNAL LEVEL circuit", (GLO["SIGNAL LEVEL"], TAB["Table 8-4"]), RP, ER, NA,
                         (T_ROBOT,))
D_SIGNAL = (dim("dim.signal-level-draw", "draws 1A or less continuous", (GLO["SIGNAL LEVEL"], TAB["Table 8-4"]), T_SIGNAL_CIRCUIT,
                Measure.CURRENT, Band(nominal=NS, least=NS, most=Current(1), exactness=Exactness.EXACT)),)
_WIRE_KINDS = {k: thing(f"thing.wire-{k}", lab, (SRC["R622"], TAB["Table 8-4"]), RP, ER, NA, part) for k, lab, part in (
    ("pdp-dedicated-to-vrm-pcm", "wire between the PDP dedicated terminals and the VRM/RPM or PCM/PH", (PD_MODELS["pdp"],)),
    ("compressor-output", "compressor output wire from the PCM/PH", (T_PNEU_COMP_OUT,)),
    ("adapter-board-output", "wire on a motor power adapter board protected circuit", (T_ADAPTER,)),
    ("vrm-2a", "wire on a VRM 2A circuit", (T_VRM,)),
    ("vh-109-passthrough", "wire of the VH-109 passthrough per R626", (T_VH109,)),
    ("roborio-pwm", "wire on a roboRIO PWM port output", (T_ROBORIO,)),
    ("signal-level", "wire of a SIGNAL LEVEL circuit", (T_SIGNAL_CIRCUIT,)))}


def _prot(kind, least=None, most=None):
    """Conditions on the branch's breaker or fuse rating: a band (least BREAKS, most ALLOWED), one condition per edge."""
    out = []
    if most is not None:
        out.append(Measured(subject=kind, measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER, per=(T_BRANCH,),
                            least=Unbounded.UNBOUNDED, most=Current(most), edges=Edges.ALLOWED))
    if least is not None:
        out.append(Measured(subject=kind, measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER, per=(T_BRANCH,),
                            least=Current(least), most=Unbounded.UNBOUNDED, edges=Edges.BREAKS))
    return tuple(out)


_T84 = (SRC["R622"], TAB["Table 8-4"])
_T84_BANDS = {  # first words of a Table 8-4 application row -> (subject, conditions)
    "31 – 40A breaker": (T_WIRE, _prot(T_PD_CB, 30, 40)), "21 – 30A breaker": (T_WIRE, _prot(T_PD_CB, 20, 30)),
    "6 – 20A breaker": (T_WIRE, _prot(T_PD_CB, 5, 20)), "11-20A fuse": (T_WIRE, _prot(T_PD_FUSE, 10, 20)),
    "Between the PDP dedicated": (_WIRE_KINDS["pdp-dedicated-to-vrm-pcm"], ()),
    "Compressor outputs": (_WIRE_KINDS["compressor-output"], ()),
    "Motor power adapter board": (_WIRE_KINDS["adapter-board-output"], ()),
    "≤5A breaker": (T_WIRE, _prot(T_PD_CB, None, 5)), "≤10A fuse": (T_WIRE, _prot(T_PD_FUSE, 2, 10)),
    "VRM 2A circuits": (_WIRE_KINDS["vrm-2a"], ()), "≤2A fuse": (T_WIRE, _prot(T_PD_FUSE, 1, 2)),
    "VH-109 Passthrough": (_WIRE_KINDS["vh-109-passthrough"], ()), "roboRIO PWM port outputs": (_WIRE_KINDS["roborio-pwm"], ()),
    "≤1A fuse": (T_WIRE, _prot(T_PD_FUSE, None, 1)), "SIGNAL LEVEL circuits": (_WIRE_KINDS["signal-level"], ())}
R622 = [preq("req.r622", "Use appropriately sized insulated copper wire (SIGNAL LEVEL cables need not be copper)", (SRC["R622"],),
             T_ROBOT, MUST, involves=(own(T_WIRE),))]
for _r in find_table(MD, "Table 8-4")["rows"][1:]:
    _awg = int(re.match(r"(\d+) AWG", _r["values"][1]).group(1))
    for _entry in _r["cells"][0]["entries"]:
        _subject, _conds = next(v for k, v in _T84_BANDS.items() if _entry.startswith(k))
        R622.append(plim(f"limit.r622-{_slug(_entry)[:40]}", f"{_entry[:70]}: {_awg} AWG", _T84, _subject, Measure.WIRE_GAUGE,
                         most=WireGauge(_awg), per=(Per.EACH_ITEM, T_BRANCH) if _conds else (Per.EACH_ITEM,),
                         conditions=_conds, excludes=(ACH_DEVICE_WIRE,) if _subject is T_WIRE else ()))
# READING: Table 8-4's 24 AWG and 26 AWG cells also allow "Cat5e/6/7/8 cable, 2 pairs total (1 pair V+, 1 pair
# ground)" and "single pair total": a cable kind of its own (not a wire of a gauge), with its count of pairs.
T_CAT_CABLE = thing("thing.cat5e-cable", "Cat5e/6/7/8 cable", (SRC["R626"],), RP, ER, NA, (T_ROBOT,))
T_CAT_2 = thing("thing.cat5e-cable-24awg-alternative", "Cat5e/6/7/8 cable (24 AWG alternative)", (SRC["R622"], TAB["Table 8-4"]), RP,
                ER, NA, (_WIRE_KINDS["vrm-2a"], _WIRE_KINDS["vh-109-passthrough"]))
T_CAT_1 = thing("thing.cat5e-cable-26awg-alternative", "Cat5e/6/7/8 cable (26 AWG alternative)", (SRC["R622"], TAB["Table 8-4"]), RP,
                ER, NA, (_WIRE_KINDS["roborio-pwm"],))
T_CAT_PAIR = thing("thing.cat5e-cable-pair", "conductor pair of a Cat5e/6/7/8 cable", (TAB["Table 8-4"],), RP, ER, NA,
                   (T_CAT_2, T_CAT_1))
R622 += [plim("limit.r622-cat-two-pairs", "Cat5e/6/7/8 cable, 2 pairs total (1 pair V+, 1 pair ground)", _T84, T_CAT_PAIR,
              Measure.COUNT, least=Count(2), most=Count(2), per=(T_CAT_2,)),
         plim("limit.r622-cat-single-pair", "Cat5e/6/7/8 cable, single pair total", _T84, T_CAT_PAIR, Measure.COUNT,
              least=Count(1), most=Count(1), per=(T_CAT_1,))]
R622 = tuple(R622)
R623 = preq("req.r623", "Use only appropriate connectors: the entire electrical pathway appropriately gauged/rated", (SRC["R623"],),
            T_BRANCH, MUST)
# R624: wire colors, an allow-list of qualities of each kind of wire (`patterns qualities`).
# READING: "non-SIGNAL LEVEL wiring with a constant polarity (i.e., except for outputs of relay modules, motor
# controllers, or sensors)": the two kinds named are the wires on positive and on common/negative connections;
# wires originally attached to legal devices (and their same-color extensions) and Ethernet cable in PoE cables are
# other kinds (C, D), which these lists neither allow nor forbid.
# The wiring R624 binds is typed by where it sits: the constant-polarity power wiring of the main power path and of
# the branch circuits (PD to device). Outputs of relay modules, motor controllers and sensors, and SIGNAL LEVEL
# circuits, are wires of other Things (part of those devices or of the SIGNAL LEVEL circuit), not of these kinds.
T_WIRE_POS = thing("thing.wire-positive", "positive conductor of the power wiring", (SRC["R624"],), RP, ER, NA,
                   (T_BRANCH, T_MAIN_PATH))
T_WIRE_NEG = thing("thing.wire-negative", "common or negative conductor of the power wiring", (SRC["R624"],), RP, ER, NA,
                   (T_BRANCH, T_MAIN_PATH))
_POS_COLORS = tuple(ach(f"ach.wire-positive-{_slug(c)}", f"positive wire color-coded {c}", (SRC["R624"],), Actor.PART,
                        OBS(nature=STATE, judged_by=INSP, involves=(T_WIRE_POS,)))
                    for c in ("red", "yellow", "white", "brown", "black-with-stripe"))
_NEG_COLORS = tuple(ach(f"ach.wire-negative-{c}", f"negative wire color-coded {c}", (SRC["R624"],), Actor.PART,
                        OBS(nature=STATE, judged_by=INSP, involves=(T_WIRE_NEG,))) for c in ("black", "blue"))
R624 = (preq("req.r624-a", "positive connections red, yellow, white, brown, or black-with-stripe", (SRC["R624"],), T_ROBOT, ONLY,
             among=(T_WIRE_POS,), involves=tuple(own(s) for s in _POS_COLORS)),
        preq("req.r624-b", "common or negative side black or blue", (SRC["R624"],), T_ROBOT, ONLY, among=(T_WIRE_NEG,),
             involves=tuple(own(s) for s in _NEG_COLORS)))
ACH_MONITOR_OK = ach("ach.monitoring-inconsequential", "monitoring circuitry whose effect on ROBOT outputs is inconsequential",
                     (SRC["R625"],), Actor.PART, OBS(nature=STATE, judged_by=INSP, involves=(T_MONITORING,)))
# READING: R625's box names the one allowed filter: a non-polarized capacitor across a motor's power leads (its
# polarity is the inspectors' to see; LABEL_NARROWS answered).
T_FILTER_CAP = thing("thing.noise-filter-capacitor", "non-polarized capacitor across a motor's power leads", (SRC["R625"],), RP, ER,
                     NA, (T_ROBOT,))
R625 = (preq("req.r625", "Don't modify critical power paths", (SRC["R625"],), T_CUSTOM, MUST_NOT, excludes=(own(ACH_MONITOR_OK),)),
        plim("limit.r625-filter", "1 microfarad (1 uF) or less, non-polarized, capacitor", (SRC["R625"],), T_FILTER_CAP,
             Measure.CAPACITANCE, most=Capacitance(1, "uF"), basis=Basis.STATED_BY_MAKER))
# R626: the VH-109 PoE output, only under A-C.
T_POE_OUT_DEVICE = thing("thing.vh-109-poe-output-device", "device powered by the VH-109 PoE output", (SRC["R626"],), RP, ER, NA,
                         (T_VH109,))
T_VH_12V_WIRE = thing("thing.vh-109-12v-input-wire", "wire to the VH-109 12V input terminals", (SRC["R626"],), RP, ER, NA, (T_VH109,))
_POE_USED = _count_on(T_VH109, T_POE_OUT_DEVICE)
R626 = (preq("req.r626-a", "a COTS device or COTS adapter connected to a single COTS device", (SRC["R626"],), T_POE_OUT_DEVICE, MUST),
        plim("limit.r626-a", "current draw 2A or less at 12V", (SRC["R626"],), T_POE_OUT_DEVICE, Measure.CURRENT, most=Current(2),
             basis=Basis.STATED_BY_MAKER, conditions=(at_volts(T_POE_OUT_DEVICE, 12),)),
        preq("req.r626-b", "connection made using standard Cat5e/6/7/8 cable", (SRC["R626"],), T_POE_OUT_DEVICE, MUST,
             involves=(own(T_CAT_CABLE),)),
        plim("limit.r626-c", "VH-109 powered using the 12V input terminals with 18AWG wire or larger", (SRC["R626"],), T_VH_12V_WIRE,
             Measure.WIRE_GAUGE, most=WireGauge(18), per=(Per.EACH_ITEM, T_VH109), conditions=(_POE_USED,)),
        plim("limit.r626-c-present", "VH-109 powered using the 12V input terminals", (SRC["R626"],), T_VH_12V_WIRE, Measure.COUNT,
             least=Count(1), per=(T_VH109,), conditions=(_POE_USED,)))

# ---- 8.7 Control, Command & Signals System
def creq(ident, label, sources, actor, must, **kw) -> Requirement:
    return req(ident, label, tuple(sources), actor, must, when=(INSPECTION,), judged_by=INSP, **kw)


T_MAIN_CONTROLLER = thing("thing.robot-controller", "ROBOT controller", (SRC["R701"],), RP, ER, NA, (T_ROBOT,))
T_ROBORIO_1 = thing("thing.roborio-1", "NI roboRIO (P/N am3000)", (SRC["R701"],), RP, ER, NA, (T_ROBOT,))
T_ROBORIO_2 = thing("thing.roborio-2", "NI roboRIO 2.0 (P/N am3000a)", (SRC["R701"],), RP, ER, NA, (T_ROBOT,))
T_RIO_IMAGE = thing("thing.roborio-image", "roboRIO image", (SRC["R701"],), RP, ER, NA, (T_ROBORIO,))
R701 = (creq("req.r701", "Control the ROBOT with a roboRIO", (SRC["R701"],), T_ROBOT, ONLY, among=(T_MAIN_CONTROLLER,),
             involves=(own(T_ROBORIO_1), own(T_ROBORIO_2))),
        limit("limit.r701-count", "1 programmable roboRIO", (SRC["R701"],), T_ROBORIO, Measure.COUNT, least=Count(1), most=Count(1),
              per=(Per.EACH_ROBOT,)),
        limit("limit.r701-image", "image version 2026_v1.2 or later", (SRC["R701"],), T_RIO_IMAGE, Measure.VERSION,
              least=Version(2026, 1, 2)))
R702 = (creq("req.r702", "Communicate with the ROBOT with the specified radio: 1 Vivid Hosting VH-109", (SRC["R702"],), T_ROBOT, ONLY,
             among=(T_RADIO,), involves=(own(T_VH109),), events=(EV_OTHER,)),
        limit("limit.r702-count", "1 Vivid Hosting wireless bridge", (SRC["R702"],), T_VH109, Measure.COUNT, least=Count(1),
              most=Count(1), per=(Per.EACH_ROBOT,), events=(EV_OTHER,)),
        creq("req.r702-china", "Events held in China: an OpenMesh (OM5P-AN or OM5P-AC) radio", (SRC["R702"],), T_ROBOT, ONLY,
             among=(T_RADIO,), involves=(own(T_OM5P),), events=(EV_CHINA,)),
        creq("req.r702-key", "wireless bridge configured with the encryption key for the team number", (SRC["R702"],), T_RADIO, MUST))
# R703: the roboRIO Ethernet port's connection, by radio revision (a Measured VERSION condition on the radio).
T_RIO_ETH = thing("thing.roborio-ethernet-connection", "roboRIO Ethernet port connection", (SRC["R703"],), RP, ER, NA, (T_ROBORIO,))
_ETH = {k: thing(f"thing.roborio-ethernet-{k}", lab, (SRC["R703"],), RP, ER, NA, (T_ROBORIO,)) for k, lab in (
    ("rio-direct", "to the radio port labeled RIO, directly"), ("rio-pigtail", "to the RIO port via a Cat5 Ethernet pigtail"),
    ("rio-poe-injector", "to the RIO port via a passive PoE injector cable or adapter"),
    ("rio-wires-removed", "to the RIO port via an Ethernet cable with the appropriate wires removed on the roboRIO end"),
    ("aux", "to the radio port labeled AUX 1 or AUX 2"), ("om5p-poe-port", "to the OM5P port labeled 18-24v PoE"))}
ACH_AUX_DIP_OFF = ach("ach.radio-aux-port-dip-switch-off", "AUX port with its DIP switch in the off (default) position", (SRC["R703"],),
                      Actor.PART, OBS(nature=STATE, judged_by=INSP, involves=(_ETH["aux"],)))


def _radio_rev(v):
    return Measured(subject=T_VH109, measure=Measure.VERSION, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=v, most=v,
                    edges=Edges.ALLOWED)


R703 = (creq("req.r703-a", "VH-109 v1.5: to the port labeled RIO", (SRC["R703"],), T_ROBORIO, ONLY, among=(T_RIO_ETH,),
             involves=(own(_ETH["rio-direct"]), own(_ETH["rio-pigtail"]), own(_ETH["rio-poe-injector"])),
             conditions=(_radio_rev(Version(1, 5)),), events=(EV_OTHER,)),
        creq("req.r703-b", "VH-109 v1.0: RIO port via injector or trimmed cable, or AUX 1/AUX 2 with the DIP switch off",
             (SRC["R703"],), T_ROBORIO, ONLY, among=(T_RIO_ETH,),
             involves=(own(_ETH["rio-poe-injector"]), own(_ETH["rio-wires-removed"]), own(ACH_AUX_DIP_OFF)),
             conditions=(_radio_rev(Version(1, 0)),), events=(EV_OTHER,)),
        creq("req.r703-c", "OM5P radios (China events only): to the 18-24v PoE port", (SRC["R703"],), T_ROBORIO, ONLY,
             among=(T_RIO_ETH,), involves=(own(_ETH["om5p-poe-port"]),), events=(EV_CHINA,)))
# R704 / Table 8-5: bandwidth by radio, and the open ports (`patterns port`: one Limit on a GROUPING of the kinds the
# table prints, a Bound per entry, `only` naming the kinds of each entry; each number once).
T_LINK = thing("thing.robot-console-communication", "communication between the ROBOT and the OPERATOR CONSOLE", (SRC["R704"],), RP,
               ER, NA, (T_ROBOT,))
PORT_KINDS = {k: thing(f"thing.port-{k.lower()}", f"{k} port used to communicate with the ROBOT", (SRC["R704"], TAB["Table 8-5"]),
                       RP, ER, NA, (T_LINK,)) for k in ("UDP", "TCP", "HTTP")}
T_PORTS = thing("thing.robot-communication-ports", "network ports used between the ROBOT and the OPERATOR CONSOLE",
                (SRC["R704"], TAB["Table 8-5"]), GR, ER, NA, members=tuple(PORT_KINDS.values()))
_PORT_ROWS = []
for _r in find_table(MD, "Table 8-5")["rows"][1:]:
    _m = re.match(r"([A-Z/]+) (\d+)(?:-(\d+))?", _r["values"][0])
    _kinds = tuple(PORT_KINDS[k] for k in _m.group(1).split("/"))
    _PORT_ROWS.append((int(_m.group(2)), int(_m.group(3) or _m.group(2)), _kinds))
R704 = (limit("limit.r704-a", "7.0Mbits/second for Vivid Hosting wireless bridge radios", (SRC["R704"],), T_LINK, Measure.DATA_RATE,
              most=DataRate(Fraction("7.0"), "Mbit/s"), events=(EV_OTHER,)),
        limit("limit.r704-b", "4.0Mbits/second for OpenMesh radios", (SRC["R704"],), T_LINK, Measure.DATA_RATE,
              most=DataRate(Fraction("4.0"), "Mbit/s"), events=(EV_CHINA,)),
        limit("limit.r704-ports", "restricted to network ports listed in Table 8-5", (SRC["R704"], TAB["Table 8-5"]), T_PORTS,
              Measure.ID_NUMBER, basis=Basis.SETTING, least=IdNumber(_PORT_ROWS[0][0]), most=IdNumber(_PORT_ROWS[0][1]),
              only=_PORT_ROWS[0][2], or_meets=tuple(Bound(basis=Basis.SETTING, least=IdNumber(a), most=IdNumber(b),
                                                          edges=Edges.ALLOWED, only=k if len(k) < 3 else ())
                                                    for a, b, k in _PORT_ROWS[1:])))
R705 = creq("req.r705", "Configure devices for your team number", (SRC["R705"],), T_ROBOT, MUST,
            involves=(own(T_ROBORIO), own(T_RADIO)))
R706 = creq("req.r706", "Don't bypass the ARENA network", (SRC["R706"],), T_ROBOT, MUST, involves=(own(T_CONSOLE),))
T_WIRELESS = thing("thing.wireless-communication", "wireless communication to, from, or within the ROBOT", (SRC["R707"],), RP, ER, NA,
                   (T_ROBOT,))
T_RFID = thing("thing.rfid-nfc-within-robot", "RFID or NFC systems used exclusively within the ROBOT", (SRC["R707"],), RP, ER, NA,
               (T_ROBOT,))
R707 = creq("req.r707", "Limited wireless allowed", (SRC["R707"],), T_ROBOT, ONLY, among=(T_WIRELESS,),
            involves=(own(T_RADIO), own(T_LOC_TAG), own(T_RFID)))
R708 = creq("req.r708", "Wireless bridge must be visible", (SRC["R708"],), T_RADIO, MUST)
T_RSL_KIND = thing("thing.rsl", "ROBOT Signal Light (RSL)", (SRC["R709"],), RP, ER, NA, (T_ROBOT,))
T_RSL_855 = thing("thing.rsl-855pb-b12me522", "RSL P/N 855PB-B12ME522", (SRC["R709"],), RP, ER, NA, (T_ROBOT,))
T_RSL_AM = thing("thing.rsl-am-3583", "RSL P/N am-3583", (SRC["R709"],), RP, ER, NA, (T_ROBOT,))
T_RSLS = thing("thing.rsls", "RSLs (855PB-B12ME522 and/or am-3583)", (SRC["R709"],), GR, ER, NA, members=(T_RSL_855, T_RSL_AM))
R709 = (creq("req.r709", "ROBOTS must have a signal light: the listed RSLs only", (SRC["R709"],), T_ROBOT, ONLY, among=(T_RSL_KIND,),
             involves=(own(T_RSL_855), own(T_RSL_AM))),
        limit("limit.r709-count", "at least 1, but no more than 2, RSL", (SRC["R709"],), T_RSLS, Measure.COUNT, least=Count(1),
              most=Count(2), per=(Per.EACH_ROBOT,)),
        creq("req.r709-a", "easily visible while standing 36.0in away from at least one side", (SRC["R709"],), T_RSLS, MUST),
        creq("req.r709-b", "connected to the RSL supply terminals on the roboRIO", (SRC["R709"],), T_RSLS, MUST,
             involves=(own(T_ROBORIO),)),
        creq("req.r709-c", "855PB-B12ME522 wired for solid light operation (jumper between La and Lb)", (SRC["R709"],), T_RSL_855,
             MUST))
# R710: control system devices may not be modified except as A-U: an allow-list of states of those devices.
T_MXP_LINK = thing("thing.mxp-connection", "connection of a power regulating device controlled via the MXP", (SRC["R713"],), RP, ER,
                   NA, (T_ROBORIO,))
_MXP = tuple(thing(f"thing.mxp-{_slug(lab)[:30]}", lab, (SRC["R713"],), RP, ER, NA, (T_ROBORIO,)) for lab in (
    "directly to any PWM pins", "via a network of PASSIVE CONDUCTORS used to extend the PWM pins"))
_MXP_ACTIVE = tuple(thing(f"thing.mxp-active-{_slug(lab)}", lab, (SRC["R713"],), RP, ER, NA, (T_MXP_LINK,)) for lab in (
    "Kauai Labs navX MXP", "Kauai Labs navX2 MXP", "RCAL MXP Daughterboard", "REV Robotics RIOduino", "REV Robotics Digit Board",
    "West Coast Products Spartan Sensor Board", "Huskie Robotics HUSKIE 2.0 Board"))
G_MXP_ACTIVE = thing("thing.mxp-approved-active-devices", "approved ACTIVE DEVICES (R713-C)", (SRC["R713"],), GR, ER, NA,
                     members=_MXP_ACTIVE)
T_DS_SOFTWARE = thing("thing.driver-station-software", "Driver Station Software", (SRC["R710"], SRC["R901"]),
                      ThingKind.TEAM_EQUIPMENT, ET, NA, (T_CONSOLE,))
T_RPM = thing("thing.radio-power-module", "REV Radio Power Module (RPM)", (SRC["R710"], SRC["R616"]), RP, ER, NA, (T_BRANCH,))
T_CONTROL_DEVICES = thing("thing.control-system-devices", "control system devices (R710)", (SRC["R710"],), GR, ER, NA,
                          members=(T_DS_SOFTWARE, T_ROBORIO, T_PD, T_PNEU_CONTROLLER, T_VRM, T_RPM, T_RSL_KIND, T_MAIN_BREAKER,
                                   T_MOTOR_CONTROLLER, G_MXP_ACTIVE, T_RELAY, T_RADIO, T_PD_BREAKER, T_SPM, PRD["servo-hub"],
                                   T_ADAPTER, T_BATTERY_KIND))
_R710 = ("not tampered with, modified, or adjusted", "user programmable code in the roboRIO customized",
         "motor controllers calibrated as described in owner's manuals", "fans attached to motor controllers",
         "Spike fuse replaced with a VB3A-20A breaker when powering the compressor", "wires connected via standard connection points",
         "fasteners used to attach the device or secure cables", "thermal interface material", "labeling applied",
         "jumpers changed from their default location", "Jaguar limit switch jumpers removed", "firmware updated with manufacturer firmware",
         "integral motor controller wires cut, stripped, connectorized", "repaired with identical performance and specifications",
         "Talon SRX or Talon FX data port cover removed", "electrical tape on the wireless bridge's aluminum plate",
         "PDP input terminal cover omitted", "roboRIO 2.0 SD card replaced", "insulating material added to exposed conductors",
         "control system power terminal blocks replaced with functional equivalents", "tape applied for debris protection",
         "VH-109 v1.0 upgraded to v1.5 with manufacturer materials")
R710_STATES = tuple(ach(f"ach.r710-{'unmodified' if i == 0 else chr(96 + i)}", lab, (SRC["R710"],), Actor.PART,
                        OBS(nature=STATE, judged_by=INSP, involves=(T_CONTROL_DEVICES,))) for i, lab in enumerate(_R710))
R710 = creq("req.r710", "Only specified modifications to control system devices permitted", (SRC["R710"],), T_ROBOT, ONLY,
            among=(T_CONTROL_DEVICES,), involves=tuple(own(s) for s in R710_STATES))
R711 = creq("req.r711", "Don't connect motor outputs to roboRIO", (SRC["R711"],), T_ROBORIO, MUST_NOT)
R712 = creq("req.r712", "Control PWM controllers from the roboRIO", (SRC["R712"],), T_ROBOT, MUST, involves=(own(T_ROBORIO),))
R713 = (creq("req.r713", "Only approved MXP devices can control actuators", (SRC["R713"],), T_ROBORIO, ONLY, among=(T_MXP_LINK,),
             involves=tuple(own(t) for t in _MXP + _MXP_ACTIVE)),
        limit("limit.r713-c", "via 1 approved ACTIVE DEVICE", (SRC["R713"],), G_MXP_ACTIVE, Measure.COUNT, most=Count(1),
              per=(T_MXP_LINK,)))
T_CAN_BUS = thing("thing.can-bus", "CAN bus connection to the roboRIO", (SRC["R714"], SRC["R717"]), RP, ER, NA, (T_ROBORIO,))
T_CAN_BUILTIN = thing("thing.roborio-built-in-can", "built-in CAN on the roboRIO", (SRC["R715"], SRC["R714"]), RP, ER, NA, (T_ROBORIO,))
T_CANIVORE = thing("thing.canivore", "CTR Electronics CANivore USB-to-CAN adapter (P/N 21-678682, WCP-1522)", (SRC["R717"],), RP, ER, NA,
                   (T_ROBORIO,))
R714 = (creq("req.r714", "CAN motor controllers controlled from the roboRIO via PWM or CAN bus", (SRC["R714"], SRC["R717"]),
             T_MOTOR_CONTROLLER, ONLY, among=(T_CAN_BUS,), involves=(own(T_CAN_BUILTIN), own(T_CANIVORE))),
        creq("req.r714-not-both", "PWM and CAN not wired simultaneously on the same device", (SRC["R714"],), T_MOTOR_CONTROLLER,
             MUST_NOT))
R715 = creq("req.r715", "Control PCM, PH, and Servo Hub from roboRIO via the built-in CAN", (SRC["R715"],), T_ROBOT, MUST,
            involves=(own(T_PNEU_CONTROLLER), own(PRD["servo-hub"]), own(T_CAN_BUILTIN)))
R716 = creq("req.r716", "Don't alter the CAN bus", (SRC["R716"],), T_ROBOT, MUST_NOT, involves=(own(T_CAN_BUS),))

# ---- 8.8 Pneumatic System. Section sentence: the rules "apply at all times while at the event": Stage.ALWAYS, citing 8.8.
S88 = (SEC["8.8"],)


def nlim(ident, label, sources, subject, measure, **kw) -> Limit:
    return limit(ident, label, tuple(sources) + S88, subject, measure, when=(ALWAYS,), **kw)


def nreq(ident, label, sources, actor, must, **kw) -> Requirement:
    return req(ident, label, tuple(sources) + S88, actor, must, when=(ALWAYS,), judged_by=INSP, **kw)


T_PNEU_ITEM = thing("thing.pneumatic-item", "pneumatic item", (SRC["R801"], SRC["R802"]), RP, ER, NA, (T_HIGH_SIDE, T_LOW_SIDE))
_SIDES = (T_HIGH_SIDE, T_LOW_SIDE)
_PNEU_SRC = {"stored-gauge": (SRC["R810"], SRC["R805"]), "working-gauge": (SRC["R810"], SRC["R805"]),
             "relief-valve": (SRC["R811"], SRC["R805"]), "nason-switch": (SRC["R812"], SRC["R805"]),
             "rev-sensor": (SRC["R812"], SRC["R805"]), "primary-regulator": (SRC["R808"], SRC["R805"]),
             "regulator": (SRC["R808"],), "vent-plug": (SRC["R805"], SRC["R813"])}
PNEU = {k: thing(f"thing.pneumatic-{k}", lab, (SRC["R804"],) + _PNEU_SRC.get(k, ()), RP, ER, NA, part) for k, lab, part in (
    ("vent-plug", "pneumatic pressure vent plug valve", (T_HIGH_SIDE,)),
    ("relief-valve", "pressure relief valve", (T_HIGH_SIDE,)),
    ("tubing", "pneumatic tubing", _SIDES),
    ("transducer", "pressure transducer", _SIDES),
    ("stored-gauge", "stored pressure gauge", (T_HIGH_SIDE,)),
    ("working-gauge", "working pressure gauge", (T_LOW_SIDE,)),
    ("needle-valve", "passive flow control valve (needle valve)", (T_LOW_SIDE,)),
    ("manifold", "manifold", (T_LOW_SIDE,)),
    ("fitting", "connecting fitting (including COTS pneumatic U-tubes)", _SIDES),
    ("check-valve", "check or quick exhaust valve", (T_LOW_SIDE,)),
    ("shutoff-valve", "shutoff valve relieving downstream pressure to atmosphere when closed", _SIDES),
    ("regulator", "pressure regulator", _SIDES),
    ("cylinder", "pneumatic cylinder, linear actuator, or rotary actuator", (T_LOW_SIDE,)),
    ("tank", "pneumatic storage tank", (T_HIGH_SIDE,)),
    ("filter", "debris or coalescing (water) filter", _SIDES),
    ("venturi", "Venturi valve", _SIDES),
    ("white-clippard-tank", "white Clippard tank P/N AVT-PP-41", (T_HIGH_SIDE,)),
    ("primary-regulator", "primary working pressure regulator (adjustable, relieving)", (T_HIGH_SIDE, T_LOW_SIDE)),
    ("nason-switch", "Nason pressure switch P/N SM-2B-115R/443", (T_HIGH_SIDE,)),
    ("rev-sensor", "REV Robotics Analog Pressure Sensor P/N REV-11-1107", (T_HIGH_SIDE,)))}
T_SOLENOID_PORT = thing("thing.pneumatic-solenoid-valve-port", "solenoid valve port", (SRC["R804"],), RP, ER, NA, (T_SOLENOID_VALVE,))
_R804_LIST = ("vent-plug", "relief-valve", "tubing", "transducer", "stored-gauge", "working-gauge", "needle-valve", "manifold",
              "fitting", "check-valve", "shutoff-valve", "regulator", "cylinder", "tank", "filter", "venturi", "primary-regulator",
              "nason-switch", "rev-sensor")
# READING: R801 ("no pneumatic parts other than those explicitly permitted") and R804 ("the only pneumatic system
# items permitted") are one allow-list (one row citing both); the white Clippard tank comes off it (J: "with the
# exception of"); R804's box lists devices that are not pneumatic devices (vacuum, gas shocks, air-filled wheels):
# other kinds, neither allowed nor forbidden by this list.
R801 = nreq("req.r801", "Only use explicitly permitted pneumatic parts", (SRC["R801"], SRC["R804"]), T_ROBOT, ONLY,
            among=(T_PNEU_ITEM,), involves=tuple(own(PNEU[k]) for k in _R804_LIST) + (own(T_SOLENOID_VALVE), own(T_COMPRESSOR)),
            excludes=(own(PNEU["white-clippard-tank"]),))
R802 = (nreq("req.r802-cots", "All pneumatic items must be COTS pneumatic devices", (SRC["R802"],), T_PNEU_ITEM, MUST),
        nlim("limit.r802-a", "rated for at least 125.0psi", (SRC["R802"],), T_PNEU_ITEM, Measure.PRESSURE,
             least=Pressure(Fraction("125.0"), "psi"), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, T_HIGH_SIDE)),
        nlim("limit.r802-b", "downstream of the primary relieving regulator: rated for at least 70.0psi", (SRC["R802"],),
             T_PNEU_ITEM, Measure.PRESSURE, least=Pressure(Fraction("70.0"), "psi"), basis=Basis.STATED_BY_MAKER,
             per=(Per.EACH_ITEM, T_LOW_SIDE)))
# READING: R802 "either A. rated for at least 125.0psi, or B. installed downstream of the primary relieving regulator,
# and rated for at least 70.0psi": an item downstream meets B at 70psi (and A at 125); upstream only A applies. The
# two ways are two Limits by where the item sits (its circuit), not an `or_meets` (B adds a place).
R803_STATES = tuple(ach(f"ach.r803-{k}", lab, (SRC["R803"],), Actor.PART, OBS(nature=STATE, judged_by=INSP, involves=(T_PNEU_ITEM,)))
                    for k, lab in (("unmodified", "original, unaltered condition"), ("a", "tubing cut"),
                                   ("b", "wiring for pneumatic devices modified to interface with the control system"),
                                   ("c", "assembled and connected using pre-existing threads, brackets, quick-connect fittings"),
                                   ("d", "mounting pin removed from a pneumatic cylinder"), ("e", "labeling applied")))
R803 = nreq("req.r803", "Don't modify pneumatics", (SRC["R803"],), T_ROBOT, ONLY, among=(T_PNEU_ITEM,),
            involves=tuple(own(s) for s in R803_STATES))
R804 = (nlim("limit.r804-c", "solenoid valves: max 1/8in (nominal) NPT, BSPP, or BSPT port diameter", (SRC["R804"],), T_SOLENOID_PORT,
             Measure.DIAMETER, most=Length(Fraction(1, 8), "in"), basis=Basis.STATED_BY_MAKER,
             or_meets=(Bound(basis=Basis.STATED_BY_MAKER, least=Length(Fraction(1, 4), "in"), most=Length(Fraction(1, 4), "in"),
                             edges=Edges.ALLOWED),)),
        nlim("limit.r804-d", "tubing with a maximum 1/4in (nominal) outside diameter", (SRC["R804"],), PNEU["tubing"], Measure.DIAMETER,
             most=Length(Fraction(1, 4), "in"), basis=Basis.STATED_BY_MAKER),
        nlim("limit.r804-h", "pressure regulators with the maximum outlet pressure adjusted to no more than 60.0psi", (SRC["R804"],),
             PNEU["regulator"], Measure.PRESSURE, most=Pressure(Fraction("60.0"), "psi"), basis=Basis.SETTING),
        nlim("limit.r804-b-flow", "relief valve capable of relieving at least 1.0scfm", (SRC["R804"],), PNEU["relief-valve"],
             Measure.FLOW, least=Flow(Fraction("1.0"), "scfm"), basis=Basis.STATED_BY_MAKER),
        nreq("req.r804-a", "vent plug valves functionally equivalent to those provided in the KOP", (SRC["R804"],), PNEU["vent-plug"], MUST),
        nreq("req.r804-f", "check and quick exhaust valves provided that the requirements of R813 are still met", (SRC["R804"],),
             PNEU["check-valve"], MUST))
# READING: R804-C's "or integrated quick connect 1/4in (nominal) outside diameter tubing connection" is the other way
# the valve's connection meets the rule (`or_meets`: 1/4in as sold).
_PNEU_USED = Measured(subject=T_PNEU_ITEM, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Count(1),
                      most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED)
T_PRESSURE_SENSING = thing("thing.pressure-switch-or-sensor", "Nason pressure switch and/or REV Robotics Analog Pressure Sensor",
                           (SRC["R805"], SRC["R812"]), GR, ER, NA, members=(PNEU["nason-switch"], PNEU["rev-sensor"]))
R805 = tuple(nlim(f"limit.r805-{k}", lab, (SRC["R805"],) + ((SRC["R808"],) if k == "f" else ()), subj, Measure.COUNT, least=Count(1), most=most, per=(Per.EACH_ROBOT,),
                  conditions=(_PNEU_USED,)) for k, lab, subj, most in (
    ("a", "1 FIRST Robotics Competition legal compressor", T_COMPRESSOR, Count(1)),
    ("b", "a pressure relief valve", PNEU["relief-valve"], Unbounded.UNBOUNDED),
    ("c", "a Nason pressure switch and/or REV Robotics Analog Pressure Sensor", T_PRESSURE_SENSING, Unbounded.UNBOUNDED),
    ("d", "at least 1 pressure vent plug", PNEU["vent-plug"], Unbounded.UNBOUNDED),
    ("e-stored", "stored pressure gauge", PNEU["stored-gauge"], Unbounded.UNBOUNDED),
    ("e-working", "working pressure gauge", PNEU["working-gauge"], Unbounded.UNBOUNDED),
    ("f", "1 primary working pressure regulator", PNEU["primary-regulator"], Count(1))))
# READING: R808's "a single primary adjustable, relieving, pressure regulator" is R805-F's count (1): one Limit, which
# cites R808 as well.
R806 = (nlim("limit.r806-flow", "compressor nominal 1.1cfm flow rate @ 12VDC at any pressure", (SRC["R806"],), T_COMPRESSOR,
             Measure.FLOW, most=Flow(Fraction("1.1"), "cfm"), basis=Basis.STATED_BY_MAKER, conditions=(at_volts(T_COMPRESSOR, 12),)),
        nreq("req.r806", "compressed air on the ROBOT provided by its 1 onboard compressor only", (SRC["R806"],), T_PNEU_SYSTEM, MUST,
             involves=(own(T_COMPRESSOR),)))
R807 = (nlim("limit.r807", "Stored air pressure no greater than 120.0psi", (SRC["R807"],), T_HIGH_SIDE, Measure.PRESSURE,
             most=Pressure(Fraction("120.0"), "psi")),
        nreq("req.r807-off-board", "No stored air pressure intended for the ROBOT located off-board", (SRC["R807"],), T_DRIVE_TEAM,
             MUST_NOT, involves=(own(T_PNEU_SYSTEM),)))
R808 = nlim("limit.r808", "Working air pressure no greater than 60.0psi", (SRC["R808"],), T_LOW_SIDE, Measure.PRESSURE,
            most=Pressure(Fraction("60.0"), "psi"))
R809 = nreq("req.r809", "Limited devices at high pressure", (SRC["R809"],), T_HIGH_SIDE, ONLY, among=(T_PNEU_ITEM,),
            involves=tuple(own(x) for x in (T_COMPRESSOR, PNEU["relief-valve"], PNEU["nason-switch"], PNEU["vent-plug"],
                                            PNEU["stored-gauge"], PNEU["tank"], PNEU["tubing"], PNEU["transducer"],
                                            PNEU["rev-sensor"], PNEU["filter"], PNEU["fitting"])))
R810 = nreq("req.r810", "Pressure gauges visible, showing psi, kPa, or Bar", (SRC["R810"],), T_PNEU_SYSTEM, MUST,
            involves=(own(PNEU["stored-gauge"]), own(PNEU["working-gauge"])))
# READING: R811's "release air at 125.0psi" and R804-B's box ("preset or adjustable to 125.0psi") bound the same
# setting at the same cost: one Limit citing both.
R811 = (nlim("limit.r811", "relief valve set to release air at 125.0psi", (SRC["R811"], SRC["R804"]), PNEU["relief-valve"],
             Measure.PRESSURE, least=Pressure(Fraction("125.0"), "psi"), most=Pressure(Fraction("125.0"), "psi"), basis=Basis.SETTING),
        nreq("req.r811", "relief valve attached directly to the compressor or by legal hard fittings", (SRC["R811"],),
             PNEU["relief-valve"], MUST, involves=(own(T_COMPRESSOR),)))
T_PH = PRD["ph"]
T_PH_FIRMWARE = thing("thing.pneumatic-hub-firmware", "Pneumatic Hub firmware", (SRC["R812"],), RP, ER, NA, (T_PH,))
T_PS_LINK = thing("thing.pressure-switch-connection", "pressure switch or sensor connection", (SRC["R812"],), RP, ER, NA, (T_ROBOT,))
_PS_LINKS = tuple(thing(f"thing.pressure-switch-to-{k}", lab, (SRC["R812"],), RP, ER, NA, (T_ROBOT,)) for k, lab in (
    ("pcm-ph-input", "Nason wires directly to the pressure switch input of the PCM/PH controlling the compressor"),
    ("roborio", "Nason wires to the roboRIO (compressor controlled by the roboRIO and a relay)"),
    ("ph-analog-0", "REV sensor analog output to analog input 0 of the PH")))
R812 = (nreq("req.r812", "Pressure switch connected to the high-pressure side; either A Nason and/or B REV", (SRC["R812"],), T_ROBOT,
             ONLY, among=(T_PRESSURE_SENSING,), involves=(own(PNEU["nason-switch"]), own(PNEU["rev-sensor"]))),
        nreq("req.r812-wiring", "Nason and REV sensor connections", (SRC["R812"],), T_ROBOT, ONLY, among=(T_PS_LINK,),
             involves=tuple(own(t) for t in _PS_LINKS)),
        nreq("req.r812-roborio-program", "roboRIO programmed to sense the switch and operate the compressor relay", (SRC["R812"],),
             T_ROBORIO, MUST, conditions=(_count_on(Per.EACH_ROBOT, _PS_LINKS[1]),)),
        nlim("limit.r812-ph-firmware", "PH with firmware version 22.0.2 or newer", (SRC["R812"],), T_PH_FIRMWARE, Measure.VERSION,
             least=Version(22, 0, 2), conditions=(_count_on(Per.EACH_ROBOT, PNEU["rev-sensor"]),)),
        nreq("req.r812-rev-ph-only", "REV Analog Pressure Sensor only with PH compressor control, not PCM", (SRC["R812"],),
             PNEU["rev-sensor"], MUST, involves=(own(T_PH),)))
R813 = nreq("req.r813", "Vent plug vents all stored pressure when operated, visible and easily accessible", (SRC["R813"],),
            PNEU["vent-plug"], MUST)
R814 = nreq("req.r814", "Don't connect solenoid outputs together", (SRC["R814"],), T_PNEU_SYSTEM, MUST_NOT,
            involves=(own(T_SOLENOID_VALVE),))

# ---- 8.9 OPERATOR CONSOLE
T_APPLICATION = thing("thing.console-application", "application specifying operating mode and state to the ROBOT", (SRC["R901"],),
                      ThingKind.TEAM_EQUIPMENT, ET, NA, (T_CONSOLE,))
R901 = (req("req.r901", "Use the specified Driver Station Software", (SRC["R901"],), T_CONSOLE, ONLY, among=(T_APPLICATION,),
            involves=(own(T_DS_SOFTWARE),), when=(INSPECTION,), judged_by=INSP),
        limit("limit.r901", "Driver Station Software version 26.0 or newer", (SRC["R901"],), T_DS_SOFTWARE, Measure.VERSION,
              least=Version(26, 0)))
T_CONSOLE_DISPLAY = thing("thing.console-display", "graphic display", (SRC["R902"],), ThingKind.TEAM_EQUIPMENT, ET, NA, (T_CONSOLE,))
R902 = req("req.r902", "The OPERATOR CONSOLE must have a visible display", (SRC["R902"],), T_CONSOLE, MUST,
           involves=(own(T_CONSOLE_DISPLAY),), when=(INSPECTION, WHOLE_MATCH), judged_by=INSP)
R903 = req("req.r903", "Connect FMS Ethernet directly to the OPERATOR CONSOLE", (SRC["R903"],), T_CONSOLE, MUST,
           involves=(own(T_DS_ETHERNET),), when=(INSPECTION, WHOLE_MATCH), judged_by=INSP)
T_HELD_WORN = thing("thing.console-items-held-or-worn", "items held or worn by the DRIVERS during the MATCH", (SRC["R904"],),
                    ThingKind.TEAM_EQUIPMENT, ET, NA, (T_CONSOLE,))
ACH_CONSOLE_LOOP = ach("ach.console-attached-by-loop-tape", "OPERATOR CONSOLE attached via the shelf's loop tape", (SRC["R904"],),
                       Actor.PART, OBS(nature=STATE, judged_by=OFF, involves=(T_CONSOLE,),
                                       conditions=(touches(T_CONSOLE, (own(T_DS_LOOP),)),)))
ACH_CONSOLE_CLAMP = ach("ach.console-clamped-to-shelf", "OPERATOR CONSOLE clamped to the DRIVER STATION shelf, shelf not damaged",
                        (SRC["R904"],), Actor.PART, OBS(nature=STATE, judged_by=OFF, involves=(T_CONSOLE,),
                                                         conditions=(touches(T_CONSOLE, (own(T_DS_SHELF),)),)))
R904 = (limit("limit.r904-a", "OPERATOR CONSOLE no longer than 60.0in", (SRC["R904"],), T_CONSOLE, Measure.LENGTH, most=L(60.0)),
        limit("limit.r904-b", "no deeper than 16.0in (excluding items held or worn by the DRIVERS)", (SRC["R904"],), T_CONSOLE,
              Measure.DEPTH, most=L(16.0), excludes=(T_HELD_WORN,)),
        limit("limit.r904-c", "extend no more than 78.0in above the floor", (SRC["R904"],), T_CONSOLE, Measure.TOP_ABOVE, most=L(78.0),
              reference=Datum.FLAT_FLOOR),
        req("req.r904-d", "OPERATOR CONSOLE may not attach to the ARENA (except loop tape or clamping to the shelf)", (SRC["R904"],),
            T_CONSOLE, MUST_NOT, involves=(T_ARENA,), excludes=(own(ACH_CONSOLE_LOOP), own(ACH_CONSOLE_CLAMP)),
            conditions=(touches(T_CONSOLE, (T_ARENA,)),), when=(INSPECTION, WHOLE_MATCH), judged_by=OFF))
R905 = req("req.r905", "FIELD wireless only", (SRC["R905"],), T_CONSOLE, MUST_NOT, when=(INSPECTION, WHOLE_MATCH), judged_by=INSP)
R906 = req("req.r906", "No unsafe OPERATOR CONSOLES", (SRC["R906"],), T_CONSOLE, MUST_NOT, when=(INSPECTION, WHOLE_MATCH),
           judged_by=INSP)
T_INVERTER = thing("thing.ac-inverter", "AC inverter", (SRC["R907"],), ThingKind.TEAM_EQUIPMENT, ET, NA, (T_CONSOLE,))
R907 = limit("limit.r907", "No AC inverters", (SRC["R907"],), T_INVERTER, Measure.COUNT, most=Count(0), per=(T_CONSOLE,))

# ---- 9 Inspection & Eligibility (in scope: I101 who built it; I103 the weight of everything presented)
I101 = req("req.i101", "It's your team's ROBOT: the ROBOT and its MAJOR MECHANISMS built by the team", (SRC["I101"],), T_ROBOT, MUST,
           involves=(own(T_MAJOR_MECH),), when=(INSPECTION,), judged_by=INSP)
T_PRESENTED = thing("thing.robot-and-mechanisms-presented", "ROBOT and all MECHANISMS presented at inspection", (SRC["I103"],), GR,
                    ER, NA, members=(T_ROBOT, T_MECHANISM), term=Blank.NOT_STATED)
I103 = limit("limit.i103", "everything presented at inspection may not exceed 150.0lb", (SRC["I103"],), T_PRESENTED, Measure.MASS,
             most=Mass(Fraction("150.0"), "lb"), per=(Per.EACH_ROBOT,),
             excludes=(T_CONSOLE, T_BUMPERS, T_BATTERY, T_LOC_TAG))

# ======================================================================================================
# PASS 8. Costs one rule puts on many
# ======================================================================================================
# G303-B ("has passed initial, complete inspection, i.e. it's compliant with all ROBOT rules") and G303-H (its
# STARTING CONFIGURATION per R102 and R104): at MATCH start every ROBOT rule (section 8) is checked again
# with G303's cost: held while a quick remedy is made, DISABLED otherwise; "If a ROBOT not compliant with part B or C
# participates, its team receives a RED CARD" (the RED CARD for a robot that plays: at the AUTO and TELEOP times).
# READING (amended, B2): G303 B "has passed initial, complete inspection, i.e. it’s compliant with all ROBOT rules"
# (7.3, l.1902, p. 63) reaches every ROBOT rule, whatever time it states: R108 "ROBOT extensions may not interact with
# the carpet, BUMPS, or TOWER BASE such that the BUMPERS are lifted out of the BUMPER ZONE" (8.1, l.2546, p. 81) is
# checked in play and is a ROBOT rule, so it carries the MATCH hold, DISABLED and RED CARD. A row whose own rule is a
# game rule (first source a G rule pointing to an R rule for its bound: G409 E, G410, G413) is not a ROBOT rule.
# READING (amended, B3): the owner's ruling of 2026-12-02, by rule number. Each row whose own rule (its first numbered
# rule, `rule_rows`) is an R rule of section 8, "ROBOT Construction Rules (R)" (l.2377, p. 75), takes this cost.
# Section 9, "Inspection & Eligibility (I)" (l.3798, p. 115), is not ROBOT rules: I101 and I103 carry only G211's cards.
# READING (amended, C1): "If a ROBOT not compliant with part B or C participates, its team receives a RED CARD" (l.1918,
# p. 63): the card is for parts B and C only. G303's own rows (A, D, F, G, I) carry G303_COST, the hold and DISABLED,
# and are not on this list (nor its card); R102 and R104 (G303-H) are R rows and on it. Part C (I104) is OUT_EVENT.
ROBOT_RULE_ROWS = rule_rows(globals(), "R")
G303_ROBOT_RULES = CostOnRules(
    id="cost.g303-robot-rules", label="MATCH start: compliant with all ROBOT rules (G303-B)", sources=(SRC["G303"],),
    rules=ROBOT_RULE_ROWS, consequences=(
        tier(give(PEN_HELD), at=(MATCH_START,)),
        tier(give(PEN_DISABLED), if_any=(Trigger.NOT_QUICK_FIX,), at=(MATCH_START,)),
        tier(give(PEN_RED), at=PLAY, combine=ADD)))
