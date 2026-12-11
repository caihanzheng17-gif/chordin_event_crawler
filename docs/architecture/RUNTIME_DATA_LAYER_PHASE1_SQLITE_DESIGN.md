# Runtime Data Layer V1 — Phase 1: SQLite 存储层 + audit_log NDJSON 全量重建设计

- **状态**: READY_FOR_FINAL_TARGETED_ACCEPTANCE（已落实 R-1…R-5、负责人决策 D-1…D-6，及 N1…N4 勘误与 E-1/E-2 最终边界修正）
- **日期**: 2026-11-05（本版为修订版，见 §1.4 修订记录）
- **范围**: 仅设计，不实施。本阶段不创建数据库、不修改任何既有文件、不新增适配器/编排/查询/源码行。
- **前序文档**:
  - `EVENT_SOURCE_COVERAGE_BASELINE_2026-11-05.md`（覆盖基线与单一投资结论）
  - `RUNTIME_DATA_LAYER_ARCHITECTURE_PROPOSAL.md`（总体架构、4 逻辑对象→3 表、存储选型对比）
  - `RUNTIME_DATA_LAYER_IMPLEMENTATION_READINESS_REVIEW.md`（audit 可重建性、NDJSON/SQLite 一致性、szyyt E2E 首源复核）
  - `RUNTIME_DATA_LAYER_PHASE1_ACCEPTANCE_REVIEW.md`（独立验收审查：PASS_WITH_CONCERNS，产出 R-1…R-5）

---

## 0. 设计目标与已定案（本阶段不再重议）

| 维度 | 已定案 |
|---|---|
| 存储引擎 | **SQLite**（stdlib `sqlite3`，零新依赖，保持 "only requests+pytest" 闭环） |
| 权威源（**D-2**） | 既有 **audit_log NDJSON** 为审计真相源（权威观测证据），不可变；SQLite 仅为**可重建的查询投影** |
| 全量重建 | NDJSON → SQLite 确定性全量重建（rebuild），可离线、可重复、可在空库上幂等产出同一内容 |
| 原始输入归档 | V1 不强制（RawCandidate / raw_page_content 不入库） |
| Event Schema | 保持 **V1.1 冻结 20 字段**，一字不改；DB 只存冻结 Event.payload + 必要查询字段（**D-3**） |
| 派生字段（**D-3**） | 仅必要的查询字段（is_recommendable）由已有 `recommend.is_recommendable` 在**重建时**派生；**不复制或重写既有业务逻辑** |
| 源消失语义（**D-4**） | 来源消失**不触发自动删除或取消**；保留历史观测（MISSING ≠ CANCELLED，沿用 event_transition 既有规则）；重复重建亦不降级 |
| Phase 1 范围（**D-5**） | 仅 SQLite 存储层 + audit_log 全量重建；不含 crawl_runtime / query 接口 / 源码 shim / 调度器 |
| 首个 E2E 源 | **szyyt**（深圳音乐厅）（本阶段**不接入**，仅作为后续 E2E 目标） |
| 调度（**D-6**） | 手动 CLI（Phase 1 无守护/定时） |
| `rebuilt_at`（**D-1**） | 保留为**重建运行元数据**，**不参与**业务内容确定性比较；业务一致性以除 `rebuilt_at` 外的规范化表内容比较；**不要求 SQLite 文件逐字节一致** |
| run 资格（**R-2**） | `audit_status`（NDJSON replay 结构性状态）与 `query_eligible`（该 run 观测是否允许进入有效查询投影）**分离**；存在损坏行 / 不完整 / 缺 header 的 run **不得**进入有效查询投影 |
| 冻结边界 | 7 个 Frozen Core / Event V1.1 / 既有所有生产/测试文件**零改动**；`audit_log.py` / `replay()` 语义**不改** |

> 本份文档的每个 "已验证" 论断均附 `file:line` 或测试名，引用自 `pipeline/audit_log.py`、`models/event.py`、`tests/test_v16_audit_log.py`。

---

## 1. 现有代码证据（A 部分：audit_log 结构核验）

### 1.1 记录形态（逐行，来自 `pipeline/audit_log.py`）

audit_log 是**每次运行一个独占创建、追加式、NDJSON 单文件**（`audit_log.py:199-227` `start()`）。文件名 `"{prefix}-{run_id}.ndjson"`，`run_id = uuid4().hex`（`audit_log.py:205-206`）。三种行型（`replay()` 校验白名单 `audit_log.py:238-239`）：

**run_header**（运行首行，网络 I/O 之前已 fsync 落盘，`audit_log.py:212-223`）：
```json
{"type":"run_header","schema_version":1,"run_id":"<32hex>","source":"szyyt",
 "run_started_at":"2026-11-05T...","app_version":"<smoke>@<version>","status":"STARTED"}
```

**event**（每观测一条，`audit_log.py:136-154` `append_event()`）：
```json
{"type":"event","schema_version":1,"run_id":"<32hex>","seq":0,"obs_id":"<run_id>:0",
 "source":<event_json.source>,"source_url":<event_json.source_url>,
 "observed_at":"2026-10-15T10:01:00+08:00",
 "event_json":{ <Event.to_dict() 全 20 字段> },
 "snapshot_hash":"sha256-<64hex>",
 "source_key":<可选, "<ticket_id>:<session_id>">}   // source_key 仅在提供时出现
```

**run_meta**（运行尾行，`audit_log.py:172-181` `finish()`）：
```json
{"type":"run_meta","schema_version":1,"run_id":"<32hex>","source":"szyyt",
 "run_finished_at":"2026-11-05T...","outcome":"ok_with_output",
 "events_emitted":<int>,"page_errors":<int>}
```

### 1.2 已（代码/测试）证明的不变量 —— 这些是重建的契约，逐条为真

| # | 不变量 | 证据 |
|---|---|---|
| I1 | `obs_id = "<run_id>:<seq>"` 且 seq 从 0 递增，在同一 run 内唯一；重复事件**不合并**，各占一行 | 测试 `test_duplicate_events_are_kept_as_distinct_rows`；`audit_log.py:141` |
| I2 | `snapshot_hash = sha256(event_json)`，**只覆盖 payload**；观测元数据（obs_id/seq/run_id/source/source_url/observed_at/source_key）永远不算入 | `audit_log.py:101-104, 13-16`；测试 `test_source_key_does_not_affect_snapshot_hash` |
| I3 | `event_json` 即 `Event.to_dict()`，含**全部 20 冻结字段**（含 `id`，内建 Event 时 `id=None`）；`to_dict` 用的是 `asdict` 全量 | `models/event.py:72-73`；`audit_log.py:133` |
| I4 | 没有 run_meta 的行 run → `replay()` 状态为 `incomplete`；有 run_meta → `complete`；无 header → `missing_header` | `audit_log.py:259` |
| I5 | 损坏行（非 JSON / 错型 / 事件 run_id 不匹配）被**跳过计数**而非中止，`corrupted_lines` 累计 | `audit_log.py:231-255`；测试 `test_replay_skips_corrupt_rows_and_keeps_order` |
| I6 | `replay()` 按 `seq` 排序而非文件物理行序 | `audit_log.py:256`；测试 `test_replay_sorts_by_sequence_not_file_order` |
| I7 | 每行 append 后 `os.fsync`；header / finish 也各自 fsync；`finish` 后才 close | `audit_log.py:157,183-184,223` |
| I8 | `O_EXCL` 独占建文件，**绝不覆盖/续写**既有 run | `audit_log.py:207-210`；测试 `test_existing_run_path_is_never_overwritten` |
| I9 | event 写失败 → `audit_errors+=1` 且**不重用 obs_id**（seq 仍自增）；meta 写失败 → 该 run 为 incomplete | `audit_log.py:159-161`；测试 `test_event_write_failure_does_not_reuse_observation_id` / `test_meta_write_failure_leaves_derived_incomplete` |
| I10 | `source_key` 是行级可选字段，**永不入内** event_json；缺失时整条字段剔除（非 null） | `audit_log.py:148-154`；测试 `test_append_event_without_source_key_omits_field` |
| I11 | audit_log 模块**不 import** dedup/关联层，纯记录已建好 Event | `audit_log.py:9-11`；测试 `test_audit_module_does_not_import_dedup_or_association_layers` |
| I12 | 同名 source_url 多场次 → 多条独立行（obs_id 与 source_key 均不同） | 测试 `test_same_source_url_multi_session_independent_rows`、`test_wu_same_url_multi_event_rows_not_collapsed` |
| I13 | 一个 `source` 前缀对应同一次 source 的多个 run 文件（每次新建，uuid 不同） | `audit_log.py:205-206`；测试 `test_source_derived_filename_prefix_szdjy_and_szbo` |

