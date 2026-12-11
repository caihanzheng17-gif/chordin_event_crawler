# PHASE2_S3_READ_ONLY_AUDIT_PROPOSAL

**文档类型：** Phase 2 S3 单源运行价值审计方案（只读）
**日期：** 2026-11-06
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler\`
**前置：** Phase 2 S0（只读审计）、S1（设计，已冻结）、S2（单源 E2E 运行链路，已实现）
**范围：** 只读调查 + 事实核对 + 方案编写；**未修改任何代码 / 测试 / 数据库 / NDJSON / 既有文档**；**未执行真实联网采集**。
**结论：** **PASS_WITH_CONCERNS**（价值评估的"运行价值"维度当前无法直接实证，但链路、测试、指标口径、受控采集前置条件均已具备；关键缺口是**尚无任何真实运行产生的 NDJSON/SQLite** 与 **DISCOVERY=PARTIAL** 的覆盖限制）

---

## 0. 结论先行

1. S2 交付状态**已核实**：`scripts/run_szyyt.py` 与 `tests/test_phase2_szyyt_e2e.py` 存在，SHA-256 与 S2 交付记录一致；S1 设计 SHA 一致（§1）。
2. 运行链路（crawl → NDJSON → SQLite）的结构与异常语义**均已由代码 + T1–T10 证实**（§3、§4、§5）。
3. **关键客观事实：磁盘上不存在任何真实运行产生的 audit NDJSON 或 SQLite**（§2.2）。因此"单源采集链路是否具备实际运行价值"目前**只能从离线 fixture 样本 + 既有实采报告推断，无法用真实运行数据直接验证**。这是 S3 判断"运行价值"的直接障碍，也是受控真实采集成为必需前置的原因。
4. 基于 pre-existing 的 2026-09-22 实采记录（`V14_B3_S1_SZYHT_IMPLEMENTATION_REPORT.md`）与离线 10 条真实 fixture 样本，szyyt 主源具备**基础采集价值**（场馆/票价/购票归属），但有 `DISCOVERY=PARTIAL`、多数 `ticket_status=UNKNOWN`、曲目缺失（乐团场）等 **PASS_WITH_CONCERNS** 级限制（§2.4、§6）。
5. 本轮**未实施任何建议操作**；受控真实采集、指标计算脚本、重复识别等均列于"需要另行授权"（§8）。

---

## 1. 已核实事实及代码位置

### 1.1 S2 交付文件与 SHA（2026-11-06 实测磁盘）

| 文件 | SHA-256 | 与 S2 交付一致性 |
|---|---|---|
| `scripts/run_szyyt.py` | `68f156ffc99df68f82d7fd6bfa8395356fe79030f9ce98d53915714ebd3ad2b8` | ✅ 一致 |
| `chordin_event_crawler/tests/test_phase2_szyyt_e2e.py` | `da979454a3e73f09db911c9b2b63dc931f6d20edd6d4b79f4867036f60585be4` | ✅ 一致 |
| `PHASE2_S1_SINGLE_SOURCE_E2E_DESIGN.md`（S1 设计） | `5fef68f500e63a6ebe9de67658be0aa90b1187093701dc2de1c7aa74d6a2e55e` | ✅ 一致 |

### 1.2 `scripts/run_szyyt.py` 实际运行流程（已通读全文件）

- **入口** `main()`；CLI 参数：`--audit-dir`（必填）、`--out`（必填）、`--offline`、`--fixtures-dir`、`--today`（`run_szyyt.py:88-100`）。
- **代码根解析**：`os.path.join(os.path.dirname(__file__), "..", "chordin_event_crawler")`，相对 `__file__`、CWD 无关（`run_szyyt.py:48`）。
- **调用链**（`run_szyyt.py:121-203`）：
  1. `audit_log.start(source="szyyt", ...)` 先建 header + fsync（`run_szyyt.py:124-130`）；
  2. `szyyt.crawl(home_html=…, fetcher=…, today=…)`，`--offline` 时用 `_load_offline`（本地 fixture 注入，不触网；`run_szyyt.py:61-79,140-145`），否则默认在线（`run_szyyt.py:145`）；
  3. 逐条 `handle.append_event(e, now)`，计 `events_written`（实际成功 append 数）（`run_szyyt.py:147-151`）；
  4. 正常收尾 `handle.finish(outcome, events_written, 0, now)`，`events_emitted`=实际成功数（`run_szyyt.py:153-156`）；
  5. 进程内 `sqlite_store.rebuild(audit_dir, out_db)`（`run_szyyt.py:188-194`）。
- **三状态异常收尾**（`run_szyyt.py:158-186`）：
  - 状态 A（crawl 抛错且未 append 任何行，`handle.events_recorded==0 and crawled_events is None`）→ `finish("full_failure", 0, 1, now)`，返回非 0；
  - 状态 B/dax（append 途中失败，`crawled_events` 非 None 或 `events_recorded>0`）→ **一律 `abort_close()`**（绝不 finish），返回非 0；
  - rebuild 单独 try，失败返回 2。
- 退出码：正常 0；header 失败 1；rebuild 失败 2；crawl/append 失败 3。

### 1.3 NDJSON Audit Log 结构与状态（`pipeline/audit_log.py`）

- 行类型：`run_header` / `event` / `run_meta`（`audit_log.py:212-221,136-147,172-181`），每行 JSON、`ensure_ascii=False + sort_keys`（`audit_log.py:96-99`）。
- `OUTCOMES = {"ok_with_output","ok_zero","partial_failure","full_failure"}`（`audit_log.py:31`）。
- `append_event` 写 event 行 + `obs_id=f"{run_id}:{seq}"` + `snapshot_hash`（payload 级，`audit_log.py:101-104,141,146`），成功后 `events_recorded+=1`；写失败 OSError → `audit_errors+=1` 并 re-raise（`audit_log.py:155-161`）。
- `finish` 校验 outcome/非负计数后写 `run_meta` 并 close fd（`audit_log.py:164-188`）；`abort_close` 仅 close fd 不写 meta（`audit_log.py:190-194`）。
- `replay` 状态：`"incomplete" if header and not meta else ("complete" if meta else "missing_header")`（`audit_log.py:259`）；`run_id` 缺失（header/meta 均无）→ `run_id=None`。
- `_safe_prefix("szyyt")=="szyyt"`（`audit_log.py:40-67`）。

### 1.4 SQLite rebuild 投影规则与 `query_eligible` 语义（`pipeline/sqlite_store.py`)

- `rebuild(audit_dir, out_db)` 扫描 `*.ndjson` → `replay` → 写三表（`crawl_runs/observations/events`），原子 `os.replace`（`sqlite_store.py:303-385`）。
- `query_eligible`（`sqlite_store.py:178-179`）：`=1` 当且仅当 `audit_status=="complete"` **且** `corrupted_lines==0`；`missing_header`（无 header 有 run_id）强制 0。
- `audit_status` 判定（`sqlite_store.py:172-179`）：header 缺失且有 run_id → `missing_header`（≠ replay status）；否则取 replay `status`。
- `events` 投影过滤：`WHERE c.query_eligible=1 AND o.event_id IS NOT NULL`，以 `(observed_at, run_id, seq)` 三序最大收敛（`sqlite_store.py:246-300`）。
- `observations.is_recommendable` = `recommend.is_recommendable(Event(**json))`（`sqlite_store.py:155-157`），即 `data_status==VERIFIED AND music_scope==CLASSICAL`（`pipeline/recommend.py:29-38`）。
- **关键语义**：`query_eligible=1` 仅表示"该 run 的审计日志结构满足投影条件"，**不代表抓取业务成功**——状态 A 的 `full_failure` run 可 `query_eligible=1` 但零事件。

### 1.5 既有数据与报告（只读可用，不自行生成真实采集数据）

- **磁盘上无任何真实运行产生的 `*.ndjson` / `*.sqlite`**（全盘检索确认，fixtures 之外的 audit 数据不存在）。
- 既有 **pre-existing 报告**（真实实采/验收记录，可直接引用为价值评估依据）：
  - `SHENZHEN_V1_SOURCE_RECON.md`（2026-09-21）—— szyyt 为"深圳主源"，提供票价/状态/购票归属。
  - `V14_B3_S1_SZYHT_IMPLEMENTATION_REPORT.md`（2026-09-22）—— SZYHT 适配器实现+**真实网络 live smoke 记录**：`RAW_COUNT=32 / CLASSICAL=27 / NEEDS_CHECK=2 / DISCOVERY=PARTIAL / 0 exceptions`；字段完整度与 5 项限制。
  - `V14_B3_S3_BASELINE_AUDIT.md`（2026-10-11）—— 基线审计（不含 szyyt 运行价值数据，但佐证日期漂移处理）。
- **11 个真实 HTTP 响应 fixture**（`fixtures/szyyt/`，2026-09-22 实采）：`homepage.html`（32 张精选卡片）+ 10 张被首页引用的详情页 + `show_sold_out.html`。
- 离线 10 条真实 fixture 样本统计（本轮只读分析，§2.4）：全部为真实页面内容，未触网。

---

## 2. S3 应评估的六类指标：既有证据与计算口径

> 原则（§二）：严格区分 ①结构完整性 ②采集业务结果 ③Event 数据质量 ④SQLite 投影资格。**`query_eligible=1` 不等于采集成功。**

以下每类的"计算口径"是针对**真实运行**可落地的公式；"当前证据"是本轮只读可得的既有事实。

### 2.1 运行完整性（结构完整性）
- **定义**：单个 NDJSON run 内 header / event / run_meta 是否齐全、可 replay。
- **计算口径**（对真实 run）：
  - `has_header = rows[0].type=="run_header" and status=="STARTED"`；
  - `has_meta = any(type=="run_meta")`；`meta.outcome in OUTCOMES`；
  - `event_row_count = count(type=="event")`；
  - `events_emitted_consistency = (meta.events_emitted == event_row_count)`（状态 C 必须成立；失败路径允许 0）。
  - `replay_status ∈ {complete, incomplete, missing_header}`（`audit_log.replay`）；`corrupted_lines`。
- **当前证据**：T2 断言 header/event/meta 结构、`obs_id`、`snapshot_hash`、合法 outcome、`events_emitted==len(event_rows)`（离线 3 条样本成立）；T5（ok_zero）、T6（full_failure）、T10（incomplete）覆盖异常结构。**真实运行的结构完整性尚未在真实数据上验过。**

### 2.2 采集结果（采集业务结果）
- **定义**：一次 run 的业务成败与数量。
- **计算口径**：`outcome`（ok_with_output/ok_zero/full_failure/…）；`events_emitted`（业务级=成功 append 数）；`audit_errors`/`page_errors`；`discovery_raw`=发现卡片数 vs `events_emitted`（覆盖率）。
- **当前证据**：**无真实运行数据**（§1.5）。T1 离线 3 条、T5 空结果、T6 整轮失败、T10 中途失败证明收尾语义正确，但**非真实数量证据**。

### 2.3 数据质量（Event 层面）
- **定义**：每个 Event 关键字段完整率与分类分布。
- **字段**：`event_name / event_date / start_time / city / venue / venue_hall / performers / conductor / soloists / program / ticket_price`（完整=原值非空、非"待公布"）；`music_scope / data_status / ticket_status / event_status`。
- **计算口径**：
  - `complete_rate(field) = count(field 非空且非待公布) / total`；
  - `VERIFIED_rate = count(data_status==VERIFIED)/total`；`NEEDS_CHECK_rate`；
  - `CLASSICAL_rate = count(music_scope==CLASSICAL)/total`；`UNCLASSIFIED = count(music_scope is None)`；
  - `ticket_status_known_rate = count(ticket_status!=UNKNOWN)/total`（szyyt 该率预期很低）；
  - `program_rate`、`recommendable_rate = count(is_recommendable)/total`。
- **当前证据（离线 10 条真实 fixture）**：
  - `8 CLASSICAL (VERIFIED) / 2 未分类 (music_scope=None, NEEDS_CHECK)`；
  - `ticket_status=UNKNOWN 全部 (10/10)`；`event_status=NORMAL 全部`；
  - `program 7/10`，`performers 10/10`，`ticket_price 10/10`，`venue=深圳音乐厅 10/10`；
  - `recommendable 8/10`。
  - 与 `V14_B3_S1` live smoke 记录的 27 CLASSICAL / 2 NEEDS_CHECK（of 32）趋势一致。
  - **说明**：这是 pre-existing fixture 的样本，非真实 run 统计；真实 run 的 `DISCOVERY=PARTIAL` 意味着此分布只代表首页精选，不代表全馆。

### 2.4 数据可用性（SQLite 投影）
- **定义**：rebuild 后实际投影进 `events` 的 Event 数量及其构成原因。
- **计算口径**：`runs_rebuilt / files_skipped / observations / events_projected`（`RebuildResult`）；`query_eligible` 按 §1.4；对每条未投影观测给出原因（`query_eligible=0` / `event_id IS NULL`）。
- **当前证据**：T1 离线 3 事件全投影（runs=1/obs=3/events=3）；T8 演示 `szdjy` 混入时 `crawl_runs` 按源分行；T3 验证投影=合格+非空 event_id 三序最大。**真实运行下的投影量未知（无真实 NDJSON）**。

### 2.5 重复情况（同一运行内）
- **定义**：一次 run 内部是否产生可识别的重复记录（同 event_id 重复观测、或同一天/同场次多 detail 页给出的近似重复）。
- **计算口径（可落地、不新增代码）**：
  - `event_id_dups = total_event_rows - unique(event_id)`（同一 run 内 event_id 撞车 → 重复 append/同 event 多 session 合一）；
  - `fingerprint_axis`：同 `event_id` 且同 `source_url` = 真重复；同 `event_id` 不同 `source_url` = 多 session 合并边界（需人工判）；
  - 同 `event_date` 多行属"同日多 session"，**不是**重复。
- **当前证据**：离线 10 条真实 fixture → `unique event_id = 10`（**无 event_id 重复**）；`2027-01-09` 同日出现 3 行（3 场不同演出，非重复，需按 event_id 区分）。**真实 run 内重复率未实证**。

### 2.6 证据完整性（失败时可供事后诊断）
- **定义**：失败状态（A/B）下 NDJSON 是否足够支撑事后定位。
- **计算口径**：
  - 状态 A：`header + run_meta(outcome=full_failure, page_errors=1)`，`zero event 行` → replay=complete，`query_eligible=1`，可诊断"抓取业务失败"；
  - 状态 B：`header + 部分 event 行 + 无 meta` → replay=incomplete，`query_eligible=0`，已成功观测保留，可诊断"append 中途夭折"；
  - CLI 在失败路径打印 `RUN_ERROR / TERMINATION` 到 stderr；`run_szyyt.py:181-185`。
- **当前证据**：T6（A）、T10（B）在离线验证两条失败证据链成立。**真实失败下的留痕未在生产环境实证，但工具链语义已被测试锁定。**

---

## 3. 现有测试能证明什么 / 不能证明什么

### 能证明（离线、确定性）
- **`tests/test_phase2_szyyt_e2e.py`（T1–T10，10 条）**：
  - 全链机械正确：crawl→NDJSON→SQLite 三表一致（T1/T2/T3）、`is_recommendable` 派生一致（T4）、空结果（T5）、rebuild 确定性（T7）、专用目录单一来源（T8）、run_id/文件名契约（T9）；
  - 三状态收尾语义：A→full_failure/0 事件投影（T6），B→abort_close/incomplete/观测保留/不投影（T10）；
  - **故障注入不修改受保护代码**：T10 经 `audit_log._write_all` monkeypatch 缝实现（`test` T10）。
- **`tests/test_szyyt_adapter.py`（适配器层）**：解析、分类、venue/hall、ticket_status 诚实性、event_id 稳定、跨源 dedup 控制。
- **`tests/test_v18_phase1_sqlite_rebuild.py`（T1–T18）**：replay/rebuild 单位语义、fault-inject、原子交换、run_id=None 跳过、日期漂移。

### 不能证明（S3 价值判断的直接空白）
- **不能证明真实采集的数量/质量**：所有 NDJSON/SQLite 均为离线 fixture 构造，非真实 szyyt 运行输出。
- **不能证明真实 run 的 `DISCOVERY` 覆盖**：`homepage.html` 离线可发现 32 张卡片，但**仅 10 张有对应 detail fixture**（`homepage.html` 中 22 张无 fixture 详情页）——真实首页完整 run 无法离线复现，需 live detail 抓取。
- **不能证明生产环境的留痕/恢复**：T10 是 monkeypatch 而非真实磁盘/崩溃。
- **不能证明重复率**：样本太小（3–10 条）且为精选，不具代表性。

---

## 4. 建议的审计指标及计算口径（汇总表）

> 全部指标基于**既有 schema 字段**，**无需新增代码**即可在真实 NDJSON/SQLite 上通过一次性只读脚本（`sqlite3`/`json` 标准库）计算。**不修改任何代码。**

| 维度 | 指标 | 计算口径 |
|---|---|---|
| 结构完整性 | header 齐全 | `rows[0].type==run_header && status==STARTED` |
| | meta 齐全 | `exists run_meta && outcome in OUTCOMES` |
| | events_emitted 一致 | `meta.events_emitted == #event_rows`（状态 C） |
| | replay 状态 | `complete / incomplete / missing_header`（audit_log.replay） |
| | corrupt 行 | `replay.corrupted_lines` |
| 采集结果 | outcome 分布 | count by outcome 跨 run |
| | 采集数量 | `events_emitted` / `discovery_raw`（覆盖比） |
| | 失败留痕 | `page_errors / audit_errors / RUN_ERROR 文本` |
| 数据质量 | 字段完整率 | `非空非待公布 / total`，逐字段 |
| | 分类分布 | `CLASSICAL/MIXED/NON_CLASSICAL/None` 计数 |
| | 状态分布 | `data_status: VERIFIED/NEEDS_CHECK`；`ticket_status: UNKNOWN/…` |
| | 可推荐率 | `recommendable / total` |
| 数据可用性(投影) | 投影量 | `events_projected` 与 `observations`、按 `query_eligible` 拆分 |
| | 未投影原因 | `query_eligible=0` vs `event_id IS NULL` 各计数 |
| 重复 | 运行内 event_id 重复 | `#event_rows - #unique(event_id)`（同 run） |
| | 同日多 session | 同 event_date 多行（按 event_id 区分，非重复） |
| 证据完整性 | 失败可诊断性 | 状态 A/B 下 NDJSON 是否含 header/meta/部分 event（§2.6） |

