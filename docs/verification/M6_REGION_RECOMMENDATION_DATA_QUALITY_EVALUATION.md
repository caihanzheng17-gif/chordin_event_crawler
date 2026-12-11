# M6 北京 / 上海 / 深圳现有地区推荐数据质量评估

- 审查对象：正式交付 `20261201-201121-900717`（当前 `current_run.json` 指针）
- 审查日期：2026-12-02（项目时区）
- 性质：只读产品数据质量评估。复用正式产物（manifest / CSV / inputs NDJSON）与既有报告做证据核验。
- 边界：不修改代码、Frozen Core、来源 Adapter、推荐规则、正式指针与历史归档；不编辑 Notion；不发布新交付；不改变 `current_run.json`。

---

## 1. 执行摘要

当前正式交付在**数量与结构上有效**：与上一正式交付（`20261127-231338-240598`）相比仅新增 CNSO 3 条推荐，上海/北京既有/深圳逐条无变化，CNSO 纳入为北京第一阶段正式交付，无异常身份变化、无重复、窗口判断正确。

但面向**产品可用性**，交付存在一个清晰且结构性的核心短板：**61 条 INCLUDED 推荐中只有 18 条（29.5%）具备可确认的 ON_SALE 票价与售票状态（"可行动"），其余 43 条票务 UNKNOWN，其中多数连价格都没有。**

- **北京 30 条 INCLUDED**：25/30 来自 NCPA（全部无 program / performers / price，票务全 UNKNOWN，source_url 为栏目级非逐场）。**可行动（ON_SALE）仅 2/30。**
- **上海 21 条 INCLUDED**：SHOAC 贡献 13 条且全 ON_SALE 有价，上海音乐厅 2 条 ON_SALE——**可行动 15/21，是三个地区中唯一接近可用的**。
- **深圳 10 条 INCLUDED**：szyyt 7 条有价但票务全 UNKNOWN，szso 2 条无价无票，**可行动仅 1/10（szbo）**。

结论：**M6 现有地区数据在"结构完整、来源并入、无缺陷"层面已达到阶段性完成；但在"内容详情 + 票务可行动性"层面尚未达到足以支撑真实产品使用的成熟度**，尤其北京与深圳。这属于**数据可用性/展示策略**约束，不是采集或推荐链路的缺陷——当前规则如实保留了 UNKNOWN，不得为了增加可行动数量而伪造票务或降低标准。

是否具备"开始下一批地区建设"的条件：**数量与架构层面已具备；但建议先完成 NCPA 详情/票务提升的 P0，并明确"非可行动推荐（UNKNOWN 票务、无价）"的产品呈现口径，再扩大地区**，否则把当前的非可行动结构复制到新地区会放大同一问题。

---

## 2. 当前正式交付基线（证据核验）

对照正式产物核实（非仅本任务提示词）：

| 指标 | manifest 实测 |
|---|---|
| delivery_id | `20261201-201121-900717`（`current_run.json` 指向，原子切换） |
| 输入 | 11 个，全部 `evidence_level=REAL_RUNTIME` |
| observations | 610 |
| events_projected | 573 |
| recommendable rows | 99 |
| INCLUDED / OUTSIDE_WINDOW | 61 / 38 |
| rebuild | PASS |
| run_id_conflicts | {} |
| cross_source_fid_groups | 7 |
| 重复 event_id | 0 |

地区 INCLUDED（按 CSV `city` × `recommendation_status=INCLUDED` 实测）：北京 30、上海 21、深圳 10，合计 61；与报告一致。

---

## 3. 地区质量评估

### 3.1 北京（INCLUDED 30，推荐行 35）

| 来源 | INCLUDED | ON_SALE | 有价 | 有 program | 有 performers | 备注 |
|---|---:|---:|---:|---:|---:|---|
| NCPA | 25 | 0 | 0 | 0 | 0 | 全部票务 UNKNOWN；source_url 栏目级 `/ycgp_220/` |
| CNSO | 3 | 0 | 0 | 3 | 3 | 12-10/12-18/12-26，无价无票 |
| 北京音乐厅 | 2 | 2 | 2 | 0 | 0 | source_url 为空 |

