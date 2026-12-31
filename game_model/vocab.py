"""Closed word lists (enums). Each member's value is its meaning in plain words."""

from enum import Enum, EnumType


class WordList(EnumType):
    """A word list that, asked for a word it does not have, names the words it has."""

    def __getattr__(cls, name: str):
        if name.startswith("_") or not name.isupper():
            raise AttributeError(name)
        raise AttributeError(f"{cls.__name__} has no word {name}; its words are {', '.join(cls.__members__)} "
                             f"(`explain {cls.__name__}`)")


class Word(Enum, metaclass=WordList):
    """Base of every word list. Prints as Kind.MEMBER."""

    def __repr__(self) -> str:
        return f"{type(self).__name__}.{self.name}"


class Blank(Word):
    """Why a value is missing. Zero is an ordinary number and is never written as a Blank."""
    NOT_STATED = "The official sources are silent on this."
    NOT_APPLICABLE = "The question makes no sense for this row."
    NOT_ENTERED = "The sources may say it, but nobody has entered it yet."


class Unbounded(Word):
    """A side of a range with no bound."""
    UNBOUNDED = "No bound on this side: the rule sets none here, or the source says it has no end (for example 'infinitely tall')."


class Exactness(Word):
    """How exact a stated size is."""
    NOMINAL = "A design size. Real items vary. The manuals call their field sizes nominal; least and most give the spread when stated."
    EXACT = "An exact value that the rules set."
    APPROXIMATE = "The source says about or approximately."


class PeriodKind(Word):
    """Whether a period is a phase or a window."""
    PHASE = "A part of the match. Phases follow each other without overlap and together fill the whole match clock."
    WINDOW = "A named stretch of the match clock, such as the final 30 seconds or the 10 seconds after the end. It may overlap phases or lie after the last one."


class Control(Word):
    """Who controls the robots during a phase."""
    AUTONOMOUS = "Robots act only on pre-programmed instructions. No drive team input."
    DRIVER_OPERATED = "Drivers control the robots remotely."
    NO_CONTROL = "A pause. The match clock runs but robots are not being driven."


class ThingKind(Word):
    """What sort of physical thing, role or group a Thing is."""
    FIELD = ("The whole playing field, or one official version of it when the sources give a value for each "
             "version (one Thing per version, part_of the field; a FEATURE part_of a version holds its sizes).")
    FIXED_STRUCTURE = "A built field element that does not move during a match (a gate closed for the match is fixed)."
    MOVING_STRUCTURE = "A field element, or part of one, that pivots, slides, turns or swings during a match."
    MARKING = ("Tape lines, marks or rings on the floor or on a field element (a height mark on a post), or "
               "the tape they are made of.")
    SENSING_TARGET = ("A marker placed for robot sensors, such as reflective tape or a numbered square tag. The "
                      "field's own sensors (that count scored pieces) are parts of their structure, not targets.")
    FEATURE = ("A point, line, edge, face or opening of the things, zones or pieces in its part_of that a source "
               "measures from, to or across: a corner where two things meet, the far edge of a zone, the outward "
               "face of a wall, the center of a structure, the opening of a hatch. It has no mass; sizes the "
               "sources give for it (an edge's length, an opening's width, a zone's depth at that end) are its "
               "Dimensions.")
    GROUPING = ("A set of other things, zones or kinds of piece (listed in its `members`) that rules count or treat "
                "together, whether or not the rules give the set a name: a row of scoring places, two roles that "
                "share one maximum, the parts on an allow-list. Written after its members, where the rule that "
                "names it is.")
    ROBOT = "The robot as a whole."
    ROBOT_PART = ("A part, assembly or kind of part of a robot, such as its frame outline, bumpers, battery or a "
                  "motor type; also a named space or path between parts that a rule measures (a gap behind the "
                  "bumpers, the path a resistance is measured along).")
    TEAM_EQUIPMENT = "Something a team brings that is not the robot, such as the operator console."
    PERSON = ("A person's role or a group of people that the rules name, such as a driver, a drive team or a team, "
              "or a part of such a person the rules test ('feet', 'any body part'), part_of the role.")


class Belonging(Word):
    """Who has their own copies of something. Counts that go with it are per owner."""
    EACH_ALLIANCE = ("Each alliance has its own copies: in its color, or, for copies placed one at each "
                     "alliance's end that both may use, the copy nearest it ('the bin closest to its station'; "
                     "the farthest is then Copy(it, Side.OPPONENT)). Counts are for one alliance.")
    SHARED = "Both alliances use the same copies. Counts are for the whole field."
    EACH_ROBOT = "Each robot has its own. Counts are for one robot."
    EACH_TEAM = ("Each team has its own, or the one assigned to it for the match (its station; its drivers and "
                 "other roles, since each team brings its own drive team). Counts are for one team.")


