# M7_BEIJING_FORMAL_DATA_QUALITY_ASSESSMENT

**任务类型**：只读数据质量与推荐资格评估
**执行者**：DP
**基准日期**：2026-12-04
**正式基线**：`20261204-161151-474484`

---

## 0. 摘要（TL;DR)

以正式基线 `20261204-161151-474484` 为唯一数据依据，对北京三个正式来源（NCPA、北京音乐厅、CNSO）完成逐条核对。核心结论：

- **北京正式来源投影 92 事件**（NCPA 68、CNSO 17、北京音乐厅 7），其中 **35 条可推荐**（全部 VERIFIED + CLASSICAL），57 条 NEEDS_CHECK 不入推荐。
- **窗口内（INCLUDED）北京可推荐 24 条** = NCPA 20 + CNSO 3 + 北京音乐厅 1。
- **窗口内可购（INCLUDED ∩ saleable）北京仅 1 条** = 北京音乐厅 `ff6f2b12`（盛原勃拉姆斯 12-19），且该条 **source_url 为空**（北京音乐厅空 URL 旧缺陷）→ 用户唯一可购北京场次无法从推荐位点开。
- **三个真实、影响推荐质量的问题**（按优先级）：
  1. **北京音乐厅 7 事件 source_url 全空**（含 1 条窗口内可购项）——代码已修复、隔离重采集 `c165c5a8` 已就绪，但**尚未正式 re-delivery**（本基线仍是旧采集 `f8893688`）。
  2. **NCPA 全量 68 事件（含 29 可推荐）字段单薄**：ticket UNKNOWN、price/program/performers/conductor 全空；source_url 仅为栏目级 `/ycgp_220/`（诚实降级，非逐场）。
  3. **窗口内存在若干疑似古典候选被 NEEDS_CHECK 排除**（维也纳-柏林爱乐合奏团 12-10、北京交响乐团"辞旧迎新" 12-21、北京音乐厅新年音乐会 ×2 12-31），可能有漏推荐。
- **CNSO 质量最佳但票务能力不足**：3 条窗口内可推荐均 ticket UNKNOWN、price 空（wticket 外部门票后段不可达），程序/演出者/逐场 source_url 完整。

---

## 1. 统计口径与正式基线

- **唯一正式数据依据**：`M4_S3_RUNS/20261204-161151-474484/`（`current_run.json` 指向，generated 2026-12-04 16:11:51，local_today=2026-12-04，window 30 天）。
- **交付统计（manifest 原值）**：runs_rebuilt=12，observations=638，events_projected=578，recommendable_rows=102；INCLUDED 53 / OUTSIDE_WINDOW 49；cross_source_fid_groups=7；on_sale_subset_count=14。
- **重建核对**：对 manifest 的 12 条 input NDJSON 经共享 `sqlite_store.rebuild` 重建，输出与 manifest 完全一致（12/638/578），证明下列按来源统计可追溯到交付实际投影，非隔离报告混入。
- **北京来源判定**：投影表中 `source ∈ {NCPA, cnso, 北京音乐厅}`（北京音乐厅 input = `_____-f8893688...`）。
- **窗口语义**：INCLUDED = 事件日期在 `(today, today+30天]` 即 2026-12-04 ～ 2027-01-03；在此之外的未来可推荐事件为 OUTSIDE_WINDOW。
- **证据级别**：本基线三源均为 REAL_RUNTIME。

---

## 2. 按来源数据质量结果

### 2.0 总览表（投影口径，来源=基线输入）

| 来源 | 投影事件 | 可推荐(VERIFIED+CLASSICAL) | 窗口内 INCLUDED | 窗口内可购(INCLUDED∩saleable) |
|---|---|---|---|---|
| NCPA | 68 | 29 | 20 | 0 |
| 中国国家交响乐团 cnso | 17 | 3 | 3 | 0 |
| 北京音乐厅 | 7 | 3 | 1 | **1** |
| **合计** | **92** | **35** | **24** | **1** |

> 说明：58/92 的差值（578−92=486）为上海/深圳/其他来源；fid_groups=7 的跨源合并均发生在非北京来源之间，不影响三源计数。

### 2.1 NCPA（国家大剧院）— 68 投影 / 29 可推荐

