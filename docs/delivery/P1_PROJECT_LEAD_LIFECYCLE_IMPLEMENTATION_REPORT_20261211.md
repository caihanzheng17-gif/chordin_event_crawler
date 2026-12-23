# P1 Project Lead 生命周期隔离实施与两轮真实样本验证报告

- **日期**：2026-12-11
- **设计依据**：[历史架构实施方案](../architecture/ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md)（v3，P1 章节）
- **授权范围**：仅 P1 Project Lead 生命周期。未实施 P2–P5，未碰 Frozen Core / Event 主链 / 正式数据库 / 指针。
- **隔离边界**：全部代码改动仅 Project Lead 自有库；两轮验证在**隔离临时目录 + 隔离数据库**完成，未触碰任何正式数据文件。

---

## 1. 实际修改的文件和功能

| 文件 | 改动 | 功能 |
|---|---|---|
| `chordins_core/sources/wu_project_lead.py` | 修改（P1 实现） | 生命周期三状态（ACTIVE/INACTIVE/CLOSED）、生命周期迁移、城市观察与成熟度分离、增量更新、追加式历史 |
| `tests/test_wu_project_lead_p1.py` | 新增（349 行） | 13 项 P1 单元测试（fixture 基） |
| `tests/test_wu_project_lead.py` | 修改（3 处断言） | 隔离断言接受 P1 新增的 `project_changes` / `project_observations` 表（原断言假设仅有 `project_leads` 表） |

**`wu_project_lead.py` 新增/改动的模块级能力**：
- 常量：`LIFECYCLE_ACTIVE / LIFECYCLE_INACTIVE / LIFECYCLE_CLOSED`、`ORIGIN_NEW / ORIGIN_MIGRATED / ORIGIN_REOPENED`、五类观察 `OBSERVED_* / NOT_OBSERVED / SOURCE_CORRECTED / REGRESS`、`change_kind` 常量。
- `ProjectLead` 数据类增列：`lifecycle`、`lifecycle_reason`、`lifecycle_origin`、`last_activity`。
- `_ensure_columns`：`PRAGMA table_info` 守卫的幂等增列。
- `_derive_last_activity` / `_window_cover_today` / `_window_clearly_past` / `_classify_legacy` / `_classify_new_lifecycle`：生命周期归类证据函数。
- `ProjectTrackerStore`：
  - `migrate_legacy()`：旧项目迁移归类（回填 MIGRATED + 按证据归类 + 幂等）。
  - `upsert()` / `_insert_new()` / `_update_existing()`：增量 upsert，重复发现去重、城市合并更新、last_activity 不被重抓刷新、无自动 ACTIVE→INACTIVE / CLOSED。
  - `_merge_cities()`：城市成熟度按城市合并（仅维持/提升，不因单轮弱证据降级）。
  - `mark_closed()` / `reopen()`：显式 CLOSED / REOPENED（必须有 reason，保留历史）。
  - `changes()` / `observations()`：历史 / 观察只读接口。
  - `close()`：保留为**关闭数据库连接**（避免与"关闭项目"语义冲突，后者改名 `mark_closed`）。

---

## 2. 数据库迁移方式及幂等验证

**迁移 SQL / 逻辑**（不依赖列默认值，逐列 PRAGMA 守卫）：

```sql
-- ① 逐列 ADD（全部可空，无 NOT NULL DEFAULT 业务默认值）——避免既有行被默认值赋值
ALTER TABLE project_leads ADD COLUMN lifecycle TEXT;
ALTER TABLE project_leads ADD COLUMN lifecycle_reason TEXT;
ALTER TABLE project_leads ADD COLUMN last_activity TEXT;
ALTER TABLE project_leads ADD COLUMN lifecycle_origin TEXT;   -- 不用 DEFAULT 'NEW'

-- ② 回填 lifecycle_origin='MIGRATED'（仅处理 lifecycle_origin IS NULL 的旧记录，不靠列默认值）
UPDATE project_leads SET lifecycle_origin='MIGRATED', lifecycle_reason=COALESCE(lifecycle_reason,'MIGRATED')
 WHERE lifecycle_origin IS NULL;

-- ③ 按可验证实际活动时间归类（应用层：窗口正在发生 → ACTIVE；否则保持 NULL 待分类）
```

