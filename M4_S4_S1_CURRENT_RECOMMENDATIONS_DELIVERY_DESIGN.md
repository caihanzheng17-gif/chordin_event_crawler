# M4-S4-S1-R1 — 当前推荐交付设计修订（READY_FOR_REVIEW）

**任务性质：** DESIGN_ONLY（设计文档修订，不实施）
**修订日期：** 2026-11-17
**前置阶段：** M4-S4-S0（只读调查：工程无用户侧消费入口；推荐链路为 CLI/文件交付）→ M4-S4-S1（原设计：稳定“当前推荐”交付）。
**本次修订核心：** 将原“把 CSV、manifest、current_run.json 分别复制进 `M4_S3_CURRENT/`”的多文件方案，改为**“不可变运行归档 + 单文件原子更新指针”**——`M4_S3_CURRENT/` 只保存 `current_run.json` 一个文件，CSV/manifest/输入 NDJSON 副本一律留在按次归档目录，杜绝新旧文件混合。

---

## 一、设计结论摘要

- **现有 `run_m4_s3_recommendations.run()` 足够承担“计算 + 写出 CSV + manifest”全部逻辑，直接复用、零修改。**
- 真正缺失的只是：**“当前推荐”的稳定命名、按次历史归档，以及让消费方确认“这一份 CSV+manifest 属于同一次完整运行”的原子指针**。
- 修法：新增**唯一一个薄发布 CLI** `scripts/publish_m4_s3_current.py`，它只做“调用现有 `run()` + 把输入 NDJSON 复制进归档 + 通过临时文件原子替换 `M4_S3_CURRENT/current_run.json`”，**不复制任何 rebuild/筛选逻辑**。
- **原子性来源：** CSV 与 manifest 只写入一次、写进不可变的 `M4_S3_RUNS/<delivery_id>/`（`run()` 一次性生成，天然同次同源）；`M4_S3_CURRENT/` 只有 `current_run.json` 一个文件，更新它=一次性 `rename` 覆盖，因此“当前指针”本身是原子的、不会出现新旧文件混合。
- 本阶段不实施，仅交付设计文档。

---

## 二、最小数据流

```
[N 份 REAL_RUNTIME NDJSON]
        │  --input source=evidence_level=path   (复用现有 CLI 参数)
        ▼
scripts/publish_m4_s3_current.py   (仅新增：薄发布层，无业务逻辑)
        │  ① 生成唯一 delivery_id
        │  ② 调 run_m4_s3_recommendations.run(inputs, M4_S3_RUNS/<delivery_id>, today)
        │       └─ 内部复用（零修改）：M4-S2 inspect_inputs 闸门
        │                            + sqlite_store.rebuild（共享实现，临时库用后即删）
        │                            + recommendation_filter（冻结）
        │       └─ run() 在归档目录一次落地两份文件（同次同源）：
        │          M4_S3_RUNS/<delivery_id>/m4_s3_recommendations.csv
        │          M4_S3_RUNS/<delivery_id>/m4_s3_manifest.json
        │  ③ 若 manifest["rebuild"]=="PASS" 且 CSV 存在：
        │       把本次 NDJSON 复制进 M4_S3_RUNS/<delivery_id>/inputs/
        │       写临时指针文件 → 单文件原子替换 M4_S3_CURRENT/current_run.json
        ▼
M4_S3_CURRENT/current_run.json   (唯一指针：指向本次 delivery_id 及其归档相对路径)
        │
        ▼
[消费方：只读读取 M4_S3_CURRENT/current_run.json → 按相对路径定位归档
         CSV + manifest → 校验 rebuild=="PASS" → 读取推荐结果]
```

关键点：消费方只读 `M4_S3_CURRENT/current_run.json`，**不再直接读 `M4_S3_CURRENT/` 里的 CSV/manifest（它们不存在于此）**；真实数据始终在不可变归档中，指针仅负责“当前指哪一次”。

---

## 三、复用的现有入口及实际参数

**主入口（不变，直接调用）：** `run_m4_s3_recommendations.run(inputs, output_dir, today=None)`

