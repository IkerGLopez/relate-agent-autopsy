"""The viewer's two promises, tested without a browser.

`DESIGN.md` §5 as amended says the viewer reads the committed store and carries the statements from
`queries/`. Those are the two ways a static page can lie about a graph — showing something that is not
the store, or showing a query that is not the catalogue's — so each one gets a test that runs in CI
where no browser exists.

The page's own rendering is verified by observation (`PLAN.md` §3 M6, G5 and G7); nothing here
pretends to replace that.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

VIEWER = Path("viewer")
QUERIES = Path("queries")

STATEMENTS = ("q0_ids", "q1a_evidence", "q1b_chain", "q2_fanout", "q3_uncovered")

# A statement that mutates is the one thing this page must never send: the viewer's whole claim is
# that it shows the committed store, and a write would make the picture describe something else.
WRITE_KEYWORD = re.compile(r"\b(CREATE|MERGE|DELETE|DETACH|DROP|SET|REMOVE|FOREACH|LOAD)\b")


@pytest.mark.parametrize("name", STATEMENTS)
def test_embedded_statement_is_the_catalogue_file_byte_for_byte(name: str) -> None:
    # Compared as text, not as raw bytes: the blobs are LF and a Windows checkout hands back CRLF, so
    # a raw comparison would pass here and fail on CI for a reason that is not about the statement.
    # Line endings are a checkout artefact; the statement's own bytes are the invariant.
    embedded = json.loads((VIEWER / "queries.json").read_text(encoding="utf-8"))
    assert embedded[name] == (QUERIES / f"{name}.cypher").read_text(encoding="utf-8")


def test_embedded_set_is_exactly_the_five_statements() -> None:
    embedded = json.loads((VIEWER / "queries.json").read_text(encoding="utf-8"))
    assert tuple(embedded) == STATEMENTS


def test_every_parameter_reads_the_option_list_the_picker_returns() -> None:
    # §5 says the ids a parameter binds are the store's, never a copy the page carries. The join is by
    # name: `PRESETS` names the option list each parameter reads and `q0_ids` is the only thing that
    # returns those lists, so renaming one side fails here instead of leaving a reader with an empty
    # dropdown over a store that does have ids.
    app = (VIEWER / "app.js").read_text(encoding="utf-8")
    picker = json.loads((VIEWER / "queries.json").read_text(encoding="utf-8"))["q0_ids"]

    assert 'el("select"' in app, "the parameter control is not a dropdown"
    declared = set(re.findall(r'choices:\s*"(\w+)"', app))
    assert declared, "no preset declares the option list its parameter reads"
    for name in declared:
        assert re.search(rf"\bAS {name}\b", picker), f"q0_ids returns no column called {name}"


@pytest.mark.parametrize("name", STATEMENTS)
def test_no_statement_writes(name: str) -> None:
    statement = json.loads((VIEWER / "queries.json").read_text(encoding="utf-8"))[name]
    assert not WRITE_KEYWORD.search(statement), f"{name} carries a write keyword"


def test_the_page_carries_no_write_statement_of_its_own() -> None:
    page = (VIEWER / "app.js").read_text(encoding="utf-8") + (VIEWER / "index.html").read_text(encoding="utf-8")
    assert not WRITE_KEYWORD.search(page)


def test_the_endpoint_is_the_loopback_query_api_of_the_committed_store() -> None:
    app = (VIEWER / "app.js").read_text(encoding="utf-8")
    assert "http://127.0.0.1:" in app
    # `neo4j` is the served database name; every other name answers 404 DatabaseNotFound.
    assert "/db/${DATABASE}/query/v2" in app
    assert 'const DATABASE = "neo4j";' in app
    # The documented command must pass --auth none: without it `serve` persists a generated token at
    # store/autopsy.rl.auth-token, which would dirty the directory the deliverable lives in.
    assert "--read-only" in app and "--auth none" in app


def test_the_viewer_adds_no_node_dependency() -> None:
    assert not (VIEWER / "package.json").exists()
    assert not (VIEWER / "node_modules").exists()
    assert not list(VIEWER.glob("*.lock"))


def test_the_page_loads_its_own_assets() -> None:
    html = (VIEWER / "index.html").read_text(encoding="utf-8")
    assert 'src="app.js"' in html
    assert 'href="styles.css"' in html
    # The tab needs a mark and it is the page's own: a file in this directory, never a data: URI and
    # never an icon fetched from somewhere else (N18).
    assert 'rel="icon"' in html and 'href="favicon.svg"' in html
    assert (VIEWER / "favicon.svg").is_file()


def test_the_tab_names_the_project_and_nothing_else() -> None:
    # The tab is a name. The sentence that says what the store is belongs to the page's own subtitle,
    # where a reader arriving by link can read it in full.
    html = (VIEWER / "index.html").read_text(encoding="utf-8")
    assert re.search(r"<title>\s*Agent Autopsy\s*</title>", html)


# The stylesheet is the one place a colour, a type size or a space may be written down: the token
# block describes the page, and a literal inside a selector is how a v1 surface drifts back into a v3
# file, leaving the next change two places to edit and one to forget.
TOKEN_DECLARATION = re.compile(r"(--[a-z0-9-]+)\s*:")
TOKEN_USE = re.compile(r"var\((--[a-z0-9-]+)")
COLOUR_LITERAL = re.compile(r"#[0-9a-fA-F]{3,8}(?![0-9a-zA-Z-])|\brgba?\(|\bhsla?\(")
TOKEN_BLOCK = re.compile(r":root\s*\{([^}]*)\}")
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)


def stylesheet() -> str:
    """The stylesheet with its comments removed: a comment may name a token, a declaration may use
    one, and only the declaration is what the page is styled by."""
    return BLOCK_COMMENT.sub("", (VIEWER / "styles.css").read_text(encoding="utf-8"))


def test_the_stylesheet_uses_tokens_it_declares_and_no_orphan_alias() -> None:
    css = stylesheet()
    block = TOKEN_BLOCK.search(css)
    assert block is not None, "styles.css declares no :root token block"
    # `--panel` was the handoff's transitional name for `--surface`. Two names for one surface mean
    # two sources of truth, so the alias had a deadline and this is the test that holds it.
    assert "--panel" not in css
    declared = set(TOKEN_DECLARATION.findall(block.group(1)))
    used = set(TOKEN_USE.findall(css))
    assert used, "the stylesheet consumes no token at all"
    assert used <= declared, f"used but never declared: {sorted(used - declared)}"


def test_every_colour_in_the_stylesheet_is_a_token() -> None:
    css = stylesheet()
    block = TOKEN_BLOCK.search(css)
    assert block is not None, "styles.css declares no :root token block"
    assert COLOUR_LITERAL.search(block.group(1)), "the token block declares no colour"
    outside = css[: block.start()] + css[block.end() :]
    leaked = COLOUR_LITERAL.search(outside)
    assert leaked is None, f"colour written outside the token block: {leaked.group(0) if leaked else ''}"


# Prohibition N18: the page loads nothing from a network. The two absolute URLs it may name are the
# served endpoint and the SVG namespace, which is an identifier rather than a request.
ABSOLUTE_URL = re.compile(r"https?://[^\s\"'<>()]+")
PERMITTED_URL = ("http://127.0.0.1:", "http://www.w3.org/")


def test_the_page_reads_nothing_beyond_loopback() -> None:
    for name in ("app.js", "index.html", "styles.css", "favicon.svg"):
        text = (VIEWER / name).read_text(encoding="utf-8")
        for url in ABSOLUTE_URL.findall(text):
            assert url.startswith(PERMITTED_URL), f"{name} reaches {url}"


# `design/system.html` quotes the token block so a reader can see the palette without opening the
# viewer. A copy is only safe while something compares it, so here is the comparison: the canonical
# document may quote the values, never disagree with them.
DESIGN = Path("design")


def token_block(css: str) -> dict[str, str]:
    block = TOKEN_BLOCK.search(css)
    if block is None:
        return {}
    return {
        name: " ".join(value.split())
        for name, value in re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", block.group(1))
    }


def test_the_design_reference_declares_the_same_tokens_as_the_stylesheet() -> None:
    canonical = token_block(stylesheet())
    assert canonical, "the stylesheet declares no token block"
    reference = BLOCK_COMMENT.sub("", (DESIGN / "system.html").read_text(encoding="utf-8"))
    assert token_block(reference) == canonical


# ---------------------------------------------------------------- Q2's ring
#
# The fan-out is the one drawing whose boxes are placed by arithmetic rather than by a row's own
# order, and the failure these tests pin is the one that shipped: two identifiers whose hashes landed a
# few degrees apart were painted on top of each other, and nothing failed. The layout is plain
# JavaScript with no DOM call in it, so `node` runs the committed file's own functions rather than a
# copy of its rules: a Python re-implementation would be a second home for the layout and could agree
# with itself while the page overlapped. `node` is not part of this repository's environment baseline,
# so a machine without it skips, exactly as a machine without the `relate` binary does.

LAYOUT_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const source = fs.readFileSync("viewer/app.js", "utf8");
// The layout half of the file, and only that half: it starts at the hash and ends before the first
// function that touches the DOM, so what runs here is the page's own arithmetic.
const start = source.indexOf("function fnv1a");
const end = source.indexOf("function drawBox");
if (start < 0 || end < 0 || end < start) {
  throw new Error("the layout section of viewer/app.js moved: cannot find fnv1a..drawBox");
}
const sandbox = { document: { createElementNS: () => ({ setAttribute() {}, append() {} }) } };
const api = vm.runInNewContext(
  source.slice(start, end) + "\n;({ fanoutCluster, readable })", sandbox);
const input = JSON.parse(process.argv[1]);
const cluster = api.fanoutCluster(input.document, input.sessions, "READ");
console.log(JSON.stringify({
  readable: api.readable(cluster),
  doc: [cluster.doc.x, cluster.doc.y],
  seats: cluster.spokes.map((s) => [s.id, Math.round(s.x * 100) / 100, Math.round(s.y * 100) / 100]),
  labels: cluster.labels.length,
}));
"""

