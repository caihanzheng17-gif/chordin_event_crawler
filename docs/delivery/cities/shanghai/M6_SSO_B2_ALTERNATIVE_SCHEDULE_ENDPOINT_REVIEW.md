# M6 — SSO B2：替代 Schedule 场次接口专项调查（Alternative Schedule Endpoint Review）

- 日期：2026-11-24
- 性质：**只读接口调查 + 少量低频率真实探测**。未修改任何代码/测试/配置/数据/Adapter/Frozen Core/Event Schema/共享质量规则/推荐规则/已完成的 B1 改动；未发布、未改 current pointer（仍为只读核验 `20261124-113544-948074`）；未重跑现有爬虫/测试；未绕过登录/验证码/访问控制/反爬/签名/Token；未购票/下单/操作用户账户；未重复高频请求 1125 接口（仅对 `listSchedule` 做**单次**受控复探）；对其它候选入口仅单次低频探测。未扩大至其它城市/其它来源。
- **结论（判定先行）：未找到能完整替代 Schedule 的 A 类接口；「逐场记录」可经 Discovery 达到 B 级（无权威票务状态）；「权威逐场售票状态」仍唯一依赖 1125 门禁内的 `listSchedule`/`listScheduleByDate`，无任何替代 → 该缺口维持 D。本次不强行得出 PASS。** 详见 §6。
- 证据来源：SSO 官方 PC 前端主包 `symphonypc/static/js/app.1bc4bbc3.js`（180,805 B）端点全图 + 对官方端点的低频率 POST 实测 + 既有 SSO/Anticket 探查报告与 fixtures。

---

## 0. 结论提要（判定先行）

| 问题 | 判定 |
|---|---|
| 是否存在**完整替代** Schedule（逐场记录 + 逐场票务状态）的官方/可验证接口？ | **否（未发现）** |
| 官方前端是否存在不同于 `listSchedule` 的**逐场售票状态**查询入口？ | **否** — 前端 `thvendor/ticket/` 下**唯一**路径就是 `listSchedule`（单次复探仍 1125） |
| 是否存在独立于 `/thvendor/ticket/` 的数据体系？ | **否** — SSO/（Anticket 白标 `lengliwh`）同属共享 `/thvendor/` 后端家族；PC 包内 `anticket.lengliwh.com` 佐证同源 |
| 能否取得**逐场记录**（每场名称/日期/时间/厅）？ | **能（B 级）** — `getHotProgramList` 即按每场拆行；**本次跨 104 个近期 programId 复探 `scheduleDateList` 验证「一 id 一日期」**（0 个多日期） |
| 能否取得**逐场售票状态**（在售/售罄/allowBuy/sessionKey）？ | **否** — 仅 `listSchedule`/`listScheduleByDate` 有，均 1125；无其它来源 |
| `getHotProgramList` 是否支持分页/日期范围/分类筛选？ | **分页/日期范围/`isHot` 均被忽略**；**`date` 参数被支持**（本次新发现：按场次日期过滤）；`category` 部分生效 |
| `search.xhtml` 是否可补全参数？ | **未可（参数契约未从 PC 包恢复，全试 1002）**；且即便可调也是项目级，无场次级数据 |

---

## 1. 已检查的接口及实际请求结果（本轮实测，2026-11-24）

全部为 `shsymphony.cn` POST（header `cmpappkey: shsymphonyPC`，form-urlencoded，与本源 Adapter 同款公共头；低频率、单次探测）。

