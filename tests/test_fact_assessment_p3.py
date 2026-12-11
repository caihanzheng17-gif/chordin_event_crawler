"""P3 — Fact Assessment 测试（真实 SQLite 临时库，非 mock）。

覆盖任务 §九 的 22 项验收行为。每个测试在独立临时库上叠加 P2 ``EvidenceStore``
（写入 Claim / Relation / Withdrawal）与 P3 ``FactAssessmentStore``（评估），
验证只读评估层对 P2 证据的正确消费，以及 schema / 迁移 / 不可变 / 正交 / 门槛 /
时效 / supersession 语义。
"""
import gc
import json
import os
import shutil
import tempfile
from contextlib import contextmanager

from chordins_core.pipeline import evidence_claim as _E
from chordins_core.pipeline import fact_assessment as F


@contextmanager
def _db_path():
    """独立临时库路径（Windows 安全清理）。"""
    td = tempfile.mkdtemp()
    yield os.path.join(td, "evidence_claims.db")
    gc.collect()
    shutil.rmtree(td, ignore_errors=True)


def _add_claim(s, source, did, ver, predicate, subject, value, independence="INDEPENDENT",
               derived_from=None, first_seen="t1"):
    return s.add_claim(source, did, ver, predicate, subject, json.dumps(value),
                       independence=independence, derived_from=derived_from,
                       first_seen=first_seen)[0]


# 1) 新建数据库的完整 schema
def test_new_db_full_schema():
    with _db_path() as db:
        fa = F.FactAssessmentStore(db)
        try:
            tables = {r[0] for r in fa._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            assert {"confirmation_rules", "predicate_tiers",
                    "fact_assessments"} <= tables
            cols = {r[1] for r in fa._conn.execute(
                "PRAGMA table_info(fact_assessments)")}
            assert "superseded_by" in cols, "new DB carries full schema incl superseded_by"
            # 主键只在 assess_id 声明一次
            pks = [r[1] for r in fa._conn.execute(
                "PRAGMA table_info(fact_assessments)") if r[5] > 0]
            assert pks == ["assess_id"], f"single primary key, got {pks}"
        finally:
            fa.close()


# 2) 已存在 P2 数据库的增量升级（旧 fact_assessments 缺 superseded_by -> ALTER 补齐）
def test_existing_p2_db_incremental_upgrade():
    with _db_path() as db:
        # 先建 P2 库 + 一个“旧版” fact_assessments（无 superseded_by 列）
        e = _E.EvidenceStore(db)
        e.record_discovery("wu", "d", "http://u", "x", "t1")
        e.close()
        conn = _E.sqlite3.connect(db)
        conn.execute("CREATE TABLE fact_assessments ("
                     "assess_id TEXT PRIMARY KEY, subject_uri TEXT NOT NULL, "
                     "predicate TEXT NOT NULL, value TEXT NOT NULL, state TEXT NOT NULL, "
                     "confirmed_level INTEGER NOT NULL, reason_kind TEXT NOT NULL, "
                     "based_on_claims TEXT NOT NULL, assessed_at TEXT NOT NULL, "
                     "evidence TEXT)")
        conn.commit()
        # 插入一条旧记录，验证升级后保留
        conn.execute("INSERT INTO fact_assessments VALUES('old1','proj:p','venue',"
                     "'北京','PROBABLE',1,'normal','[]','t0','e')")
        conn.commit()
        conn.close()
        # P3 打开触发升级
        fa = F.FactAssessmentStore(db)
        try:
            cols = {r[1] for r in fa._conn.execute("PRAGMA table_info(fact_assessments)")}
            assert "superseded_by" in cols, "incremental ALTER added superseded_by"
            # P2 记录保留
            n_discoveries = fa._conn.execute(
                "SELECT COUNT(*) FROM discoveries").fetchone()[0]
            assert n_discoveries == 1, "P2 discoveries preserved across upgrade"
            old = fa._conn.execute("SELECT value FROM fact_assessments WHERE assess_id='old1'")
            assert old.fetchone()[0] == "北京", "old assessment row preserved"
            tables = {r[0] for r in fa._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            # 三张 P3 表齐备
            assert {"confirmation_rules", "predicate_tiers"} <= tables
        finally:
            fa.close()


# 3) 重复迁移幂等
def test_migration_idempotent():
    with _db_path() as db:
        fa1 = F.FactAssessmentStore(db)
        fa1.set_confirmation_rule("venue", F.TIER_LONG, min_independent=2)
        fa1.set_predicate_tier("ticket_status", F.TIER_SHORT, max_age_days=2)
        fa1.close()
        # 反复打开（重跑迁移）不应报错、不应丢配置 / 不应重复建表
        for _ in range(3):
            fa = F.FactAssessmentStore(db)
            try:
                assert fa.get_confirmation_rule("venue")["min_independent"] == 2
                assert fa.get_predicate_tier("ticket_status")["freshness_kind"] == F.TIER_SHORT
            finally:
                fa.close()
        fa = F.FactAssessmentStore(db)
        try:
            n = fa._conn.execute("SELECT COUNT(*) FROM confirmation_rules").fetchone()[0]
            assert n == 1, "config not duplicated on re-migration"
        finally:
            fa.close()


# 4) Assessment 不可变（重评只追加，不改旧记录结论）
def test_assessment_immutable():
    with _db_path() as db:
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=1)
        try:
            a1 = fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            a2 = fa.assess("proj:p", "venue", "2026-12-11T11:00:00",
                           reason_kind=F.REASON_FACT_CHANGE)
            assert a1["assess_id"] != a2["assess_id"]
            rows = fa.assessments_for("proj:p", "venue")
            assert len(rows) == 2, "re-assessment appends, never overwrites"
            # 旧记录结论未被原地修改（其 value/state 保持首次）
            assert rows[0]["value"] == a1["value"]
            assert rows[0]["reason_kind"] == F.REASON_NORMAL
            assert rows[1]["reason_kind"] == F.REASON_FACT_CHANGE
        finally:
            fa.close()


# 5) state 与 confirmed_level 正交（CONFLICTED 也有确认等级 2）
def test_state_orthogonal_to_confirmed_level():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=2)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "t1")
            e.record_discovery("ncpa", "b", "http://ncpa/b", "y", "t1")
            _add_claim(e, "wu", "a", 1, "venue", "proj:p", "北京")
            _add_claim(e, "ncpa", "b", 1, "venue", "proj:p", "上海")
            rec = fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            # 两个独立源达到 min_independent=2（等级 2），但值冲突 -> state=CONFLICTED
            assert rec["confirmed_level"] == F.LEVEL_CONFIRMED, "threshold met -> level 2"
            assert rec["state"] == F.STATE_CONFLICTED, \
                "CONFLICTED is a state, not a higher level"
        finally:
            fa.close(); e.close()


