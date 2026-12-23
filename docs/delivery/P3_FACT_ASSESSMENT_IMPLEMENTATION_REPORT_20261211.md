# P3 — Fact Assessment 实施报告（Evidence Claim & Fact Assessment 层）

- 日期：2026-12-11
- 设计依据：[历史架构实施方案](../architecture/ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md) v3 第 P3 章（§3.1–3.8）+ 任务授权书
- 前置：P1、P2 已验收并推送；本任务开工基线 `4a8b9e3`（与 origin/master 同步，0/0）
- 范围：仅 P3；不实施 P4、P5
- 工程规范：遵循 `docs/architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md`

---

## 一、P3 实际实现范围

新增只读评估器 **`chordins_core/pipeline/fact_assessment.py`**（约 430 行），在 P2 的 `evidence_claims.db` 上建立**不可变、追加式**的字段级事实评估；只读取 P2 的 Claim / Withdrawal / Relation 证据，**绝不**写入 Event、M4、`sqlite_store`、正式 DB、`current_run`、delivery pointer。

产出物：
- `chordins_core/pipeline/fact_assessment.py`（新）
- `tests/test_fact_assessment_p3.py`（新，22 用例，真实 SQLite 临时库）
- 本文档 `docs/verification/P3_FACT_ASSESSMENT_IMPLEMENTATION_REPORT_20261211.md`（新）
- `docs/README.md`（补 P3 报告索引）

## 二、模块、表结构与配置结构

### 三张 P3 表（并入 `evidence_claims.db`，独立于 P2 表，不改 P2 表语义）

| 表 | 作用 | 关键列 |
|---|---|---|
| `confirmation_rules` | 字段级确认门槛（可配置） | `predicate` PK、`tier`、`min_independent`、`require_independent_only`、`notes` |
| `predicate_tiers` | 谓词级时效策略（可配置） | `predicate` PK、`freshness_kind`、`max_age_days`、`stale_action` |
| `fact_assessments` | 不可变评估历史 | `assess_id` PK（唯一主键，仅声明一次）、`subject_uri`、`predicate`、`value`、`state`、`confirmed_level`、`reason_kind`、`based_on_claims`、`assessed_at`、`evidence`、`superseded_by` |

- `fact_assessments` 主键只在 `assess_id` 声明一次（v3 §3.3 要求）。
- 配置 `min_independent` / `max_age_days` 均**不硬编码**于评估函数；由 `set_confirmation_rule / set_predicate_tier` 写入配置表，评估时读取。

## 三、Assessment 不可变与 supersession 语义

- 每次 `assess()` 生成**新** `fact_assessments` 记录；**不修改、不删除**旧评估（其 `value/state/confirmed_level/reason_kind/based_on_claims` 保持首次写入值，测试 `test_assessment_immutable` / `test_conflict_new_assessment_old_retained`）。
- 新评估产生时，按 v3 §3.3/§3.6 用**后向单链接** `superseded_by` 回填其前身：仅当旧评估 `superseded_by` 仍为 NULL 时写入一次，**不覆盖既有关联**。这是 v3 定义的结构；"是否保留前向双向关系 / 一个旧评估被多个后续评估引用"列为 **Owner Decision**（见第九节），本阶段不自行扩展 schema。
- 方向：`superseded_by` 指向"把本评估替代掉的后续评估"；`get_latest()` 返回未被替代的最新记录（测试 `test_assessment_supersession_v3` / `test_reopen_history_consistent`）。

## 四、确认门槛与 predicate 时效机制

### 4.1 state 与 confirmed_level 正交
- `state` ∈ {CONFIRMED, PROBABLE, UNKNOWN, CONFLICTED}（评估状态，描述"当前是否可采信"）。
- `confirmed_level` ∈ {0=UNKNOWN, 1=PROBABLE, 2=CONFIRMED}（**达到多少独立来源门槛**）。
- **`CONFLICTED` 是状态、不是更高确认等级**：一个 CONFLICTED 评估仍可 `confirmed_level=2`（达门槛），但 `state=CONFLICTED` 表示"该程度下结论不一致、未可采信"（v3 §3.3；测试 `test_state_orthogonal_to_confirmed_level` / `test_conflicted_not_a_confirmation_level`）。

