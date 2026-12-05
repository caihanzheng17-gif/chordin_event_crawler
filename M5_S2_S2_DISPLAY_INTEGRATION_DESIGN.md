# M5-S2-S2 — 同场提示接入推荐展示链（最小可行设计）

- 阶段：**M5-S2-S2 只读设计**（不实施、不冻结、不扩大范围）
- 日期：2026-11-21
- 依据：
  - `scripts/hint_m4_s3_current.py`（M5-S2-S1，只读候选提示生成器，已审查）
  - `M5_S2_S1_S1_SAME_EVENT_HINT_IMPLEMENTATION.md`、`M5-S2-S1-S2` 真实归档验收（PASS，5 提示）
  - `scripts/render_m4_s3_current.py`（M4-S5-S2，只读展示渲染器，**FROZEN**）
  - M5-S1（推荐 CSV 19→22 列扩展）

---

## 1. 当前两条链路

```
                ┌─ 冻结渲染器 render_m4_s3_current.py ──► M4_S5_S2_rendered/<id>/recommendations.md
 M4-S3 归档      │      （只读：manifest + CSV + inputs/*.ndjson）        （用户看的推荐清单）
（唯一数据源）    │
（manifest/CSV/ ├─ 只读提示 hint_m4_s3_current.py ────────► same_event_hints.md
 inputs/*.ndjson）    （只读：同一归档）                          （候选提示，独立文档）
```

- **共同点**：两个脚本都以“归档目录”为唯一只读数据源，都输出到归档之外的 Markdown；都只读、无副作用。
- **断点**：两份文档互相独立。`recommendations.md` 逐条列出推荐（含 OUTSIDE_WINDOW 行，`event_id` 均在 CSV 中）；`same_event_hints.md` 单独列出跨来源候选（以 `(event_id, source)` 联合关联）——用户无法在“某条演出”处直接看到“它可能与另一场为同一场”。

> 关键事实：真实归档 `20261117-203108-778093` 的 CSV 为 **19 列**（不含 M5-S1 新增 3 列）。M5-S1 的 22 列只存在于更新管线/后续交付。因此接入不能依赖 M5-S1 可选列。
> 关键事实：冻结渲染器 `read_csv` 只校验 19 个必需列**存在**（非精确相等），故 22 列 CSV 也能读；同样，`REQUIRED_COLUMNS` 不受 M5-S1 影响。

---

## 2. 三种方案比较

| 维度 | 方案 A：`same_event_hints.md` 独立辅助材料 | 方案 B：新增独立只读展示适配器 | 方案 C：扩展现有展示渲染器 |
|---|---|---|---|
| 实现成本 | 零（已实现并验收） | 低（1 个只读脚本 + 少量测试） | 中（改 `render_m4_s3_current.py` + 改其测试） |
| 冻结影响 | 无 | **无**（仅新增，不改冻结对象） | **破坏 M4-S5-S2 冻结边界** |
| 用户可读性 | 弱：跨文档按 F-id 人工对照，无法在同条演出旁看到提示 | 强：同场提示**紧邻对应演出**展示 | 强（同 B），但代价是改冻结 |
| 维护成本 | 最低 | 低（复用提示生成器的纯函数，不重实现） | 中（每次渲染器演进都要再改） |
| 未来扩展 | 提示独立，需另接 | 可被后续 UI 消费；保持与冻结渲染器解耦 | 与渲染器强耦合 |

**选择**：**方案 B**。

理由：
1. 提供“紧邻对应演出”的展示（对用户最有用），满足问题 1 的语义。
2. **完全不触碰冻结边界**（M4-S5-S2 渲染器、提示生成器、CSV 契约、Event Schema、去重/身份、推荐排序/状态均不改），符合任务“能否不修改 M4-S5-S2 完成接入 → 能”。
3. 是最小可行：只新增一个**薄的只读组合脚本**，**复用**（import）提示生成器已有的纯函数（`_folded_candidates` / `render_hints` 由 `hint_m4_s3_current` 导出），**不重实现**候选生成与渲染语义；不新增数据层/配置/抽象框架。
4. 方案 A 是零成本现状/兜底（保留独立文档），但缺“相邻展示”；方案 C 因破坏冻结被否决。

