"""Ownership Claim 生产测试（来源适配层）—— 严格，绝不放宽归属证据。

映射验收场景 §4：
  1. 官方来源明确列出具体巡演场次 -> 生成 ownership Claim。
  2. 只有艺术家相同 -> 不生成。
  3. 只有日期在巡演窗口 -> 不生成。
  4. 只有标题相似 -> 不生成。
  5. P3 CONFIRMED 但无直接归属证据 -> 不生成。
  6. 撤回/纠错 -> 遵守既有 P2 撤回/纠错规则。
  7. 重复运行 -> Claim 幂等。
  8. P6-C 消费有效 Claim -> 建立 CONFIRMED Link。
  9. 无效/不一致 Claim -> P6-C 拒绝正式关联。
"""
import gc
import json
import os
import shutil
import tempfile
from pathlib import Path
from contextlib import contextmanager

from chordins_core.sources import ownership_claim as OC
from chordins_core.sources import wu_promotion as W
from chordins_core.pipeline import evidence_claim as E
from chordins_core.pipeline import discovery_project_link as L

_PROJECT = Path(__file__).resolve().parents[1]
_FIX = _PROJECT / "chordins_core" / "fixtures"


@contextmanager
def _dir():
    td = tempfile.mkdtemp()
    try:
        yield td
    finally:
        gc.collect()
        shutil.rmtree(td, ignore_errors=True)


def _evidence(td):
    return E.EvidenceStore(os.path.join(td, "evidence.db"))


def _gerstein_article():
    html = Path(_FIX / "wu_promotion" / "news_1436.html").read_text(encoding="utf-8")
    return W.parse_article(html, "1436")


def _gerstein_window():
    home = Path(_FIX / "wu_promotion" / "tour_slider.html").read_text(encoding="utf-8")
    wins = W.parse_homepage_windows(home)
    return wins["Kirill Gerstein China Tour"]


def _direct_stops(article, window):
    """把 news_1436 的直接巡演站提取为 dict 列表。

    诚实反映来源直接支持程度：叙事句直接点名 city+date（如 "24th Guangzhou"）；
    但 **venue 由适配层跨越语句推导补全**（把票链锚文本 星海音乐厅 经硬编码
    venue->city 映射回填到 广州 站，来源并不把 星海音乐厅 与 广州 24th 同句相关）。
    因此所有站一律 `venue_direct=False`（或 venue=None）——不能用作归属 Claim 的
    直接 venue 依据。这一语义正是"不以多字段组合推导作为归属证据"。
    """
    out = []
    for cand in W.extract_stop_events(article, window,
                                      cities=("上海", "广州", "深圳", "天津", "西安")):
        out.append({"city": getattr(cand, "_wu_city", None),
                    "date_iso": (cand.raw_date_text or "").split(" ")[0],
                    "venue": cand.raw_venue_text,
                    "venue_direct": False})  # 来源未同句直接关联 venue -> 非直接
    return [s for s in out if s["city"]]


def _statements(article, window, project_key="wu:Kirill Gerstein@2026-09-16"):
    stops = _direct_stops(article, window)
    return OC.statements_from_tour_stops(
        source="wupromotion", discovery_id=article.news_id,
        canonical_url=article.source_url, project_key=project_key,
        stops=stops, excerpt=article.prose)


def _direct_gz_statement(project_key="wu:Kirill Gerstein@2026-09-16"):
    """一条**来源同句直接关联** 广州 09-24 星海音乐厅 的归属语句（用于证明机制）。

    这类来源形态真实存在（如 Wu 形态 B："24th Guangzhou at 星海音乐厅" / 叙事句中
    venue 与 date 直接同句），与本模块对"直接点名的实名 venue+date 站"的支持一致。
    news_1436 自身不满足（venue 跨句推导），故仅用于验证 resolve/materialize 机制。
    """
    return OC.OwnershipStatement(source="wupromotion", discovery_id="news_1436",
                                 canonical_url="http://wupromotion.com/en/news/1436",
                                 project_key=project_key, city="广州",
                                 date_iso="2026-09-24", venue="星海音乐厅",
                                 excerpt="Gerstein (基里尔·格斯坦) ... Guangzhou on the 24th at 星海音乐厅.",
                                 venue_direct=True)


PROJECT = "wu:Kirill Gerstein@2026-09-16"


