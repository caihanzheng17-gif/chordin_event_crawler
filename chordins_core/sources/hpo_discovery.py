"""HPO 杭州爱乐官网乐季演出：Discovery/核验层（非推荐 Event 源）。

定位（对齐 HZPH-2 / 杭州体系收尾 A2）：
    * 杭州爱乐乐团官网 ``www.hzpo.org`` 的乐季演出页（``/plan.html``）**服务端渲染**
      ``<div class="list"><div data-time="YYYY-MM-DD">标题</div>…``，直接给出每一场
      的**标题 + 完整绝对日期**，无需 JS 渲染、无需 OCR、无需预知乐季 ID
      （乐季变化时 ``plan.html`` 自动反映当前乐季）。
    * 详情页正文为海报图、结构化字段（时间/场馆/指挥/曲目）有限，**因此本层只做
      「官方排期发现 + 日期核验」，不把仅有标题+日期的记录强行转成 Event**。
    * 产出 = DiscoveryInput（存 P6 DiscoveryIntegrationStore 的 discovery 层），
      供上流核验 HZPH-1 公众号海报场次的官方日期；**不写 M4、不产推荐 Event**。

冻结边界：本模块不改 Core/Event V1.1/classify/validate/sqlite_store；只解析官网
HTML 并产出发现层输入。
"""

from __future__ import annotations

import re
import urllib.request
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, List, Optional, Tuple

from chordins_core.sources.registry import (  # noqa: E402
    DiscoveryRecord,
    KIND_CONCRETE_STOP,
)
from chordins_core.pipeline.build_event import build_event, RawCandidate  # noqa: E402

# 杭州爱乐官网 discovery 源标识（registry.source）
HPO_SOURCE = "hpo"
HPO_CITY = "杭州"

# 官网乐季演出页（稳定入口，不写死乐季 detailId）
PLAN_URL = "http://www.hzpo.org/plan.html"

# 分页链接形态（相对 URL）：/plan/p-{offset}-{size}.html （旧形态带 detailId 前缀）
_PAGE_RE = re.compile(r"/plan/(?:[0-9]+-)?p?-?([0-9]+)-([0-9]+)\.html")

# data-time div： <div data-time="YYYY-MM-DD">标题</div>
_DATA_TIME_RE = re.compile(r'data-time="([0-9]{4}-[0-9]{2}-[0-9]{2})">([^<]+)</div>')


class HPOError(RuntimeError):
    pass


@dataclass
class SeasonEvent:
    """乐季页上的一场（标题 + 完整日期，字段缺失如实保留）。"""
    title: str
    full_date: str                 # YYYY-MM-DD（官网直接给出，完整绝对日期）
    season_label: str = ""         # 页面可见乐季标签（如 "2026-2027音乐季"）
    source_url: str = PLAN_URL
    detail_url: Optional[str] = None   # 详情页（正文为海报图，结构化字段有限）
    start_time: Optional[str] = None   # 本层不推断；缺失为 None
    venue: Optional[str] = None
    conductor: Optional[str] = None
    program: Optional[str] = None

    def discovery_identity(self) -> str:
        """P6 稳定键用：source= hpo，identity 用 标题+日期 规范化。"""
        t = re.sub(r"\s+", " ", self.title or "").strip()
        return f"{self.full_date}|{t}"

    def stable_key(self) -> Tuple[str, str, str, str]:
        return ("hpo", self.discovery_identity(), "concrete_stop", "杭州")


def parse_plan_page(html: str, base_url: str = PLAN_URL,
                    season_label: str = "") -> List[SeasonEvent]:
    """解析乐季页一份 HTML：提取所有 data-time 场次。

    ``base_url`` 用于把相对分页/详情链接转绝对。页内可能含重复 DOM（桌面/移动），
    按 ``(full_date, title)`` 去重。
    """
    out: List[SeasonEvent] = []
    seen = set()
    for m in _DATA_TIME_RE.finditer(html):
        d, title = m.group(1), m.group(2).strip()
        key = (d, title)
        if key in seen:
            continue
        seen.add(key)
        ev = SeasonEvent(title=title, full_date=d, season_label=season_label,
                         source_url=base_url)
        out.append(ev)
    out.sort(key=lambda e: (e.full_date, e.title))
    return out


