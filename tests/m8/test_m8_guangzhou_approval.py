from __future__ import annotations

import json
from pathlib import Path

import pytest

from chordins_core.sources import m8_guangzhou_approval as gz
from scripts import run_m8_guangzhou_approval as runner

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/m8_official_approval_validation"
RAW = FIXTURES / "raw/guangzhou"
LATEST_URL = "http://wglj.gz.gov.cn/zwgk/xyxxsgs/xzxk/content/post_11165675.html"
HISTORICAL_URL = "http://wglj.gz.gov.cn/zwgk/xyxxsgs/xzxk/content/post_11134280.html"


def _read(name: str) -> str:
    return (RAW / name).read_text(encoding="utf-8")


def _row(permit_no: str, *, permit_item: str = "测试音乐会", address: str = "广东省星海音乐厅",
         permit_object: str = "某演出公司", business_type: str = "新设立") -> str:
    cells = ["1", "2026/12/16", permit_no, permit_object, business_type,
             permit_item, address, "2027年01月16日至2027年01月16日"]
    return "<tr>" + "".join(f"<td><p>{cell}</p></td>" for cell in cells) + "</tr>"


def _weekly(rows: str, post_id: str = "11165675") -> str:
    return ("<html><body><table><tr>" + "".join(f"<td>{x}</td>" for x in gz.EXPECTED_COLUMNS)
            + "</tr>" + rows + "</table></body></html>")


def _index(posts: str = "", pages: str = "") -> str:
    return f"<html><body>{posts}{pages}</body></html>"


def _entry(pid: str, title: str = "2026年12月行政许可事项（营业性演出）") -> str:
    return f'<a href="/zwgk/xyxxsgs/xzxk/content/post_{pid}.html">{title}</a>'


def _response(url: str, body: str, status: int | None = None) -> runner.Response:
    return runner.Response(body.encode(), status, "text/html; charset=utf-8", url)


def test_latest_week_parses_real_permit_rows_and_raw_fields():
    rows = gz.parse_weekly(_read("latest_week_20261211_17.html"), LATEST_URL)
    # The archived HTML has 35 body rows after its separate 8-column header.
    assert len(rows) == 35
    clayderman = next(row for row in rows if row.permit_no == "440100522026002010")
    assert clayderman.permit_object_raw == "广州畅享娱乐文化经纪有限公司"
    assert clayderman.business_type_raw == "演出活动非内地变更"
    assert clayderman.performance_dates_raw == "2027年01月03日至2027年01月03日"
    assert clayderman.performance_address_raw == "广州市中山纪念堂管理中心"
    assert clayderman.weekly_post_id == "11165675"
    assert clayderman.weekly_url == LATEST_URL
    assert clayderman.parse_status == "parsed"


def test_historical_week_parses_real_rows_and_permit_identity():
    rows = gz.parse_weekly(_read("weekly_post_11134280.html"), HISTORICAL_URL)
    # The archived HTML has 52 body rows after its separate header row.
    assert len(rows) == 52
    ff = next(row for row in rows if row.permit_no == "440100522026001893")
    assert ff.weekly_post_id == "11134280"
    assert "最终幻想VII重生" in ff.permit_item_raw


def test_permit_object_and_address_are_not_semantically_relabelled():
    row = gz.parse_weekly(_read("latest_week_20261211_17.html"), LATEST_URL)[0]
    payload = row.as_dict()
    assert payload["permit_object_raw"] == row.raw_cells[3]
    assert "performer" not in payload
    assert payload["performance_address_raw"] == row.raw_cells[6]
    assert "venue_name" not in payload


def test_duplicate_permit_rows_are_retained_and_flagged():
    markup = _weekly(_row("440100500000000001") + _row("440100500000000001", permit_item="另一事项"))
    rows = gz.parse_weekly(markup, LATEST_URL)
    assert len(rows) == 2
    assert all(row.duplicate_permit_in_week for row in rows)
    assert rows[0].identity == rows[1].identity


def test_changed_content_hash_creates_distinct_version_identity():
    a = gz.parse_weekly(_weekly(_row("440100500000000001")), LATEST_URL)[0]
    b = gz.parse_weekly(_weekly(_row("440100500000000001", permit_item="变更后的音乐会")), LATEST_URL)[0]
    assert a.identity == b.identity
    assert a.content_sha256 != b.content_sha256


def test_different_permit_numbers_are_independent_records():
    rows = gz.parse_weekly(_weekly(_row("440100500000000001") + _row("440100500000000002")), LATEST_URL)
    assert rows[0].identity != rows[1].identity


def test_change_text_is_preserved_without_parent_relation():
    row = gz.parse_weekly(_weekly(_row("440100500000000001", business_type="演出活动非内地变更")), LATEST_URL)[0]
    assert row.business_type_raw.endswith("变更")
    assert "parent" not in row.as_dict()
    assert "relation" not in row.as_dict()


