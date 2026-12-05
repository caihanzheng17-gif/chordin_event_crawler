# Chordins 国内古典音乐城市来源储备地图 — 扩展调查与统一排序

Date: 2026-12-02
Scope: 只读研究与决策准备（非城市接入开发任务、非实现承诺）。在第一轮五城调查（`NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md`：广州/香港/天津/杭州/无锡）之上，新增调查 西安/成都/南京/武汉/重庆，形成十座内地城市 + 香港独立市场的统一可比较来源储备地图。
方法：只读公开资料 + 低频官方公网 `curl -sk` 直抓验证（本机代理；海外/区域连通对个别 .cn 域不稳定，以标 UNVERIFIED 如实处理，不当作故障判定）。**HTTP 200 ≠ 已验证**：只有"实际访问成功 + 页面确属目标官方机构或官方演出页 + 含真实演出数据"才标 VERIFIED。
证据状态严格词汇：`VERIFIED`（成功访问+身份+演出数据确认）/ `PARTIALLY_VERIFIED`（成功访问，但关键身份/结构/内容未完全确认）/ `UNVERIFIED`（仅发现链接/搜索/推测入口，未完成有效核验）/ `UNAVAILABLE`（确认入口已失效/不可访问）。
接入状态词汇（沿仓库惯例）：READY_FOR_IMPLEMENTATION / READY_WITH_CONCERNS / RESEARCH_NEEDED / DEFERRED / REJECTED。
边界遵守：不修改代码、不新增/改 Adapter、不改 Frozen Core / Runtime / M4 / 推荐规则 / 分类器、不改 current_run.json、不发布正式交付、不改历史归档、不编辑 Notion；不重复已完成且证据充分的调查。

> **全国来源与地区来源严格分离**：Wu Promotion / KAJIMOTO 等全国跨城巡演来源，在任一城市报告中只作为 NATIONAL 覆盖（跨城停靠），**绝不**计入该城市的地区来源。保利（Poly）运营的各地场馆（如天津大剧院、重庆大剧院、南京保利）虽是"全国性公司运营"，其展演落地城市 = 该市的**地区 Venue**（按场馆归属城市计入地区），不是 national source。城市储备排序只依据**地区来源**的真实古典供给 + 推荐价值。

---

## 1. 调查范围、证据方法与统一评价框架

- **范围**：第一轮 广州/香港/天津/杭州/无锡（沿用 + 无必要不重查）+ 本轮新增 西安/成都/南京/武汉/重庆。
- **证据方法**：每城并行只读侦察，关键机构官方域逐一 `curl -sk` 直抓、身份（title/ICP/组织名）核验、演出列表/详情入口取证。海外连通不稳的 .cn 源（如西安 xianch.com）如实标 UNVERIFIED(DEFERRED 环境)，标注"须国内网络复核"，不猜域。
- **统一评价维度**（不编造精确分数，用 高/中/低 + 证据等级 + 判断依据）：

| 维度 | 评价重点 |
|---|---|
| 古典演出供给 | 真实专业古典（交响/室内/独奏/歌剧）数量、频率、持续性、未来场次 |
| 官方来源质量 | 官方机构覆盖范围、来源可信度（VERIFIED 程度） |
| 具体场次完整性 | 日期/时间/场馆/节目/演出者/票价/票态字段 |
| 数据可获取性 | HTML / JSON / API / 动态页面 |
| 推荐适配性 | 能否提供真实具体场次并进现有推荐链路（含 CITY_TZ 门禁） |
| 接入成本 | Adapter/Runtime/城市配置/特殊处理 |
| 长期维护性 | 页面稳定性、更新频率、访问限制、票务平台依赖 |

- **关键冻结架构事实（决定"推荐适配性"，非本次判断，仓库既有）**：
  - `recommendation_filter.CITY_TZ` = {深圳,广州,上海,北京}（`pipeline/recommendation_filter.py:50`）→ 未知城市恒 `NEEDS_REVIEW`、永不 `INCLUDED`；`local_today(city)` 对未知城市抛 `ValueError`。
  - `_CITY_CANONICAL`（`pipeline/normalize.py:57`）仅含 上海市/北京市/广州市/深圳市 → 新城的"市"后缀与裸名须加规范化映射，否则 dedup/fingerprint 会把 `西安市`/`西安` 当不同城市。
  - 大陆城市一律 `Asia/Shanghai` 时区 → 任何大陆新城（西安/成都/南京/武汉/重庆/天津/杭州/无锡）只需 `CITY_TZ` 加一行 + 城市归一，**无需新时区代码**；唯香港为 `Asia/Hong_Kong`（独立市场，另见 §8）。
  - 因而所有大陆新城的"可行动近窗推荐"前置条件 = owner 扩展 `CITY_TZ` + 城市归一行。**广州除外（已在表内，读路径即通）**，这是排序中广州居首的核心依据之一。

---

## 2. 第一轮五城结论摘要（沿用，含必要修正）

> 完整证据见 `NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md`。本轮沿用其结论，无推翻；仅将证据状态对齐本报告四档词汇并补一处归纳。

