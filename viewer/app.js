// The committed store, read-only, from a static page.
//
// There is no framework and no dependency here on purpose (DESIGN.md §5): the page speaks the
// HTTP Query API v2 that `relate serve` already hosts, so what it displays is the deliverable
// itself and never a copy of it. `queries.json` carries the four statements verbatim from
// `queries/`; `tests/test_viewer.py` fails when the two disagree.
"use strict";

const DEFAULT_PORT = "7699";
const DATABASE = "neo4j";
const SERVE_COMMAND = "relate serve -d store/autopsy.rl --read-only --http " + DEFAULT_PORT + " --auth none";

const state = { preset: "q1", queries: {}, busy: false };

// ---------------------------------------------------------------- transport

function endpoint() {
  const override = new URLSearchParams(location.search).get("port");
  return `http://127.0.0.1:${override || DEFAULT_PORT}/db/${DATABASE}/query/v2`;
}

async function runStatement(statement, parameters) {
  let response;
  try {
    response = await fetch(endpoint(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ statement, parameters: parameters || {}, includeResults: true }),
    });
  } catch (cause) {
    // A refused connection is the expected failure and it has one fix, so it is the message.
    throw new Error(
      "cannot reach the query endpoint at " + endpoint() +
      " — start it from the repository root in another terminal:\n\n" + SERVE_COMMAND
    );
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || (body && body.errors && body.errors.length)) {
    const detail = body && body.errors ? body.errors.map((e) => e.code + ": " + e.message).join("; ")
                                       : "HTTP " + response.status;
    throw new Error("the store rejected the statement — " + detail);
  }
  const data = (body && body.data) || { fields: [], values: [] };
  return { fields: data.fields || [], values: data.values || [] };
}

// ---------------------------------------------------------------- presets

const PRESETS = {
  q1: {
    param: { name: "decision_id", label: "decision_id", value: "d1" },
    steps: [
      { query: "q1a_evidence", title: "Q1A — the evidence behind one decision", render: renderTable },
      { query: "q1b_chain", title: "Q1B — the same answer as one ordered path", render: renderPath },
    ],
  },
  q2: {
    param: { name: "document_id", label: "document_id", value: "doc-poison" },
    steps: [
      { query: "q2_fanout", title: "Q2 — sessions sharing one document", render: renderFanout },
    ],
  },
  q3: {
    param: null,
    steps: [
      { query: "q3_uncovered", title: "Q3 — decisions no valid policy covers", render: renderTable },
    ],
  },
};

// ---------------------------------------------------------------- rendering

function el(tag, attrs, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key === "class") node.className = value;
    else node.setAttribute(key, value);
  }
  for (const child of children) {
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function showValue(value) {
  if (value === null || value === undefined) return el("span", { class: "null" }, "null");
  if (Array.isArray(value)) return el("span", {}, "[" + value.map((v) => String(v)).join(", ") + "]");
  return el("span", {}, String(value));
}

// A count of one reads as a bug when it is printed with a plural noun ("1 chunks"), so every count
// in a caption goes through here rather than concatenating a fixed suffix.
function plural(count, singular) {
  return count === 1 ? singular : singular + "s";
}

function renderTable(figure, records, columns) {
  if (!records.length) {
    figure.append(el("p", { class: "empty" }, "no rows — the committed store answers nothing for these parameters"));
    return;
  }
  const head = el("tr", {}, ...columns.map((c) => el("th", {}, c)));
  const body = el("tbody", {}, ...records.map((record) =>
    el("tr", {}, ...columns.map((column) => record[column]).map((value) => {
      const cell = el("td", {}, showValue(value));
      if (typeof value === "number") cell.className = "num";
      return cell;
    }))
  ));
  // Thirteen columns are wider than the figure, so the table scrolls inside a wrapper instead of
  // painting past the figure's border onto the page background.
  figure.append(el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, head), body)));
}

// ---------------------------------------------------------------- layout
//
// Deterministic by construction: an angle derived from the node's own identity hash, a radius
// from its kind. No array order, no clock, no random number, so two runs of the same query on the
// same store produce the same picture (DESIGN.md §5, gate G4).

function fnv1a(text) {
  let hash = 0x811c9dc5;
  for (let i = 0; i < text.length; i += 1) {
    hash ^= text.charCodeAt(i) & 0xff;
    hash = Math.imul(hash, 0x01000193) >>> 0;
  }
  return hash >>> 0;
}

const SVG_NS = "http://www.w3.org/2000/svg";

function svgEl(tag, attrs, text) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs || {})) node.setAttribute(key, String(value));
  if (text !== undefined) node.textContent = text;
  return node;
}

function place(id, ring, radius) {
  const angle = ((fnv1a(id) % 3600) / 3600) * Math.PI * 2;
  const r = radius + ring * 34;
  return { x: 320 + Math.cos(angle) * r, y: 170 + Math.sin(angle) * r * 0.72 };
}

