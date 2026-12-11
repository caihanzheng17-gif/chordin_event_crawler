# M6 地区推荐数据质量评估：问题闭环与证据补全

- 复核基准：正式交付 `20261201-201121-900717`（`current_run.json` 指针，**未修改**）
- 复核日期：2026-12-02（项目时区）
- 性质：只读定向复核，针对 `M6_REGION_RECOMMENDATION_DATA_QUALITY_EVALUATION.md` 遗留问题（统计差额、来源分类、NCPA 详情补全可行性）。
- 边界：不改代码 / Frozen Core / 来源 Adapter / 推荐规则 / 身份规则 / dedup / 正式指针 / 历史归档 / Notion；不发布新交付；不扩展为新地区调查。

---

## 1. 本次复核范围与基准

| 项 | 基准 |
|---|---|
| 正式指针 | `current_run.json` → `20261201-201121-900717`（复核前后未变） |
| 证据文件 | `M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv`、`m4_s3_manifest.json`、`inputs/*.ndjson` |
| 来源代码 | `chordin_event_crawler/sources/ncpa.py`（openapi/wticket 链） |
| 参考报告 | `M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT.md`、`M7_NCPA_DETAIL_IDENTITY_LINKAGE_REPORT.md`、`M7_BEIJING_CORE_DELIVERY_FIELD_GAP_REVIEW.md`、`M7_VERBIER_RUNTIME_M4_INTEGRATION.md` |
| 复核动作 | 只读统计（CSV/NDJSON）+ 少量低频只读 GET 探针（NCPA 栏目页、日历 feed、历史 ycxm 逐场 URL、wticket 商品页、openapi session 接口） |

复核未重做全量来源审计；网络探针仅用于核实 NCPA 详情补全可行性，频率极低、只读、未触碰购票/下单流程。

---

## 2. 来源分类修正

按 Chordins 分类轴（全国 / 地区 / 补充）复核并修正原报告：

| 来源 | 原报告归类 | 复核归类 | 依据 |
|---|---|---|---|
| Wu Promotion | 全国来源 | **全国来源**（不变） | 多城巡演/新闻/推广，非驻场单一地区 |
| KAJIMOTO | 全国来源 | **全国来源**（不变） | 代理艺术家跨城巡演 |
| **Verbier Festival Shenzhen** | 补充来源（原归入"补充"段） | **深圳地区来源**（修正） | 演出实为深圳驻场（深圳音乐厅 / 安托山公共文化中心，2027-02-09~18 27 场）；`M7_VERBIER_RUNTIME_M4_INTEGRATION.md` 明确 city=深圳。将其单列为"补充"混淆了分类轴 |
| CNSO / CPO / NCPA / 北京音乐厅 | 北京地区来源 | 北京地区来源（不变） | 实际演出在北京 |
| SHOAC / LeYou / 上海音乐厅 / Anticket | 上海地区来源 | 上海地区来源（不变） | 实际演出在上海（Anticket 为多场馆票务，但当前贡献均在上海） |
| SZYYT / SZSO / SZBO | 深圳地区来源 | 深圳地区来源（不变） | 实际演出在深圳 |

**关键身份区隔（任务强调）**：
- **Wu Promotion ≠ Verbier Festival Shenzhen。** Wu 是"公告/新闻/链接发现层"（`run_wu_promotion.py`），Verbier 是"深圳专站逐场采集"（独立 `run_verbier_festival.py`，source=`verbier_festival`，来源 URL 为其专站）。二者是**两个不同的来源身份**（`M7_VERBIER_RUNTIME_M4_INTEGRATION.md` §4），不能合并计源。
- 本报告加上（首份评估）亦未把它们算成一个来源；但原报告把 Verbier 放进"补充来源"段是分类错误，现修正为**深圳地区来源**。
- 补充来源本意即"票务/详情等补充渠道"（如 Anticket 聚合票务），与地区/全国是不同轴；把深圳驻场音乐节归入该轴不成立。

修正后，三个地区的来源归属与当前交付贡献如下（含量）：
- 北京地区：NCPA、北京音乐厅、CNSO、CPO（NEEDS_CHECK）
- 上海地区：SHOAC、LeYou(meet-in-shanghai)、上海音乐厅、Anticket
- 深圳地区：SZYYT、SZSO、SZBO、**Verbier Festival Shenzhen**（NEEDS_CHECK）
- 全国：Wu Promotion、KAJIMOTO

> 注：本部分只改分类口径，**未改变实际来源架构**（无代码、无 run、无输入变更）。

---

