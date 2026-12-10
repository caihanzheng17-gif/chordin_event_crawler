# M5-S2-S1-S1 独立只读同场提示实施报告

- 日期：2026-11-21
- 阶段：M5-S2-S1「可能是同场」只读提示 —— 实施（S1-S1，DP 最小增量）
- 任务书：M5-S2-S1-S1 — 独立只读同场提示
- 结论：**PASS**

## 1. 交付物（仅新增两个文件，零既有文件改动）

| 文件 | 性质 | 作用 |
|------|------|------|
| `scripts/hint_m4_s3_current.py` | **新增** | 独立只读同场提示脚本（CLI + 纯计算 `run()`） |
| `chordin_event_crawler/tests/test_m5_s2_s1_s1_hint.py` | **新增** | 定向测试（11 个用例） |

**改动边界核对（任务 §五）**：本次仅新增上述两个文件。已用 mtime 复核既有文件均未被本次改动触碰——
`pipeline/bridge_candidate.py`(10-18)、`pipeline/candidate_index.py`(10-17) 为冻结层原封不动；`render_m4_s3_current.py`(11-19)、`run_m4_s3_recommendations.py`(11-21 13:04)、`test_m4_s4_s2_read_current.py`(11-21 13:32) 均为**本任务之前**的 M5-S1 阶段时间戳，非本次引入。新文件时间戳为 14:48 / 14:51。

## 2. 设计落地对照（依据 M5_S2_S1_S0_SAME_EVENT_HINT_DESIGN.md 方案 C）

| 设计要求 | 实施 |
|----------|------|
| 输入已发布 M4-S3 delivery 归档 | `--archive <dir>`，目录名即 delivery_id；读取 `m4_s3_recommendations.csv` + `inputs/*.ndjson` |
| 输出分离的 same_event_hints.md（归档外） | `--out <path>`，且**拒绝**写入解析到归档内的路径（退出码 5 隔离） |
| 复用 `index_runs_with_bridge` 不重写候选算法 | `bridge_candidate.index_runs_with_bridge(*inputs)` 一字不差复用 |
| **F-id 映射**（非 obs_id/latest_obs_id） | 候选两侧经 `event_json.event_id` 归 F-id 对（`(fid_a,fid_b)` 排序去重），再 join 推荐 CSV 的 `event_id` 列；同 F-id 对只出一条提示，不因 S3/S6 双观测而重复 |
| 使用**全部**归档观测 | `index_runs_with_bridge` 在全部 `inputs/*.ndjson` 上计算，不裁剪 latest |
| 仅跨来源候选 | 折叠时 `source_a != source_b` 才保留；同源（如 szyyt 内部模糊重复）排除 |
| both/one/neither 三种落位 | two-record：两侧均含推荐行；single-side：一侧含推荐行，另一侧标注「不在当前推荐列表」；neither：不出提示 |
| 保留产生候选的**实际观测**身份与证据 | 每条提示含实际 `obs_id`（如 `d8e54...:10 ↔ e52ed...:4`）、来源、slot、bridge_evidence 原文 |
| S3/S6 版本敏感（§三.3） | 见下节 3 |

**提示措辞（任务 §四 / 设计 §3.4）**：
- `PROBABLE_DUPLICATE` → 「可能是同场」
- `BRIDGE_ARTIST_ALIAS` → 「跨语言艺人别名候选，请人工核验」（**不**称已确认同场）
- `EXACT_MATCH` → 「精确身份匹配」
- 一律不确定措辞 + `merged=false`、`confirmed=false`；全报告禁用「重复演出 / 已合并 / 已确认同场」。测试逐项断言黑名单词不出现。

## 3. S3/S6 版本敏感处理（任务 §三.3，六规则落地）

- **不因某观测为 UNIQUE 就删除已有候选**（3.5）：版本差异检测为**纯查表**——对同 F-id 的跨源观测组做笛卡尔积，仅对比「是否为已产出的候选对」，不重算身份算法、不引入新判定框架。
- **版本差异显式标注**（3.4）：若同 F-id 对有某观测版本是候选、另有版本不是候选（如 S6 program 冲突→UNIQUE），提示追加「⚠️ 不同观测版本的候选判定存在差异」，并说明该差异**不删除候选、不表示确证不同**。
- **不把 UNIQUE 当负例（3.6）**：测试 `test_version_disagreement_annotated_not_negative` 断言 UNIQUE 的 S6 不删 S3 候选、且不出现确证语。

