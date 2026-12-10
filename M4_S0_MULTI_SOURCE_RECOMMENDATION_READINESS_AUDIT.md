# M4-S0 — 多源推荐链路就绪度只读审计

**任务性质：** 只读工程审计
**日期：** 2026-11-14
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**交付物：** 本报告（唯一新增文件）。**未修改任何代码 / 测试 / 配置 / 冻结记录 / Event Schema / Frozen Core / 四个 adapter / 既有测试；未启动第四来源；未抽取共享 helper；未实现跨源 merge / 推荐排序 / 调度器 / 通用框架；未重建、覆盖或清理持久数据；未把历史测试结果说成本次重跑；未补造真实数据 / 测试结果 / 完成日期；未做哈希 / 字节数 / 行数核验。**

---

## 1. 调查范围与证据来源（只读）

本审计沿实际代码与磁盘数据路径核查，不是把 Runtime 接入成功等同于推荐链路成功。证据来源：

| 类别 | 说明 |
|---|---|
| 代码 | `scripts/run_szyyt.py`、`scripts/run_szso.py`、`scripts/run_leyou_shanghai.py`、`scripts/run_szbo.py`（四个 Runtime 入口）；`pipeline/recommend.py`、`classify.py`、`build_event.py`、`validate.py`、`audit_log.py`、`sqlite_store.py`、`dedup.py`、`identity.py`、`candidate_index.py`、`bridge_candidate.py`；`models/event.py`；`sources/szso.py`、`szbo.py`、`leyou_shanghai.py`、`szyyt.py` |
| 磁盘持久数据 | `.phase2_s6_run_20261107T192809/`（SZYYT S6 real run：NDJSON + SQLite）、`.phase2_s3_run_20261106T193911/`（SZYYT S3 real run）——**全库唯一的两份持久化 Runtime 产物** |
| 测试证据 | `test_phase2_szyyt_e2e.py`、`test_m3_szso_runtime_e2e.py`、`test_m3_leyou_runtime_e2e.py`、`test_m3_szbo_runtime_e2e.py`、`test_recommend.py`、`test_classify*.py`、`test_v18_phase1_sqlite_rebuild.py`（阶段报告标注的既有结果，非本会话重跑） |
| 只读 SQL 核查 | 对两份 SZYYT SQLite 做只读查询，统计 events / recommendable / 各字段覆盖范围（见 §6） |

**结论口径纪律**：下文的「已实现」= 有代码实现 + 阶段测试记录；「仅测试证据」= 只在 E2E fixture / monkeypatch 下验证，无持久化生产数据；「未实现」= 代码中根本不存在该环节；「持久数据」= 磁盘上真实存在的 NDJSON / SQLite 产物。

---

## 2. 实际数据流（按代码而非假设）

四个 Runtime 入口**形态一致的一条链**：

```
source 采集/build Event
   → pipeline.audit_log.start(source=..., directory=<audit_dir>)   # 每次运行一个 audit_dir
   → RunHandle.append_event(event, ...)                            # 每来源写到其专属 NDJSON
   → RunHandle.finish(outcome, ...) / abort_close(...)             # 三状态收尾（State A/B/C）
   → sqlite_store.rebuild(audit_dir, out_db)                       # 单 audit_dir → 单 SQLite
```

关键事实（沿代码核实）：
- `sqlite_store.rebuild(audit_dir, out_db)` 每次接受**一个** audit_dir → 生成**一个** SQLite 文件（`sqlite_store.py:303-385`）。四个 Runtime 脚本各自调用它，各自写各自的 `--out` DB（`run_szso.py:324`、`run_leyou_shanghai.py:386`、`run_szbo.py`、`run_szyyt.py`）。
- `pipeline/sqlite_store.py` 模块 docstring 明确：「Phase 1 deliberately does NOT include: a query API, a runtime crawler/orchestrator, a scheduler, cross-source merging」。
- **不存在任何统一查询入口 / 聚合查询 API**。唯一读写 `events`/`is_recommendable` 的 SELECT 都在 `rebuild()` 投影内部或测试里；没有面向下游的用户查询函数。
- 因此四个来源的数据**并未进入同一可消费数据集**，而是各自独立的 DB。即便未来把四个 DB 文件并置，也是四个独立 `events` 表，互不合并。

