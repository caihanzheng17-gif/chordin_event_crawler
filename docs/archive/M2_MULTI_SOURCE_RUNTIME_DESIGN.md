# M2 — 多来源 Runtime 最小统一设计（只设计，不实现）

**任务：** Chordins M2 — 基于 M1 已确认的代码证据，为多来源接入设计一个**最小**统一 Runtime 方案。
**日期：** 2026-11-12
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**设计基线报告：** `M1_MULTI_SOURCE_RUNTIME_ADAPTABILITY_READONLY.md`
**M1 最终 SHA-256：** `5fd158cb611cc0b457d52651c5a57777e9ea8c0cf375f0cec6362d309267e0ae`

> 本阶段**只设计**。不修改生产代码、测试、fixture、配置、数据库、GSA 报告、M1 报告或任何冻结记录；不运行 pytest；不访问网络；不生成/覆盖 NDJSON/SQLite；不实现 Runtime / adapter；不提前冻结本设计。
> 报告中所有结论均以磁盘代码证据为依据，标证据行号；无法由证据确定的标记 `UNKNOWN` / `NEEDS_DECISION`，不猜测。

---

## 1. 设计结论摘要（TL;DR）

1. **统一层不重写、不调用各来源的业务逻辑，只在外层做一个「来源适配约定 + 运行结果结构」，再映射到现有 `audit_log` 三状态 + `sqlite_store.rebuild` 骨架。**（约束 6、7；M1 §5 结论 B）
2. **统一只假定一个东西：每个来源能产出一个「运行结果结构」`RunOutput`，其中含 `events: List[Event]` 与一组来源报告的状态位。** 不假定都有 `crawl()`、不假定相同 fetcher、不假定 HTML fixture、不假定固定 CITY/CANONICAL_VENUE。（M2-A）
3. **`audit_log` 的 outcome 词汇是固定四元组 `{ok_with_output, ok_zero, partial_failure, full_failure}`（`audit_log.py:31`），本设计不扩容、不重定义该状态机。** 来源侧的「发现完整性 / 阶段降级」不塞进 outcome，而是放在 RunOutput 的来源级状态位，由**适配层**翻译成最接近的 audit outcome。（M2-B/C/D）
4. **关键证据发现：`query_eligible` 只取决于「run_meta 存在 + corrupted_lines==0」释放的 `status=="complete"`，与 outcome 字段值无关**（`sqlite_store.py:178-179`、`audit_log.py:259` 的 replay status 只看 meta 有无）。因此 `finish("partial_failure", …)` 的 PARTIAL 运行**允许 query_eligible=1，已发现的 Event 允许进入 NDJSON 与 SQLite 投影**——只需用 `finish`（而非 `abort_close`）正常收尾。（M2-B）**且 `query_eligible` 仅表示日志/投影资格，不代表采集完整成功，不代表推荐资格，不代表事件可推荐；`full_failure` 在完整 `finish` 后也可能 `query_eligible=1`（但 0 observation → 0 事件投影）**。`RunOutcome.query_eligible` 类型为 **`Optional[bool]`（R2-3）**：仅在有明确 per-run 证据时填 `True`/`False`，无法确认时为 `None`（=UNKNOWN），不虚拟接口；不得把 SQLite 投影级别状态直接推断为单次运行状态（见 §3.1、§4.3）。
5. **`abort_close` 只用于「append_event 已失败」一类不可安全 `finish` 的技术中断**（约束 5、M1 §3.2 State B 语义），不得用于表达 PARTIAL / 降级——那些用 `finish(partial_failure, …)`。（M2-B/C/D）
6. **来源级状态位是本次设计的唯一新抽象**，且是适配层返回的**数据**（不是新状态机）：`discovery: COMPLETE | PARTIAL | FAILED | UNKNOWN`、`detail: DISCOVERY_ONLY | UNKNOWN | FULL | DEGRADED`（另加 `NOT_APPLICABLE` 表示无 detail 阶段的来源，如 szso）、`event_build: OK | PARTIAL_FAILURE | FAILED`。**R2-2：`discovery` 的 `UNKNOWN` 用于区分「终止原因」与「发现完整性」**——`cap_reached`/`page_error_break` 为 PARTIAL，`empty_page_end` 在无权威分页契约证据前为 UNKNOWN，不得仅凭空页停止输出 COMPLETE（见 §4.2、§9-2）。**R2-5：`detail` 四态判定**——未启用=DISCOVERY_ONLY、已注入但无有效 enrichment 证据=UNKNOWN、所有实际调用均成功且均有有效证据=FULL、任一实际调用已确认失败=DEGRADED（部分成功/部分失败必须为 DEGRADED，不得标 FULL；正常 `None` 返回≠异常，但无有效证据不得标 FULL；**不得仅因传入 bridge 即标 FULL**）。它不触碰 `audit_log` 状态机，只用于选 outcome 与写诊断。（M2-B/C）
7. **离线与真实运行必须走同一套适配层与收尾逻辑**；离线输入由每来源自行提供（szyyt=HTML、szso=列表+详情 HTML、leyou=JSON page + 可选 detail bridge），不统一 fixture 格式、不把来源特有解析塞进通用层。（M2-E）
8. **多来源隔离天然成立**：`audit_log.start(source=…)` 已按 `_safe_prefix(source)` 生成 `<source>-<run_id>.ndjson`（`audit_log.py:197-227`），`sqlite_store.rebuild` 是对目录内全部 `*.ndjson` 的通用投影（`sqlite_store.py:334-356`）——由调用方为每次运行分配独立 audit 目录（每源每批一个），即天然避免覆盖。（M2-F）

---

## 2. M2-A — 来源适配层的最小边界

### 2.1 现状（证据）

| 来源 | 当前入口 | 证据 | 状态位可得出性 |
|---|---|---|---|
| `szyyt` | `crawl(home_html=None, fetcher=fetch, today=None) -> List[Event]` | `szyyt.py:408-419` | 单次首页+详情；无分页。发现完整性默认 COMPLETE；crawl 抛异常即 FAILED。 |
| `szso` | `crawl(fetch_list=None, fetch_detail=None, today=None, max_pages=10) -> List[Event]` | `szso.py:839-853` | `discover` 内部对「列表页 `SZSOError` / 空页」`break`（`szso.py:817-823`），**两类 break 都在内部吞掉，不向调用方抛异常**；`crawl` 黑盒外层的 `try/except SZSOError` **无法捕获**它们 → 现有 fetch seam 不足以区分三种终止（见 §4.2、NEEDS_DECISION-3）。 |
| `leyou_shanghai` | `discover_candidates(...) -> List[RawCandidate]` + `records_to_events(records, today, enrich_detail=None)` | `leyou_shanghai.py:305-350, 389-413` | **无 `crawl()`**；`records_to_events` 内 detail bridge 异常被吞（`:334-337`），**不暴露降级** → 需适配层处理。 |

### 2.2 为何不以 `List[Event]` 为统一返回

`List[Event]` 无法表达三类必须由来源报告的信息：
- **发现完整性**：szso/leyou 都可能「正常返回但不完整」（页面上限 / 分批停）。
- **阶段降级**：leyou detail bridge 未启用或被吞。
- **部分构建失败**：`records_to_events` 逐条建 Event，某条失败不应使整个运行视为 full_failure。

### 2.3 最小来源适配约定（伪接口）

统一层只与「来源适配器」打交道。每个适配器是一个**薄外层包装**，只做「把该来源的入口调用一次、把结果/异常归一为一个结构」，**不修改来源内部业务逻辑**。

```
# 统一层唯一定义的接口形状（约定，非基类/非框架）
def run_source(source_adapter, *, today=None, offline=None) -> RunOutput:
    # source_adapter 由每来源提供；run_source 是「流程约定 + 收尾顺序」的设计层面描述（见 §3.2），
    # 本轮不要求把它实现为独立公共函数/脚本（R2-4）。
```

