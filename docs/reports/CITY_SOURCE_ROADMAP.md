# CITY_SOURCE_ROADMAP 多城市来源接入统一优先级（本轮总报告）

- 调查日期：2026-12-16
- 性质：只读调查；未写 Adapter、未改正式数据、未提交业务代码；所有接入决定待 Owner 审阅
- 基线与前置：正式 HEAD=`559c9ba`；正式 delivery=`20261214-150239-306383`；现有 17 源（无 杭州/西安/重庆/厦门）
- 依赖的本轮报告：`HZPH_2_DELIVERY.md`、`HANGZHOU_SOURCE_SURVEY.md`、`XIAN_SOURCE_SURVEY.md`、`CHONGQING_SOURCE_SURVEY.md`、`XIAMEN_SOURCE_SURVEY.md`、`NATIONAL_SOURCE_EXPANSION_SURVEY.md`
- 与此前储备地图（`NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md`）的关系：本报告在其基础上，用**当前可用网络环境**对四城做增量核验，西安结论有升级

> 证据标注：【实】当日真实抓取；【码】源码能力；【推】推断；【报告】引用既有文档。

---

## 〇、结论速览：哪个城市最值得先推进

**推荐接入顺序：西安 → 厦门 → 杭州 → 重庆**（理由见各节）。

| 排名 | 城市 | 头号来源 | 结构化 | 反爬 | 窗口内真实古典 | 综合评估 | 接优先级 |
|---|---|---|---|---|---|---|---|
| 1 | **西安** | `snpac.com`（XSO/陕西大剧院/西安音乐厅） | ✅ JSON 票务 | 无/低 | XSO新年01-01、南捷克12-31 等 | **本轮最大意外收获**，字段完整含钟点 | **P0/P1** |
| 2 | **厦门** | 厦门爱乐 `xmpo.org` + 闽南大戏院 `mndxy.org` | ✅ JSON 双源 | 无 | 厦爱乐12-25、闽南12-23/27 | 乐团主源 + 票务通可复用 gzdjy | **P1** |
| 3 | **杭州** | HPO 官网乐季页 SSR + ZJSO（HEAD待投产） | ✅ SSR/Tribe | UA头 | HPO金笛01-15、ZJSO12-27 | 两支乐团双覆盖，城市前置已具备 | **P1/P2** |
| 4 | **重庆** | 文旅委审批出口（项目预警） | ⚠️ SSR 表格 | 无 | 有真古典但低频 | 官方逐场源缺失，审批作预警 | **暂缓/观望** |

---

## 一、优先接入城市与头号来源

### 1. 西安（优先，P0/P1）

- **头号来源**：`https://www.snpac.com`（陕西爱乐剧院管理：陕西大剧院 | 西安音乐厅 | 开元大剧院 | 西安大剧院，与 **XSO 西安交响乐团**同集团）
- **数据**：`GET /thvendor/ticket/program/getHotProgramList.xhtml` + 请求头 `cmpappkey: SXtheatre` → HTTP 200，JSON 21 条在售，字段含 `startTime`（完整钟点）/`stadiumName`/`venueName`/`minPrice`/`maxPrice`/`category`/`saleType`【实】
- **窗口内古典**：XSO 2027西安新年音乐会（2027-01-01 19:30）、南捷克爱乐2027新年音乐会（2026-12-31 19:30）等【实】
- **前置**：`CITY_TZ["西安"]=Asia/Shanghai` + `_CITY_CANONICAL["西安市"]="西安"`（owner）
- **Adapter 要点**：`cmpappkey: SXtheatre` 头；**CLASSICAL 词表过滤+补判**（21 条混大量非古典 + 「古典音乐会」标签不全）；场馆 id 过滤（743 西安音乐厅等）
- **储备地图更新**：储备地图原称西安主入口 xianch.com 不可达、西安=B 梯队「待国内探针」→ **已确认实际官方票务平台是 snpac.com，当前网络可达、JSON 结构化、字段完整、无/低反爬** → **西安升级为可接入候选**。这是本轮最大增量结论。

