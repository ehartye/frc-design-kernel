const byId = id => document.getElementById(id);
const yearPicker = byId("rules-year");
const search = byId("rules-search");
const status = byId("rules-status");
const panel = byId("rules-result");
const title = byId("rules-title");
const links = [...document.querySelectorAll("[data-section]")];
const views = [...document.querySelectorAll("[data-view]")];
const years = new Map([...yearPicker.options].map(option => [option.value, option]));
const sections = new Map(links.map(link => [link.dataset.section, link.textContent]));
const summaries = {
  season: "Manual editions and evidence cutoff",
  clock: "Phases, windows and who controls the robots",
  limits: "Robot envelope, mass and piece limits",
  scoring: "Awards, values and conditions for credit",
  supply: "Starting inventory, routes, stores and capacities",
  field: "Field things, zones, starting positions and derived geometry",
};
let loaded, selected, requestNumber = 0;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function parameters() {
  const query = new URLSearchParams(location.search);
  return {
    year: query.get("year") ?? yearPicker.options[0]?.value,
    section: query.get("section") ?? "all",
    view: query.get("view") === "json" ? "json" : "browse",
  };
}

function href(state) {
  return "?" + new URLSearchParams(state);
}

function navigate(changes) {
  history.pushState(null, "", href({...parameters(), ...changes}));
  search.value = "";
  load();
}

function bindNavigation(link, key) {
  link.addEventListener("click", event => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate({[key]: link.dataset[key]});
    title.focus({preventScroll: true});
  });
}

function describe(key) {
  const text = key.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

const scalar = value => value === null || typeof value !== "object";

function display(value) {
  if (scalar(value)) return value === null ? "null" : String(value);
  if (typeof value.si === "number" && typeof value.base === "string") return value.si + " " + value.base;
  if (typeof value.missing === "string") return "Missing · " + value.missing;
  if (typeof value.not_stated === "string") return "Not stated · " + value.not_stated;
  if (Array.isArray(value) && value.length && value.length <= 8 && value.every(scalar)) return value.map(display).join(", ");
}

function matches(key, value, query) {
  return !query || describe(key).toLowerCase().includes(query) || JSON.stringify(value).toLowerCase().includes(query);
}

function children(container, value, query, depth) {
  const isList = Array.isArray(value);
  const fields = Object.entries(value).filter(([key, item]) => matches(key, item, query));
  if (!fields.length) {
    container.append(element("p", query ? "No matching entries." : (isList ? "Empty list" : "Empty object"), "rules-note"));
    return;
  }
  for (const [key, item] of fields) {
    const name = isList ? (typeof item?.term === "string" ? item.term : item?.trace?.labels?.[0] ?? "Item " + (Number(key) + 1)) : describe(key);
    container.append(field(name, item, query, depth));
  }
}

function field(name, value, query, depth) {
  const text = display(value);
  if (text !== undefined) {
    const row = element("div", undefined, "rules-value");
    const content = typeof value === "string" && /^https?:\/\//i.test(value) ? element("a", text) : element("span", text);
    if (content.tagName === "A") content.href = value;
    row.append(element("strong", name), content);
    return row;
  }
  const details = element("details", undefined, "rules-entry");
  const summary = element("summary");
  summary.append(element("span", name, "rules-entry-name"));
  if (Array.isArray(value.unsettled)) {
    summary.append(element("span", value.unsettled.join(" · "), "rules-unsettled"));
  }
  if (value.trace?.sources?.length) {
    summary.append(element("span", value.trace.sources.slice(0, 3).join(" · "), "rules-cites"));
  }
  if (Array.isArray(value)) summary.append(element("span", value.length + " entries", "rules-cites"));
  details.append(summary);
  function fill() {
    const body = element("div", undefined, "rules-entry-body");
    children(body, value, "", depth + 1);
    details.append(body);
  }
  if (depth === 0 && (query || (Array.isArray(value) && value.length <= 30))) {
    details.open = true;
    const body = element("div", undefined, "rules-entry-body");
    children(body, value, name.toLowerCase().includes(query) ? "" : query, depth + 1);
    details.append(body);
  } else {
    details.addEventListener("toggle", () => { if (details.open && details.children.length === 1) fill(); });
  }
  return details;
}

function overview(state, doc) {
  const grid = element("div", undefined, "rules-overview");
  for (const [key, name] of sections) {
    if (key === "all") continue;
    const card = element("a", undefined, "rules-card");
    card.href = href({...state, section: key});
    card.dataset.section = key;
    bindNavigation(card, "section");
    card.append(element("strong", name), element("span", summaries[key]));
    grid.append(card);
  }
  panel.append(grid);
  panel.append(element("p", "Answers format " + doc.answers_version + " · Model format " + doc.model_version, "rules-note"));
}

function paint() {
  if (!selected) return;
  const {state, doc} = selected;
  panel.replaceChildren();
  status.textContent = "";
  byId("rules-filter").hidden = state.view !== "browse" || state.section === "all";
  const value = state.section === "all" ? doc : doc[state.section];
  if (state.view === "json") {
    const json = JSON.stringify(value, null, 2);
    const pre = element("pre", undefined, "rules-json");
    pre.tabIndex = 0;
    pre.append(element("code", json));
    const copy = element("button", "Copy JSON", "rules-copy");
    copy.type = "button";
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(json);
        status.textContent = "JSON copied.";
      } catch {
        status.textContent = "Select the JSON in the code panel to copy it.";
      }
    });
    panel.append(copy, pre);
  } else if (state.section === "all") {
    overview(state, doc);
  } else {
    children(panel, value, search.value.trim().toLowerCase(), 0);
  }
}

async function load() {
  const state = parameters();
  const token = ++requestNumber;
  selected = undefined;
  panel.replaceChildren();
  byId("rules-filter").hidden = true;
  byId("rules-edition").textContent = "";
  byId("rules-links").hidden = true;
  title.textContent = sections.get(state.section) ?? "Rules browser";
  for (const [key, controls] of [["section", links], ["view", views]]) {
    for (const link of controls) {
      link.href = href({...state, [key]: link.dataset[key]});
      if (link.dataset[key] === state[key]) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
  }
  if (!years.has(state.year) || !sections.has(state.section)) {
    yearPicker.selectedIndex = -1;
    status.textContent = "This season or section is unavailable. Choose a season from the list.";
    return;
  }
  yearPicker.value = state.year;
  const url = "data/rules/" + encodeURIComponent(state.year) + ".json";
  status.textContent = "Loading season answers…";
  try {
    let doc = loaded?.year === state.year ? loaded.doc : null;
    if (!doc) {
      const response = await fetch(url);
      if (!response.ok) throw new Error("Could not load season answers");
      doc = await response.json();
    }
    if (token !== requestNumber) return;
    loaded = {year: state.year, doc};
    selected = {state, doc};
    const manual = doc.season.documents.find(item => item.kind === "MANUAL");
    const edition = typeof manual?.edition === "string" ? " · " + manual.edition : "";
    byId("rules-edition").textContent = state.year + " · " + doc.season.game_name + edition;
    byId("rules-answer-file").href = url;
    byId("rules-snapshot").href = years.get(state.year).dataset.snapshot;
    byId("rules-links").hidden = false;
    paint();
  } catch {
    if (token === requestNumber) status.textContent = "The season answers could not load. Reload the page to try again.";
  }
}

for (const link of links) bindNavigation(link, "section");
for (const link of views) bindNavigation(link, "view");
yearPicker.addEventListener("change", () => navigate({year: yearPicker.value}));
search.addEventListener("input", paint);
window.addEventListener("popstate", () => {
  search.value = "";
  load();
});
load();
