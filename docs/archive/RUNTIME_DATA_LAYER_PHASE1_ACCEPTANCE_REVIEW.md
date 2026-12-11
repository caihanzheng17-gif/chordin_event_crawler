# Runtime Data Layer V1 — Phase 1 设计验收审查报告

- **审查对象**: `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`
- **参考**: `RUNTIME_DATA_LAYER_ARCHITECTURE_PROPOSAL.md`、`RUNTIME_DATA_LAYER_IMPLEMENTATION_READINESS_REVIEW.md`
- **代码证据**: `pipeline/audit_log.py`、`scripts/szbo_smoke.py`、`models/event.py`、`pipeline/recommend.py`、`tests/test_v16_audit_log.py`
- **审查类别**: 独立、严格、实施前只读审查
- **日期**: 2026-11-05
- **结论**: **PASS_WITH_CONCERNS**

---

## 1. 审查结论

本设计已完整、自包含、可实施，且**不要求修改任何既有冻结模块**。核心重建路径（NDJSON→SQLite，复用冻结 `replay()`，temp-DB + `os.replace` 原子换名）逻辑成立，证据充分。

但存在**三类必须显式记录/修正的非阻断问题**，以及**若干测试覆盖缺口**（审查要求 §7 中 13 项必覆盖项有 5 项未被 T 矩阵命中）。这些问题均不阻碍"仅新增 SQLite 存储 + 重建模块即可完成 Phase 1"，故为 **PASS_WITH_CONCERNS**，而非 NEEDS_REVISION——理由见 §11 终局回答。

**必须修正的问题（§9）与决策项（§8）批准后，方可进入实施。**

---

## 2. 代码证据（file:line）

| 论断 | 证据 |
|---|---|
| `replay()` 的 `status` 只由 header+meta 存在性决定 | `audit_log.py:259`（`"incomplete" if header and not meta else ("complete" if meta else "missing_header")`） |
| `corrupted_lines` 累计损坏行且**不影响 status** | `audit_log.py:244,249,255`（损坏行仅计数；status 不看 corrupted_lines） |
| 事件行损坏 → 跳过、计数、其余照常返回 | `audit_log.py:236-243,255`；测试 `test_replay_skips_corrupt_rows_and_keeps_order` |
| header 早于事件/网络落盘耐久 | `audit_log.py:212-223`；测试 `test_header_is_durable_before_any_events` |
| `obs_id = "<run_id>:<seq>"`，seq run 内唯一 | `audit_log.py:141`；测试 `test_duplicate_events_are_kept_as_distinct_rows` |
| 文件名 `"{prefix}-{run_id}.ndjson"`，run_id=uuid4hex | `audit_log.py:205-206` |
| `source` 可含连字符（`n-c-p-a` 原样保留） | 测试 `test_safe_prefix_scrubs_to_legal_names`（`test_v16_audit_log.py:396-402`） |
| `events_emitted` 存"构建数"而非"实记数" | `szbo_smoke.py:143`（`audit.finish(outcome, len(events), ...)`）；`events_recorded` 仅在内存句柄 `audit_log.py:158`，**不落 run_meta** |
| append 失败→`audit_errors+=1` 但 run 仍收尾"ok_with_output" | `szbo_smoke.py:103-111,140-150`；`audit_log.py:159-161` |
| `observed_at` ISO、`timespec=seconds` | `audit_log.py:92-93` |
| `event_json = Event.to_dict()`，`asdict` 全 20 字段（含 `id`） | `models/event.py:49-73`；`audit_log.py:133` |
| `is_recommendable = VERIFIED ∧ CLASSICAL`，无副作用 | `recommend.py:29-38` |
| Frozen Core 7/7 SHA256 pin | `test_v16_audit_log.py:1127-1151` |
| 测试基线 1147 passed / 1 skip | 前序 READINESS_REVIEW 记录 |

---

## 3. A：audit 全量重建能力

