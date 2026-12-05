# GLOBAL_ENGINEERING_STATUS_AUDIT（GSA-01 全局工程状态审计）

**审计类型：** 只读、全局工程状态盘点（GSA-01-R1 联合修订），跨 V1.0–V1.8、Runtime Data Layer Phase 1、Phase 2 全维度
**审计日期：** 2026-11-12（本修订版落盘日）
**审计准则：** 严格只读；证据分级（code-exists / test-passed / accepted / frozen / live-verified / product-usable）；无证据即标 `UNKNOWN`，不推测、不回填历史、不把历史报告结论当作当前磁盘状态。
**工程根（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**代码根（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**Git：** 工程无 git 仓库（既有冻结记录与本次实测 `git rev-parse` 均返回 non-repo）。差异与一致性以 **SHA-256 记录基线**为准。

> 本次（GSA-01-R1）允许新增/修改的文件仅有本报告与 `GLOBAL_PRODUCT_GAP_ANALYSIS.md`（与任务授权一致）。除生成这两份报告外，本次修订未修改任何生产代码、测试、fixture、NDJSON、SQLite、设计稿、报告或冻结记录。本任务**未执行全量测试**（仅做 pytest collect-only 只读核对），未启动任何真实网络采集。

---

## 0. 证据分级约定

本审计每条能力断言均标注证据等级（区分「代码存在 / 测试通过 / 被验收 / 被冻结 / 真实数据验证 / 可产品使用」）：

| 等级 | 含义 |
|---|---|
| `CODE` | 代码在磁盘上存在（文件路径+行号可查） |
| `TEST` | 存在并通过的测试（以既有冻结/验收/审计执行记录为证） |
| `ACCEPTED` | 有独立验收记录，状态 `ACCEPTED` / `READY_FOR_REVIEW` / `PASS` |
| `FROZEN` | 有正式冻结记录，冻结文件 SHA-256 与磁盘一致 |
| `LIVE` | 真实（在线/真实 HTML fixture）数据验证通过 |
| `PRODUCT` | 可作为产品功能直接使用（非仅验证） |
| `UNKNOWN` | 无证据支持，不推测 |

**The 判据（贯穿本报告的核心口径）：**
- **「冻结」（FROZEN）与「主链路」（INTEGRATED）是两个正交维度。** 一个文件被纳入 V1.3 Frozen Core 7 清单，只代表它被版本基线锁定、SHA 与 manifest 一致；**不代表它在任何运行主链路中被调用**。判断能力是否进入主链路，必须以「哪些模块 import 它、是否进入 `run_szyyt.py` 实际运行路径、真实运行是否产生可验证效果」为准（见 §4）。
- **「代码存在/被调用」不等于「在真实运行中产生效果」。** 身份生成、跨源候选匹配、真实记录合并是三个不同层次，必须分别判断（见 §3 与 §7 分层）。
- **历史测试结果 ≠ 当前重跑结果。** 本任务未执行全量测试；本文所有测试数字均标注为所在报告的「历史执行记录」，不冒充当前重跑。

---

## 1. 目录与规模总览（本轮实测）

| 项 | 实测值 | 证据 |
|---|---|---|
| 源码适配器 `sources/*.py` | 19 个文件（**18 个真实适配器** + `__init__.py`） | `ls chordin_event_crawler/sources/*.py`（本轮） |
| pipeline 模块 `pipeline/*.py` | 28 个模块（含 `__init__.py`） | `ls chordin_event_crawler/pipeline/`（本轮） |
| 测试文件 `tests/test_*.py` | 67 个 | `ls chordin_event_crawler/tests/test_*.py`（本轮） |
| 当前收集测试总数 | **1235 collected**（本轮 `pytest --collect-only -q`） | 收集数包含 1 个环境性 skip 测试 |
| 既有全量执行记录 | A2′ 冻结记录：**1234 passed / 1 skipped / 0 failed** | `H1-V2_A2P_FREEZE_RECORD.md` §3（历史执行，非本轮重跑） |
| 根目录 `*.md` 交付/报告 | ~100 份（设计、实施、验收、冻结、审计） | `ls *.md` |
| `scripts/` 工具脚本 | 29 个（smoke + CLI + 运维） | `ls scripts/` |

**测试计数演进（历史执行记录，非本轮重跑）：**
- V1.8-B1 冻结后审计（2026-11-04 实测）：**1147 passed / 1 skipped**（`V1.8-B1_POST_FREEZE_PHASE_AUDIT.md` §4）。
- H1-C1 冻结（2026-11-11）：**1218 passed / 1 skipped / 0 failed**（`PHASE2_H1_C1_FREEZE_RECORD.md` §9；1208 既有 + 10 新增 H1-C1）。
- H1-V2 A2′ 冻结（2026-11-12）：**1234 passed / 1 skipped / 0 failed**（`H1-V2_A2P_FREEZE_RECORD.md` §3；1218 + 16 新增 A2′）。
- 唯一 skip：`tests/test_v17_candidate_export_cli.py:330` symlink 创建在当前环境不允许（环境性，与本次无关）。

---

## 2. 版本演进主线（V1.0 → V1.8）

> 叙事依据：`README.md`、`V13_FREEZE_MANIFEST.md`、各版本 `*_REPORT.md`/`*_ACCEPTANCE.md`、`V1.8-B1_POST_FREEZE_PHASE_AUDIT.md`、`EVENT_SOURCE_COVERAGE_BASELINE_2026-11-05.md`。凡嵌套版本（如 V1.4-B2-S2）在正文给出引入的具体能力，不在此赘述。**专项阶段（Runtime Data Layer Phase 1 / Phase 2 S1–S6 / H1-C1 / H1-V2 A2′）独立于主版本线，见 §2.1。**