**每个来源适配器必须提供：**

1. **`source_name`**：稳定的来源字符串（`szyyt` / `szso` / `meet-in-shanghai`），传给 `audit_log.start(source=…)`。
2. **`collect(today, offline) -> CollectResult`**：真实或离线地调用该来源的唯一采集入口，产出 Event 列表与状态位。
3. **`offline_spec`**：指明本来源离线输入如何自取（szyyt=HTML 目录 / szso=列表+详情 HTML / leyou=JSON page + 可选 bridge），见 §7（M2-E）。

**`CollectResult`（来源级状态位的载体，纯数据）：**

```
@dataclass
class CollectResult:
    source_name: str                 # -> audit_log.start(source=...)   【必要】
    events: List[Event]              # 已构建且应写 NDJSON 的 Event     【必要】
    discovery: str                   # COMPLETE | PARTIAL | FAILED | UNKNOWN
                                     #   来源是否发现了「它认为的当前全部」  【必要】
    detail: str                      # DISCOVERY_ONLY | UNKNOWN | FULL | DEGRADED | NOT_APPLICABLE
                                     #   leyou bridge 状态（四态口径见 §5.2-3）；无 detail 阶段来源
                                     #   （如 szso）恒 NOT_APPLICABLE 【必要】
    event_build: str                 # OK | PARTIAL_FAILURE | FAILED     【必要】
    page_errors: int                 # -> audit_log.finish(page_errors=) 【必要】
    diagnostics: dict[str, str]      # 自由诊断字段（非受控）             【可选】
```

**每个字段的必要性：**
- `source_name`：`audit_log.start` 与 NDJSON 文件名前缀的来源键（`audit_log.py:197-227`）。缺它无法建 run。
- `events`：唯一进入 `append_event` 与 SQLite 投影的数据。缺它无法产出运行证据。
- `discovery`：szso（页面上限/中途断）与 leyou（分批停）都须用它在 `finish` 时选择 `partial_failure` 而非 `ok_*`，避免把「部分发现」误判成完整成功。
- `detail`：leyou「bridge 未启用 / 已启用但不可观察 / 成功 / 降级」在 `events` 上看不出差别，须显式携带，供 outcome 与诊断使用（四态口径见 §5.2-3；**无独立证据一律不臆断 FULL/DEGRADED**）。
- `event_build`：区分「整体成功-部分缺（PARTIAL_FAILURE）」与「构建阶段彻底失败（FAILED）」。**注意：现状 leyou `records_to_events` 无逐条隔离，任一条 `build_event` 异常即整体中止并丢弃先前 Event**（§5.1 阶段③、§5.2-4），因此 `PARTIAL_FAILURE` 仅在来源侧隔离落地后才可达；落地前据实标 `FAILED`（若整体抛异常）或 `OK`（全部成功）。`discovery` 的 szso 取值在来源侧诊断落地前据实标 `UNKNOWN`（§4.2、NEEDS_DECISION-3）。**对本轮（R2-1）：当前 leyou 构建异常不在函数内产生任何返回给 collect 的 Event**（先前已构建 Event 在 `records_to_events` 内部被丢弃），故 collect 阶段抛异常时 `cr.events` 为空、外层无 Event 可 `append_event`，本次运行须映射为 `full_failure`（追加 0），不得描述为已保留部分 Event 的 `partial_failure`；`partial_failure` 只是未来逐条构建隔离落地、并确实保留部分成功结果后的目标语义。
- `page_errors`：直接落到 `finish(…, page_errors=…)`（`audit_log.py:164-188`）。
- `diagnostics`：来源侧想记录而 Event/audit 无 slot 的观察（如 szso 是否触达页面上限、leyou 每阶段抓取数与 bridge 调用数），写入运行诊断（可选，不进 schema）。

### 2.4 三来源适配器的具体包装（伪代码，仅设计形状）

```
# szyyt：极薄。现有 crawl 即可；无 detail 阶段 → detail=NOT_APPLICABLE
def szyyt_collect(today, offline):
    events = szyyt.crawl(home_html=offline.home, fetcher=offline.fetcher,
                         today=today) if offline else szyyt.crawl(today=today)
    return CollectResult("szyyt", events, "COMPLETE", "NOT_APPLICABLE", "OK", 0)

# szso：现有 discover 内部吞掉「列表页 SZSOError / 空页」两类 break（szso.py:817-823），
# 外层 try/except SZSOError 无法捕获它们（fetch seam 抛的 SZSOError 已被 discover 吃掉）。
# 因此仅凭现有 crawl/discover 接口【无法】区分三态（页上限 / 页错 break / 空页自然停）。
# 设计【不实现】；以下仅示意外层包装的形态，并明确其依赖一个【最小来源侧诊断】输出终止原因
#（见 NEEDS_DECISION-3；来源侧诊断未落地前，本段标记 UNKNOWN，不伪造页计数）。
def szso_collect(today, offline):
    list_fetch = offline.list_fetch if offline else None
    detail_fetch = offline.detail_fetch if offline else None
    # 依赖来源侧新增诊断（UNKNOWN until NEEDS_DECISION-3 resolved）：
    #   discover 需返回：实际翻页数 + 终止原因 = "cap_reached" | "page_error_break" |
    #                    "empty_page_end"
    reason = "UNKNOWN"              # 无法从现有接口得出；不作为事实断言
    items = list(szso.discover(fetch=list_fetch, today=today,
                               max_pages=szso.MAX_DISCOVERY_PAGES))
    # R2-2：终止原因与发现完整性是两个概念，不得混用。
    #  - cap_reached       → discovery=PARTIAL（触达页面上限 = 部分发现）
    #  - page_error_break  → discovery=PARTIAL（中途页错 = 部分发现）
    #  - empty_page_end    → discovery=UNKNOWN（仅证明发现流程因空页停止，不能证明空页是权威
    #                        的「已穷尽全部演出」信号；在没有权威分页契约证据前不得标 COMPLETE）
    # 即：不得仅凭「空页停止」就输出 COMPLETE。
    discovery = ("PARTIAL" if reason in ("cap_reached", "page_error_break")
                 else "UNKNOWN")    # 含 empty_page_end：空页停 ≠ 发现完整
    page_errors = 1 if reason == "page_error_break" else 0
    events = _build_detail_events(items, detail_fetch)   # 详情阶段单独处理
    detail = "NOT_APPLICABLE"
    event_build = "OK"
    return CollectResult("szso", events, discovery, detail, event_build, page_errors)

# leyou：衔接 discover_candidates + records_to_events，语义改动尽量小
def leyou_collect(today, offline, bridge_mode="opt-in"):
    phase1_failed = False
    try:
        records = leyou.discover_candidates(site_code="cn", search_key="音乐会",
                                            max_pages=offline.max_pages,
                                            size=offline.size)
    except leyou.LeyouShanghaiError:
        phase1_failed = True
        records = []
    # detail bridge：默认 opt-in；调用方决定是否注入 offline.enrich_detail
    # 四态口径（R2-5，§5.2-3）：未传入=DISCOVERY_ONLY；已传入但无有效 enrichment 证据=UNKNOWN；
    # 所有实际调用均成功且均有有效证据=FULL；任一实际调用已确认失败=DEGRADED（部分成功/部分失败
    # 必须为 DEGRADED）。不因「传入 bridge」就标 FULL。
    bridge_injected = (bridge_mode == "opt-in" and offline
                       and offline.enrich_detail is not None)
    detail = "DISCOVERY_ONLY"
    if bridge_injected:
        # records_to_events 吞 bridge 异常（:334-337）→ 未加封装统计前结果不可观察
        more = offline.detail_evidence            # 适配层可注入的独立证据（见 NEEDS_DECISION-5）
        detail = ("FULL" if more == "success" else
                  ("DEGRADED" if more == "degraded" else "UNKNOWN"))
    events = leyou.records_to_events(records, today=today,
                                     enrich_detail=(offline.enrich_detail if offline else None))
    # 注：records_to_events 无逐条构建失败隔离（§5.2-4）——若其中任一条 build_event 抛异常，
    # 本调用整体抛异常、先前 Event 丢弃；event_build 据此如实标 OK 或 FAILED，
    # PARTIAL_FAILURE 仅当来源侧隔离落地后才可达（设计目标，非现状）。
    event_build = "OK"                        # 若上面调用抛异常则外层按 FAILED/State 处理
    return CollectResult("meet-in-shanghai", events,
                         ("FAILED" if phase1_failed else "COMPLETE"),
                         detail, event_build, page_errors=(1 if phase1_failed else 0))
```

