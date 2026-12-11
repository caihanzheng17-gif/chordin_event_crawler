# M5-S0 — 多来源数据质量与产品就绪度只读审查报告

**任务性质：** 只读审查（审查、分析、规划，不实现功能）
**审查日期：** 2026-11-20
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**数据依据：** M4-S3-S4 联合验证五份真实 NDJSON + 对应 manifest / CSV / SQLite；既有阶段报告与冻结记录；工程只读代码核对。
**交付物：** 本报告（唯一新增文件）。

> **只读承诺（对照任务书）：** 本报告未修改任何代码 / 测试 / 配置 / 冻结记录 / Event Schema / Frozen Core 7/7 / M4 冻结对象 / Notion；未启动新的 Runtime / 未进行网络采集；未改变任何冻结状态；未新建审计工具或数据结构；未新增 SHA-256 / 哈希 / 行数 / 字节数等字段或记录；未扩大项目范围。全部结论以磁盘上的真实运行产物与正式冻结/验收记录为依据。

---

## 1. Executive Summary

Chordins 当前能把四个来源（SZYYT / SZSO / SZBO / 乐游上海）采集并落成来源级 SQLite，并已跑通一条「**多来源合集的真实推荐 → 发布 → 只读消费 → 只读渲染**」链路。这条链路在 **M4-S3-S4 联合验证（2026-11-17）** 与 **M4-S5-S1 真实发布消费运行（2026-11-17）** 中，以磁盘真实产物实证：

- 5 个唯一 `run_id`，`rebuild=PASS`，`corrupted_lines=0`；
- 410 observations → 382 projected events；
- 推荐筛选输出 **32 行**：`INCLUDED 10 / OUTSIDE_WINDOW 22`，`on_sale=2`（`.m4_s3_s4_joint_validation_20261117/recommendations/m4_s3_manifest.json`）；
- 发布→消费→渲染全链离线真实运行，退出码 0，CSV 与消费结果 0 差异（`M4_S5_S1_REAL_PUBLISH_CONSUME_RUN_REPORT.md`）。

**但就绪度是「链路就绪、数据未就绪」的混合状态。** 四来源数据质量差异极大、真实覆盖极不均衡：

- **SZYYT** 是唯一有完整节目/表演者证据、且有两份真实持久化运行（S3/S6）的来源；`ticket_status` 100% UNKNOWN。
- **SZSO** 有真实推荐候选（INCLUDED 3 条），但 `event_date/start_time` 仅 6/13 覆盖，票价全缺。
- **SZBO** 是唯一提供真实 `ON_SALE` + 票价 + 厅的来源（INCLUDED 2 条均为 ON_SALE），但 `music_scope` 仅 2/9 判定、7/9 为 NEEDS_CHECK。
- **乐游上海** 为 `DISCOVERY_ONLY`：330 条 event 中 `performers/program/ticket_price/start_time` 全为 0 覆盖，`event_date` 仅 31/330，**全部 330 条 `data_status=NEEDS_CHECK` → 0 条进入推荐**（32 行推荐中 0 条来自乐游）。

**跨来源身份匹配未被夸大：** 32 行中 `cross_source_fid_groups=0`，同一真实演出（如「海之交响」「布鲁克纳的浪漫」）在 SZSO 与 SZYYT 各成一行、不同 F-id、未合并。历史（V1.7-B3）唯一的真实跨源同场正例（Khatia 广州 Wu↔Xinghai）是**人工评审识别出的候选**，非自动合并。**没有任何真实跨来源事件合并证据。**

**人工审查闭环未端到端打通：** V1.7/V1.8 的候选/审查/决策工具链各自完整（S3/S4 已冻结），但「真实候选数据 → DECIDE/REVOKE → 决策被下游消费」整链缺乏真实填充，且**决策结果当前无任何下游消费方**（GLOBAL_PRODUCT_GAP_ANALYSIS G5）。M4 推荐链路本身不消费 V1.8 决策台账。

**关键真实缺口（用于下一阶段排期）**：
- **P0 — 推荐结果不可行动**：380/382 `event_id` 有 `source_url`、但推荐 CSV 19 列**不含购票 URL / 票价**；`ticket_price` 仅 10% 覆盖、`ticket_status` 30/32 为 UNKNOWN——用户看到「可售」也无法购票。这是「去」这个动作的直接阻断。
- **P1 — 跨来源同场不合并**：真实同场（海之交响 / 布鲁克纳的浪漫）以两行独立 F-id 呈现，用户会看到同一演出两次；候选匹配/桥接能力存在但**不在运行链上**。
- **P2 — 人工审查决策无下游消费**：G5 明示「决策影响后续产品消费 ❌」。
- **P3 — 展示信息稀疏**：`venue_hall` 14%、`conductor` 7%、`soloists` 3% 填充（实读 joint SQLite）。

