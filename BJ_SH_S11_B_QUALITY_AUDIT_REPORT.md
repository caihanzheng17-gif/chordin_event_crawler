# BJ-SH-S11-B — 主推荐链运行质量与推荐结果只读审计报告

- 日期：2026-11-22
- 依据方案：`BJ_SH_S11_A_QUALITY_AUDIT_PLAN.md`（最新版，含 §3.5 推荐漏选补充）
- 性质：**全程只读**。未重新采集、未重建、未发布、未改任何源码/配置/数据库/历史交付，未新增接口或审计框架。
- 基线交付：delivery_id `20261122-200653-154955`，local_today `2026-11-22`
- 消费入口交叉核对：`scripts/read_m4_s3_current.py --root m4_s5_s1_root_sIVxcE` → **status=OK**，delivery 一致，counts：rows=39 / recommendable_rows=39 / on_sale_observed=7 / pipeline_on_sale=7。指针、manifest、CSV 三者一致。

---

## 1. 三集合实测（重点核实，非以预期替代实测）

| 集合 | 定义 | 实测 |
|---|---|---|
| **A. 推荐候选** | 全部 `is_recommendable=='1'` 行 | **39**（39/39 全为 `1`） |
| **B. 最终 INCLUDED** | `recommendation_status=='INCLUDED'` | **16** |
| **C. 被排除及其原因** | `recommendation_status != 'INCLUDED'` 的 23 行 + 排除依据 | **23**，全部 `OUTSIDE_WINDOW`（排除依据 = 状态 + 窗口边界断言，见 M1） |

关系：候选(39) ⊇ INCLUDED(16)，差集 = 23 = 全部窗外排除。**候选与 INCLUDED 之差中没有任何窗内含选项目（见 R3/M2）**。

---

## 2. 检查结果明细

### D1 数据完整性 —— 达标
六字段（event_date/event_time/city/venue/event_name/music_scope）+ data_status/source/event_id/latest_obs_id/recommendation_status/is_recommendable **39/39 全非空**，缺失=0。`latest_obs_id` 全 39 唯一（无重复键）。

### D2 ticket_price / ticket_status —— 达标（含已知源限制）
- ticket_status 分布：UNKNOWN=30（szyyt 24 / szso 6）、ON_SALE=9。
- ticket_price 缺失=6，**全部 szso**（源端无票价，§6.1 已确认）。szyyt/szso 合计 30 条 UNKNOWN = 源端无售票状态（§6.1/6.2）。
- 无异常可售状态混入（INCLUDED 中无 SOLD_OUT/NOT_ON_SALE/CLOSED，见 R2）。

### D3 source_url 有效性 —— 达标（含已知设计限制）
- source_url 为空=3，**全部北京音乐厅**（§6.3 设计上空 URL、不伪造）。其余 13 条 INCLUDED 的 URL 与 source 对应正确（szyyt performance page / szso infodetail / szshanghai showDetails / szbo piao 页面 / szso）。
- 无「声称有实无」虚标。

### D4 票价格式 —— 达标（记录格式异构，非异常）
39 行共 18 种非空票价串，全部为有效区间/档位，无 `¥0`、无负值、无空区间、无异常中文混入。格式异构如实记录：
- `¥99–399`（BMH，en-dash）、`¥180-1080`（SMH，hyphen）；
- `1080（VIP)、880、…元`（szyyt，中文档位）；
- `230.00/130.00/50.01`、`680.00/480.00/…/50.01`（szbo，两位小数，含真实最低档 `50.01` 元）。
以上为各源原始票价表达差异，非质量缺陷。

### C1 古典适配性（结构）—— 达标
39 行 `music_scope` 全 CLASSICAL、`data_status` 全 VERIFIED、`is_recommendable` 全 1。无 NON_CLASSICAL/MIXED 混入可推荐列。

