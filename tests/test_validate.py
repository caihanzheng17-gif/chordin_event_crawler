from chordins_core.models.event import DataStatus, EventStatus, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.fixtures.synthetic_cases import MISSING_TIME_CANDIDATE, SOLD_OUT_CANDIDATE


def _candidate(d):
    return RawCandidate(
        source="NCPA",
        source_url="https://example.test",
        raw_title=d["raw_title"],
        raw_date_text=d["raw_date_text"],
        raw_venue_text=d["raw_venue_text"],
        raw_performer_text=d["raw_performer_text"],
        raw_program_text=d["raw_program_text"],
        raw_price_text=d.get("raw_price_text"),
        raw_ticket_status=d.get("raw_ticket_status"),
        raw_page_content="",
    )


def test_missing_time_forces_needs_check():
    # raw_date_text has no time component -> start_time stays None
    event = build_event(_candidate(MISSING_TIME_CANDIDATE), year_hint=2026)
    assert event.start_time is None
    assert event.data_status == DataStatus.NEEDS_CHECK


def test_real_ncpa_candidate_is_needs_check_not_verified():
    """Real NCPA pages don't carry start_time (robots-blocked ticket
    subdomain) -> even a fully-parsed real session must land in
    NEEDS_CHECK, never VERIFIED, until a fallback source fills the time."""
    candidate = RawCandidate(
        source="NCPA",
        source_url="https://www.chncpa.org/ycxm/202607/t20260710_291573.html",
        raw_title="安东尼奥·帕帕诺、刘晓禹与伦敦交响乐团演绎贝多芬与肖斯塔科维奇作品音乐会",
        raw_date_text="9月17日",
        raw_venue_text="国家大剧院",
        raw_performer_text="安东尼奥·帕帕诺 刘晓禹",
        raw_program_text="第三钢琴协奏曲 贝多芬 曲 第五交响曲 肖斯塔科维奇 曲",
        raw_page_content="",
    )
    event = build_event(candidate, year_hint=2026)
    assert event.data_status == DataStatus.NEEDS_CHECK
    assert event.start_time is None


def test_sold_out_ticket_does_not_close_the_event():
    event = build_event(_candidate(SOLD_OUT_CANDIDATE), year_hint=2026)
    assert event.ticket_status == TicketStatus.SOLD_OUT
    assert event.event_status == EventStatus.NORMAL


def test_invalid_date_does_not_become_verified():
    event = build_event(RawCandidate(
        source="test",
        raw_title="贝多芬交响曲",
        raw_date_text="2026/13/40 19:30",
        raw_venue_text="上海音乐厅",
        raw_page_content="",
    ), city="上海")
    assert event.event_date is None
    assert event.data_status == DataStatus.NEEDS_CHECK


def test_invalid_time_does_not_become_verified():
    event = build_event(RawCandidate(
        source="test",
        raw_title="贝多芬交响曲",
        raw_date_text="2026/09/16 25:61",
        raw_venue_text="上海音乐厅",
        raw_page_content="",
    ), city="上海")
    assert event.event_date == "2026-09-16"
    assert event.start_time is None
    assert event.data_status == DataStatus.NEEDS_CHECK
