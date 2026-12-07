# game_model: design

A season is a list of typed rows. Every row type has one fixed meaning in every season, and the code prints it
(`python -m game_model explain NAME`). The game's own words sit only in `label` and in source quotes; no
calculation reads them (a test swaps every label for "x"). Rows are frozen dataclasses, type-checked when written.

## How the types connect

```
Document <- Source <- (every fact row names its sources)
Game, Period, EventKind ........... match clock (phases tile it, pauses too; windows); kinds of event (`events`)
Thing, Zone, Piece ................ what rules name; part_of builds wholes and FEATUREs; a GROUPING lists members
  (in the order its ordered_by sources print them, if any); a part may be its whole less some parts (leaves_out:
  "the robot excluding its bumpers")
  Supply (totals, shares, defaults), Route (from, through, to), Dimension (sizes; numbers in definitions), Location
Achievement <- Award <- Cap ....... what is achieved or what state holds (robot, person, piece, field ELEMENT, a
  robot PART's copy, alliance), worth match points, ranking points or OtherCredit (robot, alliance), ceilings;
  Observed.conditions = a rule's condition kinds, on the one in it (ThisState: others in it) ; its time: when =
  only then | decided_at = fixed at a moment | ever_in = from its first moment there to the end ; begun_by = what
  starts an occurrence that then runs on its conditions ; pauses = Pause(on_any, resumed_by, mover, ends_after |
  ends_after_held: the pause's length | how long its cause holds) ; ended_by = what stops it for good ;
  Measured.groups = once per holder | per SET | per RUN ; Award.each_beyond = paid per item past a number ;
  InState(Copy(robot state, side)) = a robot of that side in it acts on it ; in a state between two robots the
  other one is Tested.OTHER_ROBOT ; in a piece or part state the robot bare is that robot (a part's: its own) ;
  test = Observed | CountAtLeast(-> Achievements or Awards, `each`) | PointsAtLeast(-> Awards) | Result, +
  OtherThresholds ; CheckedAt (at, or any moment) ; Store(fills, most, used_by: Use) ; Penalty <- AddsUp
Limit(basis, per, only, or_meets: Bound(only: members)...), Requirement(among: kinds | pieces, involves, excludes)
  -> Tier(when, alternatives: trigger words, demand facts, AllOf(parts) for "and"; REPLACE|ADD, officials' choice)
  -> Sanction | Deem | Cancel | Waive; allowance = a quality | Excuse(all_of qualities) ; conditions = InZone |
  Touches(things incl. piece, robot, element states, ACTOR when OTHER_ROBOT is tested; excludes, via, within;
  support: a touch, some, all, or hanging) | Measured | InState | AnyOf(cases) for "or" ; GRACE -> the end's Dimension
  demands (enough to break a MUST_NOT; a judged act has none) = InZone | Touches | InState | Causes(state, within)
Copy(row, OWN|OPPONENT|ANY|SAME_COPY) .. whose copy, at every reference to a row that has one per owner, or
  to a SHARED piece's state whose definition names sides (read from the other side); a piece state's robot bare = that robot
Exclusive (costliest) ; CostOnRules(rules or all -> Tiers) ; Gap -> rows ; Dispute -> one field (+ other reading)
Thing.roles (PartRole) ; term on Thing, Zone, Piece, Achievement, Award, Penalty ; EventKind.level (EventLevel) ;
  NotStated(role, measure, stage, reason)
  answers a needed selector (needed.py: NEEDS, FIELD_NEEDS) ; Award.credit_event ; Cap.each_copy_of -> Happened.copy
```

Calculator inputs (`MatchLog`, `Happened`, `PenaltyGiven`, `Claim`, `Timeline`, `Step`) are typed and
self-describing too, but are not season rows; so is the model's own list of what
the answers need (`Need`), so are the types of a season's field geometry (`FieldGeometry` and its parts, below), and so
are the referee's snapshot and outputs (`Snapshot` and its parts, below).
Counts: 25 row types, 26 value types, 25 quantity kinds, 49 word lists (224 words), 7 input types; 311 fields on rows
and values; 25 checks; 13 field-geometry types (70 fields); 12 referee types (65 fields).

## Each row type, and what needs it (journeys; kinds of rule found in both manuals)

| Type | Holds | Needed by |
|---|---|---|
| Document, Source | official document (date may be Blank); one citable rule/section/table/glossary entry, quote, page, coverage | T5, A2, D1; every cited rule |
| Game, Period, EventKind | alliances, robots, match end, momentary/continuous; phases (a pause is a NO_CONTROL phase) and windows; kinds of event a value or rule differs at | D2, A1; match timing, pauses, values per kind of event |
| Thing | structures, field designs, markings, targets, robot, parts (and circuits), roles and body parts, GROUPINGs, FEATUREs; a whole less some of its parts | P2; field and robot sections, circuit tables, "the robot (excluding bumpers)" in every manual |
| Zone, Piece | volume or plane, per alliance or shared, height, edge tape; shape, firmness, groups | D1; field areas, piece definitions |
| Supply | a total, a share of totals, the default when teams choose nothing; the place as a Copy | A4; setup and staging |
| Route, Dimension, Location | piece movement and the openings it passes through; one stated measure (also numbers inside a definition, what a place holds); positions | P1, P2, D1, D2; feeding pieces, field drawings |
| Achievement, Award, Cap | observed state or event (scored or not; of robots, people, pieces, field elements, part copies), what defines it (states, place, contact, an element's setting touched, a count it has, another robot's state acting on it), when it is itself (only then, fixed at a moment, or from a moment on), what begins it, how it pauses and resumes (who must move, how long), what ends it for good, how many times a count makes it hold (per holder, set or run), held at a moment or at any moment, one alliance only; thresholds over achievements or awards, result; value per period, credit grace; ceilings | A3; scoring tables, defined states, pin counts, exemptions |
| Store | items an alliance or robot collects and later spends: what fills it, its most at once, what uses how many | A3; actions bought with stored pieces |
| Penalty, AddsUp | points to opponent and effect; one kind that adds up within a match into another, per team or alliance, per match level | penalty tables, card sections |
| Limit | a bound on one measure (versions and ID numbers too), maker-stated or set; per holder or combination; other ways to meet it, each item any one, some (its own bounds too) for only some members of a group (allowed numbers per kind); a measuring tolerance; all Limits apply, so a further threshold on one amount is a second Limit | C2, D3; construction rules, pieces held, allowed ports by protocol, escalating costs |
| Requirement | a judged rule; `demands` holds positions, contact, states or effects (Causes); `excludes` its exceptions; ONLY_THESE allow-lists over the kinds in `among` (or what the actor holds or does), only-legal and forbidden routes | D3; play conduct, allow-lists of one kind of part |
| Exclusive, CostOnRules | rules where one action is charged only the costliest; a cost one rule puts on many (any rule, or a list) | notes on overlapping rules; cards for any repeat, build rules at setup |
| Gap, Dispute | a rule no type can hold; two sources disagreeing on one field, with the overruled value typed | T4; A5 |
| NotStated | a needed selector (a part role, or a measure of a role at a stage) the sources state nothing for, with the reason and the source that shows it | the answers; `check` needed |

