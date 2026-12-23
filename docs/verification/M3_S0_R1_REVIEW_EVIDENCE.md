# M3_S0_R1_REVIEW_EVIDENCE

**文档类型：** M3-S0-R1 — 完整报告与 Discovery 可观测性证据补充（只读审查材料）
**日期：** 2026-11-13
**工程根目录（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根目录（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**状态：** 只读证据补充。未修改原 M3-S0 报告、未修改任何生产代码/测试/fixture/冻结记录。M3 代码实施**尚未授权**。

> 本文档为独立审查提供材料。核心焦点：**不修改 `sources/szso.py` 时，Runtime 是否真能获得足够信息区分三种发现终止原因？** 本材料不预设路线甲可行，也不为让方案通过而改变代码或隐瞒问题。

---

## 1. 原始 M3-S0 报告全文（完整附录，逐字复制，未删节未改写）

```text
   1  # M3_S0_SZSO_RUNTIME_E2E_PREPARATION
   2  
   3  **文档类型：** M3 S0 — SZSO 单源离线 Runtime E2E 只读准备报告
   4  **日期：** 2026-11-13
   5  **工程根目录（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
   6  **代码根目录（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
   7  **依赖前置：** M2 设计已正式冻结（`M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`）；本报告以 M2 冻结设计与 M1 调查报告为边界，只读调研并形成 M3 任务书。
   8  
   9  > **本阶段只调查、设计和形成任务书，未实施任何代码修改。** 以下「代码事实」「测试证据」为磁盘只读所得；「M3 设计建议」为设计；「尚未验证的假设」明确标注，**不得把设计建议写成已实现能力**。
  10  
  11  ---
  12  
  13  ## 0. 结论摘要（TL;DR）
  14  
  15  - SZSO adapter 的现有接口 `crawl(fetch_list=, fetch_detail=, today=, max_pages=)` 是一条**完整可离线的采集链路**：discover（列表）→ 逐条 detail 抓取 → `build_events_from_detail`。**它天然可被一个极薄 Source Adapter 包装进 M2 设计的 `run_source` 流程约定**，无需重写 adapter、无需把 `run_szyyt.py` 改成通用框架。
  16  - **里程碑缺口**：当前没有 SZSO 的**离线 Runtime E2E**（start→append→finish→rebuild 全链）；现有 51+14 个 SZSO 测试均为 adapter 层 / 程序清洗 / 跨源 dedup，未覆盖 audit_log 三状态与 SQLite 投影。
  17  - **关键已证代码事实（对齐 M2）**：`discover` 三类终止（cap_reached / page_error_break / empty_page_end）均被内部吞掉，`crawl` **无逐条事件隔离**——任一 detail 或 build 失败即整体抛异常。据此，M3 的发现完整性映射与事件构建失败语义须遵循 M2 R2-2/R2-1。
  18  - **建议 M3 实施采用单一新增脚本** `scripts/run_szso.py`（复用 `run_szyyt.py` 的 offline-first 骨架形态，但**独立实现**、不改 `run_szyyt.py`），包装 SZSO 为最小 Source Adapter。
  19  
  20  ---
  21  
  22  ## 1. 当前 SZSO adapter 的实际接口与调用链（代码事实）
  23  
  24  来源：`chordin_event_crawler/sources/szso.py`（只读，874 行）。
  25  
  26  ### 1.1 模块常量（`szso.py`）
  27  | 常量 | 值 | 证据 |
  28  |---|---|---|
  29  | `SOURCE_NAME` | `"szso"` | `szso.py:72` |
  30  | `MAX_DISCOVERY_PAGES` | `10` | `szso.py:87` |
  31  | `DISCOVERY_STATUS` | `"PARTIAL"` | `szso.py:79` |
  32  | `CANONICAL_VENUE` / `CITY` / `ENSEMBLE` | `深圳音乐厅` / `深圳` / `深圳交响乐团` | `szso.py:80-83` |
  33  | 异常 | `SZSOError(RuntimeError)` | `szso.py:97` |
  34  | detail 对象 | `DiscoveredItem(id, title, subtitle, source, source_url, is_metadata)` | `szso.py:101-109` |
  35  
  36  ### 1.2 调用链（三入口）
  37  ```
  38  crawl(fetch_list=None, fetch_detail=None, today=None, max_pages=MAX_DISCOVERY_PAGES) -> List[Event]   # szso.py:839-853
  39    └ discover(fetch=fetch_list, today, max_pages) -> List[DiscoveredItem]                             # szso.py:802-836
  40         └ parse_list_page(html) -> List[DiscoveredItem]   # 依 _ROW_LINK_RE 提取行、标记 metadata      # szso.py:776-799
  41    └ for item in items:
  42         html = fetch_detail(item.source_url)             # 每行一次 detail 抓取
  43         events.extend(build_events_from_detail(html, item, today))   # 一页可产多个 Event（多场次）
  44    └ 返回 List[Event]（仅 >= today 的 confirmed-upcoming 演出）
  45  ```
  46  - `build_events_from_detail(html, item, today)`（`szso.py:760-762`）委托 `build_event_from_concert(parse_detail(...), today)`；经共享 `models.event.Event`、`pipeline.build_event`、`normalize/classify/validate/dedup`、`apply_lifecycle` 全链路（`szso.py:65-70`）。
  47  - **多场次**：单 detail 页可含多个 timed session（如 Rakhlin「拉赫林的疯狂一日」11:00/16:00/20:30），产出多个 Event（测试 `test_rakhlin_splits_into_three_events` 已证）。
  48  - **venue 在 adapter 层 pin**；program 保留（非 None）；ticket_status 默认 `UNKNOWN`、不造假 buy_url（`szso.py:34-56` 模块说明）。
  49  
  50  ### 1.3 与 M2 设计的对齐
  51  - 现有 `crawl` 的 `fetch_list` / `fetch_detail` 双 fetcher seam **正是** M2 §7.1 对 SZSO 的离线输入注入点（列表页 HTML + 详情页 HTML）。M2 §2.4 `szso_collect` 伪代码与之完全对应。
  52  - 离线注入形态：`fetch_list=f(路径->html)`、`fetch_detail=f(url->html)` 两个 callable。
  53  
  54  ---
  55  
  56  ## 2. 已有测试与 fixture 覆盖范围（测试证据）
  57  
  58  ### 2.1 测试
  59  | 测试文件 | 测试函数数 | 覆盖 |
  60  |---|---|---|
  61  | `tests/test_szso_adapter.py` | 51 | discovery（metadata/partial）、venue pin、cast/soloist、日期解析变体、program 保留、ticket 保守、多场次、跨源 dedup（SZSO↔SZYHT）、负例、canonical venue、日期路由 |
  62  | `tests/test_phase2_s5_szso_program.py` | 14 | 节目单程序清洗（冒号/多 strong/占位/资金句）、classify downstream、个人页回归 |
  63  
  64  **覆盖的是**：adapter 层解析、Event 构建、跨源 dedup、节目单清洗。
  65  **未覆盖的是**：`audit_log.start/append_event/finish/abort_close` 三状态收尾、`sqlite_store.rebuild` 投影、离线 Runtime E2E 全链。**没有任何 SZSO Runtime E2E 测试或验收记录**（M1 已明确：仅有 adapter 层测试、smoke 和历史 live discovery 证据）。
  66  
  67  ### 2.2 fixtures（`fixtures/szso/`，16 个文件）
  68  - 列表页：`list305.html`、`list_p2.html`（第 1、2 页）。
  69  - 详情页（15 个）：`detail_bruckner`、`detail_chive_tango`、`detail_continue_love`、`detail_guangming_shengyin`、`detail_hammerlin_ravel`、`detail_rakhlin`、`detail_shanhai_heming`、`detail_shanhaiwan`、`detail_silu_xinzhang`、`detail_tangxie_donjuan`、`detail_turandot`、`detail_xinshijie_memory`、`detail_xinxing_xiezouqu`、`detail_xixiang_huitang`（均 `.html`）。
  70  
  71  **可用性**：2 列表页 + 15 详情页，足以构造「翻 1-2 页有内容、第 3 页空页停止」的离线场景，以及「触及页上限」「中途页错」「detail 失败」等三态/异常场景。
  72  
  73  ### 2.3 smoke
  74  `scripts/szso_smoke.py`（live，历史证据，非默认 pytest；本阶段不运行）。
  75  
  76  ---
  77  
  78  ## 3. 尚未验证的 Runtime 行为（清单）
  79  
  80  以下均为**当前无 SZSO 侧证据**、需 M3 实施阶段通过离线 E2E 验证的行为：
  81  1. `audit_log.start(source="szso", ...)` 生成的 `<safe-prefix>-<run_id>.ndjson`（`_safe_prefix("szso")` → `szso-…`）以及 replay 的 `status`/`query_eligible` 行为——需真实跑一次离线链。
  82  2. `finish(outcome, events_emitted, page_errors, ...)` 三状态在 SZSO 场景下的落盘（State A/C/B）。
  83  3. `sqlite_store.rebuild` 对 `szso-*.ndjson` 的三表投影（crawl_runs/observations/events）及 `events_projected` 计数。
  84  4. SZSO 具体 Event 中 fuzzy 的 `venue`/`event_date` 在 SQLite 投影后与 szyyt 的共存（本次为**单一新源切片**，暂无跨源共存验收要求）。
  85  5. 发现完整性的**权威分页契约证据缺失**（`empty_page_end` 无法证明完整）——M3 只标注状态位，不伪造 COMPLETE。
  86  
  87  ---
  88  
  89  ## 4. 最小 Source Adapter 接口设计（M3 设计建议）
  90  
  91  遵循 M2 设计（§2.3/§2.4/§3.2），**不新增抽象层、不实现 `run_source` 为公共函数**。M3 建议在**单一新增脚本**内完成对一个极薄 adapter 的包装：
  92  
  93  ```
  94  # scripts/run_szso.py（设计建议；本阶段不实现）
  95  CollectResult  <-- szso_collect(today, offline): 包装 szso.crawl
  96      source_name : "szso"
  97      events      : List[Event]           # crawl 返回（仅 >= today）
  98      discovery   : 见 §5 映射表
  99      detail      : NOT_APPLICABLE        # szso 无 detail bridge 阶段
 100      event_build : OK | FAILED（现状无逐条隔离，见 §6）
 101      page_errors : int
 102      diagnostics : {"termination_reason": cap_reached|page_error_break|empty_page_end|UNKNOWN, ...}
 103  
 104  run 流程约定（start → collect → append → finish → rebuild），对齐 run_szyyt.py 三状态：
 105      State A: crawl 抛异常 & 无 append -> finish("full_failure", 0, page_errors>=1, ...)
 106      State B: append_event 失败 -> abort_close()（incomplete, query_eligible=0）
 107      State C: 正常完成 -> finish(outcome, 实际成功 append 数, page_errors, ...)
 108  ```
 109  
 110  **关键约束**：不把 `run_szyyt.py` 改造成通用框架；`run_szso.py` 独立实现，仅复用冻结的 `audit_log`/`sqlite_store`/`szso.crawl`。**是否抽取共享 `run_source` 骨架留待第二个来源接入后按真实重复代码决定（M2 R2-4）。**
 111  
 112  ### 4.1 是否需要改 `szso.py`？
 113  - **不需要为基本 E2E 改 `szso.py`**：`crawl(fetch_list=, fetch_detail=, today=)` 已能离线产出 `List[Event]`。
 114  - **需要一处「来源侧只读诊断」的取舍（M2 NEEDS_DECISION-3）**：要可靠区分 cap_reached / page_error_break / empty_page_end，现有 `discover` 接口**不足**（三类终止均被内部吞掉、返回 `List[DiscoveredItem]` 不带页号/终止原因，`szso.py:802-836` 已证）。**选择**：
 115    - **路线甲（不改 szso.py，最小）**：让 adapter 以 `page_error_break` 的**近似观测**（如 detail 阶段/次数）与「是否未触达页上限 + 无 page_error」来推断，无法确证 empty_page_end → `discovery` 标 `UNKNOWN`。**立即可用，信息有限**。
 116    - **路线乙（需负责人批准一处极小只读增强）**：给 `discover` 增加「实际翻页数 + 终止原因」的返回（不改 crawl 语义、不动 Event）。M2 已将其列为 NEEDS_DECISION-3。
 117    - **本报告建议**：M3 第一阶段走**路线甲**（discovery 可部分为 `UNKNOWN`），把路线乙作为可选后续；去决定是否授权来源侧诊断。
 118  
 119  ---
 120  
 121  ## 5. Discovery 状态映射表（设计建议，遵循 M2 R2-2）
 122  
 123  | discovery 终止原因 | M3 映射 | 依据 |
 124  |---|---|---|
 125  | `cap_reached`（跑满 `MAX_DISCOVERY_PAGES=10`） | **PARTIAL** | M2 R2-2；szso.py:815 + 模块 `DISCOVERY_STATUS="PARTIAL"` |
 126  | `page_error_break`（列表页 `SZSOError` 被内部吞掉 break） | **PARTIAL** + `page_errors>=1` | M2 R2-2；szso.py:819-820 |
 127  | `empty_page_end`（`if not rows: break`） | **UNKNOWN**（无权威分页契约证据，**不得 COMPLETE**） | M2 R2-2；szso.py:822-823 |
 128  | 无法确证终止原因（路线甲无来源侧诊断） | **UNKNOWN** | M2 R2-2；不伪造页计数 |
 129  
 130  > 原则：**正常函数返回 ≠ 完整采集成功**。M3 只写来源级状态位供诊断与 outcome 选择，不把空页/正常返回臆断为 COMPLETE。
 131  
 132  ---
 133  
 134  ## 6. Event 输出与三类收尾（设计建议，遵循 M2 R2-1 / §6 映射）
 135  
 136  **代码事实**：`crawl` 内 `for item: html=detail_fetch(...); events.extend(build_events_from_detail(...))`（`szso.py:850-852`）**无 per-item try/except** → 任一 detail 抓取或 build 抛异常，整个 `crawl` 抛异常、先前已构建 Event 丢失不返回。
 137  
 138  据此，M3 映射（现状，无逐条隔离）：
 139  - **正常有输出**：`crawl` 返回 >0 Event，全部成功 append → `finish` → outcome=`ok_with_output`（§6-1 / §6-6a-6b 非失败路径）。
 140  - **正常无输出/发现不完整**：事件 0（全被 past 过滤）且无失败 → `ok_zero`；发现 PARTIAL（有部分 Event）→ `partial_failure`（借用 outcome 表达部分发现，M2 §4.3 / §6-3/4）。
 141  - **采集失败（crawl 抛异常，无 append）** → State A `full_failure`（追加 0）。
 142  - **Event 构建失败（现状，crawl 整体抛异常）** → collect 无 Event 返回 → **`full_failure`，追加 0**（M2 R2-1 / §6-7a；**不得**当 `partial_failure`、不得暗示有部分保留）。
 143  - **append_event 失败** → 必须 `abort_close()`（State B）→ replay=incomplete → `query_eligible=0`，已写 observation 不投影（M2 §6-8）。
 144  - **rebuild 失败** → 收尾已完成（run_meta 已写）；rebuild 单独报错、不回溯（M2 §6-9）。
 145  
 146  **`event_build` 状态位（CollectResult）**：现状只有 `OK` 或 `FAILED`（任一失败→整体抛）；`PARTIAL_FAILURE` 仅在来源侧逐条隔离落地后才可达（M2 R2-1/§5.2-4），M3 第一版**不做逐条隔离**，据实标 `OK`/`FAILED`。
 147  
 148  **不得改变现有日志生命周期语义**：`start` 先落 header + fsync；`finish`/`abort_close` 语义与 run_szyyt 完全一致。
 149  
 150  ---
 151  
 152  ## 7. NDJSON / SQLite 离线 E2E 流程（设计建议）
 153  
 154  最小离线验证链（**单一新脚本 `scripts/run_szso.py`**，对应 M2 §7.2）：
 155  
 156  ```
 157  scripts/run_szso.py --audit-dir <新空目录> --out <db.sqlite> --offline --fixtures-dir fixtures/szso --today YYYY-MM-DD
 158          │
 159          ├─ audit_log.start(source="szso", ...)          # 先落 header+fsync（O_EXCL 新建 szso-<run_id>.ndjson）
 160          ├─ szso_collect(today, offline)  = 包装 szso.crawl(fetch_list=f(列表HTML), fetch_detail=f(详情HTML), today)
 161          ├─ append_event(e, observed_at) 逐条写 NDJSON event 行（State C 计数）
 162          ├─ finish(outcome, events_written, page_errors, ...)  → run_meta；或 abort_close()（State B）
 163          └─ sqlite_store.rebuild(audit_dir, out_db)       # in-process；crawl_runs/observations/events 三表投影
 164  ```
 165  - **权威日志 = NDJSON**（`szso-<run_id>.ndjson` 永不重写）；**SQLite = 可重建投影**（`rebuild` 仅投影 `query_eligible=1` 的 observation）。
 166  - 复用 `run_szyyt.py` 已过证的 in-process rebuild 与 `Path(__file__)` 稳定根解析（`run_szyyt.py:45-50,188-194`）——**照此形态独立实现 run_szso.py，不把 run_szyyt 改造成通用框架**。
 167  - `rebuild_sqlite.py` 亦可作为独立 CLI 对已落 NDJSON 重建（`scripts/rebuild_sqlite.py`），用于人工复核，不替代 in-process rebuild。
 168  
 169  ---
 170  
 171  ## 8. 最小测试矩阵及预期结果（设计建议）
 172  
 173  测试场景**一律以现有 SZSO 代码行为与 fixtures 为依据**，不虚构接口/异常类型。以下为 M3 实施阶段建议的用例目标：
 174  
 175  | # | 场景 | fixture 注入 | 预期 run_meta / 状态位 | 预期 SQLite |
 176  |---|---|---|---|---|
 177  | T1 | 正常有输出 | 2 列表页 + 若干 detail（须 >= today） | `ok_with_output`，events>0；discovery=UNKNOWN（路线甲）或按诊断 | observations=N，query_eligible=1，events 投影 >=1 |
 178  | T2 | 正常无输出（全被 past 过滤） | 详情日期 < today | `ok_zero`；discovery=UNKNOWN | observations=0，query_eligible=1，events 投影 0 |
 179  | T3 | 触及页上限 | 构造 11 页（含第 10 页） | `partial_failure` 或 `ok_*` 视事件；discovery=**PARTIAL**（cap_reached） | query_eligible=1，已发现 Event 保留 |
 180  | T4 | 中途页错 break | 第 N 列表页注入 `SZSOError` | `partial_failure`（有事件）；page_errors>=1；discovery=**PARTIAL** | query_eligible=1 |
 181  | T5 | 空页自然停 | 第 3 页为空 | `ok_*`；discovery=**UNKNOWN**（empty_page_end，非 COMPLETE） | query_eligible=1 |
 182  | T6 | 采集失败（无 append） | crawl 抛异常（如首页 list 缺失 KeyError） | **State A** `full_failure`，追加 0 | query_eligible=1（0 event rows） |
 183  | T7 | Event 构建/详情失败（现状无隔离） | 某 detail 抓取抛异常 | crawl 整体抛 → **`full_failure`，追加 0**（R2-1） | query_eligible=1（0 event rows） |
 184  | T8 | append_event 失败 | 磁盘写失败注入 | **`abort_close`** → replay=incomplete | query_eligible=**0**，已写 observation 不投影 |
 185  | T9 | rebuild 失败 | 输出路径不可写 | 收尾已 finish；rebuild 单独报错 | 目标 DB 不动 |
 186  | T10 | replay/NDJSON 完整性 | 任意成功 run 后 replay | run_id 可复现、无 corrupt | 与 T1 计数一致 |
 187  
 188  > 说明：T3/T4/T5 的 discovery 状态位在路线甲（无来源侧诊断）下，除 cap_reached 可确证外，page_error_break/empty_page_end **若无法与其它情形区分则标 UNKNOWN**；表格按「诊断可用」给出目标值，并注明拓扑。T6 的「空首页」用不存在的详情 URL → fetcher 抛 `KeyError`/`SZSOError`，与 `_load_offline` 行为一致。
 189  
 190  ---
 191  
 192  ## 9. 文件修改白名单（仅供后续 M3 实施阶段审批）
 193  
 194  本阶段**未修改**任何文件。M3 实施阶段**预计仅**新增/涉及以下（需负责人再行授权批准，不在本报告效力内自动实施）：
 195  1. **新增** `scripts/run_szso.py` — 单一离线 E2E 脚本（包装 SZSO adapter，走 run_source 流程约定）。
 196  2. **（可选，待批）** `chordin_event_crawler/sources/szso.py` — 仅当批准 M2 NEEDS_DECISION-3 路线乙（最小只读诊断：discover 额外返回「实际翻页数 + 终止原因」）；**不改 crawl 语义、不动 Event**。
 197  3. **新增** SZSO Runtime E2E 测试文件（建议 `tests/test_m3_szso_runtime_e2e.py`）与对应离线断言。
 198  4. **（建议不动）** `scripts/run_szyyt.py`、`audit_log.py`、`sqlite_store.py`、`rebuild_sqlite.py`、`szyyt`、`leyou`、`gso` 等：**不改**。
 199  
 200  **明确禁止（延续 M2/B4）**：不修改 Frozen Core、Event schema、既有冻结记录；不接入 leyou/GSO/其他来源；不引入 plugin registry/scheduler/config center/通用 crawler framework；不执行真实网络采集；不创建/覆盖 Runtime NDJSON/SQLite。
 201  
 202  ---
 203  
 204  ## 10. 实施前仍需负责人决定的问题
 205  
 206  1. **来源侧诊断路线**（M2 NEEDS_DECISION-3）：是否批准对 `discover` 做「终止原因 + 实际翻页数」的最小只读增强（路线乙），还是第一阶段走不改 `szso.py` 的路线甲（discovery 部分 UNKNOWN）？本报告建议先走路线甲。
 207  2. **`run_source` 共享骨架时机**（M2 R2-4）：M3 是否仍坚持**独立 `run_szso.py`**（本报告建议独立），把共享抽取推迟到第二个来源接入后？——按 M2 冻结决定，应保持独立。
 208  3. **发现完整性基调**：M3 是否接受 `empty_page_end → UNKNOWN`（而非 COMPLETE）作为可交付口径？（M2 已冻结该口径，此处仅为显式确认。）
 209  4. **部分事件保留**：M3 第一版是否明确**不做**逐条构建隔离（`event_build=OK|FAILED`，构建异常→full_failure）？本报告建议**不做**，保持最小。
 210  5. **today 语义**：M3 测试的 `--today` 固定值选择（决定 T1「有输出」与 T2「无输出」的边界）；建议沿用 `run_szyyt` 的 `--today YYYY-MM-DD` 注入。
 211  6. **audit 目录/DB 路径约定**：每源每批独立 audit 目录（M2 §8.2 建议）；M3 单项离线运行的目标路径由负责人指定。
 212  7. **是否冻结 M3 报告/结论**：本报告仅形成任务书；M3 实施、验收与冻结均待负责人后续授权。
 213  
 214  ---
 215  
 216  ## 11. 本报告文件信息
 217  
 218  - **文档完整路径：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md`
 219  - **文档版本：** M3-S0 只读准备（v1）
 220  - **字节数 / 行数 / SHA-256：** 由交付报告（对话外部）另行实测给出（正文不自指）。
 221  - **修改文件清单：** 本阶段仅新增本报告与 `M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`（Part A）；未修改任何其它文件。
 222  - **未修改声明：** 未修改 `M2_MULTI_SOURCE_RUNTIME_DESIGN.md`、`M1` 报告、生产代码、测试、fixture、配置、数据库、NDJSON、SQLite、Event schema、Frozen Core、既有冻结记录。**未运行 pytest；未访问网络；未执行真实采集；未创建/覆盖 Runtime NDJSON/SQLite；未执行 M3 代码实现。**
 223  
 224  ---
 225  
 226  ## 12. 事实 vs 设计 vs 假设 区分（合规声明）
 227  
 228  - **代码事实**（§1/§4.1/§6 前半）：源自只读 `szso.py`、`run_szyyt.py`、`audit_log.py`、`sqlite_store.py`、`rebuild_sqlite.py`。
 229  - **测试证据**（§2）：源自只读 `test_szso_adapter.py`（51 测试）、`test_phase2_s5_szso_program.py`（14 测试）、`fixtures/szso/`（16 文件）。
 230  - **M3 设计建议**（§4/§5/§6 后半/§7/§8/§9/§10）：均为设计建议，**未实现**。
 231  - **尚未验证的假设**（§3 与 §8 中标注）：Runtime 三状态、SQLite 投影、发现完整性在真实 SZSO 离线链下的行为——**需 M3 实施阶段验证**，本报告**未**将其写为已实现能力。
