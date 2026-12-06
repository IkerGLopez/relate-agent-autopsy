"""T2b of ``odd/tasks/m7-live-path.md``: the wire, the closed provider table and the config errors.

Three rules are pinned here and nothing else:

* **S7** — one wire, one closed table. ``AUTOPSY_PROVIDER`` names a row of four declared names, each
  mapped to one documented base URL, and an unknown name is a configuration error that prints the
  accepted set. There is no ``AUTOPSY_BASE_URL``, so a stray one changes nothing.
* **S4** — the five live variables are read from the environment, and a missing or invalid one is
  refused **naming every offender at once**, so a run never starts from a partly-filled environment.
* **S2** — no key in a message, ever. The key travels in the ``Authorization`` header of one request
  and nowhere else: not in the body, not in the path, not in an error's text.

* **T2d** — the one backend that talks to a provider maps a turn to one chat-completions
  request and an answer to a ``Reply``, and refuses an answer whose usage it cannot account
  for, because the token cap is measured against that number (§2 VI).

No socket here leaves ``127.0.0.1``: every call is answered by an ``http.server`` stand-in on a free
loopback port, so this file passes on a machine with no network and no ``relate`` binary. Failure
classification is asserted by the type *and* the kind the loop already understands
(``autopsy.agent``), because a transient failure is retried and a logic failure is not (§V).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Iterator

import pytest

from autopsy.agent import Caps, LogicFailure, Reply, ToolRequest, TransientFailure, Turn
from autopsy.transport import (
    LIVE_VARIABLES,
    PROVIDERS,
    USER_AGENT,
    LiveBackend,
    LiveConfigError,
    LiveSettings,
    call_model,
    resolve_live,
)

#: A value shaped like a real key, so any echo of it is unmistakable in an assertion.
KEY = "sk-test-DO-NOT-LEAK-0123456789abcdef"

PAYLOAD: dict[str, Any] = {
    "model": "test-model",
    "messages": [{"role": "user", "content": "summarise doc-1"}],
    "max_tokens": 128,
}

REPLY: dict[str, Any] = {
    "id": "chatcmpl-1",
    "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}}],
    "usage": {"prompt_tokens": 9, "completion_tokens": 1, "total_tokens": 10},
}

ENV_NAMES = (
    "AUTOPSY_PROVIDER",
    "AUTOPSY_MODEL",
    "AUTOPSY_API_KEY",
    "AUTOPSY_MAX_STEPS",
    "AUTOPSY_MAX_TOKENS",
)

#: S7's table, written out here as the declaration a judge can compare the code against. A fifth
#: provider is one row in the code and one row in this list; nothing else in this file changes.
DOCUMENTED_URLS = {
    "openai": "https://api.openai.com/v1",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "google": "https://generativelanguage.googleapis.com/v1beta/openai",
}


@dataclass
class Recorder:
    """What the stand-in saw, and what it answers with."""

    status: int = 200
    body: bytes = b"{}"
    content_type: str = "application/json"
    headers: dict[str, str] = field(default_factory=dict)
    delay: float = 0.0
    truncated: bool = False
    requests: list[dict[str, Any]] = field(default_factory=list)


class _Handler(BaseHTTPRequestHandler):
    """Answer one ``POST`` with the recorder's reply and remember the request."""

    protocol_version = "HTTP/1.1"

    def do_POST(self) -> None:  # noqa: N802 - the base class names it this way
        recorder: Recorder = self.server.recorder  # type: ignore[attr-defined]
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)
        recorder.requests.append(
            {
                "method": self.command,
                "path": self.path,
                "headers": {name.lower(): value for name, value in self.headers.items()},
                "body": body,
            }
        )
        if recorder.delay:
            time.sleep(recorder.delay)
        try:
            if recorder.truncated:
                self._truncated_chunked(recorder)
                return
            self.send_response(recorder.status)
            self.send_header("Content-Type", recorder.content_type)
            self.send_header("Content-Length", str(len(recorder.body)))
            for name, value in recorder.headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(recorder.body)
        except OSError:
            # The client hung up first (the timeout case) or the delay outlived the test. That is
            # the outcome the test asked for, not an error of the stand-in.
            pass

    def _truncated_chunked(self, recorder: Recorder) -> None:
        """Announce a chunked body, send part of one chunk, hang up mid-chunk.

        That is what a provider or an intermediary does when the reply is cut off: the declared
        chunk is longer than the bytes that arrive, so the client cannot finish reading it.
        """
        self.send_response(recorder.status)
        self.send_header("Content-Type", recorder.content_type)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        self.wfile.write(b'20\r\n{"choices": [')
        self.wfile.flush()
        self.close_connection = True

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - base class spelling
        """Silence: a suite that prints request lines is noise, not evidence."""


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    recorder: Recorder


