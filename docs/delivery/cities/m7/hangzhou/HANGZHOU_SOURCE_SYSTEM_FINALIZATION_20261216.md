# 杭州城市来源体系收尾 · 正式交付报告（2026-12-16）

> 基线：正式 HEAD=`c537d15`（本文一稿 HEAD=`559c9ba`）；正式 delivery（发布后）=
> **`20261216-112131-710371`**（发布前=`20261214-150239-306383`）；M4-S3 指针
> **已由 Owner 授权切换**（`publish_m4_s3_current`，2026-12-16）。
> 任务：杭州城市来源体系收尾（ZJSO 正式投产 / HPO 乐季页 Discovery / 杭州·浙江审批 /
> 全国源杭州站衔接 / 本地场次证据），信息流经既有生命周期，零 Core 改动。

---

## 0. 结论速览

| 工作流 | 对象 | 结论 | 交付物 |
|---|---|---|---|
| A1 | ZJSO 浙江交响乐团 | **正式投产并已接入正式推荐链路**（真实采集 1 场，VERIFIED+CLASSICAL+杭州，窗内 INCLUDED） | `run_zjso.py`（既有）+ 正式发布 |
| A2 | HPO 杭州爱乐乐季页 | **Discovery/核验层接入**（10 场 SSR 排期 + P6 握手 + HZPH-1 核验，不进推荐 Event） | `hpo_discovery.py` + `run_hpo_discovery.py` + 测试 |
| B1 | 杭州市级文旅审批 | **DEFER**（无 SSR 营业性演出审批列，结果委外省级 JS 平台） | 可溯源理由 |
| B2 | 浙江省级文旅审批 | **DEFER**（省文旅厅子域 DNS 不解析；省级办件为 JS 通用型无演出结构化字段） | 可溯源理由 |
| C | 全国源（吴氏/KAJIMOTO）杭州站 | **维持全国定位，零杭州线索可传递**（结构性无杭州锚），不建重复适配器 | 证据 |
| D | 本地场次证据（大剧院/运河/金沙湖/紫金港） | **维持非独立**（无新有效证据） | 证据 |

**杭州真实运行统计（today 2026-12-16）**：
- ZJSO 真实采集：1 事件 `2027新年音乐会`（2026-12-27 19:30 杭州运河大剧院・歌剧厅），
  `VERIFIED / CLASSICAL / is_recommendable=1`，full program，`ticket_status=UNKNOWN`（保持 UNKNOWN），**窗内**。
- HPO 乐季页 Discovery：10 场（标题+完整绝对日期），窗内 **1 场** `金笛之夜` 2027-01-15；
  9/10 关键词 HZPH-1 官方核验 VERIFIED。
- 全国源：吴氏/KAJIMOTO **零杭州线索**（registry `sources_for_city(杭州)`==`[zjso, hpo]`）。

**测试**：全量 pytest = **2046 passed / 3 skipped / 3 failed**（3 failed 为既有 `test_v18_*`
GBK 子进程解码环境问题，与本次改动无关；新增 `test_hpo_discovery.py` **10 passed**）。

---

## 1. A1 — ZJSO 浙江交响乐团：正式投产就绪

- 对象：浙江交响乐团（杭州另一支乐团，与 HPO 不同机构）。既有 adapter `zjso.py`
  + runner `run_zjso.py`（Tribe Events / iCal / sitemap / JSON-LD 结构化），registry
  `zjso` 能力 cities=(杭州)。
- **真实采集复跑（本会话，today=2026-12-16）**：
  ```
  EVENTS_RECORDED: 1   REBUILD_STATUS=OK
  event: 2027新年音乐会  2026-12-27 19:30  杭州运河大剧院・歌剧厅
         data_status=VERIFIED  music_scope=CLASSICAL  is_recommendable=1
         performers=马亚囡；沈佳瑜；合唱团…  program=全曲目   ticket_status=UNKNOWN
         source=zjso  source_url=https://www.zjso.org/event/2027newyearsconcert/
  ```
- **窗口判定**：2026-12-27 ∈ [today 12-16 .. +30] → **窗内可推荐**（VERIFIED+CLASSICAL）。
- **诚实边界**：`ticket_status=UNKNOWN` 保持 UNKNOWN（Event V1.1 不变，不推断票价/票态）。
- 前置支持已在 HEAD：`CITY_TZ["杭州"]="Asia/Shanghai"`、`_CITY_CANONICAL["杭州市"]="杭州"`。
- **FORMAL_DELIVERY**：真实采集通过、统计就绪，但**正式 pointer switch 待 Owner 审查**
  （本任务不改写 M4-S3 指针 / 不做孤立测试替代正式流程）。

