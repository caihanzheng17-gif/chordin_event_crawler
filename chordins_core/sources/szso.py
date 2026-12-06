"""深圳交响乐团 SZSO (Shenzhen Symphony Orchestra) official discovery adapter.

SZSO is the Shenzhen Symphony Orchestra's official Struts2 server-rendered
site (www.sso.org.cn, HTTP-only, no JS required). Every concert and news item
is one ``infodetail.action?id=...`` page; the flagship 音乐会 archive is the
pid=305 listing, paginated as ``infolist.action?pid=305&curPage=N``.

Discovery (PARTIAL, evidence-based):
  The pid=305 archive is reverse-chronological across the 2015-2027 seasons
  (26 pages, ~300 rows at recon time). Its rows are prose cards without a
  reliable machine date (each row is a title + subtitle + picture, per the
  captured list305.html), and it interleaves real concerts with metadata
  entries (购票指南, season-overview pages such as "深圳交响乐团2026-2027音乐季"
  which announce a season but hold no single event date). So discovery
  extracts every ``infodetail.action?id=...`` row, skips the known metadata
  shapes, and confirms each surviving row's real date + time by fetching and
  parsing its detail page — only upcoming (>= today) concerts are surfaced.
  The archive is fully crawlable, but confirming dates requires one detail
  fetch per row and the pagination is open-ended, so this adapter exposes a
  page cap and labels the layer PARTIAL: it enumerates the concrete archive
  it walks (and the season pages), not a guaranteed-complete global index.

Detail layout (three verified real templates, all parsed by this adapter):
  A. Prose 演出信息 block: "演出时间：2027.01.09（周六）11:00/16:00/20:30，
     演出地点：深圳音乐厅；" — one page can hold SEVERAL timed sessions
     (the Rakhlin "拉赫林的疯狂一日" day has 11:00/16:00/20:30).
  B. 时间：/地点： key-value table (新世界, 图兰朵, 布鲁克纳, 光明之声):
     "时间：2026年10月16日 周五 20:00；地点：深圳音乐厅二楼演奏大厅".
  C. 票价/演出时间/演出时长/地址 card (继续宠爱, 丝路新章, 新星·协奏曲之夜):
     "票价 280/180/120 / 演出时间 9月15日（周二）20:00 / 地址 深圳万象天地剧场".
  All three also carry 指挥：X (or 指挥 &nbsp; X), 演奏：深圳交响乐团, and a 曲目 /
  演出曲目 programme block; some carry 票价 / 演出票价.

Venue identity is pinned at the Adapter layer. split_venue() has no 深圳音乐厅
entry, so its generic NCPA hall loop would wrongly chop "深圳音乐厅" into
venue=深圳 / hall=音乐厅. As with GSO / Shanghai Concert Hall, this adapter
builds through the unchanged build_event (normalize/classify/validate/dedup all
participate) and then re-pins venue=深圳音乐厅 for any venue text that starts
with the canonical name (the trailing token, e.g. 二楼演奏大厅 / 五楼小剧场,
becomes venue_hall). Non-canonical venues (光明文化艺术中心·大剧场,
龙岗国际艺术中心·歌剧厅, 深圳万象天地剧场) are PRESERVED verbatim — never
rewritten to 深圳音乐厅, never force-split.

Programme is preserved: when a page carries real 曲目 content, Event.program is
kept (never set to None — deliberately unlike GSO, which dropped it to satisfy
the frozen dedup engine). Session-level programming is kept when the page
splits works per session (the multi-session Rakhlin day).

Ticket handling is conservative: ticket_status defaults UNKNOWN. The presence
of a WeChat mini-program QR (扫码立即购票) or a 网上购票 link or a "正式开票"
announcement is NOT treated as ON_SALE — only an explicit on-page status word
(在售 / 售票中 / 已售罄 / 未开售) moves it. No buy_url is fabricated (the Event
schema has no buy_url field; SZSO sells via an external WeChat/mini-program
path anyway).

City is fixed 深圳 (SZSO's home; never guessed from the title).
"""
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from html import unescape
from typing import Dict, List, Optional, Tuple
from urllib.request import Request, urlopen

from chordins_core.models.event import Event, EventStatus, TicketStatus
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate

SOURCE_NAME = "szso"
BASE_URL = "http://www.sso.org.cn"
LIST_PATH = "/infolist.action?pid=305&curPage={page}"
DETAIL_PATH = "/infodetail.action?id={id}&pid=305"

# Venue identity is pinned at the Adapter layer (split_venue has no entry for
# 深圳音乐厅 and would chop it into 深圳 / 音乐厅).
DISCOVERY_STATUS = "PARTIAL"     # the pid=305 archive is crawled up to a page cap
CANONICAL_VENUE = "深圳音乐厅"
CITY = "深圳"
# SZSO's own concerts are performed by the Shenzhen Symphony Orchestra.
ENSEMBLE = "深圳交响乐团"

