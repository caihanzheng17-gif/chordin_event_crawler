# Chordins 文档库索引 (docs/)

本目录是 `chordin_event_crawler` 仓库的**文档归档体系**，承接仓库根目录从 2026-09 至 2026-12 的历史交付报告、城市扩展、来源建设、架构设计与验证记录。根目录仅保留 `README.md` 作为仓库入口；本文件提供文档的当前状态索引与分类导览。

> 归档说明：全部历史 Markdown 经 `git mv` 移入本目录，Git 通过 rename detection 保留完整历史与内容，未删除、未合并、未修改任何报告结论。

---

## 一、当前正式交付状态

- **当前正式 delivery 指针**：`M4_S3_CURRENT/current_run.json`（当前 delivery：`M4_S3_RUNS/20261214-150239-306383/`；Task F：17 个去重来源输入 / 855 observations / 845 projected / 186 recommendable / 75 INCLUDED / 102 OUTSIDE_WINDOW / 9 NEEDS_REVIEW / 31 on-sale）。
- **全国来源阶段关闭（最新汇总）**：`delivery/national/CHORDINS_PHASE_CLOSEOUT_AND_SYNC_REPORT_20261210.md`
- **M7 Task F 正式持续运行与 M4-S3 交付**：`delivery/national/M7_TASKF_BMH_OFFICIAL_DELIVERY_20261214.md`（20 个 registry 配置项去重为 17 个实际输入；855 observations / 186 recommendable / 75 INCLUDED；正式指针已切换）。
- **广州 + 全国来源最终关闭**：`delivery/national/FINAL_GZ_NATIONAL_CLOSURE_REPORT_20261209.md`

### 各城市正式状态（代表正式交付 / 发布 / 收口文档）

| 城市/层 | 正式状态文档 |
|---|---|
| 全国（Project Lead / 来源主链） | `delivery/national/M7_WU_NATIONAL_PROJECT_LEAD_DELIVERY_REPORT.md`、`delivery/national/M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md` |
| 北京 | `delivery/cities/beijing/M7_BEIJING_PHASE1_FORMAL_DELIVERY.md`、`M7_BEIJING_M6_DELIVERY_ATTRIBUTION.md`、`M7_BMH_FORMAL_INCREMENTAL_REDELIVERY.md`、`M7_BEIJING_CLASSICAL_CANDIDATE_FORMAL_STATUS_TRANSITION.md`。<br/>**Task C/D/E program 证据与施特劳斯词表**：`delivery/cities/beijing/M7_BMH_PROGRAM_EVIDENCE_DELIVERY_CDE_20261214.md`；Task F 正式运行结果见全国交付记录。 |
| 上海 | `delivery/cities/shanghai/M6_LEYOU_ANTICKET_FORMAL_DELIVERY_REPORT.md`、`M6_LEYOU_DETAIL_BRIDGE_FORMAL_INTEGRATION_REPORT.md` |
| 广州 | `delivery/cities/guangzhou/M7_GSO_XINGHAI_RUNTIME_ACTIVATION.md`、`verification/M7I_GZDJY_FORMAL_DELIVERY_20261213.md`（GZDJY 正式接入，另见 `delivery/national/FINAL_GZ_NATIONAL_CLOSURE_REPORT_20261209.md`） |
| 深圳 | `delivery/cities/shenzhen/M7_SZYYT_TASK_G_FORMAL_INCREMENTAL_DELIVERY.md`、`M7_SHENZHEN_SOURCES_RUNTIME_CLOSEOUT.md` |
| 天津 | `delivery/cities/tianjin/R1_T1_TJYY8_FORMAL_PUBLISH_RECORD.md`、`R1_F_TJYY8_FORMAL_INGESTION_REPORT.md` |
| 香港 | `delivery/cities/hongkong/HK_LCSD_FORMAL_PUBLISH_REPORT.md`、`R4_HKAF_FORMAL_PUBLISH_REPORT.md`、`R2_HONGKONG_HKPHIL_IMPLEMENTATION_REPORT.md` |
| 杭州 | **ZJSO Adapter 已实现并通过 Owner Review，代码已同步 master（未正式发布）**：`verification/ZJSO_ADAPTER_IMPLEMENTATION_AND_LIVE_VALIDATION_20261215.md`。Tribe Events 结构化发现（sitemap + iCal + JSON-LD）；真实隔离验证 2026-12-27 新年音乐会 → VERIFIED+CLASSICAL+INCLUDED；正式 M4 指针未切换、ZJSO 数据未正式发布。 |
| 西安 / 厦门 | **来源深化 Round 2（2026-12-17）**：`reports/XIAN_XIAMEN_ROUND2_DEEPENING_20261217.md`（根因定位，classify 误压）；**两场候选隔离 M4 验证（2026-12-17）**：`reports/XIAN_XIAMEN_M4_VALIDATION_20261217.md`（两场正式进 M4，delivery `20261217-072857-595905`）；**来源扩展第三轮调查（2026-12-17）**：`reports/XIAN_XIAMEN_SOURCE_EXPANSION_ROUND3_20261217.md`；**SnPAC 节目单 OCR 三场试点（2026-12-17）**：`reports/SNPAC_OCR_PILOT_20261217.md`（美声/新年/交响三场；**已含人工视觉核验**：9 图/36 字段/22 正确/13 错漏/6 核心证据错误；OCR 仅作 P2 候选证据、默认 `manual_confirmed=false`，可选 `ocr` 依赖组 + `scripts/snpac_ocr_pilot.py`）。`b7090ec` 已修 classify 教育上下文误判；**新发现福建省文旅厅月度演出活动表**（官方结构化省级演出日历，厦门巡演停靠，观察）；厦门市文旅局无演出出口；两城未发现可立即开发的第二个运营类官方源。 |

