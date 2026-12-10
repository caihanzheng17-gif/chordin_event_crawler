# R1-D 天津第一方来源确认 — 只读预检与接入方案

Date: 2026-12-09（北京时间）
性质：**只读调查与方案设计，不实施 Adapter**。遵循"先发现，后完善；先确认真实具体场次，再进入事件推荐"。
边界：不改代码/CITY_TZ/_CITY_CANONICAL/Wu 白名单；不改 Frozen Core/M4/schema/正式数据/current_run；不运行正式采集/重建/发布；不逆向鉴权/签名/私有接口；不 Git/push/Notion；不扩大到其他城市。

---

## 0. 结论（先看这里）

1. **天津存在值得接入的第一方早期发现来源 = 天津演艺网 `tjyy8.com`**，且其发现层**远强于早期发现层**——它服务端 HTML 直接渲染出**含确定开演时间（wall-clock）、场馆、票价、售票状态**的完整逐场数据，**无需 JS、无鉴权、无逆向**。
2. **古典浓度极高、供给持续**：type=7「音乐歌舞」两页约 37 条，含勃拉姆斯交响曲全集、维也纳新年交响、吕思清美杰新青年、中外新春交响、弦乐四重奏烛光音乐会等**大量纯古典**；场馆覆盖**市属场馆矩阵**（天津大剧院音乐厅/津湾大剧院/天津礼堂/中华剧院/西岸艺术馆/声色音乐空间等）。
3. **详情页字段全**：`演出时间 2026-12-11 19:30`、`售票状态：正在售票`、票价（70 元起/原 180 元）、场馆+地址地图、场次 seatmap id → **可达 VERIFIED + 可推荐**（非恒 NEEDS_CHECK）。
4. **独立增量明确**：这是**天津地区独立源**（市属场馆矩阵），与 Wu Promotion（全国巡演，天津仅偶发停靠）**相互独立、不重叠**；比现有全国源对天津的覆盖增量大。
5. **推荐读路径前置**：天津**不在 `CITY_TZ`**（仅 深圳/广州/上海/北京/南京）→ 需 owner 扩 `CITY_TZ += {"天津":"Asia/Shanghai"}` + `_CITY_CANONICAL += {"天津市":"天津"}` 才能进推荐投影。
6. **交付分类**：天津演艺网 = **READY**（明确进入下一轮实施候选）；其票价/票态字段完整可直接建 Event（不必只存 Project Lead）。天津文旅（whly）+ 大麦为可选的补充/交叉验证，非必需。

---

## 1. 来源确认与非重复验证说明

- 已读 `NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md` 天津段（§2 表 + §4 排序）：天津演艺网 `tjyy8.com` 被标 **VERIFIED / READY_FOR_IMPLEMENTATION**（服务端 HTML、一个 Adapter 覆盖市属场馆矩阵；日期/时间/双价/票态全），后续候选 ①、窗内可推荐价值高。
- 本预检**重新实测**该源（低频只读 GET），确认并补全 reserve map 的字段清单与接口形态。

## 2. 天津演艺网 `tjyy8.com` — 逐项评估（实测证据）

### 2.1 官方身份与域名
- `https://www.tjyy8.com` / `http://www.tjyy8.com` → HTTP 200，`<title>天津演艺网</title>`，XHTML Transitional + `utf-8`，服务端渲染（`/js/biz/*.js`、`window.`）。
- `https://tjyy8.com`（裸域）→ 4.8KB 较小壳，但 `www` 为主入口完整。图片域 `image.tjyy8.com`。
- 内容含"演出/购票/音乐会/交响/大剧院/歌剧/芭蕾/场馆"等官方口径 → **官方身份 VERIFIED**（天津文化惠民/演艺票务官方平台，市属）。

### 2.2 公开内容入口（无需鉴权/逆向）
| 入口 | URL | 形态 |
|---|---|---|
| 演出列表（分类） | `/show/?type=N` | **服务端 HTML SSR**，条目含名称/场馆/票价/详情链接 |
| 逐场详情 | `/show/detail/{id}` | SSR，含**开演时间/场馆地址/售票状态/票价/场次** |
| 站内搜索 | `/show/?key=《xx》` | SSR |
| 日期列表 | `/show/datelist` | SSR 日历 |
| 演员/院团 | `/actor/detail/{id}`、`/enterprise/news/?type=N` | SSR |
| 公告/新闻 | `/newnotice/newlist/`、`/newnotice/newdetail/?id=N` | SSR |

