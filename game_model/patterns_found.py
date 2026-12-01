"""Phrasings earlier writers placed only by trial: parts per side, copies placed apart, weight on an element
whoever owns it, one rule's overlapping bounds, holders. Words from the invented example game only."""

FOUND_PATTERNS: tuple[tuple[str, str], ...] = (
    ("'may not reach beyond its frame outline in more than one direction (over more than 1 side) at a time', "
     "'extend from only one side at once' (a count of sides, per robot)",
     "a ROBOT_PART 'what lies beyond a side', part_of the side and of the part that already leaves out what the "
     "rule does (the reach beyond the outline, less its bumpers), placed by a Dimension EXTENSION from that side "
     "(least 0); then a Limit COUNT of it per EACH_ROBOT, most 1: one side's copy at most has anything beyond "
     "it. A side picked out by its own place needs no zone per side (InZone cannot tie a zone to 'that side'). "
     "'Within the projection of that side': a second Limit on the same part. A flex allowance ('within 1 in. "
     "from flex'): a part picked out by its EXTENSION most 1 in., in the Limit's `excludes`."),
    ("'items also fully supported by the dock', 'any robot resting on this platform, whoever owns it' (an element "
     "each alliance has, bearing robots of either alliance)",
     "two robot states written once each from their own side: 'fully supported by its own dock' (Touches "
     "things=(Copy(dock, OWN),), support ALL) and 'fully supported by its opponent's dock' (Copy(dock, "
     "OPPONENT)). A list about THIS dock names partners as Copy(first, OWN) and opponents as Copy(second, "
     "OPPONENT): seen from them, this dock is their opponent's. Never Copy(dock, ANY): a robot on the other "
     "dock would count."),
    ("'three hooks along each side, 1 m, 2 m and 3 m from the center line', 'posts 4 ft apart' (copies of one "
     "Thing at different places)",
     "one Location per copy (`explain Location`; `copy` numbers them in the order the source lists them, x, y, z "
     "the stated distances in the field frame, NOT_STATED for what it does not give): never several Dimensions "
     "of one row, which would give every copy all three distances. A sign the words do not give, read from a "
     "figure, is a reading line. A size every copy shares stays one Dimension."),
    ("'may not keep more than 4 crates in the area; crates may only be kept: A. 3 on the rack, B. 1 at the "
     "hatch. Violation: major per additional crate' (one rule's own overlapping bounds on the same pieces)",
     "a Limit per bound (the total, each place, 'elsewhere' most 0), each costing per item over; and ONE "
     "Exclusive over them: one extra crate breaks the total and a place's bound, and is charged once. `cost "
     "--items N` on each shows it."),
    ("'per breaker', 'per channel', 'devices on one circuit' in a table that comes after the parts it counts "
     "(holders a later table counts items on)",
     "the holders (circuit, channel, controller) are written before any item they hold, in Pass 5, and each item "
     "is part_of the holders it may sit on (directly or through parts between): an amount per a holder counts "
     "only what is part_of it, so items with no part_of are never counted (`check` notes empty-holder). Read "
     "every table that counts per holder before writing the first item table. A GROUPING may be the holder: "
     "each copy of any member (`explain Limit.per`)."),
    ("'if it is a qualification match, the opponent is awarded the bonus' (a cost or Deem that names a match level)",
     "the Deem names the Award, and the Award holds the match levels it is paid at: a Deem of an Award paid only "
     "in qualification matches gives nothing in a playoff, so no level is written on the tier."),
)
"""Forms earlier writers found only by trial."""
