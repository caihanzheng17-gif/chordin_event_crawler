# M7-WH-R 武汉琴台大剧院/音乐厅 既有来源调查复核、问题修正与发现能力完善

- **Date**: 2026-12-20（北京时间）
- **任务**: M7-WH-R —— 复核历史"武汉琴台 code 1038 需逆向鉴权 → DEFER"结论，修正真实问题，建立官方发现能力。
- **性质**: 调查复核 + 来源实现 + 真实隔离验证。**未切生产指针、未落正式 DB、未发布正式数据**（隔离验证）。
- **最终状态**: **READY FOR OWNER REVIEW**

---

## 0. 一页结论（先看这里）

**历史 R1-C（2026-12-09）"武汉琴台 code 1038『未查询到分销渠道』= 渠道鉴权门禁、需逆向破解、发现层本质阻塞 → DEFER"的结论是错的。**

本轮实测证明：`code 1038` 仅因**缺少必需 HTTP header ``Channel``** 而触发。该 header 的取值 `theatre_pc` 是官方公开 JS bundle `app.e0613ec1.js` 中的**明文常量**（`headers=E=()=>...("Channel","theatre_pc")...`）——**非签名、非加密、非逆向**。带上 `Channel: theatre_pc`（+ `Flagship-Store: true` + `City-Code: 420100`）：
- `search-category-count` → `code 200`（productCount 2145）
- `search-products` → `code 200`
- **`floor-bill-board` → 返回武汉琴台真实在售演出榜单**（福星高照 01-16、BBC威尔士 01-03、柴可夫斯基 12-26、汉堡新爱乐 12-27、格鲁吉亚爱乐 01-08、湖北新年 01-01、香港儿童合唱团 12-25 等）

武汉琴台与无锡保利 `wxdjy.polyt.cn` 为**同一 `platform-backend` 体系**；详情层 `GET /good/shows/{productId}` 返回 `showTime`（`2026.12.26 星期六 19:30`）→ **完整绝对日期 + 墙钟开演时间直接可得** → 可建 VERIFIED 具体场次 Event。

**已交付（隔离，仅代码+fxtures+测试+隔离运行，不碰生产）**：
- `sources/whqt.py` + `scripts/run_whqt.py`（复用 wxdjy 契约，`City-Code:420100`、琴台双场馆过滤）
- `CITY_TZ["武汉"]="Asia/Shanghai"` + `_CITY_CANONICAL["武汉市"]="武汉"`（最小修改 + 测试）
- `sources/registry.py` 登记 whqt SourceCapability
- 8 个真实 fixtures（1 billboard + 8 shows）；`tests/test_whqt_adapter.py`（12 项）+ `test_m4_s3_recommendation_filter.py` 武汉 CITY_TZ 4 项
- 全量 **2190 passed / 3 skipped**（既有 skip，零回归）

**真实隔离验证核心数字（同一 2026-12-19 口径严格对照基线 25 源）**：

| 指标 | baseline 25源 | 隔离 26源(+whqt) | 差异 |
|---|---|---|---|
| observations | 920 | 937 | **+17**（武汉 17 场） |
| events_projected | 910 | 927 | +17 |
| recommendable | 209 | 211 | **+2** |
| **INCLUDED** | 79 | 81 | **+2**（香港儿童合唱团 12-25、福星高照 01-16） |
| OUTSIDE_WINDOW | 120 | 120 | 0 |
| NEEDS_REVIEW | 10 | 10 | 0 |
| on_sale | 29 | 29 | 0 |

→ **武汉净增 +17 obs / +2 recommendable / +2 INCLUDED，非武汉 209 行逐项一致，零回归**。未切指针、未落正式数据。

**现实发现（如实，非本轮可修）**：武汉琴台真实新年古典季供给集中（柴可夫斯基/BBC威尔士/汉堡/格鲁吉亚/湖北新年/维也纳/梁祝等），但 8 场真实交响音乐会标题仅含裸泛词（"交响乐团/音乐会"）且**冻结 `CLASSICAL_COMPOSERS` 词表仅 21 位、不收录"柴可夫斯基/维瓦尔第/李斯特"等** → 冻结 classify 判 `None` / `NEEDS_CHECK`，**暂不进入古典推荐**。这是冻结 `classify.py` 的**全局已知设计行为/覆盖局限**（防"动漫交响音乐会"误判；改 classify=Frozen Core 超出本轮边界），需 Owner 另决策是否扩展词表/边界。**发现能力已突破，古典推荐增量受冻结分类器约束**。

