# M4-S4-S2-S0 — 当前推荐交付物只读消费调查

**任务性质：** 只读调查，不实施、不修改文件
**调查日期：** 2026-11-17
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**依据：** 仅使用实际检查到的文件证据；未修改任何代码/测试/配置/数据；未新增测试；未做真实网络采集/发布；未做哈希/字节/行数核验。

---

## 一、实际文件证据及路径

| 证据 | 路径 | 状态 |
|---|---|---|
| 发布脚本 | `scripts/publish_m4_s3_current.py` | 存在（冻结级交付，R2 通过验收） |
| 推荐脚本 | `scripts/run_m4_s3_recommendations.py` | 存在（`run()` 被发布层复用） |
| 筛选实现 | `chordin_event_crawler/pipeline/recommendation_filter.py` | 存在（冻结） |
| **真实当前指针** | `M4_S3_CURRENT/current_run.json` | **不存在**（截至调查时点，尚未以真实 repo 根执行过发布） |
| **真实发布归档** | `M4_S3_RUNS/` | **不存在**（同上；测试均在 tmp 根隔离运行，未在仓库产生） |
| 真实 `run()` 输出（manifest） | `.m4_s3_s4_joint_validation_20261117/recommendations/m4_s3_manifest.json` | **存在**（M4-S3-S4 真实运行产出；与发布归档内 manifest 同格式） |
| 真实 `run()` 输出（CSV） | `.m4_s3_s4_joint_validation_20261117/recommendations/m4_s3_recommendations.csv` | **存在**（同上，32 行真实推荐） |
| 真实底层 event_json | `.m4_s3_s4_joint_validation_20261117/joint_validation.sqlite` | 存在（含 CSV 未投影的扩展字段） |

**关键结论：** 当前仓库中**没有真实发布产物**（无 `M4_S3_CURRENT/`、无 `M4_S3_RUNS/`），因为发布器（M4-S4-S1）只在执行发布时写入这些目录，而仓库侧尚未执行过一次以 repo 根为输出目标的发布。因此：

- `current_run.json` 的**字段结构**依据发布代码（`publish_m4_s3_current.py` L153-163）确定——已验收、确定无疑。
- manifest 与 CSV 的**真实内容/格式**依据 M4-S3-S4 的真实 `run()` 产物确定——同一函数、同一格式。
- 真正的“发布归档目录”尚未产生 → 本调查以代码规范 + 真实 `run()` 产物为证据，不臆测不存在之物。

---

## 二、指针、manifest、CSV 的真实结构

### 2.1 `current_run.json`（发布器写入，结构据代码 L153-163）

```json
{
  "delivery_id": "<YYYYMMDD-HHMMSS-ffffff 或 --delivery-id>",
  "generated_at": "<ISO 本地时间>",
  "local_today": "2026-11-17",
  "window_days": 30,
  "csv_path": "M4_S3_RUNS/<delivery_id>/m4_s3_recommendations.csv",
  "manifest_path": "M4_S3_RUNS/<delivery_id>/m4_s3_manifest.json",
  "inputs_dir": "M4_S3_RUNS/<delivery_id>/inputs"
}
```

- 相对路径由 `rel()` = `Path(*parts).as_posix()` 构造，**始终以 `M4_S3_RUNS/<delivery_id>/` 为前缀**；`delivery_id` 来自 `run_id`（发布器生成，非输入字符串拼接），故**发布器自身产出的路径天然被锁定在归档目录内**。
- `local_today` 取自本次返回的 manifest；`window_days` 取自冻结常量 `recommendation_filter.WINDOW_DAYS`。
- 消费方解析方式（预期）：以工程根为基准 `root / pointer["csv_path"]` 等拼出实际路径。

### 2.2 manifest（`run()` 真实产物，S4 实证）

```json
{
  "inputs": [ {"path": "<原始 NDJSON 绝对路径>", "source": "...", "evidence_level": "REAL_RUNTIME"}, ... ],
  "run_id_conflicts": {}, "cross_source_fid_groups": 0,
  "local_today": "2026-11-17",
  "rebuild": "PASS",
  "counts": {"runs_rebuilt":5, "observations":410, "events_projected":382, "recommendable_rows":32},
  "status_counts": {"OUTSIDE_WINDOW":22, "INCLUDED":10},
  "on_sale_subset_count": 2,
  "warnings": []
}
```

- **状态自检字段：** `rebuild`（PASS / STOPPED_RUN_ID_CONFLICT）、`status_counts`、`on_sale_subset_count`、`counts.recommendable_rows`。
- **manifest ↔ CSV 对应（可交叉验证）：** S4 实证 `recommendable_rows=32` 且 `status_counts` 求和 22+10=32，等于 CSV 行数 32；`on_sale_subset_count=2` 对应 CSV 中 `ticket_saleable=True` 的 2 行。消费端可用此三角关系校验“manifest 与本 CSV 是否同一次一致交付”。
- `manifest.inputs` 记录的是**原始输入路径**（绝对路径），**非**归档 `inputs/` 副本路径（二者语义不同，已在 M4-S4-S1 设计明确说明）。

