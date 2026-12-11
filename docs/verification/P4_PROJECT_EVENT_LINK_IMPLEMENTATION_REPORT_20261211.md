# P4 — Project Lead ↔ Event Many-to-Many 关联实施报告

- 日期：2026-12-11
- 设计依据：`ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md` v3 第 P4 章（§4.1–4.6）+ 任务授权书
- 前置：P1/P2/P3 已验收并推送；开工基线 `cc6aa11`（与 origin/master 同步，0/0）
- 范围：仅 P4；不实施 P5
- 工程规范：遵循 `docs/architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md`

---

## 一、实际模块、表、字段与职责

### 新模块 `chordins_core/pipeline/project_event_link.py`
跨 Project-Lead 库与 Evidence 库的关联协调器 `ProjectEventLinkStore(project_db_path, evidence_db_path)`。复用 P2 `EvidenceStore`（`get_claim` / `is_withdrawn`）做 Claim 校验；**未改动** P1/P2/P3 任何模块。

### 两张表（位于两个不同 SQLite 库，无跨库外键）

#### `candidate_links`（建在 **Project Lead 自有库**）
| 列 | 说明 |
|---|---|
| `id` | INTEGER PK AUTOINCREMENT |
| `project_key` | 项目稳定键 |
| `event_ref` | 候选场次引用，**可空 = 仅城市级线索** |
| `city` | 城市 |
| `relation` | 默认 `POSSIBLE` |
| `uncertain_reason` | 待核实原因（必填，如"仅城市+日期，无逐场锚点"） |
| `source_hint` | 来源线索（非 Claim，仅溯源） |
| `first_seen` / `last_seen` | 首次/最近观察 |
| UNIQUE `(project_key, city, event_ref, relation)` | 幂等 |

自然键幂等（含 `event_ref IS NULL` 的城市级线索去重，已修复 NULL 比较缺陷）。

#### `project_event_links`（建在 **Evidence 库**，v3 §4.4 推荐）
| 列 | 说明 |
|---|---|
| `project_key` | 应用层校验（非外键） |
| `event_ref` | 既有权威 Event 稳定引用（`ref_kind='event_id'`） |
| `ref_kind` | `event_id` |
| `evidence_claim_id` | 必填，指向有效归属 Claim（本地强键） |
| `relation` | 默认 `CONFIRMED` |
| `first_seen` / `last_seen` | 首次/最近观察 |
| PRIMARY KEY `(project_key, event_ref, evidence_claim_id)` | 幂等键 |

## 二、两类关系的判断边界

严格区分（v3 §4.1）：

- **STOP_CONFIRMED（场次身份确认）≠ Project Ownership（项目归属确认）**。城市有确认场次，**不自动**证明它属于某 Project Lead。
- `candidate_links` 只保存**未确认**候选（POSSIBLE，可含不确定性、可无 Event ID），**不要求 Claim**、**永不自动升级**。
- `project_event_links` 只保存**已由有效归属 Claim 支持**的正式关联（CONFIRMED）。
- 候选→正式的转换是"新证据下**重新建立**正式关联"（在 `project_event_links` 新增行），**不就地**把候选行打升级标记、不自动升级。

## 三、Claim 有效性校验机制（应用层，非跨库外键）

`validate_ownership_claim(evidence_claim_id, project_key, event_ref)` 五项校验：
1. Claim 存在；
2. Claim 未撤回（无 `claim_withdrawals`）；
3. Claim 未被 `CORRECTS`/`SUPERSEDES` 替代（不再为有效证据）；
4. **谓词确为归属语义**：仅 `project_ownership` 谓词（默认白名单）通过；`venue/artist/event_date/program/start_time/ticket_status/cancelled` 等普通事实谓词**一律拒绝**；
5. 主体一致性：`claim.subject_uri == event_ref` 且 `json.loads(claim.object_json) == project_key`。

任一不满足 → 拒绝建立正式关联并返回 reason。**绝不把普通场次事实 Claim 当归属 Claim**。

## 四、数据库归属与跨库处理

- `candidate_links` = 项目自有库（任务 §四明确）。
- `project_event_links` = Evidence 库（v3 §4.4 推荐，与 Claim 为存在前提、`evidence_claim_id` 本地强键天然契合，且复用 evidence 库连接基础设施）。v3 §4.4 将最终归属标为"待 Owner 决策"，任务 §四授权 DP 结合"与 Claim 证据关系紧密 + 复用 evidence 基础设施"确定最合适位置，故采用 evidence 库并如实记录该决策依据。
- **无跨 SQLite 外键**；`project_key` / `event_ref` 仅应用层校验；不复制 Claim 数据。

## 五、Migration 与幂等验证

- `_FORMAL_SCHEMA` / `_CANDIDATE_SCHEMA` 均幂等 `CREATE TABLE IF NOT EXISTS`；P4 只在两库**新增**自身表，不改 P1/P2/P3 既有表语义。
- 正式关系按 PK `(project_key, event_ref, evidence_claim_id)` 幂等；`first_seen` 保留；`last_seen` **仅在显式 `reconfirm=True`（真实再次观察）时刷新**，普通重复读/无变化抓取不刷新（测试 `test_repeat_formal_idempotent`）。
- `event_ref` 稳定引用，不因项目更新改写。
- 既有 32 个 Project Lead 无历史关联证据，**未伪造、未批量迁移**出正式关联；新正式关联仅由有效归属 Claim 写入。
- 测试 `test_migration_preserves_p1_p2_p3`：P1 `project_leads`、P2 Claim、P3 Assessment 在 P4 迁移后完整保留。

## 六、真实样本与隔离 fixture 的区别

按任务 §八：真实来源证据与测试 fixture **明确区分**。