## 3. 38 条缺价记录的完整来源分布及原因

### 3.1 完整分布（99 条 recommendable 全量统计，非仅 INCLUDED）

缺价（`ticket_price` 为空）共 **38 条**，来源完全归并为三个：

| 来源 | 缺价总数 | INCLUDED | OUTSIDE_WINDOW |
|---|---:|---:|---:|
| NCPA | 29 | 25 | 4 |
| cnso | 3 | 3 | 0 |
| szso | 6 | 2 | 4 |
| **合计** | **38** | **30** | **8** |

`29 + 3 + 6 = 38`，**完整闭环，无来源被遗漏。**

### 3.2 原报告差额定位（明确列出原值 → 复核值 → 证据）

原 `M6_REGION_RECOMMENDATION_DATA_QUALITY_EVALUATION.md` §4 写"ticket_price | 61/99 | 主要缺失：NCPA 25、cnso 3、szso 4"——**该列举不能解释 38 条**（25+3+4=32 ≠ 38）。原因与修正：

| 项 | 原报告值 | 复核值 | 证据 |
|---|---|---|---|
| NCPA 缺价 | 25 | **29**（25 INCLUDED + 4 OW） | CSV 全量：NCPA 推荐行 29，`ticket_price` 全空 |
| szso 缺价 | 4 | **6**（2 INCLUDED + 4 OW） | 同上：szso 推荐行 6，全空 |
| cnso 缺价 | 3 | 3（正确） | 同上 |
| 总计 | 32（无法解释 38） | **38**（=29+3+6） | 全量统计 `38 no-price` 精确匹配 |

原报告把「INCLUDED 口径的 NCPA 25 / szso 4」误当成「99 行全量口径」使用，导致少算 6 条（NCPA +4、szso +2，均为 OUTSIDE_WINDOW）。**复核后 38 条全部归位。**

### 3.3 缺价原因（区分"未公开 / 采集未提取 / 受阻"，逐源以 observation 证据）

| 来源 | 缺价条数 | observation/页面证据 | 原因归类 |
|---|---|---|---|
| NCPA | 29 | 70 条 observation `ticket_price` 全 None；日历 feed（2026-12，live HTTP 200）**无价格字段**（仅 title/date/hall/productid/time/图片）；唯一价格来源是 wticket 链 openapi，该接口现返回 `code=20000001` 排队门、`data=[]`（见 §5） | **来源日历未公开 + 独有价格通道（wticket/openapi）当前被排队门槛阻塞** |
| cnso | 3 | 17 条 observation `ticket_price` 全 None、`ticket_status=UNKNOWN` | **来源页面/接口未提供价格字段**（采集未提取证据为 None 而非异常） |
| szso | 6 | 13 条 observation `ticket_price` 全 None、`ticket_status=UNKNOWN` | **来源接口未提供价格字段** |

- 未发现「采集已抓取但投影丢失」的缺价记录：三源 observation 层 $ticket_price$ 即为 None，与 CSV 一致，非发布阶段丢失。
- NCPA 是唯一「有潜在价格通道但被阻塞」的来源（通道在 wticket 链，非随日历返回）。

---

## 4. 统计口径复核

### 4.1 四个指标的关系（不可混用）

基于 11 个输入 NDJSON 逐行统计（event 行计数 + distinct event_id）：

| 指标 | 值 | 定义/口径 |
|---|---:|---|
| observations | 610 | 11 个输入 NDJSON 的 `event` 行总数（事件快照条数） |
| projected events | 573 | 重建后 **distinct event_id** 数（610 − 37 条重复快照） |
| recommendable rows | 99 | `is_recommendable=1`（= data_status VERIFIED × music_scope CLASSICAL）的行数（含窗内与窗外） |
| INCLUDED + OUTSIDE_WINDOW | 61 + 38 = 99 | 99 条 recommendable 的 `recommendation_status` 两个互斥分区 |

**610 → 573 的 37 条重复**来自无去重合并的"同一 event_id 多快照"：
- szyyt：58 行 → 30 distinct（28 条重复；两个带 run（e52e 30 行 + fee8 28 行）对同一批未来场次重复观察）
- NCPA：70 行 → 68 distinct（2 条同 event_id 多快照）

**573（投影全量）≠ 99（recommendable）**：其余 474 条为 NEEDS_CHECK / 非 CLASSICAL / 窗口外等不满足 `is_recommendable` 的记录，只进投影不进推荐 CSV。

### 4.2 NCPA「25 INCLUDED」与「program 缺失数量」的统计范围差异