---

## 1. 历史工作复核表（务必逐行核对）

| # | 历史报告/结论 | 历史判定 | 本轮复核（实测） |
|---|---|---|---|
| H1 | R1-C PRECHECK：`/good/search-products` 与 `search-category-count` 均 `code 1038` → "渠道鉴权门禁（不是单次 venue 显示）" | 发现层本质阻塞 | **判定成立但归因错误**。1038 真实存在，但根因是**缺 `Channel` header**（公开明文常量 `theatre_pc`），非"需逆向的渠道鉴权"。带正确 header 即 200。 |
| H2 | R1-C：渠道参数"由运行时静态配置注入、不内联于公开 JS bundle（在 app.js 仅见路径清单，无渠道密钥）" | → 无法在非逆向前提取逐场 | **实测证伪**。`app.e0613ec1.js` **明文内联** `Channel:"theatre_pc"`（以及 `Location`/`Authorization`/`City-Code`/`Flagship-Store` 头构造），非需逆向的密钥。 |
| H3 | R1-C：无 sitemap/robots；SPA 无 SSR 逐场页 | 无静态爬取面 | **成立**（仍需走平台 API；`floor-bill-board` 提供发现面，详情 `good/shows` 提供逐场）。 |
| H4 | R1-C：CMS/calendar/coupon 端点 `code:200` 但不含未来演出排期 | CMS 无演出值 | **成立**（CMS 艺评/公告非场次）。 |
| H5 | DLR：X`floor-bill-board` 未测 | 未覆盖 | **本轮新发现**：`floor-bill-board`（带 `Channel` + `City-Code:420100`）直接返回武汉琴台真实在售逐场榜单 —— 历史完全未测此端点。 |
| H6 | DLR：武汉爱乐域 DNS 不存在 | REJECTED | **成立**（未改变）。 |
| H7 | R1-C/DLR：武汉整体 DEFER，核心硬证据=(a) 1038 门禁不可逆 (b) CMS 无演出项目 | DEFER | **(a) 证伪**（`Channel` 头即解）；(b) 成立但不再是阻塞（有 `floor-bill-board` 演出发现面）。 |
| H8 | DLR：若 owner 授权渠道逆向，最小方式 `sources/whqt.py` POST search-products | 待授权 | **无需逆向**。`floor-bill-board`（GET）+ `good/shows`（GET）带公开 `Channel` 头即取到逐场——完全在非逆向边界内。 |

---

## 2. Phase 1：复核 code 1038（历史判定可复现性 + 根因定位）

### 2.1 历史结论可复现性确认
用空 POST 对 `/good/search-products` 与 `search-category-count`：**仍返回 `code 1038 "未查询到分销渠道"`** → 历史判定"1038 存在"**可复现**，不是陈旧伪影。**但**这只说明"缺参数/缺渠道作用域"，不等于"需逆向鉴权"。

### 2.2 根因定位（公开 JS bundle 明文头）
读取官方公开资源 `https://whqtdjy.polyt.cn/res.polyt.cn/thpc-web/js/app.e0613ec1.js`（128291 字节，公开托管、非签名非加密），其中 HTTP 头构造逻辑：

```
headers=E=()=>({
  Channel:"theatre_pc", Location:"121.458563,31.250315",
  Authorization:e?.bl?.sl ?? n.BL_SL ??"", "City-Code":g.a.regionCode,
  "Flagship-Store":!0,
  ...(o&&{"Request-Source":o})})
```

→ **`Channel` 头取值是明文常量 `"theatre_pc"`**。1038 的触发条件 = **缺少 `Channel` 头**。

### 2.3 带正确 header 的实测（2026-12-20）

