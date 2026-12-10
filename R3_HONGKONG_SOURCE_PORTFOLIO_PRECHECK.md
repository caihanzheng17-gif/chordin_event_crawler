# R3 香港其他第一方来源预检与优先级评估

- **日期**：2026-12-10
- **性质**：只读预检（不修改代码/DB/正式数据；不重新构建 M4；不切换 current_run；不接入任何新来源；不改 HK Phil 已发布实现；不改 Frozen Core；不 Git commit/push；不更新 Notion）
- **前置**：HK Phil 已正式发布（`20261210-111400-007675`，56 输入 / 42 VERIFIED+CLASSICAL / 窗口 5 条，五城零回归 PASS）
- **结论一句话**：**香港来源组合可扩展为「HK Phil（主源，已交付）＋ 香港艺术节（完整逐场源，本轮重大升级）＋ LCSD（低成本官方发现层）＋ 票务旁路」**。本轮最重要的实证升级是：**香港艺术节从既往"SPA 不可达/DISCOVERY_ONLY"升级为 SSR/Gatsby 可直连的完整逐场源**，且**间接提供香港小交响乐团(HKSL)的可达通道**。

---

## 1. 香港来源组合总览（2026-12-10 实测版）

| 来源 | 类别 | 本环境可达性(本轮) | 逐场可达性 | 古典相关性 | 与现有源重叠 | 分类 |
|---|---|---|---|---|---|---|
| **HK Phil** `hkphil.org` | 自营乐团季 | ✅ 200 SSR | ✅ 完整（已交付） | 高 | 无 | **ACTIVE**（已发布） |
| **香港艺术节** `hk.artsfestival.org` | 年度节日(55届) | ✅ 200 Gatsby SSR | ✅ 完整(2027-02/03) | 高(18/45) | **无 HK Phil**；含 HKSL/HKCO | **IMPLEMENTED/UNPUBLISHED**（待开发） |
| **LCSD 康文署** `lcsd.gov.hk` | 政府/主办/场馆 | ✅ 200 XML+SSR | ✅ 完整(滚动窗口) | 中高 | 部分(政府主办) | **DORMANT OBSERVE**（低成本发现候选） |
| **HKSL 香港小交响** `hksl.org` | 职业乐团 | ❌ https 000/http 301 | 自有域不可达；**经艺术节可达** | 高 | 无 | DORMANT OBSERVE（艺术节通道） |
| **HKCO 香港中乐团** `hkco.org` | 中乐团 | ✅ 302/可及(中乐) | 有 | 低(中乐) | 无 | DEFER（古典价值低） |
| **西九文化区** `westkowloon.hk` | 表演艺术场地 | ❌ 301封堵 | 否 | 低(古典极少) | 无 | DEFER（连通受限+低频） |
| **URBTIX / HK Ticketing** | 票务聚合 | ❌ JS挑战墙 | 否 | — | — | 仅票务旁路，不作源 |

---

## 2. 逐源证据与状态

### 2.1 HK Phil（ACTIVE，已交付，复查）

- 状态：**ACTIVE**，正式 run `20261210-111400-007675`，56 输入 / 42 VERIFIED+CLASSICAL / 窗口 5 条。
- 本次无需复查（本轮聚焦其他来源）。作为**现状锚点**：HK Phil 全年 2026-27 乐季 30+ 场、国际客座（Dudamel/Yo-Yo Ma/Lang Lang 等）、零跨源重叠。
- 详情见 `R2_HONGKONG_HKPHIL_IMPLEMENTATION_REPORT.md`。

### 2.2 香港艺术节（本轮重大升级）— 需公网复核/开发候选

- **官方入口**：`https://www.hk.artsfestival.org/`（`hkartfestival.org` 301 → 此域；`hk.artsfestival.org` 为真实主域）。年度国际艺术节，**第 55 届 2027-02/03**。
- **本轮实证（关键）**：
  - `https://www.hk.artsfestival.org/en/programme?genre=music` **HTTP 200 / 822,478 字节**，**Gatsby 静态 SSR**（`/webpack-runtime-*.js`、非 Nuxt、SSR body 8KB 含节目正文、非纯 SPA 壳）。
  - Gatsby 数据直连 `https://www.hk.artsfestival.org/page-data/en/programme/page-data.json` **HTTP 200 / 232KB**：`pageContext.listingLdProgrammes` = **45 个节目**（`Permalink / MainBillEn/Tc/Sc / ShortTitleSc`，**含简体 Sc**）；`mainBill` 双语节目名列表。
  - 古典详情页 `.../en/programme/Bruce-Liu-with-the-Orchestre-symphonique-de-Montreal`（HTTP 200 / 593KB）及其 `page-data.json`（HTTP 200 / 62KB）含**完整逐场**：`PerformanceDetail[N].StartTime/EndTime = 2027-02-18 12:00/14:10`（UTC+00:00，需时区换算）、`PerformanceVenue.Address = Concert Hall, Hong Kong Cultural Centre`、`PerformancePrice[M].Price/PriceCategory/Zone/Zoning/Open`、`Title/Ticketed/Category/PerformanceBookingLink`。
