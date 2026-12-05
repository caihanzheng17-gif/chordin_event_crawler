# PHASE2_S1_SINGLE_SOURCE_E2E_DESIGN

**文档类型：** Phase 2 最小单源 E2E 实施设计（只读 + 新增本文档）
**日期：** 2026-11-06（**B1 局部修订**：针对 Qwen 独立审查的 BLOCKER B1，修正 §3 三状态区分、§5 异常收尾、§6 测试矩阵、§8/§9 同步措辞；见 §附 B。**T10 off-by-one 修订**：故障注入改为 `start()` 之后、header 不计入计数；见 §附 C）
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler\`
**包根（代码所在）：** `...\chordin_event_crawler\chordin_event_crawler\`（含 `models/`、`pipeline/`、`sources/`、`tests/`、`fixtures/`）
**前置：** S0 只读审计（PASS_WITH_CONCERNS）+ 已确认的 10 项架构决策 + Qwen 独立审查（BLOCKER B1）
**Git：** 无 git 仓库（既有约束）。
**只读约束：** 本次（含 B1 修订）未修改/新增任何生产代码、测试、adapter、冻结接口、schema、NDJSON、数据库、既有设计文档；**唯一产物为本文件（修订）。** 全部结论依据实读源码。

---

## 0. 结论先行

在 S0 审计与已确认决策的基础上，Phase 2 S1 最小单源 E2E 的**全部运行链零件都已存在且可复用**，唯一需要新写的**实现文件只有 `scripts/run_szyyt.py`** 与**离线测试 `tests/test_phase2_szyyt_e2e.py`**：

```
szyyt.crawl(home_html=..., fetcher=..., today=...)   # 返回 List[Event]（已完成 classify/make_event_id/validate/lifecycle）
  → audit_log.start(source="szyyt", ...)             # 先建 header+fsync（异常留痕的正序）
  → 逐条 RunHandle.append_event(event, observed_at)  # 写 NDJSON event 行
  → RunHandle.finish(outcome, len, errs, now)         # 写 run_meta
  → sqlite_store.rebuild(audit_dir, db_path)          # NDJSON → 三表 SQLite（原子 os.replace）
```

`audit_log.start()` **必须先于** `crawl()`（不并行、不后置）——这是 `audit_log.py:199` 明确写明的契约（"Create and fsync a fresh header before the caller performs network I/O"），也正是 `szbo_smoke.py:50` / `szdjy_smoke.py:45` 现有 smoke 的既有顺序。这样可以保证：整轮崩溃/网络失败时留痕为**可检测的 `incomplete` run**（有 header 无 meta），replay 标记 `status="incomplete"`（`audit_log.py:259`），rebuild 因此 `query_eligible=0`、观测保留但不进 `events` 投影（`sqlite_store.py:178-179`）——**不伪造任何成功记录**。

**是否新增 Source Shim：否。** 决策 6 明确不新增 `runtime/`、`runtime/adapters/`、`szyyt_shim.py`。黑盒整轮调用 `szyyt.crawl()` 直接返回的 `List[Event]` 与 `audit_log.append_event`（要求 `event.to_dict()`，`audit_log.py:133`）完全兼容，无需任何适配层。

---

## 1. 目标与非目标

### 1.1 目标

1. 用 `szyyt.crawl()` 的**黑盒整轮调用**，产出一份可被 `replay()` 解析的、带 header/event/meta 的 NDJSON audit run。
2. 由 `sqlite_store.rebuild()` 将该 audit-dir 全量重建为三表 SQLite（`crawl_runs`/`observations`/`events`）。
3. 用离线 fixture 证明整条链（crawl → NDJSON → SQLite → 可推荐投影）端到端一致。
4. 建立"单来源最小 E2E"的可重复、确定性基线，作为后续多源编排的前置步骤。

### 1.2 非目标（决策 7/9/10 + 第四/六节明确排除）

- ❌ 不强 per-event 异常隔离（任一场次异常 → 整轮失败，接受此限制，决策 4）
- ❌ 不新增 `runtime/`、`runtime/adapters/`、`szyyt_shim.py`（决策 6）
- ❌ 不新增查询 API / `query.py`（第六节）
- ❌ 不做多来源编排、批量城市抓取、跨源去重、身份合并（第六节）
- ❌ 不做调度器 / cron / 频率控制（第六节）
- ❌ 不修改 adapter、`audit_log.py`、`sqlite_store.py`、`Event` schema、任何 Frozen Core（决策 2/7；`test_v16_audit_log.py:1127-1152` 钉死 7 文件 SHA-256）
- ❌ 不做真实网络抓取（决策 10；测试与首轮 CLI 演示均用 fixture）

---

## 2. 代码调用链与接口表

### 2.1 调用链（正常路径）

```
run_szyyt.py:main()                          [新增]
  # 1) 用本次运行专用 audit_dir（决策 9）
  run_id, handle = audit_log.start(          # audit_log.py:197
      source="szyyt",
      started_at=audit_log.now_local_iso(),  # audit_log.py:92
      app_version="run_szyyt@phase2-s1",
      directory=audit_dir,
  )                                          # → 建 <audit_dir>/szyyt-<uuid>.ndjson + run_header(fsync)
  # 2) 黑盒整轮（决策 3）
  events = szyyt.crawl(                      # szyyt.py:366 -> List[Event]
      home_html=... , fetcher=..., today=..., # 离线注入点（决策 10 / 测试）
  )
  # 3) 逐条写
  for e in events:
      handle.append_event(e,                 # audit_log.py:129
                          audit_log.now_local_iso())
  # 4) 正常收尾
  outcome = "ok_with_output" if events else "ok_zero"
  handle.finish(outcome, len(events), 0, audit_log.now_local_iso())  # audit_log.py:164
  # 5) 重建
  sqlite_store.rebuild(audit_dir, db_path)   # sqlite_store.py:303 -> RebuildResult
