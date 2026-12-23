# M6 — SSO 方案 B：最小实施方案确认（Minimal Implementation Plan）

- 日期：2026-11-24
- 性质：**纯只读实施方案确认**。未修改任何代码/测试/配置/数据/报告；未发网络请求；未重跑爬虫/测试；未发布、未改 current pointer；未使用 hash/指纹；未绕过 1125；未扩大审查范围。本计划仅描述「若授权后」如何最小改动，不实施。
- 依据：`M6_SSO_TICKET_STATUS_DECOUPLING_FEASIBILITY_REVIEW.md`（上一轮可行性裁决：方案 B 最符合架构）。
- **最终判断：`READY_FOR_AUTHORIZATION`（带明确边界）** —— 方案 B 以最小范围（仅 `sources/sso.py` + 对应 SSO Adapter 测试）即可落地，不触碰任何冻结/共享/质量/推荐/发布层，且推荐链路与票务展示的相关行为已由既有测试覆盖、无需新增重复测试。唯一真正需要改动的既有断言是 `test_schedule_1125_is_nonfatal_and_safe`。

---

## 1. 最小修改位置及具体逻辑

### 1.1 唯一代码改动点：`sources/sso.py` → `build_events()` 的 收尾门禁（现 298-299 行）

现行为：
```python
        apply_lifecycle(event, discovery_title=event.event_name)
        if schedule.temporary_error or price_payload is None:
            event.data_status = DataStatus.NEEDS_CHECK
```

**方案 B 的最小改动**：仅移除 `schedule.temporary_error` 触发臂，**保留 `price_payload is None` 触发臂不变**：
```python
        apply_lifecycle(event, discovery_title=event.event_name)
        # M6-B: schedule 1125 不再强制降级（ticket_status 已如实 UNKNOWN，
        # data_status 交回 validate() 按既有规则判定）；
        # price 缺失仍独立维持 NEEDS_CHECK（不因 schedule 恢复了就放宽）。
        if price_payload is None:
            event.data_status = DataStatus.NEEDS_CHECK
```

关键语义（逐条核实）：
- `validate(event)` 在 `sso.py:292` **先行**执行：6 字段齐 + scope∈ALL → VERIFIED；否则 NEEDS_CHECK。门禁改动只是**不再覆盖** validate 已判的 VERIFIED。
- `schedule.temporary_error` 在 `build_events` 内**仅用于这一个 data_status 覆盖**，其余分支（`rows = schedule.sessions or [{}]`、`ticket_status = map_ticket_status(row) ...`）不受影响。移除该臂**不改变任何其他校验逻辑**（核实：门禁行是 adapter 中唯一消费 `schedule.temporary_error` 的地方）。
- `parse_schedule` 对 1125 的处理（→ `ScheduleResult([], temporary_error=True)`，sso.py:216-220）**保持不变**——它同时决定了 `rows=[{}]`（单事件）与 `ticket_status=UNKNOWN`（见 §3），这两个行为在 B 下**正是我们想要的**，无需改动。
- real 模式（`run_sso_offline.py --real`）经 `sso._post(SCHEDULE_PATH)` 取**原始 JSON** 再交 `parse_schedule` 处理 1125 → temporary_error；**不改 fetch/parse 层，不改 `run_sso_offline.py`**。

### 1.2 不做的事（边界内明确）
- **不**改动 `validate.py`/`classify.py`/`quality_flags.py`/`recommend.py`/`recommendation_filter.py`/`sqlite_store.py`/`models/event.py`——全部冻结/只读，且在 B 下无需改动（VERIFIED 门与可推荐门本就与 ticket 无关）。
- **不**改 `run_sso_offline.py`/`run_m4_s3_recommendations.py`/`render_m4_s3_current.py`/`publish_m4_s3_current.py`——下游无改动需求。
- **不**新增候选存储、**不**绕 1125、**不**伪造票态、**不**扩大来源范围。
- **不**动其他来源 Adapter。

---

## 2. 修改前后行为对照

