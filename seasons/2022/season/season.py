"""2022 FIRST Robotics Competition, RAPID REACT: the season, described from manual/manual.md only.

Written pass by pass (skills/season-rules-breakdown/SKILL.md). Reading log: `# READING:` lines at the rows.
"""

import json
from datetime import date
from fractions import Fraction
from pathlib import Path

from game_model import *
from game_model.manualtext import find_table

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
QUOTES = json.loads((HERE / "quotes.json").read_text(encoding="utf-8"))
MANUAL_MD = (ROOT / "manual" / "manual.md").read_text(encoding="utf-8")

# =====================================================================================================================
# Pass 3. Sources and scope
# =====================================================================================================================
# READING (amended): issued Blank.NOT_STATED. The PDF at `location` was downloaded on 2026-12-01 and its SHA-256
# matches `sha256` below. It prints no issue date: not on its cover, in its running headers or footers, nor in
# a revision table (it has none). The only dates it prints are the Kickoff (p. 6) and the Q&A opening (p. 11),
# which are not issue dates; the PDF's own metadata is not printed on it (`explain Document.issued`: never guess
# it from another date). The sha256 identifies the edition. version: as printed in its running headers
# (the converted manual drops running headers). location: the official address FIRST publishes the manual at;
# FIRST replaces the file there with later editions, so it may later serve another edition than the hashed copy.
MANUAL = Document(id="doc.manual", label="2022 FRC Game Manual (RAPID REACT)", kind=DocKind.MANUAL,
                  version="V0 to V10, per section in the running headers: sections 1-4 V0, 5-7 V7, 8 V9, 9 V10, 10 V1, 11 V6, 12 V4",
                  issued=Blank.NOT_STATED,
                  location="https://firstfrc.blob.core.windows.net/frc2022/Manual/2022FRCGameManual.pdf",
                  sha256="44edf74d18d561f397eba1eef4a804ef51b6d97eecb0e9113ed1ffe88920ddad")
# FE-2022's title block gives a drawn date but leaves REV blank and prints no issue date.
FIELD_LAYOUT = Document(id="doc.field-layout", label="2022 Field Layout and Marking (FE-2022)", kind=DocKind.DRAWING,
                        version='FE-2022 (revision blank)', issued=Blank.NOT_STATED,
                        location='https://firstfrc.blob.core.windows.net/frc2022/FieldAssets/2022LayoutMarkingDiagram.pdf',
                        sha256='8e31509b5e399ce0bf2f054fa69768aee3a1c524d406bd9a3341e7fa3b8a2d8e')

FE_2 = Source(id="src.fe-2022-sheet-2", label="FE-2022 sheet 2: cable protector route", key="FE-2022 sheet 2",
              kind=SourceKind.FIGURE, document=FIELD_LAYOUT, page=2, coverage=Coverage.COVERED,
              quote='Cable protector exit segment with hook')
FE_3 = Source(id="src.fe-2022-sheet-3", label="FE-2022 sheet 3: zones and markings", key="FE-2022 sheet 3",
              kind=SourceKind.FIGURE, document=FIELD_LAYOUT, page=3, coverage=Coverage.COVERED,
              quote='128.75; 116.00; 71.03; 66°±3.00°; 92.50; 81.00; 69.00; 24.00; 153; 84.75; 75.07; 62.10; 28.00')
FE_4 = Source(id="src.fe-2022-sheet-4", label="FE-2022 sheet 4: CARGO staging", key="FE-2022 sheet 4",
              kind=SourceKind.FIGURE, document=FIELD_LAYOUT, page=4, coverage=Coverage.COVERED,
              quote='1.50; 10.43; 153.00; 110.38; 116.17; 22.47; 34.46; 40.44; 7.58; 15.56; 11.21; 118.66')
FE_5 = Source(id="src.fe-2022-sheet-5", label="FE-2022 sheet 5: field footprint and HANGAR reference", key="FE-2022 sheet 5",
              kind=SourceKind.FIGURE, document=FIELD_LAYOUT, page=5, coverage=Coverage.COVERED,
              quote='162.00; 324.00; 256.42; 133.75°; 197.01; 47.99; 244.77; 202.95; 305.66')

GAME_DRAWINGS = Document(id="doc.game-field-drawings", label="2022 Field Drawings (RAPID REACT Specific)",
                         kind=DocKind.DRAWING, version='2022 Field Drawings — RAPID REACT Specific (drawing revisions by sheet)', issued=Blank.NOT_STATED,
                         location='https://firstfrc.blob.core.windows.net/frc2022/FieldAssets/2022FieldDrawings-RAPIDREACTSpecific.pdf',
                         sha256='6a9a82ce1058422bf714bf7fd8df52789a1eaf4ec86692950f8a746d86838afc')
FE_RIM = Source(id="src.ge-22353", label="GE-22353 sheet 1 of 1: Lower Hub Top Ring", key="GE-22353 sheet 1",
                kind=SourceKind.FIGURE, document=GAME_DRAWINGS, page=132, coverage=Coverage.COVERED, quote="59.75")

# READING (amended): terms. A Thing, Zone, Piece or GROUPING carries the glossary term as printed (BUMPER, TARMAC,
# RUNG) when the row is what the term names; the FIELD ("a carpeted area") names its Zone too. A part, a space, or
# one copy of several written as its own row (TARMAC 1, TARMAC 2) is NOT_STATED. An award carries its row's own cell
# of Table 6-1.
# READING (amended, C1): an achievement an award pays carries the term the manual defines for it; failing that, when
# it is the only one its row's awards pay, that row's cell; otherwise none (the owner's ruling of 2026-12-02).

OUT_EVENT_RULES = {
    # READING: H101 conduct (civility); its cost "will be discussed": OUT_EVENT.
    "H101": "conduct",
    # READING: H102 what a team brings to and enters into the event: OUT_EVENT.
    "H102": "entering robots at the event",
    # READING: H103 when people may walk onto the FIELD (green lights, between matches): OUT_EVENT (guide lists it).
    "H103": "entering the FIELD between matches",
    # READING: H104 entering/exiting the FIELD through open gates: OUT_EVENT (guide lists gates).
    "H104": "entering the FIELD through gates",
    # READING: H105, H106 asking/agreeing to throw a match: conduct, OUT_EVENT.
    "H105": "conduct", "H106": "conduct",
    # READING: H202 who may address the Head REFEREE: OUT_EVENT.
    "H202": "addressing the Head REFEREE",
    # READING: H301 delays to the event schedule: OUT_EVENT.
    "H301": "event delays",
    # READING: H304 who may be in the ALLIANCE AREAS (who fills a role): OUT_EVENT.
    "H304": "who may be in the areas",
    # READING: H305 a team must show up to its matches: participation, OUT_EVENT.
    "H305": "participation",
    # READING: H306 buttons, aprons, captain identifiers (badges): OUT_EVENT.
    "H306": "identification",
    # READING: R304 when a team may work on its robot (pit hours): what teams do at an event, OUT_EVENT.
    "R304": "work on the robot only in pit hours",
    # READING: R603, R604 battery chargers in the pits: charging is what teams do at the event; the charger is not
    # part of the robot. OUT_EVENT.
    "R603": "battery charger", "R604": "battery charging",
    # READING: I102 inspection before playing (eligibility): OUT_EVENT.
    "I102": "eligibility",
    # READING: I104, I105 re-inspection: OUT_EVENT. I106 presenting the robot powered off: OUT_EVENT.
    # I107 a student at inspection: OUT_EVENT.
    "I104": "re-inspection", "I105": "re-inspection", "I106": "presenting for inspection", "I107": "inspection",
    # READING: T401, T701, T702, T901 tournament rules (measurement period, timeouts, buttons): OUT_EVENT.
    "T401": "tournament", "T701": "tournament", "T702": "tournament", "T901": "tournament",
}

SRC: dict[str, Source] = {}
for _key, _q in QUOTES.items():
    SRC[_key] = Source(id=f"src.{_key.lower()}", label=f"rule {_key}", key=_key, kind=SourceKind.NUMBERED_RULE,
                       document=MANUAL, page=_q["page"], quote=_q["text"],
                       coverage=Coverage.OUT_EVENT if _key in OUT_EVENT_RULES else Coverage.COVERED)
globals().update({k: v for k, v in SRC.items()})  # G101 ... T901 as names


def section(key: str, page: int, quote: str, kind: SourceKind = SourceKind.SECTION, ident: str = "") -> Source:
    """A section, table, figure, glossary entry or note a row cites; the quote is the manual's words, cut with '...'."""
    return Source(id=ident or "src." + key.lower().replace(" ", "-").replace(":", ""), label=key[:100], key=key,
                  kind=kind, document=MANUAL, page=page, quote=quote, coverage=Coverage.COVERED)


def table_rows(caption: str) -> list[dict]:
    """The rows of a manual table through the package's own reader."""
    return find_table(MANUAL_MD, caption)["rows"]


def table_source(caption: str, key: str) -> Source:
    t = find_table(MANUAL_MD, caption)
    return section(key, t["page"], " ... ".join(r["quote"] for r in t["rows"]), SourceKind.TABLE)


GLOSSARY = {r["values"][0]: r for r in table_rows("12 GLOSSARY")[1:]}


_GLOSSARY_SOURCES: dict[str, Source] = {}


def glossary(term: str) -> Source:
    """The glossary entry's Source, made once per term."""
    if term in _GLOSSARY_SOURCES:
        return _GLOSSARY_SOURCES[term]
    r = GLOSSARY[term]
    _GLOSSARY_SOURCES[term] = section(f"Glossary: {term}", r["page"], r["quote"], SourceKind.GLOSSARY,
                                      ident="src.glossary-" + term.lower().replace(" ", "-"))
    return _GLOSSARY_SOURCES[term]


# ---- statements, kept beside their rows (scratch/write_statements.py writes season/statements.jsonl)
import sys as _sys  # noqa: E402

_sys.path.insert(0, str(ROOT / "skills" / "season-rules-breakdown" / "references"))
from statement_kit import st, num  # noqa: E402

ST: list[dict] = []


def add_rows(stid: str, *ids: str) -> None:
    """Name more rows in a statement written earlier (rows a later pass made from its words)."""
    s_ = next(x for x in ST if x["id"] == stid)
    s_["rows"] = list(s_["rows"]) + [i for i in ids if i not in s_["rows"]]


def add_object(stid: str, *ids: str) -> None:
    """Name rows a statement only uses (made from another source's words) in its `object`."""
    s_ = next(x for x in ST if x["id"] == stid)
    s_["object"] = list(s_["object"]) + [i for i in ids if i not in s_["object"]]


def rule_text(key: str, start: str, end: str = "") -> str:
    """Exact words of rule `key` from `start` up to and including `end` (or to the sentence's end): read from quotes."""
    text = QUOTES[key]["text"]
    i = text.index(start)
    if end:
        return text[i:text.index(end, i) + len(end)]
    j = text.find(". ", i)
    return text[i:] if j < 0 else text[i:j + 1]


for _key, _why in OUT_EVENT_RULES.items():
    _t = QUOTES[_key]["text"]
    ST.append(st(f"st.{_key.lower()}-1", _key, _t[:_t.find(". ", 40) + 1] if _t.find(". ", 40) > 0 else _t,
                 "IS", "", _why, scope="OUT_EVENT"))


# =====================================================================================================================
# Pass 4. Clock and penalties
# =====================================================================================================================
S6 = section("6", 41, "During RAPID REACT, 2 ALLIANCES (an ALLIANCE is a cooperative of up to 4 FIRST Robotics "
             "Competition teams) play MATCHES, set up and implemented per the details described below.")
S6_2 = section("6.2", 43, "The first phase of each MATCH is called Autonomous (AUTO) and consists of the first 15 "
               "seconds. During AUTO, ROBOTS operate without any DRIVE TEAM control or input. ROBOTS attempt to TAXI "
               "from the TARMAC, score CARGO in the HUB, and retrieve additional CARGO from around the FIELD. HUMAN "
               "PLAYERS attempt to score their CARGO in the HUB.")
S6_3 = section("6.3", 43, "The second phase of each MATCH is called the Teleoperated Period (TELEOP) and consists of "
               "the remaining 2 minutes and 15 seconds (2:15). During this phase, DRIVERS remotely operate ROBOTS to "
               "retrieve and score their CARGO in the HUB and engage with their HANGAR.")
S6_5 = section("6.5", 44, "Upon a rule violation, 1 or more of the penalties listed in Table 6-2 are assessed. ... "
               "MOMENTARY describes rule violations that happen for fewer than approximately 3 seconds. CONTINUOUS "
               "describes rule violations that happen for more than approximately 10 seconds. REPEATED describes rule "
               "violations that happen more than once within a MATCH.")
T5_1 = table_source("Table 5-1", "Table 5-1")
T6_2 = table_source("Table 6-2", "Table 6-2")
GL_MATCH = glossary("MATCH")
S11_2_1 = section("11.2.1", 110, "Per Section 6.5 Rule Violations, YELLOW CARDS are additive, meaning that a second "
                  "YELLOW CARD is automatically converted to a RED CARD. A team is issued a RED CARD for any subsequent "
                  "incident in which they receive an additional YELLOW CARD, including earning a second YELLOW CARD "
                  "during a single MATCH. ... During the Playoff MATCHES, a team receives a YELLOW or RED CARD for "
                  "their entire ALLIANCE. If 2 YELLOW CARDS are accrued by an ALLIANCE, the entire ALLIANCE is issued "
                  "a RED CARD. A RED CARD results in DISQUALIFICATION and the ALLIANCE loses the MATCH.")

# READING (amended): evidence_cutoff Blank.NOT_STATED: the one document these rows were read from prints no
# issue date (the Document row says where it was looked for); its sha256 identifies the edition read.
# READING (amended): Game.year 2022: the year the manual's title names ("2022 FIRST® Robotics Competition" /
# "Game Manual", l.9, the cover's title) and l.263: "This year’s game, and this manual, were presented at the 2022
# FIRST Robotics Competition Kickoff". Like the Document's version it is the document's own title, not a rule.
GAME = Game(id="game", label="MATCH", sources=(S6, S6_2, S6_3, S6_5, GL_MATCH), alliances=Count(2),
            robots_per_alliance=Count(3), teams_per_alliance=Count(4), match_end=Instant(150),
            momentary_under=Duration(3), continuous_over=Duration(10), evidence_cutoff=Blank.NOT_STATED,
            year=2022, name="RAPID REACT")
# READING (amended, E1): Game.name RAPID REACT: section 6 (p. 41, l.1026) names the game as "During RAPID REACT, 2 ALLIANCES ..."; the
# same name, with a trademark or service mark and its presenting sponsor, is in section 4. Cited by section 6.
# READING: 6 "an ALLIANCE is a cooperative of up to 4 ... teams": teams_per_alliance 4; 3 ROBOTS play (6.1.2 places
# DRIVER STATION 1-3 robots; the LINEUP glossary entry names 3 teams).
# READING: 6.2/6.3/Table 5-1: AUTO 0:15 then TELEOP 2:15; no pause between them is stated: match end 150 s.
AUTO = Period(id="period.auto", label="AUTO", sources=(S6_2, T5_1), kind=PeriodKind.PHASE, start=Instant(0),
              end=Instant(15), control=Control.AUTONOMOUS)
TELEOP = Period(id="period.teleop", label="TELEOP", sources=(S6_3, T5_1), kind=PeriodKind.PHASE, start=Instant(15),
                end=Instant(150), control=Control.DRIVER_OPERATED)
FINAL30 = Period(id="period.final-30", label="final 30 seconds of the MATCH", sources=(T5_1, G208, G404),
                 kind=PeriodKind.WINDOW, start=Instant(120), end=Instant(150), control=Blank.NOT_APPLICABLE)
BEFORE_FINAL30 = Period(id="period.before-final-30", label="MATCH except its final 30 seconds", sources=(G404,),
                        kind=PeriodKind.WINDOW, start=Instant(0), end=Instant(120), control=Blank.NOT_APPLICABLE)
AFTER10 = Period(id="period.after-match-10s", label="the 10 seconds after the MATCH", sources=(H312,),
                 kind=PeriodKind.WINDOW, start=Instant(150), end=Instant(160), control=Blank.NOT_APPLICABLE)
MATCH = (AUTO, TELEOP)

ST += [
    st("st.6-1", "6", "2 ALLIANCES (an ALLIANCE is a cooperative of up to 4 FIRST Robotics Competition teams) play MATCHES",
       "IS", "game", "play", measure="COUNT", number=num("2", "2", "items"), rows=["game"]),
    st("st.6.2-1", "6.2", "The first phase of each MATCH is called Autonomous (AUTO) and consists of the first 15 seconds.",
       "IS", "period.auto", "consists of", measure="DURATION", number=num("15", "15", "s"), rows=["period.auto", "game"]),
    st("st.6.2-2", "6.2", "During AUTO, ROBOTS operate without any DRIVE TEAM control or input.", "IS", "period.auto",
       "operate", rows=["period.auto"]),
    st("st.6.2-3", "6.2", "ROBOTS attempt to TAXI from the TARMAC, score CARGO in the HUB, and retrieve additional CARGO "
       "from around the FIELD. HUMAN PLAYERS attempt to score their CARGO in the HUB.", "IS", "", "attempt",
       scope="OUT_NOT_A_RULE"),
    st("st.6.3-1", "6.3", "The second phase of each MATCH is called the Teleoperated Period (TELEOP) and consists of the "
       "remaining 2 minutes and 15 seconds (2:15).", "IS", "period.teleop", "consists of", measure="DURATION",
       number=num("135", "135", "s"), rows=["period.teleop", "game"]),
    st("st.6.3-2", "6.3", "During this phase, DRIVERS remotely operate ROBOTS to retrieve and score their CARGO in the HUB "
       "and engage with their HANGAR.", "IS", "period.teleop", "operate", rows=["period.teleop"]),
    st("st.glossary-match-1", "Glossary: MATCH", GLOSSARY["MATCH"]["quote"], "IS", "game", "is",
       measure="DURATION", number=num("150", "150", "s"), rows=["game"]),
    st("st.table-5-1-1", "Table 5-1", "HANGAR ZONE protection engaged 0:30", "IS", "period.final-30", "engaged",
       rows=["period.final-30"]),
    st("st.table-5-1-2", "Table 5-1", " ... ".join(r["quote"] for r in table_rows("Table 5-1")[1:4]), "IS",
       "period.auto", "timer", object=["period.teleop"], rows=["period.auto", "period.teleop"]),
    st("st.table-5-1-3", "Table 5-1", " ... ".join(r["quote"] for r in table_rows("Table 5-1")[5:]), "IS", "",
       "audio cue", scope="OUT_NOT_A_RULE"),
]

# ---- penalties (Table 6-2), and the kinds of cost rules name
PENALTY_ROWS = {r["values"][0]: r for r in table_rows("Table 6-2")[1:]}
# READING (amended): term: each penalty's name as its penalty table and glossary print it (FOUL, YELLOW CARD,
# ...); a cost the manual gives only in ordinary words (a MATCH held, not allowed to participate, a verbal
# warning where no capitalised term is printed) is NOT_STATED. The answers name a rule's penalties by it.
FOUL = Penalty(id="pen.foul", label="FOUL", term="FOUL", sources=(T6_2,), points_to_opponent=Points(4),
               effect=PenaltyEffect.POINTS_TO_OPPONENT)
TECH = Penalty(id="pen.tech-foul", label="TECH FOUL", term="TECH FOUL", sources=(T6_2,), points_to_opponent=Points(8),
               effect=PenaltyEffect.POINTS_TO_OPPONENT)
YELLOW = Penalty(id="pen.yellow-card", label="YELLOW CARD", term="YELLOW CARD", sources=(T6_2,), points_to_opponent=Points(0),
                 effect=PenaltyEffect.WARNING)
RED = Penalty(id="pen.red-card", label="RED CARD", term="RED CARD", sources=(T6_2, S11_2_1), points_to_opponent=Points(0),
              effect=PenaltyEffect.DISQUALIFIED)
DISABLED = Penalty(id="pen.disabled", label="DISABLED", term="DISABLED", sources=(T6_2,), points_to_opponent=Points(0),
                   effect=PenaltyEffect.DISABLED)
HELD = Penalty(id="pen.match-held", label="MATCH won't start until corrected", term=Blank.NOT_STATED, sources=(G301,),
               points_to_opponent=Points(0), effect=PenaltyEffect.MATCH_HELD)
BARRED = Penalty(id="pen.not-allowed-to-participate", label="not allowed to participate in the MATCH", term=Blank.NOT_STATED, sources=(G101,),
                 points_to_opponent=Points(0), effect=PenaltyEffect.BARRED)
VERBAL = Penalty(id="pen.verbal-warning", label="Verbal warning", term=Blank.NOT_STATED, sources=(H108,), points_to_opponent=Points(0),
                 effect=PenaltyEffect.WARNING)
# READING: DISQUALIFIED (Table 6-2) is what a RED CARD does: PenaltyEffect.DISQUALIFIED holds its meaning (0 match
# points and 0 RP in qualification; the alliance 0 match points in playoffs); no row of its own.
ST += [
    st("st.table-6-2-1", "Table 6-2", PENALTY_ROWS["FOUL"]["quote"], "IS", "pen.foul", "credit",
       number=num("4", "4", "match points"), rows=["pen.foul"]),
    st("st.table-6-2-2", "Table 6-2", PENALTY_ROWS["TECH FOUL"]["quote"], "IS", "pen.tech-foul", "credit",
       number=num("8", "8", "match points"), rows=["pen.tech-foul"]),
    st("st.table-6-2-3", "Table 6-2", "YELLOW CARD a warning issued by the Head REFEREE for egregious ROBOT or team "
       "member behavior or rule violations.", "IS", "pen.yellow-card", "warning", rows=["pen.yellow-card"]),
    st("st.table-6-2-4", "Table 6-2", "A subsequent YELLOW CARD within the same tournament phase results in a RED CARD.",
       "IS", "pen.yellow-card", "results in", measure="COUNT", number=num("2", None, "items"), object=["pen.red-card"],
       conditions=[("MATCH_LEVEL", "within the same tournament phase")], rows=["addsup.team-yellow-cards"]),
    st("st.table-6-2-5", "Table 6-2", PENALTY_ROWS["RED CARD"]["quote"], "IS", "pen.red-card", "DISQUALIFIED",
       rows=["pen.red-card"]),
    st("st.table-6-2-6", "Table 6-2", PENALTY_ROWS["DISABLED"]["quote"], "IS", "pen.disabled", "deactivate",
       rows=["pen.disabled"]),
    st("st.table-6-2-7", "Table 6-2", PENALTY_ROWS["DISQUALIFIED"]["quote"], "IS", "pen.red-card", "0 points",
       rows=["pen.red-card"]),
    st("st.6.5-1", "6.5", "Upon a rule violation, 1 or more of the penalties listed in Table 6-2 are assessed.", "IS",
       "", "assessed", scope="OUT_NOT_A_RULE"),
    st("st.6.5-2", "6.5", "MOMENTARY describes rule violations that happen for fewer than approximately 3 seconds.", "IS",
       "game", "momentary", measure="DURATION", number=num(None, "3", "s"),
       rows=["game", "Trigger.LONGER_THAN_MOMENTARY"]),
    st("st.6.5-3", "6.5", "CONTINUOUS describes rule violations that happen for more than approximately 10 seconds.",
       "IS", "game", "continuous", measure="DURATION", number=num("10", None, "s"), rows=["game", "Trigger.CONTINUOUS"]),
    st("st.6.5-5", "6.5", "FIRST Robotics Competition uses 3 words in the context of how rules and violations are "
       "assessed in deliberate ways. These words provide general guidance to describe benchmarks to be used across the "
       "program. It is not the intent for REFEREES to provide a count during the time periods. ... See Section 11.2.1 "
       "YELLOW and RED CARDS for additional details.", "IS", "", "background", scope="OUT_NOT_A_RULE"),
    st("st.6.5-4", "6.5", "REPEATED describes rule violations that happen more than once within a MATCH.", "IS", "",
       "repeated", rows=["Trigger.REPEATED"]),
]

# ---- cards that add up within one MATCH (brief: in scope); carrying cards to later MATCHES stays out.
TEAM_CARDS = AddsUp(id="addsup.team-yellow-cards", label="second YELLOW CARD in a MATCH", sources=(S11_2_1, T6_2),
                    penalty=YELLOW, count=Count(2), becomes=RED, per=Per.EACH_TEAM,
                    levels=(MatchLevel.QUALIFICATION,))
ALLIANCE_CARDS = AddsUp(id="addsup.alliance-yellow-cards", label="2 YELLOW CARDS to an ALLIANCE in a Playoff MATCH",
                        sources=(S11_2_1,), penalty=YELLOW, count=Count(2), becomes=RED, per=Per.EACH_ALLIANCE,
                        levels=(MatchLevel.PLAYOFF,))
ST += [
    st("st.11.2.1-1", "11.2.1", "In addition to rule violations explicitly listed throughout the 2022 Game Manual, "
       "YELLOW CARDS and RED CARDS are used in FIRST Robotics Competition to address team and ROBOT behavior that does "
       "not align with the mission, values, and culture of FIRST. ... As noted in Section 6.5 Rule Violations and H201, "
       "the Head REFEREE may assign a YELLOW CARD as a warning, or a RED CARD for DISQUALIFICATION in MATCH ... A "
       "YELLOW or RED CARD is indicated by the Head REFEREE standing in front of the team’s DRIVER STATION", "IS", "",
       "background", scope="OUT_NOT_A_RULE"),
    st("st.11.2.1-2", "11.2.1", "A team is issued a RED CARD for any subsequent incident in which they receive an "
       "additional YELLOW CARD, including earning a second YELLOW CARD during a single MATCH.", "IS",
       "pen.yellow-card", "converted", measure="COUNT", number=num("2", None, "items"), object=["pen.red-card"],
       conditions=[("MATCH_LEVEL", "during a single MATCH")], rows=["addsup.team-yellow-cards"]),
    st("st.11.2.1-3", "11.2.1", "A team that has received either a YELLOW CARD or a RED CARD carries a YELLOW CARD into "
       "subsequent MATCHES, except as noted below. ... Once a team receives a YELLOW or RED CARD, its team number is "
       "presented with a yellow background ... All YELLOW CARDS are cleared in FMS at the conclusion of Practice, "
       "Qualification, and division Playoff MATCHES.", "IS", "", "carried into later matches", scope="OUT_EVENT"),
    st("st.11.2.1-4", "11.2.1", "During the Playoff MATCHES, a team receives a YELLOW or RED CARD for their entire "
       "ALLIANCE. If 2 YELLOW CARDS are accrued by an ALLIANCE, the entire ALLIANCE is issued a RED CARD.", "IS",
       "pen.yellow-card", "accrued", measure="COUNT", number=num("2", None, "items"), object=["pen.red-card"],
       conditions=[("MATCH_LEVEL", "During the Playoff MATCHES")], rows=["addsup.alliance-yellow-cards"]),
    st("st.11.2.1-6", "11.2.1", "YELLOW and RED CARDS are applied based on the following: ... Time YELLOW or RED CARDS "
       "earned: MATCH to which CARD is applied: ... Please see examples of the application of YELLOW and RED CARDS as "
       "shown in Section 6.5.1 Violation Details.", "IS", "", "which match a card applies to", scope="OUT_EVENT"),
    st("st.11.2.1-5", "11.2.1", "A RED CARD results in DISQUALIFICATION and the ALLIANCE loses the MATCH. If both "
       "ALLIANCES receive RED CARDS, the ALLIANCE which committed the action earning the RED CARD first chronologically "
       "is DISQUALIFIED and loses the MATCH.", "IS", "pen.red-card", "loses", rows=["pen.red-card"]),
]

# =====================================================================================================================
# Pass 5a. The FIELD (section 5): named things, zones, sizes
# =====================================================================================================================
NA, NS = Blank.NOT_APPLICABLE, Blank.NOT_STATED
SH, EA, ET, ER = Belonging.SHARED, Belonging.EACH_ALLIANCE, Belonging.EACH_TEAM, Belonging.EACH_ROBOT


def own(row) -> Copy: return Copy(of=row, side=Side.OWN)
def opponent(row) -> Copy: return Copy(of=row, side=Side.OPPONENT)
def any_copy(row) -> Copy: return Copy(of=row, side=Side.ANY)


def ftin(ft, inches=0) -> Length:
    return Length(Fraction(ft) * 12 + Fraction(inches), "in")


def thing(ident, label, srcs, kind, belongs, copies, part_of=(), members=(), leaves_out=(), **kw) -> Thing:
    return Thing(id=ident, label=label, sources=tuple(srcs), kind=kind, belongs=belongs, copies=copies,
                 part_of=tuple(part_of), members=tuple(members), leaves_out=tuple(leaves_out), **kw)


def zone(ident, label, srcs, belongs, copies, top, tape, part_of=(), form=ZoneForm.VOLUME, **kw) -> Zone:
    return Zone(id=ident, label=label, sources=tuple(srcs), form=form, belongs=belongs, copies=copies, top=top,
                tape=tape, part_of=tuple(part_of), **kw)


def nominal(v) -> Band:
    return Band(nominal=v, least=NS, most=NS, exactness=Exactness.NOMINAL)


def approx(v) -> Band:
    return Band(nominal=v, least=NS, most=NS, exactness=Exactness.APPROXIMATE)


FIELD_DIMENSIONS_NOMINAL = True  # section 5: "dimensions included in the manual are nominal" (until Pass 5a ends)


def dim(ident, label, srcs, of, measure, value, reference=NA) -> Dimension:
    srcs = tuple(srcs) + ((S5,) if FIELD_DIMENSIONS_NOMINAL and S5 not in srcs else ())
    return Dimension(id=ident, label=label, sources=tuple(srcs), of=of, measure=measure,
                     value=value if isinstance(value, Band) else nominal(value), reference=reference)


def state(ident, label, srcs, actor, *, involves=(), conditions=(), judged=Judge.OFFICIALS, nature=Nature.STATE,
          term=Blank.NOT_ENTERED, **kw) -> Achievement:
    return Achievement(id=ident, label=label, sources=tuple(srcs), actor=actor, term=term,
                       test=Observed(nature=nature, judged_by=judged, involves=tuple(involves),
                                     conditions=tuple(conditions), **kw))


def touches(who, part, things, excludes=(), via=(), within=(), touching=True, support=Support.CONTACT) -> Touches:
    return Touches(robot=who, part=part, things=tuple(things), excludes=tuple(excludes), via=tuple(via),
                   within=tuple(within), touching=touching, support=support)


def in_zone(who, part, test, *zones) -> InZone:
    return InZone(robot=who, part=part, test=test, zones=tuple(zones))


def in_state(who, st_, holds=True) -> InState:
    return InState(robot=who, state=st_, holds=holds)


A, O, RCV = Tested.ACTOR, Tested.OTHER_ROBOT, Tested.RECEIVER


FIELD_KINDS = ThingKind.FIXED_STRUCTURE
S5 = section("5", 19, "The ARENA includes all elements of the game infrastructure that are required to play RAPID "
             "REACTSM: the FIELD, CARGO, and all equipment needed for FIELD and ROBOT management. ... Illustrations "
             "included in this section are for a general visual understanding of the RAPID REACT ARENA, and dimensions "
             "included in the manual are nominal.")
# READING: 5 "dimensions included in the manual are nominal": every field Dimension below is Exactness.NOMINAL
# (APPROXIMATE where the manual writes "approximately" or "~").
ST += [
    st("st.5-1", "5", "The ARENA includes all elements of the game infrastructure that are required to play RAPID "
       "REACTSM: the FIELD, CARGO, and all equipment needed for FIELD and ROBOT management.", "IS", "thing.arena",
       "includes", object=["thing.field", "piece.cargo"], rows=["thing.arena", "thing.arena-management-equipment"]),
    st("st.5-2", "5", "The ARENA is modular and assembled, used, disassembled, and shipped many times during the "
       "competition season. ... Successful teams will design ROBOTS that are insensitive to these variations. ... "
       "Please refer to the official drawings for exact dimensions, tolerances, and construction details.", "IS", "",
       "background", scope="OUT_NOT_A_RULE"),
]

# ---- 5.1 FIELD
S5_1 = section("5.1", 19, "Each FIELD for RAPID REACT is a 27 ft. (~823 cm) by 54 ft. (~1646 cm) carpeted area bound "
               "by and including the inward- and upward-facing surfaces of the guardrails, inward-facing surfaces of "
               "the ALLIANCE WALLS, and the front vertical faces of the TERMINALS. ... The FIELD is populated with the "
               "following elements: 1 HUB (including 1 UPPER HUB and 1 LOWER HUB), 2 HANGARS (a red HANGAR and a blue "
               "HANGAR), 2 TERMINALS, and 14 CARGO RINGS. ... Guardrails form the long edges of the FIELD. Guardrails "
               "are a 1 ft. 8 in. (~51 cm) tall system of transparent polycarbonate ... There are 4 gates in the "
               "guardrail ... The gate passthrough, when open, is 3 ft. 2 in. (~97 cm) wide. ... The total length of "
               "the cable protector run is 10 ft. 10⅝ in. (~332 cm).")
GL_FIELD = glossary("FIELD")
# READING (amended, WP4): 5 "The ARENA includes ... the FIELD, CARGO, and all equipment needed for FIELD and ROBOT
# management": the ARENA is a GROUPING written after its members (end of Pass 5a), so the FIELD names no part_of.
FIELD = thing("thing.field", "FIELD", (S5_1, GL_FIELD, FE_5), ThingKind.FIELD, SH, Count(1), term="FIELD")
CARPET = thing("thing.carpet", "FIELD carpet", (S5_1,), FIELD_KINDS, SH, Count(1), part_of=(FIELD,),
               term=Blank.NOT_STATED)
GUARDRAIL = thing("thing.guardrail", "guardrail", (S5_1,), FIELD_KINDS, SH, Count(2), part_of=(FIELD,),
                  term=Blank.NOT_STATED)
# READING: 5.1 the FIELD is bound by and includes the guardrails' inward- and upward-facing surfaces: guardrails are
# part_of the FIELD; "Guardrails form the long edges": 2 copies.
GATE = thing("thing.gate", "gate", (S5_1,), FIELD_KINDS, SH, Count(4), part_of=(GUARDRAIL,), term=Blank.NOT_STATED)
CABLE_PROTECTOR = thing("thing.cable-protector", "cable protector run", (S5_1, FE_2, FE_3), FIELD_KINDS, SH, Count(1),
                        part_of=(FIELD,), term=Blank.NOT_STATED)
CP_FLOOR = thing("thing.cable-protector-floor-segment", "cable protector floor segment", (S5_1,), FIELD_KINDS, SH,
                 NS, part_of=(CABLE_PROTECTOR,), term=Blank.NOT_STATED)
CP_EXIT = thing("thing.cable-protector-exit-segment", "cable protector exit segment", (S5_1,), FIELD_KINDS, SH,
                Count(1), part_of=(CABLE_PROTECTOR,), term=Blank.NOT_STATED)
FIELD_DIMS = [
    dim("dim.field-width", "FIELD 27 ft.", (S5_1, GL_FIELD), FIELD, Measure.WIDTH, ftin(27)),
    dim("dim.field-depth", "FIELD 54 ft.", (S5_1, GL_FIELD), FIELD, Measure.DEPTH, ftin(54)),
    dim("dim.guardrail-height", "guardrail 1 ft. 8 in. tall", (S5_1,), GUARDRAIL, Measure.HEIGHT, ftin(1, 8)),
    dim("dim.gate-width", "gate passthrough 3 ft. 2 in. wide", (S5_1,), GATE, Measure.WIDTH, ftin(3, 2)),
    dim("dim.cable-protector-length", "cable protector run 10 ft. 10⅝ in.", (S5_1,), CABLE_PROTECTOR, Measure.LENGTH,
        ftin(10, Fraction(85, 8))),
    dim("dim.cp-floor-height", "floor segment ¾ in. tall", (S5_1,), CP_FLOOR, Measure.HEIGHT, Length(Fraction(3, 4), "in")),
    dim("dim.cp-floor-width", "floor segment 7 in. wide", (S5_1,), CP_FLOOR, Measure.WIDTH, Length(7, "in")),
    # READING (amended, WP4): 5.1 "The floor segments are ¾ in. (~2 cm) tall ... It is secured to the carpet using hook
    # fastener which increases the height to approximately ⅞ in.": the floor segments' top, not the whole run's (its
    # exit segment is 7 in. tall).
    dim("dim.cp-floor-height-fastened", "approximately ⅞ in. with hook fastener", (S5_1,), CP_FLOOR,
        Measure.TOP_ABOVE, approx(Length(Fraction(7, 8), "in")), Datum.FIELD_CARPET),
    dim("dim.cp-exit-height", "exit segment 7 in. tall", (S5_1,), CP_EXIT, Measure.HEIGHT, Length(7, "in")),
    dim("dim.cp-exit-width", "exit segment 6⅛ in. wide", (S5_1,), CP_EXIT, Measure.WIDTH, Length(Fraction(49, 8), "in")),
    dim("dim.cp-exit-depth", "exit segment 1¾ in. deep", (S5_1,), CP_EXIT, Measure.DEPTH, Length(Fraction(7, 4), "in")),
]
ST += [
    st("st.5.1-1", "5.1", "Each FIELD for RAPID REACT is a 27 ft. (~823 cm) by 54 ft. (~1646 cm) carpeted area bound by "
       "and including the inward- and upward-facing surfaces of the guardrails, inward-facing surfaces of the ALLIANCE "
       "WALLS, and the front vertical faces of the TERMINALS.", "IS", "thing.field", "is", measure="WIDTH",
       number=num("27", "27", "ft"), rows=["thing.field", "dim.field-width", "dim.field-depth", "thing.carpet"]),
    st("st.glossary-field-1", "Glossary: FIELD", GLOSSARY["FIELD"]["quote"], "IS", "thing.field", "is",
       measure="DEPTH", number=num("54", "54", "ft"), rows=["thing.field", "dim.field-width", "dim.field-depth"]),
    st("st.5.1-2", "5.1", "The FIELD is populated with the following elements: ... 1 HUB (including 1 UPPER HUB and 1 "
       "LOWER HUB), ... 2 HANGARS (a red HANGAR and a blue HANGAR), ... 2 TERMINALS, and ... 14 CARGO RINGS.", "IS",
       "thing.field", "is populated with", measure="COUNT", number=num("14", "14", "items"),
       rows=["thing.hub", "thing.hangar", "thing.terminal", "thing.cargo-ring"]),
    st("st.5.1-3", "5.1", "The surface of the FIELD is low pile carpet, Shaw Floors, Philadelphia Commercial, Neyland II "
       "20, “66561 Medallion” ... The edge of the carpet is secured to the venue floor using 3M™ Premium Matte Cloth "
       "(Gaffers) Tape GT2 or comparable gaffers tape.", "IS", "thing.carpet", "is", rows=["thing.carpet"]),
    st("st.5.1-4", "5.1", "Guardrails form the long edges of the FIELD. Guardrails are a 1 ft. 8 in. (~51 cm) tall system "
       "of transparent polycarbonate supported on the top and bottom by aluminum extrusion.", "IS", "thing.guardrail",
       "tall", measure="HEIGHT", number=num("20", "20", "in"), rows=["thing.guardrail", "dim.guardrail-height"]),
    st("st.5.1-5", "5.1", "There are 4 gates in the guardrail that allow access to the FIELD for placement and removal of "
       "ROBOTS. The gate passthrough, when open, is 3 ft. 2 in. (~97 cm) wide.", "IS", "thing.gate", "wide",
       measure="WIDTH", number=num("38", "38", "in"), rows=["thing.gate", "dim.gate-width"]),
    st("st.5.1-6", "5.1", "Gates are closed and shielded during the MATCH. ... There are 2 versions of guardrails and "
       "DRIVER STATIONS used for competitions. ... All illustrations in this manual show the traditional FIELD design.",
       "IS", "", "background", scope="OUT_NOT_A_RULE"),
    st("st.5.1-7", "5.1", "A run of black HDPE cable protectors extends from the guardrail on the scoring table side of "
       "the FIELD to the nearest LOWER EXIT of the HUB, straddling the CENTER LINE. A cable protector run is made up of "
       "multiple floor segments and an exit segment. The total length of the cable protector run is 10 ft. 10⅝ in. "
       "(~332 cm).", "IS", "thing.cable-protector", "length", measure="LENGTH", number=num("130 5/8", "130 5/8", "in"),
       rows=["thing.cable-protector", "thing.cable-protector-floor-segment", "thing.cable-protector-exit-segment",
             "dim.cable-protector-length"]),
    st("st.5.1-8", "5.1", "The floor segments are ¾ in. (~2 cm) tall, 7 in. (~18 cm) wide, with ~45° lead in ramps on "
       "each leading edge. It is secured to the carpet using hook fastener which increases the height to approximately "
       "⅞ in. (~2 cm).", "IS", "thing.cable-protector-floor-segment", "tall", measure="HEIGHT",
       number=num("3/4", "3/4", "in"), rows=["dim.cp-floor-height", "dim.cp-floor-width", "dim.cp-floor-height-fastened"]),
    st("st.5.1-9", "5.1", "Exit segments are attached to the guardrail with hook fastener and are 7 in. (~18 cm) tall, "
       "6⅛ in. (~15 cm) wide and 1¾ in. (~4 cm) deep.", "IS", "thing.cable-protector-exit-segment", "tall",
       measure="HEIGHT", number=num("7", "7", "in"), rows=["dim.cp-exit-height", "dim.cp-exit-width", "dim.cp-exit-depth"]),
]

# ---- 5.2 Zones and markings
S5_2 = section("5.2", 22, "FIELD zones and markings of consequence are described below. Unless otherwise specified, "
               "the tape used to mark lines and zones throughout the FIELD is 2-in. (~5 cm) 3M™ Premium Matte Cloth "
               "(Gaffers) Tape (GT2) or comparable gaffers tape. ... TARMAC: 1 of 4 (2 per ALLIANCE) 12 ft. 9 in. "
               "(~389 cm) wide by 7 ft. ¾ in. (~215 cm) deep infinitely tall volumes bounded by and including the "
               "ALLIANCE colored tape.")
S5_6 = section("5.6", 34, "An ALLIANCE WALL consists of 3 DRIVER STATIONS and a HANGAR WALL.")
S5_6_1 = section("5.6.1", 35, "A DRIVER STATION is 1 of 3 assigned positions in an ALLIANCE WALL from where a DRIVE "
                 "TEAM operates their ROBOT. Each DRIVER STATION is made from a 3 ft. ¾ in. (~93 cm) tall diamond plate "
                 "base topped with a 3 ft. 6 in. (~107 cm) tall transparent plastic sheet and a top rail. An aluminum "
                 "shelf is attached to each DRIVER STATION to support an OPERATOR CONSOLE. The shelf is 5 ft. 9 in. "
                 "(~175 cm) wide and 1 ft. ¼ in. (~31 cm) deep. There is a 4 ft. 6 in. (~137 cm) long by 2 in. "
                 "(nominal) wide strip of hook-and-loop tape (“loop” side) along the center of the support shelf that "
                 "may be used to secure the OPERATOR CONSOLE to the shelf.")
# READING (amended, WP4): 5.2 "the tape used to mark lines and zones throughout the FIELD is 2-in."; the same tape
# also bounds zones outside the FIELD (ALLIANCE AREA "ALLIANCE colored tape", TERMINAL AREA "purple tape"), so it is
# laid on the FIELD, not a portion of it: no part_of.
TAPE = thing("thing.field-tape", "tape marking lines and zones", (S5_2,), ThingKind.MARKING, SH, NS,
             term=Blank.NOT_STATED)
ALLIANCE_AREA = zone("zone.alliance-area", "ALLIANCE AREA", (S5_2, glossary("ALLIANCE AREA")), EA, Count(1),
                     Unbounded.UNBOUNDED, Tape.INCLUDED, term="ALLIANCE AREA")
# READING: 5.2 the ALLIANCE AREA lies outside the FIELD (beyond the ALLIANCE WALL): not part_of the FIELD. "It includes
# neither the TERMINAL AREA nor the TERMINAL": they are separate zones and things, not part_of it.
# READING (amended, C1): the owner's ruling of 2026-12-02. 5.1 "The FIELD is populated with the following elements:
# 1 HUB ..., 2 HANGARS ..., 2 TERMINALS, and 14 CARGO RINGS." (l.603-611, p. 20): every element listed is part of the
# FIELD, the TERMINAL too, though the FIELD's boundary takes only its "front vertical faces" (l.593, p. 19). The
# ALLIANCE WALL ("an ARENA element", glossary) is part of the FIELD, which is "bound by and including ...
# inward-facing surfaces of the ALLIANCE WALLS" (l.593): the ARENA's members are only its definition's items, so an
# ARENA element is part of one of them.
ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", (S5_6, glossary("ALLIANCE WALL"), S5_1), FIELD_KINDS, EA,
                      Count(1), part_of=(FIELD,), term="ALLIANCE WALL")
TERMINAL = thing("thing.terminal", "TERMINAL", (S5_1, glossary("TERMINAL")), FIELD_KINDS, EA, Count(1),
                 part_of=(FIELD,), term="TERMINAL")
# READING: 5.5 "Each TERMINAL is shared between ALLIANCES"; 6.1.1 "the TERMINAL closest to its ALLIANCE AREA": the
# TERMINAL belongs EACH_ALLIANCE (the copy nearest each alliance), either alliance may use either (rules about using
# any TERMINAL name Copy(terminal, ANY)).
CARGO_LINE = thing("thing.cargo-line", "CARGO LINE", (S5_2, glossary("CARGO LINE")), ThingKind.MARKING, EA, Count(1),
                   part_of=(FIELD,), term="CARGO LINE")
CARGO_LINE_START = thing("thing.cargo-line-start", "start of the CARGO LINE", (S5_2,), ThingKind.FEATURE, EA, Count(1),
                         part_of=(CARGO_LINE,), term=Blank.NOT_STATED)
# READING (amended, WP4): 5.2 CARGO LINE "starts 1 ft. (~30 cm) from the intersection of the TERMINAL and the ALLIANCE
# WALL": a FEATURE at a corner where two things meet lists both in part_of.
WALL_TERMINAL_CORNER = thing("thing.terminal-wall-intersection", "intersection of the TERMINAL and the ALLIANCE WALL",
                             (S5_2,), ThingKind.FEATURE, EA, Count(1), part_of=(ALLIANCE_WALL, TERMINAL),
                             term=Blank.NOT_STATED)
CARGO_RING = thing("thing.cargo-ring", "CARGO RING", (S5_1, S5_2, glossary("CARGO RING"), FE_4, FE_5), ThingKind.MARKING, SH, Count(14),
                   part_of=(FIELD,), term="CARGO RING")
CENTER_LINE = thing("thing.center-line", "CENTER LINE", (S5_2, glossary("CENTER LINE")), ThingKind.MARKING, SH,
                    Count(1), part_of=(FIELD,), term="CENTER LINE")
HANGAR_ZONE = zone("zone.hangar-zone", "HANGAR ZONE", (S5_2, glossary("HANGAR ZONE"), FE_3, FE_5), EA, Count(1),
                   Unbounded.UNBOUNDED, Tape.INCLUDED, part_of=(FIELD,), term="HANGAR ZONE")
# READING (amended, WP4): 5.2 "SHADOW LINE: a black line that lies directly below the MID RUNG": the manual says only
# where it lies; it is not in the HANGAR's list of parts (5.4), and 5.2 says where markings are, not that this line
# forms part of the FIELD: no part_of.
SHADOW_LINE = thing("thing.shadow-line", "SHADOW LINE", (S5_2, glossary("SHADOW LINE")), ThingKind.MARKING, EA,
                    Count(1), term="SHADOW LINE")
# READING (amended, WP4): 5.2 STARTING LINE "located 2 ft. 4 in. (~71 cm) from the back of the DRIVER STATION diamond
# plate panel"; 6.1.3 "stage inside their ALLIANCE AREA and behind the STARTING LINE"; 5.1 the FIELD is bound by the
# ALLIANCE WALLS' "inward-facing surfaces": the line lies in the ALLIANCE AREA, outside the FIELD: no part_of.
STARTING_LINE = thing("thing.starting-line", "STARTING LINE", (S5_2, glossary("STARTING LINE"), FE_3), ThingKind.MARKING,
                      EA, Count(1), term="STARTING LINE")
TARMAC_1, TARMAC_2 = TARMACS = [zone(f"zone.tarmac-{k}", f"TARMAC {k}", (S5_2, FE_3), EA, Count(1), Unbounded.UNBOUNDED,
                                     Tape.INCLUDED, part_of=(FIELD,), term=Blank.NOT_STATED) for k in (1, 2)]
# READING (amended): term NOT_STATED on each TARMAC copy (the manual does not number them); the GROUPING below carries
# the glossary's TARMAC.
# READING: 5.2 TARMAC "1 of 4 (2 per ALLIANCE)"; Table 6-1 TAXI tests "the TARMAC from which it started": one Zone per
# copy (numbered 1, 2 in no stated order), their sizes on the GROUPING.
# READING (amended, B1): unordered (no ordered_by): "TARMAC: 1 of 4 (2 per ALLIANCE)" (5.2, l.681) and every other
# line name the copies only together; the answers name each copy "TARMAC, of 2", with no member number.
TARMAC = thing("thing.tarmacs", "TARMAC", (S5_2, glossary("TARMAC")), ThingKind.GROUPING, EA, Count(2),
               members=TARMACS, term="TARMAC")
TERMINAL_AREA = zone("zone.terminal-area", "TERMINAL AREA", (S5_2, glossary("TERMINAL AREA"), FE_3), EA, Count(1),
                     Unbounded.UNBOUNDED, Tape.INCLUDED, term="TERMINAL AREA")
# READING: 6.1.3 "the TERMINAL AREA furthest from their ALLIANCE AREA": each alliance's copy is the one nearest it
# (EACH_ALLIANCE); the furthest is Copy(terminal area, OPPONENT). It lies behind the TERMINAL, outside the FIELD.
TERMINAL_AREA_BACK = thing("thing.terminal-area-back", "back of the TERMINAL AREA", (S5_2,), ThingKind.FEATURE, EA,
                           Count(1), part_of=(TERMINAL_AREA,), term=Blank.NOT_STATED)
TERMINAL_STARTING_LINE = thing("thing.terminal-starting-line", "TERMINAL STARTING LINE",
                               (S5_2, glossary("TERMINAL STARTING LINE")), ThingKind.MARKING, EA, Count(1),
                               term="TERMINAL STARTING LINE")
DRIVER_STATION = thing("thing.driver-station", "DRIVER STATION", (S5_6_1, glossary("DRIVER STATION")), FIELD_KINDS, ET,
                       Count(1), part_of=(ALLIANCE_WALL,), term="DRIVER STATION")
# READING: DRIVER STATION "1 of 3 assigned positions ... from where a DRIVE TEAM operates their ROBOT"; H307 "the DRIVER
# STATION to which the team is assigned": each TEAM owns one (EACH_TEAM).
DS_PLATE = thing("thing.ds-diamond-plate", "DRIVER STATION diamond plate base", (S5_2, S5_6_1), FIELD_KINDS, ET, Count(1),
                 part_of=(DRIVER_STATION,), term=Blank.NOT_STATED)
DS_PLATE_BACK = thing("thing.ds-diamond-plate-back", "back of the DRIVER STATION diamond plate panel", (S5_2,),
                      ThingKind.FEATURE, ET, Count(1), part_of=(DS_PLATE,), term=Blank.NOT_STATED)
ZONE_DIMS = [
    dim("dim.tape-width", "tape 2 in.", (S5_2,), TAPE, Measure.WIDTH, Length(2, "in")),
    dim("dim.alliance-area-width", "ALLIANCE AREA 30 ft. wide", (S5_2,), ALLIANCE_AREA, Measure.WIDTH, ftin(30)),
    dim("dim.alliance-area-depth", "ALLIANCE AREA 8 ft. 10 in. deep", (S5_2,), ALLIANCE_AREA, Measure.DEPTH, ftin(8, 10)),
    dim("dim.cargo-line-length", "CARGO LINE 3 ft.", (S5_2,), CARGO_LINE, Measure.LENGTH, ftin(3)),
    dim("dim.cargo-line-start", "starts 1 ft. from the TERMINAL and ALLIANCE WALL", (S5_2,), CARGO_LINE_START,
        Measure.DISTANCE, ftin(1), own(WALL_TERMINAL_CORNER)),
    dim("dim.cargo-line-from-wall", "1 ft. from the ALLIANCE WALL", (S5_2,), CARGO_LINE, Measure.HORIZONTAL_DISTANCE,
        ftin(1), own(ALLIANCE_WALL)),
    dim("dim.cargo-ring-thickness", "CARGO RING ⅛ in. thick", (S5_2,), CARGO_RING, Measure.THICKNESS,
        Length(Fraction(1, 8), "in")),
    dim("dim.cargo-ring-diameter", "CARGO RING 1¾ in. diameter", (S5_2,), CARGO_RING, Measure.DIAMETER,
        Length(Fraction(7, 4), "in")),
    dim("dim.center-line-angle", "~66° to the guardrail", (S5_2,), CENTER_LINE, Measure.ANGLE, approx(Angle(66)),
        GUARDRAIL),
    dim("dim.hangar-zone-width", "HANGAR ZONE 9 ft. 8 in. wide", (S5_2,), HANGAR_ZONE, Measure.WIDTH, ftin(9, 8)),
    dim("dim.hangar-zone-depth", "HANGAR ZONE 10 ft. 8¾ in. deep", (S5_2,), HANGAR_ZONE, Measure.DEPTH,
        ftin(10, Fraction(35, 4))),
    # READING (amended, WP4): 5.2 "located 2 ft. 4 in. (~71 cm) from the back of the DRIVER STATION diamond plate
    # panel"; 6.1.3 "inside their ALLIANCE AREA and behind the STARTING LINE": each line is measured from its own wall's
    # stations, Copy OWN (at the line's EACH_ALLIANCE level, all three of that alliance's), not either alliance's.
    dim("dim.starting-line", "STARTING LINE 2 ft. 4 in. from the DRIVER STATION panel", (S5_2,), STARTING_LINE,
        Measure.HORIZONTAL_DISTANCE, ftin(2, 4), own(DS_PLATE_BACK)),
    dim("dim.tarmac-width", "TARMAC 12 ft. 9 in. wide", (S5_2,), TARMAC, Measure.WIDTH, ftin(12, 9)),
    dim("dim.tarmac-depth", "TARMAC 7 ft. ¾ in. deep", (S5_2,), TARMAC, Measure.DEPTH, ftin(7, Fraction(3, 4))),
    dim("dim.terminal-area-width", "TERMINAL AREA 7 ft. 8½ in. wide", (S5_2,), TERMINAL_AREA, Measure.WIDTH,
        ftin(7, Fraction(17, 2))),
    dim("dim.terminal-area-depth", "TERMINAL AREA 6 ft. 9 in. deep", (S5_2,), TERMINAL_AREA, Measure.DEPTH, ftin(6, 9)),
    dim("dim.terminal-starting-line", "2 ft. from the back of the TERMINAL AREA", (S5_2,), TERMINAL_STARTING_LINE,
        Measure.HORIZONTAL_DISTANCE, ftin(2), own(TERMINAL_AREA_BACK)),
]
# READING: 5.2 STARTING LINE "2 ft. 4 in. ... from the back of the DRIVER STATION diamond plate panel": the panel of the
# DRIVER STATIONS of the same ALLIANCE WALL; DRIVER STATION is each team's, so the reference is the alliance's own
# (all in one wall, one line; amended, WP4: Copy OWN). The line's own tape width (2 in.) is the general tape Dimension.
ST += [
    st("st.5.2-1", "5.2", "FIELD zones and markings of consequence are described below.", "IS", "", "background",
       scope="OUT_NOT_A_RULE"),
    st("st.5.2-2", "5.2", "Unless otherwise specified, the tape used to mark lines and zones throughout the FIELD is 2-in. "
       "(~5 cm) 3M™ Premium Matte Cloth (Gaffers) Tape (GT2) or comparable gaffers tape.", "IS", "thing.field-tape",
       "is", measure="WIDTH", number=num("2", "2", "in"), rows=["thing.field-tape", "dim.tape-width"]),
    st("st.5.2-3", "5.2", "ALLIANCE AREA: a 30 ft. (~914 cm) wide by 8 ft. 10 in. (~269 cm) deep infinitely tall volume "
       "formed by, and including the ALLIANCE WALL, the edge of the carpet, and ALLIANCE colored tape. It includes "
       "neither the TERMINAL AREA nor the TERMINAL.", "IS", "zone.alliance-area", "is", measure="WIDTH",
       number=num("30", "30", "ft"), rows=["zone.alliance-area", "dim.alliance-area-width", "dim.alliance-area-depth"]),
    st("st.glossary-alliance-area-1", "Glossary: ALLIANCE AREA", GLOSSARY["ALLIANCE AREA"]["quote"], "IS",
       "zone.alliance-area", "is", rows=["zone.alliance-area"]),
    st("st.glossary-alliance-wall-1", "Glossary: ALLIANCE WALL", GLOSSARY["ALLIANCE WALL"]["quote"], "IS",
       "thing.alliance-wall", "consists of", rows=["thing.alliance-wall"]),
    st("st.glossary-terminal-1", "Glossary: TERMINAL", GLOSSARY["TERMINAL"]["quote"], "IS", "thing.terminal",
       "consists of", rows=["thing.terminal"]),
    st("st.5.2-4", "5.2", "CARGO LINE: a 3 ft. (~91 cm) black line that starts 1 ft. (~30 cm) from the intersection of "
       "the TERMINAL and the ALLIANCE WALL and runs parallel to and 1 ft. (~30 cm) from the ALLIANCE WALL.", "IS",
       "thing.cargo-line", "is", measure="LENGTH", number=num("3", "3", "ft"),
       rows=["thing.cargo-line", "thing.cargo-line-start", "thing.terminal-wall-intersection", "dim.cargo-line-length",
             "dim.cargo-line-start", "dim.cargo-line-from-wall"]),
    st("st.glossary-cargo-line-1", "Glossary: CARGO LINE", GLOSSARY["CARGO LINE"]["quote"], "IS", "thing.cargo-line",
       "is", rows=["thing.cargo-line"]),
    st("st.5.2-5", "5.2", "CARGO RING: 1 of 14 small rings used to keep the CARGO in place prior to the start of the "
       "MATCH. Rings are ⅛ in. (~3mm) thick, 1¾ in. (~4 cm) diameter O-rings (McMaster Item#: 9452K63). 12 rings are "
       "placed around the HUB, and 1 ring is in front of each TERMINAL. They are secured to FIELD carpet with red or blue "
       "tape to indicate the color CARGO to be placed on it.", "IS", "thing.cargo-ring", "is", measure="COUNT",
       number=num("14", "14", "items"),
       rows=["thing.cargo-ring", "dim.cargo-ring-thickness", "dim.cargo-ring-diameter", "thing.hub-cargo-rings",
             "thing.terminal-cargo-ring"]),
    st("st.glossary-cargo-ring-1", "Glossary: CARGO RING", GLOSSARY["CARGO RING"]["quote"], "IS", "thing.cargo-ring",
       "is", rows=["thing.cargo-ring"]),
    st("st.5.2-6", "5.2", "CENTER LINE: a white line that bisects the length of the FIELD at a ~66° angle to the "
       "guardrail", "IS", "thing.center-line", "is", measure="ANGLE", number=num("66", "66", "deg"),
       rows=["thing.center-line", "dim.center-line-angle"]),
    st("st.glossary-center-line-1", "Glossary: CENTER LINE", GLOSSARY["CENTER LINE"]["quote"], "IS",
       "thing.center-line", "is", rows=["thing.center-line"]),
    st("st.5.2-7", "5.2", "HANGAR ZONE: a 9 ft. 8 in. (~295 cm) wide, 10 ft. 8¾ in. (327 cm) deep, and infinitely tall "
       "volume defined by the ALLIANCE WALL, guardrail, and ALLIANCE colored tape. The HANGAR ZONE includes the tape.",
       "IS", "zone.hangar-zone", "is", measure="WIDTH", number=num("116", "116", "in"),
       rows=["zone.hangar-zone", "dim.hangar-zone-width", "dim.hangar-zone-depth"]),
    st("st.glossary-hangar-zone-1", "Glossary: HANGAR ZONE", GLOSSARY["HANGAR ZONE"]["quote"], "IS",
       "zone.hangar-zone", "is", rows=["zone.hangar-zone"]),
    st("st.5.2-8", "5.2", "SHADOW LINE: a black line that lies directly below the MID RUNG", "IS", "thing.shadow-line",
       "lies below", object=["thing.mid-rung"], rows=["thing.shadow-line", "dim.shadow-line"]),
    st("st.glossary-shadow-line-1", "Glossary: SHADOW LINE", GLOSSARY["SHADOW LINE"]["quote"], "IS",
       "thing.shadow-line", "lies below", rows=["thing.shadow-line"]),
    st("st.5.2-9", "5.2", "STARTING LINE: a white line spanning the width of the carpet and located 2 ft. 4 in. (~71 cm) "
       "from the back of the DRIVER STATION diamond plate panel to the near edge of the tape.", "IS",
       "thing.starting-line", "located", measure="HORIZONTAL_DISTANCE", number=num("28", "28", "in"),
       object=["thing.driver-station", "thing.ds-diamond-plate"],
       rows=["thing.starting-line", "dim.starting-line", "thing.ds-diamond-plate-back"]),
    st("st.glossary-starting-line-1", "Glossary: STARTING LINE", GLOSSARY["STARTING LINE"]["quote"], "IS",
       "thing.starting-line", "located", rows=["thing.starting-line"]),
    st("st.5.2-10", "5.2", "TARMAC: 1 of 4 (2 per ALLIANCE) 12 ft. 9 in. (~389 cm) wide by 7 ft. ¾ in. (~215 cm) deep "
       "infinitely tall volumes bounded by and including the ALLIANCE colored tape.", "IS", "thing.tarmacs", "is",
       measure="WIDTH", number=num("153", "153", "in"),
       rows=["thing.tarmacs", "zone.tarmac-1", "zone.tarmac-2", "dim.tarmac-width", "dim.tarmac-depth"]),
    st("st.glossary-tarmac-1", "Glossary: TARMAC", GLOSSARY["TARMAC"]["quote"], "IS", "thing.tarmacs", "is",
       rows=["thing.tarmacs"]),
    st("st.5.2-11", "5.2", "TERMINAL AREA: 1 of 2 7 ft. 8½ in, (~235 cm) wide by 6 ft. 9 in. (~206 cm) deep and "
       "infinitely tall volumes bounded by and including purple tape.", "IS", "zone.terminal-area", "is",
       measure="WIDTH", number=num("92 1/2", "92 1/2", "in"),
       rows=["zone.terminal-area", "dim.terminal-area-width", "dim.terminal-area-depth"]),
    st("st.glossary-terminal-area-1", "Glossary: TERMINAL AREA", GLOSSARY["TERMINAL AREA"]["quote"], "IS",
       "zone.terminal-area", "is", rows=["zone.terminal-area"]),
    st("st.5.2-12", "5.2", "TERMINAL STARTING LINE: a white line spanning the width of the TERMINAL AREA and located 2 ft. "
       "(~61 cm) from the back of the TERMINAL AREA.", "IS", "thing.terminal-starting-line", "located",
       measure="HORIZONTAL_DISTANCE", number=num("2", "2", "ft"),
       rows=["thing.terminal-starting-line", "thing.terminal-area-back", "dim.terminal-starting-line"]),
    st("st.glossary-terminal-starting-line-1", "Glossary: TERMINAL STARTING LINE",
       GLOSSARY["TERMINAL STARTING LINE"]["quote"], "IS", "thing.terminal-starting-line", "located",
       rows=["thing.terminal-starting-line"]),
    st("st.glossary-driver-station-1", "Glossary: DRIVER STATION", GLOSSARY["DRIVER STATION"]["quote"], "IS",
       "thing.driver-station", "is", rows=["thing.driver-station"]),
]

# ---- 5.3 HUB
S5_3 = section("5.3", 25, "The HUB is centered on the FIELD and shared between ALLIANCES. It consists of 2 "
               "funnel-shaped goals (an UPPER HUB and a LOWER HUB), UPPER and LOWER EXITS, and 4 fenders. The HUB is 8 "
               "ft. 11 in. (~272 cm) wide by 8 ft. 11 in. (~272 cm) deep by 8 ft. 8 in. (~264 cm) tall. ... An UPPER "
               "EXIT is 1 of the 4 extensions on which CARGO leaves the UPPER HUB, and a LOWER EXIT is one of the 4 "
               "tunnels from which CARGO leaves the LOWER HUB.")
S5_3_1 = section("5.3.1", 26, "The opening of the LOWER HUB is 3 ft. 5 in. (~104 cm) above FIELD carpet, and the "
                 "opening of the UPPER HUB is 8 ft. 8 in. (~264 cm) above the FIELD carpet. A web of #2 black plastic "
                 "chain is hung 7½ in. (~19 cm) below the rim of the LOWER HUB opening. ... The UPPER HUB opening has a "
                 "4-ft. (~122-cm) diameter, and the LOWER HUB opening has a 5-ft. ⅛ in. (~153 cm) diameter.")
S5_3_2 = section("5.3.2", 27, "Fenders are 3 ft. 10⅛ in. (~117 cm) wide by 1 ft. 10½ in. (~57 cm) tall, are positioned "
                 "between each LOWER EXIT, and are perpendicular to the carpet. Fenders extend past the footprint of the "
                 "LOWER HUB by 1 in. (~3 cm). The shortest horizontal distance between the outward face of a fender and "
                 "the opening of the LOWER HUB is 3⅞ in. (~10 cm). The shortest horizontal distance between the outward "
                 "face of a fender and center of the LOWER HUB is 2 ft. 9⅞ in. (~86 cm).")
HUB = thing("thing.hub", "HUB", (S5_1, S5_3, glossary("HUB")), FIELD_KINDS, SH, Count(1), part_of=(FIELD,), term="HUB")
UPPER_HUB = thing("thing.upper-hub", "UPPER HUB", (S5_3, glossary("UPPER HUB")), FIELD_KINDS, SH, Count(1),
                  part_of=(HUB,), term="UPPER HUB")
LOWER_HUB = thing("thing.lower-hub", "LOWER HUB", (S5_3, glossary("LOWER HUB")), FIELD_KINDS, SH, Count(1),
                  part_of=(HUB,), term="LOWER HUB")
UPPER_HUB_OPENING = thing("thing.upper-hub-opening", "opening of the UPPER HUB", (S5_3_1,), ThingKind.FEATURE, SH,
                          Count(1), part_of=(UPPER_HUB,), term=Blank.NOT_STATED)
LOWER_HUB_OPENING = thing("thing.lower-hub-opening", "opening of the LOWER HUB", (S5_3_1, FE_RIM), ThingKind.FEATURE, SH,
                          Count(1), part_of=(LOWER_HUB,), term=Blank.NOT_STATED)
LOWER_HUB_CENTER = thing("thing.lower-hub-center", "center of the LOWER HUB", (S5_3_2,), ThingKind.FEATURE, SH,
                         Count(1), part_of=(LOWER_HUB,), term=Blank.NOT_STATED)
UPPER_EXIT = thing("thing.upper-exit", "UPPER EXIT", (S5_3, glossary("UPPER EXIT")), FIELD_KINDS, SH, Count(4),
                   part_of=(HUB,), term="UPPER EXIT")
LOWER_EXIT = thing("thing.lower-exit", "LOWER EXIT", (S5_3, glossary("LOWER EXIT")), FIELD_KINDS, SH, Count(4),
                   part_of=(HUB,), term="LOWER EXIT")
FENDER = thing("thing.fender", "fender", (S5_3, S5_3_2), FIELD_KINDS, SH, Count(4), part_of=(HUB,),
               term=Blank.NOT_STATED)
FENDER_FACE = thing("thing.fender-outward-face", "outward face of a fender", (S5_3_2,), ThingKind.FEATURE, SH,
                    Count(4), part_of=(FENDER,), term=Blank.NOT_STATED)
HUB_LEG = thing("thing.hub-leg", "HUB leg", (S5_3,), FIELD_KINDS, SH, Count(4), part_of=(HUB,), term=Blank.NOT_STATED)
HUB_HEIGHT_TAPE = thing("thing.hub-height-tape", "black tape marking the maximum ROBOT height on each HUB leg", (S5_3,),
                        ThingKind.MARKING, SH, Count(4), part_of=(HUB_LEG,), term=Blank.NOT_STATED)
AGITATOR = thing("thing.agitator", "agitator", (S5_3,), ThingKind.MOVING_STRUCTURE, SH, Count(1), part_of=(HUB,),
                 term=Blank.NOT_STATED)
CHAIN_WEB = thing("thing.lower-hub-chain-web", "web of #2 black plastic chain", (S5_3_1,), FIELD_KINDS, SH, Count(1),
                  part_of=(LOWER_HUB,), term=Blank.NOT_STATED)
LOWER_HUB_RIM = thing("thing.lower-hub-rim", "rim of the LOWER HUB opening", (S5_3_1,), ThingKind.FEATURE, SH, Count(1),
                      part_of=(LOWER_HUB,), term=Blank.NOT_STATED)
HUB_DIMS = [
    dim("dim.hub-width", "HUB 8 ft. 11 in. wide", (S5_3,), HUB, Measure.WIDTH, ftin(8, 11)),
    dim("dim.hub-depth", "HUB 8 ft. 11 in. deep", (S5_3,), HUB, Measure.DEPTH, ftin(8, 11)),
    dim("dim.hub-height", "HUB 8 ft. 8 in. tall", (S5_3,), HUB, Measure.HEIGHT, ftin(8, 8)),
    dim("dim.agitator-motor-voltage", "agitator motors (nominal) 12V", (S5_3,), AGITATOR, Measure.VOLTAGE, Voltage(12)),
    dim("dim.hub-height-tape", "bottom edge of the tape 4 ft. 4 in. above the carpet", (S5_3,), HUB_HEIGHT_TAPE,
        Measure.BOTTOM_ABOVE, ftin(4, 4), Datum.FIELD_CARPET),
    dim("dim.lower-hub-opening-height", "LOWER HUB opening 3 ft. 5 in. above the carpet", (S5_3_1,), LOWER_HUB_OPENING,
        Measure.TOP_ABOVE, ftin(3, 5), Datum.FIELD_CARPET),
    dim("dim.upper-hub-opening-height", "UPPER HUB opening 8 ft. 8 in. above the carpet", (S5_3_1,), UPPER_HUB_OPENING,
        Measure.TOP_ABOVE, ftin(8, 8), Datum.FIELD_CARPET),
    dim("dim.chain-web-below-rim", "chain web 7½ in. below the rim", (S5_3_1,), CHAIN_WEB, Measure.DISTANCE,
        Length(Fraction(15, 2), "in"), LOWER_HUB_RIM),
    dim("dim.upper-hub-opening-diameter", "UPPER HUB opening 4 ft. diameter", (S5_3_1,), UPPER_HUB_OPENING,
        Measure.DIAMETER, ftin(4)),
    dim("dim.lower-hub-opening-diameter", "LOWER HUB opening 5 ft. ⅛ in. diameter", (S5_3_1,), LOWER_HUB_OPENING,
        Measure.DIAMETER, ftin(5, Fraction(1, 8))),
    dim("dim.fender-width", "fender 3 ft. 10⅛ in. wide", (S5_3_2,), FENDER, Measure.WIDTH, ftin(3, Fraction(81, 8))),
    dim("dim.fender-height", "fender 1 ft. 10½ in. tall", (S5_3_2,), FENDER, Measure.HEIGHT, ftin(1, Fraction(21, 2))),
    dim("dim.fender-past-lower-hub", "fenders extend 1 in. past the LOWER HUB footprint", (S5_3_2,), FENDER,
        Measure.EXTENSION, Length(1, "in"), LOWER_HUB),
    dim("dim.fender-to-lower-hub-opening", "fender face to LOWER HUB opening 3⅞ in.", (S5_3_2,), FENDER_FACE,
        Measure.HORIZONTAL_DISTANCE, Length(Fraction(31, 8), "in"), LOWER_HUB_OPENING),
    dim("dim.fender-to-lower-hub-center", "fender face to LOWER HUB center 2 ft. 9⅞ in.", (S5_3_2,), FENDER_FACE,
        Measure.HORIZONTAL_DISTANCE, ftin(2, Fraction(79, 8)), LOWER_HUB_CENTER),
]
HUB_RETURN_UPPER = Route(id="route.upper-hub-return", label="CARGO dropped into the UPPER HUB reenters play",
                         sources=(S5_3,), pieces=(CARGO_PIECE := Piece(
                             id="piece.cargo", label="CARGO", sources=(section("5.7", 38, "RAPID REACT is played with "
                             "oversized tennis balls called CARGO, custom modified for FIRST by Flaghouse. CARGO is 9½ in. "
                             "(~24 cm) in diameter, weighs 9½ oz. (~270 g), and has a fuzz surface. CARGO is inflated to "
                             "3½ psi. ±½ psi."), glossary("CARGO")), shape=Shape.BALL, firmness=Firmness.INFLATED,
                             belongs=EA, term="CARGO"),), from_place=UPPER_HUB, to_place=FIELD, through=(UPPER_EXIT,),
                         moved_by=AGITATOR, during=MATCH, takes=approx(Duration(7)))
CARGO = CARGO_PIECE
HUB_RETURN_LOWER = Route(id="route.lower-hub-return", label="CARGO dropped into the LOWER HUB reenters play",
                         sources=(S5_3,), pieces=(CARGO,), from_place=LOWER_HUB, to_place=FIELD, through=(LOWER_EXIT,),
                         moved_by=AGITATOR, during=MATCH, takes=approx(Duration(5)))
# READING: 5.3 "Generally, the agitator causes a single CARGO dropped into the UPPER HUB to reenter play in
# approximately 7 seconds": Routes with takes APPROXIMATE; "Generally" stays in the quote. CARGO (5.7) is written here
# because the Routes need it; its sizes follow in 5.7.
ST += [
    st("st.5.3-1", "5.3", "The HUB is centered on the FIELD and shared between ALLIANCES. It consists of 2 funnel-shaped "
       "goals (an UPPER HUB and a LOWER HUB), UPPER and LOWER EXITS, and 4 fenders.", "IS", "thing.hub", "consists of",
       rows=["thing.hub", "thing.upper-hub", "thing.lower-hub", "thing.fender"]),
    st("st.5.3-2", "5.3", "The HUB is 8 ft. 11 in. (~272 cm) wide by 8 ft. 11 in. (~272 cm) deep by 8 ft. 8 in. (~264 cm) "
       "tall.", "IS", "thing.hub", "is", measure="WIDTH", number=num("107", "107", "in"),
       rows=["dim.hub-width", "dim.hub-depth", "dim.hub-height"]),
    st("st.glossary-hub-1", "Glossary: HUB", GLOSSARY["HUB"]["quote"], "IS", "thing.hub", "is", rows=["thing.hub"]),
    st("st.glossary-upper-hub-1", "Glossary: UPPER HUB", GLOSSARY["UPPER HUB"]["quote"], "IS", "thing.upper-hub", "is",
       rows=["thing.upper-hub"]),
    st("st.glossary-lower-hub-1", "Glossary: LOWER HUB", GLOSSARY["LOWER HUB"]["quote"], "IS", "thing.lower-hub", "is",
       rows=["thing.lower-hub"]),
    st("st.5.3-3", "5.3", "An agitator extends up the center of each HUB and rotates throughout the MATCH. The motors "
       "driving the agitator assemblies are supplied with (nominal) 12V each, and their direction may vary from MATCH to "
       "MATCH.", "IS", "thing.agitator", "rotates", measure="VOLTAGE", number=num("12", "12", "V"),
       rows=["thing.agitator", "dim.agitator-motor-voltage"]),
    st("st.5.3-4", "5.3", "Generally, the agitator causes a single CARGO dropped into the UPPER HUB to reenter play in "
       "approximately 7 seconds and a CARGO dropped in the LOWER HUB to reenter play in approximately 5 seconds.", "IS",
       "route.upper-hub-return", "reenter play", measure="DURATION", number=num("7", "7", "s"),
       rows=["route.upper-hub-return", "route.lower-hub-return"]),
    st("st.5.3-5", "5.3", "An UPPER EXIT is 1 of the 4 extensions on which CARGO leaves the UPPER HUB, and a LOWER EXIT is "
       "one of the 4 tunnels from which CARGO leaves the LOWER HUB.", "IS", "thing.upper-exit", "is", measure="COUNT",
       number=num("4", "4", "items"), rows=["thing.upper-exit", "thing.lower-exit"]),
    st("st.glossary-upper-exit-1", "Glossary: UPPER EXIT", GLOSSARY["UPPER EXIT"]["quote"], "IS", "thing.upper-exit",
       "is", rows=["thing.upper-exit"]),
    st("st.glossary-lower-exit-1", "Glossary: LOWER EXIT", GLOSSARY["LOWER EXIT"]["quote"], "IS", "thing.lower-exit",
       "is", rows=["thing.lower-exit"]),
    st("st.5.3-6", "5.3", "4 legs, each centered under an UPPER EXIT, support the UPPER HUB. The maximum ROBOT height "
       "defined in G106 is marked with black tape on each leg (i.e. the bottom edge of the tape is 4 ft. 4 in. (~132 cm) "
       "above FIELD carpet). A fender is located in between each of the LOWER EXITS.", "IS", "thing.hub-height-tape",
       "is marked", measure="BOTTOM_ABOVE", number=num("52", "52", "in"),
       rows=["thing.hub-leg", "thing.hub-height-tape", "dim.hub-height-tape"]),
    st("st.5.3.1-1", "5.3.1", "The opening of the LOWER HUB is 3 ft. 5 in. (~104 cm) above FIELD carpet, and the opening "
       "of the UPPER HUB is 8 ft. 8 in. (~264 cm) above the FIELD carpet.", "IS", "thing.lower-hub-opening", "above",
       measure="TOP_ABOVE", number=num("41", "41", "in"),
       rows=["thing.lower-hub-opening", "thing.upper-hub-opening", "dim.lower-hub-opening-height",
             "dim.upper-hub-opening-height"]),
    st("st.5.3.1-2", "5.3.1", "A web of #2 black plastic chain is hung 7½ in. (~19 cm) below the rim of the LOWER HUB "
       "opening.", "IS", "thing.lower-hub-chain-web", "hung below", measure="DISTANCE", number=num("7 1/2", "7 1/2", "in"),
       rows=["thing.lower-hub-chain-web", "thing.lower-hub-rim", "dim.chain-web-below-rim"]),
    st("st.5.3.1-3", "5.3.1", "The UPPER HUB opening has a 4-ft. (~122-cm) diameter, and the LOWER HUB opening has a 5-ft. "
       "⅛ in. (~153 cm) diameter.", "IS", "thing.upper-hub-opening", "diameter", measure="DIAMETER",
       number=num("48", "48", "in"), rows=["dim.upper-hub-opening-diameter", "dim.lower-hub-opening-diameter"]),
    st("st.5.3.2-1", "5.3.2", "Fenders are 3 ft. 10⅛ in. (~117 cm) wide by 1 ft. 10½ in. (~57 cm) tall, are positioned "
       "between each LOWER EXIT, and are perpendicular to the carpet.", "IS", "thing.fender", "wide", measure="WIDTH",
       number=num("46 1/8", "46 1/8", "in"), rows=["dim.fender-width", "dim.fender-height", "thing.fender"]),
    st("st.5.3.2-2", "5.3.2", "Fenders extend past the footprint of the LOWER HUB by 1 in. (~3 cm).", "IS",
       "thing.fender", "extend", measure="EXTENSION", number=num("1", "1", "in"), rows=["dim.fender-past-lower-hub"]),
    st("st.5.3.2-3", "5.3.2", "The shortest horizontal distance between the outward face of a fender and the opening of "
       "the LOWER HUB is 3⅞ in. (~10 cm). The shortest horizontal distance between the outward face of a fender and "
       "center of the LOWER HUB is 2 ft. 9⅞ in. (~86 cm).", "IS", "thing.fender-outward-face", "distance",
       measure="HORIZONTAL_DISTANCE", number=num("3 7/8", "3 7/8", "in"),
       rows=["thing.fender-outward-face", "thing.lower-hub-center", "dim.fender-to-lower-hub-opening",
             "dim.fender-to-lower-hub-center"]),
]

# ---- 5.4 HANGARS
S5_4 = section("5.4", 28, "A HANGAR is located in front of each HANGAR WALL and DRIVER STATION 1. A HANGAR assembly "
               "consists of truss structure, bases, 4 RUNGS, RUNG mounting brackets, floor protection, and 2 LAUNCH "
               "PADS. The maximum ROBOT height limit described in G106 is marked on the center of each horizontal truss "
               "assembly in black tape (i.e. the bottom edge of the tape is 5 ft. 6 in. (~168 cm) above floor "
               "protection carpet).")
S5_4_1 = section("5.4.1", 29, "HANGAR truss is 1 ft. x 1 ft. (~30 cm x ~30 cm) square truss. The truss structure is 9 "
                 "ft. ¼ in. (~275 cm) wide, 10 ft. ¾ in. (~307 cm) deep, and 6 ft. 2 in. (~188 cm) tall when measured "
                 "from the FIELD carpet. Each of the 4 legs is attached to a baseplate (baseplates are not part of the "
                 "truss structure). Each baseplate extends 6 in. (~15 cm) out from each leg face and is ⅛ in. (~3 mm) "
                 "thick.")
S5_4_2 = section("5.4.2", 29, "Each HANGAR has 4 RUNGS highlighted in Figure 5-16: LOW, MID, HIGH, and TRAVERSAL. RUNGS "
                 "are 1¼ in. Schedule 40 steel pipes, with a 1.66 in. (~4 cm) outer diameter, and are powder coated to "
                 "reflect the ALLIANCE color. RUNGS are 7 ft. (~213 cm) wide and bound by the truss and brackets (note "
                 "that pipe that overlaps the truss structure and brackets is not considered part of the RUNG). ... The "
                 "top of the LOW RUNG is 4 ft. ¾ in. (~124 cm) above FIELD carpet. The top of the MID RUNG is 5 ft. ¼ "
                 "in. (~153 cm) above floor protection carpet, and its center is 3 ft. 6 in. (~107 cm) from the center "
                 "of the LOW RUNG. The top of the HIGH RUNG is 6 ft. 3⅝ in. (~192 cm) above floor protection carpet, "
                 "and the top of the TRAVERSAL RUNG is 7 ft. 7 in. (~231 cm) above floor protection carpet. MID, HIGH, "
                 "and TRAVERSAL RUNGS are spaced such that their centers are 2 ft. (~61 cm) apart. The horizontal "
                 "distance between the center of the TRAVERSAL RUNG and the ALLIANCE WALL is 3 ft. 3 in. (~99 cm).")
S5_4_3 = section("5.4.3", 30, "A layer of ⅛ in. (~3 mm) thick hardboard is installed on top of the FIELD carpet in the "
                 "space bounded by the truss bases to protect venue flooring. The hardboard is covered with a layer of "
                 "carpet and adds approximately ⅜ in. (~1 cm) of height to the area.")
S5_4_4 = section("5.4.4", 31, "LAUNCH PADS are mounted to the 2 truss legs closest to the HUB such that they are flush "
                 "to the top of the truss base. Each LAUNCH PAD is a piece of ¼ in. (~6 mm) thick, 1 ft. 5¼ in. (~44 "
                 "cm) tall, and 10 in. (~25 cm) wide HDPE of the corresponding ALLIANCE color.")
HANGAR = thing("thing.hangar", "HANGAR", (S5_1, S5_4, glossary("HANGAR")), FIELD_KINDS, EA, Count(1), part_of=(FIELD,),
               term="HANGAR")
HANGAR_WALL = thing("thing.hangar-wall", "HANGAR WALL", (S5_4, glossary("HANGAR WALL")), FIELD_KINDS, EA, Count(1),
                    part_of=(ALLIANCE_WALL,), term="HANGAR WALL")
TRUSS = thing("thing.truss", "truss structure", (S5_4, S5_4_1), FIELD_KINDS, EA, Count(1), part_of=(HANGAR,),
              term=Blank.NOT_STATED)
TRUSS_LEG = thing("thing.truss-leg", "HANGAR truss leg", (S5_4_1,), FIELD_KINDS, EA, Count(4), part_of=(TRUSS,),
                  term=Blank.NOT_STATED)
BASEPLATE = thing("thing.hangar-baseplate", "HANGAR base (baseplate)", (S5_4, S5_4_1), FIELD_KINDS, EA, Count(4),
                  part_of=(HANGAR,), term=Blank.NOT_STATED)
BRACKETS = thing("thing.rung-brackets", "RUNG mounting brackets", (S5_4,), FIELD_KINDS, EA, NS, part_of=(HANGAR,),
                 term=Blank.NOT_STATED)
FLOOR_PROTECTION = thing("thing.floor-protection", "floor protection", (S5_4, S5_4_3), FIELD_KINDS, EA, Count(1),
                         part_of=(HANGAR,), term=Blank.NOT_STATED)
HANGAR_HEIGHT_TAPE = thing("thing.hangar-height-tape", "black tape marking the maximum ROBOT height on the truss",
                           (S5_4,), ThingKind.MARKING, EA, Count(2), part_of=(TRUSS,), term=Blank.NOT_STATED)
GL_RUNGS = {k: glossary(f"{k.upper()} RUNG") for k in ("low", "mid", "high", "traversal")}
RUNGS = [thing(f"thing.{k}-rung", f"{k.upper()} RUNG", (S5_4_2, GL_RUNGS[k]), FIELD_KINDS, EA, Count(1),
               part_of=(HANGAR,), term=f"{k.upper()} RUNG") for k in ("low", "mid", "high", "traversal")]
LOW_RUNG, MID_RUNG, HIGH_RUNG, TRAV_RUNG = RUNGS
RUNG = thing("thing.rungs", "RUNG", (S5_4_2, glossary("RUNG")), ThingKind.GROUPING, EA, Count(4), members=RUNGS,
             term="RUNG")
RUNG_CENTER = [thing(f"thing.{k}-rung-center", f"center of the {k.upper()} RUNG", (S5_4_2,), ThingKind.FEATURE, EA,
                     Count(1), part_of=(r,), term=Blank.NOT_STATED)
               for k, r in zip(("low", "mid", "high", "traversal"), RUNGS)]
LAUNCH_PAD = thing("thing.launch-pad", "LAUNCH PAD", (S5_4, S5_4_4, glossary("LAUNCH PAD"), FE_5), FIELD_KINDS, EA, Count(2),
                   part_of=(HANGAR,), term="LAUNCH PAD")
TRUSS_BASE_TOP = thing("thing.truss-base-top", "top of the truss base", (S5_4_4,), ThingKind.FEATURE, EA, Count(4),
                       part_of=(BASEPLATE,), term=Blank.NOT_STATED)
# READING (amended, WP4): 5.4.3 "A layer of ⅛ in. (~3 mm) thick hardboard is installed ... The hardboard is covered
# with a layer of carpet and adds approximately ⅜ in.": the ⅛ in. is the hardboard layer's thickness, a part of the
# floor protection (which also holds the carpet layer); the manual names it only in ordinary words.
FP_HARDBOARD = thing("thing.floor-protection-hardboard", "floor protection hardboard layer", (S5_4_3,), FIELD_KINDS, EA,
                     Count(1), part_of=(FLOOR_PROTECTION,), term=Blank.NOT_STATED)
# READING (amended, WP4): 5.4.1 "HANGAR truss is 1 ft. x 1 ft. (~30 cm x ~30 cm) square truss": the size of the truss's
# square cross-section, not of the whole truss structure (9 ft. ¼ in. wide). A box size given without naming its
# sides: one FEATURE per printed side of the truss, each a LENGTH (`explain Measure.LENGTH`), beside the section.
TRUSS_SECTION = thing("thing.truss-section", "square cross-section of the HANGAR truss", (S5_4_1,), ThingKind.FEATURE,
                      EA, NS, part_of=(TRUSS,), term=Blank.NOT_STATED)
TRUSS_SECTION_SIDES = [thing(f"thing.truss-section-side-{k}", f"truss cross-section side {k}", (S5_4_1,),
                             ThingKind.FEATURE, EA, NS, part_of=(TRUSS,), term=Blank.NOT_STATED)
                       for k in ("a", "b")]
HANGAR_DIMS = [
    dim("dim.hangar-height-tape", "bottom edge of the tape 5 ft. 6 in. above floor protection carpet", (S5_4,),
        HANGAR_HEIGHT_TAPE, Measure.BOTTOM_ABOVE, ftin(5, 6), own(FLOOR_PROTECTION)),
    # READING (amended, WP4): 5.4.1 "1 ft. x 1 ft. (~30 cm x ~30 cm) square truss": each printed side of the section,
    # a LENGTH (was a WIDTH of the whole truss, which also holds 9 ft. ¼ in.).
    dim("dim.truss-section", "1 ft. x 1 ft. square truss: first side", (S5_4_1,), TRUSS_SECTION_SIDES[0],
        Measure.LENGTH, ftin(1)),
    dim("dim.truss-section-side-b", "1 ft. x 1 ft. square truss: second side", (S5_4_1,), TRUSS_SECTION_SIDES[1],
        Measure.LENGTH, ftin(1)),
    dim("dim.truss-width", "truss structure 9 ft. ¼ in. wide", (S5_4_1,), TRUSS, Measure.WIDTH, ftin(9, Fraction(1, 4))),
    dim("dim.truss-depth", "truss structure 10 ft. ¾ in. deep", (S5_4_1,), TRUSS, Measure.DEPTH, ftin(10, Fraction(3, 4))),
    dim("dim.truss-height", "truss structure 6 ft. 2 in. tall from the FIELD carpet", (S5_4_1,), TRUSS,
        Measure.TOP_ABOVE, ftin(6, 2), Datum.FIELD_CARPET),
    dim("dim.baseplate-extension", "baseplate extends 6 in. from each leg face", (S5_4_1,), BASEPLATE, Measure.EXTENSION,
        Length(6, "in"), own(TRUSS_LEG)),
    dim("dim.baseplate-thickness", "baseplate ⅛ in. thick", (S5_4_1,), BASEPLATE, Measure.THICKNESS,
        Length(Fraction(1, 8), "in")),
    dim("dim.rung-outer-diameter", "RUNG 1.66 in. outer diameter", (S5_4_2,), RUNG, Measure.DIAMETER,
        Length(Fraction(166, 100), "in")),
    # READING (amended, WP4): 5.4.2 "RUNGS are 1¼ in. Schedule 40 steel pipes, with a 1.66 in. (~4 cm) outer diameter":
    # "1¼ in. Schedule 40" names the kind of pipe; the RUNG's only printed diameter is 1.66 in. The DIAMETER 1¼ in. row
    # (dim.rung-pipe-size) is removed; the words stay in the 5.4.2 quote.
    dim("dim.rung-width", "RUNGS 7 ft. wide", (S5_4_2,), RUNG, Measure.WIDTH, ftin(7)),
    dim("dim.low-rung-top", "top of the LOW RUNG 4 ft. ¾ in. above FIELD carpet", (S5_4_2, GL_RUNGS["low"]), LOW_RUNG,
        Measure.TOP_ABOVE, ftin(4, Fraction(3, 4)), Datum.FIELD_CARPET),
    dim("dim.mid-rung-top", "top of the MID RUNG 5 ft. ¼ in. above floor protection carpet", (S5_4_2, GL_RUNGS["mid"]),
        MID_RUNG, Measure.TOP_ABOVE, ftin(5, Fraction(1, 4)), own(FLOOR_PROTECTION)),
    # READING (amended, WP4): 5.4.2 "Figure 5-17 illustrates spacing between RUNGS"; the figure draws the 2 ft., 2 ft.
    # and 3 ft. 6 in. as horizontal dimensions between RUNG centers (the RUNG tops differ in height): the three
    # center-to-center rows are HORIZONTAL_DISTANCE, not the straight-line DISTANCE.
    dim("dim.mid-to-low-rung", "MID RUNG center 3 ft. 6 in. from the LOW RUNG center", (S5_4_2, GL_RUNGS["mid"]),
        RUNG_CENTER[1], Measure.HORIZONTAL_DISTANCE, ftin(3, 6), own(RUNG_CENTER[0])),
    dim("dim.high-rung-top", "top of the HIGH RUNG 6 ft. 3⅝ in. above floor protection carpet",
        (S5_4_2, GL_RUNGS["high"]), HIGH_RUNG, Measure.TOP_ABOVE, ftin(6, Fraction(29, 8)), own(FLOOR_PROTECTION)),
    dim("dim.traversal-rung-top", "top of the TRAVERSAL RUNG 7 ft. 7 in. above floor protection carpet",
        (S5_4_2, GL_RUNGS["traversal"]), TRAV_RUNG, Measure.TOP_ABOVE, ftin(7, 7), own(FLOOR_PROTECTION)),
    # READING (amended, WP4): 5.4.2 "MID, HIGH, and TRAVERSAL RUNGS are spaced such that their centers are 2 ft. (~61
    # cm) apart", drawn in Figure 5-17 as horizontal center-to-center dimensions: HORIZONTAL_DISTANCE.
    dim("dim.high-to-mid-rung", "MID and HIGH RUNG centers 2 ft. apart", (S5_4_2,), RUNG_CENTER[2],
        Measure.HORIZONTAL_DISTANCE, ftin(2), own(RUNG_CENTER[1])),
    dim("dim.traversal-to-high-rung", "HIGH and TRAVERSAL RUNG centers 2 ft. apart", (S5_4_2,), RUNG_CENTER[3],
        Measure.HORIZONTAL_DISTANCE, ftin(2), own(RUNG_CENTER[2])),
    dim("dim.traversal-rung-to-wall", "TRAVERSAL RUNG center 3 ft. 3 in. from the ALLIANCE WALL", (S5_4_2,),
        RUNG_CENTER[3], Measure.HORIZONTAL_DISTANCE, ftin(3, 3), own(ALLIANCE_WALL)),
    dim("dim.shadow-line", "SHADOW LINE directly below the MID RUNG", (S5_2,), SHADOW_LINE, Measure.HORIZONTAL_DISTANCE,
        Length(0), own(MID_RUNG)),
    # READING (amended, WP4): 5.4.3 "A layer of ⅛ in. (~3 mm) thick hardboard": the hardboard layer's THICKNESS.
    dim("dim.floor-protection-hardboard", "⅛ in. thick hardboard", (S5_4_3,), FP_HARDBOARD, Measure.THICKNESS,
        Length(Fraction(1, 8), "in")),
    dim("dim.floor-protection-height", "adds approximately ⅜ in. of height", (S5_4_3,), FLOOR_PROTECTION,
        Measure.TOP_ABOVE, approx(Length(Fraction(3, 8), "in")), Datum.FIELD_CARPET),
    dim("dim.launch-pad-flush", "flush to the top of the truss base", (S5_4_4,), LAUNCH_PAD, Measure.BOTTOM_ABOVE,
        Length(0), own(TRUSS_BASE_TOP)),
    dim("dim.launch-pad-thickness", "LAUNCH PAD ¼ in. thick", (S5_4_4,), LAUNCH_PAD, Measure.THICKNESS,
        Length(Fraction(1, 4), "in")),
    dim("dim.launch-pad-height", "LAUNCH PAD 1 ft. 5¼ in. tall", (S5_4_4,), LAUNCH_PAD, Measure.HEIGHT,
        ftin(1, Fraction(21, 4))),
    dim("dim.launch-pad-width", "LAUNCH PAD 10 in. wide", (S5_4_4,), LAUNCH_PAD, Measure.WIDTH, Length(10, "in")),
]
# READING: 5.4.2 the LOW RUNG top is measured from FIELD carpet, the others from floor protection carpet (as printed,
# also on Figure 5-17's image). 5.4.4 "flush to the top of the truss base": the pad's bottom at that face (0).
# READING: 5.4.1 "baseplates are not part of the truss structure": BASEPLATE is part_of the HANGAR, not the TRUSS, so a
# ROBOT touching a baseplate is not touching "truss structure" (6.4.1 list).
ST += [
    st("st.5.4-1", "5.4", "A HANGAR is located in front of each HANGAR WALL and DRIVER STATION 1. A HANGAR assembly "
       "consists of truss structure, bases, 4 RUNGS, RUNG mounting brackets, floor protection, and 2 LAUNCH PADS.",
       "IS", "thing.hangar", "consists of",
       rows=["thing.hangar", "thing.truss", "thing.hangar-baseplate", "thing.rung-brackets", "thing.floor-protection",
             "thing.launch-pad", "thing.hangar-wall"]),
    st("st.glossary-hangar-1", "Glossary: HANGAR", GLOSSARY["HANGAR"]["quote"], "IS", "thing.hangar", "consists of",
       rows=["thing.hangar"]),
    st("st.5.4-2", "5.4", "The maximum ROBOT height limit described in G106 is marked on the center of each horizontal "
       "truss assembly in black tape (i.e. the bottom edge of the tape is 5 ft. 6 in. (~168 cm) above floor protection "
       "carpet).", "IS", "thing.hangar-height-tape", "marked", measure="BOTTOM_ABOVE", number=num("66", "66", "in"),
       rows=["thing.hangar-height-tape", "dim.hangar-height-tape"]),
    st("st.5.4.1-1", "5.4.1", "HANGAR truss is 1 ft. x 1 ft. (~30 cm x ~30 cm) square truss. The truss structure is 9 ft. "
       "¼ in. (~275 cm) wide, 10 ft. ¾ in. (~307 cm) deep, and 6 ft. 2 in. (~188 cm) tall when measured from the FIELD "
       "carpet.", "IS", "thing.truss", "is", measure="WIDTH", number=num("108 1/4", "108 1/4", "in"),
       rows=["dim.truss-section", "dim.truss-width", "dim.truss-depth", "dim.truss-height"]),
    st("st.5.4.1-2", "5.4.1", "Each of the 4 legs is attached to a baseplate (baseplates are not part of the truss "
       "structure). Each baseplate extends 6 in. (~15 cm) out from each leg face and is ⅛ in. (~3 mm) thick.", "IS",
       "thing.hangar-baseplate", "extends", measure="EXTENSION", number=num("6", "6", "in"),
       rows=["thing.truss-leg", "thing.hangar-baseplate", "dim.baseplate-extension", "dim.baseplate-thickness"]),
    st("st.5.4.2-1", "5.4.2", "Each HANGAR has 4 RUNGS highlighted in Figure 5-16: LOW, MID, HIGH, and TRAVERSAL.", "IS",
       "thing.rungs", "has", measure="COUNT", number=num("4", "4", "items"),
       rows=["thing.rungs", "thing.low-rung", "thing.mid-rung", "thing.high-rung", "thing.traversal-rung"]),
    st("st.5.4.2-2", "5.4.2", "RUNGS are 1¼ in. Schedule 40 steel pipes, with a 1.66 in. (~4 cm) outer diameter, and are "
       "powder coated to reflect the ALLIANCE color.", "IS", "thing.rungs", "are", measure="DIAMETER",
       number=num("1.66", "1.66", "in"), rows=["dim.rung-outer-diameter", "dim.rung-pipe-size"]),
    st("st.glossary-rung-1", "Glossary: RUNG", GLOSSARY["RUNG"]["quote"], "IS", "thing.rungs", "is",
       rows=["thing.rungs"]),
    st("st.5.4.2-3", "5.4.2", "RUNGS are 7 ft. (~213 cm) wide and bound by the truss and brackets (note that pipe that "
       "overlaps the truss structure and brackets is not considered part of the RUNG).", "IS", "thing.rungs", "wide",
       measure="WIDTH", number=num("7", "7", "ft"), rows=["dim.rung-width"]),
    st("st.5.4.2-4", "5.4.2", "Figure 5-17 illustrates spacing between RUNGS.", "IS", "", "background",
       scope="OUT_NOT_A_RULE"),
    st("st.5.4.2-5", "5.4.2", "The top of the LOW RUNG is 4 ft. ¾ in. (~124 cm) above FIELD carpet.", "IS",
       "thing.low-rung", "top above", measure="TOP_ABOVE", number=num("48 3/4", "48 3/4", "in"),
       rows=["dim.low-rung-top"]),
    st("st.5.4.2-6", "5.4.2", "The top of the MID RUNG is 5 ft. ¼ in. (~153 cm) above floor protection carpet, and its "
       "center is 3 ft. 6 in. (~107 cm) from the center of the LOW RUNG.", "IS", "thing.mid-rung", "top above",
       measure="TOP_ABOVE", number=num("60 1/4", "60 1/4", "in"),
       rows=["dim.mid-rung-top", "dim.mid-to-low-rung", "thing.low-rung-center", "thing.mid-rung-center"]),
    st("st.5.4.2-7", "5.4.2", "The top of the HIGH RUNG is 6 ft. 3⅝ in. (~192 cm) above floor protection carpet, and the "
       "top of the TRAVERSAL RUNG is 7 ft. 7 in. (~231 cm) above floor protection carpet.", "IS", "thing.high-rung",
       "top above", measure="TOP_ABOVE", number=num("75 5/8", "75 5/8", "in"),
       rows=["dim.high-rung-top", "dim.traversal-rung-top"]),
    st("st.5.4.2-8", "5.4.2", "MID, HIGH, and TRAVERSAL RUNGS are spaced such that their centers are 2 ft. (~61 cm) apart.",
       "IS", "thing.high-rung", "spaced", measure="DISTANCE", number=num("2", "2", "ft"),
       rows=["dim.high-to-mid-rung", "dim.traversal-to-high-rung", "thing.high-rung-center",
             "thing.traversal-rung-center"]),
    st("st.5.4.2-9", "5.4.2", "The horizontal distance between the center of the TRAVERSAL RUNG and the ALLIANCE WALL is "
       "3 ft. 3 in. (~99 cm).", "IS", "thing.traversal-rung", "distance", measure="HORIZONTAL_DISTANCE",
       number=num("39", "39", "in"), rows=["dim.traversal-rung-to-wall"]),
    st("st.glossary-low-rung-1", "Glossary: LOW RUNG", GLOSSARY["LOW RUNG"]["quote"], "IS", "thing.low-rung", "is",
       rows=["thing.low-rung", "dim.low-rung-top"]),
    st("st.glossary-mid-rung-1", "Glossary: MID RUNG", GLOSSARY["MID RUNG"]["quote"], "IS", "thing.mid-rung", "is",
       rows=["thing.mid-rung", "dim.mid-rung-top", "dim.mid-to-low-rung"]),
    st("st.glossary-high-rung-1", "Glossary: HIGH RUNG", GLOSSARY["HIGH RUNG"]["quote"], "IS", "thing.high-rung", "is",
       rows=["thing.high-rung", "dim.high-rung-top"]),
    st("st.glossary-traversal-rung-1", "Glossary: TRAVERSAL RUNG", GLOSSARY["TRAVERSAL RUNG"]["quote"], "IS",
       "thing.traversal-rung", "is", rows=["thing.traversal-rung", "dim.traversal-rung-top"]),
    st("st.5.4.3-1", "5.4.3", "A layer of ⅛ in. (~3 mm) thick hardboard is installed on top of the FIELD carpet in the "
       "space bounded by the truss bases to protect venue flooring. The hardboard is covered with a layer of carpet and "
       "adds approximately ⅜ in. (~1 cm) of height to the area.", "IS", "thing.floor-protection", "adds",
       measure="TOP_ABOVE", number=num("3/8", "3/8", "in"),
       rows=["dim.floor-protection-hardboard", "dim.floor-protection-height"]),
    st("st.5.4.4-1", "5.4.4", "LAUNCH PADS are mounted to the 2 truss legs closest to the HUB such that they are flush to "
       "the top of the truss base.", "IS", "thing.launch-pad", "mounted", measure="BOTTOM_ABOVE", number=num("0", "0", "in"),
       rows=["thing.truss-base-top", "dim.launch-pad-flush"]),
    st("st.5.4.4-2", "5.4.4", "Each LAUNCH PAD is a piece of ¼ in. (~6 mm) thick, 1 ft. 5¼ in. (~44 cm) tall, and 10 in. "
       "(~25 cm) wide HDPE of the corresponding ALLIANCE color.", "IS", "thing.launch-pad", "is", measure="HEIGHT",
       number=num("17 1/4", "17 1/4", "in"),
       rows=["dim.launch-pad-thickness", "dim.launch-pad-height", "dim.launch-pad-width"]),
    st("st.glossary-launch-pad-1", "Glossary: LAUNCH PAD", GLOSSARY["LAUNCH PAD"]["quote"], "IS", "thing.launch-pad",
       "is", rows=["thing.launch-pad"]),
    st("st.glossary-hangar-wall-1", "Glossary: HANGAR WALL", GLOSSARY["HANGAR WALL"]["quote"], "IS",
       "thing.hangar-wall", "is", rows=["thing.hangar-wall"]),
]

# ---- 6.6 DRIVE TEAM roles (written here: the field's Routes and the human rules name them)
S6_6 = section("6.6", 46, "A DRIVE TEAM is a set of up to 5 people from the same FIRST Robotics Competition team "
               "responsible for team performance for a specific MATCH. There are 4 specific roles on a DRIVE TEAM which "
               "ALLIANCES can use to assist ROBOTS with RAPID REACT. Only 1 of the 5 DRIVE TEAM members is permitted to "
               "be a non-STUDENT.")
T6_4 = table_source("Table 6-4", "Table 6-4")
COACH = thing("thing.coach", "COACH", (S6_6, T6_4, glossary("COACH")), ThingKind.PERSON, ET, Count(1))
DRIVER = thing("thing.driver", "DRIVER", (S6_6, T6_4, glossary("DRIVER")), ThingKind.PERSON, ET, NS)
HUMAN_PLAYER = thing("thing.human-player", "HUMAN PLAYER", (S6_6, T6_4, glossary("HUMAN PLAYER")), ThingKind.PERSON, ET,
                     NS, term="HUMAN PLAYER")
TECHNICIAN = thing("thing.technician", "TECHNICIAN", (S6_6, T6_4, glossary("TECHNICIAN")), ThingKind.PERSON, ET,
                   Count(1))
DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", (S6_6, glossary("DRIVE TEAM")), ThingKind.GROUPING, ET, NS,
                   members=(COACH, DRIVER, HUMAN_PLAYER, TECHNICIAN), term="DRIVE TEAM")
DRIVERS_AND_HPS = thing("thing.drivers-and-human-players", "DRIVER and HUMAN PLAYER", (T6_4,), ThingKind.GROUPING, ET,
                        NS, members=(DRIVER, HUMAN_PLAYER))
# READING: Table 6-4's "3" is one cell merged over the DRIVER and HUMAN PLAYER rows: at most 3 of the two roles
# together per DRIVE TEAM (with 1 COACH and 1 TECHNICIAN that makes the "up to 5"): one Limit on their GROUPING.
TEAM_SIZE = Limit(id="limit.6.6-drive-team-size", label="up to 5 people", sources=(S6_6,), subject=DRIVE_TEAM,
                  measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_TEAM,), least=Unbounded.UNBOUNDED,
                  most=Count(5), edges=Edges.ALLOWED, or_meets=(), reference=NA, excludes=(),
                  when=(Stage.MATCH_START, Stage.WHOLE_MATCH), conditions=(), judged_by=Judge.OFFICIALS, allowance=(),
                  consequences=())
DRIVER_HP_MAX = Limit(id="limit.table-6-4-drivers-and-human-players", label="DRIVERS and HUMAN PLAYERS: 3",
                      sources=(T6_4,), subject=DRIVERS_AND_HPS, measure=Measure.COUNT, basis=Basis.MEASURED,
                      per=(Per.EACH_TEAM,), least=Unbounded.UNBOUNDED, most=Count(3), edges=Edges.ALLOWED, or_meets=(),
                      reference=NA, excludes=(), when=(Stage.MATCH_START, Stage.WHOLE_MATCH), conditions=(),
                      judged_by=Judge.OFFICIALS, allowance=(), consequences=())
T64 = {r["values"][0]: r for r in table_rows("Table 6-4")[1:]}
ST += [
    st("st.6.6-1", "6.6", "A DRIVE TEAM is a set of up to 5 people from the same FIRST Robotics Competition team "
       "responsible for team performance for a specific MATCH.", "MUST", "thing.drive-team", "be", measure="COUNT",
       number=num(None, "5", "items"), when=["MATCH_START", "WHOLE_MATCH"],
       rows=["thing.drive-team", "limit.6.6-drive-team-size"]),
    st("st.glossary-drive-team-1", "Glossary: DRIVE TEAM", GLOSSARY["DRIVE TEAM"]["quote"], "IS", "thing.drive-team",
       "is", rows=["thing.drive-team"]),
    st("st.6.6-2", "6.6", "There are 4 specific roles on a DRIVE TEAM which ALLIANCES can use to assist ROBOTS with RAPID "
       "REACT.", "IS", "thing.drive-team", "roles",
       rows=["thing.drive-team", "thing.coach", "thing.driver", "thing.human-player", "thing.technician"]),
    st("st.6.6-5", "6.6", "The definition isn’t stricter for 2 main reasons. ... location of the ROBOT radio, its power "
       "connection, and understanding of its indicator lights ... location of the roboRIO and understanding of its "
       "indicator lights ... username and password for the OPERATOR CONSOLE ... restarting the Driver Station and "
       "Dashboard software on the OPERATOR CONSOLE ... changing the bandwidth utilization (e.g. camera resolution, frame "
       "rate, etc.) ... changing a battery ... charging pneumatics ... While the TECHNICIAN may be the primary technical "
       "member of the DRIVE TEAM, all members of the DRIVE TEAM are encouraged to have knowledge of the basic "
       "functionality of the ROBOT ... the Head REFEREE must be notified, ... all HUMAN PLAYER rules now apply to this "
       "DRIVE TEAM member, and ... this DRIVE TEAM member is no longer considered a TECHNICIAN for that MATCH.", "IS", "",
       "who may fill a role", scope="OUT_EVENT"),
    st("st.6.6-3", "6.6", "Only 1 of the 5 DRIVE TEAM members is permitted to be a non-STUDENT.", "IS", "", "eligibility",
       scope="OUT_EVENT"),
    st("st.table-6-4-1", "Table 6-4", T64["COACH"]["quote"], "IS", "thing.coach", "max per DRIVE TEAM", measure="COUNT",
       number=num(None, "1", "items"), rows=["thing.coach"]),
    st("st.table-6-4-2", "Table 6-4", T64["DRIVER"]["quote"], "MUST", "thing.drivers-and-human-players",
       "max per DRIVE TEAM", measure="COUNT", number=num(None, "3", "items"), when=["MATCH_START", "WHOLE_MATCH"],
       rows=["thing.driver", "thing.drivers-and-human-players", "limit.table-6-4-drivers-and-human-players"]),
    st("st.table-6-4-3", "Table 6-4", T64["HUMAN PLAYER"]["quote"], "IS", "thing.human-player", "is",
       rows=["thing.human-player"]),
    st("st.table-6-4-4", "Table 6-4", T64["TECHNICIAN"]["quote"], "IS", "thing.technician", "max per DRIVE TEAM",
       measure="COUNT", number=num(None, "1", "items"), rows=["thing.technician"]),
    st("st.glossary-coach-1", "Glossary: COACH", GLOSSARY["COACH"]["quote"], "IS", "thing.coach", "is",
       rows=["thing.coach"]),
    st("st.glossary-driver-1", "Glossary: DRIVER", GLOSSARY["DRIVER"]["quote"], "IS", "thing.driver", "is",
       rows=["thing.driver"]),
    st("st.glossary-human-player-1", "Glossary: HUMAN PLAYER", GLOSSARY["HUMAN PLAYER"]["quote"], "IS",
       "thing.human-player", "is", rows=["thing.human-player"]),
    st("st.glossary-technician-1", "Glossary: TECHNICIAN", GLOSSARY["TECHNICIAN"]["quote"], "IS", "thing.technician",
       "is", rows=["thing.technician"]),
    st("st.6.6-4", "6.6", "The intent of the definition of DRIVE TEAM and DRIVE TEAM related rules is that, barring "
       "extenuating circumstances, the DRIVE TEAM consists of people who arrived at the event affiliated with that team "
       "... A STUDENT is a person who has not completed high-school, secondary school, or the comparable level as of "
       "September 1 prior to Kickoff. ... The TECHNICIAN provides teams with a technical resource for pre-MATCH setup ... "
       "If an ALLIANCE does not have at least 2 HUMAN PLAYERS, 1 of the ALLIANCE’S teams must substitute a STUDENT "
       "TECHNICIAN as a HUMAN PLAYER to be compliant with H310 for that MATCH only.", "IS", "",
       "who may fill a role", scope="OUT_EVENT"),
]

# ---- 5.5 TERMINALS
S5_5 = section("5.5", 32, "One TERMINAL is in each of the 2 FIELD corners opposite the HANGARS. Each TERMINAL is shared "
               "between ALLIANCES. A TERMINAL consists of 1 ramp, 1 GUARD, 1 PURPLE PLANE, 1 CHUTE, and other structure "
               "elements shown in Figure 5-20. Each TERMINAL has 5 CARGO delivery openings through which ROBOTS may "
               "transfer CARGO to HUMAN PLAYERS. The space between the PURPLE PLANE and the retention chain can hold "
               "approximately 10 CARGO. ... Each TERMINAL is 4 ft. (~122 cm) deep, 8 ft. 1⅛ in. (~247 cm) wide "
               "(excluding the ends of the ramp) and is a maximum of 5 ft. 1¾ in. (~157 cm) tall. A 2¾ in. (~7 cm) tall "
               "ramp leads to the 1 ft. 5¼ in. (~44 cm) wide, 1 ft. (~30 cm) tall openings.")
F5_21 = section("Figure 5-21", 32, "1 ft. 5 ¾ in. (~44 cm)", SourceKind.FIGURE)
TERMINAL_RAMP = thing("thing.terminal-ramp", "TERMINAL ramp", (S5_5,), FIELD_KINDS, EA, Count(1), part_of=(TERMINAL,),
                      term=Blank.NOT_STATED)
EXTERIOR_RAMP = thing("thing.terminal-exterior-ramp", "exterior ramp", (S5_5,), FIELD_KINDS, EA, Count(1),
                      part_of=(TERMINAL_RAMP,), term=Blank.NOT_STATED)
GUARD = thing("thing.guard", "GUARD", (S5_5, glossary("GUARD")), FIELD_KINDS, EA, Count(1), part_of=(TERMINAL,),
              term="GUARD")
GUARD_OPENING = thing("thing.guard-opening", "GUARD opening", (S5_5,), ThingKind.FEATURE, EA, Count(1), part_of=(GUARD,),
                      term=Blank.NOT_STATED)
CHUTE = thing("thing.chute", "CHUTE", (S5_5, glossary("CHUTE")), FIELD_KINDS, EA, Count(1), part_of=(TERMINAL,),
              term="CHUTE")
CHUTE_ANGLE = thing("thing.chute-angle", "CHUTE aluminum angle", (S5_5,), FIELD_KINDS, EA, NS, part_of=(CHUTE,),
                    term=Blank.NOT_STATED)
CHUTE_FIELD_EDGE = thing("thing.chute-field-side", "top of the CHUTE plastic, FIELD side", (S5_5,), ThingKind.FEATURE,
                         EA, Count(1), part_of=(CHUTE,), term=Blank.NOT_STATED)
CHUTE_HP_EDGE = thing("thing.chute-human-player-side", "top of the CHUTE plastic, HUMAN PLAYER side", (S5_5,),
                      ThingKind.FEATURE, EA, Count(1), part_of=(CHUTE,), term=Blank.NOT_STATED)
CHUTE_CUSHION = thing("thing.chute-foam-cushion", "black foam cushion on the high edge of the CHUTE", (S5_5,),
                      FIELD_KINDS, EA, Count(1), part_of=(CHUTE,), term=Blank.NOT_STATED)
RETENTION_CHAIN = thing("thing.retention-chain", "retention chain", (S5_5,), FIELD_KINDS, EA, Count(1),
                        part_of=(TERMINAL,), term=Blank.NOT_STATED)
TERMINAL_OPENING = thing("thing.cargo-delivery-opening", "CARGO delivery opening", (S5_5,), ThingKind.FEATURE, EA,
                         Count(5), part_of=(TERMINAL,), term=Blank.NOT_STATED)
TERMINAL_HP_SIDE = thing("thing.terminal-human-player-side", "HUMAN PLAYER side of the TERMINAL", (S5_5,),
                         ThingKind.FEATURE, EA, Count(1), part_of=(TERMINAL,), term=Blank.NOT_STATED)
PURPLE_PLANE = zone("zone.purple-plane", "PURPLE PLANE", (S5_5, glossary("PURPLE PLANE")), EA, Count(1), NS, NS,
                    part_of=(TERMINAL,), form=ZoneForm.PLANE, term="PURPLE PLANE")
TERMINAL_HOLD = zone("zone.terminal-cargo-space", "space between the PURPLE PLANE and the retention chain", (S5_5,), EA,
                     Count(1), NS, NS, part_of=(TERMINAL,), term=Blank.NOT_STATED)
TERMINAL_DIMS = [
    dim("dim.terminal-holds", "approximately 10 CARGO", (S5_5,), TERMINAL_HOLD, Measure.HOLDS, approx(Count(10))),
    dim("dim.terminal-depth", "TERMINAL 4 ft. deep", (S5_5,), TERMINAL, Measure.DEPTH, ftin(4)),
    dim("dim.terminal-width", "TERMINAL 8 ft. 1⅛ in. wide", (S5_5,), TERMINAL, Measure.WIDTH, ftin(8, Fraction(9, 8))),
    dim("dim.terminal-height", "TERMINAL a maximum of 5 ft. 1¾ in. tall", (S5_5,), TERMINAL, Measure.HEIGHT,
        Band(nominal=ftin(5, Fraction(7, 4)), least=NS, most=ftin(5, Fraction(7, 4)), exactness=Exactness.NOMINAL)),
    dim("dim.terminal-ramp-height", "ramp 2¾ in. tall", (S5_5,), TERMINAL_RAMP, Measure.HEIGHT,
        Length(Fraction(11, 4), "in")),
    dim("dim.terminal-opening-width", "openings 1 ft. 5¼ in. wide", (S5_5,), TERMINAL_OPENING, Measure.WIDTH,
        ftin(1, Fraction(21, 4))),
    dim("dim.terminal-opening-height", "openings 1 ft. tall", (S5_5,), TERMINAL_OPENING, Measure.HEIGHT, ftin(1)),
    dim("dim.chute-angle-height", "aluminum angles 1⅛ in. tall", (S5_5,), CHUTE_ANGLE, Measure.HEIGHT,
        Length(Fraction(9, 8), "in")),
    dim("dim.chute-angle-spacing", "angles spaced 6½ in.", (S5_5,), CHUTE_ANGLE, Measure.SPACING,
        Length(Fraction(13, 2), "in")),
    dim("dim.chute-field-side", "CHUTE top 3 ft. 7 in. above carpet, FIELD side", (S5_5,), CHUTE_FIELD_EDGE,
        Measure.TOP_ABOVE, ftin(3, 7), Datum.FIELD_CARPET),
    dim("dim.chute-hp-side", "CHUTE top 4 ft. 2 in. above carpet, HUMAN PLAYER side", (S5_5,), CHUTE_HP_EDGE,
        Measure.TOP_ABOVE, ftin(4, 2), Datum.FIELD_CARPET),
    dim("dim.terminal-ramps-meet", "ramps meet at 2¾ in.", (S5_5,), TERMINAL_RAMP, Measure.TOP_ABOVE,
        Length(Fraction(11, 4), "in"), Datum.FIELD_CARPET),
    dim("dim.exterior-ramp-depth", "exterior ramp 10 in. deep", (S5_5,), EXTERIOR_RAMP, Measure.DEPTH, Length(10, "in")),
    dim("dim.purple-plane", "PURPLE PLANE 1 ft. from the HUMAN PLAYER side", (S5_5,), PURPLE_PLANE,
        Measure.HORIZONTAL_DISTANCE, ftin(1), own(TERMINAL_HP_SIDE)),
    dim("dim.guard-opening-height", "GUARD opening 9¾ in. tall", (S5_5,), GUARD_OPENING, Measure.HEIGHT,
        Length(Fraction(39, 4), "in")),
    dim("dim.guard-opening-above-carpet", "GUARD opening 4 ft. 2 in. above the carpet", (S5_5,), GUARD_OPENING,
        Measure.BOTTOM_ABOVE, ftin(4, 2), Datum.FIELD_CARPET),
]
# READING: 5.5 CHUTE "angles spaced 6½ in. ... from each other": read as SPACING (center to center); the manual does
# not say edge to edge.
OPENING_DISPUTE = Dispute(id="dispute.terminal-opening-width", label="TERMINAL opening width: text 5¼ in., figure 5¾ in.",
                          sources=(S5_5, F5_21), about=TERMINAL_DIMS[5], field_name="value", followed=S5_5,
                          overruled=F5_21, overruled_says="1 ft. 5 ¾ in. (~44 cm)",
                          treatment=Treatment.HIGHER_AUTHORITY,
                          overruled_value=nominal(ftin(1, Fraction(23, 4))))
# READING: Figure 5-21's image prints the opening width "1 ft. 5 ¾ in. (~44 cm)"; the text says 1 ft. 5¼ in. (~44 cm);
# ~44 cm fits 5¼ in. The text governs a figure (HIGHER_AUTHORITY).
# READING (amended, WP4): 5.5 "Each TERMINAL is shared between ALLIANCES ... Once pushed through any opening, a CARGO
# rolls down the interior ramp into the TERMINAL AREA": a ROBOT may use either TERMINAL, so the area the CARGO reaches
# is either copy (Copy ANY), the one behind the opening used.
TO_TERMINAL = Route(id="route.field-to-terminal-area", label="CARGO pushed through an opening rolls into the TERMINAL AREA",
                    sources=(S5_5,), pieces=(CARGO,), from_place=FIELD, to_place=any_copy(TERMINAL_AREA),
                    through=(any_copy(TERMINAL_OPENING),), moved_by=thing("thing.robot", "ROBOT", (S5_5, glossary("ROBOT")),
                                                                         ThingKind.ROBOT, EA, Count(3), term="ROBOT"),
                    during=MATCH, takes=NS)
ROBOT = TO_TERMINAL.moved_by
# READING: 5.5 "openings through which ROBOTS may transfer CARGO to HUMAN PLAYERS ... Once pushed through any opening, a
# CARGO rolls down the interior ramp into the TERMINAL AREA": a Route moved by the ROBOT, into the TERMINAL AREA behind
# that TERMINAL (seen from the robot: its own copy is the one nearest its alliance; either terminal may be used, so the
# opening is Copy ANY and the area, the one behind it, Copy ANY too). ROBOT (glossary) is written here because the
# Route needs it.
# READING (amended, WP4): 5.5 the GUARD "is used by HUMAN PLAYERS to feed CARGO to the FIELD"; 6.1.3 "exactly 1 HUMAN
# PLAYER per ALLIANCE stages in each TERMINAL AREA": each alliance feeds from either TERMINAL AREA through that
# TERMINAL's GUARD (Copy ANY for both, as the H504 route has it).
FEED_THROUGH_GUARD = Route(id="route.guard-feed", label="HUMAN PLAYERS feed CARGO to the FIELD through the GUARD",
                           sources=(S5_5,), pieces=(CARGO,), from_place=any_copy(TERMINAL_AREA), to_place=FIELD,
                           through=(any_copy(GUARD),), moved_by=HUMAN_PLAYER, during=MATCH, takes=NS)
ST += [
    st("st.5.5-1", "5.5", "One TERMINAL is in each of the 2 FIELD corners opposite the HANGARS. Each TERMINAL is shared "
       "between ALLIANCES. A TERMINAL consists of 1 ramp, 1 GUARD, 1 PURPLE PLANE, 1 CHUTE, and other structure elements "
       "shown in Figure 5-20.", "IS", "thing.terminal", "consists of", object=["thing.terminal"],
       rows=["thing.terminal-ramp", "thing.guard", "zone.purple-plane", "thing.chute",
             "thing.retention-chain"]),
    st("st.5.5-2", "5.5", "Each TERMINAL has 5 CARGO delivery openings through which ROBOTS may transfer CARGO to HUMAN "
       "PLAYERS.", "IS", "thing.cargo-delivery-opening", "has", measure="COUNT", number=num("5", "5", "items"),
       rows=["thing.cargo-delivery-opening", "route.field-to-terminal-area", "thing.robot"]),
    st("st.5.5-3", "5.5", "The space between the PURPLE PLANE and the retention chain can hold approximately 10 CARGO.",
       "IS", "zone.terminal-cargo-space", "hold", measure="HOLDS", number=num("10", "10", "items"),
       rows=["zone.terminal-cargo-space", "dim.terminal-holds"]),
    st("st.5.5-4", "5.5", "Each TERMINAL is 4 ft. (~122 cm) deep, 8 ft. 1⅛ in. (~247 cm) wide (excluding the ends of the "
       "ramp) and is a maximum of 5 ft. 1¾ in. (~157 cm) tall.", "IS", "thing.terminal", "is", measure="DEPTH",
       number=num("4", "4", "ft"), rows=["dim.terminal-depth", "dim.terminal-width", "dim.terminal-height"]),
    st("st.5.5-5", "5.5", "A 2¾ in. (~7 cm) tall ramp leads to the 1 ft. 5¼ in. (~44 cm) wide, 1 ft. (~30 cm) tall "
       "openings.", "IS", "thing.cargo-delivery-opening", "wide", measure="WIDTH", number=num("17 1/4", "17 1/4", "in"),
       rows=["dim.terminal-ramp-height", "dim.terminal-opening-width", "dim.terminal-opening-height",
             "dispute.terminal-opening-width"]),
    st("st.figure-5-21-1", "Figure 5-21", "1 ft. 5 ¾ in. (~44 cm)", "IS", "thing.cargo-delivery-opening", "wide",
       read_from="IMAGE", measure="WIDTH", number=num("17 3/4", "17 3/4", "in"), rows=["dispute.terminal-opening-width"]),
    st("st.5.5-6", "5.5", "The CHUTE is a plastic sheet with 1⅛ in. (~3 cm) tall aluminum angles spaced 6½ in. (~17 cm) "
       "from each other to form channels.", "IS", "thing.chute", "is", measure="HEIGHT", number=num("1 1/8", "1 1/8", "in"),
       rows=["thing.chute-angle", "dim.chute-angle-height", "dim.chute-angle-spacing"]),
    st("st.glossary-chute-1", "Glossary: CHUTE", GLOSSARY["CHUTE"]["quote"], "IS", "thing.chute", "is",
       rows=["thing.chute"]),
    st("st.5.5-7", "5.5", "The CHUTE is angled such that the top of the plastic is 3 ft. 7 in. (~109 cm) above carpet on "
       "the FIELD side and 4 ft. 2 in. (~127 cm) on the HUMAN PLAYER side. The high edge of the CHUTE is padded with "
       "black foam cushion.", "IS", "thing.chute", "top above", measure="TOP_ABOVE", number=num("43", "43", "in"),
       rows=["thing.chute-field-side", "thing.chute-human-player-side", "dim.chute-field-side", "dim.chute-hp-side",
             "thing.chute-foam-cushion"]),
    st("st.5.5-8", "5.5", "The TERMINAL has exterior HPDE and interior polycarbonate ramps which each run the width of "
       "the TERMINAL and meet at a height of 2¾ in. (~7 cm). The exterior ramp is 10 in. (~25 cm) deep.", "IS",
       "thing.terminal-ramp", "meet", measure="TOP_ABOVE", number=num("2 3/4", "2 3/4", "in"),
       rows=["thing.terminal-exterior-ramp", "dim.terminal-ramps-meet", "dim.exterior-ramp-depth"]),
    st("st.5.5-9", "5.5", "Once pushed through any opening, a CARGO rolls down the interior ramp into the TERMINAL AREA.",
       "IS", "route.field-to-terminal-area", "rolls", rows=["route.field-to-terminal-area"]),
    st("st.5.5-10", "5.5", "A PURPLE PLANE is a virtual boundary which extends the width of the TERMINAL and is defined by "
       "the FIELD side edge of the GUARD and the purple tape which runs parallel to the interior ramp. It is 1 ft. (~30 "
       "cm) from the HUMAN PLAYER side of the TERMINAL.", "IS", "zone.purple-plane", "is", measure="HORIZONTAL_DISTANCE",
       number=num("1", "1", "ft"), rows=["zone.purple-plane", "thing.terminal-human-player-side", "dim.purple-plane"]),
    st("st.glossary-purple-plane-1", "Glossary: PURPLE PLANE", GLOSSARY["PURPLE PLANE"]["quote"], "IS",
       "zone.purple-plane", "is", rows=["zone.purple-plane"]),
    st("st.5.5-11", "5.5", "The GUARD is the framing formed by all TERMINAL structure above the CHUTE, and it is used by "
       "HUMAN PLAYERS to feed CARGO to the FIELD. The top of the GUARD is above and parallel to the CHUTE. The GUARD "
       "creates a 9¾ in. tall opening (~25 cm) which is 4 ft. 2 in. (~127 cm) above the carpet.", "IS", "thing.guard",
       "creates", measure="HEIGHT", number=num("9 3/4", "9 3/4", "in"),
       rows=["thing.guard-opening", "dim.guard-opening-height", "dim.guard-opening-above-carpet", "route.guard-feed"]),
    st("st.glossary-guard-1", "Glossary: GUARD", GLOSSARY["GUARD"]["quote"], "IS", "thing.guard", "is",
       rows=["thing.guard"]),
    st("st.glossary-robot-1", "Glossary: ROBOT", GLOSSARY["ROBOT"]["quote"], "IS", "thing.robot", "is",
       rows=["thing.robot"]),
]

# ---- 5.6 ALLIANCE WALLS, DRIVER STATIONS
S5_6_2 = section("5.6.2", 37, "A HANGAR WALL is a 2 ft. 9 ⅝ in. (~85 cm) wide by 6 ft. 5¾ in. (~197 cm) tall structure "
                 "located between DRIVER STATION 1 and the guardrail.")
DS_WINDOW = thing("thing.ds-window", "DRIVER STATION transparent plastic sheet (window)", (S5_6_1,), FIELD_KINDS, ET,
                  Count(1), part_of=(DRIVER_STATION,), term=Blank.NOT_STATED)
DS_SHELF = thing("thing.ds-shelf", "DRIVER STATION shelf", (S5_6_1,), FIELD_KINDS, ET, Count(1),
                 part_of=(DRIVER_STATION,), term=Blank.NOT_STATED)
DS_LOOP_TAPE = thing("thing.ds-hook-and-loop", "DRIVER STATION hook-and-loop tape", (S5_6_1,), FIELD_KINDS, ET,
                     Count(1), part_of=(DS_SHELF,), term=Blank.NOT_STATED)
DS_ETHERNET = thing("thing.ds-ethernet-cable", "DRIVER STATION Ethernet cable", (S5_6_1,), FIELD_KINDS, ET, Count(1),
                    part_of=(DRIVER_STATION,), term=Blank.NOT_STATED)
DS_OUTLET = thing("thing.ds-power-outlet", "DRIVER STATION power outlet", (S5_6_1,), FIELD_KINDS, ET, Count(1),
                  part_of=(DS_SHELF,), term=Blank.NOT_STATED)
DS_OUTLET_BREAKER = thing("thing.ds-outlet-breaker", "outlet's circuit breaker", (S5_6_1,), FIELD_KINDS, ET, Count(1),
                          part_of=(DS_OUTLET,), term=Blank.NOT_STATED)
DS_ESTOP = thing("thing.ds-e-stop", "Emergency Stop (E-Stop) button", (S5_6_1,), FIELD_KINDS, ET, Count(1),
                 part_of=(DS_SHELF,), term=Blank.NOT_STATED)
DS_SIGN = thing("thing.ds-team-sign", "team sign", (S5_6_1,), FIELD_KINDS, ET, Count(1), part_of=(DRIVER_STATION,),
                term=Blank.NOT_STATED)
DS_LED_STACK = thing("thing.ds-led-stack", "team LED stack", (S5_6_1,), FIELD_KINDS, ET, Count(1),
                     part_of=(DRIVER_STATION,), term=Blank.NOT_STATED)
DS_LED_STRING = thing("thing.ds-led-string", "DRIVER STATION LED string", (S5_6_1,), FIELD_KINDS, ET, Count(1),
                      part_of=(DRIVER_STATION,), term=Blank.NOT_STATED)
DS_TIMER = thing("thing.ds-timer", "timer (DRIVER STATION 2 only)", (S5_6_1,), FIELD_KINDS, EA, Count(1),
                 part_of=(ALLIANCE_WALL,), term=Blank.NOT_STATED)
WALL_DIMS = [
    dim("dim.ds-plate-height", "diamond plate base 3 ft. ¾ in. tall", (S5_6_1,), DS_PLATE, Measure.HEIGHT,
        ftin(3, Fraction(3, 4))),
    dim("dim.ds-window-height", "transparent sheet 3 ft. 6 in. tall", (S5_6_1,), DS_WINDOW, Measure.HEIGHT, ftin(3, 6)),
    dim("dim.ds-shelf-width", "shelf 5 ft. 9 in. wide", (S5_6_1,), DS_SHELF, Measure.WIDTH, ftin(5, 9)),
    dim("dim.ds-shelf-depth", "shelf 1 ft. ¼ in. deep", (S5_6_1,), DS_SHELF, Measure.DEPTH, ftin(1, Fraction(1, 4))),
    dim("dim.ds-loop-length", "hook-and-loop strip 4 ft. 6 in. long", (S5_6_1,), DS_LOOP_TAPE, Measure.LENGTH, ftin(4, 6)),
    dim("dim.ds-loop-width", "hook-and-loop strip 2 in. (nominal) wide", (S5_6_1,), DS_LOOP_TAPE, Measure.WIDTH,
        Length(2, "in")),
    dim("dim.ds-outlet-breaker", "outlet's own 2-Amp circuit breaker", (S5_6_1,), DS_OUTLET_BREAKER, Measure.CURRENT,
        Current(2)),
    dim("dim.hangar-wall-width", "HANGAR WALL 2 ft. 9⅝ in. wide", (S5_6_2,), HANGAR_WALL, Measure.WIDTH,
        ftin(2, Fraction(77, 8))),
    dim("dim.hangar-wall-height", "HANGAR WALL 6 ft. 5¾ in. tall", (S5_6_2,), HANGAR_WALL, Measure.HEIGHT,
        ftin(6, Fraction(23, 4))),
]
# READING: Figure 5-24's image prints the base height as "3 ¾ in. ft. (~93 cm)" (units out of order); the text's
# 3 ft. ¾ in. is entered; ~93 cm agrees with it, so no Dispute (the figure's label is a misprint of the same value).
ST += [
    st("st.5.6-1", "5.6", "An ALLIANCE WALL consists of 3 DRIVER STATIONS and a HANGAR WALL.", "IS",
       "thing.alliance-wall", "consists of", object=["thing.driver-station", "thing.hangar-wall"],
       rows=["thing.alliance-wall"]),
    st("st.5.6.1-1", "5.6.1", "A DRIVER STATION is 1 of 3 assigned positions in an ALLIANCE WALL from where a DRIVE TEAM "
       "operates their ROBOT.", "IS", "thing.driver-station", "is", object=["thing.driver-station"],
       rows=["thing.driver-station"]),
    st("st.5.6.1-2", "5.6.1", "Each DRIVER STATION is made from a 3 ft. ¾ in. (~93 cm) tall diamond plate base topped with "
       "a 3 ft. 6 in. (~107 cm) tall transparent plastic sheet and a top rail.", "IS", "thing.ds-diamond-plate", "tall",
       measure="HEIGHT", number=num("36 3/4", "36 3/4", "in"),
       rows=["thing.ds-window", "dim.ds-plate-height", "dim.ds-window-height", "thing.ds-diamond-plate"]),
    st("st.5.6.1-3", "5.6.1", "An aluminum shelf is attached to each DRIVER STATION to support an OPERATOR CONSOLE. The "
       "shelf is 5 ft. 9 in. (~175 cm) wide and 1 ft. ¼ in. (~31 cm) deep.", "IS", "thing.ds-shelf", "wide",
       measure="WIDTH", number=num("69", "69", "in"), rows=["thing.ds-shelf", "dim.ds-shelf-width", "dim.ds-shelf-depth"]),
    st("st.5.6.1-4", "5.6.1", "There is a 4 ft. 6 in. (~137 cm) long by 2 in. (nominal) wide strip of hook-and-loop tape "
       "(“loop” side) along the center of the support shelf that may be used to secure the OPERATOR CONSOLE to the "
       "shelf.", "IS", "thing.ds-hook-and-loop", "long", measure="LENGTH", number=num("54", "54", "in"),
       rows=["thing.ds-hook-and-loop", "dim.ds-loop-length", "dim.ds-loop-width"]),
    st("st.5.6.1-5", "5.6.1", "Each DRIVER STATION contains the following elements for DRIVE TEAMS: ... 1 Ethernet cable: "
       "attaches to the Ethernet port of the OPERATOR CONSOLE and provides connectivity to the Field Management System "
       "(FMS)", "IS", "thing.ds-ethernet-cable", "contains", rows=["thing.ds-ethernet-cable"]),
    st("st.5.6.1-6", "5.6.1", "1 120VAC NEMA 5-15R power outlet (i.e. standard US outlet): located on each DRIVER STATION "
       "shelf and protected by its own 2-Amp circuit breaker. It can be used to power the OPERATOR CONSOLE.", "IS",
       "thing.ds-power-outlet", "protected by", measure="CURRENT", number=num("2", "2", "A"),
       rows=["thing.ds-power-outlet", "thing.ds-outlet-breaker", "dim.ds-outlet-breaker"]),
    st("st.5.6.1-7", "5.6.1", "DRIVE TEAMS are responsible for monitoring their power consumption as a tripped breaker in "
       "the outlet does not constitute an ARENA FAULT. For some events in regions that don’t use NEMA 5-15 shaped "
       "outlets, event organizers may install appropriate plug adapters to be used throughout the event.", "IS", "",
       "event", scope="OUT_EVENT"),
    st("st.5.6.1-8", "5.6.1", "1 Emergency Stop (E-Stop) button: located on the left side of the DRIVER STATION shelf and "
       "is used to deactivate a ROBOT in an emergency", "IS", "thing.ds-e-stop", "deactivate", rows=["thing.ds-e-stop"]),
    st("st.5.6.1-9", "5.6.1", "1 team sign: displays the team number and located at the top of each DRIVER STATION ... "
       "1 team LED stack: indicates ALLIANCE color, ROBOT status, E-Stop status, and is centered at the top of each "
       "DRIVER STATION.", "IS", "thing.ds-team-sign", "displays", rows=["thing.ds-team-sign", "thing.ds-led-stack"]),
    st("st.5.6.1-10", "5.6.1", "The stack includes 2 identical ALLIANCE-colored ROBOT status LEDs above a third amber "
       "E-stop LED. LED states are as follows: ... ROBOT status LEDs ... Solid: indicates that the ROBOT is connected and "
       "enabled. ... E-stop LED ... Off: the ROBOT is not DISABLED by the FIELD.", "IS", "", "lights",
       scope="OUT_NOT_A_RULE"),
    st("st.5.6.1-12", "5.6.1", "Blinking: indicates that either the FMS is preset for the MATCH and the ROBOT is not "
       "connected yet ... Off: indicates that the ROBOT is linked and DISABLED prior to the start of the MATCH. ... o E-stop "
       "LED ... Solid: the ROBOT is DISABLED due to a press of the team E-stop button, the FIELD E-stop button, or by the "
       "scorekeeper via the FMS.", "IS", "", "lights", scope="OUT_NOT_A_RULE"),
    st("st.5.6.1-11", "5.6.1", "1 string of LED nodes described in Section 5.6.1.1 DRIVER STATION LED Strings. ... 1 timer "
       "(in DRIVER STATION 2 only): displays the official time remaining in the MATCH and TIMEOUTS. It is marked with "
       "white tape along the bottom edge. ... FMS hardware and wiring: mostly located below the DRIVER STATION 2 shelf",
       "IS", "thing.ds-led-string", "contains", rows=["thing.ds-led-string", "thing.ds-timer"]),
    st("st.5.6.2-1", "5.6.2", "A HANGAR WALL is a 2 ft. 9 ⅝ in. (~85 cm) wide by 6 ft. 5¾ in. (~197 cm) tall structure "
       "located between DRIVER STATION 1 and the guardrail. The aluminum frame is covered with clear polycarbonate on the "
       "FIELD side.", "IS", "thing.hangar-wall", "is", measure="WIDTH", number=num("33 5/8", "33 5/8", "in"),
       rows=["dim.hangar-wall-width", "dim.hangar-wall-height"]),
]

# ---- 5.7 CARGO (the Piece row is written above, with the HUB's Routes)
CARGO_SRC = CARGO.sources[0]
CARGO_DIMS = [
    dim("dim.cargo-diameter", "CARGO 9½ in. diameter", (CARGO_SRC, glossary("CARGO")), CARGO, Measure.DIAMETER,
        Length(Fraction(19, 2), "in")),
    dim("dim.cargo-mass", "CARGO 9½ oz.", (CARGO_SRC, glossary("CARGO")), CARGO, Measure.MASS,
        Mass(Fraction(19, 2), "oz")),
    dim("dim.cargo-pressure", "inflated to 3½ psi ±½ psi", (CARGO_SRC,), CARGO, Measure.PRESSURE,
        Band(nominal=Pressure(Fraction(7, 2), "psi"), least=Pressure(3, "psi"), most=Pressure(4, "psi"),
             exactness=Exactness.NOMINAL)),
]
ST += [
    st("st.5.7-1", "5.7", "RAPID REACT is played with oversized tennis balls called CARGO, custom modified for FIRST by "
       "Flaghouse. CARGO is 9½ in. (~24 cm) in diameter, weighs 9½ oz. (~270 g), and has a fuzz surface.", "IS",
       "piece.cargo", "is", measure="DIAMETER", number=num("9 1/2", "9 1/2", "in"),
       rows=["piece.cargo", "dim.cargo-diameter", "dim.cargo-mass"]),
    st("st.glossary-cargo-1", "Glossary: CARGO", GLOSSARY["CARGO"]["quote"], "IS", "piece.cargo", "is",
       rows=["piece.cargo", "dim.cargo-diameter", "dim.cargo-mass"]),
    st("st.5.7-2", "5.7", "CARGO is inflated to 3½ psi. ±½ psi. (checked every morning and lunch break and as outliers "
       "are suspected using this gauge at official events).", "IS", "piece.cargo", "inflated", measure="PRESSURE",
       number=num("3", "4", "psi"), rows=["dim.cargo-pressure"]),
    st("st.5.7-3", "5.7", "Typically, if a CARGO is dropped on FIELD carpet from a height of 3 ft., it bounces back to a "
       "height between 2 ft. 1 in. (~64 cm) and 2 ft. 6 in. (~76 cm) (as measured from the bottom of the ball). CARGO is "
       "available for purchase at AndyMark, part numbers am-4600_blue and am-4600_red. The oversized tennis balls used as "
       "CARGO are not manufactured with any tight tolerance. Wall thickness, surface pilling, and shedding may vary. An "
       "off-the-shelf ball may perform differently from the official CARGO.", "IS", "", "background",
       scope="OUT_NOT_A_RULE"),
]
# READING: 5.7 the bounce height ("Typically, if ... dropped ... from 3 ft.") is a typical behaviour, not a stated size
# of the piece; no Measure holds "rebound height from a stated drop": kept as background (OUT_NOT_A_RULE).

# ---- 5.8 Vision target
S5_8 = section("5.8", 38, "The UPPER HUB is marked with a single 360° vision target consisting of 5 in. (~13 cm) long "
               "strips of 2 in. (~5 cm) wide 3M 8830 Scotchlite™ Reflective Material. ... The target is a 4 ft. 5⅜ in. "
               "(~136 cm) diameter ring of plastic with 16 strips adhered to it with 5½ in. (~14 cm) gaps between them. "
               "The ring is aligned such that 1 of the gaps is centered over each UPPER EXIT. The distance from FIELD "
               "carpet to the top of the target assembly is 8 ft. 8 in. (~264 cm); the distance from FIELD carpet to "
               "the bottom of the vision tape is 8 ft. 5⅝ in. (~258 cm).")
VISION_TARGET = thing("thing.vision-target", "vision target", (S5_8,), ThingKind.SENSING_TARGET, SH, Count(1),
                      part_of=(UPPER_HUB,), term=Blank.NOT_STATED)
VISION_STRIP = thing("thing.vision-tape-strip", "reflective strip", (S5_8,), ThingKind.SENSING_TARGET, SH, Count(16),
                     part_of=(VISION_TARGET,), term=Blank.NOT_STATED)
VISION_DIMS = [
    dim("dim.vision-strip-length", "strips 5 in. long", (S5_8,), VISION_STRIP, Measure.LENGTH, Length(5, "in")),
    dim("dim.vision-strip-width", "strips 2 in. wide", (S5_8,), VISION_STRIP, Measure.WIDTH, Length(2, "in")),
    dim("dim.vision-ring-diameter", "ring 4 ft. 5⅜ in. diameter", (S5_8,), VISION_TARGET, Measure.DIAMETER,
        ftin(4, Fraction(43, 8))),
    dim("dim.vision-strip-gap", "5½ in. gaps between strips", (S5_8,), VISION_STRIP, Measure.GAP,
        Length(Fraction(11, 2), "in")),
    dim("dim.vision-target-top", "top of the target 8 ft. 8 in. above carpet", (S5_8,), VISION_TARGET, Measure.TOP_ABOVE,
        ftin(8, 8), Datum.FIELD_CARPET),
    dim("dim.vision-tape-bottom", "bottom of the vision tape 8 ft. 5⅝ in. above carpet", (S5_8,), VISION_STRIP,
        Measure.BOTTOM_ABOVE, ftin(8, Fraction(45, 8)), Datum.FIELD_CARPET),
]
ST += [
    st("st.5.8-1", "5.8", "The UPPER HUB is marked with a single 360° vision target consisting of 5 in. (~13 cm) long "
       "strips of 2 in. (~5 cm) wide 3M 8830 Scotchlite™ Reflective Material.", "IS", "thing.vision-target", "consists of",
       measure="LENGTH", number=num("5", "5", "in"),
       rows=["thing.vision-target", "thing.vision-tape-strip", "dim.vision-strip-length", "dim.vision-strip-width"]),
    st("st.5.8-2", "5.8", "A sample of the material is included in each Rookie Kickoff Kit and FIRST Choice.", "IS", "",
       "background", scope="OUT_NOT_A_RULE"),
    st("st.5.8-3", "5.8", "The target is a 4 ft. 5⅜ in. (~136 cm) diameter ring of plastic with 16 strips adhered to it "
       "with 5½ in. (~14 cm) gaps between them. The ring is aligned such that 1 of the gaps is centered over each UPPER "
       "EXIT.", "IS", "thing.vision-target", "is", measure="DIAMETER", number=num("53 3/8", "53 3/8", "in"),
       rows=["dim.vision-ring-diameter", "dim.vision-strip-gap"]),
    st("st.5.8-4", "5.8", "The distance from FIELD carpet to the top of the target assembly is 8 ft. 8 in. (~264 cm); the "
       "distance from FIELD carpet to the bottom of the vision tape is 8 ft. 5⅝ in. (~258 cm).", "IS",
       "thing.vision-target", "top above", measure="TOP_ABOVE", number=num("104", "104", "in"),
       rows=["dim.vision-target-top", "dim.vision-tape-bottom"]),
]

# ---- 6.7 Other logistics: CARGO leaving the FIELD
S6_7 = section("6.7", 48, "CARGO that leaves the FIELD, other than via the TERMINAL, are placed back into the FIELD "
               "approximately at the point of exit by FIELD STAFF (REFEREES, FIRST Technical Advisors (FTAs), or other "
               "staff working around the FIELD) at the earliest safe opportunity.")
FIELD_STAFF = thing("thing.field-staff", "FIELD STAFF", (S6_7, glossary("FIELD STAFF")), ThingKind.PERSON, SH, NS,
                    term="FIELD STAFF")
OUTSIDE_FIELD = zone("zone.outside-field", "outside the FIELD", (S6_7, G102), SH, Count(1), NS, NS,
                     term=Blank.NOT_STATED)
# READING: 6.7/G102 "outside the FIELD" is a place: a Zone for the space outside (guide), not `excludes` of the FIELD.
LEFT_FIELD = Achievement(id="ach.cargo-left-field-not-via-terminal", label="CARGO that left the FIELD, other than via the TERMINAL",
                         sources=(S6_7, G401), actor=Actor.PIECE,
                         test=Observed(nature=Nature.EVENT, judged_by=Judge.OFFICIALS, involves=(CARGO,),
                                       conditions=(InZone(robot=Tested.ACTOR, part=CARGO, test=ZoneTest.PARTLY_IN,
                                                          zones=(OUTSIDE_FIELD,)),
                                                   Touches(robot=Tested.ACTOR, part=CARGO,
                                                           things=(any_copy(TERMINAL_OPENING),), excludes=(), via=(),
                                                           within=(), touching=False, support=Support.CONTACT))))
# READING: "other than via the TERMINAL": a CARGO that left without passing a TERMINAL delivery opening (the only way
# through a TERMINAL, 5.5); passing an opening is contact with it, so the state holds Touches of the openings False.
PUT_BACK = Route(id="route.cargo-put-back", label="CARGO put back into the FIELD by FIELD STAFF", sources=(S6_7,),
                 pieces=(LEFT_FIELD,), from_place=OUTSIDE_FIELD, to_place=FIELD, through=(), moved_by=FIELD_STAFF,
                 during=MATCH, takes=NS)
ST += [
    st("st.6.7-1", "6.7", "CARGO that leaves the FIELD, other than via the TERMINAL, are placed back into the FIELD "
       "approximately at the point of exit by FIELD STAFF (REFEREES, FIRST Technical Advisors (FTAs), or other staff "
       "working around the FIELD) at the earliest safe opportunity.", "IS", "route.cargo-put-back", "placed back",
       conditions=[("PLACE", "leaves the FIELD"), ("CONTACT", "other than via the TERMINAL")],
       rows=["route.cargo-put-back", "thing.field-staff", "zone.outside-field", "ach.cargo-left-field-not-via-terminal"]),
    st("st.glossary-field-staff-1", "Glossary: FIELD STAFF", GLOSSARY["FIELD STAFF"]["quote"], "IS",
       "thing.field-staff", "is", rows=["thing.field-staff"]),
    st("st.6.7-2", "6.7", "Note that, except via the TERMINAL, ROBOTS may not deliberately cause opponent CARGO to leave "
       "the FIELD (see G401). ... An ARENA FAULT is not called for MATCHES that accidentally begin with damaged CARGO. "
       "Damaged CARGO is not replaced until the next ARENA reset period. ... Once the MATCH is over and the Head REFEREE "
       "determines that the FIELD is safe for FIELD STAFF and DRIVE TEAMS, they or their designee change the LED lights "
       "to green and DRIVE TEAMS may retrieve their ROBOT. ... In addition to the 2 minutes and 30 seconds (2:30) of game "
       "play, each MATCH also has pre- and post-MATCH time to reset the ARENA.", "IS", "", "event", scope="OUT_EVENT"),
]

# READING (amended, C1): 5 "the FIELD, CARGO, and all equipment needed for FIELD and ROBOT management" (l.579, p. 19):
# the equipment is the ARENA's third item, one Thing the manual does not name (term NOT_STATED).
ARENA_EQUIPMENT = thing("thing.arena-management-equipment", "all equipment needed for FIELD and ROBOT management",
                        (S5, glossary("ARENA")), FIELD_KINDS, SH, NS, term=Blank.NOT_STATED)
# READING (amended, C1): R905 "Other than the system provided by the FIELD, no other form of wireless communications":
# one system (the article), equipment needed for FIELD and ROBOT management (5), so part of that equipment. Written
# here, before the ARENA (its own rule, R905, is in Pass 7).
FIELD_WIRELESS = thing("thing.field-wireless-system", "the wireless system provided by the FIELD", (R905,), FIELD_KINDS,
                       SH, Count(1), part_of=(ARENA_EQUIPMENT,), term=Blank.NOT_STATED)
# READING (amended, C1): the owner's ruling of 2026-12-02. 5 "The ARENA includes all elements of the game
# infrastructure that are required to play RAPID REACT: the FIELD, CARGO, and all equipment needed for FIELD and ROBOT
# management" (l.579, p. 19; glossary ARENA, l.4238, p. 131): one GROUPING, term ARENA, whose members are exactly those
# three items; every other ARENA element (the ALLIANCE WALL, the TERMINAL, the wireless system) is part of one of
# them. Ordered by 5 (ordered_by): that line lists the members themselves, one after another, so a reader of the
# manual alone can number them (the equipment has no name of its own).
ARENA = thing("thing.arena", "ARENA", (S5, glossary("ARENA")), ThingKind.GROUPING, SH, NA,
              members=(FIELD, CARGO, ARENA_EQUIPMENT), term="ARENA", ordered_by=(S5,))
ST.append(st("st.5-3", "5", "Illustrations included in this section are for a general visual understanding of the "
             "RAPID REACT ARENA, and dimensions included in the manual are nominal.", "IS", "", "nominal", rows=[]))
FIELD_DIMENSIONS_NOMINAL = False  # end of Pass 5a

# =====================================================================================================================
# Pass 5b. Field zones the rules name, the ROBOT's parts and robot-owned zones, and every holder robot tables count on
# =====================================================================================================================
# ---- zones named only by rules (written here so the rules can point at them)
# READING (amended, WP4): G210 "on the other side of the CENTER LINE from its ALLIANCE'S TARMACS": the manual prints no
# top for this space (the FIELD's own top is not stated either): top NOT_STATED, not "infinitely tall".
FIELD_HALF = zone("zone.alliance-side-of-field", "side of the CENTER LINE holding its ALLIANCE'S TARMACS", (G210,), EA,
                  Count(1), NS, NS, part_of=(FIELD,), term=Blank.NOT_STATED)
# READING: G210 "the opposite side of the FIELD (i.e. on the other side of the CENTER LINE from its ALLIANCE'S
# TARMACS)": each alliance's half (the side of its TARMACS); the opposite side is Copy(half, OPPONENT).
TECH_AREA = zone("zone.technician-area", "event-designated area near the FIELD", (S6_1_3 := section(
    "6.1.3", 42, "Humans stage for the MATCH as follows: ... exactly 1 HUMAN PLAYER per ALLIANCE stages in each TERMINAL "
    "AREA ... the HUMAN PLAYER in the TERMINAL AREA furthest from their ALLIANCE AREA stages behind the TERMINAL "
    "STARTING LINE, ... DRIVERS, COACHES, and any additional HUMAN PLAYERS stage inside their ALLIANCE AREA and behind "
    "the STARTING LINE, and ... TECHNICIANS stage in the event-designated area near the FIELD."), H310, H502), EA,
                 Count(1), NS, NS, term=Blank.NOT_STATED)
BEHIND_LINE = zone("zone.behind-starting-line", "inside the ALLIANCE AREA behind the STARTING LINE", (S6_1_3, H310,
                   H401), EA, Count(1), Unbounded.UNBOUNDED, NS, part_of=(ALLIANCE_AREA,), term=Blank.NOT_STATED)
BEHIND_TERMINAL_LINE = zone("zone.behind-terminal-starting-line", "TERMINAL AREA behind the TERMINAL STARTING LINE",
                            (S6_1_3, H310, H401), EA, Count(1), Unbounded.UNBOUNDED, NS, part_of=(TERMINAL_AREA,),
                            term=Blank.NOT_STATED)
# READING (amended, WP4): H401 "may not contact anything in front of those lines": the manual prints no top for these
# spaces ("infinitely tall" is said only of the ALLIANCE AREA, HANGAR ZONE, TARMAC and TERMINAL AREA): top NOT_STATED.
IN_FRONT_OF_LINE = zone("zone.in-front-of-starting-line", "in front of the STARTING LINE", (H401,), EA, Count(1),
                        NS, NS, term=Blank.NOT_STATED)
IN_FRONT_OF_TERMINAL_LINE = zone("zone.in-front-of-terminal-starting-line", "in front of the TERMINAL STARTING LINE",
                                 (H401,), EA, Count(1), NS, NS, term=Blank.NOT_STATED)
# READING: H401 "in front of those lines": the space on the FIELD side of each line (each alliance's own lines); the
# zone holds the line's own tape? not stated (tape NOT_STATED).

# ---- the ROBOT and its parts (section 9 intro, R101, R402, G204)
S9 = section("9", 67, "A ROBOT is an electromechanical assembly built by the FIRST Robotics Competition team to play "
             "the current season’s game and includes all the basic systems required to be an active participant in the "
             "game –power, communications, control, BUMPERS, and movement about the FIELD. A BUMPER is a protective "
             "assembly designed to attach to the exterior of the ROBOT and constructed as specified in BUMPER Rules.")
# READING (amended): roles: BUMPERS (term: the glossary prints BUMPER), PERIMETER (the FRAME PERIMETER), and
# OPERATOR_CONSOLE at its row.
BUMPERS = thing("thing.bumpers", "BUMPERS", (S9, glossary("BUMPER")), ThingKind.ROBOT_PART, ER, Count(1),
                part_of=(ROBOT,), term="BUMPER", roles=(PartRole.BUMPERS,))
ROBOT_NO_BUMPERS = thing("thing.robot-excluding-bumpers", "ROBOT (excluding BUMPERS)", (R101, R103), ThingKind.ROBOT_PART,
                         ER, Count(1), part_of=(ROBOT,), leaves_out=(BUMPERS,), term=Blank.NOT_STATED)
FRAME_PERIMETER = thing("thing.frame-perimeter", "FRAME PERIMETER", (R101, glossary("FRAME PERIMETER")),
                        ThingKind.ROBOT_PART, ER, Count(1), part_of=(ROBOT_NO_BUMPERS,),
                        term="FRAME PERIMETER", roles=(PartRole.PERIMETER,))
FP_CORNER = thing("thing.frame-perimeter-corner", "outside corner of the FRAME PERIMETER", (R401,), ThingKind.ROBOT_PART,
                  ER, NS, part_of=(FRAME_PERIMETER,))
FP_SIDE = thing("thing.frame-perimeter-side", "FRAME PERIMETER side", (R401,), ThingKind.ROBOT_PART, ER, NS,
                part_of=(FRAME_PERIMETER,))
OUTSIDE_FP = thing("thing.outside-frame-perimeter", "part of the ROBOT outside its FRAME PERIMETER", (G204, R102, R105),
                   ThingKind.ROBOT_PART, ER, NS, part_of=(ROBOT,))
OUTSIDE_FP_PLACE = dim("dim.outside-frame-perimeter", "beyond the FRAME PERIMETER", (G204, R102, R105), OUTSIDE_FP,
                       Measure.EXTENSION, Band(nominal=NS, least=Length(0), most=NS, exactness=Exactness.EXACT),
                       own(FRAME_PERIMETER))
OUTSIDE_FP_NO_BUMPERS = thing("thing.outside-frame-perimeter-except-bumpers",
                              "COMPONENT outside its FRAME PERIMETER (except its BUMPERS)", (G204,),
                              ThingKind.ROBOT_PART, ER, NS, part_of=(ROBOT,), leaves_out=(BUMPERS,),
                              term=Blank.NOT_STATED)
OUTSIDE_FP_NO_BUMPERS_PLACE = dim("dim.outside-frame-perimeter-except-bumpers", "beyond the FRAME PERIMETER", (G204,),
                                  OUTSIDE_FP_NO_BUMPERS, Measure.EXTENSION,
                                  Band(nominal=NS, least=Length(0), most=NS, exactness=Exactness.EXACT),
                                  own(FRAME_PERIMETER))
INSIDE_FP = thing("thing.inside-frame-perimeter", "COMPONENTS inside the ROBOT'S FRAME PERIMETER", (G205,),
                  ThingKind.ROBOT_PART, ER, NS, part_of=(ROBOT,))
INSIDE_FP_PLACE = dim("dim.inside-frame-perimeter", "inside the FRAME PERIMETER", (G205,), INSIDE_FP, Measure.EXTENSION,
                      Band(nominal=NS, least=NS, most=Length(0), exactness=Exactness.EXACT), own(FRAME_PERIMETER))
BUMPER_ZONE = zone("zone.bumper-zone", "BUMPER ZONE", (R402, glossary("BUMPER ZONE")), ER, Count(1),
                   Length(Fraction(15, 2), "in"), NA, term="BUMPER ZONE")
FP_PROJECTION = zone("zone.frame-perimeter-projection", "vertical projection of the FRAME PERIMETER", (G204, G205), ER,
                     Count(1), Unbounded.UNBOUNDED, NA, term=Blank.NOT_STATED)
BUMPER_OPENING = zone("zone.bumper-opening", "an opening of its BUMPERS", (G204, G205), ER, NS, NS, NA,
                      term=Blank.NOT_STATED)
ABOVE_BUMPER_OPENING = zone("zone.above-bumper-opening", "the space above the BUMPER opening", (G204,), ER, NS,
                            Unbounded.UNBOUNDED, NA, term=Blank.NOT_STATED)
# READING: G204/G205 "inside the vertical projection of that opponent ROBOT'S FRAME PERIMETER", "an opening of their
# BUMPERS", "the space above the BUMPER opening": robot-owned Zones, named from the other side as Copy(zone, OPPONENT).
ST += [
    st("st.9-1", "9", "A ROBOT is an electromechanical assembly built by the FIRST Robotics Competition team to play the "
       "current season’s game and includes all the basic systems required to be an active participant in the game "
       "–power, communications, control, BUMPERS, and movement about the FIELD.", "IS", "thing.robot", "is",
       object=["thing.robot"], rows=["thing.bumpers"]),
    st("st.9-2", "9", "A BUMPER is a protective assembly designed to attach to the exterior of the ROBOT and constructed "
       "as specified in BUMPER Rules.", "IS", "thing.bumpers", "is", rows=["thing.bumpers"]),
    st("st.glossary-bumper-1", "Glossary: BUMPER", GLOSSARY["BUMPER"]["quote"], "IS", "thing.bumpers", "is",
       rows=["thing.bumpers"]),
]

# ---- holders the robot tables count on (Tables 9-2, 9-3, 9-4; R615-R618; R505): written before any load
S9_6 = section("9.6", 87, "In order to maintain safety, the rules in this section apply at all times while at the "
               "event, not just while the ROBOT is on the FIELD for MATCHES.")
RP = ThingKind.ROBOT_PART


def part(ident, label, srcs, part_of=(ROBOT,), copies=NS, members=(), leaves_out=(), **kw) -> Thing:
    kind = ThingKind.GROUPING if members else RP
    return thing(ident, label, srcs, kind, ER, copies, () if members else part_of, members, leaves_out, **kw)


PD_DEVICE = part("thing.power-distribution-device", "power distribution device (PDP/PDH)", (R609, R610), copies=Count(1))
PDP = part("thing.pdp", "CTR Electronics Power Distribution Panel (PDP)", (R609,), copies=NS)
PDH = part("thing.pdh", "REV Robotics Power Distribution Hub (PDH)", (R609,), copies=NS)
# READING: R609 "the 1 power distribution device (... PDP ... or ... PDH)": one device, of either kind; the kinds are
# parts of the robot, the "1" a COUNT Limit at R609.
PD_CHANNEL = part("thing.pd-protected-channel", "protected 12VDC WAGO connector pair (load terminals) of the PDP/PDH",
                  (R610, R621), part_of=(PDP, PDH))
PDH_FUSED_CHANNEL = part("thing.pdh-fused-channel", "PDH fused channel 20, 21 or 22", (R615, R617),
                         part_of=(PDH,), copies=Count(3))
PDH_FUSED_NUMBERS = dim("dim.pdh-fused-channel-numbers", "channels 20, 21, 22", (R615, R617), PDH_FUSED_CHANNEL,
                        Measure.ID_NUMBER, Band(nominal=NS, least=IdNumber(20), most=IdNumber(22),
                                                exactness=Exactness.EXACT))
# READING: R615-B/R617-B "1 of the non-switchable fused channels on the PDH (20,21,22)": a holder kind of its own, the
# PDH's channels 20-22 (a Dimension says which numbers they are), apart from the 20 breaker channels (PD_CHANNEL).
PDP_ROBORIO_TERMINALS = part("thing.pdp-roborio-terminals", "dedicated roboRIO supply terminals on the PDP", (R615,),
                             part_of=(PDP,), copies=Count(1))
PDP_VRM_TERMINALS = part("thing.pdp-vrm-pcm-terminals", "designated VRM/PCM supply terminals at the end of the PDP",
                         (R617,), part_of=(PDP,), copies=Count(1))
PD_TERMINAL = part("thing.pd-terminal", "terminal on the PDP/PDH", (R618,), part_of=(PDP, PDH))
BRANCH_CIRCUIT = part("thing.branch-circuit", "branch circuit", (R621, R622), part_of=(PD_CHANNEL,))
PD_BREAKER = part("thing.pd-circuit-breaker", "circuit breaker in the PDP/PDH", (R619, R621, R622),
                  part_of=(PD_CHANNEL, BRANCH_CIRCUIT))
PD_FUSE = part("thing.pd-fuse", "fuse in the PDP/PDH", (R620, R621, R622),
               part_of=(PD_CHANNEL, PDH_FUSED_CHANNEL, PDP_ROBORIO_TERMINALS, PDP_VRM_TERMINALS, BRANCH_CIRCUIT))
MOTOR_CONTROLLER = part("thing.motor-controller", "motor controller", (R503, R504), part_of=(BRANCH_CIRCUIT,))
RELAY_MODULE = part("thing.relay-module", "relay module", (R503, R504), part_of=(BRANCH_CIRCUIT,))
PNEUMATICS_CONTROLLER = part("thing.pneumatics-controller", "pneumatics controller (PCM/PH)", (R503, R504),
                             part_of=(BRANCH_CIRCUIT, PDP_VRM_TERMINALS, PDH_FUSED_CHANNEL))
PNEUMATICS_CHANNEL = part("thing.pneumatics-controller-channel", "pneumatics controller channel", (R504,),
                          part_of=(PNEUMATICS_CONTROLLER,))
PNEUMATICS_COMPRESSOR_OUT = part("thing.pneumatics-compressor-output", "compressor output of the PCM/PH", (R504, R622),
                                 part_of=(PNEUMATICS_CONTROLLER,))
RADIO_SUPPLY = part("thing.radio-supply-circuit", "the circuit supplying power to the wireless bridge", (R616, R617))
VRM = part("thing.vrm", "Voltage Regulator Module (VRM)", (R616,), part_of=(BRANCH_CIRCUIT, PDP_VRM_TERMINALS,
                                                                       PDH_FUSED_CHANNEL, RADIO_SUPPLY))
VRM_12V_2A = part("thing.vrm-12v-2a-output", "12V 2A output of the VRM", (R616,), part_of=(VRM,))
VRM_OTHER_2A = part("thing.vrm-5v-2a-output", "5V 2A output of the VRM", (R622,), part_of=(VRM,))
RPM = part("thing.rpm", "REV Radio Power Module (RPM)", (R616,), part_of=(PDP_VRM_TERMINALS, PDH_FUSED_CHANNEL,
                                                                        RADIO_SUPPLY))
ROBORIO = part("thing.roborio", "roboRIO", (R701,), part_of=(PDP_ROBORIO_TERMINALS, PDH_FUSED_CHANNEL), copies=Count(1))
ROBORIO_PWM = part("thing.roborio-pwm-port", "PWM port on the roboRIO", (R505, R712), part_of=(ROBORIO,))
ROBORIO_RELAY_PORT = part("thing.roborio-relay-port", "Relay port on the roboRIO", (R712,), part_of=(ROBORIO,))
SPARTAN_PWM = part("thing.spartan-pwm-port", "PWM port on a WCP Spartan Sensor Board", (R505,), part_of=(ROBOT,))
SERVO_MODULE = part("thing.rev-servo-power-module", "REV Robotics Servo Power Module", (R505,), part_of=(ROBOT,))
RADIO = part("thing.wireless-bridge", "wireless bridge (radio)", (R616, R702), part_of=(VRM_12V_2A, RPM, RADIO_SUPPLY),
             copies=Count(1))

# =====================================================================================================================
# Pass 6. Setup, states and scoring (6.1, 6.4, 6.4.1, Table 6-1)
# =====================================================================================================================
S6_1_1 = section("6.1.1", 41, "22 CARGO, 11 red and 11 blue, are staged for each MATCH as follows: ... Each DRIVE TEAM "
                 "may pre-load 1 of their CARGO in their ROBOT such that the CARGO is fully supported by their ROBOT. ... "
                 "Any of the 3 CARGO not pre-loaded in the ALLIANCE’S ROBOTS are staged between the opponent’s ALLIANCE "
                 "WALL and the adjacent CARGO LINE. ... 1 ALLIANCE colored CARGO is staged in the TERMINAL closest to its "
                 "ALLIANCE AREA. ... 1 ALLIANCE colored CARGO is centered in front of the TERMINAL closest to its "
                 "ALLIANCE AREA and placed on a CARGO RING whose center is 1½ in. (~4 cm) from the edge of the ramp. ... "
                 "12 CARGO, 6 red and 6 blue, are staged on CARGO RINGS beyond the TARMACS as shown in Figure 6-2. CARGO "
                 "is placed as shown on a 25 ft. 6 in. (~777 cm) diameter circle centered around the HUB. ... CARGO "
                 "centers are 40⅜ in. from the outside edges of the TARMACS.")
S6_1_2 = section("6.1.2", 42, "Each DRIVE TEAM stages their ROBOT such that its BUMPERS are fully contained within 1 of "
                 "its TARMACS.")
CARGO_STAGING_ZONE = zone("zone.cargo-line-staging", "between the ALLIANCE WALL and the adjacent CARGO LINE", (S6_1_1,),
                          EA, Count(1), NS, NS, part_of=(FIELD,), term=Blank.NOT_STATED)
# READING (amended, WP4): the FIELD "is populated with" the rings and they are "secured to FIELD carpet": on the
# field, not part of it (part_of empty).
TERMINAL_RING = thing("thing.terminal-cargo-ring", "CARGO RING in front of the TERMINAL", (S5_2, S6_1_1),
                      ThingKind.MARKING, EA, Count(1), part_of=(), term=Blank.NOT_STATED)
HUB_RINGS = thing("thing.hub-cargo-rings", "CARGO RINGS around the HUB", (S5_2, S6_1_1), ThingKind.MARKING, SH,
                  Count(12), part_of=(), term=Blank.NOT_STATED)
# READING: 5.2 "12 rings are placed around the HUB, and 1 ring is in front of each TERMINAL": the two sets of the 14
# CARGO RINGS get their own Things because 6.1.1 stages different CARGO on each (the ring in front of a TERMINAL is the
# alliance's whose TERMINAL it is).
RAMP_EDGE = thing("thing.terminal-ramp-edge", "edge of the TERMINAL ramp", (S6_1_1,), ThingKind.FEATURE, EA, Count(1),
                  part_of=(TERMINAL_RAMP,), term=Blank.NOT_STATED)
TARMAC_OUTSIDE_EDGE = thing("thing.tarmac-outside-edge", "outside edge of a TARMAC", (S6_1_1,), ThingKind.FEATURE, EA,
                            Count(2), part_of=(TARMAC_1, TARMAC_2), term=Blank.NOT_STATED)
# READING (amended, WP4): 6.1.1-C "placed on a CARGO RING whose center is 1½ in. (~4 cm) from the edge of the ramp";
# 6.1.1-D "CARGO centers are 40⅜ in. from the outside edges of the TARMACS" (the CARGO sit centered on the rings): both
# sizes are measured from the ring's center, a FEATURE of each set of rings (the manual names it in ordinary words).
TERMINAL_RING_CENTER = thing("thing.terminal-cargo-ring-center", "center of the CARGO RING in front of the TERMINAL",
                             (S6_1_1,), ThingKind.FEATURE, EA, Count(1), part_of=(TERMINAL_RING,),
                             term=Blank.NOT_STATED)
HUB_RING_CENTER = thing("thing.hub-cargo-ring-center", "center of a CARGO RING around the HUB", (S6_1_1,),
                        ThingKind.FEATURE, SH, Count(12), part_of=(HUB_RINGS,), term=Blank.NOT_STATED)
STAGING_CIRCLE = thing("thing.cargo-staging-circle", "circle centered around the HUB on which CARGO is placed",
                       (S6_1_1,), ThingKind.FEATURE, SH, Count(1), part_of=(FIELD,), term=Blank.NOT_STATED)
FULLY_SUPPORTED = state("ach.cargo-fully-supported-by-robot", "CARGO fully supported by that ROBOT", (S6_1_1, H309),
                        Actor.PIECE, involves=(CARGO,),
                        conditions=(touches(A, CARGO, (ROBOT,), support=Support.ALL),), term=Blank.NOT_STATED)
# READING: 6.1.1-A "such that the CARGO is fully supported by their ROBOT": a piece state (that robot bare); the Supply
# says only where pre-loaded CARGO start; H309-E bounds how many such CARGO a placed robot holds.
CARGO_TOTAL = Supply(id="supply.cargo", label="22 CARGO, 11 red and 11 blue", sources=(S6_1_1,), piece=CARGO, at=FIELD,
                     whose=EA, least=Count(11), most=Count(11), chosen=Choice.FIXED, share_of=())
PRELOAD = Supply(id="supply.cargo-preload", label="pre-load 1 CARGO", sources=(S6_1_1,), piece=CARGO, at=own(ROBOT),
                 whose=ER, least=Count(0), most=Count(1), chosen=Choice.TEAMS_CHOOSE, share_of=(CARGO_TOTAL,))
NOT_PRELOADED = Supply(id="supply.cargo-not-preloaded", label="any of the 3 not pre-loaded", sources=(S6_1_1,),
                       piece=CARGO, at=opponent(CARGO_STAGING_ZONE), whose=EA, least=Count(0), most=Count(3),
                       chosen=Choice.TEAMS_CHOOSE, share_of=(CARGO_TOTAL,))
# READING: 6.1.1-A.a "staged between the opponent's ALLIANCE WALL and the adjacent CARGO LINE": the staging zone is
# each alliance's own (between its wall and its CARGO LINE), so the CARGO an alliance did not pre-load start in
# Copy(zone, OPPONENT). The number is set by the pre-load choices (TEAMS_CHOOSE, 0 to 3).
IN_TERMINAL = Supply(id="supply.cargo-terminal", label="1 in the TERMINAL", sources=(S6_1_1,), piece=CARGO,
                     at=own(TERMINAL), whose=EA, least=Count(1), most=Count(1), chosen=Choice.FIXED,
                     share_of=(CARGO_TOTAL,))
ON_TERMINAL_RING = Supply(id="supply.cargo-terminal-ring", label="1 in front of the TERMINAL", sources=(S6_1_1,),
                          piece=CARGO, at=own(TERMINAL_RING), whose=EA, least=Count(1), most=Count(1),
                          chosen=Choice.FIXED, share_of=(CARGO_TOTAL,))
AROUND_HUB = Supply(id="supply.cargo-around-hub", label="6 on CARGO RINGS beyond the TARMACS", sources=(S6_1_1,),
                    piece=CARGO, at=HUB_RINGS, whose=EA, least=Count(6), most=Count(6), chosen=Choice.FIXED,
                    share_of=(CARGO_TOTAL,))
SETUP_DIMS = [
    # READING (amended, WP4): 6.1.1-C "a CARGO RING whose center is 1½ in. (~4 cm) from the edge of the ramp": of the
    # ring's center FEATURE, not the ring.
    dim("dim.terminal-ring-to-ramp", "ring center 1½ in. from the edge of the ramp", (S6_1_1,), TERMINAL_RING_CENTER,
        Measure.HORIZONTAL_DISTANCE, nominal(Length(Fraction(3, 2), "in")), own(RAMP_EDGE)),
    dim("dim.staging-circle", "25 ft. 6 in. diameter circle centered around the HUB", (S6_1_1,), STAGING_CIRCLE,
        Measure.DIAMETER, nominal(ftin(25, 6))),
    # READING (amended, WP4): 6.1.1-D "CARGO centers are 40⅜ in. from the outside edges of the TARMACS": of the
    # rings' center FEATURE (the CARGO are centered on them), not the rings.
    dim("dim.hub-ring-to-tarmac", "CARGO centers 40⅜ in. from the outside edges of the TARMACS", (S6_1_1,),
        HUB_RING_CENTER, Measure.HORIZONTAL_DISTANCE, nominal(Length(Fraction(323, 8), "in")),
        any_copy(TARMAC_OUTSIDE_EDGE)),
]
# READING: 6.1.1-D "CARGO centers are 40⅜ in. from the outside edges of the TARMACS": the ring (which the CARGO is
# centered on) from the nearest TARMAC's outside edge, either alliance's (Copy ANY); Figure 6-2's image shows the same.
ST += [
    st("st.6.1.1-1", "6.1.1", "22 CARGO, 11 red and 11 blue, are staged for each MATCH as follows:", "IS", "piece.cargo",
       "staged", measure="COUNT", number=num("11", "11", "items"), rows=["supply.cargo"]),
    st("st.6.1.1-a-1", "6.1.1", "Each DRIVE TEAM may pre-load 1 of their CARGO in their ROBOT such that the CARGO is fully "
       "supported by their ROBOT.", "MAY", "thing.drive-team", "pre-load", item="A", measure="COUNT",
       number=num("0", "1", "items"), conditions=[("SUPPORT", "fully supported by their ROBOT")],
       rows=["supply.cargo-preload", "ach.cargo-fully-supported-by-robot"]),
    st("st.6.1.1-a-2", "6.1.1", "Any of the 3 CARGO not pre-loaded in the ALLIANCE’S ROBOTS are staged between the "
       "opponent’s ALLIANCE WALL and the adjacent CARGO LINE.", "IS", "piece.cargo", "staged", item="A",
       measure="COUNT", number=num("0", "3", "items"), object=["zone.cargo-line-staging:OPPONENT"],
       rows=["supply.cargo-not-preloaded", "zone.cargo-line-staging"]),
    st("st.6.1.1-b-1", "6.1.1", "1 ALLIANCE colored CARGO is staged in the TERMINAL closest to its ALLIANCE AREA.", "IS",
       "piece.cargo", "staged", item="B", measure="COUNT", number=num("1", "1", "items"), object=["thing.terminal:OWN"],
       rows=["supply.cargo-terminal"]),
    st("st.6.1.1-c-1", "6.1.1", "1 ALLIANCE colored CARGO is centered in front of the TERMINAL closest to its ALLIANCE "
       "AREA and placed on a CARGO RING whose center is 1½ in. (~4 cm) from the edge of the ramp.", "IS", "piece.cargo",
       "placed", item="C", measure="COUNT", number=num("1", "1", "items"),
       rows=["supply.cargo-terminal-ring", "thing.terminal-cargo-ring", "thing.terminal-ramp-edge",
             "dim.terminal-ring-to-ramp"]),
    st("st.6.1.1-d-1", "6.1.1", "12 CARGO, 6 red and 6 blue, are staged on CARGO RINGS beyond the TARMACS as shown in "
       "Figure 6-2. CARGO is placed as shown on a 25 ft. 6 in. (~777 cm) diameter circle centered around the HUB.", "IS",
       "piece.cargo", "staged", item="D", measure="COUNT", number=num("6", "6", "items"),
       rows=["supply.cargo-around-hub", "thing.hub-cargo-rings", "thing.cargo-staging-circle", "dim.staging-circle"]),
    st("st.6.1.1-d-2", "6.1.1", "Please refer to the 2022 ARENA Layout and Marking Diagram for a fully dimensioned "
       "drawing of the placement locations.", "IS", "", "background", item="D", scope="OUT_NOT_A_RULE"),
    st("st.6.1.1-d-3", "6.1.1", "CARGO centers are 40⅜ in. from the outside edges of the TARMACS.", "IS",
       "thing.hub-cargo-rings", "from", item="D", measure="HORIZONTAL_DISTANCE", number=num("40 3/8", "40 3/8", "in"),
       rows=["dim.hub-ring-to-tarmac", "thing.tarmac-outside-edge"]),
]

# ---- TAXI: "the TARMAC from which it started": a state per TARMAC copy, decided at 0
T6_1 = table_source("Table 6-1", "Table 6-1")
S6_4 = section("6.4", 43, "All scores are assessed and updated throughout the MATCH, except as follows: ... assessment "
               "of CARGO scored in the HUB continues for up to 5 seconds after the ARENA timer displays 0 following "
               "AUTO. ... assessment of CARGO scored in the HUB continues for up to 10 seconds after the ARENA timer "
               "displays 0 following TELEOP. ... assessment of HANGAR points is made 5 seconds after the ARENA timer "
               "displays 0, or when all ROBOTS have come to rest following the conclusion of the MATCH, whichever "
               "happens first. ... TAXI and HANGAR points are both evaluated and scored by human REFEREES.")
S6_4_1 = section("6.4.1", 43, "A CARGO is scored in an UPPER or LOWER HUB if it passes through the top horizontal "
                 "opening of the UPPER or LOWER HUB and passes through the sensor array, and the points awarded for that "
                 "CARGO are assigned based on when the CARGO passed through the sensor array. A ROBOT may only earn "
                 "points for a single RUNG. To qualify for HANGAR points from a given RUNG, a ROBOT may only be "
                 "contacting: ... RUNG(S) at that level or higher (i.e. the level is determined by the lowest RUNG with "
                 "which a ROBOT is in contact), ... truss structure, ... LAUNCH PADS, ... the ALLIANCE WALL, ... CARGO, "
                 "... guardrails, ... an opponent ROBOT, and/or ... another ROBOT qualified for any HANGAR points, "
                 "including those awarded per violation of G208. ... An ALLIANCE can earn up to 4 Ranking Points per "
                 "Qualification MATCH as described in Table 6-1. There are no Ranking Points or comparable points for "
                 "the CARGO BONUS or HANGAR BONUS in Playoff MATCHES.")
GL_TAXI = glossary("TAXI")
BOTH = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
QUAL = (MatchLevel.QUALIFICATION,)


STARTED_IN = [state(f"ach.started-in-tarmac-{k}", f"started in TARMAC {k}", (T6_1, GL_TAXI, S6_1_2), Actor.ROBOT,
                    conditions=(in_zone(A, BUMPERS, ZoneTest.ENTIRELY_IN, own(z)),), decided_at=Instant(0))
              for k, z in zip((1, 2), TARMACS)]
# READING (amended): term NOT_STATED: the scoring answers name this state (a state an award's achievement needs);
# the TAXI glossary entry names it only in ordinary words ("its BUMPERS ... in the TARMAC in which it started").
STILL_IN = [state(f"ach.still-in-start-tarmac-{k}", f"BUMPERS still partly in TARMAC {k}, where it started",
                  (T6_1, GL_TAXI), Actor.ROBOT, term=Blank.NOT_STATED,
                  conditions=(in_state(A, s), in_zone(A, BUMPERS, ZoneTest.PARTLY_IN, own(z))))
            for k, s, z in zip((1, 2), STARTED_IN, TARMACS)]
TAXI = state("ach.taxi", "TAXI", (T6_1, GL_TAXI), Actor.ROBOT,
             conditions=tuple(in_state(A, s, False) for s in STILL_IN), term="TAXI")
# READING (amended): credit_event REACHED: TAXI is earned once the BUMPERS have left the TARMAC "at any point during
# AUTO" (Table 6-1). term: the glossary's TAXI, the row's own cell of Table 6-1.
TAXI_AWARD = Award(id="award.taxi", label="TAXI", sources=(T6_1, S6_4), achievement=TAXI, value=Points(2),
                   during=(AUTO,), assessed=CheckedAt(at=Instant(15), reached_by=NA, any_moment=True), levels=BOTH,
                      term="TAXI", credit_event=CreditEvent.REACHED)

# ---- CARGO scored: each ALLIANCE color CARGO (Copy OWN) through a HUB's top opening and the sensor array
# READING (amended, WP4): 6.4.1 a CARGO is scored if it "passes through the sensor array": the field's own sensors that
# count scored pieces are part of their structure (the HUB), not a target for robot sensors: FIXED_STRUCTURE.
SENSOR_ARRAY = thing("thing.hub-sensor-array", "sensor array", (S6_4_1,), ThingKind.FIXED_STRUCTURE, SH, NS,
                     part_of=(HUB,), term=Blank.NOT_STATED)
SCORED_LOWER, SCORED_UPPER = SCORED = [
    state(f"ach.cargo-{k}-hub", f"ALLIANCE color CARGO scored in the {k.upper()} HUB", (T6_1, S6_4_1), Actor.ALLIANCE,
          nature=Nature.EVENT, judged=Judge.FIELD_SYSTEM, involves=(own(CARGO),),
          passage=PiecePassage(entry=opening, detector=SENSOR_ARRAY, within=HUB),
          term=f"each ALLIANCE color CARGO scored in the {k.upper()} HUB")
    for k, opening in (("lower", LOWER_HUB_OPENING), ("upper", UPPER_HUB_OPENING))]
# READING: 6.4.1 a CARGO "is scored ... if it passes through the top horizontal opening ... and passes through the sensor
# array": an alliance EVENT of its own-color CARGO (Copy OWN) through that opening and the array, judged by the field
# system. "Points ... assigned based on when the CARGO passed through the sensor array" is the match log's credit: each
# occurrence is listed under the period it passed the array in.
# READING (amended): term: the row's own cell of Table 6-1 ("each ALLIANCE color CARGO scored in the LOWER HUB"; CARGO
# spans both rows). credit_event SENSED: "assigned based on when the CARGO passed through the sensor array" (6.4.1).
CARGO_AWARDS = {}
for _k, _ach, (_auto, _tele) in (("lower", SCORED_LOWER, (2, 1)), ("upper", SCORED_UPPER, (4, 2))):
    _term = f"each ALLIANCE color CARGO scored in the {_k.upper()} HUB"
    CARGO_AWARDS[(_k, "auto")] = Award(id=f"award.cargo-{_k}-auto", label=f"CARGO in the {_k.upper()} HUB, AUTO",
                                       sources=(T6_1, S6_4), achievement=_ach, value=Points(_auto), during=(AUTO,),
                                       assessed=CountedUntil(until=Instant(20)), levels=BOTH, term=_term,
                                       credit_event=CreditEvent.SENSED, competition="hub-cargo")
    CARGO_AWARDS[(_k, "teleop")] = Award(id=f"award.cargo-{_k}-teleop", label=f"CARGO in the {_k.upper()} HUB, TELEOP",
                                         sources=(T6_1, S6_4), achievement=_ach, value=Points(_tele),
                                         during=(TELEOP,), assessed=CountedUntil(until=Instant(160)), levels=BOTH,
                                         term=_term, credit_event=CreditEvent.SENSED, competition="hub-cargo")
# READING: 6.4 A/B: CARGO scored up to 5 s after AUTO's 0 (until 20 s) and 10 s after TELEOP's (until 160 s) still
# count: CountedUntil; the grace past TELEOP's start is settled by the log's credit (guide), not by the clock.
QUINTET = Achievement(id="ach.quintet", label="QUINTET", sources=(T6_1, glossary("QUINTET")), actor=Actor.ALLIANCE,
                      test=CountAtLeast(counts=(CARGO_AWARDS[("lower", "auto")], CARGO_AWARDS[("upper", "auto")]),
                                        at_least=Count(5), whose=Whose.OWN), term="QUINTET")
CARGO_BONUS = Achievement(id="ach.cargo-bonus", label="CARGO BONUS", sources=(T6_1, glossary("CARGO BONUS")),
                          actor=Actor.ALLIANCE,
                          test=CountAtLeast(counts=(SCORED_LOWER, SCORED_UPPER), at_least=Count(20), whose=Whose.OWN,
                                            instead=(OtherThreshold(at_least=Count(18), if_reached=(QUINTET,),
                                                                    events=()),)), term="CARGO BONUS")
END_CHECK = CheckedAt(at=Instant(160), reached_by=NA)
CARGO_BONUS_AWARD = Award(id="award.cargo-bonus", label="CARGO BONUS", sources=(T6_1, S6_4_1),
                          achievement=CARGO_BONUS, value=RankingPoints(1), during=(), assessed=END_CHECK, levels=QUAL,
                             term="CARGO BONUS", credit_event=Blank.NOT_APPLICABLE)

# ---- HANGAR: the declared state "awarded per G208", the union (the only-contacting list), one case per RUNG
G208_AWARDED = state("ach.awarded-hangar-per-g208", "awarded TRAVERSAL RUNG HANGAR points per G208", (S6_4_1, G208),
                     Actor.ROBOT, decided_at=Instant(150))
# READING: 6.4.1 "another ROBOT qualified for any HANGAR points, including those awarded per violation of G208": a
# declared state of the robot G208 awards (`patterns because of`), decided at the end of the MATCH (G208: "awarded ...
# at the end of the MATCH"), named Copy ANY in the list (another ROBOT, either alliance's).
# READING (amended): term NOT_STATED: the scoring answers name this state (a state an award's achievement needs);
# 6.4.1 names it only in ordinary words ("qualified for any HANGAR points"); HANGAR is the zone's term.
HANGAR_Q = state("ach.hangar", "qualified for HANGAR points", (S6_4_1,), Actor.ROBOT, term=Blank.NOT_STATED, conditions=(
    touches(A, ROBOT, tuple(own(r) for r in RUNGS)),
    touches(A, ROBOT, (), excludes=(*(own(r) for r in RUNGS), own(TRUSS), own(LAUNCH_PAD), own(ALLIANCE_WALL),
                                    GUARDRAIL, any_copy(CARGO), opponent(ROBOT), ThisState(side=Side.ANY),
                                    any_copy(G208_AWARDED)), touching=False)))
# READING: 6.4.1's list does not say whose RUNGS, truss, LAUNCH PADS and ALLIANCE WALL: read as the robot's own
# HANGAR's (Table 6-1 "HANGAR (per ROBOT)"; 6.3 "engage with their HANGAR"); the ALLIANCE WALL its own (the HANGAR
# stands in front of it). A robot on the opponent's HANGAR does not qualify. Contact with anything else (carpet, floor
# protection, baseplates, a partner that does not itself qualify) disqualifies.
HANGAR_LEVELS = []
for _n, _r in enumerate(RUNGS):
    HANGAR_LEVELS.append(state(f"ach.hangar-{_r.id.split('.')[1]}", f"HANGAR, {_r.label}", (S6_4_1, T6_1), Actor.ROBOT,
                               term=_r.label,
                               conditions=(in_state(A, HANGAR_Q), touches(A, ROBOT, (own(_r),)),
                                           *((touches(A, ROBOT, tuple(own(x) for x in RUNGS[:_n]), touching=False),)
                                             if _n else ()))))
# READING: "the level is determined by the lowest RUNG with which a ROBOT is in contact": each case touches its RUNG and
# none lower.
HANGAR_CHECK = CheckedAt(at=Instant(155), reached_by=NA)
# READING: 6.4-C "5 seconds after the ARENA timer displays 0, or when all ROBOTS have come to rest ..., whichever
# happens first": CheckedAt the latest moment, 155 s (explain CheckedAt).
# READING (amended): term: the row's own cell of Table 6-1 (LOW RUNG ... TRAVERSAL RUNG; "HANGAR (per ROBOT)" spans
# the four rows). credit_event CHECKED: "assessment of HANGAR points is made 5 seconds after the ARENA timer displays
# 0" (6.4 C).
HANGAR_AWARDS = [Award(id=f"award.{_a.id.split('.')[1]}", label=_a.label, sources=(T6_1, S6_4), achievement=_a,
                       value=Points(_p), during=(TELEOP,), assessed=HANGAR_CHECK, levels=BOTH, term=_t,
                       credit_event=CreditEvent.CHECKED)
                 for _a, _p, _t in zip(HANGAR_LEVELS, (4, 6, 10, 15),
                                       ("LOW RUNG", "MID RUNG", "HIGH RUNG", "TRAVERSAL RUNG"))]
HANGAR_LOW_AWARD, HANGAR_MID_AWARD, HANGAR_HIGH_AWARD, HANGAR_TRAV_AWARD = HANGAR_AWARDS
HANGAR_CAP = Cap(id="cap.hangar-single-rung", label="points for a single RUNG", sources=(S6_4_1,),
                 over=tuple(HANGAR_AWARDS), per=CapScope.EACH_ROBOT, most=Count(1))
HANGAR_BONUS = Achievement(id="ach.hangar-bonus", label="HANGAR BONUS", sources=(T6_1, glossary("HANGAR BONUS")),
                           actor=Actor.ALLIANCE, test=PointsAtLeast(sums=tuple(HANGAR_AWARDS), at_least=Points(16)),
                              term="HANGAR BONUS")
HANGAR_BONUS_AWARD = Award(id="award.hangar-bonus", label="HANGAR BONUS", sources=(T6_1, S6_4_1), achievement=HANGAR_BONUS,
                           value=RankingPoints(1), during=(), assessed=END_CHECK, levels=QUAL,
                              term="HANGAR BONUS", credit_event=Blank.NOT_APPLICABLE)
WIN = Achievement(id="ach.win", label="Win", sources=(T6_1,), actor=Actor.ALLIANCE, test=Result.WIN, term="Win")
TIE = Achievement(id="ach.tie", label="Tie", sources=(T6_1,), actor=Actor.ALLIANCE, test=Result.TIE, term="Tie")
WIN_AWARD = Award(id="award.win", label="Win", sources=(T6_1,), achievement=WIN, value=RankingPoints(2), during=(),
                  assessed=END_CHECK, levels=QUAL, term="Win", credit_event=Blank.NOT_APPLICABLE)
TIE_AWARD = Award(id="award.tie", label="Tie", sources=(T6_1,), achievement=TIE, value=RankingPoints(1), during=(),
                  assessed=END_CHECK, levels=QUAL, term="Tie", credit_event=Blank.NOT_APPLICABLE)
RP_CAP = Cap(id="cap.ranking-points", label="up to 4 Ranking Points per Qualification MATCH", sources=(S6_4_1,),
             over=(CARGO_BONUS_AWARD, HANGAR_BONUS_AWARD, WIN_AWARD, TIE_AWARD), per=CapScope.EACH_ALLIANCE,
             most=RankingPoints(4))
# READING: Table 6-1 rows 9-12 are paid in Qualification MATCHES only (6.4.1: no RP for the bonuses in Playoffs; RP
# rank teams in the Qualification tournament, 6.4): levels QUAL.

T61 = table_rows("Table 6-1")
ST += [
    st("st.6.4-1", "6.4", "ALLIANCES are rewarded for accomplishing various actions through the course of a MATCH, "
       "including TAXIING, scoring CARGO in the HUB, engaging with their HANGAR, and winning or tying MATCHES. ... "
       "Rewards are granted either via MATCH points (which contribute to the ALLIANCE’S MATCH score) or Ranking Points "
       "(sometimes abbreviated to RP, which increase the measure used to rank teams in the Qualification Tournament). "
       "Such actions, their criteria for completion, and their point values are listed throughout Section 6.4.", "IS",
       "", "background", scope="OUT_NOT_A_RULE"),
    st("st.6.4-2", "6.4", "assessment of CARGO scored in the HUB continues for up to 5 seconds after the ARENA timer "
       "displays 0 following AUTO.", "IS", "award.cargo-upper-auto", "assessed", item="A", measure="DURATION",
       number=num(None, "5", "s"), rows=["award.cargo-lower-auto", "award.cargo-upper-auto"]),
    st("st.6.4-3", "6.4", "assessment of CARGO scored in the HUB continues for up to 10 seconds after the ARENA timer "
       "displays 0 following TELEOP.", "IS", "award.cargo-upper-teleop", "assessed", item="B", measure="DURATION",
       number=num(None, "10", "s"), rows=["award.cargo-lower-teleop", "award.cargo-upper-teleop"]),
    st("st.6.4-4", "6.4", "assessment of HANGAR points is made 5 seconds after the ARENA timer displays 0, or when all "
       "ROBOTS have come to rest following the conclusion of the MATCH, whichever happens first.", "IS",
       "award.hangar-low-rung", "assessed", item="C", measure="DURATION", number=num(None, "5", "s"),
       rows=[a.id for a in HANGAR_AWARDS]),
    st("st.6.4-5", "6.4", "All scores are assessed and updated throughout the MATCH, except as follows: ... TAXI and "
       "HANGAR points are both evaluated and scored by human REFEREES. Teams are encouraged to make sure that it is "
       "obvious and unambiguous that a ROBOT has met the criteria.", "IS", "ach.taxi", "evaluated by REFEREES",
       rows=["award.taxi"]),
    st("st.6.4.1-1", "6.4.1", "Point values for tasks in RAPID REACT are detailed in Table 6-1.", "IS", "", "background",
       scope="OUT_NOT_A_RULE"),
    st("st.6.4.1-2", "6.4.1", "A CARGO is scored in an UPPER or LOWER HUB if it passes through the top horizontal opening "
       "of the UPPER or LOWER HUB and passes through the sensor array, and the points awarded for that CARGO are assigned "
       "based on when the CARGO passed through the sensor array.", "IS", "ach.cargo-upper-hub", "is scored",
       object=["piece.cargo:OWN", "thing.upper-hub-opening", "thing.lower-hub-opening"],
       rows=["ach.cargo-lower-hub", "ach.cargo-upper-hub", "thing.hub-sensor-array"]),
    st("st.6.4.1-3", "6.4.1", "A ROBOT may only earn points for a single RUNG.", "IS", "ach.hangar", "earn",
       measure="COUNT", number=num(None, "1", "items"), rows=["cap.hangar-single-rung"]),
    st("st.6.4.1-4", "6.4.1", "To qualify for HANGAR points from a given RUNG, a ROBOT may only be contacting: ... RUNG(S) "
       "at that level or higher (i.e. the level is determined by the lowest RUNG with which a ROBOT is in contact), ... "
       "truss structure, ... LAUNCH PADS, ... the ALLIANCE WALL, ... CARGO, ... guardrails, ... an opponent ROBOT, and/or "
       "... another ROBOT qualified for any HANGAR points, including those awarded per violation of G208.", "IS",
       "ach.hangar", "may only be contacting", holds="WHILE",
       object=["thing.rungs:OWN", "thing.truss:OWN", "thing.launch-pad:OWN", "thing.alliance-wall:OWN",
               "thing.guardrail", "piece.cargo:ANY", "thing.robot:OPPONENT", "ach.hangar:ANY",
               "ach.awarded-hangar-per-g208:ANY"],
       conditions=[("CONTACT", "contacting RUNG(S) at that level"), ("CONTACT", "may only be contacting")],
       rows=["ach.hangar", "ach.awarded-hangar-per-g208"] + [a.id for a in HANGAR_LEVELS]),
    st("st.6.4.1-5", "6.4.1", "An ALLIANCE can earn up to 4 Ranking Points per Qualification MATCH as "
       "described in Table 6-1.", "IS", "cap.ranking-points", "up to", number=num(None, "4", "ranking points"),
       rows=["cap.ranking-points"]),
    st("st.6.4.1-6", "6.4.1", "There are no Ranking Points or comparable points for the CARGO BONUS or "
       "HANGAR BONUS in Playoff MATCHES.", "IS", "award.cargo-bonus", "paid",
       conditions=[("MATCH_LEVEL", "in Playoff MATCHES")], rows=["award.cargo-bonus", "award.hangar-bonus"]),
    st("st.table-6-1-1", "Table 6-1", T61[2]["quote"], "EARNS", "ach.taxi", "earn", number=num("2", "2", "match points"),
       conditions=[("PLACE", "BUMPERS have completely left the TARMAC from which it started"),
                   ("TIME", "at any point during AUTO")], when=["period.auto"], object=["zone.tarmac-1", "zone.tarmac-2"],
       rows=["ach.taxi", "award.taxi"] + [s.id for s in STARTED_IN + STILL_IN]),
    st("st.glossary-taxi-1", "Glossary: TAXI", GLOSSARY["TAXI"]["quote"], "IS", "ach.taxi", "is", holds="WHILE",
       rows=["ach.taxi"] + [s.id for s in STARTED_IN + STILL_IN]),
    st("st.6.1.2-1", "6.1.2", "Each DRIVE TEAM stages their ROBOT such that its BUMPERS are fully contained within 1 of "
       "its TARMACS.", "IS", "ach.started-in-tarmac-1", "stages", holds="FIXED_AT",
       conditions=[("PLACE", "BUMPERS are fully contained within 1 of its TARMACS")],
       rows=[s.id for s in STARTED_IN]),
    st("st.6.1.2-2", "6.1.2", "If order of placement matters to either or both ALLIANCES, the ALLIANCE must notify the "
       "Head REFEREE during setup for that MATCH. ... 1. red DRIVER STATION 1 ROBOT ... 2. blue DRIVER STATION 1 ROBOT ... "
       "3. red DRIVER STATION 2 ROBOT ... 4. blue DRIVER STATION 2 ROBOT ... 5. red DRIVER STATION 3 ROBOT ... 6. blue "
       "DRIVER STATION 3 ROBOT ... In a Playoff MATCH, the same pattern is applied, but instead of blue "
       "ALLIANCE placing last, the higher seeded ALLIANCE (regardless of color) places last.", "IS", "",
       "order of placement", scope="OUT_EVENT"),
    st("st.table-6-1-2", "Table 6-1", T61[3]["quote"], "EARNS", "ach.cargo-lower-hub", "earn",
       number=num("2", "2", "match points"), when=["period.auto"], rows=["award.cargo-lower-auto", "award.cargo-lower-teleop"]),
    st("st.table-6-1-3", "Table 6-1", T61[4]["quote"], "EARNS", "ach.cargo-upper-hub", "earn",
       number=num("4", "4", "match points"), when=["period.auto"], rows=["award.cargo-upper-auto", "award.cargo-upper-teleop"]),
] + [
    st(f"st.table-6-1-{4 + i}", "Table 6-1", T61[5 + i]["quote"], "EARNS", HANGAR_LEVELS[i].id, "earn",
       number=num(str(p_), str(p_), "match points"), when=["period.teleop"], rows=[HANGAR_AWARDS[i].id])
    for i, p_ in enumerate((4, 6, 10, 15))
] + [
    st("st.table-6-1-8", "Table 6-1", T61[9]["quote"], "EARNS", "ach.cargo-bonus", "earn",
       number=num("1", "1", "ranking points"), conditions=[("AMOUNT", "20 or more ALLIANCE colored CARGO scored in the HUB"),
                                                           ("STATE", "If at least 5 ALLIANCE colored CARGO are scored in AUTO")],
       rows=["ach.cargo-bonus", "award.cargo-bonus", "ach.quintet"]),
    st("st.glossary-cargo-bonus-1", "Glossary: CARGO BONUS", GLOSSARY["CARGO BONUS"]["quote"], "IS", "ach.cargo-bonus",
       "is", rows=["ach.cargo-bonus"]),
    st("st.glossary-quintet-1", "Glossary: QUINTET", GLOSSARY["QUINTET"]["quote"], "IS", "ach.quintet", "is",
       measure="COUNT", number=num("5", None, "items"), rows=["ach.quintet"]),
    st("st.table-6-1-9", "Table 6-1", T61[10]["quote"], "EARNS", "ach.hangar-bonus", "earn",
       number=num("1", "1", "ranking points"), conditions=[("AMOUNT", "at least 16 HANGAR points")],
       rows=["ach.hangar-bonus", "award.hangar-bonus"]),
    st("st.glossary-hangar-bonus-1", "Glossary: HANGAR BONUS", GLOSSARY["HANGAR BONUS"]["quote"], "IS",
       "ach.hangar-bonus", "is", rows=["ach.hangar-bonus"]),
    st("st.table-6-1-10", "Table 6-1", T61[11]["quote"], "EARNS", "ach.tie", "earn", number=num("1", "1", "ranking points"),
       rows=["ach.tie", "award.tie"]),
    st("st.table-6-1-11", "Table 6-1", T61[12]["quote"], "EARNS", "ach.win", "earn", number=num("2", "2", "ranking points"),
       rows=["ach.win", "award.win"]),
]

# =====================================================================================================================
# Pass 7. Rules, in manual order: section 7 GAME RULES: ROBOTS
# =====================================================================================================================
def tier(*effects, if_any=(), at=(), stated="", combine=Combine.REPLACE, choice=False) -> Tier:
    return Tier(when=tuple(at), applies_if=tuple(if_any), stated=stated, combine=combine, effects=tuple(effects),
                officials_choose=choice)


def give(penalty, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT) -> Sanction:
    return Sanction(penalty=penalty, times=times, whom=whom)


def req(ident, label, srcs, actor, must, *, involves=(), excludes=(), demands=(), when=MATCH, conditions=(),
        judged=Judge.OFFICIALS, allowance=(), costs=(), among=(), events=()) -> Requirement:
    return Requirement(id=ident, label=label, sources=tuple(srcs), actor=actor, must=must, among=tuple(among),
                       involves=tuple(involves), excludes=tuple(excludes), demands=tuple(demands), when=tuple(when),
                       conditions=tuple(conditions), judged_by=judged, allowance=tuple(allowance),
                       consequences=tuple(costs), events=tuple(events))


def limit(ident, label, srcs, subject, measure, *, least=Unbounded.UNBOUNDED, most=Unbounded.UNBOUNDED,
          basis=Basis.MEASURED, per=(Per.EACH_ITEM,), edges=Edges.ALLOWED, or_meets=(), only=(), reference=NA,
          tolerance=NA, excludes=(), when=MATCH, conditions=(), judged=Judge.OFFICIALS, allowance=(), costs=(),
          events=()) -> Limit:
    return Limit(id=ident, label=label, sources=tuple(srcs), subject=subject, measure=measure, basis=basis,
                 per=tuple(per), least=least, most=most, edges=edges, or_meets=tuple(or_meets), only=tuple(only),
                 reference=reference, tolerance=tolerance, events=tuple(events), excludes=tuple(excludes),
                 when=tuple(when), conditions=tuple(conditions), judged_by=judged, allowance=tuple(allowance),
                 consequences=tuple(costs))


def cost_words(key: str) -> tuple:
    t = QUOTES[key]["text"]
    i = t.index("Violation:")
    j = len(t)
    for stop in (" Examples", " Please", " This measurement", " For the purposes", " FIRST Robotics Competition can",
                 " A team’s desired", " G201 does", " Egregious examples", " It is important", " CARGO is expected"):
        k = t.find(stop, i)
        if k > 0:
            j = min(j, k)
    return ("STATED", t[i:j].strip())


S7 = (G101,)  # section 7 has no section sentence of its own
ZONE_FIELD = zone("zone.field", "on the FIELD", (G105,), SH, Count(1), NS, NS, term="FIELD")
# READING: G105 "leave parts on the FIELD": the FIELD as a place (Causes.within takes a Zone).

# ---- G101 Dangerous ROBOTS
DANGEROUS = state("ach.robot-dangerous", "operation or design is dangerous or unsafe", (G101,), Actor.ROBOT)
REQ_G101 = req("req.g101", "Dangerous ROBOTS: not allowed", (G101,), ROBOT, Must.MUST_NOT,
               demands=(in_state(A, DANGEROUS),), when=(Stage.MATCH_START, AUTO, TELEOP),
               costs=(tier(give(BARRED), at=(Stage.MATCH_START,)), tier(give(DISABLED), at=MATCH)))
# READING: G101 a robot "whose operation or design is dangerous or unsafe": a judged robot state the rule forbids
# (demand STATE). "If before the MATCH ... not allowed to participate", "If during the MATCH ... DISABLED": one tier per
# time. The box's examples (uncontrolled motion, flailing parts, dragging a battery) are the officials' to judge.
ST += [
    st("st.g101-1", "G101", "ROBOTS whose operation or design is dangerous or unsafe are not permitted.", "MUST_NOT",
       "thing.robot", "be dangerous", demand=["STATE"], consequence=cost_words("G101"),
       when=["MATCH_START", "period.auto", "period.teleop"],
       rows=["req.g101", "ach.robot-dangerous", "pen.not-allowed-to-participate"]),
    st("st.g101-2", "G101", rule_text("G101", "Examples include", "beyond the FIELD."), "IS", "ach.robot-dangerous",
       "examples", rows=["ach.robot-dangerous"]),
]

# ---- G102 stay on the FIELD; CONTROL (glossary, G403) is written here because G102 names "anything they control"
GL_CONTROL = glossary("CONTROL")
CARGO_TRAVELS = state("ach.cargo-travels-with-robot",
                      "CARGO travels across the FIELD such that when the ROBOT changes direction, the CARGO travels with it",
                      (GL_CONTROL, G403), Actor.PIECE, involves=(CARGO,))
CARGO_HELD_AGAINST = state("ach.cargo-held-against-field-element",
                           "ROBOT holding CARGO against a FIELD element in attempt to guard or shield it",
                           (GL_CONTROL, G403), Actor.PIECE, involves=(CARGO,),
                           conditions=(touches(A, CARGO, (ROBOT,)),))
CARGO_KEPT_IN_EXIT = state("ach.cargo-kept-in-lower-exit", "ROBOT preventing a CARGO from leaving a LOWER EXIT",
                           (GL_CONTROL, G403), Actor.PIECE, involves=(CARGO,),
                           conditions=(in_zone(A, CARGO, ZoneTest.PARTLY_IN, zone_lower_exit := zone(
                               "zone.lower-exit", "LOWER EXIT tunnel", (GL_CONTROL, G302), SH, Count(4), NS, NS,
                               part_of=(LOWER_EXIT,), term=Blank.NOT_STATED)),))
CONTROL = state("ach.control", "CONTROL", (GL_CONTROL, G403), Actor.PIECE, involves=(CARGO,), conditions=(AnyOf(cases=(
    touches(A, CARGO, (ROBOT,), via=(any_copy(CARGO),), support=Support.ALL),
    in_state(A, CARGO_TRAVELS), in_state(A, CARGO_HELD_AGAINST), in_state(A, CARGO_KEPT_IN_EXIT))),), term="CONTROL")
# READING: CONTROL "the state of a CARGO if any of the following are true: A ... fully supported by the ROBOT, B ...
# travels with the ROBOT, C ... holding CARGO against a FIELD element ..., D ... preventing a CARGO from leaving a LOWER
# EXIT": one piece state, one AnyOf (`patterns alternatives`): A typed (support ALL by that robot, "directly or
# transitively through other objects" (G403): via other CARGO); B-D judged states of their own (C needs the robot's
# contact; D the CARGO in a LOWER EXIT's tunnel).
G102_DEMAND_ROWS = dict(involves=(OUTSIDE_FIELD,), when=MATCH, costs=(tier(give(DISABLED)),))
TERMINAL_SPACE = zone("zone.terminal-space", "inside the TERMINAL", (G102,), EA, Count(1), NS, NS,
                      part_of=(OUTSIDE_FIELD,), term=Blank.NOT_STATED)
REQ_G102 = req("req.g102", "ROBOTS, stay on the FIELD during the MATCH", (G102,), ROBOT, Must.MUST_NOT,
               demands=(touches(A, ROBOT, (), excludes=(any_copy(TERMINAL_SPACE), any_copy(CHUTE)),
                                via=(any_copy(CONTROL),), within=(OUTSIDE_FIELD,)),), **G102_DEMAND_ROWS)
REQ_G102_TERMINAL = req("req.g102-terminal", "MOMENTARY incursions into the TERMINAL", (G102,), ROBOT, Must.MUST_NOT,
                        demands=(touches(A, ROBOT, (), via=(any_copy(CONTROL),), within=(any_copy(TERMINAL_SPACE),)),),
                        allowance=(Allowance.MOMENTARY,), **G102_DEMAND_ROWS)
REQ_G102_CHUTE = req("req.g102-chute", "MOMENTARY contact with the CHUTE", (G102,), ROBOT, Must.MUST_NOT,
                     demands=(touches(A, ROBOT, (any_copy(CHUTE),), via=(any_copy(CONTROL),)),),
                     allowance=(Allowance.MOMENTARY,), **G102_DEMAND_ROWS)
# READING: G102 "may not contact anything outside the FIELD except for MOMENTARY incursions into the TERMINAL and
# MOMENTARY contact with the CHUTE": outside the FIELD is a place (a Zone, contact `within` it); the TERMINAL's inside is
# a Zone of its own (an opening into the outside, `patterns outside the field`), so contact made inside a TERMINAL, and
# contact with a CHUTE, are left out of the first row and are each their own row excused only when MOMENTARY.
# "anything they control": via CONTROL. Either TERMINAL (Copy ANY: both may be used).
ST += [
    st("st.g102-1", "G102", "ROBOTS and anything they control, e.g. CARGO, may not contact anything outside the FIELD "
       "except for MOMENTARY incursions into the TERMINAL and MOMENTARY contact with the CHUTE.", "MUST_NOT",
       "thing.robot", "contact", demand=["CONTACT"], object=["zone.outside-field", "ach.control:ANY"],
       exceptions=[("ELSEWHERE", "except for MOMENTARY incursions into the TERMINAL and MOMENTARY contact with the CHUTE")],
       consequence=cost_words("G102"), when=["period.auto", "period.teleop"],
       rows=["req.g102", "zone.outside-field"]),
    st("st.g102-2", "G102", "except for MOMENTARY incursions into the TERMINAL", "MUST_NOT", "thing.robot", "contact",
       demand=["CONTACT"], object=["zone.terminal-space:ANY"], exceptions=[("EXCUSED", "MOMENTARY")],
       consequence=cost_words("G102"), when=["period.auto", "period.teleop"],
       rows=["req.g102-terminal", "zone.terminal-space"]),
    st("st.g102-4", "G102", "and MOMENTARY contact with the CHUTE.", "MUST_NOT", "thing.robot", "contact",
       demand=["CONTACT"], object=["thing.chute:ANY"], exceptions=[("EXCUSED", "MOMENTARY")],
       consequence=cost_words("G102"), when=["period.auto", "period.teleop"], rows=["req.g102-chute"]),
    st("st.g102-3", "G102", "Please be conscious of REFEREES and FIELD STAFF working around the ARENA who may be in close "
       "proximity to your ROBOT.", "IS", "", "advice", scope="OUT_NOT_A_RULE"),
    st("st.glossary-control-1", "Glossary: CONTROL", GLOSSARY["CONTROL"]["quote"], "IS", "ach.control", "is",
       holds="WHILE", conditions=[("SUPPORT", "the CARGO is fully supported by the ROBOT", "A"),
                                  ("STATE", "the CARGO travels across the FIELD such that when the ROBOT changes "
                                            "direction, the CARGO travels with the ROBOT", "B"),
                                  ("STATE", "the ROBOT is holding CARGO against a FIELD element in attempt to guard or "
                                            "shield it", "C"),
                                  ("STATE", "the ROBOT is preventing a CARGO from leaving a LOWER EXIT", "D")],
       rows=["ach.control", "ach.cargo-travels-with-robot", "ach.cargo-held-against-field-element",
             "ach.cargo-kept-in-lower-exit", "zone.lower-exit"]),
]

# ---- G103 BUMPERS in the BUMPER ZONE (R402's band) during the MATCH: the same Limit pair as R402, play time and cost
G103_COSTS = (tier(give(FOUL)), tier(give(DISABLED), if_any=(Trigger.REPEATED, Trigger.LONGER_THAN_MOMENTARY),
                                     combine=Combine.ADD))
G103_TOP = limit("limit.g103-top", "BUMPERS in the BUMPER ZONE: top", (G103, R402), BUMPERS, Measure.TOP_ABOVE,
                 most=Length(Fraction(15, 2), "in"), reference=Datum.FLAT_FLOOR, costs=G103_COSTS)
G103_BOTTOM = limit("limit.g103-bottom", "BUMPERS in the BUMPER ZONE: bottom", (G103, R402), BUMPERS,
                    Measure.BOTTOM_ABOVE, least=Length(0), reference=Datum.FLAT_FLOOR, costs=G103_COSTS)
# READING: G103 "(see R402)": R402 puts the BUMPERS entirely within the BUMPER ZONE (floor to 7½ in. above the flat
# floor), so they fit inside the band: the play rule is the same pair of Limits (TOP_ABOVE most 7½ in., BOTTOM_ABOVE
# least 0, as on a flat floor), with G103's time and cost. "FOUL. If REPEATED or greater than MOMENTARY, DISABLED":
# DISABLED is another kind of cost named after the FOUL: ADD.
ST += [
    st("st.g103-1", "G103", "BUMPERS must be in the BUMPER ZONE (see R402) during the MATCH.", "MUST", "thing.bumpers",
       "be in", measure="TOP_ABOVE", number=num(None, "7 1/2", "in"), object=["zone.bumper-zone"],
       consequence=cost_words("G103"), when=["period.auto", "period.teleop"],
       rows=["limit.g103-top", "limit.g103-bottom"]),
]

# ---- G104 Keep your BUMPERS together: three forbidden part states
BUMPER_SEGMENT = part("thing.bumper-segment", "BUMPER segment", (G104, R408), part_of=(BUMPERS,))
SEGMENT_DETACHED = state("ach.bumper-segment-detached", "BUMPER segment completely detached", (G104,), Actor.PART,
                         involves=(BUMPER_SEGMENT,), conditions=(touches(A, BUMPER_SEGMENT, (ROBOT,), touching=False),))
CORNER_EXPOSED = state("ach.frame-perimeter-corner-exposed", "corner of the FRAME PERIMETER exposed", (G104,),
                       Actor.PART, involves=(FP_CORNER,))
NUMBER_INDETERMINATE = state("ach.bumper-number-or-color-indeterminate",
                             "team number or ALLIANCE color indeterminate", (G104,), Actor.PART, involves=(BUMPERS,))
G104_LIMITS = [limit(f"limit.g104-{x}", lab, (G104,), s_, Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,),
                     costs=(tier(give(DISABLED)),))
               for x, lab, s_ in (("a", "no BUMPER segment completely detaches", SEGMENT_DETACHED),
                                  ("b", "no corner of the FRAME PERIMETER exposed", CORNER_EXPOSED),
                                  ("c", "team number and ALLIANCE color determinate", NUMBER_INDETERMINATE))]
# READING: G104 "may not fail such that A, B, or C": each failure forbidden alone: a Limit COUNT most 0 of each part state
# (`patterns forbid`). An exposed corner and an indeterminate number are the officials' to see (judged part states).
ST += [
    st(f"st.g104-{n}", "G104", q, "MUST_NOT", sid, "fail", measure="COUNT", number=num(None, "0", "items"),
       consequence=cost_words("G104"), when=["period.auto", "period.teleop"], rows=[lid, sid] + extra)
    for n, q, sid, lid, extra in (
        (1, "BUMPERS may not fail such that a segment completely detaches", "ach.bumper-segment-detached",
         "limit.g104-a", ["thing.bumper-segment"]),
        (2, "any corner (as defined in R401) of a ROBOT’S FRAME PERIMETER is exposed", "ach.frame-perimeter-corner-exposed",
         "limit.g104-b", []),
        (3, "or the team number or ALLIANCE color are indeterminate", "ach.bumper-number-or-color-indeterminate",
         "limit.g104-c", []))
]

# ---- G105 Keep it together
PART_DETACHED = state("ach.robot-part-detached", "ROBOT part detached from its ROBOT", (G105,), Actor.PART,
                      involves=(ROBOT_NO_BUMPERS,), conditions=(touches(A, ROBOT_NO_BUMPERS, (ROBOT,), touching=False),))
REQ_G105 = req("req.g105", "Keep it together", (G105,), ROBOT, Must.MUST_NOT,
               demands=(Causes(change=own(PART_DETACHED), within=(ZONE_FIELD,), prevents=False),),
               allowance=(Allowance.UNINTENDED,), costs=(tier(give(RED)),))
# READING: G105 "intentionally detach or leave parts on the FIELD": a part state "detached from its robot" (the robot
# bare), brought about on the FIELD; "intentionally": allowance UNINTENDED. Which parts: any part of the robot; the
# BUMPERS' own failures are G104's, so the part kind is the robot less its BUMPERS (reading).
ST += [
    st("st.g105-1", "G105", "ROBOTS may not intentionally detach or leave parts on the FIELD.", "MUST_NOT", "thing.robot",
       "detach", demand=["EFFECT"], object=["ach.robot-part-detached:OWN", "zone.field"],
       exceptions=[("EXCUSED", "intentionally")], consequence=cost_words("G105"), when=["period.auto", "period.teleop"],
       rows=["req.g105", "ach.robot-part-detached", "zone.field"]),
]

# ---- G106 height; G107 extension: shared tiers
EXITING = state("ach.cargo-exiting-upper-exit", "CARGO exiting from an UPPER EXIT, not yet contacted by anything",
                (G106, G107), Actor.PIECE, involves=(CARGO,), begun_by=(touches(A, CARGO, (UPPER_EXIT,)),),
                ended_by=(touches(A, CARGO, (), excludes=(UPPER_EXIT,)),))
# READING: G106/G107 "is the first thing that contacts CARGO exiting from an UPPER EXIT": a piece state begun on the
# UPPER EXIT and ended for good by its first contact with anything else; touching a CARGO in it is being that first
# thing.
OVER_COSTS = (tier(give(FOUL)),
              tier(give(TECH), if_any=(Causes(change=opponent(SCORED_UPPER), within=(), prevents=True),
                                        Causes(change=opponent(SCORED_LOWER), within=(), prevents=True),
                                        Trigger.IT_SCORES,
                                        touches(A, ROBOT, (any_copy(EXITING),)))),
              tier(Cancel(achievements=tuple(HANGAR_LEVELS), whom=Whom.VIOLATING_ROBOT, which=CancelScope.WHOLE_MATCH),
                   if_any=(Causes(change=own(HANGAR_Q), within=(), prevents=False),), combine=Combine.ADD))
# READING: G106/G107 "TECH FOUL if the over-extension blocks an opponent's shot, scores a CARGO, or is the first thing
# that contacts CARGO exiting from an UPPER EXIT": a TECH FOUL named alone after the FOUL replaces it (REPLACE); the
# three facts are typed alternatives: Causes prevents of the opponent's scoring (`explain Trigger.GAINS_ADVANTAGE`: "If
# it blocks ... a score is a Causes on that scoring state"), IT_SCORES, contact with the exiting CARGO. "If the
# over-extension enables HANGAR points, the ROBOT is no longer eligible": ADD a Cancel of every HANGAR level, whom the
# violating robot, the whole match. G106's own violation line reuses "over-extension" for its height violation (the
# manual's wording; read as "the violation").
HEIGHT_LOW, HEIGHT_HANGAR = (
    limit(i, lab, (G106,), ROBOT, Measure.HEIGHT, most=m,
          conditions=(in_zone(A, BUMPERS, t, own(HANGAR_ZONE)),), costs=OVER_COSTS)
    for i, lab, m, t in (("limit.g106", "height at most 4 ft. 4 in.", ftin(4, 4), ZoneTest.NOT_IN),
                         ("limit.g106-hangar-zone", "height at most 5 ft. 6 in. in its HANGAR ZONE", ftin(5, 6),
                          ZoneTest.PARTLY_IN)))
# READING: G106 "as measured when it's resting normally on a flat floor": Measure.HEIGHT is so defined for a robot (box
# and Figure 7-1: a tilted robot is measured along its own axis).
EXTENSION_G107 = limit("limit.g107", "extend at most 16 in. beyond the FRAME PERIMETER", (G107,), ROBOT,
                       Measure.EXTENSION, most=Length(16, "in"), reference=own(FRAME_PERIMETER), costs=OVER_COSTS)
ST += [
    st("st.g106-1", "G106", "ROBOT height, as measured when it’s resting normally on a flat floor, may not exceed the "
       "maximum STARTING CONFIGURATION height (4 ft. 4 in. (~132 cm))", "MUST", "thing.robot", "height",
       measure="HEIGHT", number=num(None, "52", "in"),
       exceptions=[("ELSEWHERE", "unless any part of the ROBOT’S BUMPERS is in its HANGAR ZONE")],
       consequence=cost_words("G106"), when=["period.auto", "period.teleop"], rows=["limit.g106"]),
    st("st.g106-2", "G106", "unless any part of the ROBOT’S BUMPERS is in its HANGAR ZONE, in which case its height may "
       "not exceed 5 ft. 6 in. (~167 cm).", "MUST", "thing.robot", "height", measure="HEIGHT",
       number=num(None, "66", "in"), conditions=[("PLACE", "any part of the ROBOT’S BUMPERS is in its HANGAR ZONE")],
       object=["zone.hangar-zone:OWN"], consequence=cost_words("G106"), when=["period.auto", "period.teleop"],
       rows=["limit.g106-hangar-zone"]),
    st("st.g106-3", "G106", "TECH FOUL if the over-extension blocks an opponent’s shot, scores a CARGO, or is the first "
       "thing that contacts CARGO exiting from an UPPER EXIT.", "IS", "ach.cargo-exiting-upper-exit", "is",
       holds="WHILE", conditions=[("STARTS", "exiting from an UPPER EXIT"), ("ENDS", "the first thing that contacts")],
       rows=["ach.cargo-exiting-upper-exit"]),
    st("st.g106-4", "G106", "This measurement is intended to be made as if the ROBOT is resting on a flat floor, not "
       "relative to the height of the ROBOT from the FIELD carpet. For example, a ROBOT that is at an angle while "
       "driving over something may actually exceed the height limit when compared to the carpet of the FIELD.", "IS",
       "thing.robot", "measured", measure="HEIGHT", rows=["limit.g106", "limit.g106-hangar-zone"]),
    st("st.g107-1", "G107", "ROBOTS may not extend more than 16 in. (~40 cm) beyond their FRAME PERIMETER.", "MUST",
       "thing.robot", "extend", measure="EXTENSION", number=num(None, "16", "in"), object=["thing.frame-perimeter:OWN"],
       consequence=cost_words("G107"), when=["period.auto", "period.teleop"], rows=["limit.g107"]),
    st("st.g107-2", "G107", "TECH FOUL if the over-extension blocks an opponent’s shot, scores a CARGO, or is the first "
       "thing that contacts CARGO exiting from an UPPER EXIT.", "IS", "ach.cargo-exiting-upper-exit", "is",
       holds="WHILE", conditions=[("STARTS", "exiting from an UPPER EXIT"), ("ENDS", "the first thing that contacts")],
       rows=["ach.cargo-exiting-upper-exit"]),
    st("st.g107-3", "G107", "Examples of compliance and non-compliance of this rule are shown in Figure 7-2. ... ROBOTS A "
       "and C violate this rule, whereas ROBOT B does not.", "IS", "thing.robot", "examples", measure="EXTENSION",
       rows=["limit.g107"]),
]

# ---- G108 Not too high
ABOVE_HIGH_RUNG = zone("zone.above-high-rung", "higher than the HIGH RUNG", (G108,), EA, Count(1), Unbounded.UNBOUNDED,
                       NA, term=Blank.NOT_STATED)
ABOVE_HIGH_RUNG_DIM = dim("dim.above-high-rung", "from the top of the HIGH RUNG up", (G108,), ABOVE_HIGH_RUNG,
                          Measure.BOTTOM_ABOVE, Band(nominal=Length(0), least=NS, most=NS, exactness=Exactness.EXACT),
                          own(HIGH_RUNG))
BUMPERS_HIGH = state("ach.bumpers-higher-than-high-rung", "any part of its BUMPERS higher than the HIGH RUNG", (G108,),
                     Actor.ROBOT, conditions=(in_zone(A, BUMPERS, ZoneTest.PARTLY_IN, any_copy(ABOVE_HIGH_RUNG)),))
BUMPERS_HIGH_LONG = state("ach.bumpers-higher-than-high-rung-longer-than-momentary",
                          "BUMPERS higher than the HIGH RUNG for a greater than MOMENTARY period", (G108, S6_5),
                          Actor.ROBOT, conditions=(in_state(A, BUMPERS_HIGH), Measured(
                              subject=BUMPERS_HIGH, measure=Measure.DURATION, basis=Basis.MEASURED,
                              per=(Per.EACH_ROBOT,), least=Duration(3), most=Unbounded.UNBOUNDED, edges=Edges.BREAKS)))
REQ_G108 = req("req.g108", "Not too high", (G108,), ROBOT, Must.MUST_NOT, demands=(in_state(A, BUMPERS_HIGH_LONG),),
               costs=(tier(Cancel(achievements=tuple(HANGAR_LEVELS), whom=Whom.VIOLATING_ROBOT,
                                  which=CancelScope.WHOLE_MATCH), combine=Combine.ADD),))
# READING: G108 "higher than the HIGH RUNG": above the top of the HIGH RUNG (a zone of each alliance from that height up;
# either HANGAR's RUNG is at the same height: Copy ANY). "for a greater than MOMENTARY period": a state held longer than
# MOMENTARY (Measured DURATION of it, more than 3 s: `patterns longer than momentarily`). "ineligible for any HANGAR
# points": a Cancel of every level, the whole MATCH.
ST += [
    st("st.g108-1", "G108", "A ROBOT may not position itself such that any part of its BUMPERS is higher than the HIGH "
       "RUNG for a greater than MOMENTARY period of time.", "MUST_NOT", "thing.robot", "position itself",
       demand=["STATE"], object=["thing.high-rung"], consequence=cost_words("G108"),
       when=["period.auto", "period.teleop"],
       rows=["req.g108", "zone.above-high-rung", "dim.above-high-rung", "ach.bumpers-higher-than-high-rung",
             "ach.bumpers-higher-than-high-rung-longer-than-momentary"]),
]

add_rows("st.6.5-2", "ach.bumpers-higher-than-high-rung-longer-than-momentary")

# ---- G109 Avoid the PURPLE PLANE
LIMIT_G109 = limit("limit.g109", "never extend beyond the PURPLE PLANE", (G109,), ROBOT, Measure.EXTENSION,
                   most=Length(0), reference=any_copy(PURPLE_PLANE), when=(Stage.ALWAYS,),
                   costs=(tier(give(DISABLED)),))
# READING: G109 "may never": Stage.ALWAYS; either TERMINAL's PLANE (Copy ANY); a PLANE zone and EXTENSION most 0
# (`patterns boundary plane`), from the side the robot is on.
ST += [
    st("st.g109-1", "G109", "ROBOTS may never extend beyond the PURPLE PLANE.", "MUST", "thing.robot", "extend",
       measure="EXTENSION", number=num(None, "0", "in"), object=["zone.purple-plane:ANY"],
       consequence=cost_words("G109"), when=["ALWAYS"], rows=["limit.g109"]),
]

# ---- 7.2 ROBOT to ROBOT interaction
# G201 forcing violations
REQ_G201 = req("req.g201", "Don't expect to gain by doing others harm", (G201,), ROBOT, Must.MUST_NOT,
               involves=(opponent(ROBOT),), allowance=(Allowance.UNINTENDED,),
               costs=(tier(give(FOUL)), tier(give(TECH), if_any=(Trigger.REPEATED,)),
                      tier(Waive(rules=()), combine=Combine.ADD)))
# READING: G201 "Strategies clearly aimed at forcing the opponent ALLIANCE to violate a rule": an act officials judge
# (no demand); the box "requires an intentional act": allowance UNINTENDED. "Rule violations forced in this manner will
# not result in ... a penalty to the targeted ALLIANCE": Waive of every rule. "FOUL. If REPEATED, TECH FOUL": a TECH
# FOUL named alone replaces the FOUL.
ST += [
    st("st.g201-1", "G201", "Strategies clearly aimed at forcing the opponent ALLIANCE to violate a rule are not in the "
       "spirit of FIRST Robotics Competition and not allowed.", "MUST_NOT", "thing.robot", "force", demand=["JUDGED"],
       object=["thing.robot:OPPONENT"], exceptions=[("EXCUSED", "clearly aimed at")], consequence=cost_words("G201"),
       when=["period.auto", "period.teleop"], rows=["req.g201"]),
    st("st.g201-2", "G201", "Rule violations forced in this manner will not result in an assignment of a penalty to the "
       "targeted ALLIANCE.", "IS", "req.g201", "waive", rows=["req.g201"]),
    st("st.g201-3", "G201", rule_text("G201", "G201 does not apply", "no intention to actually climb"), "IS",
       "req.g201", "examples", rows=["req.g201"]),
]

# G202 PIN (forms probed in Pass 2: scratch/probe.py, scratch/cases/pin*.json)
PIN_APART = state("ach.pin-apart", "separated by at least 6 ft. from each other", (G202,), Actor.ROBOT,
                  involves=(opponent(ROBOT),))
PIN_MOVED = state("ach.pin-moved", "moved 6 ft. from where the PIN initiated", (G202,), Actor.ROBOT)
PIN_SIZES = (dim("dim.pin-apart", "6 ft. apart", (G202,), PIN_APART, Measure.DISTANCE,
                 Band(nominal=ftin(6), least=ftin(6), most=NS, exactness=Exactness.EXACT), O),
             dim("dim.pin-moved", "moved 6 ft.", (G202,), PIN_MOVED, Measure.TRAVEL,
                 Band(nominal=ftin(6), least=ftin(6), most=NS, exactness=Exactness.EXACT)))
PIN_CONTACT = touches(A, ROBOT, (O,), via=(any_copy(CARGO), any_copy(ROBOT)))
PIN = state("ach.pin", "PIN", (G202, glossary("PIN")), Actor.ROBOT, involves=(opponent(ROBOT),), begun_by=(PIN_CONTACT,),
            pauses=(Pause(on_any=(in_state(A, PIN_APART), in_state(A, PIN_MOVED), in_state(O, PIN_MOVED)),
                          resumed_by=(PIN_CONTACT,), mover=NA, ends_after=Duration(3)),),
            ended_by=(in_state(A, ThisState(side=Side.OPPONENT)),), term="PIN")
# READING: G202 PINNING "by contact, either direct or transitive (such as against a FIELD element)": the pinner's
# contact with the pinned robot, directly or through CARGO or other ROBOTS (via); the FIELD element is what the pinned
# robot is held against. "considered PINNED until ... 6 ft. ... from each other, either ROBOT has moved 6 ft. ..., or the
# PINNING ROBOT gets PINNED": the separations pause the count, "must then wait for at least 3 seconds" with the box "if
# a ROBOT re-PINS the same ROBOT before the 3 seconds ... the count resumes from the initial PIN": a Pause resumed by
# the pin's own contact, ending after 3 s (`patterns re-pin`); "If the PINNING ROBOT gets PINNED, the original PIN
# count terminates": ended_by. No TIME_BETWEEN Limit for "wait": the box says what a sooner re-PIN does.
LIMIT_G202 = limit("limit.g202", "PIN at most 5 seconds", (G202,), PIN, Measure.DURATION, most=Duration(5),
                   costs=(tier(give(FOUL)), tier(give(TECH, Every(interval=Duration(5))), combine=Combine.ADD)))
ST += [
    st("st.g202-1", "G202", "ROBOTS may not PIN an opponent’s ROBOT for more than 5 seconds.", "MUST", "ach.pin", "PIN",
       measure="DURATION", number=num(None, "5", "s"), object=["thing.robot:OPPONENT"], consequence=cost_words("G202"),
       when=["period.auto", "period.teleop"], rows=["limit.g202"]),
    st("st.g202-2", "G202", "A ROBOT is PINNING if it is preventing the movement of an opponent ROBOT by contact, either "
       "direct or transitive (such as against a FIELD element).", "IS", "ach.pin", "is PINNING", holds="WHILE",
       object=["thing.robot:OPPONENT"],
       conditions=[("STARTS", "preventing the movement of an opponent ROBOT by contact, either direct or transitive")],
       rows=["ach.pin"]),
    st("st.glossary-pin-1", "Glossary: PIN", GLOSSARY["PIN"]["quote"], "IS", "ach.pin", "is", holds="WHILE",
       conditions=[("STARTS", "preventing the movement of an opponent ROBOT by contact")], rows=["ach.pin"]),
    st("st.g202-3", "G202", "A ROBOT is considered PINNED until the ROBOTS have separated by at least 6 ft. (~183 cm) from "
       "each other, either ROBOT has moved 6 ft. from where the PIN initiated, or the PINNING ROBOT gets PINNED, "
       "whichever comes first.", "IS", "ach.pin", "considered PINNED until", holds="WHILE",
       conditions=[("PAUSES", "the ROBOTS have separated by at least 6 ft. (~183 cm) from each other, either ROBOT has "
                              "moved 6 ft. from where the PIN initiated"),
                   ("ENDS", "the PINNING ROBOT gets PINNED")], rows=["ach.pin"]),
    st("st.g202-4", "G202", "separated by at least 6 ft. (~183 cm) from each other", "IS", "ach.pin-apart", "separated",
       measure="DISTANCE", number=num("6", None, "ft"), object=["thing.robot:OPPONENT"],
       rows=["ach.pin-apart", "dim.pin-apart"]),
    st("st.g202-5", "G202", "either ROBOT has moved 6 ft. from where the PIN initiated", "IS", "ach.pin-moved", "moved",
       measure="TRAVEL", number=num("6", None, "ft"), rows=["ach.pin-moved", "dim.pin-moved"]),
    st("st.g202-6", "G202", "The PINNING ROBOT(S) must then wait for at least 3 seconds before attempting to PIN the same "
       "ROBOT again.", "IS", "ach.pin", "wait", measure="DURATION", number=num("3", None, "s"), holds="WHILE",
       conditions=[("PAUSES", "then"), ("RESUMES", "attempting to PIN the same ROBOT again")], rows=["ach.pin"]),
    st("st.g202-7", "G202", "If the PINNING ROBOT gets PINNED, the original PIN count terminates. Otherwise, if a ROBOT "
       "re-PINS the same ROBOT before the 3 seconds referenced in the last sentence of this rule, the REFEREE’S count "
       "resumes from the initial PIN (versus starting at 0).", "IS", "ach.pin", "count resumes", holds="WHILE",
       conditions=[("RESUMES", "a ROBOT re-PINS the same ROBOT before the 3 seconds"),
                   ("ENDS", "the PINNING ROBOT gets PINNED")], rows=["ach.pin"]),
    st("st.g202-8", "G202", "A team’s desired direction of travel is not a consideration when determining if a ROBOT is "
       "PINNED.", "IS", "ach.pin", "not a consideration", holds="WHILE", rows=["ach.pin"]),
]

# G203 collusion
WORKING_TOGETHER = state("ach.working-together", "appears to a REFEREE to be working together with a partner", (G203,),
                         Actor.ROBOT, involves=(own(ROBOT),))
REQ_G203 = req("req.g203", "Don't collude with your partners to shut down major parts of game play", (G203,), ROBOT,
               Must.MUST_NOT, conditions=(in_state(A, WORKING_TOGETHER),),
               costs=(tier(give(TECH)), tier(give(TECH, Every(interval=Duration(5))), combine=Combine.ADD)))
# READING: G203 "2 or more ROBOTS that appear to a REFEREE to be working together may not isolate or close off any major
# element": each such robot obeys; working together is a judged robot state (with a partner); isolating or closing off
# is an act only officials tell apart (no demand). The box's examples are the officials'.
ST += [
    st("st.g203-1", "G203", "2 or more ROBOTS that appear to a REFEREE to be working together may not isolate or close off "
       "any major element of MATCH play.", "MUST_NOT", "thing.robot", "isolate or close off", demand=["JUDGED"],
       conditions=[("STATE", "2 or more ROBOTS that appear to a REFEREE to be working together")],
       consequence=cost_words("G203"), when=["period.auto", "period.teleop"],
       rows=["req.g203", "ach.working-together"]),
    st("st.g203-2", "G203", rule_text("G203", "Examples of violations", "not a violation of this rule."), "IS",
       "req.g203", "examples", rows=["req.g203"]),
]

# G204 / G205 / G206 and their note
NOTE_G204 = section("G204-G206 note", 52, "Note, G204, G205, and G206 are mutually exclusive. A single ROBOT to ROBOT "
                    "interaction which violates more than 1 of these rules results in the most punitive penalty, and only "
                    "the most punitive penalty, being assessed.", SourceKind.NOTE, ident="src.note-g204-g206")
REQ_G204 = req("req.g204", "Stay out of other ROBOTS", (G204,), ROBOT, Must.MUST_NOT,
               conditions=(touches(A, OUTSIDE_FP_NO_BUMPERS, (opponent(ROBOT),), within=(opponent(FP_PROJECTION),),
                                   excludes=(opponent(BUMPER_OPENING), opponent(ABOVE_BUMPER_OPENING))),),
               costs=(tier(give(FOUL)),))
# READING: G204 "use a COMPONENT outside its FRAME PERIMETER (except its BUMPERS) to initiate contact with an opponent
# ROBOT inside the vertical projection of that opponent ROBOT'S FRAME PERIMETER": "initiate contact" needs movement
# toward the opponent (box): an act officials judge, the contact it needs in `conditions` (`patterns grab`). The
# exceptions (contact in an opening of their BUMPERS or the space above it) are what the contact excludes.
IMPAIRED = state("ach.robot-damaged-or-impaired", "damaged or functionally impaired", (G205,), Actor.ROBOT)
TIPPED = state("ach.robot-tipped", "tipped over", (G206,), Actor.ROBOT)
G205_COSTS = (tier(give(TECH), give(YELLOW)), tier(give(TECH), give(RED), if_any=(Trigger.OPPONENT_CANNOT_DRIVE,)))
REQ_G205_A = req("req.g205-a", "This isn't combat robotics: deliberately", (G205,), ROBOT, Must.MUST_NOT,
                 demands=(Causes(change=opponent(IMPAIRED), within=(), prevents=False),),
                 allowance=(Allowance.UNINTENDED,), costs=G205_COSTS)
G205_B = []
for _x, _part, _exc in (("b-outside", OUTSIDE_FP_NO_BUMPERS, ()), ("b-bumpers", BUMPERS, (opponent(BUMPER_OPENING),)),
                        ("b-inside", INSIDE_FP, (opponent(BUMPER_OPENING),))):
    G205_B.append(req(f"req.g205-{_x}", f"This isn't combat robotics: B, contact by {_x[2:]} parts", (G205,),
                      ROBOT, Must.MUST_NOT, demands=(Causes(change=opponent(IMPAIRED), within=(), prevents=False),),
                      conditions=(touches(A, _part, (opponent(ROBOT),), within=(opponent(FP_PROJECTION),),
                                          excludes=_exc),), costs=G205_COSTS))
# READING: G205-B "regardless of intent, by initiating contact inside the vertical projection of an opponent ROBOT'S
# FRAME PERIMETER. Contact between the ROBOT'S BUMPERS or COMPONENTS inside the ROBOT'S FRAME PERIMETER and COMPONENTS
# inside an opening of an opponent's BUMPERS is an exception": split by the part that makes the contact (`patterns
# feet`): parts outside the FRAME PERIMETER other than BUMPERS (no exception), the BUMPERS and the parts inside the FRAME
# PERIMETER (contact inside the opponent's BUMPER opening excluded). "initiating contact" is judged: the contact is a
# condition, the damage the demand. "damage or functionally impair": one judged robot state.
G206_COSTS = (tier(give(TECH), give(YELLOW)),
              tier(give(TECH), give(RED), if_any=(Trigger.CONTINUOUS, Trigger.OPPONENT_CANNOT_DRIVE)))
REQ_G206 = [req("req.g206-attach", "Don't attach to an opponent ROBOT", (G206,), ROBOT, Must.MUST_NOT,
                conditions=(touches(A, ROBOT, (opponent(ROBOT),)),), allowance=(Allowance.UNINTENDED,), costs=G206_COSTS),
            req("req.g206-tip", "Don't tip an opponent ROBOT", (G206,), ROBOT, Must.MUST_NOT,
                demands=(Causes(change=opponent(TIPPED), within=(), prevents=False),),
                allowance=(Allowance.UNINTENDED,), costs=G206_COSTS),
            req("req.g206-entangle", "Don't entangle with an opponent ROBOT", (G206,), ROBOT, Must.MUST_NOT,
                conditions=(touches(A, ROBOT, (opponent(ROBOT),)),), allowance=(Allowance.UNINTENDED,),
                costs=G206_COSTS)]
# READING: G206 "deliberately ... attach to, tip, or entangle with": three acts, each forbidden; attaching and
# entangling are judged acts through contact (no demand), tipping an effect (Causes "tipped over"); "deliberately":
# UNINTENDED excused (box: unintended tipping in normal play is not a violation).
EXCL_G204_206 = Exclusive(id="exclusive.g204-g206", label="G204, G205, and G206 are mutually exclusive",
                          sources=(NOTE_G204,), rules=(REQ_G204, REQ_G205_A, *G205_B, *REQ_G206))
ST += [
    st("st.g204-g206-note-1", "G204-G206 note", NOTE_G204.quote, "IS", "exclusive.g204-g206", "only the most punitive",
       object=["req.g204", "req.g205-a", "req.g206-tip"], rows=["exclusive.g204-g206"]),
    st("st.g204-1", "G204", "A ROBOT may not use a COMPONENT outside its FRAME PERIMETER (except its BUMPERS) to initiate "
       "contact with an opponent ROBOT inside the vertical projection of that opponent ROBOT’S FRAME PERIMETER.",
       "MUST_NOT", "thing.robot", "initiate contact", demand=["JUDGED"],
       object=["thing.robot:OPPONENT", "zone.frame-perimeter-projection:OPPONENT",
               "thing.outside-frame-perimeter-except-bumpers"],
       conditions=[("CONTACT", "with an opponent ROBOT inside the vertical projection of that opponent ROBOT’S FRAME "
                               "PERIMETER")],
       exceptions=[("LEFT_OUT", "Contact with an opponent in an opening of their BUMPERS or in the space above the "
                                "BUMPER opening")],
       consequence=cost_words("G204"), when=["period.auto", "period.teleop"],
       rows=["req.g204", "thing.outside-frame-perimeter-except-bumpers", "dim.outside-frame-perimeter-except-bumpers",
             "thing.outside-frame-perimeter", "dim.outside-frame-perimeter", "zone.frame-perimeter-projection"]),
    st("st.g204-2", "G204", "Contact with an opponent in an opening of their BUMPERS or in the space above the BUMPER "
       "opening are exceptions to this rule.", "IS", "zone.bumper-opening", "exception",
       rows=["zone.bumper-opening", "zone.above-bumper-opening", "req.g204"]),
    st("st.g204-3", "G204", "For the purposes of G204, “initiate contact” requires movement towards an opponent ROBOT. In "
       "a collision, it’s possible for both ROBOTS to initiate contact.", "IS", "req.g204", "initiate contact",
       rows=["req.g204"]),
    st("st.g205-a-1", "G205", "A ROBOT may not damage or functionally impair an opponent ROBOT in either of the following "
       "ways: ... deliberately, as perceived by a REFEREE.", "MUST_NOT", "thing.robot", "damage or functionally impair",
       item="A", demand=["EFFECT"], object=["ach.robot-damaged-or-impaired:OPPONENT"],
       exceptions=[("EXCUSED", "deliberately")], consequence=cost_words("G205"), when=["period.auto", "period.teleop"],
       rows=["req.g205-a", "ach.robot-damaged-or-impaired"]),
    st("st.g205-b-1", "G205", "regardless of intent, by initiating contact inside the vertical projection of an opponent "
       "ROBOT’S FRAME PERIMETER.", "MUST_NOT", "thing.robot", "damage or functionally impair", item="B",
       demand=["EFFECT"], object=["ach.robot-damaged-or-impaired:OPPONENT", "zone.frame-perimeter-projection:OPPONENT"],
       conditions=[("CONTACT", "initiating contact inside the vertical projection of an opponent ROBOT’S FRAME PERIMETER")],
       exceptions=[("LEFT_OUT", "Contact between the ROBOT’S BUMPERS or COMPONENTS inside the ROBOT’S FRAME PERIMETER and "
                                "COMPONENTS inside an opening of an opponent’s BUMPERS")],
       consequence=cost_words("G205"), when=["period.auto", "period.teleop"], rows=[r.id for r in G205_B]),
    st("st.g205-b-2", "G205", "Contact between the ROBOT’S BUMPERS or COMPONENTS inside the ROBOT’S FRAME PERIMETER and "
       "COMPONENTS inside an opening of an opponent’s BUMPERS is an exception to this rule.", "IS", "req.g205-b-bumpers",
       "exception", item="B", object=["thing.inside-frame-perimeter"],
       rows=["req.g205-b-bumpers", "req.g205-b-inside", "thing.inside-frame-perimeter", "dim.inside-frame-perimeter",
             "zone.bumper-opening"]),
    st("st.g205-2", "G205", rule_text("G205", "FIRST Robotics Competition can be a full-contact",
                                      "possible for both ROBOTS to initiate contact."), "IS", "req.g205-a", "examples",
       rows=["req.g205-a"]),
    st("st.g206-1", "G206", "A ROBOT may not deliberately, as perceived by a REFEREE, attach to ... an opponent ROBOT.",
       "MUST_NOT", "thing.robot", "attach to", demand=["JUDGED"], object=["thing.robot:OPPONENT"],
       conditions=[("CONTACT", "an opponent ROBOT")], exceptions=[("EXCUSED", "deliberately")],
       consequence=cost_words("G206"), when=["period.auto", "period.teleop"], rows=["req.g206-attach"]),
    st("st.g206-2", "G206", "A ROBOT may not deliberately, as perceived by a REFEREE, attach to, tip, or entangle with an "
       "opponent ROBOT.", "MUST_NOT", "thing.robot", "tip", demand=["EFFECT"], object=["ach.robot-tipped:OPPONENT"],
       exceptions=[("EXCUSED", "deliberately")], consequence=cost_words("G206"), when=["period.auto", "period.teleop"],
       rows=["req.g206-tip", "ach.robot-tipped"]),
    st("st.g206-3", "G206", "or entangle with an opponent ROBOT.", "MUST_NOT", "thing.robot", "entangle with",
       demand=["JUDGED"], object=["thing.robot:OPPONENT"], conditions=[("CONTACT", "an opponent ROBOT")],
       exceptions=[("EXCUSED", "deliberately")], consequence=cost_words("G206"), when=["period.auto", "period.teleop"],
       rows=["req.g206-entangle"]),
    st("st.g206-4", "G206", rule_text("G206", "Examples of violations", "not a violation of G206."), "IS",
       "req.g206-tip", "examples", rows=["req.g206-tip"]),
]

# G207 Let them shoot
ON_LAUNCH_PAD = state("ach.bumpers-contacting-launch-pad", "BUMPERS contacting its LAUNCH PAD", (G207,), Actor.ROBOT,
                      conditions=(touches(A, BUMPERS, (own(LAUNCH_PAD),)),))
REQ_G207 = req("req.g207", "Let them shoot", (G207,), ROBOT, Must.MUST_NOT,
               demands=(touches(A, ROBOT, (opponent(ON_LAUNCH_PAD),), via=(any_copy(CARGO),)),),
               costs=(tier(give(FOUL)),))
# READING: G207 "contact (either directly or transitively through CARGO and regardless of who initiates contact) an
# opponent ROBOT whose BUMPERS are contacting their LAUNCH PAD": that robot's own state named Copy OPPONENT in the
# contact (`patterns contacted by`); plain contact (who initiates does not matter): demand CONTACT.
ST += [
    st("st.g207-1", "G207", "A ROBOT may not contact (either directly or transitively through CARGO and regardless of who "
       "initiates contact) an opponent ROBOT whose BUMPERS are contacting their LAUNCH PAD.", "MUST_NOT", "thing.robot",
       "contact", demand=["CONTACT"], object=["ach.bumpers-contacting-launch-pad:OPPONENT"],
       consequence=cost_words("G207"), when=["period.auto", "period.teleop"],
       rows=["req.g207", "ach.bumpers-contacting-launch-pad"]),
]

# G208 Let them climb
ON_UPPER_RUNGS = state("ach.contacting-mid-high-traversal", "contacting its MID, HIGH, and/or TRAVERSAL RUNGS", (G208,),
                       Actor.ROBOT, conditions=(touches(A, ROBOT, (own(MID_RUNG), own(HIGH_RUNG), own(TRAV_RUNG))),))
IN_HANGAR_ZONE = state("ach.bumpers-in-hangar-zone", "BUMPERS at least partially in its HANGAR ZONE", (G208,),
                       Actor.ROBOT, conditions=(in_zone(A, BUMPERS, ZoneTest.PARTLY_IN, own(HANGAR_ZONE)),))
DEEM_TRAV = tier(Deem(award=HANGAR_TRAV_AWARD, whom=Whom.AFFECTED_OPPONENT_ROBOTS, among=NA, at_violation=(),
                      regardless=True), combine=Combine.ADD)
REQ_G208_A = req("req.g208-a", "Let them climb: an opponent on its MID, HIGH or TRAVERSAL RUNG", (G208,), ROBOT,
                 Must.MUST_NOT, demands=(touches(A, ROBOT, (opponent(ON_UPPER_RUNGS),), via=(any_copy(CARGO),)),),
                 costs=(DEEM_TRAV,))
REQ_G208_B = req("req.g208-b", "Let them climb: an opponent in its HANGAR ZONE in the final 30 seconds", (G208,), ROBOT,
                 Must.MUST_NOT, demands=(touches(A, ROBOT, (opponent(IN_HANGAR_ZONE),), via=(any_copy(CARGO),)),),
                 when=(FINAL30,), costs=(DEEM_TRAV,))
# READING: G208 lettered cases A and B differ in time (B "during the final 30 seconds"): one row each. "The contacted
# opponent ROBOT is awarded TRAVERSAL RUNG HANGAR points ... regardless of ... eligibility": a Deem of the TRAVERSAL
# award to the affected opponent, regardless (it survives the Cancels of G106-G109, G209).
ST += [
    st("st.g208-a-1", "G208", "A ROBOT may not contact (either directly or transitively through CARGO and regardless of who "
       "initiates contact) ... an opponent ROBOT contacting their MID, HIGH, and/or TRAVERSAL RUNGS", "MUST_NOT",
       "thing.robot", "contact", item="A", demand=["CONTACT"], object=["ach.contacting-mid-high-traversal:OPPONENT"],
       consequence=cost_words("G208"), when=["period.auto", "period.teleop"],
       rows=["req.g208-a", "ach.contacting-mid-high-traversal"]),
    st("st.g208-b-1", "G208", "an opponent ROBOT whose BUMPERS are at least partially in their HANGAR ZONE during the "
       "final 30 seconds of the MATCH.", "MUST_NOT", "thing.robot", "contact", item="B", demand=["CONTACT"],
       object=["ach.bumpers-in-hangar-zone:OPPONENT"], consequence=cost_words("G208"), when=["period.final-30"],
       rows=["req.g208-b", "ach.bumpers-in-hangar-zone"]),
    st("st.g208-1", "G208", "Violation: The contacted opponent ROBOT is awarded TRAVERSAL RUNG HANGAR points at the end of "
       "the MATCH regardless of the opponent ROBOT’S eligibility for HANGAR points.", "IS", "ach.awarded-hangar-per-g208",
       "awarded", object=["award.hangar-traversal-rung"], rows=["ach.awarded-hangar-per-g208", "req.g208-a"]),
]

# G209 Don't climb on each other
REQ_G209 = req("req.g209", "Don't climb on each other", (G209,), ROBOT, Must.MUST_NOT, involves=(own(ROBOT),),
               demands=(touches(A, ROBOT, (own(ROBOT),), support=Support.ALL),),
               costs=(tier(give(TECH)),
                      tier(Cancel(achievements=tuple(HANGAR_LEVELS), whom=Whom.VIOLATING_ROBOT,
                                  which=CancelScope.WHOLE_MATCH),
                           Cancel(achievements=tuple(HANGAR_LEVELS), whom=Whom.INVOLVED_PARTNER_ROBOTS,
                                  which=CancelScope.WHOLE_MATCH),
                           if_any=(touches(A, ROBOT, (own(HANGAR),)), touches(O, ROBOT, (own(HANGAR),))),
                           combine=Combine.ADD)))
# READING: G209 "may not be fully supported by a partner ROBOT": support ALL by Copy(robot, OWN) (`patterns supported`).
# "If violation occurs while either ROBOT is in contact with their HANGAR, neither ROBOT is eligible": one typed
# alternative per robot (ACTOR, OTHER_ROBOT: the partner involved), two Cancels (the violator and the partner).
ST += [
    st("st.g209-1", "G209", "A ROBOT may not be fully supported by a partner ROBOT.", "MUST_NOT", "thing.robot",
       "be fully supported", demand=["SUPPORT"], object=["thing.robot:OWN"], consequence=cost_words("G209"),
       when=["period.auto", "period.teleop"], rows=["req.g209"]),
]

# G210 During AUTO, no defense
STILL_STAGED = state("ach.cargo-still-staged", "CARGO still in its staged location", (G210,), Actor.PIECE,
                     involves=(CARGO,))
# READING: G210 "CARGO still in its staged location": a piece state the officials see (its history), no conditions.
G210_COND = (in_zone(A, BUMPERS, ZoneTest.PARTLY_IN, opponent(FIELD_HALF)),)
REQ_G210_CARGO = req("req.g210-cargo", "During AUTO, no defense: staged CARGO on the opposite side", (G210,), ROBOT,
                     Must.MUST_NOT, demands=(touches(A, ROBOT, (any_copy(STILL_STAGED),),
                                                     within=(opponent(FIELD_HALF),)),),
                     when=(AUTO,), conditions=G210_COND, costs=(tier(give(TECH)),))
REQ_G210_ROBOT = req("req.g210-robot", "During AUTO, no defense: opponent ROBOTS", (G210,), ROBOT, Must.MUST_NOT,
                     demands=(touches(A, ROBOT, (opponent(ROBOT),)),), when=(AUTO,), conditions=G210_COND,
                     costs=(tier(give(TECH)),))
ST += [
    st("st.g210-1", "G210", "During AUTO, a ROBOT with any part of its BUMPERS on the opposite side of the FIELD (i.e. on "
       "the other side of the CENTER LINE from its ALLIANCE'S TARMACS) may contact neither CARGO still in its staged "
       "location on the opposite side of the FIELD", "MUST_NOT", "thing.robot", "contact", demand=["CONTACT"],
       object=["ach.cargo-still-staged:ANY", "zone.alliance-side-of-field:OPPONENT"],
       conditions=[("PLACE", "any part of its BUMPERS on the opposite side of the FIELD")],
       consequence=cost_words("G210"), when=["period.auto"],
       rows=["req.g210-cargo", "ach.cargo-still-staged", "zone.alliance-side-of-field"]),
    st("st.g210-2", "G210", "nor an opponent ROBOT.", "MUST_NOT", "thing.robot", "contact", demand=["CONTACT"],
       object=["thing.robot:OPPONENT"], conditions=[("PLACE", "any part of its BUMPERS on the opposite side of the FIELD")],
       consequence=cost_words("G210"), when=["period.auto"], rows=["req.g210-robot"]),
]

# ---- 7.3 FIELD interaction
CONSOLE = thing("thing.operator-console", "OPERATOR CONSOLE", (G301, R902, glossary("OPERATOR CONSOLE")),
                ThingKind.TEAM_EQUIPMENT, ET, Count(1), term="OPERATOR CONSOLE", roles=(PartRole.OPERATOR_CONSOLE,))
# READING (amended, C1): G301 "interaction with ARENA elements" (l.1503, p. 54) binds the elements of the one ARENA row
# (thing.arena): CARGO is a member of it ("Items A-C exclude CARGO": those rows' contact excludes it).
ARENA_DAMAGED = state("ach.arena-element-damaged", "ARENA element damaged", (G301,), Actor.ELEMENT,
                      involves=(ARENA,))
G301_COSTS = (tier(give(HELD), at=(Stage.MATCH_START,)), tier(give(TECH), at=MATCH),
              tier(give(YELLOW), at=MATCH, if_any=(Trigger.REPEATED, Trigger.LONGER_THAN_MOMENTARY),
                   combine=Combine.ADD))
G301_ROBOT_EXTRA = (tier(give(DISABLED), at=MATCH, if_any=(Trigger.OTHER_STATED,),
                         stated="the Head REFEREE determines that further damage is likely to occur",
                         combine=Combine.ADD),)
NO_CARGO_RUNGS = (any_copy(CARGO), *(any_copy(r) for r in RUNGS))
G301_ITEMS = (
    ("a", "grabbing", dict(conditions_excl=NO_CARGO_RUNGS)),
    ("b", "grasping", dict(conditions_excl=NO_CARGO_RUNGS)),
    ("c", "attaching to", dict(conditions_excl=NO_CARGO_RUNGS + (own(DS_LOOP_TAPE), own(DS_OUTLET), own(DS_ETHERNET)))),
    ("d", "becoming entangled with", dict(conditions_excl=tuple(any_copy(r) for r in RUNGS))),
    ("e", "suspending from", dict(hang_excl=tuple(any_copy(r) for r in RUNGS))),
    ("f", "damaging", dict(damage=True)),
)
G301_ROWS = []
for _actor, _aid in ((ROBOT, "robot"), (CONSOLE, "console")):
    for _x, _act, _kw in G301_ITEMS:
        _cond, _dem = (), ()
        if "conditions_excl" in _kw:
            _cond = (touches(A, _actor, (ARENA,), excludes=_kw["conditions_excl"]),)
        if "hang_excl" in _kw:
            _dem = (touches(A, _actor, (ARENA,), excludes=_kw["hang_excl"], support=Support.HANGING),)
        if _kw.get("damage"):
            _dem = (Causes(change=ARENA_DAMAGED, within=(), prevents=False),)
        G301_ROWS.append(req(f"req.g301-{_x}-{_aid}", f"{_act} ARENA elements ({_aid})", (G301,), _actor, Must.MUST_NOT,
                             demands=_dem, conditions=_cond, when=(Stage.MATCH_START, AUTO, TELEOP),
                             costs=G301_COSTS + (G301_ROBOT_EXTRA if _actor is ROBOT else ())))
# READING: G301 lettered acts, each forbidden: A-D are acts only officials tell apart, done through contact (no
# demand; the contact in `conditions`, `patterns grab`); E "suspending from" is support HANGING; F "damaging" an
# effect on an element state. "Items A-C exclude CARGO. Items A-E exclude RUNGS": those rows' contact excludes them.
# C "excluding use of the DRIVER STATION hook-and-loop tape, plugging in to the provided power outlet, and plugging the
# provided Ethernet cable": the team's own station parts left out. "If offense is via a ROBOT and the Head REFEREE
# determines that further damage is likely": one row per actor (ROBOT, OPERATOR CONSOLE), the DISABLED tier on the
# robot's rows only, its judgment in words (no typed fact says "likely"). "MATCH won't start until the situation is
# corrected": MATCH_HELD at MATCH_START; then TECH FOUL during the MATCH; YELLOW CARD added if REPEATED or longer than
# MOMENTARY.
ST += [
    st(f"st.g301-{_x}-{n}", "G301", f"ROBOTS and OPERATOR CONSOLES are prohibited from the following actions with "
       f"regards to interaction with ARENA elements. ... {_act}", "MUST_NOT", "thing.robot" if n == 1 else
       "thing.operator-console", _act, item=_x.upper(),
       demand=["SUPPORT"] if _x == "e" else ["EFFECT"] if _x == "f" else ["JUDGED"],
       object=["thing.arena"] + (["ach.arena-element-damaged"] if _x == "f" else []),
       conditions=[] if _x in "ef" else [("CONTACT", "interaction with ARENA elements")],
       exceptions=([("LEFT_OUT", "Items A-C exclude CARGO.")] if _x in "abc" else []) +
                  ([("LEFT_OUT", "Items A-E exclude RUNGS.")] if _x in "abcde" else []),
       consequence=cost_words("G301"), when=["MATCH_START", "period.auto", "period.teleop"],
       rows=[f"req.g301-{_x}-{'robot' if n == 1 else 'console'}"]
       + (["thing.operator-console", "pen.match-held"] if (_x, n) == ("a", 1) else [])
       + (["ach.arena-element-damaged"] if (_x, n) == ("f", 1) else []))
    for _x, _act, _kw in G301_ITEMS for n in (1, 2)
] + [
    st("st.g301-c-3", "G301", "attaching to (including the use of a vacuum or hook fastener to anchor to the FIELD carpet "
       "and excluding use of the DRIVER STATION hook-and-loop tape, plugging in to the provided power outlet, and plugging "
       "the provided Ethernet cable into the OPERATOR CONSOLE),", "IS", "req.g301-c-console", "excluding", item="C",
       object=["thing.ds-hook-and-loop:OWN", "thing.ds-power-outlet:OWN", "thing.ds-ethernet-cable:OWN"],
       rows=["req.g301-c-robot", "req.g301-c-console"]),
    st("st.g301-1", "G301", "Corrective action (such as eliminating sharp edges, removing the damaging MECHANISM, and/or "
       "re-inspection) may be required before the ROBOT will be allowed to compete in subsequent MATCHES.", "IS", "",
       "subsequent matches", scope="OUT_EVENT"),
    st("st.g301-2", "G301", "CARGO is expected to undergo a reasonable amount of wear and tear as they are handled by "
       "ROBOTS, such as scratching or marking. Gouging, popping, tearing off pieces, or routinely marking CARGO are "
       "violations of this rule.", "IS", "ach.arena-element-damaged", "damage", item="F",
       rows=["req.g301-f-robot", "ach.arena-element-damaged"]),
    st("st.glossary-operator-console-1", "Glossary: OPERATOR CONSOLE", GLOSSARY["OPERATOR CONSOLE"]["quote"], "IS",
       "thing.operator-console", "is", rows=["thing.operator-console"]),
]

# G302 LOWER EXITS are off limits
STRADDLING = state("ach.straddling-lower-exit", "straddling the LOWER EXIT", (G302,), Actor.ROBOT,
                   conditions=(touches(A, ROBOT, (LOWER_EXIT,)),))
G302_COSTS = (tier(give(TECH)), tier(give(YELLOW), if_any=(Trigger.CONTINUOUS, Trigger.REPEATED), combine=Combine.ADD))
REQ_G302_REACH = req("req.g302-reach", "LOWER EXITS are off limits: reach into", (G302,), ROBOT, Must.MUST_NOT,
                     demands=(in_zone(A, ROBOT, ZoneTest.PARTLY_IN, zone_lower_exit),),
                     allowance=(Allowance.MOMENTARY,), costs=G302_COSTS)
REQ_G302_STRADDLE = req("req.g302-straddle", "LOWER EXITS are off limits: straddle", (G302,), ROBOT, Must.MUST_NOT,
                        demands=(in_state(A, STRADDLING),), allowance=(Allowance.MOMENTARY,), costs=G302_COSTS)
# READING: G302 "reach into": any part of the robot in a LOWER EXIT's tunnel (PLACE); "straddle": a judged robot state
# (over the exit), its contact typed. "MOMENTARY ... are exceptions": allowance MOMENTARY on each.
ST += [
    st("st.g302-1", "G302", "ROBOTS may not reach into or straddle the LOWER EXIT.", "MUST_NOT", "thing.robot",
       "reach into", demand=["PLACE"], object=["zone.lower-exit"],
       exceptions=[("EXCUSED", "MOMENTARY reaching into")], consequence=cost_words("G302"),
       when=["period.auto", "period.teleop"], rows=["req.g302-reach"]),
    st("st.g302-2", "G302", "ROBOTS may not reach into or straddle the LOWER EXIT. MOMENTARY reaching into and/or "
       "MOMENTARY straddling of the LOWER EXIT are exceptions to this rule.", "MUST_NOT", "thing.robot", "straddle",
       demand=["STATE"], exceptions=[("EXCUSED", "MOMENTARY straddling")], consequence=cost_words("G302"),
       when=["period.auto", "period.teleop"], rows=["req.g302-straddle", "ach.straddling-lower-exit"]),
]
add_rows("st.glossary-control-1")

# ---- 7.4 CARGO
REQ_G401 = req("req.g401", "Keep CARGO in bounds", (G401,), ROBOT, Must.MUST_NOT,
               demands=(Causes(change=opponent(LEFT_FIELD), within=(), prevents=False),),
               costs=(tier(give(FOUL, Times.PER_ITEM)),))
# READING: G401 "eject opponent CARGO from the FIELD other than through the TERMINAL (either directly or by bouncing off a
# FIELD element or other ROBOT)": an effect (Causes, direct or not) on the piece state of 6.7, read from the other side.
ST += [
    st("st.g401-1", "G401", "ROBOTS may not eject opponent CARGO from the FIELD other than through the TERMINAL (either "
       "directly or by bouncing off a FIELD element or other ROBOT).", "MUST_NOT", "thing.robot", "eject",
       demand=["EFFECT"], object=["ach.cargo-left-field-not-via-terminal:OPPONENT"], consequence=cost_words("G401"),
       when=["period.auto", "period.teleop"], rows=["req.g401"]),
]
add_rows("st.6.7-1")

STRANDED = state("ach.cargo-stranded-on-hangar-or-hub", "CARGO stranded on top of a HANGAR or HUB", (G402,), Actor.PIECE,
                 involves=(CARGO,), conditions=(touches(A, CARGO, (any_copy(HANGAR), HUB), support=Support.SOME),))
REQ_G402_USE = req("req.g402-use", "CARGO: use as directed", (G402,), ROBOT, Must.MUST_NOT,
                   conditions=(touches(A, ROBOT, (any_copy(CARGO),)),), allowance=(Allowance.UNINTENDED,),
                   costs=(tier(give(TECH, Times.PER_ITEM)),))
REQ_G402_STRAND = req("req.g402-strand", "CARGO: do not strand opponent CARGO", (G402,), ROBOT, Must.MUST_NOT,
                      demands=(Causes(change=opponent(STRANDED), within=(), prevents=False),),
                      allowance=(Allowance.UNINTENDED,), costs=(tier(give(TECH, Times.PER_ITEM)),))
# READING: G402 two acts: "deliberately use CARGO in an attempt to ease or amplify the challenge associated with FIELD
# elements" (judged; the use needs the robot's contact with CARGO); "deliberately strand opponent CARGO on top of a
# HANGAR or HUB" (an effect: a piece state held up by a HANGAR or the HUB). "deliberately": UNINTENDED excused.
ST += [
    st("st.g402-1", "G402", "ROBOTS may neither deliberately use CARGO in an attempt to ease or amplify the challenge "
       "associated with FIELD elements", "MUST_NOT", "thing.robot", "use CARGO", demand=["JUDGED"],
       conditions=[("CONTACT", "use CARGO")], exceptions=[("EXCUSED", "deliberately")], consequence=cost_words("G402"),
       when=["period.auto", "period.teleop"], rows=["req.g402-use"]),
    st("st.g402-2", "G402", "nor deliberately strand opponent CARGO on top of a HANGAR or HUB.", "MUST_NOT",
       "thing.robot", "strand", demand=["EFFECT"], object=["ach.cargo-stranded-on-hangar-or-hub:OPPONENT"],
       exceptions=[("EXCUSED", "deliberately")], consequence=cost_words("G402"), when=["period.auto", "period.teleop"],
       rows=["req.g402-strand", "ach.cargo-stranded-on-hangar-or-hub"]),
    st("st.g402-3", "G402", rule_text("G402", "Examples include", "to clog/congest it."), "IS", "req.g402-use",
       "examples", rows=["req.g402-use"]),
]

# G403 2 CARGO max
OVER_TWO = state("ach.control-more-than-2-cargo", "CONTROL of more than 2 CARGO at a time", (G403,), Actor.ROBOT,
                 conditions=(Measured(subject=CONTROL, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,),
                                      least=Count(3), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED),))
OVER_TWO_LONG = state("ach.control-more-than-2-cargo-longer-than-momentary",
                      "greater-than-MOMENTARY CONTROL of more than 2 CARGO", (G403, S6_5), Actor.ROBOT,
                      conditions=(in_state(A, OVER_TWO), Measured(subject=OVER_TWO, measure=Measure.DURATION,
                                                                  basis=Basis.MEASURED, per=(Per.EACH_ROBOT,),
                                                                  least=Duration(3), most=Unbounded.UNBOUNDED,
                                                                  edges=Edges.BREAKS)), term=Blank.NOT_STATED)
FIVE = state("ach.control-5-cargo", "simultaneous CONTROL of 5 CARGO", (G403,), Actor.ROBOT,
             conditions=(Measured(subject=CONTROL, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,),
                                  least=Count(5), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED),))
FREQUENT = state("ach.control-more-than-2-cargo-frequently", "frequent CONTROL of 3 or more CARGO", (G403,),
                 Actor.ROBOT, conditions=(Measured(subject=OVER_TWO_LONG, measure=Measure.OCCURRENCES,
                                                   basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Count(4),
                                                   most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED),))
LIMIT_G403 = limit("limit.g403", "2 CARGO max", (G403,), any_copy(CONTROL), Measure.COUNT, most=Count(2),
                   per=(Per.EACH_ROBOT,), conditions=(in_state(A, OVER_TWO_LONG),),
                   costs=(tier(give(FOUL, Times.PER_ITEM_OVER_LIMIT)),
                          tier(give(YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.CONTINUOUS, in_state(A, FIVE),
                                                     in_state(A, FREQUENT)), combine=Combine.ADD)))
# READING: G403 "may not have greater-than-MOMENTARY CONTROL of more than 2 CARGO at a time, either directly or
# transitively": a COUNT of CONTROL (any color; "transitively" is CONTROL-A's via) most 2, binding only while the
# robot has held more than 2 for longer than MOMENTARY (a state with a Measured DURATION, `patterns longer than
# momentarily`): a momentary third CARGO costs nothing. "FOUL per additional CARGO": PER_ITEM_OVER_LIMIT. "If egregious,
# YELLOW CARD", the box's examples typed as alternatives of that one tier: CONTINUOUS control of 3 or more, simultaneous
# CONTROL of 5 (a state), "frequent ... more than 3 times in a MATCH" (a state counting the violations: OCCURRENCES
# of the over-2 state, at least 4).
ST += [
    st("st.g403-1", "G403", "ROBOTS may not have greater-than-MOMENTARY CONTROL of more than 2 CARGO at a time, either "
       "directly or transitively through other objects.", "MUST", "ach.control", "CONTROL", measure="COUNT",
       number=num(None, "2", "items"), object=["ach.control:ANY"],
       conditions=[("STATE", "greater-than-MOMENTARY CONTROL of more than 2 CARGO")], consequence=cost_words("G403"),
       when=["period.auto", "period.teleop"],
       rows=["limit.g403", "ach.control-more-than-2-cargo", "ach.control-more-than-2-cargo-longer-than-momentary"]),
    st("st.g403-2", "G403", "A ROBOT is in CONTROL of CARGO if: ... the CARGO is fully supported by the ROBOT, ... the "
       "CARGO travels across the FIELD such that when the ROBOT changes direction, the CARGO travels with the ROBOT, ... "
       "the ROBOT is holding CARGO against a FIELD element in attempt to guard or shield it, or ... the ROBOT is "
       "preventing a CARGO from leaving a LOWER EXIT.", "IS", "ach.control", "is in CONTROL", holds="WHILE",
       conditions=[("SUPPORT", "the CARGO is fully supported by the ROBOT", "A"),
                   ("STATE", "the CARGO travels with the ROBOT", "B"),
                   ("STATE", "holding CARGO against a FIELD element", "C"),
                   ("STATE", "preventing a CARGO from leaving a LOWER EXIT", "D")],
       rows=["ach.control", "ach.cargo-travels-with-robot", "ach.cargo-held-against-field-element",
             "ach.cargo-kept-in-lower-exit"]),
    st("st.g403-3", "G403", "Egregious examples include but are not limited to the following: ... simultaneous CONTROL of "
       "5 CARGO ... CONTINUOUS CONTROL of 3 or more CARGO ... frequent CONTROL of 3 or more CARGO (an approximate count "
       "for frequent in this context is if this rule is violated more than 3 times in a MATCH)", "IS", "limit.g403",
       "egregious", measure="COUNT", number=num("5", None, "items"),
       rows=["ach.control-5-cargo", "ach.control-more-than-2-cargo-frequently", "limit.g403"]),
]
add_rows("st.6.5-2", "ach.control-more-than-2-cargo-longer-than-momentary")

# G404 Don't hoard opposing CARGO
RESTRICTED = state("ach.cargo-access-restricted", "CARGO the ROBOT restricts access to", (G404,), Actor.PIECE,
                   involves=(CARGO,), term=Blank.NOT_STATED)
LIMIT_G404 = limit("limit.g404", "Don't hoard opposing CARGO", (G404,), opponent(RESTRICTED), Measure.COUNT,
                   most=Count(3), per=(Per.EACH_ROBOT,), when=(BEFORE_FINAL30,), conditions=(in_state(A, PIN, False),),
                   costs=(tier(give(FOUL)), tier(give(TECH, Every(interval=Duration(5))), combine=Combine.ADD)))
# READING: G404 "restrict access to more than 3 opposing ALLIANCE CARGO except during the final 30 seconds": a COUNT of
# a judged piece state (restricted by that robot), the opponent's CARGO, at most 3, in the MATCH before its final 30 s.
# The box "In a scenario where a ROBOT is PINNING (per G202), REFEREES are instructed to disregard this rule": the
# Limit binds only while the robot is not PINNING (condition).
ST += [
    st("st.g404-1", "G404", "A ROBOT may not restrict access to more than 3 opposing ALLIANCE CARGO except during the final "
       "30 seconds of the MATCH.", "MUST", "ach.cargo-access-restricted", "restrict access", measure="COUNT",
       number=num(None, "3", "items"), object=["ach.cargo-access-restricted:OPPONENT", "period.final-30"],
       exceptions=[("ELSEWHERE", "except during the final 30 seconds of the MATCH")], consequence=cost_words("G404"),
       when=["period.before-final-30"], rows=["limit.g404", "ach.cargo-access-restricted", "period.before-final-30"]),
    st("st.g404-2", "G404", "In a scenario where a ROBOT is PINNING (per G202), REFEREES are instructed to disregard this "
       "rule so they can focus on the PINNING.", "IS", "limit.g404", "disregard", conditions=[("STATE", "PINNING")],
       object=["ach.pin"], rows=["limit.g404"]),
    st("st.g404-3", "G404", "Examples of restricting access to CARGO includes, but are not limited to, ... holding 2 "
       "opposing ALLIANCE CARGO within your ROBOT and blocking an opponent from getting to 2 more opposing ALLIANCE CARGO "
       "cornered behind your ROBOT, or ... using HANGAR contact protection afforded per G208-A to prevent an opponent "
       "from legally reaching 4 opposing ALLIANCE CARGO cornered in the back of your HANGAR.", "IS",
       "ach.cargo-access-restricted", "examples", rows=["ach.cargo-access-restricted"]),
]

# G405 Don't catch CARGO
RELEASED = state("ach.cargo-released-by-upper-exit",
                 "CARGO released by an UPPER EXIT, not yet contacting anything besides that ROBOT or its CARGO",
                 (G405,), Actor.PIECE, involves=(CARGO,), begun_by=(touches(A, CARGO, (UPPER_EXIT,)),),
                 ended_by=(touches(A, CARGO, (), excludes=(UPPER_EXIT, ROBOT, any_copy(CONTROL))),))
# READING: G405 "CARGO released by an UPPER EXIT until and unless that CARGO contacts anything else besides that ROBOT or
# CARGO controlled by that ROBOT": a piece state begun on the UPPER EXIT, ended for good by contact with anything but
# that robot (bare) or CARGO it CONTROLS (`patterns until`).
CAUGHT = state("ach.released-cargo-controlled", "CARGO released by an UPPER EXIT, in that ROBOT'S CONTROL", (G405,),
               Actor.PIECE, involves=(CARGO,), conditions=(in_state(A, RELEASED), in_state(A, CONTROL)))
CAUGHT_LONG = state("ach.released-cargo-controlled-longer-than-momentary",
                    "greater-than-MOMENTARY CONTROL of CARGO released by an UPPER EXIT", (G405, S6_5), Actor.PIECE,
                    involves=(CARGO,), conditions=(in_state(A, CAUGHT), Measured(
                        subject=CAUGHT, measure=Measure.DURATION, basis=Basis.MEASURED, per=(Per.EACH_ITEM,),
                        least=Duration(3), most=Unbounded.UNBOUNDED, edges=Edges.BREAKS)))
SCORED_RELEASED = state("ach.released-cargo-scored", "scores a CARGO released by an UPPER EXIT", (G405,), Actor.ROBOT,
                        nature=Nature.EVENT, involves=(any_copy(RELEASED), HUB))
G405_COST = (tier(give(FOUL, Times.PER_ITEM_OVER_LIMIT)),)
LIMIT_G405_SCORE = limit("limit.g405-score", "Don't catch CARGO: score", (G405,), SCORED_RELEASED, Measure.OCCURRENCES,
                         most=Count(1), per=(Per.EACH_ROBOT,), when=(Stage.WHOLE_MATCH,), costs=G405_COST)
LIMIT_G405_CONTROL = limit("limit.g405-control", "Don't catch CARGO: CONTROL", (G405,), any_copy(CAUGHT_LONG),
                           Measure.OCCURRENCES, most=Count(1), per=(Per.EACH_ROBOT,), when=(Stage.WHOLE_MATCH,),
                           costs=G405_COST)
# READING: G405 "may not REPEATEDLY score or gain greater-than-MOMENTARY CONTROL of CARGO released by an UPPER EXIT":
# REPEATED is "more than once within a MATCH" (6.5): two Limits OCCURRENCES most 1 per robot over the MATCH, one per
# act. "FOUL per CARGO": read as a FOUL for each such CARGO past the first (PER_ITEM_OVER_LIMIT), since the first is
# not a violation; the other reading (a FOUL for every such CARGO once repeated, the first too) is not typed.
ST += [
    st("st.g405-1", "G405", "A ROBOT may not REPEATEDLY score ... CARGO released by an UPPER EXIT until and unless that "
       "CARGO contacts anything else besides that ROBOT or CARGO controlled by that ROBOT.", "MUST",
       "ach.released-cargo-scored", "score", measure="OCCURRENCES", number=num(None, "1", "items"),
       consequence=cost_words("G405"), when=["WHOLE_MATCH"],
       rows=["limit.g405-score", "ach.released-cargo-scored"]),
    st("st.g405-2", "G405", "A ROBOT may not REPEATEDLY score or gain greater-than-MOMENTARY CONTROL of CARGO released by "
       "an UPPER EXIT", "MUST", "ach.released-cargo-controlled-longer-than-momentary", "gain CONTROL",
       measure="OCCURRENCES", number=num(None, "1", "items"), consequence=cost_words("G405"), when=["WHOLE_MATCH"],
       rows=["limit.g405-control", "ach.released-cargo-controlled", "ach.released-cargo-controlled-longer-than-momentary"]),
    st("st.g405-3", "G405", "CARGO released by an UPPER EXIT until and unless that CARGO contacts anything else besides "
       "that ROBOT or CARGO controlled by that ROBOT.", "IS", "ach.cargo-released-by-upper-exit", "released",
       holds="WHILE", object=["thing.robot", "ach.control:ANY"],
       conditions=[("STARTS", "released by an UPPER EXIT"),
                   ("ENDS", "that CARGO contacts anything else besides that ROBOT or CARGO controlled by that ROBOT")],
       rows=["ach.cargo-released-by-upper-exit"]),
    st("st.g405-4", "G405", "It is important to design your ROBOT to mitigate the chance your ROBOT could inadvertently or "
       "unintentionally catch CARGO as it leaves an UPPER EXIT.", "IS", "", "advice", scope="OUT_NOT_A_RULE"),
]
add_rows("st.6.5-2", "ach.released-cargo-controlled-longer-than-momentary")

# =====================================================================================================================
# Pass 7. Section 8 GAME RULES: HUMANS (in-scope rules; the others are OUT_EVENT at their Sources)
# =====================================================================================================================
OTHER_MEMBER = thing("thing.other-team-member", "other team member (e.g. with a Media badge)", (H107, H108),
                     ThingKind.PERSON, ET, NS)
TEAM_MEMBERS = thing("thing.team-members", "team members", (H107, H108), ThingKind.GROUPING, ET, NS,
                     members=(COACH, DRIVER, HUMAN_PLAYER, TECHNICIAN, OTHER_MEMBER))
# READING: H107/H108 "Team members": every person of a team (a GROUPING of the DRIVE TEAM roles and the team's other
# members), so a rule on team members binds the DRIVERS too. OTHER_MEMBER is a role of its own (not a qualifier).
ACCESS_MEMBERS = thing("thing.team-members-with-restricted-access",
                       "team members granted access to restricted areas, except DRIVERS, HUMAN PLAYERS, COACHES",
                       (H107,), ThingKind.GROUPING, ET, NS, members=(TECHNICIAN, OTHER_MEMBER))
# READING: H107 "Team members (except DRIVERS, HUMAN PLAYERS, and COACHES) granted access to restricted areas ... (e.g.
# via TECHNICIAN button, event issued Media badges, etc.)": the members are the TECHNICIAN and the team's other members
# (media badges); the excepted roles are simply not members. Whether a member was granted access is the event's (its
# badges): the rule binds them during the MATCH.
SIGNALING_DEVICE = thing("thing.signaling-device", "signaling device", (H107, H303), ThingKind.TEAM_EQUIPMENT, ET, NS)
H107_COSTS = (tier(give(YELLOW)),)
REQ_H107_ASSIST = req("req.h107-assist", "Don't abuse ARENA access: assist", (H107,), ACCESS_MEMBERS, Must.MUST_NOT,
                      allowance=(Allowance.INCONSEQUENTIAL, Allowance.SAFETY), costs=H107_COSTS)
REQ_H107_SIGNAL = req("req.h107-signal", "Don't abuse ARENA access: signaling devices", (H107,), ACCESS_MEMBERS,
                      Must.MUST_NOT, conditions=(touches(A, ACCESS_MEMBERS, (own(SIGNALING_DEVICE),)),),
                      allowance=(Allowance.INCONSEQUENTIAL, Allowance.SAFETY), costs=H107_COSTS)
# READING: H107 "may not assist or use signaling devices during the MATCH": two acts officials judge (using a device
# needs holding it: the contact in conditions). "Exceptions ... for inconsequential infractions and in cases concerning
# safety": two excuses, each alone.
ST += [
    st("st.h107-1", "H107", "Team members (except DRIVERS, HUMAN PLAYERS, and COACHES) granted access to restricted areas "
       "in and around the ARENA (e.g. via TECHNICIAN button, event issued Media badges, etc.) may not assist or use "
       "signaling devices during the MATCH.", "MUST_NOT", "thing.team-members-with-restricted-access", "assist",
       demand=["JUDGED"], exceptions=[("EXCUSED", "Exceptions will be granted for inconsequential infractions and in "
                                                  "cases concerning safety.")],
       consequence=cost_words("H107"), when=["period.auto", "period.teleop"],
       rows=["req.h107-assist", "thing.team-members-with-restricted-access", "thing.other-team-member",
             "thing.team-members"]),
    st("st.h107-2", "H107", "may not assist or use signaling devices during the MATCH.", "MUST_NOT",
       "thing.team-members-with-restricted-access", "use signaling devices", demand=["JUDGED"],
       conditions=[("CONTACT", "use signaling devices")], consequence=cost_words("H107"),
       when=["period.auto", "period.teleop"], rows=["req.h107-signal", "thing.signaling-device"]),
    st("st.h107-3", "H107", "The TECHNICIAN’S role is to help the team prepare the ROBOT so it can perform at its full "
       "potential during a MATCH. ... Team members in open-access spectator seating areas are not considered to be in a "
       "restricted area and are not prevented from assisting or using signaling devices. See E102 for related details.",
       "IS", "", "who has access", scope="OUT_EVENT"),
]

# H108 team members and ARENA elements
H108_COSTS = (tier(give(VERBAL)), tier(give(YELLOW), if_any=(Trigger.LATER_OFFENSE,)))
ARENA_DEFORMED = state("ach.arena-element-deformed", "ARENA element deformed", (H108,), Actor.ELEMENT,
                       involves=(ARENA,))
CLIMBING_ARENA = state("ach.person-climbing-arena-element", "climbing on or inside an ARENA element", (H108,),
                       Actor.PERSON,
                       conditions=(touches(A, TEAM_MEMBERS, (ARENA,), support=Support.SOME),))
REQ_H108 = [
    req("req.h108-a", "climbing on or inside ARENA elements", (H108,), TEAM_MEMBERS, Must.MUST_NOT,
        demands=(in_state(A, CLIMBING_ARENA),), when=(Stage.ALWAYS,), costs=H108_COSTS),
    req("req.h108-b", "hanging from ARENA elements", (H108,), TEAM_MEMBERS, Must.MUST_NOT,
        demands=(touches(A, TEAM_MEMBERS, (ARENA,), support=Support.HANGING),), when=(Stage.ALWAYS,),
        costs=H108_COSTS),
    req("req.h108-c", "deforming ARENA elements", (H108,), TEAM_MEMBERS, Must.MUST_NOT,
        demands=(Causes(change=ARENA_DEFORMED, within=(), prevents=False),), when=(Stage.ALWAYS,), costs=H108_COSTS),
    req("req.h108-d", "damaging ARENA elements", (H108,), TEAM_MEMBERS, Must.MUST_NOT,
        demands=(Causes(change=ARENA_DAMAGED, within=(), prevents=False),), when=(Stage.ALWAYS,), costs=H108_COSTS),
]
# READING: H108 lettered acts, each forbidden: climbing on or inside (a judged person state: held up by an ARENA element,
# support SOME, so standing on the carpet... is the carpet an ARENA element? yes: the carpet is part of the FIELD, so
# the state is judged (officials tell climbing from standing); hanging from: support HANGING; deforming and damaging:
# effects. "Verbal warning. If subsequent violations at any point during the event, YELLOW CARD": the card replaces
# the warning on a LATER_OFFENSE. Section 8.1 rules hold at the event: Stage.ALWAYS.
ST += [
    st(f"st.h108-{x}-1", "H108", f"Team members are prohibited from the following actions with regards to interaction "
       f"with ARENA elements. ... {w}", "MUST_NOT", "thing.team-members", w.rstrip(",. and"), item=x.upper(),
       demand=[d], object=["thing.arena"], consequence=cost_words("H108"), when=["ALWAYS"],
       rows=[f"req.h108-{x}"] + extra + (["thing.other-team-member"] if x == "a" else []))
    for x, w, d, extra in (("a", "climbing on or inside,", "STATE", ["ach.person-climbing-arena-element"]),
                           ("b", "hanging from,", "SUPPORT", []),
                           ("c", "deforming, and", "EFFECT", ["ach.arena-element-deformed"]),
                           ("d", "damaging.", "EFFECT", []))
]
add_rows("st.h108-a-1", "pen.verbal-warning")

# H201 egregious or exceptional violations: a cost on every rule; the box's automatic cards
H201_CARDS = (tier(give(YELLOW), if_any=(Trigger.EGREGIOUS, Trigger.LATER_OFFENSE), combine=Combine.ADD, choice=True),
              tier(give(RED), if_any=(Trigger.EGREGIOUS, Trigger.LATER_OFFENSE), combine=Combine.ADD, choice=True))
COST_H201 = CostOnRules(id="cost.h201", label="Head REFEREE may assign a YELLOW or a RED CARD", sources=(H201,),
                        rules=(), consequences=H201_CARDS)
REQ_H201_ROBOT = req("req.h201-egregious-robot-actions", "egregious ROBOT actions beyond what is listed", (H201,), ROBOT,
                     Must.MUST_NOT, when=(Stage.MATCH_START, AUTO, TELEOP, Stage.AFTER_MATCH),
                     costs=(tier(give(YELLOW), choice=True), tier(give(RED), choice=True)))
LIMIT_H201_PIN = limit("limit.h201-pin", "PINNING in excess of 15 seconds", (H201,), PIN, Measure.DURATION,
                       most=Duration(15), costs=(tier(give(YELLOW), choice=True), tier(give(RED), choice=True)))
CLIMBING_HUB = state("ach.person-climbing-hub", "climbing on the HUB", (H201,), Actor.PERSON,
                     conditions=(touches(A, TEAM_MEMBERS, (HUB,), support=Support.SOME),))
REQ_H201_HUB = req("req.h201-climbing-hub", "climbing on the HUB", (H201,), TEAM_MEMBERS, Must.MUST_NOT,
                   demands=(in_state(A, CLIMBING_HUB),), when=(Stage.ALWAYS,),
                   costs=(tier(give(YELLOW), choice=True), tier(give(RED), choice=True)))
ASSESSMENT_WINDOW = Period(id="period.hangar-assessment", label="the 5-second scoring assessment period after a MATCH",
                           sources=(H201, S6_4), kind=PeriodKind.WINDOW, start=Instant(150), end=Instant(155),
                           control=Blank.NOT_APPLICABLE)
REQ_H201_EXPLOIT = req("req.h201-exploit-assessment", "exploiting the 5-second scoring assessment period", (H201,),
                       ROBOT, Must.MUST_NOT, when=(ASSESSMENT_WINDOW,),
                       costs=(tier(give(YELLOW), choice=True), tier(give(RED), choice=True)))
# READING: H201 "the Head REFEREE may assign a YELLOW or RED CARD for egregious ROBOT actions ... at any time" and
# "subsequent violations of any rule": one CostOnRules on every rule, one tier per card at the official's choice
# (EGREGIOUS or LATER_OFFENSE), added to each rule's own. "Egregious behavior beyond what is listed in the rules": for
# ROBOT actions a rule of its own (judged, no demand); team member behavior and event rules are conduct (OUT_EVENT).
# The box's automatic cards: d "PINNING in excess of 15 seconds" a further Limit on the PIN (a card at the referee's
# choice of colour); e "climbing on the HUB" (a person state held up by the HUB); f "exploiting the 5-second scoring
# assessment period after a MATCH" (judged, in that window). a-c point at H101, H103, H104 (OUT_EVENT).
ST += [
    st("st.h201-1", "H201", "Egregious behavior beyond what is listed in the rules or subsequent violations of any rule or "
       "procedure during the event is prohibited.", "MUST_NOT", "thing.robot", "egregious actions", demand=["JUDGED"],
       consequence=cost_words("H201"), when=["MATCH_START", "period.auto", "period.teleop", "AFTER_MATCH"],
       rows=["req.h201-egregious-robot-actions"]),
    st("st.h201-2", "H201", "In addition to rule violations explicitly listed in this manual and witnessed by a REFEREE, "
       "the Head REFEREE may assign a YELLOW or RED CARD for egregious ROBOT actions or team member behavior at any time "
       "during the event.", "IS", "cost.h201", "may assign", conditions=[("STATE", "egregious")],
       consequence=cost_words("H201"), rows=["cost.h201"]),
    st("st.h201-3", "H201", "This includes violations of the event rules found on the FIRST® Robotics Competition District "
       "& Regional Events page. ... Please see Section 11.2.1 YELLOW and RED CARDS for additional detail.", "IS", "",
       "event rules", scope="OUT_EVENT"),
    st("st.h201-4", "H201", "PINNING in excess of 15 seconds,", "MUST", "ach.pin", "PIN", measure="DURATION",
       number=num(None, "15", "s"), consequence=("STATED", "There are certain behaviors that automatically result in a "
                                                 "YELLOW or RED CARD"), when=["period.auto", "period.teleop"],
       rows=["limit.h201-pin"]),
    st("st.h201-5", "H201", "climbing on the HUB, and", "MUST_NOT", "thing.team-members", "climb", demand=["STATE"],
       object=["thing.hub"], when=["ALWAYS"], rows=["req.h201-climbing-hub", "ach.person-climbing-hub"]),
    st("st.h201-6", "H201", "exploiting the 5-second scoring assessment period after a MATCH to avoid rule violations (e.g. "
       "triggering an over-extension that enables HANGAR points or using a ROBOT’S residual energy to impact an opponent "
       "ROBOT on their HANGAR).", "MUST_NOT", "thing.robot", "exploit", demand=["JUDGED"],
       when=["period.hangar-assessment"], rows=["req.h201-exploit-assessment", "period.hangar-assessment"]),
    st("st.h201-7", "H201", "inappropriate behavior as outlined in the blue box of H101, ... jumping over the guardrail, "
       "... behaviors listed in the blue box in H103,", "IS", "", "conduct", scope="OUT_EVENT"),
    st("st.h201-8", "H201", "The intent of this rule is to provide the Head REFEREES the flexibility necessary to keep the "
       "event running smoothly ... The Head REFEREE may assign a YELLOW or RED CARD for a single instance of a rule "
       "violation such as the examples given in items a-e above, or for multiple instances of any single rule violation. "
       "Teams should be aware that any rule in this manual could escalate to a YELLOW or RED CARD. The Head REFEREE has "
       "final authority on all rules and violations at an event.", "IS", "cost.h201", "any rule could escalate",
       rows=["cost.h201"]),
]
add_rows("st.6.4-4", "period.hangar-assessment")

# H302 no tethering on the FIELD
ROBOT_TETHERED = state("ach.robot-tethered", "tethered to the ROBOT", (H302,), Actor.PERSON, involves=(own(ROBOT),))
REQ_H302 = req("req.h302", "Teams may not enable their ROBOTS on the FIELD", (H302,), TEAM_MEMBERS, Must.MUST_NOT,
               demands=(in_state(A, ROBOT_TETHERED),), when=(Stage.MATCH_START, AUTO, TELEOP, Stage.AFTER_MATCH),
               allowance=(Allowance.PERMITTED,), costs=(tier(give(YELLOW)),))
# READING: H302 "may not tether to the ROBOT while on the FIELD": tethering ("any wired or wireless connection used to
# electrically energize and/or control elements on the ROBOT", box) is a judged state of the team's people; "while on
# the FIELD": the stages the ROBOT is on the FIELD (placed, the MATCH, after it). "except in special circumstances ...
# and with the express permission from the FTA or a REFEREE": allowance PERMITTED (the circumstances in the quote).
ST += [
    st("st.h302-1", "H302", "Teams may not tether to the ROBOT while on the FIELD except in special circumstances (e.g. "
       "during TIMEOUTS, after Opening Ceremonies, before an immediate MATCH replay, etc.) and with the express "
       "permission from the FTA or a REFEREE.", "MUST_NOT", "thing.team-members", "tether", demand=["STATE"],
       exceptions=[("EXCUSED", "with the express permission from the FTA or a REFEREE")],
       consequence=cost_words("H302"), when=["MATCH_START", "period.auto", "period.teleop", "AFTER_MATCH"],
       rows=["req.h302", "ach.robot-tethered"]),
    st("st.h302-2", "H302", "Tethering includes any wired or wireless connection used to electrically energize and/or "
       "control elements on the ROBOT.", "IS", "ach.robot-tethered", "includes", rows=["ach.robot-tethered"]),
    st("st.h302-3", "H302", "Teams are encouraged to consider this rule when developing their ROBOTS. FMS will not enable "
       "ROBOTS after the conclusion of the MATCH. ... ROBOTS need to be safely transported off the FIELD and back to the "
       "pits after the MATCH", "IS", "", "background", scope="OUT_NOT_A_RULE"),
]

# H303 the only equipment DRIVE TEAMS may bring to the ARENA and use during a MATCH
EQUIPMENT = thing("thing.drive-team-equipment", "equipment brought to the ARENA and used by DRIVE TEAMS", (H303,),
                  ThingKind.TEAM_EQUIPMENT, ET, NS)
DECORATIVE = thing("thing.decorative-item", "decorative item", (H303,), ThingKind.TEAM_EQUIPMENT, ET, NS)
DISABILITY_GEAR = thing("thing.disability-equipment", "special clothing and/or equipment", (H303,),
                        ThingKind.TEAM_EQUIPMENT, ET, NS)
DEVICE = thing("thing.device", "device", (H303,), ThingKind.TEAM_EQUIPMENT, ET, NS)
PPE = thing("thing.ppe", "Personal Protective Equipment", (H303,), ThingKind.TEAM_EQUIPMENT, ET, NS)
POWER_SOURCE = thing("thing.equipment-power-source", "power source", (H303,), ThingKind.TEAM_EQUIPMENT, ET, NS,
                     part_of=(SIGNALING_DEVICE, PPE))
WIRELESS = thing("thing.equipment-wireless", "wireless electronic communication", (H303,), ThingKind.TEAM_EQUIPMENT, ET,
                 NS, part_of=(SIGNALING_DEVICE, DECORATIVE, DISABILITY_GEAR, DEVICE, PPE))


def eq_state(ident, label, of, conditions=()) -> Achievement:
    return state(ident, label, (H303,), Actor.PART, involves=(of,), conditions=conditions)


SIGNAL_NON_POWERED = eq_state("ach.signaling-device-non-powered", "non-powered signaling device", SIGNALING_DEVICE, (
    Measured(subject=POWER_SOURCE, measure=Measure.COUNT, basis=Basis.MEASURED, per=(SIGNALING_DEVICE,), least=Unbounded.UNBOUNDED,
             most=Count(0), edges=Edges.ALLOWED),))
PPE_NON_POWERED = eq_state("ach.ppe-non-powered", "non-powered Personal Protective Equipment", PPE, (
    Measured(subject=POWER_SOURCE, measure=Measure.COUNT, basis=Basis.MEASURED, per=(PPE,), least=Unbounded.UNBOUNDED, most=Count(0),
             edges=Edges.ALLOWED),))
DECORATIVE_REASONABLE = eq_state("ach.decorative-item-reasonable", "reasonable decorative item", DECORATIVE)
DISABILITY_REQUIRED = eq_state("ach.disability-equipment-required", "required due to a disability", DISABILITY_GEAR)
DEVICE_STRATEGY = eq_state("ach.device-solely-strategy", "device used solely for planning or tracking strategy", DEVICE)
DEVICE_RECORDING = eq_state("ach.device-solely-recording", "device used solely to record gameplay", DEVICE)
# READING: H303 B-G name kinds narrowed by a quality (`patterns quality`): "non-powered" is typed (no power source part:
# a Measured COUNT 0 per item); "reasonable", "required due to a disability", "used solely for planning or tracking
# strategy", "used solely to record gameplay" are qualities only officials can judge: judged part states, named on the
# allow-list (each with this reading line).
REQ_H303_LIST = req("req.h303", "You can't bring/use anything you want", (H303,), DRIVE_TEAM, Must.ONLY_THESE,
                    among=(EQUIPMENT,), involves=(own(CONSOLE), own(SIGNAL_NON_POWERED), own(DECORATIVE_REASONABLE),
                                                  own(DISABILITY_REQUIRED), own(DEVICE_STRATEGY), own(DEVICE_RECORDING),
                                                  own(PPE_NON_POWERED)),
                    when=(Stage.MATCH_START, AUTO, TELEOP),
                    costs=(tier(give(HELD), at=(Stage.MATCH_START,)), tier(give(YELLOW), at=MATCH)))
H303_COSTS = REQ_H303_LIST.consequences
ITEMS_B_TO_G = thing("thing.equipment-b-to-g", "items brought to the ARENA under allowances B-G", (H303,),
                     ThingKind.GROUPING, ET, NS, members=(SIGNALING_DEVICE, DECORATIVE, DISABILITY_GEAR, DEVICE, PPE))
ITEMS_B_TO_F = thing("thing.equipment-b-to-f", "items brought under allowances B-F", (H303,), ThingKind.GROUPING, ET, NS,
                     members=(SIGNALING_DEVICE, DECORATIVE, DISABILITY_GEAR, DEVICE))
ALL_EQUIPMENT = thing("thing.equipment-a-to-g", "equipment brought under allowances A-G", (H303,), ThingKind.GROUPING,
                      ET, NS, members=(CONSOLE, SIGNALING_DEVICE, DECORATIVE, DISABILITY_GEAR, DEVICE, PPE))
ALLIANCE_MEMBERS = thing("thing.alliance-members", "ALLIANCE members", (H303,), ThingKind.GROUPING, EA, NS,
                         members=(COACH, DRIVER, HUMAN_PLAYER, TECHNICIAN))
WIRELESS_ENABLED = state("ach.equipment-wireless-enabled", "enabled wireless electronic communication", (H303,),
                         Actor.PART, involves=(WIRELESS,))
STRATEGY_TO_ALLIANCE = eq_state("ach.device-planning-for-alliance",
                                "used to plan or track strategy to communicate it to other ALLIANCE members", DEVICE)
SIGNAL_TO_ROBOT = eq_state("ach.signaling-device-to-robot", "signaling device used to communicate with the ROBOT",
                           SIGNALING_DEVICE)
REQ_H303_EMPLOY = [
    req(f"req.h303-{x}", lab, (H303,), ALL_EQUIPMENT, Must.MUST_NOT, when=(Stage.MATCH_START, AUTO, TELEOP),
        costs=H303_COSTS)
    for x, lab in (("safety-hazard", "may not introduce a safety hazard"),
                   ("visibility", "may not block visibility for FIELD STAFF or audience members"),
                   ("remote-sensing", "may not jam or interfere with remote sensing of another team or the FIELD"))]
REQ_H303_I = req("req.h303-i", "do not connect or attach to the OPERATOR CONSOLE, FIELD, or ARENA", (H303,), ITEMS_B_TO_G,
                 Must.MUST_NOT, conditions=(touches(A, ITEMS_B_TO_G, (own(CONSOLE), ARENA)),),
                 when=(Stage.MATCH_START, AUTO, TELEOP), costs=H303_COSTS)
REQ_H303_II = req("req.h303-ii", "do not connect or attach to another ALLIANCE member", (H303,), ITEMS_B_TO_F,
                  Must.MUST_NOT, conditions=(touches(A, ITEMS_B_TO_F, (own(ALLIANCE_MEMBERS),)),),
                  when=(Stage.MATCH_START, AUTO, TELEOP), costs=H303_COSTS)
REQ_H303_III = req("req.h303-iii", "do not communicate with anything or anyone outside of the ARENA", (H303,),
                   ITEMS_B_TO_G, Must.MUST_NOT, when=(Stage.MATCH_START, AUTO, TELEOP), costs=H303_COSTS)
REQ_H303_IV = req("req.h303-iv", "do not communicate with the TECHNICIAN", (H303,), ITEMS_B_TO_G, Must.MUST_NOT,
                  involves=(any_copy(TECHNICIAN),), when=(Stage.MATCH_START, AUTO, TELEOP), costs=H303_COSTS)
LIMIT_H303_V = limit("limit.h303-v", "no enabled wireless electronic communication", (H303,), WIRELESS_ENABLED,
                     Measure.COUNT, most=Count(0), per=(Per.EACH_TEAM,), when=(Stage.MATCH_START, AUTO, TELEOP),
                     costs=H303_COSTS)
REQ_H303_VI = req("req.h303-vi", "do not in any way affect the outcome of a MATCH", (H303,), ITEMS_B_TO_G, Must.MUST_NOT,
                  excludes=(own(STRATEGY_TO_ALLIANCE), own(SIGNAL_TO_ROBOT)), when=(Stage.MATCH_START, AUTO, TELEOP),
                  costs=H303_COSTS)
# READING: H303 "Regardless of if equipment fits criteria below, it may not be employed in a way that breaks any other
# rules, introduces a safety hazard, blocks visibility ..., or jams or interferes with the remote sensing ...": three
# judged rules on all of A-G ("breaks any other rules" adds nothing: the other rules hold). I-VI bind items B-G (II:
# B-F, "other than items in category G"): I and II are judged acts through contact ("connect or attach"; "another"
# ALLIANCE member: the holder's own contact with the item is not attaching, the officials' to judge); III, IV, VI
# judged acts; V a forbidden part state (COUNT 0). VI's "other than by allowing the drive team to a. plan or track
# strategy ... or b. use items allowed per B to communicate with the ROBOT": those uses (item states) left out.
# "MATCH will not start until situation remedied. If discovered or used inappropriately during a MATCH, YELLOW CARD."
ST += [
    st("st.h303-1", "H303", "The only equipment that may be brought to the ARENA and used by DRIVE TEAMS during a MATCH is "
       "listed below.", "ONLY_THESE", "thing.drive-team", "bring and use", among=["thing.drive-team-equipment"],
       object=["thing.operator-console:OWN", "ach.signaling-device-non-powered:OWN", "ach.decorative-item-reasonable:OWN",
               "ach.disability-equipment-required:OWN", "ach.device-solely-strategy:OWN",
               "ach.device-solely-recording:OWN", "ach.ppe-non-powered:OWN"],
       consequence=cost_words("H303"), when=["MATCH_START", "period.auto", "period.teleop"],
       rows=["req.h303", "thing.drive-team-equipment"]),
] + [
    st(f"st.h303-{x.lower()}-1", "H303", q, "IS", sid, "allowed", item=x, rows=rws)
    for x, q, sid, rws in (
        ("A", "the OPERATOR CONSOLE,", "thing.operator-console", ["req.h303"]),
        ("B", "non-powered signaling devices,", "ach.signaling-device-non-powered",
         ["ach.signaling-device-non-powered", "thing.signaling-device", "thing.equipment-power-source"]),
        ("C", "reasonable decorative items,", "ach.decorative-item-reasonable",
         ["ach.decorative-item-reasonable", "thing.decorative-item"]),
        ("D", "special clothing and/or equipment required due to a disability,", "ach.disability-equipment-required",
         ["ach.disability-equipment-required", "thing.disability-equipment"]),
        ("E", "devices used solely for planning or tracking strategy,", "ach.device-solely-strategy",
         ["ach.device-solely-strategy", "thing.device"]),
        ("F", "devices used solely to record gameplay, and", "ach.device-solely-recording",
         ["ach.device-solely-recording"]),
        ("G", "non-powered Personal Protective Equipment (examples include, but aren’t limited to, gloves, eye protection, "
              "and hearing protection)", "ach.ppe-non-powered", ["ach.ppe-non-powered", "thing.ppe"]))
] + [
    st("st.h303-2", "H303", "Regardless of if equipment fits criteria below, it may not be employed in a way that breaks "
       "any other rules, introduces a safety hazard,", "MUST_NOT", "thing.equipment-a-to-g", "introduce a safety hazard",
       demand=["JUDGED"], consequence=cost_words("H303"), when=["MATCH_START", "period.auto", "period.teleop"],
       rows=["req.h303-safety-hazard", "thing.equipment-a-to-g"]),
    st("st.h303-3", "H303", "blocks visibility for FIELD STAFF or audience members,", "MUST_NOT", "thing.equipment-a-to-g",
       "block visibility", demand=["JUDGED"], consequence=cost_words("H303"),
       when=["MATCH_START", "period.auto", "period.teleop"], rows=["req.h303-visibility"]),
    st("st.h303-4", "H303", "or jams or interferes with the remote sensing capabilities of another team or the FIELD.",
       "MUST_NOT", "thing.equipment-a-to-g", "jam remote sensing", demand=["JUDGED"], consequence=cost_words("H303"),
       when=["MATCH_START", "period.auto", "period.teleop"], rows=["req.h303-remote-sensing"]),
    st("st.h303-i-1", "H303", "Items brought to the ARENA under allowances B-G must meet all following conditions: ... do "
       "not connect or attach to the OPERATOR CONSOLE, FIELD, or ARENA,", "MUST_NOT", "thing.equipment-b-to-g",
       "connect or attach", item="I", demand=["JUDGED"], conditions=[("CONTACT", "the OPERATOR CONSOLE, FIELD, or ARENA")],
       consequence=cost_words("H303"), when=["MATCH_START", "period.auto", "period.teleop"],
       rows=["req.h303-i", "thing.equipment-b-to-g"]),
    st("st.h303-ii-1", "H303", "do not connect or attach to another ALLIANCE member (other than items in category G),",
       "MUST_NOT", "thing.equipment-b-to-f", "connect or attach", item="II", demand=["JUDGED"],
       conditions=[("CONTACT", "another ALLIANCE member")], exceptions=[("LEFT_OUT", "other than items in category G")],
       consequence=cost_words("H303"), when=["MATCH_START", "period.auto", "period.teleop"],
       rows=["req.h303-ii", "thing.equipment-b-to-f", "thing.alliance-members"]),
    st("st.h303-iii-1", "H303", "do not communicate with anything or anyone outside of the ARENA,", "MUST_NOT",
       "thing.equipment-b-to-g", "communicate", item="III", demand=["JUDGED"], consequence=cost_words("H303"),
       when=["MATCH_START", "period.auto", "period.teleop"], rows=["req.h303-iii"]),
    st("st.h303-iv-1", "H303", "do not communicate with the TECHNICIAN,", "MUST_NOT", "thing.equipment-b-to-g",
       "communicate", item="IV", demand=["JUDGED"], object=["thing.technician:ANY"], consequence=cost_words("H303"),
       when=["MATCH_START", "period.auto", "period.teleop"], rows=["req.h303-iv"]),
    st("st.h303-v-1", "H303", "do not include any form of enabled wireless electronic communication, and", "MUST",
       "ach.equipment-wireless-enabled", "include", item="V", measure="COUNT", number=num(None, "0", "items"),
       consequence=cost_words("H303"), when=["MATCH_START", "period.auto", "period.teleop"],
       rows=["limit.h303-v", "ach.equipment-wireless-enabled", "thing.equipment-wireless"]),
    st("st.h303-vi-1", "H303", "do not in any way affect the outcome of a MATCH, other than by allowing the drive team to "
       "... plan or track strategy for the purposes of communication of that strategy to other ALLIANCE members or ... "
       "use items allowed per B to communicate with the ROBOT.", "MUST_NOT", "thing.equipment-b-to-g", "affect the outcome",
       item="VI", demand=["JUDGED"], exceptions=[("LEFT_OUT", "plan or track strategy ... use items allowed per B to "
                                                               "communicate with the ROBOT")],
       consequence=cost_words("H303"), when=["MATCH_START", "period.auto", "period.teleop"],
       rows=["req.h303-vi", "ach.device-planning-for-alliance", "ach.signaling-device-to-robot"]),
    st("st.h303-5", "H303", rule_text("H303", "Examples of equipment that may be considered a safety hazard",
                                      "Bluetooth communications, and Wi-Fi."), "IS", "req.h303-safety-hazard",
       "examples", rows=["req.h303-safety-hazard", "req.h303-remote-sensing"]),
]

# H307 the OPERATOR CONSOLE in the team's DRIVER STATION
# READING (amended, WP4): Glossary DRIVER STATION "1 of 3 assigned positions in an ALLIANCE WALL from where a DRIVE TEAM
# operates their ROBOT"; H307 "used in the DRIVER STATION": the place the term names, so the Zone carries the term
# (the Thing thing.driver-station keeps it too: a Zone and a Thing may share a term).
DS_ZONE = zone("zone.driver-station", "DRIVER STATION (where the team operates its ROBOT)",
               (H307, glossary("DRIVER STATION")), ET, Count(1), NS, NS, part_of=(ALLIANCE_AREA,),
               term="DRIVER STATION")
REQ_H307 = req("req.h307", "Plug in to/be in your DRIVER STATION", (H307,), CONSOLE, Must.MUST,
               demands=(in_zone(A, CONSOLE, ZoneTest.ENTIRELY_IN, own(DS_ZONE)),),
               when=(Stage.MATCH_START, AUTO, TELEOP),
               costs=(tier(give(HELD), at=(Stage.MATCH_START,)), tier(give(DISABLED), at=MATCH)))
# READING: H307 "must be used in the DRIVER STATION to which the team is assigned": the station as a place (a Zone each
# team has), the console entirely in it (`patterns of that team`). The box's "more than approximately half a DRIVER
# STATION width away ... is likely violating" is the officials' guide to that place's extent (in the quote).
ST += [
    st("st.h307-1", "H307", "The OPERATOR CONSOLE must be used in the DRIVER STATION to which the team is assigned, as "
       "indicated on the team sign.", "MUST", "thing.operator-console", "be used in", demand=["PLACE"],
       object=["zone.driver-station:OWN"], consequence=cost_words("H307"),
       when=["MATCH_START", "period.auto", "period.teleop"], rows=["req.h307", "zone.driver-station"]),
    st("st.h307-2", "H307", rule_text("H307", "An intent of this rule", "is likely violating this rule."), "IS",
       "zone.driver-station", "guideline", rows=["zone.driver-station"]),
]

# H308 Don't bang on the glass
REQ_H308 = req("req.h308", "Don't bang on the glass", (H308,), TEAM_MEMBERS, Must.MUST_NOT,
               conditions=(touches(A, TEAM_MEMBERS, (any_copy(DS_WINDOW),)),), when=(Stage.ALWAYS,),
               costs=(tier(give(VERBAL)), tier(give(YELLOW), if_any=(Trigger.LATER_MATCH,))))
# READING: H308 "strike or hit": acts only officials tell apart, through contact (`patterns grab`). "If subsequent
# violations in more than 1 MATCH, YELLOW CARD": LATER_MATCH, the card replacing the warning.
ST += [
    st("st.h308-1", "H308", "Team members may never strike or hit the DRIVER STATION plastic windows.", "MUST_NOT",
       "thing.team-members", "strike or hit", demand=["JUDGED"], conditions=[("CONTACT", "the DRIVER STATION plastic "
                                                                              "windows")],
       object=["thing.ds-window:ANY"], consequence=cost_words("H308"), when=["ALWAYS"], rows=["req.h308"]),
]

# H309 Know your ROBOT setup
H309_COSTS = (tier(give(HELD), at=(Stage.MATCH_START,)),
              tier(give(DISABLED), if_any=(Trigger.NOT_QUICK_FIX,), at=(Stage.MATCH_START,)))
TEAM_ITEM = thing("thing.team-provided-item", "team-provided item", (H309,), ThingKind.TEAM_EQUIPMENT, ET, NS)
ITEM_ON_FIELD = state("ach.team-item-left-on-field", "team-provided item left on the FIELD", (H309,), Actor.PART,
                      involves=(TEAM_ITEM,), conditions=(in_zone(A, TEAM_ITEM, ZoneTest.PARTLY_IN, ZONE_FIELD),))
LIMIT_H309_B = limit("limit.h309-b", "the ROBOT is the only team-provided item left on the FIELD", (H309,), ITEM_ON_FIELD,
                     Measure.COUNT, most=Count(0), per=(Per.EACH_TEAM,), when=(Stage.MATCH_START,), costs=H309_COSTS)
# READING: H309-B "the only team-provided item left on the FIELD by the DRIVE TEAM": items a team brings besides its
# ROBOT are TEAM_EQUIPMENT (the ROBOT is its own kind of Thing), so none of them may be on the FIELD: COUNT 0.
REQ_H309_D = req("req.h309-d", "fully contained in 1 of the ALLIANCE'S 2 TARMACS", (H309, S6_1_2), ROBOT, Must.MUST,
                 demands=(in_zone(A, ROBOT, ZoneTest.ENTIRELY_IN, own(TARMAC_1), own(TARMAC_2)),),
                 when=(Stage.MATCH_START,), costs=H309_COSTS)
LIMIT_H309_E = limit("limit.h309-e", "fully and solely supporting not more than 1 CARGO", (H309, S6_1_1),
                     any_copy(FULLY_SUPPORTED), Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,),
                     when=(Stage.MATCH_START,), costs=H309_COSTS)
# READING: H309-D the ROBOT fully contained in one of its two TARMACS (an InZone over both copies: either); 6.1.2 says
# the same of its BUMPERS (the TAXI states use that). H309-E "fully and solely supporting": the CARGO fully supported
# by that robot (support ALL: nothing else holds it up). H309-A ("in compliance with all ROBOT rules") and C (its
# STARTING CONFIGURATION, R102 and R104) put this rule's cost on the robot rules: one CostOnRules, written after them
# (Pass 8). "If fix is a quick remedy, the MATCH won't start ...; if it is not a quick remedy, ... DISABLED": the
# second replaces the first.
ST += [
    st("st.h309-a-1", "H309", "When placed on the FIELD for a MATCH, each ROBOT must be: ... in compliance with all ROBOT "
       "rules, i.e. has passed inspection (for exceptions regarding Practice MATCHES, see Section 10 Inspection & "
       "Eligibility Rules),", "IS", "cost.h309-robot-rules", "comply", item="A", consequence=cost_words("H309"),
       when=["MATCH_START"], rows=["cost.h309-robot-rules"]),
    st("st.h309-b-1", "H309", "the only team-provided item left on the FIELD by the DRIVE TEAM,", "MUST",
       "ach.team-item-left-on-field", "left on the FIELD", item="B", measure="COUNT", number=num(None, "0", "items"),
       consequence=cost_words("H309"), when=["MATCH_START"],
       rows=["limit.h309-b", "ach.team-item-left-on-field", "thing.team-provided-item"]),
    st("st.h309-c-1", "H309", "confined to its STARTING CONFIGURATION (reference R102 and R104),", "IS",
       "cost.h309-robot-rules", "confined", item="C", consequence=cost_words("H309"), when=["MATCH_START"],
       rows=["cost.h309-robot-rules"]),
    st("st.h309-d-1", "H309", "positioned such that it is fully contained in 1 of the ALLIANCE’S 2 TARMACS, and", "MUST",
       "thing.robot", "be contained", item="D", demand=["PLACE"], object=["zone.tarmac-1:OWN", "zone.tarmac-2:OWN"],
       consequence=cost_words("H309"), when=["MATCH_START"], rows=["req.h309-d"]),
    st("st.h309-e-1", "H309", "fully and solely supporting not more than 1 CARGO (as described in Section 6.1 Setup).",
       "MUST", "ach.cargo-fully-supported-by-robot", "support", item="E", measure="COUNT",
       number=num(None, "1", "items"), consequence=cost_words("H309"), when=["MATCH_START"], rows=["limit.h309-e"]),
    st("st.h309-1", "H309", "If it is not a quick remedy, the offending ROBOT will be DISABLED and, at the discretion of "
       "the Head REFEREE, must be re-inspected. ... If a ROBOT is BYPASSED prior to the start of the MATCH, the DRIVE TEAM "
       "may not remove the ROBOT from the FIELD without permission from the Head REFEREE or the FTA.", "IS", "",
       "re-inspection", scope="OUT_EVENT"),
]
add_rows("st.6.1.1-a-1", "limit.h309-e")
add_rows("st.6.1.2-1", "req.h309-d")

# H310 positions before the MATCH (and 6.1.3, which says the same)
def at_start(ident, label, who, z):
    return state(ident, label, (H310, S6_1_3), Actor.PERSON, conditions=(in_zone(A, who, ZoneTest.ENTIRELY_IN, z),))


HP_NEAR_TA = at_start("ach.hp-in-own-terminal-area", "HUMAN PLAYER in its TERMINAL AREA", HUMAN_PLAYER,
                      own(TERMINAL_AREA))
HP_FAR_TA = at_start("ach.hp-in-far-terminal-area", "HUMAN PLAYER in the TERMINAL AREA furthest from its ALLIANCE AREA",
                     HUMAN_PLAYER, opponent(TERMINAL_AREA))
H310_COSTS = (tier(give(HELD), at=(Stage.MATCH_START,)),)


def position(ident, label, who, z, conditions=()):
    return req(ident, label, (H310, S6_1_3), who, Must.MUST, demands=(in_zone(A, who, ZoneTest.ENTIRELY_IN, z),),
               conditions=conditions, when=(Stage.MATCH_START,), costs=H310_COSTS)


H310_ROWS = [
    position("req.h310-a", "DRIVERS inside their ALLIANCE AREA and behind the STARTING LINE", DRIVER, own(BEHIND_LINE)),
    position("req.h310-b", "COACHES inside their ALLIANCE AREA and behind the STARTING LINE", COACH, own(BEHIND_LINE)),
    limit("limit.h310-c-a-own", "1 HUMAN PLAYER per ALLIANCE in its TERMINAL AREA", (H310, S6_1_3), HP_NEAR_TA,
          Measure.COUNT, least=Count(1), most=Count(1), per=(Per.EACH_ALLIANCE,), when=(Stage.MATCH_START,),
          costs=H310_COSTS),
    limit("limit.h310-c-a-far", "1 HUMAN PLAYER per ALLIANCE in the furthest TERMINAL AREA", (H310, S6_1_3), HP_FAR_TA,
          Measure.COUNT, least=Count(1), most=Count(1), per=(Per.EACH_ALLIANCE,), when=(Stage.MATCH_START,),
          costs=H310_COSTS),
    position("req.h310-c-a-far-behind", "the HUMAN PLAYER in the furthest TERMINAL AREA behind the TERMINAL STARTING LINE",
             HUMAN_PLAYER, opponent(BEHIND_TERMINAL_LINE), conditions=(in_state(A, HP_FAR_TA),)),
    position("req.h310-c-b", "remaining HUMAN PLAYERS inside their ALLIANCE AREA and behind the STARTING LINE",
             HUMAN_PLAYER, own(BEHIND_LINE), conditions=(in_state(A, HP_NEAR_TA, False), in_state(A, HP_FAR_TA, False))),
    position("req.h310-d", "TECHNICIANS in the event-designated area near the FIELD", TECHNICIAN, own(TECH_AREA)),
]
# READING: H310-C-a "1 HUMAN PLAYER per ALLIANCE deployed to each TERMINAL AREA": per alliance, exactly 1 in its own
# (nearest) TERMINAL AREA and exactly 1 in the other (COUNT least 1 most 1 each); "the HUMAN PLAYER in the TERMINAL AREA
# furthest from their ALLIANCE AREA behind the TERMINAL STARTING LINE": that one in the far area's zone behind its line
# (the far area's is the opponent's copy). C-b: every other HUMAN PLAYER behind the STARTING LINE.
ST += [
    st("st.h310-a-1", "H310", "Prior to the start of the MATCH, DRIVE TEAM members must be positioned as follows: ... "
       "DRIVERS: inside their ALLIANCE AREA and behind the STARTING LINE,", "MUST", "thing.driver", "be positioned",
       item="A", demand=["PLACE"], object=["zone.behind-starting-line:OWN"], consequence=cost_words("H310"),
       when=["MATCH_START"], rows=["req.h310-a", "zone.behind-starting-line"]),
    st("st.h310-b-1", "H310", "COACHES: inside their ALLIANCE AREA and behind the STARTING LINE, and", "MUST", "thing.coach",
       "be positioned", item="B", demand=["PLACE"], object=["zone.behind-starting-line:OWN"],
       consequence=cost_words("H310"), when=["MATCH_START"], rows=["req.h310-b"]),
    st("st.h310-c-1", "H310", "1 HUMAN PLAYER per ALLIANCE deployed to each TERMINAL AREA,", "MUST",
       "ach.hp-in-own-terminal-area", "be deployed", item="C", measure="COUNT", number=num("1", "1", "items"),
       consequence=cost_words("H310"), when=["MATCH_START"],
       rows=["limit.h310-c-a-own", "limit.h310-c-a-far", "ach.hp-in-own-terminal-area", "ach.hp-in-far-terminal-area"]),
    st("st.h310-c-2", "H310", "and the HUMAN PLAYER in the TERMINAL AREA furthest from their ALLIANCE AREA behind the "
       "TERMINAL STARTING LINE,", "MUST", "thing.human-player", "be positioned", item="C", demand=["PLACE"],
       object=["zone.behind-terminal-starting-line:OPPONENT"],
       conditions=[("STATE", "the HUMAN PLAYER in the TERMINAL AREA furthest from their ALLIANCE AREA")],
       consequence=cost_words("H310"), when=["MATCH_START"],
       rows=["req.h310-c-a-far-behind", "zone.behind-terminal-starting-line"]),
    st("st.h310-c-3", "H310", "any remaining HUMAN PLAYERS: inside their ALLIANCE AREA and behind the STARTING LINE, and",
       "MUST", "thing.human-player", "be positioned", item="C", demand=["PLACE"], object=["zone.behind-starting-line:OWN"],
       conditions=[("STATE", "any remaining HUMAN PLAYERS")], consequence=cost_words("H310"), when=["MATCH_START"],
       rows=["req.h310-c-b"]),
    st("st.h310-d-1", "H310", "TECHNICIANS: in the event-designated area near the FIELD.", "MUST", "thing.technician",
       "be positioned", item="D", demand=["PLACE"], object=["zone.technician-area:OWN"], consequence=cost_words("H310"),
       when=["MATCH_START"], rows=["req.h310-d", "zone.technician-area"]),
    st("st.6.1.3-1", "6.1.3", "Humans stage for the MATCH as follows: ... exactly 1 HUMAN PLAYER per ALLIANCE stages in "
       "each TERMINAL AREA", "MUST", "ach.hp-in-own-terminal-area", "stage", measure="COUNT", number=num("1", "1", "items"),
       when=["MATCH_START"], rows=["limit.h310-c-a-own", "limit.h310-c-a-far", "ach.hp-in-own-terminal-area",
                                   "ach.hp-in-far-terminal-area"]),
    st("st.6.1.3-2", "6.1.3", "the HUMAN PLAYER in the TERMINAL AREA furthest from their ALLIANCE AREA stages behind the "
       "TERMINAL STARTING LINE,", "MUST", "thing.human-player", "stage", demand=["PLACE"],
       conditions=[("STATE", "the HUMAN PLAYER in the TERMINAL AREA furthest from their ALLIANCE AREA")],
       when=["MATCH_START"], rows=["req.h310-c-a-far-behind", "zone.behind-terminal-starting-line"]),
    st("st.6.1.3-3", "6.1.3", "DRIVERS, COACHES, and any additional HUMAN PLAYERS stage inside their ALLIANCE AREA and "
       "behind the STARTING LINE, and", "MUST", "thing.driver", "stage", demand=["PLACE"], when=["MATCH_START"],
       rows=["req.h310-a", "req.h310-b", "req.h310-c-b", "zone.behind-starting-line"]),
    st("st.6.1.3-4", "6.1.3", "TECHNICIANS stage in the event-designated area near the FIELD.", "MUST", "thing.technician",
       "stage", demand=["PLACE"], when=["MATCH_START"], rows=["req.h310-d", "zone.technician-area"]),
]

# H311 Leave the CARGO alone
ROUTE_TERMINAL_REMOVE = Route(id="route.cargo-out-of-terminal", label="HUMAN PLAYER removes CARGO from the TERMINAL",
                              sources=(H311,), pieces=(CARGO,), from_place=any_copy(TERMINAL),
                              to_place=any_copy(TERMINAL_AREA), through=(), moved_by=HUMAN_PLAYER,
                              during=(Stage.MATCH_START,), takes=NS)
REQ_H311 = req("req.h311", "Leave the CARGO alone", (H311,), HUMAN_PLAYER, Must.MUST_NOT,
               involves=(ROUTE_TERMINAL_REMOVE,), when=(Stage.MATCH_START,), costs=(tier(give(HELD)),))
ST += [
    st("st.h311-1", "H311", "Prior to the start of the MATCH, HUMAN PLAYERS may not remove the CARGO from the TERMINAL.",
       "MUST_NOT", "thing.human-player", "remove", demand=["JUDGED"], object=["thing.terminal:ANY"], consequence=cost_words("H311"),
       when=["MATCH_START"], rows=["req.h311", "route.cargo-out-of-terminal"]),
]

# H312 No CARGO shots after the MATCH
ROUTE_AFTER = Route(id="route.cargo-entered-after-match", label="DRIVE TEAM enters CARGO into the FIELD", sources=(H312,),
                    pieces=(CARGO,), from_place=OUTSIDE_FIELD, to_place=FIELD, through=(), moved_by=DRIVE_TEAM,
                    during=(AFTER10,), takes=NS)
REQ_H312 = req("req.h312", "No CARGO shots after the MATCH", (H312,), DRIVE_TEAM, Must.MUST_NOT, involves=(ROUTE_AFTER,),
               when=(AFTER10,),
               costs=(tier(give(FOUL)), tier(Cancel(achievements=(SCORED_LOWER, SCORED_UPPER),
                                                    whom=Whom.VIOLATING_ALLIANCE, which=CancelScope.RESULTING),
                                             combine=Combine.ADD)))
# READING: H312 "After the end of the MATCH (i.e. when the timer displays 0 seconds following TELEOP) and for the
# following 10 seconds": a WINDOW 150-160 s. "any CARGO scored as a result ... is negated": Cancel of the CARGO scored
# that the violation produced (RESULTING), for the violating ALLIANCE.
ST += [
    st("st.h312-1", "H312", "After the end of the MATCH (i.e. when the timer displays 0 seconds following TELEOP) and for "
       "the following 10 seconds, DRIVE TEAMS may not enter CARGO into the FIELD.", "MUST_NOT", "thing.drive-team",
       "enter CARGO", demand=["JUDGED"], object=["thing.field"], consequence=cost_words("H312"), when=["period.after-match-10s"],
       rows=["req.h312", "route.cargo-entered-after-match", "period.after-match-10s"]),
]

# ---- 8.4 During the MATCH: AUTO
STAGED_BEHIND_LINE = state("ach.staged-behind-starting-line", "staged behind the STARTING LINE", (H401,), Actor.PERSON,
                           conditions=(in_zone(A, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, own(BEHIND_LINE)),),
                           decided_at=Instant(0))
STAGED_BEHIND_TLINE = state("ach.staged-behind-terminal-starting-line", "staged behind a TERMINAL STARTING LINE",
                            (H401,), Actor.PERSON,
                            conditions=(in_zone(A, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, opponent(BEHIND_TERMINAL_LINE)),),
                            decided_at=Instant(0))
H401_ROWS = [
    req(f"req.h401-{x}", lab, (H401,), DRIVE_TEAM, Must.MUST_NOT,
        demands=(touches(A, DRIVE_TEAM, (), within=(z,)),), conditions=(in_state(A, s_),), when=(AUTO,),
        allowance=(Allowance.SAFETY, Allowance.PERMITTED), costs=(tier(give(FOUL, Times.PER_ITEM)),))
    for x, lab, s_, z in (("starting-line", "Behind the lines: STARTING LINE", STAGED_BEHIND_LINE,
                           own(IN_FRONT_OF_LINE)),
                          ("terminal-starting-line", "Behind the lines: TERMINAL STARTING LINE", STAGED_BEHIND_TLINE,
                           opponent(IN_FRONT_OF_TERMINAL_LINE)))]
# READING: H401 "DRIVE TEAM members staged behind a STARTING LINE or TERMINAL STARTING LINE": states fixed at the start
# (decided_at 0) per line; the TERMINAL STARTING LINE is in the TERMINAL AREA furthest from the alliance (H310: the
# opponent's copy). "may not contact anything in front of those lines": contact within the zone in front of that line.
# "unless for personal or equipment safety or granted permission by a Head REFEREE or FTA": SAFETY, PERMITTED. "FOUL
# per item contacted": PER_ITEM. The box (pointing across without contact is no violation) agrees with a contact demand.
ST += [
    st("st.h401-1", "H401", "During AUTO, DRIVE TEAM members staged behind a STARTING LINE or TERMINAL STARTING LINE may not "
       "contact anything in front of those lines, unless for personal or equipment safety or granted permission by a Head "
       "REFEREE or FTA.", "MUST_NOT", "thing.drive-team", "contact", demand=["CONTACT"],
       object=["zone.in-front-of-starting-line:OWN", "zone.in-front-of-terminal-starting-line:OPPONENT",
               "zone.behind-starting-line:OWN", "zone.behind-terminal-starting-line:OPPONENT"],
       conditions=[("STATE", "staged behind a STARTING LINE or TERMINAL STARTING LINE")],
       exceptions=[("EXCUSED", "for personal or equipment safety or granted permission by a Head REFEREE or FTA")],
       consequence=cost_words("H401"), when=["period.auto"],
       rows=["req.h401-starting-line", "req.h401-terminal-starting-line", "ach.staged-behind-starting-line",
             "ach.staged-behind-terminal-starting-line", "zone.in-front-of-starting-line",
             "zone.in-front-of-terminal-starting-line"]),
    st("st.h401-2", "H401", rule_text("H401", "Pointing, gesturing", "return it to the shelf."), "IS",
       "req.h401-starting-line", "examples", rows=["req.h401-starting-line"]),
]

CONTROL_DEVICE = thing("thing.control-device", "control device", (H402,), ThingKind.TEAM_EQUIPMENT, ET, NS)
DEVICE_CONNECTED = state("ach.control-device-connected", "connected to the OPERATOR CONSOLE", (H402,), Actor.PART,
                         involves=(CONTROL_DEVICE, own(CONSOLE)))
DEVICE_HELD_CONNECTED = state("ach.control-device-worn-or-held-connected",
                              "control device worn or held by a HUMAN PLAYER or DRIVER, connected", (H402,), Actor.PART,
                              involves=(CONTROL_DEVICE,),
                              conditions=(touches(A, CONTROL_DEVICE, (own(DRIVER), own(HUMAN_PLAYER))),
                                          in_state(A, DEVICE_CONNECTED)))
LIMIT_H402 = limit("limit.h402", "Disconnect or set down controllers", (H402,), DEVICE_HELD_CONNECTED, Measure.COUNT,
                   most=Count(0), per=(Per.EACH_TEAM,), when=(Stage.MATCH_START,), costs=(tier(give(HELD)),))
# READING: H402 "any control devices worn or held by HUMAN PLAYERS and/or DRIVERS must be disconnected from the OPERATOR
# CONSOLE" "prior to the start of the MATCH": a part state (worn or held: its contact with those roles; connected, wired
# or not: a judged state) that may not hold at MATCH_START (COUNT 0). The box: any device connected to the console is
# a control device.
ST += [
    st("st.h402-1", "H402", "Prior to the start of the MATCH, any control devices worn or held by HUMAN PLAYERS and/or "
       "DRIVERS must be disconnected from the OPERATOR CONSOLE.", "MUST", "ach.control-device-worn-or-held-connected",
       "be disconnected", measure="COUNT", number=num(None, "0", "items"), consequence=cost_words("H402"),
       when=["MATCH_START"], rows=["limit.h402", "thing.control-device", "ach.control-device-connected",
                                   "ach.control-device-worn-or-held-connected"]),
    st("st.h402-2", "H402", "For the purposes of FIRST Robotics Competition, any device connected to the OPERATOR CONSOLE "
       "is considered a control device because REFEREES are not expected to differentiate between devices that can or "
       "cannot control the ROBOT.", "IS", "thing.control-device", "is", rows=["thing.control-device"]),
]

PRESSING_ESTOP = state("ach.pressing-e-stop", "pressing an E-Stop", (H403,), Actor.PERSON,
                       conditions=(touches(A, DRIVE_TEAM, (own(DS_ESTOP),)),))
HP_FEEDING = state("ach.hp-feeding-own-robot", "HUMAN PLAYER feeding CARGO to their ROBOT", (H403,), Actor.PERSON,
                   conditions=(touches(A, HUMAN_PLAYER, (own(CARGO),)),))
REQ_H403 = req("req.h403", "Let the ROBOT do its thing", (H403,), DRIVE_TEAM, Must.MUST_NOT,
               involves=(any_copy(ROBOT), any_copy(CONSOLE)), when=(AUTO,),
               conditions=(in_state(A, PRESSING_ESTOP, False), in_state(A, HP_FEEDING, False)),
               allowance=(Allowance.SAFETY,), costs=(tier(give(FOUL), give(YELLOW)),))
# READING: H403 "directly or indirectly interact with ROBOTS or OPERATOR CONSOLES": an act officials judge (no demand),
# any robot or console. "unless for personal safety, OPERATOR CONSOLE safety": SAFETY; "or pressing an E-Stop" and "A
# HUMAN PLAYER feeding CARGO to their ROBOT is an exception": situations of the one tested, states held False
# (`patterns exception`); pressing needs contact with its station's E-Stop, feeding the HUMAN PLAYER's contact with
# its CARGO (the feeding itself the officials').
ST += [
    st("st.h403-1", "H403", "During AUTO, DRIVE TEAMS may not directly or indirectly interact with ROBOTS or OPERATOR "
       "CONSOLES unless for personal safety, OPERATOR CONSOLE safety, or pressing an E-Stop.", "MUST_NOT",
       "thing.drive-team", "interact", demand=["JUDGED"], object=["thing.robot:ANY", "thing.operator-console:ANY"],
       exceptions=[("EXCUSED", "for personal safety, OPERATOR CONSOLE safety"),
                   ("ELSEWHERE", "pressing an E-Stop")],
       consequence=cost_words("H403"), when=["period.auto"], rows=["req.h403", "ach.pressing-e-stop"]),
    st("st.h403-2", "H403", "A HUMAN PLAYER feeding CARGO to their ROBOT is an exception to this rule.", "IS",
       "ach.hp-feeding-own-robot", "exception", rows=["ach.hp-feeding-own-robot", "req.h403"]),
]

FEED_AUTO = Route(id="route.auto-feed", label="HUMAN PLAYER in a TERMINAL AREA introduces CARGO", sources=(H404,),
                  pieces=(CARGO,), from_place=any_copy(TERMINAL_AREA), to_place=FIELD, through=(),
                  moved_by=HUMAN_PLAYER, during=(AUTO,), takes=NS)
REQ_H404 = req("req.h404", "AUTO CARGO delivery", (H404,), DRIVE_TEAM, Must.ONLY_THESE, among=(CARGO,),
               involves=(FEED_AUTO,), when=(AUTO,), costs=(tier(give(FOUL, Times.PER_ITEM)),))
# READING: H404 "During AUTO, CARGO may only be introduced to the FIELD by a HUMAN PLAYER in a TERMINAL AREA": an
# allow-list of the DRIVE TEAM's Routes for CARGO (among the CARGO Piece), the one Route from either TERMINAL AREA.
ST += [
    st("st.h404-1", "H404", "During AUTO, CARGO may only be introduced to the FIELD by a HUMAN PLAYER in a TERMINAL AREA.",
       "ONLY_THESE", "thing.drive-team", "introduce", among=["piece.cargo"], object=["route.auto-feed"],
       consequence=cost_words("H404"), when=["period.auto"], rows=["req.h404", "route.auto-feed"]),
]

# ---- 8.5 During the MATCH
REQ_H501 = req("req.h501", "COACHES and other teams: hands off the controls", (H501,), ROBOT, Must.ONLY_THESE,
               involves=(own(DRIVER), own(HUMAN_PLAYER)), costs=(tier(give(DISABLED)),))
# READING: H501 "A ROBOT shall be operated only by the DRIVERS and/or HUMAN PLAYERS of that team": an allow-list of who
# may act (among empty), the team's own roles (Copy OWN of EACH_TEAM rows: its team's).
ST += [
    st("st.h501-1", "H501", "A ROBOT shall be operated only by the DRIVERS and/or HUMAN PLAYERS of that team.",
       "ONLY_THESE", "thing.robot", "be operated", object=["thing.driver:OWN", "thing.human-player:OWN"],
       consequence=cost_words("H501"), when=["period.auto", "period.teleop"], rows=["req.h501"]),
    st("st.h501-2", "H501", "Exceptions may be made before a MATCH for major conflicts, e.g. religious holidays, major "
       "testing, transportations issues, etc.", "IS", "", "event", scope="OUT_EVENT"),
]

DCH = thing("thing.drivers-coaches-human-players", "DRIVERS, COACHES, and HUMAN PLAYERS", (H502,), ThingKind.GROUPING,
            ET, NS, members=(DRIVER, COACH, HUMAN_PLAYER))
H502_ALLOW = (Allowance.SAFETY, Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL)))
H502_STATES, H502_ROWS = [], []
for _x, _lab, _z in (("alliance-area", "ALLIANCE AREA", own(ALLIANCE_AREA)),
                     ("own-terminal-area", "its TERMINAL AREA", own(TERMINAL_AREA)),
                     ("far-terminal-area", "the furthest TERMINAL AREA", opponent(TERMINAL_AREA))):
    _s = state(f"ach.started-in-{_x}", f"started the MATCH in {_lab}", (H502,), Actor.PERSON,
               conditions=(in_zone(A, DCH, ZoneTest.ENTIRELY_IN, _z),), decided_at=Instant(0))
    H502_STATES.append(_s)
    H502_ROWS.append(req(f"req.h502-{_x}", f"No wandering: started in {_lab}", (H502,), DCH, Must.MUST_NOT,
                         demands=(touches(A, DCH, (), excludes=(_z,)),), conditions=(in_state(A, _s),),
                         allowance=H502_ALLOW, costs=(tier(give(FOUL)),)))
H502_ROWS.append(req("req.h502-technician", "No wandering: TECHNICIANS", (H502,), TECHNICIAN, Must.MUST_NOT,
                     demands=(touches(A, TECHNICIAN, (), excludes=(own(TECH_AREA),)),), allowance=H502_ALLOW,
                     costs=(tier(give(FOUL)),)))
# READING: H502 "the area in which they started the MATCH (i.e. the ALLIANCE AREA or the TERMINAL AREA)": a state per
# area fixed at the start (decided_at 0), one rule per area (`patterns started`); a HUMAN PLAYER may start in either
# TERMINAL AREA (its own or the furthest, the opponent's copy). "Exceptions are granted in cases concerning safety and
# for actions that are inadvertent, MOMENTARY, and inconsequential": SAFETY, or one Excuse of the three qualities.
ST += [
    st("st.h502-1", "H502", "DRIVERS, COACHES, and HUMAN PLAYERS may not contact anything outside the area in which they "
       "started the MATCH (i.e. the ALLIANCE AREA or the TERMINAL AREA).", "MUST_NOT",
       "thing.drivers-coaches-human-players", "contact", demand=["CONTACT"],
       object=["zone.alliance-area:OWN", "zone.terminal-area:OWN", "zone.terminal-area:OPPONENT"],
       conditions=[("STATE", "the area in which they started the MATCH")],
       exceptions=[("EXCUSED", "Exceptions are granted in cases concerning safety and for actions that are inadvertent, "
                               "MOMENTARY, and inconsequential.")],
       consequence=cost_words("H502"), when=["period.auto", "period.teleop"],
       rows=[r.id for r in H502_ROWS[:3]] + [s_.id for s_ in H502_STATES] + ["thing.drivers-coaches-human-players"]),
    st("st.h502-2", "H502", "TECHNICIANS may not contact anything outside their designated area.", "MUST_NOT",
       "thing.technician", "contact", demand=["CONTACT"], object=["zone.technician-area:OWN"],
       consequence=cost_words("H502"), when=["period.auto", "period.teleop"], rows=["req.h502-technician"]),
]

REQ_H503 = req("req.h503", "COACHES, CARGO is off limits", (H503,), COACH, Must.MUST_NOT,
               demands=(touches(A, COACH, (any_copy(CARGO),)),), allowance=(Allowance.SAFETY,),
               costs=(tier(give(FOUL, Times.PER_ITEM)),))
ST += [
    st("st.h503-1", "H503", "COACHES may not touch CARGO, unless for safety purposes.", "MUST_NOT", "thing.coach", "touch",
       demand=["CONTACT"], object=["piece.cargo:ANY"], exceptions=[("EXCUSED", "unless for safety purposes")],
       consequence=cost_words("H503"), when=["period.auto", "period.teleop"], rows=["req.h503"]),
]

FEED_TELEOP = Route(id="route.teleop-feed", label="HUMAN PLAYER introduces CARGO through the GUARD", sources=(H504,),
                    pieces=(CARGO,), from_place=any_copy(TERMINAL_AREA), to_place=FIELD, through=(any_copy(GUARD),),
                    moved_by=HUMAN_PLAYER, during=(TELEOP,), takes=NS)
REQ_H504 = req("req.h504", "TELEOP CARGO delivery", (H504,), DRIVE_TEAM, Must.ONLY_THESE, among=(CARGO,),
               involves=(FEED_TELEOP,), when=(TELEOP,), costs=(tier(give(FOUL, Times.PER_ITEM)),))
# READING: H504 "During TELEOP, CARGO may only be introduced to the FIELD A. by a HUMAN PLAYER and B. through the GUARD":
# one Route with both (from either TERMINAL AREA, through either GUARD: a HUMAN PLAYER may stand at either TERMINAL).
ST += [
    st("st.h504-1", "H504", "During TELEOP, CARGO may only be introduced to the FIELD ... by a HUMAN PLAYER and ... "
       "through the GUARD.", "ONLY_THESE", "thing.drive-team", "introduce", among=["piece.cargo"],
       object=["route.teleop-feed"], consequence=cost_words("H504"), when=["period.teleop"],
       rows=["req.h504", "route.teleop-feed"]),
]

REQ_H505 = req("req.h505", "Opponent CARGO is off limits", (H505,), HUMAN_PLAYER, Must.MUST_NOT,
               demands=(touches(A, HUMAN_PLAYER, (opponent(CARGO),)),),
               allowance=(Excuse(all_of=(Allowance.INCONSEQUENTIAL, Allowance.MOMENTARY)), Allowance.HELPFUL),
               costs=(tier(give(FOUL, Times.PER_ITEM)),))
# READING: H505 "Inconsequential and MOMENTARY contact, and/or contact that ... is intended to be helpful, are
# exceptions": one Excuse of both qualities, or HELPFUL alone. The box's example (shifting an opponent CARGO out of the
# way in the TERMINAL to retrieve your own) is inconsequential touching; the rule text's "and MOMENTARY" governs.
ST += [
    st("st.h505-1", "H505", "During a MATCH, HUMAN PLAYERS may not contact opponent CARGO.", "MUST_NOT",
       "thing.human-player", "contact", demand=["CONTACT"], object=["piece.cargo:OPPONENT"],
       exceptions=[("EXCUSED", "Inconsequential and MOMENTARY contact, and/or contact that, as perceived by a REFEREE, is "
                               "intended to be helpful, are exceptions to this rule.")],
       consequence=cost_words("H505"), when=["period.auto", "period.teleop"], rows=["req.h505"]),
    st("st.h505-2", "H505", "Inconsequential touching, such as shifting an opponent CARGO out of the way within the "
       "TERMINAL to retrieve your own, is not a violation of this rule.", "IS", "req.h505", "example",
       rows=["req.h505"]),
]

DELIVER_TO_OPP = Route(id="route.cargo-to-opponent-robot", label="HUMAN PLAYER delivers CARGO to an opponent ROBOT",
                       sources=(H506,), pieces=(CARGO,), from_place=any_copy(TERMINAL_AREA), to_place=opponent(ROBOT),
                       through=(), moved_by=HUMAN_PLAYER, during=MATCH, takes=NS)
REQ_H506 = req("req.h506", "Only feed your ALLIANCE ROBOTS", (H506,), HUMAN_PLAYER, Must.MUST_NOT,
               involves=(DELIVER_TO_OPP,), costs=(tier(give(FOUL, Times.PER_ITEM)),))
ST += [
    st("st.h506-1", "H506", "HUMAN PLAYERS may not deliver their CARGO to opponent ROBOTS.", "MUST_NOT",
       "thing.human-player", "deliver", demand=["JUDGED"], object=["thing.robot:OPPONENT"],
       consequence=cost_words("H506"), when=["period.auto", "period.teleop"],
       rows=["req.h506", "route.cargo-to-opponent-robot"]),
]

LIMIT_H507 = limit("limit.h507", "DRIVE TEAMS, watch your reach", (H507,), DRIVE_TEAM, Measure.EXTENSION,
                   most=Length(0), reference=any_copy(PURPLE_PLANE), costs=(tier(give(FOUL)),))
# READING: H507 "may not reach beyond the PURPLE PLANE": the same PLANE G109 binds from the FIELD side, here from the
# TERMINAL AREA side (`patterns boundary plane`), any TERMINAL's plane.
ST += [
    st("st.h507-1", "H507", "DRIVE TEAM members may not reach beyond the PURPLE PLANE.", "MUST", "thing.drive-team",
       "reach", measure="EXTENSION", number=num(None, "0", "in"), object=["zone.purple-plane:ANY"],
       consequence=cost_words("H507"), when=["period.auto", "period.teleop"], rows=["limit.h507"]),
]

# =====================================================================================================================
# Pass 7. Section 9 ROBOT CONSTRUCTION RULES
# =====================================================================================================================
INSP = (Stage.INSPECTION,)
IJ = Judge.INSPECTORS
COMPONENT = part("thing.component", "COMPONENT", (S9, glossary("COMPONENT")), part_of=(ROBOT, CONSOLE))
MECHANISM = part("thing.mechanism", "MECHANISM", (S9, glossary("MECHANISM")), part_of=(ROBOT, CONSOLE))
SOFTWARE = part("thing.robot-software", "ROBOT software", (R301, R303), part_of=(ROBOT,))
ROBOT_ITEMS = thing("thing.robot-items", "COMPONENT, MECHANISM or software", (R301, R302), ThingKind.GROUPING, ER, NS,
                    members=(COMPONENT, MECHANISM, SOFTWARE))
COTS = state("ach.item-cots", "COTS item", (S9, glossary("COTS"), glossary("VENDOR")), Actor.PART, involves=(ROBOT_ITEMS,), judged=IJ)
FABRICATED = state("ach.item-fabricated", "FABRICATED ITEM", (S9, glossary("FABRICATED ITEM")), Actor.PART,
                   involves=(ROBOT_ITEMS,), judged=IJ)
KOP_ITEM = state("ach.item-kop", "KOP item", (S9, glossary("KOP")), Actor.PART, involves=(ROBOT_ITEMS,), judged=IJ)
# READING: section 9's COTS ("a standard ... part commonly available from a VENDOR ..., in an unaltered, unmodified
# state"), VENDOR (criteria A-E) and FABRICATED ITEM ("altered, built, ... into the final form") are qualities of one
# copy of an item that inspectors judge: judged part states, used by R301-R303.
ST += [
    st("st.9-3", "9", "The rules listed below explicitly address legal parts and materials and how those parts and "
       "materials may be used on a RAPID REACT ROBOT. ... There are many reasons for the structure of the rules ... "
       "Another intent of these rules is to have all energy sources and active actuation systems on the ROBOT ... drawn "
       "from a well-defined set of options. ... Teams should acknowledge the support provided by the corporate sponsors "
       "... FIRST Robotics Competition can be a full-contact competition and may include rigorous game play.", "IS", "",
       "background", scope="OUT_NOT_A_RULE"),
    st("st.9-4", "9", "The KOP is the collection of items listed on the current season’s Kickoff Kit Checklists, "
       "distributed to the team via FIRST Choice in the current season, or paid for completely (except shipping) with a "
       "Product Donation Voucher (PDV) from the current season.", "IS", "ach.item-kop", "is", rows=["ach.item-kop"]),
    st("st.glossary-kop-1", "Glossary: KOP", GLOSSARY["KOP"]["quote"], "IS", "ach.item-kop", "is", rows=["ach.item-kop"]),
    st("st.9-5", "9", "ROBOTS are made up of COMPONENTS and MECHANISMS. A COMPONENT is any part in its most basic "
       "configuration, which cannot be disassembled without damaging or destroying the part or altering its fundamental "
       "function. A MECHANISM is an assembly of COMPONENTS that provide specific functionality on the ROBOT.", "IS",
       "thing.component", "is", rows=["thing.component", "thing.mechanism"]),
    st("st.glossary-component-1", "Glossary: COMPONENT", GLOSSARY["COMPONENT"]["quote"], "IS", "thing.component", "is",
       rows=["thing.component"]),
    st("st.glossary-mechanism-1", "Glossary: MECHANISM", GLOSSARY["MECHANISM"]["quote"], "IS", "thing.mechanism", "is",
       rows=["thing.mechanism"]),
    st("st.9-6", "9", "Many rules in this section reference Commercial-Off-The-Shelf (COTS) items. A COTS item must be a "
       "standard (i.e. not custom order) part commonly available from a VENDOR for all teams for purchase. To be a COTS "
       "item, the COMPONENT or MECHANISM must be in an unaltered, unmodified state (with the exception of installation or "
       "modification of any software). Items that are no longer commercially available but are functionally equivalent "
       "to the original condition as delivered from the VENDOR are considered COTS and may be used.", "IS",
       "ach.item-cots", "is", rows=["ach.item-cots"]),
    st("st.glossary-cots-1", "Glossary: COTS", GLOSSARY["COTS"]["quote"], "IS", "ach.item-cots", "is",
       rows=["ach.item-cots"]),
    st("st.9-7", "9", "A VENDOR is a legitimate business source for COTS items that satisfies all the following criteria: "
       "... has a Federal Tax Identification number. ... is not a “wholly owned subsidiary” of a FIRST Robotics "
       "Competition team or collection of teams. ... must be able to ship any general (i.e., non-FIRST unique) product "
       "within 5 business days of receiving a valid purchase request. ... should maintain sufficient stock or production "
       "capability to fill teams’ orders within a reasonable period during the season (less than 1 week). ... makes their "
       "products available to all FIRST Robotics Competition teams.", "IS", "ach.item-cots", "VENDOR",
       rows=["ach.item-cots"]),
    st("st.glossary-vendor-1", "Glossary: VENDOR", GLOSSARY["VENDOR"]["quote"], "IS", "ach.item-cots", "VENDOR",
       rows=["ach.item-cots"]),
    st("st.9-8", "9", "A FABRICATED ITEM is any COMPONENT or MECHANISM that has been altered, built, cast, constructed, "
       "concocted, created, cut, heat treated, machined, manufactured, modified, painted, produced, surface coated, or "
       "conjured partially or completely into the final form in which it will be used on the ROBOT.", "IS",
       "ach.item-fabricated", "is", rows=["ach.item-fabricated"]),
    st("st.glossary-fabricated-item-1", "Glossary: FABRICATED ITEM", GLOSSARY["FABRICATED ITEM"]["quote"], "IS",
       "ach.item-fabricated", "is", rows=["ach.item-fabricated"]),
    st("st.9-9", "9", "Teams may be asked to provide documentation proving legality of non-RAPID REACT KOP items during "
       "inspection where a rule specifies limits for a legal part ... If your team has a question about a "
       "metric-equivalent part’s legality, please e-mail your question to the FIRST Robotics Competition Kit of Parts "
       "team", "IS", "", "inspection", scope="OUT_EVENT"),
]

# ---- 9.1 General ROBOT design
MINOR_PROTRUSION = part("thing.minor-protrusion", "minor protrusion (bolt heads, fastener ends, weld beads, rivets ...)",
                        (R101,), term=Blank.NOT_STATED)
MINOR_PROTRUSION_SIZE = dim("dim.minor-protrusion", "no greater than ¼ in.", (R101,), MINOR_PROTRUSION,
                            Measure.EXTENSION, Band(nominal=NS, least=NS, most=Length(Fraction(1, 4), "in"),
                                                    exactness=Exactness.EXACT), own(FRAME_PERIMETER))
FP_ARTICULATED = state("ach.frame-perimeter-articulated", "FRAME PERIMETER element articulated or not fixed", (R101,),
                       Actor.PART, involves=(FRAME_PERIMETER,), judged=IJ)
R101_ROWS = [
    limit("limit.r101-has-frame-perimeter", "must have a FRAME PERIMETER", (R101,), FRAME_PERIMETER, Measure.COUNT,
          least=Count(1), per=(Per.EACH_ROBOT,), when=(Stage.MATCH_START,), judged=IJ),
    limit("limit.r101-top", "FRAME PERIMETER within the BUMPER ZONE: top", (R101, R402), FRAME_PERIMETER,
          Measure.TOP_ABOVE, most=Length(Fraction(15, 2), "in"), reference=Datum.FLAT_FLOOR, when=(Stage.MATCH_START,),
          judged=IJ),
    limit("limit.r101-bottom", "FRAME PERIMETER within the BUMPER ZONE: bottom", (R101, R402), FRAME_PERIMETER,
          Measure.BOTTOM_ABOVE, least=Length(0), reference=Datum.FLAT_FLOOR, when=(Stage.MATCH_START,), judged=IJ),
    limit("limit.r101-fixed", "FRAME PERIMETER of fixed, non-articulated structural elements", (R101,), FP_ARTICULATED,
          Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=(Stage.MATCH_START,), judged=IJ),
]
# READING: R101 "established while in the ROBOT'S STARTING CONFIGURATION": MATCH_START (Stage: a rule about the starting
# configuration). "contained within the BUMPER ZONE": the zone's Limit pair (`patterns within`). "Minor protrusions no
# greater than ¼ in. ... are not considered part of the FRAME PERIMETER": a part placed by a Dimension (what counts as a
# part), not part_of the FRAME PERIMETER.
ST += [
    st("st.r101-1", "R101", "The ROBOT (excluding BUMPERS) must have a FRAME PERIMETER,", "MUST", "thing.frame-perimeter",
       "have", measure="COUNT", number=num("1", None, "items"), object=["thing.robot-excluding-bumpers"],
       when=["MATCH_START"], rows=["limit.r101-has-frame-perimeter"]),
    st("st.r101-2", "R101", "contained within the BUMPER ZONE and established while in the ROBOT’S STARTING "
       "CONFIGURATION,", "MUST", "thing.frame-perimeter", "contained", measure="TOP_ABOVE", number=num(None, "7 1/2", "in"),
       object=["zone.bumper-zone"], when=["MATCH_START"], rows=["limit.r101-top", "limit.r101-bottom"]),
    st("st.r101-3", "R101", "that is comprised of fixed, non-articulated structural elements of the ROBOT.", "MUST",
       "ach.frame-perimeter-articulated", "be comprised of", measure="COUNT", number=num(None, "0", "items"),
       when=["MATCH_START"], rows=["limit.r101-fixed", "ach.frame-perimeter-articulated"]),
    st("st.r101-4", "R101", "Minor protrusions no greater than ¼ in. (~6 mm) such as bolt heads, fastener ends, weld beads, "
       "and rivets are not considered part of the FRAME PERIMETER.", "IS", "thing.minor-protrusion", "protrude",
       measure="EXTENSION", number=num(None, "1/4", "in"), rows=["thing.minor-protrusion", "dim.minor-protrusion"]),
    st("st.r101-5", "R101", rule_text("R101", "To determine the FRAME PERIMETER", "a triangle with 3 sides."), "IS",
       "thing.frame-perimeter", "determine", rows=["thing.frame-perimeter"]),
    st("st.glossary-frame-perimeter-1", "Glossary: FRAME PERIMETER", GLOSSARY["FRAME PERIMETER"]["quote"], "IS",
       "thing.frame-perimeter", "is", rows=["thing.frame-perimeter"]),
    st("st.glossary-starting-configuration-1", "Glossary: STARTING CONFIGURATION",
       GLOSSARY["STARTING CONFIGURATION"]["quote"], "IS", "", "starting configuration",
       rows=["Stage.MATCH_START", "limit.r102"]),
]
GLOSSARY_SC = glossary("STARTING CONFIGURATION")

START_MINOR_PROTRUSION = part("thing.start-minor-protrusion",
                              "starting protrusion minor in extension and cross-sectional area",
                              (R102,), term=Blank.NOT_STATED)
LIMIT_R102 = limit("limit.r102", "STARTING CONFIGURATION – no overhang", (R102, GLOSSARY_SC), ROBOT, Measure.EXTENSION,
                   most=Length(0),
                   reference=own(FRAME_PERIMETER), excludes=(BUMPERS, START_MINOR_PROTRUSION), when=(Stage.MATCH_START,),
                   judged=IJ)
# READING: R102 "no part of the ROBOT shall extend outside the vertical projection of the FRAME PERIMETER, with the
# exception of its BUMPERS and minor protrusions such as bolt heads, fastener ends, rivets, cable ties": EXTENSION most 0
# leaving out the BUMPERS and the protrusions inspectors judge minor in extension and cross-sectional area.
ST += [
    st("st.r102-1", "R102", "In the STARTING CONFIGURATION (the physical configuration in which a ROBOT starts a MATCH), no "
       "part of the ROBOT shall extend outside the vertical projection of the FRAME PERIMETER, with the exception of its "
       "BUMPERS and minor protrusions such as bolt heads, fastener ends, rivets, cable ties, etc.", "MUST", "thing.robot",
       "extend", measure="EXTENSION", number=num(None, "0", "in"),
       object=["thing.frame-perimeter:OWN", "thing.outside-frame-perimeter", "dim.outside-frame-perimeter",
               "thing.start-minor-protrusion"],
       exceptions=[("LEFT_OUT", "its BUMPERS and minor protrusions")], when=["MATCH_START"], rows=["limit.r102"]),
    st("st.r102-2", "R102", rule_text("R102", "If a ROBOT is designed as intended", "in all configurations."), "IS",
       "thing.start-minor-protrusion", "minor in extension and cross-sectional area",
       rows=["limit.r102", "thing.start-minor-protrusion"]),
]

BATTERY = part("thing.robot-battery", "ROBOT battery", (R103, R601), copies=Count(1), term=NS,
               roles=(PartRole.BATTERY,))
ANDERSON_HALF = part("thing.battery-connector-half", "the battery's half of the Anderson quick connect pair", (R103,),
                     part_of=(BATTERY,))
BATTERY_LEG = part("thing.battery-cable-leg-excluded", "battery cable, per leg, counted with the battery", (R103,),
                   part_of=(BATTERY,))
BATTERY_LEG_LEN = dim("dim.battery-cable-leg", "no more than 12 in. of cable per leg", (R103,), BATTERY_LEG,
                      Measure.LENGTH, Band(nominal=NS, least=NS, most=Length(12, "in"), exactness=Exactness.EXACT))
# READING (amended, B3): the owner's ruling of 2026-12-02, one form in every season: the battery row itself plays
# BATTERY, and its half of the Anderson pair and the cable counted with it are part_of it, so R103 B's "ROBOT battery and
# its associated half of the Anderson cable quick connect/disconnect pair (including no more than 12 in. (~30 cm) of
# cable per leg ...)" (l.2139, p. 70) leaves out the battery row; no separate assembly row (thing.battery-assembly
# removed). LOCATION_TAG on the tag (R103 C). No defined term for them.
EVENT_TAG = part("thing.location-tag", "tag used for location detection systems, provided by the event", (R103, R707),
                 term=Blank.NOT_STATED, roles=(PartRole.LOCATION_TAG,))
LIMIT_R103 = limit("limit.r103", "ROBOT weight limit", (R103,), ROBOT, Measure.MASS, most=Mass(125, "lb"),
                   per=(Per.EACH_ROBOT,), excludes=(BUMPERS, BATTERY, EVENT_TAG), when=INSP, judged=IJ)
# READING: R103 "the basic ROBOT structure and all elements of all additional MECHANISMS that might be used in a single
# configuration ... weighed together": the robot's total in any one configuration (per EACH_ROBOT). Excluded: A
# BUMPERS; B the battery and its half of the Anderson pair "including no more than 12 in. of cable per leg, the
# associated cable lugs, connecting bolts, and insulation" (the cable counted with the battery is a part placed by its
# own LENGTH Dimension, most 12 in. per leg: cable past 12 in. is not that part, so it is weighed); C event tags.
ST += [
    st("st.r103-1", "R103", "The ROBOT weight must not exceed 125 lbs. (~56 kg).", "MUST", "thing.robot", "weigh",
       measure="MASS", number=num(None, "125", "lb"), object=["thing.robot-excluding-bumpers"],
       exceptions=[("LEFT_OUT", "ROBOT BUMPERS, ROBOT battery and its associated half of the Anderson cable quick "
                                "connect/disconnect pair ..., and tags used for location detection systems")],
       when=["INSPECTION"], rows=["limit.r103"]),
    st("st.r103-2", "R103", "When determining weight, the basic ROBOT structure and all elements of all additional "
       "MECHANISMS that might be used in a single configuration of the ROBOT shall be weighed together (see I103).",
       "IS", "limit.r103", "weighed together", rows=["limit.r103"]),
    st("st.r103-3", "R103", "ROBOT battery and its associated half of the Anderson cable quick connect/disconnect pair "
       "(including no more than 12 in. (~30 cm) of cable per leg, the associated cable lugs, connecting bolts, and "
       "insulation), and", "IS", "thing.robot-battery", "excluded", item="B", measure="LENGTH",
       number=num(None, "12", "in"),
       rows=["thing.robot-battery", "thing.battery-connector-half",
             "thing.battery-cable-leg-excluded", "dim.battery-cable-leg"]),
    st("st.r103-4", "R103", "tags used for location detection systems if provided by the event.", "IS",
       "thing.location-tag", "excluded", item="C", rows=["thing.location-tag"]),
]

R104_ROWS = [
    limit("limit.r104-perimeter", "STARTING CONFIGURATION FRAME PERIMETER at most 120 in.", (R104,), FRAME_PERIMETER,
          Measure.PERIMETER, most=Length(120, "in"), when=(Stage.MATCH_START,), judged=IJ),
    limit("limit.r104-height", "STARTING CONFIGURATION at most 4 ft. 4 in. tall", (R104,), ROBOT, Measure.HEIGHT,
          most=ftin(4, 4), when=(Stage.MATCH_START,), judged=IJ),
]
# READING: R104 bounds the STARTING CONFIGURATION (MATCH_START); G106 the same 4 ft. 4 in. during the MATCH with play
# costs: two rows (different times and costs).
ST += [
    st("st.r104-1", "R104", "A ROBOT’S STARTING CONFIGURATION may not have a FRAME PERIMETER greater than 120 in. (~304 cm)",
       "MUST", "thing.frame-perimeter", "be", measure="PERIMETER", number=num(None, "120", "in"), when=["MATCH_START"],
       rows=["limit.r104-perimeter"]),
    st("st.r104-2", "R104", "and may not be more than 4 ft. 4 in. (~132 cm) tall.", "MUST", "thing.robot", "be tall",
       measure="HEIGHT", number=num(None, "52", "in"), when=["MATCH_START"], rows=["limit.r104-height"]),
    st("st.r104-3", "R104", rule_text("R104", "Be sure to consider", "may impose additional restrictions on ROBOT design."),
       "IS", "", "advice", scope="OUT_NOT_A_RULE"),
]

LIMIT_R105 = limit("limit.r105", "ROBOT extension limit", (R105,), ROBOT, Measure.EXTENSION, most=Length(16, "in"),
                   reference=own(FRAME_PERIMETER), when=INSP, judged=IJ)
ST += [
    st("st.r105-1", "R105", "ROBOTS may not extend more than 16 in. (~40 cm) beyond their FRAME PERIMETER.", "MUST",
       "thing.robot", "extend", measure="EXTENSION", number=num(None, "16", "in"),
       object=["thing.frame-perimeter:OWN", "thing.outside-frame-perimeter", "dim.outside-frame-perimeter"],
       when=["INSPECTION"], rows=["limit.r105"]),
    st("st.r105-2", "R105", rule_text("R105", "Teams should expect to have to demonstrate",
                                      "for various areas of the FIELD."), "IS", "limit.r105", "box", rows=["limit.r105"]),
]

# ---- 9.2 ROBOT safety and damage prevention
TRACTION = part("thing.traction-device", "traction device", (R201,))
TRACTION_DAMAGING = state("ach.traction-device-damaging-features", "surface features that could damage the ARENA",
                          (R201,), Actor.PART, involves=(TRACTION,), judged=IJ)
HAZARD_SURFACE = state("ach.protrusion-or-surface-hazardous", "protrusion or exposed surface posing hazards", (R202,),
                       Actor.PART, involves=(ROBOT_ITEMS,), judged=IJ)
UNSAFE_PART = state("ach.robot-part-unsafe", "hazardous materials, unsafe, causes an unsafe condition, or interferes",
                    (R203,), Actor.PART, involves=(ROBOT_ITEMS,), judged=IJ)
SAFETY_ROWS = [
    limit("limit.r201", "No digging into carpet", (R201,), TRACTION_DAMAGING, Measure.COUNT, most=Count(0),
          per=(Per.EACH_ROBOT,), when=INSP, judged=IJ),
    limit("limit.r202", "No sharp edges", (R202,), HAZARD_SURFACE, Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,),
          when=INSP, judged=IJ),
    limit("limit.r203", "General safety", (R203,), UNSAFE_PART, Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,),
          when=INSP, judged=IJ),
]
# READING: R201-R203 forbid qualities of parts inspectors judge: a judged part state each, COUNT 0 (`patterns forbid`).
# R203's box lists examples (shields, sirens, jamming imagery, lasers other than Class I, flammable gasses, flames,
# hydraulics, mercury, circuits over 24 V, loose ballast, exposed hazardous materials, tire sealant, bright lights): the
# inspectors' examples of that state (24 V for CUSTOM CIRCUITS is R614's own Limit).
REQ_R204 = req("req.r204", "CARGO stays with the FIELD", (R204,), ROBOT, Must.MUST, when=INSP, judged=IJ)
LUBRICANT = part("thing.lubricant", "lubricant", (R205,))
LUBRICANT_OK = state("ach.lubricant-within-robot", "lubricant used only to reduce friction within the ROBOT", (R205,),
                     Actor.PART, involves=(LUBRICANT,), judged=IJ)
FIELD_CONTAMINATED = state("ach.field-contaminated", "FIELD or other ROBOTS contaminated", (R205,), Actor.ELEMENT,
                           involves=(ARENA,))
REQ_R205_USE = req("req.r205-use", "Lubricants only to reduce friction within the ROBOT", (R205,), ROBOT,
                   Must.ONLY_THESE, among=(LUBRICANT,), involves=(own(LUBRICANT_OK),), when=INSP, judged=IJ)
REQ_R205_FIELD = req("req.r205-contaminate", "Don't contaminate the FIELD", (R205,), ROBOT, Must.MUST_NOT,
                     demands=(Causes(change=FIELD_CONTAMINATED, within=(), prevents=False),), when=(Stage.ALWAYS,))
ST += [
    st("st.r201-1", "R201", "Traction devices must not have surface features that could damage the ARENA (e.g. metal, "
       "sandpaper, hard plastic studs, cleats, hook-loop fasteners or similar attachments).", "MUST",
       "ach.traction-device-damaging-features", "have", measure="COUNT", number=num(None, "0", "items"),
       when=["INSPECTION"], rows=["limit.r201", "ach.traction-device-damaging-features"]),
    st("st.r201-2", "R201", "Traction devices include all parts of the ROBOT that are designed to transmit any propulsive "
       "and/or braking forces between the ROBOT and FIELD carpet.", "IS", "thing.traction-device", "include",
       rows=["thing.traction-device"]),
    st("st.r202-1", "R202", "Protrusions from the ROBOT and exposed surfaces on the ROBOT shall not pose hazards to the "
       "ARENA elements (including CARGO) or people.", "MUST", "ach.protrusion-or-surface-hazardous", "pose hazards",
       measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
       rows=["limit.r202", "ach.protrusion-or-surface-hazardous"]),
    st("st.r203-1", "R203", "ROBOT parts shall not be made from hazardous materials, be unsafe, cause an unsafe "
       "condition, or interfere with the operation of other ROBOTS.", "MUST", "ach.robot-part-unsafe", "be unsafe",
       measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=["limit.r203", "ach.robot-part-unsafe"]),
    st("st.r203-2", "R203", rule_text("R203", "Examples of items that will violate this rule",
                                      "re-inspection and possible disablement of the device."), "IS",
       "ach.robot-part-unsafe", "examples", rows=["ach.robot-part-unsafe"]),
    st("st.r204-1", "R204", "ROBOTS must allow removal of CARGO from the ROBOT and the ROBOT from FIELD elements while "
       "DISABLED and powered off.", "MUST", "thing.robot", "allow removal", demand=["JUDGED"], when=["INSPECTION"],
       rows=["req.r204"]),
    st("st.r204-2", "R204", rule_text("R204", "ROBOTS will not be re-enabled", "when developing their ROBOTS."), "IS", "",
       "advice", scope="OUT_NOT_A_RULE"),
    st("st.r205-1", "R205", "Lubricants may be used only to reduce friction within the ROBOT.", "ONLY_THESE", "thing.robot",
       "use", among=["thing.lubricant"], object=["ach.lubricant-within-robot:OWN"], when=["INSPECTION"],
       rows=["req.r205-use", "thing.lubricant", "ach.lubricant-within-robot"]),
    st("st.r205-2", "R205", "Lubricants must not contaminate the FIELD or other ROBOTS.", "MUST_NOT", "thing.robot",
       "contaminate", demand=["EFFECT"], object=["ach.field-contaminated"], when=["ALWAYS"],
       rows=["req.r205-contaminate", "ach.field-contaminated"]),
]

# ---- 9.3 Budget constraints and fabrication schedule
IMU_EXEMPT = part("thing.adis16448-imu", "Analog Devices IMU MXP Breakout Board, P/N ADIS16448", (R301,))
LIMIT_R301 = limit("limit.r301", "Individual item cost limit", (R301,), ROBOT_ITEMS, Measure.COST, most=Money(600),
                   per=(Per.EACH_ITEM,), excludes=(KOP_ITEM, IMU_EXEMPT), when=INSP, judged=IJ)
# READING: R301 "No individual, non-KOP item or software shall have a Fair Market Value (FMV) that exceeds $600 USD":
# COST (the rule's FMV method: Measure.COST basis MEASURED) per item, KOP items left out (a judged part state); "The
# total cost of COMPONENTS purchased in bulk may exceed $600 USD as long as the cost of an individual COMPONENT does not":
# per EACH_ITEM. The box's IMU "is considered to comply with this rule regardless of its true FMV": left out. The box's
# FMV method (VENDOR price, labour, modular systems priced whole when they assemble into one configuration) is the
# inspectors' way of finding the value: its examples are Pass 9 scenarios.
ST += [
    st("st.r301-1", "R301", "No individual, non-KOP item or software shall have a Fair Market Value (FMV) that exceeds "
       "$600 USD.", "MUST", "thing.robot-items", "cost", measure="COST", number=num(None, "600", "USD"),
       exceptions=[("LEFT_OUT", "non-KOP")], when=["INSPECTION"],
       rows=["limit.r301", "thing.robot-items", "thing.robot-software"]),
    st("st.r301-2", "R301", "The total cost of COMPONENTS purchased in bulk may exceed $600 USD as long as the cost of an "
       "individual COMPONENT does not exceed $600 USD.", "IS", "limit.r301", "per item", rows=["limit.r301"]),
    st("st.r301-3", "R301", "The Analog Devices IMU MXP Breakout Board, P/N ADIS16448, does not have a published FMV. This "
       "device is considered to comply with this rule regardless of its true FMV.", "IS", "thing.adis16448-imu",
       "complies", rows=["thing.adis16448-imu", "limit.r301"]),
    st("st.r301-4", "R301", rule_text("R301", "Teams should be ready to show INSPECTORS", "range of the $600 USD limit."),
       "IS", "", "inspection", scope="OUT_EVENT"),
    st("st.r301-5", "R301", rule_text("R301", "The FMV of a COTS item", "which has a Fair Market Value of $630 USD."), "IS",
       "limit.r301", "FMV method", rows=["limit.r301"]),
    st("st.r301-6", "R301", rule_text("R301", "Example 9: VENDOR C", "can be used in various configurations."), "IS",
       "limit.r301", "example", rows=["limit.r301"]),
]

BEFORE_KICKOFF = state("ach.fabricated-before-kickoff", "FABRICATED ITEM created before Kickoff", (R302,), Actor.PART,
                       involves=(ROBOT_ITEMS,), conditions=(in_state(A, FABRICATED),), judged=IJ)
R302_D = state("ach.r302-d-electrical-device", "1 COTS electrical device and attached COMPONENTS, modified only per D",
               (R302,), Actor.PART, involves=(ROBOT_ITEMS,), judged=IJ)
R302_E = state("ach.r302-e-cots-modified", "COTS item with only the modifications of E", (R302,), Actor.PART,
               involves=(ROBOT_ITEMS,), conditions=(in_state(A, COTS),), judged=IJ)
LIMIT_R302 = limit("limit.r302", "Custom parts, generally from this year only", (R302,), BEFORE_KICKOFF, Measure.COUNT,
                   most=Count(0), per=(Per.EACH_TEAM,),
                   excludes=(CONSOLE, BUMPERS, BATTERY, R302_D, R302_E), when=INSP, judged=IJ)
# READING: R302 "FABRICATED ITEMS created before Kickoff are not permitted. Exceptions are: A. OPERATOR CONSOLE, B.
# BUMPERS, C. battery assemblies as described in R103-B, D. FABRICATED ITEMS consisting of 1 COTS electrical device ...
# and attached COMPONENTS associated with any of the following modifications: a-d, E. COTS items with any of the
# following modifications: a-c": a part state (judged: when it was made) at most 0, the console, BUMPERS and battery
# assembly left out as things, D and E as part states of the item (their kinds of modification are the inspectors' to
# see). E-c "work that could be reasonably accomplished in fewer than 30 minutes with the use of handheld tools": a
# judged estimate of work no one performs; the 30 minutes stay in the quote (no Measure times hypothetical work).
ST += [
    st("st.r302-1", "R302", "FABRICATED ITEMS created before Kickoff are not permitted.", "MUST",
       "ach.fabricated-before-kickoff", "be created before Kickoff", measure="COUNT", number=num(None, "0", "items"),
       object=["thing.robot-items"],
       exceptions=[("LEFT_OUT", "OPERATOR CONSOLE, BUMPERS, battery assemblies as described in R103-B")],
       when=["INSPECTION"], rows=["limit.r302", "ach.fabricated-before-kickoff"]),
    st("st.r302-d-1", "R302", rule_text("R302", "FABRICATED ITEMS consisting of 1 COTS electrical device",
                                        "as described in the blue box below R625."), "IS",
       "ach.r302-d-electrical-device", "exception", item="D", rows=["ach.r302-d-electrical-device"]),
    st("st.r302-e-1", "R302", rule_text("R302", "COTS items with any of the following modifications",
                                        "drilling a small number of holes in a COTS part)."), "IS",
       "ach.r302-e-cots-modified", "exception", item="E", rows=["ach.r302-e-cots-modified"],
       finding=None),
    st("st.r302-2", "R302", rule_text("R302", "Please note that this means", "and the part is permitted per part E.c."),
       "IS", "limit.r302", "box", rows=["limit.r302"]),
]

DESIGN = part("thing.robot-design", "ROBOT design", (R303,))
PRE_KICKOFF_DESIGN = state("ach.design-or-software-before-kickoff-not-public",
                           "software or design created before Kickoff, its source files not public before Kickoff",
                           (R303,), Actor.PART, involves=(thing("thing.software-and-designs", "ROBOT software and designs",
                                                              (R303,), ThingKind.GROUPING, ER, NS,
                                                              members=(SOFTWARE, DESIGN)),), judged=IJ)
LIMIT_R303 = limit("limit.r303", "Create new designs and software, unless they're public", (R303,), PRE_KICKOFF_DESIGN,
                   Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=INSP, judged=IJ)
ST += [
    st("st.r303-1", "R303", "ROBOT software and designs created before Kickoff are only permitted if the source files "
       "(complete information sufficient to produce the design) are available publicly prior to Kickoff.", "MUST",
       "ach.design-or-software-before-kickoff-not-public", "be created", measure="COUNT", number=num(None, "0", "items"),
       object=["thing.robot-software"],
       when=["INSPECTION"], rows=["limit.r303", "ach.design-or-software-before-kickoff-not-public",
                                  "thing.robot-design", "thing.software-and-designs"]),
    st("st.r303-2", "R303", rule_text("R303", "Example 1:", "for use on their RAPID REACT ROBOT."), "IS", "limit.r303",
       "examples", rows=["limit.r303"]),
]

# ---- 9.4 BUMPER rules
BUMPER_AT_CORNER = part("thing.bumper-beside-corner", "BUMPER on one side of an outside corner of the FRAME PERIMETER",
                        (R401,), part_of=(BUMPERS,))
UNCOVERED = part("thing.frame-perimeter-unprotected-stretch", "stretch of a FRAME PERIMETER side with no BUMPER", (R401,),
                 part_of=(FP_SIDE,))
ROUND_SEGMENT = part("thing.frame-perimeter-round-segment", "round FRAME PERIMETER segment", (R401,),
                     part_of=(FRAME_PERIMETER,))
UNCOVERED_ROUND = part("thing.round-segment-unprotected-stretch", "stretch of a round FRAME PERIMETER segment with no "
                       "BUMPER", (R401,), part_of=(ROUND_SEGMENT,))
F9_3 = section("Figure 9-3", 77, "≥1/4 in. (~6 mm)", SourceKind.FIGURE)
R401_ROWS = [
    limit("limit.r401-6-in", "at least 6 in. of BUMPER on each side of each outside corner", (R401,), BUMPER_AT_CORNER,
          Measure.LENGTH, least=Length(6, "in"), when=INSP, judged=IJ),
    limit("limit.r401-to-corner", "extend to within ¼ in. of the FRAME PERIMETER corner", (R401,), BUMPER_AT_CORNER,
          Measure.DISTANCE, most=Length(Fraction(1, 4), "in"), reference=own(FP_CORNER), when=INSP, judged=IJ),
    limit("limit.r401-short-side", "a side shorter than 12 in. entirely protected", (R401,), UNCOVERED, Measure.LENGTH,
          most=Length(0), per=(Per.EACH_ITEM, FP_SIDE),
          conditions=(Measured(subject=FP_SIDE, measure=Measure.LENGTH, basis=Basis.MEASURED, per=(FP_SIDE,),
                               least=Unbounded.UNBOUNDED, most=Length(12, "in"), edges=Edges.BREAKS),),
          when=INSP, judged=IJ),
    limit("limit.r401-round", "a round FRAME PERIMETER segment completely protected", (R401,), UNCOVERED_ROUND,
          Measure.LENGTH, most=Length(0), when=INSP, judged=IJ),
]
R401_DISPUTE = Dispute(id="dispute.r401-corner-gap", label="R401 'within ¼ in.' against Figure 9-3's '≥1/4 in.'",
                       sources=(R401, F9_3), about=R401_ROWS[1], field_name="most", followed=R401, overruled=F9_3,
                       overruled_says="≥1/4 in. (~6 mm)", treatment=Treatment.HIGHER_AUTHORITY)
# READING: R401 "at least 6 in. ... on each side of each outside corner ... measured along the FRAME PERIMETER" (box: the
# part past the corner does not count): a LENGTH Limit on the BUMPER beside a corner, per side. "extend to within ¼ in.
# of the FRAME PERIMETER corner": DISTANCE most ¼ in. Figure 9-3's image prints "≥1/4 in. (~6 mm)" at a corner of
# frame B (what it spans is not drawn): the rule text governs a figure (Dispute, HIGHER_AUTHORITY). "If a FRAME
# PERIMETER side is shorter than 12 in. ..., that entire ... side must be protected": the side's unprotected stretch
# LENGTH most 0 on that same side (`patterns same copy`); a round frame or segment the same, always. The unprotected
# stretch is a quality inspectors see (covered or not), with this reading line.
ST += [
    st("st.r401-1", "R401", "ROBOTS are required to use BUMPERS to protect all outside corners of the FRAME PERIMETER. For "
       "adequate protection, at least 6 in. (~16 cm) of BUMPER must be placed on each side of each outside corner (see "
       "Figure 9-3)", "MUST", "thing.bumper-beside-corner", "be placed", measure="LENGTH", number=num("6", None, "in"),
       when=["INSPECTION"], rows=["limit.r401-6-in", "thing.bumper-beside-corner", "thing.frame-perimeter-corner"]),
    st("st.r401-2", "R401", "and must extend to within ¼ in. (~6 mm) of the FRAME PERIMETER corner.", "MUST",
       "thing.bumper-beside-corner", "extend", measure="DISTANCE", number=num(None, "1/4", "in"),
       object=["thing.frame-perimeter-corner:OWN"], when=["INSPECTION"],
       rows=["limit.r401-to-corner", "dispute.r401-corner-gap"]),
    st("st.figure-9-3-1", "Figure 9-3", "≥1/4 in. (~6 mm)", "IS", "thing.bumper-beside-corner", "label",
       read_from="IMAGE", measure="DISTANCE", number=num("1/4", None, "in"), rows=["dispute.r401-corner-gap"]),
    st("st.r401-3", "R401", "If a FRAME PERIMETER side is shorter than 12 in. (~31 cm), that entire FRAME PERIMETER side "
       "must be protected by a BUMPER (see Figure 9-4).", "MUST", "thing.frame-perimeter-unprotected-stretch", "be",
       measure="LENGTH", number=num(None, "0", "in"), conditions=[("AMOUNT", "a FRAME PERIMETER side is shorter than 12 "
                                                                            "in. (~31 cm)")],
       when=["INSPECTION"], rows=["limit.r401-short-side", "thing.frame-perimeter-unprotected-stretch",
                                  "thing.frame-perimeter-side"]),
    st("st.r401-4", "R401", "A round or circular FRAME PERIMETER, or segment of the FRAME PERIMETER, is considered to have an "
       "infinite number of corners, therefore the entire frame or frame segment must be completely protected by "
       "BUMPERS.", "MUST", "thing.round-segment-unprotected-stretch", "be", measure="LENGTH", number=num(None, "0", "in"),
       when=["INSPECTION"], rows=["limit.r401-round", "thing.frame-perimeter-round-segment",
                                  "thing.round-segment-unprotected-stretch"]),
    st("st.r401-5", "R401", "The dimension defined in this rule is measured along the FRAME PERIMETER. The portion of the "
       "BUMPER that extends beyond the corner of the FRAME PERIMETER is not included in the 6 in. (~16 cm) requirement.",
       "IS", "limit.r401-6-in", "measured", rows=["limit.r401-6-in"]),
]

R402_ROWS = [
    limit("limit.r402-top", "BUMPERS within the BUMPER ZONE: top", (R402,), BUMPERS, Measure.TOP_ABOVE,
          most=Length(Fraction(15, 2), "in"), reference=Datum.FLAT_FLOOR, when=INSP, judged=IJ),
    limit("limit.r402-bottom", "BUMPERS within the BUMPER ZONE: bottom", (R402,), BUMPERS, Measure.BOTTOM_ABOVE,
          least=Length(0), reference=Datum.FLAT_FLOOR, when=INSP, judged=IJ),
]
# READING: R402 "located entirely within the BUMPER ZONE ... between the floor and a virtual horizontal plane 7½ in.
# above the floor in reference to the ROBOT standing normally on a flat floor": the zone's Limit pair at inspection, in
# any configuration (box example 2: a mechanism lifting the BUMPERS out of the zone violates); G103 is the play rule.
ST += [
    st("st.r402-1", "R402", "BUMPERS must be located entirely within the BUMPER ZONE, which is the volume contained between "
       "the floor and a virtual horizontal plane 7½ in. (~19 cm) above the floor in reference to the ROBOT standing "
       "normally on a flat floor.", "MUST", "thing.bumpers", "be located", measure="TOP_ABOVE",
       number=num(None, "7 1/2", "in"),
       object=["zone.bumper-zone", "limit.g103-top", "limit.g103-bottom", "limit.r101-top", "limit.r101-bottom"],
       when=["INSPECTION"], rows=["limit.r402-top", "limit.r402-bottom", "zone.bumper-zone"]),
    st("st.glossary-bumper-zone-1", "Glossary: BUMPER ZONE", GLOSSARY["BUMPER ZONE"]["quote"], "IS", "zone.bumper-zone",
       "is", rows=["zone.bumper-zone"]),
    st("st.r402-2", "R402", "BUMPERS do not have to be parallel to the floor.", "IS", "limit.r402-top", "parallel",
       rows=["limit.r402-top"]),
    st("st.r402-3", "R402", rule_text("R402", "This measurement is intended", "This violates this rule."), "IS",
       "limit.r402-top", "box", rows=["limit.r402-top", "limit.r402-bottom"]),
]
add_rows("st.g103-1", "limit.g103-top")

BUMPER_ARTICULATED = state("ach.bumpers-articulated", "BUMPERS articulated relative to the FRAME PERIMETER", (R403,),
                           Actor.PART, involves=(BUMPERS,), judged=IJ)
LIMIT_R403 = limit("limit.r403", "BUMPERS shouldn't move", (R403,), BUMPER_ARTICULATED, Measure.COUNT, most=Count(0),
                   per=(Per.EACH_ROBOT,), when=INSP, judged=IJ)
REQ_R404 = req("req.r404", "BUMPERS must come off", (R404,), BUMPERS, Must.MUST, when=INSP, judged=IJ)
REQ_R405_COLOR = req("req.r405-color", "BUMPERS indicate your ALLIANCE", (R405,), ROBOT, Must.MUST, when=INSP, judged=IJ)
BUMPER_MARKING = part("thing.bumper-marking", "BUMPER marking visible when installed", (R405,), part_of=(BUMPERS,))
TEAM_NUMBER = part("thing.bumper-team-number", "team number on the BUMPERS", (R405, R406), part_of=(BUMPERS,))
BUMPER_FASTENER = part("thing.bumper-hook-loop-or-snap", "hook-and-loop tape or snap fasteners on the BUMPER", (R405,),
                       part_of=(BUMPERS,))
FASTENER_BACKED = state("ach.bumper-fastener-backed", "backed by the hard parts of the BUMPER", (R405,), Actor.PART,
                        involves=(BUMPER_FASTENER,), judged=IJ)
FIRST_LOGO = part("thing.bumper-first-logo", "FIRST logo on the BUMPER", (R405,), part_of=(BUMPERS,))
LOGO_SOLID_WHITE = state("ach.first-logo-solid-white", "solid white FIRST logo", (R405,), Actor.PART,
                         involves=(FIRST_LOGO,), judged=IJ)
EXPOSED_FABRIC = part("thing.bumper-exposed-underlying-fabric", "underlying fabric exposed at seams, corners, or folds",
                      (R405,), part_of=(BUMPERS,))
FABRIC_NARROW = state("ach.exposed-fabric-narrow", "narrow area of underlying fabric", (R405,), Actor.PART,
                      involves=(EXPOSED_FABRIC,), judged=IJ)
REQ_R405_MARKINGS = req("req.r405-markings", "BUMPER markings other than A-D are prohibited", (R405,), ROBOT,
                        Must.ONLY_THESE, among=(BUMPER_MARKING,),
                        involves=(own(TEAM_NUMBER), own(FASTENER_BACKED), own(LOGO_SOLID_WHITE), own(FABRIC_NARROW)),
                        when=INSP, judged=IJ)
LIMIT_R405_LOGO = limit("limit.r405-logo-width", "FIRST logos between 4¾ in. and 5¼ in. wide", (R405,), FIRST_LOGO,
                        Measure.WIDTH, least=Length(Fraction(19, 4), "in"), most=Length(Fraction(21, 4), "in"), when=INSP,
                        judged=IJ)
# READING: R405 "BUMPER markings visible when installed on the ROBOT, other than the following, are prohibited": an
# allow-list over BUMPER markings; B's "backed by the hard parts", C's "solid white", D's "narrow" are qualities
# inspectors judge (part states on the list); C's width a Limit on the logo. The box: surfaces facing the FRAME
# PERIMETER are not "displayed" (not markings of this kind).
ST += [
    st("st.r403-1", "R403", "BUMPERS must not be articulated, relative to the FRAME PERIMETER.", "MUST",
       "ach.bumpers-articulated", "be articulated", measure="COUNT", number=num(None, "0", "items"),
       when=["INSPECTION"], rows=["limit.r403", "ach.bumpers-articulated"]),
    st("st.r404-1", "R404", "BUMPERS must be designed for quick and easy installation and removal to facilitate inspection "
       "and weighing.", "MUST", "thing.bumpers", "be designed", demand=["JUDGED"], when=["INSPECTION"],
       rows=["req.r404"]),
    st("st.r404-2", "R404", "As a guideline, BUMPERS should be able to be installed or removed by 2 people in fewer than 5 "
       "minutes.", "IS", "req.r404", "guideline", rows=["req.r404"]),
    st("st.r405-1", "R405", "Each ROBOT must be able to display red or blue BUMPERS to reflect their ALLIANCE color, as "
       "assigned in the MATCH schedule distributed at the event (as described in Section 11.1 MATCH Schedules).", "MUST",
       "thing.robot", "display", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r405-color"]),
    st("st.r405-2", "R405", "BUMPER markings visible when installed on the ROBOT, other than the following, are "
       "prohibited:", "ONLY_THESE", "thing.robot", "mark", among=["thing.bumper-marking"],
       object=["thing.bumper-team-number:OWN", "ach.bumper-fastener-backed:OWN", "ach.first-logo-solid-white:OWN",
               "ach.exposed-fabric-narrow:OWN"],
       when=["INSPECTION"], rows=["req.r405-markings", "thing.bumper-marking"]),
    st("st.r405-a-1", "R405", "those required per R406,", "IS", "thing.bumper-team-number", "allowed", item="A",
       rows=["thing.bumper-team-number"]),
    st("st.r405-b-1", "R405", "hook-and-loop tape or snap fasteners backed by the hard parts of the BUMPER,", "IS",
       "ach.bumper-fastener-backed", "allowed", item="B",
       rows=["thing.bumper-hook-loop-or-snap", "ach.bumper-fastener-backed"]),
    st("st.r405-c-1", "R405", "solid white FIRST logos between 4¾ in. (~12 cm) and 5¼ in. wide (~13 cm) (i.e. comparable to "
       "those available in the RAPID REACT Virtual Kit), and", "MUST", "thing.bumper-first-logo", "be wide", item="C",
       measure="WIDTH", number=num("4 3/4", "5 1/4", "in"), when=["INSPECTION"],
       rows=["limit.r405-logo-width", "thing.bumper-first-logo", "ach.first-logo-solid-white"]),
    st("st.r405-d-1", "R405", "narrow areas of underlying fabric exposed at seams, corners, or folds.", "IS",
       "ach.exposed-fabric-narrow", "allowed", item="D",
       rows=["thing.bumper-exposed-underlying-fabric", "ach.exposed-fabric-narrow"]),
    st("st.r405-3", "R405", "The FRAME PERIMETER facing surfaces of BUMPERS are not “displayed” and thus R405 does not "
       "apply.", "IS", "thing.bumper-marking", "not displayed", rows=["thing.bumper-marking"]),
]

NUMERAL = part("thing.team-number-numeral", "numeral of the team number", (R406,), part_of=(TEAM_NUMBER,))
STROKE = part("thing.team-number-stroke", "stroke of a numeral", (R406,), part_of=(NUMERAL,))
OUTLINE = part("thing.team-number-outline", "white outline of a numeral", (R406,), part_of=(NUMERAL,))
WRAPS_CORNER = state("ach.team-number-wraps-sharp-corner", "team number wrapping around a sharp FRAME PERIMETER corner",
                     (R406,), Actor.PART, involves=(TEAM_NUMBER, FP_CORNER), judged=IJ,
                     conditions=(Measured(subject=FP_CORNER, measure=Measure.ANGLE, basis=Basis.MEASURED,
                                          per=(FP_CORNER,), least=Unbounded.UNBOUNDED, most=Angle(160),
                                          edges=Edges.BREAKS),))
LOGO_FOR_NUMERAL = state("ach.team-number-logo-for-numeral", "logo or icon substituted for a numeral", (R406,),
                         Actor.PART, involves=(TEAM_NUMBER,), judged=IJ)
R406_ROWS = [
    req("req.r406-visible", "team number unambiguous from any point of view", (R406,), ROBOT, Must.MUST, when=INSP,
        judged=IJ),
    req("req.r406-a-arabic", "only Arabic numerals, white or outlined in white", (R406,), TEAM_NUMBER, Must.MUST,
        when=INSP, judged=IJ),
    limit("limit.r406-a-height", "numerals at least 4 in. high", (R406,), NUMERAL, Measure.HEIGHT, least=Length(4, "in"),
          when=INSP, judged=IJ),
    limit("limit.r406-a-stroke", "at least ½ in. in stroke width", (R406,), STROKE, Measure.WIDTH,
          least=Length(Fraction(1, 2), "in"), when=INSP, judged=IJ),
    limit("limit.r406-a-outline", "a minimum 1/16 in. outline", (R406,), OUTLINE, Measure.THICKNESS,
          least=Length(Fraction(1, 16), "in"), when=INSP, judged=IJ),
    limit("limit.r406-b", "must not wrap around sharp corners", (R406,), WRAPS_CORNER, Measure.COUNT, most=Count(0),
          per=(Per.EACH_ROBOT,), when=INSP, judged=IJ),
    limit("limit.r406-c", "may not substitute logos or icons for numerals", (R406,), LOGO_FOR_NUMERAL, Measure.COUNT,
          most=Count(0), per=(Per.EACH_ROBOT,), when=INSP, judged=IJ),
]
# READING: R406-A "either white in color or outlined in white with a minimum 1/16 in. outline": the outline, where there
# is one, at least 1/16 in. (a numeral with no outline has nothing to measure); "white or outlined in white" itself a
# judged Requirement. The box: the ½ in. stroke applies to the majority of the stroke (the inspectors'). B "sharp corners
# (less than 160°) of the FRAME PERIMETER": the corner's ANGLE below 160°, the same corner the number wraps (per).
ST += [
    st("st.r406-1", "R406", "Team numbers must be displayed and positioned on the BUMPERS such that an observer walking "
       "around the perimeter of the ROBOT can unambiguously tell the team’s number from any point of view", "MUST",
       "thing.robot", "display", demand=["JUDGED"], object=["thing.bumper-team-number"], when=["INSPECTION"],
       rows=["req.r406-visible"]),
    st("st.r406-a-1", "R406", "consist of only Arabic numerals at least 4 in. (~11 cm) high,", "MUST",
       "thing.team-number-numeral", "be high", item="A", measure="HEIGHT", number=num("4", None, "in"),
       when=["INSPECTION"], rows=["limit.r406-a-height", "thing.team-number-numeral", "req.r406-a-arabic"]),
    st("st.r406-a-2", "R406", "at least ½ in. (~13 mm) in stroke width,", "MUST", "thing.team-number-stroke", "be wide",
       item="A", measure="WIDTH", number=num("1/2", None, "in"), when=["INSPECTION"],
       rows=["limit.r406-a-stroke", "thing.team-number-stroke"]),
    st("st.r406-a-3", "R406", "and be either white in color or outlined in white with a minimum 1/16 in. (~2 mm) outline,",
       "MUST", "thing.team-number-outline", "be thick", item="A", measure="THICKNESS", number=num("1/16", None, "in"),
       when=["INSPECTION"], rows=["limit.r406-a-outline", "thing.team-number-outline", "req.r406-a-arabic"]),
    st("st.r406-a-4", "R406", "The ½ in. (~13 mm) stroke width requirement applies to the majority of the stroke.", "IS",
       "limit.r406-a-stroke", "majority", item="A", rows=["limit.r406-a-stroke"]),
    st("st.r406-b-1", "R406", "must not wrap around sharp corners (less than 160°) of the FRAME PERIMETER, and", "MUST",
       "ach.team-number-wraps-sharp-corner", "wrap", item="B", measure="COUNT", number=num(None, "0", "items"),
       when=["INSPECTION"], rows=["limit.r406-b", "ach.team-number-wraps-sharp-corner"]),
    st("st.r406-c-1", "R406", "may not substitute logos or icons for numerals.", "MUST", "ach.team-number-logo-for-numeral",
       "substitute", item="C", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
       rows=["limit.r406-c", "ach.team-number-logo-for-numeral"]),
    st("st.r406-2", "R406", rule_text("R406", "There is no prohibition against splitting", "will invite close scrutiny."),
       "IS", "req.r406-visible", "box", rows=["req.r406-visible"]),
]

LIMIT_R407 = limit("limit.r407", "BUMPER weight limit", (R407,), BUMPERS, Measure.MASS, most=Mass(15, "lb"), when=INSP,
                   judged=IJ)
ST += [
    st("st.r407-1", "R407", "Each set of BUMPERS (including any fasteners and/or structures that attach them to the ROBOT) "
       "must weigh no more than 15 lbs. (~6 kg).", "MUST", "thing.bumpers", "weigh", measure="MASS",
       number=num(None, "15", "lb"), when=["INSPECTION"], rows=["limit.r407"]),
    st("st.r407-2", "R407", rule_text("R407", "If a multi-part attachment system", "rules for the relevant system."), "IS",
       "thing.bumpers", "attachment parts", rows=["limit.r407"]),
]

# R408 construction
BACKING = part("thing.bumper-backing", "BUMPER wood backing", (R408,), part_of=(BUMPER_SEGMENT,))
BACKING_MATERIAL = part("thing.bumper-backing-material", "BUMPER backing material", (R408,), part_of=(BACKING,))
PLYWOOD, OSB, SOLID_WOOD, BALSA = (part(f"thing.backing-{k}", lab, (R408,), part_of=(BACKING,))
                                   for k, lab in (("plywood", "plywood"), ("osb", "Oriented Strand Board (OSB)"),
                                                  ("solid-wood", "solid wood"), ("balsa", "balsa")))
BACKING_END = part("thing.bumper-backing-end", "end of the plywood", (R408,), part_of=(BACKING,))
NOODLE = part("thing.pool-noodle", "pool noodle (BUMPER cushion)", (R408,), part_of=(BUMPER_SEGMENT,))
NOODLE_SHAPE = state("ach.pool-noodle-round-petal-hex", "round, petal, or hex pool noodle (solid or hollow)", (R408,),
                     Actor.PART, involves=(NOODLE,), judged=IJ)
NOODLE_MODIFIED = state("ach.pool-noodle-modified-or-deformed", "pool noodle modified or deformed", (R408,), Actor.PART,
                        involves=(NOODLE,), judged=IJ)
NOODLE_CUT = state("ach.pool-noodle-cut", "pool noodle cut to length or to mate at the corners", (R408,), Actor.PART,
                   involves=(NOODLE,), judged=IJ)
CLOTH = part("thing.bumper-cloth", "BUMPER cloth covering", (R408,), part_of=(BUMPER_SEGMENT,))
CLOTH_CLAMP = part("thing.bumper-cloth-clamp", "metal angle or fasteners clamping the cloth", (R408,),
                   part_of=(BUMPER_SEGMENT,))
SEGMENT_BRACKET = part("thing.bumper-segment-bracket", "brackets or fasteners attaching BUMPER segments to each other",
                       (R408,), part_of=(BUMPERS,))
REMOVABLE_FASTENER = part("thing.bumper-removable-fastener", "removable fasteners (bolts, locking pins, pip-pins)",
                          (R408,), part_of=(BUMPERS,))
# READING: R408-G "All removable fasteners ... will be considered part of the BUMPERS": part_of the BUMPERS.
HARD_PARTS = thing("thing.bumper-hard-parts", "hard BUMPER parts allowed per A, E, F, and G", (R408,),
                   ThingKind.GROUPING, ER, NS, members=(BACKING, CLOTH_CLAMP, SEGMENT_BRACKET, REMOVABLE_FASTENER))
R408_ROWS = [
    limit("limit.r408-a-thickness", "¾ in. thick (nominal) backing", (R408,), BACKING, Measure.THICKNESS,
          basis=Basis.STATED_BY_MAKER, least=Length(Fraction(3, 4), "in"), most=Length(Fraction(3, 4), "in"),
          or_meets=(Bound(basis=Basis.STATED_BY_MAKER, least=Length(Fraction(23, 32), "in"),
                          most=Length(Fraction(23, 32), "in"), edges=Edges.ALLOWED),), when=INSP, judged=IJ),
    limit("limit.r408-a-height", "5 in. ± ½ in. tall backing", (R408,), BACKING, Measure.HEIGHT,
          least=Length(Fraction(9, 2), "in"), most=Length(Fraction(11, 2), "in"), when=INSP, judged=IJ),
    req("req.r408-a-material", "plywood, OSB or solid wood (except balsa)", (R408,), ROBOT, Must.ONLY_THESE,
        among=(BACKING_MATERIAL,), involves=(own(PLYWOOD), own(OSB), own(SOLID_WOOD)), excludes=(own(BALSA),), when=INSP,
        judged=IJ),
    limit("limit.r408-b", "hard BUMPER parts at most 1 in. beyond the FRAME PERIMETER", (R408,), HARD_PARTS,
          Measure.EXTENSION, most=Length(1, "in"), reference=own(FRAME_PERIMETER), when=INSP, judged=IJ),
    req("req.r408-c-pair", "a stacked pair of pool noodles", (R408,), BUMPER_SEGMENT, Must.MUST, when=INSP, judged=IJ),
    limit("limit.r408-c-diameter", "approximately 2½ in. (nominal) pool noodles", (R408,), NOODLE, Measure.DIAMETER,
          basis=Basis.STATED_BY_MAKER, least=Length(Fraction(5, 2), "in"), most=Length(Fraction(5, 2), "in"), when=INSP,
          judged=IJ),
    req("req.r408-c-shape", "round, petal, or hex pool noodles", (R408,), ROBOT, Must.ONLY_THESE, among=(NOODLE,),
        involves=(own(NOODLE_SHAPE),), when=INSP, judged=IJ),
    limit("limit.r408-c-unmodified", "pool noodles not modified or deformed", (R408,), NOODLE_MODIFIED, Measure.COUNT,
          most=Count(0), per=(Per.EACH_ROBOT,), excludes=(NOODLE_CUT,), when=INSP, judged=IJ),
    req("req.r408-c-same", "pool noodles in a set the same diameter, cross section, and density", (R408,), NOODLE,
        Must.MUST, when=INSP, judged=IJ),
    limit("limit.r408-c-extend", "cushion up to 2½ in. beyond the end of the plywood", (R408,), NOODLE, Measure.EXTENSION,
          most=Length(Fraction(5, 2), "in"), reference=own(BACKING_END), when=INSP, judged=IJ),
    req("req.r408-d-cloth", "covered with a rugged, smooth cloth", (R408,), CLOTH, Must.MUST, when=INSP, judged=IJ),
    req("req.r408-d-enclose", "cloth completely encloses the wood and pool noodle", (R408,), CLOTH, Must.MUST, when=INSP,
        judged=IJ),
    req("req.r408-d-solid-color", "fabric solid in color", (R408,), CLOTH, Must.MUST, when=INSP, judged=IJ),
    req("req.r408-g-attach", "rigid fastening system to the FRAME PERIMETER", (R408,), BUMPERS, Must.MUST, when=INSP,
        judged=IJ),
]
# READING: R408-A "¾ in. thick (nominal ...)": what it is sold as (STATED_BY_MAKER); the box "Plywood sold as ²³⁄₃₂”
# meets the requirements of A": another way (or_meets). "5 in. ± ½ in. tall": measured, 4½ to 5½ in. "(with the
# exception of balsa)": balsa comes off the material list (excludes). C "approximately 2½ in. (nominal)": STATED_BY_MAKER
# (`patterns nominal`); "may not be modified (with the exception of cutting to length or cutting to facilitate mating
# ...) or deformed": a forbidden part state, the cut noodles left out; "must be the same diameter, cross section, and
# density": sameness among copies, judged (`patterns same`). E and F only permit (clamps, brackets: parts of the hard
# parts group B bounds). G "(e.g. not attached with hook-and-loop tape, tape, or cable ties)" and "designed to withstand
# vigorous game play" are the inspectors' judgment of the rigid system.
ST += [
    st("st.r408-1", "R408", "BUMPERS must be constructed as follows (see Figure 9-7):", "IS", "thing.bumpers",
       "constructed", object=["thing.bumper-segment"],
       rows=["thing.bumper-backing", "thing.pool-noodle", "thing.bumper-cloth"]),
    st("st.r408-a-1", "R408", "be backed by ¾ in. thick (nominal, ~19mm)", "MUST", "thing.bumper-backing", "be thick",
       item="A", measure="THICKNESS", number=num("3/4", "3/4", "in"), when=["INSPECTION"],
       rows=["limit.r408-a-thickness"]),
    st("st.r408-a-2", "R408", "by 5 in. ± ½ in. (~127 mm ± 12.7 mm) tall plywood, Oriented Strand Board (OSB) or solid wood "
       "(with the exception of balsa).", "MUST", "thing.bumper-backing", "be tall", item="A", measure="HEIGHT",
       number=num("4 1/2", "5 1/2", "in"), when=["INSPECTION"], rows=["limit.r408-a-height"]),
    st("st.r408-a-3", "R408", "plywood, Oriented Strand Board (OSB) or solid wood (with the exception of balsa).",
       "ONLY_THESE", "thing.robot", "back", item="A", among=["thing.bumper-backing-material"],
       object=["thing.backing-plywood:OWN", "thing.backing-osb:OWN", "thing.backing-solid-wood:OWN"],
       exceptions=[("LEFT_OUT", "with the exception of balsa")], when=["INSPECTION"],
       rows=["req.r408-a-material", "thing.bumper-backing-material", "thing.backing-plywood", "thing.backing-osb",
             "thing.backing-solid-wood", "thing.backing-balsa"]),
    st("st.r408-a-4", "R408", "Small clearance pockets and/or access holes in the wood backing are permitted, as long as "
       "they do not significantly affect the structural integrity of the BUMPER.", "MAY", "thing.bumper-backing",
       "have pockets", item="A", rows=["limit.r408-a-height"]),
    st("st.r408-a-5", "R408", "¾ in. plywood and OSB refer to items sold by VENDORS as that material and thickness, teams "
       "may not fabricate their own plywood or OSB. ... Note: ¾ in. plywood is often marked according to the actual "
       "dimension (²³⁄₃₂”) not the nominal size. Plywood sold as ²³⁄₃₂” meets the requirements of A.", "MUST",
       "thing.bumper-backing", "be sold as", item="A", measure="THICKNESS", number=num("23/32", "23/32", "in"),
       when=["INSPECTION"], rows=["limit.r408-a-thickness"]),
    st("st.r408-b-1", "R408", "hard BUMPER parts allowed per A, E, F, and G must not extend more than 1 in. (~25 mm) beyond "
       "the FRAME PERIMETER (measured as shown in Figure 9-5).", "MUST", "thing.bumper-hard-parts", "extend", item="B",
       measure="EXTENSION", number=num(None, "1", "in"), object=["thing.frame-perimeter:OWN"], when=["INSPECTION"],
       rows=["limit.r408-b", "thing.bumper-hard-parts"]),
    st("st.r408-c-1", "R408", "use a stacked pair of approximately 2½ in. (nominal, ~63mm) round, petal, or hex “pool "
       "noodles” (solid or hollow) as the BUMPER cushion material (see Figure 9-7).", "MUST", "thing.pool-noodle",
       "be", item="C", measure="DIAMETER", number=num("2 1/2", "2 1/2", "in"), when=["INSPECTION"],
       rows=["limit.r408-c-diameter", "req.r408-c-pair", "req.r408-c-shape", "ach.pool-noodle-round-petal-hex"]),
    st("st.r408-c-2", "R408", "All pool noodles used in a BUMPER set (e.g. red set of BUMPERS) may not be modified (with "
       "the exception of cutting to length or cutting to facilitate mating pool noodles at the corners as required by "
       "R409) or deformed", "MUST", "ach.pool-noodle-modified-or-deformed", "be modified", item="C", measure="COUNT",
       number=num(None, "0", "items"), exceptions=[("LEFT_OUT", "cutting to length or cutting to facilitate mating")],
       when=["INSPECTION"], rows=["limit.r408-c-unmodified", "ach.pool-noodle-modified-or-deformed",
                                  "ach.pool-noodle-cut"]),
    st("st.r408-c-3", "R408", "and must be the same diameter, cross section, and density (e.g. all round hollow or all hex "
       "solid).", "MUST", "thing.pool-noodle", "be the same", item="C", demand=["JUDGED"], when=["INSPECTION"],
       rows=["req.r408-c-same"]),
    st("st.r408-c-4", "R408", "Cushion material may extend up to 2½ in. (~63 mm) beyond the end of the plywood (see Figure "
       "9-8).", "MUST", "thing.pool-noodle", "extend", item="C", measure="EXTENSION", number=num(None, "2 1/2", "in"),
       when=["INSPECTION"], rows=["limit.r408-c-extend", "thing.bumper-backing-end"]),
    st("st.r408-c-5", "R408", "To assist in applying the fabric covering, soft fasteners may be used to attach the pool "
       "noodles to the wood backing, so long as the cross section in Figure 9-7 is not significantly altered (e.g. tape "
       "compressing the pool noodles).", "MAY", "thing.pool-noodle", "attach", item="C",
       rows=["limit.r408-c-unmodified"]),
    st("st.r408-c-6", "R408", rule_text("R408", "All pool noodles used on a ROBOT must be the same",
                                        "is deformation and a violation of C."), "IS", "req.r408-c-same", "box",
       item="C", rows=["req.r408-c-same", "limit.r408-c-unmodified"]),
    st("st.r408-d-1", "R408", "be covered with a rugged, smooth cloth.", "MUST", "thing.bumper-cloth", "be covered",
       item="D", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-d-cloth"]),
    st("st.r408-d-2", "R408", "(multiple layers of cloth and seams are permitted if needed to accommodate R405 and/or R406, "
       "provided the cross section in Figure 9-7 is not significantly altered).", "MAY", "thing.bumper-cloth", "layer",
       item="D", rows=["req.r408-d-cloth"]),
    st("st.r408-d-3", "R408", rule_text("R408", "Silk and bedding are not considered rugged cloths",
                                        "corners and seams of BUMPERS."), "IS", "req.r408-d-cloth", "box", item="D",
       rows=["req.r408-d-cloth"]),
    st("st.r408-d-4", "R408", "The cloth must completely enclose all exterior surfaces of the wood and pool noodle material "
       "when the BUMPER is installed on the ROBOT.", "MUST", "thing.bumper-cloth", "enclose", item="D",
       demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-d-enclose"]),
    st("st.r408-d-5", "R408", "The fabric covering the BUMPERS must be solid in color.", "MUST", "thing.bumper-cloth",
       "be solid", item="D", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-d-solid-color"]),
    st("st.r408-e-1", "R408", "optionally use metal angle, as shown in Figure 9-7 or other fasteners (e.g. staples, screws, "
       "adhesives, etc.) to clamp cloth.", "MAY", "thing.bumper-cloth-clamp", "clamp", item="E",
       rows=["thing.bumper-cloth-clamp", "limit.r408-b"]),
    st("st.r408-f-1", "R408", "optionally use metal brackets (i.e. angle or sheet metal) or other fasteners (e.g. staples, "
       "screws, adhesives, etc.) to attach BUMPER segments to each other (see Figure 9-6).", "MAY",
       "thing.bumper-segment-bracket", "attach", item="F", rows=["thing.bumper-segment-bracket", "limit.r408-b"]),
    st("st.r408-g-1", "R408", "must attach to the FRAME PERIMETER of the ROBOT with a rigid fastening system to form a "
       "tight, robust connection to the main structure/frame (e.g. not attached with hook-and-loop tape, tape, or cable "
       "ties). The attachment system must be designed to withstand vigorous game play.", "MUST", "thing.bumpers",
       "attach", item="G", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r408-g-attach"]),
    st("st.r408-g-2", "R408", "All removable fasteners (e.g. bolts, locking pins, pip-pins, etc.) will be considered part of "
       "the BUMPERS.", "IS", "thing.bumper-removable-fastener", "part of", item="G",
       rows=["thing.bumper-removable-fastener"]),
]
add_rows("st.g104-1", "thing.bumper-segment")

REQ_R409 = req("req.r409", "Fill BUMPER corners", (R409,), BUMPERS, Must.MUST, when=INSP, judged=IJ)
SEGMENT_END = part("thing.bumper-segment-end-backed", "end of a BUMPER wood segment backed by the FRAME PERIMETER",
                   (R410,), part_of=(BACKING,))
SEGMENT_END_GAP = dim("dim.bumper-end-backing-gap", "≤¼ in. gap", (R410,), SEGMENT_END, Measure.DISTANCE,
                      Band(nominal=NS, least=NS, most=Length(Fraction(1, 4), "in"), exactness=Exactness.EXACT),
                      own(FRAME_PERIMETER))
BACKING_GAP = part("thing.bumper-backing-gap", "gap between the backing material and the frame", (R410,),
                   part_of=(BACKING,))
R410_ROWS = [
    limit("limit.r410-ends", "at least ½ in. at each end backed by the FRAME PERIMETER", (R410,), SEGMENT_END,
          Measure.LENGTH, least=Length(Fraction(1, 2), "in"), when=INSP, judged=IJ),
    limit("limit.r410-gap", "a gap not greater than ¼ in. deep or not more than 8 in. wide", (R410,), BACKING_GAP,
          Measure.DEPTH, most=Length(Fraction(1, 4), "in"), per=(Per.EACH_ITEM, BACKING_GAP),
          conditions=(Measured(subject=BACKING_GAP, measure=Measure.WIDTH, basis=Basis.MEASURED, per=(BACKING_GAP,),
                               least=Length(8, "in"), most=Unbounded.UNBOUNDED, edges=Edges.BREAKS),),
          when=INSP, judged=IJ),
]
# READING: R410 "a minimum of ½ in. at each end of each BUMPER wood segment must be backed by the FRAME PERIMETER (≤¼ in.
# gap)": the backed end is the part whose gap to the frame is at most ¼ in. (a Dimension that defines the part), at least
# ½ in. long. "'Ends' exclude hard BUMPER parts which extend past the FRAME PERIMETER permitted by R408-B": the backed
# end is on the wood along the frame. "any gap ... must not be greater than ¼ in. deep or not more than 8 in. wide": a
# DEPTH Limit binding only a gap wider than 8 in. (`patterns a gap no deeper than A or no wider than B`), the same gap.
ST += [
    st("st.r409-1", "R409", "Corner joints between BUMPERS must be filled with pool noodle material.", "MUST",
       "thing.bumpers", "be filled", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r409"]),
    st("st.r409-2", "R409", "Examples of implementation are shown in Figure 9-8.", "IS", "req.r409", "figure",
       rows=["req.r409"]),
    st("st.r410-1", "R410", "BUMPERS must be supported by the structure/frame of the ROBOT (see Figure 9-9). To be "
       "considered supported, a minimum of ½ in. (~13 mm) at each end of each BUMPER wood segment must be backed by the "
       "FRAME PERIMETER (≤¼ in. gap, ~6mm).", "MUST", "thing.bumper-segment-end-backed", "be backed", measure="LENGTH",
       number=num("1/2", None, "in"), when=["INSPECTION"],
       rows=["limit.r410-ends", "thing.bumper-segment-end-backed", "dim.bumper-end-backing-gap"]),
    st("st.r410-2", "R410", "“Ends” exclude hard BUMPER parts which extend past the FRAME PERIMETER permitted by R408-B.",
       "IS", "thing.bumper-segment-end-backed", "exclude", rows=["thing.bumper-segment-end-backed"]),
    st("st.r410-3", "R410", "Additionally, any gap between the backing material and the frame: ... must not be greater than "
       "¼ in. (~6 mm) deep or ... not more than 8 in. (~20 cm) wide", "MUST", "thing.bumper-backing-gap", "be deep",
       measure="DEPTH", number=num(None, "1/4", "in"), conditions=[("AMOUNT", "not more than 8 in. (~20 cm) wide")],
       when=["INSPECTION"], rows=["limit.r410-gap", "thing.bumper-backing-gap"]),
    st("st.r410-4", "R410", rule_text("R410", "The intent of this rule is to make sure",
                                      "are not considered “structure/frame” of the ROBOT."), "IS", "limit.r410-ends",
       "box", rows=["limit.r410-ends"]),
]

# ---- 9.5 Motors and actuators
import re as _re  # noqa: E402

T9_1 = table_source("Table 9-1", "Table 9-1")
T9_2 = table_source("Table 9-2", "Table 9-2")
MOTOR = part("thing.motor-or-actuator", "motor or actuator", (R501,))
COTS_COMPUTER = part("thing.cots-computing-device", "COTS computing device", (R501, T9_1, R602))
COTS_SENSOR = part("thing.cots-sensor", "COTS sensor", (R501, T9_1))
# Table 9-2's load rows, by the names Table 9-1 prints (READING: "VEXpro BAG" in Table 9-2 is Table 9-1's "VEX BAG";
# "WCP RS775 Pro" is "West Coast Products RS775 Pro"; "NeveRest" "AndyMark NeveRest"; "Snow Blower Motor" "AndyMark
# Snow Blower Motor"; "KOP Automotive Motors" "Current/former KOP automotive motors"; "CTR Electronics/VEX Falcon 500"
# "CTR Electronics/VEX Robotics Falcon 500"; "Nidec Dynamo BLDC Motor w/ Controller" "Nidec Dynamo BLDC Motor": one Thing
# per kind, labelled as Table 9-1 prints it, `patterns same kind`).
T92_ROW_OF = {  # Table 9-1 motor name -> Table 9-2 row number (1-4)
    "AndyMark RedLine Motor": 1, "Banebots": 1, "CIM": 1, "REV Robotics NEO Brushless": 1, "REV Robotics NEO 550": 1,
    "VEX Mini-CIM": 1, "West Coast Products RS775 Pro": 1, "AndyMark 9015": 2, "VEX BAG": 2, "AndyMark PG": 3,
    "Current/former KOP automotive motors": 3, "AndyMark NeveRest": 3, "AndyMark Snow Blower Motor": 3,
    "REV Robotics HD Hex": 3, "CTR Electronics/VEX Robotics Falcon 500": 4, "Nidec Dynamo BLDC Motor": 4,
    "Playing with Fusion Venom": 4}
T92_HOLDERS = {1: (MOTOR_CONTROLLER,), 2: (MOTOR_CONTROLLER,), 3: (MOTOR_CONTROLLER, RELAY_MODULE),
               4: (MOTOR_CONTROLLER,)}


def _slug(text: str) -> str:
    return _re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


MOTOR_KINDS: dict[str, Thing] = {}   # motor name -> GROUPING of its part numbers
MOTOR_ITEMS: list[Thing] = []
for _row in table_rows("Table 9-1")[1:18]:
    _name = _row["values"][0]
    _items = [part(f"thing.motor-{_slug(pn)}", f"{_name} {pn}"[:100], (R501, T9_1, R504, T9_2),
                   part_of=(ROBOT, *T92_HOLDERS[T92_ROW_OF[_name]]))
              for _cell in _row["cells"][1:] for pn in _cell["entries"]]
    MOTOR_ITEMS += _items
    MOTOR_KINDS[_name] = thing(f"thing.motor-kind-{_slug(_name)}", _name, (R501, T9_1), ThingKind.GROUPING, ER, NS,
                               members=tuple(_items))
# READING: Table 9-1 lists part numbers per motor name; a part number is a name, so each is a Thing (`patterns only`),
# grouped by motor name; "am-2161 (alt. PN am-2765)" is one item under either number (one Thing). Each part is part_of
# every power regulating device Table 9-2 lets it sit on (R504), so per-holder counts see it.
SOLENOID = part("thing.electrical-solenoid-actuator", "electrical solenoid actuator", (R501, T9_1, R504, T9_2),
                part_of=(ROBOT, MOTOR_CONTROLLER, RELAY_MODULE, PNEUMATICS_CHANNEL))
FAN = part("thing.fan", "fan", (R501, T9_1, R621), part_of=(ROBOT, BRANCH_CIRCUIT))
HDD_MOTOR = part("thing.hard-drive-motor", "hard drive motor", (R501, T9_1), part_of=(COTS_COMPUTER,))
VIBRATION_MOTOR = part("thing.vibration-or-autofocus-motor", "vibration or autofocus motor", (R501, T9_1),
                       part_of=(COTS_COMPUTER,))
SERVO = part("thing.servo", "PWM COTS servo", (R501, T9_1, R505), part_of=(ROBORIO_PWM, SPARTAN_PWM, SERVO_MODULE))
SENSOR_MOTOR = part("thing.sensor-motor", "motor integral to a COTS sensor", (R501, T9_1), part_of=(COTS_SENSOR,))
COMPRESSOR = part("thing.compressor", "compressor", (R501, T9_1, R504, T9_2, R806),
                  part_of=(ROBOT, RELAY_MODULE, PNEUMATICS_COMPRESSOR_OUT))
VIBRATION_FACTORY = state("ach.vibration-motor-factory-installed", "factory installed, resident in a COTS computing device",
                          (R501, T9_1), Actor.PART, involves=(VIBRATION_MOTOR,), judged=IJ)
SENSOR_UNMODIFIED = state("ach.sensor-not-modified", "COTS sensor not modified except to facilitate mounting", (R501, T9_1),
                          Actor.PART, involves=(SENSOR_MOTOR,), judged=IJ)
REQ_R501 = req("req.r501", "Allowable motors", (R501, T9_1), ROBOT, Must.ONLY_THESE, among=(MOTOR,),
               involves=tuple(own(x) for x in MOTOR_ITEMS) + (own(SOLENOID), own(FAN), own(HDD_MOTOR),
                                                              own(VIBRATION_FACTORY), own(SERVO), own(SENSOR_UNMODIFIED),
                                                              own(COMPRESSOR)),
               when=INSP, judged=IJ)
R501_LIMITS = [
    limit("limit.r501-solenoid-stroke", "solenoid stroke no greater than 1 in. (nominal)", (R501, T9_1), SOLENOID,
          Measure.TRAVEL, basis=Basis.STATED_BY_MAKER, most=Length(1, "in"), when=INSP, judged=IJ),
    limit("limit.r501-solenoid-power", "solenoid rated input power no greater than 10 W at 12 V", (R501, T9_1), SOLENOID,
          Measure.POWER, basis=Basis.STATED_BY_MAKER, most=Power(10),
          conditions=(Measured(subject=SOLENOID, measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,),
                               least=Voltage(12), most=Voltage(12), edges=Edges.ALLOWED),), when=INSP, judged=IJ),
    limit("limit.r501-fan-size", "fan no greater than 120mm (nominal) size", (R501, T9_1), FAN, Measure.WIDTH,
          basis=Basis.STATED_BY_MAKER, most=Length(120, "mm"), when=INSP, judged=IJ),
    limit("limit.r501-fan-power", "fan rated input power no greater than 10 W at 12 V", (R501, T9_1), FAN, Measure.POWER,
          basis=Basis.STATED_BY_MAKER, most=Power(10),
          conditions=(Measured(subject=FAN, measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,),
                               least=Voltage(12), most=Voltage(12), edges=Edges.ALLOWED),), when=INSP, judged=IJ),
    limit("limit.r501-fan-24v", "a fan used at 24V approved by the manufacturer for 24V", (R501, T9_1), FAN,
          Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, least=Voltage(24),
          conditions=(Measured(subject=FAN, measure=Measure.VOLTAGE, basis=Basis.MEASURED, per=(Per.EACH_ITEM,),
                               least=Voltage(24), most=Unbounded.UNBOUNDED, edges=Edges.ALLOWED),), when=INSP, judged=IJ),
    limit("limit.r501-servo-cost", "PWM COTS servos with a retail cost < $75", (R501, T9_1), SERVO, Measure.COST,
          most=Money(75), edges=Edges.BREAKS, when=INSP, judged=IJ),
    limit("limit.r501-compressor-count", "1 compressor", (R501, T9_1, R804, R806), COMPRESSOR, Measure.COUNT,
          most=Count(1), per=(Per.EACH_ROBOT,), when=(Stage.ALWAYS,), judged=IJ),
]
# READING: R501 "The only motors and actuators permitted include the following (in any quantity)": an allow-list among
# motors and actuators. The qualified rows: ratings the maker states ("(nominal) stroke", "rated electrical input power
# ... continuous duty at 12 volts": the voltage a Measured condition, `patterns stall`); "if qualifying actuator is then
# used at 24V, it must be approved by the manufacturer for use at 24V": the rated voltage at least 24 V when it is run at
# 24 V; "retail cost < $75" (edges BREAKS); "factory installed ... resident in COTS computing devices" and "provided the
# device is not modified except to facilitate mounting" judged part states on the list; "1 compressor": one COUNT
# Limit, which R804-K and R806 ("1 onboard compressor only", throughout an event) state as well (the wider time).
ST += [
    st("st.r501-1", "R501", "The only motors and actuators permitted include the following (in any quantity):",
       "ONLY_THESE", "thing.robot", "use", among=["thing.motor-or-actuator"],
       object=[f"{x.id}:OWN" for x in MOTOR_ITEMS] + ["thing.electrical-solenoid-actuator:OWN", "thing.fan:OWN",
                                                       "thing.hard-drive-motor:OWN",
                                                       "ach.vibration-motor-factory-installed:OWN", "thing.servo:OWN",
                                                       "ach.sensor-not-modified:OWN", "thing.compressor:OWN"],
       when=["INSPECTION"], rows=["req.r501", "thing.motor-or-actuator"] + [l_.id for l_ in R501_LIMITS]
       + [k_.id for k_ in MOTOR_KINDS.values()]
       + ["thing.cots-computing-device", "thing.cots-sensor", "thing.sensor-motor", "thing.vibration-or-autofocus-motor"]),
] + [
    st(f"st.table-9-1-{n}", "Table 9-1", _row["quote"], "IS", MOTOR_KINDS[_row["values"][0]].id, "allowed",
       object=["req.r501"],
       rows=[MOTOR_KINDS[_row["values"][0]].id] + [m.id for m in MOTOR_KINDS[_row["values"][0]].members])
    for n, _row in enumerate(table_rows("Table 9-1")[1:18], 1)
] + [
    st("st.table-9-1-18", "Table 9-1", table_rows("Table 9-1")[18]["quote"], "MUST", "thing.electrical-solenoid-actuator",
       "stroke", measure="TRAVEL", number=num(None, "1", "in"), when=["INSPECTION"],
       rows=["thing.electrical-solenoid-actuator", "limit.r501-solenoid-stroke"]),
    st("st.table-9-1-19", "Table 9-1", "rated electrical input power no greater than 10 watts (W) continuous duty at 12 "
       "volts (VDC)", "MUST", "thing.electrical-solenoid-actuator", "rated power", measure="POWER",
       number=num(None, "10", "W"), conditions=[("AMOUNT", "at 12 volts (VDC)")], when=["INSPECTION"],
       rows=["limit.r501-solenoid-power", "limit.r501-fan-power"]),
    st("st.table-9-1-20", "Table 9-1", "Fans, no greater than 120mm (nominal) size", "MUST", "thing.fan", "size",
       measure="WIDTH", number=num(None, "120", "mm"), when=["INSPECTION"], rows=["thing.fan", "limit.r501-fan-size"]),
    st("st.table-9-1-21", "Table 9-1", "(if qualifying actuator is then used at 24V, it must be approved by the "
       "manufacturer for use at 24V)", "MUST", "thing.fan", "be approved", measure="VOLTAGE", number=num("24", None, "V"),
       conditions=[("AMOUNT", "used at 24V")], when=["INSPECTION"], rows=["limit.r501-fan-24v"]),
    st("st.table-9-1-22", "Table 9-1", table_rows("Table 9-1")[20]["quote"], "IS", "thing.hard-drive-motor", "allowed",
       rows=["thing.hard-drive-motor", "thing.cots-computing-device"]),
    st("st.table-9-1-23", "Table 9-1", table_rows("Table 9-1")[21]["quote"], "IS", "ach.vibration-motor-factory-installed",
       "allowed", rows=["thing.vibration-or-autofocus-motor", "ach.vibration-motor-factory-installed"]),
    st("st.table-9-1-24", "Table 9-1", table_rows("Table 9-1")[22]["quote"], "MUST", "thing.servo", "cost",
       measure="COST", number=num(None, "75", "USD", "BREAKS"), when=["INSPECTION"],
       rows=["thing.servo", "limit.r501-servo-cost"]),
    st("st.table-9-1-25", "Table 9-1", table_rows("Table 9-1")[23]["quote"], "IS", "ach.sensor-not-modified", "allowed",
       rows=["thing.sensor-motor", "thing.cots-sensor", "ach.sensor-not-modified"]),
    st("st.table-9-1-26", "Table 9-1", table_rows("Table 9-1")[24]["quote"], "MUST", "thing.compressor", "be",
       measure="COUNT", number=num(None, "1", "items"), when=["ALWAYS"],
       rows=["thing.compressor", "limit.r501-compressor-count"]),
    st("st.r501-2", "R501", rule_text("R501", "For servos, note that the roboRIO", "Understanding Current Draw."), "IS", "",
       "advice", scope="OUT_NOT_A_RULE"),
    st("st.r501-3", "R501", "AndyMark PG Gearmotors are sold with labeling based on the entire assembly. Assemblies "
       "labeled am-3651 through am-3656 contain legal motors specified in the table above. These motors may be used with "
       "or without the provided gearbox.", "IS", "thing.motor-kind-andymark-pg", "labelled",
       rows=["thing.motor-kind-andymark-pg"]),
]
# READING: R501's box "Assemblies labeled am-3651 through am-3656 contain legal motors specified in the table above":
# the motors inside are AndyMark PG motors already on the list (no new item).

# R502 Don't modify motors (mostly)
MOTOR_MOUNT = part("thing.motor-mounting-and-shaft", "motor mounting brackets and output shaft/interface", (R502,),
                   part_of=(MOTOR,))
MOTOR_LEADS = part("thing.motor-electrical-leads", "motor electrical leads", (R502,), part_of=(MOTOR,))
WINDOW_PINS = part("thing.window-motor-locking-pins", "locking pins on the window motors (262100-3030, 262100-3040)",
                   (R502,), part_of=(MOTOR,))
KOP_HOUSING = part("thing.kop-motor-connector-housing", "connector housings on KOP automotive motors", (R502,),
                   part_of=(MOTOR,))
NIDEC_HARNESS = part("thing.nidec-wiring-harness", "Nidec Dynamo BLDC Motor wiring harness", (R502,), part_of=(MOTOR,))
FALCON_SCREWS = part("thing.falcon-plug-screws", "#10-32 plug screws on the Falcon 500", (R502,), part_of=(MOTOR,))
MOTOR_TERMINALS = part("thing.motor-electrical-terminals", "motor electrical terminals (insulation)", (R502,),
                       part_of=(MOTOR,))
REQ_R502 = req("req.r502", "Don't modify motors (mostly)", (R502,), ROBOT, Must.MUST_NOT,
               involves=(own(MOTOR), own(SERVO), own(SOLENOID)),
               excludes=tuple(own(x) for x in (MOTOR_MOUNT, MOTOR_LEADS, WINDOW_PINS, KOP_HOUSING, NIDEC_HARNESS, FALCON_SCREWS,
                                         MOTOR_TERMINALS)),
               when=INSP, judged=IJ)
# READING: R502 "must not be modified ... except as follows": a judged MUST_NOT; the parts its exceptions name (A
# brackets and shaft, B leads, C window-motor locking pins, D KOP connector housings, F the Nidec harness, H Falcon plug
# screws, I terminals) are `excludes`; kinds of work it allows (E servos as the maker specifies, G minimal labeling, J
# repairs keeping performance, K maintenance the maker recommends) stay in the quote (`patterns modif`).
ST += [
    st("st.r502-1", "R502", "The integral mechanical and electrical system of any motor must not be modified. Motors, "
       "servos, and electric solenoids used on the ROBOT shall not be modified in any way, except as follows:",
       "MUST_NOT", "thing.robot", "modify", demand=["JUDGED"],
       object=["thing.motor-or-actuator:OWN", "thing.servo:OWN", "thing.electrical-solenoid-actuator:OWN"],
       exceptions=[("LEFT_OUT", "A-K")], when=["INSPECTION"], rows=["req.r502"]),
] + [
    st(f"st.r502-{x.lower()}-1", "R502", q, "MAY", "req.r502", "modify", item=x, rows=r_)
    for x, q, r_ in (
        ("A", "The mounting brackets and/or output shaft/interface may be modified to facilitate the physical connection "
              "of the motor to the ROBOT and actuated part.", ["thing.motor-mounting-and-shaft", "req.r502"]),
        ("B", "The electrical leads may be trimmed to length as necessary and connectors or splices to additional wiring "
              "may be added.", ["thing.motor-electrical-leads"]),
        ("C", "The locking pins on the window motors (P/N 262100-3030 and 262100-3040) may be removed.",
         ["thing.window-motor-locking-pins"]),
        ("D", "The connector housings on KOP automotive motors listed in Table 9-1 may be modified to facilitate lead "
              "connections.", ["thing.kop-motor-connector-housing"]),
        ("E", "Servos may be modified as specified by the manufacturer (e.g. re-programming or modification for continuous "
              "rotation).", ["req.r502"]),
        ("F", "The wiring harness of the Nidec Dynamo BLDC Motor may be modified as documented by FIRST in Nidec Dynamo "
              "BLDC Motor with Controller.", ["thing.nidec-wiring-harness"]),
        ("G", "Minimal labeling may be applied to indicate device purpose, connectivity, functional performance, etc.",
         ["req.r502"]),
        ("H", "Any number of #10-32 plug screws may be removed from the Falcon 500.", ["thing.falcon-plug-screws"]),
        ("I", "Insulation may be applied to electrical terminals.", ["thing.motor-electrical-terminals"]),
        ("J", "Repairs, provided the performance and specifications are unchanged.", ["req.r502"]),
        ("K", "Maintenance recommended by the manufacturer.", ["req.r502"]))
] + [
    st("st.r502-2", "R502", rule_text("R502", "The intent of this rule is to allow teams",
                                      "the structural integrity of any motor."), "IS", "req.r502", "intent",
       rows=["req.r502"]),
]

# R503 power regulating devices
ACTUATORS = thing("thing.actuators", "actuators", (R503,), ThingKind.GROUPING, ER, NS,
                  members=(*MOTOR_ITEMS, SOLENOID, COMPRESSOR))
PRD = part("thing.power-regulating-device", "power regulating device for actuators", (R503,))
PRD_MODELS = {}
AD_VARIANTS = [part(f"thing.prd-automation-direct-{v.lower()}", f"Automation Direct Relay {a_}A (*{v}*) ({pn})",
                    (R503, R621), part_of=(ROBOT, BRANCH_CIRCUIT))
               for v, a_, pn in (("6M12", 12, "AD-SSR6M12-DC-200D"), ("6M25", 25, "AD-SSRM6M25-DC-200D"),
                                 ("6M40", 40, "AD-SSR6M40-DC-200D"))]
for _x, _lab, _parts in (
        ("dmc-60", "DMC 60/DMC 60c Motor Controller (P/N 410-334-1, 410-334-2)", (MOTOR_CONTROLLER,)),
        ("jaguar", "Jaguar Motor Controller (P/N MDL-BDC, MDL-BDC24, and 217-3367)", (MOTOR_CONTROLLER,)),
        ("nidec-controller", "Nidec Dynamo, BLDC Motor with Controller (P/N 840205-000, am-3740)", (MOTOR_CONTROLLER,)),
        ("sd540", "SD540 Motor Controller (P/N SD540x1, x2, x4, SD540Bx1, Bx2, Bx4, SD540C)", (MOTOR_CONTROLLER,)),
        ("spark", "Spark Motor Controller (P/N REV-11-1200)", (MOTOR_CONTROLLER,)),
        ("spark-max", "Spark MAX Motor Controller (P/N REV-11-2158)", (MOTOR_CONTROLLER,)),
        ("talon-fx", "Talon FX Motor Controller (P/N 217-6515, 19-708850, am-6515, am-6515_Short)", (MOTOR_CONTROLLER,)),
        ("talon", "Talon Motor Controller (P/N CTRE_Talon, CTRE_Talon_SR, and am-2195)", (MOTOR_CONTROLLER,)),
        ("talon-srx", "Talon SRX Motor Controller (P/N 217-8080, am-2854, 14-838288)", (MOTOR_CONTROLLER,)),
        ("venom-controller", "Venom Motor with Controller (P/N BDC-10001)", (MOTOR_CONTROLLER,)),
        ("victor-884", "Victor 884 Motor Controller (P/N VICTOR-884-12/12)", (MOTOR_CONTROLLER,)),
        ("victor-888", "Victor 888 Motor Controller (P/N 217-2769)", (MOTOR_CONTROLLER,)),
        ("victor-sp", "Victor SP Motor Controller (P/N 217-9090, am-2855, 14-868380)", (MOTOR_CONTROLLER,)),
        ("victor-spx", "Victor SPX Motor Controller (P/N 217-9191, 17-868388, am-3748)", (MOTOR_CONTROLLER,)),
        ("spike", "Spike H-Bridge Relay (P/N 217-0220 and SPIKE-RELAY-H)", (RELAY_MODULE,)),
        ("automation-direct", "Automation Direct Relay (P/N AD-SSR6M12-DC-200D, AD-SSRM6M25-DC-200D, AD-SSR6M40-DC-200D)",
         (RELAY_MODULE,)),
        ("pdh-switched-channel", "Power Distribution Hub (PDH) switched channel (P/N REV-11-1850)", (RELAY_MODULE,)),
        ("pcm", "Pneumatics Control Module (P/N am-2858, 217-4243)", (PNEUMATICS_CONTROLLER,)),
        ("ph", "Pneumatic Hub (P/N REV-11-1852)", (PNEUMATICS_CONTROLLER,))):
    if _x == "automation-direct":
        PRD_MODELS[_x] = thing(f"thing.prd-{_x}", _lab[:100], (R503,), ThingKind.GROUPING, ER, NS, members=AD_VARIANTS)
    elif _x == "spike":
        PRD_MODELS[_x] = part(f"thing.prd-{_x}", _lab, (R503, R621), part_of=(ROBOT, BRANCH_CIRCUIT))
    else:
        PRD_MODELS[_x] = part(f"thing.prd-{_x}", _lab, (R503,))
JAGUAR_PWM = state("ach.jaguar-pwm-only", "Jaguar connected to PWM only", (R503,), Actor.PART,
                   involves=(PRD_MODELS["jaguar"],), judged=IJ)
REQ_R503_LIST = req("req.r503", "Power (most) actuators off of approved devices", (R503,), ROBOT, Must.ONLY_THESE,
                    among=(PRD,), involves=tuple(own(m) for k, m in PRD_MODELS.items() if k != "jaguar")
                    + (own(JAGUAR_PWM),), when=INSP, judged=IJ)
REQ_R503_CONTROLLED = req("req.r503-controlled", "each actuator controlled by a power regulating device", (R503,), ROBOT,
                          Must.MUST, involves=(own(ACTUATORS),), excludes=(own(SERVO), own(FAN), own(SENSOR_MOTOR)), when=INSP,
                          judged=IJ)
INTEGRAL = (("talon-fx", "CTR Electronics/VEX Robotics Falcon 500"), ("nidec-controller", "Nidec Dynamo BLDC Motor"),
            ("venom-controller", "Playing with Fusion Venom"))
R503_INTEGRAL = []
for _c, _m in INTEGRAL:
    R503_INTEGRAL.append(req(f"req.r503-{_c}-only", f"{PRD_MODELS[_c].label[:60]} controls its integral motor only",
                             (R503, R504, T9_2), PRD_MODELS[_c], Must.ONLY_THESE, among=(MOTOR,),
                             involves=tuple(own(x) for x in MOTOR_KINDS[_m].members), when=INSP, judged=IJ))
    for _mi in MOTOR_KINDS[_m].members:
        R503_INTEGRAL.append(req(f"req.r504-{_mi.id.split('.')[1]}-integrated-only",
                                 f"{_mi.label[:60]}: integrated controller only", (R504, T9_2), _mi, Must.ONLY_THESE,
                                 among=(PRD,), involves=(own(PRD_MODELS[_c]),), when=INSP, judged=IJ))
CUSTOM_CIRCUIT = part("thing.custom-circuit", "CUSTOM CIRCUIT", (R614, R504, T9_2, R621, glossary("CUSTOM CIRCUIT")),
                      part_of=(ROBOT, MOTOR_CONTROLLER, RELAY_MODULE, PNEUMATICS_CONTROLLER, BRANCH_CIRCUIT,
                               VRM_12V_2A))
PDH_SWITCHED_ONLY = req("req.r503-pdh-switched-channel-only", "PDH switched channel for CUSTOM CIRCUITS only", (R503,),
                        PRD_MODELS["pdh-switched-channel"], Must.ONLY_THESE, among=(MOTOR, CUSTOM_CIRCUIT),
                        involves=(own(CUSTOM_CIRCUIT),), when=INSP, judged=IJ)
NO_BIDIRECTIONAL = req("req.r503-automation-direct-not-together", "Automation Direct Relays not wired together",
                       (R503, R504), PRD_MODELS["automation-direct"], Must.MUST_NOT, when=INSP, judged=IJ)
# READING: R503 "The only power regulating devices for actuators permitted include": an allow-list of models among
# power regulating devices (a model with its part numbers is a name: one Thing per lettered model). "connected to PWM
# only" (Jaguar) a judged part state on the list. "to control integral actuator only", "for controlling integral Falcon
# 500 only", "for controlling integral motor only" (and Table 9-2's "integrated controller only"): an allow-list each
# way (`patterns only`): the controller ranges over motors (its own), the motor over power regulating devices (its
# own). "PDH switched channel ... for controlling non-actuator CUSTOM CIRCUITS only": its list among motors and CUSTOM
# CIRCUITS holds only CUSTOM CIRCUITS. "With the exception of servos, fans, or motors integral to sensors ..., each
# actuator must be controlled by a power regulating device": a judged MUST on the actuators, those three left out.
ST += [
    st("st.r503-1", "R503", "With the exception of servos, fans, or motors integral to sensors of COTS computing devices "
       "permitted in R501, each actuator must be controlled by a power regulating device.", "MUST", "thing.actuators",
       "be controlled", demand=["JUDGED"], exceptions=[("LEFT_OUT", "servos, fans, or motors integral to sensors")],
       when=["INSPECTION"], rows=["req.r503-controlled", "thing.actuators"]),
    st("st.r503-2", "R503", "The only power regulating devices for actuators permitted on the ROBOT include:", "ONLY_THESE",
       "thing.robot", "use", among=["thing.power-regulating-device"],
       object=[f"thing.prd-{k}:OWN" for k in PRD_MODELS if k != "jaguar"] + ["ach.jaguar-pwm-only:OWN",
               "thing.motor-controller", "thing.relay-module", "thing.pneumatics-controller"],
       when=["INSPECTION"], rows=["req.r503", "thing.power-regulating-device"] + [m.id for m in PRD_MODELS.values()]
       + [v.id for v in AD_VARIANTS]),
    st("st.r503-3", "R503", "Jaguar Motor Controller (P/N MDL-BDC, MDL-BDC24, and 217-3367) connected to PWM only,", "IS",
       "ach.jaguar-pwm-only", "allowed", item="A", rows=["ach.jaguar-pwm-only"]),
    st("st.r503-4", "R503", "Nidec Dynamo, BLDC Motor with Controller to control integral actuator only (P/N 840205-000, "
       "am-3740)", "ONLY_THESE", "thing.prd-nidec-controller", "control", item="A", among=["thing.motor-or-actuator"],
       object=[f"{x.id}:OWN" for x in MOTOR_KINDS["Nidec Dynamo BLDC Motor"].members], when=["INSPECTION"],
       rows=["req.r503-nidec-controller-only"]),
    st("st.r503-5", "R503", "Talon FX Motor Controller (P/N 217-6515, 19-708850, am-6515, am-6515_Short) for controlling "
       "integral Falcon 500 only,", "ONLY_THESE", "thing.prd-talon-fx", "control", item="A",
       among=["thing.motor-or-actuator"],
       object=[f"{x.id}:OWN" for x in MOTOR_KINDS["CTR Electronics/VEX Robotics Falcon 500"].members],
       when=["INSPECTION"], rows=["req.r503-talon-fx-only"]),
    st("st.r503-6", "R503", "Venom Motor with Controller (P/N BDC-10001) for controlling integral motor only,",
       "ONLY_THESE", "thing.prd-venom-controller", "control", item="A", among=["thing.motor-or-actuator"],
       object=[f"{x.id}:OWN" for x in MOTOR_KINDS["Playing with Fusion Venom"].members], when=["INSPECTION"],
       rows=["req.r503-venom-controller-only"]),
    st("st.r503-7", "R503", "Power Distribution Hub (PDH) switched channel (P/N REV-11-1850) for controlling non-actuator "
       "CUSTOM CIRCUITS only,", "ONLY_THESE", "thing.prd-pdh-switched-channel", "control", item="B",
       among=["thing.motor-or-actuator", "thing.custom-circuit"], object=["thing.custom-circuit:OWN"],
       when=["INSPECTION"], rows=["req.r503-pdh-switched-channel-only"]),
    st("st.r503-8", "R503", "Note: The Automation Direct Relays are single directional. Per R504 they may not be wired "
       "together in an attempt to provide bi-directional control.", "MUST_NOT", "thing.prd-automation-direct",
       "be wired together", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r503-automation-direct-not-together"]),
]

# R504 Table 9-2: what each power regulating device may control
VALVE = part("thing.pneumatic-solenoid-valve", "pneumatic solenoid valve", (R504, T9_2, R804),
             part_of=(ROBOT, RELAY_MODULE, PNEUMATICS_CHANNEL))
LOADS = thing("thing.electrical-loads", "electrical load", (R504, T9_2), ThingKind.GROUPING, ER, NS,
              members=(*MOTOR_ITEMS, COMPRESSOR, VALVE, SOLENOID, CUSTOM_CIRCUIT))
ROW_ITEMS = {k: tuple(m for name, r_ in T92_ROW_OF.items() if r_ == k for m in MOTOR_KINDS[name].members)
             for k in (1, 2, 3, 4)}
MC_PLAIN = thing("thing.loads-mc-unnoted", "motors a motor controller controls with no note (Table 9-2 row 1)",
                 (R504, T9_2), ThingKind.GROUPING, ER, NS, members=ROW_ITEMS[1])
UP_TO_2 = thing("thing.loads-up-to-2-per-controller", "motors up to 2 per controller (Table 9-2 rows 2-3)",
                (R504, T9_2), ThingKind.GROUPING, ER, NS, members=ROW_ITEMS[2] + ROW_ITEMS[3])
RELAY_PLAIN = thing("thing.loads-relay-unnoted", "loads a relay module controls with no note (row 3 motors, compressor)",
                    (R504, T9_2), ThingKind.GROUPING, ER, NS, members=ROW_ITEMS[3] + (COMPRESSOR,))
PER_CHANNEL = thing("thing.loads-1-per-channel", "pneumatic solenoid valves and electric solenoids", (R504, T9_2),
                    ThingKind.GROUPING, ER, NS, members=(VALVE, SOLENOID))


def _count(subject, holder, most_=None, least_=None):
    return Measured(subject=subject, measure=Measure.COUNT, basis=Basis.MEASURED, per=(holder,),
                    least=least_ if least_ is not None else Unbounded.UNBOUNDED,
                    most=most_ if most_ is not None else Unbounded.UNBOUNDED, edges=Edges.ALLOWED)


R504_ROWS = [
    limit("limit.r504-mc-default", "a motor controller with an un-noted motor controls only 1 load", (R504, T9_2), LOADS,
          Measure.COUNT, most=Count(1), per=(MOTOR_CONTROLLER,), conditions=(_count(MC_PLAIN, MOTOR_CONTROLLER,
                                                                                    least_=Count(1)),),
          when=INSP, judged=IJ),
    limit("limit.r504-mc-up-to-2", "up to 2 per controller", (R504, T9_2), UP_TO_2, Measure.COUNT, most=Count(2),
          per=(MOTOR_CONTROLLER,), when=INSP, judged=IJ),
    limit("limit.r504-relay-default", "a relay module with an un-noted load controls only 1 load", (R504, T9_2), LOADS,
          Measure.COUNT, most=Count(1), per=(RELAY_MODULE,), conditions=(_count(RELAY_PLAIN, RELAY_MODULE,
                                                                                least_=Count(1)),),
          when=INSP, judged=IJ),
    limit("limit.r504-pc-compressor", "a pneumatics controller's compressor output: 1 compressor", (R504, T9_2),
          COMPRESSOR, Measure.COUNT, most=Count(1), per=(PNEUMATICS_COMPRESSOR_OUT,), when=INSP, judged=IJ),
    limit("limit.r504-pc-1-per-channel", "1 per channel", (R504, T9_2), PER_CHANNEL, Measure.COUNT, most=Count(1),
          per=(PNEUMATICS_CHANNEL,), when=INSP, judged=IJ),
    req("req.r504-mc-loads", "what a motor controller may control", (R504, T9_2), MOTOR_CONTROLLER, Must.ONLY_THESE,
        among=(LOADS,), involves=tuple(own(m) for m in ROW_ITEMS[1] + ROW_ITEMS[2] + ROW_ITEMS[3] + ROW_ITEMS[4])
        + (own(SOLENOID), own(CUSTOM_CIRCUIT)), when=INSP, judged=IJ),
    req("req.r504-relay-loads", "what a relay module may control", (R504, T9_2), RELAY_MODULE, Must.ONLY_THESE,
        among=(LOADS,), involves=tuple(own(m) for m in ROW_ITEMS[3]) + (own(COMPRESSOR), own(VALVE), own(SOLENOID),
                                                                         own(CUSTOM_CIRCUIT)), when=INSP, judged=IJ),
    req("req.r504-pc-loads", "what a pneumatics controller may control", (R504, T9_2), PNEUMATICS_CONTROLLER,
        Must.ONLY_THESE, among=(LOADS,), involves=(own(COMPRESSOR), own(VALVE), own(SOLENOID), own(CUSTOM_CIRCUIT)),
        when=INSP, judged=IJ),
]
# READING: R504 "Unless otherwise noted, each power regulating device shall control 1 and only 1 electrical load" with
# Table 9-2 (`patterns unless noted`): outputs are the motor controller (one), the relay module (one), and the
# pneumatics controller's compressor output and its channels ("1 per channel"). A device with an un-noted ("Yes") load
# controls only that one (COUNT of all loads most 1, condition: an un-noted load on the same device); "up to 2 per
# controller" and "1 per channel" are their own counts; "(multiple)" bounds nothing. "No" cells: each device kind's
# allow-list among loads. "(integrated controller only)": R503's two-way lists, citing R504 too.
T92 = table_rows("Table 9-2")
ST += [
    st("st.r504-1", "R504", "Each power regulating device may control electrical loads per Table 9-2.", "ONLY_THESE",
       "thing.motor-controller", "control", among=["thing.electrical-loads"], when=["INSPECTION"],
       object=[m.id for m in LOADS.members] + [r.id for r in R503_INTEGRAL]
       + ["thing.motor-controller", "thing.relay-module", "thing.pneumatics-controller",
          "thing.pneumatics-controller-channel", "thing.pneumatics-compressor-output", "limit.r504-mc-up-to-2",
          "limit.r504-pc-1-per-channel", "req.r503-automation-direct-not-together", "thing.loads-1-per-channel",
          "thing.loads-up-to-2-per-controller"],
       rows=["req.r504-mc-loads", "req.r504-relay-loads", "req.r504-pc-loads", "thing.electrical-loads"]),
    st("st.r504-2", "R504", "Unless otherwise noted, each power regulating device shall control 1 and only 1 electrical "
       "load.", "MUST", "thing.electrical-loads", "control", measure="COUNT", number=num(None, "1", "items"),
       when=["INSPECTION"], rows=["limit.r504-mc-default", "limit.r504-relay-default", "limit.r504-pc-compressor",
                                  "thing.loads-mc-unnoted", "thing.loads-relay-unnoted"]),
    st("st.table-9-2-1", "Table 9-2", T92[1]["quote"], "IS", "thing.loads-mc-unnoted", "allowed",
       rows=["req.r504-mc-loads", "thing.loads-mc-unnoted", "limit.r504-mc-default", "thing.electrical-loads"]
       + [m.id for m in ROW_ITEMS[1]]),
    st("st.table-9-2-2", "Table 9-2", T92[2]["quote"], "MUST", "thing.loads-up-to-2-per-controller", "up to 2",
       measure="COUNT", number=num(None, "2", "items"), when=["INSPECTION"],
       rows=["limit.r504-mc-up-to-2", "thing.loads-up-to-2-per-controller"] + [m.id for m in ROW_ITEMS[2]]),
    st("st.table-9-2-3", "Table 9-2", T92[3]["quote"], "MUST", "thing.loads-up-to-2-per-controller", "up to 2",
       measure="COUNT", number=num(None, "2", "items"), when=["INSPECTION"],
       rows=["limit.r504-mc-up-to-2", "req.r504-relay-loads", "limit.r504-relay-default", "thing.loads-relay-unnoted"]
       + [m.id for m in ROW_ITEMS[3]]),
    st("st.table-9-2-4", "Table 9-2", T92[4]["quote"], "IS", "req.r503-talon-fx-only", "integrated controller only",
       rows=[r.id for r in R503_INTEGRAL] + [m.id for m in ROW_ITEMS[4]]),
    st("st.table-9-2-5", "Table 9-2", T92[5]["quote"], "MUST", "thing.compressor", "be controlled", measure="COUNT",
       number=num(None, "1", "items"), when=["INSPECTION"], rows=["limit.r504-pc-compressor", "req.r504-pc-loads"]),
    st("st.table-9-2-6", "Table 9-2", T92[6]["quote"], "MUST", "thing.loads-1-per-channel", "1 per channel",
       measure="COUNT", number=num(None, "1", "items"), when=["INSPECTION"],
       rows=["limit.r504-pc-1-per-channel", "thing.loads-1-per-channel", "thing.pneumatic-solenoid-valve"]),
    st("st.table-9-2-7", "Table 9-2", T92[7]["quote"], "MUST", "thing.loads-1-per-channel", "1 per channel",
       measure="COUNT", number=num(None, "1", "items"), when=["INSPECTION"],
       rows=["limit.r504-pc-1-per-channel", "thing.electrical-solenoid-actuator"]),
    st("st.table-9-2-8", "Table 9-2", T92[8]["quote"], "IS", "thing.custom-circuit", "multiple",
       rows=["req.r504-mc-loads", "req.r504-relay-loads", "req.r504-pc-loads"]),
]

# R505 servos
SERVO_PORT_KIND = part("thing.servo-connection-point", "servo connection point", (R505,))
REQ_R505 = req("req.r505", "Control servos safely", (R505,), SERVO, Must.ONLY_THESE, among=(SERVO_PORT_KIND,),
               involves=(own(ROBORIO_PWM), own(SPARTAN_PWM), own(SERVO_MODULE)), when=INSP, judged=IJ)
# READING: R505 "Servos must be connected to, and only to, 1 of the following": the servo's allow-list of connection
# points (the servo part_of each, as a holder).
ST += [
    st("st.r505-1", "R505", "Servos must be connected to, and only to, 1 of the following: ... PWM ports on the roboRIO, "
       "... PWM ports on a WCP Spartan Sensor Board (P/N WCP-0045), or ... REV Robotics Servo Power Module (P/N "
       "REV-11-1144).", "ONLY_THESE", "thing.servo", "be connected", among=["thing.servo-connection-point"],
       object=["thing.roborio-pwm-port:OWN", "thing.spartan-pwm-port:OWN", "thing.rev-servo-power-module:OWN"],
       when=["INSPECTION"], rows=["req.r505", "thing.servo-connection-point"]),
]

# ---- 9.6 Power distribution ("the rules in this section apply at all times while at the event": Stage.ALWAYS)
ALW = (Stage.ALWAYS,)
P96 = (S9_6,)
BATTERY_KIND = part("thing.battery-kind", "battery", (R605,))
BATTERY_SLA = state("ach.robot-battery-sla", "non-spillable sealed lead acid (SLA) battery", (R601,) + P96, Actor.PART,
                    involves=(BATTERY,), judged=IJ)
BATTERY_SIDES = [part(f"thing.robot-battery-side-{k}", f"ROBOT battery {lab} side", (R601,) + P96, part_of=(BATTERY,))
                 for k, lab in (("a", "7.1 in."), ("b", "3 in."), ("c", "6.6 in."))]
BATTERY_TERMINAL = part("thing.robot-battery-terminal", "ROBOT battery terminal", (R601, R607) + P96, part_of=(BATTERY,))
R601_ROWS = [
    limit("limit.r601-count", "1 and only 1 ROBOT battery", (R601,) + P96, BATTERY, Measure.COUNT, least=Count(1),
          most=Count(1), per=(Per.EACH_ROBOT,), when=ALW, judged=IJ),
    req("req.r601-sla", "non-spillable sealed lead acid (SLA) battery", (R601,) + P96, ROBOT, Must.ONLY_THESE,
        among=(BATTERY,), involves=(own(BATTERY_SLA),), when=ALW, judged=IJ),
    limit("limit.r601-a", "Nominal voltage: 12V", (R601,) + P96, BATTERY, Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER,
          least=Voltage(12), most=Voltage(12), when=ALW, judged=IJ),
    limit("limit.r601-b", "Nominal capacity at 20-hour discharge rate: 17Ah to 18.2Ah", (R601,) + P96, BATTERY,
          Measure.CHARGE, basis=Basis.STATED_BY_MAKER, least=Charge(17, "Ah"), most=Charge(Fraction(182, 10), "Ah"),
          conditions=(Measured(subject=BATTERY, measure=Measure.DURATION, basis=Basis.STATED_BY_MAKER,
                               per=(Per.EACH_ITEM,), least=Duration(72000), most=Duration(72000),
                               edges=Edges.ALLOWED),), when=ALW, judged=IJ),
    req("req.r601-c", "Shape: Rectangular", (R601,) + P96, BATTERY, Must.MUST, when=ALW, judged=IJ),
    *[limit(f"limit.r601-d-{k}", f"Nominal Dimensions: {lab} +/- .1 in.", (R601,) + P96, side, Measure.LENGTH,
            least=v, most=v, tolerance=Length(Fraction(1, 10), "in"), when=ALW, judged=IJ)
      for k, lab, side, v in (("a", "7.1 in.", BATTERY_SIDES[0], Length(Fraction(71, 10), "in")),
                              ("b", "3 in.", BATTERY_SIDES[1], Length(3, "in")),
                              ("c", "6.6 in.", BATTERY_SIDES[2], Length(Fraction(66, 10), "in")))],
    limit("limit.r601-e", "Nominal weight: 11lbs. to 14.5 lbs.", (R601,) + P96, BATTERY, Measure.MASS,
          basis=Basis.STATED_BY_MAKER, least=Mass(11, "lb"), most=Mass(Fraction(29, 2), "lb"), when=ALW, judged=IJ),
    req("req.r601-f", "Terminals: Nut and bolt style", (R601,) + P96, BATTERY_TERMINAL, Must.MUST, when=ALW, judged=IJ),
]
# READING: R601 B "Nominal capacity at 20-hour discharge rate": the maker's rated capacity, at the rating time 20 h
# (`patterns 10-hour rate`: a Measured DURATION condition, 72000 s). D "Nominal Dimensions: 7.1 in. x 3 in. x 6.6 in.,
# +/- .1 in. for each dimension": a box size, one side Thing per printed number (LENGTH), measured, with the stated
# spread as tolerance (`patterns plus or minus`). E "Nominal weight: 11lbs. to 14.5 lbs.": as the maker states it.
ST += [
    st("st.9.6-1", "9.6", "In order to maintain safety, the rules in this section apply at all times while at the event, "
       "not just while the ROBOT is on the FIELD for MATCHES.", "IS", "", "apply at all times", when=["ALWAYS"],
       rows=[]),  # rows filled at the end of the pass (every row citing 9.6)
    st("st.r601-1", "R601", "The only legal source of electrical energy for the ROBOT during the competition, the ROBOT "
       "battery, must be 1 and only 1 non-spillable sealed lead acid (SLA) battery with the following specifications:",
       "MUST", "thing.robot-battery", "be", measure="COUNT", number=num("1", "1", "items"), when=["ALWAYS"],
       rows=["limit.r601-count", "req.r601-sla", "ach.robot-battery-sla"]),
    st("st.r601-a-1", "R601", "Nominal voltage: 12V", "MUST", "thing.robot-battery", "voltage", item="A",
       measure="VOLTAGE", number=num("12", "12", "V"), when=["ALWAYS"], rows=["limit.r601-a"]),
    st("st.r601-b-1", "R601", "Nominal capacity at 20-hour discharge rate: minimum 17Ah, maximum 18.2Ah", "MUST",
       "thing.robot-battery", "capacity", item="B", measure="CHARGE", number=num("17", "18.2", "Ah"),
       conditions=[("AMOUNT", "at 20-hour discharge rate")], when=["ALWAYS"], rows=["limit.r601-b"]),
    st("st.r601-c-1", "R601", "Shape: Rectangular", "MUST", "thing.robot-battery", "shape", item="C", demand=["JUDGED"],
       when=["ALWAYS"], rows=["req.r601-c"]),
    st("st.r601-d-1", "R601", "Nominal Dimensions:7.1 in. x 3 in. x 6.6 in., +/- .1 in. for each dimension (~ 180 mm x "
       "76mm x 168 mm, +/- 2.5 mm for each dimension)", "MUST", "thing.robot-battery-side-a", "be long", item="D",
       measure="LENGTH", number=num("7.1", "7.1", "in"), when=["ALWAYS"],
       rows=["limit.r601-d-a", "limit.r601-d-b", "limit.r601-d-c"] + [x.id for x in BATTERY_SIDES]),
    st("st.r601-e-1", "R601", "Nominal weight: 11lbs. to 14.5 lbs. (~5 kg. to 6.5 kg.)", "MUST", "thing.robot-battery",
       "weigh", item="E", measure="MASS", number=num("11", "14.5", "lb"), when=["ALWAYS"], rows=["limit.r601-e"]),
    st("st.r601-f-1", "R601", "Terminals: Nut and bolt style", "MUST", "thing.robot-battery-terminal", "be", item="F",
       demand=["JUDGED"], when=["ALWAYS"], rows=["req.r601-f", "thing.robot-battery-terminal"]),
    st("st.r601-2", "R601", rule_text("R601", "Examples of batteries which meet these criteria",
                                      "(P/N DURA12-18NB)."), "IS", "ach.robot-battery-sla", "examples",
       rows=["ach.robot-battery-sla"]),
    st("st.r601-3", "R601", "Teams should be aware that they may be asked to provide documentation of the specifications "
       "of any battery not listed above. Batteries should be charged in accordance with manufacturer’s specification.",
       "IS", "", "event", scope="OUT_EVENT"),
]

USB_PACK = part("thing.usb-battery-pack", "COTS USB battery pack", (R602,) + P96)
USB_PORT = part("thing.usb-battery-pack-port", "USB battery pack output port", (R602,) + P96, part_of=(USB_PACK,))
INTEGRAL_BATTERY = part("thing.integral-device-battery", "battery integral to a COTS computing device or camera",
                        (R602,) + P96, part_of=(COTS_COMPUTER,))
COTS_PERIPHERAL = part("thing.cots-peripheral", "peripheral COTS input or output device", (R602,) + P96)
POWERED_DEVICE = part("thing.battery-powered-device", "device the battery powers", (R602,) + P96)
R602_ROWS = [
    limit("limit.r602-energy", "100Wh or less", (R602,) + P96, USB_PACK, Measure.ENERGY, basis=Basis.STATED_BY_MAKER,
          most=Energy(100, "Wh"), when=ALW, judged=IJ),
    limit("limit.r602-voltage", "5V output per port", (R602,) + P96, USB_PORT, Measure.VOLTAGE,
          basis=Basis.STATED_BY_MAKER, least=Voltage(5), most=Voltage(5), when=ALW, judged=IJ),
    limit("limit.r602-current", "2.5 Amp max output per port", (R602,) + P96, USB_PORT, Measure.CURRENT,
          basis=Basis.STATED_BY_MAKER, most=Current(Fraction(5, 2)), when=ALW, judged=IJ),
    req("req.r602-powers", "power only COTS computing devices and peripheral COTS devices", (R602,) + P96,
        thing("thing.other-batteries", "COTS USB battery packs and batteries integral to COTS devices", (R602,) + P96,
              ThingKind.GROUPING, ER, NS, members=(USB_PACK, INTEGRAL_BATTERY)),
        Must.ONLY_THESE, among=(POWERED_DEVICE,), involves=(own(COTS_COMPUTER), own(COTS_PERIPHERAL)), when=ALW,
        judged=IJ),
    req("req.r602-a", "securely fastened to the ROBOT", (R602,) + P96, USB_PACK, Must.MUST, when=ALW, judged=IJ),
    req("req.r602-b", "connected only using unmodified COTS cables", (R602,) + P96, USB_PACK, Must.MUST, when=ALW,
        judged=IJ),
]
# READING: R602 "100Wh or less (20000mAh at 5V)": the parenthesis a conversion (skipped); "5V, 2.5 Amp max output per
# port": ratings of each port. C "charged according to manufacturer recommendations": what teams do with it at the
# event (OUT_EVENT statement).
ST += [
    st("st.r602-1", "R602", "COTS USB battery packs with a capacity of 100Wh or less (20000mAh at 5V)", "MUST",
       "thing.usb-battery-pack", "capacity", measure="ENERGY", number=num(None, "100", "Wh"), when=["ALWAYS"],
       rows=["limit.r602-energy", "thing.usb-battery-pack"]),
    st("st.r602-2", "R602", "and 5V, 2.5 Amp max output per port,", "MUST", "thing.usb-battery-pack-port", "output",
       measure="CURRENT", number=num(None, "2.5", "A"), when=["ALWAYS"],
       rows=["limit.r602-voltage", "limit.r602-current", "thing.usb-battery-pack-port"]),
    st("st.r602-3", "R602", "or batteries integral to and part of a COTS computing device or self-contained camera (e.g. "
       "laptop batteries, GoPro style camera, etc.) may be used to power COTS computing devices and any peripheral COTS "
       "input or output devices connected to the COTS computing device", "ONLY_THESE", "thing.other-batteries", "power",
       among=["thing.battery-powered-device"],
       object=["thing.cots-computing-device:OWN", "thing.cots-peripheral:OWN"], when=["ALWAYS"],
       rows=["req.r602-powers", "thing.other-batteries", "thing.integral-device-battery", "thing.cots-peripheral",
             "thing.battery-powered-device"]),
    st("st.r602-a-1", "R602", "securely fastened to the ROBOT,", "MUST", "thing.usb-battery-pack", "be fastened",
       item="A", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r602-a"]),
    st("st.r602-b-1", "R602", "connected only using unmodified COTS cables, and", "MUST", "thing.usb-battery-pack",
       "be connected", item="B", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r602-b"]),
    st("st.r602-c-1", "R602", "charged according to manufacturer recommendations.", "IS", "", "charging", item="C",
       scope="OUT_EVENT"),
]
REQ_R605 = req("req.r605", "Batteries are not ballast", (R605,) + P96, ROBOT, Must.ONLY_THESE, among=(BATTERY_KIND,),
               involves=(own(BATTERY_SLA), own(USB_PACK), own(INTEGRAL_BATTERY)), when=ALW, judged=IJ)
ST += [
    st("st.r605-1", "R605", "No batteries other than those allowed per R601 and R602 are allowed on the ROBOT, whether or "
       "not they are being used to supply power.", "ONLY_THESE", "thing.robot", "have", among=["thing.battery-kind"],
       object=["ach.robot-battery-sla:OWN", "thing.usb-battery-pack:OWN", "thing.integral-device-battery:OWN"],
       when=["ALWAYS"], rows=["req.r605", "thing.battery-kind"]),
    st("st.r605-2", "R605", "For example, teams may not use additional batteries as extra weight on their ROBOTS.", "IS",
       "req.r605", "example", rows=["req.r605"]),
]
MAIN_BREAKER = part("thing.main-breaker", "120A circuit breaker", (R607, R609, R612) + P96)
MAIN_BREAKER_RATING = dim("dim.main-breaker-rating", "120-amp", (R609, R612) + P96, MAIN_BREAKER, Measure.CURRENT,
                          Band(nominal=Current(120), least=Current(120), most=Current(120), exactness=Exactness.EXACT))
REQ_R606 = req("req.r606", "Secure the battery", (R606,) + P96, BATTERY, Must.MUST, when=ALW, judged=IJ)
REQ_R607 = req("req.r607", "Insulate battery connections", (R607,) + P96, ROBOT, Must.MUST,
               involves=(own(BATTERY_TERMINAL), own(MAIN_BREAKER)), when=ALW, judged=IJ)
ENERGY_SOURCE = part("thing.non-electrical-energy-source", "energy stored at the start of a MATCH", (R608,) + P96)
ENERGY_OK = [part(f"thing.energy-{k}", lab, (R608,) + P96) for k, lab in (
    ("compressed-air", "compressed air stored in the pneumatic system, charged per R806 and R807"),
    ("altitude", "a change in the altitude of the ROBOT center of gravity"),
    ("deformation", "storage achieved by deformation of ROBOT parts"),
    ("gas-shocks", "closed-loop COTS pneumatic (gas) shocks"),
    ("air-wheels", "air-filled (pneumatic) wheels"))]
REQ_R608 = req("req.r608", "Limit non-battery energy", (R608,) + P96, ROBOT, Must.ONLY_THESE, among=(ENERGY_SOURCE,),
               involves=tuple(own(x) for x in ENERGY_OK), when=ALW, judged=IJ)
ST += [
    st("st.r606-1", "R606", "The ROBOT battery must be secured such that it will not dislodge during vigorous ROBOT "
       "interaction including if the ROBOT is turned over or placed in any arbitrary orientation.", "MUST",
       "thing.robot-battery", "be secured", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r606"]),
    st("st.r607-1", "R607", "Each electrical terminal on the ROBOT battery, main breaker, and their connections (lugs, "
       "stripped wire ends, etc.) to the wire must be fully insulated at all times.", "MUST", "thing.robot",
       "insulate", demand=["JUDGED"], object=["thing.robot-battery-terminal:OWN", "thing.main-breaker:OWN"],
       when=["ALWAYS"], rows=["req.r607"]),
    st("st.r608-1", "R608", "Non-electrical sources of energy used by the ROBOT (i.e., stored at the start of a MATCH) shall "
       "come only from the following sources:", "ONLY_THESE", "thing.robot", "store", among=["thing.non-electrical-energy-source"],
       object=[f"{x.id}:OWN" for x in ENERGY_OK], when=["ALWAYS"],
       rows=["req.r608", "thing.non-electrical-energy-source"] + [x.id for x in ENERGY_OK]),
]

# R609 main power path
APP_PAIR = part("thing.app-sb-connector-pair", "pair of Anderson Power Products 2-pole SB type connectors",
                (R609,) + P96)
MAIN_WIRE = part("thing.main-power-wire", "main power path wire (battery, connectors, main breaker, PDP/PDH)",
                 (R609,) + P96)
MONITORING = part("thing.monitoring-circuitry", "monitoring circuitry permitted by R625", (R609, R625) + P96)
PD_KIND = part("thing.pd-device-kind", "power distribution device", (R609,) + P96)
PDP_MODEL = part("thing.pdp-model", "CTR Electronics Power Distribution Panel (P/N am-2856, 217-4244, 14-806880)",
                 (R609,) + P96)
PDH_MODEL = part("thing.pdh-model", "REV Robotics Power Distribution Hub (P/N REV-11-1850)", (R609,) + P96)
MAIN_BREAKER_KIND = part("thing.main-breaker-kind", "main circuit breaker", (R609,) + P96)
MAIN_BREAKER_MODELS = [part(f"thing.main-breaker-{_slug(pn)}", f"120A surface mount circuit breaker {pn}", (R609,) + P96)
                       for pn in ("Cooper Bussman CB185-120", "CB185F-120", "CB285-120", "CB285F-120", "CB285120F",
                                  "Optifuse 153120", "Optifuse 253120")]
R609_ROWS = [
    limit("limit.r609-app", "a single pair of Anderson SB connectors", (R609,) + P96, APP_PAIR, Measure.COUNT,
          least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,), when=ALW, judged=IJ),
    limit("limit.r609-r612-main-breaker", "the 1 main 120A circuit breaker", (R609, R612) + P96, MAIN_BREAKER,
          Measure.COUNT, least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,), when=ALW, judged=IJ),
    limit("limit.r609-pd", "the 1 power distribution device", (R609,) + P96, PD_DEVICE, Measure.COUNT, least=Count(1),
          most=Count(1), per=(Per.EACH_ROBOT,), when=ALW, judged=IJ),
    req("req.r609-pd-models", "PDP or PDH", (R609,) + P96, ROBOT, Must.ONLY_THESE, among=(PD_KIND,),
        involves=(own(PDP_MODEL), own(PDH_MODEL)), when=ALW, judged=IJ),
    req("req.r609-breaker-models", "main breaker part numbers", (R609,) + P96, ROBOT, Must.ONLY_THESE,
        among=(MAIN_BREAKER_KIND,), involves=tuple(own(x) for x in MAIN_BREAKER_MODELS), when=ALW, judged=IJ),
    limit("limit.r609-wire", "6 AWG copper wire or larger", (R609,) + P96, MAIN_WIRE, Measure.WIRE_GAUGE,
          most=WireGauge(6), when=ALW, judged=IJ),
    req("req.r609-no-additions", "no additional devices or modifications", (R609,) + P96, ROBOT, Must.MUST_NOT,
        involves=(own(MAIN_WIRE),), excludes=(own(MONITORING),), when=ALW, judged=IJ),
]
# READING: R609 "6 AWG (7 SWG or 16 mm2) copper wire or larger": the parenthesis a conversion; "or larger" is a smaller
# gauge number (most 6). The 120A breaker is picked out by its rating (a Dimension), so R612's "This is the only 120A
# circuit breaker allowed" is the same COUNT Limit (least 1 from R609, most 1 from both), citing both rules.
ST += [
    st("st.r609-1", "R609", "The 1 ROBOT battery, a single pair of Anderson Power Products (or APP) 2-pole SB type "
       "connectors, the 1 main 120-amp (120A) surface mount circuit breaker (Cooper Bussman P/N CB185-120, CB185F-120, "
       "CB285-120 CB285F-120, CB285120F or Optifuse P/N 153120, 253120), and the 1 power distribution device (CTR "
       "Electronics Power Distribution Panel, PDP, P/N am-2856, 217-4244, 14-806880 or REV Robotics Power Distribution "
       "Hub, PDH, P/N REV-11-1850) shall be connected with 6 AWG (7 SWG or 16 mm2) copper wire or larger,", "MUST",
       "thing.main-power-wire", "be connected", measure="WIRE_GAUGE", number=num(None, "6", "AWG"),
       object=["thing.power-distribution-device", "thing.pdp", "thing.pdh"], when=["ALWAYS"],
       rows=["limit.r609-wire", "thing.main-power-wire", "limit.r609-app", "thing.app-sb-connector-pair",
             "limit.r609-r612-main-breaker", "thing.main-breaker", "dim.main-breaker-rating", "limit.r609-pd",
             "req.r609-pd-models", "thing.pd-device-kind", "thing.pdp-model", "thing.pdh-model",
             "req.r609-breaker-models", "thing.main-breaker-kind"] + [x.id for x in MAIN_BREAKER_MODELS]),
    st("st.r609-2", "R609", "with no additional devices or modifications (with the exception of monitoring circuitry "
       "permitted by R625), as shown in Figure 9-10.", "MUST_NOT", "thing.robot", "add devices", demand=["JUDGED"],
       exceptions=[("LEFT_OUT", "monitoring circuitry permitted by R625")], when=["ALWAYS"],
       rows=["req.r609-no-additions", "thing.monitoring-circuitry"]),
    st("st.r609-3", "R609", rule_text("R609", "“SB type” refers to SB type only", "mate with the red SB50 connector."),
       "IS", "thing.app-sb-connector-pair", "SB type", rows=["thing.app-sb-connector-pair"]),
]

REQ_R610 = req("req.r610", "1 breaker per circuit", (R610,) + P96, ROBOT, Must.MUST,
               involves=(own(BRANCH_CIRCUIT), own(PD_CHANNEL)), excludes=(own(PDP_ROBORIO_TERMINALS),
                                                                          own(PDP_VRM_TERMINALS),
                                                                          own(PDH_FUSED_CHANNEL)), when=ALW, judged=IJ)
FRAME_STRUCTURE = part("thing.robot-frame", "ROBOT frame", (R611,) + P96)
APP_POST = part("thing.app-connector-post", "(+) or (-) post within the APP connector attached to the PDP/PDH",
                (R611,) + P96, part_of=(APP_PAIR,))
R611_ROWS = [
    req("req.r611", "The ROBOT frame is not a wire", (R611,) + P96, ROBOT, Must.MUST, when=ALW, judged=IJ),
    limit("limit.r611-resistance", "more than 3kΩ to any point on the ROBOT", (R611,) + P96, APP_POST, Measure.RESISTANCE,
          least=Resistance(3000), edges=Edges.BREAKS, reference=own(ROBOT), when=ALW, judged=IJ),
]
# READING: R611's box "Compliance with this rule is checked by observing a >3kΩ resistance between either the (+) or (-)
# post within the APP connector ... and any point on the ROBOT": the check's number as a Limit (subject the post,
# reference the robot, `explain Measure.RESISTANCE`).
REQ_R612 = req("req.r612", "Must be able to turn ROBOT on and off safely", (R612,) + P96, MAIN_BREAKER, Must.MUST,
               when=ALW, judged=IJ)
REQ_R613 = req("req.r613", "Electrical system must be inspectable", (R613,) + P96, ROBOT, Must.MUST,
               involves=(own(PD_DEVICE), own(PD_BREAKER)), when=ALW, judged=IJ)
LIMIT_R614 = limit("limit.r614", "CUSTOM CIRCUITS shall not produce voltages exceeding 24V", (R614,) + P96,
                   CUSTOM_CIRCUIT, Measure.VOLTAGE, most=Voltage(24), when=ALW, judged=IJ)
ST += [
    st("st.r610-1", "R610", "All circuits, with the exceptions of those listed in R615 and R617, must connect to, and have "
       "power sourced solely by, a single protected 12VDC WAGO connector pair (i.e. the load terminals, as shown in "
       "Figure 9-10) of the PDP/PDH, not the M6 cap screws.", "MUST", "thing.robot", "connect", demand=["JUDGED"],
       object=["thing.branch-circuit:OWN", "thing.pd-protected-channel:OWN", "thing.power-distribution-device"],
       exceptions=[("LEFT_OUT", "those listed in R615 and R617")], when=["ALWAYS"],
       rows=["req.r610", "thing.pd-protected-channel"]),
    st("st.r611-1", "R611", "All wiring and electrical devices shall be electrically isolated from the ROBOT frame. The "
       "ROBOT frame must not be used to carry electrical current.", "MUST", "thing.robot", "be isolated",
       demand=["JUDGED"], when=["ALWAYS"], rows=["req.r611", "thing.robot-frame"]),
    st("st.r611-2", "R611", rule_text("R611", "Compliance with this rule", "any point on the ROBOT."), "MUST",
       "thing.app-connector-post", "resistance", measure="RESISTANCE", number=num("3000", None, "ohm", "BREAKS"),
       when=["ALWAYS"], rows=["limit.r611-resistance", "thing.app-connector-post"]),
    st("st.r611-3", "R611", "All legal motor controllers with metal cases are electrically isolated. They may be mounted "
       "directly to ROBOT frame COMPONENTS. Note that some cameras, decorative lights, and sensors ... must be "
       "electrically isolated from the ROBOT frame to ensure compliance with this rule.", "IS", "req.r611", "box",
       rows=["req.r611"]),
    st("st.r612-1", "R612", "The 120A circuit breaker must be quickly and safely accessible from the exterior of the "
       "ROBOT.", "MUST", "thing.main-breaker", "be accessible", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r612"]),
    st("st.r612-2", "R612", "This is the only 120A circuit breaker allowed on the ROBOT.", "MUST", "thing.main-breaker",
       "be", measure="COUNT", number=num("1", "1", "items"), when=["ALWAYS"],
       rows=["limit.r609-r612-main-breaker", "dim.main-breaker-rating"]),
    st("st.r612-3", "R612", rule_text("R612", "Examples considered not “quickly and safely accessible”",
                                      "found by FIELD STAFF during a MATCH."), "IS", "req.r612", "box",
       rows=["req.r612"]),
    st("st.r613-1", "R613", "The PDP/PDH, associated wiring, and all circuit breakers must be visible for inspection.",
       "MUST", "thing.robot", "be visible", demand=["JUDGED"], object=["thing.power-distribution-device:OWN",
                                                                       "thing.pd-circuit-breaker:OWN"],
       when=["ALWAYS"], rows=["req.r613"]),
    st("st.r614-1", "R614", "Any active electrical item that is not an actuator (specified in R501) or core control system "
       "item (specified in R710) is considered a CUSTOM CIRCUIT.", "IS", "thing.custom-circuit", "is",
       rows=["thing.custom-circuit"]),
    st("st.glossary-custom-circuit-1", "Glossary: CUSTOM CIRCUIT", GLOSSARY["CUSTOM CIRCUIT"]["quote"], "IS",
       "thing.custom-circuit", "is", rows=["thing.custom-circuit"]),
    st("st.r614-2", "R614", "CUSTOM CIRCUITS shall not produce voltages exceeding 24V.", "MUST", "thing.custom-circuit",
       "produce", measure="VOLTAGE", number=num(None, "24", "V"), when=["ALWAYS"], rows=["limit.r614"]),
]

# R615 / R617: the roboRIO's and the radio supply's connection points; 10A fuse and no other load on a PDH fused channel
SUPPLY_POINT = part("thing.supply-connection-point", "power connection point", (R615, R617) + P96)
ON_FUSED = thing("thing.loads-on-pdh-fused-channel", "loads on a PDH fused channel", (R615, R617) + P96,
                 ThingKind.GROUPING, ER, NS, members=(ROBORIO, VRM, RPM, PNEUMATICS_CONTROLLER))
FUSED_FEEDS = thing("thing.roborio-or-radio-supply", "roboRIO, VRM or RPM", (R615, R617) + P96, ThingKind.GROUPING, ER,
                    NS, members=(ROBORIO, VRM, RPM))
R615_R617_ROWS = [
    req("req.r615", "Power roboRIO as specified", (R615,) + P96, ROBORIO, Must.ONLY_THESE, among=(SUPPLY_POINT,),
        involves=(own(PDP_ROBORIO_TERMINALS), own(PDH_FUSED_CHANNEL)), when=ALW, judged=IJ),
    limit("limit.r615-r617-fuse", "10A fuse installed in the associated fuse holder", (R615, R617) + P96, PD_FUSE,
          Measure.CURRENT, basis=Basis.STATED_BY_MAKER, least=Current(10), most=Current(10),
          per=(Per.EACH_ITEM, PDH_FUSED_CHANNEL), conditions=(_count(FUSED_FEEDS, PDH_FUSED_CHANNEL, least_=Count(1)),),
          when=ALW, judged=IJ),
    limit("limit.r615-r617-only-load", "No other electrical load shall be connected to that channel", (R615, R617) + P96,
          ON_FUSED, Measure.COUNT, most=Count(1), per=(PDH_FUSED_CHANNEL,),
          conditions=(_count(FUSED_FEEDS, PDH_FUSED_CHANNEL, least_=Count(1)),), when=ALW, judged=IJ),
    req("req.r617", "Power radio as specified – Part 2", (R617,) + P96, RADIO_SUPPLY, Must.ONLY_THESE,
        among=(SUPPLY_POINT,), involves=(own(PDP_VRM_TERMINALS), own(PDH_FUSED_CHANNEL)), when=ALW, judged=IJ),
    limit("limit.r617-a-supply", "the radio supply device on the PDP designated terminals", (R617,) + P96,
          thing("thing.vrm-or-rpm", "VRM or RPM", (R617,) + P96, ThingKind.GROUPING, ER, NS, members=(VRM, RPM)),
          Measure.COUNT, most=Count(1), per=(PDP_VRM_TERMINALS,), when=ALW, judged=IJ),
    limit("limit.r617-a-pcm", "a single PCM or PH on the PDP designated terminals", (R617,) + P96, PNEUMATICS_CONTROLLER,
          Measure.COUNT, most=Count(1), per=(PDP_VRM_TERMINALS,), when=ALW, judged=IJ),
]
# READING: R615-B and R617-B state the same for a PDH fused channel feeding the roboRIO or the radio's supply ("a 10A fuse
# installed in the associated fuse holder", "No other electrical load shall be connected to that channel"): one Limit
# each, citing both rules, the fuse and the count tied to that same channel (per). R617 "The device supplying power to
# the wireless bridge per R616": the radio's supply circuit (`patterns the device that powers the receiver`); A "With
# the exception of a single ... PCM ... or ... PH ..., no other electrical load": at most one VRM/RPM and one PCM/PH on
# those terminals (nothing else is part_of them).
ST += [
    st("st.r615-1", "R615", "The roboRIO power input must be connected to either: ... the dedicated supply terminals on the "
       "PDP shown in Figure 9-11 or ... the terminals of 1 of the non-switchable fused channels on the PDH (20,21,22) "
       "with a 10A fuse installed in the associated fuse holder.", "ONLY_THESE", "thing.roborio", "be connected",
       among=["thing.supply-connection-point"],
       object=["thing.pdp-roborio-terminals:OWN", "thing.pdh-fused-channel:OWN"], when=["ALWAYS"],
       rows=["req.r615", "thing.supply-connection-point", "thing.pdp-roborio-terminals", "thing.pdh-fused-channel",
             "dim.pdh-fused-channel-numbers"]),
    st("st.r615-2", "R615", "with a 10A fuse installed in the associated fuse holder.", "MUST", "thing.pd-fuse", "be",
       item="B", measure="CURRENT", number=num("10", "10", "A"), when=["ALWAYS"],
       object=["thing.pd-fuse", "thing.roborio"], rows=["limit.r615-r617-fuse", "thing.roborio-or-radio-supply"]),
    st("st.r615-3", "R615", "No other electrical load shall be connected to that channel.", "MUST",
       "thing.loads-on-pdh-fused-channel", "be connected", measure="COUNT", number=num(None, "1", "items"),
       when=["ALWAYS"], rows=["limit.r615-r617-only-load", "thing.loads-on-pdh-fused-channel"]),
    st("st.r617-1", "R617", "The device supplying power to the wireless bridge per R616 must be connected to either: ... the "
       "designated supply terminals at the end of the PDP, as shown in Figure 9-14.", "ONLY_THESE",
       "thing.radio-supply-circuit", "be connected", among=["thing.supply-connection-point"],
       object=["thing.pdp-vrm-pcm-terminals:OWN", "thing.pdh-fused-channel:OWN", "dim.pdh-fused-channel-numbers",
               "thing.loads-on-pdh-fused-channel", "thing.roborio-or-radio-supply", "thing.supply-connection-point"],
       when=["ALWAYS"], rows=["req.r617", "thing.radio-supply-circuit", "thing.pdp-vrm-pcm-terminals"]),
    st("st.r617-a-1", "R617", "With the exception of a single CTR Electronics Pneumatics Control Module (PCM, P/N am-2858) "
       "or REV Robotics Pneumatic Hub (PH, P/N REV-11-1852), no other electrical load shall be connected to these PDP "
       "terminals.", "MUST", "thing.pneumatics-controller", "be connected", item="A", measure="COUNT",
       number=num(None, "1", "items"), when=["ALWAYS"],
       rows=["limit.r617-a-supply", "limit.r617-a-pcm", "thing.vrm-or-rpm"]),
    st("st.r617-b-1", "R617", "the terminals of 1 of the non-switchable fused channels on the PDH (20,21,22) with a 10A fuse "
       "installed in the associated fuse holder. No other electrical load shall be connected to that channel.", "MUST",
       "thing.pd-fuse", "be", item="B", measure="CURRENT", number=num("10", "10", "A"), when=["ALWAYS"],
       rows=["limit.r615-r617-fuse", "limit.r615-r617-only-load"]),
    st("st.r617-2", "R617", "Please reference How to Wire an FRC Robot for wireless bridge wiring information.", "IS", "",
       "advice", scope="OUT_NOT_A_RULE"),
]

# R616 radio power
RADIO_SUPPLY_KIND = part("thing.radio-power-source", "wireless bridge power source", (R616,) + P96)
RADIO_POE_PORT = part("thing.radio-poe-port", "the “18-24v POE” Ethernet port on the wireless bridge", (R616, R703) + P96,
                      part_of=(RADIO,))
VRM_12_LOADS = thing("thing.loads-on-vrm-12v-2a", "loads on the VRM 12V 2A output", (R616,) + P96, ThingKind.GROUPING,
                     ER, NS, members=(RADIO, CUSTOM_CIRCUIT))
R616_ROWS = [
    req("req.r616", "Power radio as specified – Part 1", (R616,) + P96, RADIO, Must.ONLY_THESE, among=(RADIO_SUPPLY_KIND,),
        involves=(own(VRM_12V_2A), own(RPM)), when=ALW, judged=IJ),
    limit("limit.r616-a-only-load", "the radio the only load on the VRM 12V 2A terminals", (R616,) + P96, VRM_12_LOADS,
          Measure.COUNT, most=Count(1), per=(VRM_12V_2A,), conditions=(_count(RADIO, VRM_12V_2A, least_=Count(1)),),
          when=ALW, judged=IJ),
    req("req.r616-b-poe", "Ethernet cable between the RPM and the “18-24v POE” port", (R616,) + P96, RPM, Must.MUST,
        involves=(own(RADIO_POE_PORT),), when=ALW, judged=IJ),
]
ST += [
    st("st.r616-1", "R616", "The wireless bridge (radio) power must be supplied by either: ... the 12V 2A output of a CTR "
       "Electronics Voltage Regulator Module (VRM) (P/N am-2857, 217-4245), as shown in Figure 9-13,", "ONLY_THESE",
       "thing.wireless-bridge", "be supplied", among=["thing.radio-power-source"],
       object=["thing.vrm-12v-2a-output:OWN", "thing.rpm:OWN", "thing.radio-supply-circuit"], when=["ALWAYS"],
       rows=["req.r616", "thing.radio-power-source", "thing.wireless-bridge", "thing.vrm-12v-2a-output", "thing.vrm",
             "thing.rpm"]),
    st("st.r616-a-1", "R616", "and must be the only load connected to those terminals or", "MUST",
       "thing.loads-on-vrm-12v-2a", "be connected", item="A", measure="COUNT", number=num(None, "1", "items"),
       when=["ALWAYS"], rows=["limit.r616-a-only-load", "thing.loads-on-vrm-12v-2a"]),
    st("st.r616-b-1", "R616", "using an Ethernet cable between a REV Radio Power Module (RPM) (P/N REV-11-1856) and the "
       "“18-24v POE” Ethernet port on the wireless bridge.", "MUST", "thing.rpm", "connect", item="B", demand=["JUDGED"],
       when=["ALWAYS"], rows=["req.r616-b-poe", "thing.radio-poe-port"]),
    st("st.r616-2", "R616", "Note that this prohibits using any other active POE injector device to power the radio but "
       "does not prohibit using any PASSIVE CONDUCTORS to inject the VRM power into an Ethernet cable plugged into the "
       "radio port labeled “18-24v POE.”", "IS", "req.r616", "box", rows=["req.r616"]),
]

WIRE = part("thing.wire", "wire", (R618, R622) + P96, part_of=(BRANCH_CIRCUIT, PD_TERMINAL))
LIMIT_R618 = limit("limit.r618", "Only 1 wire shall be connected to each terminal on the PDP/PDH", (R618,) + P96, WIRE,
                   Measure.COUNT, most=Count(1), per=(PD_TERMINAL,), when=ALW, judged=IJ)
ST += [
    st("st.r618-1", "R618", "Only 1 wire shall be connected to each terminal on the PDP/PDH.", "MUST", "thing.wire",
       "be connected", measure="COUNT", number=num(None, "1", "items"), object=["thing.pd-terminal"], when=["ALWAYS"],
       rows=["limit.r618", "thing.wire", "thing.pd-terminal"]),
    st("st.r618-2", "R618", rule_text("R618", "If multi-point distribution", "inserted into the terminal to power the "
                                      "circuit."), "IS", "limit.r618", "box", rows=["limit.r618"]),
]

# R619 breakers; R620 fuses
BREAKER_MODELS = [part(f"thing.pd-breaker-{k}", lab, (R619,) + P96, part_of=(PD_CHANNEL, BRANCH_CIRCUIT)) for k, lab in (
    ("vb3-a-f57", "Snap Action VB3-A Series, terminal style F57"),
    ("mx5", "Snap Action MX5-A or MX5-L Series"),
    ("rev-ato", "REV Robotics ATO auto-resetting breaker"))]
R619_ROWS = [
    req("req.r619", "Only use specified circuit breakers in PDP/PDH", (R619,) + P96, PD_DEVICE, Must.ONLY_THESE,
        among=(PD_BREAKER,), involves=tuple(own(x) for x in BREAKER_MODELS), when=ALW, judged=IJ),
    limit("limit.r619-40a", "40A rating or lower", (R619,) + P96,
          thing("thing.pd-breakers-b-c", "MX5 and REV ATO breakers", (R619,) + P96, ThingKind.GROUPING, ER, NS,
                members=BREAKER_MODELS[1:]), Measure.CURRENT, basis=Basis.STATED_BY_MAKER, most=Current(40), when=ALW,
          judged=IJ),
]
ATM_FUSE = part("thing.atm-fuse", "mini automotive blade fuse (ATM style)", (R620,) + P96)
PDP_FUSE = part("thing.pdp-fuse", "fuse in the PDP", (R620,) + P96, part_of=(PDP,))
PDP_FUSE_HOLDER = part("thing.pdp-fuse-holder", "the PDP's corresponding fuse holder", (R620,) + P96, part_of=(PDP,))
PDH_FUSE = part("thing.pdh-fuse", "fuse in the PDH", (R620,) + P96, part_of=(PDH, PDH_FUSED_CHANNEL))
PDH_PCM_FUSE = part("thing.pdh-fuse-for-pcm-ph", "the single 20A fuse powering a PCM or PH", (R620,) + P96,
                    part_of=(PDH, PDH_FUSED_CHANNEL))
PDH_PCM_FUSE_RATING = dim("dim.pdh-pcm-fuse-rating", "20A", (R620,) + P96, PDH_PCM_FUSE, Measure.CURRENT,
                          Band(nominal=Current(20), least=Current(20), most=Current(20), exactness=Exactness.EXACT))
R620_ROWS = [
    req("req.r620", "Only use specified fuses in PDP/PDH", (R620,) + P96, PD_DEVICE, Must.ONLY_THESE, among=(PD_FUSE,),
        involves=(own(ATM_FUSE),), when=ALW, judged=IJ),
    req("req.r620-a", "PDP fuse value matching its fuse holder", (R620,) + P96, PDP_FUSE, Must.MUST,
        involves=(own(PDP_FUSE_HOLDER),), when=ALW, judged=IJ),
    limit("limit.r620-b", "PDH fuses 15A or lower", (R620,) + P96, PDH_FUSE, Measure.CURRENT, basis=Basis.STATED_BY_MAKER,
          most=Current(15), when=ALW, judged=IJ),
    limit("limit.r620-b-single-20a", "a single 20A fuse for powering a PCM or PH", (R620,) + P96, PDH_PCM_FUSE,
          Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,), when=ALW, judged=IJ),
    limit("limit.r620-b-20a-feeds-pcm", "the 20A fuse powers a PCM or PH", (R620,) + P96, PNEUMATICS_CONTROLLER,
          Measure.COUNT, least=Count(1), per=(PDH_FUSED_CHANNEL,),
          conditions=(_count(PDH_PCM_FUSE, PDH_FUSED_CHANNEL, least_=Count(1)),), when=ALW, judged=IJ),
]
# READING: R620 "A. for the PDP, values matching the value printed on the device's corresponding fuse holder": a relation
# to a value the manual does not print (`patterns marked on`). "B. for the PDH, 15A or lower with the exception of a
# single 20A fuse for powering a PCM or PH": the excepted fuse a Thing of its own picked out by its rating (a
# Dimension), beside the general PDH fuse (`patterns provided` / items picked out by their rating): at most one, and its
# channel feeds a PCM/PH.
ST += [
    st("st.r619-1", "R619", "The only circuit breakers permitted for use in the PDP/PDH are:", "ONLY_THESE",
       "thing.power-distribution-device", "use", among=["thing.pd-circuit-breaker"],
       object=[f"{x.id}:OWN" for x in BREAKER_MODELS], when=["ALWAYS"],
       rows=["req.r619", "thing.pd-circuit-breaker"] + [x.id for x in BREAKER_MODELS]),
    st("st.r619-2", "R619", "Snap Action MX5-A or MX5-L Series, 40A rating or lower, and ... REV Robotics ATO "
       "auto-resetting breakers 40A rating or lower.", "MUST", "thing.pd-breakers-b-c", "be rated", measure="CURRENT",
       number=num(None, "40", "A"), when=["ALWAYS"], rows=["limit.r619-40a", "thing.pd-breakers-b-c"]),
    st("st.r620-1", "R620", "The only fuses permitted for use in the PDP/PDH are mini automotive blade fuses (ATM style) with "
       "the following values:", "ONLY_THESE", "thing.power-distribution-device", "use", among=["thing.pd-fuse"],
       object=["thing.atm-fuse:OWN", "thing.pd-fuse"], when=["ALWAYS"], rows=["req.r620", "thing.atm-fuse"]),
    st("st.r620-a-1", "R620", "for the PDP, values matching the value printed on the device’s corresponding fuse holder "
       "and", "MUST", "thing.pdp-fuse", "match", item="A", demand=["JUDGED"], object=["thing.pdp-fuse-holder:OWN"],
       when=["ALWAYS"], rows=["req.r620-a", "thing.pdp-fuse", "thing.pdp-fuse-holder"]),
    st("st.r620-b-1", "R620", "for the PDH, 15A or lower", "MUST", "thing.pdh-fuse", "be rated", item="B",
       measure="CURRENT", number=num(None, "15", "A"), when=["ALWAYS"], rows=["limit.r620-b", "thing.pdh-fuse"]),
    st("st.r620-b-2", "R620", "with the exception of a single 20A fuse for powering a PCM or PH.", "MUST",
       "thing.pdh-fuse-for-pcm-ph", "be", item="B", measure="COUNT", number=num(None, "1", "items"), when=["ALWAYS"],
       rows=["limit.r620-b-single-20a", "limit.r620-b-20a-feeds-pcm", "thing.pdh-fuse-for-pcm-ph",
             "dim.pdh-pcm-fuse-rating"]),
    st("st.r620-2", "R620", "Note that these fuses must be pressed very firmly to seat properly. Improper seating can cause "
       "a device to reboot upon impact.", "IS", "", "advice", scope="OUT_NOT_A_RULE"),
]

# R621 / Table 9-3: branch circuit protection
T9_3 = table_source("Table 9-3", "Table 9-3")
VRM_RADIO = state("ach.vrm-supplying-radio", "VRM supplying the radio", (R621, T9_3) + P96, Actor.PART, involves=(VRM,),
                  conditions=(_count(RADIO, VRM, least_=Count(1)),))
PCM_WITH_COMPRESSOR = state("ach.pcm-ph-with-compressor", "PCM/PH – with compressor", (R621, T9_3) + P96, Actor.PART,
                            involves=(PNEUMATICS_CONTROLLER,),
                            conditions=(_count(COMPRESSOR, PNEUMATICS_CONTROLLER, least_=Count(1)),))
AD12, AD25, AD40 = AD_VARIANTS
SPIKE = PRD_MODELS["spike"]
DEV_40 = thing("thing.circuits-up-to-40a", "Motor Controller, CUSTOM CIRCUIT, Automation Direct Relay 40A", (R621, T9_3)
               + P96, ThingKind.GROUPING, ER, NS, members=(MOTOR_CONTROLLER, CUSTOM_CIRCUIT, AD40))
DEV_20 = thing("thing.circuits-up-to-20a", "fans, Spike, Automation Direct Relay 25A, PCM/PH, additional VRM", (R621, T9_3)
               + P96, ThingKind.GROUPING, ER, NS, members=(FAN, SPIKE, AD25, PNEUMATICS_CONTROLLER, VRM))
DEV_ONE = thing("thing.circuits-1-per-breaker", "Motor Controller, AD Relay 40A, Spike, AD Relay 25A, AD Relay 12A",
                (R621, T9_3) + P96, ThingKind.GROUPING, ER, NS, members=(MOTOR_CONTROLLER, AD40, SPIKE, AD25, AD12))
DEV_3_TOTAL = thing("thing.additional-vrm-pcm-ph", "Additional VRM / Additional PCM/PH", (R621, T9_3) + P96,
                    ThingKind.GROUPING, ER, NS, members=(VRM, PNEUMATICS_CONTROLLER))
PROTECTION = thing("thing.breaker-or-fuse", "circuit breaker or fuse", (R621,) + P96, ThingKind.GROUPING, ER, NS,
                   members=(PD_BREAKER, PD_FUSE))


def _breaker_limit(ident, label, amps, group):
    return limit(ident, label, (R621, T9_3) + P96, PD_BREAKER, Measure.CURRENT, basis=Basis.STATED_BY_MAKER,
                 most=Current(amps), per=(Per.EACH_ITEM, BRANCH_CIRCUIT),
                 conditions=(_count(group, BRANCH_CIRCUIT, least_=Count(1)),), when=ALW, judged=IJ)


R621_ROWS = [
    limit("limit.r621-one-protection", "1 and only 1 circuit breaker or fuse", (R621,) + P96, PROTECTION, Measure.COUNT,
          least=Count(1), most=Count(1), per=(BRANCH_CIRCUIT,), when=ALW, judged=IJ),
    req("req.r621-no-other-load", "No other electrical load on the breaker or fuse supplying this circuit", (R621,) + P96,
        ROBOT, Must.MUST_NOT, involves=(own(BRANCH_CIRCUIT),), when=ALW, judged=IJ),
    _breaker_limit("limit.table-9-3-40a", "Up to 40A", 40, DEV_40),
    _breaker_limit("limit.table-9-3-20a", "Up to 20A", 20, DEV_20),
    _breaker_limit("limit.table-9-3-10a", "Up to 10A", 10, AD12),
    limit("limit.table-9-3-1-per-breaker", "1 per breaker", (R621, T9_3) + P96, DEV_ONE, Measure.COUNT, most=Count(1),
          per=(BRANCH_CIRCUIT,), when=ALW, judged=IJ),
    limit("limit.table-9-3-pcm-with-compressor", "PCM/PH – with compressor: 1", (R621, T9_3) + P96, PCM_WITH_COMPRESSOR,
          Measure.COUNT, most=Count(1), per=(BRANCH_CIRCUIT,), when=ALW, judged=IJ),
    limit("limit.table-9-3-3-total", "Additional VRM (non-radio)/Additional PCM/PH (non-compressor): 3 total",
          (R621, T9_3) + P96, DEV_3_TOTAL, Measure.COUNT, most=Count(3), per=(BRANCH_CIRCUIT,),
          excludes=(VRM_RADIO, PCM_WITH_COMPRESSOR), when=ALW, judged=IJ),
]
# READING: Table 9-3 rows differ only in which device they name: the rows sharing a breaker value are one Limit on a
# GROUPING of their devices (`patterns merged`), the breaker's rating tied to that same circuit; "Quantity Allowed Per
# Breaker" 1: a COUNT on a GROUPING of those devices (a circuit has 1 breaker); "3 total": a COUNT on the VRM/PCM/PH
# group, the radio's VRM and a PCM/PH with compressor left out (part states); "No limit": nothing bounded. "Fans
# permitted per R501 and not already part of COTS computing devices": the fan Thing (a fan inside a COTS computing device
# is that device's part, not this one).
T93 = table_rows("Table 9-3")
ST += [
    st("st.r621-1", "R621", "Each branch circuit must be protected by 1 and only 1 circuit breaker or fuse on the PDP/PDH "
       "per Table 9-3.", "MUST", "thing.breaker-or-fuse", "protect", measure="COUNT", number=num("1", "1", "items"),
       object=["thing.branch-circuit"], when=["ALWAYS"], rows=["limit.r621-one-protection", "thing.breaker-or-fuse"]),
    st("st.r621-2", "R621", "No other electrical load can be connected to the breaker or fuse supplying this circuit.",
       "MUST_NOT", "thing.robot", "connect", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r621-no-other-load"]),
    st("st.r621-3", "R621", "This rule does not prohibit the use of smaller value breakers in the PDP/PDH or any fuses or "
       "breakers within CUSTOM CIRCUITS for additional protection.", "IS", "limit.table-9-3-40a", "box",
       rows=["limit.table-9-3-40a"]),
] + [
    st(f"st.table-9-3-{n}", "Table 9-3", r_["quote"], "MUST", "thing.pd-circuit-breaker", "be rated", measure="CURRENT",
       number=num(None, a_, "A"), when=["ALWAYS"], rows=rows_,
       object=["thing.prd-automation-direct-6m40", "thing.fan", "thing.prd-spike", "thing.prd-automation-direct-6m25",
               "thing.prd-automation-direct-6m12", "thing.motor-controller", "thing.custom-circuit", "thing.vrm",
               "thing.pneumatics-controller"])
    for n, r_, a_, rows_ in (
        (1, T93[1], "40", ["limit.table-9-3-40a", "thing.circuits-up-to-40a", "limit.table-9-3-1-per-breaker",
                           "thing.circuits-1-per-breaker"]),
        (2, T93[2], "40", ["limit.table-9-3-40a"]),
        (3, T93[3], "40", ["limit.table-9-3-40a", "limit.table-9-3-1-per-breaker"]),
        (4, T93[4], "20", ["limit.table-9-3-20a", "thing.circuits-up-to-20a"]),
        (5, T93[5], "20", ["limit.table-9-3-20a", "limit.table-9-3-1-per-breaker"]),
        (6, T93[6], "20", ["limit.table-9-3-20a", "limit.table-9-3-1-per-breaker"]),
        (7, T93[7], "20", ["limit.table-9-3-20a", "limit.table-9-3-pcm-with-compressor", "ach.pcm-ph-with-compressor"]),
        (8, T93[8], "20", ["limit.table-9-3-20a", "limit.table-9-3-3-total", "thing.additional-vrm-pcm-ph",
                           "ach.vrm-supplying-radio"]),
        (9, T93[9], "10", ["limit.table-9-3-10a", "limit.table-9-3-1-per-breaker"]))
]

# R622 / Table 9-4: wire sizes
T9_4 = table_source("Table 9-4", "Table 9-4")
WIRE_PDP_DEDICATED = part("thing.wire-pdp-dedicated-to-vrm-pcm", "wire between the PDP dedicated terminals and the "
                          "VRM/RPM or PCM/PH", (R622, T9_4) + P96, part_of=(PDP_VRM_TERMINALS,))
WIRE_COMPRESSOR = part("thing.wire-compressor-output", "compressor output wire from the PCM/PH", (R622, T9_4) + P96,
                       part_of=(PNEUMATICS_COMPRESSOR_OUT,))
WIRE_ROBORIO = part("thing.wire-pd-to-roborio", "wire between the PDP/PDH and the roboRIO", (R622, T9_4) + P96,
                    part_of=(PDP_ROBORIO_TERMINALS, PDH_FUSED_CHANNEL))
WIRE_PDH_VRM = part("thing.wire-pdh-to-vrm-rpm", "wire between the PDH and VRM/RPM", (R622, T9_4) + P96,
                    part_of=(PDH_FUSED_CHANNEL,))
WIRE_VRM_2A = part("thing.wire-vrm-2a", "VRM 2A circuit wire", (R622, T9_4) + P96, part_of=(VRM_12V_2A, VRM_OTHER_2A))
WIRE_PWM = part("thing.wire-roborio-pwm-output", "roboRIO PWM port output wire", (R622, T9_4) + P96,
                part_of=(ROBORIO_PWM,))
SIGNAL_CIRCUIT = part("thing.signal-level-circuit", "SIGNAL LEVEL circuit", (R622, T9_4, glossary("SIGNAL LEVEL")) + P96)
SIGNAL_CURRENT = dim("dim.signal-level-current", "draw ≤1A continuous", (R622, T9_4) + P96, SIGNAL_CIRCUIT,
                     Measure.CURRENT, Band(nominal=NS, least=NS, most=Current(1), exactness=Exactness.EXACT))
WIRE_SIGNAL = part("thing.wire-signal-level", "SIGNAL LEVEL circuit wire", (R622, T9_4) + P96,
                   part_of=(SIGNAL_CIRCUIT,))
DEVICE_WIRE = state("ach.wire-part-of-device", "wire recommended by the device manufacturer or originally attached to a "
                    "legal device", (R622,) + P96, Actor.PART, involves=(WIRE,), judged=IJ)
NAMED_18 = thing("thing.wires-18-awg-named", "PDP dedicated terminal wires and compressor output wires", (R622, T9_4)
                 + P96, ThingKind.GROUPING, ER, NS, members=(WIRE_PDP_DEDICATED, WIRE_COMPRESSOR))
NAMED_22 = thing("thing.wires-22-awg-named", "roboRIO power wires and PDH to VRM/RPM wires", (R622, T9_4) + P96,
                 ThingKind.GROUPING, ER, NS, members=(WIRE_ROBORIO, WIRE_PDH_VRM))


def _band(holder_part, low, high, low_edge=Edges.BREAKS):
    out = []
    if low is not None:
        out.append(Measured(subject=holder_part, measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER,
                            per=(BRANCH_CIRCUIT,), least=Current(low), most=Unbounded.UNBOUNDED, edges=low_edge))
    out.append(Measured(subject=holder_part, measure=Measure.CURRENT, basis=Basis.STATED_BY_MAKER, per=(BRANCH_CIRCUIT,),
                        least=Unbounded.UNBOUNDED, most=Current(high), edges=Edges.ALLOWED))
    return tuple(out)


def _gauge(ident, label, awg, subject=WIRE, per=(Per.EACH_ITEM, BRANCH_CIRCUIT), conditions=()):
    return limit(ident, label, (R622, T9_4) + P96, subject, Measure.WIRE_GAUGE, most=WireGauge(awg), per=per,
                 excludes=(DEVICE_WIRE,), conditions=conditions, when=ALW, judged=IJ)


R622_ROWS = [
    _gauge("limit.table-9-4-31-40a", "31 – 40A breaker protected circuit: 12 AWG", 12, conditions=_band(PD_BREAKER, 30, 40)),
    _gauge("limit.table-9-4-21-30a", "21 – 30A breaker protected circuit: 14 AWG", 14, conditions=_band(PD_BREAKER, 20, 30)),
    _gauge("limit.table-9-4-6-20a", "6 – 20A breaker protected circuit: 18 AWG", 18, conditions=_band(PD_BREAKER, 5, 20)),
    _gauge("limit.table-9-4-11-20a-fuse", "11-20A fuse protected circuit: 18 AWG", 18, conditions=_band(PD_FUSE, 10, 20)),
    _gauge("limit.table-9-4-18-named", "PDP dedicated terminals and compressor outputs: 18 AWG", 18, subject=NAMED_18,
           per=(Per.EACH_ITEM,)),
    _gauge("limit.table-9-4-22-named", "PDP/PDH to roboRIO and PDH to VRM/RPM: 22 AWG", 22, subject=NAMED_22,
           per=(Per.EACH_ITEM,)),
    _gauge("limit.table-9-4-5a", "≤5A breaker protected circuit: 22 AWG", 22, conditions=_band(PD_BREAKER, None, 5)),
    _gauge("limit.table-9-4-10a-fuse", "≤10A fuse protected circuit: 22 AWG", 22, conditions=_band(PD_FUSE, None, 10)),
    _gauge("limit.table-9-4-vrm-2a", "VRM 2A circuits: 24 AWG", 24, subject=WIRE_VRM_2A, per=(Per.EACH_ITEM,)),
    _gauge("limit.table-9-4-pwm", "roboRIO PWM port outputs: 26 AWG", 26, subject=WIRE_PWM, per=(Per.EACH_ITEM,)),
    _gauge("limit.table-9-4-signal", "SIGNAL LEVEL circuits: 28 AWG", 28, subject=WIRE_SIGNAL, per=(Per.EACH_ITEM,)),
]
REQ_R622 = req("req.r622", "Use appropriately sized insulated copper wire", (R622,) + P96, ROBOT, Must.MUST,
               involves=(own(WIRE),), excludes=(own(DEVICE_WIRE),), when=ALW, judged=IJ)
# READING: Table 9-4: one Limit per breaker or fuse band (bands disjoint: >30 to 40, >20 to 30, >5 to 20, at most 5;
# fuses >10 to 20, at most 10; each edge its own condition, `patterns overlap`), the breaker or fuse of that same circuit;
# the merged 18 AWG and 22 AWG cells over rows that name wires (PDP dedicated terminals, compressor outputs; roboRIO
# power, PDH to VRM/RPM) one Limit each on a GROUPING of those wires (`patterns merged`). "(13 SWG or 4 mm2)" and the like
# are conversions. "Wires that are recommended by the device manufacturer or originally attached to legal devices are
# considered part of the device and by default legal. Such wires are exempt": a part state every gauge Limit leaves out.
# SIGNAL LEVEL ("circuits which draw ≤1A continuous and have a source incapable of delivering >1A"): a circuit Thing with
# its current Dimension; its examples (roboRIO non-PWM outputs, CAN, ...) stay in the quote.
T94 = table_rows("Table 9-4")
ST += [
    st("st.r622-1", "R622", "All circuits shall be wired with appropriately sized insulated copper wire (SIGNAL LEVEL cables "
       "don’t have to be copper):", "MUST", "thing.wire", "be sized", demand=["JUDGED"], when=["ALWAYS"],
       rows=["req.r622"]),
    st("st.r622-2", "R622", "Wires that are recommended by the device manufacturer or originally attached to legal devices "
       "are considered part of the device and by default legal. Such wires are exempt from this rule.", "IS",
       "ach.wire-part-of-device", "exempt", rows=["ach.wire-part-of-device", "req.r622"]),
    st("st.r622-3", "R622", rule_text("R622", "In order to show compliance", "evidence that they are the required size)."),
       "IS", "", "inspection", scope="OUT_EVENT"),
] + [
    st(f"st.table-9-4-{n}", "Table 9-4", T94[n]["quote"], "MUST", subj, "be sized", measure="WIRE_GAUGE",
       number=num(None, awg, "AWG"), when=["ALWAYS"], rows=rows_)
    for n, subj, awg, rows_ in (
        (1, "thing.wire", "12", ["limit.table-9-4-31-40a"]),
        (2, "thing.wire", "14", ["limit.table-9-4-21-30a"]),
        (3, "thing.wire", "18", ["limit.table-9-4-6-20a"]),
        (4, "thing.wire", "18", ["limit.table-9-4-11-20a-fuse"]),
        (5, "thing.wires-18-awg-named", "18", ["limit.table-9-4-18-named", "thing.wires-18-awg-named",
                                               "thing.wire-pdp-dedicated-to-vrm-pcm"]),
        (6, "thing.wires-18-awg-named", "18", ["limit.table-9-4-18-named", "thing.wire-compressor-output"]),
        (7, "thing.wires-22-awg-named", "22", ["limit.table-9-4-22-named", "thing.wires-22-awg-named",
                                               "thing.wire-pd-to-roborio"]),
        (8, "thing.wires-22-awg-named", "22", ["limit.table-9-4-22-named", "thing.wire-pdh-to-vrm-rpm"]),
        (9, "thing.wire", "22", ["limit.table-9-4-5a"]),
        (10, "thing.wire", "22", ["limit.table-9-4-10a-fuse"]),
        (11, "thing.wire-vrm-2a", "24", ["limit.table-9-4-vrm-2a", "thing.wire-vrm-2a"]),
        (12, "thing.wire-roborio-pwm-output", "26", ["limit.table-9-4-pwm", "thing.wire-roborio-pwm-output"]),
        (13, "thing.wire-signal-level", "28", ["limit.table-9-4-signal", "thing.wire-signal-level",
                                               "thing.signal-level-circuit", "dim.signal-level-current"]))
] + [
    st("st.glossary-signal-level-1", "Glossary: SIGNAL LEVEL", GLOSSARY["SIGNAL LEVEL"]["quote"], "IS",
       "thing.signal-level-circuit", "is", rows=["thing.signal-level-circuit"]),
]

REQ_R623 = req("req.r623", "Use only appropriate connectors", (R623,) + P96, ROBOT, Must.MUST, involves=(own(WIRE),),
               when=ALW, judged=IJ)
POLARITY_WIRE = part("thing.wire-constant-polarity", "wiring with a constant polarity", (R624,) + P96,
                     part_of=(BRANCH_CIRCUIT,))
ORIGINAL_COLOR = state("ach.wire-original-or-same-color-extension",
                       "wire originally attached to a legal device, or its extension in the maker's color", (R624,) + P96,
                       Actor.PART, involves=(POLARITY_WIRE,), judged=IJ)
POE_CABLE = part("thing.ethernet-poe-cable", "Ethernet cable used in POE cables", (R624,) + P96)
REQ_R624 = req("req.r624", "Use specified wire colors (mostly)", (R624,) + P96, POLARITY_WIRE, Must.MUST,
               excludes=(own(ORIGINAL_COLOR), own(POE_CABLE), own(WIRE_SIGNAL)), when=ALW, judged=IJ)
FILTER_CAP = part("thing.noise-filter-capacitor", "capacitor across the power leads of a motor (noise filter)",
                  (R625,) + P96)
FILTER_RES = part("thing.pwm-shunt-resistor", "resistor as a shunt load for a servo's PWM control signal", (R625,) + P96)
R625_ROWS = [
    req("req.r625", "Don't modify critical power paths", (R625,) + P96, CUSTOM_CIRCUIT, Must.MUST_NOT,
        excludes=(own(MONITORING),), when=ALW, judged=IJ),
    req("req.r625-capacitor-non-polarized", "non-polarized capacitor", (R625,) + P96, FILTER_CAP, Must.MUST, when=ALW,
        judged=IJ),
    limit("limit.r625-capacitor", "1 microfarad (1 µF) or less", (R625,) + P96, FILTER_CAP, Measure.CAPACITANCE,
          basis=Basis.STATED_BY_MAKER, most=Capacitance(Fraction(1, 1000000)), when=ALW, judged=IJ),
    req("req.r625-filter-insulated", "signal filters fully insulated", (R625,) + P96,
        thing("thing.signal-filters", "acceptable signal filters", (R625,) + P96, ThingKind.GROUPING, ER, NS,
              members=(FILTER_CAP, FILTER_RES)), Must.MUST, when=ALW, judged=IJ),
]
# READING: R624 A/B (red, yellow, white, brown, or black-with-stripe positive; black or blue negative) are colors
# inspectors see: one judged MUST on the wiring the rule names, its exceptions C (original wires and same-color
# extensions: a part state) and D (Ethernet cable in POE) left out. R625's box: "A noise filter may be wired across motor
# leads or PWM leads. Such filters will not be considered CUSTOM CIRCUITS": they are their own Things (not the CUSTOM
# CIRCUIT kind); the capacitor "1 microfarad (1 µF) or less" a Limit.
ST += [
    st("st.r623-1", "R623", "Branch circuits may include intermediate elements such as COTS connectors, splices, COTS "
       "flexible/rolling/sliding contacts, and COTS slip rings, as long as the entire electrical pathway is via "
       "appropriately gauged/rated elements.", "MUST", "thing.robot", "gauge", demand=["JUDGED"], object=["thing.wire:OWN"],
       when=["ALWAYS"], rows=["req.r623"]),
    st("st.r623-2", "R623", "Slip rings containing mercury are prohibited per R203.", "IS", "limit.r203", "box",
       object=["limit.r203"], rows=["req.r623"]),
    st("st.r624-1", "R624", "All non-SIGNAL LEVEL wiring with a constant polarity (i.e., except for outputs of relay "
       "modules, motor controllers, or sensors) shall be color-coded along their entire length from the manufacturer as "
       "follows:", "MUST", "thing.wire-constant-polarity", "be color-coded", demand=["JUDGED"], when=["ALWAYS"],
       rows=["req.r624", "thing.wire-constant-polarity"]),
    st("st.r624-2", "R624", "red, yellow, white, brown, or black-with-stripe on the positive (e.g. +24VDC, +12VDC, +5VDC, "
       "etc.) connections ... black or blue for the common or negative side (-) of the connections", "IS", "req.r624",
       "colors", rows=["req.r624"]),
    st("st.r624-3", "R624", "wires that are originally attached to legal devices and any extensions to these wires using "
       "the same color as the manufacturer ... Ethernet cable used in POE cables", "IS",
       "ach.wire-original-or-same-color-extension", "exception",
       rows=["ach.wire-original-or-same-color-extension", "thing.ethernet-poe-cable"]),
    st("st.r625-1", "R625", "CUSTOM CIRCUITS shall not directly alter the power pathways between the ROBOT battery, "
       "PDP/PDH, motor controllers, relays (per R503-B), motors and actuators (per R501), pneumatic solenoid valves, or "
       "other elements of the ROBOT control system (items explicitly mentioned in R701).", "MUST_NOT",
       "thing.custom-circuit", "alter", demand=["JUDGED"],
       exceptions=[("LEFT_OUT", "Custom high impedance voltage monitoring or low impedance current monitoring circuitry")],
       when=["ALWAYS"], rows=["req.r625"]),
    st("st.r625-2", "R625", "Custom high impedance voltage monitoring or low impedance current monitoring circuitry "
       "connected to the ROBOT’S electrical system is acceptable, if the effect on the ROBOT outputs is inconsequential.",
       "IS", "thing.monitoring-circuitry", "acceptable", rows=["thing.monitoring-circuitry", "req.r625"]),
    st("st.r625-3", "R625", "A noise filter may be wired across motor leads or PWM leads. Such filters will not be "
       "considered CUSTOM CIRCUITS and violate neither this rule nor R717. ... Acceptable signal filters must be fully "
       "insulated and must be 1 of the following:", "MUST", "thing.signal-filters", "be insulated", demand=["JUDGED"],
       when=["ALWAYS"], rows=["req.r625-filter-insulated", "thing.signal-filters"]),
    st("st.r625-4", "R625", "a 1 microfarad (1 µF) or less, non-polarized, capacitor may be applied across the power leads "
       "of any motor on your ROBOT (as close to the actual motor leads as reasonably possible) or", "MUST",
       "thing.noise-filter-capacitor", "be", measure="CAPACITANCE", number=num(None, "1", "uF"), when=["ALWAYS"],
       rows=["limit.r625-capacitor", "thing.noise-filter-capacitor", "req.r625-capacitor-non-polarized"]),
    st("st.r625-5", "R625", "a resistor may be used as a shunt load for the PWM control signal feeding a servo.", "IS",
       "thing.pwm-shunt-resistor", "may be used", rows=["thing.pwm-shunt-resistor"]),
]

# Section sentences and rules whose statements name every row citing them: filled by scratch/write_statements.py
# through statement_kit.citing(season file, key) (the skill's tool, not a walker of my own).
CITING_FILL = {"st.5-3": ("rows", "5"), "st.9.6-1": ("rows", "9.6"), "st.9.8-1": ("rows", "9.8"),
               "st.r621-1": ("object", "R621"), "st.r622-1": ("object", "R622")}
# READING: section 9.6's sentence "the rules in this section apply at all times while at the event": every row of
# R601-R625 cites 9.6 and has when ALWAYS.

# ---- 9.7 Control, command and signals system
ROBORIO_KIND = part("thing.roborio-kind", "robot controller", (R701,))
ROBORIO_MODELS = [part(f"thing.roborio-{k}", lab, (R701,)) for k, lab in (("am3000", "NI roboRIO (P/N am3000)"),
                                                                          ("am3000a", "NI roboRIO 2.0 (P/N am3000a)"))]
RADIO_KIND = part("thing.robot-radio-kind", "device for communicating to and from the ROBOT", (R702,))
RADIO_MODELS = [part(f"thing.radio-{k.lower()}", f"OpenMesh wireless bridge (P/N {k})", (R702,))
                for k in ("OM5P-AN", "OM5P-AC")]
R701_R702_ROWS = [
    limit("limit.r701-count", "1 programmable NI roboRIO", (R701,), ROBORIO, Measure.COUNT, least=Count(1), most=Count(1),
          per=(Per.EACH_ROBOT,), when=INSP, judged=IJ),
    req("req.r701-models", "roboRIO or roboRIO 2.0", (R701,), ROBOT, Must.ONLY_THESE, among=(ROBORIO_KIND,),
        involves=tuple(own(x) for x in ROBORIO_MODELS), when=INSP, judged=IJ),
    limit("limit.r701-image", "image version 2022_v4.0 or later", (R701,), ROBORIO, Measure.VERSION,
          least=Version(2022, 4, 0), when=INSP, judged=IJ),
    req("req.r701-control", "ROBOTS must be controlled via the roboRIO", (R701,), ROBOT, Must.MUST,
        involves=(own(ROBORIO),), when=INSP, judged=IJ),
    limit("limit.r702-count", "1 OpenMesh wireless bridge", (R702,), RADIO, Measure.COUNT, least=Count(1), most=Count(1),
          per=(Per.EACH_ROBOT,), when=INSP, judged=IJ),
    req("req.r702-models", "the only permitted device for communicating to and from the ROBOT", (R702,), ROBOT,
        Must.ONLY_THESE, among=(RADIO_KIND,), involves=tuple(own(x) for x in RADIO_MODELS), when=INSP, judged=IJ),
    req("req.r702-key", "configured with the appropriate encryption key for the team number", (R702,), RADIO, Must.MUST,
        when=INSP, judged=IJ),
]
# READING: R701 "image version 2022_v4.0 or later": a VERSION bound (`explain Version`: 2022_v4.0 is 2022.4.0). The box
# (co-processors allowed if commands originate from the roboRIO) is the inspectors' reading of "controlled via".
ST += [
    st("st.r701-1", "R701", "ROBOTS must be controlled via 1 programmable NI roboRIO or roboRIO 2.0 (P/N am3000 or am3000a, "
       "both versions referred to throughout this manual as “roboRIO”), with image version 2022_v4.0 or later.", "MUST",
       "thing.roborio", "be", measure="COUNT", number=num("1", "1", "items"), when=["INSPECTION"],
       rows=["limit.r701-count", "req.r701-models", "req.r701-control", "thing.roborio-kind"]
       + [x.id for x in ROBORIO_MODELS], object=["thing.roborio"]),
    st("st.r701-2", "R701", "with image version 2022_v4.0 or later.", "MUST", "thing.roborio", "image version",
       measure="VERSION", number=num("2022.4.0", None, "version"), when=["INSPECTION"], rows=["limit.r701-image"]),
    st("st.r701-3", "R701", "There are no rules that prohibit co-processors, provided commands originate from the roboRIO "
       "to enable and disable all power regulating devices. This includes motor controllers legally wired to the CAN bus.",
       "IS", "req.r701-control", "box", rows=["req.r701-control"]),
    st("st.r702-1", "R702", "1 OpenMesh wireless bridge (P/N: OM5P-AN or OM5P-AC), that has been configured with the "
       "appropriate encryption key for your team number at each event, is the only permitted device for communicating to "
       "and from the ROBOT during the MATCH.", "ONLY_THESE", "thing.robot", "communicate", among=["thing.robot-radio-kind"],
       object=[f"{x.id}:OWN" for x in RADIO_MODELS] + ["thing.wireless-bridge"], when=["INSPECTION"],
       rows=["req.r702-models", "limit.r702-count", "req.r702-key", "thing.robot-radio-kind"]
       + [x.id for x in RADIO_MODELS]),
]

ROBORIO_ETHERNET = part("thing.roborio-ethernet-port", "roboRIO Ethernet port", (R703,), part_of=(ROBORIO,))
REQ_R703 = req("req.r703", "Use specific Ethernet port for roboRIO", (R703,), ROBORIO_ETHERNET, Must.MUST,
               involves=(own(RADIO_POE_PORT),), when=INSP, judged=IJ)
ST += [
    st("st.r703-1", "R703", "The roboRIO Ethernet port must be connected to the wireless bridge port labeled “18-24 vPOE” "
       "(either directly, via a network switch, via an RPM, or via a CAT5 Ethernet pigtail).", "MUST",
       "thing.roborio-ethernet-port", "be connected", demand=["JUDGED"], object=["thing.radio-poe-port:OWN"],
       when=["INSPECTION"], rows=["req.r703", "thing.roborio-ethernet-port"]),
    st("st.r703-2", "R703", "Note: Placing a switch between the roboRIO and radio may impede the ability for FIELD STAFF to "
       "troubleshoot roboRIO connection issues on the FIELD. Teams may be asked to connect directly between the radio and "
       "the roboRIO as part of troubleshooting efforts.", "IS", "", "event", scope="OUT_EVENT"),
]

# R704 bandwidth and ports (Table 9-5)
T9_5 = table_source("Table 9-5", "Table 9-5")
LINK = part("thing.robot-console-link", "communication between the ROBOT and the OPERATOR CONSOLE", (R704,))
UDP, TCP, HTTP = (part(f"thing.port-{k.lower()}", f"network port used over {k}", (R704, T9_5), part_of=(LINK,))
                  for k in ("UDP", "TCP", "HTTP"))
PORTS = thing("thing.network-ports", "network ports", (R704, T9_5), ThingKind.GROUPING, ER, NS, members=(UDP, TCP, HTTP))
_KIND_OF = {"UDP/TCP": (UDP, TCP), "TCP": (TCP,), "UDP": (UDP,), "HTTP": (HTTP,)}


def _port_bound(text: str):
    kind, nums = text.split(" ", 1)
    lo, _, hi = nums.partition("-")
    return _KIND_OF[kind], IdNumber(int(lo)), IdNumber(int(hi or lo))


_T95 = table_rows("Table 9-5")[1:]
_first = _port_bound(_T95[0]["values"][0])
LIMIT_R704_PORTS = limit("limit.r704-ports", "restricted to network ports listed in Table 9-5", (R704, T9_5), PORTS,
                         Measure.ID_NUMBER, basis=Basis.SETTING, least=_first[1], most=_first[2], only=_first[0],
                         or_meets=tuple(Bound(basis=Basis.SETTING, least=b[1], most=b[2], edges=Edges.ALLOWED, only=b[0])
                                        for b in (_port_bound(r["values"][0]) for r in _T95[1:])),
                         when=INSP, judged=IJ)
LIMIT_R704_RATE = limit("limit.r704-bandwidth", "may not exceed 4 Mbits/second", (R704,), LINK, Measure.DATA_RATE,
                        most=DataRate(4, "Mbit/s"), when=(Stage.ALWAYS,), judged=Judge.FIELD_SYSTEM)
# READING: R704 "restricted to network ports listed in Table 9-5": the ports a team sets (basis SETTING), one Limit on a
# GROUPING of the kinds Table 9-5 prints (UDP, TCP, HTTP: read as printed, `patterns port`), each row a way with `only`
# its kinds. The "Designation" column is not binding: "Teams may use these ports as they wish if they do not employ them
# as outlined above". The box: "the 4 Mbit limit will be strictly enforced by the wireless bridge" (judged by the field
# system).
ST += [
    st("st.r704-1", "R704", "Communication between the ROBOT and the OPERATOR CONSOLE may not exceed 4 Mbits/second", "MUST",
       "thing.robot-console-link", "exceed", measure="DATA_RATE", number=num(None, "4", "Mbit/s"), when=["ALWAYS"],
       rows=["limit.r704-bandwidth", "thing.robot-console-link"]),
    st("st.r704-2", "R704", "and is restricted to network ports listed in Table 9-5.", "MUST", "thing.network-ports",
       "use", measure="ID_NUMBER", number=num("1180", "1190", "no."), when=["INSPECTION"],
       rows=["limit.r704-ports", "thing.network-ports", "thing.port-udp", "thing.port-tcp", "thing.port-http"]),
] + [
    st(f"st.table-9-5-{n}", "Table 9-5", r["quote"], "IS", "limit.r704-ports", "port", rows=["limit.r704-ports"],
       object=["thing.network-ports", "thing.port-udp", "thing.port-tcp", "thing.port-http"])
    for n, r in enumerate(_T95, 1)
] + [
    st("st.r704-3", "R704", "Teams may use these ports as they wish if they do not employ them as outlined above (i.e. TCP "
       "1180 can be used to pass data back and forth between the ROBOT and the Driver Station Software if the team chooses "
       "not to use the camera on USB).", "IS", "limit.r704-ports", "designation", rows=["limit.r704-ports"]),
    st("st.r704-4", "R704", rule_text("R704", "Note that the 4 Mbit limit", "may not accommodate this."), "IS",
       "limit.r704-bandwidth", "box", rows=["limit.r704-bandwidth"]),
]

DS_SOFTWARE = part("thing.driver-station-software", "Driver Station Software", (R705, R901), part_of=(CONSOLE,))
WIRELESS_KIND = part("thing.robot-wireless-communication", "wireless communication to, from, or within the ROBOT", (R707,))
R705_R708 = [
    req("req.r705", "Configure devices for your team number", (R705,), ROBOT, Must.MUST,
        involves=(own(ROBORIO), own(DS_SOFTWARE), own(RADIO)), when=INSP, judged=IJ),
    req("req.r706", "Don't bypass the ARENA network", (R706,), ROBOT, Must.MUST, involves=(own(CONSOLE),), when=MATCH,
        judged=Judge.OFFICIALS),
    req("req.r707", "No other wireless allowed", (R707,), ROBOT, Must.ONLY_THESE, among=(WIRELESS_KIND,),
        involves=(own(RADIO), own(EVENT_TAG)), when=INSP, judged=IJ),
    req("req.r708", "Wireless bridge must be visible", (R708,), RADIO, Must.MUST, when=INSP, judged=IJ),
]
# READING: R707 "No form of wireless communication shall be used ... except those required per R702, R706, and tags used
# for location detection systems if provided by the event": an allow-list among the robot's wireless communication (the
# radio, the event's tag). The box: visual-spectrum devices and non-RF sensors are not wireless communication (not of
# that kind).
ST += [
    st("st.r705-1", "R705", "The roboRIO, Driver Station Software, and wireless bridge must be configured to correspond to "
       "the correct team number, per the procedures defined in the FIRST Robotics Competition Control System "
       "documentation.", "MUST", "thing.robot", "configure", demand=["JUDGED"],
       object=["thing.roborio:OWN", "thing.driver-station-software:OWN", "thing.wireless-bridge:OWN"],
       when=["INSPECTION"], rows=["req.r705", "thing.driver-station-software"]),
    st("st.r706-1", "R706", "All signals must originate from the OPERATOR CONSOLE and be transmitted to the ROBOT via the "
       "ARENA Ethernet network.", "MUST", "thing.robot", "originate", demand=["JUDGED"],
       object=["thing.operator-console:OWN"], when=["period.auto", "period.teleop"], rows=["req.r706"]),
    st("st.r707-1", "R707", "No form of wireless communication shall be used to communicate to, from, or within the ROBOT, "
       "except those required per R702, R706, and tags used for location detection systems if provided by the event.",
       "ONLY_THESE", "thing.robot", "communicate", among=["thing.robot-wireless-communication"],
       object=["thing.wireless-bridge:OWN", "thing.location-tag:OWN"], when=["INSPECTION"],
       rows=["req.r707", "thing.robot-wireless-communication"]),
    st("st.r707-2", "R707", rule_text("R707", "Devices that employ signals in the visual spectrum",
                                      "this rule doesn’t apply."), "IS", "thing.robot-wireless-communication", "box",
       rows=["thing.robot-wireless-communication"]),
    st("st.r708-1", "R708", "The wireless bridge must be mounted on the ROBOT such that the diagnostic lights are visible to "
       "FIELD STAFF.", "MUST", "thing.wireless-bridge", "be mounted", demand=["JUDGED"], when=["INSPECTION"],
       rows=["req.r708"]),
    st("st.r708-2", "R708", "Teams are encouraged to mount the wireless bridge away from noise generating devices such as "
       "motors, PCM(s)/PH(s), and VRM(s)/RPM(s).", "IS", "", "advice", scope="OUT_NOT_A_RULE"),
]

# R709 RSL
RSL = part("thing.rsl", "diagnostic ROBOT Signal Light (RSL) (P/N 855PB-B12ME522)", (R709,))
RSL_TERMINALS = part("thing.roborio-rsl-terminals", "“RSL” supply terminals on the roboRIO", (R709,), part_of=(ROBORIO,))
ROBOT_FRONT = part("thing.robot-front", "the front of the ROBOT", (R709,), term=Blank.NOT_STATED)
RSL_VISIBLE = state("ach.rsl-easily-visible", "easily visible while standing 3 ft. in front of the ROBOT", (R709,),
                    Actor.PART, involves=(RSL,), judged=IJ)
RSL_VISIBLE_DIST = dim("dim.rsl-visible-distance", "3 ft. in front of the ROBOT", (R709,), RSL_VISIBLE, Measure.DISTANCE,
                       Band(nominal=ftin(3), least=NS, most=NS, exactness=Exactness.EXACT), own(ROBOT_FRONT))
R709_ROWS = [
    limit("limit.r709-count", "at least 1, but no more than 2 RSL", (R709,), RSL, Measure.COUNT, least=Count(1),
          most=Count(2), per=(Per.EACH_ROBOT,), when=INSP, judged=IJ),
    req("req.r709-a", "RSL easily visible", (R709,), RSL, Must.MUST, demands=(in_state(A, RSL_VISIBLE),), when=INSP,
        judged=IJ),
    req("req.r709-b", "RSL connected to the roboRIO RSL supply terminals", (R709,), RSL, Must.MUST,
        involves=(own(RSL_TERMINALS),), when=INSP, judged=IJ),
    req("req.r709-c", "RSL wired for solid light operation", (R709,), RSL, Must.MUST, when=INSP, judged=IJ),
]
ST += [
    st("st.r709-1", "R709", "ROBOTS must use at least 1, but no more than 2, diagnostic ROBOT Signal Light (RSL) (P/N "
       "855PB-B12ME522).", "MUST", "thing.rsl", "use", measure="COUNT", number=num("1", "2", "items"),
       when=["INSPECTION"], rows=["limit.r709-count", "thing.rsl"]),
    st("st.r709-a-1", "R709", "mounted on the ROBOT such that it is easily visible while standing 3 ft. (~ 100 cm) in front "
       "of the ROBOT,", "MUST", "thing.rsl", "be mounted", item="A", demand=["STATE"], when=["INSPECTION"],
       rows=["req.r709-a", "ach.rsl-easily-visible", "dim.rsl-visible-distance", "thing.robot-front"]),
    st("st.r709-b-1", "R709", "connected to the “RSL” supply terminals on the roboRIO, and", "MUST", "thing.rsl",
       "be connected", item="B", demand=["JUDGED"], when=["INSPECTION"],
       rows=["req.r709-b", "thing.roborio-rsl-terminals"]),
    st("st.r709-c-1", "R709", "wired for solid light operation, by placing a jumper between the “La” and “Lb” terminals on "
       "the light per Figure 9-16.", "MUST", "thing.rsl", "be wired", item="C", demand=["JUDGED"], when=["INSPECTION"],
       rows=["req.r709-c"]),
    st("st.r709-2", "R709", "Please see How to Wire an FRC Robot for connection details.", "IS", "", "advice",
       scope="OUT_NOT_A_RULE"),
]

# R710 control system devices not modified
CONTROL_DEVICES = thing("thing.control-system-devices", "control system devices (R710)", (R710,), ThingKind.GROUPING, ER,
                        NS, members=(DS_SOFTWARE, ROBORIO, PD_DEVICE, PNEUMATICS_CONTROLLER, VRM, RPM, RSL, MAIN_BREAKER,
                                     MOTOR_CONTROLLER, RELAY_MODULE, RADIO, BATTERY))
SPIKE_FUSE = part("thing.spike-fuse", "fuse on a Spike H-Bridge Relay", (R710,), part_of=(SPIKE,))
SPIKE_FUSE_COMPRESSOR = state("ach.spike-fuse-powering-compressor", "Spike fuse, the relay powering the compressor",
                              (R710,), Actor.PART, involves=(SPIKE_FUSE,), judged=IJ)
MC_INTEGRAL_WIRES = part("thing.motor-controller-integral-wires", "integral wires on motor controllers", (R710,),
                         part_of=(MOTOR_CONTROLLER,))
SRX_COVER = part("thing.talon-srx-data-port-cover", "the cover of the Talon SRX data port", (R710,),
                 part_of=(PRD_MODELS["talon-srx"],))
PDP_COVER = part("thing.pdp-input-terminal-cover", "the input terminal cover of the PDP", (R710,), part_of=(PDP,))
RIO2_SD = part("thing.roborio-2-sd-card", "the roboRIO 2.0 SD card", (R710,), part_of=(ROBORIO_MODELS[1],))
JAGUAR_JUMPERS = part("thing.jaguar-limit-switch-jumpers", "limit switch jumpers of a Jaguar motor controller", (R710,),
                      part_of=(PRD_MODELS["jaguar"],))
RADIO_PLATE = part("thing.radio-aluminum-plate", "aluminum plate inside the wireless bridge", (R710,), part_of=(RADIO,))
REQ_R710 = req("req.r710", "Only specified modifications to control system devices permitted", (R710,), ROBOT,
               Must.MUST_NOT, involves=(own(CONTROL_DEVICES),),
               excludes=(own(SPIKE_FUSE_COMPRESSOR), own(MC_INTEGRAL_WIRES), own(SRX_COVER), own(PDP_COVER), own(RIO2_SD),
                         own(JAGUAR_JUMPERS), own(RADIO_PLATE)), when=INSP, judged=IJ)
# READING: R710 "shall not be tampered with, modified, or adjusted in any way ..., with the following exceptions": a
# judged MUST_NOT; exceptions naming parts are `excludes` (D the Spike's fuse when it powers the compressor: a part
# state; J Jaguar limit-switch jumpers; L integral motor controller wires; N the Talon SRX data port cover; O the radio's
# inner plate; P the PDP input terminal cover; Q the roboRIO 2.0 SD card "of any capacity"); kinds of work (A code, B
# calibration, C fans attached, E connections, F fasteners, G thermal material, H labeling, I jumpers, K firmware, M
# repairs) stay in the quote (`patterns modif`).
ST += [
    st("st.r710-1", "R710", "The Driver Station Software, roboRIO, PDP/PDH, PCM(s)/PH(s), VRM(s)/RPM(s), RSL, 120A breaker, "
       "motor controllers, MXP devices used to control actuators per R713-C, relay modules (per R503-B), wireless bridge, "
       "and batteries shall not be tampered with, modified, or adjusted in any way (tampering includes drilling, cutting, "
       "machining, rewiring, disassembling, painting, etc.), with the following exceptions:", "MUST_NOT", "thing.robot",
       "modify", demand=["JUDGED"], object=["thing.control-system-devices:OWN"],
       exceptions=[("LEFT_OUT", "A-Q")], when=["INSPECTION"], rows=["req.r710", "thing.control-system-devices"]),
] + [
    st(f"st.r710-{x.lower()}-1", "R710", q, "MAY", "req.r710", "modify", item=x, rows=r_)
    for x, q, r_ in (
        ("A", "User programmable code in the roboRIO may be customized.", ["req.r710"]),
        ("B", "Motor controllers may be calibrated as described in owner's manuals.", ["req.r710"]),
        ("C", "Fans may be attached to motor controllers and may be powered from the power input terminals.", ["req.r710"]),
        ("D", "If powering the compressor, the fuse on a Spike H-Bridge Relay may be replaced with a VB3A-20A Snap-Action "
              "circuit breaker.", ["thing.spike-fuse", "ach.spike-fuse-powering-compressor"]),
        ("E", "Wires, cables, and signal lines may be connected via the standard connection points provided on the "
              "devices.", ["req.r710"]),
        ("F", "Fasteners (including adhesives) may be used to attach the device to the OPERATOR CONSOLE or ROBOT or to "
              "secure cables to the device.", ["req.r710"]),
        ("G", "Thermal interface material may be used to improve heat conduction.", ["req.r710"]),
        ("H", "Labeling may be applied to indicate device purpose, connectivity, functional performance, etc.",
         ["req.r710"]),
        ("I", "Jumpers may be changed from their default location.", ["req.r710"]),
        ("J", "Limit switch jumpers may be removed from a Jaguar motor controller and a custom limit switch circuit may be "
              "substituted.", ["thing.jaguar-limit-switch-jumpers"]),
        ("K", "Device firmware may be updated with manufacturer supplied firmware.", ["req.r710"]),
        ("L", "Integral wires on motor controllers may be cut, stripped, and/or connectorized.",
         ["thing.motor-controller-integral-wires"]),
        ("M", "Devices may be repaired, provided the performance and specifications of the device after the repair are "
              "identical to those before the repair.", ["req.r710"]),
        ("N", "The cover may be removed from the Talon SRX data port.", ["thing.talon-srx-data-port-cover"]),
        ("O", "Electrical tape may be applied to the aluminum plate inside the wireless bridge.",
         ["thing.radio-aluminum-plate"]),
        ("P", "The input terminal cover from the PDP may be omitted (no other element may be installed using the threaded "
              "holes to install something in place of the PDP terminal cover).", ["thing.pdp-input-terminal-cover"]),
        ("Q", "The roboRIO 2.0 SD card may be replaced with an SD card of any capacity.", ["thing.roborio-2-sd-card"]))
] + [
    st("st.r710-2", "R710", rule_text("R710", "Please note that the Driver Station Software is a separate application",
                                      "customize their Dashboard code."), "IS", "req.r710", "box", rows=["req.r710"]),
    st("st.r710-3", "R710", rule_text("R710", "Please note that while repairs are permitted",
                                      "OM5P-AC Radio Modification article."), "IS", "req.r710", "box", rows=["req.r710"]),
]

# R711-R718
GL_PASSIVE = glossary("PASSIVE CONDUCTOR")
GL_ACTIVE = glossary("ACTIVE DEVICE")
ROBORIO_12V_INPUT = part("thing.roborio-12v-input", "the roboRIO's designated 12VDC input", (R711,), part_of=(ROBORIO,))
SIGNAL_SOURCE = part("thing.control-signal-source", "control signal source", (R712, R714))
MXP_PWM = part("thing.mxp-pwm-pins", "PWM pins of the MXP", (R712, R713), part_of=(ROBORIO,))
ROBORIO_DIO = part("thing.roborio-dio", "roboRIO Digital I/O", (R712,), part_of=(ROBORIO,))
PWM_MC = part("thing.pwm-motor-controller", "PWM motor controller or servo controller", (R712,))
PASSIVE_NET = part("thing.mxp-passive-conductor-network", "network of PASSIVE CONDUCTORS extending the PWM pins",
                   (R713, GL_PASSIVE))
MXP_MOTOR_PRD = part("thing.mxp-controlled-prd", "power regulating device of a motor controlled via the MXP", (R713,))
ACTIVE_DEVICES = [part(f"thing.mxp-active-{_slug(n)}", n, (R713, GL_ACTIVE), part_of=(ROBOT, MXP_MOTOR_PRD)) for n in (
    "Kauai Labs navX MXP", "Kauai Labs navX2 MXP", "RCAL MXP Daughterboard", "REV Robotics RIOduino",
    "REV Robotics Digit Board", "West Coast Products Spartan Sensor Board", "Huskie Robotics HUSKIE 2.0 Board")]
MXP_PATH = part("thing.mxp-connection", "connection of a motor's power regulating device through the MXP", (R713,))
CAN_MC = part("thing.can-motor-controller", "CAN motor controller", (R714,))
CAN_BUS = part("thing.roborio-can-bus", "the roboRIO's built-in CAN bus", (R715, R716), part_of=(ROBORIO,))
CANIVORE = part("thing.canivore", "CTR Electronics CANivore USB-to-CAN adapter (P/N 21-678682)", (R718, R714, R717))
BOTH_SIGNALS = state("ach.can-controller-pwm-and-can", "CAN motor controller wired by both PWM and CAN", (R714,),
                     Actor.PART, involves=(CAN_MC,), judged=IJ)
R711_R718 = [
    req("req.r711", "Don't connect motor outputs to roboRIO", (R711,), ROBORIO, Must.MUST_NOT,
        excludes=(own(ROBORIO_12V_INPUT),), when=INSP, judged=IJ),
    req("req.r712-relay", "relay modules connected to roboRIO Relay ports", (R712,), RELAY_MODULE, Must.ONLY_THESE,
        among=(SIGNAL_SOURCE,), involves=(own(ROBORIO_RELAY_PORT), own(MXP_PWM)), when=INSP, judged=IJ),
    req("req.r712-pwm", "servo controllers and PWM controllers connected to PWM ports", (R712,), PWM_MC, Must.ONLY_THESE,
        among=(SIGNAL_SOURCE,), involves=(own(ROBORIO_PWM), own(SPARTAN_PWM), own(MXP_PWM)), when=INSP, judged=IJ),
    req("req.r712-nidec-dio", "Nidec Dynamo controller also connected to the roboRIO Digital I/O", (R712,),
        PRD_MODELS["nidec-controller"], Must.MUST, involves=(own(ROBORIO_DIO),), when=INSP, judged=IJ),
    req("req.r713", "Only approved MXP devices can control actuators", (R713,), MXP_MOTOR_PRD, Must.ONLY_THESE,
        among=(MXP_PATH,), involves=(own(MXP_PWM), own(PASSIVE_NET)) + tuple(own(x) for x in ACTIVE_DEVICES), when=INSP,
        judged=IJ),
    limit("limit.r713-one-active", "via 1 approved ACTIVE DEVICE", (R713,),
          thing("thing.mxp-active-devices", "approved MXP ACTIVE DEVICES", (R713,), ThingKind.GROUPING, ER, NS,
                members=tuple(ACTIVE_DEVICES)), Measure.COUNT, most=Count(1), per=(MXP_MOTOR_PRD,), when=INSP,
          judged=IJ),
    req("req.r714", "Control CAN motor controllers from the roboRIO", (R714, R718), CAN_MC, Must.ONLY_THESE,
        among=(SIGNAL_SOURCE,), involves=(own(ROBORIO_PWM), own(MXP_PWM), own(CAN_BUS), own(CANIVORE)), when=INSP,
        judged=IJ),
    limit("limit.r714-not-both", "PWM and CAN not wired simultaneously", (R714,), BOTH_SIGNALS, Measure.COUNT,
          most=Count(0), per=(Per.EACH_ROBOT,), when=INSP, judged=IJ),
    req("req.r715", "Control PCM/PH(S) from roboRIO", (R715,), PNEUMATICS_CONTROLLER, Must.MUST, involves=(own(CAN_BUS),),
        when=INSP, judged=IJ),
    req("req.r716", "Connect the PDP/PDH to the roboRIO CAN bus", (R716,), PD_DEVICE, Must.MUST, involves=(own(CAN_BUS),),
        when=INSP, judged=IJ),
    req("req.r717", "Don't alter the CAN bus", (R717, R718), ROBOT, Must.MUST_NOT, involves=(own(CAN_BUS),),
        excludes=(own(CANIVORE),), when=INSP, judged=IJ),
]
# READING: R712 "connected to a corresponding port (relays to Relay ports, servo controllers and PWM controllers to PWM
# ports) on the roboRIO (either directly or through a WCP Spartan Sensor Board) or via a legal MXP connection": an
# allow-list of signal sources per device kind; "with the exception of the Nidec Dynamo motor controller which must
# also be connected to the roboRIO Digital I/O" a MUST of its own. R713 "via 1 approved ACTIVE DEVICE": the list and a
# COUNT most 1 per device. R714 "but both shall not be wired simultaneously on the same device": a forbidden part state.
# R718 only permits (the CANivore): it joins R714's list and is left out of R717's prohibition (citing R718).
ST += [
    st("st.r711-1", "R711", "Neither 12VDC power nor relay module or motor controller outputs shall be directly connected to "
       "the roboRIO, with the exception of the designated 12VDC input.", "MUST_NOT", "thing.roborio", "be connected",
       demand=["JUDGED"], exceptions=[("LEFT_OUT", "the designated 12VDC input")], when=["INSPECTION"],
       rows=["req.r711", "thing.roborio-12v-input"]),
    st("st.r712-1", "R712", "Every relay module (per R503-B), servo controller, and PWM motor controller shall be connected "
       "to a corresponding port (relays to Relay ports, servo controllers and PWM controllers to PWM ports) on the roboRIO "
       "(either directly or through a WCP Spartan Sensor Board) or via a legal MXP connection (per R713).", "ONLY_THESE",
       "thing.pwm-motor-controller", "be connected", among=["thing.control-signal-source"],
       object=["thing.roborio-pwm-port:OWN", "thing.spartan-pwm-port:OWN", "thing.mxp-pwm-pins:OWN",
               "thing.roborio-relay-port:OWN"], when=["INSPECTION"],
       rows=["req.r712-relay", "req.r712-pwm", "thing.control-signal-source", "thing.pwm-motor-controller",
             "thing.mxp-pwm-pins"]),
    st("st.r712-2", "R712", "They shall not be controlled by signals from any other source, with the exception of the Nidec "
       "Dynamo motor controller which must also be connected to the roboRIO Digital I/O.", "MUST",
       "thing.prd-nidec-controller", "be connected", demand=["JUDGED"], object=["thing.roborio-dio:OWN"],
       when=["INSPECTION"], rows=["req.r712-nidec-dio", "thing.roborio-dio"]),
    st("st.r713-1", "R713", "If a motor is controlled via the MXP, its power regulating device must be connected by 1 of the "
       "following methods:", "ONLY_THESE", "thing.mxp-controlled-prd", "be connected", among=["thing.mxp-connection"],
       object=["thing.mxp-pwm-pins:OWN", "thing.mxp-passive-conductor-network:OWN"]
       + [f"{x.id}:OWN" for x in ACTIVE_DEVICES], when=["INSPECTION"],
       rows=["req.r713", "thing.mxp-connection", "thing.mxp-controlled-prd", "thing.mxp-passive-conductor-network"]
       + [x.id for x in ACTIVE_DEVICES]),
    st("st.r713-2", "R713", "via 1 approved ACTIVE DEVICE:", "MUST", "thing.mxp-active-devices", "connect", item="C",
       measure="COUNT", number=num(None, "1", "items"), when=["INSPECTION"],
       rows=["limit.r713-one-active", "thing.mxp-active-devices"]),
    st("st.r713-3", "R713", rule_text("R713", "A PASSIVE CONDUCTOR is any device", "in accordance with B."), "IS",
       "thing.mxp-passive-conductor-network", "box", rows=["thing.mxp-passive-conductor-network"]),
    st("st.glossary-passive-conductor-1", "Glossary: PASSIVE CONDUCTOR", GLOSSARY["PASSIVE CONDUCTOR"]["quote"], "IS",
       "thing.mxp-passive-conductor-network", "is", rows=["thing.mxp-passive-conductor-network"]),
    st("st.glossary-active-device-1", "Glossary: ACTIVE DEVICE", GLOSSARY["ACTIVE DEVICE"]["quote"], "IS",
       "thing.mxp-active-devices", "is", rows=[x.id for x in ACTIVE_DEVICES]),
    st("st.r714-1", "R714", "Each CAN motor controller must be controlled with signal inputs sourced from the roboRIO and "
       "passed via either a PWM (wired per R713) or CAN bus (either directly or daisy-chained via another CAN bus device) "
       "signal,", "ONLY_THESE", "thing.can-motor-controller", "be controlled", among=["thing.control-signal-source"],
       object=["thing.roborio-pwm-port:OWN", "thing.mxp-pwm-pins:OWN", "thing.roborio-can-bus:OWN", "thing.canivore:OWN",
               "thing.control-signal-source"],
       when=["INSPECTION"], rows=["req.r714", "thing.can-motor-controller"]),
    st("st.r714-2", "R714", "but both shall not be wired simultaneously on the same device.", "MUST",
       "ach.can-controller-pwm-and-can", "be wired", measure="COUNT", number=num(None, "0", "items"),
       when=["INSPECTION"], rows=["limit.r714-not-both", "ach.can-controller-pwm-and-can"]),
    st("st.r714-3", "R714", rule_text("R714", "As long as the CAN bus is wired legally", "fit the intent of R701)."), "IS",
       "req.r714", "box", rows=["req.r714"]),
    st("st.r715-1", "R715", "Each PCM/PH must be controlled with signal inputs sourced from the roboRIO and passed via a CAN "
       "bus connection from the built-in CAN on the roboRIO (either directly or daisy-chained via another CAN bus "
       "device).", "MUST", "thing.pneumatics-controller", "be controlled", demand=["JUDGED"],
       object=["thing.roborio-can-bus:OWN"], when=["INSPECTION"], rows=["req.r715"]),
    st("st.r716-1", "R716", "The PDP/PDH CAN interface must be connected to the built-in CAN bus on the roboRIO (either "
       "directly or daisy-chained via another CAN bus device).", "MUST", "thing.power-distribution-device",
       "be connected", demand=["JUDGED"], object=["thing.roborio-can-bus:OWN"], when=["INSPECTION"], rows=["req.r716"]),
    st("st.r716-2", "R716", "For documentation on how to wire the CAN bus connections see How to Wire an FRC ROBOT.", "IS",
       "", "advice", scope="OUT_NOT_A_RULE"),
    st("st.r717-1", "R717", "No device that interferes with, alters, or blocks communications among the roboRIO and the "
       "PDP/PDH, PCMs/PHs, and/or CAN motor controllers on the bus will be permitted.", "MUST_NOT", "thing.robot",
       "interfere", demand=["JUDGED"], object=["thing.roborio-can-bus:OWN", "thing.canivore"], when=["INSPECTION"],
       rows=["req.r717"]),
    st("st.r717-2", "R717", "Only 1 wire should be inserted into each Weidmuller CAN connector terminal. For documentation "
       "on how to wire the CAN bus connections see How to Wire an FRC ROBOT.", "IS", "", "advice",
       scope="OUT_NOT_A_RULE"),
    st("st.r718-1", "R718", "Additional CAN bus connections may be added to the roboRIO using the CTR Electronics "
       "CANivoreTM P/N 21-678682 USB-to-CAN adapter.", "MAY", "thing.canivore", "be added",
       rows=["thing.canivore", "req.r714", "req.r717"]),
    st("st.r718-2", "R718", "Any additional CAN bus added in this manner satisfies the requirements of R714 (i.e. you may "
       "connect motor controllers to this additional bus).", "IS", "req.r714", "satisfies", rows=["req.r714"]),
]
# ---- 9.8 Pneumatic system ("apply at all times while at the event": Stage.ALWAYS)
S9_8 = section("9.8", 99, "In order to maintain safety, the rules in this section apply at all times while at the "
               "event, not just while the ROBOT is on the FIELD for MATCHES.")
P98 = (S9_8,)
PNEU = part("thing.pneumatic-part", "pneumatic part", (R801, R802, R804) + P98)
HIGH_SIDE = part("thing.pneumatic-high-pressure-circuit", "high-pressure pneumatic circuit upstream from the regulator",
                 (R805, R807, R809, R812) + P98)
WORKING_SIDE = part("thing.pneumatic-working-circuit", "working (downstream) pneumatic circuit", (R808,) + P98)


def pneu(k, lab, srcs, part_of=(ROBOT,)):
    return part(f"thing.pneumatic-{k}", lab, tuple(srcs) + P98, part_of=part_of)


VENT_PLUG = pneu("vent-plug", "pressure vent plug valve", (R804, R805, R809, R813), (ROBOT, HIGH_SIDE))
RELIEF = pneu("relief-valve", "pressure relief valve", (R804, R805, R809, R811), (ROBOT, HIGH_SIDE))
SOLENOID_VALVE_PORT = pneu("solenoid-valve-threaded-port", "solenoid valve NPT, BSPP, or BSPT port", (R804,))
SOLENOID_VALVE_QC = pneu("solenoid-valve-quick-connect", "solenoid valve integrated quick connect tubing connection",
                         (R804,))
TUBING = pneu("tubing", "pneumatic tubing", (R804, R809), (ROBOT, HIGH_SIDE, WORKING_SIDE))
GAUGES = pneu("gauges-and-fittings", "pressure transducers, gauges, needle valves, manifolds, connecting fittings", (R804,
              R809), (ROBOT, HIGH_SIDE, WORKING_SIDE))
STORED_GAUGE = pneu("stored-pressure-gauge", "stored pressure gauge", (R805, R810), (ROBOT, HIGH_SIDE))
WORKING_GAUGE = pneu("working-pressure-gauge", "working pressure gauge", (R805, R810), (ROBOT, WORKING_SIDE))
CHECK_VALVE = pneu("check-and-quick-exhaust-valves", "check and quick exhaust valves", (R804,))
SHUTOFF = pneu("shutoff-valve", "shutoff valve relieving downstream pressure to atmosphere when closed", (R804,))
REGULATOR = pneu("regulator", "pressure regulator", (R804, R805, R808))
CYLINDER = pneu("cylinders-and-actuators", "pneumatic cylinders, linear actuators, and rotary actuators", (R804,),
                (ROBOT, WORKING_SIDE))
TANK = pneu("storage-tank", "pneumatic storage tank", (R804, R809), (ROBOT, HIGH_SIDE))
CLIPPARD_WHITE = pneu("clippard-avt-pp-41", "white Clippard tank (P/N AVT-PP-41)", (R804,))
FILTER = pneu("filter", "debris or coalescing (water) filter", (R804, R809), (ROBOT, HIGH_SIDE, WORKING_SIDE))
VENTURI = pneu("venturi-valve", "Venturi valve (its high-pressure side)", (R804,))
PRESSURE_SWITCH = pneu("pressure-switch", "pressure switch", (R805, R809, R812), (ROBOT, HIGH_SIDE))
NASON, REV_SENSOR = (pneu(k, lab, (R805, R812), (ROBOT, HIGH_SIDE)) for k, lab in (
    ("nason-sm-2b-115r-443", "Nason pressure switch (P/N SM-2B-115R/443)"),
    ("rev-11-1107", "REV Robotics Analog Pressure Sensor (P/N REV-11-1107)")))
PRESSURE_SWITCH_KIND = part("thing.pressure-switch-kind", "pressure switch or sensor", (R812,) + P98)
COMPRESSOR_P = COMPRESSOR
PH_MODEL = PRD_MODELS["ph"]
SOLENOID_VALVE_PORTS = thing("thing.solenoid-valve-connections", "solenoid valve port or tubing connection", (R804,) + P98,
                             ThingKind.GROUPING, ER, NS, members=(SOLENOID_VALVE_PORT, SOLENOID_VALVE_QC))
DOWNSTREAM = state("ach.pneumatic-item-downstream-of-regulator", "installed downstream of the primary relieving regulator",
                   (R802,) + P98, Actor.PART, involves=(PNEU,), judged=IJ)
PNEU_COTS = state("ach.pneumatic-item-cots", "COTS pneumatic device", (R802,) + P98, Actor.PART, involves=(PNEU,),
                  judged=IJ)
USES_PNEUMATICS = state("ach.robot-uses-pneumatics", "pneumatic COMPONENTS are used", (R805,) + P98, Actor.ROBOT,
                        conditions=(Measured(subject=PNEU, measure=Measure.COUNT, basis=Basis.MEASURED,
                                             per=(Per.EACH_ROBOT,), least=Count(1), most=Unbounded.UNBOUNDED,
                                             edges=Edges.ALLOWED),))
R801_R804 = [
    req("req.r801-r804", "Only use explicitly permitted pneumatic parts", (R801, R804) + P98, ROBOT, Must.ONLY_THESE,
        among=(PNEU,), involves=tuple(own(x) for x in (VENT_PLUG, RELIEF, SOLENOID_VALVE_PORT, SOLENOID_VALVE_QC, TUBING,
                                                       GAUGES, STORED_GAUGE, WORKING_GAUGE, CHECK_VALVE, SHUTOFF,
                                                       REGULATOR, CYLINDER, TANK, COMPRESSOR, FILTER, VENTURI,
                                                       PRESSURE_SWITCH, NASON, REV_SENSOR)),
        excludes=(own(CLIPPARD_WHITE),), when=ALW, judged=IJ),
    req("req.r802-cots", "All pneumatic items must be COTS pneumatic devices", (R802,) + P98, ROBOT, Must.ONLY_THESE,
        among=(PNEU,), involves=(own(PNEU_COTS),), when=ALW, judged=IJ),
    limit("limit.r802-a", "rated for pressure of at least 125psi", (R802,) + P98, PNEU, Measure.PRESSURE,
          basis=Basis.STATED_BY_MAKER, least=Pressure(125, "psi"), excludes=(DOWNSTREAM,), when=ALW, judged=IJ),
    limit("limit.r802-b", "rated for pressure of at least 70psi", (R802,) + P98, PNEU, Measure.PRESSURE,
          basis=Basis.STATED_BY_MAKER, least=Pressure(70, "psi"), when=ALW, judged=IJ),
    limit("limit.r804-c", "solenoid valves: maximum ⅛ in. (nominal) port or ¼ in. quick connect", (R804,) + P98,
          SOLENOID_VALVE_PORTS, Measure.DIAMETER, basis=Basis.STATED_BY_MAKER, most=Length(Fraction(1, 8), "in"),
          only=(SOLENOID_VALVE_PORT,),
          or_meets=(Bound(basis=Basis.STATED_BY_MAKER, least=Length(Fraction(1, 4), "in"),
                          most=Length(Fraction(1, 4), "in"), edges=Edges.ALLOWED, only=(SOLENOID_VALVE_QC,)),),
          when=ALW, judged=IJ),
    limit("limit.r804-d", "tubing maximum ¼ in. (nominal) outside diameter", (R804,) + P98, TUBING, Measure.DIAMETER,
          basis=Basis.STATED_BY_MAKER, most=Length(Fraction(1, 4), "in"), when=ALW, judged=IJ),
    limit("limit.r804-h", "regulators with the maximum outlet pressure adjusted to no more than 60 psi", (R804,) + P98,
          REGULATOR, Measure.PRESSURE, basis=Basis.SETTING, most=Pressure(60, "psi"), when=ALW, judged=IJ),
    limit("limit.r804-b-flow", "relief valve capable of relieving at least 1 scfm", (R804,) + P98, RELIEF, Measure.FLOW,
          basis=Basis.STATED_BY_MAKER, least=Flow(1, "scfm"), when=ALW, judged=IJ),
]
# READING: R801 and R804 are one allow-list (R801: "no pneumatic parts other than those explicitly permitted in this
# section"; R804: "The only pneumatic system items permitted"): one row citing both, its kind the pneumatic part; J's
# "(with the exception of white Clippard tanks P/N AVT-PP-41)" comes off it (excludes). R804's box: devices that create
# a vacuum, gas shocks, air-filled wheels and pneumatic devices not part of a pneumatic system are not pneumatic devices
# (not of that kind). R802 "either: A. rated ... at least 125psi or B. installed downstream of the primary relieving
# regulator ..., and rated ... at least 70psi": two Limits, the looser on every item, the stricter leaving out the
# downstream ones (`patterns past the reducer`). R804-C a port size or an integrated quick connect: one Limit on the two
# connection kinds, `only` each its own way. R804-B's box ("preset or adjustable to 125 psi ... relieving at least 1
# scfm") gives the relief valve's flow; its 125 psi setting is R811's Limit.
ST += [
    st("st.9.8-1", "9.8", "In order to maintain safety, the rules in this section apply at all times while at the event, "
       "not just while the ROBOT is on the FIELD for MATCHES.", "IS", "", "apply at all times", when=["ALWAYS"], rows=[]),
    st("st.r801-1", "R801", "To satisfy multiple constraints associated with safety, consistency, inspection, and "
       "constructive innovation, no pneumatic parts other than those explicitly permitted in this section shall be used on "
       "the ROBOT.", "ONLY_THESE", "thing.robot", "use", among=["thing.pneumatic-part"], when=["ALWAYS"],
       rows=["req.r801-r804", "thing.pneumatic-part"]),
    st("st.r802-1", "R802", "All pneumatic items must be COTS pneumatic devices", "ONLY_THESE", "thing.robot", "use",
       among=["thing.pneumatic-part"], object=["ach.pneumatic-item-cots:OWN"], when=["ALWAYS"],
       rows=["req.r802-cots", "ach.pneumatic-item-cots"]),
    st("st.r802-a-1", "R802", "rated by their manufacturers for pressure of at least 125psi (~862 kPa) or", "MUST",
       "thing.pneumatic-part", "be rated", item="A", measure="PRESSURE", number=num("125", None, "psi"),
       exceptions=[("ELSEWHERE", "installed downstream of the primary relieving regulator (see R809), and rated for "
                                 "pressure of at least 70psi")], when=["ALWAYS"], rows=["limit.r802-a"]),
    st("st.r802-b-1", "R802", "installed downstream of the primary relieving regulator (see R809), and rated for pressure of "
       "at least 70psi (~483 kPa)", "MUST", "thing.pneumatic-part", "be rated", item="B", measure="PRESSURE",
       number=num("70", None, "psi"), when=["ALWAYS"],
       rows=["limit.r802-b", "ach.pneumatic-item-downstream-of-regulator"]),
    st("st.r802-2", "R802", "Any pressure specification such as “working,” “operating,” “maximum,” etc. may be used to "
       "satisfy the requirements of this rule. ... It is recommended that all pneumatic items be rated by their "
       "manufacturers for a working pressure of at least 60 psi (~414 kPa).", "IS", "limit.r802-a", "box",
       rows=["limit.r802-a", "limit.r802-b"]),
    st("st.r804-1", "R804", "The only pneumatic system items permitted on ROBOTS include the following items:",
       "ONLY_THESE", "thing.robot", "use", among=["thing.pneumatic-part"],
       object=[f"{x.id}:OWN" for x in (VENT_PLUG, RELIEF, SOLENOID_VALVE_PORT, SOLENOID_VALVE_QC, TUBING, GAUGES,
                                       STORED_GAUGE, WORKING_GAUGE, CHECK_VALVE, SHUTOFF, REGULATOR, CYLINDER, TANK,
                                       COMPRESSOR, FILTER, VENTURI, PRESSURE_SWITCH, NASON, REV_SENSOR)],
       exceptions=[("LEFT_OUT", "with the exception of white Clippard tanks P/N AVT-PP-41")], when=["ALWAYS"],
       rows=["req.r801-r804"] + [x.id for x in (VENT_PLUG, RELIEF, SOLENOID_VALVE_PORT, SOLENOID_VALVE_QC, TUBING, GAUGES,
                                                CHECK_VALVE, SHUTOFF, REGULATOR, CYLINDER, TANK, CLIPPARD_WHITE, FILTER,
                                                VENTURI)]),
    st("st.r804-c-1", "R804", "solenoid valves with a maximum ⅛ in. (nominal, ~3 mm) NPT, BSPP, or BSPT port diameter or "
       "integrated quick connect ¼ in. (nominal, ~6mm) outside diameter tubing connection,", "MUST",
       "thing.solenoid-valve-connections", "be", item="C", measure="DIAMETER", number=num(None, "1/8", "in"),
       when=["ALWAYS"], rows=["limit.r804-c", "thing.solenoid-valve-connections"]),
    st("st.r804-d-1", "R804", "additional pneumatic tubing, with a maximum ¼ in. (nominal, ~6 mm) outside diameter,", "MUST",
       "thing.pneumatic-tubing", "be", item="D", measure="DIAMETER", number=num(None, "1/4", "in"), when=["ALWAYS"],
       rows=["limit.r804-d"]),
    st("st.r804-h-1", "R804", "pressure regulators with the maximum outlet pressure adjusted to no more than 60 psi (~413 "
       "kPa),", "MUST", "thing.pneumatic-regulator", "be adjusted", item="H", measure="PRESSURE",
       number=num(None, "60", "psi"), when=["ALWAYS"], rows=["limit.r804-h"]),
    st("st.r804-b-1", "R804", "To be considered functionally equivalent the valve must be preset or adjustable to 125 psi "
       "(~862 kPA) and capable of relieving at least 1 scfm (~472 cm3/s).", "MUST", "thing.pneumatic-relief-valve",
       "relieve", item="B", measure="FLOW", number=num("1", None, "scfm"), when=["ALWAYS"],
       rows=["limit.r804-b-flow"]),
    st("st.r804-2", "R804", rule_text("R804", "Examples of acceptable valves include Parker", "MV709-2."), "IS",
       "thing.pneumatic-vent-plug", "examples", rows=["thing.pneumatic-vent-plug"]),
    st("st.r804-3", "R804", "Examples of acceptable valves include Norgren 16-004-011, 16-004-003 or McMaster-Carr "
       "48435K714.", "IS", "thing.pneumatic-relief-valve", "examples", rows=["thing.pneumatic-relief-valve"]),
    st("st.r804-4", "R804", rule_text("R804", "The following devices are not considered pneumatic devices",
                                      "contain pressurized air)"), "IS", "thing.pneumatic-part", "box",
       rows=["thing.pneumatic-part"]),
]

R805_ITEMS = ((COMPRESSOR, "A", "1 FIRST Robotics Competition legal compressor (per R806),", True),
              (RELIEF, "B", "a pressure relief valve (per R804-B) connected and calibrated (per R811),", False),
              (PRESSURE_SWITCH, "C", "a Nason pressure switch (P/N SM-2B-115R/443) or REV Robotics Analog Pressure Sensor "
                                     "(P/N REV-11-1107) connected and wired per R812,", False),
              (VENT_PLUG, "D", "at least 1 pressure vent plug plumbed (per R813),", False),
              (STORED_GAUGE, "E", "stored pressure gauge and working pressure gauge (per R810), and", False),
              (WORKING_GAUGE, "E", "", False),
              (REGULATOR, "F", "1 primary working pressure regulator (per R808).", True))
R805_ROWS = [limit(f"limit.r805-{x.id.split('.')[1]}", f"if pneumatics are used: {x.label[:60]}", (R805,) + P98, x,
                   Measure.COUNT, least=Count(1), per=(Per.EACH_ROBOT,), conditions=(in_state(A, USES_PNEUMATICS),),
                   when=ALW, judged=IJ) for x, *_ in R805_ITEMS]
LIMIT_R805_R808_REGULATOR = limit("limit.r805-r808-one-regulator", "a single primary working pressure regulator",
                                  (R805, R808) + P98, REGULATOR, Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,),
                                  when=ALW, judged=IJ)
# READING: R805 "If pneumatic COMPONENTS are used, the following items are required": each a COUNT least 1 that binds
# only a robot using pneumatics (a robot state: a COUNT of pneumatic parts at least 1). "1 compressor" is bounded by
# R501/R806's COUNT Limit; "1 primary working pressure regulator" and R808's "a single primary ... regulator": one
# COUNT most 1 citing both.
ST += [
    st("st.r805-1", "R805", "If pneumatic COMPONENTS are used, the following items are required as part of the pneumatic "
       "circuit and must be used in accordance with this section, as illustrated in Figure 9-17.", "IS",
       "ach.robot-uses-pneumatics", "are used", rows=["ach.robot-uses-pneumatics"]),
] + [
    st(f"st.r805-{item.lower()}-{n}", "R805", q, "MUST", x.id, "be required", item=item, measure="COUNT",
       number=num("1", None, "items"), conditions=[("STATE", "If pneumatic COMPONENTS are used")], when=["ALWAYS"],
       rows=[f"limit.r805-{x.id.split('.')[1]}"] + (["limit.r805-r808-one-regulator"] if item == "F" else []))
    for n, (x, item, q, _) in enumerate(R805_ITEMS, 1) if q
] + [
    st("st.r805-2", "R805", "stored pressure gauge and working pressure gauge (per R810), and", "MUST",
       "thing.pneumatic-working-pressure-gauge", "be required", item="E", measure="COUNT", number=num("1", None, "items"),
       conditions=[("STATE", "If pneumatic COMPONENTS are used")], when=["ALWAYS"],
       rows=["limit.r805-pneumatic-working-pressure-gauge"]),
]

LIMIT_R806_FLOW = limit("limit.r806-flow", "nominal 1.1 cfm flow rate @ 12VDC", (R806,) + P98, COMPRESSOR, Measure.FLOW,
                        basis=Basis.STATED_BY_MAKER, most=Flow(Fraction(11, 10), "cfm"),
                        conditions=(Measured(subject=COMPRESSOR, measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER,
                                             per=(Per.EACH_ITEM,), least=Voltage(12), most=Voltage(12),
                                             edges=Edges.ALLOWED),), when=ALW, judged=IJ)
REQ_R806 = req("req.r806", "Compressed air from ROBOT compressor only", (R806,) + P98, ROBOT, Must.MUST,
               involves=(own(COMPRESSOR),), when=ALW, judged=IJ)
STORED_AIR = part("thing.stored-air", "stored air pressure", (R807,) + P98, part_of=(HIGH_SIDE,))
R807_R808 = [
    limit("limit.r807", "Stored air pressure no greater than 120 psi", (R807,) + P98, HIGH_SIDE, Measure.PRESSURE,
          most=Pressure(120, "psi"), when=ALW, judged=IJ),
    req("req.r807-off-board", "No stored air pressure intended for the ROBOT located off-board", (R807,) + P98, ROBOT,
        Must.MUST_NOT, when=ALW, judged=IJ),
    limit("limit.r808", "Working air pressure no greater than 60 psi", (R808,) + P98, WORKING_SIDE, Measure.PRESSURE,
          most=Pressure(60, "psi"), when=ALW, judged=IJ),
    req("req.r808-regulator", "provided through a single primary adjustable, relieving, pressure regulator", (R808,) + P98,
        WORKING_SIDE, Must.MUST, involves=(own(REGULATOR),), when=ALW, judged=IJ),
    req("req.r809", "Limited devices at high pressure", (R809,) + P98, HIGH_SIDE, Must.ONLY_THESE, among=(PNEU,),
        involves=tuple(own(x) for x in (COMPRESSOR, RELIEF, PRESSURE_SWITCH, VENT_PLUG, STORED_GAUGE, TANK, TUBING,
                                        GAUGES, FILTER)), when=ALW, judged=IJ),
    req("req.r810", "Pressure gauges must be visible", (R810,) + P98, ROBOT, Must.MUST,
        involves=(own(STORED_GAUGE), own(WORKING_GAUGE)), when=ALW, judged=IJ),
    req("req.r811-attach", "Relief valve attached to the compressor", (R811,) + P98, RELIEF, Must.MUST,
        involves=(own(COMPRESSOR),), when=ALW, judged=IJ),
    limit("limit.r811", "release air at 125 psi", (R811,) + P98, RELIEF, Measure.PRESSURE, basis=Basis.SETTING,
          least=Pressure(125, "psi"), most=Pressure(125, "psi"), when=ALW, judged=IJ),
    req("req.r812-high-side", "pressure switch on the high-pressure side", (R812,) + P98, PRESSURE_SWITCH, Must.MUST,
        involves=(own(HIGH_SIDE),), when=ALW, judged=IJ),
    req("req.r812-models", "Nason SM-2B-115R/443 or REV-11-1107", (R812,) + P98, ROBOT, Must.ONLY_THESE,
        among=(PRESSURE_SWITCH_KIND,), involves=(own(NASON), own(REV_SENSOR)), when=ALW, judged=IJ),
    req("req.r812-a-wiring", "Nason wires to the PCM/PH pressure switch input or the roboRIO", (R812,) + P98, NASON,
        Must.MUST, when=ALW, judged=IJ),
    req("req.r812-b-wiring", "REV sensor to analog input 0 of the PH controlling the compressor", (R812,) + P98,
        REV_SENSOR, Must.ONLY_THESE, among=(PRD,), involves=(own(PH_MODEL),), when=ALW, judged=IJ),
    limit("limit.r812-b-firmware", "PH firmware version 22.0.2 or newer", (R812,) + P98, PH_MODEL, Measure.VERSION,
          least=Version(22, 0, 2), conditions=(Measured(subject=REV_SENSOR, measure=Measure.COUNT, basis=Basis.MEASURED,
                                                        per=(Per.EACH_ROBOT,), least=Count(1), most=Unbounded.UNBOUNDED,
                                                        edges=Edges.ALLOWED),), when=ALW, judged=IJ),
    req("req.r813-a", "vent plug relieves all stored pressure", (R813,) + P98, VENT_PLUG, Must.MUST, when=ALW, judged=IJ),
    req("req.r813-b", "vent plug visible and easily accessible", (R813,) + P98, VENT_PLUG, Must.MUST, when=ALW, judged=IJ),
    req("req.r814", "Don't connect solenoid outputs together", (R814,) + P98, ROBOT, Must.MUST_NOT,
        involves=(own(VALVE),), when=ALW, judged=IJ),
]
# READING: R806 "must not exceed nominal 1.1 cfm ... flow rate @ 12VDC at any pressure": the maker's rating at 12 V (a
# Measured condition), "at any pressure" the worst over pressures (the claim's). R811 "check and/or adjust the relief
# valve to release air at 125 psi": its setting. R812-B "to analog input 0 of the PH (with firmware version 22.0.2 or
# newer) controlling the compressor" and the box "may only be used with PH compressor control": the REV sensor's list of
# controllers holds only the PH; the PH's firmware bound binds when a REV sensor is used.
ST += [
    st("st.r806-1", "R806", "Throughout an event, compressed air on the ROBOT must be provided by its 1 onboard compressor "
       "only.", "MUST", "thing.compressor", "provide", measure="COUNT", number=num(None, "1", "items"), when=["ALWAYS"],
       rows=["limit.r501-compressor-count", "req.r806"]),
    st("st.r806-2", "R806", "Compressor specifications must not exceed nominal 1.1 cfm (~519 cm3/s) flow rate @ 12VDC at "
       "any pressure.", "MUST", "thing.compressor", "flow", measure="FLOW", number=num(None, "1.1", "cfm"),
       conditions=[("AMOUNT", "@ 12VDC")], when=["ALWAYS"], rows=["limit.r806-flow"]),
    st("st.r806-3", "R806", rule_text("R806", "A ROBOT’S compressor may be substituted", "meet the requirements of this "
                                      "rule."), "IS", "req.r806", "box", rows=["req.r806"]),
    st("st.r807-1", "R807", "Stored air pressure on the ROBOT must be no greater than 120 psi (~827 kPa).", "MUST",
       "thing.pneumatic-high-pressure-circuit", "be", measure="PRESSURE", number=num(None, "120", "psi"),
       when=["ALWAYS"], rows=["limit.r807", "thing.pneumatic-high-pressure-circuit", "thing.stored-air"]),
    st("st.r807-2", "R807", "No stored air pressure intended for the ROBOT may be located off-board the ROBOT.", "MUST_NOT",
       "thing.robot", "store off-board", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r807-off-board"]),
    st("st.r808-1", "R808", "Working air pressure (air pressure used to actuate devices) on the ROBOT must be no greater "
       "than 60 psi (~413 kPa)", "MUST", "thing.pneumatic-working-circuit", "be", measure="PRESSURE",
       number=num(None, "60", "psi"), when=["ALWAYS"], rows=["limit.r808", "thing.pneumatic-working-circuit"]),
    st("st.r808-2", "R808", "and must be provided through a single primary adjustable, relieving, pressure regulator.",
       "MUST", "thing.pneumatic-regulator", "provide", measure="COUNT", number=num(None, "1", "items"), when=["ALWAYS"],
       rows=["limit.r805-r808-one-regulator", "req.r808-regulator"]),
    st("st.r808-3", "R808", "Examples of acceptable valves include Norgren regulator P/N R07-100-RNEA and Monnier P/N "
       "101-3002-1.", "IS", "thing.pneumatic-regulator", "examples", rows=["req.r808-regulator"]),
    st("st.r809-1", "R809", "Only the compressor, relief valve, pressure switch, pressure vent plug, pressure gauge, storage "
       "tanks, tubing, pressure transducers, filters, and connecting fittings may be in the high-pressure pneumatic "
       "circuit upstream from the regulator.", "ONLY_THESE", "thing.pneumatic-high-pressure-circuit", "be in",
       among=["thing.pneumatic-part"], when=["ALWAYS"], rows=["req.r809"]),
    st("st.r809-2", "R809", "It is recommended that all COMPONENTS in the high-pressure pneumatic circuit upstream from the "
       "regulator be rated for at least 115 psi (~793 kPa) working pressure.", "IS", "", "advice",
       scope="OUT_NOT_A_RULE"),
    st("st.r810-1", "R810", "Pressure gauges must be placed in easily visible locations upstream and downstream of the "
       "regulator to display the stored and working pressures, respectively. Pressure gauges must show pressure in psi or "
       "kPa.", "MUST", "thing.robot", "place", demand=["JUDGED"], when=["ALWAYS"],
       rows=["req.r810", "thing.pneumatic-stored-pressure-gauge", "thing.pneumatic-working-pressure-gauge"]),
    st("st.r811-1", "R811", "The relief valve must be attached directly to the compressor or attached by legal hard fittings "
       "(e.g. brass, nylon, etc.) connected to the compressor output port.", "MUST", "thing.pneumatic-relief-valve",
       "be attached", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r811-attach"]),
    st("st.r811-2", "R811", "Teams are required to check and/or adjust the relief valve to release air at 125 psi (~861 "
       "kPa).", "MUST", "thing.pneumatic-relief-valve", "release", measure="PRESSURE", number=num("125", "125", "psi"),
       when=["ALWAYS"], rows=["limit.r811"]),
    st("st.r811-3", "R811", "The valve may or may not have been calibrated prior to being supplied to teams. ... "
       "Instructions for adjusting the pressure relief valve can be found in the Pneumatics Manual.", "IS", "", "advice",
       scope="OUT_NOT_A_RULE"),
    st("st.r812-1", "R812", "The pressure switch must be connected to the high-pressure side of the pneumatic circuit (i.e. "
       "prior to the pressure regulator) to sense the stored pressure of the circuit.", "MUST",
       "thing.pneumatic-pressure-switch", "be connected", demand=["JUDGED"], when=["ALWAYS"],
       rows=["req.r812-high-side", "thing.pneumatic-pressure-switch"]),
    st("st.r812-2", "R812", "It must be either: ... Nason P/N SM-2B-115R/443 or ... REV Robotics P/N REV-11-1107",
       "ONLY_THESE", "thing.robot", "use", among=["thing.pressure-switch-kind"],
       object=["thing.pneumatic-nason-sm-2b-115r-443:OWN", "thing.pneumatic-rev-11-1107:OWN"], when=["ALWAYS"],
       rows=["req.r812-models", "thing.pressure-switch-kind", "thing.pneumatic-nason-sm-2b-115r-443",
             "thing.pneumatic-rev-11-1107"]),
    st("st.r812-a-1", "R812", "The 2 wires from the pressure switch must be connected directly to the pressure switch input "
       "of the PCM/PH controlling the compressor or, if controlled using the roboRIO and a relay, to the roboRIO. If "
       "connected to the roboRIO, the roboRIO must be programmed to sense the state of the switch and operate the relay "
       "module that powers the compressor to prevent over-pressuring the system.", "MUST",
       "thing.pneumatic-nason-sm-2b-115r-443", "be connected", item="A", demand=["JUDGED"], when=["ALWAYS"],
       rows=["req.r812-a-wiring"]),
    st("st.r812-b-1", "R812", "The analog output of the sensor must be connected directly to analog input 0 of the PH (with "
       "firmware version 22.0.2 or newer) controlling the compressor.", "MUST", "thing.prd-ph", "firmware", item="B",
       measure="VERSION", number=num("22.0.2", None, "version"), conditions=[("AMOUNT", "the sensor")], when=["ALWAYS"],
       rows=["limit.r812-b-firmware", "req.r812-b-wiring"]),
    st("st.r812-2b", "R812", "The REV Robotics Analog Pressure Sensor may only be used with PH compressor control and may not "
       "be used with roboRIO or PCM compressor control.", "ONLY_THESE", "thing.pneumatic-rev-11-1107", "be used with",
       among=["thing.power-regulating-device"], object=["thing.prd-ph:OWN"], when=["ALWAYS"],
       rows=["req.r812-b-wiring"]),
    st("st.r813-a-1", "R813", "Any pressure vent plug must be: ... connected to the pneumatic circuit such that, when manually "
       "operated, it will vent to the atmosphere to relieve all stored pressure in a reasonable amount of time and",
       "MUST", "thing.pneumatic-vent-plug", "vent", item="A", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r813-a"]),
    st("st.r813-b-1", "R813", "placed on the ROBOT so that it is visible and easily accessible.", "MUST",
       "thing.pneumatic-vent-plug", "be placed", item="B", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r813-b"]),
    st("st.r814-1", "R814", "The outputs from multiple solenoid valves must not be plumbed together.", "MUST_NOT",
       "thing.robot", "plumb", demand=["JUDGED"], object=["thing.pneumatic-solenoid-valve:OWN"], when=["ALWAYS"],
       rows=["req.r814"]),
]

# R803 no modification
PNEU_WIRING = pneu("device-wiring", "wiring for pneumatic devices", (R803,), (PNEU,))
CYL_PIN = pneu("cylinder-mounting-pin", "mounting pin of a pneumatic cylinder", (R803,), (CYLINDER,))
REQ_R803 = req("req.r803", "Don't modify pneumatics", (R803,) + P98, ROBOT, Must.MUST_NOT, involves=(own(PNEU),),
               excludes=(own(TUBING), own(PNEU_WIRING), own(CYL_PIN)), when=ALW, judged=IJ)
# READING: R803 "must be used in their original, unaltered condition. Exceptions": tubing (may be cut), wiring for
# pneumatic devices, the cylinder's mounting pin are parts left out; C (assembling with pre-existing threads, brackets,
# fittings) and E (labeling) are kinds of work in the quote (`patterns modif`).
ST += [
    st("st.r803-1", "R803", "All pneumatic COMPONENTS must be used in their original, unaltered condition.", "MUST_NOT",
       "thing.robot", "modify", demand=["JUDGED"], object=["thing.pneumatic-part:OWN"],
       exceptions=[("LEFT_OUT", "A-E")], when=["ALWAYS"], rows=["req.r803"]),
] + [
    st(f"st.r803-{x.lower()}-1", "R803", q, "MAY", "req.r803", "modify", item=x, rows=r_)
    for x, q, r_ in (("A", "tubing may be cut,", ["req.r803"]),
                     ("B", "wiring for pneumatic devices may be modified to interface with the control system,",
                      ["thing.pneumatic-device-wiring"]),
                     ("C", "assembling and connecting pneumatic COMPONENTS using the pre-existing threads, mounting "
                           "brackets, quick-connect fittings, etc.,", ["req.r803"]),
                     ("D", "removing the mounting pin from a pneumatic cylinder, provided the cylinder itself is not "
                           "modified, and", ["thing.pneumatic-cylinder-mounting-pin"]),
                     ("E", "labeling applied to indicate device purpose, connectivity, functional performance, etc.",
                      ["req.r803"]))
] + [
    st("st.r803-2", "R803", rule_text("R803", "Do not, for example, paint", "Consider pneumatic COMPONENTS sacred."), "IS",
       "req.r803", "box", rows=["req.r803"]),
]

# ---- 9.9 OPERATOR CONSOLE
CONSOLE_DISPLAY = part("thing.console-display", "graphic display", (R902,), part_of=(CONSOLE,))
HELD_ITEMS = state("ach.console-item-held-or-worn", "item held or worn by the DRIVERS during the MATCH", (R904,),
                   Actor.PART, involves=(COMPONENT,), conditions=(touches(A, COMPONENT, (own(DRIVER),)),))
FMS_LINK_KIND = part("thing.fms-connection", "connection of the device hosting the Driver Station Software to the FMS",
                     (R903,))
FMS_LINKS = [part(f"thing.fms-link-{k}", lab, (R903,)) for k, lab in (
    ("direct", "the Ethernet cable provided at the DRIVER STATION, directly"),
    ("pigtail", "an Ethernet pigtail"),
    ("converter", "a single-port Ethernet converter (docking station, USB-Ethernet, Thunderbolt-Ethernet)"))]
CONSOLE_WIRELESS = part("thing.console-wireless", "wireless communication to, from, or within the OPERATOR CONSOLE",
                        (R905,))
# (thing.field-wireless-system, "the system provided by the FIELD", is written at the end of Pass 5a, where the ARENA
# GROUPING lists it.)
R9_ROWS = [
    req("req.r901", "Use the specified Driver Station Software", (R901,), CONSOLE, Must.MUST,
        involves=(own(DS_SOFTWARE),), when=INSP, judged=IJ),
    limit("limit.r901-version", "Driver Station Software version 22.0 or newer", (R901,), DS_SOFTWARE, Measure.VERSION,
          least=Version(22, 0), when=INSP, judged=IJ),
    limit("limit.r902-display", "must include a graphic display", (R902,), CONSOLE_DISPLAY, Measure.COUNT, least=Count(1),
          per=(Per.EACH_TEAM,), when=INSP, judged=IJ),
    req("req.r902-visible", "screen display clearly seen during inspection and in a MATCH", (R902,), CONSOLE_DISPLAY,
        Must.MUST, when=(Stage.INSPECTION, AUTO, TELEOP), judged=IJ),
    req("req.r903", "Connect FMS Ethernet directly to the OPERATOR CONSOLE", (R903,), DS_SOFTWARE, Must.ONLY_THESE,
        among=(FMS_LINK_KIND,), involves=tuple(own(x) for x in FMS_LINKS), when=INSP, judged=IJ),
    req("req.r903-accessible", "Ethernet port easily and quickly accessible", (R903,), CONSOLE, Must.MUST, when=INSP,
        judged=IJ),
    limit("limit.r904-a", "not longer than 5 ft.", (R904,), CONSOLE, Measure.LENGTH, most=ftin(5), when=INSP, judged=IJ),
    limit("limit.r904-b", "not deeper than 1 ft. 2 in.", (R904,), CONSOLE, Measure.DEPTH, most=ftin(1, 2),
          excludes=(HELD_ITEMS,), when=INSP, judged=IJ),
    limit("limit.r904-c", "not extend more than 6 ft. 6 in. above the floor", (R904,), CONSOLE, Measure.TOP_ABOVE,
          most=ftin(6, 6), reference=Datum.FLAT_FLOOR, when=INSP, judged=IJ),
    req("req.r904-d", "not attach to the FIELD (except as permitted by G301)", (R904, G301), CONSOLE, Must.MUST_NOT,
        excludes=(own(DS_LOOP_TAPE), own(DS_OUTLET), own(DS_ETHERNET)), when=INSP, judged=IJ),
    req("req.r905", "FIELD wireless only", (R905,), CONSOLE, Must.ONLY_THESE, among=(CONSOLE_WIRELESS,),
        involves=(FIELD_WIRELESS,), when=INSP, judged=IJ),
    req("req.r906", "No unsafe OPERATOR CONSOLES", (R906,), CONSOLE, Must.MUST_NOT, when=(Stage.ALWAYS,), judged=IJ),
]
# READING: R904-B "(excluding any items that are held or worn by the DRIVERS during the MATCH)": a part state (its
# contact with the DRIVERS) left out of the depth. R904-D "attach to the FIELD (except as permitted by G301)": G301-C's
# exclusions (the DRIVER STATION hook-and-loop tape, outlet, Ethernet cable), cited. The box's "more than 30 lbs. ...
# will invite extra scrutiny" bounds nothing ("no hard weight limit").
ST += [
    st("st.r901-1", "R901", "The Driver Station Software provided by National Instruments (install instructions found here) "
       "is the only application permitted to specify and communicate the operating mode (i.e. AUTO/TELEOP) and operating "
       "state (Enable/Disable) to the ROBOT.", "MUST", "thing.operator-console", "use", demand=["JUDGED"],
       object=["thing.driver-station-software:OWN"], when=["INSPECTION"], rows=["req.r901"]),
    st("st.r901-2", "R901", "The Driver Station Software must be version 22.0 or newer.", "MUST",
       "thing.driver-station-software", "version", measure="VERSION", number=num("22.0", None, "version"),
       when=["INSPECTION"], rows=["limit.r901-version"]),
    st("st.r901-3", "R901", "Teams are permitted to use a portable computing device of their choice (laptop computer, "
       "tablet, etc.) to host the Driver Station Software while participating in MATCHES.", "IS", "req.r901", "box",
       rows=["req.r901"]),
    st("st.r902-1", "R902", "The OPERATOR CONSOLE, the set of COMPONENTS and MECHANISMS used by the DRIVERS and/or HUMAN "
       "PLAYERS to relay commands to the ROBOT, must include a graphic display to present the Driver Station Software "
       "diagnostic information.", "MUST", "thing.console-display", "include", measure="COUNT",
       number=num("1", None, "items"), when=["INSPECTION"], rows=["limit.r902-display", "thing.console-display"]),
    st("st.r902-2", "R902", "It must be positioned within the OPERATOR CONSOLE so that the screen display can be clearly "
       "seen during inspection and in a MATCH.", "MUST", "thing.console-display", "be seen", demand=["JUDGED"],
       when=["INSPECTION", "period.auto", "period.teleop"], rows=["req.r902-visible"]),
    st("st.r903-1", "R903", "Devices hosting the Driver Station Software must only interface with the FMS via the Ethernet "
       "cable provided at the DRIVER STATION (e.g. not through a switch). Teams may connect the FMS Ethernet cable to the "
       "device running the Driver Station Software directly via an Ethernet pigtail, or with a single-port Ethernet "
       "converter (e.g. docking station, USB-Ethernet converter, Thunderbolt-Ethernet converter, etc.).", "ONLY_THESE",
       "thing.driver-station-software", "interface", among=["thing.fms-connection"],
       object=[f"{x.id}:OWN" for x in FMS_LINKS], when=["INSPECTION"],
       rows=["req.r903", "thing.fms-connection"] + [x.id for x in FMS_LINKS]),
    st("st.r903-2", "R903", "The Ethernet port on the OPERATOR CONSOLE must be easily and quickly accessible.", "MUST",
       "thing.operator-console", "be accessible", demand=["JUDGED"], when=["INSPECTION"], rows=["req.r903-accessible"]),
    st("st.r903-3", "R903", rule_text("R903", "Teams are strongly encouraged to use pigtails", "accidental damage."), "IS",
       "", "advice", scope="OUT_NOT_A_RULE"),
    st("st.r904-a-1", "R904", "The OPERATOR CONSOLE must not ... be longer than 5 ft. (~152 cm),", "MUST",
       "thing.operator-console", "be long", item="A", measure="LENGTH", number=num(None, "5", "ft"),
       when=["INSPECTION"], rows=["limit.r904-a"]),
    st("st.r904-b-1", "R904", "be deeper than 1 ft. 2 in. (~35 cm) (excluding any items that are held or worn by the DRIVERS "
       "during the MATCH),", "MUST", "thing.operator-console", "be deep", item="B", measure="DEPTH",
       number=num(None, "14", "in"), exceptions=[("LEFT_OUT", "items that are held or worn by the DRIVERS")],
       when=["INSPECTION"], rows=["limit.r904-b", "ach.console-item-held-or-worn"]),
    st("st.r904-c-1", "R904", "extend more than 6 ft. 6 in. (~198 cm) above the floor, or", "MUST",
       "thing.operator-console", "extend", item="C", measure="TOP_ABOVE", number=num(None, "78", "in"),
       when=["INSPECTION"], rows=["limit.r904-c"]),
    st("st.r904-d-1", "R904", "attach to the FIELD (except as permitted by G301).", "MUST_NOT", "thing.operator-console",
       "attach", item="D", demand=["JUDGED"], object=["req.g301-c-console"], when=["INSPECTION"],
       rows=["req.r904-d"]),
    st("st.r904-2", "R904", rule_text("R904", "There is a 4 ft. 6 in. (~137 cm) long by 2 in. (nominal) wide strip",
                                      "likely to present unsafe circumstances."), "IS", "req.r904-d", "box",
       rows=["req.r904-d"]),
    st("st.r905-1", "R905", "Other than the system provided by the FIELD, no other form of wireless communications shall be "
       "used to communicate to, from, or within the OPERATOR CONSOLE.", "ONLY_THESE", "thing.operator-console",
       "communicate", among=["thing.console-wireless"], object=["thing.field-wireless-system"], when=["INSPECTION"],
       rows=["req.r905", "thing.console-wireless", "thing.field-wireless-system"]),
    st("st.r905-2", "R905", rule_text("R905", "Examples of prohibited wireless systems", "is allowed."), "IS", "req.r905",
       "box", rows=["req.r905"]),
    st("st.r906-1", "R906", "OPERATOR CONSOLES shall not be made using hazardous materials, be unsafe, cause an unsafe "
       "condition, or interfere with other DRIVE TEAMS or the operation of other ROBOTS.", "MUST_NOT",
       "thing.operator-console", "be unsafe", demand=["JUDGED"], when=["ALWAYS"], rows=["req.r906"]),
]

# ---- Section 10: I101, I103 (the other I rules are OUT_EVENT)
GL_MM = glossary("MAJOR MECHANISM")
MAJOR_MECH = part("thing.major-mechanism", "MAJOR MECHANISM", (I101, GL_MM))
NOT_TEAM_BUILT = state("ach.not-built-by-team", "built by someone other than the team", (I101,), Actor.PART,
                       involves=(thing("thing.robot-and-major-mechanisms", "ROBOT and its MAJOR MECHANISMS", (I101,),
                                       ThingKind.GROUPING, ER, NS, members=(ROBOT, MAJOR_MECH)),), judged=IJ)
LIMIT_I101 = limit("limit.i101", "It's your team's ROBOT", (I101,), NOT_TEAM_BUILT, Measure.COUNT, most=Count(0),
                   per=(Per.EACH_ROBOT,), when=INSP, judged=IJ)
PRESENTED = thing("thing.inspected-robot-and-mechanisms", "ROBOT with all MECHANISMS presented at inspection", (I103,),
                  ThingKind.GROUPING, ER, NS, members=(ROBOT, MECHANISM), term=NS)
LIMIT_I103 = limit("limit.i103", "may not exceed 150 lbs.", (I103,), PRESENTED, Measure.MASS, most=Mass(150, "lb"),
                   per=(Per.EACH_ROBOT,), excludes=(CONSOLE, BUMPERS, BATTERY, EVENT_TAG), when=INSP, judged=IJ)
# READING: I101 "The ROBOT and its MAJOR MECHANISMS must be built by the FIRST Robotics Competition team": what the robot
# is (who built it): a judged part state, COUNT 0. I103 "may not exceed 150 lbs. ... The OPERATOR CONSOLE and exceptions
# listed in R103 are not included in this weight": a total over the robot and every mechanism presented (per EACH_ROBOT,
# `patterns a total over`), R103's exceptions left out; "must be presented with all MECHANISMS ... at the time of
# inspection" is what teams do at the event (OUT_EVENT statement).
ST += [
    st("st.i101-1", "I101", "The ROBOT and its MAJOR MECHANISMS must be built by the FIRST Robotics Competition team.",
       "MUST", "ach.not-built-by-team", "be built", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
       rows=["limit.i101", "ach.not-built-by-team", "thing.robot-and-major-mechanisms", "thing.major-mechanism"]),
    st("st.i101-2", "I101", "A MAJOR MECHANISM is a group of COMPONENTS and/or MECHANISMS assembled together to address at "
       "least 1 game challenge: ROBOT movement, CARGO manipulation, FIELD element manipulation, or performance of a "
       "scorable task without the assistance of another ROBOT.", "IS", "thing.major-mechanism", "is",
       rows=["thing.major-mechanism"]),
    st("st.glossary-major-mechanism-1", "Glossary: MAJOR MECHANISM", GLOSSARY["MAJOR MECHANISM"]["quote"], "IS",
       "thing.major-mechanism", "is", rows=["thing.major-mechanism"]),
    st("st.i101-3", "I101", rule_text("I101", "This rule requires that the ROBOT", "and providing a small piece."), "IS",
       "limit.i101", "box", rows=["limit.i101"]),
    st("st.i103-1", "I103", "At the time of inspection, the OPERATOR CONSOLE and the ROBOT must be presented with all "
       "MECHANISMS (including all COMPONENTS of each MECHANISM), configurations, and decorations that will be used on the "
       "ROBOT in MATCHES without re-inspection (per I104)", "IS", "", "presenting", scope="OUT_EVENT"),
    st("st.i103-2", "I103", "and may not exceed 150 lbs. (~68 kg) (note that while up to 150 lbs. (~68 kg) of ROBOT "
       "MECHANISMS may be inspected together, the ROBOT configuration used in a MATCH may not violate R103). The OPERATOR "
       "CONSOLE and exceptions listed in R103 are not included in this weight.", "MUST",
       "thing.inspected-robot-and-mechanisms", "weigh", measure="MASS", number=num(None, "150", "lb"),
       exceptions=[("LEFT_OUT", "The OPERATOR CONSOLE and exceptions listed in R103")], when=["INSPECTION"],
       rows=["limit.i103", "thing.inspected-robot-and-mechanisms"]),
]
add_object("st.g301-c-2", "req.r904-d")
add_object("st.r804-1", "limit.r501-compressor-count", "thing.pneumatic-solenoid-valve")
add_object("st.r805-1", "thing.pneumatic-high-pressure-circuit", "thing.pneumatic-nason-sm-2b-115r-443",
           "thing.pneumatic-rev-11-1107")
add_object("st.r809-1", "thing.pneumatic-filter", "thing.pneumatic-gauges-and-fittings", "thing.pneumatic-pressure-switch",
           "thing.pneumatic-relief-valve", "thing.pneumatic-storage-tank", "thing.pneumatic-tubing",
           "thing.pneumatic-vent-plug")
add_object("st.r812-1", "thing.pneumatic-high-pressure-circuit")
add_object("st.r902-1", "thing.operator-console")

# =====================================================================================================================
# Pass 8. Costs on many rules; cross-references
# =====================================================================================================================
ROBOT_RULES = tuple(sorted({x.id: x for x in rule_rows(globals(), "R") + rule_rows(globals(), "H309")}.values(),
                           key=lambda r: r.id))
# READING (amended, B3): the owner's ruling of 2026-12-02, by rule number. H309 "When placed on the FIELD for a MATCH,
# each ROBOT must be: A. in compliance with all ROBOT rules, i.e. has passed inspection" (l.1917-1919, p. 64), with
# "Violation: If fix is a quick remedy, the MATCH won’t start until all requirements are met. If it is not a quick
# remedy, the offending ROBOT will be DISABLED" (l.1929, p. 64). "ROBOT rules" are section 9's, "9 ROBOT CONSTRUCTION
# RULES" (l.2039, p. 67): each row whose own rule (its first numbered rule, `rule_rows`) is an R rule takes this cost,
# and so do H309's own rows (B, D, E), the rule that states it. Section 10's "INSPECTION & ELIGIBILITY RULES" (l.3369,
# p. 105: I101, I103) are not ROBOT rules and carry only H201's cards; a row of another game rule citing an R rule for
# its bound (G103) carries its own tiers and H201's cards.
COST_H309 = CostOnRules(id="cost.h309-robot-rules", label="When placed on the FIELD, in compliance with all ROBOT rules",
                        sources=(H309,), rules=ROBOT_RULES,
                        consequences=(tier(give(HELD), at=(Stage.MATCH_START,)),
                                      tier(give(DISABLED), if_any=(Trigger.NOT_QUICK_FIX,), at=(Stage.MATCH_START,))))
# READING: H309 A ("in compliance with all ROBOT rules, i.e. has passed inspection") and C ("confined to its STARTING
# CONFIGURATION (reference R102 and R104)", which are robot rules too): one CostOnRules on every robot rule (R),
# built from the ledger's list (`patterns any rule`); a quick fix holds the MATCH, else DISABLED.
# READING (amended, B2): a row whose own rule is a game rule (its first source is a G rule, which points to the ROBOT
# rule for its band, e.g. G103 "BUMPERS must be in the BUMPER ZONE (see R402) during the MATCH", 7, l.1314, p. 49) is
# not a ROBOT rule: H309 A's "all ROBOT rules" (l.1919, p. 64) are section 9's, so the G103 in-MATCH Limits carry
# their own FOUL/DISABLED and H201's cards, not H309's MATCH hold.
# READING (Pass 8 sweep): "see"/"per" pointers with a place: G103 -> R402 (the same band, both cited), G106/G107 ->
# hangar levels, G208 -> 6.4.1's list, G404 box -> G202 (condition), 6.7 box -> G401, R302-C -> R103-B (the battery
# assembly), R302-D-d -> R625's box (the filter capacitor; a judged state), R609 -> R625 (monitoring circuitry), R610 ->
# R615/R617 (excluded holders), R621 Table 9-3 -> R501 (the fan), R623 box -> R203, R710 -> R503-B and R713-C (the MXP
# devices are R713's own list; R710's group names the relay modules), R802 -> R809, R804-F -> R813, R805 -> R806, R808,
# R810-R813, R904-D -> G301, H309-C -> R102/R104, H310 -> 6.1.3, H201 box -> H101/H103/H104 (OUT_EVENT). Pointers that
# only refer the reader elsewhere (5.9 -> Table 9-5, 6.5 -> 11.2.1, H201 -> 11.2.1) stay in their quotes.

# ==== END ====
