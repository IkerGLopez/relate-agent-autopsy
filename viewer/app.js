// The committed store, read-only, from a static page.
//
// There is no framework and no dependency here on purpose (DESIGN.md §5): the page speaks the
// HTTP Query API v2 that `relate serve` already hosts, so what it displays is the deliverable
// itself and never a copy of it. `queries.json` carries the five statements verbatim from
// `queries/`; `tests/test_viewer.py` fails when the two disagree.
"use strict";

const DEFAULT_PORT = "7699";
const DATABASE = "neo4j";
const SERVE_COMMAND = "relate serve -d store/autopsy.rl --read-only --http " + DEFAULT_PORT + " --auth none";

const state = { preset: "q1", queries: {}, choices: {}, choicesNote: "", busy: false };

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
    // `prefer` is a preference and never a claim: the option list belongs to the store, so an id
    // that is no longer there simply loses the selection instead of being offered anyway.
    param: { name: "decision_id", label: "decision_id", choices: "decision_ids", prefer: "d1" },
    steps: [
      { query: "q1a_evidence", title: "Q1A — the evidence behind one decision", render: renderTable },
      { query: "q1b_chain", title: "Q1B — the same answer as one ordered path", render: renderPath },
    ],
  },
  q2: {
    param: { name: "document_id", label: "document_id", choices: "document_ids", prefer: "doc-poison" },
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

// A verdict is the one cell whose meaning is an enumeration, so it is the one cell that carries a
// fill. The word is never replaced: the token the statement returned is the label, colon and all,
// and the frame only adds emphasis. `covered` stays reserved until a row actually returns it.
function verdictClass(value) {
  if (typeof value !== "string") return "";
  if (value.startsWith("VIOLATES")) return "verdict verdict-bad";
  if (value.startsWith("UNSUPPORTED")) return "verdict verdict-warn";
  if (value === "covered") return "verdict verdict-ok";
  return "";
}

function tableCell(value, chip) {
  const node = el("td", {});
  if (chip) node.append(el("span", { class: chip }, String(value)));
  else node.append(showValue(value));
  if (typeof value === "number") node.className = "num";
  return node;
}

function renderTable(figure, records, columns) {
  if (!records.length) {
    figure.append(el("p", { class: "empty" }, "no rows — the committed store answers nothing for these parameters"));
    return;
  }
  const head = el("tr", {}, ...columns.map((c) => el("th", {}, c)));
  // Only the column the statement calls `verdict` is read as a verdict, so a value that happens to
  // spell one of those words in another column keeps its plain form.
  const verdictAt = columns.indexOf("verdict");
  const body = el("tbody", {}, ...records.map((record) =>
    el("tr", {}, ...columns.map((column, index) =>
      tableCell(record[column], index === verdictAt ? verdictClass(record[column]) : "")))
  ));
  // Thirteen columns are wider than the figure, so the table scrolls inside a wrapper instead of
  // painting past the figure's border onto the page background.
  figure.append(el("div", { class: "table-wrap" }, el("table", {}, el("thead", {}, head), body)));
}

// ---------------------------------------------------------------- layout
//
// Deterministic by construction: no clock, no random number, no array order. A node's seat comes
// from its own identity hash, the seats are spread at equal angles, and the ring is widened until
// no two boxes touch, so two runs of the same query on the same store produce the same picture and
// a crowded document still reads (DESIGN.md §5, gate G4).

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


// A node's box is measured, not guessed: the string's length times the advance of the face that
// draws it. Inside this drawing's coordinate system `styles.css` sets the identifier at 14px and the
// type at 10px with .06em of tracking, so one identifier character is 0.6em of 14px (8.4 units) and
// one type character is 6.6. Change either size in the stylesheet and these two constants follow, or
// a label overflows the box it was measured for. Nothing here measures the rendered text: a face
// that loads late would move the geometry, and the picture has to be identical on every reload.
const ID_ADVANCE = 8.4;
const KIND_ADVANCE = 6.6;
const NODE_PAD = 12;
// Tall enough for a 10px type line over a 14px identifier, and no taller: `place` fixes every centre,
// so height is the only lever on clearance. At 52 the committed store's document box and its `s1`
// spoke overlap by 6.7 units; 40 leaves 5.3 and still holds both lines.
const NODE_HEIGHT = 40;

function nodeWidth(id, kind) {
  return Math.max(72, id.length * ID_ADVANCE, kind.length * KIND_ADVANCE) + 2 * NODE_PAD;
}

// Every rectangle this drawing paints, measured the way it is painted: a centre plus the size it was
// given, so the clearance check below and the drawing itself cannot disagree.
function rect(cx, cy, width, height) {
  return {
    left: cx - width / 2, right: cx + width / 2,
    top: cy - height / 2, bottom: cy + height / 2,
  };
}

function nodeBox(cx, cy, width) {
  return rect(cx, cy, width, NODE_HEIGHT);
}

// Two boxes are clear when one axis leaves a gap between them: a short identifier beside a long one
// still reads as two boxes, and neither has to leave its seat to prove it. Two boxes need more room
// than a box and the word on the line beside it, which is why the gap is a parameter.
const NODE_GAP = 18;
const LABEL_GAP = 8;
// An edge's label is drawn at 14px mono with a 5px halo, above the line: these three numbers are its
// ink, and the ring below reserves the room they need before it draws anything.
const LABEL_HEIGHT = 14;
const LABEL_LIFT = 11;

function clear(a, b, gap) {
  return a.right + gap <= b.left || b.right + gap <= a.left ||
         a.bottom + gap <= b.top || b.bottom + gap <= a.top;
}

// The ring is an ellipse because a circle spends height the caption does not need; the ratio is the
// one the picture was always drawn with, kept as a number so the clearance check uses it too.
const SQUASH = 0.72;
const RING_START = 96;   // never inside the document box, whatever its identifier
const RING_STEP = 6;
const RING_MAX = 720;    // a bound, so a pathological row cannot spin; the caption is then the answer

// Where a line leaves a box on its way to another centre: the border, never the middle, so an edge
// stops under the box it names instead of crossing the identifier inside it.
function rim(cx, cy, width, towardX, towardY) {
  const dx = towardX - cx;
  const dy = towardY - cy;
  if (!dx && !dy) return { x: cx, y: cy };
  const scale = Math.min(dx ? width / 2 / Math.abs(dx) : Infinity,
                         dy ? NODE_HEIGHT / 2 / Math.abs(dy) : Infinity);
  return { x: cx + dx * scale, y: cy + dy * scale };
}

// One candidate ring: the document at the centre, one box per session at an equal slice of the ring,
// and the label each spoke carries in the space between the two boxes. Returned rather than drawn, so
// the search below can measure the ink before anything reaches the page.
function ringAt(docWidth, seats, start, radius, label) {
  const spokes = seats.map((seat, index) => {
    const angle = start + (index * Math.PI * 2) / seats.length;
    return {
      id: seat.id, width: seat.width,
      x: Math.cos(angle) * radius, y: Math.sin(angle) * radius * SQUASH,
    };
  });
  const nodes = [nodeBox(0, 0, docWidth), ...spokes.map((s) => nodeBox(s.x, s.y, s.width))];
  const labels = spokes.map((spoke) => {
    const from = rim(0, 0, docWidth, spoke.x, spoke.y);
    const to = rim(spoke.x, spoke.y, spoke.width, 0, 0);
    return {
      from, to,
      box: rect((from.x + to.x) / 2, (from.y + to.y) / 2 - LABEL_LIFT,
                label.length * ID_ADVANCE, LABEL_HEIGHT),
    };
  });
  return { spokes, nodes, labels };
}

// Every pair this drawing puts on one band, with the clearance that pair needs. A ring that satisfies
// all of them is one no box and no word can be read against another.
function readable(ink) {
  const pairs = [];
  for (let i = 0; i < ink.nodes.length; i += 1) {
    for (let j = i + 1; j < ink.nodes.length; j += 1) {
      pairs.push([ink.nodes[i], ink.nodes[j], NODE_GAP]);
    }
  }
  for (const label of ink.labels) {
    for (const node of ink.nodes) pairs.push([node, label.box, LABEL_GAP]);
    for (const other of ink.labels) {
      if (other !== label) pairs.push([label.box, other.box, LABEL_GAP]);
    }
  }
  return pairs.every(([a, b, gap]) => clear(a, b, gap));
}

// One document and the sessions the row lists around it. The document sits at the centre, because it
// is the thing every spoke points at: an earlier version moved it with the same hash that placed the
// spokes, and a hash that landed beside a spoke box made both unreadable. Seats are equal slices of
// the ring in an order each session's own hash fixes, so which box a session lands in never depends
// on the order the statement happened to collect them in.
//
// The radius is searched rather than fixed: the smallest ring whose ink is clear of itself wins, so a
// two-session document stays compact and a six-session one grows exactly as far as it has to.
function fanoutCluster(docId, sessions, label) {
  const docWidth = nodeWidth(docId, "Document");
  const seats = sessions
    .map((id) => ({ id, width: nodeWidth(id, "Session"), key: fnv1a("session:" + id) }))
    .sort((a, b) => (a.key < b.key ? -1 : a.key > b.key ? 1 :
                    a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  // The whole cluster is turned by one angle from the document's own id, so two documents are not
  // drawn as two copies of the same picture while every session keeps a seat that is stable.
  const start = ((fnv1a("doc:" + docId) % 3600) / 3600) * Math.PI * 2;
  let ink = ringAt(docWidth, seats, start, RING_START, label);
  for (let radius = RING_START; radius <= RING_MAX; radius += RING_STEP) {
    ink = ringAt(docWidth, seats, start, radius, label);
    if (readable(ink)) break;
  }
  return { doc: { id: docId, width: docWidth, x: 0, y: 0 }, ...ink };
}

// One box, two slots: the entity type small above, the identifier at full size below. That is the
// hierarchy a result row supports — the type is always known and an identifier only sometimes — so a
// node whose row carries no identifier draws its own label alone instead of inventing a second line.
function drawBox(group, x, y, width, kind, id) {
  const node = svgEl("g", { class: "node" });
  node.append(svgEl("rect", {
    x: (x - width / 2).toFixed(1), y: (y - NODE_HEIGHT / 2).toFixed(1),
    width: width.toFixed(1), height: NODE_HEIGHT,
  }));
  if (id) {
    node.append(svgEl("text", {
      class: "node-kind", x: x.toFixed(1), y: (y - 5).toFixed(1), "text-anchor": "middle",
    }, kind));
    node.append(svgEl("text", {
      class: "node-id", x: x.toFixed(1), y: (y + 13).toFixed(1), "text-anchor": "middle",
    }, id));
  } else {
    node.append(svgEl("text", {
      class: "node-id", x: x.toFixed(1), y: (y + 5).toFixed(1), "text-anchor": "middle",
    }, kind));
  }
  node.dataset.kind = kind;
  group.append(node);
}

function drawEdge(group, from, to, label, withArrow) {
  // The group carries the class the stylesheet selects. Without it the line and its label render in
  // the browser's defaults, which is how the first version of this page drew a black edge.
  const edge = svgEl("g", { class: "edge" });
  const attrs = {
    x1: from.x.toFixed(1), y1: from.y.toFixed(1), x2: to.x.toFixed(1), y2: to.y.toFixed(1),
  };
  if (withArrow) attrs["marker-end"] = "url(#path-arrow)";
  edge.append(svgEl("line", attrs));
  if (label) {
    edge.append(svgEl("text", {
      x: ((from.x + to.x) / 2).toFixed(1), y: ((from.y + to.y) / 2 - 8).toFixed(1),
    }, label));
  }
  group.append(edge);
}

// The viewBox is the drawing's own coordinate system and each renderer passes the band its shapes
// actually occupy: a fixed 640x340 box scaled to the container width turned a thin diagram into a
// speck inside a large empty figure. `meet` keeps the aspect ratio, so the band is never stretched.
// The drawing scales to the figure's width, so on a phone a 640-unit picture renders its 14-unit
// identifier at about six CSS pixels; below the stylesheet's minimum the figure owns its own
// horizontal scroll instead, exactly as the thirteen-column table does. Nothing is clipped and the
// labels stay legible. The `<figure>` and its `<figcaption>` already name the drawing, so the SVG
// carries no label of its own: one sentence, announced once.
function newCanvas(figure, viewBox) {
  const svg = svgEl("svg", {
    viewBox, preserveAspectRatio: "xMidYMid meet", "aria-hidden": "true", focusable: "false",
  });
  figure.append(el("div", { class: "figure-canvas" }, svg));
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
  const caption = records.map(pathSentence).join(" · ") +
    " — read left to right; every word here comes from the row";
  const boxWidth = 104;
  const pitch = 210;   // wide enough that a hop's label sits on the line, never against a box
  const lane = 116;    // vertical distance between path rows
  const band = 54 + Math.max(0, records.length - 1) * lane;
  // The band is a row's own ink and nothing else: 68 is the top of the hop label above the first row
  // and 122 the bottom edge of its box, so a one-row path does not float inside a tall empty figure.
  const svg = newCanvas(figure, "0 68 640 " + band);
  arrowDefs(svg);
  // Edges are painted before nodes, so a line ends under the box it points at instead of crossing it.
  const edgeLayer = svgEl("g", {});
  const nodeLayer = svgEl("g", {});
  svg.append(edgeLayer, nodeLayer);
  records.forEach((record, rowIndex) => {
    const chain = record.chain || [];
    const hops = record.edges || [];
    const y = 95 + rowIndex * lane;
    const startX = 320 - ((chain.length - 1) * pitch) / 2;
    let previous = null;
    chain.forEach((label, i) => {
      const x = startX + i * pitch;
      // The pattern binds the session first, so the row's own session_id belongs to node 0 and to no
      // other: every later node arrives as a label with no identifier, and pairing an invented one
      // with it would draw a node the store never returned.
      drawBox(nodeLayer, x, y, boxWidth, label, i === 0 ? record.session_id || "" : "");
      if (previous) {
        // The line runs border to border, so the arrowhead lands on the box and the label keeps the
        // whole gap between two boxes to itself. At the old 150-unit pitch that gap was 46 units and
        // the word "INFLUENCED" needed sixty, which is why it read as a smudge against the boxes.
        drawEdge(edgeLayer,
          { x: previous.x + boxWidth / 2 + 4, y },
          { x: x - boxWidth / 2 - 10, y },
          hops[i - 1] || "", true);
      }
      previous = { x, y };
    });
  });
  figure.append(el("figcaption", {}, caption));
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
  // The arrowhead is a shape, not a colour: its ink is the stylesheet's, like every other value here.
  marker.append(svgEl("path", { d: "M 0 0 L 10 5 L 0 10 z" }));
  defs.append(marker);
  svg.append(defs);
}

// Q2's row is an aggregate, so the picture shows exactly what the row carries and nothing else: the
// document, the sessions it lists, and a caption that spends the counts the row returned.
function fanoutSentence(row) {
  const sessions = [...(row.sessions || [])].sort();
  return row.document_id + ": " + sessions.length + " " + plural(sessions.length, "session") + ", " +
         row.chunk_count + " " + plural(row.chunk_count, "chunk") + ", " +
         row.influenced_decisions + " " + plural(row.influenced_decisions, "influenced decision");
}

const FIGURE_PAD = 20;   // clearance between a box and the band's own edge
const CLUSTER_GUTTER = 48;

function renderFanout(figure, rows) {
  if (!rows.length) {
    figure.append(el("p", { class: "empty" }, "no rows — the committed store answers nothing for this document"));
    return;
  }
  const caption = rows.map(fanoutSentence).join(" · ") +
    " — every node and edge comes from one result row; each session sits at its own angle on a ring " +
    "widened until no two boxes overlap";
  // Each row is its own picture and they are laid side by side: the parameter answers one document,
  // but two rows must never be drawn on top of each other, exactly as two boxes in one cluster never
  // are.
  let cursor = 0;
  const clusters = rows.map((row) => {
    const cluster = fanoutCluster(row.document_id, [...(row.sessions || [])].sort(), "READ");
    const boxes = [nodeBox(cluster.doc.x, cluster.doc.y, cluster.doc.width),
                   ...cluster.spokes.map((s) => nodeBox(s.x, s.y, s.width))];
    const minX = Math.min(...boxes.map((b) => b.left));
    const maxX = Math.max(...boxes.map((b) => b.right));
    const shift = cursor - minX + FIGURE_PAD;
    cursor += maxX - minX + 2 * FIGURE_PAD + CLUSTER_GUTTER;
    return { cluster, shift };
  });
  // The band is the ink the boxes actually occupy, measured: a fixed viewBox either shrank a small
  // fan-out into a corner or clipped a wide one once a ring had to grow.
  const drawn = clusters.flatMap(({ cluster, shift }) =>
    [nodeBox(cluster.doc.x + shift, cluster.doc.y, cluster.doc.width),
     ...cluster.spokes.map((s) => nodeBox(s.x + shift, s.y, s.width))]);
  const left = Math.min(...drawn.map((b) => b.left)) - FIGURE_PAD;
  const top = Math.min(...drawn.map((b) => b.top)) - FIGURE_PAD;
  const width = Math.max(...drawn.map((b) => b.right)) + FIGURE_PAD - left;
  const height = Math.max(...drawn.map((b) => b.bottom)) + FIGURE_PAD - top;
  const svg = newCanvas(figure,
    `${left.toFixed(1)} ${top.toFixed(1)} ${width.toFixed(1)} ${height.toFixed(1)}`);
  // Edges are painted before nodes, so a spoke's line ends under the box instead of crossing it.
  const edgeLayer = svgEl("g", {});
  const nodeLayer = svgEl("g", {});
  svg.append(edgeLayer, nodeLayer);
  for (const { cluster, shift } of clusters) {
    const docX = cluster.doc.x + shift;
    const docY = cluster.doc.y;
    drawBox(nodeLayer, docX, docY, cluster.doc.width, "Document", cluster.doc.id);
    for (const spoke of cluster.spokes) {
      const spokeX = spoke.x + shift;
      drawBox(nodeLayer, spokeX, spoke.y, spoke.width, "Session", spoke.id);
      // No arrowhead: the row asserts that a session read this document, and drawing a direction here
      // would claim an order the aggregate cannot support.
      drawEdge(edgeLayer,
        rim(docX, docY, cluster.doc.width, spokeX, spoke.y),
        rim(spokeX, spoke.y, spoke.width, docX, docY), "READ");
    }
  }
  figure.append(el("figcaption", {}, caption));
}

// ---------------------------------------------------------------- wiring

async function loadQueries() {
  const response = await fetch("queries.json", { cache: "no-store" });
  if (!response.ok) throw new Error("cannot load queries.json (HTTP " + response.status + ")");
  return response.json();
}

// The option lists are the store's and never the page's: an id a reader may bind is one the
// committed bundle actually holds, and a copy carried here would rot the day a trace is rebuilt
// (DESIGN.md §5). The preset declaration is the single place that says which list a parameter reads.
const CHOICE_LISTS = [
  ...new Set(Object.values(PRESETS).filter((preset) => preset.param).map((preset) => preset.param.choices)),
];

async function loadChoices() {
  const { fields, values } = await runStatement(state.queries["q0_ids"], {});
  // Named access, as everywhere else: the column order a RETURN happens to emit is not a contract.
  const row = values.length ? Object.fromEntries(fields.map((name, i) => [name, values[0][i]])) : {};
  const choices = {};
  for (const name of CHOICE_LISTS) {
    // Sorted here and only here: `collect(DISTINCT ...)` order is not a contract
    // (queries/README.md), so an unsorted dropdown would reshuffle between two reloads of one store.
    choices[name] = (row[name] || []).map(String).sort();
  }
  return choices;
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
  // The state is a word first and a fill second, so the banner is legible in one colour and to a
  // reader who cannot see the fill at all.
  banner.append(el("p", { class: "lead" }, bad ? "Failure" : "Notice"));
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
  const choices = state.choices[spec.choices] || [];
  // A dropdown and not a text box: `d10` is not something a reader guesses from a page that never
  // names it, and a typed identifier that does not exist answers with an empty table instead of a
  // reason. Changing the selection runs the panel, so the drawing follows the choice.
  const select = el("select", { id: "param-" + spec.name });
  if (choices.length) {
    for (const choice of choices) select.append(el("option", { value: choice }, choice));
    if (choices.includes(spec.prefer)) select.value = spec.prefer;
  } else {
    // No ids is not a control: it says so in the field's place, and `Run` goes inert with it,
    // rather than offering a box that cannot be operated.
    select.append(el("option", { value: "" }, "no " + spec.label + " in the store"));
    select.disabled = true;
  }
  select.addEventListener("change", () => void render());
  host.append(el("label", {}, spec.label, select));
  const run = el("button", { type: "button", id: "run" }, "Run");
  run.disabled = choices.length === 0;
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
  const started = performance.now();
  let rowsSeen = 0;
  try {
    if (preset.param) {
      const control = document.getElementById("param-" + preset.param.name);
      const chosen = control ? control.value : "";
      // An unbound `$name` is an empty match on the engine side, so running with nobody's choice
      // would paint an empty table where a reason belongs (src/autopsy/queries.py refuses the same
      // silence for the CLI path).
      if (!chosen) {
        throw new Error(state.choicesNote ||
          "no " + preset.param.label + " to bind: the committed store offers none for this parameter.");
      }
      params[preset.param.name] = chosen;
    }
    for (const step of preset.steps) {
      // The statement is named before it runs, and the count of what it returned is appended after:
      // a number on this page exists only once a response has carried it.
      const head = el("header", { class: "step-head" },
        el("h2", {}, step.title),
        el("p", { class: "step-src" }, "queries/" + step.query + ".cypher"));
      output.append(head);
      const { fields, values } = await runStatement(state.queries[step.query], params);
      rowsSeen += values.length;
      head.append(el("p", { class: "step-rows" }, values.length + " " + plural(values.length, "row")));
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
    const selected = button.dataset.preset === name;
    button.classList.toggle("active", selected);
    // The class paints the selection and `aria-current` states it, so the active investigation is
    // never a hue a reader has to interpret.
    if (selected) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  }
  renderParams();
  void render();
}

async function main() {
  state.queries = await loadQueries();
  try {
    state.choices = await loadChoices();
  } catch (error) {
    // The endpoint is the only source of a valid id, so this is not fatal: the control renders
    // inert and the reason is kept for the reader, who would otherwise just see an empty dropdown.
    state.choicesNote = error.message;
  }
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
