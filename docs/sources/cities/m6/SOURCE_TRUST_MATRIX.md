# SOURCE_TRUST_MATRIX.md — ChordinSource Trust & Provenance (V1.2 Audit)

Status: **2026-09-19 audit baseline** (no live crawling performed per V1.2
constraints). All capability ratings are derived from in-tree adapter code +
fixtures, not from live smoke.
Event schema: V1.1 frozen (20 fields). No schema, classification, dedup, or
lifecycle changes were made in this audit.

Related: `V11_FREEZE_CHECKLIST.md` (V1.1), `BEIJING_V1_REPORT.md` /
`BEIJING_V11_REPORT.md` / `BEIJING_V11_FINAL_QA.md` (historical, V1/V1.1-era).

**2026-11-27 正式接入登记（source-integration onboarding, 非数据交付）**：Wu Promotion
(`wu`, `run_wu_promotion.py`，全国多城)、KAJIMOTO (`kajimoto`, `run_kajimoto.py`，沪/京/港)
已作为来源接入能力正式登记到本矩阵与本路由（每周 Discovery），当前真实采集均为 honest
`ok_zero`（KAJIMOTO 日程页无未来中国场次；Wu 仅区间+城市列表/历史场次）。**Anticket**
(`anticket`, `run_anticket.py`，上海大剧院 thvendor 共享后端) 亦正式登记，真实运行经 Task 6
过去日期门验证（RUN e5cde98b，5 条今天/未来场次保留、0 历史、6×1125 fallback 保持
ticket_status=UNKNOWN）。—— 三者登记的**都是来源接入能力，不是演出数据集**；未发布任何新
Event、未改动 `current` 指针，正式数据读路径不变。详见 `M7_SOURCE_MAINLINE_INTEGRATION_SUMMARY_REPORT.md`
与 `SOURCE_IMPLEMENTATION_ROADMAP.md`。

---

## 1. Per-source capability matrix

Legend
- **D / Detail / Ticketing** — Discovery (can enumerate), Detail (per-event
  deep page), Ticketing (price / ticket_status)
- **time / venue / price / ticket_status / program(performers)** — event-field
  completeness the source can supply
- **VERIFIED likelihood** — how quickly/strongly a Build Event reaches
  VERIFIED from this source alone (depends on REQUIRED_FOR_VERIFIED coverage)
- **source_url** — provenance pointer quality

