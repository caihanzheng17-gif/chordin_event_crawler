# M4-S5-S0 — 下一阶段只读调查与范围建议

**任务性质：** 只读调查（READ-ONLY），不实施
**调查日期：** 2026-11-17
**授权：** 负责人 2026-11-17 明确授权启动本调查
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**验证方式：** 只读。未修改任何代码/测试/配置/数据库/业务数据，未运行真实采集/发布/消费，未做哈希/SHA/字节/行数核验，未修改冻结记录，未修改 Notion。

---

## 一、调查范围与证据来源

| 证据来源 | 类型 | 用于 |
|---|---|---|
| `M4_S4_FINAL_CLOSEOUT_REPORT.md`、`M4_S4_S1_FREEZE_RECORD.md`、`M4_S4_S2_S2_FREEZE_RECORD.md` | 冻结/关闭记录 | 当前阶段状态 |
| `.m4_s3_s4_joint_validation_20261117/recommendations/m4_s3_recommendations.csv` + `m4_s3_manifest.json` | **真实 `run()` 产物（实读）** | 推荐结果内容与字段覆盖 |
| `.m4_s3_s4_joint_validation_20261117/joint_validation.sqlite` | **真实 SQLite（实读）** | `events.event_json` 字段覆盖与填充率 |
| `scripts/run_m4_s3_recommendations.py`、`scripts/publish_m4_s3_current.py`、`scripts/read_m4_s3_current.py` | 代码（只读） | 链路实现 |
| `chordin_event_crawler/pipeline/recommendation_filter.py` | 代码（只读） | 窗口/可售规则 |
| `M4_S4_S0_RECOMMENDATION_CONSUMPTION_AUDIT.md`、`GLOBAL_PRODUCT_GAP_ANALYSIS.md`（GSA-01） | 调查/产品差距文档 | 产品目标与用户消费入口现状 |
| `M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md` | 设计（§7.2） | 投影缺口与待授权项 |

> 现场读取计入证据；所有数字均来自对真实 CSV / SQLite 的只读查询，非估算。

---

## 二、当前系统能力清单及证据等级

### A. 已实现并冻结的能力
| 能力 | 证据 | 证据等级 |
|---|---|---|
| M3 多源 Runtime（SZBO/SZSO/SZYHT/乐游 等源接入） | M3 冻结记录、sources/ 适配器 | 高（冻结留痕） |
| M4-S3 推荐生成（`run_m4_s3_recommendations` + `recommendation_filter`：30 天窗口、INCLUDED/OUTSIDE_WINDOW 等状态、`ON_SALE`→可售） | 真实 `run()` 产物 + 代码 | 高 |
| M4-S4-S1 发布层（不可变归档 + 原子指针） | `M4_S4_S1_FREEZE_RECORD.md` = `FROZEN — PASS_WITH_CONCERNS` | 高（冻结留痕） |
| M4-S4-S2 只读消费层（`read_m4_s3_current`：状态/退出码/路径白名单/三步对账） | `M4_S4_S2_S2_FREEZE_RECORD.md` = `FROZEN` | 高（冻结留痕） |
| 数据侧：SQLite 三表（crawl_runs/observations/events），`events.event_json` 含 20 字段 | 真实 SQLite | 高 |

### B. 已实现但尚未冻结的能力（本调查不判定，仅列示）
- 多数来源适配器（沙箱/smoke 级 READY/FROZEN-CANDIDATE 状态）、quality/candidate/review/decision 工具链、跨语言桥接候选等。**此处仅记录，不逐项断言，避免把"文件存在"误当"已集成"。**

### C. 仅有设计、尚未实现的能力
- **推荐 CSV/消费端可行动字段投影**（`ticket_price`/`source_url`/`venue_hall`/`conductor`/`soloists`/`event_status`）：设计 `M4_S4_S2_S1` §7.2 明示为投影缺口，**实现需负责人另行授权**，至今未实施。
- 用户展示/消费形态（GSA-01 方向 D：无 UI/展示层，优先级低，前置依赖 A→B）。

### D. 尚不存在的能力
- **真实发布产物**（仓库无 `M4_S3_RUNS/`、`M4_S3_CURRENT/`、`current_run.json`）——M4-S4 关闭时记为 `NOT_RUN / UNVERIFIED`；现仍未执行。
- **真实消费验证**（从未对真实发布归档/指针消费过）。
- **任何用户侧 UI / API / Web 服务 / 前端**（M4-S4-S0 §一 实测：无框架 import、无前端资产、无服务进程）。
- **推荐结果中的购票 URL / 票价 / 厅**——`read_m4_s3_current` 仅输出 19 列 CSV（无 `source_url`/`ticket_price`/`venue_hall` 等）。

