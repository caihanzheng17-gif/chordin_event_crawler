"""M7-SHOAC integration tests — offline publish-prep driver + filter behavior.

Covers the Task A minimal integration:
  1. ``prepare_shoac_publish.derive_normalized_shoac`` normalizes ``event_json.city``
     ``上海市 -> 上海``, recomputes ``snapshot_hash`` with the frozen hash, and
     leaves event_id unchanged (already canonical via make_event_id/normalize_city).
  2. A city-normalized SHOAC event reaches ``recommendation_status=INCLUDED`` in
     the FROZEN ``recommendation_filter``, whereas the raw ``上海市`` literal
     reaches ``NEEDS_REVIEW ("未知城市")`` — the exact blocker the driver fixes.

All offline; no network, no publish, no current_run change.
"""
import json
import sys
from datetime import date
from pathlib import Path

import pytest

# The driver lives at the project root scripts/ dir (sibling of the package).
SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "m6" / "shanghai"))

from chordins_core.pipeline import recommendation_filter as rf  # noqa: E402
from chordins_core.pipeline.dedup import make_event_id  # noqa: E402
import prepare_shoac_publish as psp  # noqa: E402


def _row(event_json, run_id="r1", seq=0, source="SHOAC", source_url=None):
    event_json = dict(event_json)
    source_url = source_url or event_json.get("source_url") or ""
    return {
        "type": "event",
        "schema_version": 1,
        "run_id": run_id,
        "seq": seq,
        "obs_id": f"{run_id}:{seq}",
        "source": source,
        "source_url": source_url,
        "observed_at": "2026-11-26T13:48:57+08:00",
        "event_json": event_json,
        "snapshot_hash": psp._snapshot_hash(event_json),
    }


def _sample_event():
    return {
        "city": "上海市",
        "conductor": None,
        "data_status": "VERIFIED",
        "event_date": "2026-12-03",
        "event_id": "abcdef",
        "event_name": "拉赫玛尼诺夫之夜",
        "event_status": "NORMAL",
        "music_scope": "CLASSICAL",
        "performers": None,
        "program": None,
        "source": "SHOAC",
        "source_url": "https://www.shoac.com.cn/detail?projectId=1",
        "start_time": "19:30",
        "ticket_price": "¥100-680",
        "ticket_status": "ON_SALE",
        "venue": "上海东方艺术中心",
        "venue_hall": "东方音乐厅",
    }


def test_derive_normalizes_city_and_recomputes_hash(tmp_path):
    ev = _sample_event()
    ev["event_id"] = make_event_id("上海市", ev["event_date"], ev["start_time"],
                                   ev["venue"], ev["event_name"],
                                   source="SHOAC", source_url=ev["source_url"])
    src = tmp_path / "in.ndjson"
    header = {"type": "run_header", "run_id": "r1", "source": "SHOAC",
              "schema_version": 1, "status": "STARTED"}
    src.write_text(json.dumps(header, ensure_ascii=False) + "\n" +
                   json.dumps(_row(ev), ensure_ascii=False) + "\n", encoding="utf-8")

    work = psp._Work(tmp_path / "out", src.name)
    total, fixed = psp.derive_normalized_shoac(work, src_path=src)
    assert (total, fixed) == (2, 1)

    rows = [json.loads(l) for l in work.shoac_derived.read_text(encoding="utf-8")
            .splitlines() if l.strip()]
    evs = [r for r in rows if r.get("type") == "event"]
    assert len(evs) == 1
    out_ev = evs[0]["event_json"]
    # city normalized; event_id unchanged (canonical fingerprint); hash recomputed
    assert out_ev["city"] == "上海"
    assert out_ev["event_id"] == ev["event_id"]
    assert evs[0]["snapshot_hash"] == psp._snapshot_hash(out_ev)
    # hash equals the frozen audit_log hash for the same event_json
    from chordins_core.pipeline import audit_log
    assert evs[0]["snapshot_hash"] == audit_log._snapshot_hash(out_ev)


def test_city_literal_mismatch_causes_needs_review():
    """Raw 上海市 -> NEEDS_REVIEW (未知城市); normalized 上海 -> INCLUDED."""
    ev = dict(_sample_event())
    base = {
        "event_date": ev["event_date"], "city": None,
        "event_name": ev["event_name"], "program": None,
        "performers": None, "ticket_status": ev["ticket_status"],
    }
    # Pin the window baseline so the fixed fixture date (2026-12-03) stays
    # inside the 30-day window regardless of the real wall-clock date.
    today = date(2026, 11, 20)

    base["city"] = "上海市"
    raw = rf.classify(dict(base), today)
    assert raw["recommendation_status"] == "NEEDS_REVIEW"
    assert raw["review_reason"] == "未知城市"

    base["city"] = "上海"
    norm = rf.classify(dict(base), today)
    assert norm["recommendation_status"] == "INCLUDED"
