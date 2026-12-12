"""M7 真实样本验证：project_ownership Claim 生产 + P6-C 正式 Link（诚实口径）。

Owner Review 修正后的口径：
  * news_1436 直接陈述 广州 09-24 是 Gerstein China tour 一站（city+date 直接点名）；
    页面并给出 星海音乐厅 票链。
  * 但来源**并没有**把 星海音乐厅 与 "广州 24th" **同句直接关联** —— venue 是适配层
    把票链锚文本 星海音乐厅 经硬编码 venue->city 映射回填到 广州 站的**推导/补全值**。
  * 按既定语义（不以多字段组合推导作为归属依据 / venue 必须来源同句直接关联该站），
    news_1436 的 广州 站 **不得**据此落归属 Claim、不得据此建 CONFIRMED Link；
    保留为候选（city+date+artist 直接来自来源）。
  * 本脚本演示严格实现：news_1436 广州 -> 拒绝 / 无 Claim / 无正式 Link（保留候选）；
    并以一条"来源同句直接关联 venue"的对照句证明机制在直接证据下能正确落 Claim。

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

from chordins_core.sources import ownership_claim as OC  # noqa: E402
from chordins_core.sources import wu_promotion as W  # noqa: E402
from chordins_core.pipeline import evidence_claim as E  # noqa: E402
from chordins_core.pipeline import discovery_project_link as L  # noqa: E402
from chordins_core.sources import wu_project_lead as W2  # noqa: E402
from chordins_core.pipeline.dedup import make_event_id  # noqa: E402

PROJECT = "wu:Kirill Gerstein@2026-09-16"


def main():
    td = tempfile.mkdtemp(prefix="m7_own_real_")
    edb = os.path.join(td, "evidence.db")
    pdb = os.path.join(td, "proj.db")

    # ---- 1) news_1436 原始来源 ----
    art = W.parse_article((_FIX / "wu_promotion" / "news_1436.html").read_text(encoding="utf-8"), "1436")
    home = (_FIX / "wu_promotion" / "tour_slider.html").read_text(encoding="utf-8")
    win = W.parse_homepage_windows(home)["Kirill Gerstein China Tour"]
    print(f"[来源] news_1436  URL={art.source_url}")
    print(f"  叙事句：...Guangzhou on the 24th...（直接点名 city+date，未写 venue）")
    print(f"  票链：... 星海音乐厅 [https://wap.concerthall.com.cn/news/v?id=11825] ...")
    print(f"  -> 来源未把 星海音乐厅 与 广州 24th 同句直接关联（venue 为适配层推导值）")

    stops = []
    for cand in W.extract_stop_events(art, win, cities=("上海", "广州", "深圳", "天津", "西安")):
        city = getattr(cand, "_wu_city", None)
        if not city:
            continue
        stops.append({"city": city, "date_iso": (cand.raw_date_text or "").split(" ")[0],
                      "venue": cand.raw_venue_text, "venue_direct": False})  # 诚实：非同句直接
    stmts = OC.statements_from_tour_stops(source="wupromotion", discovery_id=art.news_id,
                                          canonical_url=art.source_url, project_key=PROJECT,
                                          stops=stops, excerpt=art.prose)
    print(f"\n[1] news_1436 直接点名站 = {len(stmts)}（venue 均为推导值，venue_direct=False）")
    for s in stmts:
        print(f"      {s.city} {s.date_iso} venue={s.venue} venue_direct={s.venue_direct}")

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
    ]
    print(f"\n[2] 真实 venue event: id={evid} venue={venue} date={ev_date} title={title}")

    # ---- 3) 生产 ownership Claim（严格）：news_1436 广州 推导 venue -> 拒绝 ----
    ev = E.EvidenceStore(edb)
    res = OC.produce_ownership_claims(statements=stmts, venue_events=venue_events,
                                      evidence_store=ev, observed_at="2026-09-16T00:00:00")
    print(f"\n[3] produce_ownership_claims(严格): created={len(res['created'])} "
          f"refused={len(res['refused_resolve'])} claims={ev.count_claims()}")
    for s in stmts:
        refused = any(r["city"] == s.city for r in res["refused_resolve"])
        print(f"      {s.city} {s.date_iso} -> {'REFUSED(推导venue,不落Claim)' if refused else 'created'}")
    print("      -> 广州站 venue 非来源同句直接关联，'无确证venue' -> 拒绝；无 Claim、无正式 Link。")

    # ---- 3b) 对照：来源同句直接关联 venue+date -> 机制正确落 Claim ----
    direct_gz = OC.OwnershipStatement(source="wupromotion", discovery_id=art.news_id,
                                      canonical_url=art.source_url, project_key=PROJECT,
                                      city="广州", date_iso="2026-09-24", venue="星海音乐厅",
                                      excerpt="Gerstein (基里尔·格斯坦) ... Guangzhou on the 24th at 星海音乐厅.",
                                      venue_direct=True)
    ev2 = E.EvidenceStore(edb)
    resd = OC.produce_ownership_claims(statements=[direct_gz], venue_events=venue_events,
                                       evidence_store=ev2, observed_at="2026-09-16T00:00:00")
    print(f"      [对照-同句直接] created={len(resd['created'])} "
          f"claim={resd['created'][0]['claim_id'][:16] if resd['created'] else '-'} "
          f"event={resd['created'][0]['event_id'] if resd['created'] else '-'}")

    # ---- 4) news_1436 Derived-venue 广州 Claim 状态下：P6-C 不得据此维持 CONFIRMED ----
    # 真实落位演示：即便历史曾据推导 venue 落过 Claim，一经认定不满足直接证据标准，
    # 按 P2 撤回 + P6-C 不据此建正式 Link；候选保留。
    _, vno, _ = ev.record_discovery("wupromotion", art.news_id, art.source_url,
                                    "Guangzhou on the 24th [derived venue 星海音乐厅]", "t0")
    legacy_cid = ev.add_claim("wupromotion", art.news_id, vno, "project_ownership",
                              evid, json.dumps(PROJECT), independence=E.INDEPENDENT,
                              first_seen="t0")[0]
    linker = L.ProjectEventLinker(pdb, edb)
    linker._p4.add_candidate(PROJECT, "广州", "同城+窗口+artist(候选)", event_ref=evid)
    ev.withdraw(legacy_cid,
                "venue not directly co-located by source (derived); ownership evidence insufficient",
                "2026-12-12T12:00:00")
    ok, reason, _ = linker._p4.ensure_formal(PROJECT, evid, legacy_cid, "t1")
    print(f"\n[4] 历史推导venue Claim 撤回后: is_withdrawn={ev.is_withdrawn(legacy_cid)} "
          f"ensure_formal_ok={ok} ({reason}) formal_links={len(linker.formal_for_event(evid))} "
          f"candidates={linker.candidate_count}")
    print("      -> 候选保留、历史 Claim 保留(撤回)、无 CONFIRMED 正式 Link。")

    linker.close(); ev.close(); ev2.close()


if __name__ == "__main__":
    main()