分类 `type` 字典（首页实测）：`1`看话剧音乐剧 / `5`看相声杂技 / `6`看鼓曲曲艺 / `7`**看音乐歌舞** / `8`看国粹京昆 / `12`看亲子 / `14`看地方戏曲。→ **type=7 为古典最相关**。

### 2.3 真实未来古典样本（type=7，两页实测）
首页推荐 + type=7 第 1/2 页真实抽样（名称 | 场馆）：
- 全套勃拉姆斯交响曲 一 | 天津大剧院音乐厅 —— **纯古典**
- 《神州音画》管弦乐组曲音乐会 | 天津大剧院音乐厅 —— 纯古典
- 缘缘知音·吉他与大提琴音乐会 | 天津西岸艺术馆 —— 室内乐
- 音乐之旅——品味世界音乐 | 声色音乐文化艺术空间 —— 古典/多类
- 奥地利维也纳新年之声交响乐团 | 天津大剧院音乐厅 —— 新年交响
- 维也纳皇家爱乐乐团新年音乐会 | 天津大剧院音乐厅 —— 新年交响
- 维也纳之声新年交响音乐会 | 津湾大剧院 —— 新年交响
- 维也纳圆舞曲交响乐团新年音乐会 | 天津礼堂大剧场 —— 新年交响
- 经典歌剧《茶花女》交响音乐会 | 中华剧院 —— 古典声乐
- 柴可夫斯基芭蕾舞团 天鹅湖 | 中华剧院 —— 古典芭蕾
- 《梁祝》《红楼梦》新年音乐会 | 津湾大剧院 —— 古典/国乐
- 弦乐四重奏烛光音乐会 | 天津西岸艺术馆 —— 室内乐（正古典）
- 坂本龙一/久石让经典作品音乐会、保加利亚瓦尔纳乐团新年音乐会、2027 天津新年音乐会、吕思清 美杰新青年乐团音乐会、中外经典名曲新春交响音乐会、维也纳施特劳斯家族名作音乐会 …（第 2 页）

→ 古典浓度>80%，供给含新年/新春季（12 月密集）+ 室内乐常年。少量非古典（民谣演唱会、相声等）在**其他 type**，type=7 内古典为主，可用分类器过滤。

### 2.4 字段完整度（详情页 `/show/detail/10767` 实测）
- **演出时间**：`2026-12-11 19:30`（**wall-clock start_time 确定**）
- **场馆**：`天津大剧院 音乐厅` + 地址 + 百度地图锚
- **售票状态**：`售票状态：正在售票`（**ticket_status 真实可提取**，非 UNKNOWN）
- **票价**：优惠价 `70 元起` / 原价 `180 元`（双价全）
- **场次**：`data-id=96217` → `/show/seatmap/?id=96217`（选座/场次）
- **项目名**：`全套勃拉姆斯交响曲 一` + 图片 alt（含摘要）
- **项目 id**：`/show/detail/10767`

→ 这些字段能支撑 `event_date` + `start_time` + `venue` + `event_name` + `music_scope`（分类器）→ **可达 VERIFIED（validate 通过）+ 可推荐**。

### 2.5 持续性 / 能否形成稳定发现
- 列表 SSR 分页（`kkpager data-total=2`），`?page=N` 有效，连续取 2 页约 37 条音乐歌舞。
- 日期横跨 2026-12 → 2027-01 密集（新年季），非仅几篇历史新闻；供给"真实、量大、持续"。
- **注意（工程守卫）**：列表含个别历史日期（如 2020），建 Event 前须加 **past-date gate**（run 层过滤今天/未来，沿用 Anticket 过去日期门先例），避免历史场次入推荐。

### 2.6 独立增量（对比 Wu Promotion / 现有来源）
- **天津演艺网 = 天津地区独立源**（市属场馆矩阵的官方演艺票务平台），与 Wu Promotion（全国巡演，天津偶发停靠）**来源独立、覆盖不同**。
- 对 Chordins 天津区域为**真实净增量**：当前天津零已接入地区源，此源一个 Adapter 即覆盖天津绝大多数职业古典（交响/室内乐/古典芭蕾/歌剧音乐会）。
- **非重复 Wu**：Wu 只给全国巡演天津站（且仅区间+城市列表、多数 ok_zero）；tjyy8 给**天津本地场馆逐场**，二者 event 可通过 make_event_id 指纹（city/source/venue/name）去重，不会混淆。

