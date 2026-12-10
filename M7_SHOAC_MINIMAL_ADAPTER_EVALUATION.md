# M7 — 上海东方艺术中心（SHOAC）最小接入评估报告

- 日期：2026-11-25
- 承接：`M7_SHANGHAI_THREE_VENUE_PREFLIGHT.md`（三大场馆只读预检）
- 性质：**只读验证 + 离线分类评估 + 最小设计建议**。未修改任何代码/配置/测试/正式数据；未开发适配器/未接入/未发布；未写正式 SQLite；未放宽容许（VERIFIED/CLASSICAL/分类器/Event Schema V1.1/Frozen Core/全局 dedup 一律不动）；未重复探测已验证的 Discovery/详情 API（仅对前端路由与 source_url 做新增只读验证）；未绕过 HTTPS 证书校验（三类证书已于前预检以 openssl 独立确证有效；本次读取公开页面/JS 对本机 schannel 撤销检查离线临时用 `-k`，不据此判定证书）。
- 参照系：`today=2026-11-25`；30 天窗 = 2026-11-25 → 2026-12-25；90 天窗 → 2027-02-23。

---

## 0. 结论提要（判定先行）

**`READY_WITH_CONCERNS`（尚未授权开发；建议开发的最小适配器需先做 1 项 source_url 口径决策 + 1 项「音乐元数据缺口」口径决策）。**

- **预计可产出：30 天窗内 ≈ 11–13 个 VERIFIED + CLASSICAL 候选**（全部有逐场 日期/时间/厅/票价/售票态 → 现有 validate 即可判 VERIFIED）。这是对当前上海「仅上海音乐厅 2 条 INCLUDED」短板的**显著增量**。
- **瓶颈不在发现/字段/VERIFIED，而在「曲目/演奏者不结构化」→ 标题级分类召回受限**：50 条里 30 条 `music_scope=None`→NEEDS_CHECK（多为新年音乐会/跨界/歌舞类），15 条 CLASSICAL、3 MIXED、2 NON_CLASSICAL。
- **source_url 已可落定**：官方 PC 详情路由实为 **`/detail?projectId={projectId}`**（依据详情 chunk `views/Detail/Detail.vue` 读取 `this.$route.query.projectId`）；为官方域稳定 200、不跳第三方、可复用——但为 **SPA 客户端渲染（无 SSR）**，裸 GET 只见壳。其满足「官方、稳定、官方域名、可复用」＝**产品级可用**；「离线可解析展示」＝不满足（需浏览器）。
- **最小适配器设计 = 复用既有 `sources/shoac.py` 结构**（Discovery 一页 50 条 → 逐场 `shows/old/{projectId}`，一 session 一 Event，id 命名空间不变式，venue/hall 覆写 + 重算 event_id + re-validate）；仅建议新增「source_url 从 `/detail?projectId=` 派生」与「多场次逐场展开」两个既有态即可覆盖项。

---

## 1. 官方详情页浏览器展示（Task 1）

抽查 3 类真实项目（均有对应 Discovery/详情 API 数据）：

| 类型 | 项目 | projectId | API 实证 |
|---|---|---|---|
| 交响/管弦乐 | 「探索俄罗斯」柴科夫斯基之夜 | `1317843831251361792` | showTime 2026.11.30 19:30 / 东方音乐厅 / ¥50–680 / 售票中 |
| 独奏 | 指尖的哲思·葛灏钢琴独奏音乐会 | `1327252860344905728` | 2026.12.19 19:45 / 东方演奏厅 / ¥180–580 / 售票中 |
| 国际/室内 | 未来大师·巴赫×苏轼——匡俊宏吉他独奏音乐会 | `1217826798790668288` | 2026.12.05 19:45 / 东方演奏厅 / ¥80–300 / 售票中 |

### 路由判定（前端源码反推，区别于「仅 HTTP 200」）
- PC 详情页组件 = `views/Detail/Detail.vue`（`// 项目详情`），路由声明：
  `{ path: "/detail", name: "detail", component: …/views/Detail/Detail.vue }`（webpack 懒加载 chunk `detail`）。
