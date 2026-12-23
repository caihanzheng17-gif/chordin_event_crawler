# M3_S0_SZSO_RUNTIME_E2E_PREPARATION

**文档类型：** M3 S0 — SZSO 单源离线 Runtime E2E 只读准备报告
**日期：** 2026-11-13
**工程根目录（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根目录（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**依赖前置：** M2 设计已正式冻结（`M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`）；本报告以 M2 冻结设计与 M1 调查报告为边界，只读调研并形成 M3 任务书。

> **本阶段只调查、设计和形成任务书，未实施任何代码修改。** 以下「代码事实」「测试证据」为磁盘只读所得；「M3 设计建议」为设计；「尚未验证的假设」明确标注，**不得把设计建议写成已实现能力**。

---

## 0. 结论摘要（TL;DR）

- SZSO adapter 的现有接口 `crawl(fetch_list=, fetch_detail=, today=, max_pages=)` 是一条**完整可离线的采集链路**：discover（列表）→ 逐条 detail 抓取 → `build_events_from_detail`。**它天然可被一个极薄 Source Adapter 包装进 M2 设计的 `run_source` 流程约定**，无需重写 adapter、无需把 `run_szyyt.py` 改成通用框架。
- **里程碑缺口**：当前没有 SZSO 的**离线 Runtime E2E**（start→append→finish→rebuild 全链）；现有 51+14 个 SZSO 测试均为 adapter 层 / 程序清洗 / 跨源 dedup，未覆盖 audit_log 三状态与 SQLite 投影。
- **关键已证代码事实（对齐 M2）**：`discover` 三类终止（cap_reached / page_error_break / empty_page_end）均被内部吞掉，`crawl` **无逐条事件隔离**——任一 detail 或 build 失败即整体抛异常。据此，M3 的发现完整性映射与事件构建失败语义须遵循 M2 R2-2/R2-1。
- **建议 M3 实施采用单一新增脚本** `scripts/run_szso.py`（复用 `run_szyyt.py` 的 offline-first 骨架形态，但**独立实现**、不改 `run_szyyt.py`），包装 SZSO 为最小 Source Adapter。

---

## 1. 当前 SZSO adapter 的实际接口与调用链（代码事实）

来源：`chordin_event_crawler/sources/szso.py`（只读，874 行）。

### 1.1 模块常量（`szso.py`）
| 常量 | 值 | 证据 |
|---|---|---|
| `SOURCE_NAME` | `"szso"` | `szso.py:72` |
| `MAX_DISCOVERY_PAGES` | `10` | `szso.py:87` |
| `DISCOVERY_STATUS` | `"PARTIAL"` | `szso.py:79` |
| `CANONICAL_VENUE` / `CITY` / `ENSEMBLE` | `深圳音乐厅` / `深圳` / `深圳交响乐团` | `szso.py:80-83` |
| 异常 | `SZSOError(RuntimeError)` | `szso.py:97` |
| detail 对象 | `DiscoveredItem(id, title, subtitle, source, source_url, is_metadata)` | `szso.py:101-109` |

### 1.2 调用链（三入口）
```
crawl(fetch_list=None, fetch_detail=None, today=None, max_pages=MAX_DISCOVERY_PAGES) -> List[Event]   # szso.py:839-853
  └ discover(fetch=fetch_list, today, max_pages) -> List[DiscoveredItem]                             # szso.py:802-836
       └ parse_list_page(html) -> List[DiscoveredItem]   # 依 _ROW_LINK_RE 提取行、标记 metadata      # szso.py:776-799
  └ for item in items:
       html = fetch_detail(item.source_url)             # 每行一次 detail 抓取
       events.extend(build_events_from_detail(html, item, today))   # 一页可产多个 Event（多场次）
  └ 返回 List[Event]（仅 >= today 的 confirmed-upcoming 演出）
```
- `build_events_from_detail(html, item, today)`（`szso.py:760-762`）委托 `build_event_from_concert(parse_detail(...), today)`；经共享 `models.event.Event`、`pipeline.build_event`、`normalize/classify/validate/dedup`、`apply_lifecycle` 全链路（`szso.py:65-70`）。
- **多场次**：单 detail 页可含多个 timed session（如 Rakhlin「拉赫林的疯狂一日」11:00/16:00/20:30），产出多个 Event（测试 `test_rakhlin_splits_into_three_events` 已证）。
- **venue 在 adapter 层 pin**；program 保留（非 None）；ticket_status 默认 `UNKNOWN`、不造假 buy_url（`szso.py:34-56` 模块说明）。