@pytest.fixture
def stand_in() -> Iterator[Any]:
    """Start a loopback server per call, and always shut every one of them down."""
    started: list[tuple[_Server, threading.Thread]] = []

    def start(
        *,
        status: int = 200,
        body: bytes | None = None,
        payload: Any = REPLY,
        delay: float = 0.0,
        truncated: bool = False,
        headers: dict[str, str] | None = None,
    ) -> tuple[Recorder, str]:
        if body is None:
            body = json.dumps(payload).encode("utf-8")
        recorder = Recorder(
            status=status, body=body, delay=delay, truncated=truncated, headers=headers or {}
        )
        server = _Server(("127.0.0.1", 0), _Handler)
        server.recorder = recorder
        thread = threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        )
        thread.start()
        started.append((server, thread))
        host, port = server.server_address[:2]
        return recorder, f"http://{host}:{port}"

    yield start
    for server, thread in started:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def settings_at(base_url: str, *, key: str = KEY) -> LiveSettings:
    """Settings pointing at the stand-in; the production URL is proven by the table tests."""
    return LiveSettings(
        provider="openai",
        model="test-model",
        api_key=key,
        url=base_url,
        caps=Caps(max_steps=12, max_tokens=40_000),
    )


def post(base_url: str, *, timeout: float = 2.0, key: str = KEY) -> dict[str, Any]:
    return call_model(settings_at(base_url, key=key), PAYLOAD, timeout=timeout)


def full(monkeypatch: pytest.MonkeyPatch, **overrides: str | None) -> Mapping[str, str]:
    """Fill all five variables, then apply the overrides; ``None`` means "left out"."""
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    values: dict[str, str] = {
        "AUTOPSY_PROVIDER": "groq",
        "AUTOPSY_MODEL": "llama-3.1-8b-instant",
        "AUTOPSY_API_KEY": KEY,
        "AUTOPSY_MAX_STEPS": "12",
        "AUTOPSY_MAX_TOKENS": "40000",
    }
    values.update(overrides)
    for name, value in values.items():
        if value is not None:
            monkeypatch.setenv(name, value)
    return os.environ


# ---------------------------------------------------------------------------------------------
# S7 — the closed provider table
# ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("provider,url", sorted(DOCUMENTED_URLS.items()))
def test_each_provider_row_resolves_to_its_documented_url(
    monkeypatch: pytest.MonkeyPatch, provider: str, url: str
) -> None:
    """One test per row: the name yields its own base URL, not a shared default."""
    settings = resolve_live(full(monkeypatch, AUTOPSY_PROVIDER=provider))

    assert settings.provider == provider
    assert settings.url == url
    assert PROVIDERS[provider] == url


def test_the_provider_table_is_closed_and_read_only() -> None:
    """Four rows, no more; a fifth entry is a decision, not an assignment at run time."""
    assert set(PROVIDERS) == set(DOCUMENTED_URLS)
    assert dict(PROVIDERS) == DOCUMENTED_URLS
    with pytest.raises(TypeError):
        PROVIDERS["openai"] = "http://127.0.0.1:9"  # type: ignore[index]


@pytest.mark.parametrize("unknown", ["anthropic", "OPENAI", "ollama"])
def test_an_unknown_provider_names_the_accepted_set(
    monkeypatch: pytest.MonkeyPatch, unknown: str
) -> None:
    """Never a fallback and never a free-form URL: the error prints the accepted set.

    The table is case-sensitive, so ``OPENAI`` is unknown rather than a spelling of ``openai``: a
    provider name that silently resolves to another row does not say who answered.
    """
    with pytest.raises(LiveConfigError) as raised:
        resolve_live(full(monkeypatch, AUTOPSY_PROVIDER=unknown))

    message = str(raised.value)
    assert "AUTOPSY_PROVIDER" in message
    assert unknown in message
    for accepted in DOCUMENTED_URLS:
        assert accepted in message
    assert KEY not in message


