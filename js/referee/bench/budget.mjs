// The browser budget, measured locally: a page served from localhost in headless Chromium loads the referee cold
// (fresh browser context, empty cache) within 15 s, and referees a match within 4 times its CPython time. Node's
// cold start and its match times through the same wrapper are reported beside them.
//
//   node bench/budget.mjs --out DIR [--runs 3] [--cold 3] [--chrome PATH]
//
// DIR (outside the checkout) receives the wheel, the matches, each page's result and a screenshot, and budget.txt.
// KERNEL_PYTHON names the CPython with the repository's package installed (default `python`). --chrome (or CHROME)
// names a Chromium to drive when Playwright's own is not installed. The matches: the invented yard's (from the
// Python suite's referee yard) and, for each installed season, six robots driving for 20 s at 10 Hz.
import { createServer } from "node:http";
import { mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { extname, join, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { loadGameModel } from "../referee.mjs";
import { REPO, buildWheel, python, seasonFiles, writeInvented } from "../test/kernel.mjs";

const option = (name, fallback) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : fallback;
};
const OUT = resolve(option("out", ""));
if (!option("out") || !relative(REPO, OUT).startsWith("..")) throw new Error("give --out DIR, outside the checkout");
const RUNS = Number(option("runs", 3)), COLD = Number(option("cold", 3)), CHROME = option("chrome", process.env.CHROME);
const HERE = fileURLToPath(new URL("..", import.meta.url));
const median = (xs) => [...xs].sort((a, b) => a - b)[Math.floor((xs.length - 1) / 2)];
const lines = [];
const say = (line) => { lines.push(line); console.log(line); };

/** Six robots driving in circles for `seconds` at `hz`: a full first snapshot, then each robot's new place. */
function driving(seconds = 20, hz = 10) {
  const robots = [["BLUE", 1], ["BLUE", 2], ["BLUE", 3], ["RED", 1], ["RED", 2], ["RED", 3]];
  const snapshots = [];
  for (let k = 0; k <= seconds * hz; k++) {
    const t = k / hz, at = {};
    robots.forEach(([alliance, slot], i) => {
      const a = t / 10 + i, sign = alliance === "BLUE" ? 1 : -1;
      const x = Math.round((sign * 4 + Math.cos(a) * 2 - 0.4) * 1000) / 1000;
      const y = Math.round(((slot - 2) * 2.5 + Math.sin(a) - 0.4) * 1000) / 1000;
      const plan = [[x, y], [x + 0.8, y], [x + 0.8, y + 0.8], [x, y + 0.8]];
      at[`${alliance[0]}${slot}`] = { alliance, slot, parts: { ROBOT: { plan, band: [0, 0.9] } }, touches: [] };
    });
    snapshots.push(k === 0 ? { t, robots: at, pieces: {}, events: [] } : { t, robots: at });
  }
  return JSON.stringify({ level: "QUALIFICATION", events: [], snapshots }) + "\n";
}

function cpythonTimes(season, field, file) {
  const r = python([join("js", "referee", "test", "cpython.py"), "time", season, field, file, String(RUNS)]);
  if (r.status !== 0) throw new Error(r.stderr);
  return JSON.parse(r.stdout);
}

function nodeTimes(ref, file) {
  return readFileSync(file, "utf8").split("\n").filter((x) => x.trim()).map((x) => JSON.parse(x)).map((m) => {
    const times = [];
    for (let i = 0; i < RUNS; i++) {
      const t0 = performance.now();
      try {
        const match = ref.begin({ level: m.level, events: m.events });
        for (const s of m.snapshots) match.step(s);
        match.end();
      } catch (e) {
        if (e.name === "RefereeError") return null;
        throw e;
      }
      times.push(performance.now() - t0);
    }
    return median(times);
  });
}

const TYPES = { ".html": "text/html", ".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm",
  ".json": "application/json", ".zip": "application/zip", ".whl": "application/zip", ".jsonl": "text/plain" };

/** A static server: /work/... from OUT, everything else from the wrapper's folder. */
function serve() {
  const server = createServer((req, res) => {
    const path = decodeURIComponent(new URL(req.url, "http://x").pathname);
    const [root, rest] = path.startsWith("/work/") ? [OUT, path.slice(6)] : [HERE, path.slice(1)];
    const file = resolve(root, rest);
    try {
      if (!file.startsWith(resolve(root) + sep) || !statSync(file).isFile()) throw new Error("not served");
      res.writeHead(200, { "content-type": TYPES[extname(file)] ?? "application/octet-stream", "cache-control": "no-store" });
      res.end(readFileSync(file));
    } catch {
      res.writeHead(404).end();
    }
  });
  return new Promise((done) => server.listen(0, "127.0.0.1", () => done(server)));
}

async function page(browser, url, shot) {
  const context = await browser.newContext();
  const tab = await context.newPage();
  await tab.goto(url, { waitUntil: "load" });
  await tab.waitForFunction(() => window.refereeResult, null, { timeout: 600000 });
  const result = await tab.evaluate(() => window.refereeResult);
  await tab.screenshot({ path: shot });
  await context.close();
  if (result.error) throw new Error(`${url}: ${result.error}`);
  return result;
}

function ratios(name, cpython, browser, node) {
  let worst = 0;
  cpython.forEach((c, i) => {
    if (c === null) return;
    const b = browser[i] / c, n = node[i] / c;
    worst = Math.max(worst, b);
    say(`  ${name} match ${i + 1}: CPython ${c.toFixed(1)} ms, browser ${browser[i].toFixed(1)} ms (x${b.toFixed(2)}), ` +
      `Node ${node[i].toFixed(1)} ms (x${n.toFixed(2)})`);
  });
  return worst;
}

mkdirSync(OUT, { recursive: true });
const wheel = buildWheel(join(OUT, "wheel"));
writeInvented(join(OUT, "invented"));
writeFileSync(join(OUT, "driving.jsonl"), driving());
const yard = { snapshot: join(OUT, "invented", "yard", "snapshot.json"), field: join(OUT, "invented", "yard", "field") };
const yardMatches = join(OUT, "invented", "yard", "matches.jsonl");

const gm = await loadGameModel({ wheel });
const yardRef = gm.referee(seasonFiles(yard));
const seasons = gm.seasons();
say(`game_model referee: browser budget, measured ${new Date().toISOString()}`);
say(`Pyodide ${gm.pyodide} (Python ${gm.python}); CPython ${cpythonTimes(yard.snapshot, yard.field, yardMatches).python}; ` +
  `Node ${process.versions.node}; ${RUNS} runs per match (median), ${COLD} cold page loads`);
say(`Node cold start (loadGameModel): ${JSON.stringify(Object.fromEntries(Object.entries(gm.timings).map(([k, v]) => [k, Math.round(v)])))}; ` +
  `invented season's referee built in ${Math.round(yardRef.timings.season_ms)} ms`);

const server = await serve();
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch(CHROME ? { executablePath: CHROME } : {});
say(`Chromium ${browser.version()}, headless, page served from ${base} (localhost)`);
const wheelURL = `/work/${relative(OUT, wheel).split(sep).join("/")}`;
const yardQuery = `wheel=${wheelURL}&snapshot=/work/invented/yard/snapshot.json&field=/work/invented/yard/field`;

const cold = [];
for (let i = 0; i < COLD; i++) {
  const r = await page(browser, `${base}/web/index.html?${yardQuery}`, join(OUT, `cold-${i + 1}.png`));
  cold.push(r.ready_ms);
  writeFileSync(join(OUT, `cold-${i + 1}.json`), JSON.stringify(r, null, 1));
}
say(`Cold load to "referee ready" (invented season): ${cold.map((x) => Math.round(x)).join(", ")} ms; median ` +
  `${Math.round(median(cold))} ms; budget 15000 ms: ${Math.max(...cold) <= 15000 ? "MET" : "NOT MET"}`);
say(`  downloaded per cold load: ${(JSON.parse(readFileSync(join(OUT, "cold-1.json"), "utf8")).bytes / 1e6).toFixed(1)} MB ` +
  "(as served, uncompressed; the wheel, Pyodide and its standard library)");

let worst = 0;
say("A refereed match, stepwise, against CPython (budget: at most x4):");
const yardPage = await page(browser, `${base}/web/index.html?${yardQuery}&matches=/work/invented/yard/matches.jsonl&runs=${RUNS}`,
  join(OUT, "matches-invented.png"));
worst = Math.max(worst, ratios("invented", cpythonTimes(yard.snapshot, yard.field, yardMatches).median_ms,
  yardPage.median_ms, nodeTimes(yardRef, yardMatches)));
for (const name of seasons) {
  const r = await page(browser, `${base}/web/index.html?wheel=${wheelURL}&season=${name}&matches=/work/driving.jsonl&runs=${RUNS}`,
    join(OUT, `matches-${name}.png`));
  writeFileSync(join(OUT, `matches-${name}.json`), JSON.stringify(r, null, 1));
  say(` installed season ${name}: cold load to ready ${Math.round(r.ready_ms)} ms (its referee ${Math.round(r.season_ms)} ms)`);
  worst = Math.max(worst, ratios(`season ${name} driving`, cpythonTimes(`--season=${name}`, "-", join(OUT, "driving.jsonl")).median_ms,
    r.median_ms, nodeTimes(gm.referee({ season: name }), join(OUT, "driving.jsonl"))));
}
say(`Worst browser/CPython ratio x${worst.toFixed(2)}; budget x4: ${worst <= 4 ? "MET" : "NOT MET"}`);
await browser.close();
server.close();
gm.close();
writeFileSync(join(OUT, "budget.txt"), lines.join("\n") + "\n");