### 1.3 与 M2 设计的对齐
- 现有 `crawl` 的 `fetch_list` / `fetch_detail` 双 fetcher seam **正是** M2 §7.1 对 SZSO 的离线输入注入点（列表页 HTML + 详情页 HTML）。M2 §2.4 `szso_collect` 伪代码与之完全对应。
- 离线注入形态：`fetch_list=f(路径->html)`、`fetch_detail=f(url->html)` 两个 callable。

---

## 2. 已有测试与 fixture 覆盖范围（测试证据）

### 2.1 测试
| 测试文件 | 测试函数数 | 覆盖 |
|---|---|---|
| `tests/test_szso_adapter.py` | 51 | discovery（metadata/partial）、venue pin、cast/soloist、日期解析变体、program 保留、ticket 保守、多场次、跨源 dedup（SZSO↔SZYHT）、负例、canonical venue、日期路由 |
| `tests/test_phase2_s5_szso_program.py` | 14 | 节目单程序清洗（冒号/多 strong/占位/资金句）、classify downstream、个人页回归 |

**覆盖的是**：adapter 层解析、Event 构建、跨源 dedup、节目单清洗。
**未覆盖的是**：`audit_log.start/append_event/finish/abort_close` 三状态收尾、`sqlite_store.rebuild` 投影、离线 Runtime E2E 全链。**没有任何 SZSO Runtime E2E 测试或验收记录**（M1 已明确：仅有 adapter 层测试、smoke 和历史 live discovery 证据）。

### 2.2 fixtures（`fixtures/szso/`，16 个文件）
- 列表页：`list305.html`、`list_p2.html`（第 1、2 页）。
- 详情页（15 个）：`detail_bruckner`、`detail_chive_tango`、`detail_continue_love`、`detail_guangming_shengyin`、`detail_hammerlin_ravel`、`detail_rakhlin`、`detail_shanhai_heming`、`detail_shanhaiwan`、`detail_silu_xinzhang`、`detail_tangxie_donjuan`、`detail_turandot`、`detail_xinshijie_memory`、`detail_xinxing_xiezouqu`、`detail_xixiang_huitang`（均 `.html`）。

**可用性**：2 列表页 + 15 详情页，足以构造「翻 1-2 页有内容、第 3 页空页停止」的离线场景，以及「触及页上限」「中途页错」「detail 失败」等三态/异常场景。

### 2.3 smoke
`scripts/szso_smoke.py`（live，历史证据，非默认 pytest；本阶段不运行）。

---

## 3. 尚未验证的 Runtime 行为（清单）

以下均为**当前无 SZSO 侧证据**、需 M3 实施阶段通过离线 E2E 验证的行为：
1. `audit_log.start(source="szso", ...)` 生成的 `<safe-prefix>-<run_id>.ndjson`（`_safe_prefix("szso")` → `szso-…`）以及 replay 的 `status`/`query_eligible` 行为——需真实跑一次离线链。
2. `finish(outcome, events_emitted, page_errors, ...)` 三状态在 SZSO 场景下的落盘（State A/C/B）。
3. `sqlite_store.rebuild` 对 `szso-*.ndjson` 的三表投影（crawl_runs/observations/events）及 `events_projected` 计数。
4. SZSO 具体 Event 中 fuzzy 的 `venue`/`event_date` 在 SQLite 投影后与 szyyt 的共存（本次为**单一新源切片**，暂无跨源共存验收要求）。
5. 发现完整性的**权威分页契约证据缺失**（`empty_page_end` 无法证明完整）——M3 只标注状态位，不伪造 COMPLETE。

---

## 4. 最小 Source Adapter 接口设计（M3 设计建议）

遵循 M2 设计（§2.3/§2.4/§3.2），**不新增抽象层、不实现 `run_source` 为公共函数**。M3 建议在**单一新增脚本**内完成对一个极薄 adapter 的包装：

```
# scripts/run_szso.py（设计建议；本阶段不实现）
CollectResult  <-- szso_collect(today, offline): 包装 szso.crawl
    source_name : "szso"
    events      : List[Event]           # crawl 返回（仅 >= today）
    discovery   : 见 §5 映射表
    detail      : NOT_APPLICABLE        # szso 无 detail bridge 阶段
    event_build : OK | FAILED（现状无逐条隔离，见 §6）
    page_errors : int
    diagnostics : {"termination_reason": cap_reached|page_error_break|empty_page_end|UNKNOWN, ...}

run 流程约定（start → collect → append → finish → rebuild），对齐 run_szyyt.py 三状态：
    State A: crawl 抛异常 & 无 append -> finish("full_failure", 0, page_errors>=1, ...)
    State B: append_event 失败 -> abort_close()（incomplete, query_eligible=0）
    State C: 正常完成 -> finish(outcome, 实际成功 append 数, page_errors, ...)
```

