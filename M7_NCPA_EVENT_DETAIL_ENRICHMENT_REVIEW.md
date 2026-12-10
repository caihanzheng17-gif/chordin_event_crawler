# M7 NCPA 具体场次详情补全能力专项调查（只读）

- 任务类型：**只读来源详情补全能力专项调查**（Event Enrichment，不扩展为全来源生命周期审计）
- 执行日期：2026-12-04
- 正式基线：`20261204-161151-474484`
- 本环境当前日期：2026-12-04（与基线 `local_today` 一致，日期正确性已核对）
- 性质：只读。未改任何代码/配置/测试/NDJSON/Frozen Core/M4 投影/正式指针；未调 wticket 票务域；未把 UNKNOWN 票务态推断为 ON_SALE；未为缺失字段编造信息；未创建重复 Event。报告交付自查了样本与页面证据。

---

## 0. 结论（TL;DR）

对当前正式基线中的 NCPA 已确认具体场次，**逐项字段补全能力如下**（证据见正文）：

| 字段 | 官方数据是否具备 | 当前 Runtime 是否采集 | 结论 |
|---|---|---|---|
| program（曲目） | **具备**（详情页服务端渲染完整曲目/作品号/乐章/词曲） | 否 | **对「主页轮播覆盖的子集」可补全**，但来源不稳定、仅覆盖 ~70% 场次 |
| performers | 仅嵌于散文/标题，无结构化字段 | 否 | 不可单独可靠补全 |
| conductor / soloists | **无结构化字段**（只有标题带人名，正文纯曲目） | 否 | 不可单独可靠补全 |
| ticket_price / ticket_status | 在 wticket/openapi（robots 受限域） | 否（seam 存在但从未验证成功） | 不可补全（访问边界禁止） |
| 购票链接 | 详情页有 wticket 重定向，但其为目标页非详情/节目页，且 Event Schema 无 buy_url | 否 | **不补**（任务禁止编造 buy_url） |

**总体判断：部分可补、系统性不可补。** 当前正式基线的 NCPA 场次字段缺失**不是单一原因**，而是四类成因叠加：
1. 基线中 NCPA 记录全部来自**历史真实采集**（run_id `4825e694`，2026-11-23 抓取），此后未刷新；
2. 交付记录的 `source_url`（product_id 误入 ycxm 槽位）**当前仍全 404**，不能锚定详情页；
3. **系统性出口缺失**：官方日历 API / 栏目列表页 `ycgp_220` 均**不暴露** ycxm 详情 id 或其与 product_id 的映射，故无法对**全部**场次稳定构造可用详情 URL；
4. 关键新实证：权威可及域 `www.chncpa.org` 的**主页轮播**当前暴露 26 条带标题的详情页链接，可让其中**一部分**场次的 program 补全成为可能**，但主页是**旋转推荐位、非完整目录**，且 performers/conductor/价格/票态仍不可得。

因此**不建议将详情补全接入生产 Runtime 作为正式 enrichment**（来源不稳定且覆盖不全），但记录并上呈这个已实证的「主页详情页 → 曲目」通路作为**受控试点**候选，供授权决定。

---

## 1. 正式基线与样本范围

- 基线：`M4_S3_RUNS/20261204-161151-474484/`
- NCPA 输入：`inputs/NCPA-4825e694b8d54bed827e82fc448a9230.ndjson`
  - run_id `4825e694`，`run_started_at=2026-11-23T21:25:43+08:00` → **历史一次真实采集**，非本期刷新。
  - 70 条 event 记录、**68 个不同 event_id**（其中 2 个 event_id 各出现 2 条记录，属同 run 重复 observation，不影响本调查判断）。
- 字段现状（全 70 条）：`program=None`、`performers=None`、`conductor=None`、`soloists=None`、`ticket_price=None`、`ticket_status=UNKNOWN`（**0/70 任何字段非空**）。
- 推荐面：基线推荐 CSV 中 NCPA 共 **29 条 recommendable**，其中 **20 条为窗内（event_date ≥ 2026-12-04）**——即当前对用户可直接展示的场次，全部缺上述字段。
- 窗内颗粒度：输入 NDJSON 中 **45 条窗内 event 记录（23 个不同场次标题，event_date ≥ 2026-12-04）**，本调查聚焦这批记录，逐条核对官方详情页可达性与字段内容。