```text

> **附录状态说明（本轮审查修订）**
>
> - §1 是原始 M3-S0 报告的**逐字历史副本**，保持原样，不予改动。
> - §1 中涉及 **Discovery PARTIAL → partial_failure** 的表述属于**原始历史材料**。
> - 该表述已被本轮审查修正，**不再代表当前有效设计结论**。
> - 当前有效语义以 **§2–§9 修订正文**为准。
> - **Discovery PARTIAL 不自动产生 `partial_failure`**；本次 M3 不实现、不测试、不启用 `partial_failure`。

---

## 2. Discovery 可观测性证据（定点核验）

核验对象：`chordin_event_crawler/sources/szso.py`（只读）、`scripts/run_szyyt.py`（架构参考）、M2 冻结设计、SZSO 现有测试。任务禁止把「内部执行事实」等同于「外部可观测事实」。

### 2.1 三个终止分支如何结束控制流（源码事实）

| 终止原因 | 源码位置 | 内部行为 | 结束控制流方式 |
|---|---|---|---|
| `cap_reached` | `szso.py:815` | `for page in range(1, max_pages+1):` 正常跑完 | **正常落入**循环后代码（`szso.py:835 items.sort → :836 return items`），无 break、无异常 |
| `page_error_break` | `szso.py:817-820` | `try: html = fetch(url) except SZSOError: break` | **异常被内部捕获**并 `break`（不向调用方传播） |
| `empty_page_end` | `szso.py:822-823` | `rows = parse_list_page(html); if not rows: break` | **正常 `break`**，无异常 |
| （元数据页/重复页续扫，非终止） | `szso.py:824-834` | `new==0` 时 `continue` 续扫 | 不作为终止；仅影响是否走到 833 行再继续下一页 |

### 2.2 是否通过 return/字段/异常/日志副作用暴露终止原因（外部可观测事实）

`discover` 唯一返回：`return items`（`szso.py:836`），返回类型恒为 `List[DiscoveredItem]`（`szso.py:803`）。
- **return 值**：`items` 为明细行列表，**不含页号、不含终止原因字段**、不区分三种终止。
- **对象字段**：`DiscoveredItem`（`szso.py:101-109`）仅 `id/title/subtitle/source/source_url/is_metadata`，**无终止相关信息**。
- **异常**：三种终止**都不向调用方抛异常**（b 的 `SZSOError` 被 `:819-820` 内部吞掉；a/c 本就不抛）。仅当 `parse_list_page`（`:821`，位于 try 之外）自身抛 `SZSOError` 才会向外传播。
- **日志/副作用**：`discover` 无 `print`/`logging`/外部状态写入；**无任何可被调用方观察的副作用**。

**结论（外部可观测性）：** 调用 `discover` 后，无论哪种终止，调用方**只能得到**一个 `List[DiscoveredItem]`（及被吞/未吞的异常差异）。**三种终止通过返回值/字段/异常/日志均不可区分。**

### 2.3 `crawl` 如何调用 `discover`，向调用方返回什么

- `crawl`（`szso.py:839-853`）：`items = discover(fetch=list_fetch, today=today, max_pages=max_pages)`（`:848`）→ `for item in items: html=detail_fetch(item.source_url); events.extend(build_events_from_detail(...))`（`:850-852`）→ `return events`（`:853`）。
- **`crawl` 向调用方返回 `List[Event]`，同样不含任何发现终止信息。** 若 `discover` 或任何 detail/build 抛异常，`crawl` 整体抛异常（传播的是 detail 阶段或 `parse_list_page` 的异常，**不是**发现终止原因）。

### 2.4 `run_szso.py` 仅调用 `crawl()` 时实际能拿到的信息

- **成功路径**：`crawl()` 返回 `List[Event]`；调用方只知道「事件数」与事件内容，**不知道**跑的页数、是否触顶、是否空页停、是否因页错 break。
- **异常路径**：`crawl()` 抛异常；异常要么来自 detail 抓取/build，要么来自 `parse_list_page` 抛出的 `SZSOError`。**page_error_break 对应的「列表页请求失败」被吞、不在此路径。**

### 2.5 不修改 `szso.py` 能否可靠区分三种终止？

**否。** 仅调用现有 `crawl()`（或 `discover()`）**不可能可靠区分** cap_reached / page_error_break / empty_page_end——三者返回同型、同无终止标记、b 异常被吞。这是 M2 §4.2（`M2_MULTI_SOURCE_RUNTIME_DESIGN.md:237-251`）已冻结的结论；本核验再次独立确认。

### 2.6 证据表

| 终止原因 | 源码位置 | 内部行为 | 是否向 crawl 调用方暴露 | 现有外部可观察证据 | 结论 |
|---|---|---|---|---|---|
| `empty_page_end` | `szso.py:822-823` | `if not rows: break`（正常 break） | **否**（正常 `return items`） | 无（无页号/终止字段/异常/日志） | **不可观测** → M3 只能标 UNKNOWN |
| `cap_reached` | `szso.py:815`（+`DISCOVERY_STATUS="PARTIAL"` `:79`） | range 循环正常跑完，未 break | **否**（正常 `return items`） | 仅模块常量 `DISCOVERY_STATUS="PARTIAL"`（架构性声明，非本次运行终止证据） | **不通过 crawl 返回值可观测**；只能借「模块声称 PARTIAL + 未确证其它」作推断，非运行级证据 |
| `page_error_break` | `szso.py:817-820` | `except SZSOError: break`（吞异常） | **否**（异常被吞，正常 `return items`） | 无（异常不传播，无计数暴露） | **不可观测** → M3 无法可靠识别 page_errors>=1 |

**关键区分：** `DISCOVERY_STATUS = "PARTIAL"`（`szso.py:79`）是**模块级架构声明**（「此源默认按页上限爬、属部分发现」），**不是**某次具体运行「这一轮因 cap_reached 终止」的运行级证据。不得把架构常量当作运行终止的可观测证明。

---

## 3. 路线甲与路线乙重新比较（最小必要方案；不自行选择）

> 两条路线都聚焦「能否以及如何把三种终止原因表达进 M2 的 `discovery` 状态位」。Event/Append/SQLite 链路两路线一致，仅 discovery 表达能力不同。

### 3.1 路线甲：仅新增 `scripts/run_szso.py`，不修改 `szso.py`

- **能拿到什么**：`crawl()` 返回 `List[Event]`（+异常）。
- **发现完整性如何表达**：由于三种终止不可区分，adapter 无法为「这一轮」确证 cap_reached / page_error_break / empty_page_end。按 M2 R2-2 的诚实要求，**对无法确证的运行 discovery 一律标 `UNKNOWN`**（不得把不可观察的终止伪装成 PARTIAL）。`page_errors` 无法可靠计数（b 被吞）。
- **能否完成基本 Runtime E2E**：**可以完成**「start→collect→append→finish→rebuild」的**全链路收尾与投影的验证**——这条链不依赖 discovery 是 PARTIAL 还是 UNKNOWN。三态收尾（State A/C/B）、`ok_with_output/ok_zero/full_failure`、`abort_close/incomplete/query_eligible=0`、SQLite 三表投影**全部可离线验证**，与 discovery 标签无关。
- **代价**：`discovery` 状态位在路线甲下「几乎恒为 UNKNOWN」（除能借 `DISCOVERY_STATUS="PARTIAL"` 做架构级标注外）。这意味着 **T3/T4/T5 的 discovery_status 断言无法按既定值（PARTIAL/UNKNOWN）成立**——只能断言「不写 COMPLETE」与「标 UNKNOWN」，无法断言「这一轮确实 cap_reached / page_error_break」。
- **是否仍能区分 T3/T4/T5**：单靠 `crawl()` **不能可靠判定**「这一轮是触顶还是页错还是空页」。

### 3.2 路线乙：最小只读增强 `szso.py`（暴露 Discovery termination）

- **最小改法**（对应 M2 NEEDS_DECISION-3）：让 `discover` 额外暴露「实际翻页数 + 终止原因 = cap_reached | page_error_break | empty_page_end」。不改 `crawl()` 现有签名/返回 `List[Event]` 的冻结接口（如需兼容），可采取**旁路只读增强**（新增一个可选参数/新增一个并行的只读返回通道），不动 Event、不动业务逻辑。
- **表达力**：能对「这一轮」确证 T3/T4/T5 的终止原因，从而按 M2 R2-2 写 PARTIAL（cap/page_error）或 UNKNOWN（empty_page_end），`page_errors` 可信。
- **代价**：改一个文件（`szso.py`）；需负责人批准；需保证不破坏现有 51+14 测试（最小增强应保持现有调用默认行为不变）。

### 3.3 两路线比较

| 维度 | 路线甲（只加 run_szso.py） | 路线乙（最小改 szso.py） |
|---|---|---|
| 修改文件数量 | 1 个新增（`scripts/run_szso.py`） | 1 个新增 + 1 个来源文件（`sources/szso.py`） |
| 接口兼容性 | 完全不变（szso 不动） | 需保证 `crawl()`/`discover()` 现有调用与返回值不变（旁路只读增强） |
| 发现完整性表达能力 | **低**——运行级 discovery 恒 UNKNOWN（无法确证 cap/page/empty） | **高**——可确证三种终止，按 M2 R2-2 精确落 PARTIAL/UNKNOWN |
| 测试影响 | 仅新增 M3 E2E 测试；现有测试不动 | 新增 M3 E2E 测试 + 需回归确认 51+14 现有测试不坏 |
| 实施风险 | 低（szso 黑盒） | 中低（改既有源，虽只读增强仍需回归） |
| T3/T4/T5 断言能力 | 只能断言「非 COMPLETE/为 UNKNOWN」，无法断言具体终止 | 可断言具体终止与 discovery_status |

### 3.4 建议（交负责人决定，本材料不替负责人选择）

- **若 M3 的首要验收目标是「全链路收尾 + SQLite 投影正确」**：路线甲够用，`discovery` 明示 UNKNOWN 即可。
- **若 M3 还要求「对 SZSO 的实际发现完整性（PARTIAL/触顶/页错）给出可信状态」**：需路线乙（或其等价来源侧诊断）。没有路线乙，`PARTIAL` 只是一句架构声明，不能落到单次运行上。
- **路线甲不在「不修改 szso.py」前提下伪造 PARTIAL**——这是两路线的关键分界，也是审查的重点。

---

## 4. Event 构建与 Audit Log 失败语义（含 T8 调用链与断言设计）

### 4.1 现状源码事实（`szso.py`）

- **detail 获取失败**：`crawl` 内 `html = detail_fetch(item.source_url)`（`szso.py:851`）。离线注入的 fetcher 对缺失 URL 抛错（如 `_load_offline` 的 dict fetcher 抛 `KeyError`，`run_szyyt.py:76-77` 同形态）；live 下 `_http_get` 抛 `SZSOError`（`szso.py:863-874`）。
- **Event 构建失败**：`build_events_from_detail(html, item, today)`（`szso.py:852`）内 `parse_detail`/`build_event` 可能抛。
- **异常传播**：`:850-852` 的 `for item` 循环**无 per-item try/except** → 任一 detail 或 build 抛异常，整个 `crawl` 抛异常，先前 `events` 列表**不返回**（`return events` 在 `:853`，异常在其前发生）。
- **逐条隔离**：**不存在**。M2 R2-1 已冻结该结论（`events` 在 `records_to_events`/`crawl` 内部丢弃）。

### 4.2 映射到 M2 冻结设计（对照）

| 场景 | M2 语义 | 本核验对应 |
|---|---|---|
| crawl 抛异常、无 append | `full_failure`（State A，追加 0） | T6 |
| crawl 抛异常（detail/build 失败），无逐条隔离 | **`full_failure`，追加 0**（R2-1 / §6-7a），不得当 partial_failure | T7 |
| 正常有事件 | `ok_with_output`（finish） | T1 |
| 正常 0 事件 | `ok_zero`（finish） | T2 |
| 发现 PARTIAL（有部分事件，**来源明确报告 PARTIAL**） | 运行级结果按事件收尾：crawl 正常返回有事件 → `ok_with_output`、无事件 → `ok_zero`。**discovery=PARTIAL 本身不产生 `partial_failure`**——PARTIAL 只描述发现过程不完整，不意味着 Runtime 发生部分失败 | T3/T4（路线甲/乙均同）：crawl 正常返回 → `ok_with_output` / `ok_zero`（见 §5）；discovery 标 PARTIAL 仅描述发现不完整，不改变 outcome |
| append_event 失败 | **必须 `abort_close()`（State B）→ replay=incomplete → query_eligible=0** | T8 |
| rebuild 失败 | 收尾已 finish；rebuild 单独报错、不回溯 | T9 |

> **`partial_failure` 语义注（M2-R2 冻结）**：`partial_failure` **不是** Discovery PARTIAL 的同义词，也不因运行级确证 discovery=PARTIAL 而可达。即使路线乙准确暴露 cap_reached/page_error_break，只要 crawl 正常返回，仍按事件结果用 `ok_with_output` / `ok_zero`（M2-R2 第 3 点）。`partial_failure` 仅是**未来**具备逐条异常隔离、能保留部分成功结果并继续处理时的扩展语义；本次 M3 不实现、不测试、不启用（M2-R2 第 5 点）。当前 SZSO 无逐条 Event 构建异常隔离，整体 collect/build 异常仍按 `full_failure` 处理（M2-R2 第 4 点）。

### 4.3 T8 重点：已成功 append 若干条后 append 失败

**调用链（run_szso 按 run_szyyt 三状态骨架）：**
1. `handle = audit_log.start(source="szso", ...)` — 先落 header + fsync（`audit_log.py:197-227`）。
2. 逐条 `handle.append_event(e, observed_at)`（`audit_log.py:129-162`）：每次 `_write_all` + `os.fsync` 成功才 `events_recorded += 1`（`audit_log.py:155-161`）。
3. 第 N 条成功写盘（NDJSON 已有 N 行 observation），第 N+1 条 `append_event` 抛 `OSError`（写盘失败，`audit_log.py:159-161` `except OSError: audit_errors+=1; raise`）→ append 循环中断。
4. 外层 `except`（run_szso 骨架，对齐 run_szyyt.py:166-179）：此时 `handle.events_recorded > 0`（已写 N 条）→ **必须走 `abort_close()`**（`audit_log.py:190-194`），**不得 `finish`**。
5. `abort_close` 只关 fd、不留 run_meta → replay 读到 run_header + N 条 event 行 + 无数 run_meta → replay `status != "complete"` → `sqlite_store` 计算 `query_eligible = 1 if (status=="complete" and corrupted_lines==0) else 0` → **query_eligible=0**（`sqlite_store.py:178-179`）→ `_project_events` 不投影这 N 条（`sqlite_store.py:253-261` 只投影 query_eligible=1 且 event_id 非 NULL 的观测行）。

**结论：T8 语义成立——a**ppend 一旦失败，整个 run 走 `abort_close`，replay 判定 incomplete，`query_eligible=0`，**已写 observation 不进入 SQLite events 投影**（避免部分事件投影）。

**T8 断言设计（实施阶段建议）：**
- 注入：`--offline` + 详情 fixture 使 `crawl` 返回 ≥2 个 Event；以 monkeypatch/替换 RunHandle 的 fd 写路径，令第 2 次 `append_event`（即第 2 条）内部 `_write_all`/`os.fsync` 抛 `OSError`（对齐 `audit_log.py:159-161` 的失败路径，M2 §9-T9 / §6-8 做法）。
- 断言：
  - `handle.events_recorded == 1`（第 1 条成功计数）。
  - 终端路径调用 `abort_close()`（**不**调用 `finish`）。
  - `replay(ndjson)` → `status != "complete"`（incomplete）。
  - `crawl_runs.query_eligible == 0`。
  - SQLite `events` 投影 **0 条**（尽管 NDJSON 有 1 条已完成 observation）。
  - NDJSON 保留该 1 条 observation（权威证据不删），但**不投影**。

---

## 5. T1–T10 完整测试矩阵

> 逐项给出目的/输入/入口/预期 outcome/discovery_status/事件数/NDJSON/replay/SQLite/需断言字段。仅填代码与 fixture 能支持的；无法确认标 **UNKNOWN**。`--today` 未定，事件计数与「有/无输出」取决于 fixture 实际日期与 `--today` 的交点——凡依赖此交点者标 UNKNOWN 并在“依赖”列注明。现有 fixture：`list305.html`（页1）、`list_p2.html`（页2）、15 detail。

| # | 测试目的 | 输入/fixture | 调用入口 | 预期 outcome | 预期 discovery_status | 预期事件数 | NDJSON 预期 | replay 预期 | SQLite 预期 | 需断言字段 |
|---|---|---|---|---|---|---|---|---|---|---|
| **T1** | 正常有输出：全链收尾+投影 | 2 列表页 + 若干详情（日期 ≥ today） | `run_szso --offline` | `ok_with_output` | 路线甲：**UNKNOWN**；路线乙：按终止（empty→UNKNOWN） | **UNKNOWN**（取决于 fixtures 实际 upcoming 数；rakhlin 一页即 3 session，见 `test_rakhlin_splits_into_three_events`） | 1 run_meta `ok_with_output` + N 条 event 行，events_emitted=N | status=`complete`，corrupt=0 | query_eligible=1；observations=N；events 投影=N'（≥1） | run_meta.outcome；events_emitted==实际成功 append；events_projected>0 |
| **T2** | 正常无输出（全 past/空） | 详情日期全部 < today，或列表无 upcoming | `run_szso --offline` | `ok_zero` | 路线甲：UNKNOWN | **0** | run_meta `ok_zero`，events_emitted=0 | complete，corrupt=0 | query_eligible=1；observations=0；events 投影=0 | outcome==ok_zero；events_emitted==0；events_projected==0 |
| **T3** | 触顶（cap_reached） | 构造 max_pages+1=11 个列表页（页 1..10 均有有效行+对应可 upcoming 详情，页 11 触发） | `run_szso --offline --max-pages 10` | `crawl` 正常返回有事件 → **`ok_with_output`**；`crawl` 正常返回无事件 → **`ok_zero`**（不得仅因 cap_reached 用 `partial_failure`） | 路线甲：**UNKNOWN**；路线乙：**PARTIAL** | UNKNOWN（≥0） | run_meta `ok_with_output`（若有事件）/`ok_zero`；page_errors=0 | complete | query_eligible=1；已发现 Event 保留投影 | discovery_status（路线甲==UNKNOWN，**不写 PARTIAL**；路线乙==PARTIAL）；outcome∈{ok_with_output,ok_zero}；page_errors==0 |
| **T4** | 中途页错 break | 第 N 个列表页（N≤10）fetch 抛 `SZSOError` | `run_szso --offline`（fetcher 对页 N 抛异常） | `crawl` 正常返回有事件 → **`ok_with_output`**；`crawl` 正常返回无事件 → **`ok_zero`**（不得仅因 page_error_break 用 `partial_failure`） | 路线甲：**UNKNOWN**；路线乙：**PARTIAL** | UNKNOWN（≥0） | run_meta `ok_with_output`/`ok_zero`；**page_errors**：路线乙=1，路线甲=**0/UNKNOWN**（b 被吞） | complete | query_eligible=1；已发现 Event 保留 | discovery（路线甲==UNKNOWN，**不写 PARTIAL**；路线乙==PARTIAL）；outcome∈{ok_with_output,ok_zero}；page_errors |
| **T5** | 空页自然停（empty_page_end） | 页 1、2 有内容，页 3 为空（`list_p3.html` 空） | `run_szso --offline` | `ok_with_output` 或 `ok_zero`（视事件）；**绝非 full_failure** | 路线甲/乙：**UNKNOWN**（empty_page_end，**非 COMPLETE**） | UNKNOWN | run_meta（ok_*）；page_errors=0 | complete | query_eligible=1 | discovery==UNKNOWN（**不得 COMPLETE**）；outcome∈{ok_with_output,ok_zero} |
| **T6** | 采集失败（无 append） | 首页列表 URL 无 fixture → fetcher 抛 `KeyError`/`SZSOError` | `run_szso --offline` | **State A `full_failure`，追加 0**（用 `finish` 收尾） | FAILED | **0** | run_meta `full_failure`，events_emitted=0，page_errors≥1 | **complete**（State A `finish` 有 run_meta；**full_failure ≠ replay incomplete**） | query_eligible=1（**仅为投影资格**，非采集成功；0 observation → events 投影 0） | outcome==full_failure；events_emitted==0；observations==0；**replay.status==complete（非 incomplete）**；**query_eligible==1 不代表采集成功** |
| **T7** | Event/detail 构建失败（无隔离） | 某 detail 详情字节对 parse/build 抛异常 | `run_szso --offline` | **crawl 整体抛 → `full_failure`，追加 0**（R2-1） | 不适用（运行在 collect 中断） | **0**（先前 Event 内部丢失） | run_meta `full_failure`（若 State A 处理）；**不得 partial_failure** | **complete**（State A `finish` 有 run_meta；若 proceed）且无 event 行；**full_failure ≠ replay incomplete** | query_eligible=1（**仅为投影资格**，非采集成功；0 observation → events 投影 0） | outcome==full_failure；events_emitted==0；不得出现 partial_failure；observations==0；query_eligible==1 不代表采集成功 |
| **T8** | append 中途失败 | 详情使 ≥2 Event；monkeypatch 第 2 次 append 抛 `OSError` | `run_szso --offline --out <独立测试 SQLite>`（本 run 用独立空 DB，不与其它库混用） | **State B `abort_close`** | 不适用（运行被中断） | 已写 N=1（计数） | **无 run_meta**（abort） | **incomplete**（status!=complete） | **独立的该测试 SQLite**：本次 run 的 1 条已写 observation **不进入 events 投影**（query_eligible=0 → 该 run 无投影）；**不断言整个 DB 为空**（独立空库下该 run 贡献 0，可核 `crawl_runs` 无完成行 / `events` 无本 run event_id） | replay.status!=complete；query_eligible==0（仅本 run）；本 run observation 不投影（按 run 的 query_eligible 过滤，不断言全库空）；已写 observation 保留在 NDJSON |
| **T9** | rebuild 失败 | 输出路径不可写（如指向不存在/只读目录） | `run_szso --offline --out <bad>` | 收尾已 `finish`（不重复、不受影响；rebuild 单独报错、不回溯收尾） | （随 T1-T8 定） | （随场景） | run_meta 已写（收尾先完成） | complete | **核对 rebuild 失败前后目标 DB 状态**：若目标 DB 已存在，比对失败前 vs 失败后（表/行数不变）；若目标是新建路径，失败后不存在或为空（temp 清理、无 os.replace 替换） | rebuild 返回错误；`events_projected`/表内容与尝试前一致；目标 DB 未因失败而部分写入 |
| **T10** | replay/NDJSON 完整性 | 一个成功 run 的 NDJSON | `replay()`（或 `run_szso` 内部） | （随场景） | （随场景） | 与 T1 一致 | 权威 NDJSON 不被 rebuild 覆盖 | 单次 replay：run_id 可复现、无 corrupt；**重放幂等性（两次 replay 计数一致）若无两次重放证据则标 UNKNOWN/待验证** | 与源 NDJSON 计数一致 | 单次：replay().run_id 复现；corrupted_lines==0；observations/events_projected 与 NDJSON 一致。**幂等性断言需两次 replay 并比对 counts（第二次==第一次），未实现/未执行两轮前标 UNKNOWN** |

### 5.1 T1–T10 可执行性结论

- **可直接执行**：T1、T2、T5、T6、T7、T8、T9、T10（依赖链 fixture 齐备；discovery 断言在路线甲/乙下均明确）。
- **需额外 fixture**：T3 需构造到页 10 有内容（现有仅 2 列表页 + 15 详情，`max_pages=10` 触顶需 >10 页或有 10 页行；可复用同一列表页字节作多页，或注明构造）；T4 需为某页注入 `SZSOError`（离线 fetcher 可控）。
- **路线甲/乙下 T3/T4 的 outcome 与 discovery**：`crawl` 正常返回时——有事件 → `ok_with_output`、无事件 → `ok_zero`；**不得因 cap_reached/page_error_break 用 `partial_failure`**。`partial_failure` **不是** Discovery PARTIAL 的同义词，也不因运行级确证 discovery=PARTIAL 而可达：即便路线乙确证 cap_reached/page_error_break，只要 crawl 正常返回，仍按事件结果用 `ok_with_output` / `ok_zero`；它只是未来具备逐条异常隔离、能保留部分成功结果并继续处理时的扩展语义（M3 不实现、不测试、不启用）。路线甲下 discovery 状态位恒 **UNKNOWN**；路线乙下 T3/T4 可写 **PARTIAL**，但该 PARTIAL 只描述发现不完整、不改变 outcome。
- **无法可靠断言 discovery_status 的**：任何「确证这一轮是 cap_reached/page_error_break」的断言**在路线甲下不可执行**（只能断言 UNKNOWN/非 COMPLETE）；需路线乙才可断言具体终止。<b>这是 T3/T4 在证据层面的唯一不确定性（仅影响 discovery 标签，不影响 ok_with_output/ok_zero 的 outcome）。</b>
- **no 虚构**：所有「事件数」标 UNKNOWN 者皆因依赖 `--today` 与 fixture 日期，未虚构具体数字。

---

## 6. 七项待决问题核查（原报告 §10）

| # | 原报告问题 | 是否真需负责人决定 | 是否已被 M2 冻结设计确定 | 可否作默认实施约定 | 是否影响文件白名单 |
|---|---|---|---|---|---|
| 1 | 来源侧诊断路线（路线甲 vs 乙；M2 NEEDS_DECISION-3） | **是**——路线乙需改 `szso.py`，涉及是否破坏冻结/回归 | **否**，M2 只保留为 NEEDS_DECISION-3（未定） | 可变通：先路线甲，把路线乙留后；但**是否授权改 szso.py** 必须负责人定 | **是**：路线乙会把 `sources/szso.py` 加入白名单；路线甲不加 |
| 2 | `run_source` 共享骨架时机 | **是/否均可**——M2 R2-4 已定「保持独立、第二来源后再抽」 | **是**（R2-4 已冻结） | 可作为默认：独立 `run_szso.py`，不抽共享 | 否（不影响白名单，行为已定） |
| 3 | `empty_page_end → UNKNOWN` 作可交付口径 | 名义上需确认，实为 **M2 R2-2 已冻结** | **是**（R2-2） | 可作为默认照做 | 否 |
| 4 | 是否不做逐条构建隔离 | **是**（影响 M3 行为边界）但建议按默认 | **否**（M2 仅标为设计目标/现状无隔离） | 建议默认不做（保持最小），但若要改变边界由负责人定 | **否**（两种都不改 szso 业务逻辑；若做隔离则改 leyou 类似，非 SZSO） |
| 5 | `--today` 语义/取值 | **是**——决定 T1/T2 边界与事件数 | **否** | 建议沿用 `run_szyyt` 的 `--today YYYY-MM-DD` | 否 |
| 6 | audit 目录/DB 路径约定 | **是**（每次运行路径需定，M2 §8.2 建议每源每批独立） | 部分（§8.2 建议） | 建议每源每批独立目录 + 由负责人定本次目标路径 | 属编排，不在 szso/run 白名单 |
| 7 | 是否冻结 M3 报告/结论 | **是**（M3 验收/冻结时机待授权） | 否（M3 未冻结） | 非默认项，需授权 | 否 |

**真正需要负责人决定的**（不能仅靠默认）：**#1（是否授权改 `szso.py` 做来源侧诊断）** 是最关键的一项；其次 **#6（实际目标路径）** 与 **#5（--today 具体值）** 需定值但可选默认。**#2、#3 已被冻结设计确定**（可作默认照做）；#4 建议默认不做但边界由负责人认可；#7 是流程授权。

---

## 7. 事实、推断、设计建议的区分

- **代码事实（可验证）**：§2 全部行号与行为、§4.1 的 crawl 异常传播、`audit_log` append/finish/abort_close（`audit_log.py:129-194`）、`sqlite_store` query_eligible/投影（`sqlite_store.py:178-179,253-261`）、run_szyyt 三状态分支（`run_szyyt.py:166-179`）。
- **测试证据**：§原报告 §2（51+14 测试、16 fixtures）——本次未重跑，为既有文件计量。
- **M2 冻结设计**：`M2_MULTI_SOURCE_RUNTIME_DESIGN.md` §4.2/§6/§9 三状态与 discovery 语义（已冻结）。
- **推断**：T1/T2 事件数、T3/T4 discovery_status 的目标值在给定 `--today` 与路线下——标 UNKNOWN/依赖注明。
- **设计建议**：§3（路线比较）、§4.3（T8 断言设计）、§5 断言字段——**未实现**。

---

## 8. 尚无法确认的问题

1. **具体 `--today` 定值未定** → T1/T2 的确切事件数、（若干详情是否判 upcoming）无法确认。
2. **路线甲/乙未选** → T3/T4 的 discovery_status 是否能断言到具体终止，尚无法确认（取决于 #1 决定）。
3. **现有 detail fixtures 的实际演出日期清单**：本材料未逐一解析 15 个详情页日期；哪些在 `--today` 之后可产出事件，需 M3 实施时以 `--today` 实测确认（现状标 UNKNOWN，不虚构）。
4. **关键发现完整性证据缺失**：即使走路线乙能取得「终止原因」，`empty_page_end → UNKNOWN` 的权威分页契约（总页数/游标）**仍不存在**——「是否已穷尽权威全集」本身无法从现有来源证明（M2 R2-2 已接受该局限）。

---

## 9. 交付信息

### 9.1 文件清单与哈希

**原始 M3-S0 报告（未修改）：**
- 路径：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md`
- SHA-256：`74f1d2cacdc8ca045944e79bdd2cd97186e23f0b0516621830ef70bafdb08317`
- 字节数 / 行数：20011 / 231
- 本核验实测当前 SHA 与已报告值**一致**（无差异）。

