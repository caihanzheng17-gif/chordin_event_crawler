"""V1.7-B5: offline candidate JSON export CLI (read-only delivery).

Reads one or more existing V1.6/B1-B3 audit NDJSON runs (a mix of explicit
files and/or ``--audit-dir`` directories, matching the B4 index input model),
reuses the accepted B4 layers untouched:

  * ``candidate_index.index_runs``          -> base CandidateIndex
  * ``bridge_candidate.index_runs_with_bridge`` -> BridgedCandidateIndex
  * ``candidate_export.render_candidate_index`` -> deterministic JSON **string**

and writes exactly ONE JSON file to a caller-supplied ``--output`` path using a
strict, atomic, no-clobber publish. This script only ever *delivers* a candidate
JSON document; it never merges/confirms anything (``merged``/``confirmed`` stay
``false`` in the output), never writes back into an audit run, and never invents
``observed_at`` / a stable cross-run id / a cancel / an absence.

File-safety invariants (the sole reason this CLI exists):

  S1  ``--output`` is REQUIRED. No default path, no silent choice; an error is
      written to stderr and the process exits non-zero.
  S2  A target that already exists is REFUSED (no ``--force``). The existing
      content is never touched.
  S3  The parent directory must already exist; it is never created recursively.
  S4  The output path is compared to the input audit directories on RESOLVED
      absolute paths (``..`` and symlinks resolved). If the resolved output
      falls inside any resolved input audit directory (or equals one), it is
      refused. A path that cannot be resolved is also refused — we never fall
      back to a string-prefix comparison or a guess.
  S5  All input is fully read, validated and rendered to the final JSON bytes
      BEFORE anything is written.
  S6  The ONLY publish path is: an exclusively-created temp file in the SAME
      directory as the target -> full write -> flush + fsync ->
      ``os.link(temp, final)`` atomic no-clobber -> remove the temp. We never
      write directly to the final name.
  S7  On any failure the final file is never half-written (it only ever appears
      via the atomic link) and this process's temp file is removed. We never
      touch any other file.
  S8  Input audit NDJSON bytes are never modified (they are only ever read).
  S9  Output bytes are deterministic: identical input -> identical bytes across
      any output path. The randomized temp name never enters the JSON content
      (the JSON is rendered before the temp name is even chosen).
  S10 exit/stdout/stderr: success -> 0 + a readable summary with candidate
      counts; any error -> non-zero + a diagnostic on stderr. Errors are never
      swallowed and success is never claimed on a failure.
  S11 an injectable no-clobber publish seam (`publish`) and an injectable
      temp-write seam (`write_bytes`) let tests deterministically reproduce a
      mid-write failure and a "target appeared between the pre-check and the
      publish" race — never by permission errors or real race timing.

Run from the repository root (like the other smoke/export scripts):

    python scripts/export_candidates.py --audit-dir <dir> --output out.json
    python scripts/export_candidates.py run1.ndjson run2.ndjson --output out2.json

Exit codes: 0 success; 2 any user/IO error (argparse usage errors also exit 2).
"""
from __future__ import annotations

import argparse
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Callable, List, Optional

# The pipeline/models/sources package lives in chordin_event_crawler/. Put it on
# sys.path (like the other scripts/*.py smokes) so this script runs from the
# repo root via `python scripts/export_candidates.py ...`. Re-inserting the
# already-importable package dir is harmless when imported from tests.
_PKG_ROOT = (Path(__file__).resolve().parent.parent / "chordin_event_crawler")
if str(_PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(_PKG_ROOT))

from chordins_core.pipeline import bridge_candidate, candidate_export  # noqa: E402


# ---------------------------------------------------------------------------
# Public exit-code + error contract -----------------------------------------
# ---------------------------------------------------------------------------

class CLIError(Exception):
    """A user-facing, safe error: message goes to stderr, exit is non-zero."""