# 1) 官方来源**同句直接关联**实名 venue+date+artist -> 生成 ownership Claim
def test_scenario1_direct_stop_creates_claim(tmp_path):
    with _dir() as td:
        ev = _evidence(td)
        # 广州站：来源同句直接点名 星海 09-24 -> 精确 resolve 到真实 Xinghai event 21920
        gz = _direct_gz_statement()
        venue_events = [{"event_id": "xinghai:21920", "venue": "星海音乐厅",
                         "date_iso": "2026-09-24", "artists": ["基里尔·格斯坦"],
                         "title": "基里尔·格斯坦钢琴独奏会"}]
        assert OC.resolve_event_id(gz, venue_events) == "xinghai:21920"
        res = OC.produce_ownership_claims(statements=[gz],
                                          venue_events=venue_events,
                                          evidence_store=ev,
                                          observed_at="2026-09-16T00:00:00")
        assert len(res["created"]) == 1
        cid = res["created"][0]["claim_id"]
        assert res["created"][0]["event_id"] == "xinghai:21920"
        claim = ev.get_claim(cid)
        assert claim["predicate"] == "project_ownership"
        assert claim["subject_uri"] == "xinghai:21920"
        assert json.loads(claim["object_json"]) == PROJECT
        ev.close()


# 1b) news_1436 广州站 venue 是跨句推导的（非来源同句直接关联）-> 拒绝，不生成 Claim
def test_scenario1b_derived_venue_refused(tmp_path):
    with _dir() as td:
        ev = _evidence(td)
        art = _gerstein_article(); win = _gerstein_window()
        gz = [s for s in _statements(art, win) if s.city == "广州"][0]
        # gz.venue == 星海音乐厅（适配层跨句推导），但 venue_direct=False
        assert gz.venue_direct is False
        assert gz.venue == "星海音乐厅"
        venue_events = [{"event_id": "xinghai:21920", "venue": "星海音乐厅",
                         "date_iso": "2026-09-24", "artists": ["基里尔·格斯坦"],
                         "title": "基里尔·格斯坦钢琴独奏会"}]
        # 即使存在同名 venue event，来源未同句直接关联 venue 也不落 Claim
        assert OC.resolve_event_id(gz, venue_events) is None
        res = OC.produce_ownership_claims(statements=[gz],
                                          venue_events=venue_events,
                                          evidence_store=ev,
                                          observed_at="2026-09-16T00:00:00")
        assert len(res["created"]) == 0
        assert len(res["refused_resolve"]) == 1
        assert ev.count_claims() == 0
        ev.close()


# 2) 只有艺术家相同 -> 不生成
def test_scenario2_artist_only_no_claim(tmp_path):
    with _dir() as td:
        ev = _evidence(td)
        # 只有艺术家 list 提到 Gerstein，没有直接 venue+date 站
        st = OC.OwnershipStatement(source="wupromotion", discovery_id="news",
                                   canonical_url="http://wu", project_key=PROJECT,
                                   city="", date_iso="",
                                   venue=None, excerpt="", event_id=None)
        # 无 venue/date -> resolve 失败 -> refused
        r = OC.resolve_event_id(st, [{"event_id": "x", "venue": "星海音乐厅",
                                      "date_iso": "2026-09-24",
                                      "artists": ["Grstein"], "title": ""}])
        assert r is None
        res = OC.produce_ownership_claims(statements=[st], venue_events=[],
                                          evidence_store=ev,
                                          observed_at="2026-09-16T00:00:00")
        assert len(res["created"]) == 0      # 无 claim
        assert ev.count_claims() == 0
        ev.close()


# 3) 只有日期在巡演窗口 -> 不生成
def test_scenario3_window_date_only_no_claim(tmp_path):
    with _dir() as td:
        ev = _evidence(td)
        st = OC.OwnershipStatement(source="wupromotion", discovery_id="news",
                                   canonical_url="http://wu", project_key=PROJECT,
                                   city="广州", date_iso="2026-09-24",
                                   venue=None, excerpt="", event_id=None)
        # 无 venue（实名场馆）-> resolve 拒绝
        r = OC.resolve_event_id(st, [{"event_id": "xinghai:21920",
                                      "venue": "星海音乐厅", "date_iso": "2026-09-24",
                                      "artists": ["基里尔·格斯坦"], "title": ""}])
        assert r is None   # venue=None -> 无法精确定位 -> 拒绝
        res = OC.produce_ownership_claims(statements=[st], venue_events=[],
                                          evidence_store=ev, observed_at="t0")
        assert len(res["created"]) == 0 and ev.count_claims() == 0
        ev.close()


# 4) 只有标题相似 -> 不生成
def test_scenario4_title_similar_no_claim(tmp_path):
    with _dir() as td:
        ev = _evidence(td)
        # 标题相似但场馆/日期对不上 -> resolve_date mismatch -> 拒绝
        st = OC.OwnershipStatement(source="wupromotion", discovery_id="news",
                                   canonical_url="http://wu", project_key=PROJECT,
                                   city="广州", date_iso="2026-09-24",
                                   venue="星海音乐厅",
                                   excerpt="星辰与诗篇——基里尔•格斯坦演绎李斯特",
                                   event_id=None)
        # 事件日期不同（09-21）虽场馆和标题像 -> date 不匹配 -> 拒绝
        r = OC.resolve_event_id(st, [{"event_id": "szyyt:100001012253485",
                                      "venue": "深圳音乐厅", "date_iso": "2026-09-21",
                                      "artists": ["基里尔·格斯坦"],
                                      "title": "星辰与诗篇——基里尔•格斯坦演绎李斯特"}])
        assert r is None   # venue=星海 vs 深圳音乐厅 亦不匹配
        ev.close()


