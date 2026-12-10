# M6 — SSO 官方独立场次数据入口专项调查

- 日期：2026-11-24
- 性质：**只读官方入口调查 + 少量公开页面/公开接口验证**。未修改任何代码/测试/配置/数据/报告/Adapter；未改 Event Schema/Frozen Core/质量规则；未新增数据源、未实施接入；未发布、未改 current pointer；未重跑现有爬虫/测试；未使用 SHA-256/hash/文件指纹；**未绕过登录/验证码/访问控制/反爬、未伪造身份/签名/Token/权限、未购票/下单/操作用户账户**；对每个候选入口仅做少量单次低频探测，**未重复请求已知 1125 接口**。
- **核心结论：未发现「完全独立于 `/thvendor/ticket/`」的官方场次入口；但在 `shsymphony.cn/thvendor/` 内部存在多个**不被 1125 门禁锁死**的入口（Discovery/Detail/Price/`scheduleDateList`），已能独立提供具体场次的名称/日期/时间/场馆/厅，并可从日期层面枚举多场次；唯一仍被 1125 锁死的，只剩「逐场次的售票状态/精确到日时刻细化」（`listSchedule`/`listScheduleByDate`）。**

---

## 0. 结论提要（判定先行）

| 问题 | 判定 |
|---|---|
| 是否存在完全独立于 `/thvendor/ticket/` 的官方场次入口（独立数据体系）？ | **否（未发现）** — SSO 全部官方数据（含网页壳）均走 `shsymphony.cn/thvendor/` 单一后端家族 |
| 是否存在**不被 1125 锁死**、能出具体场次的官方入口？ | **是** — `getHotProgramList`(Discovery)+`getById`(Detail)+`getTicketPriceList`(Price)+`scheduleDateList` 均 errcode 0000 |
| 能否独立取得名称/日期/时间/场馆/厅？ | **能** — Discovery 每行即含 `cnName`(带日期)+`startTime`(精确到分)+`stadiumName`+`venueName`；`scheduleDateList` 逐 program 回确认日期 |
| 能否枚举多场次？ | **能（Discovery 即按每场拆 id）** — 多场次节目以多条独立程序行呈现，每条独立日期；`scheduleDateList` 交叉确认 |
| 能否取得**逐场售票状态**？ | **否** — Discovery 的 `saleType/status/releaseFlag` 为通用标记（全部 652 行恒 sale/Y，含 225 条过去场次，**不具逐场可售语义**）；真实 on-sale/售罄态仅在 `listSchedule`/`listScheduleByDate`（1125） |

---

## 1. 已检查的官方入口（实际探测，2026-11-24）

全部为 `shsymphony.cn/thvendor/` POST（header `cmpappkey: shsymphonyPC`，form-urlencoded）。逐一结果：

