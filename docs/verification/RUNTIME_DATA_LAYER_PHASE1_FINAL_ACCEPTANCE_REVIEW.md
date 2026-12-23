# Runtime Data Layer — Phase 1 SQLite 设计最终验收审查报告

- **任务**: 对 Phase 1 SQLite 设计修订的**独立最终验收**（只读）
- **日期**: 2026-11-05
- **验收对象**: `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md`（修订版）、`RUNTIME_DATA_LAYER_PHASE1_DESIGN_REVISION_REPORT.md`
- **参考**: `RUNTIME_DATA_LAYER_ACCEPTANCE_REVIEW.md`、`RUNTIME_DATA_LAYER_ARCHITECTURE_PROPOSAL.md`、`RUNTIME_DATA_LAYER_IMPLEMENTATION_READINESS_REVIEW.md`、`pipeline/audit_log.py`、`pipeline/recommend.py`、`scripts/szbo_smoke.py`、`tests/test_v16_audit_log.py`
- **结论**: **ACCEPTED**

---

## 1. 审查范围与文件 SHA-256

仓库根目录核实：`<HOME>\Documents\Chordins\chordin_event_crawler`（被审查设计文档、验收报告、既有报告均在根目录；代码项目在 `chordin_event_crawler/` 子目录）。`pwd` 确认路径准确，未假设当前目录。

| 文件 | SHA-256 |
|---|---|
| `RUNTIME_DATA_LAYER_PHASE1_SQLITE_DESIGN.md` | `09c464a5876d5603985b7568a8102280c7a0a81a16221f35ba2f1073b67d36cd` |
| `RUNTIME_DATA_LAYER_PHASE1_DESIGN_REVISION_REPORT.md` | `b546ae11c225bf2b2039eca570484368f34e5c77bda90a021d7499c04a8a2756` |
| `RUNTIME_DATA_LAYER_PHASE1_ACCEPTANCE_REVIEW.md` | `0ffb5437c9a526fa1e20df80d44c81a57d693a9cab0abfb5d095aa9a1d4bfc3f` |

实机构验：项目内**无任何 Python 文件 `import sqlite3`**（`grep -rl "import sqlite3" chordin_event_crawler/` 为空）——**Phase 1 未实施**，因此 T14–T18 只有定义、无执行证据，见 §6。

证据分级术语：`DESIGN_CONFIRMED`（设计文档明确规定）/ `CODE_CONFIRMED`（现有代码确实如此）/ `TEST_DEFINED`（存在对应测试）/ `TEST_EXECUTED`（有执行结果）/ `UNVERIFIED`（无足够证据）。

---

## 2. R-1：run_id 来源 —— 一致、正确

| 核对点 | 结论 | 证据 |
|---|---|---|
| 设计是否明确用 `replay()` 返回的 run_id | **DESIGN_CONFIRMED** | 设计 §3.1/§3.5/§2.2：`run_id = r.run_id`（`audit_log.py:252` 返回） |
| 是否彻底取消文件名解析 run_id | **DESIGN_CONFIRMED** | §3.1 伪代码已删 `split('-',1)`；§3.5 明确"run_id 权威值 = replay().run_id" |
| 文件名是否只作路径/来源信息 | **DESIGN_CONFIRMED** | `ndjson_path=f.name` 仅文件定位，不参与推导（§3.1/§2.2） |
| 连字符源名测试是否真覆盖 | **TEST_DEFINED** | T1a：构造文件名前缀含连字符、且与行内 run_id 不同的用例 |
| 伪代码/流程/测试矩阵一致 | **DESIGN_CONFIRMED** | §1.4 → §3.1 → §3.5 → T1a → S1 一致指向 `replay().run_id` |

**与代码对照**：`replay()`（`audit_log.py:230-265`）返回 dict，含键 `run_id`/`status`/`header`/`meta`/`events`/`event_rows`/`corrupted_lines`（`audit_log.py:257-265`）——run_id 来自行内值（`audit_log.py:252`），**CODE_CONFIRMED**。文件名 `{prefix}-{run_id}.ndjson` 中 run_id 为 uuid4hex（`audit_log.py:205-206`），而 `source` 前缀可含连字符（测试 `test_safe_prefix_scrubs_to_legal_names` 含 `n-c-p-a`，`test_v16_audit_log.py:396-402`）——故"不从文件名反解 run_id"**正确且必要**。

**非阻断小项**：设计伪代码用 `r.run_id`/`r.status` 点访问，而 `replay()` 实为 dict 应为 `r["run_id"]`；属伪代码风格，实施时以 `replay()` 真实返回（dict）为准。见 §7-C2。

---

## 3. R-2：audit_status 与 query_eligible —— 正确落地，无污染路径

### 3.1 四态对照

