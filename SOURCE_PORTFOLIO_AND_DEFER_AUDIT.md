# Chordins：全国来源与 DEFER 历史决策只读盘点（修订版）

- **性质**：历史资料核对（只读）**文档分类/遗漏补充/状态纠正**，**不是**重新全量来源审计，**不重新采集**，**不开发 Adapter/Runtime/Parser**，**不修改任何 Python 代码/测试/配置/来源注册表/数据文件/Runtime/正式 M4 数据/`current_run.json`/历史归档/Notion**。不把缺乏证据的历史判断包装成事实，不因历史 0-event run 就建议删除来源。
- **日期**：2026-12-05（修订版）。**数据证据截止**：各引述报告实际日期（多为 2026-09 ~ 2026-12-04）。
- **证据原则**：所有结论锚定到具体报告文件名与日期。凡仓库无证据者明确标注「NO EVIDENCE FOUND IN REPO」；对当前 Runtime/正式交付状态无充分证据的对象，明确写「当前 Runtime / 正式交付状态待核」，不猜测。
- **本任务只提供决策材料**：不自行决定接入或退出任何来源。
- **存放位置**：沿用仓库既有"来源文档"分类 —— `chordin_event_crawler/` 目录（与 `SOURCE_TRUST_MATRIX.md`、`SOURCE_IMPLEMENTATION_ROADMAP.md`、`NEXT_REGIONS_*.md`、`M6/M7_*_REPORT.md` 同目录 flat 放置）。仓库**无 `docs/` 目录**，按要求**不新建顶层目录**，故置于现有来源文档所在目录。

---

## 0. 术语与判定词（防误读）

本报告沿用并细分以下状态词汇，全程明确区分：

| 本报告表述 | 含义 |
|---|---|
| **ACTIVE / 正式来源** | 已接主链 Runtime 且进入正式交付 input（可贡献 CURRENT_INCLUDED） |
| **IMPLEMENTED / UNPUBLISHED** | Adapter（可能含 Runtime/真实验证）已存在，但**未进入任何正式交付 input manifest**；不等于正式发布 |
| **DORMANT OBSERVE** | 工程已就绪但真实来源可用性为 0 / 不稳定，观察等待上游 |
| **DEFER / DEFERRED** | 明确暂缓，标注主因 |
| **RESEARCH_NEEDED** | 证据不足，待研究 |
| **REJECTED** | 已剔除（非独立源/不可达/非古典） |
| **VALIDATE（候选预警）** | 低频观察/候选线索，不建生产 Adapter |
| **OBSERVE（低频观察）** | 持续低频观察 |

**四层区分（务必分开）**：① Adapter 存在 ≠ ② Runtime 已完成 ≠ ③ 正式发布 ≠ ④ 正式 M4 交付。凡未证的统一写「待核」。

**共享票务后端 vs 单一场馆来源**：Anticket / SSO / 大剧院 类共享同一 `thvendor/ticket/` 后端。**共享后端覆盖 ≠ 来源完全覆盖 ≠ 场馆全部演出覆盖**。后端能发现多个场馆程序，不代表每个场馆都是独立来源。

**DEFER 主因编码（任务书规定）**：`DUPLICATE_COVERAGE` / `ACCESS_BLOCKED` / `NO_STRUCTURED_DATA` / `INSUFFICIENT_EVIDENCE` / `SCOPE_MISMATCH` / `LOW_INCREMENTAL_VALUE` / `HIGH_MAINTENANCE_COST`。

> 关键边界：不能仅凭同集团/同主办方/少量交叉场次就判定重复；`HTTP 200 ≠ 已验证`（须成功访问+身份+真实演出数据）；`批准在列 ≠ 实际举办`（审批来源）；**Discovery/候选来源 ≠ Event 来源**。

---

## 1. 各城市现有来源与覆盖基线（先看这里，再理解增量）

> 目的：先交代城市现有来源，DEFER/OBSERVE 候选的真实增量才有参照。本节约简，不复制完整来源档案；**ACTIVE 来源不塞进 DEFER 清单**。

### 1.1 上海
- **ACTIVE / 正式来源**：上海音乐厅（SMH）、上海东方艺术中心（SHOAC）、乐游上海（LeYou，Discovery）、**Anticket**（上海大剧院/大歌剧院）。均在正式交付中有 input 贡献。
- **历史 Adapter / 来源状态（区分于 ACTIVE）**：
  - **SSO 上海交响乐团**：`sources/sso.py` 历史已存在（`fetch_discovery/detail/price/schedule`；技术侦察发现 Anticket 白标后端参数 `cmpappkey=shsymphonyPC`、`getById=21756`，历史价格样本 ¥80–580）。旧 schedule 路径曾 404；历史判定 **READY_WITH_CONCERNS**（数据富但被共享 `thvendor` 后端 **1125 门禁**全阻）。`run_sso_offline.py` 为 **offline-only**（adapter 的 4 个网络 fetch 从不被调用）。**当前是否进入 Runtime / 最新正式 M4 input manifest / 是否有独立正式交付贡献，现有材料尚不能证明（待核）**。**不得**将历史 Adapter 线索写成当前 ACTIVE/正式交付；**不得**直接判断 SSO 已被 Anticket 完整覆盖。
  - **SPO 上海爱乐乐团**：历史讨论记录（2026-09-17 曾检查）历史公开演出列表价值较低；`M7_SHANGHAI_PHILHARMONIC_PREFLIGHT.md` 为只读官方源预检（`READY_WITH_CONCERNS`：HTTPS 证书错配、`[双人套票]` 同场拆分、大师课混入），**非实现**。**现有材料不能证明当前已有 Adapter / Runtime / 正式交付贡献（待核）**。不得仅凭历史低价值判断把它写成已完成"当前 DEFER 审计"的来源。
  - **捷豹上海交响音乐厅**：`shsymphony.cn`（SSO 主场馆，区别于 上海音乐厅/凯迪拉克）。作为 **SSO 相关场馆/票务体系关系**记录，**不登记为独立乐团来源**。LeYou（乐游）Discovery 在其上有"事件名级"发现层重叠，但无时刻/无节目，不构成场次级来源（见 `M6_SHANGHAI_SECOND_SOURCE_EXISTING_LINK_VERIFICATION.md`）。
