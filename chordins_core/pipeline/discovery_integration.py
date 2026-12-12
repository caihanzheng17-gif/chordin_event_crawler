"""P6-A — Discovery Integration Orchestrator (轻量编排层)。

让真实来源 Adapter 的发现结果统一进入 P5 Discovery Registry（本阶段用持久化
Discovery Result 存储承载），并按业务类型分流：

  * **PROJECT_LEAD**：明确的巡演项目 / 某届音乐节 / 具体项目
      -> 登记 Discovery Result + 创建/更新 P1 ``ProjectLead``（不建 Event、不进推荐）。
  * **CONCRETE_EVENT**：已发现的具体演出场次
      -> 登记 Discovery Result + 记录"已交给现有 Event Pipeline"的握手标记
         （**不写 Event**；不绕过 Event V1.1 确认规则；正式 Event 写入仍由现有
         run 脚本完成，本层绝不改写）。
  * **GENERAL_INFORMATION**：艺术家动态 / 泛宣传 / 系列品牌介绍
      -> 仅保留发现记录，不建 Project、不建 Event。
  * **NEEDS_CLASSIFICATION**：无法可靠判断
      -> 保持待分类，不自动建 Project / Event，不猜测补全。

本层**只做流程协调**：不建立重复的事实存储层，不合并 P1/P2/P4/P5 数据库，
不 import / 不调用任何写 Event 的模块（``sqlite_store`` / ``audit_log`` /
``build_event`` / ``recommend`` / ``recommendation_filter`` / Frozen Core 的
``identity`` / ``dedup`` / ``quality_flags``），因此关闭或禁用本层时，现有
Event Pipeline 与 M4 完全不受影响。

持久化边界：本层使用**自己的 SQLite**；``DiscoveryRecord`` 的稳定键与常量
**复用** P5 ``chordins_core/sources/registry.py``（import，不改 P5 模块）。
幂等键只用**本地自然键**（``(source, discovery_identity, kind, city)`` + run 批次），
不依赖任何 SQLite 自增行号作为跨模块身份标识。
"""
from __future__ import annotations

import json
import os
import sqlite3
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from chordins_core.sources import registry as _P5  # 复用 P5 稳定键/常量（只读）

# ---------------------------------------------------------------------------
# 业务类型（区别于冻结的音乐 classify.py——那是 music_scope，不是业务类型）
# ---------------------------------------------------------------------------
CLASS_PROJECT_LEAD = "PROJECT_LEAD"
CLASS_CONCRETE_EVENT = "CONCRETE_EVENT"
CLASS_GENERAL_INFO = "GENERAL_INFORMATION"
CLASS_NEEDS_CLASSIFICATION = "NEEDS_CLASSIFICATION"
CLASSES = (CLASS_PROJECT_LEAD, CLASS_CONCRETE_EVENT,
           CLASS_GENERAL_INFO, CLASS_NEEDS_CLASSIFICATION)

# 处理状态机（P6-A §5.3）
ST_NOT_PROCESSED = "NOT_PROCESSED"   # 尚未处理
ST_PROCESSING = "PROCESSING"         # 处理中
ST_SUCCEEDED = "SUCCEEDED"           # 已成功
ST_RETRYABLE = "RETRYABLE"           # 待重试（失败但可重试）
ST_REJECTED = "REJECTED"             # 不符合业务准入条件
STATUSES = (ST_NOT_PROCESSED, ST_PROCESSING, ST_SUCCEEDED,
            ST_RETRYABLE, ST_REJECTED)


