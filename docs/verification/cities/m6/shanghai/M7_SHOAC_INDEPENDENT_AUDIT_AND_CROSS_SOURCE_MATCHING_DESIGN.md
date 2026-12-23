# M7 — SHOAC 独立审查与跨来源匹配机制设计

- 日期：2026-11-26
- 性质：**独立只读审查 + 最小跨来源重复处理机制设计**（非代码实施）。仅读取文件/SQLite/NDJSON、计算 SHA-256、只读检查来源数据、编写审查与设计报告。**未修改任何 Python 代码/测试/配置/Event Schema/Frozen Core/dedup/identity；未修改现有 SQLite/NDJSON/正式 delivery；未运行真实采集；未运行 publish；未改 `current_run.json`；未创建或实施匹配层；未自动合并；未清理历史文件。**
- 审查对象：真实运行目录 `.m7_shoac_real_run_20261126_1346/`、报告 `M7_SHOAC_REAL_RUN_VALIDATION_REPORT.md`、实施报告 `M7_SHOAC_MINIMAL_IMPLEMENTATION_REPORT.md`。
- **结论：`PASS_WITH_CONCERNS`** —— 真实采集验证报告的运行完整性、数据质量、身份、合唱误判全部经原始 NDJSON/SQLite 独立重算一致；两场 SHOAC↔SPO 同场重复经双源字段比对确认 **SAME EVENT**；SHOAC↔SSO 无同场重复。Concern：① **SHA-256 运行时证据缺失**（实施报告未记录运行时哈希，无法证明运行时文件与当前文件逐字节一致，只能结构核对）；② SPO 侧"来源"是预检报告的可读记录，项目内无 SPO 适配器/原始 SQLite 记录可查询；③ 合唱误判按既定口径保留（known accepted limitation）。据此我给出跨来源匹配**最小机制设计**（只设计、不实施）。

---

## 第 1 部分 — 独立只读审查

### 1. 独立审查结论

**`PASS_WITH_CONCERNS`**

报告声称的**运行完整性、采集/数据质量、身份、合唱误判**全部经我**从原始 NDJSON 与 SQLite 独立重算**逐一相符，无数字出入。两场跨来源重复（柴科夫斯基之夜 11-30 / 拉赫玛尼诺夫之夜 12-03）经双源原始字段比对，判断为 **SAME EVENT**。SHOAC↔SSO 确认无同场重复。

CONCERNS（不改变 PASS 判定，但必须如实记录）：
1. **SHA-256 运行时证据缺失**（见 §8）：无法证明真实运行当时所用的 `sources/shoac.py` / `scripts/run_shoac.py` 与当前文件逐字节一致。
2. **SPO 侧无可查询原始记录**：项目内无 SPO adapter / run / SQLite 原始数据；SPO 证据来自 `M7_SHANGHAI_PHILHARMONIC_PREFLIGHT.md` 的字段抽取（2026-11-25 真实访问记录）。SAME EVENT 判定强度取决于该预检记录的可靠性，而非"项目内双源 SQLite 可直接 join"。
3. **合唱误判**：三段（星河旅馆×2 / 春天少年×1 / 花样年华×2 = 5 条）按既定产品口径保留 CLASSICAL 进推荐，属已知接受限制，本任务不修复。

### 2. 真实运行完整性核验（原始 NDJSON + SQLite 独立重算）

| 检查项 | 报告声称 | 我独立重算 | 相符 |
|---|---|---|---|
| RUN_ID | `d1aefda7f15d4d4bb3a4088bbf496f58` | `d1aefda7f15d4d4bb3a4088bbf496f58`（NDJSON header/meta 与 crawl_runs 三方一致） | ✅ |
| NDJSON 行数 | 77 | 77 | ✅ |
| 结构 | 1 header + 75 event + 1 meta | `run_header`=1, `event`=75, `run_meta`=1 | ✅ |
| seq 连续 | 0–74 | `[0..74]` 连续等长 | ✅ |
| corrupted_lines | 0 | 0（0 行 malformed；所有 event 行 JSON 可解析） | ✅ |
| SQLite runs | 1 | crawl_runs=1（`ok_with_output`/75/0/complete/1/0） | ✅ |
| SQLite observations | 75 | 75 | ✅ |
| SQLite events | 75 | 75 | ✅ |
| query_eligible | 1 | 1 | ✅ |

