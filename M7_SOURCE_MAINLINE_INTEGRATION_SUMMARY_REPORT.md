# M7 来源主链接入收尾 — 总结报告（东艺集成 + 全国源接入）

**生成日期**：2026-11-26
**仓库根**：`<HOME>\Documents\Chordins\chordin_event_crawler`
**性质**：本次会话已完成工作的收尾总结（offline，未发布、未真实采集）

> 说明：用户口述记忆为本批"接入乐游上海和东方艺术中心"。经文件系统核对，本次实际改动对象为
> **东方艺术中心（SHOAC）接入收尾** + **KAJIMOTO / 吴氏策划 / Anticket 三条全国来源主链接入**；
> **乐游上海（`run_leyou_shanghai.py`）是 M3-S2 已接入的既有主链源，本次未改动、保持**。
> 详见 §0 与 §5。

---

## 0. 你记忆里的"乐游上海 + 东艺" vs 本次实际改动

| 来源 | 你记忆中的角色 | 实际状态 | 本次是否改动 |
|---|---|---|---|
| 东方艺术中心（SHOAC） | 本次接入对象 | 已实现+真实采集验证（M7）；**本次完成发布准备/读路径集成收尾** | ✅ **本次接入收尾** |
| 乐游上海（Meet in Shanghai） | 本次接入对象 | **M3-S2 已接入主链**，`sources/leyou_shanghai.py` + `scripts/run_leyou_shanghai.py` FROZEN | ⛔ 未改动，保持 |
| KAJIMOTO | （未提及） | 适配器全国化（上海/北京/香港）+ 新增 `run_kajimoto.py` | ✅ 本次接入 |
| 吴氏策划 | （未提及） | 多城适配器保持 + 新增 `run_wu_promotion.py` | ✅ 本次接入 |
| Anticket | （未提及） | 语义保持 + 新增 `run_anticket.py` | ✅ 本次接入 |

**结论**：乐游上海早已在产线上，本次没有需要报告的新工作；本次实际新增的是 **SHOAC 集成收尾 + 三条全国源主链接入**。本报告如实反映后者。

---

## 1. SHOAC（东艺）接入收尾 — 完成情况

**产出脚本**：`scripts/prepare_shoac_publish.py`（新增，零既有文件改动）
**运行产物**：`.m7_shoac_integrate_run_20261126_221719/`（含 `shoac_integration_summary.json`）

- 把既有真实采集 run（`.m7_shoac_real_run_20261126_1346`，75 事件）**接入正式推荐/发布准备读路径**，但不重爬（无需 `--real`）、不发布（`current_run.json` / `M4_S3_RUNS` 均不 touch）。
- **唯一阻塞**：SHOAC detail 返回 `cityName="上海市"`，而冻结的产品过滤（`recommendation_filter.CITY_TZ`）及其余上海源都用字面 `上海`，导致 75 条全部 `NEEDS_REVIEW("未知城市")`。
  - 修复方式**不碰冻结 Core**：`pipeline.dedup.make_event_id` 已通过 `normalize_city` 将 `上海市`/`上海` 折叠到同一 `event_id`，故仅把派生副本的 `event_json.city` 归一到 `上海`，`event_id/obs_id/source_url/时间/厅/票价/票态` 全部保留，`snapshot_hash` 用冻结 `_snapshot_hash` 重算。原 NDJSON 不改写。

**实测结果（本轮复验，rebuild PASS）**：

| 读路径 | rebuild | 观察 | 事件 | recommendable | INCLUDED / OUTSIDE_WINDOW |
|---|---|---|---|---|---|
| SHOAC 单独 | PASS | 75 | 75 | **18** | 15 / 3 |
| 集成（+ 现有 8 个交付输入） | PASS | 574 | 544 | **86** | 55 / 31 |