| # | 入口 | HTTP/errcode | 提供数据 | 本轮判定 |
|---|---|---|---|---|
| 1 | `/thvendor/ticket/program/getHotProgramList.xhtml`（Discovery） | 200 / **0000**，652 行 | 每行=一场具名演出：`id`/`cnName`(内嵌日期)/`fullCnName`/`startTime`(精确到分)/`endTime`/`stadiumName`/`venueName`/`category`/`smallCategory`/`showMode`/`status`/`saleType`/`releaseStartTime/EndTime`/`minPrice/maxPrice`… | **B（逐场记录，无票态）** |
| 2 | `/thvendor/ticket/scheduleDateList.xhtml` | 200 / **0000** | 逐 `programId` 返回**扁平日期字符串数组**（如 `["2026-12-02"]`），无时间/无场次标识/无票态 | **C/弱 B（日期枚举）** |
| 3 | `/thvendor/ticket/listSchedule.xhtml`（现行 SCHEDULE_PATH） | 200 / **1125**（单次复探 21835） | 每场 `playDate/playTime/playEndTime/venueName/usedStatusMsg/usedStatusCode/allowBuy/showStatus/sessionKey`（**唯一权威逐场票态**） | **A 的唯一来源 / D 缺口** |
| 4 | `/thvendor/ticket/listScheduleByDate.xhtml`（Anticket 白标同族同名） | 1125（本轮初未重探；既有 Anticket 预检记录对所有已探节目均 1125） | 同上的按日期逐场详情 | **D** |
| 5 | `/thvendor/symphony/program/search.xhtml` | 200 / **1002**（21 组参数全 1002） | 项目级分页（参数未补全） | **B/C** |
| 6 | `/thvendor/symphony/program/programTypeList.xhtml`（**本次新发现**，来自前端 JS） | 200 / **0000 但 `data:{}` 空**（4 组参数均空） | 节目类型/目录，需未获知的参数 | **C（不可用）** |
| 7 | `/thvendor/symphony/program/getById.xhtml`（Detail） | 0000（既有） | `programId`/`cnName`/单 `startTime`/`castList`/`programInfo`/`venueName` | B/C |
| 8 | `/thvendor/symphony/program/getTicketPriceList.xhtml`（Price） | 0000（既有） | `[{price,remark}]` 票价区间 | B/C |
| 9 | `/thvendor/symphony/program/getProgramMonths.xhtml` | 0000（既有） | 乐季月窗口 | C（发现辅助） |
| 10 | `/symphony/program/homeProgramList.xhtml` / `homeProgramList2.xhtml`（**本次新发现，非 thvendor**） | **404**（当前 host 不可达/不同环境） | — | D（不可用） |
| 11 | 前端主包 `app.1bc4bbc3.js` | 200（本轮新拉取） | 端点全图：`thvendor/ticket/` 下**仅 `listSchedule`** | 证据源 |

> 注：本轮未重探 Anticket 主机的 `listScheduleByDate`（避免再触发共享后端 1125 请求）；其 1125 状态沿用既有 `M6_ANTICKET_PREFLIGHT.md` 的实测记录。SSO `listSchedule` 本**只做单次**受控复探以确认现状。

### 1.1 各接口实际字段 / 返回

- **Discovery（实测 652 行）**：行键含 `minPrice/maxPrice`（多为 None/0，票价走 Price 接口）、`category`（如「交响乐」）、`showMode`、`saleType="sale"`、`status="Y"`、`releaseStartTime/EndTime`。**这些是通用节目标记，非逐场可售态**（既有报告已证：652 行含大量历史节目仍恒 sale/Y）。
- **`scheduleDateList`（实测多个近期 programId）**：`21835→["2026-12-02"]`、`21807→["2026-12-11"]`、`21935→["2026-12-09"]`、`21964→["2026-12-02"]`。**纯日期数组，无 time/sessionKey/票态**。
- **`listSchedule`（单次复探 21835）**：`{"msg":"业务系统繁忙，请稍后重试！","errcode":"1125","data":null,"success":false}` → **现状仍 1125**。
- **前端 JS 端点全图**（180,805 B，`app.1bc4bbc3.js`）：
  - `thvendor/ticket/`：**仅 `listSchedule.xhtml` 一个**。
  - `thvendor/symphony/program/`：`getById` / `getProgramMonths` / `getTicketPriceList` / `programTypeList` / `search`（+ `programcalendar/queryByDate|querySchedules`）。
  - 成员/订单端点（`member/ticket/order/checkSchedulePermission`、`member/show/order/*`、`member/membership/order/*` 等）属**购票流程、需登录、同属 1125 后端**，非公开场次查询。
  - 远程资源：`https://anticket.lengliwh.com`（**佐证 Anticket 白标与 SSO 共享同一后端团队/体系**）；基础 host 仅 `www.shsymphony.cn`。
  - **无 miniprogram / weixin / 独立 H5 host / 第二后端引用**。

---

## 2. 候选接口的字段与调用关系（含本轮新发现）

### 2.1 逐场枚举能力（关键新证据：一 id 一日期）

对 `scheduleDateList` 在**近期 programId（id≥21600，310 个）中按 `[::3]` 抽样 104 个**逐 id 复探：

- **0 个多日期**；26 个单日期、78 个返回空。
- 结合 Discovery 中「迪欧蒂玛（一）（二）（三）/ 多场高清放映」等**多场次节目被拆成独立 programId、各自单日期**（58 组同 `fullCnName` 多 id），可确证：
  **SSO 的「一场具名演出 ≡ 一个 programId ≡ 一个日期」模型成立** —— Discovery 本身即逐场（逐 session）枚举器，无需 `listSchedule` 提供「某节目多场次」的聚合拆分；`listSchedule` 在此模型下主要提供逐场**票态 + 权威确认**。

