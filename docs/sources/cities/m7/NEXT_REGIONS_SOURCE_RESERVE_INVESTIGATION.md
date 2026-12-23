# Chordins 下一批地区储备调查 — 广州 / 香港 / 杭州 / 天津 / 无锡

Date: 2026-12-02
Scope: 只读地区储备调查（非开发任务清单，非实现承诺）。对 5 个候选城市（广州、香港、杭州、天津、无锡）做古典音乐演出市场 + 官方来源 + 采集可行性调查，为 Chordins 下一轮地区扩展提供依据。
方法：只读公开资料 + 低频官方公网 `curl -sk` 直抓验证（本机代理；证明确实 fetch 到 200 才标 VERIFIED，其余一律 UNVERIFIED/待核实）。未验证内容标注待核实，不虚报。
原则：不因低产量拒绝高价值古典/国际巡演源；区分来源类型（Venue / Ensemble / Promoter / Ticket / 政府聚合 / 补充）；状态一律用 READY_FOR_IMPLEMENTATION / READY_WITH_CONCERNS / RESEARCH_NEEDED / DEFERRED / REJECTED 五档。
边界遵守：不修改代码、不新增 Adapter/Runtime/测试、不改正式交付与 current_run.json、不重复京沪深已完成审计、不编辑 Notion。

> 前置：京/沪/深 来源审计已完成（在本仓库既有报告），本报告**不重复**；广州有部分既有结论（GSO/星海/Wu）已接入，本报告只补广州缺口，不全量重审。所有城市现状均引入仓库既有冻结事实：**推荐层 `CITY_TZ` 冻结为 {深圳,广州,上海,北京}**（`pipeline/recommendation_filter.py:50`），未知城市 → `NEEDS_REVIEW`，永不 `INCLUDED`（详见 §6 跨切面结论）。

---

## 1. 摘要（核心结论）

| 城市 | 生态成熟度 | 最高价值来源 | 状态 | 正式建设建议 |
|---|---|---|---|---|
| 广州 | 高（已接 GSO/星海/Wu） | **广州大剧院 `www.gzdjy.org`** | READY_FOR_IMPLEMENTATION | **下一座最值得正式建设** |
| 香港 | 高 | **香港管弦乐团 HK Phil `hkphil.org`** | READY_FOR_IMPLEMENTATION（独立数据策略） | 第二优先，需独立接入策略 |
| 天津 | 中高 | **天津演艺网 `tjyy8.com`**（市属聚合） | READY_FOR_IMPLEMENTATION | 后续候选 ① |
| 杭州 | 低（官网面薄弱） | 浙江音乐学院日历（教育，价值低） | DEFERRED / RESEARCH_NEEDED | 后续候选 ②（以复探为条件） |
| 无锡 | 中（新团新厅） | 无锡交响乐团 `wuxisymphony.com` | 技术 READY / 增量薄 | 持续观察，暂不正式投入 |

- **下一座最值得正式建设的城市：广州**（在其既有 GSO/星海 之上补广州大剧院；`www.gzdjy.org` 给 Chordins 目前没有的场馆来源，发现层清 JSON、可枚举、可分类过滤，增量真实且见效快）。
- **两个后续候选：香港、天津**（香港：HK Phil 单一官方静态源即可成规模建站；天津：tjyy8 一个 Adapter 覆盖整个市属场馆矩阵）。
- **香港是否需要独立数据接入策略：需要**（但主要是数据层/工程层差异化，非新建爬虫运行时）。
- **无锡是否值得正式投入：现阶段不建议正式投入**，做持续观察，待 2026/27 乐季 + 新厅成熟后复评。
- **最值得优先做真实页面验证的来源**：广州大剧院 searchV5、HK Phil 乐季列表+逐场、天津 tjyy8 列表+详情（见 §7）。

---

## 2. 城市古典生态与增量价值比较