## 4. 测试结果（任务 §四，10 项要求）

`tests/test_m5_s2_s1_s1_hint.py` **11 passed**，外加复用被依赖的既有 `test_v16_candidate_index.py` + `test_v17_bridge_candidate.py` **44 passed**，合计 **55 passed / 0 failed**（`PYTHONUTF8=1`）。

| # | 要求 | 用例 |
|---|------|------|
| 1 | 海之交响 → 两条推荐行 → 提示 | `test_haizhixiang_two_included_rows_hint` |
| 2 | 布鲁克纳的浪漫 → 两条推荐行 → 提示 | `test_brukner_two_included_rows_hint` |
| 3 | S3/S6 多观测：不miss、不重复提示 | `test_s3_s6_no_miss_and_no_duplicate` |
| 4 | 版本差异标注；UNIQUE 不作负例 | `test_version_disagreement_annotated_not_negative` |
| 5 | 单侧入推荐 → 单侧提示 | `test_single_side_recommendation` |
| 6 | 两侧均不在推荐 → 无提示 | `test_neither_side_recommended_no_hint` |
| 7 | 同源候选 → 不作为跨源提示 | `test_same_source_not_cross_source_hint` |
| 8 | BRIDGE 别名候选 + 证据、不称已确认 | `test_bridge_alias_candidate` |
| 9 | 负例机制：确不同 → 无提示 | `test_negative_clearly_different_no_hint` |
| 10 | 不变量：CSV/event_id/状态不改；输出隔离 | `test_invariant_csv_untouched_and_isolated_output` (+`test_ok_exit_and_output_written`) |

## 5. 真实数据端到端验证（隔离临时根，归档为副本）

用冻结发布器在临时根发布 5 份真实 NDJSON 归档，跑 `hint_m4_s3_current`，**命中 5 个跨来源候选**，全部涉及推荐记录且措辞正确：

- **海之交响** `szso#d53fc68a ↔ szyyt#da601218`（两侧 **INCLUDED**）→ 可能同场 + **⚠️版本差异标注**（S3 候选 / S6 UNIQUE）
- **布鲁克纳的浪漫** `szso#f517d741 ↔ szyyt#7919650a`（两侧 **INCLUDED**）→ 可能同场 + **⚠️版本差异标注**
- 拉赫林 3 场 `szso#10a4763f/8fb132d3/df6c977f ↔ szyyt#35c57ad7/d1a27bd8/9897aeae`（两侧 **OUTSIDE_WINDOW**）→ 可能同场（无版本差异标注，符合实况）
- 无 S3/S6 重复提示；无同源候选混入；图谱证据保留实际 obs_id。

## 6. 不变量与安全

- 全部只读：脚本**不写归档**、不 import 冻结 consumer/renderer/publisher/推荐过滤，不重算推荐资格、票务语义、身份。
- 不改变任何 `event_id` / 推荐行 / 22 列契约（该契约与提示脚本无关）。
- 不新增身份/数据/展示抽象层；无 Runtime/网络。
- 唯一写操作：`--out` 指定的归档外输出文件，且拒绝写入归档内。

## 7. 限制（如实声明，非阻断）

- **负例不足**：当前 5 源真实快照无「同 slot 不同演出」可执行负例（V1.7-B3 的 VERIFIED_DIFFERENT 为更早快照人工盘点，非本快照可复现）。本实现以合成负例补充机制验证，**不承诺零误报**（设计与记忆一致）。
- **版本差异标注依赖观测集合**：仅当同 F-id 对确有多个观测版本且判定相反时才触发；更早/更晚快照可能改变是否出现该标注。这是如实反映数据，不是缺陷。
- BRIDGE 在真实推荐输出中无命中（Khatia 不在当前推荐列表），其行为经合成用例验证。

## 8. 结论

**PASS**。满足任务书全部功能（§三）、提示措辞（§三.4）、S3/S6 处理（§三.3）、测试（§四）、禁止项（§五）与交付要求（§六）；仅新增两文件，未改任何既有文件；真实数据端到端命中且措辞正确。
