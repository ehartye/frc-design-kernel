// The wrapper in Node gives CPython's bytes: the same matches through the JavaScript wrapper (begin, step, end over
// Pyodide) and through CPython (`python -m game_model referee ... --json`, and the Python stepwise API) give
// byte-identical outputs. Each test names the failure it catches and has a control.
import { after, before, test } from "node:test";
import assert from "node:assert/strict";
import { copyFileSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, join } from "node:path";
import { loadGameModel, RefereeError } from "../referee.mjs";
import { batch, buildWheel, committedStreams, firstDifference, matchLines, observations, python, seasonFiles, steps, writeInvented } from "./kernel.mjs";

let work, kernelWheel, gm;

before(async () => {
  work = mkdtempSync(join(tmpdir(), "referee-js-"));
  kernelWheel = buildWheel(join(work, "wheel"));
  writeInvented(join(work, "invented"));
  const streams = committedStreams();
  const seasonsDir = new URL("../../../seasons", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
  const seasonPacks = Object.fromEntries(
    [...new Set(streams.map((s) => s.season))].map((name) => [
      name,
      seasonFiles({ snapshot: join(seasonsDir, name, "snapshot.json"), field: join(seasonsDir, name, "field") }),
    ]),
  );
  gm = await loadGameModel({ wheel: kernelWheel, seasonPacks });
});

after(() => { gm?.close(); if (work) rmSync(work, { recursive: true, force: true }); });

/** Each match of a .jsonl file through the wrapper, stepwise, its snapshots given as objects (as an engine gives
 * them): the batch command's lines (`{"line": n, ...end}`) and every reply in order (each step, then the end). */
function throughWrapper(ref, file) {
  const lines = [], replies = [];
  for (const [n, text] of matchLines(file)) {
    let end;
    try {
      const m = JSON.parse(text);
      const match = ref.begin({ level: m.level ?? "QUALIFICATION", events: m.events ?? [] });
      for (const snapshot of m.snapshots) replies.push(match.stepText(snapshot));
      end = match.endText();
    } catch (e) {
      if (!(e instanceof RefereeError)) throw e;
      end = `{"error": ${JSON.stringify(`match problem (${e.type}): ${e.message}`)}}`;
    }
    replies.push(end);
    lines.push(`{"line": ${n}, ${end.slice(1)}`);
  }
  return { lines, replies };
}

/** Asserts the wrapper's outputs for a .jsonl file are CPython's, byte for byte; returns them. */
function assertSameBytes(ref, season, file, field, extraEnv) {
  const got = throughWrapper(ref, file);
  assert.equal(firstDifference(batch(season, file, field, extraEnv), got.lines), null, `${file}: batch result`);
  assert.equal(firstDifference(steps(season, file, field, extraEnv), got.replies), null, `${file}: step replies`);
  return got;
}

function invented(name) {
  const folder = join(work, "invented", name);
  return { snapshot: join(folder, "snapshot.json"), field: join(folder, "field"), matches: join(folder, "matches.jsonl") };
}

test("the evaluator wheel has only evaluator code and gives CPython's replies", async () => {
  // Catches a leaking or altered package and a wheel the ordinary wrapper cannot use with supplied inputs.
  // Control: the archive check rejects the ordinary wheel, which carries installed game data.
  const directory = join(work, "evaluator");
  const built = python(["js/referee/build_evaluator.py", "--out", directory]);
  assert.equal(built.status, 0, built.stderr);
  const wheels = readdirSync(directory).filter((name) => name.endsWith(".whl"));
  assert.equal(wheels.length, 1);
  const wheel = join(directory, wheels[0]);
  const inspected = python(["js/referee/test/check_evaluator_wheel.py", wheel, kernelWheel]);
  assert.equal(inspected.status, 0, inspected.stderr);

  const evaluator = await loadGameModel({ wheel });
  try {
    const s = invented("yard");
    assertSameBytes(evaluator.referee(seasonFiles(s)), s.snapshot, s.matches, s.field);
    const passage = invented("passage");
    const checked = assertSameBytes(evaluator.referee(seasonFiles(passage)), passage.snapshot, passage.matches, passage.field);
    // One complete crossing in the active window pays 3. Its detector-only control pays 0.
    assert.deepEqual(checked.lines.map((line) => JSON.parse(line).readings[0].score.alliances.BLUE.match_points.si), [3, 0]);
    assert.throws(() => evaluator.referee({ season: "missing" }), {
      name: "RefereeError", type: "NotInstalled", message: /no season data is installed/,
    });
  } finally {
    evaluator.close();
  }
});

test("the wrapper gives CPython's observation schedule for a post-clock check", () => {
  // Catches a missing, reconstructed or rounded wrapper schedule. Control: losing the off-grid snapshot loses
  // the same five points through the wrapper and through the CPython CLI.
  const s = invented("observations");
  const ref = gm.referee(seasonFiles(s));
  const match = ref.begin();
  const schedule = match.observationSchedule();
  assert.deepEqual(schedule, observations(s.snapshot, s.field));
  const { snapshots } = JSON.parse(matchLines(s.matches)[0][1]);
  const sent = snapshots.filter((snap) => schedule.times.includes(snap.t));
  for (const snap of sent) match.step(snap);
  const result = match.end();
  const points = (result) => result.readings[0].score.alliances.BLUE.match_points.si;
  assert.equal(points(result), 5);
  const file = join(work, "scheduled.jsonl");
  const control = snapshots.filter((snap) => snap.t !== schedule.horizon);
  writeFileSync(file, [sent, control].map((snapshots) => JSON.stringify({ snapshots })).join("\n") + "\n", "utf8");
  const got = assertSameBytes(ref, s.snapshot, file, s.field);
  assert.deepEqual(got.lines.map((line) => points(JSON.parse(line))), [5, 0]);
});

test("invented matches: the wrapper's results and step replies are CPython's bytes", (t) => {
  // Catches the wrapper drifting from CPython: a different Python, a stale or copied game_model, a snapshot changed
  // on its way through JavaScript (an engine's 6 for Python's 6.0), a reply re-encoded in JavaScript, or a match
  // error that reads differently. Matches: zones, carrying, support, sparse, a timed grace, a violation, an
  // undecided test, an error line, and an open dispute's two readings. Control: one altered byte is caught.
  t.diagnostic(`Node cold start: ${JSON.stringify(gm.timings)}`);
  const yard = invented("yard"), disputed = invented("disputed");
  const got = assertSameBytes(gm.referee(seasonFiles(yard)), yard.snapshot, yard.matches,
    yard.field);
  assertSameBytes(gm.referee(seasonFiles(disputed)), disputed.snapshot,
    disputed.matches, disputed.field);
  assert.equal(got.lines.length, 6);
  assert.match(got.lines[5], /"error": "match problem \(RefereeInputError\): snapshot\.robots\.B1\.slott/);
  const altered = [...got.lines];
  const at = altered[2].indexOf('"si": ') + 6;
  altered[2] = altered[2].slice(0, at) + (altered[2][at] === "1" ? "2" : "1") + altered[2].slice(at + 1);
  assert.match(firstDifference(batch(yard.snapshot, yard.matches, yard.field), altered) ?? "", /^line 3, column /);
  // control: the altered output is caught
});

// An invented engine on the yard: B1 lights the blue target by standing on the switch (10-20 s and 30-40 s); B2
// fires an orb at the target at k + 0.5 s for k = 10..49. Holding fire, it fires only while the referee's last
// answer says the target is lit, applying each answer from its next tick.
const SLOTS = { B1: ["BLUE", 1, -0.4, -3.6], B2: ["BLUE", 2, -0.4, 3.2], R1: ["RED", 1, -7.0, 1.0], R2: ["RED", 2, -7.0, -1.0] };

function robot(name, x = SLOTS[name][2], y = SLOTS[name][3]) {
  const plan = [[x, y], [x + 0.8, y], [x + 0.8, y + 0.8], [x, y + 0.8]];
  return { alliance: SLOTS[name][0], slot: SLOTS[name][1], parts: { ROBOT: { plan, band: [0, 0.8] } }, touches: [] };
}

function shooter(ref, holdFire) {
  const match = ref.begin();
  const sent = [];
  let lit = false, fired = 0;
  for (let k = 0; k <= 500; k++) {
    const t = k / 10;
    const robots = Object.fromEntries(Object.keys(SLOTS).map((n) => [n, robot(n)]));
    if ((t >= 10 && t < 20) || (t >= 30 && t < 40)) robots.B1 = robot("B1", 0.6, -2.9);
    const pieces = {}, events = [];
    if (k % 10 === 5 && t >= 10 && t < 50 && (lit || !holdFire)) {
      fired++;
      pieces[`o${k}`] = { kind: "piece.orb", at: [6, -2, 0.1], holder: null };
      events.push({ key: "thing.target-mouth blue 1", piece: `o${k}`, robot: "B2", at: t });
    }
    const snapshot = { t, robots, pieces, events };
    sent.push(snapshot);
    for (const c of match.step(snapshot).readings[0].changes) {
      if (c.state === "ach.lit" && c.holder === "BLUE") lit = c.change === "BEGIN" || c.change === "RESUME";
    }
  }
  const result = match.end();
  const paid = result.readings[0].credits.filter((c) => c.achievement === "ach.lit-shot").reduce((n, c) => n + c.count, 0);
  return { fired, paid, line: JSON.stringify({ level: "QUALIFICATION", events: [], snapshots: sent }) };
}

test("an engine acting on the state changes the wrapper returns gets CPython's answers", () => {
  // Catches step replies that do not reach a JavaScript engine during the match (or arrive late), and a stepwise
  // run whose replies or result differ from CPython's: the holding engine fires 20 shots, all paid, and its
  // recorded match gives CPython's bytes stepwise and in batch. Control: an engine ignoring the replies fires 40,
  // of which the referee pays 20, and its match too gives CPython's bytes.
  const s = invented("yard");
  const ref = gm.referee(seasonFiles(s));
  const held = shooter(ref, true);
  assert.deepEqual([held.fired, held.paid], [20, 20]);
  const ignored = shooter(ref, false);
  assert.deepEqual([ignored.fired, ignored.paid], [40, 20]); // control
  const file = join(work, "engine.jsonl");
  writeFileSync(file, `${held.line}\n${ignored.line}\n`, "utf8");
  assertSameBytes(ref, s.snapshot, file, s.field);
});

test("committed season streams: the wrapper gives CPython's bytes on each", (t) => {
  // Catches the wrapper drifting from CPython on a real season's installed snapshot and field geometry, and a
  // stream committed where the harness does not look. Control: the discovery finds a stream laid out as
  // seasons/NAME/referee/*.jsonl and nothing else.
  const root = join(work, "layout");
  for (const [dir, file] of [["x/referee", "a.jsonl"], ["x/other", "b.jsonl"], ["y/referee", "c.json"]]) {
    mkdirSync(join(root, dir), { recursive: true });
    writeFileSync(join(root, dir, file), "{}\n");
  }
  assert.deepEqual(committedStreams(root).map((s) => [s.season, basename(s.file)]), [["x", "a.jsonl"]]); // control
  const streams = committedStreams();
  t.diagnostic(`${streams.length} committed streams: ${streams.map((s) => `${s.season}/${basename(s.file)}`).join(", ")}`);
  if (!streams.length) return t.skip("no stream is committed under seasons/*/referee/ yet");
  const refs = new Map();
  for (const s of streams) {
    if (!refs.has(s.season)) refs.set(s.season, gm.referee({ season: s.season }));
    assertSameBytes(refs.get(s.season), { name: s.season }, s.file);
  }
});

test("rules-only season (no field folder): seasonFiles and the wrapper match CPython, partial field fails", async () => {
  // Catches seasonFiles or the wrapper crashing with ENOENT when a season has no field/ folder, or silently
  // accepting a corrupt field/ folder missing one of extracted.json or authored.json. Controls: partial field
  // folders fail in seasonFiles (ENOENT) and through loadGameModel seasonPacks (GeometryError).
  const yard = invented("yard");
  const solo = join(work, "rules-only");
  mkdirSync(solo, { recursive: true });
  const snapshot = join(solo, "snapshot.json");
  copyFileSync(yard.snapshot, snapshot);

  const emptyField = join(solo, "empty-field");
  mkdirSync(emptyField, { recursive: true });
  for (const field of [undefined, join(solo, "field"), emptyField]) {
    const files = seasonFiles({ snapshot, field });
    assert.equal("field" in files, false);
  }

  const onlyExtracted = join(solo, "only-extracted");
  mkdirSync(onlyExtracted, { recursive: true });
  writeFileSync(join(onlyExtracted, "extracted.json"), "{}");
  assert.throws(() => seasonFiles({ snapshot, field: onlyExtracted }), { code: "ENOENT" }); // control

  const onlyAuthored = join(solo, "only-authored");
  mkdirSync(onlyAuthored, { recursive: true });
  writeFileSync(join(onlyAuthored, "authored.json"), "{}");
  assert.throws(() => seasonFiles({ snapshot, field: onlyAuthored }), { code: "ENOENT" }); // control

  const files = seasonFiles({ snapshot, field: join(solo, "field") });
  assertSameBytes(gm.referee(files), snapshot, yard.matches);

  const packsRoot = join(work, "packs");
  const packDir = join(packsRoot, "rules_only");
  mkdirSync(packDir, { recursive: true });
  copyFileSync(yard.snapshot, join(packDir, "snapshot.json"));
  const packs = await loadGameModel({
    wheel: kernelWheel,
    seasonPacks: {
      rules_only: files,
      partial_field: { snapshot: files.snapshot, field: { extracted: "{}" } },
    },
  });
  try {
    assertSameBytes(packs.referee({ season: "rules_only" }), { name: "rules_only" }, yard.matches, undefined, {
      FRC_SEASON_PACKS: packsRoot,
    });
    assert.throws(() => packs.referee({ season: "partial_field" }), {
      name: "RefereeError", type: "GeometryError", message: /extracted\.json.*authored\.json/,
    }); // control
  } finally {
    packs.close();
  }
});
