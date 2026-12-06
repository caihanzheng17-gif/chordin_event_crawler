"""
Data Quality layer tests (V1.2).

The quality layer is a DERIVED, non-mutating audit over the frozen Event
schema. It never adds fields to Event and never changes data_status /
event_status / ticket_status — all quality findings are returned as a separate
structured report. These tests pin that contract: check_event() returns a list
of reason-keys, summarize() returns an aggregate report, and neither mutates
the input events.

Fixture events built directly on the frozen Event dataclass (quality operates
on Event, so we don't need the candidate->Event pipeline for these tests).
"""
from chordins_core.models.event import (
    Event,
    DataStatus,
    MusicScope,
    TicketStatus,
    EventStatus,
)
from chordins_core.pipeline import quality


# --- helpers -----------------------------------------------------------------

def _event(**overrides) -> Event:
    """A field-complete event. Override any field to make a defect fixture."""
    base = dict(
        event_id="evt-1",
        event_name="贝多芬第五交响曲音乐会",
        music_scope=MusicScope.CLASSICAL,
        event_date="2026-09-16",
        start_time="19:30",
        city="上海",
        venue="上海音乐厅",
        venue_hall=None,
        performers="某交响乐团",
        conductor=None,
        soloists=None,
        program="贝多芬第五交响曲",
        ticket_price="¥100-380",
        ticket_status=TicketStatus.ON_SALE,
        event_status=EventStatus.NORMAL,
        data_status=DataStatus.VERIFIED,
        source="TEST",
        source_url="https://example.test",
        last_updated="2026-09-19T00:00:00+00:00",
    )
    base.update(overrides)
    return Event(**base)


def _issue_keys(event: Event) -> set:
    return set(quality.check_event(event))


# --- 1. field-level checks ---------------------------------------------------

def test_complete_verified_event_has_no_issues():
    assert quality.check_event(_event()) == []


def test_missing_date_flagged():
    assert "missing_date" in _issue_keys(_event(event_date=None))
    assert "missing_date" in _issue_keys(_event(event_date="  "))


def test_missing_time_flagged():
    assert "missing_time" in _issue_keys(_event(start_time=None))
    assert "missing_time" in _issue_keys(_event(start_time=""))


def test_tba_time_is_distinct_from_missing_time():
    # "待公布" is a present-but-non-concrete value -> time_tba, NOT missing_time
    issues = _issue_keys(_event(start_time="待公布"))
    assert "time_tba" in issues
    assert "missing_time" not in issues


def test_other_non_concrete_time_token_flagged_as_tba():
    assert "time_tba" in _issue_keys(_event(start_time="待核"))


def test_missing_city_flagged():
    assert "missing_city" in _issue_keys(_event(city=None))
    assert "missing_city" in _issue_keys(_event(city=""))


def test_missing_venue_flagged():
    assert "missing_venue" in _issue_keys(_event(venue=None))


def test_missing_title_flagged():
    assert "missing_title" in _issue_keys(_event(event_name=None))
    assert "missing_title" in _issue_keys(_event(event_name="   "))


def test_music_scope_undetermined_flagged():
    assert "music_scope_undetermined" in _issue_keys(_event(music_scope=None))


def test_ticket_unknown_flagged():
    assert "ticket_unknown" in _issue_keys(_event(ticket_status=TicketStatus.UNKNOWN))


def test_missing_source_flagged():
    assert "missing_source" in _issue_keys(_event(source=None))
    assert "missing_source" in _issue_keys(_event(source=""))


def test_missing_source_url_flagged():
    assert "missing_source_url" in _issue_keys(_event(source_url=None))


# --- 2. ticket UNKNOWN does NOT block VERIFIED (quality is independent) ------

def test_ticket_unknown_but_data_still_verified():
    event = _event(ticket_status=TicketStatus.UNKNOWN, data_status=DataStatus.VERIFIED)
    # Quality flags it, but the underlying VERIFIED data_status is untouched.
    assert "ticket_unknown" in _issue_keys(event)
    assert event.data_status == DataStatus.VERIFIED


# --- 3. event_status / ticket_status combination risks ----------------------

def test_cancelled_but_tickets_on_sale_is_a_risk():
    issues = _issue_keys(_event(
        event_status=EventStatus.CANCELLED, ticket_status=TicketStatus.ON_SALE))
    assert "cancelled_but_tickets_on_sale" in issues


