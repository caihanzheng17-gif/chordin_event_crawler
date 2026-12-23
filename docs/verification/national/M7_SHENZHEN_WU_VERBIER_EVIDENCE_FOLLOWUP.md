# M7_SHENZHEN_WU_VERBIER_EVIDENCE_FOLLOWUP — 深圳 Wu×Verbier 早期线索→具体场次 只读核验

- 日期：2026-12-04（Asia/Shanghai）
- 性质：**只读核验**，复用既有真实 fixture / 报告 / 源码 / 隔离运行数据，不重新大规模访问网站。（`news_1441/1448`、`programme_2027.html` 均为已捕获的真实页面；Verbier 27 场为既有隔离 Runtime 数据。）
- 边界遵守：**不自动合并**、不改 F-id/P-id、不改 Frozen Core、不新增采集器、不更新 current_run、不发布。
- 交付：本报告。执行者自审见 §6。

---

## 0. 结论速览

| 项 | 结论 |
|---|---|
| **Wu 深圳 Verbier 公告是否真实存在** | ✅ 是：`/en/news/1448`（"Pre-sale Opens for Shenzhen Verbier Festival 2027!"，中国站直链）与 `/en/news/1441`（"Programme is Released!"，瑞士站直链）两份公告已真实捕获。另有 `news_1411` 为 **2026 首秀**（1/30–2/8，21 场），非同项目。 |
| **related-source dispatch 实现** | ✅ 已实现（`sources/related_sources.py`），已用真实页面端到端验证（`test_wu_b2_real_dispatch`）；**但未接入任何 Runtime**（仅 Wu 解析填充 `article.related_links` + 测试触发），Verbier 现为**独立** Runtime。 |
| **Verbier 27 场隔离数据** | ✅ 真实：`run_verbier_festival.py` 独立产出 27 Event，2027-02-09..18。场馆 = 深圳音乐厅 21（18 演奏大厅 + 3 小剧场）+ 安托山 5 + 1 无场馆（元宵夜 22:30 盲盒）。 |
| **公告 ↔ 具体场次对应** | ✅ 总量对齐：公告「27 场 / 5 安托山」与具体数据 **27 / 5 完全一致**；日期窗 2027-02-09..18 与公告一致。**唯一细微差**：公告「22 场深圳音乐厅」= 具体 **21 场具名深圳音乐厅 + 1 场无场馆盲盒**（需把盲盒计入音乐厅才得 22，具体页未明示其场馆）——见 §3.2。 |
| **其他来源佐证** | ⚠️ **深圳音乐厅（szyyt）Discovery 卡片面当前未挂出** 2027-02-09..18 Verbier 场次（fixture 核实 0 命中；B2 §七同）→ **暂无 szyyt 同场跨源候选**。 |
| **匹配候选 / 证据 / 缺口** | 候选=公告→独立站逐场页的**跨源**关联（非同源生命周期）；链接锚=直链节目页 URL（同一 `source_url`）；缺口见 §5（dispatch 未接线 / 盲盒场馆未证实 / szyyt 未证 / 1441→verbierfestival.com 第二版式无解析 / 无逐场跨源身份匹配）。 |

---

## 1. Wu `/en/news` 深圳 Verbier 项目公告（真实证据）

### 1.1 捕获的三条相关公告（fixture 均来自真实响应）

| news_id | 标题 | 直链外部站 | 版式 | 项目 |
|---|---|---|---|---|
| **1448** | "Pre-sale Opens for Shenzhen Verbier Festival 2027!" | `www.verbierfestivalshenzhen.com/en/news/index-95.html` | 中国专站（微信图文） | **2027 深圳**（2/9–2/18） |
| **1441** | "Shenzhen Verbier Festival 2027 Programme is Released!" | `verbierfestival.com/en/shenzhen-verbier-festival-2027/` | 瑞士官方站（WordPress） | **2027 深圳**（2/9–2/18） |
| 1411 | "Verbier（2026 中国首秀）" | —（早期公告，正文 1/30–2/8、21 场） | — | **2026 首秀**（不同项目，非 2027） |

（来源：`fixtures/wu_promotion/news_1441/1448/1411.html`；M7_WU_B2 §2.1/§2.2。）

### 1.2 news_1448 公告的关键早期线索证据（正文）

- **场次总数**：`"Among the 27 concerts, 22 will be staged at the Shenzhen Concert Hall, and 5 at Antuoshan Public Cultural Center."`（fixture news_1448.html:188）
- **直接链接**：`"For details of the 27 concerts, please refer to the link: https://www.verbierfestivalshenzhen.com/en/news/index-95.html"`（:190）
- 附外部渠道：深圳音乐厅官网 `www.szyyt.com` 等（:197）。