---

## 5. 一次受控真实采集所需的前置条件

> 本轮**不执行**；以下仅为将来受控采集的方案前置（需负责人授权，§8）。

1. **网络可用性授权**：真实 `szyyt.crawl()` 默认 `fetcher=fetch` 会访问 `www.szyyt.com` 与各 `show_<id>.html`（`sources/szyyt.py:357-377`）。需明确允许联网并遵守站点礼貌（单轮、低并发）。
2. **目标运行目录/DB 隔离**：`--audit-dir` 必须为**专用空目录**（`rebuild` 会吞入目录内所有 `*.ndjson`，`sqlite_store.py:335`）。
   - **输出路径保护（前置，预承诺）：** `--out` 必须指向**不存在的全新 SQLite 路径**。采集前需确认该路径及 `--out + ".tmp"` 均不存在；**绝不覆盖**任何既有数据库、NDJSON 或其他审计产物。若目标路径已存在则中止采集，先另择全新路径。`rebuild` 的原子 `os.replace`（`sqlite_store.py:384`）只保证崩溃安全，不保证"不覆盖既有证据"——后者由运行前的路径存在性检查保证。
3. **时间锚点**：`--today` 固定（采集当日或指定日期），使 `discover(cutoff)` 的过去过滤确定。
4. **样本标注**：采集结果需与 `homepage.html` 详情 fixture 数量（10 张在线覆盖）对比，明确 `DISCOVERY=PARTIAL` 下"首页精选 vs 全馆"的边界，避免把精选数误当全馆数。
5. **失败预案**：若任一 detail 抓取失败 → 状态 A（整轮 full_failure）；可接受"整轮失败"作为首轮事实（决策 4：无 per-show 容错）。
6. **只读消费**：对产生的 NDJSON/SQLite 只做 `replay/sqlite3` 只读计算，不覆盖、不重写。
7. **可回溯**：记录 run_id / NDJSON 文件名 / `--today` / 执行时间，便于独立复核。

