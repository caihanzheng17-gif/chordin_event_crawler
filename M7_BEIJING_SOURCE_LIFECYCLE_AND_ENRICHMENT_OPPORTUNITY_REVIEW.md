# M7_BEIJING_SOURCE_LIFECYCLE_AND_ENRICHMENT_OPPORTUNITY_REVIEW

**任务类型**：只读综合评估（五层来源处理链 × 字段补全机会 × 剩余优先级 × 北京阶段关闭）
**执行者**：Claude（综合）
**基准日期**：2026-12-04
**正式基线**：`20261204-161151-474484`（live today=2026-12-04）

**性质**：只读。未改代码、未改正式数据/Observation/Event/M4/`current_run.json`；未执行重采集或发布；未改 Notion；未重做已完成的北京数据质量审计；未重查 NCPA 详情页；未要求每源实现完整五层；未新增抽象/模块/开发任务。

---

## 0. 最终状态

**`REVIEW_COMPLETE`** — 本评估的四个必需部分（五层能力矩阵 / 字段补全机会矩阵 / 剩余优先级清单 / 北京阶段关闭条件与结论）全部完成，结论均有已交付专项报告 + 正式基线数据支撑。

> 注：「REVIEW_COMPLETE」指**本综合评估交付物已完成**。并不等于「北京阶段可关闭」——北京阶段存在 **1 个待决策的 P0**（BMH 重采集正式 re-delivery，见 §4.1），该 P0 应作为**关闭前决策项**处理，而非本评估的完成度。二者的区别在 §5 详述。

---

## 1. 依据与口径

**参考的既有专项报告**（本报告为综合，不重做）：
1. `M7_BEIJING_FORMAL_DATA_QUALITY_ASSESSMENT.md`（DP，正式基线三源逐条质量）
2. `M7_NCPA_EVENT_DETAIL_ENRICHMENT_REVIEW.md`（本轮：NCPA 详情补全能力专项）
3. `M7_BMH_RECAPTURE_LATEST_BASELINE_DELTA_REVIEW.md`（DP，BMH 重采集 vs 最新基线增量）
4. `M7_CPO_LEAD_MATURATION_LIVE_TRIGGER_VALIDATION.md`（本轮：CPO 成熟化真实触发现场验证）
5. 其他相关（引用不重查）：`M7_TASK_C_FIX2_CPO_STABLE_SOURCE_ANCHOR.md`、`M7_CPO_UNPUBLISHED_RUNTIME_14_EVENTS_REVIEW.md`、`M7_BEIJING_MUSIC_HALL_SOURCE_URL_REPAIR.md`、`M7_BEIJING_MUSIC_HALL_FORMAL_RECAPTURE_PREPARATION.md`、`M7_CPO_BEIJING_SOURCE_INCREMENTAL.md`。

**正式基线北京投影**（`20261204-161151-474484`，取自 DQ 报告并经本评估核对）：
| 来源 | 投影事件 | 可推荐(VERIFIED+CLASSICAL) | 窗口内 INCLUDED | 窗口内可购 |
|---|---|---|---|---|
| NCPA | 68 | 29 | 20 | 0 |
| CNSO | 17 | 3 | 3 | 0 |
| 北京音乐厅 BMH | 7 | 3 | 1 | **1**（但 source_url 空） |
| CPO | 14(全部 NEEDS_CHECK) | 0 | 0 | 0 |
| Wu Promotion | （全国线索源）— | 0（北京无推荐） | 0 | 0 |

> 窗口语义：INCLUDED = 日期在 2026-12-04 ～ 2027-01-03。可推荐闸门 = VERIFIED × CLASSICAL（DQ §3.1 已证 35/35 无因非关键字段漏荐）。

---

## 2. 来源 × 五层能力矩阵

五层为**责任边界**，不要求每源全实现。用 `✓有（实证）/ △部分或未接线/ ✗无/（—）不适用` 标注，每项附依据。**来源生命周期层需特别说明**：`run_source_tracker.py` 的 `_PROBE_REGISTRY` 当前仅接线 `gzdjy`+`cpo`（实测源码 `scripts/run_source_tracker.py:48-50`），NCPA/CNSO/BMH/Wu **未被接入**该 tracking 探针 ⇒ 这四源没有专门的 CREATED/UPDATED/MATURED/MISSING/AMBIGUOUS 追踪观测（底层 `event_diff`/`event_lifecycle` 原语虽是源无关的，但没有接到这四源的周期性生命周期观测上）。