---

## 3. 运行结果结构与三状态收尾骨架（M2-A 延伸）

### 3.1 运行结果结构（统一层产出的最终运行证据）

统一层把 `CollectResult` + audit 结果合并为一个**一次性报告结构**（仅用于日志/CLI，非持久 schema）：

```
@dataclass
class RunOutcome:
    run_id: str
    ndjson_path: Path
    source_name: str
    events_written: int          # 实际成功 append 计数（State C 诚实值）
    audit_outcome: str           # ok_with_output | ok_zero | partial_failure | full_failure
    terminated: str              # FINISHED | ABORTED（abort_close 后为 ABORTED）
    query_eligible: Optional[bool]  # 见下文「语义」；True/False 仅在有明确 per-run 证据时填写，
                                 #   无法确认时为 None（对应 UNKNOWN）。不得把 SQLite 投影级别的
                                 #   状态直接推断为单次运行状态。
    rebuild: RebuildResult       # sqlite_store.rebuild 的结果
```

**`query_eligible` 语义（M2-R2 明确口径）：**
- **类型为 `Optional[bool]`**：`True` / `False` 仅在有明确 per-run 证据时填写；无法确认时为 `None`（即 UNKNOWN）。
- **表示「日志/投影资格」**：该 run 的 observation 是否被允许进入 SQLite `events` 投影表。**不**表示「采集完整成功」，
  **不**表示「Event 满足推荐资格」（推荐资格由 `recommend.is_recommendable` 在投影期单独判定，`sqlite_store.py:155-157`，与 query_eligible 无关）。
  **它只描述该 run 的日志/投影查询资格，不代表运行成功，也不代表事件可推荐。**
- **不得把 SQLite 投影级别状态直接推断为单次运行状态**：`query_eligible` 是**该 run 自身**的日志/投影资格，不承载「本次运行在来源侧是否完整成功/可推荐」的语义；后者由 `outcome`、来源级状态位（`discovery`/`detail`/`event_build`）与投影期 `recommend.is_recommendable` 分别承载。
- **`full_failure` 在完整 `finish` 后也可能 `query_eligible=1`**：因 `query_eligible = 1 if (status=="complete" and corrupted_lines==0)`（`sqlite_store.py:178-179`），
  `finish("full_failure", …)` 仍有完整 run_meta → status=`complete` → query_eligible=1；但该 run `events_emitted=0`、无 observations → **无任何 Event 投影**（`_project_events` 只投影 `query_eligible=1` 且 `event_id 非 NULL` 的 observation，`sqlite_store.py:253-261`，观测行为 0 则投影 0）。
- **字段来源**：`query_eligible` 应来自**实际 rebuild** 落库后的 `crawl_runs.query_eligible`。**但现有 `RebuildResult` 不提供逐 run 的 query_eligible**（`sqlite_store.py:128-136` 仅 `runs_rebuilt/observations/events_projected/files_skipped/warnings`）。
  → 若统一层要在 `RunOutcome` 里如实填逐 run query_eligible，需**从重建后的 DB 读 `crawl_runs.query_eligible`**（新增一次查询）或另行计算；否则该字段填 `None`（UNKNOWN），**不虚构接口**（M2-R2 point 3）。此为 NEEDS_DECISION 项。

### 3.2 通用收尾骨架（`run_source` 的设计边界）

> **R2-4 边界声明：** 本节的 `run_source` 是**一种设计层面的流程约定**，规定「start → collect → append → finish → rebuild」的统一顺序与语义，**不是本轮必须创建的公共函数或脚本**。第一阶段只要求 **SZSO 集成切片**具备上述最小完整流程；是否把该流程抽取为共享函数/脚本，**等第二个来源接入后**再根据真实出现的重复代码决定。**不新增抽象层，不要求本轮重构 `run_szyyt.py`。** 下文伪代码仅为把约定写清，供各来源切片对齐，而非交付物清单。

```
def run_source(adapter, *, today, offline, audit_dir, out_db) -> RunOutcome:
    # 1) start：先落 header + fsync（audit_log.py:197-227 顺序）
    run_id, handle = audit_log.start(source=adapter.source_name, ...)

    # 2) collect
    cr = adapter.collect(today, offline)          # 可能抛异常

    # 3) append（State C 诚实计数）
    events_written = 0
    for e in cr.events:
        handle.append_event(e, now)               # 失败 -> 捕获 -> State B
        events_written += 1

    # 4) outcome 选择（见 §6 映射表）
    outcome = _choose_outcome(cr, events_written)
    handle.finish(outcome, events_written, cr.page_errors, now)

    # 5) rebuild
    result = sqlite_store.rebuild(audit_dir, out_db)
```

### 3.3 异常分层（决定 finish 还是 abort_close）

- **collect 阶段抛来源异常**：若 `handle.events_recorded==0` 且无任何 Event 被 append → 仿 run_szyyt State A，可 `finish("full_failure", 0, page_errors≥0, now)`（`run_szyyt.py:166-174`）。
- **append_event 阶段抛 OSError** → **必须 `abort_close()`（State B）**（约束 5、`run_szyyt.py:176-179`），已写 observation 保留但不投影。
- **rebuild 阶段失败** → 收尾已完成（run_meta 已写）；rebuild 单独返回错误，不回溯收尾（`run_szyyt.py:189-194`、`sqlite_store.py:T15` 破坏目标不动）。

---

## 4. M2-B — 运行状态与发现完整性（重点：szso PARTIAL）

### 4.1 必须区分的四维

| 维度 | 载体 | 说明 |
|---|---|---|
| 1. 技术失败 | collect 异常 / append OSError | 决定 finish vs abort_close |
| 2. 发现完整性 | `CollectResult.discovery` | COMPLETE / PARTIAL / FAILED / UNKNOWN |
| 3. 阶段降级 | `CollectResult.detail` | leyou bridge 相关（§5） |
| 4. 可否进入投影 | 收尾方式（finish→query_eligible） | 见 §4.3 |

### 4.2 szso 三种发现终止（证据 `szso.py:815-836`）

`discover` 的 for 循环在三种情形停下：
- **a. 正常达到页面上限**：`range(1, MAX_DISCOVERY_PAGES+1)` 跑完（`szso.py:815`），未 `break`。→ `discovery=PARTIAL`（架构上 `DISCOVERY_STATUS="PARTIAL"`，`szso.py:79`），但**不是失败**。
- **b. 列表页请求失败静默 break**：`except SZSOError: break`（`szso.py:819-820`）。→ `discovery=PARTIAL` + `page_errors≥1`；**不得记为完整成功**。
- **c. 空页 break**（自然档案末尾）：`if not rows: break`（`szso.py:823`）。→ 这是**终止原因 = `empty_page_end`**，**不作为发现完整性证据**；在取得权威分页契约证据前，`discovery=UNKNOWN`，**不得仅凭空页停止就输出 COMPLETE**（R2-2）。

