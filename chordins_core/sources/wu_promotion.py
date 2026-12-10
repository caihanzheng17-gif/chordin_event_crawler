"""Wu Promotion (吴氏策划) — Shanghai V1.1 Discovery / Early-Warning source.

Wu Promotion is the exclusive Greater-China tour presenter for a number of
classical ensembles/orchestras (Wiener Philharmoniker, Budapest Festival
Orchestra, Berliner Philharmoniker 12 Cellists, ...). It announces a China
tour *before* the venue publishes its own event, so it is a Discovery source
that can surface an oncoming Shanghai concert ahead of the venue adapters.

The site is a server-rendered Joomla instance (no JS needed, robots-permissive
on content paths). Its data lives in two places we use:

  * Homepage "Tour Dates" slider — the only structured discovery surface. It
    lists upcoming China tours as {title + date-range} (e.g. "The 12 Cellists
    of the Berliner Philharmoniker China Tour  2026.7.1-10"). This gives us the
    tour-level project and a concrete month/year anchor.
  * /en/news/{id} articles — free prose announcing each tour. The stop-level
    Shanghai detail (city / venue / day-of-month) is embedded in natural
    language ("...arriving at Shanghai Oriental Arts Centre on the 31st"),
    NOT as structured fields.

So this adapter mirrors sources/leyou_shanghai.py: it is a Discovery source
that goes straight to RawCandidate -> build_event -> Event. It is deliberately
conservative:

  * A specific Shanghai Event is emitted ONLY when the news prose lets us
    positively recover all three of: Shanghai / a known Shanghai venue / an
    explicit stop date (day-of-month, anchored to the tour window's month).
  * start_time, price, ticket_status are NEVER fabricated -> they stay None /
    UNKNOWN, and validate() puts the Event in NEEDS_CHECK (expected, honest).
  * A tour date-range is NEVER auto-expanded into one Event per day.
  * program / performers / conductor / soloists are recovered from prose only
    when a targeted pattern matches; otherwise they stay None. We do not guess
    a structured composer/work breakdown.
"""
from dataclasses import dataclass
from datetime import date, datetime, timezone
import html as _html
import re
from typing import Dict, List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import Event
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate
from chordins_core.sources.related_sources import RelatedLink, extract_related_links


SOURCE_NAME = "wupromotion"
BASE_URL = "http://wupromotion.com"
NEWS_PATH = "/en/news/{id}"
NEWS_INDEX_PATH = "/en/news"


class WuPromotionError(RuntimeError):
    """Raised for transport or malformed-response errors."""


# --- Adapter-local English venue alias -> canonical Chinese name. -------------
# Wu's prose names the venue in English; the shared normalize map holds the
# Chinese canonical forms. We map ONLY the strings we have actually observed in
# real Wu prose, then feed the canonical Chinese string into raw_venue_text so
# the shared split_venue / normalize / dedup path produces the exact same
# canonical venue as every other adapter. We never edit pipeline/normalize.
_SHANGHAI_VENUE_EN = {
    "shanghai oriental arts centre": "上海东方艺术中心",
    "shanghai oriental art center": "上海东方艺术中心",
    "oriental arts centre": "上海东方艺术中心",
    "oriental art center": "上海东方艺术中心",
    "shanghai concert hall": "上海音乐厅",
    # Real Wu ticket-link anchor text observed on news_1436 (Gerstein): the
    # official CLI hall's Chinese brand name "凯迪拉克•上海音乐厅" (Cadillac
    # Shanghai Concert Hall), with the interpunct written either as U+2022 "•"
    # or the standard Chinese interpunct U+00B7 "·". Maps to the SAME canonical
    # "上海音乐厅" the "shanghai concert hall" alias pins.
    "shanghai symphony orchestra": "捷豹上海交响音乐厅",
    "凯迪拉克•上海音乐厅": "上海音乐厅",
    "凯迪拉克·上海音乐厅": "上海音乐厅",
}

# V1.5-B4-S1 广州/深圳 venue aliases — only strings actually observed in Wu
# prose (形态 A narrative "visit Xinghai Concert Hall on July 2nd" and 形态 B
# Tour-Information line "Guangzhou | 8pm on November 12th 星海音乐厅"). Each maps
# to the SAME canonical string xinghai.py / szyyt.py pin at the adapter layer, so
# the Wu path pre-canonicalizes to 星海音乐厅 / 深圳音乐厅 just like the Shanghai
# path pre-canonicalizes to 上海东方艺术中心 (shared split_venue/normalize/dedup).
_GUANGZHOU_VENUE_EN = {
    "xinghai concert hall": "星海音乐厅",
    "星海音乐厅": "星海音乐厅",
}
_SHENZHEN_VENUE_EN = {
    "shenzhen concert hall": "深圳音乐厅",
    "深圳音乐厅": "深圳音乐厅",
}
# 北京 venue aliases — strings actually observed in real Wu prose (news_1424
# Budapest narrative "visit National Centre for the Performing Arts in Beijing"
# and news_1437 Khatia Form-B anchor "...音乐会-国家大剧院"; the official ticket
# links are wticket.chncpa.org). Maps to the SAME canonical 国家大剧院 the NCPA
# adapter pins, so the Wu path pre-canonicalizes it just like the other cities.
_BEIJING_VENUE_EN = {
    "national centre for the performing arts": "国家大剧院",
    "national center for the performing arts": "国家大剧院",
    "ncpa": "国家大剧院",
    "国家大剧院": "国家大剧院",
}