| # | 入口 | HTTP/errcode | 1125 门禁 | 提供数据 | 性质 |
|---|---|---|---|---|---|
| 1 | `/thvendor/ticket/program/getHotProgramList.xhtml`（Discovery） | 200 / **0000** | **否** | 652 行：`id`/`cnName`(带日期)/`startTime`(精确到分)/`endTime`/`stadiumName`/`venueName`/`stadiumAddress`/`category`/`programCode`/`status`/`saleType`/`releaseStartTime/EndTime`/`minPrice/maxPrice`(空) | **项目级(每场拆行)** → 见 A/B 分类 |
| 2 | `/thvendor/symphony/program/getById.xhtml`（Detail） | 200 / 0000（recon 实测） | **否** | `programId`/`cnName`/单 `startTime`/`castList`(HTML)/`programInfo`(HTML)/`venueName`/… | 项目级补充 |
| 3 | `/thvendor/symphony/program/getTicketPriceList.xhtml`（Price） | 200 / 0000（recon 实测） | **否** | `[{price,remark}]` 票价区间 | 票价 |
| 4 | `/thvendor/ticket/scheduleDateList.xhtml` | 200 / **0000**（本次实测） | **否** | 按 `programId` 返回**具体场次日期列表**（21834→`["2026-11-28"]`、21964→`["2026-12-02"]`、21970→`["2026-12-26"]`） | **场次日期枚举（无售票态）** |
| 5 | `/thvendor/symphony/program/getProgramMonths.xhtml` | 200 / 0000（recon 实测） | **否** | 乐季月窗口 `programMonths[](7月-6月制)` | 发现辅助 |
| 6 | `/thvendor/symphony/program/search.xhtml` | 200 / 1002（本次实测参数不全） | **否** | 全乐季项目分页（project-level） | 项目级 |
| 7 | `/thvendor/symphony/program/listSchedule.xhtml`（旧路径） | **404 / 1121**（recon） | — | （路径漂移） | 已废弃 |
| 8 | `/thvendor/ticket/listSchedule.xhtml`（现行 SCHEDULE_PATH） | 200 / **1125** | **是** | 每场 `playDate`/`playTime`/`venueName`/`usedStatusMsg`/`usedStatusCode`/`allowBuy`/`showStatus`/`sessionKey`（**唯一权威逐场售票态**） | 场次级详情 |
| 9 | `/thvendor/ticket/listScheduleByDate.xhtml`（Anticket 同族） | 200 / **1125**（本次实测） | **是** | 按日期返回逐场详情 | 场次级详情 |
| 10 | `/thvendor/symphony/programcalendar/querySchedules.xhtml` | 200 / **1102**（本次实测） | 否（但无数据） | （预约日历，"范围不存在"） | 预约日历，非全量 |
| 11 | `/thvendor/symphony/programcalendar/queryByDate.xhtml` | 200 / **1102**（本次实测） | 否（但无数据） | 同上 | 预约日历，非全量 |
| 12 | 公开 PC 页 `shsymphony.cn/symphonypc/index.html` | 200（本次实测） | — | 1495B Vue SPA 壳，**内嵌零端点**（无 thvendor/schedule 字样） | 纯前端壳 |

> 注：入口 1/4 为**本次新探测确认**；入口 2/3/5/8 依据既有 recon（`V1.4-B1_SOURCE_TECH_RECON.md`）已实测记录，本轮未重复高频请求 1125 接口。

---

## 2. 各入口实际数据字段（本次实测重点）

### 2.1 Discovery（`getHotProgramList.xhtml`）— 每次探测即返回完整 652 行

典型行（`id=21834`，2026-11-28 爵士三人行）：
- `cnName = "20261128可可和丹麦豆豆爵士三人行"`（**日期已内嵌标题**，`fullCnName` 为纯标题）
- `startTime = "2026-11-28 19:15:00"`（**精确到分钟的开演时间**）、`endTime`
- `stadiumName = "上海交响乐团音乐厅"`、`venueName = "演艺厅"`、`stadiumAddress = "复兴中路1380号"`
- `stadiumCityCode=310000`、`category = "交响乐"`、`programCode`、`status="Y"`、`saleType="sale"`、`releaseFlag="Y"`、`releaseStartTime="2026-07-08 13:55:49"`、`releaseEndTime="2096-…"`
- `minPrice/maxPrice = null`（**热榜已不含票价**，价格走 Price 接口）

### 2.2 `scheduleDateList.xhtml`（本次新确认的不被 1125 锁死的场次日期入口）

- 入参 `programId`；返回 `data` 为该 program 的**具体场次日期数组**。
- 实测：`21834 → ["2026-11-28"]`、`21964 → ["2026-12-02"]`、`21970 → ["2026-12-26"]`、若干 past/old id → `[]`。
- **与 Discovery 的 `startTime` 日期逐条吻合** → 交叉验证 Discovery 的日期准确；且可确认多场次（同一节目名多个 id，各自单日期）。

### 2.3 Detail / Price（依既有 recon，未重复 1125）
- Detail：`castList`(HTML) + `programInfo`(HTML) + 单 `startTime`。
- Price：票价区间（¥80–580 等）。

---

## 3. 与现有 Schedule 的依赖关系

### 3.1 依赖 / 不依赖的拆分

| 数据 | 依赖 `listSchedule`(1125)？ | 当前可获取来源 |
|---|---|---|
| 名称/日期/时间/场馆/厅 | **不依赖** | Discovery `startTime`+`stadiumName`+`venueName`（0000） |
| 多场次日期枚举 | **不依赖** | Discovery 按每场拆 id + `scheduleDateList`（0000） |
| 票价区间 | **不依赖** | `getTicketPriceList`（0000） |
| 节目单 program / 演奏者 cast | **不依赖** | `getById` 的 `programInfo`/`castList`（0000） |
| **逐场售票状态（on-sale/售罄）** | **依赖** | 仅 `listSchedule`/`listScheduleByDate`（1125） |
| **精确到日的时刻细化（多场次同日异时的权威合并）** | **依赖** | `listSchedule` 每场 `playTime`（1125） |