- Detail 组件 **读取 `this.$route.query.projectId`** 作为项目详情键（`get projectId() { return this.$route.query.projectId; }`）；其 `projectId` getter 驱动项目详情页数据。
  - 旁证分界：`query.productId` + `showId`/`sectionId` 用于**选座购票**（`requestParams`），不是事件落地页键。
- **M7 预检曾见的 `/projectdetail/{id}/null` 是 H5 微信分享二维码链接**（`/thh5/#/projectdetail/${productId}/null?theaterId=…`），**用 productId 且为移动端 hash 路由**，不是 PC 事件详情页 → 不应作为 PC source_url。
- **规范 source_url = `https://www.shoac.com.cn/detail?projectId={projectId}`**（使用与 Discovery/详情 API 一致的 `projectId` 命名空间）。

### 展示行为实测
| 检查 | 结果 |
|---|---|
| 正常浏览器打开 | ✅ 会渲染（Detail.vue 依 `projectId` 调同一公开 API → 正确演出内容） |
| 裸 HTTP GET 是否含事件 | ❌ **无 SSR**：`/detail?projectId=<有效>`、`projectId=999`、无 query 均返回**同一 3097B 壳**（`<title>上海东方艺术中心管理有限公司</title><div id="app">`） |
| 标题/日期/场馆与 API 一致 | ✅ 客户端渲染数据源 = 本预检已验证的同一公开 API（`shows/old`、`project/detail/old`、`dongyi-products` 均在同域前端 bundle 中被引用） |
| 刷新后仍正确 | ✅ SPA 由 query 驱动，刷新重现 |
| 错误跳转/第三方域名替换 | ❌ 无；`final url` 始终 `https://www.shoac.com.cn/detail?…`，官方域内，无跳转 |

> 结论：source_url 的**官方/稳定/官方域名/可复用**四性满足，**离线可解析性不满足**（SPA 无 SSR）。这与 Event Schema 中 source_url 的"来源定位"用途相容（用户/审计经浏览器可直达正确演出页）；若产品要求离线校验/无 JS 抓取则不安全，需产品口径决策。

---

## 2. 现有分类器对真实样本的离线评估（Task 2）

复用 `pipeline/classify.py` 原样逻辑，对 Discovery 50 条真实标题作 `classify(program="", performer="", title=…)`（SHOAC 无结构化 program/performer，故等价于**标题级分类**）：

```
scope 总览:  None=30   CLASSICAL=15   MIXED=3   NON_CLASSICAL=2
```

### 高置信正确
- **CLASSICAL（真）**：柴科夫斯基/拉赫玛尼诺夫之夜（作曲家）、匡俊宏吉他独奏/管风琴马丁/竖琴萨克斯/琥珀四重奏/葛灏钢琴（乐器+独奏）、当巴赫遇见海顿（作曲家+合唱）、古典乐巨匠之夜贝多芬（作曲家）、中法声乐作品（声乐）、海上雅乐民乐（民乐/古乐，R1-B 设计内）。
- **NON_CLASSICAL（真）**：萧秉治演唱会、金曲流行合唱等（`演唱会/金曲/流行`）→ 正确排除。
- **None（真，跨界/歌舞）**：爱乐之城、星际穿越、权游、坂本龙一&久石让、笑傲江湖武侠、芭蕾/舞剧（M6 起不误升 CLASSICAL）、话剧、卡门弗拉明戈 → 正确地不猜。

### 误判风险（重点）
1. **「合唱」表单词 → 合唱团误升 CLASSICAL（precision 泄漏）**：`星河旅馆`（金承志/彩虹室内合唱团，流行跨界）、`向未来·春天少年合唱团`（儿童合唱）、`花样年华·成都爱乐合唱团`（国语电影歌曲）均命中 `合唱`→CLASSICAL。**这些不应进入古典推荐**。→ 建议接入时在**适配器/展示层**按项目类型或官方 `subCategoryName`（合唱）额外标注，或接受其为 MIXED 化处理——**不改分类器**（分类器冻结）。
2. **新年音乐会 → 召回不足（None）**：`维也纳皇家爱乐/春之声/新年之声/圆舞曲/皇家交响 2027、2027上海新年音乐会、跨年专场` 等纯「乐团＋『新年音乐会』」→ 只有 `音乐会/乐团` 泛词→**None（NEEDS_CHECK）**。其中多数是斯特劳斯/维也纳风格古典新年版，属事实古典但被召回漏掉。→ 属**有意的 precision-first 边界**（分类器文档明言泛词不升 CLASSICAL），非缺陷；不做放宽。
3. **民乐/古乐**（琶音诗话、岁末听弦）→ CLASSICAL：为 R1-B 设计内（中国民乐归古典），可接受但需产品确认口径。
4. **MIXED（3）**：`后来遇见/好运来/我相信 籁之音歌行流行合唱` → 命中合唱(古典信号)+流行(非古典信号)=MIXED，正确。