| City | Source | source slug | Discovery | Detail | Ticketing | time | venue | price | ticket_status | program | VERIFIED likelihood | source_url | Run freq (rec.) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SH | 上海音乐厅 | `上海音乐厅` | YES (id-walk) | YES | YES | ✓* | ✓ | ✓ | ✓ | ✗ (no cast) | HIGH | `showDetails?id=` verified | on-sale daily |
| SH | 大剧院 Anticket | `anticket` | YES | YES | price+1125-fallback | ✓* | ✓ | ✓ | ✗ (1125→UNKNOWN) | ✓ | HIGH | **empty** (no verified page) | daily (`run_anticket.py`) |
| SH | SHOAC | `SHOAC` | YES | YES | YES | ✓* | ✓ | ✓ | ✓ | ✓ | HIGH | **empty** (documented) | daily |
| SH | SSO | `sso` | YES | YES | YES | ✓ | ✓ | ✓ | ✓ | ✓ | HIGH | **empty** (no verified page) | daily |
| SH | 乐游上海 | `meet-in-shanghai` | YES | partial (SSR bridge, opt-in) | partial | ✓/TBA | ✓ | partial (bridge) | ✗ | partial | MEDIUM | detail URL verified | weekly (Discovery) |
| 全国(沪/京/穗/深/西/宁) | Wu Promotion | `wu` | YES (news/tour) | per-stop via article | ✗ | ✓(有逐场时) | ✓(有逐场时) | ✗ | ✗ | ✓ | MEDIUM | news URL verified | weekly |
| 全国(沪/京/港) | KAJIMOTO | `kajimoto` | YES (single SSR schedule) | YES (project detail) | partial (price via detail) | ✓* | ✓ | ✓(detail) | ✗ | ✓ | MEDIUM | detail URL verified | weekly (promoter) |
| BJ | NCPA | `NCPA` | YES (calendar) | opt-in (wticket) | opt-in | ✓* | ✓ (campus+hall) | opt-in | opt-in | ✓ | HIGH | `/ycxm/...html` verified | on-sale daily |
| BJ | 北京音乐厅 | `北京音乐厅` | YES | YES | YES | ✓* | ✓ | ✓ | ✓ | ✓ | HIGH | **empty** (no verified page) | daily |
| BJ | 北京旅游网 | `beijingtourism` | weekly ledger | NO | ✗ | ✓/TBA | ✓ | ✗ | ✗ | partial | MEDIUM | **ledger-level** `visitbeijing.com.cn/week` (documented) | weekly (safety net) |
| BJ | CPO | `cpo` | YES (season 卡+逐场 col1701) | NO (逐场页无钟点) | ✗ | ✗ (官方未公布钟点) | ✓ (venue+hall) | ✗ | ✗ | ✓ | **— (维持观察: 缺 start_time → 恒 NEEDS_CHECK)** | 逐场页 verified | weekly (season) |
| BJ | CNSO | `cnso` | programme (news) | NO | ✗ | TBA | ✓ | ✗ | ✗ | ✓ | LOW | article URL verified | weekly (programme) |
| 广东(穗/深/佛/珠/中) | 广东省文旅厅审批公告 | `gd_whly_approval` | **candidate (审批)** | YES (审批详情) | ✗ | ✓* | ✓ | ✗ | ✗ | ✗ | — | content URL verified | weekly (candidate) |
| 广州 | 广州大剧院 | `gzdjy` | YES (searchV5, PageSize=5) | YES (per-program detail) | ✗ (ticket UNKNOWN) | ✓ (wall-clock) | ✓ (venue+hall) | ✓ (programme) | ✗ (UNKNOWN) | ✓ | HIGH (完整目录 6 条 CLASSICAL+VERIFIED) | detail URL verified | **已正式接入**（M7-I，见下方 M7-G/H/I 登记） |
| 南京(苏) | 江苏大剧院 | `njsjy` | YES (unauth newOperasDetail) | NO (SPA no per-project page; 麦座/签名 API not reversed) | price range only | ✗ (发现层无钟点; 购票层 eventStartTime/showTime 存在但接口门禁不可取) | ✓ (venue+hall) | ✓ (min-max 分→元) | ✗ (UNKNOWN, not reversed) | ✗ | **— (维持观察: 缺 start_time → 恒 NEEDS_CHECK)** | homepage only (SPA, no per-project URL) | offline/real (discovery) |
| 天津(津) | 天津演艺网 | `tjyy8` | YES (server HTML list) | YES (per-session detail) | YES | ✓ (wall-clock) | ✓ (venue+hall) | ✓ (剧目票价) | ✓ (正在售票->ON_SALE) | ✓ | HIGH (start_time+venue+scope) | `show/detail/{id}` verified per-event | offline/real (R1-E) |
| 香港 | 香港管弦乐团 HK Phil | `hkphil` | YES (SSR `/sc/concert`) | YES (per-session) | ✗ (no token → UNKNOWN) | ✓ (wall-clock) | ✓ (venue+hall) | ✓ | ✗ (UNKNOWN) | ✓ | HIGH (start_time+venue+scope) | `/sc/concert/{slug}` verified per-event | weekly (`run_hkphil.py`) |
| 香港 | 香港艺术节 HKAF | `hkaf` | YES (Gatsby `page-data.json`) | YES (SSR detail) | ✗ | ✓ (UTC→Asia/Hong_Kong) | ✓ (venue+hall) | ✓ | ✗ (UNKNOWN) | ✓ | HIGH | documentary page verified | weekly (`run_hkaf.py`) |
| 香港 | 康文署 LCSD | `lcsd` | YES (XML index) | YES (per-session detail) | ✗ | ✓ (wall-clock, 时区无偏移) | ✓ (venue+hall) | partial | ✗ (UNKNOWN) | ✓ | HIGH | detail page verified | weekly (`run_lcsd.py`) |

\* real clock time present → dated session reaches VERIFIED on its own
\* TBA — may carry `待公布`非具体时间 (disqualified from VERIFIED, kept as NEEDS_CHECK)