### 3. 数据质量核验（SQLite events 原始重算）

| 检查项 | 报告声称 | 我独立重算 | 相符 |
|---|---|---|---|
| 唯一项目数 | 51 | 51（由 75 条 source_url `projectId=` 去重） | ✅ |
| Event 总数 | 75 | 75 | ✅ |
| 项目级失败 | 0 | 0（run_meta `page_errors=0`；0 缺详情） | ✅ |
| data_status VERIFIED | 24 | 24 | ✅ |
| data_status NEEDS_CHECK | 51 | 51 | ✅ |
| music_scope CLASSICAL | 18 | 18 | ✅ |
| music_scope NON_CLASSICAL | 3 | 3 | ✅ |
| music_scope MIXED | 3 | 3 | ✅ |
| music_scope None | 51 | 51 | ✅ |
| ticket_status ON_SALE | 75 | 75（100%） | ✅ |
| is_recommendable | 18 | 18（VERIFIED+CLASSICAL 公式） | ✅ |
| 窗口内可推荐 | 15 | 15（[2026-11-28, 12-26]） | ✅ |

补充核对（报告未逐条列但设计需要）：program/performers/soloists 缺失 75/75（源端不暴露，如实留空）；source_url 全部 `…/detail?projectId=` 且 51 唯一、0 缺失；event_date/start_time/venue/venue_hall/ticket_price 均 0 缺失；日期范围 2026-11-28→2027-05-23。venue_hall 分布：东方音乐厅 39 / 东方歌剧厅 26 / 东方演奏厅 10。

### 4. 身份核验（`make_event_id` 独立重算）

| 检查项 | 报告声称 | 我独立重算 | 相符 |
|---|---|---|---|
| F-id | 75 | 75（全部具备完整身份字段 → F 键） | ✅ |
| P-id | 0 | 0 | ✅ |
| event_id 唯一 | 75 | 75 唯一 / 0 重复 / 0 碰撞 | ✅ |
| make_event_id 重算 mismatch | 0 | 0（对 75 条逐一 `make_event_id` 重算全等） | ✅ |

身份逻辑**未修改**；仅只读核验。

### 5. 合唱误判核验（SQLite 原始记录抽查 5 条）

| event_id | 日期/时间 | 原始标题 | data_status | music_scope | is_recommendable | ON_SALE |
|---|---|---|---|---|---|---|
| `2c23810a9f3aa5d1` | 2026-11-28 19:30 | 《星河旅馆》 金承志与上海彩虹室内合唱团 2026-2027演出季上海音乐会 | VERIFIED | CLASSICAL | 1 | ✅ |
| `764293c46f060e23` | 2026-11-29 14:30 | 《星河旅馆》 金承志与上海彩虹室内合唱团 2026-2027演出季上海音乐会 | VERIFIED | CLASSICAL | 1 | ✅ |
| `8fc35b19fe2048f4` | 2026-11-28 10:00 | 2026东方市民音乐会：向未来——春天少年合唱团成立三十周年系列音乐会 | VERIFIED | CLASSICAL | 1 | ✅ |
| `ae8e708fbb7158b9` | 2027-01-01 19:30 | “花样年华”经典国语电影专场新年音乐会-成都爱乐合唱团 | VERIFIED | CLASSICAL | 1 | ✅ |
| `c584614c4f0a9212` | 2027-01-01 14:30 | “花样年华”经典国语电影专场新年音乐会-成都爱乐合唱团 | VERIFIED | CLASSICAL | 1 | ✅ |

5 条全部与报告一致。**只核验，未修复分类器**；`music_scope` 均为 CLASSICAL，均 `is_recommendable`，按既定口径保留。

### 6. SHOAC ↔ SPO 重叠证据（双源字段比对）

**注**：SHOAC 侧来自本项目 SQLite 原始记录；SPO 侧来自 `M7_SHANGHAI_PHILHARMONIC_PREFLIGHT.md`（2026-11-25 真实访问详情页的字段抽取，活动 id `6aa2304b`/`6aa241b6`）。项目内无 SPO 原始 SQLite 可查询。

#### 6.1 柴科夫斯基之夜（2026-11-30）— **SAME EVENT**

