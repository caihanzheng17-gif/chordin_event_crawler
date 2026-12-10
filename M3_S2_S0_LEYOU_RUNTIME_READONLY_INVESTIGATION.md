# M3-S2-S0 — 乐游上海 Runtime 接入前只读调查

**任务：** M3-S2-S0 — 将乐游上海（`leyou_shanghai` / `meet-in-shanghai`）评估为 M2 多来源 Runtime 的第二个来源。
**日期：** 2026-11-13
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**基线：** M2 Multi-source Runtime 已冻结（`M2_MULTI_SOURCE_RUNTIME_DESIGN.md`、`M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`）；M3-S1 SZSO Runtime 已冻结（`M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md`）。
**本阶段只读：** 未修改任何代码 / 测试 / fixture / 设计 / 冻结记录；未访问网络；未执行采集；未创建/覆盖 NDJSON / SQLite；未计算哈希。

**最终状态：`READY_FOR_DESIGN`**

---

## 1. 调查结论（TL;DR）

1. **乐游上海可作为第二个 Runtime 来源接入**，且比 SZSO Scale 更简单，因为每一条关键接口证据都已存在（见下）。
2. **仅新增两个文件**即可（`scripts/run_leyou_shanghai.py` + `tests/test_m3_leyou_runtime_e2e.py`）。**不强制修改 `sources/leyou_shanghai.py`**：离线 Discovery 可用 `parse_discovery` + `records_to_events(enrich_detail=...)` 实现，且 `discover_candidates` 的翻页循环可经「脚本/测试侧 monkeypatch `leyou.fetch_page`」离线覆盖，不触碰来源代码。
3. **发现完整性可比 SZSO 更可观测**：乐游 API 返回权威分页契约（`data.pages` / `data.total`，`leyou_shanghai.py:84-85`），`discover_candidates` 据此翻页；跑满 `pages` 页且无异常 → `discovery=COMPLETE` 可成立（与 SZSO 的 `UNKNOWN` 不同）。中途页请求失败向上抛 `LeyouShanghaiError`（`discover_candidates` 不吞）→ `discovery=FAILED`（State A）。触达 `max_pages` 则 `PARTIAL`（`leyou_shanghai.py:403-407`）。
4. **Event 构建无逐条隔离**（`records_to_events` 中 `build_event`/`_record_to_candidates`/`_is_past_event_date`/`apply_lifecycle` 均不在 per-record try/except 内，唯一 try/except 只包 `enrich_detail`，`:333-337`）。任一条构建异常 → 整函数中止、先前 Event 全部丢弃、不返回 → 运行按 M2 R2-1 映射 **`full_failure`（追加 0）**，**不得标 `partial_failure`**（§6-7a）。
5. **detail 四态判定需路线 X（适配层封装统计）**：`records_to_events` 吞掉 bridge 异常（`:333-337`）且无返回统计，运行须在注入的 `enrich_detail` wrapper 外层自行计数「调用数 / 非 None 返回数」→ 得 `FULL / DEGRADED / UNKNOWN / DISCOVERY_ONLY`。不触碰 `audit_log` 状态机。
6. **M2 既有能力可直接复用**：`audit_log.start/append_event/finish/abort_close`、`sqlite_store.rebuild`、`CollectResult` 概念、每源每批独立 audit 目录、三状态收尾（State A/B/C）已在 `run_szso.py` 验证。`run_leyou_shanghai.py` 可作为轻量复制并按 leyou 的注入缝改。

**风险与待决（无阻断项）：** 见 §11。核心是 event-build 无逐条隔离（保持 M2 现状语义即可）、detail 证据来自 wrapper 统计、离线 Discovery 完整性从 fixture 页集合推导。

---

## 2. 乐游上海实际数据链路

真实调用链（依磁盘代码 `chordin_event_crawler/sources/leyou_shanghai.py`）：