```

### 2.2 接口事实表（CODE FACT，附位置）

| 接口 | 真实签名 | 返回/副作用 | 位置 |
|---|---|---|---|
| `szyyt.crawl` | `(home_html=None, fetcher=fetch, today=None) -> List[Event]` | 返回完整 Event 列表；默认会发网络（副作用仅网络） | `sources/szyyt.py:366-377` |
| `szyyt.parse_detail` | `(html, source_url) -> ParsedShow` | 单详情 → ParsedShow | `szyyt.py:266` |
| `szyyt.build_event` | `(ParsedShow, fetched_at=None) -> Event` | 内部调 classify/make_event_id/validate/apply_lifecycle | `szyyt.py:322-354` |
| `audit_log.start` | `(source, started_at, app_version, directory) -> (run_id, RunHandle)` | 建目录+O_EXCL 建文件+写 header+fsync | `audit_log.py:197-227` |
| `audit_log.now_local_iso` | `() -> str` | 本地 ISO（含 tz 偏移, timespec=seconds） | `audit_log.py:92-93` |
| `RunHandle.append_event` | `(event, observed_at, source_key=None) -> dict row` | 要求 `event.to_dict()`；写 event 行+fsync+`events_recorded+=1`；失败 OSError 时 `audit_errors+=1` 并 re-raise | `audit_log.py:129-162` |
| `RunHandle.finish` | `(outcome, events_emitted, page_errors, finished_at) -> dict meta` | 校验 outcome/count；写 run_meta+fsync；`_closed=True` 并 close fd | `audit_log.py:164-188` |
| `RunHandle.abort_close` | `() -> None` | 仅 close fd，不写 meta → replay 记为 incomplete | `audit_log.py:190-194` |
| `sqlite_store.rebuild` | `(audit_dir, out_db_path) -> RebuildResult` | 扫 `*.ndjson`→replay→三表→原子 os.replace | `sqlite_store.py:303-385` |
| `sqlite_store.RebuildResult` | 属性 `runs_rebuilt/observations/events_projected/files_skipped/warnings` | 诊断计数，非持久保证 | `sqlite_store.py:128-136` |
| `pipeline.recommend.is_recommendable` | `(event) -> bool` | `data_status==VERIFIED AND music_scope==CLASSICAL` | `pipeline/recommend.py:29-38` |

### 2.3 输入/输出逐函数

| 步骤 | 输入 | 输出 |
|---|---|---|
| `crawl()` | home_html 字符串 + fetcher 回调 + today | `List[Event]`（每 Event 已带 `event_id` F-id、`data_status`、`music_scope`） |
| `append_event` | 一个 Event + observed_at | NDJSON 一行 `type="event"`，`obs_id = f"{run_id}:{seq}"`（`audit_log.py:141`） |
| `finish` | outcome / counts / finished_at | NDJSON 末行 `type="run_meta"` |
| `rebuild` | audit_dir（含 `*.ndjson`）+ out 路径 | 三表 SQLite；`events` 表 = 合格 run + 非 NULL event_id 按三序最大（`sqlite_store.py:246-300`） |

---

## 3. 正常与异常状态流转

### 3.1 正常流转

```
[run_header status=STARTED] → [event seq=0..N-1] → [run_meta outcome=ok_with_output|ok_zero]
  → replay：status="complete"（audit_log.py:259）
  → rebuild：audit_status="complete"，corrupted_lines=0 → query_eligible=1（sqlite_store.py:178-179）
  → events 投影参与（凡 event_id 非空）
