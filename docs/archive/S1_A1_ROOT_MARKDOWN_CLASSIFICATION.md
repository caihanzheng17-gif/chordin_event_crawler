# S1-A1 根目录 Markdown 文档分类清单（首次 Git 提交准备）

- 任务：对仓库根目录全部 Markdown 文档按 Git 首次提交口径分类
- 分类方式：**只读清单 + 人工复核待审**，未改动/未删除/未重命名任何既有文件，未创建 `.gitignore`，未执行 `git init` 或提交
- 数据口径：根目录 `*.md` 实际 **310** 个文件（任务描述写 307，实测 310，差异为任务计数口径之外新增/命名差异，需人工确认）
- 环境口径：Windows 路径存在绝对路径与大小写变体，扫描同时覆盖 `<HOME>` 与大小写变体两种形式，检出 89 个文件含绝对路径

---

## 1. 分类规则

| 类别 | 含义 | Git 建议 |
|------|------|----------|
| **A** | 核心规范（设计 / 方案 / 路线图 / 架构 / 规范文档，当前仍具权威性的第一方正文） | **纳入 Git** |
| **B** | 长期决策记录（FREEZE / ACCEPTANCE / DECISION 等不可变审计记录，反映既定决策） | **纳入 Git** |
| **C** | 重要阶段报告（阶段收尾 / 实施报告 / 正式交付 / 精选审计，具有长期参考价值） | **选择性纳入 Git** |
| **D** | 历史运行报告（真实运行 / 预检 / 复验 / 专项调查 / 一次性验证，属过程证据） | **独立归档，不进 Git** |
| **E** | 临时 / 草稿 / 重复（已被后续版本取代的旧文档） | **排除，不进 Git** |
| **REVIEW** | 待人工复核（无法仅凭文件名/内容可靠判类，不做单方面决定） | 需人工审定 |

分类依据：文件名语义为主，辅以文档 H1 标题与内容特征；对自动判定的争议项已人工校正并标记。

---

## 2. 统计结果（310 个文件）

| 类别 | 数量 | 占比 |
|------|-----:|-----:|
| A 核心规范 | 34 | 11.0% |
| B 长期决策 | 39 | 12.6% |
| C 阶段报告（精选） | 80 | 25.8% |
| D 历史运行报告 | 154 | 49.7% |
| E 临时/重复 | 2 | 0.6% |
| REVIEW 待审 | 1 | 0.3% |
| **合计** | **310** | 100% |

---

## 3. 逐文件分类清单

路径均为根目录下文件名（`chordin_event_crawler/`）。标题为文件内首个 H1（若可解析）。

### 3.1 A — 核心规范（34，纳入 Git）

