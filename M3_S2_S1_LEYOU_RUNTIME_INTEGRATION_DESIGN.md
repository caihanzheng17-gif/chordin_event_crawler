# M3-S2-S1 — 乐游上海 Runtime 接入最小设计

**任务：** M3-S2-S1 — 基于 M3-S2-S0 只读调查，制定乐游上海（`leyou_shanghai` / `meet-in-shanghai`）第二来源接入 M2 Multi-source Runtime 的最小设计。
**日期：** 2026-11-14
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**基线：** M2 冻结（`M2_MULTI_SOURCE_RUNTIME_DESIGN.md` + `M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`）；M3-S1 冻结（`M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md`）；M3-S2-S0 调查 = READY_FOR_DESIGN（`M3_S2_S0_LEYOU_RUNTIME_READONLY_INVESTIGATION.md`）。
**本阶段只设计：** 不修改任何代码/测试/fixture/设计/冻结记录；不访问网络；不执行采集；不创建/覆盖 NDJSON / SQLite；不计算 SHA。

**最终状态：`READY_FOR_IMPLEMENTATION`**

> **修订说明（M3-S2-S1-R1）**：本版在 R0 基础上做两处小范围修订（详见 §10 交付信息）：①离线 Discovery 统一走真实 `discover_candidates()` 主链（测试 monkeypatch `leyou.fetch_page`），删除脚本内 `parse_discovery+串联` 并行收集路径；②`DetailInfo` 有效证据口径按真实定义与 `_enrich_candidate` 逻辑核实修正。

> 本设计遵循 M2/M3-S1 的所有冻结语义（outcome 四元组、三状态收尾、query_eligible、detail 四态、R2-1/R2-2/R2-5）。不新增抽象层、不建通用 Runtime 框架、不改 Event Schema / Frozen Core、不碰 `run_szyyt.py` / `run_szso.py`、不在本阶段实施逐条 Event 隔离。

---

## 1. 最终架构和调用顺序

新增两个文件，构成乐游第二来源 Runtime 的最小完整链条（镜像 `run_szso.py` State A/B/C 三状态收尾，接入 M2 §3.2 `run_source` 流程约定）：

```
scripts/run_leyou_shanghai.py            # Runtime 入口（新）
chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py   # 离线 E2E（新）
```

**调用顺序（once per run）：**

```
1. audit_log.start(source=leyou.SOURCE_NAME, ...)   # source="meet-in-shanghai"
   -> 先落 header + fsync（audit_log.py:197-227 顺序；镜像 run_szso.py:209-218）
2. collect（乐游自组 Discover + records_to_events）：
   a. Discovery：**一律调用 `leyou.discover_candidates(...)`**，得 `records` + discovery 状态位。
      在线 = 其内部全局 `fetch_page` 走网络；离线 = 测试在调用 `main()` 前 `monkeypatch` 该全局 `fetch_page`
      （§6）。**脚本内无第二条并行收集路径；`discover_candidates` 是唯一 Discovery 主链**（R1 统一）。
   b. 可选 detail bridge：注入 enrich_detail wrapper，路线 X 计数 -> 得 detail 状态位
   c. events = leyou.records_to_events(records, today=today, enrich_detail=(wrapper or None))
3. append：for e in events: handle.append_event(e, now)  -> events_written 诚实计数
4. outcome 选择 + handle.finish(outcome, events_written, page_errors, now)
5. sqlite_store.rebuild(audit_dir, out_db)   # in-process；失败单独报错，不回溯收尾
```

**三状态收尾（严格镜像 M3-S1 已验证逻辑 `run_szso.py:266-317`）：**
- **State A**（collect/Discovery 在 append 前失败，`crawled_events is None`）：`finish("full_failure", 0, page_errors>=1, now)` → 完整 run_meta（query_eligible 可能为 1，但 0 event rows）。若写 full_failure meta 失败则回退 `abort_close`。
- **State B**（append_event 中途失败）：MUST `abort_close()`（绝不 finish）→ replay=incomplete → query_eligible=0；已写 observation 保留但不投影为规范事件。
- **State C**（正常完成）：`finish(outcome, events_written, 0, now)`；`events_emitted` = 真实 append 成功数。

**失败点分布与处理：**