---

## 6. 风险、限制与无法验证的事项

### 风险 / 限制（PASS_WITH_CONCERNS 的来源）
1. **DISCOVERY=PARTIAL**（`szyyt.py` 仅解析首页精选卡片；`V14_B3_S1` §9；本报告 §2.3）：首页非全馆未来演出索引，无分页/站点枚举。→ 采集价值需按"精选送达"衡量，勿高估为全馆覆盖。
2. **`ticket_status` 多数 UNKNOWN**（离线 10/10；实采记录 §11-5）：来源极少带显式状态 token；ON_SALE 不可从购票按钮推断（诚实性约束）。
3. **乐团/部分场次 `program=None`**（页面仅"曲目以演出当日为准"）。
4. **离线 fixture 无法复现完整真实 run**：32 张卡仅 10 张有详情 fixture，缺 22 张详情页。→ 离线只能证明机械链路，不能做真实价值全量验证。
5. **`conductor/soloists` 欠展开**（SZYHT §11-1）：演出行格式不一，适配器保守处理。
6. **跨源 GSO 巡演非合并**（SZYHT §7）：GSO adapter 钉主场/广州，同真实演出不可合并——单源 S3 范围不涉及，但说明"单源价值"≠"跨源去重价值"。

### 无法验证（S3 只读边界之内）
- **真实 run 的采集数量与质量分布**（无真实 NDJSON）。
- **真实生产环境下的失败留痕/性能/稳定性**（T6/T10 为受控注入，非生产）。
- **运行期内跨天漂移、页面结构变动对链路的长期影响**（需跨时间真实采集）。
- **重复率的代表性估计**（样本过小且精选）。