**幂等机制**：
- 列级：`_ensure_columns` 先查 `PRAGMA table_info(project_leads)`，仅对缺失列 `ALTER ADD`（可重复执行）。
- 行级：`migrate_legacy` 仅处理 `lifecycle_origin IS NULL` 的行，二次运行回填 = 0。
- **不依赖 `DEFAULT 'NEW'`\`DEFAULT 'ACTIVE'`** 给既有记录赋值。

**幂等验证（真实 32 行旧库副本）**：二次迁移回填 **0** 行，`project_changes` 无重复归类行。

---

## 3. 生命周期状态转换规则的实际实现

| 转换 | 实现 | 自动? |
|---|---|---|
| 首次发现 → ACTIVE | 来源窗口实际覆盖 today（`_source_activity_recent`）| 是（按证据） |
| 首次发现 → INACTIVE | 仅当来源给了**明确、可验证的过去活动窗口**（`_window_clearly_past`：窗口 end 严格早于 today）| 是（按证据） |
| 首次发现 → 待分类（NULL） | 无活动时间锚点（windowless 纯公告）、窗口时间不完整/解析失败、或窗口不可验证为近期；**"无法确认活动 ≠ 已确认不活跃"**，不猜不推断 | 是（保守） |
| 既有迁移 → ACTIVE | 真实窗口覆盖 today（`_classify_legacy`）| 是（按证据） |
| 既有迁移 → 待分类（NULL） | 无法验证实际活动时间在近期窗口；**不伪造 ACTIVE** | 是（保守） |
| ACTIVE → INACTIVE | **禁用**（`_ACTIVE_TO_INACTIVE_DISABLED=None` 哨兵，无默认天数，规范无隐式触发）| **否（禁用）** |
| INACTIVE → ACTIVE | 出现近期实际活动证据 | 是（按证据） |
| → CLOSED | 仅 `mark_closed(reason)` 显式；reason 必填 | **否（仅显式）** |
| CLOSED → ACTIVE（REOPENED）| 仅 `reopen(reason)` 显式；reason 必填 | **否（仅显式）** |

**关键约束落地**：
- `last_seen`（爬取时间）**绝不参与** ACTIVE 判定；`last_activity` 仅来自来源窗口锚点。
- **windowless 纯公告不归为 INACTIVE**：仅有公告/艺术家介绍/页面更新时间/`last_seen`，均不是"不活跃"的事实依据，保持 NULL（待分类）。
- 重新抓取相同旧窗口时 `last_activity` **不刷新**（仅来源真实提供的新窗口变化才更新）。
- ACTIVE→INACTIVE 无任何默认天数，无定时/隐式触发（验证：ACTIVE 项目重观察后仍 ACTIVE）。

---

## 4. 两轮真实样本的来源、数量和运行结果

**样本来源（全部真实，非手工构造）**：
- 真实旧项目库：`._m7_wu_national_real/wu_national_project_leads.db`（**32 行真实项目**，2026-12-08 采集，`first_seen==last_seen`）。
- 真实抓取 fixtures：`chordins_core/fixtures/wu_promotion/tour_slider.html`（真实首页 Tour 滑窗）+ 8 篇真实 `/en/news/{1411,1424,1432,1436,1437,1441,1447,1448}.html`。

**运行环境**：隔离临时目录 + 隔离 SQLite，GBK 终端以 `PYTHONUTF8=1` 运行。