# The pid=305 archive is reverse-chronological; upcoming rows sit on early
# pages. Discovery walks the first N pages (PARTIAL — see module note).
MAX_DISCOVERY_PAGES = 10
# Rows whose title matches these shapes carry no single event date (metadata).
_METADATA_PATTERNS = (
    re.compile(r"购票指南"),
    re.compile(r"音乐季$"),            # season-overview pages, e.g. "…2026-2027音乐季"
    re.compile(r"音乐季\s*导赏"),
    re.compile(r"祝贺|感谢|招募|招聘|志愿者|公告|启事|新闻|专访|回顾|导赏"),
)


class SZSOError(RuntimeError):
    """Raised for transport, HTTP, or non-recoverable parse errors."""


@dataclass
class DiscoveredItem:
    """One row of the pid=305 archive (a candidate concert detail page)."""
    id: str
    title: str
    subtitle: str                       # optional <h5> tagline; not used for dates
    source: str = SOURCE_NAME
    source_url: str = ""
    is_metadata: bool = False


@dataclass
class SZSOSession:
    """One timed performance within a concert page."""
    start_time: str
    program: Optional[str] = None       # that session's own 曲目 slice (if split)


@dataclass
class SZSOConcert:
    """One parsed concert detail page (may hold several SZSOSession)."""
    id: str
    title: str
    date: Optional[str] = None          # ISO YYYY-MM-DD
    times: List[str] = field(default_factory=list)
    sessions: List[SZSOSession] = field(default_factory=list)
    venue_text: Optional[str] = None
    venue_hall: Optional[str] = None
    conductor: Optional[str] = None
    soloists: Optional[str] = None
    ensemble: str = ENSEMBLE
    program: Optional[str] = None       # base programme text
    ticket_price: Optional[str] = None
    ticket_status: str = "UNKNOWN"
    event_status: str = "NORMAL"
    # True when the concert's only date is a year-less "N月N日（星期）" that
    # uniquely resolves to an already-past year (e.g. a 2026 archived show seen
    # in Dec). Never set from a guess: ambiguous / no-year-match stays False.
    is_known_past: bool = False
    source_url: str = ""
    season_names: List[str] = field(default_factory=list)   # e.g. 2026-2027音乐季


# ---------------------------------------------------------------------------
# HTML / text helpers ---------------------------------------------------------
# ---------------------------------------------------------------------------

def _clean_space(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = re.sub(r"[ \t\r\f\v ]+", " ", value)
    value = re.sub(r"\n\s*\n+", "\n", value)
    return value.strip() or None


def _strip_tags(value: str) -> str:
    return unescape(re.sub(r"<[^>]+>", " ", value))


def _content_html(html: str) -> str:
    """Slice the article body: from the title (labt) down to the footer."""
    start = html.find('<div class="labt">')
    if start < 0:
        start = 0
    end_markers = ['class="info_text"', '精彩评论', '<div class="page_foot">',
                   '<!-- Foot Start -->']
    end = len(html)
    for marker in end_markers:
        idx = html.find(marker, start)
        if 0 < idx < end:
            end = idx
    return html[start:end]


def _visible_lines(html: str) -> List[str]:
    """Ordered non-empty visible text lines of the article body."""
    block = _content_html(html)
    out: List[str] = []
    for chunk in re.split(r"<br\s*/?>|</p>", block):
        text = _clean_space(_strip_tags(chunk))
        if text:
            out.append(text)
    return out


# ---------------------------------------------------------------------------
# Date / time resolution -------------------------------------------------------
# ---------------------------------------------------------------------------

# Full date forms actually observed on SZSO pages:
#   2027.01.09           (Rakhlin 演出时间)
#   2026.09.06           (炽夜探戈)
#   2026年10月16日         (新世界 时间：)
#   2026年9月11日（周五） 20:00   (丝路新章 -演出时间-)
#   10月27日（周二）20:00 / 9月15日（周二）20:00   (year in prose, see below)
#   2024 年 11 月 15 日   (spaced Chinese; free/public-archive pages)
#   2025/9/26            (Hämmerlin 2025-2026 season)
#   2026-10-16           (ISO dash)
# Whitespace is allowed around the year/month/day (so "2024 年 11 月 15 日"
# parses), and the separators span 年 / . / - / / .
_DATE_FULL_RE = re.compile(
    r"(?P<year>20\d{2})\s*(?:年|[.\-/])\s*(?P<month>\d{1,2})\s*(?:月|[.\-/])\s*"
    r"(?P<day>\d{1,2})\s*日?"
)
_DATE_MD_RE = re.compile(r"(?P<month>\d{1,2})\s*月\s*(?P<day>\d{1,2})\s*日")
_TIME_RE = re.compile(r"(?<!\d)(?:[01]\d|2[0-3]):[0-5]\d")


def _iso(year: str, month: str, day: str) -> Optional[str]:
    try:
        datetime(int(year), int(month), int(day))
    except ValueError:
        return None
    return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"


def _collect_times(text: str) -> List[str]:
    """All HH:MM tokens on the line (used for multi-session 11:00/16:00/20:30)."""
    found = _TIME_RE.findall(text)
    out: List[str] = []
    for t in found:
        if t not in out:
            out.append(t)
    return out


# A Chinese weekday directly attached to a year-less "N月N日（W）" date, e.g.
# "3月10日（二）20:00" / "9月15日（周二）20:00" / "2024 年 11 月 15 日" style weekdays.
_WEEKDAY_CHAR = re.compile(r"[（(]\s*(?:周|星期)?\s*(?P<wd>[一二三四五六日])\s*[)）]")
# 一..日 -> datetime.weekday() (Monday == 0).
_WEEKDAY_TO_INT = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6}


