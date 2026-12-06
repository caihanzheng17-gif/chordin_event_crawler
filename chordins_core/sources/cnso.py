"""中国交响乐团 (China National Symphony Orchestra, CNSO) adapter.

The official site exposes two relevant surfaces:

* 演出日程 pages (``/zgjxyt/ycrc/ycrc.shtml`` and paginated siblings) provide
  concrete date, title, venue, ensemble and a direct detail URL. The schedule
  Runtime uses these cards as the authoritative session identity, then adds
  only time, cast and repertoire explicitly present on that linked detail page.
* 演出活动 news articles (``/zgjxyt/ychd/xwdt.shtml``) remain supported by
  the existing conservative prose parser for programme discovery.

Ticket price and ticket status are never inferred. Missing detail fields stay
empty; a confirmed schedule card is retained even when its detail page is
sparse or unavailable.
"""
import html as _html
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Iterable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import Event
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.lifecycle import apply_lifecycle

SOURCE_NAME = "cnso"
DEFAULT_CITY = "北京"
BASE_URL = "http://www.cnso.com.cn"
LIST_PATH = "/zgjxyt/ychd/xwdt.shtml"
SCHEDULE_PATH = "/zgjxyt/ycrc/ycrc.shtml"
SCHEDULE_MAX_PAGES = 8


class CNSOError(RuntimeError):
    """Raised for transport or malformed-response errors."""


# --- Prose cues (Chinese) -----------------------------------------------------

# A named conductor: `<role> <name>` where role is 指挥 or 艺术指导 and name is
# a 2-6 char CJK/roman run, NOT preceded by 的 (to avoid "水蓝的指挥张弛有度"
# grabbing "指挥张弛有度") and NOT followed by a stray delimiters making it a
# sentence fragment. Conservative-by-construction: we only read a conductor when
# a role label clearly precedes a plausible short name.
_CONDUCTOR_RE = re.compile(r"(?<!的)(?:艺术指导|指挥)\s*[:：]?\s*([一-鿿·]{2,6})(?=[、，。及和/与]|$)")

# A named soloist: `<乐器家> <name>` ("小提琴家丹尼尔·洛扎科维奇"). The name
# is matched LAZILY up to the first CJK-punctuation / 与及和 boundary so a
# following "与中国交响乐团" doesn't get swallowed into the name. Because these
# labels can also head a descriptive clause ("小提琴家有很多..."), the match is
# additionally guarded in _extract_soloists against filler word-starts.
_SOLOIST_RE = re.compile(
    r"(?:小提琴家|中提琴家|大提琴家|钢琴家|单簧管演奏家|双簧管演奏家|长笛演奏家|"
    r"萨克斯演奏家|打击乐演奏家|独奏家|女高音|男高音|男中音|女中音|小提琴独奏)\s*"
    r"([一-鿿A-Za-z·]{2,9}?)(?=[、，。；()（）与及和\s]|$)"
)

# A matched "name" is junk when it starts with these descriptive fillers.
_SOLOIST_FILLER_STARTS = ("有", "很", "多", "之", "等", "这", "那", "其", "同")


def _extract_soloists(prose: str) -> Optional[str]:
    names = []
    for m in _SOLOIST_RE.finditer(prose):
        name = m.group(1).strip()
        if name.startswith(_SOLOIST_FILLER_STARTS):
            continue
        names.append(name)
    names = list(dict.fromkeys(names))
    return "；".join(names) or None

# A date token: "9月5日晚" -> (month, day).
_DATE_RE = re.compile(r"(\d{1,2})月(\d{1,2})日")

# Repertoire works in «...» brackets (《塔拉斯·布尔巴》).
_PROGRAM_RE = re.compile(r"《([^《》]{2,40})》")

# Known Beijing venues, longest-first, mapped to their raw venue text (fed
# straight into raw_venue_text so the shared split_venue resolves hall).
_BEIJING_VENUE = [
    "国家大剧院音乐厅",
    "国家大剧院歌剧院",
    "国家大剧院戏剧场",
    "国家大剧院小剧场",
    "北京音乐厅",
    "国家大剧院",
    "中山音乐堂",
]


