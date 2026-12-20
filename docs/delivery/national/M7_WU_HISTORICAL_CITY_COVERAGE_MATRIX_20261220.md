# M7 收尾批次 · 工作线 C —— 吴氏策划（Wu Promotion）历史巡演城市覆盖矩阵

- **Date**: 2026-12-20（北京时间）
- **性质**: 只读分析 + 写报告；未改代码/未建 Adapter/未建正式数据/未碰指针/未 git commit
- **任务**: 建立「吴氏历史覆盖城市 ↓ × 各城市当前 Chordins 来源覆盖状态 →」矩阵，评估吴氏作为**全国项目线索层（Discovery / project-lead）**在各城市的增量价值
- **方法**: 复用已入仓 Wu 数据/代码（`wu_promotion.py`、`wu_project_lead.py`、`wu_project_announcement.py`、`kajimoto.py`、`_phase3_wu/evidence/`、`_m7_wu_b2_evidence/`）+ 真实触达吴氏官网（首页 Tour slider、`/en/great-china-tour` 索引、news 文章）核验城市清单
- **核心纪律**: **历史停靠 ≠ 未来场次**。本矩阵仅用于判断吴氏线索层的**线索优先级**，不构成任何未来 Event 证据；凡仓库/官网证据无法坐实的城市「提及」，不当作「覆盖」。

---

## 〇、结论速览

1. **吴氏（national 覆盖）历史真实停靠/提及的中国城市**：上海、北京、广州、深圳、西安、南京、天津、香港、澳门、武汉（线索级），另含台北、高雄（海外/大中华区、非大陆）。**重庆：零提及**。
2. **武汉**：唯一真实信号 = news_1447（Vogler 大提琴巡演）明文点名 "Wuhan" 为停靠城市，但**无 venue/日期/票链、巡演窗 2026-12-03..14 已过** → 线索级、已过期。
3. **重庆**：吴氏全部实时材料（首页 slider + news 索引 + 20 篇 article）+ KAJIMOTO 实时 schedule **零重庆提及**。重庆无任何吴氏线索。
4. **增量价值**：吴氏对**武汉、重庆**增量价值 = **低**（两城均已由第一方保利逐场源 whqt/cqdjy 官覆盖；吴氏本身也无对应未来线索）。对**未覆盖的澳门/台北/高雄**若纳入大中华区视野有参考价值，但不在 Chordins 当前大陆城市接入路线内。
5. **是否需开发**：对武汉/重庆**无需开发**（维持现状）；唯一可推进的非 W/C 代码方向 = news_1445 取消公告 → project-lead REGRESS/CLOSED 通道（Owner 已另列，见既有 `wu_project_announcement.py`，2026-12-19 已实现）。KAJIMOTO 亦无武汉/重庆能力，同样无需开发。

---

## 一、吴氏历史覆盖城市清单（真实证据归集）

> 证据粒度三档：**项目级**（官网 Tour slider 窗口 / news 项目公告，仅给「某全国项目」存在，未必给逐城）· **逐场级**（news 文章给出 city + venue + 日期/时间，为最硬）· **线索级**（仅点名城市停靠，无 venue/日期/票链）。
> 「全国性/多城巡演」= 一艺术家/团跨多城（多条 news）；「单城项目」= 落点集中一到二城；「合作艺术家巡演」= 艺术家跟随团方巡演（含于多城巡演）。

### 1.1 逐场级（news 文章含 city + venue + 日期 —— 最硬证据，2026 年内）

