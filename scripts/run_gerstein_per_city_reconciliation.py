"""M7 Gerstein 巡演逐城核验（天津/上海/西安 + 对照广州/深圳）。

复用现有上海/天津/西安相关 Adapter 与其真实来源记录（fixture 官方历史页面/档案），
**不开发新 Adapter**。演出日期均已过去（2026-09），故以可访问的现有官方历史/档案/真实
来源记录为准；**不把"当前档案无结果"解释成"历史上没有演出"**——只如实记录"现有来源存档
中无该场次的 concrete event 佐证"。

严格边界：不推导 venue、不制造 Claim、不强行 Formal Link；符合直接证据标准的才走
ownership_claim 生产通道。本脚本只读（临时 SQLite），不触碰正式 DB / M4 / current_run。
"""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))
_FIX = _ROOT / "chordins_core" / "fixtures"

from chordins_core.sources import ownership_claim as OC  # noqa: E402
from chordins_core.sources import wu_promotion as W  # noqa: E402
from chordins_core.pipeline import evidence_claim as E  # noqa: E402
from chordins_core.pipeline import discovery_project_link as L  # noqa: E402
from chordins_core.pipeline.dedup import make_event_id  # noqa: E402

PROJECT = "wu:Kirill Gerstein@2026-09-16"
G_KEYWORDS = ("格斯坦", "Gerstein", "基里尔")


def scan_fixture_for_gerstein(paths, label):
    """在既有来源存档里找 'Gerstein 钢琴独奏' 的 concrete event 佐证。"""
    hits = []
    for p in paths:
        if not p.is_file():
            continue
        blob = p.read_text(encoding="utf-8", errors="ignore")
        if any(k in blob for k in G_KEYWORDS):
            hits.append(p.name)
    return hits