> **R2-2：终止原因 ≠ 发现完整性。** `empty_page_end`/`cap_reached`/`page_error_break` 都是**发现循环为什么停下来**的终止原因，不是「已发现全部演出」的完整性结论。空页可能只是服务端瞬时返回空列表、分页契约未证明「上一页即最后一页」、或有其它未感知的分页偏移；仅凭「翻到空页就停」**无法证明**已穷尽权威全集。因此在没有权威分页契约（如明确的总页数/游标合同）佐证之前，`empty_page_end` 的 completeness 一律标 `UNKNOWN`；`cap_reached` 标 `PARTIAL`；`page_error_break` 标 `PARTIAL`。此映射在 §2.4、§4.2、§7.2、§9 保持一致。

**关键点（修正 M2-R1）**：现有 `crawl()`/`discover()` **把 a/b/c 三类终止全部吞掉、统一正常返回**：
- `crawl()`（`szso.py:839-853`）黑盒只返回 `List[Event]`，不暴露终止原因；
- 即便适配层**单独调 `discover`**（`szso.py:802-836`），外层 `try/except SZSOError` **也捕获不到 b**——因为 `except SZSOError: break`（`:819-820`）在 `discover` **内部**就把异常吃掉并 `break`，异常从不向调用方传播（仅当 `parse_list_page`（`:821`，位于 try 之外）抛 `SZSOError` 才会向外传播）；
- **现有 fetch seam（`_http_get`，`szso.py:863-874`）不足以仅凭返回值区分 a/b/c**：它只保证「请求失败会抛 `SZSOError`」，但该异常被 `discover` 吞掉，`discover` 返回的 `List[DiscoveredItem]` **不带页号**，无法判定「翻满 10 页」还是「第 N 页 break」。

**结论**：要可靠区分 a/b/c，现有接口**不足**，需要一个**最小来源侧诊断**（`discover` 需额外返回「实际翻页数 + 终止原因 = cap_reached | page_error_break | empty_page_end」，或在返回结构/异常上暴露）。此为**最小来源侧诊断需求，本阶段不实现**，列为 NEEDS_DECISION-3；在诊断落地前，szso 的 `discovery` 状态位标 `UNKNOWN`，不猜测（见 §2.4）。「外层包装」因此不是「改 crawl」也不足以独立解决——它对来源侧存在一个小的只读/诊断依赖，须负责人批准。

### 4.3 已发现 Event 可否写 NDJSON / query_eligible（证据）

- **已发现且未失败的 Event（含 PARTIAL 运行中的）允许写 NDJSON**：只要 `append_event` 未失败，逐条写入，之后用 `finish(...)` 收尾。
- **`query_eligible` 判定依据（`sqlite_store.py:178-179`）**：

```
query_eligible = 1 if (audit_status == "complete" and r["corrupted_lines"] == 0) else 0
# audit_status 来自 replay().status（audit_log.py:259）：有 run_meta 即 "complete"
```

- 故 `finish("partial_failure", n, page_errors, ...)` 写出的 run_meta → replay status=`complete`、无 corruption → **query_eligible=1**。
- 结论（M2-B 直接回答）：
  - **PARTIAL 发现 ≠ full_success**：outcome 用 `partial_failure`（语义上「发现/产出不完整」，非全失败）。
  - **PARTIAL 发现也不 = full_failure**：用 `finish`（有完整 run_meta）而非 `abort_close`，`query_eligible` 允许为真，已发现 Event 正常进入 SQLite 投影。
  - **只有 append_event 失败 / run 被 abort_close 才令 query_eligible=0**（无 run_meta → `incomplete`）。

**`query_eligible` 语义澄清（R2-3）：**
- 仅表示**日志/投影资格**（该 run 观测能否进入 SQLite `events` 投影），**不代表采集完整成功**，**不代表 Event 满足推荐资格**（推荐资格由投影期 `recommend.is_recommendable` 判定，`sqlite_store.py:155-157`）。
- **`full_failure` 在完整 `finish` 后也可能 `query_eligible=1`**：`finish("full_failure", n, page_errors, …)` 有完整 run_meta → status=`complete` + 无 corruption → query_eligible=1；但 n=0 时无 observations → `_project_events` 投影 0 条（`sqlite_store.py:253-261` 只投影 query_eligible=1 且 event_id 非 NULL 的观测行）。
- **字段须来自实际 rebuild**：现有 `RebuildResult`（`sqlite_store.py:128-136`）**不提供**逐 run query_eligible → 需从重建后 DB 读 `crawl_runs.query_eligible` 或另行计算；读取不到时填 `None`（=UNKNOWN），不虚构接口（R2-3；`RunOutcome.query_eligible` 为 `Optional[bool]`，详见 §3.1 说明）。

`partial_failure` 一词在此承载「部分发现」语义是**借用现有 outcome 词汇**，不扩容状态机；其精确含义在 M2 记录里澄清（NEEDS_DECISION-4 请负责人确认是否需另立更细的分类，当前不新增）。

---

## 5. M2-C — leyou 三阶段状态

### 5.1 三阶段与各自失败语义（证据）

| 阶段 | 函数 | 失败表现 | 证据 |
|---|---|---|---|
| ① JSON 网络抓取 | `fetch_page` / `discover_candidates` | 抛 `LeyouShanghaiError`（`fetch_page` 内 raise，`:385`；`discover_candidates:389-413` 不捕获） | **属于整个 Runtime 抓取失败**：阶段 ① 失败时无 records，表现为 collect 异常 → State A `full_failure`（尚无 Event）。 |
| ② detail bridge 增强 | `enrich_detail`（`records_to_events` 参数 `:308`） | **异常被吞降级**：`except Exception: detail=None`（`:334-337`） | **既不 = 整个 Runtime 失败，也不 = 完整成功**。当前 `records_to_events` 无法把「降级」告知调用方。 |
| ③ Event 构建 | `records_to_events` 逐条 `build_event`（`:341`）+ `_record_to_candidates`（`:338`）+ `_is_past_event_date`（`:342`）+ `apply_lifecycle`（`:348`） | 某条 record 构建异常 → **异常向上传播、整个 `records_to_events` 中止** | **无逐条失败隔离**：`build_event`/`_record_to_candidates`/`_is_past_event_date`/`apply_lifecycle` 均**不在**任何 per-record try/except 内（全函数唯一 try/except 只包 `enrich_detail`，`:333-337`）。一条 record 抛异常即中止整个函数，**之前已构建的 Event 全部丢失、不返回**。 |

### 5.2 需回答的子问题（M2-C 直接回答）

