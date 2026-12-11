# M3-S3-S1 — SZBO 第三来源 Runtime 实施报告

**任务：** 依 M3-S3-S0 只读调查与设计，为 SZBO（深圳滨海演艺中心）接入第三来源 Runtime。
**日期：** 2026-11-14
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**状态：** 实施完成 + 独立复核后（独立复核见 `M3_S3_S1_SZBO_RUNTIME_INDEPENDENT_REVIEW.md`）；冻结候选记录见 `M3_S3_S1_SZBO_RUNTIME_FREEZE_RECORD.md`（仅复核通过后成立）。

---

## 1. 新增 / 修改文件清单

| 文件 | 类型 | 说明 |
|---|---|---|
| `M3_S3_S0_SZBO_RUNTIME_READONLY_INVESTIGATION_AND_DESIGN.md` | **修改（修正）** | 依本轮核对修正既有设计报告的问题，非重写（见 §3） |
| `scripts/run_szbo.py` | **新增** | SZBO Runtime 唯一入口（main()），镜像 run_szso.py 三态收尾 |
| `chordin_event_crawler/tests/test_m3_szbo_runtime_e2e.py` | **新增** | 离线 E2E，场景 E1–E9d（12 测试） |

**未修改**（冻结/既有，经确认原样）：Event Schema、Frozen Core 7 文件、M2 冻结设计、`sources/szbo.py`、`pipeline/audit_log.py`、`pipeline/sqlite_store.py`、SZSO/LeYou Runtime 及冻结记录、既有 fixtures。

**合规：** 未访问网络；未覆盖/重建既有持久数据（测试全在 pytest `tmp_path`，已清理）；未做 SHA-256/哈希/字节数/行数核验；未新增框架/配置系统/通用抽象层；未提前提取共享 helper；未为覆盖测试修改 SZBO adapter；未伪造 Event 输出。

---

## 2. 新增 Runtime 概要（`scripts/run_szbo.py`）

全链（镜像 run_szso/run_leyou）：`szbo.crawl(calendar_fetch, sessions_fetch, prices_fetch, today)` → `audit_log.start`（先建头 + fsync）→ 逐 Event `append_event` → `finish(outcome, real_count, …)` / `abort_close` → `sqlite_store.rebuild`。

### 2.1 三态收尾（M2 §3.3）
- **State A**：`crawl()` 在任意 append 前抛（`crawled_events is None`）→ `finish("full_failure", 0, page_errors=1, …)`，零事件行，run_meta 完整（query_eligible 可=1）。
- **State B**：append 中途失败（**含首次 append**，`crawled_events` 非 None）→ **必须** `abort_close()`（绝不 finish）→ replay=incomplete → query_eligible=0。
- **State C**：正常完成 → `finish(outcome, events_written, …)`；`events_emitted` = 实际成功 append 数，绝不虚构。

State A/B 判定用 `crawled_events is None`（同 SZSO R2 边界）：空列表 `[]` 非 None → ok_zero；None → State A。首次 append 失败（events_recorded==0 但 crawled_events 非 None）判定为 **State B**，非 State A。

### 2.2 Discovery：Route-A UNKNOWN
`szbo.discover` 单月 `SzboError` 被静默 continue（szbo.py:224-228），且 `_MONTH_HORIZON=10`（szbo.py:78）为有界上限非权威全档契约 → 完整度**不可观测** → 恒报 **UNKNOWN**，绝不 COMPLETE、不伪造 PARTIAL/FAILED。`_DISCOVERY_STATUS_ROUTE_A = "UNKNOWN"`。

### 2.3 Event Build：只 OK/FAILED
SZBO 的逐条隔离仅在 **fetch seam**（session 抛 → 跳过该剧目；price 抛 → 降级 UNKNOWN），**无 build 层隔离** → `_build_from`/validate 异常会全 crawl 抛 → State A `full_failure`，绝不 `partial_failure`。

### 2.4 Detail（Route-X wrapper，四态观测 prices enrichment）
`_make_price_wrapper` 包 `prices_fetch`，逐次计数：`calls / valid / no_supplement / failures`。
- fetch 抛 → `failures += 1` 后重抛（adapter 内部仍降级，wrapper 在重抛前先计数）。
- body 成功但解析出无票态/无价 → `no_supplement`（调用成功，非错误）。
- **body 解析失败（畸形 JSON）→ `failures += 1`**（确认的 enrichment 加工失败 → DEGRADED，而非静默 UNKNOWN）——本轮独立复核发现的真实缺陷，已修复并 E9d 钉死。
- `FULL`（全部调用均有有效补充证据）/ `DEGRADED`（任一确认失败或部分 no_supplement）/ `UNKNOWN`（无失败亦无有效证据）。DISCOVERY_ONLY 不适用（prices 恒尝试）。

### 2.5 query_eligible / source_key
- `query_eligible` 由冻结 `sqlite_store._insert_crawl_run` 派生（=1 ⇔ audit_status==complete 且 corrupted_lines==0），仅作日志/投影资格，**非运行成功、非可推荐性**。
- **source_key 不输出**：`crawl()` 不把 `session_id` 带到 Event/Runtime，提供需改接口或重解析，非必要 → 不改 `audit_log` 接口、不改 adapter。

### 2.6 CLI
`--audit-dir/--out/--today/--offline/--fixtures-dir`；`--offline` 注入 fixture 三 seam（calendar/sessions/prices），默认 fixtures 窗口内 `--today` 产 8 Events。测试统一 `--today 2026-10-14`（U5 固定窗口内日期，防全被 past 滤掉）。