| # | 失败点 | 判定分支 | 收尾 |
|---|---|---|---|
| 1 | `audit_log.start` 写 header 失败 | 在 any append 之前 | 返回非零（镜像 run_szso.py:216-218），无 run_meta |
| 2 | Discovery 抛 `LeyouShanghaiError`（含中途页失败） | `records is None` → State A | `finish("full_failure",0,page_errors>=1)` |
| 3 | `records_to_events` 抛异常（Event 构建失败，R2-1） | `records_to_events(...)` 赋值不完成 → 视作 State A | `finish("full_failure",0,page_errors)`（追加 0）|
| 4 | append_event 抛 OSError | State B | MUST `abort_close()` |
| 5 | SQLite rebuild 抛异常 | 收尾已 finish | rebuild 单独报错，不回溯收尾；目标不动（镜像 run_szso.py:323-329）|

> **R2-1 关键边界**：失败点 3 —— 因 `records_to_events` 无逐条隔离（S0 §5），任一条 `build_event` 异常都会让整个调用抛异常、先前 Event 在函数内部丢弃、不返回。故运行方在失败点 3 得到的 `events` 是「未赋值/空」，本次运行映射 **`full_failure`（追加 0）**，**绝不 `partial_failure`**。`partial_failure` 仅当未来逐条隔离落地（M2 §6-7b 设计目标）且确实保留部分成功 Event 后才可达，本阶段不实现。

---

## 2. Discovery 状态映射

### 2.1 `data.pages` / `data.total` 的实际使用

- `discover_candidates` 取第 1 页，读 `first.pages` 作为权威总页数，`for current in range(2, pages+1)` 翻遍（`leyou_shanghai.py:401-412`）。`pages` 来自 `parse_page` 读取的 `data.pages`（`:84-85`）。
- 运行方**不得**仅凭 `data.total` 断言记录数/完整性；`data.total` 只作诊断参考。完整性以「已翻满 `data.pages` 且各页无异常」为准。
- 离线模式（R1 统一）：离线同样走 `discover_candidates()` 主链，由测试 monkeypatch 其内部全局 `fetch_page` 为 fake，fake 从 fixture 返回对应 `current` 的 `data.pages`。权威 `pages` 契约**来自 fake 返回的 `data.pages` 字段**（即 fixture 每页 payload 内声明的页数），**不是照抄 `MANIFEST.json` 字符串**。`discovery=COMPLETE` 的证据是「`discover_candidates` 的 `range(2, pages+1)` 翻满所有页且无异常」，即每个 `current` 都被 fake 消费。见 §6.2/6.4。

### 2.2 页数边界与分页结束条件

- `fetch_page` 要求 `current>=1`、`1<=size<=100`（`:365-370`）。
- 结束条件：`current` 达到 `data.pages`（`range` 上界 `pages+1`）→ **正常结束**。
- 离线注入时（fake `fetch_page`），结束条件与在线一致：`current` 达到 fake 返回的 `data.pages`（`range` 上界 `pages+1`）即正常结束。

### 2.3 中途异常如何传递

- `fetch_page` 把网络/解析/业务错误统一包成 `LeyouShanghaiError`（`:382-385`，`:66-76`）并上抛。
- `discover_candidates` **不捕获**（`:389-413`）→ `LeyouShanghaiError` 从 `discover_candidates` 向外传播到运行方 collect。运行方捕获后 → **`discovery=FAILED`** → State A `full_failure`，`page_errors` 计 1（镜像 run_szso 的 `page_errors` 口径）。

### 2.4 空数据如何判断

- `data.pages==0` → `discover_candidates` 将其归一为 `pages=1`（`:402`），只翻第 1 页；若 `records==[]` → 返回空列表（非异常）。
- 运行方把「Discovery 正常结束但 `records` 为空」判为 **`COMPLETE`**（空档案是权威契约下的合法空产出行），后续 `records_to_events` 产出 0 事件 → outcome `ok_zero`。
- 「`parse_page` 收到 `records` 非 list」抛 `LeyouShanghaiError`（`:82-83`）→ 这是 FAILED，不是空数据。

### 2.5 max_pages 如何影响状态

