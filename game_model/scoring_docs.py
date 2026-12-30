"""Long meanings of scoring fields, kept apart so scoring.py stays small. The words are the fields' meanings."""

DURING_DOC = (
    "Periods (phases, or windows the sources give values for) an occurrence must be credited to for this "
    "value. The sources say how occurrences are credited (when they happened, when a sensor saw them, or the "
    "period a state was reached in); the match log lists each under its credit period. A pause or grace "
    "time is not a credit period unless the sources give it its own value: a grace is CountedUntil.until "
    "or CheckedAt.reached_by. When the sources list a value under one period only, every occurrence is "
    "credited to it. Empty for thresholds and results, which belong to the whole match.")
"""Award.during."""

EACH_BEYOND_DOC = (
    "For a state defined by a count (its Observed.conditions hold exactly one Measured COUNT): the value is "
    "earned once for each counted item beyond this many, in each occurrence ('2 points for every robot past "
    "the first on a bar', the state 'more than 1 robot on one bar': Count(1), so 2 robots earn it once and 3 "
    "twice). "
    "A match log then says how many were counted (Happened.counted). Blank.NOT_APPLICABLE (the default): "
    "once per occurrence.")
"""Award.each_beyond."""

CREDIT_EVENT_DOC = (
    "What credits an occurrence to one of `during` (`explain CreditEvent`), as the sources state it: the sensor "
    "registering a piece (SENSED), the piece entering the target (ENTERED), a state first reached and still holding "
    "at its check (REACHED), or a state found at its check (CHECKED). The match log lists each occurrence under the "
    "period this puts it in. Blank.NOT_APPLICABLE for thresholds and results (no `during`); Blank.NOT_STATED when "
    "the sources do not say; Blank.NOT_ENTERED (the default) until someone enters it.")
"""Award.credit_event."""

INVOLVES_DOC = (
    "What it concerns that no condition holds: the pieces and places of an alliance's scoring event or "
    "state ('a crate entering its bin': Copy(crate, ANY), Copy(bin, OWN)); piece states ('only crates that "
    "never touched the floor'); what a robot's state relates to other than by place or contact ('pinning "
    "an opponent': Copy(robot, OPPONENT), the robot it acts on, touched as Tested.OTHER_ROBOT; a crate "
    "'the robot controls': the robot bare). A row named in `conditions` is not repeated here. Whose copies "
    "is seen from the one in it; for a piece state, from the one a row using it is about. Bare only: a "
    "piece state's kinds (a Piece or GROUPING) and, there, the robot that row is about; the element or "
    "part an element or part state is about; a SHARED row. `score` does not read this list. Empty (the "
    "default) is allowed, except for a piece, element or part state."
)
"""Observed.involves."""

CONDITIONS_DOC = (
    "What must hold (all of it) when it happens or is checked, each tested on Tested.ACTOR (the one in it): "
    "a rule's four kinds of condition, and AnyOf for 'A, or B' (`explain AnyOf`). Its own or its alliance's states, InState: 'scored while its "
    "alliance surges' (True), 'while not surging' (False); an element state through Copy ('while its bin "
    "is full'); for a piece, another state of the same piece ('not already scored above': False). For a "
    "robot's, person's, part's or piece's state, where it is and what it touches: 'out of its start zone' "
    "InZone(ACTOR, robot, NOT_IN, Copy(start, OWN)); 'hanging from a perch set high' "
    "Touches(things=(Copy(perch set high, OWN),)); 'touching nothing but its perch and pieces' "
    "Touches(things=(), excludes=(those), touching=False). How much it has, Measured: 'controlling 2 or "
    "more crates' (COUNT of the piece state 'controlled by the robot', per EACH_ROBOT, least 2). An "
    "alliance's takes alliance and element states and counts per EACH_ALLIANCE. `score` refuses a log "
    "listing it where a state it needs (True) is not listed; places, contact and amounts are the "
    "officials' to see. Empty (the default): none."
)
"""Observed.conditions."""