---

## 3. S0 设计报告的修正（非重写）

| # | 修正内容 | 依据 |
|---|---|---|
| 1 | 日期 `2026-11-15` → **`2026-11-14`** | 实际任务时间，禁未来日期 |
| 2 | **State A 注入方式**：原「注入某 session price / build 抛」**有误**——sessions/prices 抛 `SzboError` 被 adapter 分别捕获（跳过/降级），不使 crawl 整体抛；**唯一可靠注入=畸形 calendar body**（`parse_calendar`→`_decode_d` 抛在 discover 的 try 外层，不被吞）→ crawl 抛。 | 实证（§10-2） |
| 3 | S1 detail=FULL 由实据确立（8 会话均有有效 ON_SALE 票价证据），非 smoke 假设 | fixture 实测 |
| 4 | Route-X wrapper 计数核实：adapter 内部捕获不吞 wrapper 计数（先计数再重抛）；畸形 price body 亦为确认失败（本轮修复） | 复核 §10-4 + S1 修复 |
| 5 | source_key 定案：**不输出**（§3 行 + U3 行） | 任务规则 7 |
| 6 | Discovery 保留 UNKNOWN，复查无 M2 冲突 | §10-6 |
| 7 | 新增 §10「本版修正与实证核实」；原 §10/§11 → §11/§12 | — |

---

## 4. 测试执行记录（真实命令 + 真实结果）

### 4.1 SZBO Runtime E2E（新增，命令行驱动 main()）
```
python -m pytest chordin_event_crawler/tests/test_m3_szbo_runtime_e2e.py -v
```
**12 passed / 0 failed / 0 skip**（含复核后补的 E9d）。

| 场景 | 验证点 | 结果 |
|---|---|---|
| E1 | ok_with_output, discovery=UNKNOWN, detail=FULL, q=1, 8 事件 | PASSED |
| E2 | today 出窗口 → ok_zero, q=1, 0 行 | PASSED |
| E3 | discovery UNKNOWN 且绝不 COMPLETE/PARTIAL | PASSED |
| E4 | State A（畸形 calendar）→ full_failure, 0 事件, 0 投影 | PASSED |
| E5 | State B 中途 append 失败 → abort, incomplete, q=0 | PASSED |
| E6 | State B 首次 append 失败 → State B（非 A）, 0 obs, q=0 | PASSED |
| E7 | rebuild 失败 → finish 已完整, rebuild 单独报错, DB 不动 | PASSED |
| E8 | replay/rebuild 确定性（除 rebuilt_at） | PASSED |
| E9a | detail=FULL（valid=8, failures=0） | PASSED |
| E9b | detail=DEGRADED（丢 1 price fixture → failures=1） | PASSED |
| E9c | detail=UNKNOWN（空 price body, valid=0, failures=0） | PASSED |
| E9d | detail=DEGRADED（畸形 price body → 确认失败计数, 8 事件仍建, 1 UNKNOWN+7 ON_SALE） | PASSED |

### 4.2 SZBO adapter 回归（确认 adapter 未动仍过）
```
python -m pytest chordin_event_crawler/tests/test_szbo_adapter.py -q   # 15 passed
```

### 4.3 三 Runtime 联合（SZBO+SZSO+LeYou）+ adapter
```
python -m pytest chordin_event_crawler/tests/test_m3_szbo_runtime_e2e.py chordin_event_crawler/tests/test_m3_szso_runtime_e2e.py chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py chordin_event_crawler/tests/test_szbo_adapter.py -q
```
**48 passed / 0 failed / 0 skip**（12+11+10+15）。

### 4.4 全量 pytest
```
python -m pytest -q
```
**1264 passed / 3 failed / 1 skipped**。
- 3 失败均为**既有 `test_v18_*` CLI 子进程 GBK `UnicodeDecodeError`**（`test_v18_decision_report.py` / `test_v18_review_history_view.py` / `test_v18_review_summary.py`）——与 M3/SZBO 无关，不触碰本次改动文件，为已知环境性限制（Phase 2 S2 记录一致「1179 pass/3 既有 GBK 失败不变」）。
- 我的改动相对既有基线增加 1 个 pass（E9d）；无新增失败/回归。

---

## 5. 结论

- **SZBO 第三来源 Runtime 实施完成**：`scripts/run_szbo.py` 全链可用，未改任何冻结/adapter/既有运行数据。
- **修正了 S0 设计报告的真实问题**（日期、State A 注入、detail 实证、source_key 定案），未重写。
- **独立复核发现 1 个真实缺陷并已修复**（畸形 price body 未计入 failures → 静默 UNKNOWN；改为确认失败→DEGRADED，E9d 钉死）。
- **测试全部真实执行**，结果如实报告；未声称未执行测试已通过。
- 详细独立复核与冻结候选见配套报告。

**合规声明：** 新增 2 文件 + 修正 1 既有设计文档；未改 Event Schema / Frozen Core / M2 冻结设计 / SZBO adapter / SZSO / LeYou / 冻结记录；未访问网络；未覆盖或重建既有持久数据（测试产物均在 pytest 临时目录，已清理）；未做哈希/字节/行数核验；未新增通用抽象层；未提前抽取共享 helper；如实报告测试结果。

**暂停点：** 未启动第 4 来源，等待负责人集中验收。
