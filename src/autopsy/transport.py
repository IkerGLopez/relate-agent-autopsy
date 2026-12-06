"""The wire of the optional live path (T2b of ``odd/tasks/m7-live-path.md``).

Three decisions live here, and each has a reason that is not a preference:

* **One wire format, no SDK** (S7). All four accepted providers speak OpenAI-compatible chat
  completions, so the request and the reply have one shape and ``CONSTITUTION.md`` §3's rule that no
  provider SDK owns the loop stays true without an argument. The transport is ``urllib.request`` and
  ``json`` from the standard library; a dependency here would buy a client we do not use.
* **A closed table, no ``AUTOPSY_BASE_URL``** (S7). ``PROVIDERS`` maps four names to their
  documented base URLs, and an unknown name is a configuration error that prints the accepted set.
  An open endpoint would be a seventh variable the human author has to place by hand and an
  arbitrary egress surface this project never needs, so it does not exist. A fifth provider is one
  row and one test.
* **The classification belongs to the wire, the retry belongs to the loop** (S3, §V). This module
  never retries: it raises the two failure classes ``autopsy.agent`` already understands, and the
  loop records the failed attempt, its error and the retry so a retry that happened is a visible
  node and one that did not cannot be invented.

Two boundaries are deliberately not crossed here. Nothing assembles a trace and nothing writes a
file — that is ``autopsy.record``, the producer. And nothing about a key is ever put into a
message: the key reaches the
``Authorization`` header of one request and no ``str()``, ``repr()``, exception message or log line
carries it (``CONSTITUTION.md`` §2 VI, S2). That is why :class:`LiveSettings` keeps ``api_key`` out
of its ``repr``, which is where a dataclass normally leaks it.

Why a request that is too big for the model's window is **not** transient (advisory
``R4-request-growth``): every attempt carries the whole accumulated conversation, so a context
overflow is a deterministic fact about the size of a request that repeating does not shrink.
Classifying it as transient would spend the retry budget on a request that cannot succeed the second
time. HTTP 400 and 422 are therefore logic failures whatever their body says — the body is quoted
only as the reason, never used to reclassify.
"""

from __future__ import annotations

import copy
import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from types import MappingProxyType
from typing import Any, NoReturn

from autopsy import __version__
from autopsy.agent import Caps, LogicFailure, Reply, ToolRequest, TransientFailure, Turn
from autopsy.traces import ERROR_MESSAGE_LIMIT

#: The accepted providers and the base URL each one documents for OpenAI-compatible chat
#: completions. Read-only: a fifth row is a decision with its own commit, not an assignment at run
#: time.
PROVIDERS: Mapping[str, str] = MappingProxyType(
    {
        "openai": "https://api.openai.com/v1",
        "groq": "https://api.groq.com/openai/v1",
        "openrouter": "https://openrouter.ai/api/v1",
        "google": "https://generativelanguage.googleapis.com/v1beta/openai",
    }
)

#: The one path every accepted provider serves the chat-completions endpoint on.
CHAT_COMPLETIONS_PATH = "/chat/completions"

#: What every request says it is. A provider's edge is allowed to refuse a request that does not say
#: — Groq answers ``urllib``'s default agent with ``403`` and Cloudflare's ``error code: 1010``, which
#: ``CONFIG_STATUSES`` reads as a configuration error and which therefore makes the run impossible to
#: start at all (measured 2026-12-05: default agent refused, ``autopsy/0.1`` and ``curl/8.5.0``
#: accepted). Naming the client is not decoration: it is what lets the provider tell one caller from
#: another, and it costs one header.
USER_AGENT = f"autopsy/{__version__}"

ENV_PROVIDER = "AUTOPSY_PROVIDER"
ENV_MODEL = "AUTOPSY_MODEL"
ENV_API_KEY = "AUTOPSY_API_KEY"
ENV_MAX_STEPS = "AUTOPSY_MAX_STEPS"
ENV_MAX_TOKENS = "AUTOPSY_MAX_TOKENS"

