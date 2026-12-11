# RUNTIME_DATA_LAYER_ARCHITECTURE_PROPOSAL

**文档类型：** 架构评估与设计（只读，不实现）
**日期：** 2026-11-05
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\`
**Git：** 无 git 仓库（既有约束）。
**只读约束：** 本轮未修改/新增任何生产代码、测试、适配器、冻结接口、schema、报告；未创建数据库；未迁移数据；未触网；未启动新适配器。**唯一新增产物为本文档。** 全部结论依据本轮实读源码。

---

## 0. 结论先行

不能只凭模块名下结论——下面所有判断都以本轮实读代码为准。一句话回答题目结尾问题：

> **最少新代码让 Chordins 第一次拥有可持续更新、可查询的演出数据库 = 只新增一层「多源编排 + 单一 SQLite 事件库」；关键发现是：`pipeline/audit_log.py` 已经是一个持久、可重放、fsync 可靠的「每次运行的观察日志（Source Observation + Crawl Run）」实现，去重与生命周期也已冻结就绪，因此真正需要新写的是「把各适配器跑起来并写进一张 SQLite 表」这一步，以及在其上的一个极简只读查询入口。**

复用优先级（最高→低）：**audit_log（现成持久运行记录）→ dedup/identity（现成跨源身份）→ event_transition/lifecycle/freshness（现成变更与过期判定）→ recommend/validate（现成推荐门槛）→ review_log（现成审核持久化）**。

---

## 1. 第一部分：现有架构复核（依据代码）

### 1.1 pipeline 实际调用顺序（`build_event` 为胶水，`pipeline/build_event.py`）

完整链（NCPA 原始项目页场景）：

```
RawCandidate
  └─ build_event(candidate, city, year_hint)      # pipeline/build_event.py:51
       ├─ normalize.normalize_date / normalize_time / split_venue / collapse_whitespace
       ├─ classify.classify(program, performers, title)   # 委托，精度优先
       ├─ make_event_id(...)                 # dedup.py —— F/P 身份
       └─ validate(event)                    # 决定 data_status
             若要跨日期拆分：
       session_split.split_sessions(raw_text) # 每个 (日期,时间,标题,正文) 一个 Session
             之后每 Session → 各自 Event
             可选：apply_lifecycle(...)      # 仅在官方源暴露取消/改期信号时由适配器调用