实测签名与行为（据 `scripts/run_m4_s3_recommendations.py`）：
- `inputs: list[(path, source, evidence_level)]` —— path 为 NDJSON 绝对路径；`source` 与 `evidence_level`（如 `REAL_RUNTIME`）随输入声明。CLI 等价写法 `--input <source>=<evidence_level>=<path>`（可重复）。
- `output_dir` —— 本次交付目录；`run()` 会 `mkdir(parents=True, exist_ok=True)`。本设计中该目录 = `M4_S3_RUNS/<delivery_id>/`。
- `today` —— 推荐窗口基准日（事件城市本地日期）；传递方式见 §八。
- 写文件：`<output_dir>/m4_s3_recommendations.csv`（20 列，UTF-8 BOM）+ `<output_dir>/m4_s3_manifest.json`。**在同一个新创建的 `delivery_id` 目录内一次性写入**，二者同次同源。
- 返回：manifest dict。
- 失败分支：`inspect_inputs` 检测到 run_id 冲突时，只写 manifest（`rebuild="STOPPED_RUN_ID_CONFLICT"`），**不写 CSV**，随即返回。→ 发布层据此可安全判定“无完整交付”，不更新指针。

**复用链（全部为现有冻结/已验证实现，零改动）：**
- `run_m4_s2_read_path.inspect_inputs` → run_id 唯一性闸门 + 跨来源 F-id 证据表。
- `pipeline.sqlite_store.rebuild` → 共享三表 SQLite 重建（临时库，用后即删）。
- `pipeline.recommendation_filter.filter_recommendations` → 冻结推荐判定（窗口/票务/跨界双证据）。

> 复用方式：`run()` 是一个**可 import 的函数**（M4-S3-S4 已实测 `import run_m4_s3_recommendations` 并传 `today=date(2026,11,17)`）。发布层 import 调用即可，不复制其内部逻辑。

---

## 四、目标目录结构（本修订核心）

```
<project_root>/
  M4_S3_RUNS/                          ← 不可变按次归档（每次运行一个目录）
    <delivery_id>/
      m4_s3_recommendations.csv        ← 本次运行推荐结果（run() 生成）
      m4_s3_manifest.json              ← 本次运行元数据（run() 生成）
      inputs/                          ← 本次输入 NDJSON 审计副本（发布层复制）
        <source_1>.ndjson
        <source_2>.ndjson
        ...

  M4_S3_CURRENT/                       ← 当前推荐指针（消费方唯一入口）
    current_run.json                   ← 唯一文件：本槽指向哪个归档 + 相对路径
```

硬性规则：
1. `M4_S3_RUNS/<delivery_id>/` 是**每次运行的独立归档目录**，不可变、不覆盖、不删除。
2. 归档目录保存该次运行的 **CSV、manifest 和输入 NDJSON 副本**（`inputs/`）。
3. `M4_S3_CURRENT/` **只保存 `current_run.json`**，**不再重复复制 CSV 或 manifest**。
4. 消费方通过 `current_run.json` 中的 `delivery_id`（及相对路径）定位归档目录，再读取 CSV 与 manifest。

**`delivery_id` 生成：** 建议本地时间戳 `YYYYMMDD-HHMMSS`（如 `20261117-0930`），保证按次唯一；亦可 `uuid4().hex`。由发布层生成，并在 `M4_S3_RUNS/<delivery_id>/` 目录名与 `current_run.json` 中成对出现。

---

## 五、CSV 与 manifest 的职责及必要字段

**现有 CSV（20 列，归档内作为交付主体，不再包装）：**
`source,evidence_level,event_id,event_date,event_time,city,venue,event_name,music_scope,data_status,ticket_status,program,performers,is_recommendable,latest_obs_id,recommendation_status,review_reason,ticket_label,ticket_saleable`

职责：给消费方“可展示/可读的推荐列表”。`recommendation_status`（INCLUDED/OUTSIDE_WINDOW/NEEDS_REVIEW/CROSSOVER_REVIEW）、`ticket_label`、`ticket_saleable`、`review_reason` 已由冻结 `recommendation_filter` 附加，**消费方不需重判**。

**现有 manifest（`run()` 生成，职责 = 运行元数据与可核验性；本设计不修改其结构与字段）：**
- `inputs`（原始 NDJSON 的 path/source/evidence_level）
- `run_id_conflicts`（空 = 无冲突）
- `cross_source_fid_groups`
- `local_today`
- `rebuild`（PASS / STOPPED_RUN_ID_CONFLICT）
- `counts`（runs_rebuilt/observations/events_projected/recommendable_rows）
- `status_counts`、`on_sale_subset_count`
- `warnings`