**投影构成**：70 条观测 → 68 唯一事件（2 条同（日期,名称）重复观测被去重：原创舞剧《锦鲤》2026-11-29 ×2、瓦因施泰因钢琴 I/II/III/IV 12-05 ×2），与交付投影 68 一致。

**字段完整度（全 68 事件）**：

| 字段 | 有值 | 缺失 | 备注 |
|---|---|---|---|
| ticket_status | 0 | 68 | 全 UNKNOWN（wticket 购票页边界禁止，无法确认） |
| ticket_price | 0 | 68 | 全空 |
| program | 0 | 68 | 全空 |
| performers | 0 | 68 | 全空 |
| conductor / soloists | 0 | 68 | 全空 |
| source_url | 68 | 0 | **但 68 条全为同一栏目级链接** `/ycgp_220/`，非逐场 |
| venue_hall | 68 | 0 | 全有（音乐厅/戏剧场/歌剧院/小剧场） |

**data_status / music_scope**：30 观测 VERIFIED + CLASSICAL（去重后 29 事件）→ 全部可推荐；40 观测 NEEDS_CHECK（music_scope=None，多为话剧/舞剧/歌剧/戏曲，正确不入推荐）。

**推荐状态（29 可推荐）**：INCLUDED 20，OUTSIDE_WINDOW 9（9 条 OW 中 8 条为《魔笛》+1 条安德谢夫斯基，均 11-24~11-29 过去窗）。

**关键事实**：
- NCPA 每观测的 record 级 `source_url` 实为 `/ycxm/<YYYYMM>/t<date>_<product_id>.html`（product_id 误入 ycxm 详情槽位的**死链**，抽样 404），`event_json.source_url` 则为栏目级 `/ycgp_220/`（200 稳定），投影采用 event_json 值 → `/ycgp_220/`。这是 M6 NCPA source_url 修复的正确诚实降级，**不是数据丢失缺陷**（详见 §4.2）。
- **窗口内 20 条全部 ticket UNKNOWN 且可购=0**：可推荐但用户无法从推荐位购票，也无任何内容线索（program/performers 全空）。

### 2.2 中国国家交响乐团 CNSO — 17 投影 / 3 可推荐

**字段完整度（全 17 事件）**：

| 字段 | 有值 | 缺失 | 备注 |
|---|---|---|---|
| ticket_status | 0 | 17 | 全 UNKNOWN |
| ticket_price | 0 | 17 | 全空 |
| program | 3 | 14 | 仅 3 条 VERIFIED 有曲目（结构完善中英双语） |
| performers | 17 | 17 | 全有（多为"CNSO"/"CNSOC"） |
| conductor / soloists | 0 | 17 | 全空 |
| source_url | 17 | 0 | **17 条全为逐场官方详情页**（cnso.com.cn，唯一逐场完整来源） |
| venue_hall | 0 | 17 | 全空（场馆为北京音乐厅，厅级未细） |

**data_status / music_scope**：3 VERIFIED + CLASSICAL → 全部可推荐；14 NEEDS_CHECK（音乐范围未定两种：7 条 scope=None、7 条 scope=CLASSICAL 但 data_status=NEEDS_CHECK——均 2027 年场次）。

**推荐状态（3 可推荐，全部窗口内）**：
1. `7f63f8d315b79ef2` 12-10 回声三重奏莫扎特三重奏（三）— program ✓ performers ✓
2. `20429b4643748339` 12-18 陈美安与CNSO — program ✓ performers ✓
3. `149f7b34c1a37aa3` 12-26 2027新年音乐会 — program ✓ performers ✓

三条均 ticket UNKNOWN、price 空（外部 wticket 后段不可达）。

**质量评价**：三源中**内容字段最完整**（逐场曲目 + 逐场详情链接），但**票务能力完全缺失**（UNKNOWN / 无价）——用户得到的是内容与入口，不是可购票证。

### 2.3 北京音乐厅 BMH — 7 投影 / 3 可推荐

**字段完整度（全 7 事件）**：

