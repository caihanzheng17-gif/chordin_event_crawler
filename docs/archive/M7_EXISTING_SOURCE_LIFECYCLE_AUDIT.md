# M7_EXISTING_SOURCE_LIFECYCLE_AUDIT — 现有来源真实生命周期盘点（只读）

- 日期：2026-12-03（Asia/Shanghai；today=2026-12-03）
- 性质：**只读审计**。基于 Chordins 既有采集数据、历史报告、真实 fixture 与现有代码，盘点 Wu Promotion / CNSO / GZSO 三源是否存在真实的「早期线索 → 后续具体场次 → 来源生命周期成熟化」证据。
- 边界遵守：未改 Frozen Core / Event 身份 / Dedup / 推荐 / M4 / current_run / 正式交付；未自动合并跨源记录；未新增泛化生命周期框架；未重复 CPO C-Fix2 实现；未重复 Qwen 正在执行的北京官方审批来源调查。**零代码改动。**
- 方法：全部证据来自仓库内真实页面 fixture（`fixtures/wu_promotion/`、`fixtures/gso/`、`fixtures/cnso/`）、历史报告（M7_WU_B2 / M7_WU_CASE_E / M7_WU_CASED / M7_CNSO_SCHEDULE_RUNTIME_INTEGRATION / M7_GSO_XINGHAI_RUNTIME_ACTIVATION / M7_SOURCE_LIFECYCLE_TRACKER / M7_TASK_C_FIX2）、Tracker 隔离 store（`._m7_source_tracker_demo/tracker.sqlite`）、源码（`sources/wu_promotion.py` / `cnso.py` / `gso.py` / `pipeline/source_tracker.py` / `sources/probes.py`）。**未为完成任务重复全面来源调查。**

---

## 0. 结论速览

| 来源 | 真实早期线索？ | 早期→具体 对应？ | 稳定来源锚？ | 当前 Tracker 支持？ | 判断 |
|---|---|---|---|---|---|
| **Wu Promotion** | ✅ **是**（巡演公告 = 日期区间+城市列表） | ⚠️ **同源瞬时**（同文内）；**跨期时序未取证**；**跨源**（公告→Verbier 外部站）有真实现成单 N 证据 | ❌ 无逐场锚：**同一公告 URL 对应多场次**；F/P 键跨 time 成熟会变 | ❌ 未接线 | **值得观察 + 条件性最小接线（低优先）** |
| **CNSO** | ✅ **是**（演出活动散文公告，日期+场馆但常无时间） | ⚠️ **双表面分离**（公告 prose vs 日程卡），**两表面无共享锚**；无真实跨表面配对 | ❌ 公告与日程是**不同 source_url / 不同表面**，无同一事件共享键 | ❌ 未接线 | **双表面需各自追踪**；无配对证据 → 只观察 |
| **GZSO** | ❌ **未发现**（季节系列页直接枚举具体日期场次，URL=日期） | —（无独立早期表面） | ✅ **强锚**：`portfolio/concert-{date}/index.html` = URL 即日期，逐场唯一、天然稳定 | ❌ 未接线 | **无生命周期案例可审计**；只观察（其价值在 Discovery，非生命周期） |

核心判词：**三源均未被当前 Tracker 接线**（registry 仅 gzdjy + cpo，见 §3）。它们的「生命周期价值」形态各不相同：Wu 是**真实但弱锚 + 跨源佐证**，CNSO 是**双表面无共享锚**，GZSO 是**无早期表面（无生命周期可审）**。均**不足以支撑一个新的 MATURED 链路**，也不应为此开发。CPO C-Fix2 的 `(source,event_date,venue)` 精确键**不能**直接推广到这三源（§4.3）。

---

## 1. 三源各自的生命周期真实案例与证据

### 1.1 Wu Promotion —— 真实「公告」与「具体场次」，但结构上是 1:N 且常为跨源

**早期线索（真实存在于官方面）**：
- 首页 Tour slider（`parse_homepage_windows`）只给**巡演标题 + 日期区间**（如 "Jan Vogler China Tour **Dec 3rd to 14th**"，见 fixture `tour_slider.html`）。
- `/en/news/{id}` 文章正文常只有**日期区间 + 城市列表 + 外部购票链接**（Case E 实证：Jan Vogler / Lisiecki / Eifman 均「仅区间 + 城市，无逐场」）。
  - 证据：`_wu_case_e_evidence/` 采样；M7_WU_CASE_E §B 表。→ **这些文章当前产出 0 个具体场次 Event**，不是解析缺陷，是官方未公布逐场。

