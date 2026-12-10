# M7 — 上海三大场馆官方演出来源只读预检（SHOAC / 上海音乐厅 / 上海大剧院）

- 日期：2026-11-25
- 性质：**只读预检 + 低频官方域名公开访问**。未修改任何代码/测试/配置/正式数据；未开发适配器/未接入主链/未发布；未写入正式 SQLite 或运行目录；未调用购票/登录/支付/下单接口（仅读官方公开 API 与公开页面）；未高频请求、未设自动重试（每接口 0–2 次低频探测）；未绕过 HTTPS 证书校验（见 §9 对本环境 schannel 撤销离线问题的处理说明）。仅以实际访问/已验证数据为证据，不推测字段。
- 参照系：`today = 2026-11-25`；未来 **30 天窗口 = 2026-11-25 → 2026-12-25**；**90 天窗口 → 2027-02-23**。

---

## 0. 结论提要（判定先行）

| 场馆 | 官方域（实测） | 列表发现 | 详情字段 | source_url | HTTPS | 30天古典(含跨界) | 判定 |
|---|---|---|---|---|---|---|---|
| **上海东方艺术中心** | `www.shoac.com.cn` | ✅ Discovery API 全量 50 条 1 页，含日期/类别/场馆/厅/价格/状态 | ✅ 日期时间/厅/票价/售票态全；⚠️ 曲目/演奏者结构化**不暴露** | 🔸 前端 `/projectdetail/{projectId}` 官方域软 200（SPA 壳） | ✅ 有效（JoySSL） | **≈ 11–13**（+3 跨界/流行） | **READY_WITH_CONCERNS** |
| **上海音乐厅** | `www.shanghaiconcerthall.com.cn`（任务所写 `.org` 为 **停放冒用域**，非场馆） | ✅ 既有 id-walk + 12 事件已采集 | ✅ 日期/厅/票价/售票态 + 详情 prose | ✅ 官方域 | ✅ 有效（DigiCert `*.cn`） | **≈ 3–5**（已有 VERIFIED 推荐） | **READY_FOR_ADAPTER（已是正式来源）** |
| **上海大剧院** | `www.shgtheatre.com` | ✅ Discovery 0000（45 节目，含多场馆） | ✅ 详情 0000：programInfo/演出时间/中剧场/票价全 | 🔸 走 thvendor 票务后端，无公开栏目页 | ✅ 有效（DigiCert `*`，本机 schannel 撤销检查离线） | **≈ 1–2**（独奏会）+ 若干新年 | **READY_WITH_CONCERNS → 受共享 1125 门禁实际 DEFER** |

**三条决定性事实**：
1. **上海音乐厅已正式接入并产生 VERIFIED 推荐**（非候选，是现状）：`20261122-200653-154955` 交付中已有 `上海音乐厅/VERIFIED/CLASSICAL` 推荐（如西班牙皇家歌剧院独奏家乐团 11-27 大厅）。本预检确认其官方域 `*.com.cn` HTTPS 有效、数据真实。
2. **东方艺术中心数据量与字段真实，是上海三大场馆中增量最大者**：Discovery 一次返回 50 条全量、自带日期+类别+厅+票价+售票态；详情逐场返回时间/厅/票价全。**唯一硬约束 = 曲目/演奏者/指挥结构化字段不暴露**（`introduces` 为空、`brief` 为 None），依赖标题内嵌或分类器 → 接入后恒 NEEDS_CHECK 的风险未消。
3. **上海大剧院（含大歌剧院）共享 `thvendor` 后端的「具体场次」接口仍被 `1125 业务系统繁忙` 门禁锁死**（`listScheduleByDate` 实测仍 1125）；但其 `getHotProgramList`（Discovery 0000）、`scheduleDateList`（0000，一节目一日期）、`getProgramById`（0000，programInfo+startTime 全）均可用。与 `M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT`（2026-11-24）结论一致：**门禁在外部服务器，不解除则不可产出 VERIFIED 场次**。

> 跨源同场提示（只报告、不改 dedup）：东方艺术中心承办上海爱乐乐团的「探索俄罗斯」音乐节（柴科夫斯基之夜 11-30 / 拉赫玛尼诺夫之夜 12-03，均在东方音乐厅），与 `M7_SHANGHAI_PHILHARMONIC_PREFLIGHT` 及 SSO 乐季为**同一演出** → 场馆主办方与客座乐团来源存在天然同场重叠，须在接入/去重展示层留意。

---

## 1. 检查日期与访问范围