| 层级 | NCPA | CNSO | BMH | CPO | Wu（全国线索/佐证，勿降格为北京地区） |
|---|---|---|---|---|---|
| **早期发现** | ✓ 日历 Discovery（月度 API，PRODUCT/session）+ 主页轮播详情链接（本轮实测 26 条带标题详情页） | ✓ programme Discovery（新闻/prose → 早期发布）+ 日程页 | ✓ Discovery 列表页（projectRound）| ✓ 季节卡早线索（19 卡，含 2026-27 未来 14 场，probe_cpo 已喂 Tracker）| **✓✓ 核心能力**：新闻+主页 slider 的全国巡演/艺术家/早期项目发现，常早于场馆自宣（真实样本：利谢茨基 12-11 星海，Wu 为佐证）|
| **来源生命周期** | △ 未接 tracker | △ 未接 tracker | △ 未接 tracker | **✓ 已接线**（probe_cpo→CREATED；MATURED 潜伏守卫，本期 `NO_LIVE_TRIGGER`）| △ 未接 tracker（Case E 低频动态发现）|
| **具体场次确认** | ✓ 日历给出 日期+时间+场馆+厅 → VERIFIED 具体场次（29 可推荐），但 program/performers/price/票态 全空、source_url 栏目级 | ✓ 日程卡+逐场详情页 → 3 条 VERIFIED CLASSICAL（program+performers+逐场 source_url 全有）| ✓ projectRounds 日期+场馆+票价+ON_SALE → 3 可推荐 | △ 尚不能：2026-27 **尚无逐场 art_1701 页**，季节卡无钟点 → 14 全 NEEDS_CHECK（0 可推荐）| △ per-stop 仅在官方文章带「场馆 on Nth」时成 Event；仅区间+城市列表时如实 ok_zero |
| **跨来源证据** | ✓ 为同场提供 VERIFIED 时间/场馆佐证（12-12 征途的变幻、12-20 双峰的协奏 与 CPO 同场）| ✓ 为同场提供 program/performers/逐场链接（12-10 Echo Trio 与 BMH 同场，跨源展示重复）| ✓ 为同场提供 ON_SALE+票价（12-10 Echo Trio：BMH ON_SALE vs CNSO UNKNOWN）| ✓ 可佐证（12-12/12-20 由 NCPA VERIFIED 覆盖；跨源 merge 属另一立项，未自动并）| **✓✓ 强佐证**：全国巡演为北京场提供艺术家/巡演证据（跨源佐证，如利谢茨基）|
| **M4 推荐交付** | ✓ 29/20，稳定，但决策信息薄（无价/票态/曲目）| ✓ 3/3 内容丰富但 ticket UNKNOWN / 无价 | ✓ 3 可推荐，**窗口内唯一可购项 source_url 空**（用户点不开）| ✗ 当前 0（全 NEEDS_CHECK）；**未来逐场页发布后经 MATURED 可入推荐** | ✗ 非北京具体场次生产者（全国线索/佐证源）|
| **本阶段结论** | 覆盖主力；缺口=节目/票态（来源能力上限）| 内容质量最佳；缺口=票务（外部边界）| 票态能力最强；缺口=source_url（**P0**）+ 仅 1 条窗口内可购 | 早线索健康；具体场次**待触发**（非故障）| 保持全国发现/佐证定位，**不降格** |

> 五层是责任边界：**不要求也不建议**为 NCPA/CNSO/BMH/Wu 强行补「来源生命周期」tracker 接线（§3/§4 论证其增量价值低、当前无真实触发证据）。

---

## 3. 字段补全机会矩阵

五类机会，每项给出证据/能力/限制/潜在增量价值。