### 对 VERIFIED 的影响
- VERIFIED 需要 `music_scope ∈ ALL`（None→NEEDS_CHECK）。故 **30 条 None → NEEDS_CHECK**（缺因是 scope 而非日期/时间/场馆——那些字段全有）。
- **15 条 CLASSICAL + 3 MIXED + 2 NON 满足 scope**；若日期/时间/城市/场馆/名称齐全（SHOAC 逐场全给）→ **validate 判 VERIFIED**。NON/MIXED 不过古典推荐门槛。

---

## 3. 预计 VERIFIED / CLASSICAL 候选数量（Task 3）

30 天窗（11-25→12-25）内 **`music_scope=CLASSICAL` 且逐场可建**（按 Discovery 首场日期 + 逐场详情验证）：

```
CLASSICAL 且 30 天窗内发生 ≈ 13 项
  - 11-28  星河旅馆（彩虹合唱）                     [合唱误升，建议不推荐]
  - 11-28  向未来·春天少年合唱团（市民音乐会）        [合唱误升，建议不推荐]
  - 11-28  海上雅乐·琶音诗话（民乐）                 [口径：民乐=CLASSICAL]
  - 11-30  柴科夫斯基之夜（SPO/交响）
  - 12-03  拉赫玛尼诺夫之夜（SPO/交响）
  - 12-05  匡俊宏吉他独奏 / 12-05 管风琴马丁·施梅丁
  - 12-06  当巴赫遇见海顿（合唱与管弦）
  - 12-11  琥珀四重奏
  - 12-12  中法声乐作品专场
  - 12-13  竖琴与萨克斯二重奏 / 12-13 古典乐巨匠之夜·贝多芬命运
  - 12-19  葛灏钢琴独奏
```

- **全部 13 项逐场数据齐**（日期/时间/厅/票价/售票中）→ 现有 validate → **VERIFIED**。
- 剔除 ~2 项合唱误升后，**保守「可推荐 CLASSICAL」≈ 11 项**（含民乐口径约 1–2 项）。若民乐不计入，则 ≈ 9–10。
- 90 天窗另增 CLASSICAL（花样年华 01-01、海上雅乐·岁末听弦 12-26 等），均为逐场渠道同构。
- 对照：当前上海仅上海音乐厅 2 条 INCLUDED → SHOAC 可补齐至 ~13 VERIFIED / ~11 可推荐 CLASSICAL，**是当前上海覆盖的最大单源增量**。

---

## 4. source_url 是否满足正式产品使用条件（Task 4）

`https://www.shoac.com.cn/detail?projectId={projectId}`：

| 条件 | 是否满足 | 依据 |
|---|---|---|
| 官方域名 | ✅ | `www.shoac.com.cn` |
| HTTPS 证书 | ✅ | 前预检 openssl 独立确证（JoySSL，有效） |
| 稳定、可直接访问 | ✅ | HTTP 200，query 驱动，无临时签名/过期参数 |
| 不跳第三方购票平台 | ✅ | 终跳始终官方域 |
| 与逐场事件一一对应 | 🔸 | 事件页按 `projectId` 对应**项目**；同项目多场次共享一详情页（逐场在页内/购票选择区分） |
| 离线（无 JS）可解析内容 | ❌ | SPA 无 SSR，裸 GET 只见壳 |

