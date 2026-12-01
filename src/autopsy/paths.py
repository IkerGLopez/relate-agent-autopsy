"""The declared-path rule the corpus and the traces share (`DESIGN.md` §2.1, OW20).

Why this module exists: `Document.path` and `Session.trace_path` are descriptive metadata, and the
build used to copy them from the command line, so `--corpus corpus` and `--corpus /abs/corpus`
wrote two different stores out of the same files. A path the store records is now a claim the file
makes about itself, and the build refuses a claim it cannot corroborate.

What corroboration is available: a file cannot know where the tree holding it was placed, so the
only check that needs no extra input is the tail of the resolved path the build reached — the
analogue of recomputing `text_sha256` from the chunk it describes. Segments are compared, never
characters, so `alcorpus/refunds.md` never satisfies `corpus/refunds.md`, and a copy parked under
another directory is refused instead of being recorded as if it were the committed one.
"""

from __future__ import annotations

from pathlib import Path


def shape_problem(declared: object) -> str | None:
    """Why ``declared`` is not a relative POSIX path, or ``None`` when it is one.

    One spelling has to survive every machine, so an absolute root, a backslash, ``.``, ``..`` and
    the leading ``./`` a normaliser would silently drop are all refused here rather than repaired.
    """
    if not isinstance(declared, str):
        return f"must be a string, found {type(declared).__name__}"
    if not declared:
        return "must not be empty"
    if "\\" in declared:
        return "must use '/' as its only separator"
    if declared.startswith("/"):
        return "must be relative to the tree, not absolute"
    if any(segment in ("", ".", "..") for segment in declared.split("/")):
        return "must not contain '', '.' or '..' segments"
    return None


def match_problem(declared: str, reached: Path) -> str | None:
    """Why ``reached`` is not the file ``declared`` names, or ``None`` when it is.

    The comparison is the tail of the path the build reached, part by part: the whole claim a file
    can make about its own location without being told where the tree lives. The path **as spelled**
    is tried first and its resolved target second, so a source reached through a symbolic link keeps
    the name the tree gives it instead of being refused because the link points elsewhere.

    Refusing a copy whose trailing segments differ is the guarantee; a copy that preserves them is
    accepted, and `content_hash` — not this rule — is what binds the text (review finding R3-002).
    """
    segments = tuple(declared.split("/"))
    resolved = reached.resolve()
    for candidate in (reached, resolved):
        if candidate.parts[-len(segments) :] == segments:
            return None
    detail = f"declared {declared!r} but the file reached was {resolved.as_posix()}"
    if reached.as_posix() != resolved.as_posix():
        detail += f" (as written: {reached.as_posix()})"
    return detail