### A1. 数据完整性 — 通过

- **replay() 返回**: `run_id`、`status`、`header`、`meta`、`events`（event_json list）、`event_rows`（完整 event 行 list）、`corrupted_lines`（`audit_log.py:257-265`）。
- **run_header / event / run_meta 字段足够**：header（`type/schema_version/run_id/source/run_started_at/app_version/status`）、event（`+source+source_url+observed_at+event_json+snapshot_hash+[source_key]`）、meta（`+run_finished_at+outcome+events_emitted+page_errors`）。对 `crawl_runs`/`observations` 两张表的填充**完备**。
- **event_json 20 字段完整**（A1 追问的第 3 点）：`asdict` 全量，含 `id=None`。重建须区分"SQLite 主键"与"Event.id"（设计 §2.1.2 已声明——采纳）。
- **obs_id 真正唯一**：uuid run_id + run 内递增 seq ⇒ 全局唯一。
- **seq 足以确定 run 内顺序**：`replay` 已按 seq 排序（I6）。
- **snapshot_hash 范围明确**：仅 event_json（`audit_log.py:101-104`）。
- **存在仅有 header 无 meta 的情况**：是（I4，abort / meta 写失败）。
- **存在 meta 完成但 event 行损坏/缺失的情况**：**是**——这是本审查最重要的发现（见 A2）。

### A2. 重建语义 — 有一个关键缺口

五个概念必须分开，当前设计**部分混淆**：

| 概念 | 设计中的体现 | 是否区分 |
|---|---|---|
| ① 文件读取成功 | `replay()` 正常返回 | ✅ |
| ② 单条观测有效 | 存活 event 行入库 | ✅ |
| ③ 一个 run 完整 | `crawl_runs.status = replay().status` | ⚠️ 见下 |
| ④ 一个 run 可进入有效查询视图 | **未定义独立标志** | ❌ 缺口 |
| ⑤ 全量重建成功 | 全流程无异常 + swap | ✅ |

**核心问题（A2 必答）**：replay() 的 `status="complete"` **只证明 header+meta 成对存在，不证明观测集完整**。一条 event 行损坏被跳过并计入 `corrupted_lines`，但该 run **仍为 complete**（`audit_log.py:259`）。因此：

- 一个受损 run 会被 `crawl_runs.status="complete"` 标记为可用，同时**静默丢失那条 event 观测**（仅一个计数器）。
- 设计把 `status` 直接当"可用性"，**没有**一个独立的 `query_eligible` / `observed_set_complete` 标志来区分"③ run 收尾完整"与"④ 观测集对查询视图完整"。

**对"是否应让整个 run 无效"的结论**：按现有 `replay()` 真实行为，**损坏单行不 invalidate run**（这是权威源自身的容忍语义，应沿用，不推翻）。但 SQLite 查询视图不得把 `corrupted_lines>0` 的 run 的存活事件**无条件当作完整权威集**。必须新增一个派生标志（如 `crawl_runs.events_visible = (status=='complete' AND corrupted_lines==0)` 或显式"观测集缺口容忍"策略），并明确 `events` 投影对该类 run 的处理。**这是实施前必须解决的问题之一**（见 §9 R-2）。

**A3 追问（"是否可能产生部分 run 被误认为完整"）**：是——`status=complete` 且 `corrupted_lines>0` 即是这种状态，当前设计会将其归入有效视图。需上述标志显式化。

### A3. 多文件重建 — 有一处脆弱实现 + 一个须声明限制