### 2.1 广州
- 生态：三大官方古典支柱 = 广州交响乐团 GSO（`gso.org.cn`，已有）、星海音乐厅（`concerthall.com.cn`，已有）、吴氏/KAJIMOTO 全国巡演覆盖（已有）。本地无第二个职业交响乐团级古典常驻团；广东民族乐团等为民族音乐（需逐条分类，非典型西方古典）。广州大剧院有稳定演出季 + 年度古典/国际引进季，全年古典供给稳定。
- 增量（广州大剧院）：**当前最大真实增量**——大剧院是广州高端古典与国际引进主阵地（歌剧+音乐会），星海/GSO/Wu 未覆盖大剧院的引进巡演项目；新增场馆维度（歌剧厅/实验剧场/多功能厅）。搜索层字段全（日期/时间/场馆/厅/票价/分类），可直接产出窗内可推荐项。**但必须过分类器甄别**——大剧院节目歌剧/音乐剧/话剧/舞剧居多，纯西乐音乐会占比是子集，不过滤会混入大量 NON-classical（"剧场演出体量"不算增量，只有转成可推荐古典停止才计）。

### 2.2 香港
- 生态：以自营乐团季为核心——香港管弦乐团 HK Phil（`hkphil.org`）年度完整乐季 30+ 场、全年稳定、国际客座流量大（Dudamel / Yo-Yo Ma / Levit / Tsujii / Honeck 等）；职业乐团还有香港小交响乐团 hksl.org；香港中乐团为中乐（主要非西方古典）。年度节日型 = 香港艺术节（每年 2-3 月）。政府/场馆层 = 康文署 LCSD（`lcsd.gov.hk`）；票务统一走 URBTIX（`urbtix.hk`）。格式：繁中+英文双语、英文 slug、票价 HKD、独立票务体系（非大麦）。
- 增量（HK Phil）：全新城市 + 全新艺术家/国际巡演覆盖 + 窗内可推荐的真实净增量；当前香港零已接入源 → 无跨源重复风险。HK Phil 单一源即可成规模建站。

### 2.3 杭州
- 生态：杭州爱乐乐团（HQPO，常邀国际艺术家）+ 浙江交响乐团 + 杭州大剧院（hzdjy.com）。但**官方公开网站面薄弱**：HQPO 官网（多个猜测域）与浙江交响官网（zjso.cn 为域名出售停放页）当前网络均不可达；杭州大剧院为纯 Vue SPA。唯一稳定可及 = 浙江音乐学院官网校园演出日历（`.edu.cn`，200）。
- 增量：当前**无明显大规模可售古典逐场源**；唯二突破点（爱乐官网正确域 / 大剧院 SPA 逆向）需公网复核。此刻不可证 → 不虚报，判 DEFERRED/RESEARCH_NEEDED。

### 2.4 天津
- 生态：由**天津北方演艺集团/天津演艺网（tjyy8.com）** 统筹的市属场馆矩阵——天津大剧院（保利运营，音乐厅+歌剧厅）、津湾大剧院、中华剧院、西岸艺术馆、声色音乐空间、滨海场馆；旗舰乐团天津交响乐团（tjsymphony.com，官网 SPA 壳）、天津音乐厅以场地形态存在。全年有稳定古典音乐会（含巡演交响新年季 + 本地室内乐）。
- 增量：全新区域，几乎全部产出为真实增量——新场馆矩阵（天津大剧院音乐厅/歌剧厅、津湾、中华、西岸、声色、滨海）+ 本地及巡演乐团/室内乐 + tjyy8 直接暴露日期/时间/双价/售票状态（含文惠卡补贴），窗内推荐价值真实。programme 为叙述性简介（非结构化曲目）→ 依现 classifier 可能恒 NEEDS_CHECK（与东艺 SHOAC 同边界）。

### 2.5 无锡
- 生态：核心 = 新建**无锡交响乐团**（est. 2024）及其自有**无锡交响音乐厅**（2026-01 起主场迁入，已运营）；无锡大剧院（保利运营）承载大量锡交演出；无锡民族乐团（民乐，古典相关性低）。锡交由林大叶任指挥，保持每年 8-16 场古典、多乐季稳定归档、含大量国际独奏家（文格洛夫/谭盾/陈萨/安吉拉·乔治乌/张昊辰等）。国际巡演流入尚早。
- 增量：**真实但偏薄**——单一乐团 + 单一场馆；观测日（2026-12-02）未来 30 天窗内仅约 2 场；全年 8-16 场为年轻季节团常态（候鸟式低频）。技术实现成本低（单 REST），但近期可测供给小 → ROI 低。

