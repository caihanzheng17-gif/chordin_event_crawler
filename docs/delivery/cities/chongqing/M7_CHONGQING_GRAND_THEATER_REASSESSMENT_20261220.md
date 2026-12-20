# M7-CQD-R 重庆大剧院来源复核与客观性修正（历史结论证伪）

- **Date**: 2026-12-20（北京时间）
- **任务**: M7-CQD-R —— 重庆最重要本地核心剧院（重庆大剧院）官方来源复核
- **性质**: 复核 + 证伪历史结论 + 已正式发布（见 `M7_CHONGQING_GRAND_THEATER_FORMAL_PUBLISH_20261220.md`）
- **证据方法**: 真实网络抓取（curl 带 UA + 公开 HTTP header），证据标注【实】= 当日真实抓取

---

## 〇、复核对象与结论

历史调查 `docs/reports/CHONGQING_SOURCE_SURVEY.md`（2026-12-16）对**重庆大剧院**的核心判断为：

> 「重庆大剧院（江北，保利代管）：排期走公众号 + 大麦；`cqdjy` 疑似停放页 → 无结构化独立站」

并由此把重庆整体定为「**暂缓/观望**」，头部出口认定为**重庆市文旅委演出行政许可公示**（项目级、无钟点）。

**本轮（2026-12-20）实证证伪上述判断**：`cqdjy.polyt.cn` 是**正常运行**的保利 thpc-web 站点，
与无锡 `wxdjy`、武汉 `whqt` 完全同构；通过官方公开 JSON 接口（带公开 `Channel: theatre_pc` 头 +
`City-Code: 500100`）即可发现**重庆大剧院真实在售逐场排期**（日期 + 开演钟点 + 场馆/分剧场）。
重庆大剧院自身即存在**优于文旅委审批公示的官方逐场源**，无需降级到项目级审批线索。

## 一、实测证据链（2026-12-20）

### 1.1 站点身份：cqdjy.polyt.cn 为正常保利 thpc-web 站点【实】

- `GET https://cqdjy.polyt.cn/` → **HTTP 200**，返回 thpc-web SPA 壳（`<div id="app"></div>` + 引用
  `https://res.polyt.cn/thpc-web/js/app.e0613ec1.js` 共享包）【实】
- 历史调查据此空 `#app` 壳判"疑似停放页"——**误判根因**：这是 Vue 客户端渲染壳，不是停站点。
- 共享包 `app.e0613ec1.js` 明文字符串 `Channel:"theatre_pc"`【实】（公开常量，非签名非逆向）

### 1.2 发现层：floor-bill-board（公开 JSON，City-Code:500100）【实】

- `GET https://cqdjy.polyt.cn/platform-backend/good/floor-bill-board`
  （头：`Channel: theatre_pc`, `Flagship-Store: true`, `City-Code: 500100`）→ **HTTP 200 + code 200 JSON**
- 返回重庆多场馆榜单；`placeCname=重庆大剧院`（venueId=107）产品 **11 个唯一**（大剧场/中剧场/小剧场/户外广场）。
- 其余重庆小运营场馆（鬼混剧场/初五实验/81黑匣子/雾都戏酒）**不是**重庆大剧院第一方古典供给，需过滤。

### 1.3 详情层：good/shows/{productId} 逐场真实排期【实】

- `GET .../good/shows/{productId}` 逐产品详情 → `showInfoDetailList[]`，每场含：
  - `showTime`：`2027.01.20 星期三 19:30` —— **完整绝对日期 + 墙钟开演时间**
  - `placeCname`=重庆大剧院、`venueName`=分剧场、`address`=完整地址、`showStatusName`=票态标签
- 本次 11 个唯一产品共 **21 场**逐场真实排期，全部带开演钟点。

### 1.4 关键样本（真实 / 窗口 today=2026-12-20）

| productId | 标题 | 开演时间 | 分剧场 | 冻结 classify | recommendable |
|---|---|---|---|---|---|
| 10088600 | 维也纳之声交响乐团访华23周年纪念专场 | 2027-01-01 19:30 | 大剧场 | None（NEEDS_CHECK） | 否 |
| 9740000 | 《爱·永恒》理查德·克莱德曼钢琴音乐会 | 2026-12-28 19:30 | 大剧场 | CLASSICAL+VERIFIED | **是（INCLUDED，跨界标记）** |
| 10227700 | 2027马克西姆“边界II”古典跨界钢琴演奏会 | 2027-01-20 19:30 | 大剧场 | CLASSICAL+VERIFIED | 是（窗内仅，OUTSIDE_WINDOW） |
| 10091500 | 音乐剧《破墙》镜框版 | 01-15/16 19:30 | 大剧场 | NON_CLASSICAL | 否 |

## 二、为什么历史调查漏掉了这个入口（诚实归因）

1. **时间差**：历史调查（2026-12-16）发生在武汉琴台确认公开 `Channel: theatre_pc` 头（2026-12-20）
   **之前**。después 阶段尚未掌握该入口参数，因此重庆调查从未尝试 `platform-backend` API。
2. **表面误判**：只抓裸 HTML 看到空 `#app` 即认为"停放页/无结构化站"，未意识到是客户端渲染壳。
3. **结论固化**：储备地图与审批来源优先级使调查更关注政务审批，未深挖保利第一方票务后端。

**教训**：同源系（保利 `polyt.cn` platform-backend）是**跨城市可复用**的公开逐场链；对"停放页"须先验证
是否客户端渲染壳再下结论。

## 三、隔离验证（与生产对照）

- 隔离 M4（27 源 = 26 源基线 `20261220-010631-408865` + cqdjy，today=2026-12-20）：
  958 obs / 213 recommendable / INCLUDED 75。
- **非重庆 211 行逐字段（event_id/status/date/ticket 等）差异 0** —— 零回归成立。
- 无 run_id 冲突；cross_source_fid_groups=10 与基线一致。
- 详见正式发布报告。

## 四、结论与后续

- 重庆大剧院 `cqdjy` **满足官方逐场发现标准**（稳定、公开、可维护、真实钟点），**已正式接入并发布**。
- 诚实边界：当前窗内推荐净增 **+1 INCLUDED（克莱德曼，跨界标记）**；真实维也纳之声交响会被冻结
  分类器判 NEEDS_CHECK（词表覆盖局限，非本轮可修）。
- 重庆/武汉官方审批来源调查、吴氏全国覆盖、宁波/贵阳/温州新城市调查按既定阶段继续推进。

**相关文档**：`docs/reports/CHONGQING_SOURCE_SURVEY.md`（历史，本报告为修正）、
`docs/delivery/cities/chongqing/M7_CHONGQING_GRAND_THEATER_FORMAL_PUBLISH_20261220.md`（正式发布）、
`docs/delivery/cities/wuhan/M7_WUHAN_QINTAI_REASSESSMENT_20261220.md`（同构武汉修正）。