| 字段补全机会 | 适用来源 | 证据 | 现有能力 | 限制 | 潜在增量价值 |
|---|---|---|---|---|---|
| **`REPEAT_OBSERVATION_ENRICHMENT`**（同场后续采集自然出现更多字段）| CNSO、BMH | CNSO 日程卡→详情页随发布逐步给 program/performers；BMH 重采集 `c165c5a8` 已为同一 event 补上真实 source_url（共享 5 事件仅 source_url 变化，其余字段逐字节一致）| 周期性重采集（run_*.py）可对同一 event latest-wins 补字段 | NCPA 日历源稳定，program 不会因刷新自动出现；**需按源评估** | BMH：一次性（source_url 缺口）；CNSO：随发布渐进；NCPA：近似 0 |
| **`DETAIL_PAGE_ENRICHMENT`**（官方逐场详情页补全）| NCPA、BMH、CNSO | **NCPA**：本轮实证主页 26 条详情链接；15/15 用主页 href 日期 GET 200 且**服务端含完整曲目**、wticket pid 与基线 product_id 逐位一致（身份可证）；覆盖 16/23 标题（34/45 窗内记录=76%）。**BMH**：`ycgpxq.shtml?type=pc&projectId&eventId` 为真实逐场详情页（重采集 9/9 HTTP 200）。**CNSO**：逐场详情页已接入（3 条 program 全有）| NCPA 存在**隔离只读补 program 通路**（已验证，`M7_NCPA_EVENT_DETAIL_ENRICHMENT_REVIEW` §5）；BMH 详情页为现成指向 | **NCPA**：主页是**旋转推荐位**、不稳、仅 ~70% 标题；详情页无日期段头（产品级节目），`split_sessions` 不可直接复用；**暂不建议接入 Runtime**（结论强制保留）。BMH：program 解析未接（需新增详情解析）| NCPA：仅 program 可补子集；performers/conductor/价/票态**不可**（结构缺失+wticket 边界）。BMH/CNSO：补 program/票面 |
| **`CROSS_SOURCE_ENRICHMENT`**（他源同场证据）| CPO↔NCPA、BMH↔CNSO | **CPO 12-12 征途的变幻 / 12-20 双峰的协奏** 由 NCPA VERIFIED 带 19:30 覆盖；**12-10 Echo Trio** BMH ON_SALE vs CNSO UNKNOWN（同场不同 F-id，`cross_source_fid_groups=7` 未并）| 跨源匹配旁路已存在（`pipeline/cross_source_matching.py`，独立只读）| **跨源合并属独立立项**；当前展示层会出现跨源重复（如 BMH 082468e8 ↔ CNSO 7f63f8d3），F-id 不自动并 | 高价值但需**独立决策**再动（防误并/去重口径）；不纳入本评估范围 |
| **`EARLY_LEAD_MATURATION`**（早线索→具体场次）| CPO（+Wu 全国巡演线索）| CPO：14 早线索实体已入 Tracker（`concrete=0`）；MATURED 实现为潜伏守卫；**本期现场验证 `NO_LIVE_TRIGGER`**（无 art_1701 逐场页、季节卡无钟点，14/14 concrete=False）。Wu：巡演区间→per-stop 仅当文章带逐场时 | **CPO 成熟化实现已就绪**（`_find_maturation_lead`，键=精确 `(source,event_date,venue)`）| CPO 本期无触发；**`probe_cpo` 仅喂季节卡、无 art_1701 具体场次 probe 通路**——未来逐场页发布后是否触发取决于是否新增该通路（未来接入决策，非本期）| **未来高价值**：CPO 逐场页发布即是 14 条 NEEDS_CHECK 升级 VERIFIED+recommendable 的开关 |
| **`NO_PRACTICAL_PATH`**（无可持续补全路径）| NCPA、CNSO、BMH | 票价/票态在 wticket/外部后段（robots 边界）：NCPA 68/CNSO 17 全 UNKNOWN、price 空；BMH ticket ON_SALE 但 program 缺、source_url 旧批空 | 无（边界外） | 不绕过访问限制；不把 UNKNOWN 伪报 ON_SALE | 当前 0；属来源能力/边界立项，非本阶段可解 |

---

## 4. 剩余工作优先级清单

