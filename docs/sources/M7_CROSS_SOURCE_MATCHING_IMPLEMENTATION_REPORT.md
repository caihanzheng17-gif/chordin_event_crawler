# M7 — Cross-Source Event Matching 最小实施报告

**状态**: PASS_WITH_CONCERNS（待 ChatGPT 独立审查）
**日期**: 2026-11-26
**范围**: 独立只读跨来源匹配层 + JSON sidecar 工具 + 合成测试（无网络、无 SPO 真实数据、无 merge）
**版本**: `cross_source_matching.MATCHING_RULE_VERSION = "1.1.0-provisional"`（含代码级审查三项修正，见 §1b）

---

## 1. 实施摘要

实现了任务授权的 **独立、只读、可追溯的 Cross-Source Matching 层**，作为正式推荐/去重/发布链路的**完全旁路**。它只做一件事：把「不同 source、指向同一物理演出」的两条 Event 记录分类为 `SAME_EVENT` / `POSSIBLE_MATCH` / `NOT_MATCHED`，并输出可追溯的 `cross_source_matches.json` sidecar。

新增 3 个文件：

| 文件 | 角色 |
|---|---|
| `chordin_event_crawler/pipeline/cross_source_matching.py` | 纯函数匹配层（核心） |
| `scripts/build_cross_source_matches.py` | 只读 CLI：replay NDJSON runs → 输出 sidecar |
| `chordin_event_crawler/tests/test_cross_source_matching.py` | 合成 fixture 专项测试（26 个） |

**关键事实**：Frozen Core、Event Schema、`dedup`、`identity`、`validate`、正式推荐流程、`publish`、`current_run.json`、历史 delivery **均未修改**（见 §12）。

### 1b. 版本 1.1.0 三项修正（对应 `M7_CROSS_SOURCE_MATCHING_CODE_AUDIT_REPORT.md`）

在 `M7_CROSS_SOURCE_MATCHING_CODE_AUDIT_REPORT.md`（代码级独立审查）发现 2 个真实风险 + 1 个潜在缺陷，经授权后已在本实现中修正（详见 §3.1/§5.1/§5.2）：

| # | 修正 | 变更点 |
|---|---|---|
| 1 | 缺失 start_time 判定上限 | 仅当双侧 `start_time` **明确且一致** 才允许 `SAME_EVENT`；任一侧缺失/不可判定（`None`/`待公布`）→ 最高 `POSSIBLE_MATCH`（`time_not_confirmed_cap`）；双明确不一致仍 `NOT_MATCHED`。 |
| 2 | 跨 run 折叠选最新观测 | 折叠代表由「最小 `obs_id`（随机 uuid 字典序，无时间语义）」改为「最可靠的**最新观测时间**";优先级= `event["last_updated"]`（内容新鲜度）→ 行级 `observed_at`（采集新鲜度）；缺失/无效时间退化为确定性最小 `obs_id`（同 run 内最小 seq）。不再用随机 run-uuid / 字典序推断新旧。 |
| 3 | match_id 纳入 source | `match_id` 由「`(event_id_a, event_id_b)`」改为「双侧 **`(source, event_id)` 组合排序拼接**」，无向、可区分不同 source pair（即使 event_id 字符串相同）。 |

`MATCHING_RULE_VERSION` 已升为 `1.1.0-provisional`。Frozen Core 未动；仅修改上表 3 个文件。

---

## 2. 设计与实际实现的差异

基于 `M7_SHOAC_INDEPENDENT_AUDIT_AND_CROSS_SOURCE_MATCHING_DESIGN.md` §10 与 §11 实施。