| 字段 | 有值 | 缺失 | 备注 |
|---|---|---|---|
| ticket_status | 7 | 0 | **全 ON_SALE**（唯一可采购源） |
| ticket_price | 7 | 0 | 全有（¥80–2027 不等） |
| program | 0 | 7 | 全空 |
| performers | 0 | 7 | 全空 |
| source_url | **0** | **7** | **全空（已知旧缺陷，本基线未修复）** |
| venue_hall | 0 | 7 | 全空 |

**data_status / music_scope**：3 VERIFIED + CLASSICAL → 可推荐；4 NEEDS_CHECK（scope=None）。

**推荐状态（3 可推荐）**：INCLUDED 1（`ff6f2b12` 盛原勃拉姆斯 12-19），OUTSIDE_WINDOW 2（`f0593a0a` 张楚晗 11-22、`5afc121c` 马魏家 11-28，均过去窗）。

**关键事实**：
- **北京唯一窗口内可购项** = BMH `ff6f2b12`（盛原勃拉姆斯 12-19，ON_SALE，¥99–499），但 **source_url 为空** → 用户看到"来源报告可售"却无可点链接。
- 2 条 12-31 新年音乐会（凯旋之夜/拉德斯基进行时，ON_SALE，¥180–2027）为 NEEDS_CHECK，**未进入推荐**（潜在漏推荐，见 §4.3）。
- **注意**：本基线 BMH 数据来源仍是旧采集 `f8893688`（7 事件 source_url 全空）。隔离重采集 `c165c5a8`（9 事件 source_url 全真 HTTP 200）已完成并 READY_FOR_FORMAL_DELIVERY，但**尚未正式 re-delivery**，故本正式基线未体现修复。

---

## 3. 推荐资格问题（Section B）

### 3.1 已确认具体场次但因非关键字段缺失而未入推荐的记录

**判定标准**：任务明确"不要把缺少节目、价格或购票链接自动判定为 Event 不合格"。逐条核对后：

- **CNSO 7 条 scope=CLASSICAL 但 data_status=NEEDS_CHECK 的 2027 场次**（`d809f77d` 极光合唱 07-17、`18b3183f` 浪漫咏叹、`7c41b3ee` 聆听美好、`e666cbd9` 大地诗与歌、`5214c932` 托斯卡、`468bb3e3` 柴科经典、`f1f0c30a` 弦续红楼）：确认为古典但未 VERIFIED（证据不足）→ 不入推荐。**为合理闸门**（闸门=VERIFIED×CLASSICAL），非字段缺失所致。
- **NCPA 40 条 NEEDS_CHECK**：均为非古典（话剧/舞剧/歌剧/戏曲）或古典证据不足 → 不入推荐合理。

**结论**：在"是否已确认具体古典场次"层面，没有因**非关键字段缺失**而丢掉的已确认古典场次；NCPA/CNSO/BMH 的 VERIFIED+CLASSICAL 已全部进入推荐（35/35）。

### 3.2 已入推荐但信息不足以支持用户决策的记录

- **NCPA 20 条窗口内**：ticket UNKNOWN、price/program/performers 全空、source_url 栏目级。用户可获知的仅有"哪天、哪个厅、什么演出名称"，**无票价、无可购状态、无曲目/演出者、无可直达场次页面** → 决策信息严重不足。**EVENT 合格但推荐可消费性低。**
- **CNSO 3 条窗口内**：有曲目/演出者/逐场链接，但 **ticket UNKNOWN + 无价** → 用户无法判断是否可购。
- **BMH `ff6f2b12`**：唯一可购项有票价，但**无链接、无曲目/演出者** → 可购但看不到内容与无法跳转。

### 3.3 因音乐范围或证据不足而 NEEDS_CHECK 的记录

见 §2 逐源：NCPA 40、CNSO 14、BMH 4。绝大多数为真实非古典或历史/远未来场次，口径正确。

### 3.4 票务状态 UNKNOWN 是否被正确保留

- **是**。NCPA 68/68、CNSO 17/17 均如实保留 UNKNOWN，未伪报为 ON_SALE；ticket_saleable=False，ticket_label="票务未知"。BMH 7/7 正确 ON_SALE 并标"来源报告可售"。
- source_url 为空值与 ticket_status 无耦合：BMH 空 URL 但 ticket=ON_SALE（来源报告可售）→ 语义正确，未因无 URL 而降级票态。

---