BEGUN_BY_DOC = (
    "For a state that begins on one condition and then runs on others ('the pin count begins at a pin, by "
    "contact, then runs while the two robots are within 2 m, touching or not'): what must also hold at the "
    "moment an occurrence begins, each tested on Tested.ACTOR like `conditions`. Once begun, the occurrence "
    "holds while `conditions` hold and no Pause of `pauses` is on, and is paused otherwise (a DURATION "
    "counts only unpaused time); it ends when `ended_by` holds, when a Pause outlasts its ends_after (or "
    "its on_any holds past ends_after_held), or "
    "when a pause of its conditions outlasts the state's TIME_BETWEEN Dimension (with none, such a pause "
    "never ends it), and the next occurrence needs these again. `timeline` follows one through a worked "
    "case. Empty (the default): an occurrence begins whenever its conditions hold."
)
"""Observed.begun_by."""

PAUSES_DOC = (
    "For a state with `begun_by`: each way its count pauses that the sources state with its own end ('the "
    "count pauses once they are 2 m apart until the pinning robot moves back within 2 m, and ends if that "
    "lasts more than 3 s'; 'a re-pin within 3 s resumes the count'): what starts the pause, what resumes "
    "the count, whose movement must, and how long the pause may last (`explain Pause`). A plain 'pauses "
    "while ...' that resumes as soon as the words hold again is `conditions` held False. Empty (the "
    "default): none."
)
"""Observed.pauses."""

DECIDED_AT_DOC = (
    "For a state fixed at one moment ('a driver who started the match in the side station'): the moment, "
    "in seconds on the match clock (0: the start), its conditions are tested, once, or, with none, its "
    "judge decides ('declared bypassed before the match': 0; 'the alliance found to score more in the "
    "opening': the opening's end); it then holds, or not, to the end of the match, so a rule using it "
    "still binds after the one in it moves. Blank.NOT_APPLICABLE (the default): tested whenever used."
)
"""Observed.decided_at."""

WHEN_DOC = (
    "The only periods in which it can happen or hold, when its own definition names a time ('pressing the "
    "call button in the first 30 s of Main'): an occurrence at another time is not this achievement for "
    "anything that uses it (a threshold counting it, a Store, a condition). Write a WINDOW Period for an "
    "unnamed stretch. Not the periods its points are credited to: that is Award.during. A state that still "
    "counts after its time ('a partner pushed in the closing window', named by a state checked later) is "
    "`ever_in` instead. A match log lists it under one of these (or a period inside one), or under a credit "
    "period of its own Award that shares time with them; `score` refuses any other. Empty (the default): "
    "any time."
)
"""Observed.when."""

EVER_IN_DOC = (
    "For a state that counts once it has held ('a partner pushed by an opponent during the closing window', "
    "'a robot that has tipped over'): the periods in which its conditions are tested; from the first moment "
    "they hold in one of them, the state holds to the end of the match for every row that names it, "
    "whatever happens later (list every phase for 'at any time'). A match log lists it under the period it "
    "began in. Empty (the default): it holds only while its conditions hold."
)
"""Observed.ever_in."""

ENDED_BY_DOC = (
    "What ends an occurrence of the state for good, each tested on Tested.ACTOR like `conditions`: while "
    "any holds, it is not in the state, and an occurrence it stops is over, so a later one is new however "
    "soon it begins (no Pause or TIME_BETWEEN Dimension joins across it). 'The count pauses once they are "
    "apart, but ends for good if the holder is itself held': the pause is a Pause or a condition, 'itself "
    "held' is here (InState of ThisState(OPPONENT)). Empty (the default): none."
)
"""Observed.ended_by."""

"""Long field docstrings extracted from scoring.py so scoring.py stays well under the 600-line ceiling."""

_FIELD_DOC_1 = "True for an alliance state that only one alliance can hold in a match, because it compares them or the field picks one ('the alliance that scored more in the opening, or the one the field picks on a tie'): `score` refuses a log that lists it for both. False (the default): each alliance may hold it."

_FIELD_DOC_2 = "A once-decided alliance state using credited occurrences. A tied tally needs the field system's tie-break observation. Blank.NOT_APPLICABLE (the default) for other observations."

_FIELD_DOC_3 = "The threshold where it applies, of the same kind as the one it replaces: items for CountAtLeast, match points for PointsAtLeast. Blank.NOT_STATED when the sources say only that it differs there ('may be higher at championship events'): no number can be given there."