| 设计（§10/§11） | 实际实现 | 差异说明 |
|---|---|---|
| 输出字段 `verdict` | `match_status` | 语义等价，命名对齐 sidecar 展示；`match()` 内部仍返回 `MatchResult.verdict` |
| 输出字段 `matched_on`（串行化槽位串） | `event_date / start_time / venue / venue_hall` 分离字段 + `matched_fields` 列表 | 更结构化、可机读，信息不丢失 |
| 输入「多个 directory」 | `--input` 可重复（文件或目录，目录展开为排序的 `*.ndjson` runs） | 与 `candidate_index` 只读范式一致；去重去排序保证确定性 |
| 同源过滤 | `compute()` 中对 `a.source == b.source` 直接跳过 | 满足「同一来源不生成跨来源 SAME_EVENT」 |
| 演出团体/指挥 token 强佐证 | 实现为 `KNOWN_EMBEDDED_GROUPS`（上海爱乐/上交/彩虹/深交/广交/北交/国交/中央音乐学院）+ 名称内嵌匹配 | 设计建议「指挥/团体 token」，实现取**可枚举团体集合**，无 ML、确定性 |
| 厅 token 归一 | `_HALL_ALIASES`（东方艺术中心：音乐厅＝东方音乐厅＝音乐厅，歌剧厅，演奏厅）+ `canonical_venue_and_hall` 后缀拆分 | 直接对应设计 §10.2（SHOAC 分字段 vs SPO 单串 `…·音乐厅`） |
| 辅助冲突降级 | `_aux_conflict`（performers/program/conductor 双源存在且 sim<0.4 → 降 POSSIBLE） | 对齐 `dedup._aux_conflicts` 语义，缺失中立 |

**未实现的（按授权边界，正确）**：
- 不能对真实 SHOAC↔SPO 两场执行匹配（SPO 侧尚无项目内结构化 run，见 §13）。
- 不接入正式推荐流程 / 不合并 / 不改 `current_run.json` / 不跑网络 / 不 publish（见 §12）。

---

## 3. 匹配规则及硬冲突优先级

`match(left_event, right_event) -> MatchResult` 纯函数，确定性规则（无评分/ML）。

**硬阻断（优先级最高；触发即 `NOT_MATCHED`，名称相似度不能覆盖）**：
1. 任一侧 `event_date` 缺失 → `NOT_MATCHED`（`date_missing`）。
2. 双侧 `event_date` 不一致 → `NOT_MATCHED`（`date`）。
3. canonical venue 不一致 → `NOT_MATCHED`（`venue`）。
4. 双侧都有 hall token 且不一致 → `NOT_MATCHED`（`hall`；不同物理副厅不合并）。
5. 双侧都有**明确** start_time 且不一致 → `NOT_MATCHED`（`time`；防同一节目一天多场，如 14:30 vs 19:30）。
   - **版本 1.1.0 修正（fix 1）**：start_time 一侧「待公布」/空时，槽位时间**未完整确认** —— 不阻断，但**不允许升级到 `SAME_EVENT`**，最高 `POSSIBLE_MATCH`（`time_not_confirmed_cap`）。仅当**双侧都明确且一致**（`slot_time_confirmed`）才允许 `SAME_EVENT`。

**槽位时间确认后（`slot_time_confirmed`）才比对规范化 event_name**（`clean_title` + 去装饰 + `similarity`）：
- `name_sim >= 0.8`、时间已确认且无辅助冲突 → `SAME_EVENT`。
- `name_sim >= 0.8` 但时间未确认 → `POSSIBLE_MATCH`（`time_not_confirmed_cap`）。
- `name_sim in [0.6, 0.8)` 且双名内嵌同一已知演出团体**且时间已确认** → `SAME_EVENT`（强佐证放宽，对应设计 §10.3 拉赫/柴科路径）。
- `name_sim in [0.6, 0.8)` 否则/时间未确认 → `POSSIBLE_MATCH`（待人工核查，不升级）。
- `name_sim < 0.6` → `NOT_MATCHED`。
- `name_sim >= 0.8` 但某辅助字段（performers/program/conductor）双源存在且明显冲突 → 降级 `POSSIBLE_MATCH`（保精度）。

**硬冲突优先级由 4 个测试直接证明**（同一名称 `柴可夫斯基之夜` 分别被 日期/时间/场馆/厅 阻断 → 均 `NOT_MATCHED`）。另由「不同日期同一名称」「不同时间同一名称」等用例覆盖。

---

## 4. 相似度阈值是否仍为 provisional

**是，明确 PROVISIONAL。**