def main(argv: Optional[List[str]] = None, *,
         publish: Optional[Callable[[Path, Path], Any]] = None,
         write_bytes: Optional[Callable[[Path, bytes], Any]] = None) -> int:
    """Run the CLI and return a process exit code (0 on success).

    ``publish(temp, final)`` and ``write_bytes(path, data)`` are injectable
    seams (answers the S11 requirement). The defaults implement the S6 atomic
    no-clobber publish and the exclusive full-write+fsync respectively.
    """
    try:
        _run(argv if argv is not None else sys.argv[1:],
             publish=(publish if publish is not None else _default_publish),
             write_bytes=(write_bytes if write_bytes is not None
                          else _default_write_bytes))
        return 0
    except CLIError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except SystemExit as exc:          # argparse usage errors
        code = exc.code
        return int(code) if isinstance(code, int) else 2


# ---------------------------------------------------------------------------
# Publish / write seams (the ONLY file-writing primitives) ------------------
# ---------------------------------------------------------------------------

def _default_write_bytes(path: Path, data: bytes) -> None:
    """Write ``data`` fully to an already-created (exclusive) temp file and
    fsync it so the bytes are on disk before the atomic publish.

    The temp file is created exclusively by :func:`_create_temp` (O_EXCL, never
    clobbering an existing temp). Here we open it O_WRONLY (no O_CREAT — it must
    already exist, so we can never accidentally create/reuse another file) and
    loop the write to completion, then fsync."""
    flags = os.O_WRONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(path, flags)
    try:
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError("short write while publishing candidate export")
            view = view[written:]
        os.fsync(fd)
    finally:
        os.close(fd)


def _default_publish(temp: Path, final: Path) -> None:
    """Atomic no-clobber publish: hard-link the completed temp onto the final
    name. ``os.link`` refuses (FileExistsError) if ``final`` already exists, so
    the final name appears atomically and is NEVER overwritten.

    ``temp`` and ``final`` are in the same directory (same filesystem), so the
    hard link is atomic. If the platform has no ``os.link`` (or it cannot
    guarantee no-clobber), the caller fails closed — it never falls back to a
    plain copy/overwrite that could leave a half final file."""
    os.link(temp, final)     # FileExistsError -> concurrent/existing target


def _create_temp(parent: Path, final_name: str) -> Path:
    """Create a process-exclusive temp file (O_EXCL) in ``parent``.

    The name embeds a fresh random hex so it can never collide with a leftover
    temp from a concurrent process; O_EXCL refuses to retake an existing name.
    The random name is only ever a *filename* — it is never part of the JSON
    content (which is rendered before this is called)."""
    name = f".{final_name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    path = parent / name
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(path, flags, 0o600)
    os.close(fd)
    return path


def _remove(path: Path) -> None:
    """Best-effort removal of a temp we created; a missing temp is fine."""
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Path resolution & isolation (S4) -------------------------------------------
# ---------------------------------------------------------------------------

def _within(resolved_path: Path, resolved_dir: Path) -> bool:
    """True if ``resolved_path`` equals or is inside ``resolved_dir``.

    Both are RESOLVED absolute paths (``..`` and symlinks already expanded).
    The comparison is done on the normalized-cased strings so a prefix check
    cannot be tricked by ``..``, a symlink, or a Windows case difference."""
    p = os.path.normcase(str(resolved_path))
    d = os.path.normcase(str(resolved_dir))
    return p == d or p.startswith(d.rstrip(os.sep) + os.sep)


def _resolve_required(path: Path, what: str) -> Path:
    """Resolve ``path`` to an absolute path, refusing on failure.

    A path that cannot be resolved (unreachable parent / permission / broken
    symlink) is a SAFE rejection — we never guess or fall back to a string
    comparison (S4)."""
    try:
        return path.resolve()          # strict=False: missing final is allowed
    except OSError as exc:
        raise CLIError(
            f"cannot resolve {what} {str(path)!r}: {exc}") from exc


