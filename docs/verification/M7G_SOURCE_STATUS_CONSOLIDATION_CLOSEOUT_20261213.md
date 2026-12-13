# M7-G 来源验证阶段收尾与状态统一（只读文档修订）

- 日期：2026-12-13
- 性质：**状态统一整理（只读）**。不开展新来源调查、不增加 Adapter、不运行正式 M4、不修改输入/指针、不提交 Git、不更新 Notion、不清理。
- 范围：仅对**既有状态矩阵** `docs/sources/SOURCE_TRUST_MATRIX.md` 做与当前真实交付一致的修订；三份验证报告（GZDJY/CPO/NJSJY）作为详细证据保留，不复制到矩阵。
- 指针：`current_run` 保持 `20261213-090118-704470`（未切换）。

---

## 一、M7-G 阶段关闭状态总览

完成技术验证后，仓库内来源状态现已可明确回答四问：

| 问题 | GZDJY | CPO | NJSJY |
|---|---|---|---|
| 已验证且具备接入条件？ | **是**（待正式接入） | 否（维持观察） | 否（维持观察） |
| 有真实增量但当前无法进推荐链？ | 6 条 CLASSICAL+VERIFIED 未覆盖场次 | 13 未来全缺 start_time（0 可推荐） | 18 未来/10 CLASSICAL（0 可推荐） |
| 阻塞类型？ | 无（技术验证通过）；仅差正式接入执行 | **源端事实问题**（官方未公布钟点） | **接口可达性问题**（钟点在购票层但被鉴权门禁，无逆向通道） |
| 重新评估触发？ | Owner 批准正式接入执行 | 官方公布逐场钟点 | 官方提供非逆向钟点来源，或产品另批准技术路线 |

| 来源 | 最终状态 |
|---|---|
| **GZDJY** | **待正式接入**：分页已修复、完整目录验证通过（15 节目/34 场/6 CLASSICAL+VERIFIED）、ticket UNKNOWN；尚未进正式输入 |
| **CPO** | **维持观察**：19 卡/14 逐场页/13 未来全缺 start_time（源端未公布钟点）；北京保利/中山公园音乐堂独立场馆价值 |
| **NJSJY** | **维持观察**：18 未来/10 CLASSICAL；发现层无钟点、购票层有钟点但接口门禁不可取（无逆向通道） |
| TJYY8 | **已正式交付**（状态已修正，不再标"未交付"） |
| HK Phil | **已正式输入**（保留 ACTIVE，未改） |

---

## 二、变更清单（仅 `docs/sources/SOURCE_TRUST_MATRIX.md`）

| # | 位置 | 修改前 | 修改后 |
|---|---|---|---|
| 1 | §1b「最新正式 M4」 | `delivery_id: 20261210-145414-247553`（标"最新"） | 标注为「香港阶段当时最新」；补注当前最新 = `20261213-090118-704470`（M7-F） |
| 2 | §1b LCSD 行「（最新正式）」 | （最新正式） | （香港阶段当时最新） |
| 3 | R1-E tjyy8 登记标题 | 【已实施，未正式交付】 | 【已正式交付】 |
| 4 | R1-E tjyy8 登记正文 | "未进入任何正式交付 input、未发布" | 更正：自 `20261209-225954-000948` 起进入正式 M4；当前 delivery 输入含 `tjyy8-ee2a2536`（43 事件），CSV 7 条 CLASSICAL+VERIFIED 可推荐；旧描述标过期 |
| 5 | R1-E 状态 | — | （已正式交付，见上） |
| 6 | njsjy 矩阵行 | `— (恒 NEEDS_CHECK: no start_time)`、发现层简短说明 | `— (维持观察…)`；time 列补「发现层无钟点；购票层 eventStartTime/showTime 存在但接口门禁不可取」 |
| 7 | R1-B njsjy 登记 | 【实现，未正式交付】+ 早期"仅发现层证据"表述 | 【维持观察】+ M7-G 根因判定（发现层无钟点=源端事实；购票接口探针空 body/302=门禁，无逆向通道）+ 详细报告路径 |
| 8 | CPO 矩阵行 | capacity 表 programme (season)/Detail NO/time ✓ | 升级为「season 卡+逐场 col1701 / 官方未公布钟点 / 维持观察」 |
| 9 | §2 CPO season gap | "programme Discovery only，VERIFIED 需 full date+time" | 「维持观察（M7-G 复核）：19 卡+14 逐场页、13 未来全缺 start_time、独立场馆价值、触发条件」+ 报告路径 |
| 10 | 新增 GZDJY 矩阵行 | 无（矩阵无 GZDJY 行） | 新增 `广州大剧院 gzdjy` 行（searchV5 PageSize=5、完整目录 6 CLASSICAL+VERIFIED、待正式接入） |
| 11 | 新增 GZDJY 登记块 | 无 | 「待正式接入」登记：分页根因/修复/PageSize=5、15/34/6、ticket UNKNOWN、未进正式输入、正式接入须走完整目录（非"音乐会"栏目预筛选）+ 双报告路径 |

**未改动**：HK Phil 状态（已 ACTIVE/正式输入，保留）；GZDJY/CPO/NJSJY 能力列中与真实验证一致的列；其余 point-in-time 交付/审计报告（R1_F、HK_LCSD_FORMAL_PUBLISH、CHORDINS_PHASE_CLOSEOUT 等）作为历史记录保留不重写；未删除任何有历史价值结论。

---

## 三、M7-G 最终状态

**技术验证完成，来源结论已明确：GZDJY 待正式接入，CPO/NJSJY 维持观察。**

- 各来源状态均已与当前真实交付 `20261213-090118-704470` 对齐（矩阵内无过期"未交付"/"最新旧 id"残留）。
- 详细证据仍保留在三份独立验证报告中（未复制到矩阵）：
  - GZDJY：`M7G_GZDJY_PAGINATION_FIX_AND_LIVE_VALIDATION_20261213.md`
  - CPO：`M7G_CPO_REAL_EVENT_INCREMENTAL_VALUE_REVIEW_20261213.md`
  - NJSJY：`M7G_NJSJY_START_TIME_ROOTCAUSE_REVIEW_20261213.md`

---

## 四、边界遵守确认

- [x] 未正式接入 GZDJY；未改 M4 输入；未运行正式 M4；未改 current_run（仍 `20261213-090118-704470`）。
- [x] 仅改 `docs/sources/SOURCE_TRUST_MATRIX.md`（现有对应文档，未新建重复矩阵/日志）。
- [x] 未提交/推送 Git（工作树 tracked 改动 = GZDJY Phase-3 已授权修复 + 本矩阵修订）；未更新 Notion；未清理临时验证目录。
- [x] 未修改 Frozen Core / 分类 / 推荐逻辑 / 任何 Adapter。

---

## 五、停止点

文档修订与状态统一已完成，变更清单见上。本任务为只读整理，不涉及正式接入或交付。已完成并停止，等待 Owner Review。