| 城市 | 最高价值来源 | 证据/接入状态 | 本轮维持结论 |
|---|---|---|---|
| **广州** | 广州大剧院 `www.gzdjy.org` | VERIFIED / READY_FOR_IMPLEMENTATION（ASMX `searchV5` POST→JSON，枚举+音乐会分类过滤+逐场票价；piaowutong 共享后端门禁风险） | **下一座最值得正式建设**；唯一"来源现成 + 推荐读路径（CITY_TZ 已含广州）即通" |
| **香港** | 香港管弦乐团 HK Phil `hkphil.org` | VERIFIED / READY_FOR_IMPLEMENTATION（Gatsby 静态、76+ `/concert/{slug}`、字段全、无 anti-bot） | 第二优先；**需独立数据接入策略**（bilingual EN↔繁中 dedup、URBTIX 票务/反爬、时区 `Asia/Hong_Kong`、海外连通不稳配专门代理）；非新建爬虫运行时 |
| **天津** | 天津演艺网 `tjyy8.com` | VERIFIED / READY_FOR_IMPLEMENTATION（服务端 HTML，一个 Adapter 覆盖市属场馆矩阵；日期/时间/双价/售票状态全） | 后续候选 ①；具窗内可推荐价值 |
| **杭州** | 浙江音乐学院演出日历 `zjcm.edu.cn` | VERIFIED 站点 / RESEARCH_NEEDED（教育日历，高噪声） | 暂缓：官网面薄弱（HQPO/浙交不可达、杭州大剧院 Vue SPA） |
| **无锡** | 无锡交响乐团 `wuxisymphony.com` | VERIFIED / 技术 READY / 增量薄（REST JSON chanId=37 可采集，但 8-16 场/年轻团、30 天窗内约 2 场） | 持续观察；新厅/新团成熟后复评 |

**必要修正/加强（本轮新增跨切面结论，不推翻原报告）**：原报告已隐含但本轮需更明确——五城全部（除广州外）的"可行动推荐"均被 `CITY_TZ` 门禁挡住，需 owner 扩展作为立项前置。杭州"暂缓"与无锡"观察"在统一排序中同为**继续观察梯队**，但杭州证据比无锡更弱（无可证大规模源）。

---

## 3. 新增五城逐城调查

### 3.1 西安（Tier-2 明确扩展方向）

**真实供给**：有持续性专业古典，集中于单一运营方 **西安音乐厅 + 陕西大剧院**（联合品牌，官方邮箱 `@xianch.com`）。旗舰团 **XSO 西安交响乐团**（音乐总监张国勇、荣誉艺术总监谭盾；客座含 Argerich/郎朗/Buniatishvili/Carreras）在音乐厅开 **XSO 乐季**；场馆与国家大剧院联合制作（如莫扎特《费加罗的婚礼》），并承接国际巡演。已见未来数月的逐场供给（贝多芬钢协 杨洋×罗维、张国勇×齐柏斯坦、青年管弦乐巡演、科布林等）。噪声：同运营方混排话剧/音乐剧/舞剧，XSO 站带品牌/营销内容（"整活"/Cosplay/游戏联动）；西安音乐学院与一支业余"西安交响乐团"（xajxyt.cn，市政志愿者团）为高噪声低商业值。

**候选来源表**

| 机构 | 类型 | 官方链接(STATUS) | 内容 | 逐场可采集 | 接入状态 | 备注 |
|---|---|---|---|---|---|---|
| **西安音乐厅/陕西大剧院（联合运营）** | Venue + Promoter | `xianch.com`（**UNVERIFIED / DEFERRED 环境**） | 逐场节目/票价/购票（专业古典主入口） | 待国内网络验证后确认 | UNVERIFIED / DEFERRED（环境） | 逐场真实来源，但本环境持续 502/000/TLS 失败（疑中国侧 WAF），**须国内网络复核** |
| XSO 西安交响乐团 `xianso.org` | Ensemble | VERIFIED（title=西安交响乐团，ICP 陕ICP备16004817） | 品牌/乐季叙事/营销视频（Nuxt SSR） | **否**（无结构化逐场票务） | RESEARCH_NEEDED | 真实职业团身份可信，可用作 dedup/fid 交叉；无事件数据 |
| 陕西省交响乐团/陕西大剧院独立站 | （并入运营方） | `sxdjy.com`→"网站已到期" | — | — | REJECTED | 无独立域 |
| 西安音乐学院 | 补充/Conservatory | `xacom.edu.cn`（VERIFIED） | 校务新闻、艺术中心音乐会 | 否（非结构化） | DEFERRED | 教育性，商业值低 |
| 业余"西安交响乐团" `xajxyt.cn` | Ensemble（业余） | VERIFIED（ICP 陕ICP备2023001998） | 机构/新闻/剧照（2015-2023 陈旧） | 否 | REJECTED | 与职业 XSO 同名不同团，无逐场列表 |
| 有演出网/东方演出网/大麦/猫眼 | 补充（第三方聚合） | 部分可达 | 演出/资讯聚合 | 可作 Discovery 信号 | 补充 only | 不作古典供给计数 |
| 吴氏/KAJIMOTO | **NATIONAL** | （既有适配器） | 西安为巡演停靠 | 是 | NATIONAL（非地区源） | 不归西安地区 |