- `discover_candidates(max_pages=...)` 把 `pages` 截断为 `min(pages, max_pages)`（`:403-404`），触上限后只翻到 `max_pages` 页→ **返回部分候选**（不抛、不标记）。
- 运行方判定：**实际翻页数 >= max_pages 且 `pages>(max_pages-1)`**（还有剩余页没翻，即触顶）→ `discovery=PARTIAL`（M2 R2-2：`cap_reached`）。outcome 用 `partial_failure`（有 Event 时，M2 §6-3），或 `full_failure`（0 Event）。
- 若 `max_pages` 未设置/未触顶 → 按 `data.pages` 完整性判 COMPLETE。

### 2.6 四态判定总表（Discovery）

| 情形 | discovery | outcome（与事件数组合） |
|---|---|---|
| 跑满 `data.pages`，无异常，records>=0 | **COMPLETE** | events>0 → `ok_with_output`；==0 → `ok_zero` |
| 触 `max_pages`（还有剩余页） | **PARTIAL** | events>0 → `partial_failure`；==0 → `full_failure` |
| 中途 `LeyouShanghaiError` | **FAILED** | `full_failure`（追加 0）|
| 无法证明翻满 `data.pages`（如 fake 页集合不完整 / 某页抛异常 → 翻页中断） | **UNKNOWN / PARTIAL / FAILED** | 按事件数与异常如实；**绝不照抄 MANIFEST 标 COMPLETE** |

> **R2-2 纪律**：`discovery=COMPLETE` 只许来自「权威分页契约（`data.pages` 或离线注入页集合上限）确实被遍历完」这一可证明事实。离线模式**不得**仅凭读取 `MANIFEST.json` 的声明字符串就标 COMPLETE —— 必须由运行测试证明「每个注入页都被消费」。

---

## 3. Detail Enrichment 四态实现方案（M2 R2-5）

### 3.1 四态定义（严格 M2）

| 态 | 条件 |
|---|---|
| `DISCOVERY_ONLY` | bridge 未注入（`enrich_detail=None`）|
| `UNKNOWN` | bridge 已注入但无有效 enrichment 证据（wrapper 无计数 / 无法确认）|
| `FULL` | 所有实际调用均成功，且每次均有有效 enrich 证据 |
| `DEGRADED` | 任一实际调用已确认失败；部分成功部分失败必须为 DEGRADED |

### 3.2 路线 X：wrapper 最小证据收集（不改来源源码）

`records_to_events` 会把 bridge 异常吞掉（`:333-337`）且不对外暴露计数 —— 这是运行方无法从函数返回值观察细节层级的原因。因此运行方在**注入的 `enrich_detail` wrapper** 内自行统计（M2 路线 X，S0 §4.5）。

**有效 enrich 证据的精确口径（R1 核实）**：对照 `DetailInfo` 真实定义（`leyou_shanghai.py:42-50`）与 `_enrich_candidate`（`:278-302`），**有效补充的权威判据是「该候选 Event 实际获得了 `start_time` 或 `ticket_price`」，而不是 `DetailInfo` 对象本身非空**。理由（逐条核实）：
- `DetailInfo` 是 dataclass，**可能非空却没有实际补充内容**：`parse_detail` 只要识别到 label blocks 就返回非 None 的 `DetailInfo`（`:149`），但其 `time_map` 可能为空 dict（如纯开放区间被 `detail_time_map` 跳过）、`price`/`channel`/`intro` 可能为 None（`:162-168`）。**非 None 的 `DetailInfo` ≠ 有有效补充**。
- `time_map` 非空**不等于**该记录被补充：`_enrich_candidate` 只用 `detail.time_map.get(date_text)` 命中**该 candidate 的日期**才写 `start_time`（`:296-301`）。若 `time_map` 里的日期与该记录的实际日期不重合（或记录无日期），不会落到 Event，**不算有效补充**。
- `price` 仅在「`detail.price` 非空 **且** Discovery 侧 `raw_price_text` 为空」时才写（`:292-295`）；Discovery 已有价格时不算补充。
- `channel`/`intro`：Event 无对应 slot（`:18-21`、`_enrich_candidate` 不写），**不计入有效补充证据**。

因此 wrapper 内可推导「该 record 是否会实际获得补充」：用 `parse_date_timer(record["dateTimer"])` 取该记录的实际日期集合，命中即为有效时间；价格仅当 record 无价时视为有效。**成功计数 = 该 record 确实可被补充（时间命中实际日期，或补价）**。这比「`DetailInfo` 对象非空」准确，且不修改来源业务逻辑。

