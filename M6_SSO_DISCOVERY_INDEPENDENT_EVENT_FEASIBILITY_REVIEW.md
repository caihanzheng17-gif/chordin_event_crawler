# M6 — SSO Discovery + Detail 独立构建 Event 可行性复审

- 日期：2026-11-24
- 性质：**只读架构与数据审查**。未发起网络请求；未重跑爬虫/测试；未修改代码/测试/配置/数据/报告/Adapter/Frozen Core/Event Schema/质量规则；未发布、未改 current pointer；未新增数据源；未使用 SHA-256/hash/文件指纹；未重复通用预检。
- 证据来源：`sources/sso.py`、`scripts/run_sso_offline.py`（real 模式）、`pipeline/validate.py` / `classify.py`、`fixtures/sso/*.json`、`tests/test_sso_adapter.py`、真实运行产物 `.m6_sso_real_run_20261123_115527/audit/*.ndjson`（**直读 77 条事件行**）。
- **结论：情形 A 部分成立、情形 C 不成立、情形 B 是决定性的正确判据。** 详见 §4-§7。

---

## 1. Discovery 原始字段及真实含义

### 1.1 原始响应结构（`fixtures/sso/discovery.json`，real 模式同一端点）

`getHotProgramList.xhtml` 返回 `data` 为一个**扁平的程序列表**，每条程序（project）一个元素，实测字段：

| 字段 | 实测值（fixture） | 真实含义 | 可靠性 |
|---|---|---|---|
| `programId` | `21756` | 项目 ID（详情关联键） | ✅ 唯一键 |
| `cnName` | `交响音乐会：贝多芬与柴可夫斯基` | 演出名称 | ✅ |
| `startTime` | `2026-09-18 19:30` | **单个日期+时间锚点**（见 §1.2 语义判定） | ⚠️ 需结合 §1.2 |
| `endTime` | `2026-09-18 21:30` | 结束时刻（本程序内） | ✅ |
| `stadiumName` | `捷豹上海交响音乐厅` | 场馆 | ✅ |
| `venueName` | `主厅` | 厅 | ✅ |
| `stadiumCityCode` | `310000` | 城市码（→上海） | ✅ |

### 1.2 `startTime` 的真实语义判定（任务重点，不轻信字段名）

**结论：`startTime` 是「该 Discovery 行的唯一一次具名演出」的实际开演日期+时间，证据如下——**

1. **日期已嵌入 `cnName`**：直读 77 条真实事件，**65/77 的 event_name 以「YYYYMMDD」前缀开头**，且该前缀与 `event_date`（源自 `startTime`）**逐条一致**（如 `20261128可可和丹麦豆豆爵士三人行` ↔ 2026-11-28 19:15）。即**源端在 Discovery 层就把具体演出日期写进节目名**，`startTime` 的日期与之吻合 → `startTime` 是该场次真实日期。
2. **「一程序多场次」在 Discovery 层已被拆成独立行**：`迪欧蒂玛四重奏演绎贝多芬（一）（二）（三）` 分别出现在 **2027-05-28 / 05-29 / 05-30 三条独立 Discovery 行**（各有独立 event_id 与各自 startTime）；`演艺厅高清放映-《哈姆雷特》` 出现在 12-02/12-26/12-29 三条独立行。即 **SSO 热榜在 Discovery 层按「每场具名演出」展开**，多场次节目以多条 program 行呈现，而非单 program 内含 session 列表。
3. **12/77 名称未嵌日期**（如 `余隆、马友友、吴彤、吴蛮与上海交响乐团`、`沙马尤钢琴独奏会`）——这些单日期节目仅靠 `startTime` 提供日期/时间，**无法从产物内交叉验证**（见 §4 未验证项）。

**诚实边界**：① Discovery 热榜的**遍历/分页终止原因不暴露**（`run_sso_offline.py:80 _DISCOVERY_STATUS_ROUTE_A="UNKNOWN"`）→ **发现完整性=UNKNOWN**，不能断言「Discovery 覆盖了全部真实演出」；② **real 运行未持久化原始 Discovery/Detail JSON**（仅持久化构建出的 events），故 77 条之外是否存在「应出现但未出现的场次」无从由产物判断（不推测）。

