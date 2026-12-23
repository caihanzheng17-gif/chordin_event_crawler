# P2 — Evidence Claim 持久化实施报告

- 日期：2026-12-11
- 设计依据：[历史架构实施方案](../architecture/ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md) v3 第 P2 章（§2.1–2.8）
- 前置：P1 Project Lead Lifecycle 已验收并推送（`b6fdaae`，后续 Owner 文档提交至 `0c5b4e9`）
- 范围：仅 P2；不实施 P3–P5
- Git：commit `1c88fb7`，已推送 `origin/master`（本地 == 远端，0/0）

---

## 一、已完成内容

### 1. 新模块 `chordins_core/pipeline/evidence_claim.py`（353 行）
独立只读旁路 Evidence Claim 持久化层，自有 `evidence_claims.db`，**不 import** Event / `sqlite_store` / M4 / Frozen Core，未接主链。

六个实体（严格按 v3 §2.3）：

| 表 | 职责 |
|---|---|
| `discoveries` | Discovery Identity：`discovery_id` PK（稳定身份 = source + 来源侧稳定键）；**不存 content_hash** |
| `discovery_versions` | 版本化内容：`(discovery_id, version_no)` PK，`content_hash` 只在此表 |
| `observations` | 每次实际运行追加，`obs_id` 自增，不覆盖历史 |
| `evidence_claims` | 不可变 Claim（确定性 `claim_id`；无 last_seen / is_withdrawn 可变列） |
| `claim_withdrawals` | 追加式撤回（含 UNIQUE 去重、`withdrawn_by`=LOCAL/EXPLICIT） |
| `claim_relations` | CORRECTS / SUPERSEDES 关系（含 reason；UNIQUE 幂等） |

### 2. 三概念严格分离（v3 §2.2 核心修订）
- **Identity** = 这条内容是谁：`source + discovery_id`，稳定，首次创建后幂等。
- **Version** = 某次修订的具体样子：内容 hash 变化 → `version_no = max+1` 新版本（旧版本保留）；内容不变 → 复用最新版本（不新建）。`content_hash` 仅存于 `discovery_versions`。
- **Observation** = 某次运行实际看到：每运行必追加；重复抓取绝不改写历史，也绝不产生重复 Identity/Claim。
- **不使用 `source_url + observed_at` 作为 Identity**：测试 `test_content_hash_only_on_version` 用 PRAGMA 验证 `discoveries` 表无 `content_hash` 列。

### 3. Claim 不可变规则（v3 §2.4）
- `claim_id = sha1(source|discovery_id|version_no|predicate|subject_uri)`，确定性、跨运行稳定 → 重复观察靠该键去重（`INSERT` 冲突则返回 `created=False`，仅追加 Observation）。
- `object_json / predicate / subject_uri / independence / derived_from` 写入后不可原地修改；无可变 last_seen / is_withdrawn 列。
- 同一公告多事实字段 → 生成**多条独立 Claim**（每谓词一条），`derived_from` 指向同一 `discovery_id`、`independence=DERIVED`（测试 `test_multifield_announcement_multiple_claims`）。

### 4. 纠错 / 事实变化 / 撤回（v3 §2.5）
- `CORRECTS`：来源自己改错 → 新版本新 Claim `CORRECTS` 旧 Claim；**保留新旧**及依据。
- `SUPERSEDES`：事实随时间合法演化 → 新 Claim `SUPERSEDES` 旧 Claim；**保留新旧**及依据。
- 两者均通过 `claim_relations` 表达，**不**仅"撤回旧+新建新"。
- `claim_withdrawals`：追加式；保留原 Claim；`withdrawn_by=LOCAL` 仅作用于**明确指向的来源/Claim**，不传播到其他来源 Claim（测试 `test_withdrawal_local_does_not_propagate`）；**不得**自动取消/修改 Event（P2 库无 events 表，测试 `test_withdrawal_never_affects_event`）。

