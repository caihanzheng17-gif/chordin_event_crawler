# M3-S1-R3 — SZSO Runtime 最小离线回归验证报告

**任务：** 补齐 M3-S1 R2 修改后的测试执行证据，为 SZBO 第三来源接入提供基线。
**日期：** 2026-11-15
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**范围：** 仅运行现有测试；**未新增测试、未修改任何代码/测试/fixture/设计文档/冻结记录**；未访问网络；未创建或重建持久 NDJSON / SQLite（测试产物均在 pytest `tmp_path` 临时目录，pytest 自动清理，已确认无泄漏进仓库）。

---

## 1. 实际执行的测试命令

```
cd C:\Users\98593\Documents\Chordins\chordin_event_crawler
python -m pytest chordin_event_crawler/tests/test_m3_szso_runtime_e2e.py -v
```

- **环境**：Python 3.14.6 / pytest 9.1.1；rootdir = `...\chordin_event_crawler\chordin_event_crawler`（configfile `pyproject.toml`）。
- 测试文件通过 `SCRIPTS_DIR = Path(__file__).parents[2] / "scripts"` 导入**磁盘当前版本的 `run_szso.py`（R2）**，因此本次执行针对的是 R2 代码，**非 R1**。

## 2. 通过 / 失败 / 跳过数量

| 结果 | 数量 |
|---|---|
| **通过（passed）** | **11** |
| 失败（failed） | 0 |
| 跳过（skipped） | 0 |
| 错误（errors） | 0 |

**合计：11 passed in 0.66s。**

逐一列示：
| 测试 | 结果 |
|---|---|
| test_T1_normal_run_produces_events | PASSED |
| test_T2_normal_run_zero_events | PASSED |
| test_T3_discovery_status_unknown_never_complete_or_auto_partial | PASSED |
| test_T4_empty_page_natural_end_stays_unknown | PASSED |
| test_T5_ndjson_log_integrity | PASSED |
| test_T5b_sqlite_is_recommendable_consistent | PASSED |
| test_T8_state_b_append_mid_failure | PASSED |
| test_T8b_state_b_first_append_failure | PASSED |
| test_T9b_state_a_crawl_full_failure | PASSED |
| test_T9_rebuild_failure_keeps_finished_audit | PASSED |
| test_T10_replay_and_rebuild_determinism | PASSED |

## 3. 是否经过 `run_szso.main()` Runtime 入口

**是。** 全部 11 个测试都通过 `run_szso.main([...])` 驱动真实 Runtime 全链（start→crawl→append→finish/abort_close→rebuild），非仅测试独立辅助函数。`_offline_crawl_events` 仅作为事件数 oracle 用于结果比对，不绕过 main。

## 4. R2 相关边界覆盖情况（本次实际执行确认）

| R2/收尾边界 | 覆盖测试 | 本次结果 | 说明 |
|---|---|---|---|
| `crawled_events is None` 的 State A 判定 | T9b | **PASSED** | `crawl()` 抛异常（详情缺失）→ None → State A `full_failure`，追加 0，query_eligible=1，0 事件投影。 |
| 空列表与 None 的区别 | T2 vs T9b | **PASSED** | 空列表 `[]`（T2）非 None → ok_zero、query_eligible=1、0 row；None（T9b）→ State A full_failure。二者正确区分。 |
| 首次 append 失败时的 State B 行为 | T8b | **PASSED** | `events_recorded==0` 但 `crawled_events` 非 None → **State B**（断言 err 含 `state-B abort_close`、不含 `state-A full_failure`），abort、无 run_meta、incomplete、query_eligible=0。**这正是 R2 改动守护的关键边界，本次直接验证。** |
| append 失败时 abort_close | T8 / T8b | **PASSED** | 中途（T8，obs 保留 1、events 投影 0）与首次（T8b，obs 0）均 abort_close，replay=incomplete，query_eligible=0。 |
| rebuild 失败时不回滚 NDJSON | T9 | **PASSED** | 收尾 finish 先完成（run_meta complete、corrupt=0），rebuild 单独报错返回 2，目标 DB 不动、NDJSON 保持完整。 |

结论：**R2 的一行改动（`run_szso.py:281`）及其 State A/B 判别边界在本次执行中被直接、实证验证通过** —— 与我此前的静态等价性判断一致（M3_S1_SZSO_RUNTIME_INDEPENDENT_REVIEW.md §4）。

其余非 R2 边界（discovery=UNKNOWN 不 COMPLETE：T3/T4；NDJSON 完整性：T5；is_recommendable 一致性：T5b；replay/rebuild 确定性：T10）也全部通过。

## 5. 是否发现回归问题

**否。** 未发现任何回归。R2 版本的 SZSO Runtime E2E 全部 11 项通过，覆盖 State A/B/C、discovery UNKNOWN 保守处理、append 失败 abort_close、rebuild 不回溯、query_eligible 语义。此前 R1 冻结记录报告的结果**未作为本次依据**——本报告完全基于本次实际执行的输出。

## 6. 结论

- **C-1 证据缺口已闭合**：R2 修改后的 `run_szso.py` 现已有实际执行证据（11/11 通过）。
- **SZBO 第三来源接入基线就绪**：SZSO Runtime 在当前 R2 版本上无回归，可作为可靠基线。
- 本次为最小范围，按任务限制**未运行完整 pytest**（既有限制；如需全量基线可另行执行）。

**合规声明：** 仅运行现有测试并报告；未修改任何代码 / 测试 / fixture / 设计文档 / 冻结记录；未访问网络；未创建或重建持久 NDJSON / SQLite（测试产物在 pytest 临时目录，已清理并确认无泄漏）；未新增测试；未做 SHA-256 / 哈希 / 字节数 / 行数核验。验证后停止。