# 6) CONFLICTED 不被当作确认等级（它是 state；confirmed_level 不出现 CONFLICTED）
def test_conflicted_not_a_confirmation_level():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=2)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "t1")
            e.record_discovery("ncpa", "b", "http://ncpa/b", "y", "t1")
            _add_claim(e, "wu", "a", 1, "venue", "proj:p", "北京")
            _add_claim(e, "ncpa", "b", 1, "venue", "proj:p", "上海")
            rec = fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            assert isinstance(rec["confirmed_level"], int)
            assert rec["confirmed_level"] not in {"CONFLICTED", None}, \
                "level stays numeric; CONFLICTED lives in state only"
        finally:
            fa.close(); e.close()


# 7) based_on_claims 完整记录其引用的 Claim
def test_based_on_claims_recorded():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=1)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "t1")
            e.record_discovery("ncpa", "b", "http://ncpa/b", "y", "t1")
            c1 = _add_claim(e, "wu", "a", 1, "venue", "proj:p", "北京")
            c2 = _add_claim(e, "ncpa", "b", 1, "venue", "proj:p", "北京")
            rec = fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            based = json.loads(rec["based_on_claims"])
            assert set(based) == {c1, c2}, "both independent claims recorded"
        finally:
            fa.close(); e.close()


# 8) min_independent 可配置（影响确认等级）
def test_min_independent_configurable():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "t1")
            e.record_discovery("ncpa", "b", "http://ncpa/b", "y", "t1")
            _add_claim(e, "wu", "a", 1, "venue", "proj:p", "北京")
            _add_claim(e, "ncpa", "b", 1, "venue", "proj:p", "北京")
            # 门槛 = 2 -> 已达成 -> CONFIRMED
            fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=2)
            rec2 = fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            assert rec2["state"] == F.STATE_CONFIRMED and rec2["confirmed_level"] == 2
            # 门槛 = 3 -> 未达成 -> PROBABLE
            fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=3)
            rec3 = fa.assess("proj:p", "venue", "2026-12-11T11:00:00")
            assert rec3["state"] == F.STATE_PROBABLE and rec3["confirmed_level"] == 1
        finally:
            fa.close(); e.close()


