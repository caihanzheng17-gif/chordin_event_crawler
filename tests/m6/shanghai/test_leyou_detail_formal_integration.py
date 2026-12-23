"""M6 — Le You Detail-Bridge formal chain integration (owner-approved 2026-11).

Owner decision: the delivery/recommendation chain MUST run
``run_leyou_shanghai.py --detail`` as the single formal input. ``--detail`` reuses
the validated opt-in SSR bridge and enriches the SAME Discovery records in place:
a real detail page reaching a concrete date+time makes that one record VERIFIED,
while Discovery records without a usable detail stay NEEDS_CHECK — all in ONE
NDJSON, exactly one Event per record (no cross-path duplication by construction).

These tests pin that integration contract:
  1. Discovery is preserved: with ``--detail``, non-enrichable records still
     produce NEEDS_CHECK events (Discovery path intact, nothing dropped).
  2. A real detail-bridge hit produces a VERIFIED event carrying the REAL
     recovered time + price (no defaults / no inference).
  3. The same record yields exactly ONE event (no duplicate) regardless of
     detail enrichment.
  4. Bridge no-result / bridge exception never breaks the Discovery path.
  5. Through the real run entry, a ``--detail`` run writes both NEEDS_CHECK
     (Discovery) and VERIFIED (detail) rows into the SAME NDJSON + SQLite,
     with no duplicate event_ids.

Reuses real captured detail fixtures; drives the real ``records_to_events`` /
``_enrich_candidate`` / ``main()`` — no mock defaulting for price/time.
Zero Frozen-Core / Event-V1.1 / SQLite / recommendation changes.
"""
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

from chordins_core.sources import leyou_shanghai as leyou
from chordins_core.models.event import DataStatus
from chordins_core.pipeline import sqlite_store

SCRIPTS_DIR = Path(__file__).parents[3] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(SCRIPTS_DIR / 'm6' / 'shanghai'))
import run_leyou_shanghai as runtime  # noqa: E402

FIXTURE_DIR = Path(__file__).parents[3] / "chordins_core" / "fixtures" / "leyou_shanghai"
DETAIL_DIR = FIXTURE_DIR / "detail"
DISCOVERY_FIXTURE = FIXTURE_DIR / "page_1.json"


def _record(index=0):
    with open(DISCOVERY_FIXTURE, encoding="utf-8") as handle:
        return json.load(handle)["data"]["records"][index]


def _detail_html(name):
    return (DETAIL_DIR / name).read_text(encoding="utf-8")


# A real captured detail page mapping dateTimer 2026-11-05~2026-11-05 to
# 19:30 + "180/280/380/480/580" (see test_leyou_detail_bridge.py).
_REAL_DETAIL = "participated-in-the-25th-china-shanghai-international-arts-f.html"


# --------------------------------------------------------------------------- #
# 1. Discovery preserved: non-enrichable records stay NEEDS_CHECK under --detail
# --------------------------------------------------------------------------- #

def test_discovery_record_without_detail_stays_needs_check():
    # _record(0) is the 取消-marker Volchok record (2026-09-27); supply no detail
    # -> it must still surface as a NEEDS_CHECK Discovery event (not dropped).
    events = leyou.records_to_events(
        [_record(0)], today=date(2026, 1, 1), enrich_detail=lambda r: None)
    assert len(events) == 1
    assert events[0].data_status == DataStatus.NEEDS_CHECK
    assert events[0].event_date == "2026-09-27"
    # no detail -> no time / no price (Discovery fields untouched)
    assert events[0].start_time is None


# --------------------------------------------------------------------------- #
# 2. Real detail hit -> VERIFIED with REAL recovered time + price (no inference)
# --------------------------------------------------------------------------- #

def test_real_detail_hit_is_verified_with_real_fields():
    record = _record(1)  # clean record: dateTimer 2026-11-05~2026-11-05
    html = _detail_html(_REAL_DETAIL)
    events = leyou.records_to_events(
        [record], today=date(2026, 1, 1),
        enrich_detail=lambda r: leyou.parse_detail(html))
    assert len(events) == 1
    ev = events[0]
    assert ev.data_status == DataStatus.VERIFIED      # real time+date -> VERIFIED
    # Fields come from the real detail page, NOT defaults/inference.
    assert ev.start_time == "19:30"
    assert ev.ticket_price == "180/280/380/480/580"


# --------------------------------------------------------------------------- #
# 3. Same record -> exactly one Event, even when detail provides time+price
# --------------------------------------------------------------------------- #