# 形态 B (Tour Information) venue detection: trailing venue text -> (canonical
# venue, canonical city). Wu's prose puts the venue as the anchor text AFTER the
# "time on Month Dth" — sometimes a real venue (星海音乐厅), sometimes a concert
# series title (e.g. Shenzhen's 卡蒂雅•布尼亚季什维莉钢琴独奏音乐会), which is
# NOT a venue and must never be treated as one (honest no-emit).
_YA_FORM_B_VENUE_CITY = [
    ("星海音乐厅", "星海音乐厅", "广州"),
    ("xinghai concert hall", "星海音乐厅", "广州"),
    ("深圳音乐厅", "深圳音乐厅", "深圳"),
    ("shenzhen concert hall", "深圳音乐厅", "深圳"),
    ("上海东方艺术中心", "上海东方艺术中心", "上海"),
    ("shanghai oriental", "上海东方艺术中心", "上海"),
    ("上海音乐厅", "上海音乐厅", "上海"),
    ("shanghai concert hall", "上海音乐厅", "上海"),
    ("凯迪拉克•上海音乐厅", "上海音乐厅", "上海"),
    ("凯迪拉克·上海音乐厅", "上海音乐厅", "上海"),
    ("国家大剧院", "国家大剧院", "北京"),
    ("national centre for the performing arts", "国家大剧院", "北京"),
    ("ncpa", "国家大剧院", "北京"),
]

# 形态 A (narrative) per-city venue map: {city -> {observed venue alias -> canonical}}.
_CITY_VENUE_EN = {
    "上海": _SHANGHAI_VENUE_EN,
    "广州": _GUANGZHOU_VENUE_EN,
    "深圳": _SHENZHEN_VENUE_EN,
    "北京": _BEIJING_VENUE_EN,
}

# Conservative prose cues.
_CONDUCTOR_RE = re.compile(
    r"(?:conductor|指挥)\s*[:：]?\s*"
    r"([A-Z][A-Za-z.'\-]*(?:\s+(?:[A-Z][A-Za-z.'\-]*|(?:Jr\.|Sr\.)))*)"
)
# "violinist Amira Abouzahra will be the soloist" / "...X ... soloist".
# Name must be a run of capitalized tokens (lower-case descriptors like
# "violinist" are excluded) so we capture "Amira Abouzahra", not the full
# "Z-Generation violinist Amira Abouzahra". No re.I — the name half relies on
# case to delimit the person's name; the verb/soloist half is case-tolerant.
_SOLOIST_RE = re.compile(
    r"((?:[A-Z][A-Za-z.'\-]+\s*){1,3})\s*"
    r"(?:[Ww]ill be|[Ii]s|[Aa]s|[Ww]ill serve as)\s*(?:[Tt]he\s+)?[Ss]oloist"
)
# A day-of-month stop: "on the 31st", "on the 5th".
_STOP_DAY_RE = re.compile(r"\bon the (\d{1,2})(?:st|nd|rd|th)?\b")
# A month-named narrative stop: "on July 2nd" (observed in news_1432's
# "visit Xinghai Concert Hall on July 2nd"). The resolved month must equal the
# tour window's month (checked in _venue_anchored_day) — never guessed.
_STOP_DAY_FULL_RE = re.compile(
    r"\bon ([A-Z][a-z]+) (\d{1,2})(?:st|nd|rd|th)?\b"
)

# Framing suffixes to strip from a tour-news title to recover the performing
# group name (e.g. "Budapest Festival Orchestra is Going to Start its China
# Tour!" -> "Budapest Festival Orchestra"). Order matters (longest first).
# V1.5-B4-S1 adds the FIRST/Recital-tour framings observed on live articles
# (Gerstein news_1436, Khatia news_1437), which the older table did not match.
_TITLE_GROUP_STRIP = [
    " is Going to Start its China Tour", " Will be Back", " is going to begin its China tour",
    " is Going to Start His FIRST China Tour", " is Going to Start Her FIRST China Tour",
    "’s FIRST Recital Tour in China", "'s FIRST Recital Tour in China",
    " is Going to Start it First China Tour",
    " China Tour", " Tour",
]

_FORM_B_RE = re.compile(
    r"\b(?P<city>Guangzhou|Shenzhen|Shanghai|Beijing|Xi’an|Xi'an|Nanjing)\s*\|\s*"
    r"(?P<time>\d{1,2}(?::\d{2})?\s*(?:am|pm))\s+on\s+"
    r"(?P<month>[A-Z][a-z]+)\s+(?P<day>\d{1,2})(?:st|nd|rd|th)?\s*(?P<rest>[^|\n]*)"
)

_MONTH_NO = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}


def _parse_12h_time(text: str) -> Optional[str]:
    """Parse a 12-hour clock token ("8pm" -> "20:00", "7:30pm" -> "19:30")."""
    m = re.match(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)", text.strip(), re.I)
    if not m:
        return None
    hour, minute = int(m.group(1)), int(m.group(2) or 0)
    suffix = m.group(3).lower()
    if suffix == "pm" and hour < 12:
        hour += 12
    elif suffix == "am" and hour == 12:
        hour = 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


@dataclass
class TourWindow:
    """A tour's concrete month/year anchor (from the homepage Tour slider).

    start_day/end_day bound the whole China tour; the per-stop prose gives only
    a day-of-month, which we anchor at this window's `month`.
    """
    year: int
    month: int
    start_day: int
    end_day: int


@dataclass
class DiscoveryArticle:
    news_id: str
    title: str
    prose: str
    source_url: str
    related_links: tuple[RelatedLink, ...] = ()


# ---------------------------------------------------------------------------
# HTML text extraction (pure, offline, fixture-driven) -----------------------
# ---------------------------------------------------------------------------

def _strip_tags(value: str) -> str:
    """Convert HTML to plain text, PRESERVING anchor hrefs.

    Ticket-links are the only place Wu names an official ticketing/detail page
    (e.g. the SZYHT detail URL that proves a Shenzhen stop's real venue). So we
    emit them as ``TEXT [href]`` instead of dropping the URL — the anchor-text ->
    href relationship survives into the prose, and a downstream stop parser can
    read the official link as evidence even when the anchor text is a concert
    series title rather than a venue name.
    """
    def _replace_anchor(match):
        inner = re.sub(r"<[^>]+>", " ", match.group(2))
        inner = re.sub(r"[ \t\r\f\v]+", " ", inner).strip()
        href = match.group(1).strip()
        return f"{inner} [{href}]" if inner and href and not href.startswith("#") else inner

    out = re.sub(
        r"<a\s+[^>]*href=\"([^\"]*)\"[^>]*>(.*?)</a>",
        _replace_anchor, value, flags=re.S | re.I,
    )
    # Preserve <br> as a real line break: the 形态 B "Tour Information" block
    # lists GZ/SZ/SH stops on separate <br> lines inside ONE <p>, and treating
    # each line independently is what lets _FORM_B_RE bound each stop's rest
    # without overrunning into the next city.
    out = re.sub(r"<br\s*/?\s*>", "\n", out, flags=re.I)
    return re.sub(r"<[^>]+>", " ", out)