> **manifest.`inputs` 与归档副本的关系（如实陈述）：** manifest 的 `inputs` 继续记录的是**原始 NDJSON 输入路径**（来自调用时传入的 `inputs`），**不是**归档 `inputs/` 内副本的路径。归档内的 NDJSON 副本是发布层单独复制进去的**独立审计证据**；**不得错误描述为 manifest 已自动指向归档副本**。消费方如需按本次输入复现，应结合“manifest.`inputs`（原始路径语义）+ 归档 `inputs/`（实体副本）”理解，二者并不自动等价。

**新增的唯一指针文件 `current_run.json`（发布层写入，不属于 `run()` 输出）：** 字段见 §七。

---

## 六、指针文件 `current_run.json` 设计

发布层在 PASS 后写一个**临时指针 JSON**，再原子替换为正式 `M4_S3_CURRENT/current_run.json`。字段（保持简单、明确，命名贴合现有习惯）：

```json
{
  "delivery_id": "20261117-0930",
  "generated_at": "2026-11-17T09:30:00+08:00",
  "local_today": "2026-11-17",
  "window_days": 30,
  "csv_path": "M4_S3_RUNS/20261117-0930/m4_s3_recommendations.csv",
  "manifest_path": "M4_S3_RUNS/20261117-0930/m4_s3_manifest.json",
  "inputs_dir": "M4_S3_RUNS/20261117-0930/inputs"
}
```

字段语义：
- `delivery_id` —— 当前指针指向的本次运行标识（与归档目录名一致）。
- `generated_at` —— 发布层写入指针的时间。
- `local_today` —— **取自本次实际返回的 manifest**（见 §八），非发布层自行推测。
- `window_days` —— 记录推荐窗口；源为冻结常量 `recommendation_filter.WINDOW_DAYS`（=30），仅记录，不重写/不重算窗口逻辑。
- `csv_path` / `manifest_path` / `inputs_dir` —— 相对 `<project_root>` 的相对路径；消费方据此定位归档。

**消费方读取流程（无需新建任何消费端助手模块/API/服务）：**
1. 读取 `M4_S3_CURRENT/current_run.json`。
2. 取得 `delivery_id` 与相对路径。
3. 按 `manifest_path` 读取归档 manifest，校验 `rebuild == "PASS"`。
4. 按 `csv_path` 读取归档 CSV 作为推荐结果。

> 不在指针/CSV/manifest 里加哈希/字节/行数：遵守“不做哈希核验”限制。同次性由“CSV+manifest 由 `run()` 在同一 `delivery_id` 归档目录内一次生成 + 指针单文件原子更新指向该归档”结构性保证，无需内容指纹。

---

## 七、消费方如何识别“完整”且 CSV/manifest“同一次运行”

现有 `run()` 已提供**完整性信号**：manifest 的 `rebuild=="PASS"`（冲突时只有 manifest、无 CSV，`rebuild=="STOPPED_RUN_ID_CONFLICT"`）。消费方判定规则（最小、无需哈希）：

1. 读 `M4_S3_CURRENT/current_run.json`，取 `delivery_id` 与 `manifest_path`。
2. 按 `manifest_path` 读归档 manifest，检查 `rebuild=="PASS"`。
3. 按 `csv_path` 确认归档 CSV 存在（`rebuild=="PASS"` 的归档必含 CSV，二者同目录同次生成）。
4. **同次性（结构性）：** CSV 与 manifest 在 `run()` 的一次调用中、同一 `delivery_id` 目录内生成；指针在“校验 PASS 且 CSV 存在”之后才原子指向该目录。因此“指针指向的 CSV+manifest 属于同一次完整 PASS 运行”由构造成立。

若任一步失败 → 视为“当前无有效完整交付”，消费方停止并提示重跑，而不是读半份结果。**不新建消费端助手模块**——此流程由消费方按其自身语言直接用文件读取实现。

---

## 八、`local_today` 与日期处理

**原则（边界要求）：不把 `local_today` 写死为某一日期；以本次实际返回的 manifest 为准。**

- **发布脚本支持显式 `--today YYYY-MM-DD`**：显式传入时，将该日期传给 `run(..., today=...)`。
- **不传 `--today` 时**：沿用现有 `run()` 的默认日期处理（`main()` 内 `rf.local_today("深圳")` 的默认行为），发布层**不自行实现/复制**窗口日期逻辑。
- **以 manifest 实际返回的 `local_today` 为准**：`run()` 会把最终采用的日期写入 manifest 的 `local_today`；发布层将该值写入 `current_run.json` 的 `local_today`。无论显式与否，指针记录的都是**本次真实使用的基准日**，可事后复现。
- **不得写死某个日期**，**不得自行复制或重写推荐窗口日期逻辑**（窗口始终只由冻结 `recommendation_filter` 定义）。