**已实现的粒度是「来源级独立 Runtime + 来源级独立 SQLite」，而非「统一数据集」。** 各来源共用 `audit_log`/`sqlite_store` 底层，只说明它们同构落盘，不构成统一查询。

---

## 3. 推荐关键字段审计

沿「Schema 定义 → adapter 提供 → Runtime 生成 → SQLite 持久化 → 推荐逻辑读取」逐层区分：

| 字段 | Event Schema V1.1 | adapter 实际提供 | Runtime/SQLite 实际落库 | 推荐逻辑实际读取 |
|---|---|---|---|---|
| city | ✅ | SZYYT=SZ；SZSO=深圳；SZBO=深圳滨海；LeYou=上海（`_city_from_record`，非上海标记时为空） | ✅ 持久化 | ✅（经 validate 门） |
| event_date | ✅ | ✅ 各源解析 | ✅ 持久化 | ✅（经 validate 门） |
| event_time / start_time | ✅ | SZSO/SZYYT 有；LeYou 经 detail bridge 或留空；SZBO 视场次 | ✅ | ✅（经 validate 门） |
| venue / venue_hall | ✅ | ✅ | ✅ | ✅（经 validate 门） |
| event_name | ✅ | ✅ | ✅ | ✅（经 validate 门） |
| performers | ✅ | SZYYT 全；其余随源 | ✅（event_json） | ❌ 仅 `is_info_rich`（非门） |
| program | ✅ | SZYYT 全；SZSO H1 修复后部分；其余随源 | ✅（event_json） | ❌ 仅 `is_info_rich`（非门） |
| music_scope | ✅ | **classify() 判定，可能为 None**；SZBO 明确「always classify() verdict, never forced」 | ✅ | ✅（门） |
| data_status | ✅ | validate() 计算 VERIFIED/NEEDS_CHECK/... | ✅ | ✅（门） |
| ticket_status | ✅ | SZYYT 数据实测全 UNKNOWN | ✅ | ❌ 推荐门不读 |
| **`recommendable` / `is_recommendable`** | ❌ **非 Schema 字段** | — | ✅ 作为**派生列** `is_recommendable`（rebuild 时由 `recommend.is_recommendable` 计算） | ⚠️ **只被计算并存储，没有任何消费者读取来筛选/展示** |

结论：
- **推荐资格不是 Event 的持久化字段**，而是 SQLite 里一张派生列（`sqlite_store._derive_recommendable`，`sqlite_store.py:155-157`）。
- 该派生列在当前代码基中**只写不读**：除 `rebuild()` 内部投影与测试断言外，没有任何生产代码消费 `is_recommendable`（§5 详查确认）。

---

## 4. 推荐资格与古典音乐范围审计

`pipeline/recommend.py`（`recommend.py:29-38`）：

```python
is_recommendable(event) = data_status == VERIFIED AND music_scope == CLASSICAL
```

逐项对照产品目标（「近期可去的古典音乐演出」）：

| 问题 | 状态 | 证据 / 缺口 |
|---|---|---|
| 能否排除 NON_CLASSICAL | ✅ 已实现 | 门 `music_scope != CLASSICAL → False` |
| MIXED 如何处理 | ✅ 已实现（排除） | 同上，MIXED 不推荐 |
| music_scope 缺失 | ✅ 已实现（排除） | None → 非 VERIFIED → 排除 |
| VERIFIED / NEEDS_CHECK 影响 | ✅ 已实现 | 仅 VERIFIED 推荐 |
| 节目缺失是否允许推荐 | ✅ 已实现（允许） | program/performers 非门，仅 `is_info_rich`（`test_recommend.py` 明确测试） |
| 时间缺失 | ✅ 已实现（排除） | validate 要求 start_time 具体（否则不 VERIFY） |
| 场馆 / 城市缺失 | ✅ 已实现（排除） | validate 要求 venue/city 具体 |
| **跨界流行钢琴（Maxim / Richard Clayderman 等）排除** | ❌ **无规则（只有人工约定）** | `classify.py` 只有**体裁关键词**规则，**没有艺术家黑名单**。跨界流行钢琴事件仅当标题/节目含 `流行/演唱会/金曲/串烧` 等 `NON_CLASSICAL_WORDS`（`classify.py:80-83`）才会被判 NON_CLASSICAL；否则可能因 `钢琴`/`独奏` 等 `CLASSICAL_INSTRUMENTS` 被判 CLASSICAL 或 None。**没有针对这类艺人的排除规则**。 |
| **「近期」**（near-term / upcoming） | ❌ 无实现 | `is_recommendable` 完全不含日期窗口过滤；`validate` 只要求日期**存在且具体**，不要求是近期/未过期 |
| **「可去」**（ticket 可购/在售） | ❌ 无实现 | 推荐门不读 ticket_status；实测 SZYYT 数据 ticket_status 全 UNKNOWN |

