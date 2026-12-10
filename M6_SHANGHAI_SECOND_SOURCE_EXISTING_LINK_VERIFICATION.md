# M6 — 上海第二来源：既有链路能力核对报告

- 日期：2026-11-24
- 性质：**纯只读核对**。未发起任何网络请求；未重跑爬虫/测试；未修改代码/测试/配置/数据/报告/Adapter；未发布、未改 current pointer；未新增数据源/未设计新模块；未使用 SHA-256/hash/文件指纹；未重复已有验证。
- 范围：仅核对已落盘的报告、代码、测试、fixture 与真实运行产物（读 SQLite/NDJSON）。
- **结论速览：上海链路尚无现成可用的「第二来源级」场次链路替代 SSO/Anticket 缺失；存在两个**已实证**的既有能力（SMH id-walk 实时、LeYou `--detail` Discovery 桥接），都是**部分验证**，且都不能恢复 SSO Schedule 1125 门禁。**

---

## 1. 上海音乐厅（SMH）id-walk

### 1.1 已验证能力（当前持续可用 = 已实证）

- **代码入口**：`chordin_event_crawler/chordin_event_crawler/sources/shanghai_music_hall.py`；遍历函数 `id_walk()`（L368-429），默认 `fetch=fetch_detail`（L395，真实 HTTP GET `https://www.shanghaiconcerthall.com.cn/api/project/{id}/detail`）。Harness：`scripts/run_shanghai_music_hall.py`。
- **持续可用证据（非历史单次）**：2026-11-22 真实运行 `BJ_SH_S8_B_SMH_REAL_RUN_REPORT.md`，`.smh_real_run_20261122/`。实测 `offline=False`、exit 0、replay complete / corrupted=0、SQLite integrity ok；产出 **12 条真实事件**，其中 4 条 VERIFIED+CLASSICAL+ON_SALE 可推荐、窗内 2 条 INCLUDED。
- **实测字段（本核对直接读该 SQLite，n=12）**：event_name / event_date / start_time / venue（上海音乐厅）/ venue_hall（大厅/音乐立方-B2）/ ticket_price / ticket_status **均 12/12 完整**。
- **能获得的近期信息**：名称、日期、时间、场馆、厅、票价、售票状态 —— 均实时可提取，**PASS**。

### 1.2 关于「ID 689、2026-10-03 场次」的记录定性

- 该记录位于 **fixture** `fixtures/music_hall/detail_689.json`（文件日期 2026-09-16，离线快照），测试 `tests/test_shanghai_music_hall_adapter.py` 的多处断言（L47-282）以它构造 2026-10-03 19:30「国庆演出」解析验证。
- **性质**：是**历史/离线解析验证**（验证日期转换、venue 归一、event_id、source_url、多场次、id_walk 起始逻辑），**不是**「ID 689 当前仍可用」的线上证据，更不是当前持续可用性的证明。
- **不能**据此推断「ID 689 当前 2026 年仍在售或当前可访问」。adapter 文档（L373-374）与 11-22 真实运行表明当前活跃尾部约为 **669, 682, 683, 686-694**；ID 689 属该活跃区间之一，但「该 id 当前是否仍解析成功、导出何场次」需以实时运行确证，**本次不做任何当前在线推断（未请求）**。

### 1.3 尚未验证部分

1. **覆盖完整性未证实**：11-22 运行 `--start 660` 起，未遍历全目录（S8-B §8.1、S8-A §7），id<660 的事件未访问；`DISCOVERY=UNKNOWN`（id_walk 停止原因无独立信号）。
2. **逐 id 访问范围/停止点未持久化**（S8-B §8.2）。
3. **当前（今日）线上可用性**：11-22 的一次成功不能代表 11-24 仍在线/在售；如需「当前」需新运行（本任务边界内不做）。
4. **program / performers 缺失**：SMH program 来自 detail 散文、无结构化 performers（S8-B §4）——补不了 SSO 那类元数据。

**SMH 判定：PASS（当前能力已实证）— 但仅作为「上海现有第一来源」的自我持续能力，不构成 SSO/Anticket 的替代链路。**

---

## 2. 乐游上海 SSR Detail Bridge

### 2.1 已验证能力