| replay 状态 | corrupted_lines | query_eligible | 设计（§3.3） | 代码依据 |
|---|---|---|---|---|
| complete | 0 | true | ✅ | `audit_log.py:259` |
| complete | \>0 | false | ✅ | → `query_eligible=0`（§3.3） |
| incomplete | 任意 | false | ✅ | → `query_eligible=0` |
| missing_header | 任意 | false | ✅ | → `query_eligible=0` |

**关键代码事实（CODE_CONFIRMED）**：`replay().status` 只由 header/meta 存在性决定（`audit_log.py:259`），**与 `corrupted_lines` 无关**（损坏行仅计数，`audit_log.py:242,249,255`）。因此 `status=="complete"` **绝不能**等同观测集完整——设计 §3.3 第 1 条明确声明，并据此把 `complete∧corrupted>0` 降为 `query_eligible=false`。**这是阻断性风险的正确化解。**

### 3.2 逐点核查设计

1. `audit_status` / `query_eligible` 真正分离：**DESIGN_CONFIRMED**（`crawl_runs` 两独立字段，§2.2；`audit_status` 存 `replay().status`，`query_eligible` 为重建层派生布尔，§3.3）。
2. `complete` 不被误解为观测集完整：**DESIGN_CONFIRMED**（§3.3 第 1、6 条显式否定）。
3. 损坏 run 的 observations 保留：**DESIGN_CONFIRMED**（§3.3 第 4 条、§3.1 step 2：观测行无条件入库）。
4. 无效 run 的 observations 是否污染 events：**不污染**（**DESIGN_CONFIRMED**）。`events` 投影 SQL `WHERE c.query_eligible = 1`（§3.1 step 3）在收敛前过滤，无效 run 观测**不进入收敛池**。
5. 无效 run 是否经其他路径进入有效结果：**无**——Phase 1 无 query API（§0/D-5 范围），`events` 是唯一有效查询投影；`observations` 全量但不会被误当有效事件（§5）。
6. 重建全程贯彻 query_eligible：**DESIGN_CONFIRMED**（§3.1 每 run 算、§3.3 规则表、§3.4 逐文件表、§5 投影）。
7. 明确 query_eligible 不能证明无 append hole：**DESIGN_CONFIRMED**（§3.3 第 6 条、§8.5）。

**结论**：`observations` 无条件入库且 `events` 只取合格 run，两者不构成污染——**不属阻断问题**。

---

## 4. R-3：确定性排序 —— 全链路一致

| 核对点 | 结论 | 证据 |
|---|---|---|
| 排序键含 observed_at / run_id / seq | **DESIGN_CONFIRMED** | §3.2"收敛键 (observed_at, run_id, seq) 三元字典序取最大" |
| 同秒多 run 排序 | **DESIGN_CONFIRMED** | §3.2：observed_at 相等→run_id 区分→seq；§10 / T9（构造同秒多 run） |
| 同一 run 内 seq 排序 | **CODE_CONFIRMED** | `replay().event_rows` 已按 seq 排序（`audit_log.py:256`；测试 `test_replay_sorts_by_sequence_not_file_order`） |
| 多文件枚举顺序变化 | **DESIGN_CONFIRMED** | §3.2：结果与文件处理顺序无关（run_id 为 PK），不依赖 OS 枚举 |
| SQLite 显式 ORDER BY | **DESIGN_CONFIRMED** | §3.2"任意输入顺序/SQLite 内部行序下收敛一致"，§3.1 step 3 收敛为声明式"latest by (…)"；实施时以显式 ORDER BY 落实 |
| 稳定业务内容 | **DESIGN_CONFIRMED** | §3.2"可重放：重建 N 次除 rebuilt_at 外内容一致"；T11 |

排序键并非只在一处提及——§2.3 字段来源、§3.1 伪代码、§3.2 规则、T9、§10 均统一为三元组，**DESIGN_CONFIRMED 全链路一致**。

---

## 5. R-4：故障验证 —— 设计完整，执行证据分级正确

| 测试 | 内容 | 验证等级（§6） | 状态 |
|---|---|---|---|
| T14 | 子进程强制终止（SIGKILL/terminate） | 子进程 | **TEST_DEFINED / UNVERIFIED**（未实施） |
| T15 | temp 构建失败注入（sqlite3 抛错） | 故障注入 | **TEST_DEFINED / UNVERIFIED** |
| T16 | `os.replace` 失败注入 | 故障注入 | **TEST_DEFINED / UNVERIFIED** |
| T17 | 半写 NDJSON（真实 smoke 产 incomplete） | 单元/故障注入 | **TEST_DEFINED / UNVERIFIED** |
| T18 | Windows 实际同卷替换 | 真实 Windows | **TEST_DEFINED / UNVERIFIED**（未执行不得标 PASS，§8.7） |

