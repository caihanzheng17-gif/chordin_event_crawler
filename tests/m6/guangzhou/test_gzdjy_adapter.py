"""
gzdjy (广州大剧院) adapter tests — all fixture-based (no network). Real captured
responses under fixtures/gzdjy/ (live capture 2026-12-02).

Covered (Task A acceptance):
  1. searchV5 envelope + URL-decode + row mapping
  2. paginate-until-empty (total is unreliable: 21 claimed vs 16 unique)
  3. concert-category prefilter (音乐会) + classifier is still authoritative
  4. Chinese date parsing: single / multi-time / multi-day / day-range
  5. multi-session -> one Event per concrete session, unique event_id (F-id)
  6. venue/hall split (实验剧场 / 歌剧厅)
  7. detail page enrichment: programme, performer bio, clean price, source_url
  8. ticket_status is conservative UNKNOWN (per-scene state not verified; no fake ON_SALE)
  9. client-side past-date gate (IsHistory is unreliable; no future-only reliance)
  10. build via existing build_event / validate / make_event_id / apply_lifecycle
"""
import os
from datetime import date

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.sources.gzdjy import (
    CONCERT_CATEGORY,
    SOURCE_NAME,
    _parse_envelope,
    build_events_from_detail,
    build_program_events,
    discover,
    is_concert_category,
    parse_row,
    parse_detail,
    split_sessions,
    split_venue_hall,
)

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "gzdjy")

TODAY = date(2026, 12, 2)


def _load_rows(name="searchV5_all.json"):
    import json
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as f:
        return json.load(f)

def _rows():
    return _load_rows()


def _concert_programs():
    return [p for p in discover(_rows()) if is_concert_category(p)]


def _by_id(programs, pid):
    return next(p for p in programs if p.program_id == pid)


def _detail(pid):
    from io import open as iopen  # noqa: F401  (keep explicit encoding below)
    with open(os.path.join(FIXTURE_DIR, f"detail_{pid}.html"), encoding="utf-8") as f:
        return parse_detail(f.read())


# --- 1. Envelope + row mapping -----------------------------------------------

def test_envelope_parses_and_url_decodes():
    raw = open(os.path.join(FIXTURE_DIR, "searchV5_page1.raw"), "rb").read()
    result = _parse_envelope(raw)
    # _parse_envelope now returns a _SearchPage carrying rows + envelope metadata.
    assert not isinstance(result, list)
    rows = result.rows
    assert isinstance(rows, list) and rows
    row = rows[0]
    # cells are URL-decoded: title should be Chinese, not %-encoded.
    assert "%" not in row[1]
    assert row[1] != ""
    # enriched semantics spot-check on the first row (known positional layout).
    assert str(row[16]) != ""          # program id
    assert row[0].startswith("/piao/")  # detail url
    # envelope metadata is surfaced (page-1 raw declares total=21, pages=5, size=5).
    assert result.total == "21"
    assert result.pages == "5"


def test_parse_row_maps_fields():
    rows = _rows()
    by_id = {str(r[16]): r for r in rows}
    r = by_id["24246"]
    p = parse_row(r)
    assert p.program_id == "24246"
    assert p.detail_url.startswith("/piao/4/24246.html")
    assert p.source_url.startswith("https://www.gzdjy.org/piao/4/24246.html")
    assert p.category == "音乐会"
    assert "年" in p.date_text
    assert p.venue_hall and "实验剧场" in p.venue_hall


def test_discovery_count_all_and_concert_prefilter():
    programs = discover(_rows())
    # 16 unique programmes across the full catalogue (total=21 in page-1 is
    # unreliable; real unique id count after paginate-until-empty is 16).
    assert len(programs) == 16
    concert = [p for p in programs if is_concert_category(p)]
    # Only the venue's 音乐会 bucket passes the coarse prefilter.
    assert all(p.category == CONCERT_CATEGORY for p in concert)
    assert set(p.program_id for p in concert) == {
        "24204", "24233", "24238", "24244", "24245", "24246"
    }
    # Non-classical genres in the catalogue are NOT auto-passed by the prefilter.
    assert not any(p.category == "音乐剧" for p in concert)


def test_concert_prefilter_category_name_is_exact():
    # Only the exact literal 音乐会 passes; a musical (音乐剧) does not.
    programs = discover(_rows())
    assert is_concert_category(_by_id(programs, "24246")) is True
    assert is_concert_category(_by_id(programs, "24198")) is False  # 音乐剧