**可行性与维护**：西安真正的逐场数据承载在 `xianch.com`（西安音乐厅/陕西大剧院），本环境**环境不可达（非代码不可达）**，与 Chordins 已知的中国场馆票务 WAF 同类挑战。`xianso.org`（XSO）技术上易抓（Nuxt SSR 无反爬）但无逐场数据，仅作身份交叉。第三方聚合（有演出网等转载、大麦/猫眼）可低成本做 Discovery/身份信号，但仅补充。维护上 xianso.org 路由稳定但价值低；xianch.com 节奏/反爬未知，须国内侧探针后复评（疑微信/SPA/JS 重，需 headless+session）。

**增量价值**：真实且方向明确——XSO 乐季 + 大剧院歌剧/国际独奏 + 与国大联制，全国巡演常态停靠西安（enrich 全国巡演匹配）。但逐场采集被 xianch.com 不可达阻塞，**须国内网络探针**才能定论。西安 = 大陆城市（Asia/Shanghai），需 `CITY_TZ`+归一（owner 决策）。

**下一步值得验证**：①国内网络探针 `https://www.xianch.com/`（含 `http://` ）确认逐场列表结构/HTML vs SPA vs 微信/ICP；②可达后探 season 列表/日历/票务 JSON 端点；③`xianso.org/season` sitemap 复查；④第三方城市页作兜底 Discovery。

### 3.2 成都（Tier-3，确认实际供给与建源价值）

**真实供给**：锚点 = **成都交响乐团（cdsymphony.com）**，真实验证、可爬、静态 HTML（PHP 模板非 SPA）。有持续乐季（春之祭/无词指环/沃土/跨年音乐会/唐诗的回响）、年度区域节"蓉城之秋成都国际音乐季"，双主场（成都交响乐团音乐厅、成都城市音乐厅·音乐厅）。频率=专业乐团季密度（约每 1-2 周一档，当前见 6-12 月簇）。供给面窄——基本单一旗舰乐团，无第二个可独立确认的职业交响/室内/歌剧源。教育/群文噪音（四川音乐学院 学生音乐会、普及音乐会轨）为分离的噪声层。

**候选来源表**

| 机构 | 类型 | 官方链接(STATUS) | 内容 | 逐场可采集 | 接入状态 | 备注 |
|---|---|---|---|---|---|---|
| **成都交响乐团** | Ensemble | `cdsymphony.com`（VERIFIED，蜀ICP备2022008591） | 乐季/普及列表 + `/season/{id}.html` 详情（节目策划/时间/地点/场地） | 是（静态 HTML） | **READY_FOR_IMPLEMENTATION** | 锚点源 |
| 成都城市音乐厅 | Venue | UNVERIFIED（无独立官方节目站可证实） | 场馆实体（乐团主场） | 否 | RESEARCH_NEEDED | 走微信/大麦/猫眼；`chengducc.com`/`cdch.com.cn` 等均为非目标 |
| 四川交响乐团 | Ensemble | UNVERIFIED（`scsymphony.com`=停放；scyso\* 代理 502 无法定论） | 未证实官方域 | 未知 | RESEARCH_NEEDED | 真实职业团存在，独立官方站未证实 |
| 四川大剧院 | Venue | UNVERIFIED（多猜测域均非目标） | 歌剧/综合剧场 | 未知 | RESEARCH_NEEDED | 主入口疑走微信/猫眼 |
| 四川音乐学院（成都音乐厅） | 补充/Conservatory | `sccm.edu.cn`（VERIFIED，蜀ICP备05016678） | 校园新闻/学生音乐会混杂 | 概念上有，非商业货源 | REJECTED（商业爬） | 教育/群文噪音主导 |
| 蓉城之秋成都国际音乐季 | 政府/补充（节日） | 经乐团站见专场（PARTIALLY_VERIFIED） | 年度 9-10 月音乐季 | 片段式 | RESEARCH_NEEDED | 与乐团站重叠 |
| 大麦/猫眼 | Ticket（补充） | — | 成都古典零星 | 需平台 API/登录 | DEFERRED | 仅补充 |

**可行性与维护（成都交响乐团）**：静态 HTML、列表分页（`/allperform/` + `/allperform_{2..5}/`）、逐场详情 `/season/{id}.html`（节目策划/时间/地点/场地）。无 SPA/login/captcha/分页阻塞，rate-limit 低。三关注：①详情日期为 `M.DD.HH` **无年份**→ 未来/过去须靠列表顺序或新闻交叉锚定，否则 past-date 门无法可靠加；②**无结构化票价/票态**（电话购票 028-87515692），票态恒 UNKNOWN、窗内无价（呼应仓库"price-empty"语义）；③同列表混当前季+历史季，须 today 过滤。