| 场景 | 现行为（改动前） | 方案 B（改动后） |
|---|---|---|
| Schedule=1125，price 有，字段全，scope 有效 | NEEDS_CHECK（门禁覆盖 validate 的 VERIFIED） | **VERIFIED**（ticket_status=UNKNOWN） |
| Schedule=1125，price 有，scope=None | NEEDS_CHECK | **NEEDS_CHECK**（validate 恒判，未变） |
| Schedule=1125，price 缺（`price_payload is None`），字段全 | NEEDS_CHECK（两条触发臂） | **NEEDS_CHECK**（仅 price 臂，保留） |
| Schedule 正常，price 有，字段全 | VERIFIED（+ 逐场票态映射） | **VERIFIED**（行为不变） |
| Schedule 正常，price 缺 | NEEDS_CHECK（price 臂） | **NEEDS_CHECK**（不变） |
| 标题含「取消/延期」 | NEEDS_CHECK（HR-3 lifecycle，先于门禁） | **NEEDS_CHECK**（apply_lifecycle 不变，测试仍在） |

对 77 条真实运行的重算（§4 的既有结论，此处复核一致）：
- 现 77/77 NEEDS_CHECK → 改动后 **55 VERIFIED / 22 NEEDS_CHECK**。
- 其中 **48 条 CLASSICAL** 达可推荐（VERIFIED+CLASSICAL）；6 MIXED + 1 NON 不可推荐；10 None-scope + 12 无价 恒不可推荐。
- **净效果 = 新增正确推荐（0→至多 48），不移除任何既有推荐、不改变任何既有事件的可推荐性。**

---

## 3. UNKNOWN 票务状态的完整流转（逐级核实）

1. **adapter 层**：`build_events` 中 `ticket_status = map_ticket_status(row) if row else TicketStatus.UNKNOWN`（sso.py:257）。1125 时 `rows=[{}]`，`row={}` → `map_ticket_status({})` 逐分支均不命中（无 full/已约满/售罄 字样、`allowBuy` 空、无 不可售/showStatus）→ 返回 **UNKNOWN**。**绝非 ON_SALE**——`map_ticket_status` 只有 `allowBuy∈{y,yes,true,1}` 才返回 ON_SALE，`{}` 的 allowBuy 为 None 不命中。
2. **schema 层**：`models/event.py:65` 默认 `ticket_status = TicketStatus.UNKNOWN`；无任何默认值会将 UNKNOWN 改为 ON_SALE。
3. **SQLite 投影**：`sqlite_store` 原样投影 `ticket_status` 列；`is_recommendable` 派生列只看 `data_status+music_scope`（sqlite_store.py:156-157），与 ticket 无关。
4. **正式推荐**：`run_m4_s3_recommendations.py` 以 `WHERE is_recommendable=1` 读推荐行（含 VERIFIED+CLASSICAL），`recommendation_filter.classify` 将 UNKNOWN → `recommendation_status`（默认 INCLUDED/NEEDS_REVIEW 视交叉而定，**绝不因 UNKNOWN 剔除**）、`ticket_label="票务未知"`、`ticket_saleable=False`（规则 3）。
5. **渲染**：`render_m4_s3_current.py` `_ticket_display` 仅 ON_SALE →「来源报告可售（以购票页为准）」、FREE_RESERVATION→「需预约」，**其余（含 UNKNOWN）→「票务状态暂未确认」**，且事件仍留在列表（render 不因票态过滤事件）。
6. **发布**：publish 层不区分 ticket_status，照常归档/原子指针。

**结论：UNKNOWN 全程如实流转，从不被改写为 ON_SALE；可推荐仅由 VERIFIED+CLASSICAL 决定；票务未知在正式推荐列表中明确显示，且恒不在 ON_SALE 子集。**

---

## 4. 同日多场次风险及证据（仅代码/数据可证）