- **来源高度集中**：NCPA 占 25/30 北京 INCLUDED。这是北京核心供给来源，但也是详情/票务缺失最重的来源。
- **可行动性最弱**：2/30（6.7%）ON_SALE。
- CNSO 3 条为北京第一阶段交付的净增量，身份/URL/分类正确。
- 未发现真实场次被**错误排除**；CNSO 14 条 NEEDS_CHECK 是按规则如实排除（缺钟点/缺音乐分类证据），非误排除（见 §6）。

### 3.2 上海（INCLUDED 21，推荐行 32）

| 来源 | INCLUDED | ON_SALE | 有价 | 有 program | 有 performers | 备注 |
|---|---:|---:|---:|---:|---:|---|
| SHOAC | 13 | 13 | 13 | 0 | 0 | 全 ON_SALE、全有价、逐场 URL 完整 |
| meet-in-shanghai | 5 | 0 | 5 | 0 | 0 | 有价、票务 UNKNOWN |
| 上海音乐厅 | 2 | 2 | 2 | 2 | 0 | 全 ON_SALE |
| anticket | 1 | 0 | 1 | 1 | 0 | source_url 为空 |

- **三地区中质量最高**：15/21（71%）INCLUDED 可行动；上海音乐厅 program 完整。
- 来源较多元（4 个来源），未过度集中单源。
- SHOAC program / performers 缺失是相对主要的内容缺口（见 §4）。

### 3.3 深圳（INCLUDED 10，推荐行 32）

| 来源 | INCLUDED | ON_SALE | 有价 | 有 program | 有 performers | 备注 |
|---|---:|---:|---:|---:|---:|---|
| szyyt | 7 | 0 | 7 | 7 | 6 | 有价有节目，但票务全 UNKNOWN |
| szso | 2 | 0 | 0 | 2 | 2 | 无价无票 |
| szbo | 1 | 1 | 1 | 1 | 1 | 唯一可行动 |

- **可行动性低**：1/10（10%）。szyyt 虽 content 完整（有节目/阵容/价），但票务 UNKNOWN，无法确认可售。
- OUTSIDE_WINDOW 偏多（szyyt 17 条在窗外，多为 2027 场次），属窗口滚动正常。

---

## 4. 关键字段完整性（99 条 recommendable 行实测）

| 字段 | 99 行覆盖率 | 主要缺失来源 | 缺失归属 |
|---|---|---|---|
| event_name | 99/99 | — | 完整 |
| event_date | 99/99 | — | 完整（与窗口比对无越界 bug） |
| start_time | 99/99 | — | 完整（注：可达 VERIFIED 需时钟；NEEDS_CHECK 场次不在此集） |
| venue | 99/99 | — | 完整 |
| venue_hall | 82/99 | cnso 3、szso 6、北京音乐厅 3、meet 5、LeYou 部分 | 多为来源未提供厅级 |
| program | 41/99 | NCPA 29、SHOAC 16、LeYou 9、北京音乐厅 3 | **来源未公开/未结构化**（见下） |
| performers | 34/99 | NCPA 29、SHOAC 16、LeYou 9、上海音乐厅 4、北京音乐厅 3、anticket | 同上 |
| ticket_price | 61/99 | NCPA 25、cnso 3、szso 4 | 来源未提供/接口受限 |
| ticket_status | 99/99 | 但 UNKNOWN 74 / ON_SALE 25 | 保留真实状态，未推断 |
| source_url | 93/99 | 北京音乐厅 3、anticket 3 | **Adapter/来源未产出逐场 URL**（6 条为空） |
| ticket_saleable | — | True 25 / False 74 | 与 ON_SALE 一致 |

### 字段缺失原因分类（关键区分）

**A. 来源公开但被降级（数据已存在但未进入最终输出）：**
- **NCPA source_url**：observation envelope 保存了**逐场** `/ycxm/...` 地址（实测 70 条逐场 URL、各不相同），但 `event_json.source_url` 与 CSV 统一为栏目级 `/ycgp_220/`。这是 M6 来源链接修复的**刻意降级**：逐场 ycxm 链接实测 404 死链，故用可访问（HTTP 200）的栏目链接替换以避免死链。用户可到达官方栏目页，但**无法一键直达该场次**——逐场核验成本提升。
- **NCPA program/performers/price**：observation 阶段即全空，官方日历/列表 API 不含这些字段，详情补全受"product→详情映射不可及、wticket 接口繁忙"外部阻塞（`M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT.md`、`M7_NCPA_DETAIL_IDENTITY_LINKAGE_REPORT.md`）。**属来源侧能力缺口 + 已知被阻塞的 enrich 项，非 adapter 提取失误。**