### 2.6 增量价值横向排序（仅为增量，非城市价值）
HK Phil（全新建站，规模+艺术家+国际巡演） > 广州大剧院（既有城市建设内最大缺口） > 天津 tjyy8（一个 Adapter 覆盖多场馆矩阵） > 无锡锡交（技术可、量薄） > 杭州（当前无可证的大规模源）。

---

## 3. 潜在来源清单（分城市，含真实链接与证据）

状态词汇：READY_FOR_IMPLEMENTATION / READY_WITH_CONCERNS / RESEARCH_NEEDED / DEFERRED / REJECTED。VERIFIED = 本会话 curl 直抓确认 200 + 身份核验。

### 3.1 广州

| 机构 | 类型 | 官方链接 | 内容 | 逐场可采集 | 状态 | 备注 |
|---|---|---|---|---|---|---|
| **广州大剧院** | Venue | `www.gzdjy.org` / `3w.gzdjy.org`（VERIFIED 200, title=广州大剧院官网） | 全演出季（歌剧/音乐会/芭蕾/话剧） | **是**（`/MService.asmx/searchV5` POST → JSON） | **READY_FOR_IMPLEMENTATION** | 本次最高增量；后端=票务通 piaowutong 祖（共享后端门禁风险） |
| 广州交响乐团 GSO | Ensemble | `gso.org.cn`（VERIFIED） | 乐团节目单 | 是 | 已有（不改） | 基准源，勿重审 |
| 星海音乐厅 | Venue/Ensemble | `concerthall.com.cn`（VERIFIED 301→200） | 音乐厅节目 | 是 | 已有（不改） | 基准源 |
| 吴氏/KAJIMOTO | Promoter | （树内） | 全国巡演多城 | 是 | 已有（不改） | 广州为多城一站 |
| 广东艺术剧院 | Venue | UNVERIFIED（猜测域 000） | — | 未知 | RESEARCH_NEEDED | 域名不可达，换 egress 再验证 |
| 广州中山纪念堂 | Venue | UNVERIFIED（猜测域 000） | — | 未知 | RESEARCH_NEEDED | 域名不可达 |
| 星海音乐学院 | 补充/Conservatory | UNVERIFIED（`xhcm.edu.cn` 000） | 附属乐团/学生演出 | 未知 | RESEARCH_NEEDED | chamber 潜力，未验证 |
| 广东粤剧院 | Venue | UNVERIFIED | 粤剧（非古典） | — | REJECTED（非古典） | 戏曲非古典，排除 |
| 大麦/猫眼/票务通聚合 | Ticket | — | 全量票务 | — | REJECTED（仅补充/票务层） | piaowutong 为共享后端 |

### 3.2 香港

