# SOURCE_IMPLEMENTATION_ROADMAP

**性质**：全国层来源接入实施任务书（正式开发授权）收盘路线图。
**目标**：将全国层来源（KAJIMOTO、吴氏策划、Anticket）补齐并接入 Chordins 现有运行主链；已按授权实际实施并记录结果。本文件是**实施后的路线图 + 状态记录**，不再重复来源审计。
**范围约束**：不修改冻结 Core，不修改 Event V1.1 Schema，不改变仓库目录结构，不进行正式发布。
**仓库唯一基准**：实际根目录为 `<HOME>\Documents\Chordins\chordin_event_crawler`（下文 `REPO`）。代码包根在其下 `chordin_event_crawler/`（含 `sources|pipeline|tests|fixtures|models`），运行脚本在 `scripts/`。文档中的重复目录名仅为历史沿革，**不得据此推断或创建额外目录**。

---


## 上海来源调查阶段状态

上海来源调查阶段性完成，转入运行维护与增量观察；不代表上海数据完整或 M6 整体完成。阶段总结：[M7_SHANGHAI_SOURCE_PHASE_CLOSEOUT.md](../cities/m6/shanghai/M7_SHANGHAI_SOURCE_PHASE_CLOSEOUT.md)。

## 0. 状态基准与授权结论（任务书 §一）

本任务为**正式开发授权**：Kajimoto 全国化、吴氏主链接入、Anticket 全国覆盖缺口补齐，作为同一批次实施，**无需再次申请授权**。以下差异以**当前仓库实际状态**为准。

| 项 | 任务描述口径 | 当前仓库实际情况 | 处置 |
|---|---|---|---|
| SHOAC | “已验证→正式发布已授权” | 已实现+真实采集验证；**接入收尾可做**，但**正式发布是独立动作，遵循既有发布授权边界**（本次授权不包含 SHOAC 正式发布） | 收尾可执行，发布不包含（§6.1） |
| 乐游上海 | “接入中” | 已接入运行时主链（`run_leyou_shanghai.py`, M3/M6 已验证） | 保持，无新开发 |
| KAJIMOTO | “READY_FOR_IMPLEMENTATION（尚待开发）” | 适配器已实现（V1.4-B1，仅上海/北京）；**本次已全国化 + 新增 `run_kajimoto.py` 接入主链**（§4 记录） | 已实施 |
| 吴氏策划 | “已有适配器，补主链入口” | 适配器已多城（V1.5-B4-S1）；**本次新增 `run_wu_promotion.py` 接入主链**（§5 记录） | 已实施 |
| Anticket | “全国覆盖缺口补齐 + 必要主链接入” | 适配器已有（上海大剧院/大歌剧院共享后端）；**本次新增 `run_anticket.py` 接入主链，不扩大数据语义**（§6 记录） | 已实施 |
| M7 跨源匹配 | 复用现有只读能力 | 已实施；**是新来源接入后的印证手段，不是来源开发的前置**（§6.2） | 已授权复用 |

其余历史结论（SSO 已有、SPO 暂缓、上海音乐厅 暂缓）与当前状态一致，直接继承。

其余历史结论（SSO 已有、Anticket 已有、SPO 暂缓、上海音乐厅 暂缓、吴氏已有适配器）与当前状态一致，直接继承。

---

## 1. 现有代码与适配器状态（只读盘点，非重新审计）

仓库唯一根：`REPO = <HOME>\Documents\Chordins\chordin_event_crawler`。代码包根 = `REPO/chordin_event_crawler`（sources/pipeline/models/tests/fixtures），运行脚本 = `REPO/scripts`。

### 1.1 运行时主链来源（各有 `run_*.py`，走 M3/M4 采集→构建→推荐→发布链路）

| 来源 | 适配器（`REPO/chordin_event_crawler/sources/`） | 城市 | 类型 | 运行脚本（`REPO/scripts/`） | 状态 |
|---|---|---|---|---|---|
| 深圳交响乐团 | `szso.py` | 深圳/广 | ensemble | `run_szso.py` | FROZEN |
| 深圳滨海艺术中心 | `szbo.py` | 深圳 | venue | `run_szbo.py` | FROZEN |
| 深圳音乐厅 | `szyyt.py` | 深圳 | venue | `run_szyyt.py` | 主链 |
| 上海爱乐/乐游 | `leyou_shanghai.py` | 上海 | Discovery | `run_leyou_shanghai.py` | 主链 |
| 国家大剧院 | `ncpa.py` | 北京 | venue | `run_ncpa_real.py`/`_offline` | 主链+已发布 |
| 上海交响乐团 | `sso.py` | 上海 | ensemble | `run_sso_offline.py` | 主链 |
| 北京音乐厅 | `beijing_music_hall.py` | 北京 | venue | `run_beijing_music_hall.py` | 主链 |
| 上海音乐厅 | `shanghai_music_hall.py` | 上海 | venue | `run_shanghai_music_hall.py` | 主链+已发布 |
| 上海东方艺术中心 | `shoac.py` | 上海 | venue | `run_shoac.py` | M7 已验证，未发布 |
| **KAJIMOTO** | `kajimoto.py` | **上海/北京/香港**（全国，本次扩展） | promoter | **`run_kajimoto.py`（本次新增）** | **已实施（本次）** |
| **吴氏策划** | `wu_promotion.py` | 上海/北京/广州/深圳/西安/南京 | promoter | **`run_wu_promotion.py`（本次新增）** | **已实施（本次）** |
| **Anticket** | `anticket.py` | 上海大剧院/大歌剧院（共享后端） | ticket venue | **`run_anticket.py`（本次新增）** | **已实施（本次）** |
| 广州交响乐团 | `gso.py` | 广州 | ensemble | `gso_smoke.py`（未主链） | 未接主链 |
| 星海音乐厅 | `xinghai.py` | 广州 | venue | `xinghai_smoke.py`（未主链） | 未接主链 |