@dataclass
class DiscoveryArticle:
    url: str
    title: str
    prose: str
    published: Optional[str]     # "YYYY-MM-DD" from the 时间 field


@dataclass
class ScheduleItem:
    """One dated card from CNSO's official演出日程 listing."""
    detail_url: str
    title: str
    event_date: str
    venue: str
    performers: Optional[str] = None


@dataclass
class ScheduleDetail:
    """Only explicit fields found on the linked official detail page."""
    event_date: Optional[str] = None
    start_time: Optional[str] = None
    performers: Optional[str] = None
    program: Optional[str] = None


def _clean_text(value: str) -> str:
    value = _html.unescape(value)
    value = value.replace("\xa0", " ")
    return re.sub(r"[ \t\r\f\v]+", " ", value).strip()


def extract_article_body(html: str) -> str:
    """Return the readable article prose (nav/footer stripped)."""
    i = html.find('class="main abmian"')
    seg = html[i:] if i >= 0 else html
    seg = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", seg, flags=re.S | re.I)
    txt = re.sub(r"<[^>]+>", " ", seg)
    txt = re.sub(r"&nbsp;|&ensp;", " ", txt)
    txt = _clean_text(txt)
    return txt


def parse_article(html: str, url: str) -> DiscoveryArticle:
    m = re.search(r"<title>([^<]*)</title>", html, re.S)
    title = _clean_text(m.group(1)) if m else ""
    body = extract_article_body(html)
    pub = None
    pm = re.search(r"(\d{4}-\d{2}-\d{2})", body)
    if pm:
        pub = pm.group(1)
    # Article prose = the report text, not the title line / boilerplate.
    return DiscoveryArticle(url=url, title=title, prose=body, published=pub)


def _year_hint(article: DiscoveryArticle, today: Optional[date]) -> int:
    """Anchor an undated "M月D日" token: use the article's publish year, else
    the current year. Never a guess beyond a concrete year anchor."""
    if article.published:
        try:
            return int(article.published[:4])
        except ValueError:
            pass
    return (today or date.today()).year


def extract_concert(article: DiscoveryArticle) -> RawCandidate | None:
    """Best-effort, conservative: one RawCandidate per dated, located concert."""
    prose = article.prose
    venue = next((v for v in _BEIJING_VENUE if v in prose), None)
    dm = _DATE_RE.search(prose)
    if venue is None or dm is None:
        return None
    return RawCandidate(
        candidate_id=f"cnso-{article.url.rsplit('/', 1)[-1]}",
        source=SOURCE_NAME,
        source_url=article.url,
        raw_title=article.title,
        raw_date_text=f"{dm.group(1)}月{dm.group(2)}日",
        raw_venue_text=venue,
        raw_performer_text=None,
        raw_program_text=_extract_program(prose),
        raw_price_text=None,
        raw_ticket_status=None,
        raw_page_content="",
    )


def _extract_program(prose: str) -> Optional[str]:
    works = _PROGRAM_RE.findall(prose)
    return "；".join(dict.fromkeys(works)) or None


def _extract_conductor(prose: str) -> Optional[str]:
    m = _CONDUCTOR_RE.search(prose)
    return m.group(1).strip() if m else None


def articles_to_events(
    html: str,
    url: str,
    today: Optional[date] = None,
) -> List[Event]:
    """Turn one CNSO article into Events (usually zero or one; a dated+located
    concert produces a NEEDS_CHECK Event with programme/cast enrichment)."""
    cutoff = today or date.today()
    article = parse_article(html, url)
    cand = extract_concert(article)
    if cand is None:
        return []
    event = build_event(cand, city=DEFAULT_CITY, year_hint=_year_hint(article, cutoff))
    if event.event_date is None:
        return []
    try:
        if datetime.strptime(event.event_date, "%Y-%m-%d").date() < cutoff:
            return []
    except ValueError:
        return []
    # programme-Discovery enrichment from prose (never guessed as structured).
    event.conductor = _extract_conductor(article.prose)
    event.soloists = _extract_soloists(article.prose)
    if not event.program:
        event.program = _extract_program(article.prose)
    apply_lifecycle(event, discovery_title=event.event_name)
    return [event]


