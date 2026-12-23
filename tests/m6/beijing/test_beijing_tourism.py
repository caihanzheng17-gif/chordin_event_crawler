"""北京旅游网 (visitbeijing.com.cn) weekly performance-ledger adapter tests (Beijing V1.1).

Routes every ledger row through the unchanged Discovery pipeline
(build_event -> classify -> make_event_id -> validate -> apply_lifecycle) and
keeps only CLASSICAL / MIXED rows. Pure offline: works from the captured weekly
xlsx + article fixtures and skips any network fetch.
"""
import os
from datetime import date

import pytest

from chordins_core.sources.beijing_tourism import (
    SOURCE_NAME,
    NON_CLASSICAL_CATEGORY2,
    LedgerRow,
    parse_xlsx,
    rows_to_events,
    serial_to_datetime,
    _extract_cs_article,
    _xlsx_url,
)
from chordins_core.models.event import MusicScope, EventStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "beijing_tourism")


def _xlsx_bytes() -> bytes:
    with open(os.path.join(FIXTURE_DIR, "week_20260921-27.xlsx"), "rb") as f:
        return f.read()


def _rows():
    return parse_xlsx(_xlsx_bytes(), source_url="http://www.visitbeijing.com.cn/week")


# --- parse_xlsx ----------------------------------------------------------------

def test_parse_xlsx_returns_ledger_rows():
    rows = _rows()
    assert rows
    for r in rows[:50]:
        assert isinstance(r, LedgerRow)
        assert r.venue and r.title


def test_parse_xlsx_skips_non_numeric_serial_rows():
    # Only rows with a numeric 序号 survive; header/title rows are dropped.
    rows = _rows()
    for r in rows:
        assert r.serial.isdigit()


def test_parse_xlsx_seven_columns_present():
    rows = _rows()
    sample = rows[0]
    assert sample.venue and sample.group is not None
    assert sample.title and sample.category2 is not None and sample.category3 is not None
    assert sample.time_serial is not None


# --- serial_to_datetime ---------------------------------------------------------

def test_serial_to_datetime_reads_date_and_time():
    # 46288.8125 -> 2026-09-23 19:30
    d, t = serial_to_datetime(46288.8125)
    assert d == "2026-09-23"
    assert t == "19:30"


def test_serial_to_datetime_zero_fraction_keeps_time_none():
    d, t = serial_to_datetime(46288.0)
    assert d == "2026-09-23"
    assert t is None  # never fabricate a time


def test_serial_to_datetime_none_or_negative_ignored():
    assert serial_to_datetime(None) == (None, None)
    assert serial_to_datetime(-1) == (None, None)


# --- rows_to_events (Discovery -> build_event -> classify -> validate) ---------

def test_rows_to_events_only_classical_or_mixed():
    events = rows_to_events(_rows(), today=date(2026, 9, 20))
    assert events
    for e in events:
        assert e.music_scope in (MusicScope.CLASSICAL, MusicScope.MIXED)
        assert e.data_status == "VERIFIED"
        assert e.event_date and e.start_time and e.venue and e.event_name
        assert e.event_status == EventStatus.NORMAL


def test_rows_to_events_past_rows_excluded():
    events = rows_to_events(_rows(), today=date(2026, 9, 29))
    assert not events  # all week rows are < cutoff


def test_rows_to_events_populates_venue_and_city():
    events = rows_to_events(_rows(), today=date(2026, 9, 20))
    for e in events:
        assert e.city == "北京"
        assert e.venue
        assert e.source == SOURCE_NAME


def test_rows_to_events_venuenot_normalized_to_guessed_hall():
    # 中山公园音乐堂 appears verbatim (both sources share the full name).
    venues = {e.venue for e in rows_to_events(_rows(), today=date(2026, 9, 20))}
    assert "中山公园音乐堂" in venues


def test_rows_to_events_no_city_name_as_venue():
    """No emitted event may carry a bare non-specific venue like '北京' (the
    city name) instead of a real venue. Regression: 北京音乐厅 (Beijing Concert
    Hall, a standalone canonical venue) was previously mis-split by the generic
    NCPA hall rule into venue='北京' + hall='音乐厅', so the 《几回回》 row landed
    VERIFIED with venue='北京'. split_venue now keeps 北京音乐厅 whole, so this
    row must emit with venue='北京音乐厅' and no event may have venue=='北京'."""
    events = rows_to_events(_rows(), today=date(2026, 9, 20))
    assert events
    for e in events:
        assert e.venue not in ("北京", "北京市")  # a city name is never a venue
    hall_events = [e for e in events if "几回回" in (e.event_name or "")]
    assert hall_events
    for e in hall_events:
        assert e.venue == "北京音乐厅"
        assert e.venue_hall is None


def test_rows_to_events_missing_title_or_venue_skipped():
    assert rows_to_events([LedgerRow(1, "厅", "团", "", "音乐会", "", 46288.8125, "u")]) == []
    assert rows_to_events([LedgerRow(1, "", "团", "曲目", "音乐会", "", 46288.8125, "u")]) == []


# --- rejection-path: category2 non-classical genres must NOT become VERIFIED -----
# The adapter gates on the ledger's own 二级分类 (category2). A row whose category2
# is a non-classical genre must never reach build_event/classify — otherwise a
# 舞剧/综艺 title with no music-form cue slips in as VERIFIED CLASSICAL.

@pytest.mark.parametrize("cat2", sorted(NON_CLASSICAL_CATEGORY2))
def test_rows_to_events_rejects_non_classical_category2(cat2):
    # A plausible title that the title-based classifier would otherwise tag
    # CLASSICAL (contains a classical form word) — but the source's own genre
    # column says non-classical, so it must be rejected up-front.
    row = LedgerRow(1, "某剧场", "某团体", "《某作品》音乐剧场", cat2, "", 46288.8125, "u")
    assert rows_to_events([row], today=date(2026, 9, 20)) == []


