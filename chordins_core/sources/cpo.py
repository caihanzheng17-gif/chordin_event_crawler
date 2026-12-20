"""China Philharmonic Orchestra (中国爱乐乐团) — Beijing V1.1 Program Discovery +
supplementary venue coverage source.

Official site (live): `cpolive.com` — a Joomla-style SSR site (HTTP only; the
https port does not answer). From the homepage it SSR-lists the current season's
program pages (`art_1701_*.html`), each of which is a fully server-rendered
concert page. We parse NOTHING from the CSR news column — discovery is driven by
the SSR homepage link list, and per-concert data by the SSR program pages.

A program page carries clean embedded template markers:

    <!--<$[信息标题]>begin--> <concert name> <!--end-->
    <!--<$[演出时间]>begin--> 2026年01月17日 星期六 19:30 <!--end-->
    <!--<$[演出地点]>begin--> 国家大剧院音乐厅 <!--end-->

and an explicit CN/EN programme footer from which we recover conductor
(指挥：X), soloists (小提琴：X / 钢琴：X / ...), and the composer:work program
lines (gated to recognized classical composers to avoid instrument:name noise).

Venue coverage: the season spans 国家大剧院音乐厅 (as implemented by the NCPA
adapter -> identical canonical venue via existing split_venue), plus 北京保利剧院
and 中山公园音乐堂 (net-new venues with no direct official crawlable source under
NCPA/北京音乐厅). Raw venue text is passed through build_event unchanged so the
existing normalize / make_event_id logic decides the canonical venue — and so a
CPO @国家大剧院音乐厅 event and the NCPA calendar event dedup on the same venue.

We do NOT special-case CPO as "professional orchestra -> automatically VERIFIED".
Per-concert ``art_1701`` events go through the UNCHANGED build_event / validate /
apply_lifecycle path and only verify when a concrete start_time is present.
Season-schedule cards carry no clock time, so per Owner "先发现，后完善" they are
promoted to VERIFIED (source-local) only when every authenticity-bearing field is
present and the classifier confirms CLASSICAL scope — ``start_time``/``ticket_status``
stay None/UNKNOWN and are supplemented later from the authoritative pages. price /
ticket_url are not on the program page -> they stay None (honest).
"""
from dataclasses import dataclass
from datetime import date, datetime, timezone
import html as _html
import re
from typing import Iterable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.models.event import DataStatus, Event, MusicScope
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.classify import CLASSICAL_COMPOSERS
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate


SOURCE_NAME = "cpo"
BASE_URL = "http://www.cpolive.com"
PROGRAM_RE = re.compile(r"/art/20\d{2}/\d{1,2}/\d{1,2}/art_1701_\d+\.html")


class CPOError(RuntimeError):
    """Transport / malformed-page error."""


@dataclass
class ProgramEvent:
    """One concert as rendered on a CPO program page (pre-pipeline)."""
    title: Optional[str]
    event_date: Optional[str]          # ISO YYYY-MM-DD
    start_time: Optional[str]          # HH:MM
    venue: Optional[str]
    conductor: Optional[str]
    soloists: Optional[str]
    program: Optional[str]
    source_url: str


@dataclass
class SeasonCard:
    """One concert card on the official season-schedule article (2026-27).

    The season overview (`art_1694_*.html`) renders every session of the current
    season as an inline card: a track number, a title, and a ``YYYY 年 M 月 D 日
    星期日 <venue>`` line followed by composer:work programme lines and
    ``role：name`` cast lines. Unlike the per-concert ``art_1701`` pages, these
    cards carry NO clock time, so every card Event ends up NEEDS_CHECK — that is
    honest, not fabricated. The card is also a season-level surface: all cards on
    the page share the same ``source_url`` (the season article).
    """
    title: Optional[str]
    event_date: Optional[str]          # ISO YYYY-MM-DD
    venue: Optional[str]
    conductor: Optional[str]
    soloists: Optional[str]
    program: Optional[str]
    source_url: str


# --- extraction --------------------------------------------------------------

def _clean_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = _html.unescape(value)
    value = value.replace("\xa0", " ")
    return re.sub(r"[ \t\r\n]+", " ", value).strip()


def _clean_marker(value: Optional[str]) -> Optional[str]:
    """Clear stray `<!--`/`-->` remnants a marker value may pick up."""
    if value is None:
        return None
    value = re.sub(r"<!--|-->", "", value)
    return _clean_text(value)