### 1.3 关键结构结论（供 B/C 段设计依据）

1. **audit_log 存的是"已建好、已校验的 Event 快照"**（`event_json`），不是 RawCandidate、不是原始 HTML。对 `events` / `observations` 两张表而言输入**完整**；对"原始输入 pipeline 重放"而言 **不完整**（无法重跑发现/解析）——但 Phase 1 明确不做 raw 重放，仅做**query 视图重建**，因此**不缺字段**。`observed_at`（行级）与 `source_url`（行级镜像）提供观测维度；`event_json` 提供事件维度。
2. **`id` 字段**：Event 内建时 `id=None`；SQLite 的 `events` 以 `event_id` 作主键（**不设自增 id**，见 D-5/§2.2），SQLite 主键**不是** Event 的 `id`，必须避免与 `event_json["id"]` 混淆；`event_json["id"]` 仅为冻结 Event 载荷原样保留。
3. **没有实时编排层**：当前唯一真实 audit 写者是 `scripts/szbo_smoke.py`（`szbo_smoke.py:50-143`，start→append_event(finish) 流程完整，且可绑 per-session `source_key`）。Phase 1 不新增编排，但重建 CLI 需能**枚举 audit 目录内所有 `<prefix>-<run_id>.ndjson`** 并独立 replay。
4. **`SOURCE = "szdjy"` 是模块级常量**（`audit_log.py:30`），仅作模块默认标签；`start(source=...)` 是显式入参，实际 smoke 都传真源名。重建不得依赖该模块常量推源名，必须用**行内 `source` 字段**（run_header/event/run_meta 各自带 `source`）。
5. 测试基线 **1147 passed / 1 skipped**（环境性 symlink skip），Frozen Core 7/7 SHA256 已 pin 于 `test_v16_audit_log.py:1127-1151` —— 任何既有文件改动都会在此炸出，故本设计以"不改既有文件"为硬约束。

### 1.4 修订记录（本版相对验收前版）

| 修订 | 来源 | 关键变更 |
|---|---|---|
| R-1 | 独立验收报告 | **run_id 不从此文件名解析**；改为取 `audit_log.replay()` 返回的 `run_id`（权威行内值），文件名仅记 `ndjson_path` |
| R-2 | 独立验收报告 A2/A3/B | 新增 `audit_status`（replay 结构性）与 `query_eligible`（有效查询投影资格）分离，见表 §2.2 + §3.3 |
| R-3 | 独立验收报告 C2 | 收敛/排序键统一为 `(observed_at, run_id, seq)` 三元总序 |
| R-4 | 独立验收报告 C3/F/E | 测试矩阵补故障注入 / 子进程强制终止 / Windows 实际替换验证分级 |
| R-5 | 独立验收报告 D | 显式声明 `events_emitted`（构建数）≠ 实记数，append hole 为已知限制，`COUNT(observations)==events_emitted` 仅警告不作硬不变量 |
| D-1…D-6 | 负责人 | 全部锁定进 §0 定案表；原 §10 决策项中已定项移除"待定"措辞 |
| N1 | 最终验收勘误 | 修复 `crawl_runs` 重复 PRIMARY KEY（删除尾部 `PRIMARY KEY (run_id)`，仅保留行内 `run_id TEXT PRIMARY KEY`）；补 DDL 逐字可执行验证 T2b |
| N2 | 最终验收勘误 | 统一 `observations.event_json` 与 `audit_log._snapshot_hash` 的序列化参数（补 `separators=(",",":")`）；新增 §3.6 序列化一致 + T5 复核逻辑 |
| N3 | 最终验收勘误 | `event_id IS NULL` 观察不入 `events` 收敛、不塌缩、不造身份、不拼 source_url；观测仍留 observations；新增 T9a |
| N4 | 最终验收勘误 | `crawl_runs.source` 改为可空，missing_header 且无 meta 时 `source=NULL`（不伪造/不从文件名推测），观测不丢；新增 T8b |
| E-1/E-2 | N4 最终边界修正（针对性验收） | **`run_id=None` 的文件不持久化**：不建 crawl_runs 行 / observations / events 投影，不生成临时 run_id，不从文件名推断，不改 `replay()`；原 NDJSON 保留为唯一权威审计证据；记录 warning/skipped-file 诊断；单个异常文件不致整体重建失败。**与"能解析 run_id 但 audit_status 不合格"明确分开**。T8b 改写为验证 run_id=None 时跳过持久化（删除不可满足的"事件行仍入 observations"断言）；§3.3 第 8 条 / §8.10 / §3.4 / §3.1 同步 |
| C1 | SQLite NULL 约束确认（Qwen `:memory:` 实验） | `crawl_runs.run_id` 由 `TEXT PRIMARY KEY` 改为 **`TEXT PRIMARY KEY NOT NULL`**——普通 ROWID 表中 `TEXT PRIMARY KEY` 不隐含拒绝 NULL，须显式 `NOT NULL`。修正依赖"主键自动拒绝 NULL"的表述（§3.3 第 8 条现明确分层：应用层 `run_id=None` 守卫负责跳过异常文件，SQLite `NOT NULL` 拒绝意外 NULL 写入，不增加校验层）。T2b 增 NULL 插入抛 `sqlite3.IntegrityError` 且无 NULL 记录验证。E-1 甲/乙类与 T8b 语义不变 |

---

## 2. 最小 SQLite 结构（B 部分）

### 2.1 设计原则

- **3 张表**（对齐架构提案的 4 逻辑对象 → 3 表，`ARCHITECTURE_PROPOSAL`）：`crawl_runs`、`observations`、`events`。review 状态（candidate/review_log）**不在 Phase 1** 范围内——那是下游手工/候选流转层，不是 audit 重建的产物。
- **事件表 = 投影**，非复制：`observations` 存观测事实（来自 event 行），`events` 存去重后的事件投影（对同一 `event_id` 的最新观测取最新 `observed_at`）。但因 Phase 1 **无编排/无 dedup 链调用**，`events` 的最小形态是"**按 `event_id` 收敛的最新观测快照**"，跨源合并（EXACT_MATCH/PROBABLE_DUPLICATE/BRIDGE）**不进入 Phase 1** 写入逻辑（属架构提案的后续阶段；本阶段只做确定性映射）。
- **event_json 整块保留**：为保忠实、避免丢字段，`observations` 保留 `event_json` 的 JSON 文本（`snapshot_hash` 校验对象），同时按需抽出查询列。`events` 只存收敛后的列 + 全文 event_json。
- **派生列来自既有函数**（zero 新逻辑）：
  - `is_recommendable` ← `recommend.is_recommendable(event)`（VERIFIED ∧ CLASSICAL）
  - `music_scope` / `data_status` / `event_status` / `ticket_status` 直接取自 event_json（冻结字段）
  - `city` / `event_date` 直接投影（索引列）

### 2.2 建议表结构（DDL 草稿，Phase 1 仅设计）

