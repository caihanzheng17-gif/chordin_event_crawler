# M3-S2-S2 — 乐游上海 Runtime 最小接入实施报告

**任务：** M3-S2-S2 — 完成乐游上海（`leyou_shanghai` / `meet-in-shanghai`）第二来源 Runtime 接入及离线 E2E。
**日期：** 2026-11-14
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**设计基线：** `M3_S2_S1_LEYOU_RUNTIME_INTEGRATION_DESIGN.md`（R1，已修订并审查）。

**最终状态：`PASS`**

---

## 1. 实际修改文件清单（仅新增 2 个）

| 文件 | 类型 | 说明 |
|---|---|---|
| `scripts/run_leyou_shanghai.py` | 新增 | Runtime 入口（约 405 行）|
| `chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py` | 新增 | 离线 E2E（10 个测试函数）|

**确认未触及（mtime 核验）：**
- `chordin_event_crawler/sources/leyou_shanghai.py` — mtime `2026-09-17`，**未修改**（只读引用）。
- `run_szyyt.py` / `run_szso.py` — 未修改。
- `pipeline/audit_log.py` / `pipeline/sqlite_store.py` — Frozen，未修改。
- M2 / M3-S1 设计与冻结记录 — 未修改。
- Event Schema / Frozen Core — 未修改。
- 未新增通用 Runtime 框架、未引入逐条 Event 异常隔离。

## 2. 实现要点

### 2.1 Discovery（唯一主链 = `leyou.discover_candidates()`）
- `main()` 的 collect 一律调用 `leyou.discover_candidates(...)`（真实分页循环 `range(2, data.pages+1)`）。
- 权威分页契约从 page-1 的 `data.pages` 读取一次（`_discover`）。
- 状态映射：
  - 翻满 `data.pages` 且无异常 → `COMPLETE`。
  - `max_pages` 截断（`declared_pages > max_pages`）→ `PARTIAL`（cap_reached）。
  - 中途 `LeyouShanghaiError` → `FAILED`（`DiscoveryFailed` → State A）。
  - 未证明完整性 → `UNKNOWN`（代码默认值，未覆盖路径）。

**实现阶段的关键调和（design→code）**：`discover_candidates` 返回 `List[RawCandidate]`，而 `records_to_events` 期望原始 record dict（`discover_candidates` 与 `records_to_events` 处于不同抽象层，S0 已指出的层级差异）。采用**单次翻页 + 从 `candidate.raw_page_content` 无损恢复原始 records**（`_records_from_candidates`；`leyou_shanghai.py:237` 每个候选都携带其完整原始 record 的 JSON），去重后喂给 `records_to_events`。**不二次联网、不绕过真实分页循环、不改来源源码。**

### 2.2 Detail Enrichment 四态（M2 R2-5，路线 X wrapper 计数）
- bridge 未注入 → `DISCOVERY_ONLY`。
- 注入且无有效补充证据 + 无确认失败 → `UNKNOWN`（`calls==0` 或全部 `no_supplement`）。
- 每次调用成功且有有效补充 → `FULL`。
- 确认调用失败 或 部分成功+部分未有效补充 → `DEGRADED`。
- 有效补充依据 `_has_valid_supplement(record, info)`：时间命中该记录实际日期 或 补 Discovery 缺失价格；`DetailInfo` 非空本身不算证据。
- **`no_supplement` 与 `failures` 分开计数**：没有补充 ≠ 请求异常，故「全部无有效补充、无确认失败」归 `UNKNOWN` 而非 `DEGRADED`（M3-S2-S2 §二-2 明确要求）。
- detail 状态不决定 Runtime 成败：outcome 仍按事件数 + discovery 判定。

### 2.3 Event Construction（M2 R2-1）
- 保持 `records_to_events` 原行为，不新增隔离。
- 任一条构建异常 → 整批失败、函数抛异常、不返回部分 Event → Runtime 映射 `full_failure`（追加 0）。
- **绝不 `partial_failure`**。`partial_failure` 仅用于 discovery=PARTIAL + 有事件。

