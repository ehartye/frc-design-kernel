"""CRESCENDO (FIRST Robotics Competition 2024), described in game_model from manual/manual.md only.

Rows are written in the skill's pass order (sources; clock and penalties; things, zones, pieces; states and
scoring; rules in manual order). Each rule's statements are collected in STATEMENTS beside its rows;
season/write_statements.py writes them to season/statements.jsonl. Reading lines start with "# READING:".
"""
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

from game_model import *
from game_model.manualtext import blocks, find_table, read_manual

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "season-rules-breakdown" / "references"))
from statement_kit import num, st  # noqa: E402

MD = read_manual(ROOT / "manual" / "manual.md")
Q = json.loads((ROOT / "season" / "quotes.json").read_text(encoding="utf-8"))
BLOCKS = blocks(MD)
GLOSSARY_TABLE = find_table(MD, "Glossary")

# READING (amended): issued Blank.NOT_STATED. The PDF at `location` was downloaded on 2026-12-01 and its SHA-256
# matches `sha256` below. It prints no issue date: not on its cover, in its running headers or footers, nor in
# a revision table (it has none). The only dates it prints are the Kickoff (p. 8) and the Q&A opening (p. 13),
# which are not issue dates; the PDF's own metadata is not printed on it (`explain Document.issued`: never guess
# it from another date). The sha256 identifies the edition. version: as printed in its running headers
# (the converted manual drops running headers). location: the official address FIRST publishes the manual at;
# FIRST replaces the file there with later editions, so it may later serve another edition than the hashed copy.
DOC = Document(id="doc.manual", label="2024 CRESCENDO Game Manual (converted, manual/manual.md)", kind=DocKind.MANUAL,
               version="V0 to V13, per section in the running headers: sections 1-4 V0, 5 V8, 6 V10, 7 V13, 8 V8, 9 V1, 10 V5, 11 V5, 12 V0, 13 V1, 14 V3",
               issued=Blank.NOT_STATED,
               location="https://firstfrc.blob.core.windows.net/frc2024/Manual/2024GameManual.pdf",
               sha256="1b7e1dc3fe1b1bd64d97a482d7e78eb419ec77d611a15226a16b0c7011069b94")
# READING (amended, field geometry): FIRST's 2024 Field Layout and Marking drawing (FE-2024), the official drawing that
# places the zones, markings and AprilTags section 5 describes. The PDF at `location` was downloaded on 2026-12-02 and
# hashed (`sha256`). version: the drawing number and revision in its title block (FE-2024, REV. A); issued: revision
# A's date in its revision table ("17.75 was 18.00", 2024-01-22). The same six sheets, unrevised, are pages 237 to 242
# of the full 2024 Field Drawings; revision A is the later one. Its sheets are Sources (FIGURE) cited by the rows whose
# numbers they state; the field geometry (seasons/2024/field) cites them for the zones and AprilTags it places.
DRAWINGS = Document(id="doc.field-layout", label="2024 Field Layout and Marking (FE-2024)", kind=DocKind.DRAWING,
                    version="FE-2024 rev A", issued=date(2024, 1, 22),
                    location="https://firstfrc.blob.core.windows.net/frc2024/FieldAssets/2024LayoutMarkingDiagram.pdf",
                    sha256="d0470669b54bd6a098adf10573a19da563cbf4897e1da7c3f31eeb41d0a9412b")
# READING (amended): terms. A Thing, Zone or Piece carries the glossary term as printed (BUMPER) or a term section 5
# defines in capitals (SUBWOOFER) when the row is what the term names; the FIELD ("a carpeted area") names its Zone
# too. A part, a space or one position of several ("STAGE Left chain", "MICROPHONE above the STAGE Left TRAP", a
# SPIKE MARK row) is NOT_STATED. An award carries its row's own cell of Table 6-2.
# READING (amended, C1): an achievement an award pays carries the term the manual defines for it; failing that, when
# it is the only one its row's awards pay, that row's cell; otherwise none (the owner's ruling of 2026-12-02).

# ============================================================================ helpers
STATEMENTS: list = []
TEXT: dict = {}          # source key -> the words its statements quote from


def _ids(rows):
    return [r if isinstance(r, str) else r.id for r in rows]


def qt(key, start, end=None):
    """The exact words of `key`'s text from `start` through `end` (inclusive), or just `start` when it is whole."""
    text = TEXT[key]
    i = text.index(start)
    if end is None:
        return start
    j = text.index(end, i) + len(end)
    return text[i:j]


def S(sid, key, quote, modality, subject, act, *, rows=(), object=(), when=(), **kw):
    """One statement; its quote is checked against the source's words (each piece between ' ... ')."""
    text = TEXT[key]
    for piece in quote.split(" ... ") if kw.get("read_from", "TEXT") == "TEXT" else ():
        assert piece.strip(" .") in text, (sid, piece[:60])
    subj = subject if isinstance(subject, str) else subject.id
    STATEMENTS.append(st(sid, key, quote, modality, subj, act, rows=_ids(rows), object=_ids(object),
                         when=[w if isinstance(w, str) else w.id for w in when], **kw))


def OUT(key, reason, coverage="OUT_EVENT"):
    """One statement for an out-of-scope rule (its reason is the READING line at its Source)."""
    STATEMENTS.append(st(f"st.{key.lower()}-1", key, TEXT[key][:120].rsplit(" ", 1)[0], "IS", "doc.manual", reason,
                         scope=coverage))


def rule_source(key, coverage=Coverage.COVERED):
    TEXT[key] = Q[key]["text"]
    return Source(id=f"src.{key.lower()}", label=f"rule {key}", key=key, kind=SourceKind.NUMBERED_RULE, document=DOC,
                  page=Q[key]["page"], quote=Q[key]["text"], coverage=coverage)


_LEAD = __import__("re").compile(r"^(?:[A-Z]\.|[a-z]\.|−|•|▪|-|o)\s+")


def section(key, title, *starts, kind=SourceKind.SECTION, coverage=Coverage.COVERED, page_from=0):
    """A section's Source: the paragraphs (the package's blocks) beginning with each of `starts`, cut with ' ... '."""
    found, page = [], None
    for s in starts:
        hits = [(p, w) for p, _, w in BLOCKS if p >= page_from and (w.startswith(s) or _LEAD.sub("", w).startswith(s))]
        assert hits, (key, s)
        found.append(hits[0][1])
        page = page or hits[0][0]
    quote = " ... ".join(found)
    TEXT[key] = quote
    return Source(id=f"src.{key.lower().replace(' ', '-')}", label=f"{key} {title}"[:100], key=key, kind=kind,
                  document=DOC, page=page, quote=quote, coverage=coverage)


def table_source(key, title):
    t = find_table(MD, key)
    quote = " ".join(r["quote"] for r in t["rows"])
    TEXT[key] = quote
    return Source(id=f"src.{key.lower().replace(' ', '-')}", label=f"{key} {title}"[:100], key=key,
                  kind=SourceKind.TABLE, document=DOC, page=t["page"], quote=quote, coverage=Coverage.COVERED)


def gloss(term):
    row = next(r for r in GLOSSARY_TABLE["rows"] if r["values"][0] == term)
    key = f"Glossary {term}"
    TEXT[key] = row["quote"]
    return Source(id=f"src.glossary-{term.lower().replace(' ', '-')}", label=f"Glossary: {term}", key=key,
                  kind=SourceKind.GLOSSARY, document=DOC, page=row["page"], quote=row["quote"],
                  coverage=Coverage.COVERED)


def own(r): return Copy(of=r, side=Side.OWN)
def opp(r): return Copy(of=r, side=Side.OPPONENT)
def anyc(r): return Copy(of=r, side=Side.ANY)


def obs(nature=Nature.STATE, judge=Judge.OFFICIALS, **kw):
    return Observed(nature=nature, judged_by=judge, **kw)


def touches(part, things, robot=Tested.ACTOR, **kw):
    return Touches(robot=robot, part=part, things=tuple(things), excludes=tuple(kw.pop("excludes", ())),
                   via=tuple(kw.pop("via", ())), within=tuple(kw.pop("within", ())), touching=kw.pop("touching", True),
                   support=kw.pop("support", Support.CONTACT))


def inzone(part, test, zones, robot=Tested.ACTOR):
    return InZone(robot=robot, part=part, test=test, zones=tuple(zones))


def instate(state, holds=True, robot=Tested.ACTOR):
    return InState(robot=robot, state=state, holds=holds)


def tier(*effects, if_any=(), at=(), stated="", combine=Combine.REPLACE, choice=False):
    return Tier(when=tuple(at), applies_if=tuple(if_any), stated=stated, combine=combine, effects=tuple(effects),
                officials_choose=choice)


def give(p, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT):
    return Sanction(penalty=p, times=times, whom=whom)


def thing(i, label, sources, kind, belongs, copies=Count(1), part_of=(), members=(), leaves_out=(), **kw):
    return Thing(id=i, label=label, sources=tuple(sources), kind=kind, belongs=belongs, copies=copies,
                 part_of=tuple(part_of), members=tuple(members), leaves_out=tuple(leaves_out), **kw)


def part(i, label, sources, part_of, copies=Blank.NOT_APPLICABLE, belongs=Belonging.EACH_ROBOT, leaves_out=(), **kw):
    return thing(i, label, sources, ThingKind.ROBOT_PART, belongs, copies, part_of, leaves_out=leaves_out, **kw)


def group(i, label, sources, members, belongs=Belonging.EACH_ROBOT, **kw):
    return thing(i, label, sources, ThingKind.GROUPING, belongs, Blank.NOT_APPLICABLE, (), members, **kw)


def zone(i, label, sources, belongs=Belonging.EACH_ALLIANCE, top=Unbounded.UNBOUNDED, tape=Tape.INCLUDED, part_of=(),
         copies=Count(1), form=ZoneForm.VOLUME, **kw):
    return Zone(id=i, label=label, sources=tuple(sources), form=form, belongs=belongs, copies=copies, top=top,
                tape=tape, part_of=tuple(part_of), **kw)


def band(nominal, least=Blank.NOT_STATED, most=Blank.NOT_STATED, exactness=Exactness.NOMINAL):
    return Band(nominal=nominal, least=least, most=most, exactness=exactness)


def dim(i, label, sources, of, measure, value, reference=Blank.NOT_APPLICABLE):
    return Dimension(id=i, label=label, sources=tuple(sources), of=of, measure=measure, value=value,
                     reference=reference)


def _in_match(sources):
    """Section 7.4's sentence ("Rules in this section pertain to game play once a MATCH begins") binds every row of
    G401-G430: each cites 7.4 as well (Pass 8)."""
    sources = tuple(sources)
    s74 = globals().get("S7_4")
    if s74 is not None and s74 not in sources and any(x.key.startswith("G4") for x in sources):
        sources += (s74,)
    return sources


def limit(i, label, sources, subject, measure, *, most=Unbounded.UNBOUNDED, least=Unbounded.UNBOUNDED,
          basis=Basis.MEASURED, per=(Per.EACH_ITEM,), edges=Edges.ALLOWED, or_meets=(), reference=Blank.NOT_APPLICABLE,
          excludes=(), when=(), conditions=(), judged_by=Judge.OFFICIALS, allowance=(), consequences=(), **kw):
    return Limit(id=i, label=label, sources=_in_match(sources), subject=subject, measure=measure, basis=basis,
                 per=tuple(per), least=least, most=most, edges=edges, or_meets=tuple(or_meets), reference=reference,
                 excludes=tuple(excludes), when=tuple(when), conditions=tuple(conditions), judged_by=judged_by,
                 allowance=tuple(allowance), consequences=tuple(consequences), **kw)


def req(i, label, sources, actor, must, *, demands=(), involves=(), excludes=(), among=(), when=(), conditions=(),
        judged_by=Judge.OFFICIALS, allowance=(), consequences=(), **kw):
    return Requirement(id=i, label=label, sources=_in_match(sources), actor=actor, must=must, among=tuple(among),
                       involves=tuple(involves), excludes=tuple(excludes), demands=tuple(demands), when=tuple(when),
                       conditions=tuple(conditions), judged_by=judged_by, allowance=tuple(allowance),
                       consequences=tuple(consequences), **kw)


def measured(subject, measure, *, least=Unbounded.UNBOUNDED, most=Unbounded.UNBOUNDED, per=(Per.EACH_ITEM,),
             basis=Basis.MEASURED, edges=Edges.ALLOWED, groups=Groups.WHOLE):
    return Measured(subject=subject, measure=measure, basis=basis, per=tuple(per), least=least, most=most, edges=edges,
                    groups=groups)


def ach(i, label, sources, actor, test, **kw):
    return Achievement(id=i, label=label, sources=tuple(sources), actor=actor, test=test, **kw)


def ft(feet, inches=0):
    """A length printed in feet and inches, in inches."""
    return Length(Fraction(feet) * 12 + Fraction(inches), "in")


def inch(x):
    return Length(Fraction(x), "in")


# ============================================================================ Pass 3: sources
OUT_REASONS = {
    "Q101": "who may address the Head REFEREE: event conduct",
    "G101": "when team members may walk onto the FIELD (lights green): event",
    "G102": "how people enter and leave the FIELD (gates): event",
    "G201": "civility at the event: conduct",
    "G203": "asking another team to throw a MATCH: conduct",
    "G204": "agreeing to throw a MATCH: conduct",
    "G205": "throwing one's own MATCH to manipulate rankings: conduct",
    "G206": "colluding with the opponent to earn ranking points: conduct between teams",
    "G207": "badge holders in restricted areas: who may fill a role at the event",
    "G208": "reporting to the ARENA for assigned MATCHES: eligibility and participation",
    "G209": "entering only 1 ROBOT into the event: registration",
    "G301": "delaying the start of a MATCH: schedule and queueing, cost applied to the upcoming MATCH",
    "G501": "delaying a subsequent MATCH or event activity: schedule",
    "R304": "working on the ROBOT only during pit hours: what teams do at an event",
    "R603": "the charger's connector: team equipment used in the pits to charge, not the ROBOT",
    "R604": "charging rate: what teams do with batteries in the pits",
    "I102": "passing inspection before playing: eligibility to play",
    "I104": "re-inspection after changes: how inspection is run",
    "I105": "abusing the re-inspection process: how inspection is run",
    "I106": "presenting the ROBOT powered off for inspection: how inspection is run",
    "I107": "a STUDENT accompanies the ROBOT at inspection: who attends",
}
for _k in Q:
    if _k[0] in "TCE":
        OUT_REASONS[_k] = "tournament or event rule (Sections 10, 12, 13)"

SRC = {}
for _k in Q:
    SRC[_k] = rule_source(_k, Coverage.OUT_EVENT if _k in OUT_REASONS else Coverage.COVERED)
# READING: each OUT_EVENT reason is in OUT_REASONS above, one per key, and in that rule's OUT statement.
for _k, _why in OUT_REASONS.items():
    OUT(_k, _why)
globals().update({k: v for k, v in SRC.items()})   # G101, R501, ... name their Sources

# Sections, tables and glossary entries the rows cite.
S5 = section("5", "ARENA", "The ARENA includes all elements of the game infrastructure",
             "Illustrations included in this section are for a general visual understanding")
S5_1 = section("5.1", "FIELD", "Each FIELD for CRESCENDO is an approximately", "The FIELD is populated with the following",
               "1 AMP per ALLIANCE,", "1 SPEAKER per ALLIANCE,", "1 SOURCE per ALLIANCE, and", "1 STAGE per ALLIANCE.",
               "The surface of the FIELD is low pile carpet", "Guardrails form the long edges of the FIELD.")
S5_2 = section("5.2", "Areas, Zones, & Markings", "FIELD areas, zones, and markings of consequence",
               "ALLIANCE AREA: a 26 ft.", "AMP ZONE: a 10 ft.", "CENTER LINE: a white line",
               "COACH LINE: a black line", "ROBOT STARTING ZONE: a 6 ft.", "SOURCE AREA: a 5 ft.",
               "SOURCE ZONE: a infinitely tall", "SPIKE MARK: 1 of 11", "STAGE ZONE: an infinitely tall",
               "STARTING LINE: a white line", "WING: an infinitely tall")
S5_3 = section("5.3", "AMP", "An AMP is a structure used by ROBOTS")
S5_4 = section("5.4", "SOURCE", "A SOURCE is an assembly through which")
S5_5 = section("5.5", "STAGE", "Each STAGE is a 3-legged structure", "3 chains, designated STAGE Left",
               "The core structure of the STAGE is a 6-sided column", "A MICROPHONE is a vertical post",
               "A PODIUM is an ALLIANCE colored HDPE panel")
S5_6 = section("5.6", "ALLIANCE WALLS", "The ALLIANCE WALL separates ROBOTS from DRIVE TEAM members")
S5_6_1 = section("5.6.1", "SPEAKER", "A SPEAKER consists of a SUBWOOFER", "The SUBWOOFER is a 6-faced element")
S5_6_2 = section("5.6.2", "DRIVER STATIONS", "A DRIVER STATION is 1 of 3 assemblies",
                 "1 Emergency Stop (E-Stop) button", "1 Autonomous Stop (A-Stop) button")
S5_7 = section("5.7", "GAME PIECES", "A NOTE is an orange foam torus", "NOTES undergo wear and tear",
               "A HIGH NOTE is the same size")
S5_8 = section("5.8", "AprilTags", "AprilTags are 8⅛ in.", "All markers are from the 36h11 tag family",
               "SOURCE AprilTags (IDs 1, 2, 9, and 10)", "SPEAKER AprilTags (IDs 3, 4, 7, and 8)",
               "AMP AprilTag panels (IDs 5 and 6)", "STAGE AprilTag plates (IDs 11-16)")
S6 = section("6", "Game Details", "In CRESCENDO, 2 ALLIANCES")
S6_1 = section("6.1", "MATCH Overview", "MATCHES run on 7–10-minute cycles")
S6_2 = section("6.2", "DRIVE TEAM", "A DRIVE TEAM is a set of up to 5 people",
               "If an ALLIANCE does not have at least 2 HUMAN PLAYERS")
S6_3_1 = section("6.3.1", "DRIVE TEAMS", "SOURCE AREA HUMAN PLAYERS are behind the STARTING LINE",
                 "ALLIANCE AREA DRIVE TEAM members are behind the STARTING LINE")
S6_3_4 = section("6.3.4", "GAME PIECES", "3 HIGH NOTES are staged on top of each AMP.",
                 "107 NOTES are staged for each MATCH", "90 NOTES are staged in the SOURCE AREAS",
                 "6 NOTES are staged on WING SPIKE MARKS", "5 NOTES are staged on CENTER LINE SPIKE MARKS",
                 "6 NOTES may be preloaded in ROBOTS")
S6_4 = section("6.4", "MATCH Phases", "The first phase of each MATCH is 15 seconds long",
               "The second phase of each MATCH is the remaining 2 minutes")
S6_5 = section("6.5", "Scoring", "All scores are assessed and updated throughout the MATCH",
               "assessment of NOTES scored in SPEAKERS continues for up to 3 seconds",
               "assessment of NOTES scored in SPEAKERS continues for up to 5 seconds",
               "assessment of STAGE points is made 5 seconds after")
S6_5_1 = section("6.5.1", "NOTE Scoring Criteria", "A NOTE is scored in a SPEAKER once",
                 "A NOTE is scored in the AMP once", "A NOTE is scored in the TRAP if")
S6_5_2 = section("6.5.2", "ROBOT Scoring Criteria", "To qualify for LEAVE points", "To qualify for PARK points",
                 "To qualify for ONSTAGE points", "their truss legs (pink", "GAME PIECES,",
                 "chain-facing vertical surfaces", "carpet-facing surfaces of their core", "a single STAGE chain",
                 "another ROBOT qualified for ONSTAGE", "a partner ROBOT contacted by", "an opponent ROBOT.",
                 "An ALLIANCE achieves HARMONY")
S6_5_3 = section("6.5.3", "AMPLIFICATION", "AMPLIFICATION increases the number of MATCH points")
S6_5_4 = section("6.5.4", "SPOTLIGHTING", "ALLIANCES may SPOTLIGHT ROBOTS")
S6_5_5 = section("6.5.5", "Coopertition Bonus", "If both ALLIANCES use a NOTE scored in their AMP",
                 "A NOTE used for Coopertition is no longer eligible", "In Playoff MATCHES, the Coopertition")
S6_6 = section("6.6", "Violations", "Upon any instance of a rule violation, unless otherwise noted")
S6_6_1 = section("6.6.1", "YELLOW and RED CARDS", "YELLOW CARDS are additive")
S6_6_3 = section("6.6.3", "YELLOW and RED CARDS during Playoff MATCHES", "During Playoff MATCHES, YELLOW and RED CARDS")
S6_8 = section("6.8", "Other Logistics", "NOTES that leave the FIELD are not returned", "Except via the SPEAKERS or AMPS",
               "MOMENTARY describes durations", "CONTINUOUS describes durations", "REPEATED describes actions")
S7_4 = section("7.4", "In-MATCH", "Rules in this section pertain to game play once a MATCH begins.")
S7_4_1 = section("7.4.1", "AUTO", "The AUTO period is the first 15 seconds of the MATCH")
S7_4_4 = section("7.4.4", "Opponent Interaction", "Note, G417, G418, and G419 are mutually exclusive.")
S8 = section("8", "ROBOT Construction Rules", "The rules listed below explicitly address legal parts",
             "There are many reasons for the structure of the rules", "ROBOTS are made up of COMPONENTS and MECHANISMS.",
             "Many rules in this section reference Commercial-Off-The-Shelf",
             "A FABRICATED ITEM is any COMPONENT")
S8_6 = section("8.6", "Power Distribution", "In order to maintain safety, the rules in this section apply at all times")
S8_8 = section("8.8", "Pneumatic System", "In order to maintain safety, the rules in this section apply at all times",
               page_from=107)
T5_1 = table_source("Table 5-1", "Audio cues")
T6_1 = table_source("Table 6-1", "DRIVE TEAM roles")
T6_2 = table_source("Table 6-2", "CRESCENDO point values")
T6_3 = table_source("Table 6-3", "Rule violations")
T6_5 = table_source("Table 6-5", "Violation examples")
S6_5_6 = section("6.5.6", "Point Values", "Point values for tasks in CRESCENDO", "*For District Championship")

# ============================================================================ Pass 4: clock and penalties
# READING (amended): evidence_cutoff Blank.NOT_STATED: the one document these rows were read from prints no
# issue date (the Document row says where it was looked for); its sha256 identifies the edition read.
# READING (amended): Game.year 2024: the year the manual's title names ("2024 FIRST® Robotics Competition" /
# "Game Manual", the cover's title) and l.299: "This year’s game, and this manual, were presented at the 2024
# FIRST Robotics Competition Kickoff". Like the Document's version it is the document's own title, not a rule.
GAME = Game(id="game", label="MATCH", sources=(S6, S6_1, S6_4, S6_8), alliances=Count(2), robots_per_alliance=Count(3),
            teams_per_alliance=Count(4), match_end=Instant(153), momentary_under=Duration(3),
            continuous_over=Duration(10), evidence_cutoff=Blank.NOT_STATED,
            year=2024, name="CRESCENDO")
# READING (amended, E1): Game.name CRESCENDO: section 6 (p. 41, l.1020) names the game as "In CRESCENDO, 2 ALLIANCES ..."; the
# same name, with a trademark or service mark and its presenting sponsor, is in section 4. Cited by section 6.
# READING: 6.1 "the 2-minute and 30-second MATCH" is AUTO 15 s + TELEOP 2:15; 6.4's 3-second delay between them is a
# phase with no control, so the clock (counting every pause) ends at 153 s. Robots per alliance 3 (6.3.3 lists 3
# DRIVER STATIONS per alliance; 6.3.4 "6 NOTES may be preloaded in ROBOTS, 1 per ROBOT"); teams per alliance 4 (6).
AUTO = Period(id="period.auto", label="AUTO", sources=(S6_4, S7_4_1), kind=PeriodKind.PHASE, start=Instant(0),
              end=Instant(15), control=Control.AUTONOMOUS)
DELAY = Period(id="period.auto-teleop-delay", label="3-second delay between AUTO and TELEOP", sources=(S6_4,),
               kind=PeriodKind.PHASE, start=Instant(15), end=Instant(18), control=Control.NO_CONTROL)
TELEOP = Period(id="period.teleop", label="TELEOP", sources=(S6_4,), kind=PeriodKind.PHASE, start=Instant(18),
                end=Instant(153), control=Control.DRIVER_OPERATED)
LAST20 = Period(id="period.last-20", label="last 20 seconds of the MATCH", sources=(T5_1, G422, G424, G430),
                kind=PeriodKind.WINDOW, start=Instant(133), end=Instant(153), control=Blank.NOT_APPLICABLE)
BEFORE_LAST20 = Period(id="period.before-last-20", label="prior to the last 20 seconds of a MATCH", sources=(G422,),
                       kind=PeriodKind.WINDOW, start=Instant(0), end=Instant(133), control=Blank.NOT_APPLICABLE)
COOP_WINDOW = Period(id="period.coopertition-window", label="first 45 seconds of TELEOP", sources=(S6_5_5,),
                     kind=PeriodKind.WINDOW, start=Instant(18), end=Instant(63), control=Blank.NOT_APPLICABLE)
MATCH = (AUTO, DELAY, TELEOP)
S("st.6.1-1", "6.1", qt("6.1", "the 2-minute and 30-second MATCH"), "IS", GAME, "lasts", measure="DURATION",
  number=num("150", "150", "s"), rows=[GAME])
S("st.6.4-1", "6.4", qt("6.4", "The first phase of each MATCH is 15 seconds long and called the Autonomous Period (AUTO)."),
  "IS", AUTO, "lasts", measure="DURATION", number=num("15", "15", "s"), rows=[AUTO])
S("st.6.4-2", "6.4", qt("6.4", "During AUTO, ROBOTS operate without any DRIVE TEAM control or input."), "IS", AUTO,
  "operate", rows=[AUTO])
S("st.6.4-3", "6.4", qt("6.4", "There is a 3-second delay between AUTO and TELEOP for scoring purposes"), "IS", DELAY,
  "lasts", measure="DURATION", number=num("3", "3", "s"), rows=[DELAY, GAME])
S("st.6.4-4", "6.4", qt("6.4", "The second phase of each MATCH is the remaining 2 minutes and 15 seconds (2:15) and called the Teleoperated Period (TELEOP)."),
  "IS", TELEOP, "lasts", measure="DURATION", number=num("135", "135", "s"), rows=[TELEOP])
S("st.6.4-5", "6.4", qt("6.4", "During TELEOP, DRIVERS remotely operate ROBOTS"), "IS", TELEOP, "operate", rows=[TELEOP])
S("st.6.4-6", "6.4", qt("6.4", "ROBOTS attempt to score NOTES, exit their ROBOT STARTING ZONE, and retrieve additional NOTES."),
  "IS", AUTO, "attempt", scope="OUT_NOT_A_RULE")
S("st.7.4.1-1", "7.4.1", qt("7.4.1", "The AUTO period is the first 15 seconds of the MATCH",
                            "so ROBOTS operate with only their pre-programmed instructions."), "IS", AUTO, "is",
  rows=[AUTO])
S("st.table-5-1-1", "Table 5-1", qt("Table 5-1", "Final 20 seconds 0:20"), "IS", LAST20, "starts", measure="DURATION",
  number=num("20", "20", "s"), rows=[LAST20])
S("st.table-5-1-2", "Table 5-1", qt("Table 5-1", "MATCH start 0:15 (for AUTO)", "MATCH stopped n/a"), "IS", GAME,
  "audio cue", scope="OUT_NOT_A_RULE")
S("st.6.8-1", "6.8", qt("6.8", "MOMENTARY describes durations that are fewer than approximately 3 seconds."), "IS", GAME,
  "momentary", measure="DURATION", number=num(None, "3", "s", "BREAKS"), rows=[GAME],
  object=["ach.controls-2-or-more-longer-than-momentary"])
S("st.6.8-2", "6.8", qt("6.8", "CONTINUOUS describes durations that are more than approximately 10 seconds."), "IS", GAME,
  "continuous", measure="DURATION", number=num("10", None, "s", "BREAKS"), rows=[GAME])
S("st.6.8-3", "6.8", qt("6.8", "REPEATED describes actions that happen more than once within a MATCH."), "IS", GAME,
  "repeated", rows=["Trigger.REPEATED"])
S("st.6-1", "6", qt("6", "In CRESCENDO, 2 ALLIANCES (an ALLIANCE is a cooperative of up to 4 FIRST Robotics Competition teams) play MATCHES"),
  "IS", GAME, "play", rows=[GAME])


# READING (amended): term: each penalty's name as its penalty table and glossary print it (FOUL, YELLOW CARD,
# ...); a cost the manual gives only in ordinary words (a MATCH held, not allowed to participate, a verbal
# warning where no capitalised term is printed) is NOT_STATED. The answers name a rule's penalties by it.
def _pen(i, label, srcs, points, effect, term=Blank.NOT_STATED):
    return Penalty(id=i, label=label, sources=tuple(srcs) + (S6_6,) * (T6_3 in srcs), points_to_opponent=Points(points),
                   effect=effect, term=term)


PEN_FOUL = _pen("pen.foul", "FOUL", (T6_3, T6_5), 2, PenaltyEffect.POINTS_TO_OPPONENT, term="FOUL")
PEN_TECH = _pen("pen.tech-foul", "TECH FOUL", (T6_3, T6_5), 5, PenaltyEffect.POINTS_TO_OPPONENT, term="TECH FOUL")
PEN_YELLOW = _pen("pen.yellow-card", "YELLOW CARD", (T6_3, T6_5), 0, PenaltyEffect.WARNING, term="YELLOW CARD")
PEN_RED = _pen("pen.red-card", "RED CARD", (T6_3, T6_5), 0, PenaltyEffect.DISQUALIFIED, term="RED CARD")
PEN_DISABLED = _pen("pen.disabled", "DISABLED", (T6_3,), 0, PenaltyEffect.DISABLED, term="DISABLED")
PEN_DQ = _pen("pen.disqualified", "DISQUALIFIED", (T6_3,), 0, PenaltyEffect.DISQUALIFIED, term="DISQUALIFIED")
PEN_WARNING = _pen("pen.verbal-warning", "verbal warning", (G103,), 0, PenaltyEffect.WARNING)
PEN_HELD = _pen("pen.match-held", "MATCH will not start until remedied", (G302, G303), 0, PenaltyEffect.MATCH_HELD)
S("st.6.6-1", "6.6", qt("6.6", "Upon any instance of a rule violation, unless otherwise noted, 1 or more of the penalties listed in Table 6-3 are assessed."),
  "IS", "pen.foul", "assessed", rows=[PEN_FOUL, PEN_TECH, PEN_YELLOW, PEN_RED, PEN_DISABLED, PEN_DQ])
S("st.table-6-3-1", "Table 6-3", qt("Table 6-3", "FOUL a credit of 2 points towards the opponent’s MATCH point total"), "IS",
  PEN_FOUL, "credits the opponent", number=num("2", "2", "match points"), rows=[PEN_FOUL])
S("st.table-6-3-2", "Table 6-3", qt("Table 6-3", "TECH FOUL a credit of 5 points towards the opponent’s MATCH point total"),
  "IS", PEN_TECH, "credits the opponent", number=num("5", "5", "match points"), rows=[PEN_TECH])
S("st.table-6-3-3", "Table 6-3", qt("Table 6-3", "YELLOW CARD a warning issued by the Head REFEREE for egregious ROBOT or team member behavior or rule violations."),
  "IS", PEN_YELLOW, "warns", rows=[PEN_YELLOW])
S("st.table-6-3-4", "Table 6-3", qt("Table 6-3", "A subsequent YELLOW CARD within the same tournament phase results in a RED CARD."),
  "IS", PEN_YELLOW, "adds up", measure="COUNT", number=num("2", None, "items"), rows=["addsup.yellow-cards-team"])
S("st.table-6-3-5", "Table 6-3", qt("Table 6-3", "RED CARD a penalty assessed for egregious ROBOT or team member behavior or rule violations which results in a team being DISQUALIFIED for the MATCH."),
  "IS", PEN_RED, "disqualifies", rows=[PEN_RED])
S("st.table-6-3-6", "Table 6-3", qt("Table 6-3", "DISABLED the state in which a ROBOT is commanded to deactivate all outputs, rendering the ROBOT inoperable for the remainder of the MATCH."),
  "IS", PEN_DISABLED, "disables", rows=[PEN_DISABLED])
S("st.table-6-3-7", "Table 6-3", qt("Table 6-3", "DISQUALIFIED the state of a team in which they receive 0 MATCH points and 0 Ranking Points in a Qualification MATCH or causes their ALLIANCE to receive 0 MATCH points in a Playoff MATCH"),
  "IS", PEN_DQ, "disqualifies", rows=[PEN_DQ])
YELLOWS_TEAM = AddsUp(id="addsup.yellow-cards-team", label="second YELLOW CARD in a MATCH", sources=(S6_6_1, T6_3),
                      penalty=PEN_YELLOW, count=Count(2), becomes=PEN_RED, per=Per.EACH_TEAM,
                      levels=(MatchLevel.QUALIFICATION,))
YELLOWS_ALLIANCE = AddsUp(id="addsup.yellow-cards-alliance", label="2 YELLOW CARDS to an ALLIANCE in a Playoff MATCH",
                          sources=(S6_6_3,), penalty=PEN_YELLOW, count=Count(2), becomes=PEN_RED, per=Per.EACH_ALLIANCE,
                          levels=(MatchLevel.PLAYOFF,))
# READING: Table 6-3 "within the same tournament phase" also counts cards across MATCHES: only the part within one
# MATCH is in scope (the requester's decision); carrying cards into later MATCHES stays in the quote (OUT_EVENT).
S("st.6.6.1-1", "6.6.1", qt("6.6.1", "YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically converted to a RED CARD.",
                            "including earning a second YELLOW CARD during a single MATCH."),
  "IS", PEN_YELLOW, "adds up", measure="COUNT", number=num("2", None, "items"), conditions=[("MATCH_LEVEL", "a single MATCH")],
  rows=[YELLOWS_TEAM])
S("st.6.6.1-2", "6.6.1", qt("6.6.1", "A second YELLOW CARD is indicated by the Head REFEREE holding a YELLOW CARD and RED CARD in the air simultaneously after the completion of the MATCH.",
                            "carries a YELLOW CARD into subsequent MATCHES, except as noted below."),
  "IS", PEN_YELLOW, "carried", scope="OUT_EVENT")
S("st.6.6.3-1", "6.6.3", qt("6.6.3", "During Playoff MATCHES, YELLOW and RED CARDS are assigned to the violating team’s entire ALLIANCE instead of to only the violating team.",
                            "results in DISQUALIFICATION for the associated MATCH."),
  "IS", PEN_YELLOW, "adds up", measure="COUNT", number=num("2", None, "items"),
  conditions=[("MATCH_LEVEL", "During Playoff MATCHES")], rows=[YELLOWS_ALLIANCE])
S("st.6.6.3-2", "6.6.3", qt("6.6.3", "If both ALLIANCES receive a RED CARD, the ALLIANCE assessed the first RED CARD, chronologically, is DISQUALIFIED and loses the MATCH."),
  "IS", PEN_RED, "disqualifies", rows=["PenaltyEffect.DISQUALIFIED"])
# Table 6-5: how violation wordings are assessed: the package's own meanings.
for _n, (_from, _to, _rows) in enumerate((
        ("FOUL Upon violation, a FOUL is assessed against the violating ALLIANCE.", None, ["Whom.VIOLATING_ROBOT", "pen.foul"]),
        ("TECH FOUL AND YELLOW CARD Upon violation", "presents the violating team with a YELLOW CARD.",
         ["Combine.ADD", "pen.tech-foul", "pen.yellow-card"]),
        ("FOUL PER ADDITIONAL NOTE. IF EGREGIOUS, YELLOW CARD", "presents the violating team with a YELLOW CARD after the MATCH.",
         ["Times.PER_ITEM_OVER_LIMIT", "Trigger.EGREGIOUS"]),
        ("FOUL, PLUS TECH FOUL IF REPEATED", "has “earned” 2 FOULS and a TECH FOUL for their ALLIANCE.", ["Trigger.REPEATED", "Combine.ADD"]),
        ("TECH FOUL, AND FOR EVERY 5 SECONDS", "receives a total of 4 TECH FOULS (assuming no other rules were being simultaneously violated).", ["Combine.ADD"]),
        ("RED CARD FOR THE ALLIANCE", "each team on the ALLIANCE is issued a RED CARD.", ["Whom.VIOLATING_ALLIANCE", "pen.red-card"])), 1):
    S(f"st.table-6-5-{_n}", "Table 6-5", qt("Table 6-5", _from, _to), "IS", PEN_RED if _n == 6 else PEN_FOUL, "assessed",
      rows=_rows)

# ============================================================================ Pass 5: named things, zones, pieces
F = ThingKind
FS, MS, MK, ST_ = F.FIXED_STRUCTURE, F.MOVING_STRUCTURE, F.MARKING, F.SENSING_TARGET
SH, EA, ET = Belonging.SHARED, Belonging.EACH_ALLIANCE, Belonging.EACH_TEAM
FIG6_2 = Source(id="src.figure-6-2", label="Figure 6-2 SPIKE MARK locations and GAME PIECE staging positions",
                key="Figure 6-2", kind=SourceKind.FIGURE, document=DOC, page=45,
                quote="Figure 6-2 SPIKE MARK locations and GAME PIECE staging positions", coverage=Coverage.COVERED)
FIG5_9 = Source(id="src.figure-5-9", label="Figure 5-9 Chain designation", key="Figure 5-9", kind=SourceKind.FIGURE,
                document=DOC, page=28, quote="Figure 5-9 Chain designation", coverage=Coverage.COVERED)
TEXT["Figure 6-2"] = FIG6_2.quote
TEXT["Figure 5-9"] = FIG5_9.quote


def drawing_sheet(key, page, label, quote):
    """A sheet of the Field Layout and Marking drawing. Its quote holds only the numbers and labels the rows use (the
    sheets are marked not to be reproduced). The title block's tolerance for these sheets is +/-.50 on two-place
    decimals; a number in parentheses is a reference dimension."""
    TEXT[key] = quote
    return Source(id=f"src.{key.lower().replace(' ', '-')}", label=label, key=key, kind=SourceKind.FIGURE,
                  document=DRAWINGS, page=page, quote=quote, coverage=Coverage.COVERED)


DWG = {
    "3": drawing_sheet("FE-2024 sheet 3", 3, "FE-2024 sheet 3: zones and markings (plan)",
                       "60.75 76.1 231.20 121.0 120.5 122.62 57.00 106.19 13.00 39.00 17.75 216.25 130.00 24.00; "
                       "2\" Red; 2\" Blue; 2\" Black; 2\" White; Centered on carpet seam; Coincident with front of "
                       "End Wall"),
    "4": drawing_sheet("FE-2024 sheet 4", 4, "FE-2024 sheet 4: AprilTag Coordinates",
                       "AprilTag Coordinates: ID, X, Y, Z, Rotation (origin: the blue ALLIANCE station diamond plate "
                       "and the scoring-table side border polycarbonate, on the carpet; +X toward the red stations, "
                       "+Y away from the scoring table; 0 deg faces the red stations, 90 deg the non-scoring-table "
                       "side); the 16 rows as in TAG_TABLE"),
    "6": drawing_sheet("FE-2024 sheet 6", 6, "FE-2024 sheet 6: NOTE placement (plan)", "114.0 57.00 66.00 29.64"),
}
# --- 5.1 FIELD
FIELD = thing("thing.field", "FIELD", (S5_1,), F.FIELD, SH, term="FIELD")
CARPET = thing("thing.carpet", "carpet", (S5_1,), FS, SH, part_of=(FIELD,), term=Blank.NOT_STATED)
GUARDRAIL = thing("thing.guardrail", "guardrails", (S5_1,), FS, SH, Count(2), (FIELD,), term=Blank.NOT_STATED)
# READING (amended, WP4): the gates are FIXED_STRUCTURE: "Gates are closed and shielded during the MATCH" (5.1), and
# `explain ThingKind` FIXED_STRUCTURE: "a gate closed for the match is fixed".
GATE = thing("thing.gate", "gate in the guardrail", (S5_1,), FS, SH, Count(4), (GUARDRAIL,), term=Blank.NOT_STATED)
ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", (S5_1, S5_6), FS, EA, part_of=(FIELD,),
                      term="ALLIANCE WALL")
WALL_TUBE = thing("thing.alliance-wall-bottom-tube", "bottom square tube of the ALLIANCE WALL", (S5_2,), F.FEATURE, EA,
                  part_of=(ALLIANCE_WALL,), term=Blank.NOT_STATED)
AMP = thing("thing.amp", "AMP", (S5_1, S5_3), FS, EA, part_of=(FIELD,), term="AMP")
SPEAKER = thing("thing.speaker", "SPEAKER", (S5_1, S5_6_1), FS, EA, part_of=(FIELD,), term="SPEAKER")
SOURCE = thing("thing.source", "SOURCE", (S5_1, S5_4), FS, EA, part_of=(FIELD,), term="SOURCE")
STAGE = thing("thing.stage", "STAGE", (S5_1, S5_5), FS, EA, part_of=(FIELD,), term="STAGE")
# READING: the AMP, SPEAKER, SOURCE and STAGE are part of the FIELD ("The FIELD is populated with the following
# elements"); the ALLIANCE WALL bounds the FIELD and its DRIVER STATIONS face it: part of the FIELD as well.
S("st.5.1-1", "5.1", qt("5.1", "Each FIELD for CRESCENDO is an approximately 26 ft. 11¼ in. (~821 cm) by 54 ft. 3¼ in. (~1654 cm) carpeted area",
                        "and guardrails."), "IS", FIELD, "is", rows=[FIELD, CARPET, "dim.field-width", "dim.field-length"],
  object=[ALLIANCE_WALL, "zone.field"])
S("st.5.1-2", "5.1", qt("5.1", "The FIELD is populated with the following elements: ... − 1 AMP per ALLIANCE, ... − 1 SPEAKER per ALLIANCE, ... − 1 SOURCE per ALLIANCE, and ... − 1 STAGE per ALLIANCE."),
  "IS", FIELD, "is populated with", measure="COUNT", number=num("1", "1", "items"), rows=[AMP, SPEAKER, SOURCE, STAGE])
S("st.5.1-3", "5.1", qt("5.1", "The surface of the FIELD is low pile carpet", "comparable gaffers tape."), "IS", CARPET,
  "is", rows=[CARPET])
S("st.5.1-4", "5.1", qt("5.1", "Guardrails form the long edges of the FIELD.", "Gates are closed and shielded during the MATCH."),
  "IS", GUARDRAIL, "is", rows=[GUARDRAIL, GATE, "dim.guardrail-height", "dim.gate-width"])
S("st.5.6-1", "5.6", qt("5.6", "The ALLIANCE WALL separates ROBOTS from DRIVE TEAM members in the ALLIANCE AREA.",
                        "It consists of 3 DRIVER STATIONS and the vertical surfaces behind the SUBWOOFER."),
  "IS", ALLIANCE_WALL, "consists of", rows=[ALLIANCE_WALL, "thing.driver-station"])

# --- 5.2 areas, zones, markings
ALLIANCE_AREA = zone("zone.alliance-area", "ALLIANCE AREA", (S5_2,), term="ALLIANCE AREA")
AMP_ZONE = zone("zone.amp-zone", "AMP ZONE", (S5_2,), part_of=(FIELD,), term="AMP ZONE")
START_ZONE = zone("zone.robot-starting-zone", "ROBOT STARTING ZONE", (S5_2,), part_of=(FIELD,),
                  term="ROBOT STARTING ZONE")
SOURCE_AREA = zone("zone.source-area", "SOURCE AREA", (S5_2,), term="SOURCE AREA")
SOURCE_ZONE = zone("zone.source-zone", "SOURCE ZONE", (S5_2,), part_of=(FIELD,), term="SOURCE ZONE")
STAGE_ZONE = zone("zone.stage-zone", "STAGE ZONE", (S5_2,), part_of=(FIELD,), term="STAGE ZONE")
WING = zone("zone.wing", "WING", (S5_2,), part_of=(FIELD,), term="WING")
# READING: the ROBOT STARTING ZONE "includes the black tape and excludes the AMP ZONE and SOURCE ZONE tape": its own
# boundary tape is included (Tape.INCLUDED); the neighbouring zones' tape belongs to those zones.
# READING (amended, WP4): the tape is placed only by where it is ("the tape used to mark lines and zones throughout
# the FIELD", 5.2); no line says it is part of the FIELD: part_of empty.
TAPE = thing("thing.field-tape", "tape used to mark lines and zones", (S5_2,), MK, SH, Blank.NOT_APPLICABLE, (),
             term=Blank.NOT_STATED)
CENTER_LINE = thing("thing.center-line", "CENTER LINE", (S5_2,), MK, SH, part_of=(FIELD,), term="CENTER LINE")
# READING (amended, WP4): "COACH LINE: a black line in the ALLIANCE AREA" (5.2) places the line; no line says it is
# part of the ALLIANCE AREA: part_of empty.
COACH_LINE = thing("thing.coach-line", "COACH LINE", (S5_2,), MK, EA, part_of=(), term="COACH LINE")
STARTING_LINE = thing("thing.starting-line", "STARTING LINE", (S5_2,), MK, EA, term="STARTING LINE")
STARTING_LINE_EDGE = thing("thing.starting-line-near-edge", "near edge of the STARTING LINE tape", (S5_2,), F.FEATURE, EA,
                           part_of=(STARTING_LINE,), term=Blank.NOT_STATED)
# READING (amended, WP4): "the ALLIANCE colored line that spans the width of the FIELD" (5.2 WING), "The 3 marks in
# front of each SPEAKER" and "the 5 marks along the CENTER LINE" (5.2 SPIKE MARK) place these marks only by where they
# are; no line says they are part of the FIELD or the WING: part_of empty.
WING_LINE = thing("thing.wing-line", "ALLIANCE colored line that spans the width of the FIELD", (S5_2,), MK, EA,
                  part_of=(), term=Blank.NOT_STATED)
# READING (amended, B1): terms NOT_STATED (B0's reverted). "B. 6 NOTES are staged on WING SPIKE MARKS (3 NOTES in
# each WING)," (l.1156, p. 45) and "C. 5 NOTES are staged on CENTER LINE SPIKE MARKS," (l.1158, p. 45) join defined
# words, WING (l.4882) or CENTER LINE (l.4800) and SPIKE MARK (l.4867), that no line defines as one term (the
# glossary, 14, has neither run). Each row is named through the GROUPING, the glossary's SPIKE MARK; both keep 6.3.4.
SPIKE_WING = thing("thing.spike-mark-wing", "SPIKE MARK in front of the SPEAKER", (S5_2, FIG6_2, S6_3_4), MK, EA,
                   Count(3), (), term=Blank.NOT_STATED)
SPIKE_CENTER = thing("thing.spike-mark-center", "SPIKE MARK along the CENTER LINE", (S5_2, FIG6_2, S6_3_4), MK, SH,
                     Count(5), (), term=Blank.NOT_STATED)
# READING (amended, B1): ordered by 5.2: "SPIKE MARK: ... The 3 marks in front of each SPEAKER are made with black
# tape, and the 5 marks along the CENTER LINE are made with black marker" (l.677, p. 24); 6.3.4 B and C (l.1156-1158)
# list them in the same order.
SPIKES = group("thing.spike-marks", "SPIKE MARKS", (S5_2,), (SPIKE_WING, SPIKE_CENTER), SH, term="SPIKE MARK",
               ordered_by=(S5_2,))
S("st.5.2-1", "5.2", qt("5.2", "Unless otherwise specified, the tape used to mark lines and zones throughout the FIELD is 2-in.",
                        "or comparable gaffers tape."), "IS", TAPE, "is", measure="WIDTH", number=num("2", "2", "in"),
  rows=[TAPE, "dim.field-tape-width"])
S("st.5.2-2", "5.2", qt("5.2", "ALLIANCE AREA: a 26 ft. 11⅛ in. wide by 9 ft. 10¼ in. deep", "and the AMP wall."), "IS",
  ALLIANCE_AREA, "is", rows=[ALLIANCE_AREA, "dim.alliance-area-width", "dim.alliance-area-depth"])
S("st.5.2-3", "5.2", qt("5.2", "AMP ZONE: a 10 ft. 10 in. long by 1 ft. 5¾ in. wide", "The AMP ZONE includes the tape."), "IS",
  AMP_ZONE, "is", rows=[AMP_ZONE, "dim.amp-zone-length", "dim.amp-zone-width"])
S("st.5.2-4", "5.2", qt("5.2", "CENTER LINE: a white line that bisects the length of the FIELD"), "IS", CENTER_LINE, "is",
  rows=[CENTER_LINE])
S("st.5.2-5", "5.2", qt("5.2", "COACH LINE: a black line in the ALLIANCE AREA", "to the edge of the ALLIANCE AREA"), "IS",
  COACH_LINE, "is", rows=[COACH_LINE])
S("st.5.2-6", "5.2", qt("5.2", "ROBOT STARTING ZONE: a 6 ft. 4⅛ in.-wide by 23 ft. 8⅛ in.-long",
                        "excludes the AMP ZONE and SOURCE ZONE tape."), "IS", START_ZONE, "is",
  rows=[START_ZONE, "dim.robot-starting-zone-width", "dim.robot-starting-zone-length"])
S("st.5.2-7", "5.2", qt("5.2", "SOURCE AREA: a 5 ft. ¾ in. wide by 15 ft. 10½ in. long", "The SOURCE AREA includes the tape."),
  "IS", SOURCE_AREA, "is", rows=[SOURCE_AREA, "dim.source-area-width", "dim.source-area-length"])
S("st.5.2-8", "5.2", qt("5.2", "SOURCE ZONE: a infinitely tall parallelogram shaped volume",
                        "and includes the ALLIANCE-colored tape."), "IS", SOURCE_ZONE, "is",
  rows=[SOURCE_ZONE, "dim.source-zone-depth"])
S("st.5.2-9", "5.2", qt("5.2", "SPIKE MARK: 1 of 11 1 ft. 1 in. (33 cm) marks", "are made with black marker (see Figure 6-2)."),
  "IS", SPIKES, "is", measure="LENGTH", number=num("13", "13", "in"),
  rows=[SPIKES, SPIKE_WING, SPIKE_CENTER, "dim.spike-mark-length"])
S("st.5.2-10", "5.2", qt("5.2", "STAGE ZONE: an infinitely tall 6-sided volume surrounding the STAGE bounded by and including the ALLIANCE-colored tape."),
  "IS", STAGE_ZONE, "is", rows=[STAGE_ZONE])
S("st.5.2-11", "5.2", qt("5.2", "STARTING LINE: a white line spanning the ALLIANCE AREA", "to the near edge of the tape."), "IS",
  STARTING_LINE, "is", measure="HORIZONTAL_DISTANCE", number=num("24", "24", "in"),
  rows=[STARTING_LINE, STARTING_LINE_EDGE, WALL_TUBE, "dim.starting-line-distance"])
S("st.5.2-12", "5.2", qt("5.2", "WING: an infinitely tall volume bounded by the ALLIANCE WALL", "The WING includes the tape."),
  "IS", WING, "is", rows=[WING, WING_LINE])

# --- 5.3-5.6 elements
# READING (amended, WP4): the AMP pocket is an opening the manual measures across ("Each AMP has a vertical pocket that
# is 3⅞ in. deep (~10 cm), 1 ft. 6 in. tall (~46 cm), and 2 ft. wide", 5.3): a FEATURE of the AMP.
AMP_POCKET = thing("thing.amp-pocket", "AMP pocket", (S5_3,), F.FEATURE, EA, part_of=(AMP,), term=Blank.NOT_STATED)
AMP_BUTTON = thing("thing.amp-button", "AMP button", (S6_5_3,), MS, EA, part_of=(AMP,), term=Blank.NOT_STATED)
# READING (amended, WP4): "by pressing their Coopertition button" (6.5.5) and "the Coopertition button is unused"
# say whose it is but not where; no line puts it on the AMP: part_of empty.
COOP_BUTTON = thing("thing.coopertition-button", "Coopertition button", (S6_5_5,), MS, EA, part_of=(),
                    term=Blank.NOT_STATED)
SOURCE_WALL = thing("thing.source-wall", "SOURCE wall", (S5_4,), FS, EA, part_of=(SOURCE,), term=Blank.NOT_STATED)
# READING (amended, WP4): "Each SOURCE has a 6 ft. 3 ¼ in. wide by 6 in. tall (~191 cm by ~15 cm) opening through
# which NOTES pass to the FIELD" (5.4): an opening the manual measures across, a FEATURE of the SOURCE wall.
SOURCE_OPENING = thing("thing.source-opening", "opening in the SOURCE wall", (S5_4,), F.FEATURE, EA,
                       part_of=(SOURCE_WALL,), term=Blank.NOT_STATED)
CHUTE = thing("thing.chute", "CHUTE", (S5_4,), FS, EA, part_of=(SOURCE,), term="CHUTE")
CHUTE_TOP = thing("thing.chute-source-area-opening", "bottom edge of the CHUTE's SOURCE AREA opening", (S5_4,),
                  F.FEATURE, EA, part_of=(CHUTE,), term=Blank.NOT_STATED)
S("st.5.3-1", "5.3", qt("5.3", "An AMP is a structure used by ROBOTS to pass NOTES to the ALLIANCE AREA.", "There is 1 AMP per ALLIANCE."),
  "IS", AMP, "is", rows=[AMP, "route.note-through-amp", "route.note-through-opponent-amp"])
S("st.5.3-2", "5.3", qt("5.3", "Each AMP has a vertical pocket that is 3⅞ in. deep", "from the closest ALLIANCE WALL."),
  "IS", AMP_POCKET, "is", rows=[AMP_POCKET, "dim.amp-pocket-depth", "dim.amp-pocket-height", "dim.amp-pocket-width",
                                "dim.amp-pocket-bottom", "dim.amp-distance"])
S("st.5.3-3", "5.3", qt("5.3", "To keep the AMP clear for scoring, the HUMAN PLAYER can shift scored NOTES away from the AMP exit."),
  "MAY", "thing.human-player", "shift", scope="OUT_NOT_A_RULE")
S("st.5.4-1", "5.4", qt("5.4", "A SOURCE is an assembly through which HUMAN PLAYERS feed NOTES into the FIELD.",
                        "separates the SOURCE ZONE from the SOURCE AREA."), "IS", SOURCE, "is", rows=[SOURCE, SOURCE_WALL])
S("st.5.4-2", "5.4", qt("5.4", "Each SOURCE has a 6 ft. 3 ¼ in. wide by 6 in. tall", "from the carpet."), "IS",
  SOURCE_OPENING, "is", rows=[SOURCE_OPENING, "dim.source-opening-width", "dim.source-opening-height",
                              "dim.source-opening-bottom"])
S("st.5.4-3", "5.4", qt("5.4", "A 50° sloped tunnel, called the CHUTE,", "is 4 ft. 4¾ in. (~134 cm) above the carpet."), "IS",
  CHUTE, "is", rows=[CHUTE, CHUTE_TOP, "dim.chute-angle", "dim.chute-opening-bottom"], object=["route.note-through-source"])

LEGS = thing("thing.truss-legs", "STAGE truss legs", (S5_5, S6_5_2), FS, EA, Count(3), (STAGE,), term=Blank.NOT_STATED)
CORE = thing("thing.stage-core", "STAGE core", (S5_5,), FS, EA, part_of=(STAGE,), term=Blank.NOT_STATED)
CORE_UNDER = thing("thing.core-underside", "carpet-facing surfaces of the core", (S6_5_2,), FS, EA, part_of=(CORE,),
                   term=Blank.NOT_STATED)
GUSSETS = thing("thing.core-gusset-plates", "polycarbonate gusset plates above the truss feet", (S5_5,), FS, EA,
                Blank.NOT_STATED, (CORE,), term=Blank.NOT_STATED)
POS = (("left", "STAGE Left"), ("right", "STAGE Right"), ("center", "Center STAGE"))
# READING (amended): term NOT_STATED for each position's chain, core face and MICROPHONE (one row per position; the
# manual's MICROPHONE names them all, so no single row owns it).
CHAIN = {k: thing(f"thing.chain-{k}", f"{n} chain", (S5_5, FIG5_9), MS, EA, part_of=(STAGE,), term=Blank.NOT_STATED)
         for k, n in POS}
CHAINS = group("thing.chains", "STAGE chains", (S5_5,), tuple(CHAIN.values()), EA, term=Blank.NOT_STATED)
FACE = {k: thing(f"thing.core-face-{k}", f"{n} chain-facing core surface and nearest flap", (S5_5, S6_5_2), FS, EA,
                 part_of=(CORE,), term=Blank.NOT_STATED) for k, n in POS}
MIC = {k: thing(f"thing.microphone-{k}", f"MICROPHONE above the {n} TRAP", (S5_5,), FS, EA, part_of=(CORE,),
                term=Blank.NOT_STATED)
       for k, n in POS}
# READING (amended, B1): unordered (no ordered_by): "A MICROPHONE is a vertical post centered above each TRAP"
# (5.5, l.771) and every other line name the three only together; the chains' order ("STAGE Left, STAGE Right, and
# Center STAGE", l.751) is the chains', not the MICROPHONES'.
MICS = group("thing.microphones", "MICROPHONES", (S5_5,), tuple(MIC.values()), EA, term="MICROPHONE")
TRAP = thing("thing.trap", "TRAP", (S5_5,), FS, EA, Count(3), (CORE,), term="TRAP")
# READING (amended, WP4): "Each of the 3 wider walls have an opening, covered by a flap, which leads to a TRAP. The
# bottom of each opening is 4 ft. 8½ in. (~144 cm) above the carpet" (5.5): an opening the manual measures, a FEATURE
# of the core.
TRAP_OPENING = thing("thing.trap-opening", "opening to a TRAP, covered by a flap", (S5_5,), F.FEATURE, EA, Count(3), (CORE,),
                     term=Blank.NOT_STATED)
PODIUM = thing("thing.podium", "PODIUM", (S5_5,), FS, EA, part_of=(LEGS,), term="PODIUM")
# READING: Figure 5-9 names the chains as seen from the alliance's own ALLIANCE WALL; the core face, flap, TRAP and
# MICROPHONE behind each chain take that chain's name (5.5: the TRAP is behind each wide wall, the MICROPHONE
# "centered above each TRAP"; 6.5.4 pairs ONSTAGE ROBOTS with the MICROPHONE above them).
S("st.5.5-1", "5.5", qt("5.5", "Each STAGE is a 3-legged structure and 10 ft. 1 in. (~307 cm) from its corresponding ALLIANCE WALL.",
                        "aluminum framing, and polycarbonate sheets."), "IS", STAGE, "is",
  rows=[STAGE, LEGS, "dim.stage-distance"])
S("st.5.5-2", "5.5", qt("5.5", "The center core of the structure suspends from the truss", "an actual clearance of 2 ft. 3⅞ in (~71 cm)."),
  "IS", CORE, "is", rows=[CORE, GUSSETS, "dim.core-clearance", "dim.core-least-clearance"])
S("st.5.5-3", "5.5", qt("5.5", "3 chains, designated STAGE Left, STAGE Right, and Center STAGE", "The chain is ¼-in. Grade 43 zinc plated chain."),
  "IS", CHAINS, "is", rows=[CHAINS, *CHAIN.values(), "dim.chain-attach-height", "dim.chain-lowest",
                            "dim.chain-to-core", "dim.chain-size"])
S("st.5.5-4", "5.5", qt("5.5", "The core structure of the STAGE is a 6-sided column covered by polycarbonate walls.",
                        "the plastic panels covering the volume’s front and back."), "IS", TRAP, "is",
  rows=[TRAP, TRAP_OPENING, *FACE.values(), "dim.trap-opening-bottom"])
S("st.5.5-5", "5.5", qt("5.5", "A MICROPHONE is a vertical post centered above each TRAP", "above the carpet."), "IS", MICS, "is",
  rows=[MICS, *MIC.values(), "dim.microphone-length", "dim.microphone-diameter", "dim.microphone-top"])
S("st.5.5-6", "5.5", qt("5.5", "A PODIUM is an ALLIANCE colored HDPE panel attached to the STAGE leg facing the ALLIANCE WALL.",
                        "mounted just above the top of the truss foot."), "IS", PODIUM, "is",
  rows=[PODIUM, "dim.podium-height", "dim.podium-width"])

SUBWOOFER = thing("thing.subwoofer", "SUBWOOFER", (S5_6_1,), FS, EA, part_of=(SPEAKER,), term="SUBWOOFER")
SUB_PANELS = thing("thing.subwoofer-vertical-panels", "SUBWOOFER vertical panels", (S5_6_1,), FS, EA,
                   Blank.NOT_STATED, (SUBWOOFER,), term=Blank.NOT_STATED)
# READING (amended, WP4): "The SPEAKER features an opening through which ROBOTS score NOTES. ... The opening is 3 ft.
# 5⅜ in. (~105 cm) wide" (5.6.1): an opening the manual measures across, a FEATURE of the SPEAKER.
SPK_OPENING = thing("thing.speaker-opening", "SPEAKER opening", (S5_6_1,), F.FEATURE, EA, part_of=(SPEAKER,),
                    term=Blank.NOT_STATED)
DRIVER_STATION = thing("thing.driver-station", "DRIVER STATION", (S5_6, S5_6_2), FS, ET, part_of=(ALLIANCE_WALL,),
                       term="DRIVER STATION")
DS_BASE = thing("thing.driver-station-base", "DRIVER STATION diamond plate base", (S5_6_2,), FS, ET, part_of=(DRIVER_STATION,),
                term=Blank.NOT_STATED)
DS_WINDOW = thing("thing.driver-station-window", "DRIVER STATION plastic window", (S5_6_2, G202), FS, ET,
                  part_of=(DRIVER_STATION,), term=Blank.NOT_STATED)
DS_SHELF = thing("thing.driver-station-shelf", "DRIVER STATION shelf", (S5_6_2,), FS, ET, part_of=(DRIVER_STATION,),
                 term=Blank.NOT_STATED)
LOOP_TAPE = thing("thing.shelf-loop-tape", "hook-and-loop tape strip on the shelf", (S5_6_2,), FS, ET, part_of=(DS_SHELF,),
                  term=Blank.NOT_STATED)
E_STOP = thing("thing.e-stop", "Emergency Stop (E-Stop) button", (S5_6_2,), MS, ET, part_of=(DS_SHELF,),
               term=Blank.NOT_STATED)
A_STOP = thing("thing.a-stop", "Autonomous Stop (A-Stop) button", (S5_6_2,), MS, ET, part_of=(DS_SHELF,),
               term=Blank.NOT_STATED)
# READING: "the DRIVER STATION to which they are assigned" (G425-B) and "their E-Stop or A-Stop" (G426): each team has
# its own DRIVER STATION (EACH_TEAM), and its buttons with it.
S("st.5.6.1-1", "5.6.1", qt("5.6.1", "A SPEAKER consists of a SUBWOOFER and all elements above and behind the ALLIANCE WALL.",
                            "The roof inside the SPEAKER forms a concave surface against which NOTES bounce."),
  "IS", SPK_OPENING, "is", rows=[SPEAKER, SPK_OPENING, "dim.speaker-opening-bottom", "dim.speaker-opening-top",
                                 "dim.speaker-opening-width", "dim.speaker-opening-depth", "dim.speaker-opening-angle"])
S("st.5.6.1-2", "5.6.1", qt("5.6.1", "The SUBWOOFER is a 6-faced element", "vinyl-coated polycarbonate."), "IS", SUBWOOFER,
  "is", rows=[SUBWOOFER, SUB_PANELS, "dim.subwoofer-height", "dim.subwoofer-panels-height", "dim.subwoofer-depth"])
S("st.5.6.2-1", "5.6.2", qt("5.6.2", "A DRIVER STATION is 1 of 3 assemblies", "to secure the OPERATOR CONSOLE to the shelf."),
  "IS", DRIVER_STATION, "is", rows=[DRIVER_STATION, DS_BASE, DS_WINDOW, DS_SHELF, LOOP_TAPE, "dim.driver-station-base-height",
                                    "dim.driver-station-window-height", "dim.shelf-width", "dim.shelf-depth",
                                    "dim.loop-tape-length", "dim.loop-tape-width"])
S("st.5.6.2-2", "5.6.2", qt("5.6.2", "1 Emergency Stop (E-Stop) button: located on the left side of the DRIVER STATION shelf",
                            "used to deactivate a ROBOT in an emergency"), "IS", E_STOP, "is", rows=[E_STOP])
S("st.5.6.2-3", "5.6.2", qt("5.6.2", "1 Autonomous Stop (A-Stop) button: located on the right side of the DRIVER STATION shelf",
                            "used to DISABLE a ROBOT during AUTO"), "IS", A_STOP, "is", rows=[A_STOP])

# READING (amended, WP4): "1 tag (IDs 4 and 7) is vertically centered above each SUBWOOFER. The 2nd tag (IDs 3 and 8)
# is shifted toward DRIVER STATION 2 and the edge of its panel is 1 ft. 5 in. (~43 cm) from the vertical center of the
# SPEAKER ALLIANCE WALL plastic" (5.8): the two SPEAKER tags are new rows of 1 copy each (thing.apriltag-speaker-centered,
# thing.apriltag-speaker-shifted), so the offset is the shifted tag's only. thing.apriltag-speaker becomes the GROUPING of
# the two, which keeps "The bottom of each tag's panel is 4 ft. 3⅞ in." for both.
# READING (amended, B1): terms NOT_STATED (B0's reverted). "AprilTags" is a mixed-case product name, not a defined
# term: the heading "5.8 AprilTags" (l.911, p. 35) is a caption and the glossary (14) has no entry for it. "SOURCE
# AprilTags (IDs 1, 2, 9, and 10) are mounted to the SOURCE wall." (l.937), "SPEAKER AprilTags (IDs 3, 4, 7, and 8)
# are mounted to the ALLIANCE WALL." (l.945), "Figure 5-23 AMP AprilTag" (l.957) and "Figure 5-24 STAGE AprilTags"
# (l.967) qualify it with a defined word; no line defines them. No GROUPING here has a term, so each is "no name".
APRIL = {k: thing(f"thing.apriltag-{k}", f"{n} AprilTags (IDs {ids})", (S5_8,), ST_, EA, Count(c), (w,),
                  term=Blank.NOT_STATED)
         for k, n, ids, c, w in (("source", "SOURCE", "1, 2, 9, 10", 2, SOURCE_WALL),
                                 ("speaker-centered", "SPEAKER", "4 and 7", 1, ALLIANCE_WALL),
                                 ("speaker-shifted", "SPEAKER", "3 and 8", 1, ALLIANCE_WALL),
                                 ("amp", "AMP", "5, 6", 1, AMP), ("stage", "STAGE", "11-16", 3, CORE))}
APRIL_SPEAKER = group("thing.apriltag-speaker", "SPEAKER AprilTags (IDs 3, 4, 7, 8)", (S5_8,),
                      (APRIL["speaker-centered"], APRIL["speaker-shifted"]), EA, term=Blank.NOT_STATED)
APRILTAGS = group("thing.apriltags", "AprilTags", (S5_8,), tuple(APRIL.values()), EA, term=Blank.NOT_STATED)
# READING (amended, WP4): new row. "AprilTags 1-10 are mounted to and centered on a 10½ in. (~27 cm) square
# polycarbonate panel; AprilTags 11-16 are mounted to an aluminum plate" (5.8): the panel is a FEATURE of the SOURCE,
# SPEAKER and AMP tags only (5 per alliance: 2 SOURCE, 2 SPEAKER, 1 AMP), so its width is not given to the STAGE tags.
APRIL_PANEL = thing("thing.apriltag-panel", "polycarbonate panel of AprilTags 1-10", (S5_8,), F.FEATURE, EA, Count(5),
                    (APRIL["source"], APRIL["speaker-centered"], APRIL["speaker-shifted"], APRIL["amp"]),
                    term=Blank.NOT_STATED)
SOURCE_CENTER = thing("thing.source-vertical-center", "vertical center of the SOURCE", (S5_8,), F.FEATURE, EA,
                      part_of=(SOURCE,), term=Blank.NOT_STATED)
SPEAKER_CENTER = thing("thing.speaker-vertical-center", "vertical center of the SPEAKER ALLIANCE WALL plastic", (S5_8,),
                       F.FEATURE, EA, part_of=(ALLIANCE_WALL,), term=Blank.NOT_STATED)
S("st.5.8-1", "5.8", qt("5.8", "AprilTags are 8⅛ in. (~20 cm) square targets", "positioned as shown in Figure 5-19."), "IS",
  APRILTAGS, "is", rows=[APRILTAGS, *APRIL.values(), "dim.apriltag-width"])
S("st.5.8-2", "5.8", qt("5.8", "All markers are from the 36h11 tag family, IDs 1-16.", "they are repaired with gaffers tape."),
  "IS", APRILTAGS, "is", rows=[APRIL_PANEL, "dim.apriltag-panel-width"])
S("st.5.8-3", "5.8", qt("5.8", "SOURCE AprilTags (IDs 1, 2, 9, and 10) are mounted to the SOURCE wall.",
                        "from the vertical center of the SOURCE."), "IS", APRIL["source"], "is",
  rows=[SOURCE_CENTER, "dim.apriltag-source-bottom", "dim.apriltag-source-offset"])
S("st.5.8-4", "5.8", qt("5.8", "SPEAKER AprilTags (IDs 3, 4, 7, and 8) are mounted to the ALLIANCE WALL.",
                        "from the vertical center of the SPEAKER ALLIANCE WALL plastic."), "IS", APRIL_SPEAKER, "is",
  rows=[APRIL_SPEAKER, APRIL["speaker-centered"], APRIL["speaker-shifted"], SPEAKER_CENTER, "dim.apriltag-speaker-bottom",
        "dim.apriltag-speaker-offset"])
S("st.5.8-5", "5.8", qt("5.8", "AMP AprilTag panels (IDs 5 and 6) are 4 ft. ⅛ in. (~122 cm) above the carpet and centered vertically above the AMP wall."),
  "IS", APRIL["amp"], "is", rows=["dim.apriltag-amp-bottom"])
S("st.5.8-6", "5.8", qt("5.8", "STAGE AprilTag plates (IDs 11-16) are 3 ft. 11½ in. (~121 cm) above the carpet",
                        "These tags are behind ¼-in. (~6 mm) thick polycarbonate."), "IS", APRIL["stage"], "is",
  rows=["dim.apriltag-stage-bottom"])
# READING: which AprilTag ID is on which element is in the quotes and Figure 5-19; no rule uses the IDs.
# READING (amended, field geometry): each AprilTag's place, from the table of FE-2024 sheet 4 (the drawing section 5
# refers to), turned into the field frame. The sheet's origin is the corner of the blue ALLIANCE station diamond plate
# and the scoring-table side border's polycarbonate, on the carpet, +X toward red, +Y away from the scoring table. The
# table is symmetric about X = 325.61 in (each tag pairs with its mirror image across the CENTER LINE: IDs 1 and 10, 2
# and 9, 3 and 8, 4 and 7, 13 and 14) and the STAGE tags on the carpet seam are at Y = 161.62 in, so x = 325.61 - X,
# y = 161.62 - Y and z = Z (in), each to the centre of the tag. heading = Z-rotation + 180 deg (0 deg faces red, 90 deg
# the side away from the scoring table). Which element carries each ID is Figure 5-19's (5.8); alliances as the
# element's own: the SOURCE carrying IDs 1 and 2 is the blue SOURCE, at the red end.
TAG_TABLE = {1: ("593.68", "9.68", "53.38", 120), 2: ("637.21", "34.79", "53.38", 120),
             3: ("652.73", "196.17", "57.13", 180), 4: ("652.73", "218.42", "57.13", 180),
             5: ("578.77", "323.00", "53.38", 270), 6: ("72.5", "323.00", "53.38", 270),
             7: ("-1.50", "218.42", "57.13", 0), 8: ("-1.50", "196.17", "57.13", 0),
             9: ("14.02", "34.79", "53.38", 60), 10: ("57.54", "9.68", "53.38", 60),
             11: ("468.69", "146.19", "52.00", 300), 12: ("468.69", "177.10", "52.00", 60),
             13: ("441.74", "161.62", "52.00", 180), 14: ("209.48", "161.62", "52.00", 0),
             15: ("182.73", "177.10", "52.00", 120), 16: ("182.73", "146.19", "52.00", 240)}
TAG_ROWS = {1: ("source", "BLUE"), 2: ("source", "BLUE"), 9: ("source", "RED"), 10: ("source", "RED"),
            3: ("speaker-shifted", "RED"), 8: ("speaker-shifted", "BLUE"), 4: ("speaker-centered", "RED"),
            7: ("speaker-centered", "BLUE"), 5: ("amp", "RED"), 6: ("amp", "BLUE"),
            **{n: ("stage", "RED" if n <= 13 else "BLUE") for n in range(11, 17)}}
TAG_LOCATIONS = [Location(id=f"loc.apriltag-{n}", label=f"AprilTag ID {n}", sources=(S5_8, DWG["4"]),
                          of=APRIL[TAG_ROWS[n][0]], alliance=Alliance[TAG_ROWS[n][1]], copy=n,
                          x=inch(Fraction("325.61") - Fraction(x)), y=inch(Fraction("161.62") - Fraction(y)),
                          z=inch(Fraction(z)), heading=Angle((r + 180 + 179) % 360 - 179))
                 for n, (x, y, z, r) in TAG_TABLE.items()]
# "AprilTags ... positioned as shown in Figure 5-19" (5.8): the statement placing them names their Location rows.
next(x for x in STATEMENTS if x["id"] == "st.5.8-1")["rows"].extend(loc.id for loc in TAG_LOCATIONS)
for _loc in TAG_LOCATIONS:
    _x, _y, _z, _r = TAG_TABLE[_loc.copy]
    S(f"st.fe-2024-sheet-4-{_loc.copy}", "FE-2024 sheet 4", f"{_loc.copy} {_x} {_y} {_z} {_r}°", "IS", _loc.of,
      "be located", read_from="IMAGE", rows=[_loc])

# --- sizes (5.1-5.8), all nominal (Section 5: "dimensions included in the manual are nominal")
NOM, APPROX = Exactness.NOMINAL, Exactness.APPROXIMATE
CARPET_D = Datum.FIELD_CARPET
_DIMS = (
    ("dim.field-width", "FIELD width", S5_1, FIELD, Measure.WIDTH, ft(26, Fraction(45, 4)), APPROX, Blank.NOT_APPLICABLE),
    # READING (amended): the FIELD's long size is its DEPTH (one form: Measure.DEPTH, the x of the field frame); 5.1
    # prints the two sizes without naming them.
    ("dim.field-length", "FIELD depth (its long size)", S5_1, FIELD, Measure.DEPTH, ft(54, Fraction(13, 4)), APPROX,
     Blank.NOT_APPLICABLE),
    ("dim.guardrail-height", "guardrail height", S5_1, GUARDRAIL, Measure.HEIGHT, ft(1, 8), NOM, Blank.NOT_APPLICABLE),
    ("dim.gate-width", "gate passthrough, open", S5_1, GATE, Measure.WIDTH, ft(3, 2), NOM, Blank.NOT_APPLICABLE),
    ("dim.field-tape-width", "tape width", S5_2, TAPE, Measure.WIDTH, inch(2), NOM, Blank.NOT_APPLICABLE),
    ("dim.alliance-area-width", "ALLIANCE AREA width", S5_2, ALLIANCE_AREA, Measure.WIDTH, ft(26, Fraction(89, 8)), NOM, Blank.NOT_APPLICABLE),
    ("dim.alliance-area-depth", "ALLIANCE AREA depth", S5_2, ALLIANCE_AREA, Measure.DEPTH, ft(9, Fraction(41, 4)), NOM, Blank.NOT_APPLICABLE),
    ("dim.amp-zone-length", "AMP ZONE length", S5_2, AMP_ZONE, Measure.LENGTH, ft(10, 10), NOM, Blank.NOT_APPLICABLE),
    ("dim.amp-zone-width", "AMP ZONE width", S5_2, AMP_ZONE, Measure.WIDTH, ft(1, Fraction(23, 4)), NOM, Blank.NOT_APPLICABLE),
    ("dim.robot-starting-zone-width", "ROBOT STARTING ZONE width", S5_2, START_ZONE, Measure.WIDTH, ft(6, Fraction(33, 8)), NOM, Blank.NOT_APPLICABLE),
    ("dim.robot-starting-zone-length", "ROBOT STARTING ZONE length", S5_2, START_ZONE, Measure.LENGTH, ft(23, Fraction(65, 8)), NOM, Blank.NOT_APPLICABLE),
    ("dim.source-area-width", "SOURCE AREA width", S5_2, SOURCE_AREA, Measure.WIDTH, ft(5, Fraction(3, 4)), NOM, Blank.NOT_APPLICABLE),
    ("dim.source-area-length", "SOURCE AREA length", S5_2, SOURCE_AREA, Measure.LENGTH, ft(15, Fraction(21, 2)), NOM, Blank.NOT_APPLICABLE),
    ("dim.source-zone-depth", "SOURCE ZONE depth from the SOURCE wall", S5_2, SOURCE_ZONE, Measure.DEPTH, ft(1, Fraction(27, 4)), NOM, Blank.NOT_APPLICABLE),
    ("dim.spike-mark-length", "SPIKE MARK length", S5_2, SPIKES, Measure.LENGTH, ft(1, 1), NOM, Blank.NOT_APPLICABLE),
    ("dim.starting-line-distance", "STARTING LINE from the bottom tube of the ALLIANCE WALL", S5_2, STARTING_LINE_EDGE,
     Measure.HORIZONTAL_DISTANCE, ft(2), NOM, own(WALL_TUBE)),
    ("dim.amp-pocket-depth", "AMP pocket depth", S5_3, AMP_POCKET, Measure.DEPTH, inch(Fraction(31, 8)), NOM, Blank.NOT_APPLICABLE),
    ("dim.amp-pocket-height", "AMP pocket height", S5_3, AMP_POCKET, Measure.HEIGHT, ft(1, 6), NOM, Blank.NOT_APPLICABLE),
    ("dim.amp-pocket-width", "AMP pocket width", S5_3, AMP_POCKET, Measure.WIDTH, ft(2), NOM, Blank.NOT_APPLICABLE),
    ("dim.amp-pocket-bottom", "bottom of the AMP pocket above the carpet", S5_3, AMP_POCKET, Measure.BOTTOM_ABOVE, ft(2, 2), NOM, CARPET_D),
    ("dim.amp-distance", "AMP from the closest ALLIANCE WALL", S5_3, AMP, Measure.DISTANCE, ft(4, Fraction(3, 2)), NOM, own(ALLIANCE_WALL)),
    ("dim.source-opening-width", "SOURCE opening width", S5_4, SOURCE_OPENING, Measure.WIDTH, ft(6, Fraction(13, 4)), NOM, Blank.NOT_APPLICABLE),
    ("dim.source-opening-height", "SOURCE opening height", S5_4, SOURCE_OPENING, Measure.HEIGHT, inch(6), NOM, Blank.NOT_APPLICABLE),
    ("dim.source-opening-bottom", "bottom of the SOURCE opening above the carpet", S5_4, SOURCE_OPENING, Measure.BOTTOM_ABOVE, ft(3, Fraction(3, 4)), NOM, CARPET_D),
    ("dim.chute-angle", "CHUTE slope", S5_4, CHUTE, Measure.ANGLE, Angle(50), NOM, CARPET_D),
    ("dim.chute-opening-bottom", "bottom edge of the CHUTE's SOURCE AREA opening above the carpet", S5_4, CHUTE_TOP, Measure.BOTTOM_ABOVE, ft(4, Fraction(19, 4)), NOM, CARPET_D),
    ("dim.stage-distance", "STAGE from its ALLIANCE WALL", S5_5, STAGE, Measure.DISTANCE, ft(10, 1), NOM, own(ALLIANCE_WALL)),
    ("dim.core-clearance", "core aluminum surfaces above the carpet", S5_5, CORE, Measure.BOTTOM_ABOVE, ft(2, Fraction(17, 4)), NOM, CARPET_D),
    ("dim.core-least-clearance", "least clearance under the core", S5_5, GUSSETS, Measure.BOTTOM_ABOVE, ft(2, Fraction(31, 8)), NOM, CARPET_D),
    ("dim.chain-attach-height", "chain attachment above the carpet", S5_5, CHAINS, Measure.TOP_ABOVE, ft(4), NOM, CARPET_D),
    ("dim.chain-lowest", "lowest point of a chain above the carpet", S5_5, CHAINS, Measure.BOTTOM_ABOVE, ft(2, Fraction(17, 4)), NOM, CARPET_D),
    ("dim.chain-to-core", "chain from the face of the STAGE core", S5_5, CHAINS, Measure.HORIZONTAL_DISTANCE, ft(1, Fraction(37, 8)), NOM, own(CORE)),
    ("dim.chain-size", "¼-in. Grade 43 chain", S5_5, CHAINS, Measure.DIAMETER, inch(Fraction(1, 4)), NOM, Blank.NOT_APPLICABLE),
    ("dim.trap-opening-bottom", "bottom of each TRAP opening above the carpet", S5_5, TRAP_OPENING, Measure.BOTTOM_ABOVE, ft(4, Fraction(17, 2)), NOM, CARPET_D),
    ("dim.microphone-length", "MICROPHONE length", S5_5, MICS, Measure.HEIGHT, ft(1), NOM, Blank.NOT_APPLICABLE),
    ("dim.microphone-diameter", "MICROPHONE outer diameter", S5_5, MICS, Measure.DIAMETER, inch(Fraction(166, 100)), NOM, Blank.NOT_APPLICABLE),
    ("dim.microphone-top", "top of each MICROPHONE above the carpet", S5_5, MICS, Measure.TOP_ABOVE, ft(7, Fraction(17, 4)), NOM, CARPET_D),
    ("dim.podium-height", "PODIUM height", S5_5, PODIUM, Measure.HEIGHT, ft(1, Fraction(23, 4)), NOM, Blank.NOT_APPLICABLE),
    ("dim.podium-width", "PODIUM width", S5_5, PODIUM, Measure.WIDTH, inch(10), NOM, Blank.NOT_APPLICABLE),
    ("dim.speaker-opening-bottom", "lowest edge of the SPEAKER opening above the carpet", S5_6_1, SPK_OPENING, Measure.BOTTOM_ABOVE, ft(6, 6), NOM, CARPET_D),
    ("dim.speaker-opening-top", "highest edge of the SPEAKER opening above the carpet", S5_6_1, SPK_OPENING, Measure.TOP_ABOVE, ft(6, Fraction(87, 8)), NOM, CARPET_D),
    ("dim.speaker-opening-width", "SPEAKER opening width", S5_6_1, SPK_OPENING, Measure.WIDTH, ft(3, Fraction(43, 8)), NOM, Blank.NOT_APPLICABLE),
    ("dim.speaker-opening-depth", "SPEAKER opening extends into the FIELD", S5_6_1, SPK_OPENING, Measure.DEPTH, ft(1, 6), NOM, Blank.NOT_APPLICABLE),
    ("dim.speaker-opening-angle", "plane of the SPEAKER opening, upward angle", S5_6_1, SPK_OPENING, Measure.ANGLE, Angle(14), NOM, CARPET_D),
    ("dim.subwoofer-height", "SUBWOOFER height", S5_6_1, SUBWOOFER, Measure.HEIGHT, ft(3, 1), NOM, Blank.NOT_APPLICABLE),
    ("dim.subwoofer-panels-height", "SUBWOOFER vertical panels height", S5_6_1, SUB_PANELS, Measure.HEIGHT, inch(Fraction(67, 8)), NOM, Blank.NOT_APPLICABLE),
    # READING (amended, WP4): the SUBWOOFER is "positioned against the ALLIANCE WALL" and "extends 3 ft. ⅛ in. (~92 cm)
    # from the ALLIANCE WALL" (5.6.1): its own front-to-back size, a DEPTH with no reference.
    ("dim.subwoofer-depth", "SUBWOOFER extends from the ALLIANCE WALL", S5_6_1, SUBWOOFER, Measure.DEPTH, ft(3, Fraction(1, 8)), NOM, Blank.NOT_APPLICABLE),
    ("dim.driver-station-base-height", "DRIVER STATION base height", S5_6_2, DS_BASE, Measure.HEIGHT, ft(3, Fraction(3, 4)), NOM, Blank.NOT_APPLICABLE),
    ("dim.driver-station-window-height", "DRIVER STATION plastic sheet height", S5_6_2, DS_WINDOW, Measure.HEIGHT, ft(3, 6), NOM, Blank.NOT_APPLICABLE),
    ("dim.shelf-width", "DRIVER STATION shelf width", S5_6_2, DS_SHELF, Measure.WIDTH, ft(5, 9), NOM, Blank.NOT_APPLICABLE),
    ("dim.shelf-depth", "DRIVER STATION shelf depth", S5_6_2, DS_SHELF, Measure.DEPTH, ft(1, Fraction(1, 4)), NOM, Blank.NOT_APPLICABLE),
    ("dim.loop-tape-length", "hook-and-loop strip length", S5_6_2, LOOP_TAPE, Measure.LENGTH, ft(4, 6), NOM, Blank.NOT_APPLICABLE),
    ("dim.loop-tape-width", "hook-and-loop strip width", S5_6_2, LOOP_TAPE, Measure.WIDTH, inch(2), NOM, Blank.NOT_APPLICABLE),
    ("dim.apriltag-width", "AprilTag square size", S5_8, APRILTAGS, Measure.WIDTH, inch(Fraction(65, 8)), NOM, Blank.NOT_APPLICABLE),
    # READING (amended, WP4): the 10½ in. square panel is that of AprilTags 1-10 only (5.8): of the panel FEATURE.
    ("dim.apriltag-panel-width", "polycarbonate panel of AprilTags 1-10", S5_8, APRIL_PANEL, Measure.WIDTH, inch(Fraction(21, 2)), NOM, Blank.NOT_APPLICABLE),
    ("dim.apriltag-source-bottom", "bottom of a SOURCE AprilTag panel above the carpet", S5_8, APRIL["source"], Measure.BOTTOM_ABOVE, ft(4, Fraction(1, 8)), NOM, CARPET_D),
    ("dim.apriltag-source-offset", "SOURCE AprilTag panel from the vertical center of the SOURCE", S5_8, APRIL["source"], Measure.HORIZONTAL_DISTANCE, ft(1, Fraction(59, 8)), NOM, own(SOURCE_CENTER)),
    # READING (amended, WP4): "The bottom of each tag's panel is 4 ft. 3⅞ in." (5.8): of the GROUPING of both SPEAKER tags.
    ("dim.apriltag-speaker-bottom", "bottom of a SPEAKER AprilTag panel above the carpet", S5_8, APRIL_SPEAKER, Measure.BOTTOM_ABOVE, ft(4, Fraction(31, 8)), NOM, CARPET_D),
    # READING (amended, WP4): "The 2nd tag (IDs 3 and 8) is shifted ... the edge of its panel is 1 ft. 5 in." (5.8): of
    # the shifted tag only.
    ("dim.apriltag-speaker-offset", "2nd SPEAKER AprilTag panel edge from the vertical center", S5_8, APRIL["speaker-shifted"], Measure.HORIZONTAL_DISTANCE, ft(1, 5), NOM, own(SPEAKER_CENTER)),
    ("dim.apriltag-amp-bottom", "AMP AprilTag panel above the carpet", S5_8, APRIL["amp"], Measure.BOTTOM_ABOVE, ft(4, Fraction(1, 8)), NOM, CARPET_D),
    ("dim.apriltag-stage-bottom", "STAGE AprilTag plate above the carpet", S5_8, APRIL["stage"], Measure.BOTTOM_ABOVE, ft(3, Fraction(23, 2)), NOM, CARPET_D),
    ("dim.spike-mark-center-spacing", "spacing of CENTER LINE SPIKE MARKS", FIG6_2, SPIKE_CENTER, Measure.SPACING, ft(5, 6), NOM, Blank.NOT_APPLICABLE),
    ("dim.spike-mark-wing-spacing", "spacing of WING SPIKE MARKS", FIG6_2, SPIKE_WING, Measure.SPACING, ft(4, 9), NOM, Blank.NOT_APPLICABLE),
    ("dim.spike-mark-wing-distance", "WING SPIKE MARKS from the ALLIANCE WALL", FIG6_2, SPIKE_WING, Measure.HORIZONTAL_DISTANCE, ft(9, 6), NOM, own(ALLIANCE_WALL)),
)
# READING (amended, field geometry): the sizes FE-2024 sheets 3 and 6 print with the same value as the manual cite the
# sheet as well (the drawings say where each is measured from); a sheet value that differs from the manual's (sheet 3's
# 76.1 for the 6 ft. 4 1/8 in. ROBOT STARTING ZONE) is not cited, and the field geometry lists it.
DWG_CITES = {"dim.amp-zone-width": ("3", "17.75"), "dim.amp-zone-length": ("3", "130.00"),
             "dim.source-area-width": ("3", "60.75"), "dim.stage-distance": ("3", "121.0"),
             "dim.starting-line-distance": ("3", "24.00"), "dim.spike-mark-wing-spacing": ("3", "57.00"),
             "dim.spike-mark-wing-distance": ("6", "114.0"), "dim.spike-mark-center-spacing": ("6", "66.00")}
DIMS = [dim(i, label, ((src, S5) if src is not FIG6_2 else (src,)) + ((DWG[DWG_CITES[i][0]],) if i in DWG_CITES else ()),
            of, m, band(v, exactness=ex), ref)
        for i, label, src, of, m, v, ex, ref in _DIMS]
for _n, (_d, (_sheet, _q)) in enumerate(DWG_CITES.items(), 1):
    _row = next(d for d in DIMS if d.id == _d)
    S(f"st.fe-2024-sheet-{_sheet}-{_n}", f"FE-2024 sheet {_sheet}", _q, "IS", _row.of, "measure", read_from="IMAGE",
      measure=_row.measure.name, number=num(_q, _q, "in"), rows=[_d])
S("st.5-1", "5", qt("5", "Illustrations included in this section are for a general visual understanding",
                    "and dimensions included in the manual are nominal."), "IS", FIELD, "are nominal",
  rows=[d for d in DIMS if S5 in d.sources])
for _n, (_q, _d) in enumerate((("5 ft. 6 in. (~168 cm)", "dim.spike-mark-center-spacing"),
                               ("4 ft. 9 in. (~145 cm)", "dim.spike-mark-wing-spacing"),
                               ("9 ft. 6 in. (~290 cm)", "dim.spike-mark-wing-distance")), 1):
    S(f"st.figure-6-2-{_n}", "Figure 6-2", _q, "IS", _d, "is", read_from="IMAGE", rows=[_d],
      object=[SPIKE_CENTER if _n == 1 else SPIKE_WING])

# --- pieces and their staging (5.7, 6.3.4)
NOTE = Piece(id="piece.note", label="NOTE", sources=(S5_7,), shape=Shape.RING, firmness=Firmness.FLEXIBLE, belongs=SH,
                term="NOTE")
HIGH_NOTE = Piece(id="piece.high-note", label="HIGH NOTE", sources=(S5_7,), shape=Shape.RING, firmness=Firmness.FLEXIBLE,
                  belongs=EA, term="HIGH NOTE")
# READING (amended): "A HIGH NOTE is the same size, shape, and material as a NOTE" (5.7): the NOTE's sizes are the
# HIGH NOTE's too, written once. The edges the diameters are measured on are an edge of either kind (part_of both,
# copy by copy), and the thickness is of the GAME PIECE ("a NOTE or a HIGH NOTE", glossary), a GROUPING of the two.
# The weight is the NOTE's only: the HIGH NOTE's tape may change it.
NOTE_INNER = thing("thing.note-inside", "NOTE inside edge", (S5_7,), F.FEATURE, SH, part_of=(NOTE, HIGH_NOTE),
                   term=Blank.NOT_STATED)
NOTE_OUTER = thing("thing.note-outside", "NOTE outside edge", (S5_7,), F.FEATURE, SH, part_of=(NOTE, HIGH_NOTE),
                   term=Blank.NOT_STATED)
NOTE_KINDS = thing("thing.game-piece", "NOTE or HIGH NOTE", (S5_7,), F.GROUPING, SH, Blank.NOT_APPLICABLE,
                   members=(NOTE, HIGH_NOTE), term="GAME PIECE")
GAME_PIECES = (NOTE, anyc(HIGH_NOTE))
# READING: HIGH NOTES belong to each alliance: 3 are staged on each AMP and entered by that alliance's HUMAN PLAYER
# (G430); NOTES are shared (any alliance may score any NOTE).
NOTE_DIMS = (
    dim("dim.note-inside-diameter", "NOTE inside diameter", (S5_7,), NOTE_INNER, Measure.DIAMETER, band(inch(10))),
    dim("dim.note-outside-diameter", "NOTE outside diameter", (S5_7,), NOTE_OUTER, Measure.DIAMETER, band(ft(1, 2))),
    dim("dim.note-thickness", "NOTE thickness", (S5_7,), NOTE_KINDS, Measure.THICKNESS, band(inch(2))),
    dim("dim.note-mass", "NOTE weight", (S5_7,), NOTE, Measure.MASS,
        band(Mass(Fraction(83, 10), "oz"), Mass(Fraction(81, 10), "oz"), Mass(Fraction(85, 10), "oz"))))
S("st.5.7-1", "5.7", qt("5.7", "A NOTE is an orange foam torus", "NOTES are available for purchase from AndyMark, am-4999."), "IS",
  NOTE, "is", rows=[NOTE, NOTE_INNER, NOTE_OUTER, *NOTE_DIMS])
S("st.5.7-2", "5.7", qt("5.7", "Generally, a NOTE that still appears to look approximately like a NOTE is considered a NOTE",
                        "Small chunks of a NOTE are not considered a NOTE."), "IS", NOTE, "is considered", rows=[NOTE])
# READING (amended, E1): the HIGH NOTE's weight is NOT_STATED. 5.7 (p. 34, l.901) says it "is the same size, shape,
# and material as a NOTE but also has 3 equidistant pieces of white gaffers tape": size, shape and material are not
# weight, and the tape adds to it, so the NOTE's "8.3 ± 0.2 oz" (l.897) is not stated for it. No other line weighs it.
HIGH_NOTE_MASS = NotStated(id="notstated.high-note-mass", label="HIGH NOTE weight", role=Blank.NOT_APPLICABLE,
                           measure=Measure.MASS, stage=Blank.NOT_APPLICABLE, piece=HIGH_NOTE, sources=(S5_7,),
                           reason="5.7 says a HIGH NOTE is the same size, shape and material as a NOTE but also has 3 "
                                  "pieces of white gaffers tape; it gives the NOTE's weight (8.3 ± 0.2 oz), never the "
                                  "HIGH NOTE's, and the tape adds to it.")
S("st.5.7-3", "5.7", qt("5.7", "A HIGH NOTE is the same size, shape, and material as a NOTE", "wrap around the circular cross-section."),
  "IS", HIGH_NOTE, "is", rows=[HIGH_NOTE, NOTE_KINDS, HIGH_NOTE_MASS], object=[NOTE_INNER, NOTE_OUTER])

G_ROBOT = gloss("ROBOT")
ROBOT = thing("thing.robot", "ROBOT", (S8, G_ROBOT), F.ROBOT, EA, Count(3), term="ROBOT")
NOTES_ALL = Supply(id="supply.notes", label="NOTES staged for each MATCH", sources=(S6_3_4,), piece=NOTE, at=FIELD,
                   whose=SH, least=Count(107), most=Count(107), chosen=Choice.FIXED, share_of=())
NOTES_SOURCE = Supply(id="supply.notes-source-area", label="NOTES in each SOURCE AREA, with any not preloaded",
                      sources=(S6_3_4, FIG6_2), piece=NOTE, at=own(SOURCE_AREA), whose=EA, least=Count(45),
                      most=Count(48), chosen=Choice.TEAMS_CHOOSE, share_of=(NOTES_ALL,))
NOTES_WING = Supply(id="supply.notes-wing", label="NOTES on WING SPIKE MARKS", sources=(S6_3_4,), piece=NOTE,
                    at=own(SPIKE_WING), whose=EA, least=Count(3), most=Count(3), chosen=Choice.FIXED, share_of=(NOTES_ALL,))
NOTES_CENTER = Supply(id="supply.notes-center", label="NOTES on CENTER LINE SPIKE MARKS", sources=(S6_3_4,), piece=NOTE,
                      at=SPIKE_CENTER, whose=SH, least=Count(5), most=Count(5), chosen=Choice.FIXED, share_of=(NOTES_ALL,))
NOTES_PRELOAD = Supply(id="supply.notes-preload", label="NOTE preloaded in a ROBOT", sources=(S6_3_4,), piece=NOTE,
                       at=own(ROBOT), whose=Belonging.EACH_ROBOT, least=Count(0), most=Count(1),
                       chosen=Choice.TEAMS_CHOOSE, share_of=(NOTES_ALL,))
HIGH_NOTES = Supply(id="supply.high-notes", label="HIGH NOTES staged on top of each AMP", sources=(S6_3_4, FIG6_2),
                    piece=HIGH_NOTE, at=own(AMP), whose=EA, least=Count(3), most=Count(3), chosen=Choice.FIXED,
                    share_of=())
# READING: "A NOTE not pre-loaded in a ROBOT is staged with NOTES in the ALLIANCE'S SOURCE AREA": each SOURCE AREA holds
# 45 to 48 (Figure 6-2 "NOTES X 45-48"), the alliance's 3 ROBOTS choosing; "fully supported by the ROBOT" is G303-H.
S("st.6.3.4-1", "6.3.4", qt("6.3.4", "3 HIGH NOTES are staged on top of each AMP."), "IS", HIGH_NOTES, "staged",
  measure="COUNT", number=num("3", "3", "items"), rows=[HIGH_NOTES])
S("st.6.3.4-2", "6.3.4", qt("6.3.4", "107 NOTES are staged for each MATCH as follows (reference Figure 6-2):"), "IS",
  NOTES_ALL, "staged", measure="COUNT", number=num("107", "107", "items"), rows=[NOTES_ALL])
S("st.6.3.4-3", "6.3.4", qt("6.3.4", "90 NOTES are staged in the SOURCE AREAS (45 NOTES in each SOURCE AREA),"), "IS",
  NOTES_SOURCE, "staged", measure="COUNT", number=num("45", "48", "items"), rows=[NOTES_SOURCE])
S("st.6.3.4-4", "6.3.4", qt("6.3.4", "6 NOTES are staged on WING SPIKE MARKS (3 NOTES in each WING),"), "IS", NOTES_WING,
  "staged", measure="COUNT", number=num("3", "3", "items"), rows=[NOTES_WING, SPIKE_WING])
S("st.6.3.4-5", "6.3.4", qt("6.3.4", "5 NOTES are staged on CENTER LINE SPIKE MARKS,"), "IS", NOTES_CENTER, "staged",
  measure="COUNT", number=num("5", "5", "items"), rows=[NOTES_CENTER, SPIKE_CENTER])
S("st.6.3.4-6", "6.3.4", qt("6.3.4", "6 NOTES may be preloaded in ROBOTS, 1 per ROBOT, by the ROBOTS’ DRIVE TEAMS",
                            "is staged with NOTES in the ALLIANCE’S SOURCE AREA."), "IS", NOTES_PRELOAD, "preloaded",
  measure="COUNT", number=num("0", "1", "items"), rows=[NOTES_PRELOAD],
  object=["ach.note-fully-supported-by-robot", "limit.g303-h"])
S("st.figure-6-2-4", "Figure 6-2", "NOTES X 45-48", "IS", NOTES_SOURCE, "staged", read_from="IMAGE", measure="COUNT",
  number=num("45", "48", "items"), rows=[NOTES_SOURCE])
S("st.figure-6-2-5", "Figure 6-2", "HIGH NOTES X 3", "IS", HIGH_NOTES, "staged", read_from="IMAGE", measure="COUNT",
  number=num("3", "3", "items"), rows=[HIGH_NOTES])

# --- people (6.2, Table 6-1) and team equipment
P = F.PERSON
COACH = thing("thing.coach", "COACH", (T6_1,), P, ET)
TECHNICIAN = thing("thing.technician", "TECHNICIAN", (T6_1,), P, ET)
DRIVER = thing("thing.driver", "DRIVER", (T6_1,), P, ET, Blank.NOT_APPLICABLE)
HUMAN_PLAYER = thing("thing.human-player", "HUMAN PLAYER", (T6_1,), P, ET, Blank.NOT_APPLICABLE, term="HUMAN PLAYER")
DRIVERS_AND_HPS = group("thing.drivers-and-human-players", "DRIVERS and HUMAN PLAYERS", (T6_1,), (DRIVER, HUMAN_PLAYER), ET)
DRIVE_TEAM = group("thing.drive-team", "DRIVE TEAM member", (S6_2, T6_1), (COACH, TECHNICIAN, DRIVER, HUMAN_PLAYER), ET)
OTHER_MEMBER = thing("thing.other-team-member", "team member not on the DRIVE TEAM", (G103,), P, ET,
                     Blank.NOT_APPLICABLE)
# READING: "a team member" (G103) is every person of the team: a GROUPING of the DRIVE TEAM roles and one PERSON Thing
# for the team's other members, so a rule on team members binds the DRIVERS too; the "other" Thing is only the rest
# of that group (its meaning is the group's membership, not its label).
TEAM_MEMBER = group("thing.team-member", "team member", (G103,), (COACH, TECHNICIAN, DRIVER, HUMAN_PLAYER, OTHER_MEMBER), ET)
G_OPERATOR_CONSOLE = gloss("OPERATOR CONSOLE")
# READING (amended): roles: OPERATOR_CONSOLE.
OPERATOR_CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", (G_OPERATOR_CONSOLE,),
                         F.TEAM_EQUIPMENT, ET, term="OPERATOR CONSOLE", roles=(PartRole.OPERATOR_CONSOLE,))
_ROLE_MAX = (("COACH a guide or advisor 1", COACH, 1), ("TECHNICIAN a resource for ROBOT troubleshooting", TECHNICIAN, 1),
             ("DRIVER an operator and controller of the ROBOT 3", DRIVERS_AND_HPS, 3))
ROLE_LIMITS = []
for _n, (_q, _who, _most) in enumerate(_ROLE_MAX, 1):
    ROLE_LIMITS.append(limit(f"limit.table-6-1-{_n}", f"at most {_most} per DRIVE TEAM", (T6_1,), _who, Measure.COUNT,
                             most=Count(_most), per=(Per.EACH_TEAM,), when=(Stage.MATCH_START, Stage.WHOLE_MATCH)))
    S(f"st.table-6-1-{_n}", "Table 6-1", qt("Table 6-1", _q), "MUST", _who, "be at most", measure="COUNT",
      number=num(None, str(_most), "items"), when=["MATCH_START", "WHOLE_MATCH"], consequence=("NONE", ""),
      rows=[_who, DRIVER, HUMAN_PLAYER, ROLE_LIMITS[-1]] if _n == 3 else [ROLE_LIMITS[-1]], object=[DRIVE_TEAM])
DRIVE_TEAM_SIZE = limit("limit.drive-team-size", "DRIVE TEAM up to 5 people", (S6_2,), DRIVE_TEAM, Measure.COUNT,
                        most=Count(5), per=(Per.EACH_TEAM,), when=(Stage.MATCH_START, Stage.WHOLE_MATCH))
# READING: Table 6-1's merged "3" spans DRIVER and HUMAN PLAYER: read as 3 for both roles together (5 people in all:
# 1 COACH, 1 TECHNICIAN, 3 DRIVERS and HUMAN PLAYERS), a GROUPING with one Limit.
S("st.6.2-1", "6.2", qt("6.2", "A DRIVE TEAM is a set of up to 5 people from the same FIRST Robotics Competition team",
                        "which ALLIANCES can use to assist ROBOTS with CRESCENDO,"), "MUST", DRIVE_TEAM, "be at most",
  measure="COUNT", number=num(None, "5", "items"), when=["MATCH_START", "WHOLE_MATCH"], rows=[DRIVE_TEAM, DRIVE_TEAM_SIZE])
S("st.6.2-2", "6.2", qt("6.2", "and no more than 1 member of the DRIVE TEAM may be a non-STUDENT."), "MUST", DRIVE_TEAM,
  "be a STUDENT", scope="OUT_EVENT")
S("st.6.2-3", "6.2", qt("6.2", "If an ALLIANCE does not have at least 2 HUMAN PLAYERS", "for that MATCH only."), "MAY",
  TECHNICIAN, "substitute", scope="OUT_EVENT")
S("st.glossary-operator-console-1", "Glossary OPERATOR CONSOLE", qt("Glossary OPERATOR CONSOLE",
    "OPERATOR CONSOLE the set of COMPONENTS and MECHANISMS used by the DRIVERS and/or HUMAN PLAYERS to relay commands to the ROBOT"),
  "IS", OPERATOR_CONSOLE, "is", rows=[OPERATOR_CONSOLE])
S("st.table-6-1-4", "Table 6-1", qt("Table 6-1", "any team member, must wear “COACH” button"), "MUST", COACH, "wear",
  scope="OUT_EVENT")

# --- the ROBOT's basic parts (glossary, Section 8)
G_BUMPER, G_FRAME, G_BUMPER_ZONE = gloss("BUMPER"), gloss("FRAME PERIMETER"), gloss("BUMPER ZONE")
# READING (amended): roles: BUMPERS (term: the glossary prints BUMPER) and PERIMETER (the FRAME PERIMETER).
BUMPERS = part("thing.bumpers", "BUMPERS", (S8, G_BUMPER), (ROBOT,), Count(1), term="BUMPER", roles=(PartRole.BUMPERS,))
MINOR_PROTRUSION = part("thing.minor-protrusion", "minor protrusion (bolt heads, fastener ends, weld beads, rivets)",
                        (R101,), (ROBOT,), term=Blank.NOT_STATED)
FRAME = part("thing.frame-perimeter", "FRAME PERIMETER", (G_FRAME, R101), (ROBOT,), Count(1), leaves_out=(MINOR_PROTRUSION,),
             term="FRAME PERIMETER", roles=(PartRole.PERIMETER,))
ROBOT_LESS_BUMPERS = part("thing.robot-less-bumpers", "ROBOT, BUMPERS excluded", (R101, S6_5_2), (ROBOT,), Count(1),
                          leaves_out=(BUMPERS,), term=Blank.NOT_STATED)
BUMPER_ZONE = zone("zone.bumper-zone", "BUMPER ZONE", (G_BUMPER_ZONE, R402), Belonging.EACH_ROBOT, top=inch(Fraction(15, 2)),
                   tape=Blank.NOT_APPLICABLE, term="BUMPER ZONE")
FRAME_PROJECTION = zone("zone.frame-perimeter-projection", "vertical projection of the FRAME PERIMETER", (R102, G417),
                        Belonging.EACH_ROBOT, tape=Blank.NOT_APPLICABLE, term=Blank.NOT_STATED)
S("st.glossary-bumper-1", "Glossary BUMPER", qt("Glossary BUMPER", "BUMPER a required assembly which attaches to the ROBOT frame."),
  "IS", BUMPERS, "is", rows=[BUMPERS])
S("st.glossary-frame-perimeter-1", "Glossary FRAME PERIMETER", qt("Glossary FRAME PERIMETER", "FRAME PERIMETER the part of a ROBOT"),
  "IS", FRAME, "is", rows=[FRAME])
S("st.glossary-bumper-zone-1", "Glossary BUMPER ZONE", qt("Glossary BUMPER ZONE", "BUMPER ZONE the volume contained between the floor and a virtual horizontal plane 7½ in."),
  "IS", BUMPER_ZONE, "is", measure="HEIGHT", number=num("15/2", "15/2", "in"), rows=[BUMPER_ZONE])
S("st.glossary-robot-1", "Glossary ROBOT", qt("Glossary ROBOT", "ROBOT an electromechanical assembly built by the FIRST Robotics Competition team"),
  "IS", ROBOT, "is", rows=[ROBOT])
S("st.8-1", "8", qt("8", "A ROBOT is an electromechanical assembly built by the FIRST Robotics Competition team",
                    "constructed as specified in Section 8.4 BUMPER Rules."), "IS", ROBOT, "is", rows=[ROBOT, BUMPERS])
# The holders the robot tables count on are written with the robot rules' Pass 5 block below (ROBOT STRUCTURE).

# ============================================================================ Pass 6: states and scoring
G_ONSTAGE, G_CONTROL = gloss("ONSTAGE"), gloss("CONTROL")
# CONTROL (glossary; G403): a NOTE fully supported by the robot, or (judged) stuck in, on, or under it, or herded.
STUCK = ach("ach.note-stuck-on-robot", "NOTE stuck in, on, or under the ROBOT", (G_CONTROL, G403), Actor.PIECE,
            obs(involves=(NOTE,), conditions=(touches(NOTE, (ROBOT,)),)))
HERDED = ach("ach.note-herded", "NOTE intentionally pushed by the ROBOT (herding)", (G_CONTROL, G403), Actor.PIECE,
             obs(involves=(NOTE,), conditions=(touches(NOTE, (ROBOT,)),)))
CONTROLLED = ach("ach.note-controlled", "NOTE in CONTROL of the ROBOT", (G_CONTROL, G403), Actor.PIECE,
                 obs(involves=(NOTE,), conditions=(AnyOf(cases=(touches(NOTE, (ROBOT,), support=Support.ALL),
                                                                instate(STUCK), instate(HERDED))),)))
VIA_CTRL = (CONTROLLED, opp(CONTROLLED))
# READING: CONTROL is defined for NOTES (glossary, G403); "a GAME PIECE CONTROLLED by either ROBOT" (G418, G422-G424)
# is read through that NOTE state. In a piece state the ROBOT named bare is the controlling robot itself.
S("st.glossary-control-1", "Glossary CONTROL", qt("Glossary CONTROL", "CONTROL an action by a ROBOT in which the NOTE is fully supported by or stuck in, on, or under the ROBOT or it intentionally pushes a NOTE to a desired location or in a preferred direction (i.e. herding)"),
  "IS", CONTROLLED, "is in CONTROL", holds="WHILE", conditions=[("SUPPORT", "fully supported by", "A"),
                                                            ("STATE", "stuck in, on, or under the ROBOT", "A"),
                                                            ("STATE", "intentionally pushes a NOTE", "B")],
  rows=[STUCK, HERDED, CONTROLLED])

# G424's protected situations, from the protected robot's own side (used by ONSTAGE item G and by G424).
ON_STAGE_OFF_CARPET = ach("ach.bumpers-in-stage-zone-off-carpet", "BUMPERS in its STAGE ZONE, not in contact with the carpet",
                          (G424,), Actor.ROBOT, obs(conditions=(inzone(BUMPERS, ZoneTest.PARTLY_IN, (own(STAGE_ZONE),)),
                                                                touches(ROBOT, (CARPET,), touching=False))))
IN_OWN_STAGE_ZONE = ach("ach.bumpers-in-own-stage-zone", "BUMPERS in its own STAGE ZONE", (G424,), Actor.ROBOT,
                        obs(conditions=(inzone(BUMPERS, ZoneTest.PARTLY_IN, (own(STAGE_ZONE),)),)))
IN_OPP_STAGE_ZONE = ach("ach.bumpers-in-opponent-stage-zone", "BUMPERS in the opponent's STAGE ZONE", (G424,), Actor.ROBOT,
                        obs(conditions=(inzone(BUMPERS, ZoneTest.PARTLY_IN, (opp(STAGE_ZONE),)),)))
CONTACTED_A = ach("ach.contacted-in-violation-of-g424-a", "contacted by an opponent in violation of G424-A", (S6_5_2, G424),
                  Actor.ROBOT, obs(ever_in=MATCH, conditions=(instate(ON_STAGE_OFF_CARPET),
                                                              touches(ROBOT, (opp(ROBOT),), via=VIA_CTRL))))
CONTACTED_B = ach("ach.contacted-in-violation-of-g424-b", "contacted by an opponent in violation of G424-B", (S6_5_2, G424),
                  Actor.ROBOT, obs(ever_in=(LAST20,), conditions=(
                      touches(ROBOT, (opp(ROBOT),), via=VIA_CTRL),
                      AnyOf(cases=(instate(IN_OWN_STAGE_ZONE), touches(ROBOT, (opp(IN_OPP_STAGE_ZONE),), via=VIA_CTRL))))))
# READING: 6.5.2-G "a partner ROBOT contacted by an opponent in violation of G424": G424 has two cases with different
# times, so one state per case (ever_in its own periods), both on ONSTAGE's list; checked at 158 s, after the window.

# 6.5.2: LEAVE, ONSTAGE, PARK, HARMONY; 6.5.4 SPOTLIGHT; 6.5.1 TRAP.
LEAVE = ach("ach.leave", "LEAVE", (S6_5_2,), Actor.ROBOT,
            obs(conditions=(inzone(BUMPERS, ZoneTest.NOT_IN, (own(START_ZONE),)),)), term="LEAVE")
ON_CHAIN_OTHER = {}
for _k, _ in POS:
    _others = tuple(own(x) for j, x in CHAIN.items() if j != _k) + tuple(own(x) for j, x in FACE.items() if j != _k)
    ON_CHAIN_OTHER[_k] = ach(f"ach.on-chain-{_k}-touching-other-position",
                             f"held up by the {_k} chain, touching another chain or core face", (S6_5_2,), Actor.ROBOT,
                             obs(conditions=(touches(ROBOT, (own(CHAIN[_k]),), via=(own(ROBOT),), support=Support.SOME),
                                             touches(ROBOT, _others))))
TOUCHING_CHAIN = ach("ach.touching-a-stage-chain", "touching a STAGE chain", (S6_5_2,), Actor.ROBOT,
                     obs(conditions=(touches(ROBOT, (own(CHAINS),)),)))
# READING (amended): term: the glossary's ONSTAGE (the scoring answers name the state).
ONSTAGE = ach("ach.onstage", "ONSTAGE", (S6_5_2, G_ONSTAGE), Actor.ROBOT, term="ONSTAGE", test=obs(conditions=(
    touches(ROBOT, (), excludes=(own(LEGS), *GAME_PIECES, *(own(x) for x in FACE.values()), own(CORE_UNDER),
                                 *(own(x) for x in CHAIN.values()), ThisState(side=Side.ANY), own(CONTACTED_A),
                                 own(CONTACTED_B), opp(ROBOT)), touching=False),
    touches(ROBOT_LESS_BUMPERS, (own(LEGS),), touching=False),
    measured(TOUCHING_CHAIN, Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,)),
    *(instate(w, False) for w in ON_CHAIN_OTHER.values()))))
# READING: ONSTAGE item C ("the nearest flap with regards to the chain used"): per chain position, the state "held up
# by chain k (directly or through partner ROBOTS) and touching another position's chain or core face" holds False.
# Item E "a single STAGE chain": at most 1 chain touched (COUNT of the contact state per ROBOT).
PARK = ach("ach.park", "PARK", (S6_5_2, S6_5), Actor.ROBOT, obs(conditions=(
    inzone(BUMPERS, ZoneTest.PARTLY_IN, (own(STAGE_ZONE),)), instate(ONSTAGE, False))), term="PARK")
HN_ON_MIC = ach("ach.high-note-on-microphone", "HIGH NOTE scored on a MICROPHONE (encircling it)", (S6_5_4, G408),
                Actor.PIECE, obs(involves=(HIGH_NOTE,), conditions=(touches(HIGH_NOTE, (anyc(MICS),)),)))
MIC_LIT = {k: ach(f"ach.microphone-{k}-spotlit", f"HIGH NOTE scored on the {k} MICROPHONE", (S6_5_4,), Actor.ELEMENT,
                  obs(involves=(MIC[k], anyc(HN_ON_MIC)))) for k, _ in POS}
CHAIN_LIT = {k: ach(f"ach.chain-{k}-below-spotlit-microphone", f"{k} chain below a SPOTLIT MICROPHONE", (S6_5_4,),
                    Actor.ELEMENT, obs(involves=(CHAIN[k],), conditions=(instate(own(MIC_LIT[k])),))) for k, _ in POS}
# READING (amended, C1): term "ONSTAGE (SPOTLIT)", its Table 6-2 row's own cell (l.1269, p. 49): the manual defines no
# term for the state (the glossary has ONSTAGE and SPOTLIGHT, l.4868, p. 152, but no SPOTLIT entry, and no section
# defines it), and it is the only achievement that row's award (award.onstage-spotlit) pays, so it takes the row label
# as printed, like the award (the owner's ruling of 2026-12-02; ONSTAGE (not SPOTLIT) below is read the same way).
SPOTLIT = ach("ach.onstage-spotlit", "ONSTAGE (SPOTLIT)", (S6_5_4,), Actor.ROBOT, obs(conditions=(
    instate(ONSTAGE), touches(ROBOT, tuple(own(c) for c in CHAIN_LIT.values()), via=(own(ROBOT),), support=Support.SOME))),
              term="ONSTAGE (SPOTLIT)")
UNLIT = ach("ach.onstage-not-spotlit", "ONSTAGE (not SPOTLIT)", (S6_5_2, T6_2), Actor.ROBOT,
            obs(conditions=(instate(ONSTAGE), instate(SPOTLIT, False))), term="ONSTAGE (not SPOTLIT)")
ON_A_CHAIN = ach("ach.onstage-on-a-chain", "ONSTAGE via direct or transitive support from a chain", (S6_5_2,), Actor.ROBOT,
                 obs(conditions=(instate(ONSTAGE), touches(ROBOT, (own(CHAINS),), via=(own(ROBOT),), support=Support.SOME))))
HARMONY = ach("ach.harmony", "HARMONY", (S6_5_2,), Actor.ALLIANCE, obs(conditions=(
    measured(ON_A_CHAIN, Measure.COUNT, least=Count(2), per=(Per.EACH_ALLIANCE, CHAINS)),)), term="HARMONY")
TRAP_HOLDING = ach("ach.trap-holding-note", "TRAP holding a scored NOTE", (S6_5_1, T6_2), Actor.ELEMENT,
                   obs(involves=(TRAP, NOTE)))
NOTE_IN_TRAP = ach("ach.note-in-trap", "NOTE in TRAP", (S6_5_1, T6_2), Actor.ALLIANCE, obs(conditions=(
    measured(TRAP_HOLDING, Measure.COUNT, least=Count(1), per=(Per.EACH_ALLIANCE, TRAP)),)),
                   term="NOTE in TRAP (max. 1/TRAP)")

# 6.5.3 AMPLIFICATION, 6.5.1 NOTE scoring, 6.5.5 Coopertition.
# READING (amended): term: the glossary's AMPLIFIED (the scoring answers name the state).
AMPLIFIED = ach("ach.amplified", "AMPLIFIED", (S6_5_3, gloss("AMPLIFIED")), Actor.ALLIANCE, obs(judge=Judge.FIELD_SYSTEM),
                term="AMPLIFIED")
AMP_NOTE = ach("ach.amp-note", "AMP NOTE", (S6_5_1, T6_2), Actor.ALLIANCE,
               obs(Nature.EVENT, Judge.FIELD_SYSTEM, involves=(NOTE, own(AMP))), term="AMP NOTE")
SPK_PLAIN = ach("ach.speaker-note", "SPEAKER NOTE (not AMPLIFIED)", (S6_5_1, T6_2), Actor.ALLIANCE,
                obs(Nature.EVENT, Judge.FIELD_SYSTEM, involves=(NOTE, own(SPEAKER)), conditions=(instate(AMPLIFIED, False),)),
                term="SPEAKER NOTE (not AMPLIFIED)")
SPK_AMP = ach("ach.speaker-note-amplified", "SPEAKER NOTE (AMPLIFIED)", (S6_5_1, S6_5_3, T6_2), Actor.ALLIANCE,
              obs(Nature.EVENT, Judge.FIELD_SYSTEM, involves=(NOTE, own(SPEAKER)), conditions=(instate(AMPLIFIED),)),
              term="SPEAKER NOTE (AMPLIFIED)")
AMP_TIME = dim("dim.amplified-time", "AMPLIFIED for 10 seconds", (S6_5_3,), AMPLIFIED, Measure.DURATION,
               band(Duration(10), most=Duration(10)))
AMP_SIZES = (AMP_TIME,
             dim("dim.amplified-notes", "or until 4 NOTES are scored in that SPEAKER", (S6_5_3,), SPK_AMP,
                 Measure.OCCURRENCES, band(Count(4), most=Count(4), exactness=Exactness.EXACT), own(AMPLIFIED)),
             dim("dim.amplified-extension", "3-second extension on the end of the nominal AMPLIFICATION time", (S6_5_3,),
                 AMPLIFIED, Measure.GRACE, band(Duration(3), most=Duration(3), exactness=Exactness.EXACT), AMP_TIME))
AMPLIFY = ach("ach.amplify", "AMP button pressed (AMPLIFY)", (S6_5_3,), Actor.ALLIANCE,
              obs(Nature.EVENT, Judge.FIELD_SYSTEM, involves=(own(AMP_BUTTON),)), term=Blank.NOT_STATED)
COOP_PRESS = ach("ach.coopertition-press", "NOTE used for Coopertition (Coopertition button pressed)", (S6_5_5,),
                 Actor.ALLIANCE, obs(Nature.EVENT, Judge.FIELD_SYSTEM, involves=(own(COOP_BUTTON),), when=(COOP_WINDOW,)),
                 term=Blank.NOT_STATED)
BANKED = ach("ach.amp-note-banked", "AMP NOTE toward AMPLIFICATION or Coopertition", (S6_5_3,), Actor.ALLIANCE,
             obs(Nature.EVENT, Judge.FIELD_SYSTEM, involves=(NOTE, own(AMP)), conditions=(instate(AMPLIFIED, False),)),
             term=Blank.NOT_STATED)
BANK = Store(id="store.amp-bank", label="NOTES banked toward AMPLIFICATION or Coopertition", sources=(S6_5_3, S6_5_5),
             holder=Actor.ALLIANCE, fills=(BANKED,), most=Count(2),
             used_by=(Use(achievement=AMPLIFY, count=Count(2)), Use(achievement=COOP_PRESS, count=Count(1))))
# READING: Table 6-2 prints AMPLIFIED values for TELEOP only, and its AUTO SPEAKER value (5) for a NOTE "not AMPLIFIED".

QUAL = (MatchLevel.QUALIFICATION,)
BOTH = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
STAGE_CHECK = CheckedAt(at=Instant(158), reached_by=Blank.NOT_APPLICABLE)
# READING: 6.5-C: STAGE points at 5 s after TELEOP's 0:00 (153 + 5 = 158) or when all ROBOTS rest, whichever first:
# CheckedAt holds the latest moment. Speaker NOTES are counted to 18 s for AUTO (6.5-A, the 3-second delay) and to
# 158 s for TELEOP (6.5-B); AMP NOTES "throughout the MATCH" (to the end of their period).


def award(i, label, a, value, during, assessed, levels=BOTH, srcs=(T6_2,), **kw):
    return Award(id=i, label=label, sources=tuple(srcs), achievement=a, value=value, during=tuple(during),
                 assessed=assessed, levels=levels, **kw)


# READING (amended): credit_event. AMP and SPEAKER NOTES "once it passes through the FIELD-facing opening ... and
# through the sensor array" (6.5.1): SENSED. A NOTE "is scored in the TRAP if it enters the TRAP from above": ENTERED.
# LEAVE "at any point during AUTO" (6.5.2): REACHED. STAGE points are assessed after 0:00 (6.5 C): CHECKED.
A_LEAVE = award("award.leave", "LEAVE", LEAVE, Points(2), (AUTO,),
                CheckedAt(at=Instant(15), reached_by=Blank.NOT_APPLICABLE, any_moment=True), srcs=(T6_2, S6_5_2),
                term="LEAVE", credit_event=CreditEvent.REACHED)
A_AMP_AUTO = award("award.amp-note-auto", "AMP NOTE (AUTO)", AMP_NOTE, Points(2), (AUTO,), CountedUntil(until=Instant(15)),
                   srcs=(T6_2, S6_5), term="AMP NOTE", credit_event=CreditEvent.SENSED)
A_AMP_TELE = award("award.amp-note-teleop", "AMP NOTE (TELEOP)", AMP_NOTE, Points(1), (TELEOP,), CountedUntil(until=Instant(153)),
                   srcs=(T6_2, S6_5), term="AMP NOTE", credit_event=CreditEvent.SENSED)
A_SPK_AUTO = award("award.speaker-note-auto", "SPEAKER NOTE (not AMPLIFIED, AUTO)", SPK_PLAIN, Points(5), (AUTO,),
                   CountedUntil(until=Instant(18)), srcs=(T6_2, S6_5),
                   term="SPEAKER NOTE (not AMPLIFIED)", credit_event=CreditEvent.SENSED)
A_SPK_TELE = award("award.speaker-note-teleop", "SPEAKER NOTE (not AMPLIFIED, TELEOP)", SPK_PLAIN, Points(2), (TELEOP,),
                   CountedUntil(until=Instant(158)), srcs=(T6_2, S6_5),
                   term="SPEAKER NOTE (not AMPLIFIED)", credit_event=CreditEvent.SENSED)
A_SPK_AMP = award("award.speaker-note-amplified", "SPEAKER NOTE (AMPLIFIED)", SPK_AMP, Points(5), (TELEOP,),
                  CountedUntil(until=Instant(158)), srcs=(T6_2, S6_5),
                  term="SPEAKER NOTE (AMPLIFIED)", credit_event=CreditEvent.SENSED)
A_PARK = award("award.park", "PARK", PARK, Points(1), (TELEOP,), STAGE_CHECK, srcs=(T6_2, S6_5),
               term="PARK", credit_event=CreditEvent.CHECKED)
A_ONSTAGE = award("award.onstage", "ONSTAGE (not SPOTLIT)", UNLIT, Points(3), (TELEOP,), STAGE_CHECK, srcs=(T6_2, S6_5),
                  term="ONSTAGE (not SPOTLIT)", credit_event=CreditEvent.CHECKED)
A_SPOTLIT = award("award.onstage-spotlit", "ONSTAGE (SPOTLIT)", SPOTLIT, Points(4), (TELEOP,), STAGE_CHECK, srcs=(T6_2, S6_5),
                  term="ONSTAGE (SPOTLIT)", credit_event=CreditEvent.CHECKED)
A_HARMONY = award("award.harmony", "HARMONY", HARMONY, Points(2), (TELEOP,), STAGE_CHECK, srcs=(T6_2, S6_5_2, S6_5),
                  each_beyond=Count(1), term="HARMONY", credit_event=CreditEvent.CHECKED)
A_TRAP = award("award.note-in-trap", "NOTE in TRAP (max. 1/TRAP)", NOTE_IN_TRAP, Points(5), (TELEOP,), STAGE_CHECK,
               srcs=(T6_2, S6_5), term="NOTE in TRAP (max. 1/TRAP)", credit_event=CreditEvent.ENTERED)
# READING (amended): Table 6-2 "NOTE in TRAP (max. 1/TRAP)": a ceiling of 1 in each copy of the TRAP (3 per ALLIANCE,
# 5.5 "Each of the 3 wider walls have an opening ... which leads to a TRAP"), for each alliance; a log names the TRAP.
TRAP_CAP = Cap(id="cap.note-in-trap-each-trap", label="NOTE in TRAP: max. 1 per TRAP", sources=(T6_2,), over=(A_TRAP,),
               per=CapScope.EACH_ALLIANCE, most=Count(1), each_copy_of=TRAP)
# READING (amended, B1): each kind of event by its level (EventKind.level), from Table 6-2's MELODY row: "18 (15 if
# Coopertition Bonus) AMP & SPEAKER NOTES* for Regional & District level events or ... 21 ... for District
# Championship events, or ... 25 ... for the FIRST Championship" (l.1273, p. 49): REGIONAL_OR_DISTRICT_EVENT,
# DISTRICT_CHAMPIONSHIP, FIRST_CHAMPIONSHIP. (They have no term: the names are mixed case, l.4238, l.4376.)
EV_RD = EventKind(id="event.regional-district", label="Regional & District level events", sources=(T6_2,),
                  level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
EV_DCMP = EventKind(id="event.district-championship", label="District Championship events", sources=(T6_2, S6_5_6),
                    level=EventLevel.DISTRICT_CHAMPIONSHIP)
EV_CMP = EventKind(id="event.first-championship", label="FIRST Championship", sources=(T6_2, S6_5_6),
                   level=EventLevel.FIRST_CHAMPIONSHIP)
COOP = ach("ach.coopertition-bonus", "Coopertition Bonus", (S6_5_5, T6_2), Actor.ALLIANCE,
           CountAtLeast(counts=(COOP_PRESS,), at_least=Count(1), whose=Whose.EACH_ALLIANCE), term="Coopertition Bonus")
A_COOP = award("award.coopertition-bonus", "Coopertition Bonus", COOP, OtherCredit(1), (), STAGE_CHECK, QUAL,
               srcs=(T6_2, S6_5_5), term="Coopertition Bonus", credit_event=Blank.NOT_APPLICABLE)
MELODY = ach("ach.melody", "MELODY", (T6_2, S6_5_5), Actor.ALLIANCE, CountAtLeast(
    counts=(A_AMP_AUTO, A_AMP_TELE, A_SPK_AUTO, A_SPK_TELE, A_SPK_AMP), at_least=Count(18), whose=Whose.OWN, instead=(
        OtherThreshold(at_least=Count(15), if_reached=(COOP,), events=(EV_RD,)),
        OtherThreshold(at_least=Count(21), if_reached=(), events=(EV_DCMP,)),
        OtherThreshold(at_least=Count(18), if_reached=(COOP,), events=(EV_DCMP,)),
        OtherThreshold(at_least=Count(25), if_reached=(), events=(EV_CMP,)),
        OtherThreshold(at_least=Count(21), if_reached=(COOP,), events=(EV_CMP,)))), term="MELODY")
A_MELODY = award("award.melody", "MELODY", MELODY, RankingPoints(1), (), STAGE_CHECK, QUAL,
                 term="MELODY", credit_event=Blank.NOT_APPLICABLE)
STAGE10 = ach("ach.ensemble-stage-points", "at least 10 STAGE points", (T6_2, S6_5_6), Actor.ALLIANCE, PointsAtLeast(
    sums=(A_PARK, A_ONSTAGE, A_SPOTLIT, A_HARMONY, A_TRAP), at_least=Points(10), instead=(
        OtherThreshold(at_least=Blank.NOT_STATED, if_reached=(), events=(EV_DCMP, EV_CMP)),)), term=Blank.NOT_STATED)
TWO_ON = ach("ach.ensemble-onstage-robots", "at least 2 ONSTAGE ROBOTS", (T6_2, S6_5_6), Actor.ALLIANCE, CountAtLeast(
    counts=(A_ONSTAGE, A_SPOTLIT), at_least=Count(2), whose=Whose.OWN, instead=(
        OtherThreshold(at_least=Blank.NOT_STATED, if_reached=(), events=(EV_DCMP, EV_CMP)),)), term=Blank.NOT_STATED)
ENSEMBLE = ach("ach.ensemble", "ENSEMBLE", (T6_2, gloss("ENSEMBLE")), Actor.ALLIANCE,
               CountAtLeast(counts=(STAGE10, TWO_ON), at_least=Count(2), whose=Whose.OWN), term="ENSEMBLE")
A_ENSEMBLE = award("award.ensemble", "ENSEMBLE", ENSEMBLE, RankingPoints(1), (), STAGE_CHECK, QUAL,
                   term="ENSEMBLE", credit_event=Blank.NOT_APPLICABLE)
WIN = ach("ach.win", "Win", (T6_2,), Actor.ALLIANCE, Result.WIN, term="Win")
TIE = ach("ach.tie", "Tie", (T6_2,), Actor.ALLIANCE, Result.TIE, term="Tie")
A_WIN = award("award.win", "Win", WIN, RankingPoints(2), (), STAGE_CHECK, QUAL,
              term="Win", credit_event=Blank.NOT_APPLICABLE)
A_TIE = award("award.tie", "Tie", TIE, RankingPoints(1), (), STAGE_CHECK, QUAL,
              term="Tie", credit_event=Blank.NOT_APPLICABLE)
# READING (amended, B2): the 15 (if Coopertition Bonus) alternative is stated for "Regional & District level events"
# only (Table 6-2 MELODY row, l.1273, p. 49: "18 (15 if Coopertition Bonus) AMP & SPEAKER NOTES* for Regional & District
# level events"): its events are (EV_RD,), so no kind of event has two Coopertition values.
# READING: MELODY at Regional & District level events is the general value (at_least 18); the District Championship
# and FIRST Championship numbers are printed, so the footnote's "may increase" leaves them as printed. ENSEMBLE prints
# no number for those events: NOT_STATED there (patterns may increase). Ranking Points and the Coopertition Bonus are
# QUALIFICATION only (6.5: RP rank teams in the Qualification Tournament; 6.5.5: the button is unused in Playoffs).

# The ONSTAGE dispute (6.5.2 item G against the glossary's item J), no revision marks: UNRESOLVED, the other typed.
AWARDED_G424 = ach("ach.awarded-ensemble-because-of-g424", "awarded the ENSEMBLE RP because of a G424 infraction",
                   (G_ONSTAGE, G424), Actor.ALLIANCE, obs(decided_at=Instant(158)))
ROBOT_AWARDED_G424 = ach("ach.robot-awarded-ensemble-because-of-g424",
                         "ROBOT whose ALLIANCE is awarded the ENSEMBLE RP because of a G424 infraction",
                         (G_ONSTAGE, G424), Actor.ROBOT, obs(conditions=(instate(AWARDED_G424),)))
_oc = ONSTAGE.test.conditions
ONSTAGE_DISPUTE = Dispute(
    id="dispute.onstage-item-g", label="ONSTAGE: partner contacted in violation of G424, or ROBOT awarded ENSEMBLE",
    sources=(S6_5_2, G_ONSTAGE), about=ONSTAGE, field_name="test", followed=S6_5_2, overruled=G_ONSTAGE,
    overruled_says="J. another ROBOT awarded the ENSEMBLE RP because of a G424 infraction",
    treatment=Treatment.UNRESOLVED,
    overruled_value=replace(ONSTAGE.test, conditions=(replace(_oc[0], excludes=tuple(
        x for x in _oc[0].excludes if not (isinstance(x, Copy) and x.of in (CONTACTED_A, CONTACTED_B)))
        + (own(ROBOT_AWARDED_G424),)),) + _oc[1:]))
# READING: the glossary's ONSTAGE list (items D-J) and 6.5.2's (A-H) agree except 6.5.2-G against glossary-J; the
# manual prints no revision marks to order the two passages, so the Dispute is UNRESOLVED with the glossary's reading
# typed: a declared ALLIANCE state (decided at the STAGE check) and a robot state that holds while its alliance holds it.

# Statements of the scoring sections and Table 6-2.
S("st.6.5-1", "6.5", qt("6.5", "assessment of NOTES scored in SPEAKERS continues for up to 3 seconds after the ARENA timer displays 0:00 following AUTO."),
  "IS", A_SPK_AUTO, "assessed until", measure="DURATION", number=num("3", "3", "s"), rows=[A_SPK_AUTO])
S("st.6.5-2", "6.5", qt("6.5", "assessment of NOTES scored in SPEAKERS continues for up to 5 seconds after the ARENA timer displays 0:00 following TELEOP."),
  "IS", A_SPK_TELE, "assessed until", measure="DURATION", number=num("5", "5", "s"), rows=[A_SPK_TELE, A_SPK_AMP])
S("st.6.5-3", "6.5", qt("6.5", "assessment of STAGE points is made 5 seconds after the ARENA timer displays 0:00 following TELEOP",
                        "whichever happens first."), "IS", A_PARK, "assessed at", measure="DURATION", number=num("5", "5", "s"),
  rows=[A_PARK, A_ONSTAGE, A_SPOTLIT, A_HARMONY, A_TRAP], object=[PARK])
S("st.6.5-4", "6.5", qt("6.5", "All scores are assessed and updated throughout the MATCH, except as follows:"), "IS",
  A_AMP_AUTO, "assessed", rows=[A_AMP_AUTO, A_AMP_TELE])
S("st.6.5.1-1", "6.5.1", qt("6.5.1", "A NOTE is scored in a SPEAKER once it passes through the FIELD-facing opening of the SPEAKER and through the sensor array."),
  "IS", SPK_PLAIN, "is scored", rows=[SPK_PLAIN, SPK_AMP])
S("st.6.5.1-2", "6.5.1", qt("6.5.1", "A NOTE is scored in the AMP once it passes through the FIELD-facing opening of the AMP and through the sensor array."),
  "IS", AMP_NOTE, "is scored", rows=[AMP_NOTE])
S("st.6.5.1-3", "6.5.1", qt("6.5.1", "A NOTE is scored in the TRAP if it enters the TRAP from above (i.e. through the cutout above the AprilTag)."),
  "IS", TRAP_HOLDING, "is scored", rows=[TRAP_HOLDING, NOTE_IN_TRAP])
S("st.6.5.2-1", "6.5.2", qt("6.5.2", "To qualify for LEAVE points, a ROBOT’S BUMPERS must completely clear its ROBOT STARTING ZONE at any point during AUTO."),
  "IS", LEAVE, "qualifies", holds="WHILE", conditions=[("PLACE", "BUMPERS must completely clear its ROBOT STARTING ZONE")],
  rows=[LEAVE, A_LEAVE])
S("st.6.5.2-2", "6.5.2", qt("6.5.2", "To qualify for PARK points, a ROBOT’S BUMPERS must be partially or completely contained in the STAGE ZONE at the end of the MATCH",
                            "and does not meet the criteria for ONSTAGE."), "IS", PARK, "qualifies", holds="WHILE",
  conditions=[("PLACE", "BUMPERS must be partially or completely contained in the STAGE ZONE"),
              ("STATE", "does not meet the criteria for ONSTAGE")], rows=[PARK])
_items = (("A", "their truss legs (pink shaded elements in Figure 6-3) via ROBOT BUMPERS,", [ROBOT_LESS_BUMPERS, LEGS]),
          ("B", "GAME PIECES,", []), ("C", "chain-facing vertical surfaces of their core or the nearest flap (with regards to the chain used by the ONSTAGE ROBOT, green shaded elements in Figure 6-3),",
                                     list(ON_CHAIN_OTHER.values()) + list(FACE.values())),
          ("D", "carpet-facing surfaces of their core (blue shaded elements in Figure 6-3), and", [CORE_UNDER]),
          ("E", "a single STAGE chain (on their STAGE) (highlighted in orange in in Figure 6-3),", [TOUCHING_CHAIN]),
          ("F", "another ROBOT qualified for ONSTAGE points,", []),
          ("G", "a partner ROBOT contacted by an opponent in violation of G424, and", []),
          ("H", "an opponent ROBOT.", []))
S("st.6.5.2-3", "6.5.2", qt("6.5.2", "To qualify for ONSTAGE points, a ROBOT may only be contacting:"), "IS", ONSTAGE,
  "may only be contacting", holds="WHILE", conditions=[("CONTACT", "may only be contacting")], rows=[ONSTAGE],
  object=[UNLIT, ONSTAGE_DISPUTE])
for _it, _w, _extra in _items:
    S(f"st.6.5.2-{_it.lower()}-1", "6.5.2", qt("6.5.2", _w), "IS", ONSTAGE, "may only be contacting", item=_it,
      holds="WHILE", conditions=[("CONTACT", _w.rstrip(",. and"))], rows=[ONSTAGE, *_extra],
      object=[CONTACTED_A, CONTACTED_B] if _it == "G" else [])
S("st.6.5.2-g-2", "6.5.2", qt("6.5.2", "a partner ROBOT contacted by an opponent in violation of G424"), "IS", CONTACTED_A,
  "contacted", item="G", holds="EVER_IN", conditions=[("CONTACT", "contacted by an opponent"),
                                                      ("TIME", "in violation of G424")], rows=[CONTACTED_A, CONTACTED_B])
S("st.6.5.2-4", "6.5.2", qt("6.5.2", "An ALLIANCE achieves HARMONY if more than 1 ROBOT is ONSTAGE via direct or transitive support from a single chain."),
  "IS", HARMONY, "achieves", holds="WHILE", conditions=[("AMOUNT", "more than 1 ROBOT is ONSTAGE"),
                                                       ("SUPPORT", "via direct or transitive support from a single chain")],
  groups="WHOLE", rows=[HARMONY, ON_A_CHAIN])
S("st.6.5.2-5", "6.5.2", qt("6.5.2", "HARMONY points, as specified in Table 6-2 are awarded per additional ROBOT."), "EARNS",
  A_HARMONY, "awarded per additional ROBOT", conditions=[("AMOUNT", "per additional ROBOT")], rows=[A_HARMONY])
S("st.6.5.3-1", "6.5.3", qt("6.5.3", "AMPLIFICATION increases the number of MATCH points awarded for NOTES scored in a SPEAKER per Table 6-2."),
  "IS", AMPLIFIED, "increases", rows=[AMPLIFIED, SPK_AMP])
S("st.6.5.3-2", "6.5.3", qt("6.5.3", "To AMPLIFY, an ALLIANCE must have at least 2 NOTES through their AMP.",
                            "which AMPLIFIES their SPEAKER for 10 seconds or until 4 NOTES are scored in that SPEAKER, whichever comes first."),
  "IS", AMPLIFIED, "lasts", measure="DURATION", number=num(None, "10", "s"),
  rows=[AMPLIFY, BANK, *AMP_SIZES[:2]], object=[AMP_BUTTON])
S("st.6.5.3-3", "6.5.3", qt("6.5.3", "there is a 3-second extension on the end of the nominal AMPLIFICATION time",
                            "but haven’t yet been processed."), "IS", AMPLIFIED, "extends", measure="GRACE",
  number=num(None, "3", "s"), rows=[AMP_SIZES[2]])
S("st.6.5.3-4", "6.5.3", qt("6.5.3", "An ALLIANCE must collect another 2 NOTES through their AMP after AMPLIFICATION ends",
                            "toward AMPLIFICATION or Cooperition)."), "IS", BANK, "banks", measure="COUNT",
  number=num(None, "2", "items"), conditions=[("STATE", "during AMPLIFICATION")], rows=[BANK, BANKED])
S("st.6.5.4-1", "6.5.4", qt("6.5.4", "ALLIANCES may SPOTLIGHT ROBOTS by scoring a HIGH NOTE on a MICROPHONE.",
                            "the MICROPHONE if the NOTE surrounds, i.e. encircles, the MICROPHONE."), "IS", MICS, "is scored on",
  rows=[HN_ON_MIC, *MIC_LIT.values()])
S("st.6.5.4-2", "6.5.4", qt("6.5.4", "Once a HIGH NOTE is scored on a MICROPHONE, ONSTAGE ROBOTS paired with",
                            "are awarded a greater number of points per Table 6-2."), "IS", SPOTLIT, "is awarded",
  holds="WHILE", conditions=[("STATE", "ONSTAGE ROBOTS"), ("SUPPORT", "paired with (i.e. below) the MICROPHONE")],
  rows=[SPOTLIT, *CHAIN_LIT.values()])
S("st.6.5.5-1", "6.5.5", qt("6.5.5", "If both ALLIANCES use a NOTE scored in their AMP to engage in Coopertition",
                            "all teams earn a Coopertition Bonus,"), "IS", COOP, "earn", measure="COUNT",
  number=num("1", None, "items"), conditions=[("TIME", "within the first 45 seconds of TELEOP")],
  rows=[COOP, COOP_PRESS, COOP_WINDOW, COOP_BUTTON])
S("st.6.5.5-2", "6.5.5", qt("6.5.5", "and the threshold for the MELODY decreases as described in Table 6-2."), "IS", MELODY,
  "decreases", rows=[MELODY])
S("st.6.5.5-3", "6.5.5", qt("6.5.5", "A NOTE used for Coopertition is no longer eligible for contribution to AMPLIFICATION."),
  "IS", BANK, "uses", measure="COUNT", number=num("1", "1", "items"), rows=[BANK])
S("st.6.5.5-4", "6.5.5", qt("6.5.5", "In Playoff MATCHES, the Coopertition button is unused."), "IS", A_COOP, "unused",
  conditions=[("MATCH_LEVEL", "In Playoff MATCHES")], rows=[A_COOP])
S("st.6.5.6-1", "6.5.6", qt("6.5.6", "*For District Championship and/or FIRST Championship events, the MELODY and ENSEMBLE requirements may increase."),
  "IS", ENSEMBLE, "may increase", conditions=[("EVENT_KIND", "District Championship and/or FIRST Championship events")],
  rows=[STAGE10, TWO_ON, EV_DCMP, EV_CMP], object=[MELODY])
_T62 = (("LEAVE 2", A_LEAVE, "2", []), ("AMP NOTE 2", A_AMP_AUTO, "2", [AMP_NOTE]), ("AMP NOTE 2 1", A_AMP_TELE, "1", []),
        ("SPEAKER NOTE (not AMPLIFIED) 5", A_SPK_AUTO, "5", [SPK_PLAIN]),
        ("SPEAKER NOTE (not AMPLIFIED) 5 2", A_SPK_TELE, "2", []),
        ("SPEAKER NOTE (AMPLIFIED) 5", A_SPK_AMP, "5", [SPK_AMP]), ("PARK 1", A_PARK, "1", []),
        ("ONSTAGE (not SPOTLIT) 3", A_ONSTAGE, "3", [UNLIT]), ("ONSTAGE (SPOTLIT) 4", A_SPOTLIT, "4", []),
        ("HARMONY 2", A_HARMONY, "2", []), ("NOTE in TRAP (max. 1/TRAP) 5", A_TRAP, "5", [NOTE_IN_TRAP, TRAP_HOLDING]))
for _n, (_q, _a, _v, _x) in enumerate(_T62, 1):
    S(f"st.table-6-2-{_n}", "Table 6-2", qt("Table 6-2", _q), "EARNS", _a, "earns", number=num(_v, _v, "match points"),
      when=[p.id for p in _a.during], rows=[_a, *_x])
S("st.table-6-2-12", "Table 6-2", qt("Table 6-2", "Coopertition Bonus 1"), "EARNS", A_COOP, "earns",
  number=num("1", "1", "credits"), rows=[A_COOP, COOP])
S("st.table-6-2-13", "Table 6-2", qt("Table 6-2", "MELODY at least • 18 (15 if Coopertition Bonus) AMP & SPEAKER NOTES* for Regional & District level events",
                                     "AMP & SPEAKER NOTES for the FIRST Championship 1"), "EARNS", A_MELODY, "earns",
  number=num("1", "1", "ranking points"), conditions=[("AMOUNT", "at least 18 (15 if Coopertition Bonus) AMP & SPEAKER NOTES"),
                                                      ("EVENT_KIND", "Regional & District level events")],
  rows=[A_MELODY, MELODY, EV_RD, EV_DCMP, EV_CMP])
S("st.table-6-2-14", "Table 6-2", qt("Table 6-2", "ENSEMBLE At least 10 STAGE points and at least 2 ONSTAGE ROBOTS* 1"), "EARNS",
  A_ENSEMBLE, "earns", number=num("1", "1", "ranking points"),
  conditions=[("AMOUNT", "At least 10 STAGE points"), ("AMOUNT", "at least 2 ONSTAGE ROBOTS")],
  rows=[A_ENSEMBLE, ENSEMBLE, STAGE10, TWO_ON])
S("st.table-6-2-15", "Table 6-2", qt("Table 6-2", "Tie completing a MATCH with the same number of MATCH points as your opponent 1"),
  "EARNS", A_TIE, "earns", number=num("1", "1", "ranking points"), rows=[A_TIE, TIE])
S("st.table-6-2-16", "Table 6-2", qt("Table 6-2", "Win completing a MATCH with more MATCH points than your opponent 2"),
  "EARNS", A_WIN, "earns", number=num("2", "2", "ranking points"), rows=[A_WIN, WIN])
S("st.glossary-onstage-1", "Glossary ONSTAGE", qt("Glossary ONSTAGE", "J. another ROBOT awarded the ENSEMBLE RP because of a G424 infraction,"),
  "IS", ONSTAGE, "may only be contacting", item="J", finding=None, holds="FIXED_AT",
  conditions=[("CONTACT", "another ROBOT awarded the ENSEMBLE RP because of a G424 infraction"),
              ("TIME", "awarded the ENSEMBLE RP")], rows=[ONSTAGE_DISPUTE, AWARDED_G424, ROBOT_AWARDED_G424])
S("st.glossary-onstage-2", "Glossary ONSTAGE", qt("Glossary ONSTAGE", "ONSTAGE The state of a ROBOT at the end of a MATCH provided it’s only contacting:"),
  "IS", ONSTAGE, "may only be contacting", rows=[ONSTAGE])
S("st.glossary-amplified-1", "Glossary AMPLIFIED", qt("Glossary AMPLIFIED", "AMPLIFIED the state in which FMS increases the number of MATCH points awarded for NOTES scored in a SPEAKER per Table 6-2"),
  "IS", AMPLIFIED, "is", rows=[AMPLIFIED])
S("st.glossary-ensemble-1", "Glossary ENSEMBLE", qt("Glossary ENSEMBLE", "ENSEMBLE a scoring achievement in which an ALLIANCE has at least 10 STAGE points and at least 2 ONSTAGE ROBOTS"),
  "IS", ENSEMBLE, "is", rows=[ENSEMBLE])

# ============================================================================ Pass 7: rules in manual order
JUDGED_ = ["JUDGED"]
WARN_THEN_YELLOW = (tier(give(PEN_WARNING)), tier(give(PEN_YELLOW), if_any=(Trigger.LATER_OFFENSE,), combine=Combine.ADD))
V_WARN = ("STATED", "Violation: Verbal warning, plus YELLOW CARD if subsequent violations during the event.")
# READING (amended, C1): the owner's ruling of 2026-12-02. 5 "The ARENA includes all elements of the game
# infrastructure that are required to play CRESCENDO presented by Haas: the FIELD, GAME PIECES, queue area, team media
# area, designated TECHNICIAN area, and all equipment needed for FIELD control, ROBOT control, and scorekeeping." (l.603,
# p. 21; glossary ARENA, l.4791, p. 147): one GROUPING, term ARENA, whose members are exactly those items (the NOTE
# is the season's GAME PIECE). The queue area, the team media area and the equipment are named only in that list
# (lower case, no definition): NOT_STATED rows; the TECHNICIAN area is G425's "event-designated area" (6.3.1 E).
# Every other ARENA element is part of one of them (the DRIVER STATIONS are part of the ALLIANCE WALL, part of the
# FIELD). Ordered by 5 (ordered_by): that line lists the members themselves, one after another, so a reader of the
# manual alone can number them. G103 "ARENA elements" are this ARENA's: it cites G103 for them (the OPERATOR
# CONSOLE, a team's own equipment, was in B's group of G103 and is not an item of 5).
TECH_AREA = zone("zone.technician-area", "event-designated area near the FIELD for TECHNICIANS", (G425, S5), SH,
                 tape=Blank.NOT_STATED, term=Blank.NOT_STATED)
QUEUE_AREA = zone("zone.queue-area", "queue area", (S5,), SH, top=Blank.NOT_STATED, tape=Blank.NOT_STATED,
                  copies=Blank.NOT_STATED, term=Blank.NOT_STATED)
MEDIA_AREA = zone("zone.team-media-area", "team media area", (S5,), SH, top=Blank.NOT_STATED, tape=Blank.NOT_STATED,
                  copies=Blank.NOT_STATED, term=Blank.NOT_STATED)
CONTROL_EQUIP = thing("thing.arena-control-equipment", "all equipment needed for FIELD control, ROBOT control, and "
                      "scorekeeping", (S5,), F.FIXED_STRUCTURE, SH, Blank.NOT_STATED, term=Blank.NOT_STATED)
ARENA = thing("thing.arena", "ARENA", (S5, G103), ThingKind.GROUPING, SH, Blank.NOT_APPLICABLE,
              members=(FIELD, NOTE, QUEUE_AREA, MEDIA_AREA, TECH_AREA, CONTROL_EQUIP), term="ARENA", ordered_by=(S5,))
S("st.5-2", "5", "The ARENA includes all elements of the game infrastructure that are required to play CRESCENDO",
  "IS", ARENA, "includes", rows=[ARENA, QUEUE_AREA, MEDIA_AREA, TECH_AREA, CONTROL_EQUIP], object=[FIELD, NOTE])
ARENA_DAMAGED = ach("ach.arena-element-damaged", "ARENA element damaged", (G103, G415), Actor.ELEMENT,
                    obs(Nature.EVENT, involves=(ARENA,)))
ARENA_DEFORMED = ach("ach.arena-element-deformed", "ARENA element not returning to its original shape without human intervention",
                     (G103,), Actor.ELEMENT, obs(Nature.EVENT, involves=(ARENA,)))
_tm_arena = touches(TEAM_MEMBER, (ARENA, NOTE, anyc(HIGH_NOTE)))
REQ_G103 = (
    req("req.g103-a", "climbing on or inside ARENA elements", (G103,), TEAM_MEMBER, Must.MUST_NOT, conditions=(_tm_arena,),
        when=(Stage.ALWAYS,), consequences=WARN_THEN_YELLOW),
    req("req.g103-b", "hanging from ARENA elements", (G103,), TEAM_MEMBER, Must.MUST_NOT,
        demands=(touches(TEAM_MEMBER, (ARENA,), support=Support.HANGING),), when=(Stage.ALWAYS,), consequences=WARN_THEN_YELLOW),
    req("req.g103-c", "deforming ARENA elements", (G103,), TEAM_MEMBER, Must.MUST_NOT,
        demands=(Causes(change=ARENA_DEFORMED, within=(), prevents=False),), when=(Stage.ALWAYS,),
        consequences=WARN_THEN_YELLOW),
    req("req.g103-d", "damaging ARENA elements", (G103,), TEAM_MEMBER, Must.MUST_NOT,
        demands=(Causes(change=ARENA_DAMAGED, within=(), prevents=False),), when=(Stage.ALWAYS,),
        consequences=WARN_THEN_YELLOW))
_lead = "A team member is prohibited from the following actions with regards to interaction with ARENA elements."
for _it, _w, _r, _d, _extra in (("A", "climbing on or inside,", REQ_G103[0], JUDGED_, [ARENA, TEAM_MEMBER, OTHER_MEMBER, PEN_WARNING]),
                                ("B", "hanging from,", REQ_G103[1], ["SUPPORT"], []),
                                ("C", "manipulating such that it doesn’t return to its original shape without human intervention, and",
                                 REQ_G103[2], ["EFFECT"], [ARENA_DEFORMED]),
                                ("D", "damaging.", REQ_G103[3], ["EFFECT"], [ARENA_DAMAGED])):
    S(f"st.g103-{_it.lower()}-1", "G103", f"{_lead} ... {_w}", "MUST_NOT", TEAM_MEMBER, _w.rstrip(",. and"), item=_it,
      demand=_d, conditions=[("CONTACT", "interaction with ARENA elements")] if _d == JUDGED_ else [],
      consequence=V_WARN, when=["ALWAYS"], rows=[_r, *_extra])
# READING: G103 binds at all times at the event (no time is printed; team members may meet ARENA elements before,
# during and after MATCHES); "subsequent violations during the event" is Trigger.LATER_OFFENSE.

TETHER = thing("thing.tether", "tether: wired or wireless connection to energize or control the ROBOT", (G104,),
               F.TEAM_EQUIPMENT, ET, Blank.NOT_APPLICABLE)
TETHERED = ach("ach.tether-connected", "tether connected to the ROBOT", (G104,), Actor.PART, obs(involves=(TETHER,)))
REQ_G104 = req("req.g104", "no tethering to the ROBOT on the FIELD", (G104,), DRIVE_TEAM, Must.MUST_NOT,
               demands=(instate(TETHERED),), involves=(own(ROBOT),), when=(Stage.MATCH_START, Stage.AFTER_MATCH),
               allowance=(Allowance.PERMITTED,), consequences=WARN_THEN_YELLOW)
S("st.g104-1", "G104", qt("G104", "Teams may not tether to the ROBOT while on the FIELD except in special circumstances",
                          "with the express permission from the FTA or a REFEREE."), "MUST_NOT", DRIVE_TEAM, "tether",
  demand=["STATE"], exceptions=[("EXCUSED", "with the express permission from the FTA or a REFEREE")], consequence=V_WARN,
  when=["MATCH_START", "AFTER_MATCH"], rows=[REQ_G104, TETHER, TETHERED], object=[ROBOT])
S("st.g104-2", "G104", qt("G104", "For the purposes of this rule, tethering includes any wired or wireless connection used to electrically energize and/or control elements on the ROBOT."),
  "IS", TETHERED, "includes", rows=[TETHERED])
S("st.g104-3", "G104", qt("G104", "ROBOTS or ROBOT COMPONENTS may not be enabled in any way on the FIELD before or after the MATCH."),
  "MUST_NOT", DRIVE_TEAM, "enable", demand=["STATE"], when=["MATCH_START", "AFTER_MATCH"], rows=[REQ_G104])
# READING: G104's box ("may not be enabled in any way on the FIELD before or after the MATCH") times the rule:
# MATCH_START and AFTER_MATCH; the tether is team equipment, its connection a judged state of that equipment.

REQ_G202 = req("req.g202", "striking the DRIVER STATION plastic windows", (G202,), TEAM_MEMBER, Must.MUST_NOT,
               conditions=(touches(TEAM_MEMBER, (anyc(DS_WINDOW),)),), when=(Stage.ALWAYS,), consequences=WARN_THEN_YELLOW)
S("st.g202-1", "G202", qt("G202", "A team member may never strike or hit the DRIVER STATION plastic windows."), "MUST_NOT",
  TEAM_MEMBER, "strike or hit", demand=JUDGED_, conditions=[("CONTACT", "the DRIVER STATION plastic windows")],
  consequence=V_WARN, when=["ALWAYS"], rows=[REQ_G202], object=[DS_WINDOW])

ROBOT_PART_ANY = part("thing.robot-part", "part of the ROBOT", (G210,), (ROBOT,))
DETACHED = ach("ach.part-detached", "part detached from its ROBOT", (G210,), Actor.PART,
               obs(Nature.EVENT, involves=(ROBOT_PART_ANY,), conditions=(touches(ROBOT_PART_ANY, (ROBOT,), touching=False),)))
REQ_G210 = req("req.g210", "detaching or leaving a part on the FIELD", (G210,), ROBOT, Must.MUST_NOT,
               demands=(Causes(change=own(DETACHED), within=(), prevents=False),), when=MATCH, allowance=(Allowance.UNINTENDED,),
               consequences=(tier(give(PEN_RED)),))
S("st.g210-1", "G210", qt("G210", "A ROBOT may not intentionally detach or leave a part on the FIELD."), "MUST_NOT", ROBOT,
  "detach", demand=["EFFECT"], exceptions=[("EXCUSED", "intentionally")], consequence=("STATED", "Violation: RED CARD."),
  when=[p.id for p in MATCH], rows=[REQ_G210, ROBOT_PART_ANY, DETACHED])

FORCING = ach("ach.forcing-opponent-violation", "strategy aimed at forcing the opponent ALLIANCE to violate a rule", (G211,),
              Actor.ROBOT, obs(involves=(opp(ROBOT),)))
REQ_G211 = req("req.g211", "forcing the opponent to violate a rule", (G211,), ROBOT, Must.MUST_NOT,
               demands=(instate(FORCING),), when=MATCH,
               consequences=(tier(give(PEN_FOUL)), tier(give(PEN_TECH), if_any=(Trigger.REPEATED,), combine=Combine.ADD),
                             tier(Waive(rules=()), combine=Combine.ADD)))
S("st.g211-1", "G211", qt("G211", "A strategy clearly aimed at forcing the opponent ALLIANCE to violate a rule is not in the spirit of FIRST Robotics Competition and not allowed."),
  "MUST_NOT", ROBOT, "force", demand=["STATE"], consequence=("STATED", "Violation: FOUL, plus TECH FOUL if REPEATED."),
  when=[p.id for p in MATCH], rows=[REQ_G211, FORCING])
S("st.g211-2", "G211", qt("G211", "Rule violations forced in this manner will not result in an assignment of a penalty to the targeted ALLIANCE."),
  "IS", REQ_G211, "waives", rows=[REQ_G211])
S("st.g211-3", "G211", qt("G211", "This rule does not apply for strategies consistent with standard gameplay, for example:",
                          "is likely egregious as described in G212."), "IS", FORCING, "examples", rows=[FORCING])
# READING: G211's box examples A-F are Pass 9 scenarios; "an intentional act" is in the judged state.

EGREGIOUS_ACT = ach("ach.egregious-behavior", "egregious behavior beyond what is listed in the rules", (G212,), Actor.ROBOT,
                    obs())
CARD_CHOICE = (tier(give(PEN_YELLOW), choice=True), tier(give(PEN_RED), choice=True))
REQ_G212 = (req("req.g212-robot", "egregious ROBOT actions", (G212,), ROBOT, Must.MUST_NOT, demands=(instate(EGREGIOUS_ACT),),
                when=(Stage.ALWAYS,), consequences=CARD_CHOICE),
            req("req.g212-person", "egregious team member behavior", (G212,), TEAM_MEMBER, Must.MUST_NOT,
                when=(Stage.ALWAYS,), consequences=CARD_CHOICE))
COST_G212 = CostOnRules(id="cost.g212", label="YELLOW or RED CARD for egregious or subsequent violations of any rule",
                        sources=(G212,), rules=(), consequences=(
                            tier(give(PEN_YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.LATER_OFFENSE), combine=Combine.ADD,
                                 choice=True),
                            tier(give(PEN_RED), if_any=(Trigger.EGREGIOUS, Trigger.LATER_OFFENSE), choice=True)))
# READING: G212 "YELLOW or RED CARD" at the Head REFEREE's choice: one tier each, officials_choose (guide: "a warning or a
# card, as the official decides": one tier each); the RED tier REPLACEs the YELLOW one. The robot's own act is a judged
# robot state; a person's is judged with no demand.
S("st.g212-1", "G212", qt("G212", "Egregious behavior beyond what is listed in the rules or subsequent violations of any rule or procedure during the event is prohibited."),
  "MUST_NOT", ROBOT, "behave egregiously", demand=["STATE"], consequence=("STATED", "Violation: YELLOW or RED CARD."),
  when=["ALWAYS"], rows=[REQ_G212[0], EGREGIOUS_ACT, COST_G212])
S("st.g212-2", "G212", qt("G212", "the Head REFEREE may assign a YELLOW or RED CARD for egregious ROBOT actions or team member behavior at any time during the event."),
  "MUST_NOT", TEAM_MEMBER, "behave egregiously", demand=JUDGED_, consequence=("STATED", "Violation: YELLOW or RED CARD."),
  when=["ALWAYS"], rows=[REQ_G212[1]])
S("st.g212-3", "G212", qt("G212", "The Head REFEREE may assign a YELLOW or RED CARD for a single instance of a rule violation",
                          "Teams should be aware that any rule in this manual could escalate to a YELLOW or RED CARD."),
  "IS", COST_G212, "may escalate", rows=[COST_G212])
for _it, _w in (("A", "inappropriate behavior as outlined in the blue box of G201,"), ("B", "jumping over the guardrail,"),
                ("C", "pushing past the FIELD reset person blocking an open gate to get on the FIELD,")):
    S(f"st.g212-{_it.lower()}-1", "G212", qt("G212", _w), "IS", "doc.manual", "example", item=_it, scope="OUT_EVENT")
for _it, _w, _r in (("D", "reaching into the FIELD and grabbing a ROBOT during a MATCH,", REQ_G212[1]),
                    ("F", "exploiting the 5-second window after a MATCH described in Section 6.5 Scoring to avoid rule violations",
                     REQ_G212[0]),
                    ("G", "triggering scoring sensors or otherwise interfering with FMS or FIELD operation,", REQ_G212[1]),
                    ("H", "feeding a NOTE to a ROBOT from behind the AMP, violating G429,", COST_G212),
                    ("I", "climbing on a STAGE.", REQ_G212[1])):
    S(f"st.g212-{_it.lower()}-1", "G212", qt("G212", _w), "IS", _r, "example", item=_it, rows=[_r])
# READING: G212's box items D, F-I are official examples of egregious behavior (Pass 9 scenarios) on the judged rows;
# A-C are conduct and entering the FIELD (event). Item E has a number: the PIN Limit at G420 (15 s), citing G212.

ARENA_EQUIPMENT = thing("thing.arena-equipment", "equipment brought to the ARENA for a MATCH", (G302,), F.TEAM_EQUIPMENT,
                        ET, Blank.NOT_APPLICABLE)
_eq = {k: thing(f"thing.g302-{k.lower()}", n, (G302,), F.TEAM_EQUIPMENT, ET, Blank.NOT_APPLICABLE) for k, n in (
    ("B", "signaling device"), ("C", "reasonable decorative item"), ("D", "special clothing or equipment required due to a disability"),
    ("E", "device for planning, tracking, and communicating strategy"), ("F", "device to record gameplay"),
    ("G", "Personal Protective Equipment"))}
EQ_B_G = group("thing.g302-b-g", "items brought under allowances B-G", (G302,), tuple(_eq.values()), ET)
EQ_B_F = group("thing.g302-b-f", "items brought under allowances B-F", (G302,), tuple(v for k, v in _eq.items() if k != "G"), ET)
UNPOWERED = group("thing.g302-non-powered", "signaling devices and Personal Protective Equipment", (G302,),
                  (_eq["B"], _eq["G"]), ET)
ALLIANCE_MEMBERS = group("thing.alliance-members", "members of an ALLIANCE's teams", (G302,),
                         (COACH, TECHNICIAN, DRIVER, HUMAN_PLAYER, OTHER_MEMBER), EA)
# READING: G302-II "another ALLIANCE member": a person of any team of its ALLIANCE. Copy(team member, OWN) on a row of
# each team would be its own team only, so the people of an ALLIANCE are a group of each alliance, named OWN.
G302_COST = (tier(give(PEN_HELD), at=(Stage.MATCH_START,)), tier(give(PEN_YELLOW), at=(Stage.WHOLE_MATCH,)))
V_G302 = ("STATED", "Violation: MATCH will not start until the situation is remedied. If discovered or used inappropriately during a MATCH, YELLOW CARD.")
G302_WHEN = (Stage.MATCH_START, Stage.WHOLE_MATCH)
WIRELESS_ON = ach("ach.equipment-wireless-enabled", "enabled wireless electronic communication", (G302,), Actor.PART,
                  obs(involves=(EQ_B_G,)))
MEDICAL = ach("ach.equipment-medically-required", "medically required equipment", (G302,), Actor.PART, obs(involves=(_eq["D"],)))
REQ_G302 = [
    req("req.g302", "only these items may be brought to the ARENA for a MATCH", (G302,), DRIVE_TEAM, Must.ONLY_THESE,
        among=(ARENA_EQUIPMENT,), involves=(own(OPERATOR_CONSOLE), *(own(v) for v in _eq.values())), when=G302_WHEN,
        consequences=G302_COST),
    limit("limit.g302-non-powered", "non-powered signaling devices and Personal Protective Equipment", (G302,), UNPOWERED,
          Measure.POWER, most=Power(0), when=G302_WHEN, consequences=G302_COST),
    req("req.g302-i", "items B-G do not connect or attach to the OPERATOR CONSOLE, FIELD, or ARENA", (G302,), EQ_B_G,
        Must.MUST_NOT, conditions=(touches(EQ_B_G, (anyc(OPERATOR_CONSOLE), ARENA)),), when=G302_WHEN, consequences=G302_COST),
    req("req.g302-ii", "items B-F do not connect or attach to another ALLIANCE member", (G302,), EQ_B_F, Must.MUST_NOT,
        conditions=(touches(EQ_B_F, (own(ALLIANCE_MEMBERS),)),), when=G302_WHEN, consequences=G302_COST),
    req("req.g302-iii", "items B-G do not communicate with anything or anyone outside of the ARENA", (G302,), EQ_B_G,
        Must.MUST_NOT, when=G302_WHEN, consequences=G302_COST),
    req("req.g302-iv", "items B-G do not communicate with the TECHNICIAN", (G302,), EQ_B_G, Must.MUST_NOT,
        involves=(own(TECHNICIAN),), when=G302_WHEN, consequences=G302_COST),
    req("req.g302-v", "items B-G include no enabled wireless electronic communication", (G302,), EQ_B_G, Must.MUST_NOT,
        demands=(instate(WIRELESS_ON),), excludes=(own(MEDICAL),), when=G302_WHEN, consequences=G302_COST),
    req("req.g302-vi", "items B-G do not affect the outcome of a MATCH", (G302,), EQ_B_G, Must.MUST_NOT, when=G302_WHEN,
        consequences=G302_COST),
    req("req.g302-safety", "equipment introducing a safety hazard", (G302,), ARENA_EQUIPMENT, Must.MUST_NOT, when=G302_WHEN,
        consequences=G302_COST),
    req("req.g302-visibility", "equipment blocking visibility for FIELD STAFF or audience members", (G302,), ARENA_EQUIPMENT,
        Must.MUST_NOT, when=G302_WHEN, consequences=G302_COST),
    req("req.g302-sensing", "equipment jamming or interfering with remote sensing", (G302,), ARENA_EQUIPMENT, Must.MUST_NOT,
        when=G302_WHEN, consequences=G302_COST)]
# READING: "non-powered" (B, G) is typed as POWER most 0 W; "used solely for" (E, F) is what condition VI forbids
# (no other effect on the MATCH), so it is that row, not a label; the acts of I-IV and VI and the three "regardless"
# acts are judged (no demand).
S("st.g302-1", "G302", qt("G302", "The only equipment that may be brought to the ARENA for a MATCH is listed below.") + " ... " +
  qt("G302", "A. the OPERATOR CONSOLE, B. non-powered signaling devices,", "F. devices used solely to record gameplay, and G. non-powered Personal Protective Equipment"),
  "ONLY_THESE", DRIVE_TEAM, "bring", among=[ARENA_EQUIPMENT.id], consequence=V_G302, when=["MATCH_START", "WHOLE_MATCH"],
  rows=[REQ_G302[0], ARENA_EQUIPMENT, *_eq.values(), PEN_HELD], object=[OPERATOR_CONSOLE])
S("st.g302-2", "G302", qt("G302", "B. non-powered signaling devices,") + " ... " + qt("G302", "G. non-powered Personal Protective Equipment"),
  "MUST", UNPOWERED, "be non-powered", measure="POWER", number=num(None, "0", "W"), consequence=V_G302,
  when=["MATCH_START", "WHOLE_MATCH"], rows=[REQ_G302[1], UNPOWERED])
for _n, (_q, _r, _d, _extra) in enumerate((
        ("I. do not connect or attach to the OPERATOR CONSOLE, FIELD, or ARENA,", REQ_G302[2], JUDGED_, [EQ_B_G]),
        ("II. do not connect or attach to another ALLIANCE member (other than items in category G),", REQ_G302[3], JUDGED_, [EQ_B_F, ALLIANCE_MEMBERS]),
        ("III. do not communicate with anything or anyone outside of the ARENA,", REQ_G302[4], JUDGED_, []),
        ("IV. do not communicate with the TECHNICIAN,", REQ_G302[5], JUDGED_, []),
        ("V. do not include any form of enabled wireless electronic communication with the exception of medically required equipment, and",
         REQ_G302[6], ["STATE"], [WIRELESS_ON, MEDICAL]),
        ("VI. do not in any way affect the outcome of a MATCH, other than by allowing the DRIVE TEAM to a. plan or track strategy for the purposes of communication of that strategy to other ALLIANCE members or b. use items allowed per B to communicate with the ROBOT.",
         REQ_G302[7], JUDGED_, [])), 1):
    S(f"st.g302-{['i', 'ii', 'iii', 'iv', 'v', 'vi'][_n - 1]}-1", "G302", qt("G302", _q), "MUST_NOT", EQ_B_G, "do not",
      item=["I", "II", "III", "IV", "V", "VI"][_n - 1], demand=_d, consequence=V_G302, when=["MATCH_START", "WHOLE_MATCH"],
      conditions=[("CONTACT", "connect or attach")] if _n <= 2 else [],
      exceptions=[("LEFT_OUT", "medically required equipment")] if _n == 5 else [], rows=[_r, *_extra])
for _n, (_q, _r) in enumerate((("introduces a safety hazard", REQ_G302[8]),
                               ("blocks visibility for FIELD STAFF or audience members", REQ_G302[9]),
                               ("or jams or interferes with the remote sensing capabilities of another team or the FIELD", REQ_G302[10])), 3):
    S(f"st.g302-{_n}", "G302", "Regardless of if equipment fits criteria below, it may not be employed in a way that ... " + _q,
      "MUST_NOT", ARENA_EQUIPMENT, "be employed", demand=JUDGED_, consequence=V_G302, when=["MATCH_START", "WHOLE_MATCH"],
      rows=[_r])
S("st.g302-6", "G302", qt("G302", "Use of imagery that, to a reasonably astute observer, mimics the AprilTags employed on the FIELD is a violation of this rule."),
  "MUST_NOT", ARENA_EQUIPMENT, "mimic AprilTags", demand=JUDGED_, consequence=V_G302, when=["MATCH_START", "WHOLE_MATCH"],
  rows=[REQ_G302[10]], object=[APRILTAGS])
S("st.g302-7", "G302", qt("G302", "it may not be employed in a way that breaks any other rules,"), "IS", ARENA_EQUIPMENT,
  "breaks", scope="OUT_NOT_A_RULE")

# G303 MATCH-start requirements (and 6.3.1's starting positions).
FIELD_VOLUME = zone("zone.field", "the FIELD (the volume above the carpeted area)", (S5_1, G303), SH, tape=Blank.NOT_APPLICABLE,
                    term="FIELD")
TEAM_ITEM = thing("thing.team-provided-item", "team-provided item (equipment)", (G303,), F.TEAM_EQUIPMENT, ET, Blank.NOT_APPLICABLE)
FULLY_SOLELY = ach("ach.note-fully-supported-by-robot", "NOTE fully and solely supported by the ROBOT", (G303, S6_3_4),
                   Actor.PIECE, obs(involves=(NOTE,), conditions=(touches(NOTE, (ROBOT,), support=Support.ALL),)),
                   term=Blank.NOT_STATED)
G303_COST = (tier(give(PEN_HELD), at=(Stage.MATCH_START,)),
             tier(give(PEN_DISABLED), if_any=(Trigger.NOT_QUICK_FIX,), at=(Stage.MATCH_START,)))
V_G303 = ("STATED", "Violation: If fix is a quick remedy, the MATCH won’t start until all requirements are met. If it is not a quick remedy, DISABLED")
START = (Stage.MATCH_START,)
REQ_G303 = {
    "A": req("req.g303-a", "does not pose a hazard to humans, FIELD elements, or other ROBOTS", (G303,), ROBOT, Must.MUST_NOT,
             when=START, consequences=G303_COST),
    "D": req("req.g303-d", "BUMPERS fully contained in the ROBOT STARTING ZONE", (G303,), ROBOT, Must.MUST,
             demands=(inzone(BUMPERS, ZoneTest.ENTIRELY_IN, (own(START_ZONE),)),), when=START, consequences=G303_COST),
    "E": req("req.g303-e", "the only team-provided item left on the FIELD", (G303,), TEAM_ITEM, Must.MUST_NOT,
             demands=(inzone(TEAM_ITEM, ZoneTest.PARTLY_IN, (FIELD_VOLUME,)),), when=START, consequences=G303_COST),
    "F1": req("req.g303-f-attached", "attached to a FIELD element", (G303,), ROBOT, Must.MUST_NOT,
              conditions=(touches(ROBOT, (FIELD,), excludes=(CARPET,)),), when=START, consequences=G303_COST),
    "F2": req("req.g303-f-entangled", "entangled with a FIELD element", (G303,), ROBOT, Must.MUST_NOT,
              conditions=(touches(ROBOT, (FIELD,), excludes=(CARPET,)),), when=START, consequences=G303_COST),
    "F3": req("req.g303-f-suspended", "suspended from a FIELD element", (G303,), ROBOT, Must.MUST_NOT,
              demands=(touches(ROBOT, (FIELD,), support=Support.HANGING),), when=START, consequences=G303_COST),
    "H": limit("limit.g303-h", "fully and solely supports not more than 1 NOTE", (G303, S6_3_4), FULLY_SOLELY,
               Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,), when=START, consequences=G303_COST)}
# READING: G303-E "it's the only team-provided item left on the FIELD": every other team-provided item (equipment)
# may not be in the FIELD volume at the start; the ROBOT is not that equipment Thing. G303-F: three acts, one row each
# ("attached to", "entangled with" judged; "suspended from" HANGING). G303-G's rows are R102's and R104's Limits,
# which cite G303 and carry its cost. B and C (inspection, re-inspection) are OUT_EVENT statements.
_g303 = (("A", "A. it does not pose a hazard to humans, FIELD elements, or other ROBOTS,", "MUST_NOT", JUDGED_, [REQ_G303["A"]]),
         ("D", "D. its BUMPERS are fully contained in their ROBOT STARTING ZONE,", "MUST", ["PLACE"], [REQ_G303["D"], PEN_HELD]),
         ("E", "E. it’s the only team-provided item left on the FIELD,", "MUST_NOT", ["PLACE"], [REQ_G303["E"], TEAM_ITEM, FIELD_VOLUME]))
for _it, _q, _m, _d, _rows in _g303:
    S(f"st.g303-{_it.lower()}-1", "G303", "A ROBOT must meet all following MATCH-start requirements: ... " + _q[3:], _m, ROBOT,
      "meet", item=_it, demand=_d, consequence=V_G303, when=["MATCH_START"], rows=_rows)
for _n, (_w, _r, _d) in enumerate((("attached to", REQ_G303["F1"], JUDGED_), ("entangled with", REQ_G303["F2"], JUDGED_),
                                   ("suspended from", REQ_G303["F3"], ["SUPPORT"])), 1):
    S(f"st.g303-f-{_n}", "G303", qt("G303", "F. it’s not attached to, entangled with, or suspended from any FIELD element,"),
      "MUST_NOT", ROBOT, _w, item="F", demand=_d, conditions=[("CONTACT", "any FIELD element")] if _d == JUDGED_ else [],
      consequence=V_G303, when=["MATCH_START"], rows=[_r])
S("st.g303-h-1", "G303", qt("G303", "H. it fully and solely supports not more than 1 NOTE (as described in Section 6.3.4 GAME PIECES)."),
  "MUST", FULLY_SOLELY, "supports not more than", item="H", measure="COUNT", number=num(None, "1", "items"),
  consequence=V_G303, when=["MATCH_START"], rows=[REQ_G303["H"], FULLY_SOLELY])
S("st.g303-b-1", "G303", qt("G303", "B. has passed initial, complete inspection, i.e. it’s compliant with all ROBOT rules"),
  "MUST", ROBOT, "compliant with all ROBOT rules", item="B", consequence=V_G303, when=["MATCH_START"],
  rows=["cost.g303-b"])
S("st.g303-c-1", "G303", qt("G303", "C. if modified after initial Inspection, it’s compliant with I104,"), "MUST", ROBOT,
  "re-inspected", item="C", scope="OUT_EVENT")
S("st.g303-2", "G303", qt("G303", "If a ROBOT is BYPASSED prior to the start of the MATCH, the DRIVE TEAM may not remove the ROBOT from the FIELD without permission from the Head REFEREE or the FTA."),
  "MUST_NOT", DRIVE_TEAM, "remove", scope="OUT_EVENT")
S("st.g303-3", "G303", qt("G303", "If a ROBOT not compliant with part B participates, its ALLIANCE receives a RED CARD. If a ROBOT not compliant with part C participates, its team receives a RED CARD."),
  "IS", ROBOT, "red card", scope="OUT_EVENT")
# READING (amended, WP4): the zone "in front of that STARTING LINE" (G401) has tape NOT_STATED: no passage says
# whether the STARTING LINE's own tape is in front of it.
STAGED_BEHIND = ach("ach.staged-behind-starting-line", "DRIVE TEAM member staged behind a STARTING LINE", (S6_3_1, G401),
                    Actor.PERSON, obs(decided_at=Instant(0), conditions=(
                        inzone(DRIVE_TEAM, ZoneTest.NOT_IN, (own(zone("zone.front-of-starting-line",
                                                                      "in front of the STARTING LINE", (S6_3_1, G401),
                                                                      tape=Blank.NOT_STATED, term=Blank.NOT_STATED)),)),)))
FRONT_OF_START_LINE = [z for z in [STAGED_BEHIND.test.conditions[0].zones[0].of]][0]
REQ_6_3_1 = req("req.6.3.1-starting-line", "SOURCE AREA HUMAN PLAYERS and ALLIANCE AREA DRIVE TEAM members behind the STARTING LINE",
                (S6_3_1,), DRIVE_TEAM, Must.MUST, demands=(inzone(DRIVE_TEAM, ZoneTest.NOT_IN, (own(FRONT_OF_START_LINE),)),),
                when=START)
S("st.6.3.1-1", "6.3.1", qt("6.3.1", "SOURCE AREA HUMAN PLAYERS are behind the STARTING LINE,") + " ... " +
  qt("6.3.1", "ALLIANCE AREA DRIVE TEAM members are behind the STARTING LINE,"), "MUST", DRIVE_TEAM, "be behind",
  demand=["PLACE"], consequence=("ELSEWHERE", "at risk of violating G301"), when=["MATCH_START"],
  rows=[REQ_6_3_1, FRONT_OF_START_LINE, STAGED_BEHIND])
# READING: 6.3.1's starting conditions carry only G301's cost (OUT_EVENT): the Requirement has no consequences.

# --- 7.4 In-MATCH (section sentence: "once a MATCH begins": the phases); 7.4.1 AUTO ("apply only during the AUTO period").
AUTO_ONLY = (AUTO,)
S("st.7.4-1", "7.4", qt("7.4", "Rules in this section pertain to game play once a MATCH begins."), "IS", ROBOT, "applies",
  when=[p.id for p in MATCH], rows=["@citing"])
S("st.7.4.1-2", "7.4.1", qt("7.4.1", "Rules in this section apply only during the AUTO period."), "IS", ROBOT, "applies",
  when=["period.auto"], rows=["@citing"])
_one = lambda p: (tier(give(p)),)

REQ_G401 = req("req.g401", "DRIVE TEAM behind the STARTING LINE: no contact in front of it", (G401, S7_4_1), DRIVE_TEAM,
               Must.MUST_NOT, conditions=(instate(STAGED_BEHIND),),
               demands=(touches(DRIVE_TEAM, (), within=(own(FRONT_OF_START_LINE),), excludes=(own(E_STOP), own(A_STOP))),),
               when=AUTO_ONLY, allowance=(Allowance.SAFETY, Allowance.PERMITTED), consequences=_one(PEN_FOUL))
S("st.g401-1", "G401", qt("G401", "In AUTO, a DRIVE TEAM member staged behind a STARTING LINE may not contact anything in front of that STARTING LINE",
                          "or granted permission by a Head REFEREE or FTA."), "MUST_NOT", DRIVE_TEAM, "contact",
  demand=["CONTACT"], conditions=[("STATE", "staged behind a STARTING LINE"), ("PLACE", "in front of that STARTING LINE")],
  exceptions=[("EXCUSED", "for personal or equipment safety"), ("LEFT_OUT", "to press the E-Stop or A-Stop"),
              ("EXCUSED", "granted permission by a Head REFEREE or FTA")],
  consequence=("STATED", "Violation: FOUL regardless of the number of items contacted."), when=["period.auto"],
  rows=[REQ_G401, STAGED_BEHIND, FRONT_OF_START_LINE])
S("st.g401-2", "G401", qt("G401", "Pointing, gesturing, or otherwise extending across the STARTING LINE such that contact is not made with carpet or other ARENA elements is not a violation of this rule."),
  "IS", REQ_G401, "not a violation", rows=[REQ_G401])
S("st.g401-3", "G401", qt("G401", "An example of an exception for equipment safety is if an OPERATOR CONSOLE starts to fall from",
                          "and return it to the shelf."), "IS", REQ_G401, "example", rows=[REQ_G401])

REQ_G402 = req("req.g402", "interacting with a ROBOT or OPERATOR CONSOLE in AUTO", (G402, S7_4_1), DRIVE_TEAM, Must.MUST_NOT,
               involves=(anyc(ROBOT), anyc(OPERATOR_CONSOLE)), excludes=(own(E_STOP), own(A_STOP)), when=AUTO_ONLY,
               allowance=(Allowance.SAFETY,), consequences=(tier(give(PEN_FOUL), give(PEN_YELLOW)),))
S("st.g402-1", "G402", qt("G402", "In AUTO, a DRIVE TEAM member may not directly or indirectly interact with a ROBOT or an OPERATOR CONSOLE",
                          "or pressing an E-Stop or A-Stop."), "MUST_NOT", DRIVE_TEAM, "interact", demand=JUDGED_,
  exceptions=[("EXCUSED", "personal safety, OPERATOR CONSOLE safety"), ("LEFT_OUT", "pressing an E-Stop or A-Stop")],
  consequence=("STATED", "Violation: FOUL and YELLOW CARD"), when=["period.auto"], rows=[REQ_G402], object=[ROBOT, OPERATOR_CONSOLE])
# READING: G402 "directly or indirectly interact" is judged (no contact need be made): no demand and no contact condition.

CONTROLLED_T = ach("ach.note-controlled-transitively", "NOTE in CONTROL of the ROBOT, directly or transitively", (G403, G409),
                   Actor.PIECE, obs(involves=(NOTE,), conditions=(AnyOf(cases=(
                       touches(NOTE, (ROBOT,), support=Support.ALL, via=(NOTE, anyc(HIGH_NOTE))),
                       instate(STUCK), instate(HERDED), instate(CONTROLLED))),)), term=Blank.NOT_STATED)
LIM_G403 = limit("limit.g403", "CONTROL of at most 1 NOTE in AUTO", (G403, S7_4_1), CONTROLLED_T, Measure.COUNT, most=Count(1),
                 per=(Per.EACH_ROBOT,), when=AUTO_ONLY, consequences=(tier(give(PEN_TECH, Times.PER_ITEM_OVER_LIMIT)),))
S("st.g403-1", "G403", qt("G403", "In AUTO, a ROBOT may not CONTROL more than 1 NOTE at a time, either directly or transitively through other objects."),
  "MUST", CONTROLLED_T, "CONTROL", measure="COUNT", number=num(None, "1", "items"),
  consequence=("STATED", "Violation: TECH FOUL per additional NOTE."), when=["period.auto"], rows=[LIM_G403, CONTROLLED_T])
S("st.g403-2", "G403", qt("G403", "A ROBOT is in CONTROL of a NOTE if: A. the NOTE is fully supported by or stuck in, on, or under the ROBOT or",
                          "B. it intentionally pushes a NOTE to a desired location or in a preferred direction (i.e. herding)."),
  "IS", CONTROLLED, "CONTROL", holds="WHILE", conditions=[("SUPPORT", "fully supported by", "A"),
                                                         ("STATE", "stuck in, on, or under the ROBOT", "A"),
                                                         ("STATE", "intentionally pushes a NOTE", "B")],
  rows=[CONTROLLED, STUCK, HERDED])
S("st.g403-3", "G403", qt("G403", "Examples of interaction with a NOTE that are not “CONTROL” include",
                          "is likely considered having bulldozed the NOTE per part A of this Blue Box."), "IS", HERDED,
  "examples", rows=[HERDED], object=["ach.note-still-staged"])
# READING: G403's box: pushing a NOTE from its staged location may be herding (judged); bulldozing and deflecting are
# not CONTROL: both stay with the judged herding state.

NOTE_INTO_WING_FREE = ach("ach.note-enters-wing-not-touching-robot", "NOTE enters the WING while not in contact with that ROBOT",
                          (G404,), Actor.PIECE, obs(Nature.EVENT, involves=(NOTE,), conditions=(
                              inzone(NOTE, ZoneTest.PARTLY_IN, (own(WING),)), touches(NOTE, (ROBOT,), touching=False))))
REQ_G404 = req("req.g404", "only close shots in AUTO", (G404, S7_4_1), ROBOT, Must.MUST_NOT,
               conditions=(inzone(BUMPERS, ZoneTest.NOT_IN, (own(WING),)),),
               demands=(Causes(change=NOTE_INTO_WING_FREE, within=(), prevents=False),), when=AUTO_ONLY,
               consequences=_one(PEN_TECH))
S("st.g404-1", "G404", qt("G404", "In AUTO, a ROBOT whose BUMPERS are completely outside their WING may not cause a NOTE to travel into or through their WING such that the NOTE enters the WING while not in contact with that ROBOT."),
  "MUST_NOT", ROBOT, "cause", demand=["EFFECT"], conditions=[("PLACE", "BUMPERS are completely outside their WING")],
  consequence=("STATED", "Violation: TECH FOUL."), when=["period.auto"], rows=[REQ_G404, NOTE_INTO_WING_FREE])

HALF = zone("zone.alliance-half", "side of the CENTER LINE with its ROBOT STARTING ZONE", (G405,), tape=Blank.NOT_STATED,
            part_of=(FIELD_VOLUME,), term=Blank.NOT_STATED)
NOTE_STAGED = ach("ach.note-still-staged", "NOTE still in its staged location", (G405, G403), Actor.PIECE,
                  obs(involves=(NOTE,)))
REQ_G405 = req("req.g405", "limited AUTO opponent interaction across the CENTER LINE", (G405, S7_4_1), ROBOT, Must.MUST_NOT,
               conditions=(inzone(BUMPERS, ZoneTest.ENTIRELY_IN, (opp(HALF),)),),
               demands=(touches(ROBOT, (opp(ROBOT), NOTE_STAGED), within=()),), when=AUTO_ONLY, consequences=_one(PEN_TECH))
REQ_G405 = replace(REQ_G405, demands=(touches(ROBOT, (opp(ROBOT),)),))
REQ_G405_NOTE = req("req.g405-note", "no contact with a NOTE staged in the opponent's WING across the CENTER LINE",
                    (G405, S7_4_1), ROBOT, Must.MUST_NOT, conditions=(inzone(BUMPERS, ZoneTest.ENTIRELY_IN, (opp(HALF),)),),
                    demands=(touches(ROBOT, (NOTE_STAGED,), within=(opp(WING),)),), when=AUTO_ONLY, consequences=_one(PEN_TECH))
# READING: G405 "may contact neither an opponent ROBOT nor a NOTE staged in the opponent's WING": the two contacts are
# in different places (a staged NOTE only inside the opponent's WING: Touches.within), so two rows, each forbidden
# alone; "regardless of who initiates the contact": plain contact. "Staged" is a judged NOTE state (still where it was
# staged before the MATCH, as G403's box uses "its staged location").
S("st.g405-1", "G405", qt("G405", "In AUTO, a ROBOT whose BUMPERS are completely across the CENTER LINE",
                          "may contact neither an opponent ROBOT nor a NOTE staged in the opponent’s WING (regardless of who initiates the contact)."),
  "MUST_NOT", ROBOT, "contact", demand=["CONTACT"], conditions=[("PLACE", "BUMPERS are completely across the CENTER LINE")],
  consequence=("STATED", "Violation: TECH FOUL."), when=["period.auto"], rows=[REQ_G405, REQ_G405_NOTE, HALF, NOTE_STAGED])

# --- 7.4.2 GAME PIECES
REQ_G406 = req("req.g406", "using a GAME PIECE to ease or amplify a challenge", (G406,), ROBOT, Must.MUST_NOT,
               conditions=(touches(ROBOT, GAME_PIECES),), when=MATCH, allowance=(Allowance.UNINTENDED,),
               consequences=(tier(give(PEN_TECH, Times.PER_ITEM)),))
S("st.g406-1", "G406", qt("G406", "A ROBOT may not deliberately use a GAME PIECE in an attempt to ease or amplify a challenge associated with a FIELD element."),
  "MUST_NOT", ROBOT, "use", demand=JUDGED_, conditions=[("CONTACT", "a GAME PIECE")], exceptions=[("EXCUSED", "deliberately")],
  consequence=("STATED", "Violation: TECH FOUL per NOTE"), when=[p.id for p in MATCH], rows=[REQ_G406])
S("st.g406-2", "G406", qt("G406", "Examples include, but are not limited to: A. launching NOTES at ROBOTS,",
                          "C. positioning NOTES to impede opponent access to their AMP."), "IS", REQ_G406, "examples",
  rows=[REQ_G406])
OUTSIDE = zone("zone.outside-field", "outside the FIELD", (G407, G411), SH, tape=Blank.NOT_APPLICABLE,
               term=Blank.NOT_STATED)
NOTE_LEFT = ach("ach.note-left-field", "NOTE left the FIELD", (G407, S6_8), Actor.PIECE,
                obs(Nature.EVENT, involves=(NOTE,), conditions=(inzone(NOTE, ZoneTest.ENTIRELY_IN, (OUTSIDE,)),)))
RT_SPEAKER = Route(id="route.note-through-speaker", label="NOTE leaves the FIELD through a SPEAKER", sources=(G407,),
                   pieces=(NOTE,), from_place=FIELD_VOLUME, to_place=OUTSIDE, through=(anyc(SPEAKER),), moved_by=ROBOT,
                   during=MATCH, takes=Blank.NOT_STATED)
# READING (amended, WP4): "An AMP is a structure used by ROBOTS to pass NOTES to the ALLIANCE AREA" (5.3); the ALLIANCE
# AREA is "formed by ... the AMP wall" (5.2): a NOTE through an AMP arrives in the ALLIANCE AREA of that AMP's
# alliance. G407 lets a ROBOT eject a NOTE "through a SPEAKER or AMP", either alliance's: two routes, one through the
# moving ROBOT's own AMP to its own ALLIANCE AREA, one through the opponent's AMP to the opponent's ALLIANCE AREA.
RT_AMP = Route(id="route.note-through-amp", label="NOTE passes through an AMP to the ALLIANCE AREA", sources=(G407, S5_3),
               pieces=(NOTE,), from_place=FIELD_VOLUME, to_place=own(ALLIANCE_AREA), through=(own(AMP),), moved_by=ROBOT,
               during=MATCH, takes=Blank.NOT_STATED)
# READING (amended, WP4): new row, the opponent's half of 5.3 and G407 (see the reading above).
RT_AMP_OPP = Route(id="route.note-through-opponent-amp", label="NOTE passes through an AMP to the ALLIANCE AREA",
                   sources=(G407, S5_3), pieces=(NOTE,), from_place=FIELD_VOLUME, to_place=opp(ALLIANCE_AREA),
                   through=(opp(AMP),), moved_by=ROBOT, during=MATCH, takes=Blank.NOT_STATED)
# READING (amended, WP4): G407's exception "other than through a SPEAKER or AMP" excludes both AMP routes.
REQ_G407 = req("req.g407", "keep NOTES in bounds", (G407, S6_8), ROBOT, Must.MUST_NOT,
               demands=(Causes(change=NOTE_LEFT, within=(), prevents=False),), excludes=(RT_SPEAKER, RT_AMP, RT_AMP_OPP),
               when=MATCH,
               allowance=(Allowance.UNINTENDED,), consequences=(tier(give(PEN_TECH, Times.PER_ITEM)),))
S("st.g407-1", "G407", qt("G407", "A ROBOT may not intentionally eject a NOTE from the FIELD (either directly or by bouncing off a FIELD element or other ROBOT) other than through a SPEAKER or AMP."),
  "MUST_NOT", ROBOT, "eject", demand=["EFFECT"], exceptions=[("LEFT_OUT", "through a SPEAKER or AMP"), ("EXCUSED", "intentionally")],
  consequence=("STATED", "Violation: TECH FOUL per NOTE"), when=[p.id for p in MATCH],
  rows=[REQ_G407, NOTE_LEFT, OUTSIDE, RT_SPEAKER, RT_AMP, RT_AMP_OPP])
S("st.6.8-4", "6.8", "Except via the SPEAKERS or AMPS, ROBOTS may not deliberately cause NOTES to leave the FIELD (see G407).",
  "MUST_NOT", ROBOT, "cause", demand=["EFFECT"], consequence=("ELSEWHERE", "G407"), when=[p.id for p in MATCH],
  rows=[REQ_G407, NOTE_LEFT])
S("st.6.8-5", "6.8", "NOTES that leave the FIELD are not returned to game play by FIELD STAFF.", "IS", NOTE_LEFT, "not returned",
  rows=[NOTE_LEFT])
HN_LEFT = ach("ach.high-note-left-field", "HIGH NOTE left the FIELD", (G408,), Actor.PIECE,
              obs(Nature.EVENT, involves=(HIGH_NOTE,), conditions=(inzone(HIGH_NOTE, ZoneTest.ENTIRELY_IN, (OUTSIDE,)),)))
HN_TRAP = ach("ach.high-note-in-trap", "HIGH NOTE entered a TRAP", (G408,), Actor.PIECE,
              obs(Nature.EVENT, involves=(HIGH_NOTE, anyc(TRAP))))
G408_COST = (tier(give(PEN_TECH, Times.PER_ITEM)),)
REQ_G408 = (req("req.g408-a", "ROBOT causing a HIGH NOTE to leave the FIELD", (G408,), ROBOT, Must.MUST_NOT,
                demands=(Causes(change=anyc(HN_LEFT), within=(), prevents=False),), when=MATCH, consequences=G408_COST),
            req("req.g408-b", "ROBOT scoring a HIGH NOTE on a MICROPHONE", (G408,), ROBOT, Must.MUST_NOT,
                demands=(Causes(change=anyc(HN_ON_MIC), within=(), prevents=False),), when=MATCH,
                consequences=G408_COST + (tier(Cancel(achievements=(ENSEMBLE,), whom=Whom.VIOLATING_ALLIANCE,
                                                       which=CancelScope.WHOLE_MATCH), combine=Combine.ADD),)),
            req("req.g408-c", "ROBOT causing a HIGH NOTE to enter a TRAP", (G408,), ROBOT, Must.MUST_NOT,
                demands=(Causes(change=anyc(HN_TRAP), within=(), prevents=False),), when=MATCH, consequences=G408_COST))
V_G408 = ("STATED", "Violation: TECH FOUL per HIGH NOTE. If a ROBOT scores a HIGH NOTE on a MICROPHONE, its ALLIANCE is ineligible for the ENSEMBLE RP.")
for _n, (_w, _r, _x) in enumerate((("leave the FIELD (including through an AMP or SPEAKER)", REQ_G408[0], [HN_LEFT]),
                                   ("score on a MICROPHONE", REQ_G408[1], []), ("enter a TRAP", REQ_G408[2], [HN_TRAP])), 1):
    S(f"st.g408-{_n}", "G408", "A ROBOT may not cause a HIGH NOTE to ... " + _w, "MUST_NOT", ROBOT, "cause", demand=["EFFECT"],
      consequence=V_G408, when=[p.id for p in MATCH], rows=[_r, *_x], object=[HN_ON_MIC] if _n == 2 else [])
S("st.g408-4", "G408", qt("G408", "If a ROBOT scores a HIGH NOTE on a MICROPHONE, its ALLIANCE is ineligible for the ENSEMBLE RP."),
  "IS", REQ_G408[1], "ineligible", rows=[REQ_G408[1]], object=[ENSEMBLE])
# READING: G408's three effects are each forbidden alone ("leave ..., score ..., or enter"): one row each.

LEAVING_SZ = ach("ach.leaving-source-zone", "leaving its SOURCE ZONE", (G409,), Actor.ROBOT,
                 obs(Nature.EVENT, conditions=(inzone(ROBOT, ZoneTest.PARTLY_IN, (own(SOURCE_ZONE),)),)),
                 term=Blank.NOT_STATED)
CONTROLS_2 = ach("ach.controls-2-or-more-notes", "CONTROL of 2 or more NOTES", (G409,), Actor.ROBOT, obs(conditions=(
    measured(CONTROLLED_T, Measure.COUNT, least=Count(2), per=(Per.EACH_ROBOT,)),)))
CONTROLS_3 = ach("ach.controls-3-or-more-notes", "simultaneous CONTROL of 3 or more NOTES", (G409,), Actor.ROBOT, obs(conditions=(
    measured(CONTROLLED_T, Measure.COUNT, least=Count(3), per=(Per.EACH_ROBOT,)),)))
CONTROLS_2_LONG = ach("ach.controls-2-or-more-longer-than-momentary", "greater-than-MOMENTARY CONTROL of 2 or more NOTES",
                      (G409, S6_8), Actor.ROBOT, obs(conditions=(
                          instate(CONTROLS_2), measured(CONTROLS_2, Measure.DURATION, least=Duration(3), per=(Per.EACH_ROBOT,),
                                                         edges=Edges.BREAKS))))
TELE = (TELEOP,)
G409_YELLOW = tier(give(PEN_YELLOW), if_any=(instate(CONTROLS_3), Trigger.OTHER_STATED), stated="if excessive",
                   combine=Combine.ADD)
LIM_G409 = (
    limit("limit.g409-a", "leave its SOURCE ZONE with CONTROL of at most 1 NOTE", (G409,), CONTROLLED_T, Measure.COUNT,
          most=Count(1), per=(Per.EACH_ROBOT,), conditions=(instate(LEAVING_SZ),), when=TELE,
          consequences=(tier(give(PEN_FOUL, Times.PER_ITEM_OVER_LIMIT)), G409_YELLOW)),
    limit("limit.g409-b", "outside its SOURCE ZONE, CONTROL of more than 1 NOTE at most MOMENTARY", (G409,), CONTROLLED_T,
          Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,), conditions=(inzone(ROBOT, ZoneTest.NOT_IN, (own(SOURCE_ZONE),)),),
          when=TELE, consequences=(tier(give(PEN_FOUL, Times.PER_ITEM_OVER_LIMIT), if_any=(Trigger.LONGER_THAN_MOMENTARY,)),
                                   G409_YELLOW)),
    limit("limit.g409-frequent", "greater-than-MOMENTARY CONTROL of 2 or more NOTES at most twice in a MATCH", (G409,),
          CONTROLS_2_LONG, Measure.OCCURRENCES, most=Count(2), per=(Per.EACH_ROBOT,), when=TELE,
          consequences=(tier(give(PEN_YELLOW)),)))
V_G409 = ("STATED", "Violation: FOUL per additional NOTE, plus YELLOW CARD if excessive.")
S("st.g409-a-1", "G409", qt("G409", "In TELEOP, a ROBOT may neither A. leave its SOURCE ZONE with CONTROL of more than 1 NOTE nor"),
  "MUST", CONTROLLED_T, "CONTROL", item="A", measure="COUNT", number=num(None, "1", "items"),
  conditions=[("STATE", "leave its SOURCE ZONE")], consequence=V_G409, when=["period.teleop"], rows=[LIM_G409[0], LEAVING_SZ])
S("st.g409-b-1", "G409", qt("G409", "B. have greater-than-MOMENTARY CONTROL of more than 1 NOTE, either directly or transitively through other objects, while outside their SOURCE ZONE."),
  "MUST", CONTROLLED_T, "CONTROL", item="B", measure="COUNT", number=num(None, "1", "items"),
  conditions=[("PLACE", "while outside their SOURCE ZONE")], consequence=V_G409, when=["period.teleop"], rows=[LIM_G409[1]])
S("st.g409-2", "G409", qt("G409", "Excessive violations of CONTROL limits include, but are not limited to, simultaneous CONTROL of 3 or more NOTES"),
  "IS", CONTROLS_3, "excessive", measure="COUNT", number=num("3", None, "items"), rows=[CONTROLS_3, G409_YELLOW and LIM_G409[0]])
S("st.g409-3", "G409", qt("G409", "or frequent, greater-than-MOMENTARY CONTROL (i.e. more than twice in a MATCH) of 2 or more NOTES."),
  "MUST", CONTROLS_2_LONG, "CONTROL", measure="OCCURRENCES", number=num(None, "2", "items"),
  consequence=("STATED", "plus YELLOW CARD if excessive."), when=["period.teleop"],
  rows=[LIM_G409[2], CONTROLS_2, CONTROLS_2_LONG])
# READING: G409-B "greater-than-MOMENTARY": the FOUL tier holds only LONGER_THAN_MOMENTARY; the box's "more than twice"
# counts occurrences that lasted longer than momentary (a state with a DURATION condition, OCCURRENCES most 2).

GP_DAMAGED = ach("ach.game-piece-damaged", "GAME PIECE damaged", (G410,), Actor.PIECE, obs(Nature.EVENT, involves=(NOTE, HIGH_NOTE)))
G410_COST = (tier(give(PEN_WARNING)), tier(give(PEN_TECH), if_any=(Trigger.LATER_MATCH,)))
REQ_G410 = (req("req.g410-robot", "ROBOT damaging a GAME PIECE", (G410,), ROBOT, Must.MUST_NOT,
                demands=(Causes(change=anyc(GP_DAMAGED), within=(), prevents=False),), when=MATCH,
                consequences=G410_COST + (tier(give(PEN_DISABLED), if_any=(Trigger.OTHER_STATED,),
                                               stated="the Head REFEREE determines that further damage is likely to occur",
                                               combine=Combine.ADD),)),
            req("req.g410-human-player", "HUMAN PLAYER damaging a GAME PIECE", (G410,), HUMAN_PLAYER, Must.MUST_NOT,
                demands=(Causes(change=anyc(GP_DAMAGED), within=(), prevents=False),), when=MATCH, consequences=G410_COST))
V_G410 = ("STATED", "Violation: Verbal warning. TECH FOUL if REPEATED in any subsequent MATCHES during the event. If via a ROBOT and the Head REFEREE determines that further damage is likely to occur, DISABLED.")
S("st.g410-1", "G410", qt("G410", "Neither a ROBOT nor a HUMAN PLAYER may damage a GAME PIECE."), "MUST_NOT", ROBOT, "damage",
  demand=["EFFECT"], consequence=V_G410, when=[p.id for p in MATCH], rows=[REQ_G410[0], GP_DAMAGED])
S("st.g410-2", "G410", qt("G410", "Neither a ROBOT nor a HUMAN PLAYER may damage a GAME PIECE."), "MUST_NOT", HUMAN_PLAYER,
  "damage", demand=["EFFECT"], consequence=V_G410, when=[p.id for p in MATCH], rows=[REQ_G410[1]])
S("st.g410-3", "G410", qt("G410", "Corrective action (such as eliminating sharp edges, removing the damaging MECHANISM, and/or re-inspection) may be required before the ROBOT may compete in subsequent MATCHES."),
  "IS", ROBOT, "corrective action", scope="OUT_EVENT")
S("st.g410-4", "G410", qt("G410", "NOTES are expected to undergo a reasonable amount of wear and tear",
                          "Routinely gouging, tearing off pieces, or marking NOTES are violations of this rule."), "IS",
  GP_DAMAGED, "examples", rows=[GP_DAMAGED])
# READING: G410 "TECH FOUL if REPEATED in any subsequent MATCHES during the event": Trigger.LATER_MATCH, a cost named
# alone (REPLACE); "If via a ROBOT ... DISABLED" only on the robot's row (one row per actor).

CHUTE_INSIDE = zone("zone.chute-inside", "inside the CHUTE", (G411,), part_of=(OUTSIDE,), tape=Blank.NOT_APPLICABLE,
                    term=Blank.NOT_STATED)
AMP_INSIDE = zone("zone.amp-inside", "inside the AMP", (G411,), part_of=(OUTSIDE,), tape=Blank.NOT_APPLICABLE,
                  term=Blank.NOT_STATED)
BUMPER_SEGMENT = part("thing.bumper-segment", "BUMPER segment", (G411, R401), (BUMPERS,))
FRAME_CORNER = part("thing.frame-perimeter-corner", "corner of the FRAME PERIMETER", (G411, R401), (FRAME,))
SEG_DETACHED = ach("ach.bumper-segment-detached", "BUMPER segment completely detached", (G411,), Actor.PART,
                   obs(involves=(BUMPER_SEGMENT,), conditions=(touches(BUMPER_SEGMENT, (ROBOT,), touching=False),)))
CORNER_EXPOSED = ach("ach.frame-corner-exposed", "FRAME PERIMETER corner exposed", (G411, R401), Actor.PART,
                     obs(involves=(FRAME_CORNER,)))
ID_UNCLEAR = ach("ach.team-number-or-color-indeterminate", "team number or ALLIANCE color indeterminate", (G411,), Actor.PART,
                 obs(involves=(BUMPERS,)))
DIS = (tier(give(PEN_DISABLED)),)
V_G411 = ("STATED", "Violation: DISABLED.")
REQ_G411 = {
    "A": req("req.g411-a", "contact outside the FIELD", (G411,), ROBOT, Must.MUST_NOT,
             demands=(touches(ROBOT, (), within=(OUTSIDE,), excludes=(anyc(CHUTE_INSIDE), anyc(AMP_INSIDE)), via=(CONTROLLED,)),),
             when=MATCH, consequences=DIS),
    "Aa": req("req.g411-a-chute", "contact inside the CHUTE longer than MOMENTARY", (G411,), ROBOT, Must.MUST_NOT,
              demands=(touches(ROBOT, (), within=(anyc(CHUTE_INSIDE),), via=(CONTROLLED,)),), when=MATCH,
              allowance=(Allowance.MOMENTARY,), consequences=DIS),
    "Ab": req("req.g411-a-amp", "contact with a surface inside the AMP other than via a NOTE", (G411,), ROBOT, Must.MUST_NOT,
              demands=(touches(ROBOT, (), within=(anyc(AMP_INSIDE),)),), when=MATCH, consequences=DIS),
    "B": limit("limit.g411-b", "BUMPER segment completely detaches", (G411,), SEG_DETACHED, Measure.COUNT, most=Count(0),
               per=(Per.EACH_ROBOT,), when=MATCH, consequences=DIS),
    "C": limit("limit.g411-c", "corner of its FRAME PERIMETER exposed", (G411,), CORNER_EXPOSED, Measure.COUNT, most=Count(0),
               per=(Per.EACH_ROBOT,), when=MATCH, consequences=DIS),
    "D": limit("limit.g411-d", "team number or ALLIANCE color indeterminate", (G411,), ID_UNCLEAR, Measure.COUNT,
               most=Count(0), per=(Per.EACH_ROBOT,), when=MATCH, consequences=DIS),
    "F": req("req.g411-f", "dangerous or unsafe operation or design", (G411,), ROBOT, Must.MUST_NOT, when=MATCH,
             consequences=DIS)}
BZ_TOP, BZ_BOTTOM = inch(Fraction(15, 2)), inch(0)


def bumper_zone_pair(i, srcs, when, consequences, label):
    return (limit(f"{i}-top", f"{label}: top", srcs, BUMPERS, Measure.TOP_ABOVE, most=BZ_TOP, reference=Datum.FLAT_FLOOR,
                  when=when, consequences=consequences),
            limit(f"{i}-bottom", f"{label}: bottom", srcs, BUMPERS, Measure.BOTTOM_ABOVE, least=BZ_BOTTOM,
                  reference=Datum.FLAT_FLOOR, when=when, consequences=consequences))


LIM_G411_E = bumper_zone_pair("limit.g411-e", (G411, R402), MATCH,
                              (tier(give(PEN_DISABLED), if_any=(Trigger.REPEATED, Trigger.LONGER_THAN_MOMENTARY)),),
                              "BUMPERS leave the BUMPER ZONE repeatedly or longer than MOMENTARY")
# READING: G411-A: three rows: contact outside the FIELD (the CHUTE and AMP inside left out), contact inside the CHUTE
# excused only when MOMENTARY, and direct contact inside the AMP (contact via a NOTE is allowed: via empty). "The ROBOT
# or anything it CONTROLS": via the NOTES it CONTROLS. B-D forbid part states (COUNT most 0); E is R402's zone pair
# (BUMPERS fit inside the 7½ in. zone) with its only tier REPEATED or LONGER_THAN_MOMENTARY; F is judged.
_g411 = (("A", "the ROBOT or anything it CONTROLS, e.g. a NOTE, contacts anything outside the FIELD except for either of the following:",
          ["CONTACT"], [REQ_G411["A"], OUTSIDE, CHUTE_INSIDE, AMP_INSIDE]),
         ("A", "MOMENTARY contact inside the CHUTE and", ["CONTACT"], [REQ_G411["Aa"]]),
         ("A", "contact with a surface inside the AMP via a NOTE", ["CONTACT"], [REQ_G411["Ab"]]),
         ("B", "its BUMPERS fail such that a segment completely detaches,", None, [REQ_G411["B"], BUMPER_SEGMENT, SEG_DETACHED]),
         ("C", "a corner (as defined in R401) of its FRAME PERIMETER is exposed,", None, [REQ_G411["C"], FRAME_CORNER, CORNER_EXPOSED]),
         ("D", "its team number or ALLIANCE color are indeterminate,", None, [REQ_G411["D"], ID_UNCLEAR]),
         ("E", "its BUMPERS leave the BUMPER ZONE REPEATEDLY or for more than a MOMENTARY amount of time, or", None, list(LIM_G411_E)),
         ("F", "its operation or design is dangerous or unsafe.", JUDGED_, [REQ_G411["F"]]))
for _n, (_it, _q, _d, _rows) in enumerate(_g411, 1):
    _lim = _d is None
    S(f"st.g411-{_it.lower()}-{_n}", "G411", "A ROBOT may not pose an undue hazard to a human, an ARENA element, or another ROBOT in the following ways: ... " + _q,
      "MUST" if _lim else "MUST_NOT", _rows[0].subject if _lim else ROBOT, "pose a hazard", item=_it,
      measure=("COUNT" if _it != "E" else "TOP_ABOVE") if _lim else "",
      number=(num(None, "0", "items") if _it != "E" else num(None, "15/2", "in")) if _lim else None, demand=_d or (),
      exceptions=[("EXCUSED", "MOMENTARY")] if _n == 2 else [], consequence=V_G411, when=[p.id for p in MATCH], rows=_rows)
S("st.g411-9", "G411", qt("G411", "Examples of dangerous operation or designs that likely pose undue hazards include",
                          "D. ROBOTS that consistently extend outside the FIELD."), "IS", REQ_G411["F"], "examples",
  rows=[REQ_G411["F"]])

LIM_G412 = bumper_zone_pair("limit.g412", (G412, R402), MATCH, _one(PEN_FOUL), "BUMPERS in the BUMPER ZONE")
S("st.g412-1", "G412", qt("G412", "BUMPERS must be in the BUMPER ZONE (see R402)."), "MUST", BUMPERS, "be in", measure="TOP_ABOVE",
  number=num(None, "15/2", "in"), consequence=("STATED", "Violation: FOUL."), when=[p.id for p in MATCH], rows=list(LIM_G412))

G413_COST = (tier(give(PEN_FOUL)), tier(give(PEN_TECH), if_any=(Trigger.GAINS_ADVANTAGE,)))
G413_EXCUSE = (Excuse(all_of=(Allowance.DAMAGE, Allowance.NO_ADVANTAGE)),)
# READING (amended): G413-A "its height, as measured when it's resting normally on a flat floor": the robot's HEIGHT
# (Measure.HEIGHT is measured as if resting normally on a flat floor), one form; no reference surface.
LIM_G413 = (limit("limit.g413-a", "height at most 4 ft as if resting on a flat floor", (G413,), ROBOT, Measure.HEIGHT,
                  most=ft(4), when=MATCH, allowance=G413_EXCUSE, consequences=G413_COST),
            limit("limit.g413-b", "extend at most 1 ft from its FRAME PERIMETER", (G413,), ROBOT, Measure.EXTENSION,
                  most=ft(1), reference=own(FRAME), when=MATCH, allowance=G413_EXCUSE, consequences=G413_COST))
V_G413 = ("STATED", "Violation: FOUL, or TECH FOUL if the over-expansion is used for strategic benefit, including if it impedes or enables a scoring action.")
S("st.g413-a-1", "G413", qt("G413", "A. its height, as measured when it’s resting normally on a flat floor, may not exceed 4 ft. (~122 cm) or"),
  "MUST", ROBOT, "be tall", item="A", measure="HEIGHT", number=num(None, "48", "in"),
  exceptions=[("EXCUSED", "due to damage and not used for strategic benefit")], consequence=V_G413,
  when=[p.id for p in MATCH], rows=[LIM_G413[0]])
S("st.g413-b-1", "G413", qt("G413", "B. it may not extend more than 1 ft. (~30 cm) from its FRAME PERIMETER."), "MUST", ROBOT,
  "extend", item="B", measure="EXTENSION", number=num(None, "12", "in"),
  exceptions=[("EXCUSED", "due to damage and not used for strategic benefit")], consequence=V_G413,
  when=[p.id for p in MATCH], rows=[LIM_G413[1]])
S("st.g413-2", "G413", qt("G413", "Height is intended to be measured as if the ROBOT is resting on a flat floor",
                          "ROBOTS B, C, and D do not violate this rule."), "IS", LIM_G413[0], "measured", rows=list(LIM_G413))
S("st.g413-3", "G413", qt("G413", "The intent of this rule is to prevent piling a punitive response to a ROBOT",
                          "A TECH FOUL is issued."), "IS", LIM_G413[1], "examples", rows=list(LIM_G413))

NOTE_INTO_WING = ach("ach.note-travels-into-wing", "NOTE travels into or through its WING", (G414,), Actor.PIECE,
                     obs(Nature.EVENT, involves=(NOTE,), conditions=(inzone(NOTE, ZoneTest.PARTLY_IN, (own(WING),)),)))
REQ_G414 = req("req.g414", "no full-court shots", (G414,), ROBOT, Must.MUST_NOT,
               conditions=(inzone(BUMPERS, ZoneTest.PARTLY_IN, (opp(WING),)),),
               demands=(Causes(change=NOTE_INTO_WING, within=(), prevents=False),), when=MATCH,
               consequences=(tier(give(PEN_FOUL)), tier(give(PEN_TECH), if_any=(Trigger.REPEATED,), combine=Combine.ADD)))
S("st.g414-1", "G414", qt("G414", "A ROBOT with any part of its BUMPERS in their opponent’s WING may not cause a NOTE to travel into or through their WING."),
  "MUST_NOT", ROBOT, "cause", demand=["EFFECT"], conditions=[("PLACE", "any part of its BUMPERS in their opponent’s WING")],
  consequence=("STATED", "Violation: FOUL, plus TECH FOUL if REPEATED."), when=[p.id for p in MATCH],
  rows=[REQ_G414, NOTE_INTO_WING])
# READING: G414 has no time printed beyond the section's ("once a MATCH begins"); Figure 7-5 shows it in TELEOP. The
# rows hold the section's time (every phase).

G415_COST = (tier(give(PEN_TECH)),
             tier(give(PEN_YELLOW), if_any=(Trigger.REPEATED, Trigger.LONGER_THAN_MOMENTARY, Trigger.LATER_OFFENSE),
                  combine=Combine.ADD),
             tier(give(PEN_DISABLED), if_any=(Trigger.OTHER_STATED,), stated="the Head REFEREE infers that damage is likely",
                  combine=Combine.ADD))
V_G415 = ("STATED", "Violation: TECH FOUL, plus YELLOW CARD if REPEATED, longer than MOMENTARY, or for any subsequent damage during the MATCH or event. If the Head REFEREE infers that damage is likely, DISABLED.")
_arena_contact = touches(ROBOT, (ARENA,), excludes=(anyc(CHAINS),))
REQ_G415 = {"damage": req("req.g415-damage", "ROBOT damaging an ARENA element", (G415,), ROBOT, Must.MUST_NOT,
                          demands=(Causes(change=ARENA_DAMAGED, within=(), prevents=False),), when=MATCH, consequences=G415_COST)}
for _it, _act in (("a", "grabbing"), ("b", "grasping"), ("c", "attaching to"), ("d", "becoming entangled with")):
    REQ_G415[_it] = req(f"req.g415-{_it}", f"{_act} an ARENA element", (G415,), ROBOT, Must.MUST_NOT,
                        conditions=(_arena_contact,), when=MATCH, consequences=G415_COST)
REQ_G415["e"] = req("req.g415-e", "suspending from an ARENA element", (G415,), ROBOT, Must.MUST_NOT,
                    demands=(touches(ROBOT, (ARENA,), excludes=(anyc(CHAINS),), support=Support.HANGING),), when=MATCH,
                    consequences=G415_COST)
S("st.g415-1", "G415", qt("G415", "With the exception of GAME PIECES, addressed by G410, a ROBOT may not damage an ARENA element."),
  "MUST_NOT", ROBOT, "damage", demand=["EFFECT"], exceptions=[("LEFT_OUT", "GAME PIECES")], consequence=V_G415,
  when=[p.id for p in MATCH], rows=[REQ_G415["damage"]], object=[ARENA_DAMAGED])
_lead415 = "A ROBOT is prohibited from the following interactions with an ARENA element, except chain (see G416) and a GAME PIECE (see Section 7.4.2 GAME PIECES)."
for _it, _w in (("a", "A. grabbing,"), ("b", "B. grasping,"),
                ("c", "C. attaching to (including the use of a vacuum or hook fastener to anchor to the FIELD carpet),"),
                ("d", "D. becoming entangled with, and"), ("e", "E. suspending from.")):
    S(f"st.g415-{_it}-1", "G415", f"{_lead415} ... {_w[3:]}", "MUST_NOT", ROBOT, _w[3:].split(" (")[0].rstrip(",. and"),
      item=_it.upper(), demand=["SUPPORT"] if _it == "e" else JUDGED_,
      conditions=[] if _it == "e" else [("CONTACT", "an ARENA element")],
      exceptions=[("LEFT_OUT", "chain"), ("LEFT_OUT", "a GAME PIECE")], consequence=V_G415, when=[p.id for p in MATCH],
      rows=[REQ_G415[_it]])
S("st.g415-2", "G415", qt("G415", "Corrective action (such as eliminating sharp edges, removing the damaging MECHANISM, and/or re-inspection) may be required before the ROBOT will be allowed to compete in subsequent MATCHES."),
  "IS", ROBOT, "corrective action", scope="OUT_EVENT")

CHAIN_SHORTENED = ach("ach.chain-working-length-reduced", "working length of a chain reduced", (G416,), Actor.ELEMENT,
                      obs(Nature.EVENT, involves=(CHAINS,)))
REQ_G416 = req("req.g416", "reducing the working length of chain", (G416,), ROBOT, Must.MUST_NOT,
               demands=(Causes(change=anyc(CHAIN_SHORTENED), within=(), prevents=False),), when=MATCH,
               allowance=(Excuse(all_of=(Allowance.UNINTENDED, Allowance.INCONSEQUENTIAL)),),
               consequences=(tier(give(PEN_TECH), give(PEN_TECH)),))
S("st.g416-1", "G416", qt("G416", "A ROBOT may not reduce the working length of chain."), "MUST_NOT", ROBOT, "reduce",
  demand=["EFFECT"], consequence=("STATED", "Violation: 2 TECH FOULS and, at the discretion of the Head REFEREE, must be re-inspected."),
  when=[p.id for p in MATCH], rows=[REQ_G416, CHAIN_SHORTENED])
S("st.g416-2", "G416", qt("G416", "Incidental actions such as minor twisting due to ROBOT imbalance or ROBOT-to-ROBOT interaction are not considered violations of this rule."),
  "IS", REQ_G416, "not a violation", exceptions=[("EXCUSED", "Incidental actions such as minor twisting")], rows=[REQ_G416])
S("st.g416-3", "G416", qt("G416", "The intent of this rule is to present the chain as a dynamic version of a rigid bar",
                          "as illustrated in Figure 7-6."), "IS", CHAIN_SHORTENED, "examples", rows=[CHAIN_SHORTENED])
S("st.g416-4", "G416", "at the discretion of the Head REFEREE, must be re-inspected.", "IS", ROBOT, "re-inspected",
  scope="OUT_EVENT")
# READING: G416 "Incidental actions such as minor twisting" excuse breaks both unintended and inconsequential (one Excuse).

# --- 7.4.4 Opponent interaction
REQ_G417 = req("req.g417", "initiating contact inside an opponent's FRAME PERIMETER with a COMPONENT outside its own",
               (G417,), ROBOT, Must.MUST_NOT,
               conditions=(touches(ROBOT_LESS_BUMPERS, (opp(ROBOT),), within=(opp(FRAME_PROJECTION),)),), when=MATCH,
               consequences=_one(PEN_FOUL))
S("st.g417-1", "G417", qt("G417", "A ROBOT may not use a COMPONENT outside its FRAME PERIMETER (except its BUMPERS) to initiate contact with an opponent ROBOT inside the vertical projection of that opponent ROBOT’S FRAME PERIMETER."),
  "MUST_NOT", ROBOT, "initiate contact", demand=JUDGED_,
  conditions=[("CONTACT", "an opponent ROBOT inside the vertical projection of that opponent ROBOT’S FRAME PERIMETER")],
  exceptions=[("LEFT_OUT", "except its BUMPERS")], consequence=("STATED", "Violation: FOUL."), when=[p.id for p in MATCH],
  rows=[REQ_G417], object=[FRAME_PROJECTION, ROBOT_LESS_BUMPERS])
S("st.g417-2", "G417", qt("G417", "For the purposes of this rule, “initiate contact” requires movement towards an opponent ROBOT.",
                          "In a collision, it’s possible for both ROBOTS to initiate contact."), "IS", REQ_G417, "initiate",
  rows=[REQ_G417])
# READING: G417 "a COMPONENT outside its FRAME PERIMETER (except its BUMPERS)": the ROBOT less its BUMPERS, touching
# inside the opponent's FRAME PERIMETER projection (a part there is necessarily outside its own); "initiate" judged.

IMPAIRED = ach("ach.robot-damaged-or-impaired", "ROBOT damaged or functionally impaired", (G418,), Actor.ROBOT,
               obs(Nature.EVENT))
TIPPED = ach("ach.robot-tipped-over", "ROBOT tipped over", (G418, G419), Actor.ROBOT, obs())
G418_COST = (tier(give(PEN_TECH), give(PEN_YELLOW)),
             tier(give(PEN_TECH), give(PEN_RED), if_any=(Trigger.OPPONENT_CANNOT_DRIVE,)))
V_G418 = ("STATED", "Violation: TECH FOUL and YELLOW CARD, or if opponent ROBOT is unable to drive, then TECH FOUL and RED CARD.")
REQ_G418 = (req("req.g418-a", "deliberately damaging or functionally impairing an opponent ROBOT", (G418,), ROBOT,
                Must.MUST_NOT, demands=(Causes(change=opp(IMPAIRED), within=(), prevents=False),), when=MATCH,
                allowance=(Allowance.UNINTENDED,), consequences=G418_COST),
            req("req.g418-b", "damaging or impairing an opponent by contact inside its FRAME PERIMETER", (G418,), ROBOT,
                Must.MUST_NOT, demands=(Causes(change=opp(IMPAIRED), within=(), prevents=False),),
                conditions=(touches(ROBOT, (opp(ROBOT),), via=(CONTROLLED,), within=(opp(FRAME_PROJECTION),)),
                            touches(ROBOT, (opp(TIPPED),), touching=False)), when=MATCH, consequences=G418_COST))
S("st.g418-a-1", "G418", qt("G418", "A ROBOT may not damage or functionally impair an opponent ROBOT in either of the following ways: A. deliberately, as perceived by a REFEREE."),
  "MUST_NOT", ROBOT, "damage or functionally impair", item="A", demand=["EFFECT"], object=[f"{IMPAIRED.id}:OPPONENT"],
  exceptions=[("EXCUSED", "deliberately")], consequence=V_G418, when=[p.id for p in MATCH], rows=[REQ_G418[0], IMPAIRED])
S("st.g418-b-1", "G418", qt("G418", "B. regardless of intent, by initiating contact, either directly or transitively via a GAME PIECE CONTROLLED by the ROBOT, inside the vertical projection of an opponent ROBOT’S FRAME PERIMETER."),
  "MUST_NOT", ROBOT, "damage or functionally impair", item="B", demand=["EFFECT"],
  conditions=[("CONTACT", "initiating contact ... inside the vertical projection of an opponent ROBOT’S FRAME PERIMETER")],
  consequence=V_G418, when=[p.id for p in MATCH], rows=[REQ_G418[1]])
S("st.g418-2", "G418", qt("G418", "Damage or functional impairment because of contact with a tipped-over opponent ROBOT, which is not perceived by a REFEREE to be deliberate, is not a violation of this rule."),
  "IS", REQ_G418[1], "not a violation", rows=[REQ_G418[1], TIPPED])
S("st.g418-3", "G418", qt("G418", "Examples of violations of this rule include, but are not limited to:",
                          "or can only move extremely slowly, the ROBOT is considered unable to drive."), "IS", IMPAIRED,
  "examples", rows=[IMPAIRED, "Trigger.OPPONENT_CANNOT_DRIVE"])
G419_COST = (tier(give(PEN_TECH), give(PEN_YELLOW)),
             tier(give(PEN_TECH), give(PEN_RED), if_any=(Trigger.CONTINUOUS, Trigger.OPPONENT_CANNOT_DRIVE)))
V_G419 = ("STATED", "Violation: TECH FOUL and YELLOW CARD, or if CONTINUOUS or opponent ROBOT is unable to drive, then TECH FOUL and RED CARD.")
REQ_G419 = (req("req.g419-attach", "deliberately attaching to an opponent ROBOT", (G419,), ROBOT, Must.MUST_NOT,
                conditions=(touches(ROBOT, (opp(ROBOT),)),), when=MATCH, allowance=(Allowance.UNINTENDED,), consequences=G419_COST),
            req("req.g419-tip", "deliberately tipping an opponent ROBOT", (G419,), ROBOT, Must.MUST_NOT,
                demands=(Causes(change=opp(TIPPED), within=(), prevents=False),), when=MATCH,
                allowance=(Allowance.UNINTENDED,), consequences=G419_COST),
            req("req.g419-entangle", "deliberately entangling with an opponent ROBOT", (G419,), ROBOT, Must.MUST_NOT,
                conditions=(touches(ROBOT, (opp(ROBOT),)),), when=MATCH, allowance=(Allowance.UNINTENDED,), consequences=G419_COST))
for _n, (_w, _r, _d) in enumerate((("attach to", REQ_G419[0], JUDGED_), ("tip", REQ_G419[1], ["EFFECT"]),
                                   ("entangle with", REQ_G419[2], JUDGED_)), 1):
    S(f"st.g419-{_n}", "G419", qt("G419", "A ROBOT may not deliberately, as perceived by a REFEREE, attach to, tip, or entangle with an opponent ROBOT."),
      "MUST_NOT", ROBOT, _w, demand=_d, conditions=[("CONTACT", "an opponent ROBOT")] if _d == JUDGED_ else [],
      exceptions=[("EXCUSED", "deliberately")], consequence=V_G419, when=[p.id for p in MATCH], rows=[_r],
      object=[TIPPED] if _n == 2 else [])
S("st.g419-4", "G419", qt("G419", "Examples of violations of this rule include, but are not limited to:",
                          "is not a violation of this rule."), "IS", TIPPED, "examples", rows=[TIPPED])
EXCL_G417_419 = Exclusive(id="exclusive.g417-g419", label="G417, G418, and G419 are mutually exclusive", sources=(S7_4_4,),
                          rules=(REQ_G417, *REQ_G418, *REQ_G419))
S("st.7.4.4-1", "7.4.4", qt("7.4.4", "Note, G417, G418, and G419 are mutually exclusive.",
                            "results in the most punitive penalty, and only the most punitive penalty, being assessed."),
  "IS", EXCL_G417_419, "most punitive", rows=[EXCL_G417_419])

APART = ach("ach.pin-apart", "separated by at least 6 ft from each other", (G420,), Actor.ROBOT, obs(involves=(opp(ROBOT),)))
MOVED = ach("ach.pin-moved", "moved 6 ft from where the PIN initiated", (G420,), Actor.ROBOT, obs())
PIN_SIZES = (dim("dim.pin-apart", "6 ft apart", (G420,), APART, Measure.DISTANCE,
                 band(ft(6), least=ft(6), exactness=Exactness.EXACT), Tested.OTHER_ROBOT),
             dim("dim.pin-moved", "6 ft from where the PIN initiated", (G420,), MOVED, Measure.TRAVEL,
                 band(ft(6), least=ft(6), exactness=Exactness.EXACT)))
PIN = ach("ach.pin", "PIN", (G420, gloss("PIN")), Actor.ROBOT, obs(
    involves=(opp(ROBOT),),
    begun_by=(touches(ROBOT, (Tested.OTHER_ROBOT,), via=(NOTE, anyc(HIGH_NOTE), anyc(ROBOT))),),
    pauses=(Pause(on_any=(instate(APART),), resumed_by=(), mover=Tested.ACTOR, ends_after=Unbounded.UNBOUNDED,
                  ends_after_held=Duration(5)),
            Pause(on_any=(instate(MOVED), instate(MOVED, robot=Tested.OTHER_ROBOT)), resumed_by=(),
                  mover=Blank.NOT_APPLICABLE, ends_after=Unbounded.UNBOUNDED, ends_after_held=Duration(5))),
    ended_by=(instate(ThisState(side=Side.OPPONENT)),)))
LIM_G420 = limit("limit.g420", "PIN at most 5 seconds", (G420,), PIN, Measure.DURATION, most=Duration(5), when=MATCH,
                 consequences=(tier(give(PEN_FOUL), give(PEN_TECH, Every(interval=Duration(5)))),))
LIM_G212_PIN = limit("limit.g212-e", "PINNING in excess of 15 seconds", (G212, G420), PIN, Measure.DURATION, most=Duration(15),
                     when=MATCH, consequences=CARD_CHOICE)
# READING: G420 "transitive (such as against a FIELD element)": contact through NOTES or other ROBOTS (via); pinning
# against a FIELD element is still the pinner's own contact. Criterion A's pause resumes only by the PINNING ROBOT's
# move (mover ACTOR); B's when both are back (anyone's move); each ends the count once held more than 5 s
# (ends_after_held); C ends it for good. Worked cases: scratch/case_pin_*.json (all match the hand answers).
V_G420 = ("STATED", "Violation: FOUL, and for every 5 seconds in which the situation is not corrected, a TECH FOUL is assessed.")
S("st.g420-1", "G420", qt("G420", "A ROBOT may not PIN an opponent’s ROBOT for more than 5 seconds."), "MUST", PIN, "PIN",
  measure="DURATION", number=num(None, "5", "s"), consequence=V_G420, when=[p.id for p in MATCH], rows=[LIM_G420],
  object=[LIM_G212_PIN])
S("st.g420-2", "G420", qt("G420", "A ROBOT is PINNING if it is preventing the movement of an opponent ROBOT by contact, either direct or transitive (such as against a FIELD element)."),
  "IS", PIN, "PINNING", holds="WHILE", conditions=[("STARTS", "preventing the movement of an opponent ROBOT by contact")],
  rows=[PIN])
S("st.g420-a-1", "G420", qt("G420", "A. the ROBOTS have separated by at least 6 ft. (~183 cm) from each other for more than 5 seconds,"),
  "IS", APART, "separated", item="A", measure="DISTANCE", number=num("72", None, "in"), rows=[APART, PIN_SIZES[0]])
S("st.g420-b-1", "G420", qt("G420", "B. either ROBOT has moved 6 ft. from where the PIN initiated for more than 5 seconds, or"),
  "IS", MOVED, "moved", item="B", measure="TRAVEL", number=num("72", None, "in"), rows=[MOVED, PIN_SIZES[1]])
S("st.g420-c-1", "G420", qt("G420", "C. the PINNING ROBOT gets PINNED."), "IS", PIN, "ends", item="C",
  conditions=[("ENDS", "the PINNING ROBOT gets PINNED")], rows=[PIN])
S("st.g420-3", "G420", qt("G420", "For criteria A, the PIN count pauses once ROBOTS are separated by 6 ft. until either the PIN ends or the PINNING ROBOT moves back within 6 ft., at which point the PIN count is resumed."),
  "IS", PIN, "pauses", conditions=[("PAUSES", "once ROBOTS are separated by 6 ft."),
                                   ("RESUMES", "the PINNING ROBOT moves back within 6 ft.")], rows=[PIN])
S("st.g420-4", "G420", qt("G420", "For criteria B, the PIN count pauses once either ROBOT has moved 6ft from where the PIN initiated until the PIN ends or until both ROBOTS move back within 6ft., at which point the PIN count is resumed."),
  "IS", PIN, "pauses", conditions=[("PAUSES", "once either ROBOT has moved 6ft from where the PIN initiated"),
                                   ("RESUMES", "until both ROBOTS move back within 6ft.")], rows=[PIN])
S("st.g420-5", "G420", qt("G420", "A team’s desired direction of travel is not a consideration when determining if a ROBOT is PINNED."),
  "IS", PIN, "not a consideration", rows=[PIN])
S("st.g212-e-1", "G212", qt("G212", "E. PINNING in excess of 15 seconds,"), "MUST", PIN, "PIN", item="E", measure="DURATION",
  number=num(None, "15", "s"), consequence=("STATED", "Violation: YELLOW or RED CARD."), when=[p.id for p in MATCH],
  rows=[LIM_G212_PIN])
S("st.glossary-pin-1", "Glossary PIN", qt("Glossary PIN", "PIN an action by a ROBOT that is preventing the movement of an opponent ROBOT by contact, either direct or transitive (such as against a FIELD element)"),
  "IS", PIN, "is", rows=[PIN])

CLOSING_OFF = ach("ach.isolating-major-element", "isolating or closing off a major element of MATCH play with partners",
                  (G421,), Actor.ROBOT, obs())
REQ_G421 = req("req.g421", "2 or more ROBOTS working together isolating a major element", (G421,), ROBOT, Must.MUST_NOT,
               demands=(instate(CLOSING_OFF),), conditions=(measured(CLOSING_OFF, Measure.COUNT, least=Count(2),
                                                                     per=(Per.EACH_ALLIANCE,)),), when=MATCH,
               consequences=(tier(give(PEN_TECH), give(PEN_TECH, Every(interval=Duration(5)))),))
S("st.g421-1", "G421", qt("G421", "2 or more ROBOTS that appear to a REFEREE to be working together may not isolate or close off any major element of MATCH play."),
  "MUST_NOT", ROBOT, "isolate or close off", demand=["STATE"], conditions=[("AMOUNT", "2 or more ROBOTS")],
  consequence=("STATED", "Violation: TECH FOUL, and for every 5 seconds in which the situation is not corrected, a TECH FOUL is assessed."),
  when=[p.id for p in MATCH], rows=[REQ_G421, CLOSING_OFF])
S("st.g421-2", "G421", qt("G421", "Examples of violations of this rule include, but are not limited to:",
                          "is not a violation of this rule."), "IS", CLOSING_OFF, "examples", rows=[CLOSING_OFF])

ON_PODIUM = ach("ach.bumpers-contacting-podium", "BUMPERS in contact with its PODIUM", (G422,), Actor.ROBOT,
                obs(conditions=(touches(BUMPERS, (own(PODIUM),)),)))
REQ_G422 = req("req.g422", "PODIUM protection", (G422,), ROBOT, Must.MUST_NOT,
               demands=(touches(ROBOT, (opp(ON_PODIUM),), via=VIA_CTRL),), when=(BEFORE_LAST20,), consequences=_one(PEN_TECH))
S("st.g422-1", "G422", qt("G422", "Prior to the last 20 seconds of a MATCH, a ROBOT may not contact",
                          "an opponent ROBOT whose BUMPERS are in contact with their PODIUM."), "MUST_NOT", ROBOT, "contact",
  demand=["CONTACT"], consequence=("STATED", "Violation: TECH FOUL."), when=[BEFORE_LAST20.id],
  rows=[REQ_G422, ON_PODIUM, BEFORE_LAST20], object=[f"{ON_PODIUM.id}:OPPONENT", CONTROLLED, LAST20])
IN_OWN_SRC_AMP = ach("ach.bumpers-in-own-source-or-amp-zone", "BUMPERS in its own SOURCE ZONE or AMP ZONE", (G423,),
                     Actor.ROBOT, obs(conditions=(inzone(BUMPERS, ZoneTest.PARTLY_IN, (own(SOURCE_ZONE), own(AMP_ZONE))),)))
REQ_G423 = req("req.g423", "SOURCE/AMP ZONE protection", (G423,), ROBOT, Must.MUST_NOT,
               demands=(touches(ROBOT, (opp(ROBOT),), via=VIA_CTRL),),
               conditions=(AnyOf(cases=(inzone(BUMPERS, ZoneTest.PARTLY_IN, (opp(SOURCE_ZONE), opp(AMP_ZONE))),
                                        touches(ROBOT, (opp(IN_OWN_SRC_AMP),), via=VIA_CTRL))),),
               when=MATCH, consequences=_one(PEN_TECH))
S("st.g423-1", "G423", qt("G423", "A ROBOT may not contact (either directly or transitively through a GAME PIECE CONTROLLED by either ROBOT and regardless of who initiates contact) an opponent ROBOT if any part of either ROBOT’S BUMPERS are in the opponent’s SOURCE ZONE or AMP ZONE."),
  "MUST_NOT", ROBOT, "contact", demand=["CONTACT"],
  conditions=[("PLACE", "any part of its BUMPERS in the opponent’s SOURCE ZONE or AMP ZONE", "A"),
              ("CONTACT", "an opponent ROBOT whose BUMPERS are in its SOURCE ZONE or AMP ZONE", "B")],
  consequence=("STATED", "Violation: TECH FOUL."), when=[p.id for p in MATCH], rows=[REQ_G423, IN_OWN_SRC_AMP])
# READING: G423/G424 "either ROBOT'S BUMPERS": one AnyOf: the violator's BUMPERS in the opponent's zone, or contact with
# an opponent whose own BUMPERS are in its own zone (that robot's state, from its side, in Touches.things).
G424_COST = (tier(give(PEN_TECH), give(PEN_TECH)),
             tier(Deem(award=A_ENSEMBLE, whom=Whom.OPPONENT_ALLIANCE, among=Blank.NOT_APPLICABLE, at_violation=(),
                       regardless=False), combine=Combine.ADD))
V_G424 = ("STATED", "Violation: 2 TECH FOULS plus the opponent ALLIANCE is awarded the ENSEMBLE RP if a Qualification MATCH.")
REQ_G424 = (req("req.g424-a", "STAGE protection: opponent on its STAGE, off the carpet", (G424,), ROBOT, Must.MUST_NOT,
                demands=(touches(ROBOT, (opp(ON_STAGE_OFF_CARPET),), via=VIA_CTRL),), when=MATCH, consequences=G424_COST),
            req("req.g424-b", "STAGE protection: BUMPERS in the opponent's STAGE ZONE in the last 20 seconds", (G424,), ROBOT,
                Must.MUST_NOT, demands=(touches(ROBOT, (opp(ROBOT),), via=VIA_CTRL),), when=(LAST20,),
                conditions=(AnyOf(cases=(instate(IN_OPP_STAGE_ZONE),
                                         touches(ROBOT, (opp(IN_OWN_STAGE_ZONE),), via=VIA_CTRL))),),
                consequences=G424_COST))
S("st.g424-a-1", "G424", qt("G424", "A ROBOT may not contact (either directly or transitively through a GAME PIECE CONTROLLED by either ROBOT and regardless of who initiates contact) an opponent ROBOT if either of the following criteria are met:") +
  " ... " + qt("G424", "A. the opponent ROBOT has any part of its BUMPERS in its STAGE ZONE and it is not in contact with the carpet or"),
  "MUST_NOT", ROBOT, "contact", item="A", demand=["CONTACT"], consequence=V_G424, when=[p.id for p in MATCH],
  rows=[REQ_G424[0]], object=[f"{ON_STAGE_OFF_CARPET.id}:OPPONENT", CONTACTED_A, CONTACTED_B, AWARDED_G424,
                               ROBOT_AWARDED_G424])
S("st.g424-b-1", "G424", qt("G424", "B. any part of either ROBOT’S BUMPERS are in the opponent’s STAGE ZONE during the last 20 seconds of the MATCH."),
  "MUST_NOT", ROBOT, "contact", item="B", demand=["CONTACT"],
  conditions=[("STATE", "its BUMPERS in the opponent’s STAGE ZONE", "A"),
              ("CONTACT", "an opponent whose BUMPERS are in its STAGE ZONE", "B")],
  consequence=V_G424, when=[LAST20.id], rows=[REQ_G424[1]], object=[IN_OPP_STAGE_ZONE, IN_OWN_STAGE_ZONE])
S("st.g424-2", "G424", qt("G424", "Violation: 2 TECH FOULS plus the opponent ALLIANCE is awarded the ENSEMBLE RP if a Qualification MATCH."),
  "IS", REQ_G424[0], "awarded", rows=list(REQ_G424), object=[A_ENSEMBLE])
# READING: G424's ENSEMBLE Deem applies "if a Qualification MATCH": the ENSEMBLE award exists only in Qualification
# MATCHES (levels QUAL), so in Playoffs the Deem gives nothing; regardless False (G408's Cancel, if any, applies).

# --- 7.4.5 Human
# READING (amended, WP4): "in front of their COACH LINE" (G425-D) and "a HUMAN PLAYER in front of the COACH LINE"
# (G430): no passage says whether the COACH LINE's own tape is in front of it: tape NOT_STATED.
FRONT_OF_COACH_LINE = zone("zone.front-of-coach-line", "in front of the COACH LINE", (G425, G430), part_of=(ALLIANCE_AREA,),
                           tape=Blank.NOT_STATED, term=Blank.NOT_STATED)
STARTED_AA = ach("ach.started-in-alliance-area", "started the MATCH in the ALLIANCE AREA", (G425,), Actor.PERSON,
                 obs(decided_at=Instant(0), conditions=(inzone(DRIVE_TEAM, ZoneTest.ENTIRELY_IN, (own(ALLIANCE_AREA),)),)))
STARTED_SA = ach("ach.started-in-source-area", "started the MATCH in the SOURCE AREA", (G425,), Actor.PERSON,
                 obs(decided_at=Instant(0), conditions=(inzone(DRIVE_TEAM, ZoneTest.ENTIRELY_IN, (own(SOURCE_AREA),)),)))
HP_PARTLY_OUT = ach("ach.human-player-partially-outside", "HUMAN PLAYER partially outside the ALLIANCE or SOURCE AREA, not in the opponent's",
                    (G425,), Actor.PERSON, obs(conditions=(
                        inzone(HUMAN_PLAYER, ZoneTest.PARTLY_IN, (own(ALLIANCE_AREA), own(SOURCE_AREA))),
                        inzone(HUMAN_PLAYER, ZoneTest.NOT_IN, (opp(ALLIANCE_AREA), opp(SOURCE_AREA))))))
G425_ALLOW = (Allowance.SAFETY, Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL)))
V_G425 = ("STATED", "Violation: FOUL")


def _g425(i, label, who, demand, cond=()):
    return req(i, label, (G425,), who, Must.MUST_NOT, demands=(demand,), conditions=cond, when=MATCH, allowance=G425_ALLOW,
               consequences=_one(PEN_FOUL))


REQ_G425 = {
    "A1": _g425("req.g425-a-alliance-area", "DRIVER who started in the ALLIANCE AREA: no contact outside it", DRIVER,
                touches(DRIVER, (), excludes=(own(ALLIANCE_AREA),)), (instate(STARTED_AA),)),
    "A2": _g425("req.g425-a-source-area", "DRIVER who started in the SOURCE AREA: no contact outside it", DRIVER,
                touches(DRIVER, (), excludes=(own(SOURCE_AREA),)), (instate(STARTED_SA),)),
    "C1": _g425("req.g425-c-alliance-area", "HUMAN PLAYER who started in the ALLIANCE AREA: no contact outside it", HUMAN_PLAYER,
                touches(HUMAN_PLAYER, (), excludes=(own(ALLIANCE_AREA),)), (instate(STARTED_AA), instate(HP_PARTLY_OUT, False))),
    "C2": _g425("req.g425-c-source-area", "HUMAN PLAYER who started in the SOURCE AREA: no contact outside it", HUMAN_PLAYER,
                touches(HUMAN_PLAYER, (), excludes=(own(SOURCE_AREA),)), (instate(STARTED_SA), instate(HP_PARTLY_OUT, False))),
    "D1": _g425("req.g425-d-outside", "COACH: no contact outside the ALLIANCE AREA", COACH,
                touches(COACH, (), excludes=(own(ALLIANCE_AREA),))),
    "D2": _g425("req.g425-d-coach-line", "COACH: no contact in front of the COACH LINE", COACH,
                touches(COACH, (), within=(own(FRONT_OF_COACH_LINE),))),
    "E": _g425("req.g425-e", "TECHNICIAN: no contact outside the designated area", TECHNICIAN,
               touches(TECHNICIAN, (), excludes=(TECH_AREA,)))}
REQ_G425["B"] = req("req.g425-b", "DRIVER uses the OPERATOR CONSOLE in the DRIVER STATION to which they are assigned", (G425,),
                    DRIVER, Must.MUST, involves=(own(OPERATOR_CONSOLE), own(DRIVER_STATION)), when=MATCH,
                    allowance=G425_ALLOW, consequences=_one(PEN_FOUL))
# READING: G425 "the area in which they started the MATCH": a state fixed at 0 s per area, one row per area. The HUMAN
# PLAYER exception ("partially outside ... but not in the opponent ALLIANCE or SOURCE AREA") is that person's own
# situation: a state held False in the HUMAN PLAYER rows. D "outside the ALLIANCE AREA or in front of their COACH LINE":
# two places, two rows. B "use" is judged. The exceptions are SAFETY and one Excuse (inadvertent, MOMENTARY and
# inconsequential).
_g425s = (("A", "a DRIVER may not contact anything outside the area in which they started the MATCH (i.e. the ALLIANCE AREA or SOURCE AREA),",
           DRIVER, ["CONTACT"], [REQ_G425["A1"], REQ_G425["A2"], STARTED_AA, STARTED_SA]),
          ("B", "a DRIVER must use the OPERATOR CONSOLE in the DRIVER STATION to which they are assigned, as indicated on the team sign,",
           DRIVER, JUDGED_, [REQ_G425["B"]]),
          ("C", "a HUMAN PLAYER may not contact anything outside the area in which they started the MATCH (i.e. the ALLIANCE AREA or SOURCE AREA),",
           HUMAN_PLAYER, ["CONTACT"], [REQ_G425["C1"], REQ_G425["C2"], HP_PARTLY_OUT]),
          ("D", "a COACH may not contact anything outside the ALLIANCE AREA or in front of their COACH LINE, and", COACH,
           ["CONTACT"], [REQ_G425["D1"], REQ_G425["D2"], FRONT_OF_COACH_LINE]),
          ("E", "a TECHNICIAN may not contact anything outside their designated area.", TECHNICIAN, ["CONTACT"],
           [REQ_G425["E"], TECH_AREA]))
for _it, _q, _who, _d, _rows in _g425s:
    S(f"st.g425-{_it.lower()}-1", "G425", qt("G425", _q), "MUST" if _it == "B" else "MUST_NOT", _who,
      "use" if _it == "B" else "contact", item=_it, demand=_d,
      exceptions=[("EXCUSED", "in cases concerning safety"), ("EXCUSED", "inadvertent, MOMENTARY, and inconsequential")] +
      ([("ELSEWHERE", "a HUMAN PLAYER partially outside the ALLIANCE or SOURCE AREA")] if _it == "C" else []),
      conditions=[("STATE", "the area in which they started the MATCH")] if _it in "AC" else [],
      consequence=V_G425, when=[p.id for p in MATCH], rows=_rows)
S("st.g425-2", "G425", qt("G425", "Exceptions are granted for a HUMAN PLAYER partially outside the ALLIANCE or SOURCE AREA",
                          "in cases concerning safety, and for actions that are inadvertent, MOMENTARY, and inconsequential."),
  "IS", HP_PARTLY_OUT, "excepted", holds="WHILE", conditions=[("PLACE", "partially outside the ALLIANCE or SOURCE AREA"),
                                                              ("PLACE", "not in the opponent ALLIANCE or SOURCE AREA")],
  rows=[HP_PARTLY_OUT])
S("st.g425-3", "G425", qt("G425", "An intent of item B is to prevent unsafe situations",
                          "is likely violating this rule."), "IS", REQ_G425["B"], "guideline", rows=[REQ_G425["B"]])

COACH_STOP = ach("ach.coach-activating-stop", "COACH activating their E-Stop or A-Stop", (G426,), Actor.PERSON,
                 obs(conditions=(touches(COACH, (own(E_STOP), own(A_STOP))),)))
REQ_G426 = req("req.g426", "operated only by the DRIVERS and HUMAN PLAYERS of that team", (G426,), ROBOT, Must.ONLY_THESE,
               among=(TEAM_MEMBER,), involves=(own(DRIVER), own(HUMAN_PLAYER), own(COACH_STOP)), when=MATCH,
               consequences=(tier(give(PEN_TECH)), tier(give(PEN_RED), if_any=(Trigger.LONGER_THAN_MOMENTARY,),
                                                         combine=Combine.ADD)))
S("st.g426-1", "G426", qt("G426", "A ROBOT shall be operated only by the DRIVERS and/or HUMAN PLAYERS of that team.",
                          "A COACH activating their E-Stop or A-Stop is the exception to this rule."), "ONLY_THESE", ROBOT,
  "be operated", among=[TEAM_MEMBER.id], object=[f"{DRIVER.id}:OWN", f"{HUMAN_PLAYER.id}:OWN"],
  consequence=("STATED", "Violation: TECH FOUL, plus RED CARD if greater-than-MOMENTARY."), when=[p.id for p in MATCH],
  rows=[REQ_G426, COACH_STOP])
S("st.g426-2", "G426", qt("G426", "Exceptions may be made before a MATCH for major conflicts"), "IS", ROBOT, "exception",
  scope="OUT_EVENT")
REQ_G427 = req("req.g427", "DRIVE TEAM member extending into the CHUTE", (G427,), DRIVE_TEAM, Must.MUST_NOT,
               demands=(inzone(DRIVE_TEAM, ZoneTest.PARTLY_IN, (anyc(CHUTE_INSIDE),)),), when=MATCH, consequences=_one(PEN_FOUL))
S("st.g427-1", "G427", qt("G427", "A DRIVE TEAM member may not extend into the CHUTE."), "MUST_NOT", DRIVE_TEAM, "extend into",
  demand=["PLACE"], consequence=("STATED", "Violation: FOUL."), when=[p.id for p in MATCH], rows=[REQ_G427],
  object=[CHUTE_INSIDE])
REQ_G428 = req("req.g428", "DRIVE TEAM member using a GAME PIECE to ease or amplify a challenge", (G428,), DRIVE_TEAM,
               Must.MUST_NOT, conditions=(touches(DRIVE_TEAM, GAME_PIECES),), when=MATCH, allowance=(Allowance.UNINTENDED,),
               consequences=_one(PEN_TECH))
S("st.g428-1", "G428", qt("G428", "A DRIVE TEAM member may not deliberately use a GAME PIECE in an attempt to ease or amplify a challenge associated with a FIELD element."),
  "MUST_NOT", DRIVE_TEAM, "use", demand=JUDGED_, conditions=[("CONTACT", "a GAME PIECE")], exceptions=[("EXCUSED", "deliberately")],
  consequence=("STATED", "Violation: TECH FOUL."), when=[p.id for p in MATCH], rows=[REQ_G428])
S("st.g428-2", "G428", qt("G428", "An example of a violation of this rule is if a HUMAN PLAYER uses a HIGH NOTE to disrupt an opponent ROBOT."),
  "IS", REQ_G428, "example", rows=[REQ_G428])
RT_SOURCE = Route(id="route.note-through-source", label="NOTE introduced to the FIELD through the SOURCE", sources=(G429, S5_4),
                  pieces=(NOTE,), from_place=own(SOURCE_AREA), to_place=FIELD_VOLUME, through=(own(CHUTE), own(SOURCE_OPENING)),
                  moved_by=HUMAN_PLAYER, during=MATCH, takes=Blank.NOT_STATED)
REQ_G429 = req("req.g429", "NOTES introduced only through the SOURCE", (G429,), DRIVE_TEAM, Must.ONLY_THESE, among=(NOTE,),
               involves=(RT_SOURCE,), when=MATCH, consequences=_one(PEN_TECH))
S("st.g429-1", "G429", qt("G429", "A NOTE may only be introduced to the FIELD through the SOURCE."), "ONLY_THESE", DRIVE_TEAM,
  "introduce", among=[NOTE.id], consequence=("STATED", "Violation: TECH FOUL."), when=[p.id for p in MATCH],
  rows=[REQ_G429, RT_SOURCE])
RT_HIGH = Route(id="route.high-note-in-last-20", label="HIGH NOTE entered on to the FIELD from in front of the COACH LINE",
                sources=(G430,), pieces=(HIGH_NOTE,), from_place=own(FRONT_OF_COACH_LINE), to_place=FIELD_VOLUME, through=(),
                moved_by=HUMAN_PLAYER, during=(LAST20,), takes=Blank.NOT_STATED)
REQ_G430 = req("req.g430", "HIGH NOTES entered only in the last 20 seconds by a HUMAN PLAYER in front of the COACH LINE",
               (G430,), DRIVE_TEAM, Must.ONLY_THESE, among=(HIGH_NOTE,), involves=(RT_HIGH,), when=MATCH,
               consequences=_one(PEN_FOUL))
S("st.g430-1", "G430", qt("G430", "A HIGH NOTE may only be entered on to the FIELD during the last 20 seconds of the MATCH by a HUMAN PLAYER in front of the COACH LINE."),
  "ONLY_THESE", DRIVE_TEAM, "enter", among=[HIGH_NOTE.id], consequence=("STATED", "Violation: FOUL."),
  when=[p.id for p in MATCH], rows=[REQ_G430, RT_HIGH], object=[LAST20, FRONT_OF_COACH_LINE])
# READING: G429/G430 are allow-lists of Routes, each naming its kind of piece in `among`; G430's "by a HUMAN PLAYER in
# front of the COACH LINE" is where the route leaves (from the zone in front of the line) and who moves it.

# ============================================================================ Section 8: ROBOT construction rules
INSP = (Stage.INSPECTION,)
INSPECTORS = Judge.INSPECTORS


def pstate(i, label, srcs, part_, conditions=(), involves=()):
    """A part's own state (Actor.PART), copy by copy; the part bare in involves."""
    return ach(i, label, srcs, Actor.PART, obs(judge=INSPECTORS, involves=(part_, *involves), conditions=tuple(conditions)))


def forbid(i, label, srcs, state, when=INSP, per=(Per.EACH_ROBOT,), consequences=()):
    """'Must not have / be X': a Limit COUNT most 0 of the part state (patterns forbid)."""
    return limit(i, label, srcs, state, Measure.COUNT, most=Count(0), per=per, when=when, judged_by=INSPECTORS,
                 consequences=consequences)


def judged(i, label, srcs, actor, must=Must.MUST_NOT, when=INSP, **kw):
    return req(i, label, srcs, actor, must, when=when, judged_by=INSPECTORS, **kw)


def RS(sid, key, quote, modality, subject, act, rows, when=("INSPECTION",), **kw):
    S(sid, key, quote, modality, subject, act, rows=rows, when=list(when), **kw)


INS = ("INSPECTION",)
# --- Section 8 definitions (COTS, VENDOR, FABRICATED ITEM, COMPONENT, MECHANISM)
COMPONENT = part("thing.component", "COMPONENT", (S8,), (ROBOT,))
MECHANISM = part("thing.mechanism", "MECHANISM", (S8,), (ROBOT,))
COTS = pstate("ach.part-cots", "COTS item (standard part from a VENDOR, unaltered)", (S8,), COMPONENT)
FABRICATED = pstate("ach.part-fabricated", "FABRICATED ITEM", (S8,), COMPONENT)
S("st.8-2", "8", qt("8", "ROBOTS are made up of COMPONENTS and MECHANISMS.", "into individual COMPONENTS without damage to the parts."),
  "IS", COMPONENT, "is", rows=[COMPONENT, MECHANISM])
S("st.8-3", "8", qt("8", "Many rules in this section reference Commercial-Off-The-Shelf (COTS) items.",
                    "are considered COTS and may be used."), "IS", COTS, "is", holds="WHILE", rows=[COTS])
S("st.8-4", "8", qt("8", "A FABRICATED ITEM is any COMPONENT or MECHANISM that has been altered",
                    "into the final form in which it will be used on the ROBOT."), "IS", FABRICATED, "is", holds="WHILE",
  rows=[FABRICATED])
# READING: COTS and FABRICATED ITEM are qualities of each part, judged by INSPECTORS (part states); the VENDOR criteria
# (Section 8, A-D, incl. "within 5 business days") define who may sell a COTS item and are judged with it (in quotes).

# --- 8.1 General ROBOT design
FRAME_FIXED = pstate("ach.frame-fixed-structural", "FRAME PERIMETER of fixed, non-articulated structural elements", (R101,), FRAME)
REQ_R101 = (judged("req.r101-zone", "FRAME PERIMETER contained within the BUMPER ZONE", (R101,), ROBOT, Must.MUST,
                   demands=(inzone(FRAME, ZoneTest.ENTIRELY_IN, (own(BUMPER_ZONE),)),), when=(Stage.MATCH_START,)),
            judged("req.r101-fixed", "FRAME PERIMETER of fixed, non-articulated structural elements", (R101,), ROBOT,
                   Must.MUST, demands=(instate(FRAME_FIXED),), when=INSP))
DIM_MINOR = dim("dim.minor-protrusion", "minor protrusions no greater than ¼ in.", (R101,), MINOR_PROTRUSION,
                Measure.EXTENSION, band(Blank.NOT_STATED, most=inch(Fraction(1, 4)), exactness=Exactness.EXACT), own(FRAME))
RS("st.r101-1", "R101", qt("R101", "The ROBOT (excluding BUMPERS) must have a FRAME PERIMETER, contained within the BUMPER ZONE",
                           "that is comprised of fixed, non-articulated structural elements of the ROBOT."), "MUST", ROBOT,
   "have", [REQ_R101[0], FRAME], when=("MATCH_START",), demand=["PLACE"], object=[ROBOT_LESS_BUMPERS])
RS("st.r101-2", "R101", qt("R101", "The ROBOT (excluding BUMPERS) must have a FRAME PERIMETER,",
                           "that is comprised of fixed, non-articulated structural elements of the ROBOT."), "MUST", ROBOT,
   "have", [REQ_R101[1], FRAME_FIXED], demand=["STATE"])
RS("st.r101-3", "R101", qt("R101", "Minor protrusions no greater than ¼ in. (~6 mm) such as bolt heads, fastener ends, weld beads, and rivets are not considered part of the FRAME PERIMETER."),
   "IS", MINOR_PROTRUSION, "are not considered part of", [MINOR_PROTRUSION, DIM_MINOR], when=(),
   measure="EXTENSION", number=num(None, "1/4", "in"), object=[FRAME])
RS("st.r101-4", "R101", qt("R101", "To determine the FRAME PERIMETER, wrap a piece of string around the ROBOT",
                           "the resulting FRAME PERIMETER is a triangle with 3 sides."), "IS", FRAME, "is determined", [FRAME])
# READING: R101 "established while in the ROBOT'S STARTING CONFIGURATION": the place demand is MATCH_START (the
# starting configuration), the structural quality at inspection.
START_MINOR_PROTRUSION = part("thing.start-minor-protrusion",
                              "starting protrusion minor in extension and cross-sectional area",
                              (R102,), (ROBOT,), term=Blank.NOT_STATED)
LIM_R102 = limit("limit.r102", "STARTING CONFIGURATION: nothing outside the FRAME PERIMETER's projection", (R102, G303), ROBOT,
                 Measure.EXTENSION, most=inch(0), reference=own(FRAME), excludes=(BUMPERS, START_MINOR_PROTRUSION),
                 when=(Stage.MATCH_START,), judged_by=INSPECTORS)
RS("st.r102-1", "R102", qt("R102", "In the STARTING CONFIGURATION (the physical configuration in which a ROBOT starts a MATCH), no part of the ROBOT shall extend outside the vertical projection of the FRAME PERIMETER",
                           "with the exception of its BUMPERS and minor protrusions such as bolt heads, fastener ends, rivets, cable ties, etc."),
   "MUST", ROBOT, "extend", [LIM_R102], when=("MATCH_START",), measure="EXTENSION", number=num(None, "0", "in"),
   exceptions=[("LEFT_OUT", "its BUMPERS and minor protrusions")], consequence=("ELSEWHERE", "G303"),
   object=[START_MINOR_PROTRUSION, FRAME_PROJECTION])
RS("st.r102-2", "R102", qt("R102", "If a ROBOT is designed as intended and each side is pushed up against a vertical wall",
                           "Teams should be prepared to show compliance with this rule and R105 in all configurations."),
   "IS", START_MINOR_PROTRUSION, "minor in extension and cross-sectional area",
   [LIM_R102, START_MINOR_PROTRUSION], when=("MATCH_START",))
S("st.g303-g-1", "G303", qt("G303", "G. it’s confined to its STARTING CONFIGURATION (reference R102 and R104), and"), "MUST",
  ROBOT, "be confined", item="G", measure="EXTENSION", number=num(None, "0", "in"), consequence=V_G303,
  when=["MATCH_START"], rows=[LIM_R102, "limit.r104-perimeter", "limit.r104-height"])

BATTERY = part("thing.battery", "ROBOT battery", (R103, R601), (ROBOT,), Count(1), term=Blank.NOT_STATED,
               roles=(PartRole.BATTERY,))
ANDERSON_HALF = part("thing.battery-anderson-half", "battery's half of the Anderson quick connect pair", (R103,), (BATTERY,), Count(1),
                     term=Blank.NOT_STATED)
BATTERY_CABLE = part("thing.battery-cable-leg", "battery cable leg up to 12 in., with lugs, bolts and insulation", (R103,),
                     (BATTERY,), Count(2))
DIM_BAT_CABLE = dim("dim.battery-cable-leg", "no more than 12 in. of cable per leg", (R103,), BATTERY_CABLE, Measure.LENGTH,
                    band(Blank.NOT_STATED, most=inch(12), exactness=Exactness.EXACT))
# READING (amended): roles: LOCATION_TAG on the tag (R103 C); no defined term for it.
# READING (amended, B3): the owner's ruling of 2026-12-02, one form in every season: the battery row itself plays
# BATTERY, and its half of the Anderson pair and its cable are part_of it (named with it, so the half plays no
# BATTERY_CONNECTOR), so R103 B's "ROBOT battery and its associated half of the Anderson cable quick connect/disconnect
# pair (including no more than 12 in. (~30 cm) of cable per leg ...)" (l.2306, p. 78) leaves out the battery row; no
# separate assembly row (thing.battery-assembly removed). No defined term for them.
LOCATION_TAG = part("thing.location-tag", "tag used for location detection systems, provided by the event", (R103, R707), (ROBOT,),
                    term=Blank.NOT_STATED, roles=(PartRole.LOCATION_TAG,))
LIM_R103 = limit("limit.r103", "ROBOT weight at most 125.5 lbs", (R103,), ROBOT, Measure.MASS, most=Mass(Fraction(251, 2), "lb"),
                 excludes=(BUMPERS, BATTERY, LOCATION_TAG), when=INSP, judged_by=INSPECTORS)
RS("st.r103-1", "R103", qt("R103", "The ROBOT weight must not exceed 125.5 lbs (~56 kg).", "shall be weighed together (see I103)."),
   "MUST", ROBOT, "weigh", [LIM_R103], measure="MASS", number=num(None, "125.5", "lb"),
   exceptions=[("LEFT_OUT", "ROBOT BUMPERS"), ("LEFT_OUT", "ROBOT battery and its associated half of the Anderson cable quick connect/disconnect pair"),
               ("LEFT_OUT", "tags used for location detection systems if provided by the event")])
RS("st.r103-a-1", "R103", qt("R103", "A. ROBOT BUMPERS,"), "IS", LIM_R103, "excluded", [LIM_R103], item="A", object=[BUMPERS])
RS("st.r103-b-1", "R103", qt("R103", "B. ROBOT battery and its associated half of the Anderson cable quick connect/disconnect pair",
                             "the associated cable lugs, connecting bolts, and insulation), and"), "IS", BATTERY,
   "excluded", [BATTERY, ANDERSON_HALF, BATTERY_CABLE, DIM_BAT_CABLE], item="B", measure="LENGTH",
   number=num(None, "12", "in"))
RS("st.r103-c-1", "R103", qt("R103", "C. tags used for location detection systems if provided by the event."), "IS", LOCATION_TAG,
   "excluded", [LOCATION_TAG], item="C")
# READING: R103-B's "no more than 12 in. of cable per leg" sizes the excluded cable (a Dimension of the excluded part);
# cable beyond 12 in. is weighed. "In a single configuration": a claim weighs one configuration.

LIM_R104 = (limit("limit.r104-perimeter", "STARTING CONFIGURATION FRAME PERIMETER at most 120 in.", (R104, G303), FRAME,
                  Measure.PERIMETER, most=inch(120), when=(Stage.MATCH_START,), judged_by=INSPECTORS),
            limit("limit.r104-height", "STARTING CONFIGURATION at most 4 ft tall", (R104, G303), ROBOT, Measure.HEIGHT,
                  most=ft(4), when=(Stage.MATCH_START,), judged_by=INSPECTORS))
RS("st.r104-1", "R104", qt("R104", "A ROBOT’S STARTING CONFIGURATION may not have a FRAME PERIMETER greater than 120 in. (~304 cm)"),
   "MUST", FRAME, "be at most", [LIM_R104[0]], when=("MATCH_START",), measure="PERIMETER", number=num(None, "120", "in"),
   consequence=("ELSEWHERE", "G303"))
RS("st.r104-2", "R104", qt("R104", "and may not be more than 4 ft. (~121 cm) tall."), "MUST", ROBOT, "be tall", [LIM_R104[1]],
   when=("MATCH_START",), measure="HEIGHT", number=num(None, "48", "in"), consequence=("ELSEWHERE", "G303"))
LIM_R105 = limit("limit.r105", "extend at most 12 in. beyond the FRAME PERIMETER", (R105,), ROBOT, Measure.EXTENSION,
                 most=inch(12), reference=own(FRAME), when=INSP, judged_by=INSPECTORS)
RS("st.r105-1", "R105", qt("R105", "ROBOTS may not extend more than 12 in. (~30 cm) beyond their FRAME PERIMETER."), "MUST", ROBOT,
   "extend", [LIM_R105], measure="EXTENSION", number=num(None, "12", "in"))
RS("st.r105-2", "R105", qt("R105", "Teams should expect to have to demonstrate a ROBOT’S ability to constrain itself per above during inspection.",
                           "Constraints may be implemented with either hardware or software."), "IS", LIM_R105, "demonstrated",
   [LIM_R105])
# READING: R105 (12 in., a build rule at inspection, no cost) and G413-B (1 ft in play, FOUL) bound the same amount at
# different times and costs: two Limits.
CHAIN_REDUCER = pstate("ach.mechanism-reduces-chain-length", "MECHANISM designed to reduce the working length of the STAGE chain",
                       (R106,), MECHANISM)
LIM_R106 = forbid("limit.r106", "no MECHANISMS designed to reduce the working length of the STAGE chain", (R106,), CHAIN_REDUCER)
RS("st.r106-1", "R106", qt("R106", "ROBOTS may not have MECHANISMS (or a combination of MECHANSIMS) designed to reduce the working length of the STAGE chain."),
   "MUST", CHAIN_REDUCER, "have", [LIM_R106, CHAIN_REDUCER], measure="COUNT", number=num(None, "0", "items"))

# --- 8.2 Safety
TRACTION = part("thing.traction-device", "traction device", (R201,), (ROBOT,))
TRACTION_BAD = pstate("ach.traction-damaging-features", "traction device with surface features that could damage the ARENA",
                      (R201,), TRACTION)
LIM_R201 = forbid("limit.r201", "no damaging surface features on traction devices", (R201,), TRACTION_BAD)
RS("st.r201-1", "R201", qt("R201", "Traction devices must not have surface features that could damage the ARENA",
                           "hook-loop fasteners or similar attachments)."), "MUST", TRACTION_BAD, "have",
   [LIM_R201, TRACTION_BAD], measure="COUNT", number=num(None, "0", "items"))
RS("st.r201-2", "R201", qt("R201", "Traction devices include all parts of the ROBOT that are designed to transmit any propulsive and/or braking forces between the ROBOT and FIELD carpet."),
   "IS", TRACTION, "include", [TRACTION])
REQ_R202 = judged("req.r202", "protrusions and exposed surfaces posing hazards", (R202,), ROBOT,
                  involves=(ARENA, NOTE, anyc(HIGH_NOTE)))
RS("st.r202-1", "R202", qt("R202", "Protrusions from the ROBOT and exposed surfaces on the ROBOT shall not pose hazards to the ARENA elements (including NOTES) or people."),
   "MUST_NOT", ROBOT, "pose hazards", [REQ_R202], demand=JUDGED_)
REQ_R203 = [judged(f"req.r203-{k}", label, (R203,), ROBOT) for k, label in (
    ("hazardous", "ROBOT parts made from hazardous materials"), ("unsafe", "ROBOT parts that are unsafe"),
    ("unsafe-condition", "ROBOT parts causing an unsafe condition"),
    ("interfere", "ROBOT parts interfering with the operation of other ROBOTS"))]
for _n, (_w, _r) in enumerate(zip(("be made from hazardous materials", "be unsafe", "cause an unsafe condition",
                                   "or interfere with the operation of other ROBOTS"), REQ_R203), 1):
    RS(f"st.r203-{_n}", "R203", "ROBOT parts shall not ... " + _w, "MUST_NOT", ROBOT, _w.replace("or ", ""), [_r],
       demand=JUDGED_)
_R203_BOX = (("a", "shields, curtains, or any other devices or materials designed or used to obstruct or limit the vision of any DRIVE TEAM members", 3),
             ("b", "speakers, sirens, air horns, or other audio devices that generate sound at a level sufficient to be a distraction,", 3),
             ("c", "any devices or decorations specifically intended to jam or interfere with the remote sensing capabilities of another ROBOT", 3),
             ("d", "exposed lasers other than Class I,", 0), ("e", "flammable gasses,", 0),
             ("f", "any device intended to produce flames or pyrotechnics,", 0), ("g", "hydraulic fluids or hydraulic items,", 0),
             ("h", "switches or contacts containing liquid mercury,", 0),
             ("j", "any ballast not secured sufficiently, including loose ballast", 1),
             ("k", "exposed, untreated hazardous materials (e.g. lead weights) used on the ROBOT.", 0), ("l", "tire sealant, and", 0),
             ("m", "high intensity light sources used on the ROBOT", 1))
R203_ITEMS = {}
for _k, _q, _ri in _R203_BOX:
    _st = pstate(f"ach.r203-{_k}", _q.split(" (")[0].split(",")[0].rstrip(".,")[:90], (R203,), COMPONENT)
    R203_ITEMS[_k] = (_st, forbid(f"limit.r203-{_k}", _st.label[:100], (R203,), _st))
    RS(f"st.r203-{_k}-1", "R203", qt("R203", _q), "MUST", _st, "have", [_st, R203_ITEMS[_k][1]], item=_k.upper(),
       measure="COUNT", number=num(None, "0", "items"), object=[REQ_R203[_ri]])
CIRCUITRY = part("thing.circuitry", "circuitry on the ROBOT", (R203, R614), (ROBOT,))
LIM_R203_I = limit("limit.r203-i", "voltages at most 24 V", (R203, R614), CIRCUITRY, Measure.VOLTAGE, most=Voltage(24),
                   when=(Stage.ALWAYS,), judged_by=INSPECTORS)
RS("st.r203-i-1", "R203", qt("R203", "I. circuitry used to create voltages in excess of 24 Volts,"), "MUST", CIRCUITRY, "create",
   [LIM_R203_I, CIRCUITRY], item="I", measure="VOLTAGE", number=num(None, "24", "V"), when=("ALWAYS",))
RS("st.r203-k-2", "R203", qt("R203", "These materials may be permitted if painted, encapsulated, or otherwise sealed to prevent contact."),
   "MAY", R203_ITEMS["k"][0], "permitted", [R203_ITEMS["k"][0]], item="K")
RS("st.r203-k-3", "R203", qt("R203", "These materials may not be machined in any way at an event."), "MUST_NOT", ROBOT, "machine",
   [], item="K", scope="OUT_EVENT")
# READING: R203's box items are official examples of what breaks R203: each a part quality forbidden (COUNT most 0),
# pointing at the R203 row it illustrates; K's "painted, encapsulated, or sealed" is in the judged quality ("exposed,
# untreated"); I's 24 V is a Limit (R614's CUSTOM CIRCUITS bound is inside it, at the same cost: one row citing both);
# M "may only be illuminated for a brief time ... re-inspection" keeps its judged quality.
REQ_R204 = judged("req.r204", "NOTES and the ROBOT removable while DISABLED and powered off", (R204,), ROBOT, Must.MUST)
RS("st.r204-1", "R204", qt("R204", "ROBOTS must allow removal of NOTES from the ROBOT and the ROBOT from FIELD elements while DISABLED and powered off."),
   "MUST", ROBOT, "allow removal", [REQ_R204], demand=JUDGED_)
LUBRICANT = part("thing.lubricant", "lubricant", (R205,), (ROBOT,))
LUB_INSIDE = pstate("ach.lubricant-within-robot", "lubricant used to reduce friction within the ROBOT", (R205,), LUBRICANT)
FIELD_CONTAMINATED = ach("ach.field-contaminated", "FIELD or other ROBOTS contaminated by lubricant", (R205,), Actor.ELEMENT,
                         obs(Nature.EVENT, involves=(FIELD,)))
REQ_R205 = (judged("req.r205-use", "lubricants only to reduce friction within the ROBOT", (R205,), ROBOT, Must.ONLY_THESE,
                   among=(LUBRICANT,), involves=(own(LUB_INSIDE),)),
            judged("req.r205-contaminate", "lubricants contaminating the FIELD or other ROBOTS", (R205,), ROBOT,
                   demands=(Causes(change=FIELD_CONTAMINATED, within=(), prevents=False),), when=MATCH))
RS("st.r205-1", "R205", qt("R205", "Lubricants may be used only to reduce friction within the ROBOT."), "ONLY_THESE", ROBOT, "use",
   [REQ_R205[0], LUBRICANT, LUB_INSIDE], among=[LUBRICANT.id])
RS("st.r205-2", "R205", qt("R205", "Lubricants must not contaminate the FIELD or other ROBOTS."), "MUST_NOT", ROBOT, "contaminate",
   [REQ_R205[1], FIELD_CONTAMINATED], when=[p.id for p in MATCH], demand=["EFFECT"])
REQ_R206 = judged("req.r206", "ROBOT elements posing a significant hazard to NOTES", (R206,), ROBOT, involves=(NOTE,))
RS("st.r206-1", "R206", qt("R206", "ROBOT elements likely to come in contact with a NOTE shall not pose a significant hazard to the NOTE."),
   "MUST_NOT", ROBOT, "pose a hazard", [REQ_R206], demand=JUDGED_)
RS("st.r206-2", "R206", qt("R206", "NOTES are expected to undergo a reasonable amount of wear and tear",
                           "Gouging, tearing off pieces, or routinely marking NOTES are violations of this rule."), "IS",
   REQ_R206, "examples", [REQ_R206])

# --- 8.3 Budget and schedule
KOP_ITEM = pstate("ach.part-kop", "KOP item (on the season's Kit of Parts)", (R301, S8), COMPONENT)
ADIS = part("thing.adis16448", "Analog Devices IMU MXP Breakout Board, P/N ADIS16448", (R301,), (ROBOT,))
LIM_R301 = limit("limit.r301", "Fair Market Value of an individual item at most $600 USD", (R301,), COMPONENT, Measure.COST,
                 basis=Basis.STATED_BY_MAKER, most=Money(600, "USD"), excludes=(KOP_ITEM, ADIS), when=INSP, judged_by=INSPECTORS)
S("st.8-5", "8", qt("8", "The KOP is the collection of items listed on the current season’s Kickoff Kit Checklists",
                    "with a Product Donation Voucher (PDV) from the current season."), "IS", KOP_ITEM, "is", holds="WHILE",
  rows=[KOP_ITEM])
RS("st.r301-1", "R301", qt("R301", "No individual, non-KOP item or software shall have a Fair Market Value (FMV) that exceeds $600 USD."),
   "MUST", COMPONENT, "cost", [LIM_R301, KOP_ITEM], measure="COST", number=num(None, "600", "USD"),
   exceptions=[("LEFT_OUT", "non-KOP")])
RS("st.r301-2", "R301", qt("R301", "The total cost of COMPONENTS purchased in bulk may exceed $600 USD as long as the cost of an individual COMPONENT does not exceed $600 USD."),
   "IS", LIM_R301, "per item", [LIM_R301])
RS("st.r301-3", "R301", qt("R301", "The Analog Devices IMU MXP Breakout Board, P/N ADIS16448, does not have a published FMV.",
                           "This device is considered to comply with this rule regardless of its true FMV."), "IS", ADIS,
   "considered to comply", [ADIS, LIM_R301])
RS("st.r301-4", "R301", qt("R301", "The FMV of a COTS item is its price defined by a VENDOR for the part or an identical functional replacement.",
                           "which has a Fair Market Value of $630 USD."), "IS", LIM_R301, "FMV", [LIM_R301])
# READING: R301 FMV is the price a VENDOR states (basis STATED_BY_MAKER); what counts as one item (a kit used in a
# single configuration counts whole) is how a claim is built and stays in the quote (patterns kit).
FAB_EARLY = pstate("ach.fabricated-before-kickoff", "FABRICATED ITEM created before Kickoff", (R302,), COMPONENT,
                   conditions=(instate(FABRICATED),))
EXC_D = pstate("ach.r302-d", "1 COTS electrical device with attached COMPONENTS modified per R302-D", (R302,), COMPONENT)
EXC_E = pstate("ach.r302-e", "COTS item or functional equivalent with modifications per R302-E", (R302,), COMPONENT)
LIM_R302 = limit("limit.r302", "no FABRICATED ITEMS created before Kickoff", (R302,), FAB_EARLY, Measure.COUNT, most=Count(0),
                 per=(Per.EACH_ROBOT,), excludes=(OPERATOR_CONSOLE, BUMPERS, BATTERY, EXC_D, EXC_E), when=INSP,
                 judged_by=INSPECTORS)
RS("st.r302-1", "R302", qt("R302", "FABRICATED ITEMS created before Kickoff are not permitted."), "MUST", FAB_EARLY, "be created",
   [LIM_R302, FAB_EARLY], measure="COUNT", number=num(None, "0", "items"), object=[FABRICATED])
for _it, _q, _rows in (("A", "A. OPERATOR CONSOLE,", []), ("B", "B. BUMPERS,", []),
                       ("C", "C. battery assemblies as described in R103-B,", []),
                       ("D", "D. FABRICATED ITEMS consisting of 1 COTS electrical device (e.g. a motor or motor controller) and attached COMPONENTS associated with any of the following modifications:",
                        [EXC_D]),
                       ("E", "E. COTS items, or functional equivalents, with any of the following modifications:", [EXC_E])):
    RS(f"st.r302-{_it.lower()}-1", "R302", qt("R302", _q), "IS", LIM_R302, "excepted", [LIM_R302, *_rows], item=_it,
       exceptions=[("LEFT_OUT", _q[3:].rstrip(",:"))])
RS("st.r302-6", "R302", qt("R302", "a. wires modified to facilitate connection to a ROBOT", "d. motors modified with a filtering capacitor as described in the blue box below R625."),
   "IS", EXC_D, "modifications", [EXC_D], item="D")
RS("st.r302-7", "R302", qt("R302", "a. non-functional decoration or labeling,", "(e.g. drilling a small number of holes in a COTS part)."),
   "IS", EXC_E, "modifications", [EXC_E], item="E")
RS("st.r302-8", "R302", qt("R302", "Please note that this means FABRICATED ITEMS from ROBOTS entered in previous FIRST competitions may not be used",
                           "the part is permitted per part E.c."), "IS", FAB_EARLY, "examples", [FAB_EARLY])
# READING: R302-E.c "work that could be reasonably accomplished in fewer than 30 minutes with the use of handheld tools"
# is part of the judged quality of the exempt COTS item (no row measures how long a team's work would take).
EARLY_DESIGN = pstate("ach.design-before-kickoff-not-public", "software or design created before Kickoff, not public before Kickoff",
                      (R303,), COMPONENT)
LIM_R303 = forbid("limit.r303", "no software or designs from before Kickoff unless public", (R303,), EARLY_DESIGN)
RS("st.r303-1", "R303", qt("R303", "ROBOT software and designs created before Kickoff are only permitted if the source files (complete information sufficient to produce the design) are available publicly prior to Kickoff."),
   "MUST", EARLY_DESIGN, "be created", [LIM_R303, EARLY_DESIGN], measure="COUNT", number=num(None, "0", "items"))
RS("st.r303-2", "R303", qt("R303", "Example 1: A team realizes that the transmission designed and built in the fall",
                           "they can use the design to create an identical transmission, fabricated after Kickoff, for use on their CRESCENDO ROBOT."),
   "IS", EARLY_DESIGN, "examples", [EARLY_DESIGN])

# --- 8.4 BUMPERS
BUMPER_GAP = part("thing.bumper-segment-gap", "gap between adjacent BUMPER segments", (R401,), (BUMPERS,))
REQ_R401 = judged("req.r401", "BUMPERS protect the entire FRAME PERIMETER", (R401,), ROBOT, Must.MUST, involves=(own(BUMPERS), own(FRAME)))
LIM_R401 = limit("limit.r401-gap", "gaps between adjacent BUMPER segments less than ½ in.", (R401,), BUMPER_GAP, Measure.GAP,
                 most=inch(Fraction(1, 2)), edges=Edges.BREAKS, when=INSP, judged_by=INSPECTORS)
RS("st.r401-1", "R401", qt("R401", "ROBOTS are required to use BUMPERS to protect the entire FRAME PERIMETER."), "MUST", ROBOT,
   "protect", [REQ_R401], demand=JUDGED_, object=[CORNER_EXPOSED, BUMPER_SEGMENT, FRAME_CORNER])
RS("st.r401-2", "R401", qt("R401", "Gaps of less than ½ in. between adjacent segments are permitted as long as all corners are filled per R409."),
   "MUST", BUMPER_GAP, "be less than", [LIM_R401, BUMPER_GAP], measure="GAP", number=num(None, "1/2", "in", "BREAKS"),
   object=["req.r409"])
LIM_R402 = bumper_zone_pair("limit.r402", (R402,), INSP, (), "BUMPERS within the BUMPER ZONE")
RS("st.r402-1", "R402", qt("R402", "BUMPERS must be located entirely within the BUMPER ZONE, which is the volume contained between the floor and a virtual horizontal plane 7½ in. (~19 cm) above the floor in reference to the ROBOT standing normally on a flat floor."),
   "MUST", BUMPERS, "be located", list(LIM_R402), measure="TOP_ABOVE", number=num(None, "15/2", "in"),
   object=[BUMPER_ZONE, *LIM_G411_E, *LIM_G412])
RS("st.r402-2", "R402", qt("R402", "BUMPERS do not have to be parallel to the floor.", "This violates this rule."), "IS",
   LIM_R402[0], "measured", list(LIM_R402))
BUMPER_ARTICULATED = pstate("ach.bumpers-articulated", "BUMPERS articulated relative to the FRAME PERIMETER", (R403,), BUMPERS)
LIM_R403 = forbid("limit.r403", "BUMPERS not articulated", (R403,), BUMPER_ARTICULATED)
RS("st.r403-1", "R403", qt("R403", "BUMPERS must not be articulated, relative to the FRAME PERIMETER."), "MUST", BUMPER_ARTICULATED,
   "be articulated", [LIM_R403, BUMPER_ARTICULATED], measure="COUNT", number=num(None, "0", "items"))
REQ_R404 = judged("req.r404", "BUMPERS designed for quick and easy installation and removal", (R404,), ROBOT, Must.MUST,
                  involves=(own(BUMPERS),))
RS("st.r404-1", "R404", qt("R404", "BUMPERS must be designed for quick and easy installation and removal to facilitate inspection and weighing."),
   "MUST", ROBOT, "be designed", [REQ_R404], demand=JUDGED_)
RS("st.r404-2", "R404", qt("R404", "As a guideline, BUMPERS should be able to be installed or removed by 2 people in fewer than 5 minutes."),
   "IS", REQ_R404, "guideline", [REQ_R404])
# READING: R404's box is a guideline for the judged demand ("should"): it stays in the quote.
BUMPER_MARKING = part("thing.bumper-marking", "BUMPER marking visible when installed", (R405,), (BUMPERS,))
TEAM_NUMBER = part("thing.team-number", "team number on the BUMPERS", (R406,), (BUMPER_MARKING,))
FASTENER_MARK = part("thing.bumper-fastener-marking", "hook-and-loop tape, snap fasteners, or equivalents backed by hard parts",
                     (R405,), (BUMPER_MARKING,))
FIRST_LOGO = part("thing.first-logo", "solid white FIRST logo", (R405,), (BUMPER_MARKING,))
EXPOSED_FABRIC = part("thing.exposed-underlying-fabric", "narrow areas of underlying fabric exposed at seams, corners, or folds",
                      (R405,), (BUMPER_MARKING,))
FRAME_FACING = part("thing.bumper-frame-facing-surface", "FRAME PERIMETER facing surfaces of BUMPERS", (R405,), (BUMPERS,))
ALLIANCE_COLOR = pstate("ach.bumpers-show-alliance-color", "BUMPERS able to display red or blue", (R405,), BUMPERS)
REQ_R405 = (judged("req.r405-color", "able to display red or blue BUMPERS to reflect the ALLIANCE color", (R405,), ROBOT,
                   Must.MUST, demands=(instate(ALLIANCE_COLOR),)),
            judged("req.r405-markings", "only these BUMPER markings", (R405,), ROBOT, Must.ONLY_THESE, among=(BUMPER_MARKING,),
                   involves=(own(TEAM_NUMBER), own(FASTENER_MARK), own(FIRST_LOGO), own(EXPOSED_FABRIC)),
                   excludes=(own(FRAME_FACING),)))
LIM_R405_LOGO = limit("limit.r405-c", "FIRST logos between 4¾ in. and 5¼ in. wide", (R405,), FIRST_LOGO, Measure.WIDTH,
                      least=inch(Fraction(19, 4)), most=inch(Fraction(21, 4)), when=INSP, judged_by=INSPECTORS)
RS("st.r405-1", "R405", qt("R405", "Each ROBOT must be able to display red or blue BUMPERS to reflect their ALLIANCE color,"),
   "MUST", ROBOT, "display", [REQ_R405[0], ALLIANCE_COLOR], demand=["STATE"])
RS("st.r405-2", "R405", qt("R405", "BUMPER markings visible when installed on the ROBOT, other than the following, are prohibited:"),
   "ONLY_THESE", ROBOT, "display", [REQ_R405[1], BUMPER_MARKING], among=[BUMPER_MARKING.id])
for _it, _q, _rows in (("A", "A. those required per R406,", []),
                       ("B", "B. hook-and-loop tape, snap fasteners, or functional equivalents backed by the hard parts of the BUMPER,", [FASTENER_MARK]),
                       ("D", "D. narrow areas of underlying fabric exposed at seams, corners, or folds.", [EXPOSED_FABRIC])):
    RS(f"st.r405-{_it.lower()}-1", "R405", qt("R405", _q), "ONLY_THESE", ROBOT, "display", [REQ_R405[1], *_rows], item=_it,
       among=[BUMPER_MARKING.id])
RS("st.r405-c-1", "R405", qt("R405", "C. solid white FIRST logos between 4¾ in. (~12 cm) and 5¼ in. wide (~13 cm)"), "MUST",
   FIRST_LOGO, "be wide", [LIM_R405_LOGO, FIRST_LOGO, REQ_R405[1]], item="C", measure="WIDTH", number=num("19/4", "21/4", "in"))
RS("st.r405-3", "R405", qt("R405", "The FRAME PERIMETER facing surfaces of BUMPERS are not “displayed” and thus this rule does not apply."),
   "IS", REQ_R405[1], "does not apply", [REQ_R405[1], FRAME_FACING])
# READING: R405 "as assigned in the MATCH schedule": the event decides which colour; the ROBOT must be able to show
# both (a judged quality). The logo's "solid white" is judged on the allow-listed logo.
NUMERAL = part("thing.team-number-numeral", "team number numeral", (R406,), (TEAM_NUMBER,))
REQ_R406 = (judged("req.r406", "team number unambiguous from any point of view, from about 60 ft", (R406,), ROBOT, Must.MUST,
                   involves=(own(TEAM_NUMBER),)),
            judged("req.r406-a-white", "only white Arabic numerals", (R406,), ROBOT, Must.MUST, involves=(own(NUMERAL),)),
            limit("limit.r406-a-height", "numerals at least 4 in. high", (R406,), NUMERAL, Measure.HEIGHT, least=inch(4),
                  when=INSP, judged_by=INSPECTORS),
            limit("limit.r406-a-stroke", "numerals at least ½ in. in stroke width", (R406,), NUMERAL, Measure.WIDTH,
                  least=inch(Fraction(1, 2)), when=INSP, judged_by=INSPECTORS),
            judged("req.r406-b", "not wrapped around sharp corners (less than 160°) of the FRAME PERIMETER", (R406,), ROBOT,
                   involves=(own(TEAM_NUMBER),)),
            judged("req.r406-c", "individual digits not split so the number is ambiguous", (R406,), ROBOT, involves=(own(NUMERAL),)),
            judged("req.r406-d", "no logos or icons for numerals", (R406,), ROBOT, involves=(own(NUMERAL),)))
FRAME_CORNER_SHARP = dim("dim.r406-sharp-corner", "sharp corner: less than 160°", (R406,), FRAME_CORNER, Measure.ANGLE,
                         band(Blank.NOT_STATED, most=Angle(160), exactness=Exactness.EXACT))
RS("st.r406-1", "R406", qt("R406", "Team numbers must be displayed and positioned on the BUMPERS such that an observer walking around the perimeter of the ROBOT can unambiguously tell the team’s number from any point of view, from as far as approximately 60 ft. (1829 cm),"),
   "MUST", ROBOT, "display", [REQ_R406[0], TEAM_NUMBER], demand=JUDGED_)
RS("st.r406-a-1", "R406", qt("R406", "A. consist of only white Arabic numerals"), "MUST", ROBOT, "consist of",
   [REQ_R406[1], NUMERAL], item="A", demand=JUDGED_)
RS("st.r406-a-2", "R406", qt("R406", "at least 4 in. (~11 cm) high,"), "MUST", NUMERAL, "be high", [REQ_R406[2]], item="A",
   measure="HEIGHT", number=num("4", None, "in"))
RS("st.r406-a-3", "R406", qt("R406", "at least ½ in. (~13 mm) in stroke width,", "the majority of the stroke meets the sizing requirement and the numbers are unambiguous."),
   "MUST", NUMERAL, "be wide", [REQ_R406[3]], item="A", measure="WIDTH", number=num("1/2", None, "in"))
RS("st.r406-b-1", "R406", qt("R406", "B. must not wrap around sharp corners (less than 160°) of the FRAME PERIMETER,"), "MUST_NOT",
   ROBOT, "wrap", [REQ_R406[4], FRAME_CORNER_SHARP], item="B", demand=JUDGED_)
RS("st.r406-c-1", "R406", qt("R406", "C. must not split individual digits such that the team number is ambiguous, and",
                             "may be ambiguous."), "MUST_NOT", ROBOT, "split", [REQ_R406[5]], item="C", demand=JUDGED_)
RS("st.r406-d-1", "R406", qt("R406", "D. may not substitute logos or icons for numerals."), "MUST_NOT", ROBOT, "substitute",
   [REQ_R406[6]], item="D", demand=JUDGED_)
RS("st.r406-2", "R406", qt("R406", "There is no prohibition against splitting team numbers onto different sections of BUMPER.",
                           "will invite close scrutiny."), "IS", REQ_R406[0], "intent", [REQ_R406[0]])
# READING: R406 "from as far as approximately 60 ft" and the ~4 in. digit-spacing guideline are how inspectors judge
# legibility (patterns legible): they stay in quotes. "Sharp corners (less than 160°)" is a Dimension of the corner.
# READING (amended, C1): R407 "Each set of BUMPERS (including any fasteners and/or structures that attach them to the
# ROBOT) must weigh no more than 15 lbs." (l.2609, p. 86), word for word as 2022 and 2023 R407: the subject is the
# BUMPERS Thing, which plays BUMPERS (one Thing per role); the fasteners and attaching structures are weighed with it.
LIM_R407 = limit("limit.r407", "each set of BUMPERS at most 15 lbs", (R407,), BUMPERS, Measure.MASS, most=Mass(15, "lb"),
                 when=INSP, judged_by=INSPECTORS)
RS("st.r407-1", "R407", qt("R407", "Each set of BUMPERS (including any fasteners and/or structures that attach them to the ROBOT) must weigh no more than 15 lbs. (~6 kg)."),
   "MUST", BUMPERS, "weigh", [LIM_R407], measure="MASS", number=num(None, "15", "lb"))
RS("st.r407-2", "R407", qt("R407", "If a multi-part attachment system is utilized", "Each element must satisfy all applicable rules for the relevant system."),
   "IS", BUMPERS, "attachment", [LIM_R407])

BACKING = part("thing.bumper-backing", "BUMPER wood backing", (R408,), (BUMPERS,))
CLAMP = part("thing.bumper-cloth-clamp", "metal angle or other fasteners clamping the cloth", (R408,), (BUMPERS,))
BRACKET = part("thing.bumper-segment-bracket", "metal brackets or fasteners joining BUMPER segments", (R408,), (BUMPERS,))
ATTACHMENT = part("thing.bumper-attachment", "BUMPER attachment system, with its removable fasteners", (R408,), (BUMPERS,))
HARD_PARTS = group("thing.bumper-hard-parts", "hard BUMPER parts allowed per R408-A, E, F, and G", (R408,),
                   (BACKING, CLAMP, BRACKET, ATTACHMENT))
NOODLE = part("thing.pool-noodle", "pool noodle", (R408,), (BUMPERS,))
NOODLE_LAYER = part("thing.pool-noodle-layer", "pool noodle in a BUMPER cross section", (R408,), (BUMPER_SEGMENT,))
COVER = part("thing.bumper-cloth", "BUMPER cloth covering", (R408,), (BUMPERS,))
_wood = {k: pstate(f"ach.backing-{k}", n, (R408,), BACKING) for k, n in (
    ("plywood", "backing of plywood"), ("osb", "backing of Oriented Strand Board (OSB)"), ("solid-wood", "backing of solid wood"),
    ("balsa", "backing of balsa"))}
_shape = {k: pstate(f"ach.pool-noodle-{k}", f"{k} pool noodle (solid or hollow)", (R408,), NOODLE) for k in ("round", "petal", "hex")}
NOODLE_ALTERED = pstate("ach.pool-noodle-modified-or-deformed", "pool noodle modified (beyond cutting) or deformed", (R408,), NOODLE)
CLOTH_OK = pstate("ach.cloth-rugged-smooth", "rugged, smooth cloth with no added coating but permitted markings", (R408,), COVER)
LIM_R408 = {
    "thick": limit("limit.r408-a-thickness", "backing ¾ in. thick (nominal)", (R408,), BACKING, Measure.THICKNESS,
                   basis=Basis.STATED_BY_MAKER, least=inch(Fraction(3, 4)), most=inch(Fraction(3, 4)),
                   or_meets=(Bound(basis=Basis.STATED_BY_MAKER, least=inch(Fraction(23, 32)), most=inch(Fraction(23, 32)),
                                   edges=Edges.ALLOWED),), when=INSP, judged_by=INSPECTORS),
    "tall": limit("limit.r408-a-height", "backing 5 in. ± ½ in. tall", (R408,), BACKING, Measure.HEIGHT,
                  least=inch(Fraction(9, 2)), most=inch(Fraction(11, 2)), when=INSP, judged_by=INSPECTORS),
    "hard": limit("limit.r408-b", "hard BUMPER parts at most 1 in. beyond the FRAME PERIMETER", (R408,), HARD_PARTS,
                  Measure.EXTENSION, most=inch(1), reference=own(FRAME), when=INSP, judged_by=INSPECTORS),
    "noodle": limit("limit.r408-c-diameter", "2½ in. pool noodles", (R408,), NOODLE, Measure.DIAMETER,
                    basis=Basis.STATED_BY_MAKER, least=inch(Fraction(5, 2)), most=inch(Fraction(5, 2)),
                    or_meets=(Bound(basis=Basis.MEASURED, least=inch(Fraction(17, 8)), most=inch(Fraction(11, 4)),
                                    edges=Edges.ALLOWED),), when=INSP, judged_by=INSPECTORS),
    "pair": limit("limit.r408-c-pair", "a stacked pair of pool noodles", (R408,), NOODLE_LAYER, Measure.COUNT,
                  least=Count(2), most=Count(2), per=(BUMPER_SEGMENT,), when=INSP, judged_by=INSPECTORS),
    "altered": forbid("limit.r408-c-unmodified", "pool noodles not modified or deformed", (R408,), NOODLE_ALTERED),
    "balsa": forbid("limit.r408-a-balsa", "no balsa backing", (R408,), _wood["balsa"])}
REQ_R408 = {
    "wood": judged("req.r408-a-material", "backing only of plywood, OSB or solid wood", (R408,), ROBOT, Must.ONLY_THESE,
                   among=(BACKING,), involves=tuple(own(_wood[k]) for k in ("plywood", "osb", "solid-wood"))),
    "shape": judged("req.r408-c-shape", "only round, petal, or hex pool noodles", (R408,), ROBOT, Must.ONLY_THESE,
                    among=(NOODLE,), involves=tuple(own(v) for v in _shape.values())),
    "same": judged("req.r408-c-same", "pool noodles of a set the same diameter, cross section, and density", (R408,), ROBOT,
                   Must.MUST, involves=(own(NOODLE),)),
    "cloth": judged("req.r408-d-cloth", "covered with a rugged, smooth cloth", (R408,), ROBOT, Must.MUST,
                    demands=(instate(CLOTH_OK),)),
    "enclose": judged("req.r408-d-enclose", "cloth completely encloses the wood and pool noodle exterior surfaces", (R408,),
                      ROBOT, Must.MUST, involves=(own(COVER), own(BACKING), own(NOODLE))),
    "color": judged("req.r408-d-color", "BUMPER fabric solid in color", (R408,), ROBOT, Must.MUST, involves=(own(COVER),)),
    "rigid": judged("req.r408-g-rigid", "attached to the FRAME PERIMETER with a rigid fastening system", (R408,), ROBOT,
                    Must.MUST, involves=(own(ATTACHMENT), own(FRAME))),
    "vigorous": judged("req.r408-g-vigorous", "attachment designed to withstand vigorous game play", (R408,), ROBOT, Must.MUST,
                       involves=(own(ATTACHMENT),))}
RS("st.r408-a-1", "R408", qt("R408", "A. be backed by ¾ in. thick (nominal, ~19mm)"), "MUST", BACKING, "be thick",
   [LIM_R408["thick"], BACKING], item="A", measure="THICKNESS", number=num("3/4", "3/4", "in"))
RS("st.r408-a-2", "R408", qt("R408", "by 5 in. ± ½ in. (~127 mm ± 12.7 mm) tall"), "MUST", BACKING, "be tall",
   [LIM_R408["tall"]], item="A", measure="HEIGHT", number=num("9/2", "11/2", "in"))
RS("st.r408-a-3", "R408", qt("R408", "plywood, Oriented Strand Board (OSB) or solid wood (with the exception of balsa)."),
   "ONLY_THESE", ROBOT, "be backed by", [REQ_R408["wood"], _wood["plywood"], _wood["osb"], _wood["solid-wood"]], item="A",
   among=[BACKING.id], exceptions=[("ELSEWHERE", "with the exception of balsa")])
RS("st.r408-a-4", "R408", qt("R408", "plywood, Oriented Strand Board (OSB) or solid wood (with the exception of balsa)."), "MUST",
   _wood["balsa"], "be of", [LIM_R408["balsa"], _wood["balsa"]], item="A", measure="COUNT", number=num(None, "0", "items"))
RS("st.r408-a-5", "R408", qt("R408", "Small clearance pockets to accommodate minor protrusions permitted per R101",
                             "as long as they do not significantly affect the structural integrity of the BUMPER."),
   "MAY", BACKING, "have pockets", [BACKING], item="A")
RS("st.r408-a-6", "R408", qt("R408", "¾ in. plywood and OSB refer to items sold by VENDORS as that material and thickness",
                             "Plywood sold as ²³⁄₃₂” meets the requirements of A."), "MUST", BACKING, "be sold as",
   [LIM_R408["thick"], REQ_R408["wood"]], item="A", measure="THICKNESS", number=num("23/32", "23/32", "in"))
RS("st.r408-b-1", "R408", qt("R408", "B. hard BUMPER parts allowed per A, E, F, and G must not extend more than 1 in. (~25 mm) beyond the FRAME PERIMETER (measured as shown in Figure 8-4)."),
   "MUST", HARD_PARTS, "extend", [LIM_R408["hard"], HARD_PARTS], item="B", measure="EXTENSION", number=num(None, "1", "in"))
RS("st.r408-c-1", "R408", qt("R408", "C. use a stacked pair of 2½ in. (~63 mm) round, petal, or hex “pool noodles” (solid or hollow) as the BUMPER cushion material (see Figure 8-6)."),
   "MUST", NOODLE_LAYER, "use", [LIM_R408["pair"], NOODLE, NOODLE_LAYER], item="C", measure="COUNT", number=num("2", "2", "items"))
RS("st.r408-c-2", "R408", qt("R408", "C. use a stacked pair of 2½ in. (~63 mm) round, petal, or hex “pool noodles” (solid or hollow)"),
   "ONLY_THESE", ROBOT, "use", [REQ_R408["shape"], *_shape.values()], item="C", among=[NOODLE.id])
RS("st.r408-c-3", "R408", qt("R408", "“2½ in. (~63 mm) pool noodles” are pool noodles either sold as 2½ in. (~63 mm) diameter or that measure between 2⅛ in. (~54 mm) pool noodles and 2¾ in. (~70 mm) diameter."),
   "MUST", NOODLE, "be", [LIM_R408["noodle"]], item="C", measure="DIAMETER", number=num("5/2", "5/2", "in"))
RS("st.r408-c-4", "R408", qt("R408", "All pool noodles used in a BUMPER set (e.g. red set of BUMPERS) may not be modified",
                             "or deformed"), "MUST", NOODLE_ALTERED, "be modified", [LIM_R408["altered"], NOODLE_ALTERED],
   item="C", measure="COUNT", number=num(None, "0", "items"))
RS("st.r408-c-5", "R408", qt("R408", "and must be the same diameter, cross section, and density (e.g. all round hollow or all hex solid)."),
   "MUST", ROBOT, "be the same", [REQ_R408["same"]], item="C", demand=JUDGED_)
RS("st.r408-c-6", "R408", qt("R408", "Pool noodles may be attached together using soft fasteners like tape",
                             "so long as the cross section in Figure 8-6 is not significantly altered (e.g. tape compressing the pool noodles)."),
   "MAY", NOODLE_ALTERED, "be attached", [NOODLE_ALTERED], item="C")
RS("st.r408-c-7", "R408", qt("R408", "All pool noodles used on a ROBOT must be the same in order to maintain the desired interaction",
                             "is deformation and a violation of C."), "IS", NOODLE_ALTERED, "explained",
   [NOODLE_ALTERED, REQ_R408["same"]], item="C")
RS("st.r408-d-1", "R408", qt("R408", "D. be covered with a rugged, smooth cloth with no additional coating applied by the team except for BUMPER markings permitted per R405",
                             "Non-woven materials such as leather or pleather are not considered cloth."), "MUST", ROBOT,
   "be covered", [REQ_R408["cloth"], CLOTH_OK, COVER], item="D", demand=["STATE"])
RS("st.r408-d-2", "R408", qt("R408", "The cloth must completely enclose all exterior surfaces of the wood and pool noodle material when the BUMPER is installed on the ROBOT."),
   "MUST", ROBOT, "enclose", [REQ_R408["enclose"]], item="D", demand=JUDGED_)
RS("st.r408-d-3", "R408", qt("R408", "The fabric covering the BUMPERS must be solid in color."), "MUST", ROBOT, "be solid",
   [REQ_R408["color"]], item="D", demand=JUDGED_)
RS("st.r408-e-1", "R408", qt("R408", "E. optionally use metal angle, as shown in Figure 8-6 or other fasteners (e.g. staples, screws, adhesives, etc.) to clamp cloth."),
   "MAY", CLAMP, "use", [CLAMP], item="E")
RS("st.r408-f-1", "R408", qt("R408", "F. optionally use metal brackets (i.e. angle or sheet metal) or other fasteners (e.g. staples, screws, adhesives, etc.) to attach BUMPER segments to each other (see Figure 8-5)."),
   "MAY", BRACKET, "use", [BRACKET], item="F")
RS("st.r408-g-1", "R408", qt("R408", "G. must attach to the FRAME PERIMETER of the ROBOT with a rigid fastening system",
                             "(e.g. not attached with hook-and-loop tape, tape, or cable ties)."), "MUST", ROBOT, "attach",
   [REQ_R408["rigid"], ATTACHMENT], item="G", demand=JUDGED_)
RS("st.r408-g-2", "R408", qt("R408", "The attachment system must be designed to withstand vigorous game play."), "MUST", ROBOT,
   "withstand", [REQ_R408["vigorous"]], item="G", demand=JUDGED_)
RS("st.r408-g-3", "R408", qt("R408", "All removable fasteners (e.g. bolts, locking pins, pip-pins, etc.) will be considered part of the BUMPERS."),
   "IS", ATTACHMENT, "part of", [ATTACHMENT], item="G")
RS("st.r408-1", "R408", qt("R408", "BUMPERS must be constructed as follows, such that the cross section resembles Figure 8-6:"),
   "IS", BUMPERS, "constructed", [HARD_PARTS], object=[BUMPERS])
# READING: R408-A "solid wood (with the exception of balsa)": balsa comes off the list (its own forbidden state);
# "Other engineered woods ... not permitted per A" follows from the list. C "a stacked pair": 2 noodles in each
# segment's cross section; the shapes an allow-list of qualities; sameness judged (patterns same).

REQ_R409 = judged("req.r409", "corner joints filled with pool noodle material", (R409,), ROBOT, Must.MUST, involves=(own(NOODLE),))
RS("st.r409-1", "R409", qt("R409", "Corner joints between BUMPERS must be filled with pool noodle material."), "MUST", ROBOT, "fill",
   [REQ_R409], demand=JUDGED_)
BACKED_END = part("thing.bumper-backed-end", "end of a BUMPER wood segment backed by the FRAME PERIMETER", (R410,), (BACKING,))
FRAME_GAP = part("thing.bumper-frame-gap", "gap between the BUMPER backing material and the frame", (R410,), (BUMPERS,))
DIM_BACKED = dim("dim.r410-backed-gap", "backed: ≤¼ in. gap to the FRAME PERIMETER", (R410,), BACKED_END, Measure.GAP,
                 band(Blank.NOT_STATED, most=inch(Fraction(1, 4)), exactness=Exactness.EXACT))
LIM_R410 = (limit("limit.r410-ends", "at least ½ in. at each end of each BUMPER wood segment backed by the FRAME PERIMETER",
                  (R410,), BACKED_END, Measure.LENGTH, least=inch(Fraction(1, 2)), when=INSP, judged_by=INSPECTORS),
            limit("limit.r410-gap", "a gap behind the backing ¼ in. deep at most, unless not more than 8 in. wide", (R410,),
                  FRAME_GAP, Measure.DEPTH, most=inch(Fraction(1, 4)), per=(Per.EACH_ITEM, FRAME_GAP),
                  conditions=(measured(FRAME_GAP, Measure.WIDTH, least=inch(8), per=(FRAME_GAP,), edges=Edges.BREAKS),),
                  when=INSP, judged_by=INSPECTORS))
REQ_R410 = judged("req.r410", "BUMPERS supported by the structure/frame of the ROBOT", (R410,), ROBOT, Must.MUST,
                  involves=(own(BUMPERS), own(FRAME)))
RS("st.r410-1", "R410", qt("R410", "BUMPERS must be supported by the structure/frame of the ROBOT (see Figure 8-8)."), "MUST", ROBOT,
   "be supported", [REQ_R410], demand=JUDGED_)
RS("st.r410-2", "R410", qt("R410", "To be considered supported, a minimum of ½ in. (~13 mm) at each end of each BUMPER wood segment must be backed by the FRAME PERIMETER (≤¼ in. gap, ~6mm)."),
   "MUST", BACKED_END, "be backed", [LIM_R410[0], BACKED_END, DIM_BACKED], measure="LENGTH", number=num("1/2", None, "in"))
RS("st.r410-3", "R410", qt("R410", "“Ends” exclude hard BUMPER parts which extend past the FRAME PERIMETER permitted by R408-B."),
   "IS", BACKED_END, "excludes", [BACKED_END])
RS("st.r410-4", "R410", qt("R410", "Additionally, any gap between the backing material and the frame: A. must not be greater than ¼ in. (~6 mm) deep or",
                           "B. not more than 8 in. (~20 cm) wide"), "MUST", FRAME_GAP, "be deep",
   [LIM_R410[1], FRAME_GAP], measure="DEPTH", number=num(None, "1/4", "in"),
   conditions=[("AMOUNT", "not more than 8 in. (~20 cm) wide")])
RS("st.r410-5", "R410", qt("R410", "The intent of this rule is to make sure the BUMPER wood is properly supported",
                           "are not considered “structure/frame” of the ROBOT."), "IS", REQ_R410, "intent", [REQ_R410])
# READING: R410 "≤¼ in. deep or not more than 8 in. wide": either way meets it, on two measures: the depth bound bites
# only while the width is over 8 in. (patterns: a gap no deeper than A or no wider than B).

# --- ROBOT STRUCTURE (Pass 5 holders for the tables of 8.5-8.6, written before any item they hold)
# READING: the holders the robot tables count on (branch circuits with their PDP/PDH breaker or fuse, the power
# regulating devices and the pneumatics controllers' channels) are written here, before Table 8-1's items.
PDP = part("thing.pdp", "CTR Electronics Power Distribution Panel (PDP)", (R609,), (ROBOT,))
PDH = part("thing.pdh", "REV Robotics Power Distribution Hub (PDH)", (R609,), (ROBOT,))
# READING: the PDH's "non-switchable fused channels" are named so in R615/R617 and numbered 20-22 (a Dimension); their
# fuse is the part of that channel. R608's "non-electrical source of energy" is the kind its allow-list ranges over.
PDP_RIO_TERMINALS = part("thing.pdp-roborio-terminals", "dedicated roboRIO supply terminals on the PDP", (R615,), (PDP,))
PDP_VRM_TERMINALS = part("thing.pdp-vrm-pcm-terminals", "designated VRM/PCM supply terminals at the end of the PDP", (R617,), (PDP,))
PDH_FUSED = part("thing.pdh-non-switchable-fused-channel", "non-switchable fused channel of the PDH", (R615, R617), (PDH,))
PDH_FUSED_IDS = dim("dim.pdh-fused-channel-numbers", "channels 20, 21, 22", (R615, R617), PDH_FUSED, Measure.ID_NUMBER,
                    band(Blank.NOT_STATED, least=IdNumber(20), most=IdNumber(22), exactness=Exactness.EXACT))
PDH_FUSED_FUSE = part("thing.pdh-fused-channel-fuse", "fuse in the fuse holder of a PDH non-switchable fused channel", (R615, R617),
                      (PDH_FUSED,))
BRANCH_CIRCUIT = part("thing.branch-circuit", "branch circuit", (R621, R610), (ROBOT,))
PDP_BREAKER = part("thing.pdp-pdh-breaker", "circuit breaker in the PDP/PDH", (R619, R621), (BRANCH_CIRCUIT,))
PDP_FUSE = part("thing.pdp-pdh-fuse", "fuse in the PDP/PDH", (R620, R621), (BRANCH_CIRCUIT,))
PROTECTION = group("thing.branch-protection", "circuit breaker or fuse on the PDP/PDH", (R621,), (PDP_BREAKER, PDP_FUSE))
PRD = part("thing.power-regulating-device", "power regulating device", (R504,), (ROBOT,))
LOAD = part("thing.electrical-load", "electrical load", (R505,), (ROBOT,))
_mc = (("dmc60", "DMC 60/DMC 60c Motor Controller", "a"), ("jaguar", "Jaguar Motor Controller", "b"),
       ("nidec-controller", "Nidec Dynamo BLDC Motor with Controller (controller)", "c"), ("sd540", "SD540 Motor Controller", "d"),
       ("spark-flex", "Spark Flex Motor Controller", "e"), ("spark", "Spark Motor Controller", "f"),
       ("spark-max", "Spark MAX Motor Controller", "g"), ("talon-fx", "Talon FX Motor Controller", "h"),
       ("talon", "Talon Motor Controller", "i"), ("talon-srx", "Talon SRX Motor Controller", "j"),
       ("venom-controller", "Venom Motor with Controller (controller)", "k"), ("victor-884", "Victor 884 Motor Controller", "l"),
       ("victor-888", "Victor 888 Motor Controller", "m"), ("victor-sp", "Victor SP Motor Controller", "n"),
       ("victor-spx", "Victor SPX Motor Controller", "o"))
MC = {k: part(f"thing.mc-{k}", n, (R504,), (BRANCH_CIRCUIT,)) for k, n, _ in _mc}
INTEGRATED = ("nidec-controller", "talon-fx", "venom-controller")
MC_GENERIC = group("thing.motor-controllers", "motor controllers (other than those for an integral motor only)", (R504, R505),
                   tuple(v for k, v in MC.items() if k not in INTEGRATED))
RELAY = {k: part(f"thing.relay-{k}", n, (R504, R621), (BRANCH_CIRCUIT,)) for k, n in (
    ("spike", "Spike H-Bridge Relay"), ("ad-6m12", "Automation Direct Relay 12A (AD-SSR6M12-DC-200D)"),
    ("ad-6m25", "Automation Direct Relay 25A (AD-SSRM6M25-DC-200D)"), ("ad-6m40", "Automation Direct Relay 40A (AD-SSR6M40-DC-200D)"))}
PDH_SWITCHED = part("thing.pdh-switched-channel", "Power Distribution Hub (PDH) switched channel", (R504,), (ROBOT,))
RELAYS = group("thing.relay-modules", "relay modules", (R504, R505), tuple(RELAY.values()))
PCM = part("thing.pcm", "Pneumatics Control Module (PCM)", (R504,), (BRANCH_CIRCUIT, PDP_VRM_TERMINALS, PDH_FUSED))
PH = part("thing.ph", "Pneumatic Hub (PH)", (R504,), (BRANCH_CIRCUIT, PDP_VRM_TERMINALS, PDH_FUSED))
VRM = part("thing.vrm", "CTR Electronics Voltage Regulator Module (VRM)", (R616, R621), (BRANCH_CIRCUIT, PDP_VRM_TERMINALS, PDH_FUSED))
VRM_12V2A = part("thing.vrm-12v-2a-output", "12V 2A output of a VRM", (R616,), (VRM,))
RPM = part("thing.rpm", "REV Radio Power Module (RPM)", (R616,), (PDP_VRM_TERMINALS, PDH_FUSED))
ROBORIO = part("thing.roborio", "roboRIO", (R701, R615), (PDP_RIO_TERMINALS, PDH_FUSED), Count(1))
RADIO = part("thing.wireless-bridge", "Vivid Hosting wireless bridge (VH-109)", (R702, R616), (VRM_12V2A, RPM, PDP_VRM_TERMINALS, PDH_FUSED),
             Count(1))
PNEU_CTRL = group("thing.pneumatics-controllers", "pneumatics controllers (PCM, PH)", (R504, R505), (PCM, PH))
PC_CHANNEL = part("thing.pneumatics-controller-channel", "solenoid channel of a PCM or PH", (R505,), (PCM, PH))
PC_COMP_OUT = part("thing.pneumatics-controller-compressor-output", "compressor output of a PCM or PH", (R505, R812), (PCM, PH),
                   Count(1))
LOAD_HOLDERS = (*MC.values(), *RELAY.values(), PDH_SWITCHED, PC_CHANNEL, PC_COMP_OUT, PCM, PH)

# --- 8.5 Motors and actuators
ACTUATOR = part("thing.actuator", "motor or actuator", (R501,), (ROBOT,))
# READING: "COTS computing device" (R602's box: a non-roboRIO device used to process or collect sensor information)
# is a kind inspectors recognise; its definition stays in the quote.
COTS_COMPUTER = part("thing.cots-computing-device", "COTS computing device (non-roboRIO, processes or collects sensor information)",
                     (R501, R602), (ROBOT,))
COTS_SENSOR = part("thing.cots-sensor", "COTS sensor", (R501,), (ROBOT,))
T8_1 = find_table(MD, "Table 8-1")
TEXT["Table 8-1"] = Q["R501"]["text"]
# Which holders each load may sit on (Table 8-2, by its rows; the 8-1 names read as the 8-2 names they match).
_GEN = tuple(MC[k] for k in MC if k not in INTEGRATED)
_ON = {"row1": _GEN, "row2": _GEN, "row3": _GEN + tuple(RELAY.values()),
       "row4": _GEN + tuple(RELAY.values()), "falcon": (MC["talon-fx"],), "kraken": (MC["talon-fx"],),
       "nidec": (MC["nidec-controller"],), "venom": (MC["venom-controller"],)}
_KIND = {1: ("am-9015", "row2"), 2: ("neverest", "row3"), 3: ("am-pg", "row3"), 4: ("redline", "row1"),
         5: ("snow-blower", "row3"), 6: ("banebots", "row1"), 7: ("cim", "row1"), 8: ("falcon-500", "falcon"),
         9: ("kop-automotive", "row3"), 10: ("nidec-dynamo", "nidec"), 11: ("venom", "venom"), 12: ("hd-hex", "row3"),
         13: ("neo", "row1"), 14: ("neo-550", "row1"), 15: ("neo-vortex", "row1"), 16: ("bag", "row2"),
         17: ("mini-cim", "row1"), 18: ("kraken-x60", "kraken"), 19: ("rs775-pro", "row1")}
MOTORS = {}
for _i, (_k, _row) in _KIND.items():
    _r = T8_1["rows"][_i]
    _name = _r["values"][0]
    if _k == "neo":
        MOTORS["neo-rev"] = part("thing.motor-neo-rev-21-1650", f"{_name} (REV-21-1650)", (R501, R505),
                                 (ROBOT, *_ON[_row]))
        MOTORS["neo-am"] = part("thing.motor-neo-am-4258", f"{_name} (am-4258, am-4258a)", (R501, R505), (ROBOT, *_ON[_row]))
        continue
    MOTORS[_k] = part(f"thing.motor-{_k}", _name, (R501, R505), (ROBOT, *_ON[_row]))
NEO = group("thing.motor-neo-brushless", "REV Robotics NEO Brushless", (R501, R505), (MOTORS["neo-rev"], MOTORS["neo-am"]))
SOLENOID_ACT = part("thing.solenoid-actuator", "electrical solenoid actuator or electromagnet", (R501, R505),
                    (ROBOT, *_GEN, *RELAY.values(), PC_CHANNEL))
FAN = part("thing.fan", "fan", (R501, R621), (BRANCH_CIRCUIT,))
HDD_MOTOR = part("thing.hard-drive-motor", "hard drive motor", (R501,), (COTS_COMPUTER,))
VIB_MOTOR = part("thing.vibration-autofocus-motor", "factory installed vibration or autofocus motor", (R501,), (COTS_COMPUTER,))
SERVO = part("thing.servo", "PWM COTS servo", (R501, R506), (ROBOT,))
SENSOR_MOTOR = part("thing.sensor-motor", "motor integral to a COTS sensor", (R501,), (COTS_SENSOR,))
COMPRESSOR = part("thing.compressor", "compressor", (R501, R505, R806), (ROBOT, *RELAY.values(), PC_COMP_OUT))
LINEAR_ACT = part("thing.linear-actuator", "COTS linear actuator", (R501, R505), (ROBOT, *_ON["row4"]))
VALVE = part("thing.pneumatic-solenoid-valve", "pneumatic solenoid valve", (R505, R804), (ROBOT, *RELAY.values(), PC_CHANNEL))
CUSTOM_CIRCUIT = part("thing.custom-circuit", "CUSTOM CIRCUIT", (R505, R614), (BRANCH_CIRCUIT, *_GEN, *RELAY.values(),
                                                                                PDH_SWITCHED, PCM, PH, VRM_12V2A, PDH_FUSED))
SENSOR_UNMODIFIED = pstate("ach.sensor-motor-device-unmodified", "motor integral to a COTS sensor not modified but for mounting",
                           (R501,), SENSOR_MOTOR)
REQ_R501 = judged("req.r501", "only the motors and actuators of Table 8-1", (R501,), ROBOT, Must.ONLY_THESE, among=(ACTUATOR,),
                  involves=(*(own(m) for m in MOTORS.values()), own(SOLENOID_ACT), own(FAN), own(HDD_MOTOR), own(VIB_MOTOR),
                            own(SERVO), own(SENSOR_UNMODIFIED), own(COMPRESSOR), own(LINEAR_ACT)))
_v12 = (measured(SOLENOID_ACT, Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, least=Voltage(12), most=Voltage(12)),)
LIM_R501 = {
    "neo-version": limit("limit.r501-neo-version", "REV-21-1650 v1.0 or v1.1", (R501,), MOTORS["neo-rev"], Measure.VERSION,
                         basis=Basis.STATED_BY_MAKER, least=Version(1, 0), most=Version(1, 1), when=INSP, judged_by=INSPECTORS),
    "solenoid": limit("limit.r501-solenoid-power", "solenoid actuators: rated input power at most 50 W at 12 V", (R501,),
                      SOLENOID_ACT, Measure.POWER, basis=Basis.STATED_BY_MAKER, most=Power(50), when=INSP,
                      conditions=_v12, judged_by=INSPECTORS),
    "solenoid-24": limit("limit.r501-solenoid-24v", "used at 24 V: approved by the manufacturer for 24 V", (R501,), SOLENOID_ACT,
                         Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, least=Voltage(24), when=INSP, judged_by=INSPECTORS,
                         conditions=(measured(SOLENOID_ACT, Measure.VOLTAGE, basis=Basis.SETTING, least=Voltage(24)),)),
    "fan-size": limit("limit.r501-fan-size", "fans no greater than 120 mm (nominal)", (R501,), FAN, Measure.WIDTH,
                      basis=Basis.STATED_BY_MAKER, most=Length(120, "mm"), when=INSP, judged_by=INSPECTORS),
    "fan-power": limit("limit.r501-fan-power", "fans: rated input power at most 10 W at 12 V", (R501,), FAN, Measure.POWER,
                       basis=Basis.STATED_BY_MAKER, most=Power(10), when=INSP, judged_by=INSPECTORS,
                       conditions=(measured(FAN, Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, least=Voltage(12), most=Voltage(12)),)),
    "servo-cost": limit("limit.r501-servo-cost", "PWM COTS servos with a retail cost < $75", (R501,), SERVO, Measure.COST,
                        basis=Basis.STATED_BY_MAKER, most=Money(75, "USD"), edges=Edges.BREAKS, when=INSP, judged_by=INSPECTORS),
    "compressor": limit("limit.r501-compressor-count", "1 compressor", (R501, R804, R806), COMPRESSOR, Measure.COUNT,
                        most=Count(1), per=(Per.EACH_ROBOT,), when=(Stage.ALWAYS,), judged_by=INSPECTORS),
    "linear-12v": limit("limit.r501-linear-actuator-voltage", "COTS linear actuators rated for 12V", (R501,), LINEAR_ACT,
                        Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, least=Voltage(12), most=Voltage(12), when=INSP,
                        judged_by=INSPECTORS),
    "linear-breaker": limit("limit.r501-linear-actuator-breaker", "linear actuators wired downstream of a breaker 20A or less",
                            (R501, R505), PROTECTION, Measure.CURRENT, basis=Basis.STATED_BY_MAKER, most=Current(20),
                            per=(Per.EACH_ITEM, BRANCH_CIRCUIT), when=(Stage.ALWAYS,), judged_by=INSPECTORS,
                            conditions=(measured(LINEAR_ACT, Measure.COUNT, least=Count(1), per=(BRANCH_CIRCUIT,)),))}
# READING: Table 8-1 lists kinds by name and part number (names in labels); "REV-21-1650 (v1.0 or v1.1)" bounds that
# part number's version only, so the NEO Brushless is two Things (its REV and AndyMark numbers) in a group Table 8-2
# names. Ratings "continuous duty at 12 volts" are the maker's ratings with a 12 V condition (patterns stall). "1
# compressor" is one Limit with R804-K and R806 (same bound, no cost). The linear actuator's "breaker 20A or less" is
# Table 8-2's "(20A breaker max)" too: one Limit on the circuit's breaker or fuse while a linear actuator is on it.
RS("st.r501-1", "R501", qt("R501", "The only motors and actuators permitted include the following (in any quantity):"),
   "ONLY_THESE", ROBOT, "use", [REQ_R501, ACTUATOR], among=[ACTUATOR.id])
for _i, (_k, _row) in _KIND.items():
    _r = T8_1["rows"][_i]
    _rows = [MOTORS["neo-rev"], MOTORS["neo-am"], NEO, LIM_R501["neo-version"]] if _k == "neo" else [MOTORS[_k]]
    RS(f"st.table-8-1-{_i}", "R501", _r["quote"], "ONLY_THESE", ROBOT, "use", _rows, among=[ACTUATOR.id], object=[REQ_R501])
for _i, _rows, _m, _num in ((20, [SOLENOID_ACT, LIM_R501["solenoid"], LIM_R501["solenoid-24"]], "POWER", num(None, "50", "W")),
                            (21, [FAN, LIM_R501["fan-size"], LIM_R501["fan-power"]], "POWER", num(None, "10", "W")),
                            (22, [HDD_MOTOR, COTS_COMPUTER], "", None), (23, [VIB_MOTOR], "", None),
                            (24, [SERVO, LIM_R501["servo-cost"]], "COST", num(None, "75", "USD", "BREAKS")),
                            (25, [SENSOR_MOTOR, SENSOR_UNMODIFIED, COTS_SENSOR], "", None),
                            (26, [COMPRESSOR, LIM_R501["compressor"]], "COUNT", num(None, "1", "items")),
                            (27, [LINEAR_ACT, LIM_R501["linear-12v"], LIM_R501["linear-breaker"]], "", None)):
    RS(f"st.table-8-1-{_i}", "R501", T8_1["rows"][_i]["quote"], "MUST" if _m else "ONLY_THESE",
       _rows[1].subject if _m else ROBOT, "be", _rows, among=[] if _m else [ACTUATOR.id], measure=_m, number=_num,
       object=[REQ_R501], when=("ALWAYS",) if _i == 26 else INS)
RS("st.r501-2", "R501", qt("R501", "For servos, note that the roboRIO is limited to a max current output of 2.2A on the 6V rail",
                           "see roboRIO Brownout and Understanding Current Draw."), "IS", SERVO, "advice", [],
   scope="OUT_NOT_A_RULE")
RS("st.r501-3", "R501", qt("R501", "AndyMark PG Gearmotors are sold with labeling based on the entire assembly.",
                           "These motors may be used with or without the provided gearbox."), "IS", MOTORS["am-pg"], "labeled",
   [MOTORS["am-pg"]])

PROPULSION = pstate("ach.propulsion-motor", "propulsion motor (enables the ROBOT to move around the FIELD surface)", (R502,), ACTUATOR)
LIM_R502 = limit("limit.r502", "at most 4 propulsion motors", (R502,), PROPULSION, Measure.COUNT, most=Count(4),
                 per=(Per.EACH_ROBOT,), when=INSP, judged_by=INSPECTORS)
RS("st.r502-1", "R502", qt("R502", "A ROBOT may not have more than 4 propulsion motors."), "MUST", PROPULSION, "have",
   [LIM_R502], measure="COUNT", number=num(None, "4", "items"))
RS("st.r502-2", "R502", qt("R502", "A propulsion motor is a motor that enables the ROBOT to move around the FIELD surface.",
                           "without significantly contributing to propulsion."), "IS", PROPULSION, "is", [PROPULSION])
MODIFIED = pstate("ach.motor-modified", "motor, servo, or electric solenoid modified beyond the exceptions of R503", (R503,), ACTUATOR)
LIM_R503 = forbid("limit.r503", "motors, servos, and electric solenoids not modified", (R503,), MODIFIED)
RS("st.r503-1", "R503", qt("R503", "The integral mechanical and electrical system of any motor must not be modified.",
                           "shall not be modified in any way, except as follows:"), "MUST", MODIFIED, "be modified",
   [LIM_R503, MODIFIED], measure="COUNT", number=num(None, "0", "items"))
RS("st.r503-2", "R503", qt("R503", "A. The mounting brackets and/or output shaft/interface may be modified",
                           "K. Maintenance recommended by the manufacturer."), "MAY", MODIFIED, "be modified", [MODIFIED],
   exceptions=[("LEFT_OUT", "A-K")])
RS("st.r503-3", "R503", qt("R503", "The intent of this rule is to allow teams to modify mounting tabs and the like",
                           "compromising the structural integrity of any motor."), "IS", MODIFIED, "intent", [MODIFIED])
# READING: R503's exceptions A-K are what the judged quality "modified beyond the exceptions" leaves out; the list is
# in the quote (inspectors judge a modification against it; no row measures a modification).

PRD_LINK = part("thing.actuator-prd-link", "power regulating device controlling the actuator", (R504,), (ACTUATOR,))
JAGUAR_PWM = pstate("ach.jaguar-pwm-only", "Jaguar connected to PWM only", (R504,), MC["jaguar"])
AD_BIDIR = pstate("ach.automation-direct-relays-bidirectional", "Automation Direct Relays wired together for bi-directional control",
                  (R504,), RELAY["ad-6m12"])
REQ_R504 = {"list": judged("req.r504", "only these power regulating devices", (R504,), ROBOT, Must.ONLY_THESE, among=(PRD,),
                           involves=(*(own(MC[k]) for k in MC if k != "jaguar"), own(JAGUAR_PWM), *(own(r) for r in RELAY.values()),
                                     own(PDH_SWITCHED), own(PCM), own(PH))),
            "nidec": judged("req.r504-nidec", "Nidec Dynamo controller for its integral actuator only", (R504,),
                            MC["nidec-controller"], Must.ONLY_THESE, among=(LOAD,), involves=(own(MOTORS["nidec-dynamo"]),)),
            "talon-fx": judged("req.r504-talon-fx", "Talon FX for its integral Falcon 500 or Kraken X60 only", (R504,),
                               MC["talon-fx"], Must.ONLY_THESE, among=(LOAD,),
                               involves=(own(MOTORS["falcon-500"]), own(MOTORS["kraken-x60"]))),
            "venom": judged("req.r504-venom", "Venom controller for its integral motor only", (R504,), MC["venom-controller"],
                            Must.ONLY_THESE, among=(LOAD,), involves=(own(MOTORS["venom"]),)),
            "pdh": judged("req.r504-pdh-switched", "PDH switched channel for non-actuator CUSTOM CIRCUITS only", (R504,),
                          PDH_SWITCHED, Must.ONLY_THESE, among=(LOAD,), involves=(own(CUSTOM_CIRCUIT),))}
LIM_R504 = (limit("limit.r504-controlled", "each actuator controlled by a power regulating device", (R504,), PRD_LINK,
                  Measure.COUNT, least=Count(1), per=(ACTUATOR,), excludes=(SERVO, FAN, SENSOR_MOTOR, HDD_MOTOR, VIB_MOTOR),
                  when=INSP, judged_by=INSPECTORS),
            forbid("limit.r504-ad-bidirectional", "Automation Direct Relays not wired together for bi-directional control",
                   (R504,), AD_BIDIR))
RS("st.r504-1", "R504", qt("R504", "With the exception of servos, fans, or motors integral to sensors of COTS computing devices permitted in R501, each actuator must be controlled by a power regulating device."),
   "MUST", PRD_LINK, "be controlled", [LIM_R504[0], PRD_LINK], measure="COUNT", number=num("1", None, "items"),
   exceptions=[("LEFT_OUT", "servos, fans, or motors integral to sensors of COTS computing devices")])
RS("st.r504-2", "R504", qt("R504", "The only power regulating devices for actuators permitted on the ROBOT include:",
                           "b. Pneumatic Hub (P/N REV-11-1852)."), "ONLY_THESE", ROBOT, "use",
   [REQ_R504["list"], PRD, *MC.values(), JAGUAR_PWM, *RELAY.values(), PDH_SWITCHED, PCM, PH], among=[PRD.id],
   object=[MC_GENERIC, RELAYS, PNEU_CTRL])
for _k, _q in (("nidec", "c. Nidec Dynamo, BLDC Motor with Controller to control integral actuator only (P/N 840205-000, am-3740)"),
               ("talon-fx", "for controlling integral Falcon 500 or Kraken X60 only,"),
               ("venom", "k. Venom Motor with Controller (P/N BDC-10001) for controlling integral motor only,"),
               ("pdh", "c. Power Distribution Hub (PDH) switched channel (P/N REV-11-1850) for controlling non-actuator CUSTOM CIRCUITS only,")):
    RS(f"st.r504-{_k}-1", "R504", qt("R504", _q), "ONLY_THESE", REQ_R504[_k].actor, "control", [REQ_R504[_k]],
       among=[LOAD.id])
RS("st.r504-3", "R504", qt("R504", "Note: The Automation Direct Relays are single directional.",
                           "they may not be wired together in an attempt to provide bi-directional control."), "MUST",
   AD_BIDIR, "be wired", [LIM_R504[1], AD_BIDIR], measure="COUNT", number=num(None, "0", "items"))
# READING: R504 "motors integral to sensors of COTS computing devices" read with R501's hard drive and vibration
# motors resident in COTS computing devices: those, servos and fans need no power regulating device.

# R505 / Table 8-2: column allow-lists, noted counts, and the default "1 and only 1 electrical load".
T8_2 = find_table(MD, "Table 8-2")
TEXT["Table 8-2"] = " ".join(r["quote"] for r in T8_2["rows"])
T8_2_SRC = table_source("Table 8-2", "Power regulating device allotments")
_row = {1: [MOTORS[k] for k in ("redline", "banebots", "cim", "neo-rev", "neo-am", "neo-550", "neo-vortex", "mini-cim", "rs775-pro")],
        2: [MOTORS["am-9015"], MOTORS["bag"]],
        3: [MOTORS[k] for k in ("am-pg", "kop-automotive", "neverest", "snow-blower", "hd-hex")], 4: [LINEAR_ACT],
        5: [MOTORS[k] for k in ("falcon-500", "nidec-dynamo", "venom", "kraken-x60")], 6: [COMPRESSOR], 7: [VALVE],
        8: [SOLENOID_ACT], 9: [CUSTOM_CIRCUIT]}
ALL_LOADS = group("thing.loads-all", "electrical loads of Table 8-2", (R505,), tuple(x for v in _row.values() for x in v))
UNNOTED_MC = group("thing.loads-unnoted-motor-controller", "loads Table 8-2 does not note for a motor controller", (R505,),
                   tuple(_row[1] + _row[4] + _row[5]))
UNNOTED_RELAY = group("thing.loads-unnoted-relay", "loads Table 8-2 does not note for a relay module", (R505,),
                      tuple(_row[3] + _row[4] + _row[6]))
UNNOTED_PC = group("thing.loads-unnoted-pneumatics-controller", "loads Table 8-2 does not note for a pneumatics controller",
                   (R505,), tuple(_row[6]))
ROW2, ROW3 = (group(f"thing.loads-table-8-2-row-{n}", f"Table 8-2 loads, row {n}", (R505, T8_2_SRC), tuple(_row[n]))
              for n in (2, 3))
PER_CHANNEL = group("thing.loads-per-channel", "pneumatic solenoid valves and electric solenoids", (R505, T8_2_SRC),
                    (VALVE, SOLENOID_ACT))
_srcs = (R505, T8_2_SRC)
REQ_R505 = {"mc": judged("req.r505-motor-controller", "loads a motor controller may control", _srcs, MC_GENERIC, Must.ONLY_THESE,
                         among=(LOAD,), involves=tuple(own(x) for n in (1, 2, 3, 4, 8, 9) for x in _row[n])),
            "relay": judged("req.r505-relay", "loads a relay module may control", _srcs, RELAYS, Must.ONLY_THESE, among=(LOAD,),
                            involves=tuple(own(x) for n in (3, 4, 6, 7, 8, 9) for x in _row[n])),
            "pc": judged("req.r505-pneumatics-controller", "loads a pneumatics controller may control", _srcs, PNEU_CTRL,
                         Must.ONLY_THESE, among=(LOAD,), involves=tuple(own(x) for n in (6, 7, 8, 9) for x in _row[n]))}
LIM_R505 = {
    "mc-default": limit("limit.r505-motor-controller-default", "a motor controller driving an un-noted load: 1 load only", _srcs,
                        ALL_LOADS, Measure.COUNT, most=Count(1), per=(MC_GENERIC,), when=INSP, judged_by=INSPECTORS,
                        conditions=(measured(UNNOTED_MC, Measure.COUNT, least=Count(1), per=(MC_GENERIC,)),)),
    "relay-default": limit("limit.r505-relay-default", "a relay module driving an un-noted load: 1 load only", _srcs, ALL_LOADS,
                           Measure.COUNT, most=Count(1), per=(RELAYS,), when=INSP, judged_by=INSPECTORS,
                           conditions=(measured(UNNOTED_RELAY, Measure.COUNT, least=Count(1), per=(RELAYS,)),)),
    "pc-default": limit("limit.r505-compressor-output-default", "the compressor output drives 1 load", _srcs, ALL_LOADS,
                        Measure.COUNT, most=Count(1), per=(PC_COMP_OUT,), when=INSP, judged_by=INSPECTORS),
    "row2": limit("limit.r505-row-2", "up to 2 per controller (AndyMark 9015, VEXpro BAG)", _srcs, ROW2, Measure.COUNT,
                  most=Count(2), per=(MC_GENERIC,), when=INSP, judged_by=INSPECTORS),
    "row3": limit("limit.r505-row-3", "up to 2 per controller (AndyMark PG, KOP Automotive, NeveRest, Snow Blower, HD Hex)", _srcs,
                  ROW3, Measure.COUNT, most=Count(2), per=(MC_GENERIC,), when=INSP, judged_by=INSPECTORS),
    "channel": limit("limit.r505-per-channel", "1 per channel (valves, electric solenoids)", _srcs, PER_CHANNEL, Measure.COUNT,
                     most=Count(1), per=(PC_CHANNEL,), when=INSP, judged_by=INSPECTORS)}
INTEGRAL_ONLY = {k: judged(f"req.r505-{k}-integrated", f"{MOTORS[k].label}: its integrated controller only", _srcs, MOTORS[k],
                           Must.ONLY_THESE, among=(PRD,), involves=(own(c),))
                 for k, c in (("falcon-500", MC["talon-fx"]), ("kraken-x60", MC["talon-fx"]),
                              ("nidec-dynamo", MC["nidec-controller"]), ("venom", MC["venom-controller"]))}
RS("st.r505-1", "R505", qt("R505", "Each power regulating device may control electrical loads per Table 8-2."), "ONLY_THESE",
   MC_GENERIC, "control", [REQ_R505["mc"], REQ_R505["relay"], REQ_R505["pc"], LOAD, ALL_LOADS], among=[LOAD.id],
   object=[x.id for v in _row.values() for x in v] + [NEO.id, MC_GENERIC.id, RELAYS.id, PNEU_CTRL.id, PC_CHANNEL.id,
                                                       PC_COMP_OUT.id, ROW2.id, ROW3.id, PER_CHANNEL.id, *(v.id for v in LIM_R505.values()),
                                                       *(r.id for r in INTEGRAL_ONLY.values()), "limit.r501-linear-actuator-breaker"])
RS("st.r505-2", "R505", qt("R505", "Unless otherwise noted, each power regulating device shall control 1 and only 1 electrical load."),
   "MUST", ALL_LOADS, "control", [LIM_R505["mc-default"], LIM_R505["relay-default"], LIM_R505["pc-default"], UNNOTED_MC,
                                  UNNOTED_RELAY, UNNOTED_PC], measure="COUNT", number=num(None, "1", "items"))
for _n in range(1, 10):
    _q = T8_2["rows"][_n]["quote"]
    _rows = {1: [], 2: [LIM_R505["row2"], ROW2], 3: [LIM_R505["row3"], ROW3], 4: [],
             5: list(INTEGRAL_ONLY.values()), 6: [], 7: [LIM_R505["channel"], PER_CHANNEL], 8: [LIM_R505["channel"]], 9: []}[_n]
    _num = num(None, "2", "items") if _n in (2, 3) else num(None, "1", "items") if _n in (7, 8) else None
    S(f"st.table-8-2-{_n}", "Table 8-2", _q, "MUST" if _num else "ONLY_THESE", _rows[0].subject if _num else MC_GENERIC,
      "control", among=[] if _num else [PRD.id] if _n == 5 else [LOAD.id], measure="COUNT" if _num else "", number=_num, when=["INSPECTION"],
      rows=_rows or [REQ_R505["mc"]], object=[x.id for x in _row[_n]] + [REQ_R505["mc"].id, REQ_R505["relay"].id, REQ_R505["pc"].id]
      + ([LIM_R505[k].id for k in ("mc-default", "relay-default", "pc-default")] if _n == 1 else []))
# READING: Table 8-2: each column is an allow-list for that kind of device (actor the device group, among the load
# kind); each load is part_of every device kind its row says "Yes" for. "Up to 2 per controller" is per row; "(1 per
# channel)" counts on the PCM/PH channel; "(multiple)" sets no count; "(integrated controller only)" is an allow-list
# each way (R504-c, -h, -k). The default "1 and only 1" is per device: all loads at most 1 while an un-noted load is
# on it (patterns noted). Table 8-2's names are read as Table 8-1's (VEXpro BAG = VEX BAG; WCP = West Coast Products;
# KOP Automotive Motors = Current/former KOP automotive motors; Electric Solenoids = electrical solenoid actuators).

SERVO_LINK = part("thing.servo-connection", "servo's connection", (R506,), (SERVO,))
SERVO_POINT = part("thing.servo-connection-point", "servo connection point", (R506,), (ROBOT,))
_sp = {k: part(f"thing.servo-point-{k}", n, (R506,) + ((R621,) if w is BRANCH_CIRCUIT else ()), (w,)) for k, n, w in (
    ("roborio-pwm", "PWM ports on the roboRIO", ROBORIO),
    ("spartan-pwm", "PWM ports on a WCP Spartan Sensor Board (WCP-0045)", ROBOT),
    ("servo-power-module", "REV Robotics Servo Power Module (REV-11-1144)", BRANCH_CIRCUIT))}
REQ_R506 = judged("req.r506", "servos connected only to these", (R506,), SERVO, Must.ONLY_THESE, among=(SERVO_POINT,),
                  involves=tuple(own(v) for v in _sp.values()))
LIM_R506 = limit("limit.r506", "each servo connected to 1 of them", (R506,), SERVO_LINK, Measure.COUNT, least=Count(1),
                 most=Count(1), per=(SERVO,), when=INSP, judged_by=INSPECTORS)
RS("st.r506-1", "R506", qt("R506", "Servos must be connected to, and only to, 1 of the following:",
                           "C. REV Robotics Servo Power Module (P/N REV-11-1144)."), "ONLY_THESE", SERVO, "be connected",
   [REQ_R506, SERVO_POINT, *_sp.values()], among=[SERVO_POINT.id])
RS("st.r506-2", "R506", qt("R506", "Servos must be connected to, and only to, 1 of the following:"), "MUST", SERVO_LINK,
   "be connected", [LIM_R506, SERVO_LINK], measure="COUNT", number=num("1", "1", "items"))

# --- 8.6 Power distribution (section sentence: "apply at all times while at the event": Stage.ALWAYS, citing 8.6)
AL = (Stage.ALWAYS,)
ALS = ("ALWAYS",)
S("st.8.6-1", "8.6", qt("8.6", "In order to maintain safety, the rules in this section apply at all times while at the event, not just while the ROBOT is on the FIELD for MATCHES."),
  "IS", ROBOT, "applies", when=["ALWAYS"], rows=["@citing"])


def plim(i, label, srcs, subject, measure, **kw):
    kw.setdefault("when", AL)
    kw.setdefault("judged_by", INSPECTORS)
    return limit(i, label, (*srcs, S8_6), subject, measure, **kw)


def pjudged(i, label, srcs, actor, must=Must.MUST, **kw):
    kw.setdefault("when", AL)
    return judged(i, label, (*srcs, S8_6), actor, must, **kw)


SLA = pstate("ach.battery-sla", "non-spillable sealed lead acid (SLA) battery", (R601,), BATTERY)
RECT = pstate("ach.battery-rectangular", "battery rectangular in shape", (R601,), BATTERY)
NUTBOLT = pstate("ach.battery-nut-and-bolt-terminals", "battery terminals nut and bolt style", (R601,), BATTERY)
_v20h = (measured(BATTERY, Measure.DURATION, basis=Basis.STATED_BY_MAKER, least=Duration(72000), most=Duration(72000)),)
LIM_R601 = {
    "count": plim("limit.r601-count", "1 and only 1 ROBOT battery", (R601,), BATTERY, Measure.COUNT, least=Count(1), most=Count(1),
                  per=(Per.EACH_ROBOT,)),
    "volt": plim("limit.r601-a", "nominal voltage 12V", (R601,), BATTERY, Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER,
                 least=Voltage(12), most=Voltage(12)),
    "cap": plim("limit.r601-b", "nominal capacity at 20-hour discharge rate 17Ah to 18.2Ah", (R601,), BATTERY, Measure.CHARGE,
                basis=Basis.STATED_BY_MAKER, least=Charge(17, "Ah"), most=Charge(Fraction(91, 5), "Ah"), conditions=_v20h),
    "len": plim("limit.r601-d-length", "nominal 7.1 in. long, +/- .1 in.", (R601,), BATTERY, Measure.LENGTH,
                least=inch(Fraction(71, 10)), most=inch(Fraction(71, 10)), tolerance=inch(Fraction(1, 10))),
    "wid": plim("limit.r601-d-width", "nominal 3 in. wide, +/- .1 in.", (R601,), BATTERY, Measure.WIDTH, least=inch(3), most=inch(3),
                tolerance=inch(Fraction(1, 10))),
    "hgt": plim("limit.r601-d-height", "nominal 6.6 in. high, +/- .1 in.", (R601,), BATTERY, Measure.HEIGHT,
                least=inch(Fraction(33, 5)), most=inch(Fraction(33, 5)), tolerance=inch(Fraction(1, 10))),
    "wt": plim("limit.r601-e", "nominal weight 11 lbs. to 14.5 lbs.", (R601,), BATTERY, Measure.MASS, basis=Basis.STATED_BY_MAKER,
               least=Mass(11, "lb"), most=Mass(Fraction(29, 2), "lb"))}
REQ_R601 = {k: pjudged(f"req.r601-{k}", label, (R601,), ROBOT, demands=(instate(st_),)) for k, label, st_ in (
    ("sla", "the battery is a non-spillable sealed lead acid battery", SLA), ("c", "battery shape rectangular", RECT),
    ("f", "battery terminals nut and bolt style", NUTBOLT))}
RS("st.r601-1", "R601", qt("R601", "The only legal source of electrical energy for the ROBOT during the competition, the ROBOT battery, must be 1 and only 1 non-spillable sealed lead acid (SLA) battery with the following specifications:"),
   "MUST", BATTERY, "be", [LIM_R601["count"], REQ_R601["sla"], SLA], when=ALS, measure="COUNT", number=num("1", "1", "items"))
for _it, _q, _k, _m, _num in (("A", "A. Nominal voltage: 12V", "volt", "VOLTAGE", num("12", "12", "V")),
                              ("B", "B. Nominal capacity at 20-hour discharge rate: minimum 17Ah, maximum 18.2Ah", "cap", "CHARGE", num("17", "18.2", "Ah")),
                              ("E", "E. Nominal weight: 11lbs. to 14.5 lbs. (~5 kg. to 6.5 kg.)", "wt", "MASS", num("11", "14.5", "lb"))):
    RS(f"st.r601-{_it.lower()}-1", "R601", qt("R601", _q), "MUST", BATTERY, "be", [LIM_R601[_k]], when=ALS, item=_it,
       measure=_m, number=_num, conditions=[("AMOUNT", "at 20-hour discharge rate")] if _it == "B" else [])
RS("st.r601-d-1", "R601", qt("R601", "D. Nominal Dimensions: 7.1 in. x 3 in. x 6.6 in., +/- .1 in. for each dimension"), "MUST",
   BATTERY, "measure", [LIM_R601["len"], LIM_R601["wid"], LIM_R601["hgt"]], when=ALS, item="D", measure="LENGTH",
   number=num("7.1", "7.1", "in"))
RS("st.r601-c-1", "R601", qt("R601", "C. Shape: Rectangular"), "MUST", BATTERY, "be", [REQ_R601["c"], RECT], when=ALS, item="C",
   demand=["STATE"])
RS("st.r601-f-1", "R601", qt("R601", "F. Terminals: Nut and bolt style") + " ... " +
   qt("R601", "\"Nut and bolt style\" refers to any style battery terminal where the connector is secured to the battery using a threaded fastener."),
   "MUST", BATTERY, "have", [REQ_R601["f"], NUTBOLT], when=ALS, item="F", demand=["STATE"])
RS("st.r601-2", "R601", qt("R601", "Examples of batteries which meet these criteria include:", "Duracell Ultra Battery (P/N DURA12-18NB)."),
   "IS", SLA, "examples", [SLA], when=ALS)
RS("st.r601-3", "R601", qt("R601", "Batteries should be charged in accordance with manufacturer’s specification."), "IS", BATTERY,
   "charged", [], when=ALS, scope="OUT_EVENT")
# READING: R601-B's "at 20-hour discharge rate" is the rating's condition (a Measured DURATION 20 h of the maker's
# rating, as a rating's voltage is); D's three sizes read as length x width x height, each with its +/- .1 in.

USB_PACK = part("thing.usb-battery-pack", "COTS USB battery pack", (R602,), (ROBOT,))
USB_PORT = part("thing.usb-battery-pack-port", "output port of a COTS USB battery pack", (R602,), (USB_PACK,))
INTEGRAL_BATTERY = part("thing.integral-battery", "battery integral to a COTS computing device or self-contained camera", (R602,),
                        (COTS_COMPUTER,))
COIN_CELL = part("thing.coin-cell", "coin cell battery powering CMOS/RTC features", (R602,), (ROBOT,))
OTHER_BATTERIES = group("thing.other-batteries", "batteries permitted by R602", (R602,), (USB_PACK, INTEGRAL_BATTERY, COIN_CELL))
COTS_PERIPHERAL = part("thing.cots-peripheral", "peripheral COTS input or output device connected to a COTS computing device", (R602,),
                       (COTS_COMPUTER,))
POWERED_BY = part("thing.battery-powered-device", "device powered by a battery", (R602,), (ROBOT,))
LIM_R602 = (plim("limit.r602-energy", "USB battery packs 100Wh or less", (R602,), USB_PACK, Measure.ENERGY,
                 basis=Basis.STATED_BY_MAKER, most=Energy(100, "Wh")),
            plim("limit.r602-voltage", "USB battery pack output 5V", (R602,), USB_PORT, Measure.VOLTAGE,
                 basis=Basis.STATED_BY_MAKER, least=Voltage(5), most=Voltage(5)),
            plim("limit.r602-current", "5 Amp max output per port", (R602,), USB_PORT, Measure.CURRENT, basis=Basis.STATED_BY_MAKER,
                 most=Current(5)))
REQ_R602 = (pjudged("req.r602-use", "R602 batteries power only COTS computing devices and their peripherals", (R602,),
                    OTHER_BATTERIES, Must.ONLY_THESE, among=(POWERED_BY,), involves=(own(COTS_COMPUTER), own(COTS_PERIPHERAL))),
            pjudged("req.r602-a", "securely fastened to the ROBOT", (R602,), OTHER_BATTERIES),
            pjudged("req.r602-b", "connected only using unmodified COTS cables", (R602,), OTHER_BATTERIES))
RS("st.r602-1", "R602", qt("R602", "COTS USB battery packs with a capacity of 100Wh or less (20000mAh at 5V) and 5V, 5 Amp max output per port,"),
   "MUST", USB_PACK, "have", [*LIM_R602, USB_PACK, USB_PORT], when=ALS, measure="ENERGY", number=num(None, "100", "Wh"))
RS("st.r602-2", "R602", qt("R602", "batteries integral to and part of a COTS computing device or self-contained camera",
                           "may be used to power COTS computing devices and any peripheral COTS input or output devices connected to the COTS computing device provided they are:"),
   "ONLY_THESE", OTHER_BATTERIES, "power", [REQ_R602[0], OTHER_BATTERIES, INTEGRAL_BATTERY, COIN_CELL, COTS_PERIPHERAL, POWERED_BY],
   when=ALS, among=[POWERED_BY.id])
RS("st.r602-a-1", "R602", qt("R602", "A. securely fastened to the ROBOT,"), "MUST", OTHER_BATTERIES, "be fastened", [REQ_R602[1]],
   when=ALS, item="A", demand=JUDGED_)
RS("st.r602-b-1", "R602", qt("R602", "B. connected only using unmodified COTS cables, and"), "MUST", OTHER_BATTERIES, "be connected",
   [REQ_R602[2]], when=ALS, item="B", demand=JUDGED_)
RS("st.r602-c-1", "R602", qt("R602", "C. charged according to manufacturer recommendations."), "MUST", OTHER_BATTERIES, "be charged",
   [], when=ALS, item="C", scope="OUT_EVENT")
RS("st.r602-3", "R602", qt("R602", "A COTS computing device is a non-roboRIO device used to process or collect sensor information"),
   "IS", COTS_COMPUTER, "is", [COTS_COMPUTER], when=ALS)
BATTERY_KIND = part("thing.battery-kind", "battery", (R605,), (ROBOT,))
REQ_R605 = pjudged("req.r605", "no batteries other than those allowed per R601 and R602", (R605,), ROBOT, Must.ONLY_THESE,
                   among=(BATTERY_KIND,), involves=(own(BATTERY), own(USB_PACK), own(INTEGRAL_BATTERY), own(COIN_CELL)))
RS("st.r605-1", "R605", qt("R605", "No batteries other than those allowed per R601 and R602 are allowed on the ROBOT, whether or not they are being used to supply power."),
   "ONLY_THESE", ROBOT, "have", [REQ_R605, BATTERY_KIND], when=ALS, among=[BATTERY_KIND.id])
RS("st.r605-2", "R605", qt("R605", "For example, teams may not use additional batteries as extra weight on their ROBOTS."), "IS",
   REQ_R605, "example", [REQ_R605], when=ALS)
REQ_R606 = pjudged("req.r606", "ROBOT battery secured so it will not dislodge", (R606,), ROBOT, involves=(own(BATTERY),))
RS("st.r606-1", "R606", qt("R606", "The ROBOT battery must be secured such that it will not dislodge during vigorous ROBOT interaction including if the ROBOT is turned over or placed in any arbitrary orientation."),
   "MUST", ROBOT, "secure", [REQ_R606], when=ALS, demand=JUDGED_)
MAIN_BREAKER = part("thing.main-breaker", "main 120A circuit breaker", (R609, R612), (ROBOT,))
TERMINAL_INSULATION = pjudged("req.r607", "battery, main breaker and connection terminals fully insulated", (R607,), ROBOT,
                              involves=(own(BATTERY), own(MAIN_BREAKER)))
RS("st.r607-1", "R607", qt("R607", "Each electrical terminal on the ROBOT battery, main breaker, and their connections (lugs, stripped wire ends, etc.) to the wire must be fully insulated at all times."),
   "MUST", ROBOT, "insulate", [TERMINAL_INSULATION], when=ALS, demand=JUDGED_)
ENERGY_SOURCE = part("thing.non-electrical-energy-source", "non-electrical source of energy stored at the start of a MATCH", (R608,),
                     (ROBOT,))
_es = {k: part(f"thing.energy-{k}", n, (R608,), (ROBOT,)) for k, n in (
    ("compressed-air", "compressed air stored in the pneumatic system (charged per R806 and R807)"),
    ("altitude", "change in the altitude of the ROBOT center of gravity"), ("deformation", "deformation of ROBOT parts"),
    ("gas-shocks", "closed-loop COTS pneumatic (gas) shocks"), ("air-wheels", "air-filled (pneumatic) wheels"))}
REQ_R608 = pjudged("req.r608", "non-electrical energy only from these sources", (R608,), ROBOT, Must.ONLY_THESE,
                   among=(ENERGY_SOURCE,), involves=tuple(own(v) for v in _es.values()))
RS("st.r608-1", "R608", qt("R608", "Non-electrical sources of energy used by the ROBOT (i.e., stored at the start of a MATCH) shall come only from the following sources:",
                           "E. air-filled (pneumatic) wheels."), "ONLY_THESE", ROBOT, "use", [REQ_R608, ENERGY_SOURCE, *_es.values()],
   when=ALS, among=[ENERGY_SOURCE.id])

ANDERSON_PAIR = part("thing.anderson-sb-connector-pair", "Anderson Power Products 2-pole SB connector pair", (R609,), (ROBOT,))
PDD = group("thing.power-distribution-device", "power distribution device (PDP or PDH)", (R609,), (PDP, PDH))
MAIN_BREAKER_KIND = part("thing.main-breaker-model", "main breaker model", (R609,), (ROBOT,))
MAIN_WIRE = part("thing.main-power-wire", "wire connecting the battery, SB connectors, main breaker and PDP/PDH", (R609,), (ROBOT,))
_mb = {k: part(f"thing.main-breaker-{k}", n, (R609,), (ROBOT,)) for k, n in (
    ("cooper-bussman", "Cooper Bussman CB185-120, CB185F-120, CB285-120, CB285F-120, CB285120F"),
    ("optifuse", "Optifuse 153120, 253120"))}
LIM_R609 = (plim("limit.r609-connector-pair", "a single pair of SB connectors", (R609,), ANDERSON_PAIR, Measure.COUNT,
                 least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,)),
            plim("limit.r609-main-breaker", "the 1 main 120A breaker", (R609,), MAIN_BREAKER,
                 Measure.COUNT, least=Count(1), per=(Per.EACH_ROBOT,)),
            plim("limit.r612-only-120a", "the only 120A circuit breaker on the ROBOT", (R609, R612), MAIN_BREAKER,
                 Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,)),
            plim("limit.r609-main-breaker-rating", "main breaker 120A", (R609,), MAIN_BREAKER, Measure.CURRENT,
                 basis=Basis.STATED_BY_MAKER, least=Current(120), most=Current(120)),
            plim("limit.r609-pdd", "the 1 power distribution device", (R609,), PDD, Measure.COUNT, least=Count(1), most=Count(1),
                 per=(Per.EACH_ROBOT,)),
            plim("limit.r609-wire", "6 AWG copper wire or larger", (R609,), MAIN_WIRE, Measure.WIRE_GAUGE, most=WireGauge(6)))
REQ_R609 = (pjudged("req.r609-breaker-model", "main breaker of these models", (R609,), ROBOT, Must.ONLY_THESE,
                    among=(MAIN_BREAKER_KIND,), involves=tuple(own(v) for v in _mb.values())),
            pjudged("req.r609-pdd-model", "PDP or PDH", (R609,), ROBOT, Must.ONLY_THESE, among=(PDD,),
                    involves=(own(PDP), own(PDH))),
            pjudged("req.r609-copper", "main power wire copper, no additional devices or modifications", (R609,), ROBOT,
                    involves=(own(MAIN_WIRE),)),
            pjudged("req.r609-sb", "SB type connectors only (not SBS or other SB parts)", (R609,), ROBOT, involves=(own(ANDERSON_PAIR),)))
RS("st.r609-1", "R609", qt("R609", "The 1 ROBOT battery, a single pair of Anderson Power Products (or APP) 2-pole SB type connectors,"),
   "MUST", ANDERSON_PAIR, "be", [LIM_R609[0], ANDERSON_PAIR, REQ_R609[3]], when=ALS, measure="COUNT", number=num("1", "1", "items"),
   object=[BATTERY])
RS("st.r609-2", "R609", qt("R609", "the 1 main 120-Amp (120A) surface mount circuit breaker (Cooper Bussman P/N CB185-120, CB185F-120, CB285-120 CB285F-120, CB285120F or Optifuse P/N 153120, 253120),"),
   "MUST", MAIN_BREAKER, "be", [LIM_R609[1], LIM_R609[2], LIM_R609[3], MAIN_BREAKER, REQ_R609[0], MAIN_BREAKER_KIND, *_mb.values()], when=ALS,
   measure="CURRENT", number=num("120", "120", "A"))
RS("st.r609-3", "R609", qt("R609", "and the 1 power distribution device (CTR Electronics Power Distribution Panel, PDP, P/N am-2856, 217-4244, 14-806880 or REV Robotics Power Distribution Hub, PDH, P/N REV-11-1850)"),
   "MUST", PDD, "be", [LIM_R609[4], REQ_R609[1], PDD, PDP, PDH], when=ALS, measure="COUNT", number=num("1", "1", "items"))
RS("st.r609-4", "R609", qt("R609", "shall be connected with 6 AWG (7 SWG or 16 mm2) copper wire or larger, with no additional devices or modifications (with the exception of monitoring circuitry permitted by R625), as shown in Figure 8-9."),
   "MUST", MAIN_WIRE, "be", [LIM_R609[5], MAIN_WIRE, REQ_R609[2]], when=ALS, measure="WIRE_GAUGE", number=num(None, "6", "AWG"))
RS("st.r609-5", "R609", qt("R609", "“SB type” refers to SB type only", "The pink connectors included in the CRESCENDO KOP mate with the red SB50 connector."),
   "MUST", ROBOT, "use", [REQ_R609[3]], when=ALS, demand=JUDGED_)

PDD_LOAD_TERMINALS = part("thing.pdd-load-terminal-pair", "protected 12VDC WAGO connector pair (load terminals) of the PDP/PDH",
                          (R610,), (BRANCH_CIRCUIT,))
RADIO_SUPPLY = group("thing.radio-power-device", "device supplying power to the wireless bridge (VRM or RPM)", (R617,), (VRM, RPM))
LIM_R610 = plim("limit.r610", "each circuit sourced solely by a single protected PDP/PDH load terminal pair", (R610,),
                PDD_LOAD_TERMINALS, Measure.COUNT, least=Count(1), most=Count(1), per=(BRANCH_CIRCUIT,))
REQ_R610 = pjudged("req.r610-m6", "circuits not powered from the M6 cap screws", (R610,), ROBOT, Must.MUST_NOT,
                   involves=(own(PDD),))
RS("st.r610-1", "R610", qt("R610", "All circuits, with the exceptions of those listed in R615 and R617, must connect to, and have power sourced solely by, a single protected 12VDC WAGO connector pair (i.e. the load terminals, as shown in Figure 8-9) of the PDP/PDH, not the M6 cap screws."),
   "MUST", PDD_LOAD_TERMINALS, "connect to", [LIM_R610, PDD_LOAD_TERMINALS, REQ_R610], when=ALS, measure="COUNT",
   number=num("1", "1", "items"), exceptions=[("ELSEWHERE", "those listed in R615 and R617")], object=[BRANCH_CIRCUIT])
# READING: R610's excepted circuits (roboRIO R615, wireless bridge supply R617) are not branch circuits: the roboRIO and
# the VRM/RPM supply have holders of their own below.
ISOLATED = pjudged("req.r611", "wiring and devices electrically isolated from the ROBOT frame", (R611,), ROBOT)
FRAME_RES = plim("limit.r611-resistance", "more than 120Ω between the APP connector posts and any point on the ROBOT", (R611,),
                 FRAME, Measure.RESISTANCE, least=Resistance(120), edges=Edges.BREAKS)
RS("st.r611-1", "R611", qt("R611", "All wiring and electrical devices shall be electrically isolated from the ROBOT frame. The ROBOT frame must not be used to carry electrical current."),
   "MUST", ROBOT, "isolate", [ISOLATED], when=ALS, demand=JUDGED_)
RS("st.r611-2", "R611", qt("R611", "Compliance with this rule is checked by observing a", "and any point on the ROBOT."),
   "MUST", FRAME, "measure", [FRAME_RES], when=ALS, measure="RESISTANCE", number=num("120", None, "ohm", "BREAKS"))
RS("st.r611-3", "R611", qt("R611", "All legal motor controllers with metal cases are electrically isolated.",
                           "to ensure compliance with this rule."), "IS", ISOLATED, "explained", [ISOLATED], when=ALS)
REQ_R612 = pjudged("req.r612", "120A circuit breaker quickly and safely accessible from the exterior", (R612,), ROBOT,
                   involves=(own(MAIN_BREAKER),))
RS("st.r612-1", "R612", qt("R612", "The 120A circuit breaker must be quickly and safely accessible from the exterior of the ROBOT."),
   "MUST", ROBOT, "be accessible", [REQ_R612], when=ALS, demand=JUDGED_)
RS("st.r612-2", "R612", qt("R612", "This is the only 120A circuit breaker allowed on the ROBOT."), "MUST", MAIN_BREAKER, "be the only",
   [LIM_R609[2]], when=ALS, measure="COUNT", number=num(None, "1", "items"))
RS("st.r612-3", "R612", qt("R612", "Examples considered not “quickly and safely accessible”", "(e.g. it’s unlikely to be hit by a NOTE during game play)."),
   "IS", REQ_R612, "examples", [REQ_R612], when=ALS)
REQ_R613 = pjudged("req.r613", "PDP/PDH, wiring and circuit breakers visible for inspection", (R613,), ROBOT, involves=(own(PDD),))
RS("st.r613-1", "R613", qt("R613", "The PDP/PDH, associated wiring, and all circuit breakers must be visible for inspection.") + " ... " +
   qt("R613", "“Visible for inspection” does not require that the items be visible when the ROBOT is in STARTING CONFIGURATION"),
   "MUST", ROBOT, "be visible", [REQ_R613], when=ALS, demand=JUDGED_)
RS("st.r614-1", "R614", qt("R614", "Any active electrical item that is not an actuator (specified in R501) or core control system item (specified in R710) is considered a CUSTOM CIRCUIT."),
   "IS", CUSTOM_CIRCUIT, "is", [CUSTOM_CIRCUIT], when=ALS)
RS("st.r614-2", "R614", qt("R614", "CUSTOM CIRCUITS shall not produce voltages exceeding 24V."), "MUST", CIRCUITRY, "produce",
   [LIM_R203_I, CIRCUITRY], when=ALS, measure="VOLTAGE", number=num(None, "24", "V"), object=[CUSTOM_CIRCUIT])

SUPPLY_POINT = part("thing.supply-point", "supply terminals a device is powered from", (R615, R617), (ROBOT,))
REQ_R615 = pjudged("req.r615", "roboRIO power input on the PDP dedicated terminals or a PDH fused channel", (R615,), ROBORIO,
                   Must.ONLY_THESE, among=(SUPPLY_POINT,), involves=(own(PDP_RIO_TERMINALS), own(PDH_FUSED)))
LIM_FUSED_10A = plim("limit.r615-r617-fuse", "10A fuse in a PDH fused channel powering the roboRIO or the radio supply",
                     (R615, R617), PDH_FUSED_FUSE, Measure.CURRENT, basis=Basis.STATED_BY_MAKER, least=Current(10), most=Current(10),
                     per=(Per.EACH_ITEM, PDH_FUSED),
                     conditions=(measured(group("thing.pdh-fused-channel-loads", "roboRIO or wireless bridge supply on a fused channel",
                                                (R615, R617), (ROBORIO, VRM, RPM)), Measure.COUNT, least=Count(1), per=(PDH_FUSED,)),))
RS("st.r615-1", "R615", qt("R615", "The roboRIO power input must be connected to either: A. the dedicated supply terminals on the PDP shown in Figure 8-10 or"),
   "ONLY_THESE", ROBORIO, "be connected", [REQ_R615, ROBORIO, PDP_RIO_TERMINALS, SUPPLY_POINT], when=ALS, among=[SUPPLY_POINT.id])
RS("st.r615-b-1", "R615", qt("R615", "B. the terminals of 1 of the non-switchable fused channels on the PDH (20,21,22) with a 10A fuse installed in the associated fuse holder."),
   "MUST", PDH_FUSED_FUSE, "be", [LIM_FUSED_10A, PDH_FUSED, PDH_FUSED_IDS, PDH_FUSED_FUSE, "thing.pdh-fused-channel-loads"], when=ALS,
   item="B", measure="CURRENT", number=num("10", "10", "A"))
RPM_ETHERNET = part("thing.rpm-ethernet-to-rio-port", "Ethernet cable from a REV RPM to the wireless bridge's RIO port", (R616,), (RPM,))
REQ_R616 = pjudged("req.r616", "wireless bridge power from a VRM 12V 2A output, an RPM, or the R617 ports", (R616,), RADIO,
                   Must.ONLY_THESE, among=(SUPPLY_POINT,), involves=(own(VRM_12V2A), own(RPM_ETHERNET), own(PDP_RIO_TERMINALS),
                                                                     own(PDH_FUSED)))
RADIO_ON_VRM = group("thing.vrm-12v-2a-loads", "loads on a VRM 12V 2A output", (R616,), (RADIO, CUSTOM_CIRCUIT))
LIM_R616 = plim("limit.r616-only-load", "the radio the only load on the VRM 12V 2A terminals", (R616,), RADIO_ON_VRM, Measure.COUNT,
                most=Count(1), per=(VRM_12V2A,))
RS("st.r616-1", "R616", qt("R616", "The wireless bridge (radio) power must be supplied by either:",
                           "C. directly from the PDP or PDH ports described in R617."), "ONLY_THESE", RADIO, "be supplied",
   [REQ_R616, VRM_12V2A, RPM_ETHERNET, RADIO, VRM, RPM], when=ALS, among=[SUPPLY_POINT.id])
RS("st.r616-2", "R616", qt("R616", "and must be the only load connected to those terminals or"), "MUST", RADIO_ON_VRM, "be the only load",
   [LIM_R616, RADIO_ON_VRM], when=ALS, measure="COUNT", number=num(None, "1", "items"))
RS("st.r616-3", "R616", qt("R616", "Note that this prohibits using any other active POE injector device to power the radio",
                           "into an Ethernet cable plugged into the radio port labeled “RIO.”"), "IS", REQ_R616, "explained",
   [REQ_R616], when=ALS)
REQ_R617 = (pjudged("req.r617", "radio supply device on the PDP designated terminals or a PDH fused channel", (R617,), RADIO_SUPPLY,
                    Must.ONLY_THESE, among=(SUPPLY_POINT,), involves=(own(PDP_VRM_TERMINALS), own(PDH_FUSED))),
            pjudged("req.r617-pdp-loads", "only the radio supply and a single PCM or PH on the PDP designated terminals", (R617,),
                    PDP_VRM_TERMINALS, Must.ONLY_THESE, among=(LOAD,), involves=(own(VRM), own(RPM), own(PCM), own(PH))))
PDP_TERM_PC = plim("limit.r617-single-pcm", "a single PCM or PH on the PDP designated terminals", (R617,), PNEU_CTRL, Measure.COUNT,
                   most=Count(1), per=(PDP_VRM_TERMINALS,))
FUSED_LOADS = group("thing.pdh-fused-channel-all-loads", "loads on a PDH fused channel", (R617,), (VRM, RPM, PCM, PH, CUSTOM_CIRCUIT))
LIM_R617_ONLY = plim("limit.r617-only-load", "no other electrical load on the radio supply's PDH channel", (R617,), FUSED_LOADS,
                     Measure.COUNT, most=Count(1), per=(PDH_FUSED,),
                     conditions=(measured(RADIO_SUPPLY, Measure.COUNT, least=Count(1), per=(PDH_FUSED,)),))
RS("st.r617-1", "R617", qt("R617", "The device supplying power to the wireless bridge per R616 must be connected to either: A. the designated supply terminals at the end of the PDP, as shown in Figure 8-13."),
   "ONLY_THESE", RADIO_SUPPLY, "be connected", [REQ_R617[0], RADIO_SUPPLY, PDP_VRM_TERMINALS], when=ALS, among=[SUPPLY_POINT.id])
RS("st.r617-2", "R617", qt("R617", "With the exception of a single CTR Electronics Pneumatics Control Module (PCM, P/N am-2858) or REV Robotics Pneumatic Hub (PH, P/N REV-11-1852), no other electrical load shall be connected to these PDP terminals."),
   "MUST", PNEU_CTRL, "be connected", [REQ_R617[1], PDP_TERM_PC], when=ALS, measure="COUNT", number=num(None, "1", "items"))
RS("st.r617-b-1", "R617", qt("R617", "B. the terminals of 1 of the non-switchable fused channels on the PDH (20,21,22) with a 10A fuse installed in the associated fuse holder. No other electrical load shall be connected to that channel."),
   "MUST", FUSED_LOADS, "be connected", [LIM_R617_ONLY, FUSED_LOADS, LIM_FUSED_10A], when=ALS, item="B", measure="COUNT",
   number=num(None, "1", "items"), object=[PDH_FUSED, PDH_FUSED_IDS, PDH_FUSED_FUSE, "thing.pdh-fused-channel-loads", SUPPLY_POINT])
RS("st.r617-3", "R617", qt("R617", "Please reference Vivid Hosting’s 2024 FIRST Championship Radio page for wireless bridge wiring information."),
   "IS", RADIO, "reference", [], when=ALS, scope="OUT_NOT_A_RULE")
PDD_TERMINAL = part("thing.pdd-terminal", "terminal on the PDP/PDH", (R618,), (PDP, PDH))
WIRE_END = part("thing.wire-end-in-terminal", "wire inserted into a PDP/PDH terminal", (R618,), (PDD_TERMINAL,))
LIM_R618 = plim("limit.r618", "only 1 wire to each PDP/PDH terminal", (R618,), WIRE_END, Measure.COUNT, most=Count(1),
                per=(PDD_TERMINAL,))
RS("st.r618-1", "R618", qt("R618", "Only 1 wire shall be connected to each terminal on the PDP/PDH."), "MUST", WIRE_END, "be connected",
   [LIM_R618, PDD_TERMINAL, WIRE_END], when=ALS, measure="COUNT", number=num(None, "1", "items"))
RS("st.r618-2", "R618", qt("R618", "If multi-point distribution of circuit power is needed",
                           "and the single main lead inserted into the terminal to power the circuit."), "IS", LIM_R618,
   "explained", [LIM_R618], when=ALS)
_brk = {k: part(f"thing.breaker-{k}", n, (R619,), (BRANCH_CIRCUIT,)) for k, n in (
    ("snap-action-vb3a-at2a", "Snap Action VB3-A Series or AT2-A, terminal style F57"),
    ("snap-action-mx5", "Snap Action MX5-A or MX5-L Series"), ("rev-ato", "REV Robotics ATO auto-resetting breaker"))}
REQ_R619 = pjudged("req.r619", "only these circuit breakers in the PDP/PDH", (R619,), PDD, Must.ONLY_THESE, among=(PDP_BREAKER,),
                   involves=tuple(own(v) for v in _brk.values()))
LIM_R619 = plim("limit.r619", "PDP/PDH breakers 40A rating or lower", (R619,), PDP_BREAKER, Measure.CURRENT,
                basis=Basis.STATED_BY_MAKER, most=Current(40))
RS("st.r619-1", "R619", qt("R619", "The only circuit breakers permitted for use in the PDP/PDH are:",
                           "C. REV Robotics ATO auto-resetting breakers 40A rating or lower."), "ONLY_THESE", PDD, "use",
   [REQ_R619, *_brk.values()], when=ALS, among=[PDP_BREAKER.id])
RS("st.r619-2", "R619", qt("R619", "A. Snap Action VB3-A Series or AT2-A, terminal style F57, 40A rating or lower,"), "MUST",
   PDP_BREAKER, "be rated", [LIM_R619], when=ALS, measure="CURRENT", number=num(None, "40", "A"))
ATM_FUSE = pstate("ach.fuse-atm-style", "mini automotive blade fuse (ATM style)", (R620,), PDP_FUSE)
PDP_FUSE_HOLDER = part("thing.pdp-fuse-holder", "PDP fuse holder (value printed on it)", (R620,), (PDP,))
FUSE_PCM = pstate("ach.pdh-fuse-powering-pcm-ph", "PDH fuse powering a PCM or PH", (R620,), PDP_FUSE)
REQ_R620 = (pjudged("req.r620-atm", "only mini automotive blade fuses (ATM style) in the PDP/PDH", (R620,), PDD, Must.ONLY_THESE,
                    among=(PDP_FUSE,), involves=(own(ATM_FUSE),)),
            pjudged("req.r620-a", "PDP fuses matching the value printed on the fuse holder", (R620,), ROBOT,
                    involves=(own(PDP_FUSE), own(PDP_FUSE_HOLDER))))
LIM_R620 = (plim("limit.r620-b", "PDH fuses 15A or lower", (R620,), PDP_FUSE, Measure.CURRENT, basis=Basis.STATED_BY_MAKER,
                 most=Current(15), excludes=(FUSE_PCM,), conditions=(measured(PDH, Measure.COUNT, least=Count(1), per=(Per.EACH_ROBOT,)),)),
            plim("limit.r620-b-pcm", "a single 20A fuse for powering a PCM or PH", (R620,), FUSE_PCM, Measure.COUNT,
                 most=Count(1), per=(Per.EACH_ROBOT,)),
            plim("limit.r620-b-pcm-rating", "the PCM/PH fuse at most 20A", (R620,), FUSE_PCM, Measure.CURRENT,
                 basis=Basis.STATED_BY_MAKER, most=Current(20)))
RS("st.r620-1", "R620", qt("R620", "The only fuses permitted for use in the PDP/PDH are mini automotive blade fuses (ATM style) with the following values:"),
   "ONLY_THESE", PDD, "use", [REQ_R620[0], ATM_FUSE], when=ALS, among=[PDP_FUSE.id])
RS("st.r620-a-1", "R620", qt("R620", "A. for the PDP, values matching the value printed on the device’s corresponding fuse holder and"),
   "MUST", ROBOT, "match", [REQ_R620[1], PDP_FUSE_HOLDER], when=ALS, item="A", demand=JUDGED_)
RS("st.r620-b-1", "R620", qt("R620", "B. for the PDH, 15A or lower with the exception of a single 20A fuse for powering a PCM or PH."),
   "MUST", PDP_FUSE, "be rated", [*LIM_R620, FUSE_PCM], when=ALS, item="B", measure="CURRENT", number=num(None, "15", "A"))
RS("st.r620-2", "R620", qt("R620", "Note that these fuses must be pressed very firmly to seat properly. Improper seating can cause a device to reboot upon impact."),
   "IS", ATM_FUSE, "advice", [], when=ALS, scope="OUT_NOT_A_RULE")
# READING: R620-B is a PDH rule: the 15A bound holds on a ROBOT with a PDH (condition: a PDH on the ROBOT), the PCM/PH
# fuse left out of it and bounded on its own (one of them, at most 20A).

# R621 / Table 8-3
T8_3 = find_table(MD, "Table 8-3")
T8_3_SRC = table_source("Table 8-3", "Branch circuit protection requirements")
ALL_MC = group("thing.motor-controllers-all", "motor controllers", (R621,), tuple(MC.values()))
PC_COMPRESSOR = pstate("ach.pneumatics-controller-with-compressor", "PCM/PH controlling the compressor", (R621,), PNEU_CTRL,
                       conditions=(measured(COMPRESSOR, Measure.COUNT, least=Count(1), per=(PC_COMP_OUT,)),))
VRM_RADIO = pstate("ach.vrm-powering-radio", "VRM powering the wireless bridge", (R621,), VRM,
                   conditions=(measured(RADIO, Measure.COUNT, least=Count(1), per=(VRM_12V2A,)),))
KRAKEN_DOWNSTREAM = pstate("ach.downstream-of-kraken-adapter", "device downstream of a Kraken X60 Powerpole adapter board (WCP-1380)",
                           (R621,), LOAD)
ADDITIONAL = group("thing.additional-vrm-pcm-ph", "VRM, PCM and PH (Table 8-3 'Additional ...' row)", (R621,), (VRM, PCM, PH))
SERVO_PM = _sp["servo-power-module"]
_t83 = ((1, ALL_MC, 40, 1), (2, CUSTOM_CIRCUIT, 40, None), (3, RELAY["ad-6m40"], 40, 1), (4, FAN, 20, None),
        (5, RELAY["spike"], 20, 1), (6, RELAY["ad-6m25"], 20, 1), (7, PNEU_CTRL, 20, 1), (8, SERVO_PM, 20, 1),
        (9, ADDITIONAL, 20, 3), (10, RELAY["ad-6m12"], 10, 1))
CIRCUIT_DEVICES = (ALL_MC, CUSTOM_CIRCUIT, *RELAY.values(), FAN, PNEU_CTRL, SERVO_PM, VRM)
LIM_R621 = {"one": plim("limit.r621-one-protection", "1 and only 1 circuit breaker or fuse per branch circuit", (R621,),
                        PROTECTION, Measure.COUNT, least=Count(1), most=Count(1), per=(BRANCH_CIRCUIT,))}
for _n, _dev, _amps, _qty in _t83:
    _row = T8_3["rows"][_n]
    _srcs = (R621, T8_3_SRC)
    _cond_dev = PC_COMPRESSOR if _n == 7 else _dev
    LIM_R621[f"{_n}-a"] = plim(f"limit.r621-row-{_n}-rating", f"{_row['values'][0][:60]}: breaker or fuse up to {_amps}A", _srcs,
                               PROTECTION, Measure.CURRENT, basis=Basis.STATED_BY_MAKER, most=Current(_amps),
                               per=(Per.EACH_ITEM, BRANCH_CIRCUIT),
                               conditions=(measured(_cond_dev, Measure.COUNT, least=Count(1), per=(BRANCH_CIRCUIT,)),))
    if _qty:
        LIM_R621[f"{_n}-q"] = plim(f"limit.r621-row-{_n}-quantity", f"{_row['values'][0][:60]}: {_qty} per breaker", _srcs,
                                   _cond_dev, Measure.COUNT, most=Count(_qty), per=(BRANCH_CIRCUIT,),
                                   excludes=(VRM_RADIO, PC_COMPRESSOR) if _n == 9 else ())
    _others = tuple(d for d in CIRCUIT_DEVICES if d is not _dev and not (_n == 9 and d in (PNEU_CTRL, VRM))
                    and not (_n == 7 and d is PNEU_CTRL))
    LIM_R621[f"{_n}-o"] = plim(f"limit.r621-row-{_n}-no-other", f"no other electrical load on the breaker of a {_row['values'][0][:40]}",
                               _srcs, group(f"thing.r621-row-{_n}-other-loads", f"loads other than Table 8-3 row {_n}", _srcs, _others),
                               Measure.COUNT, most=Count(0), per=(BRANCH_CIRCUIT,), excludes=(KRAKEN_DOWNSTREAM,),
                               conditions=(measured(_cond_dev, Measure.COUNT, least=Count(1), per=(BRANCH_CIRCUIT,)),))
    S(f"st.table-8-3-{_n}", "Table 8-3", _row["quote"], "MUST", PROTECTION, "be rated", measure="CURRENT",
      number=num(None, str(_amps), "A"), conditions=[("AMOUNT", _row["values"][0])], when=["ALWAYS"],
      rows=[v for k, v in LIM_R621.items() if k.startswith(f"{_n}-")] + [LIM_R621[f"{_n}-o"].subject],
      object=[_dev] + [r for r in (_cond_dev,) if r is PC_COMPRESSOR])
RS("st.r621-1", "R621", qt("R621", "Each branch circuit must be protected by 1 and only 1 circuit breaker or fuse on the PDP/PDH per Table 8-3."),
   "MUST", PROTECTION, "protect", [LIM_R621["one"], PROTECTION, PDP_BREAKER, PDP_FUSE, BRANCH_CIRCUIT, ALL_MC, ADDITIONAL,
                                   PC_COMPRESSOR], when=ALS, measure="COUNT", number=num("1", "1", "items"),
   object=[v.id for k, v in LIM_R621.items() if k != "one"] + [v.subject.id for k, v in LIM_R621.items() if k.endswith("-o")])
RS("st.r621-2", "R621", qt("R621", "No other electrical load can be connected to the breaker or fuse supplying this circuit with the exception of devices downstream of a Kraken X60 Powerpole adapter board (WCP-1380)."),
   "MUST", ROBOT, "connect", [KRAKEN_DOWNSTREAM, *(v for k, v in LIM_R621.items() if k.endswith("-o"))], when=ALS,
   measure="COUNT", number=num(None, "0", "items"), exceptions=[("LEFT_OUT", "devices downstream of a Kraken X60 Powerpole adapter board")],
   object=[VRM_RADIO, SERVO_PM, VRM, FAN, *RELAY.values()])
RS("st.r621-3", "R621", qt("R621", "This rule does not prohibit the use of smaller value breakers in the PDP/PDH or any fuses or breakers within CUSTOM CIRCUITS for additional protection."),
   "MAY", PROTECTION, "use", [LIM_R621["one"]], when=ALS)
# READING: Table 8-3: per row, the breaker or fuse rating while that kind is on the circuit, the quantity per breaker
# ("No limit": none), and "No other electrical load" as: while that kind is on the circuit, no other kind is (devices
# downstream of a Kraken X60 Powerpole adapter left out). "Additional VRM (non-radio)/Additional PCM/PH (non-compressor)":
# a VRM powering the radio and a PCM/PH with the compressor are left out of the "3 total" (they have their own rows).

# R622 / Table 8-4
T8_4 = find_table(MD, "Table 8-4")
T8_4_SRC = table_source("Table 8-4", "Breaker and wire sizing")
WIRE = part("thing.wire", "wire of a branch circuit", (R622,), (BRANCH_CIRCUIT,))
WIRE_EXEMPT = pstate("ach.wire-part-of-device", "wire recommended by the device manufacturer or originally attached to a legal device",
                     (R622, R624), WIRE)
_conn = {5: ("wire-pdp-terminals-to-vrm-pcm", "wire between the PDP dedicated terminals and the VRM/RPM or PCM/PH", PDP_VRM_TERMINALS),
         6: ("wire-compressor-output", "compressor output wire from the PCM/PH", PC_COMP_OUT),
         7: ("wire-pdh-to-pcm-ph", "wire between the PDH and PCM/PH", PDH),
         8: ("wire-to-roborio", "wire between the PDP/PDH and the roboRIO", ROBORIO),
         9: ("wire-pdh-to-vrm-rpm", "wire between the PDH and VRM/RPM", PDH),
         10: ("wire-kraken-adapter-circuit", "wire of a Kraken x60 Powerpole Adapter protected circuit", ROBOT),
         13: ("wire-vrm-2a", "wire of a VRM 2A circuit", VRM),
         14: ("wire-roborio-pwm", "roboRIO PWM port output wire", ROBORIO),
         15: ("wire-signal-level", "SIGNAL LEVEL circuit wire", ROBOT)}
CONN_WIRES = {n: part(f"thing.{i}", label, (R622, T8_4_SRC), (w,)) for n, (i, label, w) in _conn.items()}
SIGNAL_DIM = dim("dim.signal-level-current", "SIGNAL LEVEL: draw ≤1A continuous, source incapable of delivering >1A",
                 (R622, T8_4_SRC, gloss("SIGNAL LEVEL")), CONN_WIRES[15], Measure.CURRENT,
                 band(Blank.NOT_STATED, most=Current(1), exactness=Exactness.EXACT))
_bands = {1: (PDP_BREAKER, 31, 40), 2: (PDP_BREAKER, 21, 30), 3: (PDP_BREAKER, 6, 20), 4: (PDP_FUSE, 11, 20),
          11: (PDP_BREAKER, None, 5), 12: (PDP_FUSE, None, 10)}
_gauge = {1: 12, 2: 14, 3: 18, 4: 18, 5: 18, 6: 18, 7: 18, 8: 22, 9: 22, 10: 22, 11: 22, 12: 22, 13: 24, 14: 26, 15: 28}
LIM_R622 = {}
for _n in range(1, 16):
    _r = T8_4["rows"][_n]
    _srcs = (R622, T8_4_SRC)
    if _n in _bands:
        _p, _lo, _hi = _bands[_n]
        LIM_R622[_n] = plim(f"limit.r622-row-{_n}", f"{_r['values'][0][:50]}: {_gauge[_n]} AWG or larger", _srcs, WIRE,
                            Measure.WIRE_GAUGE, most=WireGauge(_gauge[_n]), per=(Per.EACH_ITEM, BRANCH_CIRCUIT),
                            excludes=(WIRE_EXEMPT,),
                            conditions=(measured(_p, Measure.CURRENT, basis=Basis.STATED_BY_MAKER,
                                                 least=Current(_lo) if _lo else Unbounded.UNBOUNDED, most=Current(_hi),
                                                 per=(BRANCH_CIRCUIT,)),))
        _rows = [LIM_R622[_n]]
    else:
        LIM_R622[_n] = plim(f"limit.r622-row-{_n}", f"{_r['values'][0][:50]}: {_gauge[_n]} AWG or larger", _srcs, CONN_WIRES[_n],
                            Measure.WIRE_GAUGE, most=WireGauge(_gauge[_n]), excludes=(WIRE_EXEMPT,))
        _rows = [LIM_R622[_n], CONN_WIRES[_n]] + ([SIGNAL_DIM] if _n == 15 else [])
    S(f"st.table-8-4-{_n}", "Table 8-4", _r["quote"], "MUST", LIM_R622[_n].subject, "be wired", measure="WIRE_GAUGE",
      number=num(None, str(_gauge[_n]), "AWG"), when=["ALWAYS"], rows=_rows, object=[WIRE.id] if _n == 1 else [],
      conditions=[("AMOUNT", _r["values"][0])] if _n in _bands else [])
REQ_R622 = pjudged("req.r622", "circuits wired with appropriately sized insulated copper wire", (R622,), ROBOT, involves=(own(WIRE),))
RS("st.r622-1", "R622", qt("R622", "All circuits shall be wired with appropriately sized insulated copper wire (SIGNAL LEVEL cables don’t have to be copper):"),
   "MUST", ROBOT, "wire", [REQ_R622, WIRE], when=ALS, demand=JUDGED_,
   object=[*(v.id for v in CONN_WIRES.values()), SIGNAL_DIM.id, *(v.id for v in LIM_R622.values())])
RS("st.r622-2", "R622", qt("R622", "Wires that are recommended by the device manufacturer or originally attached to legal devices are considered part of the device and by default legal. Such wires are exempt from this rule."),
   "IS", WIRE_EXEMPT, "exempt", [WIRE_EXEMPT], when=ALS, object=[v.id for v in LIM_R622.values()])
RS("st.r622-3", "R622", qt("R622", "In order to show compliance with these rules, teams should use wire with clearly labeled sizes if possible.",
                           "(e.g. wire samples and evidence that they are the required size)."), "IS", REQ_R622, "advice", [],
   when=ALS, scope="OUT_NOT_A_RULE")
S("st.glossary-signal-level-1", "Glossary SIGNAL LEVEL", TEXT["Glossary SIGNAL LEVEL"], "IS", CONN_WIRES[15], "is",
  measure="CURRENT", number=num(None, "1", "A"), rows=[SIGNAL_DIM])
# READING: Table 8-4: the breaker and fuse bands are each a Limit on the circuit's wire with a condition on that same
# circuit's breaker or fuse (two edges per band); the merged "18 AWG" and "22 AWG" cells are one Limit per band (the
# sanctioned repeat); the named connections are wire Things of their own. Exempt wires are left out copy by copy.

REQ_R623 = pjudged("req.r623", "the entire electrical pathway via appropriately gauged/rated elements", (R623,), ROBOT,
                   involves=(own(BRANCH_CIRCUIT),))
RS("st.r623-1", "R623", qt("R623", "Branch circuits may include intermediate elements such as COTS connectors, splices, COTS flexible/rolling/sliding contacts, and COTS slip rings, as long as the entire electrical pathway is via appropriately gauged/rated elements."),
   "MUST", ROBOT, "be rated", [REQ_R623], when=ALS, demand=JUDGED_)
RS("st.r623-2", "R623", qt("R623", "Slip rings containing mercury are prohibited per R203."), "IS", R203_ITEMS["h"][0], "prohibited",
   [], when=ALS, scope="OUT_NOT_A_RULE")
POS_WIRE = part("thing.wire-positive", "wire on a positive (+) connection", (R624,), (ROBOT,))
NEG_WIRE = part("thing.wire-negative", "wire on the common or negative (-) connection", (R624,), (ROBOT,))
OUTPUT_WIRE = part("thing.wire-variable-polarity-output", "output wire of a relay module, motor controller, or sensor", (R624,), (ROBOT,))
POE_ETHERNET = part("thing.poe-ethernet-cable", "Ethernet cable used in a POE cable", (R624,), (ROBOT,))
_pos = {c: pstate(f"ach.wire-positive-{c.replace(' ', '-')}", f"{c} insulation", (R624,), POS_WIRE) for c in
        ("red", "yellow", "white", "brown", "black with stripe")}
_neg = {c: pstate(f"ach.wire-negative-{c}", f"{c} insulation", (R624,), NEG_WIRE) for c in ("black", "blue")}
REQ_R624 = (pjudged("req.r624-a", "positive connections red, yellow, white, brown, or black-with-stripe", (R624,), ROBOT,
                    Must.ONLY_THESE, among=(POS_WIRE,), involves=tuple(own(v) for v in _pos.values()),
                    excludes=(own(WIRE_EXEMPT), own(POE_ETHERNET), own(CONN_WIRES[15]), own(OUTPUT_WIRE))),
            pjudged("req.r624-b", "common or negative connections black or blue", (R624,), ROBOT, Must.ONLY_THESE,
                    among=(NEG_WIRE,), involves=tuple(own(v) for v in _neg.values()),
                    excludes=(own(WIRE_EXEMPT), own(POE_ETHERNET), own(CONN_WIRES[15]), own(OUTPUT_WIRE))))
RS("st.r624-a-1", "R624", qt("R624", "All non-SIGNAL LEVEL wiring with a constant polarity (i.e., except for outputs of relay modules, motor controllers, or sensors) shall be color-coded along their entire length from the manufacturer as follows:") +
   " ... " + qt("R624", "A. red, yellow, white, brown, or black-with-stripe on the positive (e.g. +24VDC, +12VDC, +5VDC, etc.) connections"),
   "ONLY_THESE", ROBOT, "color", [REQ_R624[0], POS_WIRE, OUTPUT_WIRE, *_pos.values()], when=ALS, item="A", among=[POS_WIRE.id],
   exceptions=[("LEFT_OUT", "SIGNAL LEVEL"), ("LEFT_OUT", "outputs of relay modules, motor controllers, or sensors")])
RS("st.r624-b-1", "R624", qt("R624", "B. black or blue for the common or negative side (-) of the connections"), "ONLY_THESE", ROBOT,
   "color", [REQ_R624[1], NEG_WIRE, *_neg.values()], when=ALS, item="B", among=[NEG_WIRE.id])
RS("st.r624-c-1", "R624", qt("R624", "C. wires that are originally attached to legal devices and any extensions to these wires using the same color as the manufacturer"),
   "IS", REQ_R624[0], "excepted", list(REQ_R624), when=ALS, item="C", exceptions=[("LEFT_OUT", "wires originally attached to legal devices")],
   object=[WIRE_EXEMPT])
RS("st.r624-d-1", "R624", qt("R624", "D. Ethernet cable used in POE cables"), "IS", REQ_R624[0], "excepted", [*REQ_R624, POE_ETHERNET],
   when=ALS, item="D", exceptions=[("LEFT_OUT", "Ethernet cable used in POE cables")])
# READING: R624's colours are qualities of each wire (part states on an allow-list per polarity, patterns colour);
# C's "extensions ... using the same color as the manufacturer" share the exempt wire state with R622's.
MONITORING = pstate("ach.custom-circuit-monitoring", "high impedance voltage or low impedance current monitoring, inconsequential",
                    (R625,), CUSTOM_CIRCUIT)
POWER_PATH_ALTERED = pstate("ach.power-pathway-altered", "CUSTOM CIRCUIT directly altering a power pathway", (R625,), CUSTOM_CIRCUIT)
FILTER_CAP = part("thing.motor-noise-filter-capacitor", "capacitor across the power leads of a motor (noise filter)", (R625,), (ROBOT,))
FILTER_RES = part("thing.pwm-shunt-resistor", "resistor as a shunt load for the PWM signal feeding a servo", (R625,), (ROBOT,))
SIGNAL_FILTER = part("thing.signal-filter", "signal filter", (R625,), (ROBOT,))
NONPOLAR = pstate("ach.filter-capacitor-non-polarized-insulated", "non-polarized, fully insulated capacitor", (R625,), FILTER_CAP)
LIM_R625 = (plim("limit.r625", "CUSTOM CIRCUITS do not directly alter critical power pathways", (R625,), POWER_PATH_ALTERED,
                 Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), excludes=(MONITORING,)),
            plim("limit.r625-filter-capacitance", "filter capacitor 1 µF or less", (R625,), FILTER_CAP, Measure.CAPACITANCE,
                 basis=Basis.STATED_BY_MAKER, most=Capacitance(Fraction(1, 1000000))))
REQ_R625 = pjudged("req.r625-filters", "acceptable signal filters", (R625,), ROBOT, Must.ONLY_THESE, among=(SIGNAL_FILTER,),
                   involves=(own(NONPOLAR), own(FILTER_RES)))
RS("st.r625-1", "R625", qt("R625", "CUSTOM CIRCUITS shall not directly alter the power pathways between the ROBOT battery",
                           "or other elements of the ROBOT control system (items explicitly mentioned in R710)."), "MUST",
   POWER_PATH_ALTERED, "alter", [LIM_R625[0], POWER_PATH_ALTERED], when=ALS, measure="COUNT", number=num(None, "0", "items"))
RS("st.r625-2", "R625", qt("R625", "Custom high impedance voltage monitoring or low impedance current monitoring circuitry connected to the ROBOT’S electrical system is acceptable, if the effect on the ROBOT outputs is inconsequential."),
   "IS", MONITORING, "acceptable", [MONITORING], when=ALS, exceptions=[("LEFT_OUT", "monitoring circuitry")])
RS("st.r625-3", "R625", qt("R625", "A noise filter may be wired across motor leads or PWM leads.",
                           "a resistor may be used as a shunt load for the PWM control signal feeding a servo."), "ONLY_THESE",
   ROBOT, "use", [REQ_R625, LIM_R625[1], FILTER_CAP, FILTER_RES, SIGNAL_FILTER, NONPOLAR], when=ALS, among=[SIGNAL_FILTER.id])

# --- 8.7 Control, command and signals system
CONTROLLER_KIND = part("thing.robot-controller", "programmable ROBOT controller", (R701,), (ROBOT,))
LIM_R701 = (limit("limit.r701-count", "controlled via 1 roboRIO", (R701,), ROBORIO, Measure.COUNT, least=Count(1), most=Count(1),
                  per=(Per.EACH_ROBOT,), when=INSP, judged_by=INSPECTORS),
            limit("limit.r701-image", "roboRIO image version 2024_v2.1 or later", (R701,), ROBORIO, Measure.VERSION,
                  basis=Basis.SETTING, least=Version(2024, 2, 1), when=INSP, judged_by=INSPECTORS))
REQ_R701 = judged("req.r701", "controlled via a NI roboRIO or roboRIO 2.0 (am3000, am3000a)", (R701,), ROBOT, Must.ONLY_THESE,
                  among=(CONTROLLER_KIND,), involves=(own(ROBORIO),))
RS("st.r701-1", "R701", qt("R701", "ROBOTS must be controlled via 1 programmable NI roboRIO or roboRIO 2.0 (P/N am3000 or am3000a, both versions referred to throughout this manual as “roboRIO”),"),
   "MUST", ROBORIO, "control", [LIM_R701[0], REQ_R701, CONTROLLER_KIND], measure="COUNT", number=num("1", "1", "items"))
RS("st.r701-2", "R701", qt("R701", "with image version 2024_v2.1 or later."), "MUST", ROBORIO, "have", [LIM_R701[1]],
   measure="VERSION", number=num("2024.2.1", None, "version"))
RS("st.r701-3", "R701", qt("R701", "There are no rules that prohibit co-processors, provided commands originate from the roboRIO to enable and disable all power regulating devices.",
                           "This includes motor controllers legally wired to the CAN bus."), "IS", REQ_R701, "co-processors", [REQ_R701])
RADIO_KEYED = pstate("ach.radio-configured-team-key", "wireless bridge configured with the encryption key for the team number",
                     (R702,), RADIO)
COMM_DEVICE = part("thing.robot-communication-device", "device communicating to and from the ROBOT during the MATCH", (R702,), (ROBOT,))
REQ_R702 = (judged("req.r702", "only the configured wireless bridge communicates to and from the ROBOT in a MATCH", (R702,), ROBOT,
                   Must.ONLY_THESE, among=(COMM_DEVICE,), involves=(own(RADIO_KEYED),), when=MATCH),
            limit("limit.r702-count", "1 wireless bridge", (R702,), RADIO, Measure.COUNT, least=Count(1), most=Count(1),
                  per=(Per.EACH_ROBOT,), when=INSP, judged_by=INSPECTORS))
RS("st.r702-1", "R702", qt("R702", "1 Vivid Hosting wireless bridge (P/N: VH-109), that has been configured with the appropriate encryption key for your team number at each event, is the only permitted device for communicating to and from the ROBOT during the MATCH."),
   "ONLY_THESE", ROBOT, "communicate", [REQ_R702[0], REQ_R702[1], RADIO_KEYED, COMM_DEVICE, RADIO], when=[p.id for p in MATCH],
   among=[COMM_DEVICE.id])
REQ_R703 = judged("req.r703", "roboRIO Ethernet port connected to the wireless bridge port labeled RIO", (R703,), ROBOT, Must.MUST,
                  involves=(own(ROBORIO), own(RADIO)))
RS("st.r703-1", "R703", qt("R703", "The roboRIO Ethernet port must be connected to the wireless bridge port labeled “RIO” (either directly, via a network switch, via an RPM, or via a CAT5 Ethernet pigtail)."),
   "MUST", ROBOT, "connect", [REQ_R703], demand=JUDGED_)
RS("st.r703-2", "R703", qt("R703", "Note: Placing a switch between the roboRIO and radio may impede the ability for FIELD STAFF to troubleshoot",
                           "as part of troubleshooting efforts."), "IS", REQ_R703, "advice", [], scope="OUT_NOT_A_RULE")
T8_5 = find_table(MD, "Table 8-5")
T8_5_SRC = table_source("Table 8-5", "Open FMS ports")
PORT = {k: part(f"thing.port-{k.lower()}", f"network port used over {k}", (R704, T8_5_SRC), (ROBOT,)) for k in ("UDP", "TCP", "HTTP")}
PORTS = group("thing.network-ports", "network ports used between the ROBOT and the OPERATOR CONSOLE", (R704, T8_5_SRC),
              tuple(PORT.values()))
_entries = []
for _r in T8_5["rows"][1:]:
    _kinds, _nums = _r["values"][0].split(" ", 1)
    _lo, _, _hi = _nums.partition("-")
    _entries.append((tuple(PORT[k] for k in _kinds.split("/")), int(_lo), int(_hi or _lo), _r))
_first = _entries[0]
LIM_R704_PORTS = limit("limit.r704-ports", "only the ports of Table 8-5", (R704, T8_5_SRC), PORTS, Measure.ID_NUMBER,
                       basis=Basis.SETTING, least=IdNumber(_first[1]), most=IdNumber(_first[2]), only=_first[0],
                       or_meets=tuple(Bound(basis=Basis.SETTING, least=IdNumber(lo), most=IdNumber(hi), edges=Edges.ALLOWED,
                                            only=k if len(k) < 3 else ()) for k, lo, hi, _ in _entries[1:]),
                       when=MATCH, judged_by=Judge.FIELD_SYSTEM)
LIM_R704_RATE = limit("limit.r704-bandwidth", "at most 4 Mbits/second", (R704,), ROBOT, Measure.DATA_RATE,
                      most=DataRate(4, "Mbit/s"), when=MATCH, judged_by=Judge.FIELD_SYSTEM)
RS("st.r704-1", "R704", qt("R704", "Communication between the ROBOT and the OPERATOR CONSOLE may not exceed 4 Mbits/second"), "MUST",
   ROBOT, "communicate", [LIM_R704_RATE], when=[p.id for p in MATCH], measure="DATA_RATE", number=num(None, "4", "Mbit/s"))
RS("st.r704-2", "R704", qt("R704", "and is restricted to network ports listed in Table 8-5."), "MUST", PORTS, "use",
   [LIM_R704_PORTS, PORTS, *PORT.values()], when=[p.id for p in MATCH], measure="ID_NUMBER",
   number=num(str(_first[1]), str(_first[2]), "no."))
for _n, (_k, _lo, _hi, _r) in enumerate(_entries, 1):
    S(f"st.table-8-5-{_n}", "Table 8-5", _r["quote"], "MUST", PORTS, "use", measure="ID_NUMBER",
      number=num(str(_lo), str(_hi), "no."), when=[p.id for p in MATCH], rows=[LIM_R704_PORTS] + ([PORTS, *PORT.values()] if _n == 1 else []))
RS("st.r704-3", "R704", qt("R704", "Teams may use these ports as they wish if they do not employ them as outlined above"),
   "IS", LIM_R704_PORTS, "use", [LIM_R704_PORTS], when=[p.id for p in MATCH])
RS("st.r704-4", "R704", qt("R704", "Note that the 4 Mbit limit will be strictly enforced by the wireless bridge.",
                           "at some events wireless conditions may not accommodate this."), "IS", LIM_R704_RATE, "enforced",
   [LIM_R704_RATE], when=[p.id for p in MATCH])
# READING: Table 8-5's protocols are read as printed (UDP, TCP, HTTP): one Limit on the group of the three port kinds,
# each entry a Bound for the kinds it names (patterns port); the designations do not bind (R704's last sentence).
DS_SOFTWARE = thing("thing.driver-station-software", "Driver Station Software", (R705, R901), F.TEAM_EQUIPMENT, ET,
                    part_of=(OPERATOR_CONSOLE,))
REQ_R705 = judged("req.r705", "roboRIO, Driver Station Software and wireless bridge configured for the team number", (R705,), ROBOT,
                  Must.MUST, involves=(own(ROBORIO), own(DS_SOFTWARE), own(RADIO)))
RS("st.r705-1", "R705", qt("R705", "The roboRIO, Driver Station Software, and wireless bridge must be configured to correspond to the correct team number"),
   "MUST", ROBOT, "configure", [REQ_R705, DS_SOFTWARE], demand=JUDGED_)
REQ_R706 = judged("req.r706", "all signals originate from the OPERATOR CONSOLE via the ARENA Ethernet network", (R706,), ROBOT,
                  Must.MUST, involves=(own(OPERATOR_CONSOLE),), when=MATCH)
RS("st.r706-1", "R706", qt("R706", "All signals must originate from the OPERATOR CONSOLE and be transmitted to the ROBOT via the ARENA Ethernet network."),
   "MUST", ROBOT, "originate", [REQ_R706], when=[p.id for p in MATCH], demand=JUDGED_)
WIRELESS_KIND = part("thing.wireless-communication", "wireless communication to, from, or within the ROBOT", (R707,), (ROBOT,))
REQ_R707 = judged("req.r707", "no other wireless communication", (R707,), ROBOT, Must.ONLY_THESE, among=(WIRELESS_KIND,),
                  involves=(own(RADIO_KEYED), own(LOCATION_TAG)))
RS("st.r707-1", "R707", qt("R707", "No form of wireless communication shall be used to communicate to, from, or within the ROBOT, except those required per R702, R706, and tags used for location detection systems if provided by the event."),
   "ONLY_THESE", ROBOT, "communicate", [REQ_R707, WIRELESS_KIND], among=[WIRELESS_KIND.id], object=[LOCATION_TAG])
RS("st.r707-2", "R707", qt("R707", "Devices that employ signals in the visual spectrum (e.g. cameras) and non-RF sensors",
                           "are not wireless communication devices and thus this rule doesn’t apply."), "IS", WIRELESS_KIND,
   "is not", [WIRELESS_KIND])
REQ_R708 = judged("req.r708", "wireless bridge mounted with diagnostic lights visible to FIELD STAFF", (R708,), ROBOT, Must.MUST,
                  involves=(own(RADIO),))
RS("st.r708-1", "R708", qt("R708", "The wireless bridge must be mounted on the ROBOT such that the diagnostic lights are visible to FIELD STAFF."),
   "MUST", ROBOT, "mount", [REQ_R708], demand=JUDGED_)
RS("st.r708-2", "R708", qt("R708", "Teams are encouraged to mount the wireless bridge away from noise generating devices"), "IS",
   REQ_R708, "advice", [], scope="OUT_NOT_A_RULE")
RSL = part("thing.rsl", "ROBOT Signal Light (RSL)", (R709,), (ROBOT,))
RSL_KIND = part("thing.rsl-model", "RSL model", (R709,), (ROBOT,))
RSL_AB = part("thing.rsl-855pb-b12me522", "RSL P/N 855PB-B12ME522", (R709,), (ROBOT,))
RSL_AM = part("thing.rsl-am-3583", "RSL P/N am-3583", (R709,), (ROBOT,))
RSL_SOLID = pstate("ach.rsl-jumpered-solid", "855PB-B12ME522 jumpered between La and Lb for solid light", (R709,), RSL_AB)
LIM_R709 = limit("limit.r709", "at least 1, but no more than 2 RSLs", (R709,), RSL, Measure.COUNT, least=Count(1), most=Count(2),
                 per=(Per.EACH_ROBOT,), when=INSP, judged_by=INSPECTORS)
REQ_R709 = {"model": judged("req.r709-model", "RSL P/N 855PB-B12ME522 and/or am-3583", (R709,), ROBOT, Must.ONLY_THESE,
                            among=(RSL_KIND,), involves=(own(RSL_AB), own(RSL_AM))),
            "a": judged("req.r709-a", "RSL easily visible from 3 ft. away from at least one side", (R709,), ROBOT, Must.MUST,
                        involves=(own(RSL),)),
            "b": judged("req.r709-b", "RSL connected to the RSL supply terminals on the roboRIO", (R709,), ROBOT, Must.MUST,
                        involves=(own(RSL), own(ROBORIO))),
            "c": judged("req.r709-c", "855PB-B12ME522 wired for solid light operation", (R709,), RSL_AB, Must.MUST,
                        demands=(instate(RSL_SOLID),))}
RS("st.r709-1", "R709", qt("R709", "ROBOTS must use at least 1, but no more than 2, diagnostic ROBOT Signal Light (RSL) (P/N 855PB-B12ME522 and/or am-3583)."),
   "MUST", RSL, "use", [LIM_R709, RSL, REQ_R709["model"], RSL_KIND, RSL_AB, RSL_AM], measure="COUNT", number=num("1", "2", "items"))
for _it, _q, _k, _d in (("A", "A. mounted on the ROBOT such that it is easily visible while standing 3 ft. (~ 100 cm) away from at least one side of the ROBOT,", "a", JUDGED_),
                        ("B", "B. connected to the “RSL” supply terminals on the roboRIO, and", "b", JUDGED_),
                        ("C", "C. if using the 855PB-B12ME522, wired for solid light operation, by placing a jumper between the “La” and “Lb” terminals on the light per Figure 8-15.", "c", ["STATE"])):
    RS(f"st.r709-{_it.lower()}-1", "R709", qt("R709", _q), "MUST", REQ_R709[_k].actor, "be", [REQ_R709[_k]] + ([RSL_SOLID] if _k == "c" else []),
       item=_it, demand=_d)
# READING: R709-A's "3 ft." is how inspectors judge visibility (patterns legible): in the quote.
CONTROL_DEVICES = group("thing.control-system-devices", "control system devices of R710", (R710,),
                        (ROBORIO, PDP, PDH, PCM, PH, VRM, RPM, RSL, MAIN_BREAKER, *MC.values(), *RELAY.values(), RADIO,
                         PDP_BREAKER, PDP_FUSE, SERVO_PM, BATTERY))
TAMPERED = pstate("ach.control-device-tampered", "control system device tampered with, modified, or adjusted beyond R710 A-T",
                  (R710,), CONTROL_DEVICES)
LIM_R710 = forbid("limit.r710", "control system devices not tampered with, modified, or adjusted", (R710,), TAMPERED)
DS_MODIFIED = pstate("ach.driver-station-software-modified", "Driver Station Software modified", (R710,), DS_SOFTWARE)
LIM_R710_DS = forbid("limit.r710-driver-station", "Driver Station Software not modified", (R710,), DS_MODIFIED)
RS("st.r710-1", "R710", qt("R710", "The Driver Station Software, roboRIO, PDP/PDH, PCM(s)/PH(s), VRM(s)/RPM(s), RSL, 120A breaker, motor controllers,",
                           "with the following exceptions:"), "MUST", TAMPERED, "be tampered with",
   [LIM_R710, TAMPERED, CONTROL_DEVICES, LIM_R710_DS, DS_MODIFIED], measure="COUNT", number=num(None, "0", "items"))
RS("st.r710-2", "R710", qt("R710", "Please note that the Driver Station Software is a separate application from the Dashboard.",
                           "while teams are expected to customize their Dashboard code."), "IS", DS_MODIFIED, "explained", [DS_MODIFIED])
RS("st.r710-3", "R710", qt("R710", "A. User programmable code in the roboRIO may be customized.", "T. tape may be applied for debris protection."),
   "MAY", TAMPERED, "be modified", [TAMPERED], exceptions=[("LEFT_OUT", "A-T")])
RS("st.r710-4", "R710", qt("R710", "Please note that while repairs are permitted, the allowance is independent of any manufacturer’s warranty.",
                           "please see this OM5P-AC Radio Modification article."), "IS", TAMPERED, "advice", [], scope="OUT_NOT_A_RULE")
# READING: R710's MXP devices (per R713-C) are among the devices it protects; its exceptions A-T are what the judged
# quality "beyond R710 A-T" leaves out (inspectors judge a change against the list in the quote).
REQ_R711 = judged("req.r711", "no 12VDC power or relay/motor controller outputs directly connected to the roboRIO", (R711,), ROBOT,
                  involves=(own(ROBORIO),))
RS("st.r711-1", "R711", qt("R711", "Neither 12VDC power nor relay module or motor controller outputs shall be directly connected to the roboRIO, with the exception of the designated 12VDC input."),
   "MUST_NOT", ROBOT, "connect", [REQ_R711], demand=JUDGED_, exceptions=[("LEFT_OUT", "the designated 12VDC input")])
REQ_R712 = (judged("req.r712", "relay modules, servo controllers and PWM motor controllers connected to roboRIO ports or legal MXP",
                   (R712,), ROBOT, Must.MUST, involves=(own(ROBORIO), own(RELAYS), own(MC_GENERIC))),
            judged("req.r712-other-sources", "not controlled by signals from any other source", (R712,), ROBOT),
            judged("req.r712-nidec", "Nidec Dynamo controller also connected to the roboRIO Digital I/O", (R712,), MC["nidec-controller"],
                   Must.MUST, involves=(own(ROBORIO),)))
RS("st.r712-1", "R712", qt("R712", "Every relay module (per R504-B), servo controller, and PWM motor controller shall be connected to a corresponding port",
                           "or via a legal MXP connection (per R713)."), "MUST", ROBOT, "connect", [REQ_R712[0]], demand=JUDGED_)
RS("st.r712-2", "R712", qt("R712", "They shall not be controlled by signals from any other source,"), "MUST_NOT", ROBOT, "control",
   [REQ_R712[1]], demand=JUDGED_)
RS("st.r712-3", "R712", qt("R712", "with the exception of the Nidec Dynamo motor controller which must also be connected to the roboRIO Digital I/O."),
   "MUST", MC["nidec-controller"], "connect", [REQ_R712[2]], demand=JUDGED_)
MXP_METHOD = part("thing.mxp-connection", "connection of a power regulating device controlled via the MXP", (R713,), (ROBOT,))
MXP_PATH = part("thing.mxp-path", "path from the MXP to one power regulating device", (R713,), (ROBOT,))
_mxp = {k: part(f"thing.mxp-{k}", n, (R713,), (MXP_PATH,)) for k, n in (
    ("pwm-pins", "directly to the MXP PWM pins"), ("passive", "network of PASSIVE CONDUCTORS extending the PWM pins"),
    ("navx", "Kauai Labs navX MXP"), ("navx2", "Kauai Labs navX2 MXP"), ("rcal", "RCAL MXP Daughterboard"),
    ("rioduino", "REV Robotics RIOduino"), ("digit-board", "REV Robotics Digit Board"),
    ("spartan", "West Coast Products Spartan Sensor Board"), ("huskie", "Huskie Robotics HUSKIE 2.0 Board"))}
ACTIVE_IN_PATH = group("thing.mxp-active-devices", "approved ACTIVE DEVICES for MXP control", (R713,),
                       tuple(v for k, v in _mxp.items() if k not in ("pwm-pins", "passive")))
REQ_R713 = judged("req.r713", "MXP-controlled power regulating devices connected by 1 of these methods", (R713,), ROBOT,
                  Must.ONLY_THESE, among=(MXP_METHOD,), involves=tuple(own(v) for v in _mxp.values()))
LIM_R713 = limit("limit.r713-one-active", "via 1 approved ACTIVE DEVICE", (R713,), ACTIVE_IN_PATH, Measure.COUNT, most=Count(1),
                 per=(MXP_PATH,), when=INSP, judged_by=INSPECTORS)
RS("st.r713-1", "R713", qt("R713", "If a motor is controlled via the MXP, its power regulating device must be connected by 1 of the following methods:",
                           "g. Huskie Robotics HUSKIE 2.0 Board"), "ONLY_THESE", ROBOT, "connect",
   [REQ_R713, MXP_METHOD, MXP_PATH, *_mxp.values(), ACTIVE_IN_PATH, LIM_R713], among=[MXP_METHOD.id])
RS("st.r713-2", "R713", qt("R713", "A PASSIVE CONDUCTOR is any device or circuit whose capability is limited to the conduction",
                           "does not prevent other MXP pins from being used in accordance with B."), "IS", _mxp["passive"], "is",
   [_mxp["passive"]])
REQ_R714 = (judged("req.r714", "CAN motor controllers controlled from the roboRIO via PWM or CAN bus", (R714, R718), ROBOT, Must.MUST,
                   involves=(own(ROBORIO),)),
            judged("req.r714-not-both", "not both PWM and CAN wired on the same device", (R714,), ROBOT))
RS("st.r714-1", "R714", qt("R714", "Each CAN motor controller must be controlled with signal inputs sourced from the roboRIO and passed via either a PWM (wired per R713) or CAN bus (either directly or daisy-chained via another CAN bus device) signal,"),
   "MUST", ROBOT, "control", [REQ_R714[0]], demand=JUDGED_)
RS("st.r714-2", "R714", qt("R714", "but both shall not be wired simultaneously on the same device."), "MUST_NOT", ROBOT, "wire",
   [REQ_R714[1]], demand=JUDGED_)
RS("st.r714-3", "R714", qt("R714", "As long as the CAN bus is wired legally so that the heartbeat from the roboRIO is maintained",
                           "star or hub configurations using only PASSIVE CONDUCTORS are permitted.)"), "IS", REQ_R714[0],
   "explained", [REQ_R714[0]])
REQ_R715 = judged("req.r715", "each PCM/PH controlled from the roboRIO via its built-in CAN", (R715,), ROBOT, Must.MUST,
                  involves=(own(PNEU_CTRL), own(ROBORIO)))
RS("st.r715-1", "R715", qt("R715", "Each PCM/PH must be controlled with signal inputs sourced from the roboRIO and passed via a CAN bus connection from the built-in CAN on the roboRIO (either directly or daisy-chained via another CAN bus device)."),
   "MUST", ROBOT, "control", [REQ_R715], demand=JUDGED_)
REQ_R716 = judged("req.r716", "PDP/PDH CAN interface connected to the roboRIO built-in CAN bus", (R716,), ROBOT, Must.MUST,
                  involves=(own(PDD), own(ROBORIO)))
RS("st.r716-1", "R716", qt("R716", "The PDP/PDH CAN interface must be connected to the built-in CAN bus on the roboRIO (either directly or daisy-chained via another CAN bus device)."),
   "MUST", ROBOT, "connect", [REQ_R716], demand=JUDGED_)
REQ_R717 = judged("req.r717", "no device interfering with CAN bus communications", (R717,), ROBOT)
RS("st.r717-1", "R717", qt("R717", "No device that interferes with, alters, or blocks communications among the roboRIO and the PDP/PDH, PCMs/PHs, and/or CAN motor controllers on the bus will be permitted."),
   "MUST_NOT", ROBOT, "interfere", [REQ_R717], demand=JUDGED_)
RS("st.r717-2", "R717", qt("R717", "Only 1 wire should be inserted into each Weidmuller CAN connector terminal."), "IS", REQ_R717,
   "advice", [], scope="OUT_NOT_A_RULE")
CANIVORE = part("thing.canivore", "CTR Electronics CANivore USB-to-CAN adapter (21-678682)", (R718,), (ROBOT,))
RS("st.r718-1", "R718", qt("R718", "Additional CAN bus connections may be added to the roboRIO using the CTR Electronics CANivore"),
   "MAY", ROBOT, "add", [CANIVORE, REQ_R714[0]])
RS("st.r718-2", "R718", qt("R718", "Any additional CAN bus added in this manner satisfies the requirements of R714"), "IS", REQ_R714[0],
   "satisfies", [REQ_R714[0]])
# READING: R718 only permits: the CANivore bus counts as a CAN bus for R714 (its row cites R718); no other row.

# --- 8.8 Pneumatic system (section sentence: "apply at all times while at the event": Stage.ALWAYS, citing 8.8)
S("st.8.8-1", "8.8", qt("8.8", "In order to maintain safety, the rules in this section apply at all times while at the event, not just while the ROBOT is on the FIELD for MATCHES."),
  "IS", ROBOT, "applies", when=["ALWAYS"], rows=["@citing"])


def nlim(i, label, srcs, subject, measure, **kw):
    kw.setdefault("when", AL)
    kw.setdefault("judged_by", INSPECTORS)
    return limit(i, label, (*srcs, S8_8), subject, measure, **kw)


def njudged(i, label, srcs, actor, must=Must.MUST, **kw):
    kw.setdefault("when", AL)
    return judged(i, label, (*srcs, S8_8), actor, must, **kw)


PNEU_ITEM = part("thing.pneumatic-item", "pneumatic system item", (R801, R804), (ROBOT,))
_pi = {k: part(f"thing.pneumatic-{k}", n, (R804,), (ROBOT,)) for k, n in (
    ("vent-plug", "pressure vent plug valve, functionally equivalent to the KOP one"),
    ("relief-valve", "pressure relief valve, functionally equivalent to the KOP one"),
    ("tubing", "pneumatic tubing"), ("transducer", "pressure transducer"), ("gauge", "pressure gauge"),
    ("needle-valve", "passive flow control valve (needle valve)"), ("manifold", "manifold"),
    ("fitting", "connecting fitting (including COTS pneumatic U-tubes)"), ("check-valve", "check valve"),
    ("quick-exhaust", "quick exhaust valve"), ("shutoff-valve", "shutoff valve"), ("regulator", "pressure regulator"),
    ("cylinder", "pneumatic cylinder"), ("linear-actuator", "pneumatic linear actuator"), ("rotary-actuator", "rotary actuator"),
    ("tank", "pneumatic storage tank"), ("filter", "debris or coalescing (water) filter"), ("venturi", "Venturi valve"),
    ("pressure-switch", "Nason pressure switch SM-2B-115R/443"), ("pressure-sensor", "REV Robotics Analog Pressure Sensor REV-11-1107"))}
VALVE_PORT = part("thing.solenoid-valve-port", "solenoid valve NPT, BSPP, or BSPT port", (R804,), (VALVE,))
VALVE_QC = part("thing.solenoid-valve-quick-connect", "solenoid valve integrated quick connect tubing connection", (R804,), (VALVE,))
SHUTOFF_RELIEVING = pstate("ach.shutoff-valve-relieving", "shutoff valve relieving downstream pressure to atmosphere when closed",
                           (R804,), _pi["shutoff-valve"])
CLIPPARD = pstate("ach.tank-white-clippard", "white Clippard tank P/N AVT-PP-41", (R804,), _pi["tank"])
VACUUM_DEVICE = part("thing.vacuum-device", "device that creates a vacuum", (R804,), (ROBOT,))
NOT_PNEU = group("thing.r804-box-devices", "devices R804's box takes out of the pneumatic rules", (R804,),
                 (VACUUM_DEVICE, _es["gas-shocks"], _es["air-wheels"]))
UNUSED_PNEU = pstate("ach.pneumatic-device-unused", "pneumatic device not used as part of a pneumatic system", (R804,), PNEU_ITEM)
REQ_R804 = njudged("req.r804", "only these pneumatic system items", (R801, R804), ROBOT, Must.ONLY_THESE, among=(PNEU_ITEM,),
                   involves=(*(own(v) for k, v in _pi.items() if k != "shutoff-valve"), own(SHUTOFF_RELIEVING), own(VALVE),
                             own(COMPRESSOR)), excludes=(own(NOT_PNEU), own(UNUSED_PNEU)))
LIM_R804 = {
    "relief-set": nlim("limit.r804-b-setting", "relief valve preset or adjustable to 125 psi", (R804,), _pi["relief-valve"],
                       Measure.PRESSURE, basis=Basis.STATED_BY_MAKER, least=Pressure(125, "psi"), most=Pressure(125, "psi")),
    "relief-flow": nlim("limit.r804-b-flow", "relief valve relieving at least 1 scfm", (R804,), _pi["relief-valve"], Measure.FLOW,
                        basis=Basis.STATED_BY_MAKER, least=Flow(1, "scfm")),
    "port": nlim("limit.r804-c-port", "solenoid valve port at most ⅛ in. (nominal)", (R804,), VALVE_PORT, Measure.DIAMETER,
                 basis=Basis.STATED_BY_MAKER, most=inch(Fraction(1, 8))),
    "qc": nlim("limit.r804-c-quick-connect", "quick connect for ¼ in. (nominal) outside diameter tubing", (R804,), VALVE_QC,
               Measure.DIAMETER, basis=Basis.STATED_BY_MAKER, least=inch(Fraction(1, 4)), most=inch(Fraction(1, 4))),
    "tubing": nlim("limit.r804-d", "tubing at most ¼ in. (nominal) outside diameter", (R804,), _pi["tubing"], Measure.DIAMETER,
                   basis=Basis.STATED_BY_MAKER, most=inch(Fraction(1, 4))),
    "regulator": nlim("limit.r804-h", "regulators adjusted to no more than 60 psi outlet", (R804,), _pi["regulator"],
                      Measure.PRESSURE, basis=Basis.SETTING, most=Pressure(60, "psi")),
    "clippard": limit("limit.r804-j", "no white Clippard tanks P/N AVT-PP-41", (R804, S8_8), CLIPPARD, Measure.COUNT, most=Count(0),
                      per=(Per.EACH_ROBOT,), when=AL, judged_by=INSPECTORS)}
RS("st.r801-1", "R801", qt("R801", "no pneumatic parts other than those explicitly permitted in this section shall be used on the ROBOT."),
   "ONLY_THESE", ROBOT, "use", [REQ_R804], when=ALS, among=[PNEU_ITEM.id], object=[PNEU_ITEM])
RS("st.r804-1", "R804", qt("R804", "The only pneumatic system items permitted on ROBOTS include the following items:"), "ONLY_THESE",
   ROBOT, "use", [REQ_R804, PNEU_ITEM, *_pi.values(), SHUTOFF_RELIEVING], when=ALS, among=[PNEU_ITEM.id],
   object=[VALVE, COMPRESSOR, LIM_R501["compressor"]])
for _it, _q, _rows, _m, _num in (
        ("B", "To be considered functionally equivalent the valve must be preset or adjustable to 125 psi", [LIM_R804["relief-set"]], "PRESSURE", num("125", "125", "psi")),
        ("B", "and capable of relieving at least 1 scfm", [LIM_R804["relief-flow"]], "FLOW", num("1", None, "scfm")),
        ("C", "C. solenoid valves with a maximum ⅛ in. (nominal, ~3 mm) NPT, BSPP, or BSPT port diameter", [LIM_R804["port"], VALVE_PORT], "DIAMETER", num(None, "1/8", "in")),
        ("C", "or integrated quick connect ¼ in. (nominal, ~6mm) outside diameter tubing connection,", [LIM_R804["qc"], VALVE_QC], "DIAMETER", num("1/4", "1/4", "in")),
        ("D", "D. additional pneumatic tubing, with a maximum ¼ in. (nominal, ~6 mm) outside diameter,", [LIM_R804["tubing"]], "DIAMETER", num(None, "1/4", "in")),
        ("H", "H. pressure regulators with the maximum outlet pressure adjusted to no more than 60 psi (~413 kPa, 4.1 Bar),", [LIM_R804["regulator"]], "PRESSURE", num(None, "60", "psi")),
        ("J", "J. pneumatic storage tanks (with the exception of white Clippard tanks P/N AVT-PP-41),", [LIM_R804["clippard"], CLIPPARD], "COUNT", num(None, "0", "items"))):
    RS(f"st.r804-{_it.lower()}-{len(STATEMENTS)}", "R804", qt("R804", _q), "MUST", _rows[0].subject, "be", _rows, when=ALS, item=_it,
       measure=_m, number=_num)
RS("st.r804-2", "R804", qt("R804", "The following devices are not considered pneumatic devices and are not subject to pneumatic rules",
                           "D. pneumatic devices not used as part of a pneumatic system"), "IS", NOT_PNEU, "not pneumatic",
   [NOT_PNEU, VACUUM_DEVICE, UNUSED_PNEU], when=ALS, object=[_es["gas-shocks"], _es["air-wheels"]])
RS("st.r804-3", "R804", qt("R804", "F. check and quick exhaust valves, provided that the requirements of R813 are still met.") + " ... " +
   qt("R804", "M. Venturi valves (note: the high-pressure side of a Venturi valve is considered a pneumatic device"), "ONLY_THESE",
   ROBOT, "use", [REQ_R804], when=ALS, among=[PNEU_ITEM.id])
# READING: R804's examples of acceptable valves (Parker, Norgren, McMaster-Carr) stay in the quote; "functionally
# equivalent to those provided in the KOP" is judged, with B's two numbers as Limits; C's two connection kinds are
# two Things (a valve has one or the other); J's excepted tank and the box's non-pneumatic devices come off the list.
PNEU_COTS = pstate("ach.pneumatic-item-cots", "pneumatic item a COTS pneumatic device", (R802,), PNEU_ITEM)
DOWNSTREAM = pstate("ach.pneumatic-item-downstream-of-regulator", "installed downstream of the primary relieving regulator",
                    (R802,), PNEU_ITEM)
REQ_R802 = njudged("req.r802", "all pneumatic items COTS pneumatic devices", (R802,), ROBOT, demands=(instate(PNEU_COTS),))
LIM_R802 = (nlim("limit.r802-a", "rated for at least 125psi", (R802,), PNEU_ITEM, Measure.PRESSURE, basis=Basis.STATED_BY_MAKER,
                 least=Pressure(125, "psi"), excludes=(DOWNSTREAM,)),
            nlim("limit.r802-b", "every pneumatic item rated for at least 70psi", (R802,), PNEU_ITEM,
                 Measure.PRESSURE, basis=Basis.STATED_BY_MAKER, least=Pressure(70, "psi")))
RS("st.r802-1", "R802", qt("R802", "All pneumatic items must be COTS pneumatic devices and either:"), "MUST", ROBOT, "be COTS",
   [REQ_R802, PNEU_COTS], when=ALS, demand=["STATE"])
RS("st.r802-a-1", "R802", qt("R802", "A. rated by their manufacturers for pressure of at least 125psi (~862 kPa, 8.6 Bar) or"), "MUST",
   PNEU_ITEM, "be rated", [LIM_R802[0]], when=ALS, item="A", measure="PRESSURE", number=num("125", None, "psi"),
   exceptions=[("ELSEWHERE", "installed downstream of the primary relieving regulator")])
RS("st.r802-b-1", "R802", qt("R802", "B. installed downstream of the primary relieving regulator (see R809), and rated for pressure of at least 70psi (~483 kPa, 4.8 Bar)"),
   "MUST", PNEU_ITEM, "be rated", [LIM_R802[1], DOWNSTREAM], when=ALS, item="B", measure="PRESSURE", number=num("70", None, "psi"))
RS("st.r802-2", "R802", qt("R802", "Any pressure specification such as “working,” “operating,” “maximum,” etc. may be used to satisfy the requirements of this rule."),
   "IS", LIM_R802[0], "any specification", list(LIM_R802), when=ALS)
RS("st.r802-3", "R802", qt("R802", "It is recommended that all pneumatic items be rated by their manufacturers for a working pressure of at least 60 psi"),
   "IS", PNEU_ITEM, "advice", [], when=ALS, scope="OUT_NOT_A_RULE")
# READING: R802 "A or B" on one measure, B only for items downstream of the regulator: two Limits, both applying: the
# looser 70 psi on every pneumatic item, the stricter 125 psi with the downstream state left out (patterns: hoses past
# the reducer).
PNEU_ALTERED = pstate("ach.pneumatic-component-altered", "pneumatic COMPONENT altered beyond R803 A-E", (R803,), PNEU_ITEM)
LIM_R803 = limit("limit.r803", "pneumatic COMPONENTS in their original, unaltered condition", (R803, S8_8), PNEU_ALTERED,
                 Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=AL, judged_by=INSPECTORS)
RS("st.r803-1", "R803", qt("R803", "All pneumatic COMPONENTS must be used in their original, unaltered condition.",
                           "E. labeling applied to indicate device purpose, connectivity, functional performance, etc."), "MUST",
   PNEU_ALTERED, "be altered", [LIM_R803, PNEU_ALTERED], when=ALS, measure="COUNT", number=num(None, "0", "items"),
   exceptions=[("LEFT_OUT", "A-E")])
RS("st.r803-2", "R803", qt("R803", "Do not, for example, paint, file, machine, or abrasively remove any part of a pneumatic COMPONENT"),
   "IS", PNEU_ALTERED, "example", [PNEU_ALTERED], when=ALS)
_uses = (measured(PNEU_ITEM, Measure.COUNT, least=Count(1), per=(Per.EACH_ROBOT,)),)
STORED_GAUGE = pstate("ach.gauge-stored-pressure", "pressure gauge upstream of the regulator (stored pressure)", (R805, R810), _pi["gauge"])
WORKING_GAUGE = pstate("ach.gauge-working-pressure", "pressure gauge downstream of the regulator (working pressure)", (R805, R810),
                       _pi["gauge"])
PRIMARY_REG = pstate("ach.primary-working-regulator", "primary working pressure regulator (adjustable, relieving)", (R805, R808),
                     _pi["regulator"])
PRESSURE_SENSING = group("thing.pressure-sensing", "Nason pressure switch and/or REV Analog Pressure Sensor", (R805, R812),
                         (_pi["pressure-switch"], _pi["pressure-sensor"]))
_req805 = (("a", COMPRESSOR, "1 FIRST Robotics Competition legal compressor (per R806),", 1, 1),
           ("b", _pi["relief-valve"], "B. a pressure relief valve (per R804-B) connected and calibrated (per R811),", 1, None),
           ("c", PRESSURE_SENSING, "C. a Nason pressure switch (P/N SM-2B-115R/443) and/or REV Robotics Analog Pressure Sensor (P/N REV-11-1107) connected and wired per R812,", 1, None),
           ("d", _pi["vent-plug"], "D. at least 1 pressure vent plug plumbed (per R813),", 1, None),
           ("e1", STORED_GAUGE, "E. stored pressure gauge and working pressure gauge (per R810), and", 1, None),
           ("e2", WORKING_GAUGE, "E. stored pressure gauge and working pressure gauge (per R810), and", 1, None),
           ("f", PRIMARY_REG, "F. 1 primary working pressure regulator (per R808).", 1, 1))
LIM_R805 = {k: nlim(f"limit.r805-{k}", f"if pneumatics are used: {sub.label[:70]}", (R805,) + ((R808,) if k == "f" else ()),
                    sub, Measure.COUNT, least=Count(lo), most=Count(hi) if hi else Unbounded.UNBOUNDED, per=(Per.EACH_ROBOT,),
                    conditions=_uses)
            for k, sub, _, lo, hi in _req805}
for k, sub, q_, lo, hi in _req805:
    RS(f"st.r805-{k}-1", "R805", qt("R805", q_), "MUST", sub, "be used", [LIM_R805[k]] + ([sub] if isinstance(sub, Achievement) or k == "c" else []),
       when=ALS, item=k[0].upper(), measure="COUNT", number=num(str(lo), str(hi) if hi else None, "items"),
       conditions=[("AMOUNT", "If pneumatic COMPONENTS are used")])
RS("st.r805-1", "R805", qt("R805", "If pneumatic COMPONENTS are used, the following items are required as part of the pneumatic circuit and must be used in accordance with this section, as illustrated in Figure 8-16."),
   "IS", PNEU_ITEM, "required", [LIM_R805["a"]], when=ALS)
# READING: R805-A's "1 ... compressor" with R806's "1 onboard compressor only": at least 1 here (when pneumatics are
# used), at most 1 in R501's Limit (with R804-K and R806). F's "1 primary" and R808's "single primary": 1 and 1.
REQ_R806 = njudged("req.r806", "compressed air on the ROBOT only from its 1 onboard compressor", (R806,), ROBOT,
                   involves=(own(COMPRESSOR),))
LIM_R806 = nlim("limit.r806", "compressor at most nominal 1.1 cfm at 12VDC at any pressure", (R806,), COMPRESSOR, Measure.FLOW,
                basis=Basis.STATED_BY_MAKER, most=Flow(Fraction(11, 10), "cfm"),
                conditions=(measured(COMPRESSOR, Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, least=Voltage(12), most=Voltage(12)),))
RS("st.r806-1", "R806", qt("R806", "Throughout an event, compressed air on the ROBOT must be provided by its 1 onboard compressor only."),
   "MUST", ROBOT, "provide", [REQ_R806, LIM_R501["compressor"]], when=ALS, demand=JUDGED_)
RS("st.r806-2", "R806", qt("R806", "Compressor specifications must not exceed nominal 1.1 cfm (~519 cm3/s) flow rate @ 12VDC at any pressure."),
   "MUST", COMPRESSOR, "flow", [LIM_R806], when=ALS, measure="FLOW", number=num(None, "1.1", "cfm"))
RS("st.r806-3", "R806", qt("R806", "A ROBOT’S compressor may be substituted by another compressor",
                           "are rated for intermittent pressures greater than 125 PSI and therefore meet the requirements of this rule."),
   "IS", REQ_R806, "explained", [REQ_R806], when=ALS)
STORED_AIR = part("thing.stored-air", "stored air (high-pressure side)", (R807,), (ROBOT,))
WORKING_AIR = part("thing.working-air", "working air (air pressure used to actuate devices)", (R808,), (ROBOT,))
LIM_R807 = nlim("limit.r807", "stored air pressure no greater than 120 psi", (R807,), STORED_AIR, Measure.PRESSURE,
                most=Pressure(120, "psi"))
REQ_R807 = njudged("req.r807", "no stored air pressure intended for the ROBOT located off-board", (R807,), ROBOT, Must.MUST_NOT)
RS("st.r807-1", "R807", qt("R807", "Stored air pressure on the ROBOT must be no greater than 120 psi (~827 kPa, 8.2 Bar)."), "MUST",
   STORED_AIR, "be", [LIM_R807, STORED_AIR], when=ALS, measure="PRESSURE", number=num(None, "120", "psi"))
RS("st.r807-2", "R807", qt("R807", "No stored air pressure intended for the ROBOT may be located off-board the ROBOT."), "MUST_NOT",
   ROBOT, "locate", [REQ_R807], when=ALS, demand=JUDGED_)
LIM_R808 = nlim("limit.r808", "working air pressure no greater than 60 psi", (R808,), WORKING_AIR, Measure.PRESSURE,
                most=Pressure(60, "psi"))
REQ_R808 = njudged("req.r808", "working air through a single primary adjustable, relieving regulator", (R808,), ROBOT,
                   demands=(instate(PRIMARY_REG),))
RS("st.r808-1", "R808", qt("R808", "Working air pressure (air pressure used to actuate devices) on the ROBOT must be no greater than 60 psi (~413 kPa, 4.1 Bar)"),
   "MUST", WORKING_AIR, "be", [LIM_R808, WORKING_AIR], when=ALS, measure="PRESSURE", number=num(None, "60", "psi"))
RS("st.r808-2", "R808", qt("R808", "and must be provided through a single primary adjustable, relieving, pressure regulator."), "MUST",
   PRIMARY_REG, "be provided", [REQ_R808, LIM_R805["f"], PRIMARY_REG], when=ALS, measure="COUNT", number=num("1", "1", "items"))
RS("st.r808-3", "R808", qt("R808", "Additional regulators may be located downstream of the single primary regulator.") + " ... " +
   qt("R808", "Examples of acceptable valves include Norgren regulator P/N R07-100-RNEA and Monnier P/N 101-3002-1."), "MAY",
   _pi["regulator"], "be located", [REQ_R808], when=ALS)
HP_ITEM = part("thing.high-pressure-circuit-item", "item in the high-pressure pneumatic circuit upstream from the regulator", (R809,),
               (ROBOT,))
REQ_R809 = njudged("req.r809", "only these items upstream of the regulator", (R809,), ROBOT, Must.ONLY_THESE, among=(HP_ITEM,),
                   involves=tuple(own(x) for x in (COMPRESSOR, _pi["relief-valve"], _pi["pressure-switch"], _pi["vent-plug"],
                                                   _pi["gauge"], _pi["tank"], _pi["tubing"], _pi["transducer"], _pi["filter"],
                                                   _pi["fitting"])))
RS("st.r809-1", "R809", qt("R809", "Only the compressor, relief valve, pressure switch, pressure vent plug, pressure gauge, storage tanks, tubing, pressure transducers, filters, and connecting fittings may be in the high-pressure pneumatic circuit upstream from the regulator."),
   "ONLY_THESE", ROBOT, "use", [REQ_R809, HP_ITEM], when=ALS, among=[HP_ITEM.id])
RS("st.r809-2", "R809", qt("R809", "It is recommended that all COMPONENTS in the high-pressure pneumatic circuit upstream from the regulator be rated for at least 115 psi"),
   "IS", HP_ITEM, "advice", [], when=ALS, scope="OUT_NOT_A_RULE")
REQ_R810 = njudged("req.r810", "pressure gauges easily visible upstream and downstream, in psi, kPa, or Bar", (R810,), ROBOT,
                   involves=(own(STORED_GAUGE), own(WORKING_GAUGE)))
RS("st.r810-1", "R810", qt("R810", "Pressure gauges must be placed in easily visible locations upstream and downstream of the regulator to display the stored and working pressures, respectively. Pressure gauges must show pressure in psi, kPa, or Bar."),
   "MUST", ROBOT, "place", [REQ_R810], when=ALS, demand=JUDGED_, object=[STORED_GAUGE, WORKING_GAUGE])
REQ_R811 = njudged("req.r811", "relief valve attached directly to the compressor or by legal hard fittings", (R811,), ROBOT,
                   involves=(own(_pi["relief-valve"]), own(COMPRESSOR)))
LIM_R811 = nlim("limit.r811", "relief valve set to release air at 125 psi", (R811,), _pi["relief-valve"], Measure.PRESSURE,
                basis=Basis.SETTING, least=Pressure(125, "psi"), most=Pressure(125, "psi"))
RS("st.r811-1", "R811", qt("R811", "The relief valve must be attached directly to the compressor or attached by legal hard fittings (e.g. brass, nylon, etc.) connected to the compressor output port."),
   "MUST", ROBOT, "attach", [REQ_R811], when=ALS, demand=JUDGED_)
RS("st.r811-2", "R811", qt("R811", "Teams are required to check and/or adjust the relief valve to release air at 125 psi (~862 kPa, 7.9 Bar).",
                           "The valve may or may not have been calibrated prior to being supplied to teams."), "MUST",
   _pi["relief-valve"], "release", [LIM_R811], when=ALS, measure="PRESSURE", number=num("125", "125", "psi"))
PH_ANALOG0 = part("thing.ph-analog-input", "analog input of the PH the REV sensor is connected to", (R812,), (PH,))
REQ_R812 = {"hp": njudged("req.r812-high-pressure", "pressure switch on the high-pressure side", (R812,), ROBOT,
                          involves=(own(PRESSURE_SENSING),)),
            "list": njudged("req.r812-kind", "Nason SM-2B-115R/443 and/or REV-11-1107", (R812,), ROBOT, Must.ONLY_THESE,
                            among=(PRESSURE_SENSING,), involves=(own(_pi["pressure-switch"]), own(_pi["pressure-sensor"]))),
            "a": njudged("req.r812-a", "Nason switch wired directly to the PCM/PH compressor controller, or to a programmed roboRIO",
                         (R812,), _pi["pressure-switch"]),
            "b-ph": njudged("req.r812-b-ph-only", "REV sensor only with PH compressor control, not PCM", (R812,), _pi["pressure-sensor"],
                            Must.ONLY_THESE, among=(PNEU_CTRL,), involves=(own(PH),))}
_rev_on = (measured(_pi["pressure-sensor"], Measure.COUNT, least=Count(1), per=(Per.EACH_ROBOT,)),)
LIM_R812 = (nlim("limit.r812-b-input", "REV sensor on analog input 0 of the PH", (R812,), PH_ANALOG0, Measure.ID_NUMBER,
                 basis=Basis.SETTING, least=IdNumber(0), most=IdNumber(0), conditions=_rev_on),
            nlim("limit.r812-b-firmware", "PH firmware 22.0.2 or newer", (R812,), PH, Measure.VERSION, basis=Basis.SETTING,
                 least=Version(22, 0, 2), conditions=_rev_on))
RS("st.r812-1", "R812", qt("R812", "The pressure switch must be connected to the high-pressure side of the pneumatic circuit (i.e. prior to the pressure regulator) to sense the stored pressure of the circuit."),
   "MUST", ROBOT, "connect", [REQ_R812["hp"]], when=ALS, demand=JUDGED_)
RS("st.r812-2", "R812", qt("R812", "It must be either: A. Nason P/N SM-2B-115R/443 (wired as described) and/or"), "ONLY_THESE", ROBOT,
   "use", [REQ_R812["list"], PRESSURE_SENSING], when=ALS, among=[PRESSURE_SENSING.id], object=[PC_COMP_OUT])
RS("st.r812-a-1", "R812", qt("R812", "The 2 wires from the pressure switch must be connected directly to the pressure switch input of the PCM/PH controlling the compressor",
                             "to prevent over-pressuring the system."), "MUST", _pi["pressure-switch"], "be wired",
   [REQ_R812["a"]], when=ALS, item="A", demand=JUDGED_)
RS("st.r812-b-1", "R812", qt("R812", "The analog output of the sensor must be connected directly to analog input 0 of the PH (with firmware version 22.0.2 or newer) controlling the compressor."),
   "MUST", PH_ANALOG0, "be connected", [LIM_R812[0], PH_ANALOG0], when=ALS, item="B", measure="ID_NUMBER", number=num("0", "0", "no."))
RS("st.r812-b-2", "R812", qt("R812", "(with firmware version 22.0.2 or newer)"), "MUST", PH, "have", [LIM_R812[1]], when=ALS, item="B",
   measure="VERSION", number=num("22.0.2", None, "version"))
RS("st.r812-b-3", "R812", qt("R812", "The REV Robotics Analog Pressure Sensor may only be used with PH compressor control and may not be used with PCM compressor control."),
   "ONLY_THESE", _pi["pressure-sensor"], "be used", [REQ_R812["b-ph"]], when=ALS, among=[PNEU_CTRL.id])
REQ_R813 = (njudged("req.r813-a", "vent plug relieves all stored pressure when manually operated", (R813,), ROBOT,
                    involves=(own(_pi["vent-plug"]),)),
            njudged("req.r813-b", "vent plug visible and easily accessible", (R813,), ROBOT, involves=(own(_pi["vent-plug"]),)))
RS("st.r813-a-1", "R813", qt("R813", "A. connected to the pneumatic circuit such that, when manually operated, it will vent to the atmosphere to relieve all stored pressure in a reasonable amount of time and"),
   "MUST", ROBOT, "connect", [REQ_R813[0]], when=ALS, item="A", demand=JUDGED_)
RS("st.r813-b-1", "R813", qt("R813", "B. placed on the ROBOT so that it is visible and easily accessible."), "MUST", ROBOT, "place",
   [REQ_R813[1]], when=ALS, item="B", demand=JUDGED_)
REQ_R814 = njudged("req.r814", "output air from multiple solenoid valves not combined", (R814,), ROBOT, Must.MUST_NOT,
                   involves=(own(VALVE),))
RS("st.r814-1", "R814", qt("R814", "The output air from multiple solenoid valves must not be combined."), "MUST_NOT", ROBOT, "combine",
   [REQ_R814], when=ALS, demand=JUDGED_)
RS("st.r814-2", "R814", qt("R814", "Manifolds, shuttle valves, and other devices which do not combine output airflow, even though it may be plumbed into the same device, are not violations of this rule."),
   "IS", REQ_R814, "not a violation", [REQ_R814], when=ALS)

# --- 8.9 OPERATOR CONSOLE
DS_APP_KIND = thing("thing.mode-state-application", "application specifying the ROBOT's operating mode and state", (R901,),
                    F.TEAM_EQUIPMENT, ET, part_of=(OPERATOR_CONSOLE,))
REQ_R901 = judged("req.r901", "only the Driver Station Software specifies operating mode and state", (R901,), OPERATOR_CONSOLE,
                  Must.ONLY_THESE, among=(DS_APP_KIND,), involves=(own(DS_SOFTWARE),))
LIM_R901 = limit("limit.r901", "Driver Station Software version 24.0 or newer", (R901,), DS_SOFTWARE, Measure.VERSION,
                 basis=Basis.SETTING, least=Version(24, 0), when=INSP, judged_by=INSPECTORS)
RS("st.r901-1", "R901", qt("R901", "The Driver Station Software provided by National Instruments (install instructions found here) is the only application permitted to specify and communicate the operating mode (i.e. AUTO/TELEOP) and operating state (Enable/Disable) to the ROBOT."),
   "ONLY_THESE", OPERATOR_CONSOLE, "use", [REQ_R901, DS_APP_KIND], among=[DS_APP_KIND.id], object=[DS_SOFTWARE])
RS("st.r901-2", "R901", qt("R901", "The Driver Station Software must be version 24.0 or newer."), "MUST", DS_SOFTWARE, "be",
   [LIM_R901], measure="VERSION", number=num("24.0", None, "version"))
RS("st.r901-3", "R901", qt("R901", "Teams are permitted to use a portable computing device of their choice"), "MAY", OPERATOR_CONSOLE,
   "use", [REQ_R901])
DISPLAY = thing("thing.console-display", "graphic display showing Driver Station diagnostic information", (R902,), F.TEAM_EQUIPMENT,
                ET, part_of=(OPERATOR_CONSOLE,))
REQ_R902 = judged("req.r902", "OPERATOR CONSOLE has a visible graphic display", (R902,), OPERATOR_CONSOLE, Must.MUST,
                  involves=(own(DISPLAY),), when=(Stage.INSPECTION, Stage.WHOLE_MATCH))
RS("st.r902-1", "R902", qt("R902", "The OPERATOR CONSOLE, the set of COMPONENTS and MECHANISMS used by the DRIVERS and/or HUMAN PLAYERS to relay commands to the ROBOT, must include a graphic display",
                           "so that the screen display can be clearly seen during inspection and in a MATCH."), "MUST",
   OPERATOR_CONSOLE, "include", [REQ_R902, DISPLAY], when=("INSPECTION", "WHOLE_MATCH"), demand=JUDGED_)
REQ_R903 = (judged("req.r903", "Driver Station hosts interface with FMS only via the DRIVER STATION Ethernet cable", (R903,),
                   OPERATOR_CONSOLE, Must.MUST, involves=(own(DS_SOFTWARE),)),
            judged("req.r903-port", "OPERATOR CONSOLE Ethernet port easily and quickly accessible", (R903,), OPERATOR_CONSOLE, Must.MUST))
RS("st.r903-1", "R903", qt("R903", "Devices hosting the Driver Station Software must only interface with the FMS via the Ethernet cable provided at the DRIVER STATION",
                           "USB-Ethernet converter, Thunderbolt-Ethernet converter, etc.)."), "MUST", OPERATOR_CONSOLE, "interface",
   [REQ_R903[0]], demand=JUDGED_)
RS("st.r903-2", "R903", qt("R903", "The Ethernet port on the OPERATOR CONSOLE must be easily and quickly accessible."), "MUST",
   OPERATOR_CONSOLE, "be accessible", [REQ_R903[1]], demand=JUDGED_)
RS("st.r903-3", "R903", qt("R903", "Teams are strongly encouraged to use pigtails on the Ethernet port used to connect to the FMS."),
   "IS", OPERATOR_CONSOLE, "advice", [], scope="OUT_NOT_A_RULE")
HELD_WORN = ach("ach.console-item-held-or-worn", "console item held or worn by the DRIVERS during the MATCH", (R904,), Actor.PART,
                obs(judge=INSPECTORS, involves=(OPERATOR_CONSOLE,), conditions=(touches(OPERATOR_CONSOLE, (DRIVER,)),)))
LIM_R904 = (limit("limit.r904-a", "OPERATOR CONSOLE no longer than 5 ft.", (R904,), OPERATOR_CONSOLE, Measure.LENGTH, most=ft(5),
                  when=INSP, judged_by=INSPECTORS),
            limit("limit.r904-b", "OPERATOR CONSOLE no deeper than 1 ft. 2 in.", (R904,), OPERATOR_CONSOLE, Measure.DEPTH,
                  most=ft(1, 2), excludes=(HELD_WORN,), when=INSP, judged_by=INSPECTORS),
            limit("limit.r904-c", "OPERATOR CONSOLE no more than 6 ft. 6 in. above the floor", (R904,), OPERATOR_CONSOLE,
                  Measure.TOP_ABOVE, most=ft(6, 6), reference=Datum.FLAT_FLOOR, when=INSP, judged_by=INSPECTORS))
REQ_R904 = judged("req.r904-d", "OPERATOR CONSOLE not attached to the FIELD (except via the loop tape)", (R904,), OPERATOR_CONSOLE,
                  Must.MUST_NOT, conditions=(touches(OPERATOR_CONSOLE, (FIELD,), excludes=(own(LOOP_TAPE),)),),
                  when=(Stage.MATCH_START, Stage.WHOLE_MATCH))
for _it, _q, _l, _m, _num in (("A", "A. be longer than 5 ft. (~152 cm),", LIM_R904[0], "LENGTH", num(None, "60", "in")),
                              ("B", "B. be deeper than 1 ft. 2 in. (~35 cm) (excluding any items that are held or worn by the DRIVERS during the MATCH),", LIM_R904[1], "DEPTH", num(None, "14", "in")),
                              ("C", "C. extend more than 6 ft. 6 in. (~198 cm) above the floor, or", LIM_R904[2], "TOP_ABOVE", num(None, "78", "in"))):
    RS(f"st.r904-{_it.lower()}-1", "R904", "The OPERATOR CONSOLE must not ... " + _q[3:], "MUST", OPERATOR_CONSOLE, "be",
       [_l] + ([HELD_WORN] if _it == "B" else []), item=_it, measure=_m, number=_num)
RS("st.r904-d-1", "R904", qt("R904", "D. attach to the FIELD (except via the loop tape as described in Section 5.6.2 DRIVER STATIONS)."),
   "MUST_NOT", OPERATOR_CONSOLE, "attach", [REQ_R904], item="D", demand=JUDGED_, conditions=[("CONTACT", "the FIELD")],
   exceptions=[("LEFT_OUT", "the loop tape")], when=("MATCH_START", "WHOLE_MATCH"), object=[LOOP_TAPE])
RS("st.r904-1", "R904", qt("R904", "There is a 4 ft. 6 in. (~137 cm) long by 2 in. (nominal) wide strip of hook-and-loop tape",
                           "as they are likely to present unsafe circumstances."), "IS", REQ_R904, "explained", [REQ_R904])
# READING: R904-B "(excluding any items that are held or worn by the DRIVERS)": a part state of console items touching a
# DRIVER, left out of the depth; the 30 lbs. "extra scrutiny" note sets no bound.
REQ_R905 = judged("req.r905", "no wireless communication to, from, or within the OPERATOR CONSOLE but the FIELD's", (R905,),
                  OPERATOR_CONSOLE, Must.MUST_NOT, when=(Stage.ALWAYS,))
RS("st.r905-1", "R905", qt("R905", "Other than the system provided by the FIELD, no other form of wireless communications shall be used to communicate to, from, or within the OPERATOR CONSOLE."),
   "MUST_NOT", OPERATOR_CONSOLE, "communicate", [REQ_R905], when=("ALWAYS",), demand=JUDGED_)
RS("st.r905-2", "R905", qt("R905", "Examples of prohibited wireless systems include", "is not considered wireless communication and is allowed."),
   "IS", REQ_R905, "examples", [REQ_R905], when=("ALWAYS",))
REQ_R906 = [judged(f"req.r906-{k}", label, (R906,), OPERATOR_CONSOLE) for k, label in (
    ("hazardous", "OPERATOR CONSOLE made using hazardous materials"), ("unsafe", "OPERATOR CONSOLE unsafe"),
    ("unsafe-condition", "OPERATOR CONSOLE causing an unsafe condition"),
    ("interfere", "OPERATOR CONSOLE interfering with other DRIVE TEAMS or the operation of other ROBOTS"))]
for _n, (_w, _r) in enumerate(zip(("be made using hazardous materials", "be unsafe", "cause an unsafe condition",
                                   "or interfere with other DRIVE TEAMS or the operation of other ROBOTS"), REQ_R906), 1):
    RS(f"st.r906-{_n}", "R906", "OPERATOR CONSOLES shall not ... " + _w, "MUST_NOT", OPERATOR_CONSOLE, _w.replace("or ", ""), [_r],
       demand=JUDGED_)

# --- 9.1 Inspection rules in scope
MAJOR_MECHANISM = part("thing.major-mechanism", "MAJOR MECHANISM", (I101,), (ROBOT,))
BUILT_BY_TEAM = pstate("ach.built-by-team", "built by the FIRST Robotics Competition team", (I101,), MAJOR_MECHANISM)
REQ_I101 = judged("req.i101", "the ROBOT and its MAJOR MECHANISMS built by the team", (I101,), ROBOT, Must.MUST,
                  demands=(instate(BUILT_BY_TEAM),))
RS("st.i101-1", "I101", qt("I101", "The ROBOT and its MAJOR MECHANISMS must be built by the FIRST Robotics Competition team."), "MUST",
   ROBOT, "be built", [REQ_I101, BUILT_BY_TEAM], demand=["STATE"])
RS("st.i101-2", "I101", qt("I101", "A MAJOR MECHANISM is a group of COMPONENTS and/or MECHANISMS assembled together",
                           "or performance of a scorable task without the assistance of another ROBOT."), "IS", MAJOR_MECHANISM,
   "is", [MAJOR_MECHANISM])
RS("st.i101-3", "I101", qt("I101", "This rule requires that the ROBOT and its MAJOR MECHANISMS were built by its team",
                           "receiving a mostly complete MAJOR MECHANISM from another team and providing a small piece."), "IS",
   BUILT_BY_TEAM, "examples", [BUILT_BY_TEAM])
PRESENTED = group("thing.presented-at-inspection", "the ROBOT with all MECHANISMS, configurations and decorations presented",
                  (I103,), (ROBOT, MECHANISM), term=Blank.NOT_STATED)
LIM_I103 = limit("limit.i103", "everything presented at inspection at most 150 lbs.", (I103,), PRESENTED, Measure.MASS,
                 most=Mass(150, "lb"), per=(Per.EACH_ROBOT,), excludes=(OPERATOR_CONSOLE, BUMPERS, BATTERY, LOCATION_TAG),
                 when=INSP,
                 judged_by=INSPECTORS)
RS("st.i103-1", "I103", qt("I103", "and may not exceed 150 lbs. (~68 kg)"), "MUST", PRESENTED, "weigh", [LIM_I103, PRESENTED],
   measure="MASS", number=num(None, "150", "lb"), exceptions=[("LEFT_OUT", "The OPERATOR CONSOLE and exceptions listed in R103")])
RS("st.i103-2", "I103", qt("I103", "At the time of inspection, the OPERATOR CONSOLE and the ROBOT must be presented with all MECHANISMS"),
   "MUST", ROBOT, "be presented", [], scope="OUT_EVENT")
RS("st.i103-3", "I103", qt("I103", "The OPERATOR CONSOLE and exceptions listed in R103 are not included in this weight."), "IS",
   LIM_I103, "excludes", [LIM_I103])
# READING: I103: presenting everything at inspection is how inspection is run (OUT_EVENT statement); the 150 lbs. on
# everything presented is a number about the ROBOT checked at inspection: a Limit on the total (per EACH_ROBOT), the
# OPERATOR CONSOLE not in the group and R103's exceptions left out.

# ============================================================================ Pass 10: section paragraphs with facts
def SF(sid, key, quote, modality, subject, act, **kw):
    """A statement of a section paragraph the Source's quote did not hold (the statement check reads the manual)."""
    subj = subject if isinstance(subject, str) else subject.id
    STATEMENTS.append(st(sid, key, quote, modality, subj, act, rows=_ids(kw.pop("rows", ())),
                         object=_ids(kw.pop("object", ())), **kw))


DS_ETHERNET = thing("thing.driver-station-ethernet-cable", "DRIVER STATION Ethernet cable to the FMS", (S5_6_2,), FS, ET,
                    part_of=(DRIVER_STATION,), term=Blank.NOT_STATED)
DS_OUTLET = thing("thing.driver-station-outlet", "120VAC NEMA 5-15R power outlet on the DRIVER STATION shelf", (S5_6_2,), FS, ET,
                  part_of=(DS_SHELF,), term=Blank.NOT_STATED)
DS_OUTLET_BREAKER = thing("thing.driver-station-outlet-breaker", "the outlet's own circuit breaker", (S5_6_2,), FS, ET,
                          part_of=(DS_OUTLET,), term=Blank.NOT_STATED)
DIM_OUTLET = dim("dim.driver-station-outlet-breaker", "2-Amp circuit breaker", (S5_6_2,), DS_OUTLET_BREAKER, Measure.CURRENT,
                 band(Current(2), exactness=Exactness.NOMINAL))
SF("st.5.6.2-4", "5.6.2", "1 Ethernet cable: attaches to the Ethernet port of the OPERATOR CONSOLE and provides connectivity to the FIELD Management System (FMS)",
   "IS", DS_ETHERNET, "is", rows=[DS_ETHERNET], object=[OPERATOR_CONSOLE])
SF("st.5.6.2-5", "5.6.2", "1 120VAC NEMA 5-15R power outlet (i.e. standard US outlet): located on each DRIVER STATION shelf and protected by its own 2-Amp circuit breaker. It can be used to power the OPERATOR CONSOLE.",
   "IS", DS_OUTLET, "is", measure="CURRENT", number=num("2", "2", "A"), rows=[DS_OUTLET, DS_OUTLET_BREAKER, DIM_OUTLET])
SF("st.5.6.2-6", "5.6.2", "DRIVE TEAMS are responsible for monitoring their power consumption as a tripped breaker in the outlet does not constitute an ARENA FAULT.",
   "IS", DS_OUTLET, "not an ARENA FAULT", scope="OUT_EVENT")
REQ_6_3_1_E = req("req.6.3.1-technician-area", "TECHNICIANS in the event-designated area near the FIELD", (S6_3_1, G425),
                  TECHNICIAN, Must.MUST, demands=(inzone(TECHNICIAN, ZoneTest.ENTIRELY_IN, (TECH_AREA,)),), when=START)
SF("st.6.3.1-2", "6.3.1", "E. TECHNICIANS are in the event-designated area near the FIELD,", "MUST", TECHNICIAN, "be in",
   item="E", demand=["PLACE"], consequence=("ELSEWHERE", "at risk of violating G301"), when=["MATCH_START"],
   rows=[REQ_6_3_1_E], object=[TECH_AREA])
SF("st.g425-4", "G425", qt("G425", "E. a TECHNICIAN may not contact anything outside their designated area."), "IS", TECH_AREA,
   "designated", item="E", rows=[REQ_6_3_1_E])
SF("st.6.3.4-7", "6.3.4", "NOTES on SPIKE MARKS are staged such that each NOTE covers the opposite ends of each SPIKE MARK.",
   "IS", NOTES_WING, "staged", rows=[NOTES_WING, NOTES_CENTER])
SF("st.6.5.2-6", "6.5.2", "LEAVE and STAGE points are evaluated and scored by human REFEREES. Teams are encouraged to make sure that it is obvious and unambiguous that a ROBOT has met the criteria.",
   "IS", LEAVE, "judged", rows=[LEAVE, ONSTAGE, PARK, HARMONY, "Judge.OFFICIALS"])
# READING: 6.3.1-E "TECHNICIANS are in the event-designated area" is a starting condition whose only cost is G301's
# (OUT_EVENT): a Requirement with no consequences, as for 6.3.1-C and -D.

# ============================================================================ G303-B: a cost on every ROBOT rule
# READING (amended, B2): G303 B "has passed initial, complete inspection, i.e. it’s compliant with all ROBOT rules"
# (7.3, l.1759, p. 63), "Violation: If fix is a quick remedy, the MATCH won’t start until all requirements are met. If
# it is not a quick remedy, DISABLED ... If a ROBOT not compliant with part B participates, its ALLIANCE receives a RED
# CARD." (l.1781, p. 63): one CostOnRules over the ROBOT rules, section 8 "ROBOT Construction Rules" (l.2208, p. 75):
# every Limit and Requirement citing an R rule, less a row whose own rule is a game rule (first source a G rule).
# R103, R407 and R601 (no violation of their own) so
# carry the MATCH hold, DISABLED and the RED CARD, beside G212's cards. Inspection rules (I) are not ROBOT rules.
# READING (amended, B3): the owner's ruling of 2026-12-02, by rule number. Each row whose own rule (its first numbered
# rule, `rule_rows`) is an R rule of section 8 takes this cost, the starting-configuration rows (R102, R104) too.
# Section 9 "Inspection & Eligibility" (l.3601, p. 113) is not ROBOT rules: an I rule carries only G212's cards. A row
# of another game rule citing an R rule for its bound carries its own tiers and G212's cards.
# READING (amended, C1): the RED CARD is for non-compliance with parts B and C only: "If a ROBOT not compliant with part
# B participates, its ALLIANCE receives a RED CARD. If a ROBOT not compliant with part C participates, its team
# receives a RED CARD." (l.1781, p. 63). G303's own rows (A, D, E, F, H) are not part B: they carry G303_COST, the
# hold and DISABLED, and are not on this list (nor its card). R102 and R104 (G303-G) are R rows: their hold and DISABLED
# are this cost's, not tiers of their own as well. Part C (I104) is OUT_EVENT.
ROBOT_RULE_ROWS = rule_rows(globals(), "R")
COST_G303_B = CostOnRules(id="cost.g303-b", label="MATCH start: compliant with all ROBOT rules (G303-B)", sources=(G303,),
                          rules=ROBOT_RULE_ROWS, consequences=(*G303_COST, tier(
                              give(PEN_RED, whom=Whom.VIOLATING_ALLIANCE), at=(Stage.WHOLE_MATCH,), combine=Combine.ADD)))

# ============================================================================ Pass 10: background paragraphs
# READING: every paragraph below was read at its page (scratch/unquoted_items.json lists them in full): each is
# background (lights, fixtures, intent, overviews, pointers) or an event matter (identification buttons, who may
# fill a role, arena reset, cards carried across MATCHES): one statement per section and kind, a piece of each.
BACKGROUND = {
    ('5.1', 'OUT_NOT_A_RULE'): ['There are 2 versions of guardrails and DRIVER STATIONS used for'],
    ('5.3', 'OUT_NOT_A_RULE'): ['There are 2 sets of lights on top of the AMP; ALLIANCE-colored AMP', 'The AMP light behavior and meaning are as follows:', 'bottom light on: the ALLIANCE has 1 NOTE towards AMPLIFICATION (or', 'both lights on: the ALLIANCE has 2 NOTES toward AMPLIFICATION (1 of', 'top light blinking at 2Hz: the SPEAKER is AMPLIFIED (see Section', 'The Coopertition light behavior and meaning are as follows:', "blinking at 1 Hz: it's AUTO or the initial 45 seconds of TELEOP and", 'o if initial 45 seconds of TELEOP, the HUMAN PLAYER has used a NOTE', 'o if after the initial 45 seconds of TELEOP, both ALLIANCES have used', 'off: the Coopertition window has expired, and Coopertition was not', 'A wire panel (Uline H6277BL) is horizontally installed to the top of'],
    ('5.6.1', 'OUT_NOT_A_RULE'): ['Lights indicate if the SPEAKER is AMPLIFIED and if so, how much'],
    ('5.6.2', 'OUT_EVENT'): ['There may be a ramp available at events for DRIVE TEAMS with limited', 'This ramp is available at many Regional and District events. For'],
    ('5.6.2', 'OUT_NOT_A_RULE'): ['Each DRIVER STATION contains the following elements for DRIVE TEAMS:', '1 team sign: located at the top of each DRIVER STATION. The FIELD', 'o Pre-MATCH: team number and ROBOT connection state', 'o During the MATCH:', 'progress toward RP threshold (n/a during the Playoff Tournament),', 'time remaining in AMPLIFICATION, and', 'remaining MATCH period time.', '1 timer (in DRIVER STATION 2 only): displays the official time', '1 team LED stack: indicates ALLIANCE color, ROBOT status, E-Stop and', 'The stack includes 2 identical ALLIANCE-colored ROBOT status LEDs', 'o ROBOT status LEDs', 'Solid: indicates that the ROBOT is connected and enabled. This only', 'Blinking: indicates that either the FMS is preset for the MATCH and', 'Off: indicates that the ROBOT is linked and DISABLED prior to the', 'o A-Stop/E-stop LED', 'Solid: the ROBOT is DISABLED due to a press of the team E-stop', 'Blinking: the ROBOT is DISABLED for the remainder of AUTO due to a', 'Off: the ROBOT is not DISABLED by the FIELD.', 'FMS hardware and wiring: mostly located below shelves in the 2 DRIVER'],
    ('5.8', 'OUT_NOT_A_RULE'): ['For further marker locating information please refer to the 2024'],
    ('6.1', 'OUT_NOT_A_RULE'): ['During the MATCH, ROBOTS score NOTES in their SPEAKER or AMP. HUMAN', 'ROBOTS conclude the MATCH PARKING in their STAGE ZONE, getting', 'Additional points are awarded if an ALLIANCE HARMONIZES (i.e. more'],
    ('6.2', 'OUT_NOT_A_RULE'): ['The intent of the definition of DRIVE TEAM and DRIVE TEAM related', "The definition isn't stricter for 2 main reasons. First, to avoid", 'The TECHNICIAN provides teams with a technical resource for pre-MATCH', 'location of the ROBOT radio, its power connection, and understanding', 'location of the roboRIO and understanding of its indicator lights', 'username and password for the OPERATOR CONSOLE', 'restarting the Driver Station and Dashboard software on the OPERATOR', 'changing the bandwidth utilization (e.g. camera resolution, frame', 'changing a battery', 'charging pneumatics', 'While the TECHNICIAN may be the primary technical member of the DRIVE'],
    ('6.2', 'OUT_EVENT'): ['A STUDENT is a person who has not completed high-school, secondary', 'the Head REFEREE must be notified,', 'all HUMAN PLAYER rules now apply to this DRIVE TEAM member, and', 'this DRIVE TEAM member is no longer considered a TECHNICIAN for that'],
    ('6.3.1', 'OUT_NOT_A_RULE'): ['DRIVE TEAMS prepare for a MATCH by staging in the appropriate areas,'],
    ('6.3.1', 'OUT_EVENT'): ['A. only DRIVE TEAM members assigned to the upcoming MATCH are present,', 'B. only DRIVE TEAM members whose ROBOTS have passed initial, complete', 'F. DRIVE TEAM members clearly display their designated buttons above', 'G. if a Playoff MATCH, the ALLIANCE CAPTAIN clearly displays their'],
    ('6.3.4', 'OUT_NOT_A_RULE'): ['Before each MATCH begins, FIELD STAFF stage GAME PIECES.'],
    ('6.5', 'OUT_NOT_A_RULE'): ['ALLIANCES are rewarded for accomplishing various actions through the', 'Rewards are granted either via MATCH points, Coopertition points, or'],
    ('6.5.5', 'OUT_NOT_A_RULE'): ['See Section 10.5.3 Qualification Ranking for more information about'],
    ('6.5.6', 'OUT_NOT_A_RULE'): ['Point values for tasks in CRESCENDO are detailed in Table 6-2.'],
    ('6.6.1', 'OUT_NOT_A_RULE'): ['In addition to rule violations explicitly listed throughout this', 'The Head REFEREE may assign a YELLOW CARD as a warning, or a RED CARD'],
    ('6.6.1', 'OUT_EVENT'): ['A YELLOW or RED CARD is indicated by the Head REFEREE holding a', 'Once a team receives a YELLOW or RED CARD, its team number is', 'All YELLOW CARDS are cleared in FMS at the conclusion of Practice,'],
    ('6.8', 'OUT_EVENT'): ['An ARENA FAULT (an error in ARENA operation described in Section 10.2', 'Once the MATCH is over and the Head REFEREE determines that the FIELD', 'During ARENA reset, the ARENA is cleared of ROBOTS and OPERATOR'],
    ('6.8', 'OUT_NOT_A_RULE'): ['FIRST Robotics Competition uses 3 words in the context of how'],
}
for _n, ((_key, _scope), _pieces) in enumerate(BACKGROUND.items(), 1):
    STATEMENTS.append(st(f"st.{_key.lower()}-background-{_n}", _key, " ... ".join(_pieces), "IS", "doc.manual",
                         "background", scope=_scope))

# Added after the ledger was first written (its ids above are counted in order, so new statements go last).
S("st.table-6-2-17", "Table 6-2", qt("Table 6-2", "NOTE in TRAP (max. 1/TRAP)"), "IS", TRAP_CAP, "at most 1 per TRAP",
  measure="COUNT", number=num(None, "1", "items"), object=["thing.trap:OWN", A_TRAP],
  conditions=[("AMOUNT", "max. 1/TRAP")], rows=[TRAP_CAP])
