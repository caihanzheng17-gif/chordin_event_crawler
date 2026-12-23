# M7 深圳来源增量审查 — 保利票务(Poly) 与 龙岗(Longgang)

日期：2026-12-02（只读；不含 Task 之外的任何来源重建）
方法：只读 + 低频受控网络取证（官方页/正式票务 ASMX / SPA 壳）；未改动任何代码/测试/fixtures/Runtime/Frozen Core/推荐规则/classifier/identity/dedup/current_run.json/CITY_TZ；未发布交付；临时取证文件（_lg_home.htm）已删除。
本文档为唯一新增物。参考今日 = 2026-12-02。

---

## 0. 结论摘要 (Executive Summary)

1. **Task A 保利：SZBO 无增量缺口；南山保利 = DEFER（不可低成本采集）。**
   - 深圳滨海艺术中心 `szbo`（szbo.com.cn）**已完全覆盖**其可发布的古典视界（2026-12-25/26/31、2027-01-01/02/03 全部 `音乐会` 场次，今天实时枚举 == current_run 内容，逐场票价已 LO 证）。其发布视界止于 ~2027-01-03（2027-02/03 空/仅 1 条非音乐会）。
   - **澄清**：szbo 运营方为「深圳华侨城中演滨海演艺中心管理有限公司」（中国对外文化/华侨城），**并非保利票务体系**。Task 备忘录将 szbo 归为「深圳保利剧院体系」是名称误并入。
   - 真正的保利 venue = **深圳保利剧院（南山）`polytheatresz.polyt.cn`**，与滨海是**两个不同场馆**。实时取证：Vue SPA（`thpc-web`）+ **阿里云 captcha + 腾讯 TJCaptcha + OAuth**（`/oauth2/*`、`aliyunCaptchaType`），无匿名节目列表 API。→ **DEFER**（与 V1 侦察一致，低可行性，不值得为单 venue 少量古典逆 SPA+captcha）。
   - **结论：Task A 不产生新 Adapter**。保利侧唯一古典缺口（南山保利）技术上不可低成本打通。

2. **Task B 龙岗：无稳定官方可爬源 = DEFER；可触达的龙岗古典已被覆盖。**
   - **龙岗国际艺术中心**：已被 **szso（深圳交响乐团）** venue token `龙岗国际艺术中心·歌剧厅` + **Verbier 国际音乐节**（2027-02 深圳站含龙岗，见 M7_VERBIER）覆盖。
   - **龙岗文化中心（龙岗音乐厅/龙岗大剧院）与深圳·红立方**：无独立官方售票站（历史侦察 + 本次实时探测：官方形态域名超时 / 502；龙岗政府在线 lg.gov.cn 为综合门户、首页无演出列表栏目）。事件走 大麦/大河 聚合（pipeine 侧大麦/猫眼已阻断）。
   - **龙岗大剧院（红立方）**：无官方售票入口，不构成可稳定采集源。
   - **结论：龙岗独立来源 = DEFER**（无低成本官方入口）；不为凑数开发。

3. **Task C 交叉覆盖**：SZBO 与 szyyt/szso 无同场重叠（滨海 vs 音乐厅 不同场馆）；szso 覆盖 滨海多功能厅 一体（跨源同馆不同场）。**万象天地剧场 / 光明之声** 未来古典场次以 `event_date=None` 浮出（date 解析失败）→ **当前不可投递**，是真实缺口（不属于 Poly/龙岗，但影响深圳整体可量化覆盖）。

4. **真实量化覆盖缺口 + 下一步最值得开发**：
   - 深圳现投递高度集中于 **深圳音乐厅(szyyt/szso) + 深圳滨海(szbo)**；窗口内(local_today 2026-11-27) INCLUDED 10 场（音乐厅为主 + 滨海 1 场）。
   - **szdjy（深圳大剧院）adapter + fixtures 已存在但无 run_szdjy.py / 未入 current_run** —— 这是深圳**单一最大未兑现古典源**（驻场爱乐乐团 + 票价 + 购票），最值得下一轮开发（非 Poly/龙岗任务范围，但为下一最值得）。

---

## 1. Task A — 保利票务增量验证

