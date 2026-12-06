"""Append-only, per-run structured Event snapshots for the V1.6 audit slice.

B1 (V1.6-B1) records already-built Event snapshots per run and can replay them
without recomputing. B2 (V1.6-B2) adds a single OPTIONAL per-row ``source_key``
("<ticket_id>:<session_id>" for SZBO) that names the source-side session as
OBSERVED in this run only — it is NOT a lifecycle-stable key, never a cross-run
match key, and never a substitute for an absent key.

This module intentionally does not import or invoke deduplication, identity,
normalization, classification, or lifecycle code. It records already-built
Event snapshots and can replay those snapshots without recomputing them.

Hash rule (fixed): ``snapshot_hash`` covers ONLY the complete ``event_json``
(payload sha256). Observation metadata (``obs_id``, ``seq``, ``run_id``,
``source``, ``source_url``, ``observed_at``, ``source_key``) is NEVER included.
This keeps B1 hash semantics and historical files byte-identical."""
from __future__ import annotations

import re
import hashlib
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
SOURCE = "szdjy"
OUTCOMES = {"ok_with_output", "ok_zero", "partial_failure", "full_failure"}

# Allowed characters in a derived filename prefix: ASCII letters, digits,
# underscore, hyphen. Everything else (path separators, dots, whitespace,
# and any other punctuation) is scrubbed away so a ``source`` string can never
# escape the audit directory or produce ``.``/``..``/empty prefixes.
_SAFE_PREFIX_RE = re.compile(r"[^A-Za-z0-9_-]")


def _safe_prefix(source: str) -> str:
    """Derive a path-safe NDJSON filename prefix from a ``source`` string.

    Strict validation (per V1.6-B2 spec):
      * rejects empty / whitespace-only input with ValueError;
      * rejects ANY path separator (``/`` or ``\\``) outright — separators are
        a traversal/escape vector and the source is refused, never renamed;
      * scrubs the remaining illegal filename characters (anything outside
        ``[A-Za-z0-9_-]``, e.g. ``.``, spaces, punctuation) to ``_``;
      * rejects a scrubbed result that is empty, ``.`` or ``..``.

    The caller builds ``f"{prefix}-{run_id}.ndjson"`` inside a dedicated
    directory. ``"szdjy" -> "szdjy"`` and ``"szbo" -> "szbo"`` verbatim, so the
    SZDJY ``szdjy-<uuid>.ndjson`` B1 naming stays byte-identical."""
    if not source or not source.strip():
        raise ValueError("source is required")
    stripped = source.strip()
    if "/" in stripped or "\\" in stripped:
        raise ValueError(f"source must not contain a path separator: {source!r}")
    # refuse dot-path traversal special-names and any "..x" prefix BEFORE the
    # scrub, so "." / ".." / "..." / "../.." etc. can never become a hidden or
    # parent directory name (scrubbing alone would turn them into "_").
    if stripped in {".", ".."} or stripped.startswith(".."):
        raise ValueError(f"source is not a safe filename prefix: {source!r}")
    prefix = _SAFE_PREFIX_RE.sub("_", stripped)
    if not prefix:
        raise ValueError(f"source derives no safe filename prefix: {source!r}")
    return prefix


def _encode_source_key(ticket_id, session_id) -> str:
    """Encode a source-side session key as ``"<ticket_id>:<session_id>"``.

    Only valid when both components are present and NOT empty. SZBO's two
    components are pure digits (ticket_id from the calendar link, session_id
    from the ASMX row index-0), so the ``:`` separator is unambiguous. Callers
    MUST bind the key from the SAME session object that built the Event — never
    re-derive it from title/date/event_id/hash/URL."""
    if not ticket_id or not session_id:
        raise ValueError("source_key requires both ticket_id and session_id")
    return f"{ticket_id}:{session_id}"


def _decode_source_key(key: str) -> tuple:
    """Split a ``"<ticket_id>:<session_id>"`` source key back into its pair.

    Round-trip inverse of :func:`_encode_source_key`. Exposed for tests to
    prove the encoding is unambiguous and lossless."""
    ticket_id, _, session_id = key.partition(":")
    return ticket_id, session_id


def now_local_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _json_line(row: dict[str, Any]) -> bytes:
    return (json.dumps(row, ensure_ascii=False, separators=(",", ":"),
                       sort_keys=True) + "\n").encode("utf-8")


def _snapshot_hash(event_json: dict[str, Any]) -> str:
    payload = json.dumps(event_json, ensure_ascii=False, separators=(",", ":"),
                         sort_keys=True).encode("utf-8")
    return "sha256-" + hashlib.sha256(payload).hexdigest()


def _write_all(fd: int, payload: bytes) -> None:
    view = memoryview(payload)
    while view:
        written = os.write(fd, view)
        if written <= 0:
            raise OSError("short write while appending audit row")
        view = view[written:]


