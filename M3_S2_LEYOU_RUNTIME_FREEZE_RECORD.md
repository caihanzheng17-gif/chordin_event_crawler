# M3_S2_LEYOU_RUNTIME_FREEZE_RECORD

**文档类型：** M3-S2 — 乐游上海（Meet in Shanghai）第二数据源 Runtime 接入 — 正式冻结记录
**日期：** 2026-11-14
**工程根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**代码根目录（规范绝对路径）：** `<HOME>\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`

> 本记录为新增冻结记录，位于工程根目录（与 `M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`、`M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md` 等同级）。本记录仅新增自身文件，不修改任何已有文件。
> 本记录将已通过 M3-S2-S2 实现与 M3-S2-S3 独立只读审查的乐游上海 Runtime 实现正式记录为 **FROZEN**。

---

## 1. 冻结依据（已只读核对存在）

| 依据 | 路径 |
|---|---|
| M3-S2-S1 设计（R1） | `M3_S2_S1_LEYOU_RUNTIME_INTEGRATION_DESIGN.md` |
| M3-S2-S2 实现报告 | `M3_S2_S2_LEYOU_RUNTIME_IMPLEMENTATION_REPORT.md` |
| M3-S2-S3 独立只读审查报告 | `M3_S2_S3_LEYOU_RUNTIME_INDEPENDENT_REVIEW.md` |
| 实现文件 | `scripts/run_leyou_shanghai.py` |
| 测试文件 | `chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py` |

---

## 2. 冻结对象（最终交付）

| 项 | 值 / 结论 |
|---|---|
| Runtime 入口 | `scripts/run_leyou_shanghai.py`（新增）|
| 离线 E2E 测试 | `chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py`（新增，10 个测试函数）|
| M3-S2-S2 实现结论 | **PASS**（10 E2E passed；乐游相关 56 passed；完整 pytest 1255 passed / 1 skipped）|
| M3-S2-S3 独立只读审查结论 | **PASS_WITH_CONCERNS**（4 项非阻断 Concern；满足正式冻结条件）|
| 本次正式冻结结论 | **FROZEN** |

---

## 3. 冻结范围（明确边界）

**明确冻结（仅本次新增的两个文件）：**
- `scripts/run_leyou_shanghai.py`
- `chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py`
- 以及 `chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py` 所表征的乐游 Runtime E2E 实现（start → discover → records_to_events → 三状态收尾 → SQLite rebuild 全链）及其 Route 语义（Discovery 主链 = `leyou.discover_candidates()`；detail 四态 = 路线 X wrapper 计数；Event 构建失败 = full_failure）。

**明确不包含（未授权、未实现、未冻结）：**
- `chordin_event_crawler/sources/leyou_shanghai.py` 修改
- `scripts/run_szso.py`、`scripts/run_szyyt.py` 修改
- `pipeline/audit_log.py`、`pipeline/sqlite_store.py` 修改
- Event Schema 或 Frozen Core 修改
- M2 设计、M2 冻结记录、M3-S1（SZSO）设计/实现/冻结记录、M3-S2-S1 设计修改
- 其他 source adapter（szbo / gso / 等）
- 在线运行或真实网络验证（本阶段全程离线）
- 通用 Runtime 框架、插件注册机制或调度器
- 新增测试、优化请求路径、逐条 Event 异常隔离（均不在本次范围）

**关键语义（Route）：**
- Discovery：COMPLETE（跑满权威 `data.pages` 且无异常）/ PARTIAL（触 `max_pages`）/ FAILED（`LeyouShanghaiError`）/ UNKNOWN（本实现因有权威分页契约合理不可达，见 §4-3）。
- Detail 四态：DISCOVERY_ONLY / UNKNOWN / FULL / DEGRADED；有效补充以「时间命中实际演出日期 或 补 Discovery 缺失价格」为准；无补充 ≠ 请求失败。
- Event Construction 失败恒为 `full_failure`（追加 0），绝不 `partial_failure`；`partial_failure` 仅用于 discovery=PARTIAL + 有事件。
- `query_eligible` 仅表示日志/投影资格，不代表运行成功，不代表事件可推荐。

