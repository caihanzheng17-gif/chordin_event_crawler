"""深圳大剧院 SZDJY (Shenzhen Grand Theatre) official classical adapter.

SZDJY is the Shenzhen Grand Theatre's official phpcms SSR site
(https://www.szdjy.net). It is a server-rendered, robots-content-permissive
source (no JS needed for list/detail) that exposes each performance as one
detail page under ``index.php?m=content&c=index&a=show&catid=<n>&id=<id>``.
The ticketing surface is a separate SPA at ``ticket.szdjy.net``, which the
detail page links to with a per-program ``#/project_detail/<n>.html`` hash.

Scope is deliberately restricted to the classical orchestral sub-section:
``catid=236`` (乐团演出), which lists the resident 深圳大剧院爱乐乐团
(Shenzhen Grand Theatre Philharmonic) concerts. The theatre's wider 演出信息
list (``catid=10``) mixes non-classical genres (粤剧, ballet/dance, opera
live-casts), so discovery crawls ONLY the 乐团演出 sub-section while a
music_scope gate keeps any mis-categorised item out (verified against a real
粤剧 fixture).

Verified live 2026-10-13:
  * identity: <title>深圳大剧院</title>, ICP备案 粤ICP备15022260号 (nginx + HSTS,
    TLS verifies with the default context — no SSL workaround; HTTP 301 -> HTTPS).
  * list catid=236: <li> block has <span>2026年10月30日  20:00</span>, a title
    in <div class="hd3"><h3>, and an 演出细节 <p>时间：…<br/>地址：…<br/>票价：…</p>
    plus a detail href ``a=show&catid=10&id=<n>``.
  * detail: 演出时间 / 演出地点 / 演出票价 / 观演须知; a 艺术家介绍 block with
    role-labelled bios ``指挥：X``、``唢呐：X`` etc. (bold "Role：Name"); a
    ticket link ``https://ticket.szdjy.net/#/project_detail/<n>.html``.
  * Observed upcoming 爱乐乐团 concerts (as of 2026-10-13):
      id 622  十五周年音乐会              2026-10-30 20:00 大剧场  380/280/180/100/50
      id 607  维也纳之声——莫扎特的交响琴章  2026-11-13 20:00 音乐厅  180/100/50
      id 608  维也纳之声——此"朱庇特"非彼"朱庇特" 2026-12-11 20:00 音乐厅 180/100/50

Field honesty (per project rules):
  * ticket_status has NO explicit token on any observed detail page (售罄/在售/
    售票中/可选座 all absent). It is therefore always UNKNOWN — a 在线购票 button
    or a buy link is NOT on-sale evidence. buy_url is recorded as the real
    per-program ticket.szdjy.net hash link, never fabricated.
  * price comes only from the 票价 field; date/time only from 演出时间; venue held
    at the Adapter layer as 深圳大剧院 with the hall (大剧场/音乐厅) kept separate
    (the shared split_venue has no 深圳大剧院 hall entry for 大剧场, so we pin it).
  * conductor / soloists are recovered only from the explicit Role：Name bios.

Discovery = PARTIAL: 乐团演出 is a discrete published sub-section; there is no
sitewide archive index, so concerts hosted under other catids (e.g. one-off
gala events in 演出信息) are not covered by this scope.
"""
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, MusicScope, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "szdjy"
BASE_URL = "https://www.szdjy.net"
LIST_PATH = f"{BASE_URL}/index.php?m=content&c=index&a=lists&catid=236"
DETAIL_PATH = f"{BASE_URL}/index.php?m=content&c=index&a=show&catid=10&id={{id}}"

# The resident orchestra: the only project in 乐团演出 (catid=236).
ENSEMBLE = "深圳大剧院爱乐乐团"
# City + venue identity fixed at the Adapter layer from source evidence
# (Shenzhen Grand Theatre's home; split_venue has no hall entry for 大剧场).
CITY = "深圳"
CANONICAL_VENUE = "深圳大剧院"

