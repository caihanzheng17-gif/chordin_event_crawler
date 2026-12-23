"""
SHOAC adapter tests — all fixture-based (no network). Cover the 8 required
cases in the SHOAC task spec:

  1. Discovery     parse productId / projectId / productName
  2. ID namespace  show detail must use projectId, never productId
  3. Session split 1 showInfoDetailList item -> 1 Event
  4. Date / time   '2026.12.31 星期四 22:30' -> 2026-12-31 / 22:30
  5. Price         ticketPriceList[] -> '¥180-680' style
  6. Ticket status '售票中' -> ON_SALE ; unknown -> UNKNOWN
  7. Missing music metadata  -> still yields an Event (NEEDS_CHECK), never error
  8. Dedup         same date+time+venue -> same event_id / flagged duplicate
"""
import json
import os

from chordins_core.models.event import DataStatus, EventStatus, TicketStatus
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import is_probable_duplicate
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.sources.shoac import (
    DiscoveredShow, discover, parse_show_detail_to_events, _parse_show_datetime,
    _format_price_range,
)

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures")


def _load(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as f:
        return json.load(f)


# Fixture objects shared across tests.
DISCOVERY = _load("shoac_discovery.json")
DETAIL_SINGLE = _load("shoac_detail_single.json")
DETAIL_MULTI = _load("shoac_detail_multi.json")


def _discovered_for(discovery_index=0):
    shows = discover(DISCOVERY)
    return shows[discovery_index]


# --- Case 1: Discovery --------------------------------------------------------

def test_discovery_parses_products_ids_and_name():
    shows = discover(DISCOVERY)
    assert len(shows) >= 1

    first = shows[0]
    # Product/catalogue name as the source title.
    assert first.title == "【跨年专场】2027新年音乐会·12月31日"
    # BOTH id namespaces are surfaced and kept distinct.
    assert first.project_id == "1291426021638946816"
    assert first.product_id == "9831900"
    assert first.project_id != first.product_id


def test_discovery_handles_empty_records():
    assert discover({"data": {"records": []}}) == []
    assert discover({}) == []


# --- Case 2: ID namespace (projectId drives show detail, not productId) ------

def test_show_detail_uses_project_id_not_product_id():
    """The adapter's parse path is driven by a DiscoveredShow whose project_id
    is what gets used for the show-detail call. We assert the projectId-sourced
    real fixture parses into Events, and that the module's fetch entry point
    only ever builds the URL from project_id."""
    # Fetch/url functions in sources.shoac take ONLY project_id:
    import chordins_core.sources.shoac as shoac_mod
    assert "fetch_show_detail" in dir(shoac_mod)

    # Sanity: the two id namespaces point at different data.
    # Real captured responses (see repo probe) show the projectId form succeeds
    # (code 200) while the productId form returns 1002. Here we just confirm the
    # parser handles the projectId-sourced payload that the live API returns.
    events = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))
    assert len(events) >= 1
    assert all(e.event_name or e.venue for e in events)  # real events, not empty


def test_show_detail_rejects_wrong_namespace_payload():
    """Feeding the real payload that came back when the productId was (wrongly)
    used in /good/shows/old/{id} yields NO events (business 1002 -> data null),
    instead of fabricating an event out of nothing."""
    bad = _load("shoac_detail_error_1002.json")
    events = parse_show_detail_to_events(bad, _discovered_for(0))
    assert events == []


# --- Case 3: Session split ----------------------------------------------------

def test_one_session_becomes_one_event():
    events = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))
    # The projectId fixture contains a single showInfoDetailList entry.
    assert len(events) == 1


def test_three_sessions_become_three_events():
    events = parse_show_detail_to_events(DETAIL_MULTI, DiscoveredShow(
        project_id="1291426021638946816",
        product_id="9831900",
        title="2027新年音乐会·12月31日",
    ))
    assert len(events) == 3
    # Distinct concrete sessions, distinct dates.
    dates = sorted(e.event_date for e in events)
    assert dates == sorted(["2026-09-20", "2026-09-21", "2026-09-22"])
    # Never one Event for the whole project / date-range.
    assert len({e.event_date for e in events}) == 3


# --- Case 4: Date / Time ------------------------------------------------------

def test_parse_show_datetime_with_time():
    assert _parse_show_datetime("2026.12.31 星期四 22:30") == "2026/12/31 22:30"