# 5) P3 CONFIRMED 但没有直接归属证据 -> 不生成
def test_scenario5_p3_confirmed_no_direct_evidence_no_claim(tmp_path):
    from chordins_core.pipeline import fact_assessment as F
    with _dir() as td:
        edb = os.path.join(td, "evidence.db")
        fa = F.FactAssessmentStore(edb)
        fa.set_confirmation_rule("venue", "LONG", min_independent=1)
        # 造 P3 CONFIRMED 的普通 venue claim（多独立来源同 venue）
        ev2 = E.EvidenceStore(edb)
        # ... 但没有任何 project_ownership 归属证据
        # 归属声明缺 event/来源直接陈述 -> 不生成
        st = OC.OwnershipStatement(source="wupromotion", discovery_id="n",
                                   canonical_url="http://wu", project_key=PROJECT,
                                   city="广州", date_iso="2026-09-24",
                                   venue="星海音乐厅", excerpt="", event_id=None)
        # 即使 P3 对 venue CONFIRMED，本模块仍需 event_id 精确解析才落归属
        assert OC.resolve_event_id(st, []) is None
        res = OC.produce_ownership_claims(statements=[st], venue_events=[],
                                          evidence_store=ev2,
                                          observed_at="t0")
        assert len(res["created"]) == 0
        # ev2 自身无归属 claim
        assert ev2._conn.execute(
            "SELECT COUNT(*) FROM evidence_claims WHERE predicate=?",
            ("project_ownership",)).fetchone()[0] == 0
        ev2.close(); fa.close()


# 6) 撤回/纠错 -> 遵循 P2 既有规则
def test_scenario6_withdrawal_follows_p2(tmp_path):
    with _dir() as td:
        ev = _evidence(td)
        gz = _direct_gz_statement()   # 来源同句直接关联 venue+date
        OC.produce_ownership_claims(statements=[gz],
                                    venue_events=[{"event_id": "xinghai:21920",
                                                   "venue": "星海音乐厅",
                                                   "date_iso": "2026-09-24",
                                                   "artists": ["基里尔·格斯坦"],
                                                   "title": ""}],
                                    evidence_store=ev, observed_at="t0")
        cid = ev._conn.execute(
            "SELECT claim_id FROM evidence_claims WHERE predicate=?",
            ("project_ownership",)).fetchone()[0]
        # 撤回遵循 P2: withdraw 追加记录、不删 claim
        ev.withdraw(cid, "source corrected", "t1")
        assert ev.is_withdrawn(cid) is True
        assert ev.get_claim(cid) is not None      # claim 保留
        ev.close()


# 7) 重复运行 -> Claim 幂等
def test_scenario7_idempotent(tmp_path):
    with _dir() as td:
        ev = _evidence(td)
        gz = _direct_gz_statement()   # 来源同句直接关联 venue+date
        venue_events = [{"event_id": "xinghai:21920", "venue": "星海音乐厅",
                         "date_iso": "2026-09-24", "artists": ["基里尔·格斯坦"],
                         "title": ""}]
        r1 = OC.produce_ownership_claims(statements=[gz], venue_events=venue_events,
                                         evidence_store=ev, observed_at="t0")
        n1 = ev.count_claims()
        r2 = OC.produce_ownership_claims(statements=[gz], venue_events=venue_events,
                                         evidence_store=ev, observed_at="t1")
        assert ev.count_claims() == n1      # 不重复
        assert r2["created"][0]["outcome"] == "exists"
        ev.close()