- SHOAC 交叉表：`VERIFIED|CLASSICAL` 18、`NEEDS_CHECK|None` 51、`VERIFIED|MIXED` 3、`VERIFIED|NON_CLASSICAL` 3；排除主因 `music_scope!=CLASSICAL`（57）。
- SHOAC 窗内 15 场（11-28 … 12-26）含 星河旅馆 / 柴可夫斯基之夜(11-30) / 拉赫玛尼诺夫之夜(12-03) / 巴赫×苏轼 / 贝多芬命运 等，ticket 全 `ON_SALE`。
- **未发布**：正式发布是独立授权动作，本次到此为止；发布前已就绪。

## 2. KAJIMOTO — 全国化 + 主链接入

- `sources/kajimoto.py`：`CHINA_CITY_SET` `{上海,北京}` → `{上海,北京,香港}`；仍只取结构化 `city／venue` 前缀判城市，**不从场馆名反推**。
- 真实全量 schedule 捕获（355 卡）证实 KAJIMOTO 中国区域实际仅呈现上海/北京/香港，**无成都/广州/四川等**（`四川大剧院` 是场馆非城市）。
- 新增 `scripts/run_kajimoto.py` + `fixtures/kajimoto/schedule_full.html`；`test_kajimoto_adapter.py` 22 → **29**（+7：香港识别、全国城市、混合过滤、全量 schedule…）。
- 离线 run：rebuild OK、三态收尾完整。
  - ⚠️ **如实观察**：`schedule_full.html` 中的中国场次均为**历史日期**（2025-03 北京/香港、2025-11 上海）。用**今日（2026-11-26）**跑离线会被 past-date gate 合理过滤 → `EVENTS_RECORDED=0`。此前验证的 `=5` 是用当季 `--today` 离线验证得到，非 bug。**当前/未来场次需 `--real` 真实采集**。

## 3. 吴氏策划 — 复用适配器 + 主链接入

- `sources/wu_promotion.py`：**未改**，复用上海/北京/广州/深圳/西安/南京多城解析。
- 新增 `scripts/run_wu_promotion.py`：homepage window Discovery → per-tour article → `build_events_from_article` → audit→sqlite，三态收尾，离线默认 + `--real`。
- 离线 run：rebuild OK（离线 fixture 无窗内文章时如实 `ok_zero`）。

## 4. Anticket — 现有实现 + 主链接入

- `sources/anticket.py`：**语义未改**，覆盖上海大剧院/上海大歌剧院共享 thvendor 后端。
- 新增 `scripts/run_anticket.py`：discovery → per-program detail/session-date/sessions → `sessions_to_events` → audit→sqlite，三态收尾。
- 离线 run：rebuild OK，9 观察 → 3 事件。
- 现网受外部 thvendor 1125 门禁影响，真实覆盖如实报告，不伪造更多城市。

## 5. 未改动 / 未授权（边界确认）

- **乐游上海**：`run_leyou_shanghai.py` 既有主链源，本次零改动。
- **冻结 Core / Event V1.1 Schema / 目录结构 / 既有适配器语义**：本次零改动，全部复用。
- **正式发布**（含 SHOAC）：本次未执行，独立授权。
- **真实采集（`--real`）**：本次未执行（离线通过 ≠ 真实可用）。
- **M7 跨源匹配**：既有只读能力，新来源接入后的印证手段，本次未产生新真实候选。

## 6. 关键文件

- `SOURCE_IMPLEMENTATION_ROADMAP.md`（本次会话产出的任务书收盘路线图，含 §11 验收记录）
- `scripts/prepare_shoac_publish.py`、`scripts/run_kajimoto.py`、`scripts/run_wu_promotion.py`、`scripts/run_anticket.py`
- `.m7_shoac_integrate_run_20261126_221719/shoac_integration_summary.json`

---