| 文件 | 类别 | Git | 理由 |
|------|:---:|:---:|------|
| BJ_SH_S14_PRODUCT_REQUIREMENTS_AND_TECHNICAL_DESIGN.md | A | 纳入 | 产品需求+技术设计主文档 |
| M4_S1_MINIMAL_RECOMMENDATION_READ_PATH_DESIGN.md | A | 纳入 | 最小推荐读路径设计 |
| M4_S3_S0_PRODUCT_RECOMMENDATION_SEMANTICS_DESIGN.md | A | 纳入 | 推荐语义设计 |
| M4_S4_S0_RECOMMENDATION_CONSUMPTION_AUDIT.md | A | 纳入 | 推荐消费侧审计规范 |
| M4_S4_S1_CURRENT_RECOMMENDATIONS_DELIVERY_DESIGN.md | A | 纳入 | 当前推荐交付设计 |
| M4_S4_S2_S0_READ_CONSUMPTION_AUDIT.md | A | 纳入 | 读消费审计 |
| M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md | A | 纳入 | 读消费设计 |
| M4_S5_S0_NEXT_PHASE_INVESTIGATION.md | A | 纳入 | 下一阶段调查（方向性） |
| M4_S5_S1_REAL_PUBLISH_CONSUME_DESIGN.md | A | 纳入 | 真实发布/消费设计 |
| M4_S5_S2_S0_READ_ONLY_DISPLAY_INVESTIGATION.md | A | 纳入 | 只读展示调研 |
| M4_S5_S2_S1_READ_ONLY_RENDERER_DESIGN.md | A | 纳入 | 只读渲染器设计 |
| M5_S1_S0_ACTIONABLE_FIELDS_DESIGN.md | A | 纳入 | 可行动字段设计 |
| M5_S1_S2_FROZEN_TEST_BOUNDARY_REVIEW.md | A | 纳入 | Frozen 测试边界审查 |
| M5_S2_S0_CROSS_SOURCE_IDENTITY_VALIDATION.md | A | 纳入 | 跨源身份验证设计 |
| M5_S2_S1_S0_SAME_EVENT_HINT_DESIGN.md | A | 纳入 | 同场提示设计 |
| M5_S2_S2_DISPLAY_INTEGRATION_DESIGN.md | A | 纳入 | 展示集成设计 |
| M7_SHOAC_INDEPENDENT_AUDIT_AND_CROSS_SOURCE_MATCHING_DESIGN.md | A | 纳入 | 东艺独立审查+跨源匹配设计 |
| M7_WU_RELATED_SOURCE_DESIGN_REVIEW.md | A | 纳入 | 吴氏相关源设计审查 |
| PHASE2_H1_SZSO_PROGRAM_CLEANUP_DESIGN.md | A | 纳入 | 深交 program 清洗设计 |
| PHASE2_S1_SINGLE_SOURCE_E2E_DESIGN.md | A | 纳入 | 单源端到端设计 |
| PHASE2_S3_READ_ONLY_AUDIT_PROPOSAL.md | A | 纳入 | 只读审计提案 |
| S0_ENGINEERING_STRUCTURE_AND_DATA_SPACE_INVENTORY.md | A | 纳入 | 工程结构与数据空间盘点（本任务系列主线） |
| S1_ENGINEERING_ASSET_AND_AGENT_ENVIRONMENT_INVENTORY.md | A | 纳入 | 工程资产与 Agent 环境盘点 |
| SOURCE_IMPLEMENTATION_ROADMAP.md | A | 纳入 | 来源实施路线图 |
| V1.5_B4_S1_BASELINE.md | A | 纳入 | V1.5 基线（具权威性） |
| V1.7_B4_DOWNSTREAM_HANDOFF_DESIGN.md | A | 纳入 | 下游移交设计 |
| V1.7_B5_DOWNSTREAM_REVIEW_FLOW_DESIGN.md | A | 纳入 | 下游复核流程设计 |
| V1.8-B0-S1_CANDIDATE_REVIEW_INDEPENDENT_ACCEPTANCE_REVIEW.md | A | 纳入 | 候选复核（命名含 acceptance，但实为核心规范流程，已并入 A） |
| V1.8-B0-S1_implementation_spec.md | A | 纳入 | 实施规范 |
| V1.8-B1_DESIGN_READONLY_REVIEW_NOTES.md | A | 纳入 | 设计只读复核笔记 |
| V1.8-B1_REVIEW_DISPLAY_WORKFLOW_DESIGN.md | A | 纳入 | 复核展示工作流设计 |
| V1.8-B1_S1_REVIEW_HISTORY_VIEW_ACCEPTANCE_RECORD.md | A | 纳入 | 复核历史视图（名称含 acceptance，实为核心流程，并入 A） |
| V1.8-B1_S2_REVIEW_SUMMARY_DESIGN.md | A | 纳入 | 复核汇总设计 |
| V1.8-B1_S3_RECORD_DECISION_DESIGN.md | A | 纳入 | 记录决策设计 |

### 3.2 B — 长期决策（39，纳入 Git）