def _md_with_weekday(visible: List[str]) -> Optional[Tuple[int, int, int]]:
    """First visible year-less ``N月N日`` that carries an explicit weekday.

    Returns ``(month, day, weekday_int)`` where weekday_int = ``datetime.weekday()``
    (Monday == 0 .. Sunday == 6), or None when the page states no month/day with a
    weekday. Used ONLY to decide whether a year-less date is a uniquely-confirmed
    PAST performance (never to invent ``event_date``)."""
    for line in visible:
        m = _DATE_MD_RE.search(line)
        if not m:
            continue
        w = _WEEKDAY_CHAR.search(line)
        if not w or w.group("wd") not in _WEEKDAY_TO_INT:
            continue
        return int(m.group("month")), int(m.group("day")), _WEEKDAY_TO_INT[w.group("wd")]
    return None


_YEAR_WINDOW = 2  # reasonable range: [today.year - 2, today.year + 2]


def _yearless_date_uniquely_past(month: int, day: int, weekday: int,
                                 today: Optional[date] = None) -> bool:
    """True ONLY when (month, day) with the given weekday maps to EXACTLY ONE
    year in ``[today.year - 2, today.year + 2]`` and that single year is already
    in the past relative to ``today``.

    Strict (never guesses): if the weekday matches more than one year (ambiguous)
    or no year, or the uniquely matched year is not yet past, returns False — the
    caller keeps the event as NEEDS_CHECK with ``event_date=None`` and does not
    drop it. Weekday mismatches on the source (a typo'd weekday) cannot silently
    drop a future show: a wrong weekday either matches no year or matches a
    non-unique set, both of which keep the event."""
    base = today or date.today()
    candidates = []
    for y in range(base.year - _YEAR_WINDOW, base.year + _YEAR_WINDOW + 1):
        try:
            if date(y, month, day).weekday() == weekday:
                candidates.append(y)
        except ValueError:
            continue
    if len(candidates) != 1:
        return False
    return datetime(candidates[0], month, day).date() < base


def resolve_date(visible: List[str], raw_html: str) -> tuple:
    """Resolve (date, times) from a concert page.

    Returns ``(event_date, times)`` where event_date is ``YYYY-MM-DD`` or None.
    A year-less "N月N日" date is only accepted when the page itself confirms the
    same month-day with a year elsewhere (e.g. the 演出时间 card says 9月15日 and
    the 演出介绍 prose says 2026年9月15日). We never guess a year, so a date with
    no confirmable year resolves to None (-> the event routes to NEEDS_CHECK
    rather than being assigned an invented slot).
    """
    # 1) A fully-qualified date anywhere pins the year.
    full: Optional[str] = None
    full_month_day: Optional[tuple] = None
    for line in visible:
        m = _DATE_FULL_RE.search(line)
        if m:
            full = _iso(m.group("year"), m.group("month"), m.group("day"))
            full_month_day = (int(m.group("month")), int(m.group("day")))
            break

    # 2) The first month-day-only date (times may follow on the same line).
    md: Optional[tuple] = None
    md_times: List[str] = []
    for line in visible:
        m = _DATE_MD_RE.search(line)
        if m:
            md = (int(m.group("month")), int(m.group("day")))
            md_times = _collect_times(line[max(0, m.start() - 1):])
            break

    if full is not None:
        # Times: prefer those on the same line as the full date; fall back to
        # the first month-day line (multi-session 演出时间 rows carry them).
        for line in visible:
            if _DATE_FULL_RE.search(line):
                times = _collect_times(line)
                if times:
                    return full, times
        for line in visible:
            if _DATE_MD_RE.search(line) and md == (int(_DATE_MD_RE.search(line).group("month")),
                                                   int(_DATE_MD_RE.search(line).group("day"))):
                times = _collect_times(line[max(0, _DATE_MD_RE.search(line).start() - 1):])
                if times:
                    return full, times
        for line in visible:
            times = _collect_times(line)
            if times:
                return full, times
        return full, []

    # 3) Year-less month-day: only honored if the same month-day appears with a
    #    year on the page (prose confirmation). Otherwise None (NO guessing).
    if md is not None:
        if full_month_day == md:
            return full, md_times   # full was set above only if full_month_day==md
        # Search the FULL raw html (not just visible lines) for the qualified date.
        for m in _DATE_FULL_RE.finditer(raw_html):
            if (int(m.group("month")), int(m.group("day"))) == md:
                confirmed = _iso(m.group("year"), m.group("month"), m.group("day"))
                return confirmed, md_times
        return None, md_times
    return None, []