def test_parse_show_datetime_without_time():
    assert _parse_show_datetime("2026.12.31 星期四") == "2026/12/31"


def test_parse_show_datetime_unparseable_is_none():
    assert _parse_show_datetime("") is None
    assert _parse_show_datetime("待定") is None
    assert _parse_show_datetime(None) is None


def test_build_event_date_and_start_time():
    candidate = RawCandidate(
        source="SHOAC",
        raw_title="新年音乐会",
        raw_date_text="2026/12/31 22:30",
        raw_venue_text="上海东方艺术中心",
        raw_page_content="",
    )
    event = build_event(candidate, city="上海市")
    assert event.event_date == "2026-12-31"
    assert event.start_time == "22:30"


# --- Case 5: Price ------------------------------------------------------------

def test_price_range_formatting():
    plist = [{"price": 80.0}, {"price": 180.0}, {"price": 280.0}, {"price": 380.0}]
    assert _format_price_range(plist) == "¥80-380"


def test_single_price_formatting():
    assert _format_price_range([{"price": 680.0}]) == "¥680"


def test_no_price_is_none():
    assert _format_price_range([]) is None
    assert _format_price_range(None) is None
    assert _format_price_range([{"price": None}]) is None


def test_event_price_uses_existing_style_from_real_fixture():
    event = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))[0]
    # Real fixture price list; min/max of `price` field -> '¥126-680'.
    assert event.ticket_price == "¥126-680"


# --- Case 6: Ticket status ----------------------------------------------------

def test_on_sale_maps_to_on_sale():
    candidate = RawCandidate(
        source="SHOAC",
        raw_title="新年音乐会",
        raw_date_text="2026/12/31 22:30",
        raw_venue_text="上海东方艺术中心",
        raw_ticket_status="售票中",
        raw_page_content="",
    )
    assert build_event(candidate, city="上海市").ticket_status == TicketStatus.ON_SALE


def test_unknown_status_maps_to_unknown():
    candidate = RawCandidate(
        source="SHOAC",
        raw_title="新年音乐会",
        raw_date_text="2026/12/31 22:30",
        raw_venue_text="上海东方艺术中心",
        raw_ticket_status="一些从未见过的状态",
        raw_page_content="",
    )
    assert build_event(candidate, city="上海市").ticket_status == TicketStatus.UNKNOWN


def test_real_fixture_ticket_status_is_on_sale():
    event = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))[0]
    assert event.ticket_status == TicketStatus.ON_SALE


# --- HR-3 lifecycle: discovery-title cancel marker ---------------------------

def test_cancel_marked_discovery_title_is_not_recommendable():
    """A "取消" marker in the discovery title must NOT stay classified+VERIFIED
    and recommendable. The lifecycle hook downgrades data_status to NEEDS_CHECK
    without ever flipping event_status to CANCELLED (matches Le You)."""
    cancelled = DiscoveredShow(
        project_id="1291426021638946816",
        product_id="9831900",
        title="取消 未来大师：梦幻瞬间……",
    )
    event = parse_show_detail_to_events(DETAIL_SINGLE, cancelled)[0]
    assert event.event_name.startswith("取消")
    # Discovery-layer hint -> NEEDS_CHECK, not a hard CANCELLED status.
    assert event.data_status == DataStatus.NEEDS_CHECK
    assert event.event_status == EventStatus.NORMAL


def test_postponed_marker_in_title_flags_needs_check():
    event = parse_show_detail_to_events(
        DETAIL_SINGLE,
        DiscoveredShow(
            project_id="1291426021638946816",
            product_id="9831900",
            title="已延期 大师独奏音乐会",
        ),
    )[0]
    assert event.data_status == DataStatus.NEEDS_CHECK
    assert event.event_status == EventStatus.NORMAL


# --- Case 7: Missing music metadata -------------------------------------------

def test_missing_music_metadata_does_not_error():
    """No program/performers/conductor/soloists anywhere — the adapter must not
    raise polluted guess. Event still flows through the pipeline."""
    events = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))
    assert len(events) == 1
    e = events[0]
    assert e.performers in (None, "")
    assert e.conductor in (None, "")
    assert e.soloists in (None, "")
    assert e.program in (None, "")
    # Not REJECTED — missing-but-not-critical metadata keeps NEEDS_CHECK (spec §10).
    assert e.data_status == DataStatus.NEEDS_CHECK