### C2 古典适配性（INCLUDED 16 实据）—— 达标（含 1 项观察）
16 条 INCLUDED 逐一读 event_name（+可得的 performers/program）判 CLASSICAL 实据，全部为明确古典曲目/阵容：
探戈与爱、魔笛音乐会版歌剧、张楚晗音画钢琴、维瓦尔第×皮亚佐拉、海之交响、马魏家小提琴、莫扎特到拉赫玛尼诺夫 GSO、喜乐会莫扎特 270 周年、布鲁克纳的浪漫、扬·利谢茨基钢琴、醇享勃兰登堡、叶甫根尼·米哈伊洛夫钢琴新年、盛原勃拉姆斯晚期钢琴。
- **观察（非阻断）**：3 条北京音乐厅（张楚晗/马魏家/盛原）`program` 与 `performers` 均为空，其 CLASSICAL 判定仅依标题证据（标题明确古典）。已从 BMH 源 SQLite 只读证实：源端即投影 `program=None`、`performers=None`、`source_url=''`，属**真实源限制**（BMH 日历含标题/票价、无节目/阵容），非投影丢失。标题证据充分、无误入，故不作 FAIL（详见 §4 观察 1）。
- crossover 艺人名命中行（`330658f9d95dfe6d` 维瓦尔第×皮亚佐拉）判定 INCLUDED：在窗内、无跨界内容证据，符合 filter 产品规则（仅艺人名则保留），无误排。

### C3 经典旋律但保守降级（召回保守）—— 达标（按已知限制如实记录）
本 CSV 仅收推荐行（39 全 VERIFIED+CLASSICAL），故无法在本 CSV 内直接量化「非推荐行被保守降级」（NEEDS_CHECK/MIXED）情形；该情形属 S8-C 已记录的召回保守观察（SMH 3 场钢琴独奏置 MIXED、12-27 国乐为 classifier 盲区，§6.5），本报告仅复述、不重复包装为新问题。

### R1 推荐资格（INCLUDED）—— 达标
16 条 INCLUDED **全部**满足 `VERIFIED AND CLASSICAL AND rec=1 AND 窗内([2026-11-22, 2026-12-22] 闭区间)`。违规=0。

### R2 应排除却入选 —— 达标（无错误准入）
- INCLUDED 中 ticket_status 无 SOLD_OUT/NOT_ON_SALE/CLOSED 异常不可售；UNKNOWN 9 / ON_SALE 7。
- 3 条 BMH program 为空但仍推荐：属标题证据充分 + 源无节目 + ON_SALE 真实票价，判定为**合理推荐**而非错误准入（观察 1，仅记录不修复）。

### R3 符合条件却被排除 —— 达标（无漏排）
对全部 39 行反查：**非 INCLUDED 的 23 行中没有任何一条 id_date 在窗内**。即候选−INCLUDED 全为窗外，不存在「符合资格却未 INCLUDED」的候选级漏排。

### R4 OUTSIDE_WINDOW 判定 —— 达标
OUTSIDE_WINDOW=23，逐条断言 event_date **全部**在窗口外（日期从 2026-11-06 至 2027-07-09，无一条落在 11-22~12-22 内）。含 §6.6 已记录的两场 12-31 SMH（窗内却为 OW 系设计行为）。无错排窗外。

### S1 来源构成 —— 达标
| source | 可推荐 | INCLUDED | price 缺 | url 缺 |
|---|---|---|---|---|
| szyyt | 24 | 6 | 0 | 0 |
| szso | 6 | 3 | 6 | 0 |
| 上海音乐厅 | 4 | 2 | 0 | 0 |
| 北京音乐厅 | 3 | 3 | 0 | 3 |
| szbo | 2 | 2 | 0 | 0 |
| **合计** | **39** | **16** | 6 | 3 |

meet-in-shanghai（LeYou）在 39 行中**无任何可推荐行 = 0**（§6.4 已知，DISCOVERY-only 真实结论）。

### S2 已知限制如实呈现 —— 达标
szso 无票价/UNKNOWN ✓、szyyt UNKNOWN ✓、BMH source_url 空 ✓、LeYou 0 可推荐 ✓，均在 CSV 中如实外化，无虚标。

### S3 真实缺失 vs 采集能力 —— 达标
- szso 无票价/URL = **真实源限制**（只读 SQLite 证实源端无票价字段）。
- szyyt/szso ticket_status=UNKNOWN = **源端无售票状态暴露**（真实限制）。
- SMH `--start 660` 完整覆盖未证实 = **采集边界**（S8-B/S8-C 已记录，本报告仅复述，不新增、不处理）。

### M1 排除原因可追溯 —— 达标
23 条被排除行均按 `recommendation_status=OUTSIDE_WINDOW` 分组，其排除原因 = 状态本身 + 窗口边界断言（event_date 全在窗外，见 R4）。**注意**：本交付 23 条非 INCLUDED 行的 `review_reason` 均为空（filter 对窗口排除不写 reason，属设计行为），排除依据以窗口断言为准而非 reason 列——已如实记录，不误读为「无原因排除」。

