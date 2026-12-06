"""Verbier Festival Shenzhen — minimal external-page collector (M7 Wu B2).

Wu Promotion's Shenzhen Verbier Festival announcements (e.g. `news_1448`,
"Pre-sale Opens for Shenzhen Verbier Festival 2027!") link directly to the
festival's own English programme page:

    https://www.verbierfestivalshenzhen.com/en/news/index-95.html

That page is a REAL, independently-owned, structured programme: a multi-day
schedule where each concrete performance carries date + time + venue + title +
price + performers + program.  This adapter (B2 decision: a Verbier collector
IS warranted) extracts those concrete performances, keeping source attribution
on the page that actually publishes them (``verbier_festival``), never on Wu.

Honesty / conservation (mirrors the project's other Discovery/schedule
adapters):
  * Only fields the page positively states are read.  Absent fields stay
    ``None`` / empty and validate() marks the Event NEEDS_CHECK.
  * ticket_status is NEVER inferred: the page says nothing about "on sale /
    sold out / not yet", so every Event keeps ticket_status UNKNOWN.
  * A "blind-box" late-night performance (22:30, no venue/price published) is
    kept with venue=None / ticket_price=None (honest), not invented.
  * A date-range is never auto-expanded; only the explicitly listed
    performances are emitted.
  * The identity/matching/validate/lifecycle rules are untouched; this module
    only builds Events through the standard path.

Scope note (M7): this module is a fixture-driven parsing capability captured
off the REAL page for B2 verification, and is now wired into the formal
single-source Runtime ``scripts/run_verbier_festival.py`` (Task 1).  Verbier
runs as an INDEPENDENT source: the Runtime fetches the festival's own page
directly and never depends on Wu running first; provenance stays
``source=verbier_festival``.  The Runtime is NOT a published delivery and does
NOT touch ``current_run.json``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from html import unescape
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, TicketStatus
from chordins_core.pipeline import classify
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "verbier_festival"
BASE_URL = "https://www.verbierfestivalshenzhen.com/"
CITY = "深圳"
DEFAULT_HEADERS = {"User-Agent": "Chordins-Event-Crawler/1.0"}

_MONTH_NO = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}

# English venue string (as published on the real page) -> canonical pieces.
# Only strings actually observed on the real programme page are mapped; a venue
# we have not seen is carried verbatim (no guess).
_VENUE_MAP: Dict[str, Tuple[str, Optional[str], Optional[str]]] = {
    "symphony hall, shenzhen concert hall": ("深圳", "深圳音乐厅", "演奏大厅"),
    "theater studio, shenzhen concert hall": ("深圳", "深圳音乐厅", "小剧场"),
    "concert hall, 7f, antuoshan public cultural center": ("深圳", "安托山公共文化中心音乐厅", None),
}

# Instrument/role labels the page uses to name soloists (before ``Programme:``).
_SOLOIST_ROLES = {
    "violin", "viola", "cello", "double bass", "piano", "guitar",
    "soprano", "tenor", "mezzo-soprano", "mezzo", "flute", "clarinet",
    "horn", "bassoon", "trumpet", "trombone", "percussion", "timpany", "harp",
    "organ", "recorder", "oboe", "leader",
}
_PERFORMER_ROLES = {"orchestra", "ensemble", "chorus", "chamber orchestra",
                    "string quartet", "piano duo", "duo"}


class VerbierFestivalError(RuntimeError):
    """Raised for transport or structurally unusable source responses."""


@dataclass
class ParsedPerformance:
    event_date: Optional[str]
    start_time: Optional[str]
    venue: Optional[str]
    venue_hall: Optional[str]
    title: Optional[str]
    performers: Optional[str]
    conductor: Optional[str]
    soloists: Optional[str]
    program: Optional[str]
    ticket_price: Optional[str]
    source_url: str


def _clean(value: str) -> str:
    value = unescape(re.sub(r"<[^>]+>", " ", value))
    value = value.replace("\xa0", " ")
    return re.sub(r"\s+", " ", value).strip()


def _article_lines(html: str) -> List[str]:
    """Strip scripts/styles, collapse tags to newlines, return non-empty lines."""
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html or "",
                  flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", "\n", body)
    text = unescape(text)
    lines = [_clean(l) for l in text.split("\n")]
    return [l for l in lines if l]


_DAY_RE = re.compile(r"^([A-Za-z]+),\s*([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})$")
_TIME_RE = re.compile(r"^Time:?\s*(\d{1,2}:\d{2})$")
_VENUE_RE = re.compile(r"^Venue:?\s*(.*)$")
_PRICE_RE = re.compile(r"^Price \(RMB\):?\s*(.*)$")
_ROLE_RE = re.compile(r"^([A-Za-z &'-]+):\s*(.*)$")


def _venue_map(venue_text: Optional[str]):
    """Map an observed English venue string to (city, venue, venue_hall);
    returns (深圳, verbatim-text, None) for an unseen venue (honest, no guess)."""
    if not venue_text:
        return None, None, None
    low = venue_text.strip().lower()
    hit = _VENUE_MAP.get(low)
    if hit:
        return hit
    # Unseen venue string: keep it verbatim under Shenzhen (the whole programme
    # is the Shenzhen edition), no hall invented.
    return CITY, venue_text, None


def parse_schedule(html: str, source_url: str) -> List[ParsedPerformance]:
    """Parse the real programme page into one record per listed performance.

    Structure (observed on the real page): a day header like
    ``Tuesday, February 9, 2027`` begins each day; each performance starts at a
    ``Time: HH:MM`` line and carries ``Venue:``, ``Performance:`` + title,
    ``Price (RMB):``, role:name lineswashing, and ``Programme:`` + program lines
    until the next performance/day.

    Absent fields stay None; nothing is guessed.
    """
    lines = _article_lines(html)
    start = next((i for i, l in enumerate(lines)
                  if re.search(r"to (January|February|March|April|May|June|"
                               r"July|August|September|October|November|December) "
                               r"\d{1,2}, 20\d{2}", l)), 0)

    perfs: List[List[str]] = []
    cur_date: Optional[str] = None
    for l in lines[start:]:
        dm = _DAY_RE.match(l)
        if dm:
            mon = _MONTH_NO.get(dm.group(2).lower())
            if mon:
                cur_date = f"{dm.group(4)}-{mon:02d}-{int(dm.group(3)):02d}"
            continue
        if cur_date and _TIME_RE.match(l):
            perfs.append([cur_date, l])
        elif cur_date and perfs:
            perfs[-1].append(l)

    results: List[ParsedPerformance] = []
    for block in perfs:
        _date = block[0]
        rec = {"event_date": _date}
        blk = block[1:]
        roles: Dict[str, List[str]] = {}
        in_program = False
        pending_role: Optional[str] = None
        program: List[str] = []
        for j, l in enumerate(blk):
            mt = _TIME_RE.match(l)
            if mt and "start_time" not in rec:
                rec["start_time"] = mt.group(1)
                continue
            mv = _VENUE_RE.match(l)
            if mv and "venue_text" not in rec:
                rec["venue_text"] = _clean(mv.group(1))
                continue
            if l == "Performance:" and "title" not in rec:
                # title is the next non-marker, non-price line(s).  A genre
                # prefix ending in ":" (e.g. "Symphony Concert:") has its real
                # title on the FOLLOWING line ("A Radiant Night") — join it so
                # the captured title is complete, not a dangling prefix.
                title = None
                for nxt in blk[j + 1:]:
                    if nxt in ("Performance:", ""):
                        continue
                    if _PRICE_RE.match(nxt) or _VENUE_RE.match(nxt) or _TIME_RE.match(nxt):
                        break
                    nxt_role = _ROLE_RE.match(nxt)
                    if _DAY_RE.match(nxt) or (
                            nxt_role and nxt_role.group(1).strip().lower()
                            in (_SOLOIST_ROLES | _PERFORMER_ROLES | {"conductor"})):
                        break
                    if title is None:
                        title = _clean(nxt)
                    elif title.rstrip().endswith(":"):
                        title = f"{title} {_clean(nxt)}"
                    else:
                        break
                    if title and not title.rstrip().endswith(":"):
                        break
                rec["title"] = title
                continue
            mp = _PRICE_RE.match(l)
            if mp and "price" not in rec:
                price = _clean(mp.group(1))
                if not price and j + 1 < len(blk) and not _DAY_RE.match(blk[j + 1]):
                    price = _clean(blk[j + 1])
                # A pure TBC/TBD/待定 token means "no price published"; keep the
                # field absent (None) rather than carrying a non-price token.
                if price and re.fullmatch(r"(TBC|TBD|待定|以现场为准)", price, re.I):
                    price = None
                rec["price"] = price or None
                continue
            if l == "Programme:" or l == "Programme" or l == "Program:":
                in_program = True
                continue
            if in_program:
                if re.match(r"^\*+$", l) or _DAY_RE.match(l):
                    break
                # stop program collection at the next performance's Time line
                if _TIME_RE.match(l):
                    break
                program.append(l)
                continue
            mrole = _ROLE_RE.match(l)
            rolekey = (mrole.group(1).strip().lower() if mrole else None)
            if rolekey in (_SOLOIST_ROLES | _PERFORMER_ROLES | {"conductor"}):
                raw_value = _clean(mrole.group(2))
                value = raw_value.strip("、,，;；")
                if value:
                    roles.setdefault(rolekey, []).append(value)
                    # An inline value ending with a list connector (e.g.
                    # ``Conductor:Teddy Abrams、``) means another name follows
                    # on the NEXT line — keep the role pending to bind it.
                    if raw_value.rstrip().endswith(("、", ",", "，", ";")):
                        pending_role = rolekey
                else:
                    # role label with the name on the FOLLOWING line (the
                    # dominant layout on the real page: ``Conductor:`` then
                    # ``Gábor Takács-Nagy``).  Carry a pending role and bind the
                    # next non-marker, non-empty line as its name.
                    pending_role = rolekey
                continue
            if pending_role and not _TIME_RE.match(l) and not _VENUE_RE.match(l) \
                    and not _DAY_RE.match(l) and not re.match(r"^\*+$", l) \
                    and l != "Performance:" and not _PRICE_RE.match(l) \
                    and l != "Programme:" and l != "Programme" and l != "Program:":
                roles.setdefault(pending_role, []).append(_clean(l).strip("、,，;；"))
                pending_role = None
        # Resolve structured performers/conductors/soloists from the explicit
        # role labels the page provides.
        conductor = "；".join(dict.fromkeys(
            v for v in roles.get("conductor", []) if v)) or None
        performers = "；".join(dict.fromkeys(
            v for r in _PERFORMER_ROLES for v in roles.get(r, []) if v)) or None
        solo = [v for r in _SOLOIST_ROLES for v in roles.get(r, []) if v]
        # roles that carry a label but the name on a following line (e.g.
        # ``Orchestra:`` then ``Verbier Festival Chamber Orchestra``) already
        # merged via the value on the label line; cross-line role names are
        # appended where the page glued them onto the same line only, so a
        # bare label with the name on its own line is NOT linked (honest).
        soloists = "；".join(dict.fromkeys(s for s in solo if s)) or None
        city, venue, venue_hall = _venue_map(rec.get("venue_text"))
        results.append(ParsedPerformance(
            event_date=rec.get("event_date"),
            start_time=rec.get("start_time"),
            venue=venue,
            venue_hall=venue_hall,
            title=rec.get("title"),
            performers=performers,
            conductor=conductor,
            soloists=soloists,
            program="；".join(program) or None,
            ticket_price=rec.get("price"),
            source_url=source_url,
        ))
    return results


def build_events_from_schedule(
    html: str,
    source_url: str,
    today: Optional[date] = None,
) -> List[Event]:
    """Build one Event per concrete performance via the standard pipeline."""
    cutoff = today or date.today()
    events: List[Event] = []
    for perf in parse_schedule(html, source_url):
        if not perf.event_date or not perf.title:
            continue
        if _is_past(perf.event_date, cutoff):
            continue
        scope = classify.classify(
            program_text=perf.program or "",
            performer_text=perf.performers or "",
            title_text=perf.title,
        )
        event = Event(
            event_id=make_event_id(
                CITY, perf.event_date or "", perf.start_time or "",
                perf.venue or "", perf.title,
                source=SOURCE_NAME, source_url=source_url,
            ),
            event_name=perf.title,
            music_scope=scope,
            event_date=perf.event_date,
            start_time=perf.start_time,
            city=CITY,
            venue=perf.venue,
            venue_hall=perf.venue_hall,
            performers=perf.performers,
            conductor=perf.conductor,
            soloists=perf.soloists,
            program=perf.program,
            ticket_price=perf.ticket_price,
            ticket_status=TicketStatus.UNKNOWN,
            event_status="NORMAL",
            source=SOURCE_NAME,
            source_url=source_url,
            last_updated=datetime.now().astimezone().isoformat(),
        )
        validate(event)
        apply_lifecycle(event, discovery_title=event.event_name)
        events.append(event)
    return events


def _is_past(event_date: Optional[str], today: date) -> bool:
    if not event_date:
        return False
    try:
        return datetime.strptime(event_date, "%Y-%m-%d").date() < today
    except ValueError:
        return False


def fetch(url: str, timeout: int = 30) -> str:
    request = Request(url, headers=DEFAULT_HEADERS)
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read().decode(
                response.headers.get_content_charset() or "utf-8",
                errors="replace",
            )
    except Exception as exc:
        raise VerbierFestivalError(f"failed to fetch {url}: {exc}") from exc