> 严格区分：M4-S3 真实 `run()` 产物（存在）≠ M4-S4-S1 真实发布产物（不存在）≠ M4-S4-S2 真实消费验证（不存在）。

---

## 三、当前产品链路完整度

```
数据采集(sources/Runtime, 已冻结)
  ↓  M4-S3 run()  [真实运行 ✅ — 32 行 CSV/manifest]
推荐生成 (recommendation_filter, 已冻结)
  ↓  M4-S4-S1 publish()  [代码✅ 冻结✅ — 真实发布 ❌ NOT_RUN]
发布归档 (M4_S3_RUNS/<id>/ + current_run.json)
  ↓  M4-S4-S2 read_current()  [代码✅ 冻结✅ — 真实消费 ❌ NOT_RUN]
用户获得"近期可去演出"
```

**链路完整度定性：**
- **数据到推荐**：真实闭环 ✅（M4-S3 真实 `run()` 产出 32 行，10 INCLUDED）。
- **发布到消费**：代码 + 冻结 + 单元测试 ✅，**真实端到端 ❌（NOT_RUN / UNVERIFIED）**。
- **推荐到"用户可去"**：**❌ 断链**——当前无任何用户可触达的消费形态，且可行动数据（购票 URL/票价）未投影到任何消费输出。

---

## 四、关键缺口及其实际影响（仅含证据支持者）

### G1 — 用户无法获得"近期可去"的古典推荐（产品消费入口缺失）
- **证据**：GSA-01 §5 方向 D「无用户界面/展示层」优先级低；M4-S4-S0 §一 实测无任何 Web/API/前端；`read_m4_s3_current` 仅 CLI 打印原始 JSON。
- **影响**：Chordins 的推荐结果目前只有工程/文件消费者（`export_candidates`/`review_*`/`read_m4_s3_current`），**没有任何用户侧产出**。这是"产品"缺口的根。

### G2 — 推荐结果不可"行动"（无购票 URL / 无票价投影）
- **证据（实读 SQLite + CSV）**：`events.event_json` 的 `source_url` 填充率 **382/382（100%）**，且 **9 个 ON_SALE 事件全部带 source_url**；但推荐 CSV 19 列与 `read_m4_s3_current` 输出**不含 `source_url`/`ticket_price`**。`ticket_price` 填充 39/382（10%）。
- **影响**：即便做出消费列表，用户看到"可售"条目也无处购票、不知票价——**推荐无法转化为"去"这一动作**。数据已在库，纯投影缺失（设计已记录、需授权）。

### G3 — 票务状态 UNKNOWN 主导，可购置信度低
- **证据（实读 CSV）**：32 行中 `ticket_status` **30 UNKNOWN / 2 ON_SALE**；INCLUDED 10 行中仅 2 行 saleable；`ticket_label`=「票务未知」30、「来源报告可售」2。
- **影响**：即便有消费列表，"能不能去"大多数行无法回答。已知源端限制（M4-S2-S4 审计：源端无状态 + 买 URL 未落库），**不是新发现，是既有数据质量限制**。

### G4 — 跨源同名真实事件未合并（外部可见重复）
- **证据（实读 INCLUDED 行）**：`海之交响`（szso + szyyt 两行）、`布鲁克纳的浪漫`（szso + szyyt 两行）为同一真实演出、两行不同源作用域 F-id，未合并。
- **影响**：用户列表会看到同一演出两次。属 Frozen Core identity 的源作用域语义（M4-S3/S4 明示"不同 F-id 不 merge"），**非缺陷，但展示层需处理去重/标注**——且跨源合并属独立立项（不得在消费层擅自做）。

### G5 — 决策/展示信息不够（票价/厅/指挥/独奏稀疏）
- **证据（实读 SQLite）**：`ticket_price` 10%、`venue_hall` 14%、`conductor` 7%、`soloists` 3% 填充率。
- **影响**：即便投影，决策信息仍稀疏；属源端数据可获性限制（设计已如实记录），非本阶段可单点解决。

> 以上全部有代码/数据/文档证据，未做任何推测性缺口列举。