| 文件 | 类别 | Git | 理由 |
|------|:---:|:---:|------|
| BJ_SH_S12_C_PRODUCT_DISPLAY_DECISIONS.md | B | 纳入 | 产品展示决策 |
| H1-V2_A2P_FREEZE_RECORD.md | B | 纳入 | 冻结记录 |
| M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md | B | 纳入 | 多源运行时冻结记录 |
| M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md | B | 纳入 | SZSO 运行时冻结记录 |
| M3_S2_LEYOU_RUNTIME_FREEZE_RECORD.md | B | 纳入 | LeYou 运行时冻结记录 |
| M3_S3_S1_SZBO_RUNTIME_FREEZE_RECORD.md | B | 纳入 | SZBO 运行时冻结记录 |
| M4_S4_S1_FREEZE_RECORD.md | B | 纳入 | 冻结记录 |
| M4_S4_S2_S2_FREEZE_RECORD.md | B | 纳入 | 冻结记录 |
| M4_S5_S2_FINAL_FREEZE_READINESS_AUDIT.md | B | 纳入 | 最终冻结就绪审计 |
| M4_S5_S2_FREEZE_RECORD.md | B | 纳入 | 冻结记录 |
| M7_GUANGZHOU_M4_DISPLAY_DEDUP_INDEPENDENT_ACCEPTANCE.md | B | 纳入 | 去重独立验收 |
| M7_SOURCE_LIFECYCLE_TRACKER_INDEPENDENT_ACCEPTANCE.md | B | 纳入 | 生命周期追踪独立验收 |
| PHASE2_H1_C1_FREEZE_RECORD.md | B | 纳入 | 冻结记录 |
| PHASE2_S5_SZSO_PROGRAM_FREEZE_RECORD.md | B | 纳入 | program 冻结记录 |
| RUNTIME_DATA_LAYER_PHASE1_ACCEPTANCE_REVIEW.md | B | 纳入 | 运行时数据层验收 |
| RUNTIME_DATA_LAYER_PHASE1_FINAL_ACCEPTANCE_ERRATA_REPORT.md | B | 纳入 | 最终验收勘误 |
| RUNTIME_DATA_LAYER_PHASE1_FINAL_ACCEPTANCE_REVIEW.md | B | 纳入 | 最终验收复核 |
| RUNTIME_DATA_LAYER_PHASE1_FINAL_TARGETED_ACCEPTANCE_REVIEW.md | B | 纳入 | 最终定向验收 |
| V1.5_B5_S1_SZDJY_INDEPENDENT_ACCEPTANCE_REVIEW.md | B | 纳入 | 广州大剧院独立验收（人工校正） |
| V1.5_B5_S2_SZBO_INDEPENDENT_ACCEPTANCE_REVIEW.md | B | 纳入 | SZBO 独立验收 |
| V1.5_OVERALL_FINAL_ACCEPTANCE.md | B | 纳入 | 总体验收 |
| V1.6-B4_CANDIDATE_INDEX_INDEPENDENT_ACCEPTANCE_REVIEW.md | B | 纳入 | 候选索引独立验收 |
| V1.7_ACCEPTANCE_RECORD_SYNC.md | B | 纳入 | 验收记录同步 |
| V1.7_OVERALL_ACCEPTANCE_PREPARATION.md | B | 纳入 | 总体验收准备（人工校正为 B） |
| V1.8-B0-S1_FINAL_ACCEPTANCE_AND_FREEZE_RECORD.md | B | 纳入 | 最终验收+冻结记录 |
| V1.8-B1-S3_RECORD_DECISION_FREEZE_RECORD.md | B | 纳入 | 冻结记录 |
| V1.8-B1-S4_DECISION_REPORT_FREEZE_EXECUTION_REPORT.md | B | 纳入 | 冻结执行记录 |
| V1.8-B1-S4_DECISION_REPORT_FREEZE_RECORD.md | B | 纳入 | 冻结记录 |
| V1.8-B1_POST_FREEZE_PHASE_AUDIT.md | B | 纳入 | 冻结后阶段审计 |
| V1.8-B1_S2_REVIEW_SUMMARY_ACCEPTANCE_RECORD.md | B | 纳入 | 验收记录 |
| V1.8-B1_S2_REVIEW_SUMMARY_FREEZE_EXECUTION_REPORT.md | B | 纳入 | 冻结执行记录 |
| V1.8-B1_S2_REVIEW_SUMMARY_FREEZE_RECORD.md | B | 纳入 | 冻结记录 |
| V1.8-B1_S3_RECORD_DECISION_IMPLEMENTATION_REPORT.md | B | 纳入 | 决策实施（冻结体系内） |
| V1.8-B1_S3_RECORD_DECISION_INDEPENDENT_ACCEPTANCE_REVIEW.md | B | 纳入 | 决策独立验收 |
| V1.8-B1_S4_DECISION_REPORT_IMPLEMENTATION_REPORT.md | B | 纳入 | 决策实施（冻结体系内） |
| V1.8-B1_S4_DECISION_REPORT_INDEPENDENT_ACCEPTANCE_REVIEW.md | B | 纳入 | 决策独立验收 |
| V11_FREEZE_CHECKLIST.md | B | 纳入 | 冻结清单 |
| V13_FREEZE_MANIFEST.md | B | 纳入 | 冻结清单 |
| V14_FINAL_ACCEPTANCE_REVIEW.md | B | 纳入 | 最终验收复核 |