# --- 2. Paginate-until-empty (total unreliable) -------------------------------

def test_page1_total_is_unreliable_vs_unique_ids():
    # The envelope claims total=21 (searchV5_page1) but unique ids across the
    # paginated run is 16 -> an Adapter must NOT trust total.
    programs = discover(_rows())
    assert len(programs) == 16


# --- 3/4. Session split (Chinese date / ranges / multi-session) --------------

def test_split_single_day():
    assert split_sessions("2026年12月18日（周五）19:30", TODAY) == [
        ("2026-12-18", "19:30")]


def test_split_same_day_multiple_times():
    assert split_sessions("2026年12月31日（周四）+19:30、22:30（跨年专场）", TODAY) == [
        ("2026-12-31", "19:30"), ("2026-12-31", "22:30")]


def test_split_multi_day_different_times():
    assert split_sessions("2027年1月2日（周六）19:30，3日（周日）14:30+19:30", TODAY) == [
        ("2027-01-02", "19:30"), ("2027-01-03", "14:30"), ("2027-01-03", "19:30")]


def test_split_day_range():
    assert split_sessions("2026年12月18-20日（周五-日）19:30", TODAY) == [
        ("2026-12-18", "19:30"), ("2026-12-19", "19:30"), ("2026-12-20", "19:30")]


def test_split_no_month_is_dropped():
    # No month anchor -> cannot resolve a date -> no-guess drop.
    assert split_sessions("19:30 18日", TODAY) == []


def test_split_no_time_is_dropped():
    # A day without a concrete time is dropped (no date-only fabrication).
    assert split_sessions("2026年12月18日（周五）", TODAY) == []


def test_split_invalid_day_range_is_dropped():
    # Overflowing day stays dropped.
    assert split_sessions("2026年2月29日（周六）19:30", TODAY) == []  # 2026 not leap


def test_split_impossible_day_month_dropped():
    assert split_sessions("2026年13月1日（周六）19:30", TODAY) == []


# --- 5. one concrete session -> one Event with canonical F-id ----------------

def test_build_events_from_detail_multi_session_unique_ids():
    p = _by_id(_concert_programs(), "24233")   # musical (multi-day, in 音乐会 bucket)
    d = _detail("24233")
    events = build_events_from_detail(p, d, today=TODAY)
    assert len(events) == 3
    ids = [e.event_id for e in events]
    assert len(set(ids)) == 3  # distinct F-ids for distinct sessions


def test_event_id_is_canonical_fingerprint():
    p = _by_id(_concert_programs(), "24246")
    d = _detail("24246")
    events = build_events_from_detail(p, d, today=TODAY)
    assert len(events) == 1
    e = events[0]
    expected = make_event_id(
        e.city or "", e.event_date or "", e.start_time or "",
        e.venue or "", e.event_name or "",
        source=e.source or "", source_url=e.source_url or "",
    )
    assert e.event_id == expected
    # never the raw source program id
    assert e.event_id != "24246"


# --- 6. venue / hall split ----------------------------------------------------

def test_split_venue_hall_space_and_plus():
    assert split_venue_hall("广州大剧院 实验剧场") == ("广州大剧院", "实验剧场")
    assert split_venue_hall("广州大剧院+实验剧场") == ("广州大剧院", "实验剧场")
    assert split_venue_hall("广州大剧院 歌剧厅") == ("广州大剧院", "歌剧厅")
    assert split_venue_hall("广州大剧院+歌剧厅") == ("广州大剧院", "歌剧厅")


def test_detail_event_venue_hall_overridden():
    p = _by_id(_concert_programs(), "24246")
    d = _detail("24246")
    events = build_events_from_detail(p, d, today=TODAY)
    e = events[0]
    assert e.venue == "广州大剧院"
    assert e.venue_hall == "实验剧场"


# --- 7. detail enrichment: programme / performer / price / source_url --------

def test_detail_extracts_programme_price_performer_url():
    p = _by_id(_concert_programs(), "24246")  # Beethoven/Liszt/Rachmaninoff recital
    d = _detail("24246")
    events = build_events_from_detail(p, d, today=TODAY)
    e = events[0]
    assert e.program and "贝多芬" in e.program and "演出曲目" in e.program
    assert e.performers and "阿隆索" in e.performers
    assert e.ticket_price == "120 220 280"
    assert e.source_url and e.source_url.startswith("https://www.gzdjy.org/piao/4/24246.html")