**最终结论：`READY_WITH_CONCERNS`。** 多来源推荐链路已真实跑通、可复现、证据充分，但尚不能端到端交付「近期**可去**的古典演出」给用户——缺购票/票价可行动字段投影、缺跨源去重语义、缺真实人工决策闭环消费。下一阶段最小任务见 §8。

---

## 2. Historical Evolution and Current Capability

（重点：每阶段解决什么，以及现存的真实能力缺口）

### V1.0–V1.3 — 统一 Event 模型与 Frozen Core
- 统一 Event Schema V1.1（20 字段）与 V1.3 Frozen Core 7/7（`models/event.py`、`pipeline/dedup.py`、`identity.py`、`event_diff.py`、`event_lifecycle.py`、`quality_flags.py`、`validate.py`）——身份、生命周期、质量标记、校验的核心积木，全部冻结并被多源共用（`V1.8-B1-S3/S4_S4_FREEZE_RECORD` §6：7/7 MATCH）。
- **仍存缺口**：部分冻结模块（identity / event_lifecycle / event_diff / quality_flags）虽冻结，但**不在运行主链上**，只在人工评审/附属工具中被调用（`GLOBAL_PRODUCT_GAP_ANALYSIS.md` §5 方向 A 四层区分）。

### V1.4–V1.7 — 多来源适配器、候选审查与身份匹配
- 逐个接入 SZYHT/SZYYT、SZSO、SZBO、乐游上海等适配器（DISCOVERY / DETAIL 分级）；
- V1.5 跨源重叠盘点：4 例真实同场全为 `SAME_EVENT_NOT_MERGED`，无真实 `AUTO_MERGED`（memory `wu-gzsz-v15b4s2`）；
- V1.6-B4 candidate_index（EXACT_MATCH / PROBABLE_DUPLICATE，候选非合并）；V1.7-B2 bridge_candidate（BRIDGE_ARTIST_ALIAS 跨语言候选）；V1.7-B3 真实正例盘点（唯一正例 = Khatia 广州）。
- **仍存缺口**：候选匹配 / 桥接 / 跨源合并能力**不接入 Runtime 运行链**，仅用于人工评审导出（`M4_S0` §5.4）；无任何自动跨源合并。

### V1.8-B1 — 人工审查决策工具链
- B0-S1 候选决定写入层（`pipeline/review_log.py`）+ S1 历史视图 + S2 复核摘要 + **S3 DECIDE/REVOKE（FROZEN）** + **S4 只读决策报告 CLI（FROZEN）**。
- **仍存缺口**：G5——「工具存在 ✅、工具测试通过 ✅、候选实际流入审查 ❌、DECIDE/REVOKE 真实端到端 ❌、决策影响下游消费 ❌」；S3/S4 冻结记录自身披露真实 Khatia fixture **未覆盖 DECIDE→REVOKE 完整链**（R3 非阻断已接受）。

### Runtime Phase 1 — NDJSON 权威日志 + SQLite 可重建投影
- `pipeline.audit_log`（四元组 outcome + 三状态收尾）+ `sqlite_store.rebuild`（NDJSON → SQLite 三表投影）。明确了「来源级独立 DB」而非「统一查询集」（`M4_S0` §2）。
- **仍存缺口**：`sqlite_store` 明确「无 query API」；无统一聚合入口。此缺口后被 M4-S2/M4-S3 的读取路径部分弥补。

### Runtime Phase 2 — SZYYT 单来源真实 E2E
- SZYYT 两次真实采集（S3：30 事件 / S6：28 事件），replay complete、corrupted=0、SQLite 投影无丢弃（`.phase2_s3_*`、`.phase2_s6_*`）。
- H1 program 正则修复将 SZYYT program 覆盖 15/30（S3）提升到 28/28（S6），推荐数 14→22（`M4_S0` §6.1）。