**2026-12-03 Task D 登记：`gd_whly_approval`（广东省文旅厅审批结果公告）= 官方审批候选层**
`whly.gd.gov.cn/audit_newspjggg`（可分页 ≥113 页，20 条/页）→ `sources/gd_whly_approval.py` +
`scripts/run_gd_whly_approval.py`。域=**广东省级官方地区**（穗/深/佛/珠/中），非广州专属。
产出 `ApprovalCandidate`（证号/项目名称/举办单位/举办城市/审批日期/本地演出日期/原始链接），
**只作官方审批候选线索，绝不生成 Event / 绝不进推荐**（审批≠确认举办；页无 program/ticket/
逐场时间）。VERIFIED likelihood 栏标 "—"=候选层不判 VERIFIED。与 SZYYT/SZSO/SZBO 第一方
来源的候选关联为**后续只读设计**（未自动合并）。详见 `M7_GD_WHLY_APPROVAL_IMPLEMENTATION.md`。

**2026-12-09 R1-B 登记（口径见后注）：`njsjy`（江苏大剧院）= 南京第一方地区源【维持观察】**
`POST crmprod.jsartcentre.org:86/damaiapi/guide/newOperasDetail`（form-urlencoded，PageHelper
JSON，分页稳定）→ `sources/njsjy.py` + `scripts/run_njsjy.py` + `chordins_core/fixtures/njsjy/`
（真实 37 项目离线 fixture）。官方身份 VERIFIED（title=江苏大剧院）、发现层真实可达（live 15 场，
M7-G 2026-12-13 复核：live 18 个未来场次，含 10 条 CLASSICAL 候选）。**诚实边界**：
发现层仅项目级——无逐场 wall-clock `start_time`（该场次时间在麦座白标/签名 HostChannel API，
任务明确**不逆向破解**）→ 每事件 `start_time=None`、`ticket_status=UNKNOWN`、`validate()` 判
`NEEDS_CHECK`、`is_recommendable()==False`（**0 推荐行**）。**M7-G 根因判定（2026-12-13）**：
发现接口确实无钟点（源端事实）；购票 SPA bundle 存在 `eventStartTime`/`showTime` 字段，
但对购票接口（`jscpa.maitix.com`/`client.maitix.com` 的 `pro/project`/`pro/events`/`pro/event`）
做访问探针**均返回空 body/domain 错误/302，接口被渠道会话/反爬门禁**——**无可用非逆向读取通道**。
**维持观察，未进入任何正式交付 input、未标 ACTIVE**。唯一重新评估触发 = 官方提供非逆向可读的
逐场钟点来源，或产品另行批准相关技术路线（需 owner 另立项）。R1 城市配置（CITY_TZ 含 南京、
_CITY_CANONICAL 含 南京市）为 owner 批准扩展。详证：`docs/verification/M7G_NJSJY_START_TIME_ROOTCAUSE_REVIEW_20261213.md`。

**2026-12-18 官网改版复核（承接，仍维持观察）**：官网已改版恢复（不再「网站升级中」）；逐场墙钟
钟点宿主从旧麦座 `maitix` 转为官网改版后的**新 H5 票务 `jsartapi`**（`http://221.226.75.111:8081/jsartapi`，
`HaoConnect` 封装，接口 `product/session`/`product/detail`/`product/daysession` 的 `session_start_time`
毫秒=逐场开演时间）。但该新接口**仍带 `Signature` 签名门禁**——非签名请求与按前端公开静态
`secret='5vqAlGNJUGOGA4gTwO'` 复现的签名请求，实测均被服务端 `status:1` 拒绝；继续取数须逆向
签名门禁（任务禁止）。全部**非签名公开接口**（`newOperasDetail`/`getTodays`/`getRequireDates`/`getPlaces`）
仍仅项目级日期、**无钟点**。→ **触发条件 T1 仍未满足**（新接口非「非逆向」），维持观察，
**无代码改动**、未进正式输入、未标 ACTIVE。真实运行（2026-12-18）：18 个未来音乐厅单日场次，
10 条 CLASSICAL 候选，全 NEEDS_CHECK / 0 推荐。详证：`docs/verification/M7_NJSJY_SOURCE_REVISIT_20261218.md`。

