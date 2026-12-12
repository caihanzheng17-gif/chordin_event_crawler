# 实现报告：project_ownership Evidence Claim 生产（来源适配层）

- 日期：2026-12-12
- 前置：P6-A `dd457d0`、P6-B `cb65d72`、P6-C `be94a1b`（均已完成，P6-A 已推送）。本任务在 P2/P4/P6-C 之上补齐"归属 Claim 供给"这一已证实的真实缺口。
- 性质：**真实来源驱动的归属 Claim 生产能力实现**。先验证真实来源 news_1436 + 真实星海 event，再最小实施。
- 交付：提交 Git commit，**不推送**，等待 Owner Review。

---

## 一、背景与缺口（为何做）

M7 全国项目逐城确认真实样本（`510dd4e`）已实证：
- P6-C 已打通"候选校验 → 正式 Link"链路，但真实来源**不产出 `project_ownership` Claim** → 真实候选 8、正式 0。
- 根因 = "归属 Claim 供给缺位"：正式 Project–Event Link 需要归属证据，而现有 Adapter 均不产出该谓词；P6-C 只查既有归属，不自动生成。

本任务为**真实官方来源补充归属 Claim 的生产能力**，且**不降低归属证据标准**。

## 二、新增文件

| 文件 | 职责 |
|---|---|
| `chordins_core/sources/ownership_claim.py` | 归属 Claim 生产模块（核心交付） |
| `tests/test_ownership_claim_production.py` | 9 个验收场景测试 |
| `scripts/run_ownership_claim_real_sample.py` | 真实样本驱动（只读临时 SQLite） |

**未改动**：Frozen Core 7 文件、P1–P5、Event V1.1、M4、`sqlite_store`、`current_run`、正式运行目录、已有 production Adapter。**未新增数据库 / 未新增架构层 / 未建 P7**。

## 三、核心设计与既定语义（严格，绝不放宽）

### 3.1 Claim 结构（与任务一致）
- `predicate = "project_ownership"`
- `subject_uri = event_id`（真实 Event 身份）
- `object_json = project_key`（P1 Project Lead key，如 `wu:Kirill Gerstein@2026-09-16`）

### 3.2 归属证据标准（可生成 Claim 的**唯一**依据）
官方来源**直接陈述**"某具体场馆、日期的具体演出"是某 Project Lead 巡演出的一站。以下**一律不得**作为归属依据：仅艺术家相同；仅城市相同；仅日期在窗口；仅标题相似；P3 CONFIRMED；普通 Discovery Fact；多字段组合推导。**不把 DERIVED 普通事实重新分类为独立归属证据**。

### 3.3 模块三件事
1. **提取**（`statements_from_tour_stops`）：把来源适配层已解析的"直接点名巡演站"（city + date + 实名 venue）转为 `OwnershipStatement`（保留 source / canonical_url / 精确 excerpt / project_key / event_id 待解析）。
2. **精确名解析**（`resolve_event_id`）：仅当 **venue 实名一致 + date 完全一致 +（艺术家或标题）对齐** 才返回 event_id；venue 为 None 的站（无实名场馆）无法精确定位 → 一律拒绝，不猜。
3. **落 Claim**（`materialize_ownership_claim` / `produce_ownership_claims`）：先 `record_discovery`（来源身份 / 版本 / URL / 观察时间，P2 provenance）再 `add_claim`（幂等，P2 deterministic claim_id）。未解析的站**只保留语句，不生成 Claim、不猜**。

### 3.4 边界确认
- 不新增 DB、不改 Frozen Core / Event / M4；不自动升级候选；不自动跨来源合并 Event；不把普通事实重新分类为归属证据。
- 撤回/纠错遵循 P2 既有规则（`withdraw` 追加记录、不删 claim）。
- Event–Project 对应关系**只在此一步建立**：归属证据来自来源直接陈述（事件属于项目）；venue 源 concrete event 只用于**钉住身份**（venue+date+artist 精确匹配到真实 Event ID），不是"推断归属"。

## 四、验收场景（9）映射

| # | 场景 | 实现 / 测试 |
|---|---|---|
| 1 | 官方来源明确列出具体巡演场次 → 生成 Claim | `test_scenario1`：news_1436 广州星海 09-24 → `xinghai:21920` |
| 2 | 仅艺术家相同 → 不生成 | `test_scenario2`：无 venue/date 站 → resolve 拒绝 |
| 3 | 仅日期在巡演窗口 → 不生成 | `test_scenario3`：venue=None → 无法精确 → 拒绝 |
| 4 | 仅标题相似 → 不生成 | `test_scenario4`：venue/date 不一致 → 拒绝 |
| 5 | P3 CONFIRMED 但无直接归属证据 → 不生成 | `test_scenario5`：resolve 仍须精确 event_id |
| 6 | 撤回/纠错 → 遵守 P2 | `test_scenario6`：`withdraw` 追加、不删 |
| 7 | 重复运行 → 幂等 | `test_scenario7`：`count_claims()` 不变，outcome=`exists` |
| 8 | P6-C 消费有效 Claim → CONFIRMED Link | `test_scenario8`：`link_event_to_project` → formal≥1 |
| 9 | 无效/不一致 Claim → P6-C 拒绝 | `test_scenario9`：object/subject 不符 → `ensure_formal` 拒绝 |