class ZoneForm(Word):
    """The form of a zone."""
    VOLUME = "A space with floor area. Being in it is what rules test."
    PLANE = ("A flat virtual boundary. Reaching past it, from the side the tested robot or person is on, is what "
             "rules test: 'may not reach past the plane' is EXTENSION most 0 with the plane as reference, for "
             "robots on one side and people on the other alike.")


class Tape(Word):
    """Whether the tape that marks a zone's edge belongs to the zone."""
    INCLUDED = "The edge tape is part of the zone."
    EXCLUDED = "The edge tape is not part of the zone."


class Shape(Word):
    """The rough shape of a game piece."""
    BALL = "Round, like a ball."
    CONE = "A wide base narrowing to a tip, like a traffic cone."
    CUBE = "Box-like with six faces; sides may be rounded or unequal."
    CYLINDER = "A tube or rod: round in section, longer than it is wide (a length of pipe)."
    RING = "A ring or torus with a hole through its middle."
    OTHER = "Another shape. Dimension rows give its sizes."


class Firmness(Word):
    """How a game piece holds its shape."""
    RIGID = "Keeps its shape when handled."
    FLEXIBLE = "Bends or squashes when handled, then springs back (foam, rubber, soft fabric)."
    INFLATED = "Filled with air. Its size and bounce depend on inflation and wear."


class Choice(Word):
    """Whether a supply count is fixed or chosen."""
    FIXED = ("The rules fix the number. When `piece` is a GROUPING of kinds, the teams may still choose the "
             "kinds ('stage 4 pieces of their choice': least = most = 4, FIXED).")
    TEAMS_CHOOSE = "The alliance or team chooses a number from least to most."
    EVENT_DECIDES = ("The event decides a number from least to most ('at some kinds of event up to 400 may be "
                     "staged'); the row lists those kinds in `events`.")
    DEFAULT = ("What the rules place here when the teams make no choice ('if no team decision, ...'). A "
               "TEAMS_CHOOSE row for the same place says what they may choose instead. A DEFAULT row is a share of "
               "the same totals as that choice (its kind's total), never a share of the choice row itself.")


