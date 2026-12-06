"""V1.4-B1-D: cross-source dedup between the KAJIMOTO adapter and the existing
Shanghai/Beijing venue adapters (NCPA, Shanghai Music Hall, SSO, Wu).

Scope constraint: this only exercises the FROZEN dedup engine
(``is_probable_duplicate`` / ``make_event_id``) with event dicts that mirror
what each adapter actually emits. It does NOT modify pipeline/dedup.py or
pipeline/normalize.py. Where the frozen engine's behavior is a known limitation
(rather than a test bug), the test asserts the ACTUAL behavior and documents it.

Ground truth verified live + from each source's fixtures:
  - KAJIMOTO ``_canonical_venue`` "上海コンサートホール" -> "上海音乐厅"; its
    raw_venue_text flows through split_venue like every adapter, so venue and
    venue_hall match Shanghai Music Hall / Wu exactly for the same concert.
  - KAJIMOTO "国家大劇院・コンサートホール" -> "国家大剧院音乐厅" -> split_venue
    -> venue "国家大剧院" / hall "音乐厅", byte-identical to NCPA's split.
  - SSO emits venue "捷豹上海交响音乐厅", a DIFFERENT physical hall from
    上海音乐厅, so a KAJIMOTO Shanghai concert and an SSO concert are genuinely
    different slots (honest non-merge).
"""
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import clean_title, is_probable_duplicate
from chordins_core.pipeline.normalize import split_venue


# --- help build the exact Event dicts the adapters emit ---------------------

def _call_build(kind, base, overrides):
    merged = dict(base)
    merged.update(overrides)
    city = merged.pop("city", None)
    cand = RawCandidate(
        source=merged["source"], source_url=merged["source_url"],
        raw_title=merged["raw_title"], raw_date_text=merged["raw_date_text"],
        raw_venue_text=merged["raw_venue_text"],
        raw_performer_text=merged["raw_performer_text"],
        raw_program_text=merged["raw_program_text"],
        raw_price_text=merged["raw_price_text"],
        raw_ticket_status=merged["raw_ticket_status"],
        raw_page_content="",
    )
    # city is an explicit build_event argument, exactly as KAJIMOTO/NCPA/Wu/SSO
    # pass it (build_event does NOT infer city from venue text).
    if city is None:
        venue, _ = split_venue(merged["raw_venue_text"])
        if "国家大剧院" in (venue or ""):
            city = "北京"
        elif "上海" in (venue or ""):
            city = "上海"
    result = build_event(cand, city=city, year_hint=2026).to_dict()
    result["source"] = merged["source"]
    return result


def _kajimoto_event(**overrides):
    """Mirror a KAJIMOTO Event: raw_venue_text is the canonical CN venue, which
    build_event routes through split_venue (same as every adapter)."""
    return _call_build("kajimoto", {
        "source": "kajimoto", "source_url": "https://www.kajimotomusic.com",
        "raw_title": "Test Concert",
        "raw_date_text": "2026-11-01 19:30",
        "raw_venue_text": "上海音乐厅",
        "raw_performer_text": "", "raw_program_text": "", "raw_price_text": "",
        "raw_ticket_status": "",
    }, overrides)


def _north_event(venue_cn, **overrides):
    """NCPA-style candidate: raw_venue_text = "<venue>-<hall>"."""
    return _call_build("ncpa", {
        "source": "ncpa", "source_url": "https://www.chncpa.org",
        "raw_title": "Test Concert",
        "raw_date_text": "2026-11-01 19:30",
        "raw_venue_text": venue_cn,
        "raw_performer_text": "", "raw_program_text": "", "raw_price_text": "",
        "raw_ticket_status": "",
    }, overrides)


def test_venue_split_is_shared_across_adapters():
    """KAJIMOTO's canonical CN venue goes through the same split_venue as NCPA,
    so venue+hall line up byte-for-byte across sources (the prerequisite for
    cross-source slot matching)."""
    assert split_venue("国家大剧院音乐厅") == ("国家大剧院", "音乐厅")
    assert split_venue("国家大剧院-音乐厅") == ("国家大剧院", "音乐厅")
    assert split_venue("上海音乐厅") == ("上海音乐厅", None)


# --- positive merges (same real event surfaced by two sources) --------------