1. **JSON 抓取失败是否属于整个 Runtime 失败？** → **是**（阶段 ① 失败无 records 可建 Event，collect 抛 `LeyouShanghaiError` → State A `full_failure`）。离线时由适配层的 `phase1_failed` 捕获并 `finish("full_failure", 0, 1, …)`。
2. **detail bridge 未启用时如何标记？** → `CollectResult.detail="DISCOVERY_ONLY"`（bridge 未传入，`records_to_events` 走纯 Discovery 路径）；outcome 仍可为 `ok_with_output`（有 Event），诊断里标注「Discovery-only / 未启用 bridge」。
3. **detail bridge 的四态判定（M2-R2 明确口径）**，`CollectResult.detail` 取值严格限于 `DISCOVERY_ONLY | UNKNOWN | FULL | DEGRADED`（另有无 detail 阶段的 `NOT_APPLICABLE`）。判定规则：
   - `DISCOVERY_ONLY`：**bridge 未启用（未注入）**。「未启用」与「已启用但不可观察」是不同的态，**不得混淆**。
   - `UNKNOWN`：**bridge 已注入，但没有足够证据证明产生了有效 enrichment**——因 `records_to_events` 把 bridge 异常吞掉（`:334-337`），`enrich_detail` 是否命中 / 是否降级**不可观察**。**这是「已启用但无法确认」的正确默认态**。
   - `FULL`：**仅当所有实际调用均成功、且均具备有效 enrichment 证据**（如适配层在注入 bridge 时另行计数「每次调用都有成功返回的有效 enrichment」，或离线测试对已知记录能核对 enrich 字段）。**不得仅因 bridge 被注入就判定 FULL；也不得因单次 `None` 返回而定性为完整**——正常 `None` 返回并不自动等于异常，但若没有有效 enrichment 证据，也不能据此判定 `FULL`。
   - `DEGRADED`：**任一实际调用出现已确认失败**（如 bridge 封装内记录「异常被吞」的计数 > 0）。**部分成功、部分失败必须为 `DEGRADED`**，不能因存在成功记录就标 `FULL`。无任何已确认失败的独立证据时**不得**臆断 DEGRADED。
   - **默认**：若走路线 X（不改 leyou，见下），且无任何独立证据，则「bridge 已传入」一律标 `detail=UNKNOWN`（而不是 DISCOVERY_ONLY，也不是 FULL）。
   **两条可选路线（悉听负责人裁决，NEEDS_DECISION-5）：**
   - 路线 X（最小，不碰 leyou）：适配层在**注入 bridge 的外层封装**里自行统计「bridge 调用数 / 非 None 返回数」，从而获得「FULL / DEGRADED / UNKNOWN」的独立证据；无封装注入时维持「bridge 未启用→DISCOVERY_ONLY」。此路线**不修改 leyou 来源代码**。
   - 路线 Y（需一处极小改）：让 leyou 的 `records_to_events` bridge 调用位置可选**返回/暴露「是否发生降级」**的记号（不动 Event 语义、不动状态机，仅加一个诊断通道）。若负责人不允许改 leyou，则取路线 X。
   - **本设计默认路线 X（约束 7：不改来源业务语义）**，并把 `detail` 按 §5.2-3 上式标 UNKNOWN（无独立证据时）。NEEDS_DECISION-5 决定是否允许路线 Y。
4. **Event 构建失败时已构建 Event 如何处理？** → **现状不支持部分失败隔离（设计限制）**：`records_to_events`（`leyou_shanghai.py:305-350`）对 `build_event`（`:341`）等**无 per-record try/except**，任何一条 record 的 `build_event` 异常都会**向上传播、中止整个函数**，`events` 列表里之前已构建的 Event **全部丢弃、不返回**（调用方的 `events = records_to_events(...)` 赋值不会完成）。因此：
   - 配置层面**不能**把「已构建 Event 可留存」当已支持假设——它不成立；
   - 若要在 leyou 侧做到部分失败隔离（成功 Event 继续返回、失败条跳过），**需要一处来源侧改动**（逐条 try/except 并收集已构建 Event / 记诊断），此为 NEEDS_DECISION（见决策表新增项），当前标记为**设计限制 / UNKNOWN**，不得假设已支持；
   - 在隔离落地前，`event_build` 对 leyou 场景的有效取值只有 `OK`（全部成功）或 `FAILED`（任一条失败→整个调用抛异常）；`PARTIAL_FAILURE` 视为「需来源侧改动后才可达」，属设计目标而非现状。

   > **R2-1 明确映射：** 按当前执行顺序（collect → append），当 `records_to_events` 因某条 record 构建异常而**整体抛异常**时：
   > 1. collect 阶段发生 Event 构建异常；
   > 2. `records_to_events` 中止、`events` 赋值不完成 → collect 无法返回完整 `CollectResult`（`cr.events` 为空）；
   > 3. 外层**没有 Event 可供 `append_event()`**（append 循环在 collect 之后才执行，此处根本不会跑到）；
   > 4. 本次运行映射为 **`full_failure`，追加事件数为 0**。
   > 因此**不得将当前构建异常描述为已追加部分 Event 的 `partial_failure`**——部分 Event 在 `records_to_events` 内部已被丢弃、从未返回给外层。`partial_failure` 仅在未来引入逐条构建隔离、且确实保留部分成功结果后才是可达的目标语义；当前实现不支持部分 Event 保留，不得暗示已支持。
5. **是否允许 Discovery-only Event 进 NDJSON/SQLite？** → **允许**。leyou 的 Event 是合法 `Event`（经 build_event 校验 + lifecycle，`leyou_shanghai.py:341-348`），只是 program/performers 缺省 → 多为 NEEDS_CHECK，符合 M1 §2.3 结论。写 NDJSON 无损；SQLite 投影照常。
6. **detail bridge 默认路径还是 opt-in？** → **保持 opt-in**（证据：`records_to_events` 默认 `enrich_detail=None`，`:308`；docstring「Default None preserves the Discovery-only behavior」）。本设计不在统一层强改默认。是否把「需 detail bridge」设为 leyou 统一路径属产品决策（NEEDS_DECISION-6），当前保持现状。

---

## 6. M2-D — audit_log 三状态映射表

**outcome 词汇固定**：`ok_with_output | ok_zero | partial_failure | full_failure`（`audit_log.py:31`）。`abort_close` 只用于不可安全 `finish` 的技术中断。

| # | 场景 | CollectResult 态 | audit 收尾 | outcome | query_eligible（rebuild 后） | 备注 |
|---|---|---|---|---|---|---|
| 1 | 正常完整运行且**有** Event | discovery=COMPLETE, events>0, build=OK | `finish` | `ok_with_output` | 1 | 有 run_meta→complete |
| 2 | 正常完整运行但**无** Event（空档案/全被过滤） | discovery=COMPLETE, events==0, build=OK | `finish` | `ok_zero` | 1 | 合法空产出行 |
| 3 | 来源明确报告 **PARTIAL**（有 Event） | discovery=PARTIAL, events>0 | `finish` | `partial_failure` | **1** | 有 run_meta→complete；借用 outcome 表达部分发现（§4.3） |
| 4 | 分页提前中断但**已有 Event**（szso 页错 break） | discovery=PARTIAL, page_errors≥1, events>0 | `finish` | `partial_failure` | 1 | 不得 abort_close（有 Event） |
| 5 | **JSON 网络抓取失败**（leyou 阶段①）且无 Event | discovery=FAILED, events==0 | `finish` | `full_failure` | 1（但 0 event rows）| 仿 run_szyyt State A（`run_szyyt.py:166-174`） |
| 6a | **detail bridge 结果非 FULL**但 Event 构建成功（未启用 / UNKNOWN / 降级） | discovery=COMPLETE, detail∈{DISCOVERY_ONLY, UNKNOWN, DEGRADED}, events>0 | `finish` | `ok_with_output` | 1 | detail 态是「增强完整度」非运行成败；outcome 不受其影响，诊断标 detail 态（四态口径见 §5.2-3）。**非 FULL 不自动推断为 full_failure**——只要 Event 构建成功且有产出，outcome 仍为 `ok_with_output`（C1） |
| 6b | **detail bridge 结果为 FULL**（有独立有效 enrichment 证据）且 Event 构建成功 | discovery=COMPLETE, detail=FULL, events>0 | `finish` | `ok_with_output` | 1 | **FULL 仅在所有实际调用均成功、且均具备独立有效 enrichment 证据时成立**（四态口径见 §5.2-3）；**不得仅因 bridge 注入即判 FULL，也不得因 detail=FULL 就推断事件可推荐**——「可推荐」由投影期 `recommend.is_recommendable` 单独判定，与 detail 无关（C1） |
| 7a | **Event 构建失败（现状，无逐条隔离）** | collect 抛异常 `events=[]` | `finish` | **`full_failure`（追加 0）** | 1（0 event rows）| **R2-1**：`records_to_events` 一条 `build_event` 抛异常即整体中止、先前 Event 内部丢弃不返回（§5.2-4）→ collect 无法返回完整 `CollectResult`、外层无 Event 可 append → 映射 `full_failure`。**不得标 `partial_failure`**、不得描述为已保留部分 Event |
| 7b | **Event 构建部分失败（目标态，隔离落地后）** | event_build=PARTIAL_FAILURE, events≥0 | `finish` | `partial_failure`（若有任何成功 append）；`full_failure`（若 0 append）| 1/1 | **设计目标，非现状**：仅在来源侧逐条隔离落地、确实保留部分成功结果后才可达（§5.2-4）；落地前如实按 7a 处理 |
| 8 | **append_event 失败**（OSError） | — | **`abort_close`** | （无 run_meta）| **0** | State B 强制（约束 5、`run_szyyt.py:176-179`） |
| 9 | **SQLite rebuild 失败** | 收尾已完成后 rebuild 抛错 | 收尾已 `finish`；rebuild 返回错误 | 已定（前表）| 不适用（rebuild 单独报错）| rebuild 不回溯收尾（`run_szyyt.py:189-194`）；目标不动（`sqlite_store.py:T15`） |