**具体场次（真实存在，来自同一篇文章内的逐场散文）**：
- 12 Cellists（`news_1432`）：`extract_stop_events` 实证产出 **2 个**具体场次：
  - `上海 2026-07-05 上海东方艺术中心`（event_id `753bed09…`）
  - `广州 2026-07-02 星海音乐厅`（event_id `866f42e0…`）
- Gerstein（`news_1436`）：**2 场**（广州 2026-09-24 星海；深圳 2026-09-26，venue 缺→NEEDS_CHECK）。
- Khatia（`news_1437`）：**3 场**（广州 2026-11-12 20:00；深圳 2026-11-13 20:00；上海 2026-11-15 19:30）——**带 start_time 的 Form-B 场次**。

（以上为本审计用既有 fixture 复跑 `build_events_from_article` 实测，0 改代码。）

**生命周期形态判定**：
1. **早期→具体 的「同源时序」未穿到跨探测**：当前 `run_wu_promotion.py` 是**一次 fetch 内**把一篇文章**瞬间**转成具体 Event——文章被取到时若逐场已在正文，就直接产具体场次；若只有区间+城市（Case E 三巡演）就产 0。**不存在一个「先记公告为 lead、下轮再核对补具体」的跨探测状态留存** ⇒ 早期线索与具体场次**在同一篇文章内共存**，不是两个被时间分隔的成熟化状态。
2. **1:N 确证**：**一条公告 → 多城多场**（1432→2、1436→2、1437→3）。这是任务「一条早期线索对应多个具体场次」的正例，但它是**同一采集步骤内**的多行展开，不是一条 lead 随时间裂变成多场。
3. **跨源佐证（重要区分）**：Wu 公告 → Verbier 逐场是**跨来源只读佐证**，不是同源生命周期：
   - `news_1448`（wupromotion）→ 直链 `www.verbierfestivalshenzhen.com/en/news/index-95.html`（`verbier_festival` 源）→ **27 场具体场次**（M7_WU_B2，27/27 真实运行）。
   - `news_1441` → 链 `verbierfestival.com`（瑞士官方站，第二版式，未建解析器）。
   - 这是「公告（源 A）指向另一域名（源 B）的逐场」——**成熟化发生在外站，事件身份归属 `verbier_festival` 而非 wu**，跨源、非同一 `source`，故**不属于 Tracker 的同源 MATURED** 范畴（同 §4.3 交叉源不可并入）。

**来源锚稳定性**：
- 具体场次 `source_url` = 公告文章 `/en/news/{id}`（12 Cellists 两场、Gerstein 两场、Khatia 三场**共享同一文章 URL**）。⇒ **同一 URL 对应多个逐场事件** = 与 CPO 相同的「共享 URL 非逐场锚」情形（CPO C-Fix2 §1.2 已明确禁止假定一 URL 一场）。
- 事件键：Form-A（无 time）走 **P-key**（含 `source_url`），Form-B（有 time）走 **F-key**（**不含** source/source_url）。**同一场次若先以 Form-A（P-key）出现、后补 time 变 Form-B（F-key），event_id 必然变化** —— 与 CPO P→F 成熟边界同构。Tracker 的 `source:event_id` 键下，这会表现为 **CREATED+MISSING** 而非 MATURED（M7_SOURCE_LIFECYCLE_TRACKER §3.3 已如实注明该限制）。

### 1.2 CNSO —— 双表面分离，无共享锚的真实案例**

CNSO 官方有两个不同表面：
- **演出活动新闻散文**（`/zgjxyt/ychd/xwdt.shtml`）：`extract_concert` 从散文提取「日期 + 北京场馆」，常**无具体开场时间**，`source_url = 文章 URL`，`candidate_id="cnso-{url-tail}"`。产物为 NEEDS_CHECK 级（时间常缺）。
- **演出日程卡**（`/zgjxyt/ycrc/ycrc.shtml` + 分页）：`schedule_item_to_event` 以**日历身份（date/title/venue/detail URL）为权威**，`source_url = 逐场 detail_url`（`/zgjxyt/ycrc/{6位}/{slug}.shtml`）。真实运行 17 场 / 0 错误（M7_CNSO_SCHEDULE_RUNTIME_INTEGRATION，RUN 7a21c6ed）。

**生命周期形态判定**：
1. 散文新闻（prose、可能无时间）**语义上像「早期线索」**，日程卡（有确定日期+URL）**像「具体场次」**。但二者是**两个互相独立的表面**：
   - **`source_url` 不同**（文章 URL ≠ 日程 detail URL）。
   - **`candidate_id` 不同**（`cnso-{article slug}` vs `cnso-schedule-{detail slug}`）。
   - **event_id 不同**（build_event 走不同 candidate；即便同场次，散文面常无 time 走 P-key、日程面有/无 time 走对应 key）。
