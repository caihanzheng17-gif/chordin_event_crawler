# Runtime Data Layer — Phase 1 C-1 Final Targeted Review

- **任务**: 对 C-1（`crawl_runs.run_id` 显式 `NOT NULL`）最小修正的最终定点验收（只读）
- **日期**: 2026-11-05
- **审查对象**:
  1. `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（SHA-256 `e96386da9371719701f2245dc569a96bc8525442b780d0abb8fc2bff9f16d6cc`）
  2. `RUNTIME_DATA_LAYER_PHASE1_C1_SQLITE_NOT_NULL_CORRECTION_REPORT.md`
  3. `chordin_event_crawler/pipeline/audit_log.py`（只读参考）
- **只读执行**: 使用 `sqlite3.connect(":memory:")` 对 §2.2 更新后的 DDL 做逐字验证（未创建/修改任何仓库文件或数据产物）
- **本报告为唯一新增文件**

---

## 审查对象 SHA-256

| 文件 | SHA-256 | 核对 |
|---|---|---|
| `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md` | `e96386da9371719701f2245dc569a96bc8525442b780d0abb8fc2bff9f16d6cc` | ✅ 与委托预期前缀 `e96386da…` 一致（完整值已核对） |
| `RUNTIME_DATA_LAYER_PHASE1_C1_SQLITE_NOT_NULL_CORRECTION_REPORT.md` | — | ✅ 已读 |

仓库根目录确认：`C:\Users\98593\Documents\Chordins\chordin_event_crawler`。`import sqlite3` 全仓为空 → Phase 1 未实施；C-1 改动为纯设计文档层面。

---

## 结论总览

> **PASS**

C-1 修正**闭环**：DDL 已显式 `TEXT PRIMARY KEY NOT NULL`（经 `:memory:` 逐字实测 5 项全 PASS）；T2b 已完整定义 NULL 拒绝验证；E-1/E-2 甲/乙类与 T8b 语义不变；N1–N3 未动；错误依据表述已清除；修改范围未要求/暗示改动任何生产代码、测试、Frozen Core 或 Event Schema。

**明确建议：进入 Phase 1 实现授权（§9 S1–S6）**。

---

## A. DDL 检查结果 —— PASS（`CODE_CONFIRMED`，`:memory:` 实测）

对 §2.2 原样更新后 DDL（`run_id TEXT PRIMARY KEY NOT NULL`，普通 ROWID 表）逐字执行：

| 验证项 | 结果 | 证据 |
|---|---|---|
| `crawl_runs.run_id` 为 `TEXT PRIMARY KEY NOT NULL` | ✅ | 设计行 130；`PRAGMA table_info` 显示 `run_id` 的 `notnull=1`（显式 NOT NULL 已生效） |
| 未意外修改其它列/约束 | ✅ | 差异仅 `run_id` 行加 `NOT NULL`（§2.2 行 130 vs 原 129）；`source`/`ndjson_path`/`audit_status`/`query_eligible`/`rebuilt_at`/`UNIQUE(run_id,seq)`/索引/外键/`PRAGMA foreign_keys` 均未动；`observations`、`events` 表 DDL 未触及 |
| DDL 在 `:memory:` 正常执行 | ✅ | 三表 `CREATE` 无语法错误 |
| 普通非 NULL run_id 可插入 | ✅ | `INSERT run_id='abc123'` 成功，无异常 |
| NULL run_id 插入抛 `sqlite3.IntegrityError` | ✅ | `INSERT run_id=NULL` → `sqlite3.IntegrityError: NOT NULL constraint failed: crawl_runs.run_id` |
| 失败后无 NULL 记录 | ✅ | 失败后 `SELECT COUNT(*) WHERE run_id IS NULL` = 0 |

**对照修正前（已证实缺陷）**：普通 ROWID 表中 `TEXT PRIMARY KEY`（无 NOT NULL）插入 NULL **成功**且允许多 NULL 主键行共存；本修正后经显式 `NOT NULL` 从 SQLite 层可靠拒绝。缺陷根源与修正在此闭环，且修正方式是委托要求的"最小修正"（单关键字），未扩大 schema 改动。

---

## B. T2b 检查结果

- **TEST_DEFINED（设计文档已写入测试定义）**：§6 T2b（行 430）标题已改为"DDL 逐字可执行 + NULL 拒绝（N1 / C1）"，断言覆盖：
  1. 三表 DDL 一字不改建 `:memory:` 无语法错误；
  2. `PRAGMA index_list`/`table_info` 证实仅一个主键（N1 语义不变）；
  3. 正常非 NULL `run_id` 可插入；
  4. `INSERT NULL run_id` 抛 `sqlite3.IntegrityError`；
  5. 失败插入后 `run_id IS NULL` 计数为 0。
- **NOT TEST_CONFIRMED**：T2b 为**定义**，Phase 1 正式测试（`tests/test_v18_phase1_sqlite_rebuild.py`）尚未实现/执行。设计行 430 亦明确"此项验证的是 C1 显式 NOT NULL 的 SQLite 层拒绝行为，使用 `:memory:` 即可，不代表已执行 Phase 1 正式测试"——分级正确，未虚称。
- **独立佐证（非 Phase 1 测试）**：审查者本次自行在 `:memory:` 对更新后 DDL 执行 5 项验证，全部 PASS（见 A 节），证明 T2b 的目标行为（NULL → IntegrityError、无残留）在真实 SQLite 中成立，测试定义**可满足**。

---

## C. 语义一致性 —— PASS

| 检查项 | 结论 |
|---|---|
| 1. §3.1 / §3.3 / §3.4 的 E-1 甲类、乙类规则未改变 | ✅ §3.1 step 2 `if r.run_id is None: continue`（行 225）不变；§3.3 第 8 条甲（run_id=None 整体跳过）／乙（可解析 run_id 但 status 不合格→观测全留、query_eligible=0）区分不变；§3.4 行 322 甲类整体跳过、行 321 乙类入库不变 |
| 2. T8b 仍为 run_id=None 时整体跳过三表持久化 | ✅ §6 T8b（行 439）断言不变：`crawl_runs` 无该 run 行、`observations` 无对应行、无 NULL run_id、记 warning、其它 run 完成重建、不暗示事件行入 observations |
| 3. §2.2 / §3.3 / T2b 对 NOT NULL 解释一致 | ✅ §2.2 C1 注（行 194）、§3.3 第 8 条（行 303）、T2b（行 430）、§11（行 541）四处在"普通 TEXT PK 不隐式 NOT NULL → 显式 NOT NULL"+"应用守卫跳过异常文件、SQLite NOT NULL 拒绝意外写入、二者分工不新增校验层"上完全一致 |
| 4. N1–N3 既有结论未被意外改变 | ✅ N1（单主键）保持：`PRAGMA table_info` 实测仅 `run_id` 一个 pk；N2（§3.6、T5 序列化）未改；N3（event_id=None、`AND o.event_id IS NOT NULL`、T9a）未改；C1 报告 §6 明确未触碰 R-1…R-5、D-1…D-6、N1…N3 |
| 5. §1.4、§11 的 C1 修正记录准确 | ✅ §1.4 C1 行（106）与 §11 C1 bullet（541）如实记录：改 `TEXT PRIMARY KEY NOT NULL`、删错误"主键自动拒绝 NULL"表述、分层职责、T2b 验证、E-1 甲/乙类与 T8b 语义不变 |

**错误表述清理确认**：全文档 `grep "隐式 NOT NULL"` 对 run_id 的误称**无残留**（仅 §1.4/§11 以"不隐含/不隐含拒绝"的否定形式正确陈述）。§3.3 第 8 条已改为事实正确的 C1 分层表述。

---

## D. 修改范围 —— PASS

- C-1 修正**仅**：改设计文档 DDL（`run_id` 加 `NOT NULL`）、§2.2/§3.3/§6/§1.4/§11 文案、T2b 测试定义。
- **未要求/暗示修改**任何现有生产代码、测试代码、Frozen Core、Event Schema、adapter、pipeline、NDJSON 或数据库。重建仍复用冻结 `replay()`（§3.5），零既有代码改动。
- 全仓 `import sqlite3` 为空，Phase 1 三个新文件（`sqlite_store.py`／`rebuild_sqlite.py`／测试）均未创建，实施未开始。

---

## 证据分级

- **CODE_CONFIRMED**：DDL 逐字执行于 `:memory:`——5 项（可执行 / 单主键 / 非 NULL 可插 / NULL 抛 IntegrityError / 无 NULL 残留）全部实测 PASS；`PRAGMA table_info` 证 `run_id` notnull=1。
- **DESIGN_CONFIRMED**：§2.2 C1 注、§3.3 第 8 条、§6 T2b、§1.4、§11 对 C1 显式 NOT NULL 与分层职责陈述一致；E-1/E-2 语义未变。
- **TEST_DEFINED**：T2b 已完整定义 NULL 拒绝验证（含 IntegrityError + 无 NULL 残留）。
- **TEST_CONFIRMED**：**不适用**——Phase 1 正式测试未执行（未实施）；审查者 `:memory:` 实验仅证明 T2b 目标行为真实存在，非 Phase 1 测试套件运行。
- **UNVERIFIED**：Phase 1 端到端执行、T14–T18 运行验证、真实 Windows T18（均待实施后，非本轮范围）。

---

## 问题清单

无阻断问题，无阻塞项。

- 本轮未发现 C-1 范围内残留缺陷。所有 A/B/C/D 检查项 PASS。
- 未提出非必要优化建议（委托明确无需；例如不引入 `WITHOUT ROWID`、不新增 CHECK、不对 `observations.obs_id`/`events.event_id` 额外加 NOT NULL——这些超出本轮 C-1 最小修正范围，且现有应用层已各自保证非空/滤波）。

---

## 最终结论

> **PASS**

C-1 最小修正**闭环**：`crawl_runs.run_id` 已显式 `TEXT PRIMARY KEY NOT NULL` 并经 `:memory:` 逐字实测确认（NULL 插入抛 `sqlite3.IntegrityError`、无 NULL 残留）；T2b 测试定义完整覆盖；E-1 甲/乙类与 T8b 语义不变；N1–N3 保持不变；错误"主键隐式 NOT NULL"表述已全部清除；修改范围未要求/暗示改动任何既有代码/测试/数据/Frozen Core/Event Schema。

**建议：进入 Phase 1 实现授权。** 按 §9 S1–S6 实施（仅新增 `pipeline/sqlite_store.py`、`scripts/rebuild_sqlite.py`、`tests/test_v18_phase1_sqlite_rebuild.py`，0 既有改动），并在实施验收阶段执行 T2b/T8b（含 NULL 拒绝）与 T14–T18。

**严格只读声明**：
- 未修改任何 Python 代码、测试、SQLite 数据库、NDJSON、Frozen Core、Event Schema、adapter、既有 pipeline 或原设计文档（设计文档 SHA 仍为 `e96386da…6d6cc`，与委托值一致）。
- 仅使用 `sqlite3.connect(":memory:")` 做只读语义验证，未创建/修改/删除任何仓库文件或数据产物。
- 未开始 Phase 1 实现，未产生任何持久化副作用。
- **唯一新增文件**：`RUNTIME_DATA_LAYER_PHASE1_C1_FINAL_TARGETED_REVIEW.md`（本报告）。

**审查结束。停止。**