## Why it is shaped this way

- **A meaning never changes; it is removed only together with the type, field or word it describes**, in the same
  pull request. `meanings.json` holds every meaning; `meanings` (and its test) fails when a kept meaning's text
  changed, when an entry outlives what it describes, or when a name has no entry.
- **Meaning in types, not in names or settings.** No setting changes how a field is read; `basis` says
  which value is bounded, `or_meets` lists other ways, the same in every season (the one pairing: a holder
  named in both a Limit's and its condition's `per` is one copy). A Blank says why a value is missing.
- **Numbers.** Exact fractions in one base unit per kind, written in the manual's unit (`Length(52, "in")`).
  Kinds never mix; moments, gauges, versions and ID numbers do not add; text and floats are refused. A version
  packs into one ordered number, so "or later" is a bound. JSON adds a plain number for other languages.
- **Few general types.** Conditions are four kinds; a cost is tiers of four effects; geometry is FEATUREs plus
  distances; a GROUPING lists its `members` (rows already written), so a group a later rule names is written
  there; `part_of` names only wholes. Unnamed places and times are rows. Every state is an Achievement of
  whoever or whatever is in it, defined by a rule's own condition kinds and its time, never words; an element's
  state is in Touches when that element is touched, else InState (enforced). Intent is an excuse. No game nouns.
