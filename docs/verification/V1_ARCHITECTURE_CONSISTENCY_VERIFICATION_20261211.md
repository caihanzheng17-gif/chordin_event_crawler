# V1 架构一致性验证报告

- **日期**：2026-12-11
- **范围**：依据 2026-12-10 至 2026-12-11 确认的新五层架构方向（Discovery / Project Lead / Concrete Event Confirmation / Evidence Claim & Fact Assessment / Existing Event Pipeline & M4），对现有代码、数据库、真实运行数据进行一致性验证。
- **方式**：只读验证（多路只读调查 + 真实代码 / 真实 SQLite / git 历史核验）。未重新采集、未重建数据库、未切换 current_run、未改动正式 delivery 指针、未修改任何 Frozen Core / Event V1.1 / 数据库结构与数据。

---

## 1. 执行环境与 Git 基线

- 仓库：`C:\Users\98593\Documents\Chordins\chordin_event_crawler`
- 分支：`master`
- 起始工作区：干净（`nothing to commit, working tree clean`）
- 最近提交基线：`66f8d3f docs: record final push state in phase closeout report`（HEAD）
- **当前正式 delivery 指针（验证期间未动）**：`M4_S3_CURRENT/current_run.json` → `delivery_id = 20261210-145414-247553`
- 数据资产（代码 `.py`、数据库 `.db`、`.json`、`.csv`）在验证期间均未改动。

---

## 2. 五层架构现状（一句话总览）

仓库**不存在字面上的五层统一包/模块边界**。产品文档将架构描述为四层（Discovery / Normalize+Extract / Identity-Dedup / Decision-Consume），证据层为 NDJSON 权威 + SQLite 投影；Discovery 实际散布在各 adapter 内。新增的"全国项目线索层"（`wu_project_lead.py`）是与既有 Event Pipeline **完全隔离的旁路存储**，尚未形成 L2~L4 所述的项目生命周期 / 证据 / 事实体系。各层真实实现与目标架构的差距逐项如下。

---

## 3. V1-A Discovery 验证

**结论：部分实现。**

| 检查点 | 结论 | 证据 |
|---|---|---|
| 全国与城市源统一发现语义 | **确认未统一** | 全国源 Wu 为"项目 + 按城 Stop"抽象（`wu_promotion.py:803-859`）；城市源各自独立 `discover`/`parse_*` 直产场次 Event；无共享发现契约（`S0_ENGINEERING...:26,181`） |
| 全国源发现跨城项目及具体场次 | **已通过真实数据验证** | Wu 全国层发现跨城项目 + Stop；真实 DB `._.m7_wu_national_real/wu_national_project_leads.db` 32 项目，Gerstein=广州+深圳 STOP_CONFIRMED |
| 是否包含香港 | **全国项目线索层缺失**；KAJIMOTO 单独覆盖香港 | `wu_project_lead.py` `_DEFAULT_CITIES` 仅 上海/广州/深圳/北京（:121），DB 无香港；`kajimoto.py:69-71` `CHINA_CITY_SET` 含香港；城市源 hkphil/hkaf/lcsd 已 ACTIVE |
| 直接发现项目与具体场次 | **已通过代码验证，边界清晰** | `run_wu_project_lead.py`（项目，线索永不 Event :187-188）vs `run_wu_promotion.py`（具体场次 Event 经 audit→sqlite） |
| 保存来源内容身份 | **部分**（仅 URL 指针，无内容 hash/指纹） | 各层存 `source_url`；无发现内容指纹（SOURCE_TRUST_MATRIX:173-176 列为 P1/P2 缺口） |
| 保留内容版本及历史 | **部分且不一致** | source_tracker `changes` 表有 before/after（:176-189）但仅 gzdjy/cpo 且数据只见单轮 CREATED；Wu 项目线索库 `current` 被覆盖无历史；事件证据层 NDJSON append-only |
| 支持增量更新 | **部分实现，无跨轮实证** | Wu upsert by stable-key 保留 first_seen（机制在）；真实 DB 32 行全 first_seen==last_seen（单轮）；gd_whly 每轮整文件重写 |
| 覆盖历史/重复发现/丢来源关联 | **部分风险** | Wu `current` 覆盖丢历史；同巡演按 project_key 去重（ok）；source_url 保留首个关联不易丢 |
| 来源能力描述或等价机制 | **仅有文档，无运行时 registry** | `SOURCE_TRUST_MATRIX.md` 逐源能力矩阵与代码对应，但无 runtime source registry；等效运行时探针有 `source_tracker`+`probes`（gzdjy/cpo） |
| 发现项目与发现具体场次边界 | **已通过代码验证，明确** | `wu_project_lead.py` ProjectLead "NEVER an Event"；双入口分离 |