# ---------------------------------------------------------------------------
# Venue, cast, programme, price, ticket ---------------------------------------
# ---------------------------------------------------------------------------

_VENUE_TOKENS = ("深圳音乐厅", "光明文化艺术中心", "龙岗国际艺术中心", "深圳万象天地剧场")


_VENUE_TOKENS = ("深圳音乐厅", "光明文化艺术中心", "龙岗国际艺术中心",
                 "深圳万象天地剧场", "西乡会堂", "深圳美术馆")

# Purchase / UI noise that must never become part of a venue (or, worse, its
# hall): "深圳音乐厅购票小程序", "深圳音乐厅购票", …  The 购票小程序 block on a
# 唐璜-style page is a buy button, not a performance hall.
_VENUE_UI_RE = re.compile(r"购票小程序|网上购票|订票|购票")


def _strip_venue_ui(value: str) -> str:
    """Drop trailing purchase/UI tokens from a venue string (购票小程序, 购票…)."""
    out = _VENUE_UI_RE.sub("", value)
    return out.strip("；;,，。 ")


def _clean_venue(value: Optional[str]) -> Optional[str]:
    """Trim punctuation, purchase-UI tokens, and a trailing English
    transliteration from a venue string."""
    if not value:
        return None
    v = re.sub(r"[ \t\xa0]+", "", value).strip("；;,，。")
    if not v:
        return None
    v = _strip_venue_ui(v)
    if not v:
        return None
    # A Chinese venue may be followed by its English name ("深圳音乐厅
    # Shenzhen Concert Hall") — keep only the Chinese portion.
    cut = re.search(r"[A-Za-z]", v)
    if cut:
        v = v[:cut.start()].strip()
    return v.rstrip("；;，,。 ") or None


# A page's <h2> title + author/view meta block ("…深圳万象天地剧场 \n 作者:
# 深圳交响乐团 \n ,浏览: 4053") is noise that must never be taken as the venue
# even when the title itself contains a recognised venue name.
_META_NOISE_RE = re.compile(r"作者:|浏览:|浏览量")

# Venue label, optionally spaced ("地 点：") and/or emoji-prefixed ("📍地址").
# Only a NON-ASCII prefix (an emoji) is tolerated — a decorative ASCII wrapper
# ("-演出地点-") is not consumed, so the value never becomes "-".
_VENUE_LABEL_RE = re.compile(
    r"^(?:[^\x00-\x7f]{0,2}?)?"
    r"(?:演\s*出\s*地\s*点|活\s*动\s*地\s*点|地\s*点|地\s*址|Venue|Location)"
    r"[：:]?\s*(.*)$",
    re.I,
)


def resolve_venue(visible: List[str]) -> Optional[str]:
    """First explicit venue on the page (地点/地址/活动地点 label or a recognised
    venue string). Non-canonical venues are preserved verbatim.

    Handles the label with an inline value ("地点：深圳音乐厅 …"), the label on
    its own line with the value on the next line (新世界 / 山海和鸣 活动地点), and
    the template-C card where the venue is a standalone line (丝路新章 / 新星).
    Labels are whitespace-tolerant ("地 点：深圳西乡会堂") and emoji-prefixed
    ("📍地址").
    """
    for i, line in enumerate(visible):
        m = _VENUE_LABEL_RE.match(line)
        if not m:
            continue
        val = m.group(1).strip()
        if val and not _META_NOISE_RE.search(val):
            cleaned = _clean_venue(val)
            if cleaned:
                return cleaned
        # bare label: venue value sits on a nearby line
        for j in range(i + 1, min(i + 3, len(visible))):
            if _META_NOISE_RE.search(visible[j]):
                continue
            cleaned = _clean_venue(visible[j])
            if cleaned:
                return cleaned
    # Recognised venue string without a label (template C 地址 card / 演出地点 row).
    for line in visible:
        if _META_NOISE_RE.search(line):
            continue
        for token in _VENUE_TOKENS:
            if token in line and len(line) < 45:
                cleaned = _clean_venue(line)
                if cleaned:
                    return cleaned
    return None


def _split_venue_text(venue_text: Optional[str]) -> tuple:
    """(venue, hall): canonical 深圳音乐厅 [+ hall] pinned at the Adapter layer.
    Non-canonical venues pass through unchanged with no hall invented (a
    "·大剧场" / "·歌剧厅" suffix is part of the venue name, not a hall split)."""
    if not venue_text:
        return None, None
    text = _strip_venue_ui(venue_text.strip().rstrip("；;，,。 "))
    if not text:
        return None, None
    if text == CANONICAL_VENUE:
        return CANONICAL_VENUE, None
    if text.startswith(CANONICAL_VENUE):
        hall = _clean_venue(text[len(CANONICAL_VENUE):])
        # A "购买/购票小程序" suffix is a buy button, not a hall — never a hall.
        if hall and _VENUE_UI_RE.search(hall):
            hall = None
        return CANONICAL_VENUE, hall
    return text, None