### 2.3 CSV（`run()` 真实产物，S4 实证）

- **列数 19**（非设计文档早期所述 20）：`source, evidence_level, event_id, event_date, event_time, city, venue, event_name, music_scope, data_status, ticket_status, program, performers, is_recommendable, latest_obs_id, recommendation_status, review_reason, ticket_label, ticket_saleable`。
- **UTF-8（含 BOM `utf-8-sig`）**；样本为真实中文（如 `深圳 | 深圳音乐厅 | 海之交响 | CLASSICAL | VERIFIED`）。
- **`recommendation_status` 语义已由冻结 `recommendation_filter` 判定**：INCLUDED / OUTSIDE_WINDOW / NEEDS_REVIEW / CROSSOVER_REVIEW；`ticket_label` 中文标签、`ticket_saleable` 仅 ON_SALE 为真。

### 2.4 输入 NDJSON 副本组织

发布器 step 7 将输入 NDJSON 复制到 `M4_S3_RUNS/<delivery_id>/inputs/`，按原始 basename 命名、同名冲突加 `source_` 前缀（与 `run()` 内部去重规则一致）。**当前无真实副本可抽查**（仓库无发布归档）。

---

## 三、消费安全边界

| 场景 | 现状 | 评估 |
|---|---|---|
| 指针缺失 / JSON 无效 / 指向路径缺失 | **仓库中不存在任何消费方代码**——当前没有任何函数读取 `current_run.json`（测试仅验证发布层自身在 tmp 根的指针，不构成消费层）。 | 是**开放设计空白**（M4-S4-S2 待设计），不是已有能力。目前“消费”仅存在于任务/报告层面的阅读约定。 |
| manifest 非 PASS 的识别与拒绝 | manifest 携带 `rebuild` 字段，消费逻辑**可以**据此识别 `rebuild!="PASS"` 并拒绝；但无现有实现。 | 能力字段已具备，实现待 M4-S4-S2。 |
| 路径必须位于 `M4_S3_RUNS` 内 | 发布器**写入侧**保证路径以 `M4_S3_RUNS/<id>/` 为前缀（构造而来）；但**消费侧无任何 path-confinement 校验**（无消费码）。 | **真实风险点（待 M4-S4-S2 设计）**：消费方若盲目 `root / pointer["csv_path"]`，遇到损坏/恶意指针时可能读取归档目录之外路径（如 `../../`）。虽发布器不会产出此类路径，但消费侧应校验 `(root / p).resolve().is_relative_to(root/M4_S3_RUNS)`。 |
| 路径穿越 / 错误引用其他归档 | 风险受 `delivery_id` 唯一性与 R2 归档防覆盖守卫约束，发布器侧低；消费侧无校验。 | 同上，消费侧校验待设计。 |

**总结：** 消费安全**目前无实现**；`rebuild` 自检能力已在 manifest 就绪；path-confinement 是 M4-S4-S2 必须纳入的设计点（不纳入即存在越界读取风险）。

---

## 四、CSV 对产品列表的字段覆盖

### 4.1 可直接用于展示（CSV 已含）

- 城市 `city`、演出日期 `event_date`（ISO）、时间 `event_time`
- 场馆 `venue`、演出名 `event_name`
- 演出者 `performers`、节目 `program`（含曲目全文）
- 票务 `ticket_status` + 中文 `ticket_label` + `ticket_saleable`
- 来源 `source`、音乐类型 `music_scope`、数据状态 `data_status`
- 推荐判定 `recommendation_status` + `review_reason`

→ **足以构建“近期演出列表”**：S4 真实 CSV 已验证字段值（如 10 条 INCLUDED 各带 日期/时间/城市/场馆/名称/票务）。

### 4.2 当前缺失（CSV 未投影，但底层 event_json 有）

实证：CSV 无 `ticket_price, venue_hall, conductor, soloists, source_url, event_status` 六列，但**这六列全部存在于底层 SQLite `events.event_json`**。→ 这是**投影缺口**（推荐 CSV 未把这六字段展平），**非数据缺失**。

- 影响展示：`ticket_price`（票价）、`venue_hall`（厅）、`conductor`/`soloists`（指挥/独奏）对“完整演出卡”有价值。
- 获取途径：①从底层 `events.event_json` 读（需指向 SQLite，超出“只读 CSV/manifest”）；②未来扩展 CSV 列（属 M4-S4-S2 的可选决定，本阶段不改）。

### 4.3 数据质量限制（S4 真实样本）

- `ticket_status`：30 UNKNOWN / 2 ON_SALE —— **绝大多数票务未知**，`ticket_saleable` 仅 2 条为真。
- `data_status`：S4 样本全为 VERIFIED（但设计允许 NEEDS_CHECK 也进入，展示需决定是否标注）。
- 存在同真实演出跨源两行（如 SZSO 与 SZYYT 的“海之交响”）——CSV 不合并（源作用域 F-id），消费端不可擅自去重/合并。

