# M7_GUANGZHOU_M4_CROSS_SOURCE_DISPLAY_DEDUP_POST_IMPLEMENTATION_REVIEW — 交付后核验

- 日期: 2026-12-03
- 类型: 交付后只读核验（本轮**未重新开发 / 未重写**任何匹配器或折叠算法）
- 核验对象: `read_m4_s3_cross_source_current.py` / `fold_m4_s3_cross_source_display.py` / `test_m4_s3_cross_source_read_current.py` / 集成报告
- 边界遵守: 未改 Frozen Core / Event / Observation / identity / dedup / 推荐资格 / 票务规则 / F-id / P-id / 任何 Adapter / 匹配器 / `current_run.json`；未正式发布；未运行全量来源 Runtime；未改版本号；仅新增 3 个定向测试（证据补齐）

---

## 结论总览

| Task | 结论 | 是否需修复 |
|---|---|---|
| Task 1 sidecar↔delivery 绑定 | **PASS**（设计=成员自守回退） | 否 — 仅补 3 个定向测试作证据 |
| Task 2 深圳 81 → 67 解释 | **PASS** | 否 |
| Task 3 展示证据 & 权威统计 | **PASS**（含 `ticket_price` 完整保留） | 否 |
| Task 4 provisional 版本状态 | **PASS_WITH_CONCERNS**（无版本门禁=发现，非改动） | 否（建议正式发布前由总控定版本契约） |

→ **建议进入总控最终验收。**

---

## Task 1：sidecar 与 delivery 的绑定 — PASS

### 1.1 默认 sidecar 路径严格对应当前 delivery_id — ✅
`read_current_display` 默认路径 = `<root>/M4_S3_RUNS/<delivery_id>/cross_source_matches.json`（`resolve_sidecar_path`，`read_m4_s3_cross_source_current.py:74-85`）。`delivery_id` 来自正式读取 `read_current()` 的指针（`read_m4_s3_current.py:170`）。**路径的第二个段强制等于 delivery_id**，与正式读者的 `_arch_expect_segments` 同一约束，天然按 delivery 隔离。
- 代码: `read_m4_s3_cross_source_current.py:85`（`root / RUNS_DIR_NAME / delivery_id / _SIDECAR_NAME`）。
- 证据: 既有测试 `test_valid_sidecar_folds_14...`（`write_delivery` 把 sidecar 写到该 archive 路径，`read_current_display(root)` 无显式 sidecar 即命中）→ 14 组折叠成功。
- **新增测试** `test_default_sidecar_path_is_bound_to_current_delivery_id`：把合法 sidecar 放到 d0（另一 delivery）的 archive，当前 delivery=d1 无 sidecar → 回退 passthrough，**不跨 delivery 泄漏消费**。

### 1.2 显式 `--sidecar` 是否验证对应当前 delivery — ✅（靠成员自守，安全）
当前实现**不**做 run_id/inputs 交叉校验；但这是**安全**的，原因见 1.5（成员自守=语义绑定）。错误 delivery 的 sidecar 里 run-scoped obs_id 不在当前 CSV → 不建边 → 退化为 passthrough，**不会误折叠**。
- **新增测试** `test_explicit_sidecar_wrong_delivery_degrades_safely_not_misfolds`：显式传入另一 delivery 的 sidecar，当前 CSV 无一成员 → `rows_after==rows_before`，0 误折叠。

### 1.3 旧 delivery 的 sidecar 是否被当前 delivery 误消费 — ✅
默认路径按 `delivery_id` 隔离，旧 sidecar 不在当前 `<delivery_id>/` 下 → 不被默认消费（见 1.1 新测试）。显式传入的旧 sidecar 也被成员自守兜底（1.2）。

### 1.4 sidecar 来源成员是否都在当前推荐 CSV — ✅（真实数据 16/16 全解释）
真实 GSO+星海 sidecar（`._m7_gz_display_baseline/cross_source_matches.json`）16 条 match，以 `(source, obs_id)` 对 CSV 键 `(source, latest_obs_id)` 逐条比对：
- **14 条双端都在 CSV** → 恰为 14 个折叠组（`used_matches=14`）；
- **2 条单端缺失**，均为被正确排除的特例：
  - `2027-01-01`（SAME_EVENT）→ 已 F-id 精确折叠成单行（CSV 含 xinghai:1、无 gso:2）→ 不重复计数，展示单行 `merged=False`；
  - `2027-03-14`（POSSIBLE_MATCH）→ xinghai 伙伴为 MIXED（不在推荐 CSV），仅 GSO:6 单行保留，`music_scope=CLASSICAL` 不变。
