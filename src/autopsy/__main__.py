"""Command surface: ``python -m autopsy <command>``.

Three commands are the whole public surface (PLAN §2): ``build`` (traces ->
store), ``demo`` (run the three queries and print the report), ``verify``
(rebuild into a temporary store and compare normalized query results). All three
work as of M4.

Two promises hold for every command: what it did is printed on stdout, why it
failed on stderr, and no command returns 0 for work it did not do (constitution
§VII). ``verify`` in particular exits 1 when it finds a difference: a check that
answered 0 with a differing stderr would be read as a pass by every script.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from autopsy.build import BuildError, build_store
from autopsy.corpus import CorpusError
from autopsy.graph import GraphError
from autopsy.policies import PolicyError
from autopsy.queries import QueryError
from autopsy.report import ReportError, emit, render_report
from autopsy.store import RelateError, RelateNotFound
from autopsy.traces import TraceError
from autopsy.verify import summary as verify_summary
from autopsy.verify import verify_bundle

PROGRAM = "python -m autopsy"

# Distinct from 1 (a real failure) and from 2 (argparse usage error).
EXIT_FAILURE = 1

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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse ``argv`` and run one command, returning its exit code."""
    args = build_parser().parse_args(sys.argv[1:] if argv is None else list(argv))
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