**增量价值**：LOW-to-MEDIUM。几乎只有一个可爬专业源（成都交响乐团，月约数档），票价/票态结构缺失 + 年份歧义；无第二强地区源交叉 → dedup/候选丰富度远弱于京沪深广。最小接入=单 Adapter 把成都放上地图，但不会实质动覆盖率/KPI，且 CITY_TZ 未扩前几乎全部出不了推荐。

**下一步值得验证**：①`cdsymphony.com/allperform/` 与 `/season/552.html`（已 VERIFIED）→ 用 `/news/` 2026-2027 乐季公告锚定年份；②成都城市音乐厅/四川交响/四川大剧院正确域国内复核（.cn 域 502 为代理伪影非结论）。

### 3.3 南京（Tier-3）

**真实供给**：真实且成规模，高度集中于**单一旗舰场馆江苏大剧院（Jiangsu Centre for the Performing Arts）**（音乐厅/歌剧厅/戏剧厅/多功能厅/水滴影院）。2026-12 观测窗内在售 36 个项目，音乐厅纯西乐古典场次密集稳定：江苏交响乐团 2026 乐季闭幕（12-04 陈琳/匡俊宏）、沃格勒巴赫大提琴（12-05）、2027 新年音乐会系列（12-27 自办、12-30 BBC 威尔士交响、12-31 莫扎特室内乐跨年）、孔嘉宁钢独（2027-03-27）等；周末音乐会系列=教育性低商业场。噪声：同馆混民族乐团（民乐）/高清放映/戏剧歌剧厅，须过 CLASSIFIER。**南京艺术学院（conservatory）须严格区分商业演出 vs 校园教学**——学生/教学/毕业汇报场=教育属性、无票价无票务、商业值低（同浙江音乐学院 precedent），不计为可售古典供给。

**候选来源表**

| 机构 | 类型 | 官方链接(STATUS) | 内容 | 逐场可采集 | 接入状态 | 备注 |
|---|---|---|---|---|---|---|
| **江苏大剧院 JSCentre** | Venue（省属旗舰） | `jsartcentre.org` / `wap.jsartcentre.org`（VERIFIED，title=江苏大剧院） | 全演出季项目（日期/厅/名，36 在售） | 发现层=是（unauth JSON）；票态/票价=否直接 | **READY_WITH_CONCERNS** | 首选源；`guide/newOperasDetail` JSON 已验证 |
| 南京保利大剧院 | Venue（保利运营，南京地区馆） | 域 UNVERIFIED（`.polyt.cn` 及多猜测 000/404/502） | 演艺票务 | 否（SPA） | REJECTED（独立源） | 地区馆非全国源；经大麦/猫眼覆盖 |
| 南京市文化和旅游局 | 政府（补充） | `wlj.nanjing.gov.cn`（VERIFIED） | 文化新闻/执法（非逐场） | 否 | RESEARCH_NEEDED（补充） | 低采集价值 |
| 南京艺术学院 | 补充/Conservatory | `nua.edu.cn`（VERIFIED） | 校园演出日历（教学属性） | 部分是（非商业） | DEFERRED | 教学<>商业分离 |
| 江苏交响乐团 | Ensemble | 独立官方域均 000/无 | 乐季经江苏大剧院呈现 | 经江苏大剧院/大麦 | 不独立接入 | 乐季闭幕已在 JSCentre |
| 吴氏/KAJIMOTO | **NATIONAL** | （既有适配器，wu 城市正则已含南京） | 全国巡演一站 | 是 | NATIONAL | 非地区源 |
| 大麦/猫眼/麦座 | Ticket（补充） | 江苏大剧院详情=麦座 `jscpa.maitix.com` iframe（VERIFIED 200） | 逐场票价/票态 | 部分 | DEFERRED（补充） | 保利与江苏的逐场票态在此层 |

**可行性与维护（江苏大剧院，READY_WITH_CONCERNS）**：发现层已实测——unauth POST `guide/newOperasDetail`（pageNum/pageSize/type/date/location/operaName）→ 标准 PageHelper JSON，字段 project_id/project_name/location（厅）/项目整段日期/play_time，分页稳定（total 恒 36、hasNextPage 正确），无签名无浏览器；`guide/getAllClasses` 返回分类表（音乐会 62070、歌剧 62068）可过滤。**逐场票态/票价（CONCERN）**：在外链麦座/大麦白标 iframe + 独立 HaoConnect 签名票务 API（secret 嵌入 public JS 可逆向）→ 独立 Adapter 只能可靠给**项目级**（名称/日期区间/厅），票态/票价需额外逆向麦座或签名 API（同东艺 SHOAC 边界，可能恒 NEEDS_CHECK）。维护：共享票务/票务统后端族（damaiapi/麦座），存在与京沪同样的门禁/语义风险；无历史归档页，仅当前在售可枚。

**增量价值**：对 Chordins 全为真实净增量（南京零已接入地区源）。江苏大剧院单一旗舰 Adapter 覆盖南京绝大部分职业古典（江苏交响 + 国际独奏家 + 新年音乐季 + 本地室内乐），高产、供给持续、窗内可推荐价值真实；发现层 unauth JSON 易接入（类比 HK Phil 单源成规模）。限制：CITY_TZ 未扩前恒 NEEDS_REVIEW；票态须过麦座/签名 API 或接受项目级无票态。产出量级仅低于 广州大剧院/天津 tjyy8 类，无学习曲线陡点。

