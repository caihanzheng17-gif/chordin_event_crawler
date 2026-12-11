# M7 CPO Lead Maturation 真实触发现场验证（只读）

- 任务类型：**现有实现的真实场景验证**（非新功能开发）
- 执行日期：2026-12-04（本环境当前日期，与任务基准一致）
- 唯一结论：**`NO_LIVE_TRIGGER`** —— **本期没有新的成熟证据**（具体原因见 §5）
- 性质：只读。未新增功能/未重构/未创建或修改正式 Event/未改动 NEEDS_CHECK、推荐、票态等正式数据/未写入正式 NDJSON、M4 或正式交付/未扩展为全来源生命周期审计。仅以现有实现（`source_tracker.reconcile` + `probes.probe_cpo`）对**当前 live 官方数据**做一次现场验证（临时隔离 SQLite，非正式存储）。

---

## 0. 结论速览

| 核对项 | 结果 |
|---|---|
| 现有实现（Lead Maturation） | `source_tracker._find_maturation_lead` / `reconcile`，键 = 精确 `(source,event_date,venue)` |
| 当前 14 条 NEEDS_CHECK / 早线索 | 仍是早线索（`concrete=0`，`start_time=None`），现状不变 |
| 本期是否出现新的成熟证据（具体场次/逐场页） | **否**：主页 discover 0 个 `art_1701` 逐场页；季节卡无钟点 |
| 本期是否出现新乐季计划/项目页/详情页 | **否**：仅新增 2 条乐团新闻（非演出安排） |
| 现有实现识别结果 | 对 live 数据 re-probe → 14 早线索全 `CREATED`/`UNCHANGED`，**0 触发、0 MATURED、0 `_matured_to`** |
| **唯一结论** | **`NO_LIVE_TRIGGER`** |

---

## 1. 背景与现有实现（验证对象）

CPO 当前有 **14 条 `NEEDS_CHECK`** 记录（2026-12-12 征途的变幻 → 2027-06-26 音乐季闭幕），全部来自官方 2026-27 音乐季日程文章 `http://www.cpolive.com/art/2026/9/18/art_1694_49322.html`（见 `M7_CPO_UNPUBLISHED_RUNTIME_14_EVENTS_REVIEW.md`）。这些是**季节性早线索**：带 `event_date + venue + 标题 + 指挥/独奏/曲目`，但**无 `start_time`（无钟点）**。

现有成熟化实现（`pipeline/source_tracker.py`，Task C-Fix2，`M7_TASK_C_FIX2_CPO_STABLE_SOURCE_ANCHOR.md`）：
- 触发条件：当一个**具体场次**（`city + event_date + venue + concrete start_time` 全部 present）作为**新键**进入 Tracker，其 `(source, event_date, venue)` **精确匹配恰好 1 个**仍未具体化（无钟点）的早线索 → 判 `MATURED`，写 `_matured_to/_matured_from` 双向关联，且该早线索不被 MARK MISSING。
- 键仅用精确相等三元组 `(source,event_date,venue)`，**绝不用**标题/日期相似度（标题在真实数据 0/17 匹配）。
- 诚实属性（Fix2 §3.3）：**潜伏守卫能力**，当时（2026-12-03）本季尚无任何具体场次供给 → 不触发。

本任务：核验「当前官方来源是否出现能触发现有实现的真实新证据」。

## 2. 核对范围（本次现场检查的官方表面，2026-12-04 live）

| 官方表面 | URL / 方式 | 本次结果 |
|---|---|---|
| 主页（Adapter 的权威 Discovery 入口） | `http://www.cpolive.com/`，`cpo.fetch_homepage` + `discover_program_links` | HTTP 200；**0 个 `art_1701` 逐场页链接** |
| 2026-27 音乐季日程文章（早线索源） | `art_1694_49322.html`，`parse_season_schedule` | HTTP 200 len 31797；**19 卡**，14 未来场全部 `start_time=None` → 早线索 |
| 主页其余 7 条 `art_1694` 文章 | 49320/49321/49323/47631/48477/49494/49495 | 皆为旧季日程或**新闻**，无逐场页、无新乐季计划（见 §3） |
| 逐场 `art_1701` 节目页（具体场次表面） | `discover_program_links`（live） | **0 条**（Adapter 原生入口 0 结果） |

## 3. 是否出现「新的乐季计划、项目页或具体场次详情页」

- **新乐季计划**：**否**。主页 8 条 `art_1694` 中，49320–49323 为既有 2025-26/2026-27 日程；**新增的 2 条 2026-11-04 文章（49494、49495）经 `<title>`/`h1`/正文核验为「乐团新闻」**——《中国爱乐乐团参演纪念长征胜利90周年电视文艺晚会《长征颂歌》》《广电总局学习贯彻五中全会会议》，**非演出安排/非日程/不产卡**，`parse_season_schedule` 对其返回 0 卡。
- **项目页/逐场详情页（art_1701）**：**否**。Adapter 原生 `discover_program_links` 对 live 主页返回 **0**；逐一探测旧/新序号 407…500 的 `art_1701_<id>.html` 全 **HTTP 404**。**2026-27 逐场节目页仍未发布**（与 2026-12-02 报告一致）。因此**具体场次表面不存在**。
- 唯一「变多」的入口是新闻文章，无关成熟化。

## 4. 是否存在「同一稳定来源锚点从早线索演进为具体场次」的真实证据

