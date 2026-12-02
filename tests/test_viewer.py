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
from pathlib import Path

import pytest

VIEWER = Path("viewer")
QUERIES = Path("queries")

STATEMENTS = ("q1a_evidence", "q1b_chain", "q2_fanout", "q3_uncovered")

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


def test_embedded_set_is_exactly_the_four_statements() -> None:
    embedded = json.loads((VIEWER / "queries.json").read_text(encoding="utf-8"))
    assert tuple(embedded) == STATEMENTS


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
    for name in ("app.js", "index.html", "styles.css"):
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