---

## 二、目录导览

| 目录 | 内容 | 规模 |
|---|---|---|
| `architecture/` | 架构 / 设计 / 规则 / 工程基线（GLOBAL 审计、Runtime Data Layer 提案、SO/ROADMAP、S2 Core 方案） | 少量 |
| `delivery/national/` | 全国来源交付、阶段关闭、城市储备地图、Wu 全国项目线索交付 | 少量 |
| `delivery/cities/{beijing,shanghai,guangzhou,tianjin,hongkong,shenzhen,other}/` | 各城市来源接入、预检、实施、正式交付、真实运行、阶段收口 | 主量 |
| `sources/` | 跨来源 / 通用来源报告（Wu、KAJIMOTO、Cross-Source Matching、Source Lifecycle Tracker、Source Trust Matrix、覆盖基线） | 少量 |
| `verification/` | 跨城市质量 / 覆盖审计、数据质量评估、只读核对 | 少量 |
| `archive/` | 历史阶段系列：`V1.x`、`BJ_SH_S?*`、`M1`–`M7` 早期阶段、`PHASE2`、`RUNTIME_DATA_LAYER_PHASE1`、`S1` 首次 Git 提交等已完成 / 收口系列 | 最多 |

> `delivery/cities/other/`：暂未单列城市目录的地区（南京、武汉等）相关报告。

---

## 三、近期验证与整理报告（2026-12-11）