规则实现状态分层：
- **已实现**：NON_CLASSICAL/MIXED/None 排除、VERIFIED 门、program/performers 缺失仍可推荐、字段缺失排除。
- **仅有设计 / 部分规则**：classify 只读 program+performers+title 文本（无独立 format 字段，`classify.py` 自述为「named simplification」）。
- **只有测试样例**：（无针对跨界钢琴的测试样例）。
- **完全缺失**：艺术家黑名单（跨界流行钢琴排除）、「近期」时间窗口、「可去/在售」过滤、排序。

---

## 5. 跨来源身份与去重审计

区分四层（不是一回事）：

### 5.1 event_id 生成
`make_event_id`（`pipeline/dedup.py`）生成的 F-id：当 city/date/time/venue/name **全部具体**时是 **source-agnostic**（同一真实事件跨两来源得同一 F-id）；否则退化为 source-local **P-id**（折叠 source+source_url）。该生成逻辑已被全部四来源的 `build_event` 复用。

### 5.2 stable identity
`pipeline/identity.py` 提供 P→F 提升（`promote` / `f_id_for` / `has_complete_identity`），是只读判定，不写任何合并结果。

### 5.3 cross-source candidate matching（候选，非合并）
- `pipeline/candidate_index.py`：`EXACT_MATCH`（同 F-id）/ `PROBABLE_DUPLICATE`（模糊 dedup 判定）——**只是候选（`merged=False`、`confirmed=False`），从不升级为合并**（模块 docstring 明确）。
- `pipeline/bridge_candidate.py`：`BRIDGE_ARTIST_ALIAS` 跨语言别名候选，同样 `merged=False`，只读。
- 调用点：仅 `scripts/export_candidates.py`、`decision_report.py`、`record_decision.py`、`review_summary.py`、`view_review_history.py`、`review_candidates.py`（**内部评审工作流工具**），以及其各自测试。

### 5.4 actual cross-source merge（实际合并）
- **不存在** 任何自动/生产路径的跨来源合并。
- 四个 Runtime 脚本（`run_szso/run_leyou/run_szbo/run_szyyt`）**均不 import** `candidate_index` / `bridge_candidate` / `dedup_resolution` / `identity` 做跨源关联或合并。
- 四来源各自独立 DB、独立 `events` 表：即便同一 F-id 在两来源出现，也分处两个 DB，`rebuild()` 的 `INSERT OR REPLACE` 只在**单库内**按 event_id 去重，**不会跨库折叠**。
- V1.7 真实样本唯一互证（Khatia 广州 `VERIFIED_SAME_EVENT`）是通过人工评审流程识别，**不是自动合并**（见 memory：`V1.7-B0/B1`）。

**结论**：候选匹配 ≠ 实际合并；同样，event_id（F-id）相同 ≠ 数据已被去重合并。M3 三来源数据**没有**实际调用 V1.7 的候选匹配/桥接能力来做跨源合并，这条能力目前只用于人工评审导出，不在运行时链路上。

---

## 6. 数据样本与质量证据（只读磁盘核查）

### 6.1 磁盘上唯一真实持久数据集 = SZYYT

对两份 SZYYT SQLite 只读查询结果：

