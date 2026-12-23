# M7_BMH_RECAPTURE_LATEST_BASELINE_DELTA_REVIEW

**任务类型**：只读增量核对（BMH 隔离重采集 `c165c5a8` vs 最新正式交付基线）
**执行者**：DP
**基准日期**：2026-12-04
**最新正式基线**：`20261204-161151-474484`

---

## 结论：`INCREMENTAL_VALUE_REMAINS`

最新正式基线 `20261204-161151-474484` **仍未包含** 重采集 `c165c5a8` 提供的关键信息（BMH `source_url` 仍全空），因此重采集仍构成有效增量。
**建议下一步正式 re-delivery（合并保留旧批 + 新批 latest-wins），但需预期真实增量比旧报告收窄：主要是 source_url 修复 + 1 条窗口内可购卡片 + 1 条窗外新事件，并会引入 1 条跨源展示重复（12-10 Echo Trio）。**

> 关键限定：旧报告 `M7_BEIJING_MUSIC_HALL_FORMAL_RECAPTURE_PREPARATION.md` 基于较旧基线与**模拟 today=2026-11-27** 计算，其窗口/计数结论不能直接沿用。以下全部在 **today=2026-12-04（最新基线 live today）** 下重算。

---

## 1. 统计口径

- **唯一比较基准**：最新正式基线 `20261204-161151-474484`（`local_today=2026-12-04`，window 30 天 → INCLUDED 窗口 = 2026-12-04 ～ 2027-01-03）。
- **重采集批次**：`._m7_bmh_recapture_prep/recapture_audit/_____-c165c5a8fee54bd994b124ecbfc04d65.ndjson`（run_id `c165c5a8fee54bd994b124ecbfc04d65`，9 条 event 观测）。
- **重演方法**：复用共享 `sqlite_store.rebuild` + `run_m4_s3_recommendations.run(inputs, out, date(2026,12,4))`，对两套 input 配置分别重建并比较投影：
  - **A. 基线投影**（12 条原始 input，含旧 BMH `f8893688`）；
  - **B. 合并投影**（12 条原始 input + 追加重采集 `c165c5a8`，latest-wins）——与旧报告"保留旧批+新批 latest-wins"的合并策略一致。
- **概念区分**：observation（观测）→ projected event（投影）→ recommendable（可推荐，is_recommendable=1）→ INCLUDED（窗口内）。

**自检**：基线投影重演输出（12 runs / 638 obs / 578 proj / 102 rec / INCLUDED 53 / OW 49 / on_sale 14）与最新基线 manifest **逐项完全一致**，证明以下增量核对基于交付实际投影，非旧基线或隔离结果混入。

---

## 2. 基线现状核对（重采集尚未交付）

**最新正式基线 `20261204-161151-474484` 的 BMH 输入仍是旧采集 `f8893688`（非 `c165c5a8`）。** 佐证：基线 manifest 中 `source=北京音乐厅` 的 path 指向 `...inputs/_____-f8893688e4b8419f8efed614cb75a6cb.ndjson`，不含 c165。

基线 BMH 投影 **7 事件，source_url 全空（7/7 为空 `''`）**，ticket 全 ON_SALE：

| event_id | 日期 | 可推荐 | source_url | ticket |
|---|---|---|---|---|
| f0593a0a0d22d76d | 11-22 | 1（OW 过去） | 空 | ON_SALE |
| 5afc121c5f5350fe | 11-28 | 1（OW 过去） | 空 | ON_SALE |
| 3cff43132115b92e | 12-18 | 0（NEEDS_CHECK） | 空 | ON_SALE |
| **ff6f2b1227e49a94** | **12-19** | **1（INCLUDED）** | **空** | ON_SALE |
| b02e98fcad004229 | 12-26 | 0（NEEDS_CHECK） | 空 | ON_SALE |
| 0657d77ad1d46068 | 12-31 | 0（NEEDS_CHECK） | 空 | ON_SALE |
| 81e69f3fcae92663 | 12-31 | 0（NEEDS_CHECK） | 空 | ON_SALE |

