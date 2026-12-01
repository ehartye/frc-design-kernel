# Start here

This folder holds `game_model`, a typed-records data model for the rules of one robotics-competition game
season. It needs Python 3.14 and nothing else. From the repository root (or anywhere, once the library is
installed), run:

    python -m game_model guide

The guide explains the model, says where each kind of rule goes ("WHERE A RULE GOES") and names every command.
To describe a whole manual, follow `skills/season-rules-breakdown/SKILL.md` (passes, probe, statements, checks):

1. `python -m game_model example > my_season.py` gives a complete invented season to copy.
2. `python -m game_model patterns WORD` maps a manual's phrasing ("nominal", "If", "considered",
   "unless", "either", "except", "table", "pauses", "adjacent") to its place; `patterns` alone lists them all.
3. `python -m game_model explain NAME` prints any type, field (`Limit.basis`), word list or quantity, with unit.
4. `python -m game_model check my_season.py` after every few rows; answer each note it prints. `explain Need`
   lists what `check` asks every season for: part roles, terms, NotStated rows and the rows every manual states.
5. `python -m game_model quotes manual/manual.md --out season/quotes.json` gives every numbered rule's words and
   page; `table manual/manual.md "Table N-M"` a table's rows (page, entries, merged cells filled, exact quote).
   Loop over both; never write a reader of your own.
6. `python -m game_model timeline my_season.py STATE CASE.json` counts a timed state (a pin) through a case you
   worked from the manual; `score`, `cost` and `robot` answer the other hand-worked questions. Answers must match.
7. `python -m game_model answers my_season.py` shows what design tools will read (`--json` for the document);
   each "missing" entry is a fact the season neither states nor says, in a NotStated row, that the manual leaves
   out. `snapshot my_season.py --out seasons/NAME/snapshot.json` writes the season's data (refused unless `check`
   passes); committed, it ships with the kernel and every command reads it with `--season NAME`.

Read only `manual/manual.md` (the skill's Pass 0 converts a PDF): a page is its `<!-- page N -->` marker,
`~~words~~` are deleted, a `> **Box**` is the box beside a rule, a figure an image (open it). Judge scope by what
a rule governs, not its section: what the robot is, in; what teams do with it at an event, out (`explain
Coverage`). Notes beside a rule are official. A label never narrows a rule ("LABELS: ONE TEST"). Whose copy is a
Copy ("WHOSE COPY"). DEMANDS: a MUST_NOT's demands are ENOUGH to break it; an act only officials tell apart
("grab", "grasp", "strike") has no demand, the contact it needs in `conditions` (`patterns grab`; statement
`demand` JUDGED). JOINS: "A, or B" of different kinds is ONE AnyOf in the conditions, never a state per case nor
only what the cases share; "if A and B" in a cost is ONE AllOf in applies_if (`patterns any of`, `and again`).
WEIGHT: "supported by", "resting on" is Touches.support SOME, "fully" ALL, "suspended from" HANGING, never
contact; the obeying robot holding up another is Touches(robot=OTHER_ROBOT, things=(ACTOR,)). TIME: a state's
time is `when`, `decided_at` or `ever_in`; a count begun by a pin that then runs has the contact in `begun_by`;
a pause with its own resumption or end is a Pause (`patterns pauses`); a grace after only one of a state's ends
names that end's Dimension as its reference (`patterns which end`). "At most one per slot": the slot's state.
Sources the order of authority cannot settle: a Dispute UNRESOLVED, the other reading typed. Cards: AddsUp.
Forms easy to miss: in a state between two robots (a pin), "each other", "either robot" are Tested.OTHER_ROBOT;
"a pinned robot" InState of Copy(pin, OPPONENT); "another robot that itself qualifies" ThisState; "ends for good
if ..." `ended_by`; "only motor kinds M1 and M2" names its kind in `among`; "plus"/"and" in a cost ADD; "2 points
per robot past the first" each_beyond; "3 adjacent ... make one" groups RUNS; a number on the robot a ROBOT_PART;
"only via its bumpers" a Thing with `leaves_out`. A number twice: look again. A Gap is rare.