- **59 行 recommendable 口径**：NCPA 有 29 行（25 INC + 4 OW），**29/29 全部缺 program**。原报告 §4 的"41/99 program present"是**99 行全量口径**。
- 原报告 §4 把「NCPA 25 INCLUDED」与「99 行 program 缺失」混在同一张表里，造成"NCPA program 缺 25 还是 29"的困惑。**修正**：
  - 99 行口径下 NCPA program 缺 **29**（不是 25）。
  - 表头应标注口径（99 行全量 或 INCLUDED 子集），两者不互换。

### 4.3 各来源 observation / projected / recommendable / INCLUDED（不可混用的对照表）

| source | observation(event 行) | distinct event_id | recommendable(CSV) | INCLUDED |
|---|---:|---:|---:|---:|
| meet-in-shanghai | 344 | 344 | 9 | 5 |
| SHOAC | 75 | 75 | 16 | 13 |
| NCPA | 70 | 68 | 29 | 25 |
| szyyt | 58 | 30 | 24 | 7 |
| cnso | 17 | 17 | 3 | 3 |
| szso | 13 | 13 | 6 | 2 |
| 上海音乐厅 | 12 | 12 | 4 | 2 |
| szbo | 9 | 9 | 2 | 1 |
| 北京音乐厅 | 7 | 7 | 3 | 2 |
| anticket | 5 | 5 | 3 | 1 |
| **合计** | **610** | **573** | **99** | **61** |

四列逐列含义不同，**不可混用**（如"观测 70"≠"INCLUDED 25"）。

### 4.4 原报告数字错误汇总（明确原值→复核值→证据）

| 项 | 原值 | 复核值 | 证据 |
|---|---|---|---|
| NCPA 缺价条数（99 行口径） | 25 | 29 | CSV source=NCPA 行 29、price 全空 |
| szso 缺价条数（99 行口径） | 4 | 6 | 同上 |
| program 缺失列举（§4） | NCPA 29、SHOAC 16、LeYou 9、北京音乐厅 3（=57） | program 全量缺失 = **58**；多出的 1 条为 **anticket 1** | 全量逐源计数：anticket 3 行中 1 行 program 空 |
| performers 缺失列举（§4） | 未完整列举 | performers 全量缺失 = **65**（NCPA 29、SHOAC 16、LeYou 9、上海音乐厅 4、北京音乐厅 3、anticket 3、szyyt 1） | 逐源计数 |
| 缺价合计解释力 | 32（≈38） | **38**（=29+3+6） | 完整计数 |

除统计口径外，未发现推荐数据本身的错误（无错误纳入/错误排除、window 无越界、无重复）。

---

## 5. NCPA 详情补全可行性结论及证据

### 5.1 逐场 URL vs 栏目 URL 的差异（复核实测）

- **observation envelope**：保存了真实**逐场** `/ycxm/YYYYMM/tYYYYMMDD_<product_id>.html` 地址（示例 `t20261129_10002930.html`，product 10002930《魔笛》）。
- **event_json.source_url 与 CSV**：统一为栏目级 `https://www.chncpa.org/ycgp_220/`（实测 70 条 observation envelope 各异、70 条 event_json 全为同一 `ycgp_220/`）。
- 这是 M6 来源链接修复的**刻意降级**（逐场 URL 404 → 改用可访问栏目页）。

### 5.2 逐场 URL 当前可达性（今日只读探测，2026-12-02）

| URL | HTTP | 结论 |
|---|---|---|
| `www.chncpa.org/ycgp_220/`（当前 source_url 目标） | 200 | 可访问 |
| `www.chncpa.org/ycxm/202611/t20261129_10002930.html`（历史逐场） | **404** | 仍死链 |
| `www.chncpa.org/ycxm/202611/t20261129_10002930.html`（变体） | **404** | 仍死链 |
| 日历 feed `…/was5/web/search?channelid=263964&ycid=73&month=2026-12` | 200 | 可访问，**但无 program/performers/price 字段** |

逐场 `/ycxm/` 详情路径**依然不可访问**（404），不是临时抖动。

### 5.3 是否存在可访问的官方替代页面（探测结果）

**是，但形态已变。** 现网站栏目页 `/ycgp_220/` 中实际发现 **129 个商品详情链接，全部指向票务域** `wticket.chncpa.org/product.html?id=<product_id>`，页面内 **0 个** `/ycxm/` 详情链接——即官方已把"演出详情"入口整体迁移到 wticket 票务域，旧公开 `/ycxm/` 服务端渲染详情页不再随栏目页提供。

### 5.4 官方页面/接口实际提供的字段