| 版本 | 主线内容 | 状态锚点 |
|---|---|---|
| **V1.0** | Event 20 字段冻结 schema（`models/event.py`）、管道雏形（normalize/classify/dedup/validate/session_split/build_event）、NCPA 单一源（抓取层为注入 seam） | `README.md`（V1-era：13 tests，NCPA-only）；`chordin-event-crawler` 记忆 |
| **V1.1** | 上海/北京 V1 扩充：多城适配器（SSO/SHOAC/上海音乐厅/乐游/王/Wu/Anticket/NCPA 日历/北京音乐厅/CNSO/CPO/北京旅游网）、共享 Discovery→normalize→session-split→classify→validate→lifecycle→dedup 管道。**测试范围（须分清）**：README 状态注「2026-09-19：528 tests」为**当日全量总数**（=497 V1.1 + 24 V1.2 质量层 + 7 溯源测试），**非纯 V1.1 数量**；纯 V1.1 基线约为 497，具体逐项拆分证据不足标 `UNKNOWN` | `BEIJING_V11_REPORT.md`、`BEIJING_V1_REPORT.md`；README 状态注（2026-09-19：528 tests，含 V1.2+溯源） |
| **V1.2** | 质量层 `pipeline/quality.py` + 溯源 `SOURCE_TRUST_MATRIX.md`；identity（P→F）雏形、`event_diff`、`event_lifecycle`、`quality_flags` | `V12_FINAL_QA.md`、`V13_FREEZE_MANIFEST.md`（V1.2 基线 620/620） |
| **V1.3** | **Frozen Core 7 文件基线**；旁路 lifecycle_v13 / event_transition / freshness / dedup_resolution / quality_v13（纯旁路能力层，未接入主 Pipeline） | `V13_FREEZE_MANIFEST.md`；`V13_REPORT.md`（664/664）；2026-11-12 本轮实测 **7/7 MATCH** |
| **V1.4** | 多城扩展 GZ/SZ（gso/xinghai/szyyt/szso/szbo/szdjy）、KAJIMOTO、venue 化 | V1.4-B1~B3 报告 |
| **V1.5** | Wu Promotion 广深、SZBO/SZDJY 适配器、跨源盘点（B4-S2/S3 只读）。**ACCEPTED/FROZEN 对象 = 三项交付**（B4-S1：Wu 广深；B5-S1：SZDJY；B5-S2：SZBO，各自 FROZEN），B4-S2/S3 为只读分析不冻结。**测试范围**：全量 901 = 853 基线 + 48 新增（Wu 18 + SZDJY 15 + SZBO 15）；`901 passed/0 failed/0 skipped` 为 V1.5 整体验收记录（历史执行） | `V1.5_OVERALL_FINAL_ACCEPTANCE.md` |
| **V1.6** | 只读候选索引 `candidate_index.py`、audit_log（NDJSON 溯源）、SZBO source_key 审计。**READY_FOR_REVIEW 对象 = candidate_index 实现**（未 FROZEN，负责人未批准）。**测试范围（时点）**：V1.6-B4 独立验收时 `test_v16_candidate_index.py` 17/17、全量 `985 passed / 1 failed`（该 1 失败为既有 xinghai 日期漂移，与 B4 无关，属历史时点快照；非当前状态） | `V1.6-B4_CANDIDATE_INDEX_INDEPENDENT_ACCEPTANCE_REVIEW.md` |
| **V1.7** | 跨语言桥接候选（bridge_candidate/artist_aliases）、候选导出 CLI（candidate_export） | V1.7 报告（B2/B4/B5，未整体 FROZEN） |
| **V1.8** | 候选审查工作流（review_log / review_history / review_summary / record_decision / decision_report，B0-S1/S1/S2/S3/S4） | `V1.8-B1_POST_FREEZE_PHASE_AUDIT.md`（S2/S3/S4/B0-S1 FROZEN；S1 仅 ACCEPTED 未冻结） |

### 2.1 专项阶段（与主版本线分离）

以下工作**不属于**V1.x 主版本新增能力，而是独立的工程阶段/专项修复，不得反向推断主版本已具备：

| 专项 | 内容 | 权威记录 | 状态 |
|---|---|---|---|
| **Runtime Data Layer Phase 1** | 架构提案 → SQLite 设计（修订 cc9de825→79883cee）→ 审查 N1-N4/E-1/E-2 → 实现 `sqlite_store.py` | `RUNTIME_DATA_LAYER_*.md`（12 份）；`sqlite_store.py` 现状 | 实现完成，**经 Phase 2 S2 单源实测**（设计最终验收 PASS_WITH_CONCERNS，N4 已 RESOLVED） |
| **Phase 2 S1** | 单源 E2E 设计（`run_szyyt.py` 三状态收尾、T1–T10） | `PHASE2_S1_SINGLE_SOURCE_E2E_DESIGN.md` | 设计 |
| **Phase 2 S2** | 单源 E2E 实施（`scripts/run_szyyt.py`） | `phase2-s2-single-source-e2e` 记忆 | 实现完成，待独立审查（未 FROZEN） |
| **Phase 2 S3** | 单次真实联网采集（szyyt，30 事件） | `PHASE2_S3_REAL_RUN_AUDIT_REPORT.md` | PASS_WITH_CONCERNS（仅单次，非产品级） |
| **Phase 2 S4** | 数据质量/推荐只读审计（定位 `szyyt._program` 双缺陷） | `PHASE2_S4_DATA_QUALITY_AND_RECOMMENDATION_AUDIT.md` | 只读诊断 → 触发 S5 |
| **Phase 2 S5** | `szyyt._program` 修复（冒号变体+多 `<strong>` 边界+占位/资金来源句清洗） | `PHASE2_S5_SZSO_PROGRAM_FREEZE_RECORD.md` | **FROZEN**（`szyyt.py`） |
| **Phase 2 S6** | 真实验证（szyyt 第二次真实采集，28 事件） | `PHASE2_S6_SZSO_PROGRAM_REALWORLD_VALIDATION_AUDIT_REPORT.md` | 审计 PASS（非冻结） |
| **Phase 2 H1-C1** | A1 占位免责句清洗 + C1 已登记席夫宣传句精确替换 | `PHASE2_H1_C1_FREEZE_RECORD.md` | **FROZEN**（`szyyt.py`） |
| **Phase 2 H1-V2 A2′** | 节目单块归一化相等去重（`_BULLET`/`_norm`/`_norm_eq`） | `H1-V2_A2P_FREEZE_RECORD.md` | **FROZEN**（`szyyt.py`） |

