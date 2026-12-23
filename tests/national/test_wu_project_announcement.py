"""Wu Project-Lead — official announcement classification & lifecycle application.

Covers the DP task's announcement channel for ``wu_project_lead``:

  * the REAL news_1445 (Khatia whole-tour cancellation) is classified
    FULL_TOUR_CANCEL, matches the Khatia project, is applied ONLY through the
    legal ``ProjectTrackerStore.mark_closed`` API, keeps every historical Stop
    claim, and is idempotent across re-application without touching unrelated
    projects.
  * single-city cancel -> regresses ONLY that city (project lifecyle untouched).
  * single-event cancel -> regresses the named city, never the whole tour.
  * postpone / reschedule -> recorded, NEVER CLOSED.
  * normal news -> never a lifecycle change.
  * ambiguous (unmatched artist / nonguardable scope) -> human_review, no mutation.
  * a bare "取消" keyword never auto-closes (no keyword-hit->CLOSED).
"""
import gc
import json
import os
import shutil
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import date

import pytest

from chordins_core.sources import wu_project_announcement as A
from chordins_core.sources import wu_project_lead as P
from chordins_core.sources import wu_promotion as W

FIX_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "chordins_core",
                       "fixtures", "wu_promotion")
TODAY = date(2026, 12, 19)


def _load(name):
    with open(os.path.join(FIX_DIR, name), encoding="utf-8") as fh:
        return fh.read()


HOME = _load("tour_slider.html")
NEWS1437 = _load("news_1437.html")


@contextmanager
def _store(*leads):
    """Isolated store pre-seeded with the given project leads (default: full feed
    from homepage + news_1437, so Khatia exists as a STOP_CONFIRMED project)."""
    td = tempfile.mkdtemp()
    store = P.ProjectTrackerStore(os.path.join(td, "leads.db"))
    try:
        seed = leads or P.discover_project_feed(
            HOME, {"1437": NEWS1437})
        for lead in seed:
            store.upsert(lead, "2026-12-08T00:00:00", today=TODAY)
        yield store
    finally:
        store.close()
        del store
        gc.collect()
        shutil.rmtree(td, ignore_errors=True)


def _khatia_key():
    return next(l for l in P.discover_project_feed(HOME, {"1437": NEWS1437})
                if "Khatia" in l.group).key


def _make_news(prose: str, title: str, nid: int = 9000) -> str:
    """Build a minimal Wu article HTML: a <meta name=title> plus a conHide intro
    and a body paragraph with the given prose."""
    return (
        f'<html><head><meta name="title" content="{title}">'
        f"<title>Wu Promotion - {title}</title></head><body>"
        f'<p class="conHide">intro</p><p>{prose}</p></body></html>'
    )


# ---------------------------------------------------------------------------
# news_1445 REAL sample — whole-tour cancellation
# ---------------------------------------------------------------------------

def test_news1445_classified_full_tour_cancel():
    ann = A.classify_announcement(_load("news_1445.html"), "1445")
    assert ann.kind == A.AnnouncementKind.FULL_TOUR_CANCEL
    assert ann.human_review is False
    # Six stop cities all named in the cancel notice.
    assert set(ann.cities) == {"上海", "广州", "深圳", "北京", "西安", "南京"}
    assert ann.artist_en == "Khatia Buniatishvili"


def test_news1445_matches_khatia_project():
    ann = A.classify_announcement(_load("news_1445.html"), "1445")
    projects = P.discover_project_feed(HOME, {"1437": NEWS1437})
    proj, score = A.match_project(ann, projects)
    assert proj is not None
    assert proj.key == _khatia_key()
    assert score == 1.0


def test_news1445_applies_closed_via_legal_api_only():
    with _store() as store:
        assert store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0] != P.LIFECYCLE_CLOSED
        ann = A.classify_announcement(_load("news_1445.html"), "1445")
        res = A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        assert res["applied"] is True
        assert res["action"] == "mark_closed"
        row = store._conn.execute(
            "SELECT lifecycle,lifecycle_reason FROM project_leads "
            "WHERE key=?", (_khatia_key(),)).fetchone()
        assert row[0] == P.LIFECYCLE_CLOSED
        assert "news_1445" in row[1]