def test_kajimoto_x_shanghai_music_hall_same_concert_merges():
    """KAJIMOTO RCO Brass @ 上海音乐厅 and Shanghai Music Hall's own listing:
    same venue/date/time/title -> one real event (verified True live)."""
    kaj = _kajimoto_event(
        raw_title="Tokyo Brass Ensemble", raw_date_text="2026-11-23 14:30",
        raw_venue_text="上海音乐厅",
    )
    smh = _kajimoto_event(  # Shanghai Music Hall uses the same canonical venue
        raw_title="Tokyo Brass Ensemble", raw_date_text="2026-11-23 14:30",
        raw_venue_text="上海音乐厅", source="shanghai_music_hall",
        source_url="https://www.shanghaiconcerthall.org",
    )
    assert kaj["venue"] == smh["venue"] == "上海音乐厅"
    assert is_probable_duplicate(kaj, smh)


def test_kajimoto_x_wu_same_concert_merges():
    """KAJIMOTO and Wu (吴氏策划) both surface the same Shanghai concert at
    上海音乐厅; Wu emits the same canonical Chinese venue -> merge."""
    kaj = _kajimoto_event(raw_title="Alice Sara Ott", raw_date_text="2026-11-23 19:30")
    wu = _kajimoto_event(
        raw_title="Alice Sara Ott", raw_date_text="2026-11-23 19:30",
        source="wupromotion", source_url="https://www.wupromotion.com",
    )
    assert kaj["venue"] == wu["venue"]
    assert is_probable_duplicate(kaj, wu)


def test_kajimoto_x_ncpa_same_venue_slot_and_title_merges():
    """KAJIMOTO Schiff @ 国家大剧院音乐厅 and NCPA's own listing: identical
    venue split + date/time. When titles agree closely, the engine merges."""
    kaj = _kajimoto_event(
        raw_title="András Schiff Recital", raw_date_text="2026-03-15 19:30",
        raw_venue_text="国家大剧院音乐厅",
    )
    ncpa = _north_event(
        "国家大剧院-音乐厅",
        raw_title="András Schiff Recital", raw_date_text="2026-03-15 19:30",
    )
    assert (kaj["venue"], kaj["venue_hall"]) == (ncpa["venue"], ncpa["venue_hall"])
    assert is_probable_duplicate(kaj, ncpa)


def test_make_event_id_is_source_agnostic_for_same_slot():
    """The canonical F-id is source-agnostic: KAJIMOTO and NCPA produce the SAME
    event_id for the identical concrete slot (city/date/time/venue/name), which
    is what lets the two rows collapse in an upstream upsert."""
    from chordins_core.pipeline.dedup import make_event_id
    a = _kajimoto_event(
        raw_title="Beethoven Piano Recital", raw_date_text="2026-12-01 19:30",
        raw_venue_text="国家大剧院音乐厅",
    )
    b = _north_event(
        "国家大剧院-音乐厅",
        raw_title="Beethoven Piano Recital", raw_date_text="2026-12-01 19:30",
    )
    fa = make_event_id(a["city"], a["event_date"], a["start_time"], a["venue"], a["event_name"])
    fb = make_event_id(b["city"], b["event_date"], b["start_time"], b["venue"], b["event_name"])
    assert fa == fb
    assert a["event_id"] == b["event_id"]


# --- honest non-merges (documented behavior, not engine bugs) ---------------

def test_kajimoto_x_sso_different_halls_do_not_merge():
    """SSO lists 捷豹上海交响音乐厅 while KAJIMOTO workshops concerts at
    上海音乐厅 / 国家大剧院音乐厅 — genuinely different physical halls, so a
    Shanghai KAJIMOTO concert and an SSO concert are different slots."""
    kaj = _kajimoto_event(raw_title="Tokyo Brass Ensemble", raw_date_text="2026-11-23 14:30")
    sso = _kajimoto_event(
        raw_title="Tokyo Brass Ensemble", raw_date_text="2026-11-23 14:30",
        raw_venue_text="捷豹上海交响音乐厅", source="sso",
        source_url="https://www.shsymphony.cn",
    )
    assert kaj["venue"] != sso["venue"]
    assert not is_probable_duplicate(kaj, sso)