| 端点（GET/POST，带 `Channel: theatre_pc` + `Flagship-Store: true` + `City-Code: 420100`） | 结果 |
|---|---|
| `/good/search-category-count` | `code 200 SUCCESS`（productCount 2145，武汉全渠道） |
| `/good/search-products` | `code 200`（72 页，游戏等全目录） |
| **`/good/floor-bill-board`** | `code 200` → **武汉琴台双场馆真实在售榜单**（本次发现层入口） |
| `**/good/shows/{productId}**` | `showTime` 形如 `2026.12.26 星期六 19:30` → **完整日期+开演钟点** |

**结论**：1038 = 缺公开头，非逆向墙。**"武汉无法在非逆向前提下发现逐场演出"是错误的历史结论**。

---

## 3. Phase 2：发现层复核 —— "先发现，后补充"之下官方真实发现能力

### 3.1 超越 /good/* 的复核
- 复用 DLR 结论：`/cms/*` 公开内容仅保利全国艺评/系统公告，无武汉演出项目（**成立，不重复证明**）。
- **本轮新增关键**：历史两报告均**未测 `floor-bill-board`**（发现层实际入口）。实测（带公开 `Channel` 头）返回武汉琴台真实在售榜单 → **官方第一方演出发现面真实存在**。

### 3.2 武汉琴台对"发现→补充"原则的意义
- **发现层（floor-bill-board）**：直接枚举琴台双场馆在售演出项目（当前 13 个，含全部新年古典季交响/合唱/音乐剧/悬疑剧）。
- **逐场补充层（good/shows）**：每项目返回逐场 `showTime`（日期+开演钟点）+ `placeCname`（场馆）+ address。**武汉是"发现与逐场均真实可得"的完整第一方源**（与 wxdjy 同构），不属 njsjy 那种"钟点锁签名门禁需 `_confirm_verified`"的情形。
- **非琴台场馆过滤**：`City-Code:420100` 返回武汉全市在售（含汉秀/喜梦盒/星现场等）。adapter 只取 `placeCname` 含"琴台"的双场馆产品——与武汉唯一高价值第一方古典供给（琴台音乐厅+大剧院）对齐，避免把非古典沉浸/水秀混入。

---

## 4. Phase 3：修正真实问题（最小、非 Frozen）

历史结论的根本错误是 **"1038 需逆向"**。修正路径 = 证明 `floor-bill-board` + `good/shows` 带公开 `Channel` 头即得逐场数据，并实现 adapter。修正不涉及任何 Frozen Core / Event V1.1 / 全局 VERIFIED 契约 / P1-P6 语义变更：

| 变更 | 文件 | 性质 |
|---|---|---|
| whqt source | `chordins_core/sources/whqt.py` | 新增（复用 wxdjy 契约，未改冻结构建块） |
| runner | `scripts/run_whqt.py` | 新增 |
| CITY_TZ 武汉 | `chordins_core/pipeline/recommendation_filter.py` | 最小 +1 条目 |
| 城市归一 | `chordins_core/pipeline/normalize.py` | 最小 +1 条目 |
| registry 登记 | `chordins_core/sources/registry.py` | 新增 SourceCapability |
| fixtures | `chordins_core/fixtures/whqt/`（1 billboard + 8 shows） | 真实采集 |
| 测试 | `tests/test_whqt_adapter.py` + `test_m4_s3_recommendation_filter.py` | 新增 12 + 4 |

**未改**：Frozen Core（`models/event.py`、`pipeline/{dedup,identity,event_diff,event_lifecycle,quality_flags,validate}.py`）、`classify.py`、M4-S3 推荐逻辑、南京源、正式 DB、current_run。

### 4.1 CITY_TZ 与归一扩展的必要性说明
推荐读路径 `recommendation_filter.local_today(city)` 与投影要求 `city ∈ CITY_TZ`、`normalize_city` 要求 `城市 → 直辖市名`。无 `CITY_TZ["武汉"]`，武汉事件即使 VERIFIED+CLASSICAL 也会被判"未知城市 NEEDS_REVIEW"，无法推荐。先例：南京/无锡/杭州/西安/厦门均在来源接入时同步加。本次 +2 行（CITY_TZ 一行、归一一行），与既有一致，**最小修改**。

---

## 5. Phase 4：官方发现能力（"先发现，后补充"落地）