| | Phase 2 S6（`.phase2_s6_run_20261107T192809/`） | Phase 2 S3（`.phase2_s3_run_20261106T193911/`） |
|---|---|---|
| crawl_runs | 1 | 1 |
| observations | 28 | 30 |
| events | 28 | 30 |
| **is_recommendable=1** | **22** | **14** |
| scope/status | 22×CLASSICAL+VERIFIED；3×MIXED+VERIFIED；3×NON_CLASSICAL+VERIFIED | — |
| event_date 范围 | 2026-11-07 ~ 2027-07-09（**近期/将来**） | 部分 |
| ticket_status | 28×UNKNOWN | — |
| source | szyyt（28/28 有 source_url） | szyyt |
| program 覆盖 | 28/28 非空 | 15/30 非空 |
| performers 覆盖 | 24/28 非空 | 26/30 非空 |
| ticket_price 覆盖 | 28/28 | 30/30 |

说明：S3→S6 之间 program 覆盖 15→28 的提升对应 H1 program 正则修复（见 Phase 2 S4/S6 报告），推荐数 14→22 属同一批质量修复的结果。两份均为 SZYYT 单来源真实采集，**不是**跨来源数据。

### 6.2 M3 三来源（SZSO / 乐游 / SZBO）——无持久化生产数据

| 来源 | 磁盘持久 Runtime 产物 | 数据形态 |
|---|---|---|
| SZSO | ❌ 无 NDJSON / 无 SQLite | 16 个 fixture HTML；M3 E2E 在临时目录跑出 NDJSON→SQLite 后清理（`test_m3_szso_runtime_e2e.py` 用 tmp_path） |
| 乐游上海 | ❌ 无 | 0 个 fixture（测试 monkeypatch 模块全局）；无持久运行 |
| SZBO | ❌ 无 | 44 个 fixture（JSON/HTML）；M3 E2E 临时目录，清理后无持久 |

**纪律结论**：M3 三来源的能力（audit→SQLite、三状态收尾、is_recommendable 派生）**只有测试证据**，**没有真实生产数据**。绝不能用 fixture 数量（16/44/0）冒充生产数据规模；也不存在把它们相互拼成统一数据集的任何持久产物。

---

## 7. 端到端链路状态

目标链路：`Runtime → Event/SQLite → Query → Recommendation filtering → Ranking/Sorting → User-facing result`

| 环节 | 状态 | 谁调用 / 证据 | 测试覆盖 |
|---|---|---|---|
| Runtime → 采集并 build Event | ✅ 已实现（四来源） | `run_szyyt/run_szso/run_leyou/run_szbo`；SZYYT 有真实产物 | SZYYT E2E + M3 三来源 E2E |
| Event → audit NDJSON | ✅ 已实现 | `pipeline.audit_log` | 四来源 E2E |
| NDJSON → SQLite（rebuild） | ✅ 已实现（来源级） | `sqlite_store.rebuild`；各 run_*.py 各自调用 | 四来源 E2E + `test_v18_phase1_sqlite_rebuild` |
| **Query（统一/查询 API）** | ❌ **未实现** | sqlite_store 明确「no query API」；无任何查询入口 | — |
| **Recommendation filtering（读取 is_recommendable 筛选）** | ⚠️ 规则已实现但**无消费者** | `recommend.is_recommendable` 只被 rebuild 计算派生列 | 仅 `test_recommend.py` 单测该函数 |
| **Ranking / Sorting** | ❌ **未实现** | 无任何排序/排名逻辑 | — |
| **User-facing result（可展示近期古典演出）** | ❌ **未实现** | 无展示、无接口、无页面 | — |

**逐段要点：**
- `is_recommendable` 是**孤立模块 + 孤立派生列**：过滤规则存在、持久化存在，但**没有下游调用**把它变成「筛选出的近期古典演出列表」。
- 现有 V1.7/V1.8 的 `export_candidates` / `decision_report` / `review_summary` 等脚本是**人工评审工具**（面向候选评审、评审台账、决策报告），不是面向最终用户的推荐结果，也不消费四个来源统一的 `events` 集合。
- 「最小」的实现现状是：**数据能进库、推荐资格能算，但没有任何一环把「资格 = 1 的近期古典事件」查询出来并展示**。