---

## 7. S3 最小执行方案（将来批准后，一次只读消费真实运行结果）

**目标**：证明/证伪"单源采集链路具备实际运行价值"。

### 7.0 预承诺判定标准（必须先行锁定，真实采集后不得临时修改）

为判定"本次运行是否实现有效数据产出"，**在执行任何真实采集之前**固定以下三条标准，本次及后续每次运行均按此口径判定，采集完成后**不得**为迁就结果而临时改判：

| 判据 | 满足条件 | 判定 |
|---|---|---|
| 日志完整性 | `replay` 为 `complete` **且** `corrupted_lines = 0` | 否则 → **证据完整性不合格** |
| 数据投影 | SQLite `events` 实际行数 **> 0** | — |
| 推荐价值 | 至少存在 **一条**满足 `recommend.is_recommendable` 规则（`data_status==VERIFIED AND music_scope==CLASSICAL`，`pipeline/recommend.py:29-38`）的 Event | — |

**三项同时满足** → 判定本次运行**实现了有效数据产出**。

补充解释（判定口径的边界）：
- 该判定**只证明本次运行产出了有效数据，不证明数据源覆盖完整**，也不证明全馆/全字段价值。
- `DISCOVERY=PARTIAL`、多数 `ticket_status=UNKNOWN`、部分场次 `program` 缺失等属**数据质量限制**，**单独报告，不直接判定链路失败**。
- 若日志完整（replay complete + corrupted_lines=0）但没有可推荐 Event → 判定为**结构运行成功、业务价值尚未得到证明**。
- 若 replay `incomplete` 或 `corrupted_lines > 0` → 判定为**证据完整性不合格**。