**关键约束**：不把 `run_szyyt.py` 改造成通用框架；`run_szso.py` 独立实现，仅复用冻结的 `audit_log`/`sqlite_store`/`szso.crawl`。**是否抽取共享 `run_source` 骨架留待第二个来源接入后按真实重复代码决定（M2 R2-4）。**

### 4.1 是否需要改 `szso.py`？
- **不需要为基本 E2E 改 `szso.py`**：`crawl(fetch_list=, fetch_detail=, today=)` 已能离线产出 `List[Event]`。
- **需要一处「来源侧只读诊断」的取舍（M2 NEEDS_DECISION-3）**：要可靠区分 cap_reached / page_error_break / empty_page_end，现有 `discover` 接口**不足**（三类终止均被内部吞掉、返回 `List[DiscoveredItem]` 不带页号/终止原因，`szso.py:802-836` 已证）。**选择**：
  - **路线甲（不改 szso.py，最小）**：让 adapter 以 `page_error_break` 的**近似观测**（如 detail 阶段/次数）与「是否未触达页上限 + 无 page_error」来推断，无法确证 empty_page_end → `discovery` 标 `UNKNOWN`。**立即可用，信息有限**。
  - **路线乙（需负责人批准一处极小只读增强）**：给 `discover` 增加「实际翻页数 + 终止原因」的返回（不改 crawl 语义、不动 Event）。M2 已将其列为 NEEDS_DECISION-3。
  - **本报告建议**：M3 第一阶段走**路线甲**（discovery 可部分为 `UNKNOWN`），把路线乙作为可选后续；去决定是否授权来源侧诊断。

---

## 5. Discovery 状态映射表（设计建议，遵循 M2 R2-2）

| discovery 终止原因 | M3 映射 | 依据 |
|---|---|---|
| `cap_reached`（跑满 `MAX_DISCOVERY_PAGES=10`） | **PARTIAL** | M2 R2-2；szso.py:815 + 模块 `DISCOVERY_STATUS="PARTIAL"` |
| `page_error_break`（列表页 `SZSOError` 被内部吞掉 break） | **PARTIAL** + `page_errors>=1` | M2 R2-2；szso.py:819-820 |
| `empty_page_end`（`if not rows: break`） | **UNKNOWN**（无权威分页契约证据，**不得 COMPLETE**） | M2 R2-2；szso.py:822-823 |
| 无法确证终止原因（路线甲无来源侧诊断） | **UNKNOWN** | M2 R2-2；不伪造页计数 |

> 原则：**正常函数返回 ≠ 完整采集成功**。M3 只写来源级状态位供诊断与 outcome 选择，不把空页/正常返回臆断为 COMPLETE。

---

## 6. Event 输出与三类收尾（设计建议，遵循 M2 R2-1 / §6 映射）

**代码事实**：`crawl` 内 `for item: html=detail_fetch(...); events.extend(build_events_from_detail(...))`（`szso.py:850-852`）**无 per-item try/except** → 任一 detail 抓取或 build 抛异常，整个 `crawl` 抛异常、先前已构建 Event 丢失不返回。

据此，M3 映射（现状，无逐条隔离）：
- **正常有输出**：`crawl` 返回 >0 Event，全部成功 append → `finish` → outcome=`ok_with_output`（§6-1 / §6-6a-6b 非失败路径）。
- **正常无输出/发现不完整**：事件 0（全被 past 过滤）且无失败 → `ok_zero`；发现 PARTIAL（有部分 Event）→ `partial_failure`（借用 outcome 表达部分发现，M2 §4.3 / §6-3/4）。
- **采集失败（crawl 抛异常，无 append）** → State A `full_failure`（追加 0）。
- **Event 构建失败（现状，crawl 整体抛异常）** → collect 无 Event 返回 → **`full_failure`，追加 0**（M2 R2-1 / §6-7a；**不得**当 `partial_failure`、不得暗示有部分保留）。
- **append_event 失败** → 必须 `abort_close()`（State B）→ replay=incomplete → `query_eligible=0`，已写 observation 不投影（M2 §6-8）。
- **rebuild 失败** → 收尾已完成（run_meta 已写）；rebuild 单独报错、不回溯（M2 §6-9）。