| 机构 | 类型 | 官方链接 | 内容 | 逐场可采集 | 状态 | 备注 |
|---|---|---|---|---|---|---|
| **香港管弦乐团 HK Phil** | Ensemble（自营季） | `hkphil.org`（VERIFIED 200, Gatsby 静态） | 日期/时间/场馆/节目/演出者/票价(380-880 HKD) | **是**（`/concert/{slug}` 76+ URL，静态 HTML 可 grep） | **READY_FOR_IMPLEMENTATION** | 首选源；英文；无 anti-bot |
| 康文署 LCSD | Venue/主办方（政府） | `lcsd.gov.hk`（VERIFIED 200 中英） | 节目搜索/节目单 | 部分 | READY_WITH_CONCERNS | 票务归 URBTIX；逐场馆节目单分散 |
| 香港艺术节 | Promoter（年度节日） | `hk.artsfestival.org`（VERIFIED 200 双语） | 节目/演出者/票价 | 部分（music 栏目为客户端 JS 过滤） | READY_WITH_CONCERNS | SPA/JS，列表需反推 API 或 headless |
| URBTIX | Ticket（补充） | `urbtix.hk`（VERIFIED 200×1 但有 JS anti-bot 挑战） | 票务聚合 | 否（JS 墙） | DEFERRED（补充） | 仅票务层，不作古典供给 |
| 香港小交响乐团 hksl.org | Ensemble | `hksl.org`（301 可达，正文经代理 000） | 英文+繁中乐团季 | 未验证 | RESEARCH_NEEDED | 数量小于 HK Phil |
| 香港中乐团 hkco.org | Ensemble（中乐） | UNVERIFIED（502/000） | 中乐 | 未验证 | REJECTED（古典价值低） | 主要非西方古典 |
| HK Ticketing hkticketing.com | Ticket（补充） | UNVERIFIED（代理 000） | 票务 | 否 | DEFERRED（补充） | 与 URBTIX 同票务层 |
| 西九 M+ | Venue | `mplus.org.hk`（VERIFIED, 当代馆） | 展览/活动无西古典 | 否 | REJECTED（古典） | Nuxt SSR，无 orchestra/concert |
| 西九自由空间 | Venue | UNVERIFIED（代理 000） | 跨媒介演出 | 未验证 | DEFERRED/待核 | 古典极少 |

### 3.3 杭州

| 机构 | 类型 | 官方链接 | 内容 | 逐场可采集 | 状态 | 备注 |
|---|---|---|---|---|---|---|
| 浙江音乐学院官网 | 补充（教育/学院） | `zjcm.edu.cn/yssj/yssj-ychd/index.html`（VERIFIED 200） | 校园演出活动日历（纯 HTML 分页 67 页） | 是（列表可爬；详情仅标题+时间，无票价票务） | RESEARCH_NEEDED | 661 条多为学生/教学/毕业/期刊场，非商业可售，高噪声 |
| 杭州大剧院 | Venue | `hzdjy.com`（VERIFIED 可达 200，但纯 Vue SPA） | 演出（SPA 壳无 SSR） | 否 | DEFERRED | 身份内容未证实（UNVERIFIED）；需逆向 JS 或身份确认 |
| 杭州爱乐乐团 HQPO | Ensemble | 多猜测域全不可达（000/502/301） | （未取到） | 不可 | RESEARCH_NEEDED | 主要国际古典增量源，需公网复核正确官方域 |
| 浙江交响乐团 ZSO | Ensemble | 多域死链；`zjso.cn`=域名出售停放页 | （未取到） | 不可 | REJECTED（站点级） | 无注册官方站迹象，活跃在微信公众号+第三方 |

### 3.4 天津

| 机构 | 类型 | 官方链接 | 内容 | 逐场可采集 | 状态 | 备注 |
|---|---|---|---|---|---|---|
| **天津演艺网 tjyy8.com** | Ticket（市属聚合） | `tjyy8.com`（VERIFIED 200, title=天津演艺网, ICP 津ICP备15001182号-1） | 演出日历+列表+详情（日期/时间/场馆/票价+售票状态/时长/简介） | **是**（服务端 HTML，分页 page=N，逐场 `/show/detail/<id>`） | **READY_FOR_IMPLEMENTATION** | 最高优先；一个 Adapter 覆盖整个市属场馆矩阵 |
| 天津交响乐团 TJSO | Ensemble | `tjsymphony.com`（VERIFIED 200 title） | 乐团官网（万网 smart-design SPA 壳） | 难（CDN 403） | RESEARCH_NEEDED | season/programme 价值高，但需 JS/深爬方案 |
| 天津大剧院（保利运营） | Venue | `tjpolytheatre.com`→`tjpolytheatre.polyt.cn`（VERIFIED 302/200 但 Vue SPA+captcha） | 保利剧场平台（票务/演出） | 否（纯 SPA+captcha） | REJECTED（独立源） | 场次经 tjyy8/大麦覆盖，不必绕保利 |
| 天津文旅资讯服务系统 | 补充（政府聚合） | `whly.tj.gov.cn/tjswlzxw/wlsj/wvj_ycxx/`（VERIFIED 200） | 演出信息结构化（名称/时间/地点/时长/购票须知/主办） | 部分（服务端，索引为 JS 壳需挖 API） | RESEARCH_NEEDED | 二手策展，作第二来源与 tjyy8 交叉 |
| 天津音乐学院 TCM | Ensemble（保守类） | `tjcm.edu.cn`（VERIFIED DNS） | 学院演出 | 低商业价值 | DEFERRED | 音乐院校非售票 |
| 天津歌舞剧院 | Ensemble | UNVERIFIED | 歌剧/舞蹈 | 否（古典少） | REJECTED | 非主力古典源 |

