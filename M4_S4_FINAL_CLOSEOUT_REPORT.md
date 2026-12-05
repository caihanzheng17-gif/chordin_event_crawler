# M4-S4 — 整体阶段最终复核与关闭决策报告

**任务性质：** 只读最终复核 + 阶段关闭建议
**任务日期：** 2026-11-17
**工程根：** `<HOME>\Documents\Chordins\chordin_event_crawler`
**审查方式：** 只读。未修改任何业务代码/测试/冻结记录，未新增测试，未运行真实采集/发布/消费，未做 SHA/哈希/字节/行数核验，未创建重复文档，未修改 Notion。

> 本版为依据 M4-S4-R2 对 `M4_S4_FINAL_CLOSEOUT_REPORT.md` 的修订：补齐 S1 冻结留痕后，S1/S2-S2 均具备「独立验收 + 冻结记录」，并按原始 M4-S4 验收标准重新判定真实发布/真实消费是否构成关闭硬性门槛（结论：非硬性门槛，列为后续真实运行验证项）。结论由上一版的 `NOT_CLOSED — EVIDENCE_GAP` 修订为 **`CLOSED — PASS_WITH_CONCERNS`**。

---

## 一、最终结论

**`CLOSED — PASS_WITH_CONCERNS`**

M4-S4 阶段满足关闭条件：

1. **S1 与 S2-S2 均已获负责人授权冻结**，且均具备独立验收记录：
   - M4-S4-S1：`FROZEN — PASS_WITH_CONCERNS`（`M4_S4_S1_FREEZE_RECORD.md`，2026-11-17 授权；独立验收 `M4-S4-S1-R1_INDEPENDENT_AUDIT.md` = `ACCEPTED_WITH_CONCERNS`）。
   - M4-S4-S2-S2：`FROZEN`（`M4_S4_S2_S2_FREEZE_RECORD.md`，2026-11-17「好的」授权；独立验收 `M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md` = `ACCEPTED_WITH_CONCERNS`）。
2. **真实发布与真实消费均 `NOT_RUN / UNVERIFIED`，但依原始 M4-S4 验收标准不构成整体关闭的硬性门槛**（判定依据见 §四）；列为后续真实运行验证项，不阻塞本阶段关闭。
3. 关注项（S1 C1/C2/C3、S2 F1/F2/F3、symlink 跳过、单发布者串行约束）均为已明确记录的非阻断 LOW/INFO 项，**保留为 `PASS_WITH_CONCERNS` 的关注项，不改写成无关注项 PASS**。
4. 冻结边界未越界（§六）。

---

## 二、S1、S2 各子阶段状态表

| 子阶段 | 状态 | 独立验收 | 冻结记录 | 一致性 |
|---|---|---|---|---|
| M4-S4-S1 发布层 | `FROZEN — PASS_WITH_CONCERNS` | ✅ `ACCEPTED_WITH_CONCERNS`（`M4-S4-S1-R1_INDEPENDENT_AUDIT.md`；8 项核心行为通过，定向 6 passed） | ✅ `M4_S4_S1_FREEZE_RECORD.md`（2026-11-17 授权） | ✅ 一致 |
| M4-S4-S2-S2 消费层 | `FROZEN — PASS_WITH_CONCERNS` | ✅ `ACCEPTED_WITH_CONCERNS`（`M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md`；23 passed / 1 skip） | ✅ `M4_S4_S2_S2_FREEZE_RECORD.md`（2026-11-17 授权） | ✅ 一致 |
| M4-S4-S2-S0 只读调查 | `CLOSED` | `M4_S4_S2_S0_READ_CONSUMPTION_AUDIT.md` 结论 `READY_FOR_DESIGN` | — | ✅ 一致 |
| M4-S4-S2-S1 消费设计 | `CLOSED — ACCEPTED` | `M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md` R4 定稿 | — | ✅ 一致 |
| M4-S3（前置基准） | 已冻结（据多份 M4-S4 文档） | 有真实 `run()` 联合验证样例 | 仓库未见独立 `M4_S3_*_FREEZE_RECORD.md`（INFO 记录，M4-S3 为本阶段起始基准，非本关闭判定对象） | ⚠️ INFO 记录 |