> **版本-输入文件核对（E8 关键修正）：** Phase 2 各阶段与 `sources/szyyt.py`（深圳音乐厅）的关系分两类：**代码修改阶段** = S5、H1-C1、H1-V2 A2′（修改 `szyyt.py` 的 `_program` 等并冻结）；**运行验证阶段** = S3、S6（真实采集运行，不修改代码）。S4 为只读审计（不修改、不运行）。记录/报告标题中的「SZSO program」指**深圳交响乐团（SZSO）乐季演出在深圳音乐厅 venue 下、经 szyyt 适配器被采集的页面节目单**——「SZSO」是内容归属，不是被修改的适配器文件名。独立的 `sources/szso.py`（深圳交响乐团官方站发现适配器，`source="szso"`）**未被任何 Phase 2 节目单阶段修改**。详见 §8。

---

## 3. 统一能力状态总表

> 综合状态四档：
> - **FROZEN** = 有正式冻结记录 + SHA-256 与磁盘一致。
> - **INTEGRATED** = 已实现、已被实际运行主链路/产品路径引用且可用，但无独立冻结记录（或非冻结对象）。
> - **PARTIAL** = 已实现且有证据，但存在声明在案的缺口（CONCERNS / 局部验证 / 仅单一源验证）或未达产品化。
> - **PENDING** = 有设计/计划但实现未完成或未验收，不推测已实现。
>
> **主链路（PRE 本表）** 指当前唯一可运行的单源主链路 `szyyt.crawl → build_event → audit_log → sqlite_store.rebuild`（`run_szyyt.py`，Phase 2 S2 实测）。**FROZEN 与主链路两列相互独立。**