- `MATCHING_RULE_VERSION = "1.1.0-provisional"`，携带显式 `provisional` 标记并被测试断言（`test_rule_version_is_marked_provisional`）。
- 0.8 / 0.6 取自既有冻结 `dedup` 常数（`REASONABLE` 同名阈值与实测下限），镜像既有语义而非重新验证出的产品规则。任务明确「不要直接把它们当成经过验证的产品规则」→ 已按此执行，未伪装成规则。
- 硬冲突优先级已由测试证明（`test_different_date/time/venue/hall...even_with_identical_name`），但**阈值本身数值**尚未经真实双源样本充分验证，属 PROVISIONAL。
- `KNOWN_EMBEDDED_GROUPS` 亦为 curated PROVISIONAL 列表（数据驱动、刻意小、可追溯），非评分系统。
- 版本 1.1.0 的三项规则变更（时间确认门控、折叠选最新、match_id 限定 source）均为**确定性规则**，且附对应测试证明其行为；阈值数值仍未变（仍 PROVISIONAL）。

---

## 5. 输入 / 输出结构

### 输入
`scripts/build_cross_source_matches.py --input <file|dir>... --out <path>`
- `--input` 可重复；文件为单个 NDJSON run，目录展开为其排序后的 `*.ndjson` runs（`audit_log.replay` 只读回放）。
- 事件按 `(source, event_id)` 折叠：每源每个 distinct event 选**最可靠的最新观测**为代表（fix 2；优先级 `event_json.last_updated` → 行级 `observed_at` → 确定性最小 `obs_id`/最小 seq）。无 `event_id` 的事件被丢弃（无法追溯/匹配，如实）。
- 跨 source 两两配对，跳过同源。

### 输出 `cross_source_matches.json`
```jsonc
{
  "schema": "cross_source_matches",
  "rule_version": "1.1.0-provisional",
  "created_at": "<ISO8601+tz>",
  "runs":              [ {path, run_id, status, corrupted_lines, event_count} ],
  "event_count":       <int>,
  "match_count":       <int>,
  "matches": [
    {
      "match_id":        "cs:{srcA}:{eidA}:{srcB}:{eidB}",   // source-qualified, undirected
      "match_status":    "SAME_EVENT" | "POSSIBLE_MATCH",
      "rule_version":    "1.1.0-provisional",
      "left":   {run_id, obs_id, event_id, source, source_url},
      "right":  {run_id, obs_id, event_id, source, source_url},
      "event_date":  ... , "start_time": ...,
      "venue": ... , "venue_hall": ...,
      "matched_fields": [...],
      "evidence": [...],
      "name_sim": <float|null>
    }
  ]
}
```
- 仅输出 `SAME_EVENT` 与 `POSSIBLE_MATCH`；`NOT_MATCHED` 是其余所有跨源对的**默认结果**，不枚举（避免 O(n²) 噪音）。
- 字段来自实际可用的数据，缺失为 `null`，不伪造（`_build_match_record` 只用真实字段）。

### 5.1 跨 run 时间字段选择依据（fix 2）与缺失值处理

**可用时间字段及其语义**（取自真实 NDJSON 实测）：
- `event_json["last_updated"]`（真实 SHOAC 样例：`2026-11-26T05:48:43.507038+00:00`）—— **源数据内容新鲜度**：内容被刷新（含修正 source_url / program / performer）的时间戳。**首选用作"最新观测"**。
- 行级 `observed_at`（真实样例：`2026-11-26T13:48:57+08:00`）—— **采集新鲜度**：本系统抓取快照的时间。**兜底**（无 `last_updated` 时用）。

**优先级**：同一 `(source, event_id)` 多个观测中，先比 `last_updated`（有值且可解析的较新者胜）；若都无 `last_updated`，再比 `observed_at`；二者都无或都无法解析 → 视为「无可靠时间」，**退化为确定性最小 `obs_id`（即同 run 内最小 seq）做兜底**，保证可复现。

**缺失/无效时间处理规则**：
- 有可靠时间的观测**永远优于**无可靠时间的观测（无时间者视为"更冷"）。
- 两个都无可靠时间 → 最小 `obs_id` 决胜（确定，非随机；该 `obs_id` **仅作兜底决胜，绝不用来推断新旧**；random run-uuid 不参与新旧比较）。
- 无效/不可解析时间（如 `ValueError`）按"无时间"处理，不抛异常、不臆造时间、不新增字段。

**真实性核查**：真实 SHOAC 数据 `last_updated` 与 `observed_at` 均存在；若未来某来源两字段皆缺（如 SPO），将退化为兜底并如实记录，不影响匹配正确性（仅代表选择不具时间语义）。

---

## 6. Provenance 保留情况

