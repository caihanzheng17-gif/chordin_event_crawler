# M6 — Anticket 接入预检报告

- 日期：2026-11-23
- 性质：**只读预检**。未修改任何代码/test/config/数据；未改 Event Schema/Frozen Core/推荐逻辑/正式 Runtime；未发布、未改 current pointer（`20261122-200653-154955` 不变）；未尝试绕过 appkey；仅做少量有界真实请求（discovery + 1 个节目的 detail/session + 若干 session-dates/sessions 探测，非大规模）。未修改 Defensive 设计/额外审计。
- **结论：DEFER**（当前接入可行性不足——session 层被源端 1125 阻塞，当前无法产出任何事件；但 adapter 与真实 discovery/detail 路径扎实，条件恢复后可重新评估）。

---

## 1. 真实证据（区分 fixture / 离线测试 / 真实网络）

| 证据 | 来源 | 性质 |
|---|---|---|
| discovery→2 programs（上海大剧院，Sep-13 快照） | `fixtures/anticket/anticket_discovery.json` | **fixture** |
| detail/schedule/schedule_dates/error 各 1 | `fixtures/anticket/*.json` | **fixture** |
| 17 个解析/映射单测 | `test_anticket_adapter.py` | **离线测试**（全部纯 parser，fixture 驱动） |
| **真实 discovery：errcode=0000，44 programs，多场馆，含近期古典** | 本次有界真实请求 | **真实网络** ✅ |
| **真实 detail（扬·沃格勒 22812）：errcode=0000，含节目文字、无 performers 字段** | 本次有界真实请求 | **真实网络** ✅ |
| **真实 session_dates：errcode=0000，部分返回真实日期，部分空** | 本次有界真实请求 | **真实网络** ✅ |
| **真实 listScheduleByDate：本次所有已探测节目，其 `listScheduleByDate` 请求均返回 1125「业务系统繁忙」** | 本次有界真实请求 | **真实网络** ❌（阻塞） |

**关键**：discovery/detail 的真实路径是通的；本次所有已探测节目，其 `listScheduleByDate` 请求均返回 1125「业务系统繁忙」。Anticket session 层与 SSO schedule 层均出现 1125「业务系统繁忙」错误，疑似存在共同上游依赖或业务服务故障，但具体根因尚未证实。

---

## 2. 逐项检查

### 2.1 discovery / detail / session 网络调用是否完整
**完整。** `anticket.py`：`fetch_discovery`(POST)、`fetch_detail`(POST)、`fetch_session_dates`(GET)、`fetch_sessions`(GET) 均指向真实 endpoint，`_request` 统一错误/超时处理（anticket.py:264-302）。三者真实可达性：discovery ✓、detail ✓、session_dates ✓（可返回真实日期）、**sessions ✗（1125）**。

### 2.2 appkey 配置方式、获取条件、覆盖场馆
- 配置：`DEFAULT_HEADERS["cmpappkey"]="grandtheatrepc"`（**单一硬编码 appkey**，BASE_URL=www.shgtheatre.com，anticket.py:21-25）。代码中**无多场馆切换机制**。
- 获取条件：**无需额外获取**——单个既有 appkey 即可用（真实 discovery errcode=0000）。
- **覆盖场馆：能覆盖多个城市/场馆**——真实 discovery 返回 44 programs，跨：YOUNG剧场(13)、上海大歌剧院(10)、上海大剧院(7)、苏州狮山大剧院(6·苏州)、上海西岸大剧院(8) 等。
- **⚠️ 修正 S7 判断**：S7 称「多场馆 appkey 配置复杂」。真实证据表明**单个现成 appkey 即聚合多场馆**（共享后端），该「appkey 需配置」的阻塞**不成立**。真正新增成本是：① `stadiumCityName` 混入苏州（需按目标城市过滤）② 标题带 `[场馆]` 前缀（需清洗）③ discovery 未拣 CLASSICAL（需分类门）。

### 2.3 discovery 能否发现近期古典
**本次真实 discovery 成功返回近期演出，发现 6 条古典候选；长期稳定性尚未验证。** 单次调用返回 44 programs、其中在窗 [11-23,12-23] 22 条；6 条古典候选（扬·沃格勒大提琴独奏 12-04、一个人的古典-安娜钢琴 12-06、维也纳-柏林爱乐合奏团 12-12 等）。discovery 标题在 `cnName`（adapter 的 `discover` 经 `programName→name→cnName→fullCnName` 能正确读）。**噪音**：多数为音乐剧/话剧/喜剧/芭蕾/京剧/越剧/脱口秀 + 苏州。适配器 `discover` **未读取 `category`/`showMode`**（真实行含 `category='音乐会CONCERT'`）——需在 harness 层按 category/城市过滤（不改 adapter 也可）。

### 2.4 detail/session 能否补齐 date/time/program/performers/price/ticket
**detail 部分补齐，session 当前无法补齐（1125），故当前无法产出 VERIFIED 事件。**

真实 detail（扬·沃格勒）：
- 有：标题、venue、`program`（文字含「JAN VOGLER CELLO RECITAL…时间：2026年12月4日（周五）19:30」，在目前已评估的上海数据源中，Anticket 的真实 detail 提供了较有差异化价值的 program 文字数据）、min/max price（discovery 行 280–880）。
- 无：`performers` 结构化字段为空（`performer/performers/artist` 均空）。
- 票态/场次：依赖 **session 层**，而 `listScheduleByDate` 返回 **1125** → `sessions_to_events` 得空 session → **产出 0 事件**。