def resolve_cast(visible: List[str]) -> tuple:
    """(conductor, soloists, ensemble) from the page's explicit cast lines.

    Conductor = the 指挥 entry (指挥：X or "指挥 &nbsp; X"). 演奏/演出 → ensemble.
    Other roles (钢琴/小提琴/指挥之外) are collected as featured soloists.
    """
    conductor: List[str] = []
    soloists: List[str] = []
    ensemble = ENSEMBLE
    inst_seen = set()
    for line in visible:
        m = re.match(r"^指挥[：:\s\xa0]+([^\n]{1,30})$", line.replace(" ", " "))
        if m:
            name = m.group(1).strip().rstrip("，,。;；")
            if name and name not in conductor:
                conductor.append(name)
            continue
        m = re.match(r"^(演奏|演出|乐团)[：:\s\xa0]+([^\n]{1,40})$",
                     line.replace(" ", " "))
        if m:
            ens = m.group(2).strip().rstrip("，,。;；")
            if ens:
                ensemble = ens
            continue
        # Lead-instrument soloists: "钢琴：克劳迪娅·杨" / "小提琴：王嘉懿"
        m = re.match(r"^(钢琴|小提琴|大提琴|中提琴|长笛|双簧管|单簧管|大管|圆号|小号|打击乐|独奏)[：:\s\xa0]+(.{1,30})$",
                     line.replace(" ", " "))
        if m:
            role = m.group(1)
            name = m.group(2).strip().rstrip("，,。;；").split()[0]
            if role not in inst_seen:
                inst_seen.add(role)
                if name and name not in soloists:
                    soloists.append(name)
    return ("；".join(conductor)) or None, ("；".join(soloists)) or None, ensemble or None


_PROGRAM_STOP_RE = re.compile(
    r"^(演出亮点|亮点|导赏|温馨提示|观演提示|购票|票价|演出时长|建议观看|演出介绍|注意|说明|"
    r"演出阵容|阵容|艺术家|演员表|制作人员|乐团介绍|演出曲目改编者|"
    r"剧场服务|购票指南|\*实际曲目)"
)


def _is_qumu_header(line: str) -> bool:
    return bool(re.match(r"^(曲目|演出曲目|节目单|演出节目单|Program|program)([：:\s]|$)", line))


# A role/label word that must never count as a composer on a "作曲 : 作品" work
# line (指挥：X, 钢琴：X, 时间：…, 地点：… etc.). Program work-lines use a real
# composer name ("莫里斯 · 拉威尔 : G 大调钢琴协奏曲"), never one of these.
_WORK_ROLE_TOKEN = (
    r"指挥|钢琴|小提琴|大提琴|中提琴|长笛|双簧管|单簧管|大管|圆号|小号|长号|大号|"
    r"打击乐|竖琴|独奏|演奏|演出|乐团|合唱|指挥家|时间|地点|地址|票价|时长|"
    r"曲目|节目|导赏|期|场|厅"
)
# A work line: "作曲者: 作品名" where the composer is a multi-char CJK name
# (may carry 中·/space middle dots, e.g. "莫里斯 · 拉威尔") and the whole line
# is not prose (no 。，； sentence punctuation) and not a long paragraph.
_WORK_LINE_RE = re.compile(
    r"^[一-龥·・．\s　]{2,14}\s*[：:]\s*\S.{0,90}$"
)
_WORK_ROLE_RE = re.compile(r"^(?:" + _WORK_ROLE_TOKEN + r")[\s：:]")


def _is_work_line(line: str) -> bool:
    s = line.strip()
    if not s or "。" in s or "，" in s or "；" in s or len(s) > 120:
        return False
    if not _WORK_LINE_RE.match(s):
        return False
    if _WORK_ROLE_RE.match(s):      # 指挥：X / 时间：… never a work line
        return False
    return True


def _program_from_block(block: List[str]) -> Optional[str]:
    """Readable programme text of a line block.

    With an explicit 曲目 / 演出曲目 / 节目单 header, the works after it are
    kept. Without one (template-C pages whose 演出介绍 prose carries the
    repertoire, e.g. 丝路新章), we start at the first programme-like line and
    stop at the next structural header. A headerless page whose works are
    written as "作曲者 : 作品名" runs (Hämmerlin's Ravel/Berlioz) is detected
    the same way. Either way a non-programme leading block (title, 作者 meta,
    ticket card, artist bios) is never returned.
    """
    start = None
    for i, line in enumerate(block):
        if _is_qumu_header(line):
            start = i + 1
            break
    lines = block[start:] if start is not None else block
    if start is None:
        # No header: a programme-like line itself marks where the prose begins —
        # either a book-title / 演出以 marker, or a "作曲 : 作品" work line that
        # begins a run of ≥2 consecutive work lines (real repertoire).
        prog_idx = None
        for i, line in enumerate(lines):
            if re.search(r"《|演出以|精选曲目|演出曲目包含", line):
                prog_idx = i
                break
        if prog_idx is None:
            # A "作曲 : 作品" work line that is confirmed by a second work line
            # near it (Hämmerlin interleaves English transliterations between the
            # Chinese work lines, so we allow a small window rather than strict
            # adjacency).
            for i in range(len(lines)):
                if _is_work_line(lines[i]) and any(
                        _is_work_line(lines[j])
                        for j in range(i + 1, min(i + 4, len(lines)))):
                    prog_idx = i
                    break
        if prog_idx is None:
            return None
        lines = lines[prog_idx:]
    out: List[str] = []
    for line in lines:
        if _PROGRAM_STOP_RE.match(line.strip()):
            break
        text = line.strip()
        if not text:
            continue
        out.append(text)
    text = "\n".join(out).strip()
    for cut in ("温馨提示", "（曲目以演出当日为准）", "*实际曲目及顺序以现场演出为准"):
        k = text.find(cut)
        if k >= 0:
            text = text[:k].strip()
    return text or None


