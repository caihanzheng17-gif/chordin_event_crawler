# Runtime Data Layer — Phase 1 SQLite 设计最终验收勘误报告

- **对象**: `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（§2.2 DDL、§3.1 流程、§3.3 规则、§3.6 新增、§6 测试矩阵、§8 限制、§1.4 修订记录）
- **依据**: 独立第二审查 N1–N4 + 严格边界
- **日期**: 2026-11-05
- **结论**: **READY_FOR_TARGETED_REVIEW**

---

## 1. 修改前后 SHA-256

| 版本 | SHA-256 |
|---|---|
| 勘误前 | `09c464a5876d5603985b7568a8102280c7a0a81a16221f35ba2f1073b67d36cd` |
| 勘误后 | `cc9de825a104f5ce75586ea9c8adbaebe0ffe5bddd7395360619bc62f47da5be` |

仓库根目录核实：`<HOME>\Documents\Chordins\chordin_event_crawler`（`pwd` 确认）。目标文档即修改对象；本报告为唯一新增文件。

---

## 2. N1：修复 crawl_runs 重复 PRIMARY KEY —— 已修复

**问题**：`crawl_runs` 同时有行内 `run_id TEXT PRIMARY KEY` 与行尾 `PRIMARY KEY (run_id)` → SQLite 报 "table has more than one primary key"，DDL 无法逐字执行。

**处理**：
- 删除行尾重复的 `PRIMARY KEY (run_id)` 子句（原 §2.2 `crawl_runs`），仅保留行内 `run_id TEXT PRIMARY KEY`。
- 加注释"主键仅声明一次（N1）"。
- 逐表复核：`observations` 单 PK（`obs_id`）、`events` 单 PK（`event_id`），无其他重复声明；外键 `observations.run_id → crawl_runs(run_id)`、`events.latest_obs_id → observations(obs_id)` 完整保留。
- **测试**：新增 **T2b**（DDL 逐字可执行）：原样执行 §2.2 三表 DDL 无语法错误，`PRAGMA table_info` 证实 `crawl_runs` 仅一个主键。

**落点**：§2.2 crawl_runs DDL、§2.2 注（N1）、§1.4、T2b。

---

## 3. N2：统一 event_json 与 snapshot_hash 序列化 —— 已修复

**问题**：§3.1 原伪代码 `json.dumps(event_json, ensure_ascii=False, sort_keys=True)` **缺 `separators=(",",":")`**，与 `audit_log._snapshot_hash` 的字节序列不一致 → 存储字符串重算 hash 会失配。

**真实实现（CODE_CONFIRMED）**，`audit_log.py:101-104`：
```python
def _snapshot_hash(event_json):
    payload = json.dumps(event_json, ensure_ascii=False,
                         separators=(",", ":"), sort_keys=True).encode("utf-8")
    return "sha256-" + hashlib.sha256(payload).hexdigest()
