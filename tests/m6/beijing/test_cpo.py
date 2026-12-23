"""中国爱乐 CPO (cpolive.com) programme-Discovery adapter tests (Beijing V1.1).

Parses SSR programme pages (fixture) and routes each through the unchanged
pipeline (build_event -> classify -> validate -> apply_lifecycle). Pure offline:
never touches the network in pytest. The final test drives the real
``scripts/m6/beijing/run_cpo.py`` and feeds its NDJSON through the production M4
recommendation entry (``run_m4_s3_recommendations.run``) to lock in that CPO
data is consumable by the formal delivery read-path.
"""
import json
import os
import sqlite3
from datetime import date
from pathlib import Path

from chordins_core.sources.cpo import (
    SOURCE_NAME,
    PROGRAM_RE,
    discover_program_links,
    parse_program_page,
    parse_season_schedule,
    program_pages_to_events,
    program_to_event,
)
from scripts.m6.beijing import run_cpo  # noqa: E402
from scripts import run_m4_s3_recommendations as rec_entry  # noqa: E402
from chordins_core.models.event import MusicScope, EventStatus

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "cpo")


def _page(name: str, url: str):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as f:
        return f.read(), url


def _p407():
    return _page("program_art_1701_407.html", "http://www.cpolive.com/art/407")


def _p410():
    return _page("program_art_1701_410.html", "http://www.cpolive.com/art/410")


def test_current_official_h2_desc_layout_parses_fields_and_builds_event():
    html, url = _page("program_current_layout.html", "http://www.cpolive.com/art/current")
    parsed = parse_program_page(html, url)
    assert parsed.title.startswith("余隆与梅第扬")
    assert parsed.event_date == "2026-06-26"
    assert parsed.start_time == "19:30"
    assert parsed.venue == "国家大剧院音乐厅"
    # A past official date remains filtered by the unchanged gate.
    assert program_to_event(parsed, today=date(2026, 11, 29)) is None


def _p417():
    return _page("program_art_1701_417.html", "http://www.cpolive.com/art/417")


# --- parse_program_page ---------------------------------------------------------

def test_parse_program_page_markers():
    p = parse_program_page(*_p407())
    assert p.title and p.event_date and p.start_time and p.venue
    assert p.event_date.startswith("20")
    assert ":" in p.start_time


def test_parse_program_page_conductors_and_soloists():
    p = parse_program_page(*_p410())
    assert p.conductor
    assert p.soloists


def test_parse_program_page_program_extracts_composer_works():
    # 陈怡 / 科恩戈尔德 / 柴可夫斯基 (aliases absent from CLASSICAL_COMPOSERS)
    # must survive as program lines — the gate rejects instruments, not coverage.
    p = parse_program_page(*_p407())
    assert p.program
    assert "陈怡" in p.program
    assert "协奏曲" in p.program or "交响曲" in p.program


def test_parse_program_page_does_not_misread_soloist_as_program():
    # "小提琴：宁峰" must be a soloist, never a program line.
    p = parse_program_page(*_p407())
    assert "宁峰" in (p.soloists or "")
    assert "小提琴" not in (p.program or "").split("；")[0].split("：")[0]


def test_parse_program_page_missing_marker_is_none():
    html = "<html><body><p>no markers here</p></body></html>"
    p = parse_program_page(html, "http://www.cpolive.com/x")
    assert p.title is None
    assert p.event_date is None and p.start_time is None and p.venue is None


# --- parse -> Event (pipeline: classify -> validate -> lifecycle) ---------------

def test_program_to_event_classical_verified():
    ev = program_to_event(parse_program_page(*_p407()), today=date(2026, 1, 1))
    assert ev is not None
    assert ev.music_scope == MusicScope.CLASSICAL
    assert ev.data_status == "VERIFIED"
    assert ev.event_status == EventStatus.NORMAL


def test_program_to_event_classical_verified_410():
    ev = program_to_event(parse_program_page(*_p410()), today=date(2026, 4, 1))
    assert ev is not None and ev.music_scope == MusicScope.CLASSICAL
    assert ev.data_status == "VERIFIED"


def test_program_to_event_venue_split_and_city():
    # 417: 国家大剧院音乐厅 splits into canonical venue + hall.
    ev = program_to_event(parse_program_page(*_p417()), today=date(2026, 4, 1))
    assert ev.city == "北京"
    assert ev.venue
    assert ev.source == SOURCE_NAME


def test_program_to_event_past_event_excluded():
    # All fixtures are future relative to an early 2026 today.
    assert program_to_event(parse_program_page(*_p417()), today=date(2026, 6, 30)) is None