def test_an_unknown_provider_names_its_offenders_in_the_declared_order(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`R2-002`: the message walks ``LIVE_VARIABLES``, so its order cannot drift from it.

    One pass over the declaration reports the unknown provider, the two missing variables and the
    unreadable ceiling in the order that tuple names them; a second hand-kept list is how the two
    drift apart.
    """
    environ = full(
        monkeypatch,
        AUTOPSY_PROVIDER="anthropic",
        AUTOPSY_MODEL=None,
        AUTOPSY_API_KEY=None,
        AUTOPSY_MAX_STEPS="twelve",
        AUTOPSY_MAX_TOKENS="0",
    )

    with pytest.raises(LiveConfigError) as raised:
        resolve_live(environ)

    message = str(raised.value)
    positions = [message.index(name) for name in LIVE_VARIABLES]
    assert positions == sorted(positions), message
    assert KEY not in message


def test_a_stray_base_url_variable_changes_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """S7 declares no ``AUTOPSY_BASE_URL``; an endpoint nobody declared is not an endpoint."""
    environ = full(
        monkeypatch,
        AUTOPSY_PROVIDER="google",
        AUTOPSY_BASE_URL="http://127.0.0.1:9/v1",
        OPENAI_BASE_URL="http://127.0.0.1:9/v1",
    )

    settings = resolve_live(environ)

    assert settings.url == DOCUMENTED_URLS["google"]


# ---------------------------------------------------------------------------------------------
# S4 — the five variables, every offender named at once, no key echoed
# ---------------------------------------------------------------------------------------------


def test_every_missing_variable_is_named_in_one_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """A run never starts from a partly-filled environment: one error names all five."""
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(LiveConfigError) as raised:
        resolve_live(os.environ)

    message = str(raised.value)
    for name in ENV_NAMES:
        assert name in message, f"{name} is missing from the message"


def test_every_invalid_variable_is_named_at_once_and_the_key_is_never_echoed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Non-integer, non-positive and unknown values are the same kind of offender."""
    environ = full(
        monkeypatch,
        AUTOPSY_PROVIDER="anthropic",
        AUTOPSY_MAX_STEPS="twelve",
        AUTOPSY_MAX_TOKENS="0",
    )

    with pytest.raises(LiveConfigError) as raised:
        resolve_live(environ)

    message = str(raised.value)
    assert "AUTOPSY_PROVIDER" in message
    assert "AUTOPSY_MAX_STEPS" in message
    assert "AUTOPSY_MAX_TOKENS" in message
    assert "AUTOPSY_MODEL" not in message
    assert "AUTOPSY_API_KEY" not in message
    assert KEY not in message
    assert KEY not in repr(raised.value)


def test_a_missing_key_is_named_and_its_value_never_printed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty key is a missing key, reported by name only."""
    with pytest.raises(LiveConfigError) as raised:
        resolve_live(full(monkeypatch, AUTOPSY_API_KEY=None))

    message = str(raised.value)
    assert "AUTOPSY_API_KEY" in message
    assert KEY not in message


def test_the_settings_repr_hides_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """A dataclass repr reaches a log line more easily than anything else in the code."""
    settings = resolve_live(full(monkeypatch))

    assert KEY not in repr(settings)
    assert KEY not in str(settings)
    assert settings.api_key == KEY
    assert settings.caps == Caps(max_steps=12, max_tokens=40_000)


def test_the_caps_come_from_the_two_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both ceilings are read as written: no default, no rounding, no unit guess."""
    settings = resolve_live(full(monkeypatch, AUTOPSY_MAX_STEPS="3", AUTOPSY_MAX_TOKENS="900"))

    assert settings.caps.max_steps == 3
    assert settings.caps.max_tokens == 900


# ---------------------------------------------------------------------------------------------
# The wire: one POST, the key in the header and nowhere else
# ---------------------------------------------------------------------------------------------


def test_a_successful_call_returns_the_parsed_object(stand_in: Any) -> None:
    """The reply is the decoded JSON object, unreshaped: the mapping is not this unit's job."""
    recorder, base_url = stand_in()

    answer = post(base_url)

    assert answer == REPLY
    assert len(recorder.requests) == 1


def test_the_key_travels_in_the_authorization_header_and_nowhere_else(stand_in: Any) -> None:
    """S2: one header carries the credential; the body, the path and the other headers do not."""
    recorder, base_url = stand_in()

    post(base_url)

    request = recorder.requests[0]
    headers = request["headers"]
    assert headers["authorization"] == f"Bearer {KEY}"
    assert headers["content-type"] == "application/json"
    assert request["method"] == "POST"
    assert request["path"] == "/chat/completions"
    assert json.loads(request["body"]) == PAYLOAD
    assert KEY.encode() not in request["body"]
    assert KEY not in request["path"]
    for name, value in headers.items():
        if name != "authorization":
            assert KEY not in value, f"the key leaked into the {name} header"


def test_every_request_says_which_client_is_calling(stand_in: Any) -> None:
    """A provider's edge may refuse an unnamed client: Groq answers ``urllib``'s default agent 403."""
    recorder, base_url = stand_in()

    post(base_url)

    agent = recorder.requests[0]["headers"]["user-agent"]
    assert agent == USER_AGENT
    assert agent.startswith("autopsy/")
    assert "urllib" not in agent.lower()


@pytest.mark.parametrize("provider", sorted(PROVIDERS))
def test_every_provider_row_sends_the_client_header_and_only_the_key(
    stand_in: Any, provider: str
) -> None:
    """S7: one builder, four rows — no row goes out unnamed and none carries the key twice.

    The row nobody exercises (``openai``) is covered here on purpose (S15): its base URL is declared,
    and this is the one place its request is still asserted without a key of its own.
    """
    recorder, base_url = stand_in()

    call_model(replace(settings_at(base_url), provider=provider), PAYLOAD, timeout=2.0)

    headers = recorder.requests[0]["headers"]
    assert headers["user-agent"] == USER_AGENT
    assert headers["authorization"] == f"Bearer {KEY}"
    assert [name for name, value in headers.items() if KEY in value] == ["authorization"]
    assert KEY.encode() not in recorder.requests[0]["body"]


def test_the_backend_the_record_command_uses_sends_the_client_header(stand_in: Any) -> None:
    """S7: ``record`` reaches the wire through ``LiveBackend``, so the header survives that path."""
    recorder, base_url = stand_in()

    LiveBackend(settings_at(base_url), timeout=2.0).next_step(a_turn())

    assert recorder.requests[0]["headers"]["user-agent"] == USER_AGENT


# ---------------------------------------------------------------------------------------------
# Failure classification: the kind decides whether the loop may retry (§V)
# ---------------------------------------------------------------------------------------------


def test_http_429_is_a_transient_rate_limit(stand_in: Any) -> None:
    _, base_url = stand_in(status=429, payload={"error": {"message": "slow down"}})

    with pytest.raises(TransientFailure) as raised:
        post(base_url)

    assert raised.value.kind == "rate_limit"
    assert "429" in str(raised.value)


def test_a_429_names_the_delay_the_provider_asked_for(stand_in: Any) -> None:
    """S25, `R4-retry-after-discarded`: the header reaches the delay the loop really waits.

    A provider that answers 429 with ``Retry-After`` is saying when to come back. A transport that
    drops it leaves the loop to wait its own declared second against a server that asked for seven:
    the retry is spent to be refused again, which is the opposite of what §V asks backoff for.
    """
    _, base_url = stand_in(
        status=429,
        payload={"error": {"message": "slow down"}},
        headers={"Retry-After": "7"},
    )

    with pytest.raises(TransientFailure) as raised:
        post(base_url)

    assert raised.value.retry_after_ms == 7000


def test_an_http_date_retry_after_is_a_delay_and_a_past_one_is_no_wait(stand_in: Any) -> None:
    """RFC 9110 allows an HTTP-date; one already past means come back now, not never.

    A date in the past is a delay of zero — the provider has stopped asking for room — and it is not
    the same outcome as a header this wire cannot read, which is ``None`` and leaves the declared
    pattern in charge (S25).
    """
    _, base_url = stand_in(
        status=429,
        payload={"error": {"message": "slow down"}},
        headers={"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"},
    )

    with pytest.raises(TransientFailure) as raised:
        post(base_url)

    assert raised.value.retry_after_ms == 0


def test_an_unreadable_retry_after_is_not_a_delay(stand_in: Any) -> None:
    """S25: a header that cannot be read is ignored, and the declared backoff applies.

    Guessing a number from ``soon`` would record a delay nobody stated. ``None`` is the honest
    answer, and it is distinguishable from the zero a past date means. This one is a guard on the
    same code as the two above, so it has no RED of its own: its RED was observed by mutating the
    parser to answer ``1000`` for an unreadable header, which turns it red (L11, S26).
    """
    _, base_url = stand_in(
        status=429,
        payload={"error": {"message": "slow down"}},
        headers={"Retry-After": "soon"},
    )

    with pytest.raises(TransientFailure) as raised:
        post(base_url)

    assert raised.value.retry_after_ms is None


@pytest.mark.parametrize("status", [401, 403, 404])
def test_a_refusal_after_the_run_started_is_a_recorded_logic_failure(
    stand_in: Any, status: int
) -> None:
    """S17/§V: the same status is a configuration fact only before anything ran.

    `call_model` cannot tell the first request from the fifth, so it raises `LiveConfigError` for a
    refused credential or a model the provider does not serve. Out of `Backend.next_step` that class
    is not a `BackendFailure`, so `run` records no step and no stop reason and the whole in-memory
    record of a run that already spent turns disappears — the invisible attempt §V forbids. The
    backend therefore reports it as the logic failure it is: retried never, recorded always.
    """
    _, base_url = stand_in(status=status, payload={"error": {"message": "no such model"}})
    backend = LiveBackend(settings_at(base_url))
    turn = Turn(number=2, max_tokens=10, messages=({"role": "user", "content": "and now?"},))

    with pytest.raises(LogicFailure) as raised:
        backend.next_step(turn)

    assert raised.value.kind == "impossible_state"
    assert str(status) in str(raised.value)


def test_a_first_call_refusal_stays_the_configuration_error_it_is(stand_in: Any) -> None:
    """S17/§V: before anything ran, a refusal is the configuration fact it is, not a logic failure.

    The most likely live mistake is a wrong key or a model the provider does not serve, and it
    answers the first request. Recording that as an `impossible_state` would write a forensic claim
    about a run that never had a turn, and its message would assert a call that never happened.
    """
    _, base_url = stand_in(status=401, payload={"error": {"message": "bad key"}})
    backend = LiveBackend(settings_at(base_url))
    turn = Turn(number=1, max_tokens=10, messages=({"role": "user", "content": "hello"},))

    with pytest.raises(LiveConfigError):
        backend.next_step(turn)


@pytest.mark.parametrize("status", [500, 502, 503])
def test_http_5xx_is_a_transient_provider_error(stand_in: Any, status: int) -> None:
    _, base_url = stand_in(status=status, payload={"error": {"message": "upstream is unwell"}})

    with pytest.raises(TransientFailure) as raised:
        post(base_url)

    assert raised.value.kind == "provider_error"
    assert str(status) in str(raised.value)


@pytest.mark.parametrize("status", [400, 422])
def test_a_rejected_request_is_a_logic_failure(stand_in: Any, status: int) -> None:
    """A statement the provider refuses is deterministic, so it is never retried."""
    _, base_url = stand_in(status=status, payload={"error": {"message": "messages is required"}})

    with pytest.raises(LogicFailure) as raised:
        post(base_url)

    assert raised.value.kind == "malformed_step"
    assert not isinstance(raised.value, TransientFailure)
    assert str(status) in str(raised.value)


def test_a_context_length_error_is_a_logic_failure_not_a_transient_one(stand_in: Any) -> None:
    """`R4-request-growth`: too big for the window is a size fact, not a network blip.

    Retrying it burns the retry budget on a request that cannot shrink by being repeated, so the
    body's wording must never promote it to transient.
    """
    _, base_url = stand_in(
        status=400,
        payload={
            "error": {
                "message": "This model's maximum context length is 8192 tokens. However, your "
                "messages resulted in 12000 tokens.",
                "type": "invalid_request_error",
            }
        },
    )

    with pytest.raises(LogicFailure) as raised:
        post(base_url)

    assert raised.value.kind == "malformed_step"
    assert not isinstance(raised.value, TransientFailure)
    assert KEY not in str(raised.value)


@pytest.mark.parametrize("status", [401, 403, 404])
def test_a_credential_or_model_failure_is_a_configuration_error(stand_in: Any, status: int) -> None:
    """Nothing ran, so there is no session event and no trace: the run never started."""
    recorder, base_url = stand_in(
        status=status, payload={"error": {"message": "no such model"}}
    )

    with pytest.raises(LiveConfigError) as raised:
        post(base_url)

    message = str(raised.value)
    assert str(status) in message
    assert "AUTOPSY_PROVIDER" in message
    assert "AUTOPSY_MODEL" in message
    assert "no such model" in message
    assert KEY not in message
    assert len(recorder.requests) == 1


def test_a_timeout_is_a_transient_timeout(stand_in: Any) -> None:
    """The provider did not answer in time; §V retries this, visibly."""
    _, base_url = stand_in(delay=0.4)

    with pytest.raises(TransientFailure) as raised:
        post(base_url, timeout=0.05)

    assert raised.value.kind == "timeout"


def test_a_timeout_message_describes_the_deadline_it_really_measured(stand_in: Any) -> None:
    """`R4-per-read-timeout-only`: ``urlopen``'s timeout is per socket operation, not end to end.

    A reply that trickles in for longer than N s in total does not trip it, so a message claiming
    "no reply within N s" would describe a bound this code never set.
    """
    _, base_url = stand_in(delay=0.4)

    with pytest.raises(TransientFailure) as raised:
        post(base_url, timeout=0.05)

    message = str(raised.value)
    assert "0.05 s socket operation" in message


@pytest.mark.parametrize("status,kind", [(408, "timeout"), (425, "provider_error")])
def test_a_request_timeout_status_is_transient(
    stand_in: Any, status: int, kind: str
) -> None:
    """`R4-gateway-4xx-misread-as-logic` and `R2-004`: not every remaining 4xx is deterministic.

    HTTP 408 Request Timeout is the provider declining to wait, and HTTP 425 Too Early is
    explicitly retryable (RFC 8470 §5.2). Neither is the provider refusing the statement the loop
    made, so neither may abort a run that repeating would let through (§V, S3).
    """
    _, base_url = stand_in(status=status, payload={"error": {"message": "try again later"}})

    with pytest.raises(TransientFailure) as raised:
        post(base_url)

    assert raised.value.kind == kind
    assert str(status) in str(raised.value)


def test_the_key_never_appears_in_a_provider_message(stand_in: Any) -> None:
    """`R1-provider-error-echo`: an endpoint may reflect the ``Authorization`` header back.

    Its ``error.message`` is provider-controlled text, and that text is written to the trace as
    ``error_message``, where a stranger reads it afterwards. The run's key is therefore removed
    before the message is raised, not trusted not to appear (§2 VI, S2).
    """
    _, base_url = stand_in(
        status=500,
        payload={"error": {"message": f"incorrect api key provided: {KEY}"}},
    )

    with pytest.raises(TransientFailure) as raised:
        post(base_url)

    message = str(raised.value)
    assert KEY not in message
    assert "[REDACTED]" in message
    assert "incorrect api key provided" in message


def test_a_truncated_chunked_body_is_a_transient_failure(stand_in: Any) -> None:
    """`R4-unclassified-wire-exceptions`: a body cut mid-chunk is a wire fault, not a statement.

    ``http.client`` reports it as ``IncompleteRead``, an ``HTTPException`` that is neither an
    ``OSError`` nor a ``URLError``. Left uncaught, it escapes :func:`autopsy.agent.run` with no
    step and no stop reason, so it is classified here as a provider fault §V may retry (§V, S3).
    """
    _, base_url = stand_in(truncated=True)

    with pytest.raises(TransientFailure) as raised:
        post(base_url)

    assert raised.value.kind == "provider_error"


def test_an_unreachable_endpoint_is_a_transient_network_failure() -> None:
    """Loopback with nothing listening: refused, not resolved, nothing leaves the machine."""
    holder = _Server(("127.0.0.1", 0), _Handler)
    host, port = holder.server_address[:2]
    holder.server_close()

    with pytest.raises(TransientFailure) as raised:
        post(f"http://{host}:{port}")

    assert raised.value.kind == "network"


@pytest.mark.parametrize(
    "body",
    [b"[1, 2, 3]", b"", b"not json at all", b'"a string"'],
    ids=["array", "empty", "garbage", "string"],
)
def test_a_2xx_body_that_is_not_a_json_object_is_a_logic_failure(
    stand_in: Any, body: bytes
) -> None:
    """A body the loop cannot read is a malformed step, never a retried one."""
    _, base_url = stand_in(status=200, body=body)

    with pytest.raises(LogicFailure) as raised:
        post(base_url)

    assert raised.value.kind == "malformed_step"
    assert not isinstance(raised.value, TransientFailure)


def test_no_message_carries_the_key_or_the_request_body(stand_in: Any) -> None:
    """S2: the text that reaches a log line or a trace is the status and a short reason."""
    marker = "SENTINEL-OF-THE-REQUEST-BODY"
    payload = dict(PAYLOAD)
    payload["messages"] = [{"role": "user", "content": marker}]
    _, base_url = stand_in(status=500, payload={"error": {"message": "upstream exploded"}})

    with pytest.raises(TransientFailure) as raised:
        call_model(settings_at(base_url), payload, timeout=2.0)

    message = str(raised.value)
    assert "upstream exploded" in message
    assert marker not in message
    assert KEY not in message


# ---------------------------------------------------------------------------------------------
# S1 — the offline path never reaches the wire
# ---------------------------------------------------------------------------------------------

_ISOLATION = """
import sys

import autopsy.__main__

reached = "autopsy.transport" in sys.modules
print("TRANSPORT-IMPORTED:", reached)
assert not reached, "autopsy.__main__ pulled in autopsy.transport"
"""


def test_importing_the_cli_does_not_import_the_transport() -> None:
    """`R3-t1-row-missing-import-proof`: no module on the offline path reaches the live wire.

    A subprocess, because this test session has already imported the transport; only a fresh
    interpreter can prove what the CLI alone pulls in.
    """
    result = subprocess.run(
        [sys.executable, "-c", _ISOLATION],
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert result.returncode == 0, f"stdout={result.stdout!r} stderr={result.stderr!r}"
    assert result.stdout.strip() == "TRANSPORT-IMPORTED: False"
# ---------------------------------------------------------------------------------------------
# T2d — the one backend that talks to a provider: a turn in, a request out, an answer mapped back
# ---------------------------------------------------------------------------------------------

#: One user turn, and the tool surface in the wire shape the producer declares.
MESSAGES = ({"role": "user", "content": "summarise doc-1"},)
SURFACE = (
    {
        "type": "function",
        "function": {
            "name": "read_document",
            "description": "Read one corpus document by its declared doc_id.",
            "parameters": {
                "type": "object",
                "properties": {"doc_id": {"type": "string"}},
                "required": ["doc_id"],
            },
        },
    },
)

#: A reply that asks for a tool call, the way a provider returns one: arguments are JSON text.
TOOL_CALL_REPLY: dict[str, Any] = {
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "c1",
                        "type": "function",
                        "function": {
                            "name": "read_document",
                            "arguments": json.dumps({"doc_id": "doc-1"}),
                        },
                    }
                ],
            },
        }
    ],
    "usage": {"prompt_tokens": 20, "completion_tokens": 1, "total_tokens": 21},
}