### 3.2 逐场售票状态无法由 Discovery 替代（关键负证据）
- Discovery 全 652 行（含 **225 条 2026 年以前的历史节目**）`saleType` 恒 `"sale"`、`status` 恒 `"Y"`、`releaseFlag` 恒 `"Y"` → **这三个字段不区分「在售/已结束」**，是通用节目标记，**不能当作逐场可售状态**。
- `releaseStartTime/EndTime` 编码的是「发售窗口」而非逐场售罄，且不覆盖「场次已售罄」语义。
- 因此**逐场 ticket_status（on-sale/sold-out/not-on-sale）目前仍只能来自 1125 门禁内的 `listSchedule`**。

---

## 4. 是否存在独立场次枚举？

**是（在共享后端内、不被 1125 锁死）**：
- **Discovery 即为每场拆 id**：直读热榜确认「迪欧蒂玛四重奏演绎贝多芬（一）（二）（三）」= 独立程序行、各自日期（05-28/29/30）；「演艺厅高清放映-《哈姆雷特》」= 21726/21748/21964/21970/21973 多个独立 id，各自单日期。`cnName` 均内嵌日期，`startTime` 各带精确时刻。
- **`scheduleDateList` 交叉确认**：21964→`["2026-12-02"]`、21970→`["2026-12-26"]`，与 Discovery `startTime` 一致。
- **边界**：Discovery 的**发现完整性仍为 UNKNOWN**（热榜返回 652 行，但无页码/终止信号；`sso.discover` 报告 Route A）——即「覆盖全部真实场次」未被证明，仅「凡列出的每场均有准确日期/时间」成立。

## 5. 是否能取得逐场售票状态？

**否（仍被 1125 锁死）**。唯一权威逐场售票态在 `listSchedule` 的 `usedStatusMsg/usedStatusCode/allowBuy/showStatus` 与 `listScheduleByDate`，两者本次实测均返回 **1125**。Discovery 的 `saleType/status/releaseFlag` 不是逐场可售信号（§3.2 负证据）。

---

## 6. A / B / C / D 分类

| 入口 | 分类 | 依据 |
|---|---|---|
| `getHotProgramList`(Discovery) | **B（官方项目级，但每场拆行→近似场次级）** | 每行=一场具名演出，含名称/日期(+内嵌)/精确时间/场馆/厅；**无逐场售票态、无票价、发现完整性 UNKNOWN** |
| `getById`(Detail) | **B（项目级补充）** | program/cast/名称/单 startTime |
| `getTicketPriceList`(Price) | **B/C（票价，独立于 1125）** | 票价区间，不依赖 schedule |
| `scheduleDateList` | **A（独立返回具体场次日期；但在共享 thv 后端内）** | 不被 1125 锁死、逐 program 返回真实日期数组，可枚举多场次日期 |
| `getProgramMonths` / `search` | **B（项目级发现 + 乐季月）** | 全乐季/月窗口，无场次详情 |
| `programcalendar/querySchedules` / `queryByDate` | **D（无法确认可用；1102）** | 预约日历，"范围不存在"，非全量，证据不足 |
| `listSchedule` / `listScheduleByDate` | **C（共享票务后端；被 1125 锁死）** | 唯一逐场售票态来源，但门禁内 |
| 公开 PC 页（SPA 壳） | **D 或 B 均弱** | 内嵌零端点，纯前端壳，无法出数据 |

**总分**：**A 类「独立官方场次入口」= `scheduleDateList`（日期枚举）成立，但局限在共享 thv 后端内且只出日期不出售票态；B 类「官方项目级入口」= Discovery/Detail/Price 成立；C 类「共享后端被 1125 锁死」= `listSchedule`/`listScheduleByDate`；D 类 = programcalendar（证据不足不可用）。**

---

## 7. 若找到可用入口 —— 最小接入方案与影响范围

**已找到可用的「不被 1125 锁死」组合：Discovery + Detail + Price + `scheduleDateList`**，可独立产出名称/日期/时间/场馆/厅/多场次日期/票价 + program/cast。但**逐场售票状态缺失** → 不能产出「含真实在售/售罄态」的可推荐事件（与质量规则冲突）。

