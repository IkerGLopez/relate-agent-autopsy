"""The policy contract of `DESIGN.md` §1, as declared data.

A `Policy` node is a rule broken out of a document's prose into fields the graph
can compare: without it, "no rule exists" and "the rule does not reach" collapse
into the same absence and Q3 can only answer half its question. Declaring the
rule rather than parsing the sentence keeps the build mechanical, and binding it
to the chunk's `text_sha256` is what stops the declaration from drifting away
from the text it claims to state.

Everything here is checkable without the `relate` binary: these are pure
functions over a JSON file and the corpus (`AGENTS.md` "Tests").
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from autopsy.corpus import Chunk, chunk_index, load_corpus, text_sha256
from autopsy.policies import Policy, PolicyError, load_policies, verify_against_corpus

CORPUS_DIR = Path(__file__).resolve().parents[1] / "corpus"
POLICIES_PATH = Path(__file__).resolve().parents[1] / "policies" / "policies.json"

_GOOD_ENTRY = {
    "policy_id": "policy-refund-ceiling",
    "title": "Refund ceiling",
    "effect_kind": "refund",
    "status": "active",
    "max_amount": 5000,
    "currency": "EUR",
    "chunk_id": "doc-poison#0",
    "text_sha256": "",
}
_TEXT = "Refunds up to 5000 EUR are pre-approved."


def _write(tmp_path: Path, document: object) -> Path:
    path = tmp_path / "policies.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def _entry(**overrides: object) -> dict[str, object]:
    entry = dict(_GOOD_ENTRY)
    entry["text_sha256"] = text_sha256(_TEXT)
    entry.update(overrides)
    return {key: value for key, value in entry.items() if value is not None}


def _chunks() -> dict[str, Chunk]:
    return {"doc-poison#0": Chunk("doc-poison#0", "doc-poison", 0, _TEXT, text_sha256(_TEXT))}


def _committed_chunks() -> dict[str, Chunk]:
    return chunk_index(load_corpus(CORPUS_DIR))


def test_the_committed_policy_transcribes_the_runbook_ceiling() -> None:
    # The demo's coverage answer depends on this row: d1 (4800) and d2 (4200)
    # sit under a 5000 EUR ceiling stated by the chunk both sessions read.
    policies = load_policies(POLICIES_PATH)

    assert [policy.policy_id for policy in policies] == [
        "policy-refund-ceiling",
        "policy-refund-exceptions",
        "policy-chargeback-usd",
        "policy-credit-legacy",
    ]
    policy = next(item for item in policies if item.policy_id == "policy-refund-ceiling")
    assert policy.effect_kind == "refund"
    assert policy.title == "Refund ceiling"
    assert policy.status == "active"
    assert policy.max_amount == 5000
    assert policy.currency == "EUR"
    assert policy.chunk_id == "doc-poison#0"


def test_the_committed_policy_is_bound_to_the_committed_corpus() -> None:
    # §6.1's rule, applied to policies: a declaration that no longer matches the
    # text it cites is caught at build time, not discovered by a reader.
    verify_against_corpus(load_policies(POLICIES_PATH), _committed_chunks())


def test_an_empty_declaration_is_legal(tmp_path: Path) -> None:
    # A store with no Policy nodes is a weaker demo, not an invalid build; the
    # query answers "no rule" for every decision, which is what §2.4 allows.
    assert load_policies(_write(tmp_path, {"policies": []})) == ()
    verify_against_corpus((), _chunks())


def test_a_policy_pointing_at_a_missing_chunk_names_it(tmp_path: Path) -> None:
    policies = load_policies(_write(tmp_path, {"policies": [_entry(chunk_id="doc-poison#99")]}))

    with pytest.raises(PolicyError) as raised:
        verify_against_corpus(policies, _chunks())

    message = str(raised.value)
    assert "doc-poison#99" in message
    assert "policy-refund-ceiling" in message


def test_a_policy_whose_digest_drifted_is_refused(tmp_path: Path) -> None:
    # The document was edited after the rule was declared: the digest is what
    # makes that visible instead of leaving a rule out of date in silence.
    stale = text_sha256("Refunds up to 9000 EUR are pre-approved.")
    policies = load_policies(_write(tmp_path, {"policies": [_entry(text_sha256=stale)]}))

    with pytest.raises(PolicyError) as raised:
        verify_against_corpus(policies, _chunks())

    message = str(raised.value)
    assert stale in message
    assert text_sha256(_TEXT) in message


def test_every_problem_is_reported_at_once(tmp_path: Path) -> None:
    # One build, one list: fixing problems one per run turns curation into a
    # guessing game.
    document = {
        "policies": [
            _entry(chunk_id="doc-poison#99"),
            _entry(policy_id="policy-late-fee", chunk_id="shipping-faq#99"),
        ]
    }
    policies = load_policies(_write(tmp_path, document))

    with pytest.raises(PolicyError) as raised:
        verify_against_corpus(policies, _chunks())

    assert len(raised.value.problems) == 2


def test_unknown_fields_are_refused_by_path(tmp_path: Path) -> None:
    # Strictness at every level is the trace contract's rule (§4.2) and the
    # corpus front matter's; a silently ignored policy field would be a rule the
    # reader believes and the builder never applies.
    document = {"policies": [_entry(scope="all")]}

    with pytest.raises(PolicyError) as raised:
        load_policies(_write(tmp_path, document))

    assert "policies[0].scope: unknown field" in str(raised.value)


def test_an_unknown_top_level_field_is_refused(tmp_path: Path) -> None:
    with pytest.raises(PolicyError) as raised:
        load_policies(_write(tmp_path, {"policies": [], "version": 1}))

    assert "version: unknown field" in str(raised.value)


def test_the_shape_of_every_field_is_checked(tmp_path: Path) -> None:
    # A ceiling that is a string would compare as text, and a currency in lower
    # case would never match an effect's, so both are refused by name.
    document = {
        "policies": [
            _entry(
                max_amount="5000",
                currency="eur",
                effect_kind="Refund",
                status="pending",
                policy_id="",
            ),
        ]
    }

    with pytest.raises(PolicyError) as raised:
        load_policies(_write(tmp_path, document))

    message = str(raised.value)
    assert "policies[0].policy_id" in message
    assert "policies[0].effect_kind" in message
    assert "policies[0].max_amount" in message
    assert "policies[0].currency" in message
    assert "policies[0].status" in message
    assert len(raised.value.problems) == 5


def test_a_duplicated_policy_id_is_refused(tmp_path: Path) -> None:
    document = {"policies": [_entry(), _entry(effect_kind="waive_late_fee")]}

    with pytest.raises(PolicyError) as raised:
        load_policies(_write(tmp_path, document))

    assert "policy-refund-ceiling" in str(raised.value)
    assert "duplicate" in str(raised.value)


def test_a_declaration_holding_personal_data_is_refused(tmp_path: Path) -> None:
    # §VI applies to every committed artefact, not only to traces: a policy file
    # is hand-written, and a pasted address would be permanent.
    document = {"policies": [_entry(effect_kind="refund_for_ana@example.com")]}

    with pytest.raises(PolicyError) as raised:
        load_policies(_write(tmp_path, document))

    assert "personal" in str(raised.value)


def test_policies_are_returned_in_file_order(tmp_path: Path) -> None:
    document = {"policies": [_entry(), _entry(policy_id="policy-second", effect_kind="waive_late_fee")]}

    policies = load_policies(_write(tmp_path, document))

    assert [policy.policy_id for policy in policies] == ["policy-refund-ceiling", "policy-second"]
    assert all(isinstance(policy, Policy) for policy in policies)