### 4.2 独立来源计数
- 仅 `independence=INDEPENDENT`（`derived_from IS NULL`）计入独立来源；`DERIVED` 永不增加独立来源计数（v3 §2.2 / §5；测试 `test_derived_does_not_count_as_independent` / `test_independent_sources_counted`）。

### 4.3 谓词级时效
- 规则在 `predicate_tiers`，**无统一全局 TTL**。
- `ticket_status` → SHORT：超窗仅给 `stale_action=recheck_window` **重查提示**，不改值、不当作失效（测试 `test_ticket_status_short_recheck_not_invalidate`）。
- `cancelled` → CANCEL/LONG：**明确取消 ≠ 易变票态**，不因时间自动过期（测试 `test_cancelled_cancel_not_auto_expired_by_time`）。
- **过期 ≠ 撤回 ≠ 事实自动反转**；`freshness()` 只读，不改任何 Assessment/Claim。
- **`max_age_days` 未配置（None）→ 显式 `undecided`**，绝不静默用默认天数（测试 `test_max_age_undecided_not_silently_defaulted`）。

### 4.4 reason_kind
`normal` / `source_corrected`（对应 P2 CORRECTS）/ `fact_change`（对应 P2 SUPERSEDES）/ `system_reclassified`（系统误判，不伪装来源纠错）/ `retraction`（对应 P2 withdrawal）。
- 显式传入的重评原因被保留；默认 `normal` 时从 P2 `claim_relations` / `claim_withdrawals` **自动判定**。
- `system_reclassified` 不创建/伪造来源 Claim（测试 `test_system_reclassified_not_fake_source_correction`）。

## 五、真实样本验证范围与结果

用真实 `chordins_core/fixtures/wu_promotion/news_*.html` 内容在隔离临时 `evidence_claims.db` 验证 v3 §3.7 七类场景：

| 场景 | 结果 |
|---|---|
| ① 不同来源独立 Claim（venue） | min_independent=2 达成：state=CONFIRMED, level=2 |
| ② 同源 DERIVED 多字段 | sources=0, derived=1 → 不增独立计数，PROBABLE |
| ③ 重复抓取 | Observation 1→2，不新增 Claim |
| ④ 来源纠错 CORRECTS | reason=source_corrected |
| ⑤ 事实变化 SUPERSEDES | reason=fact_change |
| ⑥ 来源撤回（LOCAL） | reason=retraction，Claim 保留、不传播 |
| ⑦ 冲突两独立源 | state=CONFLICTED, level=2（达门槛但冲突） |

**证据充分性如实报告**：各实现谓词（venue/artist/event_date/ticket_status/start_time/cancelled）在真实样本上验证了 `independent`/`derived` 计数与 reason_kind 机制；但 `min_independent` 与 `max_age_days` 的**具体数值**无法由本批真实样本统计得出，**未编造任何统计结论**，保持为配置未决（见第九节）。

## 六、P3 专项测试结果

`tests/test_fact_assessment_p3.py` — **22 passed**（真实 SQLite 临时库，非 mock），覆盖任务 §九 全部 22 项。

## 七、全量测试结果

```
1902 passed, 3 skipped
```
- 3 个 skip 为既有 Windows 符号链接权限问题（`test_m4_s4_s2_read_current.py`、`test_render_m4_s3_current.py`、`test_v17_candidate_export_cli.py`），与 P3 无关（基线 1880 + P3 22 = 1902）。
- 无回归。

## 八、Frozen Core / Event / M4 / 正式数据库隔离核对