```

（状态 C 约束，B1：）`run_meta.events_emitted` **必须等于实际成功 append 的 Event 数**（`append_event` 成功计数 或 `RunHandle.events_recorded`，`audit_log.py:127/158`），**不得虚报**——若任一条 append 失败，即转状态 B、退出正常路径。

### 3.2 三种状态的明确区分（B1 修正）

审计/重建语义成立的前提是：**`query_eligible` 只表示"该 run 的审计日志是否满足当前 SQLite 事件投影条件"，绝不等价于"该次抓取业务成功"**。B1 要求把三条路径严格分离、不得用同一种收尾掩盖其一。

#### 状态 A — `crawl()` 整轮失败

- **触发：** `crawl()` 在返回任何 Event 之前抛出（`szyyt.py:374-377` 无 per-show 容错，任一详情抓取失败即向上抛；离线测试为注入 fetcher 抛异常）。**此时尚未对 audit 写入任何 Event 行。**
- **收尾（推荐）：** `handle.finish("full_failure", 0, 1, now)`，然后 re-raise 使 CLI 返回非 0。
  - 依据：`audit_log.OUTCOMES` 显式含 `full_failure`（`audit_log.py:31`），`finish` 允许 `events_emitted>=0`、`page_errors>=0`（`finish` 只校验非负，`audit_log.py:170`；`test_v16_audit_log.py:142-157` 实证 `("full_failure", 0, 0)` 合法）。`events_emitted=0` 在这里**如实**——因为 crawl 黑盒失败，确实 0 个 Event 进入 append。
  - 结果：header + `run_meta(outcome=full_failure, events_emitted=0, page_errors=1)` → replay `status="complete"` → rebuild 因 0 corrupt + 有 meta → **`query_eligible=1`**，但**无任何 event 行** → `observations` 空、`events` 投影空。
  - **明确（B1 要求）：** 此路径下 run 是 `query_eligible=1` 的**完整失败 run**——它"合格"仅指"日志结构满足投影条件"，**不代表抓取成功**。投影结果为空零事件，正是失败如实呈现。区分关键：`query_eligible=1` **不是**业务成功标志。
- **何时不用 finish(full_failure)：** 见状态 B（append 中途失败）与状态 C（正常）。

#### 状态 B — `append_event()` 中途失败

- **触发：** `crawl()` 已正常返回 `List[Event]`，但逐条 append 时任一条写失败。`append_event` 在 `_write_all`/`os.fsync` 抛 `OSError` 时 `audit_errors+=1` 并 **re-raise**（`audit_log.py:155-161`）。此时 NDJSON 已含"部分成功写入"的 event 行 + header，但**尚未写 run_meta**。
- **收尾（B1 明确要求）：不得用 `finish("full_failure")`，必须用 `handle.abort_close()`。**
  - 理由：该 run 的日志证据是**不完整**的——它包含一个"未完成的事件集合"（成功写入部分、失败/缺失部分），不能被标成"完整"（replay 对 `finish` 写入的 meta 会判 `status="complete"`，`audit_log.py:259`）。`full_failure` 会给出一个"完整但缺事件"的 meta，掩盖"append 中途夭折"这一事实。`abort_close()` 只 close fd、不写 meta（`audit_log.py:190-194`），把该 run 留成可探测的不完整状态。
  - 结果：header + 已成功 append 的 event 行 + **无 meta** → replay `status="incomplete"`（`audit_log.py:259`）→ rebuild `query_eligible=0`（`sqlite_store.py:178-179`），**已成功写入的 observations 保留**（`_insert_observation` 照常执行，`sqlite_store.py:353-354`），但该 run **不进 `events` 投影**（`query_eligible=0` 过滤，`sqlite_store.py:258`）。
  - **不伪造：** 不把不完整事件集以任何 outcome 标"成功"；不虚报 `events_emitted`。

#### 状态 C — 正常完成

- **触发：** `crawl()` 正常返回，且所有 `append_event` 成功，之后收尾。
- **收尾：** `handle.finish(outcome, events_emitted, 0, now)`，其中：
  - `outcome = "ok_with_output" if events_emitted > 0 else "ok_zero"`（合法 outcome，`audit_log.py:31`）；
  - **`events_emitted` 必须等于实际成功 append 的 Event 数量**（即 `RunHandle.events_recorded` 或循环中成功计数）——**不得虚报**（B1 要求）。若任何一条 append 失败，本状态便不再成立，转状态 B。
  - 结果：header + N×event + `run_meta(outcome)` → replay `status="complete"` → 若 0 corrupt + 有 meta → `query_eligible=1` → 合格 run 的 events 进入 `events` 投影。

**决策 4 的边界：** 决策 4 的"单点失败即整轮失败"作用于**状态 A**（crawl 抓取任一详情失败 → 整轮失败）。它**不**延伸到状态 B 的语义——append 已进入写日志阶段，属于"写日志工具链故障"，必须按 audit_log 的可重放语义（`abort_close` → incomplete）诚实留痕，而非伪装成一次"抓取失败"（full_failure）。

`run_szyyt.py` 的 try/except 结构（INFERENCE + CODE FACT）：

```python
run_id, handle = audit_log.start(...)          # 正序：先 header+fsync（audit_log.py:199）
try:
    events = szyyt.crawl(...)                  # 状态 A 的异常在此抛出 → except A
    for e in events:
        handle.append_event(e, observed_at)    # 状态 B 的异常在此抛出 → except B
    outcome = "ok_with_output" if events else "ok_zero"
    handle.finish(outcome, len(events), 0, now)  # 状态 C