- **共享票务后端说明**：上海大剧院/大歌剧院/西岸大剧院/西岸美术馆/YOUNG 剧场/苏州狮山大剧院 等**共享 `thvendor/ticket/` 后端**（Anticket 代码经单一 `BASE_URL=www.shgtheatre.com` + 单一 appkey 访问）。

### 1.2 深圳
- **ACTIVE / 正式来源**：深圳音乐厅（SZYYT）、深圳交响乐团（SZSO）、**深圳滨海艺术中心（SZBO）**。SZBO 历史 `GZ_SZ_PROMOTER_NEW_VENUE_RECON.md`（2026-09-21）已确认官方身份、0368/票务通 ASMX、完整日历及自营票务能力，状态 READY_FOR_IMPLEMENTATION，**后续已成为正式来源**（`run_szbo.py`，Roadmap 记 FROZEN 主链；`szbo-6a33e1…` 进入正式交付）。**不得列入 DEFER**。
- **DORMANT OBSERVE**：深圳大剧院（SZDJY），见 §2.3。
- 其余候选（光明文化、深圳湾、龙岗国际、演艺集团、一带一路音乐季等）见 §2.3。

### 1.3 广州
- **IMPLEMENTED / UNPUBLISHED（均有 Runtime/真实验证但未进正式交付）**：
  - **GSO 广州交响乐团**：`sources/gso.py` + `run_gso.py`，真实未来 25 事件，票态恒 UNKNOWN（诚实）。
  - **星海音乐厅**：`sources/xinghai.py` + `run_xinghai.py`，真实未来 41 事件，ON_SALE 39（`allowBuy=Y`）。
  - **GZDJY 广州大剧院**：`sources/gzdjy.py` + `run_gzdjy.py`，Adapter/Runtime 已完成真实验证。
  - **三源均未经正式发布 / 未进入正式 M4 交付 input（UNPUBLISHED）** —— 不得统一标记为 ACTIVE / 正式交付。
- GSO 与星海之间存在 14 条跨源重复推荐的历史问题，经 display-dedup 处理（版本门 1.1.0-provisional）。

### 1.4 北京
- **ACTIVE / 正式来源**：国家大剧院（NCPA）、北京音乐厅（BMH）、**CNSO**（已进正式交付 `20261201-201121-900717`，3 条 INCLUDED）。
- **OBSERVE / 低可信补充**：北京旅游网（`beijingtourism`，weekly ledger 安全网，见 §2.4 质量问题）；CPO（Program Discovery，Runtime 可接但 **0 推荐行**、未进交付 input，继续观察）。

### 1.5 全国
- **Wu Promotion（吴氏策划）**、**KAJIMOTO** —— 全国跨城巡演来源（promoter / Discovery / 佐证层），继续为全国来源（详见 §3）。
- **Anticket** 严格 **环上海**，为**共享票务后端 + 覆盖场馆对象**，不是单一场馆来源、更不是全国来源（见 §3）。

---

## 2. 城市 DEFER / OBSERVE / LOW PRIORITY 候选清单

### 2.1 官方审批/政府公开 类

| 来源 | 覆盖 | 状态 | 主因 / 次因 | 独立增量 | 重新启动条件 | 关键报告 |
|---|---|---|---|---|---|---|
| **广州市文广旅局 行政许可(营业性演出)周报** | 广州 | **DEFER（生产 Adapter）**；低频观察/候选预警 | `SCOPE_MISMATCH`（涉外-only 非全名录）+ `INSUFFICIENT_EVIDENCE`（审批≠确认举办）；高噪声 | **非第一方场馆净增线索**（蓓蕾/友谊/图乐/白云国际会议中心） | 审批状态闭环(批准→举办/变更/取消)可用；覆盖全名录；结构化场馆键/节目/票价；产品立项"审批候选"实体 | M7_GUANGZHOU_NATIONAL_AND_OFFICIAL_SOURCE_INTEGRATION.md（12-03）、M7_GUANGZHOU_WEEKLY_APPROVAL_SOURCE_REVIEW.md |
| **广东省文旅厅 审批结果公告** `gd_whly_approval` | 广东省级(穗/深/佛/珠/中，非广州专属) | **已登记为候选层**（非 Event 源）；生产**DEFER** | `SCOPE_MISMATCH`/`INSUFFICIENT_EVIDENCE`（审批≠确认、涉外-only、无 program/ticket） | 行政早期预警 + 跨源佐证；**已真实扫描出 7 条深圳审批候选**（拉赫林×3 FOUND_CONCRETE、BBC威尔士 FOUND_NOT_PROJECTED→真缺口被上游覆盖；角色仅 Discovery/早期候选，不直接创建 Event） | 确认链 + 结构化字段；13 测试证明候选层与 Event 链隔离 | M7_GD_WHLY_APPROVAL_IMPLEMENTATION.md / _FIX.md、M7_GD_APPROVAL_SHENZHEN_CANDIDATE_CORRELATION.md、M7_GD_APPROVAL_BBC_SHENZHEN_DISCOVERY_RECHECK.md、M7_GUANGZHOU_NATIONAL_AND_OFFICIAL_SOURCE_INTEGRATION.md |
| **北京文旅局审批 结果公示** | 北京 | **VALIDATE（候选预警/低频观察）**；公共数据"审批数据集"目录 DEFER | `SCOPE_MISMATCH`（审批≠确认）+ `HIGH_MAINTENANCE_COST`（详情缺日期/场馆，仅 PDF；正文无 ToUnicode 难 OCR） | 第一方旁证 + 非第一方场馆线索（瓦尔纳/罗梅罗/爱乐汇） | 确认链；PDF 结构化/ToUnicode 或开放数据 API；产品立项 | M7_BEIJING_OFFICIAL_APPROVAL_SOURCE_REVIEW.md（12-04）、M7_BEIJING_PERFORMANCE_APPROVAL_DATA_VALIDATION.md、M7_BEIJING_chordins-whlyj-validation-report.md |
| **上海官方审批入口（含 文旅部 MCT swychd / 上海区级）** | 上海 | **DEFER / 暂不投入 / NO-GO（SHCM）** | `ACCESS_BLOCKED`（MCT 后端持续 5xx）/ `INSUFFICIENT_EVIDENCE`（区级无逐场审批表） | 未证 | MCT 后端恢复 + 手动成功查询；区级逐场字段 | SHCM_MCT_SHANGHAI_CANDIDATE_TECH_VERIFICATION.md（11-28）、M7_SHANGHAI_SOURCE_PHASE_CLOSEOUT.md |

