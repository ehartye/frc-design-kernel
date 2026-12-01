"""Phrasings that join facts with 'or' and 'and', pick one end of a state, or name who bears whose weight
(`patterns any of`, `patterns and again`, `patterns which end`). Words from the invented example game only."""

JOIN_PATTERNS: tuple[tuple[str, str], ...] = (
    ("'a crate is scored on the low shelf if it is not touching a robot of that alliance and A. touching the shelf, "
     "or B. held up by a crate that touches the shelf' (a definition met in any of several ways of different KINDS: "
     "contact in one, support in another; a place in one, another state in another)",
     "ONE state: its conditions hold what every case needs (not touching the robot) and ONE AnyOf of the cases: "
     "AnyOf(cases=(Touches(things=(Copy(shelf, OWN),)), Touches(things=(the piece state 'touching the shelf'), "
     "support=SOME))). Its value is written once, a count per holder counts it once, and every rule naming the "
     "place names this state. Never a state per case (the value written twice, a level counted twice), never one "
     "Touches for both (contact and support decide different cases), never the place in a label. Ask the case "
     "question with one item that meets only A and one that meets only B. The statement's conditions carry "
     "\"case\": \"A\" / \"B\" (statements.md)."),
    ("'a piece is scored as the table defines it' with a row per kind of piece or place ('a cone on a cone peg; a "
     "cube on a cube shelf; either on the floor bay'), then used whole ('a slot holding more than 1 scored piece')",
     "each row its own piece state, written first (each typed: InZone, Touches, support); then ONE piece state "
     "'scored' whose conditions are one AnyOf of InState of each (holds True); a Measured COUNT of that one state "
     "per (EACH_ALLIANCE, the slot), least 2, says 'more than 1', once. Never one count per kind (the number and "
     "its points written per kind) and never a union of only what the rows share (a cone on a cube shelf would "
     "count)."),
    ("'a robot controls a piece if: A. it is held, B. it travels with the robot, C. it is pinned against a wall' (a "
     "state defined by a list of alternatives, used whole by other rules)",
     "ONE piece (or robot) state whose conditions are one AnyOf of the alternatives (`patterns any of`): each "
     "with a typed form is that form ('fully supported by the robot': Touches support ALL); each only officials "
     "tell apart ('stuck in', 'travels with', 'pinned against') is InState of a judged state of its own, whose "
     "conditions hold only what it needs (touching the robot). Never only what the alternatives share: a crate "
     "the robot merely pushes would then count. Only when EVERY alternative is judged: the state holds what they "
     "all need, judged_by OFFICIALS. A Limit COUNT of the state counts each piece once whichever holds. Never one "
     "Limit per alternative."),
    ("'a robot may not grab, grasp, attach to or become entangled with a field element', 'may not strike the "
     "station wall', 'may not initiate contact' (an act officials judge, done through contact)",
     "a Requirement MUST_NOT with demands=() and the contact the act needs in `conditions` (Touches of those "
     "elements, `excludes` for those the rule leaves out); the label names the act. A MUST_NOT's demands are "
     "enough to break it, so the contact as a demand would forbid every touch: driving on the carpet, brushing a "
     "rail. Ask the case question: a robot touching the element without the act must not break it. When other "
     "rows also name the act (a condition of other rules, a tier), it is a judged state whose conditions hold "
     "the contact, and each rule demands or tests InState of it. The statement's `demand` is JUDGED."),
    ("'X, or Y' in a rule's own conditions ('while in its zone or touching its perch, at most 2 crates')",
     "one row whose conditions hold one AnyOf of the cases: the bound is written once."),
    ("'If strategic, major and a warning. If strategic and again later, major and a card', 'if repeated and it "
     "gains an edge', 'if contact and it scores' (a tier that needs two facts at once)",
     "one AllOf in the tier's applies_if: AllOf(parts=(Trigger.GAINS_ADVANTAGE, Trigger.LATER_OFFENSE)); its other "
     "entries stay alternatives. `cost --if GAINS_ADVANTAGE LATER_OFFENSE` gives the card; either alone does not. "
     "Never OTHER_STATED words for facts the Trigger list or a typed condition can say, and never the two as "
     "alternatives (either alone would hold the tier)."),
    ("'a 2-second extension after the boost ends', 'still counts as boosted for 2 s after' (a grace after every "
     "end of a state)",
     "a Dimension GRACE 2 s of the state itself, reference Blank.NOT_APPLICABLE: what needs the state (its "
     "conditions) counts that long after it ends, however it ends."),
    ("'boosted for 8 s or until 3 crates, whichever first; a 3 s extension on the end of the nominal 8 s' (a "
     "grace after only ONE of a state's ends; at the other the state simply stops)",
     "the GRACE Dimension's reference is the Dimension of that end: the state's DURATION for the timed end, or "
     "the OCCURRENCES Dimension (reference the state) for the count end. Ask which end the words name: work a "
     "case where the count ends it, and one where the time does."),
    ("'may not suspend from field elements', 'hanging from the bar' (weight borne from above)",
     "Touches with support=Support.HANGING: a robot standing on the carpet or resting on a ramp does not hang, so "
     "the rule on every field element (a GROUPING, the bars it allows in `excludes`) stays true. SOME would "
     "forbid standing on the carpet."),
    ("'may not fully support the weight of a partner', 'may not hold up another robot', 'carrying an opponent' "
     "(the one that obeys bears the other robot's weight)",
     "demands Touches(robot=Tested.OTHER_ROBOT, part=the robot, things=(Tested.ACTOR,), support=Support.ALL) "
     "('fully'; SOME for 'partly'): the other robot held up by the one that obeys; involves Copy(robot, OWN) for "
     "a partner (OPPONENT for an opponent). Never 'the partner supported by robots of its alliance': who broke "
     "the rule is lost."),
    ("'touching the floor or the rail in only 1 of the 9 bays' (contact counted per copy of the zone it is made in)",
     "a piece (or robot) state 'touching the floor or rail in a bay': Touches(things=(floor, rail), "
     "within=(Copy(bay, OWN),)), the bay a Zone with copies 9; it holds once per bay copy the contact is made in "
     "(`explain Measure.COUNT`), so 'in only 1': a Measured COUNT of it per EACH_ITEM (for a piece; EACH_ROBOT "
     "for a robot), least 1, most 1."),
    ("'only one piece counts per place', 'each place scores once', 'only 1 crate can be scored per peg', 'crate in "
     "a slot (max. 1/slot)', 'at most one per goal'",
     "the place's state (Actor.ELEMENT, 'slot holding a scored crate': the slot bare and the scored piece state in "
     "its involves) holds once per copy of the place, however many pieces are in it; the alliance's scoring state "
     "is a Measured COUNT of it per (EACH_ALLIANCE, the slot), least 1, and its Award pays per occurrence. Never a "
     "Dimension HOLDS (a capacity: 'the tray holds about 8 crates') and never a Cap. Many per place ('crates on a "
     "shelf'): the piece state, each piece counted."),
    ("'only contact through a crate is an exception', 'touching the hatch with a crate it holds is allowed' (direct "
     "contact forbidden, contact through a piece allowed)",
     "the rule's Touches with via=() (direct contact only): contact made through the crate is not this contact. "
     "Never a second row for the exception."),
    ("'any powered device that is not a motor or a controller' (a kind defined as the rest of a wider kind)",
     "the wider kind (a GROUPING or ROBOT_PART Thing) as the rule's subject or actor, the named kinds in its "
     "`excludes`: what the rule binds is the rest, typed."),
    ("the same bound in several rules with different costs ('bumpers between 2 and 5 in. high' in a build rule, a "
     "play rule with a minor, and another with disabling)",
     "one Limit per rule, each with its own cost: the rules state the number, so it repeats; one row citing both "
     "only when the costs are the same (`patterns wider in time`)."),
    ("'all pads in a set must be the same thickness and density' (copies of a part equal to each other, no number)",
     "a Requirement on the part kind, judged by INSPECTORS (MUST, the words in its quote): no value is bounded, so "
     "no Limit; a claim cannot test it."),
    ("'typically, a crate dropped from 1 m bounces back 40 to 50 cm' (a value the manual gives under a test it "
     "describes, which no rule uses)",
     "a Gap touching nothing (`missing` the measure under that test), its words in the quote: no row holds a "
     "value under a test, and nobody calculates with it. A size with no test is a Dimension."),
)
"""Joins of facts, the end a grace follows, who bears whose weight."""
