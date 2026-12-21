"""
Normalization (spec §16/§17). Deliberately minimal:
- date: "N月N日" + a year hint -> ISO date. If no year hint, return None
  rather than guess (§17 forbids guessing dates).
- venue: split "国家大剧院音乐厅" style strings into venue + venue_hall using
  a small known list of NCPA halls. Unknown suffixes are left as venue_hall
  verbatim rather than dropped, per "don't over-clean the original text".
"""
from datetime import datetime
import re
from typing import Optional, Tuple

KNOWN_NCPA_HALLS = ["音乐厅", "歌剧院", "戏剧场", "小剧场", "艺术资料中心", "新闻发布厅"]

# Standalone canonical venue names whose final token coincides with an NCPA
# hall suffix but which are NOT "base venue + hall" — the whole string IS the
# venue's proper name. Splitting them would chop the venue name in half (e.g.
# "北京音乐厅" is the Beijing Concert Hall institution, not 北京 + hall 音乐厅).
# Mirrors the Shanghai whitelist below (which is matched first) and the NCPA
# protection: a known whole venue must never be cut apart by the generic hall
# split. Keyed by canonical name; only venues with real data evidence are listed.
_KNOWN_WHOLE_VENUES = {
    "北京音乐厅",   # Beijing Concert Hall — canonical name, not 北京+音乐厅
}

# Shanghai canonical venues, matched BEFORE the NCPA generic hall split so that
# a venue-wide "音乐厅"/"歌剧院" suffix (which is a real NCPA hall token) does
# not wrongly cut apart a Shanghai venue. Only venues with real data evidence
# are listed; unknown venues still fall through to the NCPA split below.
# (raw_base, canonical_venue) — order matters only for exact-match clarity; none
# of these bases is a prefix of another, so there is no alias collision.
_SHANGHAI_VENUE_BY_BASE = [
    ("上海大歌剧院", "上海大歌剧院"),
    ("上海大剧院", "上海大剧院"),
    ("上海东方艺术中心", "上海东方艺术中心"),
    ("东方艺术中心", "上海东方艺术中心"),
    ("捷豹上海交响音乐厅", "捷豹上海交响音乐厅"),
    ("凯迪拉克·上海音乐厅", "上海音乐厅"),
    ("上海音乐厅", "上海音乐厅"),
    ("贺绿汀音乐厅", "贺绿汀音乐厅"),
    ("上音歌剧院", "上音歌剧院"),
    ("YOUNG剧场", "YOUNG剧场"),
    ("西岸大剧院", "西岸大剧院"),
    ("苏州狮山大剧院", "苏州狮山大剧院"),
    ("上海文化广场", "上海文化广场"),
    ("美琪大戏院", "美琪大戏院"),
    ("兰心大戏院", "兰心大戏院"),
]

# Explicit hall suffix per canonical venue. A "-hall" suffix is only split when
# it is a KNOWN hall for that venue; anything else is not treated as a hall.
# Minimal, extensible city canonicalization (P1.1 / D1). A municipal-suffix
# variant ("上海市") and the bare form ("上海") refer to the same city; dedup and
# the canonical event_id fingerprint must treat them as identical. This is a
# small curated map of the observed major cities only — deliberately NOT a full
# nationwide admin database. Unknown cities pass through unchanged.
_CITY_CANONICAL = {
    "上海市": "上海",
    "北京市": "北京",
    "广州市": "广州",
    "深圳市": "深圳",
    "南京市": "南京",  # R1 (2026-12-09, owner 决策)
    "天津市": "天津",  # R1-E (2026-12-09, owner 决策)
    "香港": "香港",        # R2 (2026-12-10) — keep self-consistent for dedup/fingerprint
    "Hong Kong": "香港",   # R2 (2026-12-10) — HK Phil source may surface the EN city token
    "香港特别行政区": "香港",  # R2 (2026-12-10) — full official name variant
    "杭州市": "杭州",      # ZJSO (2026-12-15, owner 决策) — 浙江交响乐团
    "西安市": "西安",      # Xi'an SnPAC (本阶段, owner 决策) — 陕西大剧院/西安音乐厅
    "厦门市": "厦门",      # 厦门爱乐/闽南大戏院 (本阶段, owner 决策)
    "无锡市": "无锡",      # Wuxi (2026-12-18, owner 决策) — 无锡交响乐团 + 保利场馆矩阵
    "武汉市": "武汉",      # Wuhan 琴台大剧院/音乐厅 (M7-WH-R 2026-12-20) — 保利 platform-backend
    "重庆市": "重庆",      # Chongqing 重庆大剧院 (M7-CQD-R 2026-12-20) — 保利 platform-backend
    "温州市": "温州",      # Wenzhou 温州大剧院 (M7-NCW-Z-R 2026-12-20) — 保利 platform-backend
    "成都市": "成都",      # Chengdu 成都城市音乐厅 (M7-CDC-H 2026-12-21) — cdcsyyt.com
}