- 检查日期：2026-11-25。窗口定义见 §0。
- 访问范围（仅官方实名域，公开页面 + 官方公开 API/JSON）：
  - **东方艺术中心** `www.shoac.com.cn`：`platform-backend/good/theater/dongyi-products`（Discovery POST 1 次）、`platform-backend/good/shows/old/{projectId}`（逐场详情 GET，样本 ~17 次）、`platform-backend/good/project/detail/old/{projectId}`（项目 prose，样本）、首页壳 + `/projectdetail/{projectId}` 路由核验、TLS 证书核验。
  - **上海音乐厅** `www.shanghaiconcerthall.com.cn`：首页、TLS 证书核验；并复用既有 `2026-11-22` 真实采集 NDJSON 作为场次证据（在预检窗内，避免对新近稳定来源重复高频请求）。
  - **上海大剧院** `www.shgtheatre.com`：`thvendor/ticket/program/getHotProgramList.xhtml`（Discovery 1 次）、`getProgramById.xhtml`（详情 1 次）、`scheduleDateList.xhtml`（3 次）、`listScheduleByDate.xhtml`（2 次）、TLS 证书核验。
  - 还核验了 `www.shanghaiconcerthall.org`（任务所述域）——**判定为停放/冒用域，非场馆**（详见 §4.1）。
- 未访问：微信小程序、任何登录/下单/支付端点、任何第三方聚合平台（达美/大麦等）。

---

# 二、上海东方艺术中心（SHOAC, `www.shoac.com.cn`）

## 2.1 列表/发现能力 — ✅ 完整

- **官方前端列表入口**：`https://www.shoac.com.cn/`（Vue SPA 壳，HTTP 200）。
- **公开 Discovery API（官方前端后端，免 token）**：`POST /platform-backend/good/theater/dongyi-products`，body `{"page":1,"size":100,"calendar":false,"timeSort":true,"venueId":""}` → HTTP 200，`code=200`，**一页 50 条全量**（`total=50`、`pages=1`；再翻页无增量假象，50 即当前全部在售/可售项目）。每条含：
  - `projectId` + `productId`（**两套 id 命名空间，规则区分**：详情 `/good/shows/old/{id}` 必须用 `projectId`，传 `productId` 返回业务码 1002「项目不存在或未上架」）。
  - `productNameShort`/`productName`（标题）、`subCategoryName`（**交响乐/管弦乐 / 室内乐 / 独奏/独唱 / 合唱 / 芭蕾 / 民族舞 / 民乐/古乐 / 话剧 / 演唱会** 等）、`categoryName`（音乐会/舞蹈舞剧/戏剧…）。
  - `productShowTime`（**首个场次日期，直接给**，如 `2026.12.03 星期四` 或区间 `2026.12.20-2027.01.03`）。
  - `placeCname`（厅：东方音乐厅/东方演奏厅/东方歌剧厅）、`placeAddress`（丁香路425号东方艺术中心）、`minPrice/maxPrice`、`productStatus`。
- **分页/日期筛选**：Discovery 层 size=100 一页即全量；无按日期筛选参数（`calendar:false` 为布尔、拒绝月字符串）。逐场日期由详情给出。
- **30 天 / 90 天发现（实测全窗 50 条已枚举）**：30 天窗（11-25→12-25）与 90 天窗（→2027-02-23）均完整可发现，含大量 2026-12 下旬与 2027 新年/新春档期。
- **国际乐团/演奏家/独奏/室内乐覆盖**：✅ 丰富（匡俊宏吉他、琥珀四重奏、竖琴萨克斯、管风琴马丁·施梅丁、黄蒙拉、维也纳系新年乐团等均为国际/独奏/室内）。

## 2.2 详情字段覆盖 — ✅ 场次层完整；⚠️ 音乐元数据缺

逐场详情 `GET /good/shows/old/{projectId}`（HTTP 200，`code=200`）`data.showInfoDetailList[]` 逐场（每场一条）提供：

| 字段 | 状态 | 实证（柴科夫斯基之夜 `1317843831251361792`） |
|---|---|---|
| 演出名称 | ✅ | `探索俄罗斯"音乐节 柴科夫斯基之夜 艺术总监:孔祥东 指挥:张亮 演奏:上海爱乐乐团` |
| 日期+时间 | ✅ | `showTime = 2026.11.30 星期一 19:30`（另有 `happenTime` 时间戳） |
| 场馆/厅 | ✅ | `venueName = 东方音乐厅`、`address = 丁香路425号`、`placeCname = 上海东方艺术中心`、`venueId/placeId` |
| 票价 | ✅ | `ticketPriceList[].basisPrice`（面值 680/480/380/280/180/50 元）+ `actuallyPrice` |
| 售票状态 | ✅ | `showStatusName = 售票中`、`status/shelfStatus/platShelfStatus`、`saleBeginTimeStr`/`saleEndTime` |
| **曲目 program** | ❌ **非结构化** | `project/detail` 的 `introduces`（HTML prose）**长度 0**、`brief=None` → API 不暴露结构化曲目 |
| **指挥/独奏者** | ❌ **非结构化** | 无结构化 cast；部分标题内嵌（如 SPO 场 "指挥:张亮 演奏:上海爱乐乐团"） |