**下一步值得验证**：①`POST crmprod.jsartcentre.org:86/damaiapi/guide/newOperasDetail`（遍历 type=62070 音乐会过滤）统计窗内古典可推荐数；②麦座 iframe/HaoConnect 逐场票态是否需 JS/签名；③江苏交响/江苏演艺集团正确官方域公网复核；④南京保利官方域复核确认仍 SPA+captcha 后定 REJECTED。

### 3.4 武汉（Tier-3）

**真实供给**：持续专业古典，核心=双场馆**琴台艺术中心**（音乐厅+大剧院，同一运营主体=武汉琴台大剧院管理有限公司，保利51%+武汉天河影业49%，官方微博实名）。主场馆为**武汉爱乐乐团**（事业单位，乐季真实跨月：2026-2027 乐季 2026-09-12 开季于琴台音乐厅；2026 全年演出季含国内外名家/名团巡演）；琴台大剧院承办年度"琴台音乐节"（2026 第十五届，含罗大佑春龙交响夜等）。教育/群文噪音（武汉音乐学院、演艺集团歌舞杂项）为低值过滤层，非瓶颈。未来场次供给充足且持续。

**候选来源表**

| 机构 | 类型 | 官方链接(STATUS) | 内容 | 逐场可采集 | 接入状态 | 备注 |
|---|---|---|---|---|---|---|
| **武汉琴台音乐厅** | Venue | `qtconcerthall.polyt.cn`（VERIFIED） | Poly SPA 页 + JSON API `/platform-backend` | 是（需逆向渠道/鉴权参数） | **READY_WITH_CONCERNS** | 最高价值源；与爱乐共址；旧域 qintai.com.cn 已死 |
| **武汉琴台大剧院** | Venue | `whqtdjy.polyt.cn`（VERIFIED） | 同上 Poly SPA/API | 是（同源） | **READY_WITH_CONCERNS** | 与音乐厅共享后端，同主体 |
| 武汉爱乐乐团 | Ensemble | `whpo.cn`/`whpo.com.cn`（UNVERIFIED，502 无法证归属） | 官网疑似被 WAF/geo 拦 | 否独立页 | RESEARCH_NEEDED | 实际逐场经琴台/保利平台 |
| 湖北省演艺集团 | Promoter/Group | 域无法确认（UNVERIFIED） | 机构/企业动态 | 否 | REJECTED（现阶段） | 无逐场，管理湖北剧院+下属歌舞团 |
| 武汉音乐学院 | Venue/Education | `whcm.edu.cn`（VERIFIED） | 学院公告/艺术实践 | 弱 | DEFERRED | 商业值低 |
| 大麦 | Ticket（补充） | `damai.cn`（VERIFIED，搜索 redirect 需 H5/captcha） | 武汉古典票源聚合 | 是（补充） | DEFERRED（补充） | 与保利票务交叉 |
| 猫眼 | Ticket（补充） | `maoyan.com`（301→H5） | 同上 | 未验证 | REJECTED（现阶段） | 需 H5/API 逆向 |

**可行性与维护（琴台双场馆，Poly，主源）**：域名均已实抓证实=真实官方（Vue SPA 壳、`res.polyt.cn/thpc-web` 单页包），但底层 JSON API 同源 `/platform-backend` 可**无滑块**直接返回 JSON（CMS/theater/城市字典 端点 200 实测通过）→ 数据层可独立采集，与既有 SSO/SHOAC/thvendor 型适配器同构。关注：①`/good/search-products` 报"未查询到分销渠道"（code 1038）→ 需逆向 SPA `headers:E()` 渠道鉴权与渠道 ID/venue 作用域，才能取逐场节目+票价+票态；②SPA 购票挂阿里云/qcloud 滑块（captcha），只读走页面会受阻、须走 API 层；③音乐厅与大剧院是分开的 Poly 子域但共用同一后端合约 → 可建一个"Poly 武汉"适配器覆盖双场馆（类比 SHOAC 单适配器单 Discovery）。维护：polyt.cn 结构稳定（第三年）、日历=乐季制+全年演出季、频道化清晰。分类=数据层 READY_FOR_IMPLEMENTATION / 需 1 次 API 合约逆向 → 标 **READY_WITH_CONCERNS**。

**增量价值**：琴台音乐厅+大剧院+武汉爱乐乐季为武汉区域真正专业古典主力，逐场含日期/时间/厅/票价/售态（Poly API），全年演出季+琴台音乐节=高频未来场次，是京沪深广之外 Tier-3 中增量显著的一个。瓶颈不在供给而在：①保利 API 渠道参数逆向（一次性）；②CITY_TZ 加武汉+城市归一（owner 决策）。补齐即得可持续逐场武汉古典节目。

