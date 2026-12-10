# M7 — Anticket 逐场 URL 与详情补全路径预检报告

- 日期：2026-12-02（项目时区）
- 性质：**严格只读调查**。未修改任何代码 / test / fixtures / Frozen Core / 推荐规则 / `current_run.json` / 正式交付 / `SOURCE_TRUST_MATRIX.md`；未发布；未编辑 Notion。唯一新增 = 本报告。临时取证文件已删除。
- 调查对象：`sources/anticket.py`、`scripts/run_anticket.py`、`tests/test_anticket*.py`、`fixtures/anticket/`、正式交付 Anticket 输入 `M4_S3_RUNS/20261201-201121-900717/inputs/anticket-e5cde98b0c8640289a4c9ce79d211d6a.ndjson`，以及官方站点 www.shgtheatre.com 的**低频只读探测**（含其 SPA 前端 JS 静态资源分析，均为少量 GET；对 thvendor ticket API 的探测为低频、单次，未刷量、未绕过 1125、未触碰购票/下单流程）。
- 交付判断：**NO_GO（就 source_url 而言）**；详情补全已基本到位，剩余仅信息完整度收益且无来源侧可行路径。详见 §7/§8。

---

## 1. 链路追踪表（全链路 URL / 方法 / 字段来源）

| 环节 | 文件:函数 | 方法/URL | 输入 → 产出 | 字段来源 |
|---|---|---|---|---|
| Discovery | `anticket.py:fetch_discovery` | POST `https://www.shgtheatre.com/thvendor/ticket/program/getHotProgramList.xhtml`（`cmpappkey=grandtheatrepc`，body 空） | payload → `discover()` → `List[DiscoveredProgram]` | `programId/id`、`programName/name/cnName/fullCnName`、`venue/stadiumName`、`venueName`、`city/stadiumCityName`、`startTime/endTime`、`minPrice/maxPrice` |
| Detail | `anticket.py:fetch_detail(pid)` | POST `…/thvendor/ticket/program/getProgramById.xhtml`（`programId=`） | payload → `parse_detail()` 富化 `DiscoveredProgram`（含 `program_key`） | 同 discovery 键 + `programKey`、`programInfo/showContent`（program 文本） |
| 节目元数据 | `anticket.py:parse_program_metadata(detail)` | 纯函数（无网络） | → `{"program","performers"}` | `program/programText/repertoire/programInfo/showContent`；performers 读 `performer/performers/artist`（源响应**无这些键** → 恒 None） |
| 场次日历 | `anticket.py:fetch_session_dates(pid)` | GET `…/thvendor/ticket/scheduleDateList.xhtml`（`programId=`） | → `parse_session_dates()` → `List[date]` | `data` 数组 |
| 逐场/票态 | `anticket.py:fetch_sessions(pid,date)` | GET `…/thvendor/ticket/listScheduleByDate.xhtml`（`programId`,`date`） | → `parse_sessions()` → `List[dict]` | 每 session: `date/showDate`、`playTime/startTime`、`venueName`、`usedStatusMsg/showStatus/allowBuy/availableNum`（→ `map_ticket_status`）、`sessionKey` |
| Event 构建（session 路径） | `anticket.py:sessions_to_events` | 纯函数 | session → `Event`，`RawCandidate(source_url="")` | 见上；`source_url` **硬编码 `""`** |
| Event 构建（Discovery-fallback 路径，1125 时） | `anticket.py:discovered_show_fallback_events` | 纯函数 | Discovery 确认场次 → `Event`，`source_url=""`，`ticket_status=UNKNOWN` | 仅用 Discovery 行 `start_time` 与 metadata；`source_url` **硬编码 `""`** |
| 收尾 | `run_anticket.py:main` | — | `audit_log.start` → 逐 event `append_event` → `_drop_past_events`（过去日期门）→ `finish` → `sqlite_store.rebuild` | — |
| 运行证据 | 交付 `e5cde98b` | — | 5 行：2×NEEDS_CHECK / 3×recommendable，`ticket_price` 有价，`ticket_status=UNKNOWN`，program 3 行有、2 行空，performers 全空，**`source_url` 全空** | — |

**关键代码事实**：`sessions_to_events`（anticket.py:240 `RawCandidate(source_url="")`）与 `discovered_show_fallback_events`（anticket.py:290 同）**硬编码 `source_url=""`**——adapter 从不产 URL；`parse_detail` 已提取 `program_key` 但只存于 `DiscoveredProgram.program_key`，**不写入 Event schema、不用于任何 URL 构造**。

---

