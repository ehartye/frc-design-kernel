"""The guide printed by `python -m game_model guide`: what the model is and how to use it."""

GUIDE = """\
GAME MODEL: typed records for the rules of one robotics-competition game season.

WHAT IT IS
  A season is a list of typed rows. Each row type has one fixed meaning in every season.
  The game's own words sit only in `label` (and in source quotes); no calculation reads them.
  Numbers are exact (fractions) in one base unit per kind: Length in metres, Mass in kg, ...
  Write them in the unit the manual uses: Length(52, "in"), Mass(125, "lb"). Kinds never mix.
  A missing value is a Blank (NOT_STATED, NOT_APPLICABLE, NOT_ENTERED), never zero.
  "No bound" is Unbounded. Zero is an ordinary number.
  The model holds official facts only: play, scoring, field, pieces, robot rules.

FIRST ROWS IN FIVE MINUTES
  1. `example > my_season.py` and read it: a complete invented season with the main patterns.
  2. Keep its Document and rule() helper; replace the rules with your manual's, one Source per numbered
     rule or section you take facts from (quote the words from manual/manual.md, the converted manual; one
     Source per key in a document: a section's several sentences are one Source, cut with "..."). Notes
     and boxes beside a rule are official too: enter the facts and costs they state, citing that rule
     (rule text wins only where the two state different values for one fact: a Dispute; a note that only
     adds a variation, an example or a tolerance is no conflict: `patterns fluctuate`).
  3. Write rows, then `check my_season.py` after every few. `explain TYPE` or `explain Type.field`
     prints any meaning; `explain Measure` lists every measure with its unit.
  4. Unsure where a phrase goes?  `patterns WORD` (for example `patterns nominal`, `patterns If`).
  5. A season file's rows are those bound to top-level names (or held in top-level lists, tuples or
     dicts, nested in any way) and the rows they point at. A helper that makes rows must keep them, e.g.
     in a list ROWS.
  6. Rows are frozen and point only at rows already made: write the Game and Period rows first (even if the
     manual states the match clock later), a whole or an area before its parts, and the named things, zones
     and pieces (glossary, field and robot sections) before the rules. A group the glossary defines is written
     with them, after its members; a group only a rule names ("robots and loaders") is written at that rule
     and lists its `members`, so nothing moves. The manual is read only as manual/manual.md: a page is
     its `<!-- page N -->` marker, a table its HTML table (merged cells as rowspan/colspan, one table even
     over a page break), `~~struck~~` words are deleted, a `> **Box**` blockquote is a box beside the
     rule, a figure an image with its description (open the PNG for numbers on it).

WHAT THE ANSWERS NEED (`check`: needed, term, one-form; `explain Need` lists it all)
  `answers` reads every season through the same questions, never a row id, so a season must answer them:
  - Part roles (`explain PartRole`): the Thing that is the robot's perimeter, its bumpers, its battery, and
    each part a robot mass limit leaves out, lists its role in Thing.roles (one Thing per role; the robot's
    kind plays ROBOT). A Limit answers "starting perimeter" or "height in play" by its subject's role, its
    measure and its `when` (the starting configuration is Stage.MATCH_START, never INSPECTION).
  - Facts the manual does not state: a NotStated row with the role (and measure and stage) and the reason,
    so a forgotten fact is told apart from the manual's silence. A role not stated covers its sizes. A piece's
    mass the manual never gives: a NotStated row with the piece and Measure.MASS (role and stage NOT_APPLICABLE).
  - Rows every manual states: a MANUAL Document with its edition (version), location and sha256; the
    Game's evidence_cutoff, year and name; the field's DEPTH and WIDTH; each piece's size, MASS and total Supply; a Requirement
    placing the robot at Stage.MATCH_START. A size the manual leaves out is a Band of Blank.NOT_STATED.
  - The manual's own name, `term`, on every row the answers name: each award, the achievement it pays,
    piece, zone, field thing and role-bearing part, and any other row an answer names (a state a threshold
    counts, a place a condition names, a feature a size is of). Blank.NOT_STATED when the manual prints
    none; two rows of one type never share one. A clean season answers nothing "missing".
  - Award.credit_event: what credits an occurrence to its period (`explain CreditEvent`).
  - One form per fact: the field's long size is a DEPTH; the robot's height a HEIGHT.

LABELS: ONE TEST
  A label (at most 100 characters) names its row; the full words go in the cited Source's quote. A label
  may name a row whose meaning its fields and sources hold (an unnamed zone, a window, a state the rule
  defines). It is never the only place that narrows what a rule applies to or when it holds: "still in
  its starting place", "opposing", "or later", "who started in that area", "(excluding its bumpers)" each
  have a field (a piece or person state, a Copy, a Version bound, a condition, Thing.leaves_out). The same
  test holds for a tier's `stated` words ("if via a robot": rows split by actor, never words). If you
  cannot find it, that is a roadblock to report.

WHOSE COPY: ONE RULE EVERYWHERE
  A row that exists once per owner (belongs EACH_ALLIANCE, EACH_TEAM or EACH_ROBOT; pieces of each
  alliance; a state of such pieces, of a robot, person or alliance) is named through a Copy wherever a
  field accepts one: Copy(row, Side.OWN / OPPONENT / ANY). The side is seen from the one the row is about:
  the robot, person or equipment a rule or condition tests; for a fact (Dimension, Supply, Route,
  Observed), the owner of its own subject. A SHARED row is named bare. What a field is about (a rule's
  actor, a Limit's subject and `excludes` unless they are pieces, a condition's part, part_of) is bare:
  the tested one's own. In a piece state (its involves and its Touches), the robot bare is THAT robot
  itself, the one the row using the state is about ("until it touches anything besides that robot":
  excludes the robot bare; "held by that loader": the role bare); Copy(robot, OWN) is any robot of its
  alliance. Lists of what a rule involves
  or leaves out (Requirement involves and excludes, a Dimension's reference) name others' things too, so
  they take Copy. Writing a per-owner row bare in such a field is refused with a message naming the field.
  A state of SHARED pieces whose definition names sides ("scored in a bin: inside the bin, not touching a
  robot of that alliance": Copy(bin, OWN), Copy(robot, OWN)) is bare for the one the row is about and
  Copy(state, OPPONENT) for "scored in an opponent's bin" (ANY: either): the definition is written once.

HOW THE ROW TYPES CONNECT
  Document -> Source: every fact row names the Sources (rule, section, table) that state it.
  Game (one per season), Period (phases fill the match clock; windows lie inside or after).
  EventKind (a kind of event the sources give their own values or rules for; rows list theirs in `events`).
  Thing (structures, markings, targets, robot, parts, roles, groups, features), Zone, Piece.
  Supply (pieces at the start: totals and shares), Route (how pieces move), Dimension (stated
  sizes), Location (positions in the field frame).
  Achievement (observed, a count or points threshold, or the result; of a robot, person, piece, field element,
  robot part or alliance; an observed one may need states, and a robot's, person's or piece's state a place
  or contact: Observed.conditions) -> Award (value per period and match level: match points, ranking points or
  OtherCredit) -> Cap (ceilings). Store (items collected and later spent). Penalty (fouls, cards, disabling);
  AddsUp (penalties of one kind that add up within a match, from any rules, into another).
  Limit (a number a measure must stay within) and Requirement (a rule people judge): each says
  when and under what conditions it applies and lists Tiers of cost (Sanction, Deem, Cancel, Waive).
  Exclusive: rules where one action is charged only the costliest. CostOnRules: a cost one rule puts on
  breaking other rules (or any rule), stated once; `cost` adds it to each. Gap and Dispute: see below.
  Copy (whose copy of a row) sits inside conditions, demands, Dimensions, Supplies, Routes and Observed.

WHERE A RULE GOES (decide in this order; `patterns` lists phrasings)
  - States a number a program could check (even 0)?  A Limit. Each numbered rule is its own Limit, except
    a bound another rule states as well, wider in time or place, at the same cost: one row citing both.
    Limits all apply: where two overlap, both must be met. "X, unless in zone Z, then Y": two Limits
    with complementary conditions; `check` catches a missing complement. A further number on the same
    amount with a cost of its own ("over 5 s a minor; over 20 s also a card", in another rule or a note):
    a second Limit with the same conditions; both are charged (`cost` names the other). Is the number what
    the part measures, what its maker states ("nominal", "rated"), or what the team sets it to?  `basis`.
    One rule met in either of two ways ("sold as X, or measuring Y to Z")?  ONE Limit with `or_meets`.
    A value in parentheses after another ("12 AWG (2.5 mm2)", "30 cm (~12 in.)") is a conversion: skip it.
    A version "4.2 or later" is a Limit VERSION, least Version(4, 2); allowed port or channel numbers are
    ID_NUMBER bounds, each item meeting any one way ("both kinds 2100-2110; 2200 for kind A only": ONE
    Limit on a GROUPING of the kinds, a Bound per entry, `only` on the entries for some kinds; each number
    once). "Measured with a tolerance of 1/8 in." (often one sentence for a section): each
    Limit's `tolerance`, the bounds as stated. Excused breaks are the `allowance` list, alternatives: one
    quality ("for safety": SAFETY; "deliberately": UNINTENDED; "due to damage": DAMAGE), or qualities joined
    by "and" in an Excuse ("momentary and inconsequential"; "damaged and gaining nothing from it").
  - Only people can judge it?  A Requirement; positions, contact or states it demands go in `demands`
    (starting places, "may not touch", "may not be held up by a partner"); what it leaves out goes in
    `excludes` (things, places, routes, pieces or parts in a state; a person's or robot's own situation,
    "walking over it is not climbing", is InState of that state, holds False); an allow-list (parts, kinds, or the
    only Routes pieces may take) is Must.ONLY_THESE (a member allowed only in one act or setting is that
    state on the list). "Only motor kinds M1 and M2": the kind it ranges over is a Thing in `among` (the
    actor stays the robot), so the motor list says nothing of controllers and forbids motors no row names. "May not: A. ..., B. ..." (lettered acts, each forbidden): one row per item, since
    one row's demands must all hold together. A MUST_NOT's demands are ENOUGH to break it: type as a demand
    only what the words forbid ("may not touch": Touches; "suspend from": HANGING; "damage": Causes). An act
    only officials tell apart that needs contact ("grabbing", "grasping", "attaching to", "striking") has no
    demand: the contact it needs goes in `conditions`, the act in the label (`patterns grab`); the contact
    as a demand would forbid driving on the carpet. The actor is a Thing (robot, role, equipment, group),
    never a state: "a robot that is pinned may not ..." is the robot with that state in `conditions`. To
    forbid a part's or piece's state, demand nothing: a Limit COUNT most 0 of that state (`patterns forbid`). A rule that only permits ("a second display may also be fitted") loosens
    another: a member of that rule's allow-list, or an `excludes` of its prohibition, citing both rules.
  - Contact: Touches names Things, Pieces or the states of pieces, robots and field elements (a person's or
    part's state is not touched: touch the role or part); things=() means "anything", `excludes` takes
    away what is not counted ("anything outside the area they started in": excludes that area; "parts of an
    opponent inside its bumper opening": excludes that robot-owned Zone, Copy(zone, OPPONENT)); "anything
    outside the field" is a place: a Zone for the space outside, contact `within` it; `via` counts contact
    made through pieces, robots or their states, one or a chain ("directly or through partner robots": via
    Copy(robot, OWN)). SUPPORT IS NOT CONTACT: "supported by", "resting on" are Touches.support SOME,
    "fully supported by" ALL, "suspended from" HANGING ("not supported by a robot": touching False; the
    obeying robot holding up another: robot OTHER_ROBOT, things (ACTOR,)); a robot
    brushing a crate does not support it (`patterns supported`); `within` says where the contact must happen ("inside the hatch", "inside the
    opponent's frame outline"). A number that defines a state or part (not obeyed): a Dimension.
  - An effect, not contact ("may not cause ... to move", "move a scored piece out of", "eject", "strand",
    "damage", "prevent the movement of")?  A Causes demand on the state brought about (an Achievement of
    the piece, robot or field element: Actor.ELEMENT, the element bare in its involves), with `within` for
    where and `prevents` for "prevent".
  - Applies only in a place, on contact, while another value is in a range, or while a robot or person
    is in a state?  Conditions: InZone, Touches, Measured, InState. All listed must hold; "A, or B" (of
    any kinds) is one AnyOf of the cases (`patterns any of`), in a rule's or a state's. A value of the SAME copy ("a wire on a circuit whose breaker is over 30 A",
    "a controller that drives any kind not noted drives only 1"): the Limit's `per` names that holder
    and so does the Measured condition's `per` (`patterns same copy`); a kind a table allows on
    several holder kinds is part_of each of them (on any one, copy by copy). A part's own state, copy by copy
    ("need not, while its breaker is the lowest that works", "only with its selector off", "if it feeds the
    pump"): a part state (Actor.PART) in the Limit's `excludes`, a Measured COUNT of it per that holder,
    or the state on an allow-list (`patterns provided`).
  - A state or action the rules define (a pin, control, "held up by a partner", "the area a person
    started in", "a piece still in its starting place", "the gate is open", "the switch is off")?  An
    Achievement of whoever or whatever is in it (Actor ROBOT, PERSON, PIECE, ELEMENT, PART, ALLIANCE), with
    no Award if it earns nothing. A robot's, person's or piece's place and contact that define it ("bumpers
    fully beyond the line", "only contacting its perch", "a crate not touching a robot of that alliance")
    are its Observed.conditions (InZone, Touches), never words. A field element's state has no place or
    contact of its own: the pieces in it are piece states in its involves ("a slot holding a scored crate").
    A state's conditions take the same kinds a rule's do: what it has ("controlling 2 or more crates":
    Measured COUNT of the piece state (bare: a Measured subject is never a Copy) per
    EACH_ROBOT), another state of the same one ("a crate not still in its starting place": InState in the
    piece state, holds False), and the state of an element it touches ("on a perch set high": Touches
    Copy(that element state, OWN); InState only for an element it does not touch). Its time, three ways:
    "only in the first 30 s of Main" (used then): Observed.when; "started the match in the side station":
    Observed.decided_at 0 (declared once with no conditions, "bypassed before the match", "the alliance
    found to score more in the opening": decided_at that moment, no conditions); "a partner pushed in violation of rule N in the closing window", named by a state
    checked later: Observed.ever_in, held from its first moment to the end (`check` reports a `when` state
    that can never hold where it is used). "May also touch another robot that itself qualifies": ThisState
    in its own only-contacting list (a row cannot name itself; the union holds it when there are cases).
    "Pinned" (another robot's state acting on it): InState of Copy(pin, OPPONENT). A count BEGUN by one thing
    that then RUNS on others, touching or not ("the count starts at a pin"): what starts it is Observed.begun_by
    (the pin's contact). A plain pause ("pauses while apart") is a condition held False, its longest gap a
    TIME_BETWEEN Dimension. A pause the manual gives its own resumption or end ("until the PINNING robot moves
    back within 2 m", "if it re-pins within 3 s the count resumes", "ends if apart more than 3 s") is a Pause in
    Observed.pauses: what starts it, what resumes it (resumed_by; the pin's contact for a re-pin), whose
    movement must (mover), and what ends it: ends_after (the pause's own length: 'wait 3 s; a re-pin within 3 s
    resumes') or ends_after_held (how long on_any holds: 'separated for more than 3 s'); one Pause per criterion. An end for good ("ends if the pinner is
    itself pinned") is Observed.ended_by. Then test the form: `timeline FILE STATE` lists its facts, and
    `timeline FILE STATE CASE.json` counts each worked case (pin, back off, pin again; the pinned robot drives
    back; a re-pin inside and outside the window). In a state between two robots
    (its involves names Copy(robot, side)), the other one is Tested.OTHER_ROBOT: "either robot has moved"
    is InState on ACTOR and on OTHER_ROBOT; "2 m apart from each other" a Dimension whose reference is
    OTHER_ROBOT (never Copy(robot, OPPONENT), the nearest one: `check` pair-reference); its contact with
    that robot ("by contact, directly or through a crate") Touches.things=(OTHER_ROBOT,), via what it pushes
    through (`patterns by contact`). Another robot it TOUCHES
    with a condition on that robot ("contacted by an opponent whose bumpers are in its zone"): that robot's
    own state in Touches.things (Copy(state, OPPONENT)), not OTHER_ROBOT (`patterns contacted by`).
    "Only via its bumpers" (every other part may not touch it): Touches.part a Thing that is the robot less
    its bumpers (part_of the robot, leaves_out the bumpers), touching=False (`patterns via bumpers`).
    Team equipment's or a part's own contact ("carried or worn by its drivers"): a part state's Touches;
    there the robot bare is the one it is part of ("detached from its robot": not touching the robot bare).
    Limit its COUNT, DURATION or TIME_BETWEEN; test a robot's, person's or
    element's with InState. A piece state picks out some pieces of a kind: name it in Touches.things, as a
    Limit's subject or `excludes` ("may not control more than 1 such crate"), or in Observed.involves
    ("only crates that never touched the floor score").
  - Measured from a corner, edge, face or center?  A FEATURE Thing (part_of what it is a point of). Copies of
    one part around the whole ("in 3 places about a quarter turn apart"): Limits COUNT and ANGULAR_SPACING on
    the part. A number or tape on the robot is a ROBOT_PART, never a MARKING (a field thing).
  - Several things counted together, named or not?  A GROUPING Thing listing them in `members`.
  - Points or credit that need a state of the scorer or its alliance ("worth 4 while boosted, 3 otherwise",
    "only if it led the opening")?  One Achievement per value, the state in Observed.conditions (InState on
    Tested.ACTOR, holds True or False); `score` refuses a log that pays one without its state. A state that
    ends after a time or a count, whichever first: Dimensions DURATION (of the state) and OCCURRENCES (of what
    is counted, reference the state); "still counts for 2 s after": a GRACE Dimension of the state (after
    only one of its ends, "on the end of the nominal 8 s": its reference is that end's Dimension).
    "More than three times in a match": a Limit OCCURRENCES over its `when`; COUNT is "at once". "At any
    point during the opening": the state's CheckedAt.any_moment. A threshold over some periods counts their
    Awards ("3 in the opening"; "pieces in an open goal", the open periods differing by a state: the
    awards of every case, one threshold). One number on each of several counts ("4 crates on each shelf",
    "on 2 of the shelves"): ONE CountAtLeast over the shelves' entries with each=True (it occurs once per
    shelf that reaches 4), counted by the bonus; never 4 written per shelf. Robots counted on the same copy
    ("2 robots held up from one bar"): Measured COUNT per (EACH_ALLIANCE, the bar); the state holds once per
    bar, and "2 points for each robot past the first" is its Award's each_beyond=Count(1) (the log gives
    `counted`). "3 adjacent slots in a row holding a piece make a chain; a piece counts in one chain; counted
    to give the most": that Measured COUNT with groups=RUNS (SETS for groups with no order); the state holds
    once per group, and the log lists the copies (`patterns adjacent`). A state only one alliance holds ("the alliance that led the
    opening"): Observed.one_alliance. "Both alliances each did it (in a window)": a CountAtLeast of the act,
    whose=EACH_ALLIANCE, the act's Observed.when the window; never an alliance state testing the other's.
  - Items an alliance or robot collects and later spends ("must have 2 stored to start the boost; starting
    it uses them"; "at most 2 at a time")?  A Store: what fills it, its most, and a Use per achievement
    that spends from it. `score` refuses a log that uses more than was put in.
  - A value that differs by kind of event ("12 at championship events"; "events held in country Z")?
    EventKind rows, and one for the rest ("other events") when the general value has no kind of its own:
    a log at an ordinary event names it, as a log naming none gets no number for such a value. A threshold's
    other values are OtherThresholds in `instead` (the last that applies wins); a Supply, Limit or
    Requirement that differs is one row per value, each with its `events`.
    "May increase" with no number printed for those events: Blank.NOT_STATED there; beside a number printed
    for those very events, that number stands (a later change is a later amendment of the season).
  - A credit that is neither match nor ranking points ("each team earns 1 assist credit")?  OtherCredit.
  - An area or time the rule describes without naming ("the far side of the line", "the final 20
    seconds")?  A Zone or WINDOW of its own, citing the rule. "The copy nearest its alliance": the
    alliance's own copy (EACH_ALLIANCE); "the farthest": Copy(it, OPPONENT).
  - Costs: Tier 0 is the plain cost. Ask whether the earlier cost is still given when a tier holds; the
    manual's word says: "plus", "and", "an additional", "also" ADD ("minor, plus major if repeated": both;
    "minor, and for every 3 s a major": one tier, both, the major with Every); a cost named alone ("minor.
    Major if repeated"; "spoken warning. If again, a card") or given instead ("if not a quick fix,
    disabled") REPLACEs a cost of the same kind; a card or disabling named after a points penalty ("foul. If
    egregious, a card"; "foul. If X, disabled") ADDs, because it is another kind of cost, unless the manual
    says "instead"; Deem, Cancel and Waive each
    ADD in a tier of their own (`check` tier-combine). A tier's `applies_if` are alternatives ("If A or B"; "If A and B": one AllOf); its
    `when` holds the time ("if during the match", "during the closing window"). A fact about the
    violation ("if contact with an opponent robot", "if the reach leaves it sealing off a goal",
    "if it lets the robot reach its perch") is a typed alternative: Touches, InZone, InState or Causes,
    as a Requirement would demand it ("if strategic": GAINS_ADVANTAGE). Only a condition none of these and
    no Trigger can say is OTHER_STATED with its words in `stated`. "2 majors": the Sanction twice in `effects`. "At the
    official's choice", "may also get a card": the tier's `officials_choose`, its condition still typed.
    "One more major per contact while across" is a second row, one violation per contact (`patterns contact`).
    "Considered/awarded X": Deem naming X's Award (who receives
    it: `whom`, `among`, `at_violation`). "Not eligible", "for the rest of the match", "pieces scored as a
    result": Cancel, its `which`.
    A cost one rule puts on many ("breaking any rule again may earn a card"; "at match setup every
    build rule, or the match is held"): ONE CostOnRules, never a tier copied onto each rule.
    Penalties that add up within one match whatever rules gave them ("a second warning card in a match
    becomes a disqualifying card"; "in playoff matches two cards to an alliance disqualify it"): an AddsUp
    per match level (per EACH_TEAM, or EACH_ALLIANCE), never a trigger or a CostOnRules; a match log lists
    each card as given, and `score` and `cost --earlier` add them up.
  - About the event, not play (badges, who may fill a role, queueing, inspection procedure,
    eligibility, conduct such as civility or asking others to lose, when and how people may enter or
    leave the field (gates, a light that says it is safe, between matches), cards carried into later
    matches or cleared between rounds, a cost on another match)?  Mark its Source
    OUT_EVENT. Background: OUT_NOT_A_RULE. A rule whose only cost is "will be discussed": OUT_EVENT.
    Judge a rule by what it governs, never by its section: what the robot IS (parts, sizes, settings,
    materials, cost, who made its parts and when) is a robot rule, COVERED; what teams DO with it at an
    event (work on it only in pit hours, get it inspected or re-inspected, present it powered off, bring
    a student) is OUT_EVENT, even printed among the robot or inspection rules.
    What people may touch or do from their places while a match is set up or played (touch a robot or a
    piece, climb on an element, enable a robot, connect equipment) is play, and a number about the robot
    checked at inspection is a Limit: both COVERED. Walking onto the field between matches is the event's;
    reaching or stepping into it during a match is play. So are cards that
    add up within one match (AddsUp) and what a disqualification does to that match. A brief that names a
    rule or kind of rule these words put out wins: a rule it puts in scope that has no place is a roadblock
    to report. "Robot rules" in a brief means rules on what the robot is, as above.
  - None of the above can hold its meaning, after `patterns`?  Only then a Gap, touching the rows it
    changes. A Gap is a cost to every reader: calculations that use those rows refuse to give a number.
    A rule a reader needs to calculate or check is never a Gap: find its place, or report a roadblock.

WRITING A SEASON (tooling agent)
  quotes manual/manual.md --out season/quotes.json
                             every numbered rule's words and PDF page from the converted manual, markup
                             removed (tables as cell text, struck-out words dropped), written in UTF-8
  table manual/manual.md [CAPTION]   the HTML tables (no caption: a list); one table as JSON: each row's
                             page, cells (entries split at <br>), values with merged cells filled in, and
                             its exact quote. Loop over it; never write a table reader of your own
  check FILE                 every cross-row check (`checks` lists them)
  todo FILE --manual manual/manual.md   numbered rules not yet entered, and those with no Source row
  snapshot FILE --out seasons/NAME/snapshot.json [--manual manual/manual.md]
                             the season's data: its rows as JSON (each amount has a plain number `si`
                             in its base unit and exact `num`/`den`) with the model format
                             (MODEL_VERSION) it was written in; refused unless `check` passes and every
                             source is entered. Season data belongs to the kernel: committed snapshots
                             ship inside the installed package (`seasons`, `--season NAME`). Data of
                             another format is refused, with the remedy to regenerate it from season.py
                             (a check of the data, not of the library); a model change regenerates the
                             committed snapshots in the same pull request. A rule change is an ordinary
                             kernel pull request that lists each amended row with its source

READING A SEASON (project agents; FILE is a season .py or a snapshot .json, or in its place --season NAME,
  a season installed with the kernel)
  seasons                    the seasons installed with the kernel, for --season NAME
  answers FILE [--json]      every rules fact a design tool reads, as one versioned document: season,
                             clock, limits (by part role), scoring, supply, field. Things are named by
                             term and role, never by id; "not_stated" carries the reason, "missing" says
                             the season has neither the fact nor a NotStated row (DESIGN.md has the form)
  geometry FILE [--json] [--field DIR]   the season's field geometry (its field folder: extracted.json
                             and authored.json) checked against the season (keys, coverage, stated
                             Locations, identity, skipped parts, sizes, orientation) and answered as in
                             answers' field.geometry; status 2 when the season has no field files yet
  list FILE [--type T]       rows by type         show FILE ID       one row and its sources
  find FILE WORDS [--type T] search ids, labels and source quotes
  trace FILE ID              sources, quotes, gaps, disputes and rows that point at it
  applies FILE ID            every rule bearing on a thing, zone or piece, following what it is part of,
                             its groups, its parts and its piece states, sorted: applies, leaves it out,
                             on its parts, only a condition, named ("what rules apply to my arm?")
  score FILE LOG.json [--json]   match points, ranking points and other credit from a match log
                             (`explain MatchLog`; it names the kinds of event when a value differs by
                             event). LOGS.jsonl: one log per line, all scored in one process
  robot FILE CLAIMS.json [--json]   check a robot concept against every robot rule (`explain Claim`); a
                             claim's subject, reference, per or excludes may name a part role (ROBOT,
                             BUMPERS, "PERIMETER:OWN"), so one claims file serves every season; a claim
                             may name the copy it is about ("copy": "left controller") for rules
                             judged copy by copy; --event ID ... : rules held only at other kinds of
                             event do not apply
  cost FILE RULE_ID [--if TRIGGER ...] [--at PERIOD_OR_STAGE ...] [--holds N ...] [--items N]
                    [--over N] [--seconds S]     what one violation costs, tier by tier: the rule's
                    own tiers, then those of each CostOnRules naming it. --if names the trigger words
                    that hold; a tier whose alternatives are words (OTHER_STATED) or typed conditions
                    holds only if its number (from 0, as `cost` prints them) is in --holds (the
                    caller judges them), as does a cost left to the officials' choice. --items alone on a
                    count Limit also gives the items over its most. --seconds: how long the problem went
                    on uncorrected, for a penalty repeated over time (Every).
  timeline FILE STATE [CASE.json]  one timed state through a worked case: with no case, the facts a case
                    names; with one, each occurrence's count and when each DURATION Limit on it breaks (`explain
                    Timeline`). The case's facts (places, contact, who moved) are the caller's to judge
  referee FILE MATCHES.jsonl [--json] [--field DIR]   decide recorded matches from what an engine reported
                    (`explain Snapshot`): every state, scoring and computed violation, the match log `score`
                    pays, which credits rest on asserted facts, and each test not decided with the fact it
                    lacked; one match per line, all in one process (DESIGN.md "The referee")

USING IT FROM PYTHON
  import game_model as gm; season = gm.load("FILE")        # .py season or .json snapshot
  from game_model.installed import load_installed; load_installed("NAME")   # a season installed with the kernel
  from game_model.answers import answers; answers(season)    # the answers document, as a dict
  from game_model.geometry import season_geometry; season_geometry(season)   # its field geometry, or None
  from game_model.batch import score_logs; score_logs(season, logs)   # many logs, readings built once
  from game_model.referee import Referee; m = Referee(season).begin()   # live
  m.observation_schedule()  # call before the first snapshot for fixed times, horizon and each reading's clock end
  m.step(snapshot); m.end()
  season.of_type(gm.Award); season.get("award.x"); season.referrers("ach.y"); season.name
  from game_model.score import score; from game_model.comply import check_robot, cost
  Amounts: x.si is the exact value in the base unit; float(x); x.value_in("in").

LEARNING MORE (no season needed): `guide` (this), `types` (--fields: every type's fields and every word list
  on one screen), `explain NAME`, `patterns [WORD]`, `example`, `checks`.

CHANGING THE MODEL (tooling agent, with the requester's approval)
  A new game mechanic gets a new type or a new word; a meaning never changes, and it is removed only
  together with the type, field or word it describes, in the same pull request. Add it, then run
  `meanings`: it fails if any kept type, field or word meaning changed, and `meanings --update` records
  the new ones and removes those of removed ones. Raise MODEL_VERSION in catalog.py, and regenerate the
  committed snapshots.

RULES OF READING THAT NEVER CHANGE
  - Every Limit and Requirement applies on its own; a list of conditions must all hold (an AnyOf in it:
    any one of its cases). While its conditions hold, a MUST_NOT's demands are enough to break it and a
    MUST's are needed to obey it; a state's conditions are what it needs (officials may judge more).
  - Whose copy is always a Copy, seen from the one the row is about; a bare row is SHARED or is that one.
  - A Limit's bounds are on the value its `basis` names; each item obeys when they hold or any of its
    `or_meets` ways holds (a way with `only` is for those members of the subject's group). A claim meets
    only rules measured the same way: subject (or a member of a group bounded item by item), measure,
    basis, per, reference and excludes.
  - Tiers: a tier holds when the violation is at one of its times (if any) and any one of its
    `applies_if` alternatives holds (if any; an AllOf: all its parts); a typed one is tested on the violator (ACTOR) or the
    other robot involved. The last REPLACE tier that holds applies, plus every ADD tier that holds.
  - A group's rule binds its members; `part_of` names only wholes, `members` only a GROUPING's. An
    allow-list with `among` binds the items of those kinds only: listed ones are allowed, all others forbidden.
  - ThisState in a state's own definition means others in that same state (in InState: others in it acting
    on this one); a state with `decided_at` is fixed at that moment and holds, or not, to the end of the
    match; one with `ever_in` holds from its first moment in those periods to the end; one with `ended_by`
    stops for good when any of those holds (nothing joins across it); one with `begun_by` begins only
    when those hold too, then holds while its conditions do and no Pause is on, paused otherwise; a Pause
    resumes when its resumed_by hold (empty: when its on_any no longer do) through its mover's movement, and
    ends the occurrence once it lasts longer than ends_after, or once its on_any has held without a break
    longer than ends_after_held. A state counted in groups holds once per group.
    A state named in another's conditions is tested at the moment the other is (a parking state "and not
    eligible for climb points", checked at 3 s before the end, tests the climb then).
    A CostOnRules's tiers are read the same way among themselves and given on top of the rule's own.
  - A Measured condition per a holder the Limit's `per` also names tests the same copy as the amount.
  - A Deem gives its award to the robots `whom`, `among` and `at_violation` name; `among` counts
    robots deemed to the state by the same violation; with `regardless` it survives every Cancel.
    Ceilings (Cap) apply to deemed awards too, and a count ceiling keeps the most valuable. A match log
    lists a deemed award as it lists any, with Happened.deemed_by naming the rule; it needs no state.
  - A Limit on a part binds every such part a robot has; a robot without the part has nothing to
    measure. A break is excused when any one entry in `allowance` fits it (an Excuse: all its qualities).
  - Conflicting sources: update over manual; rule text over blue box, headline, figure or
    metric conversion; manual over answer; then the later issue. If neither governs, the
    Dispute is UNRESOLVED: with the other reading typed (overruled_value), `score`, `robot` and `cost`
    report a result under each reading, marked DISPUTED; without it they refuse (`explain Treatment`). An
    other reading that names a fact no condition holds ("a robot awarded the bonus because of rule N") types
    that fact as a declared state (`patterns because of`).
  - A row with `events` holds only at those kinds of event; with none, at every event. Of a threshold's
    `instead` entries that apply (achievements reached, kinds of event), the last is used; none: at_least.
  - An observed achievement counts only while its Observed.conditions hold, and only in its
    Observed.when (or, with ever_in, from its first moment there on); `score` refuses a log that lists it
    where a state it needs is not listed for the same
    alliance (and robot), under a period outside its `when`, or that uses more from a Store than its fills
    put in. Rows `score` cannot use (a gap, an untold threshold) stop only the
    totals they reach: match points stand when only ranking points or other credit are untold.
  - Match clock: seconds from the match start, counting any pause (a pause is a PHASE, NO_CONTROL).
  - Credit: the match log lists each occurrence under the period the sources credit it to, by the event
    Award.credit_event names (the sensor, entry, first reached, the check); a rule saying which period a
    piece counts for ("the cheapest crate is the one taken away") is the log's to apply. A grace
    that runs past the next period's start (counted until 24 s, next phase from 20 s) is settled by
    that credit, never by splitting the clock.
"""