⇒ **公告提供了「早期线索」三要素**：场次总数（27）、场馆分布（22+5）、**唯一直接链接指向逐场节目页**。这正是「早期线索（公告）→ 具体场次（独立站逐场节目页）」的真实对应。

### 1.3 news_1441（第二公告）——第二版式，未解析

news_1441 链接到瑞士母站 `verbierfestival.com/en/shenzhen-verbier-festival-2027/`（WordPress 版式）。该页已取证（`_m7_wu_b2_evidence/verbierfestival_com_2027_live.html`），但**未为其建解析器**（B2 §九准确声明）——本核验不新增采集器，维持该边界。

---

## 2. related-source dispatch 实现核验（只读）

### 2.1 实现（`sources/related_sources.py`）
- `extract_related_links(article_html, url)`：仅取**文章正文段落区**（`conHide` 后的 `<p>`）内的 `<a>` 锚；仅保留 http(s) 无凭据解析后的绝对 URL；去重、去 fragment。产出 `RelatedLink{announcement_url, target_url, anchor_text}`。
- `dispatch_related_links(links, registrations)`：对每个直链按 **hostname 精确匹配**（`(urlsplit(...).hostname or "").lower().rstrip(".")` 后查 `registrations`）；未注册 host → `unregistered`（不采）；采集器返回的 Event **必须** `event.source == registration.source` 且 `event.source_url == link.target_url`，否则抛错记入 `failures`。**不递归、不合并字段、不改 provenance。**

### 2.2 接入现状（关键）
- `wu_promotion.parse_article`（:267）在解析时已填充 `article.related_links = extract_related_links(...)`。
- **但没有任何 `run_*.py` 调用 `dispatch_related_links`**（grep：仅 `related_sources.py`、`wu_promotion.py`、两个测试文件引用）。
- 端到端真实验证发生在**测试** `test_wu_b2_real_dispatch.py::test_full_chain_announcement_dispatch_to_verbier_collector`：news_1448 正文唯一外链 → `www.verbierfestivalshenzhen.com`（精确 host，不做 www. 抹平，:151-155）→ verbier 采集器 → **27 Event**。
- **Runtime 侧**：Verbier 经**独立** `run_verbier_festival.py` 直接抓取 `index-95.html`，`source=verbier_festival`（`verbier_festival.py` docstring 明示「runs as an INDEPENDENT source… never depends on Wu running first」）。**dispatch 是已验证的库能力，未作为自动化链路接入运行。**

⇒ **结论**：dispatch 实现真实、可复用、已真实页验证；但它是**库 + 测试**，不是运行链。公告→派发→采集的自动化仍在「测试级」而非「Runtime 级」。

---

## 3. Verbier 27 场隔离数据核验（真实，venue/date/time 逐项）

### 3.1 数据来源
- `fixtures/verbier_festival/programme_2027.html`（与实时重抓字节一致，MD5 `bf067f8e…`，B2 §2.1）。
- 隔离运行 `run_verbier_festival.py`：OFFLINE/REAL 各 **27/27** Event，rebuild OK（B2 §五）。

### 3.2 场馆分布（本核验用 adapter 复跑 fixture 实测）

| 场馆 | 场次 | 细项 |
|---|---|---|
| **深圳音乐厅** | **21** | 演奏大厅 18 + 小剧场 3 |
| **安托山公共文化中心音乐厅** | **5** | — |
| **无场馆（盲盒）** | **1** | 2027-02-14 22:30 "Valentine's Concert"（venue=None，价格未公布，如实） |
| **合计** | **27** | 2027-02-09 .. 2027-02-18 |

- **与公告的对应**：公告「27 场 / 5 安托山」= 具体 **27 / 5** ✅ 完全一致；日期窗 2027-02-09..18 ✅ 与公告一致。
- **「22 场深圳音乐厅」的对账**：具体数据 **21 场具名深圳音乐厅 + 1 场无场馆盲盒**。**把盲盒计入音乐厅才得 22**——但具体节目页**未明示盲盒场馆**（venue=None，honest）。⇒ 公告的 22 与具体数据的 21+1 在**假设盲盒属音乐厅**下对齐，属**合理的跨源对账**，但盲盒场馆未被具体页证实（证据缺口②，§5）。**不因「看起来对」就伪造场馆。**
- 日期时间：逐场 11:00/14:30/19:30/20:00/22:30，完整（B2 §六）。

### 3.3 字段诚信（`verbier_festival.py`）
- ticket_status **恒 UNKNOWN**（页面无票态 token，不推断）。
- 缺失字段留 None → validate() 标 NEEDS_CHECK；盲盒无场馆/无价如实留空。
- 只读页面明确写出的字段；不自动扩日期区间。

---

