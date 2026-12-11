# M7_SOURCE_LIFECYCLE_TRACKER — 独立验收报告（只读）

- 日期：2026-12-03
- 角色：总控下独立验收（对 Qwen 2026-12-03 交付 `M7_SOURCE_LIFECYCLE_TRACKER.md` 做只读复核）
- 方式：读取全部 5 个交付文件 + 复跑真实探测 + 复跑测试 + 独立查询演示 store；**未修改任何文件**
- 结论：**ACCEPT WITH NOTES**（F3 需 Qwen 最小修复，其余为报告/文档层面需更正；无阻塞性正确性缺陷）

---

## 0. 被验对象（交付文件）

| 文件 | 是否核对 |
|---|---|
| `pipeline/source_tracker.py` | ✅ 通读 |
| `sources/probes.py` | ✅ 通读 |
| `scripts/run_source_tracker.py` | ✅ 通读 |
| `scripts/source_probe_config.example.json` | ✅ 通读 |
| `tests/test_source_tracker.py` | ✅ 通读 + 复跑 |
| `M7_SOURCE_LIFECYCLE_TRACKER.md` | ✅ 通读 |

---

## 1. 独立复跑证据（本验收实际执行，非静态）

### 1.1 复跑真实 CPO 探测（新隔离 store，命中公网）
```
outcome=RECORDS_PRESENT snapshots=14 page_errors=0
detail: 14 early-lead snapshot(s) from 19 season card(s)
triggers=14   ← 全部 new_early_lead，无 new_concrete_session
```
→ 演示 store（`._m7_source_tracker_demo/tracker.sqlite`）独立复核：
- `probe_runs`：gzdjy=EMPTY(records 0) / cpo=RECORDS_PRESENT(records 14)
- `entities`：cpo **14 条**，全部 `kind=early_lead`、`concrete=0`；gzdjy 0 条
- `changes`：cpo 14 条 `CREATED`
- 与报告 §6"CPO 14 early-lead、GZDJY EMPTY"一致 ✅

### 1.2 复跑测试
- `test_source_tracker.py`：**19 passed**（0.91s）✅
- 全量 `pytest chordin_event_crawler/tests/`：**1697 passed / 2 failed / 3 skipped**
  - 2 failed = 既有基线（`test_success_via_frozen_publisher`、`test_ncpa_carries_verified_concert_hall_url`），与本交付无关
  - （Qwen 报告写 1675/5；差异的 3 个为 GBK 子进程环境性失败，`PYTHONUTF8=1` 下不复现——见 F1b）
  - **零新增回归** ✅

### 1.3 Frozen / current_run / publish 边界复核
- Frozen 7 文件 mtime 全为 2026-09（未变）✅
- `current_run.json` 仍为 `20261201-201121-900717`（12-01 指针）✅
- 代码 grep：`source_tracker.py`/`probes.py` 均无任何 M4_S3/current_run/publish 引用（仅 docstring 提及"never touches"）✅
- 无任务计划程序/schtasks/bat 等调度产物 → "调度"仅文档意图，CLI `--due` 原语已交付（见 §5 验收项 5）

---

## 2. 五焦点逐项结论

### 2.1 成熟度闸门 `is_concrete_session`（TBA 拦截 / 无名→非 concrete）—— PASS
- `source_tracker.py:89-100`：city+event_date+venue+**concrete start_time** 四项齐备才 concrete；`_TBA=("待公布","待定","TBA","tba","",None)`（:75）
- 复跑测试 `test_is_concrete_session_gate` 覆盖 缺 time / TBA / 缺 date / 缺 city 四分支全通过
- CPO 无逐场 clock→恒 early_lead，复跑实测 14 全 lead、0 concrete ✅
- **微瑕（非阻断）**：TBA 白名单是固定字面 token（未含"TBD"/"待 公布"空格变体/“另行通知”）；`_time_is_concrete` 对任意非 TBA 非空串（如 "2026"）判 concrete。当前源无害，属防御面扩展项。