class DiscoveryInput:
    """编排层接收的真实发现结果（统一信封）。

    字段对齐 P5 ``DiscoveryRecord`` + 本层所需的 source/capability/批次身份与
    ``payload``（adapter 的实际发现对象，用于分发时交给下游）。
    `````````````````````````````````````````````````````````````````````````
    """

    def __init__(self, source: str, capability_id: str,
                 discovery_identity: str, kind: str, city: str,
                 date_range: str = "", source_url: str = "",
                 version: str = "1", payload: object = None,
                 time_range: Optional[Tuple[str, str]] = None):
        if kind not in _P5.DISCOVERY_KINDS:
            # 允许非 project/concrete_stop 的原始发现（如宣传条目），用占位 kind
            # 由分类器判定；但显式非法 kind 一律待分类。
            pass
        self.source = source
        self.capability_id = capability_id
        self.discovery_identity = discovery_identity or ""
        self.kind = kind
        self.city = city or ""
        self.date_range = date_range or ""
        self.source_url = source_url or ""
        self.version = version or "1"
        self.payload = payload
        # time_range: (window_start, window_end) —— 仅 project 类交付给 P1 使用
        self.time_range = tuple(time_range) if time_range else (None, None)

    def to_discovery_record(self) -> _P5.DiscoveryRecord:
        """构造 P5 ``DiscoveryRecord``（稳定键供持久化身份使用）。"""
        kind = self.kind if self.kind in _P5.DISCOVERY_KINDS else "project"
        return _P5.DiscoveryRecord(
            source=self.source, kind=kind, city=self.city,
            date_range=self.date_range, source_url=self.source_url,
            discovery_identity=self.discovery_identity, version=self.version)

    def stable_key(self) -> Tuple[str, str, str, str]:
        return (self.source, self.discovery_identity, self.kind, self.city)


# ---------------------------------------------------------------------------
# 业务分类（确定性、非猜测）
#
# 还原为真实信号（已用真实 wu fixture 验证）：
#   * project 且有真实活动窗口 或 有确认城市 stop  -> PROJECT_LEAD（符合 P1 准入）
#   * project 但"无窗口 且 无确认 stop"（纯宣传/开票/节目单发布）
#                                         -> GENERAL_INFORMATION
#   * concrete_stop                         -> CONCRETE_EVENT
#   * 无法可靠判定（缺 identity / 缺 kind / 缺 city 等）-> NEEDS_CLASSIFICATION
# 缺省/冲突一律保守回落到 NEEDS_CLASSIFICATION，绝不猜。
# ---------------------------------------------------------------------------
def classify_discovery(inp: DiscoveryInput) -> str:
    if not inp.discovery_identity:
        return CLASS_NEEDS_CLASSIFICATION
    if inp.kind == _P5.KIND_CONCRETE_STOP:
        return CLASS_CONCRETE_EVENT
    if inp.kind != _P5.KIND_PROJECT:
        # 非标准 kind：不能确认是项目还是场次 -> 待分类
        return CLASS_NEEDS_CLASSIFICATION

    # project 类：判定是否符合 P1 准入（真实活动窗口 或 已确认城市 stop）。
    ws, we = inp.time_range
    has_window = bool(ws) or bool(we)
    has_confirmed = _has_confirmed_stop(inp)
    if has_window or has_confirmed:
        return CLASS_PROJECT_LEAD
    # 无窗口且无确认 stop -> 泛宣传/开票/节目单发布
    return CLASS_GENERAL_INFO


def _has_confirmed_stop(inp: DiscoveryInput) -> bool:
    """从 payload（P1 ProjectLead）读取是否有已确认城市 stop。

    只读 payload 真实字段；无 payload 或非 ProjectLead 结构 -> False（不猜测）。
    """
    payload = inp.payload
    cm = getattr(payload, "city_maturity", None) or {}
    if not isinstance(cm, dict):
        return False
    return any(s == "STOP_CONFIRMED" for s in cm.values())


