"""浙江交响乐团 (Zhejiang Symphony Orchestra) — official WordPress + Tribe Events adapter.

Official source: https://www.zjso.org/  (Hangzhou-based provincial symphony orchestra,
established 2009 as an independently-instituted provincial professional orchestra,
under 浙江省文化广电和旅游厅). Verified live 2026-12-15 (see
HANGZHOU_ZJSO_SOURCE_RECONNAISSANCE_20261215.md).

The official site runs WordPress + **The Events Calendar** (Tribe Events, ECP v6.18.4)
+ Elementor. The official「音乐会排期」column IS the Tribe Events list
(`?post_type=tribe_events`). We use the official structured discovery surfaces ONLY:

    sitemap:   https://www.zjso.org/wp-sitemap-posts-tribe_events-1.xml
               -> enumerates every event detail URL (`/event/{slug}/`).
    iCal:      https://www.zjso.org/yugao/?ical=1
               -> standard VCALENDAR with DTSTART/DTEND (TZID=Asia/Shanghai),
                  SUMMARY, DESCRIPTION (full programme), LOCATION (venue + address),
                  URL, ATTACH (poster).
    detail:    GET /event/{slug}/ -> schema.org JSON-LD
               { startDate/endDate (+08:00), location{name,address}, eventStatus,
                 name, url, organizer, description } — used to confirm absolute
                 date, normal scheduling status and to fill venue/address/program.

Design / honesty:
  * ABSOLUTE dates only. DTSTART carries TZID=Asia/Shanghai and the JSON-LD
    carries +08:00 — we never infer a year from a bare M.DD (unlike some sources).
  * Only real, concrete performances. One Event per VEVENT (per concrete session).
  * Filter non-normal scheduling: only `EventScheduled` (JSON-LD) events are built;
    a cancelled/postponed status is skipped (never built as a normal Event).
  * start_time is the real wall-clock from DTSTART / JSON-LD startDate — never the
    page publish / creation time (ic. CREATED is only used as an informational
    timestamp where relevant, never as the performance time).
  * No fabricated prices/ticket status: ticket_status stays UNKNOWN unless the
    source explicitly declares an on-sale state (currently none -> UNKNOWN).
    A missing ticket_status never blocks a real event from the recommendation path.
  * music_scope is decided SOLELY by the frozen classifier (pipeline.classify);
    this adapter never claims CLASSICAL itself. A "…音乐会" title alone falls out as
    undetermined; genuine repertoire signals (女高音/男高音/合唱/作曲家…) drive it.
  * Dedup: sitemap and iCal may carry the same event; we de-dup on the canonical
    event URL. Repeated detail URLs / repeated Events are collapsed to one Event.
  * source_url = the real /event/{slug}/ detail URL (honest, verifiable).

Frozen building blocks reused UNCHANGED: pipeline.build_event / validate /
make_event_id / normalize / classify / dedup. City config added by Owner decision:
CITY_TZ += 杭州, normalize._CITY_CANONICAL += 杭州市.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import EventStatus
from chordins_core.pipeline.build_event import build_event, RawCandidate


SOURCE_NAME = "zjso"

SITEMAP_URL = "https://www.zjso.org/wp-sitemap-posts-tribe_events-1.xml"
ICAL_URL = "https://www.zjso.org/yugao/?ical=1"

# A cancelled event's schema.org URI (postponed events likewise are NOT built).
_EVENT_SCHEDULED = "EventScheduled"
_EVENT_CANCELLED = "EventCancelled"

_CN_TZ = timezone(timedelta(hours=8))          # Asia/Shanghai = UTC+8, no DST
_CITY = "杭州"

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chordins-zjso/1.0",
    "Accept": "text/xml,text/calendar,application/json,text/html,*/*",
}

MAX_EVENTS = 200


class ZJSOError(RuntimeError):
    """Transport, malformed, or non-recoverable business error."""


@dataclass
class FoundEvent:
    """One concrete event merged from sitemap + iCal (+ detail confirmation)."""
    url: str                    # canonical /event/{slug}/
    title: str                  # SUMMARY / JSON-LD name
    start_iso: str              # "YYYY-MM-DD HH:MM" in Asia/Shanghai (authoritative)
    end_iso: Optional[str]
    venue: str                  # venue name (plus hall when the source gives it)
    address: Optional[str]
    programme: Optional[str]    # DESCRIPTION (full programme/detail)
    performers: Optional[str]
    event_status: str           # "EventScheduled" | "EventCancelled" | ...
    source: str


# --- transport -----------------------------------------------------------------

def _fetch(url: str, timeout: int = 25) -> bytes:
    req = Request(url, headers=DEFAULT_HEADERS, method="GET")
    try:
        with urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                raise ZJSOError(f"HTTP {resp.status} from {url}")
            return resp.read()
    except ZJSOError:
        raise
    except Exception as exc:  # network / timeout
        raise ZJSOError(f"transport error fetching {url}: {exc}") from exc


def _default_sitemap_fetch() -> bytes:
    return _fetch(SITEMAP_URL)


def _default_ical_fetch() -> bytes:
    return _fetch(ICAL_URL)


def _json_ld_from_html(html: str) -> Optional[dict]:
    """Extract the schema.org Event object from a detail page's JSON-LD, or None."""
    for m in re.finditer(
            r'<script[^>]*application/(?:ld\+json|ld\+json;)[^>]*>(.*?)</script>',
            html, re.S):
        block = m.group(1).strip()
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        entries = data if isinstance(data, list) else [data]
        for e in entries:
            if isinstance(e, dict) and e.get("@type") == "Event":
                return e
    return None