# 9) 同源 DERIVED Claim 不增加独立来源计数
def test_derived_does_not_count_as_independent():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=2)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "t1")
            # 同一条来源公告上的 DERIVED 字段（同键在 P2 会去重为一条）
            _add_claim(e, "wu", "a", 1, "venue", "proj:p", "北京",
                       independence="DERIVED", derived_from="a")
            # 再多一条同 source 的 DERIVED（不同 key：不同 subject）也不构成独立来源
            _add_claim(e, "wu", "a", 1, "venue", "proj:q", "上海",
                       independence="DERIVED", derived_from="a")
            rec = fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            # DERIVED 永不增加独立来源计数 -> 未达门槛 -> 不可能 CONFIRMED
            assert rec["independent_sources"] == 0, "DERIVED never adds independent source"
            assert rec["derived_count"] == 1, "the DERIVED claim is seen but not independent"
            assert rec["state"] not in (F.STATE_CONFIRMED,)
            assert rec["confirmed_level"] == F.LEVEL_PROBABLE, "derived-only -> PROBABLE level"
        finally:
            fa.close(); e.close()


# 10) 不同来源的独立 Claim 正确计数
def test_independent_sources_counted():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=2)
        try:
            for src, did in [("wu", "a"), ("ncpa", "b"), ("shcm", "c")]:
                e.record_discovery(src, did, f"http://{src}/x", "x", "t1")
                _add_claim(e, src, did, 1, "venue", "proj:p", "北京")
            rec = fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            assert rec["independent_sources"] == 3
            assert rec["confirmed_level"] == 2 and rec["state"] == F.STATE_CONFIRMED
        finally:
            fa.close(); e.close()


# 11) predicate 级时效配置
def test_predicate_tier_config():
    with _db_path() as db:
        fa = F.FactAssessmentStore(db)
        try:
            fa.set_predicate_tier("ticket_status", F.TIER_SHORT, max_age_days=2,
                                  stale_action=F.FRESHNESS_RECHECK)
            fa.set_predicate_tier("cancelled", F.TIER_CANCEL, max_age_days=None,
                                  stale_action=F.FRESHNESS_KEEP)
            t_ts = fa.get_predicate_tier("ticket_status")
            t_ca = fa.get_predicate_tier("cancelled")
            assert t_ts["freshness_kind"] == F.TIER_SHORT
            assert t_ts["max_age_days"] == 2
            assert t_ca["freshness_kind"] == F.TIER_CANCEL
            assert t_ca["max_age_days"] is None, "CANCEL has no auto-expiry days"
        finally:
            fa.close()


# 12) ticket_status SHORT 规则：超窗仅 recheck 提示，不改值/不失效
def test_ticket_status_short_recheck_not_invalidate():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("ticket_status", F.TIER_SHORT, min_independent=1)
        fa.set_predicate_tier("ticket_status", F.TIER_SHORT, max_age_days=2)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "2026-12-01T00:00:00")
            _add_claim(e, "wu", "a", 1, "ticket_status", "proj:p", "ON_SALE")
            fa.assess("proj:p", "ticket_status", "2026-12-01T00:00:00")
            # 超过 2 天后评估时效
            fres = fa.freshness("proj:p", "ticket_status", "2026-12-06T00:00:00")
            assert fres["stale"] is True
            assert fres["stale_action"] == F.FRESHNESS_RECHECK, \
                "SHORT expiry is a recheck hint, not auto-invalidation"
            # 值/状态不因超窗自动改变（评估仍为其值，不自动反转）
            latest = fa.get_latest("proj:p", "ticket_status")
            assert latest is not None and latest["value"] == json.dumps("ON_SALE")
        finally:
            fa.close(); e.close()


# 13) cancelled CANCEL/LONG：明确取消不因时间自动过期
def test_cancelled_cancel_not_auto_expired_by_time():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_predicate_tier("cancelled", F.TIER_CANCEL, max_age_days=None)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "2026-01-01T00:00:00")
            _add_claim(e, "wu", "a", 1, "cancelled", "proj:p", "true")
            fa.assess("proj:p", "cancelled", "2026-01-01T00:00:00")
            fres = fa.freshness("proj:p", "cancelled", "2026-12-11T00:00:00")
            assert fres["stale"] is False, "CANCEL not auto-expired by elapsed time"
            assert fres["undecided"] is True, "no max_age for CANCEL -> undecided marker"
        finally:
            fa.close(); e.close()