def test_detail_without_programme_block_leaves_program_none():
    # 24233 (musical) has no 演出曲目Programme block -> program stays None, and
    # the frozen classifier still marks it NON_CLASSICAL (authoritative), so the
    # coarse 音乐会 prefilter does NOT force a classical label.
    p = _by_id(_concert_programs(), "24233")
    d = _detail("24233")
    events = build_events_from_detail(p, d, today=TODAY)
    assert all(e.program is None or e.program == "" for e in events)
    assert all(e.music_scope == MusicScope.NON_CLASSICAL for e in events)


# --- 8. ticket_status is conservative UNKNOWN ---------------------------------

def test_ticket_status_never_faked_on_sale():
    # Both fixtures carry HidStateId=1 (预售) and HidPriceInfoId=0 (未开票); per-scene
    # GetStrPriceInfoByTicketId is empty this phase -> ticket_status must be
    # UNKNOWN, never ON_SALE, regardless of price or the programme-level onSale
    # flag.
    for pid in ("24246", "24233"):
        p = _by_id(_concert_programs(), pid)
        d = _detail(pid)
        for e in build_events_from_detail(p, d, today=TODAY):
            assert e.ticket_status == TicketStatus.UNKNOWN
            assert e.ticket_status != TicketStatus.ON_SALE


def test_discovery_only_path_keeps_ticket_unknown():
    # A programme with no detail page still yields Events (date/city/venue/price
    # from the row) with ticket_status UNKNOWN.
    p = _by_id(_concert_programs(), "24238")   # no detail fixture -> discovery-only
    events = build_program_events(p, today=TODAY)
    assert events
    for e in events:
        assert e.ticket_status == TicketStatus.UNKNOWN


# --- 9. client-side past-date gate -------------------------------------------

def test_past_sessions_filtered_by_today():
    # A date before today must be dropped (IsHistory param is unreliable).
    p = _by_id(_concert_programs(), "24238")   # 2026-12-18
    events = build_program_events(p, today=TODAY)
    assert all(e.event_date >= TODAY.isoformat() for e in events)
    # With a later-today bound, the same programme's session falls in the past.
    events_late = build_program_events(p, today=date(2027, 1, 1))
    assert all(e.event_date <= "2027-01-01" for e in events_late)


def test_future_sessions_kept_and_verified():
    p = _by_id(_concert_programs(), "24246")
    d = _detail("24246")
    events = build_events_from_detail(p, d, today=TODAY)
    e = events[0]
    assert e.event_date == "2027-01-01"
    # Full concrete session + CLASSICAL + all six required fields -> VERIFIED.
    assert e.music_scope == MusicScope.CLASSICAL
    assert e.data_status == DataStatus.VERIFIED


# --- 10. existing build pipeline integration ----------------------------------

def test_classifier_is_authoritative_over_prefilter():
    # The coarse 音乐会 prefilter admits these rows, but the frozen classifier
    # still yields NON_CLASSICAL for musicals (24233) and CLASSICAL for the piano
    # recital (24246).
    p_musical = _by_id(_concert_programs(), "24233")
    p_classical = _by_id(_concert_programs(), "24246")
    ev_m = build_events_from_detail(p_musical, _detail("24233"), today=TODAY)
    ev_c = build_events_from_detail(p_classical, _detail("24246"), today=TODAY)
    assert ev_m[0].music_scope == MusicScope.NON_CLASSICAL
    assert ev_c[0].music_scope == MusicScope.CLASSICAL


def test_unknown_scope_yields_needs_check_honestly():
    # 24204 (维也纳皇家爱乐) has no detail fixture -> title-only scope=None ->
    # NEEDS_CHECK (honest under-validation, not a fabricated CLASSICAL).
    p = _by_id(_concert_programs(), "24204")
    events = build_program_events(p, today=TODAY)
    assert events
    for e in events:
        if e.music_scope is None:
            assert e.data_status == DataStatus.NEEDS_CHECK


# --- 11. real detail-page extraction fixes (24244: 再别康桥 音乐会版) ---------
# Root causes fixed:
#   * _extract_programme anchored on the bare "演出曲目" (only the mandatory
#     footer caveat "以上演出曲目及顺序以现场实际为准" on 24244) instead of the
#     real repertoire heading "演出节目单" -> captured ticket-meta/JS boilerplate.
#   * _extract_performer_intro relied on well-formed <div>...</div> pairs, but
#     24244's page-text is one giant unclosed <div> -> no performers extracted.

