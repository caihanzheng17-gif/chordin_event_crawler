"""
tjyy8 (天津演艺网) adapter tests — fixture-based (no network). Fixtures are the
real captured server-rendered HTML (live 2026-12-09): list_type7_page1/2 + two
detail pages (10767 全套勃拉姆斯交响曲, 10791 一笛一世界).

Covered (R1-E acceptance):
  1. list pagination + discovery dedup (id/name/venue/hui+yuan price)
  2. detail parse: name, price, ticket status, sessions (id/place/datetime)
  3. date + wall-clock start_time built into the Event
  4. venue/hall split via frozen split_venue (天津大剧院 -> 音乐厅)
  5. ticket price taken from detail "剧目票价" (no fabricated tiers)
  6. ticket status: only observed "正在售票" -> ON_SALE; unknown -> UNKNOWN
  7. source_url = real /show/detail/{id}
  8. past-date gate in the RUNNER drops history (verified via run_tjyy8 logic)
  9. city 天津 accepted (R1-E CITY_TZ) + event_id stable bijection
 10. frozen classifier authoritative: classical (勃拉姆斯) -> CLASSICAL, non-
     classical (一笛一世界) -> None, never forced CLASSICAL by the adapter
 11. empty list / page-structure change / missing fields handled gracefully
"""
import os
import subprocess
import sys
from datetime import date

from chordins_core.models.event import DataStatus, MusicScope, TicketStatus
from chordins_core.pipeline.recommend import is_recommendable
from chordins_core.pipeline.recommendation_filter import classify as rf_classify
from chordins_core.sources import tjyy8

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "tjyy8")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

TODAY = date(2026, 12, 9)          # fixtures are dated 2026-12-11 (in-window)


def _list_html(page):
    name = f"list_type7_page{page}.html"
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as f:
        return f.read().encode("utf-8")


def _detail_html(pid):
    with open(os.path.join(FIXTURE_DIR, f"detail_{pid}.html"), encoding="utf-8") as f:
        return f.read().encode("utf-8")


def _list_fetcher(page):
    if page in (1, 2):
        return _list_html(page)
    return b"<html></html>"


def _detail_fetcher(pid):
    p = os.path.join(FIXTURE_DIR, f"detail_{pid}.html")
    if not os.path.isfile(p):
        raise tjyy8.TJYY8Error(f"no fixture for detail {pid}")
    return _detail_html(pid)


# --- 1. list pagination + discovery dedup -----------------------------------

def test_discover_paginates_and_dedups():
    entries = tjyy8.discover(_list_fetcher, today=TODAY)
    # 2 pages, ~36 unique projects (18 + 18 - overlaps)
    assert len(entries) >= 30
    ids = [e.id for e in entries]
    assert len(set(ids)) == len(ids)          # dedup by id
    e0 = entries[0]
    assert e0.id and e0.name and e0.place
    # first entry: 全套勃拉姆斯交响曲 / 天津大剧院音乐厅 / hui=70 / yuan=180
    b = next(e for e in entries if e.id == "10767")
    assert "勃拉姆斯" in b.name
    assert b.place == "天津大剧院音乐厅"
    assert b.hui_price == "70"
    assert b.yuan_price == "180"


def test_discover_stops_on_empty_page():
    # page 3 / beyond -> empty -> loop stops (no infinite pagination)
    entries = tjyy8.discover(_list_fetcher, today=TODAY)
    assert len(entries) < 50


# --- 2/3/4. detail parse: name/price/ticket/sessions/date/venue ---------------

def test_parse_detail_10767():
    d = tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767")
    assert d.name == "全套勃拉姆斯交响曲 一"
    assert d.ticket_status == "正在售票"
    assert d.price_text == "180"
    assert d.performers_text and "指挥" in d.performers_text
    assert len(d.sessions) == 1
    s = d.sessions[0]
    assert s.date_text == "2026-12-11 19:30"
    assert s.place == "天津大剧院音乐厅"
    assert s.session_id == "96217"


def test_parse_detail_10791_non_classical():
    d = tjyy8.parse_detail(_detail_html("10791").decode("utf-8"), "10791")
    assert d.name == "一笛一世界（班苏里笛）"
    assert len(d.sessions) == 1
    assert d.sessions[0].date_text == "2026-12-11 19:30"


def test_build_event_has_date_start_time_venue():
    d = tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767")
    e = tjyy8.build_session_event(d, d.sessions[0])
    assert e.event_date == "2026-12-11"
    assert e.start_time == "19:30"
    assert e.city == "天津"
    assert e.venue == "天津大剧院"
    assert e.venue_hall == "音乐厅"           # frozen split_venue
    assert e.source == "tjyy8"
    assert e.source_url == "https://www.tjyy8.com/show/detail/10767"


# --- 5/6. price + ticket status ----------------------------------------------