**输入证据记录：** manifest 的 `inputs` 保留现有含义（原始 NDJSON 路径/source/evidence_level）；发布层把本次输入 NDJSON **复制**进 `M4_S3_RUNS/<delivery_id>/inputs/`（原始 NDJSON 仍在原处，不搬移、不覆盖）。二者并存，语义见 §五的如实说明。

---

## 九、发布流程（薄发布层的最小步骤）

发布脚本只承担以下工作，**不增加任何异常恢复框架、锁、队列或防御性复杂度**：

1. 解析输入参数（`--input source=evidence_level=path`，可重复）及可选 `--today`。
2. 生成唯一 `delivery_id`。
3. 创建 `M4_S3_RUNS/<delivery_id>/` 归档目录（作为 `output_dir` 传给 `run()`）。
4. 调用现有 `run_m4_s3_recommendations.run(inputs, M4_S3_RUNS/<delivery_id>, today)`。
5. 检查返回 manifest 的 `rebuild` 是否为 `"PASS"`。
6. 检查 `M4_S3_RUNS/<delivery_id>/m4_s3_recommendations.csv` 是否存在。
7. 将本次输入 NDJSON 复制到 `M4_S3_RUNS/<delivery_id>/inputs/`。
8. 写入本次归档所需的 `current_run.json` 指针内容（字段见 §六，`local_today` 取自 manifest）。
9. **通过临时指针文件 + 单文件原子替换**更新 `M4_S3_CURRENT/current_run.json`（写 `current_run.json.tmp` → `os.replace` 覆盖正式文件）。

**只有完整 PASS 运行才能更新指针**：步骤 5、6 任一不满足，即视为失败，进入失败行为（见下）。

> 原子性要点：由于 `M4_S3_CURRENT/` 只承载 `current_run.json` 一个文件，第 9 步的**单一文件原子替换**即保证指针新旧不会混合；CSV/manifest 不进入 `M4_S3_CURRENT/`，因此不存在“多个文件分步替换造成新旧文件混合”的可能。

### 失败行为

出现以下任一情况：
- `run()` 返回的 `rebuild` 不是 `PASS`；
- CSV 不存在；
- 发布前置步骤失败（如无法创建归档目录、无法复制输入副本、无法写临时指针）。

则：
- **不更新** `M4_S3_CURRENT/current_run.json`；
- **保留原有指针**（旧“当前推荐”仍可读）；
- **不删除、不覆盖历史归档**；
- **不将失败结果发布为当前推荐**（失败运行在 `M4_S3_RUNS/` 留下的是不完整/冲突归档，但指针不指向它）。

实现上：只需在“步骤 5–9 之前”集中校验；任一失败即提前返回（非零退出码），不执行第 9 步。**不引入异常恢复框架、不重试、不做跨流程回滚**——这已是最小且充分的语义。

---

## 十、新旧结果替换行为（最小且清晰）

- 每次对新 `delivery_id` 调用发布层：结果先写入 `M4_S3_RUNS/<delivery_id>/`（新归档，与旧归档天然不冲突）。
- **仅当 PASS（`rebuild=="PASS"` 且 CSV 存在）**才更新指针：把 `M4_S3_CURRENT/current_run.json` 单文件原子替换为新值（指向新 `delivery_id`）。
- **失败/冲突运行**：不触碰指针，旧“当前推荐”保持不变，只是不更新；失败归档保留在 `M4_S3_RUNS/` 但不被指针指向。
- **历史保留**：旧归档永远留在 `M4_S3_RUNS/<旧 delivery_id>/`，不覆盖、不删除，故历史可回溯（要回退只需把指针改指旧 `delivery_id`，属可选扩展，非本阶段必做）。
- 最小语义：无增量 diff、无版本合并、无回滚命令。

---

## 十一、新增 / 修改文件清单

**新增代码文件（唯一）：**
- `chordin_event_crawler/scripts/publish_m4_s3_current.py` —— 薄发布 CLI，仅做 §九的 9 步（解析参数 → 生成 delivery_id → 调 `run()` → 校验 PASS → 复制输入副本 → 单文件原子更新指针）。**不实现任何 rebuild/筛选/判定逻辑。**