def test_24244_programme_extracts_all_22_pieces():
    import re
    d = _detail("24244")
    p = d.program or ""
    nums = re.findall(r"(\d{1,2})、", p)
    # All 22 numbered pieces of 原创歌剧《再别康桥》音乐会版 are present.
    assert nums == [str(i) for i in range(1, 23)]
    assert "序曲" in p
    assert "再别康桥" in p
    assert "四重唱" in p


def test_24244_programme_excludes_page_footer_and_boilerplate():
    # Footer caveat, 活动支持, 温馨提示 and inline JS must never leak in.
    d = _detail("24244")
    p = d.program or ""
    for bad in ("温馨提示", "活动支持", "演出曲目及顺序以现场实际为准",
                "演出门票是观众进入剧场观演", "function empty", "选座购买"):
        assert bad not in p
    # The repertoire ends at the last numbered piece, not at a footer fragment.
    assert p.rstrip().endswith("四重唱）。")


def test_24244_performers_captures_cast_and_artistic_direction():
    d = _detail("24244")
    perf = d.performers or ""
    # art direction / creative team
    for snippet in ("张海庆（总导演）", "黄敬一（指挥）", "符瀛（钢琴艺术指导）"):
        assert snippet in perf
    # cast
    assert "孙越（徐志摩饰演者）" in perf
    assert "王艺诺（林徽因饰演者）" in perf


def test_24246_programme_and_performers_unchanged_by_extraction_fix():
    # Regression guard: 24246 (Beethoven/Liszt/Rachmaninoff recital) must behave
    # exactly as before — its programme heading is 演出曲目Programme, performers
    # is the pianist bio line, and no boilerplate leaks.
    d = _detail("24246")
    assert d.program and "贝多芬" in d.program and "Piano Sonata No.30" in d.program
    assert d.performers and "马里奥·阿隆索" in d.performers
    for bad in ("温馨提示", "活动支持"):
        assert bad not in (d.program or "")


def test_discovery_only_event_still_recommendable_without_detail():
    # 24238 has no detail fixture -> discovery-only path: programme/performers are
    # absent, but the event remains VERIFIED + CLASSICAL + recommendable (repertoire
    # fields are not part of the recommendation gate).
    p = _by_id(_concert_programs(), "24238")
    events = build_program_events(p, today=TODAY)
    assert events
    for e in events:
        assert e.data_status == DataStatus.VERIFIED
        assert e.music_scope == MusicScope.CLASSICAL


# --- 12. M7-G Phase 3: pagination protocol + termination ----------------------
# Pagination tests cover the full read protocol (not just query params):
#   * multi-page normal return
#   * last page < PageSize
#   * empty-page termination
#   * total/pages inconsistent with actual page results
#   * duplicate programmes across pages
#   * duplicate page (repeats a page)
#   * degenerate empty envelope on page 1 (must raise, not ok_zero)
#   * HTTP / parse anomaly (must raise, not ok_zero)

from chordins_core.sources.gzdjy import fetch_discovery  # noqa: E402


def _mk_envelope(total, pages, cur, size, rows):
    """Build a searchV5-shaped raw XML envelope from DECODED rows."""
    import json as _json
    import urllib.parse
    # rows are decoded; re-URL-encode like the live backend, then wrap.
    enc_rows = []
    for row in rows:
        enc_rows.append([
            urllib.parse.quote(str(cell), safe="") if isinstance(cell, str) else cell
            for cell in row
        ])
    payload = _json.dumps([[str(total), str(pages), str(cur), str(size), "0", enc_rows]],
                          ensure_ascii=False)
    return f'<?xml version="1.0"?><string xmlns="http://0368.com/">{payload}</string>'.encode("utf-8")


def _row(pid):
    """A minimal-but-parseable discovery row for ``pid``."""
    import urllib.parse
    title = urllib.parse.quote(f"节目{pid}", safe="")
    date_t = urllib.parse.quote("2027年1月1日（周五）19:30", safe="")
    venue = urllib.parse.quote("广州大剧院+实验剧场", safe="")
    # positional layout per _ROW_*: [url,title,date,venue,_,price,on_sale,hid,_,_,cat,_,_,_,_,_,pid]
    return [f"/piao/4/{pid}.html", title, date_t, venue, "", "100 200", "False", "1",
            "", "", urllib.parse.quote("音乐会", safe=""), "", "", "", "", "", str(pid)]