- **文件发现顺序**：设计按 `(source, run_id)` 字典序。✅ 确定。
- **跨文件 run_id 冲突**：uuid4hex 冲突概率可忽略；但设计 `crawl_runs.run_id` 作 PK，若真要碰撞会 PK 冲突——须以"冲突即失败并提示人工"处理，不静默覆盖。
- **重复 obs_id**：`observations.obs_id` PK + 全量 DELETE 后重插 ⇒ 幂等；但**无专门测试**（见 §7 缺口）。
- **run_id 提取的脆弱实现（必须修正）**：设计用 `f.stem.split('-',1)[1]` 从文件名反解 run_id。**这是错的**——`source` 前缀可含连字符（`n-c-p-a`，测试 `test_v16_audit_log.py:396-402`），`"n-c-p-a-<32hex>".split('-',1)` 会错切。**正确做法：run_id 直接取自 `replay()` 返回的 `run_id`（行内字段，`audit_log.py:252`），文件名只作 `ndjson_path` 记录，不参与解析。** 当前实际 audit 源（szdjy/szbo/wupromotion/xinghai）无连字符，故非阻断，但必须修（R-1）。
- **文件缺失是否可被识别**：**不能**。无清单/manifest，重建仅扫描 `*.ndjson`；删掉的 run 无从得知。
- **输入集完整可否证明**：**不能**。必须作为**已知限制**显式声明（设计 §8 第 3 条已部分覆盖，但应加一句"重建无法证明输入集完整"）。到编排阶段（后续）才能用 run 台账证明。

---

## 4. B：SQLite 表结构

### 逐表

- **crawl_runs**：`run_id` PK 合理；`ndjson_path` 保留原文件；`status/corrupted_lines` 记录；缺：**`events_visible`（观测集可见性）派生标志**（见 A2）。FK 无。
- **observations**：`obs_id` PK + `UNIQUE(run_id, seq)`（冗余但无害）；`run_id` FK→crawl_runs 必要且不妨碍重建（全量重建先插 crawl_runs 再插 obs，顺序自然）；相邻系 `event_json` 整块 + `snapshot_hash` 复核良好。✅
- **events**：`event_id` PK；`latest_obs_id` FK→observations；投影列 + 收敛。

### 逐项检查结论

1. **PK/唯一约束合理**：是。obs_id、event_id 均唯一。
2. **外键必要且不碍重建**：是（顺序正确）。
3. **obs_id 唯一约束**：有（PK）。✅
4. **event_id 唯一约束**：有（events PK）。✅
5. **同一 event_id 多次观察保留历史**：**observation 全留 + events 收敛到最新**——符合审查要求（显式选择"最新"并保留历史）。✅
6. **incomplete run 的观察保留**：设计 T8 明确"事件仍入库"。✅ 但**缺 query 层排除语义**（见 A2/R-2）。
7. **不必要字段重复**：`event_json`（整块）与投影列并存是刻意设计（保真 + 可索引），可接受，不算浪费。
8. **derived 字段与 Event 快照不一致风险**：`is_recommendable` 由 `recommend.is_recommendable`（`recommend.py:29-38`）算得，纯函数无副作用，与快照 `data_status/music_scope` 一致；**不引入新逻辑**（符合决策 12）。✅
9. **索引有查询支撑**：`idx_obs_event_id`、`idx_obs_city_date(city,event_date)`、`idx_obs_scope`、`idx_ev_recommend(city,event_date,is_recommendable)` 与"按城市/日期/可推荐"的预期查询语义匹配。`source_key` 索引 D-3 可省。✅
10. **时间字段格式/时区/排序**：`observed_at` 为 ISO8601 本地带时区字符串（`timespec=seconds`，`audit_log.py:92-93`）。ISO 字符串字典序 = 时间序（同格式前提下）。⚠️ **同秒冲突**：多个观测共享同一 `observed_at` 字符串（`event_date` 同理）——收敛排序需跨 run 总序（见 C2）。

### 特别检查：events 保存最新观测

设计 §5 已明确：`events` = "截至重建、按 event_id 收敛的最新观测快照"，`observations` 留全部历史。**选择规则为 (observed_at, seq) 取最大。** 这符合"events=当前有效、observations=全历史"。但 (observed_at, seq) 的 seq 是 run 内序，**跨 run 同 observed_at 时不构成总序**——需补 run_id 作最终 tiebreak（见 C2/R-3）。