### 2.7 实施成本（轻量级）
- **单一服务端 HTML 采集**：GET `/show/?type=7` 分页 + GET `/show/detail/{id}`，解析 XHTML DOM（可用现有 sources 层 HTML 解析模式），无 JS 渲染、无鉴权、无逆向、无签名。
- 一个 Adapter（`sources/tjyy8.py`）覆盖全矩阵，维护成本低，与 njsjy/其他 HTML 源同类。
- 可选补充：`/show/datelist`（日历）+ `/newnotice`（公告）作交叉/早发现；非必需。

---

## 3. 其他天津候选（沿用/复核）

| 来源 | 官方身份 | 建议 | 说明 |
|---|---|---|---|
| **天津演艺网 tjyy8.com** | VERIFIED（实测） | **READY（首选）** | 见 §2 |
| 天津文旅（whly 政府审批/演出） | VERIFIED（区域） | 候选/补充 | 行政审批=候选线索非 Event 源，仅作交叉验证/早发现预警 |
| 大麦/猫眼（tj 站） | 票务聚合 | 补充 | 非第一方、反爬；仅当需交叉票态时，非必需 |
| 天津音乐学院等教育机构 | 教育 | REJECTED/低值 | 学生/教学演出为主，非商业古典售票源（沿用武音/浙音前例） |
| 西岸艺术馆/津湾大剧院等单场馆独立站 | 各异 | 不单列 | 已由 tjyy8 覆盖；不凑数量扩大调查 |

---

## 4. 最终分类（交付建议）

| 候选 | 分类 | 理由 |
|---|---|---|
| **天津演艺网 tjyy8.com** | **READY** | 服务端 HTML、无鉴权无逆向；type=7 逐场含 start_time/场馆/票价/售票状态，可 VERIFIED 可推荐；持续大规模古典；独立于 Wu。 |
| 天津文旅 whly | DEFER/候选 | 行政审批非 Event 源，保留做候选层观察 |
| 大麦/猫眼 | DEFER/补充 | 非第一方反爬，非必需 |
| 天津音乐学院等教育 | REJECTED | 教育低值 |

→ **首选：天津演艺网；备选：天津文旅 whly（候选层）**。不建议投入：教育机构、票务聚合。

---

## 5. 最小可行 Adapter 方案（本轮只提方案，不实施）

### 5.1 数据入口
- `sources/tjyy8.py`：
  - `discover(fetcher, today)`：GET `https://www.tjyy8.com/show/?type=7&page=N` 分页（以 `data-total`/列表项判定是否还有页），提取 `hotProgramme_list_name`（项目名）、`hotProgramme_list_place`（场馆）、`hotProgramme_list_money`（"元起/原价"）、`/show/detail/{id}`（项目 id）、列表内日期（页内含 2026-12-11 等）。
  - `detail(fetcher, id)`：GET `/show/detail/{id}` 提取**演出时间 `YYYY-MM-DD HH:MM`（start_time）**、场馆地址、`售票状态：X`（→ ticket_status）、票价区间。
  - 复用 frozen `build_event(city="天津")` + `split_venue` + 分类器（music_scope 由 frozen 分类器权威判定，adapter 不自判）。

### 5.2 可可靠提取的字段
`event_name`（名称）、`venue`（场馆名+厅）、`event_date`/`start_time`（详情页 wall-clock）、`ticket_price`（元起/原价区间）、`ticket_status`（正在售票等真实值）、`source_url`（`/show/detail/{id}` **逐场直达，可诚实构造**）、`city`（天津）。

### 5.3 缺失字段及处理
- `program`（艺术家/节目明细）：列表/详情名多含艺术家（如"吕思清 美杰新青年乐团"），但**无结构化 performers 表** → 留 `None` 或从名称提取，不伪造。
- `ticket_price` 精确档位：给"元起/原价"区间（min-max），同 njsjy 分→元区间先例；逐档票价在 seatmap（`/show/seatmap/?id=`，可能需要交互）→ 不强制，缺则留区间。
- `music_scope`：adapter 不自判，交 frozen 分类器；非古典 by-name 项（民谣/相声，若混入 type=7）会自然落 None/MIXED。

