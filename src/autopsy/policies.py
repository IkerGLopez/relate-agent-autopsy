"""A `Policy` is a rule declared as data, and bound to the text that states it.

`DESIGN.md` §1 gives `Policy` a `policy_id`, a `STATED_IN` edge to exactly one
chunk, and `AUTHORIZES` edges to the decisions it governs — but the trace format
has no policy step (§4.3), so the rule has to enter the build from somewhere
else. This module is that somewhere: `policies/policies.json`, hand-declared,
never parsed out of prose.

Two properties are worth the file they cost:

- **The declaration cannot drift.** Every entry carries the `text_sha256` of the
  chunk that states the rule, and the builder recomputes it from `corpus/`. Edit
  the document and the build fails, instead of a rule quietly claiming a text
  that no longer says what it said.
- **The declaration cannot smuggle data.** The same sanitizer that guards the
  traces (§4.5, constitution §VI) runs over the parsed file, because a
  hand-written artefact is exactly where a pasted address would survive.

Strictness matches the rest of the project: unknown fields are refused by path,
and every problem is reported at once so one build is one fix list.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from autopsy.corpus import Chunk
from autopsy.sanitize import SanitizationError, require_clean

#: The path a build reads when the caller names no other. It is a default, not a
#: fixed location: `build --policies` and the tests both pass their own file.
DEFAULT_POLICIES_PATH = Path("policies") / "policies.json"

#: The declaration's own key. A wrapper object leaves room for metadata later
#: without changing every entry's shape.
_ROOT_KEY = "policies"

_POLICY_FIELDS = (
    "policy_id",
    "title",
    "effect_kind",
    "max_amount",
    "currency",
    "status",
    "chunk_id",
    "text_sha256",
)

#: `DESIGN.md` §1.2 names the closed pair. A retired rule still exists, still reaches the
#: decisions its kind matches, and still states where it comes from; `status` is what the
#: verdict reads, so a decision whose only rule was withdrawn answers
#: `UNSUPPORTED:policy_inactive` instead of reading as one no rule covers.
STATUSES = frozenset({"active", "retired"})

#: A kind is a decision `action` in the traces (`refund`, `waive_late_fee`), so it
#: is lower-case snake and never prose.
_KIND = re.compile(r"^[a-z][a-z0-9_]*$")

#: ISO 4217 in its conventional form. Comparison is verbatim: a lower-case code
#: would never match an effect's, and silently normalising it would hide that.
_CURRENCY = re.compile(r"^[A-Z]{3}$")

#: The same digest form `corpus.text_sha256` produces, so the two are comparable
#: without a translation step that could disagree.
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")


@dataclass(frozen=True)
class Policy:
    """One rule, in the properties `DESIGN.md` §1.2 gives the `Policy` node.

    `max_amount` is an int, as the design states and as money should be: a float
    ceiling would make `amount <= max_amount` depend on binary rounding for no
    reason, and the effect's `amount` is an int too.

    `currency` is the one property this project adds to the design's list. A
    ceiling without a unit is not comparable to an effect's amount, and the
    alternative — assuming every amount shares one currency — is a claim the
    corpus never makes.
    """

    policy_id: str
    title: str
    effect_kind: str
    max_amount: int
    currency: str
    status: str
    chunk_id: str
    text_sha256: str


class PolicyError(ValueError):
    """A policy declaration cannot be used, for every reason listed."""

    def __init__(self, problems: tuple[str, ...]) -> None:
        self.problems = problems
        super().__init__(
            "the policy declaration cannot be used:"
            + "".join(f"\n  {problem}" for problem in problems)
        )


def _field(index: int, name: str) -> str:
    return f"{_ROOT_KEY}[{index}].{name}"


def _check_shape(index: int, entry: Mapping[str, Any]) -> list[str]:
    """Return every shape problem in one entry, each naming its own path."""
    problems: list[str] = []

    policy_id = entry.get("policy_id")
    if not isinstance(policy_id, str) or not policy_id.strip():
        problems.append(f"{_field(index, 'policy_id')}: expected a non-empty string")

    title = entry.get("title")
    if not isinstance(title, str) or not title.strip():
        problems.append(f"{_field(index, 'title')}: expected a non-empty string")

    effect_kind = entry.get("effect_kind")
    if not isinstance(effect_kind, str) or not _KIND.fullmatch(effect_kind):
        problems.append(f"{_field(index, 'effect_kind')}: expected a lower-case snake identifier")

    status = entry.get("status")
    if status not in STATUSES:
        problems.append(
            f"{_field(index, 'status')}: expected one of {', '.join(sorted(STATUSES))}"
        )

    amount = entry.get("max_amount")
    if isinstance(amount, bool) or not isinstance(amount, int):
        problems.append(f"{_field(index, 'max_amount')}: expected an integer")
    elif amount < 0:
        problems.append(f"{_field(index, 'max_amount')}: expected a non-negative integer")

    currency = entry.get("currency")
    if not isinstance(currency, str) or not _CURRENCY.fullmatch(currency):
        problems.append(f"{_field(index, 'currency')}: expected a three-letter upper-case code")

    chunk_id = entry.get("chunk_id")
    if not isinstance(chunk_id, str) or not chunk_id.strip():
        problems.append(f"{_field(index, 'chunk_id')}: expected a non-empty string")

    digest = entry.get("text_sha256")
    if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
        problems.append(f"{_field(index, 'text_sha256')}: expected sha256:<64 hex characters>")

    return problems


def _parse(document: Any) -> tuple[Policy, ...]:
    if not isinstance(document, dict):
        raise PolicyError(("top level: expected an object",))

    problems = [
        f"{key}: unknown field" for key in document if key != _ROOT_KEY
    ]

    entries = document.get(_ROOT_KEY)
    if not isinstance(entries, list):
        raise PolicyError(tuple(problems) + (f"{_ROOT_KEY}: expected a list",))

    policies: list[Policy] = []
    seen: dict[str, int] = {}
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            problems.append(f"{_ROOT_KEY}[{index}]: expected an object")
            continue
        problems.extend(
            f"{_field(index, key)}: unknown field"
            for key in entry
            if key not in _POLICY_FIELDS
        )
        problems.extend(
            f"{_field(index, key)}: missing field"
            for key in _POLICY_FIELDS
            if key not in entry
        )
        problems.extend(_check_shape(index, entry))
        policy_id = entry.get("policy_id")
        if isinstance(policy_id, str) and policy_id.strip():
            if policy_id in seen:
                problems.append(
                    f"{_field(index, 'policy_id')}: duplicate policy_id {policy_id!r}"
                    f" (already declared at {_ROOT_KEY}[{seen[policy_id]}])"
                )
            else:
                seen[policy_id] = index
        if problems:
            continue
        policies.append(
            Policy(
                policy_id=entry["policy_id"],
                title=entry["title"],
                effect_kind=entry["effect_kind"],
                max_amount=entry["max_amount"],
                currency=entry["currency"],
                status=entry["status"],
                chunk_id=entry["chunk_id"],
                text_sha256=entry["text_sha256"],
            )
        )

    if problems:
        raise PolicyError(tuple(problems))
    return tuple(policies)


def load_policies(path: Path) -> tuple[Policy, ...]:
    """Read and validate one declaration file, in file order.

    An absent file is an error, not an empty declaration: a build that silently
    produced a store with no `Policy` node would answer "no rule exists" for
    every decision, which is a claim nobody made.
    """
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as error:
        raise PolicyError((f"{path}: cannot be read ({error.strerror})",)) from error

    try:
        document = json.loads(raw)
    except json.JSONDecodeError as error:
        raise PolicyError((f"{path}: invalid JSON at line {error.lineno} ({error.msg})",)) from error

    try:
        require_clean(document)
    except SanitizationError as error:
        raise PolicyError(tuple(str(finding) for finding in error.findings)) from error

    return _parse(document)


def verify_against_corpus(
    policies: tuple[Policy, ...], chunks: Mapping[str, Chunk]
) -> None:
    """Refuse any policy whose cited chunk is missing or no longer matches.

    This is the same check a trace's `returns[]` gets, applied to the rule it
    claims: presence of the chunk and agreement of the digest. Both digests are
    named in the failure, because a curator has to know which side moved.
    """
    problems: list[str] = []
    for policy in policies:
        chunk = chunks.get(policy.chunk_id)
        if chunk is None:
            problems.append(
                f"{policy.policy_id}: cited chunk {policy.chunk_id!r} is not in the corpus"
            )
            continue
        if chunk.text_sha256 != policy.text_sha256:
            problems.append(
                f"{policy.policy_id}: declared text_sha256 {policy.text_sha256}"
                f" but {policy.chunk_id} has {chunk.text_sha256}"
            )
    if problems:
        raise PolicyError(tuple(problems))
