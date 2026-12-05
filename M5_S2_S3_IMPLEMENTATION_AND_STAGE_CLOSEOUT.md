# M5-S2-S3 — 只读展示适配器实施与阶段封板

- 阶段：**M5-S2-S3 实施 + 阶段验收**
- 日期：2026-11-21
- 依据 / 前置设计：
  - `M5_S2_S2_DISPLAY_INTEGRATION_DESIGN.md`（**方案 B**：新增独立只读展示适配器，紧邻对应演出展示同场候选提示，不触碰冻结边界）
  - `M5_S2_S1_S1_SAME_EVENT_HINT_IMPLEMENTATION.md`（只读提示生成器，PASS）
  - `scripts/hint_m4_s3_current.py`（M5-S2-S1，只读候选提示生成器）
  - `scripts/render_m4_s3_current.py`（M4-S5-S2，**冻结**只读展示渲染器，本阶段不修改）
  - M5-S1（推荐 CSV 19→22 列扩展；本阶段以 19 列契约为基准，兼容 22 列）

---

## 1. 目标与设计依据（方案 B）

让跨来源「可能是同场」候选提示**紧邻对应推荐演出**展示，用户无需跨文档人工对照。

依 S2 设计，三种方案比较后选择 **方案 B**：

| 维度 | 方案 A 独立材料 | 方案 B 独立只读适配器（选定） | 方案 C 扩展现有渲染器 |
|---|---|---|---|
| 冻结影响 | 无 | **无**（仅新增，不改冻结） | 破坏 M4-S5-S2 冻结边界 |
| 用户可读性 | 弱（跨文档对照） | 强（同条演出旁见提示） | 强（同 B） |
| 实现成本 | 零（现状） | 低（薄只读脚本） | 中（改冻结+改测试） |

**方案 B 要点**：只新增**一个薄只读组合脚本**，**复用**（import）提示生成器已有的纯函数（`bridge_candidate.index_runs_with_bridge` + `_folded_candidates`），**不重实现**候选生成与渲染语义；不新增数据层/配置/抽象框架；不触碰任何冻结对象。

---

## 2. 新增文件

本阶段**仅新增两个文件**，零既有文件改动（mtime 复核确认）：

| 文件 | 作用 |
|---|---|
| `scripts/attach_same_event_hints_m4_s3_current.py` | 只读展示适配器（CLI `--archive` / `--out` + 纯计算 `run()` + `build_markdown()`） |
| `tests/test_attach_same_event_hints_m4_s3_current.py` | 适配器 9 个测试用例 |

### 2.1 适配器运行方式（只读、无副作用）

- 只读输入（唯一数据源 = M4-S3 归档）：
  - `m4_s3_manifest.json`
  - `m4_s3_recommendations.csv`（以 19 列契约为基准）
  - `inputs/*.ndjson`
- 复用 `hint_m4_s3_current.index_runs_with_bridge(*ndjson)` → `_folded_candidates(bridged)`。
- 输出 `recommendations_with_hints.md`，写在与归档**隔离**的独立目录；**拒绝**写入归档内部（`OUTPUT_INSIDE_ARCHIVE` 防护）。
- 通过 `importlib.util.spec_from_file_location` 加载冻结提示生成器模块，**不触碰冻结 import 链**。

---

## 3. 核心功能

### 3.1 端点状态（`(event_id, source)` 联合确定，F-id 单独不判定）

| 状态 | 判定 | 进入推荐主体 |
|---|---|---|
| **INCLUDED** | CSV 有匹配行 且 `recommendation_status == INCLUDED` | ✅（展示锚点，仅此状态） |
| **OUTSIDE_WINDOW** | CSV 有匹配行 且 `recommendation_status != INCLUDED` | ❌（仅作提示引用，不入主体） |
| **NO_CSV** | CSV 无匹配行 | ❌（不得与 OUTSIDE_WINDOW 互推） |

三状态独立；`CSV 行是否存在` 与 `是否 INCLUDED` 是两件不同的事，互不推断。

### 3.2 锚定与未锚定处理

- **只在 INCLUDED 端点旁**注入提示（`hints_by_es` 按 `(event_id, source)` 索引）。
- 提示块互相指向对方端点；另一侧为 OUTSIDE_WINDOW 或 NO_CSV 时在提示内注明，**不**重新加入推荐。
- **两侧均非 INCLUDED** 的候选 → 进入文末「窗口外 / 无记录候选参考」区，保留候选 + observation 证据，不构成推荐。
- 权威完整推荐清单始终是冻结渲染器的 `recommendations.md`；本报告为**带同场提示的叠层视图/补充**，不解析、不改写前者（S2 §6 R1/R2 缓解）。

