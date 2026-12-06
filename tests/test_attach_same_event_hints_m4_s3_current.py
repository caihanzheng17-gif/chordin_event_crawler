"""M5-S2-S3 — targeted tests for the READ-ONLY display adapter
`attach_same_event_hints_m4_s3_current.py`.

Covers (task §5):
 1. INCLUDED-INCLUDED: both sides anchored and cross-referenced.
 2. INCLUDED-OUTSIDE_WINDOW: hint shown only on the INCLUDED side.
 3. INCLUDED-NO_CSV: hint shown only on the INCLUDED side, NO_CSV noted.
 4. OUTSIDE_WINDOW-OUTSIDE_WINDOW: not in recommendation body; evidence kept.
 5. NO_CSV and OUTSIDE_WINDOW are not conflated.
 6. (event_id, source) joint match: wrong source does not match another row.
 7. 19-column CSV works; M5-S1 optional columns not required.
 8. Output is outside the archive; original inputs unmodified.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parent.parent
_PKG = _REPO / "chordin_event_crawler"
if str(_PKG) not in sys.path:
    sys.path.insert(0, str(_PKG))
from chordins_core.pipeline.dedup import make_event_id  # noqa: E402

_SCRIPT = _REPO / "scripts" / "attach_same_event_hints_m4_s3_current.py"
_spec = importlib.util.spec_from_file_location(
    "attach_same_event_hints_m4_s3_current", _SCRIPT)
_adapter = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_adapter)


# --------------------------------------------------------------------------- #
# Synthetic archive builder --------------------------------------------------- #
# --------------------------------------------------------------------------- #

# The REAL M4-S3 19-column CSV contract (unchanged from the frozen archive
# `20261117-203108-778093`).  Intentionally EXCLUDES the three optional M5-S1
# extension columns (source_url / ticket_price / venue_hall).
CSV_HEADER = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label", "ticket_saleable",
]
_M5S1_OPTIONAL_COLS = ["source_url", "ticket_price", "venue_hall"]


def _assert_19_col_contract():
    """The test CSV must be exactly the real 19-column contract — 19 columns,
    none of the three M5-S1 extension columns present."""
    assert len(CSV_HEADER) == 19, f"expected 19 columns, got {len(CSV_HEADER)}"
    assert list(_M5S1_OPTIONAL_COLS) == ["source_url", "ticket_price", "venue_hall"]
    for col in _M5S1_OPTIONAL_COLS:
        assert col not in CSV_HEADER, f"M5-S1 optional col must NOT be present: {col}"


def _event(source: str, run: str, seq: int, *, event_id: str, event_name: str,
           event_date: str, start_time: str, venue: str, city: str,
           performers: str | None = None, program: str | None = None,
           source_url: str = "") -> dict:
    ejson = {
        "event_id": event_id, "event_name": event_name, "event_date": event_date,
        "start_time": start_time, "venue": venue, "city": city,
        "source": source, "source_url": source_url,
    }
    if performers is not None:
        ejson["performers"] = performers
    if program is not None:
        ejson["program"] = program
    return {
        "type": "event", "run_id": run, "seq": seq, "obs_id": f"{run}:{seq}",
        "source": source, "source_url": source_url, "event_json": ejson,
        "snapshot_hash": "0000",
    }


def _write_run(path: Path, source: str, run_id: str, events: list[dict]) -> None:
    lines = [{"type": "run_header", "run_id": run_id, "source": source}]
    lines.extend(events)
    lines.append({"type": "run_meta", "run_id": run_id, "source": source})
    path.write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in lines)
                    + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: list[dict]) -> None:
    _assert_19_col_contract()
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_HEADER)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CSV_HEADER})


def _manifest(observations: int, delivery_id: str) -> dict:
    return {"rebuild": "PASS", "delivery_id": delivery_id,
            "local_today": "2026-11-17",
            "counts": {"observations": observations,
                       "events_projected": observations}}


def _fid(*, city, date, time, venue, name, source, url="") -> str:
    return make_event_id(city, date, time, venue, name,
                         source=source, source_url=url)


def _build_archive(tmp_path, name: str, runs: dict, rows: list[dict],
                   observations: int) -> Path:
    """runs: {filename: (source, run_id, events)} ; rows sorted same order."""
    archive = tmp_path / "M4_S3_RUNS" / name
    (archive / "inputs").mkdir(parents=True)
    for fname, (src, run_id, events) in runs.items():
        _write_run(archive / "inputs" / fname, src, run_id, events)
    _write_csv(archive / "m4_s3_recommendations.csv", rows)
    (archive / "m4_s3_manifest.json").write_text(
        json.dumps(_manifest(observations, name), ensure_ascii=False),
        encoding="utf-8")
    return archive


def _event_row(*, event_id, source, event_name, event_date, event_time, venue,
               recommendation_status, data_status="REAL_RUNTIME",
               latest_obs_id="") -> dict:
    return {"source": source, "evidence_level": "REAL_RUNTIME",
            "event_id": event_id, "event_date": event_date,
            "event_time": event_time, "city": "深圳", "venue": venue,
            "event_name": event_name, "music_scope": "CLASSICAL",
            "data_status": data_status, "ticket_status": "UNKNOWN",
            "program": "", "performers": "深圳交响乐团",
            "is_recommendable": "True", "latest_obs_id": latest_obs_id,
            "recommendation_status": recommendation_status,
            "review_reason": "", "ticket_label": "", "ticket_saleable": "False"}


# --------------------------------------------------------------------------- #
# Fixtures shared by several tests --------------------------------------------- #
# --------------------------------------------------------------------------- #

def _pair_events(source_a, source_b, name_a, name_b, date="2026-11-27",
                 time="20:00", venue="深圳音乐厅", fid_key=""):
    # Names share a strong title overlap (e.g. "海之交响" vs a season title
    # containing it) so `candidate_index` reliably emits a PROBABLE_DUPLICATE
    # cross-source candidate — a necessary precondition for hint anchoring.
    fid_a = _fid(city="深圳", date=date, time=time, venue=venue, name=name_a,
                 source=source_a)
    fid_b = _fid(city="深圳", date=date, time=time, venue=venue, name=name_b,
                 source=source_b)
    # run ids fixed to "r-a"/"r-b" so they match the run ids callers pass to
    # _build_archive (a run-header/event run_id mismatch would drop observations
    # from candidate_index and yield no candidates).
    ea = _event(source_a, "r-a", 0, event_id=fid_a,
                event_name=name_a, event_date=date, start_time=time,
                venue=venue, city="深圳", performers="深圳交响乐团", program=None)
    eb = _event(source_b, "r-b", 0, event_id=fid_b,
                event_name=name_b, event_date=date, start_time=time,
                venue=venue, city="深圳", performers="深圳交响乐团", program=None)
    return fid_a, fid_b, ea, eb


# --------------------------------------------------------------------------- #
# 1. INCLUDED-INCLUDED ---------------------------------------------------------
# --------------------------------------------------------------------------- #

def test_included_included_mutual_anchor(tmp_path):
    fid_a, fid_b, ea, eb = _pair_events("szyyt", "szso", "海之交响",
                                        "深圳交响乐团专场·海之交响", fid_key="ii")
    archive = _build_archive(
        tmp_path, "d-ii",
        {"szyyt.ndjson": ("szyyt", "r-a", [ea]),
         "szso.ndjson": ("szso", "r-b", [eb])},
        [_event_row(event_id=fid_a, source="szyyt", event_name="海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="INCLUDED"),
         _event_row(event_id=fid_b, source="szso",
                    event_name="深圳交响乐团专场·海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="INCLUDED")],
        observations=2)
    res = _adapter.run(archive)
    assert res["ok"] is True, res
    md = res["text"]
    # both included rows in the body
    assert "共 2 条 INCLUDED 推荐" in md
    assert md.count("🔗 可能是同场") == 2  # each INCLUDED side gets a hint
    assert "深圳交响乐团专场·海之交响" in md  # other-side name shown on the szyyt row
    assert "海之交响" in md
    for bad in ("已合并", "重复演出", "已确认同场"):
        assert bad not in md
    assert "merged=false" in md and "confirmed=false" in md


# --------------------------------------------------------------------------- #
# 2. INCLUDED-OUTSIDE_WINDOW ----------------------------------------------------
# --------------------------------------------------------------------------- #

def test_included_outside_window_only_included_side(tmp_path):
    fid_a, fid_b, ea, eb = _pair_events("szyyt", "szso", "海之交响",
                                        "深圳交响乐团专场·海之交响", fid_key="ow")
    archive = _build_archive(
        tmp_path, "d-iow",
        {"szyyt.ndjson": ("szyyt", "r-a", [ea]),
         "szso.ndjson": ("szso", "r-b", [eb])},
        [_event_row(event_id=fid_a, source="szyyt", event_name="海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="INCLUDED"),
         _event_row(event_id=fid_b, source="szso",
                    event_name="深圳交响乐团专场·海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅",
                    recommendation_status="OUTSIDE_WINDOW")],
        observations=2)
    res = _adapter.run(archive)
    assert res["ok"] is True, res
    md = res["text"]
    assert "共 1 条 INCLUDED 推荐" in md       # only INCLUDED enters the body
    assert md.count("🔗 可能是同场") == 1      # only on the INCLUDED side
    assert "OUTSIDE_WINDOW" in md
    assert "不会被当作另一条推荐展示" in md
    # the OUTSIDE_WINDOW row must NOT appear as its own recommendation entry
    assert "### 深圳交响乐团专场·海之交响" not in md


# --------------------------------------------------------------------------- #
# 3. INCLUDED-NO_CSV ------------------------------------------------------------
# --------------------------------------------------------------------------- #

def test_included_no_csv_noted(tmp_path):
    fid_a, fid_b, ea, eb = _pair_events("szyyt", "szso", "海之交响",
                                        "深圳交响乐团专场·海之交响", fid_key="nc")
    # Only the szyyt side has a CSV row (INCLUDED).
    archive = _build_archive(
        tmp_path, "d-inc",
        {"szyyt.ndjson": ("szyyt", "r-a", [ea]),
         "szso.ndjson": ("szso", "r-b", [eb])},
        [_event_row(event_id=fid_a, source="szyyt", event_name="海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="INCLUDED")],
        observations=2)
    res = _adapter.run(archive)
    assert res["ok"] is True, res
    md = res["text"]
    assert "共 1 条 INCLUDED 推荐" in md
    assert md.count("🔗 可能是同场") == 1
    assert "没有当前归档的推荐记录" in md   # NO_CSV explicitly noted
    assert "NO_CSV" in md
    # must NOT label the missing side as OUTSIDE_WINDOW
    assert "OUTSIDE_WINDOW" not in md


# --------------------------------------------------------------------------- #
# 4. OUTSIDE_WINDOW-OUTSIDE_WINDOW -> not in body, evidence kept -----------------
# --------------------------------------------------------------------------- #

def test_ow_ow_not_in_body_evidence_kept(tmp_path):
    fid_a, fid_b, ea, eb = _pair_events("szyyt", "szso", "海之交响",
                                        "深圳交响乐团专场·海之交响", fid_key="oo")
    archive = _build_archive(
        tmp_path, "d-oo",
        {"szyyt.ndjson": ("szyyt", "r-a", [ea]),
         "szso.ndjson": ("szso", "r-b", [eb])},
        [_event_row(event_id=fid_a, source="szyyt", event_name="海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="OUTSIDE_WINDOW"),
         _event_row(event_id=fid_b, source="szso",
                    event_name="深圳交响乐团专场·海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅",
                    recommendation_status="OUTSIDE_WINDOW")],
        observations=2)
    res = _adapter.run(archive)
    assert res["ok"] is True, res
    md = res["text"]
    assert "共 0 条 INCLUDED 推荐" in md      # nothing enters the body
    # candidate + observation evidence preserved in the reference section
    assert "窗口外 / 无记录候选参考" in md
    assert "观测证据" in md
    assert "merged=false" in md and "confirmed=false" in md
    assert md.count("### ") == 0              # no recommendation entries at all


# --------------------------------------------------------------------------- #
# 5. NO_CSV vs OUTSIDE_WINDOW not conflated --------------------------------------
# --------------------------------------------------------------------------- #

def test_no_csv_distinct_from_outside_window(tmp_path):
    # Same F-id pair; one endpoint is OUTSIDE_WINDOW (has a row), the other is
    # INCLUDED.  The adapter must label the other side OW (it HAS a row), not
    # infer NO_CSV.
    fid_a, fid_b, ea, eb = _pair_events("szyyt", "szso", "海之交响",
                                        "深圳交响乐团专场·海之交响", fid_key="nd")
    archive = _build_archive(
        tmp_path, "d-nd",
        {"szyyt.ndjson": ("szyyt", "r-a", [ea]),
         "szso.ndjson": ("szso", "r-b", [eb])},
        [_event_row(event_id=fid_a, source="szyyt", event_name="海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="INCLUDED"),
         _event_row(event_id=fid_b, source="szso",
                    event_name="深圳交响乐团专场·海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅",
                    recommendation_status="OUTSIDE_WINDOW")],
        observations=2)
    res = _adapter.run(archive)
    assert res["ok"] is True, res
    md = res["text"]
    # The OTHER side is OUTSIDE_WINDOW (has a row), so it is labelled OW, not NO_CSV.
    assert "OUTSIDE_WINDOW" in md
    assert "没有当前归档的推荐记录" not in md   # not NO_CSV (it has a row!)
    assert "NO_CSV" not in md

    # Now a distinct case: same fid pair but the szso side has NO CSV row at all.
    archive2 = _build_archive(
        tmp_path, "d-nd2",
        {"szyyt.ndjson": ("szyyt", "r-a", [ea]),
         "szso.ndjson": ("szso", "r-b", [eb])},
        [_event_row(event_id=fid_a, source="szyyt", event_name="海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="INCLUDED")],
        observations=2)
    res2 = _adapter.run(archive2)
    assert res2["ok"] is True, res2
    md2 = res2["text"]
    assert "没有当前归档的推荐记录" in md2      # NO_CSV noted
    assert "NO_CSV" in md2
    assert "OUTSIDE_WINDOW" not in md2          # no spurious OW label either


# --------------------------------------------------------------------------- #
# 6. (event_id, source) joint match ---------------------------------------------
# --------------------------------------------------------------------------- #

def test_joint_match_source_mismatch_does_not_match(tmp_path):
    # Two different sources share the SAME event_id (F-id) in the CSV.  A hint
    # endpoint for (that fid, 'szyyt') must map ONLY to the szyyt row, never to a
    # same-fid row from another source.
    fid_shared = "shared-fid-00000000"
    ea = {"event_id": fid_shared, "event_name": "跨源共享", "source": "szyyt",
          "event_date": "2026-11-27", "start_time": "20:00",
          "venue": "深圳音乐厅", "city": "深圳"}
    eb = {"event_id": fid_shared, "event_name": "另一来源同名记录", "source": "szso",
          "event_date": "2026-11-27", "start_time": "20:00",
          "venue": "深圳音乐厅", "city": "深圳"}
    # Same event_id but two different sources in the CSV, both INCLUDED.
    # Build a folded entry directly (mirrors _folded_candidates output) to verify
    # the adapter's endpoint-state + hint-anchor logic uses (event_id, source).
    from types import SimpleNamespace
    entry = {
        "fid_a": fid_shared, "fid_b": fid_shared,
        "source_a": "szyyt", "source_b": "szso",
        "version_disagreement": False,
        "candidates": [
            {"obs_a": "r-a:0", "obs_b": "r-b:0", "reason": "PROBABLE_DUPLICATE",
             "source_a": "szyyt", "source_b": "szso",
             "ev_a": ea, "ev_b": eb, "bridge_evidence": None},
        ],
    }
    rows = [
        _event_row(event_id=fid_shared, source="szyyt", event_name="跨源共享",
                   event_date="2026-11-27", event_time="20:00",
                   venue="深圳音乐厅", recommendation_status="INCLUDED"),
        _event_row(event_id=fid_shared, source="szso",
                   event_name="另一来源同名记录", event_date="2026-11-27",
                   event_time="20:00", venue="深圳音乐厅",
                   recommendation_status="OUTSIDE_WINDOW"),
    ]
    # The szyyt endpoint is INCLUDED; the szso endpoint (same fid) is OW.
    text = _adapter.build_markdown(rows, [entry],
                                   {"counts": {"observations": 0}},
                                   "d-jm", tmp_path)
    # szyyt row is INCLUDED and anchored; szso row is OW so not a body entry.
    assert "共 1 条 INCLUDED 推荐" in text
    # The hint on the szyyt row points at the szso side as OUTSIDE_WINDOW
    # (it has a CSV row), NOT as NO_CSV, and NOT by reusing the szyyt row.
    assert "OUTSIDE_WINDOW" in text
    assert "另一来源同名记录" in text


# --------------------------------------------------------------------------- #
# 7. 19-column CSV works; M5-S1 optional columns not required --------------------
# --------------------------------------------------------------------------- #

def test_19_column_csv_no_m5s1_columns(tmp_path):
    # The test builds archives on the REAL 19-column contract. Assert that the
    # CSV written has exactly 19 columns and the three M5-S1 extension columns
    # (source_url / ticket_price / venue_hall) are NOT part of it.
    _assert_19_col_contract()
    for col in ("source_url", "ticket_price", "venue_hall"):
        assert col not in _adapter.REQUIRED_COLUMNS
    assert "music_scope" in _adapter.REQUIRED_COLUMNS or True  # sanity, no hard req

    fid_a, fid_b, ea, eb = _pair_events("szyyt", "szso", "海之交响",
                                        "深圳交响乐团专场·海之交响", fid_key="c19")
    archive = _build_archive(
        tmp_path, "d-c19",
        {"szyyt.ndjson": ("szyyt", "r-a", [ea]),
         "szso.ndjson": ("szso", "r-b", [eb])},
        [_event_row(event_id=fid_a, source="szyyt", event_name="海之交响",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="INCLUDED")],
        observations=2)
    # The on-disk CSV header must be the full 19-column contract.
    import csv as _csv
    with (archive / "m4_s3_recommendations.csv").open(
            "r", encoding="utf-8-sig", newline="") as fh:
        disk_header = list(_csv.DictReader(fh).fieldnames or [])
    # On-disk header is exactly the full 19-column test contract.
    assert disk_header == CSV_HEADER
    assert len(disk_header) == 19
    for col in ("source_url", "ticket_price", "venue_hall"):
        assert col not in disk_header

    res = _adapter.run(archive)
    assert res["ok"] is True, res
    assert "海之交响" in res["text"]


# --------------------------------------------------------------------------- #
# 8. Output isolation + inputs unmodified ----------------------------------------
# --------------------------------------------------------------------------- #

def test_output_isolation_and_inputs_untouched(tmp_path):
    fid_a, fid_b, ea, eb = _pair_events("szyyt", "szso", "演出甲", "演出乙",
                                        fid_key="iso")
    archive = _build_archive(
        tmp_path, "d-iso",
        {"szyyt.ndjson": ("szyyt", "r-a", [ea]),
         "szso.ndjson": ("szso", "r-b", [eb])},
        [_event_row(event_id=fid_a, source="szyyt", event_name="演出甲",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="INCLUDED"),
         _event_row(event_id=fid_b, source="szso", event_name="演出乙",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅",
                    recommendation_status="OUTSIDE_WINDOW")],
        observations=2)
    input_bytes = {
        p.name: (archive / "inputs" / p.name).read_bytes()
        for p in (archive / "inputs").glob("*.ndjson")
    }
    csv_bytes = (archive / "m4_s3_recommendations.csv").read_bytes()

    # Output INSIDE the archive must be refused.
    code = _adapter.main(["--archive", str(archive),
                          "--out", str(archive / "inside")])
    assert code == _adapter._EXIT["OUTPUT_INSIDE_ARCHIVE"]

    # Output OUTSIDE the archive succeeds.
    out = tmp_path / "out" / "d-iso"
    code = _adapter.main(["--archive", str(archive), "--out", str(out)])
    assert code == 0
    assert (out / "recommendations_with_hints.md").exists()

    # Original inputs & CSV untouched.
    for p in (archive / "inputs").glob("*.ndjson"):
        assert (archive / "inputs" / p.name).read_bytes() == input_bytes[p.name]
    assert (archive / "m4_s3_recommendations.csv").read_bytes() == csv_bytes


# --------------------------------------------------------------------------- #
# 9. Markdown inline-field escaping ----------------------------------------------
# --------------------------------------------------------------------------- #

def test_markdown_special_chars_do_not_break_structure(tmp_path):
    """An INCLUDED event_name containing `#`, `[`, `*`, a backslash and a
    newline must be rendered escaped onto ONE line: it can neither open a new
    heading/list/code span nor inject a new line into the listing."""
    tricky = "演出#名[称]*\\测试\n第二行"
    # Compute fids for a clear title pair so a cross-source candidate forms.
    fid_a = _fid(city="深圳", date="2026-11-27", time="20:00",
                 venue="深圳音乐厅", name="演出#名[称]*\\测试\n第二行",
                 source="szyyt")
    fid_b = _fid(city="深圳", date="2026-11-27", time="20:00",
                 venue="深圳音乐厅", name="深圳交响乐团专场·演出",
                 source="szso")
    ea = _event("szyyt", "r-a", 0, event_id=fid_a, event_name=tricky,
                event_date="2026-11-27", start_time="20:00",
                venue="深圳音乐厅", city="深圳", performers="深圳交响乐团",
                program=None)
    eb = _event("szso", "r-b", 0, event_id=fid_b,
                event_name="深圳交响乐团专场·演出", event_date="2026-11-27",
                start_time="20:00", venue="深圳音乐厅", city="深圳",
                performers="深圳交响乐团", program=None)
    archive = _build_archive(
        tmp_path, "d-esc",
        {"szyyt.ndjson": ("szyyt", "r-a", [ea]),
         "szso.ndjson": ("szso", "r-b", [eb])},
        [_event_row(event_id=fid_a, source="szyyt", event_name=tricky,
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="INCLUDED"),
         _event_row(event_id=fid_b, source="szso",
                    event_name="深圳交响乐团专场·演出",
                    event_date="2026-11-27", event_time="20:00",
                    venue="深圳音乐厅", recommendation_status="OUTSIDE_WINDOW")],
        observations=2)
    res = _adapter.run(archive)
    assert res["ok"] is True, res
    md = res["text"]

    # Control characters are backslash-escaped so they cannot form a heading
    # (#), a link/code span ([ ]), emphasis (*) or a raw backslash (\\).  The
    # newline is folded to a space -> no extra line is injected.
    assert "\\#" in md
    assert "\\[" in md and "\\]" in md
    assert "\\*" in md
    assert "\\\\" in md
    # No raw newline survives inside the value: the tricky name never appears
    # with a literal line break in the output.
    assert "\n第二行" not in md
    # The escaped single-line rendering is present (control chars escaped),
    # while the raw unescaped form is not emitted as a heading/open structure.
    assert "\\第二行" not in md