- **发现能力**：`floor-bill-board`（GET，带公开 `Channel: theatre_pc` + `City-Code: 420100`）→ 琴台双场馆在售项目枚举。**无逆向、无签名、无鉴权**。
- **逐场补充**：每项目 `GET /good/shows/{productId}` → `showInfoDetailList[].showTime`（`YYYY.MM.DD 星期X HH:MM`）→ adapter 正则解析为 `YYYY-MM-DD HH:MM`（Asia/Shanghai 墙钟）→ `build_event`。
- **诚实边界**（与 wxdjy 同一纪律）：
  - 只有 `showTime` 同时给出日期+开演钟点才建 Event；缺钟点留发现层，**绝不猜**。
  - `ticket_status` 恒 **UNKNOWN**：保利 `showStatusName`（即使显示"售票中"）与 `stopSale` 关系含歧义，**不虚构在售态**。
  - `music_scope` **只由冻结 `classify` 权威裁决**，adapter 绝不自行标 CLASSICAL。
  - 同一 productId 多场（音乐剧连演）→ 每场一个 Event；`make_event_id` 含 source 前缀，`source=whqt` 不跨来源合并。

---

## 6. Phase 5：真实验证 + Adapter 决策（情况 A）

### 6.1 Adapter 决策：**情况 A**
"琴台官方入口可以持续获得真实具体场次" —— **成立**（`good/shows` 逐场 `showTime` 带完整日期+墙钟）。按任务"优先修正现有实现，不重复新建功能相同的 Adapter，最小修改 + 必要 fixtures + 测试 + 真实隔离运行 + 验证 M4 隔离结果"执行。

### 6.2 真实隔离运行（--real，today=2026-12-20）
RUN_ID `3ecdb1f5cd4e4033b6bd0a50cc435442`，**17 场琴台真实逐场事件**：

| 分组 | 场次 | 事件 | VERIFIED | NEEDS_CHECK | 说明 |
|---|---|---|---|---|---|
| CLASSICAL | 2 | 香港儿童合唱团 12-25、福星高照 01-16 | 2 | 0 | 含"合唱"具体词 → 冻结 classify VERIFIED+CLASSICAL |
| NON_CLASSICAL | 2 | 音乐剧《#0528》12-25/12-26 | 2 | 0 | MUSICAL_WORDS 硬覆盖，正确 |
| None（NEEDS_CHECK） | 13 | 维也纳春之声 12-24、悬疑剧×4 场、柴可夫斯基 12-26、汉堡 12-27、湖北新年 01-01、梁祝 01-02、BBC威尔士 01-03、奥地利维也纳之声 01-03、格鲁吉亚 01-08、电影游戏交响 01-09 | 0 | 13 | 见 §6.4 分类局限分析 |

- 全部 17 场带**真实 `start_time`**（19:30×15、15:00×2）+ 真实场馆（武汉琴台/武汉琴台大剧院）+ `city=武汉` + `source_url`（琴台官方详情页）+ **`ticket_status=UNKNOWN`** 恒诚实。
- `event_id` 唯一；`source` 全集 = 仅 `whqt`（不跨源合并）。

### 6.3 隔离 M4 验证（26 源 = 25 基线 + whqt；**同一 2026-12-19 口径严格对照**）
见 §0 表格。**武汉净增 +17 obs / +2 recommendable / +2 INCLUDED，非武汉 209 行逐项一致、OUTSIDE/NEEDS_REVIEW/on_sale 全不变，run_id_conflicts 空、cross_source_fid_groups 10（无武汉跨源折叠）**。✅ 零回归。**未切指针、未落 M4_S3_CURRENT、未写正式 DB**（隔离 dry-run 到 tmp）。

（注：2026-12-20 真实发行口径下 INCLUDED 74 是窗口自 12-19 滚动 1 天所致——把 11-20~12-19 间事件滑出窗口，与武汉无关；武汉 2 场仍在窗口内。）