**Discovery 关键差距/风险**：① 无统一发现层抽象（新源接入重造轮子）；② 全国项目线索层不存版本历史、无法回溯成熟度演变；③ 全国层缺香港覆盖；④ 增量机制未经多轮真实数据实证；⑤ 能力描述仅文档。

---

## 4. V1-B Project Lead 验证

**结论：数据模型与隔离已实现；生命周期状态机与多对多关联未实现。**

| 检查点 | 结论 | 证据 |
|---|---|---|
| 实体定义 | **已实现（数据模型）** | `ProjectLead` dataclass：key/group/window/city_maturity/first_seen/last_seen（`wu_project_lead.py:65-79`） |
| 生命周期状态机（INACTIVE=Adaptive / CLOSED=Explicit、状态转移） | **确认缺失（仅设计目标）** | 全代码无 INACTIVE/CLOSED/Adaptive/Explicit/lifecycle（项目层）；只有 per-city maturity `STAGE_ANNOUNCED/STOP_CONFIRMED`（:56-58）；无显式状态转移函数 |
| Many-to-Many 项目↔场次 + 关联证据 + 候选保留 | **确认缺失** | 真实 DB `project_leads` 仅单表；无 junction 表、无 evidence 列、无候选关系持久化 |
| 增量更新：新城市场次加入既有项目 / 保留场次身份 / 局部更新 | **部分实现** | stable-key upsert + first_seen 保留（ok）；但 city_maturity 整字典重建覆盖、无单调保留、项目层无 Event 身份概念 |
| 项目生命周期独立于 Event Lifecycle | **已通过代码验证** | `wu_project_lead.py` imports 仅 `wu_promotion`+stdlib，独立 SQLite，不触 Event/M4/Frozen Core |

**Project Lead 关键差距/风险**：① 最大差距＝目标要求的 INACTIVE/CLOSED 生命周期、多对多关联、关联证据、候选保留均无，当前仅"全国巡演 per-city maturity 快照 + 旁路存储"；② 整字典覆盖导致已确认停靠在来源滚动时回退/丢失成熟度；③ 无窗口项目以标题派生 key，标题变化产生孤儿残留；④ 语义分裂（Wu city_maturity vs CPO early-lead maturation 两套模型）。

---

## 5. V1-C Evidence Claim 验证

**结论：未实现（判真项）。**

> **Evidence Claim 独立持久化 === 未实现。** 全仓库无 `evidence_claim`/`claim`/`assertion` 模块、函数或数据表；所有 `.db` 均无 claim/evidence/fact/history 表。

| 检查点 | 结论 |
|---|---|
| Claim 身份 / 来源身份 / Discovery 版本 / Predicate / Subject-Object / 内容 / 首现 / 最近观察 / 历史版本 / 撤回态 / 独立性分类 / 证据派生 | **全部确认缺失**——无任何独立 Claim 结构 |
| INDEPENDENT / DERIVED / UNKNOWN 独立性分类 | **确认缺失**；无法识别转载/同源派生为"非独立证据" |
| 相关唯近似物是"关系层/派生审计层"而非 Fact 系统 | `cross_source_matching.py` 的 `evidence` 仅是匹配原因字符串列表（:333-450）；`candidate_index.py` merged/confirmed 恒 False（:100-111）；`quality/freshness` 是派生只读审计层，不写回 |

**不得把以下误报为 Evidence 系统**：`observations` 事件原始快照表、`cross_source_matching` 的匹配原因、`quality` 的 PASS/WARN/FAIL、`review_log` 候选审查账本——它们都是来源解析结果 / 派生审计 / 候选关系层，**不是**独立持久化的 Evidence Claim。