### 5. 跨来源独立性（v3 §2.6 / 任务 §五）
- 不同来源对同谓词同值的陈述 = 独立 Claim（不同 `discovery_id` → 不同 `claim_id`），**绝不**因值相同合并来源证据（测试 `test_cross_source_same_value_stays_independent`）。
- 同源派生用 `derived_from` 表达，`INDEPENDENT` 时 `derived_from=NULL`（测试 `test_same_source_derived_keeps_derived_from`）。
- 数据库隔离：不假设任何跨库外键；本阶段**不建立正式 Event-Evidence 关联**。

### 6. P2 专项测试 `tests/test_evidence_claim_p2.py`（284 行，14 用例）
真实 SQLite 持久化（无 mock），每测试独立临时库 + Windows 安全清理（close→GC→rmtree，沿用 P1 约定）。覆盖任务 §六全部 14 项验收行为。

### 7. 真实样本隔离验证
用真实 `chordins_core/fixtures/wu_promotion/*.html` 内容在临时库（读模式）验证 v3 §2.7 五类场景：① 同公告重复抓取 → Identity 稳定、仅追加 Observation；② 多字段公告 → 多条 DERIVED Claim 共用同一 `discovery_id`；③ 不同来源同谓词同值 → 独立 Claim；④ 来源改版 → 新 version + `CORRECTS`、旧 Claim 保留；⑤ 来源撤回 → 追加 withdrawal（LOCAL）、P2 库无 events 表。全部通过。

---

## 二、全量测试结果

```
1880 passed, 3 skipped
```
- 3 个 skip 为既有 Windows 符号链接权限问题（`test_m4_s4_s2_read_current.py`、`test_render_m4_s3_current.py`、`test_v17_candidate_export_cli.py`），与 P2 无关（基线 1866 + P2 14 = 1880）。
- 无回归。

## 三、Frozen Core / 隔离核对

- 7 个 Frozen Core 文件（`models/event.py`、`pipeline/dedup.py`、`pipeline/identity.py`、`pipeline/event_diff.py`、`pipeline/event_lifecycle.py`、`pipeline/quality_flags.py`、`pipeline/validate.py`）工作树 **0 改动**（`git ls-files -m` = 空）。
- `evidence_claim.py` 无被禁 import；P2 库无 `events / crawl_runs` 等核心表。
- 未改动 Event V1.1 / Dedup / Identity / Lifecycle / Quality Flags / Validate / M4 / 正式 DB / current_run / delivery pointer。

## 四、Git 交付

- **commit**：`1c88fb7` — `feat: P2 evidence claim persistence layer`
- **仅含 2 个 P2 文件**（637 insertions）：
  - `chordins_core/pipeline/evidence_claim.py`
  - `tests/test_evidence_claim_p2.py`
- 提交前 `git diff --cached --check` 通过；未用 `git add . / -A`；未 force push；未覆盖/清理无关工作区变更。
- 推送：`0c5b4e9..1c88fb7 master -> master`，fast-forward。
- 同步状态：本地 `1c88fb7` == 远端 `origin/master`，0 ahead / 0 behind。
- 工作区保留未跟踪 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`（P1 设计稿，不属于本次提交，未打包，未动）。

---

## 五、未完成项与真实限制

1. **未做字段级门槛（P3）与事实确认（主链职责）**：P2 只记录"来源对某谓词的主张"及独立性，不判真伪。v3 §2.1 明确声明。
2. **系统误判**（非来源问题）不由 P2 处理：按 v3 §2.5 由 P3（`reason_kind` 重新评估）处理，P2 不新建来源 Claim 冒充来源纠错。
3. **无 CLI / 无消费方**：v3 §2.3「不新增 CLI（除非有消费方）」；本阶段仅持久化层 + 测试。
4. **既有真实运行产物到 Claim 的字段级映射未自动化**：v3 §2.7 标注的具体 sample 集"待真实样本确定后补充"；本次以真实 fixture 内容在临时库完成隔离验证，后续接入主链映射属 P3+。
5. **跨库关系无外键**：如需 Event-Evidence 关联，只能应用层校验；本阶段不建立（符合任务 §五）。
6. **UTM 备注**：提交过程曾有短暂网络重置，但推送最终成功（fast-forward），本地/远端已确认同步。

---

P2 完成。停止，等待 Owner 验收；不自行开始 P3。

