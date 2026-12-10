# M3-S4-S1 — 三来源 Runtime 阶段总结与正式收口

**任务性质：** 只读阶段收口（M3 多源 Runtime 全阶段正式收口）
**日期：** 2026-11-14
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**交付物：** 本报告（唯一新增文件）。**未修改任何代码 / 冻结记录 / M2 设计 / Event Schema / Frozen Core / 三个 adapter / 既有测试；未启动第 4 来源；未抽取共享 helper；未补造测试结果或完成日期；未做哈希 / 字节数 / 行数核验；未增冗余防御。**

---

## 1. 调查范围与证据依据（只读核对）

本收口只读核对以下既有证据（均为各阶段实际产出，非本次重跑/重造）：

| 阶段 | 文档 | 类型 |
|---|---|---|
| M1 | `M1_MULTI_SOURCE_RUNTIME_ADAPTABILITY_READONLY.md` | 多源可适配性只读评估 |
| M2 | `M2_MULTI_SOURCE_RUNTIME_DESIGN.md`、`M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`（2026-11-13 冻结） | 最小统一设计 + 冻结 |
| M3-S0 | `M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md`、`M3_S0_R1_REVIEW_EVIDENCE.md` | SZSO 准备 + 设计期独立证据 |
| M3-S1 | `M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md`、`M3_S1_SZSO_RUNTIME_INDEPENDENT_REVIEW.md`（R2）、`M3_S1_R3_SZSO_RUNTIME_REGRESSION_REPORT.md`（R3） | SZSO 实施/冻结/独立复核/回归 |
| M3-S2 | `M3_S2_S0/S1/S2/S3_LEYOU_*.md`（含 `M3_S2_S3_LEYOU_RUNTIME_INDEPENDENT_REVIEW.md`） | 乐游上海调查/设计/实施/独立复核 + 冻结 |
| M3-S3 | `M3_S3_S0_SZBO_*READONLY_INVESTIGATION_AND_DESIGN.md`、`M3_S3_S1_SZBO_RUNTIME_IMPLEMENTATION_REPORT.md`、`M3_S3_S1_SZBO_RUNTIME_INDEPENDENT_REVIEW.md`、`M3_S3_S1_SZBO_RUNTIME_FREEZE_RECORD.md` | SZBO 调查/实施/独立复核/冻结候选 |
| M3-ARCH | `M3_MULTI_SOURCE_RUNTIME_STAGE_REVIEW.md`（R1，PASS_WITH_CONCERNS） | 阶段性架构复核 |
| M3-S4 | `M3_S4_S0_THREE_SOURCE_RUNTIME_CROSS_REVIEW.md`（方案 A 决策） | 三来源横向复核（上一阶段） |

**证据分级纪律：** 下文的「已验证」= 有代码实现 + 真实 E2E 断言 + 阶段报告记录；「设计约定」= M2/阶段设计文档规定但未全部实测；「非阻断关注点」= 记录但未消除；「未完成事项」= 明确缺口。**任何未实际执行的测试结果不被当作已完成。**

---

## 2. 核心架构（M2 冻结设计，贯穿三来源）

M2 于 2026-11-13 冻结，是全部三来源 Runtime 的统一依据，未被任何来源破坏：

- **audit 四元组 outcome**：`{ok_with_output, ok_zero, partial_failure, full_failure}`（pipeline.audit_log）。
- **三状态收尾**（State A/B/C）：A=crawl 在任意 append 前失败→`full_failure`；B=append 任意失败（含首次）→**必须 `abort_close`**→incomplete→query_eligible=0；C=正常→按实际输出数量 `finish`。
- **来源级状态位**：discovery（COMPLETE/PARTIAL/FAILED/UNKNOWN）、detail（DISCOVERY_ONLY/UNKNOWN/FULL/DEGRADED）、event_build（OK/PARTIAL_FAILURE/FAILED）——**由各来源/适配层侧本地判定，不抽全局分类器**。
- **query_eligible**：`=1 ⇔ audit_status==complete 且 corrupted_lines==0`（冻结 `sqlite_store._insert_crawl_run`），仅为日志/投影资格，**非运行成功、非可推荐性**。
- **复用冻结底层**：`pipeline.audit_log` / `pipeline.sqlite_store` / Event Schema V1.1 / Frozen Core 7 文件——三来源均只在其上写薄胶水，无旁路。
- **不设抽象层**（M2 R2-4）：`run_source` 不实现为公共函数；各来源独立入口、独立冻结。

