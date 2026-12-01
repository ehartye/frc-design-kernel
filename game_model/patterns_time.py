"""Manual phrasings about timed states (counts that begin, pause, resume and end) and about states counted in
groups, and where they go (see patterns.py). The words are general or from the invented example game."""

TIME_PATTERNS: tuple[tuple[str, str], ...] = (
    ("'may not pin an opponent for more than 5 s', 'a robot pins while it keeps that robot from moving by contact' "
     "(a count begun by contact that then runs, touching or not)",
     "ONE robot state (the pin) whose involves names Copy(robot, OPPONENT): a state between two robots. Its contact "
     "begins the count: Observed.begun_by=(Touches things=(Tested.OTHER_ROBOT,), via crates: 'by contact, directly "
     "or through a crate'); once begun it runs, contact or not, so a robot that backs off 1 m and pushes again is "
     "still counted. A Limit DURATION most 5 s on it with the rule's cost. Each way it pauses or ends is below "
     "(`patterns pauses`, `patterns re-pin`, `patterns itself pinned`). Then work the manual's cases through "
     "`timeline FILE STATE`: never an event with an OCCURRENCES Dimension, never ever_in."),
    ("'the count pauses once the robots are 2 m apart until the pinning robot moves back within 2 m, at which point "
     "the count is resumed', 'ends once they are separated for more than 3 s' (a pause the manual gives its own "
     "resumption and end)",
     "a Pause in Observed.pauses: on_any=(InState(ACTOR, apart, True),) ('apart': a robot state involving "
     "Copy(robot, OPPONENT), Dimension DISTANCE least 2 m, reference Tested.OTHER_ROBOT); resumed_by=() (it resumes "
     "once apart no longer holds); mover=Tested.ACTOR, because the PINNING robot must move back: the pinned robot "
     "closing the gap does not resume it; ends_after_held=Duration(3) for 'ends once they have separated for "
     "more than 3 s': the words time the separation, so the pinned robot driving back stops that clock while the "
     "pause waits for the pinner (ends_after, the pause's own length, would end it 3 s into the pause: wrong in "
     "exactly that case). ends_after=Unbounded unless the words time the pause itself. 'Until BOTH robots move "
     "back' is resumed by anyone's movement: mover Blank.NOT_APPLICABLE. No TIME_BETWEEN Dimension on a state with Pauses (`check` refuses it)."),
    ("'A. separated 2 m for more than 3 s, B. either robot moved 2 m from where the pin began for more than 3 s, "
     "C. the pinning robot gets pinned', each with its own pause and resumption (several criteria that pause or end "
     "one count)",
     "one Pause per lettered criterion that pauses, each with its own resumption and its own ends_after_held, so a 2 s "
     "pause of one followed by a 2 s pause of the other ends nothing; 'either robot has moved': on_any holds one "
     "InState on Tested.ACTOR and one on Tested.OTHER_ROBOT ('moved': a state with a Dimension TRAVEL least 2 m, "
     "from where the pin began). A criterion that ends it at once ('gets pinned') is Observed.ended_by."),
    ("'still pinned until they are 2 m apart or either has moved 2 m', 'must then wait 3 s before pinning that "
     "robot again', 'a re-pin of that robot within the 3 s continues the earlier count instead of a new one' (an "
     "end that a new pin within a time joins)",
     "a Pause whose resumed_by is the pin's own contact (the begun_by condition again): on_any the separations "
     "(InState apart; moved, on ACTOR and on OTHER_ROBOT), resumed_by=(the contact,), mover Blank.NOT_APPLICABLE, "
     "ends_after=Duration(3): 'wait 3 s' times the pause from its start, whatever the robots do meanwhile. "
     "Hovering near without a new pin does not resume it; after 3 s the next pin is a new count. Never "
     "`conditions` (they resume without a pin), never ended_by (nothing joins across it), and no "
     "TIME_BETWEEN Limit for 'must wait': the box says what a sooner pin does."),
    ("'must wait 3 s before pinning the same robot again', and nothing says what a sooner pin does",
     "Limit TIME_BETWEEN least 3 s on the state, with the rule's cost."),
    ("'the count pauses while they are 2 m apart' with nothing said about how it resumes or ends (a plain pause)",
     "the state's `conditions` held False (InState(ACTOR, apart, False)): the count runs again as soon as they hold. "
     "'Ends once paused more than 3 s' on such a plain pause: a Dimension TIME_BETWEEN most 3 s of the state. A "
     "pause the manual gives its own resumption ('until the pinning robot moves back', 're-pins') is a Pause."),
    ("'the pin ends for good if the pinning robot is itself pinned', 'until it touches anything else' (an end "
     "nothing joins across)",
     "Observed.ended_by: InState(ACTOR, ThisState(OPPONENT), True) for 'itself pinned' (others in the pin acting "
     "on it); a later pin is a new count however soon it comes."),
    ("'paused once the robots are 2 m apart from each other', 'either robot has moved' (a criterion inside a state "
     "between two robots, about both of them)",
     "a state for the criterion, citing the rule: 'apart' involves Copy(robot, OPPONENT) and its Dimension DISTANCE "
     "has reference Tested.OTHER_ROBOT (the robot the main state is with, never a third one: `check` "
     "pair-reference); 'either robot': one InState on Tested.ACTOR and one on Tested.OTHER_ROBOT, in a Pause's "
     "on_any or the main state's conditions (`patterns pauses`). The Limit stays on the main state."),
    ("work the case: 'pin 1 s, back off 1 m, pin again', 'the pinned robot drives back', 'a re-pin inside and "
     "outside 3 s', 'the pinner is pinned', 'a third robot nearby' (testing a timed state against the manual)",
     "`timeline FILE STATE` lists the state's facts (begun_by.1, conditions.1, pauses.1.on_any.1, ended_by.1 ...); "
     "write each hand timeline as a case (steps: from when, which facts hold, who moved to bring it about) and run "
     "`timeline FILE STATE CASE.json`: it prints each occurrence's count and when each DURATION Limit breaks. Work "
     "the answer from the manual first; a form that decides one case wrongly is not a place."),
    ("'often holding 2 or more crates longer than momentarily (that is, more than 2 times per match)', 'may not "
     "repeatedly gain greater-than-momentary control' (only occurrences that last long enough are counted; never "
     "allowance MOMENTARY, which excuses a break and keeps short ones in the count)",
     "a robot state 'controls 2 or more' (Measured COUNT of the piece state, least 2), a state 'held longer than "
     "momentary' (InState of it, and a Measured DURATION of it per EACH_ROBOT, least Game.momentary_under, edges "
     "BREAKS: how long this occurrence has lasted so far, citing the glossary), and a Limit OCCURRENCES most 2 "
     "of that state with the rule's cost. A tier's LONGER_THAN_MOMENTARY tests only the violation itself."),
    ("'3 adjacent slots in a row each holding a piece make a chain', 'a piece counts toward only 1 chain at a "
     "time', 'chains are counted to give the most', 'runs', 'in a row', 'consecutive' (occurrences made of "
     "neighbouring copies along a line)",
     "ONE state of the alliance (the chain) whose conditions hold one Measured COUNT of the element state 'slot "
     "holding a piece' (Actor.ELEMENT, the slot bare in involves with the scored piece states), per "
     "(EACH_ALLIANCE, the line: the row, or a GROUPING of the rows), least 3, most Unbounded, groups=Groups.RUNS: "
     "it holds once per run of 3 neighbours, each copy in one run, as many as can be made. The Award pays per "
     "occurrence; a bonus counts its Award. The match log lists, per line, the numbers of the copies holding a "
     "piece (Happened.copies), and `score` works out and checks the count. Never one case per position (the same "
     "points written many times) and never a Store (nothing is spent)."),
    ("'1 stack for every 3 crates in the bin', 'each set of 4 pieces earns', 'a piece counts in one set only' "
     "(groups with no order among the items)",
     "the same, with groups=Groups.SETS: the state holds once per set of `least` counted items (7 crates make 2 "
     "stacks); the log gives the items counted (Happened.counted). 'Points for each item past the first' is an "
     "Award's each_beyond instead (`patterns additional`)."),
    ("'a piece may only score in 1 place at a time', 'only 1 piece is counted per slot' (one occurrence per item "
     "or per place)",
     "usually no row: a state of the place (Actor.ELEMENT) holds once per copy of the place, and a piece is in one "
     "place at a time. 'Only 1 per slot' on a place that can hold more counts the place's state, never a Dimension "
     "HOLDS (which states a capacity); a place's capacity the sources state is HOLDS."),
)
"""Timed states and counts in groups (`patterns pauses`, `patterns adjacent`)."""