另有历史覆盖适配器：`cpo.py`（北京）、`cnso.py`（北京）、`beijing_tourism.py`（北京周台账）、`szdjy.py`（深圳大剧院）。

### 1.2 全国层来源（本次实施对象）— 现状与主链入口

| 来源 | 适配器 | 当前城市范围 | 类型 | 现有资产 | 主链运行脚本 |
|---|---|---|---|---|---|
| **KAJIMOTO** | `sources/kajimoto.py` | **上海/北京/香港**（`CHINA_CITY_SET` 本次扩到实际呈现的全部中国城市；无其他大陆城市有数据） | promoter / 国际经纪 | fixtures(含真实全量 schedule)+`test_kajimoto_adapter.py`+`kajimoto_smoke.py` | **`run_kajimoto.py`（本次新增，已验证）** |
| **吴氏策划** | `sources/wu_promotion.py` | 上海/北京/广州/深圳/西安/南京（V1.5-B4-S1 多城，未改适配器） | promoter / 大中华巡演 | fixtures+`test_wu_promotion_adapter.py`+`wu_promotion_smoke.py` | **`run_wu_promotion.py`（本次新增）** |
| **Anticket** | `sources/anticket.py` | 上海大剧院/大歌剧院（共享 thvendor 后端；未扩大语义） | ticket venue | fixtures+`test_anticket_adapter.py`+`anticket_smoke.py` | **`run_anticket.py`（本次新增）** |

**城市/场馆不混淆**：`四川大剧院` 是**场馆，不是城市**。KAJIMOTO 城市只取结构化的 `city／venue` 前缀（`／` 之前），绝不从场馆名反推城市；`／` 前缀缺失（无结构 city）的 session 直接丢弃。

### 1.3 跨源匹配（M7）与推荐/发布基础设施（已有、复用）

- `pipeline/cross_source_matching.py`（M7，只读旁路）+ `scripts/build_cross_source_matches.py` + `tests/test_cross_source_matching.py`。
- 推荐层 `run_m4_s3_recommendations.py`、渲染 `render_m4_s3_current.py`、发布 `publish_m4_s3_current.py`（M4/M5，FROZEN）。
- 冻结 Core：`pipeline/{build_event,dedup,identity,normalize,lifecycle,validate,classify}.py` 等 **FROZEN，不修改**。

> 架构说明：fetchers 以 `run_*.py` 为入口采集 → `RawCandidate` → `build_event` → 各来源 F-id 独立 → dedup/cross-source matching 为只读旁路 → 推荐/渲染/发布。**凡无 `run_*.py` 的来源即未接入主链**，只能 smoke/离线段验证。

---

## 2. 历史审计结论 与 当前状态 的差异（继承 + 仅列差异）

依据：`V1.4-B1_SOURCE_TECH_RECON.md`、V1.4-B1 后续审计、Shanghai V1/V1.1、M5-S2 跨源、M6/M7 各来源预检与实现记录。**以下为被继承结论，不重新调查。**

| 来源 | 历史结论 | 当前状态（本次实施后） | 处置 |
|---|---|---|---|
| KAJIMOTO | READY_FOR_IMPLEMENTATION，上海/北京补充源 | 适配器全国化至实际呈现的中国城市（上海/北京/香港）+ `run_kajimoto.py` 主链 | 已实施（§4） |
| 吴氏策划 | 已有适配器（EXISTING/VERIFY），免重实现 | 多城适配器保持，新增 `run_wu_promotion.py` 主链 | 已实施（§5） |
| Anticket | 已有，票务覆盖来源 | 适配器语义保持，新增 `run_anticket.py` 主链 | 已实施（§6） |
| SSO | 已有实现，不重新开发 | 一致，主链已接入 | 保持 |
| SHOAC | 接入收尾 + 独立发布边界 | 已实现+已验证；正式发布独立授权（§6.1） | 收尾可做，发布不含 |
| 乐游上海 | 已有实现 | 已接入主链 | 保持 |
| SPO | DEFER，无独立来源依据 | 一致 | 暂缓 |
| 上海音乐厅 | NOT_READY / DEFER | 一致 | 暂缓 |
| 广州 GSO/星海 | 适配器存在但未接主链，可达性受限 | 一致（无新可达证据） | 需另确认 |

---

## 3. 本批次已授权实施工作（任务书范围）

KAJIMOTO 全国化+主链接入、吴氏必要补齐+主链接入、Anticket 全国覆盖缺口补齐+必要主链接入、M7 跨源匹配只读复用 —— **全部为本次正式授权**（任务书 §一/§五）。三来源实施结果与覆盖见 §4–§6 与 §11。