### 2.2 event_diff 变化追踪（city/date/time/venue/name；改期/跨城不漏）—— PASS_WITH_NOTE（F4）
- 复用了冻结 `event_diff.diff_events`（8 字段：time/venue/name/program/performer/price/status/source_url）**不追踪 event_date 与 city**。
- **F4 语义（重要 NOTE）**：`make_event_id` 指纹含 city+event_date+start_time+venue+event_name（identity.py:65-69）。故真正的**改期/跨城/改开演时间 → 一律改变 event_id → 追踪器以 CREATED(新)+MISSING(旧) 呈现**，而非 field 级 `UPDATED`+`time_changed`。
  - 结论：改期/跨城 **并不漏**（以 CREATED+MISSING 呈现），Qwen 报告 §3.3"time_changed→possible reschedule 改期检测"的描述**在实现上过于乐观**——对身份稳定事件该路径实际不可达（因 time/date/venue/city 都进指纹）；且 CREATED+MISSING 无法区分「同场改期」vs「旧场取消+新增另一场」。
  - 判定：验收措辞"改期/跨城不漏"在**事实不漏**层面上成立（CREATED+MISSING 兜底），故非缺陷；但报告对"改期检测"的表述过强，建议报告更正措辞（说"身份变更→CREATED+MISSING，非 field 级改期判定"）。

### 2.3 CPO 稳定 source:event_id + 14 实体 / "4" 触发统计—— 实体数 PASS，触发数报告错误（F1a）
- source:event_id 稳定：`_snapshot_from_event` key=`{source}:{event_id}`（probes.py:67），event_id 由 `make_event_id` 确定性指纹得出，跨探测稳定 ✅
- 14 实体/0 concrete/历史 14 CREATED：独立复跑一致 ✅
- **F1a（报告数字错误，非代码）**：报告 §6 写 "4 点全为 early lead 触发（new_early_lead，无一个 new_concrete_session）"；**实际为 14 个触发**（每个创建的实体一个，全 `new_early_lead`、0 个 `new_concrete_session`）。语义正确（全 lead 不促人），但触发数 "4" 是错的。代码行为正确，仅报告叙述数字有误。

### 2.4 GZDJY "每次发布会" vs 7 天配置不一致 —— 代码一致，报告 §0 陈旧（F2）
- 交付 `DEFAULT_CONFIG`（run_source_tracker.py:41-45）与 `source_probe_config.example.json`（gzdjy/cpo 均 `interval_days: 7`）**代码/配置内部一致**。
- 但报告 **§0 总览首行**（line 16）写"GZDJY=每次发布会 / CPO=每 7 天"，且 §三.1 同处写"GZDJY=每次发布会"——与交付配置（GZDJY=7 天）**矛盾**。其 §4/§六 又正确地写"GZDJY=7 天、CPO=7 天"。
- 判定：**报告前后自相矛盾**（§0 vs §4），且 §0 与代码不符；代码无误。建议更正报告 §0 措辞。非阻塞（不影响实现）。

### 2.5 CLI vs 调度 vs 已部署 —— PASS（明确只交付 CLI 原语）
- 已交付：`--probe`/`--due`/`--report`/`--store`/`--config`/`--today`/`--fetch-json` CLI，`due_sources` 节流（`(today - last).days >= interval`，从未探测恒 due），可重入。
- 未交付：Windows 任务计划程序条目**不存在**（无 .bat/.ps1/schtasks/xml）；报告 §4 以运维向导口吻描述"建每日任务调..."，属**明确未部署的意图**，未冒充已上线。与其"未发布"边界一致 ✅

---

## 3. 其余检查（任务点名 + 新增发现）