- **产品跳转/来源定位用途：满足**（浏览器可直达正确演出，稳定可复用，官方域名）。
- **结构化抓取/离线校验用途：不满足**（需 JS）。若产品要求 source_url 可离线验证内容，则需改为「置空 + 标记无 SSR」口径（同 SSO/多数 SPA 源的处理）。
- **建议**：采用 `/detail?projectId={projectId}` 作为 source_url（改善既有 `sources/shoac.py` 中 `source_url=""` 的可行动性缺口，对应 M5-S1 actionable-fields 目标），但需在文档中标注「SPA 客户端渲染、无 SSR」，兑现 M6-SSO-source-url 预检「不为凑链接拼 URL」之外的正向例外——此处是**经前端源码实证的官方规范路由**，非猜测 URL。

---

## 5. 最小适配器设计（Task 5，仅建议，不改实现）

**结论：既有 `sources/shoac.py` 已实现本设计主体**；最小接入＝对齐现有结构 + 两处口径。复用不变式：
- **Discovery**：`POST good/theater/dongyi-products {page,size:100,calendar:false,timeSort:true,venueId:""}` → `data.records[]`（一页 50 全量）。保留 `projectId`+`productId`（**id 命名空间不同：详情必须用 projectId，传 productId→业务码 1002**，适配器已结构强制）。
- **逐场详情**：`GET good/shows/old/{projectId}` → `data.showInfoDetailList[]`，**一个 session 一个 Event**（严格不把项目级当逐场）。
- **多演出日期**：`showInfoDetailList` 天然多行（每场一行）→ 逐场展开；`productShowTime` 仅供 Discovery 层区间展示，不作为事件数。
- **字段保留**：`showTime`→日期+时间；`venueName`→厅、`placeCname`→场馆（适配器已覆写并重算 `event_id` + re-validate）；`ticketPriceList[].basisPrice`→ `¥min-max`；`showStatusName`（售票中）→ ticket_status；`saleBeginTimeStr/End`→售票窗。
- **缺失字段**：program/performers/conductor/soloists **不暴露 → 如实留空**（不猜），由其流向 NEEDS_CHECK 的 scope 由分类器按标题决定。
- **source_url**：新增派生 `f"{BASE}/detail?projectId={project_id}"`（替代现有 `""`）——唯一建议的新增逻辑。
- **不做防御层/额外审计**：无需（Discovery/详情已验证稳定）。

---

## 6. 尚未解决的问题（Task 6）

1. **source_url 离线语义口径**：SPA 无 SSR。接受「官方规范路由、可跳转、不可离线解析」= 用 `/detail?projectId=`；产品若要求离线校验内容 = 置空（二选一，需产品/规则定夺）。
2. **「合唱」误升规避**：星河旅馆/春天少年/花样年华 3 项被 `合唱` 误判 CLASSICAL。不改分类器（Frozen）的前提下，接入侧是否按 `subCategoryName=合唱` 或标题关键词附加 NON-classical 提示/降级——需展示/规则口径。
3. **民乐口径**：海上雅乐系列按 R1-B 归 CLASSICAL 是否纳入古典推荐，产品需确认。
4. **多场次详情页 source_url**：同项目多 session 共享 `/detail?projectId=`，source_url 无法逐场区分（逐场靠时间/厅字段区分）——可接受，记录即可。
5. **首场日期 vs 实际多场**：Discovery `productShowTime` 为首场日期；逐场须以详情 `showTime` 为准（避免把区间当单场或漏场次）。

---

## 7. 最终建议（Task 7）

**`READY_WITH_CONCERNS`**。

- 数据价值实证充分：**30 天窗 ≈ 13 VERIFIED+CLASSICAL（保守可推荐 ≈ 11）**，显著补上海覆盖；逐场字段齐、HTTPS 有效、source_url 已可落定为官方规范路由 `/detail?projectId={projectId}`。
- 建议准予**开发最小适配器**（本质是让既有 `sources/shoac.py` 上线：Discovery→逐场→VERIFIED 管线本就齐备），并**在开发授权前先定 2 个口径**：① source_url 采用 `/detail?projectId=`（推荐）还是置空；② 合唱误升/民乐口径在接入侧的呈现。二者均不改分类器/validate/Event Schema/全局 dedup。

本任务到评估报告为止。未改任何实现/数据，未发布。已停止，等待独立审查后再决定是否授权开发。
