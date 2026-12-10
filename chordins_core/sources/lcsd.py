"""LCSD — Leisure & Cultural Services Department (康乐及文化事务署), Hong Kong
official music-programme DISCOVERY adapter. HK-LCSD task.

Verified 2026-12-10 (see R3_HONGKONG_SOURCE_PORTFOLIO_PRECHECK.md and
HK_LCSD_IMPLEMENTATION_REPORT.md). The official programme site is a JS shell
whose data loads from *public XML files* (no auth, no anti-bot, no JS-gated
content):

  Discovery (programme index, NOT a full catalogue -> "先发现后完善"):
    GET /CE/CulturalService/Programme/tc/music/xml/section_highlight.xml
        -> <item> per programme:
           page_id / page_type / item_status / parent_page_id /
           title / desc / start_date / end_date /
           main_section_page_path (e.g. "../music/programs_2031.html")

  Confirmation (concrete performances), public SSR HTML detail page:
    GET /CE/CulturalService/Programme/tc/{section}/programs_{page_id}.html
        -> walls-clock date+time ("11.12.2026 (五) 19:30" / "11.12.26"),
           venue (香港大會堂音樂廳 / 元朗劇院 / …), HK$ prices, title.

TIME semantics — verified fixpoint, NOT a guess:
  * The detail pages show HK WALL-CLOCK directly (no UTC offset anywhere):
    e.g. "11.12.2026 (五) 19:30" = 2026-12-11 19:30 Asia/Hong_Kong. The XML
    start_date/end_date cross-check the same date (2031: XML start=2026-12-11
    == detail 11.12.26). So the adapter feeds build_event the HK-local wall-clock
    string "YYYY-MM-DD HH:MM" directly (NO timezone shift — the site already
    renders Asia/Hong_Kong local time, unlike HKAF where StartTime was true UTC).
  * A performance whose date/time cannot be parsed is DROPPED (never guessed).

DISCOVERY vs CONFIRMED (Chordin core principle: 先确认真实场次再入 Event):
  * A programme has a "lead" (title + date-range from XML) but NOT yet concrete
    date+time+venue -> it stays as a discovered LEAD only: NO Event is built, it
    is not entered into M4. It is recorded in the audit NDJSON as a lead row for
    later maturity. We do NOT invent a new DB / lifecycle system for this — the
    lead is just audited (observations) and not projected as a recommendable row.
  * Only performances with a CONFIRMED concrete date + time (+ a positively-HK
    venue) become Events.
  * Multi-session programmes (several dates/times on one detail page) -> one
    Event per concrete session.

CITY & HK venue gate:
  * Source identity is the HK government (Leisure & Cultural Services Department
    of the HKSAR), so the city is 香港; BUT we still positively verify each
    venue against a HK-signal set (venue text with a known HK district/operator
    word). A venue that matches no HK signal is DROPPED rather than mislabelled.
    (元朗劇院 / 大埔文娛中心 / 香港文化中心 / 香港大會堂 / 香港太空館 / 荃灣大會堂 …)

CLASSIFICATION boundary (honest, no source-favouring):
  * music_scope decided SOLELY by the frozen Chinese-keyword classifier on the
    real 繁中/簡中 title + programme text. 中乐 (香港愛樂民樂團), 讲座 (無伴奏合唱
    示範講座), 舞蹈 (朱仟青) etc are NOT forced CLASSICAL — they keep their honest
    rating (中乐/舞 -> None or NON_CLASSICAL; a real 學會中文 form-word reaches
    CLASSICAL where the frozen word-sets fire). We never lower the bar because
    the source is official.
  * Simplifed-Chinese text where the page is rendered via 繁中 (tc) is kept as-is;
    the classifier's Simplified word-sets still match shared Simplified/Traditional
    characters (独奏会/大提琴/交响... if present in the title text).

TICKET / PRICE honesty:
  * The detail page shows HK$ tiers and a "立即購買" (URBTIX buy link), but that
    link does NOT mean on-sale: LCSD pages often open the shop before tickets
    are liveaine, so ticket_status is NEVER inferred from price or the buy link.
    ticket_status stays UNKNOWN unless an explicit on-sale/sold-out token appears
    (it does not in these pages). price text is kept verbatim; it is NOT treated
    as sale evidence.

Frozen building blocks reused UNCHANGED: build_event / validate /
make_event_id / classify / normalize / audit_log / sqlite_store. City config
香港 -> Asia/Hong_Kong already added by R2 owner approval. No Frozen Core /
classifier / recommendation / schema edits. No cross-source auto merge.

The PAST-DATE GATE (keep today+) and the 30-day product window stay in the
RUNNER and downstream filter respectively — never here.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Callable, List, Optional, Tuple
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from chordins_core.pipeline.build_event import build_event, RawCandidate

SOURCE_NAME = "lcsd"

# Public XML discovery index (Simplified/Traditional "tc" face, content-equivalent
# Chinese title text that the frozen classifier can see).
MUSIC_XML_URL = ("https://www.lcsd.gov.hk/CE/CulturalService/Programme/tc/music/"
                 "xml/section_highlight.xml")
# Detail page base (SSR HTML, HK wall-clock times).
DETAIL_PAGE_BASE = "https://www.lcsd.gov.hk/CE/CulturalService/Programme/tc"

DEFAULT_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "Chordins-hk-lcsd/1.0"),
    "Accept": "application/xml,text/html,*/*",
}

# Positive Hong-Kong venue / district signals covering the LCSD venue matrix
# (香港文化中心 / 香港大會堂 / 香港太空館 / 元朗劇院 / 大埔文娛中心 / 荃灣大會堂 / …).
# A venue matching none of these is dropped, never guessed 香港.
_HK_VENUE_SIGNALS = (
    "香港", "元朗", "大埔", "荃灣", "荃湾", "沙田", "屯門", "屯门", "北區", "北区",
    "西貢", "西贡", "東涌", "东涌", "大嶼山", "大屿山", "觀塘", "观塘", "深水埗",
    "大會堂", "大会堂", "文娛中心", "文娱中心", "文化中心", "演講廳", "演讲厅",
    "演奏廳", "演奏厅", "黑盒", "大館", "大馆", "西九",
)

_MONTH_CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
             "七": 7, "八": 8, "九": 9, "十": 10, "十一": 11, "十二": 12}


class LCSDError(RuntimeError):
    """Transport, malformed-XML, or non-recoverable business error."""


@dataclass
class ProgrammeLead:
    """A DISCOVERED programme (from the XML index) — a LEAD, not yet a concrete
    performance. No Event is built from a Lead alone."""
    page_id: str
    title: Optional[str]
    start_date: Optional[str]     # "YYYY-MM-DD" (from XML, may be empty)
    end_date: Optional[str]
    detail_path: Optional[str]    # "../music/programs_2031.html" (relative)
    item_status: Optional[str]

    @property
    def section(self) -> Optional[str]:
        """'music' / 'dance' from the detail path."""
        if not self.detail_path:
            return None
        m = re.search(r"\.\./([a-z_]+)/programs_", self.detail_path)
        return m.group(1) if m else None


@dataclass
class Performance:
    """One CONFIRMED concrete performance (一一对应一个 Event)."""
    start_local_iso: str   # "YYYY-MM-DD" (HK wall-clock)
    start_local_hm: str    # "HH:MM"
    title: Optional[str]
    venue_address: Optional[str]
    price_hint: Optional[str]
    source_url: str        # official detail page


# --- XML discovery -----------------------------------------------------------
def _strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _clean(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    import html as _html
    s = " ".join(str(v).split())
    s = _html.unescape(s)
    return s or None


def parse_xml(xml: str) -> List[ProgrammeLead]:
    """Parse the section_highlight.xml into programme leads."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise LCSDError(f"bad XML: {exc}") from exc
    leads: List[ProgrammeLead] = []
    for item in root.iter("item"):
        d = {}
        for child in item:
            key = _strip_ns(child.tag)
            d[key] = (child.text or "").strip()
        pid = d.get("page_id", "")
        if not pid:
            continue
        leads.append(ProgrammeLead(
            page_id=pid,
            title=_clean(d.get("title")),
            start_date=_clean(d.get("start_date")),
            end_date=_clean(d.get("end_date")),
            detail_path=_clean(d.get("main_section_page_path")),
            item_status=_clean(d.get("item_status")),
        ))
    return leads


