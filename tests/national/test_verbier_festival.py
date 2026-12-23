"""M7 Wu B2: minimal Verbier collector verification against the REAL captured
programme page (fixtures/verbier_festival/programme_2027.html, a faithful copy
of https://www.verbierfestivalshenzhen.com/en/news/index-95.html which the real
Wu announcement news_1448 links to).

The page is real, structured, and contains concrete per-performance schedule —
the task's criterion for a minimal collector being warranted.  These tests lock
in that the collector extracts the actually-stated fields and fabricates none.
"""
import json
from datetime import date
from pathlib import Path

from chordins_core.sources.verbier_festival import (
    SOURCE_NAME,
    build_events_from_schedule,
    parse_schedule,
)

_FIXTURE = Path(__file__).parents[2] / "chordins_core" / "fixtures" / "verbier_festival" / "programme_2027.html"
_SOURCE_URL = "https://www.verbierfestivalshenzhen.com/en/news/index-95.html"


def _load() -> str:
    return _FIXTURE.read_text(encoding="utf-8", errors="replace")


def test_real_page_yields_concrete_performances_without_fabrication():
    html = _load()
    perfs = parse_schedule(html, _SOURCE_URL)
    # The official announcement (news_1448) states "27 concerts"; the real page
    # lists exactly that many concrete performances Feb 9-18 2027.
    assert len(perfs) == 27

    day = next(p for p in perfs if p.event_date == "2027-02-09")
    assert day.title and "National Treasures" in day.title
    assert day.start_time == "20:00"
    assert day.venue == "深圳音乐厅"
    assert day.venue_hall == "演奏大厅"
    assert day.conductor and "Takács-Nagy" in day.conductor
    assert "Bell" in (day.soloists or "")
    assert day.program and "Dvořák" in day.program
    assert day.ticket_price and "980" in day.ticket_price
    assert day.source_url == _SOURCE_URL

    # Every date falls inside the announced window (2027-02-09 .. 2027-02-18).
    dates = {p.event_date for p in perfs}
    assert min(dates) == "2027-02-09"
    assert max(dates) == "2027-02-18"


def test_absent_fields_stay_none_not_invented():
    html = _load()
    perfs = parse_schedule(html, _SOURCE_URL)
    # The 22:30 "Valentine's Concert" is a TBC blind-box: no venue / no price
    # published on the page -> venue and price must be None (honest), never
    # guessed.
    late = next(p for p in perfs if p.start_time == "22:30")
    assert late.venue is None
    # The page's price field for this show is the literal token "TBC" — i.e. no
    # actual price is published — so it must be carried as None (honest).
    assert late.ticket_price is None
    # ticket_price is only ever a value the page states.
    assert all(p.ticket_price is None or p.ticket_price for p in perfs)


def test_builds_events_through_pipeline_honest_ticket_status():
    html = _load()
    events = build_events_from_schedule(html, _SOURCE_URL, today=date(2026, 12, 1))
    assert len(events) == 27
    for e in events:
        assert e.source == SOURCE_NAME
        assert e.source_url == _SOURCE_URL
        assert e.city == "深圳"
        assert e.event_date >= "2027-02-09"
        # Never infer ticket status from the programme page.
        assert e.ticket_status == "UNKNOWN"


# --------------------------------------------------------------------------- #
# M7 formal Runtime + M4 formal delivery consumption.
#
# Task 1/3 unit: the formal Runtime (scripts/run_verbier_festival.py) runs
# Verbier as an INDEPENDENT source (no Wu dependency) and its NDJSON must be
# consumable by the production recommendation entry exactly like any formal
# source input.  All 27 events are English-page programmes with no Chinese
# classical keyword signal, so classify() -> None -> validate() NEEDS_CHECK ->
# is_recommendable=0: they enter event projection but NOT the recommendation
# CSV.  This is the honest, expected outcome; no classifier/rule is modified.
# --------------------------------------------------------------------------- #

def test_run_verbier_festival_output_consumed_by_m4_recommendation_entry(tmp_path):
    import sqlite3
    from scripts.national import run_verbier_festival as run_vbs
    from scripts import run_m4_s3_recommendations as rec_entry

    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    today = date(2026, 12, 1)
    # Offline: fixture-driven formal Runtime (the fixture is byte-identical to
    # the live page; REAL mode only swaps the fetch seam).
    rc = run_vbs.main(["--audit-dir", str(audit), "--out", str(out),
                       "--today", today.isoformat()])
    assert rc == 0

    ndjson = next(audit.glob("*.ndjson"))
    conn = sqlite3.connect(str(out))
    proj = conn.execute(
        "SELECT e.event_id, e.event_date, e.music_scope, e.data_status, "
        "       e.is_recommendable, o.source "
        "  FROM events e JOIN observations o ON e.latest_obs_id = o.obs_id;").fetchall()
    conn.close()
    # 27 future Shenzhen concerts projected, all from verbier_festival.
    assert len(proj) == 27
    assert all(r[5] == SOURCE_NAME for r in proj)
    # English-page programmes -> no Chinese classical signal -> honest NEEDS_CHECK,
    # never recommendable, never auto-classified.
    assert all(r[3] == "NEEDS_CHECK" for r in proj)
    assert all(r[4] == 0 for r in proj)

    # Feed the run's NDJSON through the production M4 recommendation entry with
    # the formal evidence level (REAL_RUNTIME), exactly as a source is staged.
    output_dir = tmp_path / "rec_out"
    manifest = rec_entry.run([(ndjson, SOURCE_NAME, "REAL_RUNTIME")], output_dir, today)
    assert manifest["rebuild"] == "PASS"
    assert manifest["run_id_conflicts"] == {}
    assert manifest["counts"]["observations"] == 27
    assert manifest["counts"]["events_projected"] == 27
    # NEEDS_CHECK events are projected but not recommendable -> 0 rec rows.
    assert manifest["counts"]["recommendable_rows"] == 0
    csv_rows = list((output_dir / "m4_s3_recommendations.csv")
                    .read_text(encoding="utf-8-sig").splitlines())
    assert len(csv_rows) == 1  # header only, no verbier recommendation rows


def test_verbier_runtime_is_independent_no_wu_coupling():
    """Verbier runs via its own source/URL/audit and carries no Wu provenance."""
    import sqlite3
    from scripts.national import run_verbier_festival as run_vbs

    audit = "._vb_no_wu_audit"  # scratch, cleaned below
    out = "._vb_no_wu_out.sqlite"
    import shutil
    for p in (audit, out):
        shutil.rmtree(p, ignore_errors=True) if Path(p).is_dir() else Path(p).unlink(missing_ok=True)
    try:
        rc = run_vbs.main(["--audit-dir", audit, "--out", out, "--today", "2026-12-01"])
        assert rc == 0
        ndjson = next(Path(audit).glob("*.ndjson"))
        header = json.loads(ndjson.read_text(encoding="utf-8").splitlines()[0])
        assert header.get("source") == SOURCE_NAME
        rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()
                if json.loads(l).get("type") == "event"]
        assert len(rows) == 27
        for row in rows:
            ev = row["event_json"]
            # provenance is verbier_festival + the REAL festival URL, never Wu.
            assert ev["source"] == SOURCE_NAME
            assert ev["source_url"] == _SOURCE_URL
        meta = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()
                if json.loads(l).get("type") == "run_meta"][0]
        assert meta["events_emitted"] == 27 and meta["outcome"] == "ok_with_output"
    finally:
        shutil.rmtree(audit, ignore_errors=True)
        Path(out).unlink(missing_ok=True)