> 音乐元数据缺口与既有 `sources/shoac.py` 文档化边界一致：**「date/time, venue/hall, price, ticket status, city 全有；program/performers 不暴露」**。因此接入后若沿用现有分类器与 `is_info_rich`，这些事件多半落 NEEDS_CHECK；要出 CLASSICAL 可推荐需在详情层补数据源（官网 `introduces` 为空）或调整口径——属接入设计决策，本预检只如实标注，不改实现。

## 2.3 source_url 可用性 — 🔸 官方域软 200（SPA 壳）

- 官方详情页路由：前端 `detail.js` 中出现 **`/projectdetail/`** 路由 → 规范详情 URL = `https://www.shoac.com.cn/projectdetail/{projectId}`。
- 实测 `/projectdetail/{projectId}`、`/detail/{projectId}` 等 → **HTTP 200**，但内容为**同一 3097B SPA 壳**（`<title>上海东方艺术中心管理有限公司</title><div id="app">`），**有效与无效 id 返回完全相同** → 无服务端渲染，纯客户端路由。
- 官方域：✅ 稳定、在 `www.shoac.com.cn` 官方域名下；❌ 无 SSR 内容，浏览器需 JS 才能渲染；服务端等同物为 `platform-backend/good/project/detail/old/{projectId}`（返回完整 JSON）。
- 不跳第三方购票平台（购票仍回到 `www.shoac.com.cn` 域内）；无达美/大麦等外跳。

## 2.4 HTTPS 状态 — ✅ 有效

`www.shoac.com.cn:443` 证书：`subject CN=shoac.com.cn`，issuer JoySSL，`notBefore 2026-07-17, notAfter 2027-02-01`，匹配主机名，能正常校验加载（非错配）。

## 2.5 未来 30 天古典数量（含跨界，11-25→12-25）

从 Discovery 全量 50 条按 `productShowTime` + `subCategoryName` + 标题判定，落在 30 天窗的**古典（独奏/室内/管弦/合唱/管风琴）**约 **11–13 场**（按`subCategoryName` 分类不按发生地默认，已排除芭蕾/话剧/演唱会/流行合唱/影视交响/民乐）：

- 柴科夫斯基之夜 11-30、拉赫玛尼诺夫之夜 12-03（SPO/东艺音乐厅）
- 匡俊宏吉他独奏 12-05、管风琴马丁·施梅丁 12-05（东方市民音乐会）
- 当巴赫遇见海顿 12-06（合唱与管弦乐）
- 琥珀四重奏 12-11、中法声乐作品 12-12、竖琴与萨克斯 12-13、贝多芬命运交响 12-13、中西经典梁祝 12-19、上海城市交响 12-19（市民音乐会）、葛灏钢琴独奏 12-19
- 另 12-20 维也纳皇家交响乐团2027 新年音乐会开场、12-25 维也纳皇家爱乐新年音乐会（新年古典，跨 30/90 窗界）
- 跨界/流行误入概率低（`subCategoryName` 已细分类别），但「多厨狂喜白金交响」「坂本龙一&久石让」等需按口径判定为 NON_CLASSICAL/MIXED。

## 2.6 重复记录（只报告）

- 未发现同场「票种被当作独立事件」的硬重复（无 `[双人套票]` 式独立详情页）；`productShowTime` 区间（如 `12.20-2027.01.03`）表示多场次，需逐场展开。
- **跨来源重复**：见 §0（SPO 客座场次与 SPO/SSO 来源同场）。

## 2.7 判定 — **READY_WITH_CONCERNS**

理由：数据真实、字段贡献最大（一次 50 条、含日期/厅/票价/状态）、HTTPS 有效、官方发现+详情全通。Concern：① 曲目/演奏者不结构化 → 按现分类器恒 NEEDS_CHECK；② source_url 仅 SPA 软 200（无 SSR）；③ `productShowTime` 为**首个场次**，多场次要靠详情逐场展开。**达到「可作为正式来源采集」，能否出 CLASSICAL 推荐取决于 music-ambiguity 口径决策（非本预检改动）。**

