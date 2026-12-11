# Runtime Data Layer V1 — Phase 1 设计修订报告

- **修订对象**: `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`
- **任务性质**: 只读审查基础上的**设计文档修订**（非代码实现）
- **日期**: 2026-11-05
- **结论**: **READY_FOR_FINAL_ACCEPTANCE_REVIEW**

---

## 1. 修改文件及绝对路径

- **修改**: `C:\Users\98593\Documents\Chordins\chordin_event_crawler\RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`
- **新增（本报告）**: `C:\Users\98593\Documents\Chordins\chordin_event_crawler\RUNTIME_DATA_LAYER_PHASE1_DESIGN_REVISION_REPORT.md`

仓库根目录已确认：`C:\Users\98593\Documents\Chordins\chordin_event_crawler`（`.pytest_cache`、`scripts/`、`chordin_event_crawler/`、各设计/验收报告均在其下）。

### SHA-256

| 版本 | SHA-256 |
|---|---|
| 修订前 | `e7b86aee22e82875eb748cda085abf1c7015c0515e9a963e1cd4d5dcf8343400` |
| 修订后 | `09c464a5876d5603985b7568a8102280c7a0a81a16221f35ba2f1073b67d36cd` |

---

## 2. R-1…R-5 逐项处理结果

### R-1：run_id 来源 —— **已修正**
- 原伪代码 `run_id=f.stem.split('-',1)[1]`（从文件名解析）**已删除**。
- 现改为：`run_id = r.run_id`（`audit_log.replay()` 返回的权威行内值，`audit_log.py:252`）；`ndjson_path=f.name` 仅作文件定位，**不参与 run_id 推导**。
- 新增测试 **T1a**：文件名前缀含连字符（如 `n-c-p-a-<run_id>.ndjson`）且文件名后半截与行内 run_id 不同 ⇒ `crawl_runs.run_id` 取行内值，证明不依赖文件名切分。
- 落点：§1.4、§2.2 DDL 注释、§3.1 伪代码、§3.5、T1a、S1。

### R-2：audit_status 与 query_eligible 分离 —— **已落实**
- `crawl_runs` 新增两个独立字段：`audit_status`（=`replay().status`，结构性）+ `query_eligible`（派生布尔）。
- §3.3 规则表完全命中负责人 4 行要求：complete∧0→true；complete∧>0→false；incomplete∧任意→false；missing_header∧任意→false；**四种情况观测行全部无条件入库**。
- `events` 投影仅取 `query_eligible=1` 的 run 的观测（§3.1 step 3、§5）。
- 规则说明第 1–6 条显式覆盖：complete≠观测集完整；损坏行不进入有效投影；不完整/缺 header 不进投影；非合格观测仍留 `observations`（可经 `query_eligible=0` 定位）；不改 `audit_log.py`/`replay()`；`query_eligible=true` 不代表无 append hole。
- 落点：§0 定案表、§2.2 DDL、§2.3、§3.1、§3.3、§5；测试 T2a/T7/T8/T8a/T17。

### R-3：确定性排序（observed_at, run_id, seq）—— **已落实**
- 收敛/排序键统一为 **`(observed_at, run_id, seq)` 三元字典序取最大**（全库总序）。
- §3.2 显式说明同一秒内多 run：`observed_at` 相等 → `run_id` 区分 → `seq` 收尾；与 OS 枚举顺序、SQLite 默认行序解耦。
- 落点：§3.1 step 3、§3.2、§2.3、§10（收敛键子选择）；测试 T9（构造同秒多 run 验证）。

### R-4：故障验证分级 —— **已落实**
- 测试矩阵新增 T14（子进程强制终止）、T15（temp 构建失败/故障注入）、T16（os.replace 失败/故障注入）、T17（半写 NDJSON）、T18（Windows 实际同卷替换）。
- §6 明示**分级声明**：单元 / 故障注入 / 子进程 / 真实 Windows 四级；故障注入与子进程测试**不得**被描述为"已验证真实进程崩溃恢复"；T18 未在当前环境执行则对应恢复项标 **UNVERIFIED（待 Windows 验证）**。
- §4.4 明确 **temp 与目标库同卷**（同目录 `out_db_path.tmp`），并补"重建开头清理遗留 temp"（对应 R-4 清理）。
- §4.3 每行补齐：故障位置、已落盘、恢复、丢观测、重复、暴露不完整、对应测试。
- 落点：§4.3、§4.4、§6、§8.7、S3。

### R-5：events_recorded 与 append hole —— **已落实**
- 设计显式声明：`run_meta.events_emitted` 为**构建数**（`szbo_smoke.py:143` 传 `len(events)`），append 失败（`audit_log.py:159-161`）时实际落盘数可能更小，且内存句柄 `events_recorded`（`audit_log.py:158`）不落盘 —— **无法从 NDJSON 单方面检测 append hole**。
- 处理：**不得**把 `COUNT(observations)==events_emitted` 当 NDJSON 无缺失的硬保证；不一致仅作 **warning / 审计异常**；**不修改冻结 `audit_log.py`**。
- 列为 Phase 1 **已知限制**（§8.4），并绑定 §3.3 规则说明第 6 条。
- 落点：§8.4、§2.2 DDL 注释（events_emitted 标注）、R-2 第 6 条。