### M4-S0 → M4-S3 — 多来源推荐就绪性、推荐读取与筛选
- **M4-S0（2026-11-14）**：识别三个真实断点 —— 数据不在统一可消费集、`is_recommendable` 只算不读、推荐语义缺「近期/在售/跨界排除」。
- **M4-S2（2026-11-16）**：最小只读读取路径（`run_m4_s2_read_path.py`），把 SZYYT 投影变成 24 行推荐清单（20 当天/未来、4 过去、票务全 UNKNOWN）。
- **M4-S3-S0（2026-11-16）**：产品推荐语义设计——30 天窗口（含边界）、当地日期、票务分层（UNKNOWN 进主列表）、跨界双证据 `CROSSOVER_REVIEW`。
- **M4-S3-S1（2026-11-17）**：`pipeline/recommendation_filter.py` 纯只读筛选实现（冻结）——把 `is_recommendable=1` 转成 `INCLUDED / OUTSIDE_WINDOW / NEEDS_REVIEW / CROSSOVER_REVIEW`。
- **M4-S3-S4 联合验证（2026-11-17）**：五份真实 NDJSON 合集 → 410 obs / 382 events / 32 推荐行。**这填补了 M4-S0 时「M3 三来源零真实持久数据」的缺口——如今四来源均有真实运行产物。**
- **仍存缺口**：`is_recommendable` 依旧只作为派生列；真正把「有资格」变「可展示近期古典列表」的消费/渲染层，由 M4-S4/M4-S5 补上（见下）。

### M4-S4 / M4-S5-S1 — 推荐交付与真实消费
- M4-S4-S1 发布层（不可变归档 + 原子指针 `current_run.json`）FROZEN；
- M4-S4-S2 只读消费层（`read_m4_s3_current`，三步对账）FROZEN；
- **M4-S5-S1（2026-11-17）**：真实发布→消费运行，PASS（隔离根 `m4_s5_s1_root_sIVxcE/`，delivery `20261117-203108-778093`，退出码 0，CSV↔消费 0 差异）。**这闭合了 M4-S4 关闭时唯一的 NOT_RUN/UNVERIFIED 项。**
- **仍存缺口**：消费输出仅 19 列 CSV / JSON，**不含可行动字段**（source_url / ticket_price / venue_hall），且无面向用户的消费形态。

### M4-S5-S2 — 只读展示渲染器（FROZEN）
- `scripts/render_m4_s3_current.py`（FROZEN）：读同一份 32 行 CSV → UTF-8 Markdown 清单；并以 `latest_obs_id` 为键回查真实观测，**在渲染层补上 `ticket_price / venue_hall / conductor / soloists / source_url` 丰富字段**（不经 SQLite 回退）；票务显示收紧（仅 `ON_SALE` 显示「来源报告可售」，其余一律「票务未知」）。R1/R2-A/R2-B/R3 全部 CLOSED（R2-A 在 VMware Ubuntu Linux 精确回归 `1 passed`/非 skip）。
- **仍存缺口**：真实归档中仅触发 `UNKNOWN`+`ON_SALE` 两个票务分支（`FREE_RESERVATION` 等仅在单测覆盖，未在真实数据触发）；跨源重复以两行独立 source 呈现，未做「可能是同场」的不确定性提示（设计待定，首版不合并，`M4_S5_S2_IMPLEMENTATION_REPORT` §10.3）。

---

## 3. Four-source Data Quality Assessment

以下全部为 **M4-S3-S4 联合验证五份真实 NDJSON**（`.m4_s3_s4_joint_validation_20261117/input/*.ndjson`）的只读字段覆盖实测量（详见表下方法论）。

| 维度 | SZYYT (S3:30ev / S6:28ev) | SZSO (13ev) | SZBO (9ev) | 乐游上海 (330ev) |
|---|---|---|---|---|
| event_date | 30/30, 28/28 | **6/13** | 9/9 | **31/330** |
| start_time / event_time | 30/30, 28/28 | **6/13** | 9/9 | **0/330** |
| city | 30/30 | 13/13 | 9/9 | 307/330 |
| venue | 30/30 | 10/13 | 9/9 | 330/330 |
| venue_hall | 30/30 | 0/13 | 9/9 | 15/330 |
| event_name | 30/30 | 13/13 | 9/9 | 330/330 |
| performers | 26/30, 24/28 | 13/13 | 9/9 | **0/330** |
| program | **15/30( S3)**, 28/28(S6) | 11/13 | 9/9 | **0/330** |
| ticket_status | 30×UNKNOWN, 28×UNKNOWN | 13×UNKNOWN | **9×ON_SALE** | 330×UNKNOWN |
| ticket_price | 30/30, 28/28 | **0/13** | 9/9 | **0/330** |
| source_url | 30/30, 28/28 | 13/13 | 9/9 | 330/330 |
| conductor | 21/30, 21/28 | 7/13 | 0/9 | 0/330 |
| soloists | 11/30, 11/28 | 1/13 | 0/9 | 0/330 |
| music_scope 判定 | S3: 20/30，S6: 28/28 | 9/13 | **2/9** | 161/330 |
| data_status | S6: 28×VERIFIED | 6 VERIFIED / 7 NEEDS_CHECK | 2 VERIFIED / 7 NEEDS_CHECK | **330×NEEDS_CHECK** |