def find_pagination(html: str, base_url: str = PLAN_URL) -> List[str]:
    """返回本页暴露的分页 URL（绝对）。用于乐季场次超出一页时继续抓取。"""
    urls = []
    for off, size in _PAGE_RE.findall(html):
        # 页内既有 /plan/p-0-6.html 也有详情 detail id；只取 plan 分页
        pass
    # 更稳：直接抓 /plan/ 开头的分页锚
    seen = set()
    for m in re.finditer(r'href="(/plan/[^"]+\.html)"', html):
        href = m.group(1)
        if "plan.html" in href or "p-" not in href:
            continue
        absurl = href if href.startswith("http") else base_url.rsplit("/plan", 1)[0] + href
        if absurl not in seen:
            seen.add(absurl)
            urls.append(absurl)
    return urls


def _is_season_plan(html: str) -> bool:
    return "data-time=" in html or "乐季演出" in html


def discover(fetcher: Optional[Callable[[str], bytes]] = None,
             page_limit: int = 8, season_label: str = "") -> List[SeasonEvent]:
    """抓取官网乐季演唱会（plan.html 起，沿分页），返回全部去重场次。

    fetcher: 返回 bytes 的抓取函数（默认 urllib 带 UA）。page_limit 防御分页死循环。
    """
    fetch = fetcher or _default_fetcher
    events: List[SeasonEvent] = []
    queue = [PLAN_URL]
    visited: set = set()
    while queue and len(visited) < page_limit:
        url = queue.pop(0)
        if url in visited:
            continue
        visited.add(url)
        try:
            raw = fetch(url)
        except Exception as exc:
            raise HPOError(f"fetch {url} failed: {exc}") from exc
        html = raw.decode("utf-8", errors="replace")
        if not _is_season_plan(html):
            continue
        events.extend(parse_plan_page(html, base_url=url, season_label=season_label))
        for pg in find_pagination(html, base_url=url):
            if pg not in visited and pg not in queue:
                queue.append(pg)
    # 全局去重
    seen, dedup = set(), []
    for e in events:
        k = (e.full_date, e.title)
        if k in seen:
            continue
        seen.add(k)
        dedup.append(e)
    return dedup


def _default_fetcher(url: str) -> bytes:
    """带 UA 的默认抓取；官网裸请求会被 403 拒，必须带 UA。"""
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                      "Accept": "text/html,application/xhtml+xml"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read()


def map_hpo_stop(ev: SeasonEvent) -> DiscoveryRecord:
    """SeasonEvent → P5 concrete_stop DiscoveryRecord。

    concrete_stop（而非 project）：这是乐季页上的**具体场次**，官网给出「标题 + 完整
    绝对日期」，属于已发现的具体演出场次 -> P6 分类为 CONCRETE_EVENT（仅记录握手，
    **不写 Event / 不产推荐**）。identity 用 ``full_date|title``（稳定，跨乐季去重）。
    """
    return DiscoveryRecord(
        source=HPO_SOURCE,
        kind=KIND_CONCRETE_STOP,
        city=HPO_CITY,
        date_range=ev.full_date,          # 官网直接给出的完整绝对日期
        source_url=ev.source_url,
        discovery_identity=ev.discovery_identity(),
        version="1")