> 逐问题回答（§ 一.2 / 一.3）：
> - **最新基线是否已包含重采集信息？→ 否。** 基线仍是旧批 `f8893688`，7/7 source_url 为空。
> - **BMH source_url 为空问题是否仍存在？→ 是。** 当前基线 BMH 全空，含窗口内可购项 `ff6f2b12`（12-19，ON_SALE，¥99–499）也没有链接。
> - **`ff6f2b12` 的 source_url 修复是否仍构成有效增量？→ 是。** 基线中为空，重采集提供真实逐场链接（见 §4）。

---

## 3. 重采集批次 `c165c5a8` 内容

批次内 9 条 event 观测：9 个不同 `event_id`、9 个不同 `obs_id`、单一 `run_id`（与文件名一致）、**无内部重复**、9/9 均有真实 `source_url`、无历史过去场次。

| seq | event_id | 日期 | 可推荐 | 相对基线 | source_url |
|---|---|---|---|---|---|
| 0 | 082468e8df3e73e9 | 12-10 | 1 | **仅新** | 有 |
| 1 | 3cff43132115b92e | 12-18 | 0 | 共享 | 有 |
| 2 | ff6f2b1227e49a94 | 12-19 | 1 | 共享 | 有 |
| 3 | b02e98fcad004229 | 12-26 | 0 | 共享 | 有 |
| 4 | 81e69f3fcae92663 | 12-31 | 0 | 共享 | 有 |
| 5 | 0657d77ad1d46068 | 12-31 | 0 | 共享 | 有 |
| 6 | 95d73cd73e48bd6e | 01-01 | 0（NEEDS_CHECK） | **仅新** | 有 |
| 7 | a7e2bee5cf547fe3 | 01-02 | 0（NEEDS_CHECK） | **仅新** | 有 |
| 8 | 12d74b24929c63ab | 01-08 | 1 | **仅新** | 有 |

> **任务简报的 event_id 清单与批次不符**：简报称"涉及 3 个 event_id：`ff6f2b12`、`f0593a0a`(11-22)、`5afc121c`(11-28)"，但实际重采集 `c165c5a8` 中 **不含 `f0593a0a`、`5afc121c`**（这两个是本批次**未抓取的过去场次**，属旧批 only；且真正落位重采集的 9 个 event 有 9 个不同 id）。简报的 3 个 id 里只有 `ff6f2b12` 真正在重采集内。下述差异计算完全以**实际 NDJSON** 为准。

---

## 4. 身份对应与差异计算（事件级）

### 4.1 三个集合

| 集合 | 事件 |
|---|---|
| 共享（旧=新，5） | `0657d77a`, `3cff4313`, `81e69f3f`, `b02e98fc`, `ff6f2b12` |
| 仅旧（基线有、重采集无，2） | `5afc121c`(11-28), `f0593a0a`(11-22) —— 均为过去场次 |
| 仅新（重采集有、基线无，4） | `082468e8`(12-10), `95d73cd7`(01-01), `a7e2bee5`(01-02), `12d74b24`(01-08) |

### 4.2 共享 5 事件的字段差异（问题 6 的答案）

对 5 个共享 event_id 逐字段比较旧观测 `f8893688` vs 重采集 `c165c5a8`：

**唯一变化 = `source_url`**（旧 `''` → 新真实链接）。`event_date / event_name / data_status / music_scope / ticket_status / ticket_price / venue / venue_hall / program / performers / conductor / soloists / start_time / city` **全部逐字节一致，无任何非 source_url 字段变化**。

例（`ff6f2b12`）：旧 `''` → 新 `https://www.bjconcerthall.cn/bjyyt/ycgp/ycgpxq.shtml?type=pc&projectId=240317065&eventId=287387570`；ticket 旧/新均 ON_SALE、price 旧/新均 ¥99–499——**未因 source_url 修复而改变票态/价格**（符合任务"不要因 source_url 推断票态/价格变化"约束）。

**身份稳定性**：合并投影 `run_id_conflicts = {}`，obs→event 采用 latest-wins（5 个共享事件的 latest_obs_id 均解析为 `c165c5a8...`），无身份冲突、无重复。

### 4.3 合并投影净增量（today=2026-12-04）

| 指标 | 基线 | 合并(重采集) | 净增量 |
|---|---|---|---|
| observations | 638 | 647 | +9（=重采集 9 obs，无去重损耗） |
| events_projected | 578 | 582 | +4（=仅新 4 事件；5 个共享 latest-wins 原地更新） |
| recommendable_rows | 102 | **104** | **+2** |
| INCLUDED | 53 | 54 | **+1** |
| OUTSIDE_WINDOW | 49 | 50 | +1 |
| on_sale_subset_count | 14 | 15 | **+1** |
| cross_source_fid_groups | 7 | 7 | 0（未新增 F-id 合并） |

