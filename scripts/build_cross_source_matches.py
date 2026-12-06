#!/usr/bin/env python3
"""M7 — build the read-only Cross-Source matching sidecar (`cross_source_matches.json`).

Reads one or more existing audit NDJSON runs (directories expand to their
``*.ndjson`` runs, exactly like ``pipeline.candidate_index``), folds each
source's distinct events (by ``event_id``), matches **cross-source** pairs with
the independent `pipeline.cross_source_matching.match`, and writes a JSON
sidecar with full left/right provenance (run_id / obs_id / event_id / source /
source_url), matched fields, evidence and rule version.

This script NEVER:
  * writes over / mutates / deletes any input NDJSON, SQLite, delivery,
    `current_run.json` or Event;
  * imports or invokes the frozen recommendation / publish / render pipeline;
  * merges, confirms, or changes any event_id / F-id / P-id;
  * computes recommendation eligibility or ticket semantics;
  * contacts the network.

Only SAME_EVENT and POSSIBLE_MATCH pairs are emitted; NOT_MATCHED is the
default for every other cross-source pair and is not enumerated in the sidecar
(it would be O(n^2) noise). A field is written only when present in the source
data; anything missing is null — never fabricated.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

# --- Paths relative to THIS file (stable, CWD-independent). -----------------
ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT
if str(PKG) not in sys.path:
    sys.path.insert(0, str(PKG))

from chordins_core.pipeline import audit_log  # noqa: E402
from chordins_core.pipeline.cross_source_matching import (  # noqa: E402
    SAME_EVENT,
    POSSIBLE_MATCH,
    MATCHING_RULE_VERSION,
    match,
)

_EXIT = {"OK": 0, "NO_INPUT": 2, "OUTPUT_UNWRITABLE": 3}


def _expand_runs(inputs: List[str]) -> List[Path]:
    """Expand explicit NDJSON paths; a directory expands to its sorted runs."""
    out: List[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            out.extend(sorted(p.glob("*.ndjson")))
        else:
            out.append(p)
    seen: set = set()
    uniq: List[Path] = []
    for p in sorted(out, key=lambda x: str(Path(x).resolve())):
        key = str(Path(p).resolve())
        if key in seen:
            continue
        seen.add(key)
        uniq.append(p)
    return uniq


def _load_observations(paths: List[Path]) -> Tuple[List[dict], List[dict]]:
    """Replay each run; return (runs, observations).

    ``runs``                       — {path, run_id, status, corrupted_lines, event_count}
    ``observations``               — {run_id, obs_id, source, source_url, observed_at, event}

    ``observed_at`` (row-level collection timestamp) is surfaced alongside the
    Event's own ``last_updated`` so the fold below can pick the newest of a
    re-collected ``(source, event_id)`` instead of a lexicographically arbitrary
    representative (see ``_fold_by_event``).
    """
    runs: List[dict] = []
    observations: List[dict] = []
    for path in paths:
        result = audit_log.replay(path)
        rows = result.get("event_rows", [])
        runs.append({
            "path": str(path),
            "run_id": result.get("run_id"),
            "status": result.get("status"),
            "corrupted_lines": result.get("corrupted_lines", 0),
            "event_count": len(rows),
        })
        for row in rows:
            observations.append({
                "run_id": row.get("run_id") or "",
                "obs_id": row.get("obs_id") or "",
                "source": row.get("source") or (row.get("event_json") or {}).get("source") or "",
                "source_url": row.get("source_url"),
                "observed_at": row.get("observed_at"),
                "event": row.get("event_json") or {},
            })
    return runs, observations


def _parse_ts(value: Any):
    """Best-effort ISO-8601 timestamp parse; returns a comparable datetime or None.

    ``last_updated`` is emitted like ``2026-11-26T05:48:43.507038+00:00`` and
    ``observed_at`` like ``2026-11-26T13:48:57+08:00``. Empty / malformed values
    yield None (treated as 'no time'), never raise. Offsets are preserved so
    aware datetimes compare correctly across UTC/+08:00."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _freshness_key(o: dict) -> tuple:
    """Deterministic, freshness-aware sort key for choosing a representative.

    Reliability precedence for 'latest observation' (documented):
      1. ``event["last_updated"]`` — source-data content recency (best signal
         that the payload, incl. source_url / program, was refreshed).
      2. row-level ``observed_at`` — collection recency (fallback).
    A record with a valid timestamp always out-ranks one without; among records
    with no usable time we fall back to the smallest ``obs_id`` (deterministic,
    NOT random / NOT lexical-on-run-uuid by itself). ``obs_id`` is only used as
    a final tie-break, never to infer recency."""
    ev = o.get("event") or {}
    last = _parse_ts(ev.get("last_updated"))
    if last is not None:
        ts = last
        source_rank = 2          # last_updated is the strongest signal
    else:
        obs = _parse_ts(o.get("observed_at"))
        if obs is not None:
            ts = obs
            source_rank = 1      # observed_at fallback
        else:
            return (0, o.get("obs_id") or "")   # no usable time -> deterministic tail

    # Reverse sort: select max by (source_rank, ts, obs_id). Pack so that a
    # higher (source_rank, ts) wins; obs_id (smaller = earlier in same run) ties.
    return (source_rank, ts, o.get("obs_id") or "")


