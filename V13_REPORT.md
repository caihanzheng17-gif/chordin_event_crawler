# V1.3 Engineering Mainline — DP Report

Date: 2026-09-20
Role: DP（工程主线实施）
Baseline: V1.2 freeze 620/620（见 `V13_FREEZE_MANIFEST.md`）
Result: **664 passed / 664 collected / 0 failed / 0 skipped / 0 error（1.01s）**

---

## 1. 修改 / 新增的文件

### 新增（生产代码，5 个，均在 `pipeline/`）
| 文件 | 职责 |
|---|---|
| `pipeline/lifecycle_v13.py` | **生命周期结果** —— 在冻结 V1.2 `derive_lifecycle` 之上加抓取上下文：`resolve(previous, current, fetch, today)` 在 OK/MISSING/FAILED 三态下决定生命周期；**FAILED 保留既有状态（抓取失败不覆盖）**；MISSING 结构性缺失绝不 CANCELLED。`LifecycleResult` frozen dataclass（state/derived_from/preserved/previous_state）。 |
| `pipeline/event_transition.py` | **状态转移** —— 用冻结 `event_diff.diff_events` + `event_lifecycle.derive_lifecycle` 合成单个 `EventTransition`：区分 MISSING(ABSENT_FROM_FEED)、显式 CANCELLED/POSTPONED、SOLD_OUT/CLOSED（非取消）、time 变化（TIME_CHANGED，绝不 RESCHEDULED）。reasons 排序保证确定性。 |
| `pipeline/freshness.py` | **freshness 判断** —— 独立于生命周期的正交维度：`freshness(event, today, max_age_days)` → FRESH/STALE/UNKNOWN。以 `last_updated` 为准、`event_date` 弱回退；**STALE 不是生命周期状态**。 |
| `pipeline/dedup_resolution.py` | **去重判定** —— 复用冻结 `dedup.make_event_id` + `is_probable_duplicate`：`resolve(candidate, known)` → EXACT_MATCH / PROBABLE_DUPLICATE / UNIQUE。**PROBABLE_DUPLICATE ≠ 已合并**（只报告不 mutate）。known 按 id 排序扫描 → 顺序无关。 |
| `pipeline/quality_v13.py` | **质量 advisory** —— 组合冻结 `quality_flags` + 生命周期 + freshness 成 `assess(event, today)` → publishable/blockers/cautions。无 score/无 AI/无新 Event 字段。 |

### 新增（测试，5 个，均在 `tests/`）
| 文件 | 覆盖 |
|---|---|
| `tests/test_v13_lifecycle.py` | 抓取失败保护、MISSING≠CANCELLED、terminal-cancel、dict 兼容（8） |
| `tests/test_v13_transition.py` | MISSING/SOLD_OUT/CLOSED/time-changed/never-rescheduled/确定性（10） |
| `tests/test_v13_freshness.py` | FRESH/STALE/UNKNOWN、边界、event_date 回退、STALE∉lifecycle（9） |
| `tests/test_v13_dedup_resolution.py` | exact/fuzzy/unique、顺序无关（order-independent）、merged=False（6） |
| `tests/test_v13_quality.py` | publishable、blockers（FAIL/CANCELLED/POSTPONED）、cautions（warn/stale/sold_out/closed）（11） |

新增合计 **44** 个测试。

### 文档（新增，2 个，项目根）
| 文件 | 职责 |
|---|---|
| `V13_FREEZE_MANIFEST.md` | V1.2 freeze 基线记录：620/620 + 7 个冻结文件 sha256 manifest |
| `V13_REPORT.md` | 本文档 |

---

## 2. V1.2 frozen files 是否保持不变

**YES — 7/7 byte-identical**（与 `V13_FREEZE_MANIFEST.md` 内 V1.2 freeze 时的 sha256 完全一致，QA 末尾复验）：

```
models/event.py           3bed8d32…b4b7da3
pipeline/dedup.py         2b822973…51377187
pipeline/identity.py      8eee5de1…cdc2c20
pipeline/event_diff.py    9bd59123…1f280c
pipeline/event_lifecycle.py a80e6f15…ef6035e
pipeline/quality_flags.py 1a8fe124…291d3c
pipeline/validate.py      a9c77b1e…8b1d377
```

