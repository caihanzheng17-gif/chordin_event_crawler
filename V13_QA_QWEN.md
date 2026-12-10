# V1.3 Independent QA — Qwen Review Report

Date: 2026-09-20
Role: Qwen（独立质量审查 + 测试验收）
Baseline: V1.2 freeze 620/620 → DP V1.3 664/664 → **692/692（+28 Qwen 新增）**
冻结边界：7 个 V1.2 frozen 文件 sha256 与 `V13_FREEZE_MANIFEST.md` **逐字一致（7/7 byte-identical）**；未改 `sources/*`、既有 `tests/*`、既有 `fixtures/*`；未改 DP 5 个 V1.3 生产模块。

---

## 1. 新增 / 修改的测试文件

**只新增，不修改任何既有/冻结/DP 文件**：

| 文件 | 测试数 | 覆盖 |
|---|---|---|
| `tests/test_v13_e2e.py` （新增） | 12 | 唯一缺失的 **E2E** 场景链（多来源、取消、延期、已结束、部分失败、stale、状态冲突、单次 MISSING） |
| `tests/test_v13_review_extra.py` （新增） | 16 | 深度负面/优先级/确定性/不可变性属性（DP 44 未直接锁定） |

DP 已有的 5 个测试文件（`test_v13_lifecycle/transition/freshness/dedup_resolution/quality.py`，44 测试）**保持原样，未改**。

## 2. 测试覆盖矩阵

| 需求 | 覆盖位置 | 结果 |
|---|---|---|
| **1. 生命周期 7 态**（ANNOUNCED/ON_SALE/SOLD_OUT/POSTPONED/CANCELLED/FINISHED/UNKNOWN） | DP v13_lifecycle+transition+quality; Qwen e2e/extra | PASS |
| 优先-取消不被日期覆盖 | Qwen `test_cancel_not_overridden_by_past_date` | PASS（state=CANCELLED; to_state=CANCELLED 不被 FINISHED 覆盖） |
| 优先-延期不被旧日期覆盖 | Qwen `test_postponed_not_overridden_by_old_date` | PASS |
| 优先-SOLD_OUT/CLOSED 不转取消 | Qwen `test_sold_out_never_cancelled_across_layers` / `test_closed_never_cancelled` | PASS |
| 优先-当天不算 FINISHED | Qwen `test_same_day_never_finished` | PASS |
| 优先-缺日期不算 FINISHED | Qwen `test_missing_date_never_finished` | PASS |
| **3. 快照/失败** CREATED/UPDATED/UNCHANGED/MISSING | DP transition; Qwen e2e | PASS |
| MISSING ≠ CANCELLED | DP v13_lifecycle/transition; Qwen e2e | PASS |
| 抓取失败保留旧状态 | DP v13_lifecycle; Qwen `test_failed_fetch_never_degrades` | PASS |
| 单次未发现不立即 stale | Qwen `test_e2e_single_miss_does_not_mark_stale` / `test_single_miss_does_not_flip` | PASS（freshness 缺失不改变） |
| 连续成功抓取未发现才标记 stale | （见报告 §5） | **未实现 → V1.4**（V1.3 无 miss-counter，保守） |
| **4. Dedup** EXACT_MATCH/PROBABLE_DUPLICATE/DISTINCT | DP v13_dedup_resolution | PASS |
| 输入顺序无关 | DP `test_order_independent` | PASS |
| 重复执行稳定 | Qwen `test_dedup_repeat_evaluation_is_stable` | PASS |
| 不同艺术家/场次/时间不误合并 | Qwen `test_dedup_different_start_time/venue/undated` | PASS |
| 延期导致日期变化不制造无关新身份 | Qwen `test_postponed_transition_not_created` / `test_dedup_date_shift_reports_unique_not_false_exact` | PASS（有 POSTPONED signal 时） |
| **5. Quality** 复用 PASS/WARN/FAIL | DP v13_quality; Qwen | PASS |
| stale/fetch failure/冲突/probable dup 有诊断 | DP+Qwen（blocked_cancelled/postponed/quality_fail; cautions: stale/sold_out/closed/warn; frozen quality.status_risks 命 conflict） | PASS（冲突诊断见 §5） |
| 质量结果不修改 Event | Qwen `test_quality_assess_does_not_mutate_event` | PASS |
| PROBABLE_DUPLICATE ≠ 已合并 | DP `merged=False`; Qwen | PASS |
| STALE_SOURCE ≠ CANCELLED | DP+Qwen `test_quality_stale_is_not_cancelled` | PASS |
| **6. E2E** 上海/北京/多来源/取消/延期/已结束/部分失败/stale/状态冲突 | Qwen `test_v13_e2e.py`（12 场景） | PASS |

