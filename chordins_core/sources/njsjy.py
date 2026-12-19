"""Nanjing Jiangsu Centre for the Performing Arts (江苏大剧院) — minimalist
single-venue Discovery adapter (R1, Nanjing region source).

Discovery contract (verified live 2026-12-09, see R1-A/R1-B evidencing):
    POST https://crmprod.jsartcentre.org:86/damaiapi/guide/newOperasDetail
        form-urlencoded: pageNum=&pageSize=&...
    -> PageHelper JSON: {msg, result:"ok", data:{total, list:[ {
           project_id, project_name, location, project_start_date,
           project_end_date, min_price_fen, max_price_fen, play_time,
           project_img_url } ] }}

Scope (honest, minimal):
  * We build **one Event per single-day project held in the concert hall**
    (``location`` contains 音乐厅). That is where every reliable Western-classical
    candidate lives (verified: all multi-day / non-classical projects sit in the
    drama/opera/studio halls). Single-day mapping keeps event_date exact and
    avoids fabricating a multi-day span.
  * The FROZEN classifier (``pipeline.classify``) remains the authoritative
    music_scope decision — the adapter never claims CLASSICAL itself. Projects
    whose title carries no classical signal fall out as NEEDS_CHECK downstream.
  * ticket_status stays **UNKNOWN** and ticket_price carries the project's
    source-reported min-max range (亿分 fen) as text. Per-scene ticket state
    lives on the maitix white-label iframe / signed HostChannel API which the
    task explicitly says NOT to reverse — so we never fabricate ON_SALE.
  * start_time is None (the discovery contract only exposes play_time = minutes
    of runtime, not a wall-clock start). event_date is the project start date.
  * Per Owner "先发现，后完善" (2026-12-19, M7-P1-A-R): absence of a
    supplementable field such as start_time must NOT demote an otherwise-confirmed
    event out of recommendation. For 江苏大剧院 the only official channel carrying
    a concrete start_time is a signature-gated ticketing/CMS API that this engine
    does not reverse (and must not infer), while the event's authenticity is fully
    confirmed by the first-party discovery feed: exact single event_date, exact
    venue/hall, exact name, and a classifier-confirmed music_scope. So this adapter
    promotes a built event to ``data_status=VERIFIED`` when all authenticity-bearing
    fields (event_date / city / venue / event_name / music_scope in ALL) are present,
    keeping start_time/program/performers/ticket as UNKNOWN. This is a **source-specific
    interpretation** of the Frozen ``validate`` contract: the global ``validate.py`` /
    ``is_recommendable`` are untouched, and every other source still requires a
    concrete start_time to VERIFY. ``ticket_status`` stays UNKNOWN (never upgraded),
    and events whose music_scope is not confirmed (None) stay NEEDS_CHECK.
  * source_url points to the official homepage. The site is a pure SPA with NO
    server-rendered per-project detail URL (verified: every non-hash path 404s),
    so a per-project source_url cannot be fabricated honestly.

Frozen building blocks reused UNCHANGED: pipeline.build_event / validate /
dedup.make_event_id / lifecycle / classify / audit_log / sqlite_store. No
Frozen Core / CITY_TZ / normalize / classifier / recommendation edits beyond
the R1 owner-approved CITY_TZ + _CITY_CANONICAL additions.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import dataclass
from datetime import date
from typing import Callable, List, Optional, Tuple
from urllib.request import Request, urlopen

from chordins_core.pipeline.build_event import build_event, RawCandidate
from chordins_core.pipeline import normalize
from chordins_core.models.event import DataStatus, MusicScope

SOURCE_NAME = "njsjy"

# Official discovery endpoint (verified live).
SEARCH_BASE = "https://crmprod.jsartcentre.org:86/damaiapi/guide/newOperasDetail"
# Official homepage (source_url provenance; SPA so no per-project path exists).
HOME_URL = "https://www.jsartcentre.org"

DEFAULT_HEADERS = {
    "Content-Type": "application/x-www-form-urlencoded",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chordins-r1-njsjy/1.0",
    "Accept": "application/json, text/plain, */*",
}

# Only the concert hall carries reliable Western-classical flow (verified).
_CONCERT_HALL_TOKEN = "音乐厅"

# PageHelper pagination.
PAGE_SIZE = 20


class NJSJYError(RuntimeError):
    """Transport, malformed, or non-recoverable business error."""


@dataclass
class Project:
    """One discovery-level project (project-level, not a concrete session)."""
    project_id: str
    name: str
    location: str
    start_date: Optional[str]      # "YYYY-MM-DD"
    end_date: Optional[str]        # "YYYY-MM-DD"
    price_text: Optional[str]      # "min-max" fen range, source-reported
    play_time_min: Optional[int]


def _call_discovery(page: int,
                    fetcher: Optional[Callable[[int, int], bytes]] = None
                    ) -> dict:
    """POST one page of newOperasDetail; return the ``data`` dict or raise."""
    def _default_fetch(p: int, size: int) -> bytes:
        body = urllib.parse.urlencode(
            {"pageNum": p, "pageSize": size}).encode("utf-8")
        req = Request(SEARCH_BASE, data=body,
                      headers=DEFAULT_HEADERS, method="POST")
        with urlopen(req, timeout=25) as resp:
            if resp.status != 200:
                raise NJSJYError(f"HTTP {resp.status} from newOperasDetail")
            return resp.read()

    raw = (fetcher(page, PAGE_SIZE) if fetcher is not None
           else _default_fetch(page, PAGE_SIZE))
    if isinstance(raw, str):
        raw = raw.encode("utf-8")
    try:
        doc = json.loads(raw.decode("utf-8", "replace"))
    except json.JSONDecodeError as exc:
        raise NJSJYError(f"newOperasDetail not JSON: {exc}") from exc
    if doc.get("result") != "ok":
        raise NJSJYError(
            f"newOperasDetail result != ok: {doc.get('msg') or doc.get('result')}")
    data = doc.get("data") or {}
    if not isinstance(data.get("list"), list):
        raise NJSJYError("newOperasDetail data.list missing/not a list")
    return data


def discover(fetcher: Optional[Callable[[int, int], bytes]] = None,
             today: Optional[date] = None) -> List[Project]:
    """Paginate the full discovery list into Projects.

    ``fetcher`` injectable for offline seams; None = live network.
    ``today`` is only used for a conservative future-window filter (kept to
    projects whose start date is today or later); the authoritative window is
    applied downstream by the frozen recommendation filter.
    """
    projects: List[Project] = []
    page = 1
    while True:
        data = _call_discovery(page, fetcher)
        lst = data.get("list") or []
        for it in lst:
            p = Project(
                project_id=str(it.get("project_id") or ""),
                name=str(it.get("project_name") or "").strip(),
                location=str(it.get("location") or "").strip(),
                start_date=_clean_date(it.get("project_start_date")),
                end_date=_clean_date(it.get("project_end_date")),
                price_text=_price_fen_to_text(it.get("min_price_fen"),
                                              it.get("max_price_fen")),
                play_time_min=_to_int(it.get("play_time")),
            )
            if p.project_id and p.name:
                projects.append(p)
        # Total projects are small; stop at empty page or when collected==total.
        total = data.get("total")
        if not lst or (isinstance(total, int) and len(projects) >= total):
            break
        page += 1
        if page > 50:  # defensive hard stop
            break
    if today is not None:
        t0 = today.isoformat()
        projects = [p for p in projects
                    if not p.start_date or p.start_date >= t0]
    return projects


def is_concert_hall(project: Project) -> bool:
    """Scope prefilter: keep only concert-hall projects (where classical lives).

    This mirrors gzdjy's ``is_concert_category`` — it narrows the discovery
    surface but NEVER decides CLASSICAL; the frozen classifier is authoritative.
    """
    return _CONCERT_HALL_TOKEN in (project.location or "")


def _to_int(v) -> Optional[int]:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _clean_date(v) -> Optional[str]:
    s = str(v or "").strip()
    return s if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) else None


def _price_fen_to_text(min_fen, max_fen) -> Optional[str]:
    lo, hi = _to_int(min_fen), _to_int(max_fen)
    if lo is None and hi is None:
        return None
    lo_y = None if lo is None else f"{lo / 100:g}"
    hi_y = None if hi is None else f"{hi / 100:g}"
    if lo_y is None:
        return hi_y
    if hi_y is None or lo_y == hi_y:
        return lo_y
    return f"{lo_y}-{hi_y}"


def _confirm_verified(event: "Event") -> "Event":
    """NJSJY source-specific VERIFIED promotion (Owner "先发现，后完善").

    The Frozen ``validate`` requires a concrete ``start_time`` to mark an event
    VERIFIED. For 江苏大剧院 no signature-free official channel exposes a wall-clock
    start_time, yet the event's authenticity is fully confirmed by the first-party
    discovery feed (exact single event_date, exact venue/hall, exact name, and a
    classifier-confirmed music_scope). A missing supplementable field is therefore
    NOT an authenticity gap, so we promote to VERIFIED when every authenticity-bearing
    field is present — mirroring ``validate.REQUIRED_FOR_VERIFIED`` minus ``start_time``
    (program/performers/ticket_status are never required for verification).

    Scope is strictly local to this source. It does NOT touch the Frozen
    ``validate``, ``recommend``, or the global contract — every other source still
    needs a concrete start_time to VERIFY. `music_scope` must be classifier-confirmed
    (in ``MusicScope.ALL``); an undetermined ``None`` scope stays NEEDS_CHECK (that is
    an authenticity/classification gap, not a missing supplementable field).
    ``ticket_status`` is never upgraded from UNKNOWN here.
    """
    if event.music_scope not in MusicScope.ALL:
        return event  # scope not confirmed -> honest NEEDS_CHECK
    for field in ("event_date", "city", "venue", "event_name"):
        value = getattr(event, field, None)
        if value is None or str(value).strip() == "":
            return event  # an authenticity-bearing field is missing -> stay NEEDS_CHECK
    event.data_status = DataStatus.VERIFIED
    return event


def build_project_events(project: Project, today: Optional[date] = None
                         ) -> List["Event"]:
    """Build one Event from a single-day concert-hall project.

    Only called for concert-hall projects with a concrete single start date.
    ticket_status stays UNKNOWN; start_time stays None; the frozen classifier
    assigns music_scope. Multi-day / non-concert projects must be filtered
    upstream (``is_concert_hall`` / single-day guard).
    """
    base = (today or date.today()).isoformat()

    if project.start_date is None:
        return []
    if project.start_date != project.end_date and project.end_date is not None:
        # Multi-day project: do NOT fabricate a single misleading event date.
        return []
    if project.start_date < base:
        return []  # conservative past-date client gate

    # raw_venue_text lets the frozen split_venue split "江苏大剧院--音乐厅" ->
    # (venue=<江苏大剧院>, hall=<音乐厅>). Non-hall tokens are left whole.
    raw_venue = f"江苏大剧院--{project.location.split('--')[-1]}" \
        if "--" in project.location else project.location
    venue, venue_hall = normalize.split_venue(raw_venue)

    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=HOME_URL,
        raw_title=project.name,
        raw_date_text=project.start_date,
        raw_venue_text=raw_venue,
        raw_performer_text=None,
        raw_program_text=project.name,      # discovery has no separate programme
        raw_price_text=project.price_text,
        raw_ticket_status=None,             # -> UNKNOWN (never fabricated)
        raw_page_content="",
    )
    event = build_event(candidate, city="南京",
                        year_hint=int(project.start_date[:4]))
    # Explicitly pin venue/hall from the location string (split_venue may leave
    # the raw "江苏大剧院--音乐厅" whole if the hall token is not recognised).
    if venue:
        event.venue = venue
        event.venue_hall = venue_hall
    # Owner "先发现，后完善": promote a confirmed event to VERIFIED even though
    # no signature-free start_time exists. start_time/program/performers stay
    # UNKNOWN; ticket_status stays UNKNOWN. (source-specific, see helper docstring)
    _confirm_verified(event)
    return [event]


def _build_all(projects: List[Project], today: Optional[date] = None
               ) -> List["Event"]:
    """Concert-hall + single-day guard, then one Event per project."""
    events: List["Event"] = []
    for p in projects:
        if not is_concert_hall(p):
            continue
        events.extend(build_project_events(p, today=today))
    return events


def build_all_from_fetcher(fetcher, today: Optional[date] = None) -> List["Event"]:
    """End-to-end: discover (via injectable fetcher) -> Events."""
    return _build_all(discover(fetcher, today=today), today=today)