**B. 来源未公开 / Discovery 层无此字段（Adapter 无法提取，非缺陷）：**
- **meet-in-shanghai（LeYou）**：program / performers 全空（0/9），仅 Discovery 层提供价格。来源 JSON 不供内容字段。
- **SHOAC**：program / performers 全空（0/16），Discovery/detail 层当前未产出结构化节目/演出者；既有报告记为"留空如实"。
- **cnso**：price 空（0/3），官方详情页无票价字段；performers/program 已完整（3/3）。
- **szso**：price 空（0/6），来源无票价字段。
- **北京音乐厅**：program / performers / source_url 全空（3 行全缺），官方列表/场次 API 无结构化节目、演出者与可用逐场链接（`M7_BEIJING_CORE_DELIVERY_FIELD_GAP_REVIEW.md`）。
- **anticket**：source_url 空（3 行），adapter 未产出逐场链接；performers 空。

**C. 已在最终输出但为真实 UNKNOWN 语义：**：NCPA 25、cnso 3、szso 2、szyyt 7、meet 5、anticket 1 的 ticket_status=UNKNOWN 均为来源侧无售票态，**如实保留**，正确。

---

## 5. 来源实际贡献与价值

### 全国来源（独立分类，不归入任何地区）
| 来源 | 当前交付贡献 | 判断 |
|---|---|---|
| Wu Promotion | 0 条（未列入当前 11 输入；历史真实 run 0 事件） | 有能力（巡演/新闻/逐场），但当前窗口无逐场产出；**维持现状**，未来由官方逐场页驱动 |
| KAJIMOTO | 0 条（同上） | 同 Wu；代理艺术家排期决定，**维持现状** |

### 北京地区来源
| 来源 | 贡献 | 价值判断 |
|---|---|---|
| NCPA | 25 INCLUDED（全部非可行动） | **稳定产生推荐价值（数量），但详情/票务缺口最大**；最值得补齐详情/票务能力 |
| 北京音乐厅 | 2 INCLUDED（可行动） | 少而可用；source_url 空需解决可追溯性 |
| CNSO | 3 INCLUDED + 14 NEEDS_CHECK | **新增稳定增量**；14 条待官方详情页升级后进入推荐 |
| CPO | 0（14 条 NEEDS_CHECK，未列入输入） | 有价值（含真实曲目/阵容），但季节页无钟点→全不可推荐；**维持现状**，等逐场程序页 |

### 上海地区来源
| 来源 | 贡献 | 价值判断 |
|---|---|---|
| SHOAC | 13 INCLUDED（全可行动） | **上海最大、最可用贡献源**；仅缺 program/performers |
| LeYou（meet-in-shanghai）| 5 INCLUDED（有价无票） | 覆盖补充；Discovery 层天然缺内容字段 |
| 上海音乐厅 | 2 INCLUDED（可行动，program 全）| **内容最完整来源之一** |
| Anticket | 1 INCLUDED（有价无票） | 补充；source_url 空 |

### 补充来源（独立分类）
| 来源 | 贡献 | 价值判断 |
|---|---|---|
| Verbier Festival Shenzhen | 0 条推荐（27 场 NEEDS_CHECK，未列入当前输入） | **有真实价值内容（2027-02-09~18 深圳音乐厅/安托山 27 场）**，但全英文节目→中文关键词 classifier 恒 None→不可推荐；属**产品级英文识别边界**，见 §6。不归入北京/全国来源。 |

---

## 6. NEEDS_CHECK 与推荐边界

推荐硬规则（`pipeline/recommend.py`）：`is_recommendable = data_status == VERIFIED AND music_scope == CLASSICAL`。**NEEDS_CHECK 永不进入推荐 CSV**——这是设计，非缺陷。

