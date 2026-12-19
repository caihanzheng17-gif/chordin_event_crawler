"""Wu Promotion — national tour PROJECT-LEAD discovery & per-city maturity tracking.

This is the national-project layer that DP builds ON TOP of the existing Wu
Promotion adapter (``sources/wu_promotion.py``), which turns one /en/news/{id}
page into per-city **stop Events** (上海 strict + 广州/深圳 permissive, V1.5-B4-S1).

The task asks us to separate the *national tour project* (a tour of an
artist/ensemble across China, e.g. "Kirill Gerstein China Tour", with a date
window) from the *per-city concrete stops* (which must be confirmed by positive
evidence before they become Events). This module is that separation:

  * It DISCOVERS national tour projects — from the homepage "Tour Dates" slider
    (``parse_homepage_windows``, ~24 windows on the live site) and from the
    /en/news index articles (``parse_news_index``), the same read-only discovery
    surfaces the adapter already parses.
  * A project lead is **NEVER an Event**: it is recorded to a purpose-built
    project-lead SQLite (its OWN schema — it does not touch Event V1.1, the core
    SQLite schema, the recommendation path, or any Frozen Core file).
  * Per-city maturity is tracked INDEPENDENTLY per project: whether a given city
    has only an announcement (``ANNOUNCED``) or a positively-confirmed stop
    (``STOP_CONFIRMED``). A stop is confirmed ONLY by asking the existing
    adapter's ``extract_stop_events`` (which emits a candidate only on positive
    evidence — a venue-anchored day or a permissive GZ/SZ city+day) — never
    guessed.
  * The concrete per-city Events themselves still go through the existing
    ``run_wu_promotion.py`` path unchanged; this module reuses the confirmation
    *signal*, not the Event construction, so a project lead stays a lead.

Boundaries (explicit, mirroring the task constraints):
  * NO new national-source adapter, NO cross-source merge, NO recommendation
    change, NO Frozen-Core / Event / SQLite-schema modification.
  * A project lead is NEVER written into an audit run_meta / observation stream
    and NEVER becomes queried by the M4 recommendation path.
  * We never fabricate a window, a city, or a maturity for a project: an
    article whose group cannot be matched to a homepage window is recorded as an
    announced project WITHOUT a window (``window_start``/``window_end`` stay
    None), and a city is confirmed only when the adapter's stop extraction
    actually yields that city on real evidence.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from dataclasses import dataclass, field as dc_field
from datetime import date, datetime
from typing import Dict, List, Optional, Tuple

from chordins_core.sources import wu_promotion as _wu


# ---------------------------------------------------------------------------
# Maturity stages (per project, per city) — conservative, never guessed.
# ---------------------------------------------------------------------------
STAGE_UNKNOWN = "UNKNOWN"            # city not mentioned for this project (not stored)
STAGE_ANNOUNCED = "ANNOUNCED"        # project announced; no positively-confirmed stop for this city yet
STAGE_STOP_CONFIRMED = "STOP_CONFIRMED"  # a stop for this city is confirmed by adapter stop-extraction evidence


# ---------------------------------------------------------------------------
# Project lifecycle states (P1, v3 plan)
# ---------------------------------------------------------------------------
LIFECYCLE_ACTIVE = "ACTIVE"          # verifiable recent actual activity evidence
LIFECYCLE_INACTIVE = "INACTIVE"      # no recent activity, but no explicit end evidence
LIFECYCLE_CLOSED = "CLOSED"          # explicit end / withdrawal / cancellation evidence only

# lifecycle_origin: NEW (first-seen new project) / MIGRATED (legacy project) / REOPENED
ORIGIN_NEW = "NEW"
ORIGIN_MIGRATED = "MIGRATED"
ORIGIN_REOPENED = "REOPENED"


# ---------------------------------------------------------------------------
# Per-city per-round observation kinds (P1, v3 plan) — "what we observed this
# round" is SEPARATE from maturity (which only changes on compare-and-write).
# ---------------------------------------------------------------------------
OBSERVED_CONFIRMED = "OBSERVED_CONFIRMED"   # positive per-city stop evidence this round
OBSERVED_ANNOUNCED = "OBSERVED_ANNOUNCED"   # project still announces this city (no per-stop confirm)
NOT_OBSERVED = "NOT_OBSERVED"               # this city was not observed this round (keeps maturity)
SOURCE_CORRECTED = "SOURCE_CORRECTED"       # the source explicitly corrected earlier info
REGRESS = "REGRESS"                         # explicit counter-evidence that old stage no longer holds


# change_kind values on project_changes (append-only history)
CHANGE_FIRST_SEEN = "FIRST_SEEN"
CHANGE_ACTIVE = "ACTIVE"
CHANGE_INACTIVE = "INACTIVE"
CHANGE_CLOSED = "CLOSED"
CHANGE_REOPENED = "REOPENED"
CHANGE_CITY_ANNOUNCED = "CITY_ANNOUNCED"
CHANGE_CITY_CONFIRMED = "CITY_CONFIRMED"
CHANGE_SOURCE_CORRECTED = "SOURCE_CORRECTED"
CHANGE_REGRESS = "REGRESS"
CHANGE_WINDOW_CHANGE = "WINDOW_CHANGE"
CHANGE_POSTPONE = "POSTPONE"   # announcement-driven: postponed / rescheduled (NOT CLOSED)


# The ACTIVE→INACTIVE auto-transition is DISABLED until the Owner decides the
# day threshold. This module must never perform it. Only three ways into
# INACTIVE exist: (a) a new project's first observation finds no recent
# activity, (b) legacy-migration classification by evidence, (c) explicit
# lifecycle=INACTIVE writes. There is NO auto ACTIVE→INACTIVE.
# Sentinel that makes the intent legible and grep-able at the use site.
_ACTIVE_TO_INACTIVE_DISABLED = None  # do not set a day threshold; Owner pending.


# ---------------------------------------------------------------------------
# Project-lead data model
# ---------------------------------------------------------------------------

@dataclass
class ProjectLead:
    """One national tour project, independent of any concrete per-city Event.

    ``key`` is the stable identity for the project (see ``project_key``);
    ``city_maturity`` maps a canonical city to its maturity stage.

    P1 lifecycle fields: ``lifecycle`` (ACTIVE/INACTIVE/CLOSED/None), origin,
    ``last_activity``. ``last_activity`` is the SOURCE-verified actual activity
    time, never the crawl time (``last_seen``).
    """
    key: str
    group: str                       # artist/ensemble name (recovered from title/window)
    window_start: Optional[str]      # "YYYY-MM-DD" | None (unmatched-article projects)
    window_end: Optional[str]        # "YYYY-MM-DD" | None
    source_url: str                  # where this project was discovered
    city_maturity: Dict[str, str] = dc_field(default_factory=dict)
    first_seen: str = ""
    last_seen: str = ""
    lifecycle: Optional[str] = None      # ACTIVE|INACTIVE|CLOSED|None(待分类)
    lifecycle_reason: Optional[str] = None
    lifecycle_origin: Optional[str] = None  # NEW|MIGRATED|REOPENED
    last_activity: Optional[str] = None    # source-verified actual activity time


def project_key(group: str, window_start: Optional[str]) -> str:
    """Stable project key.

    A project with a matched window is keyed by its group + window start so two
    distinct tours of the SAME artist in DIFFERENT windows stay distinct (the
    adapter's ``match_tour_window`` binds by artist identity, not window). An
    announced article with NO window is keyed by group + its news source term so
    it can be stored long-term without inventing a date window.
    """
    g = (group or "").strip() or "unnamed"
    return f"wu:{g}@{window_start or 'nowindow'}"


def _window_iso(win) -> Tuple[Optional[str], Optional[str]]:
    """TourWindow -> (YYYY-MM-DD start, YYYY-MM-DD end) bounds; (None, None) for
    a window-less project (window is only ever *anchored* to a real tour, never
    guessed, so an unmatched article keeps None).

    Honest-end guard: the adapter's ``TourWindow.end_day`` is a day-of-month that
    for a CROSS-MONTH window (e.g. "2026.3.27 - 4.4") only carries the bare day
    (4) with no target month, so it cannot be placed in the start month. Rather
    than emit a wrong/backwards end date, we conservatively drop the end bound
    (None) — never invent a month.
    """
    if win is None:
        return None, None
    try:
        ws = datetime(win.year, win.month, win.start_day).date()
        we = datetime(win.year, win.month, win.end_day).date()
    except ValueError:
        return None, None
    if we < ws:
        # Cross-month tail with no month info -> no honest end bound.
        return ws.isoformat(), None
    return ws.isoformat(), we.isoformat()


# Cities the adapter can confirm stops for (mirror the permissive/ strict sets
# the runtime already hands ``build_events_from_article``).
_DEFAULT_CITIES = ("上海", "广州", "深圳", "北京")


def confirmed_stops_for_article(
    html: str,
    news_id: str,
    window,
    cities: Tuple[str, ...] = _DEFAULT_CITIES,
) -> Dict[str, str]:
    """Ask the existing adapter which of ``cities`` have a positively-confirmed
    stop for one /en/news article, WITHOUT building any Event.

    Reuses ``wu_promotion.extract_stop_events`` — the same evidence gate the real
    runtime uses — but reads only the candidate's confirmed city (its ``_wu_city``
    or the venue-derived city). Returns ``{city: STAGE_STOP_CONFIRMED}`` for cities
    the stop extraction positively yielded; cities with no confirmed stop are
    simply absent (caller maps them to ANNOUNCED). Never guesses a stop.
    """
    art = _wu.parse_article(html, news_id)
    try:
        cands = _wu.extract_stop_events(art, window, cities=cities)
    except Exception:
        cands = []
    confirmed: Dict[str, str] = {}
    for cand in cands:
        city = getattr(cand, "_wu_city", None) or _wu._city_for_venue(cand.raw_venue_text)
        if city is not None and city in cities:
            confirmed.setdefault(city, STAGE_STOP_CONFIRMED)
    return confirmed


# ---------------------------------------------------------------------------
# Non-重点城市 stop evidence (全国 line completeness, NOT maturity monitoring).
#
# A real national tour article names stops in cities BEYOND the four tracked for
# maturity (e.g. Gerstein news_1436 "in Tianjin on the 18th ... Xi'an on the
# 20th"; Khatia news_1437 "Xi'an | ... November 20nd / Nanjing | ... November
# 22nd"). These are positive per-stop evidence (city + anchored day + an
# associated named venue) that must be preserved as project-lead line evidence so
# a multi-city tour is not silently truncated to the four tracked cities.
#
# We keep this strictly bounded: only venue anchors actually observed in the real
# fixtures, and a stop is recorded ONLY when (a) the city is explicitly named in
# a stop line/paragraph AND (b) a named venue for that city appears in the SAME
# stop context (scoped between two stop declarations, never the whole prose).
# These stops are NOT part of the four-city maturity set — they never enter
# _DEFAULT_CITIES and never become Events (this module never builds Events).
#
# (anchor-substring, canonical venue, city-en, city-zh) — longest first.
_EXTRA_STOP_VENUE = [
    # 天津 — Gerstein news_1436 ticket link anchor "…音乐会-天津大剧院"
    ("天津大剧院", "天津大剧院", "Tianjin", "天津"),
    ("tjpolytheatre", "天津大剧院", "Tianjin", "天津"),
    # 西安 — Form-B "Xi'an Concert Hall" / snpac.com/sxtheatre ticket link
    ("xi'an concert hall", "西安音乐厅", "Xi'an", "西安"),
    ("snpac.com/sxtheatre", "西安音乐厅", "Xi'an", "西安"),
    ("陕西大剧院", "西安音乐厅", "Xi'an", "西安"),
    # 南京 — Khatia news_1437 jsartcentre.org (江苏大剧院) ticket link
    ("江苏大剧院", "江苏大剧院", "Nanjing", "南京"),
    ("jsartcentre", "江苏大剧院", "Nanjing", "南京"),
]

# English city word -> Chinese canonical, for narrative/Form-B stop lines that
# name a non-primary city (matched as a word token, not a venue).
_EXTRA_CITY_ZH = {
    "tianjin": "天津",
    "xi’an": "西安",
    "xi'an": "西安",
    "xian": "西安",
    "nanjing": "南京",
}

# Stop-line regexes (accepted orders, mirroring the adapter's 形态 A/B):
#   形态 A narrative: "in Tianjin on the 18th"  /  "on the 20th in Xi'an"
#   形态 B Tour block: already matched by _wu._FORM_B_RE ("Xi'an | ...").
# A word-token city is bounded to the exact observed cities via _EXTRA_CITY_ZH.
_EXTRA_STOP_IN_CITY = re.compile(
    r"\bin\s+(?P<city>Tianjin|Xi\Wan|Nanjing|Shenzhen|Guangzhou|Shanghai|Beijing)"
    r"\s+on\s+(?:the\s+)?(?P<day>\d{1,2})(?:st|nd|rd|th)?\b",
    re.I,
)
_EXTRA_STOP_DAY_IN = re.compile(
    r"\bon\s+(?:the\s+)?(?P<day>\d{1,2})(?:st|nd|rd|th)?\s+in\s+"
    r"(?P<city>Tianjin|Xi\Wan|Nanjing|Shenzhen|Guangzhou|Shanghai|Beijing)\b",
    re.I,
)


def _stop_scope(prose: str, pos: int) -> str:
    """Scope the venue search for one stop to its OWN surrounding context instead
    of the whole trailing article body.

    A stop is anchored to the tour by its city + day; its venue must come from
    the same itinerary context — the stop's own sentence/line plus the ticket
    links that immediately follow the itinerary block. Searching all the way to
    the end of the article would let an unrelated mention of a venue in a later,
    unrelated paragraph be mis-bound to the stop (e.g. a stray 天津大剧院 in the
    prose confirming a 天津 stop that its own paragraph never names).

    Boundaries (conservative, keeps every real fixture):
      * start at ``pos`` in the stop's line;
      * keep traversing the immediately following lines while they are part of
        the stop context — a ticket/ticket-link line, a line carrying one of the
        venue anchors, or another stop declaration;
      * STOP at a plain-text line with none of those (an unrelated paragraph) or
        at the page footer — so a venue on the far side of unrelated prose is
        never bound to this stop.
    """
    lines = prose.split("\n")
    offset = 0
    starts = []
    for ln in lines:
        starts.append(offset)
        offset += len(ln) + 1  # +1 for the "\n" separator
    # Line containing ``pos``.
    idx = 0
    for i, s in enumerate(starts):
        if s <= pos:
            idx = i
        else:
            break
    seg = lines[idx][max(0, pos - starts[idx]):]
    j = idx + 1
    while j < len(lines):
        low = lines[j].lower()
        if "copyright" in low:            # page footer — stop.
            break
        is_flow = (
            "http" in low or "www." in low or
            any(anchor.lower() in low for anchor, _c, _en, _v in _EXTRA_STOP_VENUE) or
            _EXTRA_STOP_IN_CITY.search(lines[j]) is not None or
            _EXTRA_STOP_DAY_IN.search(lines[j]) is not None or
            _wu._FORM_B_RE.search(lines[j]) is not None
        )
        if not is_flow:                   # unrelated plain-text paragraph — stop.
            break
        seg += "\n" + lines[j]
        j += 1
    return seg


def _extra_city_stops_for_article(html: str, news_id: str, window) -> Dict[str, str]:
    """Read-only discovery of non-重点城市 named stops from one article.

    Returns ``{city_zh: STAGE_STOP_CONFIRMED}`` for cities that are BOTH named in
    a stop line/paragraph anchored to the window month AND have an associated
    named venue in that stop's own context. It does NOT call
    ``extract_stop_events`` or ``build_events`` — so these stops can never become
    Events; they only enrich the project-lead line evidence.
    """
    art = _wu.parse_article(html, news_id)
    # Collect every named stop (city + anchored day) with its position, deriving
    # the day from the window's month (narrative) or the explicit Form-B month.
    stops: List[Tuple[int, str]] = []  # (pos, city_zh)

    # Form-B block lines already name the city with a full Month Dth.
    for m in _wu._FORM_B_RE.finditer(art.prose):
        cn = (m.group("city") or "").lower()
        city_zh = _EXTRA_CITY_ZH.get(cn)
        if city_zh is None:
            continue
        month_no = _wu._MONTH_NO.get(m.group("month").lower())
        if month_no != window.month:
            continue
        if _wu._resolve_stop_date(int(m.group("day")), window) is None:
            continue
        stops.append((m.start(), city_zh))

    # 形态 A narrative lines, both orderings.
    for m in list(_EXTRA_STOP_IN_CITY.finditer(art.prose)) \
            + list(_EXTRA_STOP_DAY_IN.finditer(art.prose)):
        cn = m.group("city").replace("’", "'").lower()
        city_zh = _EXTRA_CITY_ZH.get(cn)
        if city_zh is None:
            continue
        if _wu._resolve_stop_date(int(m.group("day")), window) is None:
            continue
        stops.append((m.start(), city_zh))

    stops.sort(key=lambda t: t[0])
    result: Dict[str, str] = {}
    for pos, city_zh in stops:
        # Venue must appear in the stop's OWN context (its sentence/line plus the
        # ticket links right after the itinerary block), never just anywhere later
        # in the article body — see _stop_scope. Each venue anchor is also
        # city-specific (天津大剧院 only binds 天津, snpac only 西安, jsartcentre only
        # 南京), so an unrelated mention in the prose can never be assigned to the
        # wrong city.
        scope = _stop_scope(art.prose, pos)
        low = scope.lower()
        if any(anchor.lower() in low for anchor, _c, _en, vzh in _EXTRA_STOP_VENUE
               if vzh == city_zh):
            result.setdefault(city_zh, STAGE_STOP_CONFIRMED)
    return result


def discover_project_feed(
    home_html: str,
    news_html_by_id: Dict[str, str],
    airports: Tuple[str, ...] = _DEFAULT_CITIES,
) -> List[ProjectLead]:
    """Discover national tour PROJECT leads from the homepage Tour slider and the
    per-tour news articles into a list of :class:`ProjectLead`.

    Returns one lead per national project:
      * Homepage windows (→ a definite project with a date window and the
        homepage as its discovery source_url). The artist group is recovered from
        the window title via ``_group_from_title``.
      * News articles whose performing group MATCHES a homepage window add their
        positively-confirmed per-city stops (maturity = STOP_CONFIRMED for those
        cities; every other requested city stays ANNOUNCED).
      * News articles that match NO window are recorded as independent "announced"
        project leads (no fabricated date window; maturity all ANNOUNCED).

    The homepage slider is the primary nationwide surface; the news stream adds
    per-city confirmation detail and surfaces announced projects the slider does
    not name.
    """
    windows = _wu.parse_homepage_windows(home_html)

    # Primary: one lead per homepage window.
    leads: Dict[str, ProjectLead] = {}
    for win_title, window in windows.items():
        group = _wu._group_from_title(win_title) or win_title.strip()
        ws, we = _window_iso(window)
        key = project_key(group, ws)
        if key in leads:
            continue
        leads[key] = ProjectLead(
            key=key,
            group=group,
            window_start=ws,
            window_end=we,
            source_url=_wu.BASE_URL,
            city_maturity={c: STAGE_ANNOUNCED for c in airports},
        )

    # Per-tour article: bind to a window (if any) and fold in confirmed cities.
    for news_id, html in news_html_by_id.items():
        art = _wu.parse_article(html, str(news_id))
        group = _wu._group_from_title(art.title) or ""
        win_title, window = _wu.match_tour_window(group, windows)
        if window is not None:
            # The window is the AUTHORITATIVE project identity: match_tour_window
            # binds by artist identity, so use the WINDOW's group + start to
            # locate (or key) the project, not the article's own (often wordier)
            # title — this keeps one tour = one project across the slider and
            # the article stream.
            ws, _we = _window_iso(window)
            win_group = (_wu._group_from_title(win_title) or win_title).strip()
            key = project_key(win_group, ws)
            lead = leads.get(key)
            if lead is None:
                lead = leads.setdefault(key, ProjectLead(
                    key=key, group=win_group,
                    window_start=ws, window_end=_we,
                    source_url=art.source_url,
                    city_maturity={c: STAGE_ANNOUNCED for c in airports},
                ))
            lead.source_url = lead.source_url or art.source_url
            for city in confirmed_stops_for_article(html, str(news_id), window, airports):
                lead.city_maturity[city] = STAGE_STOP_CONFIRMED
            # Non-重点城市 named stops (national line completeness) — recorded as
            # STOP_CONFIRMED evidence on the SAME project lead, but NOT part of the
            # four-city maturity monitoring set. They never become Events.
            for city in _extra_city_stops_for_article(html, str(news_id), window):
                lead.city_maturity[city] = STAGE_STOP_CONFIRMED
        else:
            # Announcement with no bound window: record an announced project
            # (no date window is invented), maturity all ANNOUNCED.
            group2 = (art.title or "").strip() or "announcement"
            key = project_key(group2, None)
            if key not in leads:
                leads[key] = ProjectLead(
                    key=key, group=group2, window_start=None, window_end=None,
                    source_url=art.source_url,
                    city_maturity={c: STAGE_ANNOUNCED for c in airports},
                )
    return list(leads.values())


# ---------------------------------------------------------------------------
# Project-lead persistence (OWN schema; does not touch core SQLite).
# ---------------------------------------------------------------------------

_PROJECT_SCHEMA = """
CREATE TABLE IF NOT EXISTS project_leads (
    key             TEXT PRIMARY KEY,
    group_name      TEXT NOT NULL,
    window_start    TEXT,
    window_end      TEXT,
    source_url      TEXT,
    first_seen      TEXT NOT NULL,
    last_seen       TEXT NOT NULL,
    current         TEXT NOT NULL,        -- JSON: {group, window_start, window_end,
                                          --       source_url, city_maturity}
    lifecycle       TEXT,                 -- ACTIVE|INACTIVE|CLOSED|NULL(待分类)
    lifecycle_reason TEXT,
    last_activity   TEXT,                 -- source-verified actual activity time
    lifecycle_origin TEXT                 -- NEW|MIGRATED|REOPENED|NULL(待分类)
);