- **Whose copy sits at the reference, never on the row around it.** One rule can name several per-owner
  things with different owners (pieces of either side, in the opponent's half). So every field that points at
  such a row takes a `Copy(row, side)`, the side seen from the one the row is about; a row the field is about
  (actor, a condition's part, `part_of`) is bare. There is no default to remember. A definition is written
  once, from its owner's side ("scored in a bin: not touching a robot of that alliance"); a rule reading it
  from the other side names `Copy(state, OPPONENT)` even when the pieces are SHARED, never a mirrored state.
  Inside a piece state the robot bare is that robot itself (the one the row using it is about); elsewhere a
  robot is always a Copy, so "its alliance's robots" and "that robot" never look alike.
- **Scope by what a rule governs, never by its section.** What the robot is (parts, sizes, settings, cost, who
  made its parts and when) is in; what teams do with it at an event (pit hours, inspection procedure) is out,
  wherever printed: the model has no event schedule, so such a rule would have no honest place.
- **Context is a typed field, never an assumption.** A value that differs by kind of event lists its kinds; points
  needing a state or a time name it. A log leaving the context out gets no number; one paying without it, refused.
- **Effects are not contact, and neither is support.** "May not cause, eject, damage, prevent" is a `Causes` on
  the state brought about; "supported by", "resting on" is Touches.support (weight borne): a robot brushing a
  piece does not hold it up, a piece leaning on a wall rests on the floor; "suspended from" is HANGING (standing
  on the carpet is not), and the obeying robot holding up another tests the other (OTHER_ROBOT on ACTOR).
- **Facts join with "or" and "and" whatever their kinds.** A list of conditions means all; a tier's alternatives
  mean any. AnyOf puts one "or" inside the first (a place reached by touching it, or by resting on a piece
  that does), AllOf one "and" inside the second ("strategic and again later"), as Excuse does for allowances.
  A grace that follows only one of a state's ends names that end's Dimension (`reference`); with none, every end.
- **A typed rule is never wider than its words.** A MUST_NOT's demands are enough to break it; a state's
  conditions are only what it needs. An act officials judge ("grab") keeps its contact as a condition, so no
  row makes driving on the carpet a foul; the statement's closed `demand` word lets a check see the difference.
- **A count that goes up and down is a Store**; **a count over some periods counts their Awards**; **"both,
  each" is EACH_ALLIANCE**; **one number on each of several counts is `each`** (`check` repeated-threshold);
  **penalties adding up within a match, from any rules, are a row (AddsUp)**; `score` converts.
- **The same copy is said with `per`, twice.** A Limit per a holder (a controller, a circuit, a side) with
  a Measured condition per the same holder tests that copy ("a wire on a circuit whose breaker is over 30 A");
  a part's own state is held copy by copy (an exemption: that state in `excludes`; on a holder: a COUNT of it
  per that holder). `robot` judges copy by copy and never fails on worst cases that may sit on different copies.
- **A cost on many rules is stated once** (`CostOnRules`: "any rule", or a list). Its tiers are read among
  themselves and given on top of each rule's own; copied onto every rule, one fact would look like hundreds.
  **A list goes by each row's own rule**, its first numbered rule (`rule_rows`): "every build rule" lists the rows
  of the build rules, never the rows of the rule that states the cost (they carry its tiers as their own, so the
  list would cost them twice and add what it gives only for breaking the build rules), nor a row of another rule
  that cites a build rule for its bound, nor a rule of a section the words do not name (inspection rules carry only
  the any-rule cost).
- **One test for labels.** A label names a row and never narrows a rule; each qualifier has a field, or it is a roadblock.
  "All of it but one part" is such a qualifier: a part of the whole with `leaves_out`, so contact, sizes and
  `applies` see every other part, and the part left out is never caught by its place (bumpers sit outside the frame).
- **An allow-list says which kind it ranges over** (`among`, a Thing for the kind), because the actor is who
  obeys, not what is listed: two lists on one robot then never forbid each other's items, and an item of the
  kind that no row names is forbidden. `check` refuses a robot's list of parts with no kind.
- **A definition may name others in itself** (ThisState: "another robot that itself qualifies"), a fixed point
  rows state once. **A state fixed at a moment** (`decided_at`: "started in the side station") holds after the
  one in it moves, so the rule using it binds exactly when it is broken.
- **A state's time is one of three, and its user decides which.** "Only then" (`when`) is for a state used in
  its own time; "fixed at a moment" (`decided_at`) for where it started; "from its first moment on" (`ever_in`)
  for a state another state names after its time ("a partner pushed in violation of rule N", the perch checked
  later; `check` dead-at-check). A restart is its TIME_BETWEEN, an end for good `ended_by`: one state, one
  count. "Pinned" is the pin read from the other side (InState of Copy(pin, OPPONENT)), never a mirrored state.
- **A state between two robots names the other one** (Tested.OTHER_ROBOT): its conditions on each robot, what
  its contact touches, a size's reference ("apart from each other"); Copy(robot, OPPONENT) there would be the
  nearest opponent, which a third robot decides wrongly (`check` pair-reference). TRAVEL runs from its start.
- **Every Limit applies on its own, so thresholds stack**: a further number with its own cost is a second
  Limit, both charged; `check` flags a looser Limit in fewer circumstances at the same cost ("unless in Z").
- **A cost's tiers follow the manual's own joining word.** "Plus", "and", "an additional" give a cost as well
  (ADD); a cost named alone replaces (REPLACE); a cost from the start and one repeating over time are one tier.
  The manuals' penalty tables read "plus" this way, so no check second-guesses a same-kind ADD.
- **One place for "how many it holds or controls"**: a COUNT of the piece state that says so, never a measure
  whose meaning is a manual's definition of control. **Points per counted item past a number**: the Award's
  `each_beyond`, the log saying how many were counted (in words, three robots read two ways). **Copies around
  the whole**: ANGULAR_SPACING (the nearest two), as copies in a line have SPACING. A field thing is never part
  of a robot (a number on its bumpers is a ROBOT_PART, so `robot` reaches it).
- **What starts a timed state can differ from what keeps it** (`begun_by`); **a pause can carry its own end**: a
  plain "pauses while" is a condition held False; a pause the manual gives a resumption ("until the pinning robot
  moves back", "a re-pin within 3 s"), a mover or an end is a Pause, one per criterion. Its end times what the
  words time: the pause (`ends_after`: "wait 3 s") or its cause (`ends_after_held`: "apart for more than 3 s"),
  which differ when the other robot closes the gap. `timeline` runs worked cases through the rows.
- **Groups are counted by the rows** (Measured.groups SETS, RUNS): the log lists the copies, `score` counts.
- **Officials' judgments stay judgments, but typed.** Achievements arrive in a log (one a Deem gave names the rule,
  `deemed_by`, and needs none of the states its definition does); Requirements are NEEDS_JUDGMENT;
  "if contact" is a typed tier alternative, "the official's choice" a flag, both given only when told (`--holds N`).
- **Conflicts** (my policy, from the manuals' own statements of authority): update over manual; rule text over
  blue box, headline, figure or metric conversion; manual over answer; then the later issue (of one document's
  passages, by revision marks). Otherwise UNRESOLVED, and the model settles nothing: the Dispute types the other
  reading (`overruled_value`, of the disputed field's own type, valid in the row), and `score`, `robot` and `cost`
  rebuild the season under each reading and report every result, marked DISPUTED (the requester's decision);
  with no typed reading they refuse. One source read two ways, or one that only adds a condition, is no Dispute.
- **Season data belongs to the kernel**: each season's snapshot (`seasons/NAME/snapshot.json`, written by
  `snapshot` only from a season file `check` passes, with every source entered; a snapshot or `--season` given to
  `snapshot` is refused with the remedy to regenerate from season.py, since a loaded snapshot lists its rows in
  another order and the same rows would write other bytes) is data that records the model format it
  was written in; reading another format is refused, naming both formats, with the remedy to regenerate it from the
  season's source (its season.py); there is no migration. That is a check of the data
  (`snapshots.check_data_format`), not a gate on the library's own version. A change to the model regenerates the
  committed snapshots in the same pull request. The snapshots ship inside the installed package (the data package
  `game_model_seasons`, mapped from `seasons/`); every command takes `--season NAME` in place of a season FILE, and
  projects hold no rules files. A rule change is an ordinary kernel pull request that lists each amended row with its
  source; there are no numbered releases.
- **Answers select by part role, measure and stage, never by id or label.** A Thing lists the roles it plays
  (`PartRole`); the robot's kind plays ROBOT, and a whole less some parts plays what its whole plays (not a part an
  EXTENSION Dimension picks out by place: 'its parts outside its frame, except its bumpers'). What is picked out by
  place is a fact of the season, so every reader that asks `plays` (the answers, `check`'s needed and one-form
  checks) runs inside `reading(season)` (`needed.read_whole`) and judges a part as the answers do. The needed facts are
  part of the model (needed.py): each selector (`explain Need`) and each field the answers read. `check` reports
  a season that neither states one nor says, in a NotStated row with its reason, that its sources do not; `snapshot`
  refuses it. A role not stated covers every size of it or measured from it. The forms the seasons wrote two ways
  have one: the starting configuration is Stage.MATCH_START (a Limit at INSPECTION states no starting size, and a
  starting size at INSPECTION held only in a state of the robot is reported); the field's long size is a DEPTH; the
  robot's height a HEIGHT, never a TOP_ABOVE from the flat floor; each role is played by one Thing (`check` one-form).
- **The manual's own name is the identity across authors** (`term`): two rows of one type never share one, an award's
  term with its credit periods (a table row paid in two periods is two awards of one term). Only a defined term
  counts: one the glossary defines, or a capitalised name a section introduces or defines (with its short form in
  parentheses, or in a sentence saying what it is). A capitalised run of defined words that no line introduces (a
  place word plus a marking's term), a name printed only inside a numbered rule and a mixed-case name (a product, a
  heading, a caption) are not terms, so two authors cannot read them differently. An award's term is its scoring
  table's row label, as printed. An achievement takes the defined term the manual gives that state or act; failing
  that, when it is the only achievement its row's awards pay, that row's label, as printed, like its awards;
  otherwise none (Blank.NOT_STATED).
- **A group's order is the manual's or none** (`Thing.ordered_by`): a GROUPING cites the words that list its members
  in order, or has no order. Copies the manual never tells apart in a list have no place a reader could find, so no
  number is made up for them.
- **What credits an occurrence to a period is a word** (`CreditEvent`, settled from the scoring rules of the manuals
  read so far: the field's sensor, the piece entering, a state first reached and held to its check, a state found at
  its check); none of them credits by release, so no word does.
- **A ceiling in each copy of a target** (`Cap.each_copy_of`, a Count): the log names the copy of each line
  (`Happened.copy`) and `score` keeps the most valuable occurrences per copy, noting what it cut.
## The answers document

`answers FILE --json` (`game_model.answers.answers(season)`) is every rules fact a design tool reads, so a caller
never reads rows. Its form:

- **Top:** `"format": "game_model answers"`, `"answers_version"` (the document's own version, apart from
  MODEL_VERSION), `"model_version"`, `"identity"` (`"year"`, the Game's year, and `"manuals"`, each MANUAL
  document's sha256: the season's own content, so two documents written from files are told apart; `"season"`, the
  installed season's name, or null for a season file or snapshot file), and one object per family: `season`,
  `clock`, `limits`, `scoring`, `supply`, `field`.
- **Selection:** by part role (`plays`), measure and stage through the needed-facts list (`needed.py`), and by
  row type and kind (a FIELD Thing, a PHASE, a MANUAL Document). No answers code names a row id.
- **Values:** an amount is `{"q", "si", "num", "den", "base", "shown"}` (exact: si = num/den); a word its name; a
  date ISO; Unbounded `{"unbounded": true}`; Blank.NOT_STATED `{"not_stated": reason}`; Blank.NOT_ENTERED
  `{"missing": reason}`; Blank.NOT_APPLICABLE null. A needed fact with a NotStated row is `"not_stated"` with the
  row's reason; with neither a row nor a NotStated row it is `"missing"`, which `check` reports.
- **Names, not ids:** a Thing is `{"term", "roles"}` (a FEATURE, and an unnamed row in no named group, adds `part_of`
  and `copies`, a whole less some parts `leaves_out`), a zone, piece, achievement or award `{"term"}`, a Copy adds
  `"side"`, a period is
  `{"kind", "start", "end"}`, a kind of event `{"level"}` (its EventLevel word: the manuals print its name in mixed
  case, so it has no term), a penalty `{"term"}`. A condition is `{its kind: its fields}`
  with rows so named. Lists are in content order, so the order rows were written in never shows.
- **An unnamed copy is named through its group:** where the manual prints one name for several rows (two copies
  it calls only by the group's name), each row's term stays NOT_STATED and, wherever it is an entry or a reference,
  it adds `"group": {"term", "member", "of"}`: the term of the smallest GROUPING with a printed term that lists it
  (fewest members, then term), its place in that group's `members` (from 1) and how many members there are
  (`answer_values.groups`). The place is given only when the group has `ordered_by` (the manual lists its members
  in that order, so a reader of the manual alone can number them); otherwise the entry is `{"term", "of"}`. A row
  with a term of its own, or in no named group, has no `"group"`.
- **An unnamed row in no named group is named through its wholes:** a reference to a Thing or Zone whose term is
  NOT_STATED and that no named group lists adds `part_of` (the references of the wholes it is part of, each in its
  own form: a term, a group, or again its wholes) and `copies`, the form a FEATURE's reference has
  (`answer_values.placed_by_whole`), so it never reads as a bare "no name" (the slots of one shelf: no name, part
  of shelf 2 of 3).
- **A list names each row once, by the row, not by its answer** (`answer_places.once`): targets, pieces and
  penalties keep one entry per row, so two rows the answers write alike (the members of an unordered group, two
  unnamed places) are two identical entries, and the list's length says how many there are; one row reached twice
  is one entry. A threshold's counted entries are the exception, by content: an award paid in two periods is two
  rows and one count.
- **trace:** each answer's row ids, labels and cited source keys, for people and `trace`. Everything outside
  `trace` is what someone reading only the manual could write; drop `trace` to compare two documents.
- **unsettled:** an answer whose own rows a Gap touches or an unresolved Dispute is about, or that rests on
  such a row as `score` follows it (a threshold counting or waiting on it, a state an observed achievement names),
  carries `"unsettled": ["GAP"]` or `["DISPUTE"]` (the key is there only then); the gap's or dispute's words, with
  the row it rests on, are in its trace.
- **Families:** season (the game's name as the manual prints it, `game_name`; documents: kind, edition, issued,
  location, sha256; the evidence cutoff; a date not stated
  says that no issue date is printed and that the sha256 identifies the edition); clock
  (alliances, robots and teams per alliance, match end, phases with control, windows with the phases they lie in);
  limits (`roles`: who plays each needed role; `envelope`: each needed measure with its Limits, both bounds,
  `when`, conditions and exclusions, the penalties breaking it can cost (by term: its own tiers' and those of each
  CostOnRules that lists it or every rule, as `cost` reads them, those rows in its trace) and, for a further threshold, the
  bounds of the stricter Limits it only escalates (`escalates`: same subject, measure, holders, times, conditions,
  exclusions and events; empty for the rule itself); `mass`: every mass limit on the robot, a part of it or a group holding it (what is brought to inspection) with what it leaves out, by role;
  `piece_counts`: limits on how many pieces a robot, a person or an alliance may hold or keep, each with whose count
  it bounds, `per`: a human player's holding, an alliance's storage area); scoring (per award: term, its achievement's term, actor,
  kind and the states it needs (its InState conditions, each state by term with whether it must hold: what tells
  apart awards of one play, such as points only for the alliance that led), pieces and targets (what it involves, the zones, things and openings its conditions name, where a
  count is taken, and the places of a state it is built on, each with whose copy it is seen from the one that
  scores (answer_places.py); never a state that must not hold or a thing it must touch none of),
  `passage` (the required `entry`, `detector` and `within` places by reference and kind, or null for a rule
  without a required passage), credit periods,
  value, each_beyond, levels, credit event, threshold with its alternatives by event (a counted threshold with
  its own); no grace, check moment or ceiling: those are `score`'s); supply (pieces with shape, firmness and
  sizes, a group's sizes among each member's, and `mass`: the piece's MASS sizes (of it or a group it is in), the
  NotStated reason, or "missing", never a missing key; supplies with total, preload and what they are shares of; routes (not one a MUST_NOT
  forbids); stores; HOLDS
  capacities); field (the field's depth and width, field things, their groups (a group of field things may also
  list kinds of piece, as a venue that 'includes the field, the scoring pieces, ...' does; a group of pieces only
  is a group of pieces, and one with a robot or team part is not on the field) and zones with copies, form, tape
  and sizes, the rules placing a robot in a zone of the field at the start, never in a zone each robot carries, and
  `geometry`: the field geometry, below).

`score --json` and `robot --json` give their results as data, one entry per reading of an open dispute (null
when none is open). A `.jsonl` log file is scored in one process, the season and its readings built once
(`game_model.batch.score_logs`); every line is printed, a log that cannot be scored as an `error`
line (a line that is not a JSON log object too; a single log of that kind stops with a log problem), and the command then exits 3 when any line is an error (0 when all were scored, 1 for a Stop), so a caller
that checks only the exit status cannot take a partly scored batch as done. A robot claim may name a part role where it names a row. A snapshot (`snapshot`)
is the rows with a format marker and the model format: the kernel's season data, read by `load` and `--season`, with
one data-format check, `snapshots.check_data_format`.

## Field geometry

Every coordinate that is drawn or modelled lives in the season's field geometry, not in rows; a `Location` row keeps
only a coordinate from a table of target positions the manual or its drawings state, and `geometry` compares the
two.

- **Files**, in `seasons/NAME/field/`: `cad.json`, the map from the official CAD file to items (read only by the
  extraction in `frc_design_kernel`, which needs a CAD kernel); `extracted.json`, the extraction's output (schema
  `frc-design-kernel/field-geometry@1`, never edited by hand); and `authored.json` (schema
  `game_model/field-authored@1`), geometry that needs authoring from drawings or CAD measurements.
  `geometry.read_geometry(folder)` reads the last two together
  as one `FieldGeometry`; no merged file is written. A season's folder is `Season.field`: an installed season's in
  the data package (`*/field/*.json` ships), or `field` in the season's folder for a file (beside `snapshot.json`,
  and beside the `season/` folder of `season.py`). Neither file there: the season has no geometry yet. One alone,
  an unknown key, a piece that is not convex or turns round twice (a star), a band upside down, a boundary whose
  sides cross, an authored heading outside (-180, 180] or two items with one key: refused, naming the file and
  place.
- **Items** (`explain GeometryItem`) are keyed by `of` (a Thing or Zone id), `alliance` (`blue`, `red` or `none`
  in the files; Alliance or Blank.NOT_APPLICABLE when read) and `copy` (the copy number the season's field notes
  give, the same numbering for both alliances; where the manual numbers copies, that numbering). A SHAPE is convex
  pieces, each a plan outline in the field frame with its height band `[bottom, top]` (a concave thing, or an arm
  over open space, is several pieces); a zone's top the season leaves UNBOUNDED or NOT_STATED is null, never a
  stand-in number, an UNBOUNDED one always is, and a thing's never is (`geometry` checks all three); a moving structure's SHAPE has
  one configuration per setting the season names, each with its pieces. A POINT is `at`; a POSE adds `heading` and
  `pitch` (headings in (-180, 180]); an OPENING (authored only) is an `outline` of corners in one plane and the
  direction pieces, robots or a person's reach pass `through` (an opening, or a plane a rule tests reaching past);
  an unbounded plane's upper corners have a null height, and it stands upright. Lengths are metres and
  angles degrees, as plain numbers: drawn values, never the manual's exact amounts. Every item has its source: CAD
  part names (`cadParts`, `skippedParts`), or `cited` Source ids.
- **`authored.json`**: `schema`; `identity` (`year`, `manuals`: the answers' identity without the installed name);
  `boundary`, the field's plan outline; `items` (each with `source: {"cited": [...]}`); `reasons` (`of`, `reason`:
  a structure or zone with no item); `landmarks` (`of`, `alliance`, `copy`, `at`, optional `heading`, `cited`: the
  asymmetric reference); `nominal_differences` (`dimension`, `nominal`, `drawn`, `drawn_from`, `reason`);
  `comparisons` (`dimension`, optional `items` (keys) and `pieces` (numbers from 0) it is a size of, `along` x or
  y and `tolerance` in metres, `cited`: where the drawings say more than the defaults; or `skip`, the reason the
  check leaves the Dimension out, listed as skipped with it; one per Dimension, and one whose Dimension is never
  compared fails); a whole with no item is measured on its physical parts (Things), never on Zones part of it; `numbered` (`of`, `alliance`, `copy`, `cited`: which copy carries which official
  number); and `notes`, for people. An item the extraction read as empty (its `skipped.items`) is authored here; an
  authored setting of a moving structure joins that structure's extracted settings, carrying its own note (the
  item keeps the extracted note; the answers trace both).
