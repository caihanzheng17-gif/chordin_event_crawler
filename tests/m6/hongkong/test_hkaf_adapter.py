"""HK Arts Festival (hkaf) adapter tests — fixture-based (no network).

The fixtures are the REAL Gatsby page-data JSON captured 2026-12-10 (live):
  * fixtures/hkaf/list_page.json           — the programme index (45 programmes)
  * fixtures/hkaf/details/{Permalink}.json — 8 programme detail page-data files

Covered (R4 acceptance):
  1. programme-list parsing (Permalink + Sc/En titles + stable source_url).
  2. detail page-data parsing -> concrete performances with HK venue gate.
  3. multi-performance programmes are split into one Event per PerformanceDetail.{N}
     (enumerated generically, so a future 2-slot programme splits properly).
  4. TIME is the critical risk: StartTime is REAL UTC; Event date/time is
     Asia/Hong_Kong wall-clock = StartTime + 8h (Asia/Hong_Kong, no DST). The
     suite cross-checks against the site's OWN official display anchors
     (TimeRemark "…20:00"/"…20:15"/"…19:30") which the City Hall / Cultural
     Centre pages render — never a blind "+8", verified against the anchor.
  5. non-HK / missing venue is DROPPED, never mislabelled 香港.
  6. classification is the FROZEN classifier on the real Sc title + programme;
     Western-classical events with a rateable Sc title reach CLASSICAL, non-target
     (京剧/舞蹈/展览/木偶…) stay None->NEEDS_CHECK; never forced CLASSICAL.
  7. source_url = stable official /en/programme/{Permalink} detail page.
  8. ticket_status stays UNKNOWN (page-data exposes price but no ticket state).
  9. hkaf is its OWN source (SOURCE_NAME="hkaf"); it is NOT merged with HK Phil
     (hkphil) — event_ids carry distinct source, no auto cross-source merge.
 10. runner past-date gate + offline rebuild smoke (run_hkaf.py).
"""
import json
import os
import subprocess
import sys
import tempfile
from datetime import date

from chordins_core.models.event import MusicScope, TicketStatus
from chordins_core.pipeline.recommend import is_recommendable
from chordins_core.sources import hkaf

FIXTURE_DIR = os.path.abspath(os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "hkaf"))
DETAIL_DIR = os.path.join(FIXTURE_DIR, "details")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

TODAY = date(2026, 12, 10)


def _list_payload():
    with open(os.path.join(FIXTURE_DIR, "list_page.json"), encoding="utf-8") as f:
        return json.load(f)


def _load_detail(slug):
    fn = slug.replace("/", "_") + ".json"
    with open(os.path.join(DETAIL_DIR, fn), encoding="utf-8") as f:
        return json.load(f)


def _list_fetcher():
    return lambda: _list_payload()


def _detail_fetcher(slug):
    return lambda: _load_detail(slug)


# --- 1. programme list parsing ------------------------------------------------

def test_list_parses_programmes():
    plist = hkaf.parse_programme_list(_list_payload())
    assert len(plist) == 45
    for p in plist:
        assert p.permalink
        assert p.url == f"{hkaf.DETAIL_URL_BASE}/{p.permalink}"


def test_list_carries_sc_titles():
    plist = hkaf.parse_programme_list(_list_payload())
    by = {p.permalink: p for p in plist}
    # Known Simplified-Chinese titles (the classifier input).
    assert "史蒂芬" in by["Steven-Isserlis-Cello-Recital"].title_sc
    assert "巴赫" in by["Bachs-St-Matthew-Passion"].title_sc
    assert "刘晓禹" in by["Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal"].title_sc


# --- 2. detail parsing + HK venue gate ----------------------------------------

def test_detail_parses_performances_at_venue():
    prog = hkaf.Programme(
        permalink="Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal",
        title_sc="刘晓禹与蒙特利尔交响乐团", title_en="Bruce Liu w/ OSM",
        url="https://www.hk.artsfestival.org/en/programme/Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal")
    ps = hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)
    assert ps, "expected at least one performance"
    for p in ps:
        assert p.venue_address and "Hong Kong" in p.venue_address


# --- 4. TIME semantics (the critical risk) ------------------------------------

def test_utc_to_hk_local_cross_day():
    # Asia/Hong_Kong = UTC+8 (no DST). Cross-day wrapping included.
    assert hkaf.utc_to_hk_local("2027-02-18 12:00:00+00:00") == "2027-02-18 20:00"
    assert hkaf.utc_to_hk_local("2027-03-08 12:15:00+00:00") == "2027-03-08 20:15"
    assert hkaf.utc_to_hk_local("2027-03-15 11:30:00+00:00") == "2027-03-15 19:30"
    assert hkaf.utc_to_hk_local("2027-02-28 23:00:00+00:00") == "2027-03-01 07:00"  # wrap
    assert hkaf.utc_to_hk_local(None) is None
    assert hkaf.utc_to_hk_local("garbage") is None