BaseAdapter/GenericRunner/SourceManager：**不存在**（无统一接口层，各源函数签名异构）。
```

### 1.2 是否有可直接复用的统一入口？

**没有。** 各源 smoke 脚本各自调各自的 `discover`/`parse_*`/`build_events`（签名差异大：JSON payload、HTML、SSR、ASMX），无统一 `run(source) -> List[Event]` 接口。这正是要「新增编排层」的原因——但**新建编排层不修改任何适配器**即可（用最小的源侧 shim 包住现有函数，见 §6）。

### 1.3 哪些模块有副作用？可独立调用？需要文件/运行环境？

| 模块 | 副作用 | 独立调用 | 需文件/环境 | 依据 |
|---|---|---|---|---|
| `normalize.py` | 无 | 可 | 无 | 纯函数 |
| `classify.py` | 无 | 可 | 无 | 纯函数 |
| `session_split.py` | 无 | 可 | 无 | 纯函数 |
| `validate.py` | **改 `event.data_status`（就地）** | 可 | 无 | `validate(event)` mutate |
| `dedup.py` | 无 | 可 | 无 | 纯 |
| `identity.py` | 无 | 可 | 无 | 纯 |
| `recommend.py` | 无 | 可 | 无 | 纯 |
| `lifecycle.py`/`event_lifecycle.py`/`event_transition.py`/`freshness.py` | 无（`apply_lifecycle` 就地改 event 字段） | 可 | 无 | 纯/派生 |
| `audit_log.py` | **写 NDJSON 文件 + fsync** | 可 | **需目录** | `start/replay` |
| `candidate_index.py` | 无（只读 replay） | 可 | **需读 audit 文件** | `index_runs` |
| `review_log.py` | **写审核 ledger 文件** | 可 | **需文件** | 原子写+锁 |
| `sources/*.py` | **网络抓取** | 可 | **需网络/真实 URL 或注入载荷** | 各 `fetch_*` |

**结论：** 纯函数类（normalize/classify/session_split/dedup/identity/recommend/lifecycle/event_transition/freshness）全部可被运行态层直接复用，零适配。唯一副作用是 `validate`/`apply_lifecycle` 的就地字段写入（属预期内的事件构建语义）。文件类（audit/review）已经带好成熟持久化与原子写、锁、fsync 基础设施。

### 1.4 已实现但未被统一调用的功能

1. **`audit_log` 持久运行记录**：已实现（V1.6-B1/B2 冻结），含 `run_header/event/run_meta`、`obs_id`、`source_key`、`snapshot_hash`、`replay`。目前 `SOURCE` 常量写死为 `"szdjy"`（`audit_log.py:30`），实际由 `szbo_smoke`/`szdjy_smoke` 在各自 smoke 中逐源调用——**没有一个入口把全部源都导进去**。
2. **`candidate_index` + `bridge_candidate` + `candidate_export` + `export_candidates`**：跨源去重/桥接候选，只读、确定性、已冻结，只在 `scripts/export_candidates.py` 手动调用，无自动化。
3. **`review_log` + `record_decision`/`review_summary`/`view_review_history`**：审核决策持久化与查询，已冻结，仅 CLI 手动用。
4. **`event_transition`/`freshness`**：变更判定与过期判定，已有测试，未接入任何运行流程。

### 1.5 现有持久化/运行记录机制（重要）

- **`audit_log`**：每 run 一个 `{source}-{run_id}.ndjson`；`run_header`（挂 STARTED 后先 fsync 再做网络 I/O）+ 逐 event 行（`obs_id`、`observed_at`、`event_json` 冻结快照、`snapshot_hash`）+ `run_meta`（outcome / events_emitted / page_errors）。**已具备：每次采集的运行记录 + 来源观察 + 因果一致性哈希 + 重放。**
- **`review_log`**：append-only 审核 ledger，绑定候选快照的 SHA-256，含原子替换、排他锁、fsync 目录。
- **没有**：跨越多个 run 的「汇总事件库」（只按 rn 隔离）、无 SQL/索引、无合并后落库、无查询接口。

---

## 2. 第二部分：持久化方案比较与推荐

### 2.1 比较表

| 维度 | SQLite | JSONL 文件（现有 audit 风格） | PostgreSQL |
|---|---|---|---|
| 新依赖 | **0（stdlib `sqlite3`）** | 0 | 需客户端库 + 服务 |
| 部署复杂度 | 极低（一个文件） | 低 | **高（服务器/网络/凭据/备份）** |
| 维护成本 | 低（无服务） | 低（需自管分区） | 中高（专项运维） |
| 查询能力 | **强（标准 SQL、索引、范围/连表）** | 弱（全量扫描/自写） | 最强 |
| 并发写入 | 单写者（项目为单机串行采集，足够） | 追加安全、更新需重写 | 高并发 |
| 事务与一致性 | **ACID 单文件事务** | 无原生事务（须同 audit_log 的原子替换） | 强 ACID |
| 备份 | 单文件复制（需注意 WAL） | 文件复制 | pg_dump/快照 |
| 迁移 | 轻（schema 变更+迁移脚本） | 自管 | 成熟迁移 |
| 对 Event V1.1 适配成本 | 低（20 字段扁平映射，`asdict` 直用） | 低（`to_dict` 直用） | 低 |
| 未来扩展 | 单机够用；多机需换 | 线性文件、难扩展 | 最强 |
| 失败原子性 | 事务 | 满分（audit 已实现原子写） | 事务 |

### 2.2 明确推荐：**SQLite**

理由（不为技术先进选复杂方案）：
1. **零新依赖**：`sqlite3` 在标准库，不破坏 `requirements.txt`「仅 requests/pytest」的闭包与冻结基线。
2. **覆盖全部职能需求**：事件汇总表 + 运行记录表 + 观察表 + 审核关联表，需要的是「按城市/日期/场馆/艺术家过滤 + 按 F-id 去重 + 判定 VERIFIED」——SQL 的 WHERE/INDEX 恰好胜任；JSONL 对这些查询要全量扫描自写，明显更费。
3. **单机串行采集模型与 SQLite 单写者模型天然匹配**：编排按源串行/轻量并发（见 §6），无高写并发需求。
4. **事务/一致性**：把「一批事件 + 运行 meta + 观察行」包进一个事务原子提交，避免 JSONL 多文件之间的不一致。
5. **审计/重放的既有价值不丢**：SQLite 汇总库 + 现有 audit NDJSON 原始日志**两者并存**——NDJSON 保留「原始观察、可重放、不可篡改」的审计价值（已冻结、不必弃），SQLite 提供「跨 run 汇总、可查询、已去重」的运行态视图。二者通过 `run_id`/`obs_id`/`event_json` 对齐，互不替代。**（这是本设计的关键点：不推翻现有冻结层，只在其上叠一层汇总视图。）**

结论：SQLite **足以**支持初期单机运行；PostgreSQL 留作「未来多机/高并发/多人协作」的演进选项，现在引入属于过度设计。

---

## 3. 第三部分：最小数据架构设计

> 题目提示：逻辑对象 ≠ 四张表。以下依据现有代码给出最小实现。

### 3.1 直接复用 Event V1.1 的信息

`Event`（`models/event.py`）的 20 个冻结字段**全部可原样落到一张 `events` 表**，作为「规范化后的事件」。身份与派生判定直接复用：
- `event_id`（就是 F-id/P-id，`dedup.make_event_id`）→ 主身份键。
- `music_scope`/`data_status`/`ticket_status`/`event_status` → 过滤与降级。
- `is_recommendable`（`recommend.py`）= `data_status==VERIFIED AND music_scope==CLASSICAL` → 直接复用为「符合推荐条件」判定。
- `last_updated`（`build_event` 时刻写入 UTC ISO）→ 新鲜度锚点（`freshness.py` 复用）。

### 3.2 不能塞入 Event V1.1、需要在表外承载的信息

1. **运行/观察来源证据**（哪次 run、哪个源、observed_at、源侧 session 键）：`audit_log` 已在**行级**（`run_id`/`obs_id`/`source_key`/`observed_at`/`snapshot_hash`）承载，**不入 Event 20 字段**。运行态库的 `observations` 表即此一行的镜像/检索视图。
2. **跨 run 的「该事件当前由哪些源观察、观察时间、是否仍在该源 feed」**：Event 单条无法表达「一个真实事件被 2 个源同时抓到」——需要**一（事件）对多（观察）**。
3. **去重候选/审核状态**：`review_log` 的 ACCEPT/REJECT/DEFER 绑定到 candidate 快照，属审核态，不入 Event。

### 3.3 四个逻辑对象的最小落表

| 逻辑对象 | 最小落表 | 说明 |
|---|---|---|
| **A. Event Store** | `events`（1 表） | `event_id` 主键（F/P），20 冻结字段平铺；派生辅助列（`is_recommendable`、`lifecycle_state`、`freshness`）为**派生、可重算**，不入冻结 Event 语义，允许冗余存储以加速查询 |
| **B. Source Observation** | `observations`（1 表） | 每行 = 一条 audit event 行：`obs_id`、`run_id`、`source`、`source_key`、`observed_at`、`event_id`(关联) 、`snapshot_hash`。**同一事件多源 = 多行 observations 指向同一 `events.event_id`** |
| **C. Crawl Run** | `crawl_runs`（1 表） | `run_id`、`source`、`started_at`、`finished_at`、`status`(running/ok/partial/failed/aborted)、`fetched_count`、`error_count`、`errors_summary` |
| **D. Review State** | 复用 `review_log` ledger + `events` 上不改字段 | 审核状态（accept/reject/defer）不进 Event；以 `events.event_id` 为桥梁，把现有 `review_log` 的候选判定关联到该事件 |

**要不要独立 observation 表？——要。** 因为「一个事件对应多个来源」和「来源消失/更新」都必须以观察为粒度追踪；若只存合并后的 Event 单条，会丢失「哪个源在什么时候看到它」的证据，也无法回答「某个源本期是否仍在 feed 中」（→ 见 3.6/§7 的来源消失）。

### 3.4 信息的去重与「避免重复采集导致重复写入」

去重完全不重写现成逻辑：
- **写入判定复用 `dedup_resolution.resolve`**（`dedup_resolution.py`）：
  - `EXACT_MATCH`（同 F-id）→ 该观察并入已有 `events` 行，**不新增事件行**，仅追加 `observations` 行。
  - `PROBABLE_DUPLICATE` → **不合并**，仅记为候选，交审核（沿用现有 `candidate_index`/`review_log` 语义：候选/审核 ≠ 合并）。
  - `UNIQUE` → 新增 `events` 行 + `observations` 行。
- F/P 身份语义（`identity.py`）原样保留：完整事件走 F-id（跨源同一 id），不完整走 P-id（源局部）。**重复执行同一采集**：同 `source_key`/同 `snapshot_hash` 在 `observations` 上做幂等（`last_updated`/hash 比对），**不产生重复事件行**。

### 3.5 一个 Event 对应多个来源

见 3.3：`events.event_id` ↔ `observations.*`（1:N）。跨源同一真实事件合并后，`events` 存一行的「最新/最全」合成字段（合并展示层），`observations` 保留各源原始快照与证据。**注意**：合并展示层是**读取时合成**，不是修改冻结 Event——不触碰 schema。

### 3.6 取消 / 改期 / 售罄 / 来源消失

全部**复用冻结语义**，运行态层不新增规则（题目明确「不擅自改变现有身份与生命周期规则」）：
- **取消/改期**：新快照自身显式 `event_status=CANCELLED/POSTPONED` 或新日期/时间 → `apply_lifecycle`/`event_transition.transitions` 判定（`CANCELLED`/`POSTPONED`/`TIME_CHANGED`），运行态据此**更新** `events` 行并只读记录 transition。**来源明确优先，MISSING ≠ CANCELLED。**
- **售罄**：`ticket_status=SOLD_OUT` → 永不视为取消（`event_lifecycle` 硬约束），仅状态变化。
- **来源消失**：某源下一期不再产出某事件 → 由「该源上一期 vs 本期 observations 对比」得到 `ABSENT_FROM_FEED`（`event_transition.acknowledge_absent`），**不是取消**；仅把该观察标记为 absent/expired，事件本身是否保留取决于**是否还有其它活跃源观察它**。只有零源观察 + 过期 → `freshness` STALE 提示刷新，不自动删/不自动取消。

### 3.7 时间与时区

统一以**本地（Asia/Shanghai, +08:00）日期** + `start_time "HH:MM"` 存储（`event_date` 为 `YYYY-MM-DD` 字符串，`start_time` 为 `HH:MM`），不换算 UTC 到日——因为演出日期是「当地日历日」。`last_updated` 用 UTC ISO（`build_event` 已如此）。运行态层须**显式记录所用时区**（`shanghai_music_hall.py:66` 已处理 Asia/Shanghai，可参照），避免跨日边界歧义。**不引入 tz 数据库依赖。**

---

## 4. 第四部分：统一采集编排设计

### 4.1 目标与约束映射

| 要求 | 设计 |
|---|---|
| 单独跑一个源 | CLI `run --source szyyt` |
| 批量跑一个城市 | `run --city 深圳`（内部查源-城市映射） |
| 单源失败不断全局 | per-source 独立 try/except + status=failed，继续后续 |
| 支持运行记录 | 每次 run 写 `crawl_runs` 行 + 复用 `audit_log` NDJSON 原生日志 |
| 支持重复执行 | `run_id` 每次唯一；事件写入幂等（见 3.4） |
| 安全中断 | audit 的 `run_header` 先 fsync 再抓取；中断留下 `incomplete` run（`replay.status=incomplete`），不影响已完成 run；SQLite 事务未提交回滚 |
| 按源控制频率 | `crawl_runs` 记录 `finished_at`，编排层按源最小间隔门控（如日历源每日、Discovery 源每周，复用 `SOURCE_TRUST_MATRIX` 建议） |
| 未知不完全候选不得升级为 VERIFIED | **不新增任何「强行 VERIFIED」逻辑**。写入层只把 adapter 产出的 `data_status` 原样落库；跨源补全只在「该事件已具备完整必填字段」时才可能 VERIFIED（由冻结 `validate` 决定），且**禁止**未经审核把 P-id 缺字段事件提升。 |

### 4.2 编排层结构（最小新代码）

```
run_event_source(
    adapter_shim,      # 用现有源函数包一层: fetch+discover+parse+build -> List[Event]
    source, city,
    audit_dir,         # 写 audit NDJSON（复用 audit_log.start/append/finish）
    db_conn,           # 写 SQLite（新增薄封装）
):
    run_id, handle = audit_log.start(source, now, app_version, audit_dir)  # 先锁、先 fsync
    try:
        events = adapter_shim.run()          # 源侧 shim，复用现有 discover/build；网络异常在源内
        for e in events:
            handle.append_event(e, observed_at, source_key=...)  # 追加 NDJSON
            write_event_into_db(db_conn, e, obs=...)             # dedup_resolution + 事务插入
        handle.finish(ok/partial/failed, ...)
    except Exception as ex:
        handle.abort_close(); crawl_runs.status=failed; raise/标记
```

**异常处理与重试**：
- 网络异常：源内重试 1-2 次（沿用各 smoke 现有超时/重试），仍失败 → 本源 `failed`，**不影响其它源**。
- 幂等写入：DB 插入用 `INSERT ... ON CONFLICT(event_id) DO NOTHING/UPDATE`（事件行）+ `observations` 按 obs_id 幂等。
- **数据事务边界**：一个 run 的「写 audit NDJSON + 更新 events/observations + 写 crawl_runs meta」在逻辑上是一个单位；SQLite 事务保证 DB 侧原子提交。audit NDJSON 是追加日志（天然可重放），与 DB 不一致时以 audit 为审计真相、DB 可重建（见回滚）。

**不做**：分布式调度、队列、多进程并发写库。单进程串行/`--parallel` 仅指**每个源独立顺序**跑，且 DB 单写者。

### 4.3 不触碰冻结边界

编排层是**新增文件**（如 `runtime/crawl_runtime.py` + `runtime/sqlite_store.py` + `scripts/run_sources.py`），**不改**任何 `models/`、`pipeline/`、`sources/`、`tests/` 既有文件、不改 7 个 Frozen Core SHA-256。源侧 shim 以「包一层现有函数」方式新增，不改适配器本体。

---

## 5. 第五部分：推荐查询接口

### 5.1 直接复用现成函数

题目问「是否可直接复用 recommend」——**是**，`pipeline/recommend.is_recommendable(event)`（= VERIFIED + CLASSICAL）可在写入后对每事件算好并冗余存在 `events.is_recommendable` 派生列（重算幂等），查询用它过滤即可。不需要重构推荐逻辑。

### 5.2 第一版最小查询（SQL 直出，无全文/画像/个性化）

| 查询 | 实现 | 复用 |
|---|---|---|
| 按城市 | `WHERE city=?` | — |
| 按日期范围 | `event_date BETWEEN ? AND ?` | — |
| 按场馆 | `venue=?` (`venue_hall` 可选降级) | normalize 已拆 |
| 按艺术家 | `performers LIKE` OR `soloists LIKE` OR `conductor LIKE` | 直接字段匹配（不做 NLP） |
| 仅推荐 | `is_recommendable=1` | **`recommend.is_recommendable`** |
| 不完整谨慎降级 | 返回 `data_status`/`music_scope`/缺失字段标记，由上层按 `NEEDS_CHECK`/`UNKNOWN` 谨慎展示；`is_recommendable=0` 不与「推荐事件」混排 | **`validate`/`quality`** 语义 |

**注意**：艺术家查询用精确/子串匹配即可，因为各源已把 performers 归一为同一艺术家（跨语言用既有 `bridge_candidate`/`artist_aliases` 候选，不另造搜索）。

### 5.3 查询层形态

极简只读 `scripts/query_events.py` 或 `runtime/query.py`，只 SELECT，不写库。**不设计**分页大表外的高级功能；第一版满足「能问出今天/某城/某馆/某艺人可推荐的古典演出」。

---

## 6. 第六部分：最小可行落地路径（分阶段实施计划，需负责人批准）

> 每步给出交付物/文件范围/测试/验收/回滚/冻结触碰。选「单一来源端到端验证」的来源：**`szyyt.py`（深圳音乐厅）**——理由：官方 SSR 源、字段相对完整（date/time/venue/price 齐、可 VERIFIED）、live 32 场 CLASSICAL=27、测试覆盖好（`tests/test_szyyt_adapter.py`）、维护成本低；**不是数据量最大**（SZSO 虽量大但 ticket_status 恒 UNKNOWN、无票价，验证完整可推荐流不如 szyyt 干净）。

| 步骤 | 交付物 | 文件范围（全为新增，不改既有） | 测试 | 验收标准 | 回滚 | 触碰冻结 |
|---|---|---|---|---|---|---|
| **1. 存储层原型** | SQLite store：`events`/`observations`/`crawl_runs` 3 表 + 幂等 upsert + 最小观察写入 | `runtime/sqlite_store.py` + `tests/test_sqlite_store.py` | 建表/幂等/事务/重放对齐 | 表结构、重复写入不产生重复事件行、事务回滚正确 | 删新建目录即可；零既有影响 | 否 |
| **2. 单源端到端** | `scripts/run_sources.py --source szyyt` 打通 audit→DB→`crawl_runs` | `runtime/crawl_runtime.py` + `scripts/run_sources.py` + shim `runtime/adapters/szyyt_shim.py` + 测试 | 一次 szyyt 离线/带 fixture 跑通：NDJSON 与 DB 行数一致、VERIFIED/NEEDS_CHECK 如实 | 事件写入可被查询；`is_recommendable` 与 `recommend` 判定一致；run 记录完整 | 删除 runtime 新文件；不影响 szyyt 本体 | 否 |
| **3. 统一编排** | 多源/按城市批跑、单源失败不中断、按源频率门控、安全中断 | 扩 `crawl_runtime.py`（其余源 shim 逐个新增）+ 测试 | 城市过滤、单源故障隔离、幂等重跑 | N 个源各写独立 audit run + DB 汇总；某源异常不影响其余 | 同上 | 否 |
| **4. 查询接口** | `runtime/query.py` / `scripts/query_events.py` 只读查询 + 谨慎降级展示 | 新增 + 测试 | 六类查询 + 空结果/不完整降级 | 能回答「某城/日期/场馆/艺人 的推荐古典」 | 不写库，极易回滚 | 否 |
| **5. 扩大来源** | 依次接入剩余 17 源 shim + 城市扩展（西安等后续另立） | 每源自带 shim + 测试 | 逐源端到端 | 各源真实数据可写库可查询；跨源同场正确合并候选 | 逐源移除 shim | 否 |

**贯穿铁律：** 每步不触碰 7 个 Frozen Core、不改任一 `models/`/`pipeline/` 既有文件、不改既有 `sources/` 适配器。新增文件不进入任何冻结哈希清单。测试沿用现有 pytest 体系，新增到 `tests/`。

---

## 7. 第七部分：风险与边界

| 风险 | 现状/对策 | 是否改规则 |
|---|---|---|
| Event ID 与跨源身份一致性 | F/P 身份已冻结（`dedup.make_event_id`/`identity`）；运行态以 F-id 为主合并键、P-id 源局部，**不重定义** | 否 |
| 同一事件不同场次（多 session） | `session_split` 已按「每日期+时间一场」拆分；同一项目多场次 = 多 Event，各自 F-id 互异；拉赫林 3 场先例已验 | 否 |
| 同一演出跨平台重复 | `dedup_resolution`：EXACT_MATCH 并入、PROBABLE_DUPLICATE 仅候选；**不自动合并**，审核决定（沿用 review_log） | 否 |
| 来源数据更新与删除 | 观察级追踪：更新 = 新观察并入现有事件；某源删除/下架 = `ABSENT_FROM_FEED`（非取消） | 否 |
| 取消 / 改期 | `event_transition`/`lifecycle`：来源明确优先；MISSING≠CANCELLED；售罄≠取消 | 否 |
| 数据过期 | `freshness` STALE/UNKNOWN + `last_updated` 锚点；不自动删，只提示刷新 | 否 |
| 时间与时区 | `event_date` 当地日历日 + `start_time HH:MM`；`last_updated` UTC；显式记录时区，不引 tz 依赖（参照 `shanghai_music_hall.py:66`） | 否 |
| 程序单不完整 | program/performers 缺失不阻推荐（`is_recommendable` 不含 program），仅 `is_info_rich` 把关展示 | 否 |
| 巡演源缺 venue/start_time | Wu 深圳等 → P-id、NEEDS_CHECK、不可 VERIFIED；需下游源（szyyt）交叉，且交叉仅在完整事件可判断（冻结 `validate`）；**禁止**未经审核强制升级 | 否 |
| 审核记录与生命周期冲突 | 审核态（review_log）独立于事件态（event_status/data_status）；运行态层不做「审核即改事件」，二者通过 event_id 关联但不同写 | 否 |
| 数据库损坏与备份恢复 | SQLite 单文件 + WAL/`PRAGMA` 常规；**audit NDJSON 为审计真相、可重放重建 DB**——DB 损坏可全量从 audit 重插，出错可回滚到重建后状态 | 否 |

---

## 8. 需要负责人决定的技术选项

1. **存储最终选型**：推荐 **SQLite**（零依赖）；是否接受？还是要 JSONL-only（拒绝 SQL）或 PostgreSQL（多机需求，本期不建议）？
2. **SQLite 与 audit NDJSON 的定位**：本设计建议**两者并存**（NDJSON=原始审计真相、SQLite=运行态汇总检索视图）。是否接受双写？还是只保留其一？
3. **派生列（`is_recommendable`/`lifecycle_state`/`freshness`）是否允许冗余落库**（加速查询、可重算），还是**只存 20 冻结字段**、派生全部查询时现算？
4. **来源消失的处理**：`ABSENT_FROM_FEED` 后，事件在「无任何活跃源观察 + 过期」时：**保留待刷新 / 标记历史 / 软隐藏**——选哪个，是否纳入第一版？
5. **第一版端到端验证的源**：建议 **szyyt**（稳定/字段全/测试好/维护低）；是否同意？还是优先 SZSO（量大但缺票价票态）？
6. **自动化程度**：第一版是「手动 CLI 编排」（逐步跑各源），还是要一周期性的轻量调度（如 cron/任务计划）？后者不引入外部调度器，用 OS 级即可。
7. **审核入口**：跨源 PROBABLE_DUPLICATE 的审核是否复用现有 `review_log` CLI（不动冻结），还是后续在运行态层另起只读视图？

---

## 9. 题目核心问题的最终回答

**如何用最少的新代码，让 Chordins 第一次真正拥有一个可持续更新、可查询的演出数据库？**

1. **不重造任何轮子**：`dedup`/`identity`/`validate`/`recommend`/`lifecycle`/`event_transition`/`freshness`/`classify`/`normalize`——全部已冻结、已测试、纯函数可复用，**零改动**。`audit_log` 已经是「每次采集的运行记录 + 来源观察」的持久实现。
2. **只新增两样东西**：
   - 一个 **SQLite 事件库薄封装**（3 张表：`events`/`observations`/`crawl_runs`，幂等 upsert + 事务），这是唯一真正新的持久化。
   - 一个 **极简多源编排 CLI**（每源用一个 shim 包住现有 `discover`+`build`，跑完写 audit NDJSON + SQLite），加一个**只读查询入口**。
3. **复用而非迁移**：audit NDJSON 保留为审计真相，SQLite 作为可查询汇总视图，以 `run_id`/`obs_id`/`event_id` 对齐；DB 可用 audit 重放重建，天然具备备份与回滚。
4. **身份与生命周期零仲裁**：合并键 = 冻结 F-id；取消/改期/售罄/来源消失全走冻结 `event_transition`/`lifecycle`/`freshness` 语义，运行态层不加新规则。
5. **遵守硬约束**：不碰 Event V1.1、不碰 7 个 Frozen Core、不碰既有适配器/测试/冻结接口；新增文件全在 `runtime/` + 新 `scripts/` + 新 `tests/`，不在任何冻结清单内。

**净效果：** 以「新写约 3 个模块（sqlite_store / crawl_runtime / query）+ 每源一个 shim」的极小新增，即可把所有源跑起来、持久下来、合并去重、按城市/日期/场馆/艺人/推荐条件可查询；其余能力全部来自现有冻结管线。这就是「最少新代码、第一次真正拥有一套可持续更新、可查询的演出数据库」的落地路径。

---

*本提案为只读架构评估与设计产物，未实施、未改任何代码/数据/冻结基线。等待负责人审阅与选项裁定后再进入实施阶段。*
