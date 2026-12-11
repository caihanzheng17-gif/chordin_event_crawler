# M4-S4 — 整体阶段收口审查报告

**任务性质：** 只读阶段收口审查（证据核对 + 代码只读检查 + 阶段状态判断）
**审查日期：** 2026-11-17（本修订依 M4-S4-S3-R1 补正收口证据与状态表述）
**工程根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**审查方式：** 只读。未修改任何业务代码/测试、未运行真实采集/发布/消费、未做 SHA/哈希/字节/行数核验、未新增测试。

> 本修订依据 M4-S4-S3-R1 对上一版收口报告中的三处状态误述进行更正，不推翻原有调查结论：
> 更正 1 — S2-S2 冻结**已获负责人授权**（2026-11-17 对冻结请求回复「好的」）；原「尚未授权/无冻结授权」表述为误，予以更正。
> 更正 2 — F1/F2/F3 关注项**已记录于** `M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md`；原「完全没有限制留痕」表述为误，予以更正（它们只是尚未单独整理为冻结记录中的限制条目）。
> 更正 3 — 真实发布/真实消费均未执行的描述，按「NOT_RUN / UNVERIFIED」措辞记录，且**不自动认定为阶段关闭的硬性条件**；是否必须执行以原始阶段验收标准为准。不许将 synthetic 测试 / tmp 根发布器测试写成真实交付验证。

---

## 〇、结论速览

**整体阶段结论：`NOT_CLOSED — EVIDENCE_GAP`（保留，等待负责人复核）**

本结论依 M4-S4-S3-R1 第 4 点保留，直到 S1 独立验收完成并由负责人复核。S1 独立验收与本 S2-S2 冻结记录在 M4-S4-S3-R1 中补齐后，原「S1 缺独立审查」「S2 缺冻结留痕」两项证据缺口已被本任务/本会话闭合；剩余未决为：负责人对整体阶段结论的复核，以及「真实发布→真实消费」端到端验证属 `UNVERIFIED`（是否必须执行由负责人按原始阶段验收标准决定）。在此复核完成前，不宣布整体阶段关闭。

---

## 一、M4-S4 阶段目标与实际交付

### 阶段目标（据 S0–S1 设计）
为 M4-S3 产出的"当前推荐"建立一条**最小、只读、边界清晰**的交付与消费：发布层把一次推荐运行固化为不可变归档 + 单文件原子指针（`current_run.json`）；只读消费层稳定读取该指针并做结构性对账，不重建 DB、不重跑 `run()`、不重算资格。

### 实际交付（磁盘证据）
| 交付物 | 文件 | 状态 |
|---|---|---|
| 发布层设计 | `M4_S4_S1_CURRENT_RECOMMENDATIONS_DELIVERY_DESIGN.md` | R1/R2 设计 |
| 发布层实施 | `scripts/publish_m4_s3_current.py` | 存在 |
| 发布层测试 | `chordin_event_crawler/tests/test_m4_s4_s1_publish.py` | 存在，6 用例 |
| 发布层独立验收 | `M4-S4-S1-R1_INDEPENDENT_AUDIT.md` | `ACCEPTED_WITH_CONCERNS`（M4-S4-S3-R1 补出） |
| 消费层调查 | `M4_S4_S2_S0_READ_CONSUMPTION_AUDIT.md` | READY_FOR_DESIGN |
| 消费层设计 | `M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md` | 定稿（§十四 R4） |
| 消费层实施 | `scripts/read_m4_s3_current.py` | 存在 |
| 消费层测试 | `chordin_event_crawler/tests/test_m4_s4_s2_read_current.py` | 存在，23 用例 |
| 消费层独立验收 | `M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md` | `ACCEPTED_WITH_CONCERNS` |
| 消费层冻结记录 | `M4_S4_S2_S2_FREEZE_RECORD.md` | 已补齐（M4-S4-S3-R1，依据既有冻结授权） |

**代码/测试层面：完成且定向测试通过。** 未发现代码层面的功能性缺陷。

---

## 二、S1、S2-S0、S2-S1、S2-S2 状态汇总

| 子阶段 | 状态表述 | 证据状态 |
|---|---|---|
| M4-S4-S1 发布层 | 实现完成 + 独立验收 `ACCEPTED_WITH_CONCERNS`；**S1 冻结未由本任务授权**（M4-S4-S3-R1 明确「不自行冻结 S1」，S1 仅形成独立验收结论，冻结留待负责人复核后决定） | 无 S1 FREEZE_RECORD（不创建；S1 冻结未授权） |
| M4-S4-S2-S0 只读调查 | `CLOSED` | `M4_S4_S2_S0_READ_CONSUMPTION_AUDIT.md` 结论 `READY_FOR_DESIGN`，S2-S1 据此推进 |
| M4-S4-S2-S1 消费设计 | `CLOSED — ACCEPTED` | 设计文档 R4 定稿并进入 S2-S2 实施 |
| M4-S4-S2-S2 消费实施 | 独立验收 `ACCEPTED_WITH_CONCERNS`；**冻结已获负责人授权（2026-11-17 回复「好的」）**，本任务补齐 FREEZE_RECORD | `M4_S4_S2_S2_FREEZE_RECORD.md` 已创建 |