- 7 个 Frozen Core 文件（`models/event.py`、`pipeline/dedup.py`、`pipeline/identity.py`、`pipeline/event_diff.py`、`pipeline/event_lifecycle.py`、`pipeline/quality_flags.py`、`pipeline/validate.py`）工作树 **0 改动**。
- `fact_assessment.py` 仅 import P2 `evidence_claim` + stdlib，无被禁 import；未触碰 `sqlite_store.py` / M4 / `freshness.py` 判定主链。
- P3 输出只写自身三表；`test_p3_does_not_write_event_or_m4` 断言评估库仅含 P2 6 表 + P3 3 表，**无** events / crawl_runs / M4 / run_meta 表。
- 未修改正式 DB、`current_run.json`、delivery pointer、`wu_national_project_leads.db`。
- 本阶段评估结果**不接入** Event 或 M4 推荐（v3 §3.8；任务 §三）。

## 九、Schema migration 验证

- `_ensure_schema()`：新建库完整 `CREATE`（含 `superseded_by`）；已存在 P2 库幂等建三表；若已有旧版 `fact_assessments` 缺 `superseded_by` 列，用**独立幂等 ALTER** 补齐。CREATE 与 ALTER 分开执行，避免对已存在表重复建表/重复主键报错。
- 迁移保留全部 P2 记录（测试 `test_existing_p2_db_incremental_upgrade` 验证 Upgrade 后 `discoveries` 计数与旧评估行保留）；重复执行幂等（`test_migration_idempotent`）。

## 十、未决 Owner Decision 清单（不得由 DP 定值）

| # | 未决项 | 位置 | 影响 |
|---|---|---|---|
| D1 | 各 predicate 的 `min_independent` 具体数值 | `confirmation_rules.min_independent` | 未配置时评估不判定 CONFIRMED 门槛达标；真实样本不足以统计 |
| D2 | 各 predicate 的 `max_age_days` 具体天数 | `predicate_tiers.max_age_days` | 未配置 → `freshness()` 返回显式 `undecided`，不静默用默认 TTL |
| D3 | confirmed_level 最终等级模型与业务含义 | 数值轴 | 当前仅按 v3 示意 0/1/2，最终分级待 Owner 在真实样本验证后确认 |
| D4 | Assessment supersession 双向/单向与"一旧对多新" | `fact_assessments.superseded_by` | 当前仅实现 v3 定义的后向单链接；是否保留前向、是否支持一旧对多新待 Owner |
| D5 | 其它门槛参数（样本无法支持者） | 配置表 | 交 Owner 决策 |

未决项**不阻塞** P3 机制的正确实施（机制全部落地、独立验证）；仅在 Owner 定值前，对应门槛/时效保持"未配置/undecided"显式状态，绝不伪造默认值。

## 十一、Git commit hash

- P3 主提交：`1f475a6` `feat: P3 fact assessment layer (read-only, immutable)`
- 报告哈希/同步状态回填提交：见第十二节提交后最终值。

## 十二、本地与 origin/master 同步状态

- 推送后本地 HEAD == `origin/master`，`git rev-list --left-right --count origin/master...HEAD` 为 `0	0`（见提交后最终确认）。

## 十三、未完成项与真实限制

1. **未接入 Event/M4**：P3 是只读评估视图，评估结果暂不写主链（符合 v3 §3.8；P4/P5 后再接）。
2. **未定门槛数值**：`min_independent` / `max_age_days` 留待 Owner（D1/D2），机制已就绪。
3. **supersession 仅后向单链**：多后续引用/前向关系列为 Owner Decision（D4），本阶段未扩展 schema。
4. **系统误判自动识别**：`system_reclassified` 通过调用方传入 reason 触发；P3 不自动区分"解析错误 vs 来源事实变化"（该区分归 P3 后续/字段级门槛，本阶段以显式 reason 表达）。

---

P3 完成。停止，等待 Owner 验收；不自行开始 P4 / P5，不将评估结果接入 Event 或 M4。