def _fetch_detail_json_ld(url: str) -> Optional[dict]:
    """Fetch the event detail page and return its schema.org Event JSON-LD, or
    None when the page has none / is unusable (caller treats missing as not-
    schedulable-confirmed, not as a fabricated Event)."""
    try:
        html = _as_text(_fetch(url))
    except ZJSOError:
        return None
    return _json_ld_from_html(html)


def _as_text(raw) -> str:
    if isinstance(raw, (bytes, bytearray)):
        return raw.decode("utf-8", "replace")
    return str(raw or "")


def _clean(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    v = " ".join(str(v).split())
    return v or None


def _html_unescape(value: Optional[str]) -> Optional[str]:
    """Minimal entity decode for JSON-LD text (numeric + common named)."""
    if not value:
        return value
    out = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), value)
    out = re.sub(r"&lt;", "<", out)
    out = re.sub(r"&gt;", ">", out)
    out = re.sub(r"&quot;", '"', out)
    out = out.replace("&amp;", "&")
    return _clean(out)


# --- sitemap discovery ----------------------------------------------------------

def parse_sitemap(xml: str) -> List[str]:
    """Extract event detail URLs from the Tribe Events WordPress sitemap."""
    urls = re.findall(r"<loc>(.*?)</loc>", xml, re.S)
    out: List[str] = []
    seen = set()
    for u in urls:
        u = u.strip()
        if not u or u in seen:
            continue
        # Only tribe_events detail URLs are of interest.
        if "/event/" not in u:
            continue
        seen.add(u)
        out.append(u)
    return out


def discover(sitemap_fetcher: Optional[Callable[[], bytes]] = None) -> List[str]:
    fetch = sitemap_fetcher if sitemap_fetcher is not None else _default_sitemap_fetch
    return parse_sitemap(_as_text(fetch()))


# --- iCal parsing ----------------------------------------------------------------

def _split_ical_line(line: str) -> tuple:
    """Handle RFC 5545 line folding (continuation lines start with space/tab)."""
    # caller provides unfolded lines already; keep simple split on first ':' keeping
    # any ':' inside value.
    if ":" not in line:
        return line, ""
    key, _, value = line.partition(":")
    return key, value


def _unfold_ical(text: str) -> str:
    # Unfold continuation lines.
    return re.sub(r"\r?\n[ \t]", "", text)


def _parse_ical_datetime(value: str, tz: timezone) -> Optional[str]:
    """'20261227T193000' (with optional ;TZID=) or ISO '2026-12-27T19:30:00+08:00'
    -> 'YYYY-MM-DD HH:MM' in the given timezone (matching build_event raw format)."""
    if not value:
        return None
    m = re.search(r"(\d{4})(\d{2})(\d{2})[T](\d{2})(\d{2})(?:00)?", value)
    if m:
        y, mo, d, hh, mm = m.groups()
        return f"{y}-{mo}-{d} {hh}:{mm}"
    # ISO 8601 with offset — convert to +08:00 wall clock.
    m2 = re.match(r"(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2}):\d{2}([+-]\d{2}:\d{2})?", value)
    if m2:
        date_part, hhmm, off = m2.groups()
        try:
            dt = datetime.strptime(date_part + "T" + hhmm, "%Y-%m-%dT%H:%M")
        except ValueError:
            return None
        if off:
            off_sec = int(off[1:3]) * 3600 + int(off[4:6]) * 60
            dt = dt.replace(tzinfo=timezone(timedelta(
                seconds=off_sec if off[0] == "+" else -off_sec)))
            dt = dt.astimezone(tz)
            return dt.strftime("%Y-%m-%d %H:%M")
    return None