### 3.3 候选语义全程保留

- 措辞统一「**可能是同场**」，绝不出现「已合并 / 重复演出 / 已确认同场」。
- 每处提示带 `merged=false`、`confirmed=false`。
- 另一侧表述为「来源 X 的记录」而非「重复记录」。
- **S3/S6 版本差异**（同 F-id 对有观测版本判 UNIQUE）以一行说明保留：不删除候选、不表示确证不同。
- **不自动合并候选、不改 `event_id`、不改推荐排序/状态/数量。**

### 3.4 Observation 双侧证据

逐条保留 `obs_a（source_a） ↔ obs_b（source_b）` 原始 evidence，即 `run:seq` + 来源，按候选逐行列出。

### 3.5 Markdown 特殊字符转义

适配器 `_md()` 对输出值做单行化（换行→空格）并对 `\ \` \` * _ # > [ ] ~` 转义，`test_markdown_special_chars_do_not_break_structure` 覆盖，确保事件名/来源等含特殊字符不破坏 Markdown 结构。

---

## 4. 测试证据

本阶段测试 + 冻结提示测试合计（S4 已复跑核实）：

| 测试集 | 结果 |
|---|---|
| `tests/test_attach_same_event_hints_m4_s3_current.py`（适配器） | **9 passed, 0 failed** |
| `tests/test_m5_s2_s1_s1_hint.py`（冻结提示生成器） | **17 passed, 0 failed** |
| **合计** | **26 passed, 0 failed** |

适配器 9 用例覆盖（含 S2 设计标记需覆盖的分支）：
1. `test_included_included_mutual_anchor` — INCLUDED-INCLUDED 双侧互锚
2. `test_included_outside_window_only_included_side` — INCLUDED-OUTSIDE_WINDOW 仅 INCLUDED 侧入主体
3. `test_included_no_csv_noted` — INCLUDED-NO_CSV 并在提示内注明无记录
4. `test_ow_ow_not_in_body_evidence_kept` — OW-OW 不进主体、证据保留
5. `test_no_csv_distinct_from_outside_window` — NO_CSV 与 OUTSIDE_WINDOW 区分
6. `test_joint_match_source_mismatch_does_not_match` — 仅 F-id 匹配而来源不匹配不判同条
7. `test_19_column_csv_no_m5s1_columns` — 19 列 CSV 无 M5-S1 可选列可运行
8. `test_output_isolation_and_inputs_untouched` — 输出隔离、输入不被改动
9. `test_markdown_special_chars_do_not_break_structure` — 特殊字符转义

---

## 5. 真实归档端到端验证

对真实 M4-S3 归档 `20261117-203108-778093`（19 列 CSV，5 源 NDJSON）只读运行适配器：

- **输出**：`m4_s5_s1_root_sIVxcE/M5_S2_S3/out/`、`out2/` 各一份 `recommendations_with_hints.md`（`out2` 仅归档目录行的反斜杠转义排版差异，语义等价）。
- **共 10 条 INCLUDED 推荐**，其中：
  - **海之交响**（szso `d53fc68a` ↔ szyyt `da601218`）— **INCLUDED-INCLUDED**，双侧各注入提示，互相引用第 3/4 条，带版本差异标注。
  - **布鲁克纳的浪漫**（szso `f517d741` ↔ szyyt `7919650a`）— **INCLUDED-INCLUDED**，双侧各注入提示，互相引用，带版本差异标注。
  - **拉赫林系列 3 场**（szso ↔ szyyt 同 slot）— **OUTSIDE_WINDOW-OUTSIDE_WINDOW**，正确进入「窗口外 / 无记录候选参考」区，observation 证据逐条保留，不进入推荐主体。
- 其余 6 条 INCLUDED 推荐无跨源候选，正常列出，无提示。
- 端到端 exit 0，归档目录/CSV/NDJSON 未产生任何写入副作用。

**结论：真实数据下，附带同场提示的叠层视图按设计生成，冻结渲染器输出与推荐状态保持不变。**

---

## 6. R1 修改记录及 R2 零改动核实

### R1（修改记录：两文件微调）