> **方法论（只读）**：对每份 NDJSON 解析，取含 `event_json` 的 observation 行，统计各字段非空/非 None 的比例与 `data_status / music_scope / ticket_status` 分布。SZYYT 计数为文件内 event 数（30 / 28），与 §1 的「58 events = 2 个 szyyt run × 各 run_id」一致；「观测统计」见 manifest。

### 3.1 SZYYT（深圳音乐厅）
- **最完整**的来源：event_name/date/time/city/venue/venue_hall 全覆盖；S6 `program` 28/28、`performers` 24/28、`ticket_price` 28/28。
- **已知限制**：`ticket_status` 100% UNKNOWN（源端页面无结构化票务区，`M4_S3_S0` §3）；S3 的 program 15/30 是 H1 修复前的旧采集（S6 已 28/28）。
- **主实际限制**：票务完全不可知 → 无法回答「现在能不能去」。（这也解释了为什么其 24 条推荐里 19 条是 OUTSIDE_WINDOW、仅 5 条 INCLUDED）。

### 3.2 SZSO（深圳交响乐团）
- 13 events，全部指向 sso.org.cn 详情页并有 `source_url`；`event_name/performers` 全；`program` 11/13。
- **已知限制**：`event_date`/`start_time` 仅 **6/13**（档案/详情页缺明确日期时刻，导致 7/13 无法进入可核 VERIFIED 或落入 NEEDS_CHECK）；`ticket_price` 0/13（源无票价）；`ticket_status` 全 UNKNOWN。
- **主实际限制**：**日期/时间覆盖残缺**（不到一半），严重削弱「近期可去」判定 —— 半数场次无法确认是否为近期、无法给用户日期。已有 3 条真实 INCLUDED（「未来音乐家」「海之交响」「布鲁克纳的浪漫」），证明其价值，但覆盖率是硬伤。

### 3.3 SZBO（深圳滨海艺术中心）
- 9 events，字段覆盖最全之一：date/time/venue/venue_hall/performers/program/ticket_price/source_url 全 9/9，且 `ticket_status` 全为 **ON_SALE**（真实票价 680→50.01 等）。
- **已知限制**：`music_scope` 仅 **2/9** 判定为 CLASSICAL、7/9 未判定（`data_status` 7/9 NEEDS_CHECK）——**多场缺少可核的节目/艺术家语义证据**，导致大部分无法进入 `is_recommendable`。`conductor/soloists` 0/9（SZBO 页面不结构化指挥/独奏）。
- **主实际限制**：**古典语义判定率低**。它是唯一能提供「真实可售+票价」的来源（2 条 INCLUDED 均为 ON_SALE），但只有少数场被可信判为 CLASSICAL。票务虽可用，但古典范围与节目可靠性是障碍。

### 3.4 乐游上海（Meet in Shanghai）
- 330 events（最大），`event_name`/`venue`/`source_url` 全覆盖，`city` 307/330。
- **DISCOVERY_ONLY 级别**：`performers`/`program`/`ticket_price`/`start_time` 全 **0 覆盖**；`event_date` 仅 **31/330**；全部 `data_status=NEEDS_CHECK`。
- **后果（实测量）**：尽管 `music_scope` 140 条被判 CLASSICAL，但因 `data_status` 全 NEEDS_CHECK（无 performers/program 佐证 → 不 VERIFIED），**0 条进入推荐**（32 行推荐中乐游=0）。
- **需求方结论**：乐游**现不能与完整详情来源等同**，只能作为「上海演出发现层」；无法支撑任何需要可核日期/节目/票务的用户决策。

### 3.5 汇总判断（每来源的明确质量结论）
| 来源 | 能否支撑近期古典推荐 | 核心证据结论 |
|---|---|---|
| SZYYT | ✅ 可（单来源最可靠） | 完整节目/表演者/时间；仅票务 UNKNOWN |
| SZSO | ⚠️ 部分 | 有价值但日期/时间/票价覆盖残缺 |
| SZBO | ⚠️ 部分 | 唯一真实可售+票价，但古典判定率低 |
| 乐游上海 | ❌ 不可（仅发现层） | DISCOVERY_ONLY，0 可推荐、0 可核字段 |

---

## 4. M4-S3 Recommendation Rule Assessment

对照冻结规则（`pipeline/recommendation_filter.py` 模块 docstring + `M4_S3_S0`），用真实样本逐条核验：

