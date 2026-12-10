# Runtime Data Layer — Phase 1 SQLite 设计 N4 最终边界修正报告（E-1 / E-2）

- **对象**: `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（§1.4、§2.2、§3.1、§3.3、§3.4、§6 T8b/T2a、§8.10、§11、首部状态）
- **依据**: `RUNTIME_DATA_LAYER_PHASE1_TARGETED_ERRATA_REVIEW.md`（PASS_WITH_CONCERNS，问题 E-1/E-2）
- **只读核实代码**: `chordin_event_crawler/pipeline/audit_log.py`（`replay()`）
- **日期**: 2026-11-05
- **结论**: **READY_FOR_FINAL_TARGETED_ACCEPTANCE**
- **严格权限**: 仅修改设计文档 + 新增本报告；零代码 / 零测试 / 零数据 / 零 Frozen Core 改动；未开始 Phase 1 实现。

---

## 1. E-1 / E-2 处理情况

### 1.1 E-1：`run_id=None` 的处理 —— 已落实

对 `missing_header` 且无 meta（`replay().run_id=None`）的文件，设计改为**整体跳过持久化**。逐条对照 E-1 原则：

| E-1 原则 | 设计落实 | 落点 |
|---|---|---|
| 1. `crawl_runs.run_id` 为 PRIMARY KEY，不接受 NULL | 明确 `run_id TEXT PRIMARY KEY`（SQLite 隐式 NOT NULL），NULL 无法建行 | §2.2、§3.3 第 8 条 |
| 2. 对 `replay().run_id=None` 文件不创建 crawl_runs 记录 | §3.1 step 2 `if r.run_id is None: … continue`，不 insert | §3.1、§3.3 第 8 条、§3.4、T8b |
| 3. 不创建对应 observations 记录 | `event_rows=[]`（replay 内已计 corrupted）故无行可入；且 `observations.run_id NOT NULL REFERENCES crawl_runs(run_id)` 外键亦无法满足 | §3.3 第 8 条、T8b |
| 4. 不创建 events 投影 | 甲类整体跳过，其后不进入 step 3 收敛（events 投影仅来自已入库的 query_eligible=1 观测） | §3.3 第 8 条、§8.10、T8b |
| 5. 不生成 UUID 或其它临时 run_id | 显式"不伪造：不生成 UUID 或其它临时 run_id" | §3.3 第 8 条、§3.1 注 |
| 6. 不从文件名推断 run_id | 文件名仅作 `ndjson_path`（文件定位），不作 run_id 值；R-1 不变，`run_id` 权威取 `replay().run_id` | §3.3 第 8 条、§3.5 |
| 7. 不修改 `replay()` / `audit_log.py` | §3.5 原样保留（"不得修改审计 replay()"）；重建复用冻结 `replay()` | §3.5 |
| 8. 原始 NDJSON 保留为唯一权威审计证据 | 显式"原 NDJSON 保留为权威证据……绝不删除/改写原文件"，D-2 不变 | §3.3 第 8 条、§8.10 |
| 9. 记录明确 warning / skipped-file 诊断 | `record warning / skipped-file(f, reason="run_id=None …")`，诊断信息不中断重建 | §3.1、§3.3 第 8 条、T8b |
| 10. 单个异常文件不致整体重建失败 | `continue` 后继续处理后续文件；其余正常 run 仍完成 | §3.1、§3.4、T8b |

**甲类 / 乙类严格区分**（E-1 末项）：§3.3 第 8 条明确分两类——
- **甲类——无法解析 run_id（run_id=None，missing_header 且无 meta）**：整体跳过持久化；其事件行在 `replay()` 内已被计 corrupted，**不进入 observations**。
- **乙类——能解析 run_id 但 `audit_status` 不合格**（如 incomplete、或 missing_header 但有 meta 承载 run_id）：`run_id` 非空、`event_rows` 存在，观测**仍无条件进入 observations**，仅 `query_eligible=0` 不进 events 投影。乙类观测证据不因 run 级 source 缺失而丢弃。

二者不再混为一类（§3.3 第 8 条、§3.4 表、§8.10）。

### 1.2 E-2：修正 T8b 与相关设计承诺 —— 已落实

| E-2 要求 | 落实 |
|---|---|
| 1. 删除不可满足的测试预期 | 原 N4 勘误 T8b"事件行仍入 observations"断言已删除；§1.4 E-1/E-2 行、§8.10 第 10 条明示该表述已按 E-1/E-2 修正 |
| 2. T8b 改为验证 `replay().run_id=None` 时跳过 SQLite 持久化 | T8b 标题与断言改为"run_id=None 甲类：跳过持久化"，断言 `crawl_runs` 无该 run 行、`observations` 无对应行 |
| 3. 验证不会产生 NULL run_id | T8b 断言"无 NULL run_id 入库（主键不冲突）" |
| 4. 验证不会产生无 FK 的 observations | T8b 断言"`observations` 无对应行（不产生无 FK 观测）"（`run_id NOT NULL REFERENCES crawl_runs` 无法满足） |
| 5. 验证其他正常 run 仍能完成重建 | T8b 断言"同目录其它正常 run 仍完成重建（不因该文件失败）" |
| 6. 明确 warning / skipped-file 诊断 | T8b 断言"产生 warning / skipped-file 诊断"；§3.1 step 2 落实 |
| 7. 同步检查 §3.3、§8.10 和相关章节 | §3.3 第 8 条、§8.10 第 10 条、§3.4 表、§3.1 注、§2.2 N4 注、§1.4 修订记录、§2.3 source 行、T2a 例外注明、§11 结论全部同步 |
| 8. 不得暗示被跳过事件行已保存到 observations | T8b 末尾"断言不得暗示被跳过的事件行已存入 observations（其 replay 内已计 corrupted，无 event_rows 可入）"；§8.10 明确"不进入 observations" |

---

## 2. 修改前后 SHA-256

| 版本 | SHA-256 |
|---|---|
| E-1/E-2 修正前（即 N1–N4 勘误后版本，`cc9de825…`，目标审查 PASS_WITH_CONCERNS 引用） | `cc9de825a104f5ce75586ea9c8adbaebe0ffe5bddd7395360619bc62f47da5be` |
| E-1/E-2 修正后（本次落实，含 §11 结论/首部状态对齐） | `79883cee14fdbc2a680732b3c712ac75655df816b799f875839f886d05087ce2` |

仓库根目录核实：`C:\Users\98593\Documents\Chordins\chordin_event_crawler`。目标文档为该修改对象；本报告为本次唯一新增文件。

---

## 3. 具体章节位置（设计文档蓝点）

| 章节 | 位置 | 内容 |
|---|---|---|
| §1.4 修订记录 | E-1/E-2 行 | N4 最终边界修正说明（删除不可满足断言、改写 T8b、同步 §3.3/§8.10/§3.4/§3.1） |
| §2.2 crawl_runs 注 | N4（含 E-1/E-2） | `source` 可空；`run_id=None` 文件整体跳过、`run_id` 主键不接受 NULL、不伪造 run_id（T8b 验证） |
| §2.3 字段来源矩阵 | `crawl_runs.source` 行 | 注明 `run_id=None` 的文件整体跳过，不产生 crawl_runs 行（E-1） |
| §3.1 重建流程 | step 2（`if r.run_id is None:` 分支） | 记 warning/skipped-file、`continue`；不建 crawl_runs/observations/events；不伪造、不从文件名推断 |
| §3.1 尾注 | N3/N4 注 | 对 `run_id=None` 文件整体跳过持久化，不会产生 NULL run_id 入库 |
| §3.3 规则表 | missing_header 且无 meta 行 | 全部事件计 corrupted、`query_eligible=false`、观测"否（整体跳过）" |
| §3.3 第 8 条 | E-1/E-2 专条 | run_id 缺失（missing_header 且无 meta）处置：不建行、不伪证、不从文件名推断、不改 replay、NDJSON 权威、warning 诊断、单文件不阻断、甲/乙类区分 |
| §3.3 第 9 条 | N4 | run 级 `source` 可为 NULL（乙类保留观测），不伪造/不从文件名推测 |
| §3.4 错误处理表 | 无 header 且无 meta 行 | 甲类整体跳过持久化、记 warning/skipped-file、继续其它文件 |
| §6 T2a | query_eligible 规则 | 注明 E-1 例外：run_id=None 甲类整体跳过持久化，不属"入库"承诺范围 |
| §6 T8b | run_id=None 甲类 | 跳过持久化验证（详见 §5 测试矩阵） |
| §8.10 第 10 条 | N4/E-1 | run_id=None 文件整体跳过持久化；明示"与此前 N4 勘误"事件行仍入 observations"的表述不同，已按 E-1/E-2 修正"；其事件行不计 observations，仅 warning 诊断，NDJSON 保留 |
| 首部状态 / §11 结论 | 状态行 | 由 `READY_FOR_FINAL_ACCEPTANCE_REVIEW` 更新为 `READY_FOR_FINAL_TARGETED_ACCEPTANCE`；§11 增 E-1/E-2 边界修正 bullet |

---

## 4. audit_log.py 对应代码证据

`chordin_event_crawler/pipeline/audit_log.py`（只读核实，未改动）：

```python
# audit_log.py:250-259  (replay())
header = headers[0] if headers else None          # 无 header → None
meta   = metas[-1] if metas else None             # 无 meta → None
run_id = header.get("run_id") if header else (meta.get("run_id") if meta else None)
                                                  # header 与 meta 均缺 → run_id = None  (line 252)