class Measure(Word):
    """What is measured. Each measure takes one kind of quantity, shown in brackets by `explain Measure`."""
    WIDTH = ("Overall size side to side: what the source calls wide. When it does not say, for the field and things "
             "fixed to it: across the field, along y of the field frame (see `explain Location`).")
    DEPTH = ("Overall size front to back: what the source calls deep. When it does not say, for the field and things "
             "fixed to it: along the field's long direction, x of the field frame.")
    HEIGHT = "Overall size from lowest to highest point. For a robot: as if resting normally on a flat floor."
    LENGTH = ("Overall length of a line, pipe, ramp, cable, edge or similar long thing. For a box size given "
              "without naming its sides ('18 cm x 7 cm x 16 cm'): one FEATURE per printed side, each a LENGTH.")
    DIAMETER = "Distance across a round thing or opening."
    TRAVEL = ("How far a moving part, or the subject as a whole, moves: an actuator's stroke; for a state ('moved "
              "2 m'), how far the one in it has moved since the occurrence of the state whose definition names it "
              "began ('either robot has moved 2 m from where the pin began': the 'moved' state, named in the pin on "
              "Tested.ACTOR and on Tested.OTHER_ROBOT).")
    THICKNESS = "How thick a sheet, plate or tape is."
    TOP_ABOVE = ("Height of the top of the subject above the reference surface. 'Flush with' is 0. For a FEATURE "
                 "that is a point or a center ('the center of each bar is 1 m above the carpet'): its height.")
    BOTTOM_ABOVE = "Height of the bottom of the subject above the reference surface."
    DISTANCE = ("Shortest distance between the subject and the reference. To measure from a point, edge or face "
                "(a corner where two things meet, the far edge of a zone, a center), make it a FEATURE Thing.")
    HORIZONTAL_DISTANCE = "Shortest distance between the subject and the reference seen from above (heights ignored)."
    CENTER_DISTANCE = ("Distance from the center of the subject to the center of the reference. Only when both ends "
                       "are centers; otherwise use DISTANCE with FEATURE things.")
    SPACING = "Distance between neighbouring copies of the subject, center to center."
    GAP = ("Clear distance between neighbouring copies of the subject, edge to edge ('bars with 5 in. gaps between "
           "them'): never worked out from SPACING and a width, nor the other way.")
    ANGULAR_SPACING = ("Angle between neighbouring copies of the subject about the center of the whole they are on, "
                       "seen from above: least bounds the two nearest copies, most the two farthest apart ('in 3 "
                       "places about a quarter turn apart': least 90 deg; 3 places on 3 sides are 90, 90 and 180).")
    PERIMETER = "Length all the way around the subject's outline."
    EXTENSION = ("How far the subject reaches out beyond the reference outline; from a PLANE zone, how far past it "
                 "from the side the subject is on.")
    MASS = "How heavy the subject is. The manuals call this weight."
    DENSITY = "Mass per volume of the subject's material ('foam of 2 to 4 lb/ft3')."
    ANGLE = ("Angle of the subject from level, or from the reference thing ('20 deg from vertical' is 70 deg from "
             "level). For a corner (a FEATURE where two edges meet, reference Blank.NOT_APPLICABLE): the angle "
             "between those two edges.")
    PRESSURE = "Gauge pressure of air in or at the subject (a rating or a valve's setting: see `explain Basis`)."
    CURRENT = "Electric current through or from the subject (a breaker's or fuse's rating: see `explain Basis`)."
    VOLTAGE = "Electric voltage of or made by the subject."
    RESISTANCE = ("Electrical resistance of the subject itself (reference Blank.NOT_APPLICABLE), or between the "
                  "subject and the reference, two points of the robot ('more than 1 kohm between the crate arm's "
                  "plug and the frame': subject the plug, reference the frame).")
    CAPACITANCE = "Electrical capacitance of the subject, such as a filter capacitor."
    POWER = ("Electric power the subject draws or puts out through its wires ('rated electrical input power'); "
             "mechanical power at its shaft is OUTPUT_POWER.")
    OUTPUT_POWER = ("Mechanical power at the subject's output (a motor's or servo's shaft) ('mechanical output "
                    "power at most 8 W at 6 V': with a Measured VOLTAGE condition); worked out by the rule's "
                    "formula from the maker's stated torque and speed, basis STATED_BY_MAKER.")
    ENERGY = "Energy the subject stores."
    CHARGE = "Battery capacity of the subject as charge (amp-hours)."
    FLOW = "Air flow rate of the subject ('cfm' and 'scfm' are read alike: `explain Flow`)."
    DATA_RATE = "How much data the subject sends or receives per second."
    FREQUENCY = ("How often the subject (a lamp, a signal, an action) repeats ('may blink at most 4 times a "
                 "second': most 4 Hz). How many times in all is OCCURRENCES.")
    WIRE_GAUGE = "Wire size of the subject as an AWG number. Smaller is thicker: 'n AWG or larger' is most n."
    COST = ("Price of the subject as the rule values it (its market value: what a vendor would charge, or materials "
            "and labour for what is made). Basis MEASURED: the value the rule's own method gives.")
    COUNT = ("How many of the subject there are at any one moment, for each holder named by `per` ('more than one "
             "crate at a time'). For an action or state the rules define: how many occurrences hold at once. For a "
             "piece state (Actor.PIECE): how many pieces are in it at once ('may not block more than 3 crates'); "
             "for a part state (Actor.PART): how many copies of the part are in it; for a robot's or person's "
             "contact state ('touching a perch of its alliance'): it holds once for each copy touched, so its COUNT "
             "per EACH_ROBOT is how many copies the robot touches at once ('exactly one of its perches': least "
             "1, most 1). A contact state whose Touches has `within` a zone of several copies holds once for each "
             "copy of that zone the contact is made in, so in the piece's (or robot's) own state its COUNT per "
             "EACH_ITEM (EACH_ROBOT) is in how many ('touching the floor in only 1 of the 9 bays': most 1).")
    OCCURRENCES = ("How many separate times the subject (an action, an event, or a state beginning) happens, for "
                   "each holder in `per`: in a Limit, over the Limit's `when` ('no more than three times in a match': most "
                   "3, Stage.WHOLE_MATCH); in a Dimension whose reference is a state, within each occurrence of that "
                   "state ('the surge ends once 3 crates are scored in it': OCCURRENCES of the crate-scored event, "
                   "most 3, reference Copy(surge, OWN)). COUNT is how many hold at one moment.")
    HOLDS = ("How many pieces the subject (a place or structure) can hold at once ('the tray holds about 8 "
             "crates'). Which pieces: the Dimension's sources.")
    DURATION = ("How long the subject (an action or state) lasts, pauses not counted; in a state's own Measured "
                "condition, how long the named state's current occurrence has lasted so far ('held for more than "
                "2 s'); in another Measured condition, the time a rating is stated over ('capacity at a "
                "10-hour rate': DURATION 10 h).")
    GRACE = ("How long after the subject (a state the rules define) ends it still counts as holding for the "
             "achievements whose Observed.conditions name it ('crates scored up to 2 s after the surge ends count "
             "as surged': a Dimension GRACE 2 s of the surge state), after every end of it; with a Dimension as "
             "its reference, only after the end that Dimension sets ('a 3 s extension on the end of the nominal "
             "8 s', not after the count end: reference the DURATION). A grace after a period of the match clock "
             "is CountedUntil.until or CheckedAt.reached_by instead.")
    TIME_BETWEEN = ("Time from the end of one occurrence of the subject (an action or state) to the start of the "
                    "next by the same robot, against the same other robot when the rule names one. As a Limit: a "
                    "wait the rule demands, charged on its own. As a Dimension of the state: the gap below which a "
                    "new occurrence continues the earlier one ('a re-pin within 3 s resumes the count'), unless "
                    "the earlier one was stopped by its Observed.ended_by (then the next is new); for a state "
                    "with Observed.begun_by, the longest pause an occurrence survives.")
    VERSION = ("The version of the subject's software or firmware, or its hardware revision, as its maker numbers "
               "it (read from the item: basis MEASURED). 'Version 7.2 or later' is least Version(7, 2); 'revision "
               "2.0 or 2.1' is least Version(2, 0), most Version(2, 1).")
    ID_NUMBER = ("The official number that names the subject or what it uses, from a numbering the rules or a maker "
                 "give: a network port, a channel, a station number. Numbers compare but never add. 'Only ports "
                 "1100-1110 or 5000' is least 1100, most 1110, or_meets a Bound of 5000 to 5000.")


