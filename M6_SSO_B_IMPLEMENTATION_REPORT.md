# M6 — SSO 方案 B：正式实施报告（Implementation Report）

- 日期：2026-11-24
- 性质：**最小范围实施**。仅授权改动两个文件；未做真实采集/真实发布/未改 current pointer；未绕 1125；未改任何冻结/共享/质量/推荐/发布层；未用文件哈希/指纹作为验收手段。
- 依据：`M6_SSO_B_MINIMAL_IMPLEMENTATION_PLAN.md`（READY_FOR_AUTHORIZATION）+ 授权书（AUTHORIZED）。

---

## 1. 修改文件及具体逻辑

### 1.1 `chordin_event_crawler/sources/sso.py` — `build_events()` 收尾门禁

**改动前（原 298-299 行）：**
```python
apply_lifecycle(event, discovery_title=event.event_name)
if schedule.temporary_error or price_payload is None:
    event.data_status = DataStatus.NEEDS_CHECK
```

**改动后（现 297-305 行）：**
```python
apply_lifecycle(event, discovery_title=event.event_name)
# M6-B: a schedule 1125 temporary error no longer forces NEEDS_CHECK.
# ticket_status is already honestly UNKNOWN in that path, and data_status
# is handed back to validate() per the existing rules (6 fields full +
# scope in ALL => VERIFIED). price absence still independently maintains
# NEEDS_CHECK, so a recovered schedule does NOT relax the price gate.
if price_payload is None:
    event.data_status = DataStatus.NEEDS_CHECK
```

逻辑要点：
- **仅移除** `schedule.temporary_error` 触发臂；**保留** `price_payload is None` 触发臂（price 缺失仍独立维持 NEEDS_CHECK，不因 schedule 恢复而放宽）。
- 门禁改动只是**不再覆盖** `validate(event)`（sso.py:292，先行执行）已判的 VERIFIED —— 6 字段齐全 + scope∈ALL 时仍判 VERIFIED；否则 validate 恒判 NEEDS_CHECK，行为不变。
- `parse_schedule` 对 1125 的处理（→ `ScheduleResult([], temporary_error=True)`，决定 `rows=[{}]` 单事件 + `ticket_status=UNKNOWN`）**保持不变**——这正是 B 想要的路径。
- `ticket_status` 恒如实 UNKNOWN（`map_ticket_status({})` 逐分支不命中，绝不推断 ON_SALE）。
- 顺带修正了同一函数内一条过时的 HR-3 注释（“temporary_error/price block below may still set NEEDS_CHECK” 中的 temporary_error 已不再属于该块）。

### 1.2 `chordin_event_crawler/tests/test_sso_adapter.py` — T1 改 + T2 增 + 一处必要回归更新

| 测试 | 动作 | 说明 |
|---|---|---|
| `test_schedule_1125_is_nonfatal_and_safe` | **改名并改断言** → `test_schedule_1125_retains_verified_and_unknown_ticket` | 现断言 `data_status==VERIFIED`（原为 NEEDS_CHECK）+ `ticket_status==UNKNOWN` + canonical event_id；确认 1125 不再单独降级 |
| `test_schedule_1125_classical_event_reaches_recommendation_chain` | **新增（T2）** | 同一 1125 构建路径：断言 `music_scope==CLASSICAL`、`data_status==VERIFIED`、`pipeline.recommend.is_recommendable(event) is True`（复用现成推荐链路，不重复造管道） |
| `test_detail_time_survives_missing_schedule` | **改断言 NEEDS_CHECK → VERIFIED**（必要回归更新） | 该用例传 `schedule_payload=None`，在 `build_events` 内塌缩为 `ScheduleResult([], temporary_error=True)`——语义上即 1125 无 schedule 路径。price 有、字段全 → B 下应 VERIFIED。原 `data_status==NEEDS_CHECK` 断言依赖被移除的 temporary_error 臂，故一并更新 |
| `test_price_failure_does_not_drop_event`（T3） | **不改** | 仍断言 price=None + schedule 健康 → NEEDS_CHECK（price 臂），恰好验证「price 缺失不因 schedule 状态放宽」 |

**净测试变化：1 改名+改断言、1 新增、1 处既有用例改断言（仅 data_status 一行）；其余 12 条 SSO Adapter 测试零改动。**

---

## 2. T1、T2 测试结果