| 冻结规则 | 规则本身是否正确 | 数据能否满足 | 真实样本是否触发 |
|---|---|---|---|
| 当地日期 30 天窗口、含两端 | ✅ 合理 | ✅ 能（ISO 日期确定性过滤） | ✅ 触发：32 行中 INCLUDED 10（11-22~12-12，均在 today 11-17 至 +30 12-17 内）/ OUTSIDE_WINDOW 22（11-06 至 2027-07-09，早于 today 或超窗） |
| UNKNOWN 票务仍可进近期列表 | ✅ 合理（不得推导售罄） | ✅ | ✅ 触发：INCLUDED 10 行中 8 行 UNKNOWN、2 行 ON_SALE |
| FREE_RESERVATION 独立标注、不入可售子集 | ✅ 合理 | ✅ 表单已实现 | ❌ 未见真实触发（真实仅 UNKNOWN+ON_SALE；FREE_RESERVATION 仅在单测覆盖，`M4_S5_S2_IMPLEMENTATION_REPORT` §10.4） |
| ON_SALE 仅「来源报告可售」，不保证库存 | ✅ 正确（消费端已收紧，`M4_S5_S2` R1 §11.3） | ✅ | ✅ 触发：on_sale=2（均为 SZBO） |
| crossover 用艺术家身份+节目/标题双证据 | ✅ 合理 | ⚠️ 部分（performers 非稳定接口；乐游无 performers） | ❌ 未见真实 `CROSSOVER_REVIEW`（32 行 status 仅 INCLUDED/OUTSIDE_WINDOW；需「艺人别名+明确内容」双证据才触发） |
| 节目缺失/冲突 → NEEDS_REVIEW | ✅ 合理 | ✅ | ❌ 未见真实触发（真实 32 行无 NEEDS_REVIEW；该分支设计用于缺失/冲突证据，当前样本未出现） |

**结论与边界声明：**
- **规则本身（筛选语义）判断为正确，且其核心分支（窗口、UNKNOWN、ON_SALE）已被真实样本实证触发**——推荐规则评估基于真实样本，非纯理论。
- `FREE_RESERVATION / CROSSOVER_REVIEW / NEEDS_REVIEW` 未在当前真实样本中触发，**但不得据此认定规则无效**（`M4_S5_S2` §10.4 与任务书明确）。它们不是「从未验证」，而是「当前数据未走到该分支」：FREE_RESERVATION 需源端提供该状态；CROSSOVER_REVIEW 需出现跨界艺人+节目双证据；NEEDS_REVIEW 需节目缺失/冲突。
- **真正未被数据满足的语义约束**：`CROSSOVER_REVIEW` 的跨界识别依赖 `performers`，而 SZSO/SZBO/乐游 performers 并不可靠（乐游 0 覆盖）。即规则正确但**部分来源数据无法支撑其输入**——这是数据对规则的约束，不是规则本身的缺陷。

---

## 5. Cross-source Identity Matching Assessment

### 5.1 当前候选匹配能力（非合并）
- `pipeline/candidate_index.py`：`EXACT_MATCH`（同 F-id）/ `PROBABLE_DUPLICATE`（模糊判定）——只读**候选**（`merged=False`）。
- `pipeline/bridge_candidate.py`：`BRIDGE_ARTIST_ALIAS` 跨语言别名候选——只读候选。
- 二者只被人工评审工作流工具调用，**不接入 Runtime**（`M4_S0` §5.4）。

### 5.2 真实跨来源同场正例
- **唯一真实正例 = Khatia 广州（Wu news_1437 EN ↔ Xinghai 22010 CN）`VERIFIED_SAME_EVENT`**（`V1.7_B3` §P1）：同城同场地同日期同时刻 + 主办者吴氏策划；跨语言双侧 F-complete；桥接预期 `BRIDGE_ARTIST_ALIAS=1`（B2 离线实测证成）。**这是通过人工评审/候选机制识别的，不是自动合并。**
- 其余真实同场（Gerstein 广/深、Khatia 深圳、Rakhlin 深圳）均为 `POSSIBLE_OVERLAP`，被证据缺口阻断（缺场馆/时刻/detail-sessions），不可作为回归正例。
- **重要边界**：Khatia 例子的证据是 **fixture 离线重建**，不是本次联合验证 5-run 数据内的产物；且未进入任何自动合并。

### 5.3 是否有足够证据证明身份匹配正确？
仅程度有限。唯一真实正例（Khatia 广州）作为**候选**被验证，但「跨来源 `VERIFIED_SAME_EVENT` → 合并同一记录」这一整条**从未在真实数据上完成**；候选 ≠ 合并。