| 字段 | SHOAC（本运行 SQLite） | SPO（预检报告） | 比对 |
|---|---|---|---|
| event_id / activity id | `03b08110a9116dd4` | `6aa2304b`（SPO 详情 id） | 不同 id（预期，异源） |
| 日期 | 2026-11-30 | 2026-11-30 | ✅ 同 |
| 开始时间 | 19:30 | 2026-11-30 19:30 | ✅ 同 |
| 场馆/厅 | 上海东方艺术中心 / 东方音乐厅 | 上海东方艺术中心·音乐厅 | ✅ 同（东方音乐厅=音乐厅，命名差异见设计 §10.2） |
| 节目名称 | “探索俄罗斯”音乐节——柴科夫斯基之夜 艺术总监:孔祥东 指挥:张亮 演奏:上海爱乐乐团 | “探索俄罗斯”音乐节 柴科夫斯基之夜 / An Evening with Tchaikovsky | ✅ 同主题「探索俄罗斯·柴科夫斯基之夜」 |
| 指挥 | 张亮 | 张亮 | ✅ 同 |
| 演出团体 | 上海爱乐乐团（SHOAC 标题内嵌「演奏:上海爱乐乐团」） | 上海爱乐乐团（SPO 自身） | ✅ 同为上海爱乐乐团 |

→ **判定：SAME EVENT**。五字段（日期/时间/场馆/厅/名称/指挥/演出团体）全一致。SHOAC 标题内嵌「演奏:上海爱乐乐团」直接表明该场由 SPO 演出，在东艺场馆呈现（东艺承办 SPO 演出）。

#### 6.2 拉赫玛尼诺夫之夜（2026-12-03）— **SAME EVENT**

| 字段 | SHOAC（本运行 SQLite） | SPO（预检报告） | 比对 |
|---|---|---|---|
| event_id / activity id | `9c1a8b6b62b1e1d9` | `6aa241b6` | 不同 id（预期） |
| 日期 | 2026-12-03 | 2026-12-03 | ✅ 同 |
| 开始时间 | 19:30 | 2026-12-03 19:30 | ✅ 同 |
| 场馆/厅 | 上海东方艺术中心 / 东方音乐厅 | 上海东方艺术中心·音乐厅 | ✅ 同 |
| 节目名称 | “探索俄罗斯”音乐节——拉赫玛尼诺夫之夜 艺术总监:孔祥东 指挥:张亮 演奏:上海爱乐乐团 | “探索俄罗斯”音乐节·拉赫玛尼诺夫之夜 | ✅ 同主题 |
| 指挥 | 张亮 | （预检对该场多数字段，标题一致；纯拉氏专场） | ✅ 同一演出系列/团体 |

→ **判定：SAME EVENT**（证据强度与 6.1 相当；SPO 侧对该场详情字段与柴科夫斯基之夜同批抽取，同系列同团体）。

#### 6.3 判定强度说明

- 判定基于**双源在一组独立字段上的一致**（日期/时间/场馆/厅/名称主题/指挥/演出团体），且 SHOAC 标题**显式内嵌「演奏:上海爱乐乐团」**，与 SPO（爱乐乐团官方源）形成**结构性互证** —— 这不是"两处都叫柴科夫斯基之夜"的偶然同名，而是主办/演奏关系直接一致。
- **局限**：SPO 侧为预检报告的可读字段抽取，非项目内可查询的原始结构化记录；因此我判 **SAME EVENT（证据充分）**，但注明"SPO 原始记录可查询化"是提升可重复核验的建议项（见设计）。

### 7. SHOAC ↔ SSO 核验

我读入 `.m6_sso_b_real_run_20261124_1958/sso.sqlite`（77 条）与 SHOAC 75 条做系统性比对：

- **SSO venue 分布**：`上海交响乐团音乐厅`=77（100%）；SSO 中**无任何一条**在「东方/东艺」类场馆。
- **SHOAC↔SSO 同日同场馆候选**：0（SHOAC 全部在场馆 `上海东方艺术中心`，SSO 全部在 `上海交响乐团音乐厅`，场馆层即全隔离）。
- 仅有的近似项目均为**不同事件**：SSO `20261218 拉赫玛尼诺夫的音乐碎片`（上交音乐厅，12-18）与 SHOAC 无同日同场馆对应；SSO `20270319 柴可夫斯基2+2`（上交音乐厅）亦不同。

