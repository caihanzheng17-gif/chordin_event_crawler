"""V1.8-B0-S1 local append-only candidate review ledger.

The ledger is bound to the exact bytes of a candidate-export snapshot. It stores
review events only; it never changes candidates or promotes them to confirmed
or merged associations.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator, Optional

SCHEMA = "candidate-review"
VERSION = 1
REASONS = {"EXACT_MATCH", "PROBABLE_DUPLICATE", "BRIDGE_ARTIST_ALIAS"}
DECISIONS = {"ACCEPT", "REJECT", "DEFER"}
EXIT_OK = 0
EXIT_INVALID = 2
EXIT_LOCKED = 3
EXIT_CORRUPT = 4
EXIT_REPLACED_NOT_DURABLE = "5A"
EXIT_REPLACE_UNKNOWN = "5B"
EXIT_WRITE_FAILED = 6
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_OBS_RE = re.compile(r"^[^:\r\n]+:[0-9]+$")
_DUMP_KWARGS = {"sort_keys": True, "ensure_ascii": False, "separators": (",", ":")}


class ReviewError(Exception):
    """Base error carrying the specified process exit code."""

    def __init__(self, message: str, code: int | str = EXIT_INVALID):
        super().__init__(message)
        self.code = code


class CorruptLedger(ReviewError):
    def __init__(self, message: str):
        super().__init__(message, EXIT_CORRUPT)


class ReplaceOutcomeUnknown(ReviewError):
    def __init__(self, message: str):
        super().__init__(message, EXIT_REPLACE_UNKNOWN)


class ReplacedNotDurable(ReviewError):
    def __init__(self, message: str):
        super().__init__(message, EXIT_REPLACED_NOT_DURABLE)


class LockUnavailable(ReviewError):
    def __init__(self, message: str):
        super().__init__(message, EXIT_LOCKED)


def snapshot_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def candidate_key(record: dict[str, Any]) -> tuple[str, str, str, str]:
    c = record["candidate"]
    return (record["snapshot_sha256"], c["obs_a"], c["obs_b"], c["reason"])


def _validate_record_shape(row: Any, line_no: int) -> None:
    def bad(message: str) -> None:
        raise CorruptLedger(f"line {line_no}: {message}")

    if not isinstance(row, dict):
        bad("record must be a JSON object")
    required = {"schema", "version", "snapshot_sha256", "candidate", "action",
                "decision", "decision_idx", "revokes_decision_idx", "actor", "at"}
    missing = required - row.keys()
    if missing:
        bad(f"missing fields: {', '.join(sorted(missing))}")
    if row["schema"] != SCHEMA or type(row["version"]) is not int or row["version"] != VERSION:
        bad("unsupported schema or version")
    sha = row["snapshot_sha256"]
    if not isinstance(sha, str) or not _SHA256_RE.fullmatch(sha):
        bad("snapshot_sha256 must be 64 lowercase hexadecimal characters")
    c = row["candidate"]
    if not isinstance(c, dict) or set(("obs_a", "obs_b", "reason")) - c.keys():
        bad("candidate must contain obs_a, obs_b, and reason")
    for key in ("obs_a", "obs_b"):
        if not isinstance(c[key], str) or not _OBS_RE.fullmatch(c[key]):
            bad(f"candidate.{key} must have run_id:seq form")
    if c["obs_a"] == c["obs_b"]:
        bad("candidate observations must differ")
    if not isinstance(c["reason"], str) or c["reason"] not in REASONS:
        bad("candidate.reason is not a supported candidate reason")
    if "path_hint" in row and row["path_hint"] is not None and not isinstance(row["path_hint"], str):
        bad("path_hint must be a string or null")
    if not isinstance(row["action"], str) or row["action"] not in {"DECIDE", "REVOKE"}:
        bad("action must be DECIDE or REVOKE")
    if not isinstance(row["actor"], str) or not row["actor"].strip():
        bad("actor must be a non-empty string")
    if not isinstance(row["at"], str):
        bad("at must be an ISO-8601 string")
    try:
        parsed_at = datetime.fromisoformat(row["at"].replace("Z", "+00:00"))
    except ValueError:
        bad("at must be an ISO-8601 timestamp")
    if parsed_at.tzinfo is None or parsed_at.utcoffset() != timezone.utc.utcoffset(parsed_at):
        bad("at must be a UTC ISO-8601 timestamp")
    if row["action"] == "DECIDE":
        if not isinstance(row["decision"], str) or row["decision"] not in DECISIONS:
            bad("DECIDE decision must be ACCEPT, REJECT, or DEFER")
        if type(row["decision_idx"]) is not int or row["decision_idx"] <= 0:
            bad("DECIDE decision_idx must be a positive integer")
        if row["revokes_decision_idx"] is not None:
            bad("DECIDE revokes_decision_idx must be null")
    else:
        if row["decision"] is not None or row["decision_idx"] is not None:
            bad("REVOKE decision and decision_idx must be null")
        if type(row["revokes_decision_idx"]) is not int or row["revokes_decision_idx"] <= 0:
            bad("REVOKE revokes_decision_idx must be a positive integer")


def validate_records(records: list[dict[str, Any]]) -> None:
    decisions: dict[tuple[str, str, str, str], dict[int, dict[str, Any]]] = {}
    revoked: dict[tuple[str, str, str, str], set[int]] = {}
    max_idx: dict[tuple[str, str, str, str], int] = {}
    for n, row in enumerate(records, 1):
        _validate_record_shape(row, n)
        key = candidate_key(row)
        if row["action"] == "DECIDE":
            idx = row["decision_idx"]
            bucket = decisions.setdefault(key, {})
            if idx in bucket:
                raise CorruptLedger(f"line {n}: duplicate decision_idx {idx} for candidate")
            if idx <= max_idx.get(key, 0):
                raise CorruptLedger(f"line {n}: decision_idx is not monotonically increasing")
            bucket[idx] = row
            max_idx[key] = idx
        else:
            idx = row["revokes_decision_idx"]
            if idx not in decisions.get(key, {}):
                raise CorruptLedger(f"line {n}: REVOKE references a missing or foreign DECIDE")
            seen = revoked.setdefault(key, set())
            if idx in seen:
                raise CorruptLedger(f"line {n}: DECIDE {idx} is revoked more than once")
            seen.add(idx)


def read_ledger(path: os.PathLike[str] | str) -> list[dict[str, Any]]:
    p = Path(path)
    try:
        data = p.read_bytes()
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise ReviewError(f"cannot read review file: {exc}", EXIT_INVALID) from exc
    if not data:
        return []
    if not data.endswith(b"\n"):
        raise CorruptLedger("ledger has a truncated final line (missing newline)")
    records: list[dict[str, Any]] = []
    for line_no, raw in enumerate(data.splitlines(), 1):
        try:
            row = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise CorruptLedger(f"line {line_no}: invalid UTF-8 JSON: {exc}") from exc
        _validate_record_shape(row, line_no)
        records.append(row)
    validate_records(records)
    return records


def _snapshot_candidates(snapshot: Path, expected_sha: Optional[str] = None) -> tuple[bytes, str, dict[str, Any]]:
    if expected_sha is not None and (not isinstance(expected_sha, str)
                                     or not _SHA256_RE.fullmatch(expected_sha)):
        raise ReviewError("expected snapshot_sha256 must be 64 lowercase hexadecimal characters")
    try:
        data = snapshot.read_bytes()
        actual = snapshot_sha256(data)
        if expected_sha is not None and actual != expected_sha:
            raise ReviewError("snapshot_sha256 does not match current snapshot bytes")
        doc = json.loads(data.decode("utf-8"))
    except ReviewError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReviewError(f"cannot verify candidate snapshot: {exc}") from exc
    if not isinstance(doc, dict) or not isinstance(doc.get("candidates"), list):
        raise ReviewError("snapshot has no candidates array")
    return data, actual, doc


def _canonical_candidate_in_doc(doc: dict[str, Any], obs_a: str, obs_b: str,
                                reason: Optional[str] = None) -> tuple[str, str, str]:
    if not isinstance(obs_a, str) or not isinstance(obs_b, str) or obs_a == obs_b:
        raise ReviewError("candidate observations must be distinct strings")
    if reason is not None and (not isinstance(reason, str) or reason not in REASONS):
        raise ReviewError("reason is not a supported candidate reason")
    wanted = {obs_a, obs_b}
    matches = []
    for candidate in doc["candidates"]:
        if not isinstance(candidate, dict):
            continue
        ca, cb = candidate.get("obs_a"), candidate.get("obs_b")
        if not isinstance(ca, str) or not isinstance(cb, str):
            continue
        if {ca, cb} == wanted and (reason is None or candidate.get("reason") == reason):
            matches.append(candidate)
    if len(matches) != 1:
        raise ReviewError("candidate pair does not resolve to exactly one row in snapshot")
    row = matches[0]
    if row.get("reason") not in REASONS:
        raise ReviewError("snapshot candidate has an unsupported reason")
    return row["obs_a"], row["obs_b"], row["reason"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _lock_path(review_file: Path) -> Path:
    return review_file.with_name(f".{review_file.name}.lock")


def _remove_owned_lock(lock: Path, identity: tuple[int, int], token: str) -> None:
    try:
        st = lock.stat(follow_symlinks=False)
        if (st.st_dev, st.st_ino) != identity:
            return
        current = json.loads(lock.read_text(encoding="utf-8"))
        if current.get("pid") == os.getpid() and current.get("token") == token:
            lock.unlink()
    except FileNotFoundError:
        pass
    except (OSError, json.JSONDecodeError):
        # Never remove a lock whose current ownership cannot be verified.
        pass


@contextmanager
def _exclusive_lock(review_file: Path, actor: str) -> Iterator[str]:
    lock = _lock_path(review_file)
    token = uuid.uuid4().hex
    payload = json.dumps({"pid": os.getpid(), "token": token, "actor": actor}, **_DUMP_KWARGS).encode("utf-8")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    try:
        fd = os.open(lock, flags, 0o600)
    except FileExistsError as exc:
        raise LockUnavailable(f"review lock already exists: {lock}") from exc
    except OSError as exc:
        raise LockUnavailable(f"cannot create review lock: {exc}") from exc
    lock_stat = os.fstat(fd)
    lock_identity = (lock_stat.st_dev, lock_stat.st_ino)
    try:
        view = memoryview(payload)
        while view:
            n = os.write(fd, view)
            if n <= 0:
                raise LockUnavailable("short write while creating review lock")
            view = view[n:]
        os.fsync(fd)
    except BaseException:
        try:
            os.close(fd)
        except OSError:
            pass
        _remove_owned_lock(lock, lock_identity, token)
        raise
    try:
        os.close(fd)
    except OSError as exc:
        _remove_owned_lock(lock, lock_identity, token)
        raise LockUnavailable(f"cannot close review lock: {exc}") from exc
    try:
        yield token
    finally:
        _remove_owned_lock(lock, lock_identity, token)


def _write_full_temp(path: Path, data: bytes) -> tuple[int, int]:
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    fd = os.open(path, flags, 0o600)
    st = os.fstat(fd)
    open_fd: Optional[int] = fd
    try:
        view = memoryview(data)
        while view:
            n = os.write(fd, view)
            if n <= 0:
                raise OSError("short write to review temp file")
            view = view[n:]
        os.fsync(fd)
    except OSError:
        try:
            os.close(fd)
        except OSError:
            pass
        open_fd = None
        _remove_owned_temp(path, (st.st_dev, st.st_ino))
        raise
    finally:
        if open_fd is not None:
            os.close(open_fd)
    return st.st_dev, st.st_ino


def _remove_owned_temp(path: Path, identity: tuple[int, int]) -> None:
    try:
        st = path.stat(follow_symlinks=False)
        if (st.st_dev, st.st_ino) == identity:
            path.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass


def _fsync_dir(directory: Path) -> None:
    if os.name == "nt":
        raise OSError("directory fsync is not supported by this implementation on Windows")
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _atomic_replace(review_file: Path, records: list[dict[str, Any]], *,
                    replace: Callable[[str, str], Any] = os.replace,
                    fsync_dir: Callable[[Path], Any] = _fsync_dir) -> None:
    data = b"".join(json.dumps(r, **_DUMP_KWARGS).encode("utf-8") + b"\n" for r in records)
    try:
        old_stat = review_file.stat(follow_symlinks=False)
        old_identity: Optional[tuple[int, int]] = (old_stat.st_dev, old_stat.st_ino)
        old_data: Optional[bytes] = review_file.read_bytes()
    except FileNotFoundError:
        old_identity = None
        old_data = None
    except OSError as exc:
        raise ReviewError(f"cannot inspect existing review file: {exc}", EXIT_INVALID) from exc
    temp = review_file.with_name(f".{review_file.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    try:
        identity = _write_full_temp(temp, data)
    except OSError as exc:
        raise ReviewError(f"pre-replace write failed: {exc}", EXIT_WRITE_FAILED) from exc
    try:
        try:
            replace(str(temp), str(review_file))
        except OSError as exc:
            # Exact equality proves the replace did not take effect. Otherwise
            # remain conservative and report an indeterminate commit outcome.
            try:
                try:
                    now_stat = review_file.stat(follow_symlinks=False)
                    now_identity: Optional[tuple[int, int]] = (now_stat.st_dev, now_stat.st_ino)
                    now = review_file.read_bytes()
                except FileNotFoundError:
                    now_identity = None
                    now = None
            except OSError:
                now = object()
                now_identity = object()
            if now_identity == old_identity and now == old_data:
                raise ReviewError(f"replace failed before taking effect: {exc}", EXIT_WRITE_FAILED) from exc
            raise ReplaceOutcomeUnknown(f"replace outcome is unknown: {exc}") from exc
        try:
            fsync_dir(review_file.parent)
        except OSError as exc:
            raise ReplacedNotDurable(f"file replaced but directory fsync failed: {exc}") from exc
    finally:
        _remove_owned_temp(temp, identity)


def _make_record(sha: str, candidate: tuple[str, str, str], action: str,
                 actor: str, decision: Optional[str], idx: Optional[int],
                 revoke_idx: Optional[int], path_hint: Optional[str]) -> dict[str, Any]:
    row: dict[str, Any] = {
        "schema": SCHEMA, "version": VERSION, "snapshot_sha256": sha,
        "candidate": {"obs_a": candidate[0], "obs_b": candidate[1], "reason": candidate[2]},
        "action": action, "decision": decision, "decision_idx": idx,
        "revokes_decision_idx": revoke_idx, "actor": actor, "at": _now(),
    }
    if path_hint is not None:
        row["path_hint"] = path_hint
    return row


def history(review_file: os.PathLike[str] | str, *, snapshot: Optional[os.PathLike[str] | str] = None,
            obs_a: Optional[str] = None, obs_b: Optional[str] = None,
            reason: Optional[str] = None) -> dict[str, Any]:
    p = Path(review_file)
    records = read_ledger(p)
    sha: Optional[str] = None
    snapshot_status = "not_requested"
    snapshot_doc: Optional[dict[str, Any]] = None
    if snapshot is not None:
        try:
            _, sha, snapshot_doc = _snapshot_candidates(Path(snapshot))
            snapshot_status = "verified"
        except (OSError, ReviewError):
            snapshot_status = "snapshot_unverifiable"
    candidate_filter_requested = obs_a is not None or obs_b is not None
    candidate_filter_applied = False
    if candidate_filter_requested:
        if not obs_a or not obs_b:
            raise ReviewError("both --obs-a and --obs-b are required for candidate history")
        if snapshot is None:
            raise ReviewError("candidate history requires --snapshot")
        if snapshot_doc is None:
            # Do not imply UNSEEN for an unverified candidate. Present existing
            # decisions, but disclose that the requested filter could not run.
            selected = records
        else:
            canon = _canonical_candidate_in_doc(snapshot_doc, obs_a, obs_b, reason)
            key = (sha, *canon)
            selected = [r for r in records if candidate_key(r) == key]
            candidate_filter_applied = True
    elif sha is not None:
        selected = [r for r in records if r["snapshot_sha256"] == sha]
    else:
        selected = records
    states: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    for r in selected:
        key = candidate_key(r)
        state = states.setdefault(key, {"decisions": {}, "revoked": set(), "events": []})
        state["events"].append(r)
        if r["action"] == "DECIDE":
            state["decisions"][r["decision_idx"]] = r["decision"]
        else:
            state["revoked"].add(r["revokes_decision_idx"])
    result = []
    for key, state in sorted(states.items()):
        live = [i for i in state["decisions"] if i not in state["revoked"]]
        current = state["decisions"][max(live)] if live else "UNSEEN"
        result.append({"candidate_key": key, "status": current,
                       "record_count": len(state["events"]), "events": state["events"]})
    response = {"snapshot_status": snapshot_status, "snapshot_sha256": sha,
                "record_count": sum(x["record_count"] for x in result), "candidates": result,
                "candidate_filter_requested": candidate_filter_requested,
                "candidate_filter_applied": candidate_filter_applied}
    if not result and snapshot_status != "snapshot_unverifiable":
        response["status"] = "UNSEEN"
    return response


def decide(review_file: os.PathLike[str] | str, snapshot: os.PathLike[str] | str,
           obs_a: str, obs_b: str, reason: Optional[str], decision: str, actor: str,
           *, expected_snapshot_sha256: str,
           replace: Callable[[str, str], Any] = os.replace,
           fsync_dir: Callable[[Path], Any] = _fsync_dir) -> dict[str, Any]:
    p = Path(review_file)
    if not p.parent.is_dir():
        raise ReviewError(f"review-file parent directory does not exist: {p.parent}")
    if (not isinstance(decision, str) or decision not in DECISIONS
            or not isinstance(actor, str) or not actor.strip()):
        raise ReviewError("decision or actor is invalid")
    with _exclusive_lock(p, actor):
        records = read_ledger(p)
        _, sha, doc = _snapshot_candidates(Path(snapshot), expected_snapshot_sha256)
        canon = _canonical_candidate_in_doc(doc, obs_a, obs_b, reason)
        key = (sha, *canon)
        used = [r["decision_idx"] for r in records if candidate_key(r) == key and r["action"] == "DECIDE"]
        row = _make_record(sha, canon, "DECIDE", actor, decision, max(used, default=0) + 1, None, str(snapshot))
        _atomic_replace(p, [*records, row], replace=replace, fsync_dir=fsync_dir)
        return row


def revoke(review_file: os.PathLike[str] | str, snapshot: os.PathLike[str] | str,
           obs_a: str, obs_b: str, reason: Optional[str], decision_idx: int, actor: str,
           *, expected_snapshot_sha256: str,
           replace: Callable[[str, str], Any] = os.replace,
           fsync_dir: Callable[[Path], Any] = _fsync_dir) -> dict[str, Any]:
    p = Path(review_file)
    if not p.parent.is_dir():
        raise ReviewError(f"review-file parent directory does not exist: {p.parent}")
    if not isinstance(actor, str) or not actor.strip():
        raise ReviewError("actor must be non-empty")
    if type(decision_idx) is not int or decision_idx <= 0:
        raise ReviewError("decision_idx must be a positive integer")
    with _exclusive_lock(p, actor):
        records = read_ledger(p)
        if not p.exists():
            raise ReviewError("no review decision exists to revoke")
        _, sha, doc = _snapshot_candidates(Path(snapshot), expected_snapshot_sha256)
        canon = _canonical_candidate_in_doc(doc, obs_a, obs_b, reason)
        key = (sha, *canon)
        decisions = {r["decision_idx"] for r in records if candidate_key(r) == key and r["action"] == "DECIDE"}
        revoked = {r["revokes_decision_idx"] for r in records if candidate_key(r) == key and r["action"] == "REVOKE"}
        if decision_idx not in decisions or decision_idx in revoked:
            raise ReviewError("revocation target does not identify an active DECIDE")
        row = _make_record(sha, canon, "REVOKE", actor, None, None, decision_idx, str(snapshot))
        _atomic_replace(p, [*records, row], replace=replace, fsync_dir=fsync_dir)
        return row