def normalize_city(raw_city: Optional[str]) -> Optional[str]:
    """Return the canonical city name for dedup / fingerprinting. Unmapped
    values (and None) are returned unchanged so we never invent data."""
    if raw_city is None:
        return None
    return _CITY_CANONICAL.get(raw_city, raw_city)


_SHANGHAI_HALL_SUFFIX = {
    "上海东方艺术中心": {"音乐厅": "东方音乐厅", "歌剧厅": "东方歌剧厅"},
    "捷豹上海交响音乐厅": {"演艺厅": "演艺厅"},
    "上海音乐厅": {"音乐立方": "音乐立方"},
    "上海大剧院": {"大剧场": "大剧场", "中剧场": "中剧场", "小剧场": "小剧场"},
    "上海大歌剧院": {"申厅": "申厅", "红厅": "红厅"},
}


def _split_shanghai_venue(text: str):
    """Resolve a known Shanghai canonical venue (+ optional explicit hall).
    Returns (venue, hall) or None if the text is not a recognized Shanghai
    canonical venue, in which case the caller falls through to NCPA splitting."""
    for raw_base, canonical in _SHANGHAI_VENUE_BY_BASE:
        if text == raw_base:
            return canonical, None
        if text.startswith(raw_base) and text[len(raw_base):].startswith("-"):
            token = text[len(raw_base) + 1:]
            hall = _SHANGHAI_HALL_SUFFIX.get(canonical, {}).get(token)
            if hall:
                return canonical, hall
            # Recognized venue but unknown/not-yet-known hall suffix: not a
            # supported split -> let the caller decide (falls through).
            return None
    return None


def normalize_date(month: int, day: int, year_hint: Optional[int]) -> Optional[str]:
    if year_hint is None:
        return None
    try:
        datetime(year_hint, month, day)
    except ValueError:
        return None
    return f"{year_hint:04d}-{month:02d}-{day:02d}"


def normalize_time(raw_time: Optional[str]) -> Optional[str]:
    """Pass-through: the source either gives 'HH:MM' or nothing. We never
    invent a time. Returns None (-> caller marks NEEDS_CHECK) if absent."""
    if raw_time is None:
        return None
    raw_time = raw_time.strip()
    if raw_time == "待公布":
        return raw_time
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", raw_time):
        return None
    return raw_time


# Chengdu 城市音乐厅 (cdcsyyt.com) known halls. The source venue text is
# "成都城市音乐厅 室内音乐厅" (base + space + hall). Split BEFORE the generic NCPA
# split so a bare "音乐厅" suffix (which is also an NCPA hall token) does not wrongly
# chop the venue name into "成都城市音乐厅 室内" + "音乐厅". Mirrors the Shanghai
# whitelist-first pattern; only venues with real data evidence are listed.
_CHENGDU_VENUE_BASE = "成都城市音乐厅"
_CHENGDU_HALLS = ("音乐厅", "歌剧厅", "戏剧厅", "室内音乐厅", "小音乐厅")


def _split_chengdu_venue(text: str):
    """Resolve a known Chengdu 成都城市音乐厅 venue (+ optional hall).
    Returns (venue, hall) or None to fall through when text is not the Chengdu
    venue. ``成都城市音乐厅`` bare (no hall) is a valid whole venue -> (venue, None)."""
    if text == _CHENGDU_VENUE_BASE:
        return _CHENGDU_VENUE_BASE, None
    if text.startswith(_CHENGDU_VENUE_BASE) and len(text) > len(_CHENGDU_VENUE_BASE):
        rest = text[len(_CHENGDU_VENUE_BASE):].strip().lstrip("-")
        if rest in _CHENGDU_HALLS:
            return _CHENGDU_VENUE_BASE, rest
        # Recognized venue but unknown/not-known hall -> let caller decide (fall through)
        return None
    return None


def split_venue(raw_venue_text: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if not raw_venue_text:
        return None, None
    text = raw_venue_text.strip()
    shanghai = _split_shanghai_venue(text)
    if shanghai is not None:
        venue, hall = shanghai
        return venue.rstrip("-"), hall
    chengdu = _split_chengdu_venue(text)
    if chengdu is not None:
        venue, hall = chengdu
        return venue.rstrip("-"), hall
    if text in _KNOWN_WHOLE_VENUES:
        return text, None  # standalone canonical venue — never split (e.g. 北京音乐厅)
    for hall in KNOWN_NCPA_HALLS:
        if text.endswith(hall) and len(text) > len(hall):
            # HR-2: a hall split may leave a trailing "-" on the venue base
            # (e.g. "九棵树未来艺术中心-小剧场" -> "九棵树未来艺术中心-"); strip it.
            return text[: -len(hall)].rstrip("-"), hall
    return text.rstrip("-"), None


def collapse_whitespace(text: Optional[str]) -> Optional[str]:
    if text is None:
        return None
    return " ".join(text.split())