**`event_build` 状态位（CollectResult）**：现状只有 `OK` 或 `FAILED`（任一失败→整体抛）；`PARTIAL_FAILURE` 仅在来源侧逐条隔离落地后才可达（M2 R2-1/§5.2-4），M3 第一版**不做逐条隔离**，据实标 `OK`/`FAILED`。

**不得改变现有日志生命周期语义**：`start` 先落 header + fsync；`finish`/`abort_close` 语义与 run_szyyt 完全一致。

---

## 7. NDJSON / SQLite 离线 E2E 流程（设计建议）

最小离线验证链（**单一新脚本 `scripts/run_szso.py`**，对应 M2 §7.2）：

```
scripts/run_szso.py --audit-dir <新空目录> --out <db.sqlite> --offline --fixtures-dir fixtures/szso --today YYYY-MM-DD
        │
        ├─ audit_log.start(source="szso", ...)          # 先落 header+fsync（O_EXCL 新建 szso-<run_id>.ndjson）
        ├─ szso_collect(today, offline)  = 包装 szso.crawl(fetch_list=f(列表HTML), fetch_detail=f(详情HTML), today)
        ├─ append_event(e, observed_at) 逐条写 NDJSON event 行（State C 计数）
        ├─ finish(outcome, events_written, page_errors, ...)  → run_meta；或 abort_close()（State B）
        └─ sqlite_store.rebuild(audit_dir, out_db)       # in-process；crawl_runs/observations/events 三表投影
```
- **权威日志 = NDJSON**（`szso-<run_id>.ndjson` 永不重写）；**SQLite = 可重建投影**（`rebuild` 仅投影 `query_eligible=1` 的 observation）。
- 复用 `run_szyyt.py` 已过证的 in-process rebuild 与 `Path(__file__)` 稳定根解析（`run_szyyt.py:45-50,188-194`）——**照此形态独立实现 run_szso.py，不把 run_szyyt 改造成通用框架**。
- `rebuild_sqlite.py` 亦可作为独立 CLI 对已落 NDJSON 重建（`scripts/rebuild_sqlite.py`），用于人工复核，不替代 in-process rebuild。

---

## 8. 最小测试矩阵及预期结果（设计建议）

测试场景**一律以现有 SZSO 代码行为与 fixtures 为依据**，不虚构接口/异常类型。以下为 M3 实施阶段建议的用例目标：

| # | 场景 | fixture 注入 | 预期 run_meta / 状态位 | 预期 SQLite |
|---|---|---|---|---|
| T1 | 正常有输出 | 2 列表页 + 若干 detail（须 >= today） | `ok_with_output`，events>0；discovery=UNKNOWN（路线甲）或按诊断 | observations=N，query_eligible=1，events 投影 >=1 |
| T2 | 正常无输出（全被 past 过滤） | 详情日期 < today | `ok_zero`；discovery=UNKNOWN | observations=0，query_eligible=1，events 投影 0 |
| T3 | 触及页上限 | 构造 11 页（含第 10 页） | `partial_failure` 或 `ok_*` 视事件；discovery=**PARTIAL**（cap_reached） | query_eligible=1，已发现 Event 保留 |
| T4 | 中途页错 break | 第 N 列表页注入 `SZSOError` | `partial_failure`（有事件）；page_errors>=1；discovery=**PARTIAL** | query_eligible=1 |
| T5 | 空页自然停 | 第 3 页为空 | `ok_*`；discovery=**UNKNOWN**（empty_page_end，非 COMPLETE） | query_eligible=1 |
| T6 | 采集失败（无 append） | crawl 抛异常（如首页 list 缺失 KeyError） | **State A** `full_failure`，追加 0 | query_eligible=1（0 event rows） |
| T7 | Event 构建/详情失败（现状无隔离） | 某 detail 抓取抛异常 | crawl 整体抛 → **`full_failure`，追加 0**（R2-1） | query_eligible=1（0 event rows） |
| T8 | append_event 失败 | 磁盘写失败注入 | **`abort_close`** → replay=incomplete | query_eligible=**0**，已写 observation 不投影 |
| T9 | rebuild 失败 | 输出路径不可写 | 收尾已 finish；rebuild 单独报错 | 目标 DB 不动 |
| T10 | replay/NDJSON 完整性 | 任意成功 run 后 replay | run_id 可复现、无 corrupt | 与 T1 计数一致 |

> 说明：T3/T4/T5 的 discovery 状态位在路线甲（无来源侧诊断）下，除 cap_reached 可确证外，page_error_break/empty_page_end **若无法与其它情形区分则标 UNKNOWN**；表格按「诊断可用」给出目标值，并注明拓扑。T6 的「空首页」用不存在的详情 URL → fetcher 抛 `KeyError`/`SZSOError`，与 `_load_offline` 行为一致。