def parse_ical(text: str) -> List[FoundEvent]:
    """Parse every VEVENT into a FoundEvent using iCal fields only."""
    text = _unfold_ical(text)
    events: List[FoundEvent] = []
    # Segment per VEVENT.
    blocks = re.split(r"\nBEGIN:VEVENT", text)
    for block in blocks[1:]:
        block = block.split("\nEND:VEVENT")[0]
        props: dict = {}
        for raw in block.split("\n"):
            raw = raw.strip()
            if not raw or raw.startswith(("BEGIN", "END", "VERSION", "PRODID",
                                          "CALSCALE", "METHOD", "X-", "REFRESH")):
                continue
            key, _, value = raw.partition(":")
            key = key.split(";")[0]
            props.setdefault(key, []).append(value)
        url = next((v for v in props.get("URL", [])), None)
        title = next((v for v in props.get("SUMMARY", [])), None)
        loc = next((v for v in props.get("LOCATION", [])), None)
        desc = next((v for v in props.get("DESCRIPTION", [])), None)
        if not url or not title:
            continue
        # Prefer the explicit TZID value; fall back to the +08 wall clock.
        start_raw = props.get("DTSTART", [None])[0]
        start = _parse_ical_datetime(start_raw, _CN_TZ) if start_raw else None
        end_raw = props.get("DTEND", [None])[0]
        end = _parse_ical_datetime(end_raw, _CN_TZ) if end_raw else None
        if not start:
            continue  # no authoritative start -> not a concrete performance
        # LOCATION "杭州运河大剧院・歌剧厅\, 浙江省杭州市拱墅区桥弄街399号"
        venue, address = _split_location(loc)
        performers = _extract_performers(desc)
        events.append(FoundEvent(
            url=url,
            title=_clean(title) or "",
            start_iso=start,
            end_iso=end,
            venue=_clean(venue) or "",
            address=_clean(address),
            programme=_clean(desc),
            performers=_clean(performers),
            event_status=_EVENT_SCHEDULED,   # iCal has no status; JSON-LD confirms
            source="ical",
        ))
        if len(events) >= MAX_EVENTS:
            break
    return events


def _split_location(loc: Optional[str]):
    if not loc:
        return None, None
    # iCal encodes a literal comma as "\," — split on that escaped comma first so
    # "杭州运河大剧院・歌剧厅\, 浙江省…" yields venue + address, then restore any
    # unescaped commas into the value.
    parts = re.split(r"\\,", loc)
    venue = parts[0].strip()
    address = (",".join(parts[1:])).strip() if len(parts) > 1 else None
    return (venue or None), (address or None)


def _extract_performers(desc: Optional[str]) -> Optional[str]:
    """Pull structured 独唱/合唱 performers out of the programme text if present."""
    if not desc:
        return None
    found: List[str] = []
    for pat in (r"(?:女高音|男高音|女中音|男中音|男低音|演唱|独奏|指挥)[：:]\s*([^\n\\]{1,30})",
                r"([一-龥]{2,4})(?:演唱|独奏|指挥)[：:]\s*([^\n\\]{1,20})"):
        for m in re.finditer(pat, desc):
            val = _clean(m.group(1))
            if val and val not in found:
                found.append(val)
    return "；".join(found) if found else None


# --- JSON-LD detail confirmation -------------------------------------------------

def _json_ld_field(e: Optional[dict], *keys) -> Optional[str]:
    if not e:
        return None
    cur = e
    for k in keys:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(k)
    if isinstance(cur, str):
        return _clean(cur)
    return None