def test_rows_to_events_rejects_dance_and_variety_like_real_fixture():
    # Real ledger false positives (QA: 永不消逝的电波/颜真卿/李白/云南印象/海上夫人/
    # 西游 are 舞蹈/舞剧; 欢乐北京/好歌天天唱 are 综艺). None may emit.
    cases = [
        LedgerRow(1, "天桥剧场", "河北演艺集团", "《颜真卿》", "舞蹈", "舞剧", 46288.8125, "u"),
        LedgerRow(2, "北京天桥艺术中心大剧场", "上海歌舞团", "《永不消逝的电波》", "舞蹈", "舞剧", 46288.8125, "u"),
        LedgerRow(3, "朝阳公园中心岛·贝壳剧场", "云南杨丽萍文化传播股份有限公司", "《云南印象》", "舞蹈", "舞剧", 46288.8125, "u"),
        LedgerRow(4, "国家大剧院台湖剧场", "亚彬舞影工作室", "《海上夫人》", "舞蹈", "舞剧", 46288.8125, "u"),
        LedgerRow(5, "国家大剧院台湖剧场", "亚彬舞影工作室", "《西游》", "舞蹈", "舞剧", 46288.8125, "u"),
        LedgerRow(6, "广德楼戏园", "北京歌剧舞剧院", "《欢乐北京》", "综艺及其他", "综艺", 46288.8125, "u"),
        LedgerRow(7, "火家瓦社", "北京歌剧舞剧院", "《好歌天天唱》", "综艺及其他", "综艺", 46288.8125, "u"),
    ]
    assert rows_to_events(cases, today=date(2026, 9, 20)) == []


def test_rows_to_events_keeps_genuine_classical_row_not_overfiltered():
    # A row whose category2 is 音乐会/歌剧/音乐节 (real classical candidates) must
    # still be emitted — the category2 rejection must not over-filter.
    row = LedgerRow(1, "国家大剧院", "国家大剧院管弦乐团",
                    "吕嘉与国家大剧院管弦乐团演绎马勒第一交响曲", "音乐会", "", 46288.8125, "u")
    events = rows_to_events([row], today=date(2026, 9, 20))
    assert len(events) == 1
    assert events[0].music_scope == MusicScope.CLASSICAL
    assert events[0].data_status == "VERIFIED"


def test_rows_to_events_empty_category2_not_rejected():
    # An empty/blank category2 is not in the reject set — a clearly classical row
    # with a missing genre cell must still classify (not over-filtered).
    row = LedgerRow(1, "中山公园音乐堂", "某团", "梁祝传世经典小提琴名曲音乐会", "", "", 46288.8125, "u")
    events = rows_to_events([row], today=date(2026, 9, 20))
    assert len(events) == 1
    assert events[0].music_scope in (MusicScope.CLASSICAL, MusicScope.MIXED)


def test_rows_to_events_cast_kept_unknown_not_guessed():
    events = rows_to_events(_rows(), today=date(2026, 9, 20))
    for e in events:
        # No cast is ever synthesized from thin air.
        assert e.performers is not None


# --- article -> xlsx url bridge (offline) --------------------------------------

def _article_html() -> str:
    return open(os.path.join(FIXTURE_DIR, "week_20260921-27_article.html"), encoding="utf-8").read()


def test_xlsx_url_resolves_from_article_html():
    # The fixture is a double-escaped capture, so the structured cs_article may
    # not parse; the html fallback regex must still recover a real .xlsx ref.
    url = _xlsx_url(_extract_cs_article(_article_html()), _article_html())
    assert url and ".xlsx" in url
    assert "visitbeijing" in url or "img-rs" in url


def test_xlsx_url_none_on_empty_html():
    assert _xlsx_url({}, "") is None


def test_extract_cs_article_none_on_plain_html():
    assert _extract_cs_article("<html><p>no article</p></html>") is None


def test_xlsx_url_recovers_from_cs_article_when_parseable():
    # When the article string is clean JSON, the URL comes from cs_article.
    obj = {"content": '附件：<a href="//img-rs.visitbeijing.com.cn/a/b.xlsx">下载</a>'}
    url = _xlsx_url(obj, "")
    assert url is not None
    assert "b.xlsx" in url


def test_resolve_xlsx_url_handles_scheme_less_host_qualified():
    from chordins_core.sources.beijing_tourism import _resolve_xlsx_url
    # Scheme-less host-qualified ("host/path") is already absolute — it must
    # NOT get XCEL_BASE double-prefixed (that was the live 404 bug).
    assert _resolve_xlsx_url("img-rs.visitbeijing.com.cn/a/b.xlsx") == \
        "http://img-rs.visitbeijing.com.cn/a/b.xlsx"


def test_resolve_xlsx_url_variants():
    from chordins_core.sources.beijing_tourism import _resolve_xlsx_url, XCEL_BASE
    assert _resolve_xlsx_url("http://h/a.xlsx") == "http://h/a.xlsx"
    assert _resolve_xlsx_url("//h/a.xlsx") == "http://h/a.xlsx"
    assert _resolve_xlsx_url("/a/b.xlsx") == f"{XCEL_BASE}/a/b.xlsx"
    assert _resolve_xlsx_url("a/b.xlsx") == f"{XCEL_BASE}/a/b.xlsx"
    assert _resolve_xlsx_url("") is None
    assert _resolve_xlsx_url(None) is None