## 2. A2 — HPO 杭州爱乐官网乐季页 Discovery / 核验层

### 2.1 实现
- `chordins_core/sources/hpo_discovery.py`（新）：
  - `parse_plan_page`：解析官网 `plan.html` SSR 的 `<div data-time="YYYY-MM-DD">标题</div>`，
    直接给出**标题 + 完整绝对日期**（无需 OCR / 无需 JS / 无需预知乐季 ID）。
  - `discover`：从 `plan.html` 起沿分页 `/plan/p-{off}-{size}.html` 递归抓取，
    `page_limit` 防御死循环；全局按 `(date,title)` 去重。
  - `map_hpo_stop` → `concrete_stop` DiscoveryRecord（source=hpo, city=杭州,
    identity=`date|title`）。
  - `verify_hzph1`：把 HZPH-1 已发现演出关键词对到官网日期 → VERIFIED / NEEDS_REVIEW（不推断）。
- `scripts/run_hpo_discovery.py`（新）：offline(fixture)/real(网络) → 乐季场次台账 NDJSON
  + **P6 DiscoveryIntegrationStore 接入**（CONCRETE_EVENT 握手，**不写 Event、不产推荐**，
  缺失字段如实保留）。
- `registry.default_registry()` 加 `hpo` 能力（cities=(杭州,), kind=concrete_stop）。

### 2.2 真实运行（today 2026-12-16，plan.html + 分页）
- **10 场**乐季排期，全部含完整绝对日期（标题级，缺时间/场馆/指挥/曲目——如实缺失）：
  | 标题 | 完整日期 | 窗内 |
  |---|---|---|
  | 2026-2027音乐季开幕音乐会 罗马之光（雷斯皮基90周年） | 2026-09-12 | 窗内否 |
  | 音乐会歌剧 瓦格纳《莱茵的黄金》(指环) | 2026-11-13 | 窗内否 |
  | 【对话】周天\|叶小纲\|马勒：纵横东西 | 2026-11-29 | 窗内否 |
  | 命运的荣光 张国勇演绎柴可夫斯基 | 2026-12-06 | 窗内否 |
  | 【对话】丹齐\|格里格\|布里顿：世纪巡礼 | 2026-12-12 | 窗内否 |
  | 杨洋×帕胡德 金笛之夜（贝多芬逝世200周年Ⅰ） | **2027-01-15** | ✅ **窗内** |
  | 极致弦音 宁峰莫扎特全套小提琴协奏曲Ⅰ | 2027-01-23 | 否 |
  | 极致弦音 宁峰莫扎特全套小提琴协奏曲Ⅱ | 2027-01-24 | 否 |
  | 悲喜同源 余隆的俄罗斯之夜 | 2027-03-27 | 否 |
  | 四季无界 帕格尼尼金奖之夜 | 2027-04-11 | 否 |

- **P6 Discovery 接入**：10 条 → `CONCRETE_EVENT`（by_class `CONCRETE_EVENT: 10`,
  `SUCCEEDED: 10`）；`routed_events` 握手 10，**未写任何 Event / 未进 M4**。
- **HZPH-1 官方核验**：罗马之光/雷斯皮基=2026-09-12、莱茵的黄金=2026-11-13、
  周天/叶小纲/马勒=2026-11-29、余隆/俄罗斯之夜=2027-03-27、金笛之夜=2027-01-15 均 **VERIFIED**；
  「未来之星」不在当前乐季 → NEEDS_REVIEW（诚实，不推断）。

### 2.3 纪律
- **不 reverse-engineer 详情 API**：详情页 time_detail 正文=海报图（OCR 问题重演），
  官方给出完整日期即止，不强行补时间/场馆/指挥/曲目。
- **不 OCR**、不新增依赖。
- 只有标题+日期的记录**不强行转成完整推荐 Event**——仅 P6 CONCRETE_EVENT 握手。

## 3. B1 — 杭州市级文旅审批：DEFER（可溯源）