def test_kajimoto_x_ncpa_cross_language_titles_not_merged_without_corroboration():
    """KAJIMOTO titles are English, NCPA titles are Chinese. With no
    performer/program corroboration the frozen deterministic engine keeps them
    apart (verified False live). This is the documented V1.4-B1-D finding:
    cross-LANGUAGE title dedup is out of scope for the deterministic engine."""
    kaj = _kajimoto_event(
        raw_title="Schiff Beethoven", raw_date_text="2026-03-15 19:30",
        raw_venue_text="国家大剧院音乐厅", raw_performer_text="",
    )
    ncpa = _north_event(
        "国家大剧院-音乐厅",
        raw_title="席夫钢琴独奏音乐会", raw_date_text="2026-03-15 19:30",
        raw_performer_text="", raw_program_text="",
    )
    assert (kaj["venue"], kaj["venue_hall"]) == (ncpa["venue"], ncpa["venue_hall"])
    # Same slot, but titles share no similarity and neither side carries an
    # auxiliary field -> NOT merged (and MUST NOT be merged without evidence).
    assert not is_probable_duplicate(kaj, ncpa)


def test_kajimoto_x_ncpa_corroboration_bridges_fuzzy_title():
    """Same-slot pair whose titles differ slightly DO merge when performers or
    program corroborate (H4漏去重)."""
    kaj = _kajimoto_event(
        raw_title="András Schiff", raw_date_text="2026-03-15 19:30",
        raw_venue_text="国家大剧院音乐厅", raw_program_text="Beethoven",
    )
    ncpa = _north_event(
        "国家大剧院-音乐厅",
        raw_title="席夫钢琴独奏音乐会", raw_date_text="2026-03-15 19:30",
        raw_program_text="Beethoven",
    )
    assert is_probable_duplicate(kaj, ncpa)


# --- counterexample Cases 1-4 (must NOT wrongly merge) ----------------------

def test_case1_same_slot_different_show_not_merged():
    """Counterexample Case 1: same city/date/time/venue but a genuinely
    different show (different program, no shared title/performer) must NOT be
    conflated into one event."""
    a = _kajimoto_event(raw_title="Mozart Symphony", raw_date_text="2026-11-01 19:30",
                        raw_program_text="Mozart Symphony No.40",
                        raw_performer_text="Orchestra A")
    b = _kajimoto_event(raw_title="Pop Gala", raw_date_text="2026-11-01 19:30",
                        raw_program_text="Pop Hits", raw_performer_text="Band B")
    assert a["venue"] == b["venue"] and a["start_time"] == b["start_time"]
    assert not is_probable_duplicate(a, b)


def test_case2_same_title_venue_different_date_not_merged():
    """Counterexample Case 2: same title + venue but different date is a
    different performance slot -> never merged."""
    a = _kajimoto_event(raw_title="New Year Concert", raw_date_text="2026-12-31 19:30")
    b = _kajimoto_event(raw_title="New Year Concert", raw_date_text="2027-12-31 19:30")
    assert not is_probable_duplicate(a, b)


def test_case3_same_title_date_different_city_not_merged():
    """Counterexample Case 3: same title + date but different city is a
    different tour stop -> never merged (KAJIMOTO tours hit both 上海 and 北京)."""
    a = _kajimoto_event(raw_title="World Tour", raw_date_text="2026-11-01 19:30",
                        raw_venue_text="上海音乐厅")
    a_bj = _kajimoto_event(raw_title="World Tour", raw_date_text="2026-11-01 19:30",
                           raw_venue_text="国家大剧院音乐厅")
    # 上海 vs 北京 -> different canonical city (different tour stop).
    assert a["city"] == "上海" and a_bj["city"] == "北京"
    assert not is_probable_duplicate(a, a_bj)


def test_case4_same_date_time_venue_distinct_show_not_merged():
    """Counterexample Case 4: two genuinely distinct shows booked at the same
    date/time/venue must not collapse just because the slot matches — title
    similarity and (failing that) corroboration gate the merge."""
    a = _kajimoto_event(raw_title="Violin Recital No.1", raw_date_text="2026-11-01 19:30",
                        raw_performer_text="Player One", raw_program_text="Bach")
    b = _kajimoto_event(raw_title="Chamber Music No.2", raw_date_text="2026-11-01 19:30",
                        raw_performer_text="Ensemble Two", raw_program_text="Brahms")
    assert a["venue"] == b["venue"] and a["event_date"] == b["event_date"]
    assert a["start_time"] == b["start_time"]
    assert not is_probable_duplicate(a, b)


def test_clean_title_strips_date_noise_across_sources():
    """Sanity: clean_title removes trailing '·12月31日' date stamps so a
    separator-prefixed trailing date does not block a cross-source exact-title
    merge (SHOAC vs Le You style)."""
    assert clean_title("新年音乐会·12月31日") == clean_title("新年音乐会")