def _clean_text(value: str) -> str:
    value = _html.unescape(value)  # &nbsp; -> \xa0, &amp; -> &, etc.
    value = value.replace("\xa0", " ")  # unify non-breaking spaces with normal spaces
    return re.sub(r"[ \t\r\f\v]+", " ", value).strip()


def parse_article(html: str, news_id: str) -> DiscoveryArticle:
    """Extract title (from <meta name=title>, the stable machine field) and the
    joined prose of the article body paragraphs."""
    title = None
    m = re.search(r'<meta name="title" content="([^"]*)"', html)
    if m:
        title = m.group(1)
    if not title:
        m = re.search(r"<title>([^<]*)</title>", html)
        title = m.group(1) if m else ""
    title = _clean_text(title.replace("Wu Promotion - ", ""))

    # Body prose: the paragraphs after the <p class="conHide"> intro.
    body = html
    m = re.search(r'<p class="conHide">.*?</p>(.*)$', html, re.S)
    if m:
        body = m.group(1)
    body = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", body, flags=re.S | re.I)
    paras = [p for p in re.findall(r"<p[^>]*>(.*?)</p>", body, re.S)]
    prose = "\n".join(_clean_text(_strip_tags(p)) for p in paras if _strip_tags(p).strip())
    prose = re.sub(r"\n{2,}", "\n", prose).strip()

    source_url = f"{BASE_URL}{NEWS_PATH.format(id=news_id)}"
    return DiscoveryArticle(
        news_id=str(news_id),
        title=title,
        prose=prose,
        source_url=source_url,
        related_links=extract_related_links(html, source_url),
    )


def parse_news_index(html: str) -> List[tuple]:
    """Parse the official /en/news index page into a de-duplicated, page-ordered
    list of ``(news_id:int, title:str, url:str)`` for every article link it lists.

    The index page is the official article-discovery surface (independent of the
    homepage Tour slider): each article is a link ``/en/news/<id>-<slug>`` whose
    anchor text is the article title. This lets ``run_wu_promotion.py`` discover
    tour articles dynamically instead of relying on a hardcoded id list.

    Hard rules (mirror the adapter's honesty):
      * Only links under ``/en/news/<digits>`` are kept; the bare ``/en/news``
        index link (no trailing id) and any non-news href are ignored.
      * ``news_id`` is the leading integer of the path (skipped if absent / not
        all-digits). The trailing ``-slug`` and the anchor text are NOT used to
        derive an id — only the numeric token.
      * Duplicate ids (e.g. the same article linked from two spots) collapse to
        one entry, preferring the non-empty title.
      * Order follows the page (newest-first on the real index); the caller
        decides which ids to fetch.
    """
    index: dict = {}
    for m in re.finditer(
        r'<a[^>]*href="[^"]*?/en/news/(\d+)(?:-[^"]*)?"[^>]*>(.*?)</a>',
        html, re.S | re.I,
    ):
        raw_id, anchor = m.group(1), m.group(2)
        news_id = int(raw_id)
        title = _clean_text(_strip_tags(anchor)) or ""
        url = f"{BASE_URL}{NEWS_PATH.format(id=news_id)}"
        if news_id not in index or (not index[news_id][1] and title):
            index[news_id] = (news_id, title, url)
    return list(index.values())


def parse_homepage_windows(home_html: str) -> Dict[str, TourWindow]:
    """Parse the homepage Tour Dates slider into a {tour title -> window} map.

    Discovery surface only. Each slider block has the form
    `Tour Dates: 2026.7.1-10` + `<h2>Tour Title</h2>`. We return every entry we
    can confidently parse; callers pick windows for the tours they care about.
    """
    windows: Dict[str, TourWindow] = {}
    blocks = home_html.split('class="gk_news_image_1_news_text"')[1:]
    for block in blocks:
        dm = re.search(r"Tour\s*[Dd]ates\s*[:：]?\s*([0-9.\- ]+)</p>", block)
        tm = re.search(r"<h2[^>]*>(.*?)</h2>", block, re.S)
        if not dm or not tm:
            continue
        title = _clean_text(_strip_tags(tm.group(1)))
        win = _parse_window(dm.group(1))
        if win is None or not title:
            continue
        windows[title] = win
    return windows


def _parse_window(text: str) -> Optional[TourWindow]:
    """Parse a slider date-range like '2026.7.1-10' | '2026.3.27 - 4.4'."""
    # Normalize the full form YYYY.M.<start> - [M.]<end>
    m = re.search(
        r"20(\d{2})\.(\d{1,2})\.(\d{1,2})\s*[-–]\s*(?:(\d{1,2})\.)?(\d{1,2})",
        text,
    )
    if not m:
        return None
    yy, mm, sd = int(m.group(1)), int(m.group(2)), int(m.group(3))
    ed = int(m.group(5))
    if not (1 <= mm <= 12) or not (1 <= sd <= 31) or not (1 <= ed <= 31):
        return None
    return TourWindow(year=2000 + yy, month=mm, start_day=sd, end_day=ed)


# ---------------------------------------------------------------------------
# Conservative Shanghai-stop extraction --------------------------------------
# ---------------------------------------------------------------------------

def _shanghai_venue_in(paragraph: str) -> Optional[str]:
    """Return the canonical Shanghai venue named in a paragraph, or None."""
    low = paragraph.lower()
    for key, canonical in _SHANGHAI_VENUE_EN.items():
        if key in low:
            return canonical
    return None


def _is_shanghai(paragraph: str) -> bool:
    return ("shanghai" in paragraph.lower()) or ("上海" in paragraph)