### 2.2 城市第一方/场馆 类（北京 / 上海）

| 来源 | 覆盖 | 状态 | 主因 / 次因 | 独立增量 | 重新启动条件 | 关键报告 |
|---|---|---|---|---|---|---|
| **北京保利剧院** | 北京 | **DEFER / 经聚合器 SECONDARY** | `ACCESS_BLOCKED`/`NO_STRUCTURED_DATA`（无官方逐场可爬日历；运营方=企业新闻站死路） | 仅经 北京旅游网 ledger + CPO 覆盖 | 保利票务稳定官方列表 + ≥2 上游缺失场次 | M7_BEIJING_SOURCE_INCREMENTAL_REVIEW.md、BEIJING_V1_SOURCE_GAP_ANALYSIS.md |
| **北京艺术中心 BPAC**（NCPA 分校区） | 北京 | **VALIDATE（不建独立 Adapter）** | `DUPLICATE_COVERAGE`（NCPA 运营，多数已覆盖）+ 详情字段不稳(JS wticket) | 未证独占 | NCPA 总日历稳定可核 + ≥1 独占高值完整古典 | M7_BEIJING_ARTS_CENTER_INCREMENTAL_VALIDATION.md、_NCPA_CROSSCHECK.md |
| **BSO（北京交响乐团）** | 北京 | **VALIDATE（低频）** | `DUPLICATE_COVERAGE`（两个实证明细均被 NCPA/BPAC 覆盖）+ 官方域 ccbso.com 不稳/停放模板 | 未证独占 | 可用 BSO 官方日程/详情页后逐场匹配 | M7_BSO_OFFICIAL_SCHEDULE_INCREMENTAL_VALIDATION.md（11-29） |
| **中山公园音乐堂** | 北京 | **DEFER（最终）** | `ACCESS_BLOCKED`（官方 403；官方票务 polyt SPA 无匿名稳定列表/分页契约）+ `INSUFFICIENT_EVIDENCE`（无第一方确认） | **历史 QA 认定为 genuine net-new venue**（未被 NCPA/CPO 覆盖）；潜在高值（维也纳/波兰新年等）但未第一方确认 | 官方活动 API 匿名可读 + ≥1 候选第一方确认 + 有界去重 | M7_ZHONGSHAN_PARK_MUSIC_HALL_FINAL_VALIDATION.md（11-29）、M7_BEIJING_ZHONGSHAN_MUSIC_HALL_INCREMENTAL_REASSESSMENT.md、M7_BEIJING_chordins-whlyj-validation-report.md |
| **北京保利紫禁城剧院管理有限公司** | 北京 | **仅运营方关系说明，非独立来源登记** | — | — | — | 中山公园音乐堂运营方（fcchbj 体系） |
| **上海文化广场** | 上海 | **DEFER / 低优先级** | `SCOPE_MISMATCH`（音乐剧/舞剧主导，非古典定位） | 古典无 | 产品范围含音乐剧/舞剧时 | M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT.md（11-24）、M7_SHANGHAI_SOURCE_PHASE_CLOSEOUT.md |
| **上海音乐学院 SHCM** | 上海 | **NO-GO（结构化源）**；DEFER 只读线索 | `NO_STRUCTURED_DATA`（详情=海报图/微信仅） | 无 | 内容层结构化后 | SHCM_MCT_SHANGHAI_CANDIDATE_TECH_VERIFICATION.md |
| **梅赛德斯-奔驰文化中心 / 前滩场馆** | 上海 | **候选待核** | 仓库无证据（`NO EVIDENCE`） | — | 先核实场馆官方售票/古典内容 | — |
| **捷豹上海交响音乐厅** | 上海 | **非独立来源**（属 SSO 场馆/票务体系） | — | 无（作为 SSO 场地捕获） | — | M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT.md |

### 2.3 深圳 / 广东 类

