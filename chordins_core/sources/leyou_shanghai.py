"""Meet in Shanghai adapter — Discovery layer plus an opt-in Detail bridge.

The Recon contract confirms a public paginated list endpoint (Discovery). That
Discovery layer is deliberately thin: it has date ranges, venue and title but
no clock time, price or ticket status, so events built from it alone land in
NEEDS_CHECK.

The public SSR detail page
(``https://www.meet-in-shanghai.net/cn/{subject}/{translatorFile}/``) is the
same source's own enrichment (96%+ reachable, plain server-rendered HTML). It
adds the per-session 时间段 (date + HH:MM), 参考价 (price) and 购票渠道 (channel)
that Discovery lacks. This module exposes a pure ``parse_detail`` plus an
opt-in ``enrich_detail`` seam on ``records_to_events``: when a caller supplies
a detail-returning callable, the matching per-date clock time and price are
merged into the candidate *before* ``build_event``, so an event with an
explicit date+time can legitimately reach VERIFIED.

No schema changes: there is no Event slot for 购票渠道 (channel), so it is
surfaced through ``DetailInfo.channel`` for the caller, never forced into the
Event. Ticket status is never fabricated from the presence/absence of a
channel link — it stays UNKNOWN unless Discovery itself supplies one.
"""
import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.lifecycle import apply_lifecycle


SOURCE_NAME = "meet-in-shanghai"
BASE_URL = "https://api1.meet-in-shanghai.net"
DISCOVERY_PATH = "/api/place/public/page"
DETAIL_BASE_URL = "https://www.meet-in-shanghai.net"


@dataclass
class DetailInfo:
    """Enrichment recovered from the public SSR detail page (not the Event
    schema — the Event has no slot for ``channel``/``intro``)."""

    time_map: Dict[str, str] = field(default_factory=dict)  # {YYYY-MM-DD: HH:MM}
    price: Optional[str] = None                             # e.g. "80/120/180/300"
    channel: Optional[str] = None                           # e.g. "保利" (no Event slot)
    intro: Optional[str] = None                             # 介绍 prose (often empty)


class LeyouShanghaiError(RuntimeError):
    """Raised for transport, malformed-response, or API business errors."""


@dataclass
class DiscoveryPage:
    records: List[Dict[str, Any]]
    total: int
    pages: int
    current: int
    size: int


def _require_success(payload: Dict[str, Any]) -> Dict[str, Any]:
    code = payload.get("code")
    if code != 200 and str(code) != "200":
        raise LeyouShanghaiError(
            f"Meet in Shanghai business code {code!r}: "
            f"{payload.get('message') or payload.get('msg') or 'request failed'}"
        )
    data = payload.get("data")
    if not isinstance(data, dict):
        raise LeyouShanghaiError("Meet in Shanghai response has no data object")
    return data


def parse_page(payload: Dict[str, Any], current: int = 1, size: int = 100) -> DiscoveryPage:
    data = _require_success(payload)
    records = data.get("records")
    if not isinstance(records, list):
        raise LeyouShanghaiError("Meet in Shanghai response has no records list")
    pages = data.get("pages") or 0
    total = data.get("total") or 0
    return DiscoveryPage(
        records=[item for item in records if isinstance(item, dict)],
        total=int(total),
        pages=int(pages),
        current=current,
        size=size,
    )


def parse_date_timer(value: Optional[str]) -> List[str]:
    """Extract only explicit YYYY-MM-DD values; never infer missing years."""
    if not value:
        return []
    dates: List[str] = []
    for segment in re.split(r"[,，]", str(value)):
        found = re.findall(r"\d{4}-\d{2}-\d{2}", segment)
        for date in found:
            if date not in dates:
                dates.append(date)
    return dates


def detail_time_map(raw_time_period: Optional[str]) -> Dict[str, str]:
    """Split the SSR 时间段 value into ``{date: HH:MM}``.

    Real values look like ``2026-09-22-2026-09-22 19:30`` or
    ``2026-09-22-2026-09-22 19:30,2026-09-23-2026-09-23 19:30``. A segment with
    equal start/end dates is a concrete per-session datetime. If the two dates
    differ (a true open range), the exact day is ambiguous -> we do NOT guess a
    time for any specific day (never fabricate). Only exact-equal-date segments
    contribute.
    """
    if not raw_time_period:
        return {}
    result: Dict[str, str] = {}
    for segment in re.split(r"[,，;；]", str(raw_time_period)):
        m = re.fullmatch(
            r"\s*(\d{4}-\d{2}-\d{2})\s*[-–—~～]\s*(\d{4}-\d{2}-\d{2})\s+(\d{1,2}:\d{2})\s*",
            segment,
        )
        if not m:
            continue
        start, end, t = m.groups()
        if start == end:
            result[start] = t
    return result