### 3.5 无锡

| 机构 | 类型 | 官方链接 | 内容 | 逐场可采集 | 状态 | 备注 |
|---|---|---|---|---|---|---|
| **无锡交响乐团** | Ensemble | `wuxisymphony.com`（VERIFIED, ICP备2023043664号-3） | 全节目：日期/时间/场馆/标题/演奏者/简介/票价/类型（REST JSON chanId=37） | **是**（`/customRest/query?chanId=37...` JSON，pageSize 千条无分页负担） | 技术 READY_FOR_IMPLEMENTATION / 增量小 | 结构化最全源；主源 |
| 无锡大剧院（保利） | Venue | `wxdjy.polyt.cn`（VERIFIED 域，Vue SPA thpc-web） | 演艺票务 | 否直接（SPA） | RESEARCH_NEEDED | 锡交官网已覆盖其古典场次 |
| 无锡交响音乐厅（新厅） | Venue | 无独立官网（UNVERIFIED） | — | 否 | DEFERRED | 场次全承载于锡交官网 |
| 无锡民族乐团 | Ensemble | 未找到官方域 | 民乐 | — | REJECTED/WATCH | 古典相关性低 |
| 吴氏/KAJIMOTO | Promoter | （VERIFIED可达） | 无锡巡演 | — | REJECTED（暂无锡场） | 无锡巡演未开通 |

---

## 4. 采集可行性（分城市关键技术判断）

### 4.1 广州大剧院（READY_FOR_IMPLEMENTATION）
- 架构：列表页 `/list.html` 为客户端 JS 填充（非 SSR），但**底层为服务端 ASMX WebService**，直接 POST `3w.gzdjy.org/MService.asmx/searchV5`（`jsondata` 为 JSON 字符串、`IsHistory` 须整数 0/1）→ **HTTP 200 纯 JSON**，无需浏览器/无需 JS 渲染。
- 字段齐全：详情 URL `/piao/4/<id>.html`、标题、日期/时间范围、场馆+厅、海报、票价、分类、节目 id；分页 `PageIndex/PageSize`。
- 古典可分离：下拉分类（音乐会 `1607_291102` 等）经 `TicketParentId/TicketChildId` POST 过滤 → 取音乐会桶。
- 逐场调度层：详情页含 `场次/showtime/选座/GetStrPriceInfo` 经 ASMX 异步取；**节目单/演奏家是否结构化未见**（可能部分恒 NEEDS_CHECK）。
- 边界：①后端=票务通 piaowutong 白标（与记忆共享后端同族）→ 票态/价格语义需警惕共享后端门禁；②无历史存档页，仅当前在售可枚举，历史需自行持久化；③与 GSO/星海/Wu 存在同场重叠风险（跨源自动合并历史无，记录为可重复项）。
- 结论：新增独立 Adapter（`sources/gzdjy.py` + `scripts/run_gzdjy.py`），发现=searchV5 POST 拉全量+分类过滤，详情按需抓 ASMX/详情页。

