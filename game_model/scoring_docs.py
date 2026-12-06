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