| 能力名称 | 引入版本/阶段 | 代码位置 | 测试证据 | 冻结状态 | 主链路状态 | 当前限制 | 综合状态 |
|---|---|---|---|---|---|---|---|
| Event 20 字段冻结 schema | V1.0 (V1.3 Core) | `models/event.py` | 全量 | **FROZEN（V1.3 Core 7/7 MATCH，本轮实测）** | 主链路输入/输出（szyyt.build_event） | conductor/soloists 未单独可辨（README 明示，折叠进 program/performers） | **FROZEN** |
| dedup.make_event_id（**event_id 生成**） | V1.1 (V1.3 Core) | `pipeline/dedup.py:43` | `test_dedup*` | **FROZEN（V1.3 Core）** | **主链路实际调用**（`pipeline/build_event.py:84`、`sources/szyyt.py:372`） | 无（该函数被主链路引用） | **FROZEN** |
| identity（**P→F 稳定身份判定**） | V1.2 (V1.3 Core) | `pipeline/identity.py` | `test_v12_capabilities.py` | **FROZEN（V1.3 Core）** | **未接入主链路**（仅被测试引用，无任何 adapter/脚本 import） | 独立能力模块，非运行路径 | **FROZEN（但非主链）** |
| classify（MusicScope） | V1.0 | `pipeline/classify.py` | 全量 | 非冻结（无独立冻结记录） | **主链路引用**（szyyt.build_event:367、build_event.py） | S4 定位的 SZSO `：` 变体盲区已由 S5 修复（在 szyyt.py，见 §7 #1/#7 改为 RESOLVED）；`classify.py` 本身未改 | **INTEGRATED** |
| validate（DataStatus） | V1.0 (V1.3 Core) | `pipeline/validate.py` | 全量 | **FROZEN（V1.3 Core）** | 主链路 build_event 全程 | — | **FROZEN** |
| normalize（venue/time/collapse） | V1.0 | `pipeline/normalize.py` | 全量 | 非冻结 | build_event 主链路 | split_venue 曾误切「深圳音乐厅」（V1.4-B3-S2，adapter 层 pin 解决） | **INTEGRATED** |
| recommend（is_recommendable=VERIFIED∧CLASSICAL） | V1.2 | `pipeline/recommend.py` | 全量（含 S4/S6 审计引用） | 非冻结 | 主链路下游（推荐判定；`recommend.py:29-36`） | S4 定位的 program 缺失级联误排除已由 S5+S6 实证修复（见 §7 #1/#7） | **INTEGRATED** |
| **event_lifecycle / event_diff / quality_flags**（V1.3 Core 中 3 项） | V1.2 (V1.3 Core) | `pipeline/event_lifecycle.py`、`event_diff.py`、`quality_flags.py` | V1.3 QA 620 pass；V13 报告 | **FROZEN（V1.3 Core 7 文件含其 3）** | **未接入主链路**——仅被旁路模块引用（`event_transition.py`/`freshness.py`/`lifecycle_v13.py`/`quality_v13.py`） | FROZEN≠主链；见 §4 口径 | **FROZEN（但非主链）** |
| pipeline/lifecycle.apply_lifecycle（**V1.1 生命周期**） | V1.1 | `pipeline/lifecycle.py` | 全量 | 非冻结（V13 清单列为只读依赖） | **主链路实际调用**（`sources/szyyt.py:24,395` 及全部 18 适配器） | 主链路的生命周期效果来自此模块，**不是**冻结的 `event_lifecycle.py` | **INTEGRATED** |
| V1.3 五旁路（lifecycle_v13/event_transition/freshness/dedup_resolution/quality_v13） | V1.3 | `pipeline/*_v13.py`、`dedup_resolution.py` | `test_v13_*`（44 tests，664/664） | V1.3 Qwen 验收 PASS（非 FROZEN） | **旁路候选能力层，未接入主链路** | `dedup_resolution` 只报告 PROBABLE_DUPLICATE 不执行合并 | **PARTIAL** |
| **跨源候选匹配**（candidate_index） | V1.6-B4 | `pipeline/candidate_index.py` | `test_v16_candidate_index.py`（17） | READY_FOR_REVIEW（未 FROZEN） | **旁路**（仅被 bridge_candidate/candidate_export/审查工具引用） | EXACT_MATCH/PROBABLE_DUPLICATE 仅候选非合并；无真实历史 run NDJSON 验证 | **PARTIAL** |
| **跨语言桥接候选**（artist_aliases + bridge_candidate） | V1.7-B2 | `pipeline/artist_aliases.py`、`bridge_candidate.py`、`ALIAS_MAINTENANCE.md` | 27/9 tests | READY_FOR_INDEPENDENT_REVIEW（未 FROZEN） | **旁路候选** | 仅 Khatia 1 真实正例（V1.7-B3 VERIFIED_SAME_EVENT=1），不推定整体；EN/CN 桥接是否越界未决 | **PARTIAL** |
| candidate_export + 导出 CLI | V1.7-B4/B5 | `pipeline/candidate_export.py`、`scripts/export_candidates.py` | `test_v17_candidate_export_cli.py` | 有实现报告，无独立冻结 | 旁路工具 | 1 skip（symlink 环境性） | **PARTIAL** |
| review_log（B0-S1 冻结层） | V1.8-B0-S1 | `pipeline/review_log.py` | `test_v18_review_log.py`（19） | **FROZEN**（2026-11-04） | V1.8 审查链路基座（**次流程，非抓取主链**） | Windows 目录 fsync 不支持时 5A→5B 语义（ACCEPTED_LIMITATION） | **FROZEN** |
| review_history_view（S1） | V1.8-B1-S1 | `scripts/view_review_history.py` | `test_v18_review_history_view.py`（6） | **ACCEPTED 未冻结** | V1.8 审查链路 | S1 无正式冻结记录（明示未冻结） | **PARTIAL** |
| review_summary（S2） | V1.8-B1-S2 | `scripts/review_summary.py` | `test_v18_review_summary.py`（16 含 C1） | **FROZEN** | V1.8 审查链路 | C1=ACCEPTABLE_LIMITATION（S1/S2 全快照差异） | **FROZEN** |
| record_decision（S3） | V1.8-B1-S3 | `scripts/record_decision.py` | `test_v18_record_decision.py`（25） | **FROZEN** | V1.8 审查链路 | R2/R3/R4 ACCEPTED_LIMITATION（R1 已 RESOLVED） | **FROZEN** |
| decision_report（S4） | V1.8-B1-S4 | `scripts/decision_report.py` | `test_v18_decision_report.py`（19） | **FROZEN** | V1.8 审查链路 | 历史瞬时哈希不可重建（UNVERIFIED）；DECIDE→REVOKE E2E 缺失 | **FROZEN** |
| audit_log（NDJSON 溯源，**权威层**） | V1.6-B1/B2 → RDL P1 | `pipeline/audit_log.py` | `test_*audit*` + Phase 2 S2 E2E | 冻结（S2 冻结执行记录 §5 引用） | **主链路核心**（`run_szyyt.py:52,125`） | hash 规则覆盖 payload；source_key 可选 | **FROZEN / INTEGRATED** |
| sqlite_store（RDL P1 **可重建投影**） | RDL P1 → Phase 2 | `pipeline/sqlite_store.py` | Phase 2 S2 E2E（rebuild 调用） | 设计 SHA cc9de825→79883cee；实现经 Phase 2 S2 实测 | **主链路核心**（`run_szyyt.py:53,190`） | 仅 szyyt 单源实测；重建投影非权威（权威=NDJSON） | **INTEGRATED** |
| single-source E2E（run_szyyt.py 三状态收尾） | Phase 2 S2 | `scripts/run_szyyt.py` | T1–T10 离线全绿 + 1179 pass（Phase 2 S2 记录） | 实现完成待独立审查（未 FROZEN） | **当前唯一运行主链路** | 硬编码 szyyt；三状态覆盖完整 | **INTEGRATED**（单一 szyyt 源） |
| 真实采集验证（S3） | Phase 2 S3 | `run_szyyt.py` + NDJSON/SQLite | S3 真实采集 30 事件/14 可推荐 | PASS_WITH_CONCERNS（未 FROZEN） | 已验证真实数据产出 | 仅单次真实采集 | **PARTIAL**（单源真实数据，非产品级） |
| **SZYHT/SZSO program 提取修复**（S5，目标文件 `sources/szyyt.py`） | Phase 2 S5 | `sources/szyyt.py::_program`（159 行起） | `test_phase2_s5_szso_program.py`（14） | **FROZEN**（`szyyt.py` SHA `bf22b2e5…`） | Phase 2 单源链条（szyyt） | 分离兄弟 div 模板未覆盖（S5 §10 已知限制，非回归） | **FROZEN** |
| SZSO program 真实世界验证（S6，数据集 `szyyt`） | Phase 2 S6 | `sources/szyyt.py`（S5 修复版）+ 运行产物 | S6 审计（28 事件/28 program/22 CLASSICAL/22 recommendable） | 审计 PASS（非冻结）；由 S5 冻结记录固化 | 只读验证 szyyt 单源 | 程序提取噪声 4/28=14.3%（已登记 H1，S6 §5.2b） | **PARTIAL** |
| 节目块清洗 A1/C1（`szyyt._program`） | Phase 2 H1 | `sources/szyyt.py` | `test_phase2_h1c1_program_cleanup.py`（10） | **FROZEN**（`szyyt.py` SHA `eade58ac…`） | 主链路（szyyt）program 清洗 | C1 双 Tab 非字节重复块仍保留（转 A2′） | **FROZEN** |
| 节目块归一化相等去重 A2′（`szyyt._norm/_norm_eq/_program`） | Phase 2 H1-V2 | `sources/szyyt.py` | `test_phase2_a2p_program_dedup.py`（16） | **FROZEN**（`szyyt.py` SHA `6695ab97…`，**本轮实测磁盘一致**） | 主链路（szyyt）program 去重 | 不含子串/包含去重；12-25 维也纳未登记文案保留 | **FROZEN** |
| 真实 HTML 验收（翩跹琴舞/维也纳） | Phase 2 H1-V2 | `fixtures/szyyt/show_…html`（2 个真实捕获） | A2′ 真实 HTML 验收 PASS | 随 A2′ 冻结记录固化 | 证据 fixture | 写入前 SHA 载体为会话记录（冻结记录 §6 如实） | **FROZEN** |