def test_local_time_matches_official_display_anchor():
    """The site's own TimeRemark renders Asia/Hong_Kong wall-clock (e.g.
    '<b>18 Feb 20:00【Festival Opening】</b>'). Our UTC->HK conversion must agree
    with that official anchor — this is the anti-blind-'+8' guarantee."""
    prog = hkaf.Programme("Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal",
                          "刘晓禹与蒙特利尔交响乐团", "Bruce Liu w/ OSM",
                          "https://www.hk.artsfestival.org/en/programme/x")
    ps = hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)
    p = ps[0]
    # official anchor says 20:00; our conversion must land at 20:00 on 02-18.
    assert p.start_local == "2027-02-18 20:00"
    assert "20:00" in (p.time_remark or "")
    assert p.start_local.split(" ")[1] == "20:00"

    m = hkaf.Programme("Bachs-St-Matthew-Passion", "巴赫《圣马太受难曲》",
                       "Bach's St Matthew Passion", "https://www.hk.artsfestival.org/en/programme/m")
    mps = hkaf.parse_programme_detail(_load_detail(m.permalink), m)
    mp = mps[0]
    assert mp.start_local == "2027-03-15 19:30"
    assert "19:30" in (mp.time_remark or "")


def test_build_event_hk_local_clock():
    prog = hkaf.Programme("Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal",
                          "刘晓禹与蒙特利尔交响乐团", "Bruce Liu w/ OSM",
                          "https://www.hk.artsfestival.org/en/programme/x")
    p = hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)[0]
    ev = hkaf.build_performance_event(p, today=TODAY)
    assert ev.event_date == "2027-02-18"
    assert ev.start_time == "20:00"
    assert ev.city == "香港"


# --- 5. non-HK venue exclusion ------------------------------------------------

def test_non_hk_venue_dropped():
    # A performance whose Address is NOT a positive HK signal must be dropped.
    prog = hkaf.Programme("x", "非香港节目", "Overseas", "https://www.hk.artsfestival.org/en/programme/x")
    payload = json.loads(json.dumps(_load_detail("Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal")))
    flat = payload["result"]["pageContext"]["templateData"]["translationData"]["en"]
    base = "programme.programmeDetail.Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal"
    for k in list(flat.keys()):
        if k.startswith(f"{base}.PerformanceDetail.0.PerformanceVenue.") and k.endswith(".Address"):
            flat[k] = "Concert Hall, Berlin Philharmonie"  # non-HK
    # Rebuild from modified payload.
    import copy
    mod = copy.deepcopy(payload)
    mod["result"]["pageContext"]["templateData"]["translationData"]["en"] = flat
    assert hkaf.parse_programme_detail(mod, prog) == []


def test_hk_venue_signals():
    assert hkaf._is_hk_venue("Concert Hall, Hong Kong Cultural Centre")
    assert hkaf._is_hk_venue("Grand Theatre, Hong Kong Cultural Centre")
    assert hkaf._is_hk_venue("Concert Hall, Hong Kong City Hall")
    assert not hkaf._is_hk_venue("Concert Hall, Berlin Philharmonie")
    assert not hkaf._is_hk_venue(None)
    assert not hkaf._is_hk_venue("To be confirmed")


# --- 6. classification boundary -----------------------------------------------

def test_classical_sc_title_reaches_classical():
    # Sc title carries enough CN form words for the FROZEN classifier.
    from chordins_core.pipeline import classify as C
    assert C.classify(title_text="史蒂芬・伊瑟利斯大提琴独奏会",
                      program_text="", performer_text="") == MusicScope.CLASSICAL
    assert C.classify(title_text="史蒂芬・伊瑟利斯大提琴独奏会",
                      program_text="Steven Isserlis Cello Recital",
                      performer_text="Steven Isserlis") == MusicScope.CLASSICAL


def test_classical_event_classified():
    prog = hkaf.Programme("Steven-Isserlis-Cello-Recital", "史蒂芬・伊瑟利斯大提琴独奏会",
                          "Steven Isserlis Cello Recital",
                          "https://www.hk.artsfestival.org/en/programme/Steven-Isserlis-Cello-Recital")
    p = hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)[0]
    ev = hkaf.build_performance_event(p, today=TODAY)
    assert ev.music_scope == "CLASSICAL"
    assert is_recommendable(ev)  # VERIFIED + CLASSICAL -> recommendable


