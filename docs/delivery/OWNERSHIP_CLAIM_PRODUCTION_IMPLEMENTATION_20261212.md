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
| `tests/test_ownership_claim_production.py` | 11 项测试（9 验收场景 + 1b 推导venue拒绝 + 10 撤回不维持正式） |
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
1. **提取**（`statements_from_tour_stops`）：把来源适配层已解析的"直接点名巡演站"（city + date + 实名 venue）转为 `OwnershipStatement`（保留 source / canonical_url / 精确 excerpt / project_key / event_id 待解析）。venue **必须**是来源**同句直接关联**该站的值——若调用方传入的是"跨语句推导/补全"的 venue（如把票链锚文本经硬编码 venue→city 映射回填到站），须标注 `venue_direct=False`（或 venue=None）。
2. **精确名解析**（`resolve_event_id`）：仅当 **venue 实名一致 + date 完全一致 +（艺术家或标题）对齐** 才返回 event_id；venue 为 None 的站（无实名场馆）无法精确定位 → 一律拒绝，不猜。**`venue_direct=False`（推导 venue）即便恰好存在同名 venue event 也拒绝**——不以推导 venue 钉 event_id（既定语义：不以多字段组合推导作为归属依据）。
3. **落 Claim**（`materialize_ownership_claim` / `produce_ownership_claims`）：先 `record_discovery`（来源身份 / 版本 / URL / 观察时间，P2 provenance）再 `add_claim`（幂等，P2 deterministic claim_id）。未解析的站**只保留语句，不生成 Claim、不猜**。

### 3.4 边界确认
- 不新增 DB、不改 Frozen Core / Event / M4；不自动升级候选；不自动跨来源合并 Event；不把普通事实重新分类为归属证据。
- 撤回/纠错遵循 P2 既有规则（`withdraw` 追加记录、不删 claim）。
- Event–Project 对应关系**只在此一步建立**：归属证据来自来源直接陈述（事件属于项目）；venue 源 concrete event 只用于**钉住身份**（venue+date+artist 精确匹配到真实 Event ID），不是"推断归属"。

## 四、验收场景（9）映射

| # | 场景 | 实现 / 测试 |
|---|---|---|
| 1 | 来源**同句直接关联**实名 venue+date+artist → 生成 Claim | `test_scenario1`：直接语句 广州 09-24 星海 → `xinghai:21920` |
| 1b | news_1436 广州 venue 为跨句推导（非同句直接）→ 拒绝 | `test_scenario1b`：`venue_direct=False` → resolve 拒绝、无 Claim |
| 2 | 仅艺术家相同 → 不生成 | `test_scenario2`：无 venue/date 站 → resolve 拒绝 |
| 3 | 仅日期在巡演窗口 → 不生成 | `test_scenario3`：venue=None → 无法精确 → 拒绝 |
| 4 | 仅标题相似 → 不生成 | `test_scenario4`：venue/date 不一致 → 拒绝 |
| 5 | P3 CONFIRMED 但无直接归属证据 → 不生成 | `test_scenario5`：resolve 仍须精确 event_id |
| 6 | 撤回/纠错 → 遵守 P2 | `test_scenario6`：`withdraw` 追加、不删 |
| 7 | 重复运行 → 幂等 | `test_scenario7`：`count_claims()` 不变，outcome=`exists` |
| 8 | P6-C 消费有效 Claim → CONFIRMED Link | `test_scenario8`：`link_event_to_project` → formal≥1 |
| 9 | 无效/不一致 Claim → P6-C 拒绝 | `test_scenario9`：object/subject 不符 → `ensure_formal` 拒绝 |
| 10 | 推导 venue 的 Claim → 按 P2 撤回、P6-C 不维持 CONFIRMED、候选保留 | `test_scenario10`：撤回后 `ensure_formal` 拒绝、formal=0、candidate 保留 |

> 场景 1 现以**来源同句直接关联 venue** 的语句验证机制（避免把 news_1436 跨句推导的
> venue 误当直接证据）；场景 1b 专门验证 news_1436 的诚实拒绝。

## 五、Owner Review 核验：news_1436 是否直接支持 星海音乐厅？

**核验结论：news_1436 直接支持"广州 09-24 是 Gerstein China tour 一站"，但并没有把
"星海音乐厅"与"广州 24th"同句直接关联。venue 是适配层跨句推导值，不满足归属证据标准，
广州站不得据此落归属 Claim / 不得据此建正式 Link；保留为候选。**

### 来源原始文本与定位（news_1436，`http://wupromotion.com/en/news/1436`）

叙事句（同段，直接点名 city+date，**未写 venue**）：
> "Gerstein will start his recital tour in Tianjin on the 18th, followed by his tours in
> Xi'an on the 20th, Shanghai on the 22nd, **Guangzhou on the 24th**, and he will close his
> first China tour on the 26th in Shenzhen. Here's the links to the tickets:"

票链段（另起一段，"Here's the links to the tickets:" 之后）五个锚文本：
`天津大剧院 · snpac.com/sxtheatre/6016 · 凯迪拉克•上海音乐厅 · **星海音乐厅**[wap.concerthall.com.cn/news/v?id=11825] · 星辰与诗篇[szyyt]`