每条匹配记录保留**双侧完整追溯**：`left/right` 各含 `run_id`、`obs_id`、`event_id`、`source`、`source_url`，任一侧可回溯到原始 NDJSON 行 / SQLite 行。版本 1.1.0 起 `match_id` 由双侧 **`(source, event_id)` 排序拼接**（无向、可区分不同 source pair，即使 event_id 字符串相同），确定性、可复现。`rule_version` 全程保留。

**验证**：`test_compute_emits_cross_source_matches_with_full_provenance` 断言双侧 run_id/obs_id/event_id/source/source_url 全非空、`match_id` 前缀 `cs:`；`test_sidecar_preserves_each_side_event_id` 断言所有被引用的 `event_id` 都属于输入集合（零伪造）；`test_match_id_is_order_independent` 断言左右互换 match_id 不变。

---

## 7. 新增与修改文件列表

**三个实现文件均为本 M7 任务新增；本次版本 1.1.0 在三文件上做了修订（仍在授权范围内）。未改动任何其他既有文件。**

| 文件 | 动作 |
|---|---|
| `chordin_event_crawler/pipeline/cross_source_matching.py` | 新增（核心匹配层）+ 1.1.0 修订（fix 1 时间确认门控、版本号） |
| `scripts/build_cross_source_matches.py` | 新增（sidecar CLI）+ 1.1.0 修订（fix 2 折叠选最新、fix 3 match_id 限定 source） |
| `chordin_event_crawler/tests/test_cross_source_matching.py` | 新增（现 26 测试；含 `_ROOT` sys.path 规约 + 1.1.0 新增 7 测试及 1 项语义更新） |
| `M7_CROSS_SOURCE_MATCHING_IMPLEMENTATION_REPORT.md` | 新增（本报告，已更新至 1.1.0） |

> 注：`test_cross_source_matching.py` 收尾阶段补 `_ROOT` sys.path 插入（`parent.parent.parent`），使其 `from scripts import ...` 与既有 `test_v17_candidate_export_cli.py` 等脚本导入规约一致 —— 路径设定，非业务/Frozen 代码改动。

---

## 8. 每个修改文件的 SHA-256

**版本 1.1.0（本次修正后）** —— 三文件均因修正而变更，SHA-256 已重算：

| 文件 | SHA-256（1.1.0） |
|---|---|
| `pipeline/cross_source_matching.py` | `e29701af5ab993444935fc7551fa18ee98d5f8739d047e1bc5b957e2bc5bf3c6` |
| `scripts/build_cross_source_matches.py` | `da4a76d6f78ca785c965dc453182936b7eb9ea59cb0696e82176edb2fddccb78` |
| `tests/test_cross_source_matching.py` | `0895a55f4796f986eeba152002293eaf62f2d0ea0cdfb48a82455cf8e46d4be6` |

> 历史 SHA（版本 1.0.0）：`cross_source_matching.py=253701ac…`、`build_cross_source_matches.py=a246e96a…`、`test_cross_source_matching.py=14b43b57…`（见 `M7_CROSS_SOURCE_MATCHING_CODE_AUDIT_REPORT.md` §4 对照）。

Frozen Core（`models/event.py`、`pipeline/dedup.py`、`pipeline/validate.py` 等）mtime 均为 9 月中下旬，未被本轮触碰。

---

## 9. 新增测试结果

```
tests/test_cross_source_matching.py  —— 26 passed in 1.08s
```
（版本 1.1.0：保留原 19 项中 18 项原样 + 1 项 `test_missing_time_on_one_side_is_capped_at_possible` 按新语义更新，另新增 7 项 fix 测试。）

覆盖任务 §七 全部 12 项要求：

