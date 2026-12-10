# V1.4-B2 · Guangzhou New-City Pilot — Qwen Independent Source Recon

日期: 2026-09-21
角色: 独立事实调查线（与 DP 并行，未读取 DP 报告，未参考 DP 结论，不改动仓库）
方法: 只读 Web / HTTP / 页面结构分析。所有声明均来自本人亲自 curl 抓取与解析。

```
QWEN_RECON_STATUS = READY_WITH_CONCERNS
```

独立结论：**广州可通过「星海音乐厅 + 广州交响乐团」两个 Source Adapter 接入现有 Pipeline（新增 2 个独立 Adapter，零 / 极少 Core 改动）。** 真正的结构性障碍来自 **venue 规范化 `split_venue` 对「星海音乐厅」的切分碰撞**（见 §6），而非抓取可行性。第三个独立高价值古典 Source **暂不推荐**（见 §7）。

---

## 0. 调查范围与方法独立性

本人亲自抓取并解析的证据：
- `https://www.gso.org.cn/**`（GSO 官方，WordPress，服务端渲染）首页 + 大小乐季页 + 单场节目页
- `https://www.xinghai.org.cn`（星海 SPA 壳，`umi.*.js` bundle）
- `https://www.concerthall.com.cn/xinghaiconcert/**`（星海票务 SPA，`thvendor/ticket-easy` 平台）+ 其 bundle
- `https://ticketonline.ticket-easy.cn/thvendor/ticket/**`（现场 API 探针）
- `www.gzdjy.com` / `gzdjy.org`（广州大剧院域名的真伪核查）

三条独立 background agent 深挖线（星海 API 逐字段 / GSO 当前乐季全量表 / 广州第三源全景扫描）在我完成主体证据采集时仍在运行，未作为本报告结论依据；本报告证据全部来自上述亲自抓取的源。凡我未能亲自逐字段确证的细节点，一律标 **UNKNOWN / NEEDS_FURTHER_RESEARCH**，不臆造。

---

## 1. Source Overview

| Source | Official | Active | Structure | Data Quality | Classical | Ticket | Dedup | Cost | Decision |
|---|---|---|---|---|---|---|---|---|---|
| 星海音乐厅 Xinghai (concerthall.com.cn / xinghai.org.cn) | ✅ 官方确认 | ✅ 活跃 | SPA ID 化票务 API（Ticket-Easy `thvendor`）| 高（日场次结构化）| ✅ 主场古典 | ✅ 票价/在售态（票务侧）| ⚠️ venue 切分碰撞 | 低-中（可复用 SSO 机制）| **READY_WITH_CONCERNS** |
| 广州交响乐团 GSO (gso.org.cn) | ✅ 官方确认 | ✅ 活跃（2026/27 乐季在营）| 服务端渲染 WordPress `portfolio/concert-YYYY-MM-DD/` | 高（标题/日期/时间/场地/指挥/独奏/曲目/票价全在页上）| ✅ 古典核心 | 票价✅ / 状态❌ | ⚠️ 与星海跨源重叠 | 低（同 cnso/wu 原型）| **READY_FOR_IMPLEMENTATION** |
| 广州大剧院 (gzdjy.org) | ⚠️ 域名需再审 | ✅ | 服务端 HTML | 中 | ❌ 歌剧/音乐剧主导，古典极少 | ✅ | 高 | 高 | **REJECTED（古典相关性低）/ 仅作补充** |
| `gzdjy.com`（臆测域）| ❌ **被劫持/赌博站** | — | — | — | — | — | — | — | **REJECTED（硬性否定证据）** |
| 广东民族乐团等（民族/青年乐团）| 待 UNKNOWN | UNKNOWN | UNKNOWN | 低 | 中（民族=非纯古典）| UNKNOWN | 高 | 高 | **DEFER** |

---

## 2. 广州交响乐团 GSO — 独立证据（READY_FOR_IMPLEMENTATION）