**未在 SQLite 层自造迁移规则**：`events` 仅收敛，不做 MISSING→CANCELLED 等（§5 明示，符合决策 11）。✅

---

## 5. C：全量重建确定性

### C1. rebuilt_at（D-1）

**已可解决**：把 `rebuilt_at`（如保留）视为运行元数据，**不参与**业务内容比较；一致性比较基于三表除 `rebuilt_at` 外的规范化内容；**不要求 SQLite 文件逐字节一致**（一份 DB 两个 harness）。此判断与审查建议一致，**D-1 可按此定案**（推荐值见 §8）。

### C2. 排序规则 — 需补总序

| 序列 | 设计规则 | 是否明确 |
|---|---|---|
| run 处理顺序 | 按 (source→run_id) 字典序 | ✅ 但与内容一致性无关（每 run 独立入库） |
| observation 顺序 | `replay()` 按 seq（I6） | ✅ |
| 同时间戳次排序 | seq | ⚠️ 仅 run 内有效 |
| 同一 event_id 多次观察最终选取 | (observed_at, seq) 最大 | ⚠️ **跨 run 同 observed_at 时非总序** |

**修正（R-3）**：收敛键改为 `(observed_at, run_id, seq)` 的三元字典序取最大，形成全库总序，与操作系统枚举顺序、SQLite 默认顺序完全解耦。设计 §3.2 已承诺"不依赖 OS 枚举 / SQLite 默认顺序"——补 run_id 后该承诺成立。

### C3. 重建失败 — 通过（含 Windows）

- 先构建 temp（`out_db_path.tmp`）→ 全量写入/校验 → `os.replace` 原子换名。✅
- 完整性检查（hash 复核、corrupted 计数）在 replace 前完成即可。✅
- 失败时删 temp，旧库从未触碰。✅
- temp 清理：异常路径删除 temp（若进程被杀则 temp 残留在同目录，**下次重建前会撞已存在 temp**——须在重建开头统一先删除遗留 temp）。需补一句（R-4）。
- Windows 连接占用：swap 前必须 `conn.close()` 释放句柄（设计 §4.4 已写）。✅
- **os.replace 失败（权限/占用/杀软）**：会抛错 → temp 保留、旧库完好。**不会丢失目标库**。✅ 但需测试覆盖（见 §7 缺口 #10）。

---

## 6. D：NDJSON ↔ SQLite 写入一致性

| 审查情况 | 设计结论 | 状态 |
|---|---|---|
| NDJSON append 失败 | 事件未落盘 ⇒ 重建无从得知 ⇒ **SQLite 无此行**（天然一致） | ✅ 但见下"events_emitted 缺口" |
| NDJSON 成功、SQLite 失败 | 删 DB / 重跑重建 | ✅ D1/D2 |
| SQLite commit 前退出 | temp 丢弃、目标未触碰 | ✅ D1/T12 |
| SQLite commit 后进程退出 | 幂等 DELETE→重插 | ✅ D5 |
| run 未完成 | 观测保留，但**query 层如何排除 = 缺口**（无 query_eligible） | ❌ R-2 |
| 重复导入同一 run | PK/FK + 全量 DELETE 幂等 | ✅ 缺专项测试 |
| 同一 event_id 重复观测 | observations 全留 + events 收敛 | ✅ T9 |
| audit 损坏 | 跳过 + 计数 | ✅ |

**关键新发现（重要，须声明为限制）**：`run_meta.events_emitted` 存的是**构建数** `len(events)`（`szbo_smoke.py:143`），而 append 失败会增加 `audit_errors` 但 run 仍以 `ok_with_output` 收尾。因此**持久化的 `events_emitted` 可能 > 实际落盘 event 行数**，重建**无法从 NDJSON 单方面检测**"跑 N 但只记了 N−k"的空洞（内存句柄 `events_recorded` 不落盘，`audit_log.py:158`）。**这必须入"已知限制"**：不得把 `COUNT(observations)==events_emitted` 当硬性不变量校验（对失败 append 的 run 会伪失败），仅作告警提示（R-5）。