# ---------------------------------------------------------------------------
# Argument parsing -----------------------------------------------------------
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="export_candidates",
        description="Offline candidate JSON export from V1.6 audit NDJSON runs "
                    "(atomic, no-clobber, read-only delivery).")
    p.add_argument("runs", nargs="*", metavar="RUN",
                   help="input audit NDJSON run file(s) and/or directory(ies) "
                        "of runs (each dir expands to its *.ndjson)")
    p.add_argument("--audit-dir", action="append", default=[],
                   metavar="DIR", help="input audit directory (repeatable)")
    p.add_argument("--output", required=True, metavar="FILE",
                   help="the single output JSON file path (required; never "
                        "overwritten)")
    return p


# ---------------------------------------------------------------------------
# The pipeline: read -> render -> safe-publish ------------------------------
# ---------------------------------------------------------------------------

def _run(argv: List[str], *, publish: Callable[[Path, Path], Any],
         write_bytes: Callable[[Path, bytes], Any]) -> None:
    parser = _build_parser()
    args = parser.parse_args(argv)          # argparse enforces --output (S1)

    output_arg = args.output.strip()
    if not output_arg:
        raise CLIError("--output is required and must not be empty")

    run_paths: List[Path] = [Path(r) for r in (list(args.runs) + args.audit_dir)]
    if not run_paths:
        raise CLIError("no input: pass one or more run file(s) and/or "
                       "--audit-dir")

    # ---- S4: resolved-path isolation before anything is written -----------
    output_path = _resolve_required(Path(output_arg), "output path")
    audit_dirs: List[Path] = []
    for rp in run_paths:
        rr = _resolve_required(rp, "input path")
        if rr.is_dir():
            audit_dirs.append(rr)
    for ad in audit_dirs:
        if _within(output_path, ad):
            raise CLIError(
                f"output {str(output_path)!r} resolves inside input audit "
                f"directory {str(ad)!r}; refusing to write there")

    # ---- S3: parent must already exist (never created recursively) --------
    out_parent = output_path.parent
    if not out_parent.is_dir():
        raise CLIError(
            f"output parent directory {str(out_parent)!r} does not exist; "
            "refusing to create it")

    # ---- S5: fully read + validate + render BEFORE any write ---------------
    try:
        index = bridge_candidate.index_runs_with_bridge(*run_paths)
        text = candidate_export.render_candidate_index(index)
    except Exception as exc:                 # bad run / corrupt input
        raise CLIError(f"cannot build candidate export from input: {exc}") from exc
    data = text.encode("utf-8")
    final_name = output_path.name

    # ---- S2/S6: atomic no-clobber publish ----------------------------------
    # Friendly pre-check for a clean diagnostic; the atomic os.link is the real
    # guard, so a concurrent creation between here and the link still fails
    # safely (S2 / M7).
    # Refuse if the target exists in ANY form — a regular file, a symlink to a
    # real target, or even a broken symlink (Path.exists() is False for the
    # latter, so a separate is_symlink() check is required: a broken symlink is
    # still an existing directory entry we must not silently replace).
    if output_path.exists() or output_path.is_symlink():
        raise CLIError(f"output {str(output_path)!r} already exists; refusing "
                       "to overwrite (no --force)")

    temp = _create_temp(out_parent, final_name)
    try:
        try:
            write_bytes(temp, data)          # full write + fsync
            publish(temp, output_path)       # atomic no-clobber (S6)
        except FileExistsError as exc:
            # S2 / M7: the target appeared between the pre-check and the atomic
            # link (or was already there). We safely refuse, never overwrite,
            # and the finally below removes our temp. Existing content is kept.
            raise CLIError(
                f"output {str(output_path)!r} already exists / was created "
                f"concurrently; refusing to overwrite (existing content "
                f"preserved)") from exc
        except CLIError:
            raise
        except OSError as exc:
            raise CLIError(
                f"failed to publish {str(output_path)!r}: {exc}") from exc
    finally:
        _remove(temp)                        # S7: this temp is always cleaned

    # ---- success: report counts on stdout (S10) ----------------------------
    counts = index.count_by_reason()
    summary = ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none"
    print(f"wrote {str(output_path)!r} "
          f"(runs={len(index.runs)}, observations={len(index.observations)}, "
          f"candidates={len(index.candidates)}; {summary})")


if __name__ == "__main__":
    sys.exit(main())