| 艺术家/团 | news_id | 城市（含 venue/日期） | 类型 | 巡演窗 | 证据粒度 |
|---|---|---|---|---|---|
| Kirill Gerstein（钢琴） | 1436 | 天津（天津大剧院 09-18）、西安（西安音乐厅 09-20）、上海（凯迪拉克·上海音乐厅 09-22）、广州（星海音乐厅 09-24）、深圳 09-26 | 全国多城巡演 | 2026-09-16..27 | 逐场级 |
| Khatia Buniatishvili（钢琴） | 1437 | 广州（星海 11-12）、深圳 11-13、上海（东方艺术中心 11-15）、北京（国家大剧院 11-18）、西安 11-20、南京（江苏大剧院 11-22） | 全国多城巡演 | 2026-11-10..23 | 逐场级（已取消 news_1445） |
| Wiener Philharmoniker | 1438 | 上海（东方艺术中心 10-19/20）、北京（国家大剧院 10-22/23） | 单城/双城项目 | 2026-10-18..24 | 逐场级 |
| Fazil Say（钢琴） | 1439 | 广州（星海）、北京（保利剧院）、上海（上交音乐厅）乐团协奏 + 深圳独奏 | 全国多城巡演 | 2026-10-20..31（两条） | 逐场级 |
| Teodor Currentzis / musicAeterna | 1440 | 广州（星海）、上海（上交音乐厅）、北京（北京艺术中心/国家大剧院） | 全国多城巡演 | 2026-10-11..19 | 逐场级 |
| Martha Graham Dance Company | 1442 | 北京（天桥艺术中心 11-13/14/15）、上海（东方艺术中心 11-21/22） | 多城巡演（舞剧） | 2026-11-09..23 | 逐场级 |
| Rudolf Buchbinder + Staatskapelle Berlin | 1443 | 上海（上海大剧院） | 单城项目 | 2026-11 | 逐场级 |
| Staatsoper Unter den Linden | 1444 | 上海（上海大剧院，Der Rosenkavalier） | 单城项目（驻演） | 2026-11-08..12 | 逐场级 |
| Teodor Currentzis / Utopia | 1446 | **Kobe/Matsumoto/Tokyo/Taipei**（亚洲巡演，非大陆多城） | 海外/亚洲巡演 | 2026-11-19..26 | 逐场级（境外） |
| Jan Vogler（大提琴） | 1447 | 上海、南京、**武汉**、广州（星海）、深圳、西安 | 全国多城巡演 | 2026-12-03..14 | **武汉=线索级**（其余逐场） |
| Jan Lisiecki（钢琴） | 1449 | **香港**（URBTIX）、上海、广州（星海）、深圳 | 全国多城巡演 | 2026-12-04..13 | 逐场级 |
| Eifman Ballet of St. Petersburg | 1450 | 北京（国家大剧院 12-03..06）、上海（上海 12-09..18） | 多城巡演（舞剧） | 2026-12-01..19 | 逐场级 |

### 1.2 项目级（官网首页 Tour slider 窗口 / news 项目公告 —— 2026 年度巡演项目存在性）

首页 Tour Dates slider（`http://wupromotion.com`，2026-12-20 实抓，20 窗口）：
- Kirill Gerstein China Tour `2026.9.16-27`；musicAeterna `10.10-20`；Wiener Philharmoniker `10.15-23`；Fazil Say `10.21-31`；Staatskapelle Berlin `11.03-25`；Mariinsky Ballet `11.8-16`；Martha Graham `11.9-23`；Utopia（亚洲）`11.19-26`；Jan Lisiecki `12.4-13`；Eifman Ballet `12.1-19`；Jan Vogler `12.3-14`；The 12 Cellists `7.1-10`；Yuja Wang Recital `5.25-6.5`；Berlin Phil Piano Quartet `5.14-25`；Gewandhausorchester `5.21-6.4`；Buchbinder `4.20-5.1`；Orchestre de Paris `4.12-25`；La Scala Ballet `1.15-27`；Budapest Festival Orchestra `3.27-4.4`；Grand Chinese New Year Concert `2.8-28`。
- 城市分布（据此 slider + 对应 news）：主力 = 上海/北京/广州/深圳；次主力 = 西安/南京/天津；香港（Lisiecki/news_1449）；无武汉/重庆窗口。

### 1.3 历史巡演（news_1433 / news_983 Wiener Philharmoniker 回顾 —— 2017 起历史覆盖，项目级）

Wiener Philharmoniker 吴氏独家巡演回顾（`_phase3_wu/evidence/wu_news_1433.html`，真实验证）：
- **2017–2019**：深圳（深圳音乐厅）、广州（星海音乐厅）、上海（东方艺术中心）、南京（江苏大剧院）、**澳门**（Centro Cultural de Macau）；2018 亦到天津（与天津交响乐团乒乓，含天津提及）。
- **2020–2023**：香港、台北、高雄（2022/2023 大中华区巡演）。
- **2024**：北京、上海、西安、广州（8 场）。
- **2025**：上海、北京。
- 结论（历史、项目级）：吴氏历史长期覆盖 = 上海/北京/广州/深圳/西安/南京/天津 + 港澳台（香港/澳门/台北/高雄）。

### 1.4 吴氏项目线索层当前能力覆盖城市（`wu_project_lead.py`）

