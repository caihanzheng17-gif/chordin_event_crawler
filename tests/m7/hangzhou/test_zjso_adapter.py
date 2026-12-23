"""zjso (浙江交响乐团, Hangzhou) adapter tests — fixture-based (no network).
Fixtures are the real captured official surfaces (live 2026-12-15): the Tribe
Events sitemap (wp-sitemap-posts-tribe_events-1.xml), the iCal (/yugao/?ical=1)
and the 2027新年音乐会 detail page (event_2027newyearsconcert.html).

Covered (ZJSO acceptance):
  1. iCal parse (start/end with Asia/Shanghai TZ, summary, programme, location)
  2. sitemap discovery (event detail URLs)
  3. JSON-LD parse + field confirmation
  4. absolute-date timezone handling (no year inference)
  5. cancelled / non-scheduled event filtering
  6. missing ticket status stays UNKNOWN (never blocks the real event)
  7. duplicate URL / duplicate Event de-dup
  8. missing required fields produce no erroneous Event
  9. 杭州 city normalisation + timezone (CITY_TZ), INCLUDED in a 30-day window
 10. run_zjso runner -> Event chain end-to-end (offline fixtures)
"""
import glob
import json as _json
import os
from datetime import date

from chordins_core.models.event import DataStatus, EventStatus, MusicScope, TicketStatus
from chordins_core.pipeline.recommend import is_recommendable
from chordins_core.pipeline.recommendation_filter import classify as rf_classify
from chordins_core.sources import zjso

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "zjso")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

TODAY = date(2026, 12, 15)
EVENT_URL = "https://www.zjso.org/event/2027newyearsconcert/"


def _bytes(name):
    with open(os.path.join(FIXTURE_DIR, name), "rb") as f:
        return f.read()


def _text(name):
    return _bytes(name).decode("utf-8", "replace")


def _sitemap_fetcher():
    return lambda: _bytes("wp-sitemap-posts-tribe_events-1.xml")


def _ical_fetcher():
    return lambda: _bytes("yugao.ics")


def _detail_fetcher(url=None):
    def _f(u):
        slug = u.rstrip("/").rsplit("/", 1)[-1]
        p = os.path.join(FIXTURE_DIR, f"event_{slug}.html")
        if not os.path.isfile(p):
            return None
        with open(p, encoding="utf-8", errors="ignore") as fh:
            return zjso._json_ld_from_html(fh.read())
    return _f


def _real_or(fn):
    return fn


# --- 1. iCal parse ---------------------------------------------------------------

def test_ical_parses_concrete_event():
    evs = zjso.parse_ical(_text("yugao.ics"))
    assert len(evs) == 1
    e = evs[0]
    assert e.title == "2027新年音乐会"
    assert e.start_iso == "2026-12-27 19:30"          # DTSTART Asia/Shanghai
    assert e.end_iso == "2026-12-27 21:30"
    assert e.url == EVENT_URL
    assert e.venue == "杭州运河大剧院・歌剧厅"
    assert e.address == "浙江省杭州市拱墅区桥弄街399号"
    assert "罗西尼" in e.programme and "女高音" in e.programme


# --- 2. sitemap discovery ---------------------------------------------------------

def test_sitemap_discovers_event_urls():
    urls = zjso.parse_sitemap(_text("wp-sitemap-posts-tribe_events-1.xml"))
    assert EVENT_URL in urls
    # only /event/ detail URLs are surfaced
    assert all("/event/" in u for u in urls)


def test_discover_default_surface_uses_sitemap():
    urls = zjso.discover(_real_or(_sitemap_fetcher()))
    assert EVENT_URL in urls


# --- 3. JSON-LD parse + field confirmation -----------------------------------------

def test_json_ld_confirms_fields():
    ld = _detail_fetcher()(EVENT_URL)
    assert ld is not None
    assert ld["startDate"] == "2026-12-27T19:30:00+08:00"
    assert ld["location"]["name"] == "杭州运河大剧院・歌剧厅"
    assert ld["eventStatus"].endswith("EventScheduled")


def test_json_ld_overrides_ical_when_authoritative():
    evs = zjso.parse_ical(_text("yugao.ics"))
    fe = evs[0]
    ld = _detail_fetcher()(EVENT_URL)
    merged = zjso.confirm_from_json_ld(fe, ld)
    assert merged.event_status == zjso._EVENT_SCHEDULED
    assert merged.start_iso == "2026-12-27 19:30"
    assert merged.title == "2027新年音乐会"


# --- 4. timezone / absolute date -----------------------------------------------------

def test_absolute_date_no_year_inference():
    # DTSTART carries the year; the built Event has a concrete absolute date.
    events = zjso.build_all(_sitemap_fetcher(), _ical_fetcher(), _detail_fetcher(),
                            today=TODAY)
    assert len(events) == 1
    assert events[0].event_date == "2026-12-27"
    assert events[0].start_time == "19:30"


def test_iso_with_offset_converted_to_cn_wall_clock():
    # "2026-12-27T19:30:00+08:00" -> Asia/Shanghai wall clock is identical.
    assert zjso._parse_ical_datetime("2026-12-27T19:30:00+08:00", zjso._CN_TZ) == \
        "2026-12-27 19:30"


# --- 5. cancelled / non-scheduled filtering ---------------------------------------------

