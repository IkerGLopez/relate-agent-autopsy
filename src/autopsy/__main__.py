"""Command surface: ``python -m autopsy <command>``.

Three commands are the demonstration surface (PLAN §2): ``build`` (traces ->
store), ``demo`` (run the three queries and print the report), ``verify``
(rebuild into a temporary store and compare normalized query results). All three
work as of M4, and all three run from committed traces with no key and no network.

``record`` is the fourth command and a different kind of thing: the optional producer of traces
(``odd/tasks/m7-live-path.md``). It is the only command that reads a credential and the only one
that talks to a provider, so both imports it needs happen inside its handler: ``import
autopsy.__main__`` must not reach the live transport (principle IV, S1).

Two promises hold for every command: what it did is printed on stdout, why it
failed on stderr, and no command returns 0 for work it did not do (constitution
§VII). ``verify`` in particular exits 1 when it finds a difference: a check that
answered 0 with a differing stderr would be read as a pass by every script.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from autopsy.build import BuildError, build_store
from autopsy.corpus import CorpusError
from autopsy.graph import GraphError
from autopsy.policies import PolicyError
from autopsy.queries import QueryError
from autopsy.report import ReportError, emit, render_report
from autopsy.sanitize import SanitizationError
from autopsy.store import RelateError, RelateNotFound
from autopsy.traces import TraceError
from autopsy.verify import summary as verify_summary
from autopsy.verify import verify_bundle

PROGRAM = "python -m autopsy"

# Distinct from 1 (a real failure) and from 2 (argparse usage error).
EXIT_FAILURE = 1

#: A live run cannot start because its configuration is wrong: a missing or invalid environment
#: variable, an unknown provider, or a provider that refused the credential. Nothing ran, nothing
#: was written, and the code is the one a caller expects for "fix the invocation" (S4).
EXIT_USAGE = 2

#: The live handler's own limits. ``SESSION_ID_PATTERN`` is the trace contract's step-id prefix, so a
#: session whose id cannot prefix its steps is refused before a run is spent. A default title is the
#: task's first characters, because an untitled session reads as an anonymous one.
SESSION_ID_PATTERN = re.compile(r"^s[0-9]+$")
TITLE_LIMIT = 72

#: Every failure the build can raise on purpose, so one handler can report them
#: on stderr and still exit 1: a rejected trace, a rejected corpus, a rejected
#: rule, a refused statement, and a missing or failing ``relate`` binary.
_BUILD_FAILURES = (
    TraceError,
    CorpusError,
    GraphError,
    PolicyError,
    BuildError,
    RelateNotFound,
    RelateError,
)


#: Every failure the report can raise on purpose. The three §7 modes (missing bundle, a store that
#: is not a bundle of the declared format, a failed write) all answer `ReportError`; the statement
#: and CLI failures underneath it keep their own names, so the message says which one happened.
_REPORT_FAILURES = (ReportError, QueryError, RelateNotFound, RelateError)

#: Everything `verify` can fail on: the build failures above, plus the report contract it reads the
#: committed bundle through (missing bundle, wrong layout or format) and the statements themselves.
_VERIFY_FAILURES = (*_BUILD_FAILURES, ReportError, QueryError)


def build(args: argparse.Namespace) -> int:
    """Materialize the committed traces into ``store/autopsy.rl``."""
    try:
        graph = build_store(args.traces, args.corpus, args.policies, args.out)
    except _BUILD_FAILURES as error:
        print(f"{PROGRAM} build: {error}", file=sys.stderr)
        print(f"Nothing was written to {args.out}.", file=sys.stderr)
        return EXIT_FAILURE
    print(f"{args.out}: {graph.summary()}")
    return 0


def demo(args: argparse.Namespace) -> int:
    """Run the three demonstration queries and print the Markdown report."""
    try:
        emit(render_report())
    except _REPORT_FAILURES as error:
        print(f"{PROGRAM} demo: {error}", file=sys.stderr)
        print(
            "Nothing was reported: the report describes the store it was refused.",
            file=sys.stderr,
        )
        return EXIT_FAILURE
    return 0


def verify(args: argparse.Namespace) -> int:
    """Rebuild into a temporary store and compare normalized query results."""
    try:
        result = verify_bundle()
    except _VERIFY_FAILURES as error:
        print(f"{PROGRAM} verify: {error}", file=sys.stderr)
        print("Nothing was compared: the check stopped before it answered.", file=sys.stderr)
        return EXIT_FAILURE
    print(verify_summary(result), file=sys.stdout if result.equal else sys.stderr)
    return 0 if result.equal else EXIT_FAILURE


def record(args: argparse.Namespace) -> int:
    """Produce one trace from a live provider, or write nothing at all (S4, S9, S24).

    Both imports happen here, not at module scope: ``import autopsy.__main__`` must not reach the
    live transport, because every offline command shares this module and principle IV promises they
    run with no key, no network and no live model (S1). The five variables are read through
    ``resolve_live``, so a half-filled environment is refused naming every offender at once, and the
    key is never printed: it reaches one ``Authorization`` header and nothing this function writes.
    """
    import autopsy.record as producer
    import autopsy.transport as transport

    out = Path(args.out)
    started = producer.instant()
    try:
        settings = transport.resolve_live(os.environ)
        session = producer.Session(
            session_id=args.session_id,
            title=args.title if args.title is not None else args.task[:TITLE_LIMIT],
            started_at=started,
            model=f"{settings.provider}:{settings.model}",
            trace_path=_declared_trace_path(out),
            task_id=args.task_id,
            prompt=args.task,
            created_at=started,
        )
        production = producer.produce(
            backend=transport.LiveBackend(settings, timeout=args.timeout),
            caps=settings.caps,
            session=session,
            corpus_root=Path(args.corpus),
            out=out,
            k=args.k,
        )
    except transport.LiveConfigError as error:
        print(f"{PROGRAM} record: {error}", file=sys.stderr)
        print("Nothing was written: the live run never started.", file=sys.stderr)
        return EXIT_USAGE
    except (
        producer.ProducerError,
        SanitizationError,
        TraceError,
        CorpusError,
        OSError,
    ) as error:
        print(f"{PROGRAM} record: {error}", file=sys.stderr)
        print(f"Nothing was written to {out}.", file=sys.stderr)
        return EXIT_FAILURE
    print(
        f"{out}: {production.session_id}, {production.step_count} steps, "
        f"stopped: {production.stop_reason}"
    )
    return 0


def _declared_trace_path(out: Path) -> str:
    """The path a trace declares about itself, derived from where it is being written (OW20).

    A trace inside the tree — ``traces/live/<run>.json`` — declares that path relative to the
    working directory, which is the spelling a reader reproduces. A file outside it cannot be
    spelled relatively without a ``..`` segment the rule refuses, so it declares the one part it can
    corroborate: its own name.
    """
    try:
        return out.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return out.name


def _session_id(value: str) -> str:
    """Read ``--session-id``: the ``s<N>`` prefix every step id in the trace is built from."""
    if not SESSION_ID_PATTERN.match(value):
        raise argparse.ArgumentTypeError(
            f"expected a session id matching {SESSION_ID_PATTERN.pattern}, got {value!r}"
        )
    return value


def _positive_int(value: str) -> int:
    """Read a whole number of at least one: a retrieval of zero passages decides nothing."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected a whole number, got {value!r}") from None
    if number < 1:
        raise argparse.ArgumentTypeError(f"expected a number of at least 1, got {number}")
    return number


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the three commands."""
    parser = argparse.ArgumentParser(
        prog=PROGRAM,
        description="Agent Autopsy — a forensic report of agent decisions.",
    )
    subcommands = parser.add_subparsers(dest="command", required=True, metavar="<command>")

    build_parser_ = subcommands.add_parser(
        "build", help="materialize the committed traces into store/autopsy.rl"
    )
    build_parser_.add_argument(
        "--traces",
        default="traces",
        metavar="DIR",
        help="directory of trace files (default: traces)",
    )
    build_parser_.add_argument(
        "--corpus",
        default="corpus",
        metavar="DIR",
        help="directory of corpus documents (default: corpus)",
    )
    build_parser_.add_argument(
        "--policies",
        default="policies/policies.json",
        metavar="FILE",
        help="declared policies, digest-bound to the corpus (default: policies/policies.json)",
    )
    build_parser_.add_argument(
        "--out",
        default="store/autopsy.rl",
        metavar="FILE",
        help="bundle to write, replacing any previous one (default: store/autopsy.rl)",
    )
    build_parser_.set_defaults(handler=build)

    run_demo = subcommands.add_parser(
        "demo", help="run the three demonstration queries and print the report"
    )
    run_demo.set_defaults(handler=demo)

    run_verify = subcommands.add_parser(
        "verify", help="rebuild and compare against the committed store"
    )
    run_verify.set_defaults(handler=verify)

    run_record = subcommands.add_parser(
        "record",
        help="produce one trace from a live provider (the optional producer of traces)",
    )
    run_record.add_argument(
        "--out", required=True, metavar="FILE", help="trace file to write"
    )
    run_record.add_argument(
        "--corpus",
        default="corpus",
        metavar="DIR",
        help="directory of documents the run may read (default: corpus)",
    )
    run_record.add_argument(
        "--task", required=True, metavar="TEXT", help="the task prompt the session answers"
    )
    run_record.add_argument(
        "--session-id",
        required=True,
        type=_session_id,
        metavar="ID",
        help="session id, matching ^s[0-9]+$ (it prefixes every step id)",
    )
    run_record.add_argument(
        "--title",
        default=None,
        metavar="TEXT",
        help=f"session title (default: the task's first {TITLE_LIMIT} characters)",
    )
    run_record.add_argument(
        "--task-id", default="t1", metavar="ID", help="task id the session records (default: t1)"
    )
    run_record.add_argument(
        "--k",
        default=5,
        type=_positive_int,
        metavar="N",
        help="passages to retrieve for the seed conversation (default: 5)",
    )
    run_record.add_argument(
        "--timeout",
        default=60.0,
        type=float,
        metavar="SECONDS",
        help="deadline on one socket operation of a provider call (default: 60.0)",
    )
    run_record.set_defaults(handler=record)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse ``argv`` and run one command, returning its exit code."""
    args = build_parser().parse_args(sys.argv[1:] if argv is None else list(argv))
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