def test_ticket_price_from_detail_no_fabricated_tiers():
    e = tjyy8.build_session_event(
        tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767"),
        tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767").sessions[0])
    assert e.ticket_price == "180"


def test_ticket_status_observed_on_sale():
    e = tjyy8.build_session_event(
        tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767"),
        tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767").sessions[0])
    assert e.ticket_status == TicketStatus.ON_SALE   # 正在售票 -> ON_SALE


def test_unknown_ticket_status_remains_unknown():
    # A detail with an unrecognised ticket token must NOT be fabricated.
    d = tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767")
    d.ticket_status = "售罄前请现场咨询"   # not observed -> UNKNOWN
    e = tjyy8.build_session_event(d, d.sessions[0])
    assert e.ticket_status == TicketStatus.UNKNOWN


def test_mapped_token_helper():
    assert tjyy8._map_ticket_status("正在售票") == "售票中"
    assert tjyy8._map_ticket_status("未知状态") is None


# --- 7/9. source_url + city + event_id stability -----------------------------

def test_event_id_stable_bijection():
    a = tjyy8.build_session_event(
        tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767"),
        tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767").sessions[0])
    b = tjyy8.build_session_event(
        tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767"),
        tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767").sessions[0])
    assert a.event_id == b.event_id


def test_tianjin_city_recommendable_gate():
    """With R1-E CITY_TZ extended, a filled (VERIFIED+CLASSICAL) 天津 row is
    INCLUDED — proving only the classifier/scope, not an unknown city, gates it."""
    d = tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767")
    e = tjyy8.build_session_event(d, d.sessions[0])
    assert e.music_scope == MusicScope.CLASSICAL
    assert e.data_status == DataStatus.VERIFIED
    assert e.city == "天津"
    assert is_recommendable(e), "VERIFIED+CLASSICAL 天津 in-window should be recommendable"
    r = rf_classify({
        "event_id": e.event_id, "event_date": e.event_date, "city": e.city,
        "venue": e.venue, "event_name": e.event_name, "program": e.program,
        "performers": e.performers, "ticket_status": e.ticket_status,
    }, date(2026, 12, 9))
    assert r["recommendation_status"] == "INCLUDED", r


# --- 10. classifier authoritative (never forced CLASSICAL) -------------------

def test_classical_detected_via_frozen_classifier():
    d = tjyy8.parse_detail(_detail_html("10767").decode("utf-8"), "10767")
    e = tjyy8.build_session_event(d, d.sessions[0])
    assert e.music_scope == MusicScope.CLASSICAL   # 勃拉姆斯/交响曲 signal


def test_non_classical_not_forced_classical():
    d = tjyy8.parse_detail(_detail_html("10791").decode("utf-8"), "10791")
    e = tjyy8.build_session_event(d, d.sessions[0])
    # 一笛一世界（班苏里笛） has no classical signal -> None -> NEEDS_CHECK
    assert e.music_scope is None, e.music_scope
    assert e.data_status == DataStatus.NEEDS_CHECK
    assert not is_recommendable(e)


# --- 11. empty list / page-structure change / missing fields -----------------

def test_empty_list_page_yields_no_discovery():
    entries = tjyy8.discover(lambda page: b"<html></html>", today=TODAY)
    assert entries == []


def test_page_structure_change_yields_no_crash():
    # A page with no <a href="/show/detail/"> blocks -> zero entries, no crash.
    entries = tjyy8.discover(lambda page: b"<html><body>kaput</body></html>",
                             today=TODAY)
    assert entries == []


def test_missing_sessions_in_detail():
    d = tjyy8.parse_detail("<html>only title</html>", "9999")
    assert d.sessions == []
    # build_all_from_fetcher skips projects with no sessions (graceful).
    events = tjyy8.build_all_from_fetcher(lambda p: b"", lambda pid: b"no sessions",
                                          today=TODAY)
    assert events == []


def test_offline_end_to_end_two_known_details():
    events = tjyy8.build_all_from_fetcher(_list_fetcher, _detail_fetcher, today=TODAY)
    # Only the two captured detail pages resolve; other list ids are skipped.
    assert len(events) == 2
    by_name = {e.event_name: e for e in events}
    assert "全套勃拉姆斯交响曲" in "".join(by_name)
    assert all(e.city == "天津" for e in events)


# --- 8. past-date gate (run_tjyy8) --------------------------------------------

def _run_offline(today):
    import tempfile, glob
    audit = tempfile.mkdtemp(prefix="tj_aud_")
    out = os.path.join(audit, "out.db")
    script = os.path.join(ROOT, "scripts", "run_tjyy8.py")
    env = dict(os.environ)
    # PYTHONUTF8 lets us read the NDJSON cleanly on Windows.
    subprocess.run([sys.executable, script, "--audit-dir", audit, "--out", out,
                    "--today", today], check=True, env=env,
                   capture_output=True)
    ndjson = glob.glob(os.path.join(audit, "*.ndjson"))[0]
    evs = []
    for line in open(ndjson, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        import json as _json
        o = _json.loads(line)
        j = o.get("event_json")
        if isinstance(j, dict) and j.get("event_name"):
            evs.append(j)
    return evs


def test_past_date_gate_drops_history_in_runner():
    # 2026-11-01 gate: fixture sessions (2026-12-11) are all future -> kept.
    fut = _run_offline("2026-11-01")
    assert len(fut) == 2
    # 2026-12-20 gate: fixture sessions (2026-12-11) are all history -> dropped.
    past = _run_offline("2026-12-20")
    assert len(past) == 0
