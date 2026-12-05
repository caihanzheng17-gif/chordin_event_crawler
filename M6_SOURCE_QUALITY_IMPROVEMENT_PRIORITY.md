# M6 来源级质量改进优先级分析

- 审查对象：来源级（source-level）只读质量改进优先级分析，基准为正式交付 `20261201-201121-900717`（`current_run.json` 当前指针，**未修改**）。
- 复核日期：2026-12-02（项目时区）
- 权威依据：`M6_REGION_RECOMMENDATION_DATA_QUALITY_EVALUATION.md` 与 `M6_REGION_QUALITY_REVIEW_CLOSURE.md`（两报告先通读后据此分析，本报告对其既有结论不重复审计、仅在出现代码级新证据处补充）。
- 性质：**只读**。未修改任何代码 / 测试 / Runtime / 正式交付 / `current_run.json` / Notion；未发起 NCPA wticket/openapi 网络流（其阻塞已确认）。仅对北京音乐厅逐场详情页与 SHOAC/辽阳…做少量低频只读探测（详见各节，均未触碰购票/下单流程）。
- 禁止事项已遵守：未重做全量 M6 审计、未重算整个推荐集、未提议全量 rebuild 或新推荐规则、未臆造可达改进百分比。

---

## 1. 方法与基线

### 1.1 方法

本报告对 6 个来源逐一回答四问：
1. **当前缺口**（取自 M6 两报告，必要时用正式交付 CSV/NDJSON 实测复核，未重测全量）。
2. **来源侧路径**（读 Adapter 代码契约 + fixtures + 必要时低频只读探测：结构与代码能证明的用代码证明，否则标注 UNKNOWN）。
3. **可达覆盖**（仅在有代码/fixture 证据处给"可达占比"估计，否则标 UNKNOWN，绝不臆造）。
4. **三类收益**（区分：信息完整度 / 质量分类 / 实际推荐），**并严格指出大部分字段补全不改变推荐计数**，因为 `recommendable = data_status==VERIFIED AND music_scope==CLASSICAL`（`pipeline/recommend.py`），program/price/performers 均非该闸门。

### 1.2 基线（正式交付实测，与 M6 两报告一致）

| 指标 | 实测 | 出处 |
|---|---|---|
| delivery_id | `20261201-201121-900717` | `M4_S3_CURRENT/current_run.json` |
| recommendable / INCLUDED / OW | 99 / 61 / 38 | CSV 全量 |
| 可行动（price+ON_SALE）INCLUDED | **18**（上海音乐厅2+SHOAC13+北京音乐厅2+szbo1） | CSV 实测（本报告 §4 独立复算） |
| 缺价 recommendable | **38** = NCPA 29 + cnso 3 + szso 6 | closure §3（本报告以 CSV 复算：no-price INCLUDED=NCPA25+cnso3+szso2=30，加 OW） |
| program 缺失 recommendable | 58（NCPA29+SHOAC16+LeYou9+北京音乐厅3+anticket1） | closure §4.4 |
| performers 缺失 recommendable | 65（NCPA29+SHOAC16+LeYou9+上海音乐厅4+北京音乐厅3+anticket3+szyyt1） | closure §4.4 |
| NCPA 逐场链接 / ycxm / wticket | 栏目级 / 404 / SPA 壳 + openapi 排队门 | closure §5（**不重查**） |

**关键闸门（贯穿全文）**：`is_recommendable = data_status VERIFIED AND music_scope CLASSICAL`。**除"program 是否改变 classifier 输出（music_scope）"外，一切字段补全（price/program/performers/source_url）都不改变 recommendable/INCLUDED 计数。** 因此任何"补字段=涨推荐"的说法都必须在"该字段进 classifier → 改 music_scope"的路径上单独论证，否则仅是信息完整度收益。

---

## 2. 逐来源发现

### 2.1 SHOAC（`sources/shoac.py`）

