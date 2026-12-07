"""V1.2 Source Trust & Provenance regression tests.

Pins the *honest provenance surface* of every adapter: the `source` slug is
always present and stable (the foundation of source-unified dedup), and
`source_url` is only ever a URL we are confident points at the event in the
source system. We deliberately must NOT fabricate per-event URLs for the
API-only adapters whose human-facing page pattern is not verified in-tree
(anticket / sso): for those we pin `source_url == ""` so the limitation is
explicit, tracked, and any unverified fabrication or any accidental regression
in either direction is caught here.

Beijing Music Hall was pinned empty for the same reason until M7 verified its
human-facing per-event page in-tree: the official frontend builds
``/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId={projectId}&eventId={eventId}``
from the two real discovery-payload fields, and the page resolves to a live
HTTP-200 SSR page — so BMH events now carry that real, derived URL instead of
an empty string (see the dedicated provenance test below).

Scope note: `SHOAC` (source_url="") already documents this in-code; it is
covered by the same contract here via the shared assertion helper.
"""
import json
import os

from chordins_core.sources.anticket import (
    discover,
    parse_detail,
    parse_program_metadata,
    parse_sessions,
    sessions_to_events,
)
from chordins_core.sources.beijing_music_hall import build_events as bmh_build_events
from chordins_core.sources.sso import build_events as sso_build_events

FIXTURES = os.path.join(os.path.dirname(__file__), "..", "chordins_core", "fixtures")


def _load(*parts):
    with open(os.path.join(FIXTURES, *parts), encoding="utf-8") as handle:
        return json.load(handle)


# --- helpers ----------------------------------------------------------------

def _assert_honest_provenance(events):
    """Every adapter must carry a stable `source`; source_url, when absent, is
    explicit (empty string) rather than a fabricated per-event URL."""
    assert events, "expected at least one event"
    for ev in events:
        assert ev.source, "source must be a stable non-empty slug"
        assert isinstance(ev.source_url, str), "source_url must be a str (or empty)"


# --- adapters with a verified per-event URL ---------------------------------

def test_ncpa_carries_verified_concert_hall_url():
    # NCPA calendar Discovery path carries the OFFICIAL ticketing column page
    # https://www.chncpa.org/ycgp_220/ (演出购票栏目页, verified HTTP 200) as its
    # source_url, NOT a per-event detail page. The per-event /ycxm/...html link
    # cannot be derived from any reachable source (M6 fix: the earlier
    # product_id-in-ycxm-slot URLs were HTTP 404 on every row), so the honest
    # provenance surface is the column page — see tests/test_ncpa_calendar.py.
    from datetime import date
    from chordins_core.sources.ncpa import calendar_to_events, parse_calendar
    raw = _load("ncpa", "calendar_2026_10.json")
    # parse_calendar expects the raw text; hand it back as a JSON-encoded string.
    import json as _json
    sessions = parse_calendar(_json.dumps(raw))
    events = calendar_to_events(sessions, today=date(2026, 9, 1))
    assert events
    for ev in events:
        assert ev.source == "NCPA"
        assert ev.source_url == "https://www.chncpa.org/ycgp_220/"


def test_music_hall_carries_verified_detail_url():
    from chordins_core.sources.shanghai_music_hall import build_events
    events = build_events(_load("music_hall", "detail_688.json"))
    _assert_honest_provenance(events)
    assert events[0].source == "上海音乐厅"
    assert events[0].source_url == "https://www.shanghaiconcerthall.com.cn/showDetails?id=688"


def test_leyou_carries_verified_v2_detail_url():
    from datetime import date
    from chordins_core.sources.leyou_shanghai import records_to_events
    rec = [r for r in _load("leyou_shanghai", "page_1.json")["data"]["records"]
           if r.get("translatorFile")][:1]
    # Reference date before the page_1 fixture's earliest record (2026-09-27):
    # the discover record is treated as future so provenance is asserted.
    events = records_to_events(rec, today=date(2026, 9, 15))
    _assert_honest_provenance(events)
    assert events[0].source == "meet-in-shanghai"
    assert events[0].source_url.startswith("https://www.meet-in-shanghai.net/cn/")


def test_beijing_tourism_carries_ledger_level_url():
    from datetime import date
    from chordins_core.sources.beijing_tourism import parse_xlsx, rows_to_events
    rows = parse_xlsx(open(
        os.path.join(FIXTURES, "beijing_tourism", "week_20260921-27.xlsx"), "rb").read(),
        "http://www.visitbeijing.com.cn/week")
    # Reference date before the ledger week start; matches test_beijing_tourism.
    events = rows_to_events(rows, today=date(2026, 9, 20))
    _assert_honest_provenance(events)
    # Provenance is the *ledger* (no per-row URL in the xlsx), not a per-event page.
    assert all(ev.source == "beijingtourism" for ev in events)
    assert all(ev.source_url == "http://www.visitbeijing.com.cn/week" for ev in events)


# --- API-only adapters: source_url is explicitly empty (not fabricated) -----

def test_anticket_source_url_is_explicitly_empty_not_fabricated():
    discovery = _load("anticket", "anticket_discovery.json")
    detail = _load("anticket", "anticket_detail.json")
    program = parse_detail(detail, discover(discovery)[0])
    events = sessions_to_events(
        program,
        parse_sessions(_load("anticket", "anticket_schedule.json")),
        parse_program_metadata(detail),
    )
    _assert_honest_provenance(events)
    assert all(ev.source == "anticket" for ev in events)
    # No verified human-facing page URL in-tree -> must stay empty, not invented.
    assert all(ev.source_url == "" for ev in events)


def test_sso_source_url_is_explicitly_empty_not_fabricated():
    events = sso_build_events(
        _load("sso", "detail_21756.json"),
        _load("sso", "price_21756.json"),
        _load("sso", "schedule_21756.json"),
    )
    _assert_honest_provenance(events)
    assert all(ev.source == "sso" for ev in events)
    assert all(ev.source_url == "" for ev in events)


def test_beijing_music_hall_source_url_is_real_derived_not_guessed():
    # M7 verified BMH's human-facing per-event page in-tree: the official
    # frontend builds /bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=..&eventId=..
    # from the two real discovery-payload fields, and that page is a live
    # HTTP-200 SSR detail page. So BMH events now carry that REAL derived URL
    # (never guessed from title/venue, never an empty fabrication hole).
    from datetime import date
    events = bmh_build_events(_load("beijing_music_hall", "list_2026_10.json"),
                              today=date(2026, 9, 1))
    _assert_honest_provenance(events)
    assert all(ev.source == "北京音乐厅" for ev in events)
    for ev in events:
        # Non-empty, canonical per-event detail template with BOTH real params.
        assert ev.source_url.startswith(
            "https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc")
        assert "&projectId=" in ev.source_url and "&eventId=" in ev.source_url