> 说明：B 类含一批 "IMPLEMENTATION_REPORT / EXECUTION_REPORT" 文件，因其属 V1.8 冻结/决策体系内的不可变审计记录，改归 B（长期决策）而非 C，理由见 §7。

### 3.3 C — 重要阶段报告（80，选择性纳入 Git）

| 文件 | 类别 | Git | 理由 |
|------|:---:|:---:|------|
| BJ_SH_S10_READONLY_AUDIT_REPORT.md | C | 可选 | 只读审计报告 |
| BJ_SH_S11_A_QUALITY_AUDIT_PLAN.md | C | 可选 | 质量审计计划 |
| BJ_SH_S11_B_QUALITY_AUDIT_REPORT.md | C | 可选 | 质量审计报告 |
| BJ_SH_S12_A_PRODUCT_EXPERIENCE_EVALUATION_PLAN.md | C | 可选 | 产品体验评估计划 |
| BJ_SH_S12_B_PRODUCT_EXPERIENCE_EVALUATION_REPORT.md | C | 可选 | 产品体验评估报告 |
| BJ_SH_S13_A_PRODUCT_INTEGRATION_AUDIT.md | C | 可选 | 产品集成审计 |
| BJ_SH_S4_SOURCE_PRIORITY_READONLY_REVIEW.md | C | 可选 | 来源优先级只读复核 |
| BJ_SH_S5_3_C_READONLY_DATA_QUALITY_AUDIT.md | C | 可选 | 数据质量只读审计 |
| BJ_SH_S5_4_STAGE_CLOSEOUT_REPORT.md | C | 可选 | 阶段收尾报告 |
| BJ_SH_S6_0_BEIJING_SHANGHAI_COVERAGE_AUDIT.md | C | 可选 | 京沪覆盖审计 |
| BJ_SH_S6_1_C_POST_PUBLISH_READONLY_AUDIT.md | C | 可选 | 发布后只读审计 |
| BJ_SH_S7_SHANGHAI_SOURCE_PRIORITY_AUDIT.md | C | 可选 | 上海来源优先级审计 |
| BJ_SH_S8_C_SMH_REAL_RUN_READONLY_AUDIT.md | C | 可选 | 音乐厅真实运行只读审计 |
| GLOBAL_ENGINEERING_STATUS_AUDIT.md | C | 可选 | 全局工程状态审计 |
| M3_S2_S2_LEYOU_RUNTIME_IMPLEMENTATION_REPORT.md | C | 可选 | LeYou 运行时实施报告 |
| M3_S3_S1_SZBO_RUNTIME_IMPLEMENTATION_REPORT.md | C | 可选 | SZBO 运行时实施报告（人工校正） |
| M3_S4_S1_THREE_SOURCE_RUNTIME_STAGE_CLOSEOUT.md | C | 可选 | 三源运行时阶段收尾 |
| M4-S4-S1-R1_INDEPENDENT_AUDIT.md | C | 可选 | 独立审计 |
| M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md | C | 可选 | 独立审计 |
| M4_S0_MULTI_SOURCE_RECOMMENDATION_READINESS_AUDIT.md | C | 可选 | 多源推荐就绪审计 |
| M4_S2_MINIMAL_RECOMMENDATION_READ_PATH_IMPLEMENTATION_REPORT.md | C | 可选 | 最小推荐读路径实施报告 |
| M4_S4_FINAL_CLOSEOUT_REPORT.md | C | 可选 | 最终收尾报告 |
| M4_S4_S1_IMPLEMENTATION_REPORT.md | C | 可选 | 实施报告 |
| M4_S4_STAGE_CLOSEOUT_REPORT.md | C | 可选 | 阶段收尾报告 |
| M4_S5_S2_IMPLEMENTATION_REPORT.md | C | 可选 | 实施报告 |
| M4_S5_S2_STAGE_CLOSEOUT_AUDIT.md | C | 可选 | 阶段收尾审计 |
| M5_S1_S1_ACTIONABLE_FIELDS_IMPLEMENTATION.md | C | 可选 | 可行动字段实施（人工校正） |
| M5_S1_S3_FROZEN_TEST_SYNC_IMPLEMENTATION.md | C | 可选 | Frozen 测试同步实施（人工校正） |
| M5_S2_S1_S1_SAME_EVENT_HINT_IMPLEMENTATION.md | C | 可选 | 同场提示实施 |
| M5_S2_S3_IMPLEMENTATION_AND_STAGE_CLOSEOUT.md | C | 可选 | 实施+阶段收尾 |
| M6_LEYOU_ANTICKET_FORMAL_DELIVERY_REPORT.md | C | 可选 | 乐游+Anticket 正式交付 |
| M6_REGION_RECOMMENDATION_DATA_QUALITY_EVALUATION.md | C | 可选 | 区域推荐数据质量评估 |
| M6_SOURCE_QUALITY_IMPROVEMENT_PRIORITY.md | C | 可选 | 来源质量改进优先级 |
| M6_SSO_B_IMPLEMENTATION_REPORT.md | C | 可选 | SSO 方案 B 实施报告 |
| M6_SSO_B_MINIMAL_IMPLEMENTATION_PLAN.md | C | 可选 | SSO 方案 B 最小实施计划 |
| M7_ALL_SOURCE_LIFECYCLE_APPLICABILITY_AUDIT.md | C | 可选 | 全来源生命周期适用性审计 |
| M7_BEIJING_CLASSICAL_CANDIDATE_FORMAL_STATUS_TRANSITION.md | C | 可选 | 北京古典候选正式状态变更 |
| M7_BEIJING_CORE_DELIVERY_FIELD_GAP_REVIEW.md | C | 可选 | 北京核心交付字段缺口复核 |
| M7_BEIJING_M6_DELIVERY_ATTRIBUTION.md | C | 可选 | 北京 M6 交付归属 |
| M7_BEIJING_PHASE1_FORMAL_DELIVERY.md | C | 可选 | 北京第一阶段正式交付 |
| M7_BMH_FORMAL_INCREMENTAL_REDELIVERY.md | C | 可选 | 北京音乐厅正式增量重交付 |
| M7_CROSS_SOURCE_MATCHING_CODE_AUDIT_REPORT.md | C | 可选 | 跨源匹配代码审计报告 |
| M7_CROSS_SOURCE_MATCHING_GZ_MINIMAL_EXTENSION.md | C | 可选 | 跨源匹配广州最小扩展 |
| M7_CROSS_SOURCE_MATCHING_IMPLEMENTATION_REPORT.md | C | 可选 | 跨源匹配实施报告 |
| M7_EXISTING_SOURCE_LIFECYCLE_AUDIT.md | C | 可选 | 既有来源生命周期审计 |
| M7_GUANGDONG_ARTS_THEATRE_ADAPTER_IMPLEMENTATION_REPORT.md | C | 可选 | 广东艺术剧院适配器实施报告 |
| M7_GUANGZHOU_CROSS_SOURCE_DISPLAY_VERSION_GATE_IMPLEMENTATION.md | C | 可选 | 广州展示版本门禁实施 |
| M7_GUANGZHOU_M4_CROSS_SOURCE_DISPLAY_DEDUP_IMPLEMENTATION.md | C | 可选 | 广州 M4 展示去重实施 |
| M7_GUANGZHOU_NATIONAL_AND_OFFICIAL_SOURCE_INTEGRATION.md | C | 可选 | 广州全国/官方来源集成 |
| M7_GUANGZHOU_THEATRE_ADAPTER_IMPLEMENTATION_PLAN.md | C | 可选 | 广州大剧院适配器实施方案 |
| M7_GZDJY_ADAPTER_IMPLEMENTATION_REPORT.md | C | 可选 | 广州大剧院适配器实施报告 |
| M7_SHANGHAI_SOURCE_PHASE_CLOSEOUT.md | C | 可选 | 上海来源阶段收尾 |
| M7_SHENZHEN_SOURCES_RUNTIME_CLOSEOUT.md | C | 可选 | 深圳来源运行时收尾 |
| M7_SHOAC_MINIMAL_ADAPTER_EVALUATION.md | C | 可选 | 东艺最小适配器评估 |
| M7_SHOAC_MINIMAL_IMPLEMENTATION_PLAN.md | C | 可选 | 东艺最小实施方案 |
| M7_SHOAC_MINIMAL_IMPLEMENTATION_REPORT.md | C | 可选 | 东艺最小实施报告 |
| M7_SOURCE_LIFECYCLE_TRACKER.md | C | 可选 | 来源生命周期追踪机制 |
| M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md | C | 可选 | 来源主链接入总结报告 |
| M7_SZYYT_FORMAL_INCREMENTAL_DELIVERY_PREPARATION.md | C | 可选 | SZYYT 正式增量交付准备 |
| M7_SZYYT_TASK_G_FORMAL_INCREMENTAL_DELIVERY.md | C | 可选 | SZYYT TaskG 正式交付 |
| NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md | C | 可选 | 国内城市储备地图 |
| NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md | C | 可选 | 下一区域来源储备调查 |
| PHASE2_S3_REAL_RUN_AUDIT_REPORT.md | C | 可选 | 真实运行审计报告 |
| PHASE2_S4_DATA_QUALITY_AND_RECOMMENDATION_AUDIT.md | C | 可选 | 数据质量+推荐审计 |
| PHASE2_S6_SZSO_PROGRAM_REALWORLD_VALIDATION_AUDIT_REPORT.md | C | 可选 | SZSO program 真实世界验证审计 |
| SOURCE_PORTFOLIO_AND_DEFER_AUDIT.md | C | 可选 | 来源组合与暂缓审计 |
| V1.5_B4_S1_WU_GZ_SZ_FINAL_DELIVERY_CHECK.md | C | 可选 | 吴/广/深最终交付检查 |
| V1.5_B4_S1_WU_GZ_SZ_IMPLEMENTATION_REPORT.md | C | 可选 | 吴/广/深实施报告 |
| V1.5_B5_S1_SZDJY_IMPLEMENTATION_REPORT.md | C | 可选 | 广州大剧院实施报告 |
| V1.5_B5_S2_SZBO_IMPLEMENTATION_REPORT.md | C | 可选 | SZBO 实施报告 |
| V1.7_B2_BRIDGE_CANDIDATE_IMPLEMENTATION_REPORT.md | C | 可选 | Bridge 候选实施报告 |
| V1.7_B4_CANDIDATE_EXPORT_IMPLEMENTATION_REPORT.md | C | 可选 | 候选导出实施报告 |
| V1.7_B5_CANDIDATE_EXPORT_CLI_IMPLEMENTATION_REPORT.md | C | 可选 | 候选导出 CLI 实施报告 |
| V1.8-B1_PHASE_OVERVIEW_AUDIT.md | C | 可选 | 阶段总览审计 |
| V1.8-B1_REVIEW_HISTORY_VIEW_IMPLEMENTATION_REPORT.md | C | 可选 | 复核历史视图实施报告 |
| V1.8-B1_S2_REVIEW_SUMMARY_IMPLEMENTATION_REPORT.md | C | 可选 | 复核汇总实施报告 |
| V14_B2_S2_GSO_IMPLEMENTATION_REPORT.md | C | 可选 | GSO 实施报告 |
| V14_B3_S1_SZYHT_IMPLEMENTATION_REPORT.md | C | 可选 | SZYHT 实施报告 |
| V14_B3_S2_SZSO_IMPLEMENTATION_REPORT.md | C | 可选 | SZSO 实施报告 |
| V14_B3_S3_BASELINE_AUDIT.md | C | 可选 | 基线审计 |

