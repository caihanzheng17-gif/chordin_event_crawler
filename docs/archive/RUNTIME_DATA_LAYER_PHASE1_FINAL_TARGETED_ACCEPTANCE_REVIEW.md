# Runtime Data Layer — Phase 1 Final Targeted Acceptance Review (E-1 / E-2 + SQLite PK NULL)

- **任务**: 对 E-1 / E-2 修正是否闭环的最终定点验收（只读），并独立核实 SQLite TEXT PRIMARY KEY 的 NULL 语义
- **日期**: 2026-11-05
- **审查对象**:
  1. `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（当前版，SHA-256 `79883cee14fdbc2a680732b3c712ac75655df816b799f875839f886d05087ce2` —— 与委托值**逐字节一致**，已确认）
  2. `RUNTIME_DATA_LAYER_PHASE1_N4_FINAL_CORRECTION_REPORT.md`
  3. `chordin_event_crawler/pipeline/audit_log.py`（`replay()`）
- **只读执行**: 使用 `sqlite3.connect(":memory:")` 做纯内存实验（未创建/修改任何仓库文件、数据库、数据产物）
- **本报告为唯一新增文件**（本次审查唯一落盘改动）

---

## 结论总览

**PASS_WITH_CONCERNS**

- **E-1 / E-2 行为层已闭环**：`run_id=None` 文件整体跳过持久化、不建三表行、不伪造、不从文件名推断、不改 `replay()`、记 warning、继续处理其余文件、甲/乙类严格区分 —— 上述行为**全部由 §3.1 step 2 的显式应用层守卫 `if r.run_id is None: … continue` 保证**，与实码 `replay()` 行为一致，**功能正确、可达**。
- **但存在一项设计缺陷（本轮重点 C）**：设计文档在 §3.3 第 8 条、§2.2 注、N4 修正报告 §1.1 三处以"**`crawl_runs.run_id TEXT PRIMARY KEY` 为 SQLite 隐式 NOT NULL，不接受 NULL**"作为 E-1 的**架构依据**。**实验证明该论断为假**：在普通 ROWID 表中，`TEXT PRIMARY KEY` **不隐式 NOT NULL，接受 NULL，且允许多个 NULL 主键行共存**。当前 DDL **并不实际拒绝 NULL run_id**，`T2b` 也只验证"单主键 + 可执行"，**不验证 NULL 插入失败**（事实上不会失败）。
- **影响判定：不阻断主功能正确性**（显式守卫已兜底行为），但**属指令 C 明示的"DDL 未显式保证 → 设计缺陷"**，需最小修正 + 修正错误依据文案。

---

## 1. 审查对象及 SHA-256

| 文件 | SHA-256 | 核对 |
|---|---|---|
| `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md` | `79883cee14fdbc2a680732b3c712ac75655df816b799f875839f886d05087ce2` | ✅ 与委托给定值一致 |
| `RUNTIME_DATA_LAYER_PHASE1_N4_FINAL_CORRECTION_REPORT.md` | 见文件（本次含 E-1/E-2 处理与 §1.1–§1.2 逐条对照） | ✅ 已读 |

仓库根目录确认：`<HOME>\Documents\Chordins\chordin_event_crawler`（`pwd` 核实）。`import sqlite3` 全仓为空 → Phase 1 未实施，E-1/E-2 相关测试均为 **TEST_DEFINED / UNVERIFIED**，未虚称执行。

---

## 2. A. E-1 逐项核实（run_id=None 处理）

| # | E-1 原则 | 落实位置 | 结论 |
|---|---|---|---|
| 1 | `run_id=None` 时整体跳过 SQLite 持久化 | §3.1 step 2 `if r.run_id is None: continue`（设计 223-226）；§3.3 第 8 条；§3.4 行 320 | **DESIGN_CONFIRMED** ✅ |
| 2 | 不创建 crawl_runs / observations / events 记录 | §3.1 step 2 `continue` 位于任何 INSERT 之前；§3.3 第 8 条"不创建 crawl_runs 行；随之不创建 observations / events 投影" | **DESIGN_CONFIRMED** ✅ |
| 3 | 不生成 UUID 或临时 run_id | §3.3 第 8 条"不生成 UUID 或其它临时 run_id"；§3.1 注"不伪造" | **DESIGN_CONFIRMED** ✅ |
| 4 | 不从文件名推断 run_id | §3.3 第 8 条 / §3.5：run_id 权威取 `replay().run_id`，文件名仅 `ndjson_path` | **DESIGN_CONFIRMED**（R-1 未变）✅ |
| 5 | 保留原 NDJSON，不改 `replay()` | §3.3 第 8 条（E-1 原则 7/8）、§3.5、D-2 —— 复用冻结 `replay()`；实码未动 | **DESIGN_CONFIRMED + CODE_CONFIRMED** ✅ |
| 6 | 记 warning / skipped-file 诊断，继续其它 run | §3.1 step 2 `record warning / skipped-file(f,…)` + `continue`；§3.3 第 8 条；§3.4 行 320"继续其它文件" | **DESIGN_CONFIRMED** ✅ |
| 7 | 甲/乙类严格区分 | §3.3 第 8 条末段 + §3.3 表 285 行 + §3.4 319/320 行：甲类(run_id=None)→整体跳过；乙类(run_id 可解析但 status 不合格)→观测全留、query_eligible=0 | **DESIGN_CONFIRMED** ✅ |

**实码一致性**（`audit_log.py:250-259`，CODE_CONFIRMED）：无 header 且无 meta → `run_id=None`（252）、`status="missing_header"`（259）、`valid_events=[]`（253-254，真实事件行 run_id≠None 与 None 不等 → 全计 corrupted（255））、`event_rows=[]`。故设计"整体跳过、无 event_rows 可入"与实码**完全一致**。

> 注：E-1 项 1 的**行为**由显式应用守卫保证（见 C 节：所谓"主键不接受 NULL"的架构依据不成立，但显式守卫独立成立，故此项行为仍达意）。

---

## 3. B. E-2 逐项核实（T8b 与设计承诺）

| # | E-2 要求 | 落实位置 | 结论 |
|---|---|---|---|
| 1 | 删除"事件行仍入 observations"不可满足断言 | T8b 已改写（437）；§8.10 明示"与此前 N4 勘误‘事件行仍入 observations’的表述不同"；N4 修正 §1.2 1 | **DESIGN_CONFIRMED** ✅ |
| 2 | T8b 验证 run_id=None 跳过持久化 | §6 T8b：断言 `crawl_runs` 无该 run 行、`observations` 无对应行 | **TEST_DEFINED** ✅ |
| 3 | 不产生 NULL run_id 或无 FK 观测 | T8b"无 NULL run_id 入库（主键不冲突）"、"无对应行（不产生无 FK 观测）"；`observations.run_id NOT NULL REFERENCES crawl_runs(run_id)` | **TEST_DEFINED + DESIGN_CONFIRMED** ✅（行为由守卫保证；"（主键不冲突）"措辞见 C 节修正） |
| 4 | 其它正常 run 仍完成重建 | T8b"同目录其它正常 run 仍完成重建（不因该文件失败）"；§3.1 step 2 `continue` | **TEST_DEFINED** ✅ |
| 5 | warning / skipped-file 诊断 | T8b"产生 warning / skipped-file 诊断"；§3.1 step 2 | **TEST_DEFINED** ✅ |
| 6 | 不暗示被跳过事件行已存 observations | T8b 末句"不得暗示被跳过的事件行已存入 observations"；§8.10 | **DESIGN_CONFIRMED + TEST_DEFINED** ✅ |

**跨章节一致（E-2 要求核对 §3.1/§3.3/§3.4/T2a/T8b/§8.10/§11）**：
- §3.1 step 2（223-226）↔ §3.3 表 285 ↔ §3.4 320 行：三处均"整体跳过持久化、warning、继续"，一致 ✅
- 甲/乙区分在 §3.3 第 8 条末段、§3.4 319（乙类 missing_header 有 meta）与 320（甲类 run_id=None）、T8a（乙类）/T8b（甲类）一致 ✅
- T2a（427）补"例外（E-1）：run_id=None 甲类整体跳过，不属入库承诺范围" ↔ §3.3 表，一致 ✅
- §8.10 第 10 条（478-480）↔ §3.3 第 8 条，一致 ✅
- §11（527+）首部状态与 E-1/E-2 bullet，一致 ✅

> **T8b / T2a 均为 TEST_DEFINED（未执行）**。该断言集在显式守卫下**可满足**。

---

## 4. C. SQLite TEXT PRIMARY KEY 的 NULL 语义 —— 本轮重点（发现缺陷）

### 4.1 实验依据（`sqlite3`，`:memory:`，未落任何文件）

对 §2.2 原样 `crawl_runs` DDL（`run_id TEXT PRIMARY KEY`，普通 ROWID 表）实测：

| 实验 | 结果 | 含义 |
|---|---|---|
| 1. `INSERT ... (run_id=NULL, ...)` | **成功**，无异常；表内出现 `run_id=None` 行 | 普通 ROWID 表中 `TEXT PRIMARY KEY` **不拒绝 NULL** |
| 2. 连续 3 次插入 NULL run_id | **3 次全成功**，3 行共存 | NULL 不受主键唯一约束；**多个 NULL 主键行可共存** |
| 3. `WITHOUT ROWID` + `TEXT PRIMARY KEY` | 插入 NULL → `IntegrityError NOT NULL constraint failed` | 仅 `WITHOUT ROWID` 表 PK 隐式 NOT NULL；当前 DDL **非此形态** |
| 4. 显式 `TEXT PRIMARY KEY NOT NULL` | 插入 NULL → `IntegrityError NOT NULL constraint failed` | 显式 NOT NULL 才真正拒绝 |
| 5. `PRAGMA table_info`（pk 标志=1） | run_id 是主键，但 `notnull`=0 | 主键 ≠ NOT NULL 约束 |

**结论（CODE_CONFIRMED，实证）**：SQLite 文档与实测一致——普通 rowid 表中，非 `INTEGER PRIMARY KEY` 的 `PRIMARY KEY` 列**不隐式 NOT NULL**（NULL 与 NULL 视作互不相同，不触发唯一冲突）。设计文档声称"`TEXT PRIMARY KEY` 为 SQLite 隐式 NOT NULL，不接受 NULL"，**该论断为假**。

### 4.2 对设计的影响

**设计三处依赖此假前提**：
1. §3.3 第 8 条："`crawl_runs.run_id TEXT PRIMARY KEY` 为 SQLite 隐式 NOT NULL，不接受 NULL" —— **假**。
2. §2.2 N1/N4 注（193）"`run_id` 主键不接受 NULL，重建不为其建任何行" —— 前半（主键不接受 NULL）为假，后半（重建不建行）由显式守卫独立成立。
3. N4 修正报告 §1.1 第 2 行"为 PRIMARY KEY，不接受 NULL" —— 假。

**真实安全网**：E-1 的"不建行"实际由 §3.1 step 2 的**显式应用层守卫 `if r.run_id is None: continue`** 提供，与 PK 语义无关。故**当前行为正确、不被此缺陷破坏**。

**但存在实质性缺口**：
- **DDL 层面无任何对 NULL run_id 的拒绝**：若实施时误删/误置该守卫（或未来重构把插入逻辑挪到守卫之前），NULL run_id 将**静默入库**，且 `crawl_runs.run_id` 主键甚至**允许多个 NULL run 行共存**（NULL 互异）——恰是 E-1 明令禁止的"伪 run"与塌缩/串扰场景，DB 层**零防护**。
- **T2b 不覆盖 NULL 拒绝**：T2b 仅验证"单主键 + 三表可执行 + `PRAGMA table_info` 一个主键"，**不验证 NULL 插入失败**（实验证明不会失败）。设计无任何测试断言 NULL run_id 入库被拒。
- **指令 C 判定**：按委托 C 节 "如果 DDL 未显式保证，应判定为设计缺陷，并给出最小修正建议" —— **成立，这是设计缺陷**（尽管主功能不因此阻断）。

### 4.3 影响的严格边界

- **行为正确性**：不受影响（显式守卫已保证 skip/continue/不伪造）。
- **架构/防纵深**：受影响——设计对外陈述的 DB 级约束不存在，实现与文档依据脱节。
- **其它表**：`observations.obs_id`、`events.event_id` 同为 rowid 表 TEXT PK，同样接受 NULL；`obs_id` 由代码恒生成非空（低风险），`events` 投影已用 `event_id IS NOT NULL` 滤波（N3，应用层），故两者风险低于 `crawl_runs.run_id`，但如需一致可一并加 `NOT NULL`（obs_id/event_id 为本审查附带建议，非本轮必改）。
- **阻塞判定**：**不阻断 Phase 1 主路径**（E-1 行为可达且正确）；但**DDL 与文档依据需修正**后才算"闭环"，故结论为 PASS_WITH_CONCERNS 而非 PASS。

---

## 5. 设计章节与测试定义一致性核查

| 项 | 结论 |
|---|---|
| §3.1 / §3.3 / §3.4 / §2.3 / T2a / T8b / §8.10 / §11 的"跳过持久化 + warning + 继续 + 甲/乙区分" | **一致**（DESIGN_CONFIRMED，见 A/B 节逐条） |
| R-1（run_id 权威） | 未变；E-1 在 run_id=None 边界"不建行"，不伪造、不从文件名推断 ✅ |
| R-2（query_eligible） | 未变；E-1 是跳过处置而非新资格态；四态规则不变 ✅ |
| R-3 / R-4 / R-5 / D-1…D-6 / N1 / N2 / N3 | 均未变（N4 修正 §6 逐项核对一致）✅ |
| 三表架构 / 幂等 / temp+os.replace / Phase 1 范围 | 未变 ✅ |
| **SQLite PK NULL 语义 vs 文档陈述** | **不一致（缺陷）**——文档称"隐式 NOT NULL"为假，实测接受 NULL |

---

## 6. 证据分级汇总

- **CODE_CONFIRMED**：`replay()` run_id=None / valid_events 判空 / status=missing_header（`audit_log.py:252-259`）；SQLite TEXT PK 接收 NULL（本审查 `:memory:` 实测）。
- **DESIGN_CONFIRMED**：E-1 十原则、E-2 八要求的**行为**层（skip/continue/不伪造/不从文件名/不改 replay/记录 warning/甲乙区分）在 §3.1/§3.3/§3.4/§2.3/§8.10 全部落实，且跨章节一致。
- **TEST_DEFINED**：T8b（改写后）、T2a（例外注）、T2b（单主键）均有定义，但 **Phase 1 未实施、均 UNVERIFIED**（`import sqlite3` 全仓为空可证）；**T2b 不测试 NULL 拒绝**。
- **INFERENCE**：多 NULL PK 行共存（由 SQLite 的 NULL 唯一语义 + 实验 2 论证，可靠）。
- **UNVERIFIED**：本环境对真实 Windows T18；E-1 可达性（如实为实际不可达——真实文件恒有 header，I1）。

---

## 7. 问题清单（仅本轮 E-1/E-2 相关）

| # | 位置 | 风险 | 是否阻断 | 最小修正建议 |
|---|---|---|---|---|
| C-1 | §3.3 第 8 条、§2.2 注（193）、N4 修正报告 §1.1 第 2 行 | 设计以"TEXT PK 隐式 NOT NULL"为架构依据，实为假；DDL 不拒绝 NULL run_id，且允许多 NULL 主键行共存。若应用守卫被绕过/重构，NULL run 将静默入库、DDL 零防护 | **否**（E-1 行为由 §3.1 显式守卫独立保证，主路径正确） | ① DDL 改 `run_id TEXT PRIMARY KEY NOT NULL`（最小、合法、单主键保持 N1）；② 改写三处错误依据文案为"显式 NOT NULL 拒绝 NULL + 应用守卫兜底"；③ 可选：把 T2b 扩展为"对 NULL run_id 的 INSERT 必须抛异常"，提供 DB 级回归证据 |

> 修正 C-1 后，E-1/E-2 即真正闭环（行为 + 架构依据 + 测试证据三对齐）。不修正时主功能仍正确，但"闭环"缺 DB 层保证与实证。

---

## 8. 最终结论

> **PASS_WITH_CONCERNS**

- **E-1 / E-2 行为层：已闭环**。十原则 / 八要求全部落到设计正文并与 `replay()` 实码一致；甲/乙类严格区分；跨章节语义一致；T8b 改写后为可满足的 TEST_DEFINED。
- **SQLite TEXT PRIMARY KEY NULL 语义：发现设计缺陷（C-1）**。文档声称"隐式 NOT NULL"为假（实测接受 NULL 且允许多 NULL 主键行）；当前 DDL **未显式保证**非 NULL；T2b 不验证 NULL 拒绝。按委托 C 节判定为设计缺陷。
- **不阻断**：E-1 的"整体跳过"由 §3.1 显式应用守卫保证，功能正确、可达；缺陷仅是"架构依据错误 + DB 级防纵深缺失"。
- **最小修正**（不实施，仅建议）：`run_id TEXT PRIMARY KEY NOT NULL`；订正三处错误依据文案；可选扩展 T2b 断言 NULL 插入失败。

**严格只读声明**：
- 未修改任何 Python 代码、测试、SQLite 数据库、NDJSON、Frozen Core、Event Schema、adapter、既有 pipeline 或原设计文档（含 `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`，其 SHA 仍为 `79883cee…87ce2`，与委托值一致）。
- 仅使用 `sqlite3.connect(":memory:")` 做只读语义实验，未创建/修改/删除任何仓库文件或数据产物。
- 未开始 Phase 1 实现，未产生任何持久化副作用。
- **唯一新增文件**：`RUNTIME_DATA_LAYER_PHASE1_FINAL_TARGETED_ACCEPTANCE_REVIEW.md`（本报告）。

**完成后停止。不实施 Phase 1，不代实施 C-1 修正。**