### 3.1 18 个来源适配器成熟度（逐源，E4）

> 统一标准：`test`=有独立测试文件；`smoke`=有独立 smoke 脚本；`pipeline`=经 build_event/make_event_id 进入共享管道（本轮 grep 确认全部适配器均调用）；`live E2E`=有真实运行数据/存档运行记录；`runtime 主链`=接入 `run_szyyt.py` 式 runtime 入口（**当前仅 szyyt**）。
> **「进入 Runtime / live E2E」是比「代码存在/测试通过」更高的成熟度门槛，未实测的标 `NOT_VERIFIED`，不推测。**

| 适配器 | 城市 | 代码存在 | 独立测试 | smoke | 进 Pipeline | live E2E（真实运行存档） | Runtime 主链 | 综合成熟度 |
|---|---|---|---|---|---|---|---|---|
| `szyyt.py`（深圳音乐厅） | 深圳 | ✅ | ✅ `test_szyyt_adapter.py`+e2e（冻结） | ✅ | ✅ | ✅ **Phase 2 S3/S6 两次真实采集** | ✅ **唯一 Runtime 主链** | **最高（单源产品雏形）** |
| `ncpa.py` | 北京 | ✅ | ✅ | 无 | ✅ | ✅（2026-09 live 87/205 VERIFIED，日历） | ❌ | **PARTIAL（单源可用）** |
| `beijing_music_hall.py` | 北京 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09 live 5/8 VERIFIED） | ❌ | PARTIAL |
| `cnso.py` | 北京 | ✅ | ✅ | ✅ | ✅ | ✅（乐季翻页=0，节目 Discovery） | ❌ | PARTIAL（恒 NEEDS_CHECK） |
| `cpo.py` | 北京 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09 live；乐季空窗=0） | ❌ | PARTIAL |
| `beijing_tourism.py` | 北京 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09 live 48 VERIFIED/21 场馆） | ❌ | PARTIAL |
| `sso.py` | 上海 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09 曾有 live-busy） | ❌ | PARTIAL |
| `shoac.py` | 上海 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09） | ❌ | PARTIAL |
| `anticket.py` | 上海 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09） | ❌ | PARTIAL |
| `shanghai_music_hall.py` | 上海 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09/10 fixtures） | ❌ | PARTIAL |
| `leyou_shanghai.py` | 上海 | ✅ | ✅ | ✅ | ✅ | ✅（Discovery；部分无日期） | ❌ | PARTIAL |
| `wu_promotion.py` | 沪/广/深 | ✅ | ✅（+gzsz） | ✅ | ✅ | ✅（2026-10 live 3 事件） | ❌ | PARTIAL |
| `kajimoto.py` | 沪/京 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09 live；China=0） | ❌ | PARTIAL |
| `gso.py` | 广州 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09-21 live 29 场） | ❌ | PARTIAL |
| `xinghai.py` | 广州 | ✅ | ✅ | ✅ | ✅ | ✅（2026-09-21 live 57 upcoming） | ❌ | PARTIAL |
| `szso.py`（深圳交响乐团**官方站**） | 深圳 | ✅ | ✅ `test_szso_adapter.py` | ✅ | ✅ | ✅（2026-09-22 live 64 upcoming） | ❌ | **PARTIAL（独立源，非 S5/S6 修改对象）** |
| `szdjy.py` | 深圳 | ✅ | ✅ | ✅ | ✅ | ✅（2026-10-13 live 3 场） | ❌ | PARTIAL |
| `szbo.py` | 深圳 | ✅ | ✅ | ✅ | ✅ | ✅（2026-10-14 live 8 场） | ❌ | PARTIAL |

**成熟度结论（E4）：** 18 个适配器全部**代码存在 + 独立测试 + 进 Pipeline + 有历史 live smoke 快照**；但**只有 `szyyt` 同时具备「Runtime 主链接入 + 存档化真实运行（S3/S6）」**。其余 17 源的真实采集均为日期漂移的单次 live smoke 快照，**无 `run_szyyt.py` 式的持久化 Runtime 主链、无存档化 NDJSON/SQLite 运行产物**。因此**不得把「18 适配器」等同于「18 个可运行的 Runtime 来源」**——它们是 18 个可独立 smoke 的发现/解析适配器，Runtime 集成仅 szyyt 实证。

---

## 4. 主链路（单一事实路径）说明

当前工程事实上存在**一条可运行的单源 Runtime 主链路**（Phase 2 S2/S3/S6 建立并实测），其余能力为旁路/候选/审查工具层：

```
szyyt.crawl(home_html, fetcher, today)            sources/szyyt.py:408
  ├─ discover(home) → DiscoveredShow[]            szyyt.py:93        （首页卡片发现）
  └─ for show: parse_detail(detail_html, url)     szyyt.py:308
        ├─ _program(html)                          szyyt.py:159    （S5 + A1/C1 + A2′ 清洗/去重）
        └─ build_event(show, fetched_at)           szyyt.py:364
              ├─ make_event_id(...)                szyyt.py:372    （身份生成，FROZEN）
              ├─ classify.classify(...)            szyyt.py:367
              ├─ validate(event)                   szyyt.py
              └─ apply_lifecycle(event,...)        szyyt.py:395    （pipeline/lifecycle.py，V1.1）
scripts/run_szyyt.py                              （Phase 2 S2 E2E 入口）
  ├─ audit_log.start("szyyt", …)                → 追加 header + fsync（audit_log.py，权威）
  ├─ handle.append_event(event, …)              → 逐事件追加 NDJSON
  ├─ handle.finish(outcome, …) / abort_close()  → run_meta 三状态收尾
  └─ sqlite_store.rebuild(audit_dir, out_db)     → NDJSON → 三表 SQLite 投影
```