> **C 类建议**：C 类数量大（80），均具长期参考但不逐份必入 Git。若需控制首提交规模，建议从 C 中优先纳入「正式交付 / 平台级收尾 / 主链接入总结」等里程碑文档，其余 C 可在后续按需引入。此选择留待人工决策（见 §7）。

### 3.4 D — 历史运行报告（154，独立归档）

共 154 个，分类为过程性/一次性验证文档。要点与代表清单如下（完整清单见随附 JSON 数据 `mdclass_final.json` 全部 `final` 字段）：

- 真实运行/发布类：`M6_SSO_REAL_RUN_REPORT.md`、`M6_NCPA_REAL_RUN_REPORT.md`、`M7_SHOAC_REAL_RUN_VALIDATION_REPORT.md`、`M7_GZDJY_RUNTIME_REAL_VERIFICATION.md`、`PHASE2_S5_SZSO_PROGRAM_EXTRACTION_EXPERIMENT_REPORT.md` 等
- 预检/可行性类：`M6_ANTICKET_PREFLIGHT.md`、`M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT.md`、`M7_SHANGHAI_THREE_VENUE_PREFLIGHT.md`、`M6_SSO_SOURCE_URL_PREFLIGHT.md` 等
- 专项调查/根因类：`M7_SZSO_EVENT_DATE_MISSING_ROOT_CAUSE.md`、`M7_SZSO_DATE_PARSER_MINIMAL_FIX.md`、`M6_SSO_PRICE_EMPTY_RESPONSE_SEMANTICS_REVIEW.md`、`M7_BEIJING_SOURCE_URL_CODE_TRACE.md` 等
- 发布执行类：`BJ_SH_S6_1_B_PUBLISH_EXECUTION_REPORT.md`、`BJ_SH_S9_B_SMH_PUBLISH_EXECUTION_REPORT.md`、`M6_NCPA_PUBLISH_REPORT.md`、`M6_NCPA_METADATA_FIX_PUBLISH_REPORT.md` 等
- 旧版北京/单源报告：`BEIJING_V1_REPORT.md`、`BEIJING_V11_FINAL_QA.md`、`SHENZHEN_V1_SOURCE_RECON.md`、`SZSO_RECON.md` 等

