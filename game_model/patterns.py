"""Manual phrasings and where they go: `python -m game_model patterns [WORD ...]`.
Each pattern is (what the manual says, where it goes). The words are general or from the invented example
game; no real game's nouns or rules."""

import re

from .patterns_found import FOUND_PATTERNS
from .patterns_join import JOIN_PATTERNS
from .patterns_play import PLAY_PATTERNS
from .patterns_time import TIME_PATTERNS

PART_PATTERNS: tuple[tuple[str, str], ...] = (
    # values of parts
    ("'(nominal)', 'rated for', 'maker's specification', a 30 A breaker, '1/4 in. pipe thread'",
     "Limit with basis=STATED_BY_MAKER: it bounds what the maker states, not what the part measures."),
    ("'approximately 2 in. (nominal)', 'about 3 in. nominal'",
     "Limit STATED_BY_MAKER least = most = the nominal number (what it is sold as); 'approximately' is about the "
     "measured size, which this rule leaves free: no MEASURED bound unless the rule gives one (then `or_meets`). "
     "'Nominal size 7 in., +/- 0.1 in.' (a spread printed with it): `patterns plus or minus`."),
    ("'the width applies to most of each letter; thin flourishes are fine' (a note easing part of a part)",
     "the Limit on the part, with `excludes` = a ROBOT_PART for the bits the note lets be thinner; 'most of' "
     "is the inspectors' judgment (judged_by INSPECTORS), the note in the quote."),
    ("'rated 5 W when run without pause', 'peak rating' (which of several ratings)",
     "basis STATED_BY_MAKER means the rating the rule names; conditions such as 'at 12 V' are Measured."),
    ("'at any speed', 'under any load' (the bound holds over a whole range of another measure)",
     "no condition: the Limit holds at every value of the other measure, and a claim gives the worst case."),
    ("'unpowered', 'draws no power' (equipment that may use no power)", "a Limit POWER most 0 W on it."),
    ("'preset or adjustable to', 'adjusted to no more than', 'set to release at'", "Limit with basis=SETTING."),
    ("'either sold as 2 in. or measuring 1 3/4 to 2 1/4 in.', 'board sold as 10 mm or as 3/8 in.'",
     "ONE Limit: its own bound is the first way, `or_meets` holds a Bound per other way (any one is enough)."),
    ("'a gap no deeper than A or no wider than B' (either of two different measures meets the rule)",
     "a Limit on one measure with a Measured condition that the other is beyond its bound (the rule bites only "
     "when the other way fails); `or_meets` is for other ways on the same measure."),
    ("'hoses rated 10 bar or more, or, past the reducer, rated 5 bar or more' (another way to meet the rule that "
     "holds only for some parts)",
     "two Limits, both applying: the looser bound (5 bar) on every such part, and the stricter (10 bar) with the "
     "part state 'past the reducer' (Actor.PART) in its `excludes`. `or_meets` is for ways with no condition."),
    ("'18 AWG, or a signal cable of kind K with 2 pairs' (a table cell met by a gauge, or by another kind of item "
     "with a count of its own)",
     "the gauge Limit on the wire, with a ROBOT_PART Thing for the cable kind in its `excludes` (that cable is "
     "not bounded by the gauge), and a Limit COUNT of the cable's pairs (subject a Thing for one pair, per the "
     "cable or the circuit it serves), least = most as printed. `or_meets` holds only another value of the SAME "
     "measure."),
    ("'blinks faster than about 3 Hz', 'level: within about 4 deg', 'about 2 m apart' (an approximate bound or "
     "definition)",
     "the stated number, with edges as worded; 'approximately' leaves the latitude to those who judge it "
     "(`judged_by`), and a Dimension of a definition says Exactness.APPROXIMATE. A latitude the sources state "
     "('measured with a tolerance of 1/8 in.') is the Limit's `tolerance`. A note that a setup count 'may vary by "
     "about 10' or 'may fluctuate around +/- 10' (staff cannot count exactly): the Supply keeps the stated numbers "
     "and cites the note, a reading line says so; never least and most worked out from it, and no Dispute: the "
     "note adds a variation, it does not state another value."),
    ("'the cell is 20 x 10 x 5 cm, plus or minus 2 mm' (a bought part's sizes with a stated spread)",
     "Limits basis MEASURED at the stated numbers with tolerance 2 mm (the spread is how far a measured part may "
     "lie off them); never STATED_BY_MAKER bounds the sources do not print."),
    ("'12 AWG (2.5 mm2)', '50 Wh (10000 mAh at 5 V)', '30 cm (~12 in.)': a value in parentheses",
     "a conversion, not a second rule: enter only the first value (the one the rules say governs)."),
    ("'market value', 'cost of materials and labor'", "Measure.COST with basis=MEASURED."),
    ("'all sizes in this section are nominal and measured with a tolerance of 1/8 in.' (how a section's bounds "
     "are measured)",
     "each Limit of the section keeps the stated bound, gets tolerance = 1/8 in. and cites the section; `robot` "
     "passes a measured value up to the tolerance beyond. 'Nominal' field sizes: Dimensions with Exactness.NOMINAL."),
    ("'density between 2 and 4 lb/ft3'", "a Limit DENSITY on the material's part (Density in lb/ft3 or kg/m3)."),
    ("a value the rule works out from the maker's data by a formula it gives ('output power = stall torque x free "
     "speed / 4, at most 5 W')",
     "a Limit basis STATED_BY_MAKER on that value; the claim gives the worked-out number; the formula stays in the "
     "quote. Mechanical output power is Measure.OUTPUT_POWER, never POWER (electric input). 'Stall current at most 4 "
     "A at 6 V': CURRENT, STATED_BY_MAKER (stall is the maker's rating the rule names; the claim gives that one), "
     "with a Measured VOLTAGE 6 V condition; 'rated input power 10 W when run without stopping, at 12 V': POWER the same way."),
    ("'the center of each bar is 1 m above the carpet', '20 deg from vertical'",
     "a FEATURE for the center, TOP_ABOVE 1 m from Datum.FIELD_CARPET; an angle from vertical is ANGLE from level "
     "(90 minus it)."),
    ("'if pneumatic parts are used', 'if fewer than 2 loaders'",
     "a Measured COUNT condition (least 1, or most 1) on that part or role."),
    ("'... at 12 V', 'capacity at a 10-hour rate', 'rated when run without pause at'",
     "a Measured condition: the value the rule is tested at (same basis as the rating; a rate's time is DURATION)."),
    ("'at least 5 kohm resistance', '2 microfarads or less'", "Measure.RESISTANCE / Measure.CAPACITANCE."),
    ("'firmware 4.2 or later', 'software version 7.1 or newer', 'image 9_v3.1 or later', 'revision 2.0 or 2.1'",
     "Limit VERSION, basis MEASURED: the numbers in order, letters and separators dropped (Version(9, 3, 1)); "
     "a hardware revision too ('2.0 or 2.1': least Version(2, 0), most Version(2, 1)). Never a label 'or later'. "
     "A rule that differs by a part's revision ('for revision 1.5: ...; for 1.0: ...'): a row per branch, each "
     "with a Measured VERSION condition on that part, least = most the revision."),
    ("allowed models or part numbers; 'only motor kinds M1 and M2', 'only these controllers may be used', a "
     "table of allowed parts (an allow-list of one kind of item)",
     "Must.ONLY_THESE, actor the robot (who obeys), `among` a ROBOT_PART Thing for the kind the rule names "
     "('motor'; copies Blank.NOT_APPLICABLE, part_of the robot), one Thing per allowed item in "
     "involves (a part number or model is a name, so a label; never part_of the kind). Two lists on one robot "
     "(motors, controllers) then never bind each other's items, and a motor the table leaves out is forbidden "
     "though no row names it (`check` allow-list-kind). Lists on what one part may hold ('only these "
     "breakers in the power board', 'only these fuses in it'): actor that part, `among` each list's kind. A "
     "revision the table gives with a model is a VERSION Limit on that model's Thing; a member allowed only for "
     "one use is that part state on the list, typed by its conditions. 'Motor M3 only with its own built-in "
     "controller': M3 on the motor list bare, and an allow-list each way (actor M3, ONLY_THESE among the "
     "controller kind: its built-in one), never a part state whose meaning is only its label."),
    ("'signal flags with no power source of their own', 'decorative items', 'fans not part of a computer', 'a "
     "regulator not feeding the receiver' (a kind narrowed by a quality, in a list or a count)",
     "the Thing for the plain kind, and the quality as a part state (Actor.PART, the kind bare in involves) typed "
     "by what makes it ('no power source': a Measured COUNT of a power source part_of it, per=(the kind,), most 0; "
     "'part of a computer': part_of), on the allow-list through Copy(state, OWN) or in the Limit's `excludes`; "
     "a quality only officials can judge "
     "('reasonable') is a judged part state with its reading line. Never the qualifier in the Thing's label: the "
     "statement check lists such labels (LABEL_NARROWS)."),
    ("'wires only in red or black', 'fastened only by clamps or straps', 'only these changes may be made' (an "
     "allow-list of qualities, methods or acts, not of parts)",
     "a part state per allowed quality or method (Actor.PART, the part bare in involves: 'wire with red "
     "insulation', 'console fastened by a clamp'), listed through Copy(state, OWN) on an ONLY_THESE whose actor "
     "is who obeys (the robot) and `among` the part's kind. Never a made-up ROBOT_PART standing for a colour or a "
     "method."),
    ("'15 A or lower for fuses in device B' in a rule on a part several devices hold (a value that differs by "
     "the holder)",
     "a Thing for the part in each holder, part_of that holder ('fuse in A', 'fuse in B'); the Limit on B's, the "
     "other rule on A's. Never 'for device B' in a comment or a label."),
    ("'only network ports 2100-2110, 2200 and 7000-7010', 'channels 0 to 9', a table of allowed port numbers",
     "a Limit ID_NUMBER (IdNumber) basis SETTING on what uses them (a ROBOT_PART such as the link to the "
     "console): least/most the first range, `or_meets` a Bound per other range or number; each port used meets "
     "any one of them. A table whose entries name kinds ('A/B 2100-2110', 'A 2200', 'B 2300': protocols, "
     "channel types): a ROBOT_PART per kind ('port used over A'), ONE Limit on a GROUPING of them, its own "
     "bounds the first entry, a Bound per other entry, each with `only` = the kinds it names when not all (the "
     "Limit's own `only` too, when no entry names every kind: 'A/B 2100-2110; C 80'). Each kind the table "
     "prints is a kind, read as printed. Each number is written once; a claim names the kind's Thing. What each "
     "port is for stays in the quote."),
    ("'must be connected to either A or B' (a choice of connection points or power sources)",
     "Must.ONLY_THESE over one Thing per option; numbers that come with one option ('with a 10 A fuse') are "
     "Limits on that option's parts (part_of its Thing); 'the only load on it': Limit COUNT per=(it,) most 1."),
    ("a table of which items may go on which ('Yes', 'No', 'up to 3 per driver board', 'one per port')",
     "per column kind, an allow-list (Must.ONLY_THESE) of the row kinds it may take; per cell with a number, a "
     "Limit COUNT, subject = the row kind (or a GROUPING of the kinds the table groups), per = (the holder the "
     "cell names: the device, or its channel Thing). A table gives most only, never least; '(multiple)' needs no "
     "Limit. Loop over the table in the season file, cell by cell as manual.md's HTML table gives them "
     "(rowspan/colspan: a merged cell holds for each row it spans)."),
    ("'unless noted, each board drives a single load; the table allows more of some kinds' (a default count "
     "with exceptions)",
     "first find the OUTPUTS: a device with several separate outputs (cells that say 'per port'; other rules "
     "that connect one kind to its own port, as a pump on a pump output and valves on valve channels) gets a "
     "ROBOT_PART Thing per kind of output, part_of it; a device with one output is its own. The default is per "
     "output: a Limit COUNT of all loads (a GROUPING) per=(output,) most 1, with the condition Measured COUNT "
     "per=(output,) least 1 on a GROUPING of the kinds the table does not note ('an output driving any un-noted "
     "load drives only 1'); each noted count is a Limit per its own holder ('up to 3 per board', 'one per "
     "port'). Never `excludes` on the most-1 Limit: it would count only the un-noted loads. Check it with "
     "`robot` claims that name copies: one plain load alone passes, a plain load beside a noted one on one output "
     "fails, a pump and valves on their own outputs pass."),
    ("'a wire on a circuit whose breaker is over 30 A', 'if that controller drives a motor of kind K', 'if a frame "
     "side is shorter than 30 cm, that side must be fully covered' (a condition on the same copy)",
     "the Limit's `per` names the holder ((EACH_ITEM, circuit) for each wire; (controller,) for a count) and the "
     "Measured condition has per=(that holder,): the same copy (`explain Measured.per`; check same-copy). 'That "
     "side fully covered': a Limit LENGTH most 0 on the uncovered stretch (a ROBOT_PART part_of the side), per "
     "(EACH_ITEM, side), condition the side's LENGTH per (side,). Claims name each copy (`explain Claim`). The "
     "stretch is picked out by a quality inspectors see (covered or not): the statement check lists its label "
     "under LABEL_NARROWS, answered by a reading line, as for any judged quality."),
    ("a kind told apart by what it powers or holds ('a junction box with a pump on it', 'a regulator not "
     "powering the receiver')",
     "no Thing per label: Limits on the circuit or device per that holder, with Measured COUNT conditions per=(the "
     "holder,) on what it holds (least 1: 'with a pump'; most 0: 'not powering the receiver')."),
    ("'wires the maker fitted need not meet this, provided their breaker is the lowest the device runs on', "
     "'this does not apply to X, as long as ...' (an exception that holds copy by copy, on a judged quality with no number)",
     "a part state (Actor.PART, the part bare in its involves, the other part it relates to beside it) in the "
     "Limit's `excludes`, bare: each copy in that state is left out, every other copy is measured. Claims list "
     "it in their excludes. On a holder instead ('a circuit whose breaker is the lowest that works'): a "
     "Measured COUNT of the part state per that holder, least 1 (holds) or most 0 (does not)."),
    ("'a relay that feeds the pump may have its fuse swapped for a breaker' (an exception to a "
     "no-change rule, tied to what that copy serves)",
     "a part state of the relay ('feeds the pump, its fuse swapped for a breaker') in the no-change "
     "Requirement's `excludes`, Copy(state, OWN). Where only the listed parts may be used, the state is a "
     "member of that allow-list too."),
    ("'port A, or port B only with its selector set to off' (an allow-list member allowed only in one setting)",
     "ONLY_THESE involves = (port A, Copy(part state 'port B, selector off', OWN)): the part state names "
     "port B (and the selector) in its involves."),
    ("'wired to exactly one of the following', 'on exactly one breaker' (exactly one, from a list)",
     "the allow-list (ONLY_THESE) says which; the count is a Limit COUNT least 1 most 1 on a ROBOT_PART Thing "
     "for the connection (part_of the item), per (the item,): each copy has exactly one."),
    ("'at least 5 kohm from the battery lead to the frame' (a value between two points)",
     "a Limit RESISTANCE, subject the first point, reference the second (Copy(frame, OWN)); the whole "
     "of the reference counts."),
    ("'the device that powers the receiver must be connected to A or B' (a part picked out by what it serves, in "
     "a rule people judge)",
     "a ROBOT_PART Thing for that supply circuit, with the receiver and the supplying device part_of it: the "
     "Requirement's actor is the device in that circuit (structure says which, not the label); ONLY_THESE over "
     "the allowed connection points. A Requirement has no `per`, so a Measured condition in it holds when it "
     "holds anywhere on the robot; the same copy is said only by a Limit's `per`."),
    ("'10 A or less, but one fuse may be 15 A if it feeds the pump', 'no other 80 A main switch may be used' "
     "(items picked out by their own rating)",
     "a Thing for the excepted item, beside (not part of) the general kind, with a Dimension of the rating that "
     "defines it, so the value is in a row: the general Limit never reaches it (no `excludes` needed), a Limit on "
     "it bounds its rating, and a COUNT Limit per robot, most 1, says 'one' or 'no other'."),
    ("'lights that are not built into a display' (a kind told apart by what it is part of)",
     "two Things whose part_of says it: the lights the rule means part_of the robot, the built-in ones part_of the "
     "display; the rule names the first."),
    ("'after the regulator', 'on the stored-air side', 'that channel', 'a motor controller's circuit'",
     "a ROBOT_PART Thing for that part of the circuit; the device and the parts named by their place in it (its "
     "breaker, its wire) are part_of it; Limits on them; `excludes` it from the general Limit."),
    ("a table row 'breaker up to 30 A, 1 per breaker' for a kind of circuit; '3 total' across three kinds",
     "one circuit Thing, its breaker and wire part_of it: Limit CURRENT STATED_BY_MAKER most 30 A on the breaker, "
     "per (EACH_ITEM, circuit), with a Measured COUNT condition per (circuit,) least 1 on the device kind (the "
     "same circuit); Limit COUNT of the device kind per=(circuit,) most 1; '3 total': the COUNT on a GROUPING."),
    ("'matching the rating marked on its socket', 'a rating equal to the one marked on its holder' (a relation "
     "to a value the manual does not print)",
     "a Requirement naming both things (MUST, judged at inspection): no number exists to bound. An allow-list that "
     "lets such parts in names the part kind (`involves`); never a part state whose label holds the relation."),
    ("'all pads in a set the same diameter and density', 'identical to each other' (sameness among copies, no "
     "number)",
     "a Requirement on the part, judged by inspectors; any stated number for each copy is its own Limit."),
    ("'no larger than the fuse rule N permits for that device' (a bound set by another rule's numbers)",
     "one Limit on a GROUPING of both parts (fuse and breaker), per the device, citing both rules, so each "
     "number is written once; never the other rule's numbers copied."),
    ("'the cost of each individual item', 'a kit sold for one use counts as one item'",
     "a Limit COST per EACH_ITEM on the part; what counts as one item is how a claim is built and stays in the "
     "quote."),
    ("'all removable fasteners may be considered part of either the bumpers or the robot' (the team's choice "
     "of whole)",
     "part_of the whole the sentence names first, with a reading line; a claim excludes or includes it as the "
     "team counts it. Never two rows for the one part."),
    ("a color ('insulation red or black by polarity', 'digits white, or outlined in white at least 2 mm wide')",
     "a Requirement (people judge colors); the number is a Limit on the outline (a ROBOT_PART), which binds only "
     "robots that have one: white digits have no outline to measure."),
    ("'must not be modified, except as follows: brackets may be changed, tubing may be cut'",
     "a Requirement MUST_NOT; parts it exempts are `excludes` (Things part_of the item); kinds of work it allows "
     "stay in the quote."),
    ("'made before the season opens', 'created after the game is revealed', 'work done in under 20 minutes'",
     "a Requirement: people judge it (a part state 'made before the season opens' in `excludes` or on an "
     "allow-list when the rule exempts such parts). COVERED: it says what the robot is made of."),
    ("'above the floor' where team equipment stands", "reference=Datum.FLAT_FLOOR; another surface: a FEATURE."),
    ("starting configuration sizes ('in its starting configuration, no part ... outside')",
     "Limit with when=(Stage.MATCH_START,) only, though inspectors check it; INSPECTION is any configuration."),
    ("'everything presented at inspection may weigh at most X' (all mechanisms, spares included), 'A and B "
     "together may weigh at most X' (a total over several items)",
     "a Limit MASS at Stage.INSPECTION on a GROUPING of what is presented, per=(Per.EACH_ROBOT,): the total for "
     "one robot. per=(Per.EACH_ITEM,) would bound each member on its own (a 115 lb robot and 140 lb of spares "
     "would pass). How inspection is run is OUT_EVENT."),
    ("'small bumps up to 5 mm are not counted as part of the frame'",
     "a definition, not a rule to obey: a ROBOT_PART Thing for them and a Dimension of it (EXTENSION, most)."),
    ("'parts outside its frame outline', 'anything above its bumpers' (parts picked out by where they are)",
     "a ROBOT_PART Thing for them with a Dimension that places them (EXTENSION from the frame outline, Band least "
     "0, nominal and most Blank; or BOTTOM_ABOVE from the bumpers): the place is in a row, not only the label. "
     "'Outside its frame outline (except its bumpers)': the same Thing with leaves_out=(bumpers,), since the "
     "bumpers are in that place too."),
    ("'only via its bumpers', 'the robot (excluding its bumpers)', 'any part but its arm', 'the rest of the body' "
     "(a whole less some of its parts)",
     "a Thing part_of the whole with leaves_out=(those parts,): every other part is in it (`explain "
     "Thing.leaves_out`). 'May touch the posts only via its bumpers': the posts stay on the only-contacting "
     "list, and a second Touches(part=the robot less its bumpers, things=(posts,), touching=False). Never a "
     "Thing whose label alone says 'excluding' (the statement check lists it), and never a split by place alone "
     "when the place holds the part left out."),
    ("'contacted by an opponent whose bumpers are in its zone', 'touching a partner that is on its perch' (a "
     "robot touched, with a condition on that robot)",
     "that robot's own state (where it is or what it is in, defined from its owner's side), named in "
     "Touches.things through Copy(state, OPPONENT) or Copy(state, OWN): touching a robot in that state. Not "
     "Tested.OTHER_ROBOT, which is for a state between two robots whose involves names the robot and whose "
     "conditions do not touch it."),
    ("a part a robot may not have ('the fuse on the second kind of power board', rules for air parts)",
     "Limits on that part bind only robots that have it: nothing to measure otherwise. 'if used': a Measured COUNT."),
    ("'stored energy may come only from: springs, a lifted counterweight, sealed gas cylinders' (an allow-list "
     "of ways or sources of energy, not of parts)",
     "Must.ONLY_THESE over one Thing per item, the part or point that holds it: a ROBOT_PART ('springs and other "
     "parts that store energy by bending'), a FEATURE for a point whose rise stores it (the counterweight's or "
     "the robot's center of mass, part_of it). 'Non-electrical sources of energy shall come only from': the kind "
     "in `among` is the rule's own term (a Thing 'non-electrical energy source'); its label is answered at "
     "LABEL_NARROWS by a reading line, as the kind 'motor' would be."),
    ("'a lamp may blink at most 4 times a second' (a rate)", "a Limit FREQUENCY most 4 Hz (Frequency(4, 'per s'))."),
    ("'cfm', 'scfm' (standard cubic feet per minute)", "Measure.FLOW; both units are read alike (`explain Flow`)."),
    ("'3 working days', '20 minutes before' in a definition or an event procedure",
     "leave it in the quote: no fixed amount (working days) or an event matter; never a Duration guess."),
    # geometry and places
    ("measured from a corner, an edge, a center, the far side", "a FEATURE Thing, part_of what it is a point of; "
                                                                "DISTANCE or HORIZONTAL_DISTANCE."),
    ("'18 cm x 7 cm x 16 cm' (sides not named)", "one FEATURE per printed side, each a LENGTH."),
    ("the angle at a corner ('corners of less than 150 deg')", "Measure.ANGLE of the corner FEATURE, reference "
                                                               "Blank.NOT_APPLICABLE."),
    ("'must not wrap around corners sharper than 135 deg' (a part may not cover or touch things beyond a bound)",
     "a Limit ANGLE least 135 deg on a FEATURE for the corners it wraps around (part_of what it covers): each such "
     "corner on its own. Never a Requirement with a Measured condition, which holds if any corner anywhere is "
     "sharp."),
    ("'pads must stay within the pad band' (a part inside a zone the rules define by heights from the floor)",
     "two Limits on the part citing both rules: BOTTOM_ABOVE least the zone's bottom and TOP_ABOVE most its top, "
     "reference Datum.FLAT_FLOOR: numbers `robot` checks a design against. The zone keeps its own Dimensions: "
     "this pair is the one sanctioned repeat of a number, because `robot` reads Limits, never a Zone. Which way: "
     "'within' (the part inside the band) is this pair; 'filling' (the band inside the part) is BOTTOM_ABOVE "
     "most the bottom and TOP_ABOVE least the top."),
    ("'pads must fill the whole pad band', 'must cover the band' (the zone inside the part)",
     "the opposite pair: BOTTOM_ABOVE most the zone's bottom and TOP_ABOVE least its top, on the part that must "
     "cover it ('within', the part inside the band, is BOTTOM_ABOVE least and TOP_ABOVE most). A rule elsewhere "
     "that points at this one ('pads leave the band (see X)') uses the same pair."),
    ("'pads lifted out of the band', 'bumpers out of their zone', 'its pads leave the band repeatedly or for more "
     "than a moment' in play (a part leaving a zone, as a state)",
     "first read the rule that defines the zone's relation to the part ('see X'): when the part must FILL the band "
     "(it is taller than the band), 'lifted out' breaks that pair, so the play rule is the same Limit pair "
     "(`patterns filling`) with its own time and cost ('repeatedly or for more than a moment': its only tier has "
     "applies_if (REPEATED, LONGER_THAN_MOMENTARY), so one brief leave costs nothing; no robot state 'out of "
     "the band' is needed, and a Measured height has no reference); NOT_ENTIRELY_IN would hold for every legal part. Only when "
     "the part fits inside the zone: a robot state with InZone(ACTOR, that part, NOT_ENTIRELY_IN, Copy(zone, OWN)), "
     "and 'may not act such that pads are lifted out' is MUST_NOT a Causes of that state (Copy(state, OWN))."),
    ("a table cell merged across several rows ('12 AWG' spanning two breaker bands and two named wires), or "
     "continued past a page break",
     "the cell holds for every row it spans: rows that differ only in what they name (wires between named "
     "devices) are ONE Limit on a GROUPING of those things; rows that differ in a condition (a band of breaker "
     "ratings) are one Limit per band, the same number in each, as the table states it per band: the split rule "
     "(conditions differ), not a number written twice. Never Things invented to make the bands one row."),
    ("a table whose rows overlap ('fuse up to 10 A: 22 AWG; fuse up to 2 A: 28 AWG')",
     "the narrower row governs its band, since every Limit applies: write disjoint bands. 'Over 2 A, up to 10 "
     "A' is two Measured conditions on the fuse (most 10 A, ALLOWED; least 2 A, BREAKS), as one `edges` covers "
     "both bounds; the other Limit's condition is most 2 A, ALLOWED."),
    ("'dropped from 1 m, it bounces to 60-70 cm'",
     "two FEATUREs of the piece (at the drop, at the top of the bounce), each a BOTTOM_ABOVE Dimension."),
    ("'the bin closest to its station', 'the one farthest from its station', 'each bin is shared' (a copy at "
     "each alliance's end that both may use)",
     "the Thing or Zone belongs EACH_ALLIANCE: each alliance's copy is the one nearest it; 'farthest' is "
     "Copy(it, OPPONENT). Never SHARED, never a separate row labelled 'closest' or 'farthest'. 'Shared between "
     "alliances' beside 'the one closest to its alliance' means either may use either copy: a reading line, and a "
     "rule about using any copy names Copy(it, ANY)."),
    ("'5 slots on each rack' (parts of a thing with several copies)",
     "`copies` counts all of the owner's: 2 shared racks with 5 each is SHARED, 10; one rack per alliance: "
     "EACH_ALLIANCE, 5."),
    ("'the tray holds about 8 crates' (how many pieces a place holds)", "a Dimension HOLDS of the place."),
    ("'the far side of the center line', 'the final 20 seconds', 'except during the final 20 s'",
     "a Zone (its geometry in Dimensions or Locations) or a WINDOW Period (its start and end hold it); 'except "
     "during': `when` = a WINDOW for the rest."),
    ("'robots may not cross the boundary plane', 'loaders may not reach past the plane' (going beyond a virtual "
     "boundary, tested from either side)",
     "a Zone with ZoneForm.PLANE and a Limit EXTENSION most 0 with the plane as reference (Copy(plane, ANY) when "
     "each alliance has one), subject the robot or the person's role: past it from the side the tested one is "
     "on, so one plane serves rules for robots on one side and people on the other."),
    ("'from outside the field', 'pieces that leave the field are put back' (a place beyond the field)",
     "a Zone of its own for the space outside the field, citing the rule; fine as a Route's from_place."),
    ("'pieces that leave the field other than through the hatch are put back by staff'",
     "a Route whose `pieces` is the piece state ('left the field other than through the hatch', the same state a "
     "rule against ejecting names), moved_by a PERSON Thing for staff."),
    ("'the area includes neither the loading zone nor the hatch' (what a zone does not contain)",
     "separate Zone rows, neither part_of the other: a zone holds only what is part_of it; the words stay in the "
     "quote."),
    ("'inside the outline of its frame seen from above', 'the space above its bumpers'",
     "a Zone belonging EACH_ROBOT, part_of the robot; Copy(zone, OWN) is the tested robot's own, Copy(zone, "
     "OPPONENT) an opponent's."),
    ("'up to 3 per driver board', '1 per alliance in each area' (areas both alliances use, one nearest each)",
     "Limit COUNT with per=(that Thing,); for each alliance in each copy: per=(Per.EACH_ALLIANCE, the Zone). A "
     "Thing or Zone in `per` counts every owner's copies alike, so no Copy is needed there."),
    ("'may not contact anything outside the field', 'anything outside the area in which they started'",
     "outside the field is a place: a Zone for the space outside the field and Touches(things=(), within=(that "
     "Zone,)) (excludes=(the field) would count robots and pieces on the field as outside). For a starting "
     "area: things=(), excludes=(Copy(that area, OWN)), and see 'started'."),
    ("'forbid', 'no part may be ...', 'a robot may not have a part that ...', 'may not be in control of a crate "
     "that ...' (a part's or piece's state the rule forbids)",
     "a Limit COUNT most 0 of that part or piece state per EACH_ROBOT (subject the state; Copy for an opponent's "
     "pieces), with the rule's time and cost: a Requirement's demands take place, contact, a state of the actor "
     "itself or an effect, never a Measured. The actor's own state ('may not be held up by a partner'): "
     "MUST_NOT with demands=(InState(...),)."),
    ("'has completely left the zone from which it started' where the zone has several copies ('the start box it "
     "began in', one of two per alliance)",
     "a robot state per copy 'started in box k' (InZone ENTIRELY_IN Copy(box k, OWN), decided_at Instant(0)), a "
     "state per copy 'still partly in box k, where it started' (InState of the first, InZone PARTLY_IN that "
     "copy), and the scoring state InState holds False of each of those: it started in one, so the others never "
     "hold. One Zone per copy only because the rule tells them apart; sizes stay on their GROUPING."),
    ("the same kind printed under two names ('Acme M1 motor' in one table, 'AM M1' in another; a maker's full and "
     "short name)",
     "one Thing for the kind, labelled as the first table prints it; every row of either table names that Thing; "
     "a reading line gives the other name. Two Things would let a count or allow-list miss the other's items."),
    ("'except the hatch', 'items A-C exclude pieces'",
     "`excludes` on the Touches (contact) or on the Requirement (anything else it covers)."),
    ("'a loader feeding crates to its own robot is an exception to this rule' (an exception that is a way pieces "
     "move)",
     "a Route for that move, in the Requirement's `excludes`; 'interact with' broader than contact stays in words."),
    ("'tanks, except white ones', 'any wood except balsa' (an exception inside an allow-list)",
     "Must.ONLY_THESE with the exception in `excludes`: it comes off the list, so it is not allowed. Items the "
     "source says are not of that kind at all ('these devices are not pneumatic parts') are simply not listed."),
    ("'directly or through a crate', 'robots and anything they hold', 'directly or indirectly interact'",
     "Touches.via = (the piece kind,); 'contact a crate that is touching a robot': things=(robot,), via=(crate,). "
     "'Interact', beyond contact, is judged: the Requirement's typed demand is the contact, the rest its quote."),
    ("'drivers may not touch crates', 'may not contact an opponent's crates'",
     "Touches with things=(Copy(crate, ANY),) / (Copy(crate, OPPONENT),): every per-alliance kind says whose."),
    ("'into a hatch while a robot is in that hatch'", "Copy(hatch, SAME_COPY) in the Requirement's condition."),
    # whose copy
    ("'its', 'their', 'opponent's', 'opposing', 'either alliance's', 'any robot' (whose copy of a thing, zone, piece "
     "or state)",
     "a Copy at that reference: Copy(row, Side.OWN / OPPONENT / ANY), seen from the one the row is about (the "
     "tested robot or person; for a fact, the owner of its subject). A row with a copy per owner is always named "
     "through Copy where a field accepts one (`check` refuses it bare); a SHARED row is named bare."),
    ("'a partner robot', 'a member of its own alliance', 'another member of its alliance', 'its partners' (the "
     "other members of its own alliance; for people of each team: a GROUPING belonging EACH_ALLIANCE)",
     "Copy(row, OWN) of a row that belongs EACH_ALLIANCE: the robot row (its copies are the alliance's robots), "
     "or for people a GROUPING of the roles that belongs EACH_ALLIANCE ('alliance members'); itself is moot. A "
     "condition on the partner ('unless the partner is on its perch') tests Tested.OTHER_ROBOT."),
    ("'the station to which the team is assigned', 'drivers of that team' (one team's copy, not its alliance's)",
     "the row belongs EACH_TEAM (roles: each team brings its own drive team) and the rule names Copy(it, OWN): "
     "MUST demands InZone(console ENTIRELY_IN Copy(station, OWN)); 'operated only by its own drivers': ONLY_THESE "
     "involves Copy(driver, OWN)."),
    ("'from the edge of A to the B' where B is the opposing alliance's copy; 'attached to / in line with the "
     "opposing wall'",
     "a Dimension of A (or its FEATURE) with reference=Copy(B, OPPONENT); 'attached to' or 'adjacent to' with no "
     "number: HORIZONTAL_DISTANCE nominal 0 from Copy(wall, OPPONENT)."),
    # effects, not contact
    ("'may not cause staged pieces to move', 'may not move a scored piece out of an opponent's bin', 'eject', "
     "'strand', 'damage or impair', 'tip over' (an effect, whether or not by contact)",
     "MUST_NOT with demands=(Causes(change=the state, within=..., prevents=False),): the state is an Achievement "
     "of whatever ends up in it (a piece state 'moved from its starting place', a robot state 'impaired', an "
     "element state 'its gate moves', 'a field element damaged'), named through Copy when it has owners (a SHARED "
     "element's state bare); `within` holds 'from an opponent's bin', 'staged on the opposing side'. Never a "
     "Touches: touching is not the rule."),
    ("'may not cause or prevent the movement of X'",
     "two Requirements citing the rule: Causes(prevents=False) and Causes(prevents=True)."),
    ("'may not impair an opponent by contact inside its frame outline' (an effect and a contact together)",
     "MUST_NOT with demands=(Causes(...), Touches(...)): several demands are forbidden together."),
    ("'contact inside the hatch', 'contact inside the outline of the opponent's frame seen from above', 'crates "
     "still in place on the far half'",
     "Touches.within = the zones where the contact happens (Copy(robot-owned zone, OPPONENT); Copy(half, "
     "OPPONENT)); InZone is where the tested one stands. 'except momentary contact inside the hatch': two rows, one "
     "excluding Copy(hatch, ANY), one with within=(Copy(hatch, ANY),) and allowance MOMENTARY. The bare piece "
     "state with an opponent's `within` works only when the state's definition names no sides ('still in "
     "place'); a state defined by its alliance's goal or robots is read from the other side as Copy(state, "
     "OPPONENT) (`check` empty-within; `patterns scored in an opponent`)."),
    ("'directly or through a crate it controls'", "Touches.via = (that piece state,) (a state 'controlled by it')."),
    ("'a crate the robot controls', 'a crate one of the two robots controls', 'a crate a robot of that alliance controls' (pieces "
     "by which robot controls them)",
     "ONE piece state 'controlled by that robot' (the robot bare: the one the row using it is about); a rule reads "
     "it from the other side with Copy: Copy(it, OPPONENT) is 'by an opponent', Copy(it, ANY) 'by any robot'. "
     "'Contact with an opponent through a crate that one of the two controls': via = (controlled, Copy(controlled, "
     "OPPONENT)): never a second state 'controlled by an opponent' (the definition twice). 'By a robot of its "
     "alliance' (any partner): Copy(robot, OWN) in the state instead. When control is defined by contact "
     "('touching that robot and nothing else but the floor'), the piece state's Touches name that robot bare: "
     "Touches(part=crate, things=(robot,)), Touches(part=crate, things=(), excludes=(robot, floor), "
     "touching=False)."),
    ("'until it touches anything besides that robot', 'not in contact with that robot' (a piece state's contact "
     "with the very robot the rule is about)",
     "in the piece state's conditions, the robot bare means that robot itself (the one the row using the state "
     "is about): 'touches nothing besides that robot or pieces it controls': Touches(part=piece, things=(), "
     "excludes=(robot, that controlled-piece state), touching=False). Copy(robot, OWN) would be every robot of "
     "its alliance. 'Held by that loader': the person's role bare, the same way. 'Released by the feeder, until "
     "it touches anything besides that robot' (a state that ends for good at a contact): that contact in the "
     "piece state's Observed.ended_by, Touches(part=piece, things=(), excludes=(robot, ...), touching=True), so "
     "a piece that bounced off the floor and was then caught is no longer in it (`patterns until`). A history "
     "with no typed parts at all ('never') is the officials' to see. One whose parts are typed conditions held "
     "at an earlier moment ('was pushed in the closing window') is Observed.ever_in. Anywhere else a robot or "
     "person of each owner is named through Copy. 'Fully and solely supported by that robot' is support: "
     "Touches(part=piece, things=(robot,), support=Support.ALL) (`patterns supported`)."),
    ("'until it touches anything else', 'until it touches the floor', 'no longer counts once it has left the "
     "zone' (a state, often of a piece, that ends for good at a contact or a place)",
     "Observed.ended_by holds that contact or place (Touches, InZone on Tested.ACTOR): while it holds the one in "
     "it is out of the state, and the occurrence is over, so coming back does not restore it. Its present "
     "contact alone (a condition) would wrongly restore it; a pause that does restore it is a condition."),
    ("'contact with parts of an opponent inside an opening of its bumpers, or in the space above it' (parts picked "
     "out by where they are, as what contact leaves out or names)",
     "a VOLUME Zone per space, belonging to each robot (part_of the robot), and Touches.excludes Copy(zone, "
     "OPPONENT): what is inside an excluded zone does not count. 'Only contact made inside it': `within`. Never a "
     "part state in Touches (a part state is not touched) nor a Thing part_of the zone. When the exception also "
     "names the touching robot's own parts ('contact by its bumpers or parts inside its frame with parts inside "
     "an opening'), split the rule by the touching part (`patterns where they are`): the rows for those parts "
     "carry the exclusion, the row for its other parts (the robot less those parts: leaves_out) does not."),
    ("'carried or worn by its drivers', 'resting on the shelf' (team equipment's or a part's own "
     "place or contact)",
     "a part state (Actor.PART, the equipment or part bare in involves) with Touches or InZone on it in its "
     "conditions (part=it): Touches(things=(Copy(drive team, OWN),)). 'Fits on the shelf' is InZone of a Zone."),
    ("'supported by', 'fully supported by', 'held up by', 'resting on', 'bearing its weight', 'suspended from', "
     "'not supported, directly or through others, by a robot' (support: weight borne, not contact)",
     "Touches with `support` (`explain Support`): SOME for 'supported by', 'resting on', 'at least partially "
     "supported'; HANGING for 'suspended from', 'hanging from'; ALL for 'fully supported by' ('fully supported "
     "by A, B and/or C': ALL with things=(A, B, C), together); touching=False for 'not supported by'. Support "
     "is not contact, so never a plain Touches: 'a crate may not be supported, directly or through crates, by a "
     "robot of its alliance' is Touches(part=crate, things=(Copy(robot, OWN),), via=(Copy(crate, ANY),), "
     "touching=False, support=SOME): a robot only brushing it leaves it scored, and a crate leaning on a shelf's "
     "wall but resting on the floor is not 'supported by the shelf'. 'Contacting only the dock and items fully "
     "supported by the dock' joins both: the list is contact (things=(), excludes=(the dock, a piece state "
     "'fully supported by the dock', support ALL, via the pieces and robots between), touching=False). Ask the "
     "case question with one thing touching but not holding up, and one held up but not touching. The "
     "statement's condition kind is SUPPORT."),
    ("'supported by the bar directly or through other robots, one holding up the next' (support through a "
     "chain of robots)",
     "Touches(things=(Copy(bar, OWN),), via=(Copy(robot, OWN),), support=Support.SOME): `via` counts support "
     "through a chain of them. 'Through a partner that is itself perched' with a state of its own: via that "
     "robot state."),
    ("a size of each of several things ('each bar is 40 mm across')", "a Dimension of their GROUPING."),
    ("'3 m to 5 m deep' (a zone or thing whose size changes along it)",
     "one FEATURE per end (the shallow edge, the deep edge), each with its own Dimension; a Band is one value's "
     "spread, never two places."),
    ("values for two official field designs ('8 cm on one field, 11 cm on the other')",
     "a FIELD Thing per design, part_of the field; the measured FEATURE is part_of the element and that design."),
    ("geometry that holds only in one position of a moving element ('when tilted fully')",
     "a FEATURE labelled with the position, part_of the element, with its Dimensions."),
    ("'feet partly outside the area', 'partially outside', 'any body part'",
     "a PERSON Thing for that part, part_of the role; InZone. An exception for 'a person partially outside the "
     "area (but not in the opponent's)': in a rule on where they stand, InZone PARTLY_IN the outside; in a rule "
     "on what they touch ('may not contact anything outside the area'), a person state of its own for the "
     "situation (PARTLY_IN its area, NOT_ENTIRELY_IN it, NOT_IN the opponent's areas) held False in the rule's "
     "conditions. Split by a part only when the exception names one ('feet': the next pattern)."),
    ("'may not contact anything outside the area, except a loader whose feet are partly outside it (but not in "
     "the opponent's area)' (an exception for one part of the one tested)",
     "split by the part, not by a state: one row for the person less that part ('the rest of the body', a PERSON "
     "part with leaves_out=(feet,)), one for the part itself (its Touches `within` the place it still may not "
     "be). Contact by the rest stays forbidden."),
    ("'keeps an opponent from moving by contact, directly or through other things (pressing it against a "
     "wall)' (the contact that defines a state between two robots)",
     "in that state's own conditions, Touches(ACTOR, robot, things=(Tested.OTHER_ROBOT,), via=(Copy(robot, ANY), "
     "the piece kinds)): the robot it acts on, touched directly or through other robots and pieces (holding it "
     "against a wall is still its own contact). 'Keeps it from moving' stays the officials' "
     "(judged_by). Never Copy(robot, OPPONENT) here: that is any opponent, and the pair's involves holds it."),
    ("'may not shed parts on the field', 'a part that came off its robot' (a part state about the robot it "
     "belongs to)",
     "a part state (Actor.PART, involves the part kind) 'detached' whose condition is Touches(ACTOR, part, "
     "things=(the robot, bare,), touching=False): in a part state the robot bare is the one it is part of. The "
     "rule: MUST_NOT, demands Causes(change=Copy(that state, OWN), within=(the field's Zone,)); 'intentionally' "
     "is allowance UNINTENDED."),
    ("'declared bypassed before the match', 'the alliance that scores more in the opening, the field picking one "
     "on a tie' (a state decided once, by officials or the field, with no conditions to test)",
     "an Observed STATE with no conditions, judged_by who decides, decided_at the moment it is decided (0 before "
     "the match; the end of the opening, delay included, for opening scores); one_alliance for a comparison. Rows "
     "that need it name it as usual (InState, conditions of awards and periods)."),
    ("two numbered rules on the same bound, one wider in time or place ('at most 30 in. tall when it starts' and "
     "'at most 30 in. tall at any time'; a zone one rule restates for some parts)",
     "ONE Limit, the wider one, citing both rules, when the costs are the same (`check` limit-shadowed reports "
     "the narrower copy, which never decides a case); each rule's statement names that row. Two rows when the "
     "cost, measure or bound differs. The same bound, written twice: never."),
    ("'the zone runs 1 ft. 6 in. out from the wall' (a zone's own size, taken from a wall)",
     "a Dimension DEPTH of the zone, reference Blank.NOT_APPLICABLE: a size is of the zone itself, and the wall "
     "only says which way it runs (the quote holds it). A distance from the wall to a point is "
     "HORIZONTAL_DISTANCE with that wall (a FEATURE for a face) as reference."),
    ("'10 in. inside diameter, 14 in. outside diameter' (two sizes of one measure on one thing)",
     "a FEATURE Thing per place measured, part_of the piece or part ('its hole', 'its outer edge'), each with "
     "its own Dimension DIAMETER: the place is a row, never only a label."),
    ("'may not leave its zone with more than 1 crate' (crossing out of a zone)",
     "a robot EVENT 'leaves its zone' (judged_by officials): conditions say where it is as it crosses (bumpers "
     "PARTLY_IN and NOT_ENTIRELY_IN Copy(zone, OWN)); that it goes out, not in, is the event itself, which the "
     "officials see and the log lists. The Limit COUNT most 1 of the piece state 'controlled' per EACH_ROBOT, "
     "with InState(ACTOR, that event, True). Being outside with more is a second Limit (InZone NOT_IN)."),
    ("a load a table allows on several kinds of holder ('Yes' under controller kinds A and B)",
     "the load's Thing part_of each holder kind it may sit on (it sits on any one of them, copy by copy); never "
     "part_of a GROUPING. A column's allow-list: actor that holder kind, ONLY_THESE among the load kind."),
    ("a member allowed 'once shown to the inspectors'; an item about charging in the pits inside a robot rule "
     "(an event act inside an in-scope rule)",
     "the in-scope part is written (the member on the list); the event act (presenting for inspection, "
     "charging in the pits) is what teams do at the event: its statement's scope is OUT_EVENT and the words "
     "stay in the quote, with a reading line. No state for it."),
    ("a value that depends on which kind of part the robot uses ('7 Mbit/s on link kind A, 4 on kind B'), "
     "while which kind it uses depends on the kind of event ('kind B at events in country Z')",
     "two rows apart: the value keyed on the part kind (a Limit per kind's Thing, or a Measured COUNT of that "
     "kind as condition), and the part kind keyed on the event (ONLY_THESE among that kind of part, one row per "
     "EventKind). Never the value keyed on the event: a robot that carries kind A anywhere is still bound."),
    ("a group a later rule names ('robots and their consoles', 'the parts in this table', 'all field elements')",
     "a GROUPING Thing written at that rule, `members` listing rows already written; never move or copy members."),
    ("'its number shown in at least 3 places about a quarter turn apart', 'mounts roughly 90 degrees apart around "
     "the robot', 'spaced 120 deg apart' (copies of one part placed around the whole)",
     "two Limits on the part (a ROBOT_PART), per EACH_ROBOT: COUNT least 3, and ANGULAR_SPACING least 90 deg (the "
     "two nearest copies; no most: 3 places on 3 sides of a box are 90, 90 and 180 apart), judged_by INSPECTORS "
     "for 'about'. Never ANGLE (from level or at a corner) nor SPACING (a length). How it must read to an observer "
     "('readable from most points of view, from about 20 m') is a judged Requirement (`patterns readable`)."),
    ("'numbered tags 1-16 on the walls', 'tag 7 above the hatch', 'markers with IDs 1-8, shown in the figure' (the "
     "number that names a sensing target)",
     "a SENSING_TARGET Thing per numbered tag (or per position), part_of what carries it, each with a Dimension "
     "ID_NUMBER least = most = its number; a Location only for a position the sources state, its `copy` the "
     "tag's number (`explain Location.copy`). The one form for numbered targets: the number on the Thing."),
    ("a number, logo or tape on the robot ('its number on the bumper cover', 'reflective tape on its arm')",
     "a ROBOT_PART (part_of the cover or arm); MARKING and SENSING_TARGET are field things and are refused as "
     "part of a robot, so the robot's rules and `robot` reach it."),
    ("'people taller than 2 m wearing a hat', 'drivers under 1.2 m' (people picked out by a size)",
     "a PERSON Thing for them (part_of the role) with a Dimension HEIGHT of the size that picks them out (least 2 "
     "m), as parts are picked out by where they are; what they wear is a part state touching that Thing. Never a "
     "Measured height in the worn item's state (it would hold if anyone on the team were tall)."),
    ("'60 crates, split evenly between the 2 alliances', 'half to each station' (a share the manual "
     "gives by a rule, not a number)",
     "the total as printed (a Supply at the field), and a share Supply per alliance (`share_of` the total, whose "
     "EACH_ALLIANCE) whose least and most are the manual's arithmetic, written as such (Count(60 // 2)) with a "
     "`# READING:` line; an odd total that cannot split evenly: least and most the two nearest whole numbers. "
     "Never a worked-out number as a Thing's `copies`."),
    ("'the robot weighs at most 50 kg, excluding the battery and up to 30 cm of its cable' (a part left out of a "
     "measurement, with a bound of its own)",
     "the Limit's `excludes` names a ROBOT_PART for what is left out (the battery's cable, part_of the battery), "
     "and a Dimension LENGTH most 30 cm of that part defines how much: a definition of the excluded part, not a "
     "Limit the robot obeys (`explain Limit.excludes`)."),
    ("'parts made before the season started may not be used', 'designed after the season began' (when a part was made)",
     "a Requirement on the part kind, judged by INSPECTORS, the date in its quote: the model has no calendar and "
     "no row reads dates. Never a part state whose label holds the date."),
)

