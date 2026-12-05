"""M4-S5-S2 — independent read-only renderer tests.

Covers only the new module ``scripts/render_m4_s3_current.py``.  No network,
no real publish/consume, no SQLite, no frozen-object modification.  All tests
build tiny synthetic archives under ``tmp_path``.
"""
import importlib.util
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "chordin_event_crawler"))
spec = importlib.util.spec_from_file_location(
    "render", ROOT / "scripts" / "render_m4_s3_current.py")
renderer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(renderer)

CSV_HEADER = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label", "ticket_saleable",
]


def make_manifest(observations, rebuild="PASS", delivery=None, **extra):
    m = {
        "rebuild": rebuild,
        "counts": {
            "runs_rebuilt": 1,
            "observations": observations,
            "events_projected": 1,
            "recommendable_rows": 1,
        },
        "status_counts": {"INCLUDED": 0, "OUTSIDE_WINDOW": 0},
        "on_sale_subset_count": 0,
        "local_today": "2030-01-01",
        "warnings": [],
    }
    if delivery is not None:
        m["delivery_id"] = delivery
    m.update(extra)
    return m


def csv_row(source="szyyt", event_id="F1", latest="run-a:0",
            event_date="2030-01-10", event_time="19:30", city="深圳",
            venue="音乐厅", event_name="音乐会", program="第一首 第二首 第三首",
            performers="张三", ticket_status="UNKNOWN", ticket_label="票务未知",
            ticket_saleable="False", **kw):
    values = {
        "source": source, "evidence_level": "E2E_FIXTURE", "event_id": event_id,
        "event_date": event_date, "event_time": event_time, "city": city,
        "venue": venue, "event_name": event_name, "music_scope": "CLASSICAL",
        "data_status": "VERIFIED", "ticket_status": ticket_status,
        "program": program, "performers": performers,
        "is_recommendable": "True", "latest_obs_id": latest,
        "recommendation_status": "INCLUDED", "review_reason": "fixture",
        "ticket_label": ticket_label, "ticket_saleable": ticket_saleable,
    }
    values.update(kw)
    return values


def write_csv(archive, *rows, header=True):
    import csv as _csv
    import io as _io
    buf = _io.StringIO()
    if header:
        writer = _csv.DictWriter(buf, fieldnames=CSV_HEADER,
                                 dialect="unix", quoting=_csv.QUOTE_MINIMAL)
        writer.writeheader()
    else:
        writer = _csv.DictWriter(buf, fieldnames=CSV_HEADER,
                                 dialect="unix", quoting=_csv.QUOTE_MINIMAL)
    for row in rows:
        writer.writerow(row)
    # mirror the real archive's UTF-8 BOM
    (archive / "m4_s3_recommendations.csv").write_bytes(
        b"\xef\xbb\xbf" + buf.getvalue().encode("utf-8"))


def make_event(run_id="run-a", seq=0, event_id="F1", *, source_url="http://x",
               ticket_price="100", venue_hall="大厅", conductor="李指",
               soloists="王独", performers="张三", event_name="音乐会",
               program="第一首 第二首 第三首", ticket_status="UNKNOWN"):
    return {
        "event_id": event_id,
        "event_name": event_name,
        "event_date": "2030-01-10",
        "start_time": "19:30",
        "city": "深圳",
        "venue": "音乐厅",
        "music_scope": "CLASSICAL",
        "data_status": "VERIFIED",
        "ticket_status": ticket_status,
        "program": program,
        "performers": performers,
        "source": "szyyt",
        "source_url": source_url,
        "ticket_price": ticket_price,
        "venue_hall": venue_hall,
        "conductor": conductor,
        "soloists": soloists,
    }


def obs_record(run_id, seq, event_json, *, obs_id=None, rec_type="event"):
    if obs_id is None:
        obs_id = f"{run_id}:{seq}"
    rec = {
        "type": rec_type,
        "run_id": run_id,
        "seq": seq,
        "obs_id": obs_id,
        "source": "szyyt",
        "observed_at": "2030-01-01T00:00:00+00:00",
        "snapshot_hash": "fixture",
    }
    if rec_type == "event":
        rec["event_json"] = event_json
    return rec