**当前缺口（M6）**：16 recommendable / 13 INCLUDED，program 16/16、performers 16/16 全空；ticket_price 与 ticket_status 全 ON_SALE 有价（上海最可行动源）。程序缺失为主内容缺口。

**来源侧路径（代码级证据）**：
- Session（show-detail）API `/good/shows/old/{projectId}`（`showInfoDetailList`）携带 date/time/venue/hall/price/ticket/status，**无 program/performers**。
- Project-detail API `/good/project/detail/old/{projectId}` 的 `data.projectDesp` 为 HTML 散文，含清晰标注的 **曲目/演出曲目 块**；`shoac.extract_program()` 仅提取该曲目块（`_PROGRAM_SECTION_STOPS` 截止于 作品简介/艺术家简介 等），不取简介散文，**performers/conductor/soloists 源端不结构化暴露**（`parse_show_detail_to_events` 恒定 `raw_performer_text=None`）。
- **关键代码事实：当前 `scripts/run_shoac.py` 的 REAL 模式已接 project-detail→program**（`_collect_events_real` 调 `shoac.fetch_project_detail` + `extract_program`，且 project-detail 失败只丢可选 program、不丢 session 事件）。而**正式交付的 SHOAC NDJSON（run `d1aefda7`，`run_shoac@m7`，2026-11-26）program 75/75 全 null**；同日期真实采集报告 `M7_SHOAC_REAL_RUN_VALIDATION_REPORT.md` 记"API 不暴露 → 75 条 program 留空"，说明该交付 run 时**未走当前 enrich 接缝**（或项目 detail 未含曲目块）。当前树内 run_shoac 已具备再跑即得 program 的接缝。
- 可达验证（fixtures）：3 个 `project_detail_*.json` 中 `extract_program` 产出 **2 个**（柴科夫斯基小提琴协奏曲 / 星河旅馆曲目块），1 个（1291…，desp 仅 831B 无曲目头）为 None。discovery fixture 仅 2 项目，**非整目录代表性样本**。

**可达覆盖**：`extract_program` 仅在 projectDesp 含清晰 `曲目/演出曲目` 头时返回。东方艺术中心纯古典/器乐场次普遍列曲目，但合唱/晚会类可能无。**整目录可达占比 UNKNOWN**（须一次 `--real` 实测，占比较严格按"有曲目块的项目数/总项目"度量）。

**三类收益**：
- **信息完整度**：高——program 可从 2/3 这类有曲目块的项目恢复（增量真实、源端有据），是对"上海最可行动源"内容缺口的直接补强。
- **质量分类（NEEDS_CHECK→VERIFIED）**：SHOAC 75 obs 中 51 条 `music_scope=None`（标题不足以定分类，源缺元数据）→ NEEDS_CHECK。若 program 补齐，classifier 输入含 `program_text`，**部分 scope=None 可能转 CLASSICAL → VERIFIED → recommendable**。但 M6 已知"合唱误判"风险（星河旅馆/春天少年/花样年华 标题级已误 CLASSICAL），**program 补齐是否会放大合唱误判或只是把真古典救回，当前 UNKNOWN**，必须真实 run 度量 classifier 输出，不能承诺涨多少。
- **实际推荐**：**潜在但未量化**。只有上述"program→music_scope"路径实证成立才涨计数；performers 补不了（源端无结构化字段），price/ticket 已全有，故推荐增益完全取决于 classifier 对 program 文本的行为，**不能臆造期望值**。

**工作量**：低-中（当前 run_shoac 已接缝；若需落地=一次 `--real` + 回归测试，约十余行 + fixtures）。**源稳定性**：高（API 契约已多次验证）。
**置信度**：program 可达=中-高（fixtures 正例）；"program 是否改 music_scope/推荐"=低-中（需实测）。

### 2.2 上海音乐厅（`sources/shanghai_music_hall.py`）

**当前缺口（M6）**：4 recommendable / 2 INCLUDED，全 ON_SALE 有价、**program 完整**；performers 缺 4 条。