**已验证跨三来源成立：** outcome 映射、三状态收尾、query_eligible 语义、append 失败必 `abort_close`、rebuild 复用冻结链。

**构造失败 → full_failure：三来源代码路径均符合 M2 语义，代码审查未发现映射偏差；但纯 Event Build / validate 失败场景尚未在三来源中分别由独立 E2E 命中，不列为跨三来源实测结论（见 G2）。**

---

## 3. 三来源实现状态、测试证据与冻结范围

### 3.1 SZSO（深圳交响乐团）——第一个 Runtime

| 项 | 状态 |
|---|---|
| 实现 | ✅ `scripts/run_szso.py`（Route A：discovery 恒 `UNKNOWN`；event_build 只 OK/FAILED） |
| 测试 | ✅ E2E 11 个（T1/T2/T3/T4/T5/T5b/T8/T8b/T9b/T9/T10） |
| 独立复核 | ✅ M3-S1-R2 `PASS_WITH_CONCERNS`（C1 关闭；C-2/C-3 非阻断） |
| 回归 | ✅ M3-S1-R3 重跑 11/11 通过（R2 版本，State A/B 边界实断） |
| 冻结范围 | ✅ 仅 `run_szso.py` + `test_m3_szso_runtime_e2e.py` |
| 状态 | **FROZEN** |

### 3.2 乐游上海（Meet in Shanghai）——第二个 Runtime

| 项 | 状态 |
|---|---|
| 实现 | ✅ `scripts/run_leyou_shanghai.py`（权威 `data.pages` → 真 COMPLETE/PARTIAL/FAILED；Detail 四态经 Route-X wrapper；`partial_failure` 仅 discovery=PARTIAL 时） |
| 测试 | ✅ E2E 10 个（scenarios 1–10） |
| 独立复核 | ✅ M3-S2-S3 `PASS_WITH_CONCERNS` |
| 冻结范围 | ✅ 仅 `run_leyou_shanghai.py` + `test_m3_leyou_runtime_e2e.py` |
| 状态 | **FROZEN** |

### 3.3 SZBO（深圳滨海艺术中心）——第三个 Runtime

| 项 | 状态 |
|---|---|
| 实现 | ✅ `scripts/run_szbo.py`（3× POST JSON ASMX；discovery 恒 `UNKNOWN`；Detail 经 Route-X price wrapper；event_build 只 OK/FAILED；source_key 不输出） |
| 测试 | ✅ E2E 12 个（E1–E9d）；adapter 15 | 
| 独立复核 | ✅ M3-S3-S1 独立复核 `PASS_WITH_CONCERNS`；**发现并修复 1 真实缺陷 D-1**（畸形 price body 未计 failure→静默 UNKNOWN；改为→DEGRADED，E9d 钉死） |
| 冻结范围 | ✅ 仅 `run_szbo.py` + `test_m3_szbo_runtime_e2e.py` + S0 设计修正 + 实施/复核报告 |
| 状态 | **FREEZE CANDIDATE**（本阶段复核通过、D-1 已修复；**待负责人集中验收后定 FROZEN**） |

### 3.4 本会话实际执行的回归（真实命令 + 真实结果）

```
pytest chordin_event_crawler/tests/test_m3_szbo_runtime_e2e.py -v          # 12 passed
pytest chordin_event_crawler/tests/test_szbo_adapter.py -q                 # 15 passed
pytest test_m3_szbo + test_m3_szso + test_m3_leyou + test_szbo_adapter -q  # 48 passed
pytest -q                                                                  # 1264 passed / 3 failed / 1 skipped
```
- 全量 3 failed 均为**既有 `test_v18_*` CLI 子进程 GBK `UnicodeDecodeError`**（环境性，非 M3 引入，未触碰本次改动文件）；1 skipped 为既有。
- 本 M3-S3-S1 阶段相对基线净增 pass（E9d），无新增失败/回归。

