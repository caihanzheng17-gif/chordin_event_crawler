# R2 香港地区来源评估与接入预检

- **日期**：2026-12-10
- **性质**：只读预检与方案（不切换正式交付、不改 Frozen Core / M4 推荐逻辑 / 正式 DB schema；不执行 git commit / push；不更新 Notion）
- **结论一句话**：**香港值得开始地区来源建设，首选源 = 香港管弦乐团 HK Phil（本轮真实可及、SSR、逐场字段全），判 READY**；其余官方源本环境不可达或古典相关性低，判 DISCOVERY_ONLY / DEFER；**前置授权项 = CITY_TZ 扩展（含 `Asia/Hong_Kong` 时区），在此之前香港逐场进推荐层一律 `NEEDS_REVIEW`**。

---

## 1. Task 1 — 现有项目证据（不重复全国来源审查）

### 1.1 KAJIMOTO：唯一机制上已"含香港"的既有来源
`chordins_core/sources/kajimoto.py` 在 M7 全国化接入（2026-11）时，已将香港纳入中国门并保留不回退：

- `CHINA_CITY_SET = {"上海", "北京", "香港"}`（`kajimoto.py:69`）
- `_CITY_CANONICAL = {..., "香港": "香港"}`（`kajimoto.py:71`）
- 场馆映射 `"香港文化中心": "香港文化中心"`（`kajimoto.py:80`，`# Hong Kong Cultural Centre`）
- 产品地域范围明确"含中国大陆及港澳"（`M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md:50`："保留 `香港` 不回退，无数据城市不虚构"）

→ **结论**：KAJIMOTO 是"具备香港识别能力的既有来源"，可作为香港的**发现层 / 佐证层**复用，但**不是**香港逐场主源。

### 1.2 KAJIMOTO 香港场次的实际供给（关键约束）
实测捕获样本 `chordins_core/fixtures/kajimoto/schedule_full.html`（2026-11-26 全量捕获，355 卡 / 208 唯一 project slug / 年份 2019–2027）：

- 其中中国条目仅 **5 条，且全部为 2025 年历史场**：
  - 香港 = **Sir András Schiff & Cappella Andrea Barca Asia Tour 2025，2025-03-18 / 03-19，香港文化中心**（×2）
  - 北京 ×2、上海 RCO Brass 2025-11-23
- 用今日（2026-12-10）跑 base run，这些香港场次会被 past-date gate 合理过滤 → `EVENTS_RECORDED=0`（与 M7 主线报告结论一致，非 bug）。

→ **结论**：KAJIMOTO 机制支持香港，但**当前无未来香港逐场**。香港场次需 `--real` 真实采集才能进入，且即便进入也受 §1.5 的 CITY_TZ 约束。

### 1.3 Wu 全国项目线索层（discover_project_feed）
- 项目线索层 `wu_national_project_leads.db`（只读层，独立于 core）当前**无表、无记录的香港 Project Lead**。
- Wu page 均以大陆城市停靠为主，未发现香港巡演停靠正证据。**不虚构香港城市关联**。

### 1.4 既往调查报告（背景支撑，非本轮重复）
- `NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md`（§2.2/§3.2/§5）：HK Phil `hkphil.org` 判 **READY_FOR_IMPLEMENTATION**（Gatsby 静态、76+ `/concert/{slug}`、字段全、无 anti-bot）。
- `NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md`（§5 香港独立市场）：重申 HK Phil 为核心源，香港需独立数据接入策略（bilingual 去重、URBTIX、`Asia/Hong_Kong`、海外连通）。

### 1.5 前置授权项 — CITY_TZ 无香港（硬约束）
`chordins_core/pipeline/recommendation_filter.py:50` `CITY_TZ` 当前仅 `{深圳, 广州, 上海, 北京, 南京, 天津}`（均 `Asia/Shanghai`）。**无香港**。

- 推荐层 `recommendation_filter.py:215`：`city not in CITY_TZ` → 一律 `NEEDS_REVIEW("未知城市")`，永不 `INCLUDED`、不产窗内可售推荐。
- 香港时区为 `Asia/Hong_Kong`（≠ `Asia/Shanghai`），无法像内地新城只加一行。
- → **香港逐场入推荐层的正式建设，必须以"扩展 CITY_TZ 含香港 + `Asia/Hong_Kong` 时区"为 owner 前置授权**。此决定属 owner 决策（既往 R1 天津/南京均为 owner 审批后扩展）。

---

## 2. Task 2 — 香港官方来源预检（本轮真实可达性验证）

### 2.1 本环境 curl 可达性（2026-12-10，A=普通 UA，max-time 15–25s）

| 来源 | 域 | 本环境可达 | 备注 |
|---|---|---|---|
| **香港管弦乐团 HK Phil** | `hkphil.org` | ✅ **HTTP 200，486KB** | 唯一本环境可真实抓取的香港官方源 |
| 香港小交响乐团 | `hksl.org` | ❌ 000（代理不可达） | 既往 UNVERIFIED（正文经代理 000） |
| 香港艺术节 | `hk.artsfestival.org` | ❌ 000 | 既往 READY_WITH_CONCERNS（SPA/JS 过滤） |
| 康文署 LCSD | `lcsd.gov.hk` | ❌ 000 | 政府场馆/票务层 |
| 香港中乐团 | `hkco.org` | —（既往 502/000） | 中乐，古典相关性低 |