# Session headers: ①11:00 ②16:00 ③20:30 ("拉赫林的疯狂一日").
_SESSION_HEADER_RE = re.compile(r"[①-⑳]\s*(\d{1,2}:\d{2})")


def resolve_program(visible: List[str]) -> Optional[str]:
    """Base programme text of the page (after the first 曲目 header)."""
    return _program_from_block(visible)


def session_programs(visible: List[str]) -> Dict[str, Optional[str]]:
    """Map each ①/②/③ session time to its own 曲目 slice, when the page splits
    the repertoire per session (the multi-session day). Empty dict otherwise."""
    headers = [(i, m) for i, line in enumerate(visible)
               if (m := _SESSION_HEADER_RE.match(line))]
    if not headers:
        return {}
    result: Dict[str, Optional[str]] = {}
    for k, (i, m) in enumerate(headers):
        t = m.group(1)
        end = headers[k + 1][0] if k + 1 < len(headers) else len(visible)
        prog = _program_from_block(visible[i + 1:end])
        if prog:
            result[t] = prog
    return result


def resolve_price(visible: List[str]) -> Optional[str]:
    """First 票价/演出票价 price string.

    A price line looks like "980/780/580", "￥980/780/580/…", "118元/88元" or
    "280/180/120". Date lines (2026年9月4日 周五 20:00) are never prices and
    always excluded.
    """
    for line in visible:
        m = re.match(r"^(?:票价|演出票价)[：:　 ]*(.*)$", line)
        if m and m.group(1).strip():
            return _clean_space(m.group(1)).strip("，,。;；")
    for line in visible:
        stripped = line.strip().lstrip("￥¥").strip()
        # Never a price: it's a date, weekday or a time.
        if re.search(r"[年月日]|Mon|Tue|Wed|Thu|Fri|Sat|Sun|:\d\d", stripped):
            continue
        if re.search(r"^\d+[\d/\.元．,，]*\d+$", stripped) and ("/" in stripped or "元" in stripped):
            return _clean_space(stripped).strip("，,。;；")
    return None


def resolve_ticket_status(visible: List[str], raw_html: str) -> str:
    """Explicit on-page status words only. A WeChat QR / 网上购票 link / 正式开票
    announcement is NOT a status — ticket_status stays UNKNOWN unless a status
    word itself is present (在售 / 售票中 / 已售罄 / 未开售 / 已结束)."""
    text = "\n".join(visible) + " " + _strip_tags(raw_html)
    if re.search(r"已售罄|售罄|sold\s*out", text, re.I):
        return TicketStatus.SOLD_OUT
    if re.search(r"售票中|在售|热卖", text):
        return TicketStatus.ON_SALE
    if re.search(r"未开售|未开始|即将开售|未售", text):
        return TicketStatus.NOT_ON_SALE
    if re.search(r"已结束|已关闭", text):
        return TicketStatus.CLOSED
    return TicketStatus.UNKNOWN


def resolve_event_status(visible: List[str]) -> str:
    text = "\n".join(visible)
    if re.search(r"取消|因故取消", text):
        return EventStatus.CANCELLED
    if re.search(r"延期|改期", text):
        return EventStatus.POSTPONED
    return EventStatus.NORMAL


# ---------------------------------------------------------------------------
# parse_detail -----------------------------------------------------------------
# ---------------------------------------------------------------------------