### 5.4 是否真正完成跨来源事件合并？—— 否
实测量（`.m4_s3_s4_joint_validation_20261117/recommendations/m4_s3_recommendations.csv`）：
- `cross_source_fid_groups = 0`（manifest）。
- 32 行 `event_id` 全唯一（32/32），无任何跨源身份组。
- **同一真实演出在两来源各成一行、不同 F-id、未合并**：
  - 「海之交响」2026-11-27 深圳音乐厅：SZSO `d53fc68a…` / SZYYT `da601218…`（program 文本略有差异：「完整版世界首演」 vs 「I——为大型管弦…」）。
  - 「布鲁克纳的浪漫」2026-12-11 深圳音乐厅：SZSO `f517d741…` / SZYYT `7919650a…`（program 均「埃尔加 e小调大提琴协奏曲」但**来源标题不同**）。
- 成因：F-id 以（city/date/time/venue/name）为输入，**同一真实事件在不同来源标题不同 → F-id 不同**；`M4_S4_S0` §四 与 M4-S3/S4 明示这是 Frozen Core identity 的**源作用域语义**——不同 F-id 不 merge。

### 5.5 当前最主要的验证缺口
**「同一真实事件跨来源 → 身份对齐 → 合并」从未在真实多来源数据上得到端到端验证。** 具体：
1. 跨语言/跨标题别名对齐需要 `performers` 等身份线索，但乐游/SZSO performers 不可靠（§3）；
2. `candidate_index` / `bridge_candidate` 不在运行链上，32 行合集里没有用它们去探测跨源重复；
3. 所以「海之交响 / 布鲁克纳的浪漫」这种**真实、确定、本文档可复现**的同场重复，正是下一阶段验证合并语义的最小真实样本（P1）。

---

## 6. Human Review Workflow Assessment

### 6.1 设计中的端到端闭环
`候选产生 → 候选导出 → 人工 DECIDE/REVOKE → 决策记录 → 下游读取/消费`

### 6.2 各环节现状（区分「已实现有测试」vs「仅工具存在」vs「有真实端到端」）

| 环节 | 工具 | 实现+测试 | 真实端到端证据 | 冻结状态 |
|---|---|---|---|---|
| 候选产生 | `candidate_index` / `bridge_candidate`/`dedup` | ✅（单测） | ⚠️ 仅 Khatia fixture 离线；联合验证未用其探测 | 候选机制（非合并） |
| 候选导出 | `scripts/export_candidates.py` | ✅（V1.7-B4/B5，单测） | ❌ 无真实候选数据端到端填充 | **未冻结**（G5） |
| 人工 DECIDE/REVOKE | `scripts/record_decision.py`（包 `review_log.decide/revoke`） | ✅（S3 定向 25 passed） | ❌ 真实 Khatia fixture **仅测 DECIDE，未测 DECIDE→REVOKE**（S3 冻结 R3 已接受） | **FROZEN**（2026-10-27） |
| 决策汇报 | `scripts/decision_report.py` | ✅（S4 定向 19 passed） | ❌ 同 R3——真实 fixture 无 DECIDE→REVOKE 全链 | **FROZEN**（2026-10-28） |
| 下游读取/消费 | （无具体消费方） | — | ❌ | **不存在** |

### 6.3 关键结论
- **工具链各自完整、多数已冻结**：S3 `record_decision`、S4 `decision_report` 均 ACCEPTED/FROZEN，且有 SHA-256 逐文件核验。
- **但「真实候选数据 → 决策 → 被消费」的整链未端到端验证**：S3/S4 冻结记录自认真实 Khatia fixture 未覆盖 DECIDE→REVOKE；candidate_export 未冻结无真实数据填充。
- **决策结果当前无下游消费方**：`GLOBAL_PRODUCT_GAP_ANALYSIS.md` G5 明确「决策影响后续产品消费 ❌（无下游消费方）」；`M4_S4_S0` §五同样确认审查/决策工具链「尚无真实候选数据端到端填充、且无下游消费方」。
- **不要把工具链存在等同于闭环完成**：V1.8 决策台账（review_log）与 M4 推荐链路（recommendation_filter → CSV → publish → consume）是**两条独立通道**——M4 推荐链路完全不消费 V1.8 的 DECIDE 结果。

### 6.4 是否有「决策结果未被下游消费」的问题？
**是。** 这是 G5 的实证结论。即使某候选被人工 DECIDE 为「合并/排除」，该决定**没有**任何产品/推荐/展示消费方；对最终推荐列表零影响。

---

## 7. Confirmed Gaps and Evidence Limitations