> 这三条判定标准在本报告内预承诺锁定，作为 S3 价值判断的固定口径；任何对标准的修改必须**先于**下一次真实采集、并以书面修订记录，**不得在真实采集后临时修改**。

**步骤**（全部只读，不修改生产代码/冻结 Core；仅一次性只读计算脚本可选）：
1. **受控真实采集 1 轮**（§5 前置，含 §7.0 预承诺标准与 §5.2 输出路径保护）→ 产出 1 个 `szyyt-<uuid>.ndjson` + 1 个 SQLite。
2. **结构审计**：`replay()` → 验证 header/event/meta、`corrupted_lines=0`、`events_emitted == #event`（§2.1）。
3. **采集结果审计**：outcome、`discovery_raw` vs `events_emitted` 覆盖比、失败计数（§2.2）。
4. **数据质量审计**：对 `observations.event_json` 逐字段完整率 + 分类分布 + `recommendable_rate`（§2.3）。
5. **投影审计**：`RebuildResult` 三计数 + `query_eligible` 拆分 + `events` 投影量（§2.4）。
6. **重复审计**：运行内 `event_id` 重复数 + 同日多 session 人工抽样（§2.5）。
7. **证据完整性审计**：若为失败 run，核 header/meta/部分 event 是否足以诊断（§2.6）。
8. **结论输出**：按 **§7.0 预承诺判定标准**给出三判据（日志完整性 / 数据投影 / 推荐价值）逐项结果与最终"有效数据产出"判定；对 6 类指标给值 + 与 `V14_B3_S1` 实采记录交叉核对；**严格区分结构完整性/采集业务结果/数据质量/投影资格**。
9. **对照表**：把真实值与离线预期（T1/T5 口径）对照，量化"离线可信度"。