对 product 10002930（《魔笛》）wticket 商品页 GET（HTTP 200）：
- 该页是 **客户端 SPA 壳**：`id=productName/productTime/venueName/productShowLength/sessionListAll/priceTempl/proContentAll` 等全部为空占位，数据由 JS 从 `https://openapi.chncpa.org` 异步加载（Handlebars 模板 + `product-33f4ab8263.js`）。
- 静态 HTML **不含** program/performers/price 数据。

### 5.5 wticket 链路具体阻塞在哪（核实）

`ncpa.py::fetch_sessions()` 调 `openapi.chncpa.org/api/v1/p/t?productId={pid}`（仅用于回填 **price + ticket_status**，不提供 program/performers）。今日对该接口 GET：

```json
{"code":"20000001","message":"排队人多，请稍后再试或联系剧院客服","request_id":null,"data":[]}
```

- **阻塞点 = `openapi.chncpa.org` 的排队/防刷门槛**（code `20000001`，`data=[]` 空）。这是"wticket 繁忙"这一历史结论的当前实证。
- 该接口即使解除门槛，也只给 price/ticket_status，**不提供 program/performers**（代码契约 + openapi 返回结构均无曲目/阵容字段）。

### 5.6 结论（三选一）

**结论：选项 2 —— 存在潜在路径，但证据不足，暂时观察（不建议立即投入专项开发）。**

理由分层：
- **program 补全**：理论上存在"product_id → 可访问详情，含曲目文本"的潜在路径（`M7_NCPA_DETAIL_IDENTITY_LINKAGE_REPORT` 确认确定性 URL 模式 + 可复用 parser），**但当前无一可访问的官方详情页样本**：`/ycxm/` 逐场 404；唯一详情入口移到 wticket 域，而 wticket 的 openapi 数据接口被排队门槛挡（`data=[]`）。**无"可用 + 含曲目"的一手正文输入，parser 有接收器无源。** 不满足落地前置（需官方暴露可访问详情页或解除 wticket 门槛 + product_id 可映射样本）。
- **performers 补全**：无独立可行路径。现有 parser `raw_performer_text=None`，需从曲目正文额外拆分；即便 program 打通，performers 仍是额外解析工作。
- **price/ticket_status 补全**：唯一通道是 wticket 链 openapi，当前被 `code=20000001` 排队门阻塞且高频调用有反爬/排队风险；**不建议为补价而绕过/高频重试该通道**（有请求放大风险）。
- 因此：**不是"毫无路径"（非选项 3），但也未达到"值得安排针对性开发"（非选项 1）**。观察条件=官方重新提供可访问的公开详情页（含曲目文本），或 wticket openapi 在低频下稳定返回价格且能小样本验证；任一达成后再小范围验证，否则维持现状。
- **不扩大调查范围**：未进一步测 openapi 的重试/其他参数，未触碰任何下单/购票流程。

---

## 6. 问题分类

| 类别 | 涉及 | 证据 |
|---|---|---|
| **来源数据限制**（来源未公开字段） | cnso price、szso price、meet/LeYou program+performers、SHOAC program+performers、北京音乐厅 program+performers+source_url、NCPA program+performers（日历 feed 无字段） | observation `ticket_price/program/performers=None` + 日历 feed 实测无字段 |
| **采集未提取**（adapter 未产出，但可能可提取） | anticket source_url、北京音乐厅 source_url（官方场次 API 是否提供逐场链接，formal bundle 无原始响应，UNKNOWN） | CSV/observation source_url 空 |
| **详情补全阻塞**（外部 blocked，非代码缺陷） | **NCPA price/ticket** 走 wticket 链 openapi：`code=20000001` 排队门 + `data=[]`；NCPA 详情页迁移至 wticket 域，旧 `/ycxm/` 公开详情 404 | 今日 live GET 实测 |
| **产品展示决策**（非可行动推荐如何呈现） | 43 条 ticket UNKNOWN、其中 30 条（缺价 INCLUDED）无价（NCPA 25+cnso 3+szso 2）；source_url 为栏目级/空 | CSV 统计；`M7_BEIJING_CORE_DELIVERY_FIELD_GAP_REVIEW` 建议显式 UNKNOWN |

---

## 7. 下一阶段建议投入 / 不建议投入