> 状态修正（相对上一版）：S1 冻结已获授权且有记录（`M4_S4_S1_FREEZE_RECORD.md` 已补齐）；S2-S2 已授权并正式冻结。二者均有独立验收 + 冻结留痕，满足任务书 §一 前提，不再存在「S1/S2 缺冻结」的证据缺口。

---

## 三、冻结记录和独立验收证据

### M4-S4-S1 发布层
- **冻结**：`M4_S4_S1_FREEZE_RECORD.md` = `FROZEN — PASS_WITH_CONCERNS`（2026-11-17 负责人明确授权）。冻结对象 = `scripts/publish_m4_s3_current.py` + `chordin_event_crawler/tests/test_m4_s4_s1_publish.py` + 已独立验收的发布行为。
- **独立验收**：`M4-S4-S1-R1_INDEPENDENT_AUDIT.md` = `ACCEPTED_WITH_CONCERNS`。八项核心设计行为全部核对通过（复用 `run()`、不可变归档、原子指针、拒绝覆盖、失败不动旧指针、非 PASS 拒发、单发布者串行约束等）；定向测试 6 passed。
- **关注项（冻结保留）**：C1/C2/C3 + 单发布者串行约束（详见 §五）。

### M4-S4-S2-S2 消费层
- **冻结**：`M4_S4_S2_S2_FREEZE_RECORD.md`（2026-11-17 授权）。冻结对象 = `scripts/read_m4_s3_current.py` + `chordin_event_crawler/tests/test_m4_s4_s2_read_current.py`。
- **独立验收**：`M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md` = `ACCEPTED_WITH_CONCERNS`（如实保留 F1/F2/F3，未改写为无关注项 PASS）。十种状态/退出码、路径白名单、三步一致性、唯一统计表达式、失败不返回 rows、只读等均核对通过。
- **测试**：23 passed / 1 skipped（`test_symlink_escape` 因 WinError 1314 跳过，未报为通过）。
- **关注项（冻结保留）**：F1/F2/F3 + symlink 环境跳过（详见 §五）。

---

## 四、整体链路实现与验证等级 + 关闭门槛判定

链路：`M4-S3 推荐生成 → M4-S4-S1 发布归档 → M4-S4-S2 只读消费`

### 实现与验证等级
| 环节 | 代码实现完成 | 独立验收完成 | 冻结完成 | 真实运行执行 |
|---|---|---|---|---|
| M4-S3 推荐生成 | ✅ | ✅（M4-S3 冻结） | ✅（多文档断言） | ✅ **真实 `run()` 产物存在**（`.m4_s3_s4_joint_validation_20261117/`：32 行 CSV + manifest） |
| M4-S4-S1 发布归档 | ✅（6 passed） | ✅ `ACCEPTED_WITH_CONCERNS` | ✅ FROZEN | ❌ **NOT_RUN / UNVERIFIED**（仓库无真实 `M4_S3_RUNS/`/`M4_S3_CURRENT/`/`current_run.json`；现有为 tmp 根 synthetic/CLI 冒烟产物） |
| M4-S4-S2 只读消费 | ✅（23 passed/1 skip） | ✅ `ACCEPTED_WITH_CONCERNS` | ✅ FROZEN | ❌ **NOT_RUN / UNVERIFIED**（仅对 tmp 根 synthetic 归档测试，未对真实发布产物消费） |

**明确不混淆**：M4-S3 真实 `run()` 输出 ≠ M4-S4-S1 真实发布产物（不存在）≠ M4-S4-S2 真实消费验证（不存在）。不得把代码实现/单元测试通过描述成真实发布/真实消费。