def write_ndjson(archive, records, name="run-a.ndjson"):
    path = archive / "inputs" / name
    lines = [json.dumps(r, ensure_ascii=False) for r in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_archive(tmp_path, *, manifest=None, rows=None, ndjsons=None,
                  delivery="dlv-1", manifest_delivery=None, include_all=True,
                  rebuild="PASS", observations=1, extra_manifest=None):
    """Assemble a complete archive; returns the archive dir."""
    archive = tmp_path / delivery
    archive.mkdir()
    (archive / "inputs").mkdir()
    if manifest is None:
        manifest = make_manifest(observations, rebuild=rebuild,
                                 delivery=manifest_delivery,
                                 **(extra_manifest or {}))
    (archive / "m4_s3_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    if rows is not None:
        write_csv(archive, *rows)
    for name, records in (ndjsons or {}).items():
        write_ndjson(archive, records, name)
    return archive


def simple_obs(run_id="run-a", seq=0, event_id="F1", **evkw):
    return [obs_record(run_id, seq, make_event(run_id, seq, event_id, **evkw))]


def base_ndjson(n, run_id="run-a", event_id="F1", **evkw):
    """n event records + run_header + run_meta (the 2 non-observation lines)."""
    recs = [{"type": "run_header", "run_id": run_id, "source": "szyyt",
             "status": "STARTED"}]
    for s in range(n):
        recs.append(obs_record(run_id, s, make_event(run_id, s, event_id, **evkw)))
    recs.append({"type": "run_meta", "run_id": run_id, "source": "szyyt",
                 "outcome": "ok_with_output"})
    return recs


# --------------------------------------------------------------------------- #
# A. Normal path
# --------------------------------------------------------------------------- #

def test_normal_path_reads_all_and_outputs_markdown(tmp_path):
    ev = make_event(run_id="run-a", seq=0, event_id="F1", source_url="http://x",
                    ticket_price="100", venue_hall="大厅", conductor="李指",
                    soloists="王独")
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1")],
        ndjsons={"run-a.ndjson": [{"type": "run_header", "run_id": "run-a"},
                                  obs_record("run-a", 0, ev),
                                  {"type": "run_meta", "run_id": "run-a"}]},
        observations=1)
    out = tmp_path / "out"
    result = renderer.render(archive, out)
    assert result["status"] == "OK" and result["ok"]
    path = Path(result["output_path"])
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "delivery_id" in text and "dlv-1" in text
    assert "来源页面" in text and "http://x" in text
    assert "票价" in text and "大厅" in text and "李指" in text and "王独" in text
    # output is OUTSIDE the archive
    assert not str(path).startswith(str(archive) + "")


def test_normal_path_skips_run_header_and_run_meta(tmp_path):
    # 3 event records + run_header + run_meta -> count exactly 3.
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:old0", event_id="M"),
              csv_row(latest="run-a:1", event_id="F1"),
              csv_row(latest="run-a:2", event_id="F2")],
        ndjsons={"run-a.ndjson": [{"type": "run_header", "run_id": "run-a"},
                                  obs_record("run-a", 0, make_event(seq=0, event_id="M")),
                                  obs_record("run-a", 1, make_event(seq=1, event_id="F1")),
                                  obs_record("run-a", 2, make_event(seq=2, event_id="F2")),
                                  {"type": "run_meta", "run_id": "run-a"}]},
        observations=3)
    result = renderer.render(archive, tmp_path / "out2")
    assert result["status"] == "OK"
    assert result["observations"] == 3


