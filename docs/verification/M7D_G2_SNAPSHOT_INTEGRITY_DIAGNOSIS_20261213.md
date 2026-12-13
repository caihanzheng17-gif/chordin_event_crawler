# M7-D 补充：G2 快照完整性诊断报告（只读）

- 日期：2026-12-13
- 性质：**只读诊断**，不实施功能，不运行写正式数据 / current_run 的命令，不触发 M4 发布。
- 范围：沿现有链路追踪 Anticket Discovery 已确认具体场次如何进入正式采集、Event 生成与 M4 输入；重点：22454 / 22870 / 22869 / 22794。
- 交付：本报告（未提交，等待 Owner Review；不触碰 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`）。

---

## 一、链路与证据（逐项）

### 0. M4 输入快照的真相：Anticket 输入自 11-27 冻结至今

**核心证据**：仓库内 `M4_S3_RUNS/` 全部 9 个正式 delivery（12-01 → 12-10-145414，即 `current_run`）的 anticket 输入 NDJSON 为**同一文件**：

| M4 delivery | anticket 输入 run_id | run_meta 时间 | events | md5(前8) |
|---|---|---|---|---|
| 20261201-201121-900717 … 20261210-145414-247553（9 个 delivery） | `e5cde98b0c8640289a4c9ce79d211d6a` | **2026-11-27T20:28:08+08:00** | **5** | `2195d45f` |

- 该 anticket 输入来自 M6 正式交付（11-27，`M6_LEYOU_ANTICKET_FORMAL_DELIVERY_REPORT.md`）的验收运行 NDJSON，做城市归一化后作为正式输入。
- **11-27 之后没有任何正式 anticket 再采集**；这 5 条事件被 12-01→12-10 的所有 M4 delivery 原样沿用。
- `run_anticket --real` 的 12-12 验证（M7-B/C/D）均为**只读 scratch**（`._m7d_g1_real_run_20261213/` 等，被 `/._*` gitignore），**未进入正式输入与 M4**。

### 1. 四个目标的逐项追踪

| Program | 已知情况 | 在 11-27 anticket M4 输入中? | 在 12-10 current_run 推荐中? | 链状态 |
|---|---|---|---|---|
| **22454** 剧院魅影(0926) | 12-12 Discovery 出现；13 个真实 session 日期；NON_CLASSICAL | **否**（仅 5 条事件，无它） | 否 | 有真实 session 日期、可进 Event 流程，但**不在任何 M4 输入** |
| **22870** 大型原创歌剧《南迁》 | 12-12 Discovery 出现；2 个真实 session 日期；CLASSICAL | **否** | 否 | 有真实 session 日期、CLASSICAL，但**不在任何 M4 输入** |
| **22869** 灵魂摆渡(030527) | 12-12 Discovery 出现；3 个真实 session 日期；NON_CLASSICAL | **否** | 否 | 有真实 session 日期，但**不在任何 M4 输入** |
| **22794** 巴黎圣母院(020827) | 已存在于 11-27 anticket 输入；scope=None / NEEDS_CHECK | **是**（11-27 run） | **否**（被推荐门槛过滤） | 在输入但**未过门槛** |

### 2. Discovery → Event 实际证据

- 12-12 真实 Discovery（见 M7-B/C 报告）：22454/22870/22869 均在 Discovery catalogue，且 `fetch_session_dates` 返回**真实 session 日期**（非空枚举）。
- 12-13 受控真实运行（`._m7d_g1_real_run_20261213/out2.sqlite`，只读 scratch）确证三条都能生成 Event：
  - **22870 南迁**：`scope=CLASSICAL / status=VERIFIED / is_recommendable=1`（title 含「歌剧」触发 CLASSICAL_FORM_WORDS）
  - **22869 灵魂摆渡**：`scope=NON_CLASSICAL / status=VERIFIED / is_recommendable=0`
  - **22454 剧院魅影**：NON_CLASSICAL，因过去日期被 past-date gate 丢弃（22454 为 2026-09-29 场次，属过去）不入输出
- 这些 Event 仅存在于**临时 scratch**，未写入任何正式 M4 输入/推荐。

### 3. M4 输入生成机制

`scripts/run_m4_s3_recommendations.py` 与 `scripts/m4_s5_s1_publish_driver.py`：
- M4 输入通过 `--input source=evidence_level=path` **显式列举**指定 NDJSON；**不存在自动扫描新 Discovery 输出 / 自动前送**。
- `run_m4_s3_recommendations.py` 的默认输入只回落到两个**静态**旧 sample 目录（`.phase2_s3_run_…`/`.phase2_s6_run_…`），亦非自动接续。
- `m4_s5_s1_publish_driver.py` 的输入列表**硬编码**（如 5 个 11-17 NDJSON）。
- **结论**：M4 输入组装是**人工、显式、单发**的，无自动增量/定时机制。

### 4. 是否存在定期/增量/人工触发机制

仓库层面（`scripts/` + `chordins_core/` + 文档）**没有任何 daemon/scheduler/cron/周期采集**。`scripts/rebuild_sqlite.py` 明确：「Phase 1 has no daemon, no scheduler, and no auto-rerun」。`run_*` 均为手动单发 CLI。

**P6 Discovery Integration 编排器**（`run_p6_discovery_integration.py`）目前只处理 **wu/hkphil/tjyy8** 三源；**Anticket 未接入该编排器**，故 Anticket Discovery 也不会经 P6 Discovery Store 前送 Event/M4。

---

## 二、断点分类

| 项 | 断点分类 | 依据 |
|---|---|---|
| 22454 | **尚未触发后续正式采集**（更准确地：其 Discovery/session 数据未被任何正式采集产出为正式输入） | 12-12 Discovery 出现 → 但正式 anticket 输入仍为 11-27 5 条；无 11-27 后正式采集；M7-B/C 已记其「不在 12-10 输入（快照前瞻）」 |
| 22870 | **尚未触发后续正式采集 / 采集结果未进入正式输入**（同一断点） | 同上；虽真实运行能产出 CLASSICAL/VERIFIED，但未进正式输入；M4 输入自 11-27 冻结 |
| 22869 | **尚未触发后续正式采集**（同 22454） | 同上；NON_CLASSICAL 即使进入也不可推荐，但应进入采集流程 |
| 22794 | **分类门槛正确过滤**（非故障） | 已在 11-27 输入，但 `scope=None/NEEDS_CHECK` → 触发 `is_recommendable=VERIFIED∧CLASSICAL` 门槛正确过滤。**不是跨快照接续问题** |

**两类的区分（任务 §二要求）**：
- **22454/22870/22869 = 跨快照新增记录的正式采集接续断点**：主因是「11-27 后无正式 anticket 再采集」+「M4 输入自 11-27 冻结」。
- **22794 = 已有 Event 但分类未过推荐门槛**：已在 11-27 输入，仅因 scope=None 未过门槛，**不属于采集接续断点**。不得合并为同一种故障。

---

## 三、指认"为何 12-12 Discovery 结果未被消费"

1. **根因 A：没有再次正式采集**。Anticket 正式采集只发生在 11-27（M6 交付）。12-12 的 Discovery/真实运行皆为只读验证，产出在 gitignored scratch，未进入正式输入。
2. **根因 B：即使采集，M4 输入也需人工显式接入**。M4 输入是 `--input` 显式列举，无自动纳入新 NDJSON；需人工重跑 real 采集→归一化→作为 input 再跑 `run_m4_s3_recommendations`（或正式 publish）。
3. **根因 C：M4 快照冻结**。`current_run = 20261210-145414-247553`，其 anticket 输入为 11-27；9 个 delivery 全部沿用同一 anticket 文件。**不存在"时间窗口/快照冻结机制"这类自动机制**——冻结是"无人重采集 + 无人重接入"的结果，而非系统设计。

---

## 四、现有机制是否已具备自动接续能力

**否。** 当前没有任何自动接续：
- 无定时/增量采集；
- M4 输入人工显式列举；
- Anticket 未接入 P6 Discovery 编排器（无法经 Discovery Store 前送）。

**若有人工执行**下列步骤，链路可闭合（已具备能力，只是本次没触发）：
1. `run_anticket --real` 产出新 anticket NDJSON；
2. 按既有城市归一化机制做副本（参照 M6 交付：`上海市→上海`）；
3. 将该 NDJSON 作为 M4 `--input` 加入 `run_m4_s3_recommendations`（或正式 publish），生成新 delivery 并原子切换 `current_run`。

这一串**全部是人工步骤**，代码均已存在（M6 交付已验证），因此是「能力已有、无人触发/未编排」，而非能力缺失。22870 的真实运行已证明：一旦进入 M4 输入并过门槛，即为 CLASSICAL/VERIFIED 可推荐。

---

## 五、22794 的 scope=None：证据不足，还是可修复漏判？

- **根因**：11-27 anticket run 为 22794 保存的 **`program` 文本为空（len=0）且 `performers=None`**；`validate()` 要求 `music_scope ∈ ALL`，`classify(program_text, performer_text, title_text)` 因无正文/演出者文本、且 title「舞剧《巴黎圣母院》」中「舞剧」属 `GENERIC_FORM_WORDS`（**明确不据 title 单列 CLASSICAL**，见 `classify.py` M6：芭蕾/舞剧不升级 CLASSICAL 也不强制 NON_CLASSICAL）→ 得 None → `NEEDS_CHECK`。
- **这是"分类证据不足 + 分类器设计边界"并存，而非明确可修复的漏判**：
  - 不是「关键词漏了」——「舞剧」本就是设计上不升级为 CLASSICAL 的词；《巴黎圣母院》是弗拉明戈舞剧，归类为 CLASSICAL 本身需谨慎（它确实不是古典音乐会）。
  - 若将来采集到 program 正文（含具体古典曲目/作曲），`classify` 有能力据正文升级为 CLASSICAL/MIXED；但当前采集的正文为空。
  - **结论**：22794 当前 `scope=None/NECKS_CHECK` 是"正文未采集 + 舞剧 title 不升级"的结果，属「证据不足」而非「分类器明确漏判」。是否要把《巴黎圣母院》舞剧提升为 CLASSICAL 属于**产品分类口径决策**，不在本诊断内。

---

## 六、真正需要修改的最小环节（如确有必要）

> 本任务只读，下述仅为"若要实施"的最小环节评估（不实施）。

1. **正式 Anticket 再采集**（一次性/按需）：重跑 `run_anticket --real` 产出含 12-12 之后项目的新 NDJSON（22870、22869、22454 等真实 session 已可生成 Event）。——代码已存在，无需新代码。
2. **M4 输入接入**：将新 anticket NDJSON 经城市归一化后作为 `--input` 纳入新的 M4/delivery（人工，参照 M6 交付流程）。——无需新代码。
3. **（可选项）把 Anticket 接入 P6 Discovery 编排器**：使 Anticket Discovery 自动落 P5/P6 Discovery Store 并记录 CONCRETE_EVENT 握手，为"自动接续"打底。**这是一个新的集成环节**，超出本任务只读范围，需单独立项。
4. **（可选）采集合规提醒**：无定时器机制下，可考虑在采集流程/文档中显式记录"Anticket 自 11-27 后未再正式采集"，避免静默过期。——低成本，非代码。

## 七、不需要修改的部分及理由

- **`sources/anticket.py` / `run_anticket.py` 的 G1 修复（已做）**：已能让 Discovery 确认场次在**采集那一刻**保留为 Event；不影响"采集结果进入 M4 输入"这一后续接续断点。
- **推荐标准 / `recommend.py` / `recommendation_filter.py` / `classify.py`**：`is_recommendable=VERIFIED∧CLASSICAL` 与「舞剧不升级」是设计口径，非本次断点来源；不修改。
- **Frozen Core / Event V1.1 / M4**：未涉及，保持冻结。
- **P6/P5 组件**：与 Anticket 无现行接线，本次不扩展。

## 八、是否值得进入实施阶段（Owner 建议）

- **是的（高价值、低成本、无冻结改动）**：正式 anticket 再采集并接入一次新 M4 delivery，即可把 12-12 后出现的 22870（CLASSICAL/可推荐）等真实场次纳入正式链路——这是**确定性收益**，仅需按既有人工流程执行，无新代码、无冻结改动。
- 若要"自动接续"（每次 Discovery 自动前送），则需要把 Anticket 接入 P6 Discovery 编排器 + 引入调度——这是**新的长期基础设施**，超出本任务只读授权，建议单独评估后再立项。
- 22794 是否提升 CLASSICAL 属于**分类口径决策**，单独请 Owner 定夺，不应在采集接续任务里一并处理。

---

## 九、边界与合规

- 本诊断全程只读：未改任何 Python 代码、未改正式数据库、未运行写正式数据/current_run 的命令、未触发 M4 发布、未改 Frozen Core/Event V1.1/推荐标准、未新增 Adapter/数据库/架构层。
- 未创建长期基础设施；仅读既有 M4_S3_RUNS、M6 交付报告、git 历史、classify/validate/recommend/recommendation_filter 源码。
- 结论均有日志/快照/代码路径/数据库记录支持，未写入推测；对无法判断处明确标注。
- 本报告**未提交、未推送**，等待 Owner Review。
