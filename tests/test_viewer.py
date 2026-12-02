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