**SQLite 的 complete 必须有独立证明链**（审查 §5 追问）：
1. 对应 audit run 已完成 → `replay().status=='complete'`（此仅证 header+meta 成对）。
2. 完整观测已成功投影 → **需 `corrupted_lines`+存活事件计数**，分开验证。
3. 事务已提交 → temp+swap 的 commit+close。
4. 查询层不读不完整 run → **无查询层（Phase 1 无 query API），此条延后**；`events` 投影须在实施时按 R-2 处理"是否把 corrupted/incomplete run 喂进 events"。

`complete ≠ 无异常`：设计须声明"SQLite 中 run complete 的判定 = replay().status，加上独立的 corrupted/观测完整性核对，二者不可混为单一布尔"（R-2 承载）。

---

## 7. E：七类崩溃恢复 — 逐条

审查要求每类含：故障位置 / 已持久化 / DB 状态 / 恢复 / 是否丢观测 / 是否重复 / 是否暴露不完整 / 测试号。设计 §4.3 的 D1–D7 表格覆盖了故障位置、恢复动作、数据损失与依赖保证，但**部分行缺"测试编号"与"是否重复/是否暴露不完整"的显式声明**。逐条核实：

| 场景 | 已持久化 | 恢复后 DB 状态 | 丢观测 | 重复 | 暴露不完整 | 对应测试 |
|---|---|---|---|---|---|---|
| D1 重建中途被杀 | temp 半写 | 删 temp 重跑 | 否 | 否 | 否 | T12 部分 / 需子进程注入 |
| D2 DB 写坏/磁盘满 | 无（temp） | 删坏库重跑 | 否 | 否 | 否 | 缺专项（#9） |
| D3 NDJSON 损坏 | 该行物理坏 | 跳过+计数 | 仅坏行 | 否 | yes（corrupted 明示） | T7 |
| D4 重建时新 run 半写 | 该 run 部分事件 | 按 incomplete 入库 | 该 run 未收尾部分 | 否 | 需要 query_eligible 排除 | T8（不完整）+ R-2 |
| D5 commit 后 exit | 全量已 swap | 幂等重插 | 否 | 否 | 否 | T11 |
| D6 旧库重跑 | 旧完整库 | 替换 | 否 | 否 | 否 | T11 |
| D7 journal_mode Windows | temp+swap 主线 | 见 C3 | 否 | 否 | 否 | T12 / 缺 #10 |

**核心判断**：崩溃恢复方案逻辑正确，但**无真实进程中断（subprocess kill）或故障注入测试**，设计 D1/D2/T12 属"结构仿真"而非"真实崩溃验证"。审查 §7 明确"普通单元测试不能宣称已验证真实进程崩溃恢复"——**设计须补子进程中断 + 故障注入测试计划，或明确降级声明"真实崩溃恢复在 Phase 1 交付后可做手工验证"**（见 §10 T 缺口）。

---

## 8. F：T1–T13 测试矩阵 — 覆盖缺口（5 项未命中）

审查必覆盖 13 项；逐项核对：

