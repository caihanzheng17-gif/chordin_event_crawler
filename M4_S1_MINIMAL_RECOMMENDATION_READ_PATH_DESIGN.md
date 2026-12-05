# 只读 SQL 输出**：先对原始 NDJSON 做跨源 F-id 对照，再将四来源已存在的 NDJSON 文件按原文件复制到一个专用临时 audit directory；检查来源文件名不冲突后，在该目录上调用现有 `sqlite_store.rebuild()`，输出到同一验证工作区中的全新临时 SQLite；最后对其 `events` 读取 `is_recommendable=1` 并投影人工核验清单。

汇集目录中的 NDJSON 保留原始逐行记录，不拼接或改写内容。每个文件所在的运行目录和来源由清单记录；源文件自身的 header/meta 仍是来源识别依据。不要将正式来源数据库作为输入输出目标，也不要把这个临时数据库升级成产品数据集。

此方案最大限度复用现有 rebuild 投影与推荐资格计算，并把验证输出限制在可删除的专用临时目录；它不是跨源自动合并功能。

## 3. 原始 NDJSON 跨来源重复证据
M4-S1 — 最小推荐读取路径设计

**任务性质：** 只读设计，不实施  
**日期：** 2026-11-14  
**依据：** `M4_S0_MULTI_SOURCE_RECOMMENDATION_READINESS_AUDIT.md`

## 1. 当前数据输入边界

四个 Runtime（SZYYT、SZSO、乐游上海、SZBO）分别将每次运行写入各自 audit directory 中的 NDJSON，并各自调用 `sqlite_store.rebuild(audit_dir, out_db)` 生成 SQLite。当前不存在跨来源统一数据库或统一查询 API。不能把四个独立数据库表述成一个已聚合数据集。

证据等级必须分开：

- SZYYT Phase 2 S3、S6：现有真实持久化 Runtime NDJSON 与 SQLite，可用于真实样本读取验证。
- SZSO、乐游上海、SZBO：当前只有 E2E fixture 证据，没有真实持久化 Runtime 样本。其通过只证明 fixture 驱动路径可运行，不证明生产数据覆盖、字段质量或持续读取效果。

本设计只消费已经存在的 NDJSON 与 SQLite，不启动采集，也不扩建数据集。

## 2. 唯一推荐的最小路径

采用**临时验证汇集目录 + 独立临时 SQLite + 
在复制到临时目录或 rebuild 之前，逐个读取原始 NDJSON 中的 event 记录，按 `event_id` 汇总，并对相同 F-id 检查 `source` 是否不同。至少保留一个逐条对照表：`event_id`、source、源文件路径、run_id、seq、event_name、event_date、start_time、city、venue。相同 F-id 的多来源记录作为并列证据保留，不因后续投影而丢弃。

`sqlite_store._project_events()` 只从 query-eligible run 中选择非空 event_id，并按 `(event_id, observed_at, run_id, seq)` 顺序选出最新 observation 写入 `events`。写入语句为 `INSERT OR REPLACE INTO events`：同一数据库内相同主键 event_id 的先前 events 行会被替换，保留所选最新 observation 的内容。它不删除 `observations` 中的原始观察，但 `events` 是每个 event_id 的单行当前投影，不能用于还原完整的跨来源重复证据；而且先前的不同数据库彼此不可见。因此重复检查必须在原始 NDJSON 层完成，并保留该对照结果。

该步骤仅识别相同 F-id 的跨来源记录，不判断它们必然是同一真实演出，不生成合并记录，也不运行模糊匹配或人工确认流程。

## 4. SQLite rebuild 安全边界

现有接口：`pipeline.sqlite_store.rebuild(audit_dir, out_db_path)`。

- 输入：单个 audit directory；接口只枚举其顶层 `*.ndjson` 文件。
- 输出：指定的 SQLite 文件，包含 `crawl_runs`、`observations` 和 `events` 投影。
- 覆盖风险：先写 `out_db_path + ".tmp"`，成功后用 `os.replace` 原子替换目标文件。若目标已存在，成功 rebuild 会替换它；运行开始时还会清理同名遗留 `.tmp` 文件。因此不能把现有持久化 DB 或其 `.tmp` 路径作为目标。

实施验证时使用新建且唯一的临时目录，例如 `%TEMP%\chordins-m4-s1-<run-id>\input\` 与 `%TEMP%\chordins-m4-s1-<run-id>\validation.sqlite`。确认目标 DB 与 `.tmp` 均不存在后再运行；只将复制后的 NDJSON 放入 input 子目录。结果检查完成后，清理由本次验证创建的临时工作区，不触碰来源目录及其文件。不得对四来源既有 DB 运行 rebuild，也不得把正式 DB 路径传给 `out_db_path`。

## 5. 推荐资格读取与人工核验字段

资格直接读取 SQLite 已计算的 `events.is_recommendable`，不重新实现 `recommend.is_recommendable`。最小查询概念如下：

```sql
SELECT event_id, event_json, source, event_date, start_time, city, venue,
       event_name, music_scope, data_status, ticket_status, is_recommendable