- **古典密度**：45 节目中 **18 个古典/音乐相关候选**，其中西方古典高价值约 12–15 个（Steven Isserlis 大提琴、Jaeden Izik-Dzurko 钢琴、Esther Yoo×张昊辰二重奏、曾韵×韦子健圆号钢琴×2、陈玮亮×林芍彬管风琴、巴赫圣约翰/圣马太受难曲×2、刘晓禹/杰登×蒙特利尔交响×2、Ralph van Raat「科隆音乐会」等）。
- **重要副带价值**：节目单含 **`HKS-Jazz-Classical-and-Everything-in-Between`（香港小交响乐团）** 和 **`HKCO-The-Flower-Princess`（香港中乐团）** ——即**艺术节源可发现 HKSL/HKCO 的场次**，解决 HKSL 自有域本环境不可达的覆盖缺口。
- **窗口考量**：全部演出集中在 **2027-02/03**；当前今天=2026-12-10，窗口至 2027-01-09 → **现在全在窗口外**，入窗需待 2027-01-09 后陆续滑入。作为"未来发现层"价值高。
- **状态**：既往 R2 预检 JUDGE="DISCOVERY_ONLY / SPA 不可达"——**本轮实证否定了该判断**（Gatsby SSR + page-data.json 直连，无需 headless/反推 API）。升级为 **IMPLEMENTED/UNPUBLISHED 候选（完整逐场源）**。
- **最小可行接入机制**：新建 `sources/hkarts.py`（Gatsby 数据直连）：① 抓 `page-data/en/programme/page-data.json` 得 45 节目 slug；② 逐节目抓 `page-data/en/programme/{Permalink}/page-data.json` 取逐场；③ `build_event` 用 `/sc` 数据面（Sc 标题 fmt）；④ `CITY_TZ` 已含香港（R2 已授权），可直接进推荐层。**无需新建爬虫运行时**，复用主链模式。
- **是否现在开发**：**建议等下一轮（owner 审核后）优先开发**——数据完整、无逆向、零 HK Phil 重叠，但须先明确过滤（仅保留古典相关节目；剔除京剧/中乐/K-pop/展览/舞蹈）。

### 2.3 LCSD 康文署（本轮升级为低成本发现层）

- **官方入口**：`https://www.lcsd.gov.hk/`（HTTP 200，政府门面）。文化节目组 `.../Programme/tc/index.html`（HTTP 200，shell）下属分类页 `.../Programme/tc/music/index.html`（HTTP 200）。
- **本轮实证（关键）**：
  - 页面为 JS shell（数据由 `js/common.js` 经 `x2js` 从 **XML** 加载）：`url: "../../"+lang+"/"+section_folder+"/xml/section_highlight.xml"`。
  - **XML 直连** `https://www.lcsd.gov.hk/CE/CulturalService/Programme/tc/music/xml/section_highlight.xml` **HTTP 200 / 1,053,040 字节**：**715 条 program**（含 `title/start_date/end_date/item_status/main_section_page_path`），年份 2016–2027；历史以 `item_status=ended` 标记，**6 条未来真实节目**（滚动窗口）：普契尼《波希米亞生涯》2026-12-11~13、香港愛樂民樂團 12-12、香港聖樂團七十周年 12-13、朱仟青/吳希維 12-18~20、無伴奏合唱 2027-01-13~27、泛亞交響樂團《黃河·梁祝》2027-01-16~17。
  - **详情页 SSR** `.../Programme/tc/music/programs_2031.html` **HTTP 200 / 22KB** 含**完整逐场**：`11.12.26(五) 19:30 / 12.12.26(六) 19:30 / 13.12.26(日) 14:30`、`香港大會堂音樂廳`、`$720,$520,$380,$280`、`立即購買`（URBTIX 链）。
- **古典相关性**：中高（普契尼歌剧、泛亞交響、香港聖樂團、香港愛樂民樂團均为真实新古典/音乐供给）。
- **关键局限**：
  1. **XML 为「滚动高亮/当季推荐」而非全年全量索引**——未来条目仅 6 条，694 条历史 `ended`；随官方更新滚入新推荐（发现增量轮动）。
  2. **索引 XML 无场馆字段**（`venue/venue_name` 空），需逐详情页取场馆/票价（多一步）。
  3. **政府/场馆聚合层**：LCSD 主办演出（如大会堂音乐厅的政府节目）与部分乐团/场馆票务源**潜在重叠**，需 cross-source 去重（cross_source_matching 已有能力）。