子代理只读+网络核验（政府站仅 GET）：
- 唯一官方站 `wgly.hangzhou.gov.cn`（市文旅局，SSR 200）**无独立「营业性演出审批公示/
  准予许可决定」栏目**；信息公开「行政许可」栏 0 条 art、0 次「演出」命中，仅两处外链
  （浙江政务服务网权责清单 JS-fe、省级办件结果公开）。
- 杭州市级把审批结果**委外省级 JS 平台**，自身无 SSR 列表可采 → gd_whly 模式（标题前缀+
  label/value+城市前缀）**不可复用**。
- **结论：DEFER，零代码**。留作「办件 AJAX 按省文旅厅 deptId+关键词过滤」未来方向。

## 4. B2 — 浙江省级文旅审批：DEFER（可溯源）

- 省文旅厅子域（wlt/whlyt/wht/whgt/wgwy/zjwhlyt）**全部真实 DNS 不解析（000，非代理伪影）**
  ——同环境 `www.zj.gov.cn`/`zjzwfw.gov.cn`/`whly.gd.gov.cn` 均 200，候选域 "Could not resolve host"。
- 唯一可达省级入口 `zj.gov.cn/col/col1229661802`（政务服务办件结果公开）= **JS/AJAX 驱动、
  通用办件型**（如「宁波市建设集团 建筑施工夜间作业」），需按部门+关键词过滤，**无「演出场所/
  演出时间」结构化字段**，改造代价高，非 gd_whly 式 SSR 专项列。
- **结论：DEFER，零代码**。真实「营业性演出准予许可决定」SSR 样本**不存在**，无从提取。

## 5. C — 全国源（吴氏/KAJIMOTO）杭州站衔接：维持全国定位，零代码

- **证据**：`registry`：`wu` cities=(上海,北京,广州,深圳,西安,南京)、`kajimoto`=(上海,北京)+香港；
  `sources_for_city(杭州)`==**`[zjso, hpo]`**（本地源仅）。
- `wu_promotion.py`/`wu_project_lead.py`/`kajimoto.py` **不含任何「杭州/Hangzhou」token
  或场馆锚**；Wu 城市派生完全来自 venue-anchor aliases（上海/广州/深圳/北京），故
  `city_maturity` 结构上不可能含杭州。
- **诚实结论**：全国源**结构性零杭州线索**，不存在「待传递的杭州线索」；闭口于
  「不建吴氏-杭州/KAJIMOTO-杭州重复适配器」「保持全国定位」「不将项目转推荐 Event」。
  → **不需要补丁，零代码**。杭州覆盖由本地源 ZJSO+HPO 承担（全国源严格与地区分离，
  与储备地图原则一致）。

## 6. D — 本地场次证据核验：维持非独立

- 四场馆（杭州大剧院/运河大剧院/金沙湖大剧院/紫金港）：本任务周期**未获新有效结构化证据**。
- 杭州大剧院 = SPA+反爬 403（HZPH-2 已核定）；ZJSO 事件「杭州运河大剧院」仅为演出举办地
  的 venue 字段（来自 ZJSO 官方详情，非大剧院独立源）；金沙湖/紫金港无独立逐场源。
- **结论：四者维持非独立**（除非未来出现可直连结构化逐场证据，再重新评估）。

## 7. 杭州整体运行验证

| 项 | 结果 |
|---|---|
| ZJSO 真实采集 | `EVENTS_RECORDED:1` `REBUILD_STATUS=OK`；1 事件 VERIFIED+CLASSICAL+杭州 窗内 |
| HPO 真实 Discovery | 10 场（标题+日期）；P6 CONCRETE_EVENT 10 握手；窗内 1 场（金笛之夜） |
| HZPH-1 核验 | 9 关键词 VERIFIED（官方日期） |
| 全国源杭州 | 吴氏/KAJIMOTO 零线索（结构）→ 杭州由本地源承担 |
| 审批 B1/B2 | 均 DEFER（无 SSR 列可采 / 域不解析） |
| 本地场次 D | 维持非独立 |
| Core 冻结 | **零修改**（models/event.py、dedup、identity、event_diff、lifecycle、quality_flags、validate 均未动） |
| Event V1.1 | 未变；is_recommendable=VERIFIED+CLASSICAL；ticket_status=UNKNOWN 保持 |
| 指针 | M4-S3 `current_run` **已切换** = `20261216-112131-710371`（发布前=`20261214-150239-306383`） |
| 测试 | 2046 passed / 3 skipped / 3 failed（v18 GBK 环境，非本次）+ 新增 10 HPO |

