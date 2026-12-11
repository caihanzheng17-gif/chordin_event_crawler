"""M7 status-transition prep — focused tests for the one-shot driver.

Covers ONLY ``m7_bj_status_transition_driver.build_derived`` (pure derived-input
construction + field-diff): it must touch EXACTLY the three authorized targets,
change EXACTLY music_scope + data_status, and leave every other file/field
byte-identical. No network, no publish, no pointer update — all in tmp dirs.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "chordin_event_crawler"))

spec = importlib.util.spec_from_file_location(
    "m7_bj_status_transition_driver", ROOT / "scripts" / "m7_bj_status_transition_driver.py")
drv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drv)

TARGETS = drv.TARGETS
PROMOTED = {"music_scope", "data_status"}


def _rows(path):
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def _ndjson(path, source, run_id, events):
    """events: list of (event_id, scope, status, note)."""
    rows = [
        {"type": "run_header", "run_id": run_id, "source": source},
    ]
    for i, (fid, scope, status) in enumerate(events):
        ev = {
            "event_id": fid, "source": source, "event_name": "测试音乐",
            "event_date": "2026-12-31", "start_time": "19:30", "city": "北京",
            "venue": "北京音乐厅", "music_scope": scope, "data_status": status,
            "ticket_status": "ON_SALE", "program": None, "performers": None,
        }
        rows.append({"type": "event", "run_id": run_id, "seq": i,
                     "obs_id": f"{run_id}:{i}", "source": source,
                     "observed_at": "2026-11-22T00:00:00+00:00",
                     "event_json": ev, "snapshot_hash": "fx"})
    rows.append({"type": "run_meta", "run_id": run_id, "source": source,
                 "outcome": "ok_with_output"})
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def _baseline(tmp_path):
    """One BMH stream holding both BMH targets + one unrelated; one NCPA stream."""
    b = tmp_path / "base"; b.mkdir()
    bmh = [
        ("0657d77ad1d46068", None, "NEEDS_CHECK"),
        ("81e69f3fcae92663", None, "NEEDS_CHECK"),
        ("b0g0000000000001", "CLASSICAL", "VERIFIED"),  # unrelated, must stay
    ]
    _ndjson(b / "BMH.ndjson", "北京音乐厅", "bmh1", bmh)
    ncpa = [("4b72d73821e58a51", None, "NEEDS_CHECK")]
    _ndjson(b / "NCPA.ndjson", "NCPA", "ncpa1", ncpa)
    return b


def test_promotes_exactly_three_targets(tmp_path):
    base = _baseline(tmp_path)
    work = tmp_path / "work"
    inputs, diff = drv.build_derived(base, work)

    # inputs = one derived copy per baseline stream
    assert sorted(p.name for p, _s, _l in inputs) == ["BMH.ndjson", "NCPA.ndjson"]

    # diff has exactly the 3 targets
    assert set(diff) == set(TARGETS)
    for fid, d in diff.items():
        assert d["music_scope_before"] is None
        assert d["music_scope_after"] == "CLASSICAL"
        assert d["data_status_before"] == "NEEDS_CHECK"
        assert d["data_status_after"] == "VERIFIED"


def test_only_targets_and_only_two_fields_changed(tmp_path):
    base = _baseline(tmp_path)
    work = tmp_path / "work"
    drv.build_derived(base, work)

    for orig_path in sorted(base.glob("*.ndjson")):
        derived_path = work / orig_path.name
        a, b = _rows(orig_path), _rows(derived_path)
        assert len(a) == len(b)
        for i, (x, y) in enumerate(zip(a, b)):
            if x == y:
                continue
            ae, be = x["event_json"], y["event_json"]
            assert ae["event_id"] in TARGETS, f"non-target event changed: {ae['event_id']}"
            changed = [k for k in (set(ae) | set(be)) if ae.get(k) != be.get(k)]
            assert changed == ["data_status", "music_scope"] or changed == ["music_scope", "data_status"], changed
            assert be["music_scope"] == "CLASSICAL" and be["data_status"] == "VERIFIED"


def test_non_target_stream_untouched(tmp_path):
    base = _baseline(tmp_path)
    # add an unrelated stream with no targets
    _ndjson(base / "SHOAC.ndjson", "SHOAC", "sh1",
            [("c0n0t00000000001", "CLASSICAL", "VERIFIED")])
    work = tmp_path / "work"
    inputs, diff = drv.build_derived(base, work)
    assert _rows(base / "SHOAC.ndjson") == _rows(work / "SHOAC.ndjson")


def test_missing_target_aborts(tmp_path):
    base = _baseline(tmp_path)
    # remove one target from the BMH stream to simulate a baseline without it
    base_bmh = base / "BMH.ndjson"
    rows = _rows(base_bmh)
    rows = [r for r in rows
            if not (r.get("type") == "event"
                    and r.get("event_json", {}).get("event_id") == "0657d77ad1d46068")]
    base_bmh.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    import pytest
    with pytest.raises(SystemExit):
        drv.build_derived(base, tmp_path / "work2")
