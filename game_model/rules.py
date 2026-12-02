"""Rows for what robots and people may and may not do, what breaking a rule costs,
rules the model cannot express yet, and disagreements between sources."""

from dataclasses import field, replace

from .base import Checked, Fact, Source, record
from .field import EVENTS_DOC, EventKind, Period, Piece, Thing, Zone
from .pieces import Route
from .sizes import check_reference
from .quantities import Count, Duration, IdNumber, Quantity, Version
from .ceilings import Penalty
from .scoring import (Achievement, AnyOf, Award, Copy, InState, InZone, Measured, Observed, Touches, check_bounds, leaves,
                      unwrap, within)
from .statecheck import bare_robot, this_states
from .typecheck import FieldError, check_measure, hints, problem
from .vocab import (Actor, Allowance, Basis, Blank, CancelScope, Combine, Datum, Edges, Groups, Judge, MatchLevel, Measure,
                    Must, Per, Side, Stage, Tested, ThingKind, Times, Trigger, Unbounded, Whom, ZoneTest)
from .vocab_docs import SourceKind, Treatment


@record
class Causes(Checked):
    """A demand about an effect, not contact: the one that must obey brings a thing into a state the rules define,
    or keeps it from one, however it acts (directly, through a piece, by bouncing off something): 'may not cause
    staged crates to move', 'may not move a scored crate out of an opponent's bin', 'may not tip an opponent',
    'may not prevent the opponent's gate from moving'. In a Requirement's `demands`, or as a tier alternative
    ('if the violation lets it reach its perch')."""
    change: Achievement | Copy = field(
        doc="The state brought about, an Achievement whose test is Observed: of pieces ('moved from its starting "
            "place'), of a robot ('damaged or impaired'), or of a field element ('its gate moves', 'a field element "
            "damaged': Actor.ELEMENT). Whose: Copy(state, OPPONENT) for an opponent's robots, pieces or element; a "
            "state of SHARED pieces or of a SHARED element bare. An alliance's scoring event or state too ('blocks "
            "or helps a score': the scoring achievement, Copy(it, OPPONENT) for the opponent's).")
    within: tuple[Thing | Zone | Copy, ...] = field(
        doc="Only changes to things in or at these places, where they are when the change begins, count ('crates "
            "staged on the opposing side': Copy(start marks, OPPONENT); 'from an opponent's bin'). Empty: "
            "anywhere.")
    prevents: bool = field(doc="False: the demand is about bringing the change about ('may not cause'). True: about "
                               "keeping it from happening ('may not prevent the movement').")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if not isinstance(unwrap(self.change).test, Observed):
            raise FieldError(f"Causes: {unwrap(self.change).id!r} is a threshold or result, not an observed state")


def copies_in(cond: object) -> list[Copy]:
    """Every Copy a condition or demand names."""
    names = ("zones", "things", "excludes", "via", "within", "change")
    found = []
    for n in names:
        v = getattr(cond, n, ())
        found += [x for x in (v if isinstance(v, tuple) else (v,)) if isinstance(x, Copy)]
    return found


Condition = InZone | Touches | Measured | InState | AnyOf
"""The conditions a rule can apply under. A list of them must all hold; an AnyOf among them holds when one case does."""


@record
class Bound(Checked):
    """Another way to obey the same Limit: the subject also obeys when this value of it is within least to most
    ('a bumper pad sold as 2 in. thick, or that measures 1 3/4 to 2 1/4 in.'; 'board sold as 10 mm or as 3/8 in.').
    Same subject, measure, per, reference and times as the Limit; only which value and the numbers differ, and,
    for a Limit on a GROUPING, which members this way is for (a table of allowed numbers whose rows each name the
    kinds they allow: 'both kinds 2100-2110; 2200 for kind A')."""
    basis: Basis = field(doc="Which value of the subject this way is about: measured, stated by its maker, or set.")
    least: Quantity | Unbounded = field(doc="The smallest allowed amount this way, in the Limit's measure's unit, "
                                            "or Unbounded.")
    most: Quantity | Unbounded = field(doc="The largest allowed amount this way, in the Limit's measure's unit, "
                                           "or Unbounded.")
    edges: Edges = field(doc="Whether an amount exactly at a bound obeys this way.")
    only: tuple[Thing, ...] = field(
        doc="For a Limit whose subject is a GROUPING: the members this way is for ('port 2200, for kind A': "
            "the kind-A port Thing); an item of another member, or the group named as a whole, cannot obey this "
            "way. The Limit's own bounds are for every member, so they hold an entry the table gives every kind. "
            "Empty (the default): every member.", default=())