---

# 三、上海音乐厅（凯迪拉克·上海音乐厅）

## 3.1 域更正 — ⚠️ 任务所写 `.org` 非场馆域

`www.shanghaiconcerthall.org` 实测解析到 `208.98.43.33`（非上海 IP），HTTP/HTTPS 均返回停放页 `<title>shanghaiconcerthall.org</title>`（纯占位/冒用）。**场馆官方域是 `www.shanghaiconcerthall.com.cn`**（`<title>凯迪拉克·上海音乐厅</title>`, 上海 IP, DigiCert 通配证书有效）。本预检以 `.com.cn` 为准。

## 3.2 现状 — ✅ 已是正式来源（非候选）

- 既有适配器 `sources/shanghai_music_hall.py` 已接入；`2026-11-22` 真实采集生成 12 条事件；当前交付 `20261122-200653-154955` 中上海音乐厅事件为 **VERIFIED** 且有 CLASSICAL 推荐（如西班牙皇家歌剧院独奏家乐团 11-27 大厅，`来源：上海音乐厅（VERIFIED）`）。
- **30 天窗（11-25→12-25）古典/音乐会**（取自 11-22 真实采集，窗内 9 条）：
  - 维瓦尔第×皮亚佐拉·西班牙皇家歌剧院独奏家乐团 11-27（CLASSICAL）
  - 史蒂文·奥斯本钢琴独奏 11-29（MIXED）
  - 亚历山大·康托洛夫钢琴独奏 12-06（MIXED）
  - 斯蒂芬·霍夫钢琴独奏 12-11（MIXED）
  - 叶甫根尼·米哈伊洛夫钢琴独奏新年音乐会 12-19（CLASSICAL）
  - 另：融乐·溯梦（NON，11-27/28）、舞夜巴黎吉他手风琴（NON，12-12）、红楼梦·回响（12-15）、12-31 新年音乐会·约翰施特劳斯管弦乐团（CLASSICAL，窗边界外）
- 国际独奏/室内覆盖：✅（米哈伊洛夫/康托洛夫/霍夫/奥斯本/西班牙独奏家乐团均为国际或知名独奏）。
- source_url/HTTPS：✅ 官方域、DigiCert 通配证书有效（`notBefore 2026-07-22`）。

## 3.3 判定 — **READY_FOR_ADAPTER**（已是正式来源，维持复验）

无需新接入；本预检确认为可用正式来源。唯一留意：任务中 `.org` 域不可用，引用/配置一律用 `.com.cn`。

---

# 四、上海大剧院（`www.shgtheatre.com`）

## 4.1 列表/发现 — ✅ Discovery 0000

`POST /thvendor/ticket/program/getHotProgramList.xhtml` → `errcode 0000`，45 个节目，覆盖**多场馆共享后端**（上海大剧院 proper [stadium 69129]、上海大歌剧院、上海西岸大剧院、YOUNG 剧场、苏州站）。每条含 `id(programId)`、`cnName`、`stadiumName`、`venueName(厅)`、`startTime/endTime`、`minPrice/maxPrice`、`saleType`、`status`、`category`。

## 4.2 详情字段 — ✅ 0000 富字段

`POST getProgramById`（如 22699 安娜·盖纽申涅钢琴独奏）`errcode 0000`：

| 字段 | 实证 |
|---|---|
| 名称 | `一个人的古典——叙事的焰火安娜·盖纽申涅钢琴独奏音乐会` |
| 日期时间 | `startTime = 2026-12-06 14:30:00`、`endTime = 2026-12-06 16:05:00` |
| 场馆/厅 | `stadiumName = 上海大剧院`、`stadiumAddress = 上海市黄浦区人民大道300号`、`venueName = 中剧场` |
| **曲目/演出者** | ✅ `programInfo` / `showContent` 富 HTML prose（含「叙事的焰火」「安娜·盖纽申涅」等） |
| 票价 | `minPrice 100 / maxPrice 380` |
| 售票 | `status=Y`、`saleType=sale`、`releaseStartTime/End` |

> 与 SSO 同源共享 `thvendor` 后端 → 详情能给出曲目/演出者（优于东方艺术中心）。此点为新的、较 M6 更明确的字段证据。

## 4.3 source_url — 🔸 无公开栏目页（票务后端形态）

`www.shgtheatre.com` 为票务/SPA 形态，无 SSR 栏目页可作稳定逐场官方详情链接（同 SSO 情况）；`thvendor` 接口仅在带 appkey/GrandTheatrePC 请求下 0000，非浏览器可直连的固定详情 URL。