**下一步值得验证**：①`POST qtconcerthall.polyt.cn/platform-backend/good/search-products`（逆向渠道/venue 作用域参数后取逐场节目 JSON）；②`whqtdjy.polyt.cn` 同合约覆盖大剧院；③`res.polyt.cn/thpc-web/js/app.e0613ec1.js` 全 API 路径+headers 渠道函数 E()；④`damai.cn` 或 `whpo.cn/.com.cn` 公网复核武汉爱乐节季。

### 3.5 重庆（Tier-3）

**真实供给**：存在但低频、非结构化。核心**重庆交响乐团 与 重庆市歌剧院为同一单位**（院长/团长刘光宇，人民网重庆 2023-12-31 证实），产年度大型交响合唱新年音乐会（跨重庆人民大礼堂 12-29 + 重庆大剧院 12-30）、世界名曲音乐会、歌剧作品。另有重庆爱乐（民营）、重庆民族乐团、巡回交响（大剧院引进）。供给=「年度周期+巡演+社交渠道」模式，远非京沪式密集结构化古典日历。教育/群文/流行混入高；歌剧 vs 古典须诚实区分（歌剧院主体=歌剧=边际古典）。

**候选来源表**

| 机构 | 类型 | 官方链接(STATUS) | 内容 | 逐场可采集 | 接入状态 | 备注 |
|---|---|---|---|---|---|---|
| 重庆人民大礼堂 | Venue | `cqdlt.cn`（VERIFIED，渝ICP备18011313，title=重庆市人民大礼堂） | 纯机构站（无演出/日期/日程） | **否** | DEFERRED | 音乐会经大麦售票；无逐场 events |
| 重庆大剧院（江北，保利运营） | Venue | 无官方域（UNVERIFIED） | 演出在票务平台 | 经聚合器可 | DEFERRED（独立官方 Adapter 不可行） | 保利代管；官方无站=真实状态 |
| 重庆交响乐团/重庆市歌剧院（同一单位） | Ensemble | 无官方域（UNVERIFIED） | 仅新闻/社交 | 否 | REJECTED（独立源） | 演出经大麦 |
| 重庆1949大剧院 | Venue | `cq1949.net`（VERIFIED） | Vue SPA，单一红剧《1949》 | 否 | REJECTED | 单一剧目，非持续古典 |
| 施光南大剧院 | Venue | 无官方域（UNVERIFIED） | 演出在票务平台/news | 聚合器可 | DEFERRED | 2024 新开，有古典场次 |
| 重庆国泰艺术中心 | Venue | 无官方域（UNVERIFIED，仅抖音/微博） | 社交渠道 | 否 | REJECTED | 无站 |
| 重庆音乐学院 | 音乐教育 | 无 | 商业值低 | 否 | REJECTED | 无独立公办专业音乐学院系统 |
| 大麦（重庆） | Ticket（SUPPLEMENTARY） | `damai.cn`（PARTIALLY_VERIFIED，search ajax 触发 x5secdata 反爬） | 逐场 date/venue/program/price/票态 | 需浏览器自动化 | SUPPLEMENTARY 候选 | 与既有大麦经验一致：需 headless |
| 票牛/nisenlin/dahepiao/ypiao/猫眼 | Ticket（SUPPLEMENTARY） | 站级 200，场馆页多为 SPA/概要 | 部分逐场 | 部分 | SUPPLEMENTARY，低质 | 价值低于大麦 |

**可行性与维护**：**官方源结构性缺失**——重庆所有核心场馆/乐团"无官方可采集逐场演出站"；唯一官方域 cqdlt.cn（大礼堂）与 cq1949.net（1949）为机构/单剧展示，不含逐场古典日程。内容实际经微信/抖音/微博 + 票务平台。不存在可写的独立 HTML 官方 Adapter 前提。大麦（SUPPLEMENTARY、最现实逐场路径）search ajax 被 x5secdata 反爬拦 → 需 headless（Playwright 类），维护成本=反爬绕行+接口变动。

**增量价值**：重庆 Tier-3，真实古典供给存在但低频，无官方结构化源。近期增量价值**低**：即便接入，窗内（30 天）可推荐古典场次预计个位数，几乎全部需经 ticket SUPPLEMENTARY；独立区域官方 Adapter 不可行。现合理定位=「观望/预留城市槽位，大麦 SUPPLEMENTARY 为唯一可行路径，未来欧陆巡演在渝可经 national 捕获」。

**下一步值得验证**：①大麦重庆场馆/项目（需 headless，cityCode=500）；②大礼堂 cqdlt.cn（已确认无逐场）若未来增演出栏目再评估；③票牛施光南场馆页作补充对照；④吴氏/KAJIMOTO 若涉重庆大剧院巡演停点 → national 捕获，非区域源。

---

## 4. 十座内地城市横向比较（地区来源维度）

> 依据：地区来源的真实古典供给 + 推荐价值 + 接入成本（非仅技术难度）。全国来源不参与排序。

