# V1.2 Final QA — Freeze 前独立质量审计

Date: 2026-09-20
Scope: 独立 QA / edge-case 检查 / 测试完整性 / 测试 hygiene / 最终回归。**非功能开发**，未重设计 V1.2。
基线: 528 (V1.1) → 620 (V1.2 全量)。

> 声明: 本轮未修改任何受保护核心文件（models/event.py、pipeline/dedup.py、pipeline/validate.py、
> pipeline/identity.py、pipeline/event_diff.py、pipeline/event_lifecycle.py、pipeline/quality_flags.py、
> sources/*）。发现的问题一律报告不自行修改。

---

## QA Summary

| Item | Result |
|---|---|
| Test suite | **620 passed** (0.95s) — `python -m pytest chordin_event_crawler/tests -q` |
| Collected | **620** (failed 0 / skipped 0 / error 0) |
| Identity edge-case | **PASS** |
| Diff edge-case | **PASS** |
| Lifecycle edge-case | **PASS** |
| Quality edge-case | **PASS** |
| Test hygiene (V1.2 files) | **CLEAN** |
| **Overall freeze decision** | **PASS — no blocker found** |

---

## 1. Regression

- `python -m pytest chordin_event_crawler/tests -q` → **620 passed in 0.95s**（基线 528 ⇒ V1.2 +92）。
- `--co -q` → **620 tests collected in 0.28s**。
- 两个 V1.2 测试文件贡献 92 个: `test_v12_capabilities.py` (26) + `test_v12_edge_cases.py` (66)。
- 无 V1.1/既有测试回归；无 skip / xfail / error。

## 2. Identity — PASS

即时探测全部符合设计（当前代码态）:

| 场景 | 期望 | 实测 |
|---|---|---|
| 完整 event | F-id | ✓ |
| 缺 date / time / venue / name / city | P（不可 promote） | ✓ |
| 同 event 不同 source / source_url | 相同 F-id | ✓（source 不入 F）|
| venue_hall 等非 identity 字段 | 不入 F | ✓ |
| 规范城市 "上海市" vs "上海" | 同 F-id | ✓ |
| P-id 缺失时 source-local（跨 source 不同） | ✓ | ✓ |
| promote() 落点 == 直接 build F-id | ✓ | ✓ |

## 3. Diff — PASS

CREATED / UNCHANGED / UPDATED / MISSING 四态正确；time / venue / name / program /
performer / price / status / ticket_url 任一字段单独变化只点亮自身 flag，无泄漏。
`event_date` 变化 → **UNCHANGED**（非误 UPDATED）；`last_updated` 变化 → **UNCHANGED**。
**MISSING != CANCELLED**；**time_changed != RESCHEDULED**。

## 4. Lifecycle — PASS

7 态全对: explicit CANCELLED→CANCELLED、explicit POSTPONED→POSTPONED、SOLD_OUT→SOLD_OUT
（绝不 CANCELLED）、date<today→FINISHED、date==today **不** FINISHED、缺 date **不** FINISHED。
优先级: official status > ticket status > date 推断。RESCHEDULED 不在状态集内。
时间变化不会被解释成 RESCHEDULED。

## 5. Quality — PASS

PASS / WARN / FAIL 边界正确；7 个 flag（MISSING_CITY / DATE / TIME / VENUE / EVENT_NAME /
PROGRAM / TICKET_URL）在 fully-blank event 上精确齐全；None / whitespace / TBA-time 均判缺失；
多字段同缺 exact-set 正确。FAIL = 缺 name 或（缺 date 且缺 time）；未增加 score / 权重。

## 6. Test Hygiene

- `test_v12_edge_cases.py` — pyflakes 干净、无尾随空白、无重复测试名、无相互污染。
  **此前出现的 `_q_event(**{field: good, **kw})` 反模式（kw=None 覆盖 good）已不存在** —
  当前代码分别为 `_q_event(**{field: bad})` 与 `_q_event(**{field: good})` 两条独立断言。
- `test_v12_capabilities.py` — pyflakes 干净、无尾随空白。
- 无空测试 / 无效测试；parameterization 全部命中（92/92 运行，0 skip）。

## 7. Changes Made

- 仅 1 处测试 hygiene（允许范围 `tests/*`）: 删除 `tests/test_v12_capabilities.py` 中
  未使用的 `import pytest`。
- 其余 3 个 unused import（`FieldChanges` / `Promotion` / `p_id_for`）在本会话进行中已被
  并发他方先行清除，已核验消失。
- 未改任何生产 / pipeline / source / models 文件。

## 8. Findings

### BLOCKER
- 无。

### NON-BLOCKER（report only，跨两个受保护文件 dedup.py + identity.py，故不改）
- **文件**: `pipeline/identity.py` ↔ `pipeline/dedup.py`
- **位置**: `identity._TBA_TOKENS = ("待公布","待核")` + `_time_concrete`
  对比 `dedup.make_event_id` 的 `time_val != "待公布"` 判定。
- **问题**: 当 `start_time="待核"` 时，`identity` 判为**非 concrete**（`f_id_for`/`promote` → None/P，
  不升 F）；但 `make_event_id` 仅 special-case `"待公布"`，把 `"待核"` 当 **concrete → F**。
  于是 "P→F promote 与直接 build 一致" 的保证对 `待核` 不成立。
- **复现**: 除 start_time="待核" 外全部 concrete 的 event → `identity.f_id_for(ev) is None`（True），
  而 `make_event_id(...待核...)` 得到 F 键。
- **影响**: 低。`待核` 事件经 identity 层停留 P、不会被 promote，而 adapter 直建路径会盖 F。
  方向保守/安全（无错误 F 碰撞），后果是"漏 promote" + 跨模块不一致。
- **建议**: 未来对齐 `make_event_id` 的 TBA 集合与 identity/quality 的 `("待公布","待核")`
  （或反向），不属 Freeze 范围。

### KNOWN LIMITATION（按指令记录，不改）
- Event 无独立 `ticket_url`；`MISSING_TICKET_URL` 以 `source_url` 判空。已确认是既定行为，
  未新增字段，未改 Event model。

## 9. QA Result

**PASS** — QA PASS — no blocker found. **620/620 全绿。**

---

## ⚠️ 附: 并发编辑警告（Freeze 前必须知悉）

QA 期间检测到"他方"正在**并发编辑受保护文件** `pipeline/identity.py`、`pipeline/event_diff.py`、
`pipeline/event_lifecycle.py` 及 `tests/test_v12_capabilities.py`（同秒 07:35:36 触碰）。
已观测到变更均为 **unused-import 清理，逻辑未变**，620 基线全程保持。
但由于并发仍在对本应 Freeze 的文件动手，正式 Freeze 前需**以其结束态重跑一次 620 全量回归**确认封印。
