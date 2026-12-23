# M7 广州 M4 展示去重独立验收

- 日期：2026-12-03
- 对象：DP 生产代码 `M7_GUANGZHOU_M4_CROSS_SOURCE_DISPLAY_DEDUP_INTEGRATION`
- 性质：**独立消费者兼容性分析 + 独立回归测试**（只读/增量；未改 Frozen、未改 DP 生产文件、未发布、未动 `current_run.json`）
- 结论：**通过（ACCEPTED_WITH_NOTES）** —— 展示折叠在生产入口的接入满足既有消费者契约；独立真实数据回归全绿；未发现会破坏现有消费者或推荐语义的缺陷。

---

## 0. 独立验收总览

| 维度 | 结论 |
|---|---|
| 消费者契约 | 已梳理（见 §1）；展示折叠是**展示层**,不替代、不破坏既有 authority 读取 |
| 独立回归测试 | **16 个独立用例全通过**（真实 49→35 驱动） |
| 与 DP 接口对齐 | 以 DP 现有生产接口为准,未猜测;列出需 DP 确认的开放项（§3） |
| 全量回归 | 1657 passed / 2 既有失败 / 3 skipped —— 零新增失败 |
| 未覆盖风险 | 见 §5 |
| 独立验收结论 | **ACCEPTED_WITH_NOTES**（附 2 个非阻塞商品性说明） |

边界遵守确认：未改 Frozen Core / Event / Observation / identity / dedup / 推荐资格 / 票务逻辑 / `current_run.json`；未正式发布；未重复实现 matcher/折叠脚本；未开展广州来源全面调查；未给广东艺术剧院开发 Adapter（该来源 DEFER）。

---

## 1. 消费者契约（独立只读梳理,未重设计 M4 架构）

### 1.1 M4 正式读取入口
- **权威/冻结消费者** = `scripts/read_m4_s3_current.py:read_current(root)`（mtime 2026-11-17,未动）。
  - 读 `M4_S3_CURRENT/current_run.json` 指针 → 路径安全校验（拒绝绝对路径/`..`/跨 delivery/符号链接逃逸）→ 读归档 manifest + `m4_s3_recommendations.csv` → 严格三步一致性校验（字段契约 → 行数==manifest → INCLUDED&saleable 子集==manifest）。
  - 强制要求的 19 列：`source, evidence_level, event_id, event_date, event_time, city, venue, event_name, music_scope, data_status, ticket_status, program, performers, is_recommendable, latest_obs_id, recommendation_status, review_reason, ticket_label, ticket_saleable`。实际交付 CSV 为 22 列（另 `source_url, ticket_price, venue_hall`）。
  - 严格类型：`ticket_saleable ∈ {"True","False"}`（禁止 `bool("False")==True` 之坑）,且须与 `ticket_status=="ON_SALE"` 一致;`recommendation_status=="INCLUDED" && saleable` 计入 on_sale 子集。

### 1.2 展示折叠接入层
- `scripts/read_m4_s3_cross_source_current.py:read_current_display(root, sidecar=None)` 是**最小集成钩子**：它**包装**冻结 `read_current`,不做任何改动：
  1. 调 `read_current(root)`；若返回错误 → **原样传递错误**,绝不在失败读取上伪造 body（折叠永不掩盖指针/manifest/CSV 错误）。
  2. 成功 → 定位并校验 sidecar（显式 `--sidecar` 或约定归档路径 `M4_S3_RUNS/<delivery_id>/cross_source_matches.json`）。
  3. sidecar 有效 → 应用 `fold`；无效/缺失 → **回退原始 rows**（`applied=false`）,绝不猜关系。
- 返回契约：`rows`=展示视图（折叠后或回退原始）；`counts`/`manifest`=权威投影**逐字透传**（`counts.rows` 可 > `len(rows)`,这正是展示折叠的预期）；`cross_source_dedup`=审计块（applied/rows_before/rows_after/merge_groups/merged_duplicates/used_matches/rule_version/sidecar_detail）。

