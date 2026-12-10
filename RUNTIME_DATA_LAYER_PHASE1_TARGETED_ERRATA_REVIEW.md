# Runtime Data Layer — Phase 1 Targeted Errata Acceptance Review (N1–N4)

- **任务**: 对 Phase 1 SQLite 设计最终勘误 N1–N4 的独立针对性验收（只读）
- **日期**: 2026-11-05
- **审查对象**: `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（勘误后，SHA `cc9de825…7da5be`）、`RUNTIME_DATA_LAYER_PHASE1_FINAL_ACCEPTANCE_ERRATA_REPORT.md`、`RUNTIME_DATA_LAYER_PHASE1_FINAL_ACCEPTANCE_REVIEW.md`
- **只读核对**: `chordin_event_crawler/pipeline/audit_log.py`、`chordin_event_crawler/models/event.py`
- **本报告为唯一新增文件**（本次验收唯一落盘改动）

---

## 结论总览

**PASS_WITH_CONCERNS**

N1 / N2 / N3 已正确落实；**N4 修正不完整**——勘误把 `crawl_runs.source` 改可空解决了 source 维度的 NOT NULL，但**同一输入（missing_header 且无 meta）同时使 `replay().run_id=None`**，而 `crawl_runs.run_id TEXT PRIMARY KEY`（SQLite 隐式 NOT NULL）无法接受 NULL，且实测 `replay()` 对这类纯事件文件**不产出任何 event_rows**（真实事件行的 run_id ≠ None → 全部计 corrupted）。因此 T8b 的断言（"事件行仍入 observations"）与 `replay()` 真实行为相悖，且该文件会导致**整个 rebuild 在 run_id=None 的 PK 冲突处抛错**，而非设计所述"观测保留、query_eligible=0"。

**是否阻断 Phase 1 实施：否。** 真实 audit 文件恒有 header（I1：header 先于任何 I/O 落盘并 fsync），"header 与 meta 同时缺失"是两端均被截断的极端损坏产物，实际不可达。但 T8b 当前设计无法通过，N4 的边界保证叙事失真，需在实施前补一行处置。

---

## N1：crawl_runs PRIMARY KEY —— 已修复 ✅

| 核对点 | 结论 | 证据 |
|---|---|---|
| DDL 是否只含一个 PRIMARY KEY | **DESIGN_CONFIRMED** | §2.2 `crawl_runs` 仅行内 `run_id TEXT PRIMARY KEY`（设计行 128）；原行尾 `PRIMARY KEY (run_id)` 已删除，行 142 仅余注释"主键仅声明一次（N1）" |
| 是否仍存在重复声明 | **否（已清除）** | 逐表复核 `observations`（`obs_id` 单 PK）、`events`（`event_id` 单 PK）均无重复表级/列级 PK 冲突 |
| 约束/索引/外键兼容 | **DESIGN_CONFIRMED** | `observations.run_id → crawl_runs(run_id)`、`events.latest_obs_id → observations(obs_id)` 引用的均为各表主键；三个 `CREATE INDEX`（`idx_obs_event_id`/`idx_obs_city_date`/`idx_obs_scope`/`idx_ev_recommend`）语法合法，无列缺失 |
| T2b 是否真正可执行 DDL 验证 | **TEST_DEFINED** | T2b（§6）"直接用 §2.2 的 DDL（一字不改）执行三表 CREATE ⇒ 无语法错误；`PRAGMA table_info` 证实仅一个主键"。断言具体、可执行，非修辞 |
| 其他 SQLite 语法问题 | **无** | 去除重复 PK 后三表 DDL 均为合法 SQLite；`PRAGMA foreign_keys = ON` 为连接级 pragma，由实施连接下发即可 |

**结论**：N1 修复到位，无残留。

---

## N2：event_json 与 snapshot_hash 序列化 —— 已修复 ✅

实测 `_snapshot_hash`（`audit_log.py:101-104`，CODE_CONFIRMED）：
```python
payload = json.dumps(event_json, ensure_ascii=False,
                     separators=(",", ":"), sort_keys=True).encode("utf-8")