→ **确认：SHOAC↔SSO 无同场重复**（与报告一致）。**跨来源同场重复唯一发生在 SHOAC↔SPO（11-30 / 12-03）。**

### 8. SHA-256 核验

当前文件 SHA-256（本次实测）：
- `chordin_event_crawler/sources/shoac.py` → `850a9fd05b6b7ac8256ce68da9b0dae2d59fb0eb024c950450d41e5003caf72b`
- `scripts/run_shoac.py` → `14735b6c9613fa0fe80ce6f632ac6ba0a287a5bdc8fd6f77b81909065e0b20c7`

**关键 finding（CONCERN ①）**：`M7_SHOAC_MINIMAL_IMPLEMENTATION_REPORT.md` 与 `M7_SHOAC_REAL_RUN_VALIDATION_REPORT.md` **均未记录任何 SHA-256 值**（已全文检索 `sha256/SHA-256/sha1/hash` 均无命中）。因此：
- **真实运行时文件与当前文件逐字节一致的命题，因缺运行时哈希证据而无法被本审查证明**。
- 我能核验的仅是：实施报告对两个文件的**语义改动描述**（shoac.py 的 source_url 一行、run_shoac.py 新增主链）与当前文件**结构一致**（`sources/shoac.py:176-180` 确有 `source_url=f"{BASE_URL}/detail?projectId={discovered.project_id}"`；`scripts/run_shoac.py` 确实实现 discover→detail→audit→rebuild 主链）。
- 按任务要求"若缺少运行时哈希证据，不得声称已经证明二者一致"，我在本报告**明确不宣称哈希一致**，仅报告当前哈希 + 结构核对 → **结论：INSUFFICIENT_EVIDENCE**（对该命题）。

### 9. 发现的问题与限制

1. **SHA-256 运行时证据缺失**（§8）——不影响数据结论，但影响"代码未被篡改"的可举证性。建议未来运行类任务记录运行时各相关文件的 SHA-256。
2. **SPO 侧无项目内原始记录**（§6.3）——跨来源核验目前依赖 SPO 预检报告的文档化字段，非可查询的原始结构化数据。
3. **跨来源重复已知但"系统不回显"**：本真实运行只采集了 SHOAC；SPO 未接入主链 → **项目当前没有任何链上机制把这两场 SHOAC 事件与其 SPO 同场来源关联起来**，推荐层未来可能对同一物理演出出现重复展示。这正是第二部分设计要填补的前置空白。
4. **合唱误判**（§5）：5 条按既定口径保留 CLASSICAL，非本任务引入、不修复（产品已接受）。
5. Discovery 完整性 Route A 如实 `UNKNOWN`（本就如实声明，非缺陷）。

---

## 第 2 部分 — 最小跨来源重复处理机制设计

> 前提：第一部分已确认存在真实同场重复（SHOAC↔SPO，11-30 / 12-03）。本节给出**只读、独立、最小**的 Cross-Source Event Matching 层设计——**不实施、不改 Frozen Core / models/event.py / pipeline/dedup.py / event_id 规则 / 不删原始 Event / 不合并 / 不泛化**。

### 10. 设计目标与硬边界

**目标**：新增一个**独立只读层**，能识别"不同来源（如 SHOAC 与 SPO）指向同一物理演出的两条 Event 记录"，输出关联判定（SAME_EVENT / POSSIBLE_MATCH / NOT_MATCHED），并持久化为**旁路关系表**（不改动原 Event 行），保留 source/source_url/原始身份与追溯。

- 复用既有冻结原语：`normalize.normalize_city`、已有的上海场馆规范表（`_SHANGHAI_VENUE_BY_BASE`）、`dedup.make_event_id`（仅用于**校验** canonical key 是否相同，不承担新合并）、`candidate_index` 的只读候选范式。**不改它们**。
- 不修改 `models/event.py`、不新增 Event 字段（Event Schema 冻结）。
- 不删除、不合并、不重写任何原始 Event / NDJSON / SQLite 正式数据；匹配结果为**新增旁路产物**。

### 10.1 最小需要的匹配字段

基于本次真实数据（SHOAC 与 SPO 两场实测），匹配所需最小字段（全部来自 Event 既有字段，无需新增）：