def parse_detail(html: Optional[str]) -> Optional[DetailInfo]:
    """Parse the public SSR detail page into a :class:`DetailInfo`.

    Returns ``None`` when the content is not a recognizable detail page (e.g.
    an error/redirect page has no ``.con_bott`` label blocks), so the bridge
    degrades to Discovery-only rather than mis-filling fields.
    """
    if not html:
        return None
    values: Dict[str, str] = {}
    blocks = re.findall(
        r'<span class="text_18_1">(.*?)</span>\s*<span class="text-colon">：?</span>\s*<span class="text_19_1">(.*?)</span>',
        html,
        re.S,
    )
    if not blocks:
        return None
    for label, value in blocks:
        label_clean = label.strip()
        value_clean = re.sub(r"<[^>]+>", " ", value)
        value_clean = re.sub(r"\s+", " ", value_clean).strip()
        values[label_clean] = value_clean

    time_period = values.get("时间段") or values.get("演出时间") or ""
    price = values.get("参考价")
    channel = values.get("购票渠道")
    intro = values.get("介绍")

    info = DetailInfo(time_map=detail_time_map(time_period))
    if price:
        info.price = price
    if channel:
        info.channel = channel
    if intro:
        info.intro = intro
    return info


def fetch_detail(
    record: Dict[str, Any],
    timeout: int = 20,
) -> Optional[str]:
    """Fetch the public SSR detail page for a Discovery record.

    Returns the raw HTML, or ``None`` on any failure so the caller can fall
    back to Discovery-only. This is the network seam; pure parsing lives in
    :func:`parse_detail`.
    """
    slug = record.get("translatorFile")
    subject = record.get("subjectCode")
    if not slug or not subject:
        return None
    try:
        from urllib.parse import quote

        url = f"{DETAIL_BASE_URL}/cn/{quote(subject)}/{quote(slug)}/"
        request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                return None
            return response.read().decode("utf-8", "replace")
    except Exception:
        return None


def get_detail(
    record: Dict[str, Any],
    fetch: Callable[[Dict[str, Any]], Optional[str]] = fetch_detail,
    timeout: int = 20,
) -> Optional[DetailInfo]:
    """Convenience: fetch then parse a record's detail page. Injectable
    ``fetch`` keeps tests offline (pure ``parse_detail`` against fixtures)."""
    html = fetch(record)
    return parse_detail(html) if html else None


def _city_from_record(record: Dict[str, Any]) -> Optional[str]:
    text = " ".join(
        str(record.get(key) or "") for key in ("address", "district")
    )
    if "上海" in text or "Shanghai" in text:
        return "上海"
    return None


def source_url(record: Dict[str, Any]) -> Optional[str]:
    subject = record.get("subjectCode")
    slug = record.get("translatorFile")
    if not subject or not slug:
        return None
    return f"{DETAIL_BASE_URL}/cn/{subject}/{slug}"


def _record_to_candidates(record: Dict[str, Any]) -> List[RawCandidate]:
    title = record.get("title")
    slug = record.get("translatorFile")
    if not title or not slug:
        return []

    dates = parse_date_timer(record.get("dateTimer"))
    if not dates:
        dates = [None]

    raw_page = json.dumps(record, ensure_ascii=False, sort_keys=True)
    discovered_at = datetime.now(timezone.utc).isoformat()
    return [
        RawCandidate(
            candidate_id=str(slug),
            source=SOURCE_NAME,
            source_url=source_url(record) or "",
            raw_title=str(title),
            raw_date_text=date,
            raw_venue_text=record.get("venueName"),
            raw_performer_text=None,
            raw_program_text=None,
            raw_price_text=None,
            raw_ticket_status=None,
            raw_page_content=raw_page,
            discovered_at=discovered_at,
        )
        for date in dates
    ]


def records_to_candidates(records: List[Dict[str, Any]]) -> List[RawCandidate]:
    candidates: List[RawCandidate] = []
    for record in records:
        candidates.extend(_record_to_candidates(record))
    return candidates


def _is_past_event_date(event_date: Optional[str], today: date) -> bool:
    """R2: only an explicit, parseable YYYY-MM-DD strictly before ``today`` is
    treated as past. Missing dates and unparseable/invalid dates are never
    dropped (LeYou carries many undated discovery records)."""
    if not event_date:
        return False  # no date -> keep
    try:
        day = datetime.strptime(event_date, "%Y-%m-%d").date()
    except ValueError:
        return False  # unparseable/invalid -> keep (never mis-drop)
    return day < today