PATTERNS: tuple[tuple[str, str], ...] = (JOIN_PATTERNS + FOUND_PATTERNS + PART_PATTERNS + PLAY_PATTERNS
                                         + TIME_PATTERNS)
"""Every phrasing: 'or' and 'and' joins, grace ends and weight borne first (patterns_join.py); parts, geometry
and states here; costs, scoring, labels and scope in patterns_play.py; timed states and counts in groups in
patterns_time.py."""


def matching(words: list[str]) -> list[tuple[str, str]]:
    """Patterns whose text holds every word as a whole word, or as the start of one (any case): first those
    whose phrasing (the part before the arrow) holds the words together as typed, then those whose place does,
    then the rest. No words: all of them."""
    found, phrase = [], " ".join(w.lower() for w in words)
    for p in PATTERNS:
        text = (p[0] + " " + p[1]).lower()
        if all(re.search(r"(?<![a-z0-9_])" + re.escape(w.lower()), text) for w in words):
            found.append(p)
    return sorted(found, key=lambda p: 0 if phrase in p[0].lower() else 1 if phrase in p[1].lower() else 2)


def patterns_text(words: list[str]) -> str:
    """The matching patterns, one per pair of lines, those holding the words together first."""
    found = matching(words)
    if not found:
        return "No pattern matches; try one word, or `patterns` alone for all. Then the guide's decision list."
    together = sum(1 for p in found if " ".join(words).lower() in (p[0] + " " + p[1]).lower())
    head = f"{len(found)} patterns; the first {together} hold the words together.\n" if len(words) > 1 and together \
        else ""
    return head + "\n".join(f"- {say}\n    -> {where}" for say, where in found)