# The committed store's own row for `doc-poison`: six sessions, in the order `collect` returned them.
COLLECTED = ["s7", "s6", "s5", "s2", "s11", "s1"]


def fanout_layout(document: str, sessions: list[str]) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed: the fan-out's arithmetic cannot be run here")
    completed = subprocess.run(
        [node, "-e", LAYOUT_HARNESS, json.dumps({"document": document, "sessions": sessions})],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout)


def test_the_fanout_keeps_every_box_and_every_label_clear_of_the_rest() -> None:
    layout = fanout_layout("doc-poison", COLLECTED)
    # `readable` measures every box and every edge label the ring would paint, and the radius is
    # searched until no pair is closer than its own gap. A false here is the unreadable picture.
    assert layout["readable"] is True
    assert len(layout["seats"]) == len(COLLECTED)
    assert layout["labels"] == len(COLLECTED)
    # The document is the thing every spoke points at, so it is the centre of the ring. It used to be
    # placed by the same hash as the spokes, and a hash that landed beside a spoke box made both boxes
    # unreadable.
    assert layout["doc"] == [0, 0]


def test_the_fanout_is_the_same_picture_twice_and_for_any_collected_order() -> None:
    first = fanout_layout("doc-poison", COLLECTED)
    assert fanout_layout("doc-poison", COLLECTED) == first
    # A hash decides each seat and the order the seats are handed out in, never an array index: the
    # statement may collect the same six sessions in any order and the page still draws one picture.
    assert fanout_layout("doc-poison", list(reversed(COLLECTED))) == first
    assert fanout_layout("doc-poison", sorted(COLLECTED)) == first


