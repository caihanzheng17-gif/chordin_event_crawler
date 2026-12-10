# M7_GUANGZHOU_CROSS_SOURCE_MATCHING_VERIFICATION — 广州 GSO × 星海音乐厅跨来源候选匹配验证

- 日期: 2026-12-02（today=2026-12-02；各 run 显式 --today 保证确定性）
- 类型: 候选匹配验证（只读，非自动去重）
- 对象: 既有 `pipeline/cross_source_matching.py`（M7 只读候选层, `MATCHING_RULE_VERSION=1.1.0-provisional`）+ `scripts/build_cross_source_matches.py`
- 边界遵守: **未改任何文件**；不改 Frozen/identity/dedup/Event/推荐；不自动合并、不删 Observation；不因 ON_SALE 判定同场；不改 UNKNOWN；未发布、未动 `current_run.json`；未扩展架构（仅给最小设计建议）

---

## 0. 结论速览

| 判定项 | 结果 |
|---|---|
| 现有 M7 只读候选层能否识别这 14 场重复推荐 | ❌ **不能** |
| 识别率 / 误匹配率 / 漏匹配 | **0/14（0%）；误匹配 0；漏匹配 14**（另有 01-01 也被候选层判 NOT_MATCHED，但由精确 F-id 投影折叠处理，不重复入候选） |
| 最有效证据字段 | 指挥 + 独奏家（跨字段/乱序/转写容忍）；日期/时间/场馆一致；**厅别 token 须先归一** |
| 是否需要最小增量扩展 | ✅ **是**（见 §5） |
| 后续推荐展示层消费方式 | 见 §6 |

根因（双因叠加，且第一因先发）：
1. **厅别硬阻断**: GSO `venue_hall=交响乐厅` vs 星海 `交响乐演奏大厅` 是同一物理厅（星海音乐厅·交响乐演奏大厅）但 token 不同；候选层 `_HALL_ALIASES` 仅覆盖「上海东方艺术中心」，未覆盖星海 → **全部 16 场（含 01-01）在 `hall_conflict` 硬阻断处即 `NOT_MATCHED`，name_sim 甚至未计算（None）**。
2. **泛名/主题名命名差异**: 即便修好厅别，GSO `乐季音乐会 6` 型泛名 vs 星海 `黄屹×蒂博戴…` 主题名 `name_sim<0.6` → 仍 `NOT_MATCHED`（`name` 硬冲突）。现有层对命名差异的弱区（[0.6,0.8)）只接受"双名内嵌同一乐团 token"佐证，而乐团 token（广州交响乐团）在 GSO 的 `performers` 字段而非名称 → 不触发。

---

## 1. 现有候选层机制（核对设计文档 + 代码）

`cross_source_matching.py` 对一对跨源 Event（只读、纯函数 `match(left,right)`）：
- **硬阻断（任一触发即 NOT_MATCHED，先于名称比较）**: 日期缺失/冲突、canonical venue 不同、canonical hall 均存在但不同、双端具体 start_time 不同。
- 槽位无硬冲突 → 计算 `name_similarity`（`dedup.clean_title` + 去装饰符 + `similarity`）：
  - `sim≥0.8` 且时间确认 → SAME_EVENT（辅字段冲突降级 POSSIBLE_MATCH）
  - `[0.6,0.8)` 且双名内嵌同一 `KNOWN_EMBEDDED_GROUPS` 乐团 token 且时间确认 → SAME_EVENT，否则 POSSIBLE_MATCH
  - `<0.6` → NOT_MATCHED(`name`)
- **辅助字段（performers/program/conductor）仅用于"冲突降级"**（`_aux_conflict` 双端都 present 且相似<0.4 → 降级），**从不用于向上佐证**。
- `_HALL_ALIASES` 目前仅 `上海东方艺术中心`。

---

## 2. 实证：对 16 场 GSO↔星海同场逐对 `match()`

输入 = run_gso/run_xinghai 真实运行 NDJSON（`. _m7_gso_onb_real` / `._m7_xh_onb_real`），today=2026-12-02。逐日期配对（同一天+同时刻20:00+星海音乐厅；以指挥/独奏家交叉确认同场）：