**实时结论**：`scheduleDateList` 对部分节目返回真实日期（如 22699→['2026-12-06']），但本次所有已探测节目，其 `listScheduleByDate` 请求均返回 1125，即使传该真实日期仍 1125（非传错日期）。因此 **anticket 当前无法构建任何带具体场次的事件 → VERIFIED = 0、可推荐 0**。Anticket session 层与 SSO schedule 层均出现 1125「业务系统繁忙」错误，疑似存在共同上游依赖或业务服务故障，但具体根因尚未证实。

### 2.5 真实证据充分性
从「fixture+离线测试」看，adapter 解析完整、日期/时间/价格映射正确（17 单测全绿）。从「真实网络」看，discovery/detail 路径已证通；**session 路径被 1125 阻塞（决定性）**。真实证据**足以下 DEFER 结论**。

### 2.6 缺正式运行入口的具体原因 + 最小接入改动
- 原因：历史上只有 `anticket_smoke.py`（冒烟，非正式三态链）；S7 以「appkey 配置复杂」为由未给 run harness。**真实证据表明 appkey 不阻塞**，但 session 1125 才是真正硬阻碍（即便有 harness 也产出 0）。
- 最小接入改动（在 1125 恢复后）：新增 `run_anticket.py`（镜像 `run_szbo.py` 三态收尾），含：`fetch_discovery → discover → 逐节目 fetch_detail + session_dates/listScheduleByDate → parse_program_metadata → sessions_to_events → audit_log + sqlite_store.rebuild`；harness 层加「城市/分类过滤 + `[场馆]` 标题清洗 + city 归一（`上海市→上海`）」。不改 `sources/anticket.py` 即可实现（adapter 已是纯函数+fetch 接缝）。

---

## 3. 主要阻塞

| 阻塞 | 性质 | 影响 |
|---|---|---|
| **`listScheduleByDate`：本次所有已探测节目，其该请求均返回 1125「业务系统繁忙」** | Anticket session 层与 SSO schedule 层均出现 1125，疑似存在共同上游依赖或业务服务故障，具体根因尚未证实 | **当前无法构建任何事件 → VERIFIED/可推荐 = 0**（决定性） |
| `scheduleDateList` 部分空/需 showMode 判断 | 源端/适配层 | 需逐节目判断，非硬阻断 |
| 城市混杂苏州 + 标题`[场馆]`前缀 + 无 category 读取 | adapter/harness | 需过滤/清洗，非硬阻断 |
| performers 结构化字段为空 | 源端 | program 可取、performers 缺失较可能（源限制） |
| 无 run harness（仅 smoke） | 工程缺口 | 1125 恢复前无意义；恢复后为最小改动 |

---

## 4. 结论

**DEFER（当前可行性不足）。**

- **决定性原因**：Anticket 的 session 层（`listScheduleByDate`）本次对所有已探测节目均返回 **1125「业务系统繁忙」**。Anticket 事件构建完全依赖 session（具体时刻+票态），session 空 → `sessions_to_events` 产出 **0 事件 / 0 可推荐**。因此**当前即使写好 run harness，实际推荐价值也为 0**。Anticket session 层与 SSO schedule 层均出现 1125「业务系统繁忙」错误，疑似存在共同上游依赖或业务服务故障，但具体根因尚未证实——不应现在就投入实现。
- **值得保留的资产**：adapter 扎实、**discovery/detail 真实路径已证通**、在目前已评估的上海数据源中，Anticket 的真实 detail 提供了较有差异化价值的 program 文字数据、单一 appkey 即聚合多场馆（实证纠偏 S7 的 appkey 担忧）。这些使其在 1125 恢复后是**上海最值得的下一源**（胜过 SHOAC）。
- **触发条件（何时从 DEFER → READY）**：当 `listScheduleByDate` 能针对真实日期返回有效 session，并经真实数据确认至少可构建一条 `VERIFIED+CLASSICAL` 事件时，才进入最小实现（新增 `run_anticket.py` + 城市/分类过滤 + 标题清洗，不改 adapter）。Anticket session 层与 SSO schedule 层均出现 1125「业务系统繁忙」错误，疑似存在共同上游依赖或业务服务故障，但具体根因尚未证实——建议一并观察两者是否恢复。

## 5. 最小下一步（仅建议，不实施）
1. **与 SSO 一起跟踪** `listScheduleByDate` / `listSchedule` 的 1125 是否恢复（服务器端条件，非代码可解；不重试、不绕过）。
2. 恢复后第一步：跑一次 `fetch_sessions` 真实返回真实 session，确认可构建 ≥1 条 `VERIFIED+CLASSICAL` 事件。
3. 再新增 `run_anticket.py` 最小 harness（三态收尾 + 城市/分类过滤 + 标题清洗）并隔离真实运行验证。
4. 在此之前，正式接入按 DEFER 处理，不写 harness、不发布、不改 current pointer。

**边界声明**：本预检只读完成，已停止，等待审查；未发起主链接入、未发布、未改任何文件。