```sql
PRAGMA foreign_keys = ON;

-- 每次独立 audit run（一个 <prefix>-<run_id>.ndjson）
-- R-2：audit_status 与 query_eligible 分离（见 §3.3）
CREATE TABLE IF NOT EXISTS crawl_runs (
    run_id          TEXT PRIMARY KEY NOT NULL, -- 权威 = replay().run_id（R-1，不从文件名解析）；唯一主键声明（N1）；显式 NOT NULL（C1：普通 TEXT PRIMARY KEY 不能隐含拒绝 NULL）
    source          TEXT,                   -- 行内 source 字段；NULL = 无法从审计记录确认来源（N4，不伪造/不从文件名推测）
    ndjson_path     TEXT NOT NULL,          -- 原 NDJSON 文件名（仅文件定位，不用于解析 run_id）
    run_started_at  TEXT,                   -- run_header.run_started_at
    run_finished_at TEXT,                   -- run_meta.run_finished_at
    outcome         TEXT,                   -- run_meta.outcome（4 值之一）
    events_emitted  INTEGER,                -- run_meta.events_emitted（构建数，非实记数，见 R-5）
    page_errors     INTEGER,
    audit_status    TEXT NOT NULL,          -- replay().status: complete / incomplete / missing_header
    query_eligible  INTEGER NOT NULL,       -- R-2: 0/1，见 §3.3 规则表
    header_json     TEXT,                   -- 原 run_header 行（整块保真）
    meta_json       TEXT,                   -- 原 run_meta 行（可为 NULL）
    corrupted_lines INTEGER,                -- 对应 replay().corrupted_lines
    rebuilt_at      TEXT NOT NULL,          -- 重建运行元数据（D-1：不参与业务内容比较）
    -- 注意：主键仅声明一次（N1），即上方行内 run_id TEXT PRIMARY KEY NOT NULL；无重复 PRIMARY KEY 子句；run_id 显式 NOT NULL（C1）
);

-- 事件观测（每 event 行一条，不合并，obs_id 直达）
CREATE TABLE IF NOT EXISTS observations (
    obs_id        TEXT PRIMARY KEY,         -- "<run_id>:<seq>"
    run_id        TEXT NOT NULL REFERENCES crawl_runs(run_id),
    seq           INTEGER NOT NULL,
    observed_at   TEXT,
    source        TEXT,
    source_url    TEXT,
    source_key    TEXT,                     -- 缺省 NULL
    event_json    TEXT NOT NULL,            -- 整块冻结 20 字段（校验对象）
    snapshot_hash TEXT NOT NULL,            -- 与 NDJSON 行逐字一致，重建时复核
    event_id      TEXT,                     -- 查序列：event_json.event_id
    event_name    TEXT,                     -- 查序列
    city          TEXT,                     -- 查序列
    venue         TEXT,                     -- 查序列
    event_date    TEXT,                     -- 查序列
    start_time    TEXT,                     -- 查序列
    music_scope   TEXT,                     -- 查序列
    data_status   TEXT,                     -- 查序列
    event_status  TEXT,                     -- 查序列
    ticket_status TEXT,                     -- 查序列
    is_recommendable INTEGER NOT NULL,      -- 派生列（D-3：recommend.is_recommendable）：0/1
    UNIQUE (run_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_obs_event_id   ON observations(event_id);
CREATE INDEX IF NOT EXISTS idx_obs_city_date  ON observations(city, event_date);
CREATE INDEX IF NOT EXISTS idx_obs_scope      ON observations(music_scope, data_status);

-- 事件查询投影：仅对【query_eligible=1 的 run】的观测，按 event_id 收敛最新态
--（Phase 1：仅按 event_id 收敛，不跨源合并；恒不改动历史观测，D-4）
CREATE TABLE IF NOT EXISTS events (
    event_id      TEXT PRIMARY KEY,         -- 收敛键（F 或 P id）
    latest_obs_id TEXT NOT NULL REFERENCES observations(obs_id),
    event_json    TEXT NOT NULL,            -- 最新观测整块
    event_name    TEXT, city TEXT, venue TEXT,
    event_date    TEXT, start_time TEXT,
    music_scope   TEXT, data_status TEXT,
    event_status  TEXT, ticket_status TEXT,
    is_recommendable INTEGER NOT NULL,
    last_updated  TEXT
);
CREATE INDEX IF NOT EXISTS idx_ev_recommend ON events(city, event_date, is_recommendable);
```

> 注：草稿以本节为准；`observations`/`events` 的列清单以 §2.2 与 §2.3 为准，验收 T 系列会强制（T3/T5/T10）。`idx_obs_city_date(city, event_date)`、`idx_ev_recommend(city, event_date, is_recommendable)` 为规范索引。
>
> **N1**：`crawl_runs` 主键**仅声明一次**（行内 `run_id TEXT PRIMARY KEY NOT NULL`），无重复 `PRIMARY KEY` 子句；DDL 可按 SQLite 语法逐字执行（T2b 验证）。
> **C1**：`crawl_runs.run_id` 在 `TEXT PRIMARY KEY` 之上**显式加 `NOT NULL`**——普通 ROWID 表中 `TEXT PRIMARY KEY` 不能保证拒绝 NULL（Qwen `:memory:` 实验确认），须显式声明 `NOT NULL` 才能在 SQLite 层拒绝意外的 NULL 写入。应用层 `run_id=None` 守卫（E-1）负责跳过异常 NDJSON 文件；SQLite `NOT NULL` 负责拒绝意外的 NULL 写入；**二者分工，不新增校验层或防御机制**（T2b 验证 NULL 插入抛 `sqlite3.IntegrityError`）。
> **N4（含 E-1/E-2）**：`crawl_runs.source` 为**可空**列（`TEXT` 无 NOT NULL）；NULL=无法从审计记录确认来源（header/meta 存在但无 source），不伪造、不从文件名推测（T8a 乙类验证）。**`run_id=None` 的文件（missing_header 且无 meta）整体跳过持久化**——应用层 `run_id=None` 守卫跳过该类文件，不为其建任何行、不伪造 run_id；`run_id` 列已显式 `NOT NULL`（C1），从 SQLite 层拒绝意外的 NULL 写入（E-1，T8b 验证）。

### 2.3 字段来源矩阵（哪些来自 event_json 投影，哪些来自 event 行元数据）

| columns | 来源 |
|---|---|
| `obs_id / seq / run_id / observed_at / source / source_url / source_key / snapshot_hash` | NDJSON **event 行**（观测元数据，I2 不算入 hash） |
| `event_json`（整块 20 字段） | `event.to_dict()`（I3），NDJSON 逐字内容 |
| `event_id…ticket_status`（查序列） | `event_json` 内冻结字段直接投影 |
| `is_recommendable` | **派生**：`recommend.is_recommendable`（D-3 复用既有函数，不复制规则） |
| `crawl_runs.audit_status` | `replay().status`（I4） |
| `crawl_runs.query_eligible` | **派生布尔**：按 §3.3 规则由 `audit_status` + `corrupted_lines` 计算（R-2） |
| `crawl_runs.corrupted_lines` | `replay().corrupted_lines`（I5） |
| `crawl_runs.rebuilt_at` | 重建运行时刻（D-1：元数据，不参与业务内容比较） |
| `crawl_runs.source` | `replay().header/meta` 的行内 source；**可为 NULL**（header/meta 存在但均无 source 字段，N4；不伪造/不从文件名推测）。**注**：`run_id=None` 的文件整体跳过，不产生 crawl_runs 行（E-1） |
| `events.*` | 仅对 `query_eligible=1` 的 run 且 `event_id IS NOT NULL` 的观察，同 `event_id` 以 `(observed_at, run_id, seq)` 收敛最新态（R-3，N3） |

---

## 3. NDJSON → SQLite 确定性全量重建（C 部分）

### 3.1 重建流程（纯函数式，输入=audit 目录；输出=SQLite 文件）

```
rebuild(audit_dir, out_db_path):
  0. 若 out_db_path.tmp 残留则先删除（R-4 清理，避免撞已存在 temp）
  1. 枚举 audit_dir/*.ndjson（仅 `.ndjson` 后缀，避免误读其他产物）；按 (source?, run_id) 字典序排序
  2. 对每个文件 f：
       r = audit_log.replay(f)                 # 复用冻结函数，逐字节解析；run_id 取 r.run_id（R-1）
       audit_status = r.status                 # complete / incomplete / missing_header（I4）
       if r.run_id is None:                    # E-1：无法解析 run_id（missing_header 且无 meta，audit_log.py:252）
           # replay().event_rows=[] —— 真实事件行 run_id≠None → 全部计 corrupted（audit_log.py:253-255）
           record warning / skipped-file(f, reason="run_id=None ...")   # 诊断信息，不中断重建
           continue                            # 不建 crawl_runs / observations / events；不伪造、不从文件名推断（E-1 5-6）
       query_eligible = (audit_status == "complete" AND r.corrupted_lines == 0)  # R-2
       run_source = ((r.header or {}).get("source") or (r.meta or {}).get("source"))  # 可为 None（N4）
       insert crawl_runs(run_id=r.run_id,      # ← 权威值，来自 replay()，不解析文件名（R-1）
                          source=run_source,   # NULL=来源无法确认（N4）；列已改可空，不伪造、不从文件名推测
                          ndjson_path=f.name,  # 仅文件定位，不参与 run_id 推导
                          run_started_at=r.header.run_started_at if r.header else None,
                          run_finished_at=r.meta.run_finished_at if r.meta else None,
                          outcome=r.meta.outcome if r.meta else None,
                          events_emitted=r.meta.events_emitted if r.meta else None,
                          page_errors=r.meta.page_errors if r.meta else None,
                          audit_status=audit_status, query_eligible=query_eligible,
                          header_json=json(r.header), meta_json=json(r.meta),
                          corrupted_lines=r.corrupted_lines, rebuilt_at=now)   # now→rebuilt_at（D-1 元数据）
       for (row, event_json) in zip(r.event_rows, r.events):
           # row = 完整 event 行；event_json = replay().events[]（= Event.to_dict()，20 字段）
           # — 历史观测【无条件保留】，无论 query_eligible / event_id 是否为空（第 4 条 R-2、N3）
           insert observations(obs_id=row["obs_id"], run_id=row["run_id"],
                               seq=row["seq"], observed_at=row.get("observed_at"),
                               source=row.get("source"), source_url=row.get("source_url"),
                               source_key=row.get("source_key"),   # None 当缺失
                               # N2：与 audit_log._snapshot_hash 同一序列化参数，保证字节一致可重算
                               event_json=json.dumps(
                                   event_json, ensure_ascii=False, sort_keys=True,
                                   separators=(",", ":")),
                               snapshot_hash=row["snapshot_hash"], ...查序列投影...,
                               is_recommendable=derive(Event(**event_json)))
  3. events 投影：
       # 只取 query_eligible=1 的 run 且 event_id 非空的观测（R-2 + N3）；
       # event_id IS NULL 的观测保留在 observations，不参与收敛、不新造身份（N3）
       SELECT event_id, latest by (observed_at, run_id, seq)  -- R-3 三元总序
         FROM observations o JOIN crawl_runs c ON o.run_id = c.run_id
        WHERE c.query_eligible = 1
          AND o.event_id IS NOT NULL
       upsert into events
  4. commit / temp+swap（见 §4）
```

