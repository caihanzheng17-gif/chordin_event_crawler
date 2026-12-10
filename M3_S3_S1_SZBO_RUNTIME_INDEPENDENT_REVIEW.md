# M3-S3-S1 — SZBO Runtime 独立只读复核报告

**任务：** 对 M3-S3-S1 SZBO 第三来源 Runtime 实施（`scripts/run_szbo.py` + `test_m3_szbo_runtime_e2e.py` + S0 报告修正）作独立只读复核。
**日期：** 2026-11-14
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**复核性质：** 只读复核；不含对冻结文件/adapter 的改动；复核中发现的问题在「只改新代码」前提下由实施方修复并补测。

---

## 1. 复核方法

对新增 `scripts/run_szbo.py` 与 `chordin_event_crawler/tests/test_m3_szbo_runtime_e2e.py` 逐行审查，对照冻结 M2 设计（`M2_MULTI_SOURCE_RUNTIME_DESIGN.md`）、SZSO Runtime（`scripts/run_szso.py` 参考实现）、以及 M3-S3-S0 设计结论。不依赖 smoke 结果；关键语义（State A 注入、detail 三态、wrapper 计数）逐一核对代码路径并结合 E2E 实证。

**范围约束遵守：** 未改 Event Schema / Frozen Core 7 文件 / M2 冻结设计 / `sources/szbo.py` / `pipeline/audit_log.py` / `pipeline/sqlite_store.py` / SZSO / LeYou / 冻结记录 / 既有 fixtures；未访问网络；未覆盖或重建既有持久数据；未做哈希/字节/行数核验。

---

## 2. 逐项合规与正确性结论

| # | 项 | 结论 | 说明 |
|---|---|---|---|
| R1 | **不修改冻结/既有** | ✅ PASS | 新代码仅 run_szbo.py 与测试；adapter/audit_log/sqlite_store/M2/SZSO/LeYou 均未动（§4.2/4.4 回归证明不改亦不回归） |
| R2 | **State A/B/C 三态** | ✅ PASS | `crawled_events is None`（同 SZSO R2）正确区分空列表与 None；首次 append 失败=State B（E6 直接验证，断言 err 含 state-B 非 state-A） |
| R3 | **Discovery=Route-A UNKNOWN** | ✅ PASS | 恒 UNKNOWN，绝不 COMPLETE/PARTIAL；与 SZSO 一致；无 M2 冲突 |
| R4 | **event_build 只 OK/FAILED** | ✅ PASS | 实现未把 fetch 层隔离描述成 build 层容错；build 失败全 crawl 抛→State A full_failure（E4），绝不 partial_failure |
| R5 | **Detail Route-X 四态** | ✅ PASS（含 1 处已修复缺陷，见 §3） | FULL/DEGRADED/UNKNOWN 均有 E2E 实证（E9a–E9d）；畸形 price body 计数缺陷已在复核中发现并修复 |
| R6 | **query_eligible 语义** | ✅ PASS | = complete 且 corrupt==0，未误当成功；E4/E5/E6 实证 various 取值 |
| R7 | **source_key 不输出** | ✅ PASS | `crawl()` 不带 session_id 到 Event，不硬造；不改 audit_log 接口 |
| R8 | **无通用抽象 / 不抽共享 helper** | ✅ PASS | run_szbo 独立镜像，未新增 run_source 公共函数、未抽 helper |
| R9 | **测试直驱 Runtime 入口** | ✅ PASS | 12 测试全走 `run_szbo.main([...])` 全链，非孤立调 helper |
| R10 | **测试用临时目录、不触持久数据** | ✅ PASS | 全在 pytest tmp_path；真实 fixtures 仅只读复制进 tmp |
| R11 | **不伪造 Event 输出** | ✅ PASS | events_emitted=实际 append 计数；8 事件来自真实 fixture 三 seam |
| R12 | **如实报告测试** | ✅ PASS | 结果均来自本次真实执行（见实施报告 §4） |

---

