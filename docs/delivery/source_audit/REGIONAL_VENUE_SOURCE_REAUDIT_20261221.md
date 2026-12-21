# 区域音乐厅来源历史问题复核（接管收口）

复核日期：2026-12-21（Asia/Shanghai）  
性质：只读来源调查与文档归档。未修改 Adapter、Event/Frozen Core、分类规则、来源注册表或生产数据。

## 1. 接管范围与恢复表

| 对象/工作包 | 接管时状态 | 找回证据 | 本次处置与状态 |
|---|---|---|---|
| CPO 19 卡场次漏检专项 | 已完成 | `../national/M7_FINAL_VERIFICATION_AND_FIELD_COMPLETENESS_20261220.md`、`../national/M7_CPO_FORMAL_PUBLISH_20261220.md` | 恢复并复核文档。无真实场次漏检；05-25、06-05 仍 NEEDS_CHECK。完成 |
| 中山公园音乐堂 + BSO | 已完成 | `../cities/beijing/M7_ZHONGSHAN_PARK_MUSIC_HALL_FINAL_VALIDATION.md`、`../cities/beijing/M7_BEIJING_ZHONGSHAN_MUSIC_HALL_INCREMENTAL_REASSESSMENT.md`、`../cities/beijing/M7_BSO_OFFICIAL_SCHEDULE_INCREMENTAL_VALIDATION.md` | 保留 OBSERVE / DISCOVERY_READY；按任务基线核实票务入口与三场样本。完成 |
| 大音文化 + 圣羽文化 | 已完成 | 用户交接基线（上一轮结果未另存仓库） | 保留 `dayinwenhua.com` REJECTED_DOMAIN（东莞大印文化，非目标主体）；`zgshengyu.com` NXDOMAIN、证据不足，DEFER。无法恢复的部分不冒充独立 Agent 原文。 |
| 杭州大剧院 | 已完成但总协调未回收 | `docs/reports/HANGZHOU_SOURCE_SURVEY.md`、`docs/verification/HANGZHOU_ZJSO_SOURCE_RECONNAISSANCE_20261215.md` | 恢复结论：其 Vue SPA/API 受 403，未见稳定独立逐场出口；大麦等是销售/授权渠道，不登记为官方来源。低 Adapter 价值。完成 |
| 广州保利 | 原 Agent 未返回 | `.p0_gzpoly_tmp/` 现存抓取材料；本次补查保利票务与主体证据 | `polyt.cn` 是可发现候选，但不等于广州保利官方身份或已验证完整匿名契约；官方运营主体/官方渠道绑定仍缺强证据。OBSERVE |
| 北京天桥盛世 | 子 Agent 403 失败 | `_tq_investigate/` 抓取材料；公开官网和集团资料 | 确认主体、场馆及官网；有逐场票务发现入口，古典净增量待逐场与生产去重。DISCOVERY_READY |
| 上海东方艺术中心 | 子 Agent 403 失败 | 生产 30 源输入含 `shoac.ndjson`；本次复核官网和第三方线索 | 官方列表可读且生产已接入；场厅要保留区分。已有覆盖，无新增 Adapter。 |
| 上海大剧院 | 子 Agent 403 失败 | 本次复核官网公开页；历史接口 1125 状态按交接记录 | 首页/资讯可访问并展示 2026-27 演出季；旧接口业务繁忙不能解释为域名错误。需谨慎用公开页面交叉验证。 |
| 上海大歌剧院 | 子 Agent 403 失败 | 本次复核官网入口与市政府/运营方公开信息 | 运营主体明确，官方小程序/售票入口已上线；两域名是否同一技术/运营系统尚未证实。 |

上一轮 Agent 已不在当前协作运行列表，无法读取其私有会话或未落盘输出。仅把可见仓库文件、临时证据目录和用户交接中明确给出的结果作为恢复材料；缺少的部分按对象定向补查。

## 2. 仓库与生产基线

