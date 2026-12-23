# M3-S1-R2 — SZSO Runtime 独立只读复核报告

**任务：** M3-S1-R2 — 对已冻结的 SZSO Runtime（`scripts/run_szso.py` + `test_m3_szso_runtime_e2e.py`）做独立只读复核，补平 M3-ARCH-R1 指出的 C1（SZSO 冻结后无正式独立复核）。
**日期：** 2026-11-15
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**复核方式：** 全程只读。不修改任何生产代码 / 测试 / fixture / 设计文档 / 冻结记录；不访问网络；不执行真实采集；不创建或重建 NDJSON / SQLite；不新增测试；不做 SHA-256 / 哈希 / 字节数 / 行数核验。**未自行重跑测试**（任务 §四 明确「本次先做独立审查，不自行修改或重跑测试」）；若需补跑，作为最小验证建议单独提出（§11）。

---

## 0. 结论摘要（TL;DR）

- **总体结论：`PASS_WITH_CONCERNS`（S1-R2 复核）。**
- **SZSO Runtime 仍然符合 M2 冻结设计**：Discovery 的 UNKNOWN（Route A）处置保守且正确，State A/B/C 三状态收尾正确，`query_eligible` 未被误当作运行成功。
- **R2 一行修改 `if crawled_events is None:` 无逻辑缺陷**——静态证明与原条件 `handle.events_recorded == 0 and crawled_events is None` 在状态分类上**行为等价**（`crawled_events` 仅在 `crawl()` 成功返回后被赋值，故「为 None ⇔ 未跑 append 循环 ⇔ events_recorded==0」恒成立，旧条件中的 `events_recorded==0` 是冗余）。**不存在必须修正的问题。**
- **必须补跑测试：是（最小离线回归，见 §11）**，但**这是证据缺口，不是正确性缺陷**——R2 改码后未重跑测试，当前 `run_szso.py` 未经实际执行验证；静态分析证明无回归，但「未执行证明」应由一次最小离线回归补上。
- **C1 可以关闭（有条件）**：在完成 §11 的最小离线回归（证明 R2 后测试仍绿）后关闭；即便不做，R2 改变也无逻辑缺陷，C1 的「流程不 %对称」可由本报告补齐。
- **允许启动 SZBO Runtime 接入**：满足前置条件，但建议先跑最小离线回归再进入 SZBO 实施。

---

## 1. M2 设计符合性矩阵

| M2 设计项 | 要求 | SZSO 实现证据 | 结论 |
|---|---|---|---|
| **来源级状态位从适配层返回，不塞进 audit outcome**（§2.3/§6.1） | discovery/detail/event_build 落在诊断/CLI，不解散 run_meta | run_szso.py:222-223 `discovery` 常量；discovery 仅 CLI 打印（:319），不写入 run_meta | ✅ 一致 |
| **Discovery UNKNOWN 仅当无权威分页契约证据**（R2-2/§4.2） | empty_page_end→UNKNOWN；不得凭空页/常量/推测输出 COMPLETE | `_DISCOVERY_STATUS_ROUTE_A="UNKNOWN"`（:78）；测试 T3/T4 断言 UNKNOWN 且绝不 COMPLETE | ✅ 一致 |
| **finish vs abort_close 语义**（§3.3/§6） | append 失败必须 abort_close；收集失败可 finish(full_failure) | :281-300（A→finish full_failure / B→abort_close） | ✅ 一致 |
| **partial_failure 复用于「部分发现」**（§6-3/§4.3，备选） | 来源明确报告 PARTIAL 才用 | SZSO 无法区分终止原因→恒 UNKNOWN，故**不启用 partial_failure**（M3-S1 冻结语义）；未伪造 | ✅ 一致（合法不用） |
| **query_eligible = 日志/投影资格，≠成功/推荐**（R2-3） | 仅 complete+无 corrupt | 交由冻结 `sqlite_store._insert_crawl_run`（sqlite_store.py:178-179）；Runtime 未把它当成功打印 | ✅ 一致 |
| **三状态收尾骨架**（§3.2） | start→collect→append→finish→rebuild | run_szso.py:209-338 顺序符合 | ✅ 一致 |
| **离线与真实走同一套收尾**（§7/M2-E） | 仅输入 seam 不同 | `--offline` 注入 fetchers，收尾完全相同（:226-253 vs online） | ✅ 一致 |
| **多源隔离**（§8） | source 名生成独立 NDJSON | `audit_log.start(source=szso.SOURCE_NAME)`（:211）→ `szso-<run_id>.ndjson` | ✅ 一致 |
| **不实现通用框架 / 不新增抽象层**（R2-4） | 独立 run_szso.py，不建 run_source 公共函数 | 单文件内联流程，无抽象层 | ✅ 一致 |

