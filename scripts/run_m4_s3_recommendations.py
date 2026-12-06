"""Offline M4-S3-S1 product recommendation filter run over the M4-S2 read path.

This is a thin read-layer caller:
  * it reuses M4-S2's input inspection (``run_m4_s2_read_path.inspect_inputs``)
    for the run_id-uniqueness gate and cross-source F-id evidence table;
  * it calls the ONE shared rebuild implementation (``sqlite_store.rebuild``) —
    it does NOT copy any SQLite/rebuild logic;
  * it reads the events projection read-only (full ``event_json`` so the
    crossover filter can see program/performers text) and applies the M4-S3
    product filter from ``pipeline.recommendation_filter``;
  * it writes an enriched recommendations CSV + manifest.

It NEVER writes back, never modifies the authoritative NDJSON or any source
SQLite, never starts a network crawl, and never changes a frozen object.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
import sqlite3
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT
SCRIPTS = ROOT / "scripts"

sys.path.insert(0, str(PKG))
sys.path.insert(0, str(SCRIPTS))
# Reuse the M4-S2 read-path helpers (inspect_inputs gate) without re-implementing.
import run_m4_s2_read_path as m4s2  # noqa: E402
from chordins_core.pipeline import recommendation_filter as rf  # noqa: E402
from chordins_core.pipeline import sqlite_store  # noqa: E402


def read_recommendable_rows(inputs, db):
    """Rebuild (shared) and read recommendable events with full event_json."""
    uri = db.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    rows = conn.execute(
        """
        SELECT e.event_id, e.event_json, e.event_date, e.start_time, e.city,
               e.venue, e.event_name, e.music_scope, e.data_status,
               e.ticket_status, e.is_recommendable, o.source, e.latest_obs_id
          FROM events e JOIN observations o ON e.latest_obs_id = o.obs_id
         WHERE e.is_recommendable = 1
         ORDER BY e.event_date, e.start_time, o.source, e.event_id
        """
    ).fetchall()
    conn.close()
    levels = {s: e for _, s, e in inputs}
    out = []
    for (fid, event_json, date_, time_, city, venue, name, scope, status,
         ticket, rec, source, obs) in rows:
        ev = json.loads(event_json)
        out.append({
            "source": source,
            "evidence_level": levels.get(source, "UNKNOWN"),
            "event_id": fid,
            "event_date": date_,
            "event_time": time_,
            "city": city,
            "venue": venue,
            "event_name": name,
            "music_scope": scope,
            "data_status": status,
            "ticket_status": ticket,
            "program": ev.get("program"),
            "performers": ev.get("performers"),
            "is_recommendable": rec,
            "latest_obs_id": obs,
            # M5-S1-S1: opt-in projection of actionable fields from event_json,
            # appended after the original fields so the original 19 columns keep
            # their position/value. source_url = source detail/ticketing landing
            # page, NOT guaranteed to be a direct buy link; ticket_price absence
            # means unknown, not free; venue_hall absence is allowed.
            "source_url": ev.get("source_url"),
            "ticket_price": ev.get("ticket_price"),
            "venue_hall": ev.get("venue_hall"),
        })
    return out


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def run(inputs, output_dir, today=None):
    output_dir.mkdir(parents=True, exist_ok=True)
    # 1) Reuse M4-S2's gate: run_id uniqueness + cross-source F-id evidence.
    conflicts, groups = m4s2.inspect_inputs(inputs)
    manifest = {
        "inputs": [{"path": str(p), "source": s, "evidence_level": e} for p, s, e in inputs],
        "run_id_conflicts": conflicts,
        "cross_source_fid_groups": len(groups),
        "local_today": str(today),
    }
    if conflicts:
        manifest["rebuild"] = "STOPPED_RUN_ID_CONFLICT"
        (output_dir / "m4_s3_manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return manifest

    temp = Path(tempfile.mkdtemp(prefix="chordins-m4-s3-"))
    try:
        inp = temp / "input"
        inp.mkdir()
        db = temp / "recommendations.sqlite"
        names = set()
        for p, s, _e in inputs:
            name = p.name
            if name.casefold() in names:
                name = f"{s}_{name}"
            names.add(name.casefold())
            shutil.copyfile(p, inp / name)
        if db.exists() or Path(str(db) + ".tmp").exists():
            raise RuntimeError("temporary DB path unexpectedly exists")
        result = sqlite_store.rebuild(inp, db)
        rows = read_recommendable_rows(inputs, db)
        enriched = rf.filter_recommendations(rows, today)
        # M5-S1-S1: write columns in _BASE_FIELDS order (19 original in order +
        # the 3 appended actionable fields), so the original columns keep their
        # position. Every enriched row carries all 22 keys.
        write_csv(output_dir / "m4_s3_recommendations.csv", enriched, _BASE_FIELDS)
        counts = {
            "runs_rebuilt": result.runs_rebuilt,
            "observations": result.observations,
            "events_projected": result.events_projected,
            "recommendable_rows": len(rows),
        }
        by_status = defaultdict(int)
        for r in enriched:
            by_status[r["recommendation_status"]] += 1
        on_sale = [r for r in enriched
                   if r["recommendation_status"] == "INCLUDED" and r["ticket_saleable"]]
        manifest.update(
            rebuild="PASS",
            counts=counts,
            status_counts=dict(by_status),
            on_sale_subset_count=len(on_sale),
            warnings=[getattr(w, "reason", str(w)) for w in result.warnings],
        )
    finally:
        shutil.rmtree(temp)
    (output_dir / "m4_s3_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


_BASE_FIELDS = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label", "ticket_saleable",
    # M5-S1-S1: actionable fields appended (19 -> 22 cols); pure additive project,
    # no change to recommendation/ticket semantics.
    "source_url", "ticket_price", "venue_hall",
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", type=Path, default=ROOT / "M4_S3_validation_output")
    ap.add_argument("--input", action="append", default=[],
                    help="source=evidence_level=path")
    args = ap.parse_args()
    inputs = []
    for item in args.input:
        source, level, path = item.split("=", 2)
        inputs.append((Path(path), source, level))
    if not inputs:
        for folder, source in [(".phase2_s3_run_20261106T193911", "szyyt"),
                               (".phase2_s6_run_20261107T192809", "szyyt")]:
            inputs.extend((p, source, "REAL_RUNTIME")
                          for p in sorted((ROOT / folder).glob("*.ndjson")))
    if not inputs:
        raise SystemExit("No existing NDJSON inputs found")
    # All current project cities observe Asia/Shanghai; "today" is the local date.
    today = rf.local_today("深圳")
    print(json.dumps(run(inputs, args.output_dir, today), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