- 仓库：`C:\Users\98593\Documents\Chordins\chordin_event_crawler`，分支 `master`。
- 执行前实读 HEAD 与 `origin/master` 均为 `8ed5a195895a100e657e9868dbe23e43fe62aed4`。
- 实读 `M4_S3_CURRENT/current_run.json` 指向 `20261221-064830-618013`，生成时间 `2026-12-21T06:48:30Z`；`inputs/` 中 30 个来源 NDJSON。
- `docs/README.md` 原指针信息落后于当前生产指针（仍写 20261220 delivery），本次据实修正。
- 工作树另有 `.p0_gzpoly_tmp/`、`_hzvenue/`、`_tq_investigate/` 及两份无关杭州未跟踪文档。它们是已有未跟踪材料，未改动、未删除、未暂存。

## 3. 来源逐项结论

### 3.1 中山公园音乐堂

**状态：OBSERVE。** 交接基线确认北京保利体系关系，`fcchbj.com` 为官网但访问 403；`fcchbj.polyt.cn` 为保利票务入口，SPA/JSON API 可达。匿名逐场数据契约、分页稳定性与独占净增量均未证明，不应建设独立 Adapter。`polyt.cn` 值得作为保利场馆群统一技术研究方向，但不得由平台共用推导每家相同 API 契约。

### 3.2 北京交响乐团（BSO）

**状态：DISCOVERY_READY。** `ccbso.com` 是真实官方站（交接证据含 ICP/CONAC）；JSP 服务端活动页直接给出逐场数据，不依赖 SPA。已核实样本：2027-01-02 人民大会堂新年音乐会、2027-01-09 北京艺术中心《海雾与风暴》、2027-01-23 人民大会堂新春音乐会。人民大会堂两场对当前 BMH/NCPA/CNSO/CPO/anticket 集合有潜在场馆增量；本次未取得逐场生产精确匹配表，故不宣称最终净新增数。进入 Adapter 候选前应补做逐条 canonical 去重与详情字段核验。

### 3.3 大音文化与圣羽文化

- **大音文化：REJECTED_DOMAIN。** `dayinwenhua.com` 对应东莞“大印文化”演讲口才培训业务，属于同音错配，不是目标音乐主办机构。
- **圣羽文化：DEFER。** `zgshengyu.com` 当前 NXDOMAIN；没有足够公网证据建立目标主体身份。新主体线索出现前不继续投入。

### 3.4 CPO 19 张季节卡片

**结论：没有真实场次漏检。** 既有逐场核验覆盖 19 张：6 张过去场次由日期门正确过滤；11 张进入推荐处理；2 张（2026-05-25「成立27周年」、2027-06-05「古典正青春」）因 `music_scope=None` 留在 `NEEDS_CHECK`。后者是全局 CLASSICAL 边界证据不足，不是场次发现失败。当前 CPO 正式发布报告记录了 12 张具体 CLASSICAL 场次中 11 张进入推荐，其中 2 张进入当时窗口。05-25 与 06-05 需要 Owner 对分类边界作决策；本次不改 Frozen Core 或词表。

### 3.5 广州保利大剧院

**状态：OBSERVE。** 历史 `.p0_gzpoly_tmp/` 留有对 `gzpoly.com`、`polyt.cn` 的页面/API 抓取。`gzpoly.com` 当前材料呈现的是保利地产/保利品牌相关网页线索，不足以证明其为广州保利大剧院的官方发布站；HTTP 可达不能确立主体归属。不能将 `polytheatre.com` 直接当作广州场馆官网：其公开公司材料指向北京保利剧院管理有限公司这一全国运营体系，而不是广州场馆专属发布身份。

广州保利大剧院实际运营主体与其自有官方域名，本轮未找到足以闭合证据链的一手材料。保利票务 `polyt.cn` 的 SPA 与店铺/城市 JSON 可达，具有进一步发现能力；然而匿名列表的分页、字段语义、场馆 ID 与广州保利的官方绑定、未来古典场次完整性尚未形成可复现契约。它应作为多城市保利研究方向，不应据此把广州来源直接判为 ADAPTER_CANDIDATE。