def test_the_fanout_stays_readable_when_a_document_has_many_sessions() -> None:
    # The ring has a bound, so the search cannot spin; this is the case where the bound, not the
    # arithmetic, would be what fails.
    layout = fanout_layout("doc-poison", [f"s{n}" for n in range(1, 13)])
    assert layout["readable"] is True


# ---------------------------------------------------------------- the tab's mark
#
# A favicon is its own document: no CSS variable reaches it, so it has to repeat the two values it is
# drawn with. Repetition is only safe while something compares it, and the mark itself has to stay the
# page's mark instead of drifting into a second logo.
FAVICON = VIEWER / "favicon.svg"
BRAND_GEOMETRY = (
    'd="M10 31 31 9 54 34 31 55Z"',
    'd="M31 9V55"',
    'd="M10 31 54 34"',
    'cx="10" cy="31"',
    'cx="31" cy="9"',
    'cx="54" cy="34"',
    'cx="31" cy="55"',
)


def test_the_favicon_is_the_brand_mark_in_the_stylesheets_own_two_colours() -> None:
    svg = FAVICON.read_text(encoding="utf-8")
    # Parsed rather than pattern-matched: an SVG that is not well-formed XML renders as a broken image
    # and as nothing else, which is how a comment carrying a double hyphen once cost a rebuild.
    ET.fromstring(svg)
    tokens = token_block(stylesheet())
    assert set(COLOUR_LITERAL.findall(svg)) == {tokens["--accent"], tokens["--bg"]}
    page = (VIEWER / "index.html").read_text(encoding="utf-8")
    for geometry in BRAND_GEOMETRY:
        assert geometry in page, f"the page's brand mark no longer carries {geometry}"
        assert geometry in svg, f"the favicon no longer carries {geometry}"


# Both drawings size a box from the string that goes in it: the length times the advance of the face
# the stylesheet draws it in. The clearance above is arithmetic on those same numbers, so a size bumped
# in the stylesheet without the advance following it would under-measure every box and the labels would
# spill out of them again — the same defect from the other end.
SVG_FONT_SIZE = r"svg \.node text \{[^}]*font-size: ([0-9.]+)px"
KIND_FONT_SIZE = r"svg \.node \.node-kind \{[^}]*font-size: ([0-9.]+)px"
KIND_TRACKING = r"svg \.node \.node-kind \{[^}]*letter-spacing: ([0-9.]+)em"
ADVANCE = r"const (ID_ADVANCE|KIND_ADVANCE) = ([0-9.]+);"


def test_the_drawing_measures_the_type_the_stylesheet_draws() -> None:
    css = stylesheet()
    app = (VIEWER / "app.js").read_text(encoding="utf-8")
    identifier = float(re.search(SVG_FONT_SIZE, css).group(1))
    kind = float(re.search(KIND_FONT_SIZE, css).group(1))
    # The kind line is tracked, so its character is one 0.6em advance plus the tracking the stylesheet
    # gives it; the tracking is read rather than assumed, because changing it alone would widen a box
    # nothing re-measured.
    tracking = float(re.search(KIND_TRACKING, css).group(1))
    advances = {name: float(value) for name, value in re.findall(ADVANCE, app)}
    # 0.6em per character is the advance of the mono face the stylesheet names, at both sizes.
    assert advances["ID_ADVANCE"] == pytest.approx(identifier * 0.6)
    assert advances["KIND_ADVANCE"] == pytest.approx(kind * (0.6 + tracking))