# ---------------------------------------------------------------------------
# 持久化：Discovery Result + 窗口证据 + 处理状态机（自有 SQLite）
# ---------------------------------------------------------------------------
_SCHEMA = """
CREATE TABLE IF NOT EXISTS discovery_results (
    discovery_key      TEXT NOT NULL,        -- 稳定键 json (source,identity,kind,city)
    source             TEXT NOT NULL,
    capability_id      TEXT NOT NULL,
    discovery_identity TEXT NOT NULL,
    kind               TEXT NOT NULL,
    city               TEXT NOT NULL,
    date_range         TEXT NOT NULL DEFAULT '',
    source_url         TEXT NOT NULL DEFAULT '',
    version            TEXT NOT NULL DEFAULT '1',
    window_start       TEXT,                 -- project 活动窗口（供 P1 重试重建）
    window_end         TEXT,
    payload_json       TEXT,                 -- 轻量回放缓存：仅编排器输入，非事实层
    first_seen         TEXT NOT NULL,
    last_seen          TEXT NOT NULL,
    PRIMARY KEY (discovery_key)
);

-- 跨轮真实观察窗口证据（同一窗重复不计数；不同窗可区分）
CREATE TABLE IF NOT EXISTS discovery_windows (
    discovery_key       TEXT NOT NULL,
    observation_window  TEXT NOT NULL,
    PRIMARY KEY (discovery_key, observation_window)
);

-- 处理状态机（幂等，按本地自然键；不依赖自增行号）
CREATE TABLE IF NOT EXISTS discovery_process (
    process_key       TEXT NOT NULL,        -- json (discovery_key, run_id)
    discovery_key     TEXT NOT NULL,
    run_id            TEXT NOT NULL,
    business_class    TEXT NOT NULL,
    status            TEXT NOT NULL,        -- NOT_PROCESSED|PROCESSING|SUCCEEDED|RETRYABLE|REJECTED
    failure_reason    TEXT,
    attempts          INTEGER NOT NULL DEFAULT 0,
    dispatched_at     TEXT,
    PRIMARY KEY (process_key)
);

CREATE TABLE IF NOT EXISTS runs (
    run_id              TEXT NOT NULL,
    observation_window  TEXT NOT NULL,
    source              TEXT NOT NULL,
    submitted_at        TEXT NOT NULL,
    summary             TEXT,
    PRIMARY KEY (run_id, source)
);

CREATE TABLE IF NOT EXISTS routed_events (
    discovery_key  TEXT NOT NULL,
    event_ref      TEXT NOT NULL,           -- 稳定场次标识（来源细粒度身份）
    city           TEXT NOT NULL,
    routed_at      TEXT NOT NULL,
    note           TEXT,
    PRIMARY KEY (discovery_key, event_ref)
);

-- P6-B：字段事实 -> P2 Claim -> P3 Assessment 的协调记账表（仅编排簿记，
-- 非重复事实层）。用于 B2 部分失败恢复：P2 成功、P3 失败后重跑只补评估。
CREATE TABLE IF NOT EXISTS claimed_facts (
    discovery_key  TEXT NOT NULL,           -- 本发现稳定键 json
    predicate      TEXT NOT NULL,           -- discovery 层谓词
    subject_uri    TEXT NOT NULL,           -- disco:<source>:<identity>#<city>
    claim_id       TEXT NOT NULL,           -- P2 确定性 claim_id
    assess_id      TEXT,                    -- NULL = P2成功/P3未完成，可补评估
    PRIMARY KEY (discovery_key, predicate, subject_uri)
);
"""


def _stable_key_json(key: Tuple[str, str, str, str]) -> str:
    return json.dumps(list(key), ensure_ascii=False)


def _serialize_payload(inp: DiscoveryInput) -> Optional[str]:
    """把发现对象的**编排器输入**序列化为轻量 JSON（仅用于重试重建，非事实层）。

    优先读 payload（若是 P1 ProjectLead 或鸭子结构）；否则用 envelope 字段。
    """
    payload = inp.payload
    if payload is not None and hasattr(payload, "key") and hasattr(payload, "group"):
        cm = dict(getattr(payload, "city_maturity", {}) or {})
        return json.dumps({
            "_kind": "project_lead",
            "key": getattr(payload, "key", None),
            "group": getattr(payload, "group", None),
            "window_start": getattr(payload, "window_start", None),
            "window_end": getattr(payload, "window_end", None),
            "source_url": getattr(payload, "source_url", ""),
            "city_maturity": cm,
        }, ensure_ascii=False)
    ws, we = inp.time_range
    return json.dumps({
        "_kind": "envelope",
        "source": inp.source,
        "discovery_identity": inp.discovery_identity,
        "kind": inp.kind,
        "city": inp.city,
        "window_start": ws,
        "window_end": we,
        "date_range": inp.date_range,
        "source_url": inp.source_url,
        "version": inp.version,
    }, ensure_ascii=False)


