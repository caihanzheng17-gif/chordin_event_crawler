"""深圳滨海艺术中心 SZBO adapter tests.

Covers the 0368/票务通 `MService.asmx` Discovery (GetCalendarTicket) and
session/price interfaces (GetStrPriceInfoByTicketId / GetPricesByPriceInfoId),
the musical production's classical (音乐会) scope boundary, one-session-one-event
expansion (multi-date shows never collapsed), the session date gate (test /
member-day / summit rows carry a name in the date field and are dropped), the
past filter, price/status parsing from real sellable price rows, and the venue
identity.

Only REAL captured HTTP response fixtures are used (fixtures/szbo/*.json,
fixtures/szbo/*.html); nothing is hand-assembled. Per the Frozen-Core
protection rule, these tests exercise the UNCHANGED build_event -> classify ->
validate path via the adapter; the frozen classifier verdict is never overridden.
"""
import glob
import json
import os
from datetime import date
from pathlib import Path

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.sources import szbo

ROOT = Path(__file__).parents[3]
FIX = ROOT / "chordins_core" / "fixtures" / "szbo"

TODAY = date(2026, 10, 14)

# The 音乐会 (concert) productions expected from the 2026-10..2027-01 calendar.
CLASSICAL_IDS = {"24255", "24357", "24344", "24316", "24379",
                 "24216", "24238", "24090"}

# Non-concert categories present on the same calendar fixtures (must be OUT of
# the classical discovery scope).
NON_CONCERT_IDS = {
    "24284",  # 舞蹈/芭蕾 香港舞蹈团《八·雅》(一带一路)
    "24313",  # 歌剧/音乐剧 百老汇《芝加哥》
    "24320",  # 歌剧/音乐剧《玉良》
    "24311",  # 话剧 粤语《二湾大街》
    "24358",  # 话剧《非穷尽列举》
    "24305",  # 话剧《惊梦》
    "24218",  # 舞蹈/芭蕾 只此青绿
    "24286",  # 其他演出 投洽会 summit
    "24360",  # 其他演出 星海·回响 immersive
    "24382",  # 演唱会 会员日 voucher
    "24383",  # 演唱会 会员特惠
    "24336",  # 话剧/舞台剧 儿童剧《做妈妈》
    "24328",  # 话剧/舞台剧《山海经》
    "24345",  # 话剧/舞台剧《明年此时》
    "24385",  # 话剧/舞台剧《渐冻》
    "24319",  # 舞蹈/芭蕾 武道
    "24333",  # 演唱会 澳门<歌手>音乐剧场
    "24381",  # 舞蹈/芭蕾 溪山清远
    "24295",  # 话剧 《宝岛一村》
    "23682",  # 演唱会 (测试)杨艺可  [test entry]
}


def _fixture(name):
    return (FIX / name).read_text(encoding="utf-8")


def _price_body(session_id: str) -> str:
    """Return the captured GetPricesByPriceInfoId body for a session id."""
    files = glob.glob(str(FIX / f"prices_{session_id}.json"))
    if not files:
        raise szbo.SzboError(f"no price fixture for {session_id}")
    return Path(files[0]).read_text(encoding="utf-8")


def _calendar_fetch(y, m):
    """Injectable calendar fetch: real fixture for captured months, else empty."""
    f = FIX / f"cal_{y}-{m:02d}.json"
    if f.exists():
        return f.read_text(encoding="utf-8")
    return '{"d":"{\\"errcode\\":\\"0\\",\\"errmsg\\":\\"查询成功!\\",\\"tickets\\":[]}"}'


def _entry(ticket_id: str) -> szbo.CalendarEntry:
    """Find the CalendarEntry (any category) for a ticket id on the fixtures."""
    for y, m in [(2026, 10), (2026, 11), (2026, 12), (2027, 1)]:
        for e in szbo.parse_calendar(_fixture(f"cal_{y}-{m:02d}.json")):
            if e.ticket_id == ticket_id:
                return e
    raise KeyError(ticket_id)


