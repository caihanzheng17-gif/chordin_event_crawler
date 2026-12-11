# M3-S4-S0 — 三来源 Runtime 横向复核与最小共享 Helper 决策

**任务性质：** 只读架构复核（不实施重构）
**日期：** 2026-11-14
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\`
**交付物：** 本报告（唯一新增文件）。**未修改任何 Python 代码 / 冻结记录 / M2 设计 / Event Schema / Frozen Core / 三个 adapter / 既有测试。**

---

## 1. 调查范围

逐行只读复核三个已冻结 Runtime 的 `main()` 与 E2E 测试，并对照 M2 冻结设计与既有复核结论：

| # | Runtime | 入口 | E2E 测试 | 冻结记录 |
|---|---|---|---|---|
| 1 | SZSO | `scripts/run_szso.py` | `test_m3_szso_runtime_e2e.py`（T1–T10b，11） | `M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md` |
| 2 | LeYou 上海 | `scripts/run_leyou_shanghai.py` | `test_m3_leyou_runtime_e2e.py`（scenarios 1–10） | `M3_S2_LEYOU_RUNTIME_FREEZE_RECORD.md` |
| 3 | SZBO | `scripts/run_szbo.py` | `test_m3_szbo_runtime_e2e.py`（E1–E9d，12） | `M3_S3_S1_SZBO_RUNTIME_FREEZE_RECORD.md` |

复核以**代码实际分支 + 测试断言**为准，不凭函数名/文档断言。未重新执行全量 pytest（任务不要求）。

**合规：** 全程只读；未访问网络；未覆盖/重建持久数据；未做 SHA/哈希/字节/行数核验；未新增防御层/框架/抽象；未修复无关问题。发现的问题仅记录位置/实际行为/影响。

---

## 2. 三来源 Runtime 生命周期对照（S1）

全链 `crawl/discovery → audit_log.start → append → finish/abort → sqlite_store.rebuild`。逐项对照：

| 项 | SZSO | LeYou | SZBO |
|---|---|---|---|
| header 创建时机 | start() 在 crawl **之前**，失败→return 1 | 同左 | 同左 |
| start() header 失败处理 | `print AUDIT_ERROR` → rc=1 | 同左 | 同左 |
| Event 写入方式 | `for e in crawled_events: append_event(e, now)` | `for e in events: append_event(e, now)` | `for e in crawled_events: append_event(e, now)` |
| events_emitted 计数口径 | 实际成功 append 计数（events_written 变量） | 同左（events_written） | 同左（events_written） |
| normal 结束（State C） | `ok_with_output/ok_zero` → `finish(outcome, n, 0)` | **`partial_failure`（discovery=PARTIAL 时）**；否则 ok_with_output/ok_zero | `ok_with_output/ok_zero` → `finish` |
| 异常结束 | 统一 `except Exception`：`crawled_events is None`→State A finish full_failure；否则 State B abort | **拆三段**：`except DiscoveryFailed`(State A) / `except Exception` 内 `events is None`→State A else State B | 统一 `except Exception`：同 SZSO |
| abort_close 触发条件 | append 后任何失败 | append 后任何失败 | append 后任何失败 |
| State A full_failure 写入 | `finish("full_failure",0,1)`，写失败回退 abort | DiscoveryFailed→`finish("full_failure",0,1)`；build 失败同 | `finish("full_failure",0,1)`，写失败回退 abort |
| rebuild 调用时机 | finish 之后，`try` 外 | finish 之后，`try` 外 | finish 之后，`try` 外 |
| rebuild 失败保留 audit | ✅（NDJSON finish 已完成，rebuild 单独报错 rc=2，DB 不动） | ✅（同结构，但**无测试**） | ✅（E7） |
| query_eligible 语义 | 冻结 `_insert_crawl_run` 派生，=complete∩corrupt==0，非成功 | 同左 | 同左 |

**结论 S1：** 三者的「header→append→finish/abort→rebuild」框架语义一致，但 **LeYou 与 SZSO/SZBO 在两处实质不同**：① outcome 映射（LeYou 引入 `partial_failure`）；② 异常收尾的分段方式（LeYou 有 `DiscoveryFailed` 类与 `events is None` 独立判定）。SZSO 与 SZBO 的收尾代码则近乎逐行一致。

---

## 3. State A/B/C 横向对照（S2）

对照 M2 §3.3，重点核实「`crawled_events is None` 区分 A/B」是否在三者中都正确落实：

| 状态 | 统一语义 | SZSO | LeYou | SZBO |
|---|---|---|---|---|
| **A**：crawl 在任意 append **前**失败 | full_failure，0 events，rc=3 | ✅ 统一 except 中 `if crawled_events is None` → finish full_failure（T9b 实断：err 含 `state-A full_failure`、replay complete、q=1、0 obs/0 evt） | ✅ **拆两条路径**：`except DiscoveryFailed`→State A（scenario 3 实断）；`except Exception` 内 `if events is None`→State A（scenario 8 实断）。**使用 `events is None`，非 `crawled_events`** | ✅ 统一 except 中 `if crawled_events is None`（E4 实断同上） |
| **B**：append 任意一次失败（含首次） | 必须 abort_close（绝不 finish）→ incomplete → q=0 | ✅ 统一 except else 分支（T8 中途 / **T8b 首次** 实断：err 含 `state-B abort_close`、replay incomplete、q=0） | ✅ 分段 except 的 else 分支（scenario 9 中途实断）。**首次 append**：代码路径存在（`events` 非 None→State B），但**无专属测试** | ✅ 统一 except else（E5 中途 / **E6 首次** 实断） |
| **C**：crawl+append 正常 | 按实际输出数量 finish | ✅ ok_with_output/ok_zero | ✅ 但多一个 PARTIAL→partial_failure 分支 | ✅ ok_with_output/ok_zero |

**关键核实（不凭函数名）：**
- **SZSO / SZBO**：收尾为**同一段统一 `except Exception`**，用 `crawled_events is None` 判定 State A，否则 State B；`crawled_events` 仅 crawl 成功后才被赋值（`=None` 初值），故「`is None` ⇔ 未进 append 循环 ⇔ State A」。首次 append 失败时 `crawled_events` 非 None → 正确判 State B（非 State A）——**两来源代码一致，且均有首次 append 的专属测试（T8b / E6）**。
- **LeYou**：用 **`events is None`** 语义等价，但收尾**非统一块**——拆为 `DiscoveryFailed`（scenario 3、8 验证）与 `except Exception`（scenario 9 仅验证**中途** append 失败）。**首次 append 失败→State B 的边界在 LeYou 无专属测试**（代码已实现，测试未覆盖）。

**结论 S2：** 三个 Runtime 都**正确**实现了 A/B/C 语义，且都满足「首次 append 失败须为 State B 非 State A」。但 LeYou 的实现结构（拆两段 except + `events` 变量 + `DiscoveryFailed`）与 SZSO/SZBO（统一 except + `crawled_events`）**不同**；`crawled_events is None` 仅 SZSO/SZBO 完全一致。

---

## 4. append 与 SQLite rebuild 对照（S3）

按任务给定候选范围（仅 1–4 项）逐项识别「完全相同 / 仅表面相似 / 必须独立」：

| 候选 | SZSO | LeYou | SZBO | 判定 |
|---|---|---|---|---|
| **1. Event append loop** | `events_written=0; for e in crawled_events: append_event(e, now); events_written+=1` | `events_written=0; for e in events: append_event(e, now); events_written+=1` | `events_written=0; for e in crawled_events: append_event(e, now); events_written+=1` | **完全相同**（仅迭代变量名 crawled_events/events 异）。5 行 |
| **2. State A/B/C 收尾** | 统一 except：`is None`→finish full_failure(回退 abort)；else abort_close；TERMINATION 中文字符串；rc=3 | 拆 DiscoveryFailed + except(Exception 内再分 A/B)；`TERMINATION : {值}`；rc=3 | 统一 except：同 SZSO（含 EVENT_BUILD 打印） | **SZSO≈SZBO 完全相同**；**LeYou 结构+文案+outcome 均不同**（partial_failure、DiscoveryFailed、events 变量） |
| **3. append 失败 abort_close** | 统一 except else：abort_close→incomplete | except else：abort_close→incomplete | 统一 except else：同 SZSO | 语义一致；代码结构 SZSO≈SZBO，LeYou 独立 |
| **4. SQLite rebuild 调用+错误边界** | `try: rebuild → print REBUILD_STATUS+3计数+warnings → rc=0`，except→rc=2 | 同左（逐字一致） | 同左（逐字一致） | **完全相同**（三份逐字一致，~15 行） |

### 4.1 真正可共享的「完全相同」逻辑
仅两项，且都极薄：
1. **append loop**（5 行）——三份逐字一致。
2. **rebuild 调用 + 错误边界 + 状态打印**（~15 行）——三份逐字一致。

另：`audit_log.start(...)` header 创建 + header 失败 return 1 段（~12 行）三份近乎一致（仅 app_version 文案异）。

### 4.2 仅表面相似、语义不同的逻辑
- **State C finish 的 outcome 映射**：SZSO/SZBO 只 `ok_with_output/ok_zero`；LeYou 额外 `discovery=PARTIAL → partial_failure/full_failure`。**语义不同**（partial_failure 仅 LeYou 可达，M2 §6-3）。
- **各来源「Status 观测」**：SZSO 无 detail；SZBO 有 `_PriceEvidence`（valid/no_supplement/failures，valid-supplement=票态/票价）；LeYou 有 `_BridgeEvidence`（successes/no_supplement/failures，valid-supplement=日期命中/补价）。**合法补充谓词、证据字段、四态映射均来源特异性**（R2-5），不可共享。
- **Discovery 分类**：SZSO/SZBO 恒 UNKNOWN（Route A 常量）；LeYou 计算 COMPLETE/PARTIAL/FAILED。不可共享。

### 4.3 必须保持独立的逻辑（任务 §三 排除项）
Discovery、Event Build、Detail enrichment、来源特有异常分类（`DiscoveryFailed`/`SzboError`/`LeyouShanghaiError`）、来源特有统计字段、来源特有 query 参数（`--max-pages/--search-key/--detail/--site-code`…）、adapter 调用与网络请求、离线 fixture 注入（SZSO list/detail HTML、LeYou page/detail JSON、SZBO 3×POST JSON）——全部来源特异，不得纳入 helper。

---

## 5. 测试证据矩阵（S5）

逐来源核对任务要求覆盖项（**真实存在的测试断言**，不推断）：

| 覆盖项 | SZSO | LeYou | SZBO |
|---|---|---|---|
| 正常输出 | T1 ✅ | 1 ✅ | E1 ✅ |
| 零事件输出（ok_zero） | T2 ✅ | **❌ 无**（代码可达，scenario 全有 ≥1 记录） | E2 ✅ |
| State A | T9b ✅（crawl 抛） | 3 ✅（mid-page）/ 8 ✅（build 抛） | E4 ✅ |
| State B 中途 append 失败 | T8 ✅ | 9 ✅ | E5 ✅ |
| **State B 首次 append 失败** | T8b ✅ | **❌ 无**（仅中途；代码已实现首次→State B） | E6 ✅ |
| abort_close → incomplete | T8/T8b ✅ | 9 ✅ | E5/E6 ✅ |
| SQLite rebuild 失败 | T9 ✅（rc=2，finish 已完整，DB 不动） | **❌ 无**（scenario 10 仅确定性） | E7 ✅ |
| query_eligible ≠ 成功 | T2/T8/T8b/T9b ✅（ok_zero q=1、B q=0、A q=1 实断） | 2/3/8/9 ✅（partial q=1、full_failure q=1、B q=0 实断） | E2/E4/E5/E6 ✅ |
| 事件数=审计记录数 | T1/T2/T5 ✅ | 1 ✅ | E1 ✅ |
| replay/rebuild 确定性 | T10 ✅ | 10 ✅ | E8 ✅ |

### 5.1 证据缺口（如实记录，不推断已通过）

| 缺口 | 来源 | 状态 |
|---|---|---|
| **零事件输出（ok_zero）** | LeYou | **代码已实现**（`outcome="ok_zero"` 当 discovery≠PARTIAL 且 events==0 可到达），**无测试** |
| **State B 首次 append 失败** | LeYou | **代码已实现**（`events` 非 None→abort），**无专属测试**（仅 scenario 9 中途） |
| **rebuild 失败边界** | LeYou | **代码已实现**（rebuild 独立 try→rc=2），**无测试**（scenario 10 仅成功路径确定性） |

其余任务要求项在三来源均**有实现且有测试**。以上缺口不构成缺陷（代码正确），仅 test-coverage 缺口记录，**不为了补齐而修改既有测试**（任务限制）。

---

## 6. 真实重复逻辑清单（结论性）

| 逻辑块 | 位置 | 重复度 | 语义一致 | 是否建议抽 helper |
|---|---|---|---|---|
| `audit_log.start` + header 失败 return 1 | 三 `main()` 开头 | 3× 近似（仅 app_version 异） | 一致 | 不建议（12 行，且本身已是受冻 `audit_log` 的薄胶水） |
| **append loop** | 三 `main()` | 3× 逐字 | 完全一致 | 见 §8 决策 |
| **State C finish** | SZSO/SZBO vs LeYou | SZSO≈SZBO；LeYou 有 PARTIAL 分支 | **非完全一致** | 不建议 |
| **State A/B/C 收尾** | SZSO/SZBO 统一 except vs LeYou 分段 | SZSO≈SZBO 逐字；**LeYou 结构/文案/outcome 不同** | **仅 2/3 一致** | 不建议 |
| **rebuild 调用+错误边界+打印** | 三 `main()` 尾部 | 3× 逐字一致 | 一致 | 见 §8 决策 |

---

## 7. 来源特有逻辑清单（不得共享）

- Row 1–5 覆盖：Discovery 分类（UNKNOWN 常量 vs COMPLETE/PARTIAL/FAILED）、Event Build、Detail enrichment wrapper（`_PriceEvidence` vs `_BridgeEvidence`，且 SZSO 无）、来源异常分类（`DiscoveryFailed`/`SzboError`/`LeyouShanghaiError`）、`partial_failure` outcome 映射（仅 LeYou）、每来源统计字段（`page_errors`/detail evidence）、每来源 CLI 参数、adapter 调用与网络、离线 fixture 注入（HTML/JSON/ASMX 各异）。

---

## 8. 最小共享 Helper 可行性分析（S4）

按任务 5 问逐一回答：

1. **三份 Runtime 是否确实存在重复收尾代码？** 是，但**范围很窄**：仅 append loop（5 行）与 rebuild 块（~15 行）三份逐字一致；State A/B/C 收尾只有 SZSO/SZBO 两份一致，LeYou 是第三套同步形状。
2. **重复代码是否语义完全一致？** **否（不完全）。** append loop 与 rebuild 块一致；但收尾整体不一致——LeYou 的 `partial_failure` outcome、分段 except、`events` 变量、`DiscoveryFailed`、无 TERMINATION 中文字符串，均与 SZSO/SZBO 不同。若抽 helper，**它只能覆盖「一致的两小块」，而它们加起来约 20 行，且本身就只是对冻结 `audit_log.append_event` / `sqlite_store.rebuild` 的薄胶水**。
3. **抽取是否增加参数/回调/状态传递复杂度？** 是。为让一个 helper 同时服务三来源，需参数化：outcome 决策函数（处理 PARTIAL）、事件集合变量名、TERMINATION 文案/值、是否打印 EVENT_BUILD、可行性。这会把「薄胶水」变成「带参数策略的框架」，复杂度不降反增。
4. **是否让来源特有逻辑被迫适配通用接口？** 是。LeYou 的 `partial_failure`、`DiscoveryFailed`、四态 detail 会在通用接口上被塞进参数/回调，来源特有问题被迫融入统一签名——正是 M2 R2-4 要避免的反模式。
5. **是否值得为减少重复引入新维护成本？** **不值得。** 重复是「同构薄胶水」而非「业务逻辑重复」；真正的重逻辑（append_event、rebuild）已在冻结 `pipeline` 中共享。引入 helper 反而新增一个跨三冻结 Runtime 的抽象层（当前架构明确不设抽象层，M2 R2-4），破坏「每来源独立入口、独立冻结」的冻结隔离。

**附加事实：** 三份 Runtime 的 `rebuild` 块之所以逐字一致，是因为它们都只是对冻结 `sqlite_store.rebuild` 的调用包装；`append loop` 同理。**共享的其实是 `pipeline.audit_log`/`pipeline.sqlite_store` 这两个已冻结底层原语**，而非 `scripts/run_*.py` 的胶水本身。

---

## 9. 最终决策

## **方案 A：不抽取共享 helper**

三份 Runtime 保持独立。理由：

1. **重复度低且薄**：真正「三份逐字一致」的仅 append loop（5 行）与 rebuild 块（~15 行），合计 ≈20 行，且都是对已冻结 `pipeline` 原语的薄胶水。
2. **语义非完全一致**：State A/B/C 收尾仅 SZSO/SZBO 一致；LeYou 因 `partial_failure` outcome、分段 except、detail 四态而在结构与语义上独立。没有任何一个「收尾 helper」能无参数化地同时服务三者。
3. **抽取引入复杂度**：需参数化 outcome/事件集/文案/可观测字段，把薄胶水变成策略框架，违背 M2 R2-4「不设抽象层」。
4. **冻结隔离价值 > 行数**：每来源独立 `main()` + 独立冻结记录，抽取会破坏独立冻结边界，并迫使来源特有逻辑适配通用接口。
5. **真正的共享已在底层**：`audit_log` / `sqlite_store` 已共享并冻结；`run_*.py` 只负责把来源数据喂给它们，这部分本来就不应被抽象。

> 说明：方案 A 并非「否认存在重复」，而是「该重复不值得为消除而引入新抽象」。若负责人日后因新增第 N+1 来源而看到第 4 份逐字相同的 rebuild 块，可在**跨源统一评估（本轮明确不改）**时按需评估——但需新增来源后重新提交论证，而非现在预抽。

---

## 10. 后续建议（不实施）

1. **不抽 helper；保持三 Runtime 独立**（方案 A）。
2. **记录并仅在「未来某来源新增」时重新评估**：届时若出现第 4 份逐字相同 rebuild/append 块，再提交一次跨源论证（不含本来源特有语义的通用化），而不是现在预抽。
3. **测试证据缺口（非缺陷）**，建议在**各自来源非冻结附加轮**补齐（若负责人认为值得）：LeYou 缺 ok_zero、首次-append State B、rebuild 失败三项 E2E；SZSO/SZBO 已全覆盖。
4. **不修改任何冻结对象**；其余 M3 后续工作交由负责人集中验收后决定。
5. **未发现需修复的真实缺陷**；发现的唯一实质观察是 LeYou 收尾结构与 SZSO/SZBO 分叉（非缺陷，是来源/设计差异），已如实记录。

**合规声明：** 本次为只读复核，未修改任何 Python 代码、冻结记录、M2 设计、Event Schema、Frozen Core、三个 adapter、既有测试；未访问网络；未覆盖/重建持久数据；未做 SHA/哈希/字节/行数核验；未新增抽象层；未修复无关问题；未启动第 4 来源。完成报告后停止。