### 2.2 HK Phil — 本轮真实抓取证据（READY）
抓取 `https://www.hkphil.org/concert`（列表页，**SSR，非 SPA，无 anti-bot**）：

- **规模**：解析出 **27 个音乐会块**；全文 **105 个日期 token**，年份分布 `2026:44 / 2027:61`，覆盖 DEC–NOV 全年 12 个月 → 完整、活跃的 **2026-27 乐季**。
- **逐场字段（每块 SSR，直接可 grep）**：
  - 具体日期+时间+多场次：`16 SEP 2026 (Wed) 7:30pm / 17 SEP 2026 (Thu) 7:30pm`
  - 场馆：`Hong Kong Cultural Centre Concert Hall`
  - 票价（HKD）：`$780 $600 $420 $340`
  - 艺术家及角色：`Manfred Honeck, Conductor`
  - 完整节目单 Programme（曲目/作曲家/乐团委约等）
  - 事件类型：`Orchestra Concert` 等
- **详情页 / source_url**：每块含稳定 `/concert/{slug}` 链接（已见 66 个路由，含 Dudamel / Yo-Yo Ma / Levit / Lang Lang / Tsujii / Honeck / Peltokoski 等国际客座），Gatsby 静态路由稳定。详情页本体是 2.8KB SPA 壳（需 JS），**但列表页已含全部逐场字段，无需依赖详情页**。
- **语言**：英文为主（`lang="en"`，站点亦含繁中 `zh-hk`）。

→ **本轮判定：READY**。单列表页 SSR 即可成规模解析（日期/时间/场馆/票价/艺术家/节目/详情页 URL 全有），无需逆向、无 anti-bot，与既往 VERIFIED 结论一致并升级为"本环境真实验证"。

### 2.3 需公网复核的补充源（本环境 000，未实抓）
- **香港小交响乐团 hksl.org**（职业乐团，量小）：本环境不可达，保留 RESEARCH_NEEDED。
- **香港艺术节 hk.artsfestival.org**（年度 2-3 月节日）：SPA/JS 客户端过滤，需反推 API 或 headless；本环境 000。判 DISCOVERY_ONLY（有真实项目但缺乏稳定可及逐场）。
- **香港中乐团 hkco.org**：中乐为主，古典相关性低 → 不纳入。

### 2.4 票务 / 场馆层
- **URBTIX（`urbtix.hk`）**：JS 挑战墙，仅作票务旁路，不作第一方逐场源。
- **香港文化中心 / 香港大会堂**：HK Phil 逐场已含场馆字段（香港文化中心音乐厅），SKILL 无需单独场馆源即可覆盖主要演出场馆。

---

## 3. Task 3 — 按既定原则分类

| 来源 | 官方身份/入口 | 未来真实项目 | 逐场日期/时间/场馆 | 稳定详情页+source_url | 古典相关性 | 与全国源重叠 | 独立增量 | 分类 |
|---|---|---|---|---|---|---|---|---|
| **HK Phil** `hkphil.org` | ✅ 自营乐团季 | ✅ 2026-27 全年 | ✅ 全有（SSR 列表页） | ✅ `/concert/{slug}` 66 | ✅ 高 | 无（香港零已接入） | 高（全新城市+国际巡演） | **READY** |
| 香港小交响 `hksl.org` | ✅ 职业乐团 | 有（未验证） | 未验证（本环境不可达） | 未验证 | ✅ | 无 | 中（量小于 HK Phil） | RESEARCH_NEEDED / DEFER |
| 香港艺术节 `hk.artsfestival.org` | ✅ 年度节日 | ✅ 有（2027-02/03） | 部分（SPA 客户端过滤） | 部分 | ✅（含非古典） | 低 | 中（窗口集中） | DISCOVERY_ONLY |
| 香港中乐团 `hkco.org` | ✅ 中乐团 | 有 | 未验证 | 未验证 | ❌ 低（中乐） | 无 | 低 | REJECTED（古典价值低） |
| URBTIX `urbtix.hk` | 票务平台 | — | — | JS 挑战墙 | — | — | — | 仅票务旁路，不作第一方源 |
| LCSD / 文化中心 / 大会堂 | 政府/场馆 | 部分 | 本环境不可达 | 本环境不可达 | 中 | 低 | 中 | DEFER（连通受限） |

遵循原则：
- **先发现，后完善**：本轮以 HK Phil 逐场为核心，香港艺术节作发现层，不一轮覆盖香港全部古典。
- **不因缺逐时否定项目发现**：香港艺术节虽 SPA，但其项目发现价值保留 → DISCOVERY_ONLY。
- **不把项目线索变 Event**：香港艺术节/KAJIMOTO 香港项目只作线索，不建 Event。
- **不逆向鉴权/绕过访问控制**：URBTIX JS 墙不逆向；hksl/lcsd 000 不猜测域。
- **不把票务聚合当第一方**：URBTIX 仅票务旁路。