---

## 9. 文件修改白名单（仅供后续 M3 实施阶段审批）

本阶段**未修改**任何文件。M3 实施阶段**预计仅**新增/涉及以下（需负责人再行授权批准，不在本报告效力内自动实施）：
1. **新增** `scripts/run_szso.py` — 单一离线 E2E 脚本（包装 SZSO adapter，走 run_source 流程约定）。
2. **（可选，待批）** `chordin_event_crawler/sources/szso.py` — 仅当批准 M2 NEEDS_DECISION-3 路线乙（最小只读诊断：discover 额外返回「实际翻页数 + 终止原因」）；**不改 crawl 语义、不动 Event**。
3. **新增** SZSO Runtime E2E 测试文件（建议 `tests/test_m3_szso_runtime_e2e.py`）与对应离线断言。
4. **（建议不动）** `scripts/run_szyyt.py`、`audit_log.py`、`sqlite_store.py`、`rebuild_sqlite.py`、`szyyt`、`leyou`、`gso` 等：**不改**。

**明确禁止（延续 M2/B4）**：不修改 Frozen Core、Event schema、既有冻结记录；不接入 leyou/GSO/其他来源；不引入 plugin registry/scheduler/config center/通用 crawler framework；不执行真实网络采集；不创建/覆盖 Runtime NDJSON/SQLite。

---

## 10. 实施前仍需负责人决定的问题

1. **来源侧诊断路线**（M2 NEEDS_DECISION-3）：是否批准对 `discover` 做「终止原因 + 实际翻页数」的最小只读增强（路线乙），还是第一阶段走不改 `szso.py` 的路线甲（discovery 部分 UNKNOWN）？本报告建议先走路线甲。
2. **`run_source` 共享骨架时机**（M2 R2-4）：M3 是否仍坚持**独立 `run_szso.py`**（本报告建议独立），把共享抽取推迟到第二个来源接入后？——按 M2 冻结决定，应保持独立。
3. **发现完整性基调**：M3 是否接受 `empty_page_end → UNKNOWN`（而非 COMPLETE）作为可交付口径？（M2 已冻结该口径，此处仅为显式确认。）
4. **部分事件保留**：M3 第一版是否明确**不做**逐条构建隔离（`event_build=OK|FAILED`，构建异常→full_failure）？本报告建议**不做**，保持最小。
5. **today 语义**：M3 测试的 `--today` 固定值选择（决定 T1「有输出」与 T2「无输出」的边界）；建议沿用 `run_szyyt` 的 `--today YYYY-MM-DD` 注入。
6. **audit 目录/DB 路径约定**：每源每批独立 audit 目录（M2 §8.2 建议）；M3 单项离线运行的目标路径由负责人指定。
7. **是否冻结 M3 报告/结论**：本报告仅形成任务书；M3 实施、验收与冻结均待负责人后续授权。

---

## 11. 本报告文件信息

- **文档完整路径：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md`
- **文档版本：** M3-S0 只读准备（v1）
- **字节数 / 行数 / SHA-256：** 由交付报告（对话外部）另行实测给出（正文不自指）。
- **修改文件清单：** 本阶段仅新增本报告与 `M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`（Part A）；未修改任何其它文件。
- **未修改声明：** 未修改 `M2_MULTI_SOURCE_RUNTIME_DESIGN.md`、`M1` 报告、生产代码、测试、fixture、配置、数据库、NDJSON、SQLite、Event schema、Frozen Core、既有冻结记录。**未运行 pytest；未访问网络；未执行真实采集；未创建/覆盖 Runtime NDJSON/SQLite；未执行 M3 代码实现。**

---

## 12. 事实 vs 设计 vs 假设 区分（合规声明）

- **代码事实**（§1/§4.1/§6 前半）：源自只读 `szso.py`、`run_szyyt.py`、`audit_log.py`、`sqlite_store.py`、`rebuild_sqlite.py`。
- **测试证据**（§2）：源自只读 `test_szso_adapter.py`（51 测试）、`test_phase2_s5_szso_program.py`（14 测试）、`fixtures/szso/`（16 文件）。
- **M3 设计建议**（§4/§5/§6 后半/§7/§8/§9/§10）：均为设计建议，**未实现**。
- **尚未验证的假设**（§3 与 §8 中标注）：Runtime 三状态、SQLite 投影、发现完整性在真实 SZSO 离线链下的行为——**需 M3 实施阶段验证**，本报告**未**将其写为已实现能力。