### 第一轮（迁移 + 首次增量）
- 迁移 32 行真实旧库 → 全部回填 `MIGRATED`。
- 迁移归类：**ACTIVE=3**（Eifman、Jan Lisiecki、Jan Vogler，真实窗口覆盖 today=2026-12-11），**待分类=NULL=29**（过去窗口/无法验证近期，不伪造 ACTIVE）。
- upsert 后项目总数 **39**（32 旧 + 7 新发现，无重复）。
- **新项目分类（定点修正后）**：ACTIVE=1（Jan Lisiecki 真实窗口覆盖 today）；INACTIVE=3（Alice Sara Ott、Khatia、The Bolshoi，均有**明确过去活动窗口** end<today）；**待分类=NULL=3**（Eifman、Yakobson 窗口 end 缺失，以及 On Sale! Verbier **windowless 无时间锚点**——按"无证据则待分类"原则保持 NULL，不再误归 INACTIVE）。

### 第二轮（同一批增量，内容不变）
- 总数保持 **39**，**无重复创建**（重复发现正确去重）。
- Gerstein 城市成熟度完整保留：上海/广州/深圳/天津/西安 全部 `STOP_CONFIRMED`（未因轮次丢失）。
- Gerstein `last_activity` 第二轮重抓后 **仍为 2026-09-27**（不刷新）。
- Jan Lisiecki `observations` 跨轮连续（12-11、12-12 均有）；`project_changes` 第二轮无新增（内容无变化，无状态变化）。
- observation 合计 216 vs change 合计 102（观察/状态变化分离）。

**幂等/边界确认**：二次迁移回填 **0**；全库无自动 `CLOSED`；无 ACTIVE→INACTIVE 自动降入（ACTIVE 数不变）。

---

## 5. 迁移前后数据对比

| 指标 | 迁移前（真实32行库） | 迁移后（隔离副本） |
|---|---|---|
| `project_leads` 行数 | 32 | 32 |
| 列 | 8 列（无生命周期字段）| 12 列（+ lifecycle / lifecycle_reason / last_activity / lifecycle_origin）|
| `first_seen == last_seen` | 32/32（单轮）| 保留（不追溯改写）|
| `lifecycle_origin` | 无 | 32/32 = `MIGRATED`（显式回填，非默认）|
| `lifecycle` | 无 | ACTIVE=3, NULL/待分类=29（不伪造）|
| 新表 | 无 | + `project_changes`、`project_observations` |

---

## 6. `project_changes` 历史追溯示例

**新项目 ACTIVE 归类追溯**（`test_lifecycle_history_traceable` 中的 detail）：

```json
{
  "origin": "NEW",
  "reason": "first_seen recent actual activity",
  "evidence_type": "window",
  "evidence_time": "2026-12-16",
  "classified_at": "2026-12-11T00:00:00"
}
```

**迁移 ACTIVE 归类追溯**（真实旧库 Jan Vogler 迁移，`migrate_legacy`）：

```json
{
  "origin": "MIGRATED",
  "reason": "legacy window covers today (recent actual activity)",
  "evidence_type": "window",
  "evidence_time": "2026-12-14",
  "classified_at": "2026-12-11T00:00:00"
}
```

满足「归类时间 / 迁移来源 / 证据类型 / 证据实际时间 / 归类结果」五要素可追溯。`mark_closed` / `reopen` 亦写入 `change_kind=CLOSED / REOPENED` 并带 `reason`。

---

## 7. 城市观察状态和 `city_maturity` 合并更新验证

- **观察 ≠ 成熟度**：每轮每城市写 `project_observations`（`OBSERVED_CONFIRMED / OBSERVED_ANNOUNCED / NOT_OBSERVED / ...`）；仅成熟度**实际变化**才写 `project_changes`。
- **`NOT_OBSERVED` 不降成熟度**：城市本轮未出现 → 保留历史成熟度（`test_not_observed_keeps_maturity`、真实 Gerstein 验证）。
- **单轮弱证据不降级**：`OBSERVED_ANNOUNCED` 且原为 `STOP_CONFIRMED` → 维持 `STOP_CONFIRMED`（单调规则，仅显式 REGRESS 才降，见 `test_city_maturity_merge_update_keeps_other_cities`）。
- **合并更新不丢其它城市**：`_merge_cities` 以旧字典为基、叠加本轮证据；未出现城市保留。真实验证：Gerstein 五城 confirm 第二轮完整保留。
- **无自动 REGRESS**：`upsert` 从不因"未观察到"触发 REGRESS（`test_no_auto_regress_without_explicit_counterevidence`）。