- **不存在**。同一日 live 复解析季节卡，14 张未来卡（12-12→06-26）**逐张 `start_time=None → concrete=False → data_status=NEEDS_CHECK`**（§2 表、本次实测 14/14 全 False）。
- 早线索的 `(source,event_date,venue)` 三元组与 Tracker 内 14 条实体**逐条一致**（同一季节文章、同一日期场馆）。
- 季节卡数据结构（`SeasonCard` 无 `start_time` 字段，`season_card_to_event` 显式 `start_time=None`）**结构上不可能**成为具体场次。故「同锚点演进为具体场次」在本期不存在。

## 5. 现有实现识别结果（现场运行，临时隔离库）

用现有 `probes.probe_cpo` + `pipeline.source_tracker.reconcile` 对**当前 live 季节文章**在**临时 SQLite**（`tempfile.mkdtemp`，非正式存储，未写任何正式 data）连续两次 reconcile：

```
P1 outcome=RECORDS_PRESENT snapshots=14   -> triggers=[new_early_lead ×14]
P2 outcome=RECORDS_PRESENT snapshots=14   -> triggers=[]  (re-probe 现行数据)
changes(kind)  : CREATED ×14（无 MATURED/AMBIGUOUS/UNCHANGED 额外行）
entities 带 _matured_to : 0
```

即：现有实现对**现行 live 数据**的判定是 **14 个早线索（CREATED）、重跑无任何触发、无成熟化关联** —— 与「无具体场次进入 Tracker」完全一致，**无假阳性**。

### 为何触发（也即「无触发」的成因，诚实区分）

按任务要求的三种情形严格区分：
1. **本期没有新的成熟证据** —— ✅ **是**（核心情形）。无任何 `art_1701` 逐场页、季节卡无钟点，**无具体场次可进入 Tracker**。
2. **有新证据但现有实现无法识别** —— ❌ 否。本期**没有**产生任何新的具体场次证据，谈不上「有而识别不出」。
3. **证据不足无法判断** —— ❌ 否。对「无触发」的判定有充分、可复验的页面/解析/运行证据。

另有**一个前瞻性说明（非本结论的判定依据）**：现 `probe_cpo` 只喂**季节卡**（早线索），从**不**喂 `art_1701` 逐场页。因此即便将来逐场页发布，要在本实现内触发 `MATURED`，仍需一条「把具体场次快照送入 Tracker」的 probe 通路（当前 `probe_cpo` 无此路径）。这属于**未来接入方式**，与本「本期无真实触发」结论**无关**——本期连具体场次本身都不存在。

## 6. 结论

### `NO_LIVE_TRIGGER`（本期没有新的成熟证据）

- **检查范围**：live 主页（Adapter 原生 Discovery）+ 8 条 `art_1694` 文章逐一解析标题/正文 + `parse_season_schedule` 复解析季节卡 + `discover_program_links` 探测逐场页 + `art_1701_<id>` 抽样探测。
- **证据**：
  1. 主页 `discover_program_links` = **0** 条 `art_1701` 逐场页（Adapter 权威入口）。
  2. 季节卡 live 复解析 = 14/14 未来场 `start_time=None`（早线索，`NEEDS_CHECK`），`SeasonCard` 结构无钟点。
  3. 新增 `art_1694` 49494/49495 **为新闻**，非日程/项目页。
  4. 现有实现现场运行 = 14 早线索、重跑 0 触发、0 `MATURED`、0 `_matured_to`。
- **现有实现判断**：正确守卫、无假阳性；在「无具体场次供给」下不误触发，符合其设计意图。
- **结论依据**：SD既无新的具体场次、也无新的乐季/项目/详情页；同一稳定锚（季节卡 `(source,event_date,venue)`）保持早线索不变。**本期无可触发成熟化的真实证据。**

## 7. 留档 / 无法确认事项

- 官方站点为 HTTP（`cpolive.com`，非 HTTPS），无证书校验，以内容为据；本次为单次低频 GET 快照，不排除极低频内容变动。
- 未来逐场页一旦发布，是否并入 Tracker 触发 `MATURED` 取决于是否新增「具体场次 probe 通路」（当前 `probe_cpo` 仅喂季节卡）；此为**未来接入问题**，非本期结论。
- 未对任一正式数据、M4、NDJSON、指针做任何改动；临时验证库已用后即弃。

## 8. 证据路径

- 现有实现：`chordin_event_crawler/pipeline/source_tracker.py`、`chordin_event_crawler/sources/probes.py::probe_cpo`
- CPO 解析：`chordin_event_crawler/sources/cpo.py`（`SeasonCard`/`parse_season_schedule`/`discover_program_links`）
- 现有早线索实体（Tracker demo）：`._m7_source_tracker_demo/tracker.sqlite`（14 条 `cpo:...`，`concrete=0`）
- 14 条 NEEDS_CHECK 复核依据：`M7_CPO_UNPUBLISHED_RUNTIME_14_EVENTS_REVIEW.md`、`._m7_cpo_verify/real-audit/cpo-7c5d8ef…ndjson`
- 实现设计与诚实属性：`M7_TASK_C_FIX2_CPO_STABLE_SOURCE_ANCHOR.md`
- Live 表面（2026-12-04）：`http://www.cpolive.com/`、`…/art/2026/9/18/art_1694_49322.html`、主页 8 条 `art_1694`（含新增新闻 49494/49495）

---

本任务为只读验证，未产生任何代码/正式数据改动；按要求完成后停止。