```
在线 Discovery:
  discover_candidates(site_code="cn", search_key="音乐会", size=100, max_pages=None, limit=None)   # :389-413
    └─ fetch_page(site_code, site_id, current, size, search_key, timeout)                          # :357-386  [模块级全局，NOT 注入缝]
         ├─ url = BASE_URL + DISCOVERY_PATH + "?" + urlencode(params)                              # :372-375
         ├─ urlopen(...) → 非 200 抛 LeyouShanghaiError；非 LeyouShanghaiError 异常包成 LeyouShanghaiError (:382-385)
         └─ parse_discovery(payload, current, size)  ==  parse_page(...)                            # :353, :79-92
              └─ _require_success(payload)   # code != 200 -> LeyouShanghaiError; data 非 dict -> raise   (:66-76)
                 └─ records / total / pages   # 列表 / int / int   (:84-85)  <-【权威分页契约】
    └─ records_to_candidates(first.records)  /  每页 records_to_candidates(page.records)             # :405, :410
         └─ _record_to_candidates(record)     # 无 title 或 translatorFile -> [] ; 每 dateTimer 日期 1 个候选 (:227-255)
```

```
records → Event:
  records_to_events(records, today, enrich_detail=None)                                              # :305-350
    └─ per record:
         _city_from_record(record)          # address/district 含"上海/Shanghai" -> "上海"，否则 ""   (:210-216, :332)
         detail = enrich_detail(record) if enrich_detail  — 包在 except Exception -> None            (:333-337)【detail 异常被吞】
         for candidate in _record_to_candidates(record):
             if detail: _enrich_candidate(candidate, detail)   # time+price 合并进 raw 字段            (:278-302, :339-340)
             event = build_event(candidate, city=city)          # 无 per-record try/except              (:341)
             if _is_past_event_date(event.event_date, cutoff): continue                               (:342-343)
             apply_lifecycle(event, discovery_title=event.event_name)                                 (:348)
             events.append(event)
    return events
```

```
Detail（可选，通过 enrich_detail 参数注入）:
  wrapper(callable record -> Optional[DetailInfo])   # 由运行方提供
    └─ fetch_detail(record) -> html | None (任何失败返回 None)                                        (:172-196)
    └─ parse_detail(html) -> DetailInfo | None                                                       (:134-169)
         time_map = detail_time_map(时间段/演出时间)   # {YYYY-MM-DD: HH:MM}，仅等长 start==end 段贡献   (:108-131)
         price = 参考价 ; channel = 购票渠道 ; intro = 介绍
    → get_detail(record, fetch, timeout) 便捷包装                                                        (:199-207)
```

要点：
- **无 `crawl()`**：乐游没有「一次入口返回 `List[Event]`」的顶层函数（与 `szso.crawl` / `szyyt.crawl` 不同），运行时需自己在外部把「Discover + records_to_events」编排起来。这正是 M2 §2.1 已记录的差异（`leyou_shanghai.py:305-350, 389-413`）。
- **`discover_candidates` 使用模块级全局 `fetch_page`**（`:401`, `:409`），**没有**像 szso `crawl(fetch_list=, fetch_detail=)` 那样的参数化注入缝。这是唯一需要特别注意的离线接入点（见 §8）。
- `records_to_events` 的 `enrich_detail` **是**参数化注入缝，可离线注入 `parse_detail(html_fixture)`。

---

## 3. Discovery 行为及状态可观测性

### 3.1 JSON 请求与分页
- 单页请求：`fetch_page(site_code="cn", site_id=4, current=N, size=100, search_key="音乐会")`；`size` 校验 1..100，`current>=1`（`:365-370`）。
- 分页：`discover_candidates` 先取第 1 页，读 `first.pages` 作为总页数，`for current in range(2, pages+1)` 翻遍（`:401-412`）。`max_pages` 可截断；`limit` 可提前停。

### 3.2 正常结束 / 空数据 / 网络失败
- **正常结束**：跑满 `pages` 页（包括 `pages=1` 只有第 1 页），返回全部候选。
- **空数据**：`pages=0 → pages=1`（`:402`），只翻第 1 页；若第 1 页 `records==[]`，`records_to_candidates` 返回 `[]` → 返回空列表（非异常）。`parse_page` 对 `records` 非 list 抛 `LeyouShanghaiError`（`:82-83`）。
- **网络失败 / 业务错误**：`fetch_page` 把所有非 `LeyouShanghaiError` 异常统一包成 `LeyouShanghaiError`（`:382-385`）；业务 `code != 200` 抛 `LeyouShanghaiError`（`:66-76`）。**`discover_candidates` 不捕获**（`:389-413` 无 try/except）→ 异常**向上传播**给运行方。即：Discovery 失败是**可观测**的（collect 抛异常）。