### 7.1 确认的真实缺口（均有证据）
| # | 缺口 | 证据 | 影响 |
|---|---|---|---|
| G-ASR | 推荐结果不可行动：CSV 19 列无购票 URL/票价 | 380/382 `event_id` 带 source_url；CSV 不含该列（`M4_S5_S0` G2 实读）；`ticket_price` 仅 10% | 用户无法「去」 |
| G-UNKNOWN | 票务 UNKNOWN 主导，可购置信度低 | 32 行中 30 UNKNOWN / 2 ON_SALE（manifest）；SZYYT/SZSO/乐游全部 UNKNOWN | 无法回答「现在能不能去」 |
| G-CROSS | 跨来源同场不合并（外部可见重复） | 海之交响 / 布鲁克纳的浪漫 双 F-id（§5.4）；`cross_source_fid_groups=0` | 用户见同一演出两次 |
| G-REVIEW | 人工决策无下游消费 | GLOBAL_PRODUCT_GAP G5；`M4_S4_S0` §五 | 运营决策对产品零影响 |
| G-SPARSE | 展示信息稀疏 | `venue_hall` 14%、`conductor` 7%、`soloists` 3%（实读 joint SQLite，`M4_S5_S0` G5） | 决策信息不充分 |
| G-SZSO | SZSO 日期/时间覆盖残缺 | §3.2（6/13） | 近一半场次不可判近期 |
| G-LEYOU | 乐游 DISCOVERY_ONLY | §3.4（performers/program/price/start_time 全 0，data_status 全 NEEDS_CHECK） | 0 条可推荐，仅发现层 |
| G-EDGE | 部分票务/跨界分支无真实触发 | `M4_S5_S2` §10.4（FREE_RESERVATION）；CROSSOVER/NEEds_REVIEW | 规则分支未被真实数据验证（非规则缺陷） |

### 7.2 证据局限（未验证项，如实声明）
- **跨来源合并**：无任何真实合并证据；不能把 candidate/桥接存在当作合并完成。
- **人工闭环 DECIDE→REVOKE 真实端到端**：缺失（S3/S4 自认）。
- **乐游/部分来源的真实节目质量、票价、演出场次展开**：未逐源验证（`M4_S5_S0` 方向 B：多源节目质量未逐源核验）。
- **`FREE_RESERVATION / CROSSOVER_REVIEW / NEEDS_REVIEW`**：未见真实触发，不可据此判定规则无效，也不可声称其已验证。
- **未做任何哈希/字节/行数核验**（任务书边界），本报告数字均来自磁盘真实 CSV/manifest/SQLite 的只读解析。

---

## 8. Prioritized Next-step Plan

**优先级原则**：只列有证据支持的必要工作；不为凑齐 P0–P4 而制造任务。①只读调查阶段，本报告**只规划不实现**；②每个方向均给出最小区间、冻结边界、验收与依据。

### P0 —(最新) 可行动字段投影（source_url / ticket_price → 推荐输出）
- **依据**：G-ASR/G-UNKNOWN。数据已在库（source_url 覆盖 100%、ON_SALE 全带 URL、ticket_price 39/382=10%已存 `events.event_json`），纯投影缺失；设计 `M4_S4_S2_S1` §7.2 与 `M4_S5_S0` 候选 B 已把扩列定位为「负责人待授权项」。
- **直面问题**：用户看到「可售」却无购票入口/票价 → 「去」的动作无法完成。这是**产品正确性/可用性**最直接的缺陷。
- **最小区间**：在 `read_recommendable_rows`/`_BASE_FIELDS` 层 opt-in 扩列（source_url / ticket_price / venue_hall），同步 `read_m4_s3_current` 与 renderer 的 REQUIRED 列；票价稀疏在展示端如实标注。
- **冻结边界**：**触及 M4-S3 与 M4-S4-S2 冻结投影** → 需负责人明确授权「仅扩列、不改判定/窗口/验证语义」。
- **验收**：扩列后的 CSV/消费/渲染输出含 source_url（及可用票价）；既有 19 列语义不变。

### P1 —(高) 跨来源同场合并的真实验证（最小切片）
- **依据**：G-CROSS。真实、可复现的同场样本已存在（海之交响 11-27 / 布鲁克纳的浪漫 12-11，双 F-id）。
- **直面问题**：用户列表出现同一演出两次；且这是「身份匹配是否成立」唯一未验证的核心语义。
- **最小区间**：在现有 32 行 / 5-run 真实合集上，把 `candidate_index`/`bridge_candidate` 以只读方式跑一遍，统计能探测出多少真实跨源同场候选；再人工核验。**先验证探测正确性，不先实现自动合并。**
- **冻结边界**：不触碰运行链/冻结对象；候选机制本就是只读。
- **验收**：对已知同场样本（海之交响/布鲁克纳）能给出候选判定；对已确证**不同**事件不误报；若合并语义需立项，再独立设计。