**可选项**：如负责人要求，可写 `scripts/_audit_szyyt_run.py`（一次性只读，仅 `sqlite3/json`，不动生产）自动化上述只读计算——**但这属于"需要另行授权"的新增文件**，默认不做。

---

## 8. 需要负责人另行授权的工作（本轮未做）

1. **执行受控真实采集**（`run_szyyt.py` 在线路径，联网，1 轮起）。
2. **对真实运行产物做只读指标计算 / 审计**（可授权一次性只读脚本或手工 `sqlite3/replay` 会话）。
3. **（可选）新增一次性只读审计脚本** `_audit_szyyt_run.py`。
4. **（可选）扩充详情 fixture** 使真实首页 32 卡可离线复现（需新增 fixture 文件，属资产新增）。
5. **（可选）为 szyyt 评估是否降低 `ticket_status=UNKNOWN` 对"采集价值"的权重**（策略判断，非代码）。

---

## 9. 结论

- **PASS_WITH_CONCERNS。**
- **已证实**：S2 链路（crawl→NDJSON→SQLite）机械正确、三状态收尾语义被 T1–T10 锁定、相关测试全绿、Frozen 7/7 不变、仅新增两个授权文件、磁盘无真实运行数据。
- **核心缺口**：**任何真实运行产生的 NDJSON/SQLite 尚不存在**，"实际运行价值"无法用真实数据直接实证，只能由受控真实采集（§5/§7）证伪或证实。
- **既有价值信号（推断，来自 pre-existing 实采记录 + 离线样本）**：szyyt 作为深圳主源提供场馆/票价/购票归属且解析诚实，具**基础采集价值**；但 `DISCOVERY=PARTIAL`、多数 `ticket_status=UNKNOWN`、乐团曲目缺失使其**全馆/全字段价值受限**。此两段为推断，依赖下一次真实采集的量化确认。
- 本轮**零实施**：未改任何代码/测试/数据/文档，未联网。所有建议操作待负责人授权。