### 2. 厦门（第二，P1）

- **主源**：厦门爱乐 `http://www.xmpo.org`（HTTP 200→`/cn/Index.aspx`；`Ajax/NewsList.ashx?TypeId=10001&Page=1&PageSize=30&WebSiteID=10001` → JSON，total=224，字段 `AddDate`(日期)+`Source`(钟点)+`Title`+`Content`）【实】
- **第二源（复用）**：闽南大戏院 `www.mndxy.org`（`MService.asmx/searchV5`，**与 gzdjy 同款票务通契约**，urlencoded jsondata，OrgId=87/SiteId=53）【实】
- **窗口内古典**：厦门爱乐 12-25「俄罗斯的虹光」；闽南 12-23/27（【租场】）【实】
- **前置**：`CITY_TZ["厦门"]` + 归一（owner）
- **Adapter**：厦门爱乐直连 JSON；闽南**几乎 1:1 复用 `gzdjy.py`**（改 OrgId/SiteId/域名/场馆归属），成本极低

### 3. 杭州（第三，P1/P2）

- **HPO 官网乐季页（Discovery/核验）**：`www.hzpo.org/plan/{detailId}.html` SSR，`<div data-time="YYYY-MM-DD">标题</div>` 结构化，10 场含完整日期（窗口内 1 场金笛之夜 01-15）【实】；ICP 浙ICP备13030213号
- **ZJSO（已实现待投产）**：正式 HEAD 已含 adapter（Tribe 结构化，12-27 新年音乐会 INCLUDED）；**未切指针**
- **前置**：`CITY_TZ["杭州"]`/归一**已在 HEAD**
- **本文角色**：杭州爱乐官网乐季页作「官方排期确认 + 核验 HZPH-1 公众号 NEEDS_REVIEW + 未来窗口补充」；与 ZJSO 构成两支乐团双覆盖。窗口内现各 1 场，即时回报中等。

### 4. 重庆（暂缓/观望）

- 官方逐场源结构性缺失（交响团=歌剧院同单位无域、大剧院=保利代管无站、国泰=公众号）【实，与储备一致】
- 唯一可行动：**重庆市文旅委演出行政许可公示**（`whlyw.cq.gov.cn`，HTTP 200，SSR 表格周更）—— 定位**项目线索/预警层**（同 gd_whly_approval），无钟点、非可售排期
- **重庆暂缓**，仅建议审批预警作补充；待任一主馆/乐团官方逐场站出现再复评

---

## 二、来源类型划分（Adapter vs Discovery vs 排除）

| 来源 | 城市 | 类型 | 定位 | 依据 |
|---|---|---|---|---|
| `snpac.com`（XSO） | 西安 | 独立 Adapter（推荐 Event） | P0/P1 | JSON票务，字段完整，无反爬 |
| 厦门爱乐 `xmpo.org` | 厦门 | 独立 Adapter | P1 | JSON排期，字段完整 |
| 闽南大戏院 `mndxy.org` | 厦门 | 复用 gzdjy Adapter | P1 | 同款票务通契约 |
| HPO 官网乐季页 | 杭州 | Discovery/核验（不立即作推荐主干） | P1 | SSR，窗口内1场，详情字段少 |
| ZJSO | 杭州 | 独立 Adapter（已实现，待投产） | P1(投产) | Tribe结构化，HEAD已有 |
| 文旅委审批出口 | 重庆 | Discovery/项目预警（同 gd_whly） | 暂缓/观望 | 审批≠排期，无钟点 |
| 杭州大剧院 / 金沙湖 / 浙大紫金港 | 杭州 | 非独立源（仅场地属性） | 排除 | SPA+403 / 域名停靠 / 无独立面 |
| 嘉庚剧院（保利） | 厦门 | 排除（待保利API） | 低 | 滑块验证码鉴权锁死 |
| 保利院线（Poly）全国 | 全国 | DEFER | — | 无统一逐场API，各地经票务/反爬 |
| Wu/KAJIMOTO | 全国 | 维持现状 | — | 覆盖已充分，不扩展 |

