# M7_SZSO_DATE_PARSER_MINIMAL_FIX — SZSO 日期缺失最小修复

- 日期: 2026-12-03
- 前置: `M7_SZSO_EVENT_DATE_MISSING_ROOT_CAUSE.md`（只读根因调查，2026-12-03）
- 范围: 仅按既有根因结论实施最小修复；**不重复调查、不重新设计 Adapter**。
- 边界遵守: 未改 Frozen Core（`models/event.py`/`pipeline/dedup.py`/`build_event.py`/`validate.py`/`lifecycle.py` 均未动，mtime 仍为 9 月原值）；未改推荐规则/Event identity/dedup；未改其他来源 Adapter；未改 `current_run.json`（12-01 原值）；未正式发布；未运行全量来源 Runtime。

---

## 0. 结论速览

| 验收项 | 结果 |
|---|---|
| 1. 原报告指出的日期缺失问题修复 | ✅ **泄漏被防**：`3月10日（二）`等「月日+星期→唯一匹配 2026 过去年」的已演旧场，被 past-gate 丢弃，不再以 `date=None` 进交付 |
| 2. 正常日期记录不受影响 | ✅ 56 项 SZSO 定向全绿；全量 1684 passed / 2 既有失败 / 3 skip，零新增 |
| 3. 日期无法可靠解析时仍保持缺失、不猜日期 | ✅ `event_date` 恒为 None；歧义/无唯一过去年/未来年→保留 NEEDS_CHECK，不补、不丢 |
| 4. 相关定向测试通过 | ✅ `test_szso_adapter.py` **56 passed**（49→56，+7 新测试）；相关 `test_phase2_s5_szso_program` 14、`test_m3_szso_runtime_e2e` 11、`test_wu_gzsz_adapter` 18 全过 |
| 5. 回归（实际运行） | ✅ 全量 `pytest tests/`：**1684 passed / 2 failed / 3 skipped**（2 failed=既有无关：frozen_publisher、NCPA source_url） |
| 6. 改文件/原因/命令 | 见 §1/§4 |

---

## 1. 实际修改文件（最小集）

| 文件 | 修改 | 原因 |
|---|---|---|
| `chordin_event_crawler/sources/szso.py` | 新增 3 个私有辅助（`_WEEKDAY_CHAR`/`_WEEKDAY_TO_INT`/`_md_with_weekday`/`_yearless_date_uniquely_past`）+ `SZSOConcert.is_known_past` 字段 + `parse_detail(today=...)` 计算 `is_known_past` + `build_event_from_concert` 两个最小改动 | 根因报告 §4.3 已确认次级缺陷 + 建议 A/B（总控批准） |
| `chordin_event_crawler/tests/test_szso_adapter.py` | 更新 2 个既有测试（山海湾现为「已演旧场被丢弃」/venue 改由 `_detail` 断言）+ 新增 6 个定向测试 | 覆盖明确定为历史场次/歧义保留/建议 B 时间保留 |

**未动**：任何 Frozen Core、其他来源 Adapter、推荐/identity/dedup、`current_run.json`。

---

## 2. 建议 A 实现（星期唯一匹配过去年 → 丢弃旧场）

**逻辑（sources/szso.py）**：
- `_md_with_weekday(visible)`：取第一条「`N月N日` + 同行周[几]」的年缺失日期，返回 `(月, 日, weekday_int)`；无星期→None。
- `_yearless_date_uniquely_past(month, day, weekday, today)`：在 `[today.year−2, today.year+2]` 内找所有「该月日在星期 weekday」的候选年；**仅当候选年恰好 1 个**，且该年日期 `datetime<today`（已过去）时才返回 True；否则 False（歧义/无匹配/未来→不判）。
- `parse_detail`：当 `date_ is None` 且 `_md_with_weekday` 命中时计算 `is_known_past`。
- `build_event_from_concert`：`if concert.is_known_past: return []`（在既有整日 `_is_past` 门之后）。

**严格条件（总控要求）**：只有「月+日+星期」齐备、且在合理年窗内**星期唯一匹配**、且唯一匹配年为**过去**，才丢该历史场次。星期无法唯一匹配 / 年窗歧义 / 证据不足 → `is_known_past=False` → 保留 NEEDS_CHECK，**不猜、不填 `event_date`**。