---

## 4. 非阻断 Concern（随冻结保留）

以下为 M3-S2-S3 独立审查记录的 4 项非阻断关注点。**它们已被记录，但尚未修复、不代表问题已消除**，且不阻塞本次冻结；是否后续处理由负责人另行决定。

**4-1. 在线路径存在 page-1 重复请求**
`_discover` 读取权威分页契约（`fetch_page(current=1)`）后，`discover_candidates` 内部又抓取 page-1，实测 `fetch_page` 调用序列为 `[1, 1]`。在线（真实）模式每次运行多 1 次 page-1 请求；离线无害。**不影响正确性**（COMPLETE 仍来自真实遍历）。

**4-2. `records_to_events()` 的直接构建失败尚未由独立 E2E 场景命中**
场景 8 的失败触发点在 `discover_candidates` 内部的 `_record_to_candidates`（`json.dumps` 抛 TypeError），而非 `records_to_events()` 自身。Runtime 仍正确映射为 `full_failure`（追加 0，同一 `except Exception` 分支），R2-1 语义成立，但「纯 `records_to_events` 构建失败」未被独立 E2E 直接瞄准。

**4-3. `discovery=UNKNOWN` 实际不可达**
`_discover` 仅返回 COMPLETE/PARTIAL 或抛异常（→ FAILED）；`main` 默认值 `discovery="UNKNOWN"` 总被覆盖。因乐游有权威 `data.pages`，成功遍历必可判 COMPLETE/PARTIAL，UNKNOWN 合理不可达，但设计 §2.6 将其列为可发射状态，文档与实际存在轻微不一致（记录说明，非缺陷）。

**4-4. detail 场景 4/5/7 未在同一测试断言 NDJSON/SQLite；`EVENT_BUILD` 失败路径不打印**
detail 状态场景 4/5/7 只断言 stdout 状态；持久化由场景 1/6/10 覆盖，且 detail 为诊断非持久字段，可接受。`EVENT_BUILD` 在失败路径不打印（仅有 TERMINATION 行）。属测试详略取舍，非缺陷。

> **结论**：以上 4 项均不影响正确性与安全，不违背任何冻结语义，**不阻断本次冻结**；不代表问题已修复。

---

## 5. 冻结边界重申

本记录覆盖乐游上海第二来源 Runtime 的最小接入。其冻结边界与 M3-S1（SZSO）保持一致：只冻结新增的 Runtime 入口与 E2E 测试及所述语义链；**不冻结、不授权**任何来源模块 / 冻结核心 / 其他 Runtime 的修改。Event Schema、Frozen Core、M2 设计、SZSO Runtime、SZYyt Runtime 均不属于本次修改范围。

---

## 6. 本冻结记录的 SHA 说明

按既有冻结记录惯例（如 `M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`、`M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md`），本文档不在正文自指自身 SHA/字节/行数；其最终值由交付报告（对话外部）另行实测给出。本阶段按要求未做 SHA-256 / 哈希 / 字节数 / 行数核验。

---

## 7. 未修改声明

- 本阶段**仅新增**本冻结记录文件 `M3_S2_LEYOU_RUNTIME_FREEZE_RECORD.md`。
- 未修改 `scripts/run_leyou_shanghai.py`、`chordin_event_crawler/tests/test_m3_leyou_runtime_e2e.py`、`M3_S2_S1_LEYOU_RUNTIME_INTEGRATION_DESIGN.md`、`M3_S2_S2_LEYOU_RUNTIME_IMPLEMENTATION_REPORT.md`、`M3_S2_S3_LEYOU_RUNTIME_INDEPENDENT_REVIEW.md`，及任何既有冻结记录 / 生产代码 / 测试 / fixture / 设计文档。
- 未访问网络；未执行真实采集 / Runtime；未创建或覆盖 NDJSON / SQLite；未重跑网络采集；未新增测试或优化请求路径；未做 SHA-256 / 哈希 / 字节数 / 行数核验。

**结论：M3-S2 乐游上海 Runtime 接入 = FROZEN。** 等待独立复核。
