// The referee's speed, end to end (criterion 8): a Node engine refereeing whole matches reported by events
// (Decision 8: a snapshot at each moment the rules can see a change) through the JavaScript wrapper, with the cold
// start apart. Measured: an invented full match (160 s, six robots, 100 pieces) and every committed season stream
// (seasons/*/referee/*.jsonl). The same invented match sent densely at 20 Hz is timed once, for information.
//
//   node bench/speed.mjs --out DIR [--runs 7] [--wheel FILE] [--no-dense] [--dispute] [--field-lab-ms 2060]
//
// DIR (outside the checkout) receives the wheel, the invented season, its field, the matches and speed.json. The
// invented matches come from tests/game_model/referee_bench.py (CPython, KERNEL_PYTHON, default `python`), which also
// times them in CPython in-process; js/referee/test/cpython.py times the streams. Each run steps every snapshot as an
// object and takes endText; the invented match's first result must be CPython's bytes. The budget (Decision 8): a
// committed season stream's median 250 ms or less per match through the wrapper and the invented match's median
// 4500 ms or less. The historical Field Lab time for a 160 s match is a separate comparison (--field-lab-ms, 2060).
import { mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { join, relative, resolve } from "node:path";
import { loadGameModel } from "../referee.mjs";
import { REPO, buildWheel, committedStreams, python } from "../test/kernel.mjs";

const option = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const flag = (name) => process.argv.includes(`--${name}`);
const OUT = resolve(option("out", ""));
if (!option("out") || !relative(REPO, OUT).startsWith("..")) throw new Error("give --out DIR, outside the checkout");
const RUNS = Number(option("runs", 7)), TARGET_MS = 250, INVENTED_TARGET_MS = 4500;
const FIELD_LAB_MS = Number(option("field-lab-ms", 2060));
const BENCH = join("tests", "game_model", "referee_bench.py");
const HELPER = join("js", "referee", "test", "cpython.py");
const extra = flag("dispute") ? ["--dispute"] : [];
const round = (x) => Math.round(x * 10) / 10;
const median = (xs) => {
  const s = [...xs].sort((a, b) => a - b), m = s.length >> 1;
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};
const p90 = (xs) => [...xs].sort((a, b) => a - b)[Math.max(0, Math.ceil(0.9 * xs.length) - 1)];
const lines = (file) => readFileSync(file, "utf8").split(/\r?\n/).filter((x) => x.trim()).map((x) => JSON.parse(x));

function run(args, what) {
  const r = python(args);
  if (r.status !== 0) throw new Error(`${what} exited ${r.status}:\n${r.stderr}`);
  return JSON.parse(r.stdout);
}

function fieldOf(folder) {
  return existsSync(folder) ? Object.fromEntries(["extracted", "authored"]
    .map((n) => [n, readFileSync(join(folder, `${n}.json`), "utf8")])) : undefined;
}

/** Each run referees every match of `matches` in turn; the times of whole runs, and the first run's end texts. */
function timed(ref, matches, runs) {
  const times = [];
  let texts = null;
  for (let i = 0; i < runs; i++) {
    const t0 = performance.now(), out = [];
    for (const m of matches) {
      const match = ref.begin({ level: m.level ?? "QUALIFICATION", events: m.events ?? [] });
      for (const snapshot of m.snapshots) match.step(snapshot);
      out.push(match.endText());
    }
    times.push(performance.now() - t0);
    texts ??= out;
  }
  return { times, texts };
}

const stats = (times) => ({ median_ms: round(median(times)), p90_ms: round(p90(times)), times_ms: times.map(round) });

mkdirSync(OUT, { recursive: true });
const wheel = option("wheel") ?? buildWheel(join(OUT, "wheel"));
const invented = join(OUT, "events");
const made = run([BENCH, "write", invented, ...extra], "the invented match");
const t0 = performance.now();
const gm = await loadGameModel({ wheel });
const ref = gm.referee({ snapshot: readFileSync(join(invented, "snapshot.json"), "utf8"), field: fieldOf(join(invented, "field")) });
const cold = { ...gm.timings, season_ms: ref.timings.season_ms, total_ms: performance.now() - t0 };

const match = lines(join(invented, "match.jsonl"));
const node = timed(ref, match, RUNS);
const same = node.texts[0] === readFileSync(join(invented, "expected.json"), "utf8");
const cpython = run([BENCH, "time", "--runs", String(RUNS), ...extra], "the CPython timing");
const report = {
  target_ms: TARGET_MS, invented_budget_ms: INVENTED_TARGET_MS, field_lab_comparison_ms: FIELD_LAB_MS,
  cold_start: Object.fromEntries(Object.entries(cold).map(([k, v]) => [k, round(v)])),
  invented: { season: "invented benchmark season" + (flag("dispute") ? ", one dispute" : ""), snapshots: made.snapshots,
    readings: ref.readings, node: stats(node.times), cpython, result_is_cpythons_bytes: same },
  streams: [],
};

for (const { season, file } of committedStreams()) {
  const folder = join(REPO, "seasons", season);
  const sref = gm.referee({ snapshot: readFileSync(join(folder, "snapshot.json"), "utf8"), field: fieldOf(join(folder, "field")) });
  const matches = lines(file);
  const timesNode = timed(sref, matches, RUNS).times;
  const py = run([HELPER, "time", join(folder, "snapshot.json"), existsSync(join(folder, "field")) ? join(folder, "field") : "-",
    file, String(RUNS)], `CPython on ${relative(REPO, file)}`);
  report.streams.push({ stream: relative(join(REPO, "seasons"), file).split("\\").join("/"), matches: matches.length,
    snapshots: matches.reduce((n, m) => n + m.snapshots.length, 0), season_ms: round(sref.timings.season_ms),
    node: stats(timesNode), cpython_median_ms_per_match: py.median_ms });
}

if (!flag("no-dense")) {
  const dense = join(OUT, "dense");
  const madeDense = run([BENCH, "write", dense, "--dense", ...extra], "the dense match");
  const once = timed(ref, lines(join(dense, "match.jsonl")), 1).times;
  const py = run([BENCH, "time", "--dense", "--runs", "1", ...extra], "the dense CPython timing");
  report.dense_for_information = { snapshots: madeDense.snapshots, node_ms: round(once[0]), cpython_ms: py.median_ms };
}
gm.close();

writeFileSync(join(OUT, "speed.json"), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));
const verdict = (ms, budget = TARGET_MS) => `${ms <= budget ? "meets" : "misses"} ${budget} ms`;
console.log(`Invented match by events (${made.snapshots} snapshots): Node median ${report.invented.node.median_ms} ms, ` +
  `90th percentile ${report.invented.node.p90_ms} ms (${verdict(report.invented.node.median_ms, INVENTED_TARGET_MS)}). ` +
  `Field Lab comparison ${FIELD_LAB_MS} ms for a 160 s match. ` +
  `CPython median ${cpython.median_ms} ms. Cold start ${report.cold_start.ready_ms} ms ready + ` +
  `${report.cold_start.season_ms} ms season.`);
for (const s of report.streams) {
  console.log(`${s.stream} (${s.matches} match, ${s.snapshots} snapshots): Node median ${s.node.median_ms} ms, ` +
    `90th percentile ${s.node.p90_ms} ms (${verdict(s.node.median_ms / s.matches)} per match).`);
}
if (report.dense_for_information) {
  console.log(`For information, the invented match at 20 Hz (${report.dense_for_information.snapshots} snapshots): ` +
    `Node ${report.dense_for_information.node_ms} ms, CPython ${report.dense_for_information.cpython_ms} ms.`);
}
if (!same) { console.error("the wrapper's result is not CPython's bytes"); process.exitCode = 1; }
