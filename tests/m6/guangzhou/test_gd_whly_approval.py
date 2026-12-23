"""Task D — 广东省文旅厅 官方审批（营业性演出准予许可）候选信息最小解析.

Offline tests over REAL captured pages (fixtures/gd_whly_approval/), covering
paginated index parsing, detail field mapping, city extraction, missing-field
honesty, duplicate handling, non-performance filtering holdup, and candidate
record semantics (never an Event / never a recommendation).

Acceptance-critical guarantees:
  * ApprovalCandidate is a candidate/early-lead record, never a pipeline Event.
  * Fields are only set when a real page label provides them; URL never guessed.
  * City comes from the venue-address known-city prefix; unknown -> None.
  * maybe_classical is an informational triage hint, never a music_scope.
"""
import json
import os
from datetime import date

import pytest

_FIX = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "gd_whly_approval")

from chordins_core.sources import gd_whly_approval as gd  # noqa: E402


def _read(name):
    with open(os.path.join(_FIX, name), encoding="utf-8") as fh:
        return fh.read()


INDEX = lambda: _read("index_page1.html")
RAKHLIN = lambda: _read("detail_rakhlin.html")
BBC = lambda: _read("detail_bbc_wales.html")
SHUNDE = lambda: _read("detail_shunde.html")

DETAIL_RAKHLIN_URL = "https://whly.gd.gov.cn/audit_newspjggg/content/post_4979515.html"


# ---------------------------------------------------------------------------
# Index / pagination
# ---------------------------------------------------------------------------

def test_index_parses_real_page_rows():
    idx = gd.parse_index(INDEX(), gd.INDEX_URL)
    assert len(idx.entries) == 20
    assert sum(1 for e in idx.entries if e.is_performance) == 11
    # first performance entry carries the real detail url + id.
    perf = next(e for e in idx.entries if e.is_performance)
    assert perf.post_id == "4979544"
    assert perf.url.endswith("/audit_newspjggg/content/post_4979544.html")


def test_index_pagination_from_real_anchors():
    idx = gd.parse_index(INDEX(), gd.INDEX_URL)
    # active-page and next anchors are literal on the real page.
    assert idx.page_number == 1
    assert idx.next_page_url == "https://whly.gd.gov.cn/audit_newspjggg/index_2.html"
    # last-page anchor is literal too.
    assert any(u.endswith("index_113.html") for u in idx.page_urls)


def test_index_no_duplicate_entries():
    ids = [e.post_id for e in gd.parse_index(INDEX(), gd.INDEX_URL).entries]
    assert len(ids) == len(set(ids))  # no duplicate records on the page


def test_index_keeps_non_performance_but_flags():
    # 文物局 relic notices share the same list surface -> kept, flagged not-perf.
    idx = gd.parse_index(INDEX(), gd.INDEX_URL)
    nonperf = [e for e in idx.entries if not e.is_performance]
    assert nonperf
    assert "文物局" in nonperf[0].title


# ---------------------------------------------------------------------------
# Detail field mapping (real evidence)
# ---------------------------------------------------------------------------

def test_rakhlin_classical_sample_full_fields():
    c = gd.parse_detail(RAKHLIN(), DETAIL_RAKHLIN_URL)
    assert c is not None
    assert c.approval_id == "440303110009"        # 证号
    assert c.project_name == "拉赫林的疯狂一日"     # 演出名称
    assert c.organizer == "深圳交响乐团"            # 举办单位
    assert c.city == "深圳"                         # 举办城市 (from address)
    assert c.local_show_date == "2027-01-09"        # 本地演出日期
    assert c.approval_date == "2026-11-06"          # 审批日期
    assert c.performer_count == "128（人）"
    assert c.decision_kind == "涉外/涉港澳台营业性演出变更"
    assert c.source_url == DETAIL_RAKHLIN_URL       # real url, not concatenated


def test_bbc_foshan_city_and_dates():
    c = gd.parse_detail(BBC(), "x")
    assert c.organizer == "深圳音乐厅运营管理有限责任公司"
    assert c.city == "深圳"
    assert c.local_show_date == "2027-01-01"
    assert c.approval_date == "2026-11-06"
    assert c.maybe_classical is True               # 新年音乐会 string hint


def test_shunde_foshan_city_extraction():
    # venue address "广东省佛山市顺德区…" -> city=佛山 (省辖市, not 顺德 alone).
    c = gd.parse_detail(SHUNDE(), "x")
    assert c.city == "佛山"
    assert c.local_show_date == "2026-12-26"
    assert c.maybe_classical is True


# ---------------------------------------------------------------------------
# Missing-field honesty (never guess)
# ---------------------------------------------------------------------------

def test_missing_fields_stay_none():
    # a detail body with only a subset of labels yields missing fields as None
    # without fabrication or guessed source_url. Mirrors the real line structure
    # (labels on their own text lines, value on the next).
    html = """
    <html><head><title>广东省营业性演出准予许可决定（测试）_审批结果公告_广东省文化和旅游厅</title></head>
    <body>
      演出名称
      测试
      证号
      440102
    </body></html>
    """
    c = gd.parse_detail(html, "https://whly.gd.gov.cn/x")
    assert c.project_name == "测试"
    assert c.approval_id == "440102"
    assert c.organizer is None        # no 举办单位 on page
    assert c.city is None             # no venue address -> unknown city
    assert c.local_show_date is None
    assert c.approval_date is None


def test_unknown_city_never_guessed():
    assert gd.extract_city("广东省深圳市福田区") == "深圳"
    assert gd.extract_city("广东省佛山市顺德区") == "佛山"
    assert gd.extract_city(None) is None
    assert gd.extract_city("上海市静安区") is None   # non-Guangdong -> None
    assert gd.extract_city("广东省某未来新区路1号") is None  # unknown city


# ---------------------------------------------------------------------------
# Non-performance / malformed -> None (never fabricate a candidate)
# ---------------------------------------------------------------------------

def test_non_performance_detail_returns_none():
    # A 文物局 relic notice shares the content surface but is not a performance
    # decision -> parse_detail must return None (not a fabricated candidate).
    html = "<html><head><title>广东省文物局关于…的批复</title></head><body>x</body></html>"
    assert gd.parse_detail(html, "x") is None


def test_parse_price_never_touches_event_or_recommendation():
    # Confirm the module has no Event/audit/recommendation dependency surface
    # (no import of the pipeline/Event stack — candidate-only by construction).
    assert gd.__dict__.get("models") is None
    assert gd.__dict__.get("pipeline") is None
    assert "recommend" not in gd.__dict__
    assert "audit_log" not in gd.__dict__
    assert "build_event" not in gd.__dict__


# ---------------------------------------------------------------------------
# maybe_classical is a triage hint, not scope
# ---------------------------------------------------------------------------

def test_maybe_classical_is_informational_only():
    assert gd.is_maybe_classical("XXX新年音乐会") is True
    assert gd.is_maybe_classical("拉赫林的疯狂一日") is False  # name only, honest
    assert gd.is_maybe_classical(None) is False
    assert gd.is_maybe_classical("VAC电音节") is False


# ---------------------------------------------------------------------------
# candidate identity preserved for future cross-source association
# ---------------------------------------------------------------------------

def test_candidate_identity_fields_present_for_association():
    c = gd.parse_detail(RAKHLIN(), DETAIL_RAKHLIN_URL)
    # identity anchors for future association with SZYYT/SZSO/SZBO first-party
    # sources: city + local date + name (+ organizer as promoter evidence).
    assert (c.city, c.local_show_date) == ("深圳", "2027-01-09")
    assert c.organizer