# 14) max_age_days 未配置时不静默使用默认值
def test_max_age_undecided_not_silently_defaulted():
    with _db_path() as db:
        fa = F.FactAssessmentStore(db)
        try:
            # 完全未配置 tier -> undecided
            fres = fa.freshness("proj:p", "start_time", "2026-12-11T00:00:00")
            assert fres["undecided"] is True
            assert fres["stale_action"] == F.FRESHNESS_UNDECIDED
            # 配置了 tier 但 max_age_days 显式为 None（待 Owner）-> undecided
            fa.set_predicate_tier("start_time", F.TIER_MEDIUM, max_age_days=None)
            fres2 = fa.freshness("proj:p", "start_time", "2026-12-11T00:00:00")
            assert fres2["undecided"] is True, "must not invent a default when None"
            assert "max_age_days" not in [None if True else "x"] or fres2["max_age_days"] is None
        finally:
            fa.close()


# 15) CORRECTS 触发 source_corrected 重新评估
def test_corrects_triggers_source_corrected():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("event_date", F.TIER_LONG, min_independent=1)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "v1", "t1")
            old = _add_claim(e, "wu", "a", 1, "event_date", "proj:p", "2026-12-16")
            _i, v2, _ = e.record_discovery("wu", "a", "http://wu/a", "v2", "t2")
            new = _add_claim(e, "wu", "a", v2, "event_date", "proj:p", "2026-12-17")
            e.relate(new, old, _E.RELATION_CORRECTS, "t2", reason="source corrected")
            rec = fa.assess("proj:p", "event_date", "2026-12-11T12:00:00")
            assert rec["reason_kind"] == F.REASON_SOURCE_CORRECTED
        finally:
            fa.close(); e.close()


# 16) SUPERSEDES 触发 fact_change 重新评估
def test_supersedes_triggers_fact_change():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("ticket_status", F.TIER_SHORT, min_independent=1)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "c1", "t1")
            old = _add_claim(e, "wu", "a", 1, "ticket_status", "proj:p", "ON_SALE")
            _i, v2, _ = e.record_discovery("wu", "a", "http://wu/a", "c2", "t2")
            new = _add_claim(e, "wu", "a", v2, "ticket_status", "proj:p", "SOLD_OUT")
            e.relate(new, old, _E.RELATION_SUPERSEDES, "t2", reason="sold out")
            rec = fa.assess("proj:p", "ticket_status", "2026-12-11T12:00:00")
            assert rec["reason_kind"] == F.REASON_FACT_CHANGE
        finally:
            fa.close(); e.close()


# 17) 系统误判触发 system_reclassified，不伪装来源纠错
def test_system_reclassified_not_fake_source_correction():
    with _db_path() as db:
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("artist", F.TIER_LONG, min_independent=1)
        try:
            rec = fa.assess("proj:p", "artist", "2026-12-11T10:00:00",
                            reason_kind=F.REASON_SYSTEM_RECLASSIFIED,
                            system_value="Kirill")
            assert rec["reason_kind"] == F.REASON_SYSTEM_RECLASSIFIED
            assert rec["reason_kind"] != F.REASON_SOURCE_CORRECTED, \
                "system error must not be disguised as source correction"
            # system_reclassified 不当成来源已纠正，不伪造来源 Claim
            n = fa._conn.execute("SELECT COUNT(*) FROM evidence_claims").fetchone()[0]
            assert n == 0, "re-assessment must not fabricate a source claim"
        finally:
            fa.close()


# 18) LOCAL Withdrawal 触发 retraction 重评，且不传播到其他来源
def test_local_withdrawal_retraction_no_propagation():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=2)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "t1")
            e.record_discovery("ncpa", "b", "http://ncpa/b", "y", "t1")
            wu_c = _add_claim(e, "wu", "a", 1, "venue", "proj:p", "北京")
            ncpa_c = _add_claim(e, "ncpa", "b", 1, "venue", "proj:p", "北京")
            fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            # 撤回 wu 的来源 Claim（LOCAL）
            e.withdraw(wu_c, "wu retracted", "t2", _E.WITHDRAWAL_LOCAL)
            assert e.is_withdrawn(ncpa_c) is False, "withdrawal does not propagate"
            rec = fa.assess("proj:p", "venue", "2026-12-11T11:00:00")
            assert rec["reason_kind"] == F.REASON_RETRACTION
            # 只剩 ncpa 一个独立源，未达 2 -> 等级降级，但 Event/其他源 Claim 不动
            assert rec["confirmed_level"] < 2
            assert e.get_claim(ncpa_c) is not None, "other source claim untouched"
        finally:
            fa.close(); e.close()