---

## 五、下一阶段候选方向（最多三个）

### 候选 A — 真实端到端「发布→消费」运行验证
- **要解决的**：M4-S4 关闭时明确保留的 `UNVERIFIED / NOT_RUN` 项——发布与消费链路只在 tmp/synthetic 验证过，无真实交付。
- **为什么现在做**：M4-S4 已关闭，这是其唯一的"待验证"后续项；真实数据（joint validation NDJSON/真实 `run()` 输出）已存在，发布/消费均已冻结且经单元测试，**只差 Owner 授权跑一次真实**。风险最低、承接最直接。
- **最小范围**：以真实 REAL_RUNTIME 输入 → 一次 `publish_m4_s3_current`（工程根）→ 一次 `read_m4_s3_current` 消费 → 核对 `current_run.json`/归档/读取一致。不新增逻辑。
- **依赖模块**：M4-S4-S1/S2（已冻结）、既有真实 run 产物。
- **是否触及冻结边界**：**仅运行冻结代码，不改任何冻结对象**（产出真实 `M4_S3_RUNS/`/`M4_S3_CURRENT/` 运行期目录，非改代码）。
- **验收**：真实发布产物存在且指针/归档匹配；`read_m4_s3_current` 对真实指针返回 `OK` 且行数与 manifest 一致。
- **风险/未决**：需负责人授权执行真实发布（本调查未做）；真实输入若有意外 gets 到既有数据质量限制（如 UNKNOWN 占比），如实记录不视为失败。
- **冻结边界冲突**：无。

### 候选 B — 可行动字段投影（source_url / ticket_price / venue_hall → 推荐 CSV + 消费端）
- **要解决的**：G2/G5——推荐结果"不可行动"（无购票 URL/票价/厅）。数据已在库（`source_url` 100%、ON_SALE 全带 URL），纯投影缺失。
- **为什么现在做**：直面"用户能否去"的核心产品缺口；设计 `M4-S4-S2-S1` §7.2 已把扩列定位为**负责人待授权项**，证据成熟（数据真实、口径清晰）。
- **最小范围**：在 `run_m4_s3_recommendations` 的 `read_recommendable_rows` 输出键 / `_BASE_FIELDS` 层增加可行动列（opt-in、向后兼容），并同步 `read_m4_s3_current` 的 `REQUIRED_COLUMNS`；票价稀疏在展示端如实标注。
- **依赖模块**：`sqlite_store.events.event_json`、M4-S2 read path、M4-S3 CSV writer、M4-S4-S2 consumer。
- **是否触及冻结边界**：**是——`run_m4_s3_recommendations.py`（M4-S3）与 `read_m4_s3_current.py`（M4-S4-S2）为冻结对象**。需负责人明确授权**扩展**冻结范围/解除这两处投影冻结（仅扩列，不改判定/窗口/验证语义）。
- **验收**：扩列后的 CSV/消费输出含 `source_url`（及票价若可用）；既有 19 列语义不变；定向测试更新。
- **风险/未决**：冻结边界更大（需授权）；票价/厅填充稀疏（如实呈现，不伪造）；是否也需同步发布指针 schema（相对路径不变，风险小）。
- **相关**：G4 跨源重复需展示层另行处理，不属于本方向。

### 候选 C — 最小只读消费可读产出 + 信任项如实呈现（非完整 UI）
- **要解决的**：G1/G3/G4 中最贴近"用户获得近期可去演出"的最小切片——把 `read_m4_s3_current` 的原始 JSON 变成人类可读的推荐清单，并如实呈现 3 类信任要素（UNKNOWN 票务、跨源重复标注、可售无票 URL 提示）。
- **为什么现在做**：GSA-01 方向 D 虽标低优先，但其前置（A→B→展示）在本工程已实质推进（M3 多源、M4 推荐/发布/消费已冻结）；证据显示"无任何用户消费形态"是当下真实的产品空白。
- **最小范围**：一个薄只读渲染（读同一份冻结 CSV 的 19 列，不做新字段、不做排序/个性化、不做跨源合并），仅格式化 + 标注既有字段与既有限制。**明确不含 Web/API 服务**。
- **依赖模块**：`read_m4_s3_current`（已冻结，只读调用）。
- **是否触及冻结边界**：**不触及冻结对象**（只新增只读渲染脚本，不改 consumer/发布/推荐）。
- **验收**：对真实 CSV 输出 INCLUDE 窗内可读清单，UNKNOWN/重复/无 URL 三项如实呈现，可脚本断言。
- **风险/未决**：属展示切片，容易滑向"UI 重构/架构整洁"禁区——须严格限定在只读渲染 + 信任项呈现；本调查边界允许（证据证明其是必要产品缺口）；是否需要真 UI 由负责人另立方向 D 决定。
- **注意**：本方向与 A 有互补（A 保证真实数据存在后，C 才有真实内容可渲染），可与 A 次序组合。

