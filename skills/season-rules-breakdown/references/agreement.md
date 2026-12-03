# Measuring agreement: does a season answer as the manual does?

A season that `check` passes can still give wrong answers. Two careful authors of one manual should write seasons
that answer alike, even when their rows differ. `compare_seasons.py` measures that. It runs a season's outcomes and
compares them, outcome by outcome, with anchors written from the manual, or with a second season.

```
python skills/season-rules-breakdown/references/compare_seasons.py SEASON --anchor DIR [--against SEASON_B] [--json]
```

- **SEASON, SEASON_B:** a season file (`.py`), a snapshot (`.json`), `example`, or the name of an installed season.
- **DIR:** a season folder that holds `answers.json`, and an `agreement/` folder with `claims.json` and
  `logs.json`. Any of the three may be missing, but not all.
- **--against:** also compares SEASON's outcomes with SEASON_B's, on the same claims and logs.
- **Exit status:** 0 when nothing differs, 1 when something does, 2 when an input cannot be read.

Each difference names what was compared (`anchor` or `against`), the outcome (`answers`, `robot`, `score` or
`names`), the design or log it came from, where it is, and both values.

## What is compared

| Outcome | Run | Compared |
|---|---|---|
| answers | `answers` | the whole document, value for value, without `identity`, `field.geometry` and citations (`manual`, `trace`). An amount is compared as an exact fraction in its base unit, so 1.2 m written as 120 cm is the same answer. |
| robot | `robot` on each design's claims | for each needed selector (`explain Need`: starting perimeter, height in play, robot mass, ...), the verdicts of the rules that answer it: status and exact margin. |
| score | `score` on each log | for each alliance, the match points, ranking points and result the anchor gives; a log the season cannot score, or scores incomplete, is a difference. |
| names | finding each name in the season | a name the season lacks, or holds twice. The claim or log line is then left out, so its verdict or total differs too. |

Between two seasons (`--against`), every selector's verdicts and every alliance's totals are compared. A log both
seasons cannot score is not a difference, whichever rows each names as the cause.

## The anchors

Write them from the manual, never from a season's rows. Each expected verdict and each log's totals cite the
manual's page and the lines of `manual/manual.md` (`"manual": [{"page": 12, "lines": "340-352"}]`). Run them on
the landed season first. Trace every miss to its cause: the anchor, the season (a sourced amendment, with its
snapshot regenerated) or this tool.

**claims.json**

```json
{"about": "...", "designs": [
  {"design": "a robot at every bound",
   "claims": [{"subject": "PERIMETER", "measure": "PERIMETER", "value": ["120", "in"], "when": ["MATCH_START"],
               "manual": [...]}],
   "expected": [{"need": "starting perimeter", "verdicts": [{"status": "PASS", "margin": ["0", "in"]}],
                 "manual": [...]}]}]}
```

A claim has the form `robot` reads (`explain Claim`), with names in place of ids. `need` is a selector's words
(`explain Need`). `verdicts` lists one entry for each rule that answers it, in any order. Write the claim's times as
stages: `WHOLE_MATCH` for play (it meets every period, never the start), `MATCH_START`, `INSPECTION`. A claim with no
times holds at all times, the start included. A claim meets a rule only when it is measured the same way
(per, reference, excludes), so write those as the manual states them.

**logs.json**

```json
{"about": "...", "logs": [
  {"case": "...", "manual": [...],
   "log": {"level": "QUALIFICATION", "events": [{"level": "REGIONAL_OR_DISTRICT_EVENT"}], "alliances": [
     {"alliance": "RED", "happened": [{"achievement": "crate in bin", "period": {"start": 0, "end": 20},
                                       "count": 2}],
      "penalties": [{"penalty": "minor", "robot": 2}]},
     {"alliance": "BLUE", "happened": [], "penalties": []}]},
   "expected": {"RED": {"match_points": 24, "ranking_points": 2, "result": "WIN"}, "BLUE": {...}}}]}
```

A log has the form `score` reads (`explain MatchLog`), with names in place of ids. Leave out of `expected` what the
manual does not settle (ranking points in a match that gives none).

## Names

Claims and logs never name a row by id: ids differ between authors.

- **An achievement or a penalty:** its term, as printed (`"on perch"`, `"minor"`). A threshold listed in a log is
  reached, as in any log.
- **A part:** its part role (`"PERIMETER"`, `"BUMPERS"`, `"BATTERY"`), or its term.
- **A whole less some parts:** `{"whole": "ROBOT", "leaves_out": ["BUMPERS"]}`. This is the part that plays what the
  whole plays. A part picked out by place, or one with a role of its own, does not.
- **A part with no term or role:** the whole reference the answers write for it, copied from `answers.json`
  (`{"term": {"not_stated": "..."}, "roles": [], "part_of": [...], "copies": null}`). An unnamed Thing may also
  use a defining numbered rule and Thing kind, for example `{"rule": "X102", "kind": "ROBOT_PART"}`. Use this
  when the rule defines one unnamed Thing of that kind and authors may attach it to different parent rows.
- **A copy:** a role with `:SIDE` (`"PERIMETER:OWN"`), or `"side"` in an object.
- **A period:** its start and end on the match clock, in seconds (`{"start": 20, "end": 120}`).
- **A kind of event:** `{"level": WORD}` (`explain EventLevel`).
- **A deemed occurrence:** `"deemed_by"` is the numbered rule's key, and the tool finds that rule's row that deems
  the achievement.
- **A state an achievement needs but the manual does not name:** it is listed for you, beside the line that needs
  it, because no term-keyed log can name it. A state with a term is never added: list it as the manual does.

## What it cannot see

The tool sees only what an outcome reads. `score` reads the states in a log by presence. Nothing works out whether a
robot or a piece is in a state, so a word in a scoring state's definition reaches no outcome. "Supported by" read as
"touching" is one example. Words that reach the answers are seen: the conditions of a needed limit and the rules
placing a robot at the start. Check every scoring state's contact and support words by reading the statements
(`references/statements.md`). Agreement on outcomes is not agreement on everything.