**来源侧路径（代码级证据）**：id-walk + detail `/api/project/{id}/detail`。`build_events` 已把 `project.detail` 全量 HTML 散文经 `_clean_html_blocks` 写入 `program`（program **已全量提取**）；price 逐 session `eventPrices`+project min/max 全覆盖；ticket_status 由 `eventSaleState==2` → ON_SALE；source_url 经 `project_url()` 完整。**唯一缺口是 performers**：API 只暴露 `project.detail` 自由散文，**无结构化 performers/conductor/soloists 字段**（`raw_performer_text=None`），`program` 已用尽源端全部音乐元数据。

**可达覆盖**：**performers=0（结构性源端缺，永久）**；其余字段已全。**无剩余可改写实字段**。

**三类收益**：
- 信息完整度：≈0（program 已全量；performers 源端不提供）。
- 质量分类：无（4 行已 VERIFIED）。
- 实际推荐：无（program 已在，performer 不影响闸门）。

**工作量**：无（无改可做）。**置信度**：高。
**结论**：**明确不值得投入**——program 已全量提取，唯一缺口 performers 为源端结构性缺失，无来源侧路径。

### 2.3 Anticket（`sources/anticket.py`）

**当前缺口（M6）**：3 recommendable / 1 INCLUDED，有价、票务 UNKNOWN；program 缺 1 行、performers 缺 3 行、source_url 3 行全空。

**来源侧路径（字段×接口，代码级证据）**：
- **price**：来自 **Discovery `getHotProgramList` 行的 `minPrice/maxPrice`** 与 detail `minPrice/maxPrice`（`parse_detail`）——**不依赖被 1125 锁的 `listScheduleByDate`**。交付中 3 行均有价（¥80-880 等）即证 price 通道可用、非 1125 门禁阻塞。
- **program**：来自 detail `getProgramById.xhtml` 的 `programInfo`（`parse_program_metadata` 读 `program/programText/repertoire/programInfo/showContent`）——**同属非 1125 通道**。交付中 3 行已有 program 文本（施特劳斯/冬之旅/焰火），剩 1 行 program 空为该 program 详情本身无 programInfo 或未取到。
- **performers**：detail fixture 实测无 performer/performers 键（`data keys` 无 performer），`parse_program_metadata` 对 performers 读 `performer/performers/artist` 恒 None——**结构性源端缺，永久**。
- **ticket_status**：唯一被 1125 门禁锁死的字段。`map_ticket_status` 只认 session 行的显式信号（售罄/未开售/…/`allowBuy`/`availableNum`），这些**全部来自被锁的 `listScheduleByDate`**；1125 期间 `fetch_sessions` 抛业务码 → `run_anticket` 走 `discovered_show_fallback_events` 保 Discovery 确认场次、`ticket_status=UNKNOWN`。**无来源侧可绕路径**（M6 明确勿为解锁而高频/绕过，有反爬风险）。
- **source_url**：`sessions_to_events` 与 `discovered_show_fallback_events` **硬编码 `source_url=""`**。官方有节目页（`BASE_URL`/节目详情 href），但**当前 adapter 未产出逐场 URL**；formal bundle 未留原始响应无法从既有证据确认官方页面 URL……但 detail `getProgramById` 已可及且返回结构化 programId，**官方节目详情页 URL（若存在）可用 projectId/programKey 派生，属采集未提取类（信息完整度/可追溯性收益），非结构性缺**。此为 M6 §6"采集未提取"分类，需一次受控只读抓取官方节目页定性。

**可达覆盖**：price=已可达（3/3 有价）；program=已部分可达（3/4）；ticket_status=**结构性 1125 阻塞（0 直到解禁）**；performers=**0（源端无字段）**；source_url=取决于官方节目页是否存在可派生 URL（UNKNOWN，需只读确认）。