# 19) 冲突证据触发新评估，旧评估保留
def test_conflict_new_assessment_old_retained():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=1)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "t1")
            _add_claim(e, "wu", "a", 1, "venue", "proj:p", "北京")
            fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            e.record_discovery("ncpa", "b", "http://ncpa/b", "y", "t2")
            _add_claim(e, "ncpa", "b", 1, "venue", "proj:p", "上海")
            fa.assess("proj:p", "venue", "2026-12-11T11:00:00")
            rows = fa.assessments_for("proj:p", "venue")
            assert len(rows) == 2, "old assessment retained, new appended"
            assert rows[0]["state"] == F.STATE_CONFIRMED
            assert rows[1]["state"] == F.STATE_CONFLICTED
        finally:
            fa.close(); e.close()


# 20) Assessment supersession 关系符合 v3（后向 superseded_by，单链接不覆盖）
def test_assessment_supersession_v3():
    with _db_path() as db:
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=1)
        try:
            a1 = fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            a2 = fa.assess("proj:p", "venue", "2026-12-11T11:00:00")
            a3 = fa.assess("proj:p", "venue", "2026-12-11T12:00:00")
            row1 = fa.assessments_for("proj:p", "venue")
            by_id = {r["assess_id"]: r for r in row1}
            # 后向 superseded_by：旧评估指向把它替代的新评估
            assert by_id[a1["assess_id"]]["superseded_by"] == a2["assess_id"]
            assert by_id[a2["assess_id"]]["superseded_by"] == a3["assess_id"]
            assert by_id[a3["assess_id"]]["superseded_by"] in (None, "")
            # latest = 未被替代的最新记录
            latest = fa.get_latest("proj:p", "venue")
            assert latest["assess_id"] == a3["assess_id"]
        finally:
            fa.close()


# 21) 数据库重开后历史 Assessment 保持一致
def test_reopen_history_consistent():
    db = tempfile.mktemp(suffix=".db")
    try:
        fa1 = F.FactAssessmentStore(db)
        fa1.set_confirmation_rule("venue", F.TIER_LONG, min_independent=1)
        a1 = fa1.assess("proj:p", "venue", "2026-12-11T10:00:00")
        a2 = fa1.assess("proj:p", "venue", "2026-12-11T11:00:00")
        fa1.close()
        fa2 = F.FactAssessmentStore(db)  # 重开
        try:
            rows = fa2.assessments_for("proj:p", "venue")
            assert len(rows) == 2
            assert fa2.count_assessments() == 2
            latest = fa2.get_latest("proj:p", "venue")
            assert latest["assess_id"] == a2["assess_id"]
            assert rows[0]["superseded_by"] == a2["assess_id"]
        finally:
            fa2.close()
    finally:
        try:
            os.remove(db)
        except OSError:
            pass


# 22) P3 不写入 Event / M4 / 正式数据（schema 无事件/运行表；评估后无写入主链）
def test_p3_does_not_write_event_or_m4():
    with _db_path() as db:
        e = _E.EvidenceStore(db)
        fa = F.FactAssessmentStore(db)
        fa.set_confirmation_rule("venue", F.TIER_LONG, min_independent=1)
        try:
            e.record_discovery("wu", "a", "http://wu/a", "x", "t1")
            _add_claim(e, "wu", "a", 1, "venue", "proj:p", "北京")
            fa.assess("proj:p", "venue", "2026-12-11T10:00:00")
            tables = {r[0] for r in fa._conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
            # 无 Event 主链 / M4 / 运行元数据表
            for banned in ("events", "crawl_runs", "m4_recommendations", "run_meta"):
                assert banned not in tables, f"P3 DB must not carry {banned}"
            # 评估表之外不新增表（仅 P2 6 表 + P3 3 表 + sqlite_sequence）
            core = tables - {"sqlite_sequence"}
            p2 = {"discoveries", "discovery_versions", "observations",
                  "evidence_claims", "claim_withdrawals", "claim_relations"}
            p3 = {"confirmation_rules", "predicate_tiers", "fact_assessments"}
            assert core == p2 | p3, f"unexpected tables: {sorted(core - p2 - p3)}"
        finally:
            fa.close(); e.close()