_FIELD_DOC_4 = "What is counted, added together. An Achievement: every occurrence in the match (a threshold or result: 1 once reached). An Award: only the occurrences it pays for, those of its achievement credited to its periods ('3 crates in the opening': the opening's award; 'pieces scored while their goal is open', where which periods it is open in depends on a state: the awards of every case, each with its periods, so the threshold is written once)."

_FIELD_DOC_5 = "True when the number applies to each entry of `counts` on its own ('at least 7 crates on each shelf': one entry per shelf): the achievement occurs once for every entry that reaches it, so a CountAtLeast counting it counts those entries ('on each of 3 shelves': at_least 3) and an Award pays per entry. False (the default): the entries are added together."

_FIELD_DOC_6 = "The state, an Achievement whose test is Observed: of the tested robot or person itself, or of its alliance (bare); of a field element, through Copy when it has a copy per alliance (Copy(gate open, OWN): its alliance's gate), bare when SHARED; of one of its parts or its team's equipment (bare), holding when any copy is in it (the copy a Limit bounds: a Measured COUNT of the part state per that holder). An alliance state of the other alliance through Copy ('while the opponent's set is complete': Copy(set complete, OPPONENT)). A robot state that acts on another robot (its involves names Copy(robot, ...)) through Copy: a robot of that side is in it, acting on the tested one ('pinned by an opponent': Copy(pinning, OPPONENT)); in its own definition, ThisState(side). Inside a state between two robots, such a state named bare is held toward the same other robot ('not apart from the robot it pins'). A piece state only in another state of the same piece; elsewhere pieces in a state are in Touches.things or a Limit's subject. Tested at the moment the row naming it is tested."

_FIELD_DOC_7 = "What is tested: the whole robot, a part such as its bumpers, a person's role, or team equipment (the console); in a piece state's own conditions, the kind of piece it names."

_FIELD_DOC_8 = "The zones, at least one, read together as `test` says (PARTLY_IN: in any of them; ENTIRELY_IN: all inside one of them, so 'in only one slot' over the slots' zones). Whose copies is seen from the tested one: Copy(start zone, OWN); a SHARED zone bare."

_FIELD_DOC_9 = "What touches: the whole robot, a part such as its bumpers, every part but some (a Thing with leaves_out: 'the legs only via its bumpers' is the robot less its bumpers not touching them), a person's role, or team equipment; in a piece state's own conditions, the kind of piece it names; in a part state's, the part."

_FIELD_DOC_10 = "What is touched: touching any of them is enough ('an opponent robot': Copy(robot, OPPONENT); 'crates of either alliance': Copy(crate, ANY)); in a state between two robots, Tested.OTHER_ROBOT, the robot it acts on ('pinning by contact, directly or through a crate'); with robot=OTHER_ROBOT, Tested.ACTOR, the one that must obey, held up or touched by the other ('may not fully support the weight of a partner': robot OTHER_ROBOT, things (ACTOR,), support ALL). A piece state (Actor.PIECE) means any piece in that state ('crates still in their starting place'); a robot state, any robot in it ('a partner that is perched': Copy(perched, OWN)); a field element's state, any copy of that element in it ('a perch of its alliance that is set high': Copy(perch set high, OWN); one per setting, so points that differ by setting are one state each); in a state's own definition, ThisState for others in that same state. Empty: anything at all ('may not contact anything'), less `excludes`."

_FIELD_DOC_11 = "What does not count when touched, with everything part of it or inside it ('anything outside the field': things empty, excludes the field; 'except the hatch'; 'outside the area they started in': excludes that area; 'other than a partner that is pinned': Copy(pinned, OWN); in a state's own only-contacting list, 'another robot that itself qualifies': ThisState). Empty when none."

_FIELD_DOC_12 = "Contact made through these, one or a chain of them, also counts as the part's own ('directly or through a crate': Copy(crate, ANY); 'robots and anything they hold'; 'through a crate it controls': that piece state, 'that one of the two robots controls': it and Copy(it, OPPONENT); 'held up by its perch directly or through a chain of other robots': Copy(robot, OWN); 'through a partner that is perched': Copy(that robot state, OWN)). Empty: direct contact only."