### 6.4 冻结分类器覆盖局限（如实呈现，非本轮可修）
武汉琴台真实古典新年季供给的 **8 场交响音乐会**（柴可夫斯基、BBC威尔士、汉堡新爱乐、格鲁吉亚爱乐、湖北新年、奥地利维也纳之声、维也纳春之声、梁祝）被判 `None`/`NEEDS_CHECK`，原因：
1. 标题仅含**裸泛词**（"交响乐团/音乐会/爱乐/新年音乐会"）——`classify.py:15-16` 设计上**故意**不作为古典信号（防"动漫交响音乐会"误判）；
2. **冻结 `CLASSICAL_COMPOSERS` 仅 21 位**，不收录"柴可夫斯基/维瓦尔第/李斯特/德沃夏克/门德尔松"等常见作曲家 → `has_composer` 未命中。

这是**冻结 `classify.py` 的全局已知设计行为/覆盖局限**（非武汉特有；无锡 wxdjy 的纯交响标题同样受影响但量少被其他源覆盖）。**修改词表/规则 = 改 Frozen Core，超出本轮任务边界**。本 adapter 如实记录、不自行标 CLASSICAL、不进古典推荐——**留给 Owner 决策是否扩展作曲词表与 classify 边界**（独立于"武汉能否发现"的另一个维度）。

---

## 7. 技术 / 仓库边界遵守

- [x] **未改 Frozen Core**（Event 模型、dedup/identity/event_diff/lifecycle/quality_flags/validate）。
- [x] **未改 `classify.py`**（未为武汉扩展作曲词表——如实记录为 Owner 决策项）。
- [x] **未改南京源**（`sources/njsjy.py` 零改动；本轮真实隔离 M4 是 carry-forward baseline 25 源含 njsjy + 加 whqt）。
- [x] **未改生产 M4 / 正式数据 / current_run**（指针仍 `20261219-232234-462537`；隔离 dry-run 到 tmp）。
- [x] **未逆向破解鉴权/签名/私有接口**（`Channel:"theatre_pc"` 为公开 JS 明文常量，公开 GET）。
- [x] **未伪造**场次/日期/钟点/票态（缺钟点留发现层不建 Event；ticket 恒 UNKNOWN）。
- [x] **未 default 票务平台全古典**（music_scope 只由冻结 classify 裁决）。
- [x] Git：显式 `git add <path>`，`git diff --check`，不 amend/rebase/squash/force push；保护其他 agent 未跟踪工作。
- 全部变更均为：调查 + 来源实现 + 测试 + **隔离运行**（不写正式 DB、不切指针、不放行隔离为正式）。

---

## 8. 测试与验证

| 测试 | 结果 |
|---|---|
| `tests/test_whqt_adapter.py`（12 项） | PASS |
| `tests/test_m4_s3_recommendation_filter.py`（含武汉 CITY_TZ 4 项） | PASS |
| 真实隔离运行（--real，17 场） | PASS（字段齐全、ticket UNKNOWN、event_id 唯一） |
| 隔离 M4（26 源，同一口径对照） | PASS（+2 INCLUDED，零回归） |
| **全量测试套件** | **2190 passed / 3 skipped**（3 skip 为环境 symlink 权限，与本次无关；基线 2174 → 2190，零回归） |

---

## 9. M7-WH-R 必答 8 问

1. **武汉琴台是否值得作为武汉第一方古典来源接入？**
   → **值得**。`floor-bill-board` + `good/shows` 带公开 `Channel: theatre_pc` 头即可得**真实逐场演出（含日期+开演钟点+场馆）**，是武汉唯一高价值第一方古典源，发现与逐场均真实可得（完整 VERIFIED 能力，非 njsjy 那种钟点锁门禁需特判）。

2. **"先发现，后补充"原则下，最小可行接入方式？**
   → `sources/whqt.py`（复用 wxdjy 契约：billboard 发现 + shows 逐场详情 → 冻结 build_event）+ `scripts/run_whqt.py`。已实现并隔离验证（§6）。

3. **能否先只保存发现/具体场次而不建 Event？**
   → 可（`floor-bill-board` 即发现层；缺钟点的场次本就留发现层不建 Event）。当前所有琴台在售项目均能取到钟点，故均建 Event。