### 3.1 EMPTY / NETWORK_ERROR / STRUCTURE_CHANGE / INTERNAL_ERROR 分离 —— PASS
- probes.py:93-102：GZDJYError 按消息关键词分结构（envelope/parse/rows/decode/shape/structure）vs 网络，空 rows→`EMPTY`；`INTERNAL_ERROR` 常量定义但当前探测路径未显式输出（走 Exception→NETWORK_ERROR 兜底），可接受。
- 测试覆盖 EMPTY/NETWORK_ERROR/STRUCTURE_CHANGE（test_source_tracker 1-3 项）✅
- 微瑕：结构判定依赖错误文案关键词（字符串耦合），报告 §9 已如实自述 ✅

### 3.2 MISSING 证据强度 —— PASS_WITH_NOTE
- `mark_missing`（source_tracker.py:427-451）：仅按"本次不在 feed"标 `CHANGE_MISSING`，绝不投影 `CANCELLED`（与冻结 event_diff/event_lifecycle 语义一致，测试 `test_missing_entity_reported_never_cancelled` 通过）
- 证据弱（同类：探测面截断 vs 源下线不可分）— 报告 §9 已如实自述 ✅

### 3.3 **F3（新增真实设计缺陷——调度/健康报告污染）** —— **需 Qwen 最小修复**
`mark_missing` 每次在**有缺场**时，额外向 `probe_runs` 插入一条 `outcome=EMPTY`、`detail="missing pass"` 的记账行（source_tracker.py:439-440）。独立复现：
```
after reconcile (RECORDS_PRESENT) : last_probe = RECORDS_PRESENT  ✓
after mark_missing (1 条缺失)     : last_probe = EMPTY ("missing pass")
probe_runs 表注入第 3 行：EMPTY/missing pass
```
后果：
1. **`--report` 健康误读**：某源列表收缩一次后，`last_probe` 恒为 `EMPTY(missing pass)`，把健康的 `RECORDS_PRESENT` 源显示成"最后一次 EMPTY"——报告 §9 提议的"来源健康看板"会被污染。
2. **`due_sources` 节流错位**：缺场后的下一条 `--due` 读取到的是"missing pass"（时间≈now）→ 该源当次 even 无操作、下一探测再推迟一个 `interval_days`。
3. **语义混淆**：`EMPTY` 模块语义是"目录真正为空"，却被复用为缺场记账行，两个完全不同的状态撞同一 outcome。
- 建议：missing pass 不插入 `probe_runs`（或改用独立 outcome 如 `MISSING_PASS`/写 `changes` 而不写 probe_runs），并让 `last_probe`/`due_sources` 忽略记账行。**非阻塞**（不影响实体/变化追踪正确性，CPO 演示不受影响——只有 shrink 场景触发）。

### 3.4 **F6（NETWORK_ERROR 探测计入 last_probe，推迟重试）** —— NOTE（设计取舍）
`reconcile`（source_tracker.py:369-370）**无条件** `new_probe`，含 NETWORK_ERROR/STRUCTURE_CHANGE 结果（`--probe` 强制模式下不写，`--due`/默认路径由 main 恒调 reconcile）。→ 一次网络瞬断会让下一条 `--due` 再等一个完整 `interval_days`。可视为节流意图，但对 7 天档意味着瞬断→7 天后才重试。**建议（可选）**：NETWORK_ERROR 不入 `due_sources` 冷却（或单独 short-interval 重试档）。非阻塞。

### 3.5 F5（docstring 自相矛盾，纯文档）—— 建议修正
`source_tracker.py:15-16` 把 `event_diff.py`/`event_lifecycle.py` 列进"Frozen Core 文件，本模块 NEVER depends on"之列；但模块 :45-46 **import 并用**这两者（只读）。实际是**只读复用、不写**，属合规；仅 docstring 措辞错误（把它们列入"不依赖"清单），建议改成"只读复用"。

---

## 4. 报告数字/声明与独立证据对照