## 2. 官方页面是否存在稳定逐场 URL —— 决定性证据（REAL）

### 2.1 探测结论：**NO - 官方站点无公开、免登录、稳定的逐场节目 URL**

真实低频 GET（`www.shgtheatre.com`，2026-12-02）：

1. **站点根 = 纯 SPA 壳**：`GET /` → 200，重定向到 `/shtheatre/index.html`（3806B 静态 shell，无 SSR 内容）。非 hash 路径（如 `/program/22557`、`/p/22557`、`/detail/22557`、`/program.html?id=22557`）一律 **404**（无 history 回退）——与 SSO 完全同型。
2. **hash 路由全返回同一 shell**（如 `/#/program/22557` → 200 同 3806B）——内容靠客户端 JS 渲染，HTTP 层面无法区分、无 SEO 深链。
3. **路由表（从 SPA bundle `index-24a8b87e.js` 逆向）**：顶层公开路由 = `/index`、`/tour`、`/calendar`、`/education`、`/register`、`/login`、`/forget`、`/search`、`/success`、`/activity`、`/mall`、`/point`、`/member`、`/package`、`/mine`、`/ticket`。**没有任何以 programId / programKey / sessionKey 为 URL 段的「逐场节目公开详情页」路由**。`/:pathMatch(.*)` → 重定向 `/index`。
4. **`program` 与 `event` 路由是营销品牌页，非逐场**：逆向其 chunk（`program-141c368a.js`、`event-d7ae8ab5.js`）证实它们是「剧目品牌 / 活动品牌」广告轮播页（`adflag` 广告位 + logo + description），**不渲染任何具体节目**（无名称/日期/场馆）。
5. **唯一的逐场承载点是登录后的购票流程页**：`/ticket` 父路由 `meta:{needLogin:!0}`，重定向 `/ticket/list`，其子路由 `ticketDetail`（`detail/:id`）、`chooseSeats`（`seats/:id`）均为**登录门内**的购票/选座页。前端用 `programKey`/`sessionKey` 作为 **API 请求 params**（读取后写入 localStorage，再作 header），**不是 URL 路径段**。路由守卫 `beforeEach` 显示程序卡点击 → `/#/ticket/detail/{query.id}`（`query.id` 是会话/节目身份，须登录）。

### 2.2 三 URL 关系（项目 URL / 详情 URL / 票务 URL）
- **项目 URL / 详情 URL**：官方站点**不存在**独立的、非登录的逐场项目详情公共页。
- **票务 URL**：`/#/ticket/detail/{id}`、`/#/seats/{id}`——仅登录门内可访问的 SPA 购票/选座页；`id` 语义未证实等于 discovery 的 `programId`，且是查询参数而非 path 段的稳定业务键。

### 2.3 结论分级
- 逐场 URL 存在性：**REAL（真实探测）**——不存在可用的公开逐场 URL。
- 票务页 URL 可作为 source_url：**NO（理由 = 登录门 + SPA 壳 + id 语义未证实 + 反伪造政策）**。

---

## 3. 能否从现有响应字段可靠构造逐场 source_url —— **否（GUESS 级，禁止）**

字段盘点（来自 discovery / detail / session 真实响应）：
- `programId`（如 `22557`/`22812`）、`programKey`（如 `2612021742xawfad0f0d158ce628e2e8`）、`programCode`（如 `PS2611061703008960`）、`sessionKey`（如 `22557-20260916`）。

上述任何键**都无法映射到任何已验证的公开 URL**：
- 官方 SPA 无对应路由承段（§2）。
- 前端把这些键当 API 请求参数 / localStorage 身份，**不**当 URL 路径段。
- 唯一候选票务页 URL 需登录且 `id` 语义未证实。

**判定：任何"用 programId/programKey 拼 URL"都属 GUESS（无证据）**。遵循项目反伪造政策（`SOURCE_TRUST_MATRIX.md` P1 与 `tests/test_source_provenance.py`：anticket 无树内可验证的逐场 URL → **必须保持 `source_url=""`**），与 SSO 同处理。**本轮不改代码、不拼 URL。**

---

## 4. 1125 门禁范围表（真实探测 + 代码推断）

