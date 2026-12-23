# EVENT_SOURCE_COVERAGE_BASELINE — 演出数据覆盖基线

**审计类型：** 只读数据覆盖审计（Close of V1.8-B1，回归 Chordins 主产品方向）
**审计日期：** 2026-11-05
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\`
**Git：** 工程无 git 仓库（本轮 `git rev-parse` 实测 `fatal: not a git repository`）。
**只读约束：** 本审计未修改任何生产代码 / 测试 / 配置 / schema / 适配器 / fixture / 报告；未新增适配器；未发起任何网络抓取；未启动新工程版本与阶段。唯一新增产物为本报告。

---

## 0. 结论先行（读过这节即可）

1. **仓库根目录已核实**：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\` 下的 `chordin_event_crawler\` 才是工程根（`sources/`、`pipeline/`、`models/`、`fixtures/`、`tests/` 均在其下；根目录另有 `chordin_event_crawler/`、`scripts/` 与全部历史报告 Markdown）。`tests/` 子目录不是工程根。
2. **这是一套「适配器 + 净化管线 + 审核工具」的工程库，而不是一个「正在运行、可查询的演出数据库」。** 仓库内**不存在**任何持久化的现成演出数据集（无 DB / data / output / 事件 JSON dump / audit 数据文件——本轮 `find` 实测），也**不存在**一个统一编排所有来源、合并去重后输出「可推荐集合」的运行入口。真实覆盖数字只存在于历史 live smoke 快照与静态 fixtures 中，且随抓取日期漂移。
3. **当前全量测试稳定**：`pytest tests -q -rs` 实测 **1147 passed / 1 skipped**（唯一 skip 为 Windows symlink 权限，环境性；与 V1.8-B1 冻结后审计记录一致）。7 个 Frozen Core 文件 SHA-256 与 `V13_FREEZE_MANIFEST.md` 一致（引用 2026-11-04 冻结后审计，本次未重算以免改动状态）。
4. **产品能力（第 2 节）足以支撑全部 7 项推荐需求**：城市/日期/场馆+艺术家筛选、古典识别、跨界/流行排除、跨源去重、不完整展示的谨慎降级——均有已冻结、已测试的管线函数。
5. **真正的瓶颈不在算法，而在「没有持续运行的数据产出」与「若干来源天然缺失关键字段」**：尤其是艺人巡演类来源（Wu、KAJIMOTO）缺 `start_time`/`venue`，直接导致无法 VERIFIED、进而无法进入「可推荐」集合。
6. **如果下一轮只能投入一项工作**，应优先建设 **「统一编排 + 持久化的运行态事件数据库（含跨源合并去重）」**——因为现有 18 个适配器与全部管线能力都已冻结就绪，唯独缺一个能把它们「跑起来、存下来、查出来」的层；不建这层，其余再多的算法加固都不会让用户看到一个可推荐的演出。

---

## 1. 仓库根目录确认

工程根为 `chordin_event_crawler\chordin_event_crawler\`（`C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler\`），关键目录实测：

| 目录 | 内容 | 数量（本轮实测） |
|---|---|---|
| `sources/` | 数据源适配器 | **18** 个（17 适配器 + `__init__.py`） |
| `pipeline/` | 净化/分类/校验/生命周期/去重/质量/审核工具 | ~30 模块 |
| `models/` | `event.py`（20 字段冻结 schema）、`raw_candidate.py` | 2 |
| `fixtures/` | 各源真实抓取 fixture | 23 子目录，数百文件 |
| `tests/` | 测试 | 62 个测试文件，全量 1147 passed |
| `scripts/` | 各源 smoke + 审核 CLI | 根目录 `scripts/` |

**无**：`data/`、`db/`、`output/`、任何事件 JSON dump、任何 `.git`。**工程没有“运行态数据层”。**

---

## 2. 现有数据源完整清单（第一部分）

以下状态依据「本轮实读源码 + 全量测试 + 历史 live smoke/验收报告」交叉判断，**不因历史 READY/PASS 而假定当前可用**。空转/动态/反爬等障碍均以代码证据标注。

### 2.1 城市 / 来源 / 类型 / 获取方式矩阵

| # | 适配器 | 城市 | 来源类型 | 获取方式 | source_name | 冻结/测试 | 证据新鲜度 |
|---|---|---|---|---|---|---|---|
| 1 | `ncpa.py` | 北京 | 场馆官方 | JSON（日历）+ opt-in HTML | `NCPA` | 有 | 2026-09 live（205→87 VERIFIED） |
| 2 | `beijing_music_hall.py` | 北京 | 场馆官方 | JSON `project/list?yyyyMM=` | `北京音乐厅` | 有（source_url 空） | 2026-09 live（8→5 VERIFIED） |
| 3 | `cnso.py` | 北京 | 乐团官方 | HTML（news/节目） | `cnso` | 有 | 2026-09 live（乐季翻页=0） |
| 4 | `cpo.py` | 北京 | 乐团官方 | HTML（节目页） | `cpo` | 有 | 2026-09 live（乐季空窗=0） |
| 5 | `beijing_tourism.py` | 北京 | 城市周台账 | HTML→XLSX(周更) | `beijingtourism` | 有（ledger 级 source_url） | 2026-09 live（48 VERIFIED/21 场馆） |
| 6 | `sso.py` | 上海 | 乐团官方 | JSON API | `sso` | 有（source_url 空） | 2026-09（曾有 live-busy） |
| 7 | `shoac.py` | 上海 | 场馆官方 | JSON API | `SHOAC` | 有（source_url 空） | 2026-09 |
| 8 | `anticket.py` | 上海 | 票务平台（大剧院白标） | JSON | `anticket` | 有（source_url 空） | 2026-09 |
| 9 | `shanghai_music_hall.py` | 上海 | 场馆官方 | JSON id-walk | `上海音乐厅` | 有 | 2026-09/10 fixtures |
| 10 | `leyou_shanghai.py` | 上海 | 城市票务聚合 | JSON Discovery + SSR detail bridge（opt-in） | `meet-in-shanghai` | 有 | 2026-09 fixtures（部分无日期） |
| 11 | `wu_promotion.py` | 上海/广州/深圳 | 国际主办方 | HTML（news/主页 tour 窗） | `wupromotion` | 有 | **2026-10-12/13 live（3 事件）** |
| 12 | `kajimoto.py` | 上海/北京(+中国) | 主办方代理 | HTML | `kajimoto` | 有 | 2026-09-20 live（China events=0） |
| 13 | `gso.py` | 广州 | 乐团官方 | HTML（乐季页/单场） | `gso` | 有 | 2026-09-21 live（29 场） |
| 14 | `xinghai.py` | 广州 | 场馆官方（票务） | JSON | `xinghai` | 有 | 2026-09-21 live（57 upcoming） |
| 15 | `szso.py` | 深圳 | 乐团官方 | HTML（归档/列表） | `szso` | 有 | 2026-09-22 live（64 upcoming） |
| 16 | `szyyt.py` | 深圳 | 场馆官方（SSR 票务） | SSR HTML | `szyyt` | 有 | 2026-09-22 live（32 场） |
| 17 | `szdjy.py` | 深圳 | 场馆官方（大剧院） | HTML | `szdjy` | 有 | **2026-10-13 live（3 场）** |
| 18 | `szbo.py` | 深圳 | 场馆官方（滨海艺术中心） | ASMX/SOAP+HTTP非TLS | `szbo` | 有 | **2026-10-14 live（8 场）** |

### 2.2 障碍与限制（每源如实）

- **反爬/动态**：无任何来源存在需绕过登录/CAPTCHA 的硬墙。`leyou` 详情为 SSR 需桥接；`szbo` 用 HTTP 非 TLS + ASMX，且对快速连发有节流（需限速）；`ncpa` 的 `**wticket**.chncpa.org` 子域 `robots.txt` disallow（opt-in，失败不降级）。
- **天然缺关键字段（影响可推荐性，见 §5）**：
  - `wu` 深圳停靠**永无 verbatim 场馆名**、部分场次无时刻 → 深圳方向恒 `NEEDS_CHECK`，不可 VERIFIED 推荐。
  - `kajimoto` 现场 China=0（地理上中国场次稀少，上海/北京通过才有）。
  - `cnso`/`cpo` 为节目 Discovery，非日历；受乐季翻页影响，实时可为 0（非 bug）。
  - `szso` `ticket_status` 恒 `UNKNOWN`、无票价/购票 URL。
  - `cnso` 节目 `恒 NEEDS_CHECK`；`beijing_tourism` 无 per-event program。
- **source_url 空（溯源缺口，非功能阻断）**：`anticket`/`sso`/`北京音乐厅` 未在树内核实人类可读页面 → 保持空（不伪造）；`SHOAC` 有注释；`beijing_tourism` 为 ledger 级。

### 2.3 是否适合继续投入（初步）

- **高价值且就绪**：`ncpa`、`beijing_music_hall`、`sso`、`shoac`、`anticket`、`上海音乐厅`、`gso`、`xinghai`、`szbo`、`szyyt`、`szso`、`szdjy` —— 官方日历/票务，每日可产出 VERIFIED。
- **Discovery/安全网**：`wu`、`leyou`、`beijing_tourism`、`cpo`、`cnso` —— 补盲或主办方早报，VERIFIED 概率低/条件性。
- **需重评审的**：`kajimoto`（中国事件稀少，价值边际）、`cnso`/`cpo`（乐季空窗期实时=0，作为节目补盲保留）。

---

## 3. 城市与场馆覆盖矩阵（第三部分支撑）

| 城市 | 已覆盖场馆/主体 | 主要适配器 | 可产出 VERIFIED 类 |
|---|---|---|---|
| 北京 | 国家大剧院(含台湖/北京艺术中心/中山音乐堂)、北京音乐厅(自身+CNSO 季)、保利等(经台账)、CPO | ncpa, beijing_music_hall, beijing_tourism, cpo, cnso | 高（缺失:演出时刻的源少） |
| 上海 | 上海交响乐团、上海东方艺术中心(SHOAC)、上海大剧院(Anticket 多场馆)、上海音乐厅、乐游城市聚合、Wu/KAJIMOTO 巡演 | sso, shoac, anticket, shanghai_music_hall, leyou_shanghai, wu, kajimoto | 高 |
| 广州 | 星海音乐厅、广州交响乐团 | xinghai, gso | 高（星海单馆为主体） |
| 深圳 | 深圳音乐厅、深圳交响乐团、深圳大剧院、深圳滨海艺术中心 | szyyt, szso, szdjy, szbo | 高 |
| 其他 | 西安等 | **无** | 空白 |

**场馆覆盖盲区**：西安及一线以外城市、上海大歌剧院（V1.6 recon 判 NOT_READY pre-sale）、多座三线场馆无官方可爬源。

---

## 4. 现有数据数量及质量统计（第三部分）

> **关键前提**：以下「数量」均为 **历史 live smoke 快照**（标注入库日期），或 **fixture 离线重建**。**当前（2026-11-05）没有可查询的在库演出数** —— 仓库里没有数据落盘。任何「实时可推荐场次数」都需重新跑 live smoke 才能得到，本审计未获授权大规模抓取，故如实报告缺口，不虚构。

### 4.1 各源自最近一次 live smoke 的真实产出（历史快照）

| 源 | 快照日期 | RAW/发现 | UPCOMING | CLASSICAL | VERIFIED | NEEDS_CHECK | 备注 |
|---|---|---|---|---|---|---|---|
| ncpa | 2026-09 | 205 日历记录 | — | — | **87** | 其余 | 三校区+各厅正确 |
| beijing_music_hall | 2026-09 | 8 事件 | — | — | **5** | 3 | 真实票价 ¥80–1310, ON_SALE（覆盖自身+CNSO 两季） |
| beijing_tourism | 2026-09 | 1295 行/178 场馆 | — | 46 | **48** | 0 | 城市级台账，周更，21 场馆可推荐 |
| cpo | 2026-09 | 19 节目(乐季) | 0 | — | 0 | — | 乐季翻页空窗，非 bug |
| cnso | 2026-09 | 节目流 | 0 | — | 0 | — | 回顾性新闻，实时 0 |
| kajimoto | 2026-09-20 | 356 卡/3 China session | 0 | — | 0 | — | 中国场次缺 |
| wu | **2026-10-12/13** | 24 tour 窗 | 3 | — | 2 | 1 | 广州/深圳/上海各 1（Khatia 巡演）；深圳恒 NEEDS_CHECK |
| gso | 2026-09-21 | 29 | 29 | 27 | — | 2 | 全星海音乐厅 |
| xinghai | 2026-09-21 | 60 节目→57 upcoming | 57(发现层) | 2(已建 detail) | — | — | DISCOVERY=PARTIAL：仅 3 条建到 session/event |
| szso | 2026-09-22 | 117 归档 | 64 | 51 | — | 59 | ticket_status 全 UNKNOWN；PROGRAM 62/64 |
| szyyt | 2026-09-22 | 32 | 32 | 27 | — | 2 | 深圳音乐厅 |
| szdjy | **2026-10-13** | 3 | 3 | 1 | — | 2 | 抽样场次 |
| szbo | **2026-10-14** | 8 | 8 | 4 | — | 4 | 全 ON_SALE |
| sso / shoac / anticket / 上海音乐厅 | 2026-09 | 各日历 | 各 | — | 高 | — | V1.1 时代 live；SSO 曾 live-busy，数字不重复引用为当前 |

**要点：**
- **爬取发现数 ≠ 可推荐数。** 例：SZSO RAW=117 → UPCOMING=64 → CLASSICAL=51；Xinghai 发现 57 节目但仅 3 条真正建到 Event。中间每一环（分类、缺失字段、会话拆分）都会掉量。
- 各源 live 快照日期**不一致且跨 2026-09/10**；不同期的数字不可直接加总。

### 4.2 缺失字段（质量维度，越接近产品则越关键）

| 缺失项 | 受影响源 | 对可推荐性的影响 |
|---|---|---|
| `start_time` 缺失/`待公布` | wu（部分）、cnso、leyou 部分 | **直接导致 VERIFIED=false → 不可推荐**（validate 硬门槛） |
| `venue` 缺失 | wu 深圳停靠 | **不可 VERIFIED**（深圳方向永不可推荐，直到下游 szyyt 交叉） |
| `ticket_status=UNKNOWN` | szso、wu、szdjy | 不影响可推荐，但产品显示「在售状态」时需隐藏/谨慎 |
| `program`/`performers` 缺失 | 上海音乐厅(无 cast)、北音、台账 | 属 `is_info_rich` 信号，**非推荐门槛**；但影响信息富度展示 |
| `conductor`/`soloists` | 多数源未稳定拆分 | 次要 |

### 4.3 重复/疑似重复（跨源）

- 已有**真实正例**：GZ Khatia（Wu↔Xinghai 22010，BRIDGE_ARTIST_ALIAS 锚点）、SZ 拉赫林（SZYHT↔SZSO）、SZSO↔SZYHT 新世界记忆等——**均已证实能去重/合并**（V1.6-B4/V1.7-B3 证据）。
- **0 个真实 AUTO_MERGED**（合并动作从未在生产真实数据上执行过；V1.6-B4 仅产生候选而非合并）。`POSSIBLE_OVERLAP=4`、`VERIFIED_DIFFERENT=4`（V1.7-B3）。
- **结论**：去重逻辑完备且经真实验证，但**缺一次「把各源真实全量并到一张表」的执行**来把潜在重复转化为已合并输出。

---

## 5. 推荐可用性分析（第三部分）

对照 Chiordins 产品目标（为古典爱好者推荐近期可去的演出），逐项评估：

| 产品需求 | 现成能力 | 是否则 | 说明 |
|---|---|---|---|
| 1. 按城市推荐近期演出 | `validate`+`city` 字段+`freshness`/past 门 | ✅ 具备 | 各源带 CITY/DEFAULT_CITY；过滤过去日期逻辑已建 |
| 2. 按日期筛选 | `event_date`+`freshness` | ✅ 具备 | 冻结字段 |
| 3. 按场馆/艺术家筛选 | `venue`/`performers`/`conductor`/`soloists` | ⚠️ 基本具备 | 艺术家拆分在部分源不完整（见 §4.2） |
| 4. 按曲目/艺术家识别古典 | `classify`（作曲家+形式+乐器，精度优先） | ✅ 具备 | 委托到已冻结 classify，多源测试 |
| 5. 排除跨界/流行钢琴 | `classify`（音乐剧硬顶 + 流行/演唱会/爵士 等 NON_CLASSICAL） | ✅ 具备 | 硬编码非古典词表；流行钢琴→非 CLASSICAL（Xinghai 已验证） |
| 6. 同一场跨源去重 | `dedup`+`candidate_index`+`bridge_candidate` | ⚠️ 逻辑就绪、**未在生产数据上执行合并** | 真实正例已验证，但无运行态合并 |
| 7. 信息不完整谨慎展示 | `NEEDS_CHECK` 语义 + `data_status` | ✅ 具备 | 缺字段 → NEEDS_CHECK 而非伪造；可作「谨慎展示」层 |

**真正影响体验的问题（按优先级，非罗列瑕疵）：**
1. **「可推荐集合」无法即时生成**：没有运行态聚合层，任何「推荐列表」都要先跑一遍所有源 smoke 再拼起来；且跑完的数据没有地方存，无法做增量/对比。
2. **巡演/主办方源的关键字段缺失**：Wu 深圳无场馆、部分无时刻；KAJIMOTO 中国场次少——即使跑起来，这部分高价值国际巡演在深圳方向也进不了「可推荐」。需要下游场馆源（szyyt 已具备）做交叉补全，而交叉补全世界仍缺「运行态合并」。
3. **个别场馆缺口**：上海大歌剧院、西安等一线/二线覆盖率不足——这属于下一批数据源建设（§6）。

---

## 6. 主要数据缺口

1. **无运行态数据层**（最根本）：无持久化、无统一编排、无查询接口。已建的全部能力（18 适配器 + 管线 + 推荐门槛 + 去重/审核工具）**是「零件库」，不是「产品」**。
2. **无统一的跨源「一张表」产出**：18 个源各自 smoke，从无一次把真实全量并库、运行 dedup/candidate、输出合并后的可推荐集合。
3. **巡演源关键字段缺失不可自愈**：Wu 深圳场馆、部分巡检时刻缺失属源固有，需下游源交叉（且需运行态合并才能自动化）。
4. **场馆地理覆盖**：西安、上海大歌剧院、大量二/三线官方源未建（V1.6 recon：大歌剧院 NOT_READY pre-sale）。
5. **当前实时覆盖数无法回答**：因无在库数据，无法给出「今天上海/深圳各有多少场可推荐古典」的确定数字——需重新 live 抓取。

---

## 7. 适配器稳定性分类（第四部分前置）

| 分类 | 适配器 | 判据 |
|---|---|---|
| **稳/可生产（官方日历/票务，VERIFIED 能力强、fixture+测试充分）** | ncpa, beijing_music_hall, sso, SHOAC, anticket, 上海音乐厅, gso, xinghai, szyyt, szso, szbo, szdjy | 官方源、可每日跑、live 计数健康 |
| **条件可生产（Discovery/安全网/早报，VERIFIED 条件性或实时可为 0）** | wu, leyou, beijing_tourism, cpo, cnso | 补齐盲区/河谷，需注明 DISCOVERY_STATUS |
| **待重评估/低优先** | kajimoto | 中国事件稀少，价值边际 |

---

## 8. 下一批建设优先级（第四部分）

### A. 高优先级

1. **统一编排 + 持久化运行态事件库（含跨源合并去重）**
   - **解决缺口**：§6-1/2（无数据层、无一张表）。这是把「零件库」变为「产品」的唯一关键路径。
   - **预期收益**：一次跑全部 18 源 → 存为可查询的事件库 → dedup/candidate → 输出每城「可推荐集合」；支持增量与对比。
   - **实现难度**：中（需新建编排/存储层，不触冻结 Core）。
   - **维护成本**：中（每日调度 + 源失效告警）。
   - **重复**：不与现有源重复，是整合现有源。
   - **建议优先级**：**最高**（见 §10）。

### B. 中优先级

2. **巡演源×场馆源交叉补全（Wu/Kajimoto→szyyt/xinghai/SHOAC）**
   - **解决缺口**：§6-3（巡演源缺字段 → 不可推荐）。
   - **收益**：让国际巡演（Khatia/Gerstein 等）在深圳等方向进入可推荐集合。
   - **难度**：中（依赖已建的 bridge_candidate/交叉逻辑，需在运行态层跑）。
   - **重复**：复用现有 dedup/bridge，非新源。
3. **补齐二线高价值官方源**（西安音乐厅/西安交响乐团等）
   - **解决缺口**：§6-4（西安空白）。
   - **收益**：一线外首个、城市覆盖扩展。
   - **难度**：中（每源一致性 recon→实现→fixture→测试）。
   - **维护**：中。

### C. 低优先级

4. **Kajimoto 重评估**（中国事件稀少 → 或降为按需/停产）。
5. **上海大歌剧院**（V1.6 已判 NOT_READY pre-sale，等预售开放后再看）。
6. **classify 词表持续扩充**（精度已好，边际收益递减，遇真实 miss 再扩）。

> 每项均不新增冻结 schema/接口修改；不触碰 Frozen Core。

---

## 9. 数据证据来源及其局限

- **本轮实测**：全量测试 1147 passed/1 skip；`find` 确认无线下数据落盘；`git rev-parse` 确认无 git；18 适配器/62 测试/23 fixture 子目录清点；7 冻结文件引用 2026-11-04 冻结后审计。
- **引用历史证据（非本轮重跑）**：各源 live smoke 数字来自对应实现/验收/总览报告（标注日期），是**历史快照**，当前可能已漂移；V1.7-B3 跨源盘点数字来自 **fixture 离线重建**。
- **局限**：
  - 所有「数量」均非当前在库数——仓库没有在库数据。
  - 历史 smoke 日期不一致（2026-09/10），跨期不可直接加总。
  - 未获授权做当前大规模 live 抓取，故「今天各城可推荐 n 场」无法作答，如实披露。
  - 无 git，一切以文件与报告为准，无 diff。

---

## 10. 推荐的下一步工作

1. **负责人拍板一项建设**：优先做 §8-A-1「统一编排 + 持久化事件库 + 跨源合并」。
2. 在此基础上，复用现有 `candidate_index`/`bridge_candidate`/`dedup` 做真实全量跨源合并（把 §5-6 从「逻辑就绪」推进到「生产执行」）。
3. 再升级巡演源×场馆源交叉补全（§8-B-2），解决深圳方向不可推荐的痛点。
4. 数据源新增（§8-B-3 西安）作为城市覆盖增量，**不要为数字盲目扩张**。

---

## 唯一投入项判断

**如果下一轮只能投入一项工作，应优先建设「统一编排 + 持久化的运行态事件数据库（含跨源合并去重）」，再在其上接现有的推荐去重管线。**

**为什么：**
- 这是**唯一的全局瓶颈**。其余一切（6 项产品推荐能力、18 个适配器、古典识别、流行/跨界排除、跨源去重、谨慎降级、全部 1147 项测试）**都已建好、已冻结、已真实验证**。
- 用户至今仍无法问出并得到「今天上海/深圳能去看哪几场古典」——不是因为没有爬取能力或识别能力，而是因为**没有一个把这些已就绪零件装起来、跑起来、存下来、查出来的层**。
- 不建这层，任何对算法/来源的继续加固都只是优化「零件」，不会让产品向用户吐出第一张可推荐列表；建了这层，旧有的一切投入立即转化为实际产出，且它是后续所有来源扩展、交叉补全、城市扩张的共同地基。

---

*本报告为只读覆盖基线审计产物。完成后即停止，等待负责人审阅；不自动进入实现阶段，不新增任何工程版本。*