### 4.2 香港（独立数据策略，见 §5）
- HK Phil：Gatsby 静态 HTML，无 anti-bot，curl 直接可 grep；`#tab-upcoming/#tab-past` 为 hash 过滤需自按日期过滤未来。需独立 Adapter（复用主链 run 模式、F-id 不变式、bilingual 名匹配）。
- LCSD：政府/主办聚合层，逐场馆节目单分散，票务全走 URBTIX → 覆盖面补充。
- 香港艺术节：`/en/programme?genre=music` 返回与首页相同 shell → **客户端 JS 过滤**，需反推其 JSON/API 或 headless（类比内地 SPA 源）。
- URBTIX：JS 混淆 anti-bot 挑战墙（`_0x...EO_Bot_Ssid` cookie），纯 curl 被挡；仅票务旁路。
- 海外连通：hkphil/lcsd/artsfestival/urbtix 至少一次 200；hksl/hkco/westkowloon/hkticketing 持续 000（疑似区域连通/路由问题，非经典封锁）→ 采集环境/代理需专门保障。

### 4.3 杭州
- 唯一可长期采集的公开 HTML 源 = 浙江音乐学院官网"演出活动"（`.edu.cn`，200，静态分页 index→index-2…67 页，每条=节目名+日期+场馆）。技术上 READY_FOR_IMPLEMENTATION 可爬，但内容多为校园/教育属性（学生独奏/教学汇报/毕业大戏/期刊展览），无票价、无票务、非商业可售，混有音乐剧/越剧非古典 → 诚实判为"增量低、噪声高"，RESEARCH_NEEDED 而非直接实施。
- 杭州大剧院 `hzdjy.com` 严格 Vue SPA（所有路由返回同壳、goods API 未导出直取 JSON、robots 返回图片）→ DEFERRED（需逆向接口/JS 渲染/身份确认）。
- HQPO/浙江交响官网当前网络不可达，无法采集；zjso.cn=域名出售 → 站点级 REJECTED。

### 4.4 天津（tjyy8 为 READY_FOR_IMPLEMENTATION 最高优先）
- tjyy8.com：服务端渲染，无需 JS 引擎。列表 `/show/?type=7`（音乐歌舞）直接返回含逐场（日期+时间+场馆+双价+售票状态）的 HTML；详情 `/show/detail/<id>` 返回完整字段（票价 180 起+"正在售票"、时长 120 分钟、剧目简介含乐团/曲目叙述、文惠卡补贴）。分页 page=N，稳定逐场 id。
- 单一 Adapter 聚合天津大剧院音乐厅/歌剧厅、津湾、中华、西岸、声色、滨海等多场馆古典节目（全为新增）。注意：类型=音乐歌舞桶混入跨界/流行与声乐 → 须按既 classifier 过滤 CLASSICAL；programme 为叙述简介非结构化 → 可能恒 NEEDS_CHECK（与东艺同边界）。
- 天津大剧院（保利）`tjpolytheatre.polyt.cn` 纯 SPA+阿里/腾讯 captcha，无 SSR → REJECTED 独立源，其场次经 tjyy8 覆盖。
- 天津交响乐团 `tjsymphony.com` 为万网 SPA（首页 636B 壳，CDN img.wanwang.xin 直连 403 需 referer/cookie/延时）→ 深爬成本高，其逐场很可能最终在 tjyy8/第三方票务出现，先以 tjyy8 覆盖。

### 4.5 无锡
- 无锡交响乐团：**非 SPA**——纯 HTML 壳 + 单一 REST GET `wuxisymphony.com/intertidwebapp/customRest/query?chanId=37&pageNum=1&pageSize=1000&orderby=concerttime_new asc` 返回完整 JSON 列表，字段含逐场必要元数据（日期时间/场馆/标题/演奏者/演出信息/购票/类型），支持 `concerttime_new_start/end`+`concert_title`+`concert_type` 过滤；无分页负担（pageSize=1000>74 条）。详情页 `/ylh/index.shtml?id={id}` 与日历同 REST。直接做 Adapter 即可，逐场可采集、无重复发布、公开可访问。
- 无锡大剧院（保利）为 Vue SPA → 需 headless/反向 polyt API，属 RESEARCH；但锡交官网已覆盖其古典场次。
- 吴氏/KAJIMOTO 无锡场次为 0 → 现无全国巡演覆盖。