def parse_detail(html: str, item: Optional[DiscoveredItem] = None,
                 today: Optional[date] = None) -> SZSOConcert:
    """Parse one SZSO detail page into a SZSOConcert (multi-session aware).

    ``today`` is only used to judge whether a year-less "N月N日（星期）" date is a
    uniquely-confirmed PAST performance (leak-prevention); it never invents an
    ``event_date``."""
    visible = _visible_lines(html)

    title = ""
    m = re.search(r"<h2[^>]*>(.*?)</h2>", html, re.S)
    if m:
        title = _clean_space(_strip_tags(m.group(1))) or ""
    if not title and item:
        title = item.title

    date_, times = resolve_date(visible, html)
    # 建议 A: when the only date is a year-less "N月N日（星期）" that uniquely
    # resolves to an already-past year, flag the concert so the past-gate can drop
    # it (no event_date invented; ambiguous / future / no-year stays False).
    is_known_past = False
    if date_ is None:
        mdw = _md_with_weekday(visible)
        if mdw is not None:
            month, day, weekday = mdw
            is_known_past = _yearless_date_uniquely_past(
                month, day, weekday, today or date.today())
    venue_text = resolve_venue(visible)
    conductor, soloists, ensemble = resolve_cast(visible)
    price = resolve_price(visible)
    event_status = resolve_event_status(visible)

    # Programme: base text + (for a multi-session day) a per-session slice.
    base_program = resolve_program(visible)
    per_session = session_programs(visible)

    sessions: List[SZSOSession] = []
    if times and len(times) > 1 and per_session:
        # Multi-session page that splits its repertoire per session.
        for t in times:
            sessions.append(SZSOSession(start_time=t,
                                        program=per_session.get(t, base_program)))
    elif times:
        single = per_session.get(times[0]) or base_program
        sessions.append(SZSOSession(start_time=times[0], program=single))
    else:
        # No explicit time on the page (rare): one session with blank time so
        # the build still yields an event whose slot routes to NEEDS_CHECK.
        sessions.append(SZSOSession(start_time="", program=base_program))

    source_url = item.source_url if item else ""
    return SZSOConcert(
        id=item.id if item else "",
        title=title,
        date=date_,
        times=times,
        sessions=sessions,
        venue_text=venue_text,
        conductor=conductor,
        soloists=soloists,
        ensemble=ensemble or ENSEMBLE,
        program=base_program,
        ticket_price=price,
        ticket_status=resolve_ticket_status(visible, html),
        event_status=event_status,
        source_url=source_url,
        is_known_past=is_known_past,
    )


# ---------------------------------------------------------------------------
# build_event (pipeline normalize/classify/validate/dedup all untouched) ------
# ---------------------------------------------------------------------------

def _is_past(event_date: Optional[str], today: date) -> bool:
    if not event_date:
        return False
    try:
        return datetime.strptime(event_date, "%Y-%m-%d").date() < today
    except ValueError:
        return False


def _is_datetime_past(event_date: Optional[str], start_time: Optional[str],
                      today: date) -> bool:
    """True when the (date, HH:MM) slot's day is before `today`."""
    if not event_date or not start_time:
        return False
    try:
        slot = datetime.strptime(f"{event_date} {start_time}", "%Y-%m-%d %H:%M")
    except ValueError:
        return False
    return slot.date() < today


def build_event_from_concert(concert: SZSOConcert,
                             today: Optional[date] = None) -> List[Event]:
    """Build one Event per timed session via the UNCHANGED build_event path,
    then pin venue, enrich cast, preserve programme, re-derive the fingerprint
    and re-validate. ticket_status stays UNKNOWN unless the page states one.
    """
    cutoff = today or date.today()
    if concert.date and _is_past(concert.date, cutoff):
        # The whole day is already behind us — surface nothing.
        return []
    if concert.is_known_past:
        # 建议 A: the only date is a year-less "N月N日（星期）" that uniquely
        # resolves to an already-past year (e.g. an archived 2026 万象天地 show
        # seen in Dec). Drop it rather than leak a date=None old show; we never
        # assign the guessed year to event_date.
        return []
    # For an upcoming day, drop any session whose own (date, HH:MM) has passed
    # (e.g. 11:00 on today's date at 14:00), but keep time-less and future ones.
    sessions = [
        s for s in concert.sessions
        if not s.start_time or not _is_datetime_past(concert.date, s.start_time, cutoff)
    ]
    sessions = sessions or concert.sessions

    events: List[Event] = []
    for session in sessions:
        start_time = session.start_time or None
        program_text = session.program or concert.program or ""

        candidate = RawCandidate(
            source=SOURCE_NAME,
            source_url=concert.source_url,
            raw_title=concert.title or f"深圳交响乐团音乐会",
            raw_date_text=f"{concert.date} {start_time or ''}".strip()
                          if concert.date else "",
            raw_venue_text=CANONICAL_VENUE,   # pinned below anyway
            raw_performer_text=concert.ensemble,
            raw_program_text=program_text,
            raw_price_text=concert.ticket_price,
            raw_ticket_status=concert.ticket_status if concert.ticket_status != "UNKNOWN" else None,
            raw_page_content="",
        )
        event = build_event(candidate, city=CITY)

        # 建议 B: when the full date isn't confirmable (year-less), do NOT drop a
        # genuinely parsed start_time (e.g. 山海湾's 20:00). Carry it into the
        # event's slot; event_date stays None and no year is ever guessed.
        if event.event_date is None and start_time:
            event.start_time = start_time

        # --- Adapter-layer venue identity (never via split_venue) ---
        venue, hall = _split_venue_text(concert.venue_text)
        event.venue = venue
        event.venue_hall = hall

        # --- Cast enrichment (from the page's explicit cast lines) ---
        event.performers = concert.ensemble or ENSEMBLE
        event.conductor = concert.conductor
        event.soloists = concert.soloists

        # --- programme is PRESERVED (real repertoire, never dropped) ---
        if program_text:
            event.program = program_text

        # Re-derive the fingerprint on the FINAL fields so identity and
        # data_status reflect what we actually stored.
        event.event_id = make_event_id(
            event.city or "", event.event_date or "", event.start_time or "",
            event.venue or "", event.event_name or "",
            source=event.source or "", source_url=event.source_url or "",
        )

        # EventStatus / TicketStatus are string constants — assign the raw
        # token directly. ticket_status stays UNKNOWN unless the page says one.
        event.event_status = concert.event_status
        event.ticket_status = concert.ticket_status

        validate(event)
        apply_lifecycle(event, discovery_title=event.event_name)
        events.append(event)
    return events