### CNSO：17 投影，3 推荐 + 14 NEEDS_CHECK
- 14 条中：部分缺`start_time`（官方详情页无开场时间），部分 `music_scope=None`（分类证据不足→classify 如实 None→validate 置 NEEDS_CHECK）。
- 12-18 曾出现 None/NEEDS_CHECK 系旧快照缺结构化曲目证据，现真实详情页含柴科夫斯基曲目已如实转 VERIFIED（`M7_CNSO_SCHEDULE_RUNTIME_INTEGRATION.md` §3）。
- **实际价值**：14 条是"信息已核实为真实古典未来场次但缺时间/分类证据"的候补，**等官方详情补全即可自然升级**；无需改分类器。
- 处理：**保留 NEEDS_CHECK，不强行纳入；滚动窗口真实复跑后按新 NDJSON 重复现有流程。**

### CPO：14 条 NEEDS_CHECK（未进当前输入）
- 季节日程页无逐场钟点 → `start_time=None` → NEEDS_CHECK → 不可推荐；即使列入输入也只进投影（`M7_CPO_BEIJING_SOURCE_INCREMENTAL.md` §10）。
- **实际价值**：含真实曲目/指挥/阵容，是"内容可行动但缺时钟"的候补。
- 处理：**等 2026-27 逐场 `art_1701` 程序页（带 19:30）发布后自然升级**；届时入口切逐场页。无需现在投入。

### Verbier：27 场 NEEDS_CHECK（未进当前输入）
- **全部英文节目/演出者/标题** → 中文关键词 classifier（古典作曲家/形式词/乐器均为中文模式）无命中 → `music_scope=None` → NEEDS_CHECK → 不可推荐；票务恒 UNKNOWN。
- **这是三类中最不同的**：CNSO/CPO 缺的是"场次自身信息"，Verbier 缺的是"classifier 对全英文节目无法识别"。这是**产品级英文节目识别缺口**，不是数据缺陷。
- **实际价值**：27 场为真实、可确认的深圳国际音乐节档位（2027-02-09~18），内容价值高，但当前交付 0 贡献。
- 处理：**不修改 classifier/规则强制纳入**。若产品希望覆盖此类英文节目，须独立立项（中文/结构化节目映射或英文识别扩展）——而该立项会影响推荐口径，属于产品决策，不应在评估阶段自行实施。

---

## 7. 当前主要产品数据缺口

按对用户体验的实际影响排序：

1. **票务可行动性（P0）**：61 条 INCLUDED 仅 18 条（29.5%）可确认购买（ON_SALE+有价）；43 条票务 UNKNOWN，其中北京 NCPA 25 条连价格都没有。用户无法在数据内完成"看票价→确认可购"的关键决策。
2. **NCPA 详情缺失（P0）**：北京 25 条核心推荐无 program / performers / price；用户无法判断内容与阵容，需自行跳官方。这是北京可行动性=2/30 的直接主因。
3. **逐场可追溯性（P1）**：NCPA 为栏目级 URL（非逐场）；北京音乐厅 3 条与 anticket 3 条 source_url 为空；用户无法一键直达具体场次。
4. **内容字段缺失（P1）**：SHOAC（13 条）、LeYou（9 条）无 program/performers；缺少节目/阵容影响内容判断。
5. **英文节目识别（P2/产品立项）**：Verbier 等英文节目被 classifier 恒判不可推荐，覆盖不到国际化内容。

**不为凑数制造任务**：上述均已由实测/现有报告证实；未被证实影响的部分（如 NCPA 字段缺是否改变排序）在报告中如实标注 UNKNOWN，不臆断。

---

## 8. P0 / P1 / P2 改进建议

### P0（直接影响推荐可信度或用户判断）
| 项 | 说明 | 证据 |
|---|---|---|
| P0-1 NCPA 详情/票务补全 | 官方暴露可访问、可归属的逐场详情映射或票务字段后，补 program/performers/price；在此之前**保持 UNKNOWN/空，不在展示层伪装** | field-gap 实测：NCPA 25/25 空；`M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT`、`M7_NCPA_DETAIL_IDENTITY_LINKAGE_REPORT` 外部阻塞 |
| P0-2 明确"非可行动推荐"展示口径 | 对 ticket UNKNOWN / 无价 INCLUDED 条目的产品化呈现（显式"待核实/票务未知/未提供"），避免用户把 UNKNOWN 误读成停售/免费 | 43/61 INCLUDED 为 UNKNOWN；`M7_BEIJING_CORE_DELIVERY_FIELD_GAP_REVIEW` 建议显式 UNKNOWN 语义 |