---

## 6. V1-D Fact Assessment 验证

**结论：未实现（判真项）。**

> **Fact Assessment 独立机制 === 未实现。**

| 检查点 | 结论 |
|---|---|
| 独立事实评估机制 | **确认缺失**——无事实评估模块/表 |
| 记录评估依据 / 保留历史评估 / 支持证据冲突 / 重新评估 | **全部缺失** |
| 字段级确认门槛（时间/场馆/艺术家/票态/取消态各不同门槛） | **缺失**——`quality`/`quality_flags` 是整事件规则，无字段级门槛 |
| Predicate 级证据时效（非统一 TTL） | **缺失**——`freshness.py` 单一 `DEFAULT_MAX_AGE_DAYS=30`（:32）是统一 TTL，且"票态应短、身份应长"的时效无法表达 |
| 不简单用最新来源覆盖历史事实 | **违反**——`sqlite_store._project_events`（:246-300）按"最新观察覆盖"latest-wins，某来源最新错值会直接覆盖为当前事实 |

---

## 7. V1-E 撤回、纠错和反证验证

**结论：部分实现（过渡视图正确，但无事实级/来源级持久化）。**

| 检查点 | 结论 | 证据 |
|---|---|---|
| 来源撤回 = Local（仅作用来源及其证据，不自动删所有关联 Event） | **确认缺失**（无撤回持久化、无 Local 作用域） | 全代码无 `retract`/`withdraw`/撤回语义 |
| 纠错与事实变化 = Explicit（区分来源改错/事实变化/系统误判/新证据推翻） | **部分**：`event_transition.py`/`event_diff.py` 只读过渡视图已正确区分 ABSENT≠取消、SOLD_OUT≠取消、时间变化≠改期（:12-23,:49-55）；但无 Explicit 分类持久化、无原始/修正 Claim 与评估历史 | |
| 反例规则（抓取失败≠事实失效等 7 条） | **部分正确**——过渡视图层面规避了多数反例误判；但无持久化历史可追溯"撤回后只作用来源证据" | |

---

## 8. V1-F Event Pipeline 接口验证

**结论：边界保护完整，确认通过。**

| 检查点 | 结论 | 证据 |
|---|---|---|
| Project Lead 绝不直接创建推荐 Event | **确认（代码+运行器双重验证）** | `wu_project_lead.py` 模块声明 + `run_wu_project_lead.py:187` 显式 "NEVER Events"；只写自有 SQLite |
| Evidence Claim 是否绕过既有验证 | **不适用**——不存在独立 evidence 系统，故无绕过路径；所有 Event 必经 build_event→validate |
| 保留 Event V1.1 边界 | **确认** | new 逻辑只读复用或 isolation |
| 保护 Frozen Core（7 文件） | **确认（git 历史）** | 保护清单 7 文件：`models/event.py`、`pipeline/dedup.py`、`identity.py`、`event_diff.py`、`event_lifecycle.py`、`quality_flags.py`、`validate.py`；唯一触碰提交 = 打包基线 `5c713e8`；Wu/M4 提交未触碰；`git diff HEAD` 为空 |
| 保持推荐资格规则 | **确认** | `recommend.py:29-38` is_recommendable = VERIFIED + CLASSICAL；`recommendation_filter.py:24` UNKNOWN 票态保留 |
| 权威数据与展示去重分离 | **确认** | `fold_m4_s3_cross_source_display.py` 只读 CSV+sidecar 写独立展示产物、有版本门（:140-172），绝不写权威 |

---

## 9. 相关代码文件与关键位置索引

见上文各节行号引用。核心文件清单：

- **Discovery / Project Lead**：`chordins_core/sources/wu_project_lead.py`、`wu_promotion.py`、`related_sources.py`、`probes.py`、`kajimoto.py`、`gd_whly_approval.py`；脚本 `run_wu_project_lead.py` `run_wu_promotion.py` `run_source_tracker.py`
- **Event 主链 / M4**：`pipeline/recommend.py`、`recommendation_filter.py`、`build_event.py`、`validate.py`、`session_split.py`、`sqlite_store.py`；`scripts/run_m4_s3_recommendations.py`、`publish_m4_s3_current.py`、`render_m4_s3_current.py`、`fold_m4_s3_cross_source_display.py`
- **关系层 / 派生审计层（非 Fact 系统）**：`pipeline/cross_source_matching.py`、`candidate_index.py`、`bridge_candidate.py`、`review_log.py`、`source_tracker.py`
- **Frozen Core**：`models/event.py`、`pipeline/dedup.py`、`identity.py`、`event_diff.py`、`event_lifecycle.py`、`quality_flags.py`、`validate.py`（均未改动）