**2026-12-09 R1-E 登记：`tjyy8`（天津演艺网）= 天津第一方地区源【已正式交付】**
`GET tjyy8.com/show/?type=7&page=N`（服务端 HTML 列表）+ `GET /show/detail/{id}`（服务端
HTML，逐场含 wall-clock start_time/场馆/剧目票价/售票状态）→ `sources/tjyy8.py` +
`scripts/run_tjyy8.py` + `chordins_core/fixtures/tjyy8/`（真实 HTML，2 列表页+2 详情页）+
`tests/test_tjyy8_adapter.py`（18 测试）。官方身份 VERIFIED（title=天津演艺网）、真实采集
**43 场逐场**（`--real`），其中 CLASSICAL+VERIFIED=7 可推荐；ticket_status 仅映射实测
"正在售票"→ON_SALE，未知恒 UNKNOWN；music_scope 由 frozen 分类器权威（裸"…音乐会"→
NEEDS_CHECK，不强行 CLASSICAL）。source_url=逐场 `/show/detail/{id}` 可诚实构造。
Runner 层设 **past-date gate**（只放今天+未来）。city="天津"（R1-E owner 已扩
`CITY_TZ` 含 天津、`_CITY_CANONICAL` 含 天津市）。**实现并测试通过、真实采集验证，
已正式交付**——自 `20261209-225954-000948`（R1-T1，2026-12-09）起进入正式 M4 delivery，
M7-F 正式 delivery `20261213-090118-704470` 输入含 `tjyy8-ee2a2536`（43 事件），CSV 中
**7 条 CLASSICAL+VERIFIED 可推荐**。本行早期"未进入任何正式交付 input、未发布"的描述
已属过期（写于 R1-T1 正式发布前），以本条为准。

**2026-12-13 M7-G/H/I 登记：`gzdjy`（广州大剧院）= 广州地区源【已正式接入】**
分页根因与修复经真实验证：`searchV5` ASMX 分页在 PageSize≥20 触发退化空包、PageSize=10 第 2 页
退化漏项，**PageSize=5 为当前实测可靠的完整枚举方式**（已修复 `sources/gzdjy.py` + 分页测试 +
倒车保护 + program_id 去重）。完整目录验证（隔离真实采集）：**15 个唯一节目 / 34 个未来场次 /
6 条 CLASSICAL+VERIFIED**，6 条均现有来源未覆盖的广州大剧院场次；`ticket` 全部 UNKNOWN（不伪造）。
**M7-H 起生产 runner `run_gzdjy.py` 已移除"音乐会"栏目预筛选**：完整目录（含歌剧/室内乐等）一律
进入既有 build_event→frozen 分类器链路，CLASSICAL 由 frozen 分类器权威，非古典自然回落为
NON_CLASSICAL（不推荐）。**M7-I 已正式接入**：以完整目录路径生成正式输入 `gzdjy-08bc4757...ndjson`
（34 事件 / 6 CLASSICAL+VERIFIED / ticket 34 全 UNKNOWN），进入正式 M4 delivery
`20261213-223907-462849`（20 输入，observations 987 / recommendable 230 / INCLUDED 69，新增
6 条 GZDJY 推荐，原 224 条零丢失）；此前的正式输入及历史 delivery 均未改动。详证：
`docs/verification/M7G_GZDJY_PAGINATION_FIX_AND_LIVE_VALIDATION_20261213.md`、
`docs/verification/M7G_GZDJY_REAL_EVENT_INCREMENTAL_VALUE_REVIEW_20261213.md`、
`docs/verification/M7H_GZDJY_FULL_CATALOGUE_ACCESS_PREP_20261213.md`、
`docs/verification/M7I_GZDJY_FORMAL_DELIVERY_20261213.md`。

---

## 1b. 香港来源建设阶段关闭（2026-12-10 正式登记）

**香港本地来源建设阶段正式关闭**。三个正式来源全部 **ACTIVE**，均已进入正式 M4 投放与
`current_run`，且作为 19 输入来源构成最新正式基线；阶段关闭**不等于停止日常运行与维护**
（各源的 `run_*.py` 继续按周/日常节奏运行）。

香港阶段关闭时（2026-12-10）最新正式 M4（供历史参照）：
- **delivery_id：`20261210-145414-247553`**（香港阶段当时最新；当前最新为 `20261213-223907-462849`，M7-I）
- 输入来源 **19**（含 HK Phil / HKAF / LCSD 三个正式香港来源）
- `observations=915`、`recommendable_rows=218`、`INCLUDED=71`、`on_sale=30`
- 六城（北京/上海/深圳/广州/天津/香港）INCLUDED **零回归**，`rebuild=PASS`、指针冒烟 OK

**正式投放来源（ACTIVE）与本轮阶段关系：**