-- Append-only lifecycle / maturity transition history (P1).
CREATE TABLE IF NOT EXISTS project_changes (
    seq         INTEGER PRIMARY KEY AUTOINCREMENT,
    key         TEXT NOT NULL,
    observed_at TEXT NOT NULL,          -- this run's clock time
    change_kind TEXT NOT NULL,          -- FIRST_SEEN|ACTIVE|INACTIVE|CLOSED|REOPENED
                                        -- |CITY_ANNOUNCED|CITY_CONFIRMED|SOURCE_CORRECTED|REGRESS|WINDOW_CHANGE
    field       TEXT NOT NULL,          -- 'lifecycle'|'city_maturity.<city>'|'window'|'source_url'...
    before      TEXT,                   -- JSON old value (NULL for first/new)
    after       TEXT,                   -- JSON new value
    detail      TEXT                    -- JSON trace (classification reason, evidence type, etc.)
);

-- Per-round actual observation records (observation != state change).
CREATE TABLE IF NOT EXISTS project_observations (
    obs_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    key         TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    city        TEXT,                   -- associated city (or NULL = project-level)
    obs_kind    TEXT NOT NULL,          -- OBSERVED_CONFIRMED|OBSERVED_ANNOUNCED|NOT_OBSERVED|SOURCE_CORRECTED|REGRESS
    detail      TEXT                    -- extra note (e.g. source correction/counter-evidence)
);
"""


_LIFECYCLE_COLUMNS = (
    ("lifecycle", "TEXT"),
    ("lifecycle_reason", "TEXT"),
    ("last_activity", "TEXT"),
    ("lifecycle_origin", "TEXT"),
)


def _ensure_columns(conn: sqlite3.Connection) -> None:
    """Idempotently add P1 lifecycle columns to project_leads (PRAGMA-guarded).

    No column carries a DEFAULT business value, so legacy rows are never
    auto-assigned NEW/ACTIVE by the ALTER itself. Idempotent: re-running on an
    already-migrated DB is a no-op and never re-classifies.
    """
    existing = {row[1] for row in conn.execute("PRAGMA table_info(project_leads)")}
    for name, decl in _LIFECYCLE_COLUMNS:
        if name not in existing:
            conn.execute(f"ALTER TABLE project_leads ADD COLUMN {name} {decl}")


def _key_for_current(cur: Dict) -> str:
    """Recover the project key stored inside a legacy ``current`` JSON (may be
    absent on very old rows) or fall back to a stable default."""
    return cur.get("key") or ""


def _derive_last_activity(lead: ProjectLead) -> Optional[str]:
    """Source-verified actual activity time for a project.

    Only a source-given actual-activity anchor may set ``last_activity``: the
    project's own activity window (``window_start``/``window_end``) is the tour's
    real date window, so the latest bound is a genuine activity time. It is NEVER
    the crawl time. A window-less project has no verifiable anchor -> None.
    """
    if lead.window_end:
        return lead.window_end
    if lead.window_start:
        return lead.window_start
    return None


def _window_cover_today(lead: ProjectLead, today: date) -> bool:
    """Conservative 'recent active' check: the project's real activity window
    still covers ``today`` (the tour is happening now / not yet ended).

    We deliberately do NOT invent a day threshold for "recent" (that is the
    Owner-pending ACTIVE→INACTIVE threshold). Using "actual window covers today"
    needs no threshold and never fabricates recent activity for an ended tour.

    A window whose end bound is missing (honestly dropped for a cross-month
    window) CANNOT prove the tour is still under way, so it never yields ACTIVE:
    we only trust a complete start..end window that brackets today.
    """
    ws = lead.window_start
    we = lead.window_end
    if not ws or not we:
        return False
    try:
        start = datetime.fromisoformat(ws).date()
        end = datetime.fromisoformat(we).date()
    except ValueError:
        return False
    return start <= today <= end


def _has_confirmed_stop(lead: ProjectLead) -> bool:
    """Whether the project carries at least one positively-confirmed city stop."""
    return any(st == STAGE_STOP_CONFIRMED for st in lead.city_maturity.values())


def _source_activity_recent(lead: ProjectLead, today: date) -> bool:
    """v3 ACTIVE evidence rule: ACTIVE only when a real activity-time anchor is
    BOTH verifiable AND falls in the recent window (conservatively: covers today).

    ``last_seen`` is never consulted. A merely-announced project or one whose
    confirmed-stops only anchor past dates does not satisfy ACTIVE.
    """
    if _window_cover_today(lead, today):
        return True
    # Confirmed stops anchored on an actual activity time within/near today are
    # not determinable without a day threshold; keep strictly window-based.
    return False


def _window_clearly_past(lead: ProjectLead, today: date) -> bool:
    """Whether the project's source window ended strictly before today — i.e. we
    can CLEARLY say there is no recent actual activity (no Owner threshold
    needed: the last activity date is already in the past)."""
    if not lead.window_end:
        return False
    try:
        return datetime.fromisoformat(lead.window_end).date() < today
    except ValueError:
        return False


def _classify_new_lifecycle(lead: ProjectLead, today: date) -> Tuple[Optional[str], Optional[str]]:
    """Classify a NEW (first-seen) project's lifecycle per v3 1.3, under the
    governing principle "有证据才归类, 无证据则待分类" — not being able to confirm
    activity is NOT the same as confirming inactivity.

    Returns (lifecycle, reason).
      * ACTIVE: real activity window still covers today (recent actual activity).
      * INACTIVE: CLEARLY no recent activity — the source gave a real activity
        window whose end is strictly before today (verifiable past activity).
      * None(待分类): there is NO verifiable activity-time anchor (windowless pure
        announcement), or the window is incomplete (end missing / parse failure),
        or it is not verifiable as recent. A pure announcement is NOT inferred to
        be inactive — we keep NULL rather than guess. Never CLOSED.
    """
    if _source_activity_recent(lead, today):
        return LIFECYCLE_ACTIVE, "first_seen recent actual activity"
    if _window_clearly_past(lead, today):
        return LIFECYCLE_INACTIVE, "first_seen window ended before today (no recent activity)"
    # No clearly-past window: either no anchor (windowless announcement), an
    # incomplete window, or an anchor that cannot be verified recent -> 待分类.
    # We must NOT classify a windowless announcement as INACTIVE: lacking an
    # activity-time anchor does not prove inactivity.
    return None, "cannot verify recent actual activity (待分类)"


class ProjectTrackerStore:
    """Owned SQLite persistence for national tour project leads.

    Entries are upserted by stable ``key`` on repeated runs so early leads are
    NEVER lost (long-lived); city maturity is carried in the JSON ``current``
    column and re-derived on each run.

    P1 additions (v3 plan):
      * lifecycle columns on project_leads + append-only ``project_changes`` and
        per-round ``project_observations`` tables.
      * Per-round city observation is recorded separately; a city's maturity only
        changes via compare-and-write (merge-update, never whole-dict overwrite),
        so cities absent from a round keep their prior maturity.
      * ``last_activity`` is derived from a source activity anchor and never
        refreshed by re-crawling an unchanged window.
    """

    def __init__(self, path: str):
        self.path = str(path)
        if os.path.dirname(self.path):
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.executescript(_PROJECT_SCHEMA)
        # Lifecycle columns are PRAGMA-guarded and idempotent (no-op if present).
        _ensure_columns(self._conn)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # -- history helpers ----------------------------------------------------

    def _log_change(self, key, observed_at, change_kind, field, before, after,
                    detail: Optional[dict] = None) -> None:
        self._conn.execute(
            "INSERT INTO project_changes(key,observed_at,change_kind,field,"
            "before,after,detail) VALUES(?,?,?,?,?,?,?)",
            (key, observed_at, change_kind, field,
             json.dumps(before, ensure_ascii=False) if before is not None else None,
             json.dumps(after, ensure_ascii=False) if after is not None else None,
             json.dumps(detail, ensure_ascii=False) if detail else None))

    def _log_observation(self, key, observed_at, city, obs_kind, detail=None) -> None:
        self._conn.execute(
            "INSERT INTO project_observations(key,observed_at,city,obs_kind,detail) "
            "VALUES(?,?,?,?,?)",
            (key, observed_at, city, obs_kind,
             json.dumps(detail, ensure_ascii=False) if detail else None))

    # -- lifecycle / classification trace ------------------------------------

    def _write_classification_trace(self, key, observed_at, lifecycle,
                                    reason, origin, evidence_type, evidence_time) -> None:
        """Append a project_changes row that lets a NULL->ACTIVE/INACTIVE/CLOSED
        classification (or an explicit PENDING 待分类) be traced back (v3 1.7):
        classify time (observed_at), migration source, evidence type, evidence's
        actual time, and result. ``lifecycle`` may be None (待分类) -> recorded as
        PENDING so change_kind stays NOT NULL."""
        result = lifecycle or "PENDING"
        self._log_change(
            key, observed_at, result, "lifecycle",
            None, result,
            detail={
                "origin": origin,
                "reason": reason,
                "evidence_type": evidence_type,
                "evidence_time": evidence_time,
                "classified_at": observed_at,
            })

    def migrate_legacy(self, observed_at: str, today: Optional[date] = None) -> int:
        """Classify legacy projects (P1 Task 2 + 1.7 migration).

        Idempotent: only rows with ``lifecycle_origin IS NULL`` are touched, and
        the row-level UPDATE is a no-op where already classified. Returns number
        of rows backfilled with MIGRATED.
        """
        if today is None:
            today = date.today()
        rows = self._conn.execute(
            "SELECT key,window_start,window_end,current FROM project_leads "
            "WHERE lifecycle_origin IS NULL").fetchall()
        classified = 0
        for key, ws, we, cur_json in rows:
            # Row-level MIGRATED backfill (explicit, not a column default).
            try:
                cur = json.loads(cur_json) if cur_json else {}
            except (json.JSONDecodeError, TypeError):
                cur = {}
            cm = cur.get("city_maturity", {})
            lead = ProjectLead(
                key=key, group=cur.get("group", key),
                window_start=cur.get("window_start", ws),
                window_end=cur.get("window_end", we),
                source_url=cur.get("source_url", ""),
                city_maturity=cm,
            )
            lifecycle, reason = _classify_legacy(lead, today)
            evidence_type = "window" if _window_cover_today(lead, today) else (
                "confirmed_stop" if "confirmed_stop" in (reason or "") else (
                    "no_recent_activity" if lifecycle == LIFECYCLE_INACTIVE
                    else "insufficient"))
            ev_time = lead.window_end or lead.window_start
            self._conn.execute(
                "UPDATE project_leads SET lifecycle=?, lifecycle_reason=?, "
                "last_activity=?, lifecycle_origin=? WHERE key=? AND "
                "lifecycle_origin IS NULL",
                (lifecycle, reason,
                 _derive_last_activity(lead),
                 ORIGIN_MIGRATED, key))
            self._write_classification_trace(
                key, observed_at, lifecycle or "PENDING", reason,
                ORIGIN_MIGRATED, evidence_type, ev_time)
            classified += 1
        self._conn.commit()
        return classified

    def _load_current_row(self, key: str):
        row = self._conn.execute(
            "SELECT key,group_name,window_start,window_end,source_url,"
            "first_seen,last_seen,current,lifecycle,lifecycle_reason,"
            "last_activity,lifecycle_origin FROM project_leads WHERE key=?",
            (key,)).fetchone()
        return row

    def upsert(self, lead: ProjectLead, observed_at: str,
               today: Optional[date] = None) -> None:
        """Incrementally upsert one project lead (P1 Task 5).

        * First-seen: writes a FIRST_SEEN change + initial city observations.
        * Subsequent rounds: records per-city observations; ONLY fires a
          project_changes row when a value actually changes (compare-and-write).
        * city_maturity MERGE-updates per city: cities absent this round keep
          their prior maturity (never dropped by a partial round).
        * last_seen advances (crawl time) but last_activity only comes from a
          source activity anchor and is not refreshed by an unchanged window.
        * No auto ACTIVE->INACTIVE and no auto CLOSED.
        """
        if today is None:
            today = date.today()
        row = self._load_current_row(lead.key)
        if row is None:
            self._insert_new(lead, observed_at, today)
            return
        # Existing project: incremental update.
        self._update_existing(lead, row, observed_at, today)

    def _insert_new(self, lead: ProjectLead, observed_at: str, today: date) -> None:
        lifecycle, reason = _classify_new_lifecycle(lead, today)
        # last_activity comes from a SOURCE activity anchor whenever one exists
        # (window end), regardless of lifecycle — it is never the crawl time.
        last_activity = _derive_last_activity(lead)
        payload = json.dumps({
            "group": lead.group,
            "window_start": lead.window_start,
            "window_end": lead.window_end,
            "source_url": lead.source_url,
            "city_maturity": dict(lead.city_maturity),
        }, ensure_ascii=False)
        self._conn.execute(
            "INSERT INTO project_leads(key,group_name,window_start,window_end,"
            "source_url,first_seen,last_seen,current,lifecycle,lifecycle_reason,"
            "last_activity,lifecycle_origin) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (lead.key, lead.group, lead.window_start, lead.window_end,
             lead.source_url, observed_at, observed_at, payload,
             lifecycle, reason, last_activity, ORIGIN_NEW))
        # History: first-seen + initial city observations.
        self._log_change(lead.key, observed_at, CHANGE_FIRST_SEEN, "lifecycle",
                         None, lifecycle,
                         detail={"origin": ORIGIN_NEW, "reason": reason})
        self._write_classification_trace(
            lead.key, observed_at, lifecycle, reason, ORIGIN_NEW,
            "window" if _window_cover_today(lead, today)
            else ("no_recent_activity" if lifecycle == LIFECYCLE_INACTIVE
                  else "insufficient"),
            lead.window_end or lead.window_start)
        # Initial per-city observations for the cities this new project names.
        self._merge_cities(lead, {}, observed_at)
        self._conn.commit()

    def _update_existing(self, lead, row, observed_at: str, today: date) -> None:
        (key, group_name, ws, we, src, first_seen, last_seen, cur_json,
         lifecycle, lifecycle_reason, last_activity, origin) = row
        try:
            old_cur = json.loads(cur_json) if cur_json else {}
        except (json.JSONDecodeError, TypeError):
            old_cur = {}
        old_city = old_cur.get("city_maturity", {}) or {}

        # 1) Per-city observations + compare-and-write maturity (merge-update);
        #    returns the merged maturity that persists this round.
        merged_city = self._merge_cities(lead, old_city, observed_at)

        # 3) window change detection (activity window update from the source).
        window_changed = (lead.window_start != old_cur.get("window_start")
                          or lead.window_end != old_cur.get("window_end"))
        if window_changed:
            self._log_change(lead.key, observed_at, CHANGE_WINDOW_CHANGE,
                             "window",
                             {"window_start": old_cur.get("window_start"),
                              "window_end": old_cur.get("window_end")},
                             {"window_start": lead.window_start,
                              "window_end": lead.window_end})
            last_activity = _derive_last_activity(lead)

        # 4) lifecycle: never auto ACTIVE->INACTIVE, never auto CLOSED.
        new_lifecycle, new_reason = lifecycle, lifecycle_reason
        if lifecycle is None:
            # 待分类 project: only classify on positive evidence (keeps NULL
            # until a real activity anchor is observed).
            if _source_activity_recent(lead, today):
                new_lifecycle = LIFECYCLE_ACTIVE
                new_reason = "classified on recent actual activity (incremental)"
                last_activity = _derive_last_activity(lead)
                origin = origin or ORIGIN_MIGRATED
                self._write_classification_trace(
                    lead.key, observed_at, LIFECYCLE_ACTIVE, new_reason,
                    origin or ORIGIN_MIGRATED, "window",
                    lead.window_end or lead.window_start)
        # CLOSED/REOPENED only via explicit close()/reopen() — nothing here can
        # change a set lifecycle to ACTIVE/INACTIVE/CLOSED automatically.

        payload = json.dumps({
            "group": lead.group,
            "window_start": lead.window_start,
            "window_end": lead.window_end,
            "source_url": lead.source_url,
            "city_maturity": merged_city,
        }, ensure_ascii=False)
        self._conn.execute(
            "UPDATE project_leads SET window_start=?, window_end=?, source_url=?, "
            "last_seen=?, current=?, lifecycle=?, lifecycle_reason=?, "
            "last_activity=?, lifecycle_origin=? WHERE key=?",
            (lead.window_start, lead.window_end, lead.source_url,
             observed_at, payload, new_lifecycle, new_reason,
             last_activity, origin, lead.key))
        self._conn.commit()

    def _merge_cities(self, lead, old_city, observed_at) -> Dict[str, str]:
        """Merge-update city maturity per v3 1.4: per-city compare-and-write with
        a monotonic stage (ANNOUNCED < STOP_CONFIRMED). This round's evidence may
        RAISE a city (to STOP_CONFIRMED) or keep it, but a single round with only
        announcement evidence must NOT lower an already-confirmed city — maturity
        only decreases via explicit REGRESS (which P1 never auto-fires on absence).
        A city absent this round keeps its old value (never dropped).
        Returns the merged maturity dict.
        """
        lead_city = dict(lead.city_maturity)  # this round's evidence (may be subset)
        # Record per-city observation for this round (observation != maturity).
        for city in sorted(set(_DEFAULT_CITIES)):
            if city in lead_city:
                kind = (OBSERVED_CONFIRMED
                        if lead_city[city] == STAGE_STOP_CONFIRMED
                        else OBSERVED_ANNOUNCED)
            else:
                kind = NOT_OBSERVED
            self._log_observation(lead.key, observed_at, city, kind,
                                  {"maturity": lead_city.get(city)})

        merged = dict(old_city)
        all_cities = set(old_city) | set(lead_city)
        for city in sorted(all_cities):
            new_stage = lead_city.get(city)
            old_stage = old_city.get(city)
            if new_stage is None:
                continue  # absent this round -> keep old maturity, no change
            # Monotonic: only a promotion (to STOP_CONFIRMED) or a raise writes.
            if new_stage == old_stage:
                continue
            ranked = {STAGE_UNKNOWN: 0, STAGE_ANNOUNCED: 1, STAGE_STOP_CONFIRMED: 2}
            if ranked.get(new_stage, 0) <= ranked.get(old_stage or STAGE_UNKNOWN, 0):
                merged[city] = old_stage or new_stage  # no downgrade on weak evidence
                continue
            merged[city] = new_stage
            change_kind = (CHANGE_CITY_CONFIRMED
                           if new_stage == STAGE_STOP_CONFIRMED
                           else CHANGE_CITY_ANNOUNCED)
            self._log_change(lead.key, observed_at, change_kind,
                             f"city_maturity.{city}", old_stage, new_stage,
                             detail={"evidence": "confirmed_stop" if new_stage
                                     == STAGE_STOP_CONFIRMED else "announced"})
        return merged

    # -- explicit lifecycle operations ---------------------------------------

    def close(self) -> None:
        """Close the underlying SQLite connection (DB handle)."""
        self._conn.close()

    def mark_closed(self, key: str, observed_at: str, reason: str) -> None:
        """Explicitly mark a project CLOSED: requires an explicit reason, and is
        NEVER automatic. Records the transition on the history."""
        if not reason or not reason.strip():
            raise ValueError("CLOSED requires an explicit lifecycle_reason")
        row = self._load_current_row(key)
        if row is None:
            raise KeyError(f"unknown project: {key}")
        prev = row[8]
        if prev == LIFECYCLE_CLOSED:
            return  # already closed; idempotent
        if prev is None:
            self._write_classification_trace(key, observed_at, LIFECYCLE_CLOSED,
                                             reason, row[11] or ORIGIN_MIGRATED,
                                             "explicit", None)
        else:
            self._log_change(key, observed_at, CHANGE_CLOSED, "lifecycle",
                             prev, LIFECYCLE_CLOSED,
                             detail={"reason": reason, "origin": row[11]})
        self._conn.execute(
            "UPDATE project_leads SET lifecycle=?, lifecycle_reason=?, "
            "lifecycle_origin=COALESCE(lifecycle_origin,?) WHERE key=?",
            (LIFECYCLE_CLOSED, reason, ORIGIN_MIGRATED, key))
        self._conn.commit()

    def reopen(self, key: str, observed_at: str, reason: str) -> None:
        """Explicitly reopen a CLOSED project to ACTIVE (REOPENED): requires an
        explicit reactivation reason. Records the transition on history."""
        if not reason or not reason.strip():
            raise ValueError("REOPENED requires an explicit reason")
        row = self._load_current_row(key)
        if row is None:
            raise KeyError(f"unknown project: {key}")
        prev = row[8]
        if prev != LIFECYCLE_CLOSED:
            raise ValueError(f"only a CLOSED project can be reopened (was {prev})")
        last_activity = _derive_last_activity(
            ProjectLead(key=key, group=row[1], window_start=row[2],
                        window_end=row[3], source_url=row[4] or ""))
        self._log_change(key, observed_at, CHANGE_REOPENED, "lifecycle",
                         prev, LIFECYCLE_ACTIVE,
                         detail={"reason": reason, "origin": ORIGIN_REOPENED})
        self._conn.execute(
            "UPDATE project_leads SET lifecycle=?, lifecycle_reason=?, "
            "last_activity=?, lifecycle_origin=? WHERE key=?",
            (LIFECYCLE_ACTIVE, reason, last_activity, ORIGIN_REOPENED, key))
        self._conn.commit()

    # ------------------------------------------------------------------
    # Announcement-driven lifecycle operations (cancel / postpone channel).
    #
    # These are the explicit, source-evidence-driven state channels that the
    # project-announcement classifier (``wu_project_announcement``) calls. They
    # reuse the existing append-only change/observation history and NEVER close a
    # project on a keyword hit:
    #   * ``regress_city`` — a single-city / single-event cancel only lowers THAT
    #     city's maturity (STOP_CONFIRMED -> ANNOUNCED) via an explicit REGRESS;
    #     the project lifecycle is untouched and other cities are untouched.
    #   * ``record_postponement`` — a postpone / reschedule records a POSTPONE
    #     change with evidence but does NOT close the project.
    # ------------------------------------------------------------------

    def regress_city(self, key: str, city: str, observed_at: str, reason: str) -> bool:
        """Explicitly regress ONE city's maturity on a project (STOP_CONFIRMED ->
        ANNOUNCED) following an official single-city/single-event cancellation.

        Idempotent: a city already at ANNOUNCED (or not STOP_CONFIRMED) is a no-op.
        The project lifecycle and every OTHER city are never touched. Returns True
        if the city was actually lowered."""
        if not reason or not reason.strip():
            raise ValueError("REGISTERED city cancel requires an explicit reason")
        row = self._load_current_row(key)
        if row is None:
            raise KeyError(f"unknown project: {key}")
        try:
            cur = json.loads(row[7]) if row[7] else {}
        except (json.JSONDecodeError, TypeError):
            cur = {}
        cm = dict(cur.get("city_maturity", {}) or {})
        if cm.get(city) != STAGE_STOP_CONFIRMED:
            return False  # nothing to regress; idempotent
        cm[city] = STAGE_ANNOUNCED
        cur["city_maturity"] = cm
        self._log_observation(key, observed_at, city, REGRESS,
                              {"reason": reason, "from": STAGE_STOP_CONFIRMED,
                               "to": STAGE_ANNOUNCED})
        self._log_change(key, observed_at, CHANGE_REGRESS,
                         f"city_maturity.{city}",
                         STAGE_STOP_CONFIRMED, STAGE_ANNOUNCED,
                         detail={"reason": reason, "source": "cancellation_announcement"})
        self._conn.execute(
            "UPDATE project_leads SET current=?, last_seen=? WHERE key=?",
            (json.dumps(cur, ensure_ascii=False), observed_at, key))
        self._conn.commit()
        return True

    def record_postponement(self, key: str, observed_at: str, reason: str,
                            cities: Tuple[str, ...] = ()) -> None:
        """Record an official postponement / reschedule for a project.

        A postponement NEVER closes the project: lifecycle stays whatever it was,
        and an append-only POSTPONE change (with evidence) is recorded so the
        reschedule is traceable. Idempotent per (reason, first-change): repeated
        application of the SAME announcement does not stack duplicate POSTPONE
        changes for the same news source."""
        if not reason or not reason.strip():
            raise ValueError("POSTPONE requires an explicit reason")
        row = self._load_current_row(key)
        if row is None:
            raise KeyError(f"unknown project: {key}")
        # Idempotency: skip if the identical cancel/postpone reason was already
        # recorded as this round's latest POSTPONE change for the key.
        recent = self._conn.execute(
            "SELECT detail FROM project_changes WHERE key=? AND change_kind=? "
            "ORDER BY seq DESC LIMIT 1", (key, CHANGE_POSTPONE)).fetchone()
        if recent and recent[0] and reason in recent[0]:
            return
        for city in cities:
            self._log_observation(key, observed_at, city, SOURCE_CORRECTED,
                                  {"reason": reason, "kind": "postpone"})
        self._log_observation(key, observed_at, None, SOURCE_CORRECTED,
                              {"reason": reason, "kind": "postpone"})
        self._log_change(key, observed_at, CHANGE_POSTPONE, "lifecycle",
                         row[8], row[8],
                         detail={"reason": reason,
                                 "cities": list(cities),
                                 "source": "postpone_announcement"})
        self._conn.execute(
            "UPDATE project_leads SET last_seen=? WHERE key=?",
            (observed_at, key))
        self._conn.commit()

    # -- reads ---------------------------------------------------------------

    def list_projects(self, limit: int = 100) -> List[ProjectLead]:
        rows = self._conn.execute(
            "SELECT key,group_name,window_start,window_end,source_url,"
            "first_seen,last_seen,current,lifecycle,lifecycle_reason,"
            "last_activity,lifecycle_origin FROM project_leads "
            "ORDER BY key LIMIT ?",
            (limit,)).fetchall()
        out: List[ProjectLead] = []
        for r in rows:
            try:
                cur = json.loads(r[7])
            except (json.JSONDecodeError, TypeError):
                cur = {}
            out.append(ProjectLead(
                key=r[0], group=cur.get("group", r[1]),
                window_start=cur.get("window_start", r[2]),
                window_end=cur.get("window_end", r[3]),
                source_url=cur.get("source_url", r[4]),
                city_maturity=cur.get("city_maturity", {}),
                first_seen=r[5], last_seen=r[6],
                lifecycle=r[8], lifecycle_reason=r[9],
                last_activity=r[10], lifecycle_origin=r[11],
            ))
        return out

    def changes(self, key: str, limit: int = 100) -> List[dict]:
        rows = self._conn.execute(
            "SELECT seq,key,observed_at,change_kind,field,before,after,detail "
            "FROM project_changes WHERE key=? ORDER BY seq LIMIT ?",
            (key, limit)).fetchall()
        return [{
            "seq": r[0], "key": r[1], "observed_at": r[2], "change_kind": r[3],
            "field": r[4], "before": r[5], "after": r[6], "detail": r[7],
        } for r in rows]

    def observations(self, key: str, limit: int = 100) -> List[dict]:
        rows = self._conn.execute(
            "SELECT obs_id,key,observed_at,city,obs_kind,detail "
            "FROM project_observations WHERE key=? ORDER BY obs_id LIMIT ?",
            (key, limit)).fetchall()
        return [{
            "obs_id": r[0], "key": r[1], "observed_at": r[2], "city": r[3],
            "obs_kind": r[4], "detail": r[5],
        } for r in rows]

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM project_leads").fetchone()
        return int(row[0]) if row else 0


def _classify_legacy(lead: ProjectLead, today: date) -> Tuple[Optional[str], str]:
    """Classify a legacy (MIGRATED) project's lifecycle per v3 1.7 ACTIVE-rule.

    Only a verifiable real activity window still covering today yields ACTIVE.
    A merely past window (cannot prove it is 'recent' without an Owner-decided
    threshold) stays None (待分类). A project that is announced-only with no
    window also stays None. We do NOT auto-assign INACTIVE here: without a
    threshold, "no recent activity" cannot be ruled in or out for legacy rows,
    so the honest result is 待分类 (NULL), never a fabricated ACTIVE.
    """
    if _window_cover_today(lead, today):
        return LIFECYCLE_ACTIVE, "legacy window covers today (recent actual activity)"
    return None, "legacy: actual-activity time not verifiably recent (待分类)"