- [`verification/V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md`](verification/V1_ARCHITECTURE_CONSISTENCY_VERIFICATION_20261211.md) —— V1 新五层架构（Discovery / Project Lead / Concrete Event / Evidence Claim / Fact Assessment / Event Pipeline）与现有实现的一致性验证。
- [`verification/DOCUMENTATION_REORGANIZATION_REPORT_20261211.md`](verification/DOCUMENTATION_REORGANIZATION_REPORT_20261211.md) —— 历史交付文档归档整理报告。
- [`verification/REPOSITORY_STRUCTURE_CLEANUP_REPORT_20261211.md`](verification/REPOSITORY_STRUCTURE_CLEANUP_REPORT_20261211.md) —— 仓库根目录结构全面整理与 GitHub 同步验收报告。
- [`verification/P1_PROJECT_LEAD_LIFECYCLE_IMPLEMENTATION_REPORT_20261211.md`](verification/P1_PROJECT_LEAD_LIFECYCLE_IMPLEMENTATION_REPORT_20261211.md) —— P1 Project Lead 生命周期隔离实施与两轮真实样本验证报告。
- [`verification/P2_EVIDENCE_CLAIM_IMPLEMENTATION_REPORT_20261211.md`](verification/P2_EVIDENCE_CLAIM_IMPLEMENTATION_REPORT_20261211.md) —— P2 Evidence Claim 持久化层实施报告。
- [`verification/P3_FACT_ASSESSMENT_IMPLEMENTATION_REPORT_20261211.md`](verification/P3_FACT_ASSESSMENT_IMPLEMENTATION_REPORT_20261211.md) —— P3 Fact Assessment（字段级门槛 + 谓词级时效 + 不可变评估历史）实施报告。
- [`verification/P4_PROJECT_EVENT_LINK_IMPLEMENTATION_REPORT_20261211.md`](verification/P4_PROJECT_EVENT_LINK_IMPLEMENTATION_REPORT_20261211.md) —— P4 Project Lead ↔ Event Many-to-Many（候选/正式关联 + Claim 有效性校验）实施报告。
- [`verification/P5_DISCOVERY_UNIFICATION_IMPLEMENTATION_REPORT_20261211.md`](verification/P5_DISCOVERY_UNIFICATION_IMPLEMENTATION_REPORT_20261211.md) —— P5 Discovery 统一（Source Capability Registry / Discovery Result 归一化 / Coverage Status 派生；真实样本单一观察窗口验证 + Coverage 观察窗口语义修正）。
- [`verification/P6A_DISCOVERY_INTEGRATION_IMPLEMENTATION_REPORT_20261212.md`](verification/P6A_DISCOVERY_INTEGRATION_IMPLEMENTATION_REPORT_20261212.md) —— **P6-A 发现结果接入与编排**（Discovery Integration Orchestrator：发现结果持久化进 P5 + 业务分流 PROJECT_LEAD→P1 / CONCRETE_EVENT→现有 Event Pipeline / GENERAL & NEEDS 仅记录；幂等 + 失败重试 + 状态追溯；真实样本验收 1952 测试通过）。
- [`verification/P6A_OWNER_REVIEW_A1A2_ACCEPTANCE_20261212.md`](verification/P6A_OWNER_REVIEW_A1A2_ACCEPTANCE_20261212.md) —— **P6-A Owner Review 补充验收（A1 真实来源运行 + A2 CONCRETE_EVENT 接口交接）**：真实 Wu Promotion 网络发现 20 项目进 P1（幂等）+ hkphil 真实 83 场 CONCRETE_EVENT 路由、接口身份 1:1 对应与输入兼容验证。
- [`verification/P6B_DISCOVERY_FACT_CLAIM_ASSESSMENT_20261212.md`](verification/P6B_DISCOVERY_FACT_CLAIM_ASSESSMENT_20261212.md) —— **P6-B 发现字段事实 -> P2 Claim -> P3 Assessment**：B1 字段事实提取与 Claim 自动生成 / B2 Assessment 自动生成 / B3 端到端；真实样本 197 输入 → 971 字段事实 → 946 Claim + 951 Assessment，重复运行幂等 + P2 成功 P3 失败恢复；1963 测试通过；未推送。
- [`verification/P6C_PROJECT_EVENT_LINK_20261212.md`](verification/P6C_PROJECT_EVENT_LINK_20261212.md) —— **P6-C Project–Event 证据驱动关联**：C1 候选识别（真实 P1 × 真实 Event，候选=2 正式=0）/ C2 Ownership Claim 校验 + 正式 Link（真实归属证据→CONFIRMED，幂等）/ C3 接入 P4 编排；1971 测试通过；未推送。
- [`verification/M7_WU_NATIONAL_PER_CITY_CONFIRMATION_20261212.md`](verification/M7_WU_NATIONAL_PER_CITY_CONFIRMATION_20261212.md) —— **M7 Wu 全国项目逐城场次确认与证据流转（只读真实样本）**：Gerstein/Khatia 巡演，广州/深圳 4 场真实官方场次确认（xinghai/szyyt）；P6-B 60 Claim+60 Assessment；P6-C 8 候选 0 正式（无归属 Claim，诚实）；当前指针无推荐增量，未改代码/指针。
- [`verification/OWNERSHIP_CLAIM_PRODUCTION_IMPLEMENTATION_20261212.md`](verification/OWNERSHIP_CLAIM_PRODUCTION_IMPLEMENTATION_20261212.md) —— **project_ownership Evidence Claim 生产（来源适配层）**：为真实来源补充归属 Claim 主张生成能力；**Owner Review 核验**：news_1436 直接支持"广州 09-24 是巡演站"但未同句直接关联 星海 venue（venue 为跨句推导）→ 广州**不落 Claim/不建正式 Link，保留候选**；机制在"来源同句直接关联 venue"下正确落 Claim；11 测试 + 全量 1982 passed；未推送。
- [`verification/OWNERSHIP_CLAIM_OWNER_REVIEW_20261212.md`](verification/OWNERSHIP_CLAIM_OWNER_REVIEW_20261212.md) —— **Owner Review 补充核验**：确认 news_1436 → 星海 09-24 归属 Claim 的 venue 为跨句推导（非来源同句直接关联）→ 撤回该 Claim、P6-C 不维持 CONFIRMED、保留候选；新增 `venue_direct` 门 + 1b/10 测试；1982 passed；未推送。
- [`verification/M7_GERSTEIN_PER_CITY_RECONCILIATION_20261212.md`](verification/M7_GERSTEIN_PER_CITY_RECONCILIATION_20261212.md) —— **M7 Gerstein 巡演逐城核验（天津/上海/西安，复用现有 Adapter）**：news_1436 直接点名 5 城；天津 tjyy8/上海音乐厅/LeYou 存档均无 Gerstein concrete event、西安无来源存档 → **无城获得 Formal Link（created=0/formal=0）**，维持 Discovery/candidate；不把"存档无结果"当"历史无演出"；32 项针对性测试通过；推送到 30b0d23 已完成，本报告未推送。
- [`verification/M7_NEXT_BATCH_OWNERSHIP_RECOMMENDATION_20261212.md`](verification/M7_NEXT_BATCH_OWNERSHIP_RECOMMENDATION_20261212.md) —— **M7 下一批 Project–Event 真实归属与推荐增量验证（只读）**：12 Cellists(news_1432)/Budapest(news_1424) 同句直接 venue+date 达标（venue_direct=True 且 7 站全部诚实拒绝=无匹配真实 Event，过去窗口）；当前窗口 LiSiecki/Vogler/Eifman 来源无同句 venue+date 且真实 Event 已在 M4 链内 → **无本批获得 Formal Link、无新增可推荐 Event**；现有能力足够，不改代码；60cafff 已推送，本报告未推送。
- [`verification/M7_EVENT_SUPPLY_INCREASE_20261212.md`](verification/M7_EVENT_SUPPLY_INCREASE_20261212.md) —— **M7 真实 Event 供给增量验证（Anticket 1125 fallback 受控真实运行）**：真实 Discovery 确证 Eifman Ballet @上海大歌剧院 2026-12-09（未覆盖新发现，纠正 fixture-only 盲区）；但其 ticket 接口返回**空日期（非 1125）** → 当前链静默丢弃、fallback 不触发 → **新增 concrete Event=0 / recommendable=0**（且日期已过去、music_scope=None 非 CLASSICAL）；Lisiecki/Vogler 不在上海后端 Discovery 且已在链；**不改代码**（fallback 扩空日期有防伪造风险，待 Owner 决策）；本报告未推送。
- [`verification/M7B_DISCOVERY_EVENT_SUPPLY_20261212.md`](verification/M7B_DISCOVERY_EVENT_SUPPLY_20261212.md) —— **M7-B 真实 Discovery→Concrete Event 全量供给核验（只读）**：真实 Discovery **50 program** 逐一核验；**A 已覆盖 3 / B 有具体场次未生成 Event 46（42 session 空日期 + 4 有 session 不在 M4）/ E 无具体场次 1 / C·D 0**；定位**主缺口 G1=42 项**：Discovery 行自带具体 startTime+票价+座席，但 `_collect_events_real` 全押 `fetch_session_dates` 枚举接口，其空返回（errcode 0000 data=[]）→ 循环 0 次 → 无异常 → **1125 fallback 不触发（仅在按日 fetch_sessions 抛 1125 时触发）** → **Discovery 已确认具体场次被静默丢弃**；含 **4 个 CLASSICAL（22826 即今天12-12窗口内、22626/22828/22837）** + 1 个 22870（G2 有 session 不在 M4）；1125 为间歇性业务繁忙非稳定态；**不改代码，无提交**，完整分类表见报告；待 Owner 决策 fallback 触发条件扩展（防伪造）；本报告未推送。
- [`verification/M7C_CONCRETE_EVENT_CONFIRMATION_20261212.md`](verification/M7C_CONCRETE_EVENT_CONFIRMATION_20261212.md) —— **M7-C Concrete Event 确认条件与推荐损失验证（只读）**：**G1 42 项**核验=全部具体非占位 startTime + 全发布元数据 + **显式 startTime 请求 42/42 真实返 1125**；现有 `discovered_show_fallback_events` 一旦触达已产出**完整 Event V1.1**（VERIFIED/CLASSICAL/venue_hall/price/ticket=UNKNOWN），无需字段补全，缺口=fallback 可达性。**G2 根因**=快照时点(3 项不在12-10输入)+分类门槛(22794 已获 Event 层但 scope=None)；非 Frozen Core/推荐 bug；**G2 当前可推荐增量=0**。**C3 离线增量（严格现有标准）**（**M7-D 实施前修正口径**）：达候选安全条件（R1-R3）的**仅为 G1 42 项**（G2 有真实 session 日期，不满足 R2，不计入 G1 fallback 触发）；CLASSICAL=5；**当前可参加推荐增量=0 —— 22826（12-12 19:30）在实施时点已属过去，不得计为当前增量**；未来窗口 G1 +3（22626/22828/22837）+ G2 +1（22870）= **合计未来窗口 CLASSICAL 4**（G1 CLASSICAL 总数 4＝22626/22826/22828/22837，其中 22826 已过演出开始不入未来窗口）待窗口到达。交付候选安全 fallback 条件 R1-R8（触发=空枚举∧显式1125，保留 UNKNOWN，占位/纯空不触发）+ 最小改动范围(run_anticket.py)+风险与回归；**仅只读验证**，M7-D 依此做受控最小实施。
- [`verification/M7D_G1_EMPTY_ENUM_FALLBACK_20261213.md`](verification/M7D_G1_EMPTY_ENUM_FALLBACK_20261213.md) —— **M7-D G1 空枚举受控 fallback 最小修复（实施）**：改 `scripts/run_anticket.py` 的 `_collect_events_real`（唯一代码改动）——`fetch_session_dates` 干净空列表时用 Discovery 具体 startTime 显式重请求，**仅当 parse_sessions 抛且业务码=1125** 才走现有 `discovered_show_fallback_events`（R4）；正常空返/其它业务码/传输错误/00:00:00 占位一律不产出 Event（R7/R8），只生成 1 event@startTime，ticket 恒 UNKNOWN，多日不伪造。**控制回归测试**：真实返 1125 *payload*（不例外抛）也可达 fallback（`fetch_sessions` 返 1125 原始 payload，业务码检查在 `parse_sessions`）。**真实受控运行**（已批准共享后端，两次快照）：快照 2 中 **42 G1 空枚举 fallback 全部触发**（含 22826/22626/22828/22837），7 条按日 fallback 兼容不变，21356 占位被拒=0，49 生成−6 过去日(drop)→**本次临时输出保留 43 条 Event（未写入正式生产数据库/正式 current_run）**，43 个不同 event_id **0 重复**，ticket 全 UNKNOWN，正式数据/current_run 未动；**当前可参加推荐增量=0**，未来窗口 G1 +3（22626/22828/22837）+ G2 +1（22870）= 合计未来窗口 4（22826 已过不入未来窗口）。**1998 passed**；未推送，待 Owner Review。
- [`verification/M7G_GZDJY_PAGINATION_FIX_AND_LIVE_VALIDATION_20261213.md`](verification/M7G_GZDJY_PAGINATION_FIX_AND_LIVE_VALIDATION_20261213.md) —— **M7-G GZDJY 分页修复与隔离真实验证**：`searchV5` 在 PageSize≥20 退化空包、PS=10 第 2 页退化漏项；**PS=5 为实测可靠完整枚举**（15 节目/34 场次/6 CLASSICAL+VERIFIED，含 PS 交叉核对发现第二个缺陷）；修复 `sources/gzdjy.py`（`_WORKING_PAGE_SIZE=5` + 空页/无新唯一终止 + `program_id` 去重 + 首页空而 total>0 抛异常守卫 + fetcher 注入）与对应 Adapter 测试（38 passed）；**未改 Frozen Core / 语义**。同批来源状态矩阵收尾：`M7G_SOURCE_STATUS_CONSOLIDATION_CLOSEOUT_20261213.md`、`M7G_FORMAL_SOURCE_INPUT_COVERAGE_REVIEW_20261213.md`、`M7G_GZDJY_REAL_EVENT_INCREMENTAL_VALUE_REVIEW_20261213.md`、`M7G_CPO_REAL_EVENT_INCREMENTAL_VALUE_REVIEW_20261213.md`、`M7G_NJSJY_START_TIME_ROOTCAUSE_REVIEW_20261213.md`（CPO/njsjy 均维持观察）。
- [`verification/M7H_GZDJY_FULL_CATALOGUE_ACCESS_PREP_20261213.md`](verification/M7H_GZDJY_FULL_CATALOGUE_ACCESS_PREP_20261213.md) —— **M7-H GZDJY 完整目录接入准备**：生产 runner 移除"音乐会"栏目预筛选，完整目录进入既有 build_event→frozen 分类器链路（非古典自然回落 NON_CLASSICAL）；隔离完整目录基线与 M7-G 一致（34 事件/6 CLASSICAL+VERIFIED/ticket 全 UNKNOWN）；全量 2006 passed / 3 skipped。
- [`verification/M7I_GZDJY_FORMAL_DELIVERY_20261213.md`](verification/M7I_GZDJY_FORMAL_DELIVERY_20261213.md) —— **M7-I GZDJY 正式接入与正式 M4 delivery**：以完整目录路径生成正式输入 `gzdjy-08bc4757...`（34 事件/6 CLASSICAL+VERIFIED），进入新正式 delivery **`20261213-223907-462849`**（20 输入/observations 987/projected 921/recommendable 230/INCLUDED 69/OUTSIDE_WINDOW 160/NEEDS_REVIEW 1/on_sale 26/csfg 8）；原 224 条推荐零丢失、新增 6 条 GZDJY；ticket 34 全 UNKNOWN；§10 指标口径补遗、§11 正式指针原子切换（由 `20261213-090118-704470` 切换，旧指针保留历史身份）。
- [`verification/ZJSO_ADAPTER_IMPLEMENTATION_AND_LIVE_VALIDATION_20261215.md`](verification/ZJSO_ADAPTER_IMPLEMENTATION_AND_LIVE_VALIDATION_20261215.md) —— **浙江交响乐团（zjso）Adapter 最小实现与隔离真实验证（2026-12-15）**：Owner 决策新增 `CITY_TZ["杭州"]=Asia/Shanghai` 与 `_CITY_CANONICAL["杭州市"]="杭州"`；Tribe Events 结构化发现（sitemap + iCal + JSON-LD），Adapter `sources/zjso.py`、Runner `scripts/run_zjso.py`、Registry 能力登记；**真实隔离验证**：2026-12-27 新年音乐会（杭州运河大剧院・歌剧厅）→ VERIFIED+CLASSICAL → recommendable=1 → M4 隔离 INCLUDED；票态 UNKNOWN；2027-03-26 金沙湖静态卡未入 Tribe 排期故首轮不覆盖（如实记录）。**全量 2039 passed / 3 skipped**。**代码已同步 master；正式 M4 指针未切换、ZJSO 数据未正式发布**。
- [`reports/XIAN_XIAMEN_ROUND2_DEEPENING_20261217.md`](reports/XIAN_XIAMEN_ROUND2_DEEPENING_20261217.md) —— **西安/厦门 来源深化 Round 2（2026-12-17）**：厦门 xmpo/mndxy live 均未恢复（xmpo 403、mndxy 连接强关 WinError 10054，real runner 如实 `RUN_SOURCE_BLOCKED`）；西安 snpac live 正常（22 条，与 12-16 快照一致、单页无分页）。**新发现 snpac 官方详情接口 `getProgramById.xhtml`（表单 `programId`）**——稳定结构化逐节目 JSON，但 `programInfo` 为图片、无机器可读曲目文本。节目单证据逐场分档：仅 xmpo 俄罗斯的虹光载真实曲目文本（格林卡+歌剧序曲）但被冻结 classify 的「阿比赛尔→比赛」伪教育上下文误压（**根因已定位，最小修法供 Owner 决策，本轮不改**）；南捷克/XSO 新年、维也纳皇家、克莱德曼等均无或仅来源侧标签。窗口滑动后**美声的魅力 01-16**（CLASSICAL+VERIFIED）滑入窗内 → 唯一净新增窗内 INCLUDED 候选（未切指针）。重庆轻量复查维持观望。**Core/分类规则/正式 M4 数据零改动**；本报告未推送。
- [`reports/XIAN_XIAMEN_M4_VALIDATION_20261217.md`](reports/XIAN_XIAMEN_M4_VALIDATION_20261217.md) —— **西安/厦门 两场候选隔离 M4 验证（2026-12-17）**：在 `b7090ec`（classify 教育上下文修复）之上、以正式 delivery `20261216-112131-710371` 为基线、隔离 20 源重建验证两场完整处理链。**xmpo「俄罗斯的虹光」12-25（厦门）**：PRE-fix `classify=None` → POST-fix `CLASSICAL`+VERIFIED+INCLUDED（+1 INCLUDED，票态 UNKNOWN/票务未知）；**snpac「美声的魅力」01-16（西安）**：CLASSICAL+VERIFIED，随窗口 [12-17..01-16] 滑入 → INCLUDED（+1 INCLUDED，票态 UNKNOWN）。vs baseline：recommendable 187→190（+3）、INCLUDED 77→79（+2）、ON_SALE 31 不变、NEEDS_REVIEW 不变、既有 18 源零语义改动（仅窗口边界状态滑动）。**两场均满足正式推荐条件、值得申请正式发布**（未切指针、零代码改动；隔离目录不进 Git）。
- [`reports/XIAN_XIAMEN_SOURCE_EXPANSION_ROUND3_20261217.md`](reports/XIAN_XIAMEN_SOURCE_EXPANSION_ROUND3_20261217.md) —— **西安/厦门 来源扩展第三轮调查（2026-12-17，只读）**：SnPAC `getProgramById` 的 `programInfo` = 16 张**稳定公开 CDN PNG**（800px，含长图节目单页），可下载；repertoire 证据仅在图内；当前环境**零 OCR 引擎**，最轻量方案为 rapidocr-onnxruntime+Pillow（可选专项，Owner 决策）。**新发现：福建省文旅厅（`wlt.fujian.gov.cn/zwgk/sjfb/ychdcx/`）月度演出活动表**——官方结构化省级演出日历（时间/剧目/单位/场馆），2025-04 起连续多月，厦门主要作巡演停靠（观察，非厦门专有）；厦门市文旅局官方可达但无演出排期/审批出口（不接入）；省营业性演出审批双公示门户为 SPA+证书校验问题（观察）。两城**未发现需立即开发的第二个运营类官方源**；xmpo 403/mndxy 200/嘉庚保利锁死维持。零代码改动、未切指针。
- [`reports/SNPAC_OCR_PILOT_20261217.md`](reports/SNPAC_OCR_PILOT_20261217.md) —— **SnPAC 节目单 OCR 三场试点（2026-12-17，隔离+人工核验）**：美声(6235)/新年(6230)/交响(6244) 三场 `programInfo` 图 OCR，CPU 轻量依赖（rapidocr-onnxruntime+onnxruntime+Pillow，可选 `ocr` 组）。**已含人工视觉核验**：核验 **9 图 / 36 字段**，正确 22、错误或漏识 13（**核心证据字段错误 6**、非核心版面/标点/空格 7）、UNCONFIRMED 1。**代表性错误**：`王云鹏→王云鸭`(0.69)、`普契尼→普烫尼`(0.64)、`渔阳鼙鼓→渔阳蕈鼓`(**0.91**)、`薛皓垠→薛皓琅`(**0.81**)、`Andrea Giuffredi→Guffredi`(**0.87**)——**高置信度也能错，单纯阈值不足以保证事实准确**。页面分级采信：曲目单页/纯文本简介正文效果较好，海报封面/底纹角色卡/装饰叠字/极小字号风险高。单图 OCR 约 1.1–2.5s；依赖约 100MB+（按需非默认）。**结论：作为「可选 + 页面分级 + 人工/权威兜底」的 P2 候选证据提取能力接入，不默认全量；`manual_confirmed=false` 为默认，OCR 永不作 CLASSICAL/VERIFIED 自动判定、不改 Event/M4**。交付 `scripts/snpac_ocr_pilot.py` + `tests/test_snpac_ocr_pilot.py`（7 项，全量 2095 passed/3 skipped）+ `pyproject.toml` `ocr` 组；零改动 Frozen Core/Adapter/M4。

---

## 四、维护约定

- **多 Agent 通用工程与仓库规范总则**：[`architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md`](architecture/CHORDINS_ENGINEERING_AND_REPO_CHARTER.md)（GPT / DP / Antigravity 协作必读）。
- 新增**历史交付 / 验证 / 来源报告**请放入 `docs/` 对应子目录，勿再堆放根目录。
- 根目录仅保留仓库入口级文档（`README.md` 及极少数明确要求作为入口的核心文档）。
- 文档间相对链接请在移动后校验目标路径。