**原则（M2-D 直接回答）：**
> **R2-3 注记：** 上表 `query_eligible` 列给出的是**实际 rebuild 后落库的 `crawl_runs.query_eligible` 的期望值（0/1）**——它是该 run 被投影的**证据事实**。而 `RunOutcome.query_eligible` 字段类型是 `Optional[bool]`（未能在重建后读到该值时填 `None`=UNKNOWN，见 §3.1）；两者不冲突：表列是底层证据，`RunOutcome` 字段是对该证据的显式携带，读取不到时如实填 `None`，不虚构。
- **允许 `finish`**：1–7b 全部（有完整 run_meta 或合法全失败零 append）；7a（构建异常 → `full_failure` 追加 0）同样允许 `finish`，因 `finish("full_failure", 0, …)` 仍产生完整 run_meta（R2-1）。
- **必须 `abort_close`**：仅 #8（append 阶段技术失败）及「collect/append 阶段出现不可恢复异常且已写入部分 observation」的 State B（含 State B 的多种变体）。
- **不扩容/不重定义** audit_log 状态机；`partial_failure` 复用现有词汇表达「部分发现/部分构建」，其细义在 M2 记录（NEEDS_DECISION-4）。若负责人认为 `partial_failure` 不足以区分「发现不完整」与「构建部分失败」、又拒绝扩容 audit_log，则**明确列为设计限制**：来源级细粒度仅能活在 RunOutput/诊断层，不进 `run_meta.outcome`。

### 6.1 现有接口表达能力不足的明确清单（设计限制）

- `run_meta` 只有 `outcome/events_emitted/page_errors` 三字段（`audit_log.py:164-188`），**无法单靠它区分**「PARTIAL|COMPLETE」与「FULL|DISCOVERY_ONLY|DEGRADED」。→ 这些是来源级状态位，须由统一层从 `CollectResult` 读到诊断（RunOutput / CLI 打印），不写进 run_meta。
- `abort_close` 无任何元数据（`audit_log.py:190-194`），abort 的原因无法在 NDJSON 里记录（本来就该如此——replay 只见 incomplete）。abort 原因靠 CLI 打印。

---

## 7. M2-E — 离线输入约定

### 7.1 每来源自行提供离线输入（不统一 fixture 格式）

| 来源 | 离线输入 | 注入点 | 证据 |
|---|---|---|---|
| `szyyt` | HTML 首页 `homepage.html` + `show_<id>.html` 详情；URL 规则 `…/performance/{name}` | `_load_offline` 返回 `(home_html, fetcher)`（`run_szyyt.py:61-79`） | 已存在，直接复用 |
| `szso` | 列表页 HTML（分页 `infolist…pid=305&curPage=N`）+ 详情页 HTML（`infodetail…id=…`） | 注入 `fetch_list=f(list_path->html)`、`fetch_detail=f(detail_url->html)` 两个 callable | `szso.py:839-853` 双 fetcher seam |
| `leyou` | JSON page records（可选多页）+ 可选 detail bridge | 注入 `records`（或 `fetch_page` 替换）+ `enrich_detail` callable | `leyou_shanghai.py:305-350, 389-413` |

**约定：**
- 每个来源适配器的 `offline_spec` 自描述所需输入形态；统一层**不解析**任何来源特有 file 格式，只把 `offline` 对象透传给适配器的 `collect`。
- 不强制统一目录名 / 文件名 / 扩展名（szyyt=HTML、leyou=JSON、szso=列表+详情 HTML）。
- **离线与真实运行走同一套 `run_source` 骨架与收尾逻辑**——唯一差别是 `collect(offline=…)` 注入的输入源，收尾（start/append/finish/rebuild）完全相同。

### 7.2 最小离线 E2E 验证矩阵（定位：为 §8 验收矩阵提供种子输入）

| 场景 | 提供输入 | 断言 |
|---|---|---|
| szyyt 完整 | 2+ 条 `show_*.html` fixture + homepage | 1 run，outcome=`ok_with_output`，SQLite observations=2-3 |
| szso 空页自然结束 | 若干列表页 + 对应详情页，最后为空页 | 无 page_errors；**来源侧诊断=empty_page_end → 仅为终止原因，discovery=UNKNOWN**（R2-2：空页停≠发现完整，无权威分页契约证据不得标 COMPLETE；依赖 NEEDS_DECISION-3；未落地前亦 UNKNOWN，不臆断） |
| szso 触及最大页数 | 让 discover 触达页面上限（构造 10 页） | **来源侧诊断=cap_reached → discovery=PARTIAL**，outcome=`partial_failure`，query_eligible=1 |
| szso 页错 break | 中间某列表页注入 `SZSOError` | **来源侧诊断=page_error_break → page_errors≥1、discovery=PARTIAL**，不 abort |
| leyou Discovery-only | JSON records，无 bridge | outcome=`ok_with_output`，detail=`DISCOVERY_ONLY` |
| leyou bridge 成功（有独立证据） | records + 正常 bridge + 适配层证据=match | **detail=FULL**（仅当独立证据成立，非「传入即 FULL」）|
| leyou bridge 降级（有独立证据） | bridge 抛异常 + 适配层证据=degraded | detail=`DEGRADED`（有证据）或 `UNKNOWN`（无证据，见 NEEDS_DECISION-5）|
| leyou Event 构建失败（现状：无逐条隔离） | 某 record 触发 build 异常 | **`records_to_events` 整体抛异常、先前 Event 丢弃**；据实标 `FAILED`（若整体抛），`PARTIAL_FAILURE` 是需来源侧隔离后达成的设计目标（§5.2-4），非现状 |
| append_event 失败 | 磁盘写失败注入 | **abort_close**，query_eligible=0 |
| rebuild 失败 | 输出路径不可写 | rebuild 报错，目标不动（收尾后独立操作） |

---

## 8. M2-F — 运行产物与多来源隔离

### 8.1 现有多来源能力（证据）

- **`source_name` 传入 audit_log**：`audit_log.start(source=szyyt.SOURCE_NAME, …)`（`run_szyyt.py:126`）。`_safe_prefix(source)` 把 `source` 清洗为安全文件名前缀（`audit_log.py:40-67`），`szso`→`szso-…ndjson`、`meet-in-shanghai`→`meet-in-shanghai-…ndjson`。
- **不同来源 NDJSON 区分**：文件名 `<safe-prefix>-<run_id>.ndjson`（`audit_log.py:206`），run_id 为 uuid；不同来源天然不同前缀。
- **SQLite rebuild 仍通用**：`sqlite_store.rebuild(audit_dir, out_db)` 枚举目录内全部 `*.ndjson`（`sqlite_store.py:335`），逐文件 `replay` → 三表投影，不依赖来源名（source 只作为 `crawl_runs.source` 列，`:165`/`:193`）。**多个来源的 NDJSON 放同一 audit 目录，一次 rebuild 即可统一投影。**
- **避免覆盖**：由于每个 run 一个独立 `<prefix>-<run_id>.ndjson`（O_EXCL，`audit_log.py:207-210`）且 run_id 每次 uuid 全新，同目录内多来源/multi-run 文件不会互相覆盖。
- **单来源失败隔离**：rebuild 按文件逐个 `replay`+`_insert_*`；一个文件 run_id=None 只 `continue` 并记 warning，不影响其他文件（`sqlite_store.py:338-351`）。同一批次中一个来源的 collect/append 失败只影响该 run 的 NDJSON 与查询资格，不阻断其他来源（收尾在 `run_source` 内按 run 独立完成）。