_FIELD_DOC_13 = "Only contact made inside these zones counts: where the touched thing is touched, not where the tested one stands ('contact inside the hatch', 'contact inside the outline of the opponent's frame': Copy(that robot-owned zone, OPPONENT); 'crates still in place on the far half': things the piece state, within Copy(half, OPPONENT)). Empty: anywhere."

_FIELD_DOC_14 = "Whether a touch is enough (CONTACT, the default) or the things must bear its weight: SOME 'supported by', 'resting on'; ALL 'fully supported by' (`explain Support`). 'Not supported directly or through crates by a robot of its alliance': things=(Copy(robot, OWN),), via the crates, SOME, touching False: a robot only brushing it does not unscore it."

_FIELD_DOC_15 = "Whose amount is measured, as in Limit.per: (Per.EACH_ITEM,) for each item of the subject on its own; a total for a robot; or the amount within each copy of a Thing or Zone. A Thing or Zone that the Limit's own `per` also names is the SAME copy as the one whose amount is bounded: 'a wire on a circuit whose breaker is over 20 A' is a Limit per (EACH_ITEM, circuit) with this condition per (circuit,) on the breaker. Otherwise the condition holds when it holds anywhere on the robot; so always in a Requirement, which has no `per` (pick out a part by what it serves with structure: `patterns serves`). What is on a holder is what is part_of it, directly or through parts between; a robot or piece in a state is on the copy its state's Touches names, directly or via. In a state's own conditions: the one in the state (EACH_ROBOT for a robot's, EACH_ALLIANCE for an alliance's), and a Thing beside it for 'on the same copy' ('2 robots held up from one bar': COUNT of that robot state per (EACH_ALLIANCE, bar)). At least one."

_FIELD_DOC_16 = "In a state's own conditions, a COUNT that says how many times the state holds: WHOLE (the default) once per holder copy in bounds; SETS once per set of `least` counted items, each item in one set only; RUNS once per run of `least` neighbouring copies along a line ('3 neighbouring slots holding a crate make a chain; a crate counts in one chain only; as many chains as can be made'). `explain Groups`."

_FIELD_DOC_17 = 'The alternatives, at least two, each tested as an entry of the list it sits in. Cases that differ only in what is touched are one Touches listing them; a count in groups is never a case.'

_FIELD_DOC_18 = "The count pauses once any of these holds, each tested like Observed.conditions ('once the two robots are 2 m apart': InState(ACTOR, apart, True); 'once either robot has moved 2 m': one InState on Tested.ACTOR and one on Tested.OTHER_ROBOT). At least one."

_FIELD_DOC_19 = "What must all hold for the count to resume ('pins that robot again': the pin's contact, as in begun_by). Empty: it resumes once none of `on_any` holds ('until both robots are back within 2 m')."

_FIELD_DOC_20 = "Whose own movement must bring the resumption about: Tested.ACTOR ('until the pinning robot moves back within 2 m': the other robot closing the gap does not resume it), or, in a state between two robots, Tested.OTHER_ROBOT. Blank.NOT_APPLICABLE: anyone's, or no movement at all."

_FIELD_DOC_21 = "A pause that lasts longer than this, from its start however `on_any` goes meanwhile, ends the occurrence for good, in seconds ('must wait 3 s before pinning it again; a re-pin within 3 s resumes it': 3 s); a later one is new. Unbounded: the pause's length never ends it."

_FIELD_DOC_22 = "The occurrence ends for good once any of `on_any` has held without a break for longer than this, in seconds ('ends once the robots have separated for more than 3 s': 3 s): the time the words name is the separation's, so when the other robot closes the gap the clock stops while the pause, waiting for its mover, stays on. Unbounded (the default): how long on_any holds never ends it."

_FIELD_DOC_23 = 'What one occurrence earns: match points, ranking points, or a credit of a third kind (`explain OtherCredit`).'

_FIELD_DOC_24 = 'Awards with the same name compete for one observed passage. An active period wins over grace; among grace periods the latest to end wins. Equal priority is undecided. Blank.NOT_APPLICABLE (the default): no competition.'