---

## 3. D-1…D-6 落实状态

| 决策 | 内容 | 状态 | 落点 |
|---|---|---|---|
| **D-1** | `rebuilt_at` 保留为重建运行元数据，不参与业务内容确定性比较；不要求字节一致 | **DECIDED** | §0、§2.2、§3.2、§8.8、T11 |
| **D-2** | NDJSON 权威观测证据；SQLite 可重建查询投影 | **DECIDED** | §0、§4.1 |
| **D-3** | SQLite 只存必要查询字段，不复制/重写业务逻辑；`is_recommendable` 复用 `recommend.is_recommendable` | **DECIDED** | §0、§2.1、§3.1、§5、T10 |
| **D-4** | 来源消失不触发自动删除/取消；保留历史观测 | **DECIDED** | §0、§5、§3.3 第 4 条 |
| **D-5** | Phase 1 仅 SQLite 存储 + audit 全量重建 | **DECIDED** | §0、§7、§9 |
| **D-6** | 手动 CLI，无调度器 | **DECIDED** | §0、§9 S2、§7 |

§10 已从"需负责人进一步决策"改为"负责人决策落实（DECIDED）"，并保留 5 个设计层已收敛子选择（events 收敛键、source_key 索引 Phase 1 不建、`--verify`、events 不设自增 id、隔离 audit 目录）。

---

## 4. 关键设计决策及对应文档章节

| 决策 | 对应章节 |
|---|---|
| 3 表结构（crawl_runs/observations/events）+ audit_status/query_eligible 字段 | §2.2 |
| run_id 权威来源 = `replay().run_id`（R-1） | §3.1 / §3.5 |
| query_eligible 四态规则表（R-2） | §3.3 |
| 三元收敛总序 (observed_at, run_id, seq)（R-3） | §3.2 |
| temp 同卷 + `os.replace` 原子替换、清理遗留 temp（R-4） | §4.4 |
| 崩溃场景 D1–D7 + 测试映射（R-4） | §4.3 |
| observations 全留（历史保留，D-4）+ events 仅 query 合格投影 | §3.1 / §3.3 / §5 |
| 测试分级（单元/故障注入/子进程/真实 Windows），T1–T18 | §6 |
| append hole 已知限制（R-5） | §8.4 |
| 9 步实施清单（S1–S6 扩展），3 个新文件、0 既有改动 | §9 |

---

## 5. 未解决问题与明确保留的限制

1. **append hole 不可检测（R-5）**：`COUNT(observations)==events_emitted` 不能作无缺失保证，仅警告——**保留为已知限制**（不修冻结 `audit_log.py`）。
2. **输入集完整不可证明**：重建无 manifest，无法察觉被删 NDJSON run——**保留为已知限制**，留待编排层 run 台账。
3. **T18 Windows 实际替换本环境未执行**：相应"真实进程崩溃恢复"声明标 **UNVERIFIED（待 Windows 验证）**，未标 PASS。
4. **`events` Phase 1 仅 `event_id` 收敛，不跨源合并**：范围声明，合并属后续阶段。
5. **写锁/并发**：Phase 1 单写者假设，并发写需后续加锁策略。

---

## 6. 无其它改动声明

本次修订**严格只读 + 仅两份设计文档**：
- **未修改**任何 `.py` 生产代码 / 测试代码。
- **未创建 / 修改 / 删除**任何 SQLite 数据库、NDJSON 数据文件或其他运行时数据。
- **未修改** `audit_log.py`、Event V1.1 Schema、7 个 Frozen Core、任何 pipeline 模块、任何 adapter、任何既有测试、fixture、其它设计/历史/冻结记录。
- **未**提前实现 query API、crawl_runtime、source shim、szyyt 接入、调度器或任何 Phase 2 / 实施代码。
- **未**将尚未执行的测试或验证描述为已通过（T14–T18 已标注为待验证/故障注入/子进程/真实 Windows 分级，避免虚称）。

仅发生变化的两个文件：
1. `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（修改，SHA 变更如上）。
2. `RUNTIME_DATA_LAYER_PHASE1_DESIGN_REVISION_REPORT.md`（本报告，新增）。

---

## 7. 最终结论

> **READY_FOR_FINAL_ACCEPTANCE_REVIEW**

R-1…R-5 五项审查问题已逐项落实到设计正文、DDL、重建流程、错误处理与测试矩阵；D-1…D-6 六项负责人决策已锁定进定案表与 §10；残留限制均显式记录且不构成阻断。设计仍**自包含**（复用冻结 `replay()`，仅新增 3 个文件、0 既有改动），可以在不修改任何既有冻结模块的前提下完成 Phase 1 目标。

**自检**：仓库根目录已确认；仅上述两个文件发生变化；设计文档无残留旧冲突描述（`split('-',1)` / 旧 `(observed_at, seq)` / 旧 `crawl_runs.status` 字段 / 自增 events.id / 旧 §10 待定措辞均已核查清除）；R-1…R-5 深入正文与测试矩阵而非仅变更摘要；未提前进入 Phase 1 实施。

完成后停止。等待负责人进入最终验收审查；不自行开始实现。
