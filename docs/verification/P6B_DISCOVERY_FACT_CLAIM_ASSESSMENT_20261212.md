# P6-B 实现报告：发现字段事实 -> P2 Evidence Claim -> P3 Fact Assessment

- 日期：2026-12-12
- 基线：P6-A 已验收 HEAD `dd457d0`（P6-A + A1/A2 已推送 origin/master）
- 范围：P6-B 三个连续工作包 B1（Claim 自动生成）/ B2（Assessment 自动生成）/ B3（端到端集成）。**不启动 P6-C，不推送 GitHub。**

---

## 一、总览

在 P6-A Discovery Integration Orchestrator 之上，新增一条**自动事实生成与评估链路**：

```
P5 Discovery Result（真实发现结果）
   -> P6 编排（业务分发 PROJECT_LEAD->P1 / CONCRETE_EVENT->握手）
   -> P6-B 字段事实提取（B1）
   -> P2 Evidence Claim（add_claim，幂等）
   -> P3 Fact Assessment（assess，复用现有评估逻辑）
```

P6 只负责**调用与协调**；证据仍由 P2 持久化、评估仍由 P3 判定。不新增数据库（在 P6 自有协调 store 中**追加一张 `claimed_facts` 记账表**，非事实层，用于 B2 部分失败恢复）；不改 Frozen Core 七个文件 / P1–P5 既有模型 / Event Pipeline / P4 / M4 / 正式 DB / `current_run`。

---

## 二、B1：事实提取与 Claim 自动生成

**新增** `chordins_core/pipeline/discovery_fact_claim.py`。

- **字段选择（保守）**：只提取 Discovery Result 中**明确、非空、可追溯来源**的字段：
  `kind` / `city` / `date_range` / `source_url` / `discovery_identity`，映射为 **discovery 层谓词**：
  `discovery_kind` / `discovery_city` / `discovery_date_range` / `discovery_url` / `discovery_identity`。
  前缀 `discovery_` 显式与 Event 层谓词（`event_date` / `venue` / `ticket_status` / `cancelled` / `start_time`）隔离 —— **绝不把 Project Lead / 发现层事实降格为 Event 层事实**。
- **主体**：`subject_uri = disco:<source>:<identity>#<city>`（发现层主体；`#<city>` 区分同一 identity 的多城 leg，避免把不同城市误判为冲突的 `discovery_city` 事实；与 P1 `proj:`/Event 身份分离）。
- **写入 P2**：经 P2 公共接口 `EvidenceStore.record_discovery` + `add_claim`（确定性 `claim_id`，重复运行不重复；`_add_claim` 返回 `(cid, created)`，`created=False` 即去重）。**不直接操作 P2 SQLite 表语义**。
- **独立证据分别保留**：`discovery_id` 用稳定键串 `source|kind|city|identity`；不同来源 / 不同发现 → 不同 `discovery_id` / `claim_id` → P2/P3 天然各自保留独立证据。
- **无字段 → 无虚假 Claim**：空字段直接跳过；全空发现仅保留 `discovery_identity` 明确事实。

## 三、B2：Assessment 自动生成

- **复用 P3**：调用 `FactAssessmentStore.assess(subject, predicate, assessed_at)` 现有评估逻辑（确认门槛 / 谓词时效 / 独立来源计数 / 不可变追加）。**不重实现评估规则，不直接写 P3 表**。
- **幂等 + 部分失败恢复**：P6 自有 store 新增 `claimed_facts` **记账表**：
  `(discovery_key, predicate, subject_uri, claim_id, assess_id)`
  - 无行 → B1+B2 都要做；
  - `assess_id` 为空 → P2 已成功、P3 失败 → 重跑**只补 Assessment**；
  - `assess_id` 已填 → 已成功 → 跳过（不重复评估、不重复 Claim）。

## 四、B3：端到端集成

- `DiscoveryIntegrator` 新增可选 `fact_processor`（默认 None，不启用时不产生任何 P2/P3 副作用）；`submit`/`retry` 在业务分发成功后调用它；失败标记 `RETRYABLE`，重跑经记账表恢复。
- `scripts/run_p6_discovery_integration.py` 新增 `--evidence-db` 与 `--no-facts`，接入同一链路并打印 P6-B 汇总。

---

## 五、真实官方来源样本运行结果（offline 真实 fixture，非 Fixture 单测）

对真实 fixture（wu tour_slider+news / hkphil / tjyy8）经真实 Adapter 产出 197 个发现输入，一次运行：

```
discovered inputs : 197
PROJECT_LEAD: 100   CONCRETE_EVENT: 85   GENERAL_INFORMATION: 12
SUCCEEDED      : 197
-- P6-B 字段事实 -> Claim -> Assessment --
  提取字段事实         : 971
  Claim 总条数(幂等后) : 971（本次新增 946，重复 25 = 批内稳定键去重）
  Assessment 新增评估  : 946
  重复跳过             : 25
  claimed_facts 记账行 : 946
  待补评估             : 0
```

**P2/P3 实际产出核对**：
- `evidence_claims` 谓词 = **全是 discovery 层**（discovery_city / discovery_date_range / discovery_identity / discovery_kind / discovery_url），**无 Event 层谓词** → B1 分层正确。
- 主体形如 `disco:wu:wu:Kirill Gerstein@2026-09-16#上海`（发现层，独立于 `proj:`/Event）。
- `fact_assessments` 951 条；示例 `('disco:wu:...', 'discovery_identity', '"wu:...@2026-09-16"', 'PROBABLE', 1)` —— **P3 默认未配置 confirmation_rule → state=PROBABLE / confirmed_level=1**，即 P3 "未达门槛不静默采信" 的保守语义被原样保留（P3 规则未被 P6 改动）。