- **`geometry SEASON [--json] [--field DIR]`** checks it against the season (geometry_checks.py): every key names a
  row of the right type and alliance (a shared row's copy has none), no setting is named by a row id, and no two
  rows' items are answered alike (the same reference, stated sizes, alliance, copy and kind); every
  FIXED_STRUCTURE and MOVING_STRUCTURE Thing and every Zone has an item or a reason, not both; every Location that
  states a coordinate agrees with its item within 25.4 mm and 2 deg (a shape's place is the middle of its box);
  the identity is the season's; every skipped item is authored; the sizes; and the orientation. Status 0 when all
  pass, 3 with the report when one fails, 2 ("no field geometry for this season yet") with no field files.
- **Sizes: the drawings and CAD win for the field.** A Dimension of a field Thing or a Zone whose measure has a
  meaning on the record is compared (geometry_sizes.py), on each item of its row (or the items and pieces a
  comparison names), or, for a row with no item, on the union of its parts' items per alliance: WIDTH along y and
  DEPTH along x unless a comparison says otherwise (the FIELD's against the boundary; an opening in an upright plane
  is as wide as it runs across), HEIGHT, TOP_ABOVE and BOTTOM_ABOVE the carpet, HORIZONTAL_DISTANCE and
  CENTER_DISTANCE to the nearest item of the reference on the side its Copy names, DISTANCE between points; each
  setting of a moving structure on its own. Every other Dimension of a field thing or zone is listed under
  `skipped` with the reason (a DIAMETER, a reference with no item, an unbounded top). Within the drawings' tolerance (a comparison's), else 25.4 mm, an
  assumption with no source. Beyond it, the difference is listed in `nominal_differences` with both values and the
  reason "the manual calls its dimensions nominal and defers to the official drawings", or `geometry` fails; a
  listing that matches nothing fails too. The Dimension keeps the manual's nominal value (`field.things` answers
  it as stated), the geometry the drawn one; no Dispute is written. Robot rules keep text over graphics.