def check_tested(where: str, conditions: tuple, receiver: bool, same_copy_ok: bool = False) -> None:
    """Tested.RECEIVER only inside a Deem's at_violation, and always there; Side.SAME_COPY only where allowed; a
    piece as the tested `part` only in a piece state's own conditions; the robot bare in a Touches only there;
    ThisState only in a state's own definition."""
    conditions = leaves(conditions)
    bare_robot(where, conditions)
    if any(isinstance(x, Tested) and not (x is Tested.ACTOR and c.robot is Tested.OTHER_ROBOT)
           for c in conditions if isinstance(c, Touches) for x in c.things):
        raise FieldError(f"{where}: Tested.OTHER_ROBOT is touched only inside a state between two robots; a rule "
                         f"names the robot touched through Copy ('an opponent robot': Copy(robot, OPPONENT)), or "
                         f"tests the other robot touching the one that obeys (robot OTHER_ROBOT, things (ACTOR,))")
    if this_states(conditions):
        raise FieldError(f"{where}: ThisState names others in a state inside that state's own definition "
                         f"(Observed.conditions); a rule names the state itself, through Copy")
    for c in conditions:
        if hasattr(c, "robot") and (c.robot is Tested.RECEIVER) != receiver:
            raise FieldError(f"{where}: Tested.RECEIVER is for a Deem's at_violation conditions, and they use only it")
        if isinstance(getattr(c, "part", None), Piece):
            raise FieldError(f"{where}: {c.part.id!r} is a kind of piece; a rule tests a robot, part, person or "
                             f"equipment (a piece's place or contact belongs in a piece state's conditions)")
        if any(x.side is Side.SAME_COPY for x in copies_in(c)) and not same_copy_ok:
            raise FieldError(f"{where}: Side.SAME_COPY is only for a Requirement's conditions")
        if isinstance(c, InState) and c.row.actor is Actor.PIECE:
            raise FieldError(f"{where}: {c.row.id!r} is a piece state; a rule names pieces in a state in "
                             f"Touches.things, as a Limit's subject or excludes, or in involves")
        if isinstance(c, Measured) and c.groups is not Groups.WHOLE:
            raise FieldError(f"{where}: groups {c.groups.name} says how many times a state holds, so only in a "
                             f"state's own conditions; here the default WHOLE")