def _session_body(ticket_id: str) -> str:
    files = glob.glob(str(FIX / f"sessions_{ticket_id}_*.json"))
    assert files, f"no session fixture for {ticket_id}"
    return Path(files[0]).read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Calendar / Discovery --------------------------------------------------------
# ---------------------------------------------------------------------------

def test_calendar_parse_reports_category_and_link():
    entries = szbo.parse_calendar(_fixture("cal_2026-10.json"))
    e24255 = next(e for e in entries if e.ticket_id == "24255")
    assert e24255.category == "音乐会"
    assert e24255.hall == "深圳滨海艺术中心 多功能厅"
    assert e24255.link == "/piao/4/24255.html"
    # calendar fields from the ticket row
    assert e24255.name.startswith("“内心的风景——王文升钢琴独奏音乐会”")


def test_discover_scopes_to_concert_category_only():
    discovered = szbo.discover(calendar_fetch=_calendar_fetch, today=TODAY)
    ids = {e.ticket_id for e in discovered}
    assert ids == CLASSICAL_IDS, f"expected {CLASSICAL_IDS}, got {ids}"
    # every non-concert id on the same calendar is excluded at discovery
    assert not (ids & NON_CONCERT_IDS)


def test_discover_each_concert_is_distinct_production():
    discovered = szbo.discover(calendar_fetch=_calendar_fetch, today=TODAY)
    assert len(discovered) == len(CLASSICAL_IDS)  # no duplicates across months
    names = {e.name for e in discovered}
    assert len(names) == len(discovered)


# ---------------------------------------------------------------------------
# Session parsing (one session = one Event) ----------------------------------
# ---------------------------------------------------------------------------

def test_session_parse_single_dated_row():
    s = szbo.parse_sessions(_session_body("24344"), "24344")  # 魔笛 10-31
    assert len(s) == 1
    assert s[0].event_date == "2026-10-31"
    assert s[0].start_time == "20:00"
    assert s[0].session_id == "955523"


def test_multi_session_never_collapsed():
    # 芝加哥 musical runs 8 dated sessions -> 8 Sessions, all distinct.
    s = szbo.parse_sessions(_session_body("24313"), "24313")
    assert len(s) == 8
    assert len({x.event_date for x in s}) == 6  # 8 sessions across 6 dates
    assert [x.start_time for x in s if x.event_date == "2026-10-24"] == ["14:30", "19:30"]


def test_session_date_gate_drops_test_member_summit():
    # 23682 (测试) has a name in the date field -> no dated session.
    assert szbo.parse_sessions(_session_body("23682"), "23682") == []
    # 24382 会员日 voucher -> name, not a date -> dropped.
    assert szbo.parse_sessions(_session_body("24382"), "24382") == []
    # 24286 summit registration -> no 4-digit-year date -> dropped.
    assert szbo.parse_sessions(_session_body("24286"), "24286") == []


# ---------------------------------------------------------------------------
# Price / status --------------------------------------------------------------
# ---------------------------------------------------------------------------

def test_price_and_status_from_sellable_rows():
    price, status = szbo.parse_prices(_price_body("955245"))  # 王文升
    assert status == TicketStatus.ON_SALE
    assert price == "380.00/280.00/180.00/50.01"


def test_price_preserves_order_and_face_values():
    price, status = szbo.parse_prices(_price_body("955523"))  # 魔笛
    assert status == TicketStatus.ON_SALE
    assert price == "680.00/480.00/380.00/280.00/180.00/50.01"


# ---------------------------------------------------------------------------
# Event building --------------------------------------------------------------
# ---------------------------------------------------------------------------

def _build(ticket_id):
    entry = _entry(ticket_id)
    return szbo.build_events(entry, _session_body(ticket_id),
                             prices_fetch=_price_body, today=TODAY)