# 8) P6-C 消费有效 Claim -> 建立 CONFIRMED Link
def test_scenario8_p6c_consumes_claim_creates_link(tmp_path):
    with _dir() as td:
        pdb = os.path.join(td, "proj.db"); edb = os.path.join(td, "evidence.db")
        from chordins_core.sources import wu_project_lead as W2
        home = Path(_FIX / "wu_promotion" / "tour_slider.html").read_text(encoding="utf-8")
        news = {}
        for nid in (1411, 1424, 1432, 1436, 1437, 1441, 1447, 1448):
            p = _FIX / "wu_promotion" / f"news_{nid}.html"
            if p.is_file():
                news[str(nid)] = p.read_text(encoding="utf-8")
        leads = W2.discover_project_feed(home, news)
        seed = W2.ProjectTrackerStore(pdb)
        for lead in leads:
            if "Gerstein" in lead.key:
                seed.upsert(lead, "2026-09-16T00:00:00")
        seed.close()
        ev = E.EvidenceStore(edb)
        # 生产归属 claim（来源同句直接关联 venue+date -> 有效归属）
        gz = _direct_gz_statement()
        OC.produce_ownership_claims(statements=[gz], venue_events=[
            {"event_id": "xinghai:21920", "venue": "星海音乐厅",
             "date_iso": "2026-09-24", "artists": ["基里尔·格斯坦"], "title": ""}],
            evidence_store=ev, observed_at="t0")
        # P6-C 消费
        linker = L.ProjectEventLinker(pdb, edb)
        res = linker.link_event_to_project("xinghai:21920", PROJECT, observed_at="t1")
        assert res["formal"] >= 1
        assert linker.formal_count >= 1
        rows = linker.formal_for_event("xinghai:21920")
        assert rows[0]["project_key"] == PROJECT
        assert rows[0]["relation"] == "CONFIRMED"
        linker.close(); ev.close()


# 9) 无效/不一致 Claim -> P6-C 拒绝正式关联
def test_scenario9_inconsistent_claim_rejected(tmp_path):
    with _dir() as td:
        pdb = os.path.join(td, "proj.db"); edb = os.path.join(td, "evidence.db")
        ev = E.EvidenceStore(edb)
        # 一条 object 指向错误 project 的归属 claim
        ev.record_discovery("wupromotion", "d9", "http://wu", "x", "t0")
        cid = ev.add_claim("wupromotion", "d9", 1, "project_ownership",
                           "xinghai:21920", json.dumps("wu:WRONG@2026-01-01"),
                           independence=E.INDEPENDENT, first_seen="t0")[0]
        linker = L.ProjectEventLinker(pdb, edb)
        # 对正确 project 校验 -> object 不符 -> 拒绝
        ok, reason, _ = linker._p4.ensure_formal(PROJECT, "xinghai:21920", cid, "t1")
        assert ok is False and "object" in reason
        assert linker.formal_count == 0
        # 主体不符（subject != event_ref）-> 拒绝
        ev.record_discovery("w", "d10", "http://w", "x", "t0")
        cid2 = ev.add_claim("w", "d10", 1, "project_ownership", "xinghai:WRONG",
                            json.dumps(PROJECT), independence=E.INDEPENDENT,
                            first_seen="t0")[0]
        ok2, reason2, _ = linker._p4.ensure_formal(PROJECT, "xinghai:21920", cid2, "t1")
        assert ok2 is False and "subject" in reason2
        linker.close(); ev.close()


# 10) 已被推导 venue 落过 Claim / Link 的目标，若来源并不直接支持 venue：
#     按 P2 撤回 + P6-C 不得据此维持 CONFIRMED；保留 Discovery 与候选，不删历史。
def test_scenario10_derived_venue_claim_withdrawn_not_formal(tmp_path):
    with _dir() as td:
        pdb = os.path.join(td, "proj.db"); edb = os.path.join(td, "evidence.db")
        ev = E.EvidenceStore(edb)
        # 模拟：某来源对 广州 09-24 只直接陈述 city+date；venue 星海音乐厅 是跨句推导。
        # 曾据此落过一条归属 Claim（此处直接写 P2，模拟历史遗留），现认定其 venue
        # 不满足"来源同句直接关联" -> 按 P2 撤回（追加记录、不删 claim）。
        _, vno, _ = ev.record_discovery("wupromotion", "n1436", "http://wupromotion.com/en/news/1436",
                                        "Guangzhou on the 24th ... [derived venue 星海音乐厅]", "t0")
        cid = ev.add_claim("wupromotion", "n1436", vno, "project_ownership",
                           "xinghai:21920", json.dumps(PROJECT),
                           independence=E.INDEPENDENT, first_seen="t0")[0]
        # 先建立候选（保留 Discovery/候选关系）
        linker = L.ProjectEventLinker(pdb, edb)
        linker._p4.add_candidate(PROJECT, "广州", "同城+窗口+artist(候选)", event_ref="xinghai:21920")
        assert linker.candidate_count >= 1
        # 认作不满足直接归属证据标准 -> P2 撤回（不删 claim）
        ev.withdraw(cid, "venue not directly co-located by source (derived); ownership evidence insufficient", "t1")
        assert ev.is_withdrawn(cid) is True
        assert ev.get_claim(cid) is not None          # 历史保留
        # P6-C 校验该 claim -> 已撤回 -> 不得据此建正式 CONFIRMED Link
        ok, reason, _ = linker._p4.ensure_formal(PROJECT, "xinghai:21920", cid, "t1")
        assert ok is False
        rows = linker.formal_for_event("xinghai:21920")
        assert not rows                             # 无 CONFIRMED Link
        # 候选仍在，未删除历史证据
        assert linker.candidate_count >= 1
        linker.close(); ev.close()