---

## 8. 测试结果

- **P1 单元测试**（`test_wu_project_lead_p1.py`，fixture 基）：**18 项全过**，覆盖任务"测试要求"的 13 点 + 本轮定点新增的窗口语义分类：
  1. 旧迁移 → `MIGRATED`，新 → `NEW`（`test_migrated_vs_new_origin`）
  2. 迁移幂等（`test_migration_idempotent_no_reclassify`）
  3. windowless 无时间锚点 → NULL 待分类，绝不 ACTIVE/INACTIVE（`test_windowless_no_anchor_is_pending_null`，定点问题 1）
  4. 明确过去窗口 → INACTIVE（`test_past_window_is_inactive`，定点问题 1）
  5. 仅 last_seen、无锚点 → NULL 待分类（`test_only_last_seen_no_anchor_is_not_active_or_inactive`，定点问题 1）
  6. 实际活动时间可验证且在窗口 → ACTIVE（`test_verifiable_window_yields_active`）
  7. 实际活动时间不可验证（不完整窗口）→ NULL（`test_non_verifiable_activity_stays_null`）
  8. 重抓旧公告不刷新 `last_activity`（`test_repull_old_announcement_does_not_refresh_last_activity`）
  9. **来源提供真实新活动窗口（前移）→ last_activity 正确更新、新窗口不被旧窗口覆盖**（`test_window_forward_update_refreshes_last_activity`，定点问题 3）
  10. 未来窗口 → NULL 待分类，非 INACTIVE、非已发生（`test_future_window_is_pending_not_inactive`，定点问题 2）
  11. ACTIVE→INACTIVE 禁用（`test_no_auto_active_to_inactive`）
  12. CLOSED 必须有依据（`test_closed_requires_explicit_reason`，含 reopen/错误分支）
  13. 状态变化历史可追溯（`test_lifecycle_history_traceable`、`test_migrated_classification_trace_has_evidence`）
  14. `NOT_OBSERVED` 不降成熟度（`test_not_observed_keeps_maturity`）
  15. 明确反证才 REGRESS（`test_no_auto_regress_without_explicit_counterevidence`）
  16. `city_maturity` 合并不丢其它城市（`test_city_maturity_merge_update_keeps_other_cities`）
  17. 两轮增量无重复创建、历史连续（`test_two_rounds_no_duplicate_and_history_continuous`）
- **既有测试**（`test_wu_project_lead.py`）：23 项全过（3 处隔离断言已更新接受 P1 新表）。
- **P1 专项合计**（两文件）：**41 项全过**。
- **全量套件**：**1862 passed, 3 skipped**（3 个 skip 均为 Windows 符号链接权限，非 P1 相关），**零回归**。

---

## 9. Frozen Core、Event 主链、正式数据库及指针未被修改的验证依据

| 项 | 验证依据 |
|---|---|
| Frozen Core 7 文件 | `git ls-files -m` 对 `models/event.py`、`pipeline/dedup.py`、`identity.py`、`event_diff.py`、`event_lifecycle.py`、`quality_flags.py`、`validate.py` = **0 个被改** |
| 其它 Event 主链 / M4 | 全量测试 1862 通过，无改动（`git status` 仅 2 个 P1 相关文件 + 1 新测试）|
| 正式数据库 | 未触碰；两轮验证仅在隔离临时副本运行。根目录 `wu_national_project_leads.db` 为 0 字节占位（未修改）|
| `current_run` / delivery 指针 | `M4_S3_CURRENT/current_run.json` 仍为 `20261210-145414-247553`；`M4_S3_RUNS/20261210-145414-247553` 存在 |
| 推荐数据 / 正式 delivery | `git status` 无相关改动 |