---

## 8. 能力矩阵

| 能力 | 当前状态 | 证据 | 缺口 |
|---|---|---|---|
| 多源采集 | ✅ 部分（4 源各自 Runtime 达成） | 4 个 `run_*.py` + E2E；SZYYT 有真实产物 | 仅 SZYYT 有真实数据；SZSO/乐游/SZBO 仅测试证据，无持久数据集 |
| 统一持久化 / 查询 | ❌ | 各源独立 DB；sqlite_store「no query API」 | 无统一数据集、无查询 API、无聚合入口 |
| 推荐关键字段完整性 | ⚠️ 部分 | SZYYT 覆盖全；SZSO/SZBO/乐游 music_scope 可 None、字段随源 | M3 三来源字段完整性未在真实数据上证明 |
| 古典音乐范围判定 | ⚠️ 部分 | classify 关键词规则（体裁级） | 无艺术家黑名单 → 跨界流行钢琴（Maxim / Clayderman）无排除规则 |
| 推荐资格过滤 | ✅ 规则已实现；❌ 无消费者 | `recommend.is_recommendable` + 派生列 | 过滤结果无人消费/展示；含「近期」「在售」过滤也未实现 |
| 跨来源候选匹配 | ✅ 候选机制（非合并） | candidate_index / bridge_candidate（只读，merged=False） | 仅人工评审导出，运行时链不调用；不产出合并 |
| 实际跨来源合并 | ❌ | 无任何合并代码；四源独立 DB | 同一事件跨源不合并，多份重复记录可共存 |
| 推荐排序 | ❌ | 无排序/排名逻辑 | 完全缺失 |
| 可展示的近期演出结果 | ❌ | 无展示/接口 | 完全缺失 |

---

## 9. 核心结论

### 9.1 当前能否产出可信的近期古典演出推荐列表？

**不能端到端产出。** 原因不是「没有推荐资格规则」，而是：
1. **数据没到同一可消费集合**——四来源各自独立 DB，无统一查询；唯一真实数据集只有 SZYYT 单来源。
2. **筛选结果无人消费**——`is_recommendable`（VERIFIED+CLASSICAL）规则已实现并落成派生列，但没有任何 Query/展示环节读取它。数据流在「SQLite」这层就断掉了，没有 Query/Filter/Rank/Result 环节。
3. **推荐语义不完整**——缺「近期」时间窗口、缺「在售/可去」过滤、缺跨界流行钢琴的艺术家人工规则（只有体裁关键词），因此即便有查询层，当前 `is_recommendable` 也**不能**直接支撑「近期**可去**的」这一产品约束，只能支撑「已核实的演出本身」。

### 9.2 最关键的**真实断点**

**首断点 = 数据与展示之间不存在任何链路：没有统一查询 API，且 `is_recommendable` 只算不读。** 这是「Runtime 接入完成 ≠ 推荐链路完成」的直接体现——推荐资格的**计算**与推荐结果的**产出**之间是断裂的。

次断点（若先把链路补起来才会暴露）= **没有真实、统一、多来源的数据**：M3 三来源零持久化真实数据，跨来源去重/合并也未接入运行时，因此即便有了查询层，能从库里捞出来的只有 SZYYT 单来源 22 条可推荐事件，还称不上「多来源推荐」。

### 9.3 哪些现有能力可直接复用

- `recommend.is_recommendable`（VERIFIED+CLASSICAL 门）+ SQLite 已持久化的 `is_recommendable` 派生列与索引（`idx_ev_recommend (city, event_date, is_recommendable)`）。
- `validate()` 的 VERIFIED 判定（已确保日期/时间/城市/场馆/名称/范围具体）。
- `classify()` 古典范围体裁关键词（可作为 MUSICAL 范围的第一层）。
- `make_event_id` 的 source-agnostic F-id（同一事件跨来源同 id，是未来统一后可去重的基础）。
- V1.7 的 `candidate_index` / `bridge_candidate` 只读候选机制（若未来要跨源去重/合并，可直接在统一数据集上调用，作为候选输入）。
- audit NDJSON → SQLite 的 `sqlite_store.rebuild` 完整重建链（只要给齐一个包含多来源 NDJSON 的 audit_dir），这也是未来合并的落盘点。