**旧库保护（DESIGN_CONFIRMED）**：
- temp 构建失败 / commit 失败 / replace 失败 → 目标库从未被触碰（§4.2–§4.4）；D2/D7 行标注"旧库完好/不丢失"（§4.3）。
- 只有全部写入+校验+commit+close 后才 `os.replace`（§4.4 step 3）。

**同卷要求（DESIGN_CONFIRMED）**：§4.4 step 1 明确 temp 与目标同目录 `out_db_path.tmp` → 同卷，满足 `os.replace` 原子替换前提。

**分级正确性**：§6 分级声明 + §8.7 明确"故障注入/子进程不是真实进程崩溃证明；T18 未执行对应项标 UNVERIFIED"——**DESIGN_CONFIRMED**。设计**未**把测试定义写成执行通过。

---

## 6. R-5：append hole —— 语义准确，未改冻结文件

| 核对点 | 结论 | 证据 |
|---|---|---|
| events_emitted 语义准确 | **CODE_CONFIRMED** | `finish(..., events_emitted, ...)` 存于 run_meta（`audit_log.py:179-180`）；smoke 传 `len(events)`（`szbo_smoke.py:143`） |
| 不等于实际 append 成功数 | **CODE_CONFIRMED** | 事件先入内存 `events` 列表（`szbo_smoke.py:92`）再 append（`szbo_smoke.py:103`），append 失败（`audit_log.py:159-161`）不降低 `len(events)`；内存 `events_recorded` 不落盘（`audit_log.py:158`） |
| 数量不一致仅作 warning | **DESIGN_CONFIRMED** | §8.4"仅 warning/审计异常" |
| COUNT==events_emitted 不能证无 hole | **DESIGN_CONFIRMED** | §8.4 / §3.3 第 6 条 |
| 未改冻结 audit_log.py | **DESIGN_CONFIRMED + 实物** | §8.4/§9 未列入 audit_log.py；`audit_log.py` 为 FROZEN，设计以 `replay()` 只读复用 |

---

## 7. D-1…D-6 —— 全部落实

| 决策 | 结论 | 落点 |
|---|---|---|
| D-1 | **DESIGN_CONFIRMED** | `rebuilt_at` 保留为重建元数据、排除业务内容比较（§0/§2.2/§3.2/§8.8）；不要求字节级一致 |
| D-2 | **DESIGN_CONFIRMED** | NDJSON 权威、SQLite 可重建投影（§0/§4.1） |
| D-3 | **DESIGN_CONFIRMED** | 只存必要查询字段；`is_recommendable` 复用 `recommend.is_recommendable`（§0/§2.1/§3.1/T10） |
| D-4 | **DESIGN_CONFIRMED** | 来源消失不自动删除/取消；历史观测保留（§0/§5/§3.3 第 4 条） |
| D-5 | **DESIGN_CONFIRMED** | Phase 1 仅 SQLite 存储 + audit 重建（§0/§7/§9：3 新文件，无 query/crawl_runtime/shim） |
| D-6 | **DESIGN_CONFIRMED** | 手动 CLI，无调度器（§0/§9 S2/§7） |

`is_recommendable` 复用既有函数（**CODE_CONFIRMED**，`recommend.py:29-38`：VERIFIED ∧ CLASSICAL），不复制规则。

---

## 8. 三表职责与数据一致性

| 表 | 职责 | 一致性核查 |
|---|---|---|
| `crawl_runs` | 运行记录 + audit_status + query_eligible | run_id 主键（权威 = `replay().run_id`）✅ |
| `observations` | 历史观测 + 来源证据，**全量保留** | obs_id 主键（`<run_id>:<seq>`）；`UNIQUE(run_id,seq)`；FK→crawl_runs；历史/无效 run 均保留. ✅ |
| `events` | 当前有效查询投影（仅 query_eligible=1 收敛） | event_id 主键；latest_obs_id FK→observations；只投影不裁决. ✅ |

**逐点结论**：
1. **observations 保留历史**：✅ DESIGN_CONFIRMED（§3.1 step 2 / §3.3 第 4 条）。
2. **events 仅当前投影**：✅（§5，不制造新生命周期裁决）。
3. **event_id / obs_id / run_id 来源与唯一性**：run_id=replay 权威（R-1）；obs_id=`<run_id>:<seq>` 唯一（§2.2，I1/CODE_CONFIRMED）；event_id=事件冻结字段作收敛键（§2.2）。**唯一性约束合理**。
4. **无跨源合并 / 无新生命周期逻辑**：✅（§5/§10 子选择：不跨源；MISSING≠CANCELLED 沿用 event_transition，不降级不删除）。
5. **MISSING 与 CANCELLED 严格区分**：✅（§5，D-4）。
6. **不完整 run 不影响有效查询**：✅（query_eligible=0 排除出 events；§3.3）。
7. **重建幂等**：✅（§3.2 "可重放" + §4.1 + T11；全量 DELETE→重插）。
8. **temp + os.replace 保护旧库**：✅（§4.4；R-4）。
9. **is_recommendable 复用既有函数**：✅（CODE_CONFIRMED）。