| 接口 | 前缀 | 引用点 | 本次探测状态 | 是否 1125 阻 | 影响字段 |
|---|---|---|---|---|---|
| `getHotProgramList.xhtml` | `/thvendor/ticket/` | `fetch_discovery` | **errcode=0000（working）** | 否 | 发现层整行（名称/场馆/日期/价格） |
| `getProgramById.xhtml` | `/thvendor/ticket/` | `fetch_detail` | **errcode=0000（working，本次 22812/22699 均成功）** | 否 | program/price/programKey 等详情 |
| `scheduleDateList.xhtml` | `/thvendor/ticket/` | `fetch_session_dates` | M6 预检实证可返回真实日期（本轮未重复探测） | 否 | 场次日历 |
| `listScheduleByDate.xhtml` | `/thvendor/ticket/` | `fetch_sessions` | **errcode=1125「业务系统繁忙」（本次 22812 复现）** | **是** | **逐场票态（ticket_status）**；payload 整体不可用 |
| `querySchedulesByDate.xhtml` | `/thvendor/programcalendar/` | 前端日历（adapter 未用） | 返回 1102「日期不存在」，参数契约未证实 | 未证实（非 1125） | 未知（无证据，不推断） |

**决定性事实**：
- **price/program 通道（`getHotProgramList` + `getProgramById`）不依赖被 1125 锁的 `listScheduleByDate`**——正式交付 3 行 recommendable 有价、program 3 行有文字即实证。
- **ticket_status 是唯一被 1125 锁死的字段**：`map_ticket_status` 只认 session 行显式信号（`usedStatusMsg`/`showStatus`/`allowBuy`/`availableNum`），这些**全部来自 `listScheduleByDate`**；1125 时 `fetch_sessions` 抛业务码 → `run_anticket` 走 `discovered_show_fallback_events` 保 Discovery 确认场次、`ticket_status=UNKNOWN`。
- **不绕过 1125、不通过票务页/前端字段推断 ON_SALE**：本调查未做任何绕过；`source_url` 无票务深链是另一重防线（登录门），`ticket_status` 保持 UNKNOWN 如实。

---

## 5. 未消费字段表（对照 parse 逻辑与真实响应 keys）

真实 `getProgramById` 响应（22812/22699）top-level keys 与 adapter 消费情况：

| 字段 | 示例值 | adapter 是否消费 | 说明 |
|---|---|---|---|
| `programInfo` | HTML 曲目文本（4817B） | ✅ `parse_program_metadata`（program） | 已消费 |
| `showContent` | HTML 简介（4753B） | ✅ 同上（fallback 键） | 已消费 |
| `minPrice`/`maxPrice` | 280.0/880.0 | ✅ `parse_detail`（price） | 已消费 |
| `startTime` | `2026-12-04 19:30:00` | ✅（fallback 路径 / 投影日期） | 已消费 |
| `programKey` | `2612021742xawfad0f0d158ce628e2e8` | ⚠️ 提取存于 `DiscoveredProgram.program_key`，**不写 Event schema、不用于 URL** | 采集未提取（无验证 URL 可映射） |
| `programCode` | `PS2611061703008960` | ❌ 未读 | 稳定节目码；无验证 URL 映射（GUESS 会拼） |
| `saleType`/`status`/`showMode`/`showSite`/`releaseStartTime`/`releaseEndTime`/`dynamicValue`/`ticketsNotice`/poster 组 | — | ❌ 未读 | 程序级展示/运营元数据，非逐场可售语义；不在 V1.1 投影 |
| `performer`/`performers`/`artist`/`conductor`/`solo*` 键 | **响应中不存在（22812/22699 均 0 命中）** | —（读也恒 None） | **结构性源端缺，永久**：`parse_program_metadata` 的 performers 恒 None，符合交付全空 |

**小结（三档）**：
- **已完成 / 已消费**：price（`minPrice/maxPrice`）、program（`programInfo/showContent`）、日期/时间/场馆/厅。
- **采集未提取（有真实字段但无验证 URL 可落）**：`programKey`、`programCode`——仅信息完整度候选，且**无可验证的逐场 URL 承载**，故不可落 `source_url`（GUESS 拼 URL 属反伪造红线）。
- **结构性缺失（source 无字段）**：performers（0 可达，永久）。
---

## 6. 概要证据分级汇总