**三类收益**：
- 信息完整度：中。program 可补全至详情有 programInfo 的行；source_url 若官方有节目页可补（信息/可追溯性）；price 已全。performers 不可补。
- 质量分类：anticket 3 行已 VERIFIED（program 已在，classification 由 title 判定）→ 无 NEEDS_CHECK 可升级。
- 实际推荐：**无**（已 VERIFIED/CLASSICAL；program 已在故不因 program 补全改变 music_scope 主路径；ticket_status 不影响 recommendable 闸门，只影响可行动性）。

**工作量**：低（source_url 若走采集未提取修=数行 + 只读确认；program 补全依赖 detail 通道已接）。**源稳定性**：中（受共享 thvendor 后端 1125 影响，但 price/program 通道独立于 1125）。**置信度**：price=高、program=中、ticket=高（结构性锁）。

### 2.4 北京音乐厅（`sources/beijing_music_hall.py`）

**当前缺口（M6）**：3 recommendable / 2 INCLUDED，有价、ON_SALE；缺 program/performers/source_url（3 行全缺 URL，source_url 为空）。M6 §6 将 source_url 列为"采集未提取（可用逐场链接 UNKNOWN，formal bundle 无原始响应）"。

**来源侧路径（代码 + 本次低频只读探测证据）**：
- **source_url：已非缺口——代码已修复，只是未重新交付。** 当前树内 `beijing_music_hall.py` 已有 `detail_url(project_id,event_id)` 并用真实 `projectId+eventId` 构造官方逐场页 `https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=…&eventId=…`，写入 `build_events` 的 `Event.source_url`（`M7_BEIJING_SOURCE_COMPLETION_WORKPACK.md` 任务二完成；`test_detail_url_is_canonical_real_detail_page_template` 断言真实模板）。而**交付 BMH NDJSON（run `f8893688`，`run_beijing_music_hall@bj-sh-s5-2`，2026-11-22）的 app_version 为修复前的 `bj-sh-s5-2`**，故 source_url 14/14（7 事件×2）为空——**交付早于 source_url 修复的代码**。`make_event_id` 走 F|（指纹）分支（含钟点，不含 source_url），写真实 URL **不改变任何 event_id / data_status / music_scope / 推荐**（workpack §2 已用 fixture 断言验证身份不变）。**一次以当前 adapter 真实采集即自动带上真实逐场 URL，零风险、零身份变更。**
- **program / performers：结构性缺。** 本次低频只读探测（一个过去场 240163003/285108334 与一个当前窗内场 241529012/293559100 的 `ycgpxq.shtml`）均 HTTP 200 但**页面字节级同（43122B）、无任何逐场 program/performers SSR 文本**（仅导航/页脚；grep 曲目/指挥/独奏/钢琴/艺术家 零命中，仅泛"乐团"在导航）。list API `/project/list` 行字段也无 program/performers（仅 projectName + sponsorInfoList）。**程序/演出者源端结构性不提供（连逐场详情页也不 SSR 出内容），M6 §6 分类正确，无来源侧可行路径。**
- price：list 的 `priceList→priceMoneyFen` 已覆盖（交付 3 行有价 ¥80-639 等），非缺口。

**可达覆盖**：source_url=**已达 100%**（另需一次真实采集交付）；program/performers=**0（结构性源端缺）**；price=已全。

**三类收益**：
- 信息完整度：source_url=高（真实逐场 URL 是可追溯性大增益）；program/performers=0。
- 质量分类：无（3 行已 VERIFIED）。
- 实际推荐：**无**（URL/字段均不影响 VERIFIED/CLASSICAL 闸门）。

**工作量**：**低**（无需改 adapter——只需用当前已修复 adapter 真实复跑并把新 NDJSON 并入下次交付；scope=某次北京音乐厅真实采集 + 窗内 URL 200 抽查）。**源稳定性**：高（API 契约稳定）。**置信度**：source_url=高（代码+workpack 已证）、program/performers=高（本次只读探测证结构性缺）。