- **真实来源证据**：`chordins_core/fixtures/wu_promotion/news_1436.html`（Gerstein 巡演，实证 STOP_CONFIRMED 城市：上海音乐厅 09-22 / 广州 星海音乐厅 09-24 / 深圳 venue=None）作为 discovery 来源；普通 `venue` 事实 Claim 来自此真实巡演内容。
- **隔离 fixture（明确标注）**：`source="fixture.ownership"` 的归属 Claim 供验证 `project_event_links` 机制——因为 P2 谓词词汇集**尚无可靠归属谓词**，直接用真实巡演事实谓词当归属会违反保守原则，故归属 Claim 标注为 fixture（见 Owner Decision D-OWN-1）。

真实样本结果（v3 §4.7）：
- STOP_CONFIRMED / venue 事实 → 全部只进 `candidate_links`，`project_event_links=0`（上海/广州/深圳 venue 均拒绝）。
- 明确标注的归属 Claim → gerstein→evt:上海、gerstein→evt:广州 建立正式关联。
- 多对多：evt:上海 同时属于 gerstein-tour 与 kissin-tour（2 个独立归属 Claim，来自不同 discovery）。
- 城市级线索（深圳 event_ref=None）允许候选，且 3 城市候选取重为 3（幂等）、不自动升级。

## 七、专项及全量测试结果

- **P4 专项** `tests/test_project_event_link_p4.py` — **13 passed**（真实 SQLite 隔离库，非 mock）。
- **全量** — **1915 passed, 3 skipped**（3 skip 为既有 Windows 符号链接权限问题：`test_m4_s4_s2_read_current.py`、`test_render_m4_s3_current.py`、`test_v17_candidate_export_cli.py`，与 P4 无关；基线 1902 + P4 13 = 1915，无回归）。

13 项验收行为覆盖（任务 §八）：STOP_CONFIRMED 无归属→仅候选；有效归属→正式；已撤回→拒绝；普通事实谓词→拒绝；一项目多 Event；一 Event 多项目；重复幂等；多 Claim 可追溯；仅城市线索→候选；候选不自动升级；迁移保 P1/P2/P3；重开一致；不建 Event/不写 M4/不改正式数据。

## 八、Frozen Core / Event / M4 隔离核对

- 7 个 Frozen Core 文件（`models/event.py`、`pipeline/dedup.py`、`pipeline/identity.py`、`pipeline/event_diff.py`、`pipeline/event_lifecycle.py`、`pipeline/quality_flags.py`、`pipeline/validate.py`）工作树 **0 改动**。
- `project_event_link.py` 仅 import P2 `evidence_claim` + stdlib，无被禁 import。
- 未触碰 `sqlite_store.py` / `recommend.py` / `recommendation_filter.py` / M4；未新增 Event。
- 测试 `test_p4_no_event_no_m4_no_formal` 断言两库均无 `events / crawl_runs / m4_recommendations / run_meta / recommendations` 表。
- 未修改正式 DB、`current_run.json`、delivery pointer、`wu_national_project_leads.db`；未接入或改变 M4 推荐。
- P1/P2/P3 模块工作树 0 改动。

## 九、Git commit hash 与 origin/master 同步状态

- P4 主提交：`ea6f897` `feat: P4 project lead <-> event many-to-many links`
- 报告哈希/同步回填提交：见提交后最终值。
- 推送后本地 HEAD == `origin/master`，`git rev-list --left-right --count origin/master...HEAD` 应为 `0	0`。

## 十、未决 Owner Decision 清单（不得隐瞒）

| # | 未决项 | 说明 |
|---|---|---|
| D-OWN-1 | **归属 Claim 谓词** | P2 v3 §2.3 谓词集（`event_date/venue/artist/ticket_status/cancelled/program/start_time`）**无可靠归属谓词**。P4 以 `project_ownership` 作为专属归属谓词（默认白名单唯一项），普通事实谓词一律拒绝。`project_ownership` 加入 P2 谓词词汇集的正式化、命名与语义，以及真实来源归属 Claim 的产出管道，需 Owner 决策确认后才能用真实来源证据建立正式归属关联。 |
| D-OWN-2 | `project_event_links` 最终归属库（Evidence vs Project） | v3 §4.4 标为待决策；本任务授权 DP 确定，P4 采用 evidence 库（与 Claim 为存在前提、复用 evidence 基础设施）。若 Owner 倾向项目库，需调整建表位置与本地/应用层校验角色。 |
| D-OWN-3 | 候选→正式转换后，原 `candidate_links` 保留 vs 置 `CONFIRMED` | v3 §4.5 标为待决策。P4 采取**保守方案：保留候选行作溯源，另行在 `project_event_links` 新增正式行**（不就地升级、不删候选）。 |

以上未决项**不阻塞** P4 机制（类型/关系/幂等/校验/多对多/隔离）的正确实现与验证；在 Owner 决策前，正式归属关联仅能由明确标注的 fixture 归属 Claim / 未来真实归属 Claim 建立，普通场次事实永远不会被误当作归属。

## 十一、未完成项与真实限制

1. **真实来源归属 Claim 还没有生产/采集管道**：P2 无归属谓词 → P4 正式关联暂不能由真实巡演事实 Claim 自动产生（须待 D-OWN-1 后由归属 Claim 支撑）。这是本阶段最显著的真实限制，如实记录。
2. **未接入 Event/M4**：P4 只建关联，不新增 Event、不改推荐（按任务红线）。
3. **跨库无外键**：`project_key`/`event_ref` 仅应用层校验（符合 v3 §4.4）。
4. **候选不自动升级**：候选→正式必须"新证据重新建立"，原候选不就地升级（保守方案，D-OWN-3）。

---

P4 完成。停止，等待 Owner Review；不自行开始 P5，不将 P4 结果接入 Event 或 M4 推荐主链。