def test_same_record_yields_single_event_no_duplicate():
    record = _record(1)
    html = _detail_html(_REAL_DETAIL)
    events = leyou.records_to_events(
        [record], today=date(2026, 1, 1),
        enrich_detail=lambda r: leyou.parse_detail(html))
    # One record -> one candidate -> one Event (in-place enrichment, not a
    # second path producing a second Event).
    assert len(events) == 1
    ids = [e.event_id for e in events]
    assert len(ids) == len(set(ids)) == 1


# --------------------------------------------------------------------------- #
# 4. Bridge exception / no-result never breaks Discovery
# --------------------------------------------------------------------------- #

def test_bridge_exception_does_not_break_discovery():
    def boom(record):
        raise RuntimeError("detail network down")
    events = leyou.records_to_events(
        [_record(1)], today=date(2026, 1, 1), enrich_detail=boom)
    # exception absorbed -> Discovery record still surfaces (NEEDS_CHECK).
    assert len(events) == 1
    assert events[0].data_status == DataStatus.NEEDS_CHECK


def test_bridge_no_result_returns_discovery_only_fields():
    events = leyou.records_to_events(
        [_record(1)], today=date(2026, 1, 1), enrich_detail=lambda r: None)
    assert len(events) == 1
    assert events[0].start_time is None
    assert events[0].ticket_price is None
    assert events[0].data_status == DataStatus.NEEDS_CHECK


# --------------------------------------------------------------------------- #
# 5. Run-level: a --detail run writes NEEDS_CHECK + VERIFIED into ONE NDJSON
#    + SQLite with no duplicate event_ids
# --------------------------------------------------------------------------- #

def _run_main_with(monkeypatch, argv):
    return runtime.main(argv + ["--today", date(2026, 1, 1).isoformat()])


def _fake_page(records, total, pages, current=1, size=100):
    return {"code": 200,
            "data": {"records": records, "total": total, "pages": pages,
                     "current": current, "size": size}}


def _fake_rec(slug, dateTimer, **kw):
    # A CLASSICAL-classifying title so a record with date+time reaches VERIFIED
    # (validate requires music_scope in MusicScope.ALL).
    r = {"title": "钢琴独奏音乐会", "translatorFile": slug, "dateTimer": dateTimer,
         "venueName": "上海音乐厅", "address": "上海市闵行区", "district": "闵行区",
         "subjectCode": "concert"}
    r.update(kw)
    return r


def test_run_detail_writes_verified_and_needs_check_no_dup(tmp_path, monkeypatch):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    html = _detail_html(_REAL_DETAIL)          # maps 2026-11-05 -> 19:30 + price
    # record "a" is detail-enrichable (2026-11-05); record "b" is not (12-01).
    page1 = _fake_page(
        [_fake_rec("a", "2026-11-05~2026-11-05"),
         _fake_rec("b", "2026-12-01~2026-12-01")], total=2, pages=1)

    def fake_fetch_page(site_code="cn", site_id=4, current=1, size=100,
                        search_key="音乐会", timeout=20):
        return leyou.parse_discovery(page1, current=current, size=size)

    def fake_fetch_detail(record, timeout=20):
        return html if record.get("translatorFile") == "a" else None

    monkeypatch.setattr(leyou, "fetch_page", fake_fetch_page)
    monkeypatch.setattr(leyou, "fetch_detail", fake_fetch_detail)

    rc = _run_main_with(monkeypatch,
                        ["--audit-dir", str(audit), "--out", str(out), "--detail"])
    assert rc == 0

    ndjson = next(Path(audit).glob("meet-in-shanghai-*.ndjson"))
    rows = [json.loads(l) for l in ndjson.read_text(encoding="utf-8").splitlines()]
    evs = [r["event_json"] for r in rows if r["type"] == "event"]
    assert len(evs) == 2                          # Discovery preserved: both records
    by = {e["event_name"]: e for e in evs}
    # record a -> VERIFIED with real detail fields
    a = [e for e in evs if e["event_date"] == "2026-11-05"][0]
    assert a["data_status"] == "VERIFIED"
    assert a["start_time"] == "19:30"
    assert a["ticket_price"] == "180/280/380/480/580"
    # record b -> NEEDS_CHECK, Discovery-only fields
    b = [e for e in evs if e["event_date"] == "2026-12-01"][0]
    assert b["data_status"] == "NEEDS_CHECK"
    # no duplicate event_ids across the single NDJSON
    ids = [e["event_id"] for e in evs]
    assert len(ids) == len(set(ids)) == 2

    # SQLite projection keeps both, no duplicate event_ids (dedup at rebuild).
    sqlite_store.rebuild(Path(audit), out)
    conn = sqlite3.connect(str(out))
    assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 2
    projected = conn.execute(
        "SELECT event_id FROM events").fetchall()
    pids = [r[0] for r in projected]
    assert len(pids) == len(set(pids)) == 2
    conn.close()