> D 类占总量近半。这些是 NDJSON 历史证据之外的可读过程记录，建议迁入独立归档目录（如 `archive/` 或仓库外备份卷），不进 Git 首提交，避免污染版本库。

### 3.5 E — 临时/草稿/重复（2，排除）

| 文件 | 类别 | Git | 权威替代 |
|------|:---:|:---:|------|
| M6_BJ_SH_COVERAGE_AND_QUALITY_ASSESSMENT.md | E | 排除 | 已被 `M6_BJ_SH_COVERAGE_REASSESSMENT_20261124.md` 取代 |
| M6_BJ_SH_COVERAGE_REASSESSMENT.md | E | 排除 | 已被 `M6_BJ_SH_COVERAGE_REASSESSMENT_20261124.md` 取代 |

**重复/替代关系**：上述两个文件是同一主题（京沪覆盖评估）的旧版本；当前权威版本为 `M6_BJ_SH_COVERAGE_REASSESSMENT_20261124.md`（归入 **C**，见 3.3）。保留权威版，两个旧版进 E 不进 Git。

### 3.6 REVIEW — 待人工复核（1）

| 文件 | 类别 | Git | 待决问题 |
|------|:---:|:---:|------|
| M3_S0_R1_REVIEW_EVIDENCE.md | REVIEW | 待审 | 名称含 REVIEW_EVIDENCE，属证据材料；无法仅凭文件名判定应归 A(规范证据)/C(阶段报告)/D(过程证据)，需人工核定其权威性与用途 |