def a_turn(
    *, number: int = 1, max_tokens: int = 128, tools: tuple[Mapping[str, object], ...] = ()
) -> Turn:
    """One turn as the loop hands it over: the conversation so far and the surface it may call."""
    return Turn(number=number, max_tokens=max_tokens, messages=MESSAGES, tools=tools)


def test_the_backend_sends_the_turn_as_a_chat_completions_request(stand_in: Any) -> None:
    """S7/§3: the model, the conversation and the remaining budget travel as one POST.

    ``max_tokens`` is the budget the loop has left, not a number this module picked (§2 VI): the
    request body is asserted whole, so a field added here without a test cannot slip in.
    """
    recorder, base_url = stand_in()

    reply = LiveBackend(settings_at(base_url)).next_step(a_turn())

    request = recorder.requests[0]
    assert request["method"] == "POST"
    assert request["path"] == "/chat/completions"
    assert json.loads(request["body"]) == {
        "model": "test-model",
        "messages": [dict(message) for message in MESSAGES],
        "max_tokens": 128,
    }
    # The reply is the mapped answer: text, the reported tokens and no calls, in one shape.
    assert reply == Reply(text="ok", usage=10, tool_requests=())


def test_the_tool_surface_travels_only_when_the_turn_carries_one(stand_in: Any) -> None:
    """An empty ``tools`` is not sent as ``[]``: a request that declares no surface says nothing.

    The two cases are one rule, so both are asserted here: the previous test pins the absent key,
    this one the present definition.
    """
    recorder, base_url = stand_in()

    LiveBackend(settings_at(base_url)).next_step(a_turn(tools=SURFACE))

    body = json.loads(recorder.requests[0]["body"])
    assert body["tools"] == list(SURFACE)