**总体符合性：符合。** 未发现任何对 M2 冻结语义的违背。

---

## 2. Discovery 状态语义审查

### 2.1 终止原因可观测性（代码事实，`szso.py` 只读）

- `discover`（szso.py:802-836）对三类终止：`range(1, max_pages+1)` 跑满（cap_reached）、`except SZSOError: break`（:819-820，页错）、`if not rows: break`（:822-823，空页）——**三者在函数内部吞掉**，均不向调用方传播特定原因。
- `discover` 返回 `List[DiscoveredItem]`（不带页号/终止原因）；`crawl`（:839-853）黑盒只返回 `List[Event]`。
- ⇒ 外层 Runtime **无法区分** cap_reached / page_error_break / empty_page_end。

### 2.2 审查结论

| 检查项 | 结论 | 证据 |
|---|---|---|
| **UNKNOWN 是否保守且正确？** | ✅ **是**。无权威分页契约证据（终止原因不可观测），恒 UNKNOWN 是不臆断、不伪造，完全符合 M2 R2-2/§4.2。 | run_szso.py:78（常量）；M2 §4.2；M3_S0_R1 独立核验（§1.1「三种终止不可区分」、§「T3/T4 只能断言不写 COMPLETE 与标 UNKNOWN」） |
| **是否把 empty_page_end 推断为 COMPLETE？** | ✅ **否**。从未输出 COMPLETE；T3/T4 明确断言 `DISCOVERY     : COMPLETE not in` 输出。 | test_m3_szso_runtime_e2e.py:192-193,224 |
| **是否把 PARTIAL 或 FAILED 误映射为其他态？** | ✅ **否**。SZSO 不产 PARTIAL/FAILED（因无法区分终止原因），也不把 PARTIAL 当 `partial_failure` outcome（M3-S1 冻结：partial_failure 本次不启用、不伪造）。 | M3_S1 freeze §4；run_szso.py:262（outcome 恒 ok_with_output/ok_zero） |
| **是否与 M2 Discovery 语义一致？** | ✅ **一致**。M2 §2.4 明确 szso 在诊断落地前恒 UNKNOWN；R2-2「终止原因≠发现完整性」。 | M2 §2.4/§4.2/§10-3 |

**Discovery 语义：PASS。** SZSO 的不可观测性被如实、保守地编码为 UNKNOWN，未越权推断，也未为追求「有状态可报告」而伪装 COMPLETE/PARTIAL/FAILED。这**正是**与乐游（有权威 `data.pages`）的正当差异，须保持——不要求 SZSO 具备乐游式 Discovery 判定。

---

## 3. State A/B/C 收尾审查

以 run_szso.py:266-317 的异常处理与 :255-263 的正常路径逐项核对：

### 3.1 State A（Discovery / Event Construction 阶段失败）

- 条件：`crawled_events is None`（:281）——即 `crawl()` 抛异常、未返回任何 Event。
- 处理：`handle.finish("full_failure", 0, 1, now)`（:284）→ 完整 run_meta → replay `complete` → query_eligible=1（但 0 observations → 0 Event 投影，sqlite_store.py:155-157 投影非 NULL event_id 的观测）。
- 若写入 meta 失败 → 回退 `abort_close()`（:290）→ no run_meta → incomplete → query_eligible=0。
- **审查**：State A 正确。crawl 失败且未 append 任何 Event 时 finish(full_failure,0) 是依 M2 §3.3 允许的（run_szyyt State A 同款）。**不会把部分追加误记为 full_failure**——因为只有 `crawled_events is None`（未跑 append 循环）才进 A 分支；一旦 `crawled_events` 非 None，即使 0 次成功 append 也走 B（见 3.2），不会误报 full_failure。
- **测试**：T9b（State A full_failure：crawl 抛、无 event、run_meta=full_failure、query_eligible=1、0 事件投影）✅ 覆盖。

### 3.2 State B（大量/首次 append 失败 → abort_close）

- 条件：`crawled_events is not None` 且发生异常（:294 else 分支）——即 crawl 返回后，append_event 中间或首次失败。
- 处理：`handle.abort_close()`（:297）→ no run_meta → incomplete → query_eligible=0；已写 observation 保留但**不投影**（replay 只见 incomplete）。
- **审查**：State B 正确，且首次 append 失败（`events_recorded==0`）同样走 B 而非 A——这是 R2 简化的核心正确性（见 §4）。
- **测试**：T8（中途 append 失败：obs 保留 1、events 投影 0、query_eligible=0）、T8b（首次 append 失败：obs 0、events 0、query_eligible=0、确报 State B 不报 State A）✅ 覆盖。