### 9.4 最小下一步应该做什么？为什么？

**最小、不越界的下一步：先建一个「只读统一查询/展示」缺口，或先补一个「多源合并落盘」——但要挑最小的那个。**

我建议（按不额外造框架、不越界为准）两个最小可选项之一，供负责人定夺：

- **A（推荐链最小闭环）**：新增一个只读 CLI/查询函数，读「一个含多来源 NDJSON 的 audit_dir → rebuild → 按 `is_recommendable=1 且 event_date>=today` 输出近期古典演出表」。它只消费已有 `sqlite_store` + `recommend`，不实现排序、不引入新推荐架构，一次性把「算出的资格 → 可展示结果」的断裂补上，并可直接暴露「缺近期/在售/艺术家规则」三个真实缺口到可验证层面。
- **B（数据统一最小步）**：让四来源的 NDJSON 进同一 audit_dir 后统一 rebuild（`sqlite_store.rebuild` 本就接受多文件），得到跨源 `events` 表；再在该层检查 F-id 相同但 `source` 不同的重复记录是否出现，为「是否需要跨源合并」提供真实数据证据。

**为什么**：两者都只复用已冻结的 `audit_log` / `sqlite_store` / `recommend`，不新建推荐架构、不动 M2/M3 冻结设计。A 直接回答「能不能产出推荐列表」，B 先回答「多来源数据要不要合并」——都先把**可验证缺口暴露出来**，而不是跳到实现排序/合并/展示的大工程。二者都应只做只读，不抽 helper、不启动第四来源。

### 9.5 哪些问题暂时不值得解决

- **跨来源自动合并的完整实现**：目前四来源无统一数据集、M3 零真实数据，过早实现合并是面向假设做工；应先有统一数据与真实重复证据再谈（§9.4-B）。
- **推荐排序/排名算法**：在连「能查询出经资格筛选的近期列表」都没有之前，排序没有输入、无法验证。
- **跨界流行钢琴艺术家黑名单**：属于数据/规则维护问题，不是链路缺口；链路未通时实现了也无处生效。可在 A 或 B 让数据可见后，用真实样本决定是否需要「艺术家级」规则而非仅体裁关键词。
- **统一查询的复杂架构（聚合/调度/配置中心）**：M2/M3 已明确不设通用框架/调度器，此阶段仍不当实现。

---

## 10. 未解决问题与边界

### 10.1 本审计未覆盖 / 未验证

- **未对 M3 三来源做真实网络运行**：未启动任何采集，未制造非 SZYYT 的真实数据。
- **未做哈希 / 字节 / 行数核验**：按任务边界明确不做。
- **未查看评审台账/候选快照的真实内容**：V1.7/V1.8 的人工评审数据是否在磁盘上与 runtime SQLite 分离、其内容如何，本审计仅确认其工具链工程边界，未深挖数据。
- **未对「近期」/「在售」的预期定义做设计**：只记录缺口，不做方案。

### 10.2 明确边界声明

- 只读调查：未修改任何代码 / 测试 / 配置 / 冻结记录 / Event Schema / Frozen Core / 四个 adapter / 既有测试。
- 未启动第四来源；未抽取共享 helper；未实现跨源 merge / 推荐排序 / 调度器 / 通用框架。
- 未重建、覆盖或清理持久数据；两份 SZYYT SQLite 仅只读查询，未改动。
- 未把历史测试结果说成本次重跑；M3 三来源的 E2E 通过数采自阶段报告，非本会话执行。
- 未补造真实数据、测试结果或完成日期。

### 10.3 一句话总结

**当前 Chordins 能把多来源数据采集并落成各自的 DB、也能算出每条事件的推荐资格，但「算出的资格」没有任何环节读出来变成可展示的近期古典演出列表——数据与结果之间的 Query→Filter→Rank→Result 链路整体缺失；同时真实生产数据目前只有 SZYYT 单来源，M3 三来源仅停留在测试证据层。因此尚不能产出可信的多来源近期古典演出推荐。**

完成本报告后停止，等待独立验收。