| 来源 | 覆盖 | 状态 | 主因 / 次因 | 独立增量 | 重新启动条件 | 关键报告 |
|---|---|---|---|---|---|---|
| **深圳大剧院 SZDJY** | 深圳 | **DORMANT OBSERVE**（Adapter + 离线 Runtime/E2E 已完成；真实连接曾 WinError10061/connection refused，真实可用性不稳定，**无正式交付贡献**） | `ACCESS_BLOCKED`（间歇 WinError10061）+ 实时目录空（源端 discovery 缺口）——非代码缺陷 | 真实未来场（id608 12-11 爱乐，字段真实）现 0 推荐 | 验证 ticket.szdjy.net/proList 为新发现面（单独授权）；或实时列表重新填充；**不重新网络排障** | M7_SZDJY_RUNTIME_IMPLEMENTATION_AND_REAL_VERIFICATION.md、M7_GZDJY_*、M7_SHENZHEN_SOURCES_RUNTIME_CLOSEOUT.md |
| **深圳光明文化艺术中心** | 深圳 | **DEFER / 低增量观察** | `DUPLICATE_COVERAGE`（其古典内容——SZSO「美术馆里的音乐会」系列——已被 **深圳交响乐团 SZSO（`szso`，官网 www.sso.org.cn）**现有源覆盖；注意 www.sso.org.cn 是**深圳交响乐团**的官网域，与上海交响乐团 `sso.py` 非同一实体）+ `LOW_INCREMENTAL_VALUE`（其余音乐剧/舞剧） | 低 | 官方独立古典排期出现 | GZ_SZ_PROMOTER_NEW_VENUE_RECON.md（09-21）、SZSO_RECON.md |
| **深圳湾文化广场** | 深圳 | **DEFER（未开业）** | `INSUFFICIENT_EVIDENCE`（未投用） | 未来候选 | **开业后触发复审** | GZ_SZ_PROMOTER_NEW_VENUE_RECON.md（09-21） |
| **深圳龙岗国际艺术中心** | 深圳 | **RESEARCH_NEEDED（非独立来源）** | `INSUFFICIENT_EVIDENCE` | 仅 Wu 旗下 **Verbier 早期发现线索**（2027-02 深圳驻场，经 Verbier 隔离 Runtime 观察）——**不等于已成为正式独立来源** | 官方第一方源建立 + 窗内逐场 | GZ_SZ_PROMOTER_NEW_VENUE_RECON.md、M7_WU_B2_REAL_FIXTURE_E2E_VERIFICATION.md、M7_VERBIER_RUNTIME_M4_INTEGRATION.md |
| **深圳市演艺集团** | 深圳 | **RESEARCH_NEEDED** | `INSUFFICIENT_EVIDENCE`（官方站仅落地页，缺可枚举结构化古典 feed） | 未证 | 结构化演出 feed 出现 | GZ_SZ_PROMOTER_NEW_VENUE_RECON.md（09-21） |
| **深圳一带一路国际音乐季** | 深圳 | **季节性品牌/项目框架**（非独立 Promoter feed） | `SCOPE_MISMATCH`（为季/品牌，主办多为本地场馆） | 走本地场馆源 | — | GZ_SZ_PROMOTER_NEW_VENUE_RECON.md（09-21） |
| **南山保利（polytheatresz）** | 深圳 | **DEFER** | `ACCESS_BLOCKED`（SPA+captcha+OAuth） | 无 | SPA/API 合约逆向 | M7_SHENZHEN_POLY_LONGGANG_INCREMENTAL_REVIEW.md |
| **龙岗文化中心/红立方** | 深圳 | **DEFER** | `ACCESS_BLOCKED`/`NO_STRUCTURED_DATA`（无官方票务） | 无 | 官方票务出现 | M7_SHENZHEN_POLY_LONGGANG_INCREMENTAL_REVIEW.md、GZ_SZ_PROMOTER_NEW_VENUE_RECON.md |
| 广东艺术剧院/中山纪念堂 | 广州周边 | RESEARCH_NEEDED（售票走大麦/猫眼=BLOCKED） | `ACCESS_BLOCKED` | 待定 | 官方直连票务 | M7_CITY_SOURCE_COVERAGE_INCREMENTAL_REVIEW.md |
| 广州友谊剧院 | 广州 | RESEARCH_NEEDED（Cloudflare/WAF 疑似劫持） | `ACCESS_BLOCKED`/`INSUFFICIENT_EVIDENCE` | 待定 | 官方域可用 | GZ_SZ_PROMOTER_NEW_VENUE_RECON.md、M7_CITY_SOURCE_COVERAGE_INCREMENTAL_REVIEW.md |
| **星海演艺中心 / 广东星海演艺集团** | 广州 | **REJECTED（非独立源）** | `SCOPE_MISMATCH`（=星海音乐厅运营伞，无独立售票站） | 无 | — | GZ_SZ_PROMOTER_NEW_VENUE_RECON.md（09-21） |
| **星海音乐学院音乐厅** | 广州 | **DEFERRED / NOT_READY** | `SCOPE_MISMATCH`/`NO_STRUCTURED_DATA`（教育属性、学生演出为主、非稳定商业售票源） | 低 | 商业售票结构化后 | GZ_SZ_PROMOTER_NEW_VENUE_RECON.md（09-21） |
| 广东民乐/广青交/广室 | 广州 | DEFER | `SCOPE_MISMATCH`（民族类非西方古典）/ 低值 | 低 | 因源而异 | M7_CITY_SOURCE_COVERAGE_INCREMENTAL_REVIEW.md |
| **广州保利** | 广州 | **RESEARCH_NEEDED** | `INSUFFICIENT_EVIDENCE`（`gzpoly.com` 已证劫持；`polytheatre.com`=北京运营公司；具体场馆及官方域仍未证实） | 未证 | 官方域/具体厅确认后复推 | GZ_SZ_PROMOTER_NEW_VENUE_RECON.md |

> 说明：龙岗文化中心、红立方、广东省审批、广州市涉外审批等原报告已有条目不重复新增，本表仅保证分类与历史状态准确。

### 2.4 北京旅游网（低可信补充来源）质量问题

- **历史质量问题（`BEIJING_V11_FINAL_QA.md` 数据审计）**：1291 行周台账约 **93% 非古典**；发出的 48 事件中**至少 16 个（33%）为分类误判成 CLASSICAL**（舞剧《永不消逝的电波/颜真卿/云南印象/海上夫人/西游/李白》、综艺/相声《欢乐北京/好歌天天唱》、音乐剧《最后的爱人》等），根因=title-only 分类器无法判别舞剧/综艺非古典（舞剧∈CLASSICAL_FORM_WORDS、团体名含"歌剧"泄漏、cat2="歌剧"误信 pop-musical）。
- **结论**：**不应作为可靠古典来源**；保留其作为**低可信补充来源（weekly ledger 安全网）**的历史判断，**不得提升为正式来源**。修正方向（未实施）= adapter 按权威 `category2`（舞蹈/综艺及他/儿童剧/话剧/相声/曲艺/戏曲）拒绝非古典行，而非经 title 分类器放行。