def test_latest_obs_id_selects_right_observation_across_multiple(tmp_path):
    # same event_id in two runs: latest_obs_id must pick the newer one's fields.
    old_ev = make_event("run-old", 0, "F1", source_url="http://old",
                        conductor="OLD", venue_hall="旧厅")
    new_ev = make_event("run-new", 5, "F1", source_url="http://new",
                        conductor="NEW", venue_hall="新厅")
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-new:5", event_id="F1")],
        ndjsons={
            "old.ndjson": [{"type": "run_meta", "run_id": "run-old"},
                           obs_record("run-old", 0, old_ev)],
            "new.ndjson": [{"type": "run_meta", "run_id": "run-new"},
                           obs_record("run-new", 5, new_ev)],
        },
        observations=2)
    result = renderer.render(archive, tmp_path / "out3")
    assert result["status"] == "OK"
    text = Path(result["output_path"]).read_text(encoding="utf-8")
    assert "http://new" in text and "OLD" not in text
    assert "新厅" in text and "旧厅" not in text


# --------------------------------------------------------------------------- #
# B. Blocking
# --------------------------------------------------------------------------- #

def test_block_manifest_missing(tmp_path):
    archive = tmp_path / "dlv-x"
    archive.mkdir()
    (archive / "inputs").mkdir()
    # only CSV, no manifest
    write_csv(archive,
              csv_row(source="szyyt", event_id="F1", latest="run-a:0"))
    result = renderer.render(archive, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_MANIFEST_MISSING"


def test_block_manifest_not_pass(tmp_path):
    archive = build_archive(tmp_path, rows=[csv_row(latest="run-a:0")],
                            ndjsons={"run-a.ndjson": simple_obs()},
                            rebuild="FAIL")
    result = renderer.render(archive, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_MANIFEST_NOT_PASS"


def test_block_csv_missing_columns(tmp_path):
    ev = make_event("run-a", 0, "F1")
    archive = tmp_path / "dlv-1"
    archive.mkdir()
    (archive / "inputs").mkdir()
    (archive / "m4_s3_manifest.json").write_text(
        json.dumps(make_manifest(1)), encoding="utf-8")
    # CSV missing a required column
    header = [c for c in CSV_HEADER if c != "latest_obs_id"]
    body = ",".join(header) + "\n"
    vals = {c: "x" for c in header}
    body += ",".join(vals[c] for c in header) + "\n"
    (archive / "m4_s3_recommendations.csv").write_bytes(
        b"\xef\xbb\xbf" + body.encode("utf-8"))
    write_ndjson(archive, [obs_record("run-a", 0, ev)])
    result = renderer.render(archive, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_CSV_INVALID"


def test_block_csv_missing_file(tmp_path):
    archive = tmp_path / "dlv-1"
    archive.mkdir()
    (archive / "inputs").mkdir()
    (archive / "m4_s3_manifest.json").write_text(
        json.dumps(make_manifest(0)), encoding="utf-8")
    result = renderer.render(archive, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_CSV_INVALID"


def test_block_ndjson_unparseable(tmp_path):
    ev = make_event("run-a", 0, "F1")
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0")],
        ndjsons={"run-a.ndjson": [obs_record("run-a", 0, ev)]},
        observations=1)
    # corrupt one line
    (archive / "inputs" / "run-a.ndjson").write_text(
        "NOT-JSON-LINE\n", encoding="utf-8")
    result = renderer.render(archive, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_NDJSON_UNPARSEABLE"


def test_block_ndjson_type_undeterminable(tmp_path):
    ev = make_event("run-a", 0, "F1")
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0")],
        ndjsons={"run-a.ndjson": [{"run_id": "run-a", "seq": 0,
                                   "obs_id": "run-a:0"}]},  # no `type`
        observations=1)
    result = renderer.render(archive, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_NDJSON_TYPE_UNDETERMINABLE"


def test_block_event_count_mismatch(tmp_path):
    ev = make_event("run-a", 0, "F1")
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0")],
        ndjsons={"run-a.ndjson": [obs_record("run-a", 0, ev)]},
        observations=5)  # manifest says 5, file has 1
    result = renderer.render(archive, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_COUNT_MISMATCH"


def test_block_duplicate_obs_id(tmp_path):
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0")],
        ndjsons={"run-a.ndjson": [obs_record("run-a", 0, make_event("run-a", 0, "F2")),
                                  obs_record("run-a", 0, make_event("run-a", 0, "F3"))]},
        observations=2)
    result = renderer.render(archive, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_OBS_ID_DUPLICATE"


def test_block_manifest_delivery_mismatch(tmp_path):
    ev = make_event("run-a", 0, "F1")
    archive = build_archive(
        tmp_path,
        manifest=make_manifest(1, delivery="dlv-1"),
        rows=[csv_row(latest="run-a:0")],
        ndjsons={"run-a.ndjson": [obs_record("run-a", 0, ev)]},
        observations=1)
    # archive dir name is dlv-1 but manifest delivery_id differs -> mismatch
    # build_archive names the dir by `delivery` param; use a different dir name.
    # (self._archive lives at tmp_path/dlv-1; rename to force mismatch)
    moved = tmp_path / "dlv-other"
    archive.rename(moved)
    result = renderer.render(moved, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_MANIFEST_DELIVERY_MISMATCH"


def test_block_no_listing_produced(tmp_path):
    # ensure a blocked render does NOT create a success listing file
    archive = tmp_path / "dlv-x"
    archive.mkdir()
    (archive / "inputs").mkdir()
    write_csv(archive, csv_row())  # no manifest
    out = tmp_path / "blocked_out"
    result = renderer.render(archive, out)
    assert not result["ok"]
    assert result["status"] == "ERROR_MANIFEST_MISSING"
    assert not (out / "recommendations.md").exists()


def test_manifest_without_delivery_id_derives_from_dir_name(tmp_path):
    # mirrors the current real archive: manifest has NO delivery_id field.
    # renderer must derive delivery_id from the dir name, not add a field.
    ev = make_event("run-a", 0, "F1")
    archive = build_archive(
        tmp_path,
        manifest=make_manifest(1),  # no delivery key
        rows=[csv_row(latest="run-a:0", event_id="F1")],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)
    result = renderer.render(archive, tmp_path / "o")
    assert result["status"] == "OK"
    assert result["delivery_id"] == "dlv-1"
    text = Path(result["output_path"]).read_text(encoding="utf-8")
    assert "dlv-1" in text


def test_default_out_directory_and_program_limit_under_project(tmp_path, monkeypatch):
    # CLI entry: --out defaults to <root>/M4_S5_S2_rendered/<delivery_id>/ and
    # --program-limit is honoured. Use a throwaway out dir to avoid touching
    # the real project output for this unit test.
    ev = make_event("run-a", 0, "F1", program="一二三四五")
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1", program="一二三四五")],
        ndjsons={"run-a.ndjson": simple_obs(program="一二三四五")},
        observations=1)
    out = tmp_path / "project" / renderer.DEFAULT_OUT_DIR_NAME / "dlv-1"
    monkeypatch.setattr(renderer, "ROOT", tmp_path / "project")
    argv = ["--archive", str(archive), "--program-limit", "3"]
    rc = renderer.main(argv)
    assert rc == 0
    text = (out / "recommendations.md").read_text(encoding="utf-8")
    assert "完整节目见详细视图" in text


# --------------------------------------------------------------------------- #
# C. Rich-field degrade
# --------------------------------------------------------------------------- #

def test_degrade_latest_obs_id_not_located(tmp_path):
    ev = make_event("run-a", 0, "F1")
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:99", event_id="F1")],  # seq 99 absent
        ndjsons={"run-a.ndjson": [obs_record("run-a", 0, ev)]},
        observations=1)
    result = renderer.render(archive, tmp_path / "o")
    assert result["status"] == "OK"
    text = Path(result["output_path"]).read_text(encoding="utf-8")
    assert "丰富字段" in text and "不可用" in text
    assert "not locatable" in text
    # CSV base fields still present
    assert "音乐会" in text


def test_degrade_event_id_mismatch(tmp_path):
    # obs has event_id F9 but CSV row says F1 -> degrade, don't surface F9 fields
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1")],
        ndjsons={"run-a.ndjson": [obs_record("run-a", 0, make_event(event_id="F9"))]},
        observations=1)
    result = renderer.render(archive, tmp_path / "o")
    assert result["status"] == "OK"
    text = Path(result["output_path"]).read_text(encoding="utf-8")
    assert "丰富字段" in text and "不可用" in text
    assert "event_id" in text
    # mismatched obs rich field must NOT appear
    assert "来源页面" not in text


def test_degrade_event_json_missing(tmp_path):
    # valid outer record, but no event_json -> degrade
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1")],
        ndjsons={"run-a.ndjson": [{"type": "event", "run_id": "run-a", "seq": 0,
                                   "obs_id": "run-a:0", "source": "szyyt"}]},
        observations=1)
    result = renderer.render(archive, tmp_path / "o")
    assert result["status"] == "OK"
    text = Path(result["output_path"]).read_text(encoding="utf-8")
    assert "丰富字段" in text and "不可用" in text
    assert "不参与" not in text  # no false statement


def test_degrade_event_json_not_a_dict(tmp_path):
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1")],
        ndjsons={"run-a.ndjson": [{"type": "event", "run_id": "run-a", "seq": 0,
                                   "obs_id": "run-a:0", "event_json": "oops"}]},
        observations=1)
    result = renderer.render(archive, tmp_path / "o")
    assert result["status"] == "OK"
    text = Path(result["output_path"]).read_text(encoding="utf-8")
    assert "丰富字段" in text and "不可用" in text