| 优先级 | 来源 | 问题 | 已有证据 | 下一步动作 | 需代码改动? | 需正式交付授权? |
|---|---|---|---|---|---|---|
| **P0_DECISION_REQUIRED** | BMH | **source_url 正式 re-delivery（`c165c5a8`）**：窗口内唯一可购北京场次 `ff6f2b12`（12-19 盛原勃拉姆斯，ON_SALE ¥99–499）source_url 空 → 用户点不开；7 事件空 URL | 隔离重采集 9 事件 source_url 全真 HTTP 200、58 回归全绿、`INCREMENTAL_VALUE_REMAINS`（102→104 rec，source_url 修复+1 窗内可购卡+1 窗外新）| **负责人决策并授权**：按 live today 窗执行保留式 merged re-delivery；预期成品含 1 条跨源展示重复（12-10 Echo Trio）需展示层知晓 | 否（代码已修，仅接缝）| **是**（live today 窗前移 + 切指针）|
| **P1_ACTIONABLE** | NCPA/CNSO/BMH | **窗口内疑似古典 NEEDS_CHECK 复核**（DQ §4.3）：NCPA 维也纳-柏林合奏团 12-10、北京交响"辞旧迎新"12-21、BMH 两场 12-31 新年（后两者 ON_SALE）| 四条为 NEEDS_CHECK/scope=None，概率古典但无曲目文本 | 只读人工定性这 4 条 → 产出"是否漏推荐"结论；**不急于改闸门**（先防古装/跨界噪声）| 否（只读复核）| 否（结论层）|
| **P2_MONITOR** | CPO | **成熟化触发等待**（不可误判为实现故障）| `NO_LIVE_TRIGGER`；14 早线索健康；未来 art_1701 页发布即开关 | 低频观察逐场页是否发布；发布后重评「具体场次 probe 通路是否新增」| 未来可能（probe 通路）| 未来（入 Runtime/推荐）|
| **P2_MONITOR** | NCPA | **主页→详情 program 隔离补全**：通路已验证但**不建议接 Runtime** | 76% 窗内记录可补 program（仅 subgroup），performers/价/票态不可补 | 保持隔离只读试点候选，等产品/规则决策是否值得推进；不主动改 Runtime | 否（本轮）| 若推进需授权 |
| **P2_MONITOR** | Wu | 全国巡演/艺术家线索为北京提供未来场与前奏（早于场馆自宣）| 真实佐证样本（利谢茨基 12-11）| 维持 Case E 低频发现；为北京场提供佐证 | 否 | 否 |
| **DEFER** | NCPA/CNSO/BMH | 票价/票态补全（外部 wticket/后段边界）、NCPA 全量节目补全（product→ycxm 详情 id 映射不可及）| 均来源能力/边界，`NO_PRACTICAL_PATH` | 不投入；作为独立能力立项评估（与既有 M6/M7 结论一致）| 否（除非立项）| 否 |
| **DEFER** | 跨源 merge | 12-10 Echo Trio 等跨源展示重复的合并/去重（BMH↔CNSO、CPO↔NCPA 同场）| `cross_source_fid_groups=7` 未覆盖、F-id 不同 | 独立跨源 dedup/展示层立项；**本阶段不动** | 否 | 是（如立项）|
| **CLOSED** | NCPA | **source_url 死链诚实降级**：已修复为栏目级 `/ycgp_220/`（非逐场、非缺陷）| DQ §2.1/§4.2 | 无需再处理 | — | — |
| **CLOSED** | NCPA | **NCPA 详情补全能力专项调查** | 本轮完成（可行路径已记录，不接 Runtime 结论明确）| 无需重查 | — | — |
| **CLOSED** | CPO | **本期成熟化触发验证** | `NO_LIVE_TRIGGER` 判据完备（非实现故障）| 无需本期重做 | — | — |

---

## 5. 北京阶段关闭条件与明确结论

### 5.1 客观判断

**北京阶段尚不宜宣布「完全关闭」，但主体目标已达成。** 三个正式来源合计**窗口内 24 条可推荐**（NCPA 20 + CNSO 3 + BMH 1），覆盖稳定、闸门正确（35/35 无因非关键字段漏荐，DQ §3.1 已证）。剩余是**质量/可购性**问题，不是覆盖缺失。

### 5.2 不应成为关闭阻塞项（明确排除）