| 城市 | 供给 | 地区源质量 | 场次完整性 | 数据可获取 | 推荐适配 | 接入成本 | 维护性 | 综合断语 |
|---|---|---|---|---|---|---|---|---|
| **广州** | 高 | 高（大剧院 VERIFIED） | 高（票价/厅/分类） | 高（ASMX JSON） | **可行动（CITY_TZ 已含）** | 低-中（1 Adapter） | 中（共享后端门禁） | **READY，下一座** |
| **南京** | 高 | 高（江苏大剧院 VERIFIED） | 中（项目级，票态需逆向；节目单非结构化） | 高（unauth JSON 发现） | 高（CITY_TZ 前置） | 中 | 中-高 | **READY_WITH_CONCERNS，近期接入准备候选** |
| **武汉** | 高 | 高（琴台双场馆 VERIFIED） | 高（Poly API 全字段，待渠道逆向） | 高（`/platform-backend` JSON） | 高（CITY_TZ 前置） | 中-高（1 次 API 逆向） | 中-高（polyt 稳定） | **READY_WITH_CONCERNS，近期接入准备候选** |
| **西安** | 高（方向明确） | 中（xianch.com UNVERIFIED 环境阻塞；XSO 仅品牌） | 未知（逐场在 xianch.com 被阻断） | 未知（待国内探针） | 高（CITY_TZ 前置） | 中（取决探针） | 未知 | **RESEARCH_NEEDED（环境阻塞），待国内核验** |
| **天津** | 中高 | 高（天津演艺网 VERIFIED） | 高（日期/时间/双价/票态） | 高（服务端 HTML） | 高（CITY_TZ 前置） | 低 | 高 | **READY，后续候选 ①** |
| **成都** | 低-中 | 中（成都交响乐团 VERIFIED 唯一） | 中（无票价/票态、年份歧义） | 中（静态 HTML） | 低（CITY_TZ 前置 + 无价/无票态） | 低（单源） | 中 | **RESEARCH_NEEDED，单源弱** |
| **杭州** | 低 | 低（教育日历）+（不可达） | 低 | 低 | 低 | 低 | 低 | **暂缓（继续观察）** |
| **无锡** | 低-中（新团） | 中（锡交 VERIFIED REST） | 中（全字段但量薄） | 高（JSON） | 低-中（量薄） | 低 | 高 | **继续观察，待成熟** |
| **重庆** | 低（低频） | 低（无官方逐场源） | 低 | 低（仅大麦 headless） | 低 | 中（headless/反爬） | 低 | **暂缓/观望，预留槽位** |

**需区分的情形（任务书 §四）**：
- 城市市场价值高 + 官方数据入口较差 = **西安**（供给方向明确，但主入口 xianch.com 环境阻塞）。
- 技术入口容易 + 实际古典供给不足 = **无锡**（REST JSON 好抓，但 8-16 场/年轻团、量薄）。
- 来源质量高 + 单一机构覆盖有限 = **成都**（成都交响乐团源好，但仅一源、无第二交叉）。
- 多来源可互补形成城市级覆盖 = **南京**（江苏大剧院为主 + 大麦/麦座补票态）、**武汉**（Poly 双场馆一适配器足矣）、**天津**（tjyy8 + 政府 whly + 大麦）；**广州**（大剧院 + 既有 GSO/星海/Wu）。

---

## 5. 香港独立市场评估

香港不与内地城市的时区、语言、票务条件混谈（第一轮已详述，此处统一归纳）：
- **来源**：HK Phil（`hkphil.org`，VERIFIED，READY_FOR_IMPLEMENTATION）为明日之星核心源；LCSD/香港艺术节 READY_WITH_CONCERNS；URBTIX 为票务旁路（JS anti-bot）；其余（香港小交响 hksl / 香港中乐团 hkco / 西九）UNVERIFIED 或古典价值低。
- **独立策略结论**：需要独立数据接入策略——**语言（bilingual ENG↔繁中↔简体 去重）、票务（URBTIX/HK Ticketing 独立体系+反爬）、时区（`Asia/Hong_Kong` ≠ `Asia/Shanghai`）、海外连通（时通时断需专门代理/重试）**——但**不需要新建爬虫运行时**，只需"独立来源注册 + bilingual 匹配 + 香港票务/连通语义"的差异化处理。
- **排序位置**：香港供给规模大、增量高、无重复风险，但因独立策略+时区+连通投入，排在广州之后为**第二优先**。

---

## 6. 城市来源储备优先级建议

按"地区来源的真实古典供给 + 推荐价值 + 接入成本 + 可行动性"综合排序（可行动性含 CITY_TZ 门禁；广州因读路径已通居首）：

**A. 近期值得进入接入准备的城市（按序）**
1. **广州**（广州大剧院，唯一当前可行动；READY_FOR_IMPLEMENTATION）
2. **南京**（江苏大剧院，单旗舰源覆盖全城职业古典；READY_WITH_CONCERNS——票态须逆向，CITY_TZ 前置）
3. **武汉**（Poly 琴台双场馆一适配器；READY_WITH_CONCERNS——渠道逆向一次）
4. **天津**（天津演艺网，服务端易于实现；CITY_TZ 前置）
5. **香港**（HK Phil；独立策略前置，作为 A 梯队但独立立项）

> A 梯队内：广州立即可动；南京/武汉/天津/香港均需 owner 扩展 `CITY_TZ`(+城市归一；香港还须 `Asia/Hong_Kong`)作为推荐读路径前置。

