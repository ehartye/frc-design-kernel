// The game_model referee in JavaScript: one wrapper over Pyodide, for an engine in Node and a page in the browser.
//
//   const gm = await loadGameModel({ wheel });             // Pyodide and the kernel's own wheel, once per study
//   const ref = gm.referee({ season: "NAME" });             // an installed season, its snapshot and field geometry
//   const ref = gm.referee({ snapshot, field });            // or a season snapshot and its field files, as text
//   const match = ref.begin({ level: "QUALIFICATION" });
//   const fixed = match.observationSchedule();    // fixed snapshot times and horizon in seconds
//   const reply = match.step(snapshot);   // that tick's state changes and violations; apply from the next tick
//   const result = match.end();           // the match log, its score, credits, timeline, violations, undecided tests
//
// Every message and result is the Python API's (`python -m game_model explain Snapshot`): the wrapper passes JSON
// text both ways and never reads a rule. `stepText` and `endText` give Python's own JSON text, byte for byte what
// `python -m game_model referee ... --json` prints for the same match. A problem raises RefereeError, with the
// Python exception's type name and message.
//
// `wheel` is the kernel's wheel (built from the repository with `pip wheel --no-deps`): bytes, a URL, or in Node a
// file path. In a browser, serve the page from a web server (not file://) and map "pyodide" to the pinned
// pyodide.mjs with an import map, or pass `pyodide` (the module's URL) and `indexURL`.

const IN_NODE = typeof process !== "undefined" && Boolean(process.versions?.node) && typeof window === "undefined";
const now = () => performance.now();

// The Python side: it holds each referee (season, geometry and dispute readings, built once) and each match, and
// answers JSON text, or "E" and [type name, message] when the call raised.
const BRIDGE = `
import json
from pathlib import Path
from game_model.geometry import read_geometry
from game_model.installed import load_installed, names
from game_model.referee import Referee
from game_model.snapshots import snapshot_from_text

_referees, _matches = {}, {}


def _answer(work):
    try:
        return json.dumps(work(), ensure_ascii=False)
    except Exception as e:
        return "E" + json.dumps([type(e).__name__, str(e)], ensure_ascii=False)


def _referee(key, name, snapshot, field):
    if name is not None:
        ref = Referee(load_installed(name))
    else:
        ref = Referee(snapshot_from_text(snapshot, "the given snapshot"), read_geometry(Path(field)) if field else None)
    _referees[key] = ref
    return len(ref.built())


def referee(key, name, snapshot, field):
    return _answer(lambda: _referee(key, name, snapshot, field))


def begin(key, ref, level, events):
    return _answer(lambda: _matches.__setitem__(key, _referees[ref].begin(level, tuple(json.loads(events)))))


def observation_schedule(key):
    return _answer(lambda: _matches[key].observation_schedule())


def step(key, text):
    return _answer(lambda: _matches[key].step(json.loads(text)))


def end(key):
    return _answer(lambda: _matches.pop(key).end())


def seasons():
    return _answer(names)
`;

/** A problem the referee reported: `type` is the Python exception's type name (RefereeInputError for a snapshot
 * that does not fit, naming the place in its message). */
export class RefereeError extends Error {
  constructor(type, message) {
    super(message);
    this.name = "RefereeError";
    this.type = type;
  }
}

async function bytesOf(source) {
  if (source instanceof Uint8Array) return source;
  if (source instanceof ArrayBuffer) return new Uint8Array(source);
  const where = String(source);
  if (IN_NODE && !/^(https?|data|blob):/.test(where)) {
    const { readFile } = await import("node:fs/promises");
    const { fileURLToPath } = await import("node:url");
    return new Uint8Array(await readFile(where.startsWith("file:") ? fileURLToPath(where) : where));
  }
  const response = await fetch(where);
  if (!response.ok) throw new Error(`the wheel ${where}: ${response.status} ${response.statusText}`);
  return new Uint8Array(await response.arrayBuffer());
}

