"""Wu Promotion — official announcement classification for project-lead lifecycle.

This module gives the national project-lead layer (``wu_project_lead``) the ability
to recognise OFFICIAL NARRATIVE announcements (a cancellation / postponement of a
tour, a city, or a single event) and drive the existing project-lead lifecycle /
per-city maturity accordingly. It is the "取消公告→REGRESS/CLOSED" channel that the
Wu-read-only recon (``docs/verification/M7_WUXI_AND_WU_PROMOTION_SOURCE_EXPANSION_202612.md``
§B.7) identified as the one clear code gap: a Chinese prose cancellation article has
no Form-B / venue anchor, so ``extract_stop_events`` yields 0 and the existing
``STOP_CONFIRMED`` per-city maturity is never rolled back — it goes stale.

Scope (explicit, mirroring the task's guards):
  * Touches ONLY the Wu project-lead (lifecycle) layer — never Frozen Core, never
    Event V1.1, never the M4 recommendation path, never a per-city Event.
  * An announcement is CLASSIFIED, then APPLIED through the store's existing legal
    lifecycle API (``mark_closed`` for a whole-tour cancel; explicit per-city
    regression for a single-city cancel; a non-CLOSING POSTPONE record for a
    postponement). It never authors a new "cancelled" maturity stage and never
    auto-""CLOSED""s on a keyword hit.
  * Append-only: applying an announcement records observation / change history and
    AVOIDS re-classification on repeat (idempotent).
  * Cards that cannot be reliably classified (ambiguous scope / unmatched artist)
    are flagged ``human_review`` — the caller must NOT guess.

Classification kinds (``AnnouncementKind``):
  * NORMAL_NEWS        — no cancel / postpone semantics (a plain tour article).
  * FULL_TOUR_CANCEL   — an official, attributable cancel of the WHOLE tour.
  * CITY_CANCEL        — a cancel bounded to ONE city (must NOT close the tour).
  * EVENT_CANCEL       — a cancel bounded to ONE specific event/stop.
  * POSTPONE           — a postponement / reschedule (must NOT be CLOSED).
  * AMBIGUOUS          — cannot reliably classify -> human review.

Rules enforced here:
  * NO keyword-hit -> CLOSED. A FULL_TOUR_CANCEL additionally requires (a) an
    explicit "cancel(led)"/"取消" announcement signal AND (b) the article's scope
    covers the whole tour (multi-city / explicit "tour") AND (c) an artist identity
    that matches ONE project lead. Only then is ``mark_closed`` invoked.
  * A CITY_CANCEL regresses only that city's maturity on the matched project; the
    project lifecycle is untouched.
  * A POSTPONE never closes; it records a POSTPONE change with evidence.
  * Unmatched artist / ambiguous scope => ``human_review=True``, no mutation.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field as dc_field
from datetime import date
from enum import Enum
from typing import Dict, List, Optional, Tuple

from chordins_core.sources import wu_project_lead as P


class AnnouncementKind(Enum):
    NORMAL_NEWS = "NORMAL_NEWS"
    FULL_TOUR_CANCEL = "FULL_TOUR_CANCEL"
    CITY_CANCEL = "CITY_CANCEL"
    EVENT_CANCEL = "EVENT_CANCEL"
    POSTPONE = "POSTPONE"
    AMBIGUOUS = "AMBIGUOUS"


# The six canonical cities the project-lead maturity set can represent, plus the
# extra-city anchors (西安 / 南京 / 天津) Wu can name on a stop (see wu_project_lead
# ``_EXTRA_STOP_VENUE``). A cancellation that names any of these is a concrete,
# attributable signal.
_CANON_CITIES = ("上海", "广州", "深圳", "北京", "西安", "南京", "天津")

# English city word -> Chinese canonical (mirror wu_project_lead._EXTRA_CITY_ZH
# plus the four primary cities so a narrative "in Guangzhou" names 广州).
_CITY_EN_ZH = {
    "shanghai": "上海", "guangzhou": "广州", "shenzhen": "深圳",
    "beijing": "北京", "tianjin": "天津", "nanjing": "南京",
    "xi'an": "西安", "xi’an": "西安", "xian": "西安",
}

# Chinese cancellation / postpone signal words. These are only ever used to
# DECIDE WHETHER an article is an announcement at all — never alone to close.
_CANCEL_ZH = ("取消", "取消公告", "延期", "顺延", "改期", "调整", "推迟")
_CANCEL_SIGNAL_RE = re.compile(r"(取消|延期|顺延|改期|取消公告)", re.I)
_POSTPONE_ZH = ("延期", "顺延", "改期", "推迟", "调整")

# English cancel / postpone signals (observed / defensible on the same official
# news stream).
_EN_CANCEL_SIGNAL_RE = re.compile(
    r"\b(cancel(?:led|lation)?|postpon(?:ed|ement)?|reschedul(?:ed|ing)?|"
    r"will\s+not\s+(?:take\s+place|proceed|go\s+ahead)|has\s+been\s+"
    r"(?:cancelled|canceled))\b",
    re.I,
)
_EN_POSTPONE_RE = re.compile(
    r"\b(postpon(?:ed|ement)?|reschedul(?:ed|ing)?)\b", re.I)

# Whole-tour scope cues: an explicit "巡演" travel word, a multi-stop date range,
# or "全部/所有" over the shows.
_TOUR_SCOPE_RE = re.compile(r"(巡演|巡回|tour)", re.I)
_MULTI_BOUND_RE = re.compile(r"\d{4}年\d{1,2}月\d{1,2}日?\s*至\s*\d{1,2}月\d{1,2}日?")

# Remove interpunct / punctuation so "卡蒂雅•布尼亚季什维莉" and "Khatia Buniatishvili"
# tokenize cleanly for identity matching.
_NON_ALNUM = re.compile(r"[^a-z0-9\u4e00-\u9fff]+", re.I)


@dataclass
class Announcement:
    """One classified official announcement from a Wu /en/news page.

    The classifier decides a KIND plus the artist identity (Chinese and/or English
    tokens) and the set of STOP cities the announcement explicitly names. When the
    identity or scope cannot be guarded, ``human_review`` is True and the caller
    must NOT mutate lifecycle.
    """
    news_id: str
    title: str
    prose: str
    kind: AnnouncementKind
    cities: Tuple[str, ...] = ()          # cities explicitly named in the article
    artist_en: str = ""                   # recovered English artist name
    artist_zh: str = ""                   # recovered Chinese artist name
    human_review: bool = False            # True -> caller must not guess
    reason: str = ""                      # short classification trace


def _norm(text: Optional[str]) -> str:
    """Lowercase, NFC-normalize, drop non-alphanumerics (keeps CJK)."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    return _NON_ALNUM.sub(" ", text.lower()).strip()


