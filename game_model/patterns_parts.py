"""First half of rule-text PART_PATTERNS extracted from patterns.py."""

PART_PATTERNS_HEAD: tuple[tuple[str, str], ...] = (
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
)