class Basis(Word):
    """Which value of a part a bound or a claim is about: what it measures, what its maker states, or what it
    is set to. A real part often measures differently from what its maker states (a charged '12 V' battery
    reads more than 12 V), so a bound on one is never checked against the other."""
    MEASURED = "The value measured on the item itself, as built and used. Use this unless the rule says otherwise."
    STATED_BY_MAKER = ("The value the item's maker states for it: a rating, a nominal size or a designation, as "
                       "printed on it or in its specifications ('nominal voltage 12 V', '2 in. (nominal) stroke', "
                       "'rated for at least 90 psi', a 30 A breaker, a 1/4 in. pipe-thread port). When the maker "
                       "states several (a peak and a continuous rating), the one the rule names; a claim gives that "
                       "one. A value the rule works out from the maker's stated values by a formula it gives (output "
                       "power from stated torque and speed) is this basis too; a claim gives the worked-out value.")
    SETTING = ("The value the item is set or adjusted to by the team, such as a relief valve's release pressure "
               "or a regulator's outlet pressure ('adjusted to no more than 40 psi').")


class Datum(Word):
    """A surface that heights are measured from."""
    FIELD_CARPET = "The top of the field carpet."
    FLAT_FLOOR = ("The flat floor the subject rests on normally: the floor under a robot, or where team equipment "
                  "stands ('above the floor').")


class Alliance(Word):
    """One of the two alliances."""
    RED = "The red alliance."
    BLUE = "The blue alliance."