| 日期 | GSO 名 | 星海名 | 现有层 verdict | name_sim | 硬冲突 |
|---|---|---|---|---|---|
| 2026-12-18 | 乐季音乐会 6 | 黄屹×蒂博戴 法式璀璨浪漫夜 | NOT_MATCHED | None | **hall** |
| 2026-12-24 | 乐季音乐会 7 | 余隆的柴科夫斯基协奏曲之夜 | NOT_MATCHED | None | hall |
| 2027-01-01 | 2027（第 35 届）广州新年音乐会 | 2027（第35届）广州新年音乐会 | NOT_MATCHED | None | hall |
| 2027-01-10 | 乐季音乐会 8 | 丁嘉滢携手长笛之王帕胡德 | NOT_MATCHED | None | hall |
| 2027-03-06 | 乐季音乐会 9 | 德彪西与拉威尔的梦幻交响 | NOT_MATCHED | None | hall |
| 2027-03-14 | 乐季音乐会 10 | 黄屹携手卡瓦科斯 | NOT_MATCHED | None | hall |
| 2027-03-27 | 乐季音乐会 11 | 拉赫林的马勒第一交响曲 | NOT_MATCHED | None | hall |
| 2027-04-02 | 乐季音乐会 12 | 余隆的柴科夫斯基第六交响曲 | NOT_MATCHED | None | hall |
| 2027-04-17 | 乐季音乐会 13 | 彼得·弗洛的布鲁克纳第四交响曲 | NOT_MATCHED | None | hall |
| 2027-04-23 | 乐季音乐会 14 | 交响巴赫 | NOT_MATCHED | None | hall |
| 2027-05-05 | 特别制作 乐季音乐会 15 | 黄屹×戈埃内×音乐永恒合唱团演绎肖斯塔科维奇第十三 | NOT_MATCHED | None | hall |
| 2027-05-14 | 乐季音乐会 16 | 阿尔班·格哈特演绎舒曼大提琴协奏曲 | NOT_MATCHED | None | hall |
| 2027-06-06 | 乐季音乐会 17 | 安德里斯·波嘉演绎柴科夫斯基 | NOT_MATCHED | None | hall |
| 2027-06-11 | 乐季音乐会 18 | 柴科夫斯基与肖邦 | NOT_MATCHED | None | hall |
| 2027-07-09 | 乐季音乐会 19 | 黄屹×张昊辰×上海四重奏 | NOT_MATCHED | None | hall |
| 2027-07-16 | 广州交响乐团2026/2027音乐季闭幕音乐会 | 闭幕音乐会 余隆的马勒第五交响曲 | NOT_MATCHED | None | hall |

**16/16 全 NOT_MATCHED，且全因 hall 硬阻断先发**（name_sim=None）。`canonical_venue_and_hall('星海音乐厅','交响乐厅')→('星海','交响乐厅')`；星海侧 `→('星海','交响乐演奏大厅')`；venue 相等（星海）通过，但 hall 不等 → `hall_conflict`。

**build 全量复跑**：GSO×星海（66 事件）→ `0 SAME_EVENT/POSSIBLE_MATCH`；再并入深圳（szso/szbo/szyyt×2, 118 事件 6 runs）→ 仍 `0`。**误匹配 0、真阳性 0**。

---

## 3. 任务专项核查

- **14 场可推荐重复项是否全识别**：❌ **全不识别**（0/14），现有层返回 0 候选。
- **03-14 MIXED 项**：候选层同样因其厅别硬阻断判 NOT_MATCHED，不产生候选 → 与 M4（其星海副本 MIXED 不推荐、仅 GSO 单行）一致，**无错误候选**。正确。
- **01-01 已由精确 F-id 折叠场次**：候选层因 hall 判 NOT_MATCHED → 不写入 sidecar → **不会重复进入候选**（不 double-count）。这一点正确，但达成原因错误（靠厅别误阻断而非"已折叠"标记）。精确 F-id 在 M4 投影层折叠 01-01（F-id 指纹 = city,date,time,venue,event_name，**不含厅别**），与候选层"厅别硬阻断"是两套独立机制。
- **仅同日同场馆、实际不是同一场的误匹配**：现有层 0 匹配 → **无此类误匹配**。但需注意 03-06/04-17/06-06 等指挥转写差异（西尔凡·坎布雷林 vs 西尔万·康布勒兰 等）在"更宽松的佐证规则"下是**误匹配风险点**，须靠独奏家/场次多样性防误。

---

## 4. 最小设计建议（只读评估，未实施）

要让候选层覆盖广州双源重复，需**两项最小增量**（均在现层 Δ 范畴，不改 Frozen/dedup/identity）：