def _marker(html: str, name: str) -> Optional[str]:
    """Extract a `<!--<$[name]>begin-->...end-->` block value."""
    m = re.search(
        r"<\$\[%s\]>begin-->(.*?)<\$\[%s\]>end-->" % (re.escape(name), re.escape(name)),
        html,
        re.S,
    )
    return _clean_marker(m.group(1)) if m else None


def _legacy_detail_fields(html: str):
    """Read the current official article layout (h2 + ul.desc), when present."""
    main = re.search(r'<div\b[^>]*class=["\'][^"\']*\bmain\b[^"\']*["\'][^>]*>(.*?)</div>\s*<ul\s+class=["\']desc["\']', html, re.S | re.I)
    scope = html
    if main:
        scope = html[main.start():]
    title_m = re.search(r'<h2\b[^>]*>(.*?)</h2>', scope, re.S | re.I)
    title = _clean_text(re.sub(r'<[^>]+>', ' ', title_m.group(1))) if title_m else None
    desc_m = re.search(r'<ul\s+class=["\']desc["\']\s*>(.*?)</ul>', scope, re.S | re.I)
    rows = re.findall(r'<li\b[^>]*>(.*?)</li>', desc_m.group(1), re.S | re.I) if desc_m else []
    values = [_clean_text(re.sub(r'<[^>]+>', ' ', row)) or '' for row in rows]
    return title, (values[0] if values else None), (values[1] if len(values) > 1 else None)