实施中对**两个文件**做了针对性微调（two-file fine-tuning）：
- `scripts/attach_same_event_hints_m4_s3_current.py`（适配器本体）
- `tests/test_attach_same_event_hints_m4_s3_current.py`（定向测试）

微调内容为展示/可读性层面（含 `out` → `out2` 的归档目录行反斜杠转义排版修订），**不影响任何候选/推荐/锚定逻辑，不触碰冻结对象**；微调后适配器及其定向测试保持 9 passed、0 failed（见 R2）。

### R2（零改动核实）

S4 优先对适配器代码复核，确认：
- **`_render_hint_block()` 已存在 `return lines`**——函数在收尾正确返回生成的提示行列表，无缺失/错位。
- **未修改任何文件**——本阶段仅新增上述两个文件，无对既有代码、测试、数据、冻结对象的改动。
- **定向测试 9 passed，0 failed**——`tests/test_attach_same_event_hints_m4_s3_current.py` 9 个用例全绿。

> 说明：适配器**不依赖**冻结渲染器 `render_m4_s3_current.py`、**不解析/不改写** `recommendations.md`、以归档为唯一数据源并按 `(event_id, source)` 联合锚定出——这些属于**适配器实现边界**（见 §2.1 运行方式与 §3 核心功能），**非 R2 处理记录**，故不列入本小节。

---

## 7. 冻结边界核查

S4 对 S2 设计（11-21 17:19）之后的文件变更逐项排查，**仅新增**：
- `scripts/attach_same_event_hints_m4_s3_current.py`（新）
- `chordin_event_crawler/tests/test_attach_same_event_hints_m4_s3_current.py`（新）
- `m4_s5_s1_root_sIVxcE/M5_S2_S3/out/`、`out2/recommendations_with_hints.md`（输出产物）

未修改的冻结对象：
- `scripts/render_m4_s3_current.py`（M4-S5-S2，FROZEN）— 原样。
- `scripts/hint_m4_s3_current.py`（M5-S2-S1 冻结）— 原样，适配器仅只读复用其纯函数。
- M4-S3 归档（manifest / CSV / inputs/*.ndjson）— 未改动。
- Event Schema、Frozen Core、去重/身份、推荐排序/状态/数量 — 未改动。
- 推荐 CSV 契约（19 列基准）— 未改动，未要求 M5-S1 可选列。

**结论：M5-S2-S3 遵守「不修改任何冻结对象」的边界，仅新增独立只读适配器及其测试。**

---

## 8. 阶段最终结论

**PASS / CLOSED**

- M5-S2-S3 只读展示适配器已实现、测试通过（9 + 17 = 26 passed, 0 failed）、真实归档端到端验证通过。
- 展示链闭环：系统能发现跨源同场候选（S0）→ 生成只读提示（S1）→ 设计接入方案（S2）→ 紧邻对应演出展示（S3）。
- 不修改任何代码/测试/数据/冻结对象之外的内容，无额外副作用。

---

## M5-S2 整体封板说明

M5-S2 全阶段完成，只读链路闭环：

- **S0（跨源身份验证）**：`M5_S2_S0_CROSS_SOURCE_IDENTITY_VALIDATION.md` — 验证系统能发现跨源候选人（海之交响/布鲁克纳 PROBABLE、Khatia BRIDGE）。
- **S1（只读同场提示生成）**：`hint_m4_s3_current.py` + 测试，生成 `same_event_hints.md`（真实 5 源 5 候选）。
- **S2（展示集成设计）**：`M5_S2_S2_DISPLAY_INTEGRATION_DESIGN.md`，方案 B 定稿。
- **S3（只读展示适配器）**：`attach_same_event_hints_m4_s3_current.py` + 测试，本封板（PASS/CLOSED）。

**边界与语义承诺（全程不变）**：
- **不实施自动合并**，不修改任何 `event_id` 或推荐逻辑。
- 候选提示**不解释为确证**（merged=false、confirmed=false）。
- 推荐清单的权威输出始终是冻结渲染器的 `recommendations.md`，本阶段输出为只读叠层补充。

**未来工作（不阻塞本阶段、不纳入 M5-S2）**：
- UI / 形式化展示层消费适配器输出。
- 跨语言（如 Khatia Bridge）候选纳入当前推荐主链的机制演进。
- 负例扩充与零误报承诺。

以上均属后续可选项；M5-S2 **正式关闭**。