### 3.1 SHOAC 发布边界修正（§6.1）
- SHOAC 已实现并完成真实采集验证（M7）。
- 可完成必要的**接入收尾与发布前检查**。
- **正式发布是独立动作，仍遵循既有发布授权边界**；本次全国层来源授权**不包含 SHOAC 正式发布**。
- 不因此重新开发 SHOAC。

### 3.2 M7 跨源匹配依赖修正（§6.2）
- M7 `cross_source_matching.py` 已实施，是现有只读匹配能力。
- **它不是 KAJIMOTO/吴氏/Anticket 开发的前置阻塞项**。
- 正确顺序：**先接入来源并产生事件，再调用现有匹配层做只读印证**。
- 匹配阈值维持 PROVISIONAL；结果只作为候选印证，必要时进入人工 Review，**不自动合并、不改 dedup/identity/Event ID 规则**。

---

## 4. KAJIMOTO 全国化 + 主链接入 — 实施记录

- **适配器** `sources/kajimoto.py`（原样保留解析/不猜测/多 session 拆分/日韩过滤逻辑）：
  - `CHINA_CITY_SET` 由 `{"上海","北京"}` → `{"上海","北京","香港"}`；`_CITY_CANONICAL` 同步；`_JA_VENUE_TO_CN` 增 `香港文化中心→香港文化中心`。
  - **城市判定仍只取结构化 `city／venue` 前缀，绝不从场馆名反推**；`／` 前缀缺失（city=None）的 session 丢弃。
  - **注意**：真实全量 schedule 捕获（355 卡）中，KAJIMOTO 实际呈现的中国区域城市仅 **上海/北京/香港**，**无其他大陆城市有数据**（无成都/广州/四川等）。故全国化 = 增加 **香港** 这一实际存在的中国城市，**不虚构任何未提供的城市**（四川大剧院是场馆非城市，不进入城市集合）。
- **主链入口** `scripts/run_kajimoto.py`（新增）：Discovery→build_events_from_schedule→audit_log→sqlite_store，State A/B/C 三态收尾，离线 fixture 默认 + `--real`。
- **Fixtures** `fixtures/kajimoto/schedule_full.html`（新增，真实捕获 355 卡全量，含上海/北京/香港+日韩场）。
- **测试**：`tests/test_kajimoto_adapter.py` 已有 22 → **29**（增 7：香港识别、混合项目保留中国/过滤海外、detail 全中国场含香港、场馆非城市守卫、全量 schedule 构建）。

详见 §11 测试结果。真实多城细节可用 `chordin_recon/kaji_schedule.html`（真实捕获源）。

**产品地域范围（最终验收补充）**：本产品的来源地域范围**包含中国大陆及港澳**。KAJIMOTO 全国化的实际呈现中国城市 = **上海/北京/香港**，`CHINA_CITY_SET` **保留 `香港` 不回退**（kajimoto.py:69 `{"上海","北京","香港"}`）；**无真实数据的城市不做虚构扩展**（成都/广州/四川等均无数据，不进入）。港澳仅香港当前有可采集数据，澳门无真实数据、不虚构。

---

## 5. 吴氏策划：复用适配器 + 主链接入 — 实施记录

- **适配器** `sources/wu_promotion.py`：**未改动**。已含上海/北京/广州/深圳/西安/南京多城解析与场馆映射、巡演多城多日期拆分（复用，不重写、不复制）。
- **主链入口** `scripts/run_wu_promotion.py`（新增）：homepage window Discovery → per-tour article → `build_events_from_article` → audit_log→sqlite_store，三态收尾，离线 fixture 默认 + `--real`。
- **测试**：`tests/test_wu_promotion_adapter.py` 既有回归保持；新增运行入口相关判定（§11）。

---

## 6. Anticket：现有实现 + 主链接入 — 实施记录

- **适配器** `sources/anticket.py`：**未改动数据语义**。保留上海大剧院/上海大歌剧院既有覆盖；**不因“全国化”扩张到无数据依据的平台/页面**；**不为形式一致强行加代码**。
- **主链入口** `scripts/run_anticket.py`（新增）：discovery→per-program detail/session-date/sessions→`sessions_to_events`→audit_log→sqlite_store，三态收尾，离线 fixture 默认 + `--real`。
- **测试**：`tests/test_anticket_adapter.py` 既有回归保持；运行入口验证见 §11。
- 若 Anticket 实际仅覆盖上海（走共享 thvendor 后端，且受外部 1125 门禁影响），则以现网可达性如实报告，不伪造更多城市。

### 6.1 最终验收补充：Anticket SQLite 投影差异核对（9 观察 → 3 事件）

针对本批次记录的「离线 run：9 观察 → 3 事件」（M7 总结报告 §4），逐条核对如下。**结论：属既有正常投影规则，非本批次缺陷，且根因已在离线 fixture 接缝修复后消失。**