```python
class _BridgeEvidence:
    __slots__ = ("calls", "successes", "failures")
    def __init__(self):
        self.calls = 0; self.successes = 0; self.failures = 0

def make_enrich_wrapper(fetch_html, evidence: _BridgeEvidence):
    """fetch_html: record -> Optional[html]（离线=读 detail fixture；在线=leyou.fetch_detail）
    wrapper 返回 Optional[DetailInfo] 给 records_to_events；同时累计 evidence。"""
    def enrich(record):
        evidence.calls += 1
        try:
            html = fetch_html(record)
            info = leyou.parse_detail(html) if html else None
            if _has_valid_supplement(record, info):
                evidence.successes += 1          # 有效补充：会实际落到 Event 的 time/price
            else:
                evidence.failures += 1           # None / 空对象 / 无命中 / 无补价 = 无有效补充
            return info
        except Exception:
            evidence.failures += 1               # bridge 异常（records_to_events 本会吞，这里自记）
            return None
    return enrich

def _has_valid_supplement(record, info: Optional[DetailInfo]) -> bool:
    if info is None:
        return False                                                      # None -> 无补充
    record_dates = set(leyou.parse_date_timer(record.get("dateTimer")))   # 该记录实际日期
    time_hits = bool(record_dates & set(info.time_map))                   # 时间命中实际日期
    price_supplements = bool(info.price and not record.get("price"))      # record 无价且 detail 有价
    return time_hits or price_supplements

def detail_status(bridge_injected: bool, ev: _BridgeEvidence) -> str:
    if not bridge_injected:
        return "DISCOVERY_ONLY"
    if ev.calls == 0:
        return "UNKNOWN"                          # 注入但无任何实际调用可观察
    if ev.failures > 0:
        return "DEGRADED"                         # 任一失败/部分成功 -> DEGRADED
    if ev.successes == ev.calls and ev.successes > 0:
        return "FULL"                             # 仅当每次调用均成功且有有效证据
    return "UNKNOWN"
```

**判定纪律（M2 R2-5）**：
- **不得仅因 bridge 被注入就标 FULL**（`calls==0` 或无法确认 → UNKNOWN）。
- detail 状态**不决定 Runtime 成败**：只要 Event 构建成功且有产出，outcome 仍按事件数取 `ok_with_output`/`ok_zero`（M2 §6-6a/6b）；detail 只进入诊断输出，不写进 `audit_log` 状态机。

### 3.3 各态在各类失败下的如实归属

| 场景 | detail |
|---|---|
| 未传 bridge | DISCOVERY_ONLY |
| 传 bridge 但 records 空 / 无调用 | UNKNOWN |
| 传 bridge，wrapper 三次调用全成功且有证据 | FULL |
| 传 bridge，3 次中 1 次失败（或 None 无证据） | DEGRADED |
| 传 bridge，wrapper 无法计数（如有异常发生在 wrapper 外）| UNKNOWN |

---

## 4. Event Construction 失败语义（M2 R2-1）

- `records_to_events(records, today, enrich_detail)` 逐 record 建 Event（S0 §5）。
- **无逐条异常隔离**：`build_event`（`:341`）、`_record_to_candidates`（`:338`）、`_is_past_event_date`（`:342`）、`apply_lifecycle`（`:348`）均不在 per-record try/except；全函数唯一 try/except 只包 `enrich_detail`（`:333-337`）。
- 任一条 record 的 `build_event` 抛异常 → 整函数**立即中止并向上传播**，`events` 局部列表里先前已构建的 Event **不在返回值中**（函数未走到 `return`），调用方 `events = records_to_events(...)` **赋值不完成**。
- 因此运行方在失败点 3（§1 表）得到的 `events` 为空/未赋值 → 本次运行映射 **`full_failure`（追加 0）**。
- **绝不标 `partial_failure`**：这是 M2 R2-1 的硬约束 —— `partial_failure` 仅表示「已保留部分成功 Event 的构建结果」，而当前 `records_to_events` **不支持保留部分结果**；不得把它描述成已 append 部分 Event。
- **本阶段不修改 `records_to_events`，不增加逐条隔离**（范围限制）。若未来授权做 §6-7b 隔离（成功条保留、失败条跳过），需来源侧改动，属另一阶段。