---

## 4. 来源差异（三来源是三个不同技术形态）

| 维度 | SZSO | 乐游 | SZBO |
|---|---|---|---|
| 传输 | SSR-HTML，crawl(list→detail) | 公开 JSON（两段式，无 crawl） | 3× POST JSON ASMX |
| Discovery | 内吞 3 类终止 → 恒 UNKNOWN | 权威 `data.pages` → 真 COMPLETE/PARTIAL/FAILED | 月历 `_MONTH_HORIZON=10` 不可观测完整 → 恒 UNKNOWN |
| 逐条隔离 | 无（任一失败整体抛→full_failure） | 无（同理） | **fetch 层有**（session 抛→跳过、price 抛→降级），但**无 build 层隔离** |
| Detail | 无（NOT_APPLICABLE） | 可选桥四态（Route-X） | 可选 prices 增强三态（Route-X） |
| partial_failure | 恒不产 | PARTIAL→`partial_failure` | 恒不产 |
| 离线注入 | `--offline` fixture HTML | 测试 monkeypatch 模块全局 | `--offline` fixture JSON（3 seam） |

**关键结论：** 三来源是三个独立技术形态，来源级状态位（discovery / detail / outcome 选择 / 隔离语义）存在**真实语义差异**，必须留在各来源入口，不得全局统一。

---

## 5. 遗留问题（非阻塞关注点，不阻断收口）

| # | 关注点 | 来源 | 性质 |
|---|---|---|---|
| G1 | State A `page_errors=1`（SZBO/SZSO 无「页」，微高估） | SZBO/SZSO | 非阻塞，继承 SZSO C-2 |
| G2 | 纯 `_build_from`/validate（build）失败未独立 E2E 命中（E4-State A 经畸形 calendar 注入验证的是 crawl 传播边界，非纯 build 异常） | SZBO（及 SZSO/乐游同源 C-3） | 非阻塞 |
| G3 | 乐游 UNKNOWN 实现不可达；在线 page-1 二次请求 | 乐游 | 非阻塞，随冻结保留（C2） |
| G4 | 全量 3 项 `test_v18_*` GBK CLI 失败 | 全量 | 环境性，非 M3 |
| G5 | **LeYou 测试证据缺口**（代码已实现）：ok_zero / 首次-append State B / rebuild 失败，三项 E2E 无专属测试 | 乐游 | test-coverage 缺口，非缺陷（M3-S4-S0 §5.1） |
| G6 | SZBO 冻结候选尚未经负责人集中验收（FROZEN 未定） | SZBO | **未完成事项**（见 §6） |

---

## 6. 未完成事项（明确列出，不视为已完成）

1. **SZBO 冻结定案**：M3-S3-S1 目前为 **FREEZE CANDIDATE**，仍需**负责人集中验收**后定 FROZEN（本收口不越权代定）。
2. **（可选，非本次要求）** G5 三项 LeYou E2E coverage 缺口，若负责人认为值得，在各自来源附加轮补齐——**本阶段明确不做**。
3. **第 4 来源**：**不启动**；M3 阶段到此收口。

---

## 7. 架构决策（M3 全阶段确立）

### 7.1 最终决策：不抽取共享 helper（方案 A）——正式定案

**决策沿革（如实记录）：**
- **M3-ARCH-R1**（两源时）曾建议「随第三来源接入时一并抽一个窄『审计收尾尾段』helper」。
- **M3-S4-S0**（三源已接、逐一读码后）**复核决定：方案 A，不抽取**。本收口**采纳 M3-S4-S0 为最终决策**。