- **状态**：既往 R2="DEFER（连通受限）" + NEXT_REGIONS="READY_WITH_CONCERNS（逐场馆分散）"。**本轮实证**：XML+SSR **本环境可直连、无鉴权、含真实未来逐场** → 升级为 **DORMANT OBSERVE（低成本官方发现源）**。不因"页面 JS 驱动"放弃（XML 数据面本身可直连）。
- **最小可行接入机制**：抓 `Programme/tc/{music|dance|opera}/xml/section_highlight.xml` + 按 `start_date>=today` 过滤未来 → 逐条详情页 `programs_{page_id}.html` 取逐场。**早期发现优先**：可先只采 XML 索引的节目+日期范围（发现层），再完善详情页逐场。
- **是否现在开发**：**建议低成本早期发现层**（后继 HK Phil/艺术节之后），先不追求全年全量。

### 2.4 HKSL 香港小交响乐团

- **官方入口**：`hksl.org`。职业乐团，规模小于 HK Phil。
- **本轮实证**：https `www.hksl.org` 各类路径持续 **000/403/301 波动**，本环境无法直接抓取正文（与既往一致）；但**艺术节节目单含其条目**（`HKS-Jazz-Classical-and-Everything-in-Between`），即**经艺术节源可达其场次**。
- **古典相关性**：高；**与 HK Phil 无重叠**（独立乐团）。
- **状态**：自有域 **RESEARCH_NEEDED / 连通受限**；**有效覆盖通道 = 香港艺术节源**（当前不可独立建源，但非空白）。
- **是否现在开发**：不独立开发；待艺术节源接入后其 HKSL 场次自然覆盖；后续如需增密可再评估 hksl.org 连通（采集代理策略，非逆向）。

### 2.5 HKCO 香港中乐团（DEFER）

- **官方入口**：`hkco.org`（HTTP 302 → `/tc/index.html`，繁中站，可及但中乐为主）。
- **古典相关性**：**低**（中乐/民族音乐为主体，非西方古典）；裁定**不纳入**经典源（同既往 REJECTED 结论）。
- **副带**：艺术节含其节目（`HKCO-The-Flower-Princess`），若走艺术节源可顺带发现，但不作为独立目标。

### 2.6 西九文化区（DEFER）

- **官方入口**：`westkowloon.hk`（本轮 https 301 封堵，`/en/whats-on` `/en/performance` 均 301，内容不可达）；表演艺术场地（自由空间/戏曲中心）**古典以西方古典观比例极低**（既往确认），多为跨媒介/展览/流行。
- **状态**：**DEFER**（连通受限 + 古典价值低）。不作投入。

### 2.7 URBTIX / HK Ticketing（仅票务旁路，不作源）

- `urbtix.hk` / `ticketing.urbtix.hk` / `hkticketing.com`：本轮全 **000**，既往确认为 **JS 混淆 anti-bot 挑战墙**（`EO_Bot_Ssid` cookie）。
- 仅作**票务旁路**（购票链），**绝不逆向鉴权**；不作第一方逐场供给。

---

## 3. 与现有来源的覆盖关系 / 重叠判定

| 新源 | 与 HK Phil | 与既有 5 城源 | 与香港其他新源 |
|---|---|---|---|
| 香港艺术节 | **零重叠**（港乐不参艺术节） | 零（香港独立城市） | 含 HKSL/HKCO 条目（互补非冲突） |
| LCSD | **部分潜在重叠**（政府主办 + 大会堂音乐厅/文化中心场馆演出与港乐/乐团可能同场） | 零 | 与艺术节无重叠（不同档期/主办） |
| HKSL | 零重叠 | 零 | 经艺术节覆盖 |
| HKCO | 低（中乐边界） | 零 | 经艺术节覆盖 |

**去重机制**：项目已有 `cross_source_matching.py`（sim≥0.8 → SAME）可处理 LCSD 与场馆/乐团同场去重；香港五城零跨源重叠基调保持。艺术节/LCSD 进入后需跑 cross-source 复核。

---

## 4. 优先级排序

**P1（最优先，下一轮建议开发）— 香港艺术节**
证据最强：Gatsby `page-data.json` 直连无逆向、完整逐场（日期/时间/场馆/票价/Sc 标题）、古典密度 18/45、零 HK Phil 重叠、兼覆盖 HKSL/HKCO。局限仅为"2027-02/03 现均窗口外"，但恰为**未来 1-2 月的优质发现层**（随窗口滑入成为可推荐增量）。
接入成本：中低（1 Adapter + 过滤古典 + 时区换算）。

