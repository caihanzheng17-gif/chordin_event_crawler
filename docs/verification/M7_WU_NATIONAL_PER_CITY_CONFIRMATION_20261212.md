# M7 实施报告：Wu Promotion 全国项目逐城场次确认与证据流转

- 日期：2026-12-12
- 前置：P6-A `dd457d0`、P6-B `cb65d72`、P6-C `be94a1b` 均已交付并联调可用（未重做全量审计；全量基线 1971 passed, 3 skipped）。
- 性质：**真实样本验证**（只读，不增量开发）。复用既有 P1/P5/P6-A/B/C 与现有各城市官方来源真实数据。**未修改任何代码、数据库、`current_run`、M4 指针**；未改 Frozen Core/Event 主链；未发布正式运行指针；未开发新 Adapter；未自动跨来源合并 Event。

---

## 一、使用到的已有真实项目

优先沿用已确认的全国巡演项目（真实 `discover_project_feed` 产出，含真实窗口/城市/来源 URL）：

| 项目 key | 艺术家 | 真实窗口 | 已确认城市（STOP_CONFIRMED） | 宣传/未确认城市 |
|---|---|---|---|---|
| `wu:Kirill Gerstein@2026-09-16` | Kirill Gerstein（**news_1436 全国线索**） | 09-16..09-27 | 上海/广州/深圳/天津/西安 | 北京(ANNOUNCED) |
| `wu:Khatia Buniatishvili@2026-11-11` | Khatia Buniatishvili | 11-11..11-23 | 上海/广州/深圳/北京/西安/南京 | — |

真实来源 evidence：news_1436 明确文载 "Gerstein 将于 18 号天津、20 号西安、22 号上海、24 号广州、26 号深圳收官首巡"，并给出 `星辰与诗篇——基里尔•格斯坦钢琴独奏音乐会-天津大剧院`、`星海音乐厅` 等实名场馆票链。**各城市分别核验，不因某城已有场次推断其他城。**

## 二、逐城场次确认（用现有官方场馆/主办方来源，非推断）

| 项目 | 城市 | 官方来源确认的具体场次 | 结论 |
|---|---|---|---|
| Gerstein | **广州** | **xinghai:21920** `基里尔·格斯坦钢琴独奏会`，星海音乐厅(交响乐演奏大厅)，2026-09-24 20:00 | ✅ **已确认场次**（官方 venue 源与 news_1436 的"24 号广州"一致） |
| Gerstein | **深圳** | **szyyt:100001012253485** `星辰与诗篇——基里尔•格斯坦演绎李斯特`，深圳音乐厅，票链与天津票名同标题 | ✅ **已确认场次**（同标题 recital；szyyt fixture 快照日期 09-21 vs 文章 09-26，如实标注快照漂移） |
| Gerstein | 上海 / 天津 / 西安 / 北京 | 现有 venue 源 fixture 中无对应 Gerstein 具体场次（上海音乐厅 fixture 仅 2 个非本巡演项目；tjyy8 天津大剧院 fixture 为 12-11 非本人场次） | ⏳ **仅宣传/城市线索**（STOP_CONFIRMED 来自 Wu 源，无官方 event 佐证；北京为 ANNOUNCED 未确认——逐城，不推断） |
| Khatia | **广州** | **xinghai:22010** `卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会`，星海音乐厅，2026-11-12 | ✅ **已确认场次** |
| Khatia | **深圳** | 深圳音乐厅 `卡蒂雅•布尼亚季什维莉钢琴独奏音乐会`，真实日期 2026-11-13 | ✅ **已确认场次**（已在 M4 推荐链，见 §五） |
| Khatia | 上海/北京/西安/南京 | 现有 venue 源 fixture 无对应具体场次 | ⏳ 仅线索（逐城不推断） |

**明确区分**：已确认场次（官方 source concrete event）✅ vs 尚未确认城市（有 Wu 城市线索但无官方 event）⏳ vs 仅宣传线索城市（如北京 Gerstein=ANNOUNCED）。

## 三、P6-B 证据流转（真实字段事实 → P2 Claim → P3 Assessment）

对 Gerstein+Khatia 两个项目（12 条 PROJECT_LEAD 发现，6 城）经 P6-B `DiscoveryFactClaimAssessor`：

```
by_class: PROJECT_LEAD=12
Claims: 60   Assessments: 60
```

- 真实字段事实（`discovery_city` / `discovery_date_range` / `discovery_url` / `discovery_identity` / `discovery_kind`）写入 P2，P3 评估生成（发现层谓词，与 Event 层隔离）。重复运行幂等（P6-B 记账表），不重复。
- 无字段不产生虚假 Claim（空事件源零新增）。

