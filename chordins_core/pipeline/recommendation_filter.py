"""M4-S3-S1 — first product recommendation filter (pure read layer).

This module turns an already-recommendable event (``events.is_recommendable=1``,
the M4-S2 read path) into a product-facing decision:

    recommendation_status ::= INCLUDED | OUTSIDE_WINDOW | NEEDS_REVIEW | CROSSOVER_REVIEW
    review_reason         ::= human-readable explanation (None when not needed)
    ticket_label          ::= display label for the ticket_status
    ticket_saleable       ::= True only when ticket_status == ON_SALE

Design constraints (M4-S3-S1 task §5):
  * PURE read layer — never writes back ``music_scope``, ``data_status`` or
    ``is_recommendable``; never mutates the input event; never touches the
    SQLite projection or the authoritative NDJSON.
  * Does NOT change Event Schema V1.1, Frozen Core 7/7, M2/M3 frozen assets or
    any validated M4-S2 implementation.
  * Does NOT modify the classifier — it reuses ``classify``'s frozen classical
    word sets read-only for *conflict* detection only (see ``_CLASSICAL_COUNTER``).
  * No generic artist blacklist, no ranking, no cross-source merge, no write-back.

Product rules applied here (approved first version, see M4-S3-S0):
  1. Base eligibility is already satisfied upstream (is_recommendable=1).
  2. Window is the event-city local date from today to day+30, inclusive.
  3. UNKNOWN ticket stays in the main list, labelled 票务未知.
  4. FREE_RESERVATION is labelled 需预约 and is NOT in the on-sale subset.
  5. ON_SALE is labelled 来源报告可售 (source-reported, no live-stock promise).
  6. SOLD_OUT / NOT_ON_SALE / CLOSED stay out of the on-sale subset but keep
     their event identity (they are still a valid classical-repertoire event).
  7. A crossover artist name alone only raises a manual-review flag, never an
     automatic exclusion.
  8. Only artist-hit + explicit pop/golden/repertoire-crossover content evidence
     together produce CROSSOVER_REVIEW (held back from the default classical list).
  9. Missing program or conflicting evidence -> NEEDS_REVIEW, never an automatic
     crossover judgement.
"""
from __future__ import annotations

from datetime import date, datetime, timezone, timedelta
from typing import Optional

from chordins_core.pipeline.classify import CLASSICAL_COMPOSERS, CLASSICAL_FORM_WORDS

# 30-day window, inclusive of both today and day+30 (approved first version).
WINDOW_DAYS = 30

# Centralized city -> IANA timezone mapping. All currently wired China sources
# (SZYYT, GSO/Xinghai, Wu, SSO/SHOAC/LeYou, NCPA/北京音乐厅, SZBO, SZDJY...) emit a
# mainland-China city that observes China Standard Time. Extending this table is
# an owner decision; an unknown city is treated as NEEDS_REVIEW, never guessed.
CITY_TZ: dict[str, str] = {
    "深圳": "Asia/Shanghai",
    "广州": "Asia/Shanghai",
    "上海": "Asia/Shanghai",
    "北京": "Asia/Shanghai",
    "南京": "Asia/Shanghai",  # R1 (2026-12-09, owner 决策)
    "天津": "Asia/Shanghai",  # R1-E (2026-12-09, owner 决策)
    "香港": "Asia/Hong_Kong",  # R2 (2026-12-10, owner 决策) — Hong Kong is UTC+8.
                              # Asia/Hong_Kong is the correct IANA zone (not Asia/Shanghai).
    "杭州": "Asia/Shanghai",  # ZJSO (2026-12-15, owner 决策) — 浙江交响乐团 (Hangzhou).
    "西安": "Asia/Shanghai",  # Xi'an SnPAC (本阶段, owner 决策) — 陕西大剧院/西安音乐厅票务.
    "厦门": "Asia/Shanghai",  # 厦门爱乐/闽南大戏院 (本阶段, owner 决策).
    "无锡": "Asia/Shanghai",  # Wuxi (2026-12-18, owner 决策) — 无锡交响乐团 + 保利场馆矩阵.
    "武汉": "Asia/Shanghai",  # Wuhan 琴台大剧院/音乐厅 (M7-WH-R 2026-12-20) — 保利 platform-backend.
    "重庆": "Asia/Shanghai",  # Chongqing 重庆大剧院 (M7-CQD-R 2026-12-20, owner 决策) — 保利 platform-backend.
    "温州": "Asia/Shanghai",  # Wenzhou 温州大剧院 (M7-NCW-Z-R 2026-12-20, owner 决策) — 保利 platform-backend.
    "成都": "Asia/Shanghai",  # Chengdu 成都城市音乐厅 (M7-CDC-H 2026-12-21, owner 决策) — cdcsyyt.com (Nuxt SSR + fanzhi API).
}

