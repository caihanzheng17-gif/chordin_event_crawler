"""Beijing Tourism weekly performance ledger — Beijing V1.1 City-level Discovery
Safety Net source.

北京旅游网 (visitbeijing.com.cn, run by the 北京市文旅局宣传中心) publishes a
weekly SSR article, the 「北京市YYYY年M月D日-M月D日演出预告（附详细名单）」, whose body
embeds an inline `cs_article` JSON and an attached XLSX containing a full weekly
ledger of Beijing commercial performances (serial / venue / group-actor / title /
secondary-category / tertiary-category / performance-time).

Positioning — this is NOT a venue adapter. It is a city-wide Discovery net that
surfaces events across ~178 Beijing venues per week (including venues with no
crawlable official site: 中山公园音乐堂, 北京保利剧院, 大华, 天桥, ...). It is
deliberately routed through the UNCHANGED pipeline:

    xlsx rows -> RawCandidate -> build_event (classify make_event_id validate)

We never trust the source for status solely because it is known-good as a
discovery channel, and we never fabricate fields it does not carry:

  * 演出时间 is an Excel date-serial (base 1899-12-30). It carries BOTH the date
    and a concrete time-of-day (Beijing evening shows land at 19:30), so an
    event can legitimately reach VERIFIED *if* the rest of the row verifies —
    the source does not get a blanket pass.
  * price / ticket_status / ticket_url are NOT in the ledger -> they stay
    None / UNKNOWN. We never guess them.
  * The weekly ledger is ~93% non-classical (相声/笑剧/沉浸 shows). We run every
    row through the existing `classify` and only emit Events whose scope is
    CLASSICAL or MIXED; NON_CLASSICAL / undetermined rows are recognized and
    skipped (a classical infrastructure must not flood its store with comedy).
"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import io
import json
import re
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.request import Request, urlopen
import zipfile
import xml.etree.ElementTree as ET

from chordins_core.models.event import Event, MusicScope
from chordins_core.models.raw_candidate import RawCandidate
from chordins_core.pipeline.build_event import build_event
from chordins_core.pipeline.dedup import make_event_id
from chordins_core.pipeline.lifecycle import apply_lifecycle
from chordins_core.pipeline.validate import validate


SOURCE_NAME = "beijingtourism"
BASE_URL = "http://www.visitbeijing.com.cn"
LIST_PATH = "/culture/performance"
XCEL_BASE = "http://img-rs.visitbeijing.com.cn"

# Excel date serial epoch (1900 system, Lotus 1-2-3 off-by-two handled the usual
# way: Microsoft Excel serial 1 == 1900-01-01, so day 0 == 1899-12-30).
EXCEL_EPOCH = datetime(1899, 12, 30)


class BeijingTourismError(RuntimeError):
    """Raised for transport or malformed ledger errors."""


# ---------------------------------------------------------------------------
# XLSX ledger parsing (pure, offline, fixture-driven) ------------------------
# ---------------------------------------------------------------------------

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

# Header order in the observed weekly ledger (row 1, after the title row 0):
#   序号 | 剧场名称 | 团体名称或演员 | 演出剧目 | 演出二级分类 | 演出三级分类 | 演出时间
COL_SERIAL, COL_VENUE, COL_GROUP, COL_TITLE, COL_CAT2, COL_CAT3, COL_TIME = range(7)

# 演出二级分类 (category2) values that are unambiguously NON-classical, as they
# actually appear in the weekly ledger's own genre taxonomy. A row carrying one
# of these is rejected up-front by THIS adapter (never by classify.py): the
# source's genre column is authoritative, and title-based classification cannot
# tell a 舞剧 (dance drama) or 综艺 (variety) show apart from classical repertoire
# — e.g. 《永不消逝的电波》《颜真卿》《李白》 are 舞蹈/舞剧, 《欢乐北京》
# 《好歌天天唱》 are 综艺, yet their titles carry no music-form cue.
#
# This is deliberately scoped to non-classical genres only. 音乐会 / 歌剧 / 音乐节
# are the genuine classical candidates and are NOT rejected — they flow to
# classify() as before. (Subtlety: 舞剧 is stored as category3 under 舞蹈
# category2, and 相声 lives inside 曲艺, so rejecting the category2 parent covers
# them.)
NON_CLASSICAL_CATEGORY2 = {
    "舞蹈",           # dance / 舞剧 (category3) — 永不消逝的电波, 颜真卿, 李白, 云南印象
    "综艺及其他",     # variety / crosstalk — 欢乐北京, 好歌天天唱
    "儿童剧",         # children's theatre
    "话剧",           # spoken drama
    "曲艺",           # quyi / crosstalk / 相声
    "戏曲",           # Chinese opera (xiqu)
    "音乐剧",         # musical theatre (hard non-classical)
    "脱口秀",         # stand-up comedy
    "马戏杂技魔术",   # circus / acrobatics / magic
    "其他戏剧",       # other theatre
    "剧场演唱会",     # in-theatre concert shows
    "Livehouse",      # live-house rock/pop
    "大型演唱会",     # large-scale (pop) concerts
}


@dataclass
class LedgerRow:
    serial: str
    venue: Optional[str]
    group: Optional[str]
    title: Optional[str]
    category2: Optional[str]   # e.g. 音乐会 / 话剧 / 相声
    category3: Optional[str]
    time_serial: Optional[float]
    source_url: Optional[str]


def parse_xlsx(xlsx_bytes: bytes, source_url: Optional[str] = None) -> List[LedgerRow]:
    """Parse the weekly ledger xlsx into row objects.

    The ledger's sheet1 holds: a title header (row 0), a column header (row 1),
    then data rows. We return every data row verbatim — callers decide scope.
    """
    try:
        z = zipfile.ZipFile(io.BytesIO(xlsx_bytes))
    except zipfile.BadZipFile as exc:
        raise BeijingTourismError(f"not a valid xlsx: {exc}") from exc
    if "xl/sharedStrings.xml" not in z.namelist():
        raise BeijingTourismError("xlsx missing sharedStrings.xml")

    shared = _read_shared_strings(z)
    sheet = next(
        (n for n in z.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")),
        None,
    )
    if sheet is None:
        raise BeijingTourismError("xlsx missing worksheet")

    rows: List[LedgerRow] = []
    for i, row_el in enumerate(_iter_rows(z, sheet)):
        if i < 2:  # row 0 = title, row 1 = column header
            continue
        vals = _row_values(row_el, shared)
        if not vals or not (vals[COL_SERIAL] or "").strip().isdigit():
            continue  # skip trailing blanks / summary rows
        rows.append(_row_obj(vals, source_url))
    return rows


def _read_shared_strings(z: zipfile.ZipFile) -> List[str]:
    root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    out = []
    for si in root.findall(_NS + "si"):
        out.append("".join(t.text or "" for t in si.iter(_NS + "t")))
    return out


def _iter_rows(z: zipfile.ZipFile, sheet: str):
    root = ET.fromstring(z.read(sheet))
    for row_el in root.iter(_NS + "row"):
        yield row_el


def _row_values(row_el, shared: List[str]) -> List[str]:
    vals = [""] * 8
    try:
        cells = list(row_el.findall(_NS + "c"))
    except Exception:
        cells = []
    for c in cells:
        ref = c.get("r", "")
        idx = _col_index(ref)
        if idx is None or idx >= len(vals):
            continue
        tv = c.find(_NS + "v")
        if tv is None:
            continue
        val = shared[int(tv.text)] if c.get("t") == "s" else (tv.text or "")
        vals[idx] = val
    return vals


def _col_index(ref: str) -> Optional[int]:
    m = re.match(r"([A-Z]+)", ref or "")
    if not m:
        return None
    letters = m.group(1)
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return idx - 1


def _row_obj(vals: List[str], source_url: Optional[str]) -> LedgerRow:
    serial = vals[COL_SERIAL].strip()
    time_serial = None
    raw_time = vals[COL_TIME].strip()
    if raw_time:
        try:
            time_serial = float(raw_time)
        except ValueError:
            time_serial = None
    return LedgerRow(
        serial=serial,
        venue=vals[COL_VENUE].strip() or None,
        group=vals[COL_GROUP].strip() or None,
        title=vals[COL_TITLE].strip() or None,
        category2=vals[COL_CAT2].strip() or None,
        category3=vals[COL_CAT3].strip() or None,
        time_serial=time_serial,
        source_url=source_url,
    )


def serial_to_datetime(serial: Optional[float]):
    """Convert an Excel date-serial to (date_str, time_str) or (None, None).

    The serial is fractional: the integer part is days since 1899-12-30 and the
    fraction is the time-of-day (0.8125 == 19:30). Output: ISO date "YYYY-MM-DD"
    and clock "HH:MM". If the fraction is zero we return the date with time None
    (we never fabricate a time where the source gave none).
    """
    if serial is None or serial < 0:
        return None, None
    try:
        dt = EXCEL_EPOCH + timedelta(days=serial)
    except OverflowError:
        return None, None
    date_str = f"{dt.year:04d}-{dt.month:02d}-{dt.day:02d}"
    frac = round(serial - int(serial), 6)
    if frac == 0.0:
        return date_str, None
    minutes = int(round(frac * 1440)) % 1440
    time_str = f"{minutes // 60:02d}:{minutes % 60:02d}"
    return date_str, time_str


# ---------------------------------------------------------------------------
# Rows -> Events (Discovery -> build_event -> classify -> validate) ----------
# ---------------------------------------------------------------------------

def rows_to_events(
    rows: Iterable[LedgerRow],
    city: str = "北京",
    today: Optional[date] = None,
) -> List[Event]:
    """Build Events for the CLASSICAL/MIXED rows only, via the unchanged pipeline.

    Every row is routed through build_event (which runs classify + make_event_id
    + validate). We keep only events whose music_scope is CLASSICAL or MIXED —
    NON_CLASSICAL / undetermined rows are skipped: a classical infrastructure
    must not emit thousands of comedy/相声 shows.
    """
    cutoff = today or date.today()
    events: List[Event] = []
    for row in rows:
        if not row.title or not row.venue:
            continue
        # Up-front genre rejection: the ledger's own 二级分类 is authoritative for
        # non-classical genres (舞蹈/综艺/儿童剧/话剧/曲艺/戏曲/...), so we never
        # route those through classify(). This is a category2-based gate — NOT a
        # title keyword guess, and NOT a change to global classify behavior. An
        # empty category2 is left untouched so a genuinely-classical row with a
        # blank genre cell can still be classified.
        if (row.category2 or "").strip() in NON_CLASSICAL_CATEGORY2:
            continue
        event_date, start_time = serial_to_datetime(row.time_serial)
        if event_date is None:
            continue
        try:
            if datetime.strptime(event_date, "%Y-%m-%d").date() < cutoff:
                continue
        except ValueError:
            continue

        # Feed classify with the title + the category signal. 二级分类 (e.g.
        # "音乐会") is a genre token, not proof of classical repertoire; it is
        # passed as program-text so classify can weigh a genuine formal/instrument
        # cue without auto-marking bare "音乐会". The group/actor becomes performers.
        performers = row.group or ""
        category = f"{row.category2 or ''} {row.category3 or ''}".strip()
        # build_event reads BOTH date and time from raw_date_text ("YYYY-MM-DD HH:MM").
        raw_date = f"{event_date} {start_time}" if start_time else event_date
        cand = RawCandidate(
            candidate_id=f"{SOURCE_NAME}-{row.serial}",
            source=SOURCE_NAME,
            source_url=row.source_url,
            raw_title=row.title,
            raw_date_text=raw_date,
            raw_venue_text=row.venue,
            raw_performer_text=performers or None,
            raw_program_text=category or None,
            raw_price_text=None,
            raw_ticket_status=None,
            raw_page_content="",
        )
        event = build_event(cand, city=city)
        # One ledger row = one dated performance, already specific.
        if event.music_scope not in (MusicScope.CLASSICAL, MusicScope.MIXED):
            continue
        apply_lifecycle(event, discovery_title=event.event_name)
        events.append(event)
    return events


# ---------------------------------------------------------------------------
# Fetch / integration (smoke only — never used by default pytest) ------------
# ---------------------------------------------------------------------------

def _extract_cs_article(html: str) -> Optional[Dict[str, Any]]:
    """Return the cs_article JSON object embedded as a JS string literal."""
    m = re.search(r'var cs_article\s*=\s*"', html)
    if not m:
        return None
    start = m.end()
    # The JS string is JSON, with control chars escaped as \uXXXX and quotes as
    # \". Parse the whole document-ish value between the opening quote and the
    # matching unescaped closing quote.
    out = []
    i = start
    while i < len(html):
        ch = html[i]
        if ch == "\\":
            if i + 1 < len(html):
                out.append(html[i:i + 2])
            i += 2
            continue
        if ch == '"':
            break
        out.append(ch)
        i += 1
    raw = "".join(out)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _xlsx_url(article_obj: Optional[Dict[str, Any]], html: str) -> Optional[str]:
    """Recover the xlsx attachment URL (from cs_article content or raw html)."""
    if article_obj:
        blob = json.dumps(article_obj, ensure_ascii=False)
        m = re.search(r'https?://[^\s"\'\\]+\.xlsx|//[^\s"\'\\]+\.xlsx', blob)
        if not m:
            m = re.search(r'[a-zA-Z0-9_\-/]+\.xlsx', blob)
        if m:
            path = m.group(0)
            return path[2:] if path.startswith("//") else path
    m = re.search(r'(//[a-zA-Z0-9.\-]+/[a-zA-Z0-9_\-/]+\.xlsx)', html)
    if m:
        return m.group(1)[2:]
    return None


def fetch_article(path: str = "/article/4TGARqV3o0I", timeout: int = 25) -> str:
    url = f"{BASE_URL}{path}"
    request = Request(url, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    with urlopen(request, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _resolve_xlsx_url(url: Optional[str]) -> Optional[str]:
    """Normalize a recovered ledger url into an absolute fetch URL (pure)."""
    if not url:
        return None
    if url.startswith(("http://", "https://")):
        return url
    if url.startswith("//"):
        return f"http:{url}"
    if url.startswith("/"):
        return f"{XCEL_BASE}{url}"
    if re.match(r"^[^/]+\.[^/]+/", url):  # scheme-less host-qualified: host/path
        return f"http://{url}"
    return f"{XCEL_BASE}/{url}"


def fetch_xlsx(url: Optional[str], timeout: int = 30) -> bytes:
    full = _resolve_xlsx_url(url)
    if full is None:
        raise BeijingTourismError("no xlsx url recovered")
    request = Request(full, headers={"User-Agent": "Chordins-Event-Crawler/1.0"})
    with urlopen(request, timeout=timeout) as resp:
        return resp.read()


def fetch_weekly_rows(timeout: int = 30):
    """Live end-to-end: article -> xlsx -> rows. Smoke/manual use only."""
    html = fetch_article()
    obj = _extract_cs_article(html)
    url = _xlsx_url(obj, html)
    if url is None:
        raise BeijingTourismError("could not locate weekly xlsx")
    return parse_xlsx(fetch_xlsx(url, timeout=timeout), source_url=f"http://www.visitbeijing.com.cn/{url}")