当前广州正式来源 GZDJY、GSO、星海音乐厅已构成生产覆盖。本轮没有可靠的一手未来古典场次样本及可核实的同场去重证据，净新增记为**未证实**，而非零。官方微信公众号/小程序也未在本轮确认。重新评估条件：保利集团/场馆官方渠道明确链接对应店铺或小程序，并能匿名稳定获得逐场列表及详情后，再与 GZDJY/GSO/星海逐条去重。

### 3.6 北京天桥盛世 / 天桥艺术中心

**状态：DISCOVERY_READY。** 北京天桥盛世集团官网 `bjtqss.com` 明确北京天桥盛世剧院管理有限公司负责北京天桥艺术中心运营；官方购票站 `home.tqpac.com` 明示公司名、地址、购票热线及特约代理渠道。历史候选域 `tqss.com.cn`、`tianqiao-art.com` 未被本次证据链确认是正式官方入口；不要把搜索/备案候选直接当作来源。

官方购票站有“首页/演出购票”逐场入口，公开可识别未来演出；但稳定匿名批量接口、详情字段及覆盖完整性未在本次验证。集团/官方演出页面常含音乐剧和舞台演出，不能把标题中的“音乐会”自动判作 CLASSICAL。北京现有 BMH/NCPA/CNSO/CPO/MH/anticket 对外部场馆演出覆盖不全，故天桥场馆理论上有独立场馆增量，但本轮未形成未来古典样本与逐场去重清单。建议先做低成本定向观察，满足古典样本与稳定发现契约后再进入 Adapter 候选。

### 3.7 上海东方艺术中心

**状态：生产已覆盖；保留交叉验证价值。** 官方站 `shoac.com.cn` 可展示逐场日期、标题、场馆节目，2026/27 秋冬季持续更新。生产基线已有 `shoac.ndjson`，因此不应再次计为新来源净增。需保留东方音乐厅、东方歌剧厅、东方演奏厅的厅级区分。上海乐历、LocalHub 可作补充线索，LocalHub 当前可见场次，但第三方更新时效与官方完整性不同，不替代官网。官网详情 SPA 空壳不等于无 Discovery API；本轮未重验其接口完整性。

### 3.8 上海大剧院

**状态：OFFICIAL_CONFIRMED；交叉验证优先。** `shgtheatre.com` 官方首页可读并公布 2026-27 演出季与近期资讯。此前 `listScheduleByDate` 返回“1125 业务系统繁忙”属于接口业务错误，不是域名错误，也不能单独证明排期消失。当前生产基线已含 `leyou.ndjson`、`anticket.ndjson` 等上海聚合输入；本轮未证实大剧院官方公开接口比生产覆盖多出净新增。可用官方首页/资讯核验场馆和日期，暂不建议重复建设 Adapter。

### 3.9 上海大歌剧院

**状态：OFFICIAL_CONFIRMED，DISCOVERY_READY。** `shanghaigrandoperahouse.com/zh/` 与 `sgoh.com` 两个入口均指向上海大歌剧院品牌体系，但本轮证据不足以确认二者共用后台/API；工程上应分别验证。上海大歌剧院管理有限公司为运营主体，上海市政府公开信息确认其演出活动与官方小程序；2026-12-19 市级报道列出 2026 年末至 2027-02-20 的官方档期，含 12-31 上海交响乐团新年音乐会。该样本与生产 `sso`（上海交响乐团）可能同场，不能计为净新增；需要与 `leyou/anticket` 及其他上海输入按日期、标题、场馆逐场去重。厅级维度需按红厅、申厅、镜厅保留。公开官方发现面存在，但匿名稳定逐场 API/完整字段契约尚未验证，优先交叉验证。

### 3.10 杭州大剧院

**状态：DEFER（场馆来源）；杭州来源建设由乐团来源承载。** 既有调查记录其官网为 Vue SPA，API 返回 403，未发现稳定独立逐场排期出口。大麦等第三方票务仅能作为授权售票/发现线索，不能登记成官方来源。杭州生产现有 HPO、ZJSO 等乐团来源；HPO 在杭州大剧院演出的场次应由乐团官方排期承载，ZJSO 有自身结构化官网日程。独立剧院 Adapter 的边际价值目前较低。