## 3. Review findings

### BLOCKER
- **无。**

### NON-BLOCKER
1. **`transitions(None, cancelled_event).resolution == CREATED`（首见即 CREATED）**
   当 previous 为 None 时，transition 层恒返回 `CREATED`，不按新快照生命周期给 `CANCELLED`。**取消信息没有丢失**——`to_state == CANCELLED`、`lifecycle_v13.resolve.state == CANCELLED`、`quality_v13.assess` 会 block。只是 transition 的 `resolution` 标签是 CREATED。这与 DP 自身 `test_created` 锁定的行为一致（`prev is None → CREATED`），属合理设计边界：无先前快照即无"转变"。我的第一版测试期望 `resolution==CANCELLED` 是**错误预期**，已修正为断言 `to_state==CANCELLED`（更强的正确契约）。**记录不改。**

2. **状态冲突诊断仅在冻结层，V1.3 advisory 无独立冲突键**
   `cancelled_but_tickets_on_sale` 由冻结 `quality.status_risks` 产生（Qwen `test_e2e_cancelled_but_on_sale_is_blocked_and_signalled` 已锁定），但 `quality_v13.assess` 只用 `blocked_cancelled` 阻断，未单列冲突键。语义上安全（仍 block），属可选 polish。

### KNOWN LIMITATION（不属 V1.3 范围，记录留给 V1.4/V2.0）
1. **"连续抓取未发现→stale"未实现**。`freshness` 纯按 `last_updated`/`event_date` 年龄判断，无 miss-counter。单次/连续 MISSING 都不会置 stale（保守，安全），但任务要求的"连续成功抓取未发现才标 stale"升级逻辑未落地——依赖 Refresh orchestration（V1.3 明确排除）。
2. **延期仅靠日期位移（无 POSTPONED signal）对 capability 层不可见**。冻结 `event_diff` 不 track `event_date`（V1.2 既定决策）；故仅日期后移时 transition 返回 RESOLVED、dedup 报 UNIQUE。有显式 `event_status=POSTPONED` 时才正确报 POSTPONED。"不制造新身份"目前靠过渡层 + 后续编排保证，读取侧无 ID 迁移逻辑。

## 4. V1.2 回归是否保持 620/620

**是（保持 620/620 集，现全量 692/692）**。7 个 frozen 文件 sha256 与 manifest **byte-identical**；既有 V1.2 测试未改，全量 `692 passed / 0 failed / 0 skipped / 0 error`。我的新增为纯增量，不触碰回归面。

## 5. 测试结果

```
pytest:
692 passed
0 failed
0 skipped
0 errors
1.24s

collection:
692 tests
```

构成：620（V1.2） + 44（DP V1.3) + 28（Qwen 新增）= 692。

## 6. V1.3 是否满足 freeze

**READY（capability 层满足）**。无 blocker；V1.2 冻结未动；新能力全部纯旁路、确定、可测，语义均有测试锁定。

## 7. 仍应留到 V1.4 / V2.0

1. **Refresh / Snapshot / merge orchestration**（真正把 resolve/transition/dedup 接成"快照→diff→merge"运行链）——V1.3 明确排除。
2. **"连续成功抓取未发现→stale" 的 miss-counter 升级**（freshness 的多轮缺失计数）。
3. **日期位移（延期）的 identity 迁移**：如何在 event_date 变化、F-id 改变时保持身份连续，避免读取侧产生重复身份（需在 orchestration/merge policy 层解决，不能改冻结 event_diff/ID 算法）。
4. **独立的 status-conflict 诊断键**于 quality advisory（可选 polish）。
5. **`待核` P/F 边界**（V1.2 遗留 NON-BLOCKER，跨 frozen identity+dedup，需统一 TBA 集合）。

---

> **V1.3 Core / Capability Layer 满足 Freeze 条件（无 BLOCKER）。**
> （最终架构决策与 Freeze 由负责人定夺。）