**根因（为何 9 条观察）**：`run_anticket.py` 离线接缝 `_OfflineFixtures.fetch_sessions` 在批处理当时**未按日期过滤 session**——对 `anticket_schedule_dates.json` 的 3 个日期（09-16/09-17/09-18）各自返回**全部 3 条 session**，产生 9 条 event 行；而真实后端 `fetch_sessions(program_id, date)` 是**按日返回**单日 session。这是离线接缝的 **fixture 保真缺口**，后已在 `run_anticket.py:139-152` 以按日期过滤修复（非新增防御层、未改冻结投影）。修复后当前离线 run = **3 观察 / 3 事件，0 未投影**（本补充复验：observations=3, events_projected=3）。

**逐条投影结果（9 条 event 行 → SQLite）**：`sqlite_store.rebuild` 的 `_project_events`（sqlite_store.py:246-300，**V1 起冻结的既有规则**）以 `event_id` 去重：每个 `event_id` 仅投影**最新一条**到 `events` 表（`observations` 表则 9 行全保留）。event_id 由 `(city, event_date, start_time, venue, event_name, source)` 派生，**不含迭代日期**，故同一真实 session 在被多个日期迭代重复时产生相同 event_id：

| 观察行(seq) | 日期/场次 | event_id | 投影结果 |
|---|---|---|---|
| 1 / 4 / 7 | 2026-09-16 19:30 | `d06a9f91473ce0a8` | 均为同一事件，`events` 仅保留 1 条（**6 行中的 2 行为重复未投影**） |
| 2 / 5 / 8 | 2026-09-17 19:15 | `496e29d95d499d6a` | 均为同一事件，仅保留 1 条（2 行重复未投影） |
| 3 / 6 / 9 | 2026-09-18 14:00 | `8e686f2891de82e1` | 均为同一事件，仅保留 1 条（2 行重复未投影） |

**未进入 `events` 的 6 条** = seq 4–9（跨日期迭代产生的同一事件重复观察行）。它们**仍全部留在 `observations` 表**（未丢失、未损坏），只是按既有投影规则不产生**独立**事件行。**对应规则**：`sqlite_store._project_events` 的「每 `event_id` 取最新一条」——V1 冻结既有行为，非本批次引入。

**是否异常/需修正**：否。若本批次对该规则有疑虑，最小修复点明确为**离线接缝的按日期过滤**（已是现状），**不修改 SQLite 核心投影逻辑**；本补充不新增审计框架/防御层。

### 6.2 最终验收补充：Anticket 实际地域覆盖能力确认

依据代码 + 现有证据（`M6_ANTICKET_PREFLIGHT.md` 有界的真实 discovery 记录，2026-11-23；未做大范围网络探索），对地域覆盖能力作最小范围确认：

1. **适配器是否只配置上海大剧院/上海大歌剧院？** 适配器 `sources/anticket.py` **无城市/场馆白名单、无地域过滤**——它只 `city=stadiumCityName` 直通，取后端返回值。它绑定的**唯一定位 = 单一域名 `www.shgtheatre.com` + 单一 appkey `cmpappkey=grandtheatrepc` + 单一 discovery 端点 `getHotProgramList`**（anticket.py:20-31），**代码中无多场馆切换/场馆目录发现机制**。
2. **thvendor 后端是否有其他地区剧院/场馆配置或可发现目录？** **有文档化的既有证据**（M6 preflight:33，单一有界真实调用）：同一 discovery 返回 44 programs、跨多场馆，含 **苏州狮山大剧院（苏州，非 `CHINA_CITY_SET`）** 及 YOUNG剧场/上海大歌剧院/上海大剧院/上海西岸大剧院等多上海场馆。即后端**通过同一域名/appkey 聚合多地（至少上海+苏州）**，场馆覆盖体现在 Discovery payload 内，**无独立场馆目录端点**（代码/证据中均无）。
3. **不改适配器能否采集上海以外？** **后端层面有可能**（adapter 无地域限制、`stadiumCityName` 含苏州会透传），但**当前实现未验证/未配置跨地区采集**：①offline fixtures 仅含上海（22557/22676 均上海大剧院）②`run_anticket.py` 无城市过滤 harness，本批次定位为上海覆盖、未加城市路由 ③真实 `--real` 路径被外部 1125 门禁所阻且本批次未执行，**从未产出一条非上海事件**。
4. **限制来源？** 主要限制 = **平台共享后端的现网可达性（1125 门禁）+ 单域名/单 appkey 客户端绑定 + harness 无城市过滤/无场馆目录发现**，**不是适配器内的「仅上海」硬编码限制**。平台确实经同一端点暴露跨地区数据，客户端只是被绑定到单一域名/appkey，且无对其它地区专用配置的发现能力。

**分类结论：（C）证据不足，暂不归档为全国或上海专属，标记地域能力待确认。** 理由：跨地区（苏州）出现仅为**一个文档化的 Discovery payload 观察**（2026-11-23 preflight）、非**经运行时采集并验证**的跨地区事件；`--real` 从未执行、1125 使现网不可达；本批次也未加城市/分类过滤 harness。故**不将 Anticket 保留为「全国来源」或归档为「仅上海」，而是标记地域覆盖待确认**；维持现网可达时如实报告，不虚构城市。对应 roadmap §1.2/§11 的 Anticket 定位维持「共享后端，现网受门禁影响如实报告」，全国化定位不据此扩大。

### 6.3 来源能力探索：跨城市发现与采集能力（只读证据分析，未改代码/未采集）

本轮为**探索与证据分析**，零代码改动、零网络请求、未发布。以下 8 项交付。