**实测数据**（真实页，源自根因报告）：
- 山海湾 `3月10日（二）`：在 [2024..2028] 唯一匹配 **2026**（2026-03-10 周二；其余年 6/0/2/4）→ 现为过去 → **丢弃**。✅
- 夏夜絮语 `6月8日（一）`、爵妙之乐 `5月11日（一）`：同理唯一匹配 2026 过去 → 丢弃。✅
- 东方旭日：无日期 token、无星期 → `is_known_past=False` → 保留 NEEDS_CHECK（诚实，源端本就介绍页）。✅

---

## 3. 建议 B 实现（date=None 时保留已解析 start_time）

**逻辑**：`build_event_from_concert` 中，`build_event(candidate, city=CITY)` 之后、重推指纹之前：
```python
if event.event_date is None and start_time:
    event.start_time = start_time
```
因为 `build_event`（Frozen）只在 `raw_date_text` 含完整日期时才抽时间（`_parse_cn_date_text` 需 `YYYY...` 才有 time 组），`date=None` 时 `raw_date_text` 空 → start_time 被丢。此改动在适配器层**直接补回已解析的 `start_time`**，`event_date` 仍为 None（不推断年份），不因此丢弃事件。重推 `event.event_id` 在之后，故时间进入指纹与 `data_status` 判定。

---

## 4. 测试命令与结果（实际运行）

### 4.1 定向（`test_szso_adapter.py`）
```
PYTHONUTF8=1 python -m pytest chordin_event_crawler/tests/test_szso_adapter.py -q
56 passed
```
- 更新：`test_undatable_event_routes_to_needs_check_not_future`（现用「9月15日（周六）无唯一年→保留 NEEDS_CHECK」）、`test_garbage_venue_becomes_full_venue`（venue 改由 `_detail` 断言，因山海湾现为已知过去已丢）。
- 新增：
  - `test_yearless_weekday_uniquely_past_is_dropped`（山海湾唯一匹配 2026 过去→丢弃）
  - `test_yearless_not_uniquely_determined_kept_needs_check`（9月15日（周四）无唯一年→保留）
  - `test_yearless_weekday_invalid_date_kept_needs_check`（2月30日无效日期→保留）
  - `test_yearless_weekday_future_kept_not_dropped`（从 2026-01-01 看，3月10日（二）唯一匹配 2026 但尚未来→保留）
  - `test_yearless_kept_event_preserves_parsed_start_time`（建议 B：保留 20:00，event_date 仍 None）
  - `test_undatable_event_routes_to_needs_check_not_future` 内 `_events_from_html` 辅助（新增 helper）

### 4.2 相关回归
```
test_phase2_s5_szso_program.py  : 14 passed
test_m3_szso_runtime_e2e.py     : 11 passed
test_wu_gzsz_adapter.py         : 18 passed
```

### 4.3 全量（实际运行）
```
PYTHONUTF8=1 python -m pytest chordin_event_crawler/tests/ -q
1684 passed / 2 failed / 3 skipped
```
- 2 failed 均为**既有、无关**（不 import SZSO 改动）：
  - `test_success_via_frozen_publisher`（既有 frozen_publisher 基准）；
  - `test_ncpa_carries_verified_concert_hall_url`（NCPA source_url，M6 修正后的既有失配）。
- **零新增失败**。

> 本报告为**实际运行结果**（非静态分析）；未运行全量来源 Runtime（边界）。

---

## 5. 边界遵守确认

- ✅ 未改 Frozen Core（event/dedup/build_event/validate/lifecycle 等，mtime 均未变）。
- ✅ 未改推荐规则、Event identity、dedup。
- ✅ 未改其他来源 Adapter。
- ✅ 未改 `current_run.json`、未正式发布。
- ✅ 未重复全量来源调查、未重新设计 SZSO Adapter。
- ✅ 未猜日期：`event_date` 在无法可靠解析时恒为 None；「年份」仅用于「过去丢弃」决策，绝不落库。
- ✅ 最小改动（仅 1 个 source + 1 个 test 文件）、无过度防御扩展、无多余 hash/SHA。

---

## 6. 结论

根因报告 §4.3 的**次级关键缺陷（date=None 绕过 past-gate 致 2026 旧场泄漏）** 已由建议 A 修复（星期唯一匹配过去年→丢弃），**已演旧场不再以 `date=None` 进交付**；建议 B 补回 `date=None` 时被丢弃的已解析 `start_time`。其余日期**如实保持缺失**（歧义/无匹配/未来→NEEDS_CHECK），不猜不补。正常日期记录、相关回归、全量测试全部通过，零新增失败。

**完成后停止；等待总控验收；未自行发布。**
