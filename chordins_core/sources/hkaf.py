"""Hong Kong Arts Festival (香港艺术节) — official Gatsby SSR adapter. R4.

Verified 2026-12-10 (see R3_HONGKONG_SOURCE_PORTFOLIO_PRECHECK.md and
R4_HKAF_IMPLEMENTATION_REPORT.md). Unlike the earlier /en/programme HTML page
(which is a big SSR shell), the site publishes structured Gatsby **page-data
JSON** with NO JS and NO anti-bot. We read those JSON files directly:

    * Programme list (index of every 55th-festival programme):
        GET /page-data/en/programme/page-data.json
        -> result.pageContext.listingLdProgrammes  (Permalink, MainBillEn/Tc/Sc,
           ShortTitleEn/Tc/Sc, Thumbnail, Weight)

    * Per-programme detail (all concrete performances + venue + price + cast +
      repertoire + official display time):
        GET /page-data/en/programme/{Permalink}/page-data.json
        -> result.pageContext.templateData.translationData.en  (FLAT keys)
           e.g. programme.programmeDetail.{Permalink}.PerformanceDetail.{N}....

The en translationData is FLAT ("dotted" leaf keys), so we parse it without a
JSON-walker: we enumerate every PerformanceDetail.{N} index and read its
StartTime / EndTime / PerformanceVenue.{V}.Address / Title / Ticketed plus the
programme-level Genre / TimeRemark / ProgramRepertoire.*.Name.

TIME SEMANTICS — verified fixpoint, NOT a guess / NOT "just add 8":
  * StartTime/EndTime are REAL UTC timestamps ("2027-02-18 12:00:00+00:00").
  * The site renders HK-local display time from them, and independently exposes
    that display string: PerformanceDetail.*.TimeRemark (e.g. "<b>18 Feb 20:00
    【Festival Opening】</b>") and *.DateText. Cross-checked on multiple real
    programmes: DateText/TimeRemark "20:00"/"20:15"/"19:30" == StartTime UTC
    12:00/12:15/11:30 + 8h (Asia/Hong_Kong, no DST). So HKAF stores true UTC and
    shows Asia/Hong_Kong wall-clock. Event date/time = StartTime(UTC) + 8h.
  * The test suite asserts this against the official display anchors to keep the
    conversion honest; a record whose UTC time cannot be parsed is dropped, never
    guessed.

CLASSIFICATION boundary (same honest rule as R2 HK Phil / EN Verbier):
  * The en detail is ENGLISH only (MainBill/ShortTitle/Cast/TimeRemark, plus
    English composer names in ProgramRepertoire). The FROZEN Chinese-keyword
    classifier maps English text to None -> NEEDS_CHECK (never recommendable).
  * The LIST page carries *Simplified-Chinese* titles (ShortTitleSc / MainBillSc
    — e.g. "史蒂芬・伊瑟利斯大提琴独奏会"). Feeding that real Sc title (and Sc
    fallbacks) to the frozen classifier DOES hit CLASSICAL (大提琴/小提琴/钢琴/
    管风琴/圆号 and 独奏会/演奏会/音乐会 patterns) — verified. This is NOT a
    classifier change and NOT a bypass: it supplies real Simplified-Chinese
    title text the frozen classifier already understands.
  * music_scope is therefore decided SOLELY by the frozen classifier on the real
    Sc title + real programme text. Non-target shows (中乐/爵士/流行/戏曲/舞蹈/
    展览) that the classifier rates non-CLASSICAL keep their honest rating
    (None -> NEEDS_CHECK). We never lower the bar because a source is "festival".

SCOPE / honesty (R4):
  * SOURCE_NAME="hkaf" keeps HK arts festival as the identity; we do NOT
    impersonate HKSL / HK Phil / any ensemble. No auto cross-source merge with HK
    Phil — any hypothetical relationship is left to existing sidecar machinery.
  * source_url = the stable official detail page
    https://www.hk.artsfestival.org/en/programme/{Permalink} (reproducible).
  * One Feature per PerformanceDetail.{N} concrete performance (multi-day /
    multi-slot programmes -> several Events).
  * City is set to 香港 for HK venues only. The venue Address (e.g. "Concert
    Hall, Hong Kong Cultural Centre") must contain a positive HK signal; a
    non-HK / "To be confirmed" / overseas venue is DROPPED, never mislabelled.
    A programme with NO concrete dated performance yields no Event.
  * ticket_status is ALWAYS UNKNOWN: the page-data exposes pricing but no
    explicit on-sale / sold-out token. Never fabricated.

Frozen building blocks reused UNCHANGED: build_event / validate /
make_event_id / classify / normalize / audit_log / sqlite_store. City config
(香港 -> Asia/Hong_Kong) was already added by R2 owner approval.

The PAST-DATE GATE and the 30-day product window stay in the RUNNER / downstream
filter respectively — never here.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Callable, List, Optional
from urllib.request import Request, urlopen

from chordins_core.pipeline.build_event import build_event, RawCandidate

SOURCE_NAME = "hkaf"

# Official Gatsby page-data JSON (no JS, no anti-bot), verified 2026-12-10.
LIST_DATA_URL = "https://www.hk.artsfestival.org/page-data/en/programme/page-data.json"
DETAIL_DATA_BASE = "https://www.hk.artsfestival.org/page-data/en/programme"
# Public detail page URL used as the stable, reproducible source_url.
DETAIL_URL_BASE = "https://www.hk.artsfestival.org/en/programme"

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chordins-r4-hkaf/1.0",
    "Accept": "application/json,text/html,*/*",
}

# HK arts-festival venues seen live (Concert Hall/Grand Theatre at Hong Kong
# Cultural Centre or Hong Kong City Hall, plus 大馆/赛马会立方 etc.). A venue
# matching none of these signals is a non-HK / overseas stop -> dropped.
_HK_VENUE_SIGNALS = (
    "Hong Kong", "香港", "大馆", "中环", "屯门", "荃湾", "西九",
)


class HKAFError(RuntimeError):
    """Transport, malformed-data, or non-recoverable business error."""


@dataclass
class Programme:
    """One festival programme (from the list page index)."""
    permalink: str
    title_sc: Optional[str]      # Simplified-Chinese title (classifier input)
    title_en: Optional[str]
    url: str                     # official detail page (source_url)


@dataclass
class Performance:
    """One concrete performance (一一对应一个 Event)."""
    start_local: str             # "YYYY-MM-DD HH:MM" (Asia/Hong_Kong wall-clock)
    title_sc: Optional[str]      # classifier input (Sc title)
    title_en: Optional[str]
    venue_address: Optional[str]
    price_hint: Optional[str]
    program_text: Optional[str]  # repertoire + about, fed to classifier
    performer_text: Optional[str]
    genre: Optional[str]
    time_remark: Optional[str]   # official HK-local display anchor (verify)
    source_url: str              # stable official detail page


# --- UTC plumbing ------------------------------------------------------------
_UTC_RE = re.compile(
    r"(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?(?:[+-]\d{2}:?\d{2}|Z)?"
)
# Asia/Hong_Kong has NO daylight saving (fixed UTC+8) — verified against the
# site's own display anchors (TimeRemark/DateText), never a blind "+8".
_HK_OFFSET = timedelta(hours=8)


def utc_to_hk_local(utc_str: Optional[str]) -> Optional[str]:
    """UTC timestamp -> Asia/Hong_Kong wall-clock "YYYY-MM-DD HH:MM".

    Returns None for unparseable / missing input (dropped, never guessed).
    Cross-day wrapping handled by datetime arithmetic (e.g. 23:00Z -> 07:00+1d).
    """
    if not utc_str:
        return None
    m = _UTC_RE.match(utc_str.strip())
    if not m:
        return None
    y, mo, d, hh, mi = int(m.group(1)), int(m.group(2)), int(m.group(3)), \
        int(m.group(4)), int(m.group(5))
    try:
        dt = datetime(y, mo, d, hh, mi) + _HK_OFFSET
    except ValueError:
        return None
    return dt.strftime("%Y-%m-%d %H:%M")


# --- list page ---------------------------------------------------------------
def _json_get(url: str) -> dict:
    req = Request(url, headers=DEFAULT_HEADERS, method="GET")
    with urlopen(req, timeout=30) as resp:
        if resp.status != 200:
            raise HKAFError(f"HTTP {resp.status} from {url}")
        return json.loads(resp.read().decode("utf-8", "replace"))


def parse_programme_list(payload: dict) -> List[Programme]:
    """Input: page-data.json of the programme list. Return every programme."""
    pc = (payload or {}).get("result", {}).get("pageContext", {})
    items = (pc or {}).get("listingLdProgrammes") or []
    out: List[Programme] = []
    for it in items:
        perm = (it or {}).get("Permalink") or ""
        if not perm:
            continue
        out.append(Programme(
            permalink=perm,
            title_sc=_clean(it.get("ShortTitleSc")) or _clean(it.get("MainBillSc")),
            title_en=_clean(it.get("ShortTitleEn")) or _clean(it.get("MainBillEn")),
            url=f"{DETAIL_URL_BASE}/{perm}",
        ))
    return out


# --- detail page (flat translationData leaf keys) ----------------------------
def _prefix_keys(flat: dict, prefix: str):
    return {k: v for k, v in flat.items() if k.startswith(prefix)}


def _clean(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    s = " ".join(str(v).split())
    return s or None


def _strip_remark(v: Optional[str]) -> Optional[str]:
    """TimeRemark/DateText may carry <b>…</b> and a duration note — strip tags."""
    if not v:
        return None
    s = re.sub(r"<[^>]+>", " ", str(v))
    return _clean(s)


def _parse_time_remark(remark: str) -> Optional[str]:
    """Pull "HH:MM" (HK-local, e.g. "18 Feb 20:00") out of TimeRemark/DateText
    so tests can cross-check the UTC->HK conversion against the official anchor."""
    m = re.search(r"(\d{1,2})[:.](\d{2})", remark)
    if not m:
        return None
    hh, mm = int(m.group(1)), int(m.group(2))
    return f"{hh:02d}:{mm:02d}"


def _performance_indexes(flat: dict, base: str) -> List[int]:
    """Every PerformanceDetail.{N} that has a StartTime (concrete performances)."""
    idx = set()
    pre = f"{base}.PerformanceDetail."
    for k in flat:
        if not k.startswith(pre):
            continue
        rest = k[len(pre):]
        head = rest.split(".", 1)[0]
        if head.isdigit() and rest.endswith(".StartTime"):
            idx.add(int(head))
    return sorted(idx)


def parse_programme_detail(payload: dict, prog: Programme) -> List[Performance]:
    """Input: detail page-data.json for one programme. Return every performance
    at a positively-HK venue with a concrete (parseable) UTC start time."""
    pc = (payload or {}).get("result", {}).get("pageContext", {})
    td = (pc or {}).get("templateData", {}) or {}
    flat = (td.get("translationData", {}) or {}).get("en", {}) or {}
    base = f"programme.programmeDetail.{prog.permalink}"

    genre = _clean(flat.get(f"{base}.Genre"))

    # Repertoire + cast (EN here; text is fed to the frozen classifier).
    reps = sorted({
        v for k, v in flat.items()
        if k.startswith(f"{base}.ProgramRepertoire.")
        and k.endswith(".Name") and isinstance(v, str) and v.strip()
    })
    casts = []
    for k, v in flat.items():
        if k.startswith(f"{base}.ProgramCastAndProduction.") and k.endswith(".Name"):
            casts.append(str(v))
    # About / highlight (programme prose) as optional classifier context.
    about = []
    for k, v in flat.items():
        if (k.startswith(f"{base}.ProgramAboutContent.") and k.endswith(".Content")
                and isinstance(v, str) and v.strip()):
            about.append(str(v))

    perf: List[Performance] = []
    idxs = _performance_indexes(flat, base)
    for i in idxs:
        pbase = f"{base}.PerformanceDetail.{i}"
        start = flat.get(f"{pbase}.StartTime")
        local = utc_to_hk_local(start)
        if not local:
            continue  # unparseable time -> dropped, never guessed
        # Venue address (HK gate).
        addr = next(
            (v for k, v in flat.items()
             if k.startswith(f"{pbase}.PerformanceVenue.") and k.endswith(".Address")),
            None,
        )
        if not _is_hk_venue(addr):
            continue  # non-HK / TBC / overseas venue -> drop, never mislabel
        title = _clean(flat.get(f"{pbase}.Title")) or prog.title_en
        # price hint: gather the numeric HK$ tiers cheaply.
        price_vals = sorted({
            str(v) for k, v in flat.items()
            if k.startswith(f"{pbase}.PerformancePrice.") and k.endswith(".Price")
            and isinstance(v, (int, float))
        })
        # Price hint: prefer the programme-level PriceRange string (e.g.
        # "$820 720 620 520…  $310 260 210"), fall back to the per-performance
        # tier list. Values arrive as ints OR strings — accept both.
        price_vals = []
        for k, v in flat.items():
            if k.startswith(f"{pbase}.PerformancePrice.") and k.endswith(".Price"):
                if isinstance(v, (int, float)):
                    price_vals.append(int(v))
                elif isinstance(v, str) and v.strip().lstrip('$').isdigit():
                    price_vals.append(int(v.strip().lstrip('$')))
        price_vals = sorted(price_vals)
        price_hint = _clean(flat.get(f"{base}.PriceRange")) or (
            ", ".join(f"${v}" for v in price_vals) if price_vals else None)
        # Official display anchor: TimeRemark / DateText sit at programme level
        # (and occasionally per-performance DateText).
        remark = _clean(flat.get(f"{base}.TimeRemark")) or \
            _clean(flat.get(f"{pbase}.DateText"))
        program_text = _join([prog.title_en, " ".join(reps), " ".join(about)])
        performer_text = _join(casts)
        perf.append(Performance(
            start_local=local,
            title_sc=prog.title_sc,
            title_en=title,
            venue_address=addr and _clean(addr),
            price_hint=price_hint,
            program_text=program_text,
            performer_text=performer_text,
            genre=_clean(genre),
            time_remark=remark,
            source_url=prog.url,
        ))
    return perf


def _is_hk_venue(address: Optional[str]) -> bool:
    if not address:
        return False
    return any(sig.lower() in str(address).lower() for sig in _HK_VENUE_SIGNALS)


def _join(parts: List[Optional[str]]) -> Optional[str]:
    return "；".join([p for p in (parts or []) if p and str(p).strip()]) or None


# --- end-to-end --------------------------------------------------------------
def load_all_details(plist: List[Programme],
                     fetch_detail: Optional[Callable[[str], dict]] = None) -> List[Performance]:
    """Fetch each programme's detail page-data and flatten every performance.

    ``fetch_detail(permalink) -> page-data dict``; default does a live GET.
    """
    fetcher = fetch_detail or (
        lambda perm: _json_get(f"{DETAIL_DATA_BASE}/{perm}/page-data.json"))
    perf: List[Performance] = []
    for prog in plist:
        try:
            payload = fetcher(prog.permalink)
            perf.extend(parse_programme_detail(payload, prog))
        except Exception as exc:  # a single programme must not kill the run
            print(f"  hkaf: skip {prog.permalink}: {exc}", file=__import__("sys").stderr)
            continue
    return perf


def discover(fetcher: Optional[Callable[[], str]] = None) -> List[Programme]:
    """Fetch the list page-data and return the programme index."""
    if fetcher is not None:
        raw = fetcher()
        payload = json.loads(raw) if isinstance(raw, str) else raw
    else:
        payload = _json_get(LIST_DATA_URL)
    return parse_programme_list(payload)


def build_performance_event(perf: Performance, today: Optional[date] = None) -> "Event":
    """Build one Event for one concrete HK performance."""
    date_part, _, time_part = perf.start_local.partition(" ")
    # The Sc title is the real Simplified-Chinese classifier input; the EN title
    # and EN programme/repertoire text are honest context folded in (the frozen
    # classifier rates on the Sc title, mirroring the R2 HK Phil /sc design).
    candidate = RawCandidate(
        source=SOURCE_NAME,
        source_url=perf.source_url,
        raw_title=perf.title_sc or perf.title_en or "",
        raw_date_text=f"{date_part} {time_part}",  # "2027-02-18 20:00" (HK local)
        raw_venue_text=perf.venue_address or "",
        raw_performer_text=perf.performer_text,
        raw_program_text=perf.program_text or perf.title_sc or perf.title_en or "",
        raw_price_text=perf.price_hint,
        raw_ticket_status=None,  # no on-sale/sold-out token exposed -> UNKNOWN
        raw_page_content="",
    )
    return build_event(candidate, city="香港", year_hint=int(date_part[:4]))


def build_all_from_fetcher(list_fetcher=None, detail_fetcher=None,
                           today: Optional[date] = None) -> List["Event"]:
    """End-to-end: programme index -> per-programme details -> one Event per
    concrete HK performance. source_url (official detail page) is set when each
    Performance is built in parse_programme_detail."""
    plist = discover(list_fetcher)
    fetch_detail = detail_fetcher or (
        lambda perm: _json_get(f"{DETAIL_DATA_BASE}/{perm}/page-data.json"))
    events: List["Event"] = []
    for prog in plist:
        try:
            payload = fetch_detail(prog.permalink)
            for perf in parse_programme_detail(payload, prog):
                events.append(build_performance_event(perf, today=today))
        except Exception as exc:  # one programme must not kill the run
            print(f"  hkaf: skip {prog.permalink}: {exc}", file=__import__("sys").stderr)
            continue
    return events