### 关闭门槛判定（依原始 M4-S4 验收标准）
**问题：真实发布与消费是否被原始标准规定为整体关闭的硬性门槛？**

**答案：不是。** 原始 M4-S4 验收标准未将「真实发布 / 真实消费」规定为阶段整体关闭的硬性门槛，依据：

1. **M4-S4-S0 §七（进入 S1 的条件）**：结论「具备」，缺口收敛为「消费形态 / 交付物收敛」（非判定能力），真实发布未被列为进入/关闭前提。
2. **M4-S4-S2-S0**（只读消费调查）明确写出：
   - L166：「唯一'证据待补'项：真实配对发布归档尚未存在，但**不构成 NOW-READY 的阻断**——格式已定，设计中允许'以真实发布产物为验收用例'。」
   - L167：「若事后需要端到端消费验收，需先有一个真实发布归档（**负责人另行授权**），届时**状态可升级验证**；当前按 READY_FOR_DESIGN 进入设计。」
   → 真实发布/真实消费被标准明确定位为**事后的、可选的状态升级验证**，而非阶段关闭硬性门槛。
3. **M4-S4-S1 设计 §十四 / M4-S4-S2-S1 设计 §十**：均基于「交付格式证据 + 无未解技术问题」判定「具备（进入实施）」，未要求先做真实发布；设计全程以「本设计不实施/未真实采集或发布」为边界说明。

**结论**：按 M4-S4-R2 §三 规则——真实发布与消费**未**被原始标准规定为整体关闭硬性门槛，故**不得仅因其未执行而阻止阶段关闭**；应将其列为**后续真实运行验证项**（见 §五），由负责人另行授权执行。

> 不自行增加验收门槛（不因真实 E2E 未做而提升为阻断），也不降低原始标准（不声称已做真实 E2E）。未能声称的仍如实标注 `NOT_RUN / UNVERIFIED`。

---

## 五、所有限制及未验证事项（保留，不改写为无关注项 PASS）

### S1 发布层限制（`M4-S4-S1-R1_INDEPENDENT_AUDIT.md` C1–C3，冻结保留）
- **C1（LOW）**：CLI 默认输出工程根，真实运行会在仓库落 `M4_S3_RUNS/`、`M4_S3_CURRENT/` 产物（发布器预期用途，测试经 `publish(root=tmp)` 接缝规避）。
- **C2（LOW）**：指针更新失败可能残留 `current_run.json.tmp`（已记录，非消费方引用，未加清理逻辑符合「不防御性扩展」）。
- **C3（INFO）**：`generated_at` 使用本机墙上时钟本地时间（仅作时间戳，唯一性由 `delivery_id` 保证）。
- **单发布者、串行执行限制**：写入发布器 docstring 与实施报告 §七之二，无并发控制代码；运维按单发布者串行执行。

### S2 消费层限制（`M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md` F1–F3 + 环境跳过，冻结保留）
- **F1（LOW）**：manifest 字段检查与错误优先级（NOT_PASS vs INVALID 的 corner-case 顺序）；两态均硬性拒绝、不伪装成功。
- **F2（LOW）**：`inputs_dir` 未执行存在性校验（仅范围校验，设计无「inputs_dir 缺失」错误状态）。
- **F3（INFO）**：读取顺序说明（先 JSON/键、后 rebuild 门，唯一可行顺序）。
- **Windows `WinError 1314`**：`test_symlink_escape` 跳过（环境权限），不得报为通过；越界判定有 `..` 出界旁证覆盖。

### 未验证事项（真实运行）
- **真实发布**：`NOT_RUN / UNVERIFIED`。
- **真实消费**：`NOT_RUN / UNVERIFIED`。
- 定性：依原始标准为**后续真实运行验证项**（负责人另行授权执行一次以工程根为输出目标的真实发布，并基于其实归档做一次真实消费），**不构成本阶段关闭阻塞**。本报告未补做、未声称完成。