class DiscoveryIntegrationStore:
    """P6-A 自有持久化存储：Discovery Result / 窗口 / 处理状态 / 路由握手。

    跨库边界：本库独立，不并入 P1（project_leads）或 P2（evidence）库。
    """

    def __init__(self, path: str):
        self.path = str(path)
        if os.path.dirname(self.path):
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # -- Discovery Result（持久化登记，幂等按稳定键） --------------------------

    def upsert_result(self, inp: DiscoveryInput,
                      observed_at: str) -> bool:
        """登记一条发现结果（首次插入 True；已存在 False，仅刷新 last_seen）。

        稳定键 = DiscoveryInput.stable_key()，重复提交**不**产生重复行。
        同时持久化 project 活动窗口与轻量 payload 回放缓存（供重试重建 handler
        输入，不重复运行真实发现）。
        """
        key = _stable_key_json(inp.stable_key())
        row = self._conn.execute(
            "SELECT 1 FROM discovery_results WHERE discovery_key=?",
            (key,)).fetchone()
        if row:
            self._conn.execute(
                "UPDATE discovery_results SET last_seen=? WHERE discovery_key=?",
                (observed_at, key))
            self._conn.commit()
            return False
        ws, we = inp.time_range
        payload = _serialize_payload(inp)
        self._conn.execute(
            "INSERT INTO discovery_results(discovery_key,source,capability_id,"
            "discovery_identity,kind,city,date_range,source_url,version,"
            "window_start,window_end,payload_json,first_seen,last_seen) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (key, inp.source, inp.capability_id, inp.discovery_identity,
             inp.kind, inp.city, inp.date_range, inp.source_url, inp.version,
             ws, we, payload, observed_at, observed_at))
        self._conn.commit()
        return True

    def add_window(self, inp: DiscoveryInput, observation_window: str) -> None:
        """记录该发现在本真实观察窗口出现（同窗重复不计数）。"""
        key = _stable_key_json(inp.stable_key())
        self._conn.execute(
            "INSERT OR IGNORE INTO discovery_windows(discovery_key,"
            "observation_window) VALUES(?,?)", (key, observation_window))
        self._conn.commit()

    # -- 处理状态机 ------------------------------------------------------------

    def _process_key(self, discovery_key: str, run_id: str) -> str:
        return json.dumps([discovery_key, run_id], ensure_ascii=False)

    def begin(self, inp: DiscoveryInput, run_id: str) -> str:
        """进入 PROCESSING；首次建行，失败重试沿用同一行（attempts 自增）。"""
        dk = _stable_key_json(inp.stable_key())
        pk = self._process_key(dk, run_id)
        cur = self._conn.execute(
            "INSERT INTO discovery_process(process_key,discovery_key,run_id,"
            "business_class,status,attempts) VALUES(?,?,?,?,?,1) "
            "ON CONFLICT(process_key) DO UPDATE SET status=?, "
            "attempts=attempts+1",
            (pk, dk, run_id, "", ST_PROCESSING, ST_PROCESSING))
        self._conn.commit()
        return pk

    def set_class(self, pk: str, business_class: str) -> None:
        self._conn.execute(
            "UPDATE discovery_process SET business_class=? WHERE process_key=?",
            (business_class, pk))
        self._conn.commit()

    def succeed(self, pk: str, routed: Optional[Tuple[str, str, str]] = None,
                dispatched_at: Optional[str] = None) -> None:
        """标记成功（幂等：已成功不重放副作用，仅刷新 dispatched_at）。"""
        self._conn.execute(
            "UPDATE discovery_process SET status=?, failure_reason=NULL, "
            "dispatched_at=COALESCE(?,dispatched_at) WHERE process_key=?",
            (ST_SUCCEEDED, dispatched_at, pk))
        if routed is not None:
            discovery_key, event_ref, city = routed
            self._conn.execute(
                "INSERT OR IGNORE INTO routed_events(discovery_key,event_ref,"
                "city,routed_at) VALUES(?,?,?,?)",
                (discovery_key, event_ref, city, dispatched_at or ""))
        self._conn.commit()

    def fail(self, pk: str, reason: str, retryable: bool = True) -> None:
        """标记失败；可重试 -> RETRYABLE，否则 -> REJECTED。记录失败原因。"""
        st = ST_RETRYABLE if retryable else ST_REJECTED
        self._conn.execute(
            "UPDATE discovery_process SET status=?, failure_reason=? "
            "WHERE process_key=?", (st, reason, pk))
        self._conn.commit()

    # -- 读取 ------------------------------------------------------------------

    def status_for(self, discovery_key, run_id: str) -> Optional[dict]:
        # 兼容传入 P5 stable_key（tuple）或已序列化的 discovery_key（str）
        if isinstance(discovery_key, (tuple, list)):
            discovery_key = _stable_key_json(tuple(discovery_key))
        pk = self._process_key(discovery_key, run_id)
        row = self._conn.execute(
            "SELECT process_key,discovery_key,run_id,business_class,status,"
            "failure_reason,attempts,dispatched_at FROM discovery_process "
            "WHERE process_key=?", (pk,)).fetchone()
        if not row:
            return None
        return {"process_key": row[0], "discovery_key": row[1],
                "run_id": row[2], "business_class": row[3], "status": row[4],
                "failure_reason": row[5], "attempts": row[6],
                "dispatched_at": row[7]}

    def list_process(self, run_id: Optional[str] = None,
                     status: Optional[str] = None) -> List[dict]:
        q = ("SELECT process_key,discovery_key,run_id,business_class,status,"
             "failure_reason,attempts,dispatched_at FROM discovery_process")
        args: tuple = ()
        conds = []
        if run_id:
            conds.append("run_id=?")
            args += (run_id,)
        if status:
            conds.append("status=?")
            args += (status,)
        if conds:
            q += " WHERE " + " AND ".join(conds)
        rows = self._conn.execute(q, args).fetchall()
        return [{"process_key": r[0], "discovery_key": r[1], "run_id": r[2],
                 "business_class": r[3], "status": r[4],
                 "failure_reason": r[5], "attempts": r[6],
                 "dispatched_at": r[7]} for r in rows]

    def counts_by(self, column: str) -> Dict[str, int]:
        col = "business_class" if column in ("business_class", "class") else "status"
        rows = self._conn.execute(
            f"SELECT {col}, COUNT(*) FROM discovery_process GROUP BY {col}"
        ).fetchall()
        return {r[0]: r[1] for r in rows}

    def count_results(self) -> int:
        return int(self._conn.execute(
            "SELECT COUNT(*) FROM discovery_results").fetchone()[0])

    def count_routed(self) -> int:
        return int(self._conn.execute(
            "SELECT COUNT(*) FROM routed_events").fetchone()[0])

    # -- P6-B：字段事实 Claim/Assessment 协调记账（仅编排簿记，非事实层） -------

    def fact_state(self, discovery_key: str, predicate: str,
                   subject_uri: str) -> Optional[dict]:
        """返回该 (discovery_key, predicate, subject) 的事实记账；无则 None。

        ``assess_id`` 为空表示 P2 Claim 已成功、P3 Assessment 未完成（可补）。
        """
        row = self._conn.execute(
            "SELECT claim_id,assess_id FROM claimed_facts "
            "WHERE discovery_key=? AND predicate=? AND subject_uri=?",
            (discovery_key, predicate, subject_uri)).fetchone()
        if not row:
            return None
        return {"claim_id": row[0], "assess_id": row[1]}

    def record_claimed(self, discovery_key: str, predicate: str,
                       subject_uri: str, claim_id: str) -> None:
        self._conn.execute(
            "INSERT INTO claimed_facts(discovery_key,predicate,subject_uri,"
            "claim_id,assess_id) VALUES(?,?,?,?,NULL) "
            "ON CONFLICT(discovery_key,predicate,subject_uri) DO UPDATE SET "
            "claim_id=excluded.claim_id",
            (discovery_key, predicate, subject_uri, claim_id))
        self._conn.commit()

    def mark_assessed(self, discovery_key: str, predicate: str,
                      subject_uri: str, assess_id: str) -> None:
        self._conn.execute(
            "UPDATE claimed_facts SET assess_id=? "
            "WHERE discovery_key=? AND predicate=? AND subject_uri=?",
            (assess_id, discovery_key, predicate, subject_uri))
        self._conn.commit()

    def count_claimed_facts(self) -> int:
        return int(self._conn.execute(
            "SELECT COUNT(*) FROM claimed_facts").fetchone()[0])

    def count_pending_assessments(self) -> int:
        """P2 已成功但 P3 未完成的记账行数（B2 部分失败恢复的待办量）。"""
        return int(self._conn.execute(
            "SELECT COUNT(*) FROM claimed_facts WHERE assess_id IS NULL "
            "OR assess_id=''").fetchone()[0])