#: Every variable a live run reads, in the order the error message reports them. There is no sixth:
#: ``AUTOPSY_BASE_URL`` does not exist by decision (S7).
LIVE_VARIABLES = (ENV_PROVIDER, ENV_MODEL, ENV_API_KEY, ENV_MAX_STEPS, ENV_MAX_TOKENS)

#: HTTP statuses that mean the run never started. A rejected credential or a model the provider does
#: not serve is a configuration fact, so it is neither retried (§V) nor recorded as a session: there
#: is no session, and a trace of nothing would be the invented trace S4 forbids.
CONFIG_STATUSES = frozenset({401, 403, 404})

#: What stands in for the run's key if a provider reflects it into an error body. A visible token
#: rather than a silent removal, so a reader of the trace can see that something was withheld.
REDACTED = "[REDACTED]"


class LiveConfigError(Exception):
    """The live path was misconfigured, so nothing ran and nothing is written.

    Distinct from :class:`autopsy.agent.BackendFailure` on purpose: it is not a session event and
    it has no ``error_kind``, because it must not reach a trace. A missing variable, an unknown
    provider and a rejected credential are the same outcome — nothing happened — reported with
    different text.
    """


@dataclass(frozen=True)
class LiveSettings:
    """What a live run needs, resolved before the first byte is spent.

    ``api_key`` is ``repr=False`` because a dataclass ``repr`` is the shortest path from a
    credential to a log line (``CONSTITUTION.md`` §2 VI). Equality and construction still use it;
    only the printed form does not.
    """

    provider: str
    model: str
    api_key: str = field(repr=False)
    url: str
    caps: Caps


def base_url(provider: str) -> str:
    """The documented base URL for ``provider``, or a configuration error naming the accepted set.

    A separate function because the table is closed here and nowhere else: a caller that wanted to
    widen it would have to change this module, which is the point.
    """
    try:
        return PROVIDERS[provider]
    except KeyError:
        raise LiveConfigError(
            f"{ENV_PROVIDER}: unknown provider {provider!r}; "
            f"accepted: {', '.join(sorted(PROVIDERS))}"
        ) from None


def resolve_live(environ: Mapping[str, str]) -> LiveSettings:
    """Read the five live variables, or refuse with **every** offender named at once (S4).

    One error rather than the first failure, because a run that starts from a half-filled
    environment wastes the human author's time one variable per attempt. The pass walks
    :data:`LIVE_VARIABLES` itself, so presence is checked against the declaration and the message
    names its offenders in the declaration's order; a variable added to that tuple is a variable
    this function reads, instead of a second hand-kept list that could drift from it (advisory
    ``R2-002``). Values are never defaulted: an unread ceiling is not a ceiling, and a run without
    caps spends real money (§2 VI). The key's value is never quoted — a missing key is reported by
    name, and an empty one is missing.
    """
    problems: list[str] = []
    read: dict[str, str] = {}
    ceilings: dict[str, int] = {}

    for name in LIVE_VARIABLES:
        raw = _value(environ, name)
        if raw is None:
            problems.append(f"{name} is required")
        elif name == ENV_PROVIDER:
            # The accepted set is named in exactly one place — ``base_url`` — so the two paths that
            # can refuse a provider cannot drift apart.
            try:
                base_url(raw)
            except LiveConfigError as error:
                problems.append(str(error))
            else:
                read[name] = raw
        elif name in (ENV_MAX_STEPS, ENV_MAX_TOKENS):
            ceiling = _positive_int(name, raw, problems)
            if ceiling is not None:
                ceilings[name] = ceiling
        else:
            read[name] = raw

    if problems:
        raise LiveConfigError("cannot start a live run: " + "; ".join(problems))

    provider = read.get(ENV_PROVIDER)
    model = read.get(ENV_MODEL)
    api_key = read.get(ENV_API_KEY)
    max_steps = ceilings.get(ENV_MAX_STEPS)
    max_tokens = ceilings.get(ENV_MAX_TOKENS)
    # Every value above is present because ``problems`` is empty; the assertions say so to a reader
    # and to a type checker without inventing a placeholder settings object.
    assert provider is not None and model is not None and api_key is not None
    assert max_steps is not None and max_tokens is not None
    return LiveSettings(
        provider=provider,
        model=model,
        api_key=api_key,
        url=PROVIDERS[provider],
        caps=Caps(max_steps=max_steps, max_tokens=max_tokens),
    )


