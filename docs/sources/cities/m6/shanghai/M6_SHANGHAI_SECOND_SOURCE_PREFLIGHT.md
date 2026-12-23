# M6 — 上海第二来源候选发现与只读预检

- 日期：2026-11-24
- 性质：**只读预检**。未改代码/数据/配置/Adapter；未写入 NDJSON/SQLite/交付目录；未重新发布；未反复请求已知故障接口（每个故障接口仅单次低频探测）；未放宽 VERIFIED/CLASSICAL 标准；未扩展为 M7 计划。

---

## 0. 背景与结论提要

上海当前核心短板（与 M6 复评一致）：仅 上海音乐厅(SMH) 一个有效来源、2 条 INCLUDED、performers 全缺；乐游上海 0 可推荐；SSO 因 Schedule 1125 暂缓。

本预检对候选官方来源逐一做了只读连通与数据验证。**决定性发现**：

> **上海最有价值的官方演出来源几乎全部走同一个共享票务后端——大剧院 `/thvendor/ticket/`**（SSO 走 `shsymphony.cn/thvendor/ticket/listSchedule.xhtml`，上海大剧院/大歌剧院走 `shgtheatre.com/thvendor/ticket/...`）。当前该后端对所有「具体场次/票价」类接口**持续返回 1125「业务系统繁忙」**。这是一个**共享门禁**，不是某个来源独立故障 → 它同时锁死 SSO 与 Anticket（大剧院/大歌剧院）的可推荐接入。

因此：**数据最丰富、最值得优先接入的是 SSO；但其接入的充分条件是外部共享后端 1125 门禁解除，而非任何代码改动。**

---

## 1. 候选来源及预检结果

| # | 候选 | 官方源/接入路径 | 日历可访问 | 未来30天古典 | 名称/日期/时间/场馆 | 官方source_url | 曲目/演奏者 | 稳定接口 | 与SMH重叠 | 分类误入风险 | 分级 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **SSO 上海交响乐团** | shsymphony.cn（thv, appkey shsymphonyPC） | ✅ Discovery 0000 | **19 条窗内（约11纯古典）** | ✅ 有（含 startTime） | ⚠️ 源端置空 | ✅ Detail：programInfo+castList（曲目/演奏者全） | ❌ Schedule **1125 未恢复** →全部NEEDS_CHECK | 无（捷豹≠SMH） | 中（含HD放映4/教育3/爵士1，可被classify过滤） | **READY_WITH_CONCERNS**（数据富但被1125全阻） |
| 2 | **上海大剧院**（经 Anticket 共享后端） | shgtheatre.com/thvendor（appkey grandtheatrepc） | ✅ Discovery 0000 | ~1 条古典窗内（安娜·盖纽申涅钢琴独奏 12-06） | ✅ 有 session_date=2026-12-06 | 🔸 有 | 🔸 Detail 有（performers 常 None） | ❌ 具体 session **1125** | 无（上海大剧院≠SMH） | 高（Discovery含音乐剧/话剧/舞剧大量非古典） | **READY_WITH_CONCERNS**（数据在但session被1125阻） |
| 3 | **上海大歌剧院**（经 Anticket） | shgtheatre.com/thvendor | ✅ Discovery 0000 | 10 条窗内，`2条高价值古典`（扬·沃格勒大提琴 12-04、维也纳-柏林爱乐音乐家合奏团 12-12） | ❌ **session_date=[]（未开票/无场次）** | 🔸 有 | 🔸 Detail 有 | ❌ 无 session 可建事件 | 无（大歌剧院≠SMH） | 高（含京剧/芭蕾/越剧/舞剧大量非古典） | **READY_WITH_CONCERNS → 实际 DEFER**（无 session 无法建事件） |
| 4 | **东方艺术中心 SHOAC** | shoac.com.cn/platform-backend（已有adapter） | ✅（已有adapter） | 有 | ✅ | ✅ | ❌ **音乐元数据不暴露→恒 NEEDS_CHECK** | ✅ | 无 | — | **DEFER**（要出可推荐需改classifier，越界） |
| 5 | **上海爱乐 SPO** | 无独立站点（shphilharmonic 502、spo.org.cn 劫持） | ❌ | — | — | — | — | — | — | — | **REJECT/DEFER**（无独立来源；仅在其客座演出场馆(如捷豹)可经该场馆捕获，但会与SSO重复） |
| 6 | **上海歌剧院** | shanghaiopera.com 返回 **406**（SEO劫持/停放占位） | ❌ | — | — | — | — | — | — | — | **DEFER/REJECT**（无官方公开日历；其制作以场馆主办方形式出现，如大歌剧院《义勇军进行曲》） |
| 7 | **上海文化广场** | shcstheatre.com | ⚠️ 部分 | 音乐剧主导 | ✅ | — | — | — | 无 | 高（音乐剧/舞剧主导，非古典定位） | **DEFER**（与古典定位不符） |
| 8 | **上音歌剧院/贺绿汀** | 入口/工具不明确 | ❌ | — | — | — | — | — | — | — | **DEFER**（需新harness，本轮不做） |