### P1（明显提升推荐信息完整性）
| 项 | 说明 | 证据 |
|---|---|---|
| P1-1 NCPA 逐场链接复核 | 仅当逐场 URL 实测可访问且归属同场，才写回 Event；仍不可访问则保持栏目级并明确标识，不伪造 | observation envelope 有逐场 URL、Event 转栏目级（实测 70→统一 ycgp_220） |
| P1-2 SHOAC / LeYou 内容字段 | 在官方可访问详情证据下评估最小 program/performers 提取（SHOAC 为上海可行动主体，补齐内容收益最大） | SHOAC 16/16 空 program/perf；项目详情页是否结构化需只读核验 |
| P1-3 北京音乐厅 / anticket 逐场 URL | 以只读证据确认官方 API/页面是否有可用逐场链接；有则局部映射，无则展示层提示"不提供直达链接" | 均 3 行 source_url 空 |

### P2（持续运营阶段逐步完善）
| 项 | 说明 | 证据 |
|---|---|---|
| P2-1 英文节目识别（产品立项） | 若覆盖国际音乐节内容，为 classifier 增加英文古典节目识别或结构化节目映射；**属推荐口径变更，需产品决策** | Verbier 27 场全英文→恒 NEEDS_CHECK |
| P2-2 CNSO / CPO 滚动纳入 | 官方详情页升级（CNSO 补时间、CPO 逐场程序页）后真实复跑并入正式交付 | CNSO 14 / CPO 14 待升级 |
| P2-3 国际/巡演来源（Wu/KAJIMOTO/Verbier）未来窗口纳入 | 当逐场事件真实出现并落在窗口时按现有流程并入；当前 0 场属运行时点事实非缺陷 | 当前 11 输入不含三源 |

---

## 9. M6 阶段完成度判断

**结论：**

- **是否具备阶段性完成条件：有条件地"是"。** 在"来源并入、结构完整、无缺陷、北京第一阶段正式交付"口径下，M6 已可视为阶段性完成——CNSO 已入链，三地区数量达标且逐条与报告一致，无数据质量缺陷（非缺失字段导致）。
- **必须解决的问题（完成前不可跳过）**：
  1. NCPA 详情/票务（program/performers/price/逐场票态）——北京 25 条核心推荐无法行动的直接阻塞（P0-1）。
  2. 非可行动推荐的产品展示口径——43/61 UNKNOWN 如何呈现，否则用户信任受损（P0-2）。
- **可留待持续运营**：CNSO/CPO 滚动升级、SHOAC/LeYou 内容补充、地方音乐厅/anticket 逐场 URL、英文节目识别产品立项。
- **是否具备开始下一批地区建设：暂不建议立即开始。** 结构/架构已就绪，但把当前"北京 2/30、深圳 1/10 可行动"的非可行动结构复制到新地区会把 P0 问题放大。建议先完成 P0-1/P0-2，或至少在扩地区时引入"可行动占比"作为新地区交付门槛。

**一句话**：M6 现有地区在**架构与数量**上完成，在**产品可行动性**上未完成；核心矛盾是"推荐了很多，但多数（尤其北京/深圳）用户无法在数据内完成购票决策或核实内容"。

---

## 10. 证据路径

- 正式交付：`M4_S3_RUNS/20261201-201121-900717/m4_s3_manifest.json`、`m4_s3_recommendations.csv`、`inputs/*.ndjson`
- 指针：`M4_S3_CURRENT/current_run.json`
- 既有报告：`M7_BEIJING_PHASE1_FORMAL_DELIVERY.md`（本交付发布）、`M7_BEIJING_CORE_DELIVERY_FIELD_GAP_REVIEW.md`、`M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT.md`、`M7_NCPA_DETAIL_IDENTITY_LINKAGE_REPORT.md`、`M7_CNSO_SCHEDULE_RUNTIME_INTEGRATION.md`、`M7_CPO_BEIJING_SOURCE_INCREMENTAL.md`、`M7_VERBIER_RUNTIME_M4_INTEGRATION.md`

## 11. 局限声明

本报告为**只读评估**，未重做网络探测（故对"页面正文是否另有信息"等以既有预检为准，标注 UNKNOWN）；未修改任何代码/数据/指针。所有"可行动/缺失"数字以 `20261201-201121-900717` 的 CSV/manifest 实测为准。NCPA 字段缺失是否改变推荐排序/用户实际点击等**无因果证据**，如实标记 UNKNOWN，不臆断。