# --------------------------------------------------------------------------- #
# D. Display semantics
# --------------------------------------------------------------------------- #

def test_display_unknown_not_saleable(tmp_path):
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", ticket_status="UNKNOWN",
                      ticket_label="票务未知", ticket_saleable="False")],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)
    result = renderer.render(archive, tmp_path / "o")
    text = Path(result["output_path"]).read_text(encoding="utf-8")
    assert "票务状态暂未确认" in text
    assert "来源报告可售" not in text


def test_display_on_sale_fixed_wording(tmp_path):
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", ticket_status="ON_SALE",
                      ticket_label="来源报告可售", ticket_saleable="True")],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    assert "来源报告可售" in text


def test_display_free_reservation(tmp_path):
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", ticket_status="FREE_RESERVATION",
                      ticket_label="需预约", ticket_saleable="False")],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    assert "需预约" in text


def test_display_source_url_label_fixed(tmp_path):
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1")],
        ndjsons={"run-a.ndjson": simple_obs(source_url="http://page/1")},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    assert "来源页面" in text and "http://page/1" in text
    assert "购票" not in text


def test_display_performers_not_inferred_from_soloists(tmp_path):
    # CSV performers missing (empty), but event_json has soloists -> per S1 the
    # performers module is omitted entirely (no 未提供 placeholder); soloists are
    # shown separately and never promoted to the performers slot.  The empty
    # `performers` must not be filled from `soloists`.
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1", performers="")],
        ndjsons={"run-a.ndjson": simple_obs(soloists="王独")},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    assert "演出者：" not in text          # S1: empty performers => module omitted
    assert "演出者：未提供" not in text    # no placeholder residue
    assert "独奏者：王独" in text          # soloists still shown separately