---

## 10. 尚未覆盖的边界和遗留问题

1. **近期窗口天数的 Owner 阈值未定**：迁移/新项目的 ACTIVE 判定采用"真实活动窗口覆盖 today"这一**无阈值**保守口径；不擅自设定 ACTIVE→INACTIVE 天数。未来 Owner 确认阈值后，"近期"判定窗口可扩展到"距今天 ≤N 天"，届时需复核现判为待分类（NULL）的过去窗口项目。
2. **跨月窗口 end 缺失的项目保守待分类**：如真实 Eifman（11-29 start，跨月 end 被 `_window_iso` 诚实 drop）虽有实际 12 月行程但无法证明覆盖 today → 判 NULL（待分类）而非 ACTIVE。这是"不伪造 end 月份"的诚实代价，属保守安全选择，已列此边界。
3. **`NOT_OBSERVED` 目前仅面向 `_DEFAULT_CITIES`（上海/广州/深圳/北京）写 observation**；非重点城市（天津/西安/南京等）只参与成熟度 compare-and-write、不写 `NOT_OBSERVED` observation。若要为非默认城市也记录"本轮未观察"，需扩 `_DEFAULT_CITIES` 或引入城市登记表（非本次 P1 要求）。
4. **REGRESS / SOURCE_CORRECTED 无自动触发**：P1 阶段无 P2 Claim 系统，无显式 REGRESS 接口（v3 1.7 明确"不作为普通观察伪装反证"）；显式 REGRESS 触发留待 P3 评估层落地。真实两轮验证中未触发，符合范围。
5. **两个轮次观察窗口对"内容变化"的覆盖有限**：两轮真实样本内容相同，验证了"无变化时成熟度保留、last_activity 不刷新、观察连续"；"同一项目窗口实际更新（Window 前移）后 last_activity 正确刷新"由**定点新增单测** `test_window_forward_update_refreshes_last_activity` 覆盖（真实 fixture 的窗口来自固定 tour_slider，无法在同一 fixture 内演示来源窗口前移，故该场景以单测验证、如实标注，未冒充真实样本）。
6. **`project_changes` 无独立索引**：查询按 `key` 过滤，行数规模小（<数百）时无需索引；若项目规模增长需为 `project_changes(key)` 加索引（非本次改动）。

---

## 11. 真实样本验证 vs fixture 测试的区分（不夸大范围）

- **两轮验证**：仅使用**真实旧库（32 行）+ 真实抓取 fixtures**，在隔离临时库执行，结果见第 4/5 节。它证明：迁移归类、新项目初始化、增量去重、成熟度保留、last_activity 不刷新、观察/变化分离、幂等、无自动降级——基于真实数据的行为正确。
- **单元测试**：第 8 节 18 项基于 fixtures + 少量手工构造用例（如 windowless、end 缺失、未来窗口、显式 close/reopen、窗口前移），用于覆盖真实样本未触及的**边界分支**（异常、显式操作、幂等细节、窗口语义分类）。两者分开报告；测试未冒充真实样本验证。

---

## 12. Git 工作区状态与合规

- **已改**：`chordins_core/sources/wu_project_lead.py`（P1 实现）、`tests/test_wu_project_lead.py`（3 处断言）。
- **已新增**：`tests/test_wu_project_lead_p1.py`。
- **未提交**、未 push（本任务未做任何 commit）。HEAD 为 `adb4d5e`——这是在执行 P1 期间 **Owner 并行自行提交**的仓库结构整理 commit（`adb4d5e`、`0654a8d`，作者 FerenczLi），与本次 P1 改动无关；本次 P1 全部改动仍为未跟踪/未提交状态。
- **未改**：Frozen Core、Event 主链、M4、正式数据库、`current_run`/delivery 指针（验证 0 改动）。
- **未执行**：P2–P5、采集/回填正式数据、任何正式数据写入、commit/push。