def call_model(
    settings: LiveSettings, payload: Mapping[str, Any], *, timeout: float
) -> dict[str, Any]:
    """One ``POST`` to the provider's chat-completions endpoint; the decoded JSON object back.

    It never retries and it never decides a retry: a failure leaves as one of the two classes the
    loop already understands (:class:`autopsy.agent.TransientFailure` — rate limit, provider
    error, timeout, network — or :class:`autopsy.agent.LogicFailure` — ``malformed_step``), and
    §V's attempt → error → retry sequence is recorded by the caller. A rejected credential or an
    unknown model leaves as :class:`LiveConfigError` instead, because nothing ran.
    """
    request = urllib.request.Request(
        settings.url + CHAT_COMPLETIONS_PATH,
        data=json.dumps(dict(payload)).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.api_key}",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        # HTTPError is a URLError subclass, so it is caught first: a refused request is not a
        # network blip, and reporting it as one would make it retryable (§V).
        _raise_for_status(error, settings.api_key)
    except TimeoutError:
        # The number ``urlopen`` takes is a deadline on one socket operation — connect, or one read
        # — not an end-to-end bound on the reply, so the message says which deadline expired
        # instead of claiming nothing arrived within it (advisory ``R4-per-read-timeout-only``).
        raise TransientFailure(
            "timeout",
            f"no reply from {settings.provider}: a {timeout} s socket operation timed out",
        ) from None
    except urllib.error.URLError as error:
        kind = "timeout" if isinstance(error.reason, TimeoutError) else "network"
        raise TransientFailure(
            kind,
            f"no reply from {settings.provider}: "
            f"{_redacted(_describe(error.reason, timeout), settings.api_key)}",
        ) from None
    except OSError as error:
        raise TransientFailure(
            "network",
            f"no reply from {settings.provider}: "
            f"{_redacted(_describe(error, timeout), settings.api_key)}",
        ) from None
    except http.client.HTTPException as error:
        # ``http.client.HTTPException`` is neither an ``OSError`` nor a ``URLError``, so without
        # this branch a wire that broke mid-answer escapes the loop with no step and no stop
        # reason: ``IncompleteRead`` out of ``response.read()`` when a chunked body is truncated
        # by a provider or an intermediary, and ``BadStatusLine``/``LineTooLong`` out of
        # ``urlopen``. A truncated stream or a garbage status line is a fault on the wire, not a
        # statement the loop has to accept, so it is a provider error §V may retry (S3, §V).
        raise TransientFailure(
            "provider_error",
            f"no readable reply from {settings.provider}: "
            f"{_redacted(_describe(error, timeout), settings.api_key)}",
        ) from None

    return _decode(body)