**关键口径（E3 / E8）：**
- **权威层 = NDJSON（audit_log），可 replay；SQLite 是可重建投影**（RDL 架构 D-2 原则），非权威、非唯一来源。
- **主链路的生命周期效果来自 `pipeline/lifecycle.py:apply_lifecycle`（V1.1 模块，szyyt.py:395 调用），而 NOT 冻结的 `event_lifecycle.py`。** 冻结的 `event_lifecycle`/`event_diff`/`quality_flags` 三模块**未被主链路调用**——它们只被旁路模块（event_transition/freshness/lifecycle_v13/quality_v13）引用。**因此：FROZEN（在 7 文件清单）≠ 主链路集成。**
- **主链路的身份生成直接调用 `dedup.make_event_id`（szyyt.py:372 / build_event.py:84），而 NOT `identity.py`。** `identity.py`（FROZEN）是独立能力模块，未被主链路、任何 adapter、任何脚本 import（仅被测试引用）。
- **旁路层：** candidate_index、bridge_candidate/artist_aliases、candidate_export、V1.3 五旁路——均有实现与测试，但**不接入主链路**。
- **V1.8 审查工具层：** review_log/review_history/review_summary/record_decision/decision_report——独立 CLI + 冻结，面向「候选导出→人工审查→决策记录」的**次流程**，不参与抓取主链路。

---

## 5. 冻结状态汇总（本轮可核验的权威冻结基座）

| 冻结基座 | 权威记录 | 本轮核验 |
|---|---|---|
| **V1.3 Frozen Core 7 文件** | `V13_FREEZE_MANIFEST.md` | **7/7 MATCH**（本轮实测 SHA 与清单逐项一致） |
| 冻结对象限 7 文件 | `V13_FREEZE_MANIFEST.md` §2 | 确认：`normalize`/`classify`/`recommend` **不在** 7 项冻结对象内（E1 核实） |
| **V1.8 B0-S1**（review_log） | `V1.8-B0-S1_FINAL_ACCEPTANCE_AND_FREEZE_RECORD.md` | 冻结记录一致（POST_FREEZE §3.2） |
| **V1.8 S2/S3/S4**（review_summary/record_decision/decision_report） | 各 `*_FREEZE_RECORD.md` | 全部 MATCH（POST_FREEZE §3.2/3.3） |
| **V1.8 S1** | 无冻结记录 | **ACCEPTED 未冻结**（确认） |
| **Phase 2 S5**（obj=`sources/szyyt.py`） | `PHASE2_S5_SZSO_PROGRAM_FREEZE_RECORD.md` | 冻结对象 SHA=`bf22b2e5…`（记录为准） |
| **Phase 2 H1-C1**（obj=`sources/szyyt.py`） | `PHASE2_H1_C1_FREEZE_RECORD.md` | 修改后 SHA=`eade58ac…` |
| **Phase 2 H1-V2 A2′**（obj=`sources/szyyt.py`） | `H1-V2_A2P_FREEZE_RECORD.md` | **FROZEN，SHA=`6695ab97…`（本轮实测磁盘一致）** |

> **审计发现（非缺陷）：** `V1.8-B1_PHASE_OVERVIEW_AUDIT.md` 的 S2 状态一栏已过期（写于 S2 验收/冻结之前，仍记 NOT_FROZEN）。此为文档时序陈旧，以冻结记录为准——记录于 `V1.8-B1_POST_FREEZE_PHASE_AUDIT.md` §2.1/§7.1，未修复、未伪造。

---

## 6. 全量测试现状（本轮口径）

| 项 | 数值 | 证据 |
|---|---|---|
| 全量收集 | **1235 tests** | 本轮 `pytest tests --collect-only -q`（工程内） |
| A2′ 冻结记录全量执行 | **1234 passed / 1 skipped / 0 failed** | `H1-V2_A2P_FREEZE_RECORD.md` §3（基线 1218 → 净 +16 A2′；**历史执行，非本轮重跑**） |
| H1-C1 冻结记录全量执行 | **1218 passed / 1 skipped / 0 failed** | `PHASE2_H1_C1_FREEZE_RECORD.md` §9（1208 + 10） |
| V1.8-B1 冻结后审计全量执行 | **1147 passed / 1 skipped / 0 failed** | `V1.8-B1_POST_FREEZE_PHASE_AUDIT.md` §4（历史实测） |
| 唯一 skip | `tests/test_v17_candidate_export_cli.py:330` symlink 环境性跳过 | 冻结记录 §3、POST_FREEZE §4 |
| Phase 2 S2 定向 | T1–T10 全绿、1179 pass | `phase2-s2-single-source-e2e` 记忆 / Phase 2 S2 报告 |
| V1.8 定向（联合） | 41 / 85 pass（POST_FREEZE §4，2026-11-04 实测） | POST_FREEZE §4 |

> **明确声明（E5）：** 本文的「1234 passed」等是 A2′ 等记录的**历史执行结果**，**本修订任务未执行全量测试**，仅做 collect-only 只读核对（1235 collected）。若需当前全量执行结果，须由独立方在授权下重跑并落档。

---

## 7. 已知问题与限制（证据分级，含状态更新）

> 状态更新原则：**已经修复并冻结的问题不得继续列为当前待修复缺陷。** S4 定位的 SZSO `：` 变体盲区已由 S5 修复并冻结（在 `sources/szyyt.py`），故原 #1/#7 从 OPEN 改为 **RESOLVED（FROZEN）**。

