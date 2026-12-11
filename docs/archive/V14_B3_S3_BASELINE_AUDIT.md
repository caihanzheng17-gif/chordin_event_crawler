# V1.4 Baseline Audit — 日期漂移最小修复

Date: 2026-10-11
Recorded by: DP (V1.4 基线测试审计与最小修复)

## 背景与范围

SZYHT B3-S1 已实现后，全量测试出现 840 passed / 12 failed。失败集中在 LeYou、
上海音乐厅、北京旅游、Xinghai 既有测试。对照 V13_FREEZE_MANIFEST.md /
V13_REPORT.md / V14_B1_REVIEW.md / GSO 报告后判定：**全部为日期漂移 / 过期 fixture**，
与生产逻辑无关。

严格边界（均已满足）:
- 未修改 frozen pipeline（event.py / dedup / identity / event_diff / event_lifecycle /
  quality_flags / validate / normalize / classify）
- 未引入 BaseAdapter / GenericCrawler / Runner / Registry 等框架
- 未修改 SZYHT Adapter 生产逻辑（sources/szyyt.py 未动）
- 仅在确认根因后修改必要的 tests/ 测试辅助代码
- 未放宽业务断言、未伪造数据、未把历史事件错当成未来事件

## 根因

今日墙钟 = 2026-10-11；V1.4 基线日期 ≈ 2026-09-21。各推拉输出经 `date.today()`
(默认不可注入) 做“过去过滤”，导致含 2026-09 / 2026-10-03 等日期的 fixture 事件在
测试中被静默丢弃，多数测试表现为 `events[0]` → IndexError 或 `len==0` / 计数不足。

## Failure table

| 文件 | 测试 | 根因 | 类别 |
|---|---|---|---|
| test_leyou_shanghai_adapter.py | test_city_mapping_accepts_explicit_shanghai_only | records_to_events 默认 date.today() 过滤 2026-09-27 fixture → 空 → IndexError | 日期漂移 |
| test_leyou_shanghai_adapter.py | test_classification_can_consume_title_without_claiming_metadata | 同上 | 日期漂移 |
| test_leyou_shanghai_adapter.py | test_unsupported_ticket_fields_remain_unknown | 同上 | 日期漂移 |
| test_shanghai_music_hall_adapter.py | test_discovery_candidates_match_build_events | detail_payload_to_candidates 硬编码 today() 丢弃 2026-10-03 fixture → 0 candidates | 日期漂移/过期 fixture |
| test_shanghai_music_hall_adapter.py | test_id_walk_finds_current_valid_ids... | id_walk 默认 today 过滤 2026-10-03 fixture → 0 events | 日期漂移 |
| test_shanghai_music_hall_adapter.py | test_id_walk_middle_hole... | 同上 | 日期漂移 |
| test_shanghai_music_hall_adapter.py | test_id_walk_tolerates_scattered_future_ids... | 同上 | 日期漂移 |
| test_shanghai_music_hall_adapter.py | test_id_walk_stops_after_consecutive_empty_threshold | 同上 | 日期漂移 |
| test_shanghai_music_hall_adapter.py | test_id_walk_has_no_fixed_upper_bound... | 同上 | 日期漂移 |
| test_source_provenance.py | test_leyou_carries_verified_v2_detail_url | records_to_events 无 today → page_1 首条(09-27)已过去 → 空 | 日期漂移 |
| test_source_provenance.py | test_beijing_tourism_carries_ledger_level_url | week_20260921-27.xlsx 周台账已过去 → rows_to_events 空 | 日期漂移/过期 fixture |
| test_xinghai_adapter.py | test_discovery_parses_programs_and_fields | discover() 默认 today 丢弃 16 个已过期节目 (60→44) < 50 | 日期漂移/过期 fixture |

## Real regression count: 0
## Date/environment failure count: 12 / 12

## 修复方案（最小，优先显式注入 reference date）

| 文件 | 修改 |
|---|---|
| tests/test_leyou_shanghai_adapter.py | records_to_events(..., today=date(2026,9,15)) ×3 |
| tests/test_shanghai_music_hall_adapter.py | id_walk(..., today=date(2026,9,1)) ×5；detail_payload_to_candidates 无注入缝 → 单测内 monkeypatch datetime.date.today |
| tests/test_source_provenance.py | LeYou records_to_events(today=2026-9-15)；北京旅游 rows_to_events(today=2026-9-20)（对齐同文件既有模式）|
| tests/test_xinghai_adapter.py | discover(..., today=date(2026,9,1)) |

说明：仅修 tests/ helper；生产 / frozen / fixture 均未改动。
`detail_payload_to_candidates` 是唯一无 `today` 注入缝的生产函数，故对该单条测试用
monkeypatch 钉住 `datetime.date.today` 为固定 reference（与其余注入法语义一致：
在受控 reference 下做结构断言，而非把历史事件改标为未来）。

## 测试结果

- Before: **840 passed / 12 failed** (852 total)
- After: **852 passed / 0 failed**
- SZYHT + V1.4 专项子集（szyyt / szso / gso / dedup_cross_source_v14 / kajimoto / v13_*）: **217 passed / 0 failed**

## Frozen Core 7/7（SHA256 vs V13_FREEZE_MANIFEST.md）

| 文件 | 结果 |
|---|---|
| models/event.py | ✅ 3bed8d32…4b7da3 |
| pipeline/dedup.py | ✅ 2b822973…77187 |
| pipeline/identity.py | ✅ 8eee5de1…dc2c20 |
| pipeline/event_diff.py | ✅ 9bd59123…f280c |
| pipeline/event_lifecycle.py | ✅ a80e6f15…6035e |
| pipeline/quality_flags.py | ✅ 1a8fe124…291d3c |
| pipeline/validate.py | ✅ a9c77b1e…b1d377 |

（normalize.py / classify.py 亦未改动。）

## 全量 freeze gate: CLEARED（852 pass / 0 fail，Frozen 7/7 不变）

## Modified files（仅 tests/）

- tests/test_leyou_shanghai_adapter.py
- tests/test_shanghai_music_hall_adapter.py
- tests/test_source_provenance.py
- tests/test_xinghai_adapter.py

## Remaining risks

1. `sources/shanghai_music_hall.detail_payload_to_candidates` 无 `today` 注入缝（生产）。
   对应单测用 monkeypatch 钉 reference。后续可在生产端补 `today` 参数更干净，但超出本
   任务 tests/-only 边界，未做。
2. fixture `detail_689.json`（2026-10-03）与北京旅游周台账（2026-09）现已真实过期。
   走 `build_events` 等无日期过滤的 seam 的测试仍绿；discovery/id-walk 相关测试改依赖
   注入的 reference 日期。
3. fixture 随墙钟持续老化是长期趋势；本次注入式 reference 使受影响测试对漂移免疫。

## Final status: READY_FOR_REVIEW