def test_display_program_truncation_and_full_detail(tmp_path):
    long_program = "曲" * 200
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1", program=long_program)],
        ndjsons={"run-a.ndjson": simple_obs(program=long_program)},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o", program_limit=50)
                ["output_path"]).read_text(encoding="utf-8")
    assert "完整节目见详细视图" in text  # truncated indicator
    assert "曲" * 50 in text  # first 50 chars present
    # full program present in detailed view
    assert ("曲" * 200) in text


def test_display_no_event_status(tmp_path):
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1")],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    # the event_status field must never be rendered in the listing body.
    # (only the header's 归档目录 line may echo the tmp dir name, so slice
    # the body after the summary heading and assert it is absent there.)
    body = text.split("## 清单摘要", 1)[1]
    assert "event_status" not in body


def test_display_no_cross_source_merge(tmp_path):
    # two rows, different sources, same-ish title -> must stay independent
    archive = build_archive(
        tmp_path,
        rows=[
            csv_row(source="szso", latest="szso:0", event_id="A",
                    event_name="同一演出"),
            csv_row(source="szyyt", latest="szyyt:0", event_id="B",
                    event_name="同一演出"),
        ],
        ndjsons={
            "szso.ndjson": [obs_record("szso", 0, make_event("szso", 0, "A"))],
            "szyyt.ndjson": [obs_record("szyyt", 0, make_event("szyyt", 0, "B"))],
        },
        observations=2)
    result = renderer.render(archive, tmp_path / "o")
    assert result["status"] == "OK"
    assert result["rows"] == 2
    text = Path(result["output_path"]).read_text(encoding="utf-8")
    assert text.count("### 1.") >= 1 and text.count("### 2.") >= 1
    assert "szso" in text and "szyyt" in text


