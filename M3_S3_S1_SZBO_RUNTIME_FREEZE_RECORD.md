# M3-S3-S1 — SZBO Runtime 冻结候选记录（FREEZE CANDIDATE）

**日期：** 2026-11-14
**工程根（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**范围：** **仅 SZBO 第三来源 Runtime**（`scripts/run_szbo.py` + `test_m3_szbo_runtime_e2e.py` + S0 报告修正）。本记录**不授权**接入第 4 来源，也不合并为跨源汇总的最终冻结。

---

## 1. 冻结候选成立条件（均已满足）

| 条件 | 状态 | 证据 |
|---|---|---|
| 独立只读复核通过（PASS_WITH_CONCERNS，须修正项全部修复） | ✅ | `M3_S3_S1_SZBO_RUNTIME_INDEPENDENT_REVIEW.md`（D-1 已修复 + E9d 补测） |
| 实施报告如实记录真实命令/结果 | ✅ | `M3_S3_S1_SZBO_RUNTIME_IMPLEMENTATION_REPORT.md` §4 |
| 未改冻结/既有核心 | ✅ | 仅新增 run_szbo.py + 测试，修正 S0 文档；adapter/audit_log/sqlite_store/M2/SZSO/LeYou/Event Schema/Frozen Core 原样 |
| 无真实网络采集 / 未覆盖持久数据 | ✅ | 全离线，测试在 pytest tmp_path |

## 2. 冻结对象（本次范围）

1. `scripts/run_szbo.py`（SZBO Runtime 唯一入口）
2. `chordin_event_crawler/tests/test_m3_szbo_runtime_e2e.py`（12 测试）
3. `M3_S3_S0_SZBO_RUNTIME_READONLY_INVESTIGATION_AND_DESIGN.md`（修正版，S1 依据）
4. `M3_S3_S1_SZBO_RUNTIME_IMPLEMENTATION_REPORT.md`
5. `M3_S3_S1_SZBO_RUNTIME_INDEPENDENT_REVIEW.md`

## 3. 测试基线（冻结前实际执行）

| 套件 | 命令 | 结果 |
|---|---|---|
| SZBO Runtime E2E | `pytest chordin_event_crawler/tests/test_m3_szbo_runtime_e2e.py -v` | **12 passed / 0 fail / 0 skip** |
| SZBO adapter | `pytest chordin_event_crawler/tests/test_szbo_adapter.py -q` | **15 passed** |
| 三 Runtime + adapter | `pytest …test_m3_szbo… test_m3_szso… test_m3_leyou… test_szbo_adapter… -q` | **48 passed** |
| 全量 | `pytest -q` | **1264 passed / 3 failed / 1 skip**（3 失败=既有 test_v18_* GBK CLI 环境性，与 SZBO 无关） |

## 4. 冻结语义确认

- `query_eligible`（= complete 且 corrupt==0）仅为日志/投影资格，**非运行成功、非可推荐性**。
- `events_emitted` / 各计数均为**实际执行值**，不虚构。
- Discovery=Route-A **UNKNOWN**（完整度不可观测，绝不 COMPLETE/PARTIAL）。
- event_build 只 **OK/FAILED**，fetch 层隔离≠build 层容错。
- Detail 四态经 Route-X wrapper 观测（FULL/DEGRADED/UNKNOWN 实证；DISCOVERY_ONLY 不适用）；畸形 price body 计确认失败→DEGRADED。
- source_key **不输出**。

## 5. 冻结后更改边界（与既有记录一致）

冻结候选一旦确认，对上述 5 个对象的任何后续改动需走与既冻结文件相同的变更流程；本记录本身不再被本次改动。**跨源统一评估（含是否抽共享 helper、是否并轨冻结）在第三方源完成后另行进行。**

## 6. 非阻断限制（如实记录，不升级为 BLOCKED）

| # | 限制 | 影响 |
|---|---|---|
| L-1 | State A `page_errors=1`（SZBO 无页） | 微高估，继承 SZSO 同源项 |
| L-2 | 纯 `_build_from`/validate 失败未独立命中（E2E 经畸形 calendar 注入验证 crawl 传播边界） | 与 SZSO/乐游同源非阻断 |
| L-3 | 全量中 3 项 test_v18_* GBK CLI 失败为环境性 | 非本文档引入 |
| L-4 | fixture 窗口需固定 `--today`（10-14） | 测试时序，非功能缺陷 |

---

**状态：** **FREEZE CANDIDATE（待负责人集中验收后定 FROZEN）**。未启动第 4 来源。