### 8.2 需由调用方落实的编排约定（证据之外，设计建议）

- **每次运行一个独立 audit 目录**：M1 已确认 szso/leyou 无存档运行时，建议「每源每批一个专属 audit 目录」（如 `_runtime/<source>/<batch>/`），避免在多源共享目录时混淆「一次 rebuild 到底覆盖哪些来源」。这是**编排层**约定，不属于 `audit_log`/`sqlite_store` 改动。
- 若负责人希望「单目录多来源 + 一次 rebuild」，也是**受支持**的（§8.1 已证明通用），但单来源失败不会污染其他来源（`sqlite_store.py:338-351` 逐文件容错）。两种目录策略皆可在 M2 记录（NEEDS_DECISION-7），不阻塞设计。
- **真实性声明**：当前目录布局（`.phase2_s3_run_*`/`.phase2_s6_run_*`）是 szyyt 单源存档名，未预设多源并发/批次；本设计**不假定**现有目录已支持多源，以上为「新增编排即支持」的接口级能力，非既有目录事实。

---

## 9. 10 项离线 E2E 验收矩阵

> 本阶段**不执行**。每项给测试目标、输入状态、预期 NDJSON/run_meta/SQLite 行为。
> **§6↔§9 对应关系**：#1→§6-1、#2→§6-1、#3→§6-3、#4→§6-4、#5→§6-6a、#6→§6-6b、#7→§6-6a、#8→§6-7a、#9→§6-8、#10→§6-9。
> **说明**：#10（SQLite rebuild 失败）是**收尾（close）之后的独立操作**，不参与 audit outcome 选择（§6-9「不适用」）——NDJSON 收尾已完成并 `finish`，rebuild 的成败不影响已落盘的 audit 证据，仅决定 SQLite 投影是否完成。

| # | §6 对应 | 场景 | 目标 | 输入状态 | 预期 NDJSON/run_meta（及来源级状态位） | 预期 SQLite |
|---|---|---|---|---|---|---|
| 1 | §6-1 | szyyt 完整成功 | 验证基准链不回归 | szyyt offline，多详情 fixture | 1 run_meta `ok_with_output`，events_emitted=N>0；discovery=COMPLETE | observations=N，query_eligible=1，events 投影 ≥1 |
| 2 | §6-1（变体） | szso **空页自然结束**（本轮翻完档案） | 验证空页停止**只是终止原因、不等于发现完整**（R2-2） | 列表页最后为空页，未触达 `MAX_DISCOVERY_PAGES` | run_meta `ok_with_output`，page_errors=0；**discovery=UNKNOWN**（来源侧诊断=empty_page_end；无权威分页契约证据，不得标 COMPLETE） | query_eligible=1 |
| 3 | §6-3 | szso **触及最大页数** → PARTIAL | 验证页上限 = 部分发现（非完整、非失败） | 构造 10 页全部有内容，触达 `MAX_DISCOVERY_PAGES=10` | run_meta `partial_failure`，events>0；**discovery=PARTIAL**（cap_reached） | **query_eligible=1**，Events 投影正常 |
| 4 | §6-4 | szso 列表页**中途失败** break | 页错 break 不误判完整 | 中间某列表页注入 `SZSOError` | run_meta `partial_failure`，page_errors≥1；**discovery=PARTIAL**（page_error_break） | query_eligible=1，已发现 Event 保留 |
| 5 | §6-6a | leyou **Discovery-only**（bridge 未启用） | 无 bridge 的合法产出行 | JSON records，`enrich_detail=None` | run_meta `ok_with_output`；**detail=DISCOVERY_ONLY** | query_eligible=1 |
| 6 | §6-6b | leyou detail bridge **成功（有独立证据）** | bridge 增强生效 | records + 正常 bridge + 适配层证据=match | run_meta `ok_with_output`；**detail=FULL**（仅当所有实际调用均成功、且均有独立有效 enrichment 证据，非「传入即 FULL」） | observations 含 enrich 字段 |
| 7 | §6-6a | leyou detail bridge **降级（有独立证据）** | 校验不误判完整/全败 | bridge 抛异常 + 适配层证据=degraded | run_meta `ok_with_output`；**detail=DEGRADED**（证据成立）或 `UNKNOWN`（无证据，见 NEEDS_DECISION-5） | query_eligible=1 |
| 8 | §6-7a | leyou Event **构建失败** | 校验现状：**无逐条隔离 → full_failure** | 某 record 触发 `build_event` 异常 | **现状（R2-1）**：`records_to_events` 整体抛异常、在函数内部丢弃先前已构建 Event、不返回 → collect 无法返回完整 `CollectResult`、外层无 Event 可 append → 本次运行**确定性映射为 `full_failure`、追加事件数 0**。**不假定有任何 Event 已被 append、不得标 `partial_failure`**；不假设有部分失败隔离（设计限制，§5.2-4）。`partial_failure` 仅在未来逐条隔离落地（§6-7b）后才可达 | query_eligible=1（full_failure 且 0 observation → 0 Event 投影）|
| 9 | §6-8 | **append_event 失败** | State B 强制 | 磁盘写失败注入 | **无 run_meta**（abort_close），replay=incomplete | query_eligible=**0**，已写 observation 不投影 |
| 10 | §6-9 | **SQLite rebuild 失败**（收尾后独立操作） | rebuild 不回溯收尾 | 输出路径不可写 | 收尾已 `finish`（不重复、不受 rebuild 影响）；rebuild 单独报错 | rebuild 报错，目标 SQLite 保持原样（temp 清理，`sqlite_store.py:T15/T16`） |

---

## 10. 尚未解决的问题与需负责人批准的决策