### 待你确认 / 下一步
- 若你指的本批工作确实是"乐游+东艺"，其中乐游部分已在更早批次完成，本批无需补；如需我针对乐游单独出一份现状确认，我可以另写。
- **SHOAC 正式发布**、**KAJIMOTO/吴氏/Anticket 真实采集**、**跨源匹配候选生成** 三项均为独立授权动作，本批未做 —— 需要时请明示授权。

---

## 附：最终验收补充（只读，未改动实现）

向 SOURCE_IMPLEMENTATION_ROADMAP.md §6.1/§6.2/§12 补充（本报告摘要；详见 roadmap）：

1. **产品地域范围**：含中国大陆及港澳；KAJIMOTO `CHINA_CITY_SET` 保留 `香港` 不回退，无数据城市不虚构。
2. **Anticket SQLite 投影差异（9 观察→3 事件）逐条解释**：根因 = 离线 fixture 接缝**未按日期过滤 session**（对 3 个日期各返回全部 3 条 session → 9 行）；event_id 不含迭代日期 → 3 个真实事件各重复 3 次 → `_project_events`（既有冻结规则）按 `event_id` 取最新投影为 3 事件。**6 条未投影 = seq4–9 的跨日期重复观察行**，仍留在 `observations` 表（未丢失），只是不产生独立事件行。该接缝已修复，现 = 3 观察/3 事件/0 未投影。**非批次缺陷，不改冻结投影。**
3. **Anticket 地域覆盖确认**：分类 **（C）证据不足**——适配器无城市白名单但绑单一域名/单 appkey、无城市过滤 harness、1125 现网门禁、`--real` 未执行；跨地区（苏州）仅存于文档化 Discovery payload（M6 preflight），未经运行时验证。暂不归档全国或上海专属。
4. **`test_success_via_frozen_publisher` 失败基线**：**既有失败**（历史证据：M6_SSO_B 2026-11-24 对照未改代码复跑确认 + 本批次相关文件零改动）；当前失败点 = `:170` 日期窗口漂移（fixture 日期 2026-11-22 落入「今天」2026-11-27 的过去）。不改冻结发布、不删测试。

5. **Anticket 跨城市来源能力探索（层面 2026-11-27，roadmap §6.3，只读）**：发现层**能**（44/苏州来自 adapter 发现链，文档化观察但磁盘无原始产物）；**运行时从未采集跨区域事件**（--real 未执行、1125 门禁）；`anticket.py`/`run_anticket.py` **无城市白名单**，但**推荐过滤 `CITY_TZ`（frozen）仅含 深/广/沪/京**，苏州（`苏州市`）事件能进 Event+SQLite 投影、却一律 `NEEDS_REVIEW("未知城市")` 不进推荐。**结论：跨城市"能采集、不能可推荐"**；跨区域验证 = 1125 恢复后 --real 采集 + 独立授权扩展 CITY_TZ。本轮不发布、不宣称全国覆盖。

6. **Anticket 票务/演出采集解耦（实施 2026-11-27，roadmap §6.4）**：按"先发现后完善"，1125 只阻塞逐场票务接口时**不再丢弃 Event**。新增 `anticket.discovered_show_fallback_events()`（纯函数）：Discovery 已确认具体场次（start_time/场馆/厅/城市）→ 保留 1 个 Event，`ticket_status=UNKNOWN`（不伪造）；无具体场次 → `[]`（不虚构）。`run_anticket._collect_events_real` 仅对 sessions(票务)层 `except AnticketError` 走 fallback，其余失败仍 REAL_SKIP；离线路径不改（仍 3/3）。**新增测试** `test_anticket_ticket_decoupling.py`（8 个，票务健康/1125保留/无场次不虚构/UNKNOWN不误标/离线不变）；**全量 1502 passed/3 skipped/1 failed**（唯一失败=既有 frozen_publisher 日期漂移，失败数未增）。**未触碰冻结边界**（未改 Event V1.1/Frozen Core/SQLite 投影/推荐过滤/event_id）；`--real` 未执行未发布。