## 2. 具体场次与官方详情页对应关系（任务 A）

### 2.1 交付 `source_url` 现状（再实证）

基线每个 NCPA Event 的 `event_json.source_url` 为通用栏目地址 `https://www.chncpa.org/ycgp_220/`（M6 修复后为栏目级，非逐场）；而每条记录的**外层** `source_url` 形如 `https://www.chncpa.org/ycxm/202612/t20261212_10003004.html`（product_id 误入 ycxm 槽位）。

- 2026-12-04 实测 `www.chncpa.org/ycxm/202612/t20261212_10003004.html` → **HTTP 404**（抽样多例一致）。
- 结论：基线交付的逐场式 `source_url` 为死链，**不可锚定详情页**。与 2026-11-23/24 M6 报告一致，根因未变。

### 2.2 正确详情页（ycxm 详情 id）是否可及、可否稳定对应（新实证）

官方确有「正确详情页」：`/ycxm/<YYYYMM>/t<date>_<6位详情id>.html`（此前的 M6 预检已证明其存在且含曲目）。关键新发现是**入口变了**：

1. 栏目列表页 `/ycgp_220/`：实测（2026-12-04）**0 条 `/ycxm/...` 详情行链路**、无 6 位详情 id。与 M6 「listing 不再返回 detail 行」一致。
2. 日历 API `/was5/web/search?...&month=`（Adapter 权威入口）：实测 2026-12/2027-01 均 200，但字段仅 `PRODUCTID/PRODUCTDATEID/PRODUCTIMG*/SHOWDATE/PLAYTIME/VNAME` 等，**无 ycxm 详情 id、无详情 URL**（`PRODUCTIMG*` 是图片路径，非 HTML 详情页）。
3. **主页 `www.chncpa.org/`（权威可及、robots 非受限）：实测暴露 26 条带标题的 `/ycxm/YYYYMM/t<date>_<6位id>.html` 详情页链接。** 这是此前 M6 未记录为“可通用映射”的新证据（M6 只记“主页少数字段详情例子”；本次实测其覆盖多场次且在基线窗内）。

**身份对应证据（不是仅凭标题相似）**：
- 抽取主页 26 条「标题 → 详情 id」映射，与基线窗内 23 个不同场次标题做规范化匹配 → **16/23（70%）可匹配**；对应 **34/45（76%）条窗内 event 记录**。
- 对 15 个已匹配窗内产品，用主页 href 的**历史展示日期**构造详情 URL 逐条 GET：**15/15 全部 HTTP 200**，且每页的 `window.location.href="//wticket.chncpa.org/product.html?id=<pid>"` 中的 **pid 与基线该 Event 的 product_id 逐位一致**（如 声鸣远扬 294290→pid `10002904` 与基线 product_id `10002904` 完全吻合；渡江1949 295333→`10002975`；元大都 296117→`10003010`；徐霞客 296661→`10003038` 等）。**以此确认详情页与场次身份对应，非标题猜测。**
- 未能覆盖的 7 个窗内标题：圣彼得堡艾夫曼《罪与罚》、"异声同鸣"黄屹·安天旭、阿列戈·瓦因施泰因、双峰的协奏、德奧经典三重奏、奔放的旋律·拉丁之夜、辞旧迎新北京交响。这些产品**无任何可及详情页**（主页/列表/日历 API 均无）。

### 2.3 详情页可达性限制

- 用**场次真实当前日期**（如 2026-12-10）构造的详情 URL → **404**；只有用**主页 href 里的历史展示日期**（如 `20260907`）构造的 URL 才 200。即：详情页 URL 中的日期是固定的「产品展示月份」日期，不可从当前日期推出；要得到可用 URL 必须先拿到主页链接（含其历史日期）。
- 主页是**轮播/旋转推荐位**：本次抓到 26 条，但不能保证长期稳定、也非完整目录。它不构成系统化 `product_id → detail_id` 映射。

## 3. 字段补全能力逐项（任务 B）

实测主页覆盖的子集详情页（均 200），页面内容为**服务端渲染的完整节目全文**。逐项分类：