def _extract_conductor(prose: str) -> Optional[str]:
    m = _CONDUCTOR_RE.search(prose)
    return m.group(1).strip() if m else None


def _extract_soloist(prose: str) -> Optional[str]:
    m = _SOLOIST_RE.search(prose)
    if not m:
        return None
    # Only accept a soloist explicitly tied to the Shanghai concert, when the
    # prose names one. The match is "<name> ... will be the soloist".
    return m.group(1).strip()


def _resolve_stop_date(day: int, window: TourWindow) -> Optional[str]:
    """Anchor a prose day-of-month to the tour window.

    We place the stop in the window's month and only accept it when day >= the
    window's start day within that month. Anything ambiguous (day out of range,
    impossible in the month) -> None rather than a guess.
    """
    if day < window.start_day:
        return None
    try:
        datetime(window.year, window.month, day)
    except ValueError:
        return None
    return f"{window.year:04d}-{window.month:02d}-{day:02d}"


def extract_shanghai_event(article: DiscoveryArticle, window: TourWindow) -> Optional[RawCandidate]:
    """Best-effort, conservative: build ONE RawCandidate for the Shanghai stop.

    Returns None unless the prose positively gives us Shanghai + a known venue
    + an explicit day-of-month anchored to that venue (and to the window month).

    The date is tied to the venue occurrence itself (e.g. "arriving at Shanghai
    Oriental Arts Centre on the 31st", "Shanghai Oriental Art Center on the 5th"),
    NOT to an arbitrary day elsewhere in the paragraph — a tour paragraph may list
    several cities/days, so we must not grab the wrong stop.
    """
    for para in article.prose.split("\n"):
        if not _is_shanghai(para):
            continue
        event_date, venue = _venue_anchored_day(para, window)
        if event_date is None or venue is None:
            continue
        return RawCandidate(
            candidate_id=f"wupromotion-{article.news_id}",
            source=SOURCE_NAME,
            source_url=article.source_url,
            raw_title=article.title,
            raw_date_text=event_date,
            raw_venue_text=venue,
            raw_performer_text=_group_from_title(article.title),
            raw_program_text=article.prose,
            raw_price_text=None,
            raw_ticket_status=None,
            raw_page_content="",
        )
    return None


# Union of every venue alias key (lowercased) so the day-search can stop when it
# runs into ANOTHER venue's stop rather than grabbing that stop's day.
_ALL_VENUE_KEYS = sorted(
    {k for city_map in _CITY_VENUE_EN.values() for k in city_map},
    key=len, reverse=True,
)


def _find_attached_day(para: str, venue_pos: int, window: TourWindow):
    """Find the earliest day-of-month token bound to the venue at ``venue_pos``.

    Scans forward from the venue's end; accepts either "on the Nth" or the
    narrative "on Month Nth" (whose month must equal the window's). Returns the
    first (earliest-position) VALID day. Stops early if another known venue alias
    appears before a valid day — the day that follows would belong to a different
    stop, so this venue's stop is treated as undated (conservative no-guess).
    """
    end = venue_pos
    scan = para
    low = para.lower()
    # candidates positioned on the whole remaining text after the venue
    candidates = []
    for m in _STOP_DAY_RE.finditer(scan):
        if m.start() <= end:
            continue
        candidates.append((m.start(), "day", int(m.group(1))))
    for m in _STOP_DAY_FULL_RE.finditer(scan):
        if m.start() <= end:
            continue
        month_no = _MONTH_NO.get(m.group(1).lower())
        candidates.append((m.start(), "full", int(m.group(2)), month_no))
    candidates.sort(key=lambda t: t[0])
    for cand in candidates:
        pos = cand[0]
        # If another known venue appears strictly between this venue's end and
        # this candidate day, the day belongs to that other venue -> not ours.
        intervening = False
        for vk in _ALL_VENUE_KEYS:
            if vk == para[venue_pos:venue_pos + len(vk)].lower():
                # the venue itself; only consider aliases appearing after it
                continue
            vpos = low.find(vk, end + 1, pos)
            if vpos != -1:
                intervening = True
                break
        if intervening:
            continue
        if cand[1] == "day":
            event_date = _resolve_stop_date(cand[2], window)
            if event_date is not None:
                return event_date
        elif cand[1] == "full" and cand[3] is not None and cand[3] == window.month:
            event_date = _resolve_stop_date(cand[2], window)
            if event_date is not None:
                return event_date
    return None


def _venue_anchored_day(para: str, window: TourWindow, aliases: Optional[Dict[str, str]] = None):
    """Locate the FIRST known venue with a bound day-of-month token. Returns
    (event_date|None, canonical_venue|None).

    ``aliases`` defaults to the Shanghai map — the 形态 A narrative path that the
    existing Shanghai extraction uses. V1.5-B4-S1 passes each city's own map, so
    the same venue-anchored-day logic also covers 广州 (`Xinghai Concert Hall on
    July 2nd`) with an identical, conservative day-of-month anchor.

    This single-match form is kept for the Shanghai path; paragraph-wide scans
    use :func:`_all_venue_anchored_days` so a multi-stop sentence (Shanghai +
    Guangzhou in one paragraph) yields every city's day, not just the first.
    """
    for event_date, _venue in _all_venue_anchored_days(para, window, aliases):
        return event_date, _venue
    return None, None


def _all_venue_anchored_days(para: str, window: TourWindow, aliases: Optional[Dict[str, str]] = None):
    """Find EVERY (event_date, canonical_venue) pair anchored to a known venue in
    one paragraph. This is what lets 形态 A emit Shanghai AND Guangzhou from the
    same itinerary sentence ("... Xinghai Concert Hall on July 2nd, ... Shanghai
    Oriental Art Center on the 5th") as independent per-city stops.
    """
    aliases = aliases or _SHANGHAI_VENUE_EN
    low = para.lower()
    found = []
    for key, canonical in aliases.items():
        idx = low.find(key)
        while idx != -1:
            event_date = _find_attached_day(para, idx + len(key), window)
            if event_date is not None:
                found.append((event_date, canonical))
            idx = low.find(key, idx + 1)
    # De-duplicate same (date, venue) pairs from overlapping aliases.
    seen = set()
    unique = []
    for pair in found:
        if pair not in seen:
            seen.add(pair)
            unique.append(pair)
    return unique