> N2 注：`event_json` 的存储字符串与 `audit_log._snapshot_hash` 的序列化参数必须一致（见 §3.6）。N4 注：`run_source` 在 header/meta 均无 `source` 字段时取 None → `crawl_runs.source` 可空保存（见 §3.3 / §2.2）；**对 `run_id=None` 的文件整体跳过持久化（E-1），不会产生 NULL run_id 入库**。N3 注：`event_id IS NULL` 仅滤波（不进 events 收敛），观测仍留在 observations，不塌缩、不拼接身份（见 §3.3）。

### 3.2 确定性（同输入 → 同内容）的保证（R-3 / D-1）

- **run 处理顺序确定**：文件按 `(source, run_id)` 字典序；但**结果与处理顺序无关**（每 run 独立入库，`crawl_runs.run_id` 为 PK）。不依赖 OS 文件枚举顺序。
- **observation 顺序确定**：`observations.seq` 来自 `replay().event_rows`（I6 已按 seq 排序）；`obs_id` 全局唯一。
- **收敛规则确定（R-3 总序）**：`events` 的"最新观测"以 **`(observed_at, run_id, seq)` 三元字典序取最大** —— 这是跨 run 的全库总序：
  - `observed_at` 同为 ISO8601 字符串，字典序 = 时间序（同格式）；
  - **同一秒内多个 run**：`observed_at` 相等 → 由 `run_id`（uuid4hex 字符串）区分 → 仍相等（不可能跨 run）→ 由 `seq` 区分。
  - 结果：任意输入顺序 / SQLite 内部行序下，收敛结果一致（纯函数、可重算）。
- **无随机**：`rebuilt_at`（D-1）仅作重建运行元数据，**不参与**任何比对与主键，业务内容一致性在线性除该列外的规范化表内容上比较；**不要求 SQLite 文件逐字节一致**。
- **可重放**：对同一 audit 目录重建 N 次，三表除 `rebuilt_at` 外内容一致（验证时排除该列）。

### 3.3 run 资格规则表（R-2：audit_status 与 query_eligible 分离）

| replay 状态（audit_status） | corrupted_lines | query_eligible | 观测行是否入库 | 是否进入 events 投影 |
|---|---|---|---|---|
| complete | 0 | **true** | 是（全留） | **是** |
| complete | \>0 | **false** | 是（全留） | **否** |
| incomplete | 任意 | **false** | 是（全留） | **否** |
| missing_header | 任意（run_id 可解析，乙类） | **false** | 是（全留） | **否** |
| missing_header 且无 meta（**run_id=None，甲类**） | 全部事件计 corrupted | **false** | **否（整体跳过，E-1；无 event_rows 可入）** | **否** |

**规则说明**：
1. `audit_status="complete"` **只证明** header/meta 成对（`audit_log.py:259`）满足 replay 的 complete 判定，**不能等同于观测集完整**（损坏行可致观测缺失而 run 仍 complete）。
2. **存在损坏行（`corrupted_lines>0`）的 run 不得进入有效查询投影** —— 其 `events` 收敛被排除。
3. **incomplete / missing_header 的 run 不得进入有效查询投影**。
4. **不符合查询资格的观测证据仍无条件保留在 `observations`（历史完整）**；只是不参与 `events` 投影，避免把不完整 run 当有效事件。查询层/下游如需巡检这些 run，可通过 `crawl_runs.query_eligible=0` 定位。
5. **不修改 `audit_log.py` / `replay()` 语义** —— `query_eligible` 是重建层**派生**布尔，不新增对权威行的改写。
6. **`query_eligible=true` 的声明边界**：仅表示"通过当前可验证的资格规则（status + corrupted_lines）"；**不代表已证明 NDJSON 不存在 append hole 或其他不可检测的观测缺失**（见 R-5 / §8 限制）。
7. **N3：`event_id IS NULL` 的处理**：`Event.event_id` 为 Optional（`models/event.py:52`），个别 adapter 可产出 `event_id=None`。
   - 所有合法读取到的观测**仍无条件进入 `observations`**（历史保留不因缺 event_id 而丢失）；
   - `event_id IS NULL` 的观察**不进入 `events` 收敛**（§3.1 step 3 `AND o.event_id IS NOT NULL`）；
   - **不**为 NULL event_id 临时新造身份，**不**用 `source_url` 等字段拼接身份，**不**引入跨来源合并（N3 原则 3–5）；
   - 这类观测保留在 `observations`，等待后续阶段身份处理。
8. **E-1/E-2：`run_id` 缺失（missing_header 且无 meta）时的处置**（N4 最终边界修正）：
   - `replay()` 当 header 与 meta 均缺时返回 `status="missing_header"`（`audit_log.py:259`）且 `run_id=None`（`audit_log.py:252`）；因无 header/meta 承载 run_id，`valid_events` 判空、所有真实事件行（run_id≠None）**全部计 corrupted**，`event_rows=[]`、`events=[]`（`audit_log.py:253-255`）。
   - **`crawl_runs.run_id = TEXT PRIMARY KEY NOT NULL`（C1）**：普通 ROWID 表中 `TEXT PRIMARY KEY` **不能保证拒绝 NULL**，故 run_id 列**显式加 `NOT NULL`**，由 SQLite 层在意外 NULL 写入时抛错拒绝。注意区分两层责任：**应用层 `run_id=None` 守卫**（本点）负责在重建中对 `run_id=None` 的异常文件**整体跳过持久化**——不创建 crawl_runs 行；随之**不创建 observations / events 投影**（无 event_rows 可入，且 observations.run_id 外键也需指向存在的 crawl_runs 行）；**SQLite `NOT NULL`** 则作为第二道防线，拒绝任何意外绕过守卫的 NULL 写入（T2b 验证）。**不增加校验层或防御机制，二者分工即足够**。
   - **不伪造**：不生成 UUID 或其它临时 run_id（E-1 原则 5）；**不从文件名推断** run_id（E-1 原则 6，R-1 不变，文件名仅 `ndjson_path` 不作 run_id 值）。
   - **不修改 `replay()` / `audit_log.py`**（E-1 原则 7，§3.5 不变）。
   - **原 NDJSON 保留为唯一权威审计证据**（E-1 原则 8，D-2 不变）——被跳过只是"未投影进派生 SQLite"，绝不删除/改写原文件。
   - **重建过程记录明确的 warning / skipped-file 诊断**（E-1 原则 9），并**继续处理后续文件**，单个异常文件不使整体重建失败（E-1 原则 10）。
   - **明确区分两类**（E-1，不得混为一类）：
     - **甲类——无法解析 run_id（run_id=None，missing_header 且无 meta）**：整体跳过持久化（上述处理）；其事件行在 `replay()` 中本就被计 corrupted，**不进入 observations**。
     - **乙类——能解析 run_id 但 `audit_status` 不合格**（如 incomplete、或 missing_header 但有 meta 承载 run_id）：`run_id` 非空、`event_rows` 存在，观测**仍无条件进入 observations**，仅 `query_eligible=0` 不进 events 投影（§3.3 表）。乙类的观测证据**不因 run 级 source 缺失而丢弃**（见下条 9）。
   - 本类文件 `query_eligible=false`（missing_header）或被完全跳过，**不会以其事件污染有效查询**。