2. **没有真实跨表面配对证据**：报告与 fixture 未记录「某散文公告 → 同一场次日程卡」的映射。日程卡是权威面，散文是次要发现面，**二者从不同入口各自成 Event**。
3. 日程卡本身的「成熟」观测（如 12-18 由 need-check 缺曲目 → 详情页补曲目后 CLASSICAL/VERIFIED，M7_CNSO_SCHEDULE_RUNTIME_INTEGRATION §3）是**字段补全**（详情页 supply 进展），不是**身份从 lead 到 concrete 的成熟化**——它始终是同一日程卡 identity，只是 `program`/`classify` 结果变了。对应 Tracker 是 **UPDATED / field_enrichment** 而非 MATURED。

**来源锚稳定性**：日程卡 detail URL 逐场独立、结构稳定 ✓；散文文章 URL 逐篇独立。但**两表面之间无共享锚**，无法把「某散文 lead」与「某日程 concrete」在身份层关联。

### 1.3 GZSO —— 未发现「早期→具体」生命周期案例

- 秋季系列页（subscription / festival / pops / happy-hour）**直接枚举具体日期场次**：每个 concert 的 URL = `portfolio/concert-{YYYY-MM-DD}/index.html`，**日期即 URL**（`gso.py` `DiscoveredConcert.slug_date`）。
- 逐场详情页 = 一页一音乐会，字段完整（date/time/venue/price/cast/program）。真实运行 25 场（M7_GSO_XINGHAI_RUNTIME_ACTIVATION，RUN 83908d47）。
- **不存在「无具体日期的项目预告/乐季 lead」表面**：季节系列页的粒度已经是「每场一个确定日期 + URL」。没有任何「先给项目名/乐季，后定具体场次日期」的两阶段发布形态可审计。

⇒ **GZSO 没有可审计的同源生命周期案例**。其价值在 Discovery（STRUCTURE / 一次性枚举 25 场），不在「lead→concrete 成熟化」。按任务「若不存在真实早期到具体案例应明确报告，不用推测补齐」→ **明确报告 GZSO 未发现**。

---

## 2. 早期记录 ↔ 具体场次的对应证据（真实）

| 来源 | 早期记录 | 具体场次 | 对应性质 | 证据 |
|---|---|---|---|---|
| Wu | 12 Cellists 巡演公告（slider 区间 07-01..10 + 文章） | 上海07-05 / 广州07-02 | 同文多场（1:N，瞬时） | `fixtures/wu_promotion/news_1432.html` 复跑实测 |
| Wu | Khatia 公告 | 广州11-12 / 深圳11-13 / 上海11-15 | 同文多场（1:N，瞬时） | `news_1437.html` 复跑实测 |
| Wu | Jan Vogler / Lisiecki / Eifman 公告（仅区间+城市） | **0 场** | 官方未公布逐场（0 如实） | Case E §B 采样 |
| Wu→Verbier | news_1448 公告 | vbs 源 27 场 2027-02-09..18 | **跨源**（非同源） | M7_WU_B2（27/27 真实运行） |
| CNSO | 演出活动散文（news xwdt） | —（散文面） | **表面分离**，无配对 | `cnso.py` 双 surface |
| CNSO | 演出日程卡（ycrc） | 17 场具体场次 | 权威面自成 Event | M7_CNSO §2.4（RUN 7a21c6ed） |
| GZSO | — | 25 场 2026-12..2027-07 | 无早期表面 | M7_GSO_XINGHAI §A.4 |

---

## 3. 当前 Tracker 的支持程度（真实现状）

- `_PROBE_REGISTRY`（`scripts/run_source_tracker.py:48-51`）= **仅 `gzdjy` + `cpo`**。
- `sources/probes.py` 只有 `probe_gzdjy` / `probe_cpo`，**没有 wu / cnso / gso 探测器**。
- 隔离 store `._m7_source_tracker_demo/tracker.sqlite` 实测：仅 `cpo` 14 条 early-lead 实体（0 concrete）+ `gzdjy` 1 次 EMPTY 探测。**三审计源均无任何 Tracking 记录。**

⇒ 对 Wu/CNSO/GZSO，当前 Tracker **完全不支持**——它们从没进入过 source_tracker。审计的「支持程度」只能评估为「若接线会如何」，并在 §4.3 给出为何**不宜照抄 CPO 匹配键**。

---