---

## 三、哪类来源适合独立 Adapter / 复用 / ProjectLead

- **独立 Adapter（推荐 Event 主干）**：西安 snpac、厦门爱乐、闽南大戏院（复用 gzdjy）、ZJSO（已有）。
- **Discovery/项目线索辅助**：HPO 官网乐季页（核验+发现）、重庆文旅委审批出口（预警，同 gd_whly）、Wu/KAJIMOTO（已有，维持）。
- **复用而非新建**：闽南大戏院复用 gzdjy 票务通解析；重庆审批复用 gd_whly_approval 思路。
- **排除**：杭州各大剧院（SPA/无官网）、嘉庚（滑块）、高校/歌舞剧院（无结构化）。

---

## 四、开发顺序建议（供 Owner 决策）

**Phase 1（最先）**：
1. **西安 `snpac` Adapter**（P0/P1，字段最全、无反爬、窗口内多场）—— 本轮最大价值。
2. **厦门 `xmpo.org`（厦爱乐）Adapter** + **闽南大戏院复用 gzdjy**（P1，双源成本低）。

**Phase 2**：
3. **杭州 ZJSO 正式投产**（HEAD 已实现，仅切指针/owner 审批）+ **HPO 乐季页 Discovery/核验**（P1，窗口内现 1 场）。

**Phase 3（视 Phase 1/2 效果）**：
4. **重庆**：文旅委审批出口作项目预警（暂缓/观望到有官方逐场站）。

> 城市前置（`CITY_TZ` + `_CITY_CANONICAL` 扩展）为西安/厦门共用前置，须 owner 决策；杭州已具备。

---

## 五、下一阶段待验证（非阻塞）

1. **西安 snpac**：`querySchedulesByDate` 日历端语义未知；`getHotProgramList` 分页/全量由服务端封顶——首版用 getHotProgramList 全量。
2. **厦门闽南**：searchV5 分页/全量语义（gzdjy PageSize≤19 同病）；当前库存薄。
3. **厦门爱乐**：`AddDate`+`Source` 合并为绝对日期；`wtime/wtoken` 是否存在（我未遇，子代理遇过，待多环境观察）。
4. **杭州 HPO**：等待官网乐季页增量（窗口内更多场次）后复评是否升级为推荐 Event Adapter。
5. **四城 owner 决策**：`CITY_TZ`/归一扩展 + 各源是否投产 + Adapter 开发授权。

---

## 六、本轮是否改动业务代码/正式数据

- **未修改**任何 Core、registry、城市规范、正式数据库、`M4_S3_CURRENT`/`current_run`、指针；未提交/推送业务代码。
- HEAD=`559c9ba`，分支=`master`。
- 新增交付（`docs/reports/`）：
  - `HZPH_2_DELIVERY.md`、`HANGZHOU_SOURCE_SURVEY.md`、`XIAN_SOURCE_SURVEY.md`、`CHONGQING_SOURCE_SURVEY.md`、`XIAMEN_SOURCE_SURVEY.md`、`NATIONAL_SOURCE_EXPANSION_SURVEY.md`、`CITY_SOURCE_ROADMAP.md`（本报告）
- 只读证据存 `_hzph2/`（`xian_snpac_hotprograms_20261216.json`、`chongqing_whly_index_20261216.html`、`xiamen_phil_news_20261216.json`、`xiamen_mndxy_searchV5_20261216.txt`、`hpo_plan_season_2026-2027.json` 等）。

---

## 七、结论

本轮完成了 **杭州（HPO 官网 SSR 核验 + 全景）、西安（snpac 票务源升级确认）、重庆（官方源弱 + 审批预警）、厦门（双结构化官方源，全新）** 四城调查，并全部经真实抓取独立核实。**最值得先推进的是西安（snpac，P0/P1）与厦门（厦爱乐+闽南，P1）**，杭州以 ZJSO 投产 + HPO 乐季页 Discovery 跟进，重庆维持观望。

具体接入实现与城市前置（`CITY_TZ`/归一扩展）均由 Owner 决策后启动。
