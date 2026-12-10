# RUNTIME_DATA_LAYER_IMPLEMENTATION_READINESS_REVIEW

**文档类型：** 实施前设计复核（只读；授权范围 = 复核 audit_log 可重建性、NDJSON/SQLite 一致性、首个端到端来源）
**日期：** 2026-11-05
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler\`
**只读约束：** 本轮未编写生产代码、未创建数据库、未修改任何适配器/Event V1.1/Frozen Core/pipeline/现有文件；未触网；未执行采集。**唯一新增产物为本文档。**
**证据原则：** 每条结论标明「代码已证明（code-proven，测试/实现直证）」或「设计推断（design-only，尚无实现佐证）」，不混淆。

---

## 0. 结论先行

1. **audit_log 足以重建「当前有效事件表」，但不含 RawCandidate**：audit NDJSON 存的是 `event.to_dict()` —— **构建后、校验后的冻结 Event 快照**（含 F/P 身份、data_status/event_status/music_scope 等最终状态），**不是原始页面/RawCandidate**。因此它能重建 SQLite 的 `events`/`observations`（可查询、已去重、状态正确），但**不能重跑整条 pipeline**（无法对原始输入重新归一化/分类/拆分会话）。如需「原始输入可重放」须在 run 时另存 RawCandidate — 这是**最小补充方案**（见 §3）。
2. **权威数据源 = audit NDJSON**；SQLite 是从 audit 可**派生重建**（重放）的检索视图。两者不可天然原子，崩溃恢复以 audit 为准、DB 可重建（见 §4）。
3. **首个端到端来源选择：`szyyt`（深圳音乐厅）成立且证据充分**。历史 smoke 记录为 **32 场 / CLASSICAL=27 / NEEDS_CHECK=2 / EXCEPTION=0 / VERIFIED 可达**；任务提示的「szyyt smoke 中 CLASSICAL=0」**在本仓库任何记录中均不存在**（详见 §5 逐条澄清）。szyyt 同时是少数已有统一 `crawl() -> List[Event]` 可注入入口的来源，运行层 shim 成本最低。

---

## A 部分 — audit_log 的可重建性

### A.1 NDJSON 里到底存了什么（代码直证）

`pipeline/audit_log.py`：
- `append_event(event, observed_at, source_key=None)` → `event_json = event.to_dict()`（`audit_log.py:133`），行结构（`:138-154`）：
  ```
  {type:"event", schema_version:1, run_id, seq, obs_id:"<run_id>:<seq>",
   source, source_url, observed_at, event_json:{20 字段冻结快照}, snapshot_hash,
   source_key?}           # source_key 行级、可选、缺失即省略
  ```
- `run_header` 与 `run_meta` 行：`run_id`、`source`、`run_started_at/finished_at`、`outcome`、`events_emitted`、`page_errors`（`:213-196`）。
- `start(...)` 用 `O_EXCL` 独占创建，先写 header 并 fsync 再返回（`:206-227`）——「先落 header、再做网络」的崩溃可探测设计。

**关键事实**：`event_json` 是 `build_event → validate` **之后**的 Event（`build_event.py:84-88` 已把 `classify`/`make_event_id`/`validate` 的结果写进 Event）。它**不包含** `RawCandidate`、不包含 `raw_page_content`、不包含 session-split 的中间体。

### A.2 逐项核对（你的 6 问）

| 问题 | 结论 | 证据性质 |
|---|---|---|
| 1. 是否含完整 RawCandidate/等价 payload | **否**。只含构建后 Event；RawCandidate 仅在适配器内瞬时构建后被丢弃，全仓无任何 RawCandidate 持久化。`event_json` 的 `program`/`performers` 等是 normalize/classify 后的文本 | code-proven（audit_log.py:133 `to_dict`；grep 无 RawCandidate 落盘） |
| 2. 能否恢复 obs_id / source_key / run_id | **能**，都在行级字段 | code-proven（`:141-146`、`:152-154`；`test_v16_audit_log.py:434-446` 往返测试） |
| 3. 是否含事件身份与状态转换信息 | **能**。`event_id`（F/P，`make_event_id` 产物）+ `data_status`(VERIFIED/NEEDS_CHECK) + `event_status`(CANCELLED/POSTPONED/NORMAL) + `music_scope` + `ticket_status` 全在 `event_json`；身份通过 `f_id_for`/`p_id_for`（`identity.py`）可复算 | code-proven（`to_dict` 全 20 字段；`test_p_to_f_snapshots_are_not_rewritten` 直证身份行保留） |
| 4. 能否恢复跨来源 observations↔Event 关系 | **能（在 events 层面）**。观测行带 `source`；同一真实事件跨源因其 F-id 相同 → 以 `event_id` 归并即重建「事件↔多观察」。P-id 场景（缺字段）为源局部，`candidate_index` 已用 EXACT_MATCH/PROBABLE_DUPLICATE 处理跨源候选 | code-proven（candidate_index.py + dedup_resolution 已读回 audit 重建候选） |
| 5. 能否重建当前有效事件 | **能重建 events/observations（DB 检索视图）**：`event_json` 已含最终 data_status/music_scope/ticket，逐 observation 重放 + 按 F-id 归并即可生成当前可查询事件。**不能**重跑 normalize/classify/session_split（无原始输入） | 建成即可（重放语义 code-proven；「重跑 pipeline」不可能为设计边界） |
| 6. 不完整/截断/重复/版本兼容 | **截断/中断**：header 无 meta → replay `status=incomplete`（`:207` 测试）；**损坏行**：`corrupted_lines` 计数跳过（`:180`）；**重复写入**：同 run 内 seq 单调、obs_id 不重用（`:222`）、O_EXCL 不覆盖既有 run（`:263`）；**版本**：每行 `schema_version=1`（哈希不覆盖元数据——`:13-16` 明示），**但无迁移机制**，未来 schema 变更需显式处理（当前无隐患） | 前四项 code-proven；版本迁移为设计推断（未来风险） |

### A.3 明确的缺失与最小补充方案（不修改 audit_log）

- **缺失**：原始页面 / RawCandidate / session-split 中间体没有持久化 → 「对原始输入再处理」不可回放。
- **是否阻塞运行态库**：**不阻塞**。SQLite `events`/`observations` 的语义是「当前有效事件 + 来源观察」，audit 的 `event_json` 已足够。原始输入只对「日后改规则重算」有价值，属锦上添花。
- **最小补充（可选，不影响冻结）**：在**新增的**运行层 shim 里，把适配器产生的 RawCandidate（或原始 HTML/payload）**额外**写一份到运行层自己的目录（如 `runtime/raw/<source>-<runid>.jsonl`），与 audit NDJSON 平行、以 `obs_id` 关联。**不改 audit_log**、不进冻结清单。

---

## B 部分 — NDJSON 与 SQLite 一致性（崩溃恢复）

### B.1 边界事实（不假设两文件原子）

audit NDJSON（追加、fsync、O_EXCL）与 SQLite（事务）是**两个独立文件系统写入**，**天然不成一个原子事务**。恢复策略须有一个**权威源** + 一个**可重建视图**。

### B.2 权威与恢复策略（明确指定）

**权威数据源 = audit NDJSON**（冻结、可重放、不可变的追加审计真相）。
**SQLite = 派生视图**，可由 audit 全量**重建**（`replay` 所有 run → 重跑归并 → 重插）。因此 SQLite 任何不一致都可「删表重建」，不会丢数据。

对 7 种情形的具体处理：

| 场景 | 恢复策略 |
|---|---|
| 1. NDJSON 写入成功、SQLite 失败 | NDJSON 已是最终真相 → 本 run 数据不丢；SQLite 侧该 run 事务未提交自动回滚，**下次重建/增量时从 audit 补插即可**。DB 不因少一个 run 而损坏。 |
| 2. SQLite 写入成功、run 记录写入失败 | run 记录（`crawl_runs`）是 SQLite 内事务的一部分；与 events/observations 同事务提交。若写 events 的表成功但 `crawl_runs` 提交失败 → **整个 run 事务回滚**（SQLite 单事务保证），DB 回到 run 前状态；NDJSON 仍完整，重放补即可。不出现「有事件无 run 记录」的半态。 |
| 3. 同一 run 重复重放 | 幂等：`observations` 以 `(run_id, seq, obs_id)` 为唯一键（`ON CONFLICT DO NOTHING`）；`events` 以 `event_id` 为主键、仅首次插入/按规则更新。重复 replay 不产生重复行。 |
| 4. 同一 observation 重复写入 | 同上：obs_id 唯一 → 第二次静默跳过或覆盖为同值（结果幂等）。audit 侧本身不允许同 obs_id 复用（code-proven）。 |
| 5. 运行中断后重新执行 | audit：header 已落、meta 缺失 → 该 run `incomplete`，**不作为完整数据**；运行层对 incomplete run 的事件**不写入 DB 的 events**（或单独标记 `run_incomplete` 观察，不混入有效集合）。下次调度新建 `run_id` 重跑，不续写旧 run。 |
| 6. 数据库损坏后的重建 | 从 audit 全量重建：`SELECT` 所有 NDJSON run → `replay` → 按 F-id 归并 → 重建 `events`/`observations`/`crawl_runs`。可后台离线执行；重建期间只读不可写（或写临时库后原子切换）。 |
| 7. 事务边界 | 单 run 的「events 归并 + observations 追加 + crawl_runs meta」放在**一个 SQLite 事务**；audit 的 NDJSON 追加在 DB 事务**之前或独立**（audit 为真相，时序：先 audit 后 DB，或 audit 与 DB 各自保证内部原子，跨二者以 audit 为准、DB 可重放对齐）。 |

**一致性不变量**：
- 任何时刻 `events ⊆ (所有 complete run 的事件归并结果)` 成立；删推算只有 DB 重建时才需要。
- 审计真相不回推覆盖；运行层从不修改 audit NDJSON。
- 观测不到正式 `run_meta` 的 run → 不进有效 `events`（打断点安全）。

---

## C 部分 — 首个端到端验证来源：最终选择

### C.1 澄清任务提示的「szyyt smoke CLASSICAL=0」

全仓检索（报告 + 代码 + fixture + 测试）**均无**「szyyt CLASSICAL=0」记录。实际证据：

- **szyyt live smoke（2026-09-22，`V14_B3_S1_SZYHT_IMPLEMENTATION_REPORT.md` §6）**：
  ```
  RAW_COUNT=32  UPCOMING_COUNT=32  EXCEPTION_COUNT=0
  CITY_COUNT=32/32  VENUE_COUNT=32/32
  CLASSICAL_COUNT=27  NEEDS_CHECK_COUNT=2   DISCOVERY_STATUS=PARTIAL
  ```
- **fixture 测试**：`test_szyyt_adapter.py` 直证 Gerstein 场 `music_scope==CLASSICAL` 且 `data_status==VERIFIED`（`test_event_identity_and_quality_are_stable`）。
- **`CLASSICAL` 数偏低的其它源**（易混淆）：
  - **Xinghai**（`V14_B2_S1`）：`classical=2` —— 那是 **3 条已建 detail 的样本**（DISCOVERY=PARTIAL，57 个节目仅 3 个有 detail+session fixture 建成 Event），不是 szyyt。
  - **Wu**：深圳停靠 `venue=None` → `NEEDS_CHECK`（不可 VERIFIED），属「巡演源缺字段」，亦与 szyyt 无关。
  - **Xinghai 的 21886 流行钢琴 → MIXED**：正确「非 CLASSICAL」判定（精度优先），非 0 异常。

**结论：本仓库中 szyyt 的 CLASSICAL 是 27/32，VERIFIED 可达，与我的推荐一致，无差异。**

### C.2 逐项核对选源标准

| 标准 | szyyt（深圳音乐厅）证据 |
|---|---|
| 稳定 | 官方场馆 SSR；2026-09-22 live 一次 32 场 0 异常；爬取仅 1 次 fetch 需稳定 |
| 字段相对完整 | `event_date`/`start_time`/`venue`/`venue_hall`/`performers`/`conductor`/`soloists`/`program`/`ticket_price`/`source_url` 全有；`ticket_status` 源暴露时为 UNKNOWN/SOLD_OUT（诚实） |
| VERIFIED 可达 | 是（fixture 测试直证 VERIFIED CLASSICAL；validate 必填 6 项齐全） |
| CLASSICAL 分类 | 27/32；`classify` 委托，fixtures 见曲名/艺术家（李斯特/舒伯特/肖邦/巴赫） |
| program/artist/venue/start_time 完整 | **均完整**（fixtures `show_*.html` 实读：演出/主办/时间/地点/票价/演出曲目全在） |
| 最近一次 smoke 真实数据 | 2026-09-22：32/27/2/0 |
| 测试覆盖 | `tests/test_szyyt_adapter.py`（16+ 用例，offline fixture 注入 + 真实 detail 断言）；V1.4 专项子集全过 |
| 维护成本 | 低（单一 SSR 页结构稳定；`crawl()` 统一入口已存在） |

### C.3 关键加分项：szyyt 已有统一可注入 `crawl()`

`sources/szyyt.py:366` `crawl(home_html=None, fetcher=fetch, today=None) -> List[Event]` —— 与运行层 shim 的对接几乎是**零成本**：
- 生产：`crawl()` 用真实网络 fetch；
- 离线测试：注入 `home_html` + `fetcher` 即复用 fixture，**测试无需联网**；
- 运行层只需「调 `crawl()` → 逐个 `audit.append_event` → 写 DB」。

这使 szyyt 成为验证「真实推荐链路」（fetch → 构建 → 落库 → 可查询 VERIFIED CLASSICAL）最干净的端点。

### C.4 其它候选对比（为何不作首选）

| 候选 | 优势 | 劣势（为何不作首选） |
|---|---|---|
| `ncpa`（北京） | 87 VERIFIED | 需 wticket opt-in 才补票务；无统一 `crawl->List[Event]` 简洁入口（日历→session 解析耦合） |
| `beijing_music_hall` | CR real 价 | `source_url` 空、仅 3 房价 BAR 不足；无统一 crawl |
| `szso`（深圳交响） | 量大 CLASSICAL=51 | **ticket_status 恒 UNKNOWN、无票价、PROGRAM 62/64**——验证「完整可推荐」不如 szyyt 干净 |
| `gso`/`szbo`/`szdjy` | 官方、有 crawl | 深圳之外有 GSO 星海单馆固定；SZBO 需 throttle；均不如 szyyt 的「字段全 + 统一 crawl + 高 VERIFIED」组合 |
| `xinghai` | 官方票务 | DISCOVERY=PARTIAL 是既有限制（57 节目仅少数有 detail+session 可建） |

**最终选择：`szyyt`。** 理由：稳定官方 SSR、字段相对最全且 VERIFIED 可达、CLASSICAL 27/32、已有统一可注入 `crawl()` 使 shim 与离线测试成本最低、维护低。**它满足「不是数据量最大、而是最干净地打通真实推荐链路」。**

---

## 3. 最小实现范围复核

### 3.1 现成可直接复用（避免重复建模块）

| 能力 | 现成模块（冻结/既有，不改） |
|---|---|
| 事件构建 | `build_event`（`pipeline/build_event.py`）已把 classify/make_event_id/validate 串好 |
| 归一化/分类/校验/推荐 | `normalize.py` / `classify.py` / `validate.py` / `recommend.py`（`is_recommendable` 直接复用） |
| 身份 | `dedup.make_event_id`（F/P）+ `identity.py`（P→F 提升 + 冲突守卫） |
| 跨源去重判定 | `dedup_resolution.resolve`（EXACT_MATCH/PROBABLE_DUPLICATE/UNIQUE）+ `candidate_index` |
| 变更/生命周期/过期 | `event_transition.transitions`（cancel/postpone/absent）+ `lifecycle` + `freshness` |
| 运行观察持久化 | **`audit_log`（现成 NDJSON run 观察日志 + 重放）**——直接当观察与运行记录底层，不必另造 |
| 审核持久化 | `review_log`（ACCEPT/REJECT/DEFER ledger，原子写）——关联审核态 |
| 确定性导出 | `candidate_export` / `export_candidates` |

### 3.2 确认：仍只需新增四类

| 文件 | 职责 | 是否真新 |
|---|---|---|
| `runtime/sqlite_store.py` | 3 表 + 幂等 upsert + 事务 | **是**（唯一真新持久化） |
| `runtime/crawl_runtime.py` | 编排：audit 写 + DB 写 + run 记录 + 频率门控 + 安全中断 | **是**（但复用 audit_log 为主，薄） |
| `runtime/query.py`（或 `scripts/query_events.py`） | 只读查询入口 | **是**（薄 SELECT） |
| `runtime/adapters/<source>_shim.py` | 包住各源现有 `crawl()/build_*` → 产出 event 流 | **是**，但 szyyt 几乎零成本 |

**不新建**：不做第二套观察日志（复用 `audit_log`）、不做第二套身份/去重/生命周期（复用冻结模块）、不做第二套审核（复用 `review_log`）。**核实了没有重复造轮子的空间。**

### 3.3 必存 vs 可重建字段

**必存（SQLite）**：`events.event_id`(主键)、20 冻结字段精简列、`is_recommendable`(派生但落列加速)、`last_updated`；`observations` 的 `obs_id/run_id/seq/source/source_key/observed_at/event_id/snapshot_hash`；`crawl_runs` 的 `run_id/source/started/finished/status/counts/error_summary`。

**可从现有日志/Event 重建（不必另存）**：`music_scope`/`data_status`/`ticket_status`/`event_status`（audit `event_json` 已有）、身份（可复算）、`program`/`performers` 等（audit 已有）、跨源候选（`candidate_index` 从 audit 重算）。**唯一需要「运行层额外存」的是原始页面/RawCandidate（可选，进 `runtime/raw/`，见 §A.3）。**

---

## 4. 数据库表结构草案（逻辑级，待实现时细化）

```sql
-- events: 规范化后事件（一个真实事件一行；跨源合并到这行）
CREATE TABLE events (
  event_id        TEXT PRIMARY KEY,      -- F 或 P（dedup.make_event_id）
  event_name      TEXT,
  music_scope     TEXT,                  -- CLASSICAL/MIXED/NON_CLASSICAL/None
  is_recommendable INTEGER,              -- 派生: data_status=VERIFIED AND scope=CLASSICAL
  event_date      TEXT,                  -- YYYY-MM-DD (当地日历日)
  start_time      TEXT,                  -- HH:MM 或 待公布
  city            TEXT,
  venue           TEXT,
  venue_hall      TEXT,
  performers      TEXT,
  conductor       TEXT,
  soloists        TEXT,
  program         TEXT,
  ticket_price    TEXT,
  ticket_status   TEXT,
  event_status    TEXT,                  -- NORMAL/CANCELLED/POSTPONED/UNKNOWN
  data_status     TEXT,                  -- VERIFIED/NEEDS_CHECK/...
  last_updated    TEXT                   -- UTC ISO
);
CREATE INDEX idx_events_recommend ON events(is_recommendable, city, event_date);
CREATE INDEX idx_events_city_date ON events(city, event_date);
CREATE INDEX idx_events_venue ON events(venue);
-- 艺术家查询走 performers/conductor/soloists LIKE（不做全文）