---

## 4. 敏感信息风险

### 4.1 绝对路径 / 个人环境信息（89 个文件）

- 根目录 **89/310** 个 `.md` 文件正文中出现 Windows 绝对路径 `<HOME>`（或大小写变体）。
- 该路径为个人机器专属，属个人环境信息，非仓库通用。**若直接纳入 Git，会把这些本机路径固化进版本历史**，降低仓库可移植性，且可能经复制扩散到外部。
- 处置建议（不强制，留待人工）：
  1. 首提交前将路径改写为相对形式或 `$HOME`/环境变量占位；
  2. 或首提交仅纳入不含绝对路径的文档，含路径文档单独走审后处理；
  3. 至少建立 `.gitignore`/提交前扫描，避免后续新增文档带入绝对路径。

> 注：任务边界禁止创建 `.gitignore`，故此处仅记录建议，未实施。

### 4.2 凭据（已核验，未输出值）

对仓库全部根目录 `.md` 文件扫描 `API Key / Token / password / secret / credential / AUTHORIZATION / Bearer` 等匹配：
- **结论：仓库 .md 文档中不存在真实凭据值。** 命中的均为正文叙述（如"如何重新配置密钥"的说明文字），非实际 key/token 值。
- 真实凭据位于**仓库之外**的 Agent 环境（CCR 配置文件、Codex auth）与 PowerShell 启动函数中，详见 S1-B/E 报告；本清单不涉及、也未读取/展示任何凭据值。