---

## 3. 推荐方案及理由（方案 B 细化）

**新增脚本（示意名）**：`scripts/attach_same_event_hints_m4_s3_current.py`（最终文件名可后续定稿；本阶段只给设计）。

**只读输入**（与提示生成器一致，唯一数据源 = 归档）：
- `m4_s3_manifest.json`
- `m4_s3_recommendations.csv`（列以 19 列契约为准，兼容 22 列）
- `inputs/*.ndjson`

**运行方式**（复用现有接缝，不改任何冻结文件）：
- 复用 `hint_m4_s3_current.index_runs_with_bridge(*ndjson)`（来自 bridge_candidate）得到 `bridged`。
- 复用 `hint_m4_s3_current._folded_candidates(bridged)` 得到按 `(fid,source)` 端点折叠的候选。
- 复用 `hint_m4_s3_current.render_hints(...)` 的语义，但改为**按推荐条目锚定**的“相邻提示”渲染（见 §4 展示示例）。

**输出**：`recommendations_with_hints.md`，写在与归档隔离的独立目录（复用渲染器同款输出路径隔离逻辑，但**不借用/包含**渲染器实现，仅仿照其“输出不得落入归档”的约束）。

**关联方式**：候选端点以 `(event_id, source)` **共同确定**。映射到 CSV 行时，必须同时匹配 `event_id`（F-id）与 `source`；仅匹配 F-id 而来源不匹配，不得视为同一条 CSV 行（沿用 R2 / M5-S2-S1-S1 R3 来源匹配语义）。**不依赖 M5-S1 新增 3 列**。
- 真实归档 19 列无 `source_url`/`ticket_price`/`venue_hall`，故适配器不得要求这些列存在。
- 若某候选端点有可用 `latest_obs_id` 观测，可从输入 NDJSON 读该观察的事件字段作为另一侧展示素材；若不可用则显示“未提供”，不伪造。

---

## 4. 展示语义与示例

### 4.1 语义区分（“可能是同场”≠“已确认同场”）

- 提示统一用“**可能是同场**”，并始终带 `merged=false`、`confirmed=false` 标签。
- 绝不出现“已合并 / 重复演出 / 已确认同场”等确认措辞。
- “另一侧”的词是“来源 X 的记录”而非“重复记录”，避免用户误读为已被去重。

### 4.2 锚定呈现与端点状态

先明确候选**每个端点**的三种互相独立、**不得互相推断**之状态。端点判定以候选端点的 `(event_id, source)` **联合匹配** CSV 行为依据，**不得仅凭 F-id 是否存在来判定端点状态**：

- **INCLUDED**：候选端点对应的 `(event_id, source)` 在 CSV 中**有匹配行**，且该行 `recommendation_status == INCLUDED`，即**真正被推荐/展示在推荐清单主体**的条目。**展示锚点只依据 INCLUDED。**
- **OUTSIDE_WINDOW**：候选端点对应的 `(event_id, source)` 在 CSV 中**有匹配行**，但该行 `recommendation_status == OUTSIDE_WINDOW`（不在推荐窗口/未列入推荐）。它**不是**“无记录”，只是状态非 INCLUDED。
- **NO_CSV**：候选端点对应的 `(event_id, source)` 在 CSV 中**没有匹配行**（此端点在当前归档中**没有推荐记录**）。它**不是** OUTSIDE_WINDOW——是否存在 CSV 行无法由 `recommendation_status` 推断，反之亦然。

三个状态彼此独立：`CSV 行存在`（区分 OUTSIDE_WINDOW 与 NO_CSV）是一回事，`是否 INCLUDED`（区分推荐主体内/外）是另一回事；前者是关联数据来源，后者是展示锚点。

**锚定规则**：**只在输出“INCLUDED”的端点旁展示提示**；没有 INCLUDED 端点的一侧不进入推荐主体。候选端点若无 CSV 行（NO_CSV），可明确注明“该端点没有当前归档的推荐记录”，但**不得**因此推断其为 OUTSIDE_WINDOW，也不得**将 OUTSIDE_WINDOW 推断为无记录**。