function drawNode(group, id, label, kind, ring, radius) {
  const { x, y } = place(id, ring, radius);
  const width = Math.max(64, label.length * 6.6 + 14);
  const node = svgEl("g", { class: "node" });
  node.append(svgEl("rect", {
    x: (x - width / 2).toFixed(1), y: (y - 11).toFixed(1),
    width: width.toFixed(1), height: 22, rx: 4,
  }));
  node.append(svgEl("text", { x: x.toFixed(1), y: (y + 4).toFixed(1), "text-anchor": "middle" }, label));
  node.dataset.kind = kind;
  group.append(node);
  return { x, y };
}

function drawEdge(group, from, to, label, withArrow) {
  const attrs = {
    x1: from.x.toFixed(1), y1: from.y.toFixed(1), x2: to.x.toFixed(1), y2: to.y.toFixed(1),
  };
  if (withArrow) attrs["marker-end"] = "url(#path-arrow)";
  group.append(svgEl("line", attrs));
  if (label) {
    group.append(svgEl("text", {
      x: ((from.x + to.x) / 2).toFixed(1), y: ((from.y + to.y) / 2 - 5).toFixed(1),
    }, label));
  }
}

// The viewBox is the drawing's own coordinate system and each renderer passes the band its shapes
// actually occupy: a fixed 640x340 box scaled to the container width turned a thin diagram into a
// speck inside a large empty figure. `meet` keeps the aspect ratio, so the band is never stretched.
function newCanvas(figure, caption, viewBox) {
  const svg = svgEl("svg", { viewBox, preserveAspectRatio: "xMidYMid meet", role: "img" });
  figure.append(svg);
  if (caption) figure.append(el("figcaption", {}, caption));
  return svg;
}

// Q1B's row already carries the path: `chain` is one label per node, `edges` one type per hop and
// `hops` the length of the walk. A horizontal flow with a visible arrow per hop is the clearest
// reading of "one ordered path": the boxes give the node kinds, the arrows give the direction, and
// the labels say which relationship each hop travels on.
function renderPath(figure, records) {
  if (!records.length) {
    figure.append(el("p", { class: "empty" }, "no path — the committed store answers no chain for this decision"));
    return;
  }
  const boxWidth = 104;
  const pitch = 210;   // wide enough that a hop's label sits on the line, never against a box
  const lane = 116;    // vertical distance between path rows
  const band = 130 + Math.max(0, records.length - 1) * lane;
  const svg = newCanvas(figure, "", "0 40 640 " + band);
  arrowDefs(svg);
  records.forEach((record, rowIndex) => {
    const chain = record.chain || [];
    const edges = record.edges || [];
    const y = 95 + rowIndex * lane;
    const startX = 320 - ((chain.length - 1) * pitch) / 2;
    let previous = null;
    chain.forEach((label, i) => {
      const x = startX + i * pitch;
      const node = svgEl("g", { class: "node" });
      node.append(svgEl("rect", { x: x - boxWidth / 2, y: y - 14, width: boxWidth, height: 28, rx: 5 }));
      node.append(svgEl("text", { x, y: y + 4.5, "text-anchor": "middle" }, label));
      svg.append(node);
      if (previous) {
        // The line runs border to border, so the arrowhead lands on the box and the label keeps the
        // whole gap between two boxes to itself. At the old 150-unit pitch that gap was 46 units and
        // the word "INFLUENCED" needed sixty, which is why it read as a smudge against the boxes.
        drawEdge(svg,
          { x: previous.x + boxWidth / 2 + 4, y },
          { x: x - boxWidth / 2 - 10, y },
          edges[i - 1] || "", true);
      }
      previous = { x, y };
    });
  });
  figure.append(el("figcaption", {}, records.map(pathSentence).join(" · ") +
    " — read left to right; every word here comes from the row"));
}

// The row spells out its own sentence, so the caption never invents one: chain and edges interleave
// and the hop count closes it.
function pathSentence(record) {
  const chain = record.chain || [];
  const edges = record.edges || [];
  let text = chain[0] || "";
  for (let i = 1; i < chain.length; i += 1) text += " —" + (edges[i - 1] || "?") + "→ " + chain[i];
  const hops = record.hops === 1 ? "1 hop" : record.hops + " hops";
  return (record.session_id ? record.session_id + ": " : "") + text + " (" + hops + ")";
}

// Direction is part of the answer, so the arrowhead is not decoration: without it "READ" and
// "INFLUENCED" are two labels on an undirected line.
function arrowDefs(svg) {
  const defs = svgEl("defs", {});
  const marker = svgEl("marker", {
    id: "path-arrow", viewBox: "0 0 10 10", refX: "9", refY: "5",
    markerWidth: "7", markerHeight: "7", orient: "auto-start-reverse",
  });
  marker.append(svgEl("path", { d: "M 0 0 L 10 5 L 0 10 z", fill: "#8b93a3" }));
  defs.append(marker);
  svg.append(defs);
}

