"""Manual phrasings and where they go: `python -m game_model patterns [WORD ...]`.
Each pattern is (what the manual says, where it goes). The words are general or from the invented example
game; no real game's nouns or rules."""

import re

from .patterns_found import FOUND_PATTERNS
from .patterns_join import JOIN_PATTERNS
from .patterns_play import PLAY_PATTERNS
from .patterns_time import TIME_PATTERNS

from .patterns_parts import PART_PATTERNS_HEAD

PART_PATTERNS: tuple[tuple[str, str], ...] = PART_PATTERNS_HEAD + (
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