class Actor(Word):
    """Who achieves something, or who or what is in a state the rules define. This decides how it is counted
    and where it may be used: only ROBOT and ALLIANCE achievements earn Awards."""
    ROBOT = "Each robot achieves it on its own. It is counted per robot."
    ALLIANCE = ("The alliance as a whole is credited, whoever did it: any of its robots or people, or anyone at "
                "all when credit goes by the color of the piece or the goal. A state of a field element (its own "
                "or a shared one) is ELEMENT.")
    PERSON = ("A state of one person in a role, such as where they started the match ('a driver who started "
              "in the side station'). Tested with InState on the person; it earns nothing itself.")
    ELEMENT = ("A state of a field element, or of another field thing that is not a robot, a person, a piece or "
               "team equipment: 'the gate is open', 'the bin is full', 'the perch is level', 'a rail is damaged', "
               "'the bar is set at its high position'. Observed.involves names the element (a Thing, bare: the one "
               "whose state it is; a GROUPING for 'any field element'). Whose copy is said where the state is used: "
               "Copy(state, OPPONENT) for an opponent's gate; a SHARED element's state bare. Named in Causes.change "
               "('may not damage the field'), in InState ('while its gate is open'), or as a Limit's subject; it "
               "earns nothing itself.")
    PART = ("A state of one copy of a robot part or of team equipment, held by that copy and not by the robot's "
            "other copies: 'a breaker that is the lowest its device runs on', 'a port whose switch is off', "
            "'a relay that feeds the pump', 'a wire its device's maker fitted', 'a console connected to the "
            "field network'. Observed.involves names the part (a Thing, bare: a ROBOT_PART, TEAM_EQUIPMENT or a "
            "GROUPING of them; a side or corner of the robot whose state matters is written as a ROBOT_PART, "
            "since a FEATURE only places a size). Used where a rule treats parts copy "
            "by copy: a Limit's `excludes` ('maker-fitted wires need not, while ...': bare, the tested one's own), a "
            "Limit's subject, a Measured condition's subject (COUNT of parts in that state per the same holder: "
            "'a circuit whose breaker is the lowest that works'), a Requirement's `involves` (an allow-list "
            "member allowed only in that state) or `excludes`, through Copy(state, OWN) there. A state of the "
            "robot as a whole (its place, contact, what it does) is ROBOT. It earns nothing itself.")
    PIECE = ("A state of a single game piece, which rules use to pick out some pieces of a kind: 'still in "
             "its starting place', 'dropped by the feeder and not yet touched anything else', 'never touched "
             "the floor', 'not held up by a robot of its alliance'. Observed.involves names the kinds of piece. "
             "Its place and contact are its Observed.conditions (InZone, Touches on Tested.ACTOR with the kind as "
             "`part`: 'not touching a robot of that alliance', 'inside the opposing dock'), never a Zone in "
             "involves. It is seen from the robot, person or alliance the row using it is about: whose copies, in "
             "its conditions and involves, from that one. A robot it relates to otherwise ('controlled by') is in "
             "involves: bare for that robot itself ('crates the robot controls'), Copy(robot, OWN, OPPONENT or ANY) "
             "for robots of its alliance, an opponent, any robot. Named in Touches.things or via, a "
             "Limit's subject (how many such pieces), Causes.change, Observed.involves or Requirement.involves, "
             "through Copy when the pieces belong to each alliance (whose pieces); it earns nothing itself.")


class Nature(Word):
    """Whether an observed achievement is a happening or a condition."""
    EVENT = "Something that happens at a moment. Each time it happens counts once."
    STATE = ("A condition that holds or not, checked at the moment its award names, or at any moment of its "
             "credit periods when the sources say 'at any point during' (CheckedAt.any_moment). Use STATE for what "
             "is checked rather than counted as it happens: 'out of its start area' (once per robot), 'a piece "
             "sits in a scoring place' (once per piece in it; one per place where the place's Dimension HOLDS is "
             "1), an alliance state counted per copy of a Thing ('2 robots on one bar': once per bar where it holds; "
             "points per robot past the first: Award.each_beyond), and points that can be lost or restored before "
             "the check.")


class Judge(Word):
    """Who decides whether something is true."""
    OFFICIALS = "Referees or other officials watch and decide."
    FIELD_SYSTEM = "The field's sensors or scoring system decide."
    INSPECTORS = "Robot inspectors decide, usually before matches."


class Whose(Word):
    """Whose counts a threshold looks at."""
    OWN = "The alliance's own count only."
    EACH_ALLIANCE = "Both alliances must each reach it. Then it is true for both."


class Result(Word):
    """How a match ended for an alliance, by match points."""
    WIN = "The alliance finished with more match points than its opponent."
    TIE = "Both alliances finished with the same match points."
    LOSS = "The alliance finished with fewer match points than its opponent."


class MatchLevel(Word):
    """A kind of match, where values can differ."""
    QUALIFICATION = "Qualification matches, which decide rankings."
    PLAYOFF = "Playoff matches, which decide the event champions."


class CapScope(Word):
    """Whose total a cap limits."""
    EACH_ROBOT = "Each robot's total, counted separately."
    EACH_ALLIANCE = "Each alliance's total in one match."


class PenaltyEffect(Word):
    """What a penalty does beyond any points it gives."""
    POINTS_TO_OPPONENT = "Only gives points to the opponent."
    POINTS_DEDUCTED = "Only subtracts points from the offending alliance."
    WARNING = ("A recorded warning, such as a spoken warning or a card that counts toward later cards. How "
               "warnings add up within one match ('a second warning card in a match becomes a disqualifying card') "
               "is an AddsUp row; how they carry into later matches is a tournament rule, outside the model. A card "
               "that itself disqualifies the team from the match is DISQUALIFIED.")
    DISQUALIFIED = ("The team gets 0 match points and 0 ranking points in a qualification match (its alliance's score "
                    "stands for the others); in a playoff match its alliance gets 0 match points and loses. When both "
                    "alliances are disqualified in a playoff match, only the one whose disqualifying penalty came "
                    "first is (the match log names it: MatchLog.first_disqualified).")
    DISABLED = "The robot is switched off for the rest of the match."
    MATCH_HELD = "The match will not start until the problem is fixed."
    BARRED = "The robot or person may not take part in the match."