| 结论 | 证据性质 |
|---|---|
| 官方站点为纯 SPA 壳、无历史回退、非 hash 路径 404 | **REAL**（真实 GET） |
| 路由表无逐场节目公开详情路由；`program`/`event` 为营销品牌页 | **REAL**（bundle 逆向 + chunk 内容） |
| `/ticket` 购票/选座页需登录，programKey/sessionKey 为 API 请求参数非 URL 段 | **REAL**（bundle 逆向 + 路由守卫） |
| 逐场 URL 不存在 → source_url 不能派生、须保持空 | **REAL**（存在性否定为真实证据）|
| price/program 通道非 1125 阻 | **REAL**（直播 errcode=0000 + 交付有价/有 program） |
| `listScheduleByDate` 仍 1125 | **REAL**（本次复现 errcode=1125） |
| performers 结构性缺（0 可达） | **REAL**（两次真实 detail 响应均无 performer 键） |
| `querySchedulesByDate.xhtml`（programcalendar 前缀）能否枚举场次 | **无证据 GUESS**（参数契约未证实；不作任何断言与应用） |
| programCode/programKey 若拼 URL 大概率是真实页面 | **GUESS → 禁止**（无验证页面，反伪造红线） |

---

## 7. 交付判断

### 结论：**NO_GO（就「补 source_url」而言）；详情补全已到位，无来源侧可行路径。**

依据（分三档）：
1. **source_url：NO_GO（决定性）。** 官方站点无公开、免登录、稳定的逐场 URL（真实探测否定）；唯一候选为登录门内购票 SPA 页，其 `id` 语义未证实；从 `programId/programKey/programCode` 拼 URL 纯属 **GUESS**，违反项目反伪造政策（`SOURCE_TRUST_MATRIX.md` P1 + `tests/test_source_provenance.py` 明确钉住 anticket `source_url==""`）。**本轮不改代码。**
2. **program 补全：无新增路径。** `parse_program_metadata` 已读 `programInfo/showContent`（非 1125 通道）；正式交付 3 行 recommendable 中 2 行已有 program，1 行（`歌剧魅影`）空是该节目 detail 本身无 programInfo/未取到。剩余 2 行 NEEDS_CHECK 的 `program` 一行为 `巴黎圣母院`=None（该 program 详情无 program 文本）。**可达=详情有 programInfo 的行**，而该通道已接、已消费——无采集未提取的 program 增量。
3. **performers：NO_GO（结构性）。** 源响应无 performer 键（2 真实 detail 实证），0 可达，永久。
4. **ticket_status：NO_GO（1125 锁 + 反爬不绕）。** 唯一被 1125 锁的字段；保持 UNKNOWN 如实。

> 与 `M6_SOURCE_QUALITY_IMPROVEMENT_PRIORITY.md` §2.3 结论一致（Anticket source_url 需只读确认官方节目页 → 本报告完成确认 = **不存在**，故维持 empty 决策），并为该报告第 3 条「Anticket source_url 补全」优先级项**闭合**：因官方无逐场页，该项**不可行**，应从可做清单移除。

### 若仍要做的（仅信息完整度、非 URL）最低清单（**本轮不改**，供产品决定是否立项）
- 无（source_url 无来源侧可行路径；program 已消费；performers 结构性缺）。

### 观察项（非开发）
- 低频监视 `listScheduleByDate` 的 1125 是否恢复（服务器端条件，非代码可解；不重试、不绕过）。恢复后仅影响 **ticket_status**（可逐场映射售罄/在售等），不影响 recommendable/INCLUDED 闸门（闸门 = `data_status==VERIFIED AND music_scope==CLASSICAL`，`pipeline/recommend.py`）。
- 若官方未来上线**公开免登录的逐场详情页**（SSR 或带稳定 path 深链），再重新评估 source_url 派生（届时须：真实页面 HTTP200 + programId/programKey 与页面身份对应关系实证，方可落 URL）。

---

## 8. 局限声明
- 本报告为只读调查，未做全量网络重审；对官方站点仅做了低频、少量 GET（根页、SPA bundle 及 2 个 chunk、thvendor ticket API 的 detail/session-dates/listScheduleByDate/calendar 各少量单次探测），未刷量、未绕过 1125、未触碰登录/购票/选座流程。
- `querySchedulesByDate.xhtml`（programcalendar 前缀）的真实参数契约未从前端 JS 确认（本次试探均返回 1102），故**未就其能否枚举场次作任何断言**；它即便可枚举场次，也不提供 source_url（非页面），亦不影响本报告结论。
- SPA 前端 bundle 分析基于站方静态资源（`/shtheatre/static/index-24a8b87e.js` 与 `program-*/event-*` chunk）逆向；路由元信息（`needLogin`）以 bundle 为准，个别 chunk 的运行时行为可能随版本变化，但逐场公开深链缺失这一结构性事实不受影响。
- 正式交付数字以 `20261201-201121-900717` 输入的 Anticket NDJSON 实测为准。
- 未修改任何代码/test/fixtures/Frozen/规则/`current_run.json`/Notion；临时取证文件已删除；仓库源码与测试 mtime 无变化。