**理由（M3-S4-S0 §8/§9，本收口确认）：**
1. 真正三份**逐字一致**的仅「append loop（5 行）+ rebuild 块（~15 行）」≈20 行，且都是对**已冻结 `pipeline.audit_log`/`sqlite_store` 底层原语**的薄胶水。
2. State A/B/C 收尾**仅 SZSO≈SZBO 一致**；乐游因 `partial_failure` outcome、分段 `except`（`DiscoveryFailed`/`events is None`）、detail 四态而在结构/语义上独立——**没有任何收尾 helper 能无参数化地同时服务三者**。
3. 抽取需参数化 outcome 决策 / 事件集合 / TERMINATION 文案 / 可观测字段 → 把薄胶水变成带参数策略的框架，**违背 M2 R2-4「不设抽象层」**。
4. **真正的共享已在冻结底层**（`audit_log` / `sqlite_store`）；`run_*.py` 只负责把来源数据喂给它们，本就不该抽象。
5. 冻结隔离价值 > 行数减少；每来源独立 `main()` + 独立冻结记录保持清晰。

**结论：正式定案为「不抽取共享 helper」**，覆盖并取代 M3-ARCH-R1 的抽 helper 建议。除非未来出现第 4 份逐字相同且来源特有语义仍能参数化的证据，否则不再提取。

### 7.2 其他架构决策（全阶段）

- **不修改 M2 冻结设计**（M3-ARCH-R1 §6.1 确认，三源接入后仍成立）。
- **M2 核心抽象跨来源成立**：audit 四元组、三状态收尾、query_eligible 三源一致且实测；构造失败→full_failure 三来源代码路径均符合 M2 语义（纯 Event Build / validate 失败尚未由独立 E2E 命中，不列为实测，见 G2）。
- **来源级状态位必须来源侧本地判定**，不抽全局分类器（discovery/detail/outcome 选择互补分布，证明不可全局化）。
- **不设通用 run_source 框架 / 插件系统 / 调度器 / 配置中心**（M2 R2-4）。

---

## 8. 阶段最终结论（回答核心问题）

| 问题 | 结论 |
|---|---|
| **三个来源实现状态** | SZSO/乐游 **FROZEN**；SZBO **FREEZE CANDIDATE（待负责人验收）** |
| **三来源是否验证了 M2 抽象** | ✅ 是，跨三技术形态成立（SSR-HTML / JSON / ASMX） |
| **是否抽共享 helper** | **不抽（方案 A，正式定案）** |
| **是否有未决阻塞** | 无 BLOCKED；仅非阻塞关注点（G1–G5）与未完成事项（G6 验收、G5 可选补齐） |
| **M3 架构是否成立** | **成立（PASS_WITH_CONCERNS，可收口）** |

**M3 阶段最终结论：** 多源 Runtime 架构经三来源（SZSO、乐游上海、SZBO，三个技术形态）实际验证成立；统一由 M2 冻结设计约束，无冻结边界破坏、无过度抽象；**正式定案不抽取共享 helper**；遗留问题全部为非阻塞关注点 + 明确未完成项，无阻塞。**M3 多源接入阶段到此收口。**

---

## 9. 后续工作边界（M3 收口后）

1. **待办**：负责人对 SZBO 冻结候选（M3-S3-S1）做集中验收 → 定 FROZEN。
2. **可选（非本次要求）**：若负责人决定补齐 G5（乐游三项 E2E 缺口），在乐游来源附加轮单独进行。
3. **明确不做**：不启动第 4 来源；不抽取共享 helper；不改 M2/冻结记录/Event Schema/Frozen Core/adapter；不做哈希/字节/行数核验；不补造测试或完成日期；不增冗余防御。
4. 若未来出现第 N+1 来源且有值得重新评估的重复证据，再提交新一轮跨源论证（本轮明确不预抽）。

**合规声明：** 本阶段仅新增本收口文档，未修改任何代码 / 冻结记录 / M2 设计 / Event Schema / Frozen Core / 三个 adapter / 既有测试；未访问网络；未覆盖或重建持久数据；未启动第 4 来源；未抽取共享 helper；未补造测试结果或完成日期；未做哈希 / 字节数 / 行数核验。报告中所有测试结果均为既有时点真实执行证据（各阶段报告 + 本会话 M3-S3-S1 实际回归）。完成本报告后停止，等待独立验收。