| 端点状态组合 | INCLUDED 锚点 | 呈现 |
|---|---|---|
| 两侧均为 INCLUDED | 两侧 | 在**两侧各自 INCLUDED 条目**旁各显示一句，互相指向并标注对方（另一侧状态 INCLUDED） |
| 一侧 INCLUDED、另一侧 OUTSIDE_WINDOW | 仅 INCLUDED 侧 | 只在 INCLUDED 条目旁提示“可能与【另一侧名称】（来源·日期·时间·推荐状态 OUTSIDE_WINDOW）为同一场”；另一侧**不**被呈现为推荐列表中的另一条推荐，仅作提示主体引用 |
| 一侧 INCLUDED、另一侧 NO_CSV | 仅 INCLUDED 侧 | 只在 INCLUDED 条目旁提示“可能与【另一侧名称】（来源·日期·时间）为同一场；**该端点没有当前归档的推荐记录**”（不得表述为 OUTSIDE_WINDOW） |
| 两侧均无 INCLUDED（OUTSIDE_WINDOW-OUTSIDE_WINDOW / OUTSIDE_WINDOW-NO_CSV / NO_CSV-NO_CSV） | 无 | **不进入 INCLUDED 推荐主体**（不为 OUTSIDE_WINDOW/无记录侧夹带推荐行，也不新建条目）；原候选及其 observation 证据保留在独立提示文档（现状），或归档末尾“窗口外/无记录候选参考”注明 |

- 无论哪种情形：**不把 OUTSIDE_WINDOW 或 NO_CSV 候选重新加入推荐列表**（维持 INCLUDED 推荐行数与原始状态不变）；不删除任何候选与 observation 证据，不改变原始推荐状态。

### 4.3 展示示例

**示例 1 — INCLUDED-INCLUDED（海之交响，真实数据）**

两侧候选端点各自对应的 `(event_id, source)` 均在 CSV 中匹配到 `recommendation_status == INCLUDED` 的行，因此两侧均出现在推荐清单主体，可以互相锚定：

```
### 12. 深圳交响乐团2026-2027乐季——海之交响（INCLUDED）
- 演出日期：2026-11-27 · 演出时间：20:00 · 城市：深圳 · 场馆：深圳音乐厅
- …
- 🔗 可能是同场：szso 的「海之交响」（2026-11-27 20:00 深圳音乐厅）
  - 状态：候选（非确认）· merged=false · confirmed=false
  - 另一侧演出同时在本推荐列表中（见第 X 条，状态 INCLUDED）
  - 观测证据：{szyyt obs `e52edf…:4` ↔ szso obs `d8e546…:10`}
  - ⚠️ 不同观测版本的候选判定存在差异：S3 观测判为候选，S6 观测因 program 冲突为 UNIQUE。该差异不删除候选、不表示确证不同。
```

（反向同理，在 szso 海之交响条目旁再显示指向 szyyt 的一行。）

**示例 2 — INCLUDED-OUTSIDE_WINDOW（合成示意，机制有效）**

只有 INCLUDED 侧（szyyt）在推荐清单主体；OUTSIDE_WINDOW 侧（szso）**不是推荐清单中的另一条推荐**，仅被提示主体引用其名称/来源/时间，且不以推荐形式展示、不被自动并入：

```
### 7. 新年音乐会（szyyt，INCLUDED）
- …
- 🔗 可能是同场：szso 的「深圳交响乐团新年音乐会」（2026-12-20 20:00 深圳音乐厅；推荐状态 OUTSIDE_WINDOW）
  - 状态：候选（非确认）· merged=false · confirmed=false
  - 该另一侧演出不在当前推荐列表中（非 INCLUDED），此处仅作人工核验提示主体，**不会**被当作另一条推荐展示，也**不会**被自动合并进本推荐。
```

（示例 2 为设计期合成；本阶段不向真实归档注入，仅列明展示形态。）

### 4.4 S3/S6 版本差异向用户的解释

沿用提示生成器现有措辞，作为提示块内的一行说明：某 F-id 对存在观测版本未被判为候选（如 program 冲突 → UNIQUE），这不删除候选、也不表示确证不同。用户看到的是“该同场候选仍需人工核验”，而非“已确认/已排除”。