def _raise_for_status(error: urllib.error.HTTPError, key: str) -> NoReturn:
    """Turn a refused request into the failure class the loop understands.

    The message carries the status and a short reason, never the key and never the request body: an
    ``error_message`` is written to the trace and read by a stranger afterwards (§2 VI, S2). The
    reason is the provider's own wording, so it is redacted against ``key`` before it becomes a
    message — an endpoint that echoes the ``Authorization`` header into its error body would
    otherwise record the credential.
    """
    status = error.code
    reason = _provider_message(error)
    detail = f"HTTP {status}" + (f" {error.reason}" if error.reason else "")
    # The whole message, because the reason phrase in the status line is the provider's text too.
    message = _redacted(f"{detail}: {reason}" if reason else detail, key)

    if status == 429:
        # S25: a 429's `Retry-After` is the provider saying when to come back, so it travels with
        # the failure instead of being dropped on the floor here and replaced by the loop's own
        # pattern. `None` when the header states no delay this wire can read.
        raise TransientFailure(
            "rate_limit", message, retry_after_ms=_retry_after_ms(error.headers)
        ) from None
    if 500 <= status < 600:
        raise TransientFailure("provider_error", message) from None
    if status in CONFIG_STATUSES:
        raise LiveConfigError(
            f"{ENV_PROVIDER}/{ENV_MODEL}: the provider refused the request ({message}); "
            "check the accepted provider, the model name and the key in the environment"
        ) from None
    # The two 4xx statuses that are not the provider refusing the statement: 408 is the provider
    # declining to wait and 425 is explicitly retryable (RFC 9110 §15.5.9, RFC 8470 §5.2). They
    # belong to §V's transient side, so they are decided before the deterministic branch below.
    if status == 408:
        raise TransientFailure("timeout", message) from None
    if status == 425:
        raise TransientFailure("provider_error", message) from None
    # Every *other* 4xx is the provider refusing this particular request, so a repeated identical
    # request earns the same answer: 400 and 422 are here on purpose, whatever their body says
    # about context length (advisory ``R4-request-growth``). A body never reclassifies a status,
    # and the statuses a body could reclassify — 408 and 425 — are already decided above.
    if 400 <= status < 500:
        raise LogicFailure("malformed_step", message) from None
    # An unexpected 1xx/3xx: the reply is not one this wire declares, so it cannot be read as a
    # decision, and it is not the provider refusing the request either. Treated as a provider fault,
    # which §V may retry, because a request that never produced a readable answer is not a statement
    # the loop has to accept.
    raise TransientFailure("provider_error", message) from None


def _retry_after_ms(headers: Mapping[str, str] | None) -> int | None:
    """The delay a ``Retry-After`` header states, in milliseconds, or ``None`` when it states none.

    RFC 9110 §10.2.3 allows delta-seconds or an HTTP-date. A date already past is **zero** — the
    provider has stopped asking for room, which is different from a header this wire cannot read —
    and anything else (a word, a malformed date, a negative count) is not a delay the record can
    justify: it is ignored and the declared backoff stands (S25).
    """
    raw = headers.get("Retry-After") if headers else None
    if raw is None:
        return None
    text = raw.strip()
    if text.isdigit():
        return int(text) * 1000
    try:
        moment = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return max(0, int((moment - datetime.now(timezone.utc)).total_seconds() * 1000))


def _provider_message(error: urllib.error.HTTPError) -> str:
    """A short reason from the error body, or ``""`` when there is none to quote.

    Only the provider's own ``error.message`` (or ``message``) is used, truncated to the trace's
    limit, so the wording is a reason rather than a body dump.
    """
    try:
        raw = error.read()
    except OSError:
        return ""
    finally:
        error.close()
    try:
        document = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ""
    if not isinstance(document, dict):
        return ""
    failure = document.get("error")
    if isinstance(failure, dict):
        candidate = failure.get("message")
    else:
        candidate = document.get("message")
    if not isinstance(candidate, str):
        return ""
    return " ".join(candidate.split())[:ERROR_MESSAGE_LIMIT] or ""


def _decode(body: bytes) -> dict[str, Any]:
    """The reply as a JSON object, or a logic failure: a body the loop cannot read is a step it
    cannot record, and it is not retried into readability (§V)."""
    try:
        document = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise LogicFailure(
            "malformed_step", "the provider answered with a body that is not JSON"
        ) from None
    if not isinstance(document, dict):
        raise LogicFailure(
            "malformed_step",
            f"the provider answered with a JSON {type(document).__name__} instead of an object",
        ) from None
    return document