### 3.3 是否存在静默吞异常
- Discovery 层（`discover_candidates` / `fetch_page`）：**不吞**，异常如实上抛（这是可观测性的好事）。
- 记录级「静默」：`_record_to_candidates` 对「无 title 或无 translatorFile」的记录返回 `[]`（`:228-230`）——这类损坏/空记录被**静默跳过**，无错误计数。非错误，但意味着「输入 records 数 ≠ 产出候选数」可能发生，且无诊断。运行方不应把「records 数」当「事件数」。
- `records_to_events` 内 `enrich_detail` 的异常被**静默吞掉**（`:333-337`）→ detail 降级不可观察（见 §4）。

### 3.4 能否判断 Discovery 完整性
- **是，比 SZSO 强**。乐游 API 返回 `data.pages` / `data.total`（`:84-85`），是权威分页契约（MyBatis-Plus `current/size/total/pages` 语义，`scripts/leyou_shanghai_fetch.py` 已按其确认 312 条 / 7 页 @ size 50）。`discover_candidates` 按该 `pages` 翻满即**跑完来源声明的全量**。

### 3.5 是否存在部分结果被当作完整结果返回
- **存在一种需注意的情形**：`max_pages` 截断时不抛、不标记，直接返回部分候选（`:403-404`）。运行方若传了 `max_pages` 且触达上限，必须自行判定 `discovery=PARTIAL`（M2 R2-2：`cap_reached → PARTIAL`），否则会把部分结果当完整。
- **另注意**：`limit` 提前停也不标记（`:406-407, :411-412`）——仅用于「取前 N 条」的工具语义，Runtime 不应传 `limit`（否则无法证明完整性）。
- **不适用空页停的 UNKNOWN 问题**：szso 因「空页停≠权威全集」而标 `UNKNOWN`；乐游因有 `pages` 契约，空页不是停止依据（停止依据是翻满 `pages`），所以**不存在 SZSO 式的 empty_page_end→UNKNOWN 困境**。前提是运行方以「已翻满 `data.pages` 且各页无异常」判定 COMPLETE。

**小结**：Discovery 状态可观测性——`COMPLETE`（翻满 pages）/ `PARTIAL`（触 max_pages）/ `FAILED`（中途抛异常）。

---

## 4. Detail Enrichment 行为及成功证据

### 4.1 是否可选
- **是，opt-in**：`records_to_events` 默认 `enrich_detail=None`（`:308`）；docstring 明言「Default None preserves the Discovery-only behavior」（`:326-327`）。running 不注入 bridge 即纯 Discovery。# M2 NEEDS_DECISION-6 保持默认 opt-in。

### 4.2 何时调用详情接口
- 仅在 `records_to_events` 收到非 None 的 `enrich_detail` 时，对**每条 record**调用一次（`:334`）。返回 `DetailInfo`（或 None）。

### 4.3 如何判断详情数据实际补充成功
- 成功证据 = **Event 层面字段落地**：`_enrich_candidate` 把 `DetailInfo.time_map[该日期]` + `price` 合并进 `candidate.raw_date_text`/`raw_price_text`（`:278-302`）→ `build_event` 据 `"YYYY-MM-DD HH:MM"` 生成 `start_time`、`ticket_price`（`:301` 注释）→ 有显式 date+time+venue+title 的可达 `data_status=VERIFIED`（被 `test_leyou_detail_bridge.py` 验证）。
- 即：**「detail 实际成功」= 生成的 Event 出现 `start_time`（与/或 `ticket_price`）**。这是可离线核对的证据。

### 4.4 详情请求失败是否影响 Discovery
- **不影响**：`enrich_detail` 调用包在 `try/except Exception -> None`（`:333-337`），bridge 抛任何异常（网络失败 / 解析异常）都被吸收，`detail=None`，该 record 退回 Discovery-only 路径，事件照常构建。**Discovery 与详情构建绝不因 bridge 失败而中断**（`test_leyou_detail_bridge.py::test_enrichment_exception_falls_back_to_discovery` 验证）。