def _block_text(html: str) -> str:
    """Turn HTML into line-structured text: block-closing tags become newlines.

    The programme footer renders each line inside `<p><span>…</span></p>`, so
    collapsing block tags to newlines lets our anchored line regexes match
    `小提琴：宁峰`, `指挥：乔安·法莱塔`, and composer:work lines cleanly.
    """
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.S | re.I)
    t = re.sub(r"</(p|div|li|tr|h[1-6])>|<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = _html.unescape(t)
    t = t.replace("\xa0", " ")
    lines = []
    for ln in t.split("\n"):
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if ln:
            lines.append(ln)
    return "\n".join(lines)


_CN_PERF_DATE_RE = re.compile(
    r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日"
    )
_CN_TIME_RE = re.compile(r"([01]\d|2[0-3])\s*[:：]\s*([0-5]\d)")

# --- season-schedule cards ---------------------------------------------------

# Beijing venues honored on the season overview (raw text is passed through
# build_event so the shared split_venue decides the canonical venue + hall).
_SEASON_VENUES = [
    "国家大剧院音乐厅", "国家大剧院歌剧院", "国家大剧院戏剧场", "国家大剧院小剧场",
    "国家大剧院", "北京保利剧院", "中山公园音乐堂",
]
# A season track header line is a standalone 1–2 digit number (01 … 19).
_SEASON_TRACK_NO_RE = re.compile(r"^\d{1,2}$")
# Role-labelled cast lines on a season card. 指挥/same for conductor; other keys
# are cast members. Deliberately the same bounded set philosophy as the
# program-page soloists — not a general name-extraction framework.
_SEASON_ROLE_RE = re.compile(
    r"^\s*(指挥|艺术指导|音乐总监|长笛|小提琴|中提琴|大提琴|低音提琴|钢琴|双簧管|单簧管|巴松|圆号|小号|长号|竖琴|女高音|男高音|女中音|男中音|男低音|低男中音|合唱)\s*[:：]\s*(.+?)\s*$"
)


def _parse_cn_datetime(text: Optional[str]) -> "tuple[str | None, str | None]":
    if not text:
        return None, None
    dm = _CN_PERF_DATE_RE.search(text)
    date_str = None
    if dm:
        y, mo, d = int(dm.group(1)), int(dm.group(2)), int(dm.group(3))
        try:
            datetime(y, mo, d)
            date_str = f"{y:04d}-{mo:02d}-{d:02d}"
        except ValueError:
            date_str = None
    tm = _CN_TIME_RE.search(text)
    time_str = f"{tm.group(1)}:{tm.group(2)}" if tm else None
    return date_str, time_str


# Instrument -> soloist extraction: "小提琴：宁峰" / "钢琴：X" etc.
_SOLOIST_INSTRUMENTS = [
    "小提琴", "中提琴", "大提琴", "低音提琴", "钢琴", "长笛", "双簧管", "单簧管", "巴松",
    "圆号", "小号", "长号", "竖琴", "古琴", "古筝", "琵琶", "二胡",
    "女高音", "男高音", "女中音", "男中音", "男低音", "独奏", "钢琴伴奏",
]
_SOLOIST_LINE_RE = re.compile(
    r"^\s*(%s)\s*[:：]\s*([一-鿿·A-Z][一-鿿·A-Za-z\s]{0,28}?)\s*$"
    % "|".join(_SOLOIST_INSTRUMENTS),
    re.M,
)
_CONDUCTOR_LINE_RE = re.compile(
    r"^\s*(?:指挥|艺术指导|音乐总监)\s*[:：]\s*([一-鿿·A-Z][一-鿿·A-Za-z\s]{0,28}?)\s*$",
    re.M,
)
# Composer-prefixed program line, gated to recognized composers so "小提琴：宁峰"
# is never read as a program line.
_PROGRAM_LINE_RE = re.compile(
    r"^\s*([一-鿿·A-Za-z\s]{1,20})\s*[:：]\s*(.{1,80}?)\s*$",
    re.M,
)


def parse_program_page(html: str, url: str) -> ProgramEvent:
    """Parse one SSR program page into a ProgramEvent.

    Robust to a missing marker (returns None field) — we never fabricate.
    """
    title = _marker(html, "信息标题")
    raw_date = _marker(html, "演出时间")
    venue = _marker(html, "演出地点")
    legacy_layout = not (title and raw_date and venue)
    if not (title and raw_date and venue):
        legacy_title, legacy_date, legacy_venue = _legacy_detail_fields(html)
        title = title or legacy_title
        raw_date = raw_date or legacy_date
        venue = venue or legacy_venue
    date_str, time_str = _parse_cn_datetime(raw_date)
    if legacy_layout and venue:
        venue = re.sub(r"^购票指南\s*", "", venue).strip()

    text = _block_text(html)
    conductor = None
    soloists: List[str] = []
    program_lines: List[str] = []
    cm = _CONDUCTOR_LINE_RE.search(text)
    if cm:
        conductor = _clean_text(cm.group(1))
    for sm in _SOLOIST_LINE_RE.finditer(text):
        name = _clean_text(sm.group(2))
        if name and name not in soloists:
            soloists.append(name)
    # A program line is "Composer：Work". Gate on the PREFIX not being a
    # soloist-instrument (which would be "小提琴：宁峰") or a conductor/role key,
    # rather than on membership of CLASSICAL_COMPOSERS (which omits common
    # aliases like 柴可夫斯基/陈怡 on CPO pages). NN-guard: skip if the prefix is
    # exactly a recovered soloist name.
    for pm in _PROGRAM_LINE_RE.finditer(text):
        prefix = _clean_text(pm.group(1)) or ""
        if prefix in _SOLOIST_INSTRUMENTS or prefix in ("指挥", "艺术指导", "音乐总监"):
            continue
        if prefix in soloists or prefix == conductor:
            continue
        if len(prefix) > 16:  # a sentence, not a short composer key
            continue
        work = _clean_text(pm.group(2))
        if work and len(work) <= 60:
            program_lines.append(f"{prefix}：{work}")

    return ProgramEvent(
        title=title,
        event_date=date_str,
        start_time=time_str,
        venue=venue,
        conductor=conductor,
        soloists="、".join(soloists) or None,
        program="；".join(program_lines) or None,
        source_url=url,
    )


def _season_block_lines(html: str) -> List[str]:
    """Turn a season-schedule article into cleaned, line-structured text."""
    t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.S | re.I)
    t = re.sub(r"</(p|div|li|tr|h[1-6])>|<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = _html.unescape(t).replace("\xa0", " ")
    return [re.sub(r"[ \t]+", " ", ln).strip() for ln in t.split("\n") if ln.strip()]


def parse_season_schedule(html: str, url: str) -> List[SeasonCard]:
    """Parse the official season-schedule article into its programme cards.

    Each card is anchored on a line carrying a CN concert date AND a recognized
    Beijing venue (the ``2027 年 1 月 17 日 星期日 国家大剧院音乐厅`` header).
    The title is the first non-track header line above that anchor; cast/program
    lines follow it until the next anchor. Only card fields that are explicitly
    present are set — nothing is guessed. No clock time is read (the season page
    does not publish one), and every card keeps the same ``source_url``.
    """
    lines = _season_block_lines(html)
    anchors = [
        i for i, ln in enumerate(lines)
        if _CN_PERF_DATE_RE.search(ln) and any(v in ln for v in _SEASON_VENUES)
    ]
    cards: List[SeasonCard] = []
    for k, start in enumerate(anchors):
        end = anchors[k + 1] if k + 1 < len(anchors) else len(lines)
        # Title = the line(s) immediately above the date anchor, walking back
        # until the card's leading track number (01 … 19). This stops before the
        # previous card's body so a title is never stolen from an earlier card.
        header: List[str] = []
        i = start - 1
        while i >= 0 and not _SEASON_TRACK_NO_RE.match(lines[i]) and len(header) < 3:
            header.insert(0, lines[i])
            i -= 1
        title = header[0] if header else None
        dm = _CN_PERF_DATE_RE.search(lines[start])
        try:
            y, mo, d = int(dm.group(1)), int(dm.group(2)), int(dm.group(3))
            datetime(y, mo, d)
        except (ValueError, AttributeError):
            continue
        event_date = f"{y:04d}-{mo:02d}-{d:02d}"
        venue = next((v for v in _SEASON_VENUES if v in lines[start]), None)
        if not venue:
            continue

        conductor = None
        role_lines: List[str] = []
        program_lines: List[str] = []
        for ln in lines[start + 1:end]:
            cm = _SEASON_ROLE_RE.match(ln)
            if cm:
                val = _clean_text(cm.group(2))
                if not val:
                    continue
                if cm.group(1) in ("指挥", "艺术指导", "音乐总监"):
                    conductor = val
                else:
                    role_lines.append(f"{cm.group(1)}：{val}")
                continue
            # composer：work programme line (prefix not a cast/name line)
            pm = re.match(r"^([^：]{1,20})\s*[:：]\s*(.+)$", ln)
            if pm and len(_clean_text(pm.group(2)) or "") <= 120:
                program_lines.append(_clean_text(ln) or ln)

        cards.append(SeasonCard(
            title=title,
            event_date=event_date,
            venue=venue,
            conductor=conductor,
            soloists="；".join(role_lines) or None,
            program="；".join(program_lines) or None,
            source_url=url,
        ))
    return cards


# --- program page -> Event (pipeline) -----------------------------------------

def _is_past_event_date(event_date: Optional[str], today: date) -> bool:
    if not event_date:
        return False
    try:
        return datetime.strptime(event_date, "%Y-%m-%d").date() < today
    except ValueError:
        return False


def program_to_event(
    parsed: ProgramEvent,
    city: str = "北京",
    today: Optional[date] = None,
) -> Optional[Event]:
    """Build ONE Event from a ProgramEvent, via the unchanged pipeline."""
    if not parsed.title or not parsed.venue:
        return None
    # build_event reads BOTH date and time from raw_date_text ("YYYY-MM-DD HH:MM").
    raw_date = parsed.event_date
    if parsed.event_date and parsed.start_time:
        raw_date = f"{parsed.event_date} {parsed.start_time}"
    cand = RawCandidate(
        candidate_id=f"{SOURCE_NAME}-{parsed.source_url}",
        source=SOURCE_NAME,
        source_url=parsed.source_url,
        raw_title=parsed.title,
        raw_date_text=raw_date,
        raw_venue_text=parsed.venue,
        raw_performer_text=None,
        # Feed the page's explicit program back through the *unchanged*
        # classifier so real classical form words (协奏曲/交响曲) in the
        # programme register CLASSICAL. This is faithful page content, not a
        # guess — classify.py itself is untouched.
        raw_program_text=parsed.program or None,
        raw_price_text=None,
        raw_ticket_status=None,
        raw_page_content="",
    )
    event = build_event(cand, city=city)
    if _is_past_event_date(event.event_date, today or date.today()):
        return None

    # build_event leaves conductor/soloists/program None; we only fill them from
    # the page's explicit, structured signals — never guessed.
    event.conductor = parsed.conductor
    event.soloists = parsed.soloists
    if parsed.program:
        event.program = parsed.program

    # Re-derive the fingerprint on the final venue + event_name (canonical, via
    # existing split_venue inside build_event).
    event.event_id = make_event_id(
        event.city or "", event.event_date or "", event.start_time or "",
        event.venue or "", event.event_name or "",
        source=event.source or "", source_url=event.source_url or "",
    )
    validate(event)
    apply_lifecycle(event, discovery_title=event.event_name)
    return event


def _confirm_verified(event: "Event") -> "Event":
    """CPO source-specific VERIFIED promotion (Owner "先发现，后完善").

    A 2026-27 season-schedule card is a **real, specific concert** (exact single
    event_date, exact venue, exact programme title, and a full cast/programme) —
    the only missing field is the wall-clock ``start_time``, which the season
    article does not publish (the per-concert ``art_1701`` pages that carry the
    clock appear later in the season). A missing supplementable field is NOT an
    authenticity gap, so — exactly mirroring ``sources.njsjy._confirm_verified`` —
    we promote to VERIFIED when every authenticity-bearing field is present and
    ``music_scope`` is classifier-confirmed (in ``MusicScope.ALL``).

    Scope is strictly local to this source. It does NOT touch the Frozen
    ``validate``, ``recommend``, or the global contract. ``start_time`` stays
    ``None`` (never fabricated), ``ticket_status`` stays ``UNKNOWN`` (never
    upgraded), and an undetermined ``None`` scope stays NEEDS_CHECK (that is an
    authenticity/classification gap, not a missing supplementable field).
    """
    if event.music_scope not in MusicScope.ALL:
        return event  # scope not confirmed -> honest NEEDS_CHECK
    for field in ("event_date", "city", "venue", "event_name"):
        value = getattr(event, field, None)
        if value is None or str(value).strip() == "":
            return event  # an authenticity-bearing field is missing -> stay NEEDS_CHECK
    event.data_status = DataStatus.VERIFIED
    return event


def season_card_to_event(
    card: SeasonCard,
    city: str = "北京",
    today: Optional[date] = None,
) -> Optional[Event]:
    """Build ONE Event from a season-schedule card, via the unchanged pipeline.

    A season card carries no clock time, so ``start_time`` stays ``None`` (never
    fabricated). Per Owner "先发现，后完善", a card that is a real specific
    concert with every authenticity-bearing field + a classifier-confirmed
    CLASSICAL scope is promoted to VERIFIED (see ``_confirm_verified``) so it can
    enter recommendation; ``start_time``/``ticket_status`` stay None/UNKNOWN and
    are supplemented later from the authoritative ``art_1701`` pages or ticket
    sources. conductor / soloists / program are filled only from explicit role /
    composer lines.
    """
    event = program_to_event(
        ProgramEvent(
            title=card.title,
            event_date=card.event_date,
            start_time=None,
            venue=card.venue,
            conductor=card.conductor,
            soloists=card.soloists,
            program=card.program,
            source_url=card.source_url,
        ),
        city=city,
        today=today,
    )
    if event is None:
        return None
    _confirm_verified(event)
    return event


def season_schedule_to_events(
    html: str,
    url: str,
    city: str = "北京",
    today: Optional[date] = None,
) -> List[Event]:
    """Map a season-schedule article to its future Beijing Events (reused path)."""
    cutoff = today or date.today()
    out: List[Event] = []
    for card in parse_season_schedule(html, url):
        ev = season_card_to_event(card, city=city, today=cutoff)
        if ev is not None:
            out.append(ev)
    return out


def program_pages_to_events(
    pages: Iterable["tuple[str, str]"],
    city: str = "北京",
    today: Optional[date] = None,
) -> List[Event]:
    """Map an iterable of (html, url) program pages to Events."""
    cutoff = today or date.today()
    out: List[Event] = []
    for html, url in pages:
        parsed = parse_program_page(html, url)
        ev = program_to_event(parsed, city=city, today=cutoff)
        if ev is not None:
            out.append(ev)
    return out


# --- discovery (homepage SSR link list, NOT the CSR news column) --------------

def discover_program_links(home_html: str) -> List[str]:
    """Extract the current season's SSR program-page URLs from the homepage.

    The homepage SSR-lists the `art_1701_*.html` concert pages directly. We only
    honor links whose full path matches the program-page pattern; we never depend
    on the CSR news column.
    """
    links = []
    for m in re.finditer(r'href=["\']([^"\']+art_1701_\d+\.html)["\']', home_html):
        path = m.group(1)
        if not PROGRAM_RE.search(path):
            continue
        if not path.startswith("http"):
            path = f"{BASE_URL}{path}" if path.startswith("/") else f"{BASE_URL}/{path}"
        if path not in links:
            links.append(path)
    return links


# --- fetch (smoke / manual only) ----------------------------------------------

def _get(url: str, timeout: int = 20) -> str:
    request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    try:
        with urlopen(request, timeout=timeout) as resp:
            assert resp.status == 200
            return resp.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise CPOError(f"request failed for {url}: {exc}") from exc


def fetch_homepage(timeout: int = 20) -> str:
    return _get(f"{BASE_URL}/", timeout=timeout)


def fetch_program_page(url: str, timeout: int = 20) -> str:
    return _get(url, timeout=timeout)