| 必覆盖项 | 设计命中 | 判定 |
|---|---|---|
| 1 完整 run 导入 | T1/T2/T3 | ✅ |
| 2 **incomplete run 不进有效查询** | T8 只保"观测仍入库"，**无 query_eligible 断言** | ❌ 缺口 |
| 3 损坏 event 行处理 | T7 | ✅ |
| 4 **重复 obs_id** | T4 只证"多源唯一"，**无 PK 冲突/幂等断言** | ❌ 缺口 |
| 5 同一 event_id 多次观察 | T9 | ✅ |
| 6 **SQLite 写失败后恢复** | T12 部分（swap 中断），**无 DB 写衬底** | ⚠️ 部分 |
| 7 **commit 前进程中断** | 无 subprocess kill / 故障注入 | ❌ 缺口 |
| 8 全量重建结果一致 | T11 | ✅ |
| 9 **临时 DB 构建失败** | 无专项 | ❌ 缺口 |
| 10 **os.replace 失败** | 无专项 | ❌ 缺口 |
| 11 Event V1.1 20 字段保真 | T3（+hash 复核 T5） | ✅ |
| 12 Frozen Core 回归 | T13（+T 全量 1147/1skip） | ✅ |
| 13 重建多次一致 | T11（与 8 重叠） | ✅（重叠非缺陷） |

**测试类型升级要求**：现有 T1–T13 全为单元/结构测试；**缺失**：故障注入（monkeypatch sqlite3/os.replace 抛错）、子进程中断（对 rebuild 子进程发 SIGKILL/terminate，验证 temp 残留可清、旧库完好）、真实环境手工验证。审查 §7 明确要求区分四类——设计应显式标注每项测试的类型（单元/故障注入/子进程/手工），并为缺口 #2/#4/#6/#7/#9/#10 补测试或明确降级。

---

## 9. G：D-1 至 D-6 决策状态

| 代号 | 设计原始选项 | 我方推荐 | 理由 | 实施范围影响 | 状态 |
|---|---|---|---|---|---|
| D-1 | 不写 rebuilt_at vs 写并排除比较 | 可写 `rebuilt_at` 但**只看运行元数据，不参与业务内容比较**；不做字节一致 | 保真审计+不破坏确定性 | 无（仅元数据列） | 未定，建议按此 |
| D-2 | events 收敛键仅 event_id、Phase 1 不跨源合并 | 采纳（设计即此） | 符合决策 9（不做跨源身份合并） | 决定 events 主键范围 | ✅ **DECIDED**（决策 9 已定） |
| D-3 | source_key 索引取舍 | **省去**；Phase 1 无按 session 查询消费方 | 无查询驱动，省索引维护 | 无 | 未定，建议省 |
| D-4 | 是否加 --verify 模式 | **加**（重算 hash 与 NDJSON 对账，作为默认校验） | 直接支撑 T5/T11，成本低 | 无（CLI 内开关） | 未定，建议加 |
| D-5 | events 是否设自增 id（与 Event.id 分离） | **不设自增**，`event_id` 直接 PK | 避免 id 语义混淆，更干净 | 决定 events 主键 | 未定，建议不设 |
| D-6 | 验收期用隔离 audit 目录 | **用隔离目录** | 不碰真实累积 NDJSON，谨慎验证 | 验收流程，非代码 | 未定，建议是 |

**已由负责人决策而不重复确认**：SQLite 派生视图、NDJSON 权威、V1 不强制 raw 归档、不做跨源合并（D-2）、不做自动调度、不改冻结模块——均标记 DECIDED。

---

## 10. H：实施范围审查

设计预计新增 **3 个文件**：`pipeline/sqlite_store.py`、`scripts/rebuild_sqlite.py`、`tests/test_v18_phase1_sqlite_rebuild.py`；既有文件 0 改动。**与"仅允许新增 SQLite 存储与重建模块"完全一致**。

**未提前实现**：`crawl_runtime` ✅、query API ✅（`events` 投影是重建产物非查询接口）、source shim ✅、szyyt 接入 ✅、定时任务 ✅、多源 orchestration ✅、新身份/生命周期逻辑 ✅。这些被放后续阶段，属合理规划。

**是否有更小路径**：可考虑在 Phase 1 **省略 `events` 投影表**（因 Phase 1 无任何查询消费方，`observations`+`crawl_runs` 已足再生 `events`）。但这会推迟"查询视图价值"的兑现，且 `events` 收敛逻辑是未来 query 的核心——二者皆合理。**建议保留 `events` 表**（验证收敛逻辑尽早定型），但将其标注为"为未来查询层预建的投影"，不承诺 Phase 1 有查询接口。