-- observations: 每次来源观察（事件↔源 1:N 的证据）
CREATE TABLE observations (
  obs_id        TEXT PRIMARY KEY,        -- "<run_id>:<seq>"
  run_id        TEXT NOT NULL,
  seq           INTEGER,
  source        TEXT,
  source_key    TEXT,                    -- 可选，源侧 session 键
  event_id      TEXT NOT NULL,           -- 关联 events.event_id
  observed_at   TEXT,
  snapshot_hash TEXT,
  UNIQUE(run_id, seq)
);
CREATE INDEX idx_obs_event ON observations(event_id);

-- crawl_runs: 每次适配器运行记录
CREATE TABLE crawl_runs (
  run_id        TEXT PRIMARY KEY,
  source        TEXT,
  started_at    TEXT,
  finished_at   TEXT,
  status        TEXT,                    -- running/ok/partial/failed/aborted
  fetched_count INTEGER,
  error_count   INTEGER,
  errors_summary TEXT                    -- 短摘要，不入 Event
);
CREATE INDEX idx_crawl_source_start ON crawl_runs(source, started_at);
```

> `music_scope`/`data_status`/`ticket_status`/`event_status`/`program` 等全部来自 audit `event_json`，不重算、不二源。派生列 `is_recommendable` 可由冻结 `recommend.is_recommendable` 重算，落列仅为查询加速（可重算，非数据事实）。观察行 `snapshot_hash` 与 audit 一致，用于对齐/校验。

---

## 5. 异常处理与恢复方案汇总

| 异常 | 行为 |
|---|---|
| 网络/源异常 | 源内重试 1-2 次（沿用各 smoke 现有超时/重试）；仍失败 → 本源 run `failed`，`errors_summary` 记录，**其它源继续** |
| run 中断（进程被杀） | audit 留 incomplete run → 不入有效 events；调度另起新 run_id 重跑 |
| DB 事务失败 | 单 run 事务回滚；audit NDJSON 仍全 → 下次重放补 |
| DB 损坏 | 从 audit 全量重建（离线，只读库/临时库原子切换） |
| 重复执行/重复 observation | 幂等（obs_id/UNIQUE 冲突忽略） |
| 频率控制 | `crawl_runs` 查上次 `finished_at`，按源最小间隔门控（日历源每日/Discovery 源每周，对照 `SOURCE_TRUST_MATRIX`） |
| 未审核升级 VERIFIED | **禁止**；`data_status` 原样落库，只有冻结 `validate` 判定 VERIFIED 才为真，运行层不加任何强制升级 |

**恢复的权威树**：audit NDJSON（审计真相，只增不改）→ SQLite（派生，可重建）→ 只读查询（永不写库）。RD 失败仅需重建 SQLite。

---

## 6. 测试与验收标准（第一版，单源 szyyt 端到端）

针对 `runtime/sqlite_store.py` + `runtime/crawl_runtime.py` + `runtime/query.py` + `runtime/adapters/szyyt_shim.py` 新增测试（不与既有测试冲突，新增到 `tests/`）：

| 测试 | 验收 |
|---|---|
| sqlite_store 建表/幂等/事务 | 重复写入不产生重复事件行；单 run 事务原子 |
| crawl_runtime + szyyt shim（注入 fixture fetch，**离线无网**） | 产出事件 == fixture 预期；audit NDJSON 与 DB 行数一致；VERIFIED/NEEDS_CHECK/CLASSICAL 与 `recommend.is_recommendable` 一致 |
| 中断恢复 | incomplete run 不入有效 events；重跑新 run 幂等 |
| DB 重建 | 从 audit 重放重建后 events/observations 与源一致 |
| query | 按城市/日期/场馆/艺术家/仅推荐 五类查询正确；不完整事件被谨慎降级（不混入推荐） |
| 冻结边界 | `git` 无；对照 7 个 Frozen Core SHA-256 不变（复用既有清单）；既有 1147 测试全过不受影响 |

---

## 7. 冻结边界（明确不触碰）

- **不改**：`models/event.py`（Event V1.1）、`pipeline/dedup.py`/`identity.py`/`event_diff.py`/`event_lifecycle.py`/`quality_flags.py`/`validate.py`（7 个 Frozen Core）、`normalize/classify/session_split/lifecycle`、任何 `sources/*.py` 适配器、任何既有 `tests/`、任何既有脚本。
- **不改** `audit_log.py`（虽然它是运行层底层，但它是已冻结文件，只读复用它；若日后需扩展也须作为新版本另走冻结流程——本轮明确**不改**）。
- 全部新增：`runtime/*`、`scripts/query_events.py`（若走脚本形态）、新增 `tests/test_runtime_*.py`、可选 `runtime/raw/`。
- 新增文件**不进入任何冻结哈希清单**；既有测试基线（1147 passed / 1 skip）必须保持不变。

---

## 8. 尚需负责人裁定的问题

1. **原始输入是否需持久化**：接受「只存 audit 的 event_json、放弃 RawCandidate 重放」？还是要运行层额外存 RawCandidate/原始页（进 `runtime/raw/`，不进冻结）？
2. **SQLite 与 audit 双写**：同意「NDJSON 权威 + SQLite 可重建视图」并存？（推荐是）
3. **derived 列落库**：`is_recommendable`/`lifecycle_state`/`freshness` 是否允许落列加速查询（可重算），还是全查时现算？
4. **来源消失处理**：`ABSENT_FROM_FEED` 后事件在「零活跃观察+过期」时：保留待刷新 / 标历史 / 软隐藏？
5. **第一版范围确认**：仅 `szyyt` 单源端到端，还是首版就把 `crawl()` 已有的 szdjy/szso/gso/szbo/xinghai 一并接上（给负责人选，避免过度扩张）？
6. **调度形态**：第一版是手动 CLI（每次逐源跑），还是加 OS 级轻量定时（cron/任务计划）？不引入外部调度器。

---

## 9. 最终小结

- **audit_log 可重建 DB，但只到「构建后 Event」粒度，不含 RawCandidate**；这不阻塞运行态库（events/observations 语义已满足），原始回放为可选补充，且不改 audit_log。
- **一致性以 audit 为权威、SQLite 可重建**；7 类崩溃场景均有明确恢复路径，幂等 + 单 run 事务 + 重放重建覆盖全部。
- **首个端到端来源 = `szyyt`**，历史 32/27/2/0 与「CLASSICAL=0」提示不符（提示应为 Xinghai 的 detail-sample 低数或 Wu 缺字段所致）；szyyt 字段全、VERIFIED 可达、有统一 `crawl()`，最干净。
- **最小实现 = 4 类新文件**，其余能力全部复用现成冻结模块，尤其是现成的 `audit_log` 观察持久化与 `recommend`/`dedup`/`identity`/`event_transition`。

**就绪结论：架构方向可实施。** 待负责人对 §8 六项选项裁定后，再进入第一版（单源 szyyt）实施；实施将严格限定在新增文件范围、保持冻结基线不变。

---

*本轮为只读实施前复核，未实施、未改任何代码/数据/冻结基线。等待负责人审阅与选项裁定。*