### 1.1 现状确认（读 szbo.py + run_szbo.py + fixtures/szbo）
- `sources/szbo.py`：SOURCE_NAME=szbo，BASE_URL=`http://www.szbo.com.cn`（**纯 HTTP**，HTTPS 证书为 `*.epiao.cn` 主机名不匹配），SERVICE_URL=`/MService.asmx`，ORGID=112 / SITEID=57，CANONICAL_VENUE=**深圳滨海艺术中心**，CITY=深圳，`_MONTH_HORIZON=10`。
- Discovery=`GetCalendarTicket`（月历全量，含类别），古典边界=venue 自身 `音乐会` 类别；一场次一 Event（`GetStrPriceInfoByTicketId` 拆场次）；票价+状态=`GetPricesByPriceInfoId`（有 `issale=="1"` 且带真实面值 → ON_SALE）。
- `scripts/run_szbo.py`：M3-S3-S1 三态 Runtime（Route-A discovery=UNKNOWN），audit_log + sqlite rebuild，Route-X 细节包装。
- fixtures/szbo：2026-10-14 捕获的 cal_2026-10..2027-02 + 逐场 sessions/prices/detail（证明 Oct14 即已达 8 场音乐会，含 4 CLASSICAL / 4 NEEDS_CHECK）。
- **今日实时枚举（2026-12-02）**，`GetCalendarTicket` 2026-11（0，因已过）、2026-12（22 条票，`音乐会`=6：12-25/26 租场新年 + 12-31 跨年电影主题）、2027-01（4 条，`音乐会`=3：01-01/02/03）、2027-02（1 条非音乐会）、2027-03（0）→ **发布视界止于 2027-01-03**。

### 1.2 结论：SZBO 古典视界已 100% 覆盖，无增量
- 今日实时 `音乐会` 场次 == current_run `szbo-6a33...ndjson` 里的场次（12-25/26/31、01-01/02/03），逐场一致。event 数据已由本审查二次 LO 验证：
  - 2027-01-03 香港管弦乐团新年音乐会（ticket 24420），session 956019 = `2027年1月3日（周日）14:30`，票价 policy 680/480/280/180（原价票 187733）→ 与 NDJSON ON_SALE 一致。
- **无「新增场馆 / 新增主办方 / 新增场次」可补**；szbo 的古典即这些视界内取消场次，全部已入链。

### 1.3 南山保利剧院（真正的保利 venue）
- 目标 `polytheatresz.polyt.cn`（深圳保利剧院·南山，与滨海不同馆）。实时取证（2026-12-02）：
  - HTTP/HTTPS 均 200，但响应为 **Vue SPA 壳**（`<div id="app">` + `res.polyt.cn/thpc-web/js/app.e0613ec1.js` + chunk-vendors）。
  - 头部注入 **阿里云 AliyunCaptcha + 腾讯云 TJCaptcha**；OAuth 登录链路（`/oauth2/performence-token`、`/cms/...`、`aliyunCaptchaType`）→ 无匿名节目列表端点。
- 定性：**SPA + 双 captcha + OAuth**，与 SHENZHEN_V1_SOURCE_RECON 的「SPA 需 JS 拆包」一致；对单 venue 少量古典不划算。
- **判定：DEFER。**

### 1.4 Task A 判定表
| 候选 | 类型 | 现状 | 判定 | 证据 |
|---|---|---|---|---|
| 深圳滨海艺术中心 szbo | Venue｜Ticket | 已在链（szbo.py+run_szbo.py+current_run） | **KEEP**（无需改动） | 实时枚举==run 内容；01-03 HK Phil LO 证 ON_SALE 680/480/280/180 |
| 深圳保利剧院（南山）polytheatresz.polyt.cn | Venue｜Ticket | 未接入 | **DEFER** | SPA+captcha+OAuth，无匿名 API；V1 侦察同结论 |
| 保利系其他深圳厅 | — | — | **DROP**（无） | 深圳无可信第二保利厅 |

---

## 2. Task B — 龙岗来源验证