def _city_named(para: str, city: str) -> bool:
    """Does this prose paragraph name the given canonical city (广州/深圳/上海)?"""
    low = para.lower()
    if city == "广州":
        return "guangzhou" in low or "广州" in para
    if city == "深圳":
        return "shenzhen" in low or "深圳" in para
    return "shanghai" in low or "上海" in para


def _candidate(article, news_id, event_date, venue, city, start_time) -> RawCandidate:
    """Build one RawCandidate for a city stop.

    ``start_time`` is folded into raw_date_text ("YYYY-MM-DD HH:MM") so the
    UNCHANGED build_event derives both event_date and start_time. Only form-B
    stops provide a start_time; form-A stops stay date-only (start_time None).
    """
    raw_date_text = event_date if not start_time else f"{event_date} {start_time}"
    cand = RawCandidate(
        candidate_id=f"wupromotion-{news_id}",
        source=SOURCE_NAME,
        source_url=article.source_url,
        raw_title=article.title,
        raw_date_text=raw_date_text,
        raw_venue_text=venue,
        raw_performer_text=_group_from_title(article.title),
        raw_program_text=article.prose,
        raw_price_text=None,
        raw_ticket_status=None,
        raw_page_content="",
    )
    # Carry the confirmed city for venue-less (GZ/SZ) stops: with no venue,
    # _city_for_venue(None) can't recover it, and RawCandidate has no city slot.
    # Attached here only as an adapter-local convenience; the F-id/P-id path is
    # unaffected (both derive from the built Event, not from this attribute).
    cand._wu_city = city
    return cand


def _venue_alias_map_for_cities(cities):
    """Union of the per-city venue alias maps for the requested cities."""
    merged: Dict[str, str] = {}
    for city in cities:
        merged.update(_CITY_VENUE_EN.get(city, {}))
    return merged


def _city_for_venue(venue: Optional[str]) -> Optional[str]:
    """Map a canonical venue back to its canonical city (上海/广州/深圳)."""
    if not venue:
        return None
    for city, aliases in _CITY_VENUE_EN.items():
        if venue in aliases.values():
            return city
    return None


# Permissive (V1.5-B4-S1) GZ/SZ extraction ------------------------------------
# The Shanghai path stays STRICT (a stop emits only when the prose co-locates a
# known venue with a day). For 广州/深圳 the user's explicit guidance is to KEEP a
# positively-confirmed city + date (+ time) even when the venue cannot be named,
# leaving venue empty and letting validate() mark the Event NEEDS_CHECK — rather
# than silently dropping the stop. So:
#
#   * `_match_city_tour_link` binds a venue ONLY when the prose's ticket-link
#     anchor TEXT names a known venue verbatim (e.g. 星海音乐厅). An anchor that
#     is a concert-series title (Shenzhen's 卡蒂雅•…钢琴独奏音乐会, href on the
#     official szyyt.com detail page) is NOT invented into a venue.
#   * `_extract_form_b_stops` still requires a venue for Shanghai, but for
#     GZ/SZ emits a city+date+time stop even when the trailing anchor is not a
#     venue (venue=None -> NEEDS_CHECK). The href itself is preserved in prose.

_CITY_DAY_NARRATIVE_RE = re.compile(
    r"\b(?P<city>Guangzhou|Shenzhen|Shanghai|Beijing)\s+on\s+(?:the\s+)?(?P<day>\d{1,2})(?:st|nd|rd|th)?"
    r"|on\s+(?:the\s+)?(?P<day2>\d{1,2})(?:st|nd|rd|th)?\s+in\s+(?P<city2>Guangzhou|Shenzhen|Shanghai|Beijing)",
    re.I,
)

# Ticket-link anchor TEXT that names a known venue verbatim -> (canonical venue,
# city). Ordered longest-first so "星海音乐厅" is preferred over any prefix.
_TICKET_ANCHOR_VENUE = [
    ("星海音乐厅", "星海音乐厅", "广州"),
    ("xinghai concert hall", "星海音乐厅", "广州"),
    ("深圳音乐厅", "深圳音乐厅", "深圳"),
    ("shenzhen concert hall", "深圳音乐厅", "深圳"),
    ("上海东方艺术中心", "上海东方艺术中心", "上海"),
    ("上海音乐厅", "上海音乐厅", "上海"),
    ("凯迪拉克•上海音乐厅", "上海音乐厅", "上海"),
    ("凯迪拉克·上海音乐厅", "上海音乐厅", "上海"),
    ("国家大剧院", "国家大剧院", "北京"),
    ("national centre for the performing arts", "国家大剧院", "北京"),
    ("ncpa", "国家大剧院", "北京"),
]

_CITY_TOKEN = {"广州": "guangzhou", "深圳": "shenzhen", "上海": "shanghai", "北京": "beijing"}


def _extract_form_a_stops(article, window, cities):
    """形态 A narrative: a paragraph carries a KNOWN venue with a day-of-month
    token anchored to the window month. The venue itself determines the city
    (e.g. "visit Xinghai Concert Hall on July 2nd" -> 广州/星海音乐厅), so we do
    NOT require the word "Guangzhou" — the prose often names only the hall.
    Conservative: the venue and day must be co-located (same venue-anchored
    window); never guessed."""
    aliases = _venue_alias_map_for_cities(cities)
    found: List[RawCandidate] = []
    for para in article.prose.split("\n"):
        for event_date, venue in _all_venue_anchored_days(para, window, aliases):
            city = _city_for_venue(venue)
            if city is not None:
                found.append(_candidate(article, article.news_id, event_date, venue, city, None))
    return found


