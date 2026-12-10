# M7 — Wu Promotion Case E：官方具体场次信息入口调查（只读）

- 日期：2026-11-27（只读调查；未改代码、未改 fixture、未发布；官方域低频 GET 采样取证，保存于 `_wu_case_e_evidence/`）

---

## A. 官方页面入口及其信息类型

吴氏策划（wupromotion.com /en）的官方 SSR 页面入口及各自信息类型：

| 官方入口 | 信息类型 | 是否含逐场(日期+场馆+城市) |
|---|---|---|
| 首页 Tour slider（`parse_homepage_windows` 已接） | 每个中国巡演 = **标题 + 日期区间**（如 "Jan Vogler China Tour" 2026-12-03..14） | 否（仅区间） |
| `/en/news` 索引 + `/en/news/{id}`（Case D 已接） | 巡演文章 = **日期区间 + 城市列表 + 外部购票链接 + 叙事**（部分文章含逐场，见 B） | **有的有、有的没有**（取决于文章正文） |
| `/en/great-china-tour/{cat}`（orchestra/piano-recital/great-pianists-series 等，**未接入**） | 历史巡演归档，每艺术家 **"Tour Dates: X - Y" 区间** + 简介（全为历史，如 2020/2024） | 否 |
| `/en/great-china-tour/all-artists`（**未接入**） | 历史艺术家档案页索引（`.../{id}-{slug}-{年}`，多为 2001-2025），**2026 新巡演艺术家（Vogler/Lisiecki/Gerstein/Khatia/Yuja 等）均未出现** | 否 |
| `/en/events/details/{id}-{slug}`（**未接入**） | 长期合作项目页（Wiener Phil 2017-2032、Berlin Phil 2022-2026、Great Pianists）— **叙事回顾**，逐场信息缺，仅部分含"区间+城市"回顾 | 否 |

结论：**吴氏官方不存在一个"逐场日程"专属页**。所有页面给未来中国巡演提供的信息粒度 = **日期区间 + 城市列表 + 叙事/外部购票链接**；逐场（每城对应明确日期+具体场馆）只在**个别新闻文章正文**里以 prose 形式给出（如 12 Cellists），且无统一结构。

## B. 未来中国具体场次证据（截止采集时点）

**核心诉求：<u>官方当前公布的未来中国巡演均无逐场结构化数据</u>。**

实证（官方文章正文）：
- **Jan Vogler**（news 1447，窗 2026-12-03..14）：文章 = "China tour **from Dec 3rd to 14th**, visiting **Shanghai, Nanjing, Wuhan, Guangzhou, Shenzhen, and Xi'an**" + 外部链接（damai/jsartcentre/星海音乐厅/szyyt/snpac）。**无任何** "on the N号 at VENUE" 逐场锚点。⚠️ 外部票务链接为逐城页，但属外部平台，且链接未绑到具体日——不能据以推逐场。
- **Jan Lisiecki**（窗 2026-12-05..16）：**仅 slider 区间**；news 索引 18 篇文章中无其文章，城市未公布。
- **Eifman**（窗 2026-11-29..12-21）：**仅 slider 区间**；news 索引无其文章，城市未公布。
- 其余窗内未来中国巡演（Gerstein/Khatia/Berlin Phil Quartet 等）在 `all-artists`/`events/details`/分类页中均**无 2026 逐场条目**（这些页是历史归档）。

**反例（证明能力）**：`news_1432`（12 Cellists，窗 2026-07）文章正文有真正逐场数据："visit Xinghai Concert Hall **on July 2nd**, ... Shanghai Oriental Art Center **on the 5th**, ... **8th and 9th at NCPA**"。适配器成功解析出 `广州/星海音乐厅/2026-07-02`、`上海/上海东方艺术中心/2026-07-05`（见 C）。

即：**能给出逐场的时候官方文章就给（12 Cellists）；对即将到来的 Jan Vogler/Lisiecki/Eifman，官方只给了区间+城市列表，逐场未公布。**

## C. 现有适配器是否遗漏

**不遗漏——解析能力已被实证，0 是官方数据缺失而非解析缺陷。**

- `extract_stop_events` 三形态（A 场馆锚日 / B Tour-Information 块 / permissive narrative）直接复用于 Case D 的 `build_events_from_article`。
- 实证：面对 12 Cellists 逐场正文，`extract_stop_events` 正确产出 2 个逐场候选（`2026-07-05 上海东方艺术中心`、`2026-07-02 星海音乐厅/广州`）。
- 面对 Jan Vogler（仅区间+城市列表+外部链接）：**输出 0**——正确，因为官方文章里就没有逐场 day/venue 锚点可提取；若据此按区间推逐日、按城市推场馆，即违反"不补造"护栏。
- 结论 C：**不是适配器遗漏，是官方对这三个即将到来的巡演尚未公布逐场。** 已扫描的 `/en/great-china-tour/*`、`/en/events/details/*` 也无逐场可补（见 A 表）。

## D. 最小改进建议

**当前无证据支撑任何能产出未来中国逐场 Event 的代码改动，建议保持现状。**
- 发现层已齐全（slider + `/en/news` + `/en/news/{id}`，Case D 已完成动态索引发现）。
- 解析层已齐全（三形态逐场抽取已实证有效）。
- 唯一"未接入"的官方页（`great-china-tour/*`、`events/details/*`）经采样证明**只给历史区间/叙事，无未来逐场**——接入它们**不会产生任何新增未来中国 Event**，属无效开发。
- 未来若官方在**文章正文给出逐场**（像 12 Cellists 那样），现有 `extract_stop_events` 会**自动**产出逐场 Event（无需改代码）——应把这一条设为观察点：对 Jan Vogler / Lisiecki / Eifman 的官方文章/索引做低频复检，一旦出现 "on the Nth at VENUE" 即自动成 Event。
- 约束内结论：**不新增代码、不猜日期场馆、不访问外部票务平台**。

## E. 是否值得继续投入开发

**判断：不值得为"发现/解析"继续投入开发；值得维持"低频观察 + 自动成 Event"的运行方式。**
- 吴氏作为 promoter 源的价值=国际艺术家中国巡演 +（有逐场时）program/场馆/票价与场馆源互证（类 SHOAC↔SPO）。
- 但当前三个即将到来的巡演官方未公布逐场 → 0 Event 为**如实正确**，非源无价值。
- 真正阻塞产出逐场 Event 的是**官方数据发布粒度（Case C 性质）**，不是 Chordins 侧能力。产品侧若需"线索"型呈现，需单独立项（事件语义须明确"区间+城市列表"如何承载），不在本 Case 范围。
- **建议**：保持 Case D/D 现状，把 Jan Vogler/Lisiecki/Eifman 的官方文章复检列为低频观察；不为其开辟新基建。

---

## 边界 / 已遵守约束
- 只读：未改 `wu_promotion.py`/`run_wu_promotion.py`/tests/fixtures/Frozen/推荐规则/Event V1.1。
- 官方域低频 GET 采样（5+1 页）取证，保存于 `_wu_case_e_evidence/`；**未访问任何外部票务/场馆平台**。
- 未根据城市列表推测日期/场馆；未重复 Case D 已解决的新闻索引发现；未做无必要 SHA。
- 判断均已"实证 vs 推断"区分：逐场能力=实证（12 Cellists），官方未公布逐场=实证（采样+3 巡演文章/索引），"官方未来会否公布逐场"=推断（观察点，不作事实）。