**本补充材料（新增）：**
- 路径：`C:\Users\98593\Documents\Chordins\chordin_event_crawler\M3_S0_R1_REVIEW_EVIDENCE.md`
- SHA-256：由交付报告另行实测（正文不自指）
- 字节数 / 行数：由交付报告另行实测

**实际只读检查的文件清单：**
1. `sources/szso.py`（`szso.py:72,79-87,97,101-109,760-762,776-799,802-836,839-853,863-874`）
2. `scripts/run_szyyt.py`（`45-50,76-77,166-194`）
3. `pipeline/audit_log.py`（`129-194,197-227`）
4. `pipeline/sqlite_store.py`（`155-179,253-261`）
5. `scripts/rebuild_sqlite.py`
6. `tests/test_szso_adapter.py`（`test_discovery_status_is_partial`/`test_discover_skips_metadata_offline` 等；计量 51 测试）
7. `tests/test_phase2_s5_szso_program.py`（14 测试）
8. `fixtures/szso/`（16 文件清单）
9. `M2_MULTI_SOURCE_RUNTIME_DESIGN.md`（§4.2 等）
10. `M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md`（全文 231 行）

### 9.2 本次修改文件清单

- **仅新增 1 个文件**：`M3_S0_R1_REVIEW_EVIDENCE.md`（本材料）。
- **未修改**：原始 M3-S0 报告、`szso.py`、`run_szyyt.py`、`audit_log.py`、`sqlite_store.py`、`rebuild_sqlite.py`、测试、fixture、M2 冻结设计、M1 报告、任何冻结记录。**未修改任何生产代码/测试/fixture。**

### 9.3 合规声明

**本任务未运行 pytest；未访问网络；未执行真实采集；未执行 Runtime；未创建/覆盖 NDJSON/SQLite；未新增 `run_szso.py`；未实施路线甲或路线乙；未改变 M2 冻结设计；未自行宣布 M3-S0 PASS；未自行授权 M3 实施。** 仅做只读 `Read`/`Grep`/`wc`/`sha256sum` 与哈希核验。