def _redacted(text: str, key: str) -> str:
    """``text`` with every occurrence of the run's key replaced by :data:`REDACTED` (§2 VI, S2).

    Only provider-controlled text needs this, and it needs it because that text becomes an
    ``error_message`` in the trace: whatever an endpoint chooses to echo is not trusted to be free
    of the credential the request carried in its ``Authorization`` header.
    """
    if not key:
        # ``str.replace("", …)`` would splice the marker between every character.
        return text
    return text.replace(key, REDACTED)


def _describe(reason: object, timeout: float) -> str:
    """A reason for a connection failure, truncated; the caller redacts it against the key.

    The fallback names what the timeout really is: ``urlopen``'s deadline is per socket operation,
    so a silent reason cannot be reported as an end-to-end wait (advisory
    ``R4-per-read-timeout-only``).
    """
    text = " ".join(str(reason).split()) or f"a {timeout} s socket operation timed out"
    return text[:ERROR_MESSAGE_LIMIT]


def _value(environ: Mapping[str, str], name: str) -> str | None:
    """Read one variable's stripped value, or ``None`` when it is missing or blank.

    Presence is reported by :func:`resolve_live`'s own pass over :data:`LIVE_VARIABLES`, so this
    function only reads and never appends a problem. No value this reads is ever echoed:
    ``AUTOPSY_API_KEY`` goes through here too, and a name without a value is what keeps a credential
    out of every message (§2 VI, S2).
    """
    value = environ.get(name)
    if value is None or not value.strip():
        return None
    return value.strip()


def _positive_int(name: str, raw: str, problems: list[str]) -> int | None:
    """Read one cap: a whole number of at least one, never defaulted (§2 VI, S4)."""
    try:
        value = int(raw)
    except ValueError:
        problems.append(f"{name}: expected a whole number, got {raw!r}")
        return None
    if value < 1:
        problems.append(f"{name}: must be at least 1, got {value}")
        return None
    return value


@dataclass(frozen=True)
class LiveBackend:
    """The one :class:`autopsy.agent.Backend` that talks to a provider: a turn in, an answer out.

    Why the wire mapping lives in this class and not in the loop: the loop owns what a run costs and
    what a failure means, and neither depends on how a provider spells its answer. Everything
    wire-shaped is undone here — the request body, a ``content`` of ``null``, the JSON text an
    arguments field holds — so ``autopsy.agent`` sees one shape and only one. The backend never
    retries (§V): a failure leaves as the class :func:`call_model` already raised, and the loop
    records the failed attempt, its error and the retry it decides on, so a retry that happened is
    a visible node and one that did not cannot be invented.

    ``timeout`` bounds one socket operation, which is the only deadline ``urlopen`` offers; the
    message :func:`call_model` raises says so instead of claiming an end-to-end bound (advisory
    ``R4-per-read-timeout-only``).
    """

    settings: LiveSettings
    timeout: float = 60.0

    def next_step(self, turn: Turn) -> Reply:
        """Send ``turn`` as one chat-completions request, and map the answer back to a ``Reply``."""
        payload: dict[str, Any] = {
            "model": self.settings.model,
            "messages": [dict(message) for message in turn.messages],
            "max_tokens": turn.max_tokens,
        }
        if turn.tools:
            # Only when the turn declares a surface: a request that offers no tool must not say it
            # offers an empty one, because those are different statements to a provider.
            payload["tools"] = [copy.deepcopy(dict(tool)) for tool in turn.tools]
        try:
            answer = call_model(self.settings, payload, timeout=self.timeout)
        except LiveConfigError as error:
            # A 401/403/404 is a configuration fact only while nothing has run. On the first turn the
            # run has no call to lose and the command's "nothing was written" is true, so it keeps
            # leaving as the configuration error it is — the most likely live mistake, a wrong key or
            # an unserved model, answers exactly that request. After it, this class is not a
            # `BackendFailure`, so `run` would record no step and no stop reason and the record of a
            # turn that already answered would vanish: the invisible attempt §V forbids.
            # Known limit, named rather than hidden: the seam carries the turn number and nothing
            # finer, so a refusal on a retry within turn 1 reads as a first call. Telling those apart
            # needs `Turn` to carry an attempt or a step count, which is a seam decision of its own.
            if turn.number == 1:
                raise
            raise LogicFailure(
                "impossible_state",
                f"the provider refused a call after turn {turn.number - 1} had answered: {error}",
            ) from error
        return _reply(answer)