### 2.1 龙岗可触达古典的覆盖现状
- **龙岗国际艺术中心**：`szso.py` `_VENUE_TOKENS` 含 `龙岗国际艺术中心`（原样保留，不强制归 音乐厅），测试 `test_szso_adapter.py` 断言 `龙岗国际艺术中心·歌剧厅`。即深圳交响乐团在 龙岗国际艺术中心 演出时由 szso 源捕获。**已在覆盖内。**
- **Verbier**：M7_VERBIER_RUNTIME_M4_INTEGRATION 记录 Verbier 2027-02-09~18 深圳站（龙岗国际艺术中心 属该音乐节 venue 之一），已作为独立源接入。**已在覆盖内（英文节目→恒 NEEDS_CHECK，产品级不推荐，但属覆盖）。**
- **龙岗文化中心（龙岗音乐厅/龙岗大剧院）**：历史侦察（GZ_SZ_PROMOTER_NEW_VENUE_RECON §1.3）= `无独立官方售票站`，事件经 龙岗政府在线/大麦/大河 聚合。**本次实时复核**：官方形态域名 `lgwhzx.com`/`szldwhzx`/`szlgwc.com` 均超时，`lghonglifang.com`/`honglifang.net.cn` 502，`lgiac.com` 超时；龙岗政府在线 `www.lg.gov.cn` HTTP 200 但为**政务综合门户**、首页无演出列表栏目（已取首页 62KB 复核）。
- **深圳·红立方（龙岗大剧院/少年宫）**：同无官方售票入口。

### 2.2 Task B 判定
| 候选 | 类型 | 现状 | 判定 | 证据 |
|---|---|---|---|---|
| 龙岗国际艺术中心 | Venue | szso+Verbier 覆盖 | **KEEP**（已覆盖） | szso.py venue token + 测试 + M7_VERBIER |
| 龙岗文化中心（龙岗音乐厅/大剧院） | Venue | 无官方售票 | **DEFER** | 无独立官方售票站（recon+实时探测）；聚合依赖（大麦/猫眼阻断） |
| 深圳·红立方（龙岗大剧院） | Venue | 无官方售票 | **DEFER** | 无稳定官方入口（502/超时） |
| 龙岗区政府在线 lg.gov.cn | Gov | 综合门户，无演出栏目 | **DROP**（非演出列表源） | 首页复核无演出列表 |

- **不为凑数纳入低价值源**：龙岗独立来源唯一可及样本=聚合/台账，无结构化票价/状态 → 即便实现也是恒 NEEDS_CHECK、无 ticketing，价值不达门槛。

---

## 3. Task C — 交叉覆盖与增量判断

### 3.1 跨来源身份/场馆
- **szbo（滨海）与 szyyt（音乐厅）/ szso（音乐厅）无同场重叠**：深圳滨海艺术中心 ≠ 深圳音乐厅，两 venue 不同，`make_event_id`（city/date/time/venue/name）天然区分，无同场 F-id 碰撞。cross_source_fid_groups=7（与基线一致）。
- **szso × szbo 同馆**：szso 捕获 `深圳滨海艺术中心多功能厅`「未来音乐家」此刻·探戈与爱（11-22 15:00），szbo 同步有该场（ON_SALE）→ **跨源同馆但两 adapter 各自出 event（未自动 merge）；本审查只读，不改 dedup**。
- **场馆/日期解析问题**：szso 的 `万象天地剧场`（《夏夜絮语》《爵妙之乐》《山海湾》交响乐）与 `光明之声`「东方旭日」在 current_run 中均 `event_date=None` → **date 解析缺失，无法投递窗口**（NEEDS_CHECK 恒不出候选）。这是真实缺口，但属 szso 解析边界、非 Poly/龙岗任务（登记，不开发）。

### 3.2 真实量化覆盖缺口（深圳，current_run）
| 维度 | 值 |
|---|---|
| current_run 深圳源 | szbo(滨海) + szso + szyyt×2；**无 szdjy（深圳大剧院）/无 szyht** |
| 深圳推荐 CSV 行 | 32 行全 CLASSICAL；recommendation_status：INCLUDED 10 / OUTSIDE_WINDOW 22 |
| 窗口内常见场馆 | **深圳音乐厅**（szyyt/szso 主）+ **深圳滨海艺术中心**（szbo） |
| szbo 窗口内 INCLUDED | 1 场（无声之声 11-29 ON_SALE）；纽年音乐会随 today→12-02 移入窗口 |
| 未投递 | szso 万象天地/光明 date=None；龙岗国际艺术中心 仅经 szso（无独立售票） |
| szdjy | adapter+fixtures 存在但**无 run_szdjy.py / 未入 current_run** |

- **深圳古典最大真实增量缺口 = 深圳大剧院（szdjy）**：驻场爱乐乐团、有票价+购票（V1.5_B5_S1 报告），adapter 已实现仅缺 Runtime 接线 → 下一轮最值得开发。
- Poly（南山）与 龙岗非国际艺术中心场馆 = 结构性不可及/低价值 → 不开发。