- **Orientation**: the items of the `landmarks` agree with them within 25.4 mm and 2 deg, and the geometry after a
  half turn about the field centre (`half_turn`: what a transform swapping the alliances gives; the CAD map refuses
  mirrors) does not, or the reference cannot catch it and `geometry` says so.
- **Answers**: `field.geometry` is `{"units", "cad", "boundary", "items"}` (`cad`: the CAD file's `url`, `file`
  and `sha256`), each item `{"of", "stated", "alliance", "copy", "kind"}` plus its `pieces` (or `configurations`:
  name to pieces), `at`, `heading` and `pitch`, or `outline` and `through`. `of` is the row's reference (term,
  group, `part_of` and `copies`), never its id; `stated` is the sizes the season states of that row (measure, band,
  reference), which tells two unnamed parts of one whole apart by what the manual says of each, where no term or
  role does. CAD parts, cited sources and notes are in the trace. A season with no field files answers
  `{"not_stated": "no field geometry for this season yet"}`; one whose files cannot be read, or whose items name a
  row it lacks, answers not stated with the reason, so the rest of the answers and `check` still run, and
  `geometry` refuses it. The expected answers (`answers.json`) are written from the manual and hold no geometry, so their
  comparison leaves `field.geometry` out.

## The referee

A match engine reports what physically happened; `game_model`'s referee (referee.py) decides the rules from it, as the
match runs, and writes the match log `score` pays. The engine names no rule or award, and an achievement only to
assert a state with no typed condition.

- **Snapshots** (`explain Snapshot`, referee_types.py): one per tick, a JSON object. Things are named by the season's
  ids, alliance and copy in the geometry's words (`thing.goal-mouth blue 1`), robots and pieces by the engine's ids.
  COMPUTED fields cover time, the robot's alliance and slot, each part's plan footprint, world height band and
  upright height, and a piece's kind, centre and holder. ASSERTED fields include CONTACT and SUPPORT with the
  touching parts and location, the body bearing a piece, field events at a geometry key, settings of moving field
  things and states with no typed condition. The field system or officials decide those states by id, holder,
  time and count. See `explain StateFact`. These assertions can represent a field decision or an officials' call.
  The referee refuses assertions for inspection or typed conditions, later than their snapshot, for both alliances
  when the state has one holder, or at other times for a state decided at a fixed moment. An asserted state is held
  by the holders named by its assertions. The first snapshot gives every robot and piece. A later snapshot may
  give only the bodies whose values changed and carry forward the others. A piece given as null leaves the field.
  A robot touches only what it lists, the carpet included.
  An unknown key, a misspelt field, a key naming no Thing or Zone, an event piece not on the field: refused, naming
  the place (`RefereeInputError`). A field event must name an actual copy and belong to the appropriate alliance.
  Its time must be after the previous snapshot and at or before the current snapshot.