| 字段 | 官方页是否公开 | 缺字段成因类别 | 证据 |
|---|---|---|---|
| **program** | **是**（完整曲目/作品号/乐章/词曲） | ①页面已公开但 Runtime 未采集（子集）；⑤部分场次无页面 404/无链接 | 渡江1949 页含全部咏叹调《千军万马向长江…》+词曲作者；声鸣远扬页含全部混声/男声合唱曲目+词曲；征途的变幻页含德彪西·圣-桑·拉威尔·德彪西带作品号与四乐章结构 |
| **performers** | 部分（仅嵌于散文/标题） | ③有信息但现有解析无法识别（无结构化字段） | 征途的变幻页正文纯曲目，指挥/独奏人名仅在标题；`parse_detail_to_raw_candidates` 固定 `raw_performer_text=None`（源码 407 行） |
| **conductor / soloists** | **否**（无结构化字段） | ②官方页面未以字段形式公开 | 页面无独立「指挥/独奏」结构；staff 仅在标题/散文 |
| **ticket_price** | 在 wticket/openapi（robots 受限） | ⑤页面（票务域）访问受限 | 信任矩阵「opt-in (wticket)」；`session_fetch` seam 存在但从无成功实抓证据 |
| **ticket_status** | 在 wticket/openapi | ⑤访问受限 | 同上；当前全 UNKNOWN 是预期（M6 已证），不可推断为 ON_SALE |
| **购票链接** | 详情页有 wticket 重定向 | ①有但不可作字段 | 详情页含 `wticket.chncpa.org/product.html?id=<pid>`，但它是**购票目标页非详情/曲目页**；Event Schema 无 `buy_url` 字段（任务明确「不将 UNKNOWN 推断」「不编造」） |

**澄清一个易误判点**：详情页**普遍无「N月N日」日期段头**（实测多页 `dates=[]`，仅太原晋剧/徐霞客出现零星日期文本）。详情页是**产品级单一节目全文**，不按日期分 session。这决定了：
- `split_sessions()`（现有解析器，按「N月N日」切分）**无法**逐场切分当前详情页；
- 一个产品（如元大都，10 个日期）只有**同一份**节目全文 → 若补 program，需把同一份节目应用到该产品所有窗内 event_id，属**产品级 enrichment**，与 `parse_detail_to_raw_candidates` 的「逐场 session」模型不同。

## 4. 现有实现复用判断（任务 C）

| 现有实现 | 状态/复用性 | 说明 |
|---|---|---|
| `sources/ncpa.py::discover_projects` + `parse_detail_to_raw_candidates` + `pipeline/session_split.split_sessions` | **不可直接复用** | ①输入已断：`discover_projects` 靠 `/ycgp_220/` 列表页的 `[title](ycxm)` 详情行，但当前列表页 0 匹配；②即便拿到详情页，当前页无「N月N日」头，`split_sessions` 会走「无 session → 单条日期空候选」回退，与产品级节目不对应 |
| `sources/ncpa.py::calendar_to_events`（Runtime 主链） | 已复用（日历→Event），但**不含详情补全** | `run_ncpa_real.py` 明确「本期不实现详情页 program/performers enrichment 与 wticket price/status enrichment」 |
| `sources/ncpa.py::session_fetch / parse_sessions / fetch_sessions`（wticket seam） | 存在但**自始未成功实抓** | 信任矩阵「BUSY-safe」；target 域 robots 受限，从未有成功 payload 证据 |
| 主页详情页通路 | **未接线** | 主页是权威可及域，但 Adapter/Runtime 均未采集主页详情链接；这正是本次调查新发现的可探出口 |

**结论**：现有 Adapter/Runtime 能力**不能**「逐步补全」字段。program 的补全必须**新增一条「主页 → 详情页 → 提取 pid → 按 pid 匹配回事件」的小型解析通路**（非复用日历链），且只覆盖主页当前轮播到的子集；performers/conductor/价格/票态则无现有或新机制可补。

## 5. 是否需要开发 / 最小开发建议（任务 D）

**建议：不接入生产正式 enrichment；将「主页详情页 → program」记录为受控试点候选（是否需要开发由授权决定）。**