- 证据: 真实数据逐条脚本比对 + 展示 CSV 确认 01-01/03-14 均 `display_merged=False`。

### 1.5 不匹配 / 成员缺失 / 非法结构 / 读取失败 → 完整回退 — ✅
侧边防护（`fold_m4_s3_cross_source_display.py`）：
- **读取失败 / 缺文件 / 非对象 / schema≠/缺 rule_version / 缺 matches** → `read_sidecar` 返回错误 → passthrough（既有测试 `test_fallback_when_sidecar_absent` / `_invalid_schema` / `_formal_read_error...`）。✅
- **成员缺失（含错误 delivery）** → `fold()` 仅当两端都在 `row_by_key` 才建边（`fold_m4_s3_cross_source_display.py:222-223`）→ 其余全部 passthrough。这是**语义绑定**：obs_id 是 run-scoped UUID，跨 run 必不同 → 陈旧 sidecar 不可能命中当前 CSV，天然退化为 passthrough。
- **新增测试** `test_stale_sidecar_members_absent_from_csv_are_complete_passthrough`：sidecar 成员全不在 CSV → `applied=true` 但 `rows_after==rows_before`、`merge_groups=0`、`used_matches=0`，两行原样保留、F-id 不变。

⚠️ 说明: reviewer 警告"不要只检查 schema/rule_version/matches 三个字段就认定安全"。本设计的安全性**并不依赖这三个字段**，而是靠 1.4/1.5 的**成员自守**——即便 sidecar 来源不明，只要其成员不在当前 CSV，就只会 passthrough、绝无误折叠。真实数据与新增测试均已实证。

---

## Task 2：解释深圳 81 → 67 — PASS

用 `._m7_gz_sz_display_folded` 现存隔离输出核实：
- **14 组折叠全部属于 GSO×星海**: manifest 中 14 个 group 的 `member_sources` 全部 == `{gso, xinghai}`，代表源全部为 `xinghai`；无任何深圳来源出现在 group 成员。
- **深圳 32 条全部原样**: 展示 CSV `source` 分布 `{szyyt:24, szso:6, szbo:2}==32` 条，全部 `display_merged=False`（0 误合并），`(source, event_id)` 身份 1:1 保留。
- **无非广州来源被折叠**: group 成员来源并集 = {gso, xinghai}。
- **81 → 67 数量完整解释**: `81 − 14(merged_duplicates) = 67`；`merge_groups=14`、`used_matches=14`。展示 CSV 67 行 = 32 深圳 + 35 广州展示（广州 49 − 14 = 35，与 GSO×星海专项一致）。
- 未重新采集、未重新调查深圳来源。

---

## Task 3：展示证据与权威统计 — PASS

- **counts / manifest 权威透传**: `read_current_display` 把正式读取的 `counts`、`manifest` 原样放进返回（`read_m4_s3_cross_source_current.py:126-132`）；既有测试 `test_authoritative_counts_and_manifest_passed_through_verbatim` 断言 `res["counts"]["rows"]==2`（权威）而展示 `len(rows)==1`，并断言 `manifest.rebuild=="PASS"`、`recommendable_rows==2`。
- **rows 为展示视图，可 < counts.rows**: 正是折叠目的；契约已文档化。
- **cross_source_evidence 逐源保留全部字段**: 用当前代码对真实 baseline 重跑 fold（`._m7_gz_display_baseline`），确认证据成员字段 = `[source, event_id, latest_obs_id, event_name, event_date, event_time, venue, venue_hall, music_scope, data_status, ticket_status, ticket_label, recommendation_status, source_url, ticket_price]`。**含 `ticket_price`**（note: 交付证据目录 `._m7_gz_display_folded/sz_folded` 生成于 `ticket_price` 加入 `_EVIDENCE_FIELDS` 之前，故其 manifest 证据无该字段；**当前代码已含**，重跑实证保留）。
- **代表行不混入其他来源字段**: 14 个代表行全部为 xinghai，其 event_id/latest_obs_id/ticket_status/ticket_price 与证据中 xinghai 成员逐字段一致；gso 成员证据保留自身 UNKNOWN + 自身票价（如 `￥380/280/180/80`）——互不覆盖、无合价、无节目混抄。重跑校验全部通过。
- **现有 read_current() 不受影响**: 未改 `read_m4_s3_current.py`；专项测试 `test_frozen_consumer_untouched_and_compatible` 断言冻结读者返回原 22 列、无 `display_merged`。
- reviewer 要求"若 ticket_price 未保留只提最小修复" → 已确认真实代码完整保留，**无需改动**。