### 1.3 日期/时间为空或不准确的情况

- 直读 77 条：**event_date 77/77、start_time 77/77 非空**，无空日期/空时间。
- **10/77 的 music_scope=None**（classify 无法判定，见 §4）——这不是日期问题，是**分类输入不足**（该 10 节目 program/performers 文本不足支撑 CLASSICAL）。
- 日期均为合法 ISO `YYYY-MM-DD`（无范围/别名污染）。

---

## 2. Detail 字段及关联情况

### 2.1 原始 Detail 结构（`fixtures/sso/detail_21756.json`，real 同一端点）

`getById.xhtml` 返回 `data` 一个程序对象，含 `programId` / `cnName` / `fullCnName` / **单个 `startTime`+`endTime`** / `stadiumName` / `venueName` / `programKey` / `castList`(HTML) / `programInfo`(HTML)。

### 2.2 提取能力（代码证据 + 测试证据）

| 字段 | 提取 | 证据 |
|---|---|---|
| **programInfo**（节目单） | ✅ `parse_program_info`→`clean_html` | 77/77 有 program；测试 `test_program_html_is_readable` |
| **castList** → performers/conductor/soloists | ✅ `parse_cast_list` 按「指挥/独奏/演奏」正则分行 | 77 中 performers 52、conductor 20、soloists 0；测试 `test_cast_html_separates_roles` |
| 名称/日期/时间/场馆/厅 | ✅ `parse_detail` | 77/77 |
| **programId 关联** | ✅ `fetch_detail(program_id)` 参数化；`parse_detail` 以 `data.programId` 为准 | 测试 `test_detail_maps_core_fields` |
| price | ✅ `parse_price_list`（独立 `getTicketPriceList` 接口） | 77 中 65 有价格 |

### 2.3 关联稳定性与「一 Detail 多场次」

- **Detail ↔ Discovery 通过 `programId` 稳定关联**（real 链：`discover` 的 `program.program_id` → `fetch_detail(pid)` → `build_events(detail, …, program)`）。
- **一个 Detail 对象只含单个 `startTime`**，**没有 session 列表**。真正枚举「一程序多场次」的是 **Schedule 接口**（`listSchedule.xhtml`，见 `schedule_21756.json`：`playDate`/`playTime`/`sessionKey="21756-20260918"`，可多行）。
- **合并风险**：当 Schedule 1125 时，`build_events` 用 `rows = schedule.sessions or [{}]`（`sso.py:251`）→ **每个程序只产出 1 个事件**，日期/时间取自 `detail.startTime`。若某程序在真实世界有多场次、而 Discovery 又**恰好**未拆行，则该程序的多场次会被**塌缩成一个事件**（遗漏其余场次）。本轮 77 条中未出现这种情况（因为 Discovery 把多场次拆成了独立行，且三条 screening 连号与（一）（二）（三）都一一对应到了正确日期），**但 Discovery 发现完整性=UNKNOWN，不能保证未来不出现塌缩**（详见 §5）。

---

## 3. 77 条 NEEDS_CHECK 的原因分类与证据

**核心数据**（直读 real NDJSON，n=77）：

- **data_status：77/77 = NEEDS_CHECK**；ticket_status：77/77 = UNKNOWN。
- 字段完整性：event_name/date/time/venue/venue_hall 全 77/77；program 77/77；performers 52/77；conductor 20/77；ticket_price 65/77；source_url 0/77。
- music_scope：CLASSICAL 60、MIXED 6、NON_CLASSICAL 1、**None 10**。

**逐层归因（数据源缺失 / Adapter 映射 / 质量规则）：**