> 状态核对（M4-S4-S3-R1 校正后）：M4-S4-S2-S2 冻结**已授权且有留痕**（本任务补齐）；M4-S4-S1 独立验收已由本任务完成（ACCEPTED_WITH_CONCERNS），但**冻结未授权、不自行冻结**。此二者（S1 冻结、整体阶段关闭）均留待负责人复核。

---

## 三、各阶段验收证据及其证据等级

| 子阶段 | 证据 | 证据等级 |
|---|---|---|
| M4-S4-S1 发布层**设计** | `M4_S4_S1_CURRENT_RECOMMENDATIONS_DELIVERY_DESIGN.md`（R1/R2，含不可变归档冲突保护修复记录） | 设计文档（自证） |
| M4-S4-S1 发布层**实现** | `scripts/publish_m4_s3_current.py` 代码只读核对（详见 `M4-S4-S1-R1_INDEPENDENT_AUDIT.md`） | 代码证据（高） |
| M4-S4-S1 发布层**测试** | `test_m4_s4_s1_publish.py` 6 用例，**本次实测 6 passed** | 测试实测（高，本次运行） |
| M4-S4-S1 **独立验收** | `M4-S4-S1-R1_INDEPENDENT_AUDIT.md` = `ACCEPTED_WITH_CONCERNS` | 本任务独立审查（高） |
| M4-S4-S2-S0 | `M4_S4_S2_S0_READ_CONSUMPTION_AUDIT.md`，明确「仓库无真实发布产物」 | 调查文档（高） |
| M4-S4-S2-S1 | `M4_S4_S2_S1_READ_CONSUMPTION_DESIGN.md` R4 定稿；统计口径（§6.1/6.3）与生产端 `run_m4_s3_recommendations.py:131-133` 逐字一致 | 设计文档 + 代码交叉核对（高） |
| M4-S4-S2-S2 **实现/测试** | `read_m4_s3_current.py` + `test_m4_s4_s2_read_current.py`；**本次实测** `23 passed + 1 skipped` | 测试实测（高，本次运行） |
| M4-S4-S2-S2 **独立验收** | `M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md` = `ACCEPTED_WITH_CONCERNS`，含 F1/F2/F3 关注项 | 本会话独立审查（高） |
| M4-S4-S2-S2 **冻结** | `M4_S4_S2_S2_FREEZE_RECORD.md`（依据 2026-11-17 负责人冻结授权补齐） | 冻结记录（高） |

---

## 四、发布到只读消费的链路核对

链路：`M4-S3 推荐生成 → M4-S4-S1 发布归档 → M4-S4-S2 只读消费`

### 逐环节区分（三种能力/证据不混同）
| 环节 | 代码实现完成？ | 独立验收通过？ | 已有真实产物/验证？ |
|---|---|---|---|
| M4-S3 推荐生成 | ✅ | ✅（M4-S3 冻结） | ✅ **有真实 `run()` 产物**：`.m4_s3_s4_joint_validation_20261117/recommendations/` 下 32 行 CSV + manifest（`rebuild=PASS`、`status_counts={OUTSIDE_WINDOW:22, INCLUDED:10}`、`on_sale_subset_count=2`、`recommendable_rows=32`） |
| M4-S4-S1 发布归档 | ✅ 代码 + 6 用例 | ✅ R1 = `ACCEPTED_WITH_CONCERNS` | ❌ **`UNVERIFIED`（NOT_RUN）**：仓库无真实 `M4_S3_RUNS/`/`M4_S3_CURRENT/`/`current_run.json`；真实发布从未执行。现有均为 tmp 根经 `publish(root=tmp)` 接缝的 synthetic/测试产物，**不得视为真实交付** |
| M4-S4-S2 只读消费 | ✅ 代码 + 23 用例 + R1 验收 | ✅ R1 = `ACCEPTED_WITH_CONCERNS` | ❌ **`UNVERIFIED`（NOT_RUN）**：消费仅对 tmp 根 synthetic 归档测试，**从未对真实发布层归档/指针消费**（因无真实发布产物） |

### 结论
- **代码链路成立**：生成 → 发布（代码能力）→ 消费（代码能力）三环节在代码与单元测试层面连通，`read_current` 的指针/路径/对账逻辑针对发布器真实输出格式（`rel()` 相对路径、19 列 CSV、manifest 关键字段）已逐字核对一致。
- **真实发布与真实消费均 `UNVERIFIED`（NOT_RUN）**：M4-S3 真实 `run()` 产物存在；M4-S4-S1 真实发布产物不存在；M4-S4-S2 真实消费验证不存在。**其中「是否因未做真实端到端验证而需阻止阶段关闭」不自动认定**——应以原始阶段验收标准为准，由负责人决定是否需要另一次以工程根为输出目标的真实发布并据此真实消费。

---

## 五、已知限制和未解决事项