- `getHotProgramList` 新增确认的 **`date` 参数**（本轮新发现）：`date=2026-12-11 → [21807 上交室内乐4, startTime 2026-12-11 19:15]`；`date=2026-12-02 → 2 行（21964 哈姆雷特 + 21835 安德谢夫斯基）`。即**按场次日期过滤**项目行；仍为项目级（一行=一场），非逐场票态。

### 2.2 票务状态获取（无替代，负证据）

- 前端 `thvendor/ticket/` 唯一路径 = `listSchedule`（本次单次复探 1125）。
- Anticket 白标主机（`shgtheatre.com` / `anticket.lengliwh.com`）的 `listScheduleByDate` 既有预检实测对**所有已探节目均 1125** → 共享后端在逐场票态层整体故障，**不是 SSO host 单点问题**。
- Discovery 的 `saleType/status/releaseFlag/minPrice/maxPrice` 为通用/项目级标记，**不能充当逐场票态**（既有负证据沿用在案）。
- 结论：**权威逐场票态（在售/售罄/allowBuy/sessionKey）在官方体系中只有 `listSchedule`/`listScheduleByDate` 一处，当前 1125**。

### 2.3 `search.xhtml` / `programTypeList` 参数契约

- `search.xhtml`：21 组参数（keyword/programName/title/date/month/yearMonth/pageNum/pageSize/category/programType/programId/id/isRecommend…）**全部 1002**。调用点在懒加载 chunk、未随主包下发，本轮无法从保留证据恢复其确切必填参数。即便补全，其为**项目级分页**（B/C），不产出逐场票态，不改变 A/B/C/D 结论。
- `programTypeList.xhtml`：4 组参数均 `0000` 但 `data:{}` 空（同样需前端列表页的隐藏参数）。不构成场次来源。

---

## 3. 多场次枚举能力

- **判定：能（B 级）**。Discovery 即按「一场一 id 一日期」展开（58 组多场次节目各自独立行、独立日期）；`scheduleDateList` 交叉确认单日期；本轮 104 个近期 id 复探 **0 多日期** → 不存在「同 programId 多 field 需 Schedule 聚合并拆分」的场景。
- **残余不确定性**：Discovery 的**发现完整性仍为 UNKNOWN**（热榜无分页/终止信号，Route A）——不能证明「覆盖了全部真实场次」，只是「凡列出的每场均有准确日期/时间」。Yuan 此与既有结论一致，非本轮新增。

---

## 4. 票务状态获取能力

- **判定：不能（唯一来源 1125，无替代）**。
- 权威逐场票态字段（`usedStatusMsg=售票中/已售罄、allowBuy、showStatus=在售/售罄、sessionKey=programId-date`）实证形态见既有 `fixtures/anticket/anticket_schedule.json`（同一共享后端、`listScheduleByDate` 的**成功响应样本**），但该接口当下 1125。
- 无任何前端端点、无白标、无第三方官方接口可替代此逐场票态。

---

## 5. 每个候选接口的 A/B/C/D 结论

| 接口 | 分类 | 依据 |
|---|---|---|
| `getHotProgramList`（Discovery，含 `date` 筛选） | **B（逐场记录，无票态）** | 一行=一场具名演出，含名称(+内嵌日期)/精确时间/场馆/厅/分类；**无逐场票态**；发现完整性 UNKNOWN |
| `scheduleDateList` | **C / 弱 B** | 逐 program 返回**日期数组**（无 time/ID/票态）；本轮证「一 id 一日期」；作存在性+日期佐证，不能替代 Schedule 详情 |
| `listSchedule` / `listScheduleByDate` | **D（唯一票态来源，被 1125 锁死）** | 唯一含 `allowBuy/usedStatusMsg/showStatus/sessionKey` 的逐场票态；现状 1125（共享后端级） |
| `getById`（Detail） | **B/C** | program/cast/名称/单 startTime；无场次枚举/票态 |
| `getTicketPriceList`（Price） | **B/C** | 票价区间，独立于 1125 |
| `getProgramMonths` | **C** | 乐季月窗口；发现辅助 |
| `search.xhtml` | **B/C** | 项目级分页；参数契约未恢复（21 组试全 1002） |
| `programTypeList` | **C（不可用）** | 0000 但 `data:{}` 空；参数缺失 |
| `homeProgramList` / `homeProgramList2`（非 thvendor） | **D** | 当前 host 404；不同环境 |
| 前端成员/订单端点 | **D（不入赞）** | 购票流程、需登录、同 1125 后端 |