def test_program_to_event_missing_title_or_venue_none():
    from chordins_core.sources.cpo import ProgramEvent
    p = ProgramEvent("", "2026-01-01", "19:30", "国家大剧院", None, None, None, "u")
    assert program_to_event(p, today=date(2025, 1, 1)) is None


def test_program_pages_to_events_filters():
    pages = [_p407(), _p417()]
    evs = program_pages_to_events(pages, today=date(2026, 4, 1))
    assert evs and all(e.data_status == "VERIFIED" for e in evs)


# --- discovery (link extraction, offline) ---------------------------------------

def test_discover_program_links_matches_art_pattern():
    home = (
        '<a href="/art/2026/4/5/art_1701_123.html">c</a>'
        '<a href="http://www.cpolive.com/news/123.html">skip</a>'
    )
    links = discover_program_links(home)
    assert len(links) == 1
    assert links[0].endswith("/art/2026/4/5/art_1701_123.html")


# --- season-schedule cards (2026-27 official schedule article) -----------------

SEASON_URL = "http://www.cpolive.com/art/2026/9/18/art_1694_49322.html"


def _season_html():
    with open(os.path.join(FIXTURE_DIR, "season_schedule_2026_27.html"), encoding="utf-8") as f:
        return f.read()


def test_season_schedule_parses_all_cards():
    cards = parse_season_schedule(_season_html(), SEASON_URL)
    assert len(cards) == 19
    by_date = {c.event_date: c for c in cards}
    assert set(by_date) >= {"2026-12-12", "2026-12-20", "2027-01-17", "2027-06-26"}


def test_season_card_2027_01_17_identity():
    cards = parse_season_schedule(_season_html(), SEASON_URL)
    card = next(c for c in cards if c.event_date == "2027-01-17")
    assert card.title == "名剧笛中笛"
    assert card.venue == "国家大剧院音乐厅"
    assert card.conductor == "陈琳"
    assert "帕胡德" in card.soloists and "李筱熹" in card.soloists
    assert "柴可夫斯基" in card.program and "莫扎特" in card.program
    assert card.source_url == SEASON_URL


def test_season_card_title_not_stolen_from_previous_card():
    # Card 2 (2026-10-18) must be its own title, never the previous card's cast.
    cards = parse_season_schedule(_season_html(), SEASON_URL)
    by_date = {c.event_date: c for c in cards}
    assert by_date["2026-10-18"].title == "王座的烈焰"
    assert "指挥" not in by_date["2026-10-18"].title


def test_season_card_to_event_classical_verified_without_start_time():
    from chordins_core.sources.cpo import season_card_to_event
    from chordins_core.pipeline.recommend import is_recommendable
    cards = parse_season_schedule(_season_html(), SEASON_URL)
    card = next(c for c in cards if c.event_date == "2027-01-17")
    ev = season_card_to_event(card, today=date(2026, 11, 29))
    assert ev is not None
    assert ev.event_date == "2027-01-17"
    assert ev.venue == "国家大剧院"
    assert ev.city == "北京"
    assert ev.music_scope == MusicScope.CLASSICAL
    assert ev.start_time is None        # season page has no clock time -> honest
    # Owner "先发现，后完善": real specific concert (only start_time missing) is
    # VERIFIED+recommendable; start_time stays None, ticket stays UNKNOWN.
    assert ev.data_status == "VERIFIED"
    assert ev.ticket_status == "UNKNOWN"
    assert is_recommendable(ev)
    assert ev.event_status == EventStatus.NORMAL
    assert ev.source == SOURCE_NAME
    assert ev.source_url == SEASON_URL


def test_season_schedule_to_events_filters_future_beijing():
    from chordins_core.sources.cpo import season_schedule_to_events
    evs = season_schedule_to_events(_season_html(), SEASON_URL, today=date(2026, 11, 29))
    dates = {e.event_date for e in evs}
    assert "2026-09-19" not in dates      # past vs 2026-11-29
    assert "2027-01-17" in dates          # target future session present
    assert "2027-06-26" in dates
    assert all(e.city == "北京" for e in evs)


def test_discover_program_links_empty_when_none():
    assert discover_program_links("<html>no links</html>") == []


def test_program_re_pattern():
    assert PROGRAM_RE.search("/art/2026/4/5/art_1701_410.html")
    assert not PROGRAM_RE.search("/news/402.html")


# --- "先发现，后完善": season cards VERIFIED without start_time, honestly --------