**P2（低成本早期发现层）— LCSD**
证据：XML `section_highlight.xml` + SSR 详情页本环境直连、含真实未来逐场。局限为"滚动非全量 + 索引缺场馆"。宜作为**早期发现/周期巡检层**（先采 XML 线索，再补详情），成本低。
接入成本：低（2-3 步 XML→详情）。

**P3（暂缓观察）— HKSL / HKCO（经艺术节覆盖）**
不独立建源；待艺术节接入后其场次自然覆盖。HKSL 自有域连通后续可评估采集代理（非逆向）。

**DEFER — 西九**（连通+低频）、**HKCO 独立源**（古典价值低）、**URBTIX/HK Ticketing**（JS 墙，票务旁路）。

---

## 5. 建议实施顺序与依赖

1. **现状**：HK Phil 已 ACTIVE。香港 `CITY_TZ` 已含 `Asia/Hong_Kong`（R2 owner 已授权）→ **新源可直通推荐层，无前置授权阻塞**。
2. **Step 1（下一轮，owner 审核后）**：开发 **香港艺术节** Adapter（`run_hkarts.py`）。依赖：无；数据面 `/sc`（Sc 标题）。验收：2027-02 场次在新窗滑入后可推荐；五城零回归；与 HK Phil 零重叠确认。
3. **Step 2**：接入 **LCSD 低成本发现层**（XML 索引 + 详情补全），作周期巡检增量。
4. **Step 3**：cross-source 复核（艺术节/LCSD 与 HK Phil、各场馆去重），确认无重复覆盖。
5. **Step 4（可选轮）**：HKSL 自有域连通评估（采集代理）或维持艺术节覆盖。

---

## 6. DEFER / REJECT 明确理由

- **DEFER - 西九文化区**：本环境 https 301 封堵，内容不可达；且其表演艺术场地古典以西方古典比例极低（多为跨媒介/展览/流行），即使可达有效古典新增也有限。**连通受限 + 古典价值低**。
- **DEFER - HKCO 独立源**：中乐/民族音乐为主体，非本项目西方古典目标；**古典相关性低**。通过艺术节顺带发现即可，不值得独立投入。
- **DEFER - HKSL 自有域**：`hksl.org` 本环境 https 持续不通；**不盲目猜测域/不探测**；经艺术节源已可覆盖其场次，不构成覆盖空白。后续如需增密再走采集代理评估（非逆向）。
- **DEFER - URBTIX / HK Ticketing**：JS 混淆 anti-bot 挑战墙；**仅票务旁路，绝不作第一方逐场源、不逆向鉴权**。
- **REJECTED（原判定维持）- M+ 西九**：当代艺术馆，无西古典。

---

## 7. 决策摘要（供 Owner）

**下一轮最值得让 DP 实施的来源：香港艺术节（hk.artsfestival.org）。**

- **为什么**：本轮实证其 Gatsby `page-data.json` 直连、无需逆向、完整逐场（日期/时间/场馆/票价/简体标题）、古典密度高（18/45）、与 HK Phil **零重叠**、且**一并覆盖 HKSL/HKCO** 场次。远超既往"SPA 不可达"的定论。
- **顺带**：LCSD 建议作低成本发现层较后接入。
- **新增覆盖判定**：艺术节当前 2027-02/03 全窗口外 → **不破坏现状（零回归）**，随窗口滑入成 2027-01 下旬后增量；LCSD 提供当季（12/15~01）真实增量候选。
- **无前置阻塞**：`CITY_TZ` 香港已授权；无需再扩 schema/分类器；仅需 1 个新 Adapter + 古典过滤 + UTC→Asia/Hong_Kong 时区换算 + `/sc` 数据面。

**待 Owner 审核决定后再进入开发；本报告完，本轮不自行实现任何新源。**

---

## 附：本轮真实采集证据文件（`.r3_hk_portfolio/`）

- `lcsd_prog.html` / `lcsd_music.html` — LCSD 文化节目组/音乐分类页（JS shell 证明）
- `music_highlight.xml` — LCSD music `section_highlight.xml`（1.05MB，715 条，含 6 条未来）
- `prog_2031.html` — LCSD 普契尼《波希米亞生涯》详情页（22KB，完整逐场）
- `programs.js` / `common.js` — LCSD 数据加载机制（x2js + XML，含 `xml/section_highlight.xml` 路径）
- `artfest_music.html` / `artfest_pagedata.json` — 艺术节 `genre=music` 页 + `page-data.json`（45 节目索引）
- `artfest_bruceliu.html` / `artfest_bruceliu_data.json` — 艺术节古典详情页 + `page-data.json`（完整逐场 PerformanceDetail/PerformanceVenue/PerformancePrice）
- 外加可达性探测记录（hksl/西九/票务全 000/301，不猜测域）