### 3.3 State C（正常完成）

- `events_written` 为实际成功 append 计数（:255-259 诚实计数，`append_event` 仅 fsync 成功后 `events_recorded+=1`，audit_log.py:156-158）。
- outcome = `ok_with_output`（events>0）/ `ok_zero`（events==0）（:262）。
- **审查**：事件数诚实（不虚报），ok_zero 是合法空产出行（M2 §6-2）。
- **测试**：T1（3 事件→ok_with_output）、T2（0 事件→ok_zero、query_eligible=1、0 row）✅ 覆盖。

### 3.4 专项确认（任务 §三.2 所列）

| 风险 | 是否存在 | 证据 |
|---|---|---|
| **可能将部分追加误记为 full_failure？** | ❌ 否 | 部分追加只发生在 `crawled_events` 非 None（B 分支 abort_close），绝不进 A 的 finish(full_failure)。 |
| **可能 append 失败后错误正常关闭？** | ❌ 否 | append 异常被 :266 except 捕获 → 走 B abort_close，永不走到 :263 的 finish。 |
| **可能 rebuild 失败回滚 NDJSON？** | ❌ 否 | rebuild 在收尾（:263/284/297）**之后**独立 try/except（:323-329）；rebuild 失败仅返回 2，不改已写 NDJSON（M2 §6-9）。测试 T9 验证收尾先完成、rebuild 单独报错、目标不动。 |
| **query_eligible 是否被误当运行成功？** | ❌ 否 | Runtime 打印的是 rebuild 的三表计数（:331-335），不把 query_eligible 当成功/推荐标志；query_eligible 语义交由冻结 `sqlite_store._insert_crawl_run`（sqlite_store.py:178-179）正确落地。T9b 证明 full_failure 也有 query_eligible=1 但不投影事件，佐证其「仅日志/投影资格」。 |

**三状态收尾：PASS。**

---

## 4. R2 一行修改专项审查

### 4.1 修改内容

**旧（R1）**：`if handle.events_recorded == 0 and crawled_events is None:`
**新（R2）**：`if crawled_events is None:`（run_szso.py:281）

### 4.2 静态正确性证明（无关测试执行）

关键事实**（代码证据）**：
1. `crawled_events` 仅在 `szso.crawl(...)` 成功返回后被赋值（run_szso.py:248 或 :253）。
2. append 循环（:257-259）仅在赋值**之后**执行。
3. 因此：`crawled_events is None` ⇔ `crawl()` 抛异常 ⇔ **append 循环从未运行** ⇔ `handle.events_recorded == 0`。

据此推导：
- **`crawled_events is None` 为真时**，`events_recorded` 必然为 0 → 旧条件真、新条件也真（State A）。旧条件中 `events_recorded == 0` 是**冗余**。
- **`crawled_events is not None` 时**：
  - 若 crawl 返回空列表 `[]`：append 循环 0 次、无异常 → 走正常路径（ok_zero），不进入 except，两条件无差别。
  - 若 crawl 返回非空且 append 第一次就失败：`events_recorded==0` 但 `crawled_events is not None` → 旧条件为 `True AND False = False`（State B）；新条件为 `False`（State B）。**同结果**。
  - 若 append 中途失败：`events_recorded>0`、`crawled_events is not None` → 旧条件 False、新条件 False，均 State B。**同结果**。

**结论：两条件在所有可达场景下对状态分类行为等价。R2 简化是安全的，未引入潜在问题。**

### 4.3 逐项回答任务 §三.3

| 问题 | 回答 |
|---|---|
| **是否与原有 State A 语义一致？** | ✅ 一致（静态证明等价，§4.2）。 |
| **是否正确处理空列表与 None？** | ✅ 空列表 `[]` 非 None → 正常 ok_zero；None → State A。两者区分正确（T2 空列表、T9b None）。 |
| **是否影响正常零输出路径？** | ❌ 不影响——空列表不触发 except，走 ok_zero。 |
| **是否有现存测试直接覆盖边界？** | ✅ T8b **直接覆盖**「首次 append 失败、events_recorded==0 必须 State B 而非 State A」——这正是旧条件 `events_recorded==0` 试图守护的边界。 |
| **未在 R2 后重跑测试是否构成实质验收缺口？** | **构成证据缺口，不构成正确性缺陷**。静态证明无回归；但当前 `run_szso.py`（R2 版本）从未被实际执行过。唯有运行离线回归能提供经验确认（见 §11 最小建议）。**不得**仅因未重跑就机械判定失败，也**不得**宣称「R2 后测试已通过」（未执行，不能宣称）。 |

