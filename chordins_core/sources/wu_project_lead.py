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
# Project-lead data model
# ---------------------------------------------------------------------------

@dataclass
class ProjectLead:
    """One national tour project, independent of any concrete per-city Event.

    ``key`` is the stable identity for the project (see ``project_key``);
    ``city_maturity`` maps a canonical city to its maturity stage.
    """
    key: str
    group: str                       # artist/ensemble name (recovered from title/window)
    window_start: Optional[str]      # "YYYY-MM-DD" | None (unmatched-article projects)
    window_end: Optional[str]        # "YYYY-MM-DD" | None
    source_url: str                  # where this project was discovered
    city_maturity: Dict[str, str] = dc_field(default_factory=dict)
    first_seen: str = ""
    last_seen: str = ""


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
_DEFAULT_CITIES = ("上海", "广州", "深圳")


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
    key          TEXT PRIMARY KEY,
    group_name   TEXT NOT NULL,
    window_start TEXT,
    window_end   TEXT,
    source_url   TEXT,
    first_seen   TEXT NOT NULL,
    last_seen    TEXT NOT NULL,
    current      TEXT NOT NULL          -- JSON: {group, window_start, window_end,
                                        --       source_url, city_maturity}
);
"""


class ProjectTrackerStore:
    """Owned SQLite persistence for national tour project leads.

    Entries are upserted by stable ``key`` on repeated runs so early leads are
    NEVER lost (long-lived); city maturity is carried in the JSON ``current``
    column and re-derived on each run.
    """

    def __init__(self, path: str):
        self.path = str(path)
        if os.path.dirname(self.path):
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.executescript(_PROJECT_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def upsert(self, lead: ProjectLead, observed_at: str) -> None:
        cur = self._conn.execute(
            "SELECT first_seen FROM project_leads WHERE key=?",
            (lead.key,))
        row = cur.fetchone()
        first_seen = row[0] if row else observed_at
        payload = json.dumps({
            "group": lead.group,
            "window_start": lead.window_start,
            "window_end": lead.window_end,
            "source_url": lead.source_url,
            "city_maturity": lead.city_maturity,
        }, ensure_ascii=False)
        self._conn.execute(
            "INSERT INTO project_leads(key,group_name,window_start,window_end,"
            "source_url,first_seen,last_seen,current) "
            "VALUES(?,?,?,?,?,?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET "
            "group_name=excluded.group_name, window_start=excluded.window_start, "
            "window_end=excluded.window_end, source_url=excluded.source_url, "
            "last_seen=excluded.last_seen, current=excluded.current",
            (lead.key, lead.group, lead.window_start, lead.window_end,
             lead.source_url, first_seen, observed_at, payload))
        self._conn.commit()

    def list_projects(self, limit: int = 100) -> List[ProjectLead]:
        rows = self._conn.execute(
            "SELECT key,group_name,window_start,window_end,source_url,"
            "first_seen,last_seen,current FROM project_leads "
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
            ))
        return out

    def count(self) -> int:
        row = self._conn.execute("SELECT COUNT(*) FROM project_leads").fetchone()
        return int(row[0]) if row else 0