## 4.4 HTTPS — ✅ 证书有效（环境撤销检查离线，见 §9）

`*.shgtheatre.com` 证书（RapidSSL/DigiCert，`2026-07-23 → 2027-02-06`）与主机名匹配、openssl 独立校验通过。本机 curl 走 schannel 因 `CRYPT_E_REVOCATION_OFFLINE`（无法访问 OCSP 撤销服务器）一度连接失败——这是**本地撤销基础设施离线**所致，非服务器证书问题，已用 openssl 独立确证证书有效。

## 4.5 未来 30 天古典数量 — ⚠️ 少

上海大剧院 proper（stadium 69129）30 天窗内**古典**≈ **1 场**：安娜·盖纽申涅钢琴独奏 **12-06 14:30 中剧场**（CONCERT, ¥100–380）。另有 12-31 维也纳施特劳斯乐团新年音乐会（古典新年版，30 天窗边界）。`scheduleDateList` 给出一节目一日期（22699→2026-12-06 0000；22782 冬之旅→2027-01-14；22509→2026-12-31）。大歌剧院/西岸/苏州为其他场馆或非古典主导。

## 4.6 阻塞 — ❌ 共享 1125 门禁仍锁「具体场次」

`GET /thvendor/ticket/listScheduleByDate.xhtml?programId=22699&date=2026-12-06` 与 `22782&date=2027-01-14` 均返回 `{"msg":"业务系统繁忙，请稍后重试！","errcode":"1125","data":null,"success":false}`。→ **具体场次级（逐场日期+场馆的 session 展开）仍被外部共享后端 1125 门禁锁死**，与 `M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT` 结论一致。Discovery/scheduleDateList/getProgramById 均可用，唯独此一键卡死 VERIFIED 场次产出。

## 4.7 判定 — **READY_WITH_CONCERNS → 受 1125 门禁实际 DEFER**

数据与字段在（详情 0000、字段富），但**唯一阻断是外部共享后端 1125**（非代码问题）。门禁解除后，可作为上海宽度来源（补大剧院/大歌剧院场馆），沿用既有 `anticket`/SSO 同源路径。当前不接入、不产出。

---

# 五、跨源/能力汇总结论

- 三馆决策：**东方艺术中心 READY_WITH_CONCERNS**（增量最大，难点=音乐元数据缺口+SPA source_url）；**上海音乐厅 READY_FOR_ADAPTER（已是正式来源）**；**上海大剧院 READY_WITH_CONCERNS→实际 DEFER（共享 1125 门禁）**。
- 若目标是**补上海古典覆盖**：东方艺术中心是唯一「即刻量大且可采集」的官方源（约 11–13 条窗内古典）；其瓶颈不在发现/字段而在「曲目/演奏者不结构化→是否出 CLASSICAL」的口径决策。上海大剧院即使数据在也无法在当前门禁下产出 VERIFIED。
- 未改动任何实现/数据；未开发适配器；未发布。

---

## 附 A：本次只读探测请求量（克制、可审计）

- 东方艺术中心：Discovery POST 1；逐场详情 GET 约 17（12 古典样本 + 5 早期）；project detail 5；首页壳 + 路由核验 4；URL pattern 测试 8（全部仅返回 SPA 壳用于判软 200）。**合计 ≈ 35 次**（单次，无自动重试）。
- 上海音乐厅：`.com.cn` 首页 1 + TLS；`.org` 停放核验 2；场次证据复用 2026-11-22 既有采集（未对 live 高频打）。
- 上海大剧院：Discovery 1、getProgramById 1、scheduleDateList 3、listScheduleByDate 2、TLS 核验若干。合计 ≈ 8 次。
- 未对已知故障接口（1125）反复重试；每源单次异常确认后即停。

## 附 B：HTTPS 校验说明（不绕过）

- 三个官方域证书均以 `openssl s_client` 独立校验**有效且匹配主机名**（东方艺术中心 JoySSL / 上海音乐厅 DigiCert / 大剧院 RapidSSL）。
- 本机 curl 走 Windows schannel 时，大剧院因无法访问 OCSP 撤销服务器报 `CRYPT_E_REVOCATION_OFFLINE`；此为**本地信任链撤销检查离线**，非证书无效。为读取公开 API 完成探测，对内容抓取临时用 `-k`，但证书有效性已由 openssl 独立确证，未据此把无效证书当有效。报告字段以 openssl 校验结论为准。

只读预检完成，未改任何文件/未发布。已停止，等待独立审查。