---

## 4. 建议判定汇总（KEEP / IMPLEMENT / DEFER / DROP）

| # | 候选 | 判定 | 证据 |
|---|---|---|---|
| 1 | 深圳滨海 szbo（保利相关，实为华侨城中演滨海） | **KEEP**（已入链，无改动） | 当前古典视界 100% 覆盖；实时枚举==run 内容 |
| 2 | 深圳保利剧院（南山）polytheatresz.polyt.cn | **DEFER** | SPA+captcha+OAuth，无匿名 API；低可行性 |
| 3 | 龙岗国际艺术中心 | **KEEP**（已覆盖） | szso venue token + Verbier |
| 4 | 龙岗文化中心（龙岗音乐厅/大剧院） | **DEFER** | 无官方售票站；聚合依赖（大麦/猫眼阻断） |
| 5 | 深圳·红立方（龙岗大剧院） | **DEFER** | 无稳定官方入口（502/超时） |
| 6 | 龙岗政府在线 lg.gov.cn | **DROP**（非演出列表源） | 综合门户，无演出栏目 |

**不建议新增任何 Adapter**（Task A/B 范围内）。szbo 与 龙岗国际艺术中心 已在链；南山保利与 龙岗音乐厅/红立方 无低成本官方入口。

---

## 5. 若建议开发的最小范围（无 → 仅记录未来候选）

本审查在 Task A/B 范围内**不产生开发建议**。若未来决策仍想打通南山保利，最小开发范围（仅供记录，不启动）：
- 反向 `polytheatresz.polyt.cn` app.js 定位匿名节目列表 XHR（目前证据指向 `/oauth2/*` + captcha，需账号/人机验证）；若存在公开 `节目单/查询` 端点且无 captcha 才值得。
- 若龙岗政府在线出现结构化「文化活动台账」栏目（当前没有），可作为 ledger 级安全网（参照北京旅游网 weekly-ledger 模式），但需先证存在结构化页面。

---

## 6. 需要 owner/我决定的事项

1. **南山保利是否立项**：基于「SPA+双 captcha+OAuth、无匿名 API」，我建议 **DEFER**。若产品侧对 南山保利古典 有高优先级，需在正常网络 + 账号环境评估；当前只读环境不推荐继续。

2. **szbo 运营主体澄清**：Task 备忘录称 szbo 为「深圳保利剧院体系」，实为 华侨城中演滨海演艺中心（中国对外文化/华侨城）。是否需要在 SOURCE_TRUST_MATRIX / 文档校正该口径？（只读，未改任何文件）

3. **szso 万象天地/光明 date=None → 不可投递**：属 szso 解析边界，是否单独立项修复（本 Task 只读登记，未改）？

4. **下一轮深圳最值得开发 = szdjy（深圳大剧院）Runtime 接线**：adapter+fixtures 已存在、无 run_szdjy.py、未入 current_run；这是深圳单一最大未兑现古典源（驻场爱乐 + 票价 + 购票）。是否授权下一轮实施？（属 szdjy 任务，非本 Task，仅记录建议）

5. **龙岗**：维持 DEFER，不立项新源；可触达龙岗古典已由 szso + Verbier 覆盖。

---

## FILES/证据
- 代码：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler\sources\szbo.py`、`scripts\run_szbo.py`、`sources\szso.py`、`sources\szdjy.py`（存在）、`fixtures\szbo\`、`fixtures\szdjy\`
- 运行：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\M4_S3_RUNS\20261201-201121-900717\inputs\szbo-6a33...ndjson`、`szso-d8e5...ndjson`、`szyyt-*.ndjson`、`m4_s3_recommendations.csv`
- 历史报告：`SHENZHEN_V1_SOURCE_RECON.md`、`GZ_SZ_PROMOTER_NEW_VENUE_RECON.md`、`V1.5_B5_S2_SZBO_IMPLEMENTATION_REPORT.md`、`M3_S3_S1_SZBO_RUNTIME_IMPLEMENTATION_REPORT.md`、`V14_B3_S1_SZYHT_IMPLEMENTATION_REPORT.md`、`M7_VERBIER_RUNTIME_M4_INTEGRATION.md`

（本审查未改动任何代码/测试/fixtures/Runtime/Frozen Core/推荐规则/classifier/identity/dedup/current_run.json/CITY_TZ；唯一新增物为本文档。临时取证 `_lg_home.htm` 已删除。）