**① thvendor 发现机制与 API 调用链**
- 客户端绑定：`anticket.py:20-31` — `BASE_URL=www.shgtheatre.com`、`cmpappkey=grandtheatrepc`（**单一硬编码 appkey**）、`DEFAULT_HEADERS["lang"]="zh-CN"`。代码**无多场馆切换、无城市参数、无分页**。
- 调用链：`fetch_discovery()` = `POST /thvendor/ticket/program/getHotProgramList.xhtml`（**空 params**）→ `discover()` 解析列表（`anticket.py:153-170`）；逐项目 `fetch_detail(DETAIL_PATH, programId)` + `fetch_session_dates(SESSION_DATES_PATH, programId)` + 逐日期 `fetch_sessions(SESSION_PATH, programId, date)`；`sessions_to_events` → `build_event`（city 直通）→ audit NDJSON → `sqlite_store.rebuild`。
- discovery 为**单次"热节目"列表**（无终止信号 → 路线 A 报 `UNKNOWN`，`run_anticket.py:99-101`）；`category/showMode` 未读取。
- **共享后端旁证**（`M6_SSO_B2`，2026-11-24，经 SSO/anticket 白标主机探明）：同路径 `getHotProgramList.xhtml` 一行=一场具名演出（`cnName` 内嵌日期/`startTime`/`stadiumName`/`venueName`/`category`/`showMode`/`min/maxPrice`…），**支持 `date` 参数按场次日期过滤**（且 `page/isHot` 忽略）；`listScheduleByDate` 对所有已探节目 1125（共享后端逐场票态层整体故障，非 SSO host 单点）。

**② 44 programs 的跨区域证据与来源归属（证据分级）**
- **来源归属**：44 programs 证据声明来自 **`discover(fetch_discovery())` 走 `sources/anticket.py` 既有发现链**（`M6_ANTICKET_PREFLIGHT.md:16,33`，2026-11-23 有界真实调用；当时 `run_anticket.py` 尚未创建，调用经 adapter fetch+parse，非独立勘探工具、非其他 host）。即**确认来自当前 Anticket 的 discovery 链路**。
- **跨区域内容**：44 programs 跨 YOUNG剧场(13)/上海大歌剧院(10)/上海大剧院(7)/**苏州狮山大剧院(6·苏州)**/上海西岸大剧院(8)；`stadiumCityName` 出现苏州（`M6 preflight:33-34`）。
- **证据等级**：**文档化观察（单一有界调用）**，非"已验证采集"。**磁盘无 44-program 原始 JSON/NDJSON 留存**（fixtures 仍仅 Sep-13 上海 2 条）→ 无法独立从保留产物重推导。故苏州仅"曾出现在 Discovery payload"，非"运行时产出了苏州事件"。

**③ 是否真正来自当前运行链路**
- **发现层**：是 —— 44/苏州来自 adapter 的 `getHotProgramList` 发现链。
- **采集/运行时层**：否 —— 该调用在 `run_anticket.py` 创建（11-26）**之前**，且未走三态 run 链；`run_anticket.py --real` **从未执行**（无 `.m7_anticket_*` run 目录）、1125 使逐场票态不可得 → **从未产出一场跨区域事件**。故"Discover 层见苏州"成立，"运行时采集苏州事件"未发生。

**④ 是否存在城市/场馆/端点限制**
- **代码层：无城市白名单、无场馆限制、无城市过滤**（`anticket.py`/`run_anticket.py` 均无 allowlist/filter；`city` 直通 `stadiumCityName`，`sessions_to_events` 直接用 `program.city`）。`run_anticket.py` 离线接缝的 `filtered`（`:150`）仅按日期过滤 session，与城市无关。
- **端点层：固定** —— 单域名 + 单 discovery 端点 + 单 appkey，无分页/城市/日期/分类入参（`fetch_discovery` 空 params）。
- **下游限制（决定性，见⑥）**：推荐过滤 `CITY_TZ`（frozen）仅含 `{深圳,广州,上海,北京}`，`normalize_city` 仅把 `上海市→上海`；**苏州（`苏州市`/`苏州`）不在其中** → 跨区域事件可进 Event/投影，但推荐层一律 `NEEDS_REVIEW("未知城市")`。

**⑤ 未来演出发现时间范围**
- 默认（空参）`getHotProgramList` = 后端"热节目"选择，**无调度地平线控制**；adapter 无 pagination/无窗期扩展。M6 preflight 单次观察：44 programs，其中窗 [11-23,12-23] **22 条**；**未记录其余 22 条日期** → 无法据现证据断定"仅未来 30 天"或"覆盖未来数月"（证据缺口）。
- **共享后端能力**：`getHotProgramList` 支持 `date` 入参按任意未来日期过滤（M6_SSO_B2 实证，经白标 host）。这在**后端能力层**支持"未来数月定向发现"，但**未在 `shgtheatre.com` 租户直接复验**，且 Anticket 现代码不传该参数。