| # | 类别 | 数量 | 证据 / 说明 |
|---|---|---|---|
| 1 | **Schedule 1125 直接造成**（adapter 故意的正确性门禁） | **67/77** | `sso.py:298`：`if schedule.temporary_error or price_payload is None: event.data_status = NEEDS_CHECK`。这 67 条**全部**满足 `validate()` 的 VERIFIED 6 字段（date/time/city/venue/name/scope 齐）——**没有 1125 门禁 override 的情况下 validate() 会标 VERIFIED**（实测 67/77 字段齐 + scope 有效）。→ **不是数据源缺字段，不是映射 bug，是 adapter 把「无 Schedule 确认」当作不可信**。 |
| 2 | **music_scope=None**（分类输入不足） | **10/77** | `validate.py:30-31`：`music_scope not in ALL` → NEEDS_CHECK。Independ of 1125 也会 NEEDS_CHECK。这 10 条是 Discovery/Detail 的 program/performers 文本不足以支撑 classify 判 CLASSICAL。**同样不是 1125 造成，也不是映射 bug，是质量规则按设计生效。** |
| 3 | **price 缺失**（独立于 1125） | 少量 | `sso.py:298` 同样在 `price_payload is None` 时 NEEDS_CHECK。77 中 price 缺失 12 条；其中既有在 67 字段齐子集外的。属「源端/接口未返回价格」，非 Discovery/Detail 程序字段问题。 |
| 4 | ticket_status=UNKNOWN | 77/77 | 依赖 Schedule session（`map_ticket_status`），1125 → UNKNOWN。**不影响** data_status 判定（validate 不看 ticket_status）；只影响下游售票显示（如实 UNKNOWN，不虚标）。 |

**要点**：77 条 NEEDS_CHECK 的**主因是类别 1（1125 门禁）+ 类别 2（10 条 None scope）**，均**不是**「Discovery 缺日期/时间/场馆/名称」或「Adapter 漏映射」。**只要 1125 门禁解除，67 条即可经 `validate` 达 VERIFIED；10 条 None-scope 仍 NEEDS_CHECK（必须保留，不可放宽）。**

---

## 4. Discovery + Detail 独立构建 Event 的可行性

### 4.1 已可靠提供的字段（以 77 条实证）

| 字段 | 状态 | 说明 |
|---|---|---|
| event_name（含演出日期语义） | ✅ 77/77 | Discovery `cnName`，或 Detail `cnName` |
| event_date | ✅ 77/77 | `detail.startTime` 的日期；65/77 与名称内嵌日期吻合 |
| start_time | ✅ 77/77 | `detail.startTime` 的时刻 |
| city / venue / venue_hall | ✅ 77/77 | 上海 / 上海交响乐团音乐厅 / 主厅·演艺厅 |
| program（节目单） | ✅ 77/77 | `programInfo` |
| performers / conductor | ✅ 部分 | performers 52/77、conductor 20/77（源端未全给） |
| ticket_price | ✅ 65/77 | 独立 Price 接口 |

### 4.2 无法可靠提供的字段

| 字段 | 状态 | 原因 |
|---|---|---|
| **ticket_status** | ❌ 恒 UNKNOWN | 只能来自 Schedule session；1125 下无 session |
| **多场次的完整枚举** | ❌ 不保证 | 只有 Schedule 是权威的多 session 枚举器；无它时每程序只产 1 事件，靠 Discovery 拆行兜底（完整性 UNKNOWN） |
| source_url | ❌ 源端置空 | 官方源策略，非伪造（与既往一致） |
| soloists | ⚠️ 0/77 | castList 里无「独奏」标签行（多数标成 performers），属源端 HTML 表达差异 |

### 4.3 能否构建准确日期/时间/场馆/名称的事件

- **能**：77/77 具备日期、时间、场馆（厅）、名称，且 65/77 的日期得到名称内嵌日期交叉佐证 → **日期/时间/场馆/名称可独立构建**。
- **但有先决条件**：必须在「多场次塌缩」上放心。第 77 条证据表明 Discovery 会把多场次拆行，**但 Discovery 发现完整性=UNKNOWN**，故「每场次都被 Discovery 列出」只是**有证据支持、未被证明完整**。

### 4.4 谁能达 VERIFIED、谁达 CLASSICAL

- **VERIFIED**：67/77 有资格（字段齐 + scope 有效）。**当前被 `sso.py:298` 1125 门禁压制为 NEEDS_CHECK**——这是**唯一**阻点。10 条 None-scope 与 price 缺失者不应放宽（质量规则保持不变）。
- **CLASSICAL**：60/77（基于 program+performers+title 经 `classify.classify`，program 77/77 全有、performers 52/77）。CLASSICAL 判定在同一天实验数据里稳定，非靠标题臆断（有 program 佐证）。