### 2.5 NCPA（不重查，按 closure 复述）

**已确认阻塞（closure §5，本报告不重做）**：
- program/performers/price：calendar feed（200）无 program/performer/price 字段；唯一价格通道 openapi `api/v1/p/t?productId=` 现返回 `code=20000001` 排队门 + `data=[]`；逐场 `/ycxm/…` 404；详情入口已整体迁至 wticket 域 `product.html?id=` SPA 壳（静态 HTML 不含 program/performer/price，数据 JS 从 openapi 异步加载）。
- **决策（closure §5.6 选项 2）＝"潜在路径、证据不足、暂观察、不建议现在专项开发"**——本任务遵从，不重审/不推翻。

**唯一合法可动项**：对 wticket openapi 排队门做**低频监视**（option-2 观察项，不绕过、不高频重试；解禁后小样本验证 product_id→price 归属再做）。program/performers 观察条件＝官方重新暴露可访问公开详情页（含曲目文本）或开放 product→detail 映射。

**三类收益**：全部需先解除外部阻塞才谈；当前 `recommendable` 29 行已 VERIFIED/CLASSICAL（program/price 不影响闸门），故即便解禁也**不改变推荐计数**，仅提升可行动性/信息完整度。**工作量**：N/A（观察项，不投入开发）。**置信度**：高（阻塞已被 closure 今日只读实测确认）。

### 2.6 CNSO（`sources/cnso.py`）与 SZSO（`sources/szso.py`）——price 缺口定性

**CNSO**：
- 交付：17 obs / 3 recommendable（全 INCLUDED、全缺 price、票务 UNKNOWN、program/performers 3/3 **已完整**）。
- 代码契约：`extract_concert` 恒定 `raw_price_text=None`；`ScheduleItem/ScheduleDetail` dataclass **只有 date/time/venue/performers/program，无价格字段**；`parse_schedule_detail` 提取 演出时间/钟点/曲目Programme/角色行，**无票价字段**。官方详情页不以结构化字段发布票价。
- **定性：CNSO price = 永久源端缺口（structurally absent），无合理来源侧路径。** 票务亦然（无 ticket 字段）。program/performers 已全，无需补。

**SZSO**：
- 交付：13 obs / 6 recommendable（2 INC+4 OW 全缺 price），program 11/13 富文本、performers 11/13，ticket UNKNOWN。**缺价是 SZSO 唯一剩余字段缺口。**
- 代码契约：`resolve_price` 只在 detail 页含 `票价/演出票价` 行时提取（`_clean_space(m.group(1))`）；`parse_concert`/`build_events` 依此落地 `ticket_price`。交付 13/13 price=None → **这批 recommendable 的 detail 页未发布票价行**。SZSO 历史已知"票价不稳定"（`szso-independent-recon.md`），票价经外部微信小程序售卖、非每场 detail 都公布。
- **定性：SZSO price = 部分/偶发源端缺口（source 决定详情页是否公布票价，非结构化保证），无可靠来源侧路径**（不能因某场有价就推定其余场）。program/performers 已全。

**三类收益（两者一致）**：
- 信息完整度：**除非源端开始公布/该场恰好有票价，否则不可补**；两源均 source-side。
- 质量分类：无（CNSO 3/SZSO 6 行均已 VERIFIED/CLASSICAL）。
- 实际推荐：**无**（price 非闸门；即便补价也不改 recommendable/INCLUDED）。
**工作量**：无（无改可做）。**置信度**：高（代码契约确认结构性/persistent 缺）。**明确不值得投入。**

---

## 3. 统一优先级排序

排序因子：**expected-benefited-row 数 × 证据置信度 / 工作量 × 源稳定性**。并单独标注"是否触碰推荐闸门"。