**⑥ 不同城市 program 能否进入现有链路**
- 逐级判定：
  - adapter `discover`：**能**（城市直通，无过滤）→ 苏州 program 会出现在 DiscoveryProgram 列表。
  - Event 构建 `build_event`（city 直通，无城市校验）：**能**构建 `city="苏州市"` Event。
  - NDJSON/audit + `sqlite_store.rebuild` 投影（按 `event_id` 去重、city 存储原值，**与城市无关**）：**能**进入 `observations`/`events` 表。
  - **推荐过滤** `filter()`（`CITY_TZ` 白名单）：**不能** —— `苏州市` 非白名单 → `NEEDS_REVIEW("未知城市")`，**不产生 recommendable/INCLUDED**。
- **结论**：跨城市 program（如苏州）能**采集并投影**，但**默认不会进入可推荐/推荐数据链路**；要让它可推荐需扩展 `CITY_TZ`（+`normalize_city` canonical），属 **owner 决策，非本轮授权**。

**⑦ 最小可行跨区域验证方案 + 所需证据（含是否够条件申请 --real）**
- **验证门槛（证据充分即可确认跨区域覆盖）**：
  1. 一次 `run_anticket.py --real`（1125 恢复后），经**三态 run 链**产出 ≥1 条非上海（如苏州 `stadiumCityName`）Event 并进入 NDJSON+SQLite；
  2. 确认该 Event `city/venue` 正确、`event_id` 无碰撞；
  3. 在**独立授权**下扩展 `CITY_TZ`（+canonical）后，确认其能进入 INCLUDED/推荐（否则仅"能采集"，不"可推荐"）。
- **当前是否具备申请 --real 采集条件**：**数据采集技术上可申请**（discovery/detail 路径曾通、session 层受 1125 阻塞），但**跨区域可推荐性受 CITY_TZ 白名单阻塞** —— 即采集到苏州事件后仍需 owner 决定是否纳入 CITY_TZ。故 --real 可用于**验证发现+采集层**，但**不能单独证实"全国可推荐覆盖"**；须与 CITY_TZ 扩展决策捆绑评估。
- **不建议**：不为形式一致把 44/苏州当已覆盖全国；不绕过 1125；不加防御层。

**⑧ 需单独批准的改动清单（本轮未执行）**
| 项 | 说明 |
|---|---|
| `--real` 真实采集 | 独立授权动作；验证发现+采集层（session 需 1125 恢复） |
| 扩展 `recommendation_filter.CITY_TZ`（+`normalize._CITY_CANONICAL`） | owner 决策；使非白名单城市（如苏州）可进入推荐；触碰冻结推荐过滤 ⇒ **冻结边界，需显式授权** |
| （可选）`run_anticket.py` 加城市/分类过滤 harness | 若需按目标城市/古典收敛；属实现扩展，非本探索范围 |
| 正式发布（含 Anticket） | 独立授权；本轮不发布、不宣称全国覆盖 |

> 本轮未改任何代码/数据，未采集，未发布；9 observations → 3 events 审计证据保留不变。

### 6.4 票务信息与演出采集解耦 — 实施记录（产品原则：先发现后完善）

**产品决策（owner）**：Chordins 核心原则 = **先发现，后完善；先确认真实具体场次，再进入事件推荐**。若 1125 仅阻塞逐场票务接口、而演出详情与具体场次（日期/时间/场馆/厅/城市）已从 Discovery 取得，**不应让票务接口故障阻断 Event 构建**；票价/余票/开售状态/购票链接等非关键字段允许暂缺、后续补充，票务状态用现有 `UNKNOWN` 表达、不伪造。

**1125 精确发生位置**：`listScheduleByDate`（`SESSION_PATH`）→ `parse_sessions` → `_data` → `_require_success` 业务码非 `0000` 即抛 `AnticketError`（anticket.py:58-67）。原 `run_anticket._collect_events_real` 在逐节目 `except Exception` 捕获 → 整节目丢弃、**0 事件**。

**具体场次是否已在 1125 之前取得**：是。Discovery（`getHotProgramList`）每行即**一场具名演出**，携带具体 `startTime`(精确到分)/`endTime`/`stadiumName`(场馆)/`venueName`(厅)/`stadiumCityName`(城市)/min/maxPrice——**不依赖票务接口**（anticket.py:153-170 `discover` 已读 `start_time`）。故具体场次在票务调用前已确认。

**解耦方案（最小修改，未触碰冻结边界）**：
- `anticket.py` 新增**纯函数** `discovered_show_fallback_events(program, metadata)`：仅在 `program.start_time` 为真实具体日期时间时，用 Discovery 已确认的场次构建 **1 个** Event，`raw_ticket_status=None` → `ticket_status=UNKNOWN`（绝不误标 ON_SALE/SOLD_OUT）；无具体场次则返回 `[]`（**不虚构**）。Event 的 `data_status` 由冻结 `validate` 判定（具体日期/时间/场馆/城市/名称/scope 俱在 → `VERIFIED`；ticket 独立于 data_status，validate.py:2）。
- `run_anticket.py` `_collect_events_real`：将逐节目 **sessions（票务）层**单独 `try/except anticket.AnticketError`；票务接口失败时调用该 fallback 保留已确认场次，并打印 `REAL_FALLBACK`、返回计数；其余解析失败仍走原 `REAL_SKIP`。离线接缝路径 `_collect_events` 未改（保持 3/3）。**非 ticket 的失败不会触发 fallback**；fallback 不 double-count（sessions 健康时完全不触发）。

