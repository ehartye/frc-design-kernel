"""Closed word lists about documents, sources, scope, disputes and releases (the rest are in vocab.py)."""

from .vocab import Word


class DocKind(Word):
    """A kind of official document."""
    MANUAL = "The game manual."
    TEAM_UPDATE = "An official update that revises the manual or drawings."
    ANSWER = "An official answer to a question. It does not override the manual."
    DRAWING = "An official field drawing or layout diagram."


class SourceKind(Word):
    """What part of a document a source is."""
    NUMBERED_RULE = "A numbered rule, such as a letter followed by three digits."
    SECTION = "A numbered section of text."
    TABLE = "A numbered table of values."
    FIGURE = "A numbered figure or drawing."
    GLOSSARY = "A glossary definition."
    NOTE = ("A note, box or example printed with a numbered rule, when it needs a Source of its own: a Dispute "
            "between it and its rule's text, or a box an in-scope rule points at inside an out-of-scope rule. Its "
            "key names the rule it belongs to ('X113 (box)'). `todo` lists it with the other sources, never as a "
            "numbered rule.")


class Coverage(Word):
    """Whether the model holds the facts in a source."""
    COVERED = ("In scope. Rows that cite this source hold its facts. A rule that mixes in event matter ('i.e. has "
               "passed inspection', 're-inspection may be required', 'this includes event rules') is COVERED: its "
               "rows hold the play, field and robot facts, and the event part stays in the quote. So is a rule on "
               "what people at the field may do around a match (touch, climb, enable a robot, connect equipment), "
               "a number about the robot checked at inspection, and what the robot is: its parts, sizes, settings, "
               "materials and cost, and who made its parts and when ('built by the team', 'made after the season "
               "starts').")
    OUT_EVENT = ("Out of scope: an event or tournament rule, not play, field, pieces or robots. A rule is judged by "
                 "what it governs, not by the section it is printed in: what teams do with the robot at an event is "
                 "an event rule even among the robot rules. This includes when or where a team may work on or "
                 "practice with its robot (pit hours, load-in, work at the shop or hotel during an event), how "
                 "inspection is run (getting inspected or re-inspected, how the robot is presented, who attends; a "
                 "number about the robot itself, such as "
                 "the mass of everything presented at inspection, is a Limit), eligibility to play (passing "
                 "inspection, being bypassed), who may fill a role (age, student status, badges), conduct at the "
                 "event (civility, asking or agreeing to lose a match; a rule whose only stated cost is a talk "
                 "with the team), when people may walk onto the field between matches, the order robots are "
                 "placed in, and penalties carried across matches or landing on another match (an upcoming one, "
                 "or one already played: 'retroactively disqualified'), such as cards carried into later matches "
                 "and cleared between rounds of the event. Cards adding up WITHIN one match, from any rules ('a "
                 "second warning card in a match becomes a disqualifying card'; 'in playoff matches, two cards to an "
                 "alliance'), change that match's result: COVERED, an AddsUp row.")
    OUT_NOT_A_RULE = "Out of scope: background, advice or an example that states no fact the model holds."


class Treatment(Word):
    """How a disagreement between official sources was settled. The same order applies in every season."""
    HIGHER_AUTHORITY = "Followed the higher authority: update over manual; rule text over blue box, headline, figure or metric conversion; manual over answer."
    LATER_ISSUE = ("Same authority, including two passages of one document (a glossary entry and the section that "
                   "states the same rule): followed the later issue, by date or by marks that show a passage changed "
                   "in a later issue (a change bar, a dated note). A section's own version number counts that "
                   "section's revisions only, so two sections' numbers never order them. When nothing shows which "
                   "is later: UNRESOLVED.")
    UNRESOLVED = ("Neither source governs. When the Dispute types the other reading (overruled_value), `score`, "
                  "`robot` and `cost` work under each reading and report every result, marked DISPUTED; when it "
                  "does not, calculations that touch the row refuse to give a number.")


class ChangeKind(Word):
    """What a release did to a row."""
    ADDED = "The row is new in this release."
    CHANGED = "A field of the row has a new value."
    WITHDRAWN = "The row was removed. Its id is never reused."