def build_event_for(ev: SeasonEvent, today=None) -> "Event":
    """Map one HPO ``SeasonEvent`` -> a Chordins M4 ``Event`` via the FROZEN chain.

    ``SeasonEvent`` carries the official plan-page ``data-time`` surface: **title +
    full absolute date**. ``start_time`` / ``venue`` / ``conductor`` / ``program``
    default to ``None`` and are **never invented here** — they may only be set by an
    upstream caller that has named, CONFIRMED evidence (see ``SeasonEvent.start_time`` /
    ``.venue`` and the ``--verify-json`` runner path in ``run_hpo.py``).

    Consequence when ``start_time`` / ``venue`` are still ``None`` (honest, not
    papered over):
      * ``build_event`` -> ``validate`` sets ``data_status = NEEDS_CHECK`` because
        ``start_time`` and ``venue`` are absent from ``REQUIRED_FOR_VERIFIED``.
      * Therefore such HPO events are **NOT VERIFIED** -> ``recommend.is_recommendable``
        (``VERIFIED AND CLASSICAL``) is ``False`` -> they never enter M4
        recommendations / M4-S3 INCLUDED. music_scope may still be CLASSICAL for
        genuine repertoire titles, but that alone does not make them recommendable.
      * This is the truthful, evidence-bound state for any stop whose start_time /
        venue have not been confirmed by a NEW authoritative source.

    ``start_time`` flows into the FROZEN chain via ``raw_date_text`` (``"YYYY-MM-DD
    HH:MM"``, parsed by the existing ``_parse_cn_date_text`` + ``normalize.normalize_time``);
    ``venue`` flows via ``raw_venue_text`` (``split_venue``). Frozen Core / Event V1.1 /
    validate / classify are NOT modified — this adapter only supplies the fields a real
    source provides.

    Adapter-local venue cleanliness: ``split_venue`` may split a confirmed venue like
    "杭州大剧院·音乐厅" into base＋hall ("杭州大剧院·" + "音乐厅") and leave a dangling
    separator on the base. We strip any trailing separator from the built venue here so
    the Event carries ``venue="杭州大剧院"`` + ``venue_hall="音乐厅"`` (no info loss, no
    trailing punctuation). This is HPO-source-scoped and does NOT touch shared
    ``normalize.split_venue`` / Frozen Core / other sources' venue parsing.
    """
    raw_date = ev.full_date
    if ev.start_time:                      # only when a caller supplied confirmed time
        raw_date = f"{ev.full_date} {ev.start_time}"
    candidate = RawCandidate(
        source=HPO_SOURCE,
        source_url=ev.source_url,
        raw_title=ev.title,
        raw_date_text=raw_date,            # "YYYY-MM-DD [HH:MM]" (official + confirmed)
        raw_venue_text=ev.venue,           # None -> venue stays absent
        raw_performer_text=None,
        raw_program_text=ev.program or ev.title,
        raw_price_text=None,
        raw_ticket_status=None,           # no on-sale declaration -> UNKNOWN
        raw_page_content="",
    )
    event = build_event(candidate, city=HPO_CITY, year_hint=int(ev.full_date[:4])
                        if ev.full_date and ev.full_date[:4].isdigit() else None)
    if event.venue:
        event.venue = _strip_trailing_separator(event.venue)
    return event


_SEPARATORS = ("·", "・", "-", "—", "/", "：", ":")


def _strip_trailing_separator(venue: str) -> str:
    """Remove a trailing separator from a venue base (HPO-adapter scope only).

    Leaves the venue unchanged unless it ends in a separator; ``venue_hall`` is
    preserved by ``split_venue`` upstream, so no information is lost.
    """
    stripped = venue
    while stripped and stripped[-1] in _SEPARATORS:
        stripped = stripped[:-1]
    return stripped if stripped else venue


def build_all(fetcher: Optional[Callable[[str], bytes]] = None,
              page_limit: int = 8, season_label: str = "",
              today=None) -> List["Event"]:
    """End-to-end (offline fixtures OR --real): plan pages -> de-dup SeasonEvents
    -> M4 ``Event`` objects (frozen chain). ``start_time``/``venue`` stay absent;
    events land ``NEEDS_CHECK``, never VERIFIED/recommendable. No past-date gating
    here (lives in the runner, mirroring run_zjso)."""
    events = discover(fetcher=fetcher, page_limit=page_limit,
                      season_label=season_label)
    return [build_event_for(e, today=today) for e in events]


def verify_hzph1(events: List[SeasonEvent]) -> List[dict]:
    """为 HZPH-1 已发现的演出提供官网日期核验。

    返回结构化核验项：key/title/官网日期/状态。官网字段完整者为 VERIFIED，
    官网未出现者保留 NEEDS_REVIEW（不推断、不补全）。
    """
    # HZPH-1 中曾出现、但官网可能缺失的演出标题关键词
    result = []
    lookup = {e.title: e.full_date for e in events}
    for label in ["罗马之光", "雷斯皮基", "莱茵的黄金", "周天", "叶小纲", "马勒",
                  "余隆", "俄罗斯之夜", "金笛之夜", "未来之星"]:
        hits = [t for t in lookup if label in t]
        if hits:
            t = hits[0]
            result.append({"hzph1_key": label, "official_title": t,
                           "official_date": lookup[t], "status": "VERIFIED"})
        else:
            result.append({"hzph1_key": label, "official_title": None,
                           "official_date": None,
                           "status": "NEEDS_REVIEW_OR_NOT_IN_PLAN"})
    return result