### 关注项定性
以上 C1–C3、F1–F3、symlink 跳过、单发布者约束均为**已明确记录、负责人已接受的非阻断观察**（§四判断原则 1、2），对应冻结状态 `PASS_WITH_CONCERNS`；**不因存在 LOW/INFO 项而阻止关闭，不升级为阻断条件**。

---

## 六、冻结边界核对

**均未越界（只读核对，未修改任何冻结对象）：**
- 未改 Event Schema V1.1、Frozen Core 7/7、M4-S2、M4-S3、SQLite、adapters、来源 Runtime。✅
  - 发布脚本仅 `import`/读取 `run_m4_s3_recommendations` / `recommendation_filter` / `sqlite_store`，不写不改；消费脚本仅标准库 import，不触 DB/筛选/source runtime。
- 冻结对象范围不扩大：S1 = `publish_m4_s3_current.py` + 其测试；S2-S2 = `read_m4_s3_current.py` + 其测试；二者互不包含、互不触及对方冻结记录。✅
- 未扩展 UI、API、排序、个性化、调度器或购票功能。✅
- 未修改任何既有冻结记录；保留既有冻结链（以 M4-S3 为起始基准）。✅

---

## 七、阶段关闭依据（明确理由）

**结论：`CLOSED — PASS_WITH_CONCERNS`**

**关闭理由：**
1. **S1、S2-S2 均「独立验收 + 冻结记录」齐备**：S1 = `FROZEN — PASS_WITH_CONCERNS`（有 `M4_S4_S1_FREEZE_RECORD.md`，2026-11-17 授权）；S2-S2 = `FROZEN`（有 `M4_S4_S2_S2_FREEZE_RECORD.md`，2026-11-17 授权）。二者独立验收均 `ACCEPTED_WITH_CONCERNS`。任务书最终复核前提（两阶段均有独立验收及冻结留痕）已满足。
2. **S2-S0、S2-S1 状态成立**（CLOSED / CLOSED — ACCEPTED）；M4-S3 前置冻结为起始基准。
3. **真实发布/真实消费未执行，但依原始验收标准非关闭硬性门槛**（§四），列为后续真实运行验证项，不阻塞关闭。
4. **关注项全部为非阻断 LOW/INFO，已保留为 PASS_WITH_CONCERNS 的限制**，不构成关闭障碍。
5. **冻结边界未越界**，未扩展功能，未增删改动任何业务代码/测试。

**为何不是 NOT_CLOSED — EVIDENCE_GAP：** 上一版判据（S1 缺冻结记录、S1 冻结未授权）已被 M4-S4-S1-R2 补齐——S1 已获授权冻结且 `M4_S4_S1_FREEZE_RECORD.md` 已存在。S1/S2 的验收与冻结证据不再缺失；唯一非执行项（真实发布/消费）依原始标准不构成证据缺口或关闭门槛。故证据链完整，阶段可 CLOSED。

**为何是 PASS_WITH_CONCERNS 而非 ACCEPTED：** 阶段含多项已明确记录、负责人接受的 LOW/INFO 关注项（C1/C2/C3、F1/F2/F3、symlink 环境跳过、单发布者串行约束）以及未执行的后续真实运行验证项，故保留 `PASS_WITH_CONCERNS`，如实、不降级、不升级。

**后续真实运行验证项（交由负责人另行授权，不在本阶段执行）：**
- 一次以工程根为输出目标的真实发布；基于真实发布归档的一次真实消费；据此升级 `UNVERIFIED` 为已验证。

---

按任务书停止条件：报告完成，立即停止。未创建下一阶段任务，未修改 Notion，未修改任何业务代码/测试/冻结记录，未自行实施真实发布/消费，未创建 M4-S5 或其他下一阶段。等待负责人最终复核。