---

## 5. 香港是否需要独立数据接入策略 — 直接结论

**需要独立接入策略，但"独立"主要体现在数据层/工程层，而非建立全新爬虫运行时。**具体四点证据与差异化要求：

1. **语言/双语**：HK 源以英文 slug + 繁中为主（HK Phil lang=en、节目名英文），dedup/名匹配需 **bilingual（繁中↔英文↔简体）匹配**，与内地简体源体系不同（内地源多为简体；名匹配须扩 alias/归一）。
2. **票务分离**：HK 走 URBTIX/HK Ticketing，与内地大麦系完全无关；价格（HKD）/购票/票态字段语义独立。URBTIX 有 JS anti-bot 墙，纯 curl 被挡。
3. **反爬差异**：各源差异大，无法一刀切——HK Phil 无 anti-bot、友好静态站；URBTIX 是 JS 挑战墙。
4. **海外延迟/连通**：经本地代理验证，政府/乐团站时通时断（hkphil/lcsd/artsfestival/urbtix 可至少一次 200，hksl/hkco/westkowloon/hkticketing 持续 000）→ **HK 海外访问连接受限，采集环境/代理需专门保障**（重试/降级/代理策略）。

**推荐**：独立建立 HK Phil Adapter（run_*.py 主链模式）为核心源，LCSD/香港艺术节为补充；URBTIX 仅作票务旁路；保持英文↔繁中 bilingual 去重；采集侧为 HK 源配独立代理/重试策略以应对海外连通不稳。**无需新建爬虫框架**，只需"独立来源注册 + bilingual 匹配 + 香港票务/连通语义"的差异化处理。

**时间区注意**：香港时区为 `Asia/Hong_Kong`，与内地 `Asia/Shanghai` 不同；任何 HK 入推荐层的日期窗口逻辑需独立时区配置（现 `recommendation_filter.CITY_TZ` 无港条目）。

---

## 6. 跨切面产品/工程结论（非来源能力，但决定可行动价值）

> 本 section 是仓库既有冻结事实，非本次新增判断，但对"某城市是否值得正式建设"的"可行动推荐"维度有决定性影响。

- **推荐层城市门禁**：`recommendation_filter.CITY_TZ` 冻结为 {深圳, 广州, 上海, 北京}（`recommendation_filter.py:50`）。**未知城市 → `NEEDS_REVIEW`，且 `local_today(城市)` 直接 `ValueError`。**
- 含义：即使香港/杭州/天津/无锡来源建好、逐场全且 CLASSICAL，**事件能进 Event + SQLite 投影，却一律 `NEEDS_REVIEW("未知城市")`，永不 `INCLUDED`，不产窗内可售推荐**。`CITY_TZ` 扩展是 owner decision。
- 唯一例外 = 广州（已在 `CITY_TZ`）→ **广州大剧院事件的推荐读路径当前即通**，这是广州相对其他四城"立即可行动"的硬优势，强化"下一座 = 广州"的结论。
- 据此，"正式建设"应分解为：①来源建设（本报告 §4，可立即做）+ ②`CITY_TZ`/推荐策略扩展（owner 决策，香港还须含 `Asia/Hong_Kong` 时区）。建议将 ② 作为香港/天津/杭州/无锡立项的前置授权项。

---

## 7. 下一步值得优先做的真实页面验证任务（按优先级）

技术读路径已 VERIFIED 源，可直接进入适配器数据面验证（每项即"实现前置的真实验证任务"）：

**P0（广州，下一座）**
1. 广州大剧院 searchV5 迭代 `PageIndex` 枚举全量未来场，统计音乐会桶规模（`3w.gzdjy.org/MService.asmx/searchV5`）；验证 `IsHistory=0` 只取未来的时间窗。
2. 广州大剧院单节目详情 `/piao/4/24232.html`（已 200）→ 定位逐场 `场次`/`GetStrPriceInfo` ASMX 方法，确认 program/演奏家是否结构化。
3. 用 `TicketChildId` 各分类轮询，确认音乐会桶内跨界/民族占比，校准分类器阈值。

