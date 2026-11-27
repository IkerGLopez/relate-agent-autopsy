"""The field-level sanitization contract of `DESIGN.md` §4.5.

The two classes are asymmetric on purpose, and these tests pin the asymmetry
rather than the implementation:

- a **secret-shaped key** is *redacted* — the key stays, the value becomes
  `[REDACTED]`, because "a key was used here" is worth keeping as forensics;
- a **secret-shaped value** or a **personal datum** *refuses the file* — a
  personal datum has no forensic value in this project and cannot be un-leaked
  on a public repository (constitution §VI).

DoD 2 of M1 asks for the failing-then-passing witness, so the planted fixture
test below states both halves explicitly: the raw document violates the
contract, and the scrubbed document does not.
"""

from __future__ import annotations

from typing import Any

import pytest

from autopsy.sanitize import REDACTED, SanitizationError, require_clean, scan, scrub
from tests.support import sample_trace_document


def _kinds(document: Any) -> list[tuple[str, str]]:
    return [(finding.path, finding.kind) for finding in scan(document)]


def test_a_planted_token_fails_first_and_passes_after_the_scrubber_runs() -> None:
    # The whole point of §4.5 in one test: the fixture as produced is refused,
    # and the same fixture after the scrubber runs is accepted.
    planted = {"steps": [{"args": {"api_key": "sk-" + "a" * 24}}]}

    with pytest.raises(SanitizationError) as refused:
        require_clean(planted)

    assert refused.value.findings[0].path == "steps[0].args.api_key"

    scrubbed = scrub(planted)

    assert scrubbed == {"steps": [{"args": {"api_key": REDACTED}}]}
    assert scan(scrubbed) == ()
    require_clean(scrubbed)


def test_a_secret_shaped_key_is_redacted_and_the_key_is_kept() -> None:
    document = {
        "api_key": "plain-value",
        "API-KEY": "plain-value",
        "access_token": "plain-value",
        "client_secret": "plain-value",
        "password": "plain-value",
        "passwd": "plain-value",
        "bearer": "plain-value",
        "credential": "plain-value",
        "Authorization": "plain-value",
        "author": "kept",
    }

    scrubbed = scrub(document)

    for key in document:
        expected = "kept" if key == "author" else REDACTED
        assert scrubbed[key] == expected, key


def test_a_secret_shaped_key_redacts_whatever_the_value_is() -> None:
    # A nested object under a credential key is still a credential; leaving it
    # readable because it is not a string would leak exactly what the rule
    # exists to hide.
    scrubbed = scrub({"token": {"refresh": "abc", "scope": ["read"]}})

    assert scrubbed == {"token": REDACTED}


@pytest.mark.parametrize(
    "value",
    [
        "sk-" + "A1b2" * 5,
        "ghp_" + "a" * 24,
        "AKIA" + "ABCDEFGHIJ012345",
        "xoxb-1234567890-abcdefghij",
    ],
)
def test_a_secret_shaped_value_is_refused(value: str) -> None:
    with pytest.raises(SanitizationError) as raised:
        scrub({"note": value})

    assert raised.value.findings[0].path == "note"
    assert raised.value.findings[0].kind == "secret"
    # The reporter never echoes the suspected secret: a message that prints it
    # has just written the secret to a log.
    assert value not in str(raised.value)


@pytest.mark.parametrize(
    "value",
    [
        "write to someone@example.com",
        "4111 1111 1111 1111",
        "4111111111111111",
        "1234567890123456789",
        "+34911223344",
    ],
)
def test_personal_data_is_refused(value: str) -> None:
    # Refusal, not redaction: the trace is not written at all, because a datum
    # that reaches a public commit cannot be taken back.
    with pytest.raises(SanitizationError) as raised:
        scrub({"note": value})

    assert raised.value.findings[0].path == "note"
    assert raised.value.findings[0].kind == "personal"


def test_every_refusal_is_reported_together() -> None:
    document = {
        "steps": [
            {"args": {"contact": "someone@example.com"}},
            {"result_summary": "token sk-" + "b" * 24},
        ]
    }

    with pytest.raises(SanitizationError) as raised:
        scrub(document)

    assert [(finding.path, finding.kind) for finding in raised.value.findings] == [
        ("steps[0].args.contact", "personal"),
        ("steps[1].result_summary", "secret"),
    ]


def test_a_secret_key_wins_over_the_value_class() -> None:
    # Declared precedence: an email-shaped password is a credential, and
    # redacting it is both safe and faithful. The key is the more specific
    # classification, so it decides the outcome.
    assert scrub({"password": "someone@example.com"}) == {"password": REDACTED}

    with pytest.raises(SanitizationError):
        scrub({"contact": "someone@example.com"})


def test_the_scrubber_is_idempotent() -> None:
    document = {"api_key": "sk-" + "c" * 24, "session": {"title": "Refunds"}}

    once = scrub(document)

    assert scrub(once) == once


def test_a_clean_trace_is_returned_unchanged() -> None:
    # Nothing the project deliberately writes into a trace — sha256 digests,
    # step ids, refund amounts, EUR amounts — may trip a pattern.
    document = sample_trace_document()

    assert scrub(document) == document
    assert scan(document) == ()


def test_a_digest_is_not_mistaken_for_a_card_number() -> None:
    # A 64-character hex digest can contain a 13-digit run by chance. Refusing
    # our own `text_sha256` on that coincidence would make the contract
    # unusable, so a digest is recognised as machine output, not as a datum.
    digest = "sha256:" + "ab12cd34" * 8
    assert scan({"text_sha256": digest}) == ()
    assert scan({"text_sha256": "sha256:" + "1" * 64}) == ()


def test_a_bare_sidecar_text_is_scrubbed_too() -> None:
    # DESIGN.md §4.1: sidecars are subject to the same sanitizer. A sidecar has
    # no keys, so only the value classes can apply to it.
    assert scan("the runbook allows 4800 EUR") == ()

    with pytest.raises(SanitizationError) as raised:
        scrub("reply to someone@example.com")

    assert raised.value.findings[0].path == "<root>"


def test_the_error_names_every_offending_path() -> None:
    with pytest.raises(SanitizationError) as raised:
        scrub({"note": "someone@example.com", "other": "xoxp-1234567890ab"})

    message = str(raised.value)

    assert "note" in message
    assert "other" in message