### 2.5 储备城市（全国/地区来源严格分离）

> **所有非广州新城**（西安/成都/南京/武汉/重庆/天津/杭州/无锡/香港）的"可行动近窗推荐"前置条件 = owner 扩展 `CITY_TZ`（冻结={深圳,广州,上海,北京}）+ 城市归一行（`_CITY_CANONICAL` 仅含 沪/京/穗/深）。**广州除外**（已在表内，读路径即通），是广州居首的核心依据。

| 城市 | 最高价值来源 | 状态 | 备注 |
|---|---|---|---|
| 广州 | 广州大剧院 gzdjy.org（`searchV5` ASMX→JSON 已验证） | **IMPLEMENTED / UNPUBLISHED**（当前工作重点 = 正式交付前的增量与数据质量确认，**非重新实现**） | Adapter/Runtime 已真实验证、推荐读路径即通；待数据质量确认后推进正式交付；piaowutong 共享后端门禁风险 |
| 香港 | 香港管弦乐团 HK Phil hkphil.org | READY_FOR_IMPLEMENTATION（独立策略） | 需 bilingual dedup、URBTIX 反爬、`Asia/Hong_Kong`、海外连通代理 |
| 天津 | 天津演艺网 tjyy8.com | READY_FOR_IMPLEMENTATION | 一个 Adapter 覆盖市属矩阵 |
| 南京 | 江苏大剧院 jsartcentre.org | READY_WITH_CONCERNS | 逐场票态需麦座 iframe/签名 API 逆向；项目级可达 |
| 武汉 | 琴台音乐厅+大剧院（Poly） | READY_WITH_CONCERNS | 需 `platform-backend` 渠道鉴权参数逆向（一次性） |
| 无锡 | 无锡交响 wuxisymphony.com | 技术 READY / 增量薄 | REST JSON 可采，窗内约 2 场，持续观察 |
| 西安 | 西安音乐厅/陕西大剧院 xianch.com | UNVERIFIED / DEFERRED（环境） | 本环境 502/TLS 失败（中国侧 WAF），须国内网络探针 |
| 成都 | 成都交响 cdsymphony.com | READY_FOR_IMPLEMENTATION（单源弱） | 详情日期无年份 + 无结构化票价 |
| 杭州 | 浙音演出日历 | 暂缓（RESEARCH_NEEDED） | 教育日历高噪声 |
| 重庆 | 重庆市委/大剧院等 | DEFER / 观察 | 低频非结构化 |

来源：`NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md`（12-02）、`NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md`（12-02）、`M7_CITY_SOURCE_COVERAGE_INCREMENTAL_REVIEW.md`（12-02）。

---

## 3. 全国来源候选池

> 严格的全国 vs 地区分离：Wu Promotion / KAJIMOTO 属**全国跨城巡演**；保利（Poly）运营的各地场馆属**该市的地区 Venue**；Anticket 保持**环上海**（共享票务后端+覆盖场馆对象），**不得**扩成全国。

| 来源 | 网址(有证据才填) | 覆盖 | 层级 | 业务角色 | 状态 | 主因 | 独立增量 | 重新启动条件 |
|---|---|---|---|---|---|---|---|---|
| **Wu Promotion（吴氏策划）** | wu-promotion.com（news 页已核） | 沪/京/穗/深/西/宁（全国跨城） | 全国 | Discovery/Evid.（佐证·早期线索） | **已登记（维持）·全国来源** | —（自身非 DEFER） | 跨城巡演上游事实源；佐证星海/szyyt/NCPA；非独立逐城覆盖 | 官方文章正文含 "on Nth at VENUE" 时自动升 Event（12 Cellists 先例，已实现无代码改动）；低频观察 Vogler/Lisiecki/Eifman |
| **KAJIMOTO** | kajimotomusic.com | 沪/京/港（全国，CHINA_CITY_SET 仅此三城有数据） | 全国 | Discovery/Evid. | **已登记·低优先级全国来源（非 DEFER）** | — | 国际艺术家中国档期（program/price）佐证 上海音乐厅/NCPA 类 | 无需复活条件；远期源需真实未来中国场次证据（当前不存在） |
| **Anticket** | （共享 thvendor 后端，BASE_URL=www.shgtheatre.com，appkey `grandtheatrepc`） | **环上海**（大剧院/大歌剧院/西岸大剧院/西岸美术馆/YOUNG 剧场；发现面跨 苏州狮山大剧院） | 地区(沪) | **共享票务后端 + 覆盖场馆对象**（非单一场馆、非全国） | **已登记·主链**（SH-local） | — | 上海票源；**不得扩成全国**；苏州=跨区域覆盖证据，不代表全国覆盖 | `--real` after 1125 恢复 + owner 批准 CITY_TZ 扩表（当前未授权） |
| **天桥盛世** | tqss.com.cn（403）；tianqiao-art.com（000） | 全国 | — | — | **DEFER** | `ACCESS_BLOCKED`（不可达） | 无实证 | 官方域恢复后可爬时 |
| **大音文化** | dayinwenhua.com（301） | 全国 | — | — | **DEFER** | `NO_STRUCTURED_DATA`（301 后无可枚举 feed） | 无实证 | 结构化 feed 出现 |
| **圣羽文化** | zgshengyu.com（000） | 全国 | — | — | **REJECTED** | `ACCESS_BLOCKED`（不可达） | 无 | — |
| **中国对外文化集团 / 中演院线（CAHE）** | cahe.cn / cahe.com.cn（均为停放域） | 全国 | — | Evidence（弱） | **REJECT**（能力：RESEARCH_NEEDED） | `INSUFFICIENT_EVIDENCE`（真实域未证）/ `NO_STRUCTURED_DATA`（企业新闻站死路） | 无（企业新闻 only） | 从管线正常网络复推官方域后重评 |
| **阿姆斯特朗音乐艺术（Armstrong）** | armstrongmusic.cn（HTTP 000 不可达） | 全国 | — | — | **DEFER**（证据状态：UNKNOWN 未证实） | `ACCESS_BLOCKED`（域不可达） | 无实证 | 无记录（需可用官方域） |
| **美杰音乐 / Meijie** | — | — | — | — | **NO EVIDENCE** | — | — | 需先界定身份与证据 |
| **HarrisonParrott** | — | — | — | — | **NO EVIDENCE** | — | — | 需先界定身份与证据 |
| **保利文化 / 保利演出（全国性司层面）** | — | — | — | — | **NO EVIDENCE（作为全国 promoter）** | — | —（"保利"仅出现在地区场馆/保利剧院院线一句 REJECT 簇） | 需先界定层级 |
| **中国演出行业协会** | — | — | — | — | **NO EVIDENCE** | — | — | 需先界定身份与证据 |
| **大麦 Damai** | damai.cn（X5Sec CSR 确认） | 全国(票务聚合) | 补充·票务层 | Ticketing（聚合） | **REJECT（作可爬来源）**；至多补充 | `ACCESS_BLOCKED`（BLOCKED：X5Sec+纯 CSR 需 JS 执行） | 无（补充票务层，非净值古典发现） | 仅非绕过式公开/合作 API；或产品立项 headless+反爬 |
| **猫眼 Maoyan** | maoyan.com（301→H5） | 全国(票务聚合) | 补充·票务层 | Ticketing（聚合） | **REJECT**（角色：分城低质补充） | `ACCESS_BLOCKED`（需 H5/API 逆向）+ `LOW_INCREMENTAL_VALUE` | 无 | 分城 H5/API 逆向（低优先级） |
| **微信公众号（精选高价值官方账号）** | mp.weixin.qq.com（**不可独立爬取**） | 各城 | 渠道 | Record-of-channel（非来源） | **NON-CRAWLABLE**（性质：channel-of-record） | `NO_STRUCTURED_DATA` | 无 | 采用精选账号策略（任务书建议），不建广覆盖通用采集 |