## 4. 具体问题定位（Section C）

### 4.1 【P1-高】北京音乐厅 source_url 全空 —— 含窗口内唯一可购项

- **证据**：投影 7/7 source_url 为空字符串（BMH）`f8893688...` 各 obs rec/e+j 均 `''`。
- **影响最大实例**：`ff6f2b12` 盛原勃拉姆斯 12-19，INCLUDED、ON_SALE、¥99–499，**source_url=''** → 用户看到可售却无链接。
- **根因**：基线 BMH 数据来自 2026-11-22 过期观察（source_url 字段未保存），非代码缺陷。
- **能否通过现有详情页补齐**：**可，且已就绪未发布**。隔离重采集 `c165c5a8`（实时 today=2026-12-04，BMH 事件 source_url 全真 HTTP 200，含 `ff6f2b12` 得真实 URL 身份不变）已通过隔离验收、READY_FOR_FORMAL_DELIVERY，58 回归测试全绿。**仅差正式 re-delivery**（需总控授权用 live today 窗口前移；未切指针）。

### 4.2 【P2-中】NCPA 字段单薄 + 栏目级 source_url（非缺陷，属来源能力上限）

- **证据**：NCPA 29 可推荐 source_url 全为同一 `/ycgp_220/`；price/program/performers/conductor 全空。
- **实例**：`519b8fb9` "异声同鸣"黄屹、安天旭 12-05（INCLUDED）、`66152bbc` 双峰的协奏 12-20 — program='' performers='' ticket=UNKNOWN。
- **Rationale**：record 级 `/ycxm/t<date>_<product_id>.html` 为死链（product_id 误入详情槽位 404），事件级已正确降级到栏目级 `/ycgp_220/`（200 稳定、官方、非 wticket）→ **诚实降级，非数据丢失**。
- **能否补齐**：逐场详情/曲目需 `product_id → ycxm 详情 id` 映射，当前无可及数据源 → **不能**（来源能力改进，需新立项或换可实证节目源）。票态 UNKNOWN 因 wticket 购票页边界禁止 → 不能（边界外）。

### 4.3 【P3-中】窗口内疑似古典候选被 NEEDS_CHECK 排除（潜在漏推荐）

| event_id/F-id | 源 | 日期 | 名称 | 现状 | 疑点 |
|---|---|---|---|---|---|
| c9b8146e | NCPA | 12-10 | 维也纳-柏林爱乐音乐家合奏团音乐会 | NEEDS_CHECK/scope=None | 室内乐合奏，大概率古典 |
| 4b72d738 | NCPA | 12-21 | "辞旧迎新"北京交响乐团音乐会 | NEEDS_CHECK/scope=None | 交响乐团新年场，大概率古典 |
| 0657d77a | BMH | 12-31 | "凯旋之夜"北京音乐厅新年音乐会 | NEEDS_CHECK/scope=None, ON_SALE | 新年古典场，且是可购项 |
| 81e69f3f | BMH | 12-31 | "拉德斯基进行时"新年音乐会 | NEEDS_CHECK/scope=None, ON_SALE | 同上 |

- **影响**：若为古典，则漏推荐 4 条（其中 2 条 BMH 为 ON_SALE 有价可购）。维也纳-柏林合奏团尤其典型（国际合奏团，通常曲目为古典室内乐）。
- **能否通过现有 Runtime 补齐**：分类器对缺乏曲目文本的场次保守置 None；需在分类器/人工复核层决策。**建议观察复核，不急于改闸门**（避免误尽古装/跨界噪声）。

### 4.4 【P4-低】CNSO 票务能力缺失（来源级/外部后段）

- **证据**：CNSO 3 可推荐 ticket 全 UNKNOWN、price 全空；source_url 逐场详情页为常态入口。
- **能否补齐**：购票在外部 wticket 后段，边界禁止调用 → **不能**（来源能力/边界）。

---

## 5. 影响推荐质量的问题排序（Section D）

按"影响真实推荐质量 + 可落地性"排序：