**BMH 投影事件 7 → 11**，BMH 可推荐 3 → 5：

合并 BMH 可推荐 5 条：
- `f0593a0a` 11-22（保留旧，OW，url 仍空，过去场次）
- `5afc121c` 11-28（保留旧，**OW**，url 仍空，过去场次；注：旧报告在 today=11-27 下为 INCLUDED，today=12-04 下已移出窗口）
- `082468e8` 12-10（新，**INCLUDED**，url 有，ON_SALE）
- `ff6f2b12` 12-19（保留，INCLUDED，**url 修复为有**，ON_SALE）
- `12d74b24` 01-08（新，**OUTSIDE_WINDOW**，url 有）

---

## 5. 关键判断：旧报告"+2 recommendable"是否仍成立

**数字上：成立（102→104，+2）。** 在**忠实合并策略（保留旧批+新批 latest-wins）**且 today=2026-12-04 下，recommendable_rows 净 +2，与旧报告一致。

**但价值解读需大幅收窄**，原因有二：

1. **+2 中仅 1 条是"窗口内新卡片"，且为跨源展示重复**：
   - `082468e8`（12-10 Echo Trio，BMH）INCLUDED——但这是 **跨源展示重复**：同一场 12-10 回声三重奏莫扎特已由 CNSO `7f63f8d315b79ef2` 在**当前基线**中 INCLUDED（ticket UNKNOWN）。两者 F-id 不同（cross_source_fid_groups 仍=7，未合并），合并投影中**两张卡片同时 INCLUDED**。因此 `082468e8` **不是净新增的古典覆盖**，而是为"已被覆盖的同一场"补上 **ON_SALE + 票价 + 可点逐场链接**（CNSO 仅 UNKNOWN）。
   - `12d74b24`（01-08 陈雷激，BMH）为**真正新增覆盖**，但属 **OUTSIDE_WINDOW**（01-08 > 窗口 01-03）。
   - 另 2 条仅新（`95d73cd7`/`a7e2bee5` 01-01/01-02 维也纳美泉宫新年）NEEDS_CHECK（scope=None），不入推荐——无净增量。

2. **旧报告窗口依赖结论已失效**：旧报告基于模拟 today=2026-11-27，把 `5afc121c`(11-28) 计入 INCLUDED、并把 +2 解释为"窗口内新增"。在 today=2026-12-04 下，`5afc121c` 已为 OW 过去场次，窗口内净新增仅 `082468e8`（且为重复卡片）。**这正是任务提示"不要把旧基线结果直接当成当前结果"的差异来源。**

---

## 6. 重复 / 历史场次 / 身份冲突 / 异常（问题 5）

- **重复**：批次内无重复（9/9 唯一 event_id、唯一 obs_id）；合并投影 `run_id_conflicts={}`。**唯一引入的"重复"是跨源展示重复**（BMH `082468e8` = CNSO `7f63f8d3`，同一 12-10 场），而非投影身份冲突。
- **历史场次**：重采集为**新鲜 crawl，已不再列出过去场次**（`f0593a0a`/`5afc121c` 未被重采集，故落在"仅旧"）。因合并策略保留旧批，这两条历史场次在合并中**被保留**而不丢；若采用"替换式"（仅用新批替代旧批）则会丢失，故**必须用保留式 merged**，否则历史场次会消失。
- **身份冲突**：无（latest-wins 正确，5 共享事件 latest_obs_id → c165）。
- **其他异常**：无。重采集 9/9 source_url 为 `www.bjconcerthall.cn/.../ycgpxq.shtml?type=pc&projectId=...&eventId=...`（true 官方详情链接，非可疑）。

---

## 7. remains incremental-value？→ 结论与理由

**结论：`INCREMENTAL_VALUE_REMAINS`。**