### 4.5 误合并 / 重复 / 错误 event_id 风险

- **event_id**：`make_event_id(city,date,time,venue,name,source)`（`sso.py:267-271`），一具体日期+时间+名称→一 hash。77 条 **event_id 全部唯一、0 重复**（直读验证）。
- **多场次误合并风险种类**：① 若同一节目真实多场次被 Discovery 拆行 → 各自独立 event_id，**不误合并**（实证：迪欧蒂玛（一）（二）（三）各为独立事件）；② 若某程序真实多场次**未**被 Discovery 拆行（完整性 UNKNOWN）→ 塌缩成**单一事件**（少场次、取 startTime 那条），表现为「漏场次」，**不是误合并成错误日期**——但这是**遗漏风险**，不产生错 event_id。
- **重复事件**：0（77/77 唯一）。跨来源重复不在本复审范围（SSO 场馆与他源不同场馆）。

**基本盘判语**：Discovery + Detail **足以独立构建字段完整、日期/时间/场馆/名称准确、event_id 唯一**的 Event；**唯一阻塞**是 Schedule 1125 触发的 NEEDS_CHECK 门禁（+ 10 条 None-scope 的质量规则限制）。多场次完整性依赖 Discovery 拆行，属**未被证明完整**的保留项。

---

## 5. A / B / C 三种情形判定

| 情形 | 判定 | 证据 |
|---|---|---|
| **A. Discovery 已提供可靠场次信息，可不依赖 Schedule** | **部分成立（不成立为「可完全替代」）** | 77/77 具备日期/时间/场馆/名称且 65/77 得到名称内嵌日期佐证；`（一）（二）（三）`多场次被 Discovery 拆行 ⇒ **单场次的日期/时间可靠**。**但**① Discovery 发现完整性=UNKNOWN，不能证明覆盖全部场次；② 每个程序只产 1 事件，多场次枚举依赖「Discovery 恰好拆行」这一未设防假设；③ **ticket_status 完全依赖 Schedule，无法提供**。⇒ **不可在「不依赖 Schedule」下产出含售票状态、且场次完整有保证的推荐**。 |
| **B. Discovery 只提供项目级信息，需独立场次来源** | **判定：B 是决定性正确判据（部分）** | 对「一场演出的日期/时间」Discovery 已给；但**对「一个节目是否多场次、每场是否在售、每场售票状态」Discovery 不提供权威枚举/状态** —— 这需要 **Schedule（`listSchedule`）这个独立场次来源** 来回答。**多场次完整枚举 + ticket_status 属于真需要 Schedule 才能解决的问题**（非 adapter 映射可解）。 |
| **C. Discovery 字段够、仅 Adapter 映射/处理问题，最小调整可解** | **不成立** | 缺的不是「映射」：`discover`/`parse_detail`/`parse_program_info`/`parse_cast_list` 已正确映射全部存在字段（测试齐）。使 67 条 NEEDS_CHECK 的是 `sso.py:298` 的**有意**正确性门禁（无 Schedule 确认不可信），**移除它是降低数据可信度而非修映射**，违反「不降低质量标准」。10 条 None-scope 需更多证据，adapter 无法在无 Schedule 下补。 |

**明确证据指向 B（为主），A 仅部分成立（单场次的日期/时间可靠，但整体依赖 Schedule 的场次枚举与售票状态）。不支持 C。**

---

## 6. 若可行的最小改动建议及影响范围

**结论：在 1125 未解除前，不存在「不依赖 Schedule 的可行接入」**——A 仅部分成立，B 决定缺口属 Schedule。因此：