### 分级依据（非仅因网站存在）
- **SSO READY_WITH_CONCERNS**：Discovery/Detail/Price 全部 0000 可用，窗内 19 条、其中约 11 条纯古典（施泰尔独奏、安德谢夫斯基、扬·利谢茨基、上交室内乐、陈必先、华人贝多芬全集、拉赫玛尼诺夫、小步舞曲两百年、余隆/上交圣-桑等），Detail 的 `programInfo`+`castList` 提供**完整曲目与演奏者**——字段最全、量最大。**唯一 Concern = Schedule `listSchedule` 仍返回 1125**，使 `sso.py:298` 将所有事件降为 NEEDS_CHECK → 当前 0 可推荐。这是**外部后端门禁**，非adapter缺陷。
- **上海大剧院 (Anticket) READY_WITH_CONCERNS**：窗内仅 1 条古典独奏（12-06 安娜·盖纽申涅），且该条有具体 session_date 但取 session 时返回 1125；Discovery 中大量音乐剧/话剧/舞剧需分类过滤。价值偏低、同样被 1125 阻。
- **上海大歌剧院**：名义上 10 条窗内含 2 条高价值古典，但 `session_date=[]`（未开票），**无 concrete session 无法 `sessions_to_events` 建事件** → 实际无产出（DEFER）。
- **SHOAC/SPO/歌剧院/文化广场/上音**：前两者各自因「音乐元数据不暴露→恒 NEEDS_CHECK」或「无独立站点」而无法在本边界内产出可推荐古典；后三者与古典推荐定位不符或入口不足，均 DEFER/REJECT。

---

## 2. 最值得优先接入的一个来源

**SSO（上海交响乐团）**。

理由：
1. **古典数据最丰富**：窗内约 11 条纯古典，是上海候选里量最大、最符合 Chordins 定位的（协奏曲/独奏/室内乐/乐季音乐节）。
2. **字段最全**：Detail 直接给全曲目（programInfo）与演奏者（castList），可一举补齐上海当前「performers 全缺」的短板。
3. **接入路径已就绪**：`sources/sso.py` 已存在，`scripts/run_sso_offline.py --real` 已完成隔离真实运行验证（上一轮 77 条落盘、0 网络失败）；当前唯一阻断是外部 Schedule 1125，非代码。
4. **可一次性改善上海覆盖**：若门禁解除，SSO 窗内可推荐量将显著大于现有 SMH 2 条，量级上足以支撑产品验证。

> 注：SSO 与 Anticket（上海大剧院/大歌剧院）是**同一个共享 thv 后端的门禁问题**。优先 SSO 并不排他——门禁一旦解除，两者可先后接入（SSO 先，因其古典量与字段最完整；Anticket 次，补大剧院/大歌剧院场馆宽度）。

---

## 3. 预计能补充哪些核心字段（SSO 为例）

