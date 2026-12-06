"""
Event Build boundary regression tests (task asset expansion).

Documents build_event (candidate -> Event) current behavior for:
- city handling (explicit vs the "北京" default trap)
- venue/venue_hall splitting (NCPA-specific hall list applied generically)
- ticket price pass-through (raw string, never parsed/numeric) §9
- ticket status CN-token -> enum mapping

These are observations, not fixes in scope.
"""
from chordins_core.models.event import DataStatus, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event


def _be(raw_title="贝多芬第五交响曲", raw_date_text="2026/09/16 19:30",
        raw_venue_text="上海音乐厅", raw_performer_text=None,
        raw_program_text="贝多芬第五交响曲", raw_price_text="¥100-380",
        raw_ticket_status="在售", city="上海"):
    return build_event(RawCandidate(
        source="TEST", source_url="https://example.test",
        raw_title=raw_title, raw_date_text=raw_date_text,
        raw_venue_text=raw_venue_text, raw_performer_text=raw_performer_text,
        raw_program_text=raw_program_text, raw_price_text=raw_price_text,
        raw_ticket_status=raw_ticket_status, raw_page_content="",
    ), city=city)


# --- City --------------------------------------------------------------------

def test_explicit_city_shanghai():
    assert _be(city="上海").city == "上海"


def test_explicit_city_beijing():
    assert _be(city="北京").city == "北京"


def test_omitted_city_is_none_and_needs_check():
    # Risk #5 (fixed): an omitted city no longer silently becomes 北京.
    # It stays None and the event lands in NEEDS_CHECK rather than VERIFIED.
    ev = build_event(RawCandidate(
        source="TEST", source_url="https://example.test",
        raw_title="贝多芬第五交响曲", raw_date_text="2026/09/16 19:30",
        raw_venue_text="上海音乐厅", raw_program_text="贝多芬第五交响曲",
        raw_page_content="",
    ))  # city omitted
    assert ev.city is None
    assert ev.data_status == DataStatus.NEEDS_CHECK


def test_city_does_not_come_from_venue_text():
    # Venue text "上海音乐厅" does not feed city; city is a build_event param.
    ev = _be(city="北京")
    assert ev.city == "北京"
    assert ev.venue == "上海音乐厅"


# --- venue / venue_hall ------------------------------------------------------

def test_ncpa_venue_with_hall_splits():
    ev = _be(raw_venue_text="国家大剧院音乐厅", city="北京")
    assert ev.venue == "国家大剧院"
    assert ev.venue_hall == "音乐厅"


def test_known_hall_suffix_splits_any_venue():
    # "音乐厅" is in KNOWN_NCPA_HALLS and is applied generically, so a
    # non-NCPA venue whose name ends in "音乐厅" is split too.
    ev = _be(raw_venue_text="上海交响乐团音乐厅", city="上海")
    assert ev.venue == "上海交响乐团"
    assert ev.venue_hall == "音乐厅"


def test_shanghai_music_hall_kept_whole():
    # Risk M1 (fixed): "上海音乐厅" is a known Shanghai canonical venue and is
    # now kept whole (not cut into venue="上海" + hall="音乐厅" by the NCPA
    # generic splitter).
    ev = _be(raw_venue_text="上海音乐厅", city="上海")
    assert ev.venue == "上海音乐厅"
    assert ev.venue_hall is None


def test_dongfang_art_center_canonicalized():
    # "东方艺术中心" maps to the canonical Shanghai form "上海东方艺术中心".
    ev = _be(raw_venue_text="东方艺术中心", city="上海")
    assert ev.venue == "上海东方艺术中心"
    assert ev.venue_hall is None


# --- ticket price (string pass-through, §9) ----------------------------------

def test_single_range_price_passthrough():
    assert _be(raw_price_text="¥100-380").ticket_price == "¥100-380"


def test_multi_tier_price_passthrough_unchanged():
    # No numeric parsing/normalization — raw text is kept verbatim.
    assert _be(raw_price_text="¥180 / ¥280 双人套票").ticket_price == "¥180 / ¥280 双人套票"


def test_no_price_is_none():
    assert _be(raw_price_text=None).ticket_price is None


# --- ticket status mapping ----------------------------------------------------

def test_on_sale_tokens():
    for token in ["在售", "售票中"]:
        assert _be(raw_ticket_status=token).ticket_status == TicketStatus.ON_SALE


def test_not_on_sale():
    assert _be(raw_ticket_status="未开售").ticket_status == TicketStatus.NOT_ON_SALE


def test_sold_out():
    assert _be(raw_ticket_status="已售罄").ticket_status == TicketStatus.SOLD_OUT


def test_free_reservation():
    assert _be(raw_ticket_status="免费预约").ticket_status == TicketStatus.FREE_RESERVATION


def test_closed_tokens():
    for token in ["已关闭", "已结束"]:
        assert _be(raw_ticket_status=token).ticket_status == TicketStatus.CLOSED


def test_unknown_token_maps_to_unknown():
    assert _be(raw_ticket_status="随便写的状态").ticket_status == TicketStatus.UNKNOWN


def test_none_token_maps_to_unknown():
    assert _be(raw_ticket_status=None).ticket_status == TicketStatus.UNKNOWN