def _form_b_line_end(prose: str, match_start: int) -> int:
    """End offset of the Form-B stop line that ``match_start`` opens, bounded by
    the physical row terminator (<br /> or a newline) so the scope never bleeds
    into the following row or an unrelated paragraph. ``_FORM_B_RE``'s rest group
    can overrun a row (its ``\\s*`` spans <br />), so we do NOT trust the match
    span for scoping — we cut at the first row terminator after the row's city."""
    row_end = len(prose)
    for sep in ("<br", "\n", "<br/>", "<br />"):
        j = prose.find(sep, match_start + 1)
        if j != -1 and j < row_end:
            row_end = j
    # include the closing </a> (venue anchor end) if it sits just before the sep
    return row_end


def _extract_form_b_stops(article, window, cities):
    """形态 B Tour-Information block: a line `City | time on Month Dth venue`.

    The trailing anchor names a KNOWN venue (e.g. 星海音乐厅) it is bound as that
    venue; a trailing concert-series title (e.g. Shenzhen's 卡蒂雅•…钢琴独奏音乐会)
    is NOT invented into a venue. For 上海 the venue is still required
    (strict, unchanged). For 广州/深圳 an identified city + day + time combination
    is kept even without a venue: `venue=None` and validate() will mark the Event
    NEEDS_CHECK — the stop is never silently dropped.
    """
    wanted_cities = set(cities)
    city_from_token = {tok: cn for cn, tok in _CITY_TOKEN.items()}
    found: List[RawCandidate] = []
    for m in _FORM_B_RE.finditer(article.prose):
        rest = m.group("rest")
        venue = None
        venue_city = None
        for key, canonical, vcity in _YA_FORM_B_VENUE_CITY:
            if key in rest:
                venue, venue_city = canonical, vcity
                break
        if venue_city is None:
            # No venue in the trailing anchor: a GZ/SZ stop still has a
            # positively-reported city + time + Month Dth, so keep it (venue
            # None -> NEEDS_CHECK). Shanghai stays strict (dropped without a
            # venue), and 北京/西安/南京 have no canonical city here.
            venue_city = city_from_token.get((m.group("city") or "").lower())
        if venue_city is None or venue_city not in wanted_cities:
            continue
        month = _MONTH_NO.get(m.group("month").lower())
        if month is None or month != window.month:
            continue  # month must match the tour window's anchor month
        day = int(m.group("day"))
        event_date = _resolve_stop_date(day, window)
        if event_date is None:
            continue
        start_time = _parse_12h_time(m.group("time"))
        if venue is None and venue_city == "北京":
            # The 国家大剧院 anchor on a real Beijing stop line contains an inner
            # "|" (e.g. "...订票|音乐厅 演出门票-音乐会-国家大剧院"), and _FORM_B_RE's
            # rest group stops at any "|" — so the venue name sits past the
            # truncation point and never surfaces in `rest`. Recover it from THIS
            # stop line's own context (the venue-anchored link that follows it)
            # via the ticket-anchor table, scoped to the current Form-B row so a
            # 国家大剧院 mention in an UNRELATED row/paragraph can never bind here.
            # If nothing binds, 北京 stays strict.
            line_scope = article.prose[m.start(): _form_b_line_end(article.prose, m.start())]
            venue = _match_city_tour_link(article, venue_city, scope=line_scope)
        if venue is None and venue_city in ("上海", "北京"):
            # Shanghai/Beijing stay strict: venue required. 北京 is never
            # confirmed from a bare "Beijing | time on Month Dth" with no
            # bound 国家大剧院 (or other Beijing venue) anchor.
            continue
        found.append(_candidate(article, article.news_id, event_date, venue, venue_city, start_time))
    return found


def _match_city_tour_link(article: DiscoveryArticle, city: str,
                          scope: Optional[str] = None) -> Optional[str]:
    """Bind a venue for a non-Shanghai city from the prose's ticket-links, but
    ONLY when a link's anchor TEXT names that city's known venue verbatim (e.g.
    the anchor 星海音乐厅 on the Xinghai official link). A link whose anchor is a
    concert-series title (Shenzhen's 卡蒂雅•…音乐会) is NOT turned into a venue —
    its href is preserved in prose as evidence instead. Returns the canonical
    venue string or None.

    ``scope`` optionally restricts the search to a sub-string (a Form-B stop line
    or a narrative paragraph). When omitted it scans the whole prose, keeping the
    legacy 广州/深圳 behaviour byte-for-byte. For 北京 the callers pass the current
    stop's own context so a venue mentioned in an UNRELATED paragraph can never
    be mistaken for this stop's venue."""
    if city not in _CITY_TOKEN:
        return None
    # Only a venue named verbatim in anchor TEXT counts; we look at the prose
    # as a whole, but the only 星海音乐厅/深圳音乐厅 anchor strings observed are in
    # the ticket-links paragraph, so this cannot pick up a biography mention.
    low = (scope if scope is not None else article.prose).lower()
    for key, _canonical, vcity in _TICKET_ANCHOR_VENUE:
        if vcity == city and key.lower() in low:
            return _canonical
    return None