# ---------------------------------------------------------------------------
# 分发 handler（注入式；协调器只做流程协调，具体副作用由 handler 负责）
# ---------------------------------------------------------------------------
class ProjectLeadDispatcher:
    """PROJECT_LEAD -> P1 ``ProjectTrackerStore.upsert``（幂等按 project key）。

    ``payload`` 必须是可交给 P1 的对象：要么直接是 P1 ``ProjectLead``，要么是可
    经 ``builder`` 还原成 ProjectLead 的 discovery。builder 由调用方注入，保持
    本模块不耦合 njsjy 等具体 adapter。
    """

    def __init__(self, project_db_path: str,
                 builder: Optional[Callable[[DiscoveryInput], object]] = None):
        from chordins_core.sources import wu_project_lead as _P1  # 编排时才 import
        self._P1 = _P1
        self._store = _P1.ProjectTrackerStore(project_db_path)
        self._builder = builder or _default_lead_builder

    def close(self) -> None:
        self._store.close()

    def dispatch(self, inp: DiscoveryInput, observed_at: str) -> str:
        """把 PROJECT_LEAD 发现写入 P1；返回 project key（幂等，不重复建）。"""
        lead = self._builder(inp)
        self._store.upsert(lead, observed_at)
        return lead.key


def _rebuild_payload(payload_json: Optional[str]):
    """把持久化的 payload_json 回放缓存重建为分发可用的对象（重试路径）。

    ``_kind == "project_lead"`` -> 重建为 P1 ``ProjectLead``（工作区不新增重复事实，
    只是重放编排器自己的输入）。其他 ``_kind`` -> 无结构化 payload（返回 None）。
    """
    if not payload_json:
        return None
    try:
        data = json.loads(payload_json)
    except (json.JSONDecodeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get("_kind") == "project_lead":
        from chordins_core.sources import wu_project_lead as _P1
        return _P1.ProjectLead(
            key=data.get("key"),
            group=data.get("group"),
            window_start=data.get("window_start"),
            window_end=data.get("window_end"),
            source_url=data.get("source_url", ""),
            city_maturity=dict(data.get("city_maturity", {}) or {}))
    return None


def _default_lead_builder(inp: DiscoveryInput):
    """默认构造 P1 ProjectLead（供 PROJECT_LEAD 分发）。

    payload 优先级：已是 P1 ProjectLead 直接复用 --> 已由 retry 重建的 ProjectLead
    --> 序列化 dict。均不可时抛错（协调器据此标记待重试/拒绝，绝不猜测）。
    """
    from chordins_core.sources import wu_project_lead as _P1
    payload = inp.payload
    ws, we = inp.time_range
    if isinstance(payload, _P1.ProjectLead):
        return payload
    if payload is not None and hasattr(payload, "key") and hasattr(payload, "group"):
        return _P1.ProjectLead(
            key=getattr(payload, "key", None),
            group=getattr(payload, "group", None),
            window_start=getattr(payload, "window_start", None) or ws,
            window_end=getattr(payload, "window_end", None) or we,
            source_url=getattr(payload, "source_url", "") or inp.source_url,
            city_maturity=dict(getattr(payload, "city_maturity", {}) or {}))
    if isinstance(payload, dict) and payload.get("key") and payload.get("group"):
        return _P1.ProjectLead(
            key=payload.get("key"),
            group=payload.get("group"),
            window_start=payload.get("window_start") or ws,
            window_end=payload.get("window_end") or we,
            source_url=payload.get("source_url", "") or inp.source_url,
            city_maturity=dict(payload.get("city_maturity", {}) or {}))
    raise ValueError("project payload not buildable as P1 ProjectLead")


class ConcreteEventRecorder:
    """CONCRETE_EVENT -> 只记录"已交给现有 Event Pipeline"的握手，**不写 Event**。

    现有 run 脚本（run_hkphil.py / run_tjyy8.py 等）独立消费同一真实来源并写正式
    Event；本记录器仅为编排层保留路由事实，绝不调用 build_event / audit_log /
    sqlite_store。
    """

    def __init__(self, event_ref_builder: Optional[Callable[[DiscoveryInput], str]] = None):
        self._ref = event_ref_builder or (lambda inp: inp.discovery_identity)

    def route(self, inp: DiscoveryInput, observed_at: str = "") -> str:
        """编排器 handler 契约：``(input, observed_at) -> 路由标记(event_ref)``。

        只返回"已交给现有 Event Pipeline"的路由引用，**不写 Event**。
        """
        return self._ref(inp) or inp.discovery_identity


# ---------------------------------------------------------------------------
# 编排器（只做流程协调）
# ---------------------------------------------------------------------------
class DiscoveryIntegrator:
    """P6-A 编排器：接收发现结果 -> 登记 P5(持久) -> 分类 -> 分流 -> 状态追溯。

    ``handlers`` 约定：业务类型 -> 可调用 ``(input, observed_at) -> 路由信息``。
    PROJECT_LEAD 用 ``ProjectLeadDispatcher``；CONCRETE_EVENT 用
    ``ConcreteEventRecorder``（返回 event_ref）；其余类型无 handler（仅记录）。
    """

    def __init__(self, store: DiscoveryIntegrationStore,
                 handlers: Optional[Dict[str, Callable]] = None,
                 fact_processor: Optional[Callable] = None):
        self.store = store
        self.handlers = handlers or {}
        # P6-B：可选字段事实处理器（DiscoveryInput, observed_at) -> dict）。
        # 与业务分发并列的另一协调步骤；缺省为 None（B1/B2 不启用）。
        self.fact_processor = fact_processor
        self.enabled = True

    def disable(self) -> None:
        """关闭编排层：不执行任何 submit 副作用（Event/M4 不受影响）。"""
        self.enabled = False

    def enable(self) -> None:
        self.enabled = True

    def submit(self, inputs: Iterable[DiscoveryInput],
               run_id: str, observation_window: str,
               observed_at: Optional[str] = None) -> Dict[str, int]:
        """提交一批发现结果到编排层（幂等）。

        返回按状态统计的 dict。若编排层被 disable()，本方法直接返回空结果、
        不产生任何副作用。
        """
        import datetime
        now = observed_at or datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        summary = {"total": 0, "created_results": 0,
                   "by_class": {}, "by_status": {}}
        if not self.enabled:
            return summary
        inputs = list(inputs)
        summary["total"] = len(inputs)
        for inp in inputs:
            created = self.store.upsert_result(inp, now)
            if created:
                summary["created_results"] += 1
            self.store.add_window(inp, observation_window)
            biz = classify_discovery(inp)
            pk = self.store.begin(inp, run_id)
            self.store.set_class(pk, biz)
            summary["by_class"][biz] = summary["by_class"].get(biz, 0) + 1
            try:
                routed = self._dispatch(inp, biz, now)
                # P6-B：业务分发成功后执行字段事实 -> P2 Claim -> P3 Assessment。
                # 失败抛异常 -> 标记 RETRYABLE；重跑时 claimed_facts 记账保证
                # P2 已成功、P3 失败只补评估（B2 部分失败恢复）。
                if self.fact_processor is not None:
                    self.fact_processor(inp, now)
                self.store.succeed(pk, routed=routed, dispatched_at=now)
                summary["by_status"][ST_SUCCEEDED] = \
                    summary["by_status"].get(ST_SUCCEEDED, 0) + 1
            except Exception as exc:
                self.store.fail(pk, f"{type(exc).__name__}: {exc}",
                                retryable=True)
                summary["by_status"][ST_RETRYABLE] = \
                    summary["by_status"].get(ST_RETRYABLE, 0) + 1
        self._record_run(run_id, observation_window, inputs, now)
        return summary

    def _dispatch(self, inp: DiscoveryInput, biz: str,
                  observed_at: str) -> Optional[Tuple[str, str, str]]:
        handler = self.handlers.get(biz)
        if handler is None:
            # GENERAL_INFORMATION / NEEDS_CLASSIFICATION：仅记录，无副作用。
            return None
        routed = handler(inp, observed_at)
        dk = _stable_key_json(inp.stable_key())
        # 仅 CONCRETE_EVENT 产生 routed_events 握手记录；PROJECT_LEAD 的副作用是
        # P1 upsert（由 handler 完成），不写 routed_events。
        if biz == CLASS_CONCRETE_EVENT and isinstance(routed, str):
            return (dk, routed, inp.city)
        return None

    def _record_run(self, run_id, observation_window, inputs, observed_at) -> None:
        sources = sorted({i.source for i in inputs})
        for src in sources:
            self.store._conn.execute(
                "INSERT INTO runs(run_id,observation_window,source,submitted_at,"
                "summary) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING",
                (run_id, observation_window, src, observed_at,
                 json.dumps({"count": sum(1 for i in inputs if i.source == src)},
                            ensure_ascii=False)))
        self.store._conn.commit()

    def retry(self, run_id: str, observed_at: Optional[str] = None,
              max_attempts: int = 3) -> Dict[str, int]:
        """对指定 run 中 ``RETRYABLE`` 条目重试；已成功条目**不重放**副作用。

        幂等：重试只执行"尚未成功"的步骤；已 SUCCEEDED 的 Discovery Result /
        Project / 路由记录全部保留，绝不删除或重复创建。
        """
        import datetime
        now = observed_at or datetime.datetime.now().astimezone().isoformat(timespec="seconds")
        out = {"retried": 0, "succeeded": 0, "failed": 0, "skipped_success": 0}
        for row in self.store.list_process(run_id=run_id, status=ST_RETRYABLE):
            if row["attempts"] >= max_attempts:
                self.store.fail(row["process_key"],
                                f"max attempts ({max_attempts}) reached",
                                retryable=False)
                out["failed"] += 1
                continue
            out["retried"] += 1
            # 重新固化为 DiscoveryInput 需要 discovery 字段：从 results 表还原
            inp = self._reconstruct_input(row["discovery_key"], row["business_class"],
                                          run_id)
            if inp is None:
                self.store.fail(row["process_key"], "lost input, cannot retry",
                                retryable=False)
                out["failed"] += 1
                continue
            pk = self.store.begin(inp, run_id)  # attempts+1, -> PROCESSING
            try:
                routed = self._dispatch(inp, row["business_class"], now)
                # P6-B：重试同样补字段事实 -> Claim -> Assessment（幂等）。
                if self.fact_processor is not None:
                    self.fact_processor(inp, now)
                self.store.succeed(pk, routed=routed, dispatched_at=now)
                out["succeeded"] += 1
            except Exception as exc:
                self.store.fail(pk, f"{type(exc).__name__}: {exc}", retryable=True)
                out["failed"] += 1
        return out

    def _reconstruct_input(self, discovery_key_json, business_class,
                           run_id) -> Optional[DiscoveryInput]:
        """从持久化 discovery_results 还原一个可重试的 DiscoveryInput。

        用 payload_json 回放缓存重建 handler 输入（对 PROJECT_LEAD 重建 P1
        ProjectLead），因此重试**不重新运行真实发现**，且与首次观察保持一致。
        """
        try:
            parts = json.loads(discovery_key_json)
        except (json.JSONDecodeError, ValueError):
            return None
        if not isinstance(parts, list) or len(parts) != 4:
            return None
        source, identity, kind, city = parts
        row = self._conn_result(discovery_key_json)
        if row is None:
            return None
        time_range = (row.get("window_start"), row.get("window_end"))
        payload = _rebuild_payload(row.get("payload_json"))
        return DiscoveryInput(
            source=source, capability_id=row.get("capability_id", source),
            discovery_identity=identity, kind=kind, city=city,
            date_range=row.get("date_range", ""),
            source_url=row.get("source_url", ""),
            version=row.get("version", "1"),
            payload=payload, time_range=time_range)

    def _conn_result(self, discovery_key_json) -> Optional[dict]:
        row = self.store._conn.execute(
            "SELECT source,capability_id,discovery_identity,kind,city,"
            "date_range,source_url,version,window_start,window_end,payload_json "
            "FROM discovery_results WHERE discovery_key=?",
            (discovery_key_json,)).fetchone()
        if not row:
            return None
        return {"source": row[0], "capability_id": row[1],
                "discovery_identity": row[2], "kind": row[3], "city": row[4],
                "date_range": row[5], "source_url": row[6], "version": row[7],
                "window_start": row[8], "window_end": row[9],
                "payload_json": row[10]}