**R2 专项审查：Pass（无必须修正）。** 唯一未决项是最小离线回归（证据层面）。

---

## 5. E2E 测试覆盖与证据边界

### 5.1 是否经 `main()` Runtime 入口

**是。** 全部 11 个测试（T1/T2/T3/T4/T5/T5b/T8/T8b/T9/T9b/T10）都通过 `run_szso.main([...])` 驱动（如 test_m3_szso_runtime_e2e.py:119,154,184,218,242,285,322,374,417,465,491），即真实走 start→crawl→append→finish/abort→rebuild 全链，非仅测独立辅助函数。仅 `_offline_crawl_events`（:93-108）被用作**事件数 oracle**（计算 crawl 应产出多少 Event 供 main 结果比对），不替代 main 路径。

### 5.2 证据维度分层

| 维度 | 覆盖情况 | 说明 |
|---|---|---|
| **代码实现证据** | ✅ 完整 | run_szso.py 的 State A/B/C、discovery、append 计数、rebuild 全部静态可证（§1/§2/§3）。 |
| **测试覆盖证据** | ✅ 完整（据冻结记录，非本次重跑） | 11 个 E2E 覆盖 6 类场景：正常有输出（T1/T5/T5b/T10）、零输出（T2）、discovery=UNKNOWN 且不 COMPLETE（T3/T4）、State B 中途/首次 append 失败（T8/T8b）、State A crawl 失败（T9b）、rebuild 失败（T9）。均断言 NDJSON 与/或 SQLite 持久化结果（obs/events/query_eligible/corruption）。 |
| **真实运行证据** | ⚠️ **部分** | 冻结记录（M3_S1 freeze §2）报告 T1–T10 通过 + 全量 1245 通过，但该记录**对应 R1 版本**；R2 改码后**未重跑**。故「R2 下测试通过」无执行证据。 |
| **尚未实际验证的状态** | ⚠️ 明确列明 | ① R2 版本代码的实测执行（需最小回归补）；② **纯 `build_event` 失败**未被独立 E2E 命中——T9b 触发点是**详情抓取（collection）失败**（`_load_offline` 详情缺失→KeyError→crawl 抛），非纯 Event 构造失败（来源 `build_events_from_detail` 防御性强、自然难触发）；③ discovery 各终止原因（cap/page_error/empty）因 Route A 不可观测**本就不验证也不可验证**——这是来源固有特征，非测试缺口；④ 无线上/真实网络运行（本阶段全程离线，符合 M2 离线优先）。 |

### 5.3 不得将代码存在等同于测试通过

R2 代码存在 ≠ R2 测试已通过（未执行）。本报告**不宣称** R2 下测试通过，仅作静态等价性论证；测试通过与否需 §11 的一次执行确认。

---

## 6. 冻结边界确认

| 项 | 结论 | 证据 |
|---|---|---|
| **不需要修改 M2** | ✅ | 复核证明 M2 语义无违背（§1）；无新增需求。 |
| **不修改 SZSO source adapter** | ✅ | `run_szso.py` 只调用 `szso.crawl/discover`，不改 `sources/szso.py`；Review 全程只读。 |
| **不修改 Event Schema** | ✅ | `Event(**)` 透传，未加字段；models/event.py V1.1 20 字段未动。 |
| **不修改 Frozen Core** | ✅ | 只复用冻结 `audit_log`/`sqlite_store`；未列入任何修改清单。 |
| **不影响乐游上海 Runtime** | ✅ | SZSO 与乐游源文件/测试/冻结记录相互独立；本复核不触碰乐游。 |
| **不扩大 M3-S1 冻结范围** | ✅ | 本复核新增的仅为本报告文件；无任何新实现/新冻结。 |

**冻结边界：完好。**

---

## 7. 非阻断 Concern 与阻断问题区分

### 阻断问题（Blockers）
**无。** 未发现任何会推翻冻结、要求改码、或造成错误状态的阻断项。

### 非阻断 Concern（随复核保留，不要求修码）