**全国来源候选池结论**：
- 唯一已登记且可用的**全国跨城**来源 = **Wu Promotion + KAJIMOTO**（promoter / Discovery / 佐证层）。**不得因为某城市单次 0 session / 0 event 就把 Wu 或 KAJIMOTO 列为全国 DEFER** —— 单城空白是巡演排期/源端数据粒度问题，非来源本身失效。
- **Anticket** 已登记但严格 **环上海**，且必须用"**共享票务后端 + 覆盖场馆对象**"表达（大剧院/大歌剧院/西岸大剧院/西岸美术馆/YOUNG 剧场等；发现面跨苏州狮山大剧院=跨区域证据非全国覆盖）。CITY_TZ（冻结={深圳,广州,上海,北京}）下跨城事件本就不可能被推荐。
- **深圳代理场馆/集团类不放入全国池**：**深圳市演艺集团 = 深圳地区候选**（§2.3），非全国来源。
- **不可把候选误写成已验证来源**：CAHE/Armstrong/天桥盛世/大音文化/圣羽文化 只有停放/不可达/域未证证据；美杰/HarrisonParrott/保利文化-演出/中国演出行业协会 = **仓库无证据**，一律不写入任何状态。

---

## 4. 历史决策与证据索引

**一套（全国 + 注册）**：
- `SOURCE_TRUST_MATRIX.md` — 各来源能力矩阵 + 11-27 全国接入登记（Wu/KAJIMOTO/Anticket）+ 12-03 Task D `gd_whly_approval` 候选层登记。
- `SOURCE_IMPLEMENTATION_ROADMAP.md` — 全国层来源接入实施路线图（KAJIMOTO 全国化 / 吴氏主链 / Anticket 全国缺口，均已实施为注册能力，非数据交付）。
- `M7_SOURCE_ONBOARDING_PUBLISH_REPORT.md` / `M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md`（11-26/11-27）— 来源接入登记（非数据）。

**二套（城市官方/审批）**：
- 广州/广东：`M7_GUANGZHOU_NATIONAL_AND_OFFICIAL_SOURCE_INTEGRATION.md`、`M7_GUANGZHOU_WEEKLY_APPROVAL_SOURCE_REVIEW.md`、`M7_GD_WHLY_APPROVAL_*`、`M7_GD_APPROVAL_SHENZHEN_CANDIDATE_CORRELATION.md`、`M7_GD_APPROVAL_BBC_SHENZHEN_DISCOVERY_RECHECK.md`。
- 北京：`M7_BEIJING_OFFICIAL_APPROVAL_SOURCE_REVIEW.md`、`M7_BEIJING_PERFORMANCE_APPROVAL_DATA_VALIDATION.md`、`M7_BEIJING_chordins-whlyj-validation-report.md`、`M7_BEIJING_SOURCE_INCREMENTAL_REVIEW.md`、`M7_BEIJING_ARTS_CENTER_*`、`M7_BSO_OFFICIAL_SCHEDULE_INCREMENTAL_VALIDATION.md`、`M7_BEIJING_ZHONGSHAN_MUSIC_HALL_*`、`M7_ZHONGSHAN_PARK_MUSIC_HALL_FINAL_VALIDATION.md`。
- 上海：`SHCM_MCT_SHANGHAI_CANDIDATE_TECH_VERIFICATION.md`、`M7_SHANGHAI_SOURCE_PHASE_CLOSEOUT.md`、`M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT.md`、`M6_SHANGHAI_SECOND_SOURCE_EXISTING_LINK_VERIFICATION.md`、`M7_SHANGHAI_PHILHARMONIC_PREFLIGHT.md`、`M6_SSO_*`。
- 深圳：`M7_SZDJY_RUNTIME_IMPLEMENTATION_AND_REAL_VERIFICATION.md`、`M7_GZDJY_*`、`M7_SHENZHEN_POLY_LONGGANG_INCREMENTAL_REVIEW.md`、`M7_SHENZHEN_SOURCES_RUNTIME_CLOSEOUT.md`、`GZ_SZ_PROMOTER_NEW_VENUE_RECON.md`。