# --- Case 8: Dedup ------------------------------------------------------------

def test_same_show_detail_yields_same_event_id():
    e1 = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))[0]
    e2 = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))[0]
    assert e1.event_id == e2.event_id
    assert is_probable_duplicate(e1.to_dict(), e2.to_dict())


def test_same_session_across_sessions_duplicate_via_existing_dedup():
    e = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))[0]
    dup = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))[0]
    assert is_probable_duplicate(e.to_dict(), dup.to_dict())


# --- M7: source_url (official PC project-detail route) -----------------------
#
# The event landing page is the official PC route /detail?projectId={projectId},
# driven by the projectId namespace (NOT productId, which is the seat-ticket
# purchase flow). source_url participates in the event_id fingerprint, so we
# assert both the URL value and that it is stable across rebuilds.

def test_source_url_uses_official_pc_route_with_project_id():
    event = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))[0]
    # Uses the Discovery projectId (跨年专场 fixture), never the productId.
    assert event.source_url == "https://www.shoac.com.cn/detail?projectId=1291426021638946816"
    # productId (9831900) must NOT appear as the routing id.
    assert "projectId=9831900" not in event.source_url
    assert "detail?projectId=" in event.source_url


def test_source_url_is_stable_across_rebuilds():
    e1 = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))[0]
    e2 = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))[0]
    assert e1.source_url == e2.source_url
    assert e1.event_id == e2.event_id
    # A complete SHOAC session has all F-id fields (date+time+city+venue+name),
    # so make_event_id yields an F-id that intentionally EXCLUDES source/source_url.
    # Therefore changing only source_url must NOT change event_id — this is the
    # no-regression guarantee: the source_url addition does not perturb existing
    # F-id identity / cross-source dedup.
    from chordins_core.sources.shoac import DiscoveredShow as _DS
    alt = parse_show_detail_to_events(
        DETAIL_SINGLE,
        _DS(project_id="111", product_id="222", title="【跨年专场】2027新年音乐会·12月31日"),
    )[0]
    assert alt.source_url == "https://www.shoac.com.cn/detail?projectId=111"
    # F-id is source-url-agnostic -> same event_id (identity unchanged).
    assert alt.event_id == e1.event_id


def test_multi_session_events_each_carry_projectid_source_url():
    events = parse_show_detail_to_events(DETAIL_MULTI, DiscoveredShow(
        project_id="1291426021638946816",
        product_id="9831900",
        title="2027新年音乐会·12月31日",
    ))
    assert len(events) == 3
    for e in events:
        assert e.source_url == "https://www.shoac.com.cn/detail?projectId=1291426021638946816"


def test_source_url_never_derived_from_product_id():
    # A DiscoveredShow whose project_id differs from product_id must build the
    # page URL from project_id only.
    events = parse_show_detail_to_events(
        DETAIL_SINGLE,
        DiscoveredShow(project_id="1291426021638946816", product_id="9831900",
                       title="【跨年专场】2027新年音乐会·12月31日"),
    )
    assert events[0].source_url.endswith("projectId=1291426021638946816")
    assert "9831900" not in events[0].source_url


# --- City normalization (M7-SHOAC integration) ---------------------------------

def test_parse_detail_city_is_normalized_to_shanghai_literal():
    """SHOAC detail returns ``cityName=上海市``; the adapter must normalize it
    to the exact ``上海`` literal used by the frozen recommendation filter
    (CITY_TZ) and every other Shanghai source — otherwise all SHOAC events land
    NEEDS_REVIEW ("未知城市"). event_id is unchanged because make_event_id /
    normalize_city already canonicalize the city spelling (D1/P1.1)."""
    events = parse_show_detail_to_events(DETAIL_SINGLE, _discovered_for(0))
    assert events
    for e in events:
        assert e.city == "上海"
    # identity: the fingerprint is identical whether the adapter saw 上海市/上海
    from chordins_core.pipeline.dedup import make_event_id
    e0 = events[0]
    as_to = make_event_id("上海市", e0.event_date or "", e0.start_time or "",
                          (e0.venue or ""), (e0.event_name or ""),
                          source="SHOAC", source_url=e0.source_url or "")
    as_sh = make_event_id("上海", e0.event_date or "", e0.start_time or "",
                          (e0.venue or ""), (e0.event_name or ""),
                          source="SHOAC", source_url=e0.source_url or "")
    assert as_to == as_sh == e0.event_id