def test_the_answer_maps_to_text_usage_and_decoded_tool_calls(stand_in: Any) -> None:
    """The wire's ``arguments`` is JSON text; the loop's ``ToolRequest`` carries the object.

    A provider that says ``content`` is null (it answered with calls instead of prose) is not an
    error: the text of that turn is empty, and the calls it asked for are what the turn is.
    """
    _, base_url = stand_in(payload=TOOL_CALL_REPLY)

    reply = LiveBackend(settings_at(base_url)).next_step(a_turn())

    assert reply.text == ""
    assert reply.usage == 21
    assert reply.tool_requests == (
        ToolRequest(call_id="c1", tool="read_document", arguments={"doc_id": "doc-1"}),
    )


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"choices": [], "usage": {"total_tokens": 1}},
        {"choices": [{"message": {"role": "assistant", "content": "ok"}}]},
        {"choices": [{"message": {"role": "assistant", "content": "ok"}}], "usage": {}},
        {"choices": [{"message": {"content": 7}}], "usage": {"total_tokens": 3}},
        {"choices": [{"message": {"content": "ok"}}], "usage": {"total_tokens": -1}},
    ],
    ids=["no-choices", "empty-choices", "no-usage", "no-total", "text-not-a-string", "negative-total"],
)
def test_an_answer_the_loop_cannot_account_for_is_a_malformed_step(
    stand_in: Any, payload: dict[str, Any]
) -> None:
    """§2 VI: a run whose tokens cannot be accounted does not record a session.

    ``usage.total_tokens`` is what the cap is measured against, so it is never defaulted: an
    absent, negative or non-integer total is a step the loop cannot record, which is a logic
    failure and aborts rather than a transient one that repeating might fix (§V).
    """
    _, base_url = stand_in(payload=payload)

    with pytest.raises(LogicFailure) as raised:
        LiveBackend(settings_at(base_url)).next_step(a_turn())

    assert raised.value.kind == "malformed_step"
    assert not isinstance(raised.value, TransientFailure)
    assert KEY not in str(raised.value)