- **代码入口**：`sources/leyou_shanghai.py` + `scripts/run_leyou_shanghai.py --detail`（opt-in detail bridge）；`M6_LEYOU_DETAIL_BRIDGE_REAL_RUN_REPORT.md` 为真实运行记录。
- **真实产出（2026-11-23 `--detail` 运行，`.m6_leyou_detail_run_20261123_134922/`，n=344）**：
  - DISCOVERY=COMPLETE；DETAIL=DEGRADED（calls=362 success=359 no_supplement=3 failures=0，命中率 99.2%）。
  - start_time **0 → 24**；ticket_price **0 → 341**；VERIFIED **0 → 9**；is_recommendable **0 → 9**；窗内 INCLUDED **0 → 4**。
  - replay complete / corrupted=0；SQLite integrity ok。
- **覆盖场馆（直接读该 SQLite）**：上海东方艺术中心 126、**捷豹上海交响音乐厅 70、上海交响乐团 15、上海大剧院 1**、贺绿汀 42、上音歌剧院 20、上海文化广场 17、上海保利大剧院 7 等——**已覆盖 SSO 场馆与 Anticket 的上海大剧院**。

### 2.2 关键边界（不能把详情页能力等同场次发现能力）

1. **这是城市级 Discovery（Meet-in-Shanghai），非场馆场次级**。它按「演出」发现，不是按场馆在场次（session）维度管理，`make_event_id` 以 city+date+time+venue+name 区分。
2. **无法替代 SSO Schedule 1125**：对 SSO 场馆，实测（直接读 SQLite）**捷豹上海交响音乐厅 70 条 with_time=0**、上海大剧院 1 条 with_time=0——发现层不提供具体时刻 → 这些行多为 NEEDS_CHECK；仅「上海交响乐团」15 条有 7 条带时刻。即它在 SSO 主场馆上**不给出场次时刻**，不能恢复 SSO 缺失的 schedule 信息。
3. **program / performers 源端硬缺失**：Discovery 与 Detail 均无（`M6_LEYOU_TROUBLESHOOT` §1.2-1.3；recommendable 事件 program=0、performers=0）。
4. **日期稀疏**：纯 Discovery 85.6% 无 `dateTimer`；`--detail` 只能救「dated+可对时+标题 CLASSICAL」子集。ticket_status 恒 UNKNOWN（不虚标可售）。

**LeYou 判定：PASS（`--detail` 真实产出已验证）— 但是 Discovery 层桥接，非场馆场次链路；**不**替代 SSO/Anticket 的场次接口。**

---

## 3. 与 SSO / Anticket 的重叠与互补

| 维度 | SMH id-walk | LeYou `--detail` | SSO（1125 阻） | Anticket（1125 阻/session 空） |
|---|---|---|---|---|
| 场馆 | 上海音乐厅（≠SSO/大剧院） | 城市级：**含 SSO 捷豹/上交、上海大剧院** | 上海交响乐团音乐厅（捷豹） | 上海大剧院/大歌剧院 |
| 场次时刻 | ✅ 有 | ⚠️ 仅 dated+detail 子集；SSO 主场馆 0 时刻 | ✅（Disco 有 startTime）但 schedule 1125 | ⚠️ 大剧院 1 条窗内古典有 session 但 1125 |
| program/performers | 缺 | **缺（源端无）** | ✅ 最全（programInfo+castList） | 🔸 部分（parse_program_metadata） |
| 可推荐现状 | ✅ 2 INCLUDED（真实） | ✅ 4 INCLUDED（真实） | 0（全 NEEDS_CHECK） | 0（被 1125/session 阻） |
| 与 SMH 同场重叠 | — | 无同场（场馆不同） | 无（捷豹≠SMH） | 无 |

- **互补关系**：SMH / LeYou / SSO / Anticket 场馆实体各不相同，`make_event_id` 按 city+date+time+venue+name 区分，无同场碰撞（`M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT` §4）。
- **重叠**：LeYou Discovery 与 SSO 在「捷豹上海交响音乐厅 / 上海交响乐团」场馆、与 Anticket 在「上海大剧院」场馆存在**发现层重叠**（同一演出两处都能看见名称），但 LeYou 在该场馆**无时刻、无节目**，故只是「事件名级」重叠，**不构成场次级重复数据源**，也不能以此补 SSO schedule。

---

## 4. 当前是否已存在可用的替代场次链路？

**明确回答：否。** 结论分级：