```

**处理**：
- §3.1 event_json 存储改用与 `_snapshot_hash` **完全一致**的参数：`ensure_ascii=False, sort_keys=True, separators=(",", ":")`。
- 新增 **§3.6 序列化一致性** 专节，明确：
  - snapshot_hash 对应字节 = `stored.encode("utf-8")`；
  - 重算：`"sha256-"+sha256(obs.event_json.encode("utf-8")).hexdigest()`；
  - T5 复核逻辑。
- **测试**：更新 **T5** 为"序列化参数一致 + hash 复核"。

**落点**：§3.1 伪代码、§3.6、T5、§8.11。**未修改 `_snapshot_hash` / `audit_log.py`**。

---

## 4. N3：明确 event_id=None 的处理 —— 已落实

**已知**（CODE_CONFIRMED）：`Event.event_id` 为 Optional（`models/event.py:52`），个别 adapter 可产出 `None`。

**处理**（守住 6 条原则）：
1. 所有合法观测**无条件入 observations**（§3.1 step 2 注释）。
2. `event_id IS NULL` 的观察**不进 events 收敛**：§3.1 step 3 增加 `AND o.event_id IS NOT NULL`（§2.3 events.* 行同步）。
3. **不**为 NULL event_id 新造身份。
4. **不**用 source_url 拼接身份。
5. **不**引入跨来源合并。
6. 该类观测保留在 observations（§3.3 第 7 条、§8.9），等待后续身份处理。

**测试**：新增 **T9a**（NULL event_id 不塌缩）：两个 `event_id IS NULL` 观测都留 observations、events 无对应行、另一非空 event_id 正常进 events。

**落点**：§2.3、§3.1 step 3、§3.3 第 7 条、§8.9、T9a。observations 历史保留与 events 有效投影严格区分，未混为一谈。

---

## 5. N4：missing_header 且无 meta 的 source 缺失 —— 已落实

**真实结构（CODE_CONFIRMED）**：`replay()` 在 header 与 meta 均缺时返回 `status="missing_header"`（`audit_log.py:259`）、`header=None`、`meta=None`；此时 §3.1 原 source 提取 `(r.header or {}).get("source") or (r.meta or {}).get("source")` = **None**，而 `crawl_runs.source` 原为 NOT NULL ⇒ 该 run 无法入库。

**处理（保守原则）**：
1. **不伪造** source。
2. **不从文件名推测** source。
3. **不因 source 缺失丢弃**可读审计观测（observations 按行内 source 保留）。
4. 明确区分**未知来源**（NULL）与已知来源。

**采用方案**：`crawl_runs.source` 改为**可空**（`TEXT`，去掉 NOT NULL），NULL=无法从审计记录确认来源。检查项：
- **DDL**：source 列可空（§2.2）。
- **source 相关索引**：设计未建 source 索引（Phase 1 无对应查询驱动，不新增）——不受影响。
- **source 过滤逻辑**：按 source 过滤将不含 source=NULL 的 run，但该 run 恒 `query_eligible=0`（missing_header），不污染有效查询；运行级未知来源不影响观测级（observations.source 来自行内）。
- **observations 关联**：`observations.run_id → crawl_runs(run_id)` 不受 source 影响，观测仍完整。
- **测试矩阵**：新增 **T8b**（missing_header 且无 meta：`crawl_runs.source IS NULL`、事件仍入 observations、query_eligible=0）。

**更稳妥方案评估**：曾考虑"用文件名前缀兜底 source"——但文件名前缀只是来源别名、非审计记录确认值，且 `_safe_prefix` 会改写字符，可能失真；故**不采用，宁以 NULL 明示未知来源**，避免虚构。

**落点**：§2.2（DDL + 注）、§2.3、§3.1（run_source 可 None + 注）、§3.3 第 8 条、§8.10、T8b。

---

## 6. 全局一致性检查（N1–N4 未引入冲突）

| 项 | 结论 |
|---|---|
| 三表职责 | ✅ crawl_runs（运行+audit_status+query_eligible，source 可空）/ observations（全量历史）/ events（有效投影）职责不变 |
| R-1 | ✅ 不受影响（run_id 仍取 `replay().run_id`） |
| R-2 | ✅ 未变；N3/N4 在其上扩展运行级/观测级规则，不冲突 |
| R-3 | ✅ 收敛 (observed_at, run_id, seq) 不变，events 仅多一个 `event_id IS NOT NULL` 滤波 |
| R-4 | ✅ 崩溃恢复/分级未动 |
| R-5 | ✅ append hole 声明未动 |
| D-1…D-6 | ✅ rebuilt_at（D-1）、NDJSON 权威（D-2）、必要查询字段（D-3）、来源消失不删/保留历史（D-4）、Phase1 范围（D-5）、手动 CLI（D-6）均未动 |
| observations 历史保留 | ✅ N3/N4 均不丢失观测（无条件入库） |
| events 有效投影 | ✅ 仅加 `event_id IS NOT NULL`（N3）与既有 `query_eligible=1`（R-2） |
| DDL 可逐字执行 | ✅ N1 修复 + T2b 验证 |

**结论**：N1–N4 与原设计其余部分一致，无冲突、无数据污染、无不可恢复损失、无越界阶段功能。

---

## 7. 测试矩阵新增 / 修改项

| 测试 | 类型 | 关联勘误 |
|---|---|---|
| **T2b** | 单元 | N1：DDL 逐字可执行、单主键 |
| T5 | 单元（更新） | N2：序列化参数一致 + hash 复核 |
| **T8b** | 单元 | N4：missing_header 无 meta → source NULL、观测保留 |
| **T9a** | 单元 | N3：NULL event_id 不塌缩、不造身份 |

（其余 T1–T18 不变。）

---

## 8. 未解决问题

- **N3 的观测入口**：`event_id IS NULL` 的观测在 Phase 1 无有效查询投影入口（保留 observations），需后续身份处理阶段补完 event_id 才对 events 可见——**已知限制**（§8.9），非本阶段缺陷。
- **N4 的 run 级 source 缺失**：source=NULL 的 run 按 source 过滤不可见，但观测级 source 仍在——**已知限制**（§8.10）。
- 既定遗留：append hole（R-5）、输入集完整不可证明、T14–T18 执行验证待 Phase 1 实施后执行。

---

## 9. 无代码 / 数据 / 冻结改动声明

本次仅：
1. **修改** `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（SHA 变更如上）；
2. **新增** 本报告 `RUNTIME_DATA_LAYER_PHASE1_FINAL_ACCEPTANCE_ERRATA_REPORT.md`（唯一新增）。

**未修改**任何 Python 代码或测试、未创建/修改任何 SQLite 数据库 / NDJSON 数据文件、未修改 Frozen Core、Event Schema、adapter、现有 pipeline、既有验收/历史设计报告。**未开始 Phase 1 实现。** 未引入新的身份合并、生命周期裁决或业务规则。

---

## 10. 最终状态

> **READY_FOR_TARGETED_REVIEW**

N1–N4 已全部落实到设计正文、DDL、重建流程、错误处理、字段来源与测试矩阵，并完成全局一致性检查（无冲突）。施工可继续按 §9 S1–S6 进行（仅新增 `sqlite_store.py`、`rebuild_sqlite.py`、Phase 1 测试文件）。

**本次仍不授权实现。完成后停止。**