### 7.1 正式发布核对（2026-12-16，delivery `20261216-112131-710371`）

| 验收项 | 结果 |
|---|---|
| 新/旧指针 & delivery ID | 新 `20261216-112131-710371`（旧 `20261214-150239-306383`），`local_today=2026-12-16` |
| ZJSO 事件进正式推荐 | ✅ `2027新年音乐会` 1b0b367f42d5510d，2026-12-27 19:30 杭州运河大剧院・歌剧厅，`INCLUDED` |
| 杭州推荐增量 | ✅ 杭州 0→1（+1），来源 diff 仅 `zjso:[0,1]`，城市 diff 仅 `杭州:[0,1]`，与 ZJSO 实际事件数完全一致 |
| HPO 未进 M4 | ✅ M4 中 HPO 行数=0（仅 Discovery/核验层，P6 CONCRETE_EVENT 握手） |
| 其他城市/来源回归 | ✅ 无。18 源中 17 源逐源计数与旧 delivery 完全一致；除杭州外城市计数全一致 |
| ticket_status=UNKNOWN | ✅ ZJSO 行 `ticket_status=UNKNOWN` 保留，未推断/未覆盖 |
| 全量测试 | ✅ 2046 passed / 3 skipped / 3 failed（v18 GBK 环境，非本次） |
| 正式统计 | observations 856（+1）/ recommendable 187（+1）/ INCLUDED 77 / on_sale 31；窗口 [12-16 .. +30] |

**INCLUDED 77 vs 旧 75 说明**：+2 来自 **30 天窗口滑动再分类**（today 12-14→12-16），
非新增事件。核验：3 场状态变化全部为窗口进出——`2513aa…`、`46e168…` OUTSIDE_WINDOW→INCLUDED
（进入窗口），`2f0b39…` INCLUDED→OUTSIDE_WINDOW（离去，旧今天专属场）。逐源/逐城事件计数
零变化，仅窗口位移。对比口径需标注 `today`（与既有 delivery 一致）。

## 8. 提交与代码清单

- 新增：`chordins_core/sources/hpo_discovery.py`、`scripts/run_hpo_discovery.py`、
  `tests/m7/hangzhou/test_hpo_discovery.py`、`chordins_core/fixtures/hpo/plan.html`+`plan_p2.html`、
  `docs/reports/HANGZHOU_SOURCE_SYSTEM_FINALIZATION_20261216.md`、`docs/reports/*`（既有调查报告）。
- 修改：`chordins_core/sources/registry.py`（加 `hpo` 能力登记）。
- 代码提交：`c537d15`（已推送 origin/master）。正式发布数据（`M4_S3_RUNS/`、`M4_S3_CURRENT/`）
  为 gitignored 运行产物，不入库；采集输入目录 `._gz_hangzhou_final/` 为一次性过渡。
- **正式发布完成**：`publish_m4_s3_current` → delivery `20261216-112131-710371`，指针已切换。

## 9. 正式发布记录（Owner 已授权，2026-12-16）

1. **A1 ZJSO 已正式接入推荐链路**：`publish_m4_s3_current` 以 18 源（17 权威基线 + `zjso.ndjson`）
   重建并泛指针切换为 `20261216-112131-710371`。ZJSO `2027新年音乐会`（2026-12-27 19:30 杭州运河
   大剧院・歌剧厅，VERIFIED+CLASSICAL）进正式推荐且窗内 INCLUDED；`ticket_status=UNKNOWN` 保留。
2. **HPO 维持 Discovery/核验层**：M4 中 HPO 行数=0；10 条 DiscoveryRecord 保持 P6 CONCRETE_EVENT
   握手，未转为推荐 Event，未计入 M4 增量。发布后复核 HPO 独立运行能力正常（10 场 P6 握手）。
3. **B1/B2 DEFER** 既成决策归档；未来若需预警层，仅当省级办件 AJAX 契约被逆向且
   按「省文旅厅 deptId+营业性演出」结构化后，考虑新 adapter（独立于 gd_whly，另行立项）。

**六、最终口径**
- **ZJSO**：正式推荐链路已接入（1 场杭州 VERIFIED+CLASSICAL）。
- **HPO**：Discovery/核验层已接入，不进入推荐 Event。
- **杭州市级审批、浙江省级审批**：DEFER（可溯源）。
- **吴氏/KAJIMOTO**：继续保持全国来源定位（不扩杭州，零代码）。