运行方在实现上以「`records_to_events` 是否正常返回」区分 OK/FAILED：
```
try:
    events = leyou.records_to_events(records, today=today, enrich_detail=wrapper_or_None)
    event_build = "OK"
except Exception:
    events = []                 # 无部分结果返回（R2-1）
    event_build = "FAILED"      # -> 外层 State A full_failure(追加0)
```

---

## 5. audit_log 收尾方案

严格遵循 M2 §3.3 / §6 与 M3-S1 已验证的 `run_szso.py` 收尾：

### 5.1 完整调用顺序

```
audit_log.start(source="meet-in-shanghai", started_at=now_local_iso(),
                app_version="run_leyou_shanghai@m3-s2-s1", directory=audit_dir)
    -> (run_id, handle)；header 先落 + fsync
[collect]
[append] for e in events: handle.append_event(e, now_local_iso()); events_written += 1
[finish] handle.finish(outcome, events_written, page_errors, now_local_iso())
[rebuild] result = sqlite_store.rebuild(audit_dir, out_db)
```

### 5.2 各失败点收尾（同 §1 表，重点重复）

| 情形 | 收尾 | 依据 |
|---|---|---|
| start 写 header 失败 | 无 run_meta，返回非零 | mirror run_szso.py:216-218 |
| collect/Discovery/构建失败（append 前） | `finish("full_failure",0,page_errors>=1)`（若 meta 写失败→`abort_close`）| M2 §3.3 State A；M3-S1 Route A |
| **append_event 失败** | **MUST `abort_close()`** | M2 §3.3 State B / 约束 5；`abort_close` 无条件。**绝不用 finish** |
| rebuild 失败 | 收尾已 finish；rebuild 单独报错，**不回溯、不改已写 NDJSON 运行状态** | M2 §6-9；`sqlite_store.py:T15/T16` |
| finish/abort_close 自身抛异常 | 记录 close 错误；不重复 close | mirror run_szso.py:286-300 |

### 5.3 关键语义护栏

- **append_event 失败必须 abort_close**：避免「部分 Observation 被当作完整结果投影」。`abort_close` → 无 run_meta → replay=incomplete → `query_eligible=0`；已写 observation 保留但不投影为规范事件（M2 §4.3、`sqlite_store.py:178-179`）。
- **query_eligible ≠ 运行成功，≠ 事件可推荐**：query_eligible 仅表示「该 run 观测可进入 SQLite events 投影」（complete run_meta + 无 corruption）；推荐资格由投影期 `recommend.is_recommendable` 单独判定（`sqlite_store.py:155-157`）。本脚本打印 `query_eligible`（rebuild 后从 DB 读 `crawl_runs.query_eligible`，读不到填 None=UNKNOWN，不虚构），但绝不把它当成功信号。
- **不从 SQLite 聚合状态推断单次运行状态**：单次运行的成功/失败/部分以本脚本的 `outcome` + 来源级状态位（`discovery`/`detail`/`event_build`）为准；rebuild 后的 SQLite 计数仅作投影证据，不作运行成败判据。
- **`partial_failure` 仅用于 discovery=PARTIAL（cap_reached）且有 Event**（M2 §6-3），绝不用于「构建部分失败」（那是 full_failure，§4）。

---

## 6. fetch_page 离线测试方案

### 6.1 问题本质

`discover_candidates` 直接调用**模块级全局 `fetch_page`**（`:401`, `:409`），没有 szso `crawl(fetch_list=, fetch_detail=)` 那样的参数化注入缝。因此覆盖真实翻页循环需要一种「替换全局函数」的机制。

### 6.2 统一 Discovery 主链（R1 关键修订）

**Discovery 只有一条主链**：`run_leyou_shanghai.py` 的 `main()` **在线、离线一律调用 `leyou.discover_candidates(...)`**。离线不是「脚本内另开一条 fixture 收集路径」，而是**测试在调用 `main()` 之前 monkeypatch 该函数内部的全局 `fetch_page`**。原设计 §6.3 的「`--offline` 直接 parse_discovery+串联 records」并行路径**删除（不再作为 Runtime E2E 主链）**；`parse_discovery` 仅用于独立的纯函数解析测试（非 Runtime E2E）。