- **Robot height** uses `PartPlace.upright_height_m` for the role named by a `HEIGHT` limit. Measure along the
  robot's upright axis with its current joint positions and extensions, as if resting normally on a flat floor.
  Leaving this measurement out makes the height test undecided. Report the actual field footprint and height
  band independently. The world band still supplies the carpet-relative `TOP_ABOVE` and `BOTTOM_ABOVE` limits
  and zone tests.
- **A piece passage** (`explain PiecePassage`) needs a forward entry and a later forward detector crossing of the
  same piece within one assembly copy. Report the entry as a `FieldEvent` with `direction: "FORWARD"`. On the
  detector event give the same direction and `entry: {"key": ..., "at": ...}`, with the actual entry geometry key
  and time. The entry can be in an earlier snapshot. Report an exit through the entry as `direction: "REVERSE"`.
  When an entry and a detector share a part hierarchy, the more specific declared place assigns the crossing's
  role in that assembly. Only the most recent entry for that piece in an existing assembly copy is eligible. An
  exit, removal or robot custody closes the physical attempt. A detector report can use that entry once for its achievement or
  competing awards. Independent detectors may still report other achievements for the same passage. The same
  piece can enter again at a new time. Leave direction or linkage absent when evidence is missing. The referee
  lists the missing witness and leaves the score open.
  The detector instant decides the rules and credit period. When authored awards compete for a passage,
  one active-period award takes priority over grace. The latest ending grace takes priority among grace periods.
  Equal priority or unresolved eligibility for a leading award leaves the result undecided. Other achievements are
  evaluated as usual.
- **When to send a snapshot** (Decision 8 of the referee spec: report by events). An engine steps at its own rate
  but sends a snapshot only at a moment something the rules can see changes:
  - a field event (a piece through an opening, a scoring), at its moment;
  - a robot part's footprint crossing the edge of a zone some test reads for that part role (an InZone of a robot,
    alliance or element state, an event's condition, a Limit's or Requirement's condition or demand), or a piece's
    centre crossing a zone a piece state tests or a touch names;
  - a touch or support starting or ending, a piece's holder or bearer changing, a piece leaving the field, an
    asserted state (a field-system state or an officials' call) changing;
  - a part's upright height crossing a `HEIGHT` limit or becoming known or unknown, or its world height band
    crossing a `TOP_ABOVE` or `BOTTOM_ABOVE` limit or the band of a zone a test reads;
  - a fixed moment from `Match.observation_schedule()`.

  Call `match.observation_schedule()` after `Referee.begin()` and before sending snapshots. It gives `times`, the
  sorted list of unique fixed snapshot times in seconds, and `horizon`, the last of those times. Use the union of
  these times and the rule-visible changes above, including times that fall between the engine's regular ticks.
  Each item in `readings` gives the `reading` name (or `None` without an open dispute) and its `match_end` from
  `Game.match_end`. The observation horizon may extend past the game clock. Robot control still follows the game's
  phases and rules.

  The schedule covers the readings worked by the match. It includes the clock and period boundaries, fixed state
  decisions (`Observed.decided_at`), and assessments at the selected match level. For a `CheckedAt` award it includes
  `at` and any `reached_by`. For `CountedUntil` it includes `until` and each credit period's grace deadline, using the
  same grace calculation as event credit. It keeps all period boundaries and fixed decisions, including ones that
  only matter for some event kinds or later facts. Event-kind filters on rules use those same boundaries. A typed
  award assessment can appear even when `score` can pay it from the completed log alone.

  An observed one-alliance state can use `CreditLead` to count accepted credits for its named achievement
  and period. Credits at times before `decided_at` count even when they arrive in the same snapshot as the
  decision. At equality the match uses the draw reported in `Snapshot.tie_breaks` by that instant. If the
  draw is absent, the lead is unknown. The running match reports the decision and its counts in
  `credit_leads`. A caller cannot assert the computed state directly.

  `Match.active_credit_windows(state_id)` returns the active intervals of awards in the same scoring family,
  including achievement time restrictions. The response includes the known alliance eligibility for a direct
  lead condition. An interval excludes grace. Credit for a physical passage still depends on that passage's
  detector time and the applicable award conditions.

  A simulation reporting people gives `Snapshot.people` in the opening snapshot with a stable id, native role, and applicable
  alliance and team slot. A piece reports its current `person_custody` instead of a robot `holder` during a person's
  handling. Report the end of custody when the person releases it. A `FieldEvent.person` connects a later observed
  passage to that registered participant and is preserved in the referee receipt.

  `Observed.person_custody` can describe a piece held by a person or immediately transferred by that person. A
  native measured COUNT per person evaluates each roster member separately, honors the authored piece-state
  exclusions, and names the actual person in a violation. When the opening roster is absent, the count is undecided.
  Assess the route separately from a crossing's provenance and a person's custody.

  A completed `Snapshot.deliveries` observation links the registered participant, piece, and measured release
  to ordered field crossings already reported on the same match stream. Supply a fresh position for the piece
  at arrival. The referee tests the native allow-list against role, piece kind, ownership, release and crossing
  windows, source and destination volumes, and the placed opening and its direction. It timestamps the verdict
  at the final crossing and costs a determined violation once for the responsible alliance. A linked crossing
  without a completed delivery remains unresolved. A waypoint that lacks supported opening geometry also remains
  unresolved. A physical trial supplies the wider context, including piece clearance and observed contact.

  A `CheckedAt.rest_from` time starts a post-match rest window. The schedule adds this fixed boundary and lists
  each applicable window under its reading's `rest_checks`. Send the unique roster ids observed at rest as
  `Snapshot.resting_robots` at their observation time. The first snapshot that reports the whole roster at rest
  in the window checks the award after applying that snapshot's state changes. Incomplete observations leave the
  award pending through the deadline. A stream that ends before either check leaves the award undecided. The
  result's `rest_checks` records each completed check and its basis. Piece events and other awards still follow
  their own observation times.

  A snapshot gives only the bodies whose rule-visible facts changed (with their facts then); every other body is held
  as last given, its footprint perhaps stale but in the same zones. In a season with a Pause whose mover is a robot,
  a robot's movement is rule-visible, so it is given whenever it moves. Everything else is held (sparse snapshots),
  so the result is what a dense stream gives: the same log, score, credits and field events. Only timing that is the stream's own differs: a MATCH_START violation ends at the next
  snapshot, a DURATION or OCCURRENCES Limit on a state is found at the next snapshot after it is broken, and the tests
  not decided count snapshots, not seconds. A dense stream with the same fixed instants serves as a cross-check.
  `tests/game_model/referee_events.py` applies the event-reporting rule to an engine's ticks. Within one match the
  referee keeps piece-state counts (per robot, alliance and copy, with position, contact or support binding the piece
  to a copy as required by the condition) and each state's and rule's answers for a holder
  while no body they read is given or touched again (referee_running); `Referee(..., running=False)` works all of it
  out at every snapshot, and `test_referee_running` holds the two to the same bytes.
- **What it decides, tick by tick** (referee_states.py, referee_facts.py): every observed STATE of every robot,
  alliance and field element, in the order the states read each other, by the semantics `timeline` follows (its
  `_step`, `_expired` and `_end`: begun_by, Pause with its mover, ended_by, TIME_BETWEEN), plus a DURATION Dimension of
  the state ending it after its unpaused length, an OCCURRENCES Dimension (reference the state) ending it at the
  count-th event, GRACE after an end (after the end its reference names), `when`, `ever_in` and `decided_at`.
  Conditions: InZone from the footprint (a piece is its centre point) and the zone's geometry pieces, by area (an
  overlap under 1e-9 m2 is none; heights only when the zone has a stated top or a raised piece); Touches from the
  asserted touches, `via` as a chain, `excludes`, `within` from where the touch is, SOME from a SUPPORT touch and ALL
  from every SUPPORT touch; InState from the states held (grace only in an Observed's own conditions); Measured COUNT
  of robots, pieces or field-element copies in a state per robot or alliance, of pieces a robot holds, per copy of a
  Thing (referee_counts.py: each copy of the Thing, a group by its members' copies, counted on its own; the items on
  it are the element copies part of it, the robots and pieces touching or resting on it, a robot also through
  partners; each item counted once; WHOLE holds per copy in bounds, SETS per set, RUNS per run of adjacent copies,
  numbered by copy along the copy that is directly their whole), of the `within` zone copies a piece's contact is
  made in, and DURATION of a state's current occurrence (0 s out of one); AnyOf. A state naming others in it (ThisState) is the largest set of robots each meeting it with the
  others. A robot moved when its ROBOT footprint changed (a Pause's mover). A GROUPING of field things or zones is
  matched through its members (and theirs), each through what is part of it. A part's footprint and touching part
  are its role's: its own, else the first whole it is part of that lists one (the robot's kind lists none, and a
  whole less some parts has none). A state with no typed condition holds as last asserted, marked asserted, in the
  season's time: from its `decided_at` however early it was asserted (the season's moment, not the engine's, says
  when the field decides), and only in its `when`. A credit resting on an officials' call is marked so
  (`officials_call`), apart from the field system's. A state counted per copy credits one log line per copy (its
  copy for a ceiling in each copy, its count for SETS or an Award per item, its copies for RUNS); an asserted count
  credits that many occurrences.