## 五、真实样本验证（news_1436 × 星海真实 event）

真实来源证据：
- **news_1436**（Wu Promotion）直接文载 "18 号天津、20 号西安、22 号上海、24 号广州、26 号深圳收官首巡"，并给出 `星辰与诗篇——基里尔•格斯坦演绎李斯特` 实名票链 + `星海音乐厅`。
- **星海真实 concrete event 21920**：`基里尔·格斯坦钢琴独奏会`，星海音乐厅（交响乐演奏大厅），`2026-09-24 20:00`。真实 Event ID = `make_event_id(广州, 2026-09-24, 20:00:00, 星海音乐厅, ...)` = **`cb77160564e33c1f`**。

真实运行结果（`run_ownership_claim_real_sample.py`）：

```
[1] news_1436 直接点名巡演站 = 3
      上海 2026-09-22 venue=上海音乐厅
      广州 2026-09-24 venue=星海音乐厅
      深圳 2026-09-26 venue=None
[2] 真实 venue event: id=cb77160564e33c1f venue=星海音乐厅 date=2026-09-24 title=基里尔·格斯坦钢琴独奏会
[3] produce_ownership_claims:
      created        = 1
        claim=a128e54e590efb6c4483cd2b033d5ca2b2579925 event=cb77160564e33c1f 广州 2026-09-24 outcome=created
      refused_resolve = 2
        上海 2026-09-22 -> no exact venue+date+artist match, or venue-less stop
        深圳 2026-09-26 -> no exact venue+date+artist match, or venue-less stop
[4] P6-C link_event_to_project -> formal=1 formal_count=1
      project=wu:Kirill Gerstein@2026-09-16 relation=CONFIRMED ref=cb77160564e33c1f
[5] idempotent re-run: created=1 total_claims=1
```

### 逐场次诚实结论

| 站 | 真实 event | 结论 |
|---|---|---|
| **广州 09-24 星海音乐厅** | `cb77160564e33c1f`（星海 21920，venue+date+artist 精确） | ✅ **归属 Claim + CONFIRMED 正式 Link** |
| 上海 09-22 上海音乐厅 | 本样本 venue 源无对应 Gerstein event | ⏳ 保留语句，无 Claim（不猜） |
| 深圳 09-26 | news_1436 直接叙事的深圳站 **venue=None**（无实名场馆）；且 SZYHT 真实 event 快照日期 09-21 vs 文章 09-26 漂移 | ⏳ **拒绝**：venue-less 无法精确定位 + 日期漂移，诚实不建 Claim |

## 六、测试与回归

- 新增 9 项归属 Claim 生产测试全部通过。
- 全量回归：**1980 passed, 3 skipped**（基线 1971 + 9；3 个为 Windows symlink 权限 skip，与既有一致）。无 Frozen Core / M4 / Event 回归。

## 七、边界与合规确认

- 未新增架构层 / 未建 P7；未改 Frozen Core、Event/M4 主链、`sqlite_store`、`current_run`、正式运行目录、正式 DB；未自动跨来源合并 Event；未为增量开发新 Adapter。
- 归属证据标准**未降低**：仅来源直接点名的实名 venue+date+artist 站才落 Claim；venue-less / 无精确匹配一律拒绝。
- 未把 DERIVED 普通事实重新分类为归属证据；P3 CONFIRMED 不自动成为归属证据。
- 工作区仅本次范围文件 + 预存在未追踪 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`（未触碰）。

## 八、明确边界与后续（诚实）

- 正式 Link 数量 = 归属证据供给量的诚实反映：本样本中仅广州一站获得 CONFIRMED。深圳（venue-less / 日期漂移）、上海（无对应 event）仍为候选/语句，不因想凑 Link 而放宽。
- 真实增量价值 = 跨官方来源的**归属证据链**（来源直接陈述 → P2 Claim → P4 校验 → CONFIRMED Link），而非推荐条数。
- 下一步（待 Owner 决策）：① 接入真实 xinghai/xinghai 等 venue 源的自有 Event（把 `resolve_event_id` 接到真实 Event Pipeline 的 F-ID）；② 补上海/深圳官方 event 采集使更多直接站能精确解析；③ 各场次落点窗口的推荐增量评估（本报告不动指针）。