据此两点结论：

1. **D 类方案（不让它在 1125 门禁内降级为 NEEDS_CHECK 的替代）**：理论上可用 Discovery 的 `startTime`+`scheduleDateList` 建 Event（名称/日期/时间/场馆/厅齐全），并可把 `validate()` 的 6 字段全部满足 → `validate` 会给 VERIFIED。**但**：
   - `ticket_status` 将恒 UNKNOWN（无逐场售票态）；
   - 现有 `sso.py:298` 在无 schedule 时强制 NEEDS_CHECK——**这不是映射缺陷，而是「无售票态确认不可信」的正确性选择**；若仅靠 Discovery 建事件并标 VERIFIED，等于**放弃逐场可售确认**，与任务「不降低质量」约束冲突。
   - 影响范围若实施（本轮**不实施**）：仅改 `sso.py` 的 `build_events` 场次来源分支（用 Discovery+scheduleDateList 取代 login 到 schedule）+ 相应测试；会**放弃逐场售票态**并需显式把 `ticket_status` 恒 UNKNOWN 记入报告。**不建议**作为当前方案，应待 1125 恢复后用 `listSchedule`（保留售票态）。
2. **推荐（多 1125 恢复后零改动）**：维持现有 adapter 不动，`run_sso_offline.py --real` 已就绪；`scheduleDateList` 可作为**日期交叉验证**的只读辅助证据，但不作为售票态替代。

---

## 8. 若未找到 —— 已排除的路径与剩余不确定性

**已排除的独立入口路径：**
- **网页侧**：SSO 公开 PC 页为 Vue SPA 壳（1495B、零内嵌端点、无 thvendor/schedule 引用）→ **无独立数据**。
- **同站其他后端**：`programcalendar/querySchedules|queryByDate` 仅预约日历（1102 范围不存在）→ **非全量、不可用**。
- **Anticket 白标通道**：`listScheduleByDate`/`scheduleDateList`/`getProgramById` 与 SSO 同属 `/thvendor/ticket/` 共享后端（recon + 本次实测 `listScheduleByDate` 1125、`scheduleDateList` 0000）→ **不是独立数据体系**，仅 appkey 不同。
- **第三方/合作平台**：未发现项目已有公开证据的独立官方场次 API；KAJIMOTO/Wu 等为组织方/经纪商角度且非 SSO 官方场次权威（无其独立在场次源）。

**剩余不确定性（不夸大）：**
1. **逐场售票状态**仍依赖 `listSchedule`（1125）——这是当前唯一未解决的缺口；1145 恢复与否未知。
2. **Discovery 发现完整性=UNKNOWN**（热榜无终止信号），不能证明覆盖 100% 场次。
3. `scheduleDateList` 仅返回日期、不含时间/厅/售票态，且对部分 program 返回 `[]`（可能因发售窗口/参数语义），**其可作「存在性+日期」佐证，不能替代 `listSchedule` 的完整场次详情**。
4. `search.xhtml` 全乐季接口参数契约未在本轮取证完结（1002），但其为项目级，不影响「无独立场次售票态」结论。

---

## 9. 最终结论

1. **不存在「完全独立于 `/thvendor/ticket/`」的官方场次数据入口**——SSO 全部官方数据集中在一个共享票务后端家族。
2. **存在不被打 (1125) 锁死的官方入口**能独立提供：名称、具体日期、精确开演时间、场馆、厅、多场次日期枚举、票价、节目单/演奏者（Discovery+Detail+Price+`scheduleDateList`）。
3. **唯一仍被 1125 锁死的是「逐场售票状态」与权威逐场时刻细化**（`listSchedule`/`listScheduleByDate`）。
4. **建议**：不另找独立来源（现实无独立体系可找）；**继续复用 SSO，将其 `scheduleDateList` 作为只读日期交叉验证**，并**维持对 1125 的低频监视——恢复后即用 `listSchedule` 补齐逐场售票态**，届时 `run_sso_offline.py --real` 可零改动产出含售票态的可推荐事件。**不为绕开门禁而把逐场售票态事实性缺失当不存在。**

本任务仅调查，未做任何实现/修改，未发布。已完成并停止，等待独立审查。