## 四、P6-C Project–Event 关联（候选 vs 正式，严格分离）

真实候选（真实 P1 项目 × 真实官方 venue event_ref）：

```
wu:Kirill Gerstein@2026-09-16 | xinghai:21920      | same_city+window+artist   (候选)
wu:Kirill Gerstein@2026-09-16 | szyyt:100001012253485 | same_city+window+artist (候选)
wu:Khatia Buniatishvili@2026-11-11 | xinghai:22010 | same_city+window+artist   (候选)
wu:Khatia Buniatishvili@2026-11-11 | szyyt:d24cf32b36e8cf93 | same_city+window+artist (候选)
（另含 4 条 weak city-only 线索，如实标注）
candidates = 8   formal = 0
ownership formal attempt: formal_added = 0, formal_count = 0
```

**Ownership 校验（诚实结论）**：对上述真实 Project–Event 关系，**在 P2 中不存在任何可验证的 `project_ownership` Claim**（现有 production Adapter 均不产出该归属谓词；P6-C 只查找并校验既有归属证据，不自动生成）。因此正确结果 = **全部保留为候选（8），正式 Link = 0，不生成虚假归属/不放行无证据正式关联**。这符合 P6-C/C2 边界："没有有效 Ownership 证据的候选，保留为候选，不建立正式 Link"。

## 五、对推荐数据的真实增量（诚实评估，不包装）

当前 M4 正式指针 `20261210-145414-247553`（窗口 12-10 → +30 天）：

- **Gerstein 广州/深圳场次**（09-24/09-21）为 **9 月已过场次**，不在当前窗口内 → **对当前指针无推荐增量**（它们只会在其落点窗口被推荐，本报告不改指针）。
- **Khatia 深圳场次**（`szyyt:d24cf32b36e8cf93`，真实 2026-11-13）**已存在于当前 M4 推荐**（source=szyyt, city=深圳）→ **无增量**，但这是"真实 Project(Khatia)→已推荐 Event(深圳)"的正向确认，说明跨来源证据链成立。
- **Khatia 广州场次**（`xinghai:22010`，11-12）当前 M4 未见（星海源）→ **潜在未来增量**（若该源进入 Event/M4 主链且落点窗口到来，可新增推荐）；本报告不擅自发布指针或改写 M4。

**结论：本次真实样本验证未产生可发布的推荐增量**（相关已确认场次为已过、或已在链、或尚在未来窗口）。如实报告，不包装。

## 六、真实业务价值与缺口（不自夸）

真实增量价值 = **跨官方来源的 Project–Event 逐城证据确认**（广州/深圳的 Gerstein、Khatia 四场真实 concrete event 经 P6-B/C 形成可追溯候选 + 证据），而非推荐条数。

**真实业务缺口（诚实）**：
1. **归属 Claim 供给缺位**：正式 Project–Event Link 需要的 `project_ownership` 归属证据，现有来源均未产出（P6-C 已把"校验+落 Link"打通，但缺"主张生成"一环）。这是下一项由真实结果引出的**关键**工作。
2. **部分城市无官方 event 佐证**：上海/天津/西安（Gerstein）与上海/北京/西安/南京（Khatia）在现有 fixture 中无对应官方具体场次 → 仍需逐城官方源采集（如上海音乐厅/天津大剧院/西安 source），但**不为增量开发新 Adapter**——只在该源已存在时补采集。

## 七、下一项由真实结果引出的具体工作

1. **给"归属 Claim 主张"补一条最小通道**（可选，需 Owner 决策）：在没有来源明确陈述归属时，P6-C 已经正确地只留候选；若要让正式 Link 可用，需由明确声明归属的官方来源（如 news_1436 的巡演文/票链）生成 `project_ownership` Claim。**这是唯一必要的未来改进方向**，本报告未擅自实现（避免"为了增量而造证据"）。
2. **补真实上海/天津/西安官方 event 采集**：复用各自既有 Adapter 的实时抓取，验证 Gerstein 剩余确认城市的具体场次（不做数量优先，逐城核验）。
3. 待上述具备后，重新评估各场次在各自落点窗口内的**真实推荐增量**并更新指针（本报告不动指针）。

---

## 八、边界与合规确认

- 未新增架构层 / 未创建 P7；未改 Frozen Core、Event/M4 主链；未自动跨来源合并 Event；未改正式数据库、正式运行目录、`current_run`；未为增量开发新 Adapter；未推送 GitHub。
- 未重复已通过的全量测试或架构审计；本报告为只读真实样本验证。
- 工作区无代码改动（`git status` 洁净，仅预存在未追踪 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`，未触碰）。