### 4.5 多条记录中部分详情失败的实际表现
- **每条独立**：一条 record 的 bridge 失败只影响该 record（退回 Discovery-only），不影响其它 record 的 enrich 或构建。
- **但不可观察**：`records_to_events` 把每次 bridge 异常/None 都静默降级，**不对外暴露成功/失败计数**。运行方从 `events` 看不出一条 record 是否本可 enrich 而未 enrich。因此：
  - 纯看 `events` 无法区分「bridge 未启用」「bridge 全部失败降级」「bridge 部分成功」；
  - 要产出 M2 的 detail 四态（§5.2-3）需要**路线 X**：运行方在注入的 `enrich_detail` **wrapper 外层**自行统计「调用次数 / 非 None 返回次数 / 抛异常次数」，据计数判 `FULL / DEGRADED / UNKNOWN`（见 §8 建议）。不修改 leyou 源码（M2 默认路线 X，NEEDS_DECISION-5）。

**严格区分四态（M2 R2-5）：**
| 态 | 条件 |
|---|---|
| `DISCOVERY_ONLY` | bridge 未注入 |
| `UNKNOWN` | bridge 已注入但无有效 enrichment 证据（wrapper 无计数或无法确认） |
| `FULL` | 所有实际调用均成功且均有有效 enrich 证据（wrapper 计数：每次非 None 且影响 Event 字段） |
| `DEGRADED` | 任一实际调用已确认失败（wrapper 捕获异常计数 >0）；部分成功部分失败必须为 DEGRADED |

**不得仅因注入 bridge 即标 FULL。**

---

## 5. Event Construction 的失败语义

针对 `records_to_events()`（`:305-350`）：

1. **逐条构造**：是，for 循环逐 record → 逐 candidate 建 Event。
2. **单条失败是否中断整批**：**是**。`build_event`（`:341`）、`_record_to_candidates`（`:338`）、`_is_past_event_date`（`:342`）、`apply_lifecycle`（`:348`）均不在 per-record try/except 内（全函数唯一 try/except 只包 `enrich_detail`，`:333-337`）。任一条 record 的 `build_event` 抛异常 → **整函数立即中止、向上传播**。
3. **是否有「部分已建、最终抛异常」**：**有**。抛异常瞬间，`events` 局部列表里**之前已构建的 Event 已存在但不会被返回**（函数未走到 `return events`）。调用方 `events = records_to_events(...)` 赋值不完成 → **外部完全拿不到任何部分结果**。
4. **能否区分零输出 / 部分输出 / 整体失败**：
   - **零输出（合法）**：所有 record 被 `_is_past_event_date` 过滤（或 records 为空）→ 正常返回空列表 → `ok_zero`。
   - **整体失败**：任一条构建异常 → 函数抛异常 → 运行方 collect 抛异常 → 按 M2 R2-1 映射 **`full_failure`（追加 0）**。
   - **部分输出**：**现状不可达**。`records_to_events` 本身不支持「成功条保留、失败条跳过」；要支持需来源侧逐条 try/except（M2 NEEDS_DECISION-7 / §6-7b 设计目标），本阶段不实现。

**结论（R2-1，与 M2 §5.2-4 完全一致）**：当前 `records_to_events` 若某条构建异常 → 整函数抛异常、先前 Event 在函数内部被丢弃、不返回任何东西 → collect 无法返回完整 `CollectResult` → 外层无 Event 可 `append_event` → 本次运行**确定性映射 `full_failure`、追加 0**。**不得**描述为已保留部分 Event 的 `partial_failure`。

---

## 6. 与 M2 设计的对应关系