def test_season_cards_never_fabricate_start_time_or_ticket():
    from chordins_core.sources.cpo import season_schedule_to_events
    evs = season_schedule_to_events(_season_html(), SEASON_URL, today=date(2026, 11, 29))
    cls = [e for e in evs if e.music_scope == MusicScope.CLASSICAL]
    assert cls
    for e in cls:
        assert e.data_status == "VERIFIED"      # real specific concert, only start_time missing
        assert e.start_time is None             # NOT fabricated
        assert e.ticket_status == "UNKNOWN"     # NOT upgraded
        assert e.venue and e.event_date and e.event_name


def test_season_card_unconfirmed_scope_stays_needs_check():
    from chordins_core.sources.cpo import season_schedule_to_events
    from chordins_core.pipeline.recommend import is_recommendable
    evs = season_schedule_to_events(_season_html(), SEASON_URL, today=date(2026, 11, 29))
    undecided = [e for e in evs if e.music_scope is None]
    assert undecided                            # 成立27周年 / 古典正青春
    for e in undecided:
        assert e.data_status == "NEEDS_CHECK"   # classification gap, not start_time
        assert not is_recommendable(e)


def test_later_start_time_enrichment_enters_existing_flow():
    """When the authoritative art_1701 program page later supplies a concrete
    start_time, program_to_event builds the VERIFIED event with the real time —
    the source-specific promotion never blocks enrichment, never fabricates."""
    ev = program_to_event(parse_program_page(*_p407()), today=date(2026, 1, 1))
    assert ev is not None
    assert ev.data_status == "VERIFIED"
    assert ev.start_time == "19:30"             # concrete time from the page
    assert ev.music_scope == MusicScope.CLASSICAL


# --------------------------------------------------------------------------- #
# M4 formal delivery consumption: run_cpo output must be readable by the
# production recommendation entry (input-driven, no source-registry code path).
# --------------------------------------------------------------------------- #

def test_run_cpo_output_consumed_by_m4_recommendation_entry(tmp_path):
    audit = tmp_path / "audit"
    out = tmp_path / "out.sqlite"
    today = date(2026, 11, 29)
    rc = run_cpo.main(["--audit-dir", str(audit), "--out", str(out),
                       "--today", today.isoformat()])
    assert rc == 0

    ndjson = next(audit.glob("*.ndjson"))
    conn = sqlite3.connect(str(out))
    proj = conn.execute(
        "SELECT e.event_id, e.event_date, e.music_scope, e.data_status, "
        "       e.is_recommendable, o.source "
        "  FROM events e JOIN observations o ON e.latest_obs_id = o.obs_id;").fetchall()
    conn.close()
    # 14 future Beijing cards projected, all from CPO. 12 are CLASSICAL-scoped
    # real specific concerts -> VERIFIED (start_time=None is supplementable, per
    # Owner "先发现，后完善"); 2 have undetermined scope -> honestly NEEDS_CHECK.
    assert len(proj) == 14
    assert all(r[5] == "cpo" for r in proj)
    target = next(r for r in proj if r[1] == "2027-01-17")
    assert target[2] == "CLASSICAL"
    assert target[3] == "VERIFIED"
    assert target[4] == 1                     # recommendable now (VERIFIED+CLASSICAL)
    # scope-undetermined cards stay NEEDS_CHECK / non-recommendable
    undec = [r for r in proj if r[2] is None]
    assert undec and all(r[3] == "NEEDS_CHECK" and r[4] == 0 for r in undec)

    # Feed the run's NDJSON through the production recommendation entry.
    output_dir = tmp_path / "rec_out"
    manifest = rec_entry.run([(ndjson, "cpo", "OFFLINE_FIXTURE")], output_dir, today)
    assert manifest["rebuild"] == "PASS"
    assert manifest["run_id_conflicts"] == {}
    assert manifest["counts"]["events_projected"] == 14
    # 12 CLASSICAL+VERIFIED cards are recommendable at projection level.
    assert manifest["counts"]["recommendable_rows"] == 12
    # The recommendation CSV annotates the 30-day window (not a drop-filter):
    # 2 in-window (2026-12-12, 2026-12-20) are INCLUDED, the other 10 are
    # OUTSIDE_WINDOW.
    assert manifest["status_counts"] == {"INCLUDED": 2, "OUTSIDE_WINDOW": 10}
    csv_rows = list((output_dir / "m4_s3_recommendations.csv").read_text(encoding="utf-8-sig").splitlines())
    assert len(csv_rows) == 1 + 12             # header + 12 recommendable rows