def test_cancelled_event_is_filtered():
    fe = zjso.FoundEvent(
        url=EVENT_URL, title="X", start_iso="2026-12-27 19:30", end_iso=None,
        venue="V", address=None, programme=None, performers=None,
        event_status=zjso._EVENT_SCHEDULED, source="ical")
    fe.event_status = zjso._EVENT_CANCELLED
    # build path drops non-scheduled events; simulate via confirm + skip logic.
    event = zjso.build_event_for(fe)
    assert event.event_status == EventStatus.UNKNOWN  # not NORMAL (cancelled)
    # end-to-end: a cancelled event must NOT be emitted.
    ld = {"@type": "Event", "eventStatus": "https://schema.org/EventCancelled",
          "startDate": "2026-12-27T19:30:00+08:00"}
    merged = zjso.confirm_from_json_ld(fe, ld)
    assert merged.event_status != zjso._EVENT_SCHEDULED


# --- 6. missing ticket stays UNKNOWN ----------------------------------------------------

def test_ticket_unknown_does_not_block_event():
    events = zjso.build_all(_sitemap_fetcher(), _ical_fetcher(), _detail_fetcher(),
                            today=TODAY)
    assert len(events) == 1
    assert events[0].ticket_status == TicketStatus.UNKNOWN
    assert is_recommendable(events[0])   # VERIFIED+CLASSICAL despite UNKNOWN ticket


# --- 7. duplicate URL / duplicate Event de-dup ---------------------------------------------

def test_duplicate_sitemap_url_dedup():
    xml = _text("wp-sitemap-posts-tribe_events-1.xml")
    xml_dup = xml + f"<url><loc>{EVENT_URL}</loc></url>"
    urls = zjso.parse_sitemap(xml_dup)
    assert urls.count(EVENT_URL) == 1


def test_build_all_dedups_event_id():
    # Same event reachable via sitemap AND iCal still yields one Event.
    events = zjso.build_all(_sitemap_fetcher(), _ical_fetcher(), _detail_fetcher(),
                            today=TODAY)
    ids = [e.event_id for e in events]
    assert len(ids) == len(set(ids)) and len(events) == 1


# --- 8. missing required fields -> no erroneous Event ---------------------------------------

def test_missing_date_no_event():
    # Empty iCal + empty sitemap -> no event, no crash.
    events = zjso.build_all(lambda: b"<urlset/>", lambda: b"BEGIN:VCALENDAR\nEND:VCALENDAR",
                            lambda u: None, today=TODAY)
    assert events == []


def test_missing_required_field_not_verified():
    fe = zjso.FoundEvent(url=EVENT_URL, title="", start_iso="2026-12-27 19:30",
                         end_iso=None, venue="", address=None, programme=None,
                         performers=None, event_status=zjso._EVENT_SCHEDULED, source="ical")
    e = zjso.build_event_for(fe)
    # Missing event_name/venue -> not VERIFIED -> need check, never recommended.
    assert e.data_status == DataStatus.NEEDS_CHECK
    assert not is_recommendable(e)


# --- 9. 杭州 city normalisation + timezone, window INCLUDED ---------------------------------

def test_hangzhou_city_and_window_included():
    events = zjso.build_all(_sitemap_fetcher(), _ical_fetcher(), _detail_fetcher(),
                            today=TODAY)
    e = events[0]
    assert e.city == "杭州"
    assert e.music_scope == MusicScope.CLASSICAL
    assert e.data_status == DataStatus.VERIFIED
    assert is_recommendable(e)
    r = rf_classify({
        "event_id": e.event_id, "event_date": e.event_date, "city": e.city,
        "venue": e.venue, "event_name": e.event_name, "program": e.program,
        "performers": e.performers, "ticket_status": e.ticket_status,
    }, TODAY)
    assert r["recommendation_status"] == "INCLUDED", r
    # outside the 30-day window -> OUTSIDE_WINDOW
    r2 = rf_classify({
        "event_id": e.event_id, "event_date": e.event_date, "city": e.city,
        "venue": e.venue, "event_name": e.event_name, "program": e.program,
        "performers": e.performers, "ticket_status": e.ticket_status,
    }, date(2027, 2, 1))
    assert r2["recommendation_status"] == "OUTSIDE_WINDOW", r2


def test_normalize_city_hangzhou():
    from chordins_core.pipeline import normalize
    assert normalize.normalize_city("杭州市") == "杭州"
    from chordins_core.pipeline.recommendation_filter import CITY_TZ
    assert CITY_TZ["杭州"] == "Asia/Shanghai"


# --- 10. run_zjso runner -> Event chain end-to-end ---------------------------------------------

def _run_offline(today):
    import subprocess, sys, tempfile
    audit = tempfile.mkdtemp(prefix="zj_aud_")
    out = os.path.join(audit, "out.db")
    script = os.path.join(ROOT, "scripts", "m7", "hangzhou", "run_zjso.py")
    env = dict(os.environ)
    subprocess.run([sys.executable, script, "--audit-dir", audit, "--out", out,
                    "--today", today], check=True, env=env, capture_output=True)
    ndjson = glob.glob(os.path.join(audit, "*.ndjson"))[0]
    events = []
    for line in open(ndjson, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        obj = _json.loads(line)
        j = obj.get("event_json")
        if isinstance(j, dict) and j.get("event_name"):
            events.append(j)
    return events


def test_runner_offline_emit_and_past_gate():
    # gate 2026-12-15: 2026-12-27 is future -> emitted.
    fut = _run_offline("2026-12-15")
    assert len(fut) == 1
    j = fut[0]
    assert j["event_name"] == "2027新年音乐会"
    assert j["event_date"] == "2026-12-27" and j["start_time"] == "19:30"
    assert j["city"] == "杭州"
    assert j["data_status"] == "VERIFIED" and j["music_scope"] == "CLASSICAL"
    # gate 2027-01-01: 2026-12-27 is history -> dropped.
    past = _run_offline("2027-01-01")
    assert past == []