# --------------------------------------------------------------------------- #
# E. Post-review hardening (输出隔离 / Markdown 安全 / 票务收紧 / 读取归一)
# --------------------------------------------------------------------------- #

def _make_dir_link(link: Path, target: Path) -> bool:
    """Create a filesystem link (symlink on POSIX; junction on Windows) so
    `Path.resolve()` follows it.  Returns False if the environment forbids link
    creation (in which case the caller should skip the test)."""
    import subprocess
    if os.name != "nt":
        try:
            os.symlink(target, link, target_is_directory=True)
            return True
        except OSError:
            return False
    # Windows junction via mklink /J (no symlink privilege required).
    try:
        r = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True)
        return r.returncode == 0 and link.exists()
    except (OSError, subprocess.SubprocessError):
        return False


def _single_row_archive(tmp_path):
    ev = make_event("run-a", 0, "F1")
    return build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1")],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)


def test_block_out_to_archive_itself(tmp_path):
    archive = _single_row_archive(tmp_path)
    result = renderer.render(archive, archive)  # --out == archive dir
    assert not result["ok"]
    assert result["status"] == "ERROR_ARCHIVE_INVALID"
    assert "into the read-only archive" in result["detail"]


def test_block_out_to_archive_subdir(tmp_path):
    archive = _single_row_archive(tmp_path)
    result = renderer.render(archive, archive / "nested")  # inside archive
    assert not result["ok"]
    assert result["status"] == "ERROR_ARCHIVE_INVALID"
    assert "into the read-only archive" in result["detail"]


def test_block_out_via_symlink_into_archive(tmp_path):
    archive = _single_row_archive(tmp_path)
    link = tmp_path / "out_link"
    if not _make_dir_link(link, archive):
        import pytest
        pytest.skip("filesystem link creation not permitted in this environment")
    result = renderer.render(archive, link)  # resolves into the archive
    assert not result["ok"]
    assert result["status"] == "ERROR_ARCHIVE_INVALID"
    assert "into the read-only archive" in result["detail"]


def test_markdown_newline_cannot_inject_structure(tmp_path):
    # a hostile event_name with a newline heading + list item must collapse to
    # a single escaped inline line and must NOT create a new heading/list.
    ev = make_event("run-a", 0, "F1")
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1",
                      event_name="开篇\n## 假标题\n- 假列表项")],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    # no real heading / list injected anywhere in the document
    assert "\n## 假标题" not in text
    assert "\n- 假列表项" not in text
    # the value is present but as a single folded inline line
    assert "## 假标题" not in text