---

## 4. Task 4 — 形成接入建议

### 4.1 香港来源组合及分级
- **主源（READY）**：HK Phil —— 单源即可成规模建站，全年 30+ 场、国际客座流量大、零跨源重复。
- **补充/发现层（DISCOVERY_ONLY）**：香港艺术节（年度节日）、KAJIMOTO 香港（已含 `CHINA_CITY_SET`，作 Promoter 佐证）。
- **暂缓（DEFER / RESEARCH_NEEDED）**：香港小交响 hksl（量小+连通受限）、LCSD（连通受限）。
- **不纳入（REJECTED）**：香港中乐团（古典价值低）。

### 4.2 最值得优先接入的来源
**香港管弦乐团 HK Phil**。
理由：本环境真实 HTTP 200 + SSR 列表页含全部逐场字段（日期/时间/场馆/票价/艺术家/节目/详情页 slug）+ 无 anti-bot + 国际巡演增量价值高 + 与现有全国源零重叠。

### 4.3 是否值得开始 Adapter 实施
**是（具备条件），但分两步，且须先取得前置授权：**

1. **前置授权（owner 决策，门槛）**：扩展 `CITY_TZ` 加入 `香港: "Asia/Hong_Kong"`，并配套 `_CITY_CANONICAL`/城市归一为香港。在此之前，HK Phil 逐场即便搭建且 CLASSICAL，也恒 `NEEDS_REVIEW("未知城市")`、不产窗内推荐。
   - 对比先例：南京/天津均为 **R1 owner 批准扩 CITY_TZ 后才正式交付**（见记忆 `r1-nanjing-source-and-city-gate`、`r1-t2-tianjin-source-portfolio`）。
2. **Adapter 实施（获授权后）**：新建 `sources/hkphil.py`，复用主链 run 模式（`run_hk*.py`）、F-id 不变式、bilingual EN↔繁中↔简体 名匹配。HK Phil 列表页 SSR 单页即可解析，无需新建爬虫运行时。

> 本轮**不擅自实施**（任务要求：先完成预检和方案；不切换正式交付）。

### 4.4 若暂不实施，保留哪些发现层证据
- **HK Phil**：保留 `.r2_hk_precheck/hk_concert.html`（486KB 列表页真实快照）作为 READY 的证据锚点；66 个 `/concert/{slug}` 路由可作 source_url 清单。
- **香港艺术节 / 香港小交响 / LCSD**：保留既往调查报告结论（NEXT_REGIONS 系列）与 DISCOVERY_ONLY/DEFER 状态，不做域猜测。
- **KAJIMOTO 香港**：`CHINA_CITY_SET` 已含香港且不回退，作 Promoter 佐证保留；无未来逐场不虚构。
- **CITY_TZ 无香港**：作待授权前置项显式记录，供 owner 决策。

### 4.5 香港与现有全国来源的互补关系
- **零重叠**：当前香港零已接入源，HK Phil 全部产出为真实净增量（全新城市 + 全新国际艺术家/巡演覆盖）。
- **KAJIMOTO 佐证**：KAJIMOTO Promotion 源可对 (source=香港, date, venue=香港文化中心) 提供 Promoter 佐证（类似广州 GSO×星海、北京 NCPA×KAJIMOTO 的跨源匹配模式，证据见 `cross_source_matching.py` 路径）。
- **时区/语言差异**：香港 `Asia/Hong_Kong` ≠ 内地 `Asia/Shanghai`，bilingual 去重（繁中↔英文↔简体）为工程差异，但**不需要新建爬虫架构**，仅"独立来源注册 + bilingual 匹配 + 香港票务/连通语义"差异化处理。

---

## 5. 交付偏离与如实说明
- 本环境（代理）对 `hksl.org / hk.artsfestival.org / lcsd.gov.hk` 全部 000，仅 HK Phil 可真实抓取 → **HK Phil 结论为本轮升级验证，其余补充源结论沿用既往只读调查**，未做域猜测。
- `wu_national_project_leads.db` 当前为空表，无香港 Project Lead 记录 → 如实相告，不虚构。
- CIA 承诺中"不修改 Frozen Core/M4 推荐/正式 DB schema"已遵守：本轮零代码改动、零 DB 写入、零 git 操作。

---

## 附：本轮真实采集证据文件
- `.r2_hk_precheck/hk_concert.html` — HK Phil `/concert` SSR 列表页快照（486KB，27 块 / 105 日期 / 66 slug）
- `.r2_hk_precheck/hk_detail.html` — HK Phil 单个详情页（2.8KB SPA 壳，证明列表页为主解析面）
- 既往：`NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md`、`NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md`、`chordins_core/sources/kajimoto.py`、`chordins_core/fixtures/kajimoto/schedule_full.html`、`M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md`