class Stage(Word):
    """A time outside, or spanning, the match periods."""
    INSPECTION = "When the robot is inspected."
    MATCH_START = ("When the robot is placed on the field before the match starts, until it starts: the "
                   "starting configuration and starting places. A rule about the starting configuration is "
                   "MATCH_START only, even though inspectors check it there; INSPECTION alone means the robot in "
                   "any configuration it may take.")
    WHOLE_MATCH = "From the start of the match to its end."
    AFTER_MATCH = ("After the match ends, while robots and people are still on the field ('may not be enabled "
                   "before or after the match': MATCH_START and AFTER_MATCH). A stated stretch right after the end "
                   "('for 10 s after the match') is a WINDOW.")
    ALWAYS = "At all times at an event."


class Per(Word):
    """Whose amount a limit bounds."""
    EACH_ITEM = ("Each single item of the subject on its own; for a GROUPING, each member's items on their own, "
                 "never added together.")
    EACH_ROBOT = ("The total for one robot: for a GROUPING, all its members on the robot added together ('the robot "
                  "and every mechanism presented, at most 150 lb in all').")
    EACH_TEAM = ("The total for one team in one match: its drive team and its equipment (a row that belongs "
                 "EACH_TEAM has one copy per team).")
    EACH_ALLIANCE = "The total for one alliance."


class Groups(Word):
    """How many times a state defined by a Measured COUNT holds (Measured.groups): per holder copy, or per group."""
    WHOLE = ("Once for each holder copy (`per`) whose count is within least to most: '2 robots on one bar' holds "
             "once per bar that has them. The default.")
    SETS = ("Once for each set of `least` counted items on a holder copy, each item in one set only, as many sets "
            "as can be made ('a stack for every 3 crates in the bin; a crate counts in one stack only': least 3, "
            "most Unbounded; 7 crates make 2 stacks). A match log gives the items counted (Happened.counted).")
    RUNS = ("Once for each run of `least` neighbouring copies along a holder copy that is a line (its copies "
            "numbered along it 1, 2, 3 ...), all in the counted state, each copy in one run only, as many runs as "
            "can be made ('3 neighbouring slots of a rack, each holding a crate, make a chain; a crate counts in "
            "one chain only; chains are counted to give the most': least 3; slots 1-7 filled make 2 chains, slots "
            "1, 2, 4, 5 none). A match log gives the numbers of the copies in the state (Happened.copies).")


class Edges(Word):
    """Whether a value exactly at a bound obeys the limit."""
    ALLOWED = "A value exactly at a bound obeys the limit (at most, at least, no greater than)."
    BREAKS = "A value exactly at a bound breaks the limit (less than, more than)."


class ZoneTest(Word):
    """How a robot part must relate to zones for a rule to apply."""
    PARTLY_IN = "Some of the part is in at least one of the zones. The opposite of NOT_IN."
    ENTIRELY_IN = "All of the part is inside one of the zones. The opposite of NOT_ENTIRELY_IN."
    NOT_IN = "None of the part is in any of the zones ('completely outside')."
    NOT_ENTIRELY_IN = "The part is not all inside any one of the zones (some of it is outside each)."


class Support(Word):
    """Whether contact alone is enough, or the things touched must bear the tested one's weight (Touches.support).
    Support is not contact: a robot brushing a crate that rests on a shelf touches it but does not support it, and
    a crate leaning on a shelf's outer wall touches the shelf but is held up by the floor."""
    CONTACT = "Any touch is enough ('touching', 'contacting', 'in contact with'). The default."
    SOME = ("The things bear some or all of its weight, directly or through `via` ('supported by', 'resting on', "
            "'at least partially supported by', 'held up by'); hanging from them counts too, but words that name "
            "hanging alone ('suspended from') are HANGING.")
    ALL = ("The things bear all of its weight, directly or through `via`: nothing else holds any of it up ('fully "
           "supported by', 'fully and solely supported by'); it may still touch other things.")
    HANGING = ("The things bear some of its weight from above: it hangs from them ('suspended from', 'hanging "
               "from'), directly or through `via`. Narrower than SOME: resting on top of a thing, or on the floor, "
               "is not hanging, so 'may not suspend from field elements' does not forbid standing on the carpet.")