---

## 10. 数据库与真实样本证据

| 库 | 结构 | 证据意义 |
|---|---|---|
| `.m7_wu_national_real/wu_national_project_leads.db` | 仅 `project_leads` 单表，32 行，全 first_seen==last_seen | Project Lead 真实存在但无生命周期/多对多/历史 |
| 根目录 `wu_national_project_leads.db` | **0 字节空文件** | 非工程产物，勿混淆 |
| 其余 `.db`（`.m6_*`/`.m7_*`/`.r4_*` 等 20 个） | 仅 `crawl_runs`/`observations`/`events` 三表 | 无 claim/evidence/fact/withdrawn 表 → Evidence/Fact 未实现 |
| `.m7_source_tracker_demo/tracker.sqlite` | probe_runs/entities/changes，14 changes 全 CREATED | 版本历史机制存在，但数据未现多轮差异 |
| sqlite_store `_project_events` | latest-wins 覆盖（:246-300） | 违反"不简单用最新覆盖历史" |

---

## 11. 已实现 / 部分实现 / 未实现能力汇总

### 已实现（真实代码+数据验证）
- Discovery：全国项目发现、项目线索↔具体场次边界分离、跨城 Stop 发现、source_url 留存、项目 stable-key 去重、广东审批候选层、KAJIMOTO 香港覆盖。
- Project Lead：数据模型字段、per-city maturity、独立 SQLite 单表、stable-key upsert、与 Event/M4/Frozen Core 完全隔离。
- Event Pipeline：Project Lead 绝不提升为推荐 Event；Frozen Core 保护；推荐资格规则；权威数据与展示去重分离；候选→确认→Event 路径。

### 部分实现
- Discovery 增量更新（机制在、无多轮实证）、版本历史（仅 source_tracker 且 gzdjy/cpo、数据未实证多轮）、来源内容身份（仅 URL 无 hash）。
- Project Lead 增量更新（stable-key upsert 但 city_maturity 整覆盖）。
- 撤回/纠错反例规则（`event_transition`/`event_diff` 过渡视图正确，无持久化）。

### 确认未实现
- **Evidence Claim 独立持久化**（身份/谓词/主客体/独立性/撤回/历史/派生）。
- **Fact Assessment 独立机制**（字段级门槛/Predicate 级时效/历史评估/冲突裁决/重评）。
- **来源撤回 Local / 纠错 Explicit 的持久化分类**。
- **Project Lead 生命周期状态机（INACTIVE=Adaptive / CLOSED=Explicit）**。
- **Project↔Event Many-to-Many 关联表 + 关联证据 + 候选关系保留**。

---

## 12. 真实风险及其影响

1. **判真风险（最高）**：将 `cross_source_matching` 的匹配原因、`observations` 快照、`quality` 结果误报为"已实现 Evidence/Fact 系统"——真实代码无独立 Claim 身份与独立性分类，转载/同源派生无法识别。
2. **事实覆盖风险**：sqlite_store latest-wins 会以某来源最新错值覆盖为"当前事实"，无字段级确认门槛。
3. **统一 TTL 风险**：`freshness.DEFAULT_MAX_AGE_DAYS=30` 无法表达"票态短时效、场馆/身份长时效"。
4. **项目成熟度丢失风险**：project-lead `current` 整字典覆盖，来源滚动时已确认城市会回退且无历史可查。
5. **无跨轮实证风险**：所有增量/长存能力仅在代码层，真实 DB 均为单轮。
6. **语义分裂风险**：Wu city_maturity 与 CPO early-lead maturation 两套"线索"模型无统一生命周期。

---

## 13. 与目标架构的差距（最小事实清单）