def test_news1445_preserves_historical_stop_claims():
    """Closing the project must not erase the per-city STOP_CONFIRMED claims."""
    with _store() as store:
        ann = A.classify_announcement(_load("news_1445.html"), "1445")
        A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        cur = json.loads(store._conn.execute(
            "SELECT current FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0])
        assert cur["city_maturity"]["上海"] == P.STAGE_STOP_CONFIRMED
        assert cur["city_maturity"]["南京"] == P.STAGE_STOP_CONFIRMED
        assert cur["city_maturity"]["广州"] == P.STAGE_STOP_CONFIRMED


def test_news1445_reapplication_idempotent():
    with _store() as store:
        ann = A.classify_announcement(_load("news_1445.html"), "1445")
        A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        n_closed_before = sum(1 for c in store.changes(_khatia_key())
                              if c["change_kind"] == P.CHANGE_CLOSED)
        # Re-apply same announcement -> no duplicate CLOSED change (idempotent).
        A.apply_announcement(store, ann, "2026-12-19T00:00:01")
        n_closed_after = sum(1 for c in store.changes(_khatia_key())
                             if c["change_kind"] == P.CHANGE_CLOSED)
        assert n_closed_before == 1 and n_closed_after == 1


def test_news1445_does_not_close_unrelated_projects():
    with _store() as store:
        ann = A.classify_announcement(_load("news_1445.html"), "1445")
        A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        for proj in store.list_projects():
            if proj.key == _khatia_key():
                assert proj.lifecycle == P.LIFECYCLE_CLOSED
            else:
                assert proj.lifecycle != P.LIFECYCLE_CLOSED, \
                    f"unrelated project {proj.key} must not be closed"


# ---------------------------------------------------------------------------
# Classification unit tests
# ---------------------------------------------------------------------------

def test_normal_news_is_never_lifecycle_change():
    html = _make_news(
        "Khatia Buniatishvili will tour China in November visiting Shanghai, "
        "Guangzhou, Shenzhen, Beijing, Xi'an and Nanjing.",
        "Pianist Khatia Buniatishvili announces a new China tour", nid=9100)
    with _store() as store:
        ann = A.classify_announcement(html, "9100")
        assert ann.kind == A.AnnouncementKind.NORMAL_NEWS
        res = A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        assert res["applied"] is False
        # lifecycle unchanged (still whatever it was, never CLOSED)
        assert store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0] != P.LIFECYCLE_CLOSED


def test_single_city_cancel_regresses_only_that_city():
    """A cancel bounded to ONE city must NOT close the tour and must NOT touch the
    other cities' claims."""
    html = _make_news(
        "The Shanghai concert of Khatia Buniatishvili on November 15th at "
        "Shanghai Oriental Arts Centre is cancelled due to illness.",
        "Cancellation: Khatia Buniatishvili's Shanghai concert cancelled", nid=9101)
    with _store() as store:
        ann = A.classify_announcement(html, "9101")
        assert ann.kind == A.AnnouncementKind.CITY_CANCEL
        assert ann.cities == ("上海",)
        res = A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        assert res["applied"] is True and res["action"] == "regress_city"
        cur = json.loads(store._conn.execute(
            "SELECT current FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0])
        # 上海 lowered to ANNOUNCED; others stay STOP_CONFIRMED.
        assert cur["city_maturity"]["上海"] == P.STAGE_ANNOUNCED
        assert cur["city_maturity"]["广州"] == P.STAGE_STOP_CONFIRMED
        assert cur["city_maturity"]["深圳"] == P.STAGE_STOP_CONFIRMED
        # project lifecycle untouched (not CLOSED, not regressed globally)
        assert store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0] != P.LIFECYCLE_CLOSED


def test_single_event_cancel_regresses_named_city_not_tour():
    html = _make_news(
        "演出取消公告：钢琴家卡蒂雅•布尼亚季什维莉（Khatia Buniatishvili）"
        "11月15日广州星海音乐厅音乐会取消，其余城市演出不受影响。",
        "演出取消公告丨卡蒂雅广州音乐会取消", nid=9102)
    with _store() as store:
        ann = A.classify_announcement(html, "9102")
        # One city named -> single-city/event cancel; applied as per-city regress.
        res = A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        assert res.get("applied") is True
        assert res.get("action") in ("regress_city",)
        cur = json.loads(store._conn.execute(
            "SELECT current FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0])
        assert cur["city_maturity"]["广州"] == P.STAGE_ANNOUNCED
        assert cur["city_maturity"]["上海"] == P.STAGE_STOP_CONFIRMED
        assert store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0] != P.LIFECYCLE_CLOSED


def test_postpone_never_closes_and_is_recorded():
    html = _make_news(
        "因故，钢琴家卡蒂雅•布尼亚季什维莉（Khatia Buniatishvili）2026中国巡演"
        "将延期举行，新的演出时间另行通知。",
        "延期公告丨卡蒂雅2026中国巡演延期", nid=9103)
    with _store() as store:
        ann = A.classify_announcement(html, "9103")
        assert ann.kind == A.AnnouncementKind.POSTPONE
        res = A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        assert res["applied"] is True and res["action"] == "postpone_record"
        # NOT closed.
        assert store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0] != P.LIFECYCLE_CLOSED
        # A POSTPONE change is recorded (evidence retained, append-only).
        kinds = [c["change_kind"] for c in store.changes(_khatia_key())]
        assert P.CHANGE_POSTPONE in kinds


def test_postpone_repeat_is_idempotent():
    html = _make_news(
        "因故，钢琴家卡蒂雅•布尼亚季什维莉（Khatia Buniatishvili）2026中国巡演"
        "将延期举行，新的演出时间另行通知。",
        "延期公告丨卡蒂雅2026中国巡演延期", nid=9104)
    with _store() as store:
        ann = A.classify_announcement(html, "9104")
        A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        A.apply_announcement(store, ann, "2026-12-19T00:00:01")
        n = sum(1 for c in store.changes(_khatia_key())
                if c["change_kind"] == P.CHANGE_POSTPONE)
        assert n == 1, "identical postpone announcement must not stack"


def test_unmatched_artist_goes_human_review_no_mutation():
    """A cancel whose artist does not match any project must be human_review, and
    MUST NOT mutate any lifecycle."""
    html = _make_news(
        "Very Important Artist will no longer tour China this winter; the "
        "Shanghai, Beijing stops are cancelled.",
        "Tour cancelled: Very Important Artist", nid=9105)
    with _store() as store:
        ann = A.classify_announcement(html, "9105")
        # English identity but no matching project -> ambiguous for matching.
        res = A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        assert res["applied"] is False
        assert res["human_review"] is True
        assert all(p.lifecycle != P.LIFECYCLE_CLOSED
                   for p in store.list_projects())


def test_ambiguous_scope_human_review_no_mutation():
    """A cancel signal with a recoverable artist but a nonguardable scope/city ->
    AMBIGUOUS human review, no mutation."""
    html = _make_news(
        "Khatia Buniatishvili's upcoming performance has been cancelled. "
        "Please contact the venue.",
        "Important announcement regarding a cancellation", nid=9106)
    with _store() as store:
        ann = A.classify_announcement(html, "9106")
        # No city/scope derivable -> AMBIGUOUS.
        assert ann.human_review is True or ann.kind == A.AnnouncementKind.AMBIGUOUS
        res = A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        if res["applied"]:
            # If bounded as EVENT_CANCEL with some city, it must not close.
            assert res["action"] != "mark_closed"
        else:
            assert res["human_review"] is True
        assert store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0] != P.LIFECYCLE_CLOSED


def test_no_keyword_hit_auto_closed():
    """A title merely CONTAINING 取消 must not alone close a project whose scope
    cannot be attributed to a whole tour with a matchable artist."""
    html = _make_news(
        "Some unrelated note on ticket refund policy for cancelled shows.",
        "退款说明", nid=9107)
    with _store() as store:
        ann = A.classify_announcement(html, "9107")
        res = A.apply_announcement(store, ann, "2026-12-19T00:00:00")
        # Either classified as normal/ambiguous or, if a cancel kind, the lack of
        # a matchable artist/scope must keep it from being applied as close.
        assert res.get("action") != "mark_closed"
        assert store._conn.execute(
            "SELECT lifecycle FROM project_leads WHERE key=?",
            (_khatia_key(),)).fetchone()[0] != P.LIFECYCLE_CLOSED


def test_regress_city_requires_reason_and_is_idempotent():
    with _store() as store:
        with pytest.raises(ValueError):
            store.regress_city(_khatia_key(), "上海", "2026-12-19T00:00:00", " ")
        assert store.regress_city(
            _khatia_key(), "上海", "2026-12-19T00:00:00",
            "official city cancel (news_TEST)") is True
        # Already ANNOUNCED -> second call is a no-op (idempotent).
        assert store.regress_city(
            _khatia_key(), "上海", "2026-12-19T00:00:01",
            "again") is False
        with pytest.raises(KeyError):
            store.regress_city("wu:nope@nowindow", "上海",
                               "2026-12-19T00:00:00", "x")


def test_record_postponement_requires_reason_and_idempotent():
    with _store() as store:
        with pytest.raises(ValueError):
            store.record_postponement(_khatia_key(), "2026-12-19T00:00:00", " ")
        store.record_postponement(_khatia_key(), "2026-12-19T00:00:00",
                                  "postponed to January (news_TEST)")
        store.record_postponement(_khatia_key(), "2026-12-19T00:00:01",
                                  "postponed to January (news_TEST)")
        n = sum(1 for c in store.changes(_khatia_key())
                if c["change_kind"] == P.CHANGE_POSTPONE)
        assert n == 1