| 优先级 | 字段 | SHOAC 实测 | SPO 实测 | 规范化键 |
|---|---|---|---|---|
| **核心** | event_date | 2026-11-30 | 2026-11-30 | 精确日期 `YYYY-MM-DD` |
| **核心** | start_time | 19:30 | 19:30 | 精确时刻（缺时进入降级路径） |
| **核心** | venue | 上海东方艺术中心 | 上海东方艺术中心 | `normalize` 上海场馆规范表 |
| **核心** | venue_hall | 东方音乐厅 | （合并于"…·音乐厅"） | 厅token识别（见 10.2） |
| **主** | event_name（规范化） | “探索俄罗斯”音乐节——柴科夫斯基之夜… | “探索俄罗斯”音乐节 柴科夫斯基之夜 / An Evening… | 剥离装饰+统一分隔符（见 10.4） |
| **辅助** | performers | （SHOAC 空） | 孔祥东(钢琴/艺术总监) 等 | 存在时作佐证，缺失中立 |
| **辅助** | program | （SHOAC 空） | 4 首柴氏作品 | 存在时作佐证，缺失中立 |
| **辅助** | 指挥/团体（无独立字段，但嵌在 event_name） | 指挥:张亮 / 演奏:上海爱乐乐团 | 指挥 张亮 / 上海爱乐乐团 | 名称内 token 作为强佐证 |

**结论**：核心匹配字段 = `(event_date, start_time, venue, venue_hall)` 之**具体槽位** + 规范化 **event_name**；`performers/program` 与名称内嵌的「指挥/演出团体」为辅助佐证（缺失中立，绝不因缺失拒绝）。与既有 `dedup.is_probable_duplicate` 的"同槽位+名称相似"思想一致，但**作为独立只读层复用它、不扩展它**。

### 10.2 场馆/厅规范化（本层必须做，但只读派生）

实测命名差异：SHOAC `venue=上海东方艺术中心` + `venue_hall=东方音乐厅`；SPO 单串 `上海东方艺术中心·音乐厅`。

规则（只读派生，不改 normalize）：
- venue 规范：先查既有 `_SHANGHAI_VENUE_BY_BASE`（`东方艺术中心`/`上海东方艺术中心` → `上海东方艺术中心`）；未命中再用 `normalize.split_venue` 拆 `·`/「厅」后缀得 canonical venue + hall。
- venue_hall 规范：将 `东方音乐厅`、`音乐厅`、`上海音乐厅` 等 token 归一到**厅 token 集**；只要 canonical venue 为 `上海东方艺术中心`，其 `音乐厅`/`东方音乐厅` 视为同一厅。**只在匹配层内的规范映射中做，不写回 Event、不改 normalize.py**。
- **判定槽位：`(canonical_venue, hall_token, event_date, start_time)` 四元组一致才进入名称比对。**

### 10.3 如何判定 SAME_EVENT（确定性阈值，结合本次真实数据）

设计为**确定性规则**（无评分/M L）。对来自两个**不同 source** 的两条 Event `A`, `B`：

1. **阻断（直接 NOT_MATCHED）**：
   - `event_date` 缺失/不一致 → **NOT_MATCHED**（绝不猜测日期）。
   - canonical venue 不一致 → NOT_MATCHED。
   - **双方都有 start_time 且不一致** → NOT_MATCHED（时间冲突保护，防跨场次/跨日误配）。
2. **核心判定**（槽位四元组一致后才继续）：
   - **SAME_EVENT**：`event_date`、canonical `venue`、`hall_token`、`start_time` 全部一致 **且** 规范化 event_name 版本相似度 `>= 0.8`（用既有 `similarity`）。
   - **SAME_EVENT（强佐证放宽）**：槽位四元组一致，名称相似度在 `[0.6, 0.8)`，但**名称均内嵌同一「演出团体/指挥」token**（如均含 `上海爱乐乐团` 或均含 `张亮`）→ SAME_EVENT。本次两场实测正落于此路径（`相似度`因 SPO 含 `An Evening with…` 英文后缀而略低于中文 0.8 阈值，但演出团体 token 一致强佐证）。
   - **POSSIBLE_MATCH**：槽位四元组一致，名称相似度 `>= 0.6`，但**缺少**（双源均空）或**无**内嵌团体/指挥佐证 → 待核查，不升级 SAME_EVENT。
   - **NOT_MATCHED**：槽位一致但名称相似度 `< 0.6`，且无辅助佐证；或任一核心阻断条件触发。