### M2 是否有窗内漏选 —— 达标（无）
对 39 行交叉 `recommendation_status` vs 窗口断言：**窗内且非 INCLUDED 的行数 = 0**。不存在「符合推荐资格却未进入 INCLUDED」的候选行。

### M3 排除是否错误 / 异常遗漏 —— 达标（无）
M2 无非候选行疑似漏选，故无「错误排除 / 异常遗漏」待核对象；23 条窗外排除均正确。

### M4 跨来源补漏旁证 —— 适用性受限，如实标记
M2 未发现疑似漏选，故 M4 跨来源旁证**无对象可核**，标记为「N/A（无疑似漏选触发）」。另 Phase1 NDJSON 未知 reason 为已知限制，如需对个别事件做旁证将按 `incomplete` 如实标记——本次未触发。

---

## 3. 问题清单

**FAIL 级问题：无。** 未发现错误准入、错排窗外、重复 (source,event_id)、字段数值异常（非已知源限制）、来源虚标、候选级漏选。

**需要记录的观察（非阻断，仅记录不修复）：**
- **观察 1**：3 条北京音乐厅 INCLUDED（event_id `f0593a0a0d22d76d` / `5afc121c5f5350fe` / `ff6f2b1227e49a94`）`program` 与 `performers` 均空，CLASSICAL 依标题证据成立。经源 SQLite 证实为**真实源限制**（源无节目/阵容），§6.3 未明列此项，建议知悉并在后续源描述中一并呈现。
- **观察 2**：票价格式跨源异构（en-dash/hyphen/中文档位/szbo 两位小数含 `50.01` 档）——表达差异，非缺陷。
- **观察 3**：全部 39 行中 30 行 `ticket_status=UNKNOWN`（szso/szyyt 源端无状态），为已确认源限制（§6.1/6.2）外化，非新问题。

---

## 4. 已知限制呈现（如实反映，不重复包装）

1. szso：6 条无票价、6 条 ticket_status=UNKNOWN（源端无票价/无购票 URL）。
2. szyyt：24 条 ticket_status=UNKNOWN（源端无售票状态）。
3. 北京音乐厅：3 条 source_url 为空（设计空 URL），且（新呈现，见观察 1）3 条 program/performers 为空。
4. meet-in-shanghai（LeYou）：0 可推荐（DISCOVERY-only）。
5. SMH：`--start 660` 完整覆盖未证实；3 场钢琴独奏 MIXED 边界；12-27 国乐 classifier 盲区。
6. 12-31 两场 SMH：窗内为 OUTSIDE_WINDOW（设计行为）。

---

## 5. 统计口径

- 总推荐行：`manifest.counts.recommendable_rows` == CSV 行数 == **39**。
- INCLUDED：`manifest.status_counts.INCLUDED`（=16）== CSV `recommendation_status=='INCLUDED'` == **16**。
- 排除：39 − 16 = **23**，全部 `OUTSIDE_WINDOW`（`manifest.status_counts.OUTSIDE_WINDOW`）。
- on_sale 子集：INCLUDED&saleable == `on_sale_subset_count` == **7**（实测：szbo 魔笛 + 张楚晗、北京音乐厅 张楚晗/马魏家/盛原、上海音乐厅 维瓦尔第×皮亚佐拉 + 米哈伊洛夫 等 7 条）。
- 三集合关系：候选(39) ⊇ INCLUDED(16)，差集(23) 全窗外、无可追溯性缺口、无窗内漏选。

---

## 6. 最终判定：**PASS_WITH_CONCERNS**

- 主体全部达标：D1-D4 / C1-C3 / R1-R4 / S1-S3 / M1-M4 实测通过，无错误准入、无错排窗外、无候选级漏选、无来源虚标、无重复键。
- 未出现 FAIL 类问题；任何观察（尤其 BMH program/performers 空）均为**非阻断、可归因为真实源限制/表达差异**的已知限制，按 §5 归入 PASS_WITH_CONCERNS，如实列出、不自行修复。
- 消费入口交叉核对 status=OK，三个集合数字全部为实测而非预期代入。

**审计结论：主推荐链质量与推荐结果符合方案判定标准（PASS_WITH_CONCERNS）。** 无需要在执行阶段修复的项；唯一向前传递的建议性观察为 BMH 源节目/阵容缺失应随源描述一并呈现（观察 1）。

---

## 7. 停止条件

本报告完成后立即停止。不启动 S11-C 或其它阶段；等待 ChatGPT 独立审阅。