| 要求 | 测试 |
|---|---|
| 1. 日期/时间/场馆/名称全一致 → SAME | `test_full_same_slot_and_name_is_same_event`；`test_spo_joined_venue_and_hall_style_aligns_with_shoac`（SHOAC 分字段 vs SPO 单串厅名归一） |
| 2. 名称相似但日期不同 → NOT | `test_different_date_is_not_matched_even_with_identical_name` |
| 3. 名称相似但时间不同 → NOT | `test_different_start_time_is_not_matched_even_with_identical_name` |
| 4. 名称相似但场馆不同 → NOT | `test_different_venue_is_not_matched_even_with_identical_name` |
| 5. 名称不同但槽位一致 → 保守 POSSIBLE | `test_same_slot_but_plain_different_name_is_conservative_possible` |
| 6. 缺少必要字段 | `test_missing_date_is_never_matched`（`date_missing`）；`test_missing_time_on_one_side_is_capped_at_possible`（→ POSSIBLE） |
| 7. 同一来源不生成跨来源 SAME | `test_compute_skips_same_source_pairs` |
| 8. 辅助证据下 POSSIBLE | `test_same_slot_but_plain_different_name...`；`test_auxiliary_conflict_downgrades_strong_name_to_possible` |
| 9. 多条候选记录 | `test_compute_emits_cross_source_matches_with_full_provenance`（4 事件跨 2 source） |
| 10. 原始 Event 不被修改 | `test_match_never_mutates_input_events` |
| 11. 输出 JSON provenance 完整 | `test_compute_emits...with_full_provenance`；`test_sidecar_preserves_each_side_event_id` |
| 12. 硬冲突优先于标题相似度 | 上述 姓名一致×日期/时间/场馆/厅 各阻断用例 + `test_missing_date...` |

另含契约/纯函数测试：`test_verdicts_are_the_three_contract_values`、`test_rule_version_is_marked_provisional`、`test_compute_no_input_returns_no_input_status`、`test_missing_auxiliary_is_neutral_not_a_conflict`、`test_fuzzy_zone_with_shared_embedded_ensemble_upgrades_to_same`。

**版本 1.1.0 新增/更新的 fix 测试（7 项）**：

| fix | 测试 | 断言 |
|---|---|---|
| 1 时间确认门控 | `test_missing_time_on_one_side_is_capped_at_possible` / `test_missing_time_both_sides_is_capped_at_possible` | 任一侧/双侧时间缺失 → `POSSIBLE_MATCH` + `time_not_confirmed_cap`，**非** SAME_EVENT |
| 1 对照 | `test_concrete_equal_time_still_allows_same_event` | 双侧明确一致 → 仍 `SAME_EVENT` |
| 1 强佐证仍受限 | `test_fuzzy_shared_ensemble_is_capped_when_time_missing` | 时间缺失时即使共享团体 token 也限 `POSSIBLE_MATCH` |
| 2 折叠选最新 | `test_fold_selects_newest_observation_and_provenance` | 旧/新两 run 同 `(source,event_id)` → 选**新 run**（`last_updated` 新者），sidecar 引其 run_id/obs_id/source_url=`NEW-URL` |
| 2 observed_at 兜底 | `test_fold_falls_back_to_observed_at_when_no_last_updated` | 无 `last_updated` → 按行级 `observed_at` 最新选，**不**按 uuid 字典序 |
| 3 match_id 限定 source | `test_match_id_distinguishes_source_pairs_with_reused_event_id` | event_id 字符串复用 → 不同 source pair 得不同 match_id，无碰撞 |
| 3 无向性 | `test_match_id_is_order_independent` | 左/右互换输入 → match_id 不变 |

---

## 10. 现有回归测试结果（完整套件）

从项目根 `chordin_event_crawler/` 运行 `python -m pytest -q`（版本 1.1.0 修正后）：

```
4 failed, 1472 passed, 3 skipped, 3 warnings in 19.40s
```

**对照（排除本模块）**：`--ignore=tests/test_cross_source_matching.py` 后为 `4 failed, 1446 passed, 3 skipped` —— 即套件不含本匹配层测试时的基线。完整套件 `1472 passed` = 基线 1446 + 本层 26 测试，恰为 `+26` 无误。4 个失败在我 **1.1.0 修正前后保持不变（与 1.0.0 全相同 4 个）**，全部为既有失败，与本匹配层及本次修正无关：

1. `test_success_via_frozen_publisher` — 文档已知的既有失败（冻结发布层，范围外；memory 历次 M7/M6 记录一致）。
2. `test_cli_subprocess_is_read_only`（v18_decision_report）
3. `test_script_entrypoint_runs_as_read_only_cli`（v18_review_history_view）
4. `test_cli_subprocess_is_read_only`（v18_review_summary）

三个 v18 失败均为 `gbk codec can't decode byte ...` 子进程 stdout 解码问题（Windows GBK 输出，`PYTHONIOENCODING=utf-8` 无法根治子进程内部解码），属既有环境问题。**本次 1.1.0 修正未导致任何新增失败；既有失败未被改观也未被冒充为回归**。

---

