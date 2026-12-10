# M5-S1-S3 — 冻结测试契约同步实施报告

**任务性质：** 最小实施（已授权）
**实施日期：** 2026-11-21
**唯一修改文件：** `chordin_event_crawler/tests/test_m4_s4_s2_read_current.py`
**依据：** M5-S1-S2 只读审查（`SAFE_TO_AUTHORIZE`，路线 A）+ 任务书授权

---

## 一、最终结论

**`PASS`**（无阻塞）

## 二、唯一修改内容

在 `test_m4_s4_s2_read_current.py` 的 `CSV_COLS` 列表**末尾追加三字段**，将测试预期从 19 列同步到 22 列：

```python
CSV_COLS = [
    "source", "evidence_level", "event_id", "event_date", "event_time", "city",
    "venue", "event_name", "music_scope", "data_status", "ticket_status",
    "program", "performers", "is_recommendable", "latest_obs_id",
    "recommendation_status", "review_reason", "ticket_label", "ticket_saleable",
    "source_url", "ticket_price", "venue_hall",
]
```

**仅此一处改动。** 未修改任何生产代码、消费者、渲染器、发布器、其他测试文件、冻结记录、Notion；未启 Runtime、未采集；未新增字段 / 未扩大测试范围 / 未新增审计指标。

## 三、验证结果

| # | 验证项 | 结果 |
|---|---|---|
| 1 | `test_success_via_frozen_publisher`（原失败项） | ✅ **PASSED**（转绿） |
| 2 | M5-S1-S1 原定向套件（filter/publish/consumer/renderer） | ✅ **88 passed / 2 skipped / 0 failed**（此前 87p/2s/1f） |
| 3 | 原有精确列集断言是否保留 | ✅ `:166` 仍为 `assert set(res["rows"][0].keys()) == set(CSV_COLS)`（严格 `==`，未改） |
| 4 | 缺失必需列测试 `test_csv_missing_required_column` | ✅ **PASSED**（22 项 `CSV_COLS` 下去 `ticket_saleable` 仍触发 `ERROR_CSV_INVALID`） |

## 四、阻塞情况

**无。** 全绿。

## 五、结论

唯一修改（`CSV_COLS` 追加三字段）完成并验证通过；精确契约校验意图保留；无其他失败或阻塞。判定 **`PASS`**。