def test_index_reads_weekly_entries_and_literal_historical_pages():
    markup = _read("current_index.html")
    entries, page_urls = gz.parse_index(markup, gz.INDEX_URL)
    assert any(e.post_id == "11165675" for e in entries)
    assert any(url.endswith("index_2.html") for url in page_urls)
    entry = next(e for e in entries if e.post_id == "11165675")
    assert entry.url.endswith("post_11165675.html")
    assert not any(e.post_id == "11164141" for e in entries)  # licence-registry list, not weekly permits


def test_unrecognized_weekly_structure_fails_explicitly():
    with pytest.raises(gz.ParseError, match="header missing"):
        gz.parse_weekly("<html><body><table><tr><td>not the permit table</td></tr></table></body></html>", LATEST_URL)


def test_valid_empty_week_is_distinct_from_parse_failure():
    assert gz.parse_weekly(_weekly(""), LATEST_URL) == []


def test_index_with_no_recognized_links_fails_explicitly():
    with pytest.raises(gz.ParseError, match="not recognized"):
        gz.parse_index("<html><body><p>site unavailable</p></body></html>", gz.INDEX_URL)


def test_cross_run_same_content_is_duplicate_and_changed_content_is_new_version(tmp_path):
    index_markup = _index(_entry("11165675"))
    current_markup = _weekly(_row("440100500000000001"))
    changed_markup = _weekly(_row("440100500000000001", permit_item="变更事项"))
    current = {gz.INDEX_URL: index_markup, LATEST_URL: current_markup}

    def fetch(url: str) -> runner.Response:
        return _response(url, current[url])

    first = runner._scan(fetch, tmp_path, tmp_path / "runs/r1", max_index_pages=None,
                         max_weekly_posts=None, rate_seconds=0, real=False)
    assert first["integrity"] == "complete"
    current[LATEST_URL] = _weekly(_row("440100500000000001"))
    second = runner._scan(fetch, tmp_path, tmp_path / "runs/r2", max_index_pages=None,
                          max_weekly_posts=None, rate_seconds=0, real=False)
    second_row = json.loads((tmp_path / "runs/r2/records.jsonl").read_text().splitlines()[0])
    assert second_row["observation_status"] == "duplicate_observation"
    current[LATEST_URL] = changed_markup
    third = runner._scan(fetch, tmp_path, tmp_path / "runs/r3", max_index_pages=None,
                         max_weekly_posts=None, rate_seconds=0, real=False)
    third_row = json.loads((tmp_path / "runs/r3/records.jsonl").read_text().splitlines()[0])
    assert third_row["observation_status"] == "new_content_version"
    state = json.loads((tmp_path / "record_state.json").read_text())
    assert len(state[f"{gz.SOURCE_SLUG}:440100500000000001"]["versions"]) == 2
    assert len((tmp_path / "observations.jsonl").read_text().splitlines()) == 3


def test_fetch_failure_is_separate_from_success_zero_rows(tmp_path):
    idx = _index(_entry("11165675"))

    def failed_fetch(url: str) -> runner.Response:
        if url == gz.INDEX_URL:
            return _response(url, idx)
        return _response(url, "upstream unavailable", 503)

    failed = runner._scan(failed_fetch, tmp_path / "fail", tmp_path / "fail/runs/r1",
                          max_index_pages=None, max_weekly_posts=None, rate_seconds=0, real=False)
    assert failed["integrity"] == "failed"
    assert failed["weekly_outcomes"][0]["status"] == "request_failed"

    def empty_fetch(url: str) -> runner.Response:
        return _response(url, idx if url == gz.INDEX_URL else _weekly(""), 200)

    empty = runner._scan(empty_fetch, tmp_path / "empty", tmp_path / "empty/runs/r1",
                         max_index_pages=None, max_weekly_posts=None, rate_seconds=0, real=False)
    assert empty["integrity"] == "complete"
    assert empty["weekly_outcomes"][0]["status"] == "success_zero_rows"


def test_page_or_weekly_cap_marks_scan_partial(tmp_path):
    index_markup = _index(_entry("11165675") + _entry("11134280"),
                          '<a href="/zwgk/xyxxsgs/xzxk/index_2.html">2</a>')

    def fetch(url: str) -> runner.Response:
        return _response(url, index_markup if url == gz.INDEX_URL else _weekly(_row("440100500000000001")))

    result = runner._scan(fetch, tmp_path, tmp_path / "runs/r1", max_index_pages=1,
                          max_weekly_posts=1, rate_seconds=0, real=False)
    assert result["integrity"] == "partial"
    assert result["index_pages_pending"]
    assert result["weekly_posts_pending_due_to_cap"] == 1


def test_offline_cli_does_not_call_network_and_requires_explicit_output(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("offline mode attempted network access")

    monkeypatch.setattr(gz, "fetch_html", forbidden)
    out = tmp_path / "offline-run"
    assert runner.main(["--out", str(out)]) == 0
    manifests = list(out.glob("runs/*/run_manifest.json"))
    assert len(manifests) == 1
    assert json.loads(manifests[0].read_text())["mode"] == "offline_fixture"
    with pytest.raises(SystemExit) as error:
        runner.main([])
    assert error.value.code == 2
