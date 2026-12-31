// The equivalence test's tools: the repository's CPython (KERNEL_PYTHON, default `python`, with the repository's
// package installed), a wheel built from the checkout, the batch command, the committed streams and a byte
// comparison.
import { spawnSync } from "node:child_process";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

export const REPO = fileURLToPath(new URL("../../../", import.meta.url));
export const PYTHON = process.env.KERNEL_PYTHON || "python";
const HELPER = join("js", "referee", "test", "cpython.py");

export function python(args, extraEnv) {
  const r = spawnSync(PYTHON, args, {
    cwd: REPO, encoding: "utf8", maxBuffer: 1 << 30,
    env: { ...process.env, PYTHONIOENCODING: "utf-8", FRC_SEASON_PACKS: join(REPO, "seasons"), ...extraEnv },
  });
  if (r.error) throw r.error;
  return r;
}

function ok(r, what, allowed = [0]) {
  if (!allowed.includes(r.status)) throw new Error(`${what} exited ${r.status}:\n${r.stderr}`);
  return r.stdout;
}

/** A wheel of the repository's own package, built into `dir` from the checkout; its path. */
export function buildWheel(dir) {
  ok(python(["-m", "pip", "wheel", "--no-deps", "--quiet", "--wheel-dir", dir, "."]), "pip wheel");
  const name = readdirSync(dir).find((f) => f.endsWith(".whl"));
  if (!name) throw new Error(`pip wheel wrote no wheel into ${dir}`);
  return join(dir, name);
}

/** The invented seasons and their matches, written by CPython into `dir`. */
export function writeInvented(dir) {
  ok(python([HELPER, "invented", dir]), "the invented seasons");
}

// Python writes "\r\n" for each newline on Windows; JSON text holds no raw line break, so a line ends at either.
const lines = (text) => text.replace(/\r?\n$/, "").split(/\r?\n/);

/** `python -m game_model referee SEASON MATCHES --json`: its lines. `season`: a snapshot file or {name}. */
export function batch(season, file, field, extraEnv) {
  const which = typeof season === "string" ? [season] : ["--season", season.name];
  const args = ["-m", "game_model", "referee", ...which, file, "--json", ...(field ? ["--field", field] : [])];
  return lines(ok(python(args, extraEnv), "the batch command", [0, 3]));
}

/** CPython's stepwise replies and end results for the same matches (cpython.py steps). */
export function steps(season, file, field, extraEnv) {
  const which = typeof season === "string" ? season : `--season=${season.name}`;
  return lines(ok(python([HELPER, "steps", which, field ?? "-", file], extraEnv), "the CPython stepwise run"));
}

/** CPython's observation schedule for a match before its first snapshot. */
export function observations(season, field) {
  return JSON.parse(ok(python([HELPER, "observations", season, field]), "the CPython observation schedule"));
}

/** Every stream committed under ROOT/NAME/referee/*.jsonl: [{season: NAME, file}]. */
export function committedStreams(root = join(REPO, "seasons")) {
  const found = [];
  for (const name of existsSync(root) ? readdirSync(root).sort() : []) {
    const folder = join(root, name, "referee");
    if (!existsSync(folder) || !statSync(folder).isDirectory()) continue;
    for (const f of readdirSync(folder).sort()) if (f.endsWith(".jsonl")) found.push({ season: name, file: join(folder, f) });
  }
  return found;
}

/** Null when the two lists of lines are identical byte for byte, else where they first differ. */
export function firstDifference(want, got) {
  for (let i = 0; i < Math.max(want.length, got.length); i++) {
    const a = want[i], b = got[i];
    if (a === b) continue;
    if (a === undefined || b === undefined) return `line ${i + 1}: ${a === undefined ? "extra" : "missing"} line`;
    let c = 0;
    while (a[c] === b[c]) c++;
    return `line ${i + 1}, column ${c + 1}: CPython ${JSON.stringify(a.slice(c, c + 60))}, ` +
      `wrapper ${JSON.stringify(b.slice(c, c + 60))}`;
  }
  return null;
}

/** The matches of a .jsonl file as the batch command numbers them (Python's `splitlines`, counted from 1, blank
 * lines skipped): [line number, text]. */
export function matchLines(file) {
  const breaks = /\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]/;
  return readFileSync(file, "utf8").split(breaks).map((x, i) => [i + 1, x]).filter(([, x]) => x.trim());
}

/** A season folder's files as the wrapper takes them: {snapshot: its text}, plus {field: {extracted, authored} texts}
 * when the field folder holds extracted.json or authored.json. A missing or empty field folder is omitted; a
 * partial folder (only one of the two files) fails to read the missing file. */
export function seasonFiles({ snapshot, field }) {
  const text = (f) => readFileSync(f, "utf8");
  const out = { snapshot: text(snapshot) };
  if (!field) return out;
  const extracted = join(field, "extracted.json");
  const authored = join(field, "authored.json");
  if (!existsSync(extracted) && !existsSync(authored)) return out;
  out.field = { extracted: text(extracted), authored: text(authored) };
  return out;
}