class Handling(Word):
    """The current kind of physical custody a person has of a game piece."""
    HELD = "The person retains physical custody of the piece without immediately transferring it."
    IMMEDIATE_TRANSFER = "A rule-visible observation that the person is immediately moving or entering the piece."


class Tested(Word):
    """Which robot (or person) a condition is about."""
    ACTOR = ("The robot, person or team equipment that must obey the rule; in a Limit's conditions, the robot "
             "(or person) whose subject is measured; in a state's own conditions (Observed.conditions), the one in "
             "the state; in a tier, the one that broke the rule.")
    OTHER_ROBOT = ("The other robot the rule protects or involves, such as the opponent it may not touch or the "
                   "partner supporting it; in the definition of a state between two robots (its involves names "
                   "Copy(robot, side): 'pinning an opponent'), the one that occurrence acts on ('either robot has "
                   "moved': one InState on ACTOR, one on OTHER_ROBOT; 'apart from each other': a Dimension "
                   "DISTANCE whose reference is OTHER_ROBOT; 'by contact': Touches.things=(OTHER_ROBOT,)). Another "
                   "robot touched where it is: that robot's state in Touches.things.")
    RECEIVER = ("Only in a Deem's at_violation: each robot that may be treated as earning the award, tested at "
                "the moment of the violation.")


class Side(Word):
    """Whose copy a Copy names, seen from the one the row is about (`explain Copy`), at the level the row's
    `belongs` names: an alliance's, a team's or a robot's."""
    OWN = ("The copy of the one the row is about: its alliance's (EACH_ALLIANCE), its team's (EACH_TEAM: 'the "
           "station to which the team is assigned', 'drivers of that team'), or its own (EACH_ROBOT: the space "
           "above its own bumpers). For pieces: its alliance's pieces. For a state of robots: robots of its "
           "alliance in that state ('a partner that is perched'), as for the robot itself.")
    OPPONENT = ("A copy of the opposing alliance, or of any of its teams or robots ('an opponent robot', "
                "'opposing crates', 'the opposing wall').")
    ANY = "Any copy, of either alliance ('crates of either color', 'any robot')."
    SAME_COPY = ("Only in a Requirement's conditions: the same copy that its `demands` name ('may not reach into "
                 "a hatch while a robot is in that hatch').")


class Must(Word):
    """Whether a requirement demands or forbids."""
    MUST = "The actor must do or be this."
    MUST_NOT = ("The actor must not do or be this. With a Route in `involves`: pieces must not move that way ('may "
                "not hand crates to an opponent robot').")
    ONLY_THESE = ("An allow-list: of the kinds of item the Requirement's `among` names ('only motor kinds M1 and M2':"
                  "the motor kind), or, when `among` is empty, of what the actor itself contains or does (a part's "
                  "materials, who may act, how pieces move), the actor may use only the things in `involves` (and "
                  "what is part of them), less what `excludes` names. Anything else of that kind is forbidden, "
                  "named in the season or not; items of other kinds are neither allowed nor forbidden by it; items "
                  "the source says are not of that kind at all are simply not listed. A member allowed only in one "
                  "act or state is that state on the list ('only drivers may steer it; a loader may press the "
                  "pause key': the drivers, and the loader's state 'pressing the pause key'). With Routes in `involves`: "
                  "pieces the actor moves may enter or move only by those routes ('crates may only be brought in "
                  "by a loader, through the hatch'); moves by others, such as staff returning pieces, are not the "
                  "actor's.")


class CancelScope(Word):
    """Which occurrences a Cancel takes away."""
    RESULTING = "Only the occurrences this violation produced ('crates scored as a result do not count')."
    FROM_VIOLATION = ("Occurrences from the moment of the violation to the end of the match ('not eligible for "
                      "perch points for the rest of the match'); those earned before it stand.")
    WHOLE_MATCH = "Every occurrence by `whom` in the match, earlier ones too ('not eligible for perch points')."


class Combine(Word):
    """How a tier of cost combines with the other tiers of the same rule: is the earlier cost still given
    when this tier holds (ADD), or given instead (REPLACE)?"""
    REPLACE = ("Instead: of the REPLACE tiers that hold, the last applies alone. A cost the manual names alone "
               "('minor. Major if repeated': the major only; 'spoken warning. If again, a card'), one given instead "
               "('the match is held; if not a quick fix, disabled'), and a tier that restates the whole cost.")
    ADD = ("As well: it applies on top of whatever other tiers hold. The manual's 'plus', 'and', 'an additional' "
           "('minor, plus major if repeated': both; 'major; if contact, an additional major'), a card or disabling on "
           "top of a points penalty ('minor. If egregious, a card'), and every tier of Deem, Cancel or Waive.")