valid_events = [r for r in events if r.get("run_id") == run_id and
                isinstance(r.get("seq"), int) and isinstance(r.get("event_json"), dict)]
                                                  # 真实事件行 run_id≠None → 与 None 不等 → 全被滤除 (line 253-254)
corrupted_lines += len(events) - len(valid_events) # 全部事件计 corrupted (line 255)
valid_events.sort(key=lambda r: r["seq"])
return { "run_id": run_id,
         "status": "incomplete" if header and not meta else ("complete" if meta else "missing_header"),
         ...,
         "event_rows": valid_events, ... }        # event_rows = [] （line 257-265）
```

**CODE_CONFIRMED 结论**（与设计 E-1/E-2 完全一致）：
1. `header=None` 且 `meta=None` → `replay().run_id=None`（`audit_log.py:252`）。
2. `status = "missing_header"`（`audit_log.py:259`：header falsy → 落入 `else ("complete" if meta else "missing_header")`，meta None → `missing_header`）。
3. 真实 audit 事件行均带自身 uuid 的 `run_id`，与 `None` 不等 → `valid_events=[]`（`audit_log.py:253-254`），所有事件行计 corrupted（`audit_log.py:255`），`event_rows=[]`、`events=[]`。

因此设计"整体跳过持久化、无 event_rows 可入、事件行在 replay 内已计 corrupted、不发生 NULL run_id 入库"与实码一致；原 N4 勘误"事件行仍入 observations"确实不可满足，予以删除改写。

**未修改** `audit_log.py` / `replay()`（§3.5 不变，仍复用冻结 `replay()` 为输入）。

---

## 5. 测试矩阵修改

| 测试 | 变更 | 要点 |
|---|---|---|
| **T8b** | **改写** | 由"missing_header 且无 meta → `crawl_runs.source IS NULL`、事件仍入 observations"改为"**run_id=None 甲类：跳过持久化**"：构造 header/meta 均缺、含真实事件行的 NDJSON（`replay().run_id=None`，事件行全计 corrupted、`event_rows=[]`）⇒ `crawl_runs` 无该 run 行；`observations` 无对应行（不产生无 FK 观测）；**无 NULL run_id 入库**（主键不冲突）；不生成临时 run_id、不从文件名推断；产生 warning/skipped-file 诊断；同目录其它正常 run 仍完成重建。断言不得暗示被跳过事件行已存入 observations |
| **T2a** | **补充例外说明** | 在"观测行在 run_id 可解析时全部无条件入库"后注明 E-1 例外：missing_header 且无 meta 的 `run_id=None` 甲类文件整体跳过持久化（不产生 crawl_runs/observations 行），不属"入库"承诺范围 |
| 其余 T1–T18 | 不变 | N1/N2/N3/N4（E-1/E-2 之外部分）已覆盖 T2b(DDL 单 PK)、T5(序列化)、T9a(NULL event_id 不塌缩)、T8/T8a(incomplete / missing_header 乙类) |

> 新增/改写测试均标注验证等级为**单元**，未写成已执行（Phase 1 未实施）。T8b 等级保持单元，与 E-1 单一文件不使整体重建失败的可离线断言一致。

---

## 6. 全局检查（本次未改变任何已定案）

| 项 | 结论 |
|---|---|
| R-1（run_id 权威） | ✅ 未变：`run_id` 仍取 `replay().run_id`（§3.5）；E-1 恰在 run_id=None 的边界上"不建行"而非伪造，主路径不受影响 |
| R-2（audit_status / query_eligible 分离） | ✅ 未变：E-1 是 run_id 缺失的**跳过**处置，非新资格态；query_eligible 四态规则不变 |
| R-3（`(observed_at, run_id, seq)` 三元收敛） | ✅ 未变 |
| R-4（temp + os.replace） | ✅ 未动 |
| R-5（append hole 声明） | ✅ 未动 |
| D-1…D-6 | ✅ 全部未动（rebuilt_at 元数据 / NDJSON 权威 / 必要查询字段 / 来源消失不删 / Phase1 范围 / 手动 CLI） |
| N1（crawl_runs 单主键） | ✅ 未动（§2.2 DDL 保持单 `run_id TEXT PRIMARY KEY`） |
| N2（event_json 与 hash 序列化一致） | ✅ 未动（§3.6、T5） |
| N3（event_id=None 处理） | ✅ 未动（`AND o.event_id IS NOT NULL`、T9a；E-1/E-2 与 event_id 维度正交） |
| 三表架构 | ✅ crawl_runs / observations / events 职责不变（source 可空为既有 N4 变化，已保留） |
| query_eligible 规则 | ✅ 未变（仅 T8b/T2a 措辞对齐甲/乙类区分） |
| event_id=None 的处理 | ✅ 未变（N3） |
| 确定性排序 | ✅ 未变（R-3 三元总序；跳过 run_id=None 文件本身确定） |
| 重建幂等 | ✅ 未变（DELETE→重插；跳过行为确定可重放） |
| temp DB + os.replace | ✅ 未动（§4） |
| Phase 1 范围 | ✅ 未新增模块/功能；本次仅设计文档文案修正 + 一个测试定义改写，无新增实现承诺 |

**结论**：E-1/E-2 是 run_id=None 边界的最小处置修正，未波及任何其他 R/D/N/架构/范围决策。

---

## 7. 未解决问题

- **E-1 可达性为实际不可达（如实记录，非缺陷）**：真实 audit 文件恒有 header（I1：header 先于任何网络 I/O 落盘并 fsync，`audit_log.py:212-223,207-210`）；"header 与 meta 同时缺失"是文件两端均被截断的极端损坏产物，实际不可达。设计仍显式处理以保证重建不因单个异常文件抛错、且不把不可满足断言写进验收。
- **甲类文件无有效查询投影入口**：其事件行在 `replay()` 内已被计 corrupted，故不进入 observations；日后如要恢复此类极端损坏文件的观测，需先修复/补全 NDJSON 本身（NDJSON 为唯一权威证据），非 Phase 1 职责 —— 已知限制（§8.10）。
- 既定遗留不变：append hole（R-5）、输入集完整不可证明、T14–T18 执行验证待 Phase 1 实施后执行、`event_id IS NULL` 需后续身份阶段补全（N3）。

---

## 8. 零代码 / 零测试 / 零数据 / 零 Frozen Core 改动声明

本次仅：
1. **修改** `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（SHA 变更见 §2；改动为 §3 所列设计章节的 E-1/E-2 边界修正确认 + §11 结论/首部状态对齐）；
2. **新增** 本报告 `RUNTIME_DATA_LAYER_PHASE1_N4_FINAL_CORRECTION_REPORT.md`（本次唯一新增文件）。

**未修改**任何 Python 代码、任何测试代码、任何 SQLite 数据库 / NDJSON 数据文件、Frozen Core 7 件、Event Schema、任何 adapter、任何既有 pipeline / 既有验收报告 / 既有历史设计文档。**未创建任何数据库或数据产物。未开始 Phase 1 实现。**

---

## 9. 最终状态

> **READY_FOR_FINAL_TARGETED_ACCEPTANCE**

E-1（run_id=None 整体跳过持久化，10 条原则）与 E-2（T8b 改写 + 相关章节同步，8 条要求）已全部落实到设计正文、DDL、重建流程、run 资格规则、错误处理、测试矩阵与已知限制，并与 `audit_log.py` 实码逐条核对一致（CODE_CONFIRMED）。全局检查确认 R-1…R-5、D-1…D-6、N1…N3、三表架构、query_eligible 规则、event_id=None 处理、确定性、幂等性、temp+os.replace、Phase 1 范围均未改变。

施工仍可按 §9 S1–S6 进行（仅新增 `pipeline/sqlite_store.py`、`scripts/rebuild_sqlite.py`、`tests/test_v18_phase1_sqlite_rebuild.py`）。

**本次仍不授权实现。完成后停止。**
