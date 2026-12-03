"""2025 FIRST Robotics Competition, REEFSCAPE: the season described in game_model rows.

Read only from manual/manual.md (the converted manual). Statements are collected in ST beside the rows they become;
season/write_statements.py writes them to season/statements.jsonl.
"""
import json
import sys
from datetime import date
from fractions import Fraction
from pathlib import Path

from game_model import *
from game_model.manualtext import find_table, read_manual

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
Q = json.loads((HERE / "quotes.json").read_text(encoding="utf-8"))
MD = read_manual(ROOT / "manual" / "manual.md")

# READING (amended): issued Blank.NOT_STATED. The PDF at `location` was downloaded on 2026-12-01 and its SHA-256
# matches `sha256` below. It prints no issue date: not on its cover, in its running headers or footers, nor in
# a revision table (it has none). The only dates it prints are the Kickoff (p. 6) and the Q&A opening (p. 12),
# which are not issue dates; the PDF's own metadata is not printed on it (`explain Document.issued`: never guess
# it from another date). The sha256 identifies the edition. version: as printed in its running headers
# (the converted manual drops running headers). location: the official address FIRST publishes the manual at;
# FIRST replaces the file there with later editions, so it may later serve another edition than the hashed copy.
BOOK = Document(id="doc.manual", label="2025 FRC Game Manual (REEFSCAPE)", kind=DocKind.MANUAL,
                version="V0 to V13, per section in the running headers: section 1 V1, 2-4 V0, 5 V4, 6 V13, 7 V11, 8 V11, 9 V2, 10 V6, 11 V3, 12 V3, 13 V0, 14 V5, 15 V2",
                issued=Blank.NOT_STATED,
                location="https://firstfrc.blob.core.windows.net/frc2025/Manual/2025GameManual.pdf",
                sha256="dc6aa9ddbeba25c679c58bae746bde14dba2af79a61a65d8c5f575ca6cdfd523")
# READING (amended, field geometry): FIRST's 2025 Field Drawings, the official drawings section 5 refers to for
# dimensions; its first five pages are the Field Layout and Marking drawing (FE-2025). The PDF at `location` was
# downloaded on 2026-12-02 and hashed (`sha256`). version: the layout drawing's number and latest revision in its
# title block and revision table (FE-2025, REV. C on sheet 4); issued: revision C's date in that table ("AndyMark
# Field Differences added", 2025-02-13). Its sheets are Sources (FIGURE) cited by the rows whose numbers they state;
# the field geometry (seasons/2025/field) cites them for the zones and AprilTags it places.
DRAWINGS = Document(id="doc.field-drawings", label="2025 Field Drawings (FE-2025 Field Layout and Marking)",
                    kind=DocKind.DRAWING, version="FE-2025 rev C", issued=date(2025, 2, 13),
                    location="https://firstfrc.blob.core.windows.net/frc2025/FieldAssets/2025FieldDrawings.pdf",
                    sha256="85659c846ec94909d399ed0b29c9ea0a2fbb57dd8e21f77eaf613fcdd5401015")
# READING (amended, B3): terms. A Thing, Zone or Piece carries a defined term only, when the row is what it names: the
# glossary's as printed (BUMPER), or a capitalised name a section introduces or defines (the owner's ruling of
# 2026-12-02): 5.3's levels "Level 1 (L1), Level 2 (L2), Level 3 (L3), and Level 4 (L4)" (l.709, p. 23), "a trough
# (L1)" (l.717), "L2 is the 12 lowest level BRANCHES" (l.729, p. 24). A capitalised run of defined words no line
# introduces ("L2 BRANCH": L2 plus BRANCH), a name used only inside a rule, a mixed-case name (AprilTags), and a part or
# a space the manual names in ordinary words ("REEF base", "space of an L2 BRANCH") are NOT_STATED. An award carries
# its row's own cell of Table 6-2.
# READING (amended, C1): an achievement an award pays carries the term the manual defines for it; failing that, when
# it is the only one its row's awards pay, that row's cell; otherwise none (the owner's ruling of 2026-12-02).

# ---------------------------------------------------------------- statements (written beside their rows)
ST: list[dict] = []


def num(least=None, most=None, unit="", edges="ALLOWED"):
    return {"least": least, "most": most, "unit": unit, "edges": edges}


def S(id, rule, quote, modality, subject, act, *, item="", read_from="TEXT", measure="", number=None, object=(),
      among=(), conditions=(), exceptions=(), consequence=("NONE", ""), when=(), scope="COVERED", rows=(),
      finding=None, holds=None, groups=None, demand=()):
    if rule in Q and read_from == "TEXT":
        text = " ".join(Q[rule]["text"].split())
        for piece in quote.split("..."):
            assert " ".join(piece.split()) in text, (id, piece)
    d = {"id": id, "rule": rule, "item": item, "quote": quote, "read_from": read_from, "modality": modality,
         "subject": subject, "act": act, "measure": measure, "number": number, "object": list(object),
         "conditions": [{"kind": c[0], "words": c[1], **({"case": c[2]} if len(c) > 2 else {})} for c in conditions],
         "exceptions": [{"kind": e[0], "words": e[1]} for e in exceptions],
         "consequence": {"kind": consequence[0], "words": consequence[1]}, "when": list(when), "scope": scope,
         "rows": [r if isinstance(r, str) else r.id for r in rows],
         "finding": None if finding is None else {"layer": finding[0], "note": finding[1]}}
    if among:
        d["among"] = list(among)
    if holds:
        d["holds"] = holds
    if groups:
        d["groups"] = groups
    if demand:
        d["demand"] = list(demand)
    ST.append(d)


def ids(*rows):
    return [r if isinstance(r, str) else r.id for r in rows]


# ---------------------------------------------------------------- whose copy, small helpers
def own(r): return Copy(of=r, side=Side.OWN)
def opp(r): return Copy(of=r, side=Side.OPPONENT)
def anyc(r): return Copy(of=r, side=Side.ANY)


A, OTHER, RECV = Tested.ACTOR, Tested.OTHER_ROBOT, Tested.RECEIVER
NA, NS = Blank.NOT_APPLICABLE, Blank.NOT_STATED
UNB = Unbounded.UNBOUNDED


def touch(who, part, things, excludes=(), via=(), within=(), touching=True, support=Support.CONTACT):
    return Touches(robot=who, part=part, things=tuple(things), excludes=tuple(excludes), via=tuple(via),
                   within=tuple(within), touching=touching, support=support)


def inzone(who, part, test, *zones):
    return InZone(robot=who, part=part, test=test, zones=tuple(zones))


def ins(state, holds=True, who=A):
    return InState(robot=who, state=state, holds=holds)


def state(id, label, sources, actor, *, involves=(), conditions=(), judged=Judge.OFFICIALS, nature=Nature.STATE,
          term=Blank.NOT_ENTERED, **kw):
    return Achievement(id=id, label=label, sources=tuple(sources), actor=actor, term=term,
                       test=Observed(nature=nature, judged_by=judged, involves=tuple(involves),
                                     conditions=tuple(conditions), **kw))


def thing(id, label, sources, kind, belongs, copies=NA, part_of=(), **kw):
    return Thing(id=id, label=label, sources=tuple(sources), kind=kind, belongs=belongs, copies=copies,
                 part_of=tuple(part_of), **kw)


def part(id, label, sources, part_of, copies=NA, **kw):
    return thing(id, label, sources, ThingKind.ROBOT_PART, Belonging.EACH_ROBOT, copies, part_of, **kw)


def dim(id, label, sources, of, measure, nominal=NS, least=NS, most=NS, exact=Exactness.NOMINAL, reference=NA):
    return Dimension(id=id, label=label, sources=tuple(sources), of=of, measure=measure, reference=reference,
                     value=Band(nominal=nominal, least=least, most=most, exactness=exact))


def give(pen, times=Times.ONCE, whom=Whom.VIOLATING_ROBOT):
    return Sanction(penalty=pen, times=times, whom=whom)


def tier(*effects, if_any=(), at=(), stated="", combine=Combine.REPLACE, choice=False):
    return Tier(when=tuple(at), applies_if=tuple(if_any), stated=stated, combine=combine, effects=tuple(effects),
                officials_choose=choice)


def limit(id, label, sources, subject, measure, *, least=UNB, most=UNB, basis=Basis.MEASURED, per=(Per.EACH_ITEM,),
          edges=Edges.ALLOWED, or_meets=(), reference=NA, excludes=(), when=(Stage.INSPECTION,), conditions=(),
          judged=Judge.INSPECTORS, allowance=(), cost=(), **kw):
    return Limit(id=id, label=label, sources=tuple(sources), subject=subject, measure=measure, basis=basis,
                 per=tuple(per), least=least, most=most, edges=edges, or_meets=tuple(or_meets), reference=reference,
                 excludes=tuple(excludes), when=tuple(when), conditions=tuple(conditions), judged_by=judged,
                 allowance=tuple(allowance), consequences=tuple(cost), **kw)


def req(id, label, sources, actor, must, *, involves=(), excludes=(), demands=(), when=(Stage.WHOLE_MATCH,),
        conditions=(), judged=Judge.OFFICIALS, allowance=(), cost=(), **kw):
    return Requirement(id=id, label=label, sources=tuple(sources), actor=actor, must=must, involves=tuple(involves),
                       excludes=tuple(excludes), demands=tuple(demands), when=tuple(when),
                       conditions=tuple(conditions), judged_by=judged, allowance=tuple(allowance),
                       consequences=tuple(cost), **kw)


def ft(f, i=0):
    return Length(Fraction(f) * 12 + Fraction(i), "in")


def inch(x):
    return Length(Fraction(x), "in")


# ================================================================ Pass 3: Sources and scope
# READING: scope calls are by what each rule governs (scratch/ledger.md). One line per out-of-scope rule:
OUT = {
    "Q101": "who may address the Head REFEREE: event procedure",
    "G101": "when people may enter the FIELD (lights green): event (guide names it)",
    "G102": "entering and leaving the FIELD through gates: event (guide names it)",
    "G201": "civility at the event: conduct",
    "G203": "asking another ALLIANCE to play beneath its ability: conduct",
    "G204": "playing beneath ability at another team's request: conduct",
    "G205": "throwing one's own MATCH: conduct",
    "G206": "colluding with another team to violate rules for RPs: conduct between teams",
    "G207": "team members with access badges assisting or signaling: who may fill a role, access",
    "G208": "showing up to assigned MATCHES: eligibility",
    "G212": "encouraging a team to be BYPASSED: conduct",
    "G301": "delays to the MATCH start; cost applied to an upcoming MATCH: event flow, a cost on another match",
    "G501": "delays after the MATCH: event flow",
    "R304": "working on the ROBOT only in pit hours: what teams do with the robot at an event",
    "R603": "battery chargers used in the pits: charging, not the robot",
    "R604": "charge rate of chargers: charging, not the robot",
    "I102": "inspection before playing: eligibility and inspection procedure",
    "I104": "re-inspection after changes: inspection procedure",
    "I105": "use of re-inspection: inspection procedure",
    "I106": "presenting the ROBOT powered off: what teams do with the robot at an event",
    "I107": "a STUDENT at inspection: event procedure",
}
for _k in Q:
    if _k[0] in "TCE":
        OUT[_k] = "tournament or event rule (sections 10, 13, 14)"

SRC: dict[str, Source] = {}
for _k, _v in Q.items():
    SRC[_k] = Source(id=f"src.{_k.lower()}", label=f"rule {_k}", key=_k, kind=SourceKind.NUMBERED_RULE, document=BOOK,
                     page=_v["page"], quote=_v["text"],
                     coverage=Coverage.OUT_EVENT if _k in OUT else Coverage.COVERED)
    if _k in OUT:
        S(f"st.{_k.lower()}-1", _k, " ".join(_v["text"].split())[:160].rsplit(" ", 1)[0], "IS", f"src.{_k.lower()}",
          "out of scope", scope="OUT_EVENT")


def R(key):
    return SRC[key]


def section(key, page, quote, kind=SourceKind.SECTION):
    sid = "src." + key.lower().replace(" ", "-").replace(":", "").replace("(", "").replace(")", "")
    SRC[key] = Source(id=sid, label=f"{kind.name.lower()} {key}"[:100], key=key, kind=kind, document=BOOK, page=page,
                      quote=quote, coverage=Coverage.COVERED)
    return SRC[key]


def table_source(caption):
    t = find_table(MD, caption)
    return section(caption, t["page"], " ".join(r["quote"] for r in t["rows"]), SourceKind.TABLE), t


GLOSSARY = find_table(MD, "15 Glossary")
GLOSS = {r["values"][0]: r for r in GLOSSARY["rows"][1:]}


def gloss(term):
    r = GLOSS[term]
    return section(f"Glossary {term}", r["page"], r["quote"], SourceKind.GLOSSARY)


def drawing_sheet(key, page, label, quote):
    """A sheet of the 2025 Field Drawings. Its quote holds only the numbers and labels the rows use (the sheets are
    marked not to be reproduced); the FIELD class title block's tolerance is +/-.50 on two-place decimals."""
    SRC[key] = Source(id=f"src.{key.lower().replace(' ', '-')}", label=label, key=key, kind=SourceKind.FIGURE,
                      document=DRAWINGS, page=page, quote=quote, coverage=Coverage.COVERED)
    return SRC[key]


DWG = {
    "3": drawing_sheet("FE-2025 sheet 3", 3, "FE-2025 sheet 3: layout and tape (plan)",
                       "144.00 88.00 93.50 14.00 46.00 146.50 90.00 43.37 12.47 24.00 217.25 109.13 48.00 72.00 "
                       "4.00; 2\" White; 2\" Red; 2\" Blue; 2\" Black"),
    "4": drawing_sheet("FE-2025 sheet 4", 4, "FE-2025 sheet 4: April Tag Coordinates (welded)",
                       "April Tag Coordinates: ID, X, Y, Z, Z-Rotation, Y-Rotation (origin: the blue Alliance "
                       "Station diamond plate and the scoring-table side border polycarbonate, on the carpet; +X "
                       "toward the opposing (red) stations, +Y toward the REEFS; 0 deg faces the red stations, 90 deg "
                       "the non-scoring-table side; Y-Rotation 0 deg vertical, 90 deg facing the carpet); the 22 rows "
                       "as in TAG_TABLE"),
}


# ================================================================ Pass 4: clock, kinds of event, penalties
S61 = section("6.1", 41, "MATCHES run on 7–10-minute cycles, which consist of pre-MATCH setup, the 2-minute and 30-second MATCH, and the post-MATCH reset.")
S64 = section("6.4", 46, "The first phase of each MATCH is 15 seconds long and called the Autonomous Period (AUTO). During AUTO, ROBOTS operate without any DRIVE TEAM control or input. ... There is a 3-second delay between AUTO and TELEOP for scoring purposes as described in section 6.5 Scoring. ... The second phase of each MATCH is the remaining 2 minutes and 15 seconds (2:15) and called the Teleoperated Period (TELEOP). During TELEOP, DRIVERS remotely operate ROBOTS to retrieve and score SCORING ELEMENTS and climb their CAGES.")
S68 = section("6.8", 55, "MOMENTARY describes durations that are fewer than approximately 3 seconds. ... CONTINUOUS describes durations that are more than approximately 10 seconds. ... REPEATED describes actions that happen more than once within a MATCH.")
S6 = section("6", 41, "In REEFSCAPE, 2 ALLIANCES (an ALLIANCE is a cooperative of up to 4 FIRST Robotics Competition teams) play MATCHES, set up and implemented per the details described below.")
S62 = section("6.2", 41, "A DRIVE TEAM is a set of up to 5 people from the same FIRST Robotics Competition team responsible for team performance for a specific MATCH.")

# READING (amended): evidence_cutoff Blank.NOT_STATED: the one document these rows were read from prints no
# issue date (the Document row says where it was looked for); its sha256 identifies the edition read.
# READING (amended): 6 "an ALLIANCE is a cooperative of up to 4 ... teams": teams_per_alliance 4 (the most teams one
# alliance can have, counting any that sit out a match; 10.6 "8 ALLIANCES of 4 teams each" agrees); 3 ROBOTS play.
# READING (amended): Game.year 2025: the year the manual's title names ("2025 FIRST® Robotics Competition" /
# "Game Manual", l.3) and l.323: "This year’s game, and this manual, were presented at the 2025
# FIRST Robotics Competition Kickoff". Like the Document's version it is the document's own title, not a rule.
GAME = Game(id="game", label="MATCH", sources=(S6, S61, S64, S68), alliances=Count(2), robots_per_alliance=Count(3),
            teams_per_alliance=Count(4), match_end=Instant(153), momentary_under=Duration(3),
            continuous_over=Duration(10), evidence_cutoff=Blank.NOT_STATED,
            year=2025, name="REEFSCAPE")
# READING (amended, E1): Game.name REEFSCAPE: section 6 (p. 41, l.1098) names the game as "In REEFSCAPE, 2 ALLIANCES ..."; the
# same name, with a trademark or service mark and its presenting sponsor, is in section 4. Cited by section 6.
# READING: 6.4 a 3-second delay between AUTO and TELEOP: a PHASE with no control; the match clock counts it, so
# TELEOP runs 18-153 s and the MATCH ends at 153 s (2:30 of play plus the delay).
AUTO = Period(id="period.auto", label="AUTO", sources=(S64,), kind=PeriodKind.PHASE, start=Instant(0), end=Instant(15),
              control=Control.AUTONOMOUS)
DELAY = Period(id="period.auto-teleop-delay", label="3-second delay between AUTO and TELEOP", sources=(S64,),
               kind=PeriodKind.PHASE, start=Instant(15), end=Instant(18), control=Control.NO_CONTROL)
TELEOP = Period(id="period.teleop", label="TELEOP", sources=(S64,), kind=PeriodKind.PHASE, start=Instant(18),
                end=Instant(153), control=Control.DRIVER_OPERATED)
PLAY = (AUTO, TELEOP)
S("st.6-1", "6", "In REEFSCAPE, 2 ALLIANCES (an ALLIANCE is a cooperative of up to 4 FIRST Robotics Competition teams) play MATCHES", "IS", "game", "play", rows=["game"])
S("st.6.1-1", "6.1", "the 2-minute and 30-second MATCH", "IS", "game", "lasts", measure="DURATION",
  number=num("150", "150", "s"), rows=["game"])
S("st.6.4-1", "6.4", "The first phase of each MATCH is 15 seconds long and called the Autonomous Period (AUTO).", "IS",
  "period.auto", "lasts", measure="DURATION", number=num("15", "15", "s"), rows=[AUTO])
S("st.6.4-2", "6.4", "During AUTO, ROBOTS operate without any DRIVE TEAM control or input.", "IS", "period.auto",
  "is autonomous", rows=[AUTO])
S("st.6.4-3", "6.4", "There is a 3-second delay between AUTO and TELEOP for scoring purposes", "IS",
  "period.auto-teleop-delay", "lasts", measure="DURATION", number=num("3", "3", "s"), rows=[DELAY])
S("st.6.4-4", "6.4", "The second phase of each MATCH is the remaining 2 minutes and 15 seconds (2:15) and called the Teleoperated Period (TELEOP).",
  "IS", "period.teleop", "lasts", measure="DURATION", number=num("135", "135", "s"), rows=[TELEOP])
S("st.6.4-5", "6.4", "During TELEOP, DRIVERS remotely operate ROBOTS", "IS", "period.teleop", "is driver operated",
  rows=[TELEOP])
S("st.6.8-1", "6.8", "MOMENTARY describes durations that are fewer than approximately 3 seconds.", "IS", "game",
  "momentary", measure="DURATION", number=num(None, "3", "s", "BREAKS"), rows=["game"])
S("st.6.8-2", "6.8", "CONTINUOUS describes durations that are more than approximately 10 seconds.", "IS", "game",
  "continuous", measure="DURATION", number=num("10", None, "s", "BREAKS"), rows=["game"])
S("st.6.8-3", "6.8", "REPEATED describes actions that happen more than once within a MATCH.", "IS", "game", "repeated",
  rows=["Trigger.REPEATED"])
S("st.6.2-1", "6.2", "A DRIVE TEAM is a set of up to 5 people from the same FIRST Robotics Competition team responsible for team performance for a specific MATCH.",
  "IS", "thing.drive-team", "is", measure="COUNT", number=num(None, "5", "items"), rows=["thing.drive-team"])

T62, T62T = table_source("Table 6-2")
S66 = section("6.6", 50, "Unless otherwise noted, all violations are assigned for each instance of a rule violation. A description of the penalties are listed in Table 6-3. All rules throughout the Game Rules section are called as perceived by a REFEREE.")
T63, T63T = table_source("Table 6-3")
# READING (amended, B1): each kind of event by its level (EventKind.level). Table 6-2: "*For District Championship
# and/or FIRST Championship events, the CORAL or BARGE RP requirement may increase." (l.1381, p. 50):
# DISTRICT_CHAMPIONSHIP, FIRST_CHAMPIONSHIP. The rest of the events are the season's other level: "teams will
# participate in 69 Regional Competitions, 103 District Competitions, and 12 District Championships. In addition,
# approximately 600 teams will qualify to attend the FIRST Championship" (l.321, p. 6): REGIONAL_OR_DISTRICT_EVENT.
# The kinds by where they are held (R702) have no level: NOT_APPLICABLE. (No kind has a term: the names are mixed
# case, l.4453, l.4742.)
DCMP = EventKind(id="event.dcmp", label="District Championship events", sources=(T62,),
                 level=EventLevel.DISTRICT_CHAMPIONSHIP)
CMP = EventKind(id="event.cmp", label="FIRST Championship events", sources=(T62,), level=EventLevel.FIRST_CHAMPIONSHIP)
OTHER_LEVEL = EventKind(id="event.other", label="events other than District Championships and FIRST Championship",
                        sources=(T62,), level=EventLevel.REGIONAL_OR_DISTRICT_EVENT)
CHINA = EventKind(id="event.china", label="events held in China and Chinese Taipei", sources=(R("R702"),),
                  level=Blank.NOT_APPLICABLE)
NOT_CHINA = EventKind(id="event.outside-china", label="events held outside China and Chinese Taipei",
                      sources=(R("R702"),), level=Blank.NOT_APPLICABLE)
CHAMPS = (DCMP, CMP)

# READING (amended): term: each penalty's name as its penalty table and glossary print it (FOUL, YELLOW CARD,
# ...); a cost the manual gives only in ordinary words (a MATCH held, not allowed to participate, a verbal
# warning where no capitalised term is printed) is NOT_STATED. The answers name a rule's penalties by it.
PEN = {}
for _r in T63T["rows"][1:]:
    name, desc = _r["values"]
    if name in ("MINOR FOUL", "MAJOR FOUL"):
        pts = 2 if name == "MINOR FOUL" else 6
        PEN[name] = Penalty(id="pen." + name.lower().replace(" ", "-"), label=name, term=name, sources=(T63, S66),
                            points_to_opponent=Points(pts), effect=PenaltyEffect.POINTS_TO_OPPONENT)
        S(f"st.table-6-3-{name.split()[0].lower()}", "Table 6-3", _r["quote"], "IS", PEN[name].id,
          "credit to the opponent", number=num(str(pts), str(pts), "match points"), rows=[PEN[name]])
    elif name in ("YELLOW CARD", "RED CARD", "DISABLED", "VERBAL WARNING"):
        eff = {"YELLOW CARD": PenaltyEffect.WARNING, "RED CARD": PenaltyEffect.DISQUALIFIED,
               "DISABLED": PenaltyEffect.DISABLED, "VERBAL WARNING": PenaltyEffect.WARNING}[name]
        PEN[name] = Penalty(id="pen." + name.lower().replace(" ", "-"), label=name, term=name, sources=(T63,),
                            points_to_opponent=Points(0), effect=eff)
        q = _r["quote"]
        if name == "YELLOW CARD":
            q = q.split(" A subsequent")[0]
            S("st.table-6-3-yellow-2", "Table 6-3", "A subsequent YELLOW CARD within the same tournament phase results in a RED CARD.",
              "IS", "pen.yellow-card", "carried into later MATCHES", scope="OUT_EVENT")
        S(f"st.table-6-3-{name.split()[0].lower()}", "Table 6-3", q, "IS", PEN[name].id, "is", rows=[PEN[name]])
    elif name == "DISQUALIFIED":
        S("st.table-6-3-disqualified", "Table 6-3", _r["quote"], "IS", "pen.red-card", "disqualifies",
          rows=["PenaltyEffect.DISQUALIFIED"])
    else:
        S("st.table-6-3-ineligible", "Table 6-3", _r["quote"], "IS", "Cancel", "ineligible for RP",
          rows=["CancelScope.WHOLE_MATCH"])
MINOR, MAJOR, YELLOW, RED, DISABLED, VERBAL = (PEN[k] for k in ("MINOR FOUL", "MAJOR FOUL", "YELLOW CARD", "RED CARD",
                                                              "DISABLED", "VERBAL WARNING"))
HELD = Penalty(id="pen.match-held", label="MATCH will not start until remedied", term=Blank.NOT_STATED, sources=(R("G302"), R("G303")),
               points_to_opponent=Points(0), effect=PenaltyEffect.MATCH_HELD)
S("st.g302-held", "G302", "MATCH will not start until the situation is remedied.", "IS", "pen.match-held", "is",
  rows=[HELD])

S661 = section("6.6.1", 51, "YELLOW CARDS are additive, meaning that a second YELLOW CARD is automatically converted to a RED CARD. A team is issued a RED CARD for any subsequent incident in which they receive an additional YELLOW CARD, including earning a second YELLOW CARD during a single MATCH.")
S663 = section("6.6.3", 52, "During Playoff MATCHES, YELLOW and RED CARDS are assigned to the violating team’s entire ALLIANCE instead of to only the violating team. If an ALLIANCE receives 2 YELLOW CARDS, the entire ALLIANCE is issued a RED CARD which results in DISQUALIFICATION for the associated MATCH. If both ALLIANCES receive a RED CARD, the ALLIANCE assessed the first RED CARD, chronologically, is DISQUALIFIED and loses the MATCH.")
TEAM_CARDS = AddsUp(id="addsup.team-yellow-cards", label="second YELLOW CARD in a MATCH", sources=(S661,),
                    penalty=YELLOW, count=Count(2), becomes=RED, per=Per.EACH_TEAM,
                    levels=(MatchLevel.QUALIFICATION,))
ALLIANCE_CARDS = AddsUp(id="addsup.alliance-yellow-cards", label="2 YELLOW CARDS to an ALLIANCE in a Playoff MATCH",
                        sources=(S663,), penalty=YELLOW, count=Count(2), becomes=RED, per=Per.EACH_ALLIANCE,
                        levels=(MatchLevel.PLAYOFF,))
S("st.6.6.1-1", "6.6.1", "including earning a second YELLOW CARD during a single MATCH", "IS", "pen.yellow-card",
  "converted to a RED CARD", measure="COUNT", number=num("2", None, "items"), object=["pen.red-card"],
  conditions=[("MATCH_LEVEL", "Qualification MATCHES (playoffs: 6.6.3)")], rows=[TEAM_CARDS])
S("st.6.6.1-2", "6.6.1", "A team is issued a RED CARD for any subsequent incident in which they receive an additional YELLOW CARD",
  "IS", "pen.yellow-card", "carried across MATCHES", scope="OUT_EVENT")
S("st.6.6.3-1", "6.6.3", "If an ALLIANCE receives 2 YELLOW CARDS, the entire ALLIANCE is issued a RED CARD which results in DISQUALIFICATION for the associated MATCH.",
  "IS", "pen.yellow-card", "add up for the ALLIANCE", measure="COUNT", number=num("2", None, "items"),
  object=["pen.red-card"], conditions=[("MATCH_LEVEL", "During Playoff MATCHES")], rows=[ALLIANCE_CARDS])
S("st.6.6.3-2", "6.6.3", "If both ALLIANCES receive a RED CARD, the ALLIANCE assessed the first RED CARD, chronologically, is DISQUALIFIED and loses the MATCH.",
  "IS", "pen.red-card", "first disqualified loses", rows=["PenaltyEffect.DISQUALIFIED"])

# ================================================================ Pass 5: named things, zones, pieces
S5 = section("5", 19, "The ARENA includes all elements of the game infrastructure that are required to play REEFSCAPE ... Illustrations included in this section are for a general visual understanding of the REEFSCAPE ARENA, and dimensions included in the manual are nominal.")
S51 = section("5.1", 19, "Each FIELD for REEFSCAPE is an approximately 26 ft. 5 in. ... carpeted area bounded by inward facing surfaces of the ALLIANCE WALLS, CORAL STATIONS, PROCESSORS and PROCESSOR openings, and guardrails. ... Guardrails form the long edges of the FIELD. Guardrails are a 1 ft. 8 in. (~51 cm) tall system of transparent polycarbonate supported on the top and bottom by aluminum extrusion. There are 4 gates in the guardrail that allow access to the FIELD for placement and removal of ROBOTS. The gate passthrough, when open, is 3 ft. 2 in. (~97 cm) wide.")
S52 = section("5.2", 21, "FIELD areas, zones, and markings of consequence are described below. ... ALLIANCE AREA: a 30 ft. wide by 13 ft. 8⅜ in. deep (~914 cm by 423 cm) infinitely tall volume ... BARGE ZONE: a 3 ft. 10 in. deep by 12 ft. 2½ in. long ... ROBOT STARTING LINE: a black line that spans the width of the FIELD between each REEF and the BARGE. It is positioned such that it is 7 ft. 4 in. (~224 cm) from the REEF.")
S53 = section("5.3", 23, "A REEF is 1 of 2 5 ft. 5 ½ in. (~166 cm) hexagonal structures with BRANCHES that extend from each side where CORAL are scored. ... L2 is the 12 lowest level BRANCHES ... L3 is the 12 mid-level BRANCHES ... L4 is the 12 highest-level BRANCHES")
S54 = section("5.4", 25, "The BARGE is a 29 ft. 2 in. (889 cm) wide, 3 ft. 8 in. (~112 cm) deep, and 8 ft. 5 in. (~257 cm) tall structure that spans the center of the FIELD. ... The BARGE has three CAGE locations on each side located 3 ft. 5½ in., 7 ft. ⅜ in., 10 ft. 7⅜ in. (~105 cm, ~214 cm, ~324 cm) from mid field to the center of the CAGE.")
S541 = section("5.4.1", 26, "CAGES are 2 ft. tall and 7⅜ in. wide (outside dimension) (~61 cm tall and ~19 cm wide) rectangular structures. ... ANCHORS are a collection of surfaces at the top of the CAGE and chain assembly")
S542 = section("5.4.2", 27, "A NET is a goal in which an ALLIANCE scores ALGAE. The NET is ¼ in. (~6 mm) knit polyester mesh, 4 ft. (~122 cm) wide by 12 ft. (~366 cm) long with a sewn cord border.")
S55 = section("5.5", 28, "A PROCESSOR is a goal into which an ALLIANCE scores ALGAE. There is 1 PROCESSOR per ALLIANCE.")
S56 = section("5.6", 29, "The ALLIANCE WALL separates ROBOTS from DRIVE TEAM members in the ALLIANCE AREA. It consists of 3 DRIVER STATIONS.")
S561 = section("5.6.1", 29, "A DRIVER STATION is 1 of 3 assemblies within an ALLIANCE WALL behind which a DRIVE TEAM operates their ROBOT.")
S562 = section("5.6.2", 32, "A CORAL STATION is an assembly through which HUMAN PLAYERS feed CORAL into the FIELD.")
S57 = section("5.7", 32, "SCORING ELEMENTS are items that teams use to score additional points. There are 2 types of SCORING ELEMENTS used in REEFSCAPE: CORAL and ALGAE.")
S571 = section("5.7.1", 33, "A CORAL is a 11 ⅞ in. long (~30 cm) piece of 4 in. diameter Schedule 40 Cellular (Foam) Core PVC pipe.")
S572 = section("5.7.2", 34, "Each ALGAE is a 16.25 in. (~413 mm) ± ¼ in. (~6 mm) diameter rubber playground ball.")
S58 = section("5.8", 35, "AprilTags are 8⅛ in. (~21 cm) square targets located above CAGES, PROCESSORS, CORAL STATIONS and on REEFS. There are 22 unique markers on the FIELD")

S("st.5-1", "5", "Illustrations included in this section are for a general visual understanding of the REEFSCAPE ARENA, and dimensions included in the manual are nominal.",
  "IS", "doc.manual", "dimensions are nominal", rows=["Exactness.NOMINAL"])
S("st.5-2", "5", "The ARENA includes all elements of the game infrastructure that are required to play REEFSCAPE ... The ARENA is modular and assembled, used, disassembled, and shipped many times during the competition season. ... Please refer to the official drawings for exact dimensions",
  "IS", "doc.manual", "background", scope="OUT_NOT_A_RULE")
NOM, APPROX, EXACT = Exactness.NOMINAL, Exactness.APPROXIMATE, Exactness.EXACT
FIELD = thing("thing.field", "FIELD", (S51,), ThingKind.FIELD, Belonging.SHARED, Count(1), term="FIELD")
CARPET = thing("thing.carpet", "FIELD carpet", (S51,), ThingKind.FIXED_STRUCTURE, Belonging.SHARED, Count(1), (FIELD,),
               term=Blank.NOT_STATED)
GUARDRAIL = thing("thing.guardrail", "guardrail", (S51,), ThingKind.FIXED_STRUCTURE, Belonging.SHARED, Count(2), (FIELD,),
                  term=Blank.NOT_STATED)
# READING (amended, WP4): 5.1 "Gates are closed and shielded during the MATCH": a gate closed for the match is fixed.
GATE = thing("thing.gate", "gate", (S51,), ThingKind.FIXED_STRUCTURE, Belonging.SHARED, Count(4), (GUARDRAIL,),
             term=Blank.NOT_STATED)
OUTSIDE = Zone(id="zone.outside-field", label="outside the FIELD", sources=(S51, R("G413")), form=ZoneForm.VOLUME,
               belongs=Belonging.SHARED, copies=Count(1), top=UNB, tape=NA, part_of=(), term=Blank.NOT_STATED)
FIELD_DIMS = (
    dim("dim.field-width", "FIELD width", (S51,), FIELD, Measure.WIDTH, nominal=ft(26, 5), exact=APPROX),
    # READING (amended): the FIELD's long size is its DEPTH (one form: Measure.DEPTH, the x of the field frame); 5.1
    # prints the two sizes without naming them.
    dim("dim.field-length", "FIELD depth (its long size)", (S51,), FIELD, Measure.DEPTH, nominal=ft(57, Fraction(55, 8)),
        exact=APPROX),
    dim("dim.guardrail-height", "guardrail height", (S51,), GUARDRAIL, Measure.HEIGHT, nominal=ft(1, 8)),
    dim("dim.gate-width", "gate passthrough when open", (S51,), GATE, Measure.WIDTH, nominal=ft(3, 2)))
S("st.5.1-1", "5.1", "Each FIELD for REEFSCAPE is an approximately 26 ft. 5 in. ... carpeted area bounded by inward facing surfaces of the ALLIANCE WALLS, CORAL STATIONS, PROCESSORS and PROCESSOR openings, and guardrails.",
  "IS", "thing.field", "is", measure="WIDTH", number=num("26 5/12", "26 5/12", "ft"), rows=ids(FIELD, CARPET, *FIELD_DIMS[:2], OUTSIDE),
  object=["thing.alliance-wall", "thing.coral-station", "thing.processor"])
S("st.5.1-2", "5.1", "Guardrails form the long edges of the FIELD. Guardrails are a 1 ft. 8 in. (~51 cm) tall system of transparent polycarbonate",
  "IS", "thing.guardrail", "is tall", measure="HEIGHT", number=num("20", "20", "in"), rows=ids(GUARDRAIL, FIELD_DIMS[2]))
S("st.5.1-3", "5.1", "There are 4 gates in the guardrail that allow access to the FIELD for placement and removal of ROBOTS. The gate passthrough, when open, is 3 ft. 2 in. (~97 cm) wide.",
  "IS", "thing.gate", "is wide", measure="WIDTH", number=num("38", "38", "in"), rows=ids(GATE, FIELD_DIMS[3]))
S("st.5.1-4", "5.1", "The FIELD is populated with and surrounded by the following elements: ... The surface of the FIELD is low pile carpet ... Carpet edges and seams are secured with 3M ... There are 2 versions of guardrails and DRIVER STATIONS used for competitions.",
  "IS", "thing.field", "background", scope="OUT_NOT_A_RULE")

ALLIANCE_AREA = Zone(id="zone.alliance-area", label="ALLIANCE AREA", sources=(S52,), form=ZoneForm.VOLUME,
                     belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=UNB, tape=Tape.INCLUDED, part_of=(),
                        term="ALLIANCE AREA")
BARGE_ZONE = Zone(id="zone.barge-zone", label="BARGE ZONE", sources=(S52,), form=ZoneForm.VOLUME,
                  belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=UNB, tape=Tape.INCLUDED, part_of=(FIELD,),
                     term="BARGE ZONE")
CS_AREA = Zone(id="zone.coral-station-area", label="CORAL STATION AREA", sources=(S52,), form=ZoneForm.VOLUME,
               belongs=Belonging.EACH_ALLIANCE, copies=Count(2), top=UNB, tape=NS, part_of=(ALLIANCE_AREA,),
                  term="CORAL STATION AREA")
PROC_AREA = Zone(id="zone.processor-area", label="PROCESSOR AREA", sources=(S52,), form=ZoneForm.VOLUME,
                 belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=UNB, tape=Tape.INCLUDED, part_of=(),
                    term="PROCESSOR AREA")
REEF_ZONE = Zone(id="zone.reef-zone", label="REEF ZONE", sources=(S52,), form=ZoneForm.VOLUME,
                 belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=UNB, tape=Tape.INCLUDED, part_of=(FIELD,),
                    term="REEF ZONE")
START_LINE = Zone(id="zone.robot-starting-line", label="ROBOT STARTING LINE", sources=(S52,), form=ZoneForm.VOLUME,
                  belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=UNB, tape=Tape.INCLUDED, part_of=(FIELD,),
                     term="ROBOT STARTING LINE")
CORAL_MARK = thing("thing.coral-mark", "CORAL MARK", (S52,), ThingKind.MARKING, Belonging.EACH_ALLIANCE, Count(3), (FIELD,),
                   term="CORAL MARK")
HSL = thing("thing.human-starting-line", "HUMAN STARTING LINE", (S52,), ThingKind.MARKING, Belonging.EACH_ALLIANCE,
            Count(1), (), term="HUMAN STARTING LINE")
# READING (amended, C1): part of the FIELD, the "carpeted area bounded by inward facing surfaces of the ALLIANCE WALLS,
# CORAL STATIONS, PROCESSORS ..." (5.1, l.635, p. 19), as the PROCESSOR and CORAL STATION are: the owner's ruling of
# 2026-12-02 makes the ARENA's members exactly its definition's items, so the ALLIANCE WALL is an ARENA element as part
# of the FIELD (as in 2024, whose words are the same).
ALLIANCE_WALL = thing("thing.alliance-wall", "ALLIANCE WALL", (S56, S51), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE,
                      Count(1), (FIELD,), term="ALLIANCE WALL")
WALL_TUBE = thing("thing.alliance-wall-bottom-tube", "bottom square tube of the ALLIANCE WALL", (S52,), ThingKind.FEATURE,
                  Belonging.EACH_ALLIANCE, Count(1), (ALLIANCE_WALL,), term=Blank.NOT_STATED)
REEF = thing("thing.reef", "REEF", (S53,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, Count(1), (FIELD,),
             term="REEF")
ZONE_DIMS = (
    dim("dim.alliance-area-width", "ALLIANCE AREA width", (S52,), ALLIANCE_AREA, Measure.WIDTH, nominal=ft(30)),
    dim("dim.alliance-area-depth", "ALLIANCE AREA depth", (S52,), ALLIANCE_AREA, Measure.DEPTH, nominal=ft(13, Fraction(67, 8))),
    dim("dim.barge-zone-depth", "BARGE ZONE depth", (S52, DWG["3"]), BARGE_ZONE, Measure.DEPTH, nominal=ft(3, 10)),
    # READING (amended, WP4): "BARGE ZONE: a 3 ft. 10 in. deep by 12 ft. 2½ in. long": a 4-sided zone's side is not
    # a line; it is not called wide, so WIDTH's fallback (across the field, along the BARGE) holds.
    dim("dim.barge-zone-length", "BARGE ZONE width", (S52, DWG["3"]), BARGE_ZONE, Measure.WIDTH, nominal=ft(12, Fraction(5, 2))),
    dim("dim.coral-mark-size", "CORAL MARK", (S52, DWG["3"]), CORAL_MARK, Measure.WIDTH, nominal=inch(4)),
    dim("dim.coral-station-area-width", "CORAL STATION AREA width", (S52,), CS_AREA, Measure.WIDTH, nominal=ft(5, Fraction(87, 8))),
    dim("dim.coral-station-area-depth", "CORAL STATION AREA depth", (S52,), CS_AREA, Measure.DEPTH, nominal=ft(13, Fraction(67, 8))),
    dim("dim.human-starting-line", "HUMAN STARTING LINE from the ALLIANCE WALL", (S52, DWG["3"]), HSL, Measure.DISTANCE,
        nominal=ft(2), reference=own(WALL_TUBE)),
    dim("dim.processor-area-width", "PROCESSOR AREA width", (S52,), PROC_AREA, Measure.WIDTH, nominal=ft(3, Fraction(59, 8))),
    dim("dim.processor-area-depth", "PROCESSOR AREA depth", (S52, DWG["3"]), PROC_AREA, Measure.DEPTH, nominal=ft(7, 6)),
    dim("dim.reef-zone-width", "REEF ZONE face to face", (S52, DWG["3"]), REEF_ZONE, Measure.WIDTH, nominal=ft(7, Fraction(19, 2))),
    dim("dim.robot-starting-line", "ROBOT STARTING LINE from the REEF", (S52, DWG["3"]), START_LINE, Measure.DISTANCE,
        nominal=ft(7, 4), reference=own(REEF)))
# READING (amended, WP4): 5.2 "Unless otherwise specified, the tape used to mark lines and zones throughout the
# FIELD is 2 in." and "ROBOT STARTING LINE: a black line that spans the width of the FIELD": the line specifies no
# other size, so it is 2 in. across; it spans the width, so the 2 in. runs along the field's long direction (DEPTH).
START_LINE_TAPE = dim("dim.robot-starting-line-tape", "ROBOT STARTING LINE tape", (S52,), START_LINE, Measure.DEPTH,
                      nominal=inch(2))
_zq = [
    ("alliance-area", "ALLIANCE AREA: a 30 ft. wide by 13 ft. 8⅜ in. deep (~914 cm by 423 cm) infinitely tall volume formed by, and including the ALLIANCE WALL, CORAL STATION AREAs, the edge of the carpet, and white colored tape perpendicular to the DRIVER STATIONS.",
     "zone.alliance-area", "WIDTH", num("30", "30", "ft"), ids(ALLIANCE_AREA, *ZONE_DIMS[0:2])),
    ("barge-zone", "BARGE ZONE: a 3 ft. 10 in. deep by 12 ft. 2½ in. long (~117 cm by 372 cm)., infinitely tall, 4-sided volume surrounding the ALLIANCE’S half of the BARGE. It is bounded by and includes the ALLIANCE-colored tape.",
     "zone.barge-zone", "DEPTH", num("46", "46", "in"), ids(BARGE_ZONE, *ZONE_DIMS[2:4])),
    ("coral-mark", "CORAL MARK: 1 of 6 4 in. by 4 in. (~102 mm by 102 mm) “+” marks used to identify placement of CORAL before the MATCH.",
     "thing.coral-mark", "WIDTH", num("4", "4", "in"), ids(CORAL_MARK, ZONE_DIMS[4])),
    ("coral-station-area", "CORAL STATION AREA: a 5 ft. 10⅞ in. wide by 13 ft. 8⅜ in. ft deep (~180 cm by 423 cm) infinitely tall volume bounded by the CORAL STATION, edge of carpet, and ALLIANCE and white colored tape.",
     "zone.coral-station-area", "WIDTH", num("70 7/8", "70 7/8", "in"), ids(CS_AREA, *ZONE_DIMS[5:7])),
    ("human-starting-line", "HUMAN STARTING LINE: a white line spanning the ALLIANCE AREA between the CORAL STATION AREAs that is parallel to and located 2 ft. (~61 cm) from the bottom square tube of the ALLIANCE WALL to the near edge of the tape.",
     "thing.human-starting-line", "DISTANCE", num("2", "2", "ft"), ids(HSL, WALL_TUBE, ZONE_DIMS[7])),
    ("processor-area", "PROCESSOR AREA: a 3 ft. 7⅜ in. wide by 7 ft. 6 in. deep (~110 cm by 229 cm) infinitely tall volume formed by, and including, the ALLIANCE colored tape, guardrail, and the PROCESSOR wall.",
     "zone.processor-area", "WIDTH", num("43 3/8", "43 3/8", "in"), ids(PROC_AREA, *ZONE_DIMS[8:10])),
    ("reef-zone", "REEF ZONE: an infinitely tall 6-sided, 7 ft. 9½ in. wide (face to face) (~237 cm), volume surrounding the ALLIANCE’S REEF. It is bounded by and includes the ALLIANCE-colored tape.",
     "zone.reef-zone", "WIDTH", num("93 1/2", "93 1/2", "in"), ids(REEF_ZONE, ZONE_DIMS[10])),
    ("robot-starting-line", "ROBOT STARTING LINE: a black line that spans the width of the FIELD between each REEF and the BARGE. It is positioned such that it is 7 ft. 4 in. (~224 cm) from the REEF.",
     "zone.robot-starting-line", "DISTANCE", num("88", "88", "in"), ids(START_LINE, ZONE_DIMS[11])),
]
for _n, (_s, _q, _subj, _m, _num, _rows) in enumerate(_zq, 1):
    S(f"st.5.2-{_n}", "5.2", _q, "IS", _subj, "is", measure=_m, number=_num, rows=_rows)
S("st.5.2-9", "5.2", "Unless otherwise specified, the tape used to mark lines and zones throughout the FIELD is 2 in. (~51 mm) 3M™ Premium Matte Cloth (Gaffers) Tape (GT2)",
  "IS", "zone.robot-starting-line", "tape is", measure="DEPTH", number=num("2", "2", "in"), rows=ids(START_LINE_TAPE))
# READING (amended, field geometry): the sizes FE-2025 sheet 3 prints with the same value as the manual cite the sheet
# as well; a sheet value that differs from the manual's (43.37 for the PROCESSOR AREA's 3 ft. 7 3/8 in.) is not cited.
for _n, (_subj, _m, _q, _row) in enumerate((("zone.barge-zone", "DEPTH", "46.00", "dim.barge-zone-depth"),
                                            ("zone.barge-zone", "WIDTH", "146.50", "dim.barge-zone-length"),
                                            ("thing.coral-mark", "WIDTH", "4.00", "dim.coral-mark-size"),
                                            ("zone.processor-area", "DEPTH", "90.00", "dim.processor-area-depth"),
                                            ("zone.reef-zone", "WIDTH", "93.50", "dim.reef-zone-width"),
                                            ("thing.human-starting-line", "DISTANCE", "24.00", "dim.human-starting-line"),
                                            ("zone.robot-starting-line", "DISTANCE", "88.00", "dim.robot-starting-line")), 1):
    S(f"st.fe-2025-sheet-3-{_n}", "FE-2025 sheet 3", _q, "IS", _subj, "measure", read_from="IMAGE", measure=_m,
      number=num(_q, _q, "in"), rows=[_row])

# READING (amended, B3): term "L1", the owner's ruling of 2026-12-02 (a capitalised name a section introduces): 5.3
# "Each REEF has 4 levels to score on: Level 1 (L1), ..." (l.709, p. 23) and "The base of each REEF has a trough (L1)
# into which ROBOTS can score CORAL." (l.717, p. 23): the trough is the level 5.3 names L1. ("trough" itself is lower
# case.)
TROUGH = thing("thing.trough", "trough (L1)", (S53,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, Count(1), (REEF,),
               term="L1")
PIPE = thing("thing.reef-pipe", "REEF vertical pipe", (S53,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, Count(12), (REEF,),
             term=Blank.NOT_STATED)
REEF_BASE = thing("thing.reef-base", "REEF base", (S53,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, Count(1), (REEF,),
                  term=Blank.NOT_STATED)
# READING (amended, B3; NOT_STATED in B1): terms "L2", "L3", "L4", the owner's ruling of 2026-12-02 (a capitalised
# name a section introduces or defines counts). 5.3 introduces the levels: "Each REEF has 4 levels to score on: Level 1
# (L1), Level 2 (L2), Level 3 (L3), and Level 4 (L4)." (l.709, p. 23), and defines each as these rows: "L2 is the 12
# lowest level BRANCHES" (l.729, p. 24), "L3 is the 12 mid-level BRANCHES" (l.731), "L4 is the 12 highest-level
# BRANCHES" (l.733). The term is the level's name, not "L2 BRANCH" (a run of L2 and BRANCH no line introduces).
BRANCH = {lv: thing(f"thing.branch-l{lv}", f"L{lv} BRANCH", (S53,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE,
                    Count(12), (PIPE,), term=f"L{lv}") for lv in (2, 3, 4)}
BRANCH_TOP = {lv: thing(f"thing.branch-l{lv}-top", f"highest point of an L{lv} BRANCH", (S53,), ThingKind.FEATURE,
                        Belonging.EACH_ALLIANCE, Count(12), (BRANCH[lv],), term=Blank.NOT_STATED) for lv in (2, 3, 4)}
# READING (amended, WP4): the glossary defines BRANCH ("angled or compound extensions from the REEF vertical pipes")
# and 5.3 names the levels' BRANCHES together ("Each pipe has 3 BRANCHES"; 6.5.1 "Only 1 CORAL can be scored per
# BRANCH"): the term goes to the GROUPING of the L2, L3 and L4 BRANCHES; copies not applicable, as for groups.
# READING (amended, B1): ordered by 5.3: "Each REEF has 4 levels to score on: Level 1 (L1), Level 2 (L2), Level 3
# (L3), and Level 4 (L4)." (l.709, p. 23), and "L2 is the 12 lowest level BRANCHES ... L3 is the 12 mid-level
# BRANCHES ... L4 is the 12 highest-level BRANCHES" (l.729-733, p. 24): L2, L3, L4.
BRANCH_ALL = thing("thing.branch", "BRANCH", (S53, gloss("BRANCH")), ThingKind.GROUPING, Belonging.EACH_ALLIANCE, NA, (),
                   members=tuple(BRANCH.values()), term="BRANCH", ordered_by=(S53,))
TROUGH_EDGE = thing("thing.trough-front-edge", "front edge of the trough", (S53,), ThingKind.FEATURE,
                    Belonging.EACH_ALLIANCE, Count(1), (TROUGH,), term=Blank.NOT_STATED)
REEF_DIMS = (
    dim("dim.reef-size", "REEF", (S53,), REEF, Measure.WIDTH, nominal=ft(5, Fraction(11, 2))),
    dim("dim.reef-from-wall", "REEF from the ALLIANCE WALL", (S53, DWG["3"]), REEF, Measure.DISTANCE, nominal=ft(12),
        reference=own(ALLIANCE_WALL)),
    dim("dim.trough-edge-height", "trough front edge above the carpet", (S53,), TROUGH_EDGE, Measure.TOP_ABOVE,
        nominal=ft(1, 6), reference=Datum.FIELD_CARPET),
    dim("dim.pipe-spacing", "pipes on the same face, center to center", (S53,), PIPE, Measure.SPACING,
        nominal=ft(1, 1)),
    dim("dim.branch-l2-height", "highest point of L2", (S53,), BRANCH_TOP[2], Measure.TOP_ABOVE,
        nominal=ft(2, Fraction(63, 8)), reference=Datum.FIELD_CARPET),
    dim("dim.branch-l2-inset", "L2 inset from the REEF base", (S53,), BRANCH_TOP[2], Measure.HORIZONTAL_DISTANCE,
        nominal=inch(Fraction(13, 8)), reference=own(REEF_BASE)),
    dim("dim.branch-l2-angle", "L2 angled up", (S53,), BRANCH[2], Measure.ANGLE, nominal=Angle(35)),
    dim("dim.branch-l3-height", "highest point of L3", (S53,), BRANCH_TOP[3], Measure.TOP_ABOVE,
        nominal=ft(3, Fraction(93, 8)), reference=Datum.FIELD_CARPET),
    dim("dim.branch-l3-inset", "L3 inset from the REEF base", (S53,), BRANCH_TOP[3], Measure.HORIZONTAL_DISTANCE,
        nominal=inch(Fraction(13, 8)), reference=own(REEF_BASE)),
    dim("dim.branch-l3-angle", "L3 angled up", (S53,), BRANCH[3], Measure.ANGLE, nominal=Angle(35)),
    dim("dim.branch-l4-height", "highest point of L4", (S53,), BRANCH_TOP[4], Measure.TOP_ABOVE, nominal=ft(6),
        reference=Datum.FIELD_CARPET),
    dim("dim.branch-l4-inset", "L4 inset from the REEF base", (S53,), BRANCH_TOP[4], Measure.HORIZONTAL_DISTANCE,
        nominal=inch(Fraction(9, 8)), reference=own(REEF_BASE)),
    dim("dim.branch-l4-angle", "L4 vertical", (S53,), BRANCH[4], Measure.ANGLE, nominal=Angle(90)))
# READING: 5.3 "L4 ... they are vertical": ANGLE 90 deg from the horizontal, as L2 and L3 are "angled up at 35°".
S("st.5.3-1", "5.3", "A REEF is 1 of 2 5 ft. 5 ½ in. (~166 cm) hexagonal structures with BRANCHES that extend from each side where CORAL are scored. Each ALLIANCE has a dedicated REEF centered between each guardrail and located 12 ft. away from the ALLIANCE WALL.",
  "IS", "thing.reef", "is", measure="WIDTH", number=num("65 1/2", "65 1/2", "in"), rows=ids(REEF, *REEF_DIMS[0:2]))
S("st.5.3-2", "5.3", "The base of each REEF has a trough (L1) into which ROBOTS can score CORAL. The trough includes the angled and vertical surfaces, as well as the top of the front edge as shown in Figure 5-7. The front edge of the trough is 1 ft. 6 in. (~46 cm) off the carpet.",
  "IS", "thing.trough", "is", measure="TOP_ABOVE", number=num("18", "18", "in"), rows=ids(TROUGH, REEF_BASE, TROUGH_EDGE, REEF_DIMS[2]))
S("st.5.3-3", "5.3", "Vertical pipes extend up from the base, and pipes on the same face are 1 ft. 1 in. (~33 cm) apart (center to center). The pipes are made out of 1-¼ in. Schedule 40 Steel. Each pipe has 3 BRANCHES which are angled or compound extensions from the REEF vertical pipes.",
  "IS", "thing.reef-pipe", "are apart", measure="SPACING", number=num("13", "13", "in"), rows=ids(PIPE, BRANCH_ALL, REEF_DIMS[3]))
S("st.gloss-branch", "Glossary BRANCH", GLOSS["BRANCH"]["quote"], "IS", "thing.branch", "is", rows=ids(BRANCH_ALL))
for _lv, _q, _h in ((2, "L2 is the 12 lowest level BRANCHES and are angled up at 35°. The highest point of the L2 BRANCH is 2 ft. 7⅞ in. (~81 cm) from the carpet and is inset 1⅝ in. (~41 mm) from the REEF base.", "31 7/8"),
                    (3, "L3 is the 12 mid-level BRANCHES and are angled up at 35°. The highest point of the L3 BRANCH is 3 ft. 11⅝ in. (~121 cm) from the carpet and is inset 1⅝ in. (~41 mm) from the REEF base.", "47 5/8"),
                    (4, "L4 is the 12 highest-level BRANCHES and they are vertical. The highest point of the L4 BRANCH is 6 ft. (~183 cm) from the carpet and is inset 1⅛ in. (~29 mm) from the REEF base.", "72")):
    S(f"st.5.3-{_lv + 2}", "5.3", _q, "IS", f"thing.branch-l{_lv}", "highest point", measure="TOP_ABOVE",
      number=num(_h, _h, "in"), rows=ids(BRANCH[_lv], BRANCH_TOP[_lv], *REEF_DIMS[3 * _lv - 2:3 * _lv + 1]))
S("st.5.3-7", "5.3", "For scoring purposes, the BRANCHES of the REEF are tracked in FMS as follows:", "IS", "thing.branch-l2",
  "tracked by FMS (letters A-L: no rule pairs positions)", scope="OUT_NOT_A_RULE")
S("st.5.3-8", "5.3", "Each REEF has 4 levels to score on: Level 1 (L1), Level 2 (L2), Level 3 (L3), and Level 4 (L4).", "IS",
  "thing.reef", "has levels", measure="COUNT", number=num("4", "4", "items"),
  rows=ids(TROUGH, BRANCH[2], BRANCH[3], BRANCH[4]))
S("st.fe-2025-sheet-3-8", "FE-2025 sheet 3", "144.00", "IS", "thing.reef", "measure", read_from="IMAGE",
  measure="DISTANCE", number=num("144.00", "144.00", "in"), rows=["dim.reef-from-wall"])

BARGE = thing("thing.barge", "BARGE", (S54,), ThingKind.FIXED_STRUCTURE, Belonging.SHARED, Count(1), (FIELD,),
              term="BARGE")
TRUSS = thing("thing.barge-truss", "BARGE horizontal truss", (S54,), ThingKind.FIXED_STRUCTURE, Belonging.SHARED, Count(1), (BARGE,),
              term=Blank.NOT_STATED)
CAGE = thing("thing.cage", "CAGE", (S541, S54), ThingKind.MOVING_STRUCTURE, Belonging.EACH_ALLIANCE, Count(3), (BARGE,),
             term="CAGE")
CAGE_BOTTOM = thing("thing.cage-bottom", "bottom of the CAGE", (S541,), ThingKind.FEATURE, Belonging.EACH_ALLIANCE, Count(3), (CAGE,))
CHAIN = thing("thing.cage-chain", "deep CAGE chain", (S541,), ThingKind.MOVING_STRUCTURE, Belonging.EACH_ALLIANCE, Count(3), (BARGE,),
              term=Blank.NOT_STATED)
CHAIN_LINK = thing("thing.cage-chain-link", "chain link", (S541,), ThingKind.MOVING_STRUCTURE, Belonging.EACH_ALLIANCE, NA, (CHAIN,),
                   term=Blank.NOT_STATED)
ANCHOR = thing("thing.anchor", "ANCHOR", (S541,), ThingKind.MOVING_STRUCTURE, Belonging.EACH_ALLIANCE, Count(3), (BARGE,),
               term="ANCHOR")
NET = thing("thing.net", "NET", (S542, S54), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, Count(1), (BARGE,),
            term="NET")
NET_LOW = thing("thing.net-lowest-point", "lowest point of the NET", (S542,), ThingKind.FEATURE, Belonging.EACH_ALLIANCE, Count(1), (NET,),
                term=Blank.NOT_STATED)
ABOVE_NET = Zone(id="zone.above-net", label="above the NET and within its perimeter", sources=(S542,),
                 form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=UNB, tape=NA, part_of=(NET,),
                    term=Blank.NOT_STATED)
BARGE_DIMS = (
    dim("dim.barge-width", "BARGE width", (S54,), BARGE, Measure.WIDTH, nominal=ft(29, 2)),
    dim("dim.barge-depth", "BARGE depth", (S54,), BARGE, Measure.DEPTH, nominal=ft(3, 8)),
    dim("dim.barge-height", "BARGE height", (S54,), BARGE, Measure.HEIGHT, nominal=ft(8, 5)),
    dim("dim.barge-truss-height", "horizontal truss above the carpet", (S54,), TRUSS, Measure.BOTTOM_ABOVE,
        nominal=ft(5, 2), reference=Datum.FIELD_CARPET),
    dim("dim.cage-height", "CAGE height", (S541,), CAGE, Measure.HEIGHT, nominal=ft(2)),
    dim("dim.cage-width", "CAGE width (outside)", (S541,), CAGE, Measure.WIDTH, nominal=inch(Fraction(59, 8))),
    dim("dim.net-width", "NET width", (S542,), NET, Measure.WIDTH, nominal=ft(4)),
    dim("dim.net-length", "NET length", (S542,), NET, Measure.LENGTH, nominal=ft(12)),
    dim("dim.net-lowest-point", "NET lowest point above the carpet", (S542,), NET_LOW, Measure.BOTTOM_ABOVE,
        nominal=ft(6, 4), reference=Datum.FIELD_CARPET))
# READING: 5.4 cage locations: one Location per copy, numbered in the order the text lists them; y from mid field
# (the BARGE spans the field's width). Figure 6-4 (image) shows the red CAGES on the half of the BARGE nearest the
# scoring table, which is +y in the package frame (x toward the blue end); x is not stated.
CAGE_LOCS = tuple(Location(id=f"loc.cage-{al.name.lower()}-{n}", label=f"{al.name.lower()} CAGE {n}", sources=(S54,),
                           of=CAGE, alliance=al, copy=n, x=NS, y=Length(sign * d.si, "m") if False else Length(sign * d.si),
                           z=NS, heading=NA)
                  for al, sign in ((Alliance.RED, 1), (Alliance.BLUE, -1))
                  for n, d in ((1, ft(3, Fraction(11, 2))), (2, ft(7, Fraction(3, 8))), (3, ft(10, Fraction(59, 8)))))
S("st.5.4-1", "5.4", "The BARGE is a 29 ft. 2 in. (889 cm) wide, 3 ft. 8 in. (~112 cm) deep, and 8 ft. 5 in. (~257 cm) tall structure that spans the center of the FIELD.",
  "IS", "thing.barge", "is", measure="WIDTH", number=num("350", "350", "in"), rows=ids(BARGE, *BARGE_DIMS[0:3]))
S("st.5.4-2", "5.4", "The horizontal truss structure is 5 ft. 2 in. (~157 cm) above the carpet", "IS", "thing.barge-truss",
  "above the carpet", measure="BOTTOM_ABOVE", number=num("62", "62", "in"), rows=ids(TRUSS, BARGE_DIMS[3]))
# READING (amended, B2): the three distances are also sizes of the CAGE, measured from mid field (a point of the FIELD
# the manual names in lower case: no term), one per CAGE copy in the order printed: "The BARGE has three CAGE locations
# on each side located 3 ft. 5½ in., 7 ft. ⅜ in., 10 ft. 7⅜ in. ... from mid field to the center of the CAGE." (5.4,
# l.753, p. 25).
MID_FIELD = thing("thing.mid-field", "mid field (the FIELD's center line across its width)", (S54,), ThingKind.FEATURE,
                  Belonging.SHARED, Count(1), (FIELD,), term=Blank.NOT_STATED)
CAGE_FROM_MID = tuple(dim(f"dim.cage-{n}-from-mid-field", f"CAGE {n} center from mid field", (S54,), CAGE,
                          Measure.HORIZONTAL_DISTANCE, nominal=d, reference=MID_FIELD)
                      for n, d in ((1, ft(3, Fraction(11, 2))), (2, ft(7, Fraction(3, 8))), (3, ft(10, Fraction(59, 8)))))
S("st.5.4-3", "5.4", "The BARGE has three CAGE locations on each side located 3 ft. 5½ in., 7 ft. ⅜ in., 10 ft. 7⅜ in. (~105 cm, ~214 cm, ~324 cm) from mid field to the center of the CAGE.",
  "IS", "thing.cage", "located", measure="DISTANCE", rows=ids(*CAGE_LOCS, MID_FIELD, *CAGE_FROM_MID))
S("st.5.4-4", "5.4", "The BARGE includes 6 CAGES, a red and blue NET, and all structure supporting CAGES and NETS.", "IS",
  "thing.barge", "includes", measure="COUNT", number=num("3", "3", "items"), rows=ids(CAGE, NET))
S("st.5.4-5", "5.4", "The BARGE has three segments of lights on each side of the truss which indicate progression toward and completion of the Coopertition Bonus and the final 20 seconds in the match.",
  "IS", "thing.barge", "lights (background)", scope="OUT_NOT_A_RULE")
S("st.5.4.1-1", "5.4.1", "CAGES are 2 ft. tall and 7⅜ in. wide (outside dimension) (~61 cm tall and ~19 cm wide) rectangular structures.",
  "IS", "thing.cage", "is", measure="HEIGHT", number=num("2", "2", "ft"), rows=ids(*BARGE_DIMS[4:6]))
S("st.5.4.1-3", "5.4.1", "ANCHORS are a collection of surfaces at the top of the CAGE and chain assembly that include the following items",
  "IS", "thing.anchor", "is", rows=ids(ANCHOR))
S("st.5.4.1-4", "5.4.1", "Each CAGE is a welded structure made of 4 steel 1 in. Schedule 40 pipes, a bottom plate, a top plate, and an eyebolt with fastening hardware.",
  "IS", "thing.cage", "construction", scope="OUT_NOT_A_RULE")
S("st.5.4.2-1", "5.4.2", "The NET is ¼ in. (~6 mm) knit polyester mesh, 4 ft. (~122 cm) wide by 12 ft. (~366 cm) long with a sewn cord border.",
  "IS", "thing.net", "is", measure="WIDTH", number=num("4", "4", "ft"), rows=ids(NET, *BARGE_DIMS[6:8]))
S("st.5.4.2-2", "5.4.2", "It is suspended from the top of the BARGE such that its lowest point hangs 6 ft. 4 in. (~193 cm) above the FIELD carpet. There is a NET for the Blue ALLIANCE and for the Red ALLIANCE.",
  "IS", "thing.net", "lowest point", measure="BOTTOM_ABOVE", number=num("76", "76", "in"), rows=ids(NET_LOW, BARGE_DIMS[8]))

# READING (amended, C1): the owner's ruling of 2026-12-02. "The FIELD is populated with and surrounded by the following
# elements: 1 REEF per ALLIANCE, 1 PROCESSOR per ALLIANCE, 2 CORAL STATIONS per ALLIANCE, and 1 BARGE" (5.1, l.645-651,
# p. 20): every element listed is part of the FIELD, the PROCESSOR too, though it is "integrated into the guardrail"
# (5.5, l.813, p. 28) and bounds the FIELD (l.635); T301 calls it a FIELD element ("a CAGE, PROCESSOR, REEF, CORAL
# STATION, or other FIELD elements", l.3943, p. 121). This reverses B2's reading that it bounds the FIELD and is not part of it.
PROCESSOR = thing("thing.processor", "PROCESSOR", (S55, S51), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, Count(1),
                  (FIELD,), term="PROCESSOR")
PROC_OPENING = thing("thing.processor-opening", "PROCESSOR opening", (S55,), ThingKind.FEATURE, Belonging.EACH_ALLIANCE,
                     Count(1), (PROCESSOR,), term=Blank.NOT_STATED)
# READING (amended, WP4): copies not stated: 5.5 says only "on top of the PROCESSOR where there are designated ALGAE
# holders", and G435's "A. 3 in the holders on top of the PROCESSOR" counts ALGAE stored there, not holders.
PROC_HOLDER = thing("thing.processor-algae-holder", "ALGAE holder on top of the PROCESSOR", (S55, R("G435")),
                    ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE, NS, (PROCESSOR,), term=Blank.NOT_STATED)
PROC_RAMP_END = thing("thing.processor-exit-ramp-end", "end of the PROCESSOR exit ramp", (R("G435"),), ThingKind.FIXED_STRUCTURE,
                      Belonging.EACH_ALLIANCE, Count(1), (PROCESSOR,), term=Blank.NOT_STATED)
PROC_DIMS = (
    dim("dim.processor-opening-width", "PROCESSOR opening width", (S55,), PROC_OPENING, Measure.WIDTH, nominal=ft(2, 4)),
    dim("dim.processor-opening-height", "PROCESSOR opening height", (S55,), PROC_OPENING, Measure.HEIGHT, nominal=ft(1, 8)),
    dim("dim.processor-opening-bottom", "PROCESSOR opening from the carpet", (S55,), PROC_OPENING, Measure.BOTTOM_ABOVE,
        nominal=inch(7), reference=Datum.FIELD_CARPET))
S("st.5.5-1", "5.5", "Each PROCESSOR has a rectangular opening through which ROBOTS score ALGAE which is 2 ft. 4 in. wide (~71 cm), 1 ft. 8 in. tall (~51 cm), and 7 in. (~18 cm) from the carpet.",
  "IS", "thing.processor-opening", "is", measure="WIDTH", number=num("28", "28", "in"), rows=ids(PROCESSOR, PROC_OPENING, *PROC_DIMS))
S("st.5.5-2", "5.5", "The PROCESSOR is integrated into the guardrail near the ALLIANCE’S REEF ZONE and adjacent to the opponent’s PROCESSOR AREA.",
  "IS", "thing.processor", "location (background)", scope="OUT_NOT_A_RULE")

DS = thing("thing.driver-station", "DRIVER STATION", (S561, S56), ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM, Count(1), (ALLIANCE_WALL,),
           term="DRIVER STATION")
DS_SHELF = thing("thing.driver-station-shelf", "DRIVER STATION shelf", (S561,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM,
                 Count(1), (DS,), term=Blank.NOT_STATED)
DS_WINDOW = thing("thing.driver-station-window", "DRIVER STATION plastic window", (S561, R("G202")), ThingKind.FIXED_STRUCTURE,
                  Belonging.EACH_TEAM, Count(1), (DS,), term=Blank.NOT_STATED)
# READING (amended, WP4): 5.6.1 "Each DRIVER STATION is made from a 3 ft. ¾ in. (~93 cm) tall diamond plate base topped
# with a 3 ft. 6 in. (~107 cm) tall transparent plastic sheet and a top rail": the 3 ft. ¾ in. is the base's height,
# a part of the DRIVER STATION named in ordinary words (term not stated), not the whole DRIVER STATION's.
DS_BASE = thing("thing.driver-station-base", "DRIVER STATION diamond plate base", (S561,), ThingKind.FIXED_STRUCTURE,
                Belonging.EACH_TEAM, Count(1), (DS,), term=Blank.NOT_STATED)
LOOP_TAPE = thing("thing.shelf-loop-tape", "hook-and-loop tape on the shelf", (S561,), ThingKind.FIXED_STRUCTURE,
                  Belonging.EACH_TEAM, Count(1), (DS_SHELF,), term=Blank.NOT_STATED)
ESTOP = thing("thing.e-stop", "Emergency Stop (E-Stop) button", (S561,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM, Count(1), (DS,),
              term=Blank.NOT_STATED)
ASTOP = thing("thing.a-stop", "Autonomous Stop (A-Stop) button", (S561,), ThingKind.FIXED_STRUCTURE, Belonging.EACH_TEAM, Count(1), (DS,),
              term=Blank.NOT_STATED)
DS_ETHERNET = thing("thing.ds-ethernet-cable", "DRIVER STATION Ethernet cable", (S561,), ThingKind.FIXED_STRUCTURE,
                    Belonging.EACH_TEAM, Count(1), (DS,), term=Blank.NOT_STATED)
# READING (amended, field geometry): part of the ALLIANCE AREA and of the DRIVER STATION it is behind (5.6.1: an
# assembly "behind which a DRIVE TEAM operates their ROBOT"; G429 B: "the DRIVER STATION to which they are assigned"),
# as a space a thing defines is part of it (the space above the NET, a BRANCH's space). Without the DRIVER STATION it
# was answered alike with the ALLIANCE AREA behind the HUMAN STARTING LINE (both unnamed spaces of the ALLIANCE AREA,
# one copy), which `geometry` refuses once both have field geometry.
DS_ZONE = Zone(id="zone.driver-station", label="DRIVER STATION (space behind it)", sources=(S561, R("G429")),
               form=ZoneForm.VOLUME, belongs=Belonging.EACH_TEAM, copies=Count(1), top=UNB, tape=NS,
               part_of=(ALLIANCE_AREA, DS),
                  term=Blank.NOT_STATED)
DS_DIMS = (
    # READING (amended, WP4): "a 3 ft. ¾ in. (~93 cm) tall diamond plate base": HEIGHT of the base.
    dim("dim.ds-base-height", "diamond plate base", (S561,), DS_BASE, Measure.HEIGHT, nominal=ft(3, Fraction(3, 4))),
    dim("dim.ds-window-height", "transparent plastic sheet", (S561,), DS_WINDOW, Measure.HEIGHT, nominal=ft(3, 6)),
    dim("dim.ds-shelf-width", "shelf width", (S561,), DS_SHELF, Measure.WIDTH, nominal=ft(5, 9)),
    dim("dim.ds-shelf-depth", "shelf depth", (S561,), DS_SHELF, Measure.DEPTH, nominal=ft(1, Fraction(1, 4))),
    dim("dim.loop-tape-length", "loop tape length", (S561,), LOOP_TAPE, Measure.LENGTH, nominal=ft(4, 6)),
    dim("dim.loop-tape-width", "loop tape width", (S561,), LOOP_TAPE, Measure.WIDTH, nominal=inch(2)))
S("st.5.6-1", "5.6", "It consists of 3 DRIVER STATIONS.", "IS", "thing.alliance-wall", "consists of", measure="COUNT",
  number=num("3", "3", "items"), rows=ids(ALLIANCE_WALL, DS))
S("st.5.6.1-1", "5.6.1", "Each DRIVER STATION is made from a 3 ft. ¾ in. (~93 cm) tall diamond plate base topped with a 3 ft. 6 in. (~107 cm) tall transparent plastic sheet and a top rail.",
  "IS", "thing.driver-station-base", "is", measure="HEIGHT", number=num("36 3/4", "36 3/4", "in"), rows=ids(DS_BASE, DS_WINDOW, *DS_DIMS[0:2]))
S("st.5.6.1-2", "5.6.1", "The shelf is 5 ft. 9 in. (~175 cm) wide and 1 ft. ¼ in. (~31 cm) deep. There is a 4 ft. 6 in. (~137 cm) long by 2 in. (nominal) wide strip of hook-and-loop tape (“loop” side) along the center of the support shelf that may be used to secure the OPERATOR CONSOLE to the shelf.",
  "IS", "thing.driver-station-shelf", "is", measure="WIDTH", number=num("69", "69", "in"), rows=ids(DS_SHELF, LOOP_TAPE, *DS_DIMS[2:]))
S("st.5.6.1-3", "5.6.1", "1 Emergency Stop (E-Stop) button: located on the left side of the DRIVER STATION shelf and is used to deactivate a ROBOT in an emergency",
  "IS", "thing.e-stop", "is", rows=ids(ESTOP))
S("st.5.6.1-4", "5.6.1", "1 Autonomous Stop (A-Stop) button: located on the right side of the DRIVER STATION shelf and is used to DISABLE a ROBOT during AUTO",
  "IS", "thing.a-stop", "is", rows=ids(ASTOP))
S("st.5.6.1-5", "5.6.1", "1 Ethernet cable: attaches to the Ethernet port of the OPERATOR CONSOLE and provides connectivity to the FIELD Management System (FMS)",
  "IS", "thing.ds-ethernet-cable", "is", rows=ids(DS_ETHERNET))
S("st.5.6.1-6", "5.6.1", "1 team sign: located at the top of each DRIVER STATION.",
  "IS", "thing.driver-station", "field equipment (no rule tests it)", scope="OUT_NOT_A_RULE")

# READING (amended, C1): part of the FIELD, an element it "is populated with and surrounded by" (5.1, l.645-651, p. 20;
# the owner's ruling of 2026-12-02), as the PROCESSOR is.
CORAL_STATION = thing("thing.coral-station", "CORAL STATION", (S562, S51), ThingKind.FIXED_STRUCTURE, Belonging.EACH_ALLIANCE,
                      Count(2), (FIELD,), term="CORAL STATION")
CS_OPENING = thing("thing.coral-station-opening", "CORAL STATION opening", (S562,), ThingKind.FEATURE, Belonging.EACH_ALLIANCE,
                   Count(2), (CORAL_STATION,), term=Blank.NOT_STATED)
CHUTE = Zone(id="zone.chute", label="CHUTE", sources=(S562,), form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE,
             copies=Count(2), top=NS, tape=NA, part_of=(), term="CHUTE")
CS_DIMS = (
    dim("dim.coral-station-opening-width", "opening width", (S562,), CS_OPENING, Measure.WIDTH, nominal=ft(6, 4)),
    dim("dim.coral-station-opening-height", "opening height", (S562,), CS_OPENING, Measure.HEIGHT, nominal=inch(7)),
    dim("dim.coral-station-opening-bottom", "opening bottom above the carpet", (S562,), CS_OPENING, Measure.BOTTOM_ABOVE,
        nominal=ft(3, Fraction(3, 2)), reference=Datum.FIELD_CARPET),
    dim("dim.chute-slope", "CHUTE slope", (S562,), CHUTE, Measure.ANGLE, nominal=Angle(55)))
S("st.5.6.2-1", "5.6.2", "There are 4 CORAL STATIONS, 1 in each corner of the FIELD connecting the guardrail to the ALLIANCE WALL.",
  "IS", "thing.coral-station", "count", measure="COUNT", number=num("2", "2", "items"), rows=ids(CORAL_STATION))
S("st.5.6.2-2", "5.6.2", "Each CORAL STATION has a 6 ft. 4 in. wide by 7 in. tall (~193 cm wide by ~18 cm tall) opening through which CORAL passes to the FIELD; the bottom of the opening is 3 ft. 1½ in. (~95 cm) from the carpet.",
  "IS", "thing.coral-station-opening", "is", measure="WIDTH", number=num("76", "76", "in"), rows=ids(CS_OPENING, *CS_DIMS[:3]))
S("st.5.6.2-3", "5.6.2", "A 55° sloped tunnel, called the CHUTE, leads to the opening in the CORAL STATION.", "IS", "zone.chute",
  "slope", measure="ANGLE", number=num("55", "55", "deg"), object=["route.coral-through-coral-station-human-player", "route.coral-through-coral-station-driver"],
  rows=ids(CHUTE, CS_DIMS[3]))

CORAL = Piece(id="piece.coral", label="CORAL", sources=(S571,), shape=Shape.CYLINDER, firmness=Firmness.RIGID,
              belongs=Belonging.SHARED, term="CORAL")
ALGAE = Piece(id="piece.algae", label="ALGAE", sources=(S572,), shape=Shape.BALL, firmness=Firmness.INFLATED,
              belongs=Belonging.SHARED, term="ALGAE")
SCORING_ELEMENT = thing("thing.scoring-element", "SCORING ELEMENT", (S57, gloss("SCORING ELEMENT")), ThingKind.GROUPING,
                        Belonging.SHARED, NA, (), members=(CORAL, ALGAE), term="SCORING ELEMENT")
# READING (amended, WP4): 5.7.1 "CORAL has a 4-in. (~102 mm) inside diameter and a 4½-in. (~11 cm) outside
# diameter": the outside diameter is the CORAL's own DIAMETER (distance across a round thing), so it is a Dimension
# of the piece and the former FEATURE "CORAL outside surface" (thing.coral-outside) is gone; the inside diameter is
# a size of a part of the CORAL, the FEATURE "CORAL inside surface", part_of the CORAL piece (named in ordinary
# words: term not stated).
CORAL_INNER = thing("thing.coral-inside", "CORAL inside surface", (S571,), ThingKind.FEATURE, Belonging.SHARED, NA, (CORAL,),
                    term=Blank.NOT_STATED)
PIECE_DIMS = (
    dim("dim.coral-length", "CORAL length", (S571,), CORAL, Measure.LENGTH, nominal=inch(Fraction(95, 8))),
    dim("dim.coral-inside-diameter", "CORAL inside diameter", (S571,), CORAL_INNER, Measure.DIAMETER, nominal=inch(4)),
    # READING (amended, WP4): "a 4½-in. (~11 cm) outside diameter": the CORAL's own DIAMETER.
    dim("dim.coral-outside-diameter", "CORAL outside diameter", (S571,), CORAL, Measure.DIAMETER, nominal=inch(Fraction(9, 2))),
    dim("dim.coral-weight", "CORAL weight", (S571,), CORAL, Measure.MASS, least=Mass(Fraction(11, 10), "lb"),
        most=Mass(Fraction(9, 5), "lb")),
    dim("dim.algae-diameter", "ALGAE diameter", (S572,), ALGAE, Measure.DIAMETER, nominal=inch(Fraction(65, 4)),
        least=inch(16), most=inch(Fraction(33, 2))))
# READING: 5.7.2 "16.25 in. ± ¼ in." and "inflated ... between 16 in. and 16.5 in.": the same band, one Dimension
# citing the section (no conflict).
# READING (amended, E1): the ALGAE's weight is NOT_STATED. 5.7.2 (p. 34, l.975-985) gives its diameter and how it
# is inflated, and its box says only that "the tolerances to which ALGAE are manufactured allow for variances in ...
# overall weight" (l.985); no line of the manual weighs it. The box sentence, split from the pre-Kickoff note, is the
# statement that names this row.
ALGAE_MASS = NotStated(id="notstated.algae-mass", label="ALGAE weight", role=Blank.NOT_APPLICABLE, measure=Measure.MASS,
                       stage=Blank.NOT_APPLICABLE, piece=ALGAE, sources=(S572,),
                       reason="5.7.2 gives the ALGAE's diameter but no weight; its box says only that the tolerances "
                              "ALGAE are made to allow for variances in overall weight.")
S("st.5.7.2-4", "5.7.2", "The tolerances to which ALGAE are manufactured allow for variances in diameter, wall thickness, weight distribution and overall weight.",
  "IS", "piece.algae", "weight not stated (varies)", rows=ids(ALGAE_MASS))
S("st.5.7-1", "5.7", "There are 2 types of SCORING ELEMENTS used in REEFSCAPE: CORAL and ALGAE.", "IS",
  "thing.scoring-element", "types", rows=ids(SCORING_ELEMENT))
S("st.5.7.1-1", "5.7.1", "A CORAL is a 11 ⅞ in. long (~30 cm) piece of 4 in. diameter Schedule 40 Cellular (Foam) Core PVC pipe.",
  "IS", "piece.coral", "is long", measure="LENGTH", number=num("11 7/8", "11 7/8", "in"), rows=ids(CORAL, PIECE_DIMS[0]))
S("st.5.7.1-2", "5.7.1", "CORAL has a 4-in. (~102 mm) inside diameter and a 4½-in. (~11 cm) outside diameter.", "IS",
  "piece.coral", "diameters", measure="DIAMETER", number=num("4", "4", "in"), rows=ids(CORAL_INNER, *PIECE_DIMS[1:3]))
S("st.5.7.1-3", "5.7.1", "CORAL in the KOP and at events has a weight of between 1.1-1.8 lbs. (~0.5-0.8 kg)", "IS",
  "piece.coral", "weighs", measure="MASS", number=num("1.1", "1.8", "lb"), rows=ids(PIECE_DIMS[3]))
S("st.5.7.1-4", "5.7.1", "Generally, a CORAL that still appears to look approximately like a CORAL is considered a CORAL for the purposes of rule evaluation and scoring, whether damaged or not. Small chunks of a CORAL are not considered a CORAL.",
  "IS", "piece.coral", "is still a CORAL (judged)", rows=ids(CORAL))
S("st.5.7.2-1", "5.7.2", "Each ALGAE is a 16.25 in. (~413 mm) ± ¼ in. (~6 mm) diameter rubber playground ball.", "IS",
  "piece.algae", "diameter", measure="DIAMETER", number=num("16", "16.5", "in"), rows=ids(ALGAE, PIECE_DIMS[4]))
S("st.5.7.2-2", "5.7.2", "At events, ALGAE will be inflated using a sizing gauge so that the diameter measures between 16 in. (~406 mm) and 16.5 in. (~419 mm).",
  "IS", "piece.algae", "diameter at events", measure="DIAMETER", number=num("16", "16.5", "in"), rows=ids(PIECE_DIMS[4]))

# READING (amended, B1): terms NOT_STATED (B0's reverted). "AprilTags" is a mixed-case product name, not a defined
# term: the heading "5.8 AprilTags" (l.995, p. 35) is a caption and the glossary (15) has no entry for it. "CORAL
# STATION AprilTags (IDs 1, 2, 12, and 13) are mounted to the CORAL STATION." (l.1017) and the captions "Figure 5-25:
# PROCESSOR AprilTags" (l.1029), "Figure 5-26: REEF AprilTags" (l.1037) and "Figure 5-27: BARGE AprilTags" (l.1047)
# qualify it with a defined word; no line defines them. The panels and plates are named in ordinary words.
TAGS = {k: thing(f"thing.apriltag-{k}", f"{k} AprilTag", (S58,), ThingKind.SENSING_TARGET,
                 Belonging.SHARED, Count(c), (), term=Blank.NOT_STATED)
        for k, c in (("coral-station", 4), ("processor", 2), ("reef", 12), ("barge", 4))}
TAG_PANEL = {k: thing(f"thing.apriltag-{k}-panel", f"{k} AprilTag panel", (S58,), ThingKind.FIXED_STRUCTURE,
                      Belonging.SHARED, Count(c), (), term=Blank.NOT_STATED)
             for k, c in (("coral-station", 4), ("processor", 2), ("reef", 12), ("barge", 4))}
TAG_GROUP = thing("thing.apriltag", "AprilTag", (S58,), ThingKind.GROUPING, Belonging.SHARED, NA, (), members=tuple(TAGS.values()),
                  term=Blank.NOT_STATED)
TAG_DIMS = (
    dim("dim.apriltag-size", "AprilTag", (S58,), TAG_GROUP, Measure.WIDTH, nominal=inch(Fraction(65, 8))),
    dim("dim.apriltag-panel-coral-station", "CORAL STATION tag panel bottom", (S58,), TAG_PANEL["coral-station"],
        Measure.BOTTOM_ABOVE, nominal=ft(4, Fraction(21, 4)), reference=Datum.FIELD_CARPET),
    dim("dim.apriltag-panel-processor", "PROCESSOR tag panel", (S58,), TAG_PANEL["processor"], Measure.BOTTOM_ABOVE,
        nominal=ft(3, Fraction(79, 8)), reference=Datum.FIELD_CARPET),
    dim("dim.apriltag-panel-reef", "REEF tag plate", (S58,), TAG_PANEL["reef"], Measure.BOTTOM_ABOVE,
        nominal=inch(Fraction(55, 8)), reference=Datum.FIELD_CARPET),
    dim("dim.apriltag-panel-barge", "BARGE tag plate", (S58,), TAG_PANEL["barge"], Measure.BOTTOM_ABOVE,
        nominal=ft(5, 9), reference=Datum.FIELD_CARPET),
    # READING (amended, WP4): 5.8 "angled 30° from vertical": ANGLE is from level, so 60 deg.
    dim("dim.apriltag-panel-barge-angle", "BARGE tag plate angle", (S58,), TAG_PANEL["barge"], Measure.ANGLE,
        nominal=Angle(60)),
    *(dim(f"dim.apriltag-panel-{k}-size", f"{k} tag panel", (S58,), TAG_PANEL[k], Measure.WIDTH,
          nominal=inch(Fraction(21, 2))) for k in TAGS))
# READING: 5.8 tag ID numbers (1-22 by place) only say which tag is which; no rule pairs them, so no rows (ledger).
# READING: 5.8 the REEF and BARGE heights ("plates ... are 6⅞ in. above the carpet") are read as the panel's bottom,
# as Figures 5-26 and 5-27 (images) dimension to the bottom of the panel.
S("st.5.8-1", "5.8", "AprilTags are 8⅛ in. (~21 cm) square targets located above CAGES, PROCESSORS, CORAL STATIONS and on REEFS. There are 22 unique markers on the FIELD, positioned as shown in Figure 5-22.",
  "IS", "thing.apriltag", "are", measure="WIDTH", number=num("8 1/8", "8 1/8", "in"), rows=ids(TAG_GROUP, *TAGS.values(), TAG_DIMS[0]))
S("st.5.8-2", "5.8", "All AprilTags are mounted to and centered on a 10½ in. (~27 cm) square polycarbonate panel.", "IS",
  "thing.apriltag-reef-panel", "panel", measure="WIDTH", number=num("10 1/2", "10 1/2", "in"),
  rows=ids(*TAG_PANEL.values(), *TAG_DIMS[6:]))
S("st.5.8-3", "5.8", "CORAL STATION AprilTags (IDs 1, 2, 12, and 13) are mounted to the CORAL STATION. The bottom of each tag’s panel is 4 ft. 5¼ in. (~135 cm) above the carpet and centered on the CORAL STATION.",
  "IS", "thing.apriltag-coral-station-panel", "height", measure="BOTTOM_ABOVE", number=num("53 1/4", "53 1/4", "in"), rows=ids(TAG_DIMS[1]))
S("st.5.8-4", "5.8", "PROCESSOR AprilTag panels (IDs 3 and 16) are 3 ft. 9⅞ in. (~117 cm) above the carpet and centered horizontally above the opening in the PROCESSOR WALL.",
  "IS", "thing.apriltag-processor-panel", "height", measure="BOTTOM_ABOVE", number=num("45 7/8", "45 7/8", "in"), rows=ids(TAG_DIMS[2]))
S("st.5.8-5", "5.8", "REEF AprilTag plates (IDs 6-11 and 17-22) are 6⅞ in. (~17 cm) above the carpet and centered horizontally on each of the faces REEF.",
  "IS", "thing.apriltag-reef-panel", "height", measure="BOTTOM_ABOVE", number=num("6 7/8", "6 7/8", "in"), rows=ids(TAG_DIMS[3]))
S("st.5.8-6", "5.8", "BARGE AprilTag plates (IDs 4, 5, 14, 15) are 5 ft. 9 in. (~178 cm) above the carpet, approximately centered above the middle CAGE, and angled 30° from vertical.",
  "IS", "thing.apriltag-barge-panel", "height", measure="BOTTOM_ABOVE", number=num("69", "69", "in"), rows=ids(*TAG_DIMS[4:6]))
# READING (amended, field geometry): each AprilTag's place, from the welded table of FE-2025 sheet 4 (the drawing
# section 5 refers to), turned into the field frame. The sheet's origin is the corner of the blue Alliance Station
# diamond plate and the scoring-table side border's polycarbonate, on the carpet, +X toward red, +Y toward the REEFS.
# The table is symmetric about X = 345.44 in and Y = 158.50 in (IDs 1 and 12, 2 and 13, 7 and 18 pair across the
# middle; 1 and 2 across the long centre line), so x = 345.44 - X, y = 158.50 - Y, z = Z (in), each to the centre of
# the tag. heading = Z-rotation + 180 deg; the Y-rotation (30 deg for the BARGE tags, which lean back) is a pitch, not
# a Location field. Which element carries each ID is Figure 5-22's (5.8); all are SHARED rows. The AndyMark table
# (sheet 4, "AndyMark Field Differences") differs by up to 2.76 in: not entered.
TAG_TABLE = {1: ("657.37", "25.80", "58.50", 126), 2: ("657.37", "291.20", "58.50", 234),
             3: ("455.15", "317.15", "51.25", 270), 4: ("365.20", "241.64", "73.54", 0),
             5: ("365.20", "75.39", "73.54", 0), 6: ("530.49", "130.17", "12.13", 300),
             7: ("546.87", "158.50", "12.13", 0), 8: ("530.49", "186.83", "12.13", 60),
             9: ("497.77", "186.83", "12.13", 120), 10: ("481.39", "158.50", "12.13", 180),
             11: ("497.77", "130.17", "12.13", 240), 12: ("33.51", "25.80", "58.50", 54),
             13: ("33.51", "291.20", "58.50", 306), 14: ("325.68", "241.64", "73.54", 180),
             15: ("325.68", "75.39", "73.54", 180), 16: ("235.73", "-0.15", "51.25", 90),
             17: ("160.39", "130.17", "12.13", 240), 18: ("144.00", "158.50", "12.13", 180),
             19: ("160.39", "186.83", "12.13", 120), 20: ("193.10", "186.83", "12.13", 60),
             21: ("209.49", "158.50", "12.13", 0), 22: ("193.10", "130.17", "12.13", 300)}
TAG_OF = {**{n: "reef" for n in (*range(6, 12), *range(17, 23))}, 1: "coral-station", 2: "coral-station",
          12: "coral-station", 13: "coral-station", 3: "processor", 16: "processor", 4: "barge", 5: "barge",
          14: "barge", 15: "barge"}
TAG_LOCATIONS = tuple(Location(id=f"loc.apriltag-{n}", label=f"AprilTag ID {n}", sources=(S58, DWG["4"]),
                               of=TAGS[TAG_OF[n]], alliance=NA, copy=n,
                               x=inch(Fraction("345.44") - Fraction(x)), y=inch(Fraction("158.50") - Fraction(y)),
                               z=inch(Fraction(z)), heading=Angle((r + 180 + 179) % 360 - 179))
                      for n, (x, y, z, r) in TAG_TABLE.items())
next(x for x in ST if x["id"] == "st.5.8-1")["rows"].extend(loc.id for loc in TAG_LOCATIONS)
for _loc in TAG_LOCATIONS:
    _x, _y, _z, _r = TAG_TABLE[_loc.copy]
    S(f"st.fe-2025-sheet-4-{_loc.copy}", "FE-2025 sheet 4", f"{_loc.copy} {_x} {_y} {_z} {_r}°", "IS", _loc.of.id,
      "be located", read_from="IMAGE", rows=[_loc.id])
S("st.5.8-7", "5.8", "All markers are from the 36h11 tag family, IDs 1-22. ... Each marker has an identifying text label. If AprilTags experience wear and marking during MATCHES, they are repaired with gaffers tape.",
  "IS", "thing.apriltag", "family and repair (background)", scope="OUT_NOT_A_RULE")

# ---- the robot and its people (glossary, 6.2, section 8 introduction)
S8 = section("8", 75, "A ROBOT is an electromechanical assembly built by the FIRST Robotics Competition team to play the current season’s game and includes all the basic systems required to be an active participant in the game –power, communications, control, BUMPERS, and movement about the FIELD. A BUMPER is a protective assembly designed to attach to the exterior of the ROBOT and constructed as specified in section 8.4 BUMPER Rules.")
ROBOT = thing("thing.robot", "ROBOT", (S8,), ThingKind.ROBOT, Belonging.EACH_ALLIANCE, Count(3), term="ROBOT")
# READING (amended): roles: BUMPERS (term: the glossary prints BUMPER), PERIMETER, and OPERATOR_CONSOLE below.
BUMPERS = part("thing.bumpers", "BUMPERS", (S8,), (ROBOT,), term="BUMPER", roles=(PartRole.BUMPERS,))
PERIMETER = part("thing.robot-perimeter", "ROBOT PERIMETER", (gloss("ROBOT PERIMETER"),), (ROBOT,), Count(1),
                 term="ROBOT PERIMETER", roles=(PartRole.PERIMETER,))
PERIMETER_ZONE = Zone(id="zone.robot-perimeter-projection", label="vertical projection of the ROBOT PERIMETER",
                      sources=(R("G422"), R("R105")), form=ZoneForm.VOLUME, belongs=Belonging.EACH_ROBOT, copies=Count(1),
                      top=UNB, tape=NA, part_of=(ROBOT,), term=Blank.NOT_STATED)
S("st.8-1", "8", "A ROBOT is an electromechanical assembly built by the FIRST Robotics Competition team to play the current season’s game",
  "IS", "thing.robot", "is", rows=ids(ROBOT))
S("st.8-2", "8", "A BUMPER is a protective assembly designed to attach to the exterior of the ROBOT", "IS", "thing.bumpers",
  "is", rows=ids(BUMPERS))
S("st.gloss-perimeter", "Glossary ROBOT PERIMETER", GLOSS["ROBOT PERIMETER"]["quote"], "IS", "thing.robot-perimeter", "is",
  rows=ids(PERIMETER))

T61, T61T = table_source("Table 6-1")
DRIVER = thing("thing.driver", "DRIVER", (S62, T61), ThingKind.PERSON, Belonging.EACH_TEAM, term="DRIVER")
HP = thing("thing.human-player", "HUMAN PLAYER", (S62, T61), ThingKind.PERSON, Belonging.EACH_TEAM, term="HUMAN PLAYER")
COACH = thing("thing.coach", "COACH", (T61,), ThingKind.PERSON, Belonging.EACH_TEAM, Count(1))
TECH = thing("thing.technician", "TECHNICIAN", (T61,), ThingKind.PERSON, Belonging.EACH_TEAM, Count(1))
DRIVE_TEAM = thing("thing.drive-team", "DRIVE TEAM", (S62,), ThingKind.GROUPING, Belonging.EACH_TEAM, NA, (),
                   members=(DRIVER, HP, COACH, TECH))
STUDENT_ROLES = thing("thing.drivers-and-human-players", "DRIVERS and HUMAN PLAYERS", (T61,), ThingKind.GROUPING,
                      Belonging.EACH_TEAM, NA, (), members=(DRIVER, HP))
FIELD_STAFF = thing("thing.field-staff", "FIELD STAFF", (gloss("FIELD STAFF"),), ThingKind.PERSON, Belonging.SHARED,
                    term="FIELD STAFF")
OC = thing("thing.operator-console", "OPERATOR CONSOLE", (gloss("OPERATOR CONSOLE"),), ThingKind.TEAM_EQUIPMENT,
           Belonging.EACH_TEAM, Count(1), term="OPERATOR CONSOLE", roles=(PartRole.OPERATOR_CONSOLE,))
DT_LIMITS = (
    limit("limit.table-6-1-coach", "COACH per DRIVE TEAM", (T61,), COACH, Measure.COUNT, most=Count(1), per=(Per.EACH_TEAM,),
          when=(Stage.MATCH_START,), judged=Judge.OFFICIALS),
    limit("limit.table-6-1-technician", "TECHNICIAN per DRIVE TEAM", (T61,), TECH, Measure.COUNT, most=Count(1),
          per=(Per.EACH_TEAM,), when=(Stage.MATCH_START,), judged=Judge.OFFICIALS),
    limit("limit.table-6-1-drivers-hps", "DRIVERS and HUMAN PLAYERS per DRIVE TEAM", (T61,), STUDENT_ROLES, Measure.COUNT,
          most=Count(3), per=(Per.EACH_TEAM,), when=(Stage.MATCH_START,), judged=Judge.OFFICIALS),
    limit("limit.6.2-drive-team", "DRIVE TEAM up to 5 people", (S62,), DRIVE_TEAM, Measure.COUNT, most=Count(5),
          per=(Per.EACH_TEAM,), when=(Stage.MATCH_START,), judged=Judge.OFFICIALS))
for _n, _r in enumerate(T61T["rows"][1:], 1):
    _role = _r["values"][0]
    _rows = {"COACH": ids(COACH, DT_LIMITS[0]), "TECHNICIAN": ids(TECH, DT_LIMITS[1]),
             "DRIVER": ids(DRIVER, STUDENT_ROLES, DT_LIMITS[2]), "HUMAN PLAYER": ids(HP)}[_role]
    S(f"st.table-6-1-{_n}", "Table 6-1", _r["quote"], "MUST", _rows[-1] if _role != "HUMAN PLAYER" else "thing.drivers-and-human-players",
      "at most per DRIVE TEAM", measure="COUNT" if _role != "HUMAN PLAYER" else "",
      number=num(None, _r["values"][2], "items") if _role != "HUMAN PLAYER" else None, when=["MATCH_START"], rows=_rows)
S("st.table-6-1-criteria", "Table 6-1", "any team member, must wear “COACH” button", "IS", "thing.coach",
  "button and STUDENT criteria (who may fill a role)", scope="OUT_EVENT")
S("st.6.2-2", "6.2", "There are 4 specific roles on a DRIVE TEAM which ALLIANCES can use to assist ROBOTS with REEFSCAPE, and no more than 1 member of the DRIVE TEAM may be a non-STUDENT.",
  "IS", "thing.drive-team", "roles; non-STUDENT (who may fill a role)", scope="OUT_EVENT")
S("st.6.2-3", "6.2", "A DRIVE TEAM is a set of up to 5 people", "MUST", "thing.drive-team", "at most", measure="COUNT",
  number=num(None, "5", "items"), when=["MATCH_START"], rows=ids(DT_LIMITS[3], DRIVE_TEAM))
S("st.6.2-4", "6.2", "A STUDENT is a person who has not completed high-school ... The TECHNICIAN provides teams with a technical resource for pre-MATCH setup ... Per Table 6-1, each team is allotted up to 3 STUDENTS who may be assigned as DRIVERS or HUMAN PLAYERS. If multiple teams on an ALLIANCE do not have 3 STUDENTS at the event to act in these roles, 1 of the ALLIANCE’S teams may substitute a STUDENT TECHNICIAN as a HUMAN PLAYER for that MATCH only.",
  "IS", "thing.technician", "who may fill a role", scope="OUT_EVENT")
S("st.gloss-field-staff", "Glossary FIELD STAFF", GLOSS["FIELD STAFF"]["quote"], "IS", "thing.field-staff", "is", rows=ids(FIELD_STAFF))
S("st.gloss-operator-console", "Glossary OPERATOR CONSOLE", GLOSS["OPERATOR CONSOLE"]["quote"], "IS", "thing.operator-console",
  "is", rows=ids(OC))
S("st.gloss-scoring-element", "Glossary SCORING ELEMENT", GLOSS["SCORING ELEMENT"]["quote"], "IS", "thing.scoring-element",
  "is", rows=ids(SCORING_ELEMENT))

# ---- staging (6.3.4) and how pieces move (5.5, 6.8)
S6341 = section("6.3.4.1", 45, "126 CORAL are staged for each MATCH as follows (reference Figure 6-2):")
S6342 = section("6.3.4.2", 45, "18 ALGAE are staged for each MATCH as follows (reference Figure 6-2):")
CORAL_ALL = Supply(id="supply.coral", label="CORAL staged for each MATCH", sources=(S6341,), piece=CORAL, at=FIELD,
                   whose=Belonging.SHARED, least=Count(126), most=Count(126), chosen=Choice.FIXED, share_of=())
CORAL_ON_MARK = Supply(id="supply.coral-on-marks", label="1 CORAL on each CORAL MARK", sources=(S6341,), piece=CORAL,
                       at=own(CORAL_MARK), whose=Belonging.EACH_ALLIANCE, least=Count(3), most=Count(3),
                       chosen=Choice.FIXED, share_of=(CORAL_ALL,))
CORAL_PRELOAD = Supply(id="supply.coral-preload", label="1 CORAL may be preloaded in each ROBOT", sources=(S6341,),
                       piece=CORAL, at=own(ROBOT), whose=Belonging.EACH_ROBOT, least=Count(0), most=Count(1),
                       chosen=Choice.TEAMS_CHOOSE, share_of=(CORAL_ALL,))
CORAL_BEHIND_CS = Supply(id="supply.coral-behind-coral-stations", label="remaining CORAL behind the CORAL STATIONS",
                         sources=(S6341,), piece=CORAL, at=own(CORAL_STATION), whose=Belonging.EACH_ALLIANCE,
                         least=Count(57), most=Count(60), chosen=Choice.TEAMS_CHOOSE, share_of=(CORAL_ALL,))
ALGAE_ALL = Supply(id="supply.algae", label="ALGAE staged for each MATCH", sources=(S6342,), piece=ALGAE, at=FIELD,
                   whose=Belonging.SHARED, least=Count(18), most=Count(18), chosen=Choice.FIXED, share_of=())
ALGAE_ON_REEF = Supply(id="supply.algae-on-reef", label="6 ALGAE on pairs of BRANCHES", sources=(S6342,), piece=ALGAE,
                       at=own(REEF), whose=Belonging.EACH_ALLIANCE, least=Count(6), most=Count(6), chosen=Choice.FIXED,
                       share_of=(ALGAE_ALL,))
ALGAE_ON_MARK_CORAL = Supply(id="supply.algae-on-mark-coral", label="1 ALGAE on top of each CORAL on a CORAL MARK",
                             sources=(S6342,), piece=ALGAE, at=own(CORAL_MARK), whose=Belonging.EACH_ALLIANCE,
                             least=Count(3), most=Count(3), chosen=Choice.FIXED, share_of=(ALGAE_ALL,))
# READING: 6.3.4 "6 total" on 6 CORAL MARKS, 3 per ALLIANCE as Figure 6-2 (image) prints "3 of each per ALLIANCE".
S("st.6.3.4.1-1", "6.3.4.1", "126 CORAL are staged for each MATCH as follows (reference Figure 6-2):", "IS", "supply.coral",
  "staged", measure="COUNT", number=num("126", "126", "items"), rows=ids(CORAL_ALL))
S("st.6.3.4.1-a-1", "6.3.4.1", "1 CORAL is staged on each CORAL MARK (6 total, CORAL are staged such that each CORAL covers the opposite ends of each CORAL MARK),",
  "IS", "supply.coral-on-marks", "staged", item="A", measure="COUNT", number=num("3", "3", "items"), rows=ids(CORAL_ON_MARK))
S("st.6.3.4.1-b-1", "6.3.4.1", "1 CORAL may be preloaded in each ROBOT by the ROBOT’S DRIVE TEAM, such that the CORAL is fully supported by the ROBOT (up to 6 total, a CORAL not pre-loaded in a ROBOT is staged with CORAL in the corresponding ALLIANCE AREA), and",
  "MAY", "supply.coral-preload", "preload", item="B", measure="COUNT", number=num("0", "1", "items"),
  object=["route.coral-through-coral-station-human-player", "route.coral-through-coral-station-driver"], rows=ids(CORAL_PRELOAD))
S("st.6.3.4.1-c-1", "6.3.4.1", "remaining CORAL are split evenly behind each CORAL STATION (57 to 60 per ALLIANCE, depending on how many are preloaded in ROBOTS).",
  "IS", "supply.coral-behind-coral-stations", "staged", item="C", measure="COUNT", number=num("57", "60", "items"),
  rows=ids(CORAL_BEHIND_CS))
S("st.6.3.4.2-1", "6.3.4.2", "18 ALGAE are staged for each MATCH as follows (reference Figure 6-2):", "IS", "supply.algae",
  "staged", measure="COUNT", number=num("18", "18", "items"), rows=ids(ALGAE_ALL))
S("st.6.3.4.2-a-1", "6.3.4.2", "6 ALGAE are staged on pairs of BRANCHES as shown in Figure 6-3 (12 total) such that they are placed lightly onto the REEF, and",
  "IS", "supply.algae-on-reef", "staged", item="A", measure="COUNT", number=num("6", "6", "items"), rows=ids(ALGAE_ON_REEF))
S("st.6.3.4.2-b-1", "6.3.4.2", "1 ALGAE is placed on top of each CORAL staged on a CORAL MARK (6 total).", "IS",
  "supply.algae-on-mark-coral", "staged", item="B", measure="COUNT", number=num("3", "3", "items"), rows=ids(ALGAE_ON_MARK_CORAL))
S("st.6.3.4.2-2", "6.3.4.2", "Staged ALGAE will not contact CORAL placed on L4.", "IS", "supply.algae-on-reef",
  "staging detail (field staff)", scope="OUT_NOT_A_RULE")

S68B = section("6.8 (logistics)", 54, "SCORING ELEMENTS that leave the FIELD, other than via the PROCESSOR, are placed back into the FIELD approximately at the point of exit by FIELD STAFF (REFEREES, FTAs, or other staff working around the FIELD) at the earliest safe opportunity. ALGAE that leaves the PROCESSOR AREA may be returned to the PROCESSOR AREA or the FIELD.")
VIA_PROCESSOR = state("ach.algae-through-processor", "ALGAE that passed through a PROCESSOR", (S55, S68B), Actor.PIECE,
                      involves=(ALGAE,), judged=Judge.FIELD_SYSTEM)
LEFT_FIELD = state("ach.scoring-element-left-field", "SCORING ELEMENT that left the FIELD other than via the PROCESSOR",
                   (S68B, R("G407")), Actor.PIECE, involves=(SCORING_ELEMENT,), nature=Nature.EVENT, conditions=(
                       inzone(A, SCORING_ELEMENT, ZoneTest.ENTIRELY_IN, OUTSIDE), ins(VIA_PROCESSOR, False)))
ALGAE_LEFT_PA = state("ach.algae-left-processor-area", "ALGAE that left the PROCESSOR AREA", (S68B,), Actor.PIECE,
                      involves=(ALGAE,), nature=Nature.EVENT, conditions=(
                          inzone(A, ALGAE, ZoneTest.NOT_IN, anyc(PROC_AREA)),))
ROUTE_PROC = Route(id="route.processor-to-opponent-area", label="ALGAE through the PROCESSOR into the opponent's PROCESSOR AREA",
                   sources=(S55,), pieces=(ALGAE,), from_place=own(PROCESSOR), to_place=opp(PROC_AREA),
                   through=(own(PROC_OPENING),), moved_by=PROCESSOR, during=PLAY, takes=NS)
ROUTE_BACK = Route(id="route.staff-return-to-field", label="placed back into the FIELD at the point of exit",
                   sources=(S68B,), pieces=(LEFT_FIELD,), from_place=OUTSIDE, to_place=FIELD, through=(),
                   moved_by=FIELD_STAFF, during=PLAY, takes=NS)
ROUTE_PA_BACK = tuple(Route(id=f"route.staff-return-algae-{n}", label=f"ALGAE returned to the {n}", sources=(S68B,),
                            pieces=(ALGAE_LEFT_PA,), from_place=OUTSIDE, to_place=to, through=(), moved_by=FIELD_STAFF,
                            during=PLAY, takes=NS)
                      for n, to in (("processor-area", own(PROC_AREA)), ("field", FIELD)))
S("st.5.5-3", "5.5", "Once an ALGAE passes through the PROCESSOR, it rolls past a scoring sensor array and into the opponent’s PROCESSOR AREA.",
  "IS", "route.processor-to-opponent-area", "rolls", rows=ids(ROUTE_PROC, VIA_PROCESSOR))
S("st.6.8b-1", "6.8 (logistics)", "SCORING ELEMENTS that leave the FIELD, other than via the PROCESSOR, are placed back into the FIELD approximately at the point of exit by FIELD STAFF",
  "IS", "route.staff-return-to-field", "placed back", rows=ids(ROUTE_BACK, LEFT_FIELD))
S("st.6.8b-2", "6.8 (logistics)", "ALGAE that leaves the PROCESSOR AREA may be returned to the PROCESSOR AREA or the FIELD.", "IS",
  "route.staff-return-algae-processor-area", "returned", rows=ids(*ROUTE_PA_BACK, ALGAE_LEFT_PA))

# ================================================================ Pass 6: states and scoring
LAST20 = Period(id="period.last-20", label="last 20 seconds", sources=(R("G428"), S54), kind=PeriodKind.WINDOW,
                start=Instant(133), end=Instant(153), control=NA)
S("st.g428-window", "G428", "during the last 20 seconds", "IS", "period.last-20", "window", measure="DURATION",
  number=num("20", "20", "s"), rows=ids(LAST20))
S65 = section("6.5", 47, "All scores are assessed and updated throughout the MATCH, except as follows: ... assessment of CORAL scored on the REEF and ALGAE scored in the PROCESSOR or NET continues for up to 3 seconds after the ARENA timer displays 0:00 following AUTO. ... assessment of CORAL scored on the REEF and ALGAE scored in the PROCESSOR or NET continues for up to 3 seconds after the ARENA timer displays 0:00 following TELEOP. ... assessment of CAGE points is made 3 seconds after the ARENA timer displays 0:00 following TELEOP, or when all ROBOTS have come to rest following the conclusion of the MATCH, whichever happens first.")
S651 = section("6.5.1", 47, "A CORAL is scored in the trough (L1) of the REEF if it is not in contact with a ROBOT on that ALLIANCE, not scored on any other level of the REEF, and ... contacting the trough, or ... directly supported (either fully or partially) by a CORAL in contact with the trough. ... A CORAL is scored on L2-L4 BRANCH if the BRANCH is inside the volume of the CORAL and the CORAL is not in contact with a ROBOT on that ALLIANCE or an ALGAE. Only 1 CORAL can be scored per BRANCH. An ALGAE is scored in a PROCESSOR once it has passed through the opening of the PROCESSOR and by the sensor array. An ALGAE is scored in a NET if it is above the NET and within the perimeter of the NET, contacting the NET or ALGAE contacting the NET, and not in contact with a ROBOT on that ALLIANCE.")
S652 = section("6.5.2", 48, "To qualify for LEAVE points, a ROBOT must move such that its BUMPERS no longer overlap its ROBOT STARTING LINE at the end of AUTO. To qualify for PARK points, a ROBOT’S BUMPERS must be partially or completely contained in their BARGE ZONE at the end of the MATCH and does not meet the criteria for CAGE points. ... To qualify for CAGE points, a ROBOT must be contacting one and only one of their ALLIANCE’S CAGES (and not touching any ANCHOR), not contacting the carpet, and may additionally contact only the following elements:")
S653 = section("6.5.3", 49, "In Qualification MATCHES, if at least 2 ALGAE are scored in each ALLIANCE’S PROCESSOR, all teams earn 1 Coopertition Point, and the threshold for the CORAL RP decreases as described in Table 6-2.")
S635 = section("6.3.5", 46, "Each team can choose the height of the CAGE closest to their driver station. By default, all CAGES are left in the state from the last match. At the start of each day, all CAGES are set as deep CAGES. If a team would like to alter the CAGE height they must alert the FIELD STAFF during reset. Each team informs FIELD STAFF of their preference for their corresponding CAGE height.")
BOTH = (MatchLevel.QUALIFICATION, MatchLevel.PLAYOFF)
QUAL = (MatchLevel.QUALIFICATION,)
AUTO_HOLD = CheckedAt(at=Instant(156), reached_by=Instant(18))
END_HOLD = CheckedAt(at=Instant(156), reached_by=NA)
S("st.6.5-a-1", "6.5", "assessment of CORAL scored on the REEF and ALGAE scored in the PROCESSOR or NET continues for up to 3 seconds after the ARENA timer displays 0:00 following AUTO.",
  "IS", "award.coral-l1-auto", "assessed until", item="A", measure="GRACE", number=num(None, "3", "s"),
  rows=["award.coral-l1-auto", "award.coral-l2-auto", "award.coral-l3-auto", "award.coral-l4-auto",
        "award.processor-auto", "award.net-auto"])
S("st.6.5-b-1", "6.5", "assessment of CORAL scored on the REEF and ALGAE scored in the PROCESSOR or NET continues for up to 3 seconds after the ARENA timer displays 0:00 following TELEOP.",
  "IS", "award.coral-l1-teleop", "assessed until", item="B", measure="GRACE", number=num(None, "3", "s"),
  rows=["award.coral-l1-teleop", "award.coral-l2-teleop", "award.coral-l3-teleop", "award.coral-l4-teleop",
        "award.processor-teleop", "award.net-teleop"])
S("st.6.5-c-1", "6.5", "assessment of CAGE points is made 3 seconds after the ARENA timer displays 0:00 following TELEOP, or when all ROBOTS have come to rest following the conclusion of the MATCH, whichever happens first.",
  "IS", "award.deep-cage", "assessed at", item="C", rows=["award.shallow-cage", "award.deep-cage"])
S("st.6.5-1", "6.5", "ALLIANCES are rewarded for accomplishing various actions throughout a MATCH ... Rewards are granted either via MATCH points, Coopertition points, or Ranking Points ... LEAVING the ROBOT STARTING LINE, CORAL scoring, ALGAE scoring in the NET, PARKING and CAGE points are all evaluated and scored by human volunteers.",
  "IS", "doc.manual", "background", scope="OUT_NOT_A_RULE")

# -- 6.5.1 pieces
BRANCH_SPACE = {lv: Zone(id=f"zone.branch-l{lv}-space", label=f"space of an L{lv} BRANCH", sources=(S651,),
                         form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=Count(12), top=NS, tape=NA,
                         part_of=(BRANCH[lv],), term=Blank.NOT_STATED) for lv in (2, 3, 4)}
# READING: 6.5.1 "the BRANCH is inside the volume of the CORAL": the CORAL partly in the BRANCH's own space
# (`patterns inside`: an element inside a piece).
CORAL_ON_BRANCH = {lv: state(f"ach.coral-scored-l{lv}", f"CORAL scored on an L{lv} BRANCH", (S651,), Actor.PIECE,
                             involves=(CORAL,), conditions=(
                                 inzone(A, CORAL, ZoneTest.PARTLY_IN, own(BRANCH_SPACE[lv])),
                                 touch(A, CORAL, (own(ROBOT), ALGAE), touching=False))) for lv in (2, 3, 4)}
CORAL_TOUCHING_TROUGH = state("ach.coral-touching-trough", "CORAL in contact with the trough", (S651,), Actor.PIECE,
                              involves=(CORAL,), conditions=(touch(A, CORAL, (own(TROUGH),)),))
# The trough's own cases first (A contacting, B supported by a CORAL contacting it), as a union both the scoring
# state and G409's exception ("pushing scored CORAL on level 1") name, so the cases are written once.
CORAL_ON_TROUGH = state("ach.coral-on-trough", "CORAL on the trough (criteria A or B)", (S651,), Actor.PIECE,
                        involves=(CORAL,), conditions=(AnyOf(cases=(
                            touch(A, CORAL, (own(TROUGH),)),
                            touch(A, CORAL, (CORAL_TOUCHING_TROUGH,), support=Support.SOME))),))
CORAL_L1 = state("ach.coral-scored-l1", "CORAL scored in the trough (L1)", (S651,), Actor.PIECE, involves=(CORAL,),
                 conditions=(touch(A, CORAL, (own(ROBOT),), touching=False),
                             *(ins(CORAL_ON_BRANCH[lv], False) for lv in (2, 3, 4)),
                             ins(CORAL_ON_TROUGH)))
CORAL_SCORED = {1: CORAL_L1, **CORAL_ON_BRANCH}
BRANCH_HOLDING = {lv: state(f"ach.branch-l{lv}-holding-coral", f"L{lv} BRANCH holding a scored CORAL", (S651,),
                            Actor.ELEMENT, involves=(BRANCH[lv], CORAL_ON_BRANCH[lv])) for lv in (2, 3, 4)}
SCORED = {1: state("ach.alliance-coral-l1", "CORAL scored in the trough (L1)", (S651, T62), Actor.ALLIANCE,
                   involves=(CORAL_L1, own(TROUGH)), term="CORAL scored in trough (L1)")}
for _lv in (2, 3, 4):
    SCORED[_lv] = state(f"ach.alliance-coral-l{_lv}", f"CORAL scored on L{_lv} BRANCH", (S651, T62), Actor.ALLIANCE,
                        term=f"CORAL scored on L{_lv} BRANCH",
                        conditions=(Measured(subject=BRANCH_HOLDING[_lv], measure=Measure.COUNT, basis=Basis.MEASURED,
                                             per=(Per.EACH_ALLIANCE, BRANCH[_lv]), least=Count(1), most=UNB,
                                             edges=Edges.ALLOWED),))
ALGAE_TOUCHING_NET = state("ach.algae-touching-net", "ALGAE contacting the NET", (S651,), Actor.PIECE, involves=(ALGAE,),
                           conditions=(touch(A, ALGAE, (own(NET),)),))
ALGAE_IN_NET = state("ach.algae-scored-in-net", "ALGAE scored in a NET", (S651,), Actor.PIECE, involves=(ALGAE,),
                     conditions=(inzone(A, ALGAE, ZoneTest.ENTIRELY_IN, own(ABOVE_NET)),
                                 AnyOf(cases=(touch(A, ALGAE, (own(NET),)), touch(A, ALGAE, (ALGAE_TOUCHING_NET,)))),
                                 touch(A, ALGAE, (own(ROBOT),), touching=False)))
NET_SCORED = state("ach.alliance-algae-net", "ALGAE scored in NET", (S651, T62), Actor.ALLIANCE,
                   involves=(ALGAE_IN_NET, own(NET)), term="scored in NET")
IN_PROCESSOR = state("ach.algae-in-processor", "ALGAE scored in PROCESSOR", (S651, T62), Actor.ALLIANCE,
                     involves=(ALGAE, own(PROCESSOR)), judged=Judge.FIELD_SYSTEM, nature=Nature.EVENT,
                     term="scored in PROCESSOR")
S("st.6.5.1-1", "6.5.1", "A CORAL is scored in the trough (L1) of the REEF if it is not in contact with a ROBOT on that ALLIANCE, not scored on any other level of the REEF, and",
  "IS", "ach.coral-scored-l1", "scored in the trough", object=["thing.robot:OWN", "ach.coral-scored-l2", "ach.coral-scored-l3", "ach.coral-scored-l4"],
  conditions=[("CONTACT", "not in contact with a ROBOT on that ALLIANCE"), ("STATE", "not scored on any other level of the REEF"),
              ("CONTACT", "contacting the trough", "A"), ("SUPPORT", "directly supported (either fully or partially) by a CORAL in contact with the trough", "B")],
  holds="WHILE", rows=ids(CORAL_L1, CORAL_ON_TROUGH, CORAL_TOUCHING_TROUGH, SCORED[1]))
S("st.6.5.1-a-1", "6.5.1", "contacting the trough, or", "IS", "ach.coral-scored-l1", "contacting", item="A",
  object=["thing.trough:OWN"], conditions=[("CONTACT", "contacting the trough", "A")], holds="WHILE", rows=ids(CORAL_ON_TROUGH))
S("st.6.5.1-b-1", "6.5.1", "directly supported (either fully or partially) by a CORAL in contact with the trough.", "IS",
  "ach.coral-scored-l1", "supported", item="B", object=["ach.coral-touching-trough"],
  conditions=[("SUPPORT", "directly supported (either fully or partially) by a CORAL in contact with the trough", "B")],
  holds="WHILE", rows=ids(CORAL_ON_TROUGH, CORAL_TOUCHING_TROUGH))
S("st.6.5.1-2", "6.5.1", "A CORAL is scored on L2-L4 BRANCH if the BRANCH is inside the volume of the CORAL and the CORAL is not in contact with a ROBOT on that ALLIANCE or an ALGAE.",
  "IS", "ach.coral-scored-l2", "scored on a BRANCH", object=["thing.robot:OWN", "piece.algae"],
  conditions=[("PLACE", "the BRANCH is inside the volume of the CORAL"), ("CONTACT", "not in contact with a ROBOT on that ALLIANCE or an ALGAE")],
  holds="WHILE", rows=ids(*BRANCH_SPACE.values(), *CORAL_ON_BRANCH.values()))
S("st.6.5.1-3", "6.5.1", "Only 1 CORAL can be scored per BRANCH.", "IS", "ach.alliance-coral-l2", "one per BRANCH",
  measure="COUNT", number=num("1", None, "items"), object=["thing.branch"], conditions=[("AMOUNT", "per BRANCH")],
  rows=[*ids(*BRANCH_HOLDING.values(), SCORED[2], SCORED[3], SCORED[4]), "cap.coral-l2-each-branch",
        "cap.coral-l3-each-branch", "cap.coral-l4-each-branch"])
S("st.6.5.1-4", "6.5.1", "An ALGAE is scored in a PROCESSOR once it has passed through the opening of the PROCESSOR and by the sensor array.",
  "IS", "ach.algae-in-processor", "scored", object=["thing.processor:OWN", "thing.processor-opening:OWN"], rows=ids(IN_PROCESSOR))
S("st.6.5.1-5", "6.5.1", "An ALGAE is scored in a NET if it is above the NET and within the perimeter of the NET, contacting the NET or ALGAE contacting the NET, and not in contact with a ROBOT on that ALLIANCE.",
  "IS", "ach.algae-scored-in-net", "scored",
  conditions=[("PLACE", "above the NET and within the perimeter of the NET"), ("CONTACT", "contacting the NET", "A"),
              ("CONTACT", "ALGAE contacting the NET", "B"), ("CONTACT", "not in contact with a ROBOT on that ALLIANCE")],
  holds="WHILE", object=["zone.above-net:OWN"], rows=ids(ALGAE_TOUCHING_NET, ALGAE_IN_NET, NET_SCORED))
S("st.6.5.1-6", "6.5.1", "If a CORAL scored in AUTO gets removed from a BRANCH during TELEOP, the AUTO points are removed but the CORAL will still count towards the AUTO RP. If a CORAL is scored in that location again, the AUTO points associated with the original scored CORAL is restored.",
  "IS", "ach.coral-scored-in-auto", "still counts toward the AUTO RP", conditions=[("TIME", "scored in AUTO")],
  holds="FIXED_AT", rows=["ach.coral-scored-in-auto"])
S("st.6.5.1-7", "6.5.1", "CORAL scored in the trough is not tracked by specific location, if a CORAL is removed from the trough after AUTO, the points removed will correspond to the lowest scoring CORAL (i.e. TELEOP CORAL removed first); if CORAL is re-scored in the trough, points will be re-added in the reverse order (i.e. AUTO CORAL re-added first).",
  "IS", "award.coral-l1-auto", "credit period of trough CORAL (the match log's to apply)", rows=["award.coral-l1-auto", "award.coral-l1-teleop"])
S("st.6.5.1-8", "6.5.1", "Figure 6-5 includes examples of CORAL on the REEF at the conclusion of a MATCH. ... CORAL A, C, F, and H are scored because they meet criteria A. ... CORAL B and G are scored because they meet criteria B. ... CORAL D and E do not meet any criteria for trough scoring.",
  "IS", "ach.coral-scored-l1", "examples (Pass 9 scenarios)", holds="WHILE", rows=ids(CORAL_L1))

# -- 6.5.2 robots
LEAVE = state("ach.leave", "LEAVE", (S652, T62), Actor.ROBOT,
              conditions=(inzone(A, BUMPERS, ZoneTest.NOT_IN, own(START_LINE)),), decided_at=Instant(15), term="LEAVE")
# The LEAVE award and the AUTO RP both use the same BUMPERS assessment at the end of AUTO.
# READING (amended, WP4): the manual names the settings only in ordinary words ("shallow CAGE", "deep CAGE"): term
# not stated.
CAGE_SHALLOW, CAGE_DEEP = (state(f"ach.cage-{n}", f"CAGE set {n}", (S635, S541), Actor.ELEMENT, involves=(CAGE,),
                                 decided_at=Instant(0), term=Blank.NOT_STATED) for n in ("shallow", "deep"))
CAGE_DIMS = (dim("dim.cage-shallow-bottom", "bottom of a shallow CAGE", (S541,), CAGE_SHALLOW, Measure.BOTTOM_ABOVE,
                 nominal=ft(2, Fraction(49, 8)), reference=Datum.FIELD_CARPET),
             dim("dim.cage-deep-bottom", "bottom of a deep CAGE", (S541,), CAGE_DEEP, Measure.BOTTOM_ABOVE,
                 nominal=inch(Fraction(25, 8)), reference=Datum.FIELD_CARPET),
             # READING (amended, WP4): 5.4.1 "Deep CAGES are suspended using chain that is 19 links": COUNT 19 of the
             # links of each chain, not 19 chains.
             dim("dim.deep-cage-chain-links", "deep CAGE chain links", (S541,), CHAIN_LINK, Measure.COUNT,
                 nominal=Count(19)))
S("st.5.4.1-2", "5.4.1", "CAGES are suspended from the truss structure in specific locations as shown in Figure 5-9 and hang at shallow or deep positions according to the corresponding team’s selection (see section 6.3.5 CAGES for details) such that the bottom of the cage is 2 ft. 6-1/8 in. (~77 cm) and 3-1/8 in. (~79 mm) from the carpet respectively. Deep CAGES are suspended using chain that is 19 links of ¼-in. Grade 43 zinc plated chain.",
  "IS", "ach.cage-shallow", "bottom above the carpet", measure="BOTTOM_ABOVE", number=num("30 1/8", "30 1/8", "in"),
  rows=ids(CAGE_BOTTOM, CHAIN, CHAIN_LINK, *CAGE_DIMS))
S("st.6.3.5-1", "6.3.5", "Each team can choose the height of the CAGE closest to their driver station.", "IS", "ach.cage-shallow",
  "chosen setting", object=["thing.cage:OWN"], conditions=[("TIME", "set before the MATCH")], holds="FIXED_AT",
  rows=ids(CAGE_SHALLOW, CAGE_DEEP))
S("st.6.3.5-2", "6.3.5", "By default, all CAGES are left in the state from the last match. At the start of each day, all CAGES are set as deep CAGES. If a team would like to alter the CAGE height they must alert the FIELD STAFF during reset.",
  "IS", "ach.cage-deep", "default setting (event procedure)", scope="OUT_EVENT")
# READING: 6.3.5 which CAGE is each team's (Figure 6-4 pairs DRIVER STATIONS and CAGES) changes no value: the points
# depend on the setting of the CAGE the ROBOT is on, whoever chose it; so the setting is an element state of the
# CAGE (any CAGE of the alliance) and the pairing stays in the quote.
TOUCHING_CAGE = state("ach.robot-touching-own-cage", "ROBOT contacting a CAGE of its ALLIANCE", (S652,), Actor.ROBOT,
                      conditions=(touch(A, ROBOT, (own(CAGE),)),))
G428_VICTIM = state("ach.g428-contacted-on-cage", "partner contacted by an opponent in violation of G428",
                    (S652, R("G428")), Actor.ROBOT, ever_in=(LAST20,), conditions=(
                        touch(A, ROBOT, (own(CAGE),)), touch(A, ROBOT, (opp(ROBOT),), via=(CORAL, ALGAE))))
# READING (amended): term NOT_STATED: the scoring answers name this state (a state an award's achievement needs);
# 6.5.2 states its criteria in ordinary words; CAGE is the structure's term.
ON_CAGE = state("ach.on-cage", "qualified for CAGE points", (S652,), Actor.ROBOT, term=Blank.NOT_STATED, conditions=(
    Measured(subject=TOUCHING_CAGE, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Count(1),
             most=Count(1), edges=Edges.ALLOWED),
    touch(A, ROBOT, (anyc(ANCHOR),), touching=False),
    touch(A, ROBOT, (CARPET,), touching=False),
    touch(A, ROBOT, (), excludes=(own(CAGE), CORAL, ALGAE, ThisState(side=Side.ANY), own(G428_VICTIM), opp(ROBOT)),
          touching=False)))
ON_SHALLOW, ON_DEEP = (state(f"ach.on-{n}-cage", f"off-the-ground via {n} CAGE", (S652, T62), Actor.ROBOT,
                             term=f"off-the-ground via {n} CAGE",
                             conditions=(ins(ON_CAGE), touch(A, ROBOT, (own(st),))))
                       for n, st in (("shallow", CAGE_SHALLOW), ("deep", CAGE_DEEP)))
PARK = state("ach.park", "PARK in the BARGE ZONE", (S652, T62), Actor.ROBOT, conditions=(
    inzone(A, BUMPERS, ZoneTest.PARTLY_IN, own(BARGE_ZONE)), ins(ON_CAGE, False)), term="PARK")
S("st.6.5.2-1", "6.5.2", "To qualify for LEAVE points, a ROBOT must move such that its BUMPERS no longer overlap its ROBOT STARTING LINE at the end of AUTO.",
  "IS", "ach.leave", "leave", object=["zone.robot-starting-line:OWN", "thing.bumpers"],
  conditions=[("PLACE", "its BUMPERS no longer overlap its ROBOT STARTING LINE"), ("TIME", "at the end of AUTO")],
  holds="FIXED_AT", rows=ids(LEAVE))
S("st.6.5.2-2", "6.5.2", "To qualify for PARK points, a ROBOT’S BUMPERS must be partially or completely contained in their BARGE ZONE at the end of the MATCH and does not meet the criteria for CAGE points.",
  "IS", "ach.park", "park", object=["zone.barge-zone:OWN", "ach.on-cage"],
  conditions=[("PLACE", "BUMPERS ... partially or completely contained in their BARGE ZONE"), ("STATE", "does not meet the criteria for CAGE points")],
  holds="WHILE", rows=ids(PARK))
S("st.6.5.2-3", "6.5.2", "To qualify for CAGE points, a ROBOT must be contacting one and only one of their ALLIANCE’S CAGES (and not touching any ANCHOR), not contacting the carpet, and may additionally contact only the following elements:",
  "IS", "ach.on-cage", "qualify for CAGE points", object=["thing.cage:OWN", "thing.anchor:ANY", "thing.carpet"],
  conditions=[("AMOUNT", "contacting one and only one of their ALLIANCE’S CAGES"), ("CONTACT", "not touching any ANCHOR"),
              ("CONTACT", "not contacting the carpet"), ("CONTACT", "may additionally contact only the following elements")],
  holds="WHILE", rows=ids(TOUCHING_CAGE, ON_CAGE))
for _it, _q, _obj, _rows in (("A", "SCORING ELEMENTS,", ["piece.coral", "piece.algae"], ids(ON_CAGE)),
                             ("B", "another ROBOT qualified for CAGE points,", ["ach.on-cage:ANY"], ids(ON_CAGE)),
                             ("C", "a partner ROBOT contacted by an opponent in violation of G428, and",
                              ["ach.g428-contacted-on-cage:OWN"], ids(ON_CAGE, G428_VICTIM)),
                             ("D", "an opponent ROBOT.", ["thing.robot:OPPONENT"], ids(ON_CAGE))):
    S(f"st.6.5.2-{_it.lower()}-1", "6.5.2", _q, "IS", "ach.g428-contacted-on-cage" if _it == "C" else "ach.on-cage", "may additionally contact", item=_it, object=_obj,
      conditions=[("CONTACT", _q)] + ([("TIME", "in violation of G428 (last 20 seconds); still counts at the CAGE assessment")] if _it == "C" else []),
      holds="EVER_IN" if _it == "C" else "WHILE", rows=_rows)

# -- awards (Table 6-2), thresholds, coopertition
# READING (amended): term: each award carries its row's own cell of Table 6-2 (the CORAL, ALGAE and BARGE cells span
# several rows, so the second cell; "Coopertition Bonus" and the RPs are cut at their dash). credit_event: CORAL on a
# BRANCH or in the trough and ALGAE in the NET are states kept until the check ("If a CORAL scored in AUTO gets
# removed ... the AUTO points are removed", 6.5.1): REACHED; ALGAE in the PROCESSOR "once it has passed through the
# opening of the PROCESSOR and by the sensor array": SENSED; LEAVE "at the end of AUTO", PARK "at the end of the
# MATCH" and CAGE points (6.5 C) are found at their check: CHECKED.
_CORAL_TERM = {1: "CORAL scored in trough (L1)", 2: "CORAL scored on L2 BRANCH", 3: "CORAL scored on L3 BRANCH",
               4: "CORAL scored on L4 BRANCH"}
AWARDS = {}
for _lv, (_a, _t) in {1: (3, 2), 2: (4, 3), 3: (6, 4), 4: (7, 5)}.items():
    AWARDS[f"coral-l{_lv}-auto"] = Award(id=f"award.coral-l{_lv}-auto", label=f"CORAL L{_lv}, AUTO", sources=(T62, S65, S651),
                                         achievement=SCORED[_lv], value=Points(_a), during=(AUTO,), assessed=AUTO_HOLD,
                                         levels=BOTH, term=_CORAL_TERM[_lv], credit_event=CreditEvent.REACHED)
    AWARDS[f"coral-l{_lv}-teleop"] = Award(id=f"award.coral-l{_lv}-teleop", label=f"CORAL L{_lv}, TELEOP",
                                           sources=(T62, S65, S651), achievement=SCORED[_lv], value=Points(_t),
                                           during=(TELEOP,), assessed=END_HOLD, levels=BOTH, term=_CORAL_TERM[_lv],
                                           credit_event=CreditEvent.REACHED)
# READING (amended): 6.5.1 "Only 1 CORAL can be scored per BRANCH": each level's CORAL points (AUTO and TELEOP) pay at
# most 1 in each copy of that level's BRANCH (12 per ALLIANCE's REEF), for each alliance; a log names the BRANCH.
BRANCH_CAPS = [Cap(id=f"cap.coral-l{_lv}-each-branch", label=f"Only 1 CORAL can be scored per BRANCH, L{_lv}",
                   sources=(S651,), over=(AWARDS[f"coral-l{_lv}-auto"], AWARDS[f"coral-l{_lv}-teleop"]),
                   per=CapScope.EACH_ALLIANCE, most=Count(1), each_copy_of=BRANCH[_lv]) for _lv in (2, 3, 4)]
AWARDS["leave"] = Award(id="award.leave", label="LEAVE", sources=(T62, S652), achievement=LEAVE, value=Points(3),
                        during=(AUTO,), assessed=CheckedAt(at=Instant(15), reached_by=NA), levels=BOTH,
                           term="LEAVE", credit_event=CreditEvent.CHECKED)
AWARDS["processor-auto"] = Award(id="award.processor-auto", label="ALGAE in PROCESSOR, AUTO", sources=(T62, S65),
                                 achievement=IN_PROCESSOR, value=Points(6), during=(AUTO,),
                                 assessed=CountedUntil(until=Instant(18)), levels=BOTH,
                                    term="scored in PROCESSOR", credit_event=CreditEvent.SENSED)
AWARDS["processor-teleop"] = Award(id="award.processor-teleop", label="ALGAE in PROCESSOR, TELEOP", sources=(T62, S65),
                                   achievement=IN_PROCESSOR, value=Points(6), during=(TELEOP,),
                                   assessed=CountedUntil(until=Instant(156)), levels=BOTH,
                                      term="scored in PROCESSOR", credit_event=CreditEvent.SENSED)
AWARDS["net-auto"] = Award(id="award.net-auto", label="ALGAE in NET, AUTO", sources=(T62, S65), achievement=NET_SCORED,
                           value=Points(4), during=(AUTO,), assessed=AUTO_HOLD, levels=BOTH,
                              term="scored in NET", credit_event=CreditEvent.REACHED)
AWARDS["net-teleop"] = Award(id="award.net-teleop", label="ALGAE in NET, TELEOP", sources=(T62, S65),
                             achievement=NET_SCORED, value=Points(4), during=(TELEOP,), assessed=END_HOLD, levels=BOTH,
                                term="scored in NET", credit_event=CreditEvent.REACHED)
AWARDS["park"] = Award(id="award.park", label="PARK in the BARGE ZONE", sources=(T62, S652), achievement=PARK,
                       value=Points(2), during=(TELEOP,), assessed=CheckedAt(at=Instant(153), reached_by=NA), levels=BOTH,
                          term="PARK in the BARGE ZONE", credit_event=CreditEvent.CHECKED)
AWARDS["shallow"] = Award(id="award.shallow-cage", label="off-the-ground via shallow CAGE", sources=(T62, S65),
                          achievement=ON_SHALLOW, value=Points(6), during=(TELEOP,), assessed=END_HOLD, levels=BOTH,
                             term="off-the-ground via shallow CAGE", credit_event=CreditEvent.CHECKED)
AWARDS["deep"] = Award(id="award.deep-cage", label="off-the-ground via deep CAGE", sources=(T62, S65),
                       achievement=ON_DEEP, value=Points(12), during=(TELEOP,), assessed=END_HOLD, levels=BOTH,
                          term="off-the-ground via deep CAGE", credit_event=CreditEvent.CHECKED)
# READING: Table 6-2 a CORAL in the NET of AUTO points is held at the end (6.5: "assessed and updated throughout");
# the AUTO credit needs the state by 18 s (reached_by), the check waits for 156 s because play can undo it.
COOP = Achievement(id="ach.coopertition", label="Coopertition Bonus", sources=(T62, S653), actor=Actor.ALLIANCE,
                   test=CountAtLeast(counts=(IN_PROCESSOR,), at_least=Count(2), whose=Whose.EACH_ALLIANCE),
                      term="Coopertition Bonus")
COOP_AWARD = Award(id="award.coopertition", label="Coopertition Point", sources=(T62, S653), achievement=COOP,
                   value=OtherCredit(1), during=(), assessed=END_HOLD, levels=QUAL,
                      term="Coopertition Bonus", credit_event=Blank.NOT_APPLICABLE)
# READING (amended, WP4): term: the glossary prints BYPASSED as a defined term: "BYPASSED: a state applied to any
# ROBOT which is unable or ineligible to participate in that MATCH, as determined by the FTA, LRI, or Head REFEREE".
BYPASSED = state("ach.bypassed", "BYPASSED", (gloss("BYPASSED"), T62), Actor.ROBOT, decided_at=Instant(0),
                 term="BYPASSED")
# READING (amended, WP4): term not stated: Table 6-2 prints only the whole condition, "AUTO RP - all non-BYPASSED
# ROBOTS LEAVE and at least 1 CORAL scored in AUTO"; a robot that LEAVES and is not BYPASSED has no name of its own.
LEFT_PLAYING = state("ach.leave-not-bypassed", "LEAVE and not BYPASSED", (T62,), Actor.ROBOT,
                     conditions=(ins(LEAVE), ins(BYPASSED, False)), term=Blank.NOT_STATED)
ALL_LEFT = Achievement(id="ach.all-playing-robots-leave", label="all non-BYPASSED ROBOTS LEAVE", sources=(T62,),
                       actor=Actor.ALLIANCE, test=CountAtLeast(counts=(LEFT_PLAYING, BYPASSED), at_least=Count(3),
                                                              whose=Whose.OWN), term=Blank.NOT_STATED)
# READING (amended, WP4): term not stated: "at least 1 CORAL scored in AUTO" (Table 6-2) and "If a CORAL scored in
# AUTO gets removed" (6.5.1) use ordinary words; the manual defines no term for a CORAL scored in AUTO.
CORAL_IN_AUTO = state("ach.coral-scored-in-auto", "CORAL scored in AUTO", (T62, S651), Actor.ALLIANCE,
                      decided_at=Instant(18), conditions=(AnyOf(cases=tuple(ins(SCORED[lv]) for lv in (1, 2, 3, 4))),),
                      term=Blank.NOT_STATED)
AUTO_CORAL_1 = Achievement(id="ach.auto-coral-1", label="at least 1 CORAL scored in AUTO", sources=(T62,),
                           actor=Actor.ALLIANCE, test=CountAtLeast(counts=(CORAL_IN_AUTO,), at_least=Count(1),
                                                                  whose=Whose.OWN), term=Blank.NOT_STATED)
AUTO_RP = Achievement(id="ach.auto-rp", label="AUTO RP", sources=(T62,), actor=Actor.ALLIANCE,
                      test=CountAtLeast(counts=(ALL_LEFT, AUTO_CORAL_1), at_least=Count(2), whose=Whose.OWN),
                         term="AUTO RP")
LEVEL_7 = Achievement(id="ach.coral-level-7", label="7 CORAL scored on a level", sources=(T62,), actor=Actor.ALLIANCE,
                      test=CountAtLeast(counts=tuple(SCORED[lv] for lv in (1, 2, 3, 4)), at_least=Count(7),
                                        whose=Whose.OWN, each=True, instead=(
                                            OtherThreshold(at_least=NS, if_reached=(), events=CHAMPS),)),
                         term=Blank.NOT_STATED)
CORAL_RP = Achievement(id="ach.coral-rp", label="CORAL RP", sources=(T62, S653), actor=Actor.ALLIANCE,
                       test=CountAtLeast(counts=(LEVEL_7,), at_least=Count(4), whose=Whose.OWN, instead=(
                           OtherThreshold(at_least=Count(3), if_reached=(COOP,), events=()),
                           OtherThreshold(at_least=NS, if_reached=(), events=CHAMPS),
                           OtherThreshold(at_least=NS, if_reached=(COOP,), events=CHAMPS))), term="CORAL RP")
BARGE_RP = Achievement(id="ach.barge-rp", label="BARGE RP", sources=(T62,), actor=Actor.ALLIANCE,
                       test=PointsAtLeast(sums=(AWARDS["park"], AWARDS["shallow"], AWARDS["deep"]), at_least=Points(16),
                                          instead=(OtherThreshold(at_least=NS, if_reached=(), events=CHAMPS),)),
                          term="BARGE RP")
WIN = Achievement(id="ach.win", label="Win", sources=(T62,), actor=Actor.ALLIANCE, test=Result.WIN, term="Win")
TIE = Achievement(id="ach.tie", label="Tie", sources=(T62,), actor=Actor.ALLIANCE, test=Result.TIE, term="Tie")
RP_AWARDS = {
    "auto-rp": Award(id="award.auto-rp", label="AUTO RP", sources=(T62,), achievement=AUTO_RP, value=RankingPoints(1),
                     during=(), assessed=CheckedAt(at=Instant(18), reached_by=NA), levels=QUAL,
                        term="AUTO RP", credit_event=Blank.NOT_APPLICABLE),
    "coral-rp": Award(id="award.coral-rp", label="CORAL RP", sources=(T62,), achievement=CORAL_RP,
                      value=RankingPoints(1), during=(), assessed=END_HOLD, levels=QUAL,
                         term="CORAL RP", credit_event=Blank.NOT_APPLICABLE),
    "barge-rp": Award(id="award.barge-rp", label="BARGE RP", sources=(T62,), achievement=BARGE_RP,
                      value=RankingPoints(1), during=(), assessed=END_HOLD, levels=QUAL,
                         term="BARGE RP", credit_event=Blank.NOT_APPLICABLE),
    "win": Award(id="award.win", label="Win", sources=(T62,), achievement=WIN, value=RankingPoints(3), during=(),
                 assessed=END_HOLD, levels=QUAL, term="Win", credit_event=Blank.NOT_APPLICABLE),
    "tie": Award(id="award.tie", label="Tie", sources=(T62,), achievement=TIE, value=RankingPoints(1), during=(),
                 assessed=END_HOLD, levels=QUAL, term="Tie", credit_event=Blank.NOT_APPLICABLE)}
_t62rows = T62T["rows"]
_t62map = {
    "LEAVE": ("EARNS", "ach.leave", num("3", "3", "match points"), ids(AWARDS["leave"])),
    "CORAL scored in trough (L1)": ("EARNS", "ach.alliance-coral-l1", num("3", "3", "match points"), ids(AWARDS["coral-l1-auto"], AWARDS["coral-l1-teleop"])),
    "CORAL scored on L2 BRANCH": ("EARNS", "ach.alliance-coral-l2", num("4", "4", "match points"), ids(AWARDS["coral-l2-auto"], AWARDS["coral-l2-teleop"])),
    "CORAL scored on L3 BRANCH": ("EARNS", "ach.alliance-coral-l3", num("6", "6", "match points"), ids(AWARDS["coral-l3-auto"], AWARDS["coral-l3-teleop"])),
    "CORAL scored on L4 BRANCH": ("EARNS", "ach.alliance-coral-l4", num("7", "7", "match points"), ids(AWARDS["coral-l4-auto"], AWARDS["coral-l4-teleop"])),
    "scored in PROCESSOR": ("EARNS", "ach.algae-in-processor", num("6", "6", "match points"), ids(AWARDS["processor-auto"], AWARDS["processor-teleop"])),
    "scored in NET": ("EARNS", "ach.alliance-algae-net", num("4", "4", "match points"), ids(AWARDS["net-auto"], AWARDS["net-teleop"])),
    "PARK in the BARGE ZONE": ("EARNS", "ach.park", num("2", "2", "match points"), ids(AWARDS["park"])),
    "off-the-ground via shallow CAGE": ("EARNS", "ach.on-shallow-cage", num("6", "6", "match points"), ids(ON_SHALLOW, AWARDS["shallow"])),
    "off-the-ground via deep CAGE": ("EARNS", "ach.on-deep-cage", num("12", "12", "match points"), ids(ON_DEEP, AWARDS["deep"])),
}
for _n, _r in enumerate(_t62rows[2:], 1):
    _key = _r["values"][1]
    if _key in _t62map:
        _mod, _subj, _num, _rows = _t62map[_key]
        S(f"st.table-6-2-{_n}", "Table 6-2", _r["quote"], _mod, _subj, "earns", number=_num, rows=_rows)
    elif _key.startswith("Coopertition"):
        S(f"st.table-6-2-{_n}", "Table 6-2", _r["quote"], "EARNS", "ach.coopertition", "earns",
          number=num("1", "1", "credits"), conditions=[("AMOUNT", "at least 2 ALGAE scored in each PROCESSOR")],
          rows=ids(COOP, COOP_AWARD))
    elif _key.startswith("AUTO RP"):
        S(f"st.table-6-2-{_n}", "Table 6-2", _r["quote"], "EARNS", "ach.auto-rp", "earns",
          number=num("1", "1", "ranking points"),
          conditions=[("AMOUNT", "all non-BYPASSED ROBOTS LEAVE"), ("AMOUNT", "at least 1 CORAL scored in AUTO")],
          rows=ids(BYPASSED, LEFT_PLAYING, ALL_LEFT, CORAL_IN_AUTO, AUTO_CORAL_1, AUTO_RP, RP_AWARDS["auto-rp"]))
    elif _key.startswith("*CORAL RP"):
        S(f"st.table-6-2-{_n}", "Table 6-2", _r["quote"], "EARNS", "ach.coral-rp", "earns",
          number=num("1", "1", "ranking points"), conditions=[("AMOUNT", "at least 7 CORAL scored on each level"),
                                                              ("STATE", "If Coopertition achieved ... each of 3 levels")],
          rows=ids(LEVEL_7, CORAL_RP, RP_AWARDS["coral-rp"]))
    elif _key.startswith("*BARGE RP"):
        S(f"st.table-6-2-{_n}", "Table 6-2", _r["quote"], "EARNS", "ach.barge-rp", "earns",
          number=num("1", "1", "ranking points"), conditions=[("AMOUNT", "at least 16 BARGE points")],
          rows=ids(BARGE_RP, RP_AWARDS["barge-rp"]))
    elif _key.startswith("completing a MATCH with more"):
        S(f"st.table-6-2-{_n}", "Table 6-2", _r["quote"], "EARNS", "ach.win", "earns", number=num("3", "3", "ranking points"),
          rows=ids(WIN, RP_AWARDS["win"]))
    elif _key.startswith("completing a MATCH with the same"):
        S(f"st.table-6-2-{_n}", "Table 6-2", _r["quote"], "EARNS", "ach.tie", "earns", number=num("1", "1", "ranking points"),
          rows=ids(TIE, RP_AWARDS["tie"]))
    elif _key.startswith("*For District"):
        S(f"st.table-6-2-{_n}", "Table 6-2", _r["quote"], "IS", "ach.coral-rp", "may increase",
          conditions=[("EVENT_KIND", "District Championship and/or FIRST Championship events")],
          rows=ids(DCMP, CMP, OTHER_LEVEL, LEVEL_7, CORAL_RP, BARGE_RP))
S("st.table-6-2-head", "Table 6-2", " ".join(_r["quote"] for _r in _t62rows[:2]), "IS", "doc.manual", "column heads",
  scope="OUT_NOT_A_RULE")
S("st.6.5.3-1", "6.5.3", "In Qualification MATCHES, if at least 2 ALGAE are scored in each ALLIANCE’S PROCESSOR, all teams earn 1 Coopertition Point, and the threshold for the CORAL RP decreases as described in Table 6-2.",
  "EARNS", "ach.coopertition", "earn", number=num("1", "1", "credits"),
  conditions=[("AMOUNT", "at least 2 ALGAE are scored in each ALLIANCE’S PROCESSOR"), ("MATCH_LEVEL", "In Qualification MATCHES")],
  rows=ids(COOP, COOP_AWARD, CORAL_RP))
S("st.6.5.3-2", "6.5.3", "See section 10.5.3 Qualification Ranking for more information about Coopertition influence on Qualification Ranking order.",
  "IS", "ach.coopertition", "ranking (tournament)", scope="OUT_EVENT")
S("st.gloss-bypassed", "Glossary BYPASSED", GLOSS["BYPASSED"]["quote"], "IS", "ach.bypassed", "is", conditions=[("TIME", "decided before the MATCH")],
  holds="FIXED_AT", rows=ids(BYPASSED))

# ================================================================ Pass 7: rules in manual order
# ---------------------------------------------------------------- 7.1 Personal safety (G103, G104)
WARN_THEN_YELLOW = (tier(give(VERBAL, whom=Whom.VIOLATING_ALLIANCE)),
                    tier(give(YELLOW, whom=Whom.VIOLATING_ALLIANCE), if_any=(Trigger.LATER_OFFENSE,)))
# READING: "VERBAL WARNING. YELLOW CARD if subsequent violations during the event": the card named alone replaces
# the warning (a cost of the same kind, a warning); subsequent at the event = LATER_OFFENSE (`patterns subsequent`).
S631 = section("6.3.1", 43, "DRIVE TEAMS prepare for a MATCH by staging in the appropriate areas, according to their role on the DRIVE TEAM, and by identifying themselves accordingly. ... 1 HUMAN PLAYER must be staged in their PROCESSOR AREA, ... any number of HUMAN PLAYERS are staged in their CORAL STATION AREAS, ... HUMAN PLAYERS not included in C or D, DRIVERS, and COACHES are in their ALLIANCE AREA and behind the HUMAN STARTING LINE, ... TECHNICIANS are in the event-designated area near the FIELD,")
TECH_AREA = Zone(id="zone.technician-area", label="event-designated TECHNICIAN area near the FIELD", sources=(S631, R("G401")),
                 form=ZoneForm.VOLUME, belongs=Belonging.EACH_TEAM, copies=Count(1), top=NS, tape=NS, part_of=(),
                    term=Blank.NOT_STATED)
# READING (amended, B4; was WP4/B1's FIELD, ALLIANCE WALL, CORAL STATION, PROCESSOR AREA, ALLIANCE AREA and the
# TECHNICIAN area): the ARENA's members are exactly 5's list, "The ARENA includes all elements of the game
# infrastructure that are required to play REEFSCAPE presented by Haas: the FIELD, SCORING ELEMENTS, queue area, team
# media area, designated TECHNICIAN area, and all equipment needed for FIELD control, ROBOT control, and scorekeeping."
# (5, l.621, p. 19; the glossary's ARENA says the same, l.5209, p. 159). The queue area, the team media area and the
# equipment are named only in that list (lower case, no definition): NOT_STATED. The TECHNICIAN area is the event-
# designated one of 6.3.1 (written above). (Blind row verdict 2025-R19.)
# READING (amended, C1; B4 read it unordered): ordered by 5 (ordered_by): that line lists the ARENA's members
# themselves, one after another, so a reader of the manual alone can number them; unordered, its four unnamed members
# (the queue area, the team media area, the TECHNICIAN area, the equipment) would read the same in the answers. Every
# other ARENA element is part of one of them (the PROCESSOR, CORAL STATIONS and ALLIANCE WALLS of the FIELD).
G_ARENA = gloss("ARENA")
QUEUE_AREA = Zone(id="zone.queue-area", label="queue area", sources=(S5, G_ARENA), form=ZoneForm.VOLUME,
                  belongs=Belonging.SHARED, copies=NS, top=NS, tape=NS, part_of=(), term=Blank.NOT_STATED)
MEDIA_AREA = Zone(id="zone.team-media-area", label="team media area", sources=(S5, G_ARENA), form=ZoneForm.VOLUME,
                  belongs=Belonging.SHARED, copies=NS, top=NS, tape=NS, part_of=(), term=Blank.NOT_STATED)
CONTROL_EQUIP = thing("thing.arena-control-equipment", "equipment needed for FIELD control, ROBOT control and scorekeeping",
                      (S5, G_ARENA), ThingKind.FIXED_STRUCTURE, Belonging.SHARED, NS, (), term=Blank.NOT_STATED)
ARENA = thing("thing.arena", "ARENA", (S5, G_ARENA, R("G103")), ThingKind.GROUPING, Belonging.SHARED, NA, (),
              members=(FIELD, SCORING_ELEMENT, QUEUE_AREA, MEDIA_AREA, TECH_AREA, CONTROL_EQUIP), term="ARENA",
              ordered_by=(S5,))
S("st.5-3", "5", "The ARENA includes all elements of the game infrastructure that are required to play REEFSCAPE ... the FIELD, SCORING ELEMENTS, queue area, team media area, designated TECHNICIAN area, and all equipment needed for FIELD control, ROBOT control, and scorekeeping.",
  "IS", "thing.arena", "includes", rows=ids(ARENA, QUEUE_AREA, MEDIA_AREA, CONTROL_EQUIP))
S("st.gloss-arena", "Glossary ARENA", GLOSS["ARENA"]["quote"], "IS", "thing.arena", "includes",
  rows=ids(ARENA, QUEUE_AREA, MEDIA_AREA, CONTROL_EQUIP))
ARENA_DEFORMED = state("ach.arena-element-deformed", "ARENA element that does not return to its original shape",
                       (R("G103"),), Actor.ELEMENT, involves=(ARENA,), nature=Nature.EVENT)
ARENA_DAMAGED = state("ach.arena-element-damaged", "ARENA element damaged", (R("G103"),), Actor.ELEMENT,
                      involves=(ARENA,), nature=Nature.EVENT)
G103 = (
    req("req.g103-a", "climbing on or inside ARENA elements", (R("G103"),), DRIVE_TEAM, Must.MUST_NOT,
        conditions=(touch(A, DRIVE_TEAM, (ARENA,)),), when=(Stage.ALWAYS,), cost=WARN_THEN_YELLOW),
    req("req.g103-b", "hanging from ARENA elements", (R("G103"),), DRIVE_TEAM, Must.MUST_NOT,
        demands=(touch(A, DRIVE_TEAM, (ARENA,), support=Support.HANGING),), when=(Stage.ALWAYS,), cost=WARN_THEN_YELLOW),
    req("req.g103-c", "manipulating ARENA elements so they do not return to shape", (R("G103"),), DRIVE_TEAM,
        Must.MUST_NOT, involves=(ARENA_DEFORMED,), demands=(Causes(change=ARENA_DEFORMED, within=(), prevents=False),),
        when=(Stage.ALWAYS,), cost=WARN_THEN_YELLOW),
    req("req.g103-d", "damaging ARENA elements", (R("G103"),), DRIVE_TEAM, Must.MUST_NOT, involves=(ARENA_DAMAGED,),
        demands=(Causes(change=ARENA_DAMAGED, within=(), prevents=False),), when=(Stage.ALWAYS,), cost=WARN_THEN_YELLOW))
# READING: G103 "a team member": at the ARENA the team members are the DRIVE TEAM (other members' access is OUT_EVENT,
# G207); the group binds every role. "with regards to interaction with ARENA elements": at any time (ALWAYS).
_g103c = ("STATED", "Violation: VERBAL WARNING. YELLOW CARD if subsequent violations during the event.")
S("st.g103-1", "G103", "A team member is prohibited from the following actions with regards to interaction with ARENA elements.",
  "IS", "thing.drive-team", "interaction with ARENA elements", rows=ids(ARENA))
S("st.g103-a-1", "G103", "A team member is prohibited from the following actions with regards to interaction with ARENA elements. A. climbing on or inside,",
  "MUST_NOT", "thing.drive-team", "climbing on or inside", item="A", object=["thing.arena"],
  conditions=[("CONTACT", "ARENA elements")], demand=["JUDGED"], consequence=_g103c, when=["ALWAYS"], rows=ids(G103[0]))
S("st.g103-b-1", "G103", "B. hanging from,", "MUST_NOT", "thing.drive-team", "hanging from", item="B", object=["thing.arena"],
  demand=["SUPPORT"], consequence=_g103c, when=["ALWAYS"], rows=ids(G103[1]))
S("st.g103-c-1", "G103", "C. manipulating such that it doesn’t return to its original shape without human intervention, and",
  "MUST_NOT", "thing.drive-team", "manipulating", item="C", object=["ach.arena-element-deformed"], demand=["EFFECT"],
  consequence=_g103c, when=["ALWAYS"], rows=ids(G103[2], ARENA_DEFORMED))
S("st.g103-d-1", "G103", "D. damaging.", "MUST_NOT", "thing.drive-team", "damaging", item="D",
  object=["ach.arena-element-damaged"], demand=["EFFECT"], consequence=_g103c, when=["ALWAYS"], rows=ids(G103[3], ARENA_DAMAGED))

ROBOT_TETHERED = state("ach.robot-tethered", "ROBOT tethered (wired or wireless connection energizing or controlling it)",
                       (R("G104"),), Actor.ROBOT)
G104 = req("req.g104", "tethering to the ROBOT on the FIELD", (R("G104"),), DRIVE_TEAM, Must.MUST_NOT,
           involves=(own(ROBOT), own(ROBOT_TETHERED)), when=(Stage.MATCH_START, Stage.AFTER_MATCH),
           allowance=(Allowance.PERMITTED,), cost=WARN_THEN_YELLOW)
# READING: G104 "tether to the ROBOT" is an act the officials see (the box: any wired or wireless connection used to
# energize or control the ROBOT): no typed demand; "except in special circumstances ... and with the express
# permission" is allowance PERMITTED; "while on the FIELD" outside the MATCH: MATCH_START and AFTER_MATCH (the box:
# "before or after the MATCH"). FINDING (GUIDANCE): `patterns tether` finds nothing; placed by the judged-act form.
S("st.g104-1", "G104", "Teams may not tether to the ROBOT while on the FIELD except in special circumstances (e.g. after Opening Ceremonies, before an immediate MATCH replay, etc.) and with the express permission from the FTA or a REFEREE.",
  "MUST_NOT", "thing.drive-team", "tether to the ROBOT", object=["thing.robot:OWN"], demand=["JUDGED"],
  exceptions=[("EXCUSED", "with the express permission from the FTA or a REFEREE")],
  consequence=("STATED", "Violation: VERBAL WARNING. YELLOW CARD if subsequent violations during the event."),
  when=["MATCH_START", "AFTER_MATCH"], rows=ids(G104, ROBOT_TETHERED))
S("st.g104-2", "G104", "For the purposes of this rule, tethering includes any wired or wireless connection used to electrically energize and/or control elements on the ROBOT.",
  "IS", "ach.robot-tethered", "tethering", rows=ids(ROBOT_TETHERED))
S("st.g104-3", "G104", "Teams are encouraged to consider this rule when developing their ROBOTS. ... FMS will not enable ROBOTS after the conclusion of the MATCH. ... ROBOTS need to be safely transported off the FIELD",
  "IS", "req.g104", "advice", scope="OUT_NOT_A_RULE")

# ---------------------------------------------------------------- 7.2 Conduct (G202, G209, G210, G211)
G202 = req("req.g202", "strike or hit the DRIVER STATION plastic windows", (R("G202"),), DRIVE_TEAM, Must.MUST_NOT,
           conditions=(touch(A, DRIVE_TEAM, (anyc(DS_WINDOW),)),), when=(Stage.ALWAYS,), cost=WARN_THEN_YELLOW)
S("st.g202-1", "G202", "A team member may never strike or hit the DRIVER STATION plastic windows.", "MUST_NOT",
  "thing.drive-team", "strike or hit", object=["thing.driver-station-window:ANY"], conditions=[("CONTACT", "the DRIVER STATION plastic windows")],
  demand=["JUDGED"], consequence=("STATED", "Violation: VERBAL WARNING. YELLOW CARD if subsequent violations during the event."),
  when=["ALWAYS"], rows=ids(G202))

COMPONENT = part("thing.component", "COMPONENT", (gloss("COMPONENT"),), (ROBOT,))
S("st.gloss-component", "Glossary COMPONENT", GLOSS["COMPONENT"]["quote"], "IS", "thing.component", "is", rows=ids(COMPONENT))
DETACHED = state("ach.part-detached", "part detached from its ROBOT", (R("G209"),), Actor.PART, involves=(COMPONENT,),
                 conditions=(touch(A, COMPONENT, (ROBOT,), touching=False),))
G209 = req("req.g209", "detach or leave a part on the FIELD", (R("G209"),), ROBOT, Must.MUST_NOT, involves=(own(DETACHED),),
           demands=(Causes(change=own(DETACHED), within=(), prevents=False),), when=PLAY,
           allowance=(Allowance.UNINTENDED,), cost=(tier(give(RED, whom=Whom.VIOLATING_ROBOT)),))
S("st.g209-1", "G209", "A ROBOT may not intentionally detach or leave a part on the FIELD.", "MUST_NOT", "thing.robot",
  "detach or leave a part", object=["ach.part-detached"], demand=["EFFECT"],
  exceptions=[("EXCUSED", "intentionally (an unintended detachment is not this violation)")],
  consequence=("STATED", "Violation: RED CARD."), when=["period.auto", "period.teleop"], rows=ids(G209, DETACHED))

G210 = req("req.g210", "forcing the opponent ALLIANCE to violate a rule", (R("G210"),), ROBOT, Must.MUST_NOT,
           involves=(opp(ROBOT),), when=PLAY,
           cost=(tier(give(MAJOR)), tier(give(YELLOW), if_any=(Trigger.REPEATED,), combine=Combine.ADD),
                 tier(Waive(rules=()), combine=Combine.ADD)))
S("st.g210-1", "G210", "A strategy not consistent with standard gameplay and clearly aimed at forcing the opponent ALLIANCE to violate a rule is not in the spirit of FIRST Robotics Competition and not allowed.",
  "MUST_NOT", "thing.robot", "force the opponent to violate a rule", object=["thing.robot:OPPONENT"], demand=["JUDGED"],
  consequence=("STATED", "Violation: MAJOR FOUL. YELLOW CARD if REPEATED."), when=["period.auto", "period.teleop"], rows=ids(G210))
S("st.g210-2", "G210", "Rule violations forced in this manner will not result in an assignment of a penalty to the targeted ALLIANCE.",
  "IS", "req.g210", "waives", consequence=("STATED", "no penalty"), rows=ids(G210))
S("st.g210-3", "G210", "This rule does not apply for strategies consistent with standard gameplay, for example: ... This rule requires an intentional act with limited or no opportunity for the team being acted on to avoid the penalty such as:",
  "IS", "req.g210", "examples (Pass 9 scenarios; judged)", rows=ids(G210))

EGREGIOUS_CARDS = (tier(give(YELLOW), if_any=(Trigger.EGREGIOUS,), choice=True),
                   tier(give(RED), if_any=(Trigger.EGREGIOUS,), choice=True))
G211_ANY = CostOnRules(id="cost.g211", label="YELLOW or RED CARD for egregious violations of any rule", sources=(R("G211"),),
                       rules=(), consequences=(*EGREGIOUS_CARDS,
                                               tier(give(YELLOW), if_any=(Trigger.REPEATED,), choice=True),
                                               tier(give(RED), if_any=(Trigger.REPEATED,), choice=True)))
G211_BEYOND = req("req.g211", "egregious behavior beyond what is listed in the rules", (R("G211"),), ROBOT, Must.MUST_NOT,
                  when=(Stage.ALWAYS,), cost=(tier(give(YELLOW), choice=True), tier(give(RED), choice=True)))
# READING: G211 "YELLOW or RED CARD": the Head REFEREE chooses one: two tiers at the officials' choice, the RED
# replacing the YELLOW when both are chosen. "subsequent violations of any rule ... during the event": within a
# MATCH REPEATED (in scope); across MATCHES it is carried conduct (OUT_EVENT statement). The box's item E
# (PINNING in excess of 15 seconds) is a further number on the PIN's DURATION with its own cost: a second Limit
# (walkthrough 5); its subject is written as a forward id here and set below once the PIN exists (see G425).
S("st.g211-1", "G211", "Egregious behavior beyond what is listed in the rules or subsequent violations of any rule or procedure during the event is prohibited.",
  "MUST_NOT", "thing.robot", "egregious behavior", demand=["JUDGED"], consequence=("STATED", "Violation: YELLOW or RED CARD."),
  when=["ALWAYS"], rows=ids(G211_BEYOND))
S("st.g211-2", "G211", "the Head REFEREE may assign a YELLOW or RED CARD for egregious ROBOT actions or team member behavior at any time during the event.",
  "IS", "cost.g211", "may assign a card", conditions=[("STATE", "egregious")], consequence=("STATED", "Violation: YELLOW or RED CARD."),
  rows=ids(G211_ANY))
S("st.g211-3", "G211", "The Head REFEREE may assign a YELLOW or RED CARD for a single instance of a rule violation such as the examples given in items above, or for multiple instances of any single rule violation.",
  "IS", "cost.g211", "card for repeated violations", conditions=[("STATE", "multiple instances of any single rule violation")],
  rows=ids(G211_ANY))
S("st.g211-5", "G211", "subsequent violations of any rule or procedure during the event", "IS", "cost.g211",
  "carried across MATCHES", scope="OUT_EVENT")
S("st.g211-6", "G211", "A. inappropriate behavior as outlined in the blue box of G201, ... B. jumping over the guardrail, ... C. pushing past the FIELD reset person blocking an open gate to get on the FIELD, ... D. reaching into the FIELD and grabbing a ROBOT during a MATCH, ... F. exploiting the 3-second window after a MATCH described in section 6.5 Scoring to avoid rule violations ... G. triggering scoring sensors or otherwise interfering with FMS or FIELD operation, ... H. climbing on the BARGE, and ... I. throwing an ALGAE directly at an opponent ROBOT ... J. deliberately, running an AUTO to disrupt the opponent ALLIANCE’S CAGES. ... K. deliberately, trying to disrupt multiple opponent ALLIANCE’S CAGES during TELEOP.",
  "IS", "req.g211", "examples of egregious behavior (Pass 9 scenarios)", rows=ids(G211_BEYOND))

# ---------------------------------------------------------------- 7.3 Pre-MATCH (G302, G303)
EQUIP = {k: thing(f"thing.arena-equipment-{k}", n, (R("G302"),), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM)
         for k, n in (("signaling", "signaling device"), ("decoration", "reasonable decorative item"),
                      ("disability", "clothing or equipment required due to a disability"),
                      ("strategy", "device used solely for planning, tracking and communicating strategy"),
                      ("recording", "device used solely to record gameplay"),
                      ("ppe", "Personal Protective Equipment"))}
EQUIP_KIND = thing("thing.arena-equipment", "equipment brought to the ARENA for use during a MATCH", (R("G302"),),
                   ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM)
EQUIP_BG = thing("thing.arena-equipment-b-g", "items brought under allowances B-G", (R("G302"),), ThingKind.GROUPING,
                 Belonging.EACH_TEAM, NA, (), members=tuple(EQUIP.values()))
G302_COST = (tier(give(HELD), at=(Stage.MATCH_START,)), tier(give(YELLOW), at=(Stage.WHOLE_MATCH,)))
NON_POWERED = {k: state(f"ach.{k}-non-powered", f"non-powered {EQUIP[k].label}", (R("G302"),), Actor.PART,
                        involves=(EQUIP[k],), conditions=(Measured(subject=EQUIP[k], measure=Measure.POWER,
                                                                   basis=Basis.MEASURED, per=(Per.EACH_ITEM,), least=UNB,
                                                                   most=Power(0), edges=Edges.ALLOWED),))
               for k in ("signaling", "ppe")}
# READING: G302 "non-powered" (B, G): a part state of the item, its POWER at most 0 W, on the allow-list in place of
# the kind. "reasonable", "required due to a disability", "used solely for planning, tracking, and communicating
# strategy", "used solely to record gameplay" (C-F) are judged qualities of what an item is used for: in the labels
# and the quote (statement check LABEL_NARROWS answered here).
G302_LIST = req("req.g302-list", "only this equipment for use during a MATCH", (R("G302"),), DRIVE_TEAM, Must.ONLY_THESE,
                among=(EQUIP_KIND,), involves=(own(OC), *(own(NON_POWERED[k]) if k in NON_POWERED else own(e)
                                                          for k, e in EQUIP.items())),
                when=(Stage.MATCH_START, Stage.WHOLE_MATCH), cost=G302_COST)
EQUIP_CONNECTED = state("ach.equipment-connected", "item connected or attached to the OPERATOR CONSOLE, FIELD or ARENA",
                        (R("G302"),), Actor.PART, involves=(EQUIP_BG,), conditions=(touch(A, EQUIP_BG, (own(OC), ARENA)),))
EQUIP_ON_OTHER = state("ach.equipment-on-other-member", "item connected or attached to another ALLIANCE member",
                       (R("G302"),), Actor.PART, involves=(EQUIP_BG,), conditions=(touch(A, EQUIP_BG, (own(DRIVE_TEAM),)),))
EQUIP_OUTSIDE = state("ach.equipment-communicates-outside", "item communicating with anything or anyone outside the ARENA",
                      (R("G302"),), Actor.PART, involves=(EQUIP_BG,))
EQUIP_TECH = state("ach.equipment-communicates-technician", "item communicating with the TECHNICIAN", (R("G302"),),
                   Actor.PART, involves=(EQUIP_BG, own(TECH)))
EQUIP_WIRELESS = state("ach.equipment-wireless", "item with enabled wireless electronic communication", (R("G302"),),
                       Actor.PART, involves=(EQUIP_BG,))
EQUIP_AFFECTS = state("ach.equipment-affects-outcome", "item affecting the outcome of a MATCH other than as allowed",
                      (R("G302"),), Actor.PART, involves=(EQUIP_BG,))
_g302_states = (("i", EQUIP_CONNECTED, (EQUIP["ppe"],)), ("ii", EQUIP_ON_OTHER, (EQUIP["ppe"],)), ("iii", EQUIP_OUTSIDE, ()),
                ("iv", EQUIP_TECH, ()), ("v", EQUIP_WIRELESS, (EQUIP["disability"],)), ("vi", EQUIP_AFFECTS, ()))
G302_CONDS = tuple(limit(f"limit.g302-{n}", st.label[:100], (R("G302"),), st, Measure.COUNT, most=Count(0),
                         per=(Per.EACH_TEAM,), excludes=exc, when=(Stage.MATCH_START, Stage.WHOLE_MATCH),
                         judged=Judge.OFFICIALS, cost=G302_COST) for n, st, exc in _g302_states)
G302_MISUSE = req("req.g302-employ", "equipment employed to break rules, add a hazard, block view or jam sensing",
                  (R("G302"),), DRIVE_TEAM, Must.MUST_NOT, involves=(own(EQUIP_KIND),),
                  when=(Stage.MATCH_START, Stage.WHOLE_MATCH), cost=G302_COST)
# READING: G302 condition II's exception "(other than items in category G)" and V's "with the exception of medically
# required equipment" (category D: disability equipment) are `excludes` of those Limits; condition I has no exception
# but item G may be worn (II); I is read as written: no exception. A forbidden part state is a Limit COUNT most 0
# (`patterns forbid`). "If discovered or used inappropriately during a MATCH": the YELLOW tier timed WHOLE_MATCH.
_g302c = ("STATED", "Violation: MATCH will not start until the situation is remedied. If discovered or used inappropriately during a MATCH, YELLOW CARD.")
S("st.g302-1", "G302", "The only equipment that may be brought to the ARENA for use during a MATCH is listed below.", "ONLY_THESE",
  "thing.drive-team", "bring for use during a MATCH", among=["thing.arena-equipment"],
  object=["thing.operator-console:OWN", *[f"ach.{k}-non-powered:OWN" if k in ("signaling", "ppe") else f"{e.id}:OWN" for k, e in EQUIP.items()]], consequence=_g302c,
  when=["MATCH_START", "WHOLE_MATCH"], rows=ids(G302_LIST, EQUIP_KIND, *EQUIP.values()))
for _it, _q in zip("ABCDEFG", ("A. the OPERATOR CONSOLE,", "B. non-powered signaling devices,", "C. reasonable decorative items,",
                              "D. special clothing and/or equipment required due to a disability,",
                              "E. devices used solely for planning, tracking, and communicating strategy within the same designated area (e.g. ALLIANCE AREA),",
                              "F. devices used solely to record gameplay, and",
                              "G. non-powered Personal Protective Equipment (examples include, but aren’t limited to, gloves, eye protection, and hearing protection).")):
    _obj = "thing.operator-console:OWN" if _it == "A" else (f"ach.{ {'B': 'signaling', 'G': 'ppe'}[_it]}-non-powered:OWN" if _it in "BG" else f"{list(EQUIP.values())['BCDEFG'.index(_it)].id}:OWN")
    S(f"st.g302-{_it.lower()}-1", "G302", _q, "ONLY_THESE", "thing.drive-team", "may bring", item=_it,
      among=["thing.arena-equipment"], object=[_obj], consequence=_g302c, when=["MATCH_START", "WHOLE_MATCH"],
      rows=ids(G302_LIST) if _it == "A" else ids(G302_LIST, list(EQUIP.values())["BCDEFG".index(_it)], *([NON_POWERED[{"B": "signaling", "G": "ppe"}[_it]]] if _it in "BG" else [])))
S("st.g302-2", "G302", "Regardless of if equipment fits criteria below, it may not be employed in a way that breaks any other rules, introduces a safety hazard, blocks visibility for FIELD STAFF or audience members, or jams or interferes with the remote sensing capabilities of another team or the FIELD.",
  "MUST_NOT", "thing.drive-team", "employ equipment", object=["thing.arena-equipment:OWN"], demand=["JUDGED"],
  consequence=_g302c, when=["MATCH_START", "WHOLE_MATCH"], rows=ids(G302_MISUSE))
S("st.g302-3", "G302", "Items brought to the ARENA under allowances B-G must meet all following conditions:", "IS",
  "thing.arena-equipment-b-g", "conditions", rows=ids(EQUIP_BG))
_g302q = {"i": "I. do not connect or attach to the OPERATOR CONSOLE, FIELD, or ARENA,",
          "ii": "II. do not connect or attach to another ALLIANCE member (other than items in category G),",
          "iii": "III. do not communicate with anything or anyone outside of the ARENA,",
          "iv": "IV. do not communicate with the TECHNICIAN,",
          "v": "V. do not include any form of enabled wireless electronic communication with the exception of medically required equipment, and",
          "vi": "VI. do not in any way affect the outcome of a MATCH, other than by allowing the DRIVE TEAM to ... plan or track strategy for the purposes of communication of that strategy to other ALLIANCE members or ... use items allowed per B to communicate with the ROBOT."}
for (_n, _st, _exc), _lim in zip(_g302_states, G302_CONDS):
    S(f"st.g302-{_n}-1", "G302", _g302q[_n], "MUST", _st.id, "items B-G", item=_n.upper(), measure="COUNT",
      number=num(None, "0", "items"), object=["thing.arena-equipment-b-g"],
      exceptions=[("LEFT_OUT", "category G" if _n == "ii" else ("medically required equipment" if _n == "v" else "none"))] if _exc else [],
      consequence=_g302c, when=["MATCH_START", "WHOLE_MATCH"], rows=ids(_lim, _st))
S("st.g302-4", "G302", "Examples of equipment that may be considered a safety hazard in the confined space of the ALLIANCE AREA include, but are not limited to, a folding step stool, ladder, or a large signaling device. ... Use of imagery that, to a reasonably astute observer, mimics the AprilTags employed on the FIELD is a violation of this rule.",
  "IS", "req.g302-employ", "examples (Pass 9 scenarios)", rows=ids(G302_MISUSE))

# G303 MATCH-start requirements
G303_COST = (tier(give(HELD), at=(Stage.MATCH_START,)),
             tier(give(DISABLED), if_any=(Trigger.NOT_QUICK_FIX,), at=(Stage.MATCH_START,)))
_g303c = ("STATED", "Violation: If fix is a quick remedy, the MATCH won’t start until all requirements are met. If it is not a quick remedy, DISABLED and, at the discretion of the Head REFEREE, must be re-inspected. If a ROBOT not compliant with part B or C participates, its team receives a RED CARD.")
ROBOT_HAZARD = state("ach.robot-hazard", "ROBOT posing a hazard to humans, FIELD elements, or other ROBOTS", (R("G303"),),
                     Actor.ROBOT)
STARTING_CONFIG = state("ach.starting-configuration", "in its STARTING CONFIGURATION", (R("G303"), gloss("STARTING CONFIGURATION")),
                        Actor.ROBOT, decided_at=Instant(0), term="STARTING CONFIGURATION")
TEAM_ITEM = thing("thing.team-item", "team-provided item", (R("G303"),), ThingKind.TEAM_EQUIPMENT,
                  Belonging.EACH_TEAM)
TEAM_ITEM_ON_FIELD = state("ach.team-item-on-field", "team-provided item left on the FIELD", (R("G303"),), Actor.PART,
                           involves=(TEAM_ITEM,), conditions=(inzone(A, TEAM_ITEM, ZoneTest.NOT_ENTIRELY_IN, OUTSIDE),))
CORAL_HELD = state("ach.coral-fully-supported", "CORAL fully and solely supported by that ROBOT", (R("G303"), S6341),
                   Actor.PIECE, involves=(CORAL,), conditions=(touch(A, CORAL, (ROBOT,), support=Support.ALL),),
                   term=Blank.NOT_STATED)
ROBOT_LESS_BUMPERS = part("thing.robot-less-bumpers", "ROBOT, BUMPERS excluded", (R("R101"),), (ROBOT,),
                          Count(1), leaves_out=(BUMPERS,), term=Blank.NOT_STATED)
G303 = {
    "a": req("req.g303-a", "MATCH start: no hazard to humans, FIELD elements, or other ROBOTS", (R("G303"),), ROBOT,
             Must.MUST_NOT, demands=(ins(ROBOT_HAZARD),), when=(Stage.MATCH_START,), cost=G303_COST),
    "d": req("req.g303-d", "MATCH start: BUMPERS overlap the ROBOT STARTING LINE", (R("G303"),), ROBOT, Must.MUST,
             demands=(inzone(A, BUMPERS, ZoneTest.PARTLY_IN, own(START_LINE)),), when=(Stage.MATCH_START,),
             cost=G303_COST),
    "e": limit("limit.g303-e", "MATCH start: the ROBOT is the only team-provided item on the FIELD", (R("G303"),),
               TEAM_ITEM_ON_FIELD, Measure.COUNT, most=Count(0), per=(Per.EACH_TEAM,), when=(Stage.MATCH_START,),
               judged=Judge.OFFICIALS, cost=G303_COST),
    "f-attached": req("req.g303-f-attached", "MATCH start: attached to a FIELD element", (R("G303"),), ROBOT,
                      Must.MUST_NOT, conditions=(touch(A, ROBOT, (FIELD,), excludes=(CARPET,)),),
                      when=(Stage.MATCH_START,), cost=G303_COST),
    "f-entangled": req("req.g303-f-entangled", "MATCH start: entangled with a FIELD element", (R("G303"),), ROBOT,
                       Must.MUST_NOT, conditions=(touch(A, ROBOT, (FIELD,), excludes=(CARPET,)),),
                       when=(Stage.MATCH_START,), cost=G303_COST),
    "f-suspended": req("req.g303-f-suspended", "MATCH start: suspended from a FIELD element", (R("G303"),), ROBOT,
                       Must.MUST_NOT, demands=(touch(A, ROBOT, (FIELD,), support=Support.HANGING),),
                       when=(Stage.MATCH_START,), cost=G303_COST),
    "h": limit("limit.g303-h", "MATCH start: fully and solely supports at most 1 CORAL", (R("G303"), S6341), CORAL_HELD,
               Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,), when=(Stage.MATCH_START,), judged=Judge.OFFICIALS,
               cost=G303_COST),
}
# READING: G303-F "attached to, entangled with, or suspended from any FIELD element" are three acts (one row each):
# attached and entangled are judged acts done through contact with FIELD elements other than the carpet it stands on;
# suspended is weight borne (HANGING).
# READING (amended, C1): G303-G "it’s confined to its STARTING CONFIGURATION (reference R102 and R104)" (7.3, l.1866,
# p. 64) names the starting configuration of R102 and R104, "the physical configuration in which a ROBOT starts a MATCH"
# (R102, l.2399): R102's and R104's own Limits are at Stage.MATCH_START and cite G303, as in the other seasons (one
# form: a starting size is never written at INSPECTION, nor twice); their cost is G303-B's (Pass 8), as every R row's.
# READING: G303-B ("compliant with all ROBOT rules") is a cost on many rules: a CostOnRules written after the robot
# rules (Pass 8); G303-C (re-inspection, I104) is inspection procedure: OUT_EVENT.
S("st.g303-1", "G303", "A ROBOT must meet all following MATCH-start requirements:", "IS", "thing.robot", "MATCH start",
  object=["pen.match-held"], when=["MATCH_START"], rows=ids(STARTING_CONFIG))
S("st.g303-a-1", "G303", "A. it does not pose a hazard to humans, FIELD elements, or other ROBOTS,", "MUST_NOT", "thing.robot",
  "pose a hazard", item="A", object=["ach.robot-hazard"], demand=["STATE"], consequence=_g303c, when=["MATCH_START"],
  rows=ids(G303["a"], ROBOT_HAZARD))
S("st.g303-b-1", "G303", "B. has passed initial, complete inspection, i.e. it’s compliant with all ROBOT rules (for exceptions regarding Practice MATCHES, see section 9 Inspection and Eligibility),",
  "MUST", "thing.robot", "compliant with all ROBOT rules", item="B", consequence=_g303c, when=["MATCH_START"],
  rows=["cost.g303-b"])
S("st.g303-c-1", "G303", "C. if modified after initial Inspection, it’s compliant with I104,", "MUST", "thing.robot",
  "re-inspected (I104)", item="C", scope="OUT_EVENT")
S("st.g303-d-1", "G303", "D. its BUMPERS overlap their ROBOT STARTING LINE,", "MUST", "thing.robot", "overlap", item="D",
  object=["zone.robot-starting-line:OWN"], demand=["PLACE"], consequence=_g303c, when=["MATCH_START"], rows=ids(G303["d"]))
S("st.g303-e-1", "G303", "E. it’s the only team-provided item left on the FIELD,", "MUST", "ach.team-item-on-field",
  "only team-provided item", item="E", measure="COUNT", number=num(None, "0", "items"), consequence=_g303c,
  when=["MATCH_START"], rows=ids(G303["e"], TEAM_ITEM, TEAM_ITEM_ON_FIELD))
for _k, _w, _d in (("attached", "attached to", "JUDGED"), ("entangled", "entangled with", "JUDGED"), ("suspended", "suspended from", "SUPPORT")):
    S(f"st.g303-f-{_k}", "G303", "F. it’s not attached to, entangled with, or suspended from any FIELD element,", "MUST_NOT",
      "thing.robot", _w, item="F", object=["thing.field"],
      conditions=[("CONTACT", "any FIELD element")] if _d == "JUDGED" else [], demand=[_d], consequence=_g303c,
      when=["MATCH_START"], rows=ids(G303[f"f-{_k}"]))
S("st.g303-g-1", "G303", "G. it’s confined to its STARTING CONFIGURATION (reference R102 and R104), and", "MUST",
  "thing.robot-perimeter", "confined", item="G", measure="PERIMETER", number=num(None, "120", "in"),
  conditions=[("STATE", "its STARTING CONFIGURATION")], consequence=_g303c, when=["MATCH_START"],
  object=["thing.robot-perimeter"], rows=["limit.r104-perimeter", "ach.starting-configuration"])
S("st.g303-g-2", "G303", "G. it’s confined to its STARTING CONFIGURATION (reference R102 and R104), and", "MUST", "thing.robot",
  "confined", item="G", measure="HEIGHT", number=num(None, "3.5", "ft"), conditions=[("STATE", "its STARTING CONFIGURATION")],
  consequence=_g303c, when=["MATCH_START"], rows=["limit.r104-height"])
S("st.g303-h-1", "G303", "H. it fully and solely supports not more than 1 CORAL (as described in section 6.3.4 SCORING ELEMENTS).",
  "MUST", "ach.coral-fully-supported", "supports", item="H", measure="COUNT", number=num(None, "1", "items"),
  conditions=[("SUPPORT", "fully and solely supports")], consequence=_g303c, when=["MATCH_START"],
  rows=ids(G303["h"], CORAL_HELD))
S("st.g303-2", "G303", "If a ROBOT is BYPASSED prior to the start of the MATCH, the DRIVE TEAM may not remove the ROBOT from the FIELD without permission from the Head REFEREE or the FTA. ... For assessment of many of the items listed above, the Head REFEREE is likely to consult with the LRI.",
  "IS", "req.g303-a", "bypassed robots stay; LRI consulted (event procedure)", scope="OUT_EVENT")
S("st.gloss-starting-configuration", "Glossary STARTING CONFIGURATION", GLOSS["STARTING CONFIGURATION"]["quote"], "IS",
  "ach.starting-configuration", "is", conditions=[("TIME", "in which a ROBOT starts a MATCH")], holds="FIXED_AT",
  rows=ids(STARTING_CONFIG))

# ---------------------------------------------------------------- CONTROL (glossary; G409): a piece state used from G403 on
GL_CONTROL = gloss("CONTROL")
SE_STUCK = state("ach.scoring-element-stuck", "SCORING ELEMENT stuck in, on, or under that ROBOT", (GL_CONTROL, R("G409")),
                 Actor.PIECE, involves=(SCORING_ELEMENT,), conditions=(touch(A, SCORING_ELEMENT, (ROBOT,)),))
SE_HERDED = state("ach.scoring-element-herded", "SCORING ELEMENT intentionally pushed by that ROBOT (herding)",
                  (GL_CONTROL, R("G409")), Actor.PIECE, involves=(SCORING_ELEMENT,),
                  conditions=(touch(A, SCORING_ELEMENT, (ROBOT,), via=(CORAL, ALGAE)),))
CONTROLLED = state("ach.scoring-element-controlled", "SCORING ELEMENT the ROBOT CONTROLS", (GL_CONTROL, R("G409")),
                   Actor.PIECE, involves=(SCORING_ELEMENT,), conditions=(AnyOf(cases=(
                       touch(A, SCORING_ELEMENT, (ROBOT,), via=(CORAL, ALGAE), support=Support.ALL),
                       ins(SE_STUCK), ins(SE_HERDED))),))
# READING: CONTROL "fully supported by or stuck in, on, or under the ROBOT or ... intentionally pushes ... (herding)":
# one piece state, one AnyOf (`patterns control`): fully supported is typed (support ALL, "transitively through other
# objects": via the pieces); stuck and herding are judged states that need contact with that ROBOT. The robot is
# bare: that ROBOT; an opponent's is Copy(CONTROLLED, OPPONENT).
S("st.gloss-control", "Glossary CONTROL", GLOSS["CONTROL"]["quote"], "IS", "ach.scoring-element-controlled", "CONTROL",
  object=["thing.robot"], conditions=[("SUPPORT", "fully supported by", "A"), ("STATE", "stuck in, on, or under the ROBOT", "A"),
                                      ("STATE", "intentionally pushes a SCORING ELEMENT to a desired location or in a preferred direction (i.e. herding)", "B")],
  holds="WHILE", rows=ids(CONTROLLED, SE_STUCK, SE_HERDED))

# ---------------------------------------------------------------- 7.4.1 AUTO (G401-G405)
S741 = section("7.4.1", 65, "The AUTO period is the first 15 seconds of the MATCH, and the FMS blocks any DRIVER control, so ROBOTS operate with only their pre-programmed instructions. Rules in this section apply only during the AUTO period.")
BEHIND_HSL = Zone(id="zone.behind-human-starting-line", label="ALLIANCE AREA behind the HUMAN STARTING LINE", sources=(S631, S52, R("G401")),
                  form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=UNB, tape=NS,
                  part_of=(ALLIANCE_AREA,), term=Blank.NOT_STATED)
FRONT_HSL = Zone(id="zone.in-front-of-human-starting-line", label="in front of the HUMAN STARTING LINE", sources=(R("G401"),),
                 form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=Count(1), top=UNB, tape=NS, part_of=(),
                    term=Blank.NOT_STATED)
STAGED = {
    "behind-hsl": state("ach.staged-behind-human-starting-line", "staged behind the HUMAN STARTING LINE", (S631, R("G401")),
                        Actor.PERSON, decided_at=Instant(0),
                        conditions=(inzone(A, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, own(BEHIND_HSL)),)),
    "processor-area": state("ach.staged-in-processor-area", "staged in the PROCESSOR AREA", (S631, R("G401")), Actor.PERSON,
                            decided_at=Instant(0), conditions=(inzone(A, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, own(PROC_AREA)),)),
    "coral-station-area": state("ach.staged-in-coral-station-area", "staged in a CORAL STATION AREA", (S631, R("G401")),
                                Actor.PERSON, decided_at=Instant(0),
                                conditions=(inzone(A, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, own(CS_AREA)),)),
    "technician-area": state("ach.staged-in-technician-area", "staged in the TECHNICIAN area", (S631, R("G401")),
                             Actor.PERSON, decided_at=Instant(0),
                             conditions=(inzone(A, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, own(TECH_AREA)),)),
}
_stage_zone = {"behind-hsl": BEHIND_HSL, "processor-area": PROC_AREA, "coral-station-area": CS_AREA, "technician-area": TECH_AREA}
G401_STAY = tuple(req(f"req.g401-stay-{k}", f"in AUTO remain in the staged area ({k})", (R("G401"), S741), DRIVE_TEAM, Must.MUST,
                      demands=(inzone(A, DRIVE_TEAM, ZoneTest.ENTIRELY_IN, own(_stage_zone[k])),),
                      conditions=(ins(st),), when=(AUTO,), cost=(tier(give(MINOR)),)) for k, st in STAGED.items())
G401_CONTACT = req("req.g401-contact", "in AUTO no contact in front of the HUMAN STARTING LINE", (R("G401"), S741), DRIVE_TEAM,
                   Must.MUST_NOT, demands=(touch(A, DRIVE_TEAM, (), excludes=(own(ESTOP), own(ASTOP)), within=(own(FRONT_HSL),)),),
                   conditions=(ins(STAGED["behind-hsl"]),), when=(AUTO,),
                   allowance=(Allowance.SAFETY, Allowance.PERMITTED), cost=(tier(give(MINOR)),))
# READING: G401 "remain in their staged areas": the areas 6.3.1 stages each role in; "the area they started in" is a
# person state fixed at the start (decided_at 0), one Requirement per area (walkthrough 22). "regardless of the number
# of items contacted": one MINOR (Times.ONCE). "to press the E-Stop or A-Stop": those buttons are left out of the
# contact (they sit on the shelf in front of the line); personal or equipment safety: SAFETY; permission: PERMITTED.
_g401c = ("STATED", "Violation: MINOR FOUL regardless of the number of items contacted.")
S("st.g401-1", "G401", "In AUTO, each DRIVE TEAM member must remain in their staged areas.", "MUST", "thing.drive-team",
  "remain in staged areas", object=["zone.behind-human-starting-line:OWN", "zone.processor-area:OWN", "zone.coral-station-area:OWN", "zone.technician-area:OWN"],
  conditions=[("STATE", "their staged areas (where each was staged at the start)")], demand=["PLACE"], consequence=_g401c,
  when=["period.auto"], rows=ids(*G401_STAY, *STAGED.values(), BEHIND_HSL, TECH_AREA))
S("st.g401-2", "G401", "A DRIVE TEAM member staged behind a HUMAN STARTING LINE may not contact anything in front of that HUMAN STARTING LINE, unless for personal or equipment safety, to press the E-Stop or A-Stop, or granted permission by a Head REFEREE or FTA.",
  "MUST_NOT", "thing.drive-team", "contact anything in front of", object=["zone.in-front-of-human-starting-line:OWN", "thing.e-stop:OWN", "thing.a-stop:OWN"],
  conditions=[("STATE", "staged behind a HUMAN STARTING LINE")], demand=["CONTACT"],
  exceptions=[("EXCUSED", "for personal or equipment safety"), ("LEFT_OUT", "to press the E-Stop or A-Stop"), ("EXCUSED", "granted permission by a Head REFEREE or FTA")],
  consequence=_g401c, when=["period.auto"], rows=ids(G401_CONTACT, FRONT_HSL))
S("st.g401-3", "G401", "Pointing, gesturing, or otherwise extending across the HUMAN STARTING LINE such that contact is not made with carpet or other ARENA elements is not a violation of this rule. ... An example of an exception for equipment safety is if an OPERATOR CONSOLE starts to fall from, or has already fallen off of, the DRIVER STATION shelf.",
  "IS", "req.g401-contact", "examples (Pass 9 scenarios)", rows=ids(G401_CONTACT))
S("st.6.3.1-1", "6.3.1", "C. 1 HUMAN PLAYER must be staged in their PROCESSOR AREA, ... D. any number of HUMAN PLAYERS are staged in their CORAL STATION AREAS, ... E. HUMAN PLAYERS not included in C or D, DRIVERS, and COACHES are in their ALLIANCE AREA and behind the HUMAN STARTING LINE, ... F. TECHNICIANS are in the event-designated area near the FIELD,",
  "IS", "ach.staged-behind-human-starting-line", "staged", conditions=[("PLACE", "staged areas"), ("TIME", "before the MATCH")],
  holds="FIXED_AT", rows=ids(*STAGED.values()))
S("st.6.3.1-2", "6.3.1", "only DRIVE TEAM members assigned to the upcoming MATCH are present, ... For QUALIFICATION and PLAYOFF MATCHES only DRIVE TEAM members whose ROBOTS have passed initial, complete Inspection are present, ... DRIVE TEAM members clearly display their designated buttons above their waists",
  "IS", "thing.drive-team", "who is present, buttons (event)", scope="OUT_EVENT")

PRESSING_STOP = state("ach.pressing-e-stop-or-a-stop", "pressing the E-Stop or A-Stop", (R("G402"),), Actor.PERSON,
                      conditions=(touch(A, DRIVE_TEAM, (own(ESTOP), own(ASTOP))),))
HP_FEEDING = state("ach.human-player-feeding-coral", "HUMAN PLAYER feeding CORAL to a ROBOT", (R("G402"),), Actor.PERSON,
                   conditions=(touch(A, HP, (CORAL,)),))
G402 = req("req.g402", "in AUTO no interaction with a ROBOT or OPERATOR CONSOLE", (R("G402"), S741), DRIVE_TEAM, Must.MUST_NOT,
           involves=(own(ROBOT), own(OC)), conditions=(ins(PRESSING_STOP, False), ins(HP_FEEDING, False)), when=(AUTO,),
           allowance=(Allowance.SAFETY,), cost=(tier(give(MINOR), give(YELLOW)),))
S("st.g402-1", "G402", "In AUTO, a DRIVE TEAM member may not directly or indirectly interact with a ROBOT or an OPERATOR CONSOLE unless for personal safety, OPERATOR CONSOLE safety, or pressing an E-Stop or A-Stop.",
  "MUST_NOT", "thing.drive-team", "interact with", object=["thing.robot:OWN", "thing.operator-console:OWN"], demand=["JUDGED"],
  conditions=[("STATE", "not pressing an E-Stop or A-Stop")], exceptions=[("EXCUSED", "personal safety, OPERATOR CONSOLE safety")],
  consequence=("STATED", "Violation: MINOR FOUL and YELLOW CARD"), when=["period.auto"], rows=ids(G402, PRESSING_STOP))
S("st.g402-2", "G402", "A HUMAN PLAYER feeding CORAL to a ROBOT is an exception to this rule.", "MAY", "thing.human-player",
  "feed CORAL to a ROBOT", object=["ach.human-player-feeding-coral"], conditions=[("STATE", "feeding CORAL to a ROBOT")],
  when=["period.auto"], rows=ids(G402, HP_FEEDING))

SIDE = Zone(id="zone.alliance-side-beyond-barge", label="ALLIANCE's side of the FIELD beyond its BARGE ZONE (containing its REEF)",
            sources=(R("G403"), R("G421")), form=ZoneForm.VOLUME, belongs=Belonging.EACH_ALLIANCE, copies=Count(1),
            top=UNB, tape=NS, part_of=(FIELD,), term=Blank.NOT_STATED)
G403 = req("req.g403", "in AUTO no contact with an opponent while completely across the BARGE ZONE", (R("G403"), S741), ROBOT,
           Must.MUST_NOT, involves=(), demands=(touch(A, ROBOT, (opp(ROBOT),), via=(CONTROLLED, opp(CONTROLLED))),),
           conditions=(inzone(A, BUMPERS, ZoneTest.ENTIRELY_IN, opp(SIDE)),), when=(AUTO,), judged=Judge.OFFICIALS,
           cost=(tier(give(MAJOR), give(VERBAL)), tier(give(MAJOR), give(YELLOW), if_any=(Trigger.LATER_OFFENSE,))))
# READING: G403 "completely across the BARGE ZONE (i.e. to the opposite side of the BARGE ZONE from its ROBOT STARTING
# LINE)": BUMPERS entirely in the opponent's side beyond the BARGE ZONES. "through a SCORING ELEMENT CONTROLLED by
# either ROBOT": via its own controlled pieces and an opponent's (Copy OPPONENT: any opponent's, `patterns control`).
# "MAJOR FOUL and VERBAL WARNING. YELLOW CARD if subsequent": the later tier replaces the warning, the foul stays.
S("st.g403-1", "G403", "In AUTO, a ROBOT whose BUMPERS are completely across the BARGE ZONE (i.e. to the opposite side of the BARGE ZONE from its ROBOT STARTING LINE) may not contact an opponent ROBOT (either directly or transitively through a SCORING ELEMENT CONTROLLED by either ROBOT and regardless of who initiates contact).",
  "MUST_NOT", "thing.robot", "contact", object=["thing.robot:OPPONENT", "ach.scoring-element-controlled", "ach.scoring-element-controlled:OPPONENT", "zone.alliance-side-beyond-barge:OPPONENT"],
  conditions=[("PLACE", "BUMPERS are completely across the BARGE ZONE")], demand=["CONTACT"],
  consequence=("STATED", "Violation: MAJOR FOUL and VERBAL WARNING. YELLOW CARD if subsequent violations during the event."),
  when=["period.auto"], rows=ids(G403, SIDE))

ROUTE_HP_ALGAE = Route(id="route.human-player-enters-algae", label="ALGAE entered onto the FIELD by a HUMAN PLAYER",
                       sources=(R("G404"),), pieces=(ALGAE,), from_place=OUTSIDE, to_place=FIELD, through=(), moved_by=HP,
                       during=PLAY, takes=NS)
G404 = req("req.g404", "in AUTO a HUMAN PLAYER may not enter ALGAE onto the FIELD", (R("G404"), S741), HP, Must.MUST_NOT,
           involves=(ROUTE_HP_ALGAE,), when=(AUTO,), cost=(tier(give(MINOR)),))
S("st.g404-1", "G404", "In AUTO, a HUMAN PLAYER may not enter ALGAE onto the field.", "MUST_NOT", "thing.human-player",
  "enter ALGAE onto the field", object=["route.human-player-enters-algae"], demand=["JUDGED"],
  consequence=("STATED", "Violation: MINOR FOUL."), when=["period.auto"],
  rows=[*ids(G404, ROUTE_HP_ALGAE), "route.algae-from-processor-area"])

G405 = req("req.g405", "in AUTO no contact with an opposing CAGE", (R("G405"), S741), ROBOT, Must.MUST_NOT,
           demands=(touch(A, ROBOT, (opp(CAGE),)),), when=(AUTO,), cost=(tier(give(MAJOR)),))
S("st.g405-1", "G405", "In AUTO, a ROBOT may not contact an opposing ALLIANCE’s CAGE.", "MUST_NOT", "thing.robot", "contact",
  object=["thing.cage:OPPONENT"], demand=["CONTACT"], consequence=("STATED", "Violation: MAJOR FOUL."), when=["period.auto"],
  rows=ids(G405))
S("st.7.4.1-1", "7.4.1", "Rules in this section apply only during the AUTO period.", "IS", "period.auto", "section time",
  when=["period.auto"], rows=ids(*G401_STAY, G401_CONTACT, G402, G403, G404, G405))

# ---------------------------------------------------------------- 7.4.2 SCORING ELEMENTS (G406-G412)
G406 = req("req.g406", "deliberately using a SCORING ELEMENT to ease or amplify a FIELD challenge", (R("G406"),), ROBOT,
           Must.MUST_NOT, involves=(SCORING_ELEMENT, FIELD), when=PLAY, cost=(tier(give(MAJOR)),))
S("st.g406-1", "G406", "A ROBOT may not deliberately use a SCORING ELEMENT in an attempt to ease or amplify a challenge associated with a FIELD element.",
  "MUST_NOT", "thing.robot", "use a SCORING ELEMENT", object=["thing.scoring-element", "thing.field"], demand=["JUDGED"],
  consequence=("STATED", "Violation: MAJOR FOUL."), when=["period.auto", "period.teleop"], rows=ids(G406))
S("st.g406-2", "G406", "A. launching SCORING ELEMENTS at ROBOTS, ... B. using SCORING ELEMENTS to elevate ROBOTS in an attempt to get on a CAGE, ... C. positioning SCORING ELEMENTS to impede opponent access to their PROCESSOR, ... D. Placing a CORAL into the PROCESSOR, and ... E. Using CORAL to dislodge ALGAE from the REEF",
  "IS", "req.g406", "examples (Pass 9 scenarios)", rows=ids(G406))

G407 = req("req.g407", "intentionally ejecting a SCORING ELEMENT from the FIELD", (R("G407"),), ROBOT, Must.MUST_NOT,
           involves=(LEFT_FIELD,), demands=(Causes(change=LEFT_FIELD, within=(), prevents=False),), when=PLAY,
           allowance=(Allowance.UNINTENDED,), cost=(tier(give(MINOR)), tier(give(MAJOR), if_any=(Trigger.REPEATED,))))
S("st.g407-1", "G407", "A ROBOT may not intentionally eject a SCORING ELEMENT from the FIELD (either directly or by bouncing off a FIELD element or other ROBOT) other than ALGAE through a PROCESSOR.",
  "MUST_NOT", "thing.robot", "eject", object=["ach.scoring-element-left-field"], demand=["EFFECT"],
  exceptions=[("EXCUSED", "intentionally"), ("LEFT_OUT", "other than ALGAE through a PROCESSOR")],
  consequence=("STATED", "Violation: MINOR FOUL. If REPEATED, MAJOR FOUL."), when=["period.auto", "period.teleop"], rows=ids(G407))

SE_DAMAGED = state("ach.scoring-element-damaged", "SCORING ELEMENT damaged", (R("G408"),), Actor.PIECE,
                   involves=(SCORING_ELEMENT,), nature=Nature.EVENT)
_g408 = (tier(give(VERBAL)), tier(give(MAJOR), if_any=(Trigger.LATER_MATCH,)))
G408 = (req("req.g408-robot", "a ROBOT may not damage a SCORING ELEMENT", (R("G408"),), ROBOT, Must.MUST_NOT,
            involves=(SE_DAMAGED,), demands=(Causes(change=SE_DAMAGED, within=(), prevents=False),), when=PLAY,
            cost=(*_g408, tier(give(DISABLED), if_any=(Trigger.OTHER_STATED,),
                               stated="the Head REFEREE determines that further damage is likely to occur", combine=Combine.ADD))),
        req("req.g408-human-player", "a HUMAN PLAYER may not damage a SCORING ELEMENT", (R("G408"),), HP, Must.MUST_NOT,
            involves=(SE_DAMAGED,), demands=(Causes(change=SE_DAMAGED, within=(), prevents=False),), when=PLAY, cost=_g408))
# READING: G408 "MAJOR FOUL if REPEATED in any subsequent MATCHES during the event": LATER_MATCH (`patterns subsequent`);
# the foul named alone replaces the warning. "If via a ROBOT ...": rows split by actor; only the robot's row has the
# DISABLED tier, its condition (a forecast the Head REFEREE makes) in words. Corrective action before later MATCHES:
# OUT_EVENT.
_g408c = ("STATED", "Violation: VERBAL WARNING. MAJOR FOUL if REPEATED in any subsequent MATCHES during the event. If via a ROBOT and the Head REFEREE determines that further damage is likely to occur, DISABLED.")
S("st.g408-1", "G408", "Neither a ROBOT nor a HUMAN PLAYER may damage a SCORING ELEMENT.", "MUST_NOT", "thing.robot", "damage",
  object=["ach.scoring-element-damaged"], demand=["EFFECT"], consequence=_g408c, when=["period.auto", "period.teleop"],
  rows=ids(G408[0], SE_DAMAGED))
S("st.g408-2", "G408", "Neither a ROBOT nor a HUMAN PLAYER may damage a SCORING ELEMENT.", "MUST_NOT", "thing.human-player",
  "damage", object=["ach.scoring-element-damaged"], demand=["EFFECT"], consequence=_g408c, when=["period.auto", "period.teleop"],
  rows=ids(G408[1]))
S("st.g408-3", "G408", "Corrective action (such as eliminating sharp edges, removing the damaging MECHANISM, and/or re-inspection) may be required before the ROBOT may compete in subsequent MATCHES.",
  "IS", "req.g408-robot", "corrective action (event)", scope="OUT_EVENT")
S("st.g408-4", "G408", "SCORING ELEMENTS are expected to undergo a reasonable amount of wear and tear as they are handled by ROBOTS, such as scratching or marking. Routinely gouging, tearing off pieces, or marking SCORING ELEMENTS are violations of this rule.",
  "IS", "ach.scoring-element-damaged", "what damage is (judged)", rows=ids(SE_DAMAGED))

CORAL_CONTROLLED = state("ach.coral-controlled", "CORAL the ROBOT CONTROLS", (R("G409"),), Actor.PIECE, involves=(CORAL,),
                         conditions=(ins(CONTROLLED),), term=Blank.NOT_STATED)
ALGAE_CONTROLLED = state("ach.algae-controlled", "ALGAE the ROBOT CONTROLS", (R("G409"),), Actor.PIECE, involves=(ALGAE,),
                         conditions=(ins(CONTROLLED),), term=Blank.NOT_STATED)
PUSHING_L1 = state("ach.scored-l1-coral-pushed", "scored CORAL on level 1 pushed while attempting to score other CORAL",
                   (R("G409"),), Actor.PIECE, involves=(CORAL,), conditions=(ins(CORAL_ON_TROUGH), touch(A, CORAL, (ROBOT,))),
                   term=Blank.NOT_STATED)
_g409 = (tier(Sanction(penalty=MINOR, times=Times.PER_ITEM_OVER_LIMIT, whom=Whom.VIOLATING_ROBOT)),
         tier(give(YELLOW), if_any=(Trigger.OTHER_STATED,), stated="excessive", combine=Combine.ADD))
G409 = (limit("limit.g409-coral", "CONTROL more than 1 CORAL", (R("G409"),), CORAL_CONTROLLED, Measure.COUNT, most=Count(1),
              per=(Per.EACH_ROBOT,), excludes=(PUSHING_L1,), when=PLAY, judged=Judge.OFFICIALS, cost=_g409),
        limit("limit.g409-algae", "CONTROL more than 1 ALGAE", (R("G409"),), ALGAE_CONTROLLED, Measure.COUNT, most=Count(1),
              per=(Per.EACH_ROBOT,), when=PLAY, judged=Judge.OFFICIALS, cost=_g409))
CONTROLS_2_CORAL = state("ach.controls-2-coral", "CONTROLLING 2 or more CORAL", (R("G409"),), Actor.ROBOT, conditions=(
    Measured(subject=CORAL_CONTROLLED, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Count(2),
             most=UNB, edges=Edges.ALLOWED),))
CONTROLS_2_LONG = state("ach.controls-2-coral-long", "CONTROLLING 2 or more CORAL for longer than MOMENTARY", (R("G409"), S68),
                        Actor.ROBOT, conditions=(ins(CONTROLS_2_CORAL), Measured(
                            subject=CONTROLS_2_CORAL, measure=Measure.DURATION, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,),
                            least=Duration(3), most=UNB, edges=Edges.ALLOWED)))
G409_EXCESS = (limit("limit.g409-excessive-3", "excessive: simultaneous CONTROL of 3 or more CORAL", (R("G409"),),
                     CORAL_CONTROLLED, Measure.COUNT, most=Count(2), per=(Per.EACH_ROBOT,), excludes=(PUSHING_L1,),
                     when=PLAY, judged=Judge.OFFICIALS, cost=(tier(give(YELLOW)),)),
               limit("limit.g409-excessive-frequent", "excessive: greater-than-MOMENTARY CONTROL of 2 or more CORAL more than twice",
                     (R("G409"),), CONTROLS_2_LONG, Measure.OCCURRENCES, most=Count(2), per=(Per.EACH_ROBOT,), when=PLAY,
                     judged=Judge.OFFICIALS, cost=(tier(give(YELLOW)),)))
# READING: G409 one CONTROL state over both kinds; "more than 1 CORAL and 1 ALGAE" counts each kind: a per-kind state
# that is only the kind plus InState of CONTROL (the definition stays once). "per additional SCORING ELEMENT":
# PER_ITEM_OVER_LIMIT. "YELLOW CARD if excessive": the box's two examples are further Limits with the card
# (`patterns longer than momentarily`); "include, but are not limited to" keeps an ADD tier for other excess, in words.
_g409c = ("STATED", "Violation: MINOR FOUL per additional SCORING ELEMENT. YELLOW CARD if excessive.")
S("st.g409-1", "G409", "A ROBOT may not simultaneously CONTROL more than 1 CORAL and 1 ALGAE either directly or transitively through other objects.",
  "MUST", "ach.coral-controlled", "CONTROL", measure="COUNT", number=num(None, "1", "items"),
  exceptions=[("LEFT_OUT", "A ROBOT pushing scored CORAL on level 1 while attempting to score other CORAL")], consequence=_g409c,
  when=["period.auto", "period.teleop"], rows=ids(G409[0], CORAL_CONTROLLED))
S("st.g409-2", "G409", "A ROBOT may not simultaneously CONTROL more than 1 CORAL and 1 ALGAE either directly or transitively through other objects.",
  "MUST", "ach.algae-controlled", "CONTROL", measure="COUNT", number=num(None, "1", "items"), consequence=_g409c,
  when=["period.auto", "period.teleop"], rows=ids(G409[1], ALGAE_CONTROLLED))
S("st.g409-3", "G409", "A ROBOT is in CONTROL of a SCORING ELEMENT if ... A. the SCORING ELEMENT is fully supported by or stuck in, on, or under the ROBOT or ... B. the ROBOT intentionally pushes a SCORING ELEMENT to a desired location or in a preferred direction (i.e. herding).",
  "IS", "ach.scoring-element-controlled", "CONTROL", object=["thing.robot"],
  conditions=[("SUPPORT", "fully supported by", "A"), ("STATE", "stuck in, on, or under the ROBOT", "A"), ("STATE", "herding", "B")],
  holds="WHILE", rows=ids(CONTROLLED))
S("st.g409-4", "G409", "A ROBOT pushing scored CORAL on level 1 while attempting to score other CORAL is an exception to this rule.",
  "IS", "ach.scored-l1-coral-pushed", "exception", object=["ach.coral-on-trough", "thing.robot"],
  conditions=[("STATE", "scored CORAL on level 1"), ("CONTACT", "pushing")], holds="WHILE", rows=ids(PUSHING_L1))
S("st.g409-5", "G409", "Excessive violations of CONTROL limits include, but are not limited to, simultaneous CONTROL of 3 or more CORAL",
  "MUST", "ach.coral-controlled", "excessive CONTROL", measure="COUNT", number=num(None, "2", "items"),
  consequence=("STATED", "YELLOW CARD if excessive."), when=["period.auto", "period.teleop"], rows=ids(G409_EXCESS[0]))
S("st.g409-6", "G409", "or frequent, greater-than-MOMENTARY CONTROL (i.e. more than twice in a MATCH) of 2 or more CORAL.",
  "MUST", "ach.controls-2-coral-long", "excessive CONTROL", measure="OCCURRENCES", number=num(None, "2", "items"),
  consequence=("STATED", "YELLOW CARD if excessive."), when=["period.auto", "period.teleop"],
  rows=ids(G409_EXCESS[1], CONTROLS_2_CORAL, CONTROLS_2_LONG))
S("st.g409-7", "G409", "Examples of interaction with a SCORING ELEMENT that are not “CONTROL” include, but are not limited to: ... It is important to design your ROBOT so that it is impossible to inadvertently or unintentionally CONTROL more than the limit.",
  "IS", "ach.scoring-element-controlled", "examples (Pass 9 scenarios)", holds="WHILE", rows=ids(CONTROLLED))

CORAL_SCORED_ANY = state("ach.coral-scored", "CORAL scored on the REEF (any level)", (R("G410"), S651), Actor.PIECE,
                         involves=(CORAL,), conditions=(AnyOf(cases=tuple(ins(CORAL_SCORED[lv]) for lv in (1, 2, 3, 4))),))
CORAL_NOT_SCORED = state("ach.coral-not-scored", "CORAL not scored on the REEF", (R("G410"),), Actor.PIECE,
                         involves=(CORAL,), conditions=(ins(CORAL_SCORED_ANY, False),))
G410 = req("req.g410", "de-scoring a CORAL scored on the opponent's REEF", (R("G410"),), ROBOT, Must.MUST_NOT,
           involves=(opp(CORAL_NOT_SCORED),), demands=(Causes(change=opp(CORAL_NOT_SCORED), within=(opp(REEF_ZONE),),
                                                             prevents=False),), when=PLAY,
           cost=(tier(Sanction(penalty=MAJOR, times=Times.PER_ITEM, whom=Whom.VIOLATING_ROBOT)),
                 tier(Deem(award=RP_AWARDS["coral-rp"], whom=Whom.OPPONENT_ALLIANCE, among=NA, at_violation=(),
                           regardless=False), combine=Combine.ADD)))
S("st.g410-1", "G410", "A ROBOT may not de-score a CORAL scored on the opponent’s REEF.", "MUST_NOT", "thing.robot", "de-score",
  object=["ach.coral-not-scored:OPPONENT", "zone.reef-zone:OPPONENT"], demand=["EFFECT"],
  consequence=("STATED", "Violation: MAJOR FOUL per de-scored CORAL and the opposing ALLIANCE is awarded the CORAL RP."),
  when=["period.auto", "period.teleop"], rows=ids(G410, CORAL_SCORED_ANY, CORAL_NOT_SCORED))

ALGAE_PUT_ON_REEF = state("ach.algae-on-reef", "ALGAE put on a REEF", (R("G411"),), Actor.PIECE, involves=(ALGAE,),
                      conditions=(touch(A, ALGAE, (own(REEF),), support=Support.SOME),))
G411 = req("req.g411", "deliberately putting ALGAE on the opponent's REEF", (R("G411"),), ROBOT, Must.MUST_NOT,
           involves=(opp(ALGAE_PUT_ON_REEF),), demands=(Causes(change=opp(ALGAE_PUT_ON_REEF), within=(), prevents=False),), when=PLAY,
           allowance=(Allowance.UNINTENDED,), cost=(tier(give(MAJOR), give(YELLOW)),))
S("st.g411-1", "G411", "A ROBOT may not deliberately put ALGAE on their opponent’s REEF.", "MUST_NOT", "thing.robot", "put ALGAE on",
  object=["ach.algae-on-reef:OPPONENT"], demand=["EFFECT"], exceptions=[("EXCUSED", "deliberately")],
  consequence=("STATED", "Violation: MAJOR FOUL and YELLOW CARD."), when=["period.auto", "period.teleop"], rows=ids(G411, ALGAE_PUT_ON_REEF))

CORAL_LAUNCHED = state("ach.coral-launched", "CORAL launched", (R("G412"),), Actor.PIECE, involves=(CORAL,),
                       nature=Nature.EVENT)
LAUNCH_DIM = dim("dim.coral-launch-rest-distance", "comes to rest a short distance from the ROBOT", (R("G412"),), CORAL_LAUNCHED,
                 Measure.DISTANCE, nominal=ft(3), least=ft(3), exact=APPROX, reference=ROBOT)
G412 = req("req.g412", "launching CORAL unless BUMPERS partially in its REEF ZONE", (R("G412"),), ROBOT, Must.MUST_NOT,
           involves=(CORAL_LAUNCHED,), demands=(Causes(change=CORAL_LAUNCHED, within=(), prevents=False),),
           conditions=(inzone(A, BUMPERS, ZoneTest.NOT_IN, own(REEF_ZONE)),), when=PLAY, cost=(tier(give(MAJOR)),))
# READING: G412 "launch" (box: shot into the air, kicked across the floor, thrown in a forceful way; bulldozing is not)
# is an effect on the CORAL the officials see; the box's "come to rest a short distance (approximately 3 ft.)" is the
# defining number of the launched state (a Dimension, approximate). "unless their BUMPERS are partially in their REEF
# ZONE": the rule's condition is the complement, NOT_IN.
S("st.g412-1", "G412", "A ROBOT may not launch CORAL unless their BUMPERS are partially in their REEF ZONE.", "MUST_NOT",
  "thing.robot", "launch", object=["ach.coral-launched"], conditions=[("PLACE", "unless their BUMPERS are partially in their REEF ZONE")],
  demand=["EFFECT"], consequence=("STATED", "Violation: MAJOR FOUL."), when=["period.auto", "period.teleop"],
  rows=ids(G412, CORAL_LAUNCHED))
S("st.g412-2", "G412", "This rule is not intended to penalize typical movement of CORAL outside an ALLIANCE’S REEF ZONE which come to rest a short distance (approximately 3 ft. (~92cm)) from the ROBOT.",
  "IS", "ach.coral-launched", "comes to rest", measure="DISTANCE", number=num("3", None, "ft"), holds="WHILE", rows=ids(LAUNCH_DIM))
S("st.g412-3", "G412", "A CORAL is considered launched if it is shot into the air, kicked across the floor to a desired location or in a preferred direction, or thrown in a forceful way. “Bulldozing” (inadvertent contact with a SCORING ELEMENT while in the path of the ROBOT moving about the FIELD) is not considered launching.",
  "IS", "ach.coral-launched", "launched (judged)", holds="WHILE", rows=ids(CORAL_LAUNCHED))

# ---------------------------------------------------------------- 7.4.3 ROBOT (G413-G421)
GL_BZ = gloss("BUMPER ZONE")
# READING (amended, WP4): "BUMPER ZONE: a space between 2 ½ in. (~63 mm) and 5 ¾ in. (~146 mm) from the floor": a
# zone each robot carries reaches 5 ¾ in. above the floor it rests on (top). Its height is written once, as the top:
# the former TOP_ABOVE Dimension (dim.bumper-zone-top) is gone.
BUMPER_ZONE = Zone(id="zone.bumper-zone", label="BUMPER ZONE", sources=(GL_BZ, R("R405")), form=ZoneForm.VOLUME,
                   belongs=Belonging.EACH_ROBOT, copies=Count(1), top=inch(Fraction(23, 4)), tape=NA, part_of=(ROBOT,), term="BUMPER ZONE")
BZ_DIMS = (dim("dim.bumper-zone-bottom", "BUMPER ZONE bottom", (GL_BZ, R("R405")), BUMPER_ZONE, Measure.BOTTOM_ABOVE,
               nominal=inch(Fraction(5, 2)), reference=Datum.FLAT_FLOOR),)
S("st.gloss-bumper-zone", "Glossary BUMPER ZONE", GLOSS["BUMPER ZONE"]["quote"], "IS", "zone.bumper-zone", "is",
  measure="BOTTOM_ABOVE", number=num("2 1/2", "2 1/2", "in"), rows=ids(BUMPER_ZONE, *BZ_DIMS))


def bumper_fill(id_, label, sources, when, cost, judged=Judge.OFFICIALS, tolerance=NA):
    """'BUMPERS ... entirely filling the BUMPER ZONE': the band inside the BUMPERS (`patterns fill`)."""
    return (limit(f"{id_}-bottom", f"{label}: bottom at most 2 1/2 in.", sources, BUMPERS, Measure.BOTTOM_ABOVE,
                  most=inch(Fraction(5, 2)), reference=Datum.FLAT_FLOOR, when=when, judged=judged, cost=cost,
                  tolerance=tolerance),
            limit(f"{id_}-top", f"{label}: top at least 5 3/4 in.", sources, BUMPERS, Measure.TOP_ABOVE,
                  least=inch(Fraction(23, 4)), reference=Datum.FLAT_FLOOR, when=when, judged=judged, cost=cost,
                  tolerance=tolerance))


_dis = (tier(give(DISABLED)),)
_g413c = ("STATED", "Violation: DISABLED.")
G413_A = (req("req.g413-a", "ROBOT or what it CONTROLS contacts anything outside the FIELD", (R("G413"),), ROBOT,
              Must.MUST_NOT, demands=(touch(A, ROBOT, (), excludes=(anyc(CHUTE),), via=(CONTROLLED,), within=(OUTSIDE,)),),
              when=PLAY, cost=_dis),
          req("req.g413-a-chute", "ROBOT or what it CONTROLS contacts anything inside the CHUTE", (R("G413"),), ROBOT,
              Must.MUST_NOT, demands=(touch(A, ROBOT, (), via=(CONTROLLED,), within=(anyc(CHUTE),)),), when=PLAY,
              allowance=(Allowance.MOMENTARY,), cost=_dis))
# READING: G413-A "except for MOMENTARY contact inside the CHUTE": two rows (`patterns inside`): contact outside the
# FIELD leaving out the CHUTES, and contact inside a CHUTE excused when MOMENTARY. "or anything it CONTROLS":
# contact made through its controlled pieces (via).
BUMPER_SEGMENT = part("thing.bumper-segment", "BUMPER segment", (R("G413"), R("R401")), (BUMPERS,))
SEGMENT_DETACHED = state("ach.bumper-segment-detached", "BUMPER segment completely detached", (R("G413"),), Actor.PART,
                         involves=(BUMPER_SEGMENT,), conditions=(touch(A, BUMPER_SEGMENT, (ROBOT,), touching=False),))
PERIM_CORNER = part("thing.robot-perimeter-corner", "corner of the ROBOT PERIMETER", (R("G413"), R("R406")), (PERIMETER,))
CORNER_EXPOSED = state("ach.perimeter-corner-exposed", "corner of the ROBOT PERIMETER exposed", (R("G413"),), Actor.PART,
                       involves=(PERIM_CORNER,))
NUMBER_UNCLEAR = state("ach.team-number-indeterminate", "team number indeterminate", (R("G413"),), Actor.ROBOT)
COLOR_UNCLEAR = state("ach.alliance-color-indeterminate", "ALLIANCE color indeterminate", (R("G413"),), Actor.ROBOT)
ROBOT_UNSAFE = state("ach.robot-dangerous", "operation or design dangerous or unsafe", (R("G413"),), Actor.ROBOT)
G413_B = limit("limit.g413-b", "BUMPERS fail such that a segment completely detaches", (R("G413"),), SEGMENT_DETACHED,
               Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=PLAY, judged=Judge.OFFICIALS, cost=_dis)
G413_C = limit("limit.g413-c", "a corner of its ROBOT PERIMETER is exposed", (R("G413"),), CORNER_EXPOSED, Measure.COUNT,
               most=Count(0), per=(Per.EACH_ROBOT,), when=PLAY, judged=Judge.OFFICIALS, cost=_dis)
G413_D = (req("req.g413-d-number", "team number indeterminate", (R("G413"),), ROBOT, Must.MUST_NOT,
              demands=(ins(NUMBER_UNCLEAR),), when=PLAY, cost=_dis),
          req("req.g413-d-color", "ALLIANCE color indeterminate", (R("G413"),), ROBOT, Must.MUST_NOT,
              demands=(ins(COLOR_UNCLEAR),), when=PLAY, cost=_dis))
G413_E = bumper_fill("limit.g413-e", "BUMPERS leave the BUMPER ZONE", (R("G413"), R("R405")), PLAY,
                     (tier(give(DISABLED), if_any=(Trigger.REPEATED, Trigger.LONGER_THAN_MOMENTARY)),))
G413_F = req("req.g413-f", "operation or design dangerous or unsafe", (R("G413"),), ROBOT, Must.MUST_NOT,
             demands=(ins(ROBOT_UNSAFE),), when=PLAY, cost=_dis)
# READING: G413 B and C: a forbidden part state is a Limit COUNT most 0 (`patterns forbid`); E: the BUMPERS fill the
# zone (R405), so "leave the BUMPER ZONE REPEATEDLY or for more than a MOMENTARY amount of time" is the fill pair with
# one tier (`patterns lifted`); D: "team number or ALLIANCE color": two rows (a row's demands hold together; demands
# take no AnyOf), each a judged state.
S("st.g413-1", "G413", "A ROBOT may not pose an undue hazard to a human, an ARENA element, or another ROBOT in the following ways:",
  "IS", "thing.robot", "undue hazard", consequence=_g413c,
  rows=["req.g413-a", "req.g413-a-chute", "limit.g413-b", "limit.g413-c", "req.g413-d-number", "req.g413-d-color",
        "limit.g413-e-bottom", "limit.g413-e-top", "req.g413-f"])
S("st.g413-a-1", "G413", "A. the ROBOT or anything it CONTROLS, e.g. a CORAL, contacts anything outside the FIELD except for MOMENTARY contact inside the CHUTE,",
  "MUST_NOT", "thing.robot", "contacts anything outside the FIELD", item="A", object=["zone.outside-field", "zone.chute:ANY", "ach.scoring-element-controlled"],
  demand=["CONTACT"], exceptions=[("LEFT_OUT", "contact inside the CHUTE"), ("ELSEWHERE", "MOMENTARY contact inside the CHUTE: its own row")],
  consequence=_g413c, when=["period.auto", "period.teleop"], rows=ids(G413_A[0]))
S("st.g413-a-2", "G413", "except for MOMENTARY contact inside the CHUTE", "MUST_NOT", "thing.robot", "contacts inside the CHUTE",
  item="A", object=["zone.chute:ANY"], demand=["CONTACT"], exceptions=[("EXCUSED", "MOMENTARY")], consequence=_g413c,
  when=["period.auto", "period.teleop"], rows=ids(G413_A[1]))
S("st.g413-b-1", "G413", "B. its BUMPERS fail such that a segment completely detaches,", "MUST", "ach.bumper-segment-detached",
  "detaches", item="B", measure="COUNT", number=num(None, "0", "items"), consequence=_g413c,
  when=["period.auto", "period.teleop"], rows=ids(G413_B, BUMPER_SEGMENT, SEGMENT_DETACHED))
S("st.g413-c-1", "G413", "C. a corner of its ROBOT PERIMETER is exposed,", "MUST", "ach.perimeter-corner-exposed", "exposed",
  item="C", measure="COUNT", number=num(None, "0", "items"), consequence=_g413c, when=["period.auto", "period.teleop"],
  rows=ids(G413_C, PERIM_CORNER, CORNER_EXPOSED))
S("st.g413-d-1", "G413", "D. its team number or ALLIANCE color are indeterminate,", "MUST_NOT", "thing.robot", "indeterminate",
  item="D", object=["ach.team-number-indeterminate", "ach.alliance-color-indeterminate"], demand=["STATE"], consequence=_g413c,
  when=["period.auto", "period.teleop"], rows=ids(*G413_D, NUMBER_UNCLEAR, COLOR_UNCLEAR))
S("st.g413-e-1", "G413", "E. its BUMPERS leave the BUMPER ZONE REPEATEDLY or for more than a MOMENTARY amount of time, or",
  "MUST", "thing.bumpers", "stay filling the BUMPER ZONE", item="E", measure="BOTTOM_ABOVE", number=num(None, "2 1/2", "in"),
  conditions=[("STATE", "REPEATEDLY or for more than a MOMENTARY amount of time (the tier)")], consequence=_g413c,
  when=["period.auto", "period.teleop"], rows=ids(G413_E[0]))
S("st.g413-e-2", "G413", "E. its BUMPERS leave the BUMPER ZONE REPEATEDLY or for more than a MOMENTARY amount of time, or",
  "MUST", "thing.bumpers", "stay filling the BUMPER ZONE", item="E", measure="TOP_ABOVE", number=num("5 3/4", None, "in"),
  consequence=_g413c, when=["period.auto", "period.teleop"], rows=ids(G413_E[1]))
S("st.g413-f-1", "G413", "F. its operation or design is dangerous or unsafe.", "MUST_NOT", "thing.robot", "dangerous",
  item="F", object=["ach.robot-dangerous"], demand=["STATE"], consequence=_g413c, when=["period.auto", "period.teleop"],
  rows=ids(G413_F, ROBOT_UNSAFE))
S("st.g413-2", "G413", "Examples of dangerous operation or designs that likely pose undue hazards include, but are not limited to: ... A. uncontrolled motion that cannot be stopped by the DRIVE TEAM, ... B. ROBOT parts “flailing” outside of the FIELD, ... C. ROBOTS dragging their battery, and ... D. ROBOTS that consistently extend outside the FIELD.",
  "IS", "ach.robot-dangerous", "examples (Pass 9 scenarios)", holds="WHILE", rows=ids(ROBOT_UNSAFE))

G414 = bumper_fill("limit.g414", "BUMPERS in the BUMPER ZONE", (R("G414"), R("R405")), PLAY, (tier(give(MINOR)),))
S("st.g414-1", "G414", "BUMPERS must be in the BUMPER ZONE (see R405).", "MUST", "thing.bumpers", "fill the BUMPER ZONE",
  measure="BOTTOM_ABOVE", number=num(None, "2 1/2", "in"), consequence=("STATED", "Violation: MINOR FOUL."),
  when=["period.auto", "period.teleop"], rows=ids(G414[0]))
S("st.g414-2", "G414", "BUMPERS must be in the BUMPER ZONE (see R405).", "MUST", "thing.bumpers", "fill the BUMPER ZONE",
  measure="TOP_ABOVE", number=num("5 3/4", None, "in"), consequence=("STATED", "Violation: MINOR FOUL."),
  when=["period.auto", "period.teleop"], rows=ids(G414[1]))
# READING: G414 "in the BUMPER ZONE (see R405)": R405 makes the BUMPERS fill the zone, so "in" is the fill pair
# (`patterns filling`), the play rule's own time and cost.

G415 = limit("limit.g415", "extension beyond the ROBOT PERIMETER", (R("G415"),), ROBOT, Measure.EXTENSION,
             most=ft(1, 6), reference=own(PERIMETER), when=PLAY, judged=Judge.OFFICIALS,
             allowance=(Excuse(all_of=(Allowance.DAMAGE, Allowance.NO_ADVANTAGE)),),
             cost=(tier(give(MINOR)), tier(give(MAJOR), if_any=(Trigger.GAINS_ADVANTAGE,))))
S("st.g415-1", "G415", "A ROBOT may not extend more than 1 ft. 6 in. (~45 cm) beyond the vertical projection of its ROBOT PERIMETER.",
  "MUST", "thing.robot", "extend", measure="EXTENSION", number=num(None, "18", "in"), object=["thing.robot-perimeter"],
  exceptions=[("EXCUSED", "due to damage and not used for strategic benefit")],
  consequence=("STATED", "Violation: MINOR FOUL, or MAJOR FOUL if the over-expansion is used for strategic benefit, including if it impedes or enables a scoring action."),
  when=["period.auto", "period.teleop"], rows=ids(G415))
S("st.g415-2", "G415", "If the over-expansion is due to damage and not used for strategic benefit, it is an exception to this rule, and no penalty is imposed.",
  "IS", "limit.g415", "excused", exceptions=[("EXCUSED", "due to damage and not used for strategic benefit")], rows=ids(G415))
S("st.g415-3", "G415", "Examples of compliant and non-compliant extensions are shown in Figure 7-2. ROBOT A violates this rule for having an extension that is too long, while ROBOTS B, C, and D do not violate this rule. ... The intent of this rule is to prevent piling on a punitive response to a ROBOT that’s already experienced hardship and not leveraging that hardship for gain.",
  "IS", "limit.g415", "examples (Pass 9 scenarios)", rows=ids(G415))

FIELD_DAMAGED = state("ach.field-damaged", "FIELD element damaged", (R("G416"),), Actor.ELEMENT, involves=(FIELD,),
                      nature=Nature.EVENT)
G416 = req("req.g416", "a ROBOT may not damage FIELD elements", (R("G416"),), ROBOT, Must.MUST_NOT, involves=(FIELD_DAMAGED,),
           demands=(Causes(change=FIELD_DAMAGED, within=(), prevents=False),), when=PLAY,
           cost=(tier(give(VERBAL)), tier(give(YELLOW), if_any=(Trigger.LATER_OFFENSE,)),
                 tier(give(DISABLED), if_any=(Trigger.OTHER_STATED,), stated="the Head REFEREE infers that additional damage is likely",
                      combine=Combine.ADD)))
_g416c = ("STATED", "Violation: VERBAL WARNING. If the Head REFEREE infers that additional damage is likely, DISABLED. YELLOW CARD for any subsequent damage during the event.")
S("st.g416-1", "G416", "A ROBOT may not damage FIELD elements.", "MUST_NOT", "thing.robot", "damage", object=["ach.field-damaged"],
  demand=["EFFECT"], consequence=_g416c, when=["period.auto", "period.teleop"], rows=ids(G416, FIELD_DAMAGED))
S("st.g416-2", "G416", "Corrective action (such as eliminating sharp edges, removing the damaging MECHANISM, and/or re-inspection) may be required before the ROBOT will be allowed to compete in subsequent MATCHES.",
  "IS", "req.g416", "corrective action (event)", scope="OUT_EVENT")

_g417 = (tier(give(MAJOR)), tier(give(YELLOW), if_any=(Trigger.REPEATED, Trigger.LONGER_THAN_MOMENTARY), combine=Combine.ADD),
         tier(give(DISABLED), if_any=(Trigger.OTHER_STATED,), stated="the Head REFEREE infers that damage is likely",
              combine=Combine.ADD))
_g417c = ("STATED", "Violation: MAJOR FOUL, plus YELLOW CARD if REPEATED, or longer than MOMENTARY. If the Head REFEREE infers that damage is likely, DISABLED.")
_field_not_cages = touch(A, ROBOT, (FIELD,), excludes=(anyc(CAGE),))
G417 = {k: req(f"req.g417-{k}", lbl, (R("G417"),), ROBOT, Must.MUST_NOT, conditions=(_field_not_cages,), when=PLAY, cost=_g417)
        for k, lbl in (("a", "grabbing FIELD elements"), ("b", "grasping FIELD elements"),
                       ("c", "attaching to FIELD elements"), ("d", "becoming entangled with FIELD elements"))}
G417["e"] = req("req.g417-e", "suspending from FIELD elements", (R("G417"),), ROBOT, Must.MUST_NOT,
                demands=(touch(A, ROBOT, (FIELD,), excludes=(anyc(CAGE),), support=Support.HANGING),), when=PLAY, cost=_g417)
for _k, _q in (("a", "A. grabbing,"), ("b", "B. grasping,"),
               ("c", "C. attaching to (including the use of a vacuum or hook fastener to anchor to the FIELD carpet),"),
               ("d", "D. becoming entangled with, and"), ("e", "E. suspending from.")):
    S(f"st.g417-{_k}-1", "G417", "A ROBOT is prohibited from the following interactions with FIELD elements with the exception of CAGES. ... " + _q,
      "MUST_NOT", "thing.robot", _q[3:].rstrip(",."), item=_k.upper(), object=["thing.field", "thing.cage:ANY"],
      conditions=[("CONTACT", "FIELD elements")] if _k != "e" else [], demand=["SUPPORT"] if _k == "e" else ["JUDGED"],
      exceptions=[("LEFT_OUT", "with the exception of CAGES")], consequence=_g417c, when=["period.auto", "period.teleop"],
      rows=ids(G417[_k]))
S("st.g417-2", "G417", "Corrective action (such as removing the offending MECHANISM, and/or re-inspection) may be required before the ROBOT will be allowed to compete in subsequent MATCHES.",
  "IS", "req.g417-a", "corrective action (event)", scope="OUT_EVENT")

G418 = req("req.g418", "in TELEOP no contact with an opponent's CAGE", (R("G418"),), ROBOT, Must.MUST_NOT,
           demands=(touch(A, ROBOT, (opp(CAGE),)),), when=(TELEOP,),
           cost=(tier(give(MAJOR)), tier(Deem(award=RP_AWARDS["barge-rp"], whom=Whom.OPPONENT_ALLIANCE, among=NA,
                                               at_violation=(), regardless=False), combine=Combine.ADD)))
# READING: G418 "is awarded the BARGE RP if a Qualification MATCH": the BARGE RP's Award is for Qualification MATCHES
# only, so the Deem gives nothing in a Playoff MATCH; no tier condition is needed for the match level.
S("st.g418-1", "G418", "In TELEOP, A ROBOT may not contact an opponent’s CAGE.", "MUST_NOT", "thing.robot", "contact",
  object=["thing.cage:OPPONENT"], demand=["CONTACT"],
  consequence=("STATED", "Violation: MAJOR FOUL and opposing ALLIANCE is awarded the BARGE RP if a Qualification MATCH."),
  when=["period.teleop"], rows=ids(G418))

G419 = req("req.g419", "no contact with the ANCHORS", (R("G419"),), ROBOT, Must.MUST_NOT,
           demands=(touch(A, ROBOT, (anyc(ANCHOR),)),), when=PLAY, allowance=(Allowance.INCONSEQUENTIAL,),
           cost=(tier(give(MAJOR)), tier(Cancel(achievements=(ON_SHALLOW, ON_DEEP), whom=Whom.VIOLATING_ROBOT,
                                                 which=CancelScope.WHOLE_MATCH), combine=Combine.ADD)))
S("st.g419-1", "G419", "A ROBOT may not contact the ANCHORS. Exceptions are granted for actions that are inconsequential.",
  "MUST_NOT", "thing.robot", "contact", object=["thing.anchor:ANY"], demand=["CONTACT"], exceptions=[("EXCUSED", "inconsequential")],
  consequence=("STATED", "Violation: MAJOR FOUL and the ROBOT is ineligible for CAGE points."),
  when=["period.auto", "period.teleop"], rows=ids(G419))
S("st.g419-2", "G419", "The intent of this rule is to disallow the use of the ANCHOR to ease the climbing challenge. ... Examples of contact with the ANCHOR that are considered inconsequential include, but are not limited to: ... Examples of contact with the ANCHOR that are considered consequential include, but are not limited to:",
  "IS", "req.g419", "examples (Pass 9 scenarios)", rows=ids(G419))

ALGAE_NOT_IN_NET = state("ach.algae-not-in-net", "ALGAE not scored in the NET", (R("G420"),), Actor.PIECE, involves=(ALGAE,),
                         conditions=(ins(ALGAE_IN_NET, False),))
G420 = (req("req.g420", "no contact with either NET or ALGAE scored in an opponent NET", (R("G420"),), ROBOT, Must.MUST_NOT,
            demands=(touch(A, ROBOT, (anyc(NET), opp(ALGAE_IN_NET))),), when=PLAY, cost=(tier(give(MAJOR)),)),
        req("req.g420-descore", "de-scoring opponent ALGAE from its NET", (R("G420"),), ROBOT, Must.MUST_NOT,
            involves=(opp(ALGAE_NOT_IN_NET),),
            demands=(Causes(change=opp(ALGAE_NOT_IN_NET), within=(), prevents=False),), when=PLAY,
            cost=(tier(Sanction(penalty=MAJOR, times=Times.PER_ITEM, whom=Whom.VIOLATING_ROBOT)),)))
# READING: G420 "Additional MAJOR FOUL for each opponent ALGAE de-scored": its own row, one violation per ALGAE
# (`patterns contact`); "either NET": Copy(NET, ANY).
S("st.g420-1", "G420", "A ROBOT may not contact either NET or any ALGAE scored in an opponent NET.", "MUST_NOT", "thing.robot",
  "contact", object=["thing.net:ANY", "ach.algae-scored-in-net:OPPONENT"], demand=["CONTACT"],
  consequence=("STATED", "Violation: MAJOR FOUL."), when=["period.auto", "period.teleop"], rows=ids(G420[0]))
S("st.g420-2", "G420", "Additional MAJOR FOUL for each opponent ALGAE de-scored.", "MUST_NOT", "thing.robot", "de-score",
  object=["ach.algae-not-in-net:OPPONENT"], demand=["EFFECT"], consequence=("STATED", "Additional MAJOR FOUL for each opponent ALGAE de-scored."),
  when=["period.auto", "period.teleop"], rows=ids(G420[1], ALGAE_NOT_IN_NET))

DEFENDING = state("ach.on-opponent-side", "on the opponent's side with BUMPERS fully beyond the BARGE ZONES", (R("G421"),),
                  Actor.ROBOT, conditions=(inzone(A, BUMPERS, ZoneTest.ENTIRELY_IN, opp(SIDE)),))
G421 = limit("limit.g421", "1 defender at a time", (R("G421"),), DEFENDING, Measure.COUNT, most=Count(1),
             per=(Per.EACH_ALLIANCE,), when=PLAY, judged=Judge.OFFICIALS,
             cost=(tier(give(MINOR, whom=Whom.VIOLATING_ALLIANCE),
                        give(MAJOR, times=Every(interval=Duration(3)), whom=Whom.VIOLATING_ALLIANCE)),))
S("st.g421-1", "G421", "No more than 1 ROBOT may be on the opponent’s side of the FIELD (i.e. containing the opponent REEF) with its BUMPERS fully outside and beyond the BARGE ZONES.",
  "MUST", "ach.on-opponent-side", "be on the opponent's side", measure="COUNT", number=num(None, "1", "items"),
  object=["zone.alliance-side-beyond-barge:OPPONENT"],
  consequence=("STATED", "Violation: MINOR FOUL, and for every 3 seconds in which the situation is not corrected, a MAJOR FOUL is assessed."),
  when=["period.auto", "period.teleop"], rows=ids(G421, DEFENDING))

# ---------------------------------------------------------------- 7.4.4 Opponent Interaction (G422-G428)
S744 = section("7.4.4", 70, "Note, G422, G423, G424 are mutually exclusive. A single ROBOT to ROBOT interaction which violates more than 1 of these rules results in the most punitive penalty, and only the most punitive penalty, being assessed.")
OUTSIDE_PARTS = part("thing.parts-outside-perimeter", "COMPONENTS outside the ROBOT PERIMETER, BUMPERS excluded", (R("G422"),),
                     (ROBOT,), leaves_out=(BUMPERS,), term=Blank.NOT_STATED)
OUTSIDE_PARTS_DIM = dim("dim.parts-outside-perimeter", "beyond the ROBOT PERIMETER", (R("G422"),), OUTSIDE_PARTS,
                        Measure.EXTENSION, least=Length(0), exact=EXACT, reference=own(PERIMETER))
G422 = req("req.g422", "initiating contact inside an opponent's ROBOT PERIMETER with a COMPONENT outside its own",
           (R("G422"),), ROBOT, Must.MUST_NOT,
           conditions=(touch(A, OUTSIDE_PARTS, (opp(ROBOT),), within=(opp(PERIMETER_ZONE),)),), when=PLAY,
           cost=(tier(give(MINOR)),))
# READING: G422 "initiate contact" (box: requires movement towards an opponent) is the officials' to see: no demand,
# the contact it needs in conditions (`patterns grab`); "a COMPONENT outside its ROBOT PERIMETER (except its
# BUMPERS)": parts picked out by where they are, less the BUMPERS (`patterns where they are`); "inside the vertical
# projection of the opponent's ROBOT PERIMETER": within that robot-owned zone, Copy OPPONENT.
S("st.g422-1", "G422", "A ROBOT may not use a COMPONENT outside its ROBOT PERIMETER (except its BUMPERS) to initiate contact with an opponent ROBOT inside the vertical projection of the opponent’s ROBOT PERIMETER.",
  "MUST_NOT", "thing.robot", "initiate contact", object=["thing.parts-outside-perimeter", "thing.robot:OPPONENT", "zone.robot-perimeter-projection:OPPONENT"],
  conditions=[("CONTACT", "a COMPONENT outside its ROBOT PERIMETER (except its BUMPERS) ... with an opponent ROBOT inside the vertical projection of the opponent’s ROBOT PERIMETER")],
  demand=["JUDGED"], consequence=("STATED", "Violation: MINOR FOUL."), when=["period.auto", "period.teleop"],
  rows=ids(G422, OUTSIDE_PARTS, OUTSIDE_PARTS_DIM, PERIMETER_ZONE))
S("st.g422-2", "G422", "For the purposes of this rule, “initiate contact” requires movement towards an opponent ROBOT. ... In a collision, it’s possible for both ROBOTS to initiate contact.",
  "IS", "req.g422", "initiate contact (judged)", rows=ids(G422))

IMPAIRED = state("ach.robot-damaged-or-impaired", "ROBOT damaged or functionally impaired", (R("G423"),), Actor.ROBOT,
                 nature=Nature.EVENT)
TIPPED = state("ach.robot-tipped-over", "ROBOT tipped over", (R("G423"), R("G424")), Actor.ROBOT)
_g423 = (tier(give(MAJOR), give(YELLOW)), tier(give(MAJOR), give(RED), if_any=(Trigger.OPPONENT_CANNOT_DRIVE,)))
_g423c = ("STATED", "Violation: MAJOR FOUL and YELLOW CARD, or if opponent ROBOT is unable to drive, then MAJOR FOUL and RED CARD.")
G423 = (req("req.g423-a", "deliberately damaging or functionally impairing an opponent ROBOT", (R("G423"),), ROBOT,
            Must.MUST_NOT, involves=(opp(IMPAIRED),), demands=(Causes(change=opp(IMPAIRED), within=(), prevents=False),),
            when=PLAY, allowance=(Allowance.UNINTENDED,), cost=_g423),
        req("req.g423-b", "damaging or impairing an opponent by initiating contact inside its ROBOT PERIMETER", (R("G423"),),
            ROBOT, Must.MUST_NOT, involves=(opp(IMPAIRED),),
            demands=(Causes(change=opp(IMPAIRED), within=(), prevents=False),),
            conditions=(touch(A, ROBOT, (opp(ROBOT),), excludes=(opp(TIPPED),), via=(CONTROLLED,),
                              within=(opp(PERIMETER_ZONE),)),), when=PLAY, cost=_g423))
# READING: G423 A "deliberately": unintended damage is excused (UNINTENDED); B "regardless of intent, by initiating
# contact ... inside the vertical projection of an opponent's ROBOT PERIMETER": the effect demanded, the contact it
# needs in conditions; "contact with a tipped-over opponent ROBOT, which is not perceived ... to be deliberate, is not
# a violation": contact with an opponent in that state is left out of B (deliberate cases fall under A).
S("st.g423-a-1", "G423", "A ROBOT may not damage or functionally impair an opponent ROBOT in either of the following ways: A. deliberately.",
  "MUST_NOT", "thing.robot", "damage or functionally impair", item="A", object=["ach.robot-damaged-or-impaired:OPPONENT"],
  demand=["EFFECT"], exceptions=[("EXCUSED", "deliberately (not deliberate: not this item)")], consequence=_g423c,
  when=["period.auto", "period.teleop"], rows=ids(G423[0], IMPAIRED))
S("st.g423-b-1", "G423", "B. regardless of intent, by initiating contact, either directly or transitively via a SCORING ELEMENT CONTROLLED by the ROBOT, inside the vertical projection of an opponent’s ROBOT PERIMETER.",
  "MUST_NOT", "thing.robot", "damage or functionally impair", item="B", object=["ach.robot-damaged-or-impaired:OPPONENT", "zone.robot-perimeter-projection:OPPONENT", "ach.scoring-element-controlled"],
  conditions=[("CONTACT", "by initiating contact ... inside the vertical projection of an opponent’s ROBOT PERIMETER")],
  demand=["EFFECT"], exceptions=[("LEFT_OUT", "contact with a tipped-over opponent ROBOT, which is not perceived by a REFEREE to be deliberate")],
  consequence=_g423c, when=["period.auto", "period.teleop"], rows=ids(G423[1], TIPPED))
S("st.g423-2", "G423", "Damage or functional impairment because of contact with a tipped-over opponent ROBOT, which is not perceived by a REFEREE to be deliberate, is not a violation of this rule.",
  "IS", "req.g423-b", "exception", rows=ids(G423[1]))
S("st.g423-3", "G423", "Examples of violations of this rule include, but are not limited to: ... Examples of functionally impairing another ROBOT include, but are not limited to: ... \"Unable to drive\" means that because of the incident, the DRIVER can no longer drive to a desired location in a reasonable time (generally).",
  "IS", "req.g423-a", "examples and 'unable to drive' (Trigger.OPPONENT_CANNOT_DRIVE)", rows=["Trigger.OPPONENT_CANNOT_DRIVE"])
S("st.g423-4", "G423", "At the conclusion of the MATCH, the Head REFEREE may elect to visually inspect a ROBOT to confirm violations of this rule made during a MATCH and remove the violation if the damage cannot be verified.",
  "IS", "req.g423-a", "officials' procedure", scope="OUT_EVENT")

_g424 = (tier(give(MAJOR), give(YELLOW)),
         tier(give(MAJOR), give(RED), if_any=(Trigger.CONTINUOUS, Trigger.OPPONENT_CANNOT_DRIVE)))
_g424c = ("STATED", "Violation: MAJOR FOUL and YELLOW CARD, or if CONTINUOUS or opponent ROBOT is unable to drive, then MAJOR FOUL and RED CARD.")
G424 = (req("req.g424-attach", "deliberately attaching to an opponent ROBOT", (R("G424"),), ROBOT, Must.MUST_NOT,
            conditions=(touch(A, ROBOT, (opp(ROBOT),)),), when=PLAY, allowance=(Allowance.UNINTENDED,), cost=_g424),
        req("req.g424-tip", "deliberately tipping an opponent ROBOT", (R("G424"),), ROBOT, Must.MUST_NOT,
            involves=(opp(TIPPED),), demands=(Causes(change=opp(TIPPED), within=(), prevents=False),), when=PLAY,
            allowance=(Allowance.UNINTENDED,), cost=_g424),
        req("req.g424-entangle", "deliberately entangling with an opponent ROBOT", (R("G424"),), ROBOT, Must.MUST_NOT,
            conditions=(touch(A, ROBOT, (opp(ROBOT),)),), when=PLAY, allowance=(Allowance.UNINTENDED,), cost=_g424))
for _k, _w, _d, _row in (("attach", "attach to", "JUDGED", G424[0]), ("tip", "tip", "EFFECT", G424[1]),
                         ("entangle", "entangle with", "JUDGED", G424[2])):
    S(f"st.g424-{_k}", "G424", "A ROBOT may not deliberately, attach to, tip, or entangle with an opponent ROBOT.", "MUST_NOT",
      "thing.robot", _w, object=["thing.robot:OPPONENT"] + (["ach.robot-tipped-over:OPPONENT"] if _k == "tip" else []),
      conditions=[("CONTACT", "an opponent ROBOT")] if _d == "JUDGED" else [], demand=[_d],
      exceptions=[("EXCUSED", "deliberately")], consequence=_g424c, when=["period.auto", "period.teleop"], rows=ids(_row))
S("st.g424-2", "G424", "Examples of violations of this rule include, but are not limited to: ... Tipping as an unintended consequence of normal ROBOT to ROBOT interaction, including single BUMPER to BUMPER hits that result in a ROBOT tipping, is not a violation of this rule.",
  "IS", "req.g424-tip", "examples (Pass 9 scenarios)", rows=ids(G424[1]))
G42X = Exclusive(id="exclusive.g422-g424", label="G422, G423, G424 mutually exclusive: only the most punitive",
                 sources=(S744,), rules=(G422, *G423, *G424))
S("st.7.4.4-1", "7.4.4", "Note, G422, G423, G424 are mutually exclusive. A single ROBOT to ROBOT interaction which violates more than 1 of these rules results in the most punitive penalty, and only the most punitive penalty, being assessed.",
  "IS", "exclusive.g422-g424", "only the most punitive", rows=ids(G42X))

# G425 PIN (probe P4; five timeline cases in scratch/pin_cases.py)
GL_PIN = gloss("PIN")
APART = state("ach.pin-apart", "separated by 6 ft. from the ROBOT it PINS", (R("G425"),), Actor.ROBOT, involves=(opp(ROBOT),))
MOVED = state("ach.pin-moved", "moved 6 ft. from where the PIN initiated", (R("G425"),), Actor.ROBOT)
PIN_DIMS = (dim("dim.pin-apart", "separated by at least 6 ft.", (R("G425"),), APART, Measure.DISTANCE, nominal=ft(6),
                least=ft(6), exact=EXACT, reference=OTHER),
            dim("dim.pin-moved", "moved 6 ft. from where the PIN initiated", (R("G425"),), MOVED, Measure.TRAVEL,
                nominal=ft(6), least=ft(6), exact=EXACT))
PIN = state("ach.pin", "PINNING", (R("G425"), GL_PIN), Actor.ROBOT, involves=(opp(ROBOT),),
            begun_by=(touch(A, ROBOT, (OTHER,), via=(CORAL, ALGAE)),),
            pauses=(Pause(on_any=(ins(APART),), resumed_by=(), mover=A, ends_after=UNB, ends_after_held=Duration(3)),
                    Pause(on_any=(ins(MOVED), ins(MOVED, who=OTHER)), resumed_by=(), mover=NA, ends_after=UNB,
                          ends_after_held=Duration(3))),
            ended_by=(ins(ThisState(side=Side.OPPONENT)),))
# READING: G425 PIN "preventing the movement of an opponent ROBOT by contact, either direct or transitive (such as
# against a FIELD element)": the contact begins the count (begun_by), with the PINNED robot (OTHER_ROBOT), through
# SCORING ELEMENTS too. Criterion A pauses once 6 ft. apart until the PINNING robot moves back (mover ACTOR) and ends
# the count once separated "for more than 3 seconds" (ends_after_held 3 s); criterion B pauses once either has
# moved 6 ft. until both are back (resumes when neither holds), and ends it after more than 3 s; C ends it for good.
G425 = limit("limit.g425", "PIN for more than 3 seconds", (R("G425"),), PIN, Measure.DURATION, most=Duration(3), when=PLAY,
             judged=Judge.OFFICIALS, cost=(tier(give(MINOR), give(MAJOR, times=Every(interval=Duration(3)))),))
G211_PIN = limit("limit.g211-pin", "PINNING in excess of 15 seconds", (R("G211"), R("G425")), PIN, Measure.DURATION,
                 most=Duration(15), when=PLAY, judged=Judge.OFFICIALS,
                 cost=(tier(give(YELLOW), choice=True), tier(give(RED), choice=True)))
_g425c = ("STATED", "Violation: MINOR FOUL, and for every 3 seconds in which the situation is not corrected, a MAJOR FOUL is assessed.")
S("st.g425-1", "G425", "A ROBOT may not PIN an opponent’s ROBOT for more than 3 seconds.", "MUST", "ach.pin", "PIN",
  measure="DURATION", number=num(None, "3", "s"), consequence=_g425c, when=["period.auto", "period.teleop"], rows=ids(G425))
S("st.g425-2", "G425", "A ROBOT is PINNING if it is preventing the movement of an opponent ROBOT by contact, either direct or transitive (such as against a FIELD element).",
  "IS", "ach.pin", "PINNING", object=["thing.robot:OPPONENT"], conditions=[("STARTS", "preventing the movement of an opponent ROBOT by contact, either direct or transitive")],
  holds="WHILE", rows=ids(PIN))
S("st.g425-a-1", "G425", "A PIN count ends once any of the following criteria below are met: ... A. the ROBOTS have separated by at least 6 ft. (~183 cm) from each other for more than 3 seconds,",
  "IS", "ach.pin-apart", "separated", item="A", measure="DISTANCE", number=num("6", None, "ft"), object=["thing.robot:OPPONENT"],
  holds="WHILE", rows=ids(APART, PIN_DIMS[0]))
S("st.g425-a-2", "G425", "For criteria A, the PIN count pauses once ROBOTS are separated by 6 ft. until either the PIN ends or the PINNING ROBOT moves back within 6 ft., at which point the PIN count is resumed.",
  "IS", "ach.pin", "pauses", item="A", object=["ach.pin-apart"],
  conditions=[("PAUSES", "once ROBOTS are separated by 6 ft."), ("RESUMES", "the PINNING ROBOT moves back within 6 ft."),
              ("ENDS", "separated ... for more than 3 seconds")], holds="WHILE", rows=ids(PIN))
S("st.g425-b-1", "G425", "B. either ROBOT has moved 6 ft. from where the PIN initiated for more than 3 seconds, or", "IS",
  "ach.pin-moved", "moved", item="B", measure="TRAVEL", number=num("6", None, "ft"), holds="WHILE", rows=ids(MOVED, PIN_DIMS[1]))
S("st.g425-b-2", "G425", "For criteria B, the PIN count pauses once either ROBOT has moved 6ft from where the PIN initiated until the PIN ends or until both ROBOTS move back within 6ft., at which point the PIN count is resumed.",
  "IS", "ach.pin", "pauses", item="B", object=["ach.pin-moved"],
  conditions=[("PAUSES", "once either ROBOT has moved 6ft from where the PIN initiated"), ("RESUMES", "both ROBOTS move back within 6ft."),
              ("ENDS", "moved 6 ft. ... for more than 3 seconds")], holds="WHILE", rows=ids(PIN))
S("st.g425-c-1", "G425", "C. the PINNING ROBOT gets PINNED.", "IS", "ach.pin", "ends", item="C", object=["ach.pin:OPPONENT"],
  conditions=[("ENDS", "the PINNING ROBOT gets PINNED")], holds="WHILE", rows=ids(PIN))
S("st.g425-3", "G425", "A team’s desired direction of travel is not a consideration when determining if a ROBOT is PINNED.",
  "IS", "ach.pin", "judged", holds="WHILE", rows=ids(PIN))
S("st.g211-4", "G211", "E. PINNING in excess of 15 seconds,", "MUST", "ach.pin", "pin", item="E", measure="DURATION",
  number=num(None, "15", "s"), consequence=("STATED", "Violation: YELLOW or RED CARD."), when=["period.auto", "period.teleop"],
  rows=ids(G211_PIN))
S("st.gloss-pin", "Glossary PIN", GLOSS["PIN"]["quote"], "IS", "ach.pin", "PIN",
  conditions=[("STARTS", "preventing the movement of an opponent ROBOT by contact")], holds="WHILE", rows=ids(PIN))

CLOSING_OFF = state("ach.closing-off-major-element", "working with partners to isolate or close off a major element of play",
                    (R("G426"),), Actor.ROBOT)
G426 = req("req.g426", "2 or more ROBOTS working together isolating or closing off a major element of MATCH play",
           (R("G426"),), ROBOT, Must.MUST_NOT, demands=(ins(CLOSING_OFF),),
           conditions=(Measured(subject=CLOSING_OFF, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ALLIANCE,),
                                least=Count(2), most=UNB, edges=Edges.ALLOWED),), when=PLAY,
           cost=(tier(give(MAJOR), give(MAJOR, times=Every(interval=Duration(3)))),))
S("st.g426-1", "G426", "2 or more ROBOTS that appear to a REFEREE to be working together may not isolate or close off any major element of MATCH play.",
  "MUST_NOT", "thing.robot", "isolate or close off", object=["ach.closing-off-major-element"],
  conditions=[("AMOUNT", "2 or more ROBOTS ... working together")], demand=["STATE"],
  consequence=("STATED", "Violation: MAJOR FOUL, and for every 3 seconds in which the situation is not corrected, a MAJOR FOUL is assessed."),
  when=["period.auto", "period.teleop"], rows=ids(G426, CLOSING_OFF))
S("st.g426-2", "G426", "Examples of violations of this rule include, but are not limited to: ... A single ROBOT blocking access to a particular area of the FIELD is not a violation of this rule. ... 2 ROBOTS independently playing defense on 2 opponent ROBOTS is not a violation of this rule.",
  "IS", "req.g426", "examples (Pass 9 scenarios)", rows=ids(G426))

IN_PROTECTED = state("ach.in-own-barge-or-reef-zone", "partially or fully inside its own BARGE ZONE or REEF ZONE", (R("G427"),),
                     Actor.ROBOT, conditions=(inzone(A, ROBOT, ZoneTest.PARTLY_IN, own(BARGE_ZONE), own(REEF_ZONE)),))
G427 = req("req.g427", "contact with an opponent inside its BARGE ZONE or REEF ZONE", (R("G427"),), ROBOT, Must.MUST_NOT,
           demands=(touch(A, ROBOT, (opp(IN_PROTECTED),), via=(CORAL, ALGAE)),), when=PLAY, cost=(tier(give(MAJOR)),))
S("st.g427-1", "G427", "A ROBOT may not contact, directly or transitively through a SCORING ELEMENT, an opponent ROBOT partially or fully inside the opponent’s BARGE ZONE or REEF ZONE regardless of who initiates contact.",
  "MUST_NOT", "thing.robot", "contact", object=["ach.in-own-barge-or-reef-zone:OPPONENT"], demand=["CONTACT"],
  consequence=("STATED", "Violation: MAJOR FOUL."), when=["period.auto", "period.teleop"], rows=ids(G427, IN_PROTECTED))
S("st.g427-2", "G427", "ROBOTS that contact each other while in their respective BARGE ZONES may result in a violation for both ALLIANCES",
  "IS", "req.g427", "example (Pass 9 scenario)", rows=ids(G427))

G428 = req("req.g428", "contact with an opponent on its CAGE in the last 20 seconds", (R("G428"),), ROBOT, Must.MUST_NOT,
           demands=(touch(A, ROBOT, (opp(TOUCHING_CAGE),), via=(CORAL, ALGAE)),), when=(LAST20,),
           cost=(tier(give(MAJOR)), tier(Deem(award=RP_AWARDS["barge-rp"], whom=Whom.OPPONENT_ALLIANCE, among=NA,
                                               at_violation=(), regardless=False), combine=Combine.ADD)))
S("st.g428-1", "G428", "A ROBOT may not contact, directly or transitively through a SCORING ELEMENT, an opponent ROBOT in contact with an opponent CAGE during the last 20 seconds regardless of who initiates contact.",
  "MUST_NOT", "thing.robot", "contact", object=["ach.robot-touching-own-cage:OPPONENT"], demand=["CONTACT"],
  consequence=("STATED", "Violation: MAJOR FOUL and the opponent ALLIANCE is awarded the BARGE RP"), when=["period.last-20"],
  rows=ids(G428))
S("st.g428-2", "G428", "an opponent ROBOT in contact with an opponent CAGE", "IS", "ach.g428-contacted-on-cage",
  "contacted on its CAGE (the partner exception of 6.5.2)", conditions=[("TIME", "during the last 20 seconds; still counts at the CAGE assessment")],
  holds="EVER_IN", rows=ids(G428_VICTIM))

# ---------------------------------------------------------------- 7.4.5 Human (G429-G435)
DRIVERS_COACHES = thing("thing.drivers-and-coaches", "DRIVERS and COACHES", (R("G429"),), ThingKind.GROUPING, Belonging.EACH_TEAM,
                        NA, (), members=(DRIVER, COACH))
HP_PARTLY_OUT = state("ach.human-player-partially-outside", "HUMAN PLAYER partially outside the ALLIANCE or PROCESSOR AREA",
                      (R("G429"),), Actor.PERSON, conditions=(
                          inzone(A, HP, ZoneTest.PARTLY_IN, own(ALLIANCE_AREA), own(PROC_AREA)),
                          inzone(A, HP, ZoneTest.NOT_ENTIRELY_IN, own(ALLIANCE_AREA), own(PROC_AREA))))
USING_OC = state("ach.using-operator-console", "using its OPERATOR CONSOLE", (R("G429"),), Actor.PERSON,
                 conditions=(touch(A, DRIVER, (own(OC),)),))
_g429_ok = (Allowance.SAFETY, Excuse(all_of=(Allowance.UNINTENDED, Allowance.MOMENTARY, Allowance.INCONSEQUENTIAL)))
_g429c = ("STATED", "Violation: MINOR FOUL")
G429 = {
    "a": req("req.g429-a", "DRIVERS and COACHES contact nothing outside their ALLIANCE AREA", (R("G429"),), DRIVERS_COACHES,
             Must.MUST_NOT, demands=(touch(A, DRIVERS_COACHES, (), excludes=(own(ALLIANCE_AREA),)),), when=PLAY,
             allowance=_g429_ok, cost=(tier(give(MINOR)),)),
    "b": req("req.g429-b", "a DRIVER uses the OPERATOR CONSOLE in its assigned DRIVER STATION", (R("G429"),), DRIVER, Must.MUST,
             demands=(inzone(A, DRIVER, ZoneTest.PARTLY_IN, own(DS_ZONE)),), conditions=(ins(USING_OC),), when=PLAY,
             allowance=_g429_ok, cost=(tier(give(MINOR)),)),
    "c": req("req.g429-c", "a HUMAN PLAYER contacts nothing outside its ALLIANCE AREA or PROCESSOR AREA", (R("G429"),), HP,
             Must.MUST_NOT, demands=(touch(A, HP, (), excludes=(own(ALLIANCE_AREA), own(PROC_AREA))),),
             conditions=(ins(HP_PARTLY_OUT, False),), when=PLAY, allowance=_g429_ok, cost=(tier(give(MINOR)),)),
    "d": req("req.g429-d", "a TECHNICIAN contacts nothing outside its designated area", (R("G429"),), TECH, Must.MUST_NOT,
             demands=(touch(A, TECH, (), excludes=(own(TECH_AREA),)),), when=PLAY, allowance=_g429_ok,
             cost=(tier(give(MINOR)),)),
}
# READING: G429-B "the DRIVER STATION to which they are assigned": each team's (EACH_TEAM); "use the OPERATOR CONSOLE
# in" it: while using its console the DRIVER is at its own DRIVER STATION (the box: within about half a DRIVER
# STATION width, judged). E "for a HUMAN PLAYER partially outside the ALLIANCE or PROCESSOR AREA": an exception for
# one situation of the person, a state held False in C's conditions (`patterns exception`). G: "inadvertent,
# MOMENTARY, and inconsequential" is one Excuse of three qualities.
for _k, _q, _subj, _obj, _d in (
        ("a", "A. DRIVERS and COACHES may not contact anything outside their ALLIANCE AREA,", "thing.drivers-and-coaches", ["zone.alliance-area:OWN"], "CONTACT"),
        ("b", "B. a DRIVER must use the OPERATOR CONSOLE in the DRIVER STATION to which they are assigned, as indicated on the team sign,", "thing.driver", ["zone.driver-station:OWN", "thing.operator-console:OWN"], "PLACE"),
        ("c", "C. a HUMAN PLAYER may not contact anything outside their ALLIANCE AREA or their PROCESSOR AREA, and", "thing.human-player", ["zone.alliance-area:OWN", "zone.processor-area:OWN"], "CONTACT"),
        ("d", "D. a TECHNICIAN may not contact anything outside their designated area.", "thing.technician", ["zone.technician-area:OWN"], "CONTACT")):
    S(f"st.g429-{_k}-1", "G429", "A DRIVE TEAM member must remain in their designated area as follows: ... " + _q,
      "MUST" if _k == "b" else "MUST_NOT", _subj, "remain in designated area", item=_k.upper(), object=_obj,
      conditions=[("STATE", "using the OPERATOR CONSOLE")] if _k == "b" else ([("STATE", "not partially outside (exception E)")] if _k == "c" else []),
      demand=[_d], exceptions=[("EXCUSED", "in cases concerning safety"), ("EXCUSED", "inadvertent, MOMENTARY, and inconsequential")],
      consequence=_g429c, when=["period.auto", "period.teleop"],
      rows=ids(G429[_k], *([DRIVERS_COACHES] if _k == "a" else []), *([USING_OC] if _k == "b" else [])))
S("st.g429-e-1", "G429", "E. for a HUMAN PLAYER partially outside the ALLIANCE or PROCESSOR AREA,", "IS",
  "ach.human-player-partially-outside", "exception", item="E", object=["zone.alliance-area:OWN", "zone.processor-area:OWN"],
  conditions=[("PLACE", "partially outside the ALLIANCE or PROCESSOR AREA")], holds="WHILE", rows=ids(HP_PARTLY_OUT))
S("st.g429-f-1", "G429", "F. in cases concerning safety, and", "IS", "req.g429-a", "excused", item="F",
  exceptions=[("EXCUSED", "safety")], rows=ids(*G429.values()))
S("st.g429-g-1", "G429", "G. for actions that are inadvertent, MOMENTARY, and inconsequential.", "IS", "req.g429-a", "excused",
  item="G", exceptions=[("EXCUSED", "inadvertent, MOMENTARY, and inconsequential")], rows=ids(*G429.values()))
S("st.g429-2", "G429", "An intent of item B is to prevent unsafe situations where long tethers to OPERATOR CONSOLE devices increase tripping hazards as the operator moves about the ALLIANCE AREA. ... a DRIVE TEAM member located more than approximately half a DRIVER STATION width away from their own DRIVER STATION while using their OPERATOR CONSOLE is likely violating this rule.",
  "IS", "req.g429-b", "guideline (judged)", rows=ids(G429["b"]))

OPERATOR = thing("thing.robot-operator", "person operating a ROBOT", (R("G430"),), ThingKind.PERSON, Belonging.EACH_TEAM)
COACH_STOP = state("ach.coach-activating-stop", "COACH activating their E-Stop or A-Stop", (R("G430"),), Actor.PERSON,
                   conditions=(touch(A, COACH, (own(ESTOP), own(ASTOP))),))
G430 = req("req.g430", "a ROBOT operated only by the DRIVERS and HUMAN PLAYERS of that team", (R("G430"),), ROBOT,
           Must.ONLY_THESE, among=(OPERATOR,), involves=(own(DRIVER), own(HP), own(COACH_STOP)), when=PLAY,
           cost=(tier(give(MAJOR)), tier(give(RED), if_any=(Trigger.LONGER_THAN_MOMENTARY,), combine=Combine.ADD)))
S("st.g430-1", "G430", "A ROBOT shall be operated only by the DRIVERS and/or HUMAN PLAYERS of that team.", "ONLY_THESE",
  "thing.robot", "operated by", among=["thing.robot-operator"], object=["thing.driver:OWN", "thing.human-player:OWN"],
  consequence=("STATED", "Violation: MAJOR FOUL. RED CARD if greater-than-MOMENTARY."), when=["period.auto", "period.teleop"],
  rows=ids(G430, OPERATOR))
S("st.g430-2", "G430", "A COACH activating their E-Stop or A-Stop is the exception to this rule.", "MAY", "thing.coach",
  "activate E-Stop or A-Stop", among=["thing.robot-operator"], object=["ach.coach-activating-stop:OWN"],
  when=["period.auto", "period.teleop"], rows=ids(G430, COACH_STOP))
S("st.g430-3", "G430", "Exceptions may be made before a MATCH for major conflicts, e.g. religious holidays, major testing, transportations issues, etc.",
  "IS", "req.g430", "event exceptions", scope="OUT_EVENT")

G431 = req("req.g431", "a DRIVE TEAM member may not extend into the CHUTE", (R("G431"),), DRIVE_TEAM, Must.MUST_NOT,
           demands=(inzone(A, DRIVE_TEAM, ZoneTest.PARTLY_IN, own(CHUTE)),), when=PLAY, cost=(tier(give(MINOR)),))
S("st.g431-1", "G431", "A DRIVE TEAM member may not extend into the CHUTE.", "MUST_NOT", "thing.drive-team", "extend into",
  object=["zone.chute:OWN"], demand=["PLACE"], consequence=("STATED", "Violation: MINOR FOUL."),
  when=["period.auto", "period.teleop"], rows=ids(G431))

G432 = req("req.g432", "deliberately using a SCORING ELEMENT to ease or amplify a FIELD challenge (people)", (R("G432"),),
           DRIVE_TEAM, Must.MUST_NOT, involves=(SCORING_ELEMENT, FIELD), when=PLAY, cost=(tier(give(MAJOR)),))
S("st.g432-1", "G432", "A DRIVE TEAM member may not deliberately use a SCORING ELEMENT in an attempt to ease or amplify a challenge associated with a FIELD element.",
  "MUST_NOT", "thing.drive-team", "use a SCORING ELEMENT", object=["thing.scoring-element", "thing.field"], demand=["JUDGED"],
  consequence=("STATED", "Violation: MAJOR FOUL."), when=["period.auto", "period.teleop"], rows=ids(G432))
S("st.g432-2", "G432", "A. a HUMAN PLAYER uses an ALGAE to disrupt an opponent ROBOT", "IS", "req.g432", "example", rows=ids(G432))

# READING (amended, WP4): 5.6.2 "A 55° sloped tunnel, called the CHUTE, leads to the opening in the CORAL STATION":
# CORAL passes through the CHUTE, then the opening. 6.3.4.1 "a CORAL not pre-loaded in a ROBOT is staged with CORAL
# in the corresponding ALLIANCE AREA" and "remaining CORAL are split evenly behind each CORAL STATION": it leaves from
# the own ALLIANCE AREA.
# READING (amended, B2): the DRIVER's way is open in TELEOP only. DRIVERS are staged "in their ALLIANCE AREA and behind
# the HUMAN STARTING LINE" (6.3.1 E, l.1178, p. 43), not in a CORAL STATION AREA, and G401 "In AUTO, each DRIVE TEAM
# member must remain in their staged areas" (l.1888, p. 65); G402's exception is only "A HUMAN PLAYER feeding CORAL to
# a ROBOT" (l.1898, p. 65).
ROUTE_CORAL = tuple(Route(id=f"route.coral-through-coral-station-{k}", label=f"CORAL introduced through the CORAL STATION by a {who.label}",
                          sources=(R("G433"), S562, S6341), pieces=(CORAL,), from_place=own(ALLIANCE_AREA), to_place=FIELD,
                          through=(own(CHUTE), own(CS_OPENING)), moved_by=who, during=during, takes=NS)
                    for k, who, during in (("human-player", HP, PLAY), ("driver", DRIVER, (TELEOP,))))
# READING (amended, WP4): G404 "In AUTO, a HUMAN PLAYER may not enter ALGAE onto the field" and G433-B "ALGAE may only
# be entered onto the FIELD by a HUMAN PLAYER in their PROCESSOR AREA": this way is open in TELEOP only.
ROUTE_ALGAE_PA = Route(id="route.algae-from-processor-area", label="ALGAE entered by a HUMAN PLAYER in its PROCESSOR AREA",
                       sources=(R("G433"), R("G404")), pieces=(ALGAE,), from_place=own(PROC_AREA), to_place=FIELD, through=(),
                       moved_by=HP, during=(TELEOP,), takes=NS)
G433 = (req("req.g433-a", "CORAL only through the CORAL STATION by a HUMAN PLAYER or DRIVER", (R("G433"),), DRIVE_TEAM,
            Must.ONLY_THESE, among=(CORAL,), involves=ROUTE_CORAL, when=PLAY, cost=(tier(give(MAJOR)),)),
        req("req.g433-b", "ALGAE only by a HUMAN PLAYER in its PROCESSOR AREA", (R("G433"),), DRIVE_TEAM, Must.ONLY_THESE,
            among=(ALGAE,), involves=(ROUTE_ALGAE_PA,), when=PLAY, cost=(tier(give(MAJOR)),)))
S("st.g433-a-1", "G433", "SCORING ELEMENTS may only be entered onto the FIELD as follows: ... A. CORAL may only be introduced to the FIELD by a HUMAN PLAYER or DRIVER through the CORAL STATION and",
  "ONLY_THESE", "thing.drive-team", "introduce CORAL", item="A", among=["piece.coral"],
  object=["route.coral-through-coral-station-human-player", "route.coral-through-coral-station-driver"],
  consequence=("STATED", "Violation: MAJOR FOUL."), when=["period.auto", "period.teleop"], rows=ids(G433[0], *ROUTE_CORAL))
S("st.g433-b-1", "G433", "B. ALGAE may only be entered onto the FIELD by a HUMAN PLAYER in their PROCESSOR AREA.", "ONLY_THESE",
  "thing.drive-team", "enter ALGAE", item="B", among=["piece.algae"], object=["route.algae-from-processor-area"],
  consequence=("STATED", "Violation: MAJOR FOUL."), when=["period.auto", "period.teleop"], rows=ids(G433[1], ROUTE_ALGAE_PA))

G434 = req("req.g434", "COACHES may not touch SCORING ELEMENTS", (R("G434"),), COACH, Must.MUST_NOT,
           demands=(touch(A, COACH, (CORAL, ALGAE)),), when=PLAY, allowance=(Allowance.SAFETY,), cost=(tier(give(MINOR)),))
S("st.g434-1", "G434", "COACHES may not touch SCORING ELEMENTS, unless for safety purposes.", "MUST_NOT", "thing.coach", "touch",
  object=["piece.coral", "piece.algae"], demand=["CONTACT"], exceptions=[("EXCUSED", "for safety purposes")],
  consequence=("STATED", "Violation: MINOR FOUL."), when=["period.auto", "period.teleop"], rows=ids(G434))

ALGAE_MOVING = state("ach.algae-being-moved-or-entered", "ALGAE a HUMAN PLAYER is making a good-faith effort to immediately move or enter",
                     (R("G435"),), Actor.PIECE, involves=(ALGAE,), conditions=(touch(A, ALGAE, (own(HP),)),))
# READING (amended, E1): terms NOT_STATED for G435's four piece states (stored in the PROCESSOR AREA, in a holder, at
# the end of the exit ramp, stored elsewhere): the answers now name them (limits.piece_counts lists storage limits
# on anyone), and G435 (p. 73, l.2297) only uses the words inside a numbered rule; no glossary entry or section defines them.
ALGAE_STORED = state("ach.algae-stored-in-processor-area", "ALGAE stored in the PROCESSOR AREA", (R("G435"),), Actor.PIECE,
                     involves=(ALGAE,), conditions=(inzone(A, ALGAE, ZoneTest.ENTIRELY_IN, own(PROC_AREA)),
                                                    ins(ALGAE_MOVING, False)), term=Blank.NOT_STATED)
ALGAE_IN_HOLDER = state("ach.algae-in-processor-holder", "ALGAE in a holder on top of the PROCESSOR", (R("G435"),), Actor.PIECE,
                        involves=(ALGAE,), conditions=(touch(A, ALGAE, (own(PROC_HOLDER),), support=Support.SOME),),
                        term=Blank.NOT_STATED)
ALGAE_AT_RAMP = state("ach.algae-at-exit-ramp-end", "ALGAE at the end of the PROCESSOR exit ramp", (R("G435"),), Actor.PIECE,
                      involves=(ALGAE,), conditions=(touch(A, ALGAE, (own(PROC_RAMP_END),), support=Support.SOME),),
                      term=Blank.NOT_STATED)
ALGAE_STORED_ELSEWHERE = state("ach.algae-stored-elsewhere", "ALGAE stored in the PROCESSOR AREA elsewhere", (R("G435"),),
                               Actor.PIECE, involves=(ALGAE,),
                               conditions=(ins(ALGAE_STORED), ins(ALGAE_IN_HOLDER, False), ins(ALGAE_AT_RAMP, False)),
                               term=Blank.NOT_STATED)
_g435 = (tier(Sanction(penalty=MAJOR, times=Times.PER_ITEM_OVER_LIMIT, whom=Whom.VIOLATING_ALLIANCE)),)
G435 = (limit("limit.g435", "store more than 4 ALGAE in the PROCESSOR AREA", (R("G435"),), ALGAE_STORED, Measure.COUNT,
              most=Count(4), per=(Per.EACH_ALLIANCE,), when=PLAY, judged=Judge.OFFICIALS, cost=_g435),
        limit("limit.g435-locations", "ALGAE stored only in the holders and at the end of the exit ramp", (R("G435"),),
              ALGAE_STORED_ELSEWHERE, Measure.COUNT, most=Count(0), per=(Per.EACH_ALLIANCE,), when=PLAY,
              judged=Judge.OFFICIALS, cost=_g435),
        limit("limit.g435-holders", "3 in the holders on top of the PROCESSOR", (R("G435"),), ALGAE_IN_HOLDER, Measure.COUNT,
              most=Count(3), per=(Per.EACH_ALLIANCE,), when=PLAY, judged=Judge.OFFICIALS, cost=_g435),
        limit("limit.g435-ramp", "1 at the end of the PROCESSOR exit ramp", (R("G435"),), ALGAE_AT_RAMP, Measure.COUNT,
              most=Count(1), per=(Per.EACH_ALLIANCE,), when=PLAY, judged=Judge.OFFICIALS, cost=_g435))
G435_X = Exclusive(id="exclusive.g435", label="one additional ALGAE is charged once", sources=(R("G435"),), rules=G435)
# READING: G435 "store": ALGAE in the PROCESSOR AREA that a HUMAN PLAYER is not moving or entering (the exception, a
# piece state held False); "3 in the holders ... 1 at the end of the exit ramp": a Limit per bound (the total, each
# place, elsewhere most 0), each per item over, and ONE Exclusive so one additional ALGAE is charged once
# (`patterns overlap`; first written without the place Limits and the Exclusive, found by reading that pattern later).
S("st.g435-1", "G435", "HUMAN PLAYERS may not store more than 4 ALGAE in the PROCESSOR AREA.", "MUST",
  "ach.algae-stored-in-processor-area", "store", measure="COUNT", number=num(None, "4", "items"), object=["zone.processor-area:OWN"],
  exceptions=[("LEFT_OUT", "HUMAN PLAYERS making a good-faith effort to immediately move or enter additional ALGAE")],
  consequence=("STATED", "Violation: MAJOR FOUL per additional ALGAE."), when=["period.auto", "period.teleop"],
  rows=ids(G435[0], ALGAE_STORED, ALGAE_MOVING))
S("st.g435-2", "G435", "ALGAE can only be stored in the following locations: ... A. 3 in the holders on top of the PROCESSOR, and ... B. 1 at the end of the PROCESSOR exit ramp",
  "MUST", "ach.algae-stored-elsewhere", "stored elsewhere", measure="COUNT", number=num(None, "0", "items"),
  object=["thing.processor-algae-holder:OWN", "thing.processor-exit-ramp-end:OWN"],
  consequence=("STATED", "Violation: MAJOR FOUL per additional ALGAE."), when=["period.auto", "period.teleop"],
  rows=ids(G435[1], G435[2], G435[3], G435_X, ALGAE_IN_HOLDER, ALGAE_AT_RAMP, ALGAE_STORED_ELSEWHERE, PROC_HOLDER, PROC_RAMP_END))
S("st.g435-3", "G435", "HUMAN PLAYERS making a good-faith effort to immediately move or enter additional ALGAE is an exception to this rule.",
  "IS", "ach.algae-being-moved-or-entered", "exception", holds="WHILE", rows=ids(ALGAE_MOVING))

# ================================================================ Section 8: ROBOT construction rules
# ---- definitions (section 8 introduction, glossary) and holders the tables count on (Pass 5 items, written before
# any item table: rows point only at earlier rows)
S8I = section("8 (introduction)", 75, "ROBOTS are made up of COMPONENTS and MECHANISMS. ... A COTS item must be a standard (i.e. not custom order) part commonly available from a VENDOR for all teams for purchase. To be a COTS item, the COMPONENT or MECHANISM must be in an unaltered, unmodified state (with the exception of installation or modification of any software). ... A FABRICATED ITEM is any COMPONENT or MECHANISM that has been altered, built, cast, constructed, concocted, created, cut, heat treated, machined, manufactured, modified, painted, produced, surface coated, or conjured partially or completely into the final form in which it will be used on the ROBOT.")
MECHANISM = part("thing.mechanism", "MECHANISM", (S8I, gloss("MECHANISM")), (ROBOT,))
MAJOR_MECH = part("thing.major-mechanism", "MAJOR MECHANISM", (R("I101"), gloss("MAJOR MECHANISM")), (ROBOT,))
SOFTWARE = part("thing.robot-software", "ROBOT software and designs", (R("R301"), R("R303")), (ROBOT,))
COTS = state("ach.cots", "COTS item", (S8I, gloss("COTS")), Actor.PART, involves=(COMPONENT,), judged=Judge.INSPECTORS)
FABRICATED = state("ach.fabricated-item", "FABRICATED ITEM", (S8I, gloss("FABRICATED ITEM")), Actor.PART,
                   involves=(COMPONENT,), judged=Judge.INSPECTORS)
KOP_ITEM = state("ach.kop-item", "item in the Kit of Parts (KOP)", (S8I, gloss("KOP")), Actor.PART, involves=(COMPONENT,),
                 judged=Judge.INSPECTORS)
# READING: COTS, FABRICATED ITEM and KOP are qualities of each item that INSPECTORS judge from its history and source
# (a VENDOR's criteria A-D, the Kickoff checklists): part states with no conditions; the definitions stay in the quote.
S("st.8i-1", "8 (introduction)", "ROBOTS are made up of COMPONENTS and MECHANISMS.", "IS", "thing.mechanism", "is", rows=ids(MECHANISM))
S("st.8i-2", "8 (introduction)", "A COTS item must be a standard (i.e. not custom order) part commonly available from a VENDOR for all teams for purchase. To be a COTS item, the COMPONENT or MECHANISM must be in an unaltered, unmodified state (with the exception of installation or modification of any software).",
  "IS", "ach.cots", "COTS", holds="WHILE", rows=ids(COTS))
S("st.8i-3", "8 (introduction)", "A FABRICATED ITEM is any COMPONENT or MECHANISM that has been altered, built, cast, constructed, concocted, created, cut, heat treated, machined, manufactured, modified, painted, produced, surface coated, or conjured partially or completely into the final form in which it will be used on the ROBOT.",
  "IS", "ach.fabricated-item", "FABRICATED ITEM", holds="WHILE", rows=ids(FABRICATED))
S("st.8i-4", "8 (introduction)", "The KOP is the collection of items listed on the current season’s Kickoff Kit Checklists, distributed to the team via FIRST Choice in the current season, or paid for completely (except shipping) with a Product Donation Voucher (PDV) from the current season.",
  "IS", "ach.kop-item", "KOP", holds="WHILE", rows=ids(KOP_ITEM))
S("st.8i-5", "8 (introduction)", "A VENDOR is a legitimate business source for COTS items that satisfies all the following criteria:", "IS",
  "ach.cots", "VENDOR criteria A-D (judged)", holds="WHILE", rows=ids(COTS))
S("st.gloss-mechanism", "Glossary MECHANISM", GLOSS["MECHANISM"]["quote"], "IS", "thing.mechanism", "is", rows=ids(MECHANISM))
S("st.gloss-cots", "Glossary COTS", GLOSS["COTS"]["quote"], "IS", "ach.cots", "is", holds="WHILE", rows=ids(COTS))
S("st.gloss-fabricated", "Glossary FABRICATED ITEM", GLOSS["FABRICATED ITEM"]["quote"], "IS", "ach.fabricated-item", "is", holds="WHILE", rows=ids(FABRICATED))
S("st.gloss-kop", "Glossary KOP", GLOSS["KOP"]["quote"], "IS", "ach.kop-item", "is", holds="WHILE", rows=ids(KOP_ITEM))
S("st.gloss-major-mechanism", "Glossary MAJOR MECHANISM", GLOSS["MAJOR MECHANISM"]["quote"], "IS", "thing.major-mechanism", "is",
  rows=ids(MAJOR_MECH))

# Holders (Tables 8-2, 8-3, 8-4 count per device, per breaker, per circuit): each written before its items.
PD = part("thing.power-distribution-device", "power distribution device (PDP, PDP 2.0 or PDH)", (R("R609"),), (ROBOT,), Count(1))
PDP = part("thing.pdp", "CTR Electronics Power Distribution Panel (PDP)", (R("R609"),), (ROBOT,))
PDP2 = part("thing.pdp2", "CTR Electronics Power Distribution Panel 2.0 (PDP 2.0)", (R("R609"),), (ROBOT,))
PDH = part("thing.pdh", "REV Robotics Power Distribution Hub (PDH)", (R("R609"),), (ROBOT,))
CIRCUIT = part("thing.branch-circuit", "branch circuit", (R("R610"), R("R621")), (ROBOT,))
PDH_FUSED = part("thing.pdh-non-switchable-fused-channel", "PDH non-switchable fused channel", (R("R615"), R("R617")), (PDH,), Count(3))
PDP2_CHANNEL = part("thing.pdp2-channel", "PDP 2.0 channel", (R("R615"), R("R617")), (PDP2,), Count(24))
PDP_RIO_TERMINALS = part("thing.pdp-roborio-terminals", "dedicated roboRIO supply terminals at the end of the PDP", (R("R615"),),
                         (PDP,), Count(1))
PDP_VRM_TERMINALS = part("thing.pdp-vrm-pcm-terminals", "designated supply terminals at the end of the PDP (VRM/PCM/RPM/radio)",
                         (R("R617"),), (PDP,), Count(1))
PD_TERMINAL = part("thing.pd-terminal", "terminal on the PDP/PDP2.0/PDH", (R("R618"),), (PDP, PDP2, PDH))
BREAKER = part("thing.circuit-breaker", "circuit breaker protecting a branch circuit", (R("R621"),),
               (CIRCUIT, PDP, PDP2, PDH, PDH_FUSED, PDP2_CHANNEL))
FUSE = part("thing.fuse", "fuse protecting a branch circuit", (R("R620"), R("R621")),
            (CIRCUIT, PDP, PDP2, PDH, PDH_FUSED, PDP2_CHANNEL))
WIRE = part("thing.wire", "wire", (R("R622"), R("R618")), (CIRCUIT, PD_TERMINAL))
MC = part("thing.motor-controller", "motor controller", (R("R504"), R("R505")), (CIRCUIT,))
RELAY = part("thing.relay-module", "relay module", (R("R504"), R("R505")), (CIRCUIT,))
PCTRL = part("thing.pneumatics-controller", "pneumatics controller (PCM or PH)", (R("R504"), R("R505")), (CIRCUIT,))
PC_CHANNEL = part("thing.pneumatics-controller-channel", "pneumatics controller channel", (R("R505"),), (PCTRL,))
SERVO_CTRL = part("thing.servo-controller", "servo controller", (R("R504"),), (CIRCUIT,))
S("st.r505-holders", "R505", "Each power regulating device may control electrical loads per Table 8-2.", "IS", "thing.motor-controller",
  "holds loads", rows=ids(MC, RELAY, PCTRL, PC_CHANNEL))
S("st.r621-holders", "R621", "Each branch circuit must be protected by 1 and only 1 circuit breaker or fuse on the PDP/PDP2.0/PDH per Table 8-3.",
  "IS", "thing.branch-circuit", "holds", rows=ids(CIRCUIT, BREAKER, FUSE))
S("st.r615-holders", "R615", "the terminals of 1 of the non-switchable fused channels on the PDH (20,21,22) with a 10A fuse or circuit breaker installed in the associated fuse holder, or",
  "IS", "thing.pdh-non-switchable-fused-channel", "channels", rows=ids(PDH_FUSED, PDP2_CHANNEL, PDP_RIO_TERMINALS))
S("st.r617-holders", "R617", "the designated supply terminals at the end of the PDP, as shown in Figure 8-13.", "IS",
  "thing.pdp-vrm-pcm-terminals", "terminals", rows=ids(PDP_VRM_TERMINALS))
S("st.r618-holders", "R618", "Only 1 wire shall be connected to each terminal on the PDP/PDP2.0/PDH.", "IS", "thing.pd-terminal",
  "terminals", rows=ids(PD_TERMINAL, WIRE))

# ---------------------------------------------------------------- 8.1 General ROBOT Design (R101-R105)
INSP = (Stage.INSPECTION,)
MINOR_PROTRUSION = part("thing.minor-protrusion", "minor protrusion (bolt heads, fastener ends, weld beads, rivets ...)",
                        (R("R101"),), (ROBOT,), term=Blank.NOT_STATED)
PROTRUSION_DIM = dim("dim.minor-protrusion", "minor protrusions no greater than 1/4 in.", (R("R101"),), MINOR_PROTRUSION,
                     Measure.EXTENSION, most=inch(Fraction(1, 4)), exact=EXACT, reference=own(PERIMETER))
PERIM_ARTICULATED = state("ach.perimeter-element-articulated", "ROBOT PERIMETER element that is articulated or not fixed",
                          (R("R101"),), Actor.PART, involves=(PERIMETER,), judged=Judge.INSPECTORS)
R101 = (limit("limit.r101-perimeter", "the ROBOT (excluding BUMPERS) has a ROBOT PERIMETER", (R("R101"),), PERIMETER,
              Measure.COUNT, least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,), conditions=(ins(STARTING_CONFIG),)),
        limit("limit.r101-fixed", "ROBOT PERIMETER of fixed, non-articulated structural elements", (R("R101"),),
              PERIM_ARTICULATED, Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,)))
# READING: R101 "contained within the BUMPER ZONE": where the PERIMETER is taken (the glossary: "the part of a ROBOT
# contained within the BUMPER ZONE"; the box: a string wrapped at the BUMPER ZONE), not a further bound.
S("st.r101-1", "R101", "The ROBOT (excluding BUMPERS) must have a ROBOT PERIMETER, contained within the BUMPER ZONE and established while in the ROBOT’S STARTING CONFIGURATION",
  "MUST", "thing.robot-perimeter", "have", measure="COUNT", number=num("1", "1", "items"), conditions=[("STATE", "in the ROBOT’S STARTING CONFIGURATION")],
  when=["INSPECTION"], rows=ids(R101[0], ROBOT_LESS_BUMPERS))
S("st.r101-2", "R101", "that is comprised of fixed, non-articulated structural elements of the ROBOT.", "MUST",
  "ach.perimeter-element-articulated", "fixed", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R101[1], PERIM_ARTICULATED))
S("st.r101-3", "R101", "Minor protrusions no greater than ¼ in. (~6 mm) such as bolt heads, fastener ends, weld beads, and rivets are not considered part of the ROBOT PERIMETER.",
  "IS", "thing.minor-protrusion", "not part of the ROBOT PERIMETER", measure="EXTENSION", number=num(None, "1/4", "in"),
  rows=ids(MINOR_PROTRUSION, PROTRUSION_DIM))
S("st.r101-4", "R101", "To determine the ROBOT PERIMETER, wrap a piece of string around the outer most parts of the ROBOT (excluding BUMPERS) at the BUMPER ZONE described in R405 and pull it taut. The string outlines the ROBOT PERIMETER.",
  "IS", "thing.robot-perimeter", "how it is found", object=["thing.robot-perimeter"], rows=ids(R101[0]))

START_MINOR_PROTRUSION = part("thing.start-minor-protrusion",
                              "starting protrusion minor in extension and cross-sectional area",
                              (R("R102"),), (ROBOT,), term=Blank.NOT_STATED)
ROBOT_CORE = part("thing.robot-less-bumpers-and-protrusions", "ROBOT, BUMPERS and minor protrusions excluded", (R("R102"),),
                  (ROBOT,), Count(1), leaves_out=(BUMPERS, START_MINOR_PROTRUSION), term=Blank.NOT_STATED)
R102 = limit("limit.r102", "STARTING CONFIGURATION: no overhang beyond the ROBOT PERIMETER", (R("R102"), R("G303")),
             ROBOT_CORE, Measure.EXTENSION, most=Length(0), reference=own(PERIMETER), conditions=(ins(STARTING_CONFIG),),
             when=(Stage.MATCH_START,))
S("st.r102-1", "R102", "In the STARTING CONFIGURATION (the physical configuration in which a ROBOT starts a MATCH), no part of the ROBOT shall extend outside the vertical projection of the ROBOT PERIMETER, with the exception of its BUMPERS and minor protrusions such as bolt heads, fastener ends, rivets, cable ties, etc.",
  "MUST", "thing.robot-less-bumpers-and-protrusions", "extend", measure="EXTENSION", number=num(None, "0", "in"),
  conditions=[("STATE", "In the STARTING CONFIGURATION")], exceptions=[("LEFT_OUT", "its BUMPERS and minor protrusions")],
  when=["MATCH_START"], rows=ids(R102, ROBOT_CORE))
S("st.g303-g-3", "G303", "G. it’s confined to its STARTING CONFIGURATION (reference R102 and R104), and", "MUST",
  "thing.robot-less-bumpers-and-protrusions", "confined", item="G", measure="EXTENSION", number=num(None, "0", "in"),
  conditions=[("STATE", "its STARTING CONFIGURATION")], consequence=_g303c, when=["MATCH_START"], rows=ids(R102))
S("st.r102-2", "R102", "If a ROBOT is designed as intended and each side is pushed up against a vertical wall (in STARTING CONFIGURATION and with BUMPERS removed), only the ROBOT PERIMETER (or minor protrusions) will be in contact with the wall. ... If a ROBOT uses interchangeable MECHANISMS per I103, Teams should be prepared to show compliance with this rule and R105 in all configurations.",
  "IS", "limit.r102", "how it is checked (Pass 9 scenario)", rows=ids(R102))
S("st.r102-3", "R102", "The allowance for minor protrusions in this rule is intended to allow protrusions that are both minor in extension from the ROBOT PERIMETER and cross-sectional area.",
  "IS", START_MINOR_PROTRUSION.id, "minor in extension and cross-sectional area", rows=ids(START_MINOR_PROTRUSION))

# READING (amended): roles: BATTERY (R103 B names the battery's half of the Anderson pair with it: "ROBOT battery and
# its associated half of the Anderson cable quick connect/disconnect pair"; here a part of the battery, so it plays no
# BATTERY_CONNECTOR, a role for a half the rules name apart) and LOCATION_TAG (R103 C); no defined term for them.
BATTERY = part("thing.robot-battery", "ROBOT battery", (R("R103"), R("R601")), (ROBOT,), Count(1),
               term=Blank.NOT_STATED, roles=(PartRole.BATTERY,))
BATTERY_CONNECTOR = part("thing.battery-anderson-half", "battery's half of the Anderson quick connect pair", (R("R103"),), (BATTERY,),
                         term=Blank.NOT_STATED)
BATTERY_LEADS = part("thing.battery-leads", "battery cable, up to 12 in. per leg, with lugs, bolts and insulation", (R("R103"),),
                     (BATTERY,))
BATTERY_LEADS_DIM = dim("dim.battery-leads-length", "no more than 12 in. of cable per leg", (R("R103"),), BATTERY_LEADS,
                        Measure.LENGTH, most=inch(12), exact=EXACT)
LOCATION_TAG = part("thing.event-location-tag", "tag used for location detection systems provided by the event", (R("R103"), R("R707")),
                    (ROBOT,), term=Blank.NOT_STATED, roles=(PartRole.LOCATION_TAG,))
R103 = limit("limit.r103", "ROBOT weight", (R("R103"),), ROBOT, Measure.MASS, most=Mass(115, "lb"),
             excludes=(BUMPERS, BATTERY, LOCATION_TAG))
# READING: R103 B "battery and its associated half of the Anderson ... (including no more than 12 in. of cable per
# leg ...)": the battery Thing holds its connector half and its leads (parts of it), the leads' 12 in. a Dimension;
# cable beyond 12 in. per leg is weighed. "all elements of all additional MECHANISMS that might be used in a single
# configuration ... weighed together": the ROBOT as it plays one configuration (per item).
S("st.r103-1", "R103", "The ROBOT weight must not exceed 115 lbs. (~52 kg).", "MUST", "thing.robot", "weigh", measure="MASS",
  number=num(None, "115", "lb"), exceptions=[("LEFT_OUT", "BUMPERS, battery assembly, event location tags")], when=["INSPECTION"],
  rows=ids(R103))
S("st.r103-2", "R103", "When determining weight, the basic ROBOT structure and all elements of all additional MECHANISMS that might be used in a single configuration of the ROBOT shall be weighed together (see I103).",
  "IS", "limit.r103", "how weighed", rows=ids(R103))
S("st.r103-a-1", "R103", "A. ROBOT BUMPERS,", "IS", "limit.r103", "excluded", item="A", object=["thing.bumpers"], rows=ids(R103))
S("st.r103-b-1", "R103", "B. ROBOT battery and its associated half of the Anderson cable quick connect/disconnect pair (including no more than 12 in. (~30 cm) of cable per leg, the associated cable lugs, connecting bolts, and insulation), and",
  "IS", "thing.battery-leads", "excluded", item="B", measure="LENGTH", number=num(None, "12", "in"),
  rows=ids(BATTERY, BATTERY_CONNECTOR, BATTERY_LEADS, BATTERY_LEADS_DIM))
S("st.r103-c-1", "R103", "C. tags used for location detection systems if provided by the event.", "IS", "thing.event-location-tag",
  "excluded", item="C", rows=ids(LOCATION_TAG))

R104 = (limit("limit.r104-perimeter", "STARTING CONFIGURATION: ROBOT PERIMETER at most 120 in.", (R("R104"), R("G303")),
              PERIMETER, Measure.PERIMETER, most=inch(120), conditions=(ins(STARTING_CONFIG),), when=(Stage.MATCH_START,)),
        limit("limit.r104-height", "STARTING CONFIGURATION: at most 3 ft. 6 in. tall", (R("R104"), R("G303")), ROBOT,
              Measure.HEIGHT, most=ft(3, 6), conditions=(ins(STARTING_CONFIG),), when=(Stage.MATCH_START,)))
S("st.r104-1", "R104", "A ROBOT’S STARTING CONFIGURATION may not have a ROBOT PERIMETER greater than 120 in. (~304 cm)", "MUST",
  "thing.robot-perimeter", "be", measure="PERIMETER", number=num(None, "120", "in"), conditions=[("STATE", "STARTING CONFIGURATION")],
  when=["MATCH_START"], rows=ids(R104[0]))
S("st.r104-2", "R104", "and may not be more than 3 ft. 6 in. (~106 cm) tall.", "MUST", "thing.robot", "be tall", measure="HEIGHT",
  number=num(None, "3.5", "ft"), conditions=[("STATE", "STARTING CONFIGURATION")], when=["MATCH_START"], rows=ids(R104[1]))
S("st.r104-3", "R104", "Be sure to consider the size of the ROBOT on its cart to make sure it will fit through doors. ... Note that rules contained in section 8.4 BUMPER Rules may impose additional restrictions on ROBOT design.",
  "IS", "limit.r104-height", "advice", scope="OUT_NOT_A_RULE")

R105 = limit("limit.r105", "extension beyond the ROBOT PERIMETER", (R("R105"),), ROBOT, Measure.EXTENSION, most=ft(1, 6),
             reference=own(PERIMETER))
S("st.r105-1", "R105", "ROBOTS may not extend more than 1 ft. 6 in. (~457 mm) beyond the vertical projection of their ROBOT PERIMETER.",
  "MUST", "thing.robot", "extend", measure="EXTENSION", number=num(None, "18", "in"), object=["thing.robot-perimeter"],
  when=["INSPECTION"], rows=ids(R105))
S("st.r105-2", "R105", "Teams should expect to have to demonstrate a ROBOT’S ability to constrain itself per above during inspection. Constraints may be implemented with either hardware or software.",
  "IS", "limit.r105", "how shown (inspection procedure)", scope="OUT_EVENT")
S("st.r105-3", "R105", "See section 7.4.3 ROBOT for height and extension restrictions for various areas of the FIELD.", "IS",
  "limit.r105", "pointer (G415)", scope="OUT_NOT_A_RULE")
# READING (amended): no rule bounds the ROBOT's height during the MATCH. R104 bounds it only in the STARTING
# CONFIGURATION (and G303-G at MATCH start); R105 and G415 bound only the extension beyond the ROBOT PERIMETER, and
# 7.4.3, which R105 points to for "height and extension restrictions", states no height. No source: no one place
# shows the absence.
NS_HEIGHT_IN_PLAY = NotStated(id="notstated.height-in-play", label="ROBOT height during the MATCH", role=PartRole.ROBOT,
                              measure=Measure.HEIGHT, stage=Stage.WHOLE_MATCH,
                              reason="The manual bounds the ROBOT's height only in its STARTING CONFIGURATION (R104, "
                                     "G303-G); R105, G415 and section 7.4.3 bound extension beyond the ROBOT PERIMETER "
                                     "and state no height during the MATCH.")

# ---------------------------------------------------------------- 8.2 ROBOT Safety & Damage Prevention (R201-R206)
TRACTION = part("thing.traction-device", "traction device", (R("R201"),), (ROBOT,))
TRACTION_DAMAGING = state("ach.traction-damaging-features", "traction device with surface features that could damage the ARENA",
                          (R("R201"),), Actor.PART, involves=(TRACTION,), judged=Judge.INSPECTORS)
R201 = limit("limit.r201", "no traction surface features that could damage the ARENA", (R("R201"),), TRACTION_DAMAGING,
             Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,))
S("st.r201-1", "R201", "Traction devices must not have surface features that could damage the ARENA (e.g. metal, sandpaper, inflexible studs, cleats, hook-loop fasteners or similar attachments).",
  "MUST", "ach.traction-damaging-features", "have", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R201, TRACTION_DAMAGING))
S("st.r201-2", "R201", "Traction devices include all parts of the ROBOT that are designed to transmit any propulsive and/or braking forces between the ROBOT and FIELD carpet.",
  "IS", "thing.traction-device", "is", rows=ids(TRACTION))
PART_HAZARD_ARENA = state("ach.part-hazard-to-arena-or-people", "protrusion or exposed surface posing a hazard to ARENA elements or people",
                          (R("R202"),), Actor.PART, involves=(COMPONENT,), judged=Judge.INSPECTORS)
R202 = limit("limit.r202", "no exposed sharp edges", (R("R202"),), PART_HAZARD_ARENA, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,))
S("st.r202-1", "R202", "Protrusions from the ROBOT and exposed surfaces on the ROBOT shall not pose hazards to the ARENA elements (including SCORING ELEMENTS) or people.",
  "MUST", "ach.part-hazard-to-arena-or-people", "pose hazards", measure="COUNT", number=num(None, "0", "items"),
  when=["INSPECTION"], rows=ids(R202, PART_HAZARD_ARENA))
R203_STATES = {k: state(f"ach.part-{k}", lbl, (R("R203"),), Actor.PART, involves=(COMPONENT,), judged=Judge.INSPECTORS)
               for k, lbl in (("hazardous-material", "part made from hazardous materials"), ("unsafe", "unsafe part"),
                              ("causes-unsafe-condition", "part causing an unsafe condition"),
                              ("interferes-with-robots", "part interfering with the operation of other ROBOTS"))}
R203 = {k: limit(f"limit.r203-{k}", st.label, (R("R203"),), st, Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,))
        for k, st in R203_STATES.items()}
for _k, _w in (("hazardous-material", "be made from hazardous materials"), ("unsafe", "be unsafe"),
               ("causes-unsafe-condition", "cause an unsafe condition"), ("interferes-with-robots", "interfere with the operation of other ROBOTS")):
    S(f"st.r203-{_k}", "R203", "ROBOT parts shall not be made from hazardous materials, be unsafe, cause an unsafe condition, or interfere with the operation of other ROBOTS.",
      "MUST", f"ach.part-{_k}", _w, measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
      rows=ids(R203[_k], R203_STATES[_k]))
S("st.r203-2", "R203", "Examples of items that will violate this rule include (but are not limited to):", "IS", "ach.part-unsafe",
  "examples A-M (Pass 9 scenarios)", holds="WHILE", rows=ids(*R203_STATES.values()))
ROBOT_CANNOT_RELEASE = state("ach.robot-cannot-release", "SCORING ELEMENTS or FIELD elements cannot be removed while DISABLED and powered off",
                             (R("R204"),), Actor.ROBOT, judged=Judge.INSPECTORS)
R204 = req("req.r204", "allow removal of SCORING ELEMENTS and of the ROBOT from FIELD elements while DISABLED and off",
           (R("R204"),), ROBOT, Must.MUST_NOT, demands=(ins(ROBOT_CANNOT_RELEASE),), when=INSP, judged=Judge.INSPECTORS)
S("st.r204-1", "R204", "ROBOTS must allow removal of SCORING ELEMENTS from the ROBOT and the ROBOT from FIELD elements while DISABLED and powered off.",
  "MUST_NOT", "thing.robot", "prevent removal", object=["ach.robot-cannot-release"], demand=["STATE"], when=["INSPECTION"],
  rows=ids(R204, ROBOT_CANNOT_RELEASE))
S("st.r204-2", "R204", "ROBOTS will not be re-enabled after the MATCH, so teams must be sure that SCORING ELEMENTS and ROBOTS can be quickly, simply, and safely removed. ... Teams are encouraged to consider G501 when developing their ROBOTS.",
  "IS", "req.r204", "advice", scope="OUT_NOT_A_RULE")
LUBRICANT = part("thing.lubricant", "lubricant", (R("R205"),), (ROBOT,))
LUBE_ELSEWHERE = state("ach.lubricant-not-for-friction", "lubricant used other than to reduce friction within the ROBOT",
                       (R("R205"),), Actor.PART, involves=(LUBRICANT,), judged=Judge.INSPECTORS)
CONTAMINATED = state("ach.field-or-robot-contaminated", "FIELD or other ROBOT contaminated by lubricant", (R("R205"),),
                     Actor.ELEMENT, involves=(FIELD,), nature=Nature.EVENT)
R205 = (limit("limit.r205-use", "lubricants only to reduce friction within the ROBOT", (R("R205"),), LUBE_ELSEWHERE,
              Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,)),
        req("req.r205-contaminate", "lubricants must not contaminate the FIELD or other ROBOTS", (R("R205"),), ROBOT,
            Must.MUST_NOT, involves=(CONTAMINATED,), demands=(Causes(change=CONTAMINATED, within=(), prevents=False),),
            when=(Stage.ALWAYS,), judged=Judge.INSPECTORS))
S("st.r205-1", "R205", "Lubricants may be used only to reduce friction within the ROBOT.", "MUST", "ach.lubricant-not-for-friction",
  "be used", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R205[0], LUBRICANT, LUBE_ELSEWHERE))
S("st.r205-2", "R205", "Lubricants must not contaminate the FIELD or other ROBOTS.", "MUST_NOT", "thing.robot", "contaminate",
  object=["ach.field-or-robot-contaminated"], demand=["EFFECT"], when=["ALWAYS"], rows=ids(R205[1], CONTAMINATED))
PART_HAZARD_SE = state("ach.part-hazard-to-scoring-elements", "part likely to contact a SCORING ELEMENT posing a significant hazard to it",
                       (R("R206"),), Actor.PART, involves=(COMPONENT,), judged=Judge.INSPECTORS)
R206 = limit("limit.r206", "no significant hazard to SCORING ELEMENTS", (R("R206"),), PART_HAZARD_SE, Measure.COUNT,
             most=Count(0), per=(Per.EACH_ROBOT,))
S("st.r206-1", "R206", "ROBOT elements likely to come in contact with a SCORING ELEMENT shall not pose a significant hazard to the SCORING ELEMENT.",
  "MUST", "ach.part-hazard-to-scoring-elements", "pose a hazard", measure="COUNT", number=num(None, "0", "items"),
  when=["INSPECTION"], rows=ids(R206, PART_HAZARD_SE))
S("st.r206-2", "R206", "SCORING ELEMENTS are expected to undergo a reasonable amount of wear and tear as they are handled by ROBOTS, such as scratching or marking. Gouging, tearing off pieces, or routinely marking SCORING ELEMENTS are violations of this rule.",
  "IS", "ach.part-hazard-to-scoring-elements", "examples", holds="WHILE", rows=ids(PART_HAZARD_SE))

# ---------------------------------------------------------------- 8.3 Budget Constraints & Fabrication Schedule (R301-R303)
IMU_BOARD = part("thing.adis16448-imu-board", "Analog Devices IMU MXP Breakout Board, P/N ADIS16448", (R("R301"),), (ROBOT,))
ITEMS_PRICED = thing("thing.individual-item", "individual item or software", (R("R301"),), ThingKind.GROUPING, Belonging.EACH_ROBOT,
                     NA, (), members=(COMPONENT, MECHANISM, SOFTWARE))
R301 = limit("limit.r301", "individual item Fair Market Value", (R("R301"),), ITEMS_PRICED, Measure.COST, most=Money(600),
             basis=Basis.STATED_BY_MAKER, excludes=(KOP_ITEM, IMU_BOARD))
# READING: R301 FMV is "its price defined by a VENDOR" (box): basis STATED_BY_MAKER; "non-KOP": the KOP part state in
# `excludes`; the IMU board "considered to comply ... regardless of its true FMV": excluded. The box's rules for what
# one item is (modules of a system, a kit sold as one: the whole kit's FMV) decide what a claim prices as one item;
# they stay in the quote with their examples (Pass 9 scenarios). The bulk sentence restates per item (EACH_ITEM).
S("st.r301-1", "R301", "No individual, non-KOP item or software shall have a Fair Market Value (FMV) that exceeds $600 USD.",
  "MUST", "thing.individual-item", "have a Fair Market Value", measure="COST", number=num(None, "600", "USD"),
  exceptions=[("LEFT_OUT", "KOP items"), ("LEFT_OUT", "the ADIS16448 IMU board")], when=["INSPECTION"],
  rows=ids(R301, ITEMS_PRICED, SOFTWARE))
S("st.r301-2", "R301", "The total cost of COMPONENTS purchased in bulk may exceed $600 USD as long as the cost of an individual COMPONENT does not exceed $600 USD.",
  "MAY", "thing.individual-item", "bulk", rows=ids(R301))
S("st.r301-3", "R301", "The Analog Devices IMU MXP Breakout Board, P/N ADIS16448, does not have a published FMV. This device is considered to comply with this rule regardless of its true FMV.",
  "IS", "thing.adis16448-imu-board", "considered to comply", rows=ids(IMU_BOARD))
S("st.r301-4", "R301", "The FMV of a COTS item is its price defined by a VENDOR for the part or an identical functional replacement. ... The FMV of FABRICATED parts is the value of the material and/or labor, except for labor provided by team members ... If a COTS item is part of a modular system that can be assembled in several possible configurations, then each individual module must fit within the price constraints defined in this rule. ... In summary, if a VENDOR sells a system or a kit, a team must use the entire system/kit FMV and not the value of its COMPONENT pieces.",
  "IS", "limit.r301", "how FMV is found (claims; Pass 9 examples 1-9)", rows=ids(R301))
S("st.r301-5", "R301", "Teams should be ready to show INSPECTORS documentation of FMV for any COMPONENTS that appear to be in the range of the $600 USD limit.",
  "IS", "limit.r301", "documentation at inspection", scope="OUT_EVENT")
MM_BEFORE = state("ach.major-mechanism-before-kickoff", "MAJOR MECHANISM created before Kickoff", (R("R302"),), Actor.PART,
                  involves=(MAJOR_MECH,), judged=Judge.INSPECTORS)
R302 = limit("limit.r302", "MAJOR MECHANISMS created before Kickoff not permitted", (R("R302"),), MM_BEFORE, Measure.COUNT,
             most=Count(0), per=(Per.EACH_ROBOT,))
DESIGN_PUBLIC = state("ach.source-public-before-kickoff", "source files available publicly prior to Kickoff", (R("R303"),),
                      Actor.PART, involves=(SOFTWARE,), judged=Judge.INSPECTORS)
SW_CREATED_BEFORE = state("ach.software-design-created-before-kickoff", "software or design created before Kickoff",
                          (R("R303"),), Actor.PART, involves=(SOFTWARE,), judged=Judge.INSPECTORS)
SW_BEFORE = state("ach.software-design-before-kickoff-not-public", "pre-Kickoff software or design whose sources were not public",
                  (R("R303"),), Actor.PART, involves=(SOFTWARE,), judged=Judge.INSPECTORS,
                  conditions=(ins(SW_CREATED_BEFORE), ins(DESIGN_PUBLIC, False)))
R303 = limit("limit.r303", "pre-Kickoff software and designs only if public before Kickoff", (R("R303"),), SW_BEFORE,
             Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,))
# READING: R302, R303 (and I101) govern who made the ROBOT's parts and when: robot rules (`explain Coverage`). "Before
# Kickoff" and "available publicly" are histories the INSPECTORS judge (the box: "the team's honest assessment"):
# part states with no conditions; a forbidden part state is a Limit COUNT most 0. The Kickoff date is no match time.
S("st.r302-1", "R302", "MAJOR MECHANISMS, as defined in I101, created before Kickoff are not permitted.", "MUST",
  "ach.major-mechanism-before-kickoff", "be permitted", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R302, MM_BEFORE))
S("st.r302-2", "R302", "Neither this rule nor the language in this blue box define specific thresholds for how much of a MAJOR MECHANISM must be constructed after Kickoff. This rule expects and requires the team’s honest assessment of whether they built the MAJOR MECHANISMS of their ROBOT after Kickoff.",
  "IS", "ach.major-mechanism-before-kickoff", "judged; examples of exploitation", holds="WHILE", rows=ids(MM_BEFORE))
S("st.r303-1", "R303", "ROBOT software and designs created before Kickoff are only permitted if the source files (complete information sufficient to produce the design) are available publicly prior to Kickoff.",
  "MUST", "ach.software-design-before-kickoff-not-public", "be permitted", measure="COUNT", number=num(None, "0", "items"),
  when=["INSPECTION"], rows=ids(R303, SW_BEFORE, SW_CREATED_BEFORE, DESIGN_PUBLIC))
S("st.r303-2", "R303", "Example 1: A team realizes that the transmission designed and built in the fall perfectly fits their need for a transmission to drive the ROBOT arm.",
  "IS", "limit.r303", "examples 1-5 (Pass 9 scenarios)", rows=ids(R303))

# ---------------------------------------------------------------- 8.4 BUMPER Rules (R401-R412)
S84 = section("8.4", 84, "A BUMPER is a required assembly which attaches to the ROBOT frame. BUMPERS protect ROBOTS from damaging/being damaged by other ROBOTS and FIELD elements. ... All dimensions specified in this section are nominal and will be measured during inspection with a tolerance of ¼ in. (~6 mm) unless otherwise specified. This means that maximums specified have a tolerance of + ¼ in. and minimums specified have a tolerance of – ¼ in.")
TOL = inch(Fraction(1, 4))
B_SRC = lambda *keys: tuple(R(k) for k in keys) + (S84,)
PADDING = part("thing.bumper-padding", "BUMPER padding", B_SRC("R402"), (BUMPERS,))
BACKING = part("thing.bumper-backing", "BUMPER backing", B_SRC("R402"), (BUMPERS,))
COVER = part("thing.bumper-cover", "BUMPER cover", B_SRC("R402", "R411"), (BUMPERS,))
FASTENING = part("thing.bumper-fastening-system", "BUMPER fastening system", B_SRC("R402"), (BUMPERS,))
HARD_PARTS = part("thing.bumper-hard-parts", "hard parts of the BUMPERS", B_SRC("R404"), (BUMPERS,))
BUMPER_GAP = part("thing.bumper-segment-gap", "gap between adjacent BUMPER segments", B_SRC("R401"), (BUMPERS,))
UNPROTECTED = part("thing.perimeter-unprotected", "stretch of the ROBOT PERIMETER without BUMPERS", B_SRC("R401"), (PERIMETER,))
CORNER_PAD = part("thing.bumper-corner-padding", "BUMPER corner padding", B_SRC("R406"), (PADDING,))
R401 = (limit("limit.r401-coverage", "BUMPERS protect the entire ROBOT PERIMETER", B_SRC("R401"), UNPROTECTED, Measure.LENGTH,
              most=Length(0), excludes=(BUMPER_GAP,)),
        limit("limit.r401-gap", "gaps between adjacent BUMPER segments less than 1 1/4 in.", B_SRC("R401"), BUMPER_GAP,
              Measure.GAP, most=inch(Fraction(5, 4)), edges=Edges.BREAKS, tolerance=TOL))
FIG83 = section("Figure 8-3", 84, "≤ 1 ¼ in. (~31 mm)", SourceKind.FIGURE)
R401_DISPUTE = Dispute(id="dispute.r401-gap-edge", label="R401 gap: 'less than' (text) against '≤' (Figure 8-3)",
                       sources=(R("R401"), FIG83), about=R401[1], field_name="edges", followed=R("R401"), overruled=FIG83,
                       overruled_says="≤ 1 ¼ in. (~31 mm)", treatment=Treatment.HIGHER_AUTHORITY,
                       overruled_value=Edges.ALLOWED)
# READING: R401 "as long as all corners are filled per R406": the corners are R406's own Limits; a gap with an
# unfilled corner breaks R406 already. The 8.4 tolerance (1/4 in.) is each length Limit's `tolerance`.
# READING: Figure 8-3 (image) labels the gap "≤ 1 ¼ in." where R401 says "less than": rule text over figure (a
# Dispute on `edges`, HIGHER_AUTHORITY).
S("st.r401-1", "R401", "ROBOTS are required to use BUMPERS to protect the entire ROBOT PERIMETER.", "MUST",
  "thing.perimeter-unprotected", "be protected", measure="LENGTH", number=num(None, "0", "in"),
  exceptions=[("LEFT_OUT", "Gaps of less than 1 ¼ in. (~31 mm) between adjacent segments")], when=["INSPECTION"],
  rows=ids(R401[0], UNPROTECTED))
S("st.r401-2", "R401", "Gaps of less than 1 ¼ in. (~31 mm) between adjacent segments are permitted as long as all corners are filled per R406.",
  "MUST", "thing.bumper-segment-gap", "be less than", measure="GAP", number=num(None, "1 1/4", "in", "BREAKS"),
  when=["INSPECTION"], rows=ids(R401[1], BUMPER_GAP, R401_DISPUTE))
S("st.fig-8-3-1", "Figure 8-3", "≤ 1 ¼ in. (~31 mm)", "IS", "thing.bumper-segment-gap", "figure label (overruled)",
  read_from="IMAGE", rows=ids(R401_DISPUTE))
S("st.8.4-1", "8.4", "All dimensions specified in this section are nominal and will be measured during inspection with a tolerance of ¼ in. (~6 mm) unless otherwise specified. This means that maximums specified have a tolerance of + ¼ in. and minimums specified have a tolerance of – ¼ in.",
  "IS", "limit.r401-gap", "tolerance", measure="GAP", number=num(None, "1/4", "in"), rows=["limit.r401-gap"])
S("st.8.4-2", "8.4", "A BUMPER guide providing additional information on materials and design based on historical best practices may be found under the Mechanical Resources section of the Technical Resources page.",
  "IS", "thing.bumpers", "resources", scope="OUT_NOT_A_RULE")

PAD_MATERIAL = part("thing.padding-material", "BUMPER padding material", B_SRC("R402"), (PADDING,))
PAD_KINDS = {k: part(f"thing.padding-{k}", n, B_SRC("R402"), (PADDING,)) for k, n in (
    ("pool-noodle", "pool noodles (hollow or solid) or backer rod"),
    ("polyethylene", "solid polyethylene closed cell foam"),
    ("eva", "solid EVA closed cell foam"),
    ("floor-tile", "foam floor tiles"))}
R402 = {
    "a-depth": limit("limit.r402-a-depth", "padding depth at least 2 1/4 in.", B_SRC("R402"), PADDING, Measure.THICKNESS,
                     least=inch(Fraction(9, 4)), tolerance=TOL),
    "a-height": limit("limit.r402-a-height", "padding at least 4 1/2 in. tall", B_SRC("R402"), PADDING, Measure.HEIGHT,
                      least=inch(Fraction(9, 2)), tolerance=TOL),
    "a-materials": req("req.r402-a-materials", "padding of these materials only", B_SRC("R402"), BUMPERS, Must.ONLY_THESE,
                       among=(PAD_MATERIAL,), involves=tuple(own(p) for p in PAD_KINDS.values()), when=INSP,
                       judged=Judge.INSPECTORS),
    "a-pe-density": limit("limit.r402-a-polyethylene-density", "polyethylene foam density 1.5 to 3 lb./ft.3", B_SRC("R402"),
                          PAD_KINDS["polyethylene"], Measure.DENSITY, least=Density(Fraction(3, 2), "lb/ft3"),
                          most=Density(3, "lb/ft3")),
    "a-eva-density": limit("limit.r402-a-eva-density", "EVA foam density 2 to 6 lb./ft.3", B_SRC("R402"), PAD_KINDS["eva"],
                           Measure.DENSITY, least=Density(2, "lb/ft3"), most=Density(6, "lb/ft3")),
    "b-height": limit("limit.r402-b-height", "backer at least 4 1/2 in. tall", B_SRC("R402"), BACKING, Measure.HEIGHT,
                      least=inch(Fraction(9, 2)), tolerance=TOL),
}
PAD_CANTILEVER = state("ach.padding-cantilevered", "padding cantilevered beyond the backing other than in corners", B_SRC("R402"),
                       Actor.PART, involves=(PADDING,), judged=Judge.INSPECTORS)
PAD_EXPOSED = state("ach.padding-exposed", "padding exposed to interaction with the FIELD or other ROBOTS", B_SRC("R402"),
                    Actor.PART, involves=(PADDING,), judged=Judge.INSPECTORS)
FASTEN_SOFT = state("ach.bumper-fastening-not-rigid", "BUMPERS not attached with a rigid, robust fastening system", B_SRC("R402"),
                    Actor.PART, involves=(FASTENING,), judged=Judge.INSPECTORS)
R402.update({
    "b-support": limit("limit.r402-b-support", "backing supports the padding", B_SRC("R402"), PAD_CANTILEVER, Measure.COUNT,
                       most=Count(0), per=(Per.EACH_ROBOT,)),
    "c-cover": limit("limit.r402-c-cover", "cloth cover: no padding exposed", B_SRC("R402"), PAD_EXPOSED, Measure.COUNT,
                     most=Count(0), per=(Per.EACH_ROBOT,)),
    "d-fastening": limit("limit.r402-d-fastening", "rigid fastening system", B_SRC("R402"), FASTEN_SOFT, Measure.COUNT,
                         most=Count(0), per=(Per.EACH_ROBOT,)),
})
# READING: R402 A's materials are an allow-list of padding kinds (`among` the padding material); the densities bound
# two of them; "Multiple types, shapes, and/or layers of foam may be used" permits mixing (no row). D's last sentence
# lets removable fasteners be weighed with either the BUMPERS or the ROBOT: the claim's choice (no row).
S("st.r402-1", "R402", "BUMPERS must consist of the following:", "IS", "thing.bumpers", "consist of", rows=ids(PADDING, BACKING, COVER, FASTENING))
S("st.r402-a-1", "R402", "A. Padding – A minimum of 2 ¼ in. (~58 mm) depth of foam padding", "MUST", "thing.bumper-padding", "depth",
  item="A", measure="THICKNESS", number=num("2 1/4", None, "in"), when=["INSPECTION"], rows=ids(R402["a-depth"]))
S("st.r402-a-2", "R402", "at least 4 ½ in. (~114 mm) tall", "MUST", "thing.bumper-padding", "tall", item="A", measure="HEIGHT",
  number=num("4 1/2", None, "in"), when=["INSPECTION"], rows=ids(R402["a-height"]))
S("st.r402-a-3", "R402", "consisting of solid blocks, sheets, or stacked rods of one or more of the following materials:", "ONLY_THESE",
  "thing.bumpers", "padding materials", item="A", among=["thing.padding-material"],
  object=[f"{p.id}:OWN" for p in PAD_KINDS.values()], when=["INSPECTION"], rows=ids(R402["a-materials"], PAD_MATERIAL, *PAD_KINDS.values()))
S("st.r402-a-4", "R402", "ii. Solid polyethylene closed cell foam with density between 1.5 and 3 lb./ft.3 (~24 to 48 kg/m3)", "MUST",
  "thing.padding-polyethylene", "density", item="A", measure="DENSITY", number=num("1.5", "3", "lb/ft3"), when=["INSPECTION"],
  rows=ids(R402["a-pe-density"]))
S("st.r402-a-5", "R402", "iii. Solid EVA closed cell foam with density between 2 and 6 lb./ft.3 (~32 to 96 kg/m3)", "MUST",
  "thing.padding-eva", "density", item="A", measure="DENSITY", number=num("2", "6", "lb/ft3"), when=["INSPECTION"],
  rows=ids(R402["a-eva-density"]))
S("st.r402-a-6", "R402", "Multiple types, shapes, and/or layers of foam may be used within a single BUMPER.", "MAY", "thing.bumper-padding",
  "mix", item="A", rows=ids(R402["a-materials"]))
S("st.r402-a-7", "R402", "Teams should be prepared to provide information about the padding material used in their BUMPERS.", "IS",
  "req.r402-a-materials", "information at inspection", scope="OUT_EVENT")
S("st.r402-b-1", "R402", "B. Backing – A backer at least 4 ½ in. (~115 mm) tall", "MUST", "thing.bumper-backing", "tall", item="B",
  measure="HEIGHT", number=num("4 1/2", None, "in"), when=["INSPECTION"], rows=ids(R402["b-height"]))
S("st.r402-b-2", "R402", "which supports the padding (i.e. padding is not cantilevered other than in corners) and facilitates installation and removal of the BUMPER from the ROBOT (as noted in R410).",
  "MUST", "ach.padding-cantilevered", "support", item="B", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R402["b-support"], PAD_CANTILEVER))
S("st.r402-b-3", "R402", "Additional elements may be added to strengthen the backing, fill space between the BUMPER and ROBOT frame, or serve as part of the attachment system.",
  "MAY", "thing.bumper-backing", "additional elements", item="B", rows=ids(BACKING))
S("st.r402-c-1", "R402", "C. Cover – Cloth (as noted in R411) which covers all outward, upward and downward facing surfaces of padding such that no padding is exposed to interaction with the FIELD or other ROBOTs.",
  "MUST", "ach.padding-exposed", "cover", item="C", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R402["c-cover"], PAD_EXPOSED, COVER))
S("st.r402-d-1", "R402", "D. Fastening System – BUMPERS must attach to the ROBOT PERIMETER with a rigid fastening system to form a tight, robust connection to the main structure/frame (e.g. not attached with hook-and-loop tape, tape, or cable ties). The fastening system must be designed to withstand vigorous game play.",
  "MUST", "ach.bumper-fastening-not-rigid", "attach", item="D", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R402["d-fastening"], FASTEN_SOFT, FASTENING))
S("st.r402-d-2", "R402", "All removable fasteners (e.g. bolts, locking pins, quick release pins, etc.) may be considered part of either the BUMPERS or ROBOT for determination of weight per R103 and R408.",
  "MAY", "thing.bumper-fastening-system", "weighed with either", item="D", rows=ids(FASTENING))

R403 = limit("limit.r403", "BUMPERS extend at most 4 in. from the ROBOT PERIMETER", B_SRC("R403"), BUMPERS, Measure.EXTENSION,
             most=inch(4), reference=own(PERIMETER), tolerance=TOL)
S("st.r403-1", "R403", "BUMPERS must not extend more than 4 in. (~101 mm) from the ROBOT PERIMETER.", "MUST", "thing.bumpers", "extend",
  measure="EXTENSION", number=num(None, "4", "in"), object=["thing.robot-perimeter"], when=["INSPECTION"], rows=ids(R403))
R404 = (limit("limit.r404-hard-parts", "hard parts of BUMPERS at most 1 1/4 in. from the ROBOT PERIMETER", B_SRC("R404"), HARD_PARTS,
              Measure.EXTENSION, most=inch(Fraction(5, 4)), reference=own(PERIMETER), tolerance=TOL),
        limit("limit.r404-padding-beyond", "padding at least 2 in. beyond any hard parts", B_SRC("R404"), PADDING,
              Measure.EXTENSION, least=inch(2), reference=own(HARD_PARTS), tolerance=TOL))
S("st.r404-1", "R404", "Hard parts of BUMPERS must not extend more than 1 ¼ in. (~31 mm) from the ROBOT PERIMETER.", "MUST",
  "thing.bumper-hard-parts", "extend", measure="EXTENSION", number=num(None, "1 1/4", "in"), when=["INSPECTION"],
  rows=ids(R404[0], HARD_PARTS))
S("st.r404-2", "R404", "Only padding (per R402-A), cover (per R402-C, including any coatings or markings), and soft fasteners used to secure padding or cover are permitted beyond this limit.",
  "ONLY_THESE", "thing.bumpers", "beyond the limit", among=["thing.bumper-hard-parts"], object=["thing.bumper-hard-parts"],
  when=["INSPECTION"], rows=ids(R404[0]))
S("st.r404-3", "R404", "Padding must extend at least 2 in. (~51 mm) beyond any hard parts of the BUMPER.", "MUST", "thing.bumper-padding",
  "extend", measure="EXTENSION", number=num("2", None, "in"), when=["INSPECTION"], rows=ids(R404[1]))
S("st.r404-4", "R404", "Hard parts include any items which are likely to cause damage to the cloth or padding of other BUMPERS such as nuts and bolts, cable ties, hard plastics, etc.",
  "IS", "thing.bumper-hard-parts", "what hard parts are (judged)", rows=ids(HARD_PARTS))
# READING: R404's second sentence ("Only padding, cover and soft fasteners ... beyond this limit") restates the first:
# anything else beyond 1 1/4 in. is a hard part breaking that Limit; one row, both statements name it.

R405 = bumper_fill("limit.r405", "padding and backing fill the BUMPER ZONE", B_SRC("R405"), INSP, (), judged=Judge.INSPECTORS,
                   tolerance=TOL)
S("st.r405-1", "R405", "All BUMPERS must have padding (per R402-A) supported by backing (per R402-B) entirely filling the BUMPER ZONE, a space between 2 ½ in. (~63 mm) and 5 ¾ in. (~146 mm) from the floor.",
  "MUST", "thing.bumpers", "fill the BUMPER ZONE", measure="BOTTOM_ABOVE", number=num(None, "2 1/2", "in"), when=["INSPECTION"],
  rows=ids(R405[0]))
S("st.r405-2", "R405", "All BUMPERS must have padding (per R402-A) supported by backing (per R402-B) entirely filling the BUMPER ZONE, a space between 2 ½ in. (~63 mm) and 5 ¾ in. (~146 mm) from the floor.",
  "MUST", "thing.bumpers", "fill the BUMPER ZONE", measure="TOP_ABOVE", number=num("5 3/4", None, "in"), when=["INSPECTION"],
  rows=ids(R405[1]))
S("st.r405-3", "R405", "This measurement is intended to be made as if the ROBOT is resting on a flat floor (without changing the ROBOT configuration), not relative to the current height of the ROBOT from the FIELD carpet at any given time.",
  "IS", "limit.r405-bottom", "reference: flat floor (Datum.FLAT_FLOOR); examples 1-2 (Pass 9)", rows=ids(*R405))

CORNER_COMPRESSED = state("ach.corner-padding-compressed", "corner padding compressed, or with gaps or voids", B_SRC("R406"),
                          Actor.PART, involves=(CORNER_PAD,), judged=Judge.INSPECTORS)
CORNER_ANGLE = dim("dim.corner-padding-bent-angle", "bent around a sharp corner (less than 135°)", B_SRC("R406"), CORNER_COMPRESSED,
                   Measure.ANGLE, most=Angle(135), exact=EXACT)
R406 = (limit("limit.r406-extent", "corner padding extends at least 2 1/4 in. from the corner", B_SRC("R406"), CORNER_PAD,
              Measure.EXTENSION, least=inch(Fraction(9, 4)), reference=own(PERIM_CORNER), tolerance=TOL),
        limit("limit.r406-uncompressed", "corner padding uncompressed, no gaps or voids", B_SRC("R406"), CORNER_COMPRESSED,
              Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,)))
S("st.r406-1", "R406", "Corner joints between BUMPERS must be filled with uncompressed padding material extending at least 2 ¼ in. (~58 mm) from the corner with no gaps or voids.",
  "MUST", "thing.bumper-corner-padding", "extend", measure="EXTENSION", number=num("2 1/4", None, "in"), when=["INSPECTION"],
  rows=ids(R406[0], CORNER_PAD))
S("st.r406-2", "R406", "Corner joints between BUMPERS must be filled with uncompressed padding material extending at least 2 ¼ in. (~58 mm) from the corner with no gaps or voids.",
  "MUST", "ach.corner-padding-compressed", "uncompressed", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R406[1], CORNER_COMPRESSED))
S("st.r406-3", "R406", "A. Foam cylinders or sheets bent around a sharp corner (less than 135°) are considered compressed.", "IS",
  "ach.corner-padding-compressed", "compressed", measure="ANGLE", number=num(None, "135", "deg", "BREAKS"), holds="WHILE",
  rows=ids(CORNER_ANGLE))
S("st.r406-4", "R406", "B. Separate bumper segments meeting at a miter in the corner are not considered to “fill” the corner due to the cloth covering.",
  "IS", "ach.corner-padding-compressed", "not filled (judged)", holds="WHILE", rows=ids(CORNER_COMPRESSED))

BUMPER_WEDGE = state("ach.bumper-acts-as-wedge", "BUMPERS acting as wedges", B_SRC("R407"), Actor.PART, involves=(BUMPERS,),
                     judged=Judge.INSPECTORS)
R407 = limit("limit.r407", "BUMPERS must not act as wedges", B_SRC("R407"), BUMPER_WEDGE, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,))
S("st.r407-1", "R407", "BUMPERS must not act as wedges when interacting with other BUMPERS.", "MUST", "ach.bumper-acts-as-wedge",
  "act as wedges", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R407, BUMPER_WEDGE))
S("st.r407-2", "R407", "Examples of BUMPERS which act as a wedge include:", "IS", "ach.bumper-acts-as-wedge", "examples A-C",
  holds="WHILE", rows=ids(BUMPER_WEDGE))
R408 = limit("limit.r408", "ROBOT weight with BUMPERS", B_SRC("R408"), ROBOT, Measure.MASS, most=Mass(135, "lb"),
             excludes=(BATTERY, LOCATION_TAG))
S("st.r408-1", "R408", "The total weight of the ROBOT (as described in R103) with BUMPERS must not exceed 135 lbs. (~61 kg)", "MUST",
  "thing.robot", "weigh", measure="MASS", number=num(None, "135", "lb"),
  exceptions=[("LEFT_OUT", "battery assembly and event tags (as described in R103)")], when=["INSPECTION"], rows=ids(R408))
BUMPER_ARTICULATED = state("ach.bumpers-articulated", "BUMPERS articulated relative to the ROBOT PERIMETER", B_SRC("R409"),
                           Actor.PART, involves=(BUMPERS,), judged=Judge.INSPECTORS)
R409 = limit("limit.r409", "BUMPERS not articulated", B_SRC("R409"), BUMPER_ARTICULATED, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,))
S("st.r409-1", "R409", "BUMPERS must not be articulated, relative to the ROBOT PERIMETER.", "MUST", "ach.bumpers-articulated",
  "be articulated", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R409, BUMPER_ARTICULATED))
BUMPER_SWAP = state("ach.bumpers-installed-or-removed", "BUMPERS installed or removed by 2 people", B_SRC("R410"), Actor.PART,
                    involves=(BUMPERS,), nature=Nature.EVENT, judged=Judge.INSPECTORS)
BUMPER_SWAP_DIM = dim("dim.bumper-swap-time", "fewer than 5 minutes (guideline)", B_SRC("R410"), BUMPER_SWAP, Measure.DURATION,
                      most=Duration(300), exact=APPROX)
BUMPER_FIXED = state("ach.bumpers-not-removable", "BUMPERS not designed for installation and removal", B_SRC("R410"), Actor.PART,
                     involves=(BUMPERS,), judged=Judge.INSPECTORS)
R410 = limit("limit.r410", "BUMPERS designed for installation and removal", B_SRC("R410"), BUMPER_FIXED, Measure.COUNT,
             most=Count(0), per=(Per.EACH_ROBOT,))
S("st.r410-1", "R410", "BUMPERS must be designed for installation and removal to facilitate inspection and weighing.", "MUST",
  "ach.bumpers-not-removable", "designed for removal", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R410, BUMPER_FIXED))
S("st.r410-2", "R410", "As a guideline, BUMPERS should be able to be installed or removed by 2 people in fewer than 5 minutes.", "IS",
  "ach.bumpers-installed-or-removed", "guideline", measure="DURATION", number=num(None, "5", "min"), holds="WHILE",
  rows=ids(BUMPER_SWAP, BUMPER_SWAP_DIM))

COVER_COLORS = state("ach.cover-both-colors", "BUMPER covers able to display red and blue", B_SRC("R411"), Actor.ROBOT,
                     judged=Judge.INSPECTORS)
MARKING_KIND = part("thing.bumper-cover-marking", "contrasting marking on the BUMPER cover", B_SRC("R411"), (COVER,))
TEAM_NUMBER = part("thing.bumper-team-number", "team number on the BUMPER cover", B_SRC("R411", "R412"), (COVER,))
HOOK_LOOP = part("thing.bumper-cover-fastener-marking", "hook-and-loop tape, snap fasteners or equivalents backed by hard parts",
                 B_SRC("R411"), (COVER,))
FIRST_LOGO = part("thing.bumper-first-logo", "solid white FIRST logo", B_SRC("R411"), (COVER,))
SEAM_CLOTH = part("thing.bumper-seam-cloth", "narrow areas of underlying cloth exposed at seams, corners, or folds", B_SRC("R411"),
                  (COVER,))
R411 = (req("req.r411-colors", "able to display red or blue BUMPER covers", B_SRC("R411"), ROBOT, Must.MUST,
            demands=(ins(COVER_COLORS),), when=INSP, judged=Judge.INSPECTORS),
        req("req.r411-markings", "contrasting markings on BUMPER covers: only these", B_SRC("R411"), ROBOT, Must.ONLY_THESE,
            among=(MARKING_KIND,), involves=(own(TEAM_NUMBER), own(HOOK_LOOP), own(FIRST_LOGO), own(SEAM_CLOTH)), when=INSP,
            judged=Judge.INSPECTORS),
        limit("limit.r411-logo-width", "FIRST logos between 4 3/4 in. and 5 1/4 in. wide", B_SRC("R411"), FIRST_LOGO,
              Measure.WIDTH, least=inch(Fraction(19, 4)), most=inch(Fraction(21, 4)), tolerance=TOL))
# READING: R411 "solid white" (C) and "narrow" (D) are what INSPECTORS see (labels; reading line answers
# LABEL_NARROWS); the logo width is a Limit with the 8.4 tolerance.
S("st.r411-1", "R411", "Each ROBOT must be able to display red or blue BUMPER covers to reflect their ALLIANCE color, as assigned in the MATCH schedule distributed at the event (as described in section 10.1 MATCH Schedules).",
  "MUST", "thing.robot", "display", object=["ach.cover-both-colors"], demand=["STATE"], when=["INSPECTION"], rows=ids(R411[0], COVER_COLORS))
S("st.r411-2", "R411", "Contrasting markings on outward, upward, or downward facing surfaces of the BUMPER cover, other than the following, are prohibited:",
  "ONLY_THESE", "thing.robot", "markings", among=["thing.bumper-cover-marking"],
  object=["thing.bumper-team-number:OWN", "thing.bumper-cover-fastener-marking:OWN", "thing.bumper-first-logo:OWN", "thing.bumper-seam-cloth:OWN"],
  when=["INSPECTION"], rows=ids(R411[1], MARKING_KIND))
for _it, _q, _row in (("A", "A. those required per R412,", TEAM_NUMBER),
                      ("B", "B. hook-and-loop tape, snap fasteners, or functional equivalents backed by the hard parts of the BUMPER,", HOOK_LOOP),
                      ("C", "C. solid white FIRST logos between 4¾ in. (~121 mm) and 5¼ in. wide (~133 mm) (i.e. comparable to those available in the REEFSCAPE Virtual Kit), and", FIRST_LOGO),
                      ("D", "D. narrow areas of underlying cloth exposed at seams, corners, or folds.", SEAM_CLOTH)):
    S(f"st.r411-{_it.lower()}-1", "R411", _q, "ONLY_THESE", "thing.robot", "allowed marking", item=_it,
      among=["thing.bumper-cover-marking"], object=[f"{_row.id}:OWN"], when=["INSPECTION"], rows=ids(R411[1], _row))
S("st.r411-c-2", "R411", "C. solid white FIRST logos between 4¾ in. (~121 mm) and 5¼ in. wide (~133 mm)", "MUST", "thing.bumper-first-logo",
  "be wide", item="C", measure="WIDTH", number=num("4 3/4", "5 1/4", "in"), when=["INSPECTION"], rows=ids(R411[2]))

NUMERAL = part("thing.team-number-numeral", "numeral of the team number", B_SRC("R412"), (TEAM_NUMBER,))
NUMBER_LEGIBLE = state("ach.team-number-unambiguous", "team number unambiguous from any point of view", B_SRC("R412"), Actor.ROBOT,
                       judged=Judge.INSPECTORS)
LEGIBLE_DIM = dim("dim.team-number-viewing-distance", "from as far as approximately 60 ft.", B_SRC("R412"), NUMBER_LEGIBLE,
                  Measure.DISTANCE, nominal=ft(60), exact=APPROX, reference=ROBOT)
NOT_WHITE_ARABIC = state("ach.numeral-not-white-arabic", "numeral that is not a white Arabic numeral", B_SRC("R412"), Actor.PART,
                         involves=(NUMERAL,), judged=Judge.INSPECTORS)
SHARP_CORNER = state("ach.perimeter-corner-sharp", "sharp corner of the ROBOT PERIMETER (less than 135°)", B_SRC("R412"),
                     Actor.PART, involves=(PERIM_CORNER,), judged=Judge.INSPECTORS,
                     conditions=(Measured(subject=PERIM_CORNER, measure=Measure.ANGLE, basis=Basis.MEASURED,
                                          per=(Per.EACH_ITEM,), least=UNB, most=Angle(135), edges=Edges.BREAKS),))
NUMBER_WRAPPED = state("ach.team-number-wrapped-around-sharp-corner", "team number wrapped around a sharp corner",
                       B_SRC("R412"), Actor.PART, involves=(TEAM_NUMBER, own(SHARP_CORNER)), judged=Judge.INSPECTORS)
DIGITS_SPLIT = state("ach.team-number-digits-split-ambiguously", "digits split so the team number is ambiguous", B_SRC("R412"),
                     Actor.PART, involves=(TEAM_NUMBER,), judged=Judge.INSPECTORS)
SPLIT_DIM = dim("dim.team-number-digit-spacing", "spacing over ~4 in. may be ambiguous (guideline)", B_SRC("R412"), DIGITS_SPLIT,
                Measure.SPACING, nominal=inch(4), exact=APPROX)
LOGO_NUMERAL = state("ach.team-number-logo-for-numeral", "logo or icon substituted for a numeral", B_SRC("R412"), Actor.PART,
                     involves=(TEAM_NUMBER,), judged=Judge.INSPECTORS)
R412 = {
    "visible": req("req.r412-visible", "team number unambiguous from any point of view", B_SRC("R412"), ROBOT, Must.MUST,
                   demands=(ins(NUMBER_LEGIBLE),), when=INSP, judged=Judge.INSPECTORS),
    "a-kind": limit("limit.r412-a-numerals", "only white Arabic numerals", B_SRC("R412"), NOT_WHITE_ARABIC, Measure.COUNT,
                    most=Count(0), per=(Per.EACH_ROBOT,)),
    "a-height": limit("limit.r412-a-height", "numerals at least 3 3/4 in. high", B_SRC("R412"), NUMERAL, Measure.HEIGHT,
                      least=inch(Fraction(15, 4)), tolerance=TOL),
    "a-stroke": limit("limit.r412-a-stroke", "numerals at least 1/2 in. stroke width", B_SRC("R412"), NUMERAL, Measure.THICKNESS,
                      least=inch(Fraction(1, 2)), tolerance=TOL),
    "b": limit("limit.r412-b", "not wrapped around sharp corners", B_SRC("R412"), NUMBER_WRAPPED, Measure.COUNT, most=Count(0),
               per=(Per.EACH_ROBOT,)),
    "c": limit("limit.r412-c", "digits not split ambiguously", B_SRC("R412"), DIGITS_SPLIT, Measure.COUNT, most=Count(0),
               per=(Per.EACH_ROBOT,)),
    "d": limit("limit.r412-d", "no logos or icons for numerals", B_SRC("R412"), LOGO_NUMERAL, Measure.COUNT, most=Count(0),
               per=(Per.EACH_ROBOT,)),
}
# READING: R412 "stroke width": the numeral's THICKNESS of stroke (the box: "applies to the majority of the stroke",
# judged); "from as far as approximately 60 ft.": the distance at which the number must be unambiguous, a Dimension of
# that judged state; B: "sharp corners (less than 135°)" a part state of the corner typed by its ANGLE, which the
# wrapped state names; C's box guideline (~4 in.) a Dimension of the ambiguous split.
S("st.r412-1", "R412", "Team numbers must be displayed and positioned on the BUMPER cover such that an observer walking around the perimeter of the ROBOT can unambiguously tell the team’s number from any point of view, from as far as approximately 60 ft. (1 829 cm), and meet the following additional criteria:",
  "MUST", "thing.robot", "display team numbers", object=["ach.team-number-unambiguous"], demand=["STATE"], when=["INSPECTION"],
  rows=ids(R412["visible"], NUMBER_LEGIBLE, LEGIBLE_DIM, TEAM_NUMBER))
S("st.r412-a-1", "R412", "A. consist of only white Arabic numerals", "MUST", "ach.numeral-not-white-arabic", "consist of", item="A",
  measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R412["a-kind"], NUMERAL, NOT_WHITE_ARABIC))
S("st.r412-a-2", "R412", "at least 3 ¾ in. (~96 mm) high", "MUST", "thing.team-number-numeral", "high", item="A", measure="HEIGHT",
  number=num("3 3/4", None, "in"), when=["INSPECTION"], rows=ids(R412["a-height"]))
S("st.r412-a-3", "R412", "at least ½ in. (~13 mm) in stroke width,", "MUST", "thing.team-number-numeral", "stroke width", item="A",
  measure="THICKNESS", number=num("1/2", None, "in"), when=["INSPECTION"], rows=ids(R412["a-stroke"]))
S("st.r412-a-4", "R412", "The ½ in. (~13 mm) stroke width requirement applies to the majority of the stroke.", "IS",
  "limit.r412-a-stroke", "majority of the stroke (judged)", item="A", rows=ids(R412["a-stroke"]))
S("st.r412-b-1", "R412", "B. must not wrap around sharp corners (less than 135°) of the ROBOT PERIMETER,", "MUST",
  "ach.team-number-wrapped-around-sharp-corner", "wrap", item="B", measure="COUNT", number=num(None, "0", "items"),
  when=["INSPECTION"], rows=ids(R412["b"], NUMBER_WRAPPED, SHARP_CORNER))
S("st.r412-c-1", "R412", "C. must not split individual digits such that the team number is ambiguous, and", "MUST",
  "ach.team-number-digits-split-ambiguously", "split", item="C", measure="COUNT", number=num(None, "0", "items"),
  when=["INSPECTION"], rows=ids(R412["c"], DIGITS_SPLIT))
S("st.r412-c-2", "R412", "As a guideline, spacing between digits or groups of digits which exceeds ~4 in. (~101 mm) may be ambiguous.",
  "IS", "ach.team-number-digits-split-ambiguously", "guideline", item="C", measure="SPACING", number=num("4", None, "in"),
  holds="WHILE", rows=ids(SPLIT_DIM))
S("st.r412-d-1", "R412", "D. may not substitute logos or icons for numerals.", "MUST", "ach.team-number-logo-for-numeral",
  "substitute", item="D", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R412["d"], LOGO_NUMERAL))
S("st.r412-2", "R412", "There is no prohibition against splitting team numbers onto different sections of BUMPER. ... Excessive material usage as part of any team number marking will invite close scrutiny.",
  "IS", "req.r412-visible", "notes", rows=ids(R412["visible"]))

# ---------------------------------------------------------------- 8.5 Motors & Actuators (R501-R506)
T81S, T81 = table_source("Table 8-1")
T82S, T82 = table_source("Table 8-2")
MOTOR_KIND = part("thing.motor-or-actuator", "motor or actuator", (R("R501"),), (ROBOT,))
LOAD_KIND = part("thing.electrical-load", "electrical load", (R("R505"),), (ROBOT,))
PRD_KIND = part("thing.power-regulating-device", "power regulating device", (R("R504"),), (ROBOT,))
# Table 8-2 names (read as printed) and the Table 8-1 motor each is (READING: "VEXpro BAG" is Table 8-1's "VEX BAG";
# "WCP" is "West Coast Products"; "KOP Automotive Motors" the "Current/former KOP automotive motors"; the other
# short names are Table 8-1's rows without the maker).
T82_TO_T81 = {"AndyMark RedLine Motor": "AndyMark RedLine Motor", "Banebots": "Banebots", "CIM": "CIM",
              "CTR Electronics Minion": "CTR Electronics Minion", "REV Robotics NEO Brushless": "REV Robotics NEO Brushless",
              "REV Robotics NEO 550": "REV Robotics NEO 550", "REV Robotics NEO Vortex": "REV Robotics NEO Vortex",
              "VEX Mini-CIM": "VEX Mini-CIM", "WCP RS775 Pro": "West Coast Products RS775 Pro",
              "AndyMark 9015": "AndyMark 9015", "VEXpro BAG": "VEX BAG", "AndyMark PG": "AndyMark PG",
              "KOP Automotive Motors": "Current/former KOP automotive motors", "NeveRest": "AndyMark NeveRest",
              "Snow Blower Motor": "AndyMark Snow Blower Motor", "REV Robotics HD Hex": "REV Robotics HD Hex",
              "CTR Electronics/VEX Falcon 500": "CTR Electronics/VEX Robotics Falcon 500",
              "Nidec Dynamo BLDC Motor w/ Controller": "Nidec Dynamo BLDC Motor",
              "Playing With Fusion Venom": "Playing with Fusion Venom", "WCP Kraken X44": "West Coast Products Kraken x44",
              "WCP Kraken X60": "West Coast Products Kraken x60"}
# The integrated controllers R504 lists for "integral" motors only (written here: Table 8-2 puts those motors on them).
R504_SRC = (R("R504"),)
TALON_FX = part("thing.prd-talon-fx", "Talon FX Motor Controller (P/N 217-6515, 19-708850, am-6515, am-6515_Short, WCP-0940, WCP-0941)",
                R504_SRC, (CIRCUIT,))
NIDEC_CTRL = part("thing.prd-nidec-dynamo", "Nidec Dynamo, BLDC Motor with Controller (P/N 840205-000, am-3740)", R504_SRC, (CIRCUIT,))
VENOM_CTRL = part("thing.prd-venom", "Venom Motor with Controller (P/N BDC-10001)", R504_SRC, (CIRCUIT,))
INTEGRAL = {"CTR Electronics/VEX Robotics Falcon 500": TALON_FX, "West Coast Products Kraken x44": TALON_FX,
            "West Coast Products Kraken x60": TALON_FX, "Nidec Dynamo BLDC Motor": NIDEC_CTRL,
            "Playing with Fusion Venom": VENOM_CTRL}
_col_holder = {1: MC, 2: RELAY, 3: PCTRL}
_holders, _note = {}, {}
for _r in T82["rows"][1:]:
    _ents = _r["cells"][0]["entries"]
    for _e in _ents:
        _name = T82_TO_T81.get(_e, _e)
        _holders[_name] = [_col_holder[c] for c in (1, 2, 3) if _r["values"][c].startswith("Yes")]
        _note[_name] = tuple(_r["values"][1:])
MOTORS = {}
for _r in T81["rows"][1:22]:
    _name = _r["values"][0]
    _parts = tuple(_holders[_name]) + ((INTEGRAL[_name],) if _name in INTEGRAL else ())
    _pn = " ".join(v for v in _r["values"][1:] if v)
    MOTORS[_name] = part("thing.motor-" + _name.lower().replace("/", "-").replace(" ", "-").replace(",", ""),
                         f"{_name} ({_pn})"[:100], (R("R501"), T81S, T82S), _parts)
# Other loads of Table 8-2 and the other rows of Table 8-1
LIN_ACT = part("thing.linear-actuator", "COTS linear actuator", (R("R501"), T81S, T82S), (MC, RELAY))
SOLENOID = part("thing.electric-solenoid", "electrical solenoid actuator", (R("R501"), T81S, T82S), (MC, RELAY, PC_CHANNEL))
MAGNET = part("thing.electromagnet", "electromagnet", (R("R501"), T81S), (CIRCUIT,))
COMPRESSOR = part("thing.compressor", "compressor", (R("R501"), T81S, T82S), (RELAY, PCTRL))
VALVE = part("thing.pneumatic-solenoid-valve", "pneumatic solenoid valve", (T82S, R("R804")), (RELAY, PC_CHANNEL))
CUSTOM = part("thing.custom-circuit", "CUSTOM CIRCUIT", (T82S, R("R614"), gloss("CUSTOM CIRCUIT")), (MC, RELAY, PCTRL, CIRCUIT))
COTS_COMPUTER = part("thing.cots-computing-device", "COTS computing device", (R("R501"), R("R602"), T81S), (ROBOT,))
COTS_SENSOR = part("thing.cots-sensor", "COTS sensor (e.g. LIDAR, scanning sonar)", (R("R501"), T81S), (ROBOT,))
FAN = part("thing.fan", "fan", (R("R501"), T81S), (CIRCUIT, MC))
HDD_MOTOR = part("thing.hard-drive-motor", "hard drive motor of a legal COTS computing device", (R("R501"), T81S), (COTS_COMPUTER,))
VIBE_MOTOR = part("thing.vibration-autofocus-motor", "factory installed vibration or autofocus motor", (R("R501"), T81S),
                  (COTS_COMPUTER,))
ROBORIO = part("thing.roborio", "NI roboRIO or roboRIO 2.0", (R("R701"), R("R506")), (ROBOT,), Count(1))
ROBORIO_PWM = part("thing.roborio-pwm-port", "PWM port on the roboRIO", (R("R506"), R("R712")), (ROBORIO,))
SPARTAN_PWM = part("thing.spartan-pwm-port", "PWM port on a WCP Spartan Sensor Board (P/N WCP-0045)", (R("R506"), R("R712")), (ROBOT,))
SPM = part("thing.servo-power-module", "REV Robotics Servo Power Module (P/N REV-11-1144)", (R("R506"), R("R621")), (CIRCUIT,))
SERVO_HUB = part("thing.servo-hub", "REV Robotics Servo Hub (P/N REV-11-1855)", (R("R504"), R("R506")), (SERVO_CTRL,))
SERVO_ROT = part("thing.rotational-servo", "PWM COTS rotational servo", (R("R501"), T81S), (ROBORIO_PWM, SPARTAN_PWM, SPM, SERVO_HUB))
SERVO_LIN = part("thing.linear-servo", "PWM COTS linear servo", (R("R501"), T81S), (ROBORIO_PWM, SPARTAN_PWM, SPM, SERVO_HUB))
SENSOR_MOTOR = part("thing.sensor-motor", "motor integral to a COTS sensor", (R("R501"), T81S), (COTS_SENSOR,))
SENSOR_MODIFIED = state("ach.cots-sensor-modified", "COTS sensor modified other than to facilitate mounting", (R("R501"), T81S),
                        Actor.PART, involves=(COTS_SENSOR,), judged=Judge.INSPECTORS)
LSE = thing("thing.linear-actuators-solenoids-electromagnets", "COTS linear actuators, electrical solenoid actuators, electromagnets",
            (R("R501"), T81S), ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (), members=(LIN_ACT, SOLENOID, MAGNET))
SOL_MAG = thing("thing.solenoids-and-electromagnets", "electrical solenoid actuators and electromagnets", (R("R501"), T81S),
                ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (), members=(SOLENOID, MAGNET))
_at = lambda v: Measured(subject=None, measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM,),
                         least=Voltage(v), most=Voltage(v), edges=Edges.ALLOWED)
R501_LIST = req("req.r501", "the only motors and actuators permitted", (R("R501"), T81S), ROBOT, Must.ONLY_THESE,
                among=(MOTOR_KIND,), involves=(*(own(m) for m in MOTORS.values()), own(FAN), own(HDD_MOTOR), own(VIBE_MOTOR),
                                               own(SERVO_ROT), own(SERVO_LIN), own(SENSOR_MOTOR), own(COMPRESSOR),
                                               own(LIN_ACT), own(SOLENOID), own(MAGNET)),
                when=INSP, judged=Judge.INSPECTORS)
R501 = {
    "fan-size": limit("limit.r501-fan-size", "fans no greater than 120 mm (nominal)", (R("R501"), T81S), FAN, Measure.WIDTH,
                      most=Length(120, "mm"), basis=Basis.STATED_BY_MAKER),
    "fan-power": limit("limit.r501-fan-power", "fans rated at most 10 W continuous at 12 V", (R("R501"), T81S), FAN,
                       Measure.POWER, most=Power(10), basis=Basis.STATED_BY_MAKER,
                       conditions=(Measured(subject=FAN, measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER,
                                            per=(Per.EACH_ITEM,), least=Voltage(12), most=Voltage(12), edges=Edges.ALLOWED),)),
    "servo-current": limit("limit.r501-rotational-servo-stall", "rotational servo stall current at most 4 A at 6 V",
                           (R("R501"), T81S), SERVO_ROT, Measure.CURRENT, most=Current(4), basis=Basis.STATED_BY_MAKER,
                           conditions=(Measured(subject=SERVO_ROT, measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER,
                                                per=(Per.EACH_ITEM,), least=Voltage(6), most=Voltage(6), edges=Edges.ALLOWED),)),
    "servo-power": limit("limit.r501-rotational-servo-power", "rotational servo mechanical output power at most 8 W at 6 V",
                         (R("R501"), T81S), SERVO_ROT, Measure.OUTPUT_POWER, most=Power(8), basis=Basis.STATED_BY_MAKER,
                         conditions=(Measured(subject=SERVO_ROT, measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER,
                                              per=(Per.EACH_ITEM,), least=Voltage(6), most=Voltage(6), edges=Edges.ALLOWED),)),
    "linear-servo": limit("limit.r501-linear-servo-stall", "linear servo max stall current at most 1 A at 6 V", (R("R501"), T81S),
                          SERVO_LIN, Measure.CURRENT, most=Current(1), basis=Basis.STATED_BY_MAKER,
                          conditions=(Measured(subject=SERVO_LIN, measure=Measure.VOLTAGE, basis=Basis.STATED_BY_MAKER,
                                               per=(Per.EACH_ITEM,), least=Voltage(6), most=Voltage(6), edges=Edges.ALLOWED),)),
    "sensor": limit("limit.r501-sensor-unmodified", "COTS sensor not modified except to facilitate mounting", (R("R501"), T81S),
                    SENSOR_MODIFIED, Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,)),
    "compressor": limit("limit.r501-compressor-count", "1 compressor", (R("R501"), T81S, R("R806")), COMPRESSOR, Measure.COUNT,
                        most=Count(1), per=(Per.EACH_ROBOT,)),
    "lse-12v": limit("limit.r501-rated-12v", "linear actuators, solenoids, electromagnets rated for 12 V", (R("R501"), T81S),
                     LSE, Measure.VOLTAGE, least=Voltage(12), most=Voltage(12), basis=Basis.STATED_BY_MAKER,
                     conditions=(Measured(subject=LSE, measure=Measure.VOLTAGE, basis=Basis.MEASURED, per=(Per.EACH_ITEM,),
                                          least=UNB, most=Voltage(24), edges=Edges.BREAKS),)),
    "sm-24v": limit("limit.r501-rated-24v", "solenoids or electromagnets used at 24 V rated for 24 V", (R("R501"), T81S),
                    SOL_MAG, Measure.VOLTAGE, least=Voltage(24), most=Voltage(24), basis=Basis.STATED_BY_MAKER,
                    conditions=(Measured(subject=SOL_MAG, measure=Measure.VOLTAGE, basis=Basis.MEASURED, per=(Per.EACH_ITEM,),
                                         least=Voltage(24), most=UNB, edges=Edges.ALLOWED),)),
    "lse-breaker": limit("limit.r501-breaker-20a", "downstream of a breaker 20 A or less", (R("R501"), T81S, R("R505"), T82S),
                         BREAKER, Measure.CURRENT, most=Current(20), basis=Basis.STATED_BY_MAKER, per=(Per.EACH_ITEM, CIRCUIT),
                         conditions=(Measured(subject=LSE, measure=Measure.COUNT, basis=Basis.MEASURED, per=(CIRCUIT,),
                                              least=Count(1), most=UNB, edges=Edges.ALLOWED),)),
}
# READING: Table 8-1's bottom rows. "used at 24V": the voltage it runs at (MEASURED) of the same item, so 12 V rating
# below 24 V and 24 V rating at 24 V (complementary conditions, `patterns unless`); linear actuators have no 24 V way.
# "(20A breaker max)" for linear actuators in Table 8-2 is the same bound as R501's "wired downstream of a breaker
# 20A or less": one Limit citing both. "PWM COTS", "factory installed", "legal" are qualities INSPECTORS judge (labels).
for _n, _r in enumerate(T81["rows"][1:], 1):
    _v0 = _r["values"][0]
    if _n <= 21:
        S(f"st.table-8-1-{_n}", "Table 8-1", _r["quote"], "ONLY_THESE", "thing.robot", "permitted motor", among=["thing.motor-or-actuator"],
          object=[f"{MOTORS[_v0].id}:OWN"], when=["INSPECTION"], rows=ids(R501_LIST, MOTORS[_v0]))
S("st.table-8-1-22", "Table 8-1", T81["rows"][22]["quote"], "MUST", "thing.fan", "fan", measure="WIDTH", number=num(None, "120", "mm"),
  when=["INSPECTION"], rows=ids(R501_LIST, FAN, R501["fan-size"]))
S("st.table-8-1-22b", "Table 8-1", "rated electrical input power no greater than 10 watts (W) continuous duty at 12 volts (VDC)", "MUST",
  "thing.fan", "rated input power", measure="POWER", number=num(None, "10", "W"), conditions=[("AMOUNT", "at 12 volts (VDC)")],
  when=["INSPECTION"], rows=ids(R501["fan-power"]))
S("st.table-8-1-23", "Table 8-1", T81["rows"][23]["quote"], "ONLY_THESE", "thing.robot", "permitted", among=["thing.motor-or-actuator"],
  object=["thing.hard-drive-motor:OWN"], when=["INSPECTION"], rows=ids(R501_LIST, HDD_MOTOR, COTS_COMPUTER))
S("st.table-8-1-24", "Table 8-1", T81["rows"][24]["quote"], "ONLY_THESE", "thing.robot", "permitted", among=["thing.motor-or-actuator"],
  object=["thing.vibration-autofocus-motor:OWN"], when=["INSPECTION"], rows=ids(R501_LIST, VIBE_MOTOR))
S("st.table-8-1-25", "Table 8-1", "PWM COTS rotational servos with stall current ≤ 4A", "MUST", "thing.rotational-servo", "stall current",
  measure="CURRENT", number=num(None, "4", "A"), conditions=[("AMOUNT", "at 6V")], when=["INSPECTION"],
  rows=ids(R501_LIST, SERVO_ROT, R501["servo-current"]))
S("st.table-8-1-25b", "Table 8-1", "mechanical output power ≤ 8W at 6V.", "MUST", "thing.rotational-servo", "output power",
  measure="OUTPUT_POWER", number=num(None, "8", "W"), conditions=[("AMOUNT", "at 6V")], when=["INSPECTION"], rows=ids(R501["servo-power"]))
S("st.table-8-1-25c", "Table 8-1", "PWM COTS linear servos with max stall current ≤ 1A at 6V.", "MUST", "thing.linear-servo", "stall current",
  measure="CURRENT", number=num(None, "1", "A"), conditions=[("AMOUNT", "at 6V")], when=["INSPECTION"],
  rows=ids(SERVO_LIN, R501["linear-servo"]))
S("st.table-8-1-26", "Table 8-1", T81["rows"][26]["quote"], "MUST", "ach.cots-sensor-modified", "not modified", measure="COUNT",
  number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R501_LIST, SENSOR_MOTOR, COTS_SENSOR, SENSOR_MODIFIED, R501["sensor"]))
S("st.table-8-1-27", "Table 8-1", T81["rows"][27]["quote"], "MUST", "thing.compressor", "1 compressor", measure="COUNT",
  number=num(None, "1", "items"), when=["INSPECTION"], rows=ids(R501_LIST, COMPRESSOR, R501["compressor"]))
S("st.table-8-1-28", "Table 8-1", "COTS linear actuators, electrical solenoid actuators, or electromagnets rated for 12V", "MUST",
  "thing.linear-actuators-solenoids-electromagnets", "rated", measure="VOLTAGE", number=num("12", "12", "V"),
  exceptions=[("ELSEWHERE", "used at 24V must be rated for 24V")], when=["INSPECTION"],
  rows=ids(R501_LIST, LIN_ACT, SOLENOID, MAGNET, LSE, R501["lse-12v"]))
S("st.table-8-1-28b", "Table 8-1", "and wired downstream of a breaker 20A or less.", "MUST", "thing.circuit-breaker", "rated",
  measure="CURRENT", number=num(None, "20", "A"), conditions=[("AMOUNT", "a circuit with a linear actuator, solenoid actuator or electromagnet")],
  when=["INSPECTION"], rows=ids(R501["lse-breaker"]))
S("st.table-8-1-28c", "Table 8-1", "Electrical solenoid actuators or electromagnets used at 24V must be rated for 24V.", "MUST",
  "thing.solenoids-and-electromagnets", "rated", measure="VOLTAGE", number=num("24", "24", "V"), conditions=[("AMOUNT", "used at 24V")],
  when=["INSPECTION"], rows=ids(SOL_MAG, R501["sm-24v"]))
S("st.r501-1", "R501", "The only motors and actuators permitted include the following (in any quantity):", "ONLY_THESE", "thing.robot",
  "permitted", among=["thing.motor-or-actuator"], when=["INSPECTION"], rows=ids(R501_LIST, MOTOR_KIND))
S("st.r501-2", "R501", "For servos, note that the roboRIO is limited to a max current output of 2.2A on the 6V rail (12.4W of electrical input power). ... Servo mechanical output power is approximated by the following formula (using 6V data reported by manufacturer): Mechanical Output Power (in W) = 0.25 x (Stall Torque in N-m) x (No Load Speed in rad/s). ... AndyMark PG Gearmotors are sold with labeling based on the entire assembly.",
  "IS", "limit.r501-rotational-servo-power", "notes (formula stays in the quote)", rows=ids(R501["servo-power"]))
S("st.table-8-1-head", "Table 8-1", T81["rows"][0]["quote"], "IS", "req.r501", "column heads", scope="OUT_NOT_A_RULE")

PROPULSION = state("ach.propulsion-motor", "propulsion motor (enables the ROBOT to move around the FIELD surface)", (R("R502"),),
                   Actor.PART, involves=(MOTOR_KIND,), judged=Judge.INSPECTORS)
R502 = limit("limit.r502", "at most 4 propulsion motors", (R("R502"),), PROPULSION, Measure.COUNT, most=Count(4), per=(Per.EACH_ROBOT,))
S("st.r502-1", "R502", "A ROBOT may not have more than 4 propulsion motors.", "MUST", "ach.propulsion-motor", "have", measure="COUNT",
  number=num(None, "4", "items"), when=["INSPECTION"], rows=ids(R502))
S("st.r502-2", "R502", "A propulsion motor is a motor that enables the ROBOT to move around the FIELD surface. Motors that generate small amounts of thrust as a secondary or incidental feature are not considered propulsion motors.",
  "IS", "ach.propulsion-motor", "propulsion motor (judged; examples A-C)", holds="WHILE", rows=ids(PROPULSION))

MOTOR_EXEMPT = {k: part(f"thing.motor-{k}", n, (R("R503"),), (MOTOR_KIND,)) for k, n in (
    ("mounting-brackets", "motor mounting brackets and output shaft/interface"), ("electrical-leads", "motor electrical leads"),
    ("window-motor-locking-pins", "locking pins on window motors (P/N 262100-3030, 262100-3040)"),
    ("kop-connector-housings", "connector housings on KOP automotive motors"),
    ("nidec-wiring-harness", "wiring harness of the Nidec Dynamo BLDC Motor"),
    ("plug-screws", "#10-32 plug screws of the Falcon 500 and Kraken X60"), ("electrical-terminals", "motor electrical terminals"))}
R503 = req("req.r503", "motors, servos, and electric solenoids not modified", (R("R503"),), ROBOT, Must.MUST_NOT,
           involves=(own(MOTOR_KIND), own(SERVO_ROT), own(SERVO_LIN), own(SOLENOID)),
           excludes=tuple(own(x) for x in MOTOR_EXEMPT.values()), when=INSP, judged=Judge.INSPECTORS)
# READING: R503 (`patterns modified`): MUST_NOT modify; the parts A-D, F, H, I name are `excludes`; the kinds of work
# E (servos as the maker specifies), G (labeling), J (repairs), K (maintenance) stay in the quote.
S("st.r503-1", "R503", "The integral mechanical and electrical system of any motor must not be modified. Motors, servos, and electric solenoids used on the ROBOT shall not be modified in any way, except as follows:",
  "MUST_NOT", "thing.robot", "modify", object=["thing.motor-or-actuator:OWN", "thing.rotational-servo:OWN", "thing.linear-servo:OWN", "thing.electric-solenoid:OWN"],
  demand=["JUDGED"], exceptions=[("LEFT_OUT", "A-K")], when=["INSPECTION"], rows=ids(R503))
for _it, _k, _q in (("A", "mounting-brackets", "A. The mounting brackets and/or output shaft/interface may be modified to facilitate the physical connection of the motor to the ROBOT and actuated part."),
                    ("B", "electrical-leads", "B. The electrical leads may be trimmed to length as necessary and connectors or splices to additional wiring may be added."),
                    ("C", "window-motor-locking-pins", "C. The locking pins on the window motors (P/N 262100-3030 and 262100-3040) may be removed."),
                    ("D", "kop-connector-housings", "D. The connector housings on KOP automotive motors listed in Table 8-1 may be modified to facilitate lead connections."),
                    ("F", "nidec-wiring-harness", "F. The wiring harness of the Nidec Dynamo BLDC Motor may be modified as documented by FIRST in Nidec Dynamo BLDC Motor with Controller."),
                    ("H", "plug-screws", "H. Any number of #10-32 plug screws may be removed from the Falcon 500 and the Kraken X60."),
                    ("I", "electrical-terminals", "I. Insulation may be applied to electrical terminals.")):
    S(f"st.r503-{_it.lower()}-1", "R503", _q, "MAY", "thing.robot", "modify", item=_it, exceptions=[("LEFT_OUT", _q)],
      rows=ids(R503, MOTOR_EXEMPT[_k]))
S("st.r503-e-1", "R503", "E. Servos may be modified as specified by the manufacturer (e.g. re-programming or modification for continuous rotation). ... G. Minimal labeling may be applied to indicate device purpose, connectivity, functional performance, etc. ... J. Repairs, provided the original performance and specifications are unchanged. ... K. Maintenance recommended by the manufacturer.",
  "MAY", "req.r503", "kinds of work allowed (in the quote)", item="E", rows=ids(R503))
S("st.r503-2", "R503", "The intent of this rule is to allow teams to modify mounting tabs and the like, not to gain a weight reduction by potentially compromising the structural integrity of any motor.",
  "IS", "req.r503", "intent", rows=ids(R503))

# R504 power regulating devices
_r504 = [("a", "dmc-60", "DMC 60/DMC 60c Motor Controller (P/N 410-334-1, 410-334-2)", "A"),
         ("b", "jaguar", "Jaguar Motor Controller (P/N MDL-BDC, MDL-BDC24, and 217-3367)", "A"),
         ("c", "koors40", "Koors40 Motor Controller (P/N am-5600)", "A"), ("e", "sd540", "SD540 Motor Controller", "A"),
         ("f", "spark-flex", "Spark Flex Motor Controller (P/N REV-11-2159, am-5276)", "A"),
         ("g", "spark", "Spark Motor Controller (P/N REV-11-1200, am-4260)", "A"),
         ("h", "spark-max", "Spark MAX Motor Controller (P/N REV-11-2158, am-4261)", "A"),
         ("j", "talon-fxs", "Talon FXS Motor Controller (P/N 24-708883, WCP-1692)", "A"),
         ("k", "talon", "Talon Motor Controller (P/N CTRE_Talon, CTRE_Talon_SR, and am-2195)", "A"),
         ("l", "talon-srx", "Talon SRX Motor Controller (P/N 217-8080, am-2854, 14-838288)", "A"),
         ("m", "thrifty-nova", "Thrifty Nova (P/N TTB-0100)", "A"), ("o", "victor-884", "Victor 884 Motor Controller", "A"),
         ("p", "victor-888", "Victor 888 Motor Controller (P/N 217-2769)", "A"),
         ("q", "victor-sp", "Victor SP Motor Controller (P/N 217-9090, am-2855, 14-868380)", "A"),
         ("r", "victor-spx", "Victor SPX Motor Controller (P/N 217-9191, 17-868388, am-3748)", "A"),
         ("a", "spike", "Spike H-Bridge Relay (P/N 217-0220 and SPIKE-RELAY-H)", "B"),
         ("b", "automation-direct", "Automation Direct Relay (P/N AD-SSR6M12-DC-200D, AD-SSRM6M25-DC-200D, AD-SSR6M40-DC-200D)", "B"),
         ("c", "pdh-switched-channel", "Power Distribution Hub (PDH) switched channel (P/N REV-11-1850)", "B"),
         ("a", "pcm", "Pneumatics Control Module (P/N am-2858, 217-4243)", "C"), ("b", "ph", "Pneumatic Hub (P/N REV-11-1852)", "C")]
PRD = {k: part(f"thing.prd-{k}", n, R504_SRC, (CIRCUIT,)) for _i, k, n, _g in _r504}
PRD.update({"talon-fx": TALON_FX, "nidec-dynamo": NIDEC_CTRL, "venom": VENOM_CTRL, "servo-hub": SERVO_HUB})
JAGUAR_PWM = state("ach.jaguar-pwm-only", "Jaguar connected to PWM only", R504_SRC, Actor.PART, involves=(PRD["jaguar"],),
                   judged=Judge.INSPECTORS)
PDH_SW_CUSTOM = state("ach.pdh-switched-channel-custom-only", "PDH switched channel controlling non-actuator CUSTOM CIRCUITS only",
                      R504_SRC, Actor.PART, involves=(PRD["pdh-switched-channel"],), judged=Judge.INSPECTORS)
_r504_members = tuple(own(JAGUAR_PWM) if k == "jaguar" else own(PDH_SW_CUSTOM) if k == "pdh-switched-channel" else own(v)
                      for k, v in PRD.items())
ACTUATORS_NEEDING_PRD = thing("thing.actuators-needing-prd", "actuators other than servos, fans and motors integral to sensors or COTS computing devices",
                              R504_SRC, ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (),
                              members=(*MOTORS.values(), COMPRESSOR, LIN_ACT, SOLENOID, MAGNET))
UNREGULATED = state("ach.actuator-without-prd", "actuator not controlled by a power regulating device", R504_SRC, Actor.PART,
                    involves=(ACTUATORS_NEEDING_PRD,), judged=Judge.INSPECTORS)
R504 = {"each": limit("limit.r504-each-actuator", "each actuator controlled by a power regulating device", R504_SRC, UNREGULATED,
                      Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,)),
        "list": req("req.r504", "the only power regulating devices for actuators", R504_SRC, ROBOT, Must.ONLY_THESE,
                    among=(PRD_KIND,), involves=_r504_members, when=INSP, judged=Judge.INSPECTORS),
        "talon-fx": req("req.r504-talon-fx", "Talon FX controls integral Falcon 500, Kraken X60, Kraken X44 only", R504_SRC,
                        TALON_FX, Must.ONLY_THESE, among=(MOTOR_KIND,),
                        involves=(own(MOTORS["CTR Electronics/VEX Robotics Falcon 500"]), own(MOTORS["West Coast Products Kraken x60"]),
                                  own(MOTORS["West Coast Products Kraken x44"])), when=INSP, judged=Judge.INSPECTORS),
        "nidec": req("req.r504-nidec", "Nidec Dynamo controller controls its integral actuator only", R504_SRC, NIDEC_CTRL,
                     Must.ONLY_THESE, among=(MOTOR_KIND,), involves=(own(MOTORS["Nidec Dynamo BLDC Motor"]),), when=INSP,
                     judged=Judge.INSPECTORS),
        "venom": req("req.r504-venom", "Venom controller controls its integral motor only", R504_SRC, VENOM_CTRL, Must.ONLY_THESE,
                     among=(MOTOR_KIND,), involves=(own(MOTORS["Playing with Fusion Venom"]),), when=INSP, judged=Judge.INSPECTORS)}
# READING: R504 "With the exception of servos, fans, or motors integral to sensors of COTS computing devices": the
# group of actuators that need a device leaves those out (members). "connected to PWM only", "for controlling
# non-actuator CUSTOM CIRCUITS only": a member allowed only in one setting is that part state on the list; "for
# controlling integral ... only": an allow-list each way (`patterns only`), the motor's side in R505 (Table 8-2,
# "integrated controller only").
S("st.r504-1", "R504", "With the exception of servos, fans, or motors integral to sensors of COTS computing devices permitted in R501, each actuator must be controlled by a power regulating device.",
  "MUST", "ach.actuator-without-prd", "be controlled", measure="COUNT", number=num(None, "0", "items"),
  exceptions=[("LEFT_OUT", "servos, fans, or motors integral to sensors of COTS computing devices")], when=["INSPECTION"],
  rows=ids(R504["each"], ACTUATORS_NEEDING_PRD, UNREGULATED))
S("st.r504-2", "R504", "The only power regulating devices for actuators permitted on the ROBOT include:", "ONLY_THESE", "thing.robot",
  "permitted", among=["thing.power-regulating-device"], object=[f"{m.of.id}:OWN" for m in _r504_members], when=["INSPECTION"],
  rows=ids(R504["list"], PRD_KIND, *[v for k, v in PRD.items() if k not in ("talon-fx", "nidec-dynamo", "venom", "servo-hub")]))
S("st.r504-a-1", "R504", "A. motor controllers: ... b. Jaguar Motor Controller (P/N MDL-BDC, MDL-BDC24, and 217-3367) connected to PWM only,",
  "ONLY_THESE", "thing.robot", "Jaguar", item="A", among=["thing.power-regulating-device"], object=["ach.jaguar-pwm-only:OWN"],
  when=["INSPECTION"], rows=ids(R504["list"], JAGUAR_PWM))
S("st.r504-a-2", "R504", "i. Talon FX Motor Controller (P/N 217-6515, 19-708850, am-6515, am-6515_Short, WCP-0940, WCP-0941) for controlling integral Falcon 500, Kraken X60, Kraken X44 only,",
  "ONLY_THESE", "thing.prd-talon-fx", "control", item="A", among=["thing.motor-or-actuator"], when=["INSPECTION"],
  rows=ids(R504["talon-fx"], TALON_FX))
S("st.r504-a-3", "R504", "d. Nidec Dynamo, BLDC Motor with Controller to control integral actuator only (P/N 840205-000, am-3740)",
  "ONLY_THESE", "thing.prd-nidec-dynamo", "control", item="A", among=["thing.motor-or-actuator"], when=["INSPECTION"],
  rows=ids(R504["nidec"], NIDEC_CTRL))
S("st.r504-a-4", "R504", "n. Venom Motor with Controller (P/N BDC-10001) for controlling integral motor only,", "ONLY_THESE",
  "thing.prd-venom", "control", item="A", among=["thing.motor-or-actuator"], when=["INSPECTION"], rows=ids(R504["venom"], VENOM_CTRL))
S("st.r504-b-1", "R504", "c. Power Distribution Hub (PDH) switched channel (P/N REV-11-1850) for controlling non-actuator CUSTOM CIRCUITS only.",
  "ONLY_THESE", "thing.robot", "PDH switched channel", item="B", among=["thing.power-regulating-device"],
  object=["ach.pdh-switched-channel-custom-only:OWN"], when=["INSPECTION"], rows=ids(R504["list"], PDH_SW_CUSTOM))
S("st.r504-d-1", "R504", "D. servo controllers: ... a. Servo Hub (P/N REV-11-1855)", "ONLY_THESE", "thing.robot", "servo controller",
  item="D", among=["thing.power-regulating-device"], object=["thing.servo-hub:OWN"], when=["INSPECTION"], rows=ids(R504["list"]))
S("st.r504-3", "R504", "Note: The Automation Direct Relays are single directional. Per R504 they may not be wired together in an attempt to provide bi-directional control.",
  "IS", "thing.prd-automation-direct", "note (judged wiring)", rows=ids(PRD["automation-direct"]))

# R505 Table 8-2: per holder (Pass 5 holders)
_grp = lambda key, label, members: thing(f"thing.loads-{key}", label, (T82S, R("R505")), ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (),
                                         members=tuple(members))
_by = lambda r: [MOTORS[T82_TO_T81[e]] if e in T82_TO_T81 else None for e in r["cells"][0]["entries"]]
LOADS_A, LOADS_B, LOADS_C, LOADS_INT = (_by(T82["rows"][i]) for i in (1, 2, 3, 5))
ALL_LOADS = _grp("all", "electrical loads of Table 8-2", (*LOADS_A, *LOADS_B, *LOADS_C, *LOADS_INT, LIN_ACT, COMPRESSOR, VALVE,
                                                          SOLENOID, CUSTOM))
MC_DEFAULT = _grp("mc-one-only", "loads a motor controller drives alone (no note)", (*LOADS_A, LIN_ACT, *LOADS_INT))
MC_TWO = _grp("mc-up-to-2", "loads up to 2 per motor controller", (*LOADS_B, *LOADS_C))
RELAY_DEFAULT = _grp("relay-one-only", "loads a relay module drives alone (no note)", (*LOADS_C, LIN_ACT, COMPRESSOR))
PC_CHANNEL_ONE = _grp("pc-channel-one", "loads 1 per pneumatics controller channel", (VALVE, SOLENOID))
_one = lambda: Count(1)
R505 = {
    "mc-list": req("req.r505-motor-controller", "loads a motor controller may control", (R("R505"), T82S), MC, Must.ONLY_THESE,
                   among=(LOAD_KIND,), involves=tuple(own(x) for x in (*LOADS_A, *LOADS_B, *LOADS_C, LIN_ACT, *LOADS_INT, SOLENOID, CUSTOM)),
                   when=INSP, judged=Judge.INSPECTORS),
    "relay-list": req("req.r505-relay-module", "loads a relay module may control", (R("R505"), T82S), RELAY, Must.ONLY_THESE,
                      among=(LOAD_KIND,), involves=tuple(own(x) for x in (*LOADS_C, LIN_ACT, COMPRESSOR, VALVE, SOLENOID, CUSTOM)),
                      when=INSP, judged=Judge.INSPECTORS),
    "pc-list": req("req.r505-pneumatics-controller", "loads a pneumatics controller may control", (R("R505"), T82S), PCTRL,
                   Must.ONLY_THESE, among=(LOAD_KIND,), involves=tuple(own(x) for x in (COMPRESSOR, VALVE, SOLENOID, CUSTOM)),
                   when=INSP, judged=Judge.INSPECTORS),
    "mc-one": limit("limit.r505-motor-controller-one", "a motor controller with an un-noted load controls only 1 load",
                    (R("R505"), T82S), ALL_LOADS, Measure.COUNT, most=Count(1), per=(MC,),
                    conditions=(Measured(subject=MC_DEFAULT, measure=Measure.COUNT, basis=Basis.MEASURED, per=(MC,),
                                         least=Count(1), most=UNB, edges=Edges.ALLOWED),)),
    "mc-two": limit("limit.r505-motor-controller-up-to-2", "up to 2 per controller", (R("R505"), T82S), MC_TWO, Measure.COUNT,
                    most=Count(2), per=(MC,)),
    "relay-one": limit("limit.r505-relay-one", "a relay module with an un-noted load controls only 1 load", (R("R505"), T82S),
                       ALL_LOADS, Measure.COUNT, most=Count(1), per=(RELAY,),
                       conditions=(Measured(subject=RELAY_DEFAULT, measure=Measure.COUNT, basis=Basis.MEASURED, per=(RELAY,),
                                            least=Count(1), most=UNB, edges=Edges.ALLOWED),)),
    "pc-channel": limit("limit.r505-pneumatics-channel", "1 per channel", (R("R505"), T82S), PC_CHANNEL_ONE, Measure.COUNT,
                        most=Count(1), per=(PC_CHANNEL,)),
    "pc-compressor": limit("limit.r505-pneumatics-compressor", "a pneumatics controller controls 1 compressor", (R("R505"), T82S),
                           COMPRESSOR, Measure.COUNT, most=Count(1), per=(PCTRL,)),
}
INT_ONLY = {m.id: req(f"req.r505-{m.id.split('.', 1)[1]}-integrated", f"{m.label[:60]}: integrated controller only",
                      (R("R505"), T82S), m, Must.ONLY_THESE, among=(PRD_KIND,), involves=(own(INTEGRAL[n]),), when=INSP,
                      judged=Judge.INSPECTORS)
            for n, m in MOTORS.items() if n in INTEGRAL}
# READING: R505 "Unless otherwise noted, each power regulating device shall control 1 and only 1 electrical load":
# per holder, the default holds when the device drives any kind its column does not note (walkthrough 3): a COUNT of
# all loads most 1 with a Measured COUNT of the un-noted kinds least 1 on the same holder. Noted: "up to 2 per
# controller", "(multiple)", "(1 per channel)". "(20A breaker max)" is R501's breaker Limit. A pneumatics
# controller's compressor is one load on its compressor output (most 1 per controller).
for _n, _r in enumerate(T82["rows"][1:], 1):
    _ents = _r["cells"][0]["entries"]
    _things = [MOTORS[T82_TO_T81[e]] if e in T82_TO_T81 else {"Linear Actuator": LIN_ACT, "Compressor": COMPRESSOR,
               "Pneumatic Solenoid Valves": VALVE, "Electric Solenoids": SOLENOID, "CUSTOM CIRCUITS": CUSTOM}[e] for e in _ents]
    _rows = [R505["mc-list"]] if _r["values"][1].startswith("Yes") else []
    _rows += [R505["relay-list"]] if _r["values"][2].startswith("Yes") else []
    _rows += [R505["pc-list"]] if _r["values"][3].startswith("Yes") else []
    _rows += {2: [R505["mc-two"], MC_TWO], 3: [R505["mc-two"], MC_TWO], 4: [R501["lse-breaker"]], 5: [],
              7: [R505["pc-channel"], PC_CHANNEL_ONE], 8: [R505["pc-channel"]]}.get(_n, [])
    _rows += [R505["mc-one"], MC_DEFAULT] if _n in (1, 4, 5) else []
    _rows += [R505["relay-one"], RELAY_DEFAULT] if _n in (3, 4, 6) else []
    _rows += [R505["pc-compressor"]] if _n == 6 else []
    S(f"st.table-8-2-{_n}", "Table 8-2", _r["quote"], "ONLY_THESE", "thing.motor-controller", "may control",
      among=["thing.electrical-load"], object=[f"{x.id}:OWN" for x in _things], when=["INSPECTION"],
      rows=ids(*_things, *_rows) if _n in (1, 6, 7, 9) else ids(*_rows))
S("st.table-8-2-head", "Table 8-2", T82["rows"][0]["quote"], "IS", "thing.motor-controller", "column heads (the holders)",
  object=["thing.motor-controller", "thing.relay-module", "thing.pneumatics-controller"], rows=ids(R505["mc-list"], R505["relay-list"], R505["pc-list"]))
S("st.table-8-2-5b", "Table 8-2", T82["rows"][5]["quote"], "ONLY_THESE", "thing.motor-controller", "integrated controller only",
  among=["thing.power-regulating-device"], when=["INSPECTION"], rows=ids(*INT_ONLY.values()))
S("st.r505-1", "R505", "Unless otherwise noted, each power regulating device shall control 1 and only 1 electrical load.", "MUST",
  "thing.loads-all", "control", measure="COUNT", number=num(None, "1", "items"), conditions=[("AMOUNT", "unless otherwise noted")],
  when=["INSPECTION"], rows=ids(R505["mc-one"], R505["relay-one"], ALL_LOADS, LOAD_KIND))

SERVO_HOST = part("thing.servo-connection", "servo connection point", (R("R506"),), (ROBOT,))
SERVO_MULTI = state("ach.servo-on-several-connections", "servo connected to more than 1 connection point", (R("R506"),), Actor.PART,
                    involves=(SERVO_ROT, SERVO_LIN), judged=Judge.INSPECTORS)
R506 = (req("req.r506", "servos connected only to these", (R("R506"),), ROBOT, Must.ONLY_THESE, among=(SERVO_HOST,),
            involves=(own(ROBORIO_PWM), own(SPARTAN_PWM), own(SPM), own(SERVO_HUB)), when=INSP, judged=Judge.INSPECTORS),
        limit("limit.r506-one", "servos connected to only 1", (R("R506"),), SERVO_MULTI, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,)))
S("st.r506-1", "R506", "Servos must be connected to, and only to, 1 of the following:", "ONLY_THESE", "thing.robot", "connect servos",
  among=["thing.servo-connection"], object=["thing.roborio-pwm-port:OWN", "thing.spartan-pwm-port:OWN", "thing.servo-power-module:OWN", "thing.servo-hub:OWN"],
  when=["INSPECTION"], rows=ids(R506[0], SERVO_HOST, ROBORIO_PWM, SPARTAN_PWM, SPM))
S("st.r506-2", "R506", "Servos must be connected to, and only to, 1 of the following:", "MUST", "ach.servo-on-several-connections",
  "only to 1", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R506[1], SERVO_MULTI))

# ---------------------------------------------------------------- 8.6 Power Distribution (R601-R626)
S86 = section("8.6", 94, "In order to maintain safety, the rules in this section apply at all times while at the event, not just while the ROBOT is on the FIELD for MATCHES.")
ALW = (Stage.ALWAYS,)
P_SRC = lambda *keys: tuple(R(k) for k in keys) + (S86,)
STATED = Basis.STATED_BY_MAKER
BAT_NOT_SLA = state("ach.battery-not-sla", "ROBOT battery that is not a non-spillable sealed lead acid (SLA) battery", P_SRC("R601"),
                    Actor.PART, involves=(BATTERY,), judged=Judge.INSPECTORS)
BAT_NOT_RECT = state("ach.battery-not-rectangular", "ROBOT battery that is not rectangular", P_SRC("R601"), Actor.PART,
                     involves=(BATTERY,), judged=Judge.INSPECTORS)
BAT_TERMINAL = part("thing.robot-battery-terminal", "ROBOT battery terminal", P_SRC("R601", "R607"), (BATTERY,))
BAT_TERM_STYLE = state("ach.battery-terminal-not-nut-and-bolt", "battery terminal that is not nut and bolt style", P_SRC("R601"),
                       Actor.PART, involves=(BAT_TERMINAL,), judged=Judge.INSPECTORS)
_rate20 = Measured(subject=BATTERY, measure=Measure.DURATION, basis=STATED, per=(Per.EACH_ITEM,), least=Duration(72000),
                   most=Duration(72000), edges=Edges.ALLOWED)
R601 = {
    "count": limit("limit.r601-one", "1 and only 1 ROBOT battery", P_SRC("R601"), BATTERY, Measure.COUNT, least=Count(1),
                   most=Count(1), per=(Per.EACH_ROBOT,), when=ALW),
    "sla": limit("limit.r601-sla", "non-spillable sealed lead acid (SLA)", P_SRC("R601"), BAT_NOT_SLA, Measure.COUNT,
                 most=Count(0), per=(Per.EACH_ROBOT,), when=ALW),
    "a": limit("limit.r601-a-voltage", "nominal voltage 12 V", P_SRC("R601"), BATTERY, Measure.VOLTAGE, least=Voltage(12),
               most=Voltage(12), basis=STATED, when=ALW),
    "b": limit("limit.r601-b-capacity", "nominal capacity at 20-hour discharge rate 17 to 18.2 Ah", P_SRC("R601"), BATTERY,
               Measure.CHARGE, least=Charge(17, "Ah"), most=Charge(Fraction(91, 5), "Ah"), basis=STATED, when=ALW,
               conditions=(_rate20,)),
    "c": limit("limit.r601-c-shape", "rectangular", P_SRC("R601"), BAT_NOT_RECT, Measure.COUNT, most=Count(0),
               per=(Per.EACH_ROBOT,), when=ALW),
    "d-length": limit("limit.r601-d-length", "nominal length 7.1 in. +/- .1 in.", P_SRC("R601"), BATTERY, Measure.LENGTH,
                      least=inch(7), most=inch(Fraction(36, 5)), basis=STATED, when=ALW),
    "d-width": limit("limit.r601-d-width", "nominal width 3 in. +/- .1 in.", P_SRC("R601"), BATTERY, Measure.WIDTH,
                     least=inch(Fraction(29, 10)), most=inch(Fraction(31, 10)), basis=STATED, when=ALW),
    "d-height": limit("limit.r601-d-height", "nominal height 6.6 in. +/- .1 in.", P_SRC("R601"), BATTERY, Measure.HEIGHT,
                      least=inch(Fraction(13, 2)), most=inch(Fraction(67, 10)), basis=STATED, when=ALW),
    "e": limit("limit.r601-e-weight", "nominal weight 11 lbs. to 14.5 lbs.", P_SRC("R601"), BATTERY, Measure.MASS,
               least=Mass(11, "lb"), most=Mass(Fraction(29, 2), "lb"), basis=STATED, when=ALW),
    "f": limit("limit.r601-f-terminals", "terminals nut and bolt style", P_SRC("R601"), BAT_TERM_STYLE, Measure.COUNT,
               most=Count(0), per=(Per.EACH_ROBOT,), when=ALW),
}
# READING: R601 "Nominal ...": the maker's ratings (STATED_BY_MAKER); "at 20-hour discharge rate": the rating's own
# condition, a Measured DURATION of 20 h (72000 s) stated by the maker, as a stall current's voltage (`patterns stall`).
# "7.1 in. x 3 in. x 6.6 in." read as length x width x height. Section 8.6: every rule here at all times (ALWAYS).
S("st.r601-1", "R601", "The only legal source of electrical energy for the ROBOT during the competition, the ROBOT battery, must be 1 and only 1 non-spillable sealed lead acid (SLA) battery with the following specifications:",
  "MUST", "thing.robot-battery", "1 and only 1", measure="COUNT", number=num("1", "1", "items"), when=["ALWAYS"], rows=ids(R601["count"]))
S("st.r601-2", "R601", "must be 1 and only 1 non-spillable sealed lead acid (SLA) battery", "MUST", "ach.battery-not-sla", "SLA",
  measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"], rows=ids(R601["sla"], BAT_NOT_SLA))
for _k, _q, _m, _n, _rows in (
        ("a", "A. Nominal voltage: 12V", "VOLTAGE", num("12", "12", "V"), [R601["a"]]),
        ("b", "B. Nominal capacity at 20-hour discharge rate: minimum 17Ah, maximum 18.2Ah", "CHARGE", num("17", "18.2", "Ah"), [R601["b"]]),
        ("c", "C. Shape: Rectangular", "COUNT", num(None, "0", "items"), [R601["c"], BAT_NOT_RECT]),
        ("d", "D. Nominal Dimensions: 7.1 in. x 3 in. x 6.6 in., +/- .1 in. for each dimension", "LENGTH", num("7.0", "7.2", "in"), [R601["d-length"]]),
        ("e", "E. Nominal weight: 11lbs. to 14.5 lbs. (~5 kg. to 6.5 kg.)", "MASS", num("11", "14.5", "lb"), [R601["e"]]),
        ("f", "F. Terminals: Nut and bolt style", "COUNT", num(None, "0", "items"), [R601["f"], BAT_TERMINAL, BAT_TERM_STYLE])):
    S(f"st.r601-{_k}-1", "R601", _q, "MUST", "thing.robot-battery" if _k not in ("c", "f") else _rows[-1].id, "specification",
      item=_k.upper(), measure=_m, number=_n, conditions=[("AMOUNT", "at 20-hour discharge rate")] if _k == "b" else [],
      when=["ALWAYS"], rows=ids(*_rows))
S("st.r601-d-2", "R601", "D. Nominal Dimensions: 7.1 in. x 3 in. x 6.6 in., +/- .1 in. for each dimension", "MUST", "thing.robot-battery",
  "width", item="D", measure="WIDTH", number=num("2.9", "3.1", "in"), when=["ALWAYS"], rows=ids(R601["d-width"]))
S("st.r601-d-3", "R601", "D. Nominal Dimensions: 7.1 in. x 3 in. x 6.6 in., +/- .1 in. for each dimension", "MUST", "thing.robot-battery",
  "height", item="D", measure="HEIGHT", number=num("6.5", "6.7", "in"), when=["ALWAYS"], rows=ids(R601["d-height"]))
S("st.r601-3", "R601", "\"Nut and bolt style\" refers to any style battery terminal where the connector is secured to the battery using a threaded fastener. ... Examples of batteries which meet these criteria include:",
  "IS", "ach.battery-terminal-not-nut-and-bolt", "definition; examples A-L (Pass 9)", holds="WHILE", rows=ids(BAT_TERM_STYLE))
S("st.r601-4", "R601", "Teams should be aware that they may be asked to provide documentation of the specifications of any battery not listed above. ... Batteries should be charged in accordance with manufacturer’s specification.",
  "IS", "thing.robot-battery", "documentation and charging (event)", scope="OUT_EVENT")

BATTERY_KIND = part("thing.battery-kind", "battery", P_SRC("R605"), (ROBOT,))
USB_PACK = part("thing.usb-battery-pack", "COTS USB battery pack", P_SRC("R602"), (ROBOT,))
USB_PORT = part("thing.usb-battery-pack-port", "USB battery pack output port", P_SRC("R602"), (USB_PACK,))
USB_PD = state("ach.usb-port-power-delivery", "port using USB-PD", P_SRC("R602"), Actor.PART, involves=(USB_PORT,),
               judged=Judge.INSPECTORS)
DEVICE_BATTERY = part("thing.device-integral-battery", "battery integral to a COTS computing device or self-contained camera",
                      P_SRC("R602"), (COTS_COMPUTER,))
CMOS_BATTERY = part("thing.cmos-rtc-battery", "battery powering CMOS/RTC features", P_SRC("R602"), (ROBOT,))
OTHER_BATTERIES = thing("thing.other-batteries", "batteries other than the ROBOT battery (R602)", P_SRC("R602"), ThingKind.GROUPING,
                        Belonging.EACH_ROBOT, NA, (), members=(USB_PACK, DEVICE_BATTERY, CMOS_BATTERY))
PERIPHERAL = part("thing.cots-peripheral", "peripheral COTS input or output device connected to a COTS computing device",
                  P_SRC("R602"), (COTS_COMPUTER,))
BAT_LOOSE = state("ach.other-battery-not-secured", "battery not securely fastened to the ROBOT", P_SRC("R602"), Actor.PART,
                  involves=(OTHER_BATTERIES,), judged=Judge.INSPECTORS)
BAT_CABLES = state("ach.other-battery-modified-cables", "battery connected other than by unmodified COTS cables", P_SRC("R602"),
                   Actor.PART, involves=(OTHER_BATTERIES,), judged=Judge.INSPECTORS)
R602 = {
    "capacity": limit("limit.r602-usb-capacity", "USB battery pack capacity 100 Wh or less", P_SRC("R602"), USB_PACK, Measure.ENERGY,
                      most=Energy(100, "Wh"), basis=STATED, when=ALW),
    "current": limit("limit.r602-usb-current", "5 A max output per port", P_SRC("R602"), USB_PORT, Measure.CURRENT, most=Current(5),
                     basis=STATED, when=ALW),
    "v5": limit("limit.r602-usb-5v", "5 V max output per port", P_SRC("R602"), USB_PORT, Measure.VOLTAGE, most=Voltage(5),
                basis=STATED, excludes=(USB_PD,), when=ALW),
    "v12": limit("limit.r602-usb-pd-12v", "12 V max output per port using USB-PD", P_SRC("R602"), USB_PORT, Measure.VOLTAGE,
                 most=Voltage(12), basis=STATED, when=ALW),
    "loads": req("req.r602-loads", "other batteries power only COTS computing devices and their peripherals", P_SRC("R602"),
                 OTHER_BATTERIES, Must.ONLY_THESE, among=(LOAD_KIND,), involves=(own(COTS_COMPUTER), own(PERIPHERAL)), when=ALW,
                 judged=Judge.INSPECTORS),
    "a": limit("limit.r602-a-secured", "securely fastened to the ROBOT", P_SRC("R602"), BAT_LOOSE, Measure.COUNT, most=Count(0),
               per=(Per.EACH_ROBOT,), when=ALW),
    "b": limit("limit.r602-b-cables", "connected only using unmodified COTS cables", P_SRC("R602"), BAT_CABLES, Measure.COUNT,
               most=Count(0), per=(Per.EACH_ROBOT,), when=ALW),
}
# READING: R602 "with 5V/5A max output or 12V/5A max output using USB-PD per port": per port, at most 5 A; at most 5 V
# unless the port uses USB-PD, then at most 12 V (the 12 V Limit holds for all ports; the 5 V one leaves USB-PD ports
# out). "(27000mAh at 3.7V)" is a conversion: skipped.
S("st.r602-1", "R602", "COTS USB battery packs with a capacity of 100Wh or less (27000mAh at 3.7V)", "MUST", "thing.usb-battery-pack",
  "capacity", measure="ENERGY", number=num(None, "100", "Wh"), when=["ALWAYS"], rows=ids(R602["capacity"], USB_PACK))
S("st.r602-2", "R602", "with 5V/5A max output or 12V/5A max output using USB-PD per port", "MUST", "thing.usb-battery-pack-port",
  "output", measure="CURRENT", number=num(None, "5", "A"), when=["ALWAYS"], rows=ids(R602["current"], USB_PORT))
S("st.r602-3", "R602", "with 5V/5A max output", "MUST", "thing.usb-battery-pack-port", "output voltage", measure="VOLTAGE",
  number=num(None, "5", "V"), exceptions=[("LEFT_OUT", "12V/5A max output using USB-PD")], when=["ALWAYS"], rows=ids(R602["v5"]))
S("st.r602-4", "R602", "or 12V/5A max output using USB-PD per port", "MUST", "thing.usb-battery-pack-port", "output voltage",
  measure="VOLTAGE", number=num(None, "12", "V"), when=["ALWAYS"], rows=ids(R602["v12"], USB_PD))
S("st.r602-5", "R602", "batteries integral to and part of a COTS computing device or self-contained camera (e.g. laptop batteries, GoPro style camera, etc.), or batteries used to power CMOS/RTC features may be used to power COTS computing devices and any peripheral COTS input or output devices connected to the COTS computing device",
  "ONLY_THESE", "thing.other-batteries", "power", among=["thing.electrical-load"],
  object=["thing.cots-computing-device:OWN", "thing.cots-peripheral:OWN"], when=["ALWAYS"],
  rows=ids(R602["loads"], OTHER_BATTERIES, DEVICE_BATTERY, CMOS_BATTERY, PERIPHERAL))
S("st.r602-a-1", "R602", "A. securely fastened to the ROBOT,", "MUST", "ach.other-battery-not-secured", "fastened", item="A",
  measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"], rows=ids(R602["a"], BAT_LOOSE))
S("st.r602-b-1", "R602", "B. connected only using unmodified COTS cables, and", "MUST", "ach.other-battery-modified-cables",
  "connected", item="B", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"], rows=ids(R602["b"], BAT_CABLES))
S("st.r602-c-1", "R602", "C. charged according to manufacturer recommendations.", "MUST", "thing.other-batteries", "charged",
  item="C", scope="OUT_EVENT")
S("st.r602-6", "R602", "A COTS computing device is a non-roboRIO device used to process or collect sensor information (e.g. a “smart flashlight” is not a COTS computing device).",
  "IS", "thing.cots-computing-device", "is", rows=ids(COTS_COMPUTER))

R605 = req("req.r605", "no batteries other than those allowed per R601 and R602", P_SRC("R605"), ROBOT, Must.ONLY_THESE,
           among=(BATTERY_KIND,), involves=(own(BATTERY), own(USB_PACK), own(DEVICE_BATTERY), own(CMOS_BATTERY)), when=ALW,
           judged=Judge.INSPECTORS)
S("st.r605-1", "R605", "No batteries other than those allowed per R601 and R602 are allowed on the ROBOT, whether or not they are being used to supply power.",
  "ONLY_THESE", "thing.robot", "batteries", among=["thing.battery-kind"],
  object=["thing.robot-battery:OWN", "thing.usb-battery-pack:OWN", "thing.device-integral-battery:OWN", "thing.cmos-rtc-battery:OWN"],
  when=["ALWAYS"], rows=ids(R605, BATTERY_KIND))
S("st.r605-2", "R605", "For example, teams may not use additional batteries as extra weight on their ROBOTS.", "IS", "req.r605",
  "example", rows=ids(R605))
BAT_UNSECURED = state("ach.robot-battery-not-secured", "ROBOT battery that could dislodge in vigorous interaction or any orientation",
                      P_SRC("R606"), Actor.PART, involves=(BATTERY,), judged=Judge.INSPECTORS)
R606 = limit("limit.r606", "ROBOT battery secured", P_SRC("R606"), BAT_UNSECURED, Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,),
             when=ALW)
S("st.r606-1", "R606", "The ROBOT battery must be secured such that it will not dislodge during vigorous ROBOT interaction including if the ROBOT is turned over or placed in any arbitrary orientation.",
  "MUST", "ach.robot-battery-not-secured", "secured", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R606, BAT_UNSECURED))
MAIN_BREAKER = part("thing.main-breaker", "main 120A circuit breaker (Cooper Bussman CB185-120, CB185F-120, CB285-120, CB285F-120, CB285120F; Optifuse 153120, 253120)"[:100],
                    P_SRC("R609", "R612"), (ROBOT,), Count(1))
TERMINALS = thing("thing.battery-and-main-breaker-terminals", "terminals of the ROBOT battery and main breaker and their connections",
                  P_SRC("R607"), ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (), members=(BAT_TERMINAL, MAIN_BREAKER))
TERM_EXPOSED = state("ach.terminal-not-insulated", "terminal or connection not fully insulated", P_SRC("R607"), Actor.PART,
                     involves=(TERMINALS,), judged=Judge.INSPECTORS)
R607 = limit("limit.r607", "battery connections insulated", P_SRC("R607"), TERM_EXPOSED, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,), when=ALW)
S("st.r607-1", "R607", "Each electrical terminal on the ROBOT battery, main breaker, and their connections (lugs, stripped wire ends, etc.) to the wire must be fully insulated at all times.",
  "MUST", "ach.terminal-not-insulated", "insulated", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  object=["thing.main-breaker"], rows=ids(R607, TERMINALS, TERM_EXPOSED))
ENERGY_KIND = part("thing.non-electrical-energy-source", "non-electrical source of energy", P_SRC("R608"), (ROBOT,))
ENERGY = {k: part(f"thing.energy-{k}", n, P_SRC("R608"), (ROBOT,)) for k, n in (
    ("compressed-air", "compressed air stored in the pneumatic system charged per R806 and R807"),
    ("altitude", "a change in the altitude of the ROBOT center of gravity"), ("deformation", "deformation of ROBOT parts"),
    ("gas-shocks", "closed-loop COTS pneumatic (gas) shocks"), ("pneumatic-wheels", "air-filled (pneumatic) wheels"))}
R608 = req("req.r608", "non-electrical energy only from these sources", P_SRC("R608"), ROBOT, Must.ONLY_THESE, among=(ENERGY_KIND,),
           involves=tuple(own(e) for e in ENERGY.values()), when=ALW, judged=Judge.INSPECTORS)
S("st.r608-1", "R608", "Non-electrical sources of energy used by the ROBOT (i.e., stored at the start of a MATCH) shall come only from the following sources:",
  "ONLY_THESE", "thing.robot", "energy sources", among=["thing.non-electrical-energy-source"],
  object=[f"{e.id}:OWN" for e in ENERGY.values()], when=["ALWAYS"], rows=ids(R608, ENERGY_KIND, *ENERGY.values()))

MAIN_PATH_KIND = part("thing.main-power-path-device", "device on the main power path", P_SRC("R609"), (ROBOT,))
SB_PAIR = part("thing.sb-connector-pair", "pair of Anderson Power Products 2-pole SB type connectors", P_SRC("R609"), (ROBOT,), Count(1))
MONITOR = part("thing.monitoring-circuitry", "monitoring circuitry permitted by R625", P_SRC("R609", "R625"), (ROBOT,))
SB_ADAPTER = part("thing.sb50-sb120-adapter", "SB-50 to SB-120 adapter", P_SRC("R609"), (ROBOT,))
CABLE_LUG = part("thing.cable-lug", "cable lug terminating a wire", P_SRC("R609"), (ROBOT,))
MAIN_WIRE = part("thing.main-power-wire", "wire connecting the battery, SB connectors, main breaker and power distribution device",
                 P_SRC("R609"), (ROBOT,))
R609 = {
    "wire": limit("limit.r609-wire", "6 AWG copper wire or larger", P_SRC("R609"), MAIN_WIRE, Measure.WIRE_GAUGE, most=WireGauge(6),
                  when=ALW),
    "list": req("req.r609-devices", "main power path: no additional devices or modifications", P_SRC("R609"), ROBOT, Must.ONLY_THESE,
                among=(MAIN_PATH_KIND,), involves=(own(BATTERY), own(SB_PAIR), own(MAIN_BREAKER), own(PD), own(MONITOR),
                                                   own(SB_ADAPTER), own(CABLE_LUG)), when=ALW, judged=Judge.INSPECTORS),
    "sb": limit("limit.r609-sb-pair", "a single pair of SB connectors", P_SRC("R609"), SB_PAIR, Measure.COUNT, least=Count(1),
                most=Count(1), per=(Per.EACH_ROBOT,), when=ALW),
    "breaker": limit("limit.r609-main-breaker", "the 1 main 120A breaker", P_SRC("R609"), MAIN_BREAKER, Measure.COUNT,
                     least=Count(1), most=Count(1), per=(Per.EACH_ROBOT,), when=ALW),
    "pd": limit("limit.r609-pd", "the 1 power distribution device", P_SRC("R609"), PD, Measure.COUNT, least=Count(1), most=Count(1),
                per=(Per.EACH_ROBOT,), when=ALW),
}
PD_KINDS = req("req.r609-pd-kinds", "power distribution device: PDP, PDP 2.0 or PDH", P_SRC("R609"), ROBOT, Must.ONLY_THESE,
               among=(PD,), involves=(own(PDP), own(PDP2), own(PDH)), when=ALW, judged=Judge.INSPECTORS)
# READING: R609 A's battery is R601's (its count is R601's Limit, cited there). F "provided they have been presented for
# Inspection" is an event act: the adapter is on the list; that clause's statement is OUT_EVENT.
S("st.r609-1", "R609", "The following devices shall be connected with 6 AWG (7 SWG or 16 mm2) copper wire or larger as shown in Figure 8-8:",
  "MUST", "thing.main-power-wire", "wire size", measure="WIRE_GAUGE", number=num(None, "6", "AWG"), when=["ALWAYS"],
  rows=ids(R609["wire"], MAIN_WIRE))
S("st.r609-b-1", "R609", "B. a single pair of Anderson Power Products (or APP) 2-pole SB type connectors,", "MUST", "thing.sb-connector-pair",
  "single pair", item="B", measure="COUNT", number=num("1", "1", "items"), when=["ALWAYS"], rows=ids(R609["sb"], SB_PAIR))
S("st.r609-c-1", "R609", "C. the 1 main 120-Amp (120A) surface mount circuit breaker", "MUST", "thing.main-breaker", "1", item="C",
  measure="COUNT", number=num("1", "1", "items"), when=["ALWAYS"], rows=ids(R609["breaker"]))
S("st.r609-d-1", "R609", "D. the 1 power distribution device (CTR Electronics Power Distribution Panel, PDP or PDP 2.0, P/N am-2856, 217-4244, 14-806880, 24-806880 or REV Robotics Power Distribution Hub, PDH, P/N REV-11-1850)",
  "MUST", "thing.power-distribution-device", "1", item="D", measure="COUNT", number=num("1", "1", "items"), when=["ALWAYS"],
  rows=ids(R609["pd"], PD_KINDS, PD, PDP, PDP2, PDH))
S("st.r609-2", "R609", "No additional devices or modifications shall be permitted with the following exceptions:", "ONLY_THESE",
  "thing.robot", "main power path", among=["thing.main-power-path-device"],
  object=["thing.robot-battery:OWN", "thing.sb-connector-pair:OWN", "thing.main-breaker:OWN", "thing.power-distribution-device:OWN",
          "thing.monitoring-circuitry:OWN", "thing.sb50-sb120-adapter:OWN", "thing.cable-lug:OWN"], when=["ALWAYS"],
  rows=ids(R609["list"], MAIN_PATH_KIND, MONITOR, SB_ADAPTER, CABLE_LUG))
S("st.r609-f-1", "R609", "F. SB-50 to SB-120 adapters, provided they have been presented for Inspection", "IS", "thing.sb50-sb120-adapter",
  "presented for inspection", item="F", scope="OUT_EVENT")
S("st.r609-3", "R609", "“SB type” refers to SB type only (e.g. SB-50, SB-120, etc.), not SBS or any other part type beginning with SB. All batteries supplied by FIRST (such as Spare Parts and international batteries) will have a red or pink SB50 connector installed which may not be removed.",
  "IS", "thing.sb-connector-pair", "SB type", rows=ids(SB_PAIR))

ROBORIO_CIRCUIT = part("thing.roborio-power-circuit", "roboRIO power circuit (R615)", P_SRC("R610", "R615"), (CIRCUIT,))
RADIO_SUPPLY_CIRCUIT = part("thing.radio-supply-circuit", "circuit of the device powering the wireless bridge (R617)",
                            P_SRC("R610", "R617"), (CIRCUIT,))
WAGO = part("thing.pd-wago-pair", "protected 12VDC WAGO connector pair of the PDP/PDP2.0/PDH", P_SRC("R610"), (PD, CIRCUIT))
R610 = (limit("limit.r610", "each circuit on a single protected WAGO connector pair", P_SRC("R610"), WAGO, Measure.COUNT,
              least=Count(1), most=Count(1), per=(CIRCUIT,), excludes=(ROBORIO_CIRCUIT, RADIO_SUPPLY_CIRCUIT), when=ALW),)
S("st.r610-1", "R610", "All circuits, with the exceptions of those listed in R615 and R617, must connect to, and have power sourced solely by, a single protected 12VDC WAGO connector pair of the PDP/PDP2.0/PDH, not the M6 cap screws.",
  "MUST", "thing.pd-wago-pair", "connect to", measure="COUNT", number=num("1", "1", "items"),
  exceptions=[("LEFT_OUT", "those listed in R615 and R617")], when=["ALWAYS"], rows=ids(*R610, WAGO, ROBORIO_CIRCUIT, RADIO_SUPPLY_CIRCUIT))

FRAME = part("thing.robot-frame", "ROBOT frame", P_SRC("R611"), (ROBOT,))
APP_POST = thing("thing.app-connector-post", "(+) or (-) post in the APP connector attached to the PDP/PDP2.0/PDH", P_SRC("R611"),
                 ThingKind.FEATURE, Belonging.EACH_ROBOT, NA, (SB_PAIR,))
FRAME_CURRENT = state("ach.frame-carries-current", "ROBOT frame used to carry electrical current", P_SRC("R611"), Actor.PART,
                      involves=(FRAME,), judged=Judge.INSPECTORS)
R611 = (limit("limit.r611-isolation", "electrical isolation from the ROBOT frame (>120 ohm)", P_SRC("R611"), FRAME, Measure.RESISTANCE,
              least=Resistance(120), edges=Edges.BREAKS, reference=own(APP_POST), when=ALW),
        limit("limit.r611-frame-current", "the ROBOT frame not used to carry electrical current", P_SRC("R611"), FRAME_CURRENT,
              Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=ALW))
S("st.r611-1", "R611", "All wiring and electrical devices shall be electrically isolated from the ROBOT frame.", "MUST", "thing.robot-frame",
  "isolated", measure="RESISTANCE", number=num("120", None, "ohm", "BREAKS"), when=["ALWAYS"], rows=ids(R611[0], FRAME, APP_POST))
S("st.r611-2", "R611", "The ROBOT frame must not be used to carry electrical current.", "MUST", "ach.frame-carries-current", "carry",
  measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"], rows=ids(R611[1], FRAME_CURRENT))
S("st.r611-3", "R611", "Compliance with this rule is checked by observing a >120Ω resistance between either the (+) or (-) post within the APP connector that is attached to the PDP/PDP2.0/PDH and any point on the ROBOT.",
  "IS", "limit.r611-isolation", "how checked", measure="RESISTANCE", number=num("120", None, "ohm", "BREAKS"), rows=ids(R611[0]))
S("st.r611-4", "R611", "All legal motor controllers with metal cases are electrically isolated. They may be mounted directly to ROBOT frame COMPONENTS. ... These devices must be electrically isolated from the ROBOT frame to ensure compliance with this rule.",
  "IS", "limit.r611-isolation", "notes", rows=ids(R611[0]))

MAIN_BREAKER_HIDDEN = state("ach.main-breaker-not-accessible", "120A breaker not quickly and safely accessible from the exterior",
                            P_SRC("R612"), Actor.PART, involves=(MAIN_BREAKER,), judged=Judge.INSPECTORS)
ANY_BREAKER = thing("thing.any-circuit-breaker", "circuit breakers on the ROBOT", P_SRC("R612"), ThingKind.GROUPING,
                    Belonging.EACH_ROBOT, NA, (), members=(MAIN_BREAKER, BREAKER))
BREAKER_120 = state("ach.breaker-rated-120a", "circuit breaker rated 120A", P_SRC("R612"), Actor.PART, involves=(ANY_BREAKER,),
                    conditions=(Measured(subject=ANY_BREAKER, measure=Measure.CURRENT, basis=STATED, per=(Per.EACH_ITEM,),
                                         least=Current(120), most=Current(120), edges=Edges.ALLOWED),))
R612 = (limit("limit.r612-accessible", "120A breaker quickly and safely accessible", P_SRC("R612"), MAIN_BREAKER_HIDDEN,
              Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r612-only-one", "the only 120A circuit breaker", P_SRC("R612"), BREAKER_120, Measure.COUNT, most=Count(1),
              per=(Per.EACH_ROBOT,), when=ALW))
S("st.r612-1", "R612", "The 120A circuit breaker must be quickly and safely accessible from the exterior of the ROBOT.", "MUST",
  "ach.main-breaker-not-accessible", "accessible", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R612[0], MAIN_BREAKER_HIDDEN))
S("st.r612-2", "R612", "This is the only 120A circuit breaker allowed on the ROBOT.", "MUST", "ach.breaker-rated-120a", "only one",
  measure="COUNT", number=num(None, "1", "items"), when=["ALWAYS"], rows=ids(R612[1], ANY_BREAKER, BREAKER_120))
S("st.r612-3", "R612", "Examples considered not “quickly and safely accessible” include breakers covered by an access panel or door, or mounted on, underneath or immediately adjacent to moving COMPONENTS.",
  "IS", "ach.main-breaker-not-accessible", "examples", holds="WHILE", rows=ids(MAIN_BREAKER_HIDDEN))
NOT_VISIBLE = state("ach.electrical-not-visible", "PDP/PDH, its wiring or a circuit breaker not visible for inspection", P_SRC("R613"),
                    Actor.PART, involves=(PD,), judged=Judge.INSPECTORS)
R613 = limit("limit.r613", "electrical system visible for inspection", P_SRC("R613"), NOT_VISIBLE, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,))
S("st.r613-1", "R613", "The PDP/PDP2.0/PDH, associated wiring, and all circuit breakers must be visible for inspection.", "MUST",
  "ach.electrical-not-visible", "visible", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R613, NOT_VISIBLE))
S("st.r613-2", "R613", "“Visible for inspection” does not require that the items be visible when the ROBOT is in STARTING CONFIGURATION, provided the team can make the items viewable during the inspection process.",
  "IS", "limit.r613", "inspection procedure", scope="OUT_EVENT")

ACTIVE_ITEM = part("thing.active-electrical-item", "active electrical item", P_SRC("R614"), (ROBOT,))
VRM = part("thing.vrm", "CTR Electronics Voltage Regulator Module (VRM)", P_SRC("R614", "R616"), (CIRCUIT,))
RPM = part("thing.rpm", "REV Radio Power Module (RPM, P/N REV-11-1856)", P_SRC("R614", "R616"), (CIRCUIT,))
RADIO = part("thing.wireless-bridge", "wireless bridge (radio)", P_SRC("R614", "R616", "R702"), (ROBOT,), Count(1))
RSL = part("thing.rsl", "ROBOT Signal Light (RSL)", (R("R709"), R("R710")), (ROBORIO,))
KRAKEN_ADAPTER = part("thing.kraken-powerpole-adapter", "Kraken X60 Powerpole adapter board (WCP-1380, RF-4003)",
                      P_SRC("R621", "R710"), (CIRCUIT,))
MXP_DEVICE = part("thing.mxp-active-device", "approved MXP ACTIVE DEVICE controlling actuators (R713-C)", (R("R710"), R("R713")),
                  (ROBORIO,))
DS_SOFTWARE = thing("thing.driver-station-software", "Driver Station Software", (R("R710"), R("R901")), ThingKind.TEAM_EQUIPMENT,
                    Belonging.EACH_TEAM, Count(1), (OC,))
CONTROL_SYSTEM = thing("thing.control-system", "core control system items (R710)", P_SRC("R614", "R710"), ThingKind.GROUPING,
                       Belonging.EACH_ROBOT, NA, (), members=(ROBORIO, PD, PCTRL, VRM, RPM, RSL, MAIN_BREAKER, MC, MXP_DEVICE,
                                                              RELAY, RADIO, BREAKER, FUSE, SPM, SERVO_HUB, KRAKEN_ADAPTER, BATTERY))
NOISE_FILTER = part("thing.noise-filter", "noise filter across motor leads or PWM leads", P_SRC("R625"), (ROBOT,))
FILTER_CAP = part("thing.noise-filter-capacitor", "non-polarized capacitor across the power leads of a motor", P_SRC("R625"),
                  (NOISE_FILTER,))
FILTER_RES = part("thing.noise-filter-resistor", "resistor as a shunt load for the PWM control signal feeding a servo", P_SRC("R625"),
                  (NOISE_FILTER,))
POE_INJECTOR = part("thing.cots-poe-injector", "COTS Power-over-Ethernet injector used with COTS Ethernet cables and COTS receiving devices",
                    P_SRC("R614"), (ROBOT,))
R614 = limit("limit.r614", "CUSTOM CIRCUITS produce no measurable voltage over 24 V", P_SRC("R614"), ACTIVE_ITEM, Measure.VOLTAGE,
             most=Voltage(24), excludes=(MOTOR_KIND, CONTROL_SYSTEM, POE_INJECTOR, NOISE_FILTER), when=ALW)
# READING: R614 CUSTOM CIRCUIT "any active electrical item that is not an actuator (R501) or core control system item
# (R710)": the wider kind, the named kinds in `excludes` (`patterns alternatives`: a kind defined as the rest); the
# CUSTOM CIRCUIT Thing of Table 8-2 is the same kind as a load. The PoE exception is excluded too.
S("st.r614-1", "R614", "Any active electrical item that is not an actuator (specified in R501) or core control system item (specified in R710) is considered a CUSTOM CIRCUIT.",
  "IS", "thing.custom-circuit", "is", object=["thing.rsl", "thing.kraken-powerpole-adapter", "thing.mxp-active-device", "thing.driver-station-software"],
  rows=ids(ACTIVE_ITEM, CONTROL_SYSTEM, VRM, RPM, RADIO))
S("st.r614-2", "R614", "CUSTOM CIRCUITS shall not produce measurable voltages exceeding 24V with the exception of COTS Power-over-Ethernet (PoE) injector devices used with COTS Ethernet cables and COTS receiving devices (i.e. not a breakout or adapter).",
  "MUST", "thing.active-electrical-item", "voltage", measure="VOLTAGE", number=num(None, "24", "V"),
  exceptions=[("LEFT_OUT", "COTS Power-over-Ethernet (PoE) injector devices")], when=["ALWAYS"], rows=ids(R614, POE_INJECTOR))
S("st.gloss-custom-circuit", "Glossary CUSTOM CIRCUIT", GLOSS["CUSTOM CIRCUIT"]["quote"], "IS", "thing.custom-circuit", "is", rows=ids(CUSTOM))

# R615-R617 roboRIO and radio power
PROTECTION = thing("thing.circuit-protection", "circuit breaker or fuse", P_SRC("R615", "R621"), ThingKind.GROUPING,
                   Belonging.EACH_ROBOT, NA, (), members=(BREAKER, FUSE))
_ten = lambda holder: Measured(subject=PROTECTION, measure=Measure.CURRENT, basis=STATED, per=(holder,), least=Current(10),
                               most=Current(10), edges=Edges.ALLOWED)
PDH_CH_10A = state("ach.pdh-fused-channel-10a", "PDH channel 20, 21 or 22 with a 10A fuse or circuit breaker", P_SRC("R615", "R617"),
                   Actor.PART, involves=(PDH_FUSED,), conditions=(_ten(PDH_FUSED),))
PDP2_CH_10A = state("ach.pdp2-channel-10a", "PDP 2.0 channel with a 10A fuse or circuit breaker", P_SRC("R615", "R617"),
                    Actor.PART, involves=(PDP2_CHANNEL,), conditions=(_ten(PDP2_CHANNEL),))
PDH_CH_NUMBERS = dim("dim.pdh-fused-channel-numbers", "non-switchable fused channels 20, 21, 22", P_SRC("R615"), PDH_FUSED,
                     Measure.ID_NUMBER, least=IdNumber(20), most=IdNumber(22), exact=EXACT)
RIO_SOURCE = part("thing.roborio-power-source", "roboRIO power source", P_SRC("R615"), (ROBOT,))
R615 = req("req.r615", "roboRIO power input connected to one of these", P_SRC("R615"), ROBORIO, Must.ONLY_THESE, among=(RIO_SOURCE,),
           involves=(own(PDP_RIO_TERMINALS), own(PDH_CH_10A), own(PDP2_CH_10A)), when=ALW, judged=Judge.INSPECTORS)
# READING: R615-B/C and R617-B/C "with a 10A fuse or circuit breaker installed in the associated fuse holder": a member
# allowed only with that quality is the channel's part state on the list, typed by a Measured CURRENT of its
# protection on the same channel (`patterns provided`). Channel numbers 20-22 only say which channels (a Dimension).
S("st.r615-1", "R615", "The roboRIO power input must be connected to either:", "ONLY_THESE", "thing.roborio", "be connected to",
  among=["thing.roborio-power-source"], object=["thing.pdp-roborio-terminals:OWN", "ach.pdh-fused-channel-10a:OWN", "ach.pdp2-channel-10a:OWN"],
  when=["ALWAYS"], rows=ids(R615, RIO_SOURCE))
S("st.r615-a-1", "R615", "A. the dedicated supply terminals on the PDP shown in Figure 8-9 or", "ONLY_THESE", "thing.roborio", "PDP",
  item="A", among=["thing.roborio-power-source"], object=["thing.pdp-roborio-terminals:OWN"], when=["ALWAYS"], rows=ids(R615))
S("st.r615-b-1", "R615", "B. the terminals of 1 of the non-switchable fused channels on the PDH (20,21,22) with a 10A fuse or circuit breaker installed in the associated fuse holder, or",
  "ONLY_THESE", "thing.roborio", "PDH", item="B", among=["thing.roborio-power-source"], object=["ach.pdh-fused-channel-10a:OWN"],
  when=["ALWAYS"], rows=ids(R615, PDH_CH_10A, PROTECTION, PDH_CH_NUMBERS))
S("st.r615-c-1", "R615", "C. directly to the terminals of any single channel on the PDP 2.0 with a 10A fuse or circuit breaker installed in the associated fuse holder.",
  "ONLY_THESE", "thing.roborio", "PDP 2.0", item="C", among=["thing.roborio-power-source"], object=["ach.pdp2-channel-10a:OWN"],
  when=["ALWAYS"], rows=ids(R615, PDP2_CH_10A))

VRM_12V2A = part("thing.vrm-12v-2a-output", "12V 2A output terminals of a VRM", P_SRC("R616"), (VRM,))
VRM_OTHER_LOAD = state("ach.vrm-12v-2a-other-load", "VRM 12V/2A output powering the radio with another load", P_SRC("R616"),
                       Actor.PART, involves=(VRM_12V2A,), judged=Judge.INSPECTORS)
RADIO_SOURCE = part("thing.radio-power-source", "wireless bridge power source", P_SRC("R616"), (ROBOT,))
RPM_RIO = state("ach.rpm-to-radio-rio-port", "RPM connected by Ethernet cable to the radio port labeled RIO", P_SRC("R616"),
                Actor.PART, involves=(RPM,), judged=Judge.INSPECTORS)
RPM_POE = state("ach.rpm-to-radio-poe-port", "RPM connected by Ethernet cable to the 18-24v PoE port (OM5P radios)", P_SRC("R616"),
                Actor.PART, involves=(RPM,), judged=Judge.INSPECTORS)
PD_PORTS_R617 = part("thing.pd-radio-ports", "PDP/PDP2.0/PDH ports described in R617", P_SRC("R616", "R617"), (PD,))
R616 = (req("req.r616", "radio power supplied by one of these", P_SRC("R616"), RADIO, Must.ONLY_THESE, among=(RADIO_SOURCE,),
            involves=(own(VRM_12V2A), own(RPM_RIO), own(PD_PORTS_R617)), when=ALW, judged=Judge.INSPECTORS, events=(NOT_CHINA,)),
        req("req.r616-om5p", "radio power supplied by one of these (OM5P radios)", P_SRC("R616", "R702"), RADIO, Must.ONLY_THESE,
            among=(RADIO_SOURCE,), involves=(own(VRM_12V2A), own(RPM_POE)), when=ALW, judged=Judge.INSPECTORS, events=(CHINA,)),
        limit("limit.r616-vrm-only-load", "the radio the only load on the VRM 12V 2A terminals", P_SRC("R616"), VRM_OTHER_LOAD,
              Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=ALW))
# READING: R616 "(or the 18-24v PoE port for events using OM5P radios)" and "(this option is not permitted for OM5P
# radios)": OM5P radios are the radios of events held in China and Chinese Taipei (R702), so one list per kind of event.
S("st.r616-1", "R616", "The wireless bridge (radio) power must be supplied by either:", "ONLY_THESE", "thing.wireless-bridge",
  "be powered by", among=["thing.radio-power-source"], object=["thing.vrm-12v-2a-output:OWN", "ach.rpm-to-radio-rio-port:OWN", "thing.pd-radio-ports:OWN"],
  conditions=[("EVENT_KIND", "events not using OM5P radios")], when=["ALWAYS"], rows=ids(R616[0], RADIO_SOURCE))
S("st.r616-a-1", "R616", "A. the 12V 2A output of a CTR Electronics Voltage Regulator Module (VRM) (P/N am-2857, 217-4245), as shown in Figure 8-12, and must be the only load connected to those terminals or",
  "MUST", "ach.vrm-12v-2a-other-load", "only load", item="A", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R616[2], VRM_12V2A, VRM_OTHER_LOAD))
S("st.r616-b-1", "R616", "B. using an Ethernet cable between a REV Radio Power Module (RPM) (P/N REV-11-1856) and the “RIO” Ethernet port on the wireless bridge (or the 18-24v PoE port for events using OM5P radios), or",
  "ONLY_THESE", "thing.wireless-bridge", "RPM", item="B", among=["thing.radio-power-source"], object=["ach.rpm-to-radio-rio-port:OWN", "ach.rpm-to-radio-poe-port:OWN"],
  conditions=[("EVENT_KIND", "events using OM5P radios: the 18-24v PoE port")], when=["ALWAYS"], rows=ids(R616[1], RPM_RIO, RPM_POE))
S("st.r616-c-1", "R616", "C. directly from the PDP/PDP2.0/PDH ports described in R617 (this option is not permitted for OM5P radios)",
  "ONLY_THESE", "thing.wireless-bridge", "PDP/PDH ports", item="C", among=["thing.radio-power-source"], object=["thing.pd-radio-ports:OWN"],
  when=["ALWAYS"], rows=ids(R616[0], PD_PORTS_R617))
S("st.r616-2", "R616", "Note that this prohibits using any other active PoE injector device to power the radio but does not prohibit using any PASSIVE CONDUCTORS to inject the VRM or direct PDP/PDP2.0/PDH power into an Ethernet cable plugged into the radio port labeled “RIO.” ... The use of a VRM or RPM to power the VH-109 radio is permitted in 2025 to allow transition to the new radio.",
  "IS", "req.r616", "notes", rows=ids(R616[0]))

RADIO_SUPPLY = thing("thing.radio-supply-device", "device supplying power to the wireless bridge (VRM, RPM or the radio itself)",
                     P_SRC("R617"), ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (), members=(VRM, RPM, RADIO))
SUPPLY_POINT = part("thing.radio-supply-connection", "connection of the radio power device", P_SRC("R617"), (ROBOT,))
PDP_TERM_EXTRA = state("ach.pdp-radio-terminals-extra-load", "other load on the PDP designated terminals besides the radio device and a single PCM or PH",
                       P_SRC("R617"), Actor.PART, involves=(PDP_VRM_TERMINALS,), judged=Judge.INSPECTORS)
PDH_CH_EXTRA = state("ach.pdh-radio-channel-extra-load", "other load on the PDH channel powering the radio device", P_SRC("R617"),
                     Actor.PART, involves=(PDH_FUSED,), judged=Judge.INSPECTORS)
R617 = (req("req.r617", "the radio power device connected to one of these", P_SRC("R617"), RADIO_SUPPLY, Must.ONLY_THESE,
            among=(SUPPLY_POINT,), involves=(own(PDP_VRM_TERMINALS), own(PDH_CH_10A), own(PDP2_CH_10A)), when=ALW,
            judged=Judge.INSPECTORS),
        limit("limit.r617-a-other-loads", "no other load on these PDP terminals but a single PCM or PH", P_SRC("R617"),
              PDP_TERM_EXTRA, Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r617-b-other-loads", "no other load on that PDH channel", P_SRC("R617"), PDH_CH_EXTRA, Measure.COUNT,
              most=Count(0), per=(Per.EACH_ROBOT,), when=ALW))
S("st.r617-1", "R617", "The device supplying power to the wireless bridge per R616 must be connected to either:", "ONLY_THESE",
  "thing.radio-supply-device", "be connected to", among=["thing.radio-supply-connection"],
  object=["thing.pdp-vrm-pcm-terminals:OWN", "ach.pdh-fused-channel-10a:OWN", "ach.pdp2-channel-10a:OWN"], when=["ALWAYS"],
  rows=ids(R617[0], RADIO_SUPPLY, SUPPLY_POINT))
S("st.r617-a-1", "R617", "With the exception of a single CTR Electronics Pneumatics Control Module (PCM, P/N am-2858) or REV Robotics Pneumatic Hub (PH, P/N REV-11-1852), no other electrical load shall be connected to these PDP terminals,",
  "MUST", "ach.pdp-radio-terminals-extra-load", "no other load", item="A", measure="COUNT", number=num(None, "0", "items"),
  when=["ALWAYS"], rows=ids(R617[1], PDP_TERM_EXTRA))
S("st.r617-b-1", "R617", "B. the terminals of the non-switchable fused channels on the PDH (20,21,22) with a 10A fuse or circuit breaker installed in the associated fuse holder. No other electrical load shall be connected to that channel, or",
  "MUST", "ach.pdh-radio-channel-extra-load", "no other load", item="B", measure="COUNT", number=num(None, "0", "items"),
  when=["ALWAYS"], rows=ids(R617[2], PDH_CH_EXTRA))
S("st.r617-c-1", "R617", "C. directly to the terminals of any channel on the PDP 2.0 with a 10A fuse or circuit breaker installed in the associated fuse holder.",
  "ONLY_THESE", "thing.radio-supply-device", "PDP 2.0", item="C", among=["thing.radio-supply-connection"],
  object=["ach.pdp2-channel-10a:OWN"], when=["ALWAYS"], rows=ids(R617[0]))

R618 = limit("limit.r618", "only 1 wire per PDP/PDP2.0/PDH terminal", P_SRC("R618"), WIRE, Measure.COUNT, most=Count(1),
             per=(PD_TERMINAL,), when=ALW)
S("st.r618-1", "R618", "Only 1 wire shall be connected to each terminal on the PDP/PDP2.0/PDH.", "MUST", "thing.wire", "per terminal",
  measure="COUNT", number=num(None, "1", "items"), when=["ALWAYS"], rows=ids(R618))
S("st.r618-2", "R618", "If multi-point distribution of circuit power is needed (e.g. to provide power to multiple PCMs and/or VRMs from 1 20A circuit), then all incoming wires may be appropriately spliced into the main lead",
  "MAY", "limit.r618", "splice", rows=ids(R618))

# R619, R620 breakers and fuses in the power distribution device
PD_BREAKER_KIND = part("thing.pd-breaker-kind", "circuit breaker used in the PDP/PDP2.0/PDH", P_SRC("R619"), (PD,))
VB3A = part("thing.breaker-snap-action-vb3a-at2a", "Snap Action VB3-A Series or AT2-A, terminal style F57", P_SRC("R619"), (PD, CIRCUIT))
MX5 = part("thing.breaker-snap-action-mx5", "Snap Action MX5-A or MX5-L Series", P_SRC("R619"), (PD, CIRCUIT))
REV_ATO = part("thing.breaker-rev-ato", "REV Robotics ATO auto-resetting breaker", P_SRC("R619"), (PD, CIRCUIT))
ATM_BREAKER = part("thing.breaker-atm", "ATM circuit breaker", P_SRC("R619"), (PD, CIRCUIT))
FORTY = thing("thing.breakers-40a-or-lower", "breakers of R619 A-C", P_SRC("R619"), ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (),
              members=(VB3A, MX5, REV_ATO))
FUSE_KIND = part("thing.pd-fuse-kind", "fuse used in the PDP/PDP2.0/PDH", P_SRC("R620"), (PD,))
PDP_FUSE = part("thing.pdp-atm-fuse", "ATM style fuse or ATM breaker in the PDP", P_SRC("R619", "R620"), (PDP, CIRCUIT))
PDP_FUSE_HOLDER = part("thing.pdp-fuse-holder", "PDP fuse holder (value printed on it)", P_SRC("R620"), (PDP,))
PDP2_FUSE = part("thing.pdp2-atc-ato-fuse", "ATC/ATO style fuse or ATM breaker in the PDP 2.0", P_SRC("R619", "R620"),
                 (PDP2, PDP2_CHANNEL, CIRCUIT))
PDH_FUSE = part("thing.pdh-atm-fuse", "ATM style fuse or ATM breaker in the PDH", P_SRC("R619", "R620"), (PDH, PDH_FUSED, CIRCUIT))
PDH_PCM_FUSE = state("ach.pdh-fuse-powering-pcm-ph", "PDH fuse powering a PCM or PH", P_SRC("R620"), Actor.PART, involves=(PDH_FUSE,),
                     judged=Judge.INSPECTORS)
R619 = (req("req.r619", "only these circuit breakers in the PDP/PDP2.0/PDH", P_SRC("R619"), PD, Must.ONLY_THESE,
            among=(PD_BREAKER_KIND,), involves=(own(VB3A), own(MX5), own(REV_ATO), own(ATM_BREAKER)), when=ALW,
            judged=Judge.INSPECTORS),
        limit("limit.r619-40a", "40A rating or lower", P_SRC("R619"), FORTY, Measure.CURRENT, most=Current(40), basis=STATED, when=ALW))
R620 = {"list": req("req.r620", "only these fuses in the PDP/PDP2.0/PDH", P_SRC("R620"), PD, Must.ONLY_THESE, among=(FUSE_KIND,),
                    involves=(own(PDP_FUSE), own(PDP2_FUSE), own(PDH_FUSE)), when=ALW, judged=Judge.INSPECTORS),
        "pdp": req("req.r620-a", "PDP: fuse value matching the value printed on its holder", P_SRC("R620", "R619"), ROBOT, Must.MUST,
                   involves=(own(PDP_FUSE), own(PDP_FUSE_HOLDER)), when=ALW, judged=Judge.INSPECTORS),
        "pdp2": limit("limit.r620-b", "PDP 2.0: ATC/ATO fuses 10A or lower", P_SRC("R620", "R619"), PDP2_FUSE, Measure.CURRENT,
                      most=Current(10), basis=STATED, when=ALW),
        "pdh": limit("limit.r620-c", "PDH: ATM fuses 15A or lower", P_SRC("R620", "R619"), PDH_FUSE, Measure.CURRENT,
                     most=Current(15), basis=STATED, excludes=(PDH_PCM_FUSE,), when=ALW),
        "pdh-pcm-count": limit("limit.r620-c-single-20a", "a single 20A fuse for powering a PCM or PH", P_SRC("R620"), PDH_PCM_FUSE,
                               Measure.COUNT, most=Count(1), per=(Per.EACH_ROBOT,), when=ALW),
        "pdh-pcm-value": limit("limit.r620-c-20a", "the fuse powering a PCM or PH at most 20A", P_SRC("R620"), PDH_PCM_FUSE,
                               Measure.CURRENT, most=Current(20), basis=STATED, when=ALW)}
# READING: R619-D "Any ATM circuit breaker with value less than or equal to the fuses permitted per R620": the fuse
# Things of R620 are "fuse or ATM breaker" per device, so R620's bounds hold for both (rows cite both rules).
# R620-A "values matching the value printed on the device's corresponding fuse holder": a relation to a value the
# manual does not print, a Requirement naming both (`patterns marked on`).
S("st.r619-1", "R619", "The only circuit breakers permitted for use in the PDP/PDP2.0/PDH are:", "ONLY_THESE", "thing.power-distribution-device",
  "hold breakers", among=["thing.pd-breaker-kind"], object=["thing.breaker-snap-action-vb3a-at2a:OWN", "thing.breaker-snap-action-mx5:OWN", "thing.breaker-rev-ato:OWN", "thing.breaker-atm:OWN"],
  when=["ALWAYS"], rows=ids(R619[0], PD_BREAKER_KIND, VB3A, MX5, REV_ATO, ATM_BREAKER))
S("st.r619-2", "R619", "A. Snap Action VB3-A Series or AT2-A, terminal style F57, 40A rating or lower, ... B. Snap Action MX5-A or MX5-L Series, 40A rating or lower, ... C. REV Robotics ATO auto-resetting breakers 40A rating or lower,",
  "MUST", "thing.breakers-40a-or-lower", "rating", measure="CURRENT", number=num(None, "40", "A"), when=["ALWAYS"], rows=ids(R619[1], FORTY))
S("st.r619-d-1", "R619", "D. Any ATM circuit breaker with value less than or equal to the fuses permitted per R620.", "MUST",
  "thing.breaker-atm", "value", item="D", object=["limit.r620-b", "limit.r620-c", "req.r620-a"], when=["ALWAYS"],
  rows=ids(PDP_FUSE, PDP2_FUSE, PDH_FUSE))
S("st.r620-1", "R620", "The only fuses permitted for use in the PDP/PDP2.0/PDH are automotive blade fuses with the following values:",
  "ONLY_THESE", "thing.power-distribution-device", "hold fuses", among=["thing.pd-fuse-kind"],
  object=["thing.pdp-atm-fuse:OWN", "thing.pdp2-atc-ato-fuse:OWN", "thing.pdh-atm-fuse:OWN"], when=["ALWAYS"],
  rows=ids(R620["list"], FUSE_KIND))
S("st.r620-a-1", "R620", "A. for the PDP, ATM style fuses with values matching the value printed on the device’s corresponding fuse holder,",
  "MUST", "thing.robot", "match", item="A", object=["thing.pdp-atm-fuse:OWN", "thing.pdp-fuse-holder:OWN"], demand=["JUDGED"],
  when=["ALWAYS"], rows=ids(R620["pdp"], PDP_FUSE_HOLDER))
S("st.r620-b-1", "R620", "B. for the PDP 2.0, ATC/ATO style fuses with values 10A or lower, and", "MUST", "thing.pdp2-atc-ato-fuse",
  "value", item="B", measure="CURRENT", number=num(None, "10", "A"), when=["ALWAYS"], rows=ids(R620["pdp2"]))
S("st.r620-c-1", "R620", "C. for the PDH, ATM style fuses with values 15A or lower", "MUST", "thing.pdh-atm-fuse", "value", item="C",
  measure="CURRENT", number=num(None, "15", "A"), exceptions=[("LEFT_OUT", "a single 20A fuse for powering a PCM or PH")],
  when=["ALWAYS"], rows=ids(R620["pdh"]))
S("st.r620-c-2", "R620", "with the exception of a single 20A fuse for powering a PCM or PH.", "MUST", "ach.pdh-fuse-powering-pcm-ph",
  "single", item="C", measure="COUNT", number=num(None, "1", "items"), when=["ALWAYS"], rows=ids(R620["pdh-pcm-count"], PDH_PCM_FUSE))
S("st.r620-c-3", "R620", "with the exception of a single 20A fuse for powering a PCM or PH.", "MUST", "ach.pdh-fuse-powering-pcm-ph",
  "value", item="C", measure="CURRENT", number=num(None, "20", "A"), when=["ALWAYS"], rows=ids(R620["pdh-pcm-value"]))
S("st.r620-2", "R620", "Note that these fuses must be pressed very firmly to seat properly. Improper seating can cause a device to reboot upon impact.",
  "IS", "req.r620", "advice", scope="OUT_NOT_A_RULE")

# R621 Table 8-3: per branch circuit (holder: the circuit)
T83S, T83 = table_source("Table 8-3")
AD40, AD25, AD12 = (part(f"thing.prd-automation-direct-{a}", f"Automation Direct Relay {a.upper()} (*6M{n}*)", (R("R621"), T83S),
                         (CIRCUIT,)) for a, n in (("40a", 40), ("25a", 25), ("12a", 12)))
SPIKE = PRD["spike"]
PCM_COMP = state("ach.pcm-ph-with-compressor", "PCM/PH with compressor", (R("R621"), T83S), Actor.PART, involves=(PCTRL,),
                 conditions=(Measured(subject=COMPRESSOR, measure=Measure.COUNT, basis=Basis.MEASURED, per=(PCTRL,),
                                      least=Count(1), most=UNB, edges=Edges.ALLOWED),))
PCM_NOCOMP = state("ach.pcm-ph-without-compressor", "PCM/PH (non-compressor)", (R("R621"), T83S), Actor.PART, involves=(PCTRL,),
                   conditions=(Measured(subject=COMPRESSOR, measure=Measure.COUNT, basis=Basis.MEASURED, per=(PCTRL,),
                                        least=UNB, most=Count(0), edges=Edges.ALLOWED),))
VRM_RADIO = state("ach.vrm-powering-radio", "VRM powering the wireless bridge", (R("R621"), T83S), Actor.PART, involves=(VRM,),
                  judged=Judge.INSPECTORS)
VRM_NONRADIO = state("ach.vrm-non-radio", "Additional VRM (non-radio)", (R("R621"), T83S), Actor.PART, involves=(VRM,),
                     conditions=(ins(VRM_RADIO, False),))
SERVO_PWR = thing("thing.servo-power-module-or-hub", "Servo Power Module/Servo Hub", (R("R621"), T83S), ThingKind.GROUPING,
                  Belonging.EACH_ROBOT, NA, (), members=(SPM, SERVO_HUB))
DOWNSTREAM_KRAKEN = state("ach.downstream-of-kraken-adapter", "device downstream of a Kraken X60 Powerpole adapter board",
                          (R("R621"),), Actor.PART, involves=(MC,), judged=Judge.INSPECTORS)
BRANCH_LOADS = thing("thing.branch-circuit-loads", "electrical loads on a branch circuit", (R("R621"), T83S), ThingKind.GROUPING,
                     Belonging.EACH_ROBOT, NA, (), members=(MC, CUSTOM, AD40, FAN, SPIKE, AD25, PCTRL, SPM, SERVO_HUB, VRM, AD12))
NOT_CUSTOM_FAN = thing("thing.branch-loads-not-custom-or-fan", "branch loads other than CUSTOM CIRCUITS and fans", (R("R621"), T83S),
                       ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (),
                       members=(MC, AD40, SPIKE, AD25, PCTRL, SPM, SERVO_HUB, VRM, AD12))
CUSTOM_OR_FAN = thing("thing.branch-loads-custom-or-fan", "CUSTOM CIRCUITS and fans", (R("R621"), T83S), ThingKind.GROUPING,
                      Belonging.EACH_ROBOT, NA, (), members=(CUSTOM, FAN))
EXTRA_VRM_PCM = thing("thing.additional-vrm-pcm", "Additional VRM (non-radio)/Additional PCM/PH (non-compressor)", (R("R621"), T83S),
                      ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (), members=(VRM, PCTRL))
_cnt = lambda subj, least=Count(1), most=UNB: Measured(subject=subj, measure=Measure.COUNT, basis=Basis.MEASURED, per=(CIRCUIT,),
                                                      least=least, most=most, edges=Edges.ALLOWED)
_t83 = {1: ("motor-controller", MC, 40, 1), 2: ("custom-circuit", CUSTOM, 40, None), 3: ("ad-relay-40a", AD40, 40, 1),
        4: ("fan", FAN, 20, None), 5: ("spike", SPIKE, 20, 1), 6: ("ad-relay-25a", AD25, 20, 1),
        7: ("pcm-ph-compressor", PCM_COMP, 20, 1), 8: ("servo-power", SERVO_PWR, 20, 1),
        9: ("additional-vrm-pcm", None, 20, 3), 10: ("ad-relay-12a", AD12, 10, 1)}
R621 = {"one": limit("limit.r621-one-protection", "1 and only 1 circuit breaker or fuse per branch circuit", (R("R621"), T83S),
                     PROTECTION, Measure.COUNT, least=Count(1), most=Count(1), per=(CIRCUIT,), when=ALW)}
for _n, (_k, _kind, _amps, _qty) in _t83.items():
    _cond = (AnyOf(cases=(_cnt(VRM_NONRADIO), _cnt(PCM_NOCOMP))),) if _kind is None else (_cnt(_kind),)
    _row = T83["rows"][_n]
    R621[f"{_k}-value"] = limit(f"limit.table-8-3-{_k}-value", f"{_row['values'][0][:60]}: breaker/fuse {_row['values'][1]}",
                                (R("R621"), T83S), PROTECTION, Measure.CURRENT, most=Current(_amps), basis=STATED,
                                per=(Per.EACH_ITEM, CIRCUIT), conditions=_cond, when=ALW)
    _rows = [R621[f"{_k}-value"]]
    if _qty is not None:
        R621[f"{_k}-qty"] = limit(f"limit.table-8-3-{_k}-quantity", f"{_row['values'][0][:60]}: {_row['values'][2]} per breaker",
                                  (R("R621"), T83S), BRANCH_LOADS, Measure.COUNT, most=Count(_qty), per=(CIRCUIT,),
                                  excludes=(DOWNSTREAM_KRAKEN,), conditions=_cond, when=ALW)
        _rows.append(R621[f"{_k}-qty"])
    else:
        R621[f"{_k}-only"] = limit(f"limit.table-8-3-{_k}-no-other-load", f"{_row['values'][0][:60]}: no other kind of load",
                                   (R("R621"), T83S), NOT_CUSTOM_FAN, Measure.COUNT, most=Count(0), per=(CIRCUIT,),
                                   excludes=(DOWNSTREAM_KRAKEN,), conditions=_cond, when=ALW)
        _rows.append(R621[f"{_k}-only"])
    _extra = {3: [AD40], 6: [AD25], 7: [PCM_COMP], 8: [SERVO_PWR], 9: [PCM_NOCOMP, VRM_RADIO, VRM_NONRADIO, EXTRA_VRM_PCM],
              10: [AD12]}.get(_n, [])
    S(f"st.table-8-3-{_n}", "Table 8-3", _row["quote"], "MUST", "thing.circuit-protection", "value per branch circuit",
      measure="CURRENT", number=num(None, str(_amps), "A"), conditions=[("AMOUNT", _row["values"][0])], when=["ALWAYS"],
      rows=ids(*_rows, *_extra, *([BRANCH_LOADS] if _n == 1 else []), *([NOT_CUSTOM_FAN, CUSTOM_OR_FAN] if _n == 2 else [])))
S("st.table-8-3-head", "Table 8-3", T83["rows"][0]["quote"], "IS", "thing.branch-circuit", "column heads", scope="OUT_NOT_A_RULE")
S("st.r621-1", "R621", "Each branch circuit must be protected by 1 and only 1 circuit breaker or fuse on the PDP/PDP2.0/PDH per Table 8-3.",
  "MUST", "thing.circuit-protection", "1 and only 1", measure="COUNT", number=num("1", "1", "items"), when=["ALWAYS"],
  rows=ids(R621["one"], PROTECTION))
S("st.r621-2", "R621", "No other electrical load can be connected to the breaker or fuse supplying this circuit with the exception of devices downstream of a Kraken X60 Powerpole adapter board (WCP-1380, RF-4003).",
  "MUST", "thing.branch-circuit-loads", "no other load", measure="COUNT", number=num(None, "1", "items"),
  exceptions=[("LEFT_OUT", "devices downstream of a Kraken X60 Powerpole adapter board")], when=["ALWAYS"],
  rows=ids(R621["motor-controller-qty"], DOWNSTREAM_KRAKEN))
S("st.r621-3", "R621", "This rule does not prohibit the use of smaller value breakers in the PDP/PDP2.0/PDH or any fuses or breakers within CUSTOM CIRCUITS for additional protection. ... Fans permitted per R501 may also be included within CUSTOM CIRCUITS.",
  "MAY", "thing.branch-loads-custom-or-fan", "fans within CUSTOM CIRCUITS", rows=ids(R621["custom-circuit-only"]))
# READING: Table 8-3 rows are kinds of branch circuit: each row a Limit on the circuit's protection (CURRENT, the same
# circuit, `patterns same copy`) and on what else the circuit holds: a quantity (most N of all its loads, so "no other
# electrical load") or, for "No limit" rows (CUSTOM CIRCUITS, fans, which the box lets share), no load of another
# kind. "Additional VRM (non-radio)/Additional PCM/PH (non-compressor)" is one AnyOf of the two part states, "3 total".
# "Fans ... not already part of COTS computing devices": the fan Thing is the R501 fan (part_of a circuit).

# R622 Table 8-4: minimum wire size per circuit
T84S, T84 = table_source("Table 8-4")
WIRE_PAIR = part("thing.wire-conductor-pair", "conductor pair of a cable", (R("R622"), T84S), (WIRE,))
CAT_CABLE = state("ach.wire-cat5e-cable", "Cat5e/6/7/8 cable", (R("R622"), T84S), Actor.PART, involves=(WIRE,), judged=Judge.INSPECTORS)
CAT_2PAIRS = state("ach.wire-cat5e-2-pairs", "Cat5e/6/7/8 cable, 2 pairs", (R("R622"), T84S), Actor.PART, involves=(WIRE,),
                   conditions=(ins(CAT_CABLE), Measured(subject=WIRE_PAIR, measure=Measure.COUNT, basis=Basis.MEASURED,
                                                         per=(WIRE,), least=Count(2), most=UNB, edges=Edges.ALLOWED)))
CAT_1PAIR = state("ach.wire-cat5e-single-pair", "Cat5e/6/7/8 cable, single pair", (R("R622"), T84S), Actor.PART, involves=(WIRE,),
                  conditions=(ins(CAT_CABLE),))
MAKER_WIRE = state("ach.wire-of-legal-device-smallest-protection",
                   "wire of a legal device, on the smallest fuse or breaker that permits operation",
                   (R("R622"),), Actor.PART, involves=(WIRE, PROTECTION), judged=Judge.INSPECTORS)
_circ = {k: state(f"ach.circuit-{k}", n, (R("R622"), T84S), Actor.PART, involves=(CIRCUIT,), judged=Judge.INSPECTORS) for k, n in (
    ("pdp-terminals-to-vrm-pcm", "circuit between the PDP dedicated terminals and the VRM/RPM or PCM/PH"),
    ("compressor-output", "compressor output from the PCM/PH"), ("pdh-to-pcm", "circuit between the PDH and PCM/PH"),
    ("pd-to-roborio", "circuit between the PDP/PDP2.0/PDH and the roboRIO"), ("pdh-to-vrm", "circuit between the PDH and VRM/RPM"),
    ("kraken-adapter", "Kraken x60 Powerpole Adapter protected circuit"), ("vrm-2a", "VRM 2A circuit"),
    ("vh109-passthrough", "VH-109 Passthrough per R626"), ("roborio-pwm", "roboRIO PWM port output"))}
SIGNAL_LEVEL = state("ach.circuit-signal-level", "SIGNAL LEVEL circuit", (R("R622"), T84S, gloss("SIGNAL LEVEL")), Actor.PART,
                     involves=(CIRCUIT,), judged=Judge.INSPECTORS,
                     conditions=(Measured(subject=CIRCUIT, measure=Measure.CURRENT, basis=Basis.MEASURED, per=(Per.EACH_ITEM,),
                                          least=UNB, most=Current(1), edges=Edges.ALLOWED),))
_b = lambda least=UNB, most=UNB, edges=Edges.ALLOWED: Measured(subject=BREAKER, measure=Measure.CURRENT, basis=STATED,
                                                               per=(CIRCUIT,), least=least, most=most, edges=edges)
_f = lambda least=UNB, most=UNB, edges=Edges.ALLOWED: Measured(subject=FUSE, measure=Measure.CURRENT, basis=STATED, per=(CIRCUIT,),
                                                               least=least, most=most, edges=edges)
_c = lambda k: Measured(subject=_circ[k], measure=Measure.COUNT, basis=Basis.MEASURED, per=(CIRCUIT,), least=Count(1), most=UNB,
                        edges=Edges.ALLOWED)
_sl = Measured(subject=SIGNAL_LEVEL, measure=Measure.COUNT, basis=Basis.MEASURED, per=(CIRCUIT,), least=Count(1), most=UNB,
               edges=Edges.ALLOWED)
_t84 = {1: (12, (_b(Current(31), Current(40)),), ()), 2: (14, (_b(Current(21), Current(30)),), ()),
        3: (18, (_b(Current(6), Current(20)),), ()),
        4: (18, (_f(Current(11), Current(20)),), ()), 5: (18, (_c("pdp-terminals-to-vrm-pcm"),), ()),
        6: (18, (_c("compressor-output"),), ()), 7: (18, (_c("pdh-to-pcm"),), ()), 8: (22, (_c("pd-to-roborio"),), ()),
        9: (22, (_c("pdh-to-vrm"),), ()), 10: (22, (_c("kraken-adapter"),), ()), 11: (22, (_b(most=Current(5)),), ()),
        12: (22, (_f(least=Current(2), edges=Edges.BREAKS), _f(most=Current(10))), ()),
        13: (24, (AnyOf(cases=(_c("vrm-2a"), _c("vh109-passthrough"))),), (CAT_2PAIRS,)),
        "13-fuse": (24, (_f(least=Current(1), edges=Edges.BREAKS), _f(most=Current(2))), (CAT_2PAIRS,)),
        14: (26, (AnyOf(cases=(_c("roborio-pwm"), _f(most=Current(1)))),), (CAT_1PAIR,)),
        15: (28, (_sl,), ())}
R622 = {}
for _n, (_awg, _conds, _alt) in _t84.items():
    _row = T84["rows"][13 if _n == "13-fuse" else _n]
    R622[_n] = limit(f"limit.table-8-4-{_n}", f"minimum {_awg} AWG: {_row['values'][0][:70]}", (R("R622"), T84S), WIRE,
                     Measure.WIRE_GAUGE, most=WireGauge(_awg), per=(Per.EACH_ITEM, CIRCUIT), conditions=_conds,
                     excludes=(MAKER_WIRE, *_alt), when=ALW)
    _extra = {5: [_circ["pdp-terminals-to-vrm-pcm"]], 6: [_circ["compressor-output"]], 7: [_circ["pdh-to-pcm"]],
              8: [_circ["pd-to-roborio"]], 9: [_circ["pdh-to-vrm"]], 10: [_circ["kraken-adapter"]],
              13: [_circ["vrm-2a"], _circ["vh109-passthrough"], CAT_CABLE, CAT_2PAIRS, WIRE_PAIR],
              14: [_circ["roborio-pwm"], CAT_1PAIR], 15: [SIGNAL_LEVEL], "13-fuse": [R622.get(13)]}.get(_n, [])
    S(f"st.table-8-4-{_n}", "Table 8-4", _row["quote"], "MUST", "thing.wire", "minimum size", measure="WIRE_GAUGE",
      number=num(None, str(_awg), "AWG"), conditions=[("AMOUNT", _row["values"][0])],
      exceptions=[("LEFT_OUT", "Cat5e/6/7/8 cable")] if _alt else [], when=["ALWAYS"], rows=ids(R622[_n], *_extra))
S("st.table-8-4-head", "Table 8-4", T84["rows"][0]["quote"], "IS", "thing.wire", "column heads", scope="OUT_NOT_A_RULE")
NOT_COPPER = state("ach.wire-not-insulated-copper", "wire that is not insulated copper", (R("R622"),), Actor.PART, involves=(WIRE,),
                   judged=Judge.INSPECTORS)
SIGNAL_WIRE = state("ach.wire-signal-level", "wire of a SIGNAL LEVEL circuit", (R("R622"),), Actor.PART, involves=(WIRE,),
                    judged=Judge.INSPECTORS)
R622["copper"] = limit("limit.r622-copper", "insulated copper wire (SIGNAL LEVEL cables need not be copper)", (R("R622"),), NOT_COPPER,
                       Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), excludes=(SIGNAL_WIRE,), when=ALW)
# READING: Table 8-4 "Minimum Wire Size" per application: every row that applies to a wire must be met (each is a
# minimum), the overlapping fuse rows read as disjoint bands (`patterns overlap`: "≤10A" is over 2 A up to 10 A,
# "≤2A" over 1 A up to 2 A). A row listing several applications (VRM 2A circuits, ≤2A fuse, VH-109 passthrough) is
# one Limit with one AnyOf of the circuits, and the fuse band its own Limit (a band is two Measured conditions, which
# an AnyOf case cannot hold; the cell's value is the table's own, one per band: `patterns merged`). "Cat5e/6/7/8 cable, 2 pairs" (single pair) is the other way to meet the row: a wire in
# that part state is left out of the gauge Limit. Wires of legal devices on the smallest protection that works are
# exempt (`excludes`, the example's maker wire). SIGNAL LEVEL: "draw ≤1A continuous and have a source incapable of
# delivering >1A": the draw typed, the source's capability judged with it.
S("st.r622-1", "R622", "All circuits shall be wired with appropriately sized insulated copper wire (SIGNAL LEVEL cables don’t have to be copper):",
  "MUST", "ach.wire-not-insulated-copper", "copper", measure="COUNT", number=num(None, "0", "items"),
  exceptions=[("LEFT_OUT", "SIGNAL LEVEL cables")], when=["ALWAYS"], rows=ids(R622["copper"], NOT_COPPER, SIGNAL_WIRE))
S("st.r622-2", "R622", "Wires that are recommended by the device manufacturer or originally attached to legal devices are considered part of the device and by default legal. Such wires are exempt from this rule, provided they are powered by the smallest value fuse or breaker which permits proper device operation.",
  "IS", "ach.wire-of-legal-device-smallest-protection", "exempt", holds="WHILE", rows=ids(MAKER_WIRE))
S("st.r622-3", "R622", "In order to show compliance with these rules, teams should use wire with clearly labeled sizes if possible.",
  "IS", "thing.wire", "showing compliance (inspection)", scope="OUT_EVENT")
S("st.gloss-signal-level", "Glossary SIGNAL LEVEL", GLOSS["SIGNAL LEVEL"]["quote"], "IS", "ach.circuit-signal-level", "is",
  holds="WHILE", rows=ids(SIGNAL_LEVEL))

INTERMEDIATE = part("thing.branch-intermediate-element", "intermediate element (COTS connector, splice, contacts, slip ring)",
                    P_SRC("R623"), (CIRCUIT,))
UNDER_RATED = state("ach.intermediate-under-rated", "intermediate element not appropriately gauged/rated", P_SRC("R623"), Actor.PART,
                    involves=(INTERMEDIATE,), judged=Judge.INSPECTORS)
R623 = limit("limit.r623", "entire electrical pathway via appropriately gauged/rated elements", P_SRC("R623"), UNDER_RATED,
             Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,), when=ALW)
S("st.r623-1", "R623", "Branch circuits may include intermediate elements such as COTS connectors, splices, COTS flexible/rolling/sliding contacts, and COTS slip rings, as long as the entire electrical pathway is via appropriately gauged/rated elements.",
  "MUST", "ach.intermediate-under-rated", "rated", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R623, INTERMEDIATE, UNDER_RATED))
S("st.r623-2", "R623", "Slip rings containing mercury are prohibited per R203.", "IS", "limit.r203-hazardous-material", "pointer",
  scope="OUT_NOT_A_RULE")

POS_WIRE = part("thing.wire-positive", "wire on a positive connection", P_SRC("R624"), (WIRE,))
NEG_WIRE = part("thing.wire-negative", "wire on a common or negative connection", P_SRC("R624"), (WIRE,))
OUTPUT_WIRE = state("ach.wire-on-device-output", "wire on an output of a relay module, motor controller, or sensor", P_SRC("R624"),
                    Actor.PART, involves=(WIRE,), judged=Judge.INSPECTORS)
COLORS = {(w, c): state(f"ach.wire-{w}-{c}", f"{w} wire colored {c.replace('-', ' ')}", P_SRC("R624"), Actor.PART,
                        involves=(POS_WIRE if w == "positive" else NEG_WIRE,), judged=Judge.INSPECTORS)
          for w, cs in (("positive", ("red", "yellow", "white", "brown", "black-with-stripe")), ("negative", ("black", "blue")))
          for c in cs}
POE_ETHERNET = part("thing.poe-ethernet-cable", "Ethernet cable used in PoE cables", P_SRC("R624"), (WIRE,))
R624 = (req("req.r624-a", "positive wires color-coded red, yellow, white, brown, or black-with-stripe", P_SRC("R624"), ROBOT,
            Must.ONLY_THESE, among=(POS_WIRE,), involves=tuple(own(v) for (w, c), v in COLORS.items() if w == "positive"),
            excludes=(own(MAKER_WIRE), own(POE_ETHERNET), own(SIGNAL_WIRE), own(OUTPUT_WIRE)), when=ALW, judged=Judge.INSPECTORS),
        req("req.r624-b", "negative wires color-coded black or blue", P_SRC("R624"), ROBOT, Must.ONLY_THESE, among=(NEG_WIRE,),
            involves=tuple(own(v) for (w, c), v in COLORS.items() if w == "negative"),
            excludes=(own(MAKER_WIRE), own(POE_ETHERNET), own(SIGNAL_WIRE), own(OUTPUT_WIRE)), when=ALW, judged=Judge.INSPECTORS))
# READING: R624 colors are qualities INSPECTORS see: one part state per color, the allowed ones on each list; the
# constant-polarity, non-SIGNAL LEVEL wires are the Things the lists bind (outputs of relay modules, motor
# controllers and sensors are not constant polarity: not those Things). Exception C ("wires originally attached to
# legal devices and any extensions ... using the same color") is read with R622's device-wire state; D is a Thing.
S("st.r624-1", "R624", "All non-SIGNAL LEVEL wiring with a constant polarity (i.e., except for outputs of relay modules, motor controllers, or sensors) shall be color-coded along their entire length from the manufacturer as follows:",
  "IS", "thing.wire-positive", "color-coded", exceptions=[("LEFT_OUT", "SIGNAL LEVEL wiring"), ("LEFT_OUT", "outputs of relay modules, motor controllers, or sensors")],
  rows=ids(POS_WIRE, NEG_WIRE, OUTPUT_WIRE, *R624))
S("st.r624-a-1", "R624", "A. red, yellow, white, brown, or black-with-stripe on the positive (e.g. +24VDC, +12VDC, +5VDC, etc.) connections",
  "ONLY_THESE", "thing.robot", "color", item="A", among=["thing.wire-positive"],
  object=[f"{v.id}:OWN" for (w, c), v in COLORS.items() if w == "positive"], when=["ALWAYS"],
  rows=ids(R624[0], *[v for (w, c), v in COLORS.items() if w == "positive"]))
S("st.r624-b-1", "R624", "B. black or blue for the common or negative side (-) of the connections", "ONLY_THESE", "thing.robot",
  "color", item="B", among=["thing.wire-negative"], object=[f"{v.id}:OWN" for (w, c), v in COLORS.items() if w == "negative"],
  when=["ALWAYS"], rows=ids(R624[1], *[v for (w, c), v in COLORS.items() if w == "negative"]))
S("st.r624-c-1", "R624", "C. wires that are originally attached to legal devices and any extensions to these wires using the same color as the manufacturer",
  "IS", "req.r624-a", "exception", item="C", exceptions=[("LEFT_OUT", "wires originally attached to legal devices")], rows=ids(*R624))
S("st.r624-d-1", "R624", "D. Ethernet cable used in PoE cables", "IS", "thing.poe-ethernet-cable", "exception", item="D",
  rows=ids(POE_ETHERNET, *R624))

POWER_PATHS = thing("thing.critical-power-paths", "power pathways between the battery, PDP/PDH, controllers, relays, actuators, valves, control system",
                    P_SRC("R625"), ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (),
                    members=(BATTERY, PD, MC, RELAY, MOTOR_KIND, VALVE, CONTROL_SYSTEM))
PATHS_ALTERED = state("ach.power-path-altered", "power pathway directly altered by a CUSTOM CIRCUIT", P_SRC("R625"), Actor.PART,
                      involves=(POWER_PATHS, CUSTOM), judged=Judge.INSPECTORS)
R625 = (limit("limit.r625", "CUSTOM CIRCUITS do not directly alter critical power paths", P_SRC("R625"), PATHS_ALTERED, Measure.COUNT,
              most=Count(0), per=(Per.EACH_ROBOT,), excludes=(MONITOR,), when=ALW),
        limit("limit.r625-filter-capacitor", "noise filter capacitor 1 microfarad or less", P_SRC("R625"), FILTER_CAP,
              Measure.CAPACITANCE, most=Capacitance(1, "uF"), basis=STATED, when=ALW))
MONITOR_SMALL = state("ach.monitoring-inconsequential", "monitoring circuitry whose effect on ROBOT outputs is inconsequential",
                      P_SRC("R625"), Actor.PART, involves=(MONITOR,), judged=Judge.INSPECTORS)
S("st.r625-1", "R625", "CUSTOM CIRCUITS shall not directly alter the power pathways between the ROBOT battery, PDP/PDP2.0/PDH, motor controllers, relays (per R504-B), motors and actuators (per R501), pneumatic solenoid valves, or other elements of the ROBOT control system (items explicitly mentioned in R710).",
  "MUST", "ach.power-path-altered", "alter", measure="COUNT", number=num(None, "0", "items"),
  exceptions=[("LEFT_OUT", "Custom high impedance voltage monitoring or low impedance current monitoring circuitry")],
  when=["ALWAYS"], rows=ids(R625[0], POWER_PATHS, PATHS_ALTERED))
S("st.r625-2", "R625", "Custom high impedance voltage monitoring or low impedance current monitoring circuitry connected to the ROBOT’S electrical system is acceptable, if the effect on the ROBOT outputs is inconsequential.",
  "MAY", "thing.monitoring-circuitry", "monitor", rows=ids(R625[0], MONITOR_SMALL))
S("st.r625-3", "R625", "1 microfarad (1 µF) or less, non-polarized, capacitor may be applied across the power leads of any motor on your ROBOT",
  "MUST", "thing.noise-filter-capacitor", "capacitance", measure="CAPACITANCE", number=num(None, "1", "uF"), when=["ALWAYS"],
  rows=ids(R625[1], FILTER_CAP))
S("st.r625-4", "R625", "A noise filter may be wired across motor leads or PWM leads. Such filters will not be considered CUSTOM CIRCUITS and violate neither this rule nor R712. ... a resistor may be used as a shunt load for the PWM control signal feeding a servo.",
  "IS", "thing.noise-filter", "not CUSTOM CIRCUITS", rows=ids(NOISE_FILTER, FILTER_RES))

VH109 = part("thing.vh-109", "Vivid Hosting wireless bridge VH-109", P_SRC("R626", "R702"), (ROBOT,))
POE_LOAD = part("thing.vh-109-poe-load", "device powered by the VH-109 PoE output", P_SRC("R626"), (VH109,))
POE_LOAD_NOT_COTS = state("ach.vh-109-poe-load-not-cots", "PoE-powered device that is not a COTS device (or COTS adapter to 1 COTS device)",
                          P_SRC("R626"), Actor.PART, involves=(POE_LOAD,), judged=Judge.INSPECTORS)
POE_CABLE_BAD = state("ach.vh-109-poe-cable-not-standard", "PoE connection not made with standard Cat5e/6/7/8 cable", P_SRC("R626"),
                      Actor.PART, involves=(POE_LOAD,), judged=Judge.INSPECTORS)
VH109_INPUT_WIRE = part("thing.vh-109-12v-input-wire", "wire to the VH-109 12V input terminals", P_SRC("R626"), (VH109,))
_has_poe = Measured(subject=POE_LOAD, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Count(1), most=UNB,
                    edges=Edges.ALLOWED)
R626 = (limit("limit.r626-a-current", "PoE-powered device draws 2A or less at 12V", P_SRC("R626"), POE_LOAD, Measure.CURRENT,
              most=Current(2), basis=STATED, when=ALW,
              conditions=(Measured(subject=POE_LOAD, measure=Measure.VOLTAGE, basis=STATED, per=(Per.EACH_ITEM,), least=Voltage(12),
                                   most=Voltage(12), edges=Edges.ALLOWED),)),
        limit("limit.r626-a-cots", "PoE-powered device COTS", P_SRC("R626"), POE_LOAD_NOT_COTS, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r626-b-cable", "standard Cat5e/6/7/8 cable", P_SRC("R626"), POE_CABLE_BAD, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r626-c-input", "VH-109 powered at its 12V input with 18AWG or larger", P_SRC("R626"), VH109_INPUT_WIRE,
              Measure.WIRE_GAUGE, most=WireGauge(18), conditions=(_has_poe,), when=ALW))
S("st.r626-1", "R626", "The VH-109 PoE output may be used only under the following conditions:", "IS", "thing.vh-109-poe-load",
  "conditions", rows=ids(VH109, POE_LOAD))
S("st.r626-a-1", "R626", "A. The device being powered is a COTS device or COTS adapter connected to a single COTS device with current draw ≤ 2A at 12V.",
  "MUST", "thing.vh-109-poe-load", "draw", item="A", measure="CURRENT", number=num(None, "2", "A"), conditions=[("AMOUNT", "at 12V")],
  when=["ALWAYS"], rows=ids(R626[0]))
S("st.r626-a-2", "R626", "A. The device being powered is a COTS device or COTS adapter connected to a single COTS device", "MUST",
  "ach.vh-109-poe-load-not-cots", "COTS", item="A", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R626[1], POE_LOAD_NOT_COTS))
S("st.r626-b-1", "R626", "B. The connection is made using standard Cat5e/6/7/8 cable.", "MUST", "ach.vh-109-poe-cable-not-standard",
  "cable", item="B", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"], rows=ids(R626[2], POE_CABLE_BAD))
S("st.r626-c-1", "R626", "C. The VH-109 is powered using the 12V input terminals with 18AWG wire or larger (it may additionally be powered using the PoE input if desired).",
  "MUST", "thing.vh-109-12v-input-wire", "wire size", item="C", measure="WIRE_GAUGE", number=num(None, "18", "AWG"),
  conditions=[("AMOUNT", "the VH-109 PoE output used")], when=["ALWAYS"], rows=ids(R626[3], VH109_INPUT_WIRE))
S("st.8.6-1", "8.6", "In order to maintain safety, the rules in this section apply at all times while at the event, not just while the ROBOT is on the FIELD for MATCHES.",
  "IS", "limit.r601-one", "section time", when=["ALWAYS"], rows=["limit.r601-one"])

# ---------------------------------------------------------------- 8.7 Control, Command & Signals System (R701-R717)
C_SRC = lambda *k: tuple(R(x) for x in k)
NOT_VIA_RIO = state("ach.robot-not-controlled-via-roborio", "ROBOT not controlled via its roboRIO", C_SRC("R701"), Actor.ROBOT,
                    judged=Judge.INSPECTORS)
R701 = (limit("limit.r701-one", "1 programmable roboRIO", C_SRC("R701"), ROBORIO, Measure.COUNT, least=Count(1), most=Count(1),
              per=(Per.EACH_ROBOT,)),
        limit("limit.r701-image", "roboRIO image version 2025_v2.0 or later", C_SRC("R701"), ROBORIO, Measure.VERSION,
              least=Version(2025, 2, 0), basis=Basis.SETTING),
        req("req.r701-controlled", "ROBOTS controlled via the roboRIO", C_SRC("R701"), ROBOT, Must.MUST_NOT,
            demands=(ins(NOT_VIA_RIO),), when=INSP, judged=Judge.INSPECTORS))
S("st.r701-1", "R701", "ROBOTS must be controlled via 1 programmable NI roboRIO or roboRIO 2.0 (P/N am3000 or am3000a, both versions referred to throughout this manual as “roboRIO”)",
  "MUST", "thing.roborio", "1", measure="COUNT", number=num("1", "1", "items"), when=["INSPECTION"], rows=ids(R701[0], ROBORIO))
S("st.r701-2", "R701", "with image version 2025_v2.0 or later.", "MUST", "thing.roborio", "image version", measure="VERSION",
  number=num("2025.2.0", None, "version"), when=["INSPECTION"], rows=ids(R701[1]))
S("st.r701-3", "R701", "ROBOTS must be controlled via 1 programmable NI roboRIO", "MUST_NOT", "thing.robot", "be controlled otherwise",
  object=["ach.robot-not-controlled-via-roborio"], demand=["STATE"], when=["INSPECTION"], rows=ids(R701[2], NOT_VIA_RIO))
S("st.r701-4", "R701", "There are no rules that prohibit co-processors, provided commands originate from the roboRIO to enable and disable all power regulating devices.",
  "MAY", "thing.robot", "co-processors", rows=ids(R701[2]))

BRIDGE_KIND = part("thing.wireless-bridge-kind", "wireless bridge model", C_SRC("R702"), (ROBOT,))
OM5P = part("thing.om5p", "OpenMesh radio (P/N OM5P-AN or OM5P-AC)", C_SRC("R702"), (ROBOT,))
VH109_KEYED = state("ach.vh-109-configured", "VH-109 configured with the encryption key for its team number at the event",
                    C_SRC("R702"), Actor.PART, involves=(VH109,), judged=Judge.INSPECTORS)
R702 = (req("req.r702", "1 VH-109, configured with its team's key, the only device communicating with the ROBOT", C_SRC("R702"), ROBOT,
            Must.ONLY_THESE, among=(BRIDGE_KIND,), involves=(own(VH109_KEYED),), when=(Stage.WHOLE_MATCH,), judged=Judge.INSPECTORS,
            events=(NOT_CHINA,)),
        req("req.r702-china", "events in China and Chinese Taipei: an OpenMesh radio", C_SRC("R702"), ROBOT, Must.ONLY_THESE,
            among=(BRIDGE_KIND,), involves=(own(OM5P),), when=(Stage.WHOLE_MATCH,), judged=Judge.INSPECTORS, events=(CHINA,)),
        limit("limit.r702-one", "1 wireless bridge", C_SRC("R702"), RADIO, Measure.COUNT, least=Count(1), most=Count(1),
              per=(Per.EACH_ROBOT,)))
# READING: R702 "Events held in China and Chinese Taipei are the exceptions to this rule and must use an OpenMesh":
# one list per kind of event (`patterns kind of event`). "configured with the appropriate encryption key for your team
# number at each event": the radio's setting, a part state on the list (the key is no number the manual prints).
S("st.r702-1", "R702", "1 Vivid Hosting wireless bridge (P/N: VH-109), that has been configured with the appropriate encryption key for your team number at each event, is the only permitted device for communicating to and from the ROBOT during the MATCH.",
  "ONLY_THESE", "thing.robot", "communicate", among=["thing.wireless-bridge-kind"], object=["ach.vh-109-configured:OWN"],
  conditions=[("EVENT_KIND", "events other than in China and Chinese Taipei")], when=["WHOLE_MATCH"],
  rows=ids(R702[0], R702[2], BRIDGE_KIND, VH109_KEYED))
S("st.r702-2", "R702", "Events held in China and Chinese Taipei are the exceptions to this rule and must use an OpenMesh (P/N: OM5P-AN or OM5P-AC) radio.",
  "ONLY_THESE", "thing.robot", "communicate", among=["thing.wireless-bridge-kind"], object=["thing.om5p:OWN"],
  conditions=[("EVENT_KIND", "Events held in China and Chinese Taipei")], when=["WHOLE_MATCH"], rows=ids(R702[1], OM5P, CHINA, NOT_CHINA))

RIO_ETH_LINK = part("thing.roborio-ethernet-connection", "roboRIO Ethernet port connection", C_SRC("R703"), (ROBORIO,))
OM5P_POE_PORT = state("ach.rio-eth-to-om5p-poe-port", "to the OpenMesh port labeled 18-24v PoE (directly, switch, RPM or pigtail)",
                      C_SRC("R703"), Actor.PART, involves=(RIO_ETH_LINK,), judged=Judge.INSPECTORS)
VH_RIO_PORT = state("ach.rio-eth-to-vh-109-rio-port", "to the VH-109 port labeled RIO (via RPM, passive PoE cable or adapter, or cut cable)",
                    C_SRC("R703"), Actor.PART, involves=(RIO_ETH_LINK,), judged=Judge.INSPECTORS)
VH_AUX_PORT = state("ach.rio-eth-to-vh-109-aux-port", "to VH-109 port AUX 1 or AUX 2 with its DIP switch off", C_SRC("R703"),
                    Actor.PART, involves=(RIO_ETH_LINK,), judged=Judge.INSPECTORS)
ETH_PORT_KIND = part("thing.radio-port-kind", "radio port the roboRIO connects to", C_SRC("R703"), (ROBOT,))
ETH_UNINSULATED = state("ach.rio-eth-wires-not-insulated", "wire or adapter on the roboRIO-to-RIO-port link not fully insulated",
                        C_SRC("R703"), Actor.PART, involves=(RIO_ETH_LINK,), judged=Judge.INSPECTORS)
R703 = (req("req.r703", "roboRIO Ethernet connected to the VH-109 RIO or AUX port", C_SRC("R703"), ROBOT, Must.ONLY_THESE,
            among=(ETH_PORT_KIND,), involves=(own(VH_RIO_PORT), own(VH_AUX_PORT)), when=INSP, judged=Judge.INSPECTORS,
            events=(NOT_CHINA,)),
        req("req.r703-om5p", "roboRIO Ethernet connected to the OpenMesh 18-24v PoE port", C_SRC("R703"), ROBOT, Must.ONLY_THESE,
            among=(ETH_PORT_KIND,), involves=(own(OM5P_POE_PORT),), when=INSP, judged=Judge.INSPECTORS, events=(CHINA,)),
        limit("limit.r703-b-insulated", "all wires or adapters fully insulated", C_SRC("R703"), ETH_UNINSULATED, Measure.COUNT,
              most=Count(0), per=(Per.EACH_ROBOT,)))
S("st.r703-1", "R703", "The roboRIO Ethernet port must be connected to either", "ONLY_THESE", "thing.robot", "connect",
  among=["thing.radio-port-kind"], object=["ach.rio-eth-to-vh-109-rio-port:OWN", "ach.rio-eth-to-vh-109-aux-port:OWN", "ach.rio-eth-to-om5p-poe-port:OWN"],
  when=["INSPECTION"], rows=ids(R703[0], R703[1], RIO_ETH_LINK, ETH_PORT_KIND))
S("st.r703-a-1", "R703", "A. the wireless bridge port labeled “18-24v PoE” for OpenMesh radios (either directly, via a network switch, via an RPM, or via a Cat5 Ethernet pigtail).",
  "ONLY_THESE", "thing.robot", "OpenMesh port", item="A", among=["thing.radio-port-kind"], object=["ach.rio-eth-to-om5p-poe-port:OWN"],
  conditions=[("EVENT_KIND", "OpenMesh radios (events in China and Chinese Taipei)")], when=["INSPECTION"], rows=ids(R703[1], OM5P_POE_PORT))
S("st.r703-b-1", "R703", "B. the port labeled “RIO” of a VH-109 radio via (either directly, or via a Cat5 Ethernet pigtail) an RPM, passive PoE injector cable or adapter (whether or not it is used to power the radio), or an Ethernet cable with the appropriate wires removed on the roboRIO end.",
  "ONLY_THESE", "thing.robot", "RIO port", item="B", among=["thing.radio-port-kind"], object=["ach.rio-eth-to-vh-109-rio-port:OWN"],
  when=["INSPECTION"], rows=ids(R703[0], VH_RIO_PORT))
S("st.r703-b-2", "R703", "All wires or adapters used must be fully insulated.", "MUST", "ach.rio-eth-wires-not-insulated", "insulated",
  item="B", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R703[2], ETH_UNINSULATED))
S("st.r703-c-1", "R703", "C. the port labeled “AUX 1” or “AUX 2” of a VH-109 radio with the corresponding DIP switch in the off (default) position (either directly, or via a Cat5 Ethernet pigtail).",
  "ONLY_THESE", "thing.robot", "AUX port", item="C", among=["thing.radio-port-kind"], object=["ach.rio-eth-to-vh-109-aux-port:OWN"],
  when=["INSPECTION"], rows=ids(R703[0], VH_AUX_PORT))
S("st.r703-2", "R703", "Note: Placing a switch between the roboRIO and radio may impede the ability for FIELD STAFF to troubleshoot roboRIO connection issues on the FIELD. ... it is strongly recommended to cover the port",
  "IS", "req.r703", "advice", scope="OUT_NOT_A_RULE")

T85S, T85 = table_source("Table 8-5")
OC_LINK = part("thing.robot-console-link", "communication between the ROBOT and the OPERATOR CONSOLE", C_SRC("R704"), (ROBOT,))
PORT_KIND = {k: part(f"thing.port-{k.lower()}", f"port used over {k}", (R("R704"), T85S), (OC_LINK,)) for k in ("UDP", "TCP", "HTTP")}
PORTS = thing("thing.robot-console-ports", "network ports used between the ROBOT and the OPERATOR CONSOLE", (R("R704"), T85S),
              ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (), members=tuple(PORT_KIND.values()))
_port_rows = []
for _r in T85["rows"][1:]:
    _kinds, _nums = _r["values"][0].split(" ")
    _lo, _, _hi = _nums.partition("-")
    _port_rows.append((tuple(PORT_KIND[k] for k in _kinds.split("/")), int(_lo), int(_hi or _lo), _r))
_first = _port_rows[0]
R704 = {"ports": limit("limit.r704-ports", "only the open FMS ports of Table 8-5", (R("R704"), T85S), PORTS, Measure.ID_NUMBER,
                       least=IdNumber(_first[1]), most=IdNumber(_first[2]), basis=Basis.SETTING, only=_first[0],
                       or_meets=tuple(Bound(basis=Basis.SETTING, least=IdNumber(lo), most=IdNumber(hi), edges=Edges.ALLOWED,
                                            only=kinds if len(kinds) < 3 else ()) for kinds, lo, hi, _r in _port_rows[1:]),
                       when=(Stage.WHOLE_MATCH,)),
        "vh": limit("limit.r704-a-bandwidth", "7 Mbits/second for Vivid Hosting wireless bridge radios", (R("R704"),), OC_LINK,
                    Measure.DATA_RATE, most=DataRate(7, "Mbit/s"), when=(Stage.WHOLE_MATCH,), judged=Judge.FIELD_SYSTEM,
                    events=(NOT_CHINA,)),
        "om": limit("limit.r704-b-bandwidth", "4 Mbits/second for OpenMesh radios", (R("R704"),), OC_LINK, Measure.DATA_RATE,
                    most=DataRate(4, "Mbit/s"), when=(Stage.WHOLE_MATCH,), judged=Judge.FIELD_SYSTEM, events=(CHINA,))}
# READING: R704 A/B: the radio kind follows the kind of event (R702), so the two bandwidths are rows per kind of event.
# Table 8-5: entries name protocols (UDP, TCP, HTTP read as printed): one Limit on a group of the three, a Bound per
# entry with `only` (`patterns port`); "Teams may use these ports as they wish if they do not employ them as outlined
# above": the designations do not bind (they stay in the quote).
S("st.r704-1", "R704", "Communication between the ROBOT and the OPERATOR CONSOLE may not exceed the following and is restricted to network ports listed in Table 8-5:",
  "MUST", "thing.robot-console-ports", "ports", measure="ID_NUMBER", when=["WHOLE_MATCH"], rows=ids(R704["ports"], PORTS, OC_LINK))
S("st.r704-a-1", "R704", "A. 7 Mbits/second for Vivid Hosting wireless bridge radios", "MUST", "thing.robot-console-link", "bandwidth",
  item="A", measure="DATA_RATE", number=num(None, "7", "Mbit/s"), conditions=[("EVENT_KIND", "Vivid Hosting radios")],
  when=["WHOLE_MATCH"], rows=ids(R704["vh"]))
S("st.r704-b-1", "R704", "B. 4 Mbits/second for OpenMesh radios", "MUST", "thing.robot-console-link", "bandwidth", item="B",
  measure="DATA_RATE", number=num(None, "4", "Mbit/s"), conditions=[("EVENT_KIND", "OpenMesh radios")], when=["WHOLE_MATCH"],
  rows=ids(R704["om"]))
for _n, (_kinds, _lo, _hi, _r) in enumerate(_port_rows, 1):
    S(f"st.table-8-5-{_n}", "Table 8-5", _r["quote"], "MUST", "thing.robot-console-ports", "allowed port", measure="ID_NUMBER",
      number=num(str(_lo), str(_hi), "no."), when=["WHOLE_MATCH"], rows=ids(R704["ports"], *(_kinds if _n == 1 else ())))
S("st.table-8-5-head", "Table 8-5", T85["rows"][0]["quote"], "IS", "thing.robot-console-ports", "column heads", scope="OUT_NOT_A_RULE")
S("st.r704-2", "R704", "Teams may use these ports as they wish if they do not employ them as outlined above (i.e. TCP 1180 can be used to pass data back and forth between the ROBOT and the Driver Station Software if the team chooses not to use the camera on USB).",
  "MAY", "thing.robot-console-ports", "use as they wish", rows=ids(R704["ports"]))
S("st.r704-3", "R704", "Note that the 4 Mbit limit will be strictly enforced by the wireless bridge. ... at some events wireless conditions may not accommodate this.",
  "IS", "limit.r704-b-bandwidth", "notes", rows=ids(R704["om"]))

R705 = req("req.r705", "roboRIO, Driver Station Software and wireless bridge configured for the team number", C_SRC("R705"), ROBOT,
           Must.MUST, involves=(own(ROBORIO), own(DS_SOFTWARE), own(RADIO)), when=INSP, judged=Judge.INSPECTORS)
# READING: R705 "configured to correspond to the correct team number": a relation to a value the manual does not print
# (the team's number): a Requirement naming the devices, judged (`patterns marked on`); first written as a state whose
# label held the relation, which that pattern rules out (found by LABEL_NARROWS).
S("st.r705-1", "R705", "The roboRIO, Driver Station Software, and wireless bridge must be configured to correspond to the correct team number, per the procedures defined in the FIRST Robotics Competition Control System documentation.",
  "MUST", "thing.robot", "be configured", object=["thing.roborio:OWN", "thing.driver-station-software:OWN", "thing.wireless-bridge:OWN"],
  demand=["JUDGED"], when=["INSPECTION"], rows=ids(R705))
R706 = req("req.r706", "all signals from the OPERATOR CONSOLE via the ARENA Ethernet network", C_SRC("R706"), ROBOT, Must.MUST,
           involves=(own(OC), own(DS_ETHERNET), own(RADIO)), when=(Stage.WHOLE_MATCH,), judged=Judge.OFFICIALS)
S("st.r706-1", "R706", "All signals must originate from the OPERATOR CONSOLE and be transmitted to the ROBOT via the ARENA Ethernet network.",
  "MUST", "thing.robot", "receive signals", object=["thing.operator-console:OWN", "thing.ds-ethernet-cable:OWN", "thing.wireless-bridge:OWN"],
  demand=["JUDGED"], when=["WHOLE_MATCH"], rows=ids(R706))
WIRELESS_KIND = part("thing.wireless-communication", "form of wireless communication", C_SRC("R707"), (ROBOT,))
WL_RADIO = part("thing.wireless-arena-radio", "wireless required per R702 and R706", C_SRC("R707"), (RADIO,))
WL_TAGS = part("thing.wireless-location-tags", "tags used for location detection systems provided by the event", C_SRC("R707"),
               (LOCATION_TAG,))
WL_RFID = part("thing.wireless-rfid-nfc", "RFID or NFC systems used exclusively within the ROBOT", C_SRC("R707"), (ROBOT,))
R707 = req("req.r707", "only these forms of wireless communication", C_SRC("R707"), ROBOT, Must.ONLY_THESE, among=(WIRELESS_KIND,),
           involves=(own(WL_RADIO), own(WL_TAGS), own(WL_RFID)), when=INSP, judged=Judge.INSPECTORS)
S("st.r707-1", "R707", "The only forms of wireless communication that may be used to communicate to, from, or within the ROBOT, include:",
  "ONLY_THESE", "thing.robot", "wireless", among=["thing.wireless-communication"],
  object=["thing.wireless-arena-radio:OWN", "thing.wireless-location-tags:OWN", "thing.wireless-rfid-nfc:OWN"], when=["INSPECTION"],
  rows=ids(R707, WIRELESS_KIND, WL_RADIO, WL_TAGS, WL_RFID))
S("st.r707-2", "R707", "Devices that employ signals in the visual spectrum (e.g. cameras) and non-RF sensors that don’t receive human-originated commands (e.g. “beam break” sensors or IR sensors on the ROBOT used to detect FIELD elements) are not wireless communication devices and thus this rule doesn’t apply.",
  "IS", "thing.wireless-communication", "not wireless (not listed)", rows=ids(WIRELESS_KIND))
RADIO_HIDDEN = state("ach.radio-lights-not-visible", "wireless bridge diagnostic lights not visible to FIELD STAFF", C_SRC("R708"),
                     Actor.PART, involves=(RADIO,), judged=Judge.INSPECTORS)
R708 = limit("limit.r708", "wireless bridge mounted with diagnostic lights visible", C_SRC("R708"), RADIO_HIDDEN, Measure.COUNT,
             most=Count(0), per=(Per.EACH_ROBOT,))
S("st.r708-1", "R708", "The wireless bridge must be mounted on the ROBOT such that the diagnostic lights are visible to FIELD STAFF.",
  "MUST", "ach.radio-lights-not-visible", "visible", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R708, RADIO_HIDDEN))
S("st.r708-2", "R708", "Teams are encouraged to mount the wireless bridge away from noise generating devices such as motors, PCM(s)/PH(s), and VRM(s)/RPM(s).",
  "IS", "limit.r708", "advice", scope="OUT_NOT_A_RULE")

RSL_KIND = part("thing.rsl-kind", "ROBOT Signal Light model", C_SRC("R709"), (ROBOT,))
RSL_855 = part("thing.rsl-855pb", "RSL P/N 855PB-B12ME522", C_SRC("R709"), (RSL,))
RSL_AM = part("thing.rsl-am-3583", "RSL P/N am-3583", C_SRC("R709"), (RSL,))
RSL_HIDDEN = state("ach.rsl-not-visible", "RSL not easily visible from 3 ft. away from at least one side", C_SRC("R709"), Actor.PART,
                   involves=(RSL,), judged=Judge.INSPECTORS)
RSL_DIM = dim("dim.rsl-viewing-distance", "standing 3 ft. away", C_SRC("R709"), RSL_HIDDEN, Measure.DISTANCE, nominal=ft(3),
              reference=own(ROBOT))
RSL_WRONG_TERMINALS = state("ach.rsl-not-on-rsl-terminals", "RSL not connected to the roboRIO RSL supply terminals", C_SRC("R709"),
                            Actor.PART, involves=(RSL,), judged=Judge.INSPECTORS)
RSL_NO_JUMPER = state("ach.rsl-855pb-without-jumper", "855PB-B12ME522 RSL not wired for solid light (La-Lb jumper)", C_SRC("R709"),
                      Actor.PART, involves=(RSL_855,), judged=Judge.INSPECTORS)
R709 = (limit("limit.r709-count", "at least 1, no more than 2 RSL", C_SRC("R709"), RSL, Measure.COUNT, least=Count(1), most=Count(2),
              per=(Per.EACH_ROBOT,)),
        req("req.r709-models", "RSL P/N 855PB-B12ME522 and/or am-3583", C_SRC("R709"), ROBOT, Must.ONLY_THESE, among=(RSL_KIND,),
            involves=(own(RSL_855), own(RSL_AM)), when=INSP, judged=Judge.INSPECTORS),
        limit("limit.r709-a", "RSL easily visible", C_SRC("R709"), RSL_HIDDEN, Measure.COUNT, most=Count(0), per=(Per.EACH_ROBOT,)),
        limit("limit.r709-b", "RSL on the RSL supply terminals", C_SRC("R709"), RSL_WRONG_TERMINALS, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,)),
        limit("limit.r709-c", "855PB wired for solid light", C_SRC("R709"), RSL_NO_JUMPER, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,)))
S("st.r709-1", "R709", "ROBOTS must use at least 1, but no more than 2, diagnostic ROBOT Signal Light (RSL) (P/N 855PB-B12ME522 and/or am-3583).",
  "MUST", "thing.rsl", "use", measure="COUNT", number=num("1", "2", "items"), when=["INSPECTION"], rows=ids(R709[0], RSL))
S("st.r709-2", "R709", "ROBOTS must use at least 1, but no more than 2, diagnostic ROBOT Signal Light (RSL) (P/N 855PB-B12ME522 and/or am-3583).",
  "ONLY_THESE", "thing.robot", "RSL models", among=["thing.rsl-kind"], object=["thing.rsl-855pb:OWN", "thing.rsl-am-3583:OWN"],
  when=["INSPECTION"], rows=ids(R709[1], RSL_KIND, RSL_855, RSL_AM))
S("st.r709-a-1", "R709", "A. mounted on the ROBOT such that it is easily visible while standing 3 ft. (~ 100 cm) away from at least one side of the ROBOT,",
  "MUST", "ach.rsl-not-visible", "visible", item="A", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R709[2], RSL_HIDDEN, RSL_DIM))
S("st.r709-b-1", "R709", "B. connected to the “RSL” supply terminals on the roboRIO, and", "MUST", "ach.rsl-not-on-rsl-terminals",
  "connected", item="B", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R709[3], RSL_WRONG_TERMINALS))
S("st.r709-c-1", "R709", "C. if using the 855PB-B12ME522, wired for solid light operation, by placing a jumper between the “La” and “Lb” terminals on the light per Figure 8-16.",
  "MUST", "ach.rsl-855pb-without-jumper", "jumper", item="C", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R709[4], RSL_NO_JUMPER))

TAMPER_EXEMPT = {k: part(f"thing.control-{k}", n, C_SRC("R710"), (ROBOT,)) for k, n in (
    ("roborio-user-code", "user programmable code in the roboRIO"), ("spike-fuse", "fuse on a Spike H-Bridge Relay powering the compressor"),
    ("device-jumpers", "jumpers on control system devices"), ("jaguar-limit-jumpers", "limit switch jumpers on a Jaguar motor controller"),
    ("mc-integral-wires", "integral wires on motor controllers"), ("talon-data-port-cover", "Talon SRX or Talon FX data port cover"),
    ("radio-plate", "aluminum plate inside the wireless bridge"), ("pdp-terminal-cover", "PDP input terminal cover"),
    ("roborio2-sd-card", "roboRIO 2.0 SD card"), ("power-terminal-blocks", "control system power terminal blocks"))}
R710 = req("req.r710", "control system devices not tampered with, modified, or adjusted", C_SRC("R710"), ROBOT, Must.MUST_NOT,
           involves=(own(CONTROL_SYSTEM), own(DS_SOFTWARE)), excludes=tuple(own(x) for x in TAMPER_EXEMPT.values()), when=INSP,
           judged=Judge.INSPECTORS)
# READING: R710 (`patterns modified`): the parts the exceptions name (A, D, I, J, L, N, O, P, Q, S) are `excludes`; the
# kinds of work (B calibrating, C fans on controllers, E connecting at standard points, F fasteners, G thermal
# material, H labeling, K firmware, M repairs, R insulation, T tape) stay in the quote.
S("st.r710-1", "R710", "The Driver Station Software, roboRIO, PDP/PDP2.0/PDH, PCM(s)/PH(s), VRM(s)/RPM(s), RSL, 120A breaker, motor controllers, MXP devices used to control actuators per R713-C, relay modules (per R504-B), wireless bridge, PDP/PDP2.0/PDH breakers and fuses, Servo Power Module, Servo Hub, Kraken Powerpole adapter boards, and batteries shall not be tampered with, modified, or adjusted in any way (tampering includes drilling, cutting, machining, rewiring, disassembling, painting, etc.), with the following exceptions:",
  "MUST_NOT", "thing.robot", "tamper with", object=["thing.control-system:OWN", "thing.driver-station-software:OWN", "thing.rsl",
                                                      "thing.kraken-powerpole-adapter", "thing.mxp-active-device"], demand=["JUDGED"],
  exceptions=[("LEFT_OUT", "A-T")], when=["INSPECTION"], rows=ids(R710, *TAMPER_EXEMPT.values()))
S("st.r710-2", "R710", "A. User programmable code in the roboRIO may be customized. ... B. Motor controllers may be calibrated as described in owner's manuals. ... C. Fans may be attached to motor controllers and may be powered from the power input terminals. ... D. If powering the compressor, the fuse on a Spike H-Bridge Relay may be replaced with a VB3A-20A Snap-Action circuit breaker.",
  "MAY", "req.r710", "exceptions A-T (parts excluded; kinds of work in the quote)", rows=ids(R710))
S("st.r710-3", "R710", "Please note that the Driver Station Software is a separate application from the Dashboard. The Driver Station Software may not be modified, while teams are expected to customize their Dashboard code.",
  "IS", "req.r710", "note", rows=ids(R710))

RIO_POWERED_WRONG = state("ach.roborio-fed-by-outputs", "12VDC or relay/motor controller output directly connected to the roboRIO (not its 12VDC input)",
                          C_SRC("R711"), Actor.PART, involves=(ROBORIO,), judged=Judge.INSPECTORS)
R711 = limit("limit.r711", "no motor outputs to the roboRIO", C_SRC("R711"), RIO_POWERED_WRONG, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,))
S("st.r711-1", "R711", "Neither 12VDC power nor relay module or motor controller outputs shall be directly connected to the roboRIO, with the exception of the designated 12VDC input.",
  "MUST", "ach.roborio-fed-by-outputs", "connected", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R711, RIO_POWERED_WRONG))
SIGNAL_SOURCE = part("thing.control-signal-source", "source of control signals", C_SRC("R712"), (ROBOT,))
RIO_RELAY_PORT = part("thing.roborio-relay-port", "Relay port on the roboRIO", C_SRC("R712"), (ROBORIO,))
MXP_LINK = part("thing.mxp-connection", "legal MXP connection (R713)", C_SRC("R712", "R713"), (ROBORIO,))
PWM_CONTROLLED = thing("thing.pwm-controlled-devices", "servos, Servo Power Modules and PWM motor controllers", C_SRC("R712"),
                       ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (), members=(SERVO_ROT, SERVO_LIN, SPM, MC))
NIDEC_NO_DIO = state("ach.nidec-not-on-dio", "Nidec Dynamo motor controller not also connected to the roboRIO Digital I/O",
                     C_SRC("R712"), Actor.PART, involves=(NIDEC_CTRL,), judged=Judge.INSPECTORS)
R712 = (req("req.r712-relays", "relay modules controlled from roboRIO Relay ports or legal MXP", C_SRC("R712"), RELAY, Must.ONLY_THESE,
            among=(SIGNAL_SOURCE,), involves=(own(RIO_RELAY_PORT), own(MXP_LINK)), when=INSP, judged=Judge.INSPECTORS),
        req("req.r712-pwm", "servos and PWM controllers controlled from roboRIO PWM ports, a Spartan board or legal MXP", C_SRC("R712"),
            PWM_CONTROLLED, Must.ONLY_THESE, among=(SIGNAL_SOURCE,), involves=(own(ROBORIO_PWM), own(SPARTAN_PWM), own(MXP_LINK)),
            when=INSP, judged=Judge.INSPECTORS),
        limit("limit.r712-nidec", "Nidec Dynamo also connected to the roboRIO Digital I/O", C_SRC("R712"), NIDEC_NO_DIO, Measure.COUNT,
              most=Count(0), per=(Per.EACH_ROBOT,)))
# READING: R712 "PWM motor controller": a motor controller controlled by PWM; the motor controller Thing stands for it
# (a CAN controller is R714's). "They shall not be controlled by signals from any other source": the allow-lists.
S("st.r712-1", "R712", "Every relay module (per R504-B), servo, Servo Power Module, and PWM motor controller shall be connected to a corresponding port (relays to Relay ports, servos, and PWM controllers to PWM ports) on the roboRIO (either directly or through a WCP Spartan Sensor Board) or via a legal MXP connection (per R713).",
  "ONLY_THESE", "thing.relay-module", "be controlled by", among=["thing.control-signal-source"],
  object=["thing.roborio-relay-port:OWN", "thing.mxp-connection:OWN"], when=["INSPECTION"], rows=ids(R712[0], SIGNAL_SOURCE, RIO_RELAY_PORT, MXP_LINK))
S("st.r712-2", "R712", "Every relay module (per R504-B), servo, Servo Power Module, and PWM motor controller shall be connected to a corresponding port (relays to Relay ports, servos, and PWM controllers to PWM ports) on the roboRIO (either directly or through a WCP Spartan Sensor Board) or via a legal MXP connection (per R713).",
  "ONLY_THESE", "thing.pwm-controlled-devices", "be controlled by", among=["thing.control-signal-source"],
  object=["thing.roborio-pwm-port:OWN", "thing.spartan-pwm-port:OWN", "thing.mxp-connection:OWN"], when=["INSPECTION"],
  rows=ids(R712[1], PWM_CONTROLLED))
S("st.r712-3", "R712", "They shall not be controlled by signals from any other source, with the exception of the Nidec Dynamo motor controller which must also be connected to the roboRIO Digital I/O.",
  "MUST", "ach.nidec-not-on-dio", "connected", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R712[2], NIDEC_NO_DIO))

MXP_WAY = part("thing.mxp-connection-way", "way a power regulating device connects to the MXP", C_SRC("R713"), (MXP_LINK,))
MXP_PINS = part("thing.mxp-pwm-pins", "MXP PWM pins directly", C_SRC("R713"), (MXP_LINK,))
MXP_PASSIVE = part("thing.mxp-passive-conductors", "network of PASSIVE CONDUCTORS extending the PWM pins", C_SRC("R713"), (MXP_LINK,))
ACTIVE_KIND = part("thing.mxp-active-device-kind", "approved MXP ACTIVE DEVICE", C_SRC("R713"), (MXP_LINK,))
ACTIVE_LIST = {k: part(f"thing.mxp-{k}", n, C_SRC("R713"), (MXP_LINK,)) for k, n in (
    ("navx", "Kauai Labs navX MXP"), ("navx2", "Kauai Labs navX2 MXP"), ("rcal", "RCAL MXP Daughterboard"),
    ("rioduino", "REV Robotics RIOduino"), ("digit-board", "REV Robotics Digit Board"),
    ("spartan", "West Coast Products Spartan Sensor Board"), ("huskie", "Huskie Robotics HUSKIE 2.0 Board"))}
R713 = (req("req.r713-way", "MXP motor control: PWM pins, passive conductors or 1 approved ACTIVE DEVICE", C_SRC("R713"), ROBOT,
            Must.ONLY_THESE, among=(MXP_WAY,), involves=(own(MXP_PINS), own(MXP_PASSIVE), own(MXP_DEVICE)), when=INSP,
            judged=Judge.INSPECTORS),
        req("req.r713-active", "the approved ACTIVE DEVICES", C_SRC("R713"), ROBOT, Must.ONLY_THESE, among=(ACTIVE_KIND,),
            involves=tuple(own(x) for x in ACTIVE_LIST.values()), when=INSP, judged=Judge.INSPECTORS),
        limit("limit.r713-one-active", "via 1 approved ACTIVE DEVICE", C_SRC("R713"), MXP_DEVICE, Measure.COUNT, most=Count(1),
              per=(ROBORIO,)))
# READING: R713 "via 1 approved ACTIVE DEVICE": the roboRIO has one MXP port, so one per roboRIO.
S("st.r713-1", "R713", "If a motor is controlled via the MXP, its power regulating device must be connected by 1 of the following methods:",
  "ONLY_THESE", "thing.robot", "connect", among=["thing.mxp-connection-way"],
  object=["thing.mxp-pwm-pins:OWN", "thing.mxp-passive-conductors:OWN", "thing.mxp-active-device:OWN"], when=["INSPECTION"],
  rows=ids(R713[0], MXP_WAY, MXP_PINS, MXP_PASSIVE))
S("st.r713-c-1", "R713", "C. via 1 approved ACTIVE DEVICE:", "MUST", "thing.mxp-active-device", "1", item="C", measure="COUNT",
  number=num(None, "1", "items"), when=["INSPECTION"], rows=ids(R713[2]))
S("st.r713-c-2", "R713", "a. Kauai Labs navX MXP ... b. Kauai Labs navX2 MXP ... c. RCAL MXP Daughterboard ... d. REV Robotics RIOduino ... e. REV Robotics Digit Board ... f. West Coast Products Spartan Sensor Board ... g. Huskie Robotics HUSKIE 2.0 Board",
  "ONLY_THESE", "thing.robot", "approved", item="C", among=["thing.mxp-active-device-kind"],
  object=[f"{x.id}:OWN" for x in ACTIVE_LIST.values()], when=["INSPECTION"], rows=ids(R713[1], ACTIVE_KIND, *ACTIVE_LIST.values()))
S("st.r713-2", "R713", "A PASSIVE CONDUCTOR is any device or circuit whose capability is limited to the conduction and/or static regulation of the electrical energy applied to it ... An ACTIVE DEVICE is any device capable of dynamically controlling and/or converting a source of electrical energy by the application of external electrical stimulus.",
  "IS", "thing.mxp-passive-conductors", "definitions", rows=ids(MXP_PASSIVE, ACTIVE_KIND))

CAN_MC = part("thing.can-motor-controller", "CAN motor controller", C_SRC("R714"), (MC,))
CAN_BOTH = state("ach.can-mc-pwm-and-can", "CAN motor controller wired for both PWM and CAN", C_SRC("R714"), Actor.PART,
                 involves=(CAN_MC,), judged=Judge.INSPECTORS)
CAN_PATH = part("thing.can-control-path", "control path of a CAN device", C_SRC("R714"), (ROBOT,))
CAN_PWM = part("thing.can-path-pwm", "PWM wired per R713", C_SRC("R714"), (CAN_PATH,))
CAN_BUS = part("thing.can-path-roborio-can-bus", "roboRIO built-in CAN bus (directly or daisy-chained)", C_SRC("R714", "R715"), (CAN_PATH,))
CANIVORE = part("thing.canivore", "CTR Electronics CANivore USB-to-CAN adapter (P/N 21-678682, WCP-1522)", C_SRC("R717"), (CAN_PATH,))
R714 = (req("req.r714", "CAN motor controllers enabled from the roboRIO via PWM or CAN", C_SRC("R714", "R717"), CAN_MC, Must.ONLY_THESE,
            among=(CAN_PATH,), involves=(own(CAN_PWM), own(CAN_BUS), own(CANIVORE)), when=INSP, judged=Judge.INSPECTORS),
        limit("limit.r714-not-both", "not both PWM and CAN on the same device", C_SRC("R714"), CAN_BOTH, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,)))
PCM_PH_HUB = thing("thing.pcm-ph-servo-hub", "PCM, PH, and Servo Hub", C_SRC("R715"), ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (),
                   members=(PCTRL, SERVO_HUB))
R715 = req("req.r715", "PCM, PH and Servo Hub controlled via the roboRIO built-in CAN", C_SRC("R715"), PCM_PH_HUB, Must.ONLY_THESE,
           among=(CAN_PATH,), involves=(own(CAN_BUS),), when=INSP, judged=Judge.INSPECTORS)
CAN_BLOCKER = state("ach.can-interfering-device", "device that interferes with, alters, or blocks CAN communications", C_SRC("R716"),
                    Actor.PART, involves=(COMPONENT,), judged=Judge.INSPECTORS)
R716 = limit("limit.r716", "no device altering the CAN bus", C_SRC("R716"), CAN_BLOCKER, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,))
# READING: R717 only permits (a CANivore adds CAN bus connections; its box: it satisfies R714): the CANivore is a member
# of R714's list (`patterns permits`); R715 keeps the built-in CAN for PCM, PH and Servo Hub.
S("st.r714-1", "R714", "Each CAN motor controller must be controlled with enable/disable inputs sourced from the roboRIO and passed via either a PWM (wired per R713) or CAN bus (either directly or daisy-chained via another CAN bus device) signal",
  "ONLY_THESE", "thing.can-motor-controller", "be controlled via", among=["thing.can-control-path"],
  object=["thing.can-path-pwm:OWN", "thing.can-path-roborio-can-bus:OWN"], when=["INSPECTION"],
  rows=ids(R714[0], CAN_MC, CAN_PATH, CAN_PWM, CAN_BUS))
S("st.r714-2", "R714", "but both shall not be wired simultaneously on the same device.", "MUST", "ach.can-mc-pwm-and-can", "both",
  measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R714[1], CAN_BOTH))
S("st.r714-3", "R714", "As long as the CAN bus is wired legally so that the heartbeat from the roboRIO is maintained, all closed loop control features of the CAN motor controller may be used. ... “Wired directly” includes via any series of PASSIVE CONDUCTORS",
  "IS", "req.r714", "notes", rows=ids(R714[0]))
S("st.r715-1", "R715", "Each PCM, PH, and Servo Hub must be controlled with signal inputs sourced from the roboRIO and passed via a CAN bus connection from the built-in CAN on the roboRIO (either directly or daisy-chained via another CAN bus device).",
  "ONLY_THESE", "thing.pcm-ph-servo-hub", "be controlled via", among=["thing.can-control-path"],
  object=["thing.can-path-roborio-can-bus:OWN"], when=["INSPECTION"], rows=ids(R715, PCM_PH_HUB))
S("st.r716-1", "R716", "No device that interferes with, alters, or blocks communications among the roboRIO and the PDP/PDH, PCMs/PHs, and/or CAN motor controllers on the bus will be permitted.",
  "MUST", "ach.can-interfering-device", "permitted", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R716, CAN_BLOCKER))
S("st.r716-2", "R716", "Only 1 wire should be inserted into each Weidmuller CAN connector terminal.", "IS", "limit.r716", "advice",
  scope="OUT_NOT_A_RULE")
S("st.r717-1", "R717", "Additional CAN bus connections may be added to the roboRIO using the CTR Electronics CANivoreTM (P/N 21-678682, WCP-1522) USB-to-CAN adapter.",
  "MAY", "thing.can-motor-controller", "CANivore", among=["thing.can-control-path"], object=["thing.canivore:OWN"],
  rows=ids(R714[0], CANIVORE))
S("st.r717-2", "R717", "Any additional CAN bus added in this manner satisfies the requirements of R714 (i.e. you may connect motor controllers to this additional bus).",
  "IS", "req.r714", "CANivore bus satisfies R714", rows=ids(R714[0]))

# ---------------------------------------------------------------- 8.8 Pneumatic System (R801-R814)
S88 = section("8.8", 108, "In order to maintain safety, the rules in this section apply at all times while at the event, not just while the ROBOT is on the FIELD for MATCHES.")
N_SRC = lambda *k: tuple(R(x) for x in k) + (S88,)
PNEU = part("thing.pneumatic-system", "pneumatic circuit", N_SRC("R801"), (ROBOT,))
HIGH_SIDE = part("thing.pneumatic-high-pressure-side", "high-pressure circuit upstream from the regulator", N_SRC("R809"), (PNEU,))
WORK_SIDE = part("thing.pneumatic-working-side", "circuit downstream of the primary relieving regulator", N_SRC("R802", "R808"), (PNEU,))
PNEU_KIND = part("thing.pneumatic-part-kind", "pneumatic part", N_SRC("R801", "R804"), (PNEU,))
_pk = lambda k, n, *src, sides=(PNEU,): part(f"thing.pneumatic-{k}", n, N_SRC(*src), sides)
VENT_PLUG = _pk("vent-plug", "pressure vent plug valve", "R804", "R805", "R813", sides=(HIGH_SIDE,))
RELIEF = _pk("relief-valve", "pressure relief valve", "R804", "R805", "R811", sides=(HIGH_SIDE,))
VALVE_PORT_THREAD = _pk("solenoid-valve-threaded-port", "solenoid valve NPT, BSPP or BSPT port", "R804", sides=(VALVE,))
VALVE_PORT_QC = _pk("solenoid-valve-quick-connect", "solenoid valve integrated quick connect tubing connection", "R804", sides=(VALVE,))
VALVE_PORTS = thing("thing.solenoid-valve-ports", "solenoid valve ports", N_SRC("R804"), ThingKind.GROUPING, Belonging.EACH_ROBOT,
                    NA, (), members=(VALVE_PORT_THREAD, VALVE_PORT_QC))
TUBING = _pk("tubing", "pneumatic tubing", "R804", "R803", sides=(HIGH_SIDE, WORK_SIDE))
GAUGE = _pk("pressure-gauge", "pressure gauge", "R804", "R805", "R810", sides=(HIGH_SIDE, WORK_SIDE))
STORED_GAUGE = _pk("stored-pressure-gauge", "stored pressure gauge (upstream of the regulator)", "R805", "R810", sides=(HIGH_SIDE,))
WORKING_GAUGE = _pk("working-pressure-gauge", "working pressure gauge (downstream of the regulator)", "R805", "R810", sides=(WORK_SIDE,))
FITTINGS = _pk("transducers-flow-valves-manifolds-fittings", "pressure transducers, needle valves, manifolds, connecting fittings",
               "R804", sides=(HIGH_SIDE, WORK_SIDE))
CHECK_VALVE = _pk("check-quick-exhaust-valve", "check and quick exhaust valves", "R804")
SHUTOFF = _pk("shutoff-valve", "shutoff valve relieving downstream pressure when closed", "R804")
REGULATOR = _pk("pressure-regulator", "pressure regulator", "R804", "R808")
PRIMARY_REG = _pk("primary-regulator", "primary adjustable, relieving, working pressure regulator", "R805", "R808")
CYLINDER = _pk("cylinder-actuator", "pneumatic cylinders, linear actuators, and rotary actuators", "R804", "R803", sides=(WORK_SIDE,))
TANK = _pk("storage-tank", "pneumatic storage tank", "R804", "R809", sides=(HIGH_SIDE,))
WHITE_CLIPPARD = _pk("white-clippard-tank", "white Clippard tank P/N AVT-PP-41", "R804", sides=(HIGH_SIDE,))
FILTER = _pk("filter", "debris or coalescing (water) filter", "R804", "R809", sides=(HIGH_SIDE, WORK_SIDE))
VENTURI = _pk("venturi-valve", "Venturi valve (high-pressure side)", "R804")
NASON = _pk("nason-pressure-switch", "Nason pressure switch P/N SM-2B-115R/443", "R805", "R812", sides=(HIGH_SIDE,))
REV_SENSOR = _pk("rev-analog-pressure-sensor", "REV Robotics Analog Pressure Sensor P/N REV-11-1107", "R805", "R812", sides=(HIGH_SIDE,))
PNEU_MEMBERS = (VENT_PLUG, RELIEF, VALVE, TUBING, GAUGE, FITTINGS, CHECK_VALVE, SHUTOFF, REGULATOR, CYLINDER, TANK, COMPRESSOR,
                FILTER, VENTURI, NASON, REV_SENSOR)
PNEU_COMPONENTS = thing("thing.pneumatic-components", "pneumatic COMPONENTS", N_SRC("R805"), ThingKind.GROUPING, Belonging.EACH_ROBOT,
                        NA, (), members=PNEU_MEMBERS)
R804 = req("req.r804", "only these pneumatic items (R801, R804)", N_SRC("R801", "R804"), ROBOT, Must.ONLY_THESE, among=(PNEU_KIND,),
           involves=tuple(own(x) for x in PNEU_MEMBERS), excludes=(own(WHITE_CLIPPARD),), when=ALW, judged=Judge.INSPECTORS)
R804_LIMITS = {
    "c": limit("limit.r804-c-ports", "solenoid valve ports: max 1/8 in. NPT/BSPP/BSPT or 1/4 in. OD quick connect", N_SRC("R804"),
               VALVE_PORTS, Measure.DIAMETER, most=inch(Fraction(1, 8)), basis=STATED, only=(VALVE_PORT_THREAD,),
               or_meets=(Bound(basis=STATED, least=UNB, most=inch(Fraction(1, 4)), edges=Edges.ALLOWED, only=(VALVE_PORT_QC,)),),
               when=ALW),
    "d": limit("limit.r804-d-tubing", "tubing max 1/4 in. outside diameter (nominal)", N_SRC("R804"), TUBING, Measure.DIAMETER,
               most=inch(Fraction(1, 4)), basis=STATED, when=ALW),
    "h": limit("limit.r804-h-regulator", "regulators adjusted to no more than 60 psi", N_SRC("R804"), REGULATOR, Measure.PRESSURE,
               most=Pressure(60, "psi"), basis=Basis.SETTING, when=ALW),
    "b-flow": limit("limit.r804-b-relief-flow", "relief valve capable of relieving at least 1 scfm", N_SRC("R804"), RELIEF,
                    Measure.FLOW, least=Flow(1, "scfm"), basis=STATED, when=ALW),
    "b-set": limit("limit.r811-relief-setting", "relief valve set to release at 125 psi", N_SRC("R804", "R811"), RELIEF,
                   Measure.PRESSURE, least=Pressure(125, "psi"), most=Pressure(125, "psi"), basis=Basis.SETTING, when=ALW),
}
# READING: R801 ("no pneumatic parts other than those explicitly permitted in this section") and R804's list are one
# allow-list citing both; J "with the exception of white Clippard tanks" comes off the list (`excludes`); the box's
# devices that "are not considered pneumatic devices" are simply not listed. R804-B's box (functionally equivalent:
# preset or adjustable to 125 psi, relieving 1 scfm) and R811 ("release air at 125 psi") bound one setting: one Limit
# citing both. C's two port kinds: one Limit on a group, a Bound per kind (`patterns port`).
S("st.r801-1", "R801", "To satisfy multiple constraints associated with safety, consistency, inspection, and constructive innovation, no pneumatic parts other than those explicitly permitted in this section shall be used on the ROBOT.",
  "ONLY_THESE", "thing.robot", "pneumatic parts", among=["thing.pneumatic-part-kind"], when=["ALWAYS"], rows=ids(R804, PNEU_KIND, PNEU))
S("st.r804-1", "R804", "The only pneumatic system items permitted on ROBOTS include the following items:", "ONLY_THESE", "thing.robot",
  "pneumatic items", among=["thing.pneumatic-part-kind"], object=[f"{x.id}:OWN" for x in PNEU_MEMBERS],
  exceptions=[("LEFT_OUT", "white Clippard tanks P/N AVT-PP-41")], when=["ALWAYS"],
  rows=ids(R804, VENT_PLUG, RELIEF, TUBING, GAUGE, FITTINGS, CHECK_VALVE, SHUTOFF, REGULATOR, CYLINDER, TANK, WHITE_CLIPPARD, FILTER, VENTURI))
S("st.r804-b-1", "R804", "To be considered functionally equivalent the valve must be preset or adjustable to 125 psi (~862 kPA, 8.6 Bar) and capable of relieving at least 1 scfm (~472 cm3/s).",
  "MUST", "thing.pneumatic-relief-valve", "relieve", item="B", measure="FLOW", number=num("1", None, "scfm"), when=["ALWAYS"],
  rows=ids(R804_LIMITS["b-flow"]))
S("st.r804-b-2", "R804", "To be considered functionally equivalent the valve must be preset or adjustable to 125 psi", "MUST",
  "thing.pneumatic-relief-valve", "set", item="B", measure="PRESSURE", number=num("125", "125", "psi"), when=["ALWAYS"],
  rows=ids(R804_LIMITS["b-set"]))
S("st.r804-c-1", "R804", "C. solenoid valves with a maximum ⅛ in. (nominal, ~3 mm) NPT, BSPP, or BSPT port diameter or integrated quick connect ¼ in. (nominal, ~6mm) outside diameter tubing connection,",
  "MUST", "thing.solenoid-valve-ports", "port diameter", item="C", measure="DIAMETER", number=num(None, "1/8", "in"), when=["ALWAYS"],
  rows=ids(R804_LIMITS["c"], VALVE_PORTS, VALVE_PORT_THREAD, VALVE_PORT_QC))
S("st.r804-d-1", "R804", "D. additional pneumatic tubing, with a maximum ¼ in. (nominal, ~6 mm) outside diameter,", "MUST",
  "thing.pneumatic-tubing", "outside diameter", item="D", measure="DIAMETER", number=num(None, "1/4", "in"), when=["ALWAYS"],
  rows=ids(R804_LIMITS["d"]))
S("st.r804-h-1", "R804", "H. pressure regulators with the maximum outlet pressure adjusted to no more than 60 psi (~413 kPa, 4.1 Bar),",
  "MUST", "thing.pneumatic-pressure-regulator", "adjusted", item="H", measure="PRESSURE", number=num(None, "60", "psi"),
  when=["ALWAYS"], rows=ids(R804_LIMITS["h"]))
S("st.r804-2", "R804", "The following devices are not considered pneumatic devices and are not subject to pneumatic rules (though they must satisfy all other rules):",
  "IS", "req.r804", "not pneumatic devices (not listed)", rows=ids(R804))

HP_ITEM = _pk("item-upstream", "pneumatic item not downstream of the primary relieving regulator", "R802", sides=(HIGH_SIDE,))
LP_ITEM = _pk("item-downstream", "pneumatic item installed downstream of the primary relieving regulator", "R802", sides=(WORK_SIDE,))
NOT_COTS_PNEU = state("ach.pneumatic-item-not-cots", "pneumatic item that is not a COTS pneumatic device", N_SRC("R802"), Actor.PART,
                      involves=(PNEU_COMPONENTS,), judged=Judge.INSPECTORS)
R802 = (limit("limit.r802-cots", "all pneumatic items COTS", N_SRC("R802"), NOT_COTS_PNEU, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r802-a", "rated for at least 125 psi", N_SRC("R802"), HP_ITEM, Measure.PRESSURE, least=Pressure(125, "psi"),
              basis=STATED, when=ALW),
        limit("limit.r802-b", "downstream of the primary regulator: rated for at least 70 psi", N_SRC("R802"), LP_ITEM,
              Measure.PRESSURE, least=Pressure(70, "psi"), basis=STATED, when=ALW))
# READING: R802 "either: A. rated ... at least 125psi, or B. installed downstream of the primary relieving regulator,
# and rated ... at least 70psi": two Limits with complementary places (an item downstream meets B; any other item
# needs A); the place is the side of the circuit the item is part_of (`patterns after the regulator`).
S("st.r802-1", "R802", "All pneumatic items must be COTS pneumatic devices", "MUST", "ach.pneumatic-item-not-cots", "COTS",
  measure="COUNT", number=num(None, "0", "items"), object=["thing.pneumatic-components"], when=["ALWAYS"], rows=ids(R802[0], NOT_COTS_PNEU))
S("st.r802-a-1", "R802", "A. rated by their manufacturers for pressure of at least 125psi (~862 kPa, 8.6 Bar), or", "MUST",
  "thing.pneumatic-item-upstream", "rated", item="A", measure="PRESSURE", number=num("125", None, "psi"),
  exceptions=[("ELSEWHERE", "B: downstream of the primary relieving regulator")], object=["thing.pneumatic-high-pressure-side"], when=["ALWAYS"], rows=ids(R802[1], HP_ITEM))
S("st.r802-b-1", "R802", "B. installed downstream of the primary relieving regulator (see R809), and rated for pressure of at least 70psi (~483 kPa, 4.8 Bar)",
  "MUST", "thing.pneumatic-item-downstream", "rated", item="B", measure="PRESSURE", number=num("70", None, "psi"),
  conditions=[("PLACE", "installed downstream of the primary relieving regulator")], when=["ALWAYS"], rows=ids(R802[2], LP_ITEM, WORK_SIDE))
S("st.r802-2", "R802", "Any pressure specification such as “working,” “operating,” “maximum,” etc. may be used to satisfy the requirements of this rule. ... It is recommended that all pneumatic items be rated by their manufacturers for a working pressure of at least 60 psi",
  "IS", "limit.r802-a", "any maker's pressure specification (STATED_BY_MAKER)", rows=ids(R802[1]))

R803 = req("req.r803", "pneumatic COMPONENTS used unaltered", N_SRC("R803"), ROBOT, Must.MUST_NOT, involves=(own(PNEU_COMPONENTS),),
           excludes=(own(TUBING), own(_pk("device-wiring", "wiring for pneumatic devices", "R803")),
                     own(_pk("cylinder-mounting-pin", "mounting pin of a pneumatic cylinder", "R803", sides=(CYLINDER,)))),
           when=ALW, judged=Judge.INSPECTORS)
S("st.r803-1", "R803", "All pneumatic COMPONENTS must be used in their original, unaltered condition. Exceptions are as follows:", "MUST_NOT",
  "thing.robot", "alter", object=["thing.pneumatic-components:OWN"], demand=["JUDGED"], exceptions=[("LEFT_OUT", "A-E")],
  when=["ALWAYS"], rows=ids(R803, "thing.pneumatic-device-wiring", "thing.pneumatic-cylinder-mounting-pin"))
S("st.r803-2", "R803", "A. tubing may be cut, ... B. wiring for pneumatic devices may be modified to interface with the control system, ... C. assembling and connecting pneumatic COMPONENTS using the pre-existing threads, mounting brackets, quick-connect fittings, etc., ... D. removing the mounting pin from a pneumatic cylinder, provided the cylinder itself is not modified, and ... E. labeling applied to indicate device purpose, connectivity, functional performance, etc.",
  "MAY", "req.r803", "exceptions (parts excluded; kinds of work in the quote)", rows=ids(R803))

_if_pneu = (Measured(subject=PNEU_COMPONENTS, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,), least=Count(1),
                     most=UNB, edges=Edges.ALLOWED),)
PRESSURE_SENSE = thing("thing.pressure-switch-or-sensor", "Nason pressure switch and/or REV Analog Pressure Sensor", N_SRC("R805"),
                       ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (), members=(NASON, REV_SENSOR))
R805 = {k: limit(f"limit.r805-{k}", lbl, N_SRC("R805", *extra), subj, Measure.COUNT, least=Count(1), most=most,
                 per=(Per.EACH_ROBOT,), conditions=_if_pneu, when=ALW)
        for k, lbl, subj, most, extra in (
            ("a-compressor", "1 compressor (if pneumatics used)", COMPRESSOR, Count(1), ("R806",)),
            ("b-relief", "a pressure relief valve", RELIEF, UNB, ()), ("c-switch", "a pressure switch and/or sensor", PRESSURE_SENSE, UNB, ()),
            ("d-vent", "at least 1 pressure vent plug", VENT_PLUG, UNB, ()),
            ("e-stored-gauge", "stored pressure gauge", STORED_GAUGE, UNB, ("R810",)),
            ("e-working-gauge", "working pressure gauge", WORKING_GAUGE, UNB, ("R810",)),
            ("f-regulator", "1 primary working pressure regulator", PRIMARY_REG, Count(1), ("R808",)))}
# READING: R805 "If pneumatic COMPONENTS are used": each required item a Limit COUNT least 1 with that condition;
# R806 "its 1 onboard compressor" and R808 "a single primary ... regulator" restate A and F's counts: the same rows
# cite them (one bound in two rules).
for _k, _it, _q in (("a-compressor", "A", "A. 1 FIRST Robotics Competition legal compressor (per R806),"),
                    ("b-relief", "B", "B. a pressure relief valve (per R804-B) connected and calibrated (per R811),"),
                    ("c-switch", "C", "C. a Nason pressure switch (P/N SM-2B-115R/443) and/or REV Robotics Analog Pressure Sensor (P/N REV-11-1107) connected and wired per R812,"),
                    ("d-vent", "D", "D. at least 1 pressure vent plug plumbed (per R813),"),
                    ("e-stored-gauge", "E", "E. stored pressure gauge and working pressure gauge (per R810), and"),
                    ("e-working-gauge", "E", "E. stored pressure gauge and working pressure gauge (per R810), and"),
                    ("f-regulator", "F", "F. 1 primary working pressure regulator (per R808).")):
    S(f"st.r805-{_k}", "R805", "If pneumatic COMPONENTS are used, the following items are required as part of the pneumatic circuit and must be used in accordance with this section, as illustrated in Figure 8-17. ... " + _q,
      "MUST", R805[_k].subject.id, "required", item=_it, measure="COUNT",
      number=num("1", "1" if _k in ("a-compressor", "f-regulator") else None, "items"),
      conditions=[("AMOUNT", "If pneumatic COMPONENTS are used")], when=["ALWAYS"],
      rows=ids(R805[_k], *([PRESSURE_SENSE, NASON, REV_SENSOR] if _k == "c-switch" else []),
               *([STORED_GAUGE] if _k == "e-stored-gauge" else []), *([WORKING_GAUGE] if _k == "e-working-gauge" else []),
               *([PRIMARY_REG] if _k == "f-regulator" else [])))

AIR_ELSEWHERE = state("ach.air-not-from-onboard-compressor", "compressed air on the ROBOT not provided by its onboard compressor",
                      N_SRC("R806"), Actor.PART, involves=(PNEU,), judged=Judge.INSPECTORS)
R806 = (limit("limit.r806-source", "compressed air from the ROBOT compressor only", N_SRC("R806"), AIR_ELSEWHERE, Measure.COUNT,
              most=Count(0), per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r806-flow", "compressor nominal 1.1 cfm @ 12VDC at any pressure", N_SRC("R806"), COMPRESSOR, Measure.FLOW,
              most=Flow(Fraction(11, 10), "cfm"), basis=STATED, when=ALW,
              conditions=(Measured(subject=COMPRESSOR, measure=Measure.VOLTAGE, basis=STATED, per=(Per.EACH_ITEM,),
                                   least=Voltage(12), most=Voltage(12), edges=Edges.ALLOWED),)))
S("st.r806-1", "R806", "Throughout an event, compressed air on the ROBOT must be provided by its 1 onboard compressor only.", "MUST",
  "ach.air-not-from-onboard-compressor", "provided", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R806[0], AIR_ELSEWHERE, R805["a-compressor"]))
S("st.r806-2", "R806", "Compressor specifications must not exceed nominal 1.1 cfm (~519 cm3/s) flow rate @ 12VDC at any pressure.",
  "MUST", "thing.compressor", "flow", measure="FLOW", number=num(None, "1.1", "cfm"), conditions=[("AMOUNT", "@ 12VDC at any pressure")],
  when=["ALWAYS"], rows=ids(R806[1]))
S("st.r806-3", "R806", "A ROBOT’S compressor may be substituted by another compressor, but a ROBOT may only have 1 designated compressor at a time, and all compressed air on the ROBOT must be sourced from a single compressor. ... Note: Viair C-series compressors, which have a max working pressure of 120 PSI, are rated for intermittent pressures greater than 125 PSI and therefore meet the requirements of this rule.",
  "IS", "limit.r806-source", "notes", rows=ids(R806[0]))
OFFBOARD_AIR = state("ach.stored-air-off-board", "stored air pressure intended for the ROBOT located off-board", N_SRC("R807"),
                     Actor.ROBOT, judged=Judge.INSPECTORS)
R807 = (limit("limit.r807", "stored air pressure no greater than 120 psi", N_SRC("R807"), HIGH_SIDE, Measure.PRESSURE,
              most=Pressure(120, "psi"), when=ALW),
        req("req.r807-off-board", "no stored air intended for the ROBOT off-board", N_SRC("R807"), ROBOT, Must.MUST_NOT,
            demands=(ins(OFFBOARD_AIR),), when=ALW, judged=Judge.INSPECTORS))
S("st.r807-1", "R807", "Stored air pressure on the ROBOT must be no greater than 120 psi (~827 kPa, 8.2 Bar).", "MUST",
  "thing.pneumatic-high-pressure-side", "pressure", measure="PRESSURE", number=num(None, "120", "psi"), when=["ALWAYS"], rows=ids(R807[0]))
S("st.r807-2", "R807", "No stored air pressure intended for the ROBOT may be located off-board the ROBOT.", "MUST_NOT", "thing.robot",
  "store off-board", object=["ach.stored-air-off-board"], demand=["STATE"], when=["ALWAYS"], rows=ids(R807[1], OFFBOARD_AIR))
R808 = limit("limit.r808", "working air pressure no greater than 60 psi", N_SRC("R808"), WORK_SIDE, Measure.PRESSURE,
             most=Pressure(60, "psi"), when=ALW)
S("st.r808-1", "R808", "Working air pressure (air pressure used to actuate devices) on the ROBOT must be no greater than 60 psi (~413 kPa, 4.1 Bar)",
  "MUST", "thing.pneumatic-working-side", "pressure", measure="PRESSURE", number=num(None, "60", "psi"), when=["ALWAYS"], rows=ids(R808))
S("st.r808-2", "R808", "and must be provided through a single primary adjustable, relieving, pressure regulator. Additional regulators may be located downstream of the single primary regulator.",
  "MUST", "thing.pneumatic-primary-regulator", "single", measure="COUNT", number=num("1", "1", "items"), when=["ALWAYS"],
  rows=ids(R805["f-regulator"]))
R809 = req("req.r809", "only these devices upstream from the regulator", N_SRC("R809"), HIGH_SIDE, Must.ONLY_THESE, among=(PNEU_KIND,),
           involves=tuple(own(x) for x in (COMPRESSOR, RELIEF, NASON, REV_SENSOR, VENT_PLUG, GAUGE, TANK, TUBING, FITTINGS, FILTER)),
           when=ALW, judged=Judge.INSPECTORS)
S("st.r809-1", "R809", "Only the compressor, relief valve, pressure switch, pressure vent plug, pressure gauge, storage tanks, tubing, pressure transducers, filters, and connecting fittings may be in the high-pressure pneumatic circuit upstream from the regulator.",
  "ONLY_THESE", "thing.pneumatic-high-pressure-side", "hold", among=["thing.pneumatic-part-kind"], when=["ALWAYS"], rows=ids(R809))
S("st.r809-2", "R809", "It is recommended that all COMPONENTS in the high-pressure pneumatic circuit upstream from the regulator be rated for at least 115 psi (~793 kPa, 7.9 Bar) working pressure.",
  "IS", "req.r809", "recommendation", scope="OUT_NOT_A_RULE")
GAUGE_HIDDEN = state("ach.gauge-not-visible", "pressure gauge not in an easily visible location", N_SRC("R810"), Actor.PART,
                     involves=(GAUGE,), judged=Judge.INSPECTORS)
GAUGE_UNITS = state("ach.gauge-not-psi-kpa-bar", "pressure gauge not showing psi, kPa, or Bar", N_SRC("R810"), Actor.PART,
                    involves=(GAUGE,), judged=Judge.INSPECTORS)
R810 = (limit("limit.r810-visible", "pressure gauges easily visible", N_SRC("R810"), GAUGE_HIDDEN, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r810-units", "gauges show psi, kPa, or Bar", N_SRC("R810"), GAUGE_UNITS, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,), when=ALW))
S("st.r810-1", "R810", "Pressure gauges must be placed in easily visible locations upstream and downstream of the regulator to display the stored and working pressures, respectively.",
  "MUST", "ach.gauge-not-visible", "visible", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R810[0], GAUGE_HIDDEN, STORED_GAUGE, WORKING_GAUGE))
S("st.r810-2", "R810", "Pressure gauges must show pressure in psi, kPa, or Bar.", "MUST", "ach.gauge-not-psi-kpa-bar", "show",
  measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"], rows=ids(R810[1], GAUGE_UNITS))
RELIEF_LOOSE = state("ach.relief-valve-not-at-compressor", "relief valve not attached directly or by legal hard fittings to the compressor output port",
                     N_SRC("R811"), Actor.PART, involves=(RELIEF,), judged=Judge.INSPECTORS)
R811 = limit("limit.r811-attached", "relief valve attached at the compressor", N_SRC("R811"), RELIEF_LOOSE, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,), when=ALW)
S("st.r811-1", "R811", "The relief valve must be attached directly to the compressor or attached by legal hard fittings (e.g. brass, nylon, etc.) connected to the compressor output port.",
  "MUST", "ach.relief-valve-not-at-compressor", "attached", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R811, RELIEF_LOOSE))
S("st.r811-2", "R811", "Teams are required to check and/or adjust the relief valve to release air at 125 psi (~862 kPa, 7.9 Bar).", "MUST",
  "thing.pneumatic-relief-valve", "release at", measure="PRESSURE", number=num("125", "125", "psi"), when=["ALWAYS"],
  rows=ids(R804_LIMITS["b-set"]))
S("st.r811-3", "R811", "The valve may or may not have been calibrated prior to being supplied to teams.", "IS", "limit.r811-relief-setting",
  "note", rows=ids(R804_LIMITS["b-set"]))
# READING: R811 prints "125 psi (~862 kPa, 7.9 Bar)" where R804's box prints "(~862 kPA, 8.6 Bar)" for the same 125
# psi: a metric conversion only (skipped); 7.9 Bar is not 125 psi (a manual error, reported).
SWITCH_LOW = state("ach.pressure-switch-not-high-side", "pressure switch not on the high-pressure side", N_SRC("R812"), Actor.PART,
                   involves=(PRESSURE_SENSE,), judged=Judge.INSPECTORS)
NASON_WIRING = state("ach.nason-wired-otherwise", "Nason switch not wired directly to the PCM/PH switch input (or the roboRIO with a relay, programmed)",
                     N_SRC("R812"), Actor.PART, involves=(NASON,), judged=Judge.INSPECTORS)
REV_WIRING = state("ach.rev-sensor-wired-otherwise", "REV sensor not wired directly to analog input 0 of the PH controlling the compressor",
                   N_SRC("R812"), Actor.PART, involves=(REV_SENSOR,), judged=Judge.INSPECTORS)
PH_FIRMWARE = _pk("ph-firmware", "Pneumatic Hub firmware", "R812", sides=(PRD["ph"],))
R812 = (limit("limit.r812-high-side", "pressure switch on the high-pressure side", N_SRC("R812"), SWITCH_LOW, Measure.COUNT,
              most=Count(0), per=(Per.EACH_ROBOT,), when=ALW),
        req("req.r812-kind", "pressure switch either Nason and/or REV sensor", N_SRC("R812"), ROBOT, Must.ONLY_THESE,
            among=(PRESSURE_SENSE,), involves=(own(NASON), own(REV_SENSOR)), when=ALW, judged=Judge.INSPECTORS),
        limit("limit.r812-a-wiring", "Nason switch wired as described", N_SRC("R812"), NASON_WIRING, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r812-b-wiring", "REV sensor wired as described", N_SRC("R812"), REV_WIRING, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r812-b-firmware", "PH firmware 22.0.2 or newer with the REV sensor", N_SRC("R812"), PH_FIRMWARE, Measure.VERSION,
              least=Version(22, 0, 2), when=ALW,
              conditions=(Measured(subject=REV_SENSOR, measure=Measure.COUNT, basis=Basis.MEASURED, per=(Per.EACH_ROBOT,),
                                   least=Count(1), most=UNB, edges=Edges.ALLOWED),)))
S("st.r812-1", "R812", "The pressure switch must be connected to the high-pressure side of the pneumatic circuit (i.e. prior to the pressure regulator) to sense the stored pressure of the circuit.",
  "MUST", "ach.pressure-switch-not-high-side", "connected", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R812[0], SWITCH_LOW))
S("st.r812-2", "R812", "It must be either:", "ONLY_THESE", "thing.robot", "pressure switch", among=["thing.pressure-switch-or-sensor"],
  object=["thing.pneumatic-nason-pressure-switch:OWN", "thing.pneumatic-rev-analog-pressure-sensor:OWN"], when=["ALWAYS"], rows=ids(R812[1]))
S("st.r812-a-1", "R812", "The 2 wires from the pressure switch must be connected directly to the pressure switch input of the PCM/PH controlling the compressor or, if controlled using the roboRIO and a relay, to the roboRIO. If connected to the roboRIO, the roboRIO must be programmed to sense the state of the switch and operate the relay module that powers the compressor to prevent over-pressuring the system.",
  "MUST", "ach.nason-wired-otherwise", "wired", item="A", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R812[2], NASON_WIRING))
S("st.r812-b-1", "R812", "The analog output of the sensor must be connected directly to analog input 0 of the PH (with firmware version 22.0.2 or newer) controlling the compressor.",
  "MUST", "ach.rev-sensor-wired-otherwise", "wired", item="B", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R812[3], REV_WIRING))
S("st.r812-b-2", "R812", "with firmware version 22.0.2 or newer", "MUST", "thing.pneumatic-ph-firmware", "version", item="B",
  measure="VERSION", number=num("22.0.2", None, "version"), conditions=[("AMOUNT", "the REV Robotics sensor used")], when=["ALWAYS"],
  rows=ids(R812[4], PH_FIRMWARE))
S("st.r812-3", "R812", "The REV Robotics Analog Pressure Sensor may only be used with PH compressor control and may not be used with PCM compressor control.",
  "IS", "limit.r812-b-wiring", "PH only (in the wiring state)", rows=ids(R812[3]))
VENT_SLOW = state("ach.vent-plug-not-venting-all", "vent plug that does not vent all stored pressure in a reasonable time", N_SRC("R813"),
                  Actor.PART, involves=(VENT_PLUG,), judged=Judge.INSPECTORS)
VENT_HIDDEN = state("ach.vent-plug-not-accessible", "vent plug not visible and easily accessible", N_SRC("R813"), Actor.PART,
                    involves=(VENT_PLUG,), judged=Judge.INSPECTORS)
R813 = (limit("limit.r813-a", "vent plug relieves all stored pressure", N_SRC("R813"), VENT_SLOW, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,), when=ALW),
        limit("limit.r813-b", "vent plug visible and easily accessible", N_SRC("R813"), VENT_HIDDEN, Measure.COUNT, most=Count(0),
              per=(Per.EACH_ROBOT,), when=ALW))
S("st.r813-a-1", "R813", "A. connected to the pneumatic circuit such that, when manually operated, it will vent to the atmosphere to relieve all stored pressure in a reasonable amount of time and",
  "MUST", "ach.vent-plug-not-venting-all", "vent", item="A", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"],
  rows=ids(R813[0], VENT_SLOW))
S("st.r813-b-1", "R813", "B. placed on the ROBOT so that it is visible and easily accessible.", "MUST", "ach.vent-plug-not-accessible",
  "visible", item="B", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"], rows=ids(R813[1], VENT_HIDDEN))
OUTPUTS_COMBINED = state("ach.solenoid-outputs-combined", "output air of multiple solenoid valves combined", N_SRC("R814"), Actor.PART,
                         involves=(VALVE,), judged=Judge.INSPECTORS)
R814 = limit("limit.r814", "solenoid outputs not combined", N_SRC("R814"), OUTPUTS_COMBINED, Measure.COUNT, most=Count(0),
             per=(Per.EACH_ROBOT,), when=ALW)
S("st.r814-1", "R814", "The output air from multiple solenoid valves must not be combined.", "MUST", "ach.solenoid-outputs-combined",
  "combined", measure="COUNT", number=num(None, "0", "items"), when=["ALWAYS"], rows=ids(R814, OUTPUTS_COMBINED))
S("st.r814-2", "R814", "Manifolds, shuttle valves, and other devices which do not combine output airflow, even though it may be plumbed into the same device, are not violations of this rule.",
  "IS", "limit.r814", "examples", rows=ids(R814))
S("st.8.8-1", "8.8", "In order to maintain safety, the rules in this section apply at all times while at the event, not just while the ROBOT is on the FIELD for MATCHES.",
  "IS", "limit.r807", "section time", when=["ALWAYS"], rows=["limit.r807"])

# ---------------------------------------------------------------- 8.9 OPERATOR CONSOLE (R901-R907)
O_SRC = lambda *k: tuple(R(x) for x in k)
MODE_APP = thing("thing.mode-state-application", "application specifying the operating mode and state to the ROBOT", O_SRC("R901"),
                 ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, NA, (OC,))
R901 = (req("req.r901", "the Driver Station Software the only application specifying mode and state", O_SRC("R901"), OC,
            Must.ONLY_THESE, among=(MODE_APP,), involves=(own(DS_SOFTWARE),), when=INSP, judged=Judge.INSPECTORS),
        limit("limit.r901-version", "Driver Station Software 25.0 or newer", O_SRC("R901"), DS_SOFTWARE, Measure.VERSION,
              least=Version(25, 0)))
S("st.r901-1", "R901", "The Driver Station Software provided by National Instruments (install instructions found here) is the only application permitted to specify and communicate the operating mode (i.e. AUTO/TELEOP) and operating state (Enable/Disable) to the ROBOT.",
  "ONLY_THESE", "thing.operator-console", "specify mode", among=["thing.mode-state-application"], object=["thing.driver-station-software:OWN"],
  when=["INSPECTION"], rows=ids(R901[0], MODE_APP))
S("st.r901-2", "R901", "The Driver Station Software must be version 25.0 or newer.", "MUST", "thing.driver-station-software", "version",
  measure="VERSION", number=num("25.0", None, "version"), when=["INSPECTION"], rows=ids(R901[1]))
S("st.r901-3", "R901", "Teams are permitted to use a portable computing device of their choice (laptop computer, tablet, etc.) to host the Driver Station Software while participating in MATCHES.",
  "MAY", "thing.driver-station-software", "host", rows=ids(R901[0]))
OC_DISPLAY = thing("thing.oc-display", "OPERATOR CONSOLE graphic display", O_SRC("R902"), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM,
                   NA, (OC,))
DISPLAY_HIDDEN = state("ach.oc-display-not-visible", "display not clearly seen during inspection and in a MATCH", O_SRC("R902"),
                       Actor.PART, involves=(OC_DISPLAY,), judged=Judge.INSPECTORS)
R902 = (limit("limit.r902-display", "a graphic display for Driver Station diagnostics", O_SRC("R902"), OC_DISPLAY, Measure.COUNT,
              least=Count(1), per=(Per.EACH_TEAM,)),
        limit("limit.r902-visible", "display clearly seen", O_SRC("R902"), DISPLAY_HIDDEN, Measure.COUNT, most=Count(0),
              per=(Per.EACH_TEAM,)))
S("st.r902-1", "R902", "The OPERATOR CONSOLE, the set of COMPONENTS and MECHANISMS used by the DRIVERS and/or HUMAN PLAYERS to relay commands to the ROBOT, must include a graphic display to present the Driver Station Software diagnostic information.",
  "MUST", "thing.oc-display", "include", measure="COUNT", number=num("1", None, "items"), when=["INSPECTION"], rows=ids(R902[0], OC_DISPLAY))
S("st.r902-2", "R902", "It must be positioned within the OPERATOR CONSOLE so that the screen display can be clearly seen during inspection and in a MATCH.",
  "MUST", "ach.oc-display-not-visible", "seen", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R902[1], DISPLAY_HIDDEN))
FMS_LINK = thing("thing.oc-fms-interface", "how the Driver Station device interfaces with the FMS", O_SRC("R903"), ThingKind.TEAM_EQUIPMENT,
                 Belonging.EACH_TEAM, NA, (OC,))
FMS_DIRECT = thing("thing.oc-fms-direct", "the DRIVER STATION Ethernet cable directly, via a pigtail, or a single-port Ethernet converter",
                   O_SRC("R903"), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, NA, (OC,))
OC_PORT_HIDDEN = state("ach.oc-ethernet-port-not-accessible", "OPERATOR CONSOLE Ethernet port not easily and quickly accessible",
                       O_SRC("R903"), Actor.PART, involves=(OC,), judged=Judge.INSPECTORS)
R903 = (req("req.r903", "Driver Station devices interface with the FMS only via the DRIVER STATION Ethernet cable", O_SRC("R903"), OC,
            Must.ONLY_THESE, among=(FMS_LINK,), involves=(own(FMS_DIRECT),), when=INSP, judged=Judge.INSPECTORS),
        limit("limit.r903-port", "Ethernet port easily and quickly accessible", O_SRC("R903"), OC_PORT_HIDDEN, Measure.COUNT,
              most=Count(0), per=(Per.EACH_TEAM,)))
S("st.r903-1", "R903", "Devices hosting the Driver Station Software must only interface with the FMS via the Ethernet cable provided at the DRIVER STATION (e.g. not through a switch). Teams may connect the FMS Ethernet cable to the device running the Driver Station Software directly via an Ethernet pigtail, or with a single-port Ethernet converter (e.g. docking station, USB-Ethernet converter, Thunderbolt-Ethernet converter, etc.).",
  "ONLY_THESE", "thing.operator-console", "interface", among=["thing.oc-fms-interface"], object=["thing.oc-fms-direct:OWN"],
  when=["INSPECTION"], rows=ids(R903[0], FMS_LINK, FMS_DIRECT))
S("st.r903-2", "R903", "The Ethernet port on the OPERATOR CONSOLE must be easily and quickly accessible.", "MUST",
  "ach.oc-ethernet-port-not-accessible", "accessible", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"],
  rows=ids(R903[1], OC_PORT_HIDDEN))
HELD_ITEMS = thing("thing.oc-held-items", "items held or worn by the DRIVERS during the MATCH", O_SRC("R904"), ThingKind.TEAM_EQUIPMENT,
                   Belonging.EACH_TEAM, NA, (OC,))
R904 = {"a": limit("limit.r904-a", "OPERATOR CONSOLE not longer than 5 ft.", O_SRC("R904"), OC, Measure.LENGTH, most=ft(5)),
        "b": limit("limit.r904-b", "OPERATOR CONSOLE not deeper than 1 ft. 2 in.", O_SRC("R904"), OC, Measure.DEPTH, most=ft(1, 2),
                   excludes=(HELD_ITEMS,)),
        "c": limit("limit.r904-c", "OPERATOR CONSOLE not more than 6 ft. 6 in. above the floor", O_SRC("R904"), OC, Measure.TOP_ABOVE,
                   most=ft(6, 6), reference=Datum.FLAT_FLOOR),
        "d": req("req.r904-d", "OPERATOR CONSOLE does not attach to the FIELD (except the loop tape)", O_SRC("R904"), OC, Must.MUST_NOT,
                 conditions=(touch(A, OC, (ARENA,), excludes=(own(LOOP_TAPE),)),), when=(Stage.WHOLE_MATCH,))}
# READING: R904-C "extend more than 6 ft. 6 in. above the floor": TOP_ABOVE from the floor the console stands on;
# D "attach to the FIELD (except via the loop tape ...)": attaching is judged, the contact it needs in conditions
# (`patterns grab`); the shelf is part of the ARENA (the ALLIANCE WALL), so the ARENA group, less the loop tape.
for _k, _q, _m, _n in (("a", "A. be longer than 5 ft. (~152 cm),", "LENGTH", num(None, "5", "ft")),
                       ("b", "B. be deeper than 1 ft. 2 in. (~35 cm) (excluding any items that are held or worn by the DRIVERS during the MATCH),", "DEPTH", num(None, "14", "in")),
                       ("c", "C. extend more than 6 ft. 6 in. (~198 cm) above the floor, or", "TOP_ABOVE", num(None, "78", "in"))):
    S(f"st.r904-{_k}-1", "R904", "The OPERATOR CONSOLE must not ... " + _q, "MUST", "thing.operator-console", "size", item=_k.upper(),
      measure=_m, number=_n, exceptions=[("LEFT_OUT", "items that are held or worn by the DRIVERS")] if _k == "b" else [],
      when=["INSPECTION"], rows=ids(R904[_k], *([HELD_ITEMS] if _k == "b" else [])))
S("st.r904-d-1", "R904", "The OPERATOR CONSOLE must not ... D. attach to the FIELD (except via the loop tape as described in section 5.6.1 DRIVER STATIONS).",
  "MUST_NOT", "thing.operator-console", "attach to", item="D", object=["thing.arena", "thing.shelf-loop-tape:OWN"],
  conditions=[("CONTACT", "the FIELD")], demand=["JUDGED"], exceptions=[("LEFT_OUT", "via the loop tape")], when=["WHOLE_MATCH"],
  rows=ids(R904["d"]))
S("st.r904-2", "R904", "Please note that while there is no hard weight limit, OPERATOR CONSOLES that weigh more than 30 lbs. (~13 kg.) will invite extra scrutiny as they are likely to present unsafe circumstances.",
  "IS", "thing.operator-console", "no weight limit (advice)", scope="OUT_NOT_A_RULE")
OC_WIRELESS = state("ach.oc-other-wireless", "other wireless communications to, from, or within the OPERATOR CONSOLE", O_SRC("R905"),
                    Actor.PART, involves=(OC,), judged=Judge.INSPECTORS)
R905 = limit("limit.r905", "FIELD wireless only", O_SRC("R905"), OC_WIRELESS, Measure.COUNT, most=Count(0), per=(Per.EACH_TEAM,))
S("st.r905-1", "R905", "Other than the system provided by the FIELD, no other form of wireless communications shall be used to communicate to, from, or within the OPERATOR CONSOLE.",
  "MUST", "ach.oc-other-wireless", "wireless", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R905, OC_WIRELESS))
S("st.r905-2", "R905", "Examples of prohibited wireless systems include, but are not limited to, active wireless network cards and Bluetooth devices. For the case of the FIRST Robotics Competition, a motion sensing input device (e.g. Microsoft Kinect) is not considered wireless communication and is allowed.",
  "IS", "ach.oc-other-wireless", "examples", holds="WHILE", rows=ids(OC_WIRELESS))
R906_STATES = {k: state(f"ach.oc-{k}", lbl, O_SRC("R906"), Actor.PART, involves=(OC,), judged=Judge.INSPECTORS) for k, lbl in (
    ("hazardous-material", "OPERATOR CONSOLE made using hazardous materials"), ("unsafe", "unsafe OPERATOR CONSOLE"),
    ("causes-unsafe-condition", "OPERATOR CONSOLE causing an unsafe condition"),
    ("interferes", "OPERATOR CONSOLE interfering with other DRIVE TEAMS or ROBOTS"))}
R906 = {k: limit(f"limit.r906-{k}", st.label, O_SRC("R906"), st, Measure.COUNT, most=Count(0), per=(Per.EACH_TEAM,))
        for k, st in R906_STATES.items()}
for _k in R906:
    S(f"st.r906-{_k}", "R906", "OPERATOR CONSOLES shall not be made using hazardous materials, be unsafe, cause an unsafe condition, or interfere with other DRIVE TEAMS or the operation of other ROBOTS.",
      "MUST", f"ach.oc-{_k}", "safe", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R906[_k], R906_STATES[_k]))
INVERTER = thing("thing.oc-ac-inverter", "AC inverter", O_SRC("R907"), ThingKind.TEAM_EQUIPMENT, Belonging.EACH_TEAM, NA, (OC,))
R907 = limit("limit.r907", "no AC inverters", O_SRC("R907"), INVERTER, Measure.COUNT, most=Count(0), per=(Per.EACH_TEAM,))
S("st.r907-1", "R907", "OPERATOR CONSOLES must not contain AC inverters.", "MUST", "thing.oc-ac-inverter", "contain", measure="COUNT",
  number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(R907, INVERTER))

# ================================================================ Section 9: Inspection & Eligibility (I101, I103 in scope)
NOT_TEAM_BUILT = state("ach.not-built-by-team", "ROBOT or MAJOR MECHANISM not built by the team", (R("I101"),), Actor.PART,
                       involves=(MAJOR_MECH,), judged=Judge.INSPECTORS)
I101 = limit("limit.i101", "the ROBOT and its MAJOR MECHANISMS built by the team", (R("I101"),), NOT_TEAM_BUILT, Measure.COUNT,
             most=Count(0), per=(Per.EACH_ROBOT,))
S("st.i101-1", "I101", "The ROBOT and its MAJOR MECHANISMS must be built by the FIRST Robotics Competition team.", "MUST",
  "ach.not-built-by-team", "built by", measure="COUNT", number=num(None, "0", "items"), when=["INSPECTION"], rows=ids(I101, NOT_TEAM_BUILT))
S("st.i101-2", "I101", "A MAJOR MECHANISM is a group of COMPONENTS and/or MECHANISMS assembled together to address at least 1 game challenge: ROBOT movement, SCORING ELEMENT manipulation, FIELD element manipulation, or performance of a scorable task without the assistance of another ROBOT.",
  "IS", "thing.major-mechanism", "is", rows=ids(MAJOR_MECH))
S("st.i101-3", "I101", "This rule requires that the ROBOT and its MAJOR MECHANISMS were built by its team, but isn’t intended to prohibit or discourage assistance from other teams",
  "IS", "ach.not-built-by-team", "judged; examples (Pass 9)", holds="WHILE", rows=ids(NOT_TEAM_BUILT))
PRESENTED = thing("thing.presented-for-inspection", "the ROBOT with all MECHANISMS, configurations and decorations to be used in MATCHES",
                  (R("I103"),), ThingKind.GROUPING, Belonging.EACH_ROBOT, NA, (), members=(ROBOT, MECHANISM),
                  term=Blank.NOT_STATED)
I103 = limit("limit.i103", "everything presented for inspection at most 150 lbs.", (R("I103"),), PRESENTED, Measure.MASS,
             most=Mass(150, "lb"), per=(Per.EACH_ROBOT,), excludes=(OC, BUMPERS, BATTERY, LOCATION_TAG))
# READING: I103 governs both an event act (presenting at inspection: OUT_EVENT statement) and a number about the robot
# (a total over everything presented, per EACH_ROBOT: `patterns a total over`), the OPERATOR CONSOLE (not a member)
# and R103's exceptions left out.
S("st.i103-1", "I103", "At the time of inspection, the OPERATOR CONSOLE and the ROBOT must be presented with all MECHANISMS (including all COMPONENTS of each MECHANISM), configurations, and decorations that will be used on the ROBOT in MATCHES without re-inspection (per I104)",
  "MUST", "thing.robot", "be presented", scope="OUT_EVENT")
S("st.i103-2", "I103", "and may not exceed 150 lbs. (~68 kg)", "MUST", "thing.presented-for-inspection", "weigh", measure="MASS",
  number=num(None, "150", "lb"), exceptions=[("LEFT_OUT", "The OPERATOR CONSOLE and exceptions listed in R103")], when=["INSPECTION"],
  rows=ids(I103, PRESENTED))
S("st.i103-3", "I103", "(note that while up to 150 lbs. (~68 kg) of ROBOT MECHANISMS may be inspected together, the ROBOT configuration used in a MATCH may not violate R103)",
  "IS", "limit.r103", "restates R103", rows=ids(I103))
S("st.i103-4", "I103", "The OPERATOR CONSOLE and exceptions listed in R103 are not included in this weight.", "IS", "limit.i103",
  "excluded", exceptions=[("LEFT_OUT", "OPERATOR CONSOLE and R103 exceptions")], rows=ids(I103))

# READING (LABEL_NARROWS answered): "PDH non-switchable fused channel" is a product feature of channels 20-22 (their
# numbers typed as a Dimension); "used solely for planning ... strategy", "used solely to record gameplay" (G302 E, F),
# "non-polarized" (R625 box) are qualities people judge; "stretch of the ROBOT PERIMETER without BUMPERS" is picked
# out by a quality inspectors see (`patterns same copy`: answered by a reading line); "non-electrical source of
# energy" is the kind R608's list ranges over (the electrical source is R601's battery); "pneumatic item not
# downstream of the primary relieving regulator": its place is typed by part_of the high-pressure side.

# ================================================================ Pass 8: costs one rule puts on many
# READING (amended, B3): the owner's ruling of 2026-12-02, by rule number. Each row whose own rule (its first numbered
# rule, `rule_rows`) is an R rule of section 8 takes G303-B's cost, the starting-configuration rows R102 and R104
# (G303 G) among them. An I rule of section 9 carries only G211's cards; a row of another game rule citing an R rule
# for its bound (G413 E, G414) carries its own tiers and G211's cards.
# READING (amended, C1): "If a ROBOT not compliant with part B or C participates, its team receives a RED CARD" (l.1872,
# p. 65): the card is for parts B and C only. G303's own rows (A, D, E, F, H) carry G303_COST, the hold and DISABLED,
# and are not on this list (nor its card). Part C (I104) is OUT_EVENT.
BUILD_RULES = rule_rows(globals(), "R")
G303_B = CostOnRules(id="cost.g303-b", label="MATCH start: compliant with all ROBOT rules (G303-B)", sources=(R("G303"),),
                     rules=BUILD_RULES, consequences=(*G303_COST, tier(give(RED, whom=Whom.VIOLATING_ROBOT), at=(Stage.WHOLE_MATCH,),
                                                                       combine=Combine.ADD)))
# READING (amended, B2): G303-B's "all ROBOT rules" (7, l.1856, p. 64) are section 8's "ROBOT Construction Rules (R)"
# (l.2317, p. 75): the Inspection & Eligibility rules (section 9, l.3742) are not among them, so I103's 150 lbs. (p. 116)
# states no cost of its own and carries only G211's cards; and a row whose own rule is a game rule (first source a G
# rule pointing to R405 for its band: G413 E, G414) carries its own tiers and G211's, not G303's hold or DISABLED.
# READING: G303-B "has passed initial, complete inspection, i.e. it’s compliant with all ROBOT rules": one CostOnRules
# over the robot rules (R rows; the list is built from the rows those rules made), the match held or,
# if not a quick remedy, the robot DISABLED; "If a ROBOT not compliant with part B or C participates, its team
# receives a RED CARD": a tier timed WHOLE_MATCH (`patterns plays the match`). Inspection itself is OUT_EVENT.

# ================================================================ Pass 10: paragraphs of cited sections (read one by one)
S("st.5.1-5", "5.1", "1 REEF per ALLIANCE, ... 1 PROCESSOR per ALLIANCE, ... 2 CORAL STATIONS per ALLIANCE, and ... 1 BARGE which consists of 3 CAGES and 1 NET for each ALLIANCE.",
  "IS", "thing.field", "elements per ALLIANCE", measure="COUNT", object=["thing.reef", "thing.processor", "thing.coral-station", "thing.barge", "thing.cage", "thing.net"],
  rows=ids(FIELD))
S("st.5.4.1-5", "5.4.1", "A. the top surface of the CAGE top plate, ... B. the chain, ... C. both carabiners, ... D. the portion of the eye bolt extending above the CAGE top plate, ... E. the eye nut attached to the BARGE, ... F. the upper end surfaces of the CAGE pipes, and ... G. the inside surfaces of the CAGE pipes.",
  "IS", "thing.anchor", "surfaces of the ANCHOR", rows=ids(ANCHOR))
# READING: 5.4.1 the ANCHOR is one Thing for the collection of surfaces A-G (contact with any of them is what G419 and
# the CAGE points test; the officials see which surface is touched); the list stays in its statement's quote.
S("st.5.6.1-7", "5.6.1", "There may be a ramp available at events for DRIVE TEAMS with limited mobility. ... This ramp is available at many Regional and District events.",
  "IS", "thing.driver-station", "accommodation (event)", scope="OUT_EVENT")
S("st.5.6.1-8", "5.6.1", "Each DRIVER STATION contains the following elements for DRIVE TEAMS: ... 1 120VAC NEMA 5-15R power outlet ... o Pre-MATCH: team number and ROBOT connection state ... o During the MATCH: ... remaining MATCH period time, ... MATCH scores, and ... progress towards the CORAL RP threshold (n/a during the Playoff Tournament). ... 1 timer (in DRIVER STATION 2 only) ... 1 team LED stack: indicates ALLIANCE color, ROBOT status, E-Stop and A-Stop status, and is centered at the top of each DRIVER STATION. ... The stack includes 2 identical ALLIANCE-colored ROBOT status LEDs above a third amber A-stop/E-stop LED. ... o ROBOT status LEDs ... Solid: indicates that the ROBOT is connected and enabled. ... Blinking: indicates that either the FMS is preset for the MATCH and the ROBOT is not connected yet ... Off: indicates that the ROBOT is linked and DISABLED prior to the start of the MATCH. ... o A-Stop/E-stop LED ... Solid: the ROBOT is DISABLED due to a press of the team E-stop button ... Blinking: the ROBOT is DISABLED for the remainder of AUTO due to a press of the team A-Stop button. ... Off: the ROBOT is not DISABLED by the FIELD. ... FMS hardware and wiring: mostly located below shelves in the 2 DRIVER STATIONS closer to the scoring table.",
  "IS", "thing.driver-station", "field equipment and indicators (no rule tests them)", scope="OUT_NOT_A_RULE")
S("st.5.6.2-4", "5.6.2", "There are 2 stools available at events for DRIVE TEAMS to use. ... It is specially intended to allow individuals who are shorter, better sightlines onto the FIELD ... Only 2 stools are available, and priority will be given to those with the biggest need. ... This stool is available at all events within the US & Canada",
  "IS", "thing.coral-station", "accommodation (event)", scope="OUT_EVENT")
S("st.5.7.1-5", "5.7.1", "Prior to Kickoff, CORAL was known as “Game Piece 1” and not available for pre-order prior to the season. ... Teams should be aware that CORAL and PVC pipe from different sources may have variances in color, markings, and weight. ... The edge of the CORAL may be rough or sharp.",
  "IS", "piece.coral", "background", scope="OUT_NOT_A_RULE")
S("st.5.7.2-3", "5.7.2", "Prior to Kickoff, ALGAE was known as “Game Piece 2” and was available for pre-order prior to the season.",
  "IS", "piece.algae", "background", scope="OUT_NOT_A_RULE")
S("st.5.8-8", "5.8", "For further marker locating information please refer to the 2025 ARENA Layout and Marking Diagram.", "IS",
  "thing.apriltag", "pointer", scope="OUT_NOT_A_RULE")
S("st.6.1-2", "6.1", "During the MATCH, ROBOTS collect CORAL and score on their REEF. ... ROBOTS conclude the MATCH PARKING in their BARGE ZONE or suspending from a CAGE.",
  "IS", "game", "overview", scope="OUT_NOT_A_RULE")
S("st.6.2-5", "6.2", "The intent of the definition of DRIVE TEAM and DRIVE TEAM related rules is that ... The definition isn’t stricter for 2 main reasons. ... location of the ROBOT radio, its power connection, and understanding of its indicator lights ... location of the roboRIO and understanding of its indicator lights ... username and password for the OPERATOR CONSOLE ... restarting the Driver Station and Dashboard software on the OPERATOR CONSOLE ... changing the bandwidth utilization (e.g. camera resolution, frame rate, etc.) ... changing a battery ... charging pneumatics ... While the TECHNICIAN may be the primary technical member of the DRIVE TEAM ... the Head REFEREE must be notified, ... all HUMAN PLAYER rules now apply to this DRIVE TEAM member, and ... this DRIVE TEAM member is no longer considered a TECHNICIAN for that MATCH.",
  "IS", "thing.drive-team", "who may fill a role (event)", scope="OUT_EVENT")
S("st.6.3.1-3", "6.3.1", "DRIVE TEAMS prepare for a MATCH by staging in the appropriate areas ... H. if a Playoff MATCH, the ALLIANCE CAPTAIN clearly displays their designated ALLIANCE CAPTAIN identifier (e.g. hat or armband).",
  "IS", "thing.drive-team", "identification (event)", scope="OUT_EVENT")
S("st.6.5-2", "6.5", "All scores are assessed and updated throughout the MATCH, except as follows:", "IS", "award.processor-teleop",
  "assessed throughout", object=["award.leave"], rows=["award.processor-auto", "award.processor-teleop"])
S("st.6.6.1-3", "6.6.1", "In addition to rule violations explicitly listed throughout this document, YELLOW CARDS and RED CARDS are used in FIRST Robotics Competition to address team and ROBOT behavior that does not align with the mission, values, and culture of FIRST. ... The Head REFEREE may assign a YELLOW CARD as a warning, or a RED CARD for egregious behavior inappropriate at a FIRST Robotics Competition event.",
  "IS", "pen.yellow-card", "cards for egregious behavior", object=["cost.g211", "pen.yellow-card", "pen.red-card"], rows=ids(TEAM_CARDS))
S("st.6.6.1-4", "6.6.1", "A YELLOW or RED CARD is indicated by the Head REFEREE holding a YELLOW and/or RED CARD in the air while the Game Announcer describes the violation. ... Once a team receives a YELLOW or RED CARD, a yellow rectangle will show next to the team number on the audience display during subsequent MATCHES, including any replays. ... All YELLOW CARDS are cleared in FMS at the conclusion of Practice, Qualification, and division Playoff MATCHES.",
  "IS", "pen.yellow-card", "display and clearing (event)", scope="OUT_EVENT")
S68 = SRC["6.8"]
S("st.6.8-4", "6.8", "SCORING ELEMENTS that leave the FIELD, other than via the PROCESSOR, are placed back into the FIELD approximately at the point of exit by FIELD STAFF",
  "IS", "route.staff-return-to-field", "placed back (the same words as 6.8 (logistics))", object=["route.staff-return-to-field", "route.staff-return-algae-processor-area"],
  rows=["game"])
S("st.6.8-5", "6.8", "Note that, except for ALGAE via the PROCESSOR, ROBOTS may not deliberately cause SCORING ELEMENTS to leave the FIELD (see G407).",
  "IS", "req.g407", "pointer", object=["req.g407"], rows=["game"])
S("st.6.8-6", "6.8", "An ARENA FAULT (an error in ARENA operation described in section 10.2 MATCH Replays) is not called for MATCHES that accidentally begin with damaged SCORING ELEMENTS. ... Once the MATCH is over and the Head REFEREE determines that the FIELD is safe for FIELD STAFF and DRIVE TEAMS ... During ARENA reset, the ARENA is cleared of ROBOTS and OPERATOR CONSOLES",
  "IS", "game", "event procedure", scope="OUT_EVENT")
S("st.6.8-7", "6.8", "FIRST Robotics Competition uses 3 words in the context of how durations and actions are assessed with regards to evaluation of rules and assignment of violations.",
  "IS", "game", "three words", rows=["game", "Trigger.REPEATED", "Trigger.CONTINUOUS", "Trigger.LONGER_THAN_MOMENTARY"])
S("st.8.4-3", "8.4", "A BUMPER is a required assembly which attaches to the ROBOT frame. BUMPERS protect ROBOTS from damaging/being damaged by other ROBOTS and FIELD elements.",
  "IS", "thing.bumpers", "is", object=["thing.bumpers"], rows=["limit.r401-coverage"])
S("st.6.6-1", "6.6", "Unless otherwise noted, all violations are assigned for each instance of a rule violation.", "IS", "pen.minor-foul",
  "per instance", rows=["Times.ONCE", "pen.minor-foul", "pen.major-foul"])
S("st.6.6-2", "6.6", "All rules throughout the Game Rules section are called as perceived by a REFEREE.", "IS", "req.g210",
  "judged by REFEREES (Judge.OFFICIALS)", rows=["Judge.OFFICIALS"])

# ==== END OF SEASON ====