---

## Task 4：provisional 版本状态 — PASS_WITH_CONCERNS（仅报告，不改代码）

- `rule_version` 单一来源 = 匹配器冻结常量 `MATCHING_RULE_VERSION = "1.1.0-provisional"`（`pipeline/cross_source_matching.py:62`，Frozen，不可改）；sidecar 由 `build_cross_source_matches.py` 写入。
- **现状**: 折叠/读取层 **无版本兼容门禁**——`read_sidecar` 仅要求 `rule_version` 非空。实测 `0.9.0`、`2.0.0-final`、`garbage` 等未知/不匹配版本当前**均被接受**（非空即通过）。
- **影响评估**: 该缺口的实际风险**有限**，因为 `fold()` 的行为（并查集 / 代表优先级 / 成员自守）只消费 `POSSIBLE_MATCH` / `SAME_EVENT` 两种判定，**与匹配规则版本号无关**；且成员自守使错版本 sidecar 也无法误折叠（Task 1.5）。
- **建议（不改码、需总控定夺）**: 正式发布前应确立版本契约——例如约定折叠层只接受 `MATCHING_RULE_VERSION` 当前值，未匹配则回退 passthrough（安全降级）。**本轮按边界不擅自改版本号、不新增防御**；把该契约作为发布前置项交由总控决策。

---

## 修复与测试

- **生产代码改动**: **无**（reviewer 指示：满足即不改码）。
- **新增定向测试（3 个，仅证据补齐，Address Task 1 的 1.2/1.3/1.5）**，全部在 `chordin_event_crawler/tests/test_m4_s3_cross_source_read_current.py`：
  1. `test_default_sidecar_path_is_bound_to_current_delivery_id`
  2. `test_stale_sidecar_members_absent_from_csv_are_complete_passthrough`
  3. `test_explicit_sidecar_wrong_delivery_degrades_safely_not_misfolds`
- **定向结果**: 该文件 11 → **14 passed**；三个相关模块（read-current / fold / matching）合计 **67 passed**。
- **全量（repo 根，`PYTHONUTF8=1`）**: **1660 passed / 2 failed / 3 skipped**。
  - 2 failed 均为**既有、与本交付无关**（不 import 新脚本）：
    - `test_success_via_frozen_publisher`（既有 frozen_publisher）；
    - `test_ncpa_carries_verified_concert_hall_url`（NCPA source_url，M6 修正后的既有失配）。
  - （此前报告的 5 failed 中，3 例 GBK 子进程解码问题在本运行环境 `PYTHONUTF8=1` 下通过；2 例保持失败不变。）
  - **零新增失败**。

---

## 边界遵守确认

- ✅ 未重新开发跨来源匹配器 / 未重写折叠算法。
- ✅ 未改 Frozen Core / Event / Observation / identity / dedup / 推荐资格 / 票务规则 / 任何 Adapter。
- ✅ 未改 `current_run.json`、未正式发布、未运行全量来源 Runtime。
- ✅ 未改版本号、未新增无必要的防御逻辑（仅补证据测试）。
- ✅ 未与线上交付指针交互；证据目录 `._m7_gz_display_*` 保持只读。

---

## 最终建议

**建议进入总控最终验收。** 唯一交付前置项（非代码缺陷）= Task 4 的**版本契约**：正式发布前由总控确认折叠层是否需要对 `rule_version` 做白名单门禁（回退 passthrough），或维持"依赖成员自守、不校验版本"的现状。本报告已给出理由与最小可选项，**未擅自实施**。