def discover_article_urls(list_html: str) -> Iterable[str]:
    """Links from the 演出活动 list page that point at article pages."""
    seen = set()
    for m in re.finditer(r'href="(/zgjxyt/ychd/\d{6}/[a-z0-9]+\.shtml)"', list_html):
        u = m.group(1)
        if u not in seen:
            seen.add(u)
            yield f"{BASE_URL}{u}"


def schedule_page_paths(first_page_html: str,
                        max_pages: int = SCHEDULE_MAX_PAGES) -> List[str]:
    """Return a bounded prefix of official schedule pages.

    The live page publishes the total page count in createPageHTML(...).  We
    read that count but keep the Runtime request bound explicit; current
    announced-season cards needed for the initial rollout are on pages 1–8.
    """
    if max_pages < 1:
        raise ValueError("max_pages must be at least 1")
    match = re.search(
        r"createPageHTML\(\s*['\"]page_div['\"]\s*,\s*(\d+)\s*,\s*1\s*,\s*['\"]ycrc['\"]",
        first_page_html,
    )
    page_count = int(match.group(1)) if match else 1
    page_count = min(page_count, max_pages)
    return [SCHEDULE_PATH if page == 1 else f"/zgjxyt/ycrc/ycrc_{page}.shtml"
            for page in range(1, page_count + 1)]


def parse_schedule_page(page_html: str) -> List[ScheduleItem]:
    """Parse concrete schedule cards, retaining their linked detail URLs."""
    items: List[ScheduleItem] = []
    cards = re.finditer(
        r'<div\s+class=["\']clearfix\s+newsfon["\']>(.*?)(?=<div\s+class=["\']clearfix\s+newsfon["\']|<div\s+class=["\']page_num)',
        page_html, flags=re.S | re.I,
    )
    for card_match in cards:
        card = card_match.group(1)
        href = re.search(r'href=["\']([^"\']*/zgjxyt/ycrc/\d{6}/[a-z0-9]+\.shtml)["\']', card, re.I)
        title_match = re.search(
            r'<p[^>]*class=["\'][^"\']*shou_jie[^"\']*["\'][^>]*>\s*<a[^>]*>(.*?)</a>',
            card, flags=re.S | re.I,
        )
        date_text = _schedule_card_text(card, "shou_b2")
        venue = _schedule_card_text(card, "shou_b3")
        performers = _schedule_card_text(card, "shou_b1")
        title = _clean_text(re.sub(r"<[^>]+>", " ", title_match.group(1))) if title_match else ""
        if not href or not title or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text):
            continue
        try:
            datetime.strptime(date_text, "%Y-%m-%d")
        except ValueError:
            continue
        detail_url = href.group(1)
        if not detail_url.startswith("http"):
            detail_url = f"https://www.cnso.com.cn{detail_url}"
        items.append(ScheduleItem(
            detail_url=detail_url,
            title=title,
            event_date=date_text,
            venue=venue,
            performers=performers or None,
        ))
    return items


def _schedule_card_text(card_html: str, class_name: str) -> str:
    match = re.search(
        rf'<div[^>]*class=["\'][^"\']*\b{re.escape(class_name)}\b[^"\']*["\'][^>]*>\s*<p[^>]*>(.*?)</p>',
        card_html, flags=re.S | re.I,
    )
    if not match:
        return ""
    return _clean_text(re.sub(r"<[^>]+>", " ", match.group(1)))


def _plain_text(page_html: str) -> str:
    body = extract_article_body(page_html)
    return _clean_text(re.sub(r"<[^>]+>", " ", body))