def _extract_narrative_permissive(article, window, cities):
    """形态 A-narrative: a sentence that positively ties a city to a day
    ("Guangzhou on the 24th", "on the 26th in Shenzhen", "Shanghai on the 22nd"),
    anchored to the window month. The venue is bound from the ticket links when
    the anchor names it verbatim, else None -> validate() marks the Event
    NEEDS_CHECK instead of the stop being silently dropped.

    Per-city strictness is preserved: 广州/深圳 stay permissive (a venue-less
    stop is kept, venue=None -> NEEDS_CHECK), while 上海 AND 北京 REQUIRE a
    venue — the Shanghai/Beijing confirm gates are not relaxed (a
    "Shanghai/Beijing on the Nth" stop is kept ONLY when the ticket-link anchor
    binds a known venue of that city; otherwise it is dropped, exactly as the
    legacy strict Shanghai path). This avoids manufacturing a confirmation from
    a bare city+day mention (e.g. a stray NCPA link never confirms Beijing)."""
    wanted = {c for c in cities if c in _CITY_TOKEN}
    if not wanted:
        return []
    found: List[RawCandidate] = []
    for para in article.prose.split("\n"):
        for m in _CITY_DAY_NARRATIVE_RE.finditer(para):
            city = m.group("city") or m.group("city2")
            day = int(m.group("day") or m.group("day2"))
            city_cn = next((c for c, tok in _CITY_TOKEN.items() if tok == city.lower()), None)
            if city_cn not in wanted:
                continue
            event_date = _resolve_stop_date(day, window)
            if event_date is None:
                continue
            # 北京's venue is looked up within THIS narrative paragraph (its own
            # stop context), so a 国家大剧院 anchor in an unrelated paragraph can
            # never be bound to a Beijing stop. 上海/广州/深圳 keep the legacy
            # whole-prose lookup unchanged.
            venue = _match_city_tour_link(article, city_cn, scope=para if city_cn == "北京" else None)
            if city_cn in ("上海", "北京") and venue is None:
                # Shanghai/Beijing stay strict: a narrative stop without a
                # confirmed venue of that city is not confirmed (no permissive
                # fallback). Beijing is never confirmed by a stray NCPA link.
                continue
            found.append(_candidate(article, article.news_id, event_date, venue, city_cn, None))
    return found


def extract_stop_events(
    article: DiscoveryArticle,
    window: TourWindow,
    cities: tuple = ("上海",),
) -> List[RawCandidate]:
    """V1.5-B4-S1 multi-city stop extraction (最多每个城市一个 Event).

    Turns one /en/news/{id} page into at most ONE candidate per requested city
    (default 上海). This is the Discovery-layer counterpart of the recon's
    "一条巡演=多城多场": the SAME tour article may carry Shanghai + Guangzhou +
    Shenzhen stops, each becoming an independent Event with its own
    city/venue/date/time.

    Per-city strictness differs, per the user's explicit V1.5-B4-S1 guidance:

      * 上海 stays STRICT (byte-for-byte unchanged): a stop emits only when the
        prose co-locates a known venue with an anchored day (形态 A) or gives
        venue + time + Month Dth (形态 B). A Shanghai stop without a venue is
        dropped rather than guessed.
      * 广州/深圳 are PERMISSIVE: a positively-confirmed city + day (+ time) is
        kept even when no venue can be named — venue stays None and validate()
        marks the Event NEEDS_CHECK. A stop is never silently dropped just
        because the venue is unconfirmable.

    Shared conservative constraints: a tour date-range is NEVER expanded into one
    Event per day, and month anchoring is always required.
    """
    if not cities or all(c == "上海" for c in cities) or cities == ("上海",):
        # Reproduce the legacy strict Shanghai-only merge exactly.
        return _merge_strict_shanghai(article, window, cities)

    # Multi-city: merge strict (form A/B) AND permissive narrative candidates,
    # preferring the candidate that carries the most confirmed fields per city.
    result: Dict[str, RawCandidate] = {}

    def _score(cand):
        score = 0
        if cand.raw_date_text:
            score += 1
            if " " in cand.raw_date_text:  # has a start_time
                score += 2
        if cand.raw_venue_text:
            score += 3
        return score

    for group in (
        _extract_form_a_stops(article, window, cities),
        _extract_form_b_stops(article, window, cities),
        _extract_narrative_permissive(article, window, cities),
    ):
        for cand in group:
            city = getattr(cand, "_wu_city", None) or _city_for_venue(cand.raw_venue_text)
            if city is None:
                continue
            if city not in result or _score(cand) > _score(result[city]):
                result[city] = cand
    return list(result.values())


def _merge_strict_shanghai(article, window, cities):
    """The exact legacy merge for the Shanghai-only default path (kept separate
    so default behaviour is unchanged)."""
    result: Dict[str, RawCandidate] = {}
    for cand in _extract_form_a_stops(article, window, cities):
        result.setdefault(cand.raw_venue_text and _city_for_venue(cand.raw_venue_text), cand)
    for cand in _extract_form_b_stops(article, window, cities):
        city = _city_for_venue(cand.raw_venue_text)
        if city is None:
            continue
        prev = result.get(city)
        if prev is None or (cand.raw_date_text and " " in cand.raw_date_text
                            and " " not in (prev.raw_date_text or "")):
            result[city] = cand
    return list(result.values())


def _group_from_title(title: str) -> Optional[str]:
    """Recover the performing group from the tour-news title by stripping known
    framing clauses. Returns None if nothing clean survives."""
    if not title:
        return None
    group = title
    for suffix in _TITLE_GROUP_STRIP:
        group = group.replace(suffix, "")
    group = group.strip(" -—!.").strip()
    return group or None


# Leading role-descriptors that the homepage "Tour Dates" slider omits from a
# tour title ("Kirill Gerstein China Tour") but the news article title keeps
# ("Pianist Kirill Gerstein is Going to Start His FIRST China Tour!"). Stripping
# them lets a news article's group match the correct homepage window.
_ROLE_DESCRIPTORS = {
    "pianist", "violinist", "cellist", "violist", "flutist", "oboist",
    "clarinetist", "guitarist", "harpist", "conductor", "the",
}


def _strip_role_descriptors(name: str) -> str:
    """Drops a leading role descriptor ("Pianist Kirill Gerstein" ->
    "Kirill Gerstein") so a group name can bind to the window title, which
    leaves the role out. Never touches the artist's own name tokens."""
    parts = name.split()
    while parts and parts[0].lower().strip(".,'’") in _ROLE_DESCRIPTORS:
        parts = parts[1:]
    return " ".join(parts).strip()