### 5.4 是否只保存 Project Lead
**不需要只存 Lead**——详情页已含 wall-clock start_time，可**直接建 Event**（不是"只能发现不可建 Event"）。但**为稳妥可二选一**：
- （推荐）建 Event，进 `validate()` → VERIFIED（因 start_time 齐）+ 过去日期门 → 可推荐；
- 若需先观察，可在第一版只跑 `discover` 存 `DiscoveryLead`（项目名+场馆+日期区间+detail_url），确认窗口后扩 detail。→ 本报告建议**直接建 Event**，因字段已达 VERIFIED 门槛。

### 5.5 与 Wu Promotion 的线索关系
- **相互独立**：tjyy8=天津地区场馆源，Wu=全国巡演促成方（天津偶发停靠）。
- **去重**：事件指纹用现有 `make_event_id`（含 city/source/venue/name）；若某场同时被 tjyy8 与 Wu 提到，按跨源 dedup（SAME_EVENT）处理，**不视为独立增量重复**——但天津本地场多数不会出现在 Wu 列表。
- 天津 Lead（若有）标 `source=tjyy8`，与 `source=wu` 区分。

### 5.6 最小预计修改范围（下一轮实施时）
- 新增 `chordins_core/sources/tjyy8.py`（Adapter，discover+detail）。
- 新增 `scripts/run_tjyy8.py`（offline/--real 两态 + audit_log + sqlite_store；含 **past-date gate**）。
- 新增 `chordins_core/fixtures/tjyy8/{show_type7_page1,page2,detail_10767}.html`（离线 fixture，live 捕获）。
- 新增 `tests/test_tjyy8_adapter.py`（发现层/详情字段/票态映射/日期解析/过去日期门/城市/分类器权威）。
- 登记 `SOURCE_TRUST_MATRIX.md`（tjyy8 行）。
- **owner 前置**：`CITY_TZ += {"天津":"Asia/Shanghai"}` + `_CITY_CANONICAL += {"天津市":"天津"}`（推荐读路径）。
- 不改 Frozen Core / M4 / schema；不涉及其他城市。

---

## 6. 最终回答（任务必答 5 问）

1. **天津是否值得开发？** → **值得。** tjyy8 端点可达、古典供给大、字段到 VERIFIED/可推荐，是 reserve map 排第一的天津源，且**本轮实测补齐了"开演时间+售票状态真实可提取"这一此前未完全确证的关键**。
2. **是否有适合先发现、后完善的第一方来源？** → **有，且超出早期发现层**：tjyy8 直接给出逐场 start_time+票态；即便按"先发现"路径，`discover` 项目级（名称/场馆/详情 URL）也已具备，`detail` 再补全场次。
3. **最小接入方式？** → 单 Adapter `sources/tjyy8.py`（GET type=7 分页 + 详情），解析服务端 HTML；详见 §5。
4. **哪些来源应暂缓或拒绝？** → 暂缓：天津文旅 whly（候选层）、大麦/猫眼（票务聚合补充）；拒绝：教育机构（音乐学院等，教育低值）。
5. **是否值得进入下一轮实施？** → **值得**，建议下一轮实施天津演艺网 Adapter；实施前置 = **owner 批准扩 CITY_TZ/_CITY_CANONICAL 含天津** + 允许开发。本轮不实施。

---

## 7. 边界遵守确认
- [x] 未修改代码、未实施 Adapter；未扩 CITY_TZ/_CITY_CANONICAL/Wu 白名单（实测确认天津不在 CITY_TZ）。
- [x] 未改 Frozen Core/M4/schema；未运行正式采集/重建/发布；未动正式数据/current_run（仍 `20261209-024558-808520`）。
- [x] 未逆向鉴权/签名/私有接口；未伪造场次/票态（ticket_status 取自页面真实"正在售票"）。
- [x] 仅低频只读 GET 官网公共页面；未扩大其他城市；未 Git/push/Notion。
- [x] 所有命题以实测页面/接口/样本/字段为依据。

## 8. 交付物
- 本报告：`R1_D_TIANJIN_SOURCE_PRECHECK.md`。
- 结论：**天津演艺网 = READY，首选；建议下一轮实施 + owner 扩 CITY_TZ 含天津。**