---

## 11. 必须修正的问题（R-1 … R-5）

| # | 问题 | 严重度 | 修正 |
|---|---|---|---|
| R-1 | 文件名反解 run_id 对连字符 source 出错（`split('-',1)`） | 低（当前源无连字符，但属缺陷） | **run_id 取 `replay()` 返回，文件名仅记 `ndjson_path`，不解析** |
| R-2 | 缺"运行查询可见性"独立标志；`status=complete` 但 corrupted>0 的 run 会被误当完整权威集 | 中 | 新增派生标志（如 `events_visible = status=='complete' AND corrupted_lines==0` 或显式容忍策略），并定义 `events` 投影对 corrupted/incomplete run 的处理 |
| R-3 | events 收敛 (observed_at, seq) 跨 run 同秒非总序 | 低 | 收敛键改 `(observed_at, run_id, seq)` 总序 |
| R-4 | 重建开头未统一清理遗留 temp `.tmp` 文件 | 低 | 重建开头先删同目录残留 temp |
| R-5 | `events_emitted`(构建数)≠实记数，重建无法检测 append 空洞 | 中（限制） | 入"已知限制"，`COUNT(observations)==events_emitted` 仅告警不作硬校验 |

---

## 12. 非阻断 concern

1. **崩溃恢复为结构仿真，非真实验证**：无 subprocess kill / 故障注入测试。Phase 1 交付后可补手工验证或声明性降级。（审查 §7 明确要求区分测试类型。）
2. **输入集完整不可证明**：无 manifest，重建无法察觉被删 NDJSON 文件。须作为已知限制显式声明，留待编排阶段用 run 台账解决。
3. **`observed_at` 同秒误差**：ISO `timespec=seconds`，同 run 多观测多共享同一时间戳；靠 seq（run 内）区分——已由 R-3 总序覆盖。
4. **`events` 表为未来查询预建**：Phase 1 无查询消费方；若负责人希望最小化范围，可延后 `events`（不阻断重建本身）。
5. **外部 fk/索引开销**：`UNIQUE(run_id,seq)` 与 PK 冗余、部分索引为预建——可接受，不构成问题。

---

## 13. 终局回答

**如果现在批准，是否能在不修改任何既有冻结模块的前提下，仅新增 SQLite 存储与重建模块，完成第一阶段目标？**

**是，可以。** 核心重建路径完全自包含：复用冻结 `audit_log.replay()` 作解析器，新增 `sqlite_store.py` + `rebuild_sqlite.py` + 新测试，**不触碰** 7 个 Frozen Core、`audit_log.py`、任何 adapter/既有测试/fixture/schema。

**前提**：批准时**附带接受**以下条件——
1. **R-1…R-5 五项必须修正**在实施的第一步落实（金其 R-1 为代码缺陷、R-2 为语义缺口，两项为实施前必改）。
2. **§8 的 D-1/D-3/D-4/D-5/D-6 五处建议**由负责人拍板（D-2 已 DECIDED）。
3. **§8 测试缺口** 5 项（incomplete-not-in-query、重复 obs_id、DB 写衬底、commit 前中断、temp 构建失败、os.replace 失败）在 T 矩阵补齐或**明确声明为"Phase 1 交付后手工/后续验证"**（不得虚称已覆盖真实崩溃恢复）。
4. **已知限制显式记录**：R-5（events_emitted 空洞不可测）、输入集完整不可证、events 投影为未来查询预建。

满足以上，即无阻断缺陷阻止"仅新增 SQLite+重建模块完成 Phase 1"。

---

**审查结论：PASS_WITH_CONCERNS。**

完成后停止，等待负责人审批。本轮只新增本报告，未修改任何生产代码/测试/数据库/冻结模块，未执行网络请求，未开始 Phase 1 实施。