def filter_future(leads: List[ProgrammeLead], today: date) -> List[ProgrammeLead]:
    """Keep only leads that are not clearly in the past / inactive.

    * ``item_status == "ended"`` (e.g. old brochure downloads) is dropped — it is
      explicitly a historical/inactive record, not a live lead.
    * A lead dated strictly before today (start_date < today) is dropped.
    * A dated (today+) or undated-but-not-ended lead stays as a LEAD (not an Event).
    """
    g = today.isoformat()
    future = []
    for l in leads:
        if (l.item_status or "").strip() == "ended":
            continue
        if l.start_date and l.start_date < g:
            continue
        future.append(l)
    return future


# --- detail confirmation (SSR HTML) ------------------------------------------
# Date formats seen: "11.12.2026 (五)" (DD.MM.YYYY) and "11.12.26" (DD.MM.YY),
# each followed by the wall-clock HH:MM (often after <br/>).
_DATE_TIME_RE = re.compile(
    r"(\d{1,2})\.(\d{1,2})\.(\d{2,4})\s*\(?[^<\d]{0,6}\)?\s*(?:<br\s*/?>)?\s*(\d{1,2}):(\d{2})",
    re.S,
)


def _norm_year(yy: str) -> int:
    y = int(yy)
    return 2000 + y if y < 100 else y


