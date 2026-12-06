"""M5-S2-S1-S1 — tests for the independent read-only "possibly same event" hint.

Covers (task §四):
  1. 海之交响 -> two INCLUDED rows, hint generated.
  2. 布鲁克纳的浪漫 -> two INCLUDED rows, hint generated.
  3. S3/S6 multi-observation: no miss (F-id mapping), no duplicate hint.
  4. Version disagreement annotated; UNIQUE never treated as confirmed-different.
  5. Single-side recommendation -> single-side hint.
  6. Neither side recommended -> no hint.
  7. Same-source candidate -> not a cross-source hint.
  8. BRIDGE -> alias candidate + evidence, not labelled confirmed same-event.
  9. Negative mechanics: clearly-different events yield no hint.
 10. Invariant: CSV rows/event_id/status unchanged; no merge/identity change.

All tests are offline and deterministic (synthetic audit NDJSON + recommendation
CSV in a tmp archive); no network / Runtime.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

# Locate the package + script under test.
_REPO = Path(__file__).resolve().parent.parent
_PKG = _REPO / "chordin_event_crawler"
if str(_PKG) not in sys.path:
    sys.path.insert(0, str(_PKG))
from chordins_core.pipeline.dedup import make_event_id  # noqa: E402

_SCRIPT = _REPO / "scripts" / "hint_m4_s3_current.py"
_spec = importlib.util.spec_from_file_location("hint_m4_s3_current", _SCRIPT)
_hint = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_hint)
hint = _hint


# --------------------------------------------------------------------------- #
# Synthetic archive builder --------------------------------------------------- #
# --------------------------------------------------------------------------- #

CSV_HEADER = ["event_id", "source", "event_name", "event_date", "event_time",
              "venue", "recommendation_status"]


def _event(source: str, run: str, seq: int, *, event_id: str, event_name: str,
           event_date: str, start_time: str, venue: str, city: str,
           performers: str | None = None, program: str | None = None,
           soloists: str | None = None, source_url: str = "") -> dict:
    """One audit-log 'event' row with a complete event_json."""
    ejson = {
        "event_id": event_id, "event_name": event_name, "event_date": event_date,
        "start_time": start_time, "venue": venue, "city": city,
        "source": source, "source_url": source_url,
    }
    if performers is not None:
        ejson["performers"] = performers
    if program is not None:
        ejson["program"] = program
    if soloists is not None:
        ejson["soloists"] = soloists
    return {
        "type": "event",
        "run_id": run, "seq": seq, "obs_id": f"{run}:{seq}",
        "source": source, "source_url": source_url,
        "event_json": ejson,
        "snapshot_hash": "0000",
    }


def _write_run(path: Path, source: str, run_id: str, events: list[dict]) -> None:
    lines = [{"type": "run_header", "run_id": run_id, "source": source}]
    lines.extend(events)
    lines.append({"type": "run_meta", "run_id": run_id, "source": source})
    path.write_text("\n".join(json.dumps(l, ensure_ascii=False) for l in lines)
                    + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_HEADER)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CSV_HEADER})


def _fid(*, city, date, time, venue, name, source, url="") -> str:
    return make_event_id(city, date, time, venue, name,
                         source=source, source_url=url)


SZSO_NAME = "海之交响"
SZY_TITLE = "深圳交响乐团2026-2027乐季——海之交响"
SZY_CONFLICT_PROGRAM = (
    "完全是另一套节目 钢琴独奏 跟海之交响毫无关系的文字 用于制造 program 冲突")
SZSO_PROGRAM = "艾尔玛·兰普森 海之交响 大型管弦乐团 完整版世界首演"


def _make_haizhixiang_archive(tmp_path: Path, csv_both: bool) -> tuple[Path, str, str]:
    """Build an archive reproducing the SZSO/SZYYT 海之交响 S3/S6 scenario.

    csv_both=False -> only the szyyt side is in the recommendation CSV.
    Returns (archive, fid_szso, fid_szy)."""
    archive = tmp_path / "M4_S3_RUNS" / "d-hz"
    (archive / "inputs").mkdir(parents=True)

    fid_szso = _fid(city="深圳", date="2026-11-27", time="20:00",
                    venue="深圳音乐厅", name=SZSO_NAME, source="szso")
    fid_szy = _fid(city="深圳", date="2026-11-27", time="20:00",
                   venue="深圳音乐厅", name=SZY_TITLE, source="szyyt")

    szso = _event("szso", "run-szso", 0, event_id=fid_szso, event_name=SZSO_NAME,
                  event_date="2026-11-27", start_time="20:00",
                  venue="深圳音乐厅", city="深圳",
                  performers="深圳交响乐团", program=SZSO_PROGRAM,
                  source_url="http://sso/x")
    s3 = _event("szyyt", "run-szy-s3", 0, event_id=fid_szy, event_name=SZY_TITLE,
                event_date="2026-11-27", start_time="20:00",
                venue="深圳音乐厅", city="深圳",
                performers="深圳交响乐团", program=None,
                source_url="http://szyyt/y")   # program=None -> PROBABLE
    s6 = _event("szyyt", "run-szy-s6", 0, event_id=fid_szy, event_name=SZY_TITLE,
                event_date="2026-11-27", start_time="20:00",
                venue="深圳音乐厅", city="深圳",
                performers="深圳交响乐团", program=SZY_CONFLICT_PROGRAM,
                source_url="http://szyyt/y")   # program conflicts -> UNIQUE

    _write_run(archive / "inputs" / "szso.ndjson", "szso", "run-szso", [szso])
    _write_run(archive / "inputs" / "szyyt-s3.ndjson", "szyyt", "run-szy-s3", [s3])
    _write_run(archive / "inputs" / "szyyt-s6.ndjson", "szyyt", "run-szy-s6", [s6])

    rows = []
    if csv_both:
        rows.append({"event_id": fid_szso, "source": "szso",
                     "event_name": SZSO_NAME, "event_date": "2026-11-27",
                     "event_time": "20:00", "venue": "深圳音乐厅",
                     "recommendation_status": "INCLUDED"})
    # The recommendation row for the szyyt event points at S6 (latest).
    rows.append({"event_id": fid_szy, "source": "szyyt",
                 "event_name": SZY_TITLE, "event_date": "2026-11-27",
                 "event_time": "20:00", "venue": "深圳音乐厅",
                 "recommendation_status": "INCLUDED"})
    _write_csv(archive / "m4_s3_recommendations.csv", rows)
    return archive, fid_szso, fid_szy


# --------------------------------------------------------------------------- #
# Tests ----------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #

def test_haizhixiang_two_included_rows_hint(tmp_path):
    archive, fid_a, fid_b = _make_haizhixiang_archive(tmp_path, csv_both=True)
    res = hint.run(archive)
    assert res["ok"] is True, res
    md = res["text"]
    assert "可能是同场" in md
    assert SZSO_NAME in md and "深圳交响乐团" in md
    assert "source_url" not in md  # (no accidental field creep here)
    assert "merged=false" in md and "confirmed=false" in md
    assert "不同观测版本的候选判定存在差异" in md  # S3 candidate + S6 non-candidate
    # exactly one hint (no S3/S6 duplicate)
    assert md.count("### 可能同场") == 1


def test_brukner_two_included_rows_hint(tmp_path):
    archive = tmp_path / "M4_S3_RUNS" / "d-bk"
    (archive / "inputs").mkdir(parents=True)
    fid_szso = _fid(city="深圳", date="2026-12-11", time="20:00",
                    venue="深圳音乐厅", name="布鲁克纳的浪漫", source="szso")
    fid_szy = _fid(city="深圳", date="2026-12-11", time="20:00",
                   venue="深圳音乐厅",
                   name="深圳交响乐团2026-2027乐季——布鲁克纳的浪漫", source="szyyt")
    szso = _event("szso", "r-szso", 0, event_id=fid_szso,
                  event_name="布鲁克纳的浪漫", event_date="2026-12-11",
                  start_time="20:00", venue="深圳音乐厅", city="深圳",
                  performers="深圳交响乐团", program="爱尔加 e小调大提琴协奏曲 Op85")
    szy = _event("szyyt", "r-szy", 0, event_id=fid_szy,
                 event_name="深圳交响乐团2026-2027乐季——布鲁克纳的浪漫",
                 event_date="2026-12-11", start_time="20:00",
                 venue="深圳音乐厅", city="深圳", performers="深圳交响乐团",
                 program=None)
    _write_run(archive / "inputs" / "a.ndjson", "szso", "r-szso", [szso])
    _write_run(archive / "inputs" / "b.ndjson", "szyyt", "r-szy", [szy])
    _write_csv(archive / "m4_s3_recommendations.csv", [
        {"event_id": fid_szso, "source": "szso", "event_name": "布鲁克纳的浪漫",
         "event_date": "2026-12-11", "event_time": "20:00",
         "venue": "深圳音乐厅", "recommendation_status": "INCLUDED"},
        {"event_id": fid_szy, "source": "szyyt",
         "event_name": "深圳交响乐团2026-2027乐季——布鲁克纳的浪漫",
         "event_date": "2026-12-11", "event_time": "20:00",
         "venue": "深圳音乐厅", "recommendation_status": "INCLUDED"},
    ])
    res = hint.run(archive)
    assert res["ok"] is True, res
    assert "可能是同场" in res["text"]
    assert res["text"].count("### 可能同场") == 1


def test_s3_s6_no_miss_and_no_duplicate(tmp_path):
    # The candidate is produced by the S3 observation, but the recommendation
    # row's latest_obs_id points at S6. F-id mapping must still emit ONE hint.
    archive, _, _ = _make_haizhixiang_archive(tmp_path, csv_both=True)
    res = hint.run(archive)
    assert res["ok"] is True
    md = res["text"]
    assert md.count("### 可能同场") == 1          # no duplicate from S3/S6
    assert "run-szy-s3:0" in md or "run-szy-s3" in md  # S3 observation evidence kept


def test_version_disagreement_annotated_not_negative(tmp_path):
    archive, _, _ = _make_haizhixiang_archive(tmp_path, csv_both=True)
    res = hint.run(archive)
    # UNIQUE of the S6 observation must NOT delete the S3 candidate and must NOT
    # be described as a confirmed-different event.
    assert "可能是同场" in res["text"]
    assert "不同观测版本的候选判定存在差异" in res["text"]
    for bad in ("重复演出", "已合并", "已确认同场"):
        assert bad not in res["text"]


def test_single_side_recommendation(tmp_path):
    archive, _, _ = _make_haizhixiang_archive(tmp_path, csv_both=False)
    res = hint.run(archive)
    assert res["ok"] is True
    md = res["text"]
    assert "可能是同场" in md
    assert "不在当前推荐列表" in md          # one side absent -> note
    assert "### 可能同场" in md


def test_neither_side_recommended_no_hint(tmp_path):
    archive = tmp_path / "M4_S3_RUNS" / "d-none"
    (archive / "inputs").mkdir(parents=True)
    fid_a = _fid(city="深圳", date="2026-11-27", time="20:00",
                 venue="深圳音乐厅", name="甲", source="szso")
    fid_b = _fid(city="深圳", date="2026-11-27", time="20:00",
                 venue="深圳音乐厅", name="乙", source="szyyt")
    a = _event("szso", "r-a", 0, event_id=fid_a, event_name="甲",
               event_date="2026-11-27", start_time="20:00",
               venue="深圳音乐厅", city="深圳", performers="X", program=None)
    b = _event("szyyt", "r-b", 0, event_id=fid_b, event_name="乙",
               event_date="2026-11-27", start_time="20:00",
               venue="深圳音乐厅", city="深圳", performers="X", program=None)
    _write_run(archive / "inputs" / "a.ndjson", "szso", "r-a", [a])
    _write_run(archive / "inputs" / "b.ndjson", "szyyt", "r-b", [b])
    # CSV has an unrelated row -> neither side of the candidate is recommended.
    _write_csv(archive / "m4_s3_recommendations.csv", [
        {"event_id": "unrelated-fid-000", "source": "szbo",
         "event_name": "别的演出", "event_date": "2026-12-01",
         "event_time": "19:30", "venue": "深圳滨海",
         "recommendation_status": "INCLUDED"},
    ])
    res = hint.run(archive)
    assert res["ok"] is True
    assert "### 可能同场" not in res["text"]


def test_same_source_not_cross_source_hint(tmp_path):
    archive = tmp_path / "M4_S3_RUNS" / "d-same"
    (archive / "inputs").mkdir(parents=True)
    # Two szyyt events (same slot, similar names, corroborating performers) that
    # are probable duplicates WITHIN the same source -> NOT a cross-source hint.
    fid1 = _fid(city="深圳", date="2026-11-27", time="20:00",
                venue="深圳音乐厅", name="音乐会甲", source="szyyt")
    fid2 = _fid(city="深圳", date="2026-11-27", time="20:00",
                venue="深圳音乐厅", name="音乐会甲·特别场", source="szyyt")
    e1 = _event("szyyt", "r1", 0, event_id=fid1, event_name="音乐会甲",
                event_date="2026-11-27", start_time="20:00",
                venue="深圳音乐厅", city="深圳", performers="某乐团", program=None)
    e2 = _event("szyyt", "r2", 0, event_id=fid2, event_name="音乐会甲·特别场",
                event_date="2026-11-27", start_time="20:00",
                venue="深圳音乐厅", city="深圳", performers="某乐团", program=None)
    _write_run(archive / "inputs" / "a.ndjson", "szyyt", "r1", [e1])
    _write_run(archive / "inputs" / "b.ndjson", "szyyt", "r2", [e2])
    _write_csv(archive / "m4_s3_recommendations.csv", [
        {"event_id": fid1, "source": "szyyt", "event_name": "音乐会甲",
         "event_date": "2026-11-27", "event_time": "20:00",
         "venue": "深圳音乐厅", "recommendation_status": "INCLUDED"},
        {"event_id": fid2, "source": "szyyt", "event_name": "音乐会甲·特别场",
         "event_date": "2026-11-27", "event_time": "20:00",
         "venue": "深圳音乐厅", "recommendation_status": "INCLUDED"},
    ])
    res = hint.run(archive)
    assert res["ok"] is True
    assert "### 可能同场" not in res["text"]      # same-source excluded


def test_bridge_alias_candidate(tmp_path):
    archive = tmp_path / "M4_S3_RUNS" / "d-br"
    (archive / "inputs").mkdir(parents=True)
    # Khatia cross-language: EN performers on the Wu side, CN/EN soloists on the
    # Xinghai side, same slot -> BRIDGE_ARTIST_ALIAS candidate.
    fid_wu = _fid(city="广州", date="2026-11-12", time="20:00",
                  venue="星海音乐厅", name="Khatia Recital Tour in China",
                  source="wu")
    fid_xh = _fid(city="广州", date="2026-11-12", time="20:00",
                  venue="星海音乐厅", name="卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会",
                  source="xinghai")
    wu = _event("wu", "r-wu", 0, event_id=fid_wu,
                event_name="Khatia Recital Tour in China",
                event_date="2026-11-12", start_time="20:00",
                venue="星海音乐厅", city="广州",
                performers="Pianist Khatia Buniatishvili")
    xh = _event("xinghai", "r-xh", 0, event_id=fid_xh,
                event_name="卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会",
                event_date="2026-11-12", start_time="20:00",
                venue="星海音乐厅", city="广州",
                soloists="卡蒂雅·布尼亚季什维莉  Khatia Buniatishvili")
    _write_run(archive / "inputs" / "wu.ndjson", "wu", "r-wu", [wu])
    _write_run(archive / "inputs" / "xh.ndjson", "xinghai", "r-xh", [xh])
    _write_csv(archive / "m4_s3_recommendations.csv", [
        {"event_id": fid_xh, "source": "xinghai",
         "event_name": "卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会",
         "event_date": "2026-11-12", "event_time": "20:00",
         "venue": "星海音乐厅", "recommendation_status": "INCLUDED"},
    ])
    res = hint.run(archive)
    assert res["ok"] is True
    md = res["text"]
    assert "跨语言艺人别名候选，请人工核验" in md
    assert "卡蒂雅" in md and "Khatia" in md
    assert "已确认" not in md and "重复演出" not in md and "已合并" not in md


def test_negative_clearly_different_no_hint(tmp_path):
    archive = tmp_path / "M4_S3_RUNS" / "d-neg"
    (archive / "inputs").mkdir(parents=True)
    # Same slot but a clearly-conflicting performers field -> dedup UNIQUE -> no
    # candidate -> no hint. This is a mechanism negative, not a UNIQUE-as-negative
    # claim on the fragile S3/S6 case above.
    fid_a = _fid(city="深圳", date="2026-11-27", time="20:00",
                 venue="深圳音乐厅", name="A", source="szso")
    fid_b = _fid(city="深圳", date="2026-11-27", time="20:00",
                 venue="深圳音乐厅", name="B", source="szyyt")
    a = _event("szso", "r-a", 0, event_id=fid_a, event_name="A",
               event_date="2026-11-27", start_time="20:00",
               venue="深圳音乐厅", city="深圳", performers="甲乐团完全",
               program=None)
    b = _event("szyyt", "r-b", 0, event_id=fid_b, event_name="B",
               event_date="2026-11-27", start_time="20:00",
               venue="深圳音乐厅", city="深圳", performers="乙乐团完全不同",
               program=None)
    _write_run(archive / "inputs" / "a.ndjson", "szso", "r-a", [a])
    _write_run(archive / "inputs" / "b.ndjson", "szyyt", "r-b", [b])
    _write_csv(archive / "m4_s3_recommendations.csv", [
        {"event_id": fid_a, "source": "szso", "event_name": "A",
         "event_date": "2026-11-27", "event_time": "20:00",
         "venue": "深圳音乐厅", "recommendation_status": "INCLUDED"},
        {"event_id": fid_b, "source": "szyyt", "event_name": "B",
         "event_date": "2026-11-27", "event_time": "20:00",
         "venue": "深圳音乐厅", "recommendation_status": "INCLUDED"},
    ])
    res = hint.run(archive)
    assert res["ok"] is True
    assert "### 可能同场" not in res["text"]


def test_invariant_csv_untouched_and_isolated_output(tmp_path):
    archive, _, _ = _make_haizhixiang_archive(tmp_path, csv_both=True)
    csv_path = archive / "m4_s3_recommendations.csv"
    before = csv_path.read_bytes()
    res = hint.run(archive)
    assert res["ok"] is True
    assert len(res["text"]) > 0
    assert csv_path.read_bytes() == before      # archive not modified

    # Output isolation: refuse writing inside the archive.
    inner = archive / "same_event_hints.md"
    code = hint.main(["--archive", str(archive), "--out", str(inner)])
    assert code == hint._EXIT["OUTPUT_INSIDE_ARCHIVE"]
    assert not inner.exists()


def test_ok_exit_and_output_written(tmp_path):
    archive, _, _ = _make_haizhixiang_archive(tmp_path, csv_both=True)
    out = tmp_path / "hints" / "same_event_hints.md"
    code = hint.main(["--archive", str(archive), "--out", str(out)])
    assert code == 0
    assert out.exists()
    assert "可能是同场" in out.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# M5-S2-S1-S1-R1: source-combination fold keys --------------------------------- #
# --------------------------------------------------------------------------- #

def test_shared_fid_endpoint_different_source_combos_fold_separately(tmp_path):
    """Two DIFFERENT F-id pairs share one common F-id endpoint (fid_core from
    szyyt), but their source combinations differ (szyyt<->szso vs
    szyyt<->szdjy).  Each source combination must fold to its OWN hint, never
    merged by the shared endpoint."""
    archive = tmp_path / "M4_S3_RUNS" / "r1-src-combos"
    (archive / "inputs").mkdir(parents=True)
    fid_core = _fid(city="深圳", date="2026-12-20", time="20:00",
                    venue="深圳音乐厅", name="新年音乐会", source="szyyt")
    fid_szso = _fid(city="深圳", date="2026-12-20", time="20:00",
                    venue="深圳音乐厅", name="深圳交响乐团新年音乐会", source="szso")
    fid_szdjy = _fid(city="深圳", date="2026-12-20", time="20:00",
                     venue="深圳音乐厅", name="深圳大剧院新年交响", source="szdjy")

    # All three share performers 深圳交响乐团 so `core` pairs with both others;
    # szso and szdjy each put a program that conflicts with the OTHER's program,
    # blocking the szso<->szdjy combination, while core's program=None means its
    # pairs with both remain candidates (performers corroborate).  Result: exactly
    # two cross-source combinations (szyyt<->szso and szyyt<->szdjy).
    core = _event("szyyt", "r-core", 0, event_id=fid_core,
                  event_name="新年音乐会", event_date="2026-12-20", start_time="20:00",
                  venue="深圳音乐厅", city="深圳", performers="深圳交响乐团",
                  program=None)
    szso = _event("szso", "r-szso", 0, event_id=fid_szso,
                  event_name="深圳交响乐团新年音乐会", event_date="2026-12-20",
                  start_time="20:00", venue="深圳音乐厅", city="深圳",
                  performers="深圳交响乐团",
                  program="艾尔玛·兰普森 大提琴协奏曲 完整版世界首演")
    szdjy = _event("szdjy", "r-szdjy", 0, event_id=fid_szdjy,
                   event_name="深圳大剧院新年交响", event_date="2026-12-20",
                   start_time="20:00", venue="深圳音乐厅", city="深圳",
                   performers="深圳交响乐团",
                   program="完全是另一套节目 与上述大提琴毫无关系的文字 用于制造 program 冲突")

    # Two distinct cross-source combinations, both sharing fid_core:
    # szyyt<->szso AND szyyt<->szdjy.  These are two different F-id pairs whose
    # only common point is the shared fid_core endpoint.
    _write_run(archive / "inputs" / "szyyt.ndjson", "szyyt", "r-core", [core])
    _write_run(archive / "inputs" / "szso.ndjson", "szso", "r-szso", [szso])
    _write_run(archive / "inputs" / "szdjy.ndjson", "szdjy", "r-szdjy", [szdjy])
    _write_csv(archive / "m4_s3_recommendations.csv", [
        {"event_id": fid_core, "source": "szyyt", "event_name": "新年音乐会",
         "event_date": "2026-12-20", "event_time": "20:00",
         "venue": "深圳音乐厅", "recommendation_status": "INCLUDED"},
        {"event_id": fid_szso, "source": "szso",
         "event_name": "深圳交响乐团新年音乐会", "event_date": "2026-12-20",
         "event_time": "20:00", "venue": "深圳音乐厅",
         "recommendation_status": "INCLUDED"},
        {"event_id": fid_szdjy, "source": "szdjy",
         "event_name": "深圳大剧院新年交响", "event_date": "2026-12-20",
         "event_time": "20:00", "venue": "深圳音乐厅",
         "recommendation_status": "INCLUDED"},
    ])
    res = hint.run(archive)
    assert res["ok"] is True, res
    md = res["text"]
    # Two distinct source-combination hints ('szzso' vs 'szdjy'), never merged.
    assert md.count("### 可能同场") == 2
    assert "szso#%s" % fid_szso[:8] in md
    assert "szdjy#%s" % fid_szdjy[:8] in md
    # Each hint's evidence line names the actual source pair (no cross-contam.).
    ev_lines = [l for l in md.splitlines() if l.startswith("- 观测证据:")]
    assert len(ev_lines) == 2
    srcs = ["szso", "szdjy"]
    for ln in ev_lines:
        assert ("szyyt" in ln and any(s in ln for s in srcs)), ln


def test_same_source_combo_reversed_direction_single_hint(tmp_path):
    """Same candidate source combination backed by multiple observation pairs ->
    the canonical (fid,source) fold key is order-invariant, so they still collapse
    into exactly ONE hint."""
    archive = tmp_path / "M4_S3_RUNS" / "r1-reversed"
    (archive / "inputs").mkdir(parents=True)
    fid_a = _fid(city="广州", date="2026-12-05", time="20:00",
                 venue="星海音乐厅", name="A乐团音乐会", source="szso")
    fid_b = _fid(city="广州", date="2026-12-05", time="20:00",
                 venue="星海音乐厅", name="广州B乐季A乐团音乐会", source="szyyt")
    # Two observations in the same source combo, candidate generated both ways.
    a = _event("szso", "r-a", 0, event_id=fid_a, event_name="A乐团音乐会",
               event_date="2026-12-05", start_time="20:00",
               venue="星海音乐厅", city="广州", performers="A乐团", program=None)
    a2 = _event("szso", "r-a2", 0, event_id=fid_a, event_name="A乐团音乐会",
                event_date="2026-12-05", start_time="20:00",
                venue="星海音乐厅", city="广州", performers="A乐团", program=None)
    b = _event("szyyt", "r-b", 0, event_id=fid_b,
               event_name="广州B乐季A乐团音乐会", event_date="2026-12-05",
               start_time="20:00", venue="星海音乐厅", city="广州",
               performers="A乐团", program=None)
    _write_run(archive / "inputs" / "a.ndjson", "szso", "r-a", [a])
    _write_run(archive / "inputs" / "a2.ndjson", "szso", "r-a2", [a2])
    _write_run(archive / "inputs" / "b.ndjson", "szyyt", "r-b", [b])
    _write_csv(archive / "m4_s3_recommendations.csv", [
        {"event_id": fid_a, "source": "szso", "event_name": "A乐团音乐会",
         "event_date": "2026-12-05", "event_time": "20:00",
         "venue": "星海音乐厅", "recommendation_status": "INCLUDED"},
        {"event_id": fid_b, "source": "szyyt", "event_name": "广州B乐季A乐团音乐会",
         "event_date": "2026-12-05", "event_time": "20:00",
         "venue": "星海音乐厅", "recommendation_status": "INCLUDED"},
    ])
    res = hint.run(archive)
    assert res["ok"] is True, res
    md = res["text"]
    assert md.count("### 可能同场") == 1


def test_same_source_combo_s3_s6_single_hint_with_version_flag(tmp_path):
    """Same source combination under S3/S6 -> single hint, version disagreement
    computed only within that source combination."""
    archive = tmp_path / "M4_S3_RUNS" / "r1-s3s6"
    (archive / "inputs").mkdir(parents=True)
    fid_szso = _fid(city="深圳", date="2026-11-27", time="20:00",
                    venue="深圳音乐厅", name="海之交响", source="szso")
    fid_szy = _fid(city="深圳", date="2026-11-27", time="20:00",
                   venue="深圳音乐厅",
                   name="深圳交响乐团2026-2027乐季——海之交响", source="szyyt")
    szso = _event("szso", "run-szso", 0, event_id=fid_szso, event_name="海之交响",
                  event_date="2026-11-27", start_time="20:00",
                  venue="深圳音乐厅", city="深圳",
                  performers="深圳交响乐团", program=SZSO_PROGRAM,
                  source_url="http://sso/x")
    s3 = _event("szyyt", "run-szy-s3", 0, event_id=fid_szy,
                event_name="深圳交响乐团2026-2027乐季——海之交响",
                event_date="2026-11-27", start_time="20:00",
                venue="深圳音乐厅", city="深圳",
                performers="深圳交响乐团", program=None)
    s6 = _event("szyyt", "run-szy-s6", 0, event_id=fid_szy,
                event_name="深圳交响乐团2026-2027乐季——海之交响",
                event_date="2026-11-27", start_time="20:00",
                venue="深圳音乐厅", city="深圳",
                performers="深圳交响乐团", program=SZY_CONFLICT_PROGRAM)
    _write_run(archive / "inputs" / "szso.ndjson", "szso", "run-szso", [szso])
    _write_run(archive / "inputs" / "szyyt-s3.ndjson", "szyyt", "run-szy-s3", [s3])
    _write_run(archive / "inputs" / "szyyt-s6.ndjson", "szyyt", "run-szy-s6", [s6])
    _write_csv(archive / "m4_s3_recommendations.csv", [
        {"event_id": fid_szso, "source": "szso", "event_name": "海之交响",
         "event_date": "2026-11-27", "event_time": "20:00",
         "venue": "深圳音乐厅", "recommendation_status": "INCLUDED"},
        {"event_id": fid_szy, "source": "szyyt",
         "event_name": "深圳交响乐团2026-2027乐季——海之交响",
         "event_date": "2026-11-27", "event_time": "20:00",
         "venue": "深圳音乐厅", "recommendation_status": "INCLUDED"},
    ])
    res = hint.run(archive)
    assert res["ok"] is True, res
    md = res["text"]
    assert md.count("### 可能同场") == 1
    assert "不同观测版本的候选判定存在差异" in md
    assert "merged=false" in md and "confirmed=false" in md


# --------------------------------------------------------------------------- #
# M5-S2-S1-S1-R2: single-side reversed mapping + direct reversed fold ---------- #
# --------------------------------------------------------------------------- #

def test_single_side_reversed_direction_other_name(tmp_path):
    """R2-A: single-sided recommendation backed by a REVERSED candidate
    direction (szso is the candidate's obs_a, szyyt is obs_b).  The rendered
    'other side' name must come from the actual other-side event — resolved by
    matching the canonical event_id — never from candidate ev_a/ev_b order."""
    from types import SimpleNamespace
    fid_szy = _fid(city="广州", date="2026-12-05", time="20:00",
                   venue="星海音乐厅", name="新年音乐会", source="szyyt")
    fid_szso = _fid(city="广州", date="2026-12-05", time="20:00",
                    venue="星海音乐厅", name="深圳交响乐团新年音乐会", source="szso")
    ev_szy = {"event_id": fid_szy, "event_name": "新年音乐会",
              "source": "szyyt", "event_date": "2026-12-05", "start_time": "20:00",
              "venue": "星海音乐厅", "city": "广州"}
    ev_szso = {"event_id": fid_szso, "event_name": "深圳交响乐团新年音乐会",
               "source": "szso", "event_date": "2026-12-05", "start_time": "20:00",
               "venue": "星海音乐厅", "city": "广州"}
    oa = SimpleNamespace(obs_id="szyyt:0", source="szyyt", event=ev_szy)
    ob = SimpleNamespace(obs_id="szso:0", source="szso", event=ev_szso)
    # Only the szyyt side is in the recommendation CSV (single-side).
    rows_by_fid = {fid_szy: {"event_id": fid_szy, "source": "szyyt",
                             "event_name": "新年音乐会", "event_date": "2026-12-05",
                             "event_time": "20:00", "venue": "星海音乐厅",
                             "recommendation_status": "INCLUDED"}}

    # Run BOTH candidate directions against the same single-side recommendation.
    # Whichever direction puts the recommended (szyyt) side into obs_b is exactly
    # the reversal the old code mis-mapped; so covering both directions proves the
    # other-name fix for any canonical fid ordering.
    for obs_a, obs_b in (("szso:0", "szyyt:0"), ("szyyt:0", "szso:0")):
        p = SimpleNamespace(obs_a=obs_a, obs_b=obs_b,
                            reason="PROBABLE_DUPLICATE")
        bridged = SimpleNamespace(observations=[oa, ob], candidates=[p],
                                  bridge_evidence={(obs_a, obs_b): None})
        folded = hint._folded_candidates(bridged)
        assert len(folded) == 1  # one source combination, regardless of direction
        text = "\n".join(hint._render_hint(folded[0], rows_by_fid))
        assert "当前推荐记录" in text
        # The 'other side' must be the szso record with ITS name, not szyyt's.
        assert "另一侧来源 szso 的记录" in text
        assert "深圳交响乐团新年音乐会" in text   # correct other-side name
        assert "不在当前推荐列表" in text


def test_fold_reversed_and_forward_direction_collapse(tmp_path):
    """R2-B: feed _folded_candidates BOTH (obs_a, obs_b) AND (obs_b, obs_a).
    They must collapse into the same single source-combination entry (no
    duplicate hint) while preserving each candidate's actual observation
    relationship; a distinct source combination stays in its own entry."""
    from types import SimpleNamespace
    fid_a = _fid(city="深圳", date="2026-12-20", time="20:00",
                 venue="深圳音乐厅", name="新年音乐会", source="szyyt")
    fid_b = _fid(city="深圳", date="2026-12-20", time="20:00",
                 venue="深圳音乐厅", name="深圳交响乐团新年音乐会", source="szso")
    fid_c = _fid(city="深圳", date="2026-12-20", time="20:00",
                 venue="深圳音乐厅", name="深圳大剧院新年交响", source="szdjy")
    ev_a = {"event_id": fid_a, "event_name": "新年音乐会", "source": "szyyt",
            "event_date": "2026-12-20", "start_time": "20:00",
            "venue": "深圳音乐厅", "city": "深圳"}
    ev_b = {"event_id": fid_b, "event_name": "深圳交响乐团新年音乐会",
            "source": "szso", "event_date": "2026-12-20", "start_time": "20:00",
            "venue": "深圳音乐厅", "city": "深圳"}
    ev_c = {"event_id": fid_c, "event_name": "深圳大剧院新年交响",
            "source": "szdjy", "event_date": "2026-12-20", "start_time": "20:00",
            "venue": "深圳音乐厅", "city": "深圳"}
    oa = SimpleNamespace(obs_id="szyyt:0", source="szyyt", event=ev_a)
    ob = SimpleNamespace(obs_id="szso:0", source="szso", event=ev_b)
    oc = SimpleNamespace(obs_id="szdjy:0", source="szdjy", event=ev_c)
    # Same source combination emitted BOTH ways, plus one other combination.
    p_ab = SimpleNamespace(obs_a="szyyt:0", obs_b="szso:0", reason="PROBABLE_DUPLICATE")
    p_ba = SimpleNamespace(obs_a="szso:0", obs_b="szyyt:0", reason="PROBABLE_DUPLICATE")
    p_ac = SimpleNamespace(obs_a="szyyt:0", obs_b="szdjy:0", reason="PROBABLE_DUPLICATE")
    bridged = SimpleNamespace(
        observations=[oa, ob, oc],
        candidates=[p_ab, p_ba, p_ac],
        bridge_evidence={("szyyt:0", "szso:0"): None,
                         ("szso:0", "szyyt:0"): None,
                         ("szyyt:0", "szdjy:0"): None},
    )
    folded = hint._folded_candidates(bridged)
    # Two distinct source combinations -> exactly TWO entries (the reversed +
    # forward pair collapse into one, leaving no duplicate).
    assert len(folded) == 2

    combo_sets = {frozenset((e["source_a"], e["source_b"])) for e in folded}
    assert frozenset(("szyyt", "szso")) in combo_sets
    assert frozenset(("szyyt", "szdjy")) in combo_sets

    # The single szyyt<->szso entry preserves BOTH candidate directions.
    szso_entry = next(e for e in folded
                      if frozenset((e["source_a"], e["source_b"])) ==
                      frozenset(("szyyt", "szso")))
    assert len(szso_entry["candidates"]) == 2
    rels = {(c["obs_a"], c["obs_b"]) for c in szso_entry["candidates"]}
    assert ("szyyt:0", "szso:0") in rels
    assert ("szso:0", "szyyt:0") in rels


def test_single_side_other_name_matches_source_too(tmp_path):
    """R3: other-name resolution must match BOTH event_id AND source. A
    same-F-id evidence item from a DIFFERENT source, appearing FIRST in the
    candidate list, must NOT be selected as the other side's name over the
    evidence that matches (other_fid, other_src)."""
    fid_reco = _fid(city="广州", date="2026-12-05", time="20:00",
                    venue="星海音乐厅", name="新年音乐会", source="szyyt")
    fid_other = _fid(city="广州", date="2026-12-05", time="20:00",
                     venue="星海音乐厅", name="深圳交响乐团新年音乐会",
                     source="szso")

    def ev(fid, src, name):
        return {"event_id": fid, "event_name": name, "source": src,
                "event_date": "2026-12-05", "start_time": "20:00",
                "venue": "星海音乐厅", "city": "广州"}

    # Recommended side = canonical A (szyyt / fid_reco); other side = canonical B
    # (szso / fid_other).  candidates[0] deliberately carries a WRONG-source
    # evidence item (fid == fid_other but source == 'szdjy') FIRST, while the
    # correct (fid_other, szso) evidence only appears in candidates[1].  The
    # source-aware match must skip the wrong one and pick the correct name.
    entry = {
        "fid_a": fid_reco, "fid_b": fid_other,
        "source_a": "szyyt", "source_b": "szso",
        "version_disagreement": False,
        "candidates": [
            # Wrong-source same-fid evidence first (would match on fid alone).
            {"obs_a": "szdjy:0", "obs_b": "szyyt:0",
             "reason": "PROBABLE_DUPLICATE",
             "source_a": "szdjy", "source_b": "szyyt",
             "ev_a": ev(fid_other, "szdjy", "另一套来源的同场名称"),
             "ev_b": ev(fid_reco, "szyyt", "新年音乐会"),
             "bridge_evidence": None},
            # Correct (fid_other, szso) evidence.
            {"obs_a": "szyyt:0", "obs_b": "szso:0",
             "reason": "PROBABLE_DUPLICATE",
             "source_a": "szyyt", "source_b": "szso",
             "ev_a": ev(fid_reco, "szyyt", "新年音乐会"),
             "ev_b": ev(fid_other, "szso", "深圳交响乐团新年音乐会"),
             "bridge_evidence": None},
        ],
    }

    rows_by_fid = {fid_reco: {"event_id": fid_reco, "source": "szyyt",
                              "event_name": "新年音乐会",
                              "event_date": "2026-12-05", "event_time": "20:00",
                              "venue": "星海音乐厅",
                              "recommendation_status": "INCLUDED"}}
    text = "\n".join(hint._render_hint(entry, rows_by_fid))
    # The other name is the (fid_other, szso) record, not the szdjy one.
    assert "深圳交响乐团新年音乐会" in text
    assert "另一套来源的同场名称" not in text
    assert "另一侧来源 szso 的记录" in text