### 4.4 消费端是否需重算推荐资格

**不需要。** CSV 每行已是 `is_recommendable=1` 且 `recommendation_status` 已按窗口/票务/跨界规则判定（冻结 `recommendation_filter`）。消费端职责是**尊重 `recommendation_status`**（如默认主列表只取 INCLUDED、把 OUTSIDE_WINDOW/NEEDS_REVIEW/CROSSOVER_REVIEW 单列或过滤），**不是重算窗口或资格**。

---

## 五、最小消费入口建议（为 M4-S4-S2 设计提供依据，本阶段不实施）

当前**无任何消费入口**。最小化的必要消费单元应是：

1. **入口形式**：一个**只读纯函数/CLI**，输入 = 工程根（默认 repo 根），输出 = 结构化结果。**不建 Web/API/UI/数据库**。
2. **输入输出**：输入仅“工程根”（可选覆盖，供测试定位 tmp 根，沿用 M4-S4-S1 的 `root` 接缝）；输出 = 一个“消费结果”对象，含：
   - 指针（`current_run.json` 解析）
   - 归档 manifest、CSV 行（结构化 dict 列表）
   - 明确的结果状态（成功 / 指针缺失 / JSON 无效 / manifest 非 PASS / 路径缺失 / 路径越界）
3. **是否需新增文件**：需要——一个最小 `scripts/read_m4_s3_current.py`（或等价只读函数）。**必须**把 section 三的安全校验（path-confinement、rebuild==PASS）内置，否则消费不安全。
4. **是否能只读消费现有 CSV 与 manifest**：能。CSV 19 列 + manifest 已足够；无需重建 SQLite、无需重跑 `run()`、无需重算资格。
5. **失败向调用方返回明确结果**：以结构化状态 + 非零退出码表达（模仿发布层 `PublishError` 的分支语义），缺哪一类返回哪一类，**不抛未捕获异常掩盖根因**。

**是否“必须”有一个消费入口：是（必要性成立）。** 理由：M4-S4-S1 的交付物是“稳定指针 + 归档 CSV/manifest”，而消费方若没有标准读取路径，就失去“稳定、可重复读取”的意义；且不内置 path-confinement 则存在越界读取风险，需要在消费层（而非盲信指针）收敛。此入口是 M4-S4-S2 的核心交付。

---

## 六、已知限制与不能声称的能力

**不能声称的能力（如实）：**
- **不能声称“已有消费入口”** —— 仓库当前无任何读取 `current_run.json` / 推荐 CSV 的消费函数；所有“消费”仅存在于发布层测试对自身产物的校验，不是产品消费层。
- **不能声称“已有真实发布产物可抽查”** —— 仓库无 `M4_S3_CURRENT/`、无 `M4_S3_RUNS/`；`current_run.json` 结构据代码、manifest/CSV 据 M4-S3-S4 真实 `run()` 产物，二者非同一目录的真实配对归档。
- **不能声称“CSV 已含票价等扩展字段”** —— `ticket_price/venue_hall/conductor/soloists/source_url/event_status` 不在 CSV 列，仅在底层 event_json。
- **不能声称“消费端已做安全性校验”** —— 无消费码，path-confinement / rebuild 自检均未实现。
- **不能声称“可并发消费/发布”** —— 发布侧已明确单发布者串行约束；消费侧同受“指针为单文件、指向单一归档”约束。
- `ticket_status` 多数为 UNKNOWN（真实样本 30/32），展示票务价值有限——如实，非缺陷。

**已知限制：**
- 真实配对归档（pointer + 其 manifest/CSV）尚未产生，S4-S2 若需端到端验证“读真实指针→读真实归档”，需要一个真实发布（由负责人另行授权执行，本调查未做）。

---

## 七、结论

**结论：READY_FOR_DESIGN。**

- 交付格式（指针结构、manifest 结构、CSV 19 列、inputs 组织）**已有充分证据**（发布代码 + 真实 S4 `run()` 产物），足以支撑 M4-S4-S2 消费入口设计。
- 消费入口**尚不存在，是 M4-S4-S2 的核心设计/实施对象**；其必要性与最小形态（只读函数 + 内置安全校验 + 明确错误语义）已在本调查明确。
- 消费安全风险点（path-confinement、rebuild 自检）清晰，M4-S4-S2 必须纳入。
- 唯一“证据待补”项：真实配对发布归档尚未存在，但**不构成 NOW-READY 的阻断**——格式已定，设计中允许“以真实发布产物为验收用例”。
- 若事后需要端到端消费验收，需先有一个真实发布归档（负责人另行授权），届时状态可升级验证；当前按 READY_FOR_DESIGN 进入 M4-S4-S2 设计。

**边界重申：** 本调查未修改任何文件、未新增测试、未真实采集/发布、未动 M4-S4-S1 冻结对象与 Event V1.1/Frozen Core/M4-S2/M4-S3，未做哈希/字节/行数核验。已完成并停止，等待独立验收。