### 证据
- **官方确认**：`gso.org.cn` 页脚 `<title>广州交响乐团 Guangzhou Symphony Orchestra`；ICP 备案 `粤ICP备07036372号-1`、`粤公网安备44010402000549`（均为广州备案）；官方链接 YMCG / 广州青年交响乐团 / 新浪微博 @广州交响乐团 齐备。
- **活跃性（决定性）**：首页横幅直接列出**当前 2026/27 乐季**，并有 **7 场 2026 + 1 场 2027** 的 `portfolio/concert-YYYY-MM-DD/` 单场页。其中 `2026-09-30`、`2026-10-23`、`2027-07-18` 均为**未来场次**（今日 2026-09-21）。乐季分类齐全：乐季音乐会 / 周日音乐下午茶 / 乐聚星期三 / 节庆音乐会 / 湾区音乐双城季 / 特别制作。
- **URL 规则=天然 Discovery**：`portfolio/concert-2026-10-23/` 日期即 URL，单页一场 → **Event 粒度清晰**，一行一个 Session。
- **字段完整性（亲测未来场 2026-10-23）**：全部来自该页可见正文文本：
  - event_name = 「乐季音乐会 3 · 柴科夫斯基交响特辑」 ✅ CONFIRMED
  - date = 2026-10-23 ✅ CONFIRMED；time = 20:00 ✅ CONFIRMED（文本含「时间：2026-10-23 20:00」）
  - city = 广州（GSO=广州，主场=广州）✅（推断合理，venue 结构化）
  - venue = 星海音乐厅（文本「地点：星海音乐厅 交响乐厅 / 星海音乐厅交响乐演奏大厅」）✅ CONFIRMED
  - ensemble = 广州交响乐团（「演奏：广州交响乐团」）✅ CONFIRMED
  - conductor = 崔琳涵（「指挥：崔琳涵」）✅ CONFIRMED
  - soloists = 法佐·塞依 Faouzi Say（钢琴）✅ CONFIRMED
  - program = 法佐·塞依《大地母亲》（中国首演）+ 柴科夫斯基《D大调第三交响曲》（波兰）Op.29 ✅ CONFIRMED（完整作品+作曲家，古典无疑）
  - ticket_price = 票价：￥380/280/180/80 ✅ CONFIRMED（**Session 专属真实票价**）
  - ticket_status = ❌ **页上无在售/售罄/未开售任何 token** → UNKNOWN（诚实）→ 由 validate 落 NEEDS_CHECK 或由星海票务侧补
  - buy_url = 「在线购票」→ `concerthall.com.cn/...neweventsearchresult.php?keyword=广州交响乐团&type=event`（**星海票务搜索，当前 404**，间接且损坏）⚠️ PARTIAL
  - source_url = `https://www.gso.org.cn/portfolio/concert-2026-10-23/` ✅ CONFIRMED

### 风险
- **Event 粒度**：一条「演出」= 一个 `portfolio/concert-DATE` 页 = **一场**。若某节目包跨多天（如 特别制作 或 双城季），是「一页一天」还是「一页多 Session」需逐场确认——从抽样看是**一页一天**，属**一 Event 一 Session**，正合现有模型。
- **City 风险（重点）**：「湾区音乐双城季（GBA Twin-City）」标题暗示跨城（广州+深圳/香港/澳门）。GSO 主场在星海（广州），但**双城季可能含非广州场** → 需按 venue/节目单逐场判定 city，**不可按标题/URL 猜测**（与 KAJIMOTO 的中国过滤同一纪律）。
- **买票中转且损坏**：GSO 页给的购票链接是星海票务的**搜索 URL，实测 404**。GSO 自身不暴露 ticket_status。**票价在 GSO 页**，但**售票态与购票落地必须依赖星海票务侧** → 两源互补。
- **Ticket_Status 缺失**：GSO 单独接入时 ticket_status 恒 UNKNOWN → 全靠 validate NEEDS_CHECK / freshness，属「program discovery + price」层，非有票核心层。

### Missing Information
- 双城季的非广州场清单、单页多 Session 的确证、未来场全量列表的抓取规模（待深挖 agent 补充）。