### P2 —(中) 人工审查决策闭环的真实填充与下游消费
- **依据**：G-REVIEW / G5。工具齐但无人消费。
- **直面问题**：运营的人工 DECIDE/REVOKE 现在是「记了没人看」。
- **最小区间**：先定义「决策结果应影响什么」的最小产品语义（例如：对推荐列表的 INCLUDED/EXCLUDE 覆盖或标注），再以真实候选数据填充一次 DECIDE→REVOKE→下游读取。**必须先回答「决策要消费到哪」再实现，否则仍是空转。**
- **冻结边界**：V1.8 S3/S4 已冻结，若要扩展消费须授权；本方向以设计/验证为主。

### P3 —(中低) 展示体验与信息表达
- **依据**：G-SPARSE、M4-S5-S2 §10.4（跨源重复不确定性提示、FREE_RESERVATION 分支真实触发）。
- **直面问题**：票价/厅/指挥/独奏稀疏时的展示策略；跨源重复的「可能是同场」提示；UNKNOWN 票务的诚实标注。
- **最小区间**：在已冻结 renderer 的展示语义上补「跨源重复不确定性提示」等表达项（首版明确不合并）；如需改渲染器需另立扩展授权。

### P4 —(低, 现阶段不建议投入) 排序与个性化
- **依据**：`M4_S0` §9.5 与 `M4_S5_S0` 均判定在「能查询出经资格筛选的近期列表 + 可行动字段」之前，排序无输入、无法验证。
- **决策**：**不排入下一阶段**；直至 P0/P1 闭合后再评估。

> **P0/P4 不凑数说明**：P2-P4 不是为填满优先级而设——P2 有 G5 明确缺口、P3 有 M4-S5-S2 已记录的展示待决项、P4 是「暂无投入价值」的显式排除；均以既有文档为据。

---

## 9. Final Decision

**`READY_WITH_CONCERNS`**

**理由（对照验收标准）：**
1. **四来源均有明确质量判断**（§3）：SZYYT 可、SZSO/SZBO 部分、乐游不可（仅发现层）。
2. **结论区分已验证与未验证能力**：已实证——四来源真实运行、32 行推荐、发布→消费→渲染真实闭环、规则核心分支真实触发、跨源无合并；未验证——跨源合并、人工 DECIDE→REVOKE 真实全链、FREE_RESERVATION/跨界分支真实触发。
3. **推荐规则评估基于真实样本**（§4）：32 行真实数据逐条核验窗口/UNKNOWN/ON_SALE 分支。
4. **跨来源身份匹配未被夸大**（§5）：`cross_source_fid_groups=0`、32 行 F-id 全唯一、同场双 F-id 事实呈现；唯一正例为人工识别候选非合并。
5. **人工审查闭环实际状态明确**（§6）：工具齐（S3/S4 冻结），但无真实端到端、决策无下游消费。
6. **后续计划只有证据支持的必要工作**（§8）：P0 可行动字段、P1 跨源合并真实验证、P2 审查决策消费、P3 展示表达、P4 明确推迟。
7. **未做任何代码/测试/冻结/Notion/运行时数据改动**；未引入审计机制或冗余指标。

**一句话结论**：Chordins 已能用真实多来源数据跑通「推荐→发布→消费→渲染」整链并产出 32 条可核验候选，规则语义正确且核心分支被真实数据实证；但还不足以直接交付「近期**可去**的古典演出」——缺购票/票价可行动字段（P0）、跨来源同场不合并（P1）、人工决策无下游消费（P2）、展示信息稀疏（P3）。鉴于链路已真实闭环且无数据级阻塞缺陷，判定为 **READY_WITH_CONCERNS**（非 BLOCKED）。

---

## 附：下一阶段最小任务建议及其依据

**首选 P0（可行动字段投影）**，理由：
1. 数据已 100% 在库（source_url / 票价存于 `events.event_json`），纯投影缺失，改动最小、收益最直接——只差把「有可售提示」升级为「可购票行动项」；
2. 它是 P1/P3 展示的前提（给用户可点击的去处后，才谈重复标注/展示优化）；
3. 设计路径已预置（`M4_S5_S0` 候选 B，唯一待负责人授权项）。

**次选 P1（跨源合并真实验证）**，理由：直接解除「用户见同一演出两次」的外部可见重复，并用最小真实样本回答「身份匹配是否成立」这一唯一未验证的核心语义；候选机制已只读可用，不触运行链。P2 需先定义决策消费目标再动手；P4 明确推迟。

（本报告完成即停止，待负责人独立复核；无任何实施动作启动。）