### 2.4 Runtime 收尾（三状态）
- `audit_log.start` → collect → `append_event` → `finish` → `sqlite_store.rebuild`。
- **State A**（discovery/构建失败，append 前）：`finish("full_failure", 0, page_errors, now)`。
- **State B**（append_event 失败）：MUST `abort_close()`（绝不 finish）→ replay=incomplete → query_eligible=0。
- **State C**（正常）：`finish(outcome, events_written, page_errors, now)`；outcome 综合事件数与 discovery（PARTIAL+事件→`partial_failure`；PARTIAL+0→`full_failure`；COMPLETE/UNKNOWN→`ok_with_output`/`ok_zero`）。
- SQLite rebuild 失败 → 单独报错，不回溯已完成的 NDJSON 运行状态。
- `query_eligible` 仅表示日志/投影资格，不当作运行成功 / 事件可推荐；不从 SQLite 聚合推断单次运行成败。

## 3. 所有失败路径的 Runtime 状态

| # | 场景 | Runtime 状态（audit outcome / 收尾） | 验证测试 |
|---|---|---|---|
| 1 | 正常完整分页 | `COMPLETE` → `ok_with_output` | 1 |
| 2 | max_pages 截断 | `PARTIAL` → `partial_failure`（有事件） | 2 |
| 3 | 分页中途请求失败 | `FAILED` → State A `full_failure`（追加 0，query_eligible=1） | 3 |
| 4 | 无 detail bridge | `detail=DISCOVERY_ONLY` | 4 |
| 5 | bridge 注入但无有效补充 | `detail=UNKNOWN`（无确认失败） | 5 |
| 6 | 所有详情调用均有效 | `detail=FULL` | 6 |
| 7 | 部分详情无有效补充 | `detail=DEGRADED` | 7 |
| 8 | Event Construction 异常 | State A `full_failure`（追加 0，**绝不 `partial_failure`**） | 8 |
| 9 | append_event 失败 | State B `abort_close`，replay=incomplete，query_eligible=0，已写 obs 保留不投影 | 9 |
| 10 | 正常 NDJSON + SQLite rebuild | `complete`、corruption=0、三表投影确定性 | 10 |

## 4. 测试结果

### 4.1 新增 E2E（`test_m3_leyou_runtime_e2e.py`）
```
10 passed
  1 test_1_normal_full_pagination_complete
  2 test_2_max_pages_cap_partial
  3 test_3_mid_page_failure_failed
  4 test_4_no_detail_bridge_discovery_only
  5 test_5_bridge_no_valid_supplement_unknown
  6 test_6_all_detail_valid_full
  7 test_7_partial_no_supplement_degraded
  8 test_8_event_construction_failure_full_failure
  9 test_9_append_failure_abort_close
 10 test_10_replay_and_rebuild_determinism
```

### 4.2 相关来源测试
```
test_leyou_shanghai_adapter.py + test_leyou_detail_bridge.py +
test_leyou_lifecycle.py + test_leyou_r2_gate.py + test_m3_leyou_runtime_e2e.py
= 56 passed
```

### 4.3 完整 pytest
```
1255 passed, 1 skipped, 0 failed
```
（唯一 skip 为既有环境性 symlink skip，非本次引入；与 M3-S1 基线一致。）

## 5. 实现自检（需求覆盖）

- ✅ Runtime 调用 `leyou.discover_candidates()`（真实分页循环，未绕过）。
- ✅ 离线测试 monkeypatch `leyou.fetch_page` / `leyou.fetch_detail`，无网络。
- ✅ 覆盖任务 §三 的 10 个 E2E 场景，全部经 Runtime 入口验证状态与持久化（非仅测独立辅助函数）。
- ✅ 未修改 `sources/leyou_shanghai.py` 等任何范围外文件。
- ✅ 未做真实网络采集、未计算 SHA-256 / 冗余防御性检查。
- ✅ 故障路径状态遵守 M2 / M3-S1 冻结语义。

## 6. 交付信息

- **报告完整路径：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\M3_S2_S2_LEYOU_RUNTIME_IMPLEMENTATION_REPORT.md`
- **最终状态：** **`PASS`**
- **工作声明：** 仅新增 `scripts/run_leyou_shanghai.py` 与 `tests/test_m3_leyou_runtime_e2e.py` 及本报告；未访网络、未建生产运行产物（NDJSON/SQLite 仅存在于 pytest 临时目录）。实施完成，不启动真实采集或下一阶段。