### Recommendation
**READY_FOR_IMPLEMENTATION。** 实现映射到仓库内已证实的 **cnso.py / wu_promotion.py「乐团官方节目 Discovery」原型**，且数据质量严格优于 CNSO（GSO 有显式日期/时间/场地/**票价**，CNSO 只有散文）。推荐**自家 `_canonical_venue` 归一化 + 自家日期/时间/票价正则**，达标后走现有 build_event → normalize → classify → validate → dedup。

---

## 3. 星海音乐厅 Xinghai — 独立证据（READY_WITH_CONCERNS）

### 证据
- **官方确认**：存在两个官方表面：
  1. `https://www.xinghai.org.cn`（SPA 壳，`<title>星海</title>`，`umi.*.js`）
  2. `https://www.concerthall.com.cn` 根自动 301 → `/xinghaiconcert/index.html`（SPA，`static/index-*.js`）
  - GSO 官方页把 `concerthall.com.cn` 作为「在线购票」目标，互证其为星海官方票务域。
- **平台关键发现（高价值）**：`concerthall.com.cn` 的 SPA bundle 现读至 `thvendor/ticket/scheduleDateList.xhtml`、`thvendor/ticket/listScheduleByDate.xhtml`，与前端对话域 **`https://ticketonline.ticket-easy.cn`**。**这正是与现有 `sources/sso.py`（上海交响）同一票务平台族（Ticket-Easy `thvendor`）**：现场探针 `ticketonline.ticket-easy.cn/thvendor/ticket/*.xhtml` 返回 SSO 同款 JSON `{msg, errcode, data, success}`，`errcode 1125`（此处=「项目Id不能为空」，参数校验）。→ **星海 Adapter 可近乎逐字复用 SSO 的 transport / errcode / session 机制**，成本低。
- **Event 粒度假设**：bundle 暴露「按日期列出场次」（`scheduleDateList` / `listScheduleByDate`），符合「一**项目**含多**场次**（eventDTOS）」的上海音乐厅原型 → 预计可**一场一 Session**，但**需以真实端点逐字段确证**（待深挖 agent）。

### 风险（结构性，见 §6）
- **`split_venue` 切分碰撞（决定性）**：仓库 `pipeline/normalize.py` 的 `split_venue` 对以「音乐厅」结尾的文本会把它切成 `venue=<base> + hall=音乐厅`。传入 `星海音乐厅` 会得到 **venue=`星海`、hall=`音乐厅`** —— 脏数据 + 错误 dedup 指纹。GSO 的「星海音乐厅 交响乐厅」类文本因不以既有 NCPA hall 缀结尾，会被当整串保留（不脏但非 canonical）。**广州 venue 白名单在 normalize 中完全缺失。**
- **Old endpoint 404（非结构性）**：GSO 页与旧站都引用 `events/neweventsearchresult.php` 搜索端点，https 下实测 404（旧 PHP 路径废弃）——这是**平**台改版，非临时故障。
- **购票需登录/第三方？**：票务 SPA 含 `needLogin:!0` 路由与 `/member/*`、`/mall/*`、`/point/*` 端点 → 完整购票流可能带会员体系；但**发现/日历/详情往往免登录**（需确证是 discovery-parsable 还是 login-gated）。
- **字段完整性（票务侧）**：`scheduleDateList`/`listScheduleByDate` 预期给 date/time/projectTitle/sessionPrice？，状态态在售/未开售/售罄；但 conductors/soloists/program 大概率**无结构化字段**（同上海音乐厅）→ performers/soloists 保 None，prose 入 program。此点决定它与 GSO 的互补关系（GSO 给演奏/曲目，星海给票务态）。

### Missing Information
- 真实 `scheduleDateList` / `listScheduleByDate` 的完整 JSON 字段与参数契约（需现场逐字段确证，非猜测）。
- 星海「项目/场次」Discovery 端点（对应上海音乐厅的 id-walk `/api/project/{id}/detail`）在 ticket-easy `thvendor` 上的等价物。
- 需登录才能取到票务态还是 Discovery 免登录。

### Recommendation
**READY_WITH_CONCERNS。** 平台可复用性极高（SSO 同族），但必须先解决 **venue 规范化碰撞（§6）** 并以真实端点确证 Discovery 契约。若平台 Discovery 免登录且给出日期+票价+在售态 → 它是**广州古典的事实全集**（星海是广州古典主场），价值最高。

---

## 4. 广州大剧院 — 独立证据（REJECTED as classical / 高成本）

- **域名真伪（硬性否定）**：臆测的 `www.gzdjy.com` **实测为被劫持域**——页面标题「华体会体育(中国)HTH·官方网站」，内容是**江苏淮安一家液压机械厂的站 + 博彩/世界杯入口链接**。这复现了北京侦察里「BJSO/CCNO 等官方域名已劫持/停放」的同类风险。**广州官方域名必须实测核实，绝不可按常见缩写猜测。**
- **真实官方域**：`http://www.gzdjy.cn` → 301 → `https://www.gzdjy.org/`（`<title>广州大剧院官网`，服务端渲染，非 WordPress，non-SPA）。
- **古典相关性（决定性）**：首页 **「交响」计数 = 0**；页面为购票须知 + 演出票务条款（歌剧厅乐池等）。广州大剧院是**歌剧/音乐剧/芭蕾/戏剧主导**，古典交响占比极低 → 与仓库已评估的「上海文化广场（音乐剧主导，NOT_WORTH）」同型。
- **结论**：作为**古典**源 **REJECTED / 仅作补充层**。若未来要做「广州大剧院交响/独奏」子集，需要强 classical 过滤，且与星海无重叠价值不高（其交响演出本就多由 GSO/职业交响在星海演）。

---

## 5. 主动寻找遗漏 Source

- **广东民族乐团、广州青年交响乐团、广州室内乐团等**：民族=中国民间合奏（MIXED 非纯古典），青年乐团覆盖低且多在星海（已被星海+ GSO 覆盖）→ **DEFER**，非高价值第三源。
- **国家票务聚合（大麦 / 猫眼 / 保利票务）**：能带广州古典场，但**过宽 + 部分 login-gated**，与 6-B 对 Damai 的 BLOCKED 结论一致；除非能**强 city=广州 + 排除非古典**过滤到一个干净子集，否则不划算。可作为备选记录，非本轮推荐。
- **广州旅游/城市周台账（对标 `beijing_tourism.py` 的北京旅游网每周演出预告）**：北京用 xlsx 城市周台账作兜底效率极高；广州是否等价（广州文旅周演出预告结构化表）是**值得深挖的遗漏点**——但需确证存在同类结构化数据，非本报告已证。

---

## 6. 架构纪律 —— Frozen Core 是否需修改（关键结论）

**独立判定：不需要动 Event Model / Dedup Framework / Generic framework；但存在一处 venue 规范化间隙。**

1. **Event Model / make_event_id / classify / validate**：无需改。GSO 与星海的 Event 均可用现有 20 字段 schema 表达；classify 对中文曲目能判 CLASSICAL。
2. **`_CITY_CANONICAL` 已含 `"广州市"→"广州"`**：城市映射现成。
3. **`split_venue` 无广州白名单（结构性间隙）**：
   - 传入 `星海音乐厅` → 按现有 NCPA hall 规则切成 **venue=`星海` hall=`音乐厅`**（坏）
   - GSO「星海音乐厅 交响乐厅」整串保留（不坏但非 canonical）
   - 需要与 `_KNOWN_WHOLE_VENUES`（现仅 `北京音乐厅`）同型的**广州 whole-venue 白名单**，把 `星海音乐厅` 保护为整名机构。
   - 若 V1.4-B2 对「零 Core 改动」是硬约束，则**妥协方案**：adapter 内部做 `_canonical_venue` 归一（仿 KAJIMOTO），把原始场地文本改写成 `split_venue` 能正确处理的形态。但「星海音乐厅」与「音乐厅」后缀的碰撞**无法在 adapter 层完全绕开**（build_event 总是对 `raw_venue_text` 调 split_venue），唯一不脏的解是让 venue 文本不以 canonical「音乐厅」收尾或新增 whitelist。
   - **建议**：做一次**极小、有测试覆盖的 `split_venue` 白名单增补**（`星海音乐厅` 入 `_KNOWN_WHOLE_VENUES`，可加 `星海音乐厅`/`广州大剧院` 等 canonical 名）——这是**既有机制**的扩展（北京音乐厅同款），不是 Generic/Framework 改动，回归风险极低。是否算「改 Core」由主负责人裁决；若必保 frozen byte-identical，则列为「引入 Guangzhou venue 白名单」的一次性、独立、评审变更。

---

## 7. Independent Source Selection

1. **最值得实现的两个 Source**：`广州交响乐团 GSO`（官方、活跃、数据最全：标题/日期/时间/场地/指挥/独奏/曲目/**票价**，URL 即日期）与 `星海音乐厅 Xinghai`（广州古典主场票务全集，Ticker-easy `thvendor` 平台可复用 SSO 机制，且能补 GSO 缺失的**售票态/购票落地**）。两者**互补**：GSO 给演奏与曲目/票价，星海给在售态与购票；同一演出在两源重叠正是**跨源 dedup 的正面用例**（同 city/date/time/venue，靠 title+program 佐证合并，与 B1 的 KAJIMOTO↔SMH 模式同型）。
2. **实现顺序**：**GSO 先**（零 Core 顾虑、数据最全、成本最低、原型最成熟 cnso/wu）→ **星海后**（需先拍板 venue 白名单 + 确证 Discovery 契约）。
3. **第三个 Source 是否值得做**：**暂不推荐独立第三源**。广州古典核心已由「星海（主场全集）+ GSO（乐团明细）」双源覆盖；另增一源仅带来非星海/非乐团的边际场次（广州大剧院古典子集、广州各区小场馆、民族乐团），覆盖增量小、过滤成本高、与既有源重叠大。要做则二选一：
   - **广州文旅城市周演出台账**（对标 beijing_tourism 的 xlsx 城市周台账）——若存在，是**最干净的城市 Discovery 兜底**；
   - 或**广州大剧院古典/独奏子集**——古典占比低，仅当确认其确实承载古典时才值得。
4. **应暂缓的 Source**：`广州大剧院`（作为古典源）、`广东民族乐团/广州青年交响乐团`、国家票务聚合（Damai/Maoyan）。
5. **DP/常规 Recon 易遗漏的 Source / 发现**：
   - **`gzdjy.com` 被劫持为赌博/器械站**——凡广州官方域必须实测核验，切忌按缩写猜测（硬性否定证据）。
   - **星海走的是与上海交响同一的 Ticket-Easy `thvendor` 票务平台**——跨城市平台的重复使用是低成本线索，常规逐站侦察易漏。
   - **GSO 购票链接（指向星海 `neweventsearchresult.php`）在 https 下已 404**——旧平台端点废弃，isa 结构性迁移信号。
6. **是否需要修改 Frozen Core**：**否（框架性）**，但 **`normalize.split_venue` 需一次广州 whole-venue 白名单小增补**（建议），或在零 Core 硬约束下由 adapter 归一并接受 venue 非 canonical。其余（Event Model / dedup / classify / validate / identity）**无误**。

---

## 8. 对 V1.4-B2 验收的建议

- 若接受「GSO + 星海」双源作为 P0：滚动实现顺序 GSO→星海；为星海的 `thvendor` Discovery 契约新增**现场逐字段 fixtures**（同 KAJIMOTO/SMH 做法）。
- 跨源 dedup 预置用例：同一 GSO 演出在 gso.org.cn 与 concerthall.com.cn 双源出现 → 合并；反例：非同一场（不同日期/不同曲目）不误并。
- **Venue 白名单增补需先经主负责人裁决**再动 `normalize.py`；若不获批，adapter 层归一并以「保留整串」为底线。
- **诚实边界**：GSO ticket_status 恒 UNKNOWN（无状态 token），买票落地依赖星海；GSO 单独接入是「program+price Discovery / early-warning」层，不是有票核心层。
- 城市纪律：双城季的非广州场与所有 venue 判定**只从结构化 venue/节目单字段取，不从标题/URL 猜**。