**B. 有价值但应暂缓的城市**
- **西安**：方向明确、供给真实，但主入口 `xianch.com` 在本环境不可达——**先做国内网络探针确认逐场入口，再决定是否入 A**；XSO 乐季具国际巡演匹配价值。
- **成都**：仅成都交响乐团一源、无票价/票态、年份歧义，A 梯队之外；若只要"把成都放上地图"可单源接入，但推荐价值低。
- **无锡**：技术易、量薄，待新厅/新团成熟后复评。

**C. 继续观察即可的城市**
- **杭州**（官网面薄弱，无可证大规模源）、**重庆**（无官方逐场源，唯一路径=大麦 headless 补充，窗内可推荐个位数）。

---

## 7. 下一座城市的推荐及其证据

**推荐：广州（补广州大剧院）** — 与第一轮结论一致，无推翻。
证据链：
1. **来源现成且 VERIFIED**：`www.gzdjy.org / 3w.gzdjy.org`（title=广州大剧院官网），`MService.asmx/searchV5` POST→干净 JSON，发现层可枚举、可按音乐会分类（`1607_291102`）过滤，字段含日期/时间/场馆+厅/票价/分类；详情 `/piao/4/<id>.html`（200，约 35KB）含场次/选座/价格信息经 ASMX 异步。
2. **唯一"推荐读路径即通"**：广州在冻结 `CITY_TZ` 表内 → 大剧院事件建好即可产出 `INCLUDED` 窗内可售推荐，**无需等待 owner 扩表**（南京/武汉/天津/香港均需先扩表）。
3. **真实验证可落地**：P0 验证（searchV5 全量枚举 + 音乐会桶规模 + IsHistory=0 置未来 + 单节目 ASMX 逐场/票态）见第一轮 §7。
4. 明确边界：piaowutong 共享后端门禁风险（票态/价格语义须警惕，与既有 Anticket/SSO 同类）；programme/演奏者是否结构化未定（可能部分恒 NEEDS_CHECK）；与 GSO/星海/Wu 同场重叠须按可重复项提示（Chordins 历史无自动合并）。

---

## 8. 暂缓城市与重新启动调查的条件

| 城市 | 暂缓理由 | 重新启动条件（触发即可复评） |
|---|---|---|
| 杭州 | 官网面薄弱，唯一可及=教育日历，无大规模可售古典 | ①杭州爱乐（HQPO）或浙江交响正确官方域公网可达并含逐场；②杭州大剧院 SPA 出现可逆向的稳定 JSON/API 或服务端内容 |
| 重庆 | 无官方可采集逐场源，唯一路径=大麦 headless 低质补充 | ①重庆大剧院/交响乐团/歌剧院任一出现官方逐场站；②大连麦/猫眼逐场在渝稳定为"产品立项 + headless 反爬"可接受 |
| 无锡 | 新团新厅、量薄（8-16 场/年轻团） | 2026/27 乐季（新厅彻底成熟 + 国际巡演流入稳定）复评持续供给；周期性复跑 chanId=37 观察量级增长 |
| 西安 | 主入口 xianch.com 环境不可达（非代码） | 国内网络探针确认逐场入口结构后，西安即具备升 A 候选的条件 |
| 成都 | 单源（交响乐团）、无票/票态、年份歧义 | 成都城市音乐厅/四川交响任一官方逐场站证实，或产品接受"无价/无票态 + CITY_TZ 扩表"的单源价值 |

---

## 9. 尚未确认的关键问题（待核实清单）

1. **西安 xianch.com（音乐厅/陕西大剧院）逐场入口结构**——最大悬而未决项，直接决定西安是否入 A；须国内网络探针。
2. **广州大剧院 programme/演奏者是否结构化**（详情 ASMX 方法）——决定是否部分恒 NEEDS_CHECK。
3. **南京江苏大剧院 / 武汉琴台（Poly）票态/票价的逆向契约**（麦座 HaoConnect secret、Poly 渠道 `headers:E()` 参数）——均为一次性逆向，决定"项目级"还是"逐场票态级"。
4. **成都交响乐团年份锚定**（详情 `M.DD.HH` 无年份）——未来/过去过滤可靠性的前置。
5. **四城官方域公网复核**：成都城市音乐厅/四川交响、江苏交响/江苏演艺、南京保利、武汉爱乐（whpo.cn）、重庆各机构——本环境 502/000 多为代理伪影，非结论。
6. **香港独立方案细节**：URBTIX 反爬是否可解、HK Phil 全年 window 内场次数、bilingual 去重规则。
7. **CITY_TZ / 城市归一扩展的 owner 决策**——A 梯队（南京/武汉/天津/香港）推荐读路径前置，含香港 `Asia/Hong_Kong` 时区配置。

---

*本报告为只读储备决策依据；未对仓库代码/Adapter/Frozen Core/Runtime/M4/推荐规则/分类器/current_run.json/历史归档/Notion 作任何改动。第一轮五城报告（`NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md`）为前置证据基础，本轮不推翻、仅在统一框架下归纳与加强。*