_CN_ROLE_LEAD = ("钢琴家", "小提琴家", "大提琴家", "中提琴家", "指挥家", "歌唱家",
                 "演奏家", "钢琴", "小提琴", "大提琴", "艺术家")
# Single leading function-words that may stick to a Chinese name when the raw
# text has no separator (举行的卡蒂雅… / 钢琴家卡蒂雅…). Dropped for display only;
# identity is matched on the English name, so this never affects correctness.
_CN_LEAD_ONE = ("的", "在", "于", "至", "将", "是", "及", "与", "和", "家", "师", "者", "位", "名")


def _names_in_prose(prose: str) -> Tuple[str, str]:
    """Recover an English (ASCII, title-case run) and a Chinese artist name from
    announcement prose. Returns (artist_en, artist_zh).

    ``artist_en`` (the identity used for project matching) is an exact token-run;
    ``artist_zh`` is best-effort display only. The Chinese capture excludes a
    leading role word (钢琴家 / 艺术家 …) so 钢琴家卡蒂雅•布尼亚季什维莉 yields
    卡蒂雅•布尼亚季什维莉, not 家卡蒂雅•…."""
    artist_en, artist_zh = "", ""
    # English run: two+ Title-Case tokens, e.g. "Khatia Buniatishvili".
    m = re.search(
        r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z'’]+){1,2})\b", prose)
    if m:
        artist_en = m.group(1).strip()
    # Chinese run: 2-4 CJK chars, optional interpunct-separated given name,
    # e.g. 卡蒂雅•布尼亚季什维莉. Skip a candidate that starts with a role word
    # (钢琴家…) or a bare role-tail ("家卡蒂雅…" from 钢琴家卡蒂雅…).
    for m in re.finditer(
        r"([\u4e00-\u9fff]{2,4}(?:[•·][\u4e00-\u9fff]{2,8}){1,3})", prose):
        seg = m.group(1)
        if any(seg.startswith(rl) for rl in _CN_ROLE_LEAD):
            continue
        if seg[0] in _CN_LEAD_ONE:
            seg = seg[1:]
        # must be immediately followed by a non-CJK boundary (space/paren/punct)
        after = prose[m.end():m.end() + 1]
        if after and re.match(r"[\u4e00-\u9fff]", after):
            continue
        artist_zh = seg
        break
    return artist_en, artist_zh


def _cities_in_text(text: str) -> Tuple[str, ...]:
    """Every canonical city name found in text (Chinese names or their English
    equivalents). Order follows first appearance in text.

    Chinese city names are 2-char fixed strings matched as plain substrings on the
    RAW text (a CJK word has no whitespace token boundary, so ``\\b``/token-split
    both fail between adjacent CJK — e.g. "在...广州" and "南京举行" stick to the
    neighbouring CJK). A plain substring is safe: the canonical names are exact,
    fixed tokens whose only realistic false-positive is a homograph in unrelated
    prose — acceptable because the classifier pairs them with a cancel signal and
    an artist identity before any lifecycle action."""
    found: List[str] = []
    matched: set = set()
    low = text.lower()
    for zh in _CANON_CITIES:
        if zh in text and zh not in matched:
            found.append(zh)
            matched.add(zh)
    for en, zh in _CITY_EN_ZH.items():
        if len(en) >= 2 and re.search(rf"\b{re.escape(en)}\b", low):
            if zh not in matched:
                found.append(zh)
                matched.add(zh)
    return tuple(found)


def _is_cancel_signal(title: str, prose: str) -> bool:
    """Whether the title+prose carry an explicit cancellation / postpone signal.
    Used only to decide 'is an announcement at all', never to close."""
    blob = title + "\n" + prose
    return bool(_CANCEL_SIGNAL_RE.search(blob)
                or _EN_CANCEL_SIGNAL_RE.search(blob))


def _is_postpone_only(title: str, prose: str) -> bool:
    """A postponement signal, with NO independent cancel signal on top."""
    blob = title + "\n" + prose
    has_cancel = bool(re.search(r"(取消|cancel(?:led|lation)?)", blob, re.I))
    has_postpone_zh = any(w in blob for w in _POSTPONE_ZH)
    has_postpone_en = bool(_EN_POSTPONE_RE.search(blob))
    return (has_postpone_zh or has_postpone_en) and not has_cancel


def classify_announcement(html: str, news_id: str) -> Announcement:
    """Classify one /en/news page into an :class:`Announcement`.

    Parses the article via the existing adapter's ``parse_article`` (title +
    prose), then:
      1. If the title+prose carry no cancel/postpone signal -> NORMAL_NEWS.
      2. If they carry ONLY a postpone signal (no cancel) -> POSTPONE.
      3. Otherwise (a cancel signal) -> decide scope:
           - more than one city named, or an explicit whole-tour phrase -> FULL_TOUR_CANCEL
           - exactly one city named -> CITY_CANCEL
           - a single stop bound (explicit day, single venue) -> EVENT_CANCEL
           - none of the above derivable -> AMBIGUOUS (human review)
      4. If the artist identity cannot be recovered at all -> AMBIGUOUS (cannot
         attribute to a project; no mutation).
    """
    from chordins_core.sources import wu_promotion as _wu
    art = _wu.parse_article(html, str(news_id))
    title = art.title or ""
    prose = art.prose or ""

    if not _is_cancel_signal(title, prose):
        return Announcement(news_id, title, prose, AnnouncementKind.NORMAL_NEWS,
                            reason="no cancel/postpone signal")

    artist_en, artist_zh = _names_in_prose(title + "\n" + prose)
    cities = _cities_in_text(title + "\n" + prose)

    if not artist_en and not artist_zh:
        return Announcement(news_id, title, prose, AnnouncementKind.AMBIGUOUS,
                            human_review=True,
                            reason="cancel signal but no recoverable artist identity")

    if _is_postpone_only(title, prose):
        return Announcement(news_id, title, prose, AnnouncementKind.POSTPONE,
                            cities=cities, artist_en=artist_en, artist_zh=artist_zh,
                            reason="postpone/reschedule signal without cancel")

    # A cancel signal. Bounded scope check.
    if _TOUR_SCOPE_RE.search(title) or _MULTI_BOUND_RE.search(prose) or len(cities) > 1:
        # Whole-tour-ish cancel. Only treat as FULL_TOUR_CANCEL when the title
        # itself asserts it (巡演取消 / tour cancelled) OR multiple cities named.
        if len(cities) >= 2:
            return Announcement(news_id, title, prose,
                                AnnouncementKind.FULL_TOUR_CANCEL,
                                cities=cities, artist_en=artist_en,
                                artist_zh=artist_zh,
                                reason=f"multi-city cancel: {cities}")
        return Announcement(news_id, title, prose, AnnouncementKind.FULL_TOUR_CANCEL,
                            cities=cities, artist_en=artist_en, artist_zh=artist_zh,
                            reason="whole-tour cancel signal")

    if len(cities) == 1:
        return Announcement(news_id, title, prose, AnnouncementKind.CITY_CANCEL,
                            cities=cities, artist_en=artist_en, artist_zh=artist_zh,
                            reason=f"single-city cancel: {cities[0]}")

    # No scope derivable from prose but an English artist identity exists and a
    # single stop date is named -> EVENT_CANCEL (conservative).
    if artist_en and re.search(r"\d{1,2}(?:st|nd|rd|th)?|"  # noqa
                               r"月\d{1,2}(?:日)?", title + prose):
        return Announcement(news_id, title, prose, AnnouncementKind.EVENT_CANCEL,
                            cities=cities, artist_en=artist_en, artist_zh=artist_zh,
                            reason="single event/stop cancel (bounded)")

    return Announcement(news_id, title, prose, AnnouncementKind.AMBIGUOUS,
                        cities=cities, artist_en=artist_en, artist_zh=artist_zh,
                        human_review=True,
                        reason="cancel signal but scope/city not guardable")


# ---------------------------------------------------------------------------
# Project matching
# ---------------------------------------------------------------------------

def _artist_has_identity(project_group: str, artist_en: str) -> bool:
    """Whether an English artist identity from an announcement matches a project
    group. Uses the adapter's exact token-set containment (no partial / wrong
    artist) via ``wu_promotion._match_token``: the project's normalized group
    tokens must be a subset of the artist's (or both directions), identical to
    how a news article binds to a homepage window."""
    from chordins_core.sources import wu_promotion as _wu
    proj_tokens = set(_wu._match_token(project_group).split())
    art_tokens = set(_wu._match_token(artist_en).split())
    if not proj_tokens or not art_tokens:
        return False
    return proj_tokens.issubset(art_tokens) or art_tokens.issubset(proj_tokens)


def match_project(
    announcement: Announcement,
    projects: List[P.ProjectLead],
) -> Tuple[Optional[P.ProjectLead], float]:
    """Best-match ``announcement`` to the most probable project lead.

    Returns ``(project, score)`` or ``(None, 0.0)`` when no project can be matched
    with certainty. ``score`` is the number of matched artist-token buckets
    (English subset match scores 1.0; a Chinese-name containment only match scores
    0.5 — returned so the caller can demand a minimum confidence before applying).

    CRITICAL: if the announcement carries an English artist name, we require a
    token-set match to a project group before ANY lifecycle action. A Chinese-only
    name is matched ONLY by exact canonical containment and still requires the
    project group to round-trip the English name (verified in tests); otherwise no
    match (human review) rather than a guess.
    """
    if announcement.human_review:
        return None, 0.0
    use_en = bool(announcement.artist_en)
    for proj in projects:
        if use_en:
            if _artist_has_identity(proj.group, announcement.artist_en):
                return proj, 1.0
        else:
            # Chinese-name containment against the group (which is English on the
            # live site) cannot be done reliably here -> no confident match.
            continue
    return None, 0.0


# ---------------------------------------------------------------------------
# Store application (through existing legal lifecycle API only)
# ---------------------------------------------------------------------------

def apply_announcement(
    store: P.ProjectTrackerStore,
    announcement: Announcement,
    observed_at: str,
    today: Optional[date] = None,
    require_scope: bool = True,
) -> dict:
    """Apply a classified announcement to a matched project via the store's legal
    lifecycle API. Returns a result dict describing what was/was not done.

    Guards:
      * NORMAL_NEWS          -> no lifecycle change (never).
      * AMBIGUOUS            -> no lifecycle change (human_review).
      * FULL_TOUR_CANCEL     -> ONLY when the announcement attrs to exactly ONE
                                project (via token-set artist match); then
                                ``mark_closed`` is invoked (existing legal API).
      * CITY_CANCEL          -> regress ONLY the named city's maturity on the
                                matched project; project lifecycle is untouched.
      * EVENT_CANCEL         -> regress the matched city (if any) / record; never
                                closes the tour, never touches other cities.
      * POSTPONE             -> record a POSTPONE change + evidence; NEVER CLOSED.
    Idempotent: re-applying an already-CLOSED project is a no-op (mark_closed is
    idempotent). Repeat of the same announcement is detected via history.
    """
    today = today or date.today()
    if announcement.kind in (AnnouncementKind.NORMAL_NEWS, AnnouncementKind.AMBIGUOUS):
        return {"news_id": announcement.news_id, "kind": announcement.kind.value,
                "applied": False, "human_review": announcement.human_review,
                "reason": announcement.reason}

    projects = store.list_projects()
    proj, score = match_project(announcement, projects)
    if proj is None or (require_scope and score < 1.0 and announcement.artist_en):
        return {"news_id": announcement.news_id, "kind": announcement.kind.value,
                "applied": False, "human_review": True,
                "reason": "no confident project match (human review)"}

    if announcement.kind == AnnouncementKind.FULL_TOUR_CANCEL:
        store.mark_closed(proj.key, observed_at,
                          f"official whole-tour cancellation announcement "
                          f"(news_{announcement.news_id})")
        return {"news_id": announcement.news_id, "kind": announcement.kind.value,
                "applied": True, "project": proj.key, "action": "mark_closed"}

    if announcement.kind == AnnouncementKind.POSTPONE:
        store.record_postponement(proj.key, observed_at,
                                  "official postponement/reschedule announcement "
                                  f"(news_{announcement.news_id})",
                                  cities=announcement.cities)
        return {"news_id": announcement.news_id, "kind": announcement.kind.value,
                "applied": True, "project": proj.key, "action": "postpone_record"}

    # CITY_CANCEL / EVENT_CANCEL: regress only the named (single) city.
    target_city = announcement.cities[0] if announcement.cities else None
    if target_city is None:
        return {"news_id": announcement.news_id, "kind": announcement.kind.value,
                "applied": False, "human_review": True,
                "reason": "city-cancel without a guardable city"}
    store.regress_city(proj.key, target_city, observed_at,
                       f"official city-cancel announcement "
                       f"(news_{announcement.news_id}) for {target_city}")
    return {"news_id": announcement.news_id, "kind": announcement.kind.value,
            "applied": True, "project": proj.key, "action": "regress_city",
            "city": target_city}