class Allowance(Word):
    """One quality of a break that the rule itself excuses. A rule lists them in `allowance`, alone or joined
    by 'and' in an Excuse; a break is excused when any one entry fits it."""
    MOMENTARY = "Breaks shorter than momentary (see Game.momentary_under)."
    INCONSEQUENTIAL = "Breaks that have no effect on play, however long they last."
    NO_ADVANTAGE = ("Breaks not used to gain an advantage ('and gained nothing from it', 'and not used to help it "
                    "score').")
    UNINTENDED = ("Breaks that officials judge were not done on purpose, or not for the purpose the rule names "
                  "('inadvertent'): the rule forbids only deliberate acts ('may not deliberately block the hatch', "
                  "'intentionally drop crates', 'in an attempt to jam the gate'). A sibling rule 'whatever the "
                  "intent' lists no such word.")
    NOT_RECKLESS = ("Breaks that officials judge were not reckless (not careless of a plain risk): with UNINTENDED "
                    "in one Excuse, for a rule that forbids acts done 'intentionally or recklessly'.")
    DAMAGE = ("Breaks that come from damage to the robot during play, not from its design ('due to damage'); "
              "'and gained nothing from it' joins NO_ADVANTAGE in an Excuse.")
    SAFETY = "Breaks made for safety ('unless for safety', 'in cases concerning safety')."
    HELPFUL = "Breaks that officials judge were meant to help ('contact meant to be helpful')."
    PERMITTED = ("Breaks an official allowed ('unless granted permission by the head official'); the permission is "
                 "given at the event, so a program cannot tell whether it was.")


class Trigger(Word):
    """A condition that makes a tier of consequences apply. Officials judge all of them. When the violation
    happens (before, during or after the match, or in a period) is the tier's `when`, not a trigger."""
    LONGER_THAN_MOMENTARY = "It lasts longer than momentary (see Game.momentary_under)."
    CONTINUOUS = "It lasts longer than continuous (see Game.continuous_over)."
    REPEATED = "It happens more than once in the match."
    EGREGIOUS = "Officials judge it extreme or serious."
    LATER_OFFENSE = ("It is a later violation of the same rule at the same event, in this match or an earlier one "
                     "('if it happens again at the event').")
    LATER_MATCH = ("The same rule was already broken in an earlier match at the event ('if it happens again in a "
                   "later match'); further violations within the first match do not count.")
    NOT_QUICK_FIX = "The problem cannot be fixed quickly."
    OPPONENT_CANNOT_DRIVE = "The opponent robot can no longer drive because of it."
    IT_SCORES = "The violation leads to scoring."
    GAINS_ADVANTAGE = ("Officials judge it was used to gain an advantage ('if it was strategic', 'if done to gain "
                       "an edge'): the opposite of Allowance.NO_ADVANTAGE. 'If it blocks or helps a score' is a "
                       "Causes on that scoring state instead (prevents True, or False).")
    OTHER_STATED = "Another condition the rule states; the tier's `stated` holds its words. Officials judge it."


class Times(Word):
    """How many times a penalty is given for one violation."""
    ONCE = "Once per violation."
    PER_ITEM = ("Once for each item involved (each game piece, each thing contacted). 'One more for each separate "
                "contact' is not this: each contact is its own violation, ONCE each.")
    PER_ITEM_OVER_LIMIT = "Once for each item beyond the number the rule allows."


class Whom(Word):
    """Who a scoring effect of a violation applies to."""
    VIOLATING_ROBOT = ("The robot that broke the rule; for a rule a person or team equipment breaks, that team "
                       "(its robot).")
    VIOLATING_ALLIANCE = ("The alliance that broke the rule: every team on it, when the rule itself gives the "
                          "cost to the alliance ('a minor for the alliance'). A card a rule gives the team stays "
                          "VIOLATING_ROBOT even where the sources say cards go to the whole alliance in playoff "
                          "matches: a disqualifying one already costs the whole alliance there (`explain "
                          "PenaltyEffect`), and cards adding up per alliance is an AddsUp per EACH_ALLIANCE.")
    INVOLVED_PARTNER_ROBOTS = "Robots of the violating alliance that took part, such as a partner supporting it."
    AFFECTED_OPPONENT_ROBOTS = "The opponent robots the violation touched or affected."
    OPPONENT_ALLIANCE = "The alliance opposing the one that broke the rule."