## 13. 本次定点核对记录（三个问题）

本轮 Owner 审阅提出三个定点问题，逐个核对如下。

### 问题 1：无活动时间锚点的新项目是否被错误归类为 INACTIVE —— **已修正**

- **核对结论**：确认存在语义错误。`_classify_new_lifecycle()` 先前在"windowless 且无确认 Stop 的纯公告项目"分支直接返回 `INACTIVE`，把"无法确认活动"擅自当作"已确认不活跃"，违反本次原则。
- **最小修正**：移除该分支——`_classify_new_lifecycle()` 仅在来源给了**明确、可验证的过去活动窗口**（`_window_clearly_past`：窗口 end 严格早于 today）时返回 `INACTIVE`；windowless 纯公告、不完整窗口、不可验证近期者一律保持 `NULL`（待分类）。
- **行为差异**：
  - 修正后（统计口径 = 迁移后新增的 **7 个新项目**，即 39 总数 ÷ 32 旧库行 = 7）：ACTIVE=1（Jan Lisiecki）/ INACTIVE=3（Alice Sara Ott、Khatia、The Bolshoi，均有明确过去窗口）/ 待分类=NULL=3（Eifman、Yakobson 窗口 end 缺失，On Sale! Verbier windowless 保持 NULL）。**合计 7，与被发现的新项目数一致**。
  - 修正前（该行此前报告为 ACTIVE=2/INACTIVE=4/待分类=NULL=31，合计 37）**并非同一口径的"新项目"集合**，具体统计口径见下方「分类统计口径澄清」。
  - 迁移逻辑与显式 CLOSED/REOPENED 机制**未改动**。

**分类统计口径澄清（针对 ACTIVE=2/INACTIVE=4/待分类=NULL=31，合计 37 与 ACTIVE=1/INACTIVE=3/待分类=NULL=3，合计 7 两组数字）**：

- **分母与范围**：
  - **修正后一组（合计 7）**：统计对象 = **本次运行中"新发现"的 7 个项目**，分母 = `39（迁移+首轮后的项目总数） − 32（真实旧库迁移行） = 7`。这是**有明确分母、干净可复现**的一档统计，与两轮真实样本执行记录一致。
  - **修正前一组（合计 37）**：**不是一个拥有单一分母的有效集合**。其 `待分类=NULL=31` 与 `INACTIVE=4` 取自已记录的**全库（39 行，含 32 迁移 + 7 新增）首轮后分布**，但因当时分类器仍带 `_window_cover_today` 的 `start<=today` 缺陷与 windowless→INACTIVE 缺陷，输出为 `ACTIVE=4 / INACTIVE=4 / 待分类=NULL=31（合计 39）`；而该行所写的 `ACTIVE=2` 又取自**另一段 fixture-only 冒烟**（27 个新项目里 ACTIVE=2）。因此「37」是把**全库的 `待分类=31`、`INACTIVE=4` 与另一样本的 `ACTIVE=2` 混写**得到的数值，分母不一致（37 ≠ 39、≠ 7、≠ 32、≠ 27），不构成与"7 个新项目"同口径的前后对照。
- **真实 32 行旧库与 fixtures 的关系**：32 行来自真实旧项目库（2026-12-08 采集）；7 个"新项目"是把 `discover_project_feed` 跑在 8 篇真实 news fixtures + tour_slider 上、以 `key` 差分掉 32 个迁移 `key` 后得出的新增。二者是**同一运行、不同来源的互补行集**，共同构成 39 行全库。
- **差异为何存在（并非实现人口错误）**：差异源于**报告对"修正前"一档的口径标注错误**——把"全库 39 行"与"fixture 新项目 27 行"两类统计混为一个"新项目"标签，而非实现或数据出现前/后人口漂移。**修正后一组（7 个新项目）才是与"新项目分类"标签相符的正确分母**。
- **完整性说明**：本次仅依据本会话既有的执行记录（两轮真实样本运行输出：全库首轮分布 `{None:31,'ACTIVE':4,'INACTIVE':4}=39`、修正后新项目分布 `{ACTIVE:1,'INACTIVE':3,None:3}=7`、fixture-only 冒烟 `{INACTIVE:19,None:6,'ACTIVE':2}=27`）与报告文本核对；未重跑、未重建、未改实现。"修正前 37"一档因其混写，无法给出唯一合法分母，已如实标注为**无效口径**而非补造一个数字。