| M2 章节 | 乐游对应结论 |
|---|---|
| §2.1 来源现状 | `leyou_shanghai` 无 `crawl()`；`records_to_events` 吞 detail 异常不暴露降级（`:333-337`）→ 已在 M2 记录，本调查确认 | 
| §2.3 CollectResult | 乐游适配需产 `source_name="meet-in-shanghai"`、`events`、`discovery`、`detail`、`event_build`、`page_errors`、`diagnostics` |
| §2.4 leyou_collect 伪代码 | 可照其实现：Discovery 失败 → `FINISH("full_failure",0,1)`；bridge 未注入 → `DISCOVERY_ONLY`；bridge 注入 + wrapper 证据 → FULL/DEGRADED/UNKNOWN |
| §3.2 run_source 流程 | start → collect → append → finish → rebuild；本阶段仍不抽公共函数（R2-4），`run_leyou_shanghai.py` 内自含 |
| §3.3 异常分层 | collect 抛 `LeyouShanghaiError` → State A；append OSError → State B `abort_close`；rebuild 失败不回溯收尾 |
| §4.2 R2-2 终止原因≠完整性 | 乐游有权威 `pages` 契约 → 无 SZSO 式 empty_page_end 困境；`cap_reached` 仍 `PARTIAL` |
| §5.2-3 detail 四态 | 默认路线 X（不改 leyou，wrapper 计数）；不得仅注入即 FULL |
| §5.2-4 / R2-1 Event 构建失败 | 现状无逐条隔离 → 构建异常 → `full_failure`(追加0)；`partial_failure` 仅隔离落地后可达 |
| §6 映射表 | 全表适用于乐游：#1 ok_with_output、#2 ok_zero、#3/#4 PARTIAL→partial_failure、#5 FAILED→full_failure、#6a/#6b detail 非 FULL/FULL 均 ok_with_output、#7a 构建失败→full_failure、#8 abort_close、#9 rebuild 单独报错 |
| §7 M2-E 离线输入 | leyou 离线输入 = JSON page records（多页）+ 可选 detail bridge（HTML）— 本调查确认 fixtures 已具备（§8） |
| §8 M2-F 多源隔离 | `audit_log.start(source="meet-in-shanghai",…)` → NDJSON 前缀 `meet-in-shanghai-…`；每源每批独立 audit 目录 |
| §9 验收矩阵 #5/#6/#7/#8 | 直接对应乐游离线 E2E（§10） |

**M2 已冻结、本报告不重定义任何状态语义。** 乐游只是把 M2 已设计好的映射实际落地到第二个来源。

---

## 7. 与 M3-S1 SZSO Runtime 的差异

| 维度 | M3-S1 SZSO | M3-S2 乐游（预期） |
|---|---|---|
| 采集入口 | `szso.crawl(fetch_list=, fetch_detail=, today=)` 返回 `List[Event]` | 无 `crawl()`；运行时自组 `discover_candidates` + `records_to_events` |
| Discover 注入缝 | `crawl` 有 `fetch_list` / `fetch_detail` 参数化缝 | `discover_candidates` 用模块级 `fetch_page`（无参数缝）→ 离线需 monkeypatch `leyou.fetch_page`（脚本/测试侧）或直接 `parse_discovery`+串联 records |
| 详情注入缝 | `crawl` 的 `fetch_detail` 参数 | `records_to_events(enrich_detail=...)` 参数 |
| Discovery 完整性 | Route A：**UNKNOWN**（终止原因不可观测） | 可观测：跑满 API `pages` → **COMPLETE**；触 max_pages → PARTIAL；抛异常 → FAILED |
| Event 构建隔离 | `crawl` 内 `_build_detail_events` 逐项（`szso.py:851` 无 per-item guard，detail 缺 → 传播 State A） | `records_to_events` 无逐条隔离（构建异常 → 整函数 abort → full_failure，M2 R2-1） |
| detail 阶段 | `NOT_APPLICABLE`（szso 无 detail） | 四态 `DISCOVERY_ONLY / UNKNOWN / FULL / DEGRADED`（wrapper 证据） |
| event_build | `OK`（或 State A） | `OK` 或 `FAILED`（隔离落地前无 PARTIAL_FAILURE） |
| 离线输入形态 | 列表页 HTML + 详情页 HTML，`_load_offline` 注入 fetcher | JSON `page_N.json` + 详情 HTML，`parse_discovery`/`parse_detail` 注入 |
| 源码修改 | 无（M3-S1 不修改 `szso.py`） | 期望也无（路线 X，不改 `leyou_shanghai.py`） |