@record
class Excuse(Checked):
    """One kind of break the rule excuses that needs several qualities at once: a break is excused only when it
    has every one listed ('momentary and inconsequential': MOMENTARY and INCONSEQUENTIAL; 'inadvertent, momentary
    and inconsequential': UNINTENDED, MOMENTARY and INCONSEQUENTIAL; 'due to damage and gaining nothing from it':
    DAMAGE and NO_ADVANTAGE). One quality alone is written as the word itself, not in an Excuse."""
    all_of: tuple[Allowance, ...] = field(doc="The qualities a break must all have to be excused. At least two, each "
                                              "once.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if len(set(self.all_of)) < 2 or len(set(self.all_of)) != len(self.all_of):
            raise FieldError("Excuse: list at least two different qualities; one quality alone is the word itself")


ALLOWANCE_DOC = ("Kinds of break the rule itself excuses, as alternatives: a break is excused when any one entry fits. "
                 "An entry is one quality (Allowance.SAFETY) or an Excuse joining qualities that must all hold "
                 "('momentary and inconsequential, or for safety': (Excuse(all_of=(MOMENTARY, INCONSEQUENTIAL)), "
                 "SAFETY)). Empty: the rule excuses none.")


@record
class Every(Checked):
    """Repeat the penalty while a problem goes on."""
    interval: Duration = field(doc="One more penalty for each full interval, in seconds, that the problem goes on "
                                   "uncorrected. A problem lasting 15 s with a 5 s interval gives 3 more.")


@record
class Sanction(Checked):
    """Give a penalty."""
    penalty: Penalty = field(doc="Which penalty.")
    times: Times | Every = field(doc="How many: once, per item, per item over the limit, or repeated over time.")
    whom: Whom = field(doc="Who receives it: usually the violating robot's team (VIOLATING_ROBOT), "
                           "or VIOLATING_ALLIANCE when the rule gives it to the whole alliance.")


@record
class Deem(Checked):
    """Treat an award as earned because of a violation: 'the contacted robot is awarded the perch points at
    the end of the match', 'the opponent is considered to have a perched robot at the end of the first
    phase'. Scores and thresholds count it as if it happened, credited to the award's periods: a match log lists
    it with Happened.deemed_by (the rule), and `score` then needs none of the states the achievement needs."""
    award: Award = field(doc="The award treated as earned. It names the achievement and the credit period.")
    whom: Whom = field(doc="Who earns it. A robot achievement given to an alliance is one occurrence for that "
                           "alliance, unless `among` or `at_violation` say which of its robots.")
    among: Achievement | Blank = field(doc="Only robots of `whom` that reached this achievement, as its award "
                                           "checks it, are treated as earning the award ('all perched robots at "
                                           "the end are considered steady'). Robots deemed to reach it by another "
                                           "Deem of the same violation count as having reached it ('considered "
                                           "perched, and all perched robots are considered steady'). "
                                           "Blank.NOT_APPLICABLE when the rule sets no such condition.")
    at_violation: tuple[InZone | Touches | InState, ...] = field(
        doc="Only robots of `whom` for which all of these hold at the moment of the violation, each tested as "
            "Tested.RECEIVER ('any robots touching their perch when the violation occurred'). For 'X, and "
            "any robots that ...', write one Deem per group. Empty when the rule sets no such condition.")
    regardless: bool = field(doc="True when the rule says it is earned regardless of eligibility: a Cancel from "
                                 "any rule does not take it away. False: Cancels still apply.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        check_tested("Deem.at_violation", self.at_violation, receiver=True)


@record
class Waive(Checked):
    """Violations by the other alliance that this violation forced cost nothing ('the forced violation costs
    nothing')."""
    rules: tuple[Limit | Requirement, ...] = field(doc="The rules whose forced violations cost nothing. "
                                                       "Empty: every rule.")


@record
class Cancel(Checked):
    """Take away achievements because of a violation, for example 'the robot is not eligible for the
    perch points' or 'crates scored as a result do not count'."""
    achievements: tuple[Achievement, ...] = field(doc="The achievements that do not count. At least one.")
    whom: Whom = field(doc="Whose achievements are taken away.")
    which: CancelScope = field(doc="Which occurrences it takes away: only those this violation produced, those "
                                   "from the violation on, or every one in the match (`explain CancelScope`).")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if not self.achievements:
            raise FieldError("Cancel: name at least one achievement")


@record
class AllOf(Checked):
    """Facts joined by 'and' inside a list of alternatives (a tier's applies_if): ONE alternative that holds only
    when every part holds ('if strategic, and a later offense': AllOf(parts=(Trigger.GAINS_ADVANTAGE,
    Trigger.LATER_OFFENSE))). The list's other entries stay alternatives. It is to a tier what Excuse is to an
    allowance; for 'A, or B' inside a list that must all hold, see AnyOf."""
    parts: tuple[Trigger | InZone | Touches | InState | Causes, ...] = field(
        doc="What must all hold, at least two, each as it would be on its own in applies_if: a Trigger word, or "
            "a typed fact tested on the violator (Tested.ACTOR) or the other robot involved.")

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if len(self.parts) < 2 or len(set(map(repr, self.parts))) != len(self.parts):
            raise FieldError("AllOf: list at least two different parts; one alone is written as itself")


def alternatives(applies_if: tuple) -> tuple:
    """A tier's alternatives with each AllOf's parts in its place (for checks that look at every fact)."""
    return tuple(x for c in applies_if for x in (c.parts if isinstance(c, AllOf) else (c,)))


@record
class Tier(Checked):
    """One part of what breaking a rule costs. A tier holds when the violation happens at one of its times
    (none listed: any time) and any one of its `applies_if` alternatives holds (none listed: none needed). Of the REPLACE
    tiers that hold, the LAST in the list applies alone; every ADD tier that holds applies as well. The plain
    cost is the first tier, with no times and no triggers (a rule whose every cost is timed or conditional has
    none). Reading a manual, ask whether the earlier cost is still given when this tier holds (`explain Combine`):
    a penalty of the same kind given 'if ...' REPLACEs it (points after points, a card after a warning or card),
    as does a cost given instead ('if not a quick fix, disabled' instead of holding the match) or restating the
    whole cost; a card or disabling on top of a points penalty ADDs, and so does every Deem, Cancel and Waive,
    each in a tier of its own."""
    when: tuple[Period | Stage, ...] = field(doc="The tier holds only for a violation during one of these periods "
                                                 "or stages ('if during the match': Stage.WHOLE_MATCH; 'if before "
                                                 "the match': Stage.MATCH_START; 'during the closing window': that "
                                                 "period). Empty: whenever the rule applies.")
    applies_if: tuple[Trigger | InZone | Touches | InState | Causes | AllOf, ...] = field(
        doc="Alternatives: the tier holds when ANY one of them holds ('if continuous or repeated'). Each is a "
            "Trigger word, or a fact about the violation in the same four kinds a Requirement demands, tested on "
            "the one that broke the rule (Tested.ACTOR) or the other robot involved: 'if contact with an opponent "
            "robot' Touches; 'if either robot touches its perch' a Touches per robot; 'if the reach leaves it "
            "sealing off a goal' InState of that robot state; 'if the violation lets it reach its "
            "perch' Causes; facts that must hold together ('if strategic and again later') one AllOf. Empty: "
            "none is needed. An official's choice is `officials_choose`, never a trigger.")
    stated: str = field(doc="When applies_if has OTHER_STATED: the rule's own words for that condition, copied. "
                            "Otherwise ''. For people; `cost --holds N` says which tiers' stated words or typed "
                            "conditions hold (tiers are numbered from 0, in the order `cost` prints them).")
    combine: Combine = field(doc="REPLACE for an escalation of the cost; ADD for a cost on top of it.")
    effects: tuple[Sanction | Deem | Cancel | Waive, ...] = field(doc="Everything this tier costs, each given: "
                                                                    "'2 majors' is the same Sanction listed twice. "
                                                                    "At least one.")
    officials_choose: bool = field(
        doc="True when the sources leave this cost to an official's choice ('may also get a card, at the head "
            "official's choice'; 'a warning or a card, as the official decides': one tier each): it is given only "
            "when the official chooses to, besides its times and alternatives holding, which stay typed ('if on "
            "the perch, the official may give a card': applies_if a Touches, and this True). `cost --holds N` says "
            "the official chose it. False (the default): given whenever it holds.", default=False)

    def __post_init__(self) -> None:
        Checked.__post_init__(self)
        if not self.effects:
            raise FieldError("Tier: list at least one effect")
        facts = alternatives(self.applies_if)
        if (Trigger.OTHER_STATED in facts) != bool(self.stated.strip()):
            raise FieldError("Tier: give `stated` (the rule's words) exactly when applies_if has OTHER_STATED")
        check_tested("Tier.applies_if", tuple(c for c in facts if not isinstance(c, Trigger)), receiver=False)


@record
class Limit(Fact):
    """A number a measure must stay within, such as a robot's height, mass, reach, air pressure, or how
    many pieces it may control. Says when and under what conditions it applies, how it is measured, and what
    breaking it costs. Use a Limit whenever the rule states a number a program could check, including zero
    ('may not extend beyond' is EXTENSION at most 0). Each numbered rule that states a bound is its own Limit
    (two rules stating the very same bound, cost and all, are one Limit citing both), and every Limit applies
    on its own: where two overlap, both must be met and breaking both costs both.
    So 'X, unless in zone Z, then Y' is two Limits with complementary conditions (NOT_IN Z, PARTLY_IN Z), and a
    further threshold on the same amount with a cost of its own ('a pin over 5 s: minor; a pin over 20 s also
    earns a card', from another rule or a note) is a second Limit with the same subject, measure and conditions.
    One rule that may be met in several ways ('sold as X, or measuring Y to Z') is one Limit with `or_meets`."""
    BARE = {"subject": lambda x: not isinstance(x, Piece) and not (isinstance(x, Achievement) and x.actor is Actor.PIECE),
            "excludes": lambda x: not isinstance(x, Achievement) or x.actor is Actor.PART}
    subject: Thing | Zone | Piece | Achievement | Copy = field(
        doc="What is measured or counted: the robot, a part, a role, a group, an action or state the rules define "
            "(how long a robot may keep another trapped), all named bare (the tested one's own); or pieces, which "
            "say whose: a kind (Copy(crate, ANY)) or a piece state ('more than 3 opposing crates it blocks': "
            "Copy(that state, OPPONENT)). A Limit on a part binds every such part a robot has; a robot without "
            "the part has nothing to measure (to make the part itself required, add a COUNT).")
    measure: Measure = field(doc="What is measured. Sets the kind of quantity in least and most.")
    basis: Basis = field(doc="Which value the bounds are on: MEASURED on the item, STATED_BY_MAKER (a rating, a "
                             "'nominal' size or value), or the SETTING the team gives it.")
    per: tuple[Per | Thing | Zone, ...] = field(
        doc="Whose amount is bounded: each item, the total for a robot, drive team or alliance, or the total for "
            "each copy of a Thing or Zone, every owner's copies alike ('up to 3 per driver board'). Several: the "
            "total for each combination ('1 per alliance in each of the two areas', the areas one per alliance: "
            "EACH_ALLIANCE and the area); (EACH_ITEM, a Thing) is each item, told apart by the copy of that Thing it "
            "is in ('each wire, in each circuit'). What is on a copy is what is part_of it, directly or through parts "
            "between (a receiver on a regulator on a channel is on the channel). A GROUPING in `per` means each "
            "copy of any of its members ('2 per controller', the controllers a GROUPING of kinds: per each "
            "controller). A Measured condition per the same Thing tests that same copy. At least one; "
            "(Per.EACH_ITEM,) for sizes.")
    least: Quantity | Unbounded = field(doc="The smallest allowed amount, in the measure's unit, or Unbounded.")
    most: Quantity | Unbounded = field(doc="The largest allowed amount, in the measure's unit, or Unbounded.")
    edges: Edges = field(doc="Whether an amount exactly at a bound obeys the limit.")
    or_meets: tuple[Bound, ...] = field(doc="Other ways to obey this same rule: each item obeys when its value "
                                            "meets basis, least, most and edges above, OR any one of these ('sold "
                                            "as 2 1/2 in. or measuring 2 1/4 to 2 3/4 in.'; allowed numbers 2100-2110, "
                                            "2200 or 7000-7010, each item any one; ways for some members of a "
                                            "GROUPING only: Bound.only). Empty for most rules.")
    only: tuple[Thing, ...] = field(
        doc="For a Limit whose subject is a GROUPING bounded item by item: the members its own bounds (least, most) "
            "are for, as Bound.only is for an `or_meets` way; needed only when no table entry is for every member "
            "('kinds A and B 2100-2110; kind C 80': own bounds 2100-2110 only A and B, a Bound 80 only C). Empty "
            "(the default): every member.", default=())
    reference: Datum | Thing | Zone | Piece | Copy | Blank = field(
        doc="What the measure is taken from (for example the frame outline for reach). Whose copy is seen from the "
            "tested one. Blank.NOT_APPLICABLE for sizes, masses and counts.")
    tolerance: Quantity | Blank = field(
        doc="How far a MEASURED value may lie beyond the bounds and still pass, when the sources say how the bound "
            "is measured ('sizes in this section are nominal and measured with a tolerance of 1/8 in.'): from least "
            "minus it to most plus it passes. In the measure's unit; applies to every way whose basis is MEASURED. "
            "The bounds stay the stated numbers. Blank.NOT_APPLICABLE (the default) when none is stated.",
        default=Blank.NOT_APPLICABLE)
    events: tuple[EventKind, ...] = field(doc=EVENTS_DOC, default=())
    excludes: tuple[Thing | Piece | Achievement | Copy, ...] = field(
        doc="Parts left out of the measurement, such as bumpers or the battery when weighing (named bare: the tested "
            "one's own), or parts in a part state, copy by copy ('wires the device's maker fitted need not, while "
            "their breaker is the lowest that works': that part state, bare); for a count of pieces, "
            "a piece state whose pieces are not counted ('other than scored crates it pushes while placing "
            "another': that piece state, through Copy when the pieces belong to each alliance). A size that says "
            "how much may be left out ('the battery, with no more than 12 in. of cable') defines the excluded "
            "part: a Dimension of it, not a Limit. Empty when none.")
    when: tuple[Period | Stage, ...] = field(doc="When the limit applies: periods for game rules, Stage.INSPECTION "
                                                 "for construction rules that state no time. At least one.")
    conditions: tuple[Condition, ...] = field(doc="Conditions on position, contact or another measured value; all "
                                                  "must hold for it to apply ('A, or B': one AnyOf). Empty: always "
                                                  "and anywhere.")
    judged_by: Judge = field(doc="Who checks it.")
    allowance: tuple[Allowance | Excuse, ...] = field(doc=ALLOWANCE_DOC)
    consequences: tuple[Tier, ...] = field(doc="What breaking it costs, as tiers. Empty when the rule states no "
                                               "cost (a robot that breaks a construction rule fails inspection).")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        for way in ((self.least, self.most),) + tuple((b.least, b.most) for b in self.or_meets):
            check_bounds(self, self.measure, *way)
        members = {m.id for m in getattr(self.subject, "members", ())}
        stray = sorted(({t.id for b in self.or_meets for t in b.only} | {t.id for t in self.only}) - members)
        if stray:
            raise FieldError(f"Limit {self.id!r}: `only` names {stray}, which are not members of the subject; "
                             f"`only` (on the Limit or a Bound) picks members of a GROUPING subject")
        check_reference(self, self.measure, self.reference)
        if not self.when:
            raise FieldError(f"Limit {self.id!r}: name at least one period or stage in `when`")
        if not self.per:
            raise FieldError(f"Limit {self.id!r}: name at least one holder in `per`, for example (Per.EACH_ITEM,)")
        check_tested(f"Limit {self.id!r}", self.conditions, receiver=False)
        states = [unwrap(x).id for x in self.excludes
                  if isinstance(unwrap(x), Achievement) and unwrap(x).actor not in (Actor.PIECE, Actor.PART)]
        if states:
            raise FieldError(f"Limit {self.id!r}, field excludes: {states} are not piece or part states; a Limit "
                             f"leaves out parts, parts in a part state, kinds of piece, or pieces in a piece state")
        if isinstance(self.tolerance, Quantity):
            check_measure(self, self.measure, type(self.tolerance))
            if isinstance(self.tolerance, (Version, IdNumber)) or self.tolerance.si < 0:
                raise FieldError(f"Limit {self.id!r}: a tolerance is a positive amount that adds to a bound")

    def ways(self, member: str = "") -> tuple[Bound, ...]:
        """Every way to obey this Limit, its own bounds first; with a member id, only the ways for that member
        (an empty member: the subject named as a whole, which only ways for every member fit)."""
        own = Bound(basis=self.basis, least=self.least, most=self.most, edges=self.edges, only=self.only)
        return tuple(b for b in (own,) + self.or_meets if not b.only or member in {t.id for t in b.only})


@record
class Requirement(Fact):
    """A rule that people judge rather than a number: something an actor must or must not do or be,
    with when and under what conditions it applies and what breaking it costs. The quote in its sources says
    what; `demands` holds any position or contact it demands, so programs can read starting positions and
    no-contact rules. If the rule also states numbers, write those as Limits too."""
    actor: Thing = field(doc="Who must obey: the robot, a person's role, a GROUPING of roles, the team, or team "
                             "equipment. For an allow-list of what a part may contain, that part.")
    must: Must = field(doc="Whether the rule demands, forbids, or allows only the listed things.")
    among: tuple[Thing | Piece, ...] = field(
        doc="For an allow-list (ONLY_THESE) of a kind of item: the kinds it ranges over, each a Thing for the kind "
            "the rule names ('only motor kinds M1 and M2 are allowed': a ROBOT_PART Thing 'motor', "
            "copies Blank.NOT_APPLICABLE; written at that rule). Of those kinds only the items in `involves` are "
            "allowed, so an item of the kind the season never names is forbidden; items of other kinds are "
            "neither allowed nor forbidden by it (a list of motors says nothing of controllers). The listed items "
            "are of the kind by being listed: never part_of it. For an allow-list of Routes, the kinds of piece "
            "whose moves it ranges over ('a crate may only enter through the hatch': the crate Piece), so a list "
            "for another kind of piece neither allows nor forbids them. Empty (the default): the list ranges over "
            "what the actor itself contains or does (a part as actor: its materials; who may act; how every "
            "piece moves).",
        default=())
    involves: tuple[Thing | Zone | Piece | Achievement | Route | Copy, ...] = field(
        doc="Things, zones, pieces, states (piece states: 'crates still in their starting place') and routes the "
            "rule is about; for ONLY_THESE, the allowed things or routes ('only drivers of that team': "
            "Copy(driver, OWN), the role belonging EACH_TEAM). Whose copies is seen from the actor. May be empty.")
    excludes: tuple[Thing | Zone | Piece | Achievement | Route | Copy, ...] = field(
        doc="Things, zones and pieces the rule does not cover, with what is part of them, though `involves` names a "
            "larger whole ('field elements; items A-C exclude pieces'; 'except the mounting brackets'); pieces or "
            "parts in a state ('crates it is handing back', 'the fuse of a relay that feeds the pump': that "
            "piece or part state, through Copy); and Routes whose moves it does not cover ('a loader feeding "
            "crates to its own robot is an exception'). For ONLY_THESE they come off the allow-list, so they are "
            "not allowed ('tanks, except white ones'). Kinds of work it allows ('tubing may be cut') stay in the "
            "quote. Empty when none.")
    demands: tuple[InZone | Touches | InState | Causes, ...] = field(
        doc="The position, contact, state or effect that `must` applies to, all together: MUST 'be fully inside "
            "the start zone', MUST_NOT 'touch an opponent', MUST_NOT 'be held up by a partner' (InState), MUST_NOT "
            "'cause staged crates to move' (Causes). MUST_NOT with several demands forbids them together ('may "
            "not impair an opponent by contact inside its frame': a Causes and a Touches); a list of acts each "
            "forbidden on its own ('may not: A. ..., B. ..., C. ...') is one Requirement per item. Empty when the "
            "demand is only in words. While its conditions hold, a MUST_NOT's demands are enough to break it: every "
            "case they hold in is a violation. So an act only officials tell apart that needs contact ('may not grab or grasp a field "
            "element', 'may not strike the station wall') has no demand: the contact it needs is in `conditions` and the "
            "label names the act; as a demand that contact would forbid every touch (`patterns grab`).")
    when: tuple[Period | Stage, ...] = field(doc="When the rule applies. At least one period or stage.")
    conditions: tuple[Condition, ...] = field(doc="Conditions on position, contact or a measured value; all must "
                                                  "hold for the rule to apply ('A, or B': one AnyOf). Empty: always "
                                                  "and anywhere. Also what a judged act needs without being enough "
                                                  "for it ('may not grab a field element': Touches of the field "
                                                  "elements; whether it grabs is the officials').")
    judged_by: Judge = field(doc="Who decides whether it was obeyed.")
    allowance: tuple[Allowance | Excuse, ...] = field(doc=ALLOWANCE_DOC)
    consequences: tuple[Tier, ...] = field(doc="What breaking it costs, as tiers. Empty when the rule states none.")
    events: tuple[EventKind, ...] = field(doc=EVENTS_DOC, default=())

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        where = f"Requirement {self.id!r}"
        if not self.when:
            raise FieldError(f"{where}: name at least one period or stage in `when`")
        if self.among and self.must is not Must.ONLY_THESE:
            raise FieldError(f"{where}, field among: only an allow-list (Must.ONLY_THESE) ranges over kinds")
        robots = [k.id for k in self.among if getattr(k, "kind", None) is ThingKind.ROBOT or k.id == self.actor.id]
        if any(isinstance(k, Piece) for k in self.among) and not all(isinstance(x, Route) for x in self.involves):
            raise FieldError(f"{where}, field among: a kind of piece is what an allow-list of Routes ranges over; "
                             f"list only Routes in `involves`")
        if robots:
            raise FieldError(f"{where}, field among: {robots} is the robot or the actor; `among` names the kind of "
                             f"item the list ranges over ('motors'), and the actor is who obeys")
        check_tested(where, self.demands, receiver=False)
        check_tested(where, self.conditions, receiver=False, same_copy_ok=True)
        states = [unwrap(x).id for x in self.excludes
                  if isinstance(unwrap(x), Achievement) and unwrap(x).actor not in (Actor.PIECE, Actor.PART)]
        if states:
            raise FieldError(f"{where}, field excludes: {states} are not piece or part states; a rule leaves out "
                             f"things, places, routes, or pieces and parts in a state")
        demanded = {unwrap(p).id for d in self.demands for p in getattr(d, "zones", ()) + getattr(d, "things", ())
                    if not isinstance(p, Tested)}
        for c in leaves(self.conditions):
            same = [x for x in copies_in(c) if x.side is Side.SAME_COPY]
            if same:
                places = {x.of.id for x in same}
                if not places <= demanded:
                    raise FieldError(f"{where}: a SAME_COPY condition names {sorted(places - demanded)}, "
                                     f"which no demand names")


@record
class Exclusive(Fact):
    """Rules that do not add up: when one action breaks more than one of them, only the costliest cost is
    given ('only the most punitive penalty, being assessed'). Each rule still applies on its own otherwise."""
    rules: tuple[Limit | Requirement, ...] = field(doc="The rules, at least two.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if len(self.rules) < 2:
            raise FieldError(f"Exclusive {self.id!r}: name at least two rules")


@record
class CostOnRules(Fact):
    """A cost that one rule puts on breaking other rules, stated once instead of on each: 'a robot that breaks
    any rule again may also get a card, at the head official's choice'; 'at match setup a robot must still meet
    every build rule: the match is held until it does; if not a quick fix, the robot is disabled'. Breaking one
    of `rules` costs that rule's own tiers and, in addition, these tiers."""
    rules: tuple[Limit | Requirement, ...] = field(
        doc="The rules it adds a cost to ('every build rule': each such Limit and Requirement, listed). Empty: every "
            "Limit and Requirement in the season ('any rule').")
    consequences: tuple[Tier, ...] = field(
        doc="What breaking one of `rules` also costs, as tiers read among themselves like a rule's own (the last "
            "REPLACE tier that holds, plus every ADD tier that holds), given on top of that rule's own cost. `cost` "
            "numbers them after the rule's own tiers. A tier's `when` may be a time the rules do not list "
            "themselves, when this rule checks them then too ('at match setup': Stage.MATCH_START). At "
            "least one.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if not self.consequences:
            raise FieldError(f"CostOnRules {self.id!r}: list at least one tier in `consequences`")
        if len({r.id for r in self.rules}) != len(self.rules):
            raise FieldError(f"CostOnRules {self.id!r}: a rule is listed twice")


@record
class AddsUp(Fact):
    """Penalties of one kind that add up within one match, whatever rules gave them: once a holder has received
    `count` of `penalty` in the match, that one and every later one is given as `becomes` instead ('a second
    warning card in a match becomes a disqualifying card', 'in a playoff match, two warning cards to an alliance
    make a disqualifying card for the whole alliance'). A match log lists each penalty as the rules give it;
    `score` and `cost` add them up. Penalties carried from earlier matches are not counted (a tournament rule)."""
    penalty: Penalty = field(doc="The kind of penalty that adds up.")
    count: Count = field(doc="How many of it one holder receives in one match, in items, before the last of "
                             "them is given as `becomes`: 2 for 'a second card'. At least 2.")
    becomes: Penalty = field(doc="The penalty given instead, from that one on (its effect then applies).")
    per: Per = field(doc="Whose penalties are counted together: EACH_TEAM (each team's own), or EACH_ALLIANCE (all "
                         "the teams of an alliance together, when the sources give penalties to the whole alliance).")
    levels: tuple[MatchLevel, ...] = field(doc="Kinds of match where they add up this way. At least one.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        where = f"AddsUp {self.id!r}"
        if self.count.si < 2:
            raise FieldError(f"{where}: count is at least 2 (the first penalty is the penalty itself)")
        if self.becomes is self.penalty or self.becomes == self.penalty:
            raise FieldError(f"{where}: becomes must be another penalty")
        if self.per not in (Per.EACH_TEAM, Per.EACH_ALLIANCE):
            raise FieldError(f"{where}: per is EACH_TEAM or EACH_ALLIANCE")
        if not self.levels:
            raise FieldError(f"{where}: name at least one match level")


def rule_rows(namespace: dict, key_prefix: str) -> tuple:
    """Every Limit and Requirement written so far in a season file, however nested in tuples, lists or dicts,
    whose own rule starts with `key_prefix`: `rule_rows(globals(), "R")` is the list for a CostOnRules on 'every
    robot rule'. A row's own rule is its first numbered-rule source; a row of another rule that cites a listed one
    only for its bound ('during play, see X110') is not listed. Call it after the rules it lists; join two calls
    for two prefixes; leave out by hand any it must not hold."""
    from .season import rows_in_module
    rows = {id(x): x for x in rows_in_module(namespace) if isinstance(x, (Limit, Requirement))}
    own = {id(x): next((s.key for s in x.sources if s.kind is SourceKind.NUMBERED_RULE), None) for x in rows.values()}
    return tuple(x for x in rows.values() if own[id(x)] is not None and own[id(x)].startswith(key_prefix))


@record
class Gap(Fact):
    """A rule the model cannot express yet. The rows it touches are marked, and calculations that use them
    stop with 'incomplete' instead of giving a number. Use one only when no row type can hold the rule's
    meaning, even with conditions, FEATURE or GROUPING things, or a Requirement: every gap costs every reader.
    A rule only people can judge is not a gap: use a Requirement. The tooling agent may add a type for it
    later, with the requester's approval."""
    touches: tuple[Fact, ...] = field(doc="Rows whose meaning the missing rule changes. May be empty.")
    missing: str = field(doc="What the model cannot hold, in plain words. For people only.")

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if not self.missing.strip():
            raise FieldError(f"Gap {self.id!r}: say what is missing")


@record
class Dispute(Fact):
    """Two official sources disagree about one value: a number, a word or a list in one field of one row (a note
    that adds 'deliberately' where the rule text does not is a dispute about the rule's `allowance`). Records which
    was followed and why. The rule for choosing is the same in every season: see `explain Treatment`."""
    about: Fact = field(doc="The row holding the disputed value.")
    field_name: str = field(doc="The name of the field in that row whose value is disputed: a field of the row "
                                "itself, never a path ('test' for a value inside an achievement's test; "
                                "'consequences' for a tier's cost).")
    followed: Source = field(doc="The source whose value the row holds.")
    overruled: Source = field(doc="The source whose value was not used.")
    overruled_says: str = field(doc="What the overruled source says, as it writes it. For people only.")
    treatment: Treatment = field(doc="Why one source was followed, or that neither governs.")
    overruled_value: object = field(
        doc="The value the overruled source gives that field, typed as the field itself is (Points(5) for an "
            "award's value; an Observed for a state's `test` whose definition differs), so that when the dispute is "
            "UNRESOLVED `score`, `robot` and `cost` work under each reading and report every result. "
            "Blank.NOT_STATED (the default) when no row can hold its words: then they refuse, as for a Gap.",
        default=Blank.NOT_STATED)

    def __post_init__(self) -> None:
        Fact.__post_init__(self)
        if self.field_name not in hints(type(self.about)):
            raise FieldError(f"Dispute {self.id!r}: {type(self.about).__name__} has no field {self.field_name!r}")
        if self.followed is self.overruled or self.followed == self.overruled:
            raise FieldError(f"Dispute {self.id!r}: followed and overruled must be different sources")
        if self.overruled_value is not Blank.NOT_STATED:
            wrong = problem(self.overruled_value, hints(type(self.about))[self.field_name])
            if wrong:
                raise FieldError(f"Dispute {self.id!r}, field overruled_value: typed as "
                                 f"{type(self.about).__name__}.{self.field_name} is: {wrong}")
            try:
                replace(self.about, **{self.field_name: self.overruled_value})
            except (FieldError, ValueError) as e:
                raise FieldError(f"Dispute {self.id!r}, field overruled_value: the row under that reading is not "
                                 f"valid: {e}") from None
