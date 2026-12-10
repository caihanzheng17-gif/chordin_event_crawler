# BJ-SH-S4 — 剩余 BJ/SH 来源接入优先级只读审查

**结论先行：推荐下一接入来源 = 北京音乐厅（beijing_music_hall）。**

本审查为纯只读：未修改 / 未新增任何文件（本报告除外），未运行网络采集，未触碰 Frozen Core /
Event Schema V1.1 / 推荐过滤 / 既有推荐语义。SHOAC 的 city 归一化仅评估为 harness 层方案，未写入代码。

---

## 1. 四个来源现状对比表

| 维度 | ① 北京音乐厅 | ② 北京旅游网 | ③ SHOAC 上海东方艺术中心 | ④ LeYou 乐游上海 |
|---|---|---|---|---|
| Adapter 文件 | `sources/beijing_music_hall.py` (267行) | `sources/beijing_tourism.py` (390行) | `sources/shoac.py` (235行) | `sources/leyou_shanghai.py` (413行) |
| 可复用解析函数 | ✅ `parse_list/project_rounds/build_events/price_string/map_sale_state` | ✅ `parse_xlsx/serial_to_datetime/rows_to_events` | ✅ `discover/parse_show_datetime/parse_show_detail_to_events` | ✅ `records_to_events/parse_detail/records_to_candidates` |
| 可复用 fetch 接缝 | ✅ `fetch_list(yyyyMM)` 单接口 | ✅ `fetch_article`+`fetch_xlsx`+`fetch_weekly_rows` | ✅ `fetch_discovery`(POST)+`fetch_show_detail`(每项目) | ✅ `fetch_page`+`discover_candidates`+`fetch_detail` |
| **运行入口(harness)** | ❌ 仅 smoke | ❌ 仅 smoke | ❌ 仅 smoke | ✅ **`run_leyou_shanghai.py` 已入链** |
| 离线 fixtures | ✅ 3 (list_2026_10/11, list_all_page1) | ✅ 2 (week_*.xlsx + article.html, 1291行) | ✅ 3 (discovery + detail_single/multi/error) | ✅ 12+ (page_1-7, detail/*.html×4, synthetic…) |
| 单元测试 | ✅ 11 | ✅ ~25 | ✅ 20+ | ✅ 多文件(adapter/detail/lifecycle/r2/m3-e2e) |
| **E2E/runtime 测试** | ❌ | ❌ | ❌ | ✅ `test_m3_leyou_runtime_e2e.py` |
| 是否已入 M4/M5 链 | ❌ | ❌ | ❌ | ✅ REAL_RUNTIME 真实run |

**关键事实**：①②③ 三者**均已具备 adapter + 纯函数 + fixtures + 单测**，唯独缺「run harness（audit_log + sqlite_store 三态收尾）」。④LeYou 已入链，但**当前真实产出 0 条可推荐事件**（详见 §2/§3）。

---

## 2. VERIFIED / CLASSICAL 可达性及证据（逐一实测）

推荐链门槛（`recommend.is_recommendable`，frozen）：`data_status == VERIFIED 且 music_scope == CLASSICAL`。
`validate` 的 VERIFIED 仅要求 6 字段齐备（date/time/city/venue/name/scope 非空）。

### ① 北京音乐厅 — **可达 VERIFIED+CLASSICAL，且带真实票价（四源中唯一）**
- 实fixture 实测：`list_2026_11.json` → `build_events` → **1 事件 = VERIFIED + CLASSICAL + ¥99–399**（真实价格，来自 priceList fen）。
- 结构：直接构造 Event（date/time/city/北京/venue/北京音乐厅/name 全齐）→ `validate` → VERIFIED。
- 局限（已知、诚实）：`source_url=""` 恒空；**music_scope 纯标题分类**（无 program/performers），存在 classify 别名盲区（`柴可夫斯基`→None→跳过，memory 已记录）。

### ② 北京旅游网 — **可达 VERIFIED+CLASSICAL，字段最全（program+performers），但无票价**
- 实fixture 实测：`week_20260921-27.xlsx` (1291行，today=2026-09-20 窗口) → 29 事件 **全 VERIFIED**（27 CLASSICAL + 2 MIXED），**每条带 program(分类) + performers(团体) + source_url**，具体 date(19:30 时间来自 Excel serial)。
- 数据质量最高：genre 门（NON_CLASSICAL_CATEGORY2）up-front 拒非古典，配合 classify 双重保证。
- 局限：无 price / 无 ticket_status / 无购票 URL（全 None/UNKNOWN）；**周台账粒度** → 任一天窗口内仅当周几十场，产出小；跨 ~178 venue 的城市面（非场馆级）。

### ③ SHOAC — **VERIFIED 结构可达，但 CLASSICAL 判定不可靠（标题-only + 错分 + city 未归一），不建议本轮接入**
- 实fixture 实测：`shoac_detail_multi` → `parse_show_detail_to_events` → **第一个真实标题 music_scope=None → NEEDS_CHECK**（不可推荐）；综合 price=¥380-680，venue=上海东方艺术中心（规范）、有 ticket_status（`售票中`→ON_SALE，测试 line 194 实证）。
- **三个硬伤**：
  1. 无任何音乐元数据（program/performers 恒 None）→ title-only classify。
  2. **误分**：真实标题「俄罗斯国立古典芭蕾舞团《天鹅湖》」/芭蕾舞剧《舞姬》→ classify=**CLASSICAL**（实为舞蹈，非古典）→ 若接入会把**芭蕾错当作 CLASSICAL 灌入推荐**；同源「2027新年音乐会」→ None → 真古典反被漏。
  3. **city 归一化**：fixture `cityName=上海市`（带市后缀），链内规范为裸 `上海`（SSO 用裸 上海）。`build_event(city=city or "上海")` 原样透传 `上海市` → 需在 **run harness 层** `上海市→上海`（依任务约束不碰 frozen core / 不改 adapter 也行，harness 归一即可）。
- 价值点：真实价格 + 真实票态可达（ON_SALE），是 SHOAC 唯一可作卖点处。

### ④ LeYou 乐游上海 — **已入链，但真实价值当前为 0 条可推荐**
- 真实run 实测（`.m4_s3_s3_leyou_run_20261117`，330 事件）：**VERIFIED=0，100% NEEDS_CHECK**，且全无 program/performers（`bool 均 False`）。
- 已发布 CSV（32 行：szyyt 24 / szso 6 / szbo 2）**含 0 条 meet-in-shanghai**；INCLUDED 10 行全为深圳（szyyt 5/szso 3/szbo 2）。
- detail bridge 实弹**未把真实事件提为 VERIFIED**（需 date+time 同段且 scope=CLASSICAL 才 VERIFIED；真实数据多 None date / 命名空间差异）→ 印证任务特别提醒：**「已有 harness ≠ 高价值」**。
- 局限：bridge 只补 time+price，**不补曲目(program)**（intro 无 Event 槽，raw_program 恒 None）；ticket_status 恒 UNKNOWN。

---

## 3. 是否必须修改既有文件

**否——四源全部为「新增式」接入：**

| 来源 | 需改既有文件？ | 说明 |
|---|---|---|
| ① 北京音乐厅 | **否** | 新增 `run_beijing_music_hall.py` + E2E；无核心改动 |
| ② 北京旅游网 | **否** | 新增 run harness（需周档分页/多文章）；无核心改动 |
| ③ SHOAC | **否** | 新增 run harness；`上海市→上海` 在 **harness 层**归一，不改 adapter/frozen |
| ④ LeYou | — | 已入链，不重复接入 |

（①②③ adapter 均以纯函数返回 `List[Event]` + fetch 接缝，与现有 `run_szbo.py`/`run_shanghai_music_hall.py` 的
`audit_log.start → append_event → finish → sqlite_store.rebuild` 三态收尾契约完全兼容。）

---

## 4. 接入价值 vs 实施成本

| 来源 | 实施成本（新增 harness，参照 run_szbo.py ~400行） | 推荐价值 | 价值/成本 |
|---|---|---|---|
| ① 北京音乐厅 | **最低**：单 `fetch_list(yyyyMM)` 月度滚动 + `build_events`，≈ run_szyyt.py(207行) 同量级 | 高：**真实票价**（四源唯一，M5-S1 可行动字段）+ 场馆级干净 scope + 补齐地域（当前链 100% 深圳） | **★★★★★** |
| ② 北京旅游网 | 中：需文章发现 + xlsx + 周档滑动（多篇文章分页） | 高：字段最全（program+performers+url），VERIFIED 实证；但**无票价**、周台账产出小 | ★★★★☆ |
| ③ SHOAC | 中：Discovery + 每项目 detail (N+1)，city 归一在 harness | **低**：无音乐元数据→CLASSICAL 判定不可靠（漏真古典/错灌芭蕾）；价值点仅价格+票态 | ★★☆☆☆ |
| ④ LeYou | 已完成 | **当前 0 条可推荐**；提升需深挖 bridge 为何不 VERIFIED（非本轮增量） | ★☆☆☆☆ |

---

## 5. 推荐的下一来源及理由

**北京音乐厅（beijing_music_hall）**。

理由（依 §4 价值/成本）：
1. **真实票价**：四源中唯一在 `build_events` 产物里带真实 `ticket_price`（¥99–399 实证）——这是当前 M5-S1 可行动字段链路最缺的、且唯一非深圳来源可立即补上的 actionable 字段；与其并行的 Tourism/LeYou/SHOAC(标题判定不可靠) 均不具备「价格 + 可靠 CLASSICAL」组合。
2. **接入成本最低**：单接口月度抓取即可成链（参照最简 run_szyyt.py），adapter/fixtures/单测已齐，差的最少。
3. **场馆级干净 scope**：不像 Tourism 跨 ~178 venue 的城市面引入归并歧义，BMH 固定 `venue=北京音乐厅`、`city=北京`，无 city 归一问题（SHOAC 需 harness 归一，Tourism 面广）。
4. **地域补缺**：当前推荐链输出 100% 深圳，北京/上海均为空；BMH 是北京端成本最低的可推荐来源。
5. 唯一弱点（标题-only classify 别名盲区、`source_url=""`）为已文档化、诚实呈现的已知限制，**不阻断接入**；可在接入后按 memory 的既有建议（独立 classify 别名批次）另行处理，非本轮阻塞。

> 次选：北京旅游网。若负责人优先看重 **program/performers 内容完整度**（而非价格）与字段全，Tourism 是更强数据源，但需接受「无票价 + 周台账小产出 + 多文章分页 harness 成本」，故列为次选。

---

## 6. 结论中尚缺证据/待补充项

1. **BMH 真实月度产量未量化**：现有 fixture 仅 3 个，未能代表线上某月的可推荐事件总数；接入前宜做一次真实 `fetch_list` 采样（但本任务禁网络采集，故留待实施期）。
2. **Tourism 周台账的实际 in-window 产量**：1291 行/周是总量，真实「今天~+30 天窗口内 CLASSICAL」条数未在隔离环境复测（本任务未跑 dated 窗口态）。
3. **LeYou bridge 为何真实不 VERIFIED 未深究**：330 事件 0 VERIFIED 的事实已确认，但根因（date 缺失 / scope=None / 命名段不匹配的占比）未做根因分析——如需提升 LeYou 价值需另立专项，本任务不做。
4. **SHOAC 标题误分的覆盖比例**：`天鹅湖/舞姬→CLASSICAL`、`新年音乐会→None` 两例为逐条实证，未对全体 SHOAC 列表做误分率统计。
5. **北京端既有场馆源（NCPA/北京音乐厅/CPO/Wu北京）是否也会在接入后产生跨源重复**：当前链无北京源，接入 BMH 后与北京端其他（未入链）来源的真实跨源关系未验（reference：V1.7-B3 已有北京跨源样本，但非本链实时数据）。

---

## 附：四源 VERIFIED+CLASSICAL 可达性一页速览（实测证据锚点）

| 来源 | VERIFIED 可达？ | CLASSICAL 可达？ | 证据 | 阻断点 |
|---|---|---|---|---|
| 北京音乐厅 | ✅ | ✅ | fixture list_2026_11 → 1×VERIFIED+CLASSICAL+¥99–399 | 无（仅 title-only 别名盲区，非阻断） |
| 北京旅游网 | ✅ | ✅ | fixture week_*.xlsx(1291) → 29×VERIFIED(27C/2M)，带 program+performers | 无（仅无票价 / 周台账小产出） |
| SHOAC | ⚠️ 结构可达 | ❌ 不可靠 | 真实标题→scope=None(NEEDS_CHECK)；芭蕾→误分 CLASSICAL | 无音乐元数据；city=上海市 需 harness 归一 |
| LeYou | ❌ 实际 0 | ⚠️ | 真实run 330 事件 0 VERIFIED、全 NEEDS_CHECK、无 program | bridge 未提 VERIFIED（已入链但零可推荐） |

> 本报告为只读审查结论，未创建任何 BJ-SH-S4 代码，未开始实施。