```

设计 §3.6 与 §3.1 存储串（`ensure_ascii=False, sort_keys=True, separators=(",", ":")`）与之一一对应。

| 验证点 | 结论 | 证据 |
|---|---|---|
| 1. 序列化输入与 audit_log 一致 | **CODE_CONFIRMED** | 输入同为 `event_json`（`replay().events[]` = NDJSON 行 `event_json` 的 `json.loads` 结果，即原 `Event.to_dict()` 的 dict） |
| 2. UTF-8 字节一致 | **CODE_CONFIRMED** | 存储 `stored.encode("utf-8")` 即 `_snapshot_hash` 内 payload 的逐字节内容（§3.6 明示）；`json.dumps(json.loads(s))` 在相同参数下对同一 JSON 内容幂等 ⇒ 逐字节可还原 |
| 3. SHA-256 复核针对相同 JSON | **DESIGN_CONFIRMED + CODE_CONFIRMED** | 重算 `"sha256-"+sha256(stored.encode("utf-8"))` 与行内 `snapshot_hash` 比对（§3.6、T5）；`_json_line` 亦用紧凑 separators（`audit_log.py:96-98`）⇒ NDJSON 行内 hash 与存储串一致 |
| 4. T5 是否真正覆盖 | **DESIGN_CONFIRMED** | T5（§6,412-417）断言 `observations.snapshot_hash == "sha256-"+sha256(obs.event_json.encode("utf-8"))` **且**断言序列化参数（ensure_ascii/sort_keys/separators）与 `_snapshot_hash` 一致、与 NDJSON 行一致 |
| 5. 额外字段/类型/浮点不一致 | **无** | Event 冻结 20 字段全为 `Optional[str]`/`str`（`event.py:51-70`，`to_dict=asdict`），**无 float/int/bool** ⇒ 无浮点/类型序列化歧义；`None` 双向一致（`null`）；`sort_keys` 同为字典序键序 ⇒ 无键序漂移 |

**结论**：N2 修复到位。§3.6、§3.1、T5、§8.11 四处统一；未改冻结 `_snapshot_hash`/`audit_log.py`（§3.6 允许实施侧定义单一序列化常量，不改既有）。

---

## N3：event_id=None 收敛 —— 已修复 ✅

| 验证点 | 结论 | 证据 |
|---|---|---|
| Event.event_id 真实类型 | **CODE_CONFIRMED** | `models/event.py:52` `event_id: Optional[str] = None` |
| NULL 是否可能由现有 adapter 产出 | **CODE_CONFIRMED** | 如 `sources/shanghai_music_hall.py:191` 显式 `event_id=None`（eventId 缺省时） |
| observations 是否完整保留这些观测 | **DESIGN_CONFIRMED** | §3.1 step 2 无条件入库（"无论 query_eligible / event_id 是否为空"）；§3.3 第 7 条；T9a 断言两个 NULL-id 观测均留在 observations |
| events 投影是否明确排除 NULL | **DESIGN_CONFIRMED** | §3.1 step 3 增 `AND o.event_id IS NOT NULL`（设计行 254） |
| 过滤位置是否收敛前 | **DESIGN_CONFIRMED** | 该过滤在 **WHERE** 子句（`FROM observations o JOIN crawl_runs c … WHERE c.query_eligible=1 AND o.event_id IS NOT NULL`），位于 "latest by (…)" 收敛之前 ⇒ NULL 行根本不进收敛池，不可能塌缩或污染 |
| 是否经其他 SQL 路径进 events | **无** | Phase 1 无 query API，events 写入唯一路径即 step 3 SELECT（带过滤）；其余仅 `INSERT`/`DELETE` |
| 是否引入 source_url 拼接/临时身份/跨源合并 | **否** | §3.3 第 7 条 3–5 条显式禁止；T9a 断言"不塌缩为一条、不新造身份、不拼接 source_url" |
| T9a 是否证明多 NULL 不塌缩 | **TEST_DEFINED** | T9a：两个 `event_id IS NULL`（余字段不同）→ 都在 observations、**events 无对应行**（强形式：整体排除而非分组）、另一非空 id 正常进 events。断言恰当地证明不塌缩 |
| 是否牺牲 observations 历史求解 events | **否** | observations 无条件保留（§3.1 step 2 / §3.3 第 7 条 / §8.9），仅收敛滤波；历史不丢 |

**残余说明**：`idx_obs_event_id ON observations(event_id)` 对 NULL 不建索引（SQLite 行为），无碍；`events.latest_obs_id` 只引用非空 id 观测，FK 无悬空。N3 修复正确，**观测历史保留与 events 有效投影严格分离**。

---

## N4：source=NULL —— 修正不完整 ⚠️（CONCERN）

### 已正确部分
- `crawl_runs.source` 改**可空**（`TEXT` 无 NOT NULL），missing_header 且无 meta 时 `source=NULL`：**DESIGN_CONFIRMED**（§2.2 行 129）。
- 不伪造来源、不从文件名推断来源：**DESIGN_CONFIRMED**（§3.3 第 8 条、§8.10）。设计明确否决"文件名前缀兜底"，正确——`_safe_prefix` 会改写字符，非审计确认值。
- 观测级 `observations.source` 来自各事件行行内 source，不受 run 级 NULL 影响：**DESIGN_CONFIRMED**。

### 遗漏的关键事实（勘误未覆盖）
T8b 的输入是"**header 与 meta 均缺**、但含可读 event 行"。对这类文件，`replay()`（`audit_log.py:252-255`）实测：

```python
run_id = header.get("run_id") if header else (meta.get("run_id") if meta else None)  # → None
valid_events = [r for r in events if r.get("run_id") == run_id and ...]              # 真实事件行 run_id≠None → 全被滤除
```

#### 问题 1：`run_id=None` 撞 `crawl_runs` PK
`crawl_runs.run_id TEXT PRIMARY KEY` 在 SQLite 中**隐式 NOT NULL**（非 INTEGER PK）。T8b 这个输入下 `replay().run_id=None`，§3.1 step 2 `insert crawl_runs(run_id=r.run_id, …)` 会抛 **NOT NULL/主键冲突异常**——不是设计所述的"该 run 单独跳过"，而是**整个 rebuild 在该文件处中断抛错**。勘误只处理了 `source` 的可空，**漏掉了同一输入的 `run_id=None`**。

#### 问题 2：T8b 断言与 replay() 真实行为相悖
对真实 audit 事件行（run_id 为各自 uuid），`replay()` 会给 `valid_events` 判空、把所有事件行计入 `corrupted_lines`，返回 `event_rows=[]`、`events=[]`。因此 T8b 断言"**事件行仍入 observations**"在真实输入下**不可能成立**——根本没有 event_rows 可入。若测试改用 run_id=None 的事件行来"造可读"，又会与真实审计数据形态不符，且 obs_id=`"None:<seq>"` 会在多个无头无尾文件间**全局撞唯一**（observations.obs_id PK / UNIQUE(run_id,seq) 皆冲突）。

#### 问题 3：观测保留叙事失真
§3.3 第 8 条、§8.10、勘误 §5 均称"事件行仍入 observations、观测不丢"。但上述 1+2 表明：run_id=None 无法建 crawl_runs 行 → observations 的 `run_id NOT NULL REFERENCES crawl_runs(run_id)` 外键无法满足 → **观测无法入库**。即设计宣称的"观测不丢"在此输入下不成立（或致整体崩溃）。

### 影响评估
- **可达性**：非阻断。I1（header 先于任何 I/O 落盘并 fsync）保证真实 run 恒有 header；"header 与 meta 同时缺失"需文件两端均被破坏/截断，实际不可达。T8a（缺 header 但有 meta）与 T8（缺 meta 有 header）均正常（run_id 非空、source 可取），不受影响。
- **真实性**：这是 Phase 1 自我声明的边界（N4 主动处理该输入类），而处理与 `replay()` 实码相悖、T8b 不可满足。属内部一致性缺陷而非运行时主路径缺陷。

### 最小修复建议（实施前，二选一）
1. **推荐**——改为"拒绝并如实降级"：对 `run_id is None` 的文件**不建 crawl_runs 行、不建 observations**（其事件行本就被 replay 判 corrupt），仅将一个**存活事件行的 run_id**（若有）或文件已被计 corrupt 的事实记入警告/审计异常；相应改写 T8b（断言该 run 无 crawl_runs 行、其事件行计入 corrupted_lines、`runtime` 不崩溃）与 §3.3 第 8 条 / §8.10（不再称"事件行仍入 observations"）。
2. 或在设计中显式引入一个**有界合成内部 run_key** 为该类无头无尾文件占位（并明示与 R-1"权威 run_id"的边界：仅用于无权威值的异常文件，非正常路径），同时处理 obs_id 撞唯一。此方案改动更大、与 R-1 语感冲突，**不优先**。

> 无论哪种，都不修改冻结 `audit_log.py` / `replay()`。

---

## 全局一致性（N1–N4 是否波及既有结论）

| 项 | 影响 | 结论 |
|---|---|---|
| R-1（run_id 权威） | 未变；仍取 `replay().run_id`（§3.5）。**注**：N4 的 run_id=None 恰是该约束与 missing_header-无 meta 输入的边界缺口 | 主路径不受影响 |
| R-2（audit_status/query_eligible） | 未变；N3 `AND o.event_id IS NOT NULL` 与 N4 在 R-2 之上作观测级/运行级扩展，不冲突 | 一致 |
| R-3（三元收敛） | 仅多一个 `event_id IS NOT NULL` 滤波，确定性/可重放不变（同输入同滤波） | 一致 |
| R-4（temp+os.replace） | 未动 | 一致 |
| R-5（append hole） | 声明未动 | 一致 |
| D-1…D-6 | 全部未动（rebuilt_at 排除比较、NDJSON 权威、必要查询字段、来源消失不删、Phase1 范围、手动 CLI） | 一致 |
| 三表职责 | crawl_runs（source 可空）observations（全量历史）events（有效投影）职责不变 | 一致 |
| query_eligible | 未因 N1–N4 改变 | 一致 |
| 确定性排序 | N1/N2/N3/N4 均确定性（同输入同输出） | 一致 |
| 重建幂等 | DELETE→重插逻辑未变；N2 序列化确定、N3 滤波确定 | 一致 |
| 临时库与 os.replace | 未触及 | 一致 |
| Phase 1 范围 | 未新增模块/功能；N1–N4 均为既有三表内的约束/滤波修正 | 一致 |

**唯一新发现的内部矛盾**即上述 N4（run_id=None PK + replay 无 event_rows + T8b 不可满足），不涉及其他 R/D/架构决策。

---

## 证据分级汇总

- N1: DDL 单 PK — **DESIGN_CONFIRMED**（§2.2）；T2b — **TEST_DEFINED**
- N2: 序列化参数逐一匹配 — **CODE_CONFIRMED**（`audit_log.py:101-104`、`json` round-trip 幂等）；T5 — **DESIGN_CONFIRMED**（更新后）
- N3: `Event.event_id` Optional — **CODE_CONFIRMED**（`event.py:52`）；NULL 源 — **CODE_CONFIRMED**（`shanghai_music_hall.py:191`）；收敛前过滤/T9a — **DESIGN_CONFIRMED / TEST_DEFINED**
- N4: `source` 可空 — **DESIGN_CONFIRMED**；`replay().run_id=None` 与 `valid_events` 判空 — **CODE_CONFIRMED**（`audit_log.py:252-255`）；T8b 可满足性 — **UNVERIFIED（实测相悖，预计不可满足）**

> 本节新增测试（T2b/T8b/T9a、更新 T5）均标注为 **TEST_DEFINED**，未写成已执行（Phase 1 未实施，`import sqlite3` 全仓为空可证）。

---

## 问题清单

| # | 位置 | 风险 | 阻断 Phase 1 | 最小修复 |
|---|---|---|---|---|
| E-1 | §3.1 step 2 / §2.2 `crawl_runs.run_id TEXT PRIMARY KEY` / T8b / §3.3 第 8 条 / §8.10 | missing_header 且无 meta 文件 ⇒ `replay().run_id=None` 撞 PK（隐式 NOT NULL）⇒ 整个 rebuild 抛错；且 `replay()` 对真实事件行判空 ⇒ T8b"事件行仍入 observations"不可满足、观测实际无法经 FK 入库 | **否**（真实文件恒有 header，I1） | 对该类文件不建 crawl_runs/observations，事件行按 corrupted 计 + 警告；改写 T8b 与 §3.3 第 8 条 / §8.10 以契合 `replay()` 真实行为（不称"观测仍入"） |
| E-2 | T8b / §8.10 | T8b 断言与 `replay()` 行为相悖，测试不可通过；若不修会在实施验收误判 | **否**（测试定义问题） | 随 E-1 一并改写断言 |

无其他新增阻断问题。N1/N2/N3 干净，N4 为主路径以外的边界完整性缺陷。

---

## 最终结论

> **PASS_WITH_CONCERNS**

- **N1 / N2 / N3 验收通过**，落实完整、与实码一致、未引入新语义。
- **N4 修正不完整**：`source` 可空已对，但遗漏了同一输入（missing_header 且无 meta）的 **`run_id=None` 撞 `crawl_runs.run_id` PK**，且 T8b 的"事件行仍入 observations"与 `replay()` 实测行为相悖——该输入会导致 **rebuild 整体抛错**而非设计所述优雅跳过/保留观测。
- **不阻断 Phase 1 主路径实施**（headerless+metaless 是实际不可达的双端截断产物；T8a/T8 正常路径不受影响）。但 E-1/E-2 需在 S1 实施 / T8b 编写前按上文最小修复落地，避免把不可满足的测试写进验收并误判。

**本次审查为严格只读**：未修改任何 Python 代码、测试、SQLite 数据库、NDJSON、Frozen Core 或原设计文档；唯一新增文件为本报告 `RUNTIME_DATA_LAYER_PHASE1_TARGETED_ERRATA_REVIEW.md`。未开始 Phase 1 实现，未产生任何持久化副作用。

**完成后停止。不实施 Phase 1。**