| 排名 | 项 | 受益行（推荐口径） | 证据置信度 | 工作量 | 源稳定性 | 是否改推荐计数 |
|---|---|---|---|---|---|---|
| 1 | **北京音乐厅 source_url 恢复交付**（当前 adapter 已修、仅重新真实采集并入下次交付） | 3 recommendable / 2 INCLUDED 逐场 URL（可追溯性），身份不变 | 高（代码+workpack 已证） | 低 | 高 | **否**（纯信息/可追溯性） |
| 2 | **SHOAC program 补全（真实 run 落地当前 enrich 接缝）** | 16 INC 中 program 可恢复一部分（信息完整度）；**潜在** 51 NEEDS_CHECK 中部分经 program→classifier→music_scope 升级（未量化） | 中-高（program 可达）"/ 中-低（推荐增益需实测） | 低-中 | 高 | **信息完整度必涨（program）；推荐计数潜在（须实测 classifier，不承诺）** |
| 3 | **Anticket source_url / program 补全** | 3 recommendable（source_url 信息 + 1 行 program） | 中（program）/ 中（URL 需只读确认官方节目页） | 低 | 中 | **否**（已 VERIFIED；program 已在故不改 music_scope 主路径） |
| 4 | 上海音乐厅 / CNSO / SZSO / NCPA | performers（上海音乐厅）与 price（CNSO/SZSO）＝结构性/偶发源端缺 | 高（结构性） | 无 | — | 否 |
| 5 | NCPA program/performers/price | — | 高（阻塞确认） | N/A（观察） | — | 否（解禁也不改闸门） |

**推荐规则交互标注**：上述 1–3 项均不触碰 `recommend.is_recommendable` / `recommendation_filter` / classifier 现有规则；唯一可能"间接改变推荐计数"的是 **SHOAC program 进入 classifier 后 music_scope 的再判定**——这是**现有分类器对新输入的行为变化，不是新推荐规则**，但会改变"哪些行进推荐"的口径，故须产品知悉（与 M6 P2 英文节目/合唱误判同属分类口径敏感带）。北京音乐厅 source_url 因 F| 指纹不含 URL，**零规则交互**。

---

## 4. 最终建议

### 立即值得做的 1–3 项（均有代码/fixture/只读证据的真实可达改进）

1. **北京音乐厅 source_url 真实采集复跑并交付**（信息完整度）
   - 具体范围：用当前（已含 `detail_url()`）的 `scripts/run_beijing_music_hall.py` 做一次 `--real` 采集，产出带真实逐场 `ycgpxq.shtml` URL 的新 NDJSON，在下一次正式交付替换旧 `bj-sh-s5-2` 输入；发布前对窗内 3 场做一次 URL HTTP 200 抽查。
   - 收益：3 recommendable / 2 INCLUDED 从"无 URL 可追溯"→"可一键直达逐场"；**event_id/身份不变**（F 指纹），零推荐口径风险；M6 §6"北京音乐厅 source_url 采集未提取"待决项一次性闭环。
   - 不改代码（adapter 已修）、不改规则。

2. **SHOAC program 补全用真实 run 落地**（信息完整度为主，推荐增益需实测）
   - 具体范围：以当前 `run_shoac.py`（已接 `fetch_project_detail`+`extract_program`）做一次 `--real`，度量"有曲目块项目数/总项目"的真实可达占比，并对比 program 补齐前后 recommendable 计数（验证是否会经 classifier 把部分 NEEDS_CHECK→VERIFIED/CLASSICAL）。
   - 收益：16 INCLUDED 中可恢复 program（信息完整度，对上海最可行动源内容缺口直接补强）；**潜在**推荐/质量增益须以本次实测数字为准，**不预设**；观察"合唱误判"是否被放大（与 M6 P2 口径敏感带一致，须产品知悉）。
   - 纯只读验证起步 → 达标再并入正式交付。