### 直接 vs 推导（区分三类信息）

| 类别 | 内容 |
|---|---|
| **来源直接声明** | ① 广州 09-24 是 Gerstein China tour 一站（"Guangzhou on the 24th"）；② 该巡演页有 星海音乐厅 票链锚文本。 |
| **resolve_event_id 解析** | event_id=`cb77160564e33c1f`（星海 21920 真实 F-ID）、event title/venue/日期/艺术家——来自星海 venue 源 event。 |
| **程序推导/补全** | **把"星海音乐厅"venue 关联到"广州 09-24 站"**：适配层 `_match_city_tour_link` 全篇扫锚文本 `星海音乐厅`，经硬编码 `_TICKET_ANCHOR_VENUE`（venue→城市 广州 映射）回填到叙事句的 广州 站。来源**没有**在 广州 24th 同句写 星海音乐厅。且 5 票链≠5 巡演城市按位置严格对应（snpac≈苏州不在叙事城市、西安无专属票链），进一步说明该 venue 绑定是推导而非直接。 |

按 Owner Review 三项契约，venue 组件属**程序推导/补全**，不是来源同句直接陈述。

### 真实运行结果（`run_ownership_claim_real_sample.py`，修正后）

```
[1] news_1436 直接点名站 = 3（venue 均为推导值，venue_direct=False）
      上海 2026-09-22 venue=上海音乐厅 venue_direct=False
      广州 2026-09-24 venue=星海音乐厅 venue_direct=False
      深圳 2026-09-26 venue=None venue_direct=False
[2] 真实 venue event: id=cb77160564e33c1f venue=星海音乐厅 date=2026-09-24
[3] produce_ownership_claims(严格): created=0 refused=3 claims=0
      上海 -> REFUSED(推导venue,不落Claim)   广州 -> REFUSED(推导venue,不落Claim)
      深圳 -> REFUSED(推导venue,不落Claim)
      [对照-同句直接] created=1 claim=a128e54e... event=cb77160564e33c1f
[4] 历史推导venue Claim 撤回后: is_withdrawn=True ensure_formal_ok=False
      (claim is withdrawn) formal_links=0 candidates=1
```

### 逐场次诚实结论

| 站 | 真实 event | 结论 |
|---|---|---|
| **广州 09-24** | `cb77160564e33c1f`（星海 21920 真实存在） | **候选**（city+date 直接来自来源）；venue 为跨句推导 → **不落归属 Claim、不建正式 Link** |
| 上海 09-22 | 无对应 event | 保留语句（venue 亦为跨句推导） |
| 深圳 09-26 | venue 直接缺席 | 拒绝（venue-less） |

**修正影响**：初始实现曾将 广州 落为 Claim + CONFIRMED 正式 Link，实为把"来源直接点名
city+date"+"星海票链"+"适配层推导 venue"三者拼接，突破了"不以多字段组合推导作为归属
依据"的既定边界。本次按 Owner Review 修正为**严格口径**：广州站推导 venue 不落 Claim、
撤回历史推导性 Claim、P6-C 不据此维持 CONFIRMED，候选与 Discovery 历史保留。

## 六、测试与回归

- 新增 11 项归属 Claim 生产测试全部通过（9 验收场景按严格口径重划 + 1b 推导venue拒绝 + 10 撤回不维持正式）。
- 全量回归：**1982 passed, 3 skipped**（基线 1971 + 11；3 个为 Windows symlink 权限 skip，与既有一致）。无 Frozen Core / M4 / Event 回归。

## 七、边界与合规确认

- 未新增架构层 / 未建 P7；未改 Frozen Core、Event/M4 主链、`sqlite_store`、`current_run`、正式运行目录、正式 DB；未自动跨来源合并 Event；未为增量开发新 Adapter。
- 归属证据标准**未降低**（且本轮按 Owner Review 收紧到"venue 须来源同句直接关联"）：推导 venue 不落 Claim；venue-less / 无精确匹配 / 跨句推导全部拒绝。
- 未把 DERIVED 普通事实重新分类为归属证据；P3 CONFIRMED 不自动成为归属证据。
- 工作区仅本次范围文件 + 预存在未追踪 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`（未触碰）。

## 八、明确边界与后续（诚实）

- 正式 Link 数量 = 归属证据供给量的诚实反映。本次真实样本（news_1436）**没有获得任何正式 Link**：广州站 venue 为跨句推导、上海无对应 event、深圳 venue-less，全部保留为候选/语句，不因想凑 Link 而放宽。
- 真实增量价值 = 跨官方来源的**归属证据链**（来源同句直接陈述 venue+date+artist → P2 Claim → P4 校验 → CONFIRMED Link），而非推荐条数。
- 下一步（待 Owner 决策）：① 以"来源同句直接关联 venue"的真实来源（如 Wu 形态 B / 形态 A 叙事句中 venue 与 date 同句的巡演文）为准，补真实落位；② 接入真实 xinghai 自有 Event（把 `resolve_event_id` 接到 Event Pipeline 真实 F-ID）；③ 补上海/深圳官方 event 采集；④ 各场次落点窗口的推荐增量评估（本报告不动指针）。