---

## 5. 数据关联

- **主键**：候选端点映射到 CSV 行时**同时核对 `event_id`（F-id）与 `source`**（与 M5-S2-S1-S1 R3 的来源匹配语义一致）——端点由 F-id 与 source 共同确定；仅匹配 F-id 而不匹配 source 不得判为同一条 CSV 行。无对应行时归为 `NO_CSV`，与 OUTSIDE_WINDOW 明确区分。
- **候选证据**：保留来源组合 + 原始 observation（`run:seq` + 来源）逐条呈现（复用 `_folded_candidates` 的 candidates）。
- **版本差异**：只对当前来源组合观测组计算（不跨来源混算），沿用 R1 语义。
- **M5-S1 新字段**：**不使用**。展示另一侧所需名称/日期/时间/场馆/来源均来自 CSV 基础列或输入 NDJSON 观测的 event 字段；2 个真实归档为 19 列，故不引入对 `source_url`/`ticket_price`/`venue_hall` 的依赖。

---

## 6. 冻结边界与风险

**拟不动任何冻结对象**：
- 不改 `hint_m4_s3_current.py`、`test_m5_s2_s1_s1_hint.py`。
- 不改 `render_m4_s3_current.py`（M4-S5-S2）及其中渲染语义/隔离逻辑。
- 不改 M4-S3 归档、推荐 CSV、Event Schema、Frozen Core、去重/身份、推荐排序/状态/数量。
- 不自动合并候选、不改 `event_id`。

**风险与缓解**：
- R1：适配器若为了“相邻插入”而解析渲染器生成的 `recommendations.md` 文本，会因模板解析脆弱。→ **缓解**：适配器以归档为唯一数据源，自行按 CSV 顺序输出锚定行（每行至少保留 `event_id` 与 `source` 两个**联合锚定字段**，以及必要的名称、推荐状态等少量展示字段），并复用提示生成器纯函数；**不解析、不改写** `recommendations.md`。权威完整清单始终是冻结渲染器的输出，适配器输出为其“带同场提示的叠层视图/补充”。
- R2：重复实现渲染逻辑导致漂移。→ **缓解**：适配器只做“锚定 + 注入”，不复制渲染器的票价/节目/票务字段逻辑。
- R3：把窗口外候选误当推荐。→ 明确不写入推荐清单主体，仅在提示语境出现。
- R4：M5-S1 列缺失。→ 不依赖可选列（已核实 19 列归档）。

---

## 7. 最终结论

**READY_WITH_CONCERNS**

- **READY**：方案 B 可在**不修改任何冻结对象**的前提下，通过一个新增的薄只读适配器把同场候选“紧邻对应演出”接入展示链；关联使用 `(event_id, source)` 联合匹配，不新增数据层或抽象；候选语义（`merged=false`/`confirmed=false`、不合并、不重列 OUTSIDE_WINDOW、版本差异说明）全程保留。
- **CONCERNS（非阻断，须在实施阶段裁定）**：
  1. 适配器输出定位为“带同场提示的叠层视图/补充”，不替代冻结渲染器的权威 `recommendations.md`——两者并存，避免重复渲染漂移（见 §6 R1/R2）。
  2. 真实数据现况为：5 条候选的两侧 F-id 在 CSV 均有行，但按 `recommendation_status` 分类仅 **2 条为 INCLUDED-INCLUDED**（海之交响、布鲁克纳，可入推荐主体互相锚定）；**3 条为 OUTSIDE_WINDOW-OUTSIDE_WINDOW**（拉赫林三场次，按修正后语义**不进入 INCLUDED 推荐主体**，候选与 observation 证据保留于独立提示文档）。**暂无真实 INCLUDED-OUTSIDE_WINDOW / 单侧 INCLUDED** 样例，示例 2 属合成演示，实施时以测试覆盖该分支而非依赖真实数据。
  3. 适配器是否 import 提示生成器模块（复用纯函数）需在实施端面上确认命名/引入方式不触碰冻结 import 链。

本阶段仅交付设计：未实施、未冻结、未扩大范围、未改任何代码/测试/数据/冻结记录。