def _should_replace(candidate: dict, current: dict) -> bool:
    """True when ``candidate`` should replace ``current`` as the representative.

    Rule (M7 single-point fix):
      * Same ``run_id``: keep the smallest ``obs_id`` (= smallest seq)
        **unconditionally** — never compare last_updated / observed_at within a
        run, so a later seq can never overwrite an earlier one.
      * Different ``run_id``: keep the cross-run freshness rule unchanged
        (last_updated -> observed_at -> obs_id tie-break).
    """
    if candidate.get("run_id") == current.get("run_id"):
        return (candidate.get("obs_id") or "") < (current.get("obs_id") or "")
    return _freshness_key(candidate) > _freshness_key(current)


def _fold_by_event(observations: List[dict]) -> List[dict]:
    """Fold each source's distinct events (by event_id) to one representative.

    For a ``(source, event_id)``:
      * within one ``run_id`` the representative is the smallest ``obs_id``
        (= smallest seq) unconditionally — later seqs never overwrite it;
      * across different runs the representative is the freshest reliable time
        (``last_updated`` then ``observed_at``; ties / missing time resolve to
        the smallest ``obs_id``). The random run-UUID or ``obs_id`` lexical
        order is never used to infer recency across runs.
    Events without an event_id / source are dropped (cannot be traced / matched)."""
    best: Dict[Tuple[str, str], dict] = {}
    for o in observations:
        eid = (o["event"] or {}).get("event_id")
        src = o["source"]
        if not eid or not src:
            continue
        key = (src, eid)
        cur = best.get(key)
        if cur is None or _should_replace(o, cur):
            best[key] = o
    return sorted(best.values(), key=lambda o: (o["source"], (o["event"] or {}).get("event_id") or ""))


def _build_match_record(a: dict, b: dict, result) -> dict:
    """One sidecar record with full two-sided provenance."""
    a_ev, b_ev = a["event"], b["event"]
    a_eid, b_eid = a_ev.get("event_id"), b_ev.get("event_id")
    # Source-qualified, undirected match_id. The identity of a side is
    # (source, event_id) — NOT event_id alone, since cross-source event_id
    # strings are not globally unique. Sorting the two side-keys keeps the id
    # order-independent (left/right swap yields the same id) while still
    # distinguishing different source pairs even when event_id strings collide.
    a_key = (a["source"], a_eid or "")
    b_key = (b["source"], b_eid or "")
    lo, hi = sorted((a_key, b_key))
    match_id = "cs:{}:{}:{}:{}".format(lo[0], lo[1], hi[0], hi[1])
    record = {
        "match_id": match_id,
        "match_status": result.verdict,
        "rule_version": MATCHING_RULE_VERSION,
        "left": {
            "run_id": a["run_id"],
            "obs_id": a["obs_id"],
            "event_id": a_eid,
            "source": a["source"],
            "source_url": a["source_url"],
        },
        "right": {
            "run_id": b["run_id"],
            "obs_id": b["obs_id"],
            "event_id": b_eid,
            "source": b["source"],
            "source_url": b["source_url"],
        },
        "event_date": a_ev.get("event_date") or b_ev.get("event_date"),
        "start_time": a_ev.get("start_time") or b_ev.get("start_time"),
        "venue": a_ev.get("venue") or b_ev.get("venue"),
        "venue_hall": a_ev.get("venue_hall") or b_ev.get("venue_hall"),
        "matched_fields": result.matched_fields,
        "evidence": result.evidence,
        "name_sim": result.name_sim,
    }
    return record


def compute(run_inputs: List[str]) -> dict:
    """Pure computation: build the sidecar dict (never writes to disk)."""
    if not run_inputs:
        return {"ok": False, "status": "NO_INPUT", "detail": "no --input given"}
    paths = _expand_runs(run_inputs)
    if not paths:
        return {"ok": False, "status": "NO_INPUT", "detail": "no *.ndjson runs found"}
    runs, observations = _load_observations(paths)
    folded = _fold_by_event(observations)

    matches: List[dict] = []
    for i in range(len(folded)):
        for j in range(i + 1, len(folded)):
            a, b = folded[i], folded[j]
            if a["source"] == b["source"]:
                continue  # same-source is not the cross-source goal
            result = match(a["event"], b["event"])
            if result.verdict in (SAME_EVENT, POSSIBLE_MATCH):
                matches.append(_build_match_record(a, b, result))

    matches.sort(key=lambda m: (m["match_id"], m["left"]["source"], m["right"]["source"]))
    return {
        "ok": True,
        "status": "OK",
        "sidecar": {
            "schema": "cross_source_matches",
            "rule_version": MATCHING_RULE_VERSION,
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "runs": runs,
            "event_count": len(folded),
            "match_count": len(matches),
            "matches": matches,
        },
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the read-only Cross-Source matching sidecar "
                    "(JSON) from existing audit NDJSON runs.")
    parser.add_argument("--input", action="append", required=True,
                        help="audit NDJSON file or directory of runs (repeatable)")
    parser.add_argument("--out", required=True,
                        help="output path for cross_source_matches.json")
    args = parser.parse_args(argv)

    result = compute(args.input)
    if not result.get("ok"):
        print(f"[{result['status']}] {result['detail']}", file=sys.stderr)
        return _EXIT.get(result["status"], 1)

    out = Path(args.out)
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result["sidecar"], ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    except OSError as exc:
        print(f"[OUTPUT_UNWRITABLE] cannot write {out}: {exc}", file=sys.stderr)
        return _EXIT["OUTPUT_UNWRITABLE"]

    sidecar = result["sidecar"]
    print(f"OK: {sidecar['event_count']} events across {len(sidecar['runs'])} run(s), "
          f"{sidecar['match_count']} SAME_EVENT/POSSIBLE_MATCH pair(s) -> {out}")
    return _EXIT["OK"]


if __name__ == "__main__":
    sys.exit(main())