**可直接参考 M3-S1 的实现方式**：`run_szso.py` 的 CLI（`--audit-dir/--out/--offline/--fixtures-dir/--today`）、State A/B/C 三状态收尾、in-process rebuild、`test_m3_szso_runtime_e2e.py` 的 T1–T10 结构（ok_with_output / ok_zero / NDJSON 完整性 / State B / State A / rebuild 失败 / determinism）。乐游 E2E 测试可镜像这组骨架，替换输入注入与断言口径（discovery=COMPLETE vs UNKNOWN、detail 四态）。

---

## 8. 最小接入方案（推荐）

### 8.1 不修改 `sources/leyou_shanghai.py`（路线 X，M2 默认）

新增一个轻量入口脚本 + 离线 E2E 测试。核心编排（镜像 M2 §2.4 `leyou_collect` 伪代码 + `run_szso.py` 三状态收尾）：

```
scripts/run_leyou_shanghai.py
  --audit-dir   （该 run 专属空目录）
  --out         （目标 SQLite）
  --offline     （离线：注入 fixture JSON + 可选 detail bridge，无网络）
  --fixtures-dir（默认 chordin_event_crawler/fixtures/leyou_shanghai）
  --today       （YYYY-MM-DD，传给 records_to_events(today=)）
  --search-key  （默认"音乐会"）
  --size / --max-pages（用于在线 Discovery；离线按 fixture 页集合）

main():
  run_id, handle = audit_log.start(source=leyou.SOURCE_NAME, ...)   # SOURCE_NAME="meet-in-shanghai"

  try:
    # Discovery
    if offline:
        # 方案 A（建议）：读 page_N.json → parse_discovery(payload) 逐页 → 串联 records
        #   并记录「已翻页数 == fixtures 声明 pages 数」→ discovery=COMPLETE（权威契约）
        #   （可选：monkeypatch leyou.fetch_page 走 discover_candidates 端点，见 §11 风险3）
    else:
        records = leyou.discover_candidates(site_code="cn", search_key=..., size=..., max_pages=...)
        # 若触 max_pages → discovery=PARTIAL；异常 → 外层 State A

    # Detail bridge（opt-in）：注入 wrapper，并做路线 X 计数
    enrich_wrapper = （运行方提供）：
        try:
            info = leyou.get_detail(record, fetch=<离线 html 源 or 在线 fetch_detail>)
        except Exception:
            errors += 1; info = None                              # records_to_events 本会吞，wrapper 自记
        calls += 1
        if info is not None: successes += 1
        return info
    detail = 据 (calls, successes, errors) 判 DISCOVERY_ONLY/UNKNOWN/FULL/DEGRADED

    events = leyou.records_to_events(records, today=today, enrich_detail=enrich_wrapper or None)

    # append + finish（State C 诚实计数）
    events_written = 0
    for e in events:
        handle.append_event(e, now); events_written += 1
    outcome = ok_with_output if events_written>0 else ok_zero
    handle.finish(outcome, events_written, page_errors, now)

  except Exception as exc:
    # State A（crawl 前失败，无 append）→ finish("full_failure", 0, 1, now)
    #   （若构建异常：records_to_events 抛 → 同 State A 路径，full_failure 追加 0，M2 R2-1）
    # State B（append 中途失败）→ abort_close()（run_szso.py:294-300 同款）

  sqlite_store.rebuild(audit_dir, out_db)   # in-process，失败单独报错不回溯收尾
```

**不修改来源代码的成立性**：
- Discovery 离线：`parse_discovery`/`parse_page` 是纯函数，直接对 `page_N.json` 解析；`records_to_events` 是公开纯函数。走「方式 A」完全离线可测。
- Detail 离线：`records_to_events(enrich_detail=...)` + `parse_detail(html_fixture)` 是既有公开缝；`test_leyou_detail_bridge.py` 已证明无需网络。
- 四态证据：路线 X wrapper 统计即可，不碰来源。

### 8.2 不强制、但可作为待选项的最小来源改动（仅当负责人批准路线 Y）
- `records_to_events` 暴露「bridge 是否降级」的记号（不动 Event 语义 / 不动状态机）。属 NEEDS_DECISION-5 待决，**本阶段不作要求**。