9. **N4：run 级 `source` 可为 NULL**（来源不明的合法可入库 run）：`run_source = (r.header or {}).get("source") or (r.meta or {}).get("source")` 在 header/meta 存在但均无 `source` 字段时取 None。保守原则：**不伪造 source、不从文件名推测 source**；`crawl_runs.source` **可空**（`TEXT` 无 NOT NULL），`NULL` 显式表示"无法从审计记录确认来源"（区别于已知来源）；`observations.source` 来自各 event 行的行内 source，不受 run 级 NULL 影响，故乙类 run 的观测与来源证据仍保留；该 run 不因 source=NULL 而丢失观测。

### 3.4 逐文件错误处理（不在 schema 层静默）

| NDJSON 情况 | audit_status | 重建行为（observations 按 §3.3 保留；run_id=None 甲类整体跳过，见 §3.3 第 8 条） |
|---|---|---|
| `replay()` 正常且无损坏行 | complete | query_eligible=1，入库 + 进 events |
| `replay()` 正常但有损坏行（I5） | complete | corrupted_lines 累计，观察入库，`query_eligible=0`（不进 events） |
| header 无 meta（I4） | incomplete | 事件行仍入库（观测事实有效），`query_eligible=0` |
| 无 header 但有 meta（run_id 可解析，乙类） | missing_header | 事件行仍入库（观测事实有效），`query_eligible=0` |
| 无 header 且无 meta（**run_id=None，甲类，E-1**） | missing_header | **整体跳过持久化**：不建 crawl_runs/observations/events；事件行在 `replay()` 内已计 corrupted（无 event_rows）；记 warning/skipped-file；继续其它文件 |
| 行 `run_id` 与头部不一致 / 错型等 | 按 replay 计数 | 重建**不二次判定**（以冻结 replay 为准），涉及行计 corrupted |
| 文件非 UTF-8 / 非 JSON | 按 replay | `replay()` 已计 corrupted；重建不新增解析逻辑 |

### 3.5 关键约束：**不得修改 `audit_log.replay()`**

重建逻辑**完全复用**冻结的 `replay()` 作为解析器（`audit_log.py:230-265`）。任何"需要新解析能力"的诉求（例如按行重组源键）都不允许改 replay；若确需，只能作为**重建层自带的独立只读解析器**（新文件，不改既有）。本设计判断：**不需改 replay**——`replay().event_rows` 返回完整 event 行（含 source_key），`replay().events` 返回 event_json，`replay().header/meta/status/corrupted_lines` 齐备，重建所需全部字段均在输出中；**`replay().run_id`（`audit_log.py:252`）即 run_id 权威值（R-1）**。

> 结论：Phase 1 重建**不要求修改任何既有模块**，可自包含实现。详见 §9 文件改动清单。

### 3.6 序列化一致性（N2：event_json 与 snapshot_hash 字节对齐）

`audit_log._snapshot_hash` 的真实实现（`audit_log.py:101-104`）：

```python
def _snapshot_hash(event_json: dict[str, Any]) -> str:
    payload = json.dumps(event_json, ensure_ascii=False,
                         separators=(",", ":"), sort_keys=True).encode("utf-8")
    return "sha256-" + hashlib.sha256(payload).hexdigest()
```

**规则**：SQLite `observations.event_json`（TEXT）必须用**完全一致**的序列化参数写入：

```python
stored = json.dumps(event_json, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
```

- **snapshot_hash 对应字节** = `stored.encode("utf-8")`（即 `_snapshot_hash` 内 payload 的逐字节内容）。
- **重算方式**：`sha256-` + `hashlib.sha256(stored.encode("utf-8"))` 与行的 `snapshot_hash` 比对。
- **T5 验证**：`observations.snapshot_hash == "sha256-" + sha256(obs.event_json.encode("utf-8")).hexdigest()`，且该值与 NDJSON 行内 `snapshot_hash` 一致（对齐 I2）。

若缺 `separators=(",", ":")`，`stored` 会带默认空格，导致从存储字符串重算的 hash **不匹配** `snapshot_hash` —— 故存储与 hash 必须共用同一序列化常量（实施时可定义单一 `_SERIALIZE` 工具，不改 `audit_log.py`）。

---

## 4. 写入与崩溃恢复（D 部分：场景表）

### 4.1 权威与恢复原则

- **NDJSON 是权威**：任何 crash 后，"重建 SQLite" 永远从 NDJSON 重新导出，**允许直接删除/重建 SQLite 而无损**（派生视图可再生成）。
- **SQLite 是弱缓存**：SQLite 损坏/半写 = 删掉重跑重建，不追求就地自愈。若重建断言 `crawl_runs`/`observations`/`events` 与 NDJSON 不一致，就**失败并提示重建**，而非修补。
- **不假设 DB 原子性**：Phase 1 重建是"先写好所有行，末尾一次 commit"；但绝不依赖"DB 已 commit 即权威"——权威永远在 NDJSON。

### 4.2 写入路径（正常）

1. 打开 `out_db_path` 的 **temp 副本**（`out_db_path.tmp`，见 §4.4），不在目标库上就地写。
2. 建表（`CREATE TABLE IF NOT EXISTS`）。
3. 清空三表（`DELETE FROM events; DELETE FROM observations; DELETE FROM crawl_runs;`）——因为这是**全量**重建，temp 内若已有内容则整体重来。
4. 逐 NDJSON 文件重复 §3.1。
5. 全部完整性核对（hash、corrupted 计数、§内 key 不变量）。
6. `COMMIT`；`sqlite3` connect 关闭（释放文件句柄）。
7. `os.replace(temp, out_db_path)`（同卷原子替换，见 §4.4）。

### 4.3 崩溃 / 中断 / 异常场景表（对应测试见 §6）

| # | 场景 | 故障前已落盘 | 恢复动作 | 丢观测 | 重复 | 暴露不完整 | 对应测试 |
|---|---|---|---|---|---|---|---|
| D1 | 重建中途进程被杀（PowerShell 强杀 / 断电） | 仅 temp 半写 | 删残留 temp → 从头重建；目标库从未被触碰 | 否 | 否 | 否 | T12 / T14(子进程) |
| D2 | SQLite 写入失败 / 磁盘满（temp 构建失败） | 目标库保持旧完整版 | 删 temp → 重建失败退出 → 重跑；**旧库不受影响** | 否 | 否 | 否 | T15(故障注入) |
| D3 | 重建到一半发现某个 NDJSON 损坏 | 无（temp 内损坏行计 corrupted） | 按 §3.4 处理（不中止），corrupted>0 标记 query_eligible=0 | 仅坏行(NDJSON 物理坏) | 否 | 否（已排除出 events） | T7 / T17 |
| D4 | 重建时 audit 目录内有正在被 smoke 写入的新 run（半写） | 该 run 部分事件在 NDJSON | 该 run replay 为 incomplete → 观测入库、query_eligible=0；**不影响已重建 run** | 该 run 未收尾部分 | 否 | 否（query_eligible=0） | T8 / T17 |
| D5 | SQLite commit+swap 后、进程在"报告完成"前崩 | 新完整版已替换 | 下次重建幂等覆盖（temp→swap），结果一致 | 否 | 否 | 否 | T11 / T14 |
| D6 | 目标库路径已存在且为合法旧库，用户重跑 | 旧完整库 | temp→swap 整体替换旧派生视图 | 否 | 否 | 否 | T11 / T14 |
| D7 | `os.replace` 失败（权限 / 占用 / 杀软） | 旧库完好、temp 保留 | 报错退出 → 旧库在 → 排障后重跑；**目标库不丢失** | 否 | 否 | 否 | T16(故障注入) |

### 4.4 Windows 上的临时文件 + 换名方案（CRITICAL —— 上表 D1/D2 的主防线，R-4 载体）

Phase 1 的写入目标 DB 是"可重建派生视图"，而非长活权威库，因此**最有价值的 crash 防线不是 WAL，而是"写 temp + 原子 replace"**：