## 4. 生产覆盖、优先级与 Owner 决策

| 优先级 | 对象 | 推荐动作 | 净增量判断 |
|---|---|---|---|
| 1 | BSO | 详情字段核验 + 与当前 30 源逐场去重；通过后进入 Adapter 候选 | 人民大会堂样本有潜力，尚未量化 |
| 2 | 天桥艺术中心 | 观察官方购票列表稳定性，确认至少一条未来古典场次并去重 | 未证实，非零结论不可推出 |
| 3 | 上海大歌剧院 | 对官方小程序/两域名的公开日程做独立契约与去重核验 | 12-31 样本可能已被 SSO/聚合源覆盖 |
| 4 | 广州保利 | 先闭合运营主体—官方渠道—店铺 ID 证据链，再研究 polyt.cn | 未证实；不得以 200 状态判官方 |
| 5 | 上海大剧院 | 官方页面交叉验证；接口恢复后再核契约 | 生产已有上海聚合源，独立净增未证实 |
| 6 | 东方艺术中心 | 维持现有生产源及厅级字段；仅作补漏对照 | 已生产覆盖 |
| 低 | 杭州大剧院、大音文化、圣羽文化、中山公园音乐堂 | 按对应 DEFER/REJECTED_DOMAIN/OBSERVE 条件处理 | 无已证实净新增 |

Owner 需决策：CPO 05-25 与 06-05 是否符合全局 CLASSICAL 边界。未决期间保持 NEEDS_CHECK；本次不动分类规则。其他来源的净新增数需等逐场 canonical 去重完成，不用第三方列表或接口失败推算零新增。

## 5. 证据索引

仓库内既有证据：

- `../national/M7_FINAL_VERIFICATION_AND_FIELD_COMPLETENESS_20261220.md` 与 `../national/M7_CPO_FORMAL_PUBLISH_20261220.md`：CPO 19 卡、两个 NEEDS_CHECK、正式发布结果。
- `../cities/beijing/M7_ZHONGSHAN_PARK_MUSIC_HALL_FINAL_VALIDATION.md` 与 `../cities/beijing/M7_BSO_OFFICIAL_SCHEDULE_INCREMENTAL_VALIDATION.md`：中山与 BSO 历史复核。
- `../../reports/HANGZHOU_SOURCE_SURVEY.md`、`../../verification/HANGZHOU_ZJSO_SOURCE_RECONNAISSANCE_20261215.md`：杭州来源恢复。
- `.p0_gzpoly_tmp/`、`_tq_investigate/`、`_hzvenue/`：既有未跟踪抓取材料，仅作为本机恢复证据，未纳入 Git；后续人员不可依赖其永久存在。

本次在线核对入口：

- 天桥盛世主体与运营关系：[天桥盛世集团业务介绍](https://www.bjtqss.com/Home/business/view)、[天桥艺术中心购票官网](https://home.tqpac.com/)。
- 东方艺术中心：[官方演出入口](https://www.shoac.com.cn/)、[上海市文旅局 2026/27 秋冬演出季报道](https://whlyj.sh.gov.cn/gqfc/20260928/5422da150fe4413ead5706a4db13d16e.html)。
- 上海大剧院：[官方首页及 2026-27 演出季公告](https://www.shgtheatre.com/shtheatre/index.html)。
- 上海大歌剧院：[上海市政府 2026-12-19 跨年档报道](https://www.shanghai.gov.cn/nw4411/20261219/ce990453019748de90efdad0683a968c.html)、[上海市政府关于官方小程序上线与开票的报道](https://www.shanghai.gov.cn/nw4411/20260729/7f53023624b04f3888c9d3d4ac60cbd0.html)。
- 保利集团主体背景：[保利剧院公司社会责任报告](https://www.polytheatre.com/uploads/1/file/public/202504/20250408161820_v1dgwokkuv.pdf)。该报告只能证明全国运营公司背景，不证明 `gzpoly.com` 或 `polyt.cn` 对广州场馆的专属官方绑定。