**三套（储备/ROI + 质量）**：`NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md`、`NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md`、`M6_SOURCE_QUALITY_IMPROVEMENT_PRIORITY.md`、`M6_NEXT_STEP_RECOMMENDATIONS.md`、`M7_CITY_SOURCE_COVERAGE_INCREMENTAL_REVIEW.md`、`M7_ALL_SOURCE_LIFECYCLE_APPLICABILITY_AUDIT.md`、`M7_EXISTING_SOURCE_LIFECYCLE_AUDIT.md`、`BEIJING_V11_FINAL_QA.md`。

---

## 5. 已发生状态变化的来源校正清单（防错分类）

> 凡下例，不得按早期/旧状态描述。

1. **星海音乐厅 / GZSO / GZDJY（广州）**：均已有 Adapter + Runtime/真实验证（星海 TLS Schannel 修复、venue-split 修复；星海 ON_SALE 39/41 源自 `allowBuy=Y`；GSO 恒 UNKNOWN 诚实；GZDJY Adapter/Runtime 真实验证完成）→ **IMPLEMENTED / UNPUBLISHED**。**三者均未进入正式交付 input manifest，不得标记为 ACTIVE / 正式交付。** 跨源 14 重复（GSO↔星海）经 display-dedup 处理（版本门 1.1.0-provisional）。
2. **北京音乐厅 BMH**：`source_url` 空非代码缺陷，根因=11-22 过期观察；已重采集 + **新正式交付 `20261204-233607-566610`（当前指针）**，9 条真 URL，2 过去场次诚实空 URL。不得再报"BMH 无 source_url"。
3. **SZYYT**：正式增量交付 `20261204-161151-474484`（Task G，28 事件合并非替换）；BBC威尔士 UNKNOWN 有价未伪升 ON_SALE；Discovery=当前推广位卡面非全目录。
4. **SZDJY**：**工程完成 ≠ 真实接入** → 统一标 **DORMANT OBSERVE**。Adapter/离线 Runtime/E2E 完成，真实连接曾 WinError10061，实时列表空，无正式交付贡献。不得算作贡献源。
5. **SZBO**：历史 recon 标 READY_FOR_IMPLEMENTATION，**后续已成为正式来源（ACTIVE），不得列入 DEFER**（见 §1.2）。
6. **广东省文旅审批**：已具候选扫描能力（`gd_whly_approval`，全省 11 候选含 **7 条深圳**），但=**行政早期线索，非 Event 源**；证号多场身份保留（实体键=post_id 非 approval_id）。
7. **KAJIMOTO**：**低优先级全国来源，不是 DEFER**。真实 `ok_zero`（无未来中国会话）如实。
8. **Anticket**：严格**环上海**（5 事件/1 INCLUDED，城市归一 上海市→上海 过 CITY_TZ），发现面跨 苏州 但一律归一上海 —— **不得扩成全国**；**共享票务后端，非单一场馆来源**。
9. **CNSO vs CPO**：CNSO 已进正式交付（`20261201-201121-900717`，3 INCLUDED）；CPO Runtime 可接/M4 可消费但 **0 推荐行**（全 NEEDS_CHECK，无时钟），未进任何交付 input —— CPO 不是"交付源"。
10. **Verbier（Wu B2）**：只读隔离能力，独立于 Wu（`run_verbier_festival.py`），27 事件全进投影、**0 进推荐**（英文→恒 NEEDS_CHECK），未接 Runtime 主链。价值=2027-02 深圳驻场提前线索（尤其安托山/龙岗国际艺术中心，国内无第一方源），不作为源链推荐。
11. **SZSO**：日期缺失根因已查清**并已修**（星期唯一匹配过去年→丢弃已演旧场；date=None 保留 start_time）。不得再报为未修 bug；剩余无日期行=源端真实缺失，诚实 None。
12. **SHOAC**：program 补全已实现+真实运行验证，但 **0 推荐增量**（信息完整度价值，非推荐增益）。不得声称"SHOAC program 新增了推荐行"。

---

## 6. 来源重新启动条件

| 来源 | 重新启动条件（来自报告原文，均有依据） |
|---|---|
| 广州周报 / 广东文旅 / 北京文旅审批（审批类） | 审批→实际举办/变更/取消 状态闭环可用；覆盖全名录；结构化 场馆键/节目/票价；产品立项"审批候选"实体；北京另需 PDF 结构化/ToUnicode 或开放数据 API |
| SZDJY | 验证 `ticket.szdjy.net/proList` 新发现面（单独授权）；或实时 catid=236 列表重新非空；**不重新网络排障** |
| 中山公园音乐堂 | 官方活动 API 匿名稳定可读 + ≥1 候选第一方确认 + 有界去重（QA 已认定 net-new venue，未被覆盖） |
| 北京保利剧院 | 保利票务稳定官方列表 + ≥2 上游缺失场次 |
| BPAC / BSO | NCPA 总日历/官方日程稳定可核 **且** ≥1 独占高值完整古典 |
| Anticket（跨城） | 1125 外部门禁恢复（独立授权）+ owner 批准 CITY_TZ 扩表（当前未授权） |
| Damai / 猫眼 Maoyan | 非绕过式公开/合作 API；或产品立项 headless+反爬（不绕过） |
| 深圳湾文化广场 | **开业后触发复审** |
| 深圳光明文化艺术中心 | 官方独立古典排期出现 |
| 所有新城（南京/武汉/天津/香港…） | **统一前置 = owner 扩展 `CITY_TZ` + 城市归一行**（广州已满足）；香港另需独立时区/双语/渠道策略 |
| MCT（上海官方审批） | 文旅部 MCT 后端恢复 + 手动成功查询 |
| Wu / KAJIMOTO / Verbier | 官方给出逐场锚点或真实未来中国场次时自动/独立升 Event（无需代码改动或独立授权） |
| SSO / SPO | Runtime/正式交付状态**待核**：SSO 需 1125 后端恢复后逐场票态回补；SPO 需先确认是否立项 Adapter |