3. **Anticket source_url（+program 经既有 detail 通道补全）**（信息完整度）
   - 具体范围：一次受控只读抓取 `getProgramById` 官方节目详情页，确认是否存在可由 programId/programKey 派生的逐场 URL；有则加最小 `source_url` 映射（数行）；program 已在 `parse_program_metadata` 通道，补全依赖详情含 programInfo 的行。
   - 收益：3 recommendable 逐场可追溯 + 1 行 program。performers/ticket_status **不碰**（结构性/1125 锁）。

> 以上三项均：①不触碰 VERIFIED/CLASSICAL 闸门（除 SHOAC program 可能经 classifier 改 music_scope 这一本就用例）；②无全量 rebuild、无新推荐规则；③全部"信息完整度"收益，**明确不承诺涨 recommendation 计数**，SHOAC 为唯一"可能需要实测后才知道是否涨"的项。

### 暂缓的事项

- **NCPA program/performers/price**：按 closure §5.6 选项 2，观察 wticket openapi 排队门（低频监视，不开发）；只有在官方恢复可访问详情页/解除 openapi 门槛且小样本验证归属后再小范围验证。
- **CNSO / SZSO price**：source-side 永久/偶发缺，无改可做；仅当官方开始公布票价才重评估（当前不值得投入）。

### 明确不值得投入的事项（附理由）

- **上海音乐厅 performers 补全**：`project.detail` 只提供自由散文，无结构化 performers 字段，program 已用尽源端元数据；**结构性源端缺，0 可达**。
- **CNSO price / SZSO price 专项开发**：CNFO `ScheduleDetail` 与 detail 模板无票价字段（结构性）；SZSO `resolve_price` 只在该场 detail 公布票价时才有，交付 6 recommendable 对应 detail 页均未公布 → 源端不保证，无可靠 source-side 路径，且补齐也不改推荐计数。
- **Anticket / 北京音乐厅 program·performers**：北京音乐厅逐场详情页实测（本次低频只读）为无 program/performer SSR 内容的壳页，list API 也无字段；Anticket detail 无 performer 键——**均结构性缺，0 可达**。
- **为补 NCPA/SZSO/CNSO 价格去高频重试/绕过接口**：有请求放大与反爬风险，且不改变推荐计数，收益为负。
- 任何"补 price/program/performers 即可让更多行进推荐"的断言：**除 SHOAC 可能的 classifier 路径外均不成立**（闸门是 VERIFIED×CLASSICAL），本项目已逐源核实。

---

## 5. 局限声明

- 本报告为**只读分析**，未重做全量网络审计；北京音乐厅 program/performers 结论基于本次 2 次低频只读探测（过去场+当前窗内场各一，页面字节级相同、无 SSR 节目内容）+ list API 契约；个别当前场次若为客户端渲染额外内容，属 UNKNOWN（本报告已按 SSR 事实定性"结构性不提供 SSR program/performers"）。
- SHOAC program 的"整目录可达占比"与"是否改变推荐计数"标注为 **UNKNOWN，须真实 run 度量**，未臆造百分比。
- 全部推荐/缺失数字以 `20261201-201121-900717` CSV/NDJSON 实测为准；与 M6 两报告口径一致部分未重审计。

## 6. 证据路径

- 正式交付：`M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv`、`m4_s3_manifest.json`、`inputs/*.ndjson`
- 来源代码：`chordin_event_crawler/sources/{shoac,shanghai_music_hall,anticket,beijing_music_hall,ncpa,cnso,szso}.py`
- 运行入口：`scripts/run_{shoac,anticket,beijing_music_hall}.py`
- fixtures：`chordin_event_crawler/fixtures/{shoac,anticket,beijing_music_hall}/`
- 既有报告：`M6_REGION_RECOMMENDATION_DATA_QUALITY_EVALUATION.md`、`M6_REGION_QUALITY_REVIEW_CLOSURE.md`、`M7_BEIJING_SOURCE_COMPLETION_WORKPACK.md`、`M7_BEIJING_CORE_DELIVERY_FIELD_GAP_REVIEW.md`、`M7_SHOAC_REAL_RUN_VALIDATION_REPORT.md`