def test_markdown_program_in_fence_cannot_inject_structure(tmp_path):
    # hostile program with newline heading + list; the summary must collapse it
    # and the full original must be shown inside a fenced block in the detail.
    prog = "正\n## 假节目标题\n- 假条目"
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1", program=prog)],
        ndjsons={"run-a.ndjson": simple_obs(program=prog)},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    summary, detail = text.split("## 详细视图", 1)
    # summary: escaped single line, no heading/list injection
    assert "\n## 假节目标题" not in summary
    assert "\n- 假条目" not in summary
    # detail: the raw program is inside a backtick fence (safe code block)
    assert "```" in detail or "``" in detail
    # raw newline content is preserved verbatim inside the fence
    assert "\n## 假节目标题\n- 假条目" in detail


def test_ticket_label_not_trusted_for_non_on_sale(tmp_path):
    # ticket_status != ON_SALE but ticket_label says "来源报告可售" -> must NOT
    # render the saleable wording; use the neutral unknown text instead.
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", ticket_status="PENDING",
                      ticket_label="来源报告可售", ticket_saleable="False")],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    assert "来源报告可售" not in text
    assert "票务状态暂未确认" in text


def test_block_ndjson_invalid_utf8(tmp_path):
    # An NDJSON file that cannot be decoded as UTF-8 -> blocking (normalized
    # read/decode error), NOT an unhandled exception.
    archive = _single_row_archive(tmp_path)
    # scalar manifest is already satisfied by run-a.ndjson's single event; add a
    # file of pure invalid UTF-8 bytes (no valid line to trip another check).
    (archive / "inputs" / "bad.ndjson").write_bytes(b"\xff\xfe\xfd\x80\n")
    result = renderer.render(archive, tmp_path / "o")
    assert not result["ok"]
    assert result["status"] == "ERROR_NDJSON_UNREADABLE"


def _make_file_link(link: Path, target: Path) -> bool:
    """Make `link` a filesystem link whose resolved target equals `target`.

    Tries a real file symlink (POSIX) / file symlink (Windows, needs privilege)
    first; if that is not permitted, falls back to a Windows *directory junction*
    named `link` pointing at `target` (no symlink privilege required) so that
    `link.resolve()` still lands on `target`.  Returns False if neither is
    possible (caller should skip the test).
    """
    import subprocess
    if os.name != "nt":
        try:
            os.symlink(target, link)
            return True
        except OSError:
            return False
    try:
        os.symlink(target, link)
        return True
    except OSError:
        pass
    if link.exists():
        return False
    try:
        r = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True)
        return r.returncode == 0 and link.exists()
    except (OSError, subprocess.SubprocessError):
        return False


def test_block_output_file_symlink_byspasses_archive(tmp_path):
    # Problem A: even when the output *dir* is outside the archive, if
    # `recommendations.md` itself is a pre-existing link pointing into the
    # archive, the render must block and must NOT overwrite the archive target.
    import pytest as _pytest
    archive = _single_row_archive(tmp_path)
    manifest = archive / "m4_s3_manifest.json"
    before = manifest.read_bytes()
    out = tmp_path / "outdir"
    out.mkdir()
    link = out / "recommendations.md"
    if not _make_file_link(link, manifest):
        _pytest.skip("link creation not permitted; cannot exercise Problem A")
    result = renderer.render(archive, out)
    assert not result["ok"]
    assert result["status"] == "ERROR_ARCHIVE_INVALID"
    assert "output file" in result["detail"]
    # archive manifest content is untouched by the refused write
    assert manifest.read_bytes() == before


def _snapshot_tree(root: Path) -> dict:
    """Return a {relative_path: bytes} map of every file under root."""
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            out[str(p.relative_to(root))] = p.read_bytes()
    return out