# First-batch crossover pop artists, explicitly scoped by the approved product
# rules: Maxim and Richard Clayderman plus their confirmed CN/EN spellings.
# This is the manually curated starter set (M4-S3-S0 §7.5); expanding it is an
# owner decision. Matching is substring-based over performers/title/program and
# only ever triggers review — never an automatic exclusion.
CROSSOVER_ARTISTS: dict[str, frozenset[str]] = {
    "maxim-mrvica": frozenset({"Maxim", "Maksim", "马克西姆"}),
    "richard-clayderman": frozenset({
        "Richard Clayderman", "Clayderman",
        "理查德·克莱德曼", "理查德克莱德曼", "克莱德曼",
    }),
}

# Explicit pop / golden-song / crossover *content* evidence. Deliberately NOT
# generic words such as 钢琴, 影视音乐 or 协奏曲 (M4-S3-S0 §4): a bare format or
# film-music word is never enough to judge crossover.
CROSSOVER_CONTENT_WORDS: tuple[str, ...] = (
    "流行", "金曲", "流行歌曲", "演唱会", "串烧", "跨界",
)

# Classical *counter*-evidence used only to detect a conflicting program (both
# crossover and serious-classical repertoire present -> NEEDS_REVIEW). Reused
# read-only from the frozen classifier so we don't duplicate a trust boundary.
# Note: bare instruments (钢琴/小提琴...) are intentionally excluded — a crossover
# artist often has 钢琴 in their own name/title, so it is not conflict evidence.
_CLASSICAL_COUNTER: tuple[str, ...] = tuple(CLASSICAL_COMPOSERS) + tuple(CLASSICAL_FORM_WORDS)

RECOMMENDATION_STATUS_CHOICES = frozenset({
    "INCLUDED", "OUTSIDE_WINDOW", "NEEDS_REVIEW", "CROSSOVER_REVIEW",
})


# ---- Ticket labels ----------------------------------------------------------

_TICKET_LABELS = {
    "ON_SALE": "来源报告可售",
    "UNKNOWN": "票务未知",
    "FREE_RESERVATION": "需预约",
    "SOLD_OUT": "已售罄",
    "NOT_ON_SALE": "未开售",
    "CLOSED": "已关闭",
}


def ticket_label(status: Optional[str]) -> str:
    """Human-readable label for a ticket_status (falls back to 未知)."""
    if not status:
        return _TICKET_LABELS["UNKNOWN"]
    return _TICKET_LABELS.get(status, "未知")


def is_saleable(status: Optional[str]) -> bool:
    """Whether the record is in the explicit on-sale subset.

    Product rules: only a source-reported ON_SALE counts. FREE_RESERVATION is a
    separate 需预约 state, NOT on-sale (rule 4). SOLD_OUT / NOT_ON_SALE / CLOSED
    are excluded from the subset (rule 6) without deleting the event identity.
    """
    return status == "ON_SALE"


# ---- Local "today" ----------------------------------------------------------

def local_today(city: Optional[str], now: Optional[datetime] = None) -> date:
    """Today's date in the event city's timezone.

    All current China cities map to Asia/Shanghai (China Standard Time, UTC+8,
    no DST). ``now`` is injectable for deterministic tests; defaults to the
    machine's current time (interpreted in the city tz, never the machine-local
    wall clock date).

    ``zoneinfo``/``tzdata`` may be absent in the environment; Asia/Shanghai has
    a fixed UTC+8 offset with no DST transitions, so we fall back to that fixed
    offset rather than fail. (If a future city with DST is added, the mapping
    must be revisited.)"""
    tz_name = CITY_TZ.get((city or "").strip())
    if tz_name is None:
        raise ValueError(f"unknown city timezone: {city!r}")
    base = now if now is not None else datetime.now()
    try:
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = timezone(timedelta(hours=8))  # Asia/Shanghai = UTC+8, no DST
    return base.astimezone(tz).date()