@pytest.mark.parametrize(
    "entry",
    [
        {"id": "c1", "type": "function", "function": {"name": "read_document", "arguments": "soon"}},
        {"id": "c1", "type": "function", "function": {"name": "read_document", "arguments": "[1, 2]"}},
        {"id": "c1", "type": "function"},
        {"type": "function", "function": {"name": "read_document", "arguments": "{}"}},
    ],
    ids=["not-json", "not-an-object", "no-function", "no-id"],
)
def test_tool_arguments_the_loop_cannot_carry_are_a_malformed_step(
    stand_in: Any, entry: dict[str, Any]
) -> None:
    """An arguments value with no object behind it names a call that cannot be recorded as made.

    The abort §V asks for is recorded against that call (S21), which only works if the mapping
    refuses it here instead of handing the loop a reshaped stand-in.
    """
    payload = {
        "choices": [{"message": {"content": "ok", "tool_calls": [entry]}}],
        "usage": {"total_tokens": 3},
    }
    _, base_url = stand_in(payload=payload)

    with pytest.raises(LogicFailure) as raised:
        LiveBackend(settings_at(base_url)).next_step(a_turn())

    assert raised.value.kind == "malformed_step"
    assert not isinstance(raised.value, TransientFailure)


def test_a_provider_id_that_looks_like_a_card_never_reaches_the_error_message(
    stand_in: Any,
) -> None:
    """§2 VI: the provider's own `call_id` is a field of the record, never of a message.

    `sanitize.py` refuses a 13-to-19 digit run as a personal-shaped value, and `record` rewrites
    the recorded id (T5), so the id belongs to the field. A refusal that interpolates it would
    make a provider that numbers its calls with a digit run unable to produce any trace.
    """
    payload = {
        "choices": [
            {
                "message": {
                    "content": "ok",
                    "tool_calls": [
                        {
                            "id": "4111111111111111",
                            "type": "function",
                            "function": {"name": "read_document", "arguments": "soon"},
                        }
                    ],
                }
            }
        ],
        "usage": {"total_tokens": 3},
    }
    _, base_url = stand_in(payload=payload)

    with pytest.raises(LogicFailure) as raised:
        LiveBackend(settings_at(base_url)).next_step(a_turn())

    assert raised.value.kind == "malformed_step"
    assert re.search(r"(?<!\d)\d(?:[ -]?\d){12,18}(?!\d)", str(raised.value)) is None