**总体判定：A = 无；B = Discovery（逐场记录，无票态）部分可达；C = search/price/programMonths/typeList/scheduleDateList；D = 逐场票态缺口仍唯一依赖 1125 的 `listSchedule`/`listScheduleByDate`，无替代。**

---

## 6. 最终回答

1. **已调查的接口及结果**：见 §1 表（Discovery/`scheduleDateList`/`listSchedule`/`search`/`programTypeList`/`homeProgramList` + 前端 JS 端点全图）。
2. **候选接口字段与调用关系**：见 §2（`date` 参数为新发现；一 id 一日期实证；无逐场票态替代）。
3. **多场次枚举能力**：能（Discovery 逐场拆行，B 级）；但发现完整性 UNKNOWN。
4. **票务状态获取能力**：不能（唯一 `listSchedule`/`listScheduleByDate`，1125，无替代）。
5. **A/B/C/D 结论**：见 §5。
6. **是否找到可用替代链路**：**未找到能替代 Schedule 逐场票态的链路**。故给出「调查边界 + 下一步最值得验证的入口」（§7），不强行 PASS。

---

## 7. 调查边界与下一步最值得验证的入口（仅建议，不实施）

### 7.1 本轮的明确边界 / 已排除

- **「独立于 `/thvendor/` 的第二后端」**：前端端点全图 + `anticket.lengliwh.com` 佐证充分表明不存在。`homeProgramList*`（非 thvendor）当前 404、不同环境，不可用。
- **「移动端 / 小程序专用场次接口」**：PC 主包内无第二 H5/小程序 host 引用；响应式 SPA 的移动路由仍走同一套 app.js 端点（`thvendor/ticket/listSchedule` 唯一）。未发现小程序独立后端证据。
- **「Anticket 白标」**：与 SSO 同共享后端；其 `listScheduleByDate` 亦 1125（既有预检）。不是独立数据体系。
- **`search.xhtml` 参数契约**：调用点在懒加载 chunk，本轮无法从已保留证据恢复；且其为项目级，不影响结论。

### 7.2 下一步最值得验证的入口（按价值排序）

1. **`listSchedule` / `listScheduleByDate` 的 1125 恢复（首要，零代码）**：这是逐场票态的唯一权威来源。恢复后 `run_sso_offline.py --real` 可零改动产出含票态事件。建议**维持低频只读复探**（如隔日单次），不重试高频、不绕过。
2. **`getHotProgramList` 的 `date` 参数**：作为只读的「日期→节目」交叉校验辅助（发现完整性旁证），不替代票态；若要纳入，属只读增强、非本轮接入。
3. **`search.xhtml` / `programTypeList` 参数契约**：若将来需要「全乐季项目级发现」，可从懒加载 listing chunk 反推参数；但对本任务 A/B/C/D 无实质增益，优先级低。
4. **（产品层，独立立项）逐场票态缺失的呈现语义**：与 `M6_SSO_PRICE_EMPTY_RESPONSE_SEMANTICS_REVIEW` 类似——Discovery 已能给逐场记录（B），但无票态；是否把「无票态」如实呈现为「票务未知」而非 NEEDS_CHECK 属产品/规则决策，超出本只读调查范围。

### 7.3 最小接入方案（仅在将来出现 A/B 替代时）

若出现可用逐场票态来源（最现实即 `listSchedule` 恢复），最小改动仍建议**零代码**：沿用 `run_sso_offline.py --real` + 冻结 `sources.sso.py`，数据自洽。若采纳 Discovery 作为无票态逐场记录（B），则须显式接受 `ticket_status` 恒 UNKNOWN，并**不因此放宽 `data_status`/质量规则**（与既有「不为绕门禁而降质」立场一致，不推荐主动走此路）。

---

## 8. 遵从性声明

- ✅ 只读调查；未修改代码/测试/配置/数据/既有报告；仅新增本报告一个文件。
- ✅ 未发布、未改 current pointer（只读核验 `20261124-113544-948074` 未动）。
- ✅ 未绕过访问控制/登录/验证码/签名/反爬；未购票下单。
- ✅ 对 1125 的 `listSchedule` 仅**单次**受控复探；未高频重试。
- ✅ 临时探测目录 `_b2_probe/` 已清理（不残留多余文件）。
- ✅ 未扩大至其它城市/来源；未放宽 Event 质量标准。

**未找到可替代 Schedule 的 A 类接口；逐场记录可达 B（无票态）；逐场票态缺口维持 D。已如实记录调查边界与下一步入口，不强行 PASS。已完成并停止，等待独立审查。**