| 字段 | 现状（SMH） | SSO 可补（实测） |
|---|---|---|
| event_name | 有 | 有（含剧目标题） |
| event_date / start_time | 有 | 有（Discovery `startTime` + Detail） |
| venue / venue_hall | 有 | 有（上海交响乐团音乐厅 + 主厅/演艺厅） |
| **performers / conductor / soloists** | **缺** | ✅ castList 提供（独奏/指挥/重奏者） |
| **program (曲目)** | 缺 | ✅ programInfo 提供（完整曲目清单） |
| ticket_price | 有 | Price 接口可用（¥区间） |
| ticket_status | — | ⚠️ 依赖 Schedule；当前 1125→UNKNOWN/NEEDS_CHECK |
| source_url | 有 | ⚠️ 源端置空（与多数官方源一致，非伪造） |

（大剧院/大歌剧院经 Anticket 也可补 venue+hall+部分 performers，但 program/performers 常 None，量小。）

---

## 4. 与现有来源的重叠情况

- **场馆零重叠**：上海音乐厅（凯迪拉克）≠ 上海交响乐团音乐厅（捷豹）≠ 上海大剧院 ≠ 上海大歌剧院 ≠ 东方艺术中心——均为独立场馆，`make_event_id` 按 city+date+time+venue+name 区分，候选与 SMH 之间**无同场馆同场次碰撞**。
- **跨源同演出风险低**：候选多为各馆自主制作/主办（SSO 乐季、大剧院/大歌剧院自制剧目、SMH 自主），同一巡演同时出现在两家的情况少；即便出现，靠 `is_probable_duplicate`（venue+date+time+title≥0.8）可处理。
- **已知需要留意**：SSO 会收录客座乐团（如 SPO 在捷豹的演出），与 SPO 自身无独立源不构成重复；乐游上海(Discovery-only)与 SSO 在捷豹场次可能有轻微标题差异重复（既往 recon 已记录，属去重展示层，非本预检接入范围）。

---

## 5. 是否具备最小接入条件

**接口层面**：SSO 的 Discovery/Detail/Price 已具备最小接入条件（字段够、可解析、稳定）；Anticket 的 Discovery/Detail 亦具备。
**可推荐产出层面**：均**未具备**——因为共享 `/thvendor/ticket/` 后端当前对「具体场次」类接口返回 **1125**，导致：
- SSO：`sso.py:298` 全部降 NEEDS_CHECK → 0 VERIFIED；
- 上海大剧院：concrete session 1125 → 无法建事件（该条窗内古典无法产出）；
- 上海大歌剧院：session_date=[] → 无事件。

结论：**「具备最小接入条件」的前提是共享后端 1125 门禁解除。当前门禁未除，任一候选都不能立即产出推荐数据。** 这是外部服务器端状态，不是本项目可改的代码/数据问题。

---

## 6. 下一步建议（只读结论，非实施计划）

1. **（首要）对共享 thv 后端 1125 施加低频只读监视**：SSO `listSchedule` 与 Anticket `listScheduleByDate` 同源门禁。建议用低频（如每日一次）探测，**一旦 1125 解除，SSO 即为最小改动、最大古典量的第一接入对象**（adapter 已就绪、real 模式已验证），其次接 Anticket 补大剧院/大歌剧院宽度。
2. **不接入**：SHOAC（恒 NEEDS_CHECK，需改 classifier 越界）、上海爱乐（无独立源）、上海歌剧院（无官方日历，406 停放）、上海文化广场（非古典定位）、上音/贺绿汀（需新 harness）——均不在本边界内有增量可推荐产出。
3. **乐游上海**：保持 DISCOVERY-only 定位，不承诺可推荐；不以其补量。
4. 在门禁监视窗口内，若无解除迹象，如实维持「上海第二来源暂不可接入」结论；**不得为凑第二来源放宽 VERIFIED/CLASSICAL 标准**。

---

## 附：本次只读探测的请求量（克制）

- SSO：Discovery 3 次（含 19 条窗内枚举）、Detail 1、Schedule 1 → 页 1125（确认未恢复）。
- Anticket：Discovery 2 次（枚举 45 节目/各场馆）、大歌剧院 session_dates 1（=[]）、大剧院 session_dates 1（=2026-12-06）+ sessions 1（1125）。
- 歌剧院域：DNS + HTTP HEAD 3 次（406 停放）。
- 未对已知故障接口反复重试；每源仅单次低频确认状态。

只读预检完成，未改任何文件/未发布。已完成并停止，等待审查。