**仍然构成增量的部分（真、可追溯）**：
1. **source_url 修复**：基线 BMH 7/7 source_url 空；合并后 9 条重采集事件均带真实逐场链接。**直接影响窗口内唯一可购北京场次 `ff6f2b12`（12-19）——从无链接变为有点开链接**，并修复 12-18/12-26/12-31 等其它 4 条。
2. **+1 窗口内 ON_SALE 卡片**（`082468e8` 12-10）：为此前仅 ticket-UNKNOWN 的 12-10 场次补上 ON_SALE + 票价 + 逐场链接（用户可购性提升）。
3. **+1 窗外新增覆盖**（`12d74b24` 01-08）：新增古典候选（窗口外）。
4. 仅 2 条过去历史场次（`f0593a0a`/`5afc121c`）因保留式保留，url 仍空——不构成负面，属合理保留。

**收窄/需注意的点（非阻断）**：
- `+2 recommendable` 中仅 1 条是窗口内新卡片且为**跨源展示重复**（12-10 Echo Trio），净新增古典覆盖有限；真正的"新古典覆盖"主要落在窗外（01-08）。
- 会**引入 1 条跨源展示重复**（BMH 082468e8 ↔ CNSO 7f63f8d3 同一 12-10 场），需在展示层知晓（F-id 不同，`cross_source_fid_groups` 不会自动合并）。
- 若采用**替换式** re-delivery（用新的 c165 替代旧的 f889），将丢失 2 条历史场次——**不建议**；应采用**保留式 merged**。

**是否建议正式 re-delivery：建议（有保留地）。**
理由：source_url 修复是基线仍缺失的真实质量缺口（窗口内唯一可购北京场次当前无链接），且代码/隔离已就绪。预期成品净效果 = BMH source_url 7 空→2 空（2 条过去场次不重采），窗口内可购卡片 +1、窗外新增 +1，并多出 1 条跨源重复需展示层处理。**re-delivery 属决策项**，需在正式发布阶段按授权执行（本任务不执行）。

---

## 8. 逐问题对照表（一.2 七问）

| # | 问题 | 回答 |
|---|---|---|
| 1 | 最新基线是否已含重采集有效信息？ | **否**。基线 BMH 仍为旧批 `f8893688`，未含 `c165c5a8`。 |
| 2 | BMH source_url 为空问题是否仍存在？ | **是**。基线 7/7 空（含窗口内可购 `ff6f2b12`）。 |
| 3 | `ff6f2b12` source_url 修复是否仍成有效增量？ | **是**。基线空，重采集提供真实链接。 |
| 4 | 旧报告"+2 recommendable"是否仍成立？ | **数字成立（102→104），价值收窄**。+2 中窗口内新卡 `082468e8` 为跨源展示重复；`12d74b24` 在窗外；差异源于旧报告用模拟 today=11-27 而本核验用 live today=12-04。 |
| 5 | 重复/历史场次/身份冲突/异常？ | 批次内无重复；`run_id_conflicts={}` 无身份冲突；唯一"重复"为跨源展示重复（12-10 Echo Trio）。历史过去场次 `f0593a0a`/`5afc121c` 未被重采集，仅保留式合并可不丢。 |
| 6 | 是否出现非 source_url 字段变化？ | **无**。5 个共享事件仅 source_url 变化，票态/价格/名称/日期等全一致。 |
| 7 | 当前是否仍有正式 re-delivery 必要？ | **是（有保留）**。source_url 缺口真实存在且基线未含；但需采用保留式 merged，并预期净增量为 source_url 修复 + 1 条窗口内重复可购卡 + 1 条窗外新事件及 1 条跨源展示重复。 |

---

## 9. 本次未检查 / 无法确认

- **二手源 `f0593a0a`/`5afc121c` 的 source_url**：因重采集未抓取（过去场次），合并后仍空；本报告未单独联网重采（禁止重新采集）。
- **`082468e8` 与 CNSO `7f63f8d3` 是否应被判定"跨源重复合并"**：现有 `cross_source_fid_groups` 未覆盖（两 F-id 不同），未做展示层去重判断——仅如实指出为展示重复，不推断显示策略。
- **真实提交/发布动作**：未执行；`current_run.json`、NDJSON、SQLite、Frozen Core 均未修改。
- 未扩展到 NCPA、CNSO 或其来源（仅在 12-10 Echo Trio 的跨源比对时读 CNSO 同场作参照）。

---

*报告生成：DP，只读，未改动任何生产文件，未执行 re-delivery。*
