# The referee in JavaScript

One wrapper over [Pyodide](https://pyodide.org) runs `game_model`'s referee, the same Python code, in Node and in a
browser. An engine reports what happened on the field as snapshots; the referee answers each tick's state changes and,
at the end, the match result. Messages and results are the Python API's (`python -m game_model explain Snapshot`).

```js
import { loadGameModel } from "./referee.mjs";

const gm = await loadGameModel({ wheel });          // Pyodide and the kernel's wheel: once per study
const ref = gm.referee({ season: "NAME" });          // an installed season, with its field geometry
const match = ref.begin({ level: "QUALIFICATION" });
const fixed = match.observationSchedule();    // fixed snapshot times and horizon in seconds
const reply = match.step(snapshot);   // this tick's state changes; apply them from the next tick
const result = match.end();           // the match log, its score, credits, timeline, violations, undecided tests
```

- **The wheel** is the kernel's own package, built from the repository: `python -m pip wheel --no-deps . -w DIR`.
  Give its bytes, its URL or, in Node, its path. The wrapper never holds a copy of `game_model`.
- **A season** is an installed one (`gm.seasons()` lists them), or `{ snapshot, field }`: a season snapshot's JSON text
  and its field files `{ extracted, authored }`.
- **Observation schedule.** Before the first snapshot, call `match.observationSchedule()`. It returns the same
  `{ times, horizon, readings }` as Python's `Match.observation_schedule()`. Send snapshots at the sorted, unique
  `times` in seconds across the readings and when rule-visible facts change or field events happen. `horizon` is the
  last fixed snapshot time. Each item in `readings` gives the reading's name and its `match_end` on the game clock.
  An assessment can extend the observation horizon past `match_end`. The game's phases and rules still govern robot
  control.
- **Exact bytes:** `stepText` and `endText` return Python's own JSON text. `endText` is byte for byte the result that
  `python -m game_model referee ... --json` prints for the same match.
- **Problems** raise `RefereeError`, with the Python exception's `type` and message.
- **In a browser,** serve the page from a web server; Pyodide does not load from `file://`. Map `pyodide` to the
  pinned `pyodide.mjs` with an import map, as `web/index.html` does.

## Evaluator wheel for supplied rules

Build from the repository root with Python 3.14.

```sh
python js/referee/build_evaluator.py --out DIR
```

The command writes `game_model_evaluator-<version>-py3-none-any.whl` in `DIR`. The wheel contains the kernel's
`game_model` code, its meanings data and the MIT license. Supply your own rules snapshot and field files as text
in `gm.referee({ snapshot, field: { extracted, authored } })`. Installed season lookup requires the ordinary kernel
wheel. Use the evaluator wheel, wrapper and locked Pyodide version from the same checkout. Record its source
revision with the distributed assets.

## Tests and measurements

- `npm ci`, then `npm test` (KERNEL_PYTHON names a Python 3.14 with the repository's package installed). The test
  builds the wheel from the checkout and runs the same matches through the wrapper and through CPython, comparing
  every reply and result byte for byte. It runs invented matches and every stream committed under
  `seasons/*/referee/*.jsonl`, then checks the evaluator wheel's contents and replies to invented matches.
  CI runs it in the `tests-pyodide` job, apart from the Python suite.
- `npm run budget -- --out DIR` measures the browser budget locally: a cold page load to a ready referee, and match
  times against CPython, in headless Chromium. DIR must be outside the checkout.
- `npm run speed -- --out DIR [--runs 7] [--no-dense] [--field-lab-ms 2060]` measures the referee's speed end to end (criterion 8), from
  Node through this wrapper, on matches reported by events (a snapshot only at a moment the rules can see a change;
  `game_model/DESIGN.md`, "When to send a snapshot"): an invented full match (160 s, six robots, 100 pieces, from
  `tests/game_model/referee_bench.py`) and every committed `seasons/*/referee/*.jsonl` stream. It prints the median
  and 90th percentile. The median budgets are 250 ms for each season stream and 4500 ms for the invented match.
  The historical Field Lab time for a 160 s match defaults to 2060 ms and is reported separately. It prints the
  cold start apart, CPython's in-process times beside the Node times, and
  the invented match at 20 Hz once for information; it checks the invented result is CPython's bytes. DIR must be
  outside the checkout. `python tests/game_model/referee_bench.py time` and `profile` work in CPython alone.
