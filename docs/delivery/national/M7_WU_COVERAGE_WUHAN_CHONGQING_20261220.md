# M7 阶段 3：武汉、重庆全国来源覆盖调查（重点 Wu Promotion）—— 只读

- **Date**: 2026-12-20（北京时间）
- **性质**: 只读调查；未写/改代码、未建 Adapter、未切指针
- **方法**: 真实 curl 抓取 Wu 官网首页 + `/en/news` 全索引 + 19 篇 article + KAJIMOTO 实时 schedule（2026-12-20）；证据存 `_phase3_wu/evidence/`（git 未跟踪）
- **结论**: **Wu Promotion 对武汉、重庆 → 维持现状 / 观察，无需开发**

---

## 一、覆盖矩阵

| 来源 | 武汉项目线索 | 武汉具体场次 | 重庆项目线索 | 重庆具体场次 | 当前Adapter能力 | 建议 |
|---|---|---|---|---|---|---|
| **Wu Promotion** | ✅ 发现项目线索（news_1447 Vogler 点名"Wuhan"为停靠城市，巡演窗 2026-12-03..14 已过） | ❌ 未发现（无武汉 venue/日期/票链；实测 adapter 对 1447 产出 0 event） | ❌ 未发现（全 19 篇+索引+首页 slider 零"chongqing/重庆"提及） | ❌ | 不足：城市表无武汉/重庆；1447 不在默认 news id 集 | 维持现状（零代码） |
| **KAJIMOTO** | ❌ | ❌（`CHINA_CITY_SET={上海,北京,香港}`） | ❌（实时 schedule 无重庆） | ❌ | 无两城 | 维持现状 |
| **武汉 whqt（既有 M4）** | 已进入 Event/推荐 | — | — | — | — | 无需 Wu |
| **重庆 cqdjy（既有 M4）** | — | — | — | 已进入 Event/推荐（21场/+1 INCLUDED） | — | 无需 Wu |

## 二、关键结论

1. **武汉**：Wu 唯一真实武汉信号 = news_1447（Vogler 大提琴中国巡演）明文列出 "Wuhan" 为停靠城市，但**无武汉 venue/日期/票链**（票链仅南京/广州/深圳/西安），巡演窗已过 → 无当前推荐增量。与 `M7_WUXI_AND_WU_PROMOTION_SOURCE_EXPANSION_202612` 既有判定一致。
2. **重庆**：Wu 全部实时材料 + KAJIMOTO 实时 schedule **零重庆**；重庆唯一真实官方逐场源 = cqdjy（已接入）。
3. **当前 Adapter 缺两类能力（对武汉）**：(a) 1447 不在默认 news id 集，默认 run 不拉取；(b) 即便处理，"Wuhan" 在城市 token/venue 表无映射 → 武汉停靠被静默丢弃。实测：`build_events_from_article(1447,...)` 返回 0 event。
4. **已核实非臆断**：直接核对实时官网全文（索引+19 篇+首页 slider 20 窗口），结论以真实页面为准，不把「无 fixture」当「无该城」。

## 三、若未来要捕获武汉（最小方案，只提不实现，低价值）

仅在 Owner 决定把 Wu 武汉「巡演城市」线索纳入时才需要，且属低价值（无 venue/日期 + 已过时）：
- **DISCOVERY_ONLY 最小方案**：在 `wu_project_lead.py` `_EXTRA_CITY_ZH` 加 `"wuhan":"武汉"`、`_EXTRA_STOP_VENUE` 加武汉 venue 锚（须先观察到真实武汉 ticket-link 锚，如琴台/保利 `*polyt.cn`），扩展 `_EXTRA_STOP_IN_CITY`/`_EXTRA_STOP_DAY_IN` 含 Wuhan → project-lead 层标 CITY_ANNOUNCED/STOP_CONFIRMED（仅线索，不建 Event）。**不建议加 `"chongqing"`**（无任何证据，加=臆造空参照）。

## 四、建议

- **无需开发**。Wu 对武汉/重庆无真实可落地的当前推荐增量；两城均已由第一方保利逐场源官覆盖。
- 武汉作为「Wu 武汉逐城停靠证据解析门槛观察项」，重庆维持「Wu 无覆盖」。
- 唯一必要的代码改进方向（与武汉/重庆无关）：**news_1445（Khatia 2026 取消公告）→ project-lead REGRESS/CLOSED 通道**，待 Owner 评估。

## 五、证据 URL（2026-12-20 实抓）

- Wu 首页（Tour slider 20 窗口）`http://wupromotion.com`
- Wu news 索引 `http://wupromotion.com/en/news`
- **news_1447 Vogler（点名武汉）** `http://wupromotion.com/en/news/1447-cellist-jan-voglers-first-large-scale-solo-recital-china-tour`
- news_1436 Gerstein / news_1437 Khatia / news_1445 Khatia 取消 / news_1449 Lisiecki / news_1448+1441 深圳 Verbier 2027 / news_1450 Eifman
- KAJIMOTO schedule `https://www.kajimotomusic.com/concerts/schedule/`

## 六、合规

只读调查：未改仓库任何代码/文档/正式数据/环境；未 push；仅新建 git 未跟踪的 `_phase3_wu/evidence/`。证据原始 HTML 已保存可复核。
