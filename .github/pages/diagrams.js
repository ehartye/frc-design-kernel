const ink = "#182e49";
const orange = "#ea8d57";
const blue = "#194fb0";
const grid = "#a2bdca";

function polygon(ctx, points, fill, stroke = ink) {
  ctx.beginPath();
  points.forEach(([x, y], index) => index ? ctx.lineTo(x, y) : ctx.moveTo(x, y));
  ctx.closePath();
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.stroke(); }
}

function line(ctx, a, b, color) {
  ctx.strokeStyle = color;
  ctx.beginPath();
  ctx.moveTo(...a);
  ctx.lineTo(...b);
  ctx.stroke();
}

function fit(canvas, points, padding) {
  const xs = points.map(([x]) => x), ys = points.map(([, y]) => y);
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minY = Math.min(...ys), maxY = Math.max(...ys);
  const scale = Math.min((canvas.width - 2 * padding) / (maxX - minX), (canvas.height - 2 * padding) / (maxY - minY));
  return ([x, y]) => [canvas.width / 2 + scale * (x - (minX + maxX) / 2),
    canvas.height / 2 - scale * (y - (minY + maxY) / 2)];
}

/** Plot the invented field's native metre coordinates and one recorded frame. */
export function drawField(canvas, field, frame) {
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const tiny = canvas.width < 600;
  const map = fit(canvas, field.boundary, tiny ? 22 : 37);
  const limits = field.boundary;
  const minX = Math.min(...limits.map(([x]) => x)), maxX = Math.max(...limits.map(([x]) => x));
  const minY = Math.min(...limits.map(([, y]) => y)), maxY = Math.max(...limits.map(([, y]) => y));
  ctx.lineWidth = 1;
  polygon(ctx, limits.map(map), "#eef8f8", ink);
  for (let x = minX + 1; x < maxX; x++) {
    line(ctx, map([x, minY]), map([x, maxY]), x === 0 ? "#7599b0" : "#cddde3");
  }
  for (let y = minY + 1; y < maxY; y++) line(ctx, map([minX, y]), map([maxX, y]), "#cddde3");
  for (const item of field.items) {
    const station = item.of === "zone.switch";
    const isBlue = item.alliance === "blue";
    const fill = station ? (isBlue ? "#ffd0ac" : "#f3ded1") : (isBlue ? "#dae8fa" : "#f2e4de");
    for (const piece of item.pieces) polygon(ctx, piece.plan.map(map), fill, station ? "#945429" : grid);
  }
  for (const [name, robot] of Object.entries(frame.robots)) {
    const corners = robot.parts.ROBOT.plan.map(map);
    const fill = robot.alliance === "BLUE" ? blue : "#90443d";
    polygon(ctx, corners, fill, fill);
    const [x, y] = corners[0];
    ctx.font = "700 13px Consolas, monospace";
    ctx.fillStyle = ink;
    ctx.fillText(name, x, y + 15);
  }
  const shot = frame.events.at(0);
  if (shot) {
    const [x, y] = map(frame.pieces[shot.piece].at);
    ctx.strokeStyle = blue;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(x, y, tiny ? 6 : 9, 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillStyle = blue;
    ctx.fillRect(x - 1.5, y - 1.5, 3, 3);
    if (!tiny) {
      ctx.font = "700 12px Consolas, monospace";
      ctx.textAlign = "right";
      ctx.fillText("TARGET CROSSING", x - 13, y - 7);
      ctx.textAlign = "left";
    }
  }
  ctx.font = "600 12px Consolas, monospace";
  ctx.fillStyle = "#3b5b70";
  ctx.fillText("1 m GRID", map([minX, minY])[0], map([minX, minY])[1] + 16);
}

const corner = ([x0, y0, z0, x1, y1, z1]) => [
  [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]
];
const iso = ([x, y, z]) => [0.866 * (x - y), z - 0.5 * (x + y)];
const depth = ([x0, y0, , x1, y1]) => (x0 + x1 + y0 + y1) / 2;

function solid(ctx, map, row) {
  const c = corner(row.boundsMm).map(point => map(iso(point)));
  const colors = row.group === "carriage"
    ? ["#cd784d", "#e39364", "#ffc49b"]
    : row.group === "drive" ? ["#344e78", "#4970a2", "#7493bf"] : ["#50728e", "#6388a6", "#a6c6d4"];
  [[1, 2, 6, 5], [2, 3, 7, 6], [4, 5, 6, 7]].forEach((face, index) => {
    polygon(ctx, face.map(i => c[i]), colors[index], "#274769");
  });
}

/** An isometric view of native world-space bounding boxes, never a CAD surface rendering. */
export function drawRobot(canvas, posed, mass, bounds = posed.robotBoundsMm) {
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const [x0, y0, z0, x1, y1] = bounds;
  const pad = 42;
  const surface = [x0 - pad, y0 - pad, z0, x1 + pad, y1 + pad, z0];
  const ground = corner(surface).slice(0, 4);
  const fitModel = fit(canvas, [...corner(bounds), ...ground].map(iso), canvas.width < 600 ? 19 : 33);
  const map = point => fitModel(iso(point));
  ctx.lineWidth = 1;
  polygon(ctx, ground.map(map), "#eaf5f7", grid);
  for (let x = Math.ceil(surface[0] / 50) * 50; x < surface[3]; x += 50) {
    line(ctx, map([x, surface[1], z0]), map([x, surface[4], z0]), "#c4d8e0");
  }
  for (let y = Math.ceil(surface[1] / 50) * 50; y < surface[4]; y += 50) {
    line(ctx, map([surface[0], y, z0]), map([surface[3], y, z0]), "#c4d8e0");
  }
  const ordered = [...posed.solids].sort((a, b) => depth(a.boundsMm) - depth(b.boundsMm));
  for (const row of ordered) solid(ctx, fitModel, row);
  const centre = map(mass.centreMm);
  ctx.fillStyle = "#f7faf8";
  ctx.strokeStyle = blue;
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc(...centre, 5, 0, Math.PI * 2);
  ctx.fill();
  ctx.stroke();
  if (canvas.width >= 600) {
    const near = [centre[0] + 25, centre[1] - 19];
    line(ctx, centre, near, blue);
    ctx.fillStyle = ink;
    ctx.font = "700 12px Consolas, monospace";
    ctx.fillText("CENTRE OF MASS", near[0] + 5, near[1] + 3);
  }
}