### 8.3 明确不改的范围
- 不改 `sources/leyou_shanghai.py`（除非路线 Y 获批）
- 不改 `scripts/run_szso.py` / `run_szyyt.py`
- 不改 `audit_log.py` / `sqlite_store.py`（Frozen）
- 不改 Event Schema / Frozen Core
- 不建通用 Runtime 框架（M2 R2-4）

---

## 9. 预计新增 / 修改文件清单

**新增（最小，2 个）：**
| 文件 | 内容 |
|---|---|
| `scripts/run_leyou_shanghai.py` | M3-S2 乐游 Runtime 入口；CLI + 三状态收尾 + 路线 X detail 统计 + 离线注入 |
| `chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py` | 离线 E2E（见 §10） |

**可选修改（待负责人裁决，非必选）：**
| 文件 | 条件 |
|---|---|
| `sources/leyou_shanghai.py` | 仅当批准路线 Y（暴露 detail 降级记号）；否则不改 |

**不修改：** 见 §8.3。

**reuse / 依赖（已有，不改）：** `fixtures/leyou_shanghai/page_1..7.json`（312 条 / 7 页）、`fixtures/leyou_shanghai/detail/*.html`（真实详情页）、`sources/leyou_shanghai.py`（`parse_discovery`/`records_to_events`/`parse_detail`/`get_detail`）、`pipeline/audit_log.py`、`pipeline/sqlite_store.py`、`sources/szso.py`（仅在 `run_szso.py` 作为参考不涉及）。

---

## 10. 离线 E2E 测试建议（镜像 M3-S1 T1–T10 骨架）

| # | 场景 | 输入 | 预期（audit outcome / 来源状态位 / SQLite） | M2 §6 / §9 |
|---|---|---|---|---|
| 1 | 正常 Discovery-only 有事件 | `page_1.json`（或子集），`enrich_detail=None` | `ok_with_output`；`discovery=COMPLETE`；`detail=DISCOVERY_ONLY`；query_eligible=1，observations>0 | §6-1 / §9-5 |
| 2 | 正常零事件 | `today` 之后全部被 `_is_past_event_date` 过滤（构造过去日期） | `ok_zero`；query_eligible=1，0 rows | §6-2 |
| 3 | Discovery 完整性可观测 | 跑满 fixture `pages`（MANIFEST 声明 7 页）无异常 | `discovery=COMPLETE`（权威 pages 契约），不是 UNKNOWN | §6-1 |
| 4 | 触达 max_pages | `--max-pages` 截断（有剩余页） | `discovery=PARTIAL`（cap_reached）→ outcome `partial_failure`；query_eligible=1 | §6-3 / §9-3 |
| 5 | Discovery 失败（State A） | 某页 `parse_discovery` 触发 `LeyouShanghaiError`（如 `leyou_error.json`） | `full_failure`，追加 0，run_meta 完整；query_eligible=1（0 rows） | §5(阶段①) / §9-8 variant |
| 6a | detail bridge 成功（有 wrapper 证据） | 真实 record + 对应 `detail/*.html`，wrapper 计数全成功 | `detail=FULL`；Event 出现 `start_time`/`ticket_price`；outcome `ok_with_output` | §6-6b / §9-6 |
| 6b | detail bridge 降级（有 wrapper 证据） | wrapper 对某记录抛异常 | `detail=DEGRADED`；Discovery 路径不受影响；outcome `ok_with_output` | §6-6a / §9-7 |
| 6c | detail bridge 未注入 | `enrich_detail=None` | `detail=DISCOVERY_ONLY`（绝不因注入即 FULL） | §6-6a |
| 7 | Event 构建失败（现状，无逐条隔离） | 构造 record 触发 `build_event` 异常 | `records_to_events` 整体抛 → `full_failure` 追加 0；**不得 `partial_failure`**（M2 R2-1） | §6-7a / §9-8 |
| 8 | append_event 中途失败（State B） | monkeypatch `audit_log._write_all` 第 3 次抛 OSError | `abort_close`，replay=incomplete，query_eligible=0，已写 obs 保留不投影 | §6-8 / §9-9 |
| 9 | SQLite rebuild 失败 | `--out` 指向不可写路径 | 收尾已 `finish`；rebuild 单独报错；目标不动 | §6-9 / §9-10 |
| 10 | NDJSON 完整性 / 确定性 | 单 run 重放 + 两次独立 rebuild | run_id 可复现、corruption=0、三表投影确定性（排除 rebuilt_at） | / §9-10 |