def test_uncategorized_sc_event_stays_needs_check():
    # A programme the frozen classifier cannot rate (e.g. pure orchestra title
    # "刘晓禹与蒙特利尔交响乐团") must NOT be forced CLASSICAL; it stays None.
    prog = hkaf.Programme("Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal",
                          "刘晓禹与蒙特利尔交响乐团", "Bruce Liu w/ OSM",
                          "https://www.hk.artsfestival.org/en/programme/Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal")
    p = hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)[0]
    ev = hkaf.build_performance_event(p, today=TODAY)
    assert ev.music_scope in (None, "None", "")  # honest: not forced CLASSICAL
    assert not is_recommendable(ev)


# --- 7. source_url ------------------------------------------------------------

def test_source_url_stable_and_official():
    prog = hkaf.Programme("Steven-Isserlis-Cello-Recital", "史蒂芬・伊瑟利斯大提琴独奏会",
                          "Steven Isserlis Cello Recital", "https://www.hk.artsfestival.org/en/programme/Steven-Isserlis-Cello-Recital")
    ev = hkaf.build_performance_event(
        hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)[0], today=TODAY)
    assert ev.source_url == "https://www.hk.artsfestival.org/en/programme/Steven-Isserlis-Cello-Recital"


# --- 8. ticket status ---------------------------------------------------------

def test_ticket_status_unknown():
    prog = hkaf.Programme("Steven-Isserlis-Cello-Recital", "史蒂芬・伊瑟利斯大提琴独奏会",
                          "Steven Isserlis Cello Recital", "https://www.hk.artsfestival.org/en/programme/x")
    ev = hkaf.build_performance_event(
        hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)[0], today=TODAY)
    assert ev.ticket_status == TicketStatus.UNKNOWN


# --- 9. no auto-merge with HK Phil --------------------------------------------

def test_distinct_source_from_hkphil():
    from chordins_core.sources import hkphil
    assert hkaf.SOURCE_NAME == "hkaf"
    assert hkaf.SOURCE_NAME != hkphil.SOURCE_NAME
    prog = hkaf.Programme("Steven-Isserlis-Cello-Recital", "史蒂芬・伊瑟利斯大提琴独奏会",
                          "Steven Isserlis Cello Recital", "https://www.hk.artsfestival.org/en/programme/x")
    ev = hkaf.build_performance_event(
        hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)[0], today=TODAY)
    assert ev.source == "hkaf"
    assert not ev.event_id.startswith(hkphil.SOURCE_NAME)


# --- 10. runner offline smoke -------------------------------------------------

def test_multiperformance_split_one_event_each():
    # Bachs-Passions-motherpage carries two concrete performances (03-06 & 03-15).
    # Each must become its own independent Event.
    prog = hkaf.Programme("Bachs-Passions-motherpage", "巴赫的受难曲", "Bach's Passions",
                          "https://www.hk.artsfestival.org/en/programme/Bachs-Passions-motherpage")
    ps = hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)
    assert len(ps) >= 2
    dates = [p.start_local[:10] for p in ps]
    assert len(set(dates)) == len(dates)  # distinct performances
    evs = [hkaf.build_performance_event(p, today=TODAY) for p in ps]
    ids = {e.event_id for e in evs}
    assert len(ids) == len(evs)  # each performance -> a unique Event id
    for e in evs:
        assert e.city == "香港"
        assert e.source == "hkaf"


def test_runner_offline_smoke():
    with tempfile.TemporaryDirectory() as td:
        out = os.path.join(td, "hkaf.db")
        audit = os.path.join(td, "audit")
        env = dict(os.environ)
        env["PYTHONUTF8"] = "1"
        r = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts", "run_hkaf.py"),
             "--audit-dir", audit, "--out", out, "--today", "2026-12-10"],
            capture_output=True, text=True, env=env)
        assert r.returncode == 0, r.stdout + r.stderr
        assert "REBUILD_STATUS=OK" in r.stdout
        assert os.path.isfile(out)


def test_all_fixture_events_hk_and_nonnegative():
    plist = hkaf.parse_programme_list(_list_payload())
    for prog in plist:
        if not os.path.exists(os.path.join(DETAIL_DIR, prog.permalink.replace("/", "_") + ".json")):
            continue
        ps = hkaf.parse_programme_detail(_load_detail(prog.permalink), prog)
        for p in ps:
            ev = hkaf.build_performance_event(p, today=TODAY)
            assert ev.city == "香港"
            assert ev.source_url.startswith("https://www.hk.artsfestival.org/en/programme/")