### 4.1 1125 下的塌缩（B 的真实代价，代码可证）
- `sso.py:251`：`rows = schedule.sessions or [{}]`。1125 → `sessions=[]` → `rows=[{}]` → **每 program 仅产 1 个事件**，日期/时间取 `detail.start_time`（sso.py:254-255）。
- 对**跨日多场次**：Discovery 已把（一）（二）（三）/screening 拆成独立 program 行（各携独立 startTime，见可行性复审 §1.2），故跨日场次不被塌缩——77 条内迪欧蒂玛三场、哈姆雷特三场各为独立事件。
- 对**同日异构多场次**（同 program 同一天 14:00 与 19:30）：Discovery/Detail 各只含**单** startTime，无法感知；1125 下会产生**单一事件**（取该 program 的 startTime），**另一端场次被漏掉**。
- **证据边界**：77 条真实运行中**未观察到同日异构场次**（数据无此案例）；塌缩风险是**代码可证的路径能力**，是否实际丢失场次取决于未来是否出现同日多场次节目——现有数据无法证明其当前发生。**按任务要求，仅报告此代码可证事实，不新增防御机制。**

### 4.2 健康 Schedule 下的同 id 碰撞（与 B 正交，仅提示不处理）
- 若某 program 在同一天有 2 个 session（Schedule 健康时 `rows=2` 行、playDate 相同），`build_events` 两次都以 `detail.start_time` 作 start_time（**不取 row.playTime**，sso.py:255）→ 两行生成**相同 event_id**（`make_event_id` 键=city|date|time|venue|name，dedup.py:43-60）。
- 这是**代码可证的**路径，但与方案 B 无关（B 只改 1125 分支；Schedule 健康路径不动）。SSO fixtures/tests 仅覆盖单 session（`schedule_21756.json` 1 行、`test_schedule_maps_sold_out_status` 断言 len==1），**多层 session 行为无 fixture/test**。
- **处理决定**：B 不引入同日异构 session 去重/去歧逻辑——那是「为未证明会发生的场景加防御」，违反「不增加理论性防御机制」。作为已知限制记录，待真实数据出现多 session 案例再评估。

---

## 5. 最小测试清单及已有覆盖情况

任务要求「只列真正必要的、优先复用现有结构、已覆盖不重复」。逐项核对 `test_sso_adapter.py` / `test_m4_s3_recommendation_filter.py` / `test_recommend.py`：

**必须新增/修改（SSO Adapter 层，唯一行为变化处）：**

| # | 测试 | 必要性 | 说明 |
|---|---|---|---|
| T1 | **修改** `test_schedule_1125_is_nonfatal_and_safe` | 必须 | 现断言 `data_status==NEEDS_CHECK`（改动前行为）；B 下该场景应断言 `VERIFIED`、`ticket_status==UNKNOWN`、canonical event_id、needs_check 不再。**更名为** `test_schedule_1125_retains_verified_and_unknown_ticket`（或同文件内改断言） |
| T2 | **新增** 1125 且 CLASSICAL → 可推荐链路可达 | 轻量 | 在 T1 同一构建路径上断言 `music_scope==CLASSICAL`（该 fixture `detail_21756.json` 含贝多芬/柴可夫斯基 → CLASSICAL）并（可选）断言 `recommend.is_recommendable(event)` 为真。**不重复造推荐管道**，仅用现成 `pipeline.recommend.is_recommendable` |
| T3 | **不改** `test_price_failure_does_not_drop_event` | 保留 | 已断言 price=None 且 schedule 健康 → NEEDS_CHECK（price 臂）。B 保留 price 臂 → 此断言**仍正确，保持不变**，恰好验证「price 缺失不因 schedule 状态放宽」 |

**已覆盖、不新增（复用既有）：**

| 场景 | 既有测试（无需新增） |
|---|---|
| Schedule 正常 + price + 字段全 → VERIFIED + 票态映射 | `test_complete_detail_price_schedule_builds_event`（断言 VERIFIED + SOLD_OUT 映射） |
| Schedule 正常票态映射不受影响 | `test_schedule_maps_sold_out_status` |
| 1125 不崩、canonical event_id、ticket UNKNOWN | `test_schedule_1125_is_nonfatal_and_safe`（T1 改断言后仍覆盖 id/UNKNOWN） |
| VERIFIED+CLASSICAL+UNKNOWN **进正式推荐列表** | `test_m4_s3_recommendation_filter.py` §3「UNKNOWN ticket stays in main list」+ `test_recommend.py` 的 `is_recommendable=VERIFIED+CLASSICAL` |
| **显示票务未知** | `test_m4_s3_recommendation_filter.py` §3：`ticket_label=="票务未知"` |
| **排除在 ON_SALE 子集外** | §3 同用例：`ticket_saleable is False`；§4/§6 覆盖 ON_SALE/SOLD_OUT/NOT_ON_SALE/CLOSED |
| 取消/延期标题 → NEEDS_CHECK | `test_cancel_marked_title_is_not_recommendable` / `test_postponed_marker_in_title_flags_needs_check`（HR-3，B 下不变） |