---

## 9. 测试覆盖与执行证据分级

- **既有 audit_log 完整性测试**：`test_v16_audit_log.py`（I1–I13 相关，含 corrupted/incomplete/seq/源码键等）——属 **TEST_EXECUTED**（历史基线 1147 passed / 1 skipped（环境性），Frozen 7/7）。
- **本轮新增 T1–T18（含 T1a/T2a/T4a/T8a）**：**TEST_DEFINED**（设计矩阵 §6）。因 Phase 1 未实施，**无 T14–T18 执行证据 → UNVERIFIED**；设计对此如实标注（§6/§8.7）。
- 关键拦截点：R-2 的 `complete∧corrupted>0→query_eligible=false`（T2a/T7）、R-1 连字符 run_id（T1a）、R-3 同秒多 run（T9）、R-4 故障注入/子进程/Windows（T14–T18）均在矩阵中定义（**TEST_DEFINED**）。

---

## 10. 阻断问题

**无阻断问题。**

逐项排除：R-2 的 observations 无条件入库与 events 过滤（§3.1 step 3 WHERE query_eligible=1）不构成污染；R-1 已彻底取消文件名解析；R-4 旧库保护与同卷要求成立；R-5 语义准确且未改冻结文件；三表一致性、幂等、MISSING≠CANCELLED 全部成立。设计内部一致，无数据污染/错误查询/不可恢复损失路径。

---

## 11. 非阻断 concern（需负责人知悉，均不影响批准）

- **C1（数据可用性取舍）**：`complete∧corrupted>0` 的 run 被整体设为 `query_eligible=false`，其**幸存观测从 `events` 投影中整体排除**（仅留 `observations`）。这是保守正确的选择（避免把可能不完整的观测集当权威），但意味着"一条坏行废掉整 run 的查询投影"。**影响**：查询层暂看不到该 run 的幸存事件；**处理**：可行时经 `observations`+人工复核补取，或留待编排阶段重爬该运行补完整快照。
- **C2（伪代码风格）**：设计用 `r.run_id`/`r.status` 点访问，而 `replay()` 返回 dict 应为 `r["..."]`。**影响**：仅实施习惯，无语义影响；**处理**：实施时按 `replay()` 真实返回（dict）书写（`audit_log.py:257-265`）。
- **C3（执行证据）**：T14–T18 为定义级，Windows 实际替换（T18）未在当前环境执行 → 真实进程崩溃恢复/Windows 替换**暂标 UNVERIFIED**。**影响**：恢复能力有设计+注入/子进程定义支撑，但最终确证待 Phase 1 实施后在目标环境执行；**处理**：实施与验收阶段执行 T14–T18，并在冻结记录中标注 T18 结果。
- **C4（输入集完整性）**：重建无 manifest，无法证明 audit 目录 NDJSON 集合完整（被删 run 不可察）。**影响**：已知限制（§8.3），非 Phase 1 缺陷；**处理**：留待编排层 run 台账。

---

## 12. 最终验收结论

> **ACCEPTED**

设计修订完整、内部一致、自包含，且**不要求修改任何既有冻结模块（`audit_log.py` / Event V1.1 / 7 Frozen Core / adapters / 既有测试）**。R-1…R-5 经与 `pipeline/audit_log.py`、`pipeline/recommend.py`、`scripts/szbo_smoke.py` 实码核对全部符合（关键点 CODE_CONFIRMED）；D-1…D-6 全部落实；三表职责与数据流无污染、幂等、可重建、崩溃安全。遗留限制（append hole、输入集完整不可证、故障注入/Windows 验证待执行）均透明记录且可接受，不构成阻断。

批准后按设计 §9 S1–S6 实施即可（仅新增 3 个文件：`sqlite_store.py`、`rebuild_sqlite.py`、Phase 1 测试文件）。

---

## 13. 无改动声明

本次验收为**严格只读**，唯一新增文件：
`<HOME>\Documents\Chordins\chordin_event_crawler\RUNTIME_DATA_LAYER_PHASE1_FINAL_ACCEPTANCE_REVIEW.md`

**未修改**任何 `.py` 代码、测试、SQLite 数据库、NDJSON 数据文件、Frozen Core、Event Schema、adapter、pipeline、其它设计/历史报告。未执行任何产生持久化副作用的程序，未开始 Phase 1 实施。结束时确认仅本报告被新增。

**完成后停止。不实施 Phase 1。**