| 目标层 | 目标能力 | 现状 | 性质 |
|---|---|---|---|
| L1 Discovery | 统一发现语义/契约 | 无，散布各 adapter | 部分 |
| L1 Discovery | 全国层覆盖香港 | 全国项目线索层无，KAJIMOTO 单独有 | 缺失 |
| L1 Discovery | 内容版本与增量跨轮实证 | 机制部分、数据无实证 | 部分 |
| L2 Project Lead | 生命周期状态机 / Many-to-Many / 关联证据 / 候选保留 | 均无 | 缺失 |
| L4 Evidence Claim | 独立 Claim 持久化 + 独立性分类 | 无 | **未实现** |
| L4 Fact Assessment | 字段级门槛 / Predicate 级时效 / 历史重评 | 无 | **未实现** |
| L4/E | 来源撤回 Local / 纠错 Explicit 持久化 | 无（仅过渡视图） | 缺失 |
| L5 Event Pipeline | 边界保护 / Frozen Core / 推荐规则 / 展示分离 | 完整 | **已实现** |

---

## 14. 最小必要实施建议（按风险优先级，未实施）

> 本报告仅为建议，**未擅自实施**任何下一阶段业务架构改造。建议遵循"先发现、后完善、证据先于事实、保留历史、增量更新、Frozen Core 保护、最小必要改动"。

1. **（判真落地）** 将"关系层/派生审计层"与"事实层"在文档与代码命名上明确区分，杜绝把 `cross_source_matching`/`observations`/`quality` 当作 Evidence/Fact 上报。
2. **（最高风险）** 为项目线索层增加**历史保留**（如 `changes` 表或 `current` 的追加快照），消除整字典覆盖导致成熟度回退且不可查的问题；同时仅对有明确依据的条目设置显式关闭态（CLOSED=Explicit），无更新不判定关闭。
3. **（判真缺口）** 若需支撑"字段级确认门槛 + Predicate 级时效"，应先设计独立的 Evidence Claim 持久化（身份/来源/谓词/独立性/历史/撤回）与 Fact Assessment 记录，作为**旁路不可变审计层**单独实现，不触碰 Event 主链与 Frozen Core。
4. **（增量实证）** 对既有增量机制（project-lead upsert、source_tracker）做多轮真实运行，验证 first_seen/last_seen、历史差异、去重真实生效后再宣称能力完整。
5. **（覆盖补齐）** 在全国项目线索层补充香港/城市能力登记（或明确依赖 KAJIMOTO），使 Discovery 全国与城市语义逐步统一，但不强制合并存储。

---

## 15. 不应修改的现有稳定模块

- **Frozen Core**：`models/event.py`、`pipeline/dedup.py`、`identity.py`、`event_diff.py`、`event_lifecycle.py`、`quality_flags.py`、`validate.py`
- **既有推荐资格规则**：`recommend.py`、`recommendation_filter.py`（只读）
- **候选→确认→Event 路径**：`build_event.py`、`normalize/classify/session_split`
- **权威数据与展示去重分离架构**、`M4_S3_CURRENT` 指针、正式 delivery 归档
- 不自动跨来源合并权威 Event；低置信关系只在关系层处理。

---

## 16. 验证结论

- **已通过真实代码/数据验证**：Discovery 边界与跨城发现、Project Lead 数据模型与隔离、Event Pipeline 边界保护（Frozen Core/推荐规则/展示分离）、Project Lead 绝不提升为推荐 Event。
- **部分实现**：Discovery 增量/版本/内容身份、Project Lead 增量更新、撤回纠错反例的过渡视图。
- **确认缺失（仅设计文档/未实现）**：**Evidence Claim 独立持久化**、**Fact Assessment 独立机制**、**来源撤回 Local / 纠错 Explicit 持久化**、**Project Lead 生命周期状态机**、**Project↔Event Many-to-Many 关联与候选保留**。
- **实际风险**：判真风险（误报关系层为证据系统）、事实覆盖（latest-wins）、统一 TTL、项目成熟度丢失。均不破坏现有系统运行；**不存在**因本次验证/文档整理而引入的现有系统回归。

> 本报告结论全部基于真实代码 / 真实 SQLite / git 历史 / 真实运行数据核验；未将任何"计划/设计"误报为已实现。