### 1.3 折叠算法契约（`scripts/fold_m4_s3_cross_source_display.py`）
- 行键 `(source, latest_obs_id)`；sidecar 端点键 `(source, obs_id)`。
- 仅当 **两端都映射到不同的 CSV 行**才建展示合并边；任一端缺席（MIXED 端/已被精确 F-id 折叠的端）→ **不建边**（推荐侧保持自身单推荐,不重复计数、不获得资格）。
- 边做并查集连通分量 → 传递链折叠为一行。
- 代表行：VERIFIED>NEEDS_CHECK, 再 ON_SALE>UNKNOWN, 再信息完整度, 再确定性 `(source, latest_obs_id)` 决胜。
- 每成员 `data_status/ticket_status/recommendation_status` **逐字保留**于 `cross_source_evidence`；价格**不跨源传播**（代表只带自身票价）。
- sidecar 缺失/不可读/非 `cross_source_matches` schema（含缺 rule_version、缺 matches、matches 非 list、根非 dict）→ **回退 passthrough**（一行一展示）,不猜。
- 输出：`m4_s3_cross_source_display.csv`（代表行 + 3 新列 `display_group_id/displ_merged/cross_source_evidence`）+ manifest,写隔离目录,禁止写进 `M4_S3_RUNS/M4_S3_CURRENT`。

### 1.4 对消费者的兼容性要点
1. **展示层 ≠ 权威层**：折叠后的展示 CSV 行数(35) < 权威 manifest 行数(49),因此**不能反喂冻结 `read_current`**（其行数==manifest 校验会失败）。这是契约内的预期——展示折叠是**下游展示**消费者,不冒充 authority。
2. 现有 M4 消费者继续用 `read_m4_s3_current` 不变；展示折叠是 opt-in。
3. 折叠不改任何基础列名/类型/排序稳定性（代表行 = 原 CSV 行 + 3 新列;`ticket_saleable/is_recommendable` 严格字符串保持）。

---

## 2. 新增独立测试及覆盖范围

新增（独立文件,不触碰 DP 同名测试）：
- 文件：`tests/m6/guangzhou/test_m7_gz_display_dedup_independent_acceptance.py`（16 用例）
- fixture（真实证据固化,自包含）：`fixtures/cross_source_gz/`
  - `m4_s3_recommendations.csv`（49 行：23 GSO + 26 星海,22 列,取自真实 run 交付）
  - `cross_source_matches.json`（真实 16-match sidecar,rule_version 1.1.0-provisional）

| 用例 | 覆盖（Task 2 映射） |
|---|---|
| `test_real_gso_xh_49_folds_to_35` | #1:真实 49→35,14 groups,14 merged,used_matches=14 |
| `test_real_same_event_0101_not_double_counted` | #2:真实 SAME_EVENT 端缺席不建边,不重复计数 |
| `test_real_partner_absent_from_csv_gives_no_extra_eligibility` | #3:真实 POSSIBLE_MATCH 星海端缺席→GSO 保持单行,eligibility 不变 |
| `test_real_on_sale_and_unknown_evidence_preserved` / `test_real_representative_prefers_on_sale_xinghai` | #4:星海 ON_SALE 与 GSO UNKNOWN 原样保留,代表=xinghai ON_SALE |
| `test_shenzhen_rows_pass_through_unchanged` | #5:匹配对之外数据 1:1,深圳行不折叠 |
| `test_sidecar_absent_falls_back_to_original` / `test_sidecar_path_missing_falls_back_to_original` | #6:sidecar 缺失→回退原始 |
| `test_sidecar_invalid_variants_fall_back_to_original`（参数化 6 变体） | #7:无效 JSON / 错 schema / 缺 rule_version / 缺 matches / matches 非 list / 根非 dict → 全回退（DP 仅覆盖错 schema,本套补齐其余） |
| `test_output_columns_and_strict_types_consumer_compatible` | #8:22 基础列+3 展示列齐全,`ticket_saleable/is_recommendable/displ_merged` 严格字符串,group_id/单行语义 |
| `test_repeat_run_is_deterministic_no_extra_folding` | #9:两次运行输出逐字节一致;展示输出再喂回不产生额外折叠 |

> 复用/不重复：未改 DP 生产入口/折叠脚本/同名测试;未重实现折叠算法,仅通过 `fold.run()` 消费生产函数;fixture 为真实证据,非再造算法。

---

## 3. 与 DP 接口对齐情况