- 四城成熟度监测 `_DEFAULT_CITIES = (上海, 广州, 深圳, 北京)`。
- 非重点城市线索 `_EXTRA_STOP_VENUE / _EXTRA_CITY_ZH` 扩展：天津、西安、南京（仅线索 enrichment，Never Event）。
- **武汉/重庆不在任何城市表** → adapter/project-lead 对这两城无解析能力；1447 的 Wuhan 停靠即便处理也会被静默丢弃。

---

## 二、武汉 / 重庆两城证据（重点）

| 城市 | 项目线索 | 逐场 | 证据来源 | 结论 |
|---|---|---|---|---|
| **武汉** | ✅ 唯一线索 = news_1447（Vogler 大提琴中国巡演）明文 "visiting Shanghai, Nanjing, **Wuhan**, Guangzhou, Shenzhen, and Xi'an"（2026-11-19 公告） | ❌ 无武汉 venue/日期/票链（票链仅南京/广州/深圳/西安/上海；`build_events_from_article(1447)` 实测 **0 event**） | `_phase3_wu/evidence/wu_news_1447.html` | **线索级、已过期**（巡演窗 12-03..14 已过）；武汉无未来吴氏线索 |
| **重庆** | ❌ **零**：全 20 篇 article + news 索引（25 页）+ 首页 slider(20 窗口) + `wu_project_lead` 城市表 + KAJIMOTO 实时 schedule 均**零 "chongqing/重庆" 提及** | ❌ | `_phase3_wu/evidence/*.html`、官网全索引、Kajimoto | **重庆：零提及**，无任何吴氏覆盖 |

补充确认（非臆断）：
- 已直接核对实时官网全文（索引 25 页 + 20 篇 article + 首页 slider 20 窗口），以真实页面为准，**不把「无 fixture」当「无该城」**。
- 武汉/重庆两城均已有**第一方保利逐场源**官覆盖：武汉 = `whqt`（琴台大剧院/音乐厅，2026-12-20 正式发布）、重庆 = `cqdjy`（重庆大剧院，2026-12-20 正式发布）。吴氏线索在两地**无当前推荐增量**。

---

## 三、城市覆盖矩阵（吴氏历史覆盖城市 × Chordins 当前来源覆盖状态）

`已覆盖` = 该城已有第一方/权威逐场（或项目）来源进入正式生产或已实现可运行；`未覆盖` = 无第一方逐场源。
（来源状态依据：`chordins_core/sources/registry.py` SourceCapability + `docs/delivery/national/` 各正式发布报告 + 记忆当前生产指针 20261220-020758，27 源。）

| 吴氏历史覆盖城市 | 吴氏证据粒度 | Chordins 当前覆盖（第一方/权威） | 覆盖状态 | 吴氏线索层增量价值 |
|---|---|---|---|---|
| 上海 | 逐场/项目级（最多） | leyou / shoac / ncpa / mh / sso(部分) / anticket | **已覆盖** | 低（仅跨源交叉验证/早期预警） |
| 北京 | 逐场/项目级 | bmh / ncpa / cnso / cpo | **已覆盖** | 低 |
| 广州 | 逐场级 | gso / xinghai / gzdjy | **已覆盖** | 低（吴氏常早于 venue 公告 → 中低预警值） |
| 深圳 | 逐场/项目级 | szyyt / szso / szbo / szdjy | **已覆盖** | 低 |
| 西安 | 逐场级 | snpac（西安票务） | **已覆盖** | 低 |
| 南京 | 逐场级 | njsjy（项目级） | **已覆盖（项目级）** | 中低（njsjy 仅项目级、无逐场；吴氏可补逐场线索） |
| 天津 | 逐场级（Gerstein）/ 历史（Wiener 2018） | tjyy8（天津演艺网，已实现 R1-E） | **已覆盖** | 低 |
| 香港 | 逐场级（Lisiecki/news_1449）/ 历史（Wiener 2022） | hkphil / hkaf / lcsd | **已覆盖** | 低（HK 已有三权威源） |
| 武汉 | 线索级（news_1447，已过期） | **whqt**（保利逐场，2026-12-20 发布） | **已覆盖** | **低**（吴氏仅有已过期线索） |
| 重庆 | **零提及** | **cqdjy**（保利逐场，2026-12-20 发布） | **已覆盖** | **低**（吴氏无覆盖可谈） |
| 澳门 | 历史项目级（Wiener 2019） | 无 | **未覆盖** | 中（大中华区参考；不在大陆接入路线） |
| 台北/高雄 | 历史（Wiener 2022/23）+ 亚洲巡演（Utopia 1446） | 无 | **未覆盖** | 中-低（境外巡演，不在 Chordins 大陆路线） |