**离线测试**：新增 `tests/test_anticket_ticket_decoupling.py`（8 个）：票务健康→完整 per-show 采集（含 ON_SALE）；1125 但场次已取得→Event 保留（纯函数 + `_collect_events_real` 注入 1125 seam，ticket=UNKNOWN、data_status=VERIFIED）；无具体场次→不虚构（返回 []、无事件）；UNKNOWN 绝不误标；离线 `_collect_events` 仍 3 事件（9→3 审计保留）。**通过**：24 passed（新 8 + 既有 16）。**全量**：1502 passed / 3 skipped / **1 failed**（唯一失败 = 已知既有 `test_success_via_frozen_publisher` 日期漂移，与本改动无关，失败数未增）。

**是否触碰冻结边界**：未触碰。未改 Event V1.1、Frozen Core、SQLite 冻结投影、推荐过滤、event_id 生成规则（fallback 复用 `make_event_id`）。改动仅限 `anticket.py`（+1 纯函数）、`run_anticket.py`（票务层失败处理）、新测试文件。

**真实采集验证条件**：已具备数据采集的技术前提（Discovery/detail 曾通），但在 1125 下**具体场次从 Discovery 保留（UNKNOWN 票态）**，逐场票价/余票/开售仍无法取得、需 1125 恢复后补齐。`--real` 仍为独立授权动作，本轮未执行、未发布。跨区域城市可推荐性仍受 `CITY_TZ`（§6.3⑧）bound，采集到非白名单城市（如苏州）事件后仍需 owner 决定扩展。

---

## 7. 需用户另行确认的工作（不在本次授权内）

| 项 | 内容 | 为什么另需确认 |
|---|---|---|
| SHOAC 正式发布 | 独立动作，遵循既有发布边界 | 本次授权不含（§3.1/§6.1） |
| 广州 GSO / 星海 接主链 | 适配器存在但未主链；受官方域可达性限制 | 需当前网络可达证据后再投入 |
| 跨城市匹配阈值 PROVISIONAL→正式 | 阈值 0.8/0.6 版本化 | 需产品/规则确认 |
| SPO / 上海音乐厅 等 | 独立来源接入 | 无新证据，暂缓 |

---

## 8. 依赖顺序（修正后 §6.2）

```
1. 接入 KAJIMOTO / 吴氏 / Anticket 并产生真实事件   （本次已完成主链接入）
2. 新来源真实事件进入后 → 调用 M7 cross_source_matching 做只读同场印证
   （候选生成 + 可选 Review；不自动合并、不改 dedup/identity/Event ID）
3. （可选）正式发布 — 独立授权动作，不包含在本次来源开发授权内
```

- **跨源匹配不是来源开发的前置，而是来源接入后的印证手段。**
- 复用：三个来源均复用 FROZEN 的 build_event/dedup/identity/lifecycle/推荐/发布 + 现有 `cross_source_matching` 与 `build_cross_source_matches`。

---

## 9. 授权矩阵（更新后）

| 工作 | 授权状态 |
|---|---|
| KAJIMOTO 全国化 + 主链接入 | ✅ 已授权（本次正式授权；§4） |
| 吴氏策划必要补齐 + 主链接入 | ✅ 已授权（§5） |
| Anticket 全国覆盖缺口补齐 + 必要主链接入 | ✅ 已授权（§6） |
| M7 现有跨源匹配只读运用 | ✅ 已授权（§3.2） |
| SHOAC 接入收尾 | ✅ 按既有授权执行（§3.1） |
| **SHOAC 正式发布** | ⏸ **独立授权，不包含在本次授权** |
| Event V1.1 / 冻结 Core 修改 | ⛔ 未授权 |
| 匹配阈值正式化 | ⛔ 未授权 |
| SPO、上海音乐厅 等暂缓来源 | ⛔ 不在本次范围 |

> 说明：历史 “READY_FOR_IMPLEMENTATION” **不自动扩大成无限制实施授权**；本次仅授权任务书明列的三来源 + 主链接入 + 既有匹配复用 + SHOAC 收尾。不修改冻结 Core、不修改 Event V1.1、不改变仓库结构。

---

## 10. 文件放置（遵守本地仓库结构约束）

仓库唯一根：`REPO = <HOME>\Documents\Chordins\chordin_event_crawler`。本次改动全部落在既有布局：

- 适配器改动 → `REPO/chordin_event_crawler/sources/`（本次：仅 `kajimoto.py`）
- 新运行脚本 → `REPO/scripts/`（本次新增 `run_kajimoto.py`、`run_wu_promotion.py`、`run_anticket.py`）
- 测试 → `REPO/chordin_event_crawler/tests/`（沿用 `test_<source>_adapter.py`；本次 `test_kajimoto_adapter.py`）
- fixtures → `REPO/chordin_event_crawler/fixtures/<source>/`（本次 `fixtures/kajimoto/schedule_full.html` 为真实捕获）
- 数据处理 → `REPO/chordin_event_crawler/pipeline/`（本次**未改**，仅复用）
- 报告/设计文档 → `REPO/*.md`（本文件即仓库根既有报告惯例）
- **无新顶层目录、无平行项目、不改既有目录组织方式、不迁移/重命名既有文件。**

---

## 11. 实施状态与验收记录（本批次）