- **NCPA program/performers/票价/票态补全** —— 来源能力上限 + wticket 边界（`NO_PRACTICAL_PATH`/DEFER），**不阻塞**关闭。
- **CNSO / BMH 票价/票态后段** —— 外部访问边界（DEFER），**不阻塞**。
- **CPO 具体场次 0 推荐** —— 本期无逐场页属**正常信息成熟过程**（`NO_LIVE_TRIGGER`，非缺陷），`P2_MONITOR`，**不阻塞**。
- **Wu 不产北京具体场次** —— 其为全国发现/佐证源，**不应降格**，**不阻塞**。
- 跨源展示重复（12-10 Echo Trio 等）—— 独立展示层立项，**不阻塞**本阶段。
- 建议**不要为了关闭而降低闸门标准**（如把 NEEDS_CHECK 直接提为可推荐），也不要为架构完整性给 NCPA/CNSO/BMH 强补生命周期 tracker 接线。

### 5.3 是否有尚未解决的 P0

**有且仅有一个真正意义的 P0：BMH `source_url` 正式 re-delivery（`c165c5a8`）。**
这是**唯一**「影响真实用户可购体验 + 代码/隔离已就绪 + 只差授权发布」的项：北京窗口内**唯一一条可购**场次（`ff6f2b12`）当前 source_url 为空，用户看到"可售、有价"却无可点链接；而修复（真实逐场链接）已隔离验收通过、`INCREMENTAL_VALUE_REMAINS`。此 P0 **属于决策/授权**，不是数据质量标准降低，也不是可绕过的问题。

### 5.4 唯一最重要的剩余阻塞（如果关闭前须解决）

**BMH 重采集 `c165c5a8` 的正式 re-delivery 授权** —— 这是北京阶段**全部已证实缺口里唯一「现成、即点即通、低风险」**的动作；它不解决 NCPA/CNSO 的能力上限（那些本就归 DEFER），但直接消除"唯一可购北京场次不可点击"这一**真实用户体验阻断**。北京阶段应在该决策落地（执行保留式 merged re-delivery 并处理其引入的跨源展示重复）后视为可关闭；其余 P1–P2 均不构成关闭阻塞。

---

## 6. 结论汇总

- **五层能力**：NCPA（覆盖主力，具体场次确认强、字段薄）、CNSO（内容最完整、票务边界）、BMH（票态最强、source_url P0）、CPO（早线索健康、具体场次待触发）、Wu（全国发现/佐证，勿降格）。生命周期 tracker 现仅接线 CPO（本季 `NO_LIVE_TRIGGER`）/gzdjy，其余北京源未接入专用生命周期探针（增量价值低，不强行补）。
- **字段补全机会**：`REPEAT_OBSERVATION`（CNSO/BMH 有，NCPA 近 0）、`DETAIL_PAGE`（NCPA 隔离通路已验证不接 Runtime / BMH 现成 / CNSO 已接）、`CROSS_SOURCE`（高值但需独立立项）、`EARLY_LEAD_MATURATION`（CPO 待触发）、`NO_PRACTICAL_PATH`（票价/票态边界）。
- **优先级**：**P0 = BMH re-delivery 决策**；P1 = 4 条疑似古典复核；P2 = CPO 触发/NCPA 隔离/BMH-CNSO 边界/Wu 佐证；DEFER = 票态/节目能力/NCPA 全量/跨源 merge；CLOSED = NCPA source_url 诚实降级、NCPA 详情调查、CPO 本期验证。
- **北京阶段关闭**：主体目标达成、闸门正确；**唯一剩余 P0 = BMH `c165c5a8` 正式 re-delivery 授权**；关闭前解决该决策即可，其余（NCPA/CNSO/DEFER 能力上限、CPO 待触发、跨源）不构成阻塞。

---

## 7. 本次未做 / 无法确认（诚实留档）

- 未重做 DQ 已完成的逐条质量核对、未重查 NCPA 详情页、未重新采集/发布（均按要求）。
- BMH `c165c5a8` 合并后的真实投影数据以既有隔离报告为据，未重新联网验证（禁止重采集）。
- 跨源展示重复（12-10 Echo Trio）的展示层去重/合并策略**未判定**（独立立项；F-id 未自动并）。
- `probe_cpo` 未来是否新增「具体场次(art_1701) probe 通路」**未决**（本期无触发场景，属未来接入决策）。
- 4 条疑似古典候选（DQ §4.3）的真实音乐范围**未做外部定性**（只读口径，建议 P1 只读复核）。
- 上海/深圳/其他来源不在本评估范围。

---

*Claude，只读综合，未改动任何代码/数据/配置/指针，未执行任何采集或发布。*