---

## 四、结论

1. **吴氏作为全国项目线索层的定位成立**：对上海/北京/广州/深圳等主城，吴氏的价值是**早期预警**（news 公告常早于 venue 自身发布，可在 venue 尚未公布时先给「某艺术家将来某城巡演」的项目线索）。**这是吴氏唯一稳定、真实的增量价值所在——Discovery/project-lead 语义，而非逐场 Event 源**。
2. **武汉/重庆增量价值 = 低，且 Wuhan 无未来线索、Chongqing 零提及**：
   - 武汉唯一吴氏信号（news_1447 点名 Wuhan）已过期且无逐场结构；武汉已有 whqt 第一方逐场源官覆盖。吴氏对武汉无当前推荐增量。
   - 重庆吴氏零提及，且重庆已有 cqdjy 第一方逐场源官覆盖。吴氏对重庆无可谈增量。
   - 因此本批次对武汉/重庆**不做任何开发**，维持既有判定（`M7_WU_COVERAGE_WUHAN_CHONGQING_20261220.md`）。
3. **最值得接吴氏线索的城市**（Discover + ProjectLead 语义）：- **主城（上海/北京/广州/深圳）**：是吴氏项目线索最密集、且吴氏有早于 venue 的预警价值 → 优先把吴氏作为这几城的 **project-lead 补充预警层**（已有 `wu_project_lead.py`，跑起来即得）；
  - **Macau/台北/高雄**：若未来把「大中华区巡演」纳入视野，吴氏是目前唯一能覆盖香港之外港澳台巡演的来源，有参考价值，但**不在当前大陆城市接入路线**，仅观察；
  - **武汉/重庆**：不接（无价值）。
4. **是否需进一步开发**：
   - 对**武汉/重庆**：**否**（无需开发，维持现状）。
   - 对**吴氏主城预警**：`wu_project_lead.py`（2026-12 已实现）已能支持，**无新代码需求**；仅需将 project-lead 运行纳入常规调度即可获得价值。
   - **可选（与 W/C 无关，已独立实现）**：news_1445（Khatia 2026 取消公告）→ project-lead **REGRESS/CLOSED** 通道——`wu_project_announcement.py` 于 2026-12-19 已实现（mark_closed / regress_city / record_postponement），无需额外开发。
   - **KAJIMOTO**：`CHINA_CITY_SET={上海,北京,香港}`，**无武汉/重庆能力**，与 W/C 无关，无需开发。

5. **明确约束**：**历史停靠 ≠ 未来场次**。本矩阵（尤其 §一.3 的 2017–2025 历史覆盖）仅用于**线索优先级排序**——它证明「吴氏历史上会去哪些城市办巡演」，从而在吴氏 news/首页出现新窗口时，可按此矩阵优先给「吴氏历史上覆盖过、但 Chordins 无逐场源的城市」做预警。**任何历史覆盖都不构成未来某场 Event 的证据**；未来场次只能由吴氏 news 逐场级正文 + venue 票链或第一方 venue 源坐实。

---

## 五、证据来源与合规

- **仓库代码/数据**（只读）：`chordins_core/sources/wu_promotion.py`、`wu_project_lead.py`、`wu_project_announcement.py`、`kajimoto.py`、`registry.py`；`_phase3_wu/evidence/`（20 篇 news + 索引 + 首页）、`_m7_wu_b2_evidence/`。
- **实时官网**（2026-12-20 触达）：`http://wupromotion.com` 首页 Tour slider（20 窗口）、`/en/great-china-tour` 索引、news 文章（1433/1436–1450）。
- **正式发布基础**（来源覆盖状态）：记忆当前生产指针 `20261220-020758-110836`（27 源）；`M7_SOURCE_CONSTRUCTION_TOTAL_DELIVERY_20261220.md`；`M7_WU_COVERAGE_WUHAN_CHONGQING_20261220.md`。
- **合规**：只读 + 写本报告；未改任何 .py、未建正式数据、未碰指针、未 git commit。新增未跟踪 `_m7_wu_cov/`（实时抓取暂存，可删）。