class RunHandle:
    """One exclusively-created NDJSON run. Existing files are never resumed."""

    def __init__(self, fd: int, path: Path, run_id: str, source: str):
        self._fd = fd
        self.path = path
        self.run_id = run_id
        self.source = source
        self._seq = 0
        self._closed = False
        self.audit_errors = 0
        self.events_recorded = 0

    def append_event(self, event: Any, observed_at: str,
                     source_key: str | None = None) -> dict[str, Any]:
        if self._closed:
            raise ValueError("audit run is already closed")
        event_json = event.to_dict()
        seq = self._seq
        self._seq += 1
        row = {
            "type": "event",
            "schema_version": SCHEMA_VERSION,
            "run_id": self.run_id,
            "seq": seq,
            "obs_id": f"{self.run_id}:{seq}",
            "source": event_json.get("source"),
            "source_url": event_json.get("source_url"),
            "observed_at": observed_at,
            "event_json": event_json,
            "snapshot_hash": _snapshot_hash(event_json),
        }
        # source_key is an optional OBSERVED source-side key. It lives at the
        # row level (NOT inside event_json, which stays the frozen Event payload)
        # and is omitted entirely when absent — never substituted with event_id,
        # a content hash, title/date fingerprint or URL. It is NOT lifecycle
        # stable and NOT a cross-run match key.
        if source_key is not None:
            row["source_key"] = source_key
        try:
            _write_all(self._fd, _json_line(row))
            os.fsync(self._fd)
            self.events_recorded += 1
        except OSError:
            self.audit_errors += 1
            raise
        return row

    def finish(self, outcome: str, events_emitted: int, page_errors: int,
               finished_at: str) -> dict[str, Any]:
        if outcome not in OUTCOMES:
            raise ValueError(f"unsupported audit outcome: {outcome}")
        if self._closed:
            raise ValueError("audit run is already closed")
        if events_emitted < 0 or page_errors < 0:
            raise ValueError("counts cannot be negative")
        row = {
            "type": "run_meta",
            "schema_version": SCHEMA_VERSION,
            "run_id": self.run_id,
            "source": self.source,
            "run_finished_at": finished_at,
            "outcome": outcome,
            "events_emitted": events_emitted,
            "page_errors": page_errors,
        }
        try:
            _write_all(self._fd, _json_line(row))
            os.fsync(self._fd)
        finally:
            self._closed = True
            os.close(self._fd)
        return row

    def abort_close(self) -> None:
        """Close after an unexpected failure, leaving a replay-detectable run."""
        if not self._closed:
            self._closed = True
            os.close(self._fd)


def start(source: str, started_at: str, app_version: str,
          directory: str | os.PathLike[str]) -> tuple[str, RunHandle]:
    """Create and fsync a fresh header before the caller performs network I/O."""
    if not source or not app_version:
        raise ValueError("source and app_version are required")
    prefix = _safe_prefix(source)  # raises on empty/invalid -> no file created
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    run_id = uuid.uuid4().hex
    path = root / f"{prefix}-{run_id}.ndjson"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(path, flags, 0o600)
    handle = RunHandle(fd, path, run_id, source)
    header = {
        "type": "run_header",
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "source": source,
        "run_started_at": started_at,
        "app_version": app_version,
        "status": "STARTED",
    }
    try:
        _write_all(fd, _json_line(header))
        os.fsync(fd)
    except OSError:
        handle.abort_close()
        raise
    return run_id, handle


def replay(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Read structured snapshots in sequence order; malformed lines are counted."""
    rows: list[dict[str, Any]] = []
    corrupted_lines = 0
    with Path(path).open("r", encoding="utf-8") as stream:
        for line in stream:
            try:
                row = json.loads(line)
                if not isinstance(row, dict) or row.get("type") not in {
                        "run_header", "event", "run_meta"}:
                    raise ValueError("invalid row shape/type")
                rows.append(row)
            except (json.JSONDecodeError, ValueError):
                corrupted_lines += 1

    headers = [r for r in rows if r["type"] == "run_header"]
    metas = [r for r in rows if r["type"] == "run_meta"]
    events = [r for r in rows if r["type"] == "event"]
    if len(headers) > 1 or len(metas) > 1:
        corrupted_lines += max(0, len(headers) - 1) + max(0, len(metas) - 1)
    header = headers[0] if headers else None
    meta = metas[-1] if metas else None
    run_id = header.get("run_id") if header else (meta.get("run_id") if meta else None)
    valid_events = [r for r in events if r.get("run_id") == run_id and
                    isinstance(r.get("seq"), int) and isinstance(r.get("event_json"), dict)]
    corrupted_lines += len(events) - len(valid_events)
    valid_events.sort(key=lambda r: r["seq"])
    return {
        "run_id": run_id,
        "status": "incomplete" if header and not meta else ("complete" if meta else "missing_header"),
        "header": header,
        "meta": meta,
        "events": [r["event_json"] for r in valid_events],
        "event_rows": valid_events,
        "corrupted_lines": corrupted_lines,
    }