---

## 附 A. 最终修订记录（本轮交付 §3）

**范围：** 本轮仅修改本文件 `PHASE2_S3_READ_ONLY_AUDIT_PROPOSAL.md`；未修改任何代码、测试、数据库、NDJSON、S1/S2 文件或 Frozen Core；未执行真实联网采集；未运行任何会产生持久化数据的操作。

**SHA-256：**
- 修订前：`47b8317904d926e368c33ee0b2236e474d22d9d89bc3d750b9e7e1cf68323fab`
- 修订后：见交付回复末尾（外部/审查方对磁盘文件复核；文件内不内嵌自身哈希，避免哈希行自引用）。

**实际修改位置（3 处）：**
1. **§5 前置条件第 2 条（输出路径保护）**：在"目标运行目录/DB 隔离"条目下新增"输出路径保护（前置，预承诺）"——`--out` 必须指向不存在的全新 SQLite 路径，且 `--out + ".tmp"` 均须不存在；若目标已存在则中止采集先另择路径；明确 `os.replace` 的原子性不保证"不覆盖既有证据"，须由运行前的路径存在性检查保证。
2. **§7 新增 `§7.0 预承诺判定标准`**：锁定三条判定标准（日志完整性=replay complete 且 corrupted_lines=0；数据投影=SQLite events 行数>0；推荐价值=至少一条满足 `recommend.is_recommendable` 的 Event），三项同时满足才判定"有效数据产出"；并附四种边界解释（只证本次产出、数据质量限制单独报告不判链路失败、日志完整无可推荐=结构成功业务未证、incomplete/corrupted>0=证据完整性不合格）；明确采集后不得临时修改。
3. **§7 步骤 8（结论输出）**：改为"按 §7.0 预承诺判定标准给出三判据逐项结果与最终判定"，与预承诺口径联动。

**确认：** 只修改上述报告一份文件；零代码/零数据/零测试改动；未联网；未产生持久化数据。

---

*本报告为只读审计方案，未实施任何建议操作。结论区分事实（§1–§2 证据、§3 测试）与推断（§2.4 信号、§7 方案收益）。判定标准已在 §7.0 预承诺锁定，真实采集后不得临时修改。*