| # | 事项 | 证据等级 | 状态 | 事实 |
|---|---|---|---|---|
| 1 | S4 发现：szyyt `_program` 正则不匹配 SZSO 页 `演出曲目：`（全角冒号）且前瞻在内部 `<strong>` 截断 → program 缺失级联 NEEDS_CHECK 误排除推荐 | TEST/LIVE（S4 部分） | **RESOLVED/FROZEN（S5 于 `sources/szyyt.py` 修复并冻结；S6 真实验证 28/28 program、NEEDS_CHECK 10→0）** | `PHASE2_S4_…AUDIT.md`；`PHASE2_S5_…FREEZE_RECORD.md`；`PHASE2_S6_…REPORT.md`。**产品层不得再列为未决缺陷**（见 Gap 报告 G2） |
| 2 | 跨源真实正样本极少（Khatia 广州/星海仍唯一 VERIFIED_SAME_EVENT=1） | LIVE | `OPEN`（样本限制） | `V1.7-B3` 报告：VERIFIED_SAME_EVENT=1、POSSIBLE_OVERLAP=4、VERIFIED_DIFFERENT=4 |
| 3 | 无 Git 仓库，无从属版本控制 diff | 实测 | `ACCEPTED_LIMITATION`（工程治理项，非产品缺陷，见 Gap G6） | 全仓库多处披露 |
| 4 | 历史/瞬时 SHA 无法独立重建（多处） | 文档 | `UNVERIFIED`（证据缺口） | 冻结记录 §8/§9 普遍披露 |
| 5 | V1.8 S1 未冻结；C1 为 ACCEPTABLE_LIMITATION | FROZEN 记录 | `ACCEPTED_LIMITATION` | POST_FREEZE §7.2/7.3 |
| 6 | RDL Phase 1 SQLite PK NULL 设计依据曾错误（N4） | 设计审查 | `RESOLVED`（最小修正 cc9de825→79883cee） | `RUNTIME_DATA_LAYER_PHASE1_N4_FINAL_CORRECTION_REPORT.md` |
| 7 | classify 对 SZSO 页节目单 `：` 变体识别盲区（与 #1 同源） | TEST | **RESOLVED/FROZEN（S5 修复 szyyt.py 后，S6 中 scope None 10→0）** | S4 → S5 → S6；`classify.py` 本身未改（修复在提取层） |
| 8 | 12-25 维也纳未登记宣传文案保留（C1 外） | LIVE/TEST | `OPEN`（待负责人决定是否登记为 C1 目标句） | H1-C1 冻结记录 §7 |
| 9 | 单源 Runtime E2E 仅 szyyt 实测；其余 17 源未接入同一条主链路收尾 | CODE/TEST | `OPEN`（扩展待定；未授权实施） | `run_szyyt.py` 为 szyyt 专用；见 Gap G1/G4 |
| 10 | S6 程序提取噪声 4/28=14.3%（席夫 I/II 双 Tab 重复 + 占位/宣传混入；12-19/12-27 尾部残留占位） | LIVE | **OPEN**（H1-C1 已清 A1/C1 占位与已登记宣传句；双 Tab 重复由 A2′ 归一化相等去重部分解决；席夫双 Tab 根因未完全确认） | S6 §5.2b；H1-C1 §7；A2′ 记录 |
| 11 | szyyt 采集为首页精选送达，DISCOVERY=PARTIAL；非全馆 index | LIVE | `OPEN`（覆盖限制，非缺陷） | S3/S4/S6 如实披露 |
| 12 | 跨源去重、跨语言桥接、候选导出均未并入主链（旁路/次流程） | CODE/TEST | `OPEN`（集成待定，见 Gap G3/G5） | V1.6/V1.7 记录 |

---

## 8. 来源与适配器身份核对（E8 专项）

| 问 | 核实结果（文件路径/函数/调用链/报告） |
|---|---|
| `sources/szyyt.py` 的实际职责 | **深圳音乐厅**官方 SSR venue/票务源（`SOURCE_NAME="szyyt"`、`CITY="深圳"`、`CANONICAL_VENUE="深圳音乐厅"`，szyyt.py:28-31）。首页发现（`discover` :93）+ 详情解析（`parse_detail` :308）+ `_program` 节目单提取（:159）+ 事件构建（`build_event` :364）。**Phase 2 全部节目单阶段的修改对象。** |
| `sources/szso.py` 是否存在及其职责 | **存在**。深圳交响乐团（SZSO）**官方站**发现适配器（`source="szso"`，SSR Struts2，sso.org.cn）。职责为乐团官方归档/乐季 discovery + 详情解析，`venue` 固定为深圳音乐厅（Adapter 层 pin）。**与 S5/S6/H1-C1/A2′ 无关——未被任何 Phase 2 节目单阶段修改。** |
| **S5 修改** 的文件；**S3/S6 运行** 的源 | **修改阶段（S5/H1-C1/A2′）**：`sources/szyyt.py`（S5 仅 `_program`，S5 报告 §3/§4 diff 明文）。**运行验证阶段（S3/S6）**：S3/S6 均为真实采集运行，**不修改代码**（S3 报告 §236「未修改任何代码/测试/Frozen Core」、S6 报告「未修改任何 Python 代码」）；S6 以 `python scripts/run_szyyt.py …` 运行，数据源 `szyyt`（深圳音乐厅），作用于 S5 修复版 `szyyt.py`。冻结记录冻结对象是 `szyyt.py`。 |
| H1-C1、H1-V2 A2′ 实际修改的文件 | **`sources/szyyt.py`**（A1 placeholder 正则 szyyt.py:157、C1 宣传句 szyyt.py:164、A2′ `_BULLET`/`_norm`/`_norm_eq`/`_program`）。H1-C1 冻结记录 §1/§5/§6、A2′ 冻结记录 §1 明文。 |
| `scripts/run_szyyt.py` 实际导入/调用的模块 | `from pipeline import audit_log`（:52）、`from pipeline import sqlite_store`（:53）、`from sources import szyyt`（:54）。调用链：`szyyt.crawl` → `audit_log.start/append_event/finish/abort_close` → `sqlite_store.rebuild`（:190）。**未 import `identity.py` / `event_lifecycle.py` / `event_diff.py` / `quality_flags.py` / candidate 系列。** |