1. **temp 与目标库必须位于同一文件系统/卷**（`os.replace` 的原子替换仅在同卷成立；跨卷会退回非原子复制）。实现上 **temp 放目标库同目录** `"out_db_path.tmp"`，天然同卷。
2. 全部写入 + 完整性核对 + `COMMIT`，然后 **关闭 sqlite3 连接**（释放 Windows 文件句柄，否则 `os.replace` 可能被占用拒绝）。
3. `os.replace(temp_path, out_db_path)`——同卷内原子替换（Windows `MoveFileEx`/`ReplaceFile` 语义）。
4. 第 2 步任何异常（DB 写坏/磁盘满/校验失败）→ **删除 temp**，目标库从未被触碰。
5. **重建开头先清理同目录残留 `out_db_path.tmp`**（上次进程被杀遗留），避免撞已存在 temp。

**为什么不用原地 WAL / TRUNCATE journal？** 因为"重建产物"整体替换，`DELETE→insert` 就地写会在 crash 点留下"部分新+部分旧"库，需额外校验；而 temp+swap 让**目标库只出现在两种完整状态之一**（旧完整版或新完整版），判定更简单、对 Windows 文件锁/反病毒扫描更稳。`rebuilt_at` 标记每次 swap 的库为哪次重建（元数据，D-1）。

> 该方案完全只用 stdlib `sqlite3` + `os.replace`，零新依赖，满足约束。

---

## 5. DB 与 Event 生命周期关系（E 部分）

- **DB 不是生命周期权威**。生命周期（CANCELLED/POSTPONED/ABSENT_FROM_FEED/STALE…）演进需要"跨 run 对照同一 event_id 的先后观测"，这是**下游查询/编排阶段**（架构提案后续 step）才能诚实地做，因为 Phase 1 无编排、无跨源统一调度。
- **Phase 1 只兑现"快照事实"**：`events` 表 = "截至重建时刻、**仅对 query_eligible=1 的 run**（R-2）、按 event_id 收敛的最新观测"。它**不**输出 `ABSENT_FROM_FEED`、`STALE` 等需要"源范围完备性"才能判定的信号（一个 run 只观测了它看到的，天然不权威于"某源某时段应该有哪些事件"）。
- **MISSING ≠ CANCELLED** 延续既有 `event_transition` 语义（`event_transition.py`）：Phase 1 的 events 投影不做任何降级/删除，**只在查询投影层收敛最新观测，绝不在 SQLite 层自行制造新的事件状态迁移规则**（R/D-4）；源消失 → 该 event_id 在此次重建的投影中仍保留最近一次合格观测（`last_updated` 如实反映），**绝不自动 CANCELLED / 自动删除** —— 与已定案"无自动删除/无自动取消"一致。
- **`is_recommendable` 是派生查询列**（D-3），随 `data_status`/`music_scope` 如实变化，不是生命周期状态。
- 结果视图语义一句话：**"把某时刻 audit 目录里【query 合格 run】已观测到的事件，按 event_id 折叠成最新态的可查询快照"**；生命周期/跨源合并/新鲜度判定全部留给后续阶段，不为快进而在 Phase 1 伪造。
- 历史观测的**完整保留**在 `observations`（含 query_eligible=0 的 run），是未来生命周期判定的原料，也是 D-4"保留历史观测"的落点。

---

## 6. Phase 1 验收测试矩阵（F 部分；含 R-4 验证分级）

> 全部为**自包含新测试**（不改既有测试；新增 `tests/test_v18_phase1_sqlite_rebuild.py`）。除非注明"用既有测试佐证"，否则由本阶段新实现承担。
>
> **验证分级（R-4）**——每项标注其验证等级，不得混淆：
> 1. **单元（unit）**：确定性、结构、映射断言，可离线跑。
> 2. **故障注入（fault-inject）**：monkeypatch 让 `sqlite3`/`os.replace` 抛错，验证恢复语义（**不等于真实进程崩溃**）。
> 3. **子进程强制终止（subprocess）**：对独立 `rebuild` 子进程发 SIGKILL/terminate，验证 temp 残留可清、旧库完好（逼近真实崩溃）。
> 4. **Windows 实际文件替换（real-win）**：在真实 Windows 上执行 `os.replace` 同卷替换并验证（需在目标环境执行；**未执行不得标 PASS**）。

| # | 验收项 | 断言要点 | 验证等级 |
|---|---|---|---|
| T1 | 文件枚举 | 仅扫 `audit_dir/*.ndjson`，跳过非 ndjson；多 run（同 source 多 uuid）都被入库，每条一个 `crawl_runs` 行；**run_id 取 `replay().run_id`**（R-1，含连字符 source 的用例：文件名解析不会出错） | 单元 |
| T1a | run_id 权威来源（R-1） | 构造一个文件名前缀含连字符的 NDJSON（如 `n-c-p-a-<run_id>.ndjson`），其行内 run_id 与文件名后半截**不同** ⇒ `crawl_runs.run_id` == 行内 run_id（非文件名切分结果） | 单元 |
| T2 | run 元数据映射 | `crawl_runs.audit_status` 与 `replay().status` 一致；`corrupted_lines` 一致 | 单元 |
| T2a | query_eligible 规则（R-2） | 四态全命中 §3.3：complete∧0→1；complete∧>0→0；incomplete∧任意→0；missing_header∧任意→0；且**观测行在 run_id 可解析时全部无条件入库**。**例外（E-1）**：missing_header 且无 meta 的 `run_id=None` 甲类文件整体跳过持久化（不产生 crawl_runs/observations 行）——不属"入库"承诺范围 | 单元 |
| T2b | DDL 逐字可执行 + NULL 拒绝（N1 / C1） | 直接用 §2.2 的 DDL（一字不改、执行三表 CREATE）建立 `:memory:` SQLite ⇒ 无语法错误；`crawl_runs` 表 `PRAGMA index_list`/`table_info` 证实**仅一个主键**（run_id），无重复 PRIMARY KEY 声明；**正常非 NULL `run_id` 可插入**；**`INSERT` 一个 NULL `run_id` 抛出 `sqlite3.IntegrityError`**；**失败插入后无 NULL 记录**（查 `run_id IS NULL` 计数为 0）。此项验证的是 C1 显式 `NOT NULL` 的 SQLite 层拒绝行为，使用 `:memory:` 即可，不代表已执行 Phase 1 正式测试 | 单元 |
| T3 | 事件行逐字保真 | `observations.event_json` 解析回 dict == 原 NDJSON event 行的 `event_json`（逐字节 JSON）；**Event V1.1 20 字段全部保留**（含 `id`、源码未填字段为 None/UNKNOWN 默认） | 单元 |
| T4 | obs_id 直达 / 不合并 | 重复事件与同名 URL 多场次 ⇒ `observations` 多条，`obs_id` 与 `source_key` 各唯一（对齐 I1/I12） | 单元 |
| T4a | 重复 obs_id 冲突 | 在同一重建输入中出现重复 `obs_id`（构造）⇒ 全量 DELETE 重插幂等下不残留、`observations.obs_id` PK 恒唯一（冲突即失败不静默） | 单元 |
| T5 | snapshot_hash 复核（N2） | `observations.snapshot_hash` == `"sha256-" + sha256(obs.event_json.encode("utf-8")).hexdigest()`；且与 NDJSON 行一致（对齐 I2）。**确保存储 event_json 的序列化参数（ensure_ascii=False, sort_keys=True, separators=(",",":")) 与 `audit_log._snapshot_hash` 一致** | 单元 |
| T6 | source_key 缺省语义 | 无 source_key 的行 `source_key=NULL`；有 key 的行值保留；`event_json` 内无 source_key（对齐 I10） | 单元 |
| T7 | 损坏行处理（R-2） | NDJSON 含坏行（复用 I5 构造法）⇒ `corrupted_lines>0`、`audit_status=complete`、`query_eligible=0`、完好事件仍入 observations、**不进 events** | 单元 |
| T8 | incomplete run（R-2） | header 无 meta（I4）⇒ `audit_status=incomplete`、`query_eligible=0`、事件仍入 observations、**不进 events** | 单元 |
| T8a | missing_header run（R-2） | 无 header 但有 meta（run_id 可解析，乙类）的 NDJSON ⇒ `audit_status=missing_header`、`query_eligible=0`、事件仍入 observations、不进 events | 单元 |
| T8b | `run_id=None` 甲类：跳过持久化（E-1/E-2） | 构造 header 与 meta 均缺、但含真实事件行的 NDJSON（`replay().run_id=None`，事件行 run_id≠None → 全计 corrupted、`event_rows=[]`）⇒ **`crawl_runs` 无该 run 行**；**`observations` 无对应行**（不产生无 FK 观测）；**无 NULL `run_id` 入库**（主键不冲突）；不生成临时 run_id、不从文件名推断；**产生 warning / skipped-file 诊断**；**同目录其它正常 run 仍完成重建**（不因该文件失败）。断言不得暗示被跳过的事件行已存入 observations（其 replay 内已计 corrupted，无 event_rows 可入） | 单元 |
| T9 | events 收敛（R-3） | 同一 event_id 多次观测 ⇒ `events.event_id` 单行，取 `(observed_at, run_id, seq)` 三元最大者；**构造同一秒不同 run** 验证 run_id 次级排序 | 单元 |
| T9a | NULL event_id 不塌缩（N3） | 两个观测 `event_id IS NULL`（其余字段不同）⇒ 两者都留在 observations；**events 表无对应行**（不塌缩为一条、不新造身份、不拼接 source_url）；另有一个 event_id 非空观测正常进 events | 单元 |
| T10 | 派生列（D-3） | `is_recommendable` == `recommend.is_recommendable(Event(...))`；VERIFIED∧CLASSICAL→1，否则→0（**assert 复用既有函数，不复制规则**） | 单元 |
| T11 | 确定性 / 幂等 | 同一 audit 目录 rebuild 两次 ⇒ 除 `rebuilt_at` 外三表内容一致（含 query_eligible/audit_status 派生列一致） | 单元 |
| T12 | swap 原子性 | 重建期间目标库路径要么不存在要么是完整旧库；**结构级模拟"写 temp 后替换前中断"** ⇒ 目标未触碰、旧内容完好（temp 可删） | 单元(结构) |
| T13 | 冻结回归 | 全量跑既有 `pytest` ⇒ 仍 **1147 passed / 1 skipped**，Frozen Core 7/7 不变（新增库是新文件，不得触碰冻结） | 单元 |
| T14 | 真实进程强制终止（R-4） | 以**独立子进程**运行 `rebuild`，在写入 temp 阶段发送强制终止（SIGKILL/`terminate()`）⇒ 残留 temp 存在、目标库完好；再次重建开头清理 temp 后成功 | 子进程 |
| T15 | temp 构建失败恢复（R-4） | 故障注入：`sqlite3` 在写入 temp 时抛错（磁盘满/写坏）⇒ 重建失败退出、temp 删除、**旧目标库尚在且内容不变** | 故障注入 |
| T16 | os.replace 失败恢复（R-4） | 故障注入：`os.replace` 抛错（权限/占用）⇒ 重建失败退出、**目标库不丢失**（仍为旧完整版）、temp 保留可删 | 故障注入 |
| T17 | 崩溃后半写 NDJSON（R-4） | 用真实 smoke 产出的**半写 NDJSON**（模拟 D4：incomplete）作为输入之一 ⇒ 该 run query_eligible=0，其余完整 run 正常进 events，无污染 | 单元/故障注入 |
| T18 | Windows 实际同卷替换（R-4） | 在目标 Windows 环境执行一次真实 `os.replace` 同卷替换并确认目标库为完整新版；**本项在 CI/开发机为 SKIP 直到在真实 Windows 上执行，未通过不得标 PASS** | 真实 Windows |