except Exception:
    handle.abort_close()                       # 状态 B 与"无法 finish"一律 abort → incomplete
    raise
```

说明：`except` 统一走 `abort_close` 是最稳妥的**单一收尾点**——它天然涵盖状态 B（append 中途失败，绝对不能 finish 成 complete/full_failure），也涵盖状态 A 中"更偏好 full_failure"之外的兜底。若实现希望状态 A 用 `full_failure`（方案 A）而非 incomplete，可**在 except 内区分异常来源**：仅当异常在 `crawl()` 返回之前（A）且 handle 尚未 append 任何行时，才可选 `finish("full_failure", 0, 1, now)`；其余（append 过程中抛错 B）一律 `abort_close`。**两种写法都不允许让状态 B 落成 full_failure/ok_*/complete。**

> INFERENCE：状态 B 中，失败那条 append 会留下 seq 空洞（0,1,3…）。replay 按 `seq` 排序、不要求连续（`audit_log.py:253-256`），不破坏解析；run 以 `incomplete` 落库 → `query_eligible=0`，已成功 observations 保留但**不进 `events` 投影**，语义安全。

---

## 4. 文件新增清单（决策 5/6/8）

| 文件（全部新增，不改既有） | 职责 |
|---|---|
| `scripts/run_szyyt.py` | 单源运行入口：`crawl → audit_log → sqlite_store.rebuild → 打印验收计数`；CLI（见 §5） |
| `tests/test_phase2_szyyt_e2e.py` | 离线 E2E 测试矩阵（见 §6），复用 `fixtures/szyyt/*` |
| `PHASE2_S1_SINGLE_SOURCE_E2E_DESIGN.md`（本文件） | 设计文档 |

**需要的实现文件仅 `run_szyyt.py` 一个。** 论证：现有 `scripts/szyyt_smoke.py` 虽已调 `crawl()`，但它**不写 audit、无 `--audit-dir`、无 rebuild**（前节已核），无法承担"crawl→NDJSON→SQLite"闭环职责；直接改它会违反决策 6/约束"不改现有脚本或文件"（且不追加文件场景下亦无现成可复用单元）。`rebuild_sqlite.py` 是独立手动 CLI，可被复用为"只重建"路径，但**不驱动 crawl**。因此需要一个新入口把两段粘起来。

**不新增：** `runtime/`、`runtime/adapters/`、`szyyt_shim.py`、`query.py`、调度器。

---

## 5. CLI 设计（`scripts/run_szyyt.py`）

**路径解析（决定性 CODE FACT）：** 采用仓库多数脚本的稳定相对-`__file__` 约定（`os.path.join(os.path.dirname(__file__), "..", "chordin_event_crawler")`，见 `szbo_smoke.py:26` 之外的 `anticket_smoke.py:12` 等），使脚本**与 CWD 无关**。不要用 `rebuild_sqlite.py:29` 的 `sys.path.insert(0, ".")`（CWD 相关）或 `szyyt_smoke.py:7` 的 `"chordin_event_crawler"`（CWD 相关）。

```text
usage: run_szyyt.py --audit-dir DIR --out DB.sqlite [--offline]
                    [--fixtures-dir DIR] [--today YYYY-MM-DD]

--audit-dir DIR     本次运行专用空目录（决策 9）；会 mkdir(parents=True)（audit_log.py:204）
--out DB.sqlite     目标 SQLite 路径；rebuild 原子 os.replace 换入（sqlite_store.py:303-385）
--offline           离线模式：不触网，用 fixtures/szyyt/ 的 homepage.html + 详情页注入
                    crawl(home_html=…, fetcher=…, today=…)
--fixtures-dir DIR  覆盖 fixtures 根（默认 <包根>/fixtures/szyyt/）
--today YYYY-MM-DD  传给 crawl(today=…)；离线演示常用，缺省即 date.today()
```

行为要点：
- `--offline` 缺省时 `crawl()` 用默认 `fetcher=fetch`（**会触网**）。**首轮（决策 10）与测试一律走 `--offline`**；CLI 保留默认在线仅作日后手动 smoke 的扩展，但本设计交付与验收不依赖它。
- 正常路径打印：`RUN_ID / EVENTS_RECORDED / NDJSON=... / REBUILD(observations, events_projected, runs_rebuilt, files_skipped)`，模仿 `rebuild_sqlite.py:63-75` 与 `szbo_smoke.py:150` 的计数打印。
- 退出码：正常 0；异常按 §3.2 三状态收尾——状态 A（crawl 抛错）可选 `finish("full_failure",0,1,..)` 或 `abort_close`；状态 B（append 中途失败）**一律 `abort_close`（绝不 finish）**；`rebuild` 抛错单独处理 → 打印 `ERROR` 到 stderr → 返回 2（非 0），不伪造成功。
- `rebuild` 在进程内以 `from pipeline import sqlite_store; sqlite_store.rebuild(audit_dir, out)` 调用（**不 subprocess**），避免 `rebuild_sqlite.py` 的 `"."` CWD 依赖传播到本脚本。

**专用 audit_dir 关键点（决策 9）：** `sqlite_store.rebuild` 扫描 `audit_dir.glob("*.ndjson")`（`sqlite_store.py:335`），会吞入该目录下**任一**来源的 NDJSON。因此必须用**本次运行专用的空目录**，且不含任何其他来源文件，保证 `events_projected` 只反映 szyyt 本次 run（测试矩阵 §6.8 显式验证）。

---

## 6. 测试矩阵（`tests/test_phase2_szyyt_e2e.py`）

**前置约束：** 完全离线（决策 10），不访问真实网络，不改既有 fixture，不改冻结测试；fixture 复用 `fixtures/szyyt/`（含 `homepage.html` + 多份 `show_*.html` + `show_sold_out.html`，S0 已盘点 14 个文件）。

**fixture 注入方式（CODE FACT）：** 完全复用 `test_szyyt_adapter.py` 已证的离线模式——构造一个 `fetcher(url)` 从 fixture 读详情，把 `homepage.html` 作为 `home_html` 传入，`today` 固定为一个过去日期以让 `discover()` 全部通过（`discover(cutoff)` 过滤 `event_date < cutoff`，`szyyt.py:126`）。测试内用 `tmp_path` 建专用 audit_dir（天然为空、无其他来源文件）。

| # | 用例 | 断言 |
|---|---|---|
| T1 | **完整跑通**：fixture → crawl → NDJSON → rebuild | NDJSON event 行数 == crawl 返回数；三表行数与投影数一致（参照 `test_T1`） |
| T2 | **NDJSON 结构**：header/event/meta | header `type=run_header`+`status=STARTED`；event `obs_id=f"{run_id}:{seq}"`（audit_log.py:141）、`snapshot_hash` 正确（audit_log.py:101-104）；末行 `run_meta` outcome 合法 |
| T3 | **SQLite 三表** | `crawl_runs.query_eligible=1,audit_status=complete`；`observations` 每条 event_id/city/venue/event_date 与 Event 投影一致；`events` 表 = 合格 run + 非 NULL event_id 的三序最大（`sqlite_store.py:246-300`） |
| T4 | **`is_recommendable` 一致** | rebuild 的 `observations.is_recommendable` == `recommend.is_recommendable(Event(el_json))`（复用 `sqlite_store._derive_recommendable`，`sqlite_store.py:155-157`；参照 `test_T10`） |
| T5 | **空结果** | 用 `today` 设为未来（使 `discover` 全滤掉）→ crawl 返回 `[]` → `finish("ok_zero",0,0,..)` → rebuild 后 `crawl_runs.query_eligible=1`、`observations=0`、`events=0`（`_derive` 无行） |
| T6 | **状态 A：crawl 整轮失败** | 注入一个对某详情 URL raise 的 fetcher → `crawl()` 抛异常（尚未 append 任何 Event）→ `finish("full_failure",0,1,..)` → rebuild 后该 run `outcome=full_failure`、`query_eligible=1`（日志结构合格）但 `observations=0`、`events=0`（零事件投影）。聚焦"`query_eligible=1` ≠ 抓取成功" |
| T7 | **rebuild 确定性** | 同一 audit_dir rebuild 两次到两个 out，逐表非 `rebuilt_at` 列一致（复用 `test_T11` 写法，`sqlite_store.py` 排序+INSERT OR REPLACE） |
| T8 | **专用目录不混源** | 在同一 audit_dir 仅放 szyyt 本次 run；`crawl_runs` 仅 1 行、source=="szyyt"；另以 `szdjy-*.ndjson` 手动放入会为该源建行（对照 `test_T1` 多源行为）——证明"专用空目录"保证唯一来源（决策 9） |
| T9 | **`run_id`/文件名** | NDJSON 文件名 `szyyt-<uuid>.ndjson`；run_id 取自 `audit_log.start` 返回值而非文件名（replay 以 header 为准，`test_T1a`）；`_safe_prefix("szyyt")=="szyyt"`（audit_log.py:64-67） |
| T10 | **状态 B：append 中途失败（定向）** | ①**先正常调用 `audit_log.start(...)` 让 header 写入完成**（`start()` 内部会调 `_write_all` 写 header，`audit_log.py:222`）——**此 header 写入已在安装补丁前完成、不计入故障注入计数**。②`start()` 返回后**再** `monkeypatch.setattr(audit_log, "_write_all", boom)`，计数器从 0 开始，**只统计后续 append 阶段的 `_write_all` 调用**。③fixture 返回 ≥3 个 Event；补丁的 boom：第 1、2 次调用原样执行原始 `_write_all`（前 2 个 `append_event` 成功写入），**第 3 次调用 raise `OSError`——该次对应第 3 个 `append_event()`**（因 `start()` 的 header 写已完成且未计，故计满 3 即第 3 个 append）。④捕获异常后 `abort_close()`，**不得 `finish()`**。注：`append_event` 经模块级 `_write_all(fd,...)` 写盘（`audit_log.py:156`，调用时按模块全局名解析），是可稳定注入的缝，**无需修改 audit_log.py**（仿 `test_T15` 对 `sqlite_store._insert_observation` 的 monkeypatch 先例）。断言：①NDJSON 有 1 条 header、**2 条成功写入的 event 行**、**无 run_meta**；②`replay()` `status="incomplete"`（`audit_log.py:259`）；③rebuild 后该 run `observations=2`（已成功写入保留）、`query_eligible=0`（`sqlite_store.py:178-179`）、`events=0`（不完整 run 不进投影，`sqlite_store.py:258`） |

> 测试在 `Path(__file__).parents[1]`（包根）作为 CWD 运行（一致 pytest rootdir，`pyproject.toml [tool.pytest.ini_options] testpaths=["tests"]`），使 `from pipeline import sqlite_store, audit_log` 与 `os.path.dirname(__file__)/fixtures` 均可解析。

---

## 7. 风险与已知限制

| 项 | 类型 | 说明 / 缓解 |
|---|---|---|
| 单点失败即整轮失败（决策 4） | INFERENCE | `crawl()` 无 per-show 容错（`szyyt.py:374-377`）。已接受；状态 A 用 full_failure（或兜底 abort_close → incomplete）如实记；**状态 B 一律 abort_close → incomplete，不用 full_failure**；不进入 per-event 隔离 |
| append_event 中途失败（状态 B）留空洞 seq | CODE FACT + INFERENCE | `_write_all` OSError → re-raise（audit_log.py:155-161）；**必须 `abort_close()` → incomplete → `query_eligible=0`**，已成功 observations 保留但不进 `events` 投影（B1）；**不得 `finish(full_failure)`**（那会把不完整 run 标成 complete） |
| `audit_log.SOURCE="szdjy"` 死常量 | CODE FACT | 无碍（文件名/源取自 `start()` 参数经 `_safe_prefix`）；但易误读，本设计在注释中说明，不改代码 |
| rebuild 会吞目录内他源 NDJSON | CODE FACT | 决策 9 专用空目录规避；§6.9 显式验证 |
| **是否已有真实 szyyt audit 历史 / 目标 DB 是否已存在** | **UNKNOWN** | 本设计未创建 DB、未查现网文件。首轮仅重建专用 audit_dir → 全新 out DB；不对既有覆盖作任何假设 |
| rebuild 是全量而非增量 | CODE FACT | 每次 `rebuild` 从 NDJSON 全量重算（sqlite_store.py:303-385）。单源首轮可接受；增量/查询 API 属后续 S |
| `crawl()` 默认在线（无 --offline 时） | CODE FACT | 首轮与测试强制 `--offline`；在线为日后扩展，不在交付/验收范围 |
| 时区/observed_at 生成 | CODE FACT | `now_local_iso()`=本地含 tz 偏移（audit_log.py:92-93）；事件 `last_updated` 由 `build_event(fetched_at=)` 决定，测试可传固定值保证确定性（`test_szyyt_adapter.py:84` 先例） |

---

## 8. 实施步骤

1. **新增 `scripts/run_szyyt.py`**（见 §5）：相对-`__file__` sys.path；`--audit-dir/--out/--offline/--fixtures-dir/--today`；try/except 包裹整链；**按 §3.2 三状态收尾**（状态 A 可选 full_failure、状态 B 一律 abort_close、状态 C 合法 outcome+如实 events_emitted）；进程内 `sqlite_store.rebuild`；非 0 退出码。
2. **新增 `tests/test_phase2_szyyt_e2e.py`**（见 §6）：T1–T10；完全离线 fixture 驱动；`tmp_path` 专用 audit_dir。
3. **本地跑**：`cd <包根> && python -m pytest tests/test_phase2_szyyt_e2e.py`；并跑既有 `test_szyyt_adapter.py`、`test_v16_audit_log.py`（含 7 文件 SHA-256 冻结测试 `test_frozen_core_seven_files_sha256_unchanged`）、`test_v18_phase1_sqlite_rebuild.py` 确认零回归。
4. 交付本设计文件 + SHA-256，停止，等待独立审查与负责人授权后再实施（"等待实施授权"）。

> 注：本任务仅产出设计文件，未进入实现。第 8 节为后续获批后的实施序，非本次动作。

---

## 9. 验收标准

1. `tests/test_phase2_szyyt_e2e.py` 离线全绿（T1–T10），不触网。
2. 既有相关测试零回归：`test_szyyt_adapter`、`test_v16_audit_log`（含冻结 7 文件）、`test_v18_phase1_sqlite_rebuild`。
3. `crawl → NDJSON → SQLite` 中 NDJSON event 行数、SQLite `observations` 数、`events` 投影数关系一致（对照 `RebuildResult`）。
4. `observations.is_recommendable` == `recommend.is_recommendable(Event(json))`。
5. **三状态区分正确（B1）：** 状态 A（crawl 整轮失败）→ `finish("full_failure",0,1,..)`，`query_eligible=1` 但零事件投影（`query_eligible` 只表日志结构合格、非业务成功）；状态 B（append 中途失败）→ `abort_close()` → `incomplete` → `query_eligible=0`，已成功 observations 保留但不进 `events` 投影；状态 C（正常）→ 合法 outcome 且 `events_emitted` = 实际成功 append 数、不虚报。任何失败路径都**不**标成 `ok_*`/complete 成功。
6. 重复 rebuild 确定性（除 `rebuilt_at`，三表内容一致）。
7. 专用 audit_dir 只产生单一来源（szyyt）的 run。
8. 未修改任何既有代码/测试/adapter/schema/冻结接口/NDJSON/数据库；未创建除本设计文件与（实施获批后的）`run_szyyt.py`+测试之外的文件。

---

## 10. 文件修改边界

**本次（设计阶段）：**
- 新增/修订：`PHASE2_S1_SINGLE_SOURCE_E2E_DESIGN.md`（唯一产物；B1 修订后重新生成 SHA-256）
- 修改（设计文档之外）：**无**（任何既有文件均未触碰）

**后续实施（待授权）：**
- 新增：`scripts/run_szyyt.py`、`tests/test_phase2_szyyt_e2e.py`
- 修改：**无**（不含任何 adapapter、pipeline、models、sources、既有 smoke/CLI、冻结文件、NDJSON、DB）

**明确不改：** `sources/szyyt.py`、`pipeline/audit_log.py`、`pipeline/sqlite_store.py`、`scripts/rebuild_sqlite.py`、`models/event.py`、7 个 Frozen Core（`test_v16_audit_log.py:1131-1146`）、任何既有 fixture、既有测试。

---

## 附 A. 设计文件 SHA-256 与文件清单

- **本次（B1 修订后）返回件：** `PHASE2_S1_SINGLE_SOURCE_E2E_DESIGN.md`（初版 → B1 修订，仅此文件被改动）

- **修改前后文件清单：**
  - 修改前存在、本次被修改：**无**（本次只修订了本设计文档自身）
  - 修改前存在、本次被读取（只读，未改）：`sources/szyyt.py`、`pipeline/audit_log.py`、`pipeline/sqlite_store.py`、`pipeline/dedup.py`、`pipeline/classify.py`、`pipeline/lifecycle.py`、`pipeline/validate.py`、`pipeline/recommend.py`、`models/event.py`、`models/raw_candidate.py`、`scripts/rebuild_sqlite.py`、`scripts/szyyt_smoke.py`、`scripts/szbo_smoke.py`、`scripts/szdjy_smoke.py`、`tests/test_szyyt_adapter.py`、`tests/test_v16_audit_log.py`、`tests/test_v18_phase1_sqlite_rebuild.py`、`fixtures/szyyt/*`、`RUNTIME_DATA_LAYER_ARCHITECTURE_PROPOSAL.md`、`pyproject.toml`
  - 本次新增：**无**（仅修订既有设计文档）

- **设计文件 SHA-256：** 见本对话回复末尾（由外部/审查方对磁盘文件复核；为避免「哈希行自引用」，文件内不内嵌自身哈希）。

**声明：** 本次（B1 修订）没有修改任何代码、测试、配置、数据库、NDJSON、Frozen Core 或既有设计文档（除本设计文档自身被修订）；未实施任何代码或测试。

---

## 附 B. B1 修订记录

针对 Qwen 独立审查的 **BLOCKER B1**，本设计文档修订如下章节（仅文档，无代码实施）：

| 章节 | 修订内容 |
|---|---|
| 头部元信息 | 标注「B1 局部修订」与审查前置 |
| **§3.2 三种状态区分** | 原 §3.2/§3.3 合并重写为「状态 A（crawl 整轮失败）/ 状态 B（append 中途失败）/ 状态 C（正常完成）」三态明确区分；**修正核心错误**：状态 B 中途失败**不得** `finish("full_failure")`，必须 `abort_close()` → incomplete → `query_eligible=0`；明确 `query_eligible=1` 仅表日志结构满足投影条件、**不等价**抓取业务成功；补充 try/except 单一收尾点 + 可选 full_failure 的判定条件 |
| **§3.1 正常流转** | 明确 `events_emitted` 必须等于实际成功 append 数、不虚报（状态 C） |
| **§5 行为要点（异常收尾）** | 退出码/异常描述从「一律 full_failure」改为「状态 A 可选 full_failure、状态 B 一律 abort_close、rebuild 单独处理」 |
| **§6 测试矩阵** | T6 收敛为专测状态 A（`query_eligible=1` 但零事件投影）；**新增 T10 定向测试**（状态 B：fixture ≥3 Event，monkeypatch `audit_log._write_all` 第 3 次抛错 → 前 2 成功写入、第 3 失败 → abort_close → incomplete → observations=2、query_eligible=0、events=0）；并说明 `_write_all` 是模块级可稳定注入缝、**无需修改 audit_log.py** |
| **§8 实施步骤** | 步骤 1/2 措辞同步三状态语义与 T1–T10 |
| **§9 验收标准** | 第 1/5 条改为 T1–T10 与三状态区分验收 |
| **§7 风险表** | append 中途失败一行改为「必须 abort_close，不得 full_failure」 |
| **§10 / 附 A** | 文件边界与清单改为「仅修订设计文档自身」，无法码实施 |

---

## 附 C. T10 off-by-one 修订记录

针对 T10 `_write_all` 故障注入的 off-by-one 问题（`audit_log.start()` 自身会调用一次 `_write_all` 写入 header，因此「安装补丁后再计 3 次」会把第 3 次落到第 2 个 `append_event`），本设计改动如下（仅文档，无代码实施）：

| 章节 | 修订内容 |
|---|---|
| **§6 T10** | 明确故障注入**必须在 `audit_log.start()` 之后**安装：①先正常 `start()` 让 header 写入完成（不计入计数）；②`start()` 返回后再 `monkeypatch.setattr(audit_log, "_write_all", boom)`，新计数器从 0 开始只统计 append 阶段；③第 1、2 次原样执行（前 2 个 `append_event` 成功）、第 3 次抛 OSError（对应第 3 个 `append_event`）；④捕获后 `abort_close()`（不得 `finish()`）。预期结果更新为：NDJSON = 1 header + **2 条 event 行** + 无 run_meta；replay=incomplete；observations=2；query_eligible=0；events 投影空 |
| 头部元信息 | 追加「T10 off-by-one 修订」标注 |

**一致性核对（§3/§5/§7/§8/§9）：** 三态语义未变——T10 仍属状态 B（append 中途失败 → `abort_close` → incomplete → `query_eligible=0`，已成功 observations 保留）；本修订只纠正注入计数使"失败点"精确落在第 3 个 append，不影响 §3 状态 B 描述、§5 异常收尾、§7 风险、§8 步骤、§9 验收的任何结论。未新增抽象、未改其他测试设计。

---

*本设计为只读架构与实施规划产物，未实施、未改任何代码/数据/冻结基线。等待独立审查与负责人授权后再进入实施阶段。*