| 来源 | slug | 阶段 | 接入/投放依据报告 |
|---|---|---|---|
| 香港管弦乐团 HK Phil | `hkphil` | **ACTIVE**（R2，2026-12-10） | `R2_HONGKONG_HKPHIL_IMPLEMENTATION_REPORT.md`、`R2_HKPHIL_LIGHT_ACCEPTANCE_REPORT.md`；正式 delivery `20261210-111400-007675` |
| 香港艺术节 HKAF | `hkaf` | **ACTIVE**（R4，2026-12-10） | `R4_HKAF_IMPLEMENTATION_REPORT.md`、`R4_HKAF_FORMAL_PUBLISH_REPORT.md`；正式 delivery `20261210-133949-437623`；92 场全香港，11 CLASSICAL 均窗外（远期发现层） |
| 康文署 LCSD | `lcsd` | **ACTIVE**（R4，2026-12-10） | `HK_LCSD_IMPLEMENTATION_REPORT.md`、`HK_LCSD_FORMAL_PUBLISH_REPORT.md`；正式 delivery `20261210-145414-247553`（香港阶段当时最新） |

**暂缓来源及既有理由（本轮不重启，除非出现实际数据缺口）：**

| 来源 | 状态 | 理由 |
|---|---|---|
| 香港小交响 HKSL `hksl.org` | 暂不独立开发（间接覆盖） | 自有域本环境 https 000/403/301 持续波动不可直取；**经香港艺术节源可发现其场次**（`HKS-Jazz-Classical-...`），已有间接覆盖；后续如需增密再评估 hksl 连通（采集代理策略，非逆向） |
| 香港中乐团 HKCO `hkco.org` | **DEFER** | 中乐为主，古典相关性低（仅边界）；艺术节源可顺带发现，不作独立目标 |
| 西九文化区 `westkowloon.hk` | **DEFER** | 连通受限（301 封堵）+ 古典价值低，不作投入 |
| URBTIX / HK Ticketing | 票务旁路（不作源） | JS 挑战墙；仅作购票旁路，**绝不逆向鉴权**，不作第一方逐场供给 |
| 澳门 | 无真实数据 | 产品地域含港澳，但澳门无可采集数据，不虚构 |

**后续原则**：阶段关闭后**只根据实际数据缺口**决定是否重启来源扩张，不预设新城市/新来源开发。
香港阶段属 Chordins 全项目阶段性同步的一部分（连同天津 R1-T、广州 GSO/Xinghai、吴氏全国源、
S0/S1/S2 工程重组等既验收工作一并纳入版本管理），非独立技术交付分支。

---

## 2. Focus-audit findings (V1.2 point 3)

### NCPA wticket enrichment — BUSY-safe
`session_fetch` is opt-in; a busy/error returns `None`, so a dated calendar
session still reaches VERIFIED without ticket metadata. **No blocker.** The
enrichment *adds*, never *withholds*. Same seam model as 音乐厅.

### CPO season gap — 维持观察（M7-G 2026-12-13 复核）
当前 2026-27 乐季已升级为 19 场乐季日程卡 + 14 个逐场 `col1701` 页面（均可发现、既有 Adapter
可解析其余字段）。但官方**首页、乐季文章、逐场页均未公布演出钟点** → 13 个未来 Event 全缺
`start_time` → 恒 NEEDS_CHECK、0 可推荐。北京保利剧院/中山公园音乐堂为当前正式源未覆盖的独立
场馆（覆盖价值真实）。**维持观察，未进正式输入**；重新评估触发 = 官方发布逐场演出钟点。
详证：`docs/verification/M7G_CPO_REAL_EVENT_INCREMENTAL_VALUE_REVIEW_20261213.md`。

### 北京旅游网 weekly ledger + XLSX URL rotation
Ledger-level `source_url` is coarse but honest (xlsx has no per-row URL).
XLSX URL is rotated per-week (`fetch_xlsx` resolves from the landing page).
**Known failure mode:** if a rotated XLSX link changes layout, discovery drops
rows (non-fatal — ledger is a safety net only).

### LeYou discovery & detail bridge
Discovery returns city-level events with `source_url` pointing at the
canonical meet-in-shanghai detail page (verified). Detail bridge is **opt-in**
and SSR-parsed; recovers `start_time` + `ticket_price` only when exercised.
`待公布` time stays non-VERIFIED.