---

## 5. Git 首提交建议口径（汇总）

| 动作 | 对象 | 数量 |
|------|------|-----:|
| **纳入 Git** | A（核心规范）+ B（长期决策） | 34 + 39 = **73** |
| **选择性纳入**（建议先纳里程碑，见 §3.3 注） | C（阶段报告精选） | 80 |
| **独立归档、不进 Git** | D（历史运行报告） | 154 |
| **排除** | E（旧版重复） | 2 |
| **待人工审定** | REVIEW | 1 |

保守最小首提交 = A + B = **73 个文档**；若含 C 且选一半 ≈ 110+；全纳 C 则 ≈ 153 个。

---

## 6. 计数口径说明

- 任务描述为 307 个根目录 Markdown，实际扫描到 **310**（`glob('*.md')` 全量）。
- 差异来源待人工确认：可能因任务书写时刻与实际目录间的新增文件、或命名/大小写差异造成的计数偏差。建议人工核对 307 vs 310 的差集。

---

## 7. 待人工决策事项（REVIEW / 不确定项汇总）

1. **`M3_S0_R1_REVIEW_EVIDENCE.md`** — 唯一显式 REVIEW 项，需人工核定其类别归属。
2. **307 vs 310 计数差** — 需人工确认 3 个文件差异来源。
3. **B 类内 "IMPLEMENTATION_REPORT/EXECUTION_REPORT" 归类** — 我将 V1.8 冻结/决策体系内的实施类文件归入 B(长期决策) 而非 C(阶段报告)，理由是它们是不可变决策链的一部分；若审核者倾向按字面归 C，可整体调整，不影响 Git 纳入结论（B 与 C 均建议纳入）。
4. **A 类中两个名称含 "ACCEPTANCE_RECORD/INDEPENDENT_ACCEPTANCE_REVIEW" 的文件**（`V1.8-B0-S1_CANDIDATE_REVIEW_INDEPENDENT_ACCEPTANCE_REVIEW.md`、`V1.8-B1_S1_REVIEW_HISTORY_VIEW_ACCEPTANCE_RECORD.md`）我按其核心规范性质归 A，若更宜按字面归 B 可调整。
5. **C 类 80 份的选择性纳入范围** — 需人工圈定哪些 C 纳入首提交（建议先里程碑文档）。
6. **D 类 154 份的归档目标位置** — 需人工指定独立归档目录/卷（本任务未创建）。
7. **绝对路径处置策略（§4.1）** — 需人工决定首提交前是否做路径改写或成分批引入。
8. **敏感信息的进一步口径** — 仓库 .md 无真实凭据，但若后续纳入含绝对路径的 89 份文件，需确认是否容忍路径固化。

> 说明：本清单为一次性只读分类产出，未改动/删除/重命名任何既有文件，未创建 `.gitignore`，未执行 `git init` 或首提交，未触碰正式交付/current_run/Frozen Core/Notion。请审核上方统计与分类，就 §7 决策项给出界定后，我再据此生成可执行的 Git 提交清单脚本（作为独立后续任务）。

---

## 附录：数据来源

- 分类数据快照：`<HOME>\AppData\Local\Temp\claude\mdclass_final.json`（`final` 逐文件类别 + `risk_abs` 绝对路径清单，共 310 条）
- 说明：本报告未把任何临时脚本/JSON 写入仓库；上述路径仅供复核定位。