- **Scorings** (referee_credit.py): a field event is an EVENT achievement when its key is, or is part of, a place
  the achievement involves, its piece is of a kind (or in a piece state) it involves, the copies fit one alliance
  (both fitting: the event's robot decides), its `when` holds and its conditions hold at that moment (graces counted
  from the event's own time). It is credited to the narrowest credit period of its Awards holding its moment; else
  to one that ended within its Award's grace (CountedUntil.until less its last period's end, after each period); else
  not at all (no Award pays it then: the event is listed as credited nothing). An achievement no Award pays at this
  level goes to the phase holding the moment. A state is credited at its Award's
  check (CheckedAt.at, from the states as they were before the first snapshot after it, or at the end of the stream),
  if reached by `reached_by`, to its credit period (REACHED: the one it began in), or at any moment (any_moment). The
  log also lists each occurrence of a state a credited achievement needs (InState True) and of a state a threshold
  counts, under the period it began in.
- **Violations** (referee_rules.py): each Limit and Requirement officials or the field system judge, in a period or
  match stage (MATCH_START: the first snapshot), with its events and conditions, robot by robot. A Limit's value is a
  part's HEIGHT, TOP_ABOVE or BOTTOM_ABOVE the carpet from its band, a COUNT of pieces held or in a piece state, or a
  robot state's OCCURRENCES in its `when` or DURATION; a Requirement's typed demands (places, contacts, states) hold
  (MUST_NOT) or fail (MUST). A violation runs from the tick it breaks to the tick it is met or no longer applies; its
  cost is `cost` at its moment, with its length and items and no trigger officials judge, and its Sanctions to the
  violating robot or alliance go into the log. Deem, Cancel and Waive stay in the cost's lines, not applied.
