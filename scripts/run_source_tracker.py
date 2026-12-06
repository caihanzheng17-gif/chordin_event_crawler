#!/usr/bin/env python3
"""Source-information lifecycle probe runner (Task C).

Reads :mod:`source_tracker` + per-source probe functions in
:mod:`sources.probes`, records each probe's outcome (records-present / empty /
network-error / structure-change) and every incremental change (new early lead,
new concrete session, field enrichment, status change, missing) into a SQLite
store, and prints the resulting follow-up triggers WITHOUT executing them.

Scheduling (Windows Task Scheduler-friendly):
  * frequencies are configured per source in ``--config`` (JSON), never
    hardcoded in the collection logic;
  * ``--due`` runs only the sources whose interval has elapsed since their last
    probe (or that were never probed). A daily Task Scheduler job can therefore
    be safely run repeatedly within the interval: it simply no-ops the not-yet-
    due sources instead of re-probing/duplicating, and it naturally "catches up"
    overdue sources on the next run (startup backfill).
  * ``--probe source...`` forces one probe for specific sources regardless of
    schedule.

Boundaries: this runner never publishes a delivery, never writes into
M4_S3_RUNS / M4_S3_CURRENT, never touches current_run.json, never modifies any
Frozen Core file, and never executes a trigger automatically.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, Optional

_CODE_ROOT = Path(__file__).resolve().parents[1]
if str(_CODE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CODE_ROOT))

from chordins_core.pipeline import source_tracker as st  # noqa: E402
from chordins_core.sources import probes  # noqa: E402

DEFAULT_CONFIG = {
    # Task C §六 default frequencies (configurable, never in collection logic).
    "gzdjy": {"enabled": True, "interval_days": 7},
    "cpo": {"enabled": True, "interval_days": 7},
}

# source -> probe function
_PROBE_REGISTRY = {
    "gzdjy": probes.probe_gzdjy,
    "cpo": probes.probe_cpo,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _parse_date(value: Optional[str]) -> date:
    return date.fromisoformat(value) if value else date.today()


def _report(store: st.TrackerStore, source: str) -> str:
    """Human-readable summary of the latest probe + recent changes for a source."""
    last = store.last_probe(source)
    head = f"[{source}] last_probe={last}"
    lines = [head]
    for ch in store.recent_changes(source, limit=10):
        flags = ch["field_changes"] or "{}"
        lines.append(
            f"  change kind={ch['kind']} entity={ch['entity_key']} "
            f"fields={flags} note={ch['note'] or ''}")
    ents = store.list_entities(source)
    if ents:
        lines.append(f"  tracked_entities={len(ents)}")
        concrete = sum(1 for e in ents if e["concrete"])
        leads = len(ents) - concrete
        lines.append(f"    concrete={concrete} early_leads={leads}")
    return "\n".join(lines)


def _run_probe(source: str, today: date, store: st.TrackerStore,
               fetch_fns: Optional[Dict] = None) -> st.ProbeResult:
    probe_fn = _PROBE_REGISTRY.get(source)
    if probe_fn is None:
        raise SystemExit(f"unknown source '{source}' (have {sorted(_PROBE_REGISTRY)})")
    return probe_fn(today=today, observed_at=_now_iso(), fetch_fns=fetch_fns)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="source lifecycle probe runner")
    ap.add_argument("--store", default=".source_tracker.sqlite",
                    help="path to the tracker SQLite store")
    ap.add_argument("--config", default=None,
                    help="JSON config file with per-source probe frequency")
    ap.add_argument("--today", default=None, help="YYYY-MM-DD (repeatability)")
    ap.add_argument("--probe", action="append", default=[],
                    help="probe these sources now (override schedule)")
    ap.add_argument("--due", action="store_true",
                    help="run only sources whose interval has elapsed")
    ap.add_argument("--report", action="store_true",
                    help="print per-source probe + change summary and exit")
    ap.add_argument("--fetch-json", default=None,
                    help="optional JSON injectable fetch_fns (offline tests)")
    args = ap.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    # --- config (frequencies) ------------------------------------------------
    config: Dict = dict(DEFAULT_CONFIG)
    if args.config:
        config.update(json.loads(Path(args.config).read_text(encoding="utf-8")))
    # Merge registry so enabled-but-missing source keys default sanely.
    for src in _PROBE_REGISTRY:
        config.setdefault(src, {"enabled": True, "interval_days": 7})

    today = _parse_date(args.today)
    store = st.TrackerStore(args.store)

    if args.report:
        for src in sorted(config):
            if config[src].get("enabled", True):
                print(_report(store, src))
        return 0

    # --- pick which sources to probe ----------------------------------------
    if args.probe:
        targets = args.probe
    elif args.due:
        targets = st.due_sources(config, store, today)
        print(f"due_sources: {targets} (interval from config, never hardcoded)")
    else:
        targets = sorted(_PROBE_REGISTRY)

    fetch_fns = None
    if args.fetch_json:
        fetch_fns = json.loads(Path(args.fetch_json).read_text(encoding="utf-8"))

    triggers_by_source: Dict[str, list] = {}
    for source in targets:
        cfg = config.get(source, {})
        if not cfg.get("enabled", True):
            print(f"[{source}] SKIPPED (disabled in config)")
            continue
        print(f"=== probe {source} ===")
        result = _run_probe(source, today, store,
                            fetch_fns=fetch_fns.get(source) if fetch_fns else None)
        print(f"  outcome={result.outcome} snapshots={len(result.snapshots)} "
              f"page_errors={result.page_errors}")
        if result.detail:
            print(f"  detail: {result.detail}")
        triggers = st.reconcile(store, result, _now_iso())
        present_keys = {s.key for s in result.snapshots}
        if result.outcome in (st.ProbeOutcome.RECORDS_PRESENT,
                              st.ProbeOutcome.EMPTY):
            triggers += st.mark_missing(store, source, present_keys, _now_iso())
        triggers_by_source[source] = triggers
        print(f"  triggers={len(triggers)}")
        for t in triggers:
            print(f"    -> [{t.kind}] {t.entity_key}: {t.note}")

    # --- foot ---
    print("\n=== follow-up (reported, NOT auto-executed) ===")
    for source in targets:
        for t in triggers_by_source.get(source, []):
            print(f"[{source}] {t.kind} :: {t.entity_key} :: {t.note}")
    store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