## 3. 必须修正的问题（真实缺陷，已修复）

### D-1（重要）：畸形 price body 未被计为确认失败 → 静默 UNKNOWN
**位置：** `run_szbo.py` `_make_price_wrapper`（复核时）。
**缺陷：** `_has_valid_supplement(body)` 的调用在 `wrapped` 的 `try/except Exception`（仅包 fetch）**之外**。当 price body 为畸形 JSON 时，`szbo.parse_prices` 在 `_has_valid_supplement` 内抛 `SzboError`，**未被 wrapper 捕获计数**，随后异常传播到 adapter `build_events` 使该 session 降级。此时 evidence 为 `calls=1, failures=0, valid=0, no_supplement=0` → `_detail_status` 落入兜底返回 **UNKNOWN**；而畸形/不可解析 body 是**确认的 enrichment 加工失败**，应计 `failures+=1` → **DEGRADED**。`_has_valid_supplement` 内旧注释「counted as failure by the wrapper's except, which catches before it gets here」也是**错误的**（该 except 并不包裹此调用）。
**失败场景：** 某音乐会 price 端点返回 HTML 错误页/畸形 JSON（live 可达）→ wrapper 报 UNKNOWN 而非 DEGRADED，detail 可观测性失真。
**修复：** `wrapped` 内将分类调用包入 `try/except szbo.SzboError`，捕获时 `failures += 1` 后重抛（adapter 仍降级），并使验证者函数不再可能误标；E9d 新增钉死（畸形 price → `DETAIL:DEGRADED`, `valid=7, failures=1`, 8 事件仍建, 1 UNKNOWN + 7 ON_SALE）。修复后 E9a–E9d 全绿。

---

## 4. 非阻断观察（已知 / 有意，不阻塞）

| # | 观察 | 说明 |
|---|---|---|
| C-1 | **State A `page_errors=1`** | SZBO 无「页」概念（月扫描），以 1 表示传播失败微高估；继承 SZSO 同源非阻断项（M3-S1-R2 C-2）。 |
| C-2 | **纯 build 失败未独立命中** | `_build_from`/validate 异常在正常 fixture 下不触发；State A 经畸形 calendar 注入验证的是「crawl 传播的异常」边界，**非**纯 build 异常本身（U4，与 SZSO/乐游同源非阻断）。 |
| C-3 | **fixture 窗口需固定 --today** | 2026-10..2027-01；测试统一 `--today 2026-10-14`（U5）。默认在线路径 `date.today()` 无需窗口。 |
| C-4 | **test_v18_* 3 失败为环境性** | GBK `UnicodeDecodeError` CLI 子进程读输出，与 M3/SZBO 无关（全量 1264 pass 中仅这 3 项既有失败）。 |
| C-5 | **`_EMPTY_CALENDAR` 为离线专用占位** | 仅离线 calendar_fetch 缺失月份时返回；不影响在线路径。 |

---

## 5. 结论

**`PASS_WITH_CONCERNS`（非阻塞，须修正项已全部修复）。**

- 复核发现的 **1 个真实缺陷（D-1，畸形 price body 未计 FAIL / 静默 UNKNOWN）已修复并补测钉死**；无其他必须修正问题。
- 实现与冻结 M2 设计、SZSO 参考、S0 设计一致；State A/B/C、Discovery UNKNOWN、event_build OK/FAILED、Detail Route-X、query_eligible、source_key 不输出均正确。
- 非阻断项 C-1/C-2 继承自两既接 Runtime 的已知项；C-3 为测试时序注意；C-4 为环境性；C-5 为离线占位。
- **复核通过**，可作为**冻结候选**（冻结记录另行成立）；**不计为跨源汇总前的最终结论**，交由负责人集中验收。

**合规声明：** 本次为只读复核；仅在「只改新代码」前提下向实施方反馈 1 个真实缺陷由实施方修复并补测，未在此阶段改动冻结/既有文件；未运行网络采集；未覆盖既有持久数据；未做哈希/字节/行数核验。