## 4. 早期线索 ↔ 具体场次 的匹配候选、证据与缺口

### 4.1 匹配候选（候选关系，非自动合并）
- **线索侧**：`wu_promotion`（`news_1448`）公告 = 「27 场 / 22+5 / 直链程序页」。
- **具体侧**：`verbier_festival`（`index-95.html`）逐场节目页 = 27 场具名 session（source=verbier_festival）。
- **关联锚**：公告正文**唯一直接链接** = 节目页 URL；采集后 Event `source_url` 即该 URL（identity 一致于链接锚）。
- **性质**：这是 **跨来源只读佐证 / 跨来源关联候选**（`wu_promotion` vs `verbier_festival` 两个独立来源），**不是同源生命周期成熟化**——与 M7_ALL_SOURCE_LIFECYCLE_APPLICABILITY_AUDIT §11.1「Cross-source evidence ≠ MATURED」一致。

### 4.2 证据（真实）
1. 公告 27 / 5 = 具体 27 / 5（§1.2 / §3.2）。
2. 日期窗 2027-02-09..18 = 具体逐场同日窗（§1.2 / §3.2）。
3. 关联锚稳定：`https://www.verbierfestivalshenzhen.com/en/news/index-95.html` 在公告与具体 Event `source_url` 中一致（`test_wu_b2_real_dispatch` :142）。
4. 端到端 dispatch 已真实页测试通过（27 Event，source/source_url 守恒）。

### 4.3 缺口（尚未解决，候选关系是「可用但未投产」）
1. **dispatch 未接入 Runtime**：公告→派发→采集的自动化仍只在测试层。现链路靠**独立** `run_verbier_festival.py` 直抓。
2. **盲盒场馆未证实**：公告「22 深圳音乐厅」需将元宵夜 22:30 无场馆盲盒计入，具体页未明示其场馆。
3. **深圳音乐厅（szyyt）未佐证**：szyyt Discovery 卡片面当前未挂 2027-02-09..18 场次（fixture 核实 0 命中；B2 §七）→ 无 szyyt 同场跨源候选，也无场馆互证第二来源。
4. **news_1441 → verbierfestival.com 第二版式无解析**：两条公告链两个 host（中国站/瑞士站），仅中国站版式有采集器。
5. **无逐场跨源身份匹配**：Verbier 27 场与任何后续 szyyt 场次若要关联，须走既有跨源匹配（只读，不自动合并）；当前无候选可匹配。

---

## 5. 约束遵守 & 取值边界（实际行为，非仅声明）

- **不自动合并**：Verbier 27 场均 `source=verbier_festival`、独立 identity；未与任何 szyyt/wu 场次合并。
- **不改 F-id/P-id**：`make_event_id` 未经本核验改动；identity 规则原样。
- **不改 Frozen Core / 不新增采集器**：未加第三人称解析器（`verbierfestival.com` 版式仅取证、不解析）。
- **不更新 current_run / 不发布**：全程只读 + 本报告；未触碰 M4/正式交付。
- **不作为「生命周期成熟化」**：明确该候选是跨来源；Wu 公告与 Verbier 具体场次分属两源，`source:event_id` 键在 `wu` 下无从「成熟」到 `verbier_festival`（与既有审计结论一致）。

---

## 6. 执行者自审

- ✅ 每项关键判断有真实证据（fixture 复跑、报告、源码、运行数据），无推测补齐。
- ✅ 未把「候选线索」当「已确认 Event」：Verbier 27 场为独立源真实数据；公告为线索；szyyt 无佐证如实记为「无候选」。
- ✅ 未把「跨来源佐证/派发」误当「同源生命周期成熟化」（§4.1/§5）。
- ✅ 盲盒场馆未证实 → 如实保留 venue=None，未伪造、未把「22=21+1」写实为「具体页证实」。
- ✅ dispatch 为「已实现+已测试+未接线 Runtime」如实分层，不虚报为生产能力。
- ✅ 未提出超出证据范围的开发建议：**本核验不新增采集器、不接线 dispatch、不建匹配**；仅报告候选与缺口。
- ✅ 只读：零代码改动。

**下一步（观察，非本任务开发）**：
- 维持 szyyt 低频复检：若 szyyt 官网卡片面挂出 2027-02 Verbier 场次 → 与 `verbier_festival` 形成**跨源同场候选**，届时走既有跨源匹配（只读、不合并）。
- dispatch 若产品需要「公告→派发→采集」自动化，另立项（属 Runtime 集成，不在本只读范围）。

---

*交付物：`M7_SHENZHEN_WU_VERBIER_EVIDENCE_FOLLOWUP.md`。证据索引=§1-§3；匹配候选/证据/缺口=§4；自审=§6。交由 ChatGPT 总控验收；不安排默认交叉复审。*