### 建议投入（有明确收益、边界内）
| 项 | 优先级 | 说明 |
|---|---|---|
| 明确"非可行动推荐"产品展示口径（UNKNOWN 票务/无价条目如何呈现）| P0 | 43/61 INCLUDED 为 UNKNOWN；直接影响用户对"能否买/是否有票"的判断；纯展示层设计，无关采集 |
| 北京/深圳可行动占比作为地区交付门槛 | P1 | 北京 2/30、深圳 1/10 可行动；扩地区前先定义门槛与兜底展示 |
| SHOAC / 上海音乐厅 program 尽量补全（若能取到官方详情内容）| P1 | 上海为最可行动地区，补齐内容收益最大；需先只读验证详情页是否结构化 |
| NCPA 价格/逐场链接**低频监视** wticket openapi 是否解禁 | P2 | 观察项，不做高频重试/不绕过；解禁后小样本验证 product_id→price 归属 |

### 不建议投入（当前无收益 / 有风险）
- **NCPA program/performers 专项开发**：无可用详情正文输入（`/ycxm/` 404、详情迁 wticket 且 openapi 排队门+不含曲目字段），"先射后画靶"；选项 2，观察即可。
- **为补 NCPA 价格高频探测/绕过 wticket openapi 排队门**：有请求放大与反爬风险，且在 openapi 数据不含 program/performers 前提下收益有限。
- **扩大地区建设（立即）**：在"非可行动结构"（北京 2/30、深圳 1/10）迁移前扩地区会放大同一展示问题；建议先落地 P0 展示口径。
- **为凑来源数量新增泛化来源 / 自动跨源合并**：无证据表明存在确定性缺口（跨源 F-id 组 7、0 重复）。

---

## 8. 仍然无法确认的问题（如实标注，不猜测）

1. **anticket / 北京音乐厅 是否有可用的官方逐场 URL**：formal bundle 未保存原始 API 响应，无法确认页面/接口是否提供逐场链接；需一次受控只读抓取原始响应才能定性（本任务未扩展）。
2. **NCPA 详情页迁至 wticket 后，其 openapi 数据接口是否在低峰期偶发返回真实 program 文本**：当前一次探测即遇排队门（`code=20000001`），无成功样本；未能确认其返回结构（可能仅 price/场次，也可能含介绍文本）。属观察项，证据不足。
3. **字段缺失是否改变推荐排序/用户实际购买**：CSV/manifest 无此因果证据，UNKNOWN；不作为否定/肯定任何结论的依据。
4. **SHOAC / 上海音乐厅详情页是否结构化提供 program / performers**：既有报告记为"留空如实"，但未在本任务内重做页面正文核验；需单独只读验证。

---

## 9. 结论

- **38 条缺价记录全部归位**（NCPA 29 + cnso 3 + szso 6 = 38），原报告差额=把 INCLUDED 口径误用于 99 行全量口径，已修正并给出证据。缺价全部为**来源未公开或 wticket 通道阻塞**，非采集丢失、非投影丢失、非推荐误判。
- **来源分类已修正**：Verbier Festival Shenzhen 为**深圳地区来源**（非"补充来源"），与 Wu Promotion（全国来源）是不同来源身份；未改实际来源架构。
- **统计口径已厘清**：observations(610) ≠ projected(573，distinct event_id) ≠ recommendable(99) ≠ INCLUDED(61)；NCPA 99 行口径下 program 缺 29（非 25）。
- **NCPA 详情补全可行性 = 选项 2（潜在路径，证据不足，暂观察）**：program 无可用详情正文输入；price/ticket 唯一通道 openapi 现被排队门阻塞（`code=20000001`）；performers 无独立路径。不建议立即投入专项开发。
- 未发现正式交付与报告之间存在"数据错误"级不一致；仅在统计口径与来源分类上需如上修正。正式指针未动，未发布新交付。

---

## 附录：复核证据路径

- 统计：`M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv`、`m4_s3_manifest.json`、`inputs/*.ndjson`（逐行/逐 event_id 复核）
- 来源代码：`chordin_event_crawler/sources/ncpa.py`（calendar/`fetch_sessions`/openapi 契约）
- 网络探针（今日只读，低频）：栏目页 `/ycgp_220/`=200；日历 feed Dec 2026=200（无 program/price 字段）；逐场 `/ycxm/…`=404；wticket `product.html?id=10002930`=200（SPA 壳）；openapi `api/v1/p/t?productId=10002930`=`code=20000001`（排队门，data=[]）
- 参考报告：`M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT.md`、`M7_NCPA_DETAIL_IDENTITY_LINKAGE_REPORT.md`、`M7_BEIJING_CORE_DELIVERY_FIELD_GAP_REVIEW.md`、`M7_VERBIER_RUNTIME_M4_INTEGRATION.md`