# ---- Crossover evaluation ---------------------------------------------------

def _clean(value: Optional[str]) -> str:
    return "" if value is None else str(value).strip()


def _evaluate_crossover(event: dict) -> tuple[str, Optional[str]]:
    """Crossover decision for an in-window event (assumes city+date already ok).

    Returns (recommendation_status, review_reason)."""
    title = _clean(event.get("event_name"))
    program = _clean(event.get("program"))
    performers = _clean(event.get("performers"))

    artist_hits = [
        eid for eid, aliases in CROSSOVER_ARTISTS.items()
        if any(alias in f"{performers} {title} {program}" for alias in aliases)
    ]
    if not artist_hits:
        return "INCLUDED", None

    # Artist hit -> need repertoire (program) evidence before judging crossover.
    if not program:
        return "NEEDS_REVIEW", "艺人命中但节目缺失，待人工复核"

    eval_text = f"{program} {title}"
    has_crossover = any(w in eval_text for w in CROSSOVER_CONTENT_WORDS)
    has_classical = any(w in eval_text for w in _CLASSICAL_COUNTER)

    if has_crossover and has_classical:
        # Both pop-crossover and serious-classical repertoire present -> the
        # program is internally conflicting; do not auto-judge (rule 9).
        return "NEEDS_REVIEW", "艺人命中且节目证据冲突，待人工复核"
    if has_crossover:
        # Double evidence: artist + explicit pop/crossover content (rule 8).
        return "CROSSOVER_REVIEW", "艺人+节目双证据命中跨界，暂缓默认推荐"
    # Artist name alone raised a manual-review flag; content does not confirm
    # crossover, so the event stays in the classical list (rule 7).
    return "INCLUDED", "艺人单独命中，待人工复核"


# ---- Top-level classifier ---------------------------------------------------

def classify(event: dict, today: date) -> dict:
    """Apply the product filter to a single event row.

    ``event`` must be an M4-S2-style row dict with at least: event_date, city,
    event_name, program, performers, ticket_status. ``today`` is the event-city
    local date (see ``local_today``). Returns a dict that never mutates input:
      recommendation_status, review_reason, ticket_label, ticket_saleable.
    """
    result = {
        "recommendation_status": None,
        "review_reason": None,
        "ticket_label": ticket_label(event.get("ticket_status")),
        "ticket_saleable": is_saleable(event.get("ticket_status")),
    }

    # 1) Date + city validity -> NEEDS_REVIEW on any unknown (rule: unknown
    #    city / missing / illegal date go to NEEDS_REVIEW).
    date_raw = _clean(event.get("event_date"))
    try:
        event_date = date.fromisoformat(date_raw)
    except (TypeError, ValueError):
        result["recommendation_status"] = "NEEDS_REVIEW"
        result["review_reason"] = "日期缺失或非法"
        return result

    city = _clean(event.get("city"))
    if city not in CITY_TZ:
        result["recommendation_status"] = "NEEDS_REVIEW"
        result["review_reason"] = "未知城市"
        return result

    # 2) Window check (today .. today+30 inclusive).
    if not (today <= event_date <= today + timedelta(days=WINDOW_DAYS)):
        result["recommendation_status"] = "OUTSIDE_WINDOW"
        return result

    # 3) Crossover / manual-review decision.
    status, reason = _evaluate_crossover(event)
    result["recommendation_status"] = status
    result["review_reason"] = reason
    return result


def filter_recommendations(rows: list[dict], today: date) -> list[dict]:
    """Enrich a list of M4-S2 recommendable event rows with product-fields.

    Pure: each output is a new dict; the input rows and any downstream
    SQLite/NDJSON are untouched."""
    enriched = []
    for row in rows:
        out = dict(row)
        out.update(classify(row, today))
        enriched.append(out)
    return enriched