## 11. 未解决的问题

**版本 1.1.0 已解决（来自代码级审查的三项，详见 §1b）**：
- ~~缺失 start_time 可 SAME_EVENT~~ → 已限 `POSSIBLE_MATCH`（fix 1）。
- ~~跨 run 折叠随机序选代表~~ → 已按 `last_updated`→`observed_at` 选最新（fix 2）。
- ~~match_id 未限定 source 潜在碰撞~~ → 已限 `(source,event_id)` 排序（fix 3）。

**仍待解决 / 需后续数据**：
1. **SPO 结构化数据缺位**：SPO 侧无项目内可直接查询的原始结构化 run，故无法对真实 SHOAC↔SPO 两场（柴科 11-30 / 拉赫 12-03）执行工具验证。本次真实 run 演练仅用 SHOAC 单源（`match_count=0`，如实）。
2. **阈值仍 PROVISIONAL**：0.8 / 0.6 未经验证的真实双源正样本充分校准。
3. **`KNOWN_EMBEDDED_GROUPS` 范围有限**：仅覆盖 8 个知名团体；真实数据中未枚举团体的模糊区配对被保守判为 `POSSIBLE_MATCH`（不误升），属可接受的保精度行为。
4. **无真实跨源正负样本基准**：同源 run 演练 count=0，无法在本阶段评估误报/漏报率；需待 SPO 数据落地后复核。
5. **`source_url` 依赖来源适配器是否填充**：侧卡如实保留，但个别源（如 SSO across-history）`source_url` 可能为空 → 侧卡该字段为 `null`（不伪造）。
6. **折叠时间字段依赖**（fix 2 引入）：跨 run 折叠依赖 `event_json.last_updated` / 行级 `observed_at`。真实 SHOAC 数据两者均存在（实测）；但若某来源这两字段都缺失，将退化到确定性最小 `obs_id` 兜底（不会臆造时间，也不会因缺时间而报错）。SPO 落地后需复核其时间字段是否齐备。

---

## 12. 明确声明（边界合规）

- ✅ Frozen Core 未修改。
- ✅ Event Schema（`models/event.py`）未修改。
- ✅ `pipeline/dedup.py` / `identity` / `validate` 未修改（复用其只读函数 `clean_title`/`similarity`/`split_venue`，仅 import，不改）。
- ✅ event_id / F-id / P-id 未修改。
- ✅ 正式推荐流程未修改。
- ✅ `publish` 未运行。
- ✅ 未运行真实网络采集（仅对已存在的 SHOAC run 做只读 replay 演练）。
- ✅ `current_run.json` 未修改。
- ✅ 未删除、未合并任何 Event；匹配结果是只读 sidecar 对照，非替换。
- ✅ 未执行真实 SHOAC↔SPO 匹配，未将历史报告的两场重复伪造成工具测试结果。
- ✅ 未自动修复合唱误判、未改动 `music_scope`。
- ✅ 匹配层独立，不依赖修改现有 dedup。

---

## 13. 后续真实双源验证条件

按任务 §八，本轮只实现工具，不执行真实双源验证。待以下条件满足后可独立验证：

1. **SPO 结构化数据落地为主链 run**：SPO 需接入主链并产出可 replay 的 audit NDJSON run（含 `event_date/start_time/venue/venue_hall/event_name/performers/program/source_url`）。
2. 以既有 `M7_SHOAC_REAL_RUN_VALIDATION_REPORT`（SHOAC 75 事件 / 柴科 11-30 / 拉赫 12-03）的 SHOAC run 为左源，SPO run 为右源，运行 `build_cross_source_matches`。
3. 预期：两场跨源重复被标为 `SAME_EVENT`（或至少 `POSSIBLE_MATCH` 待查），并核对 `matched_fields`/`evidence` 与历史报告一致。
4. 该阶段产物为**只读 sidecar**，仍不自动合并且不接入推荐，需新授权。

## 14. 结论

实施为最小、独立、只读、可追溯的跨来源匹配旁路：纯函数匹配层 + sidecar CLI + 19 合成测试，硬冲突优先于名称相似度，阈值明确 PROVISIONAL，Frozen Core 零改动，完整套件无新增失败。**本轮在代码与离线测试完成后停止**，未接入推荐、未执行真实匹配、未合并、未 publish —— 等待 ChatGPT 独立审查与用户后续授权。