4. **哪些字段可靠提取、哪些留空/待确认？**
   → 可靠：`event_date`/`start_time`（showTime 完整钟点）、`venue`（placeCname）、`city`、`event_name`、`source_url`。恒留待确认：`ticket_status`（恒 UNKNOWN，保利 stopSale/showStatusName 歧义不虚构）、`program`/`performers`（无独立节目单文本，仅 title 可得）。`music_scope` 由冻结 classify 裁决。

5. **与其它来源（Wu 全国/票务平台）如何保持独立 / 去重？**
   → `source=whqt` 身份独立；`make_event_id` 含 source 前缀，与 `source=wu`/`source=wxdjy` 等同场天然分键不合并。隔离 M4 实测 `cross_source_fid_groups=10`（无武汉与其他源折叠），`run_id_conflicts` 空。

6. **后续补充字段（program/票态）如何进入既有确认流程？**
   → 复用 M4-S3 推荐链：VERIFIED 场次 → `recommend` 投影（需 CITY_TZ 武汉，已加）；票态/节目单补充走既有 Evidence/Event 完善机制，不在当前 adapter 内伪造。

7. **如果当前不值得实施，最关键的阻塞证据？**
   → **当前值得实施**（发现+逐场均真实可得）。历史唯一"阻塞证据"（1038 需逆向）**已被证伪**（缺公开 `Channel` 头即解）。

8. **当前武汉古典推荐增量为何只有 +2？**
   → 武汉净增 +2 INCLUDED（合唱类，冻结 classify 判 CLASSICAL）。8 场真实交响音乐会暂不进古典推荐，因**冻结 `classify.py` 词表/规则局限**（裸泛词非信号 + `CLASSICAL_COMPOSERS` 仅 21 位不收柴可夫斯基等）——详见 §6.4，属独立 Owner 决策项，非发现能力问题。

---

## 10. 最终结论与状态

- **状态：`READY FOR OWNER REVIEW`**
- **核心结论**：历史"武汉琴台需逆向鉴权、发现层阻塞、DEFER"**错误**。根因 = 缺公开 `Channel` header（明文常量 `theatre_pc`），带正确头即得真实逐场演出。武汉琴台与无锡保利 wxdjy 同构，`sources/whqt.py` 已按"先发现，后补充"实现并**真实隔离验证**：真实 17 场逐场事件、隔离 M4 **+2 INCLUDED 零回归**、全量 2190 passed/3 skipped。
- **已交付但未发布**：代码 + fixtures + 测试 + 隔离运行（**未切指针、未落正式 DB、未放行隔离为正式**）。
- **留给 Owner 决策**：
  1. **是否正式接入 whqt 并发布**（切 current_run / 落正式数据——本任务只到隔离验证，未授权正式发布）；
  2. **是否扩展冻结 `classify.py` 作曲/规则边界**（使 8 场真实交响音乐会进入古典推荐；改 Frozen Core 需另行决策）；
  3. 是否追加琴台 `good/shows` 的节目单/票价字段补充（当前仅 title）。

---

## 11. 交付物与归档

- **本报告**：`docs/delivery/cities/other/M7_WUHAN_QINTAI_REASSESSMENT_20261220.md`
- **历史报告修正**：`R1_C_WUHAN_SOURCE_PRECHECK.md`、`R1_C_WUHAN_DISCOVERY_LAYER_REVIEW.md` —— 均追加"后续进展"节，更正 1038 判定（详见各文件末节）；历史正文结论保留、不改写。
- **代码**：`chordins_core/sources/whqt.py`、`scripts/run_whqt.py`、`chordins_core/pipeline/recommendation_filter.py`（CITY_TZ）、`chordins_core/pipeline/normalize.py`（归一）、`chordins_core/sources/registry.py`（登记）
- **fixtures**：`chordins_core/fixtures/whqt/`（floor_billboard.json + 8×shows_*.json，真实采集）
- **测试**：`tests/test_whqt_adapter.py`、`tests/test_m4_s3_recommendation_filter.py`（武汉块）
- **隔离运行产物**（`_m7_whqt_reassess_20261220/`，gitignored，不进 Git）：真实 ndjson/sqlite、隔离 M4 tmp 归档、探测脚本
- **Git**：本轮提交 + push 至 origin/master，确认 `HEAD == origin/master`。