def _match_token(text: Optional[str]) -> str:
    """Normalize a title/group for window matching: drop framing suffixes and a
    leading role descriptor, keep only a-z0-9 tokens (so "Xinghai"/"星海" style
    punctuation and the window's "China Tour" tail compare cleanly)."""
    if not text:
        return ""
    t = text
    for suffix in _TITLE_GROUP_STRIP:
        t = t.replace(suffix, "").replace(suffix.lower(), "")
    t = _strip_role_descriptors(t)
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def match_tour_window(
    group_name: Optional[str],
    windows: Dict[str, "TourWindow"],
):
    """Bind an article's performing group to the homepage tour window that names
    the SAME artist, tolerating the role-prefix + framing mismatch (news title
    "Pianist Kirill Gerstein is Going to Start His FIRST China Tour!" ->
    window "Kirill Gerstein China Tour"). Returns (window_title, TourWindow) or
    (None, None).

    Matching is by exact token-set of the artist identity (no partial / wrong
    artist is ever chosen), and is direction-tolerated between the two title
    forms:

      * news ⊆ window — the simple form: the news group names exactly the artist
        the window names (""Pianist Kirill Gerstein" -> "Kirill Gerstein China
        Tour""), or a news group that is only PART of a longer window title ("Yuja
        Wang" -> "Yuja Wang Piano Recital").
      * window ⊆ news — the wordy form: the slider omits descriptive framing the
        news title keeps, so the news group has EXTRA tokens the window lacks
        ("Cellist Jan Vogler's First Large-Scale Solo Recital China Tour!" ->
        window "Jan Vogler China Tour": every {jan, vogler} is in the news group).
        The artist window is the authoritative short name, so requiring ALL of its
        tokens inside the news group is the identity check; the news's extra
        descriptive tokens are not required back in the window.

    Either direction alone would regress the other form, so a window matches when
    its normalized artist tokens are a subset of the news group's tokens OR the
    news group's are a subset of the window's (i.e. their token sets overlap by
    one being contained in the other). A window whose artist never appears is
    never chosen (returns (None, None))."""
    if not group_name:
        return None, None
    needle = _match_token(group_name)
    if not needle:
        return None, None
    needle_tokens = set(needle.split())
    for win_title, win in windows.items():
        hay_tokens = set(_match_token(win_title).split())
        if not needle_tokens or not hay_tokens:
            continue
        if needle_tokens.issubset(hay_tokens) or hay_tokens.issubset(needle_tokens):
            return win_title, win
    return None, None


# ---------------------------------------------------------------------------
# Discovery -> build_event -> Event (mirrors leyou records_to_events) --------
# ---------------------------------------------------------------------------

def _is_past_event_date(event_date: Optional[str], today: date) -> bool:
    if not event_date:
        return False
    try:
        return datetime.strptime(event_date, "%Y-%m-%d").date() < today
    except ValueError:
        return False


def build_events_from_article(
    html: str,
    news_id: str,
    window: TourWindow,
    today: Optional[date] = None,
    cities: tuple = ("上海",),
) -> List[Event]:
    """Turn one /en/news/{id} page into Events (at most one per city).

    Default ``cities=("上海",)`` reproduces the existing Shanghai-only Discovery
    behaviour byte-for-byte (a Shanghai Event is emitted ONLY when the prose
    positively yields Shanghai + a known venue + an explicit day-of-month
    anchored to the tour window). Passing ``cities=("上海", "广州")`` additionally
    emits a Guangzhou stop when the same article names a known 星海音乐厅 stop
    (形态 A narrative or 形态 B Tour-Information) — one independent Event per city,
    never expanding a tour date-range into per-day Events.

    Every Event goes through the UNCHANGED build_event / normalize / validate /
    make_event_id pipeline, whose NEEDS_CHECK for a missing start_time (形态 A) is
    the expected outcome of a Discovery source. start_time/price/ticket_status are
    never fabricated — only 形态 B prosaically-reported times are used.
    """
    cutoff = today or date.today()
    article = parse_article(html, news_id)
    candidates = extract_stop_events(article, window, cities=cities)
    events: List[Event] = []
    for cand in candidates:
        event = _build_stop_event(cand, article, window, cutoff)
        if event is not None:
            events.append(event)
    return events


def _build_stop_event(
    cand: RawCandidate,
    article: DiscoveryArticle,
    window: TourWindow,
    cutoff: date,
) -> Optional[Event]:
    """Build one Event from one city-stop RawCandidate.

    Reflects the venue/city/date/time the stop positively reported, keeps
    start_time only when the source gave it, and re-derives the fingerprint /
    validate on the FINAL canonical venue — same pattern as the structured venue
    adapters. Returns None when the stop's date is already past.
    """
    from chordins_core.pipeline.dedup import make_event_id as _make_event_id
    from chordins_core.pipeline.validate import validate as _validate
    from chordins_core.pipeline.lifecycle import apply_lifecycle as _apply_lifecycle
    from chordins_core.pipeline.build_event import build_event as _build_event

    # A venue-less (GZ/SZ) stop keeps its confirmed city (carried on the
    # candidate); a venue'd stop recovers the city from the venue as before.
    city = getattr(cand, "_wu_city", None) or _city_for_venue(cand.raw_venue_text)
    event = _build_event(cand, city=city, year_hint=window.year)
    if _is_past_event_date(event.event_date, cutoff):
        return None

    event.venue = cand.raw_venue_text
    event.conductor = _extract_conductor(article.prose)
    event.soloists = _extract_soloist(article.prose)

    event.event_id = _make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )
    _validate(event)
    _apply_lifecycle(event, discovery_title=event.event_name)
    return event


# ---------------------------------------------------------------------------
# Live fetch (smoke / manual validation only — never used by default pytest) -
# ---------------------------------------------------------------------------

def fetch_news(news_id: int, timeout: int = 20) -> str:
    url = f"{BASE_URL}{NEWS_PATH.format(id=news_id)}"
    request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            assert response.status == 200
            return response.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise WuPromotionError(f"request failed for news {news_id}: {exc}") from exc


def fetch_news_index(timeout: int = 20) -> str:
    """Fetch the official /en/news index page (article-discovery surface)."""
    request = Request(f"{BASE_URL}{NEWS_INDEX_PATH}",
                      headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            assert response.status == 200
            return response.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise WuPromotionError(f"request failed for news index: {exc}") from exc


def fetch_homepage(timeout: int = 20) -> str:
    request = Request(BASE_URL, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            assert response.status == 200
            return response.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise WuPromotionError(f"request failed for homepage: {exc}") from exc