**关键断言差异 vs M3-S1**：discovery 断言为 **COMPLETE/PARTIAL**（非 UNKNOWN）；新增 detail 四态断言；新增「构建失败 → full_failure 非 partial_failure」断言（对齐 M2 R2-1）。

---

## 11. 尚未解决的问题和风险

**无阻断项；以下是需在设计/实施阶段落实或由负责人裁决的点：**

1. **Event 构建无逐条隔离（M2 NEEDS_DECISION-7）**：现状一条 `build_event` 异常 → 整函数 abort → 全部丢弃 → 映射 `full_failure`。本报告按 M2 现状处理；若要「成功条保留」需来源侧逐条隔离（设计目标 §6-7b），是否授权待批。
2. **detail 四态证据来源（M2 NEEDS_DECISION-5）**：默认路线 X（wrapper 计数，不改 leyou）。FULL 仅当 wrapper 能证明「每次非 None 且影响 Event 字段」；若不方便计数，可如实标 UNKNOWN，不得臆断 FULL/DEGRADED。
3. **离线 Discovery 是否覆盖 `discover_candidates` 翻页循环**：`discover_candidates` 用模块级 `fetch_page`，离线若走「`parse_discovery` + 串联 records」不经过其翻页逻辑。要全链覆盖翻页循环，需在测试/脚本侧 monkeypatch `leyou.fetch_page`（`test_leyou_shanghai_adapter.py:105-110` 已有先例）。推荐 E2E 至少含一个「monkeypatch fetch_page + discover_candidates」用例，并含一个「直接 parse_discovery + records_to_events」用例，两者互补。
4. **离线 COMPLETE 的完整性证明口径**：离线 `fixtures/leyou_shanghai/MANIFEST.json` 声明 7 页 / 312 条；离线运行「翻满 fixture 全部页」→ COMPLETE 依赖 MANIFEST 的权威性。实施前确认 fixture 页集合完整（7 页全有），否则如实标 PARTIAL/UNKNOWN。
5. **`_record_to_candidates` 静默跳过损坏记录**（无 title/slug → `[]`）：运行方不得以「输入 records 数」断言事件数；如需诊断可经 `diagnostics` 记录（可选）。
6. **detail channel 无 Event slot**：`DetailInfo.channel`（购票渠道）只供 wrapper/诊断，不落 Event（`:18-21`、`_enrich_candidate` 不写 channel）——不作为遗漏，是既有设计。
7. **online（非 0 在线）路径**：M3-S1 全程离线，在线路径仅保留为未来手动 smoke。乐游同理——本阶段交付聚焦 `--offline` E2E，在线 URL 不纳入自动化验收。

**决策建议汇总：**
- 支持新增 `scripts/run_leyou_shanghai.py` + `test_m3_leyou_runtime_e2e.py`（仅两文件）。
- 默认不改 `sources/leyou_shanghai.py`（路线 X）；是否允许路线 Y（暴露 detail 降级记号）或逐条构建隔离（§6-7b）待负责人裁决，**不阻塞最小接入**。
- Discovery 判定：跑满 `data.pages` → COMPLETE；触 `max_pages` → PARTIAL；中途异常 → FAILED（State A full_failure）。

---

## 12. 交付信息

- **文档完整路径：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\M3_S2_S0_LEYOU_RUNTIME_READONLY_INVESTIGATION.md`
- **最终状态：** **`READY_FOR_DESIGN`**（无阻断项；M2 已设计好全部状态映射，乐游只需在第 2 来源落地；若干可观测性/隔离问题已在 §11 记录并给出默认路线）。
- **只读合规声明：** 本阶段仅新增本报告文件；未修改任何生产代码 / 测试 / fixture / 设计 / 冻结记录；未运行 pytest；未访问网络；未执行真实采集 / Runtime；未创建或覆盖 NDJSON / SQLite；未计算 SHA-256 / 字节 / 行数等冗余核验（按任务范围限制执行）。