---

## 六、首选方向及理由

**首选：候选 A — 真实端到端「发布→消费」运行验证**

理由（证据驱动）：
1. **它直击 M4-S4 关闭时唯一被明确保留的未闭合闭环**（`NOT_RUN / UNVERIFIED`），是证据上最"应该立刻做"的一步，接续性最强。
2. **风险/成本最低、不触碰任何冻结边界**：仅把已冻结、已单元测试的发布/消费代码以真实输入运行一次，不改任何判定/窗口/验证语义；产出真实运行期产物流（`M4_S3_RUNS/`/`M4_S3_CURRENT/`），随后才能真正谈"真实消费"。
3. **它是候选 B/C 的解锁前置**：没有真实发布归档，就无法验证「扩列后的消费端对真实指针」和「可读渲染对真实内容」；A 先行能对后续方向提供真实验收基座。
4. **Owner 授权路径已被既有文档预置**：`M4_S4_S2_S0` L167「需先有一个真实发布归档（负责人另行授权）」——本并发 A 正是执行这条既有授权路径的最小切片。

**不替负责人决定**：B 是最高**产品价值**的后续（直接解决"用户能否去"），C 是最高**用户触达**切片；但三者的公共前置都是「先有真实发布产物」（A）。故首推 A，并建议在 A 验证通过后，按产品优先级评估 B（可行动字段）与 C（只读可读产出）的次序。

---

## 七、冻结边界与依赖约束

- **已冻结不可擅自改**：`publish_m4_s3_current.py`（M4-S4-S1）、`read_m4_s3_current.py`（M4-S4-S2）、`run_m4_s3_recommendations.py` 及 `recommendation_filter` 等 M2/M3/M4-S2/M4-S3 对象；Event Schema V1.1、Frozen Core 7/7、SQLite、adapters、来源 Runtime。
- **候选 A / C：不触及冻结对象**（只运行或只读新增脚本）；**候选 B：触及 M4-S3 与 M4-S4-S2 的冻结投影**，需负责人明确授权扩展冻结范围（仅扩列，不变判定/窗/验证语义）。
- **依赖约束**：A 依赖真实 run 产物（已有）+ 冻结发布/消费代码；B 依赖 `events.event_json`（已有）+ 授权扩冻结；C 依赖 `read_m4_s3_current`（已有）。
- **不扩大边界**：本调查不建议在 M4-S5 引入 UI/API 服务、购票/支付、调度器、个性化、跨源合并（除非负责人按 GSA-01 方向 D 另立项目）；如做仅限候 C 的只读渲染切片并以真实数据验证为限。

---

## 八、调查结论

**`READY_FOR_DESIGN`**

- 证据足以支撑进入 M4-S5 设计：当前阶段（M4-S4）已关闭，推荐→发布→消费链路代码与冻结齐备但**真实端到端未跑**（A）；可行动字段（URL/票价/厅）已存在于库、投影缺失且设计已记录待授权（B）；无任何用户消费形态（C）。
- 三条候选均有明确问题、最小范围、冻结边界与验收方式；首选 A（真实端到端验证）理由充分，可作为 M4-S5-S1 设计的第一优先级。
- 未解决的已知限制（UNKNOWN 票务主导、票价/厅稀疏、跨源重复不合并）均如实记录，属既有数据质量限制，不阻塞设计，但在设计/验收中须如实呈现，不得伪造成"全可购"。

> 结论由本调查证据支撑；是否采纳 A/B/C 及其次序、是否先行授权真实发布与（B 所需的）扩列冻结，由负责人决定。本调查不替负责人决定，也未启动 M4-S5-S1。

---

按任务书停止条件：报告完成，立即停止。未创建 M4-S5-S1 或其他实施任务，未运行真实采集/发布/消费，未修改任何代码/测试/配置/数据库/冻结记录，未修改 Notion。等待负责人独立复核。