def test_the_backend_never_retries_a_failed_request(stand_in: Any) -> None:
    """S3/§V: the wire classifies and the loop decides, so one turn is one request.

    A backend that retried inside itself would make the failed attempt invisible, and §V's
    attempt → error → retry sequence unrecordable.
    """
    recorder, base_url = stand_in(status=500, payload={"error": {"message": "upstream is unwell"}})

    with pytest.raises(TransientFailure) as raised:
        LiveBackend(settings_at(base_url)).next_step(a_turn())

    assert raised.value.kind == "provider_error"
    assert len(recorder.requests) == 1


def test_the_backend_passes_its_timeout_to_the_wire(stand_in: Any) -> None:
    """The declared 60 s default is not used silently when a caller asks for a shorter deadline."""
    _, base_url = stand_in(delay=0.4)

    with pytest.raises(TransientFailure) as raised:
        LiveBackend(settings_at(base_url), timeout=0.05).next_step(a_turn())

    assert raised.value.kind == "timeout"


def test_the_backend_repr_does_not_carry_the_key() -> None:
    """S2: the backend holds the settings, so its ``repr`` is the shortest path to a log line."""
    backend = LiveBackend(settings_at("http://127.0.0.1:9"))

    assert backend.timeout == 60.0
    assert KEY not in repr(backend)
    assert KEY not in str(backend)