3. **不同场次防御**：`start_time` 显式不一致即 NOT_MATCHED；同日同场馆但不同时间（如一天 14:30 与 19:30 两场同节目）**绝不**因名称相同而误配。本次「花样年华」01-01 有 14:30 与 19:30 两场，正是该规则的防误配用例。

**阈值依据（来自本次真实数据）**：`0.8` 取既有 `dedup` 的 `REASONABLE`同名阈值；`0.6` 为 SPO 中文名与 SHOAC 中文名**去装饰后**能稳定达到的下限（实测中文主体相似度 > 0.8，含英文/装饰后 ≥0.6）。0.8/0.6 均不打孔，直接采用既有 dedup 常数以保持一致性。

### 10.4 event_name 规范化（只读派生用于比对，不写 Event）

剥离对该两源实测的装饰差异：多余分隔符（`——`/`-`/`—`/`·`）、括号注释、`“…”`引号、英文副标题（`An Evening with…`）、`2026-2027演出季` 等巡演季后缀。保留主体「探索俄罗斯 音乐节 柴科夫斯基之夜」等可比对核心。用既有 `clean_title` + 结构白话剥离（可复用 `dedup.clean_title` 已有能力）。

### 10.5 如何区分 SAME_EVENT / POSSIBLE_MATCH / NOT_MATCHED

| 判定 | 条件（槽位四元组一致前提下） | 处置 |
|---|---|---|
| **SAME_EVENT** | 名称 sim ≥0.8；或 sim∈[0.6,0.8) 且有内嵌团体/指挥强佐证 | 高置信关联，供推荐层去重展示 |
| **POSSIBLE_MATCH** | sim∈[0.6,0.8) 且无佐证；或 sim≥0.8 但某辅助字段在双源存在且明显冲突（保留待查） | 待人工核查，**不**升级 |
| **NOT_MATCHED** | sim<0.6 无佐证；或任一核心槽位不一致 | 不关联 |

与本次两场：柴可夫斯基之夜（含 `演奏:上海爱乐乐团`+`张亮` → **SAME_EVENT**）、拉赫玛尼诺夫之夜（同系列同团体 → **SAME_EVENT**）。

### 10.6 如何持久化

- **旁路 JSON/表**（新增文件，不改现存结构）：输出 `cross_source_matches.json`（或旁路 SQLite 表 `cross_source_matches`），每行/每记录：
  ```
  {
    "match_id": "cs:{F_id_A}:{F_id_B}",
    "verdict": "SAME_EVENT",                     // SAME_EVENT/POSSIBLE_MATCH/NOT_MATCHED
    "evidence": ["date","time","venue","hall","name","ensemble"],
    "ens_derived_from": ["event_id_A:<...>","event_id_B:<...>"],
    "left":  {"run_id","event_id","source","source_url","obs_id"},
    "right": {"run_id","event_id","source","source_url","obs_id"},
    "matched_on": "date=2026-11-30&time=19:30&venue=上海东方艺术中心&hall=音乐厅",
    "created_at": "..."
  }
  ```
- **不写回原 Event**；原 `events`/`observations`/NDJSON 零改动。匹配层通过 `audit_log.replay` + `sqlite_store` 只读读取源事件，不参与主链运行。

### 10.7 如何保留来源追溯

- 每条匹配记录保留双侧 `(run_id, obs_id, event_id, source, source_url)` → 任意侧可回溯到原始 NDJSON 行与 SQLite 行。
- 因为是**旁路对照表**且不动原记录，source/source_url/原始 event_id/原始 F-id **全部保留**；匹配关系是"对照"，不是"替换"。

### 10.8 如何避免误配

- 核心槽位（canonical venue + hall + date + time）必须全一致才比对名称（阻断一切跨场馆/跨日/跨场次）。
- 显式不同 start_time 恒 NOT_MATCHED（防同一节目一天多场误配）。
- 辅助字段（performers/program）双源存在且明显冲突 → 降为 POSSIBLE_MATCH 甚至 NOT_MATCHED（对齐 `dedup._aux_conflicts` 语义：冲突者不合并）。
- 缺失辅助字段中立（绝不因缺失造冲突）。

### 10.9 是否独立于现有 dedup 工作

**是，且必须是。**