- **C-1（证据缺口，非逻辑缺陷）**：R2 改 `run_szso.py` 后未重跑测试；当前版本无执行证明。→ 最小离线回归建议（§11）可消除。
- **C-2（低严重度，M2 允许）**：State A 的 `finish("full_failure", 0, 1, ...)`（:284）无条件 `page_errors=1`。若该失败是**详情抓取**（非 discovery 页错），page_errors=1 轻微高估「页错误」语义。M2 §6-5 允许 page_errors≥0，且后续不影响 query_eligible/投影；保守方向，非缺陷。联系人知悉即可，无需改。
- **C-3（本次复核自身边界）**：纯 `build_event` 失败未被独立 E2E 直接命中（§5.2，事件构造失败映射至 full_failure 的分支已被 T9b 覆盖，但触发点是 collection 而非纯 build）。与乐游 Concern 4-2 同源，均非阻断。

> 说明：C-2/C-3 均为可选优化/覆盖说明，不构成 NEEDS_REVISION；不「为了形式上的测试对称而强行增加实现」。

---

## 8. 是否需要最小离线回归测试（独立提出，未执行）

**是，建议执行一次最小离线回归，以关闭 C-1（证据缺口）。** 因本任务明确「不自行重跑测试」，故仅提出建议与最小范围：

**建议最小验证集**（即既有测试，不新增）：
1. `test_m3_szso_runtime_e2e.py` 全 11 项——重点 T8b（首次 append 失败→State B）与 T9b（crawl 抛→State A），这两项直接锚定 R2 改动的边界。
2. 回归 SZSO 相关既有测试（`test_szso_adapter.py`/`test_phase2_s5_szso_program.py`），确认 Runtime 改动未牵连 adapter 层。
3. 可选：完整 pytest 一次，确认全量基线不受影响。

**判断**：即便跳过此回归，R2 也无逻辑缺陷（§4.2 静态证明）。回归是**验收完备性**手段，不是纠正手段。**不构成阻断**；是否执行由负责人定夺。

---

## 9. 最终结论（回答核心问题）

| 问题 | 结论 |
|---|---|
| **SZSO Runtime 是否仍然符合冻结设计？** | ✅ **符合**。Discovery UNKNOWN 保守正确、State A/B/C 正确、query_eligible 语义正确、无越界（§1/§2/§3/§6）。 |
| **R2 是否存在必须修正的问题？** | ❌ **不存在**。`crawled_events is None` 与旧条件静态等价，无逻辑缺陷。 |
| **是否需要补跑测试？** | ⚠️ **建议补跑（最小离线回归）**——仅关闭证据缺口（C-1），非纠错。未补跑不构成阻断。 |
| **C1 是否可以关闭？** | ✅ **可以关闭（有条件）**。本报告即独立复核（对齐乐游 M3-S2-S3 口径），产出 PASS_WITH_CONCERNS；「流程不对称」由本报告补平。若负责人要求**实证**一致性，先跑 §8 的最小离线回归再永久关闭。 |
| **是否允许启动 SZBO Runtime 接入？** | ✅ **允许**。前置条件满足；建议先完成最小离线回归（提供 R2 后基线）再进入 SZBO 实施，属推荐而非硬门槛。 |

**整体判定：`PASS_WITH_CONCERNS`（非阻断）。** SZSO Runtime 冻结成立；唯一开放项是最小离线回归的证据补齐，及两项可选优化/覆盖说明（C-2/C-3）。

---

## 10. 复核依据与文件

- **一手证据（只读）**：`scripts/run_szso.py` 全文（重点 :222-338）；`test_m3_szso_runtime_e2e.py` 全文（11 测试）；`chordin_event_crawler/sources/szso.py:802-853`（discover/crawl 终止原因内吞）；`pipeline/audit_log.py:120-264`（append_event/finish/abort_close/replay）；`pipeline/sqlite_store.py:155-205`（query_eligible 计算）；`M2_MULTI_SOURCE_RUNTIME_DESIGN.md`；`M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`；`M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md`；`M3_S0_R1_REVIEW_EVIDENCE.md`；`M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md`；`M3_S2_LEYOU_RUNTIME_FREEZE_RECORD.md`（对照）。
- **无独立「M3-S1 实现报告」**：S0 即为准备/任务书 + S0-R1 为设计期证据核验；本复核以冻结记录 + 代码 + 测试为取证主体（与任务所列依据一致）。
- **本次新增文件**：仅 `M3_S1_SZSO_RUNTIME_INDEPENDENT_REVIEW.md`。

**合规声明：** 全程只读，未修改任何代码 / 测试 / fixture / 设计文档 / 冻结记录；未访问网络；未执行真实采集 / Runtime；未创建或重建 NDJSON / SQLite；未新增测试；未重跑测试；未做 SHA-256 / 哈希 / 字节数 / 行数核验。复核后停止，未启动任何第三来源开发。