> **测试分级边界声明**：T14–T16 属故障注入/子进程级，**不得被描述为"已验证真实进程崩溃恢复"**；真实进程崩溃恢复的最终确认由 T18（Windows 实际替换）+ T14（子进程强杀）组成的证据，若 T18 未在当前环境执行，相应恢复声明标为 **UNVERIFIED（待 Windows 验证）**，不得标 PASS。

---

## 7. 冻结边界（既有文件零改动清单）

- **不可触碰**：`models/event.py`、`pipeline/dedup.py`、`pipeline/identity.py`、`pipeline/event_diff.py`、`pipeline/event_lifecycle.py`、`pipeline/quality_flags.py`、`pipeline/validate.py`（7-Frozen-Core，SHA256 pin 于 `test_v16_audit_log.py:1127-1151`）；`pipeline/audit_log.py`（权威源，只读复用，重建层以 `replay()` 为输入）。
- **不修改**任何既有 `sources/*.py`、`scripts/*.py`、`pipeline/*.py`、`models/*.py`、`tests/*.py`、fixtures、报告。
- Phase 1 **新建文件仅两类**：新库模块（如 `pipeline/sqlite_store.py`——纯新增）与新测试文件（如 `tests/test_v18_phase1_sqlite_rebuild.py`）。**不新增** `crawl_runtime.py` / `query.py` / 源码 shim / 编排器 / 新适配器（属后续阶段）。
- requirements / pyproject **不改**（仅 `requests`+`pytest`；sqlite3 为 stdlib）。

---

## 8. 已知限制（如实记录）

1. **`is_recommendable` 之外的派生序列为最小集（D-3）**：更丰富的派生列（新鲜度 STALE/FRESH、生命周期状态、跨源合并结果）需要编排与跨源调度，**不在 Phase 1** —— Phase 1 的 `events` 只是 `event_id` 收敛，**不**产出 EXACT_MATCH/PROBABLE_DUPLICATE/BRIDGE 合并事件。
2. **无法重跑原始发现/解析**：audit 无 RawCandidate / 原始 HTML，`event_json` 只能重建"已解析出的观测"；若日后要"原始输入 pipeline 重放"，需另行归档 raw（Phase 1 明示不强制）。
3. **单源视角 + 输入集完整不可证明**：`crawl_runs` 只反映被重建的 audit 目录内现存文件；**重建无法证明输入集完整**（无 manifest，被删的 NDJSON run 无从得知）。覆盖/完整性需由上游 smoke/编排层的 run 台账保证（后续阶段），非 DB 能补。
4. **R-5：`events_emitted`（构建数）≠ 实际落盘 observation 数（append hole）**：当前 `run_meta.events_emitted` 存的是 smoke 传入的 `len(events)`（构建数，`szbo_smoke.py:143`），而 append 失败时该事件未落盘但 run 仍以 `ok_with_output` 收尾（`audit_log.py:159-161`）。内存句柄的 `events_recorded`（`audit_log.py:158`）**不落盘**。因此**无法从 NDJSON 单方面检测 append hole**。设计处理：
   - **不得**把 `COUNT(observations)==events_emitted` 当作"已证明 NDJSON 无缺失"的硬性保证；
   - `COUNT(observations) != events_emitted` 仅作为 **warning / 审计异常** 提示；
   - **不修改冻结的 `audit_log.py`** 去消除此限制；
   - 此限制为 Phase 1 **已知限制**（详见 §R-5 修订要点）。
5. **`query_eligible=true` 的边界（R-2 第 6 条）**：仅表示通过"可验证的资格规则（status + corrupted_lines）"，**不代表已证明无 append hole 或其他不可检测的观测缺失**。
6. **写锁/并发**：Phase 1 不允许多实例并发写同一 DB（temp+swap 假设单写者）。并发写需后续加锁策略。
7. **崩溃恢复验证分级**（R-4）：故障注入/子进程测试不是真实进程崩溃证明；Windows 实际同卷替换（T18）需在目标环境执行后才可标 PASS，否则该恢复项标 **UNVERIFIED**。
8. **`rebuilt_at` 为重建元数据（D-1）**：不参与业务内容一致性与字节级比较；两库对比排除该列。
9. **N3：`event_id IS NULL` 的观测在 Phase 1 不出现于 `events` 投影**：它们完整保留在 `observations`（历史不丢），但本阶段无有效查询投影入口，需等待后续身份处理阶段补完 `event_id` 后才能在 `events` 可见（Phase 1 不造身份、不拼接、不跨源合并）。
10. **N4 / E-1：run 级 `source` 可能为 NULL；`run_id=None` 的文件整体跳过**：
    - **source 为 NULL**：仅在 header/meta 存在但均无 `source` 字段的合法可入库 run 上出现；`crawl_runs.source=NULL`，按 source 的索引/过滤将不含这些行；乙类 run 的观测仍按行内 source 保留在 `observations`，不因 run 级 source 缺失而丢失。
    - **`run_id=None` 文件（missing_header 且无 meta，甲类）**：**整体跳过持久化**——不产生 crawl_runs/observations/events 行；其事件行在 `replay()` 内已被计 corrupted（`event_rows=[]`），因此**不进入 observations**（与此前 N4 勘误"事件行仍入 observations"的表述不同，已按 E-1/E-2 修正）；仅记录 warning/skipped-file 诊断，原 NDJSON 保留为权威证据。
