# V1.2 Final Review Report

> Chordins Event Crawler — V1.2 Core / Capability Layer 最终工程收尾与验收复测
> 性质：只做 review + 最小 hygiene cleanup + 完整回归。未扩展任何功能。

---

## 1. Files inspected

| 文件 | 角色 |
| --- | --- |
| `chordin_event_crawler/pipeline/identity.py` | V1.2 Identity / P→F promotion |
| `chordin_event_crawler/pipeline/event_diff.py` | V1.2 Event Diff |
| `chordin_event_crawler/pipeline/event_lifecycle.py` | V1.2 Lifecycle derived view |
| `chordin_event_crawler/pipeline/quality_flags.py` | V1.2 Rule-based Quality |
| `chordin_event_crawler/pipeline/dedup.py` | 冻结 `make_event_id`（只读参考） |
| `chordin_event_crawler/pipeline/quality.py` | 共享 `_is_blank` / `_is_non_concrete_time`（只读参考） |
| `chordin_event_crawler/models/event.py` | 冻结 schema（仅核对字段/状态） |
| `chordin_event_crawler/pipeline/lifecycle.py` | 既有 `apply_lifecycle`（仅对比） |
| `chordin_event_crawler/tests/test_v12_capabilities.py` | Qwen 能力测试（26） |
| `chordin_event_crawler/tests/test_v12_edge_cases.py` | DP 边界测试（66） |

---

## 2. Changes made

最小、纯机械的 hygiene cleanup，未改动任何逻辑：

- `pipeline/event_diff.py` — 移除未使用 import `Type`（typing）；清理 trailing whitespace
- `pipeline/identity.py` — 移除未使用 import `Event`（models.event）
- `pipeline/event_lifecycle.py` — 从 `models.event` import 移除未使用的 `Event`（保留 `EventStatus`, `TicketStatus`）
- `tests/test_v12_capabilities.py` — 移除未使用 import `FieldChanges`, `Promotion`, `p_id_for`
- `pipeline/quality_flags.py` + `tests/test_v12_edge_cases.py` — 仅清理 trailing whitespace

---

## 3. Changes NOT made

- **Schema**: 未改。`models/event.py` 未动，未增加第 21 个 `ticket_url` 字段
- **F/P ID**: 未改。`make_event_id` 原样复用，F/P 算法未动
- **Adapter**: 未改。`sources/*`、`build_event`/`normalize`/`session_split`/`classify`/`validate`/`recommend`/`lifecycle`/`dedup` 均未触碰
- **Pipeline integration**: 未接线。identity / diff / lifecycle / quality 仍为独立 capability layer
- **Snapshot**: 未建立
- **Scheduler / MQ / DB**: 未增加
- **Merge**: 未实现。P→F 仍是"上报给调用方"的 capability，无 merge policy

---

## 4. Findings

### BLOCKER
无。

### NON-BLOCKER
1. **`待核` 时间判定轻微不一致（仅 conservative 方向）**
   `identity._TBA_TOKENS = ("待公布", "待核")` 比冻结的 `make_event_id` F 门（仅排除 `"待公布"`）更严格。净效果：`start_time="待核"` 的事件被拒绝 promotion（保守），不会产生逻辑重复、不会 F-ID 回归，且 identity 未接入，无运行时影响。按"勿改冻结算法/勿改行为"规则保持原样。
2. **`MISSING_TIME` 对"待公布"时间判为缺失**
   `quality_flags._missing_time` 把非具体时间（`待公布`）视为 `MISSING_TIME`，因此"缺 date 且时间为待公布" → FAIL。比字面上的"date+time 同时缺失"略严，但与 `pipeline/quality.py` 的 `time_tba` 语义一致。未改动。

### KNOWN LIMITATION
1. **`MISSING_TICKET_URL` 用 `source_url` 暂代**
   冻结 schema 无独立 `ticket_url`，`quality_flags` 的 `MISSING_TICKET_URL` 与 `event_diff` 的 `ticket_url_changed` 均映射到 `source_url`。文档已标注（`quality_flags.py` docstring + `diff` 内注释）。未改 schema。
2. **P→F promotion 只是 Identity capability**
   非完整的数据合并系统；无 merge policy、无 snapshot/refresh 编排。
3. **四个 V1.2 模块尚未接入主 Pipeline**
   这是 V1.2 的设计边界（只冻结 capability layer），Refresh/Snapshot orchestration 留待后续版本。

---

## 5. Tests

```
pytest:
620 passed
0 failed
0 skipped
0 errors
0.96s

collection:
620 tests
```

构成（已验证）：
- 528 V1.1 baseline
- +26 V1.2 capability（Qwen，`test_v12_capabilities.py`）
- +66 V1.2 edge-case（DP，`test_v12_edge_cases.py`）
- **合计 620**；两个 V1.2 文件单独运行 92 passed，与 26+66 相符。

---

## 6. Freeze Recommendation

**READY**

---

## 7. Reason

1. 四个 V1.2 能力（Identity/P→F、Event Diff、Lifecycle view、Rule-based Quality）逐条满足审查清单：MISSING≠CANCELLED、日期/时间变化不自动产生 CANCELLED/RESCHEDULED、`date==today` 或缺日期不得 FINISHED、SOLD_OUT 不推导 CANCELLED、read-only 不改 Event、PASS/WARN/FAIL 规则简单无 score/AI。
2. 冻结不变式成立：`make_event_id`、F/P 算法、`models/event.py` 均未动；P→F promotion 落在与直接完整构建相同的 F-ID 上（`test_promotion_lands_on_same_fid_as_direct_build`）。
3. 零 V1.1 回归：全量 620/620 通过，与 cleanup 前基线一致。
4. `apply_lifecycle`（mutation）与 `derive_lifecycle`（read-only view）无冲突，未强行合并。
5. 未做任何被禁止的集成/架构改动，capability layer 保持隔离；所有 KNOWN LIMITATION 均已记录，无 BLOCKER。
6. cleanup 纯机械（未使用 import、trailing whitespace），无行为风险；没有需要先改冻结代码才能解决的问题。

> **V1.2 Core / Capability Layer 满足 Freeze 条件。**

（最终架构决策与 Freeze 由负责人决定。）
