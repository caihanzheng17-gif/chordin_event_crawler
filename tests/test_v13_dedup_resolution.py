"""V1.3 *dedup resolution* tests (pipeline/dedup_resolution.py).

Decides whether a candidate is a probable duplicate of a known event, WITHOUT
merging (PROBABLE_DUPLICATE != 已合并). Deterministic: the scan is sorted by
id, so the verdict must be independent of the order ``known`` is given in.

Reuses the frozen ``dedup.make_event_id`` / ``dedup.is_probable_duplicate``.

New module, new tests only.
"""
from chordins_core.models.event import DataStatus, Event, EventStatus, TicketStatus
from chordins_core.pipeline import dedup_resolution as dres


def _event(**over):
    base = dict(
        event_name="新年音乐会",
        event_date="2026-12-31",
        start_time="19:30",
        city="上海",
        venue="上海音乐厅",
        program="贝多芬第九交响曲",
        performers="上海爱乐乐团",
        ticket_status=TicketStatus.NOT_ON_SALE,
        event_status=EventStatus.NORMAL,
        data_status=DataStatus.NEEDS_CHECK,
        source="test",
        source_url="https://example.test/show",
    )
    base.update(over)
    return Event(**{k: v for k, v in base.items() if v is not None})


def _candidate(**over):
    base = dict(
        event_name="新年音乐会",
        event_date="2026-12-31",
        start_time="19:30",
        city="上海",
        venue="上海音乐厅",
        source="other",
        source_url="https://other.test/show",
    )
    base.update(over)
    return base


def test_unique_when_nothing_matches():
    r = dres.resolve(_candidate(event_name="完全不同的音乐会"), [])
    assert r.probable_duplicate is False
    assert r.reason == dres.UNIQUE


def test_exact_identity_match():
    known = [_event()]
    r = dres.resolve(_candidate(), known)
    assert r.probable_duplicate is True
    assert r.matched is True           # same canonical id
    assert r.reason == dres.EXACT_MATCH
    assert r.of_id is not None
    assert r.merged is False           # report only — never merged


def test_fuzzy_probable_duplicate_not_exact():
    # Different title (different canonical id) but matching performers
    # corroborates a probable duplicate via the frozen dedup rule — reported,
    # never merged.
    known = [_event()]                 # performers=上海爱乐乐团
    cand = _candidate(event_name="新年音乐会·加演场", performers="上海爱乐乐团")
    r = dres.resolve(cand, known)
    assert r.probable_duplicate is True
    assert r.matched is False          # not an exact id (title differs)
    assert r.reason == dres.PROBABLE_DUPLICATE
    assert r.merged is False           # PROBABLE_DUPLICATE != merged


def test_different_event_is_unique_even_same_source_shape():
    # Different city -> not a duplicate.
    r = dres.resolve(_candidate(city="北京", venue="国家大剧院"), [_event()])
    assert r.probable_duplicate is False
    assert r.reason == dres.UNIQUE


def test_order_independent():
    # Reversing the known order must not change the verdict.
    a = _event(event_name="完全不同的音乐会")
    b = _event()
    cand = _candidate()
    fwd = dres.resolve(cand, [a, b])
    rev = dres.resolve(cand, [b, a])
    assert fwd == rev


def test_accepts_event_objects_and_dicts():
    r_obj = dres.resolve(_candidate(), [_event()])
    r_dict = dres.resolve(_candidate(), [_event().to_dict()])
    assert r_obj == r_dict