**修改代码文件：0 个。**
（不动 `run_m4_s3_recommendations.py`、`recommendation_filter.py`、`sqlite_store.py`、Event V1.1、Frozen Core 7/7、M4-S2/M4-S3 冻结对象；不涉及 adapter/identity/dedup/lifecycle/classifier。）

**运行期新增目录（非代码）：**
- `M4_S3_RUNS/`（按次归档，含 `<delivery_id>/m4_s3_recommendations.csv`、`m4_s3_manifest.json`、`inputs/`）
- `M4_S3_CURRENT/`（仅 `current_run.json`）

**不允许**增加第二个发布脚本、消费端模块或其他辅助模块。

---

## 十二、最小测试范围（设计预期）

只测试新增发布层，**不重测**已冻结的 rebuild、推荐筛选、跨来源验证（已由 M4-S3/M4-S4 覆盖）：

1. **首次 PASS 运行**：生成 `M4_S3_RUNS/<delivery_id>/`；归档含 `m4_s3_recommendations.csv` 与 `m4_s3_manifest.json`（内容与 `run()` 原始输出一致）；`M4_S3_CURRENT/current_run.json` 正确指向该 `delivery_id` 及其 CSV/manifest 相对路径。
2. **冲突或失败运行**：不更新 `M4_S3_CURRENT/current_run.json`；原有当前推荐（旧指针 + 旧归档）仍可读；失败归档不冒充成功交付（指针不指向它）。
3. **日期处理**：显式传 `--today` 时，manifest 与 `current_run.json` 的 `local_today` 一致；不传时，指针采用 manifest 实际返回的 `local_today`。
4. **第二次 PASS 运行**：`current_run.json` 更新到新 `delivery_id`；两次历史归档均保留，旧归档不被覆盖。
5. **指针读取**：消费方按指针的相对路径（`manifest_path`/`csv_path`）能定位对应 CSV 与 manifest，且 manifest 的 `rebuild=="PASS"`。

> 全部为对新增发布层的**归档/指针/完整性/替换**测试；不触碰 `recommendation_filter.py` 的任何测试或规则。第 5 项仅验证“指针能定位”，**不**为此开发消费端助手模块。

---

## 十三、冻结边界及本阶段不处理

**冻结边界：**
- 复用并保持 `run_m4_s3_recommendations.py`、`recommendation_filter.py`、`sqlite_store.py` 现状，不修改。
- Event V1.1、Frozen Core 7/7、M4-S2、M4-S3 冻结对象均不动。
- 本修订仅改变交付布局（单文件原子指针 + 不可变归档），不改变任何推荐计算、重建或筛选逻辑。
- 不做 SHA/哈希/字节/行数核验式绑定。

**本阶段不处理（明确排除）：**
- 不建设 UI / 前端 / Web / API 服务 / 数据库 / 调度器。
- 不做跨来源实体匹配或合并。
- 不做排序、个性化、购票/支付功能。
- 不做推荐规则改动（窗口、票务分层、跨界双证据均维持冻结值）。
- 不增加并发锁、队列、复杂异常恢复/回滚框架（当前无并发消费者证据）。
- 不新增第二个发布脚本、消费端助手模块或其他辅助模块。
- 跨语言桥接、厂商真实票务对接等均不在本设计范围。

---

## 十四、是否具备进入实施的判断

**具备。** 现有 `run()` 完整承担计算与 CSV/manifest 生成；本修订仅新增一个薄发布 CLI + 两个运行期目录约定，原子性由“单文件指针 + 不可变归档”规则保证，无未解技术问题、无冻结对象改动。实施时按本设计仅新增 `scripts/publish_m4_s3_current.py` 与 `M4_S3_RUNS/`、`M4_S3_CURRENT/` 目录。

**相对原设计的改进（本次修订要点）：** 原方案把 CSV、manifest、current_run.json 分别复制/写入 `M4_S3_CURRENT/`，多文件依次替换非原子、可能新旧混合；本修订让 CSV/manifest 留在不可变归档，`M4_S3_CURRENT/` 只承载单一 `current_run.json`，用临时文件 + `os.replace` 单文件原子更新，从根源消除新旧文件混合。

---

## 交付核验

- 修订状态：READY_FOR_REVIEW
- 任务性质：DESIGN_ONLY
- 代码修改：0
- 测试修改：0
- 是否启动实施：NO
