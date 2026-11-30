"""Command surface: ``python -m autopsy <command>``.

Three commands are the whole public surface (PLAN §2): ``build`` (traces ->
store), ``demo`` (run the three queries and print the report), ``verify``
(rebuild into a temporary store and compare normalized query results).

``build`` works as of M2 and ``demo`` as of M4. ``verify`` is still a stub, and a stub here is
not a placeholder that pretends: it prints why it cannot run yet, names the milestone that
implements it, and exits with a non-zero code, so no caller, script or judge can mistake "nothing
happened" for success (constitution §VII).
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

PROGRAM = "python -m autopsy"

# Distinct from 1 (a real failure) and from 2 (argparse usage error): "this
# command exists, it is simply not built yet".
EXIT_NOT_IMPLEMENTED = 3
EXIT_FAILURE = 1

_NOT_IMPLEMENTED_HELP = " (not implemented yet: exits %d)" % EXIT_NOT_IMPLEMENTED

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


def _pending(command: str, milestone: str, detail: str) -> int:
    """Report a stub honestly and return its exit code."""
    print(f"{PROGRAM} {command}: not implemented yet ({milestone}).", file=sys.stderr)
    print(detail, file=sys.stderr)
    return EXIT_NOT_IMPLEMENTED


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


def verify(_: argparse.Namespace) -> int:
    """Rebuild into a temporary store and compare normalized query results."""
    return _pending(
        "verify",
        "M4, regeneration check",
        "Nothing was compared: it needs build, the three queries and the committed store.",
    )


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
        "verify",
        help="rebuild and compare against the committed store" + _NOT_IMPLEMENTED_HELP,
    )
    run_verify.set_defaults(handler=verify)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse ``argv`` and run one command, returning its exit code."""
    args = build_parser().parse_args(sys.argv[1:] if argv is None else list(argv))
    return int(args.handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