### 重复运行幂等（B3-2）
同一批、同一 DB 再跑一遍：
```
Claim 本次新增 0    Assessment 新增评估 0（971 全跳过）   claimed_facts 946（不变）
```

### 部分失败恢复（B3-3，P2 成功 / P3 失败）
人为清空 5 条 `claimed_facts.assess_id`（模拟 P3 失败、P2 Claim 已留），重跑：
```
Claim 本次新增 0          -> P2 Claim 不重复
Assessment 新增评估 5      -> 只补 5 条缺失评估（966 跳过）
待补评估 0                -> 恢复完成
```

### 缺少字段证据（B3-4）
全空字段发现 → 仅产生 `discovery_identity` 明确事实，**不产生 city/url/date_range 推断 Claim**（测试 `test_b3_no_field_evidence_no_false_claim`）。

### 不同来源独立证据（B3-5）
不同来源（srca/srcb）对同一 `discovery_identity`/city 提交 → 各自保留独立 `discovery_url` Claim 与独立评估主体（测试 `test_b3_independent_sources_preserved`）。

### 业务规则不变（B3-6）
评估仍由 P3 逻辑判定（未配置门槛不静默采信）；P1 ProjectLead 分发、CONCRETE_EVENT 握手、P5 登记、Event/M4 路径全部不因编排而改变（184 项 P6/P5/Event 相关既有测试回归通过）。

---

## 六、修改文件（含关键实现位置）

| 文件 | 说明 | 关键位置 |
|---|---|---|
| `chordins_core/pipeline/discovery_fact_claim.py`（**新增**） | B1+B2 处理器：字段提取→P2 Claim→P3 Assessment | `DiscoveryFactClaimAssessor.process()`；谓词常量 `PRED_*`；`subject_uri_for()`；`_FACT_GETTERS` 提取映射 |
| `chordins_core/pipeline/discovery_integration.py`（改） | `claimed_facts` 记账表 + store 方法 + 编排器 `fact_processor` 接线 | `_SCHEMA` 加表；`fact_state/record_claimed/mark_assessed/count_pending_assessments`；`DiscoveryIntegrator.__init__/submit/retry` |
| `scripts/run_p6_discovery_integration.py`（改） | `--evidence-db`/`--no-facts`；接入 fact processor + 汇总打印 | `main()` P6-B 块 |
| `tests/test_discovery_fact_claim_p6b.py`（**新增**） | B1/B2/B3 8 项专项测试（真实 fixture + 合成边界） | 见 §七 |

## 七、测试结果

```
tests/test_discovery_fact_claim_p6b.py             8 passed   (P6-B 专项)
tests/test_discovery_integration_p6.py             (P6-A 回归) PASS
tests/test_discovery_integration_p6_real.py        (P6-A 回归) PASS
tests/test_discovery_integration_p6_a2_handoff.py  (P6-A 回归) PASS  (合计 23)
全量：1963 passed, 3 skipped   (基线 1952 + P6-B 8 项；3 个为环境 symlink 跳过)
```

> P6-A 23 项回归全过 → 编排器改动无回归；全量 1963 passed → 未破坏既有链路。

## 八、隔离与边界确认

- `discovery_fact_claim.py` 顶层 import 仅：`json` / `typing` / `__future__` / P2 `evidence_claim` / P3 `fact_assessment`。**不 import** `sqlite_store` / `recommend` / `recommendation_filter` / `identity` / `dedup` / `quality_flags` / `build_event` / `audit_log` / `models.event`。
- 未改：Frozen Core 七文件、P1–P5 既有模型、Event Pipeline（run_hkphil/run_tjyy8）、P4 关联、M4 推荐、正式 DB、`current_run`。
- 未实现：P6-C（Project–Event 候选关联 / ownership Claim / 正式链接）。**不自动启动。**

## 九、Git 状态与提交

- 工作区：`discovery_integration.py`、`run_p6_discovery_integration.py` 已改；`discovery_fact_claim.py`、`test_discovery_fact_claim_p6b.py` 新增；`ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`（他人未追踪，未触碰）。
- 显式 `git add <file>`；`git diff --check` 通过。
- **未推送 GitHub**（任务要求不擅自推送）。提交 hash 见 Git 操作记录。

## 十、尚未解决的实际问题

- **P3 默认保守语义**：新提取的 discovery 层谓词默认无 confirmation_rule 配置 → 评估均为 `PROBABLE`（1 级）。这是 P3 既有"未达门槛不采信"的设计；若要让独立来源达成 `CONFIRMED`，需在 P3 `confirmation_rules` 为这些谓词配置 `min_independent`（属 P3 配置决策，非本任务，未擅自写入）。
- **B3-3 的驱动级恢复依赖 `claimed_facts`**：协调记账表是关键；若该表意外丢失，已产生的 P2/P3 记录仍在（P3 再次 `assess` 会追加一条不可变评估而非修改），语义仍安全，只是恢复路径需重建记账。
- **真实网络运行**：本任务离线 fixture 真实样本充分证明链路；`--mode real` 网络运行路径与 A1/A2 相同（可复跑），未要求重复抓取。