| 层面 | 机制 | 是否改来源源码 |
|---|---|---|
| **离线 E2E 测试** | 测试里 `pytest monkeypatch.setattr(leyou, "fetch_page", fake)`，再调 `run_leyou_shanghai.main([...])`；fake 从本地 fixture 返回对应 `current` 的分页数据，无网络 | 否 —— 测试侧 `monkeypatch`，`test_leyou_shanghai_adapter.py:105-110` 已有同款先例 |
| **生产 Runtime（在线）** | `main()` 直接调 `leyou.discover_candidates(...)`，其内部全局 `fetch_page` 走网络，运行脚本**不替换任何模块级全局函数** | 否 |
| `parse_discovery` 纯函数 | 仅用于独立解析单元测试，**不参与 Runtime E2E 主链** | 否 |

### 6.3 生产 Runtime 的网络 / 离线输入控制（最小、无全局污染）

```python
# run_leyou_shanghai.py —— Discovery 主链唯一实现（在线/离线共用）
def _discover(args, records_hook):
    # 在线：由 discover_candidates 内部全局 fetch_page 发网络请求。
    # 离线：测试已在调用 main() 前 monkeypatch leyou.fetch_page 指向 fake（本地 fixture），
    #       故这里【不需要】任何 if args.offline 分支，也【不替换】任何全局函数。
    return leyou.discover_candidates(
        site_code=args.site_code, search_key=args.search_key,
        size=args.size, max_pages=args.max_pages,
    )
```

- 脚本内**无第二条收集路径**：`discover_candidates` 是唯一 Discovery 入口（R1 统一）。`--offline` 若保留，仅作“期望测试已注入 fake”的语义标记 / 打印，**不产生并行收集逻辑**；甚至可收窄为「在线运行默认（联网）」一个模式，离线完全由测试 harness 承担 —— 二者取一，以实施时最简为准（推荐：脚本只提供在线 `discover_candidates` 路径 + 可注入 `fetch_page` 的测试 harness）。
- **无全局状态污染**：生产脚本不改全局；测试的 monkeypatch 由 pytest 自动 undo，恢复后模块全局回真实 `fetch_page`。
- **不引入通用依赖注入框架**：靠「脚本统一调 `discover_candidates` + 测试 monkeypatch 全局 `fetch_page`」，零抽象层。

### 6.4 测试侧 monkeypatch 覆盖真实分页循环（§七要求）

归整 `test_m3_leyou_runtime_e2e.py` 用 pytest `monkeypatch` 把 `leyou.fetch_page` 换成一个按 `current` 返回 `parse_discovery(fixture_page_N)` 的 fake，从而**让 `discover_candidates` 的真实翻页循环（range + limit + pages 截断）在离线 E2E 中被完整驱动**（不只测 `parse_discovery`/`records_to_events` 两个纯函数）：

```python
def _fake_fetch_page(pages_meta, monkeypatch):
    real = leyou.fetch_page
    def fake(site_code="cn", site_id=4, current=1, size=100, search_key="音乐会", timeout=20):
        payload = JSON of page_<current>.json (or raise leyou.LeyouShanghaiError if requested)
        return leyou.parse_discovery(payload, current=current, size=size)
    monkeypatch.setattr(leyou, "fetch_page", fake)
    return real     # 如需恢复用 monkeypatch.undo 或保存原引用
```

- **替换范围**：仅模块 `leyou.fetch_page` 一个名字。
- **恢复方式**：pytest `monkeypatch` 自动在测试结束 undo；即便脚本内曾调 `discover_candidates`，恢复后模块全局回到真实 `fetch_page`，**无跨测试状态污染**。
- **已验证先例**：`test_leyou_shanghai_adapter.py:105-110` 用 `leyou.fetch_page = fake_fetch_page` + try/finally 恢复 —— 证明该替换在此环境已被安全使用。

### 6.5 覆盖矩阵（fetch_page 层）

| 测试点 | 注入 | 断言 |
|---|---|---|
| 真实翻页循环 | fake `fetch_page` 逐页返回 | `discover_candidates` 按 `pages` 翻满 |
| max_pages 截断 | fake 声明 pages=3，运行 `max_pages=2` | 只翻 2 页 → discovery=PARTIAL |
| 中途页失败 | fake 对 current=2 抛 `LeyouShanghaiError` | 异常传播 → State A full_failure |
| 空档案 | fake 只有 page 1 且 records=[] | 返回空 → COMPLETE + ok_zero |

---

## 7. 文件变更清单

**新增（仅 2 个，最小接入）：**

