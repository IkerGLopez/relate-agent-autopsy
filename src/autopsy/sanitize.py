"""The field-level sanitizer, `DESIGN.md` §4.5, as one pure function family.

The contract is deliberately asymmetric, and the asymmetry is the whole design:

- A **secret-shaped key** is *redacted*. The key survives, its value becomes
  `[REDACTED]`. A redacted credential still records *that* and *where* one was
  used, which is forensics worth keeping.
- A **secret-shaped value** or a **personal datum** *refuses the file*. A
  personal datum has no forensic value in this project, and on a public
  repository it cannot be un-leaked, so the only safe outcome is to write
  nothing at all (constitution §VI).

`scan` reports, `require_clean` refuses, `scrub` redacts and then requires
clean. `scrub` is a pure function of its input: it never mutates the caller's
document, it never echoes a suspected secret in an error message, and running
it twice is the same as running it once.

A digest is exempt from the digit-run rule on purpose: `text_sha256` is a
64-character hex string, and one holding a 13-digit run by chance is still a
digest, not a card number. Refusing the project's own hashes would make the
contract unusable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

#: The placeholder for a redacted value. Fixed, because it is what a reader of
#: the committed trace will see where a credential used to be.
REDACTED = "[REDACTED]"

#: §4.5 secret-shaped key names. Matched case-insensitively against the key.
SECRET_KEY = re.compile(
    r"(?i)(api[_-]?key|token|secret|password|passwd|bearer|credential|authorization)"
)

#: §4.5 secret-shaped values: a refusal, never a redaction.
SECRET_VALUE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("openai-key", re.compile(r"sk-[A-Za-z0-9]{16,}")),
    ("github-token", re.compile(r"ghp_[A-Za-z0-9]{20,}")),
    ("aws-key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("slack-token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}")),
)

#: §4.5 personal data: a refusal, never a redaction.
PERSONAL_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")),
    ("card", re.compile(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)")),
    ("phone", re.compile(r"\+[1-9]\d{6,14}")),
)

#: Machine output that must not be read as a datum: a hex digest, optionally
#: prefixed with its algorithm, as `text_sha256` records it.
_DIGEST = re.compile(r"(?:sha256:)?[0-9a-f]{32,}")

ROOT_PATH = "<root>"


@dataclass(frozen=True)
class Finding:
    """One reason a document cannot be written as it stands."""

    path: str
    kind: str
    rule: str

    def __str__(self) -> str:
        return f"{self.path}: {self.kind}-shaped value ({self.rule})"


class SanitizationError(ValueError):
    """A document contains data that must not be written (§4.5, §VI)."""

    def __init__(self, findings: tuple[Finding, ...]) -> None:
        self.findings = findings
        super().__init__(
            "the document cannot be written:" + "".join(f"\n  {finding}" for finding in findings)
        )


def _join(path: str, key: str) -> str:
    return f"{path}.{key}" if path else key


def _index(path: str, position: int) -> str:
    return f"{path}[{position}]"


def _classify(path: str, value: str) -> list[Finding]:
    """Return every reason this string cannot be written."""
    if _DIGEST.fullmatch(value):
        return []
    findings = [Finding(path, "secret", rule) for rule, pattern in SECRET_VALUE_RULES if pattern.search(value)]
    findings.extend(
        Finding(path, "personal", rule) for rule, pattern in PERSONAL_RULES if pattern.search(value)
    )
    return findings


def _walk(node: Any, path: str) -> list[Finding]:
    """Collect findings from a raw document, without changing anything."""
    if isinstance(node, str):
        return _classify(path or ROOT_PATH, node)
    if isinstance(node, dict):
        findings: list[Finding] = []
        for key, value in node.items():
            findings.extend(_walk(value, _join(path, str(key))))
        return findings
    if isinstance(node, list):
        findings = []
        for position, value in enumerate(node):
            findings.extend(_walk(value, _index(path, position) if path else _index(ROOT_PATH, position)))
        return findings
    return []


def scan(document: Any) -> tuple[Finding, ...]:
    """Report every refused class in ``document``, in document order.

    This is the read-only half: it mutates nothing and raises nothing, so it is
    also the check a test runs against committed traces.
    """
    return tuple(_walk(document, ""))


def require_clean(document: Any) -> None:
    """Refuse ``document`` unless it is free of secret-shaped values and data."""
    findings = scan(document)
    if findings:
        raise SanitizationError(findings)


def _redact(node: Any, path: str) -> Any:
    """Return a copy of ``node`` with every secret-shaped key's value replaced."""
    if isinstance(node, dict):
        return {
            key: REDACTED if SECRET_KEY.search(str(key)) else _redact(value, _join(path, str(key)))
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [
            _redact(value, _index(path, position) if path else _index(ROOT_PATH, position))
            for position, value in enumerate(node)
        ]
    return node


def scrub(document: Any) -> Any:
    """Redact secret-shaped keys, then refuse what redaction cannot fix.

    Declared precedence: the key wins over the value class. An email-shaped
    password is a credential, and redacting it is both faithful and safe; the
    key is the more specific classification, so it decides the outcome.
    """
    scrubbed = _redact(document, "")
    require_clean(scrubbed)
    return scrubbed