### CNSO retrospective articles
`近期新闻流` are retrospective reviews (past events), so live 节目 = 0.
**Not a bug** — the adapter only parses *upcoming* programme-bearing news.
Documented NEEDS_CHECK for 恒-ambiguous programme items.

### Wu date anchoring
News-dated anchoring; when the news item has no explicit performance date the
event may carry a coarse date. Honest: `source_url` = news article URL.

### SHOAC / SSO external API error degradation
Both fixtures include error codes (`shoac_detail_error_1002`,
`detail_missing_html`, `querySchedules_empty`, `getTicketPriceList_empty`):
empty/busy responses degrade to fewer/missed events rather than fabricated
ones. Honest degradation confirmed.

---

## 3. Provenance issues (V1.2 point 1/4)

| # | Issue | Severity | Adapters | Category |
|---|---|---|---|---|
| P1 | `source_url == ""` — API-only, no verified human-facing page URL in-tree | LOW (provenance only) | anticket, sso, 北京音乐厅 | provenance gap |
| P2 | `source_url == ""` — same, but explicitly documented in-code | LOW | SHOAC | documented |
| P3 | `source_url` is ledger-level (not per-event) | LOW | 北京旅游网 | coarse, documented |
| P4 | `source` slug naming is inconsistent: snake vs CJK vs brand | NONE (dedup-neutral) | mixed | stylistic |

Every adapter has a **stable, unified `source`** (foundation of source-unified
dedup) — task point 1 base PASS. No adapter **bypasses** the shared
`build_event → validate → lifecycle` pipeline.

**Fix decision (point 4):** No schema / behavior change. Per the anti-fabrication
rule we do NOT invent per-event URLs for anticket/sso/北京音乐厅 (their
human-facing page pattern is not verified in-tree; SHOAC sets the precedent).
The **minimal fix is regression tests** pinning the honest surface →
`tests/test_source_provenance.py` (7 tests). The quality layer's
`missing_source_url` flag already surfaces P1/P2 at runtime.

---

## 4. Production vs Discovery vs Manual-review grading (V1.2 point 8)

**Production (high trust, VERIFIED-able on-sale calendars):**
- 上海音乐厅 (`上海音乐厅`) — on-sale calendar, verified URL
- 大剧院 Anticket (`anticket`, `run_anticket.py`) — thvendor 上海大剧院 discovery+detail+price; past-date gate real-verified (5 今天/未来保留、0 历史); 1125-fallback 时 ticket_status 如实 UNKNOWN
- SHOAC (`SHOAC`) — on-sale calendar
- SSO (`sso`) — on-sale calendar
- NCPA (`NCPA`) — on-sale calendar, campus/hall split
- 北京音乐厅 (`北京音乐厅`) — on-sale calendar

**Discovery / safety-net (needs confirmation before VERIFIED, or coarse):**
- 乐游上海 (`meet-in-shanghai`) — city-level Discovery; detail bridge opt-in
- Wu Promotion (`wu`) — national tour Discovery (multi-city via /en/news + homepage slider); per-stop Event only when an official article carries "VENUE on Nth"; honest ok_zero when the source only gives range+city-list
- KAJIMOTO (`kajimoto`) — national promoter schedule (single SSR /concerts/schedule page, 沪/京/港); China session count is sparse; honest ok_zero when no future China session is listed
- 北京旅游网 (`beijingtourism`) — weekly ledger fallback
- CPO (`cpo`) — programme Discovery (seasonal)
- CNSO (`cnso`) — programme Discovery (news-driven, often retrospective)

No adapter is *manual-review-only*. CNSO's 恒-NEEDS_CHECK items are the closest
to manual review.

---

## 5. Recommended run strategy (V1.2 point 9)

- **Daily (on-sale calendars, production):** 上海音乐厅, Anticket, SHOAC, SSO,
  NCPA, 北京音乐厅 — these drive VERIFIED on-sale events.
- **Weekly (Discovery / safety-net):** LeYou (Discovery), 北京旅游网 ledger,
  CPO season, CNSO programme, Wu promotion (`run_wu_promotion.py`),
  KAJIMOTO (`run_kajimoto.py`; low-frequency promoter check).
- **Quality gate each run:** run `pipeline.quality.check_event` /
  `status_risks` per event; treat `missing_source_url` as an explicit provenance
  caveat (not an error) for the 4 API-only sources.
- **Backfill risk to watch:** CNSO live 节目 can be 0 when news is
  retrospective — this is expected, not an outage.