# ticketing SPA base; the per-program hash id is appended from the detail page.
TICKET_BASE = "https://ticket.szdjy.net"


class SzdjyError(RuntimeError):
    """Raised for transport, HTTP, or non-recoverable parse errors."""


@dataclass
class DiscoveredShow:
    """One performance enumerated by the 乐团演出 list page."""
    id: str
    title: str
    event_date: Optional[str] = None      # YYYY-MM-DD
    start_time: Optional[str] = None      # HH:MM or None
    venue_text: Optional[str] = None      # e.g. "深圳大剧院 音乐厅"
    price: Optional[str] = None
    source: str = SOURCE_NAME
    source_url: str = ""
    buy_url: Optional[str] = None
    conductor: Optional[str] = None
    soloists: Optional[str] = None
    program: Optional[str] = None
    brief: Optional[str] = None


# ---------------------------------------------------------------------------
# HTML helpers (pure, offline, fixture-driven) -------------------------------
# ---------------------------------------------------------------------------

def _clean_space(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = re.sub(r"[ \t\r\f\v ]+", " ", value)
    value = re.sub(r"\n\s*\n+", "\n", value)
    return value.strip() or None


def _strip_tags(value: str) -> str:
    return re.sub(r"<[^>]+>", " ", value)


def _parse_cn_datetime(text: Optional[str]):
    """Parse ``2026年10月30日 20:00`` -> (event_date "YYYY-MM-DD", start_time).

    Only an explicit single year+day is accepted; returns (None, None) on a
    date RANGE (``2026年9月28日-10月2日``) or a missing/exotic date rather than
    guessing (one event = one session, never a collapsed range)."""
    if not text:
        return None, None
    m = re.search(r"(20\d{2})年(\d{1,2})月(\d{1,2})日\s*(\d{1,2}:\d{2})?", text)
    if not m:
        return None, None
    # Reject a trailing range marker (e.g. "-10月2日" / "-10月2日"); the string
    # then covers several days and must not collapse into one start date.
    after = text[m.end():]
    if re.search(r"[-—~至]\s*\d{1,2}月\d{1,2}日", after):
        return None, None
    year, month, day, time_ = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
    try:
        d = datetime(year, month, day)
    except ValueError:
        return None, None
    return f"{year:04d}-{month:02d}-{day:02d}", time_


# ---------------------------------------------------------------------------
# List (catid=236 乐团演出) parsing ------------------------------------------
# ---------------------------------------------------------------------------

# <span>2026年10月30日  20:00 </span>
_LIST_DATE_RE = re.compile(r"<span>(\s*20\d{2}年\d{1,2}月\d{1,2}日\s*(?:\d{1,2}:\d{2})?)</span>")
# <div class="hd3"><h3> TITLE <i></i></h3>
_LIST_TITLE_RE = re.compile(r'class="hd3">\s*<h3>(.*?)<i', re.S)
# detail href ...a=show&catid=10&id=622
_LIST_ID_RE = re.compile(r"a=show&catid=10&id=(\d+)")
# 演出细节 <p>时间：…<br/> 地址： …<br/> 票价： …</p>
_LIST_DETAIL_RE = re.compile(
    r"时间[：:]\s*([^<]*?)<br/?>\s*地址[：:]\s*([^<]*?)<br/?>\s*票价[：:]\s*([^<]*)",
    re.S,
)


# Function-bearing anchors that prove the 乐团演出 list page format is intact.
# A page with NONE of these (yet non-trivial in size) means the site was
# re-templated and real upcoming shows are being silently hidden -> surface it
# as an explicit failure instead of the old silent ``parse_list -> [] -> ok_zero``.
_LIST_STRUCTURE_ANCHORS = (
    _LIST_TITLE_RE,     # class="hd3">  concert-card header
    _LIST_ID_RE,        # a=show&catid=10&id=NNNN  detail href
    _LIST_DATE_RE,      # <span>2026年10月30日 ...</span>  session date
)
_LIST_MIN_STRUCTURE_SIZE = 1000   # below this the page is too thin to call a break


def _list_format_intact(html: str) -> bool:
    """True when the list page still carries any function-bearing anchor."""
    return any(pat.search(html or "") for pat in _LIST_STRUCTURE_ANCHORS)


def parse_list(html: str) -> List[DiscoveredShow]:
    """Extract every show from the 乐团演出 list page as one DiscoveredShow.

    Each <li> is one performance (one date+time slot). The list already carries
    title / date / time / venue / price; the detail page (fetched later) adds
    cast / program / the per-program buy URL. One <li> -> one slot (never a
    range collapsed into a single Event).

    Structural-break guard: if the page is non-trivial yet carries NONE of the
    function-bearing anchors (``hd3`` / ``a=show&catid=10&id=`` / a session-date
    ``<span>``), the site was re-templated and real upcoming shows would be
    silently dropped as ``[]``. We raise :class:`SzdjyError` in that case so the
    runner records an explicit failure instead of a misleading ``ok_zero``
    (M7 收尾批次 E: 源页结构失效不得静默吞掉真实事件)."""
    if (html or "") and len(html) >= _LIST_MIN_STRUCTURE_SIZE \
            and not _list_format_intact(html):
        raise SzdjyError(
            "乐团演出 list page structure not matched (no hd3/a=show&catid=10&id/"
            "session-date anchors) — site re-templated; real shows would be "
            "silently dropped."
        )
    out: List[DiscoveredShow] = []
    for li in re.findall(r"<li>(.*?)</li>", html, re.S):
        idm = _LIST_ID_RE.search(li)
        tm = _LIST_TITLE_RE.search(li)
        if not idm or not tm:
            continue
        title = re.sub(r"\s+", " ", _strip_tags(tm.group(1))).strip()
        if not title:
            continue
        show = DiscoveredShow(
            id=idm.group(1),
            title=title,
            source_url=DETAIL_PATH.format(id=idm.group(1)),
        )
        dm = _LIST_DATE_RE.search(li)
        if dm:
            show.event_date, show.start_time = _parse_cn_datetime(dm.group(1).strip())
        dm2 = _LIST_DETAIL_RE.search(li)
        if dm2:
            # 地址 may be "深圳大剧院 大剧场"; keep the full venue_text for hall split.
            show.venue_text = _clean_space(dm2.group(2))
            show.price = _clean_space(dm2.group(3))
        out.append(show)
    return out


def parse_list_urls(html: str) -> List[str]:
    """Detail URLs of every show on the 乐团演出 list page (incl. stale ids the
    caller filters). Kept separate so tests can assert the discovery surface."""
    return [DETAIL_PATH.format(id=m) for m in _LIST_ID_RE.findall(html)]


# ---------------------------------------------------------------------------
# Detail parsing --------------------------------------------------------------
# ---------------------------------------------------------------------------

# 演出时间 label; the VALUE lives in the sibling <strong>/<span> block BETWEEN this
# label and the next info label (演出地点 / 演出票价 / 演出时长), e.g.
#   <strong>...演出时间:</strong><br />
#   <strong>...2026年10月30日 20:00</strong><br />
#   <strong>...演出地点:</strong><br />
#   <strong>...深圳大剧院大剧场</strong><br />
#   <strong>...演出票价：</strong><br />
#   <span>380/280/180/100/50</span><strong>元</strong><br />
_DETAIL_LABELS = ("演出时间", "演出地点", "演出票价", "演出时长")
# per-program ticket hash link
_DETAIL_BUY_RE = re.compile(r'https://ticket\.szdjy\.net/#/project_detail/(\d+)\.html')
# role-labelled bio: <strong>指挥：张亮</strong>  (any Role：Name at paragraph head)
_BIO_ROLE_RE = re.compile(r">([一-鿿]{2,6})[：:]\s*([一-鿿·•A-Za-z]{2,40})<")


def _kv_value(html: str, label: str) -> Optional[str]:
    """Value text of a label:value block on the detail page.

    Labels and values are sibling <strong>/<span> blocks separated by <br/>;
    the value is the tag-stripped text between this label and the next info
    label (or end of the info block). Returns None when the label is absent."""
    idx = html.find(label)
    if idx < 0:
        return None
    start = html.find(">", idx) + 1      # past the label's opening tag
    # Value may sit in a nested <span>; take text up to the next info label.
    end = len(html)
    for other in _DETAIL_LABELS:
        if other == label:
            continue
        pos = html.find(other, start)
        if pos != -1:
            end = min(end, pos)
    seg = html[start:end]
    # trim: value is the first non-empty tag-stripped line inside seg
    value = _clean_space(_strip_tags(seg))
    return value

# Soloist roles (anything that is not the conductor). Observed real roles:
# 唢呐 (id 622). Kept open to real role names seen on other pages.
_CONDUCTOR_ROLE = "指挥"
_SOLOIST_ROLE_ALLOW = {
    "唢呐", "钢琴", "小提琴", "大提琴", "中提琴", "低音提琴", "长笛", "双簧管",
    "单簧管", "大管", "圆号", "小号", "长号", "大号", "竖琴", "打击乐", "马林巴",
    "琵琶", "古筝", "二胡", "竹笛", "声乐", "独唱", "演唱", "女高音", "男高音",
    "女中音", "男中音", "男低音", "独奏", "独舞", "领舞",
}

# Non-classical theatrical/dramatic genre markers the frozen classify() is
# silent on ("粤剧《帝女花》" -> scope None, because 粤剧 is neither a classical
# form-word nor a NON_CLASSICAL word). The resident orchestra's own section
# (catid=236) is the classical boundary, so these never normally reach the
# builder; this set is a defensive second line so a mis-categorised 粤剧/话剧/
# 相声 item is excluded rather than surfaced as NEEDS_CHECK. It is ONLY applied
# when the frozen classifier has NOT already returned CLASSICAL (a frozen
# CLASSICAL verdict — e.g. a ballet/舞剧 event classify recognises — is always
# trusted over this guard).
_NON_CLASSICAL_GENRES = [
    "粤剧", "京剧", "越剧", "沪剧", "评剧", "豫剧", "黄梅戏", "戏曲",
    "话剧", "相声", "曲艺", "快板", "小品", "综艺", "脱口秀",
    "木偶剧", "儿童剧", "杂技", "马戏", "魔术", "皮影戏",
]


def _has_non_classical_genre(text: Optional[str]) -> bool:
    if not text:
        return False
    return any(genre in text for genre in _NON_CLASSICAL_GENRES)


def _hall_from_venue_text(venue_text: Optional[str]) -> Optional[str]:
    """Hall token = venue text minus the canonical institution name.

    Real texts: "深圳大剧院 大剧场", "深圳大剧院 音乐厅", "深圳大剧院大剧场".
    Removing the canonical prefix leaves the hall (大剧场 / 音乐厅); a text that
    does not carry the canonical venue prefix is discarded, never guessed."""
    if not venue_text:
        return None
    text = venue_text.strip()
    if text == CANONICAL_VENUE:
        return None
    if text.startswith(CANONICAL_VENUE):
        return _clean_space(text[len(CANONICAL_VENUE):]) or None
    return None


def _extract_cast(html: str) -> (Optional[str], Optional[str]):
    """Conductor + soloists from the 艺术家介绍 role-labelled bios.

    Reads bold paragraphs "Role：Name" in the bio block that follows the
    艺术家介绍 marker. The 指挥 entry is the conductor; every other allowed role
    is a soloist (ordered by first appearance). Names are page evidence, never
    guessed. Only names with an explicit role label are taken."""
    idx = html.find("艺术家介绍")
    if idx < 0:
        return None, None
    block = html[idx:idx + 30000]
    conductor: List[str] = []
    soloists: List[str] = []
    seen = set()
    for m in _BIO_ROLE_RE.finditer(block):
        role, name = m.group(1), m.group(2).strip()
        if name in seen:
            continue
        seen.add(name)
        if role == _CONDUCTOR_ROLE:
            conductor.append(name)
        elif role in _SOLOIST_ROLE_ALLOW:
            soloists.append(name)
    return ("；".join(conductor) or None, "；".join(soloists) or None)


def _extract_brief(html: str) -> Optional[str]:
    """The 简要 (summary) prose from the list page / a short page intro.

    The szdjy detail pages' 演出曲目 keyword matches the orchestra's general bio,
    not a per-concert program list, so we do not fabricate a structured program
    field. We keep the 简要 paragraph when present as programme-related prose;
    otherwise None. (See module note on `program` below.)"""
    # The detail page has no clean per-concert 曲目 list; return the 简要/简介
    # prose from the 观演 block if present. Most detail pages carry no such
    # paragraph, so this is usually None.
    idx = html.find("简要：")
    if idx < 0:
        idx = html.find("剧目简介")
    if idx < 0:
        return None
    seg = html[idx:idx + 2000]
    paras = [p for p in re.findall(r"<p[^>]*>(.*?)</p>", seg, re.S)]
    lines = [_clean_space(_strip_tags(p)) for p in paras]
    lines = [l for l in lines if l]
    return "\n".join(lines) or None if lines else None


def parse_detail(html: str, show: DiscoveredShow) -> DiscoveredShow:
    """Enrich one DiscoveredShow with the detail page's own fields.

    The detail page is the source of truth for date/time/venue/price (the list
    echoes them) and adds the per-program buy URL + cast bios. The detail's
    演出时间 takes precedence over the list echo."""
    time_txt = _kv_value(html, "演出时间")
    if time_txt:
        d, t = _parse_cn_datetime(time_txt)
        if d:
            show.event_date = d
        if t:
            show.start_time = t
    venue_txt = _kv_value(html, "演出地点")
    if venue_txt:
        show.venue_text = venue_txt or show.venue_text
    price_txt = _kv_value(html, "演出票价")
    if price_txt:
        show.price = price_txt or show.price
    bm = _DETAIL_BUY_RE.search(html)
    if bm:
        show.buy_url = f"{TICKET_BASE}/#/project_detail/{bm.group(1)}.html"
    show.conductor, show.soloists = _extract_cast(html)
    show.brief = _extract_brief(html)
    return show


# ---------------------------------------------------------------------------
# build_event pipeline (normalize/classify/validate/dedup untouched) ---------
# ---------------------------------------------------------------------------

def _is_past(event_date: Optional[str], today: date) -> bool:
    if not event_date:
        return False
    try:
        return datetime.strptime(event_date, "%Y-%m-%d").date() < today
    except ValueError:
        return False


def build_event_from_show(show: DiscoveredShow, today: Optional[date] = None) -> Optional[Event]:
    """Turn one parsed show into one Event (one show = one Event).

    Goes through the UNCHANGED build_event -> normalize -> classify -> validate
    path, then pins the canonical 深圳大剧院 venue identity at the Adapter layer
    (never routed through split_venue's hall rules), enriches cast, re-derives
    the fingerprint and re-validates.

    Non-classical exclusion: an Event whose frozen classify() produces a
    non-CLASSICAL music_scope is dropped (the 粤剧/dance items in the wider
    演出信息 list never enter scope, and any leak is filtered here).

    ticket_status is ALWAYS UNKNOWN — szdjy exposes no status token; the buy
    URL is recorded as evidence, never as ON_SALE.
    """
    if not show.event_date:
        return None
    cutoff = today or date.today()
    if _is_past(show.event_date, cutoff):
        return None

    venue = CANONICAL_VENUE
    hall = _hall_from_venue_text(show.venue_text)

    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=show.source_url,
        raw_title=show.title,
        raw_date_text=f"{show.event_date} {show.start_time or ''}".strip(),
        raw_venue_text=venue,  # pin canonical venue through build_event
        raw_performer_text=ENSEMBLE,
        raw_program_text=show.brief or (show.title or ""),
        raw_price_text=show.price,
        raw_ticket_status=None,        # no status token -> NEUTRAL/UNKNOWN
        raw_page_content="",
    )
    event = build_event(candidate, city=CITY)

    # --- Adapter-layer venue identity + cast ---
    event.venue = CANONICAL_VENUE
    event.venue_hall = hall
    event.performers = ENSEMBLE
    event.conductor = show.conductor
    event.soloists = show.soloists
    # program: szdjy has no per-concert programme list; keep the brief/title as
    # program so the classifier/dedup see it, but do not fabricate a work list.
    event.program = show.brief or None

    # --- classical gate (defensive second line; discovery scope is the real
    # boundary). Drop an event only when the frozen classifier says NON_CLASSICAL
    # OR (classifier is silent and the item carries an explicit non-classical
    # theatrical genre marker such as 粤剧). A frozen CLASSICAL verdict is always
    # respected. Verified against the real 帝女花 fixture (scope None + 粤剧). ---
    if event.music_scope == MusicScope.NON_CLASSICAL:
        return None
    if event.music_scope != MusicScope.CLASSICAL and \
            _has_non_classical_genre(f"{show.brief or ''}{show.title or ''}"):
        return None

    # --- honest status: no status token ever found -> UNKNOWN ---
    event.ticket_status = TicketStatus.UNKNOWN
    event.ticket_price = show.price or None

    # Re-derive the fingerprint on the FINAL fields (same pattern as GSO/SZSO).
    event.event_id = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )

    # buy_url is page evidence, not an Event-schema field; surface in smoke only.
    show.buy_url = show.buy_url

    validate(event)
    apply_lifecycle(event, discovery_title=event.event_name)
    return event