**结论（E8）：** 所有报告标题中的「SZSO program」指的是 szyyt（深圳音乐厅）数据集内、SZSO 乐季演出的节目单——**内容归属，非被修改的文件名**。阶段与文件的关系分两类：**代码修改阶段**（S5/H1-C1/H1-V2 A2′）修改 `sources/szyyt.py`；**运行验证阶段**（S3/S6）以真实采集运行 szyyt 适配器、**不修改代码**。独立适配器 `sources/szso.py` 不在 Phase 2 节目单工作范围内。

---

## 9. 证据冲突与 UNKNOWN 显式清单

| 证据点 | 冲突/未知 | 处理 |
|---|---|---|
| Phase 2 节目单阶段「SZSO program」的输入文件 | 报告标题写「SZSO」，易误读为 `szso.py`；实际全部在 `sources/szyyt.py` | **已核实并修正（§8）**。S5/S6/H1-C1/A2′ 五份权威记录均以 `szyyt.py` 为对象。 |
| V1.1 纯测试数量 | README「528 tests」为 2026-09-19 当日总数（含 V1.2+溯源），非纯 V1.1；纯 V1.1 数无逐项拆分记录 | 标 `UNKNOWN`（纯 V1.1 精确数量证据不足），当作约 497（README 拆分明示）；不捏造精确值。 |
| RDL Phase 1 是否实现 | 早期最终验收（2026-11-05 早）称「未实施」；但 `sqlite_store.py` 磁盘时间戳 2026-11-05 21:21，Phase 2 S2（11-06）实测调用 `sqlite_store.rebuild` | 判定：**设计最终验收在先，实现随后完成（11-05 夜），并经 Phase 2 S2 E2E 实测**。早期验收的「未实施」为当时真实快照，非当前状态。 |
| `V1.8-B1_PHASE_OVERVIEW_AUDIT.md` S2 状态 | 与后续 S2 冻结记录矛盾（写于冻结前） | 文档时序陈旧，以冻结记录为准（POST_FREEZE §2.1）。 |
| 当前全量测试结果 | 本任务仅收集数（1235 collected）；1234 passed 为 A2′ 历史记录 | 标「历史执行」而非「本轮重跑」（§6）。 |
| 各源实时覆盖 | 18 源 live E2E 均为日期漂移的单次 smoke 快照 | 标「历史 live smoke」，非当前实时；Runtime 主链仅 szyyt 实证（§3.1）。 |
| 跨源去重有效性 | 真实正样本仅 1 例 | 分层（身份生成/稳定身份/跨源候选/真实合并），仅标「局部验证」（E2/G3）。 |
| Phase 2 S3 采集 | 30 事件/14 可推荐，仅一次真实采集 | 标「单次真实采集」，非普遍结论。 |

---

## 10. 结论：工程阶段判断

**综合判断：工程处于「多维度能力齐备、但尚未收敛为统一产品化主线」的阶段；当前唯一可重复运行的 Runtime 主链是 szyyt 单源。**

- **成熟且被冻结的能力（产品可用性高）：**
  1. **事件模型 + 数据通路骨干**（Event schema / validate / classify / normalize / recommend；identity/dedup/event_lifecycle/event_diff/quality_flags 为 V1.3 Frozen Core 7/7 MATCH，本轮实测）。**注意：其中 identity、event_lifecycle、event_diff、quality_flags 为 FROZEN 但非主链调用；主链实际调用的是 dedup.make_event_id 与 pipeline/lifecycle.py。**
  2. **单源 Runtime E2E 数据采集链路**（szyyt → NDJSON → SQLite），Phase 2 S2/S3/S6 真实运行并产出有效数据（S3 30 事件、S6 28 事件）。
  3. **节目单质量清洗 S5+A1/C1+A2′**（szyyt，真实 HTML 验收通过并冻结）——S4 定位的节目单提取缺陷已修复。
  4. **审查决策工具链 V1.8**（review_log / review_summary / record_decision / decision_report，B0-S1/S2/S3/S4 已冻结；S1 ACCEPTED 未冻结）。
  5. **多城多源适配器**（18 源，每源独立测试 + 历史 live smoke），已覆盖上海/北京/广州/深圳核心场馆与主办方——但**仅 szyyt 接入 Runtime 主链**。

- **仅局部/旁路验证的能力（不可直接当产品 Runtime 用）：**
  1. **跨源身份/去重/桥接**（candidate_index、bridge_candidate、identity.py）——有实现有测试，但真实正样本仅 1 例、未并入主链、未冻结。
  2. **旁路质量/生命周期层**（V1.3 五旁路、event_lifecycle/event_diff/quality_flags）——存在、验收过，但非主链默认路径。
  3. **导出 CLI（candidate_export/export_candidates）**——实现存在，含环境性 skip，未冻结。
  4. **SQLite 数据层**——设计已最终验收（PASS_WITH_CONCERNS），实现仅经 szyyt 单源 E2E 实测（非全量验收，非多源）。
  5. **推荐有效性**——存在 recommend.is_recommendable 判定；S4 暴露的 program 缺失级联误排除已由 S5/S6 实证修复（单源 szyyt），但**多源节目单质量尚未逐源验证**（不得外推）。

**应当停止重复投入的**：
- 重复「只读审计但不动分析链」的报告轮次（S3/S4/S6/H1 已完成大量只读审计并定位同一批局部问题；继续堆叠只读审计而不落地修复边际收益递减）。
- 无 Git 环境下重复做「手工 SHA 基线核对」——应转向版本控制或至少自动化哈希断言（独立工程治理项，见 Gap G6）。
- 继续为已冻结基座重复新增旁路候选（如再叠 candidate 机制）而未并入主链。

> **完整的产品主线判断见 `GLOBAL_PRODUCT_GAP_ANALYSIS.md`（第三阶段重判）。**

---

*本报告仅记录实证状态，不代负责人做技术/产品决策。所有「应停止/应投入」为基于证据的建议，非冻结结论。所有测试数字标注为历史执行记录，本任务未执行全量测试。*