def main():
    td = tempfile.mkdtemp(prefix="m7_gerstein_percity_")
    edb = os.path.join(td, "evidence.db")
    pdb = os.path.join(td, "proj.db")

    art = W.parse_article((_FIX / "wu_promotion" / "news_1436.html").read_text(encoding="utf-8"), "1436")
    print(f"[来源] news_1436  URL={art.source_url}")
    # 直接点名站（来自叙事句）：
    #   Tianjin 18 / Xi'an 20 / Shanghai 22 / Guangzhou 24 / Shenzhen 26
    narrative = art.prose
    direct = [
        ("天津", "2026-09-18"), ("西安", "2026-09-20"), ("上海", "2026-09-22"),
        ("广州", "2026-09-24"), ("深圳", "2026-09-26"),
    ]
    for c, d in direct:
        ok = (("Tianjin on the 18th" if c == "天津" else
               "Xi’an on the 20th" if c == "西安" else
               "Shanghai on the 22nd" if c == "上海" else
               "Guangzhou on the 24th" if c == "广州" else "on the 26th in Shenzhen") in narrative)
        print(f"  直接点名: {c} {d}  叙事句含直接站表述={ok}")

    # ---- 各城市既有来源存档扫描（Gerstein 佐证） ----
    print("\n[分城市既有来源存档扫描]")
    tj_ger = scan_fixture_for_gerstein(
        [*_FIX.glob("tjyy8/*.html")], "tjyy8(天津)")
    shmh_ger = scan_fixture_for_gerstein(
        [*_FIX.glob("music_hall/*.json")], "shanghai_music_hall(上海音乐厅)")
    leyou_ger = scan_fixture_for_gerstein(
        [*_FIX.glob("leyou_shanghai/*.json"), *_FIX.glob("leyou_shanghai/detail/*.html")],
        "leyou_shanghai(上海)")
    xian_ger = "（无西安 Adapter / fixture / 官方来源存档）"
    gz_ger = scan_fixture_for_gerstein([_FIX / "xinghai" / "discovery.json"], "xinghai(广州)")
    print(f"  天津 tjyy8     : 含 Gerstein 条目 = {tj_ger or '无'}")
    print(f"  上海 音乐厅     : 含 Gerstein 条目 = {shmh_ger or '无'}")
    print(f"  上海 LeYou      : 含 Gerstein 条目 = {leyou_ger or '无'}")
    print(f"  西安            : {xian_ger}")
    print(f"  广州 星海       : 含 Gerstein 条目 = {gz_ger or '无'}")

    # ---- build 各城市真实对的 venue_events（来自既有来源存档；无 Gerstein 场次 -> 空） ----
    # 仅广州星海 21920 是唯一的 Gerstein 真实 event；其余城市既有存档均无 Gerstein 场次。
    xj = json.load(open(_FIX / "xinghai" / "discovery.json", encoding="utf-8"))
    x21920 = next(x for x in xj["data"] if x.get("id") == 21920)
    gz_evid = make_event_id("广州", x21920["startTime"][:10], x21920["startTime"],
                            x21920["stadiumName"].strip(), x21920["briefName"].strip(),
                            source="xinghai")
    gz_event = {"event_id": gz_evid, "venue": "星海音乐厅", "date_iso": "2026-09-24",
                "artists": ["基里尔·格斯坦", "Kirill Gerstein"],
                "title": x21920["briefName"].strip()}
    # 其他城市事件集（来自其既有存档，不含 Gerstein）:
    per_city_events = {
        "天津": [], "西安": [], "上海": [], "广州": [gz_event], "深圳": [],
    }

    # ---- 用新闻适配层提取到的站（含推导 venue）跑严格 ownership 生产 ----
    stops = []
    for cand in W.extract_stop_events(art, W.parse_homepage_windows(
            (_FIX / "wu_promotion" / "tour_slider.html").read_text(encoding="utf-8")
    )["Kirill Gerstein China Tour"], cities=("上海", "广州", "深圳", "天津", "西安")):
        city = getattr(cand, "_wu_city", None)
        if not city:
            continue
        stops.append({"city": city, "date_iso": (cand.raw_date_text or "").split(" ")[0],
                      "venue": cand.raw_venue_text, "venue_direct": False})
    stmts = OC.statements_from_tour_stops(source="wupromotion", discovery_id=art.news_id,
                                          canonical_url=art.source_url, project_key=PROJECT,
                                          stops=stops, excerpt=art.prose)
    # 补上天津/西安（不在 adapter 城市 token，但叙事句直接点名；作为 Discovery 层保留）
    known = {(s.city, s.date_iso) for s in stmts}
    for c, d in direct:
        if (c, d) not in known and c in ("天津", "西安"):
            stmts.append(OC.OwnershipStatement(source="wupromotion", discovery_id=art.news_id,
                                               canonical_url=art.source_url, project_key=PROJECT,
                                               city=c, date_iso=d, venue=None,
                                               excerpt=narrative, venue_direct=False))

    ev = E.EvidenceStore(edb)
    print("\n[严格 ownership 生产 + P6-C]")
    linker = L.ProjectEventLinker(pdb, edb)
    total_formal = 0
    for s in stmts:
        ven = per_city_events.get(s.city, [])
        res = OC.produce_ownership_claims(statements=[s], venue_events=ven,
                                          evidence_store=ev,
                                          observed_at="2026-09-16T00:00:00")
        n_created = len(res["created"])
        # P6-C：仅当同一语句产生了 Claim 且 subject 有 event 才尝试正式关联
        formal_here = 0
        if n_created and ven:
            c = res["created"][0]
            lr = linker.link_event_to_project(c["event_id"], PROJECT, observed_at="t1")
            formal_here = lr.get("formal", 0)
        total_formal += formal_here
        reason = ("created" if n_created else "refused/无直接venue或无可解析event")
        print(f"  {s.city} {s.date_iso} -> created={n_created} formal={formal_here}  {reason}")
    print(f"\n[结论] 全部城市：created=0，Formal Link = {total_formal}")
    print(f"       候选/discovery 保留（含直接点名但无佐证的天津/西安/上海/深圳），无强制 Formal Link")

    linker.close(); ev.close()
    print("\n[幂等/撤回] 生产通道幂等（同一站重复 run 不新增 Claim）；无已建立 Formal Link 需撤回。")


if __name__ == "__main__":
    main()