def test_postponed_but_tickets_on_sale_is_a_risk():
    issues = _issue_keys(_event(
        event_status=EventStatus.POSTPONED, ticket_status=TicketStatus.ON_SALE))
    assert "postponed_but_tickets_on_sale" in issues


def test_sold_out_never_a_risk():
    # SOLD_OUT / CLOSED are independent sale states — never a combination risk
    # (mirrors lifecycle rule 5/6: sale state is not a cancellation signal).
    issues = _issue_keys(_event(ticket_status=TicketStatus.SOLD_OUT))
    assert all("risk" not in k for k in issues)


def test_cancelled_but_verified_is_a_risk():
    issues = _issue_keys(_event(
        event_status=EventStatus.CANCELLED, data_status=DataStatus.VERIFIED))
    assert "cancelled_but_verified" in issues


def test_normal_on_sale_event_has_no_combination_risk():
    issues = _issue_keys(_event())
    assert all("risk" not in k for k in issues)


# --- 4. quality layer is non-mutating ---------------------------------------

def test_check_event_does_not_mutate_event():
    before = _event(start_time="待公布", ticket_status=TicketStatus.UNKNOWN)
    snapshot = before.to_dict()
    quality.check_event(before)
    assert before.to_dict() == snapshot


# --- 5. summarize() aggregate report ----------------------------------------

def _sample_events():
    """Five events covering the required fixtures:
    complete VERIFIED, missing-time, missing-city, undetermined scope,
    ticket-UNKNOWN-but-still-VERIFIED, plus a REJECTED + ARCHIVED for coverage.
    """
    return [
        _event(event_id="e1", source="SRC_A", data_status=DataStatus.VERIFIED),
        _event(event_id="e2", event_name=None, source="SRC_A",
               data_status=DataStatus.NEEDS_CHECK, music_scope=MusicScope.MIXED),
        _event(event_id="e3", city=None, source="SRC_B",
               data_status=DataStatus.NEEDS_CHECK,
               music_scope=MusicScope.NON_CLASSICAL),
        _event(event_id="e4", music_scope=None, source="SRC_B",
               data_status=DataStatus.NEEDS_CHECK),
        _event(event_id="e5", ticket_status=TicketStatus.UNKNOWN,
               source="SRC_B", data_status=DataStatus.VERIFIED),
        _event(event_id="e6", event_status=EventStatus.CANCELLED,
               source="SRC_A", data_status=DataStatus.REJECTED),
        _event(event_id="e7", event_date=None, source="SRC_A",
               data_status=DataStatus.ARCHIVED),
    ]


def test_summarize_total_and_data_status_counts():
    report = quality.summarize(_sample_events())
    assert report["total"] == 7
    assert report["data_status"] == {
        "VERIFIED": 2,
        "NEEDS_CHECK": 3,
        "ARCHIVED": 1,
        "REJECTED": 1,
    }


def test_summarize_music_scope_counts_includes_none_key():
    report = quality.summarize(_sample_events())
    # expected: e1 CLASSICAL, e2 MIXED, e3 NON_CLASSICAL, e4 None,
    #           e5 CLASSICAL, e6 CLASSICAL, e7 CLASSICAL
    assert report["music_scope"] == {
        "CLASSICAL": 4,
        "MIXED": 1,
        "NON_CLASSICAL": 1,
        "None": 1,
    }


def test_summarize_source_counts_and_verified_ratio():
    report = quality.summarize(_sample_events())
    src = report["sources"]
    assert src["SRC_A"]["count"] == 4
    assert src["SRC_A"]["verified"] == 1
    assert src["SRC_B"]["count"] == 3
    assert src["SRC_B"]["verified"] == 1
    assert src["SRC_A"]["verified_ratio"] == 0.25


def test_summarize_needs_check_reason_distribution_per_source():
    report = quality.summarize(_sample_events())
    # SRC_A needs_check: e2 (event_name=None -> missing_title). e7 is ARCHIVED,
    #   not NEEDS_CHECK, so it does not feed this distribution.
    # SRC_B needs_check: e3 (city=None -> missing_city), e4 (music_scope=None).
    reasons_b = report["sources"]["SRC_B"]["needs_check_reasons"]
    assert reasons_b["missing_city"] == 1
    assert reasons_b["music_scope_undetermined"] == 1
    assert report["sources"]["SRC_A"]["needs_check_reasons"]["missing_title"] == 1


def test_summarize_does_not_mutate_events():
    events = _sample_events()
    snapshot = [e.to_dict() for e in events]
    quality.summarize(events)
    assert [e.to_dict() for e in events] == snapshot