**P1（香港，第二优先）**
4. `https://www.hkphil.org/concert/2026-27-season`（乐季逐场列表，VERIFIED）→ 确认未来场次按日期过滤逻辑、双语字段映射。
5. `https://www.hkphil.org/concert/augustin-hadelich-plays-paganini`（逐场字段样例，VERIFIED）→ 建 Event schema 映射（venue/时间窗/票价梯度/演出者/曲目）。
6. `https://www.hk.artsfestival.org/en/programme?genre=music`（SPA shell）→ 反推其数据 API（headless/网络面板），确认是否值得作补充源。

**P2（天津）**
7. `tjyy8.com/show/?type=7`（音乐歌舞）及 `page=2..N`、`/show/detail/<id>` → 全字段与分类过滤校验（加 CLASSICAL 判定）；验证 `/show/latest/`、`/place/`、`/theatre/` 目录。
8. `https://whly.tj.gov.cn/tjswlzxw/wlsj/wvj_ycxx/*` 深挖列表/API 路径（fw 子域重测），确认是否可导出逐场结构化作第二来源。

**P3（跨城市 / 待公网复核）**
9. 广州 广东艺术剧院/中山纪念堂/星海音乐学院、杭州 HQPO 正确域、浙江交响、无锡民族乐团官方域、香港 hksl/hkco/westkowloon/hkticketing —— 均本环境代理不可达（000），需在公网环境复用正确官方域/备案再 verify（不猜测域）。
10. 无锡 `wuxisymphony.com/customRest/query?chanId=37...` 周期性复跑，追踪未来场次增量与 2026/27 乐季节奏（观察量级增长，暂无正式投入）。
11. 大麦/猫眼各城古典过滤页仅作 SUPPLEMENTARY，验证与 tjyy8/广州大剧院是否重复（避免重复计数）。

---

## 8. 建议的城市进入顺序

综合"来源可验证性 + 增量规模 + 推荐读路径是否已通"：

1. **广州**（第一阶段）：既有 GSO/星海/Wu 之上补 **广州大剧院**；唯一"来源现成 + 推荐 CITY_TZ 已含广州（读路径即通）"的城市 → 立即产生可行动窗内推荐。P0 验证后即可立项。
2. **香港**（第二阶段）：**HK Phil** 单一静态官方源即可成规模建站（全年 30+ 场、国际艺术家）；增量大、无重复风险；但须先做"独立数据接入策略"（bilingual/时区/URBTIX/海外连通）与 CITY_TZ（含 Asia/Hong_Kong）扩展授权，故排第二。
3. **天津**（第三阶段）：**tjyy8** 一个 Adapter 覆盖整个市属场馆矩阵；服务端渲染易采集、字段全、窗内可推荐价值真实；仅须 CITY_TZ 加天津（Asia/Shanghai）+ CLASSICAL 过滤。增量大且实现简单。
4. **杭州 / 无锡**（观察梯队）：杭州官网面薄弱、无大规模可证源；无锡新团新厅但量薄。均建议**持续观察 + 复探**（§7 P3/P10），待（杭州）正确官方域公网复核或（无锡）2026/27 乐季供需成熟后再定是否正式建设。

**正式回答（对应任务书 §七）：**
- **下一座最值得正式建设的城市：广州**（补广州大剧院；唯一推荐读路径当前即通的城市）。
- **两个后续候选：香港、天津**。
- **香港是否需要独立数据接入策略：需要**（数据层/工程层差异化，非新建爬虫运行时；理由见 §5）。
- **无锡目前是否值得投入正式建设：现阶段不建议**，做持续观察，待新厅/新团成熟复评。
- **值得优先做真实页面验证的来源**：广州大剧院 searchV5、HK Phil 乐季列表+逐场、天津 tjyy8 列表+详情（见 §7 P0/P1/P2）。

---

*本报告为只读调查与储备决策依据，非开发任务清单；未对仓库代码/适配器/测试/正式交付作任何改动。*