- **不建议**为绕开 1125 而改动 `sso.py:298` 去掉 NEEDS_CHECK（那会把「无 Schedule 确认、场次完整性 UNKNOWN、售票状态 UNKNOWN」的事件提为 VERIFIED，**实质降低数据可信度**，违反任务「不降低质量」约束，且引入误报可推荐风险）。
- **建议（一旦 1125 恢复，最小改动路径）**：保持现有 adapter 不动，`run_sso_offline.py --real` 已就绪；单独复跑即可，Schedule 返回正常后 67 条经 validate 自动达 VERIFIED。**零代码改动、影响范围=仅该次运行产物**。
- 若要更稳健，唯一可考虑的**非必须**增强是「把 Discovery 拆行行为显式断言/记录 Discovery 完整性」，但这是新增检查而非修复现有缺口，属越界，**本复审不要求**。

## 7. 若不可行，缺什么场次信息、需要什么独立来源

**明确缺口（B 情形实质）：**
1. **权威的多场次（session）枚举** —— 某节目到底有几场、各场日期/时间。当前唯一权威来源=**SSO `listSchedule.xhtml`**（`sessionKey` 即「programId-日期」形态），1125 下不可得。
2. **逐场次的售票状态 / 是否在售** —— `map_ticket_status` 只消费 Schedule session（ticket_status 恒 UNKNOWN）。
3. 附带（非场次本身）：**ticket_price** 来自独立 Price 接口（65/77 可用，非阻塞）。

**需要的独立来源类型**：能提供「节目 → 多场次 → 在场次级给日期/时间/售票状态」的结构化场次接口。对 SSO 即**其自身 Schedule 接口恢复**；若永不恢复，需另一条能对上海交响乐团音乐厅场次级产出的来源（现实候选评估见 `M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT`：Option 为该场馆在 Discovery（LeYou/其他）场次级覆盖，但该预检已论证 LeYou 对捷豹主场馆**无时刻**，故**目前无现成替代**）。

## 8. 最终建议

**复用 SSO、等其 Schedule 恢复**（而非「补充独立来源」或「暂缓」）：

- **不暂缓**：SSO Discovery+Detail 质量高（67 条可达 VERIFIED、60 条 CLASSICAL、字段最全、program/performers 俱备），adapter 与 harness 已就绪、real 已验证，是上海各源中数据完整度最高的增量。
- **不引入额外独立来源作为本轮替代**：现有候选（LeYou/SMH/SHOAC/Anticket）均无法在捷豹场馆补「场次级 + 售票状态」（LeYou 无时刻、SMH 是不同场馆、SHOAC 分类不可靠、Anticket 也被 1125 关在同门禁）。
- **操作**：维持对共享 `/thvendor/ticket/` 后端 **1125 的低频只读监视**；**一旦恢复，重跑 `run_sso_offline.py --real`（命令不变）→ 67 条自动 VERIFIED**，无需改任何代码。在门禁恢复前**如实维持「SSO 暂不可产出可推荐」**，不做任何放宽。

---

## 附：判定汇总表

| 核对项 | 判定 |
|---|---|
| `startTime` 是否可靠实际开演时间 | **PASS（65/77 与名称内嵌日期吻合；12/77 仅依赖 startTime，未交叉验证→部分）** |
| 一程序多场次是否在 Discovery 拆行 | **有证据（（一）（二）（三）/ screening 各为独立行）；完整性 UNKNOWN→部分** |
| programInfo 提取 | **PASS（77/77，测试齐）** |
| castList 提取 | **PASS（52/77 performers、20/77 conductor；soloists 0=源端表达）** |
| Detail↔Discovery 稳定关联 | **PASS（programId 参数化，测试齐）** |
| 77 条 NEEDS_CHECK 主因 | **= 1125 门禁（sso.py:298，67 条）+ None-scope（10 条）**；非字段缺/非映射 bug/质量规则未改 |
| 独立构建日期/时间/场馆/名称 | **PASS（77/77 字段齐、event_id 唯一 0 重复）** |
| VERIFIED 资格 | **67/77（被 1125 门禁压制）；10 None-scope 不满足** |
| CLASSICAL 资格 | **60/77（有 program 佐证）** |
| 误合并/重复/错误 event_id | **0 重复；多场次塌缩=漏场次风险（完整性 UNKNOWN），不产生错 id** |
| A/B/C | **B 决定性正确（部分 A）；C 不成立** |

本任务为纯只读复审，未做任何修改/采集/发布/重跑。已完成并停止，等待 ChatGPT 独立审查。