11. **N2：存储与 hash 序列化耦合**：`observations.event_json`（TEXT）与 `snapshot_hash` 必须共用同一序列化参数（`ensure_ascii=False, sort_keys=True, separators=(",",":")`）；若未来改动序列化须同步，否则 T5 校验失败（实现时定义单一序列化常量，不改 `audit_log.py`）。

---

## 9. 实施步骤与预期文件改动清单（Phase 1 获批后）

> 以下为**获批后**的实施预案；**本轮不创建任何文件**。每步后跑全量测试确认冻结回归。

| 步骤 | 动作 | 新增文件 | 改动既有文件 |
|---|---|---|---|
| S1 | 新建 `pipeline/sqlite_store.py`：建表 DDL（含 `audit_status`/`query_eligible`）、`rebuild`、temp+swap 同卷、开头清理遗留 temp、枚举、投影、`derive`（调 `recommend.is_recommendable`）、`run_id` 取 `replay().run_id` | `pipeline/sqlite_store.py` | 无 |
| S2 | 新建 `scripts/rebuild_sqlite.py`：手动 CLI（`--audit-dir`、`--out`、可选 `--verify`），调用 S1 | `scripts/rebuild_sqlite.py` | 无 |
| S3 | 新建 `tests/test_v18_phase1_sqlite_rebuild.py`：覆盖 T1–T18（含 R-2 query_eligible 四态、R-3 三元收敛、T1a 连字符 run_id、T14 子进程终止、T15/T16 故障注入、T18 Windows 替换） | 测试文件 | 无 |
| S4 | 全量 `pytest`：确认 **1147 passed / 1 skipped**、Frozen 7/7 不变 | — | 无 |
| S5 | （可选）在隔离 temp audit 目录用 szbo_smoke 产一份真实 mini NDJSON，跑 S1/S2 重建并对照 §2.2 结构 | 临时产物（不入库） | 无 |
| S6 | 产出 Phase 1 验收/冻结记录报告（含 T18 Windows 项状态：通过/UNVERIFIED） | 新报告 | 无 |

**文件改动合计**：纯新增 3 个文件（1 库 + 1 CLI + 1 测试）；**既有文件 0 改动**。不触碰 requirements/pyproject（stdlib sqlite3）。

---

## 10. 负责人决策落实（D-1…D-6，本节为 DECIDED）

以下六项为负责人定案，设计已逐条落实，**不再作为开放决策项**：

| 决策 | 内容 | 落实位置 |
|---|---|---|
| **D-1** | `rebuilt_at` 保留为**重建运行元数据**，**不参与**业务内容确定性比较；业务一致性以除 `rebuilt_at` 外规范化表内容比较；不要求 SQLite 文件逐字节一致 | §0、§2.2、§3.2、§8.8、T11 |
| **D-2** | NDJSON 为**权威观测证据**；SQLite 为**可重建的查询投影** | §0、§4.1 |
| **D-3** | SQLite 只保存**必要查询字段**，不复制或重写既有业务逻辑；派生列复用 `recommend.is_recommendable`；不在 SQLite 层制造新事件状态迁移规则 | §0、§2.1、§3.1、§5、T10 |
| **D-4** | 来源消失**不触发自动删除/取消**；保留历史观测 | §0、§5、§3.3 第 4 条（observations 全留） |
| **D-5** | Phase 1 仅含 SQLite 存储层 + audit_log 全量重建 | §0、§7、§9（3 个新文件，无 query/crawl_runtime/shim） |
| **D-6** | Phase 1 使用手动 CLI，不引入调度器 | §0、§9 S2、§7 |

**设计层已收敛的其余子选择**（非开放决策，实施按其执行，可据实现微调）：

| 子选择 | 定案 | 依据 |
|---|---|---|
| `events` 收敛键 | 仅用 `event_id`（F/P id），Phase 1 内**不跨源合并** | 架构提案后续阶段；与 D-5 范围一致 |
| `source_key` 索引 | **Phase 1 不建**（无按 session 查询消费方） | 简化，D-3 必要查询字段原则 |
| `--verify` 模式 | 重建 CLI 提供默认 `--verify`（重算 hash 与 NDJSON 对账） | 支撑 T5/T11 |
| `events` 自增 id | **不设**，`event_id` 直接作主键 | 避免与冻结 `Event.id` 语义混淆 |
| 验收期数据目录 | 使用**隔离 audit 目录**（不碰真实累积 NDJSON），谨慎验证后再接真实 | 避免误写/误判累积数据 |

---

## 11. 结论

> **READY_FOR_FINAL_TARGETED_ACCEPTANCE**（经 N4 最终边界修正，E-1/E-2 已落实；原 READY_WITH_CONCERNS 的 R-1…R-5 已全部落实）

本设计已按独立验收报告（PASS_WITH_CONCERNS）的 R-1…R-5 与负责人决策 D-1…D-6 修订完毕，面向实施证据充分：
- **结构可重建（A/B/C）**：audit_log 三种行型、`obs_id`/`snapshot_hash`/`replay()` 语义全部代码/测试证实的 I1–I13，可直接映射到 3 张表；重建**不需要修改任何既有模块**（复用冻结 `replay()`），全部自包含。
- **run 资格分离（R-2）**：`audit_status` 与 `query_eligible` 明确分离，损坏/不完整/missing_header run 被排除出 `events` 投影，而观测证据仍无条件保留，避免污染有效查询。
- **确定性（R-3 / D-1）**：收敛/排序统一为 `(observed_at, run_id, seq)` 三元总序；`rebuilt_at` 作元数据不参与业务内容比较。
- **崩溃恢复（R-4 / D）**：temp 同卷 + `os.replace` 原子替换，temp 构建失败 / os.replace 失败均不丢旧库；测试按单元/故障注入/子进程/真实 Windows 分级，未执行项标 UNVERIFIED/PASS。
- **已知限制（R-5）**：`events_emitted`（构建数）≠ 实记数的 append hole 显式列明为已知限制，绝不当作 NDJSON 无缺失的硬保证，也不修改冻结 `audit_log.py`。
- **决策（D-1…D-6）**：全部锁进 §0/§10，不再作为开放决策项。
- **最终边界修正（E-1/E-2，N4）**：对 `replay().run_id=None`（missing_header 且无 meta）的文件整体跳过持久化——不建 `crawl_runs` / `observations` / `events` 行，不生成临时 run_id，不从文件名推断，不改 `replay()`；原 NDJSON 保留为唯一权威审计证据；记录 warning/skipped-file 诊断，单个异常文件不使整体重建失败（§3.1、§3.3 第 8 条、§3.4、§8.10、T8b/T2a）。甲类（无法解析 run_id）与乙类（可解析 run_id 但 audit_status 不合格）明确分开（§3.3 第 8 条）。
- **SQLite NULL 约束显式化（C1）**：`crawl_runs.run_id` 显式 `TEXT PRIMARY KEY NOT NULL`；普通 ROWID 表中 `TEXT PRIMARY KEY` 不隐含拒绝 NULL，故此需显式 `NOT NULL`。分层职责明确——应用层 `run_id=None` 守卫跳过异常文件，SQLite `NOT NULL` 拒绝意外 NULL 写入，不新增校验层。T2b 验证 NULL 插入抛 `sqlite3.IntegrityError` 且无 NULL 记录（§2.2、§3.3 第 8 条、T2b）。
- **验收（F）**：T1–T18 共 18 项覆盖枚举、run_id 权威来源、query_eligible 四态、保真、hash、收敛总序、派生列、确定性、swap、故障注入、子进程终止、Windows 实际替换、冻结回归。

**非阻断的 1 个记录项**：`events` 在 Phase 1 只做 `event_id` 收敛、**不跨源合并**（设计子选择），合并属后续阶段——范围声明而非缺陷。

**待办**：负责人据此进入最终针对性验收（`RUNTIME_DATA_LAYER_PHASE1_N4_FINAL_CORRECTION_REPORT.md` 支持），批准后按 §9 的 S1–S6 进入实施。**本轮已完成 N4 最终边界修正，不实施代码、不创建数据库、不修改任何既有文件。**

完成后停止，等待负责人审批。不得自动进入代码实施。