- **新增测试**：`test_windowless_no_anchor_is_pending_null`（windowless→NULL）、`test_past_window_is_inactive`（过去窗口→INACTIVE）、`test_only_last_seen_no_anchor_is_not_active_or_inactive`（仅 last_seen→NULL）。

### 问题 2：两轮真实样本验证的时间语义 —— **通过（设计选择，无代码修正）**

- **两轮实际执行用固定测试时钟**：统一指定 `today=date(2026,12,11)`，`observed_at` 用 `2026-12-11T08:00:xx`/`2026-12-12T08:00:xx`。这是**设计选择**，保证两轮验证可复现；不是实际 wall-clock 运行时间，也不是对原始观察记录的篡改（隔离库中观察记录原样写入）。
- **`classified_at`** = 该笔归类写入时的 `observed_at`（设计指定的归类时钟），代表**归类发生时间**。
- **`evidence_time`** = 来源窗口 `end`（如 Jan Lisiecki 的 2026-12-16）= **来源实际活动排期**，可为未来日期（已排期未发生）。
- **未来活动日期被正确处理为未来，而非已发生事实**：定点核对过去/当前/未来三个窗口——
  - 过去窗口（2026-09-16~09-27）→ **INACTIVE**（已发生且过去）；
  - 当前窗口（2026-12-05~12-16，覆盖 today）→ **ACTIVE**；
  - **未来窗口（2027-01-05~01-15）→ NULL 待分类**（既非当前活动也非已过去，绝不当作已发生）。
- **新增测试**：`test_future_window_is_pending_not_inactive`（未来窗口→NULL 待分类）。

### 问题 3：真实活动窗口更新与 last_activity 更新机制 —— **通过（补充定点测试）**

- **核对结论**：现有实现已满足所需语义——
  - 相同旧公告重抓（窗口不变）→ 不刷新 `last_activity`（真实两轮验证：Gerstein 重抓后仍为 2026-09-27；单测 `test_repull_old_announcement_does_not_refresh_last_activity`）。
  - 仅 `last_seen` / 抓取时间变化、窗口不变 → 不刷新（同上测试，`last_seen` 从 12-11 变 12-20 而 `last_activity` 不变）。
  - 来源提供**真实新活动窗口**（`_update_existing` 中 `window_changed` 为真）→ 正确把 `last_activity` 更新为**新窗口 end**，且新窗口**不被旧窗口覆盖**。
  - 窗口更新依据来源实际活动时间，`_derive_last_activity` 只取来源窗口锚点，永不取抓取时间。
- **补充定点测试**：`test_window_forward_update_refreshes_last_activity` 验证"旧窗口 2026-11-10~11-20 → 来源更新为 2026-12-05~12-16：last_activity 从 11-20 正确更新为 12-16，且 window_start/end 保留新值不被旧值覆盖"。
- **范围**：仅验证 Project Lead 自身实际活动时间更新机制，未接入 P2 Evidence Claim。

### 定点核对后的测试状况

- P1 专项（两文件）：**41 项全过**（P1 单测 18 + 既有 23）。
- 全量：**1862 passed, 3 skipped**（skip 均为 Windows 符号链接权限），零回归。
- Frozen Core 7 文件 0 改动；Event 主链 / M4 / 正式数据库 / `current_run` 指针未动（隔离库验证）。

按约定，本报告完成后停止，等待 Owner 审核；不自行进入 P2。