def _parse_performances(html: str) -> List[Tuple[str, str]]:
    """Return deduped (YYYY-MM-DD, HH:MM) wall-clock performances from a detail page."""
    out = []
    seen = set()
    for m in _DATE_TIME_RE.finditer(html):
        dd, mo, yy, hh, mm = m.groups()
        try:
            dt = datetime(_norm_year(yy), int(mo), int(dd), int(hh), int(mm))
        except ValueError:
            continue
        key = (dt.strftime("%Y-%m-%d"), f"{int(hh):02d}:{int(mm):02d}")
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def _extract_venue(html: str) -> Optional[str]:
    venues = re.findall(
        r"([一-鿿]{2,16}(?:音樂廳|演奏廳|大會堂|文化中心|文娛中心|演講廳|"
        r"黑盒劇場|黑盒剧场|劇院|Stadium|Amphitheatre|Centre|Hall|Theatre))",
        html,
    )
    # prefer one that contains a HK signal
    for v in venues:
        if any(sig in v for sig in _HK_VENUE_SIGNALS):
            return _clean(v)
    return _clean(venues[0]) if venues else None


def _is_hk_venue(venue: Optional[str]) -> bool:
    if not venue:
        return False
    return any(sig in venue for sig in _HK_VENUE_SIGNALS)


def _extract_prices(html: str) -> Optional[str]:
    prices = re.findall(r"\$\s?(\d{1,4})", html)
    if not prices:
        return None
    seen = []
    for p in prices:
        if p not in seen:
            seen.append(p)
    return ", ".join("$" + p for p in seen)


def _detail_title(html: str) -> Optional[str]:
    m = re.search(r"<title>\s*[^,]*,?(.*?)</title>", html, re.S)
    if not m:
        return None
    t = _clean(m.group(1))
    return t or None


def parse_detail(html: str, lead: ProgrammeLead) -> Tuple[List[Performance], Optional[str]]:
    """Confirm concrete performances from a detail page.

    Returns (performances, page_title). A page with no parseable performance or
    no positively-HK venue yields an empty (no Events) — stays a LEAD only.
    """
    perfs = _parse_performances(html)
    venue = _extract_venue(html)
    if not perfs:
        return [], None
    # A page may hold several venues (e.g. 荃灣 + 元朗 in one brochure) — we only
    # confirm performances when the venue is positively HK.
    if not _is_hk_venue(venue or "") and not any(
            any(sig in (v or "") for sig in _HK_VENUE_SIGNALS) for v in [venue]):
        return [], None
    title = _detail_title(html) or lead.title
    price = _extract_prices(html)
    # detail page URL for source_url (relative path -> absolute)
    # main_section_page_path like "../music/programs_2031.html"
    rel = lead.detail_path or ""
    if rel.startswith("../"):
        rel = rel[3:]
    url = f"{DETAIL_PAGE_BASE}/{rel}"
    return ([Performance(
        start_local_iso=d, start_local_hm=t, title=title,
        venue_address=venue, price_hint=price, source_url=url,
    ) for d, t in perfs], title)


# --- transport ---------------------------------------------------------------
def _get(url: str) -> bytes:
    req = Request(url, headers=DEFAULT_HEADERS, method="GET")
    with urlopen(req, timeout=30) as resp:
        if resp.status != 200:
            raise LCSDError(f"HTTP {resp.status} from {url}")
        return resp.read()


def discover(fetcher: Optional[Callable[[], str]] = None) -> List[ProgrammeLead]:
    """Fetch the XML and return programme leads."""
    if fetcher is not None:
        xml = fetcher()
    else:
        xml = _get(MUSIC_XML_URL).decode("utf-8", "replace")
    return parse_xml(xml)


def build_performance_event(perf: Performance, today: Optional[date] = None) -> "Event":
    """Build one Event for one CONFIRMED performance (HK wall-clock, no tz shift)."""
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=perf.source_url,
        raw_title=perf.title or "",
        raw_date_text=f"{perf.start_local_iso} {perf.start_local_hm}",
        raw_venue_text=perf.venue_address or "",
        raw_performer_text=None,
        raw_program_text=perf.title or "",
        raw_price_text=perf.price_hint,
        raw_ticket_status=None,   # price / buy-link are NOT sale evidence -> UNKNOWN
        raw_page_content="",
    )
    return build_event(candidate, city="香港", year_hint=int(perf.start_local_iso[:4]))


def build_confirmed_from_fetcher(xml_fetcher=None, detail_fetcher=None,
                                 today: Optional[date] = None):
    """End-to-end: XML discovery -> future leads -> confirm each detail page ->
    one Event per CONFIRMED concrete HK performance. Returns (events, leads)."""
    leads = discover(xml_fetcher)
    leads = filter_future(leads, today or date.today())
    fetch = detail_fetcher or (
        lambda lead: _get(_detail_url(lead)).decode("utf-8", "replace"))
    events: List["Event"] = []
    for lead in leads:
        try:
            html = fetch(lead)
            perfs, _ = parse_detail(html, lead)
            for p in perfs:
                events.append(build_performance_event(p, today=today))
        except Exception as exc:  # one detail must not kill the run
            print(f"  lcsd: skip {lead.page_id} {lead.title}: "
                  f"{exc}", file=__import__("sys").stderr)
            continue
    return events, leads


def _detail_url(lead: ProgrammeLead) -> str:
    rel = (lead.detail_path or "").lstrip(".")
    if rel.startswith("/"):
        rel = rel[1:]
    return f"{DETAIL_PAGE_BASE}/{rel}"