def _enrich_candidate(
    candidate: RawCandidate,
    detail: Optional[DetailInfo],
) -> RawCandidate:
    """Merge per-date time + price from a detail page into a candidate.

    Writes into candidate.raw_date_text / raw_price_text so the existing
    ``build_event`` seam picks them up without any pipeline change. Only a
    concrete per-date clock time is merged; missing times / multi-date ranges
    are left untouched (never guess a default). The 购票渠道 (channel) has no
    Event slot and is intentionally not written here.
    """
    if detail is None:
        return candidate
    if detail.price and not candidate.raw_price_text:
        # Discovery may already carry a price; DetailInfo is the same source's
        # richer field, so prefer it only when Discovery had nothing.
        candidate.raw_price_text = detail.price
    date_text = (candidate.raw_date_text or "").strip()
    time_ = detail.time_map.get(date_text)
    if time_:
        # raw_date_text is an ISO date; append the time so build_event's
        # "YYYY-MM-DD HH:MM" branch yields both event_date and start_time.
        candidate.raw_date_text = f"{date_text} {time_}"
    return candidate


def records_to_events(
    records: List[Dict[str, Any]],
    today: Optional[date] = None,
    enrich_detail: Optional[Callable[[Dict[str, Any]], Optional[DetailInfo]]] = None,
):
    """Build validated Events without changing the shared pipeline.

    RawCandidate intentionally has no city field.  Keep the source-specific
    city evidence alongside the source record, then pass it through the
    existing ``build_event`` seam.  Only an explicit Shanghai marker in the
    source record is accepted; other records remain unassigned.

    R2 (Batch 3): this is LeYou's only past-date gate. Events whose explicit
    event_date is strictly before ``today`` are skipped and never surfaced.
    today / future / undated / unparseable events are always retained.
    ``today`` defaults to the real date and is injectable for deterministic
    tests, mirroring the existing ``sso.discover(today=...)`` seam.

    ``enrich_detail`` is the optional Detail bridge: a callable ``record ->
    Optional[DetailInfo]``. When supplied anda DetailInfo is returned, each
    candidate's matching per-date clock time and price are merged before
    ``build_event``. Default ``None`` preserves the Discovery-only behavior
    exactly (all the existing tests keep passing).
    """
    cutoff = today or date.today()
    events = []
    for record in records:
        city = _city_from_record(record) or ""
        try:
            detail = enrich_detail(record) if enrich_detail else None
        except Exception:
            # Bridge failures must never break the Discovery path.
            detail = None
        for candidate in _record_to_candidates(record):
            if detail is not None:
                _enrich_candidate(candidate, detail)
            event = build_event(candidate, city=city)
            if _is_past_event_date(event.event_date, cutoff):
                continue
            # HR-3: a discovery-layer cancel marker in the title must NOT mark
            # the event CANCELLED; apply_lifecycle only downgrades data_status to
            # NEEDS_CHECK (event_status stays NORMAL). SOLD_OUT/CLOSED are never
            # derived into CANCELLED by the lifecycle helper.
            apply_lifecycle(event, discovery_title=event.event_name)
            events.append(event)
    return events


def parse_discovery(payload: Dict[str, Any], current: int = 1, size: int = 100) -> DiscoveryPage:
    return parse_page(payload, current=current, size=size)


def fetch_page(
    site_code: str = "cn",
    site_id: int = 4,
    current: int = 1,
    size: int = 100,
    search_key: str = "音乐会",
    timeout: int = 20,
) -> DiscoveryPage:
    if not site_code:
        raise ValueError("site_code is required by the public API")
    if current < 1:
        raise ValueError("current must be >= 1")
    if size < 1 or size > 100:
        raise ValueError("size must be between 1 and 100")

    params = {"siteCode": site_code, "siteId": site_id, "current": current, "size": size}
    if search_key:
        params["searchKey"] = search_key
    url = f"{BASE_URL}{DISCOVERY_PATH}?{urlencode(params)}"
    request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise LeyouShanghaiError(f"HTTP status {response.status}")
            payload = json.loads(response.read().decode("utf-8"))
    except LeyouShanghaiError:
        raise
    except Exception as exc:
        raise LeyouShanghaiError(f"request failed: {exc}") from exc
    return parse_discovery(payload, current=current, size=size)


def discover_candidates(
    site_code: str = "cn",
    search_key: str = "音乐会",
    max_pages: Optional[int] = None,
    size: int = 100,
    limit: Optional[int] = None,
) -> List[RawCandidate]:
    """Fetch pages until the source ends, or until ``limit`` is reached."""
    if limit is not None and limit < 0:
        raise ValueError("limit must be >= 0")
    if limit == 0:
        return []
    first = fetch_page(site_code=site_code, current=1, size=size, search_key=search_key)
    pages = first.pages or 1
    if max_pages is not None:
        pages = min(pages, max_pages)
    candidates = records_to_candidates(first.records)
    if limit is not None and len(candidates) >= limit:
        return candidates[:limit]
    for current in range(2, pages + 1):
        page = fetch_page(site_code=site_code, current=current, size=size, search_key=search_key)
        candidates.extend(records_to_candidates(page.records))
        if limit is not None and len(candidates) >= limit:
            return candidates[:limit]
    return candidates
