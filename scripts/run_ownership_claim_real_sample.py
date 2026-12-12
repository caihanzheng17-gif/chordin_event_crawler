"""M7 真实样本验证：project_ownership Claim 生产 + P6-C 正式 Link。

真实来源：
  * Wu Promotion news_1436（直接叙事巡演站：18 天津 / 20 西安 / 22 上海 / 24 广州 / 26 深圳）。
  * 星海音乐厅真实 concrete event 21920（基里尔·格斯坦钢琴独奏会，星海音乐厅，2026-09-24）。
  * 深圳真实 event（星辰与诗篇，快照日期 09-21 vs 文章 09-26 漂移）—— 跨源 honest 拒绝示例。

本脚本只读（临时 SQLite），不触碰正式 DB / M4 / current_run / 指针。
"""
import json
import os
import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))
_FIX = _ROOT / "chordins_core" / "fixtures"

from chordins_core.sources import ownership_claim as OC
from chordins_core.sources import wu_promotion as W  # noqa: E402
from chordins_core.pipeline import evidence_claim as E  # noqa: E402
from chordins_core.pipeline import discovery_project_link as L  # noqa: E402
from chordins_core.sources import wu_project_lead as W2  # noqa: E402
from chordins_core.pipeline.dedup import make_event_id  # noqa: E402


def main():
    td = tempfile.mkdtemp(prefix="m7_own_real_")
    edb = os.path.join(td, "evidence.db")
    pdb = os.path.join(td, "proj.db")

    # ---- 1) 真实直接巡演站（news_1436） ----
    art = W.parse_article((_FIX / "wu_promotion" / "news_1436.html").read_text(encoding="utf-8"), "1436")
    home = (_FIX / "wu_promotion" / "tour_slider.html").read_text(encoding="utf-8")
    win = W.parse_homepage_windows(home)["Kirill Gerstein China Tour"]
    PROJECT = "wu:Kirill Gerstein@2026-09-16"

    stops = []
    for cand in W.extract_stop_events(art, win, cities=("上海", "广州", "深圳", "天津", "西安")):
        city = getattr(cand, "_wu_city", None)
        if not city:
            continue
        stops.append({"city": city, "date_iso": (cand.raw_date_text or "").split(" ")[0],
                      "venue": cand.raw_venue_text})
    stmts = OC.statements_from_tour_stops(source="wupromotion", discovery_id=art.news_id,
                                          canonical_url=art.source_url, project_key=PROJECT,
                                          stops=stops, excerpt=art.prose)
    print(f"[1] news_1436 直接点名巡演站 = {len(stmts)}")
    for s in stmts:
        print(f"      {s.city} {s.date_iso} venue={s.venue}")

    # ---- 2) 真实 venue concrete event（星海 21920 -> 真实 F-ID） ----
    xj = json.load(open(_FIX / "xinghai" / "discovery.json", encoding="utf-8"))
    x21920 = next(x for x in xj["data"] if x.get("id") == 21920)
    ev_date = x21920["startTime"][:10]
    start_time = x21920["startTime"]
    title = x21920["briefName"].strip()
    venue = x21920["stadiumName"].strip()
    evid = make_event_id("广州", ev_date, start_time, venue, title, source="xinghai")
    venue_events = [
        {"event_id": evid, "venue": venue, "date_iso": ev_date,
         "artists": ["基里尔·格斯坦", "Kirill Gerstein"], "title": title},
        # 深圳真实 event：快照日期 09-21 vs 文章 09-26 漂移 -> 应拒绝（日期不一致）
        {"event_id": "szyyt:100001012253485", "venue": "深圳音乐厅", "date_iso": "2026-09-21",
         "artists": ["基里尔·格斯坦", "Kirill Gerstein"],
         "title": "星辰与诗篇——基里尔•格斯坦演绎李斯特"},
    ]
    print(f"[2] 真实 venue event: id={evid} venue={venue} date={ev_date} title={title}")

    # ---- 3) 生产 ownership Claim（严格） ----
    ev = E.EvidenceStore(edb)
    res = OC.produce_ownership_claims(statements=stmts, venue_events=venue_events,
                                      evidence_store=ev, observed_at="2026-09-16T00:00:00")
    print(f"\n[3] produce_ownership_claims:")
    print(f"      created        = {len(res['created'])}")
    for c in res["created"]:
        print(f"        claim={c['claim_id']} event={c['event_id']} {c['city']} {c['date_iso']} "
              f"outcome={c['outcome']}")
    print(f"      refused_resolve = {len(res['refused_resolve'])}")
    for r in res["refused_resolve"]:
        print(f"        {r['city']} {r['date_iso']} -> {r['reason']}")

    # ---- 4) P6-C 消费有效 Claim -> CONFIRMED 正式 Link ----
    linker = L.ProjectEventLinker(pdb, edb)
    created = res["created"]
    if created:
        link_res = linker.link_event_to_project(evid, PROJECT, observed_at="2026-09-16T00:00:00")
        print(f"\n[4] P6-C link_event_to_project -> formal={link_res['formal']} "
              f"formal_count={link_res.get('formal_count') or linker.formal_count}")
        rows = linker.formal_for_event(evid)
        for r in rows:
            print(f"      project={r['project_key']} relation={r['relation']} ref={r['event_ref']}")
    else:
        print("\n[4] 无 created claim，无法演示 P6-C。")

    # ---- 幂等：重复运行 ----
    res2 = OC.produce_ownership_claims(statements=stmts, venue_events=venue_events,
                                       evidence_store=ev, observed_at="2026-09-17T00:00:00")
    print(f"\n[5] idempotent re-run: created={len(res2['created'])} total_claims={ev.count_claims()}")

    linker.close(); ev.close()


if __name__ == "__main__":
    main()