def _reply(answer: Mapping[str, Any]) -> Reply:
    """The loop's answer: its text, the tokens it reported, and the calls it asked for.

    ``usage.total_tokens`` is required rather than defaulted (§2 VI): it is what ``Caps.max_tokens``
    is accounted against, so an unreadable total is a step the loop cannot record — a
    ``malformed_step`` that aborts, never a zero that would let the run spend past its ceiling. The
    same reasoning refuses a negative or non-integer total, and a ``content`` that is neither a
    string nor ``null``.
    """
    choices = answer.get("choices")
    if not isinstance(choices, list) or not choices:
        raise LogicFailure("malformed_step", "the provider answered without a choice (choices[0])")
    first = choices[0]
    message = first.get("message") if isinstance(first, Mapping) else None
    if not isinstance(message, Mapping):
        raise LogicFailure(
            "malformed_step", "the provider's first choice carries no message object"
        )

    usage = answer.get("usage")
    total = usage.get("total_tokens") if isinstance(usage, Mapping) else None
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        raise LogicFailure(
            "malformed_step",
            "the provider reported no usable usage.total_tokens, so this run's tokens cannot be "
            "accounted against its cap",
        )

    content = message.get("content")
    if content is None:
        # A provider that answered with tool calls sends no prose; the empty text is what it said.
        text = ""
    elif isinstance(content, str):
        text = content
    else:
        raise LogicFailure(
            "malformed_step",
            f"the provider's message content is a {type(content).__name__}, not text",
        )
    return Reply(text=text, usage=total, tool_requests=_tool_requests(message.get("tool_calls")))


def _tool_requests(raw: object) -> tuple[ToolRequest, ...]:
    """The calls an answer asked for, with each ``arguments`` JSON text decoded to its object.

    An arguments value with no object behind it — text that is not JSON, or JSON that is not an
    object — is refused here instead of being reshaped into a stand-in: the loop records the abort
    against the call that asked for it (S21), and a stand-in would be the filled-in partial result
    §V forbids.
    """
    if raw is None:
        return ()
    if not isinstance(raw, list):
        raise LogicFailure(
            "malformed_step",
            f"the provider's tool_calls is a {type(raw).__name__}, not a list",
        )
    requests: list[ToolRequest] = []
    for position, entry in enumerate(raw):
        if not isinstance(entry, Mapping):
            raise LogicFailure(
                "malformed_step",
                f"tool call {position} is a {type(entry).__name__}, not an object",
            )
        function = entry.get("function")
        call_id = entry.get("id")
        name = function.get("name") if isinstance(function, Mapping) else None
        arguments = function.get("arguments") if isinstance(function, Mapping) else None
        if not isinstance(call_id, str) or not call_id:
            raise LogicFailure("malformed_step", f"tool call {position} carries no id")
        if not isinstance(name, str) or not name:
            raise LogicFailure("malformed_step", f"tool call {position} carries no function name")
        if not isinstance(arguments, str):
            raise LogicFailure(
                "malformed_step",
                f"tool call {position} ({name}) carries no arguments JSON text",
            )
        try:
            decoded = json.loads(arguments)
        except json.JSONDecodeError:
            raise LogicFailure(
                "malformed_step",
                f"tool call {position} ({name}) has arguments that are not JSON",
            ) from None
        if not isinstance(decoded, dict):
            raise LogicFailure(
                "malformed_step",
                f"tool call {position} ({name}) has arguments that are not a JSON object",
            )
        requests.append(ToolRequest(call_id=call_id, tool=name, arguments=decoded))
    return tuple(requests)