- DP 生产接口已就位：`read_current_display(root, sidecar=None)`、`fold.run(csv, sidecar, out)`、`read_sidecar(path)`、`fold(rows, doc, err)` 均已存在且有稳定签名（本次独立测试按**实际接口**调用,不猜）。
- 已确认的接口事实：
  - sidecar schema 常量 `"cross_source_matches"` + `rule_version` + `matches` list。
  - 匹配端点键 = `(source, obs_id)`,与 CSV 行键 `(source, latest_obs_id)` 对齐（真实 49 行全部 `in=True` 命中 14 条 POSSIBLE_MATCH）。
- **待 DP 确认的开放项（非阻塞,商品/产品口径）**：
  1. **展示折叠产物是否应回写进归档目录 / 供某一展示前端消费**：当前 `fold.run` 明确禁止写 `M4_S3_RUNS/M4_S3_CURRENT`,产物只在调用方指定的隔离 `--out`。需 DP/产品确认展示消费端如何定位这份 `m4_s3_cross_source_display.csv`（指针/约定路径）。
  2. **`read_current_display` 的 sidecar 默认归档路径约定**：`M4_S3_RUNS/<delivery_id>/cross_source_matches.json` 是否为正式约定,需 DP 在正式交付流程文档化（当前为代码内约定）。
  3. （次要）`rule_version` 现为 `1.1.0-provisional`,进入正式交付前是否需 bump/定格——由 DP 决策。

## 4. 测试结果

- **独立验收套件**：`test_m7_gz_display_dedup_independent_acceptance.py` → **16 passed**。
- **关联套件（DP 生产代码回归）**：fold(11) + integration(14) + cross_source_matching(42) + 独立(16) = **83 collected,全部通过**（从 repo 根复验;早期嵌套包 dir 运行同样全绿）。
- **全量**：`python -m pytest`（repo 根）→ **1657 passed / 2 failed / 3 skipped**。2 failed 均为**既有基线失败**（`test_success_via_frozen_publisher`、`test_ncpa_carries_verified_concert_hall_url` 陈旧 `ycxm/` 断言）,与本次改动无关;零新增失败。
- 独立复现真实折叠：`._m7_gz_dual_m4`(49行)+`._m7_gz_display_baseline`(16-match sidecar) → `fold.run` → rows_before=49 / rows_after=35 / merge_groups=14 / used_matches=14,与 DP 真实隔离验证一致。

## 5. 未覆盖风险

1. **跨源匹配召回/精度**：本验收**不重审** matcher（`pipeline/cross_source_matching.py`）的漏报/误报;折叠正确性依赖 sidecar 关系本身。这些是另一条 DP 任务（广州跨来源匹配）的范围。
2. **传递链规模**：真实数据 14 组均为 2 元组;3+ 元传递链仅由 DP 合成测试覆盖,未在真实广州数据上出现（无真实多源 3 连）。
3. **展示前端 / UI 顺序**：`rows` 输出顺序确定性已验证（两次运行一致),但展示排序是否需按业务规则重排（票价/日期/城市）非本层职责,未覆盖。
4. **`ticket_label`/`ticket_saleable` 口径**：随票务逻辑演进（如未来逐场票态落地）,展示代表的 `ticket_saleable` 语义可能变化——本验收基于当前 UNKNOWN/ON_SALE 口径。

## 6. 独立验收结论

**ACCEPTED_WITH_NOTES** —— 对 DP 的 M4 正式入口展示去重接入：

- 展示折叠正确接入既有 M4 读取链路,作为**opt-in 展示层**,不破坏、不改写冻结 `read_current` authority。
- 真实 GSO×星海 49→35、14 组折叠、ON_SALE/UNKNOWN 证据保留、深圳 1:1、sidecar 缺失/无效回退、输出列/类型/排序兼容、重复运行确定性——**全部由独立真实数据回归确认通过**。
- 无会破坏现有消费者或推荐/票务语义的缺陷。
- 附 2 个**非阻塞商品性说明**（§3 开放项）：展示产物消费端定位、sidecar 归档路径约定（及 rule_version 定格）。

**完成,等待总控验收。** 未做任何生产修改,仅为增量交付：`tests/m6/guangzhou/test_m7_gz_display_dedup_independent_acceptance.py`（16 例）+ `fixtures/cross_source_gz/`（真实证据 fixture）。