def build_events_from_detail(html: str, show: DiscoveredShow,
                             today: Optional[date] = None) -> List[Event]:
    """Parse a detail page and build the (at most one) Event it represents."""
    parse_detail(html, show)
    event = build_event_from_show(show, today)
    return [event] if event else []


# ---------------------------------------------------------------------------
# Discovery + crawl -----------------------------------------------------------
# ---------------------------------------------------------------------------

def discover(html: str, today: Optional[date] = None) -> List[DiscoveredShow]:
    """Discovery from a fetched 乐团演出 list page: keep only upcoming shows.

    ``today`` gates the past filter (these 爱乐乐团 concerts are listed with their
    date; anything before today is already performed and not surfaced)."""
    cutoff = today or date.today()
    shows = parse_list(html)
    keep = [s for s in shows if not _is_past(s.event_date, cutoff)]
    keep.sort(key=lambda s: (s.event_date or "", s.start_time or "", s.id))
    return keep


def crawl(list_html: str, detail_fetch=None, today: Optional[date] = None) -> List[Event]:
    """Discover upcoming 爱乐乐团 concerts and build one Event per detail page.

    ``detail_fetch(url) -> html`` is injectable for offline tests (defaults to
    live fetch_detail)."""
    fetch = detail_fetch or fetch_detail
    cutoff = today or date.today()
    events: List[Event] = []
    for show in discover(list_html, today=cutoff):
        html = fetch(show.source_url)
        events.extend(build_events_from_detail(html, show, today=cutoff))
    return events


# ---------------------------------------------------------------------------
# Live fetch (smoke / manual validation only — never used by default pytest) -
# ---------------------------------------------------------------------------

def _http_get(url: str, timeout: int = 25) -> str:
    request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise SzdjyError(f"HTTP status {response.status} for {url}")
            return response.read().decode("utf-8", errors="replace")
    except SzdjyError:
        raise
    except Exception as exc:
        raise SzdjyError(f"request failed for {url}: {exc}") from exc


def fetch_list(timeout: int = 25) -> str:
    return _http_get(LIST_PATH, timeout)


def fetch_detail(url: str, timeout: int = 25) -> str:
    return _http_get(url, timeout)