/** Pyodide with the kernel's wheel installed and the referee imported; `timings` holds the cold start's parts. */
export async function loadGameModel({ wheel, seasonPacks, pyodide = "pyodide", indexURL } = {}) {
  if (!wheel) throw new Error("loadGameModel: give `wheel`, the kernel's wheel (bytes, a URL or a file path)");
  const t0 = now();
  const [{ loadPyodide }, bytes] = await Promise.all([import(pyodide), bytesOf(wheel)]);
  const py = await loadPyodide(indexURL ? { indexURL } : {});
  const t1 = now();
  py.unpackArchive(bytes, "wheel", { extractDir: py.runPython("import sysconfig; sysconfig.get_path('purelib')") });
  if (seasonPacks && typeof seasonPacks === "object") {
    const root = "/tmp/game_model_season_packs";
    for (const [name, pack] of Object.entries(seasonPacks)) {
      const folder = `${root}/${name}`;
      py.FS.mkdirTree(folder);
      py.FS.writeFile(`${folder}/snapshot.json`, typeof pack.snapshot === "string" ? pack.snapshot : JSON.stringify(pack.snapshot));
      if (pack.field) {
        py.FS.mkdirTree(`${folder}/field`);
        for (const [fname, text] of [["extracted", pack.field.extracted], ["authored", pack.field.authored]]) {
          if (text !== undefined) py.FS.writeFile(`${folder}/field/${fname}.json`, typeof text === "string" ? text : JSON.stringify(text));
        }
      }
    }
    py.runPython(`import os; os.environ["FRC_SEASON_PACKS"] = ${JSON.stringify(root)}`);
  }
  py.runPython("import importlib; importlib.invalidate_caches()");
  const t2 = now();
  const space = py.globals.get("dict")();
  py.runPython(BRIDGE, { globals: space });
  const t3 = now();
  const timings = { boot_ms: t1 - t0, install_ms: t2 - t1, import_ms: t3 - t2, ready_ms: t3 - t0 };
  return new GameModel(py, space, timings);
}

class GameModel {
  #py; #space; #calls; #next = 1;

  constructor(py, space, timings) {
    this.#py = py;
    this.#space = space;
    const names = ["referee", "begin", "observation_schedule", "step", "end", "seasons"];
    this.#calls = Object.fromEntries(names.map((f) => [f, space.get(f)]));
    this.timings = timings;
    this.pyodide = py.version;
    this.python = py.runPython("import sys; sys.version.split()[0]");
  }

  /** The bridge's answer to one call: Python's JSON text, or a RefereeError. */
  call(name, ...args) {
    if (!this.#calls) throw new Error("the game model is closed");
    const out = this.#calls[name](...args);
    if (typeof out === "string" && out.startsWith("E")) throw new RefereeError(...JSON.parse(out.slice(1)));
    return out;
  }

  key() { return this.#next++; }

  /** The seasons installed with the kernel (for `referee({ season })`). */
  seasons() { return JSON.parse(this.call("seasons")); }

  /** A referee for one season, held across matches: `{ season: NAME }` for an installed season with its own field
   * geometry, or `{ snapshot, field }` with a season snapshot's JSON text and, optionally, its field files
   * ({ extracted, authored }: JSON text or objects). */
  referee({ season, snapshot, field } = {}) {
    if ((season === undefined) === (snapshot === undefined)) throw new Error("referee: give `season` or `snapshot`");
    const key = this.key();
    let folder;
    if (field) {
      folder = `/tmp/game_model_field_${key}`;
      this.#py.FS.mkdirTree(folder);
      for (const [name, text] of [["extracted", field.extracted], ["authored", field.authored]]) {
        this.#py.FS.writeFile(`${folder}/${name}.json`, typeof text === "string" ? text : JSON.stringify(text));
      }
    }
    const t0 = now();
    const readings = JSON.parse(this.call("referee", key, season, snapshot, folder ?? undefined));
    return new Referee(this, key, readings, now() - t0);
  }

  /** Let go of the Python side's functions; the game model cannot be used after. */
  close() {
    if (!this.#calls) return;
    for (const f of Object.values(this.#calls)) f.destroy();
    this.#space.destroy();
    this.#calls = null;
  }
}

class Referee {
  #gm; #key;

  constructor(gm, key, readings, seasonMs) {
    this.#gm = gm;
    this.#key = key;
    this.readings = readings;
    this.timings = { season_ms: seasonMs };
  }

  /** A new match; `events`: ids of the EventKind rows of the event it is played at. */
  begin({ level = "QUALIFICATION", events = [] } = {}) {
    const key = this.#gm.key();
    this.#gm.call("begin", key, this.#key, level, JSON.stringify(events));
    return new Match(this.#gm, key);
  }
}

class Match {
  #gm; #key;

  constructor(gm, key) {
    this.#gm = gm;
    this.#key = key;
  }

  /** The native fixed observation times, horizon and game-clock ends, in seconds. Call before the first snapshot. */
  observationSchedule() { return JSON.parse(this.#gm.call("observation_schedule", this.#key)); }

  /** One snapshot (an object, or its JSON text), full first, then full or sparse: Python's JSON text of the reply. */
  stepText(snapshot) {
    return this.#gm.call("step", this.#key, typeof snapshot === "string" ? snapshot : JSON.stringify(snapshot));
  }

  /** One snapshot: {t, readings: [{reading, changes, violations}]}, one reading unless a dispute is open. */
  step(snapshot) { return JSON.parse(this.stepText(snapshot)); }

  /** The match result, as Python's JSON text. */
  endText() { return this.#gm.call("end", this.#key); }

  /** The match result: under each reading, the log, its score, credits, timeline, violations and undecided tests. */
  end() { return JSON.parse(this.endText()); }
}