1. **【P1，优先处理】北京音乐厅 source_url 正式 re-delivery（`c165c5a8`）**
   - 影响：窗口内唯一可购项（`ff6f2b12`）无链接；7 事件空 URL。
   - 归类：**可通过现有 Runtime 直接解决**（代码已修、隔离验收通过、只差授权 re-delivery）。
   - 建议：总控授权后按 live today 窗口执行正式并入，重跑 58 回归 + 交付验收。

2. **【P2】NCPA 分类复核窗口内被 NEEDS_CHECK 的可疑古典候选（§4.3 尤其维也纳-柏林合奏团/北京交响新年）**
   - 影响：潜在漏推荐（含 BMH 2 条 ON_SALE 新年场）。
   - 归类：**可通过人工复核 / 分类器增强解决**（需产品与规则决策，避免误尽）。
   - 建议：先以只读方式把 §4.3 四条作为负例人工定性，再决定是否调整分类输入。

3. **【P3】NCPA 节目/演出者/票价/票态补全**
   - 影响：窗口内 20 条可推荐信息单薄、0 可购。
   - 归类：**需要来源能力改进**（product→ycxm 详情 id 映射 / 解除 wticket 边界 / 换可实证节目源），非当前 Runtime 可解。
   - 建议：保持现状，作为独立能力立项评估（与既有 M6 结论一致）。

4. **【P4】CNSO 票态/价格补全**
   - 影响：3 条可推荐不可购。
   - 归类：**来源能力（外部后段）+ 边界**。
   - 建议：不复做专项，维持观察（与既有来源优先级结论一致）。

5. **【P5-观察】北京音乐厅 12-31 新年音乐会覆盖**
   - 影响：2 条 ON_SALE 但 NEEDS_CHECK 未入推荐。
   - 归类：**分类判定问题**（并入 §4.3 复核，不单独开发）。

---

## 6. 下一步建议及理由

1. **立即（决策点）**：授权北京音乐厅 `c165c5a8` 正式 re-delivery。理由：唯一可提升"北京窗口内可购项可点击率"的现成动作，代码与验收已完备，属低风险、快落地。
2. **短期只读程序**：对 §4.3 四条疑似古典候选做人工分类定性，产出"是否漏推荐"结论。理由：维也纳-柏林合奏团等是真实增量候选，但需产品口径防噪声。
3. **不开发（维持现状）**：NCPA 节目/票态补全、CNSO 票态——均需失效未批准的来源能力/边界变更，当前投入产出比低（与既有 M7/M6 结论一致）。
4. **指标口径建议**：当前"北京窗口内可购=1"与"北京窗口内可推荐=24"的落差本质是**票态能力**问题，建议在后续立项中单列。

---

## 7. 统计与原始数据一致性核对

- manifest counts（12/638/578/102/53/49/14）与共享 rebuild 重跑完全一致。
- 按来源投影：NCPA 68 / cnso 17 / BMH 7 = 92，与 578 总投影相符（其余 486 属上海/深圳来源）。
- 可推荐 35 条全部同时出现在交付 `m4_s3_recommendations.csv` 与重建投影 `events.is_recommendable=1` 中，逐条一致（35/35）。
- NCPA 70 obs → 68 事件、CNSO 17 → 17、BMH 7 → 7，与交付 manifest 的"北京贡献"核对无出入。
- on_sale_subset=14（交付 manifest）与重建后 `recommendation_status=INCLUDED AND ticket_saleable` 计数一致；其中北京=1。

---

## 8. 本次未检查 / 无法确认的事项

- **北京音乐厅 re-delivery 后的真实数据**未评估（本基线仍为 `f8893688`；`c165c5a8` 的逐条 URL 仅以既有隔离报告为据引用，未重新联网验证）。
- **NCPA `/ycxm/...` 死链**的现场 404 复验未再联网请求（引用既有 M6 预检结论）；本报告仅核对投影层已采用 `/ycgp_220/`。
- **§4.3 四条疑似古典候选**的真实音乐范围未做外部佐证（只读口径：标为"疑点"，不擅自判 CLASSICAL）。
- **非北京来源**（上海/深圳/其他）未在本次范围内核对，尽管重建覆盖全量 578。
- **Frozen Core / 历史存储 / Tracker** 均未触碰；适配器、Runtime、M4 数据、`current_run.json` 均未修改，未进行任何发布。

---

*报告生成：DP，只读评估，未改动任何生产文件。*