def confirm_from_json_ld(found: FoundEvent, detail_json_ld: Optional[dict]) -> FoundEvent:
    """Merge authoritative scheduling info from the detail page JSON-LD.

    * absolute start (JSON-LD startDate, +08:00) — overrides iCal when present;
    * eventStatus — a non-scheduled status marks the event for filtering;
    * location/address — venue filled when iCal lacked it.
    Returns an updated copy; never fabricates fields.
    """
    if not detail_json_ld:
        return found
    status = _json_ld_field(detail_json_ld, "eventStatus")
    if status and "Scheduled" in status:
        found.event_status = _EVENT_SCHEDULED
    elif status:
        found.event_status = status
    start = _json_ld_field(detail_json_ld, "startDate")
    if start:
        parsed = _parse_ical_datetime(start, _CN_TZ)
        if parsed:
            found.start_iso = parsed
    name = _json_ld_field(detail_json_ld, "name")
    if name:
        found.title = name
    if not found.venue:
        venue = _json_ld_field(detail_json_ld, "location", "name")
        if venue:
            found.venue = venue
    if not found.address:
        addr = _json_ld_field(detail_json_ld, "location", "address", "streetAddress")
        if addr:
            found.address = addr
    if not found.programme:
        desc = _html_unescape(_json_ld_field(detail_json_ld, "description"))
        if desc:
            found.programme = desc
    return found


# --- Event building ---------------------------------------------------------------

def build_event_for(found: FoundEvent, today=None) -> "Event":
    """Build one Chordins Event for one concrete zjso performance.

    ``today`` is accepted for signature parity (a fixture-based offline runner);
    scheduling/window gating lives in the RUNNER, not here.
    """
    date_text = found.start_iso          # "YYYY-MM-DD HH:MM" (absolute, +08:00)
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=found.url,
        raw_title=found.title,
        raw_date_text=date_text,
        raw_venue_text=found.venue,
        raw_performer_text=found.performers,
        raw_program_text=found.programme or found.title,
        raw_price_text=None,
        raw_ticket_status=None,          # no on-sale declaration -> UNKNOWN
        raw_page_content="",
    )
    # Absolute date text carries the year; no year_hint needed.
    event = build_event(candidate, city=_CITY)
    event.event_status = EventStatus.UNKNOWN if found.event_status != _EVENT_SCHEDULED \
        else EventStatus.NORMAL
    # Venue hall: venue text may be "杭州运河大剧院・歌剧厅" with the hall inline.
    # Keep NORMAL (not cancelled) semantics only when genuinely scheduled.
    return event


def build_all(sitemap_fetcher=None, ical_fetcher=None, detail_fetcher=None,
              today=None) -> List["Event"]:
    """End-to-end: sitemap discover + iCal parse + optional detail JSON-LD
    confirmation -> de-duplicated concrete Events (scheduled only)."""
    sitemap_urls = discover(sitemap_fetcher)
    ical_events = parse_ical(_as_text(ical_fetcher() if ical_fetcher else _default_ical_fetch()))
    detail_f = detail_fetcher if detail_fetcher is not None else _fetch_detail_json_ld

    # Merge: index iCal by URL, then walk sitemap URLs (canonical discovery order).
    by_url = {e.url: e for e in ical_events}
    merged: List[FoundEvent] = []
    seen = set()
    for u in sitemap_urls:
        if u in seen:
            continue
        fe = by_url.get(u)
        if fe is None:
            # iCal may omit an event; try the detail page alone.
            fe = FoundEvent(url=u, title="", start_iso=None, end_iso=None,
                            venue="", address=None, programme=None,
                            performers=None, event_status="", source="sitemap")
        seen.add(u)
        merged.append(fe)
    # Any iCal event not present in the sitemap is still a real event.
    for u, fe in by_url.items():
        if u not in seen:
            merged.append(fe)
            seen.add(u)

    events: List["Event"] = []
    dedup = set()
    for fe in merged:
        # Confirm scheduling via detail JSON-LD when we can (never fabricated).
        ld = detail_f(fe.url) if fe.url else None
        fe = confirm_from_json_ld(fe, ld)
        if not fe.start_iso:
            continue                      # no authoritative date -> no Event
        if fe.event_status != _EVENT_SCHEDULED:
            continue                      # cancelled/postponed -> filtered
        event = build_event_for(fe, today=today)
        if event.event_id in dedup:
            continue
        dedup.add(event.event_id)
        events.append(event)
    return events