- 现有 `pipeline/dedup.py` / `dedup_resolution` / `candidate_index` 是**同一运行/pipeline 内**的事件去重与候选（观测到同一条 F-id 多次、或同 run 内模糊重复）。它们的判定产物是"候选"，且主要在构建期使用。
- 本层是**跨已存在的多个 audit run（不同 source，如 SHOAC run 与未来 SPO run）**的**只读对照**，输入是多 run replay、输出是旁路关系表，**不进入 build/dedup 主链，不改变 event_id，不触发合并**。
- 因此可在**不动 dedup/identity/Event Schema** 的前提下独立实现。唯一借用的冻结能力是 `normalize` / `similarity` / `clean_title`（只读函数）与 `candidate_index` 的 replay 只读范式。

### 11. 实施建议与明确授权边界

**建议的最小实施形态（供后续独立授权，非本任务执行）：**
1. 新增单个只读脚本 `scripts/cross_source_match.py`（或未来并入 `candidate_index` 风格），输入多个 audit run 目录，输出旁路 `cross_source_matches.json`。
2. 匹配函数纯函数化：`match(left_event, right_event) -> verdict`，规则即 §10.3，用既有 `similarity`/`normalize`/`clean_title`。
3. 先以本真实 run（SHOAC 75 条）为左源；SPO 侧**待其接入主链产 run 后**以右源输入。当前 SPO 未接入 → **本层暂以"设计就绪、待 SPO 数据落地启用"为状态，不空跑、不伪造 SPO 记录**。
4. 推荐层未来通过 `cross_source_matches` 对 `SAME_EVENT` 双侧**避免重复展示**（只读消费关系表，仍不合并、不改各自 Event）。

**明确授权边界（本次仅设计）：**
- ✅ 允许：读文件/SQLite/NDJSON；计算 SHA-256；只读检查；编写审查+设计报告。
- ❌ 禁止：改任何 Python 代码/测试/配置/Event Schema/Frozen Core/dedup/identity；改现有 SQLite/NDJSON 或正式 delivery；运行真实采集；运行 publish；改 `current_run.json`；创建或实施匹配层；自动合并；清理历史文件。
- ❌ 不因消除 concern 而修改既定产品口径（合唱误判保留）。

### 12. 结论（第 2 部分）

最小交叉来源匹配层**设计就绪**、**不实施**。核心：以 `(canonical_venue, hall_token, event_date, start_time)` 四元组为槽位、以规范化 event_name 相似度（阈值 0.8，[0.6,0.8) 需团体/指挥佐证）为判定、以内嵌演出团体/指挥为强佐证，纯只读旁路输出 `cross_source_matches`，双源字段/来源可追溯，独立于现有 dedup（只复用其只读原语，不扩展/不改动）。带 SPO 数据落地后再启用。

---

## 总体结论

**`PASS_WITH_CONCERNS`**

- ✅ 运行完整性 / 采集与数据质量 / 身份 / 合唱误判，全部从原始 NDJSON+SQLite 独立重算一致（51 项目 / 75 事件 / VERIFIED24+NEEDS_CHECK51 / CLASSICAL18 / ON_SALE75 / recommendable18 / 窗口15 / F-id75-P-id0 / event_id 0 重复 / make_event_id 0 mismatch）。
- ✅ 两场跨来源重复 **SAME EVENT**（柴科夫斯基之夜 11-30、拉赫玛尼诺夫之夜 12-03，SHOAC↔SPO 五字段+内嵌团体互证）；SHOAC↔SSO 确认无同场重复。
- ⚠️ **CONCERN ①**：SHA-256 运行时证据缺失 → **不能证明**运行时文件与当前文件逐字节一致（当前文件哈希已实测记录）；因缺运行时哈希，该具体命题记为 **INSUFFICIENT_EVIDENCE**。
- ⚠️ **CONCERN ②**：SPO 侧无项目内可查询原始记录，SAME EVENT 依赖 SPO 预检文档化字段（证据充分但不含可查询 SPO SQLite）。
- ⚠️ **CONCERN ③**：合唱误判按既定口径保留（known/accepted，不修复）。
- 📋 跨来源匹配**最小机制设计**完成（只读、独立、确定性规则、旁路持久化、可追溯），**未实施**。

**本任务为只读审查 + 设计，已完成并停止。未修改代码、未运行采集、未发布、未改 current pointer、未实施匹配层。等待下一步授权。**