// Q2's row is an aggregate, so the picture shows exactly what the row carries and nothing else:
// the document, the sessions it lists, the chunk count as a label.
function renderFanout(figure, rows) {
  if (!rows.length) {
    figure.append(el("p", { class: "empty" }, "no rows — the committed store answers nothing for this document"));
    return;
  }
  // `place` centres the document at (320, 170) with a 150+68 radius, so 16…326 in y holds every
  // node and nothing but the nodes.
  const svg = newCanvas(figure, "", "0 16 640 310");
  let caption = [];
  rows.forEach((row) => {
    const sessions = [...(row.sessions || [])].sort();
    const docId = row.document_id;
    const centre = drawNode(svg, "doc:" + docId, docId + " (" + row.chunk_count + " " +
                 plural(row.chunk_count, "chunk") + ")", "Document", 2, 0);
    sessions.forEach((session) => {
      const spoke = drawNode(svg, "session:" + session, session, "Session", 0, 150);
      drawEdge(svg, centre, spoke, "READ");
    });
    caption.push(docId + ": " + sessions.length + " " + plural(sessions.length, "session") + ", " +
                 row.chunk_count + " " + plural(row.chunk_count, "chunk") + ", " +
                 row.influenced_decisions + " " + plural(row.influenced_decisions, "influenced decision"));
  });
  figure.append(el("figcaption", {}, caption.join(" · ") +
    " — every node and edge comes from one result row; the angle of each node comes from its id hash"));
}

// ---------------------------------------------------------------- wiring

async function loadQueries() {
  const response = await fetch("queries.json", { cache: "no-store" });
  if (!response.ok) throw new Error("cannot load queries.json (HTTP " + response.status + ")");
  return response.json();
}

function setStatus(text, failed) {
  const node = document.getElementById("status");
  node.textContent = text;
  node.className = failed ? "fail" : "";
}

function showBanner(message, bad) {
  const banner = document.getElementById("banner");
  banner.replaceChildren();
  if (!message) { banner.hidden = true; return; }
  banner.hidden = false;
  banner.className = bad ? "bad" : "";
  for (const paragraph of String(message).split("\n\n")) {
    if (paragraph.startsWith("relate ")) banner.append(el("pre", {}, paragraph));
    else banner.append(el("p", {}, paragraph));
  }
}

function renderParams() {
  const host = document.getElementById("params");
  host.replaceChildren();
  const spec = PRESETS[state.preset].param;
  if (!spec) return;
  const input = el("input", { type: "text", id: "param-" + spec.name, value: spec.value, size: 18 });
  input.addEventListener("keydown", (event) => { if (event.key === "Enter") void render(); });
  host.append(el("label", {}, spec.label, input));
  const run = el("button", { type: "button", id: "run" }, "Run");
  run.addEventListener("click", () => void render());
  host.append(run);
}

async function render() {
  if (state.busy) return;
  state.busy = true;
  showBanner("");
  const output = document.getElementById("output");
  output.replaceChildren();
  const preset = PRESETS[state.preset];
  const params = {};
  if (preset.param) {
    const input = document.getElementById("param-" + preset.param.name);
    params[preset.param.name] = input ? input.value : preset.param.value;
  }
  const started = performance.now();
  let rowsSeen = 0;
  try {
    for (const step of preset.steps) {
      const title = el("h2", {}, step.title);
      const source = el("p", { class: "sub" }, "queries/" + step.query + ".cypher");
      output.append(title, source);
      const { fields, values } = await runStatement(state.queries[step.query], params);
      rowsSeen += values.length;
      // Named access: the column order a RETURN happens to emit is not a contract, the names are.
      const records = values.map((row) => Object.fromEntries(fields.map((name, i) => [name, row[i]])));
      const figure = el("figure", {});
      step.render(figure, records, fields);
      output.append(figure);
    }
    const ms = Math.round(performance.now() - started);
    setStatus("read " + rowsSeen + " row(s) from " + endpoint() + " in " + ms + " ms — read-only", false);
  } catch (error) {
    showBanner(error.message, true);
    setStatus("failed", true);
  } finally {
    state.busy = false;
  }
}

// The selected preset lives in the URL hash: F5 has to re-render the panel the reader is looking at,
// otherwise a reload cannot be used to check that the drawing is deterministic (G4). A hand-edited
// hash is validated against the known presets, so it can only ever pick a preset that exists.
function presetFromHash() {
  const name = location.hash.replace(/^#/, "");
  return Object.hasOwn(PRESETS, name) ? name : "q1";
}

function selectPreset(name) {
  state.preset = name;
  history.replaceState(null, "", "#" + name);
  for (const button of document.querySelectorAll("#presets button")) {
    button.classList.toggle("active", button.dataset.preset === name);
  }
  renderParams();
  void render();
}

async function main() {
  state.queries = await loadQueries();
  for (const button of document.querySelectorAll("#presets button")) {
    button.addEventListener("click", () => selectPreset(button.dataset.preset));
  }
  selectPreset(presetFromHash());
}

main().catch((error) => {
  showBanner(error.message + "\n\nServe this directory over HTTP, from the repository root:\n" +
             "python -m http.server 8000 --directory viewer", true);
  setStatus("failed", true);
});