def test_block_output_file_link_lands_on_archive_dir(tmp_path):
    # Problem A variant that runs even without file-symlink privilege: a
    # directory junction NAMED `recommendations.md` pointing at the archive dir
    # makes the resolved output file land on the archive -> block, and the
    # archive content must be unchanged by the refused write.
    import pytest as _pytest
    archive = _single_row_archive(tmp_path)
    before = _snapshot_tree(archive)
    out = tmp_path / "outdir"
    out.mkdir()
    link = out / "recommendations.md"
    if not _make_file_link(link, archive):
        _pytest.skip("link creation not permitted; cannot exercise Problem A")
    result = renderer.render(archive, out)
    assert not result["ok"]
    assert result["status"] == "ERROR_ARCHIVE_INVALID"
    assert "output file" in result["detail"]
    # the refused write must not have touched any archive content
    assert _snapshot_tree(archive) == before


def test_markdown_html_tag_in_event_name_is_not_raw_html(tmp_path):
    # Problem B: a raw HTML tag in a single-line field must NOT pass through as
    # raw HTML; it is entity-escaped so it renders as inert text.
    hostile = '<img src=x onerror=alert(1)>'
    archive = build_archive(
        tmp_path,
        rows=[csv_row(latest="run-a:0", event_id="F1", event_name=hostile)],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    # no raw HTML tag is formed anywhere in the document
    assert "<img" not in text
    assert "onerror=alert(1)>" not in text
    # the value is preserved as an entity-escaped, inert representation
    assert "&lt;img src=x onerror=alert(1)&gt;" in text


# --------------------------------------------------------------------------- #
# G. R3: manifest metadata HTML/Markdown escaping (local_today / status_counts)
# --------------------------------------------------------------------------- #

def _archive_with_manifest(tmp_path, manifest):
    ev = make_event("run-a", 0, "F1")
    return build_archive(
        tmp_path,
        manifest=manifest,
        rows=[csv_row(latest="run-a:0", event_id="F1")],
        ndjsons={"run-a.ndjson": simple_obs()},
        observations=1)


def test_manifest_local_today_html_escaped(tmp_path):
    # manifest["local_today"] with a raw HTML tag must not produce raw HTML.
    m = make_manifest(1, local_today="<img src=x onerror=alert(1)>")
    archive = _archive_with_manifest(tmp_path, m)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    assert "<img" not in text
    assert "onerror=alert(1)>" not in text
    assert "&lt;img src=x onerror=alert(1)&gt;" in text


def test_manifest_status_counts_key_html_escaped(tmp_path):
    # a hostile status_counts KEY containing an HTML tag must not produce raw
    # HTML; each key/value is escaped independently.
    m = make_manifest(1, status_counts={"<b>K</b>": 3})
    archive = _archive_with_manifest(tmp_path, m)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    assert "<b>" not in text
    assert "&lt;b&gt;K&lt;/b&gt;=3" in text


def test_manifest_status_counts_value_html_escaped(tmp_path):
    # a hostile status_counts VALUE containing an HTML tag must not produce raw
    # HTML (values are rendered via str() before escaping).
    m = make_manifest(1, status_counts={"INCLUDED": "<script>x</script>"})
    archive = _archive_with_manifest(tmp_path, m)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    assert "<script>" not in text
    assert "INCLUDED=&lt;script&gt;x&lt;/script&gt;" in text


def test_manifest_normal_date_and_status_show_normally(tmp_path):
    # a normal manifest's local_today and status_counts must still render.
    # note: status_count KEYS that contain `_` are underscore-escaped by
    # _markdown_escape (renders identically in Markdown, e.g. OUTSIDE\_WINDOW).
    m = make_manifest(1, local_today="2030-01-15",
                      status_counts={"INCLUDED": 7, "OUTSIDE_WINDOW": 3,
                                     "ON_SALE": 2})
    archive = _archive_with_manifest(tmp_path, m)
    text = Path(renderer.render(archive, tmp_path / "o")
                ["output_path"]).read_text(encoding="utf-8")
    assert "local_today" in text and "2030-01-15" in text
    assert "INCLUDED=7" in text
    assert "OUTSIDE\\_WINDOW=3" in text
    assert "ON\\_SALE=2" in text