理由：
1. **系统瓶颈明确且未变**：可及权威数据（日历 API、栏目列表页、移动站均实测）中**不存在**系统化的 `product_id → ycxm 详情 id` 映射。唯一的临时出口是**主页轮播**，它不稳定、非目录、仅覆盖 16/23 标题。
2. **即使做，覆盖面与稳定性双不足**：34/45（76%）窗内记录可补 program；但 7 个标题（含《罪与罚》、双峰的协奏、辞旧迎新等）无任何可及详情页；且主页内容随时间轮换，长期依赖会漂移。
3. **performers/conductor/价格/票态不可补**（结构缺失 + 票务域访问受限），故即便补了 program，Event 仍缺 performers/conductor/票价，无法达成「逐步补全全部字段」。

若确需试点（**非本轮实施、需授权**），最小改动范围建议：
- **新增**一个隔离入口（如 `scripts/probe_ncpa_homepage_details.py`，仿既有只读/隔离 probe 命名），专门：解析 `www.chncpa.org/` 主页 → 抽取 `(详情id, 标题)` → 用主页 href 日期构造 URL GET → 提取 `wticket product_id` 与页面节目正文 → 与基线窗内 Event 按 product_id 匹配 → **只产出 program 的 enrichment 报告**（写入隔离目录，不进 M4、不改 Event 身份）。
- **不改 Frozen Core / identity / 推荐 / 发布**。只做**一次性只读证据采集**，供权衡是否值得推进生产级补全。
- 约束：不为 performers/conductor/价格/票态臆造；不把详情节目按日期任意拆分（产品级单一节目）；匹配不唯一（多个详情页同名/异地）时不补。
- 若不做，则**明确保持现状**：NCPA 字段缺失是「源端系统性瓶颈 + 历史未刷新」共同造成，非单一可逆缺陷；建议顺带在后续**受控刷新**中评估是否值得引入**有正式字段保障的新北京来源**来覆盖 NCPA 缺口（属另一主题，不展开）。

## 6. 无法确认的事项（诚实留档）

- 主页轮播的**内容随时间变化的规律**未观测（本次仅一次快照），不能承诺其长期覆盖稳定。
- 详情页 `product_id` 与基线 product_id 一致为**窗口期实测吻合**；未对全部 26 条逐一 GET 校验（抽 15 条全过），未观测到反例，但也不排除个别产品页结构例外。
- 详情页正文对「同产品多日期」的节目是否完全一致未逐一比对；按产品级单一节目推断，未逐场验证。
- 未调 wticket / openapi，价格与票态的真实可用性在本轮**未改变结论**（受限不可补）。

## 7. 证据路径

- 基线：`M4_S3_RUNS/20261204-161151-474484/`（manifest、`inputs/NCPA-4825e694...ndjson`、`m4_s3_recommendations.csv`）
- Adapter：`chordin_event_crawler/sources/ncpa.py`
- Runtime：`scripts/run_ncpa_real.py`、`scripts/run_ncpa_offline.py`
- 解析分场：`chordin_event_crawler/pipeline/session_split.py`
- 测试：`chordin_event_crawler/tests/test_ncpa_adapter.py`、`test_ncpa_calendar.py`、`test_bj_sh_s3_run_ncpa_offline.py`、`test_bj_sh_s4_run_ncpa_real.py`
- 访问/信任模型：`chordin_event_crawler/SOURCE_TRUST_MATRIX.md`（NCPA 行：「calendar YES / detail opt-in (wticket) / price opt-in (wticket)」）
- 历史只读核验（引用不重做）：`M6_NCPA_DETAIL_ENRICHMENT_PREFLIGHT.md`（NOT_READY）、`M6_NCPA_SOURCE_URL_REPAIR_PREFLIGHT.md`（两套 id、映射不可得）、`M7_NCPA_DETAIL_IDENTITY_LINKAGE_REPORT.md`（identity 不变性）、`M7_BEIJING_NCPA_DETAIL_ENRICHMENT_REPORT.md`
- 本轮实时页面证据（2026-12-04）：主页 26 条详情链接、日历 API 2026-12/2027-01 字段、列表页 0 详情行、15 条详情页 200+pid 吻合、`source_url` 死链 404

---

本调查为只读，未产生任何代码/数据改动，未安排 DP 交叉审查（按要求）。