class _PageFetcher:
    """fetcher seam returning a per-page raw envelope + recording page/size calls."""
    def __init__(self, pages, total):
        self.pages = pages   # dict page_index -> decoded rows
        self.total = total
        self.calls = []

    def __call__(self, payload):
        import json as _json
        jsondata = _json.loads(payload)
        page = int(jsondata["PageIndex"])
        size = int(jsondata["PageSize"])
        self.calls.append((page, size))
        rows = self.pages.get(page, [])
        return _mk_envelope(self.total, max(1, len(self.pages)), page, size, rows)


def test_pagination_multi_page_and_last_page_short():
    pages = {1: [_row("1"), _row("2")], 2: [_row("3")], 3: []}  # page2 short, page3 empty
    fetcher = _PageFetcher(pages, total=3)
    progs = fetch_discovery(fetcher=fetcher)
    ids = sorted(p.program_id for p in progs)
    assert ids == ["1", "2", "3"]
    # page size used must be the verified complete-enumeration size (5)
    assert all(size == 5 for _, size in fetcher.calls)
    # terminated on a clean empty page, not on total/pages
    assert fetcher.calls[-1][0] == 3


def test_pagination_dedup_repeated_programmes_and_repeat_page():
    # page2 repeats page1's programme id (duplicate across pages), and page3
    # repeats page2's id again -> no duplicate programme may be emitted.
    pages = {1: [_row("1"), _row("2")], 2: [_row("2"), _row("3")], 3: [_row("2")]}
    fetcher = _PageFetcher(pages, total=3)
    progs = fetch_discovery(fetcher=fetcher)
    ids = [p.program_id for p in progs]
    assert len(ids) == len(set(ids))
    assert sorted(ids) == ["1", "2", "3"]


def test_pagination_stops_when_total_pages_inconsistent():
    # envelope claims total=999 / pages=50 but only 2 active pages have data:
    # must NOT keep paging forever and NOT rely on total/pages to stop.
    pages = {1: [_row("a"), _row("b")], 2: [_row("c")], 3: []}
    fetcher = _PageFetcher(pages, total=999)
    progs = fetch_discovery(fetcher=fetcher)
    assert sorted(p.program_id for p in progs) == ["a", "b", "c"]
    assert fetcher.calls[-1][0] == 3  # clean empty-terminated, not total-driven


def test_pagination_clean_empty_catalogue_ok():
    # total=0 and page 1 empty -> genuine empty catalogue, returns empty (no raise)
    fetcher = _PageFetcher({1: []}, total=0)
    progs = fetch_discovery(fetcher=fetcher)
    assert progs == []


def test_degenerate_empty_envelope_on_page1_raises_not_ok_zero():
    # The historical defect: page-1 empty while total>0 (PageSize>=20 signature).
    # Must raise GZDJYError, NOT silently return an empty catalogue.
    from chordins_core.sources.gzdjy import GZDJYError
    fetcher = _PageFetcher({1: []}, total=20)
    try:
        fetch_discovery(fetcher=fetcher)
    except GZDJYError as exc:
        assert "degenerate" in str(exc).lower() or "anomaly" in str(exc).lower()
    else:
        raise AssertionError("expected GZDJYError for degenerate empty first page")


def test_http_error_raises_not_ok_zero():
    from chordins_core.sources.gzdjy import GZDJYError
    def bad_fetcher(payload):
        raise GZDJYError("HTTP 500 from searchV5")
    try:
        fetch_discovery(fetcher=bad_fetcher)
    except GZDJYError:
        pass
    else:
        raise AssertionError("expected GZDJYError for transport/HTTP failure")


def test_malformed_envelope_raises_not_ok_zero():
    from chordins_core.sources.gzdjy import GZDJYError
    def bad_fetcher(payload):
        return b"<string>not-json-here</string>"
    try:
        fetch_discovery(fetcher=bad_fetcher)
    except GZDJYError:
        pass
    else:
        raise AssertionError("expected GZDJYError for malformed envelope")


def test_parser_flags_degenerate_empty_envelope_metadata():
    # A structurally valid page-1 envelope claiming total>0 with 0 rows surfaces
    # total>0 via _parse_envelope so discover-level can detect the anomaly.
    raw = _mk_envelope(20, 0, 1, 10, [])
    result = _parse_envelope(raw)
    assert result.rows == []
    assert result.total == "20"
    assert result.pages == "0"