| # | 决策/缺口 | 性质 | 我的建议（默认） | 证据/理由 |
|---|---|---|---|---|
| 1 | 增加一个 `CollectResult`（来源级状态位结构） | 新抽象（数据，非框架/非基类） | **同意** —— 这是本次唯一新抽象，是「薄外层适配」而非「通用爬虫框架」 | M1 §5 结论 B；不扩展 audit_log 状态机即需来源级状态位 |
| 2 | 统一层是否引入 `run_source(source_adapter, …)` 骨架 | 设计约定（R2-4） | **本轮不引入独立的公共函数/脚本**：`run_source` 只是「start→collect→append→finish→rebuild」的**设计层面流程约定**（§3.2），供配置切片对齐。第一阶段只要求 **SZSO 集成切片具备最小完整流程**（可先派生在 `run_<source>.py` 内各自复用 audit+rebuild）；是否把重复部分抽取为共享函数，**等第二个来源接入后**再根据真实重复代码决定。不新增抽象层，不要求本轮重构 `run_szyyt.py` | 约束 7「不建通用框架」优先；最薄；见 §3.2 边界声明 |
| 3 | szso「页数/是否触顶/终止原因」的来源侧诊断 | 需设计再定（**最小来源侧诊断需求，本阶段不实现**） | 现有 fetch seam **不足**：`discover` 内部 `except SZSOError: break`（`szso.py:819-820`）与「空页 break」（`:822-823`）都在内部吞掉、异常不向调用方传播，返回 `List[DiscoveredItem]` 不带页号 → 外层封装**无法**仅凭返回值区分 a/b/c。需请负责人批准一个**最小来源侧诊断**：让 `discover` 额外暴露「实际翻页数 + 终止原因 = cap_reached \| page_error_break \| empty_page_end」（或等价只读增强）。诊断落地前，szso `discovery` 状态位标 `UNKNOWN`。**R2-2：终止原因与发现完整性分离**——even 在诊断落地后，`cap_reached`→PARTIAL、`page_error_break`→PARTIAL、`empty_page_end`→UNKNOWN（无权威分页契约证据不得标 COMPLETE） | `szso.py:815-836`（两类内部 break）、`:863-874`（fetch seam 只保证抛 SZSOError，被吞）；`crawl:839-853` 不暴露；§4.2 |
| 4 | `partial_failure` 词汇表达「部分发现/部分构建」的采纳 | 需负责人确认 | 采纳 §6 映射（复用现有 outcome，不扩容状态机）；细粒度只进 RunOutput/诊断 | `audit_log.py:31` 词汇固定；约束 5 |
| 5 | leyou detail bridge **结果的独立证据来源**：路线 X（不改 leyou，适配层封装 bridge 自行统计成功/降级计数→FULL/DEGRADED/UNKNOWN，无封装则 DISCOVERY_ONLY）vs 路线 Y（极小改 leyou 暴露降级记号） | 需负责人裁决 | **默认路线 X**（不改 leyou 来源代码，§5.2-3、§2.4）；四态口径按 R2-5（§5.2-3）固定为 DISCOVERY_ONLY/UNKNOWN/FULL/DEGRADED：未启用=DISCOVERY_ONLY、注入但无有效证据=UNKNOWN、全部调用成功且均有有效证据=FULL、任一已确认失败/部分成功部分失败=DEGRADED，**不得因传入 bridge 即标 FULL**。若允许极小改 leyou 可选路线 Y | `leyou_shanghai.py:334-337` 吞异常（bridge 结果不可观察）；约束 7「不改来源业务语义」 |
| 6 | leyou detail bridge 是否设为统一层默认路径 | 产品决策 | **保持 opt-in**（现状） | `leyou_shanghai.py:308` 默认 None；M1 §2.3 |
| 7 | leyou **Event 构建部分失败隔离**：现状 `records_to_events` 无逐条隔离（一条 `build_event` 异常→整体中止、先前 Event 丢弃），要做到「成功条保留、失败条跳过」需来源侧改动 | 需负责人裁决 | **本设计按现状如实处理（R2-1）**：`records_to_events` 抛异常 → 全函数中止且不返回任何 Event → collect 无法返回完整 `CollectResult`、外层无 Event 可 append → 本次运行**确定性映射为 `full_failure`、追加 0**，**不得标 `partial_failure`**（见 §5.2-4 R2-1 映射、§6-7a）。`PARTIAL_FAILURE`/`partial_failure` 仅在逐条隔离落地、确实保留部分成功结果后才可达（§6-7b）。是否授权对 leyou 做逐条隔离的最小来源侧改动待批 | `leyou_shanghai.py:338-349`（build_event/`_record_to_candidates`/`_is_past_event_date`/`apply_lifecycle` 均无 per-record try/except；唯一 try/except 只包 `enrich_detail` `:333-337`）；§5.1 阶段③、§5.2-4 |
| 8 | 多来源 audit 目录策略：每源每批独立目录 vs 单共享目录 + 一次 rebuild | 编排决策 | **建议每源每批独立目录**先行（szso/leyou 尚无存档运行，先各落独立离线产出）；单目录一次 rebuild 亦受支持 | §8.1-8.2；M1 §5 建议「每源先落一个存档化离线运行产物」 |
| 9 | `RunOutcome.query_eligible` 的来源：现有 `RebuildResult`（`sqlite_store.py:128-136`）不提供逐 run query_eligible | 需设计再定 | 统一层若要如实填，需**从重建后 DB 读 `crawl_runs.query_eligible`**（新增一次查询）或另行计算；否则该字段填 `None`（=UNKNOWN），**不虚构接口**。**类型为 `Optional[bool]`（R2-3）**：`True`/`False` 仅在有明确 per-run 证据时填写，无法确认时为 `None`。是否为统一层新增该读取待批 | §3.1、§4.3；`sqlite_store.py:128-136`、`:178-179` |
| 10 | 本设计是否冻结 | 流程 | **不提前冻结**；待负责人审查、批准后再进入单来源离线 E2E 实施 | 任务 §7「不提前冻结 M2 设计」 |

---

## 11. 交付信息

- **文档完整路径：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\M2_MULTI_SOURCE_RUNTIME_DESIGN.md`
- **文档版本：** M2-R3 最小勘误（在 M2-R2 基础上仅做两处一致性修正，详见 §11 验收自评与 C1/C2 定位：C1 将 §6-6 拆为 §6-6a（非 FULL）/§6-6b（FULL）并修正 §9 #5/#6/#7 及 §6↔§9 对应引用，C2 补全 §4.1 discovery 枚举 UNKNOWN；R2-1 至 R2-5 语义未被改动）
- **文档 SHA-256（磁盘实测）：** 由交付报告单独实测给出（正文不自指，避免自引用使 SHA 值恒不等）
- **字节数 / 行数：** 57152 字节 / 446 行（以磁盘实际文件为准；M2-R1 曾报告 420 行，磁盘实测 R1 恰为 420 行，与旧报告的「42 行」内部记录不符者已按磁盘实际值修正，未为匹配旧报告而人为改行数）
- **本次修改文件清单：** 仅修改目标设计文档 `M2_MULTI_SOURCE_RUNTIME_DESIGN.md` 一个文件。
- **合规声明（M2-R2）：** 本阶段**只修改了目标设计文档** `M2_MULTI_SOURCE_RUNTIME_DESIGN.md`。未修改任何生产代码 / 测试 / fixture / 配置 / 数据库 / NDJSON / SQLite / GSA 报告 / M1 报告 / 任何冻结记录；未运行 pytest；未访问网络、未执行真实采集；未实现 Runtime / adapter；未提前冻结 M2。仅做了若干只读 `Read`/`Grep`（`szso.py`、`leyou_shanghai.py`、`sqlite_store.py`、`audit_log.py`）与只读 SHA/字节/行数核验。

**验收自评：** 本设计满足任务核心约束——最小接口（仅一个数据结构 + 外层包装）；不重写冻结 szyyt；不改 Event schema；不改 Frozen Core；不建插件/配置中心/调度器；不把来源业务逻辑搬进通用层。M2-R2 五项修订全部落实：①R2-1 乐游构建异常（现状）确定性映射 `full_failure`、追加 0，不误述为已保留部分 Event 的 `partial_failure`（§2.3/§5.2-4/§6-7a/§9-8/§10-7）；②R2-2 终止原因与发现完整性分离，`empty_page_end`→UNKNOWN、`cap_reached`→PARTIAL、`page_error_break`→PARTIAL，不得仅凭空页停输出 COMPLETE（§2.4/§4.2/§7.2/§9-2/§10-3）；③R2-3 `RunOutcome.query_eligible` 改 `Optional[bool]`，`None`=UNKNOWN，仅日志/投影资格、不代表运行成功或可推荐（§3.1/§4.3/§6/§10-9）；④R2-4 `run_source` 仅设计层面流程约定，本轮不实现公共函数/脚本，第一阶段只要求 SZSO 集成切片最小完整流程，不新增抽象层、不重构 `run_szyyt.py`（§2.3/§3.2/§10-2）；⑤R2-5 detail 四态判定明确（未启用=DISCOVERY_ONLY、无有效证据=UNKNOWN、全部成功且有证据=FULL、任一已确认失败/部分成功部分失败=DEGRADED、`None`≠异常但无证据不标 FULL、不因注入即 FULL）（§5.2-3/§6-6a/§6-6b/§10-5）。M1 SHA 引用保持权威值 `5fd158cb611cc0b457d52651c5a57777e9ea8c0cf375f0cec6362d309267e0ae`。对无法由证据确定者均标 `UNKNOWN`/`NEEDS_DECISION` 且给出默认路线，不猜测定案。