def build_events_from_detail(html: str, item: Optional[DiscoveredItem] = None,
                             today: Optional[date] = None) -> List[Event]:
    # ``today`` feeds both the past-gate and the weekday-known-past judgment so
    # tests use one deterministic reference date for both.
    return build_event_from_concert(parse_detail(html, item, today), today)


# ---------------------------------------------------------------------------
# Discovery -> build (offline-controllable, injectable fetch) ------------------
# ---------------------------------------------------------------------------

# A list-row entry: <a href="/infodetail.action?id=...&pid=305">TITLE</a>
_ROW_LINK_RE = re.compile(
    r"href=['\"]/infodetail\.action\?id=([^&'\"]+)&pid=305['\"][^>]*>([^<]+)</a>"
)
_SUBTITLE_RE = re.compile(r"<h5[^>]*>(.*?)</h5>", re.S)


def parse_list_page(html: str) -> List[DiscoveredItem]:
    """Extract every infodetail row (+ the following <h5> subtitle) from one
    pid=305 page, flagging metadata rows."""
    rows: List[DiscoveredItem] = []
    seen = set()
    for m in _ROW_LINK_RE.finditer(html):
        id_ = m.group(1)
        title = _clean_space(_strip_tags(m.group(2))) or ""
        if not id_ or not title or id_ in seen:
            continue
        seen.add(id_)
        subtitle = ""
        sm = _SUBTITLE_RE.search(html, m.end())
        if sm:
            subtitle = _clean_space(_strip_tags(sm.group(1))) or ""
        is_meta = any(p.search(title) for p in _METADATA_PATTERNS)
        rows.append(DiscoveredItem(
            id=id_,
            title=title,
            subtitle=subtitle,
            source_url=f"{BASE_URL}{DETAIL_PATH.format(id=id_)}",
            is_metadata=is_meta,
        ))
    return rows


def discover(fetch=None, today: Optional[date] = None,
             max_pages: int = MAX_DISCOVERY_PAGES) -> List[DiscoveredItem]:
    """Enumerate the pid=305 archive, skipping metadata rows.

    Only non-metadata rows are returned (dates still need the detail fetch to
    confirm, so discovery here is a candidate list). `fetch(path) -> html` is
    injectable for offline tests. The archive is walked up to `max_pages` pages
    (PARTIAL, see module note).
    """
    fetch = fetch or _http_get
    cutoff = today or date.today()
    items: List[DiscoveredItem] = []
    seen = set()
    for page in range(1, max_pages + 1):
        url = f"{BASE_URL}{LIST_PATH.format(page=page)}"
        try:
            html = fetch(url)
        except SZSOError:
            break   # ran off the end of the archive
        rows = parse_list_page(html)
        if not rows:
            break
        new = 0
        for r in rows:
            if r.is_metadata or r.id in seen:
                continue
            seen.add(r.id)
            items.append(r)
            new += 1
        if new == 0:
            # A page of only metadata / duplicates: keep scanning a little in
            # case real rows resume, but stop early to bound cost.
            continue
    items.sort(key=lambda r: r.title)
    return items


def crawl(fetch_list=None, fetch_detail=None,
          today: Optional[date] = None,
          max_pages: int = MAX_DISCOVERY_PAGES) -> List[Event]:
    """Discover the archive and build one Event per timed session for the
    confirmed-upcoming (>= today) concerts. Both fetchers injectable for
    offline tests.
    """
    list_fetch = fetch_list or _http_get
    detail_fetch = fetch_detail or _http_get
    items = discover(fetch=list_fetch, today=today, max_pages=max_pages)
    events: List[Event] = []
    for item in items:
        html = detail_fetch(item.source_url)
        events.extend(build_events_from_detail(html, item, today))
    return events


# ---------------------------------------------------------------------------
# Live fetch (smoke / manual validation only — never used by default pytest) -
# ---------------------------------------------------------------------------

_DEFAULT_HEADERS = {"User-Agent": "Mozilla/5.0 (Chordins-Event-Crawler/1.0)"}


def _http_get(url: str, timeout: int = 30) -> str:
    request = Request(url, headers=_DEFAULT_HEADERS)
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise SZSOError(f"HTTP status {response.status} for {url}")
            return response.read().decode(response.headers.get_content_charset() or "utf-8",
                                          errors="replace")
    except SZSOError:
        raise
    except Exception as exc:
        raise SZSOError(f"request failed for {url}: {exc}") from exc