**A. 厅别 token 归一（先决，解锁所有 16 场）**
向 `_HALL_ALIASES` 增补星海音乐厅 → `{"交响乐厅":["交响乐厅","交响乐演奏大厅"], "室内乐厅":["室内乐厅","室内乐演奏大厅"]}`（或按 GSO 短形式=canonical）。另调查 二沙岛艺术公园/主舞台 是否需别名。此改解锁 01-01 → `sim≥0.8` → SAME_EVENT。

**B. 人员佐证升级（解锁 14 泛名场）**
现层只用 perform/program/conductor 做**冲突降级**。改为：在 `sim<0.6`（现判 NOT_MATCHED）时，若 **指挥或独奏家** 在双端**交叉匹配**（乱序/转写容忍/`•`↔`·` 归一/跨字段如 GSO.soloists↔XH.conductor），则升级为 **POSSIBLE_MATCH（≥可人工复核）**；配合日期+时间+场馆+（归一后）厅别全一致 → POSSIBLE_MATCH 是安全下限，SAME_EVENT 需再加权重。

**实证覆盖（原型计算，非实现）**：
- 仅「厅别别名 + (name≥0.8 或 指挥相等)」→ **12/16**（10/14 重复集）。
- 补「独奏家交叉 + 转写/符号归一（西尔凡=西尔万, 弗洛尔=弗洛, 波嘉=波嘉, ·↔•, 乱序 曾韵王雅伦 / 王雅伦曾韵, GSO.soloists↔XH.conductor(03-27)」→ **16/16**。
- 4 处仅主将差均可用独奏家/转写闭合（03-06 沙马尤、03-27 沙马尤·拉赫林、04-17 刘孟捷、06-06 曾韵王雅伦）。

**风险提示**：B 的「指挥/独奏」佐证必须与"同日同场馆同厅+场次单一"关联，否则不同场次偶同人（少见）可误升。建议升到 **POSSIBLE_MATCH（候选复核）**而非直接 SAME_EVENT，除非再加 program/作品佐证或场次多样性确认。

---

## 5. 推荐展示层如何消费候选关系（避免重复展示+保留双源证据）

- **展示**：主链按 `event_id`（精确 F-id 投影）为一单位；对候选层判定的 POSSIBLE_MATCH/SAME_EVENT 跨源对，合并为**同一条推荐展示**，避免双行并出。
- **优选可行动副本**：同一场多个来源记录时，展示选择**票态更可行动/字段更全/数据更 VERIFIED** 的副本作为默认详情（广州=星海 ON_SALE 优于 GSO UNKNOWN），`on_sale` 子集据此。
- **保留双源证据**：不删除任一 Observation/Event；被选副本之外的其他来源记录作为该推荐的 **"来源证据数组"**（source/source_url/event_id 各保留），供溯源与票态对照。
- **不因候选而改票态**：合并只影响展示层去重与默认选择；GSO UNKNOWN 保持 UNKNOWN，不被星海 ON_SALE 覆盖（边界）。
- **实现层面**：候选关系（sidecar match_id）由 M4/推荐层在投影后做"仅展示去重"，不改 F-id、不改事件持久层。

---

## 6. 回答任务五问

1. **现有 M7 只读候选层能否识别这 14 场？** ❌ 不能。双因：厅别硬阻断（先发）+ 泛名 name_sim<0.6。实测 0 候选。
2. **识别率/误匹配/漏匹配**：识别 0/14（0%）；误匹配 0；漏匹配 14（根因同上；01-01 由 F-id 折叠处理，不在候选层重复入列）。
3. **最有效证据字段**：指挥 + 独奏家（交叉/乱序/转写容忍）；佐以日期+时间+场馆+厅别归一。GSO `performers`=乐团（广州交响乐团）可作团体级佐证，双源一致。
4. **是否需要最小增量扩展**：✅ 是——A 厅别别名（先决）+ B 人员佐证升级（sim<0.6→POSSIBLE_MATCH），见 §4。**未实施**（边界）。
5. **展示层如何消费**：候选对合并为单条展示、选 ON_SALE/全/VERIFIED 副本为默认、其余作为证据数组保留、不因候选改票态，见 §5。

## 附：产物
- `._m7_csm_gz/cross_source_matches.json`（GSO×星海, match_count=0）
- `._m7_csm_gz/cross_source_matches_sz.json`（+深圳, match_count=0）
- 全量测试基线不变（未新增/改动代码）。未发布、未动 current_run。
