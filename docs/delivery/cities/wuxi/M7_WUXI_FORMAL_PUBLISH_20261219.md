# M7 无锡双来源 正式发布（2026-12-19）

- **交付**：无锡双来源（`wxdjy` 无锡保利 + `wuxisymphony` 无锡交响）正式接入 M4 推荐链
- **正式运行 ID**：`20261219-052837-025877`
- **指针**：`M4_S3_CURRENT/current_run.json` 已切换至 `20261219-052837-025877`
- **基线**：上一条 delivery `20261217-072857-595905`（20 源）carry-forward
- **today**：`2026-12-19`（`local_today=2026-12-19`，`window_days=30`）

---

## 一、正式运行结果

### wxdjy（无锡保利平台，`run_wxdjy.py --real`, RUN_ID `94466331…`）

| 指标 | 值 |
|---|---|
| Event（历史门后 today=2026-12-19）| **26** |
| data_status VERIFIED | 7（其中 CLASSICAL 4 / MIXED 1 / NON_CLASSICAL 2）|
| data_status NEEDS_CHECK | 19（无曲目/钟点证据，诚实留查）|
| **is_recommendable（VERIFIED AND CLASSICAL）** | **4** |
| ticket_status | 全 UNKNOWN（保利 stopSale 歧义不虚构）|

recommendable 4 条：克莱德曼(12-20)、唐寅舞剧(12-31)、唐寅舞剧(01-01)、马克西姆(01-24)。

### wuxisymphony（无锡交响乐团，`run_wuxisymphony.py --real`, RUN_ID `006b6850…`）

| 指标 | 值 |
|---|---|
| Discovery 无锡场次（城市门后）| 71（自 76 topic，排除外地巡演停靠）|
| Event（历史门后）| **2** |
| data_status VERIFIED / NEEDS_CHECK | 2 / 0 |
| music_scope CLASSICAL | 2 |
| **is_recommendable** | **2** |
| ticket_status | 全 UNKNOWN |

recommendable 2 条：2027无锡新年音乐会(01-01)、《天方夜谭》(01-16)。

---

## 二、正式 M4 输出（22 源合并, today=2026-12-19）

`m7_wuxi_formal_publish_driver.py` carry-forward 20 源 + 新增 wxdjy/wuxisymphony 2 源
（evidence_level=REAL_RUNTIME）。

```
rebuild                  : PASS
runs_rebuilt             : 22
observations             : 897
events_projected         : 887
recommendable_rows       : 196
status_counts            : INCLUDED=75  OUTSIDE_WINDOW=112  NEEDS_REVIEW=9
on_sale_subset_count     : 29
run_id_conflicts         : {}（无）
cross_source_fid_groups  : 10
```

**无锡进推荐链**：正式 CSV 中 `city=无锡` 共 **6 条 recommendable**（5 INCLUDED + 1 窗外）：

| source | 日期 | 事件 | 状态 |
|---|---|---|---|
| wxdjy | 2026-12-20 | 爱·永恒—理查德·克莱德曼2027新年钢琴音乐会无锡站 | INCLUDED |
| wxdjy | 2026-12-31 | 中国歌剧舞剧院 舞剧《垂虹别意·唐寅》 | INCLUDED |
| wxdjy | 2027-01-01 | 中国歌剧舞剧院 舞剧《垂虹别意·唐寅》（另一场）| INCLUDED |
| wuxisymphony | 2027-01-01 | 2027无锡新年音乐会 | INCLUDED |
| wuxisymphony | 2027-01-16 | 《天方夜谭》锡交锡骄系列 | INCLUDED |
| wxdjy | 2027-01-24 | 2027马克西姆“边界Ⅱ”古典跨界钢琴 | OUTSIDE_WINDOW（出窗）|

---

## 三、其他城市回归（零异常）

以 **today=2026-12-19** 固定日期，对比「仅 20 源」与「22 源（+无锡）」两次 rebuild：

| 指标 | 20源 only | 22源（+无锡）| 无锡贡献 |
|---|---|---|---|
| recommendable | 190 | 196 | **+6** |
| INCLUDED | 70 | 75 | **+5** |
| OUTSIDE_WINDOW | 111 | 112 | **+1**（马克西姆出窗）|
| NEEDS_REVIEW | 9 | 9 | 0 |
| on_sale | 29 | 29 | 0（无锡全 UNKNOWN）|

→ **20 源部分加无锡前后完全一致**：无锡接入不改变任何现有城市推荐数据；6 条净增量
（5 INCLUDED + 1 窗外）全部来自无锡。

### 与上一条 delivery（2026-12-17）的差异说明

正式 INCLUDED 由 79 → 75、on_sale 由 31 → 29，这是 **today 从 2026-12-17 自然推进到
2026-12-19**（30 天窗口向前滚动 2 天）导致的既有事件滑出 INCLUDED 窗 / 票态刷新，属数据的
实时性，非由无锡引起；无锡接入只做 +5 INCLUDED 净增量。**不修改任何数据去匹配旧数字**。

---

## 四、历史场次过滤 / 身份去重

- 两 runner 均以 `--today 2026-12-19` 做历史门，丢弃 before-today 场次：wxdjy 26 条、
  wuxisymphony 2 条全为今天及以后。
- 跨源身份：`cross_source_fid_groups=10`（22 源中既有跨源重复收敛，非本任务新增逻辑）；
  《天方夜谭》在 wxdjy 与 wuxisymphony 双渠道出现，经冻结 F 身份收敛同一 canonical id，正式
  CSV 中不双计（无锡仅 1 条天方夜谭）。

---

## 五、验收对照

| 验收项 | 结果 |
|---|---|
| wxdjy 正式运行 | ✅ 成功，26 Event（RUN_ID 94466331）|
| wuxisymphony 正式运行 | ✅ 成功，2 Event（RUN_ID 006b6850）|
| 无锡城市归属 | ✅ `city=无锡`；`CITY_TZ["无锡"]=Asia/Shanghai`、`_CITY_CANONICAL` 生效 |
| 历史场次过滤 | ✅ 无异常（--today 2026-12-19 历史门）|
| Event 身份与去重 | ✅ 无异常；天方夜谭跨源不双计 |
| VERIFIED / CLASSICAL | ✅ 符合既有规则（VERIFIED AND CLASSICAL → recommendable，未放松）|
| M4 推荐结果 | ✅ 真实正式结果：196 条 recommendable，无锡 6 条 |
| 其他城市回归 | ✅ 20 源加无锡前后完全一致，零回归 |
| current_run | ✅ 指向 `20261219-052837-025877`（local_today=2026-12-19）|

---

## 六、测试

全量 `2162 passed / 3 skipped`（3 个 skips 为既有 Windows symlink 权限，与本交付无关；
无锡双源相关 13+8 项 adapter 测试 + 城市支持 5 项均已包含在 2162 中）。

---

## 七、回滚依据

- 旧指针 delivery `20261217-072857-595905` 完整保留于 `M4_S3_RUNS/`；如需回滚，将
  `M4_S3_CURRENT/current_run.json` 指回旧 delivery 即可（未删除、未覆盖任何历史归档）。
- 正式 delivery `20261219-052837-025877/inputs/` 含 22 个源 NDJSON 的不可变审计副本。