**通用前置（贯穿全部新城）**：`CITY_TZ`（冻结 {深,广,沪,京}）与 `_CITY_CANONICAL`（仅 沪京广深）是所有非城新推荐的门禁；除广州外均需 owner 扩展。

---

## 7. 下一批值得研究的来源及理由

> 三条独立评估（储备地图 + 增量审查 + 生命周期审计）收敛，按"若立项"优先级：

1. **广州大剧院 gzdjy.org**（P0）— 唯一"来源现成（IMPLEMENTED / UNPUBLISHED）+ 推荐读路径（CITY_TZ 已含广州）即通"，`searchV5` ASMX 契约全 VERIFIED。阻塞：实时目录近空 + 共享 piaowutong 后端门禁。
2. **中山公园音乐堂** — **北京最高值的待接入场馆源**（QA 认定 genuine net-new venue；若官方活动 API 匿名可读则超过其余北京 DEFER 源）；当前被 403/SPA 阻挡。
3. **SZDJY** — 工程已完成（DORMANT OBSERVE），卡在"非空实时样本/新发现面"；一旦 list 恢复即为深圳净增量。
4. **香港 HK Phil / 天津 tjyy8**（城市储备 A 梯队，独立策略）— `READY_FOR_IMPLEMENTATION`，但均受 CITY_TZ 前置阻塞（owner 决策）。
5. **存量激活（非新源）**：gzdjy/GSO/星海（IMPLEMENTED / UNPUBLISHED）推进正式交付；SHOAC program / SSO 1125 恢复后票态 / NCPA 详情 enrichment 为既有能力未交付项。

**不启动的候选**：大麦/猫眼（BLOCKED，仅非绕过式路径）、微信公众号（channel-of-record，采用精选账号策略）、美杰/HarrisonParrott/保利文化-演出/中国演出行业协会（仓库无证据，先界定）、CAHE/Armstrong/天桥盛世/大音文化/圣羽文化（域未证/停放/不可达）、星海演艺中心（运营伞，REJECTED）。

---

## 8. 证据充分度声明（哪些有据 / 哪些缺证 / 哪些需复验）

**结论来自已有报告的（可信基线）**：§1 各城市现有基线、§2 DEFER/OBSERVE 与储备城市状态、§3 全国池、§5 状态变化校正、§6 重新启动条件、§7 下一批候选 —— 均锚定到上列报告文件与日期。

**尚缺证据 / 不可断言状态的**：
- **美杰 / HarrisonParrott / 中国演出行业协会 / 保利文化 / 保利演出（全国司层面）/ Helltin** —— **全仓库无任何证据（NO EVIDENCE FOUND IN REPO）**，一律不写入任何状态、不作任何判定；需先界定身份与证据来源后再评。
- **SSO / SPO 的当前 Runtime / 正式 M4 交付贡献** —— 现有材料**不能证明**；历史 Adapter 线索（SSO `sso.py`、SPO 预检）不得写成当前 ACTIVE/正式交付。**待核**。
- **梅赛德斯-奔驰文化中心 / 前滩场馆** —— 仓库无证据（候选待核），未升级为 DEFER 或 ACTIVE。
- **Anticket 是否跨城**：官方文档仅"SH 定位 + 苏州发现面观察"，无跨区运行实证 → 保持环上海，扩源须先授权 CITY_TZ；共享后端覆盖 ≠ 场馆全演出覆盖。
- **SZDJY 新发现面（ticket.szdjy.net/proList）**：为后续建议，未实施未验证。
- **深圳龙岗国际艺术中心 / 深圳湾文化广场**：分别仅为 Verbier 早期线索 / 未开业，均非正式独立来源。

**需后续重新验证的**：
- 北京文旅审批 PDF 结构化/ToUnicode 提取成本（当前为评估值，实抓 OCR 未做）。
- 大麦/猫眼的"非绕过式公开/合作 API 是否存在"（当前仅"不存在于探测"）。
- 各新城官方域网络可达性（西安 xianch、武汉琴台 API 合约逆向、南京麦座/签名 API、广州保利/深圳演艺集团官方域）—— 本环境 .cn/geo 联通不稳所致，需国内侧复核。
- 上海 1125 门禁是否恢复（决定 Anticket/SSO 逐场票态是否可回补）。
- 北京旅游网分类误判修复（category2 拒绝路径）是否实施及效果（当前为 QA 建议，未实现）。

---

## 附：本报告边界遵守确认（修订版）

- ✅ 仅修改原报告 `SOURCE_PORTFOLIO_AND_DEFER_AUDIT.md`；未创建其他文件 / 顶层目录 / 平行报告。
- ✅ 未重新全量来源审计 / 未重新采集 / 未做逐场匹配 / 未开发 Adapter·Runtime·Parser / 未改任何 Python 代码·测试·配置·来源注册表·数据文件·Runtime·正式 M4 数据·`current_run.json`·历史归档·Notion。
- ✅ 原报告已有有效结论与历史证据**未丢失**（保留并沿用）。
- ✅ 未把候选误写成已验证来源；未把历史线索升级成当前正式接入状态；未因城市覆盖不对称擅自扩大来源建设范围。
- ✅ 区分 Adapter 存在 / Runtime 已完成 / 正式发布 / 正式 M4 交付；对无证据者写"待核"；共享票务后端覆盖 ≠ 来源完全覆盖。
- ✅ 本报告只提供决策材料，不自行决定接入或退出任何来源。
- ⚠️ 仓库无 `docs/` 目录，按要求未新建顶层目录；文件置于现有来源文档所在目录 `chordin_event_crawler/`（与 `SOURCE_TRUST_MATRIX.md` 等并存）。若后续建立 `docs/` 分类，可移入。