def parse_schedule_detail(page_html: str) -> ScheduleDetail:
    """Read explicit schedule metadata, program and cast from a detail page."""
    text = _plain_text(page_html)
    date_match = re.search(r"演出时间\s*[:：]\s*(\d{4}-\d{2}-\d{2})", text)
    detail = ScheduleDetail(event_date=date_match.group(1) if date_match else None)
    timed = re.search(
        r"演出时间\s*[:：]\s*(\d{4})年(\d{1,2})月(\d{1,2})日[^\d]{0,40}(\d{1,2}:\d{2})",
        text,
    )
    if timed:
        timed_date = f"{int(timed.group(1)):04d}-{int(timed.group(2)):02d}-{int(timed.group(3)):02d}"
        if detail.event_date in (None, timed_date):
            detail.event_date = timed_date
            detail.start_time = timed.group(4)

    program_marker = re.search(r"曲目\s*Programme\s*[:：]?", page_html, flags=re.I)
    if program_marker:
        remainder = page_html[program_marker.end():]
        stop_positions = [pos for token in ("</section>", "即将开票", "敬请期待", "<!--End .main-->")
                          if (pos := remainder.find(token)) >= 0]
        fragment = remainder[:min(stop_positions)] if stop_positions else remainder
        program = _clean_text(re.sub(r"<[^>]+>", " ", fragment)).strip(" ：:;；")
        detail.program = program or None

    # CNSO's performer lines are role-labelled. Keep only the explicitly
    # labelled ensemble and guest-artist lines; explanatory/lecturer text is
    # deliberately excluded from Event performers.
    role_lines = []
    for label, value in re.findall(
        r"(回声三重奏|特邀(?:单簧管|中提琴|小提琴|大提琴|钢琴|长笛|双簧管)[^：:]{0,6})\s*[：:]\s*([^A-Za-z。；]{1,30})",
        text,
    ):
        cleaned = _clean_text(value)
        if cleaned:
            role_lines.append(f"{label}：{cleaned}")
    detail.performers = "；".join(dict.fromkeys(role_lines)) or None
    return detail


def schedule_item_to_event(item: ScheduleItem, detail_html: Optional[str] = None,
                           today: Optional[date] = None) -> Optional[Event]:
    """Build a future event from a schedule card, with linked-page enrichment.

    Calendar identity fields remain authoritative. Detail time/program/cast are
    accepted only when the linked detail page confirms the same calendar date.
    A failed or sparse detail page does not discard the concrete schedule card.
    """
    cutoff = today or date.today()
    try:
        session_date = datetime.strptime(item.event_date, "%Y-%m-%d").date()
    except ValueError:
        return None
    if session_date < cutoff:
        return None

    venue = "北京音乐厅" if item.venue.strip().casefold() == "beijing concert hall" else item.venue.strip()
    detail = parse_schedule_detail(detail_html) if detail_html else ScheduleDetail()
    trusted_detail = detail.event_date in (None, item.event_date)
    start_time = detail.start_time if trusted_detail else None
    performers = (detail.performers if trusted_detail and detail.performers
                  else item.performers)
    program = detail.program if trusted_detail else None
    raw_date = f"{item.event_date} {start_time}" if start_time else item.event_date
    candidate = RawCandidate(
        candidate_id=f"cnso-schedule-{item.detail_url.rsplit('/', 1)[-1]}",
        source=SOURCE_NAME,
        source_url=item.detail_url,
        raw_title=item.title,
        raw_date_text=raw_date,
        raw_venue_text=venue,
        raw_performer_text=performers,
        raw_program_text=program,
        raw_price_text=None,
        raw_ticket_status=None,
        raw_page_content="",
    )
    event = build_event(candidate, city=DEFAULT_CITY)
    event.conductor = _extract_conductor(program or "")
    event.soloists = _extract_soloists(program or "")
    apply_lifecycle(event, discovery_title=event.event_name)
    return event


def fetch(path: str, timeout: int = 20) -> str:
    url = path if path.startswith("http") else f"{BASE_URL}{path}"
    request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            assert response.status == 200
            return response.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise CNSOError(f"request failed for {url}: {exc}") from exc