- **Not decided, and listed** (`explain Undecided`): a test whose facts the snapshots lack (a footprint, a height
  band, which part touched, where a touch is, a geometry item, a setting), a state between two robots
  (OTHER_ROBOT), a person's or part's state, a piece state with a history, a count in groups with no Thing in `per`,
  a copy whose place along its whole is not numbered (a run), a copy of a Thing of several copies whose part it is
  not told,
  a measure not above, a rule a person breaks, and a state with no typed condition, never asserted, when something
  reads or pays it.
  Each names the test, the holder, the fact (`timeline`'s names) and the missing fact, with its first and last moment.
  **Not decided, not listed:** Requirements officials judge (no demand, a Causes, an allow-list) and rules robot
  inspectors judge (`robot`'s, from claims).
- **Outputs** (`Match.end`, one entry per reading of an open dispute, each worked in step): the match log, its
  `score` document, the credits (asserted or not), the state timeline, the violations with their costs, the tests not
  decided, and every field event with what it was credited as (an event paid nothing says so).
  A credit from a fixed assessment names the time that gave it in `checks`, separate from its credited period.
- **Runtimes**: `Referee(season, geometry)` holds the season, its geometry (by default the season's own) and the
  readings of its open disputes, built at the first match and kept; `begin(level, events)` gives a Match; `step(snapshot)`
  returns that tick's state changes and violations, which the engine applies from its next tick; `end()` the result;
  `run(snapshots)` the one-call form; `run_matches` many. `referee SEASON MATCHES.jsonl [--json] [--field DIR]`: one
  match per line, `{"level", "events", "snapshots"}`, in one process; status 3 when any is an error line.
  Python callers can use `begin_rehearsal(alliance, slot, level, events)` or `run_rehearsal(snapshots, alliance, slot, level, events)`.
  Give one robot in the selected alliance slot in the opening snapshot. Its id, alliance and slot stay fixed.
  The result's `rehearsal` entry names the slot, its observed robot id and the official roster size.
  The other entry points still require the full match roster.

## Tools

Write: `example`, `snapshot`, `quotes` and `table` (one reader of `manual/manual.md`: pages from its markers, markup removed,
table rows with their page, `<br>` entries and merged cells filled; the statement check reads the same text),
`check` (25 checks, each with a test and a control; 2 notes: empty holders, unkept rows), `todo --manual`,
`meanings`; the method is a skill beside the package (`skills/`: statement ledger, its check, a kit),
never the format's authority. Read: `guide`, `patterns` (322), `types`, `explain`, `list`, `find`, `show`, `trace`, `applies`, `answers`,
`seasons`, `geometry`.
Calculate: `referee` (decides matches from snapshots), `score`, `robot` (PASS/FAIL with margin, CANNOT_TELL, DOES_NOT_APPLY, NEEDS_JUDGMENT, INCOMPLETE; copy
by copy; by event), `cost`, `timeline` (one timed state through a worked case: the caller says which facts hold
and who moved; the rows count).

## What I am unsure of

- **Relations stay in words** unless the manual names positions or settings; **a Store's order is not checked**;
  **the same copy reaches one holder deep** (a load on a controller on a circuit needs a holder for the
  pair); claims must name copies, or tied rules stay CANNOT_TELL where worst cases would fail.
- **CostOnRules lists are the writer's**: a rule added later must join "every build rule", and nothing checks
  it; "any rule" (empty) includes the rule that states it, so its own card shows twice in `cost`.
- **`Causes` does not say how**; **`applies` draws lines by judgment** (a size rule binds parts, play rules
  do not); **which case of an AnyOf held** is not logged (the state is); **how many copies a robot touches**
  is a COUNT of its contact state (one per copy touched, and per copy of a `within` zone), a meaning nothing
  calculates; **`Observed.when`** must never repeat an Award's credit periods (nothing checks it).
- **`via` over-includes** (a chain of any length); **robot checks ignore InZone and InState conditions**; `score`
  reads states from the log by presence, not timing (durations, counts within a state, graces are only typed).
- **A part state relates parts in its words**; **a piece state reads its Copies from whichever row uses it**;
  **`each_beyond` reads one COUNT**; **one OtherCredit kind per season**; EventKinds sorted by level and place;
  `limit-shadowed` trusts differing costs; two authors agreeing on FEATUREs, unnamed states and table rows is reading.
- **Reading a state from the other side flips every side inside it**, "that robot" too (then an opponent
  robot); a piece state naming the robot bare, used by an alliance's row, has no "that robot" (unchecked).
  A table with no entry for every kind puts `only` on the Limit's own bounds too. Scope by what a rule governs is a judgment at the edges (who built the robot: in).
- **A disqualification's effect is a word's meaning** (in a playoff the alliance loses; when both are, only the
  first, named by the log): a season that differs needs a new word; carried-in cards are the log's to list.
- **An item is of an allow-list's kind only by being listed**: `applies` binds a named Thing to the list when it
  is the kind, on the list, or part of the kind; a Thing for an unlisted item of that kind is not linked to it
  (nothing says "is a kind of"). **ThisState is a fixed point nothing calculates** (officials decide who
  qualifies). **`decided_at` is one moment**: "left the zone it started in" needs a state per zone copy.
- **Time inside states is followed for one state at a time** (`timeline`, from facts the caller judges); `score`
  still reads states from the log by presence. Which time a pause's end names (ends_after or ends_after_held)
  is the writer's reading of the words; a "mover" is the caller's call per step. Dead-at-check sees only
  Awards' CheckedAt moments. **Support is judged like contact**: nothing works out who bears whose weight.
- **The pairing in a state between two robots is a reading rule, not a calculation**: nothing simulates
  positions, so "toward the same robot" is a printed meaning; a state between two robots used in two others is
  read toward each one's robot. **Disputed readings are worked from the same log**: a log lists states by
  presence, so a reading that changes a state's definition gives the same numbers unless the log is written
  under it (`score` says so). **`quotes` reads the converter's format** (a bold key starting a paragraph, a
  heading ending it, page markers for pages): a rule whose key is not printed that way is missed, and
  `todo --manual` cannot list it either. **A whole less some parts placed by a Dimension** is left to the design
  by `applies` (which parts sit outside the frame is a claim, not a row).
- **ADD or REPLACE, and JUDGED or CONTACT, are the writer's reading of one word**: the checks compare rows with
  that reading, never with the verb. **A state declared once** is the log's to list. **Notes** (empty holder,
  unkept rows) never fail a season: ten earlier seasons that loaded clean carry them.
- **A zone's heights are written twice by design** (its `top`, and the two Limits `robot` checks; never also a
  Dimension: `check` repeated-height); a merged cell over bands writes its value once per band, as printed.
- **The needed facts are the answers' selectors and the rows every manual states, not every fact the answers
  give**: the field's depth and width, each piece's size, total and mass, where a robot starts, the game's name and
  the manual's edition are needed (a size whose band is Blank.NOT_STATED is the explicit "not stated"; a piece's mass
  the manual never gives is a NotStated row naming the piece, with its reason); a window, a route or a store the
  season leaves out is not. Terms are needed on every row the answers name (awards, the achievements they pay, pieces,
  zones, field things, role-bearing parts, and whatever else an answer names: `check` builds the document to find
  them), not on rows no answer names; so a season `check` passes answers nothing "missing". A selector matches by `when` meeting its
  stage, so a Limit with conditions (only in a zone) answers it too; the answers say the conditions.
- **An unpaid line is noted, not refused**: a period no award pays may be an intended zero (a target that is off in
  that period), so `score` says so and pays 0. **A dispute or gap on a state** a paid achievement names withholds that
  award's totals in the bare call; the readings settle it.
- **Field geometry is compared where it has a meaning, and only there**: a WIDTH is along y and a DEPTH along x
  unless a comparison names the other axis, so a structure turned on the field needs one; a distance is to the
  nearest copy of the reference; a whole with more than one copy per owner is not measured on its parts (their
  copies cannot be matched to its own), and a DIAMETER, LENGTH, THICKNESS or GAP is never compared: `geometry`
  lists each such Dimension. A piece number in a comparison counts in the record's order, so a re-extraction that
  reorders pieces needs the comparison checked again (a missing piece fails). A shape's place, for a Location
  or a landmark, is the middle of its box over every setting. The orientation check trusts that each landmark's item
  is keyed by what the CAD names it, not by where it stands (a map that picks copies by place would follow a half
  turn).
- **The referee reads what is typed, and the engine's claims as given**: a support is asserted, never worked out; a
  state with no typed condition (a driver's button, a judged state) waits for its judge, or, when the field system
  or officials decide it, for the engine's assertion (nothing checks that it is asserted as they would); a part
  with no role of its own takes its whole's footprint, a superset of its own; a robot listing no touch
  touches nothing, not even the carpet; a zone's pieces are taken not to overlap; a contact state counted per copy
  touched is counted once per robot; a field event credits every event achievement it fits, so two awards of one
  scoring written as two achievements are both paid, as the rows say.
- **A ceiling in each copy is read per achievement**: once one award of an achievement is under such a ceiling,
  every log line of that achievement names its copy, even in a period that award does not pay.