```
test_schedule_1125_retains_verified_and_unknown_ticket PASSED
test_schedule_1125_classical_event_reaches_recommendation_chain PASSED
```

- T1 确认：1125 时 `ticket_status==UNKNOWN`、`data_status==VERIFIED`、canonical event_id 正确。
- T2 确认：同一路径下贝多芬/柴可夫斯基 fixture → CLASSICAL、VERIFIED、`is_recommendable is True`（可进入既有推荐链路）。

---

## 3. Price 缺失回归结果

`test_price_failure_does_not_drop_event` **PASSED** —— price=None + schedule 健康 → `ticket_status` 仍 UNKNOWN、`data_status` 仍 **NEEDS_CHECK**。**Price 缺失门禁未因 B 放宽。**

也覆盖了 `test_detail_time_survives_missing_schedule`（price 有、schedule 缺席 → VERIFIED，见 §1.2）。

---

## 4. 正常 Schedule 票务映射回归结果

| 测试 | 结果 |
|---|---|
| `test_schedule_maps_sold_out_status` | PASSED（正常 schedule → SOLD_OUT 映射不变） |
| `test_complete_detail_price_schedule_builds_event` | PASSED（schedule 健康 + price → VERIFIED，ticket_status==SOLD_OUT，逐场票态映射不变） |

正常 Schedule 分支完全未动，票态映射行为不变。

---

## 5. SSO Adapter 测试结果

```
collected 15 items
15 passed in 0.20s
```

（含 T1 改名后、T2 新增、T3 保留、以及全部既有 SSO Adapter 测试）

---

## 6. 修改范围核查

| 文件 | 动作 | 是否符合授权 |
|---|---|---|
| `chordin_event_crawler/sources/sso.py` | 门禁一处 + 注释修正 | ✅ 在授权清单内 |
| `chordin_event_crawler/tests/test_sso_adapter.py` | T1 改 + T2 加 + 1 既有用例改断言 | ✅ 在授权清单内 |
| 其余所有文件（含冻结/共享/质量/推荐/发布层、其他来源 Adapter、fixtures） | **零改动** | ✅ |

**核查：仅以上两个文件被修改（另有运行时 `__pycache__` 缓存产物，非源改动）。未修改 Event Schema、V1.3 Frozen Core 7/7、validate/classify/quality_flags/recommend/recommendation_filter/sqlite_store、各 run_*/render_*/publish_*、其他来源 Adapter。未新增候选存储、未改 current pointer、未做真实采集/发布。**

---

## 7. 全量回归（信息性）

```
full test suite: 1445 passed, 3 skipped, 1 failed
```

唯一失败：`test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`——**已通过与原始未改动 `sso.py` 对照复跑确认其为既有失败**（该用例只用 `szso` NDJSON fixture 走冻结 `publish`/`read_current` 层，完全不经过 `sso`，且 `on_sale_observed` 计数属于冻结发布层逻辑）。**该失败与本次改动无关，且位于授权范围外（不得改冻结文件），故如实记录、不处理。**

---

## 8. 已知限制

- **同日异构多场次完整性风险仍未解决**（B 的真实代码可证代价，按授权不新增防御机制）：1125 下 `rows=[{}]` 每 program 仅 1 事件，取 `detail.start_time`；Discovery/Detail 各仅含单 startTime，无法感知同 program 同天 14:00/19:30 异构多场次，另一端场次会被漏掉。现有真实数据（77 条）未观察到该场景。待真实多 session 数据出现再评估。
- 健康 Schedule 下的同日同 program 多 session id 碰撞同为正交风险（未引入去重/去歧逻辑，不新增防御）。
- 逐场售票态仍未获取（恒 UNKNOWN）；待 1125 恢复后可用 `listSchedule` 补，届时无需再改 adapter。

---

## 9. 结论

**`PASS`**

- T1/T2 通过；Price 缺失仍 NEEDS_CHECK（T3 保留）；正常 Schedule 票务映射不变；SSO Adapter 15/15 通过。
- 改动严格限于授权清单两个文件；ticket_status 恒如实 UNKNOWN 不伪 ON_SALE；未动任何冻结/共享/质量/推荐/发布层；未做真实采集/发布。
- 全量回归中 1 个既有失败（冻结发布层）经对照确认为改动前即存在、与本次无关，如实记录。

**已完成并停止。未进行真实采集、未发布、未改 current pointer，等待独立审查。**