**净新增测试数量：T1 为「修改既有断言」，T2 为一个轻量新增；无其他新增。** 推荐链路的票态行为不新增任何测试（已在 `test_m4_s3_recommendation_filter.py` §3 完整覆盖）。

---

## 6. 修改文件范围

| 文件 | 动作 | 类型 |
|---|---|---|
| `chordin_event_crawler/sources/sso.py` | 改 `build_events` 门禁（sso.py:298-299）| 非冻结 Adapter |
| `chordin_event_crawler/tests/test_sso_adapter.py` | 改 T1 断言 + 加 T2 | SSO Adapter 测试 |

**全部其他文件（含 `models/event.py`、V1.3 Frozen Core 7/7、`validate.py`/`classify.py`/`quality_flags.py`、`recommend.py`/`recommendation_filter.py`、`sqlite_store.py`、各 `run_*.py`/`render_*.py`/`publish_*.py`、其他来源 Adapter、fixtures）不动。**

---

## 7. 可能影响及明确不处理的事项

### 7.1 可能影响（如实）
- **正式推荐产出增加**：0 → 至多 +48 CLASSICAL（需一次真实运行核对 48 条无同名/跨源重复；本计划只读未运行）。这会改变交付 CSV/渲染内容。
- **数据可信度语义变化**：VERIFIED 现不再隐含「Schedule 已确认该场次 + 在售」，仅隐含「6 字段完整+scope 有效」——这与 GSO/SZSO/SZDJY 的既有 VERIFIED 语义一致（它们也从无票态）。
- **票务展示**：新增的推荐事件将显示「票务状态暂未确认」（非可售），不影响既有 ON_SALE 展示。

### 7.2 明确不处理（边界内声明）
- **同日异构多场次的枚举/去歧**（§4.1/§4.2）——不新增防御，待真实数据出现再评估。
- **`scheduleDateList` 接入**——本轮不将其接入 sso.py（仅记录为未来日期交叉验证选项，需另行立项）。
- **逐场售票态获取**——仍待 1125 恢复；B 不绕过、不伪造（ticket 恒 UNKNOWN）。
- **10 条 None-scope / 12 条无价**——不因 B 放宽（质量规则不变）。
- **1125 低频监视**——维持既有建议（恢复后可用 `listSchedule` 补逐场票态，届时无需再改 adapter）。

---

## 8. 最终判断

**`READY_FOR_AUTHORIZATION`（带明确边界）。**

方案 B 可通过**最小范围**（仅 `sources/sso.py` 一处门禁 + 对应 SSO Adapter 测试 1 改 1 加）落地：
- 三维度解耦由现成 `validate`/`recommend` 规则承担，**零冻结/共享/质量/推荐/发布层改动**；
- 1125 时 `ticket_status` 恒 UNKNOWN（绝非 ON_SALE），UNKNOWN 的完整流转已被既有测试覆盖；
- price 缺失与 Schedule 1125 **继续区别处理**（price 臂保留，不因 1125 放宽 price 门槛——T3 既有测试可证）；
- 推荐链路（VERIFIED+CLASSICAL+UNKNOWN 进正式列表 / 显示票务未知 / 排除 ON_SALE 子集）**已被 `test_m4_s3_recommendation_filter.py` §3 完整覆盖，不新增重复测试**；
- 修改边界严格限于第 6 节两个文件；同日异构 session 风险作为已知限制记录，不增加理论防御。

**授权前须已知悉的取舍**：B 是有意的「以票态/场次枚举确证，换取可靠信息进入既有推荐机制」的产品决定——VERIFIED 语义将与其他无票态来源（GSO/SZSO/SZDJY）对齐，而非降低任何已文档化质量门（VERIFIED 门与可推荐门从未含 ticket）。

本任务严格只读，仅产出本计划；未实施、未发布。已完成并停止，等待独立审查与后续授权。
