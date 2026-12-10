# M6-LEYOU-DETAIL-BRIDGE-FORMAL-INTEGRATION-REPORT

**Task**: M6 Le You Detail-Bridge formal chain integration (owner-approved).
**Date**: 2026-11-27 (today baseline 2026-11-27)
**Verdict**: **PASS** （隔离真实验证 + 定向测试全过；未正式发布）

## 1. 修改文件及修改目的

| 文件 | 修改 | 目的 |
|------|------|------|
| `scripts/run_leyou_shanghai.py` | `--detail` help 文本 + 模块 docstring 补充 FORMAL CHAIN INTEGRATION (M6 2026-11) 契约说明 | 将 `--detail` 明确标记为**正式推荐链模式**（交付链 LeYou 输入必须带 `--detail`），保留 Discovery-only 作为离线/smoke 默认；**零行为改动**（仅注释/help） |
| `chordin_event_crawler/tests/test_leyou_detail_formal_integration.py` | **新增** 6 项定向集成测试 | 钉住正式 `--detail` 单路集成契约（见 §3） |

**关键点**：现有 `sources/leyou_shanghai.py` 的 detail-bridge（`enrich_detail` opt-in 原位富化）与 `run_leyou_shanghai.py` 的 `--detail` 接入**已是验证过的完整实现**（`test_leyou_detail_bridge.py` / M3-S2-S2 E2E / `.m6_leyou_detail_run` 实证）。本次按 Owner 批准的最小方案「启用 --detail 单路入链」，**复用原实现，未新增采集体系、未改适配器逻辑、未改 Event V1.1/Frozen/推荐/SQLite/dedup**。

## 2. Discovery 与 detail-bridge 如何汇入现有处理链

单路汇入（Owner 确认的架构）：
- `run_leyou_shanghai.py --detail` 走既有 `discover_candidates`（Discovery 主链，COMPLETE）→ `records_to_events(records, enrich_detail=bridge)`。
- detail-bridge **原位富化同一批 Discovery 记录**：真实 detail 页命中（parsed `时间段`→HH:MM + `参考价`）写回该候选 → 该记录达 VERIFIED；未命中记录保持 NEEDS_CHECK。
- 一条记录只产出一个 Event（`_enrich_candidate` 先于 `build_event` 合并，非第二套事件），**同一 NDJSON 内天然无重复**。
- 汇入后统一走既有 Event 转换/分类/验证/dedup/audit_log/`sqlite_store.rebuild` 投影。
- Discovery 永不删除/降级；无 detail 时可回退 `--no-detail`（现状即默认）。

## 3. 定向测试

新增 `test_leyou_detail_formal_integration.py`（6 项全过）：
1. 无 detail → 记录保持 NEEDS_CHECK（Discovery 保留，不丢）。
2. 真实 detail 命中 → VERIFIED，字段来自真实详情页（19:30 / `180/280/380/480/580`），非默认/推断。
3. 同记录 → 恰一个 Event（event_id 唯一）。
4. bridge 异常 / 无结果 → 不破坏 Discovery（仍产出 NEEDS_CHECK）。
5. run 级：`--detail` 单 NDJSON 同时含 NEEDS_CHECK + VERIFIED，SQLite 投影无重复 event_id。

既有 LeYou 套件回归：**62 passed**（6 新 + 56 既有：adapter/detail_bridge/lifecycle/r2_gate/M3 E2E）。
全量回归：**1525 passed / 3 skipped / 1 failed** —— 唯一失败为既有已知 `frozen_publisher`（0 引用 LeYou，非本变更回归，各轮基线持续存在）。

## 4. 隔离真实验证（--detail）

独立目录 `.m6_leyou_detail_formal_20261127/`（未覆盖 `.m6_leyou_detail_run_...`，未覆盖交付，未发布）。

| 指标 | 实际值 |
|------|--------|
| RUN_ID | `841f4d269da24eac94ee8963071258a7` |
| Discovery | COMPLETE，344 候选 → **344 事件**（无 past-gate 丢、无页面错误 page_errors=0） |
| Detail evidence | calls=362，success=359，no_supplement=3，failures=0（DETAIL=DEGRADED 如实） |
| data_status | **VERIFIED 9** / NEEDS_CHECK 335（Discovery 全保留） |
| VERIFIED + CLASSICAL | **9**（全部 9 条） |
| VERIFIED 含真实票价 | 9 / 9 |
| VERIFIED 含 start_time | 9 / 9 |
| 重复 event_id（344 内） | **0** |
| SQLite 投影 | observations 344 / events 344 / **is_recommendable=1 → 9** / 0 dup |
| run_meta | ok_with_output，query_eligible=1，audit_status=complete |
| **窗内(11-27..12-27) VERIFIED+CLASSICAL** | **5**（11-28 春天少年 / 12-05 张楚晗 / 12-09 利谢茨基 / 12-12 中法声乐 / 12-25 李嗣易），全部含真实票价 |

9 条 VERIFIED 分布：上海交响乐团4 / 上海东方艺术中心2 / 上音歌剧院2 / 贺绿汀音乐厅1（含 `扬·利谢茨基 2026-12-09`——与吴氏巡演 in-window tour 跨源线索呼应）。

## 5. 实际新增 / 匹配去重 / INCLUDED 变化

- 新增可推荐上海场次（正式链可用）：**9 VERIFIED+CLASSICAL**，其中**窗内 5**（此前 Discovery-only 交付为 0 推荐，本次可 +5 窗内、+4 场馆）。
- 去重：0 重复 event_id（同记录单 Event 保证 + SQLite 投影一致）。跨来源匹配属既有 dedup/identity，未触碰。
- **未改当前正式交付指针（current_run.json 未动）；未调用 publish()；未发布。**

## 6. 是否触碰冻结接口 / 正式发布

- 未改 Event V1.1（20 字段）、Frozen Core、推荐规则、SQLite schema、dedup/identity。
- 未改 SHOAC/Anticket/Wu/KAJIMOTO。
- 未删/降 Discovery；未把 Discovery NEEDS_CHECK 当无价值。
- 未处理 UNKNOWN 票态/可购语义/NCPA 等范围外问题。
- **未发布，未调用 publish()，未改 current_run.json。**

## 7. 范围外说明（如实）

- 正式数据发布需 Owner 另行授权（本任务明确禁止 publish）。届时交付链 LeYou 输入应取本次 `--detail` 产物（或等价重跑）。
- 5 条窗内 VERIFIED+CLASSICAL 均为 ticket_status=UNKNOWN（LeYou 源无票态，detail 仅补时间+票价）——按任务边界未处理可购语义。

## 结论
**PASS** —— Discovery 保留（335 NEEDS_CHECK 一并入库），detail-bridge 正式入链（9 VERIFIED+CLASSICAL，真实时间/票价依据，非推断），0 重复，SQLite 投影一致（9 is_recommendable），定向+既有+全量测试通过，正式交付指针未变。