1. **S1 冻结未授权（保留）**：M4-S4-S1 已通过独立验收（`ACCEPTED_WITH_CONCERNS`），但本任务未授权 S1 冻结，无 S1 FREEZE_RECORD；是否冻结由负责人复核后决定。
2. **S2-S2 关注项 F1/F2/F3（已记录，非缺陷）**：F1（manifest 字段检查与错误优先级，LOW）、F2（`inputs_dir` 未执行存在性校验，LOW）、F3（读取顺序说明，INFO）均记录于 `M4-S4-S2-S2-R1_INDEPENDENT_AUDIT.md` §六，并已转入 `M4_S4_S2_S2_FREEZE_RECORD.md` 限制条目。**三项均为 LOW/INFO，不升级为代码缺陷、不新增阻断条件。**
3. **真实发布产物与真实消费验证 `UNVERIFIED`**：S2-S0 已明示仓库无真实发布产物；真实端到端消费未执行。是否需补齐由负责人按原始验收标准决定。
4. **符号链接测试环境跳过**（R1 §四）：`test_symlink_escape` 因 WinError 1314（无符号链接权限）跳过，为环境限制，不得描述为实际通过；旁证（`..` 出界同样走 `resolve()` 判定）已覆盖越界分支，非功能性缺陷。
5. **单发布者/串行并发约束**：已写入发布器 docstring 与实现报告 §七之二，属明确运行约束，无并发控制代码。

---

## 六、冻结对象及冻结边界

### 冻结边界遵守情况（只读核对，均未越界）
- **未改 Event Schema V1.1**、**未改 Frozen Core 7/7**、**未改 M4-S2、M4-S3**、**未改 adapters / 来源 Runtime / SQLite**：消费与发布脚本均仅 import/读取既有模块，未修改；实现报告与 R1 均确认零修改现有代码。✅
- **未增加 UI/API/排序/个性化/调度器/其他功能**：实现为薄只读入口 / 薄发布层，未引入。✅
- **未新增测试、未运行真实采集或发布、未做哈希/字节/行数核验、未自行修复问题**：本次收口及补正全部遵守。✅

### 冻结对象清单（M4-S4 相关）
- **M4-S4-S2-S2 已冻结**：冻结对象为 `scripts/read_m4_s3_current.py` 与 `chordin_event_crawler/tests/test_m4_s4_s2_read_current.py`（详见 `M4_S4_S2_S2_FREEZE_RECORD.md`）。该冻结范围不扩大，不包含发布器、推荐筛选规则、SQLite、Event Schema、Frozen Core、M4-S2/M4-S3、adapters/来源 Runtime，不含 UI/API/排序/个性化扩展。
- **M4-S4-S1 未冻结**（独立验收已通过，冻结留待负责人复核）。
- 完整已冻结链起点 **M4-S3**（实证样本存在）。

---

## 七、整体阶段结论

**`NOT_CLOSED — EVIDENCE_GAP`（保留，等待负责人复核）**

依 M4-S4-S3-R1 第 4 点保留本结论，直到 S1 独立验收完成并由负责人复核。

判定状态（M4-S4-S3-R1 补正后）：
1. **S1 独立验收缺口已闭合**：`M4-S4-S1-R1_INDEPENDENT_AUDIT.md` = `ACCEPTED_WITH_CONCERNS`（本任务交付）。S1 **冻结仍未授权**，由负责人复核决定。
2. **S2-S2 冻结留痕缺口已闭合**：冻结**已获负责人授权**（2026-11-17 回复「好的」），`M4_S4_S2_S2_FREEZE_RECORD.md` 已补齐。R1 验收结论如实为 `ACCEPTED_WITH_CONCERNS`（含 F1/F2/F3 关注项，非无关注项 PASS），未改写。
3. **真实发布→真实消费端到端 `UNVERIFIED`（NOT_RUN）**：明确区分 —— M4-S3 真实 `run()` 产物存在、M4-S4-S1 真实发布产物不存在、M4-S4-S2 真实消费验证不存在。但**不自动认定该缺口为阶段关闭的硬性阻断**；是否必须执行真实端到端验证，以原始阶段验收标准为准，由负责人决定。

**未决事项（交由负责人复核）：**
- 是否复核并接受 M4-S4-S1 独立验收结论，并决定是否进行 S1 冻结（本任务不自行冻结 S1）。
- 是否复核 M4-S4-S2-S2 冻结记录。
- 是否按原始阶段验收标准要求一次以工程根为输出目标的真实发布并据此真实消费，以闭合 `UNVERIFIED` 项。
- 以上复核完成后，本阶段是否可 `CLOSED` 由负责人最终决定。

> 本报告只记录与补正证据，未擅自宣布 S1 冻结、未擅自宣布整体阶段关闭。M4-S4-S3-R1 仅补齐既有授权对应的 S2-S2 冻结留痕，不扩大冻结范围。

---

按任务书停止条件：报告完成，立即停止。未创建下一阶段代码/任务，未修改 Notion，未自行宣布 M4-S4 整体关闭或 S1 冻结。等待负责人独立审查。