## 4. CREATED / UPDATED / MATURED / MISSING / AMBIGUOUS 实际适用性

### 4.1 各状态在三源的真实适用

| 状态 | Wu | CNSO | GZSO |
|---|---|---|---|
| **CREATED** | ✅ 适用（每部巡演首次取到，作为 lead/或直接具体场次） | ✅ 适用（日程卡 / 散文各成实体） | ✅ 适用（25 场各 CREATED） |
| **UPDATED / field_enrichment** | ✅ 适用（同文 form-A→补 time 属键变，见下；program 补全属 UPDATED） | ✅ **主适用**（日程详情页 supply 进展→program/classify 变 = UPDATED/enrichment，如 12-18） | ✅ 适用（program 刻意不落库，price/cast 稳定→少 UPDATED） |
| **MATURED_TO_CONCRETE** | ⚠️ **键变不可达**（form-A P-key → form-B F-key，`source:event_id` 下变 CREATED+MISSING，同 CPO C-Fix2 文档化限制） | ⚠️ **不适用**（双表面无共享锚；同日程卡内无 lead→concrete 身份变） | ❌ 无 lead，无从成熟 |
| **MISSING** | ⚠️ 弱证据（巡演结束后停更=自然缺场，但 current Tracker 无法区分「巡演下线/结束」vs「feed 截断」；且 route-A discovery UNKNOWN） | ⚠️ 同上（feed 面变化 vs 真下线不可分） | ⚠️ 同上 |
| **AMBIGUOUS** | ⚠️ **超出一对一**：一条公告→多场，`(source,event_date,venue)` 在「公告 lead 实体」上**无单一 date+venue** 可言；若把每场都当 lead 又失去「一公告多场」语义 | ⚠️ 无共享锚，无从判 AMBIGUOUS | — |

### 4.2 明确：Wu 的「1:N」不是 CPO 的「唯一 MATURED」

CPO C-Fix2 的 MATURED 是「**1 条 lead → 恰好 1 条 concrete（(source,event_date,venue) 唯一）**」。Wu 的真实形态是「**1 条公告 → N 条具体场次**」，且这些具体场次共享公告 URL。**直接把 CPO 的 `(source,event_date,venue)` 键套到 Wu 上会失败**：Wu 的 lead 是公告（无单一日/单一场馆），concrete 是 N 条不同 (date,venue)。这不是「多候选→AMBIGUOUS」，而是**层级不对齐（公告 vs 场次，1 对 N）**。

### 4.3 为何不可照抄 CPO 匹配键（任务 §三「不要把 CPO 的匹配键直接推广」）

- **CPO**：lead 与 concrete 是**同源两表面**（季节卡 vs art_1701），共享 `(event_date,venue)`，且同表面内 `(date,venue)` 唯一。
- **Wu**：lead（公告）与 concrete（场次）**同一采集步骤内瞬时共存**，且 concrete 共享公告 URL / 是 1:N ——`(source,event_date,venue)` 对「公告」无意义。
- **CNSO**：lead（散文）与 concrete（日程卡）是**两个表面、两组 URL**，无 `(event_date,venue)` 级共享锚（散文常无 time/无逐场 URL）。
- **GZSO**：无 lead，无键可评。

⇒ **CPO 的键是该源独有形态的产物；三审计源没有可安全复用的同类键。**

---

## 5. 无法安全匹配的案例与原因

| 案例 | 为何无法安全匹配 |
|---|---|
| Wu Jan Vogler 公告 → 具体场次 | 官方只有区间+城市，无逐场 day/venue；按区间推日/按城市推馆违反「不补造」（Case E §D） |
| Wu 公告 URL 作为逐场锚 | 同一 `/en/news/{id}` 对应多场（12 Cellists 2 场、Khatia 3 场）→ 同 CPO「共享 URL 非逐场」实锤 |
| Wu form-A→form-B | time 进入 F-key 指纹，event_id 变 → 无法在同一 `source:event_id` 内 MATURED |
| Wu→Verbier | 跨源（`wu_promotion` vs `verbier_festival`），事件身份归属外站，非同源生命周期 |
| CNSO 散文↔日程卡 | 无共享锚（URL/ID 全不同）；无真实配对数据可证「同一场」 |
| CNSO 同场次双面 | 若同一音乐会同时以散文与日程卡入链，会是**两条不同 Event**（不同 source_url/ID），跨面合并缺证据 |
| GZSO | 无 lead，无从谈起 |

---

## 6. 哪些来源值得继续验证 / 只观察 / 不应开发