| 来源 | 适配器 | 主链入口 | 离线定向测试 | 实际城市/平台覆盖 |
|---|---|---|---|---|
| KAJIMOTO | ✅ 完成（`sources/kajimoto.py` 全国化） | ✅ `run_kajimoto.py` | ✅ **29 passed**（原22+新7） | 上海/北京/香港（真实全量 schedule；KAJIMOTO 实际仅提供这 3 个中国区域城市） |
| 吴氏策划 | ✅ 保持（未改适配器） | ✅ `run_wu_promotion.py` | ✅ 既有回归 + 运行入口验证 | 上海/北京/广州/深圳/西安/南京（V1.5-B4-S1 多城） |
| Anticket | ✅ 保持（未改语义） | ✅ `run_anticket.py` | ✅ 既有回归 + 运行入口验证 | 上海大剧院/上海大歌剧院（共享后端，现网受外部门禁影响如实报告） |

- 主链运行（offline）实测：`run_kajimoto.py` EVENTS_RECORDED=5 / REBUILD_STATUS=OK（上海1+香港2+北京2）；`run_wu_promotion.py`、`run_anticket.py` 见各自报告。
- 真实采集（`--real`）：本批次**未执行**（任务书 §八：离线通过≠真实可用，真实采集单独报告，需独立网络执行）。
- M7 跨源匹配候选：本批次未产生新真实事件即未生成候选；仅确认接入层与匹配层可联合（§3.2），不伪造候选。
- **未修改**：冻结 Core、Event V1.1 Schema、目录结构、既有来源接口、既有适配器数据语义（Anticket/吴氏）。

> 验收要求（任务书 §九）：以上为当前可交付状态；真实采集、M7 候选、正式发布均按授权边界**未执行**，等待人工审查后按需单独执行。

---

## 12. 最终验收补充（本书面任务收盘 — 只补充结论，不扩展实现）

本补充在既有 roadmap 内追加（不新建目录、不重写来源、不执行正式发布、不执行真实采集）：

- **产品地域范围（含港澳）** → §4 KAJIMOTO 段末：`CHINA_CITY_SET` 保留 `香港` 不回退，产品地域包含中国大陆及港澳，无真实数据的城市（成都/广州/四川/澳门）不虚构。
- **Anticket SQLite 投影差异（9 观察→3 事件）逐条解释** → §6.1：根因 = 离线 fixture 接缝未按日期过滤（已修复，现 3/3、0 未投影）；6 条未投影 = 跨日期迭代产生的同 `event_id` 重复观察行，属 `sqlite_store._project_events` 每 `event_id` 取最新的**既有投影规则**，非批次缺陷；未改冻结投影、未新增框架。
- **Anticket 实际地域覆盖能力确认** → §6.2：分类结论 **（C）证据不足**，暂不归档全国或上海专属，标记地域能力待确认；单域名/单 appkey 客户端 + 无城市过滤 harness + 1125 现网门禁，跨地区（苏州）仅存在于文档化 Discovery payload、未经运行时验证。

### 12.1 全量测试失败基线：`test_m4_s4_s2_read_current.py::test_success_via_frozen_publisher`

**结论：既有失败，非本批次引入（有历史证据）。** 当前失败点 = `:170` 断言 `counts["on_sale_observed"] == 1`（实测 0）——**日期窗口漂移**：fixture 固定 `event_date=2026-11-22`，发布层 `_default_today`（`recommendation_filter.local_today("深圳")`）取事件城市本地「今天」（现 2026-11-27），该日期落入**过去** → `recommendation_status` 非 INCLUDED / 不计入 `INCLUDED&saleable` 子集 → `on_sale_observed=0`。该模式与 M7/M6/M5 记录一致，**与全国源批次无关**。

**批次前即失败的历史证据**（非本批次引入）：
- 本批次相关文件**零改动**发布/只读消费者/投影/测试：`sqlite_store.py`(11-05)、`publish_m4_s3_current.py`(11-17)、`read_m4_s3_current.py`(11-17)、`test_m4_s4_s2_read_current.py`(11-21) 均在批次（11-26）之前；本批次仅新增 `run_anticket.py`/`run_kajimoto.py`/`run_wu_promotion.py`。
- `M6_SSO_B_IMPLEMENTATION_REPORT.md §7`（**2026-11-24，早于本批次**）：该失败经**对照未改动 `sso.py` 复跑**确认为**既有失败**（用例只用 szso NDJSON 走冻结 publish/read_current，与 sso 无关；`on_sale_observed` 属冻结发布层逻辑）。
- `M7_SHOAC_MINIMAL_IMPLEMENTATION_REPORT.md`/`M7_CROSS_SOURCE_MATCHING_IMPLEMENTATION_REPORT.md`（11-25/11-26）：均注明该失败为**改动前即存在**（日期窗口漂移相关）、范围外未改。
- 历史两种失败模式：M5-S1-S1 曾因扩列 19→22 在 `:165` 列集断言失败（M5-S1-S3 扩 `CSV_COLS` 后转绿）；当前 `:170` 为**另一种**（日期漂移）。当前失败不属扩列问题。

**处置**：不修改冻结发布模块、不删除失败测试；如实记录为既有失败、处于授权范围外。本批次无需为其做任何修复。