| 报告声明 | 独立证据 | 判定 |
|---|---|---|
| 19 定向全过 | 19 passed ✅ | 相符 |
| 全量 1675 p / 5 f / 3 s | **1697 p / 2 f / 3 s**（3 个 GBK 子进程失败在 `PYTHONUTF8=1` 下不复现） | **数字不符（环境差异），实质相符（零新增回归）** F1b |
| CPO 14 early-lead 入库、0 concrete | 14 entities 全 lead、concrete=0 ✅ | 相符 |
| "4 点全为 early lead 触发" | **实际 14 个 new_early_lead 触发** | **报告计数错误** F1a |
| "GZDJY=每次发布会"（§0） | 交付配置 GZDJY=7 天 | **报告 §0 与代码矛盾** F2 |
| Frozen 7 文件 mtime 未变 | 全 2026-09 ✅ | 相符 |
| current_run 仍 12-01 | `20261201-201121-900717` ✅ | 相符 |
| 触发只报告不自动执行 | `_trigger_for_change` 仅返回 Trigger，main 只 print | 相符 |

---

## 5. 验收结论汇总

| 验收项（10 项） | 结果 |
|---|---|
| 1 GZDJY 空目录 vs 网络失败区分 | ✅ PASS |
| 2 GZDJY 后续真实记录识别为新增（重探幂等） | ✅ PASS |
| 3 CPO 早期线索保存+持续追踪 | ✅ PASS（实体 14/0 concrete 复核一致） |
| 4 CPO 后续具体场次增量更新 | ✅ PASS（MATURED+promoted_to_concrete 有测试与实现） |
| 5 曲目/演奏者/票价/票务独立补充 | ✅ PASS（field_enrichment / status_or_ticket_changed） |
| 6 不完整早期线索不进具体场次推荐 | ✅ PASS（is_concrete_session 闸门+CPO 实测） |
| 7 非关键字段缺失不丢真实具体场次 | ✅ PASS（test_missing_program_ticket_keeps_concrete_session，9/9 concrete） |
| 8 记录探测+变化+可运行调度 | ✅ PASS（三表持久化 + CLI `--due`；**但 F3 记账行污染**） |
| 9 现有测试通过无新增回归 | ✅ PASS（1697/2/3，零新增） |
| 10 不影响正式交付与冻结核心 | ✅ PASS（mtime/current_run/无 publish 引用全核验） |

---

## 6. 总判决

**ACCEPT WITH NOTES**

- **功能与边界**：核心正确。实体/变化增量追踪、成熟度闸门、MISSING≠CANCELLED、Frozen/current_run 零接触、零新增回归，全部独立复核成立。可作为只读能力保留，未发布（formal 指针未动）的边界自洽。
- **需 Qwen 修复**：
  - **F3**（最小，建议修）：`mark_missing` 向 `probe_runs` 插 `EMPTY(missing pass)` 记账行 → 污染 `--report` 健康显示并错位 `due_sources` 节流；建议记账行不进 probe_runs（或独立 outcom），`last_probe` 忽略之。改动仅 `source_tracker.py`（+可选 1 测试）。
  - **F1a / F2 / F5**（文档修正，非代码）：报告 §6 触发计数 4→14；§0"GZDJY=每次发布会"→7 天；docstring 把 event_diff/event_lifecycle 从"不依赖"改"只读复用"。
- **可选（非阻断）**：F4（报告改期检测措辞过强——实际走 CREATED+MISSING）；F6（NETWORK_ERROR 是否入节流冷却）。
- **无需修复（符合设计）**：CLI vs 调度的"未部署"边界、MISSING 证据弱、结构判定字符串耦合——均已如实自述。

**F3 不构成 REJECT**：实体/变化追踪与演示场景（CPO 14 lead、GZDJY EMPTY）均不受影响；F3 只在"列表收缩"场景污染调度/健康显示，属可最小修复的设计缺陷。

---

**本验收为只读，未改动任何文件；结束后暂停，等待总控决定后续工作。**