未改：`sources/*`、既有 `tests/*`（V1.2 测试文件时间戳未动）、既有 `fixtures/*`、`pipeline/quality.py`（只读复用）、`pipeline/lifecycle.py`（只读参考）。

---

## 3. 设计要点（旁路 capability）

- **套用冻结基元，不改签名/返回值**：复用 `EventStatus/TicketStatus`、`event_lifecycle.derive_lifecycle`、`event_diff.diff_events`、`dedup.make_event_id/is_probable_duplicate`、`quality_flags.*` —— 全部只读调用。
- **不新增 Event 字段、不新增 Session 模型**：所有新模块返回 frozen dataclass / 简单 tuple，绝不写回 Event。
- **不接入主 Pipeline**：仍为独立 capability 层；Refresh/Snapshot/merge orchestration 不在本版。
- **低成本**：纯函数、无数据库、无事件溯源、无调度系统。

## 4. 保持的语义（全部有测试锁定）

| 语义 | 实现位置 | 测试 |
|---|---|---|
| `ANNOUNCED`=当前 UPCOMING 兼容语义 | 冻结 `derive_lifecycle`（NOT_ON_SALE/FREE_RESERVATION→ANNOUNCED）| v13_lifecycle / 既有 V1.2 |
| CANCELLED/POSTPONED 优先于日期推断 | 冻结 `derive_lifecycle` 顺序 | v13_transition / 既有 V1.2 |
| SOLD_OUT/CLOSED ≠ 取消 | `resolve` 保留 + `_classify_resolution` | v13_transition / v13_quality |
| MISSING ≠ CANCELLED | `ABSENT_FROM_FEED` + `SRC_PRESERVED_MISSING` | v13_transition / v13_lifecycle |
| 抓取失败不覆盖已有状态 | `resolve(fetch=FAILED)` 保留 prior | v13_lifecycle |
| STALE 不是生命周期状态 | `freshness` 独立维度，STALE∉LIFECYCLE_STATES | v13_freshness |
| PROBABLE_DUPLICATE ≠ 已合并 | `DedupResolution.merged` 恒 False | v13_dedup_resolution |

## 5. 验收对照

- 旧 620/620 仍通过：**YES**（664 total 全绿，620 为原集）
- 新模块对旧 Event 对象兼容：**YES**（Event 对象与 dict 均可；`_to_event` 仅从 dict 建副本）
- 新增逻辑不写入 Event：**YES**（运行时断言 snapshot 不变通过）
- 结果可重复：**YES**（deterministic 测试）
- 输入顺序不改变结果：**YES**（dedup `known` 按 id 排序扫描 + 顺序无关测试）
- 取消/延期/抓取失败/MISSING/stale 明确区分：**YES**
- 低成本/无 DB/无事件溯源/无调度：**YES**

## 6. 尚未解决的问题（NON-BLOCKER / KNOWN）

1. **NON-BLOCKER（沿用 V1.2 QA 既有发现，未修，因跨冻结文件）**：`start_time="待核"` 时 `identity` 判 provisional（P）而 `make_event_id` 判 concrete（F）——V1.2 遗留，不影响 V1.3（V1.3 全部复用，未改变该行为）。
2. **KNOWN LIMITATION**：Event 无独立 `ticket_url`，V1.3 沿用 `source_url` 语义（quality_flags / event_diff 一致），未新增字段。
3. **未做**：Refresh orchestration、Snapshot、P→F merge policy、接入主 Pipeline —— 按 V1.3 范围明确排除。`dedup_resolution` 报告 PROBABLE_DUPLICATE，但不执行合并（旁路只读）。

## 7. 结论 / 建议

- **QA PASS — 无 BLOCKER。** 664/664 全绿，V1.2 冻结文件逐字未动，新模块纯旁路、确定、可测。
- **建议进入 Qwen 独立验收**：是。范围对 Qwen 友好：5 个新旁路模块 + 44 测试，语义均有测试锁定，冻结边界清晰。

（最终 Freeze 与架构决策由负责人定夺。）