- **SMH id-walk**：实时、完整字段、已产出 2 窗内 INCLUDED —— **是上海现有「第一来源」的持续可用能力**（PASS），但它是 SMH 自身场馆，**不是** SSO/Anticket 缺失场次的替代。
- **LeYou `--detail`**：Discovery 层桥接，覆盖 SSO/上海大剧院场馆，但**无场次时刻（SSO 主场馆 0 时刻）、无节目**，**无法替代** SSO Schedule 1125（未验证该替代：**未验证**）。
- **SSO / Anticket**：均被共享 `/thvendor/ticket/` 后端 1125 门禁锁死（`M6_SSO_REAL_RUN_REPORT`：77 条全 NEEDS_CHECK；`M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT`：共享门禁）→ **未验证（服务器端阻塞，非代码）**。
- **结论**：现有链路（SMH + LeYou Discovery）**不能**补上 SSO/Anticket 场次接口缺失带来的缺口；**没有现成可用的第二来源级替代链路**。此结论与 `M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT` §5 一致（上海仍只有 SMH 一个有效来源）。

---

## 5. 是否还有必要验证 SSO 官网公开演出页 / 上海大剧院官网日历？

- **SSO 官网公开演出页**：`M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT` 与 `M6_SSO_REAL_RUN_REPORT` 已确认 SSO 的 Discovery（`fetch_discovery`）/Detail/Price 接口正常（errcode 0000），阻塞唯一在 `listSchedule.xhtml` 的 **1125**。SSO 的公开演出页与可推荐产出之间的缺口正是该 Schedule 门禁。→ **已覆盖；无需重复验证**，除非外围验证 1125 是否解除（下一步建议见 §6）。
- **上海大剧院官网日历**：已存在 `sources/anticket.py`，走共享 `shgtheatre.com/thvendor/ticket`（appkey grandtheatrepc）。大剧院窗内 1 条古典（2026-12-06 独奏）有 session_date 但取 session 返回 **1125**；大歌剧院 `session_date=[]`（未开票）。→ **已覆盖；「官网日历」在数据角度即该共享后端，已含于 Anticket 预检；无需单独再验**（除非门禁解除后再验是否产出）。

**判定：两者均已被既有预检覆盖（PASS 于「已验证覆盖」），无新增独立验证必要；真正的挂起项是共享 1125 门禁是否解除，而非来源本身。**

---

## 6. 最小下一步建议（只读结论，非实施计划）

1. **首要是监视共享 thv 后端 1125**（`M6_SHANGHAI_SECOND_SOURCE_PREFLIGHT` §6.1）：'SSO `listSchedule` 与 Anticket `listScheduleByDate` 同源门禁，低频只读探测；一旦恢复，SSO 是「最小改动、最大古典量、补 program/performers 最全」的第一接入对象，之后接 Anticket 补场馆宽度。
2. **不新增重复开发**：在门禁恢复前，**不为「凑第二来源」给 LeYou/SMH 扩容或放宽 VERIFIED/CLASSICAL**；这两条既有链路的真实产出上限已知（LeYou=发现层无节目、SMH=单场馆）。
3. **若要在最近一次真实验证（11-22/11-23）之后确证「当前持续可用」**，唯一方式是按既有 harness 重建一次隔离真实运行 — 但本任务边界明确禁止重跑，故把「当前（今日）在线可用」严格标为**未验证**，不做推断。

---

## 7. 逐项判定汇总

| 核对项 | 判定 |
|---|---|
| SMH id-walk 能力（名称/日期/时间/场馆/厅/票价/售票） | **PASS（11-22 真实运行 + 本核对直读 SQLite 完整 12/12）** — 但为第一来源自我能力，非第二来源 |
| ID 689 / 2026-10-03 记录 | **已定位**＝离线 fixture（detail_689.json, 2026-09-16）解析验证；**未验证其当前在线可用性**（不做推断） |
| LeYou `--detail` 真实产出 | **PASS（0→9 VERIFIED、0→4 窗内 INCLUDED）** — Discovery 层桥接，非场次级 |
| LeYou 是否替代 SSO/Anticket 场次缺失 | **未验证为可替代**（SSO 主场馆 0 时刻、无节目；无法补 1125） |
| 是否有现成可用第二来源替代链路 | **否**（未验证存在） |
| SSO 官网公开页 / 上海大剧院官网日历 是否需再验 | **无需**（已含于既有预检；挂起=共享 1125 门禁，非来源本身） |

本任务为纯只读核对，未做任何修改/采集/发布/重跑。已完成并停止，等待独立审查。
