import { drawField, drawRobot } from "./diagrams.js";

const element = id => document.getElementById(id);
const number = new Intl.NumberFormat("en", { maximumFractionDigits: 1 });
const kilograms = new Intl.NumberFormat("en", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const show = (id, text) => { element(id).textContent = text; };
const pretty = value => JSON.stringify(value, null, 2);

async function json(path) {
  const response = await fetch(`data/${path}`);
  if (!response.ok) throw new Error(`Could not load ${path}`);
  return response.json();
}

function controls(render, first) {
  const buttons = [...document.querySelectorAll("[data-case]")];
  function select(name) {
    render(name);
    for (const button of buttons) {
      button.setAttribute("aria-pressed", String(button.dataset.case === name));
    }
  }
  select(first);
  for (const button of buttons) {
    button.disabled = false;
    button.addEventListener("click", () => select(button.dataset.case));
  }
}

async function gameCase(state) {
  const [frames, result] = await Promise.all([
    json(`game/${state}-observations.json`), json(`game/${state}-result.json`)
  ]);
  const frame = frames.find(snapshot => snapshot.events.length);
  return { frame, clock: frames.at(-1).t, result: result.readings[0] };
}

async function game() {
  const [field, rules, on, off] = await Promise.all([
    json("game/field/authored.json"), json("game/snapshot.json"), gameCase("on"), gameCase("off")
  ]);
  const award = rules.rows.find(row => row.id === "award.lit-shot");
  const achievement = rules.rows.find(row => row.id === award.achievement.ref);
  show("game-rule", pretty({ model_version: rules.model_version, award, achievement }));
  const cases = { on, off };
  controls(state => {
    const { frame, clock, result } = cases[state];
    const crossing = result.events[0];
    const points = result.score.alliances.BLUE.match_points;
    const paid = crossing.credited.length > 0;
    const canvas = element("game-field");
    drawField(canvas, field, frame);
    canvas.setAttribute("aria-label", `Plan of the invented field at ${frame.t} seconds, ${state === "on" ? "with B1 on the blue switch" : "with the blue switch empty"}`);
    show("game-points", number.format(points.si));
    show("game-explanation", paid
      ? "The target was lit, and Blue earned credit for the crossing."
      : "The target was unlit. The reported crossing earned zero points.");
    show("game-time", `${number.format(crossing.at)} s · ${crossing.robot}`);
    show("game-credits", paid ? crossing.credited.join(", ") : "No credit for this crossing");
    show("game-clock", `${number.format(clock)} s`);
    show("game-observation", pretty({ t: frame.t, events: frame.events, B1: frame.robots.B1 }));
    show("game-verdict", pretty({ crossing, match_points: points }));
    element("game-result-file").href = `data/game/${state}-result.json`;
  }, "on");
}

async function robotPose(pose) {
  const [posed, mass] = await Promise.all([json(`robot/${pose}-manifest.json`), json(`robot/${pose}-mass.json`)]);
  return { posed, mass };
}

async function robot() {
  const [source, lowered, raised] = await Promise.all([json("robot/design.json"), robotPose("lowered"), robotPose("raised")]);
  const cases = { lowered, raised };
  const bounds = lowered.posed.robotBoundsMm.map((value, index) => index < 3
    ? Math.min(value, raised.posed.robotBoundsMm[index]) : Math.max(value, raised.posed.robotBoundsMm[index]));
  controls(pose => {
    const { posed, mass } = cases[pose];
    const carriage = posed.solids.find(row => row.name === "carriage plate");
    const canvas = element("robot-figure");
    drawRobot(canvas, posed, mass, bounds);
    canvas.setAttribute("aria-label", `Isometric diagram of the invented bench lifter in its ${pose} pose, with its centre of mass at ${number.format(mass.centreMm[2])} millimetres high`);
    show("robot-centre", `${number.format(mass.centreMm[2])} mm`);
    const scope = mass.unweighed.length ? `Mass is unreported for ${mass.unweighed.join(", ")}.` : "Every solid has a mass.";
    show("robot-explanation", `Above the design origin. ${scope}`);
    show("robot-mass", `${kilograms.format(mass.totalKg)} kg`);
    show("robot-solids", number.format(posed.solids.length));
    show("robot-carriage", `${number.format(carriage.boundsMm[2])} mm`);
    show("robot-source", pretty({ schema: source.schema, groups: source.groups, pose: source.poses[pose] }));
    show("robot-verdict", pretty({
      pose: mass.pose, totalKg: mass.totalKg, centreMm: mass.centreMm,
      unweighed: mass.unweighed, carriagePlateBoundsMm: carriage.boundsMm
    }));
    element("robot-manifest-file").href = `data/robot/${pose}-manifest.json`;
    element("robot-mass-file").href = `data/robot/${pose}-mass.json`;
  }, "lowered");
}

async function overview() {
  const [field, frames, { posed, mass }] = await Promise.all([
    json("game/field/authored.json"), json("game/on-observations.json"), robotPose("lowered")
  ]);
  drawField(element("overview-field"), field, frames.find(frame => frame.events.length));
  drawRobot(element("overview-lifter"), posed, mass);
}

const page = document.body.dataset.page;
const start = { index: overview, "game-rules": game, "robot-design": robot }[page];
start().catch(error => {
  const message = document.createElement("p");
  message.className = "wrap work-note";
  message.setAttribute("role", "alert");
  message.textContent = "The example data could not load. Reload the page or use the repository link.";
  element("main").prepend(message);
  console.error(error);
});
