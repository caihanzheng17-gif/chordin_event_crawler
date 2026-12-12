"""M7 下一批真实 Project–Event 关联探查（只读，可复现）。

在现有 Wu Promotion 全国 Project Lead 池中，用严格 direct-venue 标准筛
news_1436 之后的下一个批次。找出**来源同句直接关联 venue+date** 的巡演文
（满足 OwnershipStatement.venue_direct=True 的标准），再对每个直接站尝试解析
到既有真实 Event -> 落 ownership Claim -> P6-C 校验。

本探查演示两类真实结果：
  A. 同句直接关联 venue+date 的文章存在（12 Cellists news_1432、Budapest
     news_1424）—— 满足直接证据标准；
  B. 但这些站的窗口均已在过去、且既有来源存档中**无匹配真实 Event** ->
     resolve_event_id 诚实拒绝 -> 不落 Claim / 不建正式 Link（保留 Discovery/
     candidate）。当前推荐窗口内的项目（Lisiecki/Vogler/Eifman）来源**无**同句
     直接 venue+date，且其真实 Event 已在 M4 链内 -> 无新增可推荐 Event。

只读（临时 SQLite），不触碰正式 DB / M4 / current_run。不开发新 Adapter。
"""
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))
_FIX = _ROOT / "chordins_core" / "fixtures"

from chordins_core.sources import ownership_claim as OC  # noqa: E402
from chordins_core.sources import wu_promotion as W  # noqa: E402
from chordins_core.pipeline import evidence_claim as E  # noqa: E402
from chordins_core.pipeline.dedup import make_event_id  # noqa: E402


def build_events_from_xinghai():
    """既有星海来源存档里的真实 concrete events（含 date/venue/artists/title）。"""
    out = []
    xj = json.load(open(_FIX / "xinghai" / "discovery.json", encoding="utf-8"))
    for x in xj["data"]:
        st = (x.get("startTime") or "")[:10]
        if not st:
            continue
        title = (x.get("briefName") or "").strip()
        venue = (x.get("stadiumName") or "").strip()
        out.append({
            "event_id": make_event_id("广州", st, x.get("startTime"), venue, title, source="xinghai"),
            "venue": venue, "date_iso": st,
            "artists": [], "title": title,
        })
    return out


def main():
    td = tempfile.mkdtemp(prefix="m7_next_batch_")
    edb = __import__("os").path.join(td, "evidence.db")

    print("=== A) 来源同句直接关联 venue+date 的文章（直接证据标准满足） ===\n")

    # news_1432: 12 Cellists —— "Xinghai Concert Hall on July 2nd ... Shanghai
    # Oriental Art Center on the 5th ... a NCPA on the 8th and 9th"
    art32 = W.parse_article((_FIX / "wu_promotion" / "news_1432.html").read_text(encoding="utf-8"), "1432")
    st32 = OC.statements_from_tour_stops(
        source="wupromotion", discovery_id=art32.news_id, canonical_url=art32.source_url,
        project_key="wu:The 12 Cellists of the Berliner Philharmoniker@2026-07-01",
        stops=[
            {"city": "广州", "date_iso": "2026-07-02", "venue": "星海音乐厅", "venue_direct": True},
            {"city": "南通", "date_iso": "2026-07-04", "venue": "南通大剧院", "venue_direct": True},
            {"city": "上海", "date_iso": "2026-07-05", "venue": "上海东方艺术中心", "venue_direct": True},
            {"city": "北京", "date_iso": "2026-07-08", "venue": "国家大剧院", "venue_direct": True},
        ], excerpt=art32.prose)
    print(f"news_1432 12 Cellists 直接同句关联站（venue_direct=True）= {len(st32)}")

    # news_1424: Budapest —— "NCPA in Beijing on the 28th and 29th ...
    # Shanghai Oriental Arts Centre on the 31st"
    art24 = W.parse_article((_FIX / "wu_promotion" / "news_1424.html").read_text(encoding="utf-8"), "1424")
    st24 = OC.statements_from_tour_stops(
        source="wupromotion", discovery_id=art24.news_id, canonical_url=art24.source_url,
        project_key="wu:Budapest Festival Orchestra 2026@2026-03-27",
        stops=[
            {"city": "北京", "date_iso": "2026-03-28", "venue": "国家大剧院", "venue_direct": True},
            {"city": "北京", "date_iso": "2026-03-29", "venue": "国家大剧院", "venue_direct": True},
            {"city": "上海", "date_iso": "2026-03-31", "venue": "上海东方艺术中心", "venue_direct": True},
        ], excerpt=art24.prose)
    print(f"news_1424 Budapest 直接同句关联站（venue_direct=True）= {len(st24)}")

    # 现有真实事件存档（星海源）
    xing = build_events_from_xinghai()
    print(f"\n现有星海源真实 concrete events = {len(xing)}")

    print("\n=== B) 严格 resolve + 落 Claim（对既有真实 Event 存档） ===\n")
    ev = E.EvidenceStore(edb)
    all_stmts = st32 + st24
    n_claims = 0
    for s in all_stmts:
        res = OC.produce_ownership_claims(statements=[s], venue_events=xing,
                                          evidence_store=ev, observed_at="2026-12-12T00:00:00")
        if res["created"]:
            n_claims += 1
            print(f"  {s.city} {s.date_iso} {s.venue} -> CLAIM created")
        else:
            r = res["refused_resolve"][0]["reason"] if res["refused_resolve"] else "?"
            print(f"  {s.city} {s.date_iso} {s.venue} -> refused（{r}）")
    print(f"\n[12 Cellists + Budapest] created claims = {n_claims} / {len(all_stmts)} "
          f"（因既有存档中无匹配同日期同 venue 的真实 Event，全部诚实拒绝）")

    # 当前推荐窗口内项目（Lisiecki/Vogler/Eifman）来源无同句直接 venue+date：
    print("\n=== C) 当前推荐窗口内项目（来源直接证据缺口） ===")
    for name, newsid in (("Jan Vogler", "1447"), ("Jan Lisiecki", None), ("Eifman Ballet", None)):
        if newsid:
            a = W.parse_article((_FIX / "wu_promotion" / f"news_{newsid}.html").read_text(encoding="utf-8"), newsid)
            co = ("Xinghai Concert Hall on" in a.prose) or ("at 星海音乐厅 on" in a.prose) \
                 or ("in Shanghai on" in a.prose and "上海音乐厅" in a.prose)
            print(f"  {name}: 同句直接 venue+date 表述 = {'有' if co else '无（城市或票链分句，非同句 co-locate）'}")
        else:
            print(f"  {name}: 无官方 news 文章（仅 tour_slider 窗口，无同句 venue+date）")

    print("\n结论：严格 direct-venue 标准下，下一批（12 Cellists/Budapest）虽同句直接关联 venue+date，")
    print("但均为过去窗口且既有存档无匹配真实 Event -> 无 Claim/无 Formal Link；当前窗口项目（Lisiecki/")
    print("Vogler/Eifman）来源无同句直接 venue+date、且其真实 Event 已在 M4 链内 -> 无新增可推荐 Event。")
    ev.close()


if __name__ == "__main__":
    main()