### 值得「继续验证」（低优先，条件性）
- **Wu**：维持低频观察点（Case E §D 已定）——一旦 Jan Vogler / Lisiecki / Eifman 的官方文章正文出现 "on the Nth at VENUE" 逐场锚，现有 `extract_stop_events` 会**自动**产出具体场次 Event（无需改代码）。这是唯一有真实「公告→具体」演化的源。
- **Wu→Verbier 观察点**（M7_WU_B2 §七）：一旦 szyyt 官网把 2027 Verbier 场次挂上卡片页，与 `verbier_festival` 源形成**跨源同场候选**——走既有跨源匹配/提示链路，**不做同源生命周期**。

### 只观察（不做生命周期开发）
- **CNSO**：双表面各自价值明确（日程卡=权威 concrete；散文=发现面），但**无共享锚、无跨表面配对需求**。其「成熟」是字段补全（UPDATED/enrichment）与 discovery 进展，**不需要 MATURED lead→concrete 链路**。保持现状。
- **GZSO**：无生命周期案例（§1.3）。其价值是 Discovery 枚举与跨源佐证（GSO↔星海），**不是生命周期**。保持现状。

### 不应开发
- **不从三源搭新的泛化生命周期框架 / 新匹配键**：三源均无「同源、共享唯一锚、有真实跨期 lead→concrete」的完整案例可支撑（§4.3、§5）。
- **不为 Wu 的瞬时 1:N 造 lead→concrete 时序**：公告与场次同文共存，强行拆成两态是**为不存在的时间分界造数据**。
- **不做任何跨源合并 / 跨面配对**（无证据支撑）。

---

## 7. 值得新增的最小能力（及其真实数据证据）

基于证据，我**仅建议一项最小、无代码的运营动作**；**不建议任何新匹配/新探测器开发**：

1. **（建议）把已经真实产生逐场具体场次的 Wu 售票口作为「人工/配置级观察点」登记**，而非代码：
   - 证据：12 Cellists / Gerstein / Khatia 三篇文章已用既有 adapter 产出具体场次（§1.1 实测）；Verbier 27 场已由 `verbier_festival` 产出（M7_WU_B2）。
   - 动作：低优先，把 Case E 的观察点（3 个巡演文章低频复检）纳入一个**非代码的巡检清单**即可。**不写探测器**。

2. **（不建议）新增 wu / cnso / gso probe 到 `_PROBE_REGISTRY`**：
   - Wu：若接线，需先解决「公告 lead 的键不是 (source,event_date,venue)」与「form-A→form-B 键变」两个缺口（§4），否则 MATURED 不可达、只会产 CREATED+MISSING 噪声。为不存在的时间分界而开探测器，超出证据范围。
   - CNSO/GZSO：无同源生命周期案例可跟踪，接线无增量收益。CNSO 的 UPDATED/enrichment 已由既有 Runtime 细节页重跑覆盖，无需 Tracker 双份。
   - 证据底线：**没有任何一条真实数据表明三源存在「需跨探测追踪的 lead→concrete 时序」**（Wu 是瞬时同文或跨源；CNSO 是双面分离；GZSO 无 lead）。依据任务「数据不足应报告而非强实现」。

---

## 8. 边界遵守确认与自审

- ✅ 未改任何文件（本次为纯只读审计 + 新增本报告 .md）。
- ✅ 每个成熟化/案例均有真实证据（fixture 复跑、历史报告、store 查询、源码）。
- ✅ 匹配键结论有实际样本支持（Wu 共享公告 URL 多场；CNSO 双 URL；GZSO 无 lead）。
- ✅ 明确区分：**同源生命周期**（CPO 为唯一正例；Wu 无跨期同源；CNSO 双面分离；GZSO 无）vs **跨来源只读佐证**（Wu→Verbier；GZSO↔星海）vs **Event 身份**（F/P 键语义）vs **M4 推荐资格**（is_concrete_session 闸门，不被本审计触碰）。
- ✅ 未把跨源佐证误当同源生命周期（§1.1/§1.3/§4.3 显式分离）。
- ✅ 未把候选线索误当具体 Event（Jan Vogler 等「区间+城市」明确记为 0 具体场次）。
- ✅ 未提出超出证据范围的开发建议（§7 明确「不建议开发」；仅一项无代码运营观察点）。

**最终结论**：**Wu Promotion 值得继续验证（低优先、维持低频观察、条件性自动成 Event）**；**CNSO、GZSO 只观察，不做生命周期开发**；**三源均不应新增 Tracker 探测器或新匹配键**。没有证据支持为三源开新的生命周期能力，依据「数据不足应报告而非强实现」原则，明确不开发。
