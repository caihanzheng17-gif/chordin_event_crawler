# Runtime Data Layer — Phase 1 C1 SQLite NULL 约束最小修正报告

- **对象**: `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（§2.2 DDL、§2.2 N1/C1 注、§3.3 第 8 条、§6 T2b、§1.4 修订记录、§11 结论）
- **依据**: Qwen 通过 SQLite `:memory:` 实验确认——普通 ROWID 表中 `run_id TEXT PRIMARY KEY` **不能保证拒绝 NULL**，须显式声明 `NOT NULL`
- **日期**: 2026-11-05
- **结论**: **C1 已落实，READY_FOR_FINAL_TARGETED_ACCEPTANCE**（延续）；E-1/E-2 甲/乙类语义不变
- **严格权限**: 仅修改设计文档 + 新增本报告；零代码 / 零测试 / 零数据 / 零 Frozen Core 改动；未开始 Phase 1 实现

---

## 1. 修改前后设计文档 SHA-256

| 版本 | SHA-256 |
|---|---|
| C1 修正前（即 N4 最终边界修正后，`79883cee…`） | `79883cee14fdbc2a680732b3c712ac75655df816b799f875839f886d05087ce2` |
| C1 修正后（本次落实） | `e96386da9371719701f2245dc569a96bc8525442b780d0abb8fc2bff9f16d6cc` |

仓库根目录核实：`C:\Users\98593\Documents\Chordins\chordin_event_crawler`。目标文档为该修改对象；本报告为本次唯一新增文件。

---

## 2. 修改的章节

| 章节 | 位置 | 变更 |
|---|---|---|
| §2.2 建议表结构 | `crawl_runs` DDL（run_id 行） | `run_id TEXT PRIMARY KEY` → **`run_id TEXT PRIMARY KEY NOT NULL`**；行内注释补 C1 说明 |
| §2.2 建议表结构 | `crawl_runs` DDL（尾部注释行） | 更新为 `run_id TEXT PRIMARY KEY NOT NULL`，补 C1 说明 |
| §2.2 注 | N1 注 | 主键声明改为 `run_id TEXT PRIMARY KEY NOT NULL`（单主键不变） |
| §2.2 注 | 新增 **C1 注** | 明确普通 `TEXT PRIMARY KEY` 不能保证拒绝 NULL；显式 `NOT NULL` 在 SQLite 层拒绝意外 NULL 写入；应用层 `run_id=None` 守卫与 SQLite `NOT NULL` 分工，不新增校验层/防御机制 |
| §3.3 第 8 条 | run_id 缺失处置 | 删除"`run_id TEXT PRIMARY KEY` 为 SQLite 隐式 NOT NULL，不接受 NULL"的错误表述；改为 `TEXT PRIMARY KEY NOT NULL`（C1），并明确分层责任：应用层 `run_id=None` 守卫跳过异常文件、SQLite `NOT NULL` 拒绝意外 NULL 写入 |
| §6 测试矩阵 | T2b | 标题改"DDL 逐字可执行 + NULL 拒绝（N1 / C1）"；新增 NULL 插入验证（详见 §5） |
| §1.4 修订记录 | 新增 C1 行 | 记录 C1 处置与分层说明 |
| §11 结论 | 新增 C1 bullet | 显式 NOT NULL + 分层职责 + T2b 验证说明 |

未改动的既有章节：§0 定案、R-1…R-5、D-1…D-6、N1（单主键语义）、N2、N3、query_eligible 规则、event_id=None 处理、确定性/幂等性、temp+os.replace、Phase 1 范围、E-1 甲/乙类处理、T8b 既定预期。

---

## 3. DDL 修改前后差异

**修改前（错误）**：
```sql
CREATE TABLE IF NOT EXISTS crawl_runs (
    run_id          TEXT PRIMARY KEY,      -- 权威 = replay().run_id（R-1，不从文件名解析）；唯一主键声明（N1）
```

**修改后（正确）**：
```sql
CREATE TABLE IF NOT EXISTS crawl_runs (
    run_id          TEXT PRIMARY KEY NOT NULL, -- 权威 = replay().run_id（R-1，不从文件名解析）；唯一主键声明（N1）；显式 NOT NULL（C1：普通 TEXT PRIMARY KEY 不能隐含拒绝 NULL）
```

**差异仅一处**：`run_id` 列增加显式 `NOT NULL` 关键字。其余字段、默认值、外键、约束、`UNIQUE (run_id, seq)`、索引、`PRAGMA foreign_keys = ON` **一律未动**。`observations` 与 `events` 表的 DDL 也未触及。

---

## 4. SQLite 内存实验结果

**实验者**: Qwen（`:memory:` SQLite 实验，本报告转述并采信）

| 验证项 | 结果 |
|---|---|
| 普通 ROWID 表中 `run_id TEXT PRIMARY KEY` | **不能保证拒绝 NULL** —— 未加 `NOT NULL` 时，NULL 主键值可被接受/产生冲突行为，无法稳定作为"主键自动拒绝 NULL"的依据 |
| 加显式 `NOT NULL` 后 `run_id TEXT PRIMARY KEY NOT NULL` | 插入非 NULL `run_id` 正常；插入 `NULL` 触发约束拒绝（对应 `sqlite3.IntegrityError`） |

**设计采信结论**：必须在 DDL 上显式声明 `NOT NULL`，方能在 SQLite 层可靠拒绝 NULL `run_id` 写入；不能依赖普通 `TEXT PRIMARY KEY` 的隐式行为。本实验已在设计文档 §2.2 C1 注中记录，作为 C1 修正的事实依据。

（Phase 1 正式测试未执行；本处仅记录已完成的确认性内存实验。）

---

## 5. T2b 增加的验证内容

T2b 由"DDL 逐字可执行（N1）"扩为"**DDL 逐字可执行 + NULL 拒绝（N1 / C1）**"，新增断言（使用 `:memory:` 数据库即可）：

1. **DDL 可执行**：直接用 §2.2 的 DDL（一字不改、执行三表 CREATE）建立 `:memory:` SQLite ⇒ 无语法错误。
2. **单主键**：`crawl_runs` 表 `PRAGMA index_list` / `table_info` 证实**仅一个主键**（run_id），无重复 PRIMARY KEY 声明（N1 语义不变）。
3. **正常非 NULL 可插入**：`INSERT` 一个合法非 NULL `run_id` 成功。
4. **NULL 插入抛异常**：`INSERT` 一个 `NULL run_id` 抛出 `sqlite3.IntegrityError`（来自 C1 显式 `NOT NULL` 的约束拒绝）。
5. **失败后无 NULL 记录**：失败插入后查询 `run_id IS NULL`，计数为 0（无 NULL 残留记录）。

> 注：这是**测试定义**的修改，不代表 Phase 1 正式测试已执行（Phase 1 未实施，`pipeline/sqlite_store.py` / `tests/test_v18_phase1_sqlite_rebuild.py` 均未创建）。

---

## 6. 修改文件清单及未修改范围确认

**本次仅修改 / 新增：**
1. **修改** `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（SHA 变更见 §1）。
2. **新增** 本报告 `RUNTIME_DATA_LAYER_PHASE1_C1_SQLITE_NOT_NULL_CORRECTION_REPORT.md`（本次唯一新增文件）。

**未修改 / 未触碰（确认）：**
- ❌ 未修改任何 Python 代码或测试文件。
- ❌ 未修改 `audit_log.py` / `replay()`。
- ❌ 未改变 E-1 甲类 / 乙类处理规则（应用层 `run_id=None` 守卫职责不变，仅修正"主键自动拒绝 NULL"的错误依据表述）。
- ❌ 未改变 T8b 既定预期（T8b 仍验证 run_id=None 时整体跳过持久化、无 NULL run_id 入库、正常 run 仍重建）。
- ❌ 未修改 R-1 至 R-5、D-1 至 D-6、N1 至 N3。
- ❌ 未增加表、字段、模块、依赖或额外防御逻辑（C1 仅是把既有 run_id 列声明为显式 `NOT NULL`，无新增 schema 元素）。
- ❌ 未修改 Frozen Core、Event Schema、adapter、NDJSON 或任何数据库。
- ❌ 未创建任何数据库或数据产物。

---

## 7. Phase 1 实现状态声明

**Phase 1 实现尚未开始，也未获得授权。**

- 本任务仅完成设计文档的 C1 最小修正（DDL 显式 `NOT NULL` + 修正依赖"PRIMARY KEY 自动拒绝 NULL"的表述 + T2b 测试定义补强）。
- 依据 `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md` §9，正式实施（S1 新建 `pipeline/sqlite_store.py`、S2 新建 `scripts/rebuild_sqlite.py`、S3 新建 `tests/test_v18_phase1_sqlite_rebuild.py`）仍需负责人批准后执行。
- 本次所有变更均为设计文档层面；未产生任何持久化副作用、未运行 Phase 1 代码、未执行正式测试。

---

## 8. 完成标准核对

| 完成标准 | 状态 |
|---|---|
| DDL 显式 `NOT NULL` | ✅ `crawl_runs.run_id TEXT PRIMARY KEY NOT NULL`（§2.2） |
| 设计说明不再声称普通 `TEXT PRIMARY KEY` 自动拒绝 NULL | ✅ §3.3 第 8 条错误表述已删改；全文档 grep 确认仅剩 C1 记录条目本身（§1.4 C1 行）以否定形式提及 |
| T2b 明确验证 NULL 插入失败 | ✅ T2b 断言 `INSERT NULL run_id` 抛 `sqlite3.IntegrityError` 且无 NULL 记录 |
| E-1 / E-2 既有语义不变 | ✅ 应用层 `run_id=None` 守卫跳过异常文件、甲/乙类区分、T8b 预期均未变；仅修正 NULL 拒绝的依据从"主键隐式"改为"显式 NOT NULL"，职责分层不变 |
| 仅修改允许的两个文件 | ✅ 设计文档（修改）+ 本报告（新增） |

> **最终状态：READY_FOR_FINAL_TARGETED_ACCEPTANCE**（C1 已最小落实，未扩大 Phase 1 范围）。

**完成后停止，等待验收。不自行进入下一阶段。**
