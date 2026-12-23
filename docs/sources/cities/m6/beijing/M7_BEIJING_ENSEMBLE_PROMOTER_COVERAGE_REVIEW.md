# M7 北京来源建设：乐团与主办方实际场次覆盖评估

- 调查基准日：2026-11-29（Asia/Shanghai）
- 当前正式交付：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/`
- 范围：CNSO、中国爱乐乐团（CPO）、Wu Promotion、KAJIMOTO
- 方式：复用当前交付、Runtime 产物、历史 fixture/报告，并对少量官方排期作针对性核验；未发布交付、未改代码、未把历史演出计为当前可参加场次。

## 结论摘要

**下一阶段优先建设 CNSO 官方日程页发现与 Runtime 接入。** 官方日程已明确公布 2026-12-10 北京音乐厅的莫扎特室内乐场次；当前正式交付没有该记录，限定 Runtime 中也没有该场次。另有 2027-01-23 和 2027-02-21 北京未来演出在官方排期中出现。与此同时，2026-12-18 CNSO 场次已由北京音乐厅 Runtime 发现，但被标为 `NEEDS_CHECK` 且没有进入推荐交付，说明来源采集之外还存在分类/推荐信息不足的问题。

CPO 的 2026-2027 乐季日程也有明确未来场次，但 12 月两场已由 NCPA 正式交付覆盖；其主要增量是补充官方乐团归属、曲目信息以及后续 2027 场次，而不是把重复场次当作新增覆盖。Wu Promotion 和 KAJIMOTO 当前没有核实到尚未覆盖的具体北京未来场次，因此维持低频监测，不优先增加开发投入。

## 1. 口径与当前交付状态

当前交付 manifest 的 10 个来源不包括 CNSO、CPO、Wu Promotion、KAJIMOTO；正式 CSV 中这四个来源均无来源归属记录。这只说明它们没有以这四个来源身份进入该交付，不等于相同场次没有被其他来源发现。典型例子是 CPO 的 12 月场次已由 NCPA 覆盖。

历史“已采集”只代表过去某次运行的证据；过去日期的演出不计入当前可参加覆盖。本文中的“Runtime 未见”限定于当前交付所指 Runtime 输入及报告中可核查的运行产物，不能外推为全网或所有历史运行绝对不存在。

## 2. 可核实的北京具体场次

### CNSO

| 场次 | 类型/节目线索 | 当前状态 | 证据与判断 |
|---|---|---|---|
| 2026-12-10 19:30，星隅和鸣——回声三重奏演绎莫扎特钢琴三重奏（纪念莫扎特诞辰270周年系列三）｜北京音乐厅 | 室内乐；Echo Trio；官方详情列出钢琴三重奏曲目、演奏者及嘉宾 | **官方已公布、当前 Runtime 未见、正式交付未见** | CNSO 官方排期与详情页明确日期、场馆、19:30 与节目；当前 M4 manifest/input 无 CNSO，当前北京音乐厅 input 也没有该 12-10 场次。该场次是本轮已核实的明确来源发现缺口。[官方日程](https://www.cnso.com.cn/zgjxyt/ycrc/ycrc.shtml) · [官方详情](https://www.cnso.com.cn/zgjxyt/ycrc/202611/2022a53cd873473e8e9aee3304db6586.shtml) |
| 2026-12-18 19:30，不朽之爱——陈美安与中国交响乐团音乐会｜北京音乐厅 | 交响乐；官方详情含 Wagner、Tchaikovsky、Rimsky-Korsakov 曲目 | **已由北京音乐厅采集至当前 Runtime；未进正式交付** | 当前北京音乐厅 Runtime input 有该场次，但 `music_scope=None`、`data_status=NEEDS_CHECK`，没有形成可推荐记录。CNSO 官方详情确认其为乐团演出。主要问题是 Runtime 记录的范围/分类与推荐筛选，不是完全漏采。[CNSO 官方详情](https://www.cnso.com.cn/zgjxyt/ycrc/202607/8098c6b81a1f4065befb344db2ea2722.shtml) |
| 2027-01-23，弦续红楼 乐聆马勒交响音乐会｜北京音乐厅 | 交响音乐会；官方列表标示 CNSO | **官方已公布、当前 Runtime 未见、正式交付未见** | 官方排期列出演出日期、北京音乐厅及 CNSO；详情线索目前不足以在本报告确认开演时间和完整节目，不补猜。[官方详情](https://www.cnso.com.cn/zgjxyt/ycrc/202607/30503588ca8c49719f2be3157e4d4b76.shtml) |
| 2027-02-21，柴科夫斯基经典作品音乐会｜北京音乐厅 | 交响音乐会 | **官方排期有记录；当前 Runtime/正式交付未见** | 官方排期有该未来场次，但当前可得页面没有足够的开演时间/节目细节；应作为待验证场次，而非已完成的推荐候选。[官方排期](https://www.cnso.com.cn/zgjxyt/ycrc/ycrc_8.shtml) |
| 2026-11-26，贝九·九歌｜国家大剧院 | 交响乐 | **历史场次，已过期，不计当前覆盖** | 官方排期/历史文章存在，不作为可参加演出或未来缺口。 |

当前北京音乐厅 Runtime 还有 2026-12-26“中国交响乐团2026/27音乐季 中国交响乐团2027新年音乐会”，状态为 `NEEDS_CHECK`。本轮未在 CNSO 官方排期中找到能可靠关联该标题/场次的证据，因此仅记录为北京音乐厅 Runtime 待核记录，不将其直接归属 CNSO。

### CPO（中国爱乐乐团）

| 场次 | 类型/节目线索 | 当前状态 | 证据与判断 |
|---|---|---|---|
| 2026-12-12，征途的变幻｜国家大剧院音乐厅 | 张洁敏、Jean‑Yves Thibaudet；Saint-Saëns/Debussy 相关曲目 | **官方已公布；同场次已由 NCPA 进入正式交付** | 当前 CSV 有 NCPA 来源的 INCLUDED 记录，event_id `b5a34b034fae42de`。CPO 页面中的日期/场馆/演出信息构成跨来源佐证，但不是 CPO Runtime 采集。 [CPO 2026-27 乐季](https://www.cpolive.com/art/2026/9/18/art_1694_49322.html) |
| 2026-12-20，双峰的协奏｜国家大剧院音乐厅 | 俞峰、吕思清；Dvořák/Shostakovich 协奏曲 | **官方已公布；同场次已由 NCPA 进入正式交付** | 当前 CSV 有 NCPA 来源 INCLUDED 记录，event_id `66152bbcc767067c`。CPO 来源尚无当前 Runtime 输入。另有同日“德奥经典三重奏音乐会”在 NCPA，不能与本场混为一场。 [CPO 2026-27 乐季](https://www.cpolive.com/art/2026/9/18/art_1694_49322.html) |
| 2027-01-17，名剧笛中笛｜国家大剧院音乐厅 | 陈琳、Emmanuel Pahud、李晓熙；官方乐季列有 Tchaikovsky、Mozart、Forbes、Prokofiev 等作品 | **官方已公布、当前 Runtime 未见、正式交付未见** | CPO 2026-2027 官方日程列出未来场次；当前交付 manifest/输入没有 CPO。属于有潜在新增覆盖价值的明确未来场次。[官方乐季日程](https://www.cpolive.com/art/2026/9/18/art_1694_49322.html) |
| 2026-06-26、2026-04-05、2026-01-17 等 fixture 场次 | 交响乐/协奏曲 | **历史 fixture，已过期** | CPO 本地 fixtures 和 parser 可读出日期、场馆、指挥/独奏家及节目，但样本均为过去演出，不能据此宣称当前覆盖。 |

证据表明 CPO 已具备可复用的详情解析器，能够从详情 fixture 解析演出和节目线索；但当前来源未进入正式 Runtime manifest，没有这批未来官方日程的运行结果。工作重点应是接通现有发现/运行路径并验证未来日程，而非重写解析器。

### Wu Promotion

| 样本 | 类型/节目线索 | 当前状态 | 证据与判断 |
|---|---|---|---|
| Jan Vogler 中国巡演，2026-12-03 至 12-14 | 官方新闻列上海、南京、武汉、广州、深圳、西安；未列北京，也无北京逐场日期/场馆 | **巡演信息，不是北京具体场次；不计候选场次** | Wu Case E 官方页面调查记录该城市列表及无逐场日期场馆锚点。[既有证据报告](../../../national/wu_promotion/M7_WU_CASE_E_OFFICIAL_STOP_SURFACE_INVESTIGATION.md) |
| Wu Promotion 最近一次 Runtime，2026-11-27 | 运行 `ok_zero`，0 events，0 page errors | **无场次产出** | 只表明该次扫描没有解析出场次；不能据此推断来源失效，也没有证据证明某个北京演出因此漏采。运行证据位于 `_m7_onboard_check/wu.sqlite`，历史调查/说明见 [Case E 报告](../../../national/wu_promotion/M7_WU_CASE_E_OFFICIAL_STOP_SURFACE_INVESTIGATION.md)。 |
| Khatia 2026 年 11 月巡演公告 | 有北京行程线索，但公告在 11 月 11 日已取消；演出日期已过/取消 | **不计未来可参加场次** | 不计为当前覆盖或缺口。 |

Wu 适配器能处理文章正文明确给出城市、日期和场馆的逐场信息；Wu 公告也可能只提供巡演区间/城市，并把场次事实链接到第三方场馆或主办方页面。既有设计报告指出当前没有通用“公告外链→独立来源 Adapter”派发机制，因此不能简单把外站事实冒充 Wu 来源记录。[关联来源设计审查](../../../../architecture/M7_WU_RELATED_SOURCE_DESIGN_REVIEW.md)

### KAJIMOTO

| 样本 | 类型/节目线索 | 当前状态 | 证据与判断 |
|---|---|---|---|
| Sir András Schiff 2027 日本巡演，2027-02-10/12/14 | 川崎、大阪、东京三场独奏会 | **官方已公布，但没有北京场次** | 近期官方公告明确为 3 城 3 场且城市均在日本；不能把国际艺术家巡演泛化成北京行程。[官方新闻](https://www.kajimotomusic.com/news/2026-11-17/) · [官方场次页](https://www.kajimotomusic.com/concerts/sir-andras-schiff-2027/) |
| KAJIMOTO schedule fixture 中 2025 年中国条目 | 2025 年北京 Schiff 两场、香港两场、上海一场 | **历史记录，全部过期** | fixture 共 355 张卡片、5 条中国场次，均为 2025 年历史日期。KAJIMOTO 最近运行 `ok_zero` 与 past-date gate 一致，不是当前解析失败证据。见 [既有能力评估](../../../national/wu_promotion/M7_WU_CASED_TEST_COUNT_AND_KAJIMOTO_FUTURE_CAPABILITY_REPORT.md)。 |

KAJIMOTO 适合作为国际艺术家中国巡演的补充发现/互证来源；但本轮未找到已公布的未来北京场次，近期不宜投入专门的北京采集扩建。

## 3. 四个来源的实际覆盖判断

| 来源 | 当前实际覆盖 | 已确认问题类型 | 判断 |
|---|---|---|---|
| CNSO | 当前正式交付无 CNSO 来源记录；北京音乐厅 Runtime 已先发现 12-18 场；官方另公布 12-10、1-23、2-21 | **发现面/运行接入缺口**（12-10、1-23、2-21）；**分类/投影缺口**（12-18） | 高优先继续维护并优先建设。其官方排期证明可带来明确北京增量，且场馆来源已覆盖部分场次，可用于对照验证。 |
| CPO | 当前无 CPO Runtime/正式来源记录；12-12、12-20 同场已由 NCPA 覆盖；1-17 未来场次未见 Runtime | **调度/主线接入缺口**，不是详情解析器从零缺失 | 继续维护，中优先接入；以未来独有场次实测产出衡量，不以重复场次数量衡量价值。 |
| Wu Promotion | 最近 Runtime 为 `ok_zero`；本次核实的 Vogler 巡演无北京站；历史能力已证明能解析明确逐场公告 | 当前无已证实具体北京漏采；外链场次事实派发能力缺口仅在发现明确关联时才有价值 | 继续低频监测，暂缓北京专项开发。不要因零产出移除来源。 |
| KAJIMOTO | 当前 schedule fixture/最近运行未见未来中国场；最新核验的 Schiff 2027 行程为日本三城 | 当前无已证实北京漏采；来源价值在低频国际巡演互证 | 继续保留低频监测，暂缓北京专项开发。 |

## 4. 真实缺口及其成因

1. **CNSO 官方排期页没有进入当前主线发现/运行路径。** `chordin_event_crawler/sources/cnso.py` 当前以新闻/活动文章解析为主，现有脚本为 smoke 用途，没有当前 manifest 中的 CNSO source input。官方 12-10、1-23、2-21 排期提供了具体反例。主要是发现与调度接入缺口，不能通过补详情字段解决。
2. **CNSO 的 12-18 已由场馆 Runtime 发现，但推荐分类未完成。** 记录在北京音乐厅输入，`music_scope=None` 与 `NEEDS_CHECK` 阻断其进入当前正式交付。应先查清当前推荐判断所需信息和产品归属，不应另造一条 CNSO Event 或自动跨源合并。
3. **CPO 已有解析能力，但没有当前正式运行接入。** 2026-27 官方日程存在未来场次，已知 12 月两场由 NCPA 覆盖；1-17 是当前可见的未覆盖场次。缺口是运行接入/日程来源落地与去重观察，而不是 parser 文件数量不足。
4. **Wu 的公告与实际场次事实可能分布在不同站点。** 现有 Wu parser 只能忠实解析 Wu 页面自身明确的逐场事实；没有通用外链派发机制。当前没发现具体北京站，暂不构成可量化的演出漏采。
5. **KAJIMOTO 无当前具体北京站证据。** 近期日本巡演与历史中国 fixture 均不能算当前北京覆盖缺口。

## 5. 下一步建设优先级

| 优先级 | 建设项 | 预期场次价值 | 可复用能力 | 建议范围 |
|---|---|---|---|---|
| **P1** | CNSO 官方日程列表发现接入 Runtime，优先覆盖官方未来排期并链接详情 | 已观察到至少 3 条当前 Runtime 未见的未来北京候选（12-10、1-23、2-21）；12-10 详情完整且近期，最有直接价值 | 复用 `chordin_event_crawler/sources/cnso.py` 文章解析与现有 Runtime 约定；新增日程列表解析/调用是必要的小型新接缝，不能只改调度配置 | 先做只读 fixture/样本覆盖与小范围接入方案；保证日期、时间、场馆从具体场次记录获取，未给出的字段留空。与北京音乐厅输入做同场核验，不自动合并。 |
| **P2** | CPO 当前乐季日程接入现有 Runtime | 至少 1 条已明确未来且当前未见的 2027-01-17；12-12、12-20 是重复覆盖，不计新增，但可提供节目和乐团归属佐证 | 复用 `chordin_event_crawler/sources/cpo.py` parser、既有 fixtures 和 smoke 能力；需补当前未来日程 fixture/正式 runner 集成及近期运行验证 | 以 1-17 和后续独有场次作为增量指标；对与 NCPA 同场只记录关联证据，不自动合并。 |
| **P3** | Wu 保持低频运行，出现具体北京站后再评估外链派发 | 本轮证实的具体未来北京新增为 0 | 复用 Wu 公告解析；跨站派发需此前设计报告指出的通用注册/派发能力，改造成本高于当前已证实收益 | 暂不实施外链通用框架；若公告明确关联北京场馆逐场页，再以一个具体案例重估。 |
| **P3** | KAJIMOTO 保持低频 schedule 监测 | 本轮证实的未来北京新增为 0 | 复用现有 schedule parser 与中国城市筛选 | 暂不扩大来源页面面；仅在出现明确北京/中国未来场次时验证发现链。 |

### 建议执行顺序

1. 先对 CNSO 官方日程解析做最小实现设计，以 12-10 为金样本、1-23/2-21 为覆盖样本；确认不修改 Frozen Core、Event identity、dedup 或推荐口径。
2. 同步复核 12-18 北京音乐厅 Runtime 记录为什么 `music_scope=None`/`NEEDS_CHECK`，由已有推荐分类机制处理；是否以乐团来源归属展示需业务决定，禁止自动合并或改变来源归属。
3. 再接通 CPO 当前乐季日程运行，使用 2027-01-17 验证独有场次的实际增量，以 NCPA 同场作为交叉校验。
4. Wu 与 KAJIMOTO 仅维持低频观察；没有具体北京未来场次证据前，不建设外链框架或扩展抓取面。

## 6. 证据边界与人工判断

- 官方排期说明场次已公开，不等同于售票状态、仍有票或已经进入推荐；本文不推断票价/票务状态。
- 12-18 虽由北京音乐厅 Runtime 采集且 CNSO 官网页面确认乐团归属，是否符合产品推荐范围以及如何展示来源，需要按既有规则判断。
- 12-26 北京音乐厅 Runtime 新年音乐会标题未能在当前所查 CNSO 官方排期中可靠对应，来源归属和节目仍需人工/后续官方证据核实。
- 2027-01-23、2027-02-21 的排期页面未给出完整开演时间或节目字段，不据标题填充。
- 未覆盖的来源不等于来源没有价值；运行 `ok_zero` 只能解释某一次扫描的结果。

## 7. 证据路径与可复核材料

- 当前正式交付：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/m4_s3_manifest.json`、`m4_s3_recommendations.csv`、`inputs/`。
- CNSO、CPO、Wu、KAJIMOTO 当前 Runtime/配置能力：仓库 `chordin_event_crawler/sources/cnso.py`、`cpo.py`、`wu_promotion.py`、`kajimoto.py`。根目录 `scripts/` 中有 CNSO/CPO smoke 脚本，但未发现二者独立 Runtime runner；Wu 与 KAJIMOTO 有 smoke 脚本和 Runtime runner。当前 M4 manifest 的 10 个 input source 不含四来源。
- 北京音乐厅当前 Runtime observation：`m4_s5_s1_root_sIVxcE/M4_S3_RUNS/20261127-231338-240598/inputs/_____-f8893688e4b8419f8efed614cb75a6cb.ndjson`。
- Wu 运行产物：`_m7_onboard_check/wu.sqlite`；Wu 页面面调查与逐场解析证据：`M7_WU_CASE_E_OFFICIAL_STOP_SURFACE_INVESTIGATION.md`、`M7_WU_RELATED_SOURCE_DESIGN_REVIEW.md`。
- KAJIMOTO fixture 与运行判断：`M7_WU_CASED_TEST_COUNT_AND_KAJIMOTO_FUTURE_CAPABILITY_REPORT.md`、`_m7_kajimoto_real_run_20261127_113725/`。
- CPO parser 历史 fixture：`fixtures/cpo/`；历史场次只证明解析能力，不代表当前覆盖。

## 官方页面

- [CNSO 演出日程](https://www.cnso.com.cn/zgjxyt/ycrc/ycrc.shtml)
- [CNSO 2026-12-10 回声三重奏详情](https://www.cnso.com.cn/zgjxyt/ycrc/202611/2022a53cd873473e8e9aee3304db6586.shtml)
- [CNSO 2026-12-18 不朽之爱详情](https://www.cnso.com.cn/zgjxyt/ycrc/202607/8098c6b81a1f4065befb344db2ea2722.shtml)
- [CNSO 2027-01-23 弦续红楼详情](https://www.cnso.com.cn/zgjxyt/ycrc/202607/30503588ca8c49719f2be3157e4d4b76.shtml)
- [CNSO 2026-2027 赛季排期页](https://www.cnso.com.cn/zgjxyt/ycrc/ycrc_8.shtml)
- [CPO 2026-2027 音乐季日程](https://www.cpolive.com/art/2026/9/18/art_1694_49322.html)
- [KAJIMOTO 2026-11-17 Schiff 公告](https://www.kajimotomusic.com/news/2026-11-17/)
- [KAJIMOTO Schiff 2027 场次页](https://www.kajimotomusic.com/concerts/sir-andras-schiff-2027/)