| 文件 | 内容 | 与参考 |
|---|---|---|
| `scripts/run_leyou_shanghai.py` | Runtime 入口：CLI（`--audit-dir/--out/--today/--search-key/--size/--max-pages/--detail`）、**Discovery 主链统一调 `discover_candidates()`（无离线并行收集分支）**、三状态收尾、路线 X detail 统计、Discovery 状态映射、in-process rebuild | 镜像 `run_szso.py` 结构 |
| `chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py` | 离线 E2E（§8 场景 1–10）| 镜像 `test_m3_szso_runtime_e2e.py` T1–T10 骨架 |

**修改：** 无（`sources/leyou_shanghai.py` 不改；`run_szyyt.py`/`run_szso.py` 不改；`audit_log.py`/`sqlite_store.py` 冻结不改；Event Schema / Frozen Core 不改）。

**复用（已有，不改）：**
- `sources/leyou_shanghai.py`：`SOURCE_NAME="meet-in-shanghai"`、`discover_candidates`、`records_to_events`、`parse_discovery`、`parse_detail`、`get_detail`、`fetch_detail`、`LeyouShanghaiError`。
- `pipeline/audit_log.py`、`pipeline/sqlite_store.py`。
- fixtures：`fixtures/leyou_shanghai/page_N.json`（多页真实数据）、`fixtures/leyou_shanghai/detail/*.html`（真实详情页）、`fixtures/leyou_shanghai/leyou_error.json` / `leyou_empty.json`（失败/空态）。

---

## 8. 离线 E2E 场景（10 项，覆盖 §七要求）

所有场景离线、独立 tmp audit 目录、fixture 注入、无网络。镜像 M3-S1 结构。

| # | 场景（任务§七） | 输入注入 | 预期 audit outcome | 来源状态位 | SQLite |
|---|---|---|---|---|---|
| 1 | 正常完整分页 Discovery COMPLETE | monkeypatch `leyou.fetch_page` 为 fake，逐页返回 fixture 全部 pages（经 `discover_candidates` 主链翻满）；`enrich_detail=None` | `ok_with_output` | `discovery=COMPLETE`；`detail=DISCOVERY_ONLY`；`event_build=OK` | query_eligible=1，observations>0 |
| 2 | 达到 max_pages Discovery PARTIAL | fake 声明 pages=3，`max_pages=2` | `partial_failure`（events>0）| `discovery=PARTIAL`（cap_reached）| query_eligible=1 |
| 3 | 分页中途请求失败 Discovery FAILED | fake 对 current=2 抛 `LeyouShanghaiError` | `full_failure`（追加 0）| `discovery=FAILED`；page_errors>=1 | query_eligible=1，0 rows |
| 4 | 无有效 detail bridge → DISCOVERY_ONLY | `enrich_detail=None` | `ok_with_output` | `detail=DISCOVERY_ONLY` | query_eligible=1 |
| 5 | bridge 注入但无有效证据 → UNKNOWN | 注入 wrapper 但 records=[]（无调用）或 wrapper 不产证据 | `ok_zero` / `ok_with_output` | `detail=UNKNOWN`（注入但无成功证据）| query_eligible=1 |
| 6 | 所有详情成功且有证据 → FULL | records + 对应 `detail/*.html`，wrapper 每次 `_has_valid_supplement`（时间命中实际日期或补价）为真 | `ok_with_output` | `detail=FULL`；Event 确有 `start_time`/`ticket_price` 落地 | observations 含 enrich 字段 |
| 7 | 部分详情失败 → DEGRADED | 3 条 record，wrapper 对其中 1 条返回 None / 抛异常（`_has_valid_supplement` 为假）| `ok_with_output` | `detail=DEGRADED` | query_eligible=1 |
| 8 | Event Construction 异常 → full_failure | 构造一个 `build_event` 必抛异常的 record（R2-1）| **`full_failure`（追加 0）**，**不得 partial_failure** | `event_build=FAILED` | query_eligible=1，0 rows |
| 9 | append_event 异常 → abort_close | monkeypatch `audit_log._write_all` 第 3 次抛 OSError | 无 run_meta，replay=incomplete | State B | query_eligible=0 |
| 10 | 正常 NDJSON 后 SQLite rebuild | 场景 1 的 audit_dir + 两次独立 rebuild | `ok_with_output`，run_meta 完整、corruption=0 | — | 三表投影确定性（排除 rebuilt_at）|