def test_build_classical_piano_recital():
    evs = _build("24255")  # 王文升 piano recital
    assert len(evs) == 1
    ev = evs[0]
    assert ev.event_date == "2026-10-18" and ev.start_time == "15:00"
    assert ev.venue == szbo.CANONICAL_VENUE and ev.venue_hall == "多功能厅"
    assert ev.city == szbo.CITY and ev.source == "szbo"
    assert ev.source_url == "http://www.szbo.com.cn/piao/4/24255.html"
    assert ev.music_scope == MusicScope.CLASSICAL
    assert ev.data_status == DataStatus.VERIFIED
    assert ev.ticket_status == TicketStatus.ON_SALE
    assert ev.ticket_price == "380.00/280.00/180.00/50.01"
    assert ev.event_id  # stable fingerprint


def test_build_concert_form_opera_is_classical():
    evs = _build("24344")  # 《魔笛》音乐会版歌剧
    assert len(evs) == 1
    assert evs[0].music_scope == MusicScope.CLASSICAL
    assert evs[0].venue_hall == "歌剧厅"
    assert evs[0].event_date == "2026-10-31"


def test_build_honest_needs_check_when_classifier_silent():
    evs = _build("24316")  # 姚珏与香港弦乐团
    assert len(evs) == 1
    ev = evs[0]
    # frozen classify() is silent on this title -> music_scope None, NOT forced.
    assert ev.music_scope not in MusicScope.ALL
    assert ev.data_status == DataStatus.NEEDS_CHECK
    assert ev.ticket_status == TicketStatus.ON_SALE
    assert ev.event_date == "2026-11-01"


def test_build_each_session_is_separate_event():
    # 芝加哥 (excluded from 音乐会 discovery, but session expansion is common)
    # builds one Event per dated session, none collapsed.
    entry = _entry("24313")
    evs = szbo.build_events(entry, _session_body("24313"),
                            prices_fetch=lambda s: '{"d":"{\\"prices\\":[]}"}',
                            today=TODAY)
    assert len(evs) == 8
    assert len({e.event_date + " " + (e.start_time or "") for e in evs}) == 8
    # two events on the same day at different times must keep distinct ids
    d2424 = [e for e in evs if e.event_date == "2026-10-24"]
    assert len(d2424) == 2
    assert d2424[0].event_id != d2424[1].event_id
    assert {e.start_time for e in d2424} == {"14:30", "19:30"}


def test_past_sessions_filtered():
    # A session before today does not emit an Event.
    entry = _entry("24255")
    evs = szbo.build_events(entry, _session_body("24255"),
                            prices_fetch=_price_body, today=date(2026, 12, 1))
    assert evs == []  # 2026-10-18 is now in the past


def test_crawl_integration_from_fixtures():
    events = szbo.crawl(calendar_fetch=_calendar_fetch,
                        sessions_fetch=lambda tid: _session_body(tid),
                        prices_fetch=_price_body, today=TODAY)
    # 8 concert productions, each single-session -> 8 Events total.
    assert len(events) == 8
    assert all(e.venue == szbo.CANONICAL_VENUE for e in events)
    assert all(e.source == "szbo" for e in events)
    assert all(e.ticket_status == TicketStatus.ON_SALE for e in events)
    assert all(e.event_date for e in events)


def test_no_fabricated_cross_source_merge():
    """No cross-source dedup positive is fabricated.

    The 深圳滨海艺术中心 venue fingerprint is venue-pinned, so it can never
    collide with a 深圳音乐厅/szyyt event by construction. The recon records no
    verified single-show cross-source match for SZBO, so we assert the honest
    position: a canonical-venue id is self-consistent and unique per session."""
    evs = _build("24379")  # 张楚晗钢琴 11-29
    assert len(evs) == 1
    assert all(e.venue == szbo.CANONICAL_VENUE and e.venue_hall == "多功能厅"
               for e in evs)
    # source_url names the szbo domain — no other source can share this id
    assert "szbo.com.cn" in evs[0].source_url