FROM events
WHERE is_recommendable = 1
ORDER BY event_date, start_time, source, event_id;
```

`events` 目前没有单独投影 `source` 列；读取器应从所选 `latest_obs_id` 关联 `observations.source`，或从对应 `event_json` 取 source（优先使用 latest observation 关联，以与 events 投影来源一致）。event_time 对应 SQLite 投影列 `start_time`，输出时命名为 `event_time`。

人工核验输出至少包含：

| 输出字段 | 来源 |
|---|---|
| source | `observations.source`（通过 `events.latest_obs_id` 关联） |
| event_id | `events.event_id` |
| event_date | `events.event_date` |
| event_time | `events.start_time` |
| city | `events.city` |
| venue | `events.venue` |
| event_name | `events.event_name` |
| music_scope | `events.music_scope` |
| data_status | `events.data_status` |
| ticket_status | `events.ticket_status` |
| program_has_content | `event_json.program` 是否为非空、去空白字符串 |
| performers_have_content | `event_json.performers` 是否为非空、去空白字符串 |
| is_recommendable | `events.is_recommendable`，供核对读取门 |

`program` / `performers` 只作为描述性信息指示，不作为推荐资格过滤条件。ticket_status 只展示，不推导为“在售”或“可去”。

## 6. 验证步骤

1. 只读列出四来源已有 NDJSON 输入位置；记录来源与文件路径，不启动网络 Runtime。
2. 在原始 NDJSON 行级解析 event 记录，输出相同 F-id 且 source 不同的逐条对照；保留所有原始证据引用。此结果用于确认 rebuild 投影前的重复情况。
3. 将选定的 NDJSON 原文件复制到唯一临时 audit directory，保持每个 NDJSON 文件内容不变；记录来源映射。遇到重名时在临时副本名中加入来源前缀，不修改原始文件。
4. 在确认全新独立目标路径后，对临时目录执行一次 `sqlite_store.rebuild()`。验证结果仅代表输入样本和当前投影逻辑。
5. 使用只读 SQLite 连接读取 `is_recommendable=1`，通过 `latest_obs_id` 关联来源；解析 `event_json` 生成字段表，并检查必需列与两个内容标志。
6. `event_date >= today` 只可用于这次临时验证中缩小展示范围，并需在输出中注明运行日期和临时筛选条件。该条件不定义最终“近期”窗口，也不能表示可购、可去或在售。
7. 对 SZYYT 结果可说明其来自 S3/S6 真实持久化样本；其他三个来源若使用 E2E fixtures，结果必须标记为 fixture 验证，不能写成真实 Runtime/生产数据验证。

可验证的范围：现有推荐布尔值能否从 SQLite 被消费、必要字段是否可输出、NDJSON 到独立临时 SQLite 的读取链是否按现有实现工作，以及样本内重复 F-id 是否可在原始记录层识别。无法验证：另外三个来源的真实 Runtime 数据质量、统一生产数据集、最终近期窗口、票务可购语义、跨源实体合并、长期更新行为与推荐排序效果。

## 7. 涉及的文件与接口

- `M4_S0_MULTI_SOURCE_RECOMMENDATION_READINESS_AUDIT.md`：数据边界与已知风险基线。
- `scripts/run_szyyt.py`、`scripts/run_szso.py`、`scripts/run_leyou_shanghai.py`、`scripts/run_szbo.py`：来源级 Runtime 与 NDJSON 输出组织；验证不调用这些采集入口。
- `pipeline/audit_log.py`：NDJSON run/event 读取与 replay。
- `pipeline/sqlite_store.py`：`rebuild(audit_dir, out_db_path)`、`observations` 与 `events` 投影、`is_recommendable` 派生列。
- `pipeline/recommend.py`：现有资格门 `data_status == VERIFIED AND music_scope == CLASSICAL`；不改其规则。
- `models/event.py`：event_json 字段来源。
- `tests/test_recommend.py`、`tests/test_v18_phase1_sqlite_rebuild.py`：既有资格与 rebuild 行为测试依据；本设计阶段不运行或修改测试。
- 真实持久化样本：`.phase2_s3_run_20261106T193911/`、`.phase2_s6_run_20261107T192809/`。三来源 E2E fixture 报告/测试仅作为 fixture 证据。

## 8. 实施前置条件

- 明确四个来源现存 NDJSON 的准确路径，并确认读权限；不存在的来源只标记缺少真实持久化样本，不临时采集。
- 运行者确认临时验证目录可用且目标 SQLite 和 `.tmp` 路径为新路径；禁止输入持久化 DB 路径。
- 约定验证结果保存位置、输出格式及完成后临时目录清理方式。
- 将验证定位为读取链路/现有资格列的工程验证；产品负责人另行定义“近期”窗口及 ticket_status 的“可去/在售”含义后，才能形成产品筛选语义。
- 如需把四来源长期统一供消费，需另行决策数据集边界与更新/来源保留策略；该事项不属于本最小方案。

## 9. 明确不做事项

不修改 Event Schema V1.1、Frozen Core 7/7、M2/M3 冻结对象、代码、测试或配置；不执行真实网络采集；不 rebuild 或覆盖任何既有持久化数据库；不把四个正式数据库表述为统一数据集；不做跨来源自动合并、模糊去重、推荐排序、艺术家黑名单、调度器、通用框架或额外抽象；不定义“近期”“可去”“在售”的产品含义；不把 fixture 说成真实生产数据；不做 SHA、哈希、字节数、行数核验。

---

**唯一推荐方案：** 临时目录汇集原始 NDJSON → rebuild 到全新独立临时 SQLite → 按原始 NDJSON 留存 F-id 跨来源重复对照 → 只读消费 `events.is_recommendable=1` 并输出人工核验字段。核心理由是复用已存在的资格投影和读取结构，同时不损害来源数据、不丢失重复证据，也不虚构当前尚不存在的统一生产数据集。

## R1 补充核查

### run_id 唯一性与合并目录行为

四个 Runtime（`scripts/run_szyyt.py`、`scripts/run_szso.py`、`scripts/run_leyou_shanghai.py`、`scripts/run_szbo.py`）分别调用 `pipeline.audit_log.start(source=..., ...)`，传入来源名（分别为 `szyyt`、`szso`、`meet-in-shanghai`、`szbo`）。`pipeline/audit_log.py` 的 `start()` 在第 205 行以 `uuid.uuid4().hex` 生成 run_id；source 不参与 UUID 值，因此 run_id 不包含来源标识。UUID4 的跨来源重复概率极低但并非逻辑上不可能。

`pipeline/sqlite_store.py` 的 `crawl_runs.run_id` 为主键（DDL 第 53–55 行）；`_insert_crawl_run()` 使用普通 `INSERT INTO crawl_runs`（第 182 行），无冲突替换或忽略策略。重复 run_id 会触发 SQLite 主键冲突并使 rebuild 失败；由于 rebuild 在临时 DB 中构建、失败时删除该临时文件，目标数据库不会因此产生半成品覆盖。NDJSON 文件名通常带来源前缀，但 rebuild 从文件内容读取 run_id，不以文件名区分主键。故原样复制四来源 NDJSON 到同一 audit directory 后，**理论上可能**因跨来源相同 run_id 冲突而失败；不会静默覆盖 crawl_runs 行。不得改写 header 来规避冲突。相同 run_id 还会令由 `run_id:seq` 构成的 obs_id 冲突。

### 相同 F-id 的四层语义

1. **原始来源记录：** 每个来源 NDJSON 文件中的事件行是原始证据。对相同 F-id 的跨来源情况，应在此层并列核对并保留文件/行记录；不得依赖后续聚合表反推完整来源证据。
2. **observations 历史观察：** 在 run_id 唯一且记录有效、run 可解析的前提下，`_insert_observation()`（`sqlite_store.py:208–243`）逐条插入事件观察。`observations` 以 `obs_id` 为主键、`(run_id, seq)` 唯一；相同 F-id 不构成冲突，因此不同来源/运行的观察都会保留。无效/不具 query eligibility 的运行仍可能保留 observations，但不会进入 events 查询投影。
3. **events 当前投影：** `_project_events()`（`sqlite_store.py:246–299`）仅选 `query_eligible=1` 且 `event_id IS NOT NULL` 的 observations，按 `(event_id, observed_at, run_id, seq)` 排序，并为每个 event_id 依序执行 `INSERT OR REPLACE`。最终每个 F-id 只有排序靠后的最新一行。该行 `latest_obs_id` 指向被选中的 observation；其 `source` 可通过 `events.latest_obs_id = observations.obs_id` 关联取得。`events` 表本身没有独立 source 列。
4. **人工核验清单：** 若清单从 events 投影读取，每个 F-id 只会展示被选中 observation 的来源及字段；即使原始 NDJSON 和 observations 有多个来源，它也可能只显示一个来源。这是当前投影语义，不是跨来源自动合并的证据。要呈现重复关系，清单需另附第 1 层的原始 NDJSON F-id 对照；不得把 events 一行当成全部来源观察。

`observations.is_recommendable` 在 `_insert_observation()` 中按当前逐行 `event_json` 构造 Event 后调用 `_derive_recommendable()` 计算。因此它对应每条 observation 的 Event。`events.is_recommendable` 则由 `_project_events()` 从最终选中的 observation 行复制，故当前投影的资格值与 `latest_obs_id` 指向的 Event 相对应，而非对同 F-id 的所有来源结果取并集或重新合并计算。

### 对原方案的影响

原方案的输入组织需加上一个明确前置门：复制前检查所有待汇集 NDJSON 的 run_id 全局唯一；如发现重复，停止该次 rebuild 并保留原始输入，不改写 header，也不尝试拼接入库。run_id 唯一时，独立临时 DB 可保留所有合格来源观察，但 `events` 与基于它生成的人工核验清单仍是每个 F-id 单条最新投影。原始 NDJSON 层的跨来源 F-id 对照仍是判断重复证据和列出全部来源的权威材料。