**场景实现要点：**
- 场景 6/7 的 wrapper 证据来自路线 X 计数（§3.2），由测试侧构造 `fetch_html`（读 detail fixture）与 wrapper 行为断言 `detail_status(...)` 返回值，而非仅断言事件数。
- 场景 8 用「某 record 的 raw 数据让 `build_event` 抛异常」触发 `records_to_events` 整体抛异常；断言 `full_failure` 且 `events_emitted==0` 与「REPORTED discovery 未成 partial_failure」。**不得通过改来源制造异常** —— 用 run 脚本内部对 `records_to_events` 异常的捕获路径自然触发（§4）。
- **不为覆盖场景而修改现有来源业务逻辑**：所有注入在测试/脚本侧（fixture、monkeypatch、wrapper），`sources/leyou_shanghai.py` 原样。

---

## 9. 未解决问题

**无阻断项；以下待实施时落实或负责人裁决（不阻塞最小接入）：**

1. **detail 有效证据的精确口径（R1 已修正）**：有效补充以「该候选 Event 实际获得 `start_time` 或 `ticket_price`」为权威判据，在 wrapper 内用 `_has_valid_supplement`（时间命中该 record 实际日期 或 补 Discovery 缺失的价格）近似判定（§3.2，已核实 `DetailInfo` 可非空而无实际内容、time_map 非空≠命中日期、price 仅在 Discovery 无价时算补充）。实施时可按测试可核对性微调，不影响结构。
2. **离线 Discovery 的权威完整性证明（R1 已统一）**：Discovery 主链唯一 = `discover_candidates()`（其内部全局 `fetch_page` 由测试 monkeypatch 为 fake）。`discovery=COMPLETE` 的离线证据 = 测试给 fake 声明 `data.pages`，且 `discover_candidates` 的 `range(2, pages+1)` 翻满所有页、无异常（即 fake 对每个 `current` 都被消费）。不依赖 `MANIFEST` 字符串，也**不再有 `_ran_all_injected_pages` 并行路径**（§6.2/6.3）。若 fake 页集合不完整（fake 对某一页抛 `LeyouShanghaiError`）→ 翻页中断 → 如实按 FAILED/PARTIAL，绝不照抄 MANIFEST。
3. **detail 四态是否为 CLI/诊断输出**：`discovery`/`detail`/`event_build` 作为来源级状态位，落在**进程内诊断打印**（CLI stdout），不写 `audit_log.run_meta`（后者仅 outcome/events_emitted/page_errors，M2 §6.1）。实施时要确保打印清晰可审查。
4. **是否启用默认 detail bridge**：保持 opt-in（`--detail` flag 显式开启）。不把 bridge 设为默认（M2 NEEDS_DECISION-6 保持现状）。
5. **不做的事件隔离**：本阶段不修改 `records_to_events`、不引入逐条隔离；`full_failure` 语义按现状（R2-1）。若产品需「构建部分失败保留成功条」，另立阶段评估来源侧改动（§6-7b）。

---

## 10. 交付信息

- **文档完整路径：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\M3_S2_S1_LEYOU_RUNTIME_INTEGRATION_DESIGN.md`
- **文档版本：** M3-S2-S1-R1（本次小范围修订：①Discovery 离线路径统一到真实 `discover_candidates()` 主链，删除脚本内 `parse_discovery+串联` 并行收集路径；②`DetailInfo` 有效证据口径按真实定义与 `_enrich_candidate` 逻辑核实修正，改为「Event 实际获得 `start_time`/`ticket_price`」并给 `_has_valid_supplement` 辅助判定）。其余（Discovery 四态、detail 四态、full_failure 映射、abort_close、rebuild 不回溯、新增 2 文件零改来源）保持不变。
- **最终状态：** **`READY_FOR_IMPLEMENTATION`**（S0 已验证可行，无阻断项；R1 修订使离线 E2E 真实覆盖 `discover_candidates()` 分页主链，并修正 detail 证据口径）。
- **只读合规声明：** 本阶段仅修订本设计文档；未修改任何生产代码/测试/fixture/设计/冻结记录；未运行 pytest；未访问网络；未执行真实采集/Runtime；未创建或覆盖 NDJSON/SQLite；未计算 SHA-256 或做冗余防御性检查。
