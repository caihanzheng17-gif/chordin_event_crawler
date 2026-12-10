# M7 城市来源覆盖增量审查 — 基于既有调查的增量补缺（只读）

- 日期: 2026-12-02
- 性质: **严格只读**。未修改任何代码 / 测试 / fixtures / Runtime / `current_run.json` / Notion；未新增 Adapter；未运行采集；未发布正式交付。唯一新增物 = 本报告。临时网络取证仅低频只读 GET/POST，未触碰购票/下单流程，遇反爬/证书/报文门如实标记停止，未硬刷。
- 方法: 通读既有调查（NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION / NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP / GZ_SZ_PROMOTER_NEW_VENUE_RECON / M7_GUANGZHOU_THEATRE_ADAPTER_IMPLEMENTATION_PLAN / M7_GZDJY_ADAPTER_IMPLEMENTATION_REPORT / M7_GZDJY_REAL_RUN_VERIFICATION / V14_B2_QWEN_GUANGZHOU_RECON / M6_SOURCE_QUALITY_IMPROVEMENT_PRIORITY）+ **在 repo 复核既有调查结论（非重查）** + 少量低频只读连通性取证。
- 证据词汇: `VERIFIED`/`PARTIALLY_VERIFIED`/`UNVERIFIED`/`UNCONFIRMED`/`UNAVAILABLE`。四层来源状态: 来源调查 / Adapter / Runtime(真实运行&有效事件) / 正式交付(入 current_run)。**明确区分**：READY调查 ≠ 正式接入；离线fixture ≠ 真实运行；独立Runtime ≠ 正式交付；全国源 ≠ 地区源。
- 聚焦: 增量补缺（广州 + 南京/武汉/天津/香港），非全国盘点，不重复整份全量审计。

---

## 0. 起步事实复核结论（在 repo 内核对）

| 任务书给出的起步事实 | 复核结果 | 证据 |
|---|---|---|
| current_run `20261201-201121-900717` 输入(10源) | ✅ 一致 | `M4_S3_CURRENT/current_run.json` + `M4_S3_RUNS/20261201-201121-900717/m4_s3_manifest.json`，10 个唯一 source（NCPA/SHOAC/anticket/cnso/meet-in-shanghai/szbo/szso/szyyt×2/上海音乐厅/北京音乐厅），`cross_source_fid_groups=7`，recommendable=99/INCLUDED=61/OW=38，on_sale=18 |
| Adapter 清单（含 gzdjy、gso、xinghai） | ✅ 一致 | `chordin_event_crawler/sources/` 确含 gso.py(538行)/xinghai.py/gzdjy.py 等 24 个 adapter |
| run_*.py 含 run_gzdjy、run_cpo；**无 run_gso** | ✅ 一致 | `scripts/` 有 `run_gzdjy.py`、`run_cpo.py`；`ls scripts/run_gso.py` → **No such file**（仅 `gso_smoke.py`）；`run_xinghai.py` 同样不存在（仅 `xinghai_smoke.py`） |
| 广州: gzdjy REAL=ok_zero | ✅ 一致 | `._m7_gzdjy_real_20261202/gzdjy-38341c1511…ndjson` = `ok_zero`（0 事件）；线下 `._m7_gzdjy_offline_taskA` = 9 事件；**不在** M4_S3_RUNS（未交付） |
| 星海=xinghai.py 既有非新源 | ✅ 一致 | `xinghai.py` 存在，无 run，非主链 |
| GSO=gso.py 存在但无 run_gso、未入 current_run | ✅ 一致 | `gso.py` 完整 adapter（discovery=4 个乐季系列页），仅 `gso_smoke.py`；SOURCE_IMPLEMENTATION_ROADMAP.md 明载「广州 GSO/星海 适配器存在但未接主链，可达性受限」 |
| Wu=全国来源不计广州地区 | ✅ 一致 | 既有矩阵/报告明确 Wu=NATIONAL |
| CITY_TZ={深圳,广州,上海,北京} | ✅ 一致 | `pipeline/recommendation_filter.py:50-54` |
| `_CITY_CANONICAL`={上海市,北京市,广州市,深圳市} | ✅ 一致 | `pipeline/normalize.py:57-67`（新城须加归一，否则 `西安市`/`西安` dedup 会被当不同城市） |
| `_KNOWN_WHOLE_VENUES` 仅有「北京音乐厅」 | ✅ 一致 | `pipeline/normalize.py:22-25`（广州无 whole-venue 白名单 → `星海音乐厅` 会被 `split_venue` 切成 `venue=星海`/`hall=音乐厅` 脏数据；gzdjy 已在 adapter 层自行 split+override 覆盖） |

---

## 第一部分 广州覆盖矩阵

> 核对原则：星海/ GSO 是**既有源**（非本次新发现）；gzdjy REAL=ok_zero **不计有效供给**；Wu 全国不计广州地区。四层状态独立判定。

### 1.1 广州交响乐团 GSO — **重点核实：Adapter 有 / Runtime 无 / 正式交付无（未主链）**

| 层 | 状态 | 证据 |
|---|---|---|
| 来源调查 | 有（V14_B2_QWEN_GUANGZHOU_RECON §2，READY_FOR_IMPLEMENTATION） | `gso.org.cn` WordPress SSR，`portfolio/concert-{date}/` 一页一场，字段全（时间/场地/指挥/独奏/曲目/票价），ICP 粤ICP备07036372号 |
| Adapter | **有** | `chordin_event_crawler/sources/gso.py`（538 行，完整 discovery：乐季音乐会19/节庆2/下午茶4/乐聚星期三4 四系列页；build_event→venue 重钉星海→fingerprint→validate→lifecycle），测试 `tests/test_gso_adapter.py`，fixtures `fixtures/gso/` |
| Runtime（真实运行&有效事件） | **无** | **无 `run_gso.py`**（仅 `gso_smoke.py`）；SOURCE_IMPLEMENTATION_ROADMAP.md 明载「未接主链」，未见 GSO 真实 run 目录 |
| 正式交付（入 current_run） | **无** | 不在 manifest 10 源中；manifold 无 gso NDJSON |

**结论**：GSO 是「Adapter 完成、未接 Runtime、未正式交付」的既有源。其价值=program/price discovery 层，ticket_status 恒 UNKNOWN（`gso.py` 文字明载：GSO 暴露无票态，buy_url 指向星海已 404 的 PHP → `BUY_URL_UNAVAILABLE`）。不可作为新发现源。

### 1.2 星海音乐厅 — **既有源（Adapter 有 / Runtime 无 / 交付无）**

| 层 | 状态 | 证据 |
|---|---|---|
| 来源调查 | 有（V14_B2 §3，READY_WITH_CONCERNS；同 Ticket-Easy `thvendor` 平台族=SSO 同款） | `concerthall.com.cn`(/xinghaiconcert) SPA，`ticketonline.ticket-easy.cn/thvendor/ticket/*.xhtml`，errcode 1125=「项目Id不能为空」 |
| Adapter | **有** | `chordin_event_crawler/sources/xinghai.py`，测试 `tests/test_xinghai_adapter.py`，fixtures `fixtures/xinghai/` |
| Runtime | **无** | `run_xinghai.py` 不存在（仅 `xinghai_smoke.py`）；未接主链（ROADMAP 明载） |
| 正式交付 | **无** | 不在 current_run |

**结论**：星海是既有 adapter，非本次新发现。**已知结构性风险**（V14_B2 §6）：`split_venue` 无广州白名单 → `星海音乐厅` 会被切成 `venue=星海/hall=音乐厅` 脏数据；星海 adapter 需走「重钉 venue」模式（同 GSO/上海音乐厅）。这是广州 venue 规范化的**预留架构间隙**，非本次新增。

### 1.3 广州大剧院（gzdjy）— **正式开发但 REAL=ok_zero，未交付**

| 层 | 状态 | 证据 |
|---|---|---|
| 来源调查 | 有（DP-1 计划 vs V14_B2 早期「REJECTED as classical」**已推翻**） | V14_B2 §4 曾因「歌剧/音乐剧主导古典少 + gzdjy.com 劫持」判 REJECTED；其后 `M7_GUANGZHOU_THEATRE_ADAPTER_IMPLEMENTATION_PLAN.md` 用**真实官方域 `www.gzdjy.org`/`3w.gzdjy.org`**（非劫持的 gzdjy.com）实测 `MService.asmx/searchV5` POST→JSON、详情 `/piao/4/<id>.html` 结构化 Programme(CN+EN)+票价+演出者，判 READY_FOR_IMPLEMENTATION |
| Adapter | **有** | `sources/gzdjy.py` + `scripts/run_gzdjy.py` + `tests/test_gzdjy_adapter.py`(25 passed) + `fixtures/gzdjy/`（M7_GZDJY_ADAPTER_IMPLEMENTATION_REPORT） |
| Runtime（真实运行&有效事件） | **有但 `ok_zero`（0 事件，非有效供给）** | **真实验证已执行**：`._m7_gzdjy_real_20261202/gzdjy-38341c1511…ndjson` = `{outcome:ok_zero, events_emitted:0}`（实时目录当前仅 1 舞蹈项 → 0 音乐会 → 0 事件）。**REAL 运行机制已验证（目录近空时如实 ok_zero、0 失败），但无有效事件产出** |
| 正式交付（入 current_run） | **无** | 不在 manifest；M4_S3_RUNS 无 gzdjy |

**结论**：gzdjy Adapter + Runtime 已实现并真实验证过（ok_zero），但**没有产出可交付的有效事件**，且有两项未解决事项（`_extract_programme`/`_extract_performer_intro` 锚点错位致真实详情曲目/演员无法落库；per-scene 票态 `GetStrPriceInfoByTicketId` 恒空 → ticket_status 恒 UNKNOWN「可看不可购」）。**正式交付前置**=实时目录非空时段复采 + 提取锚点修复 + owner 决定离线 3 条推荐是否入链。

### 1.4 广州其他重点场馆 / 专业团体 / 主办 / 官方信息

| 来源 | 类型 | 四层判定 | 证据 / 备注 |
|---|---|---|---|
| 广东艺术剧院（广东演艺中心大剧院） | Venue | 调查=RESEARCH_NEEDED；Adapter 无；Runtime 无；交付无 | GZ_SZ_RECON §1.2：真实在营（票牛/chinaticket 足迹），售票走大麦/猫眼（已知 BLOCKED）；官方域未确认（本环境猜测域 502/000） |
| 广州中山纪念堂 | Venue | 调查=RESEARCH_NEEDED；其余无 | 官方域未命中，需经广州文旅台账/gz.gov.cn 复推 |
| 星海音乐学院（音乐厅） | Conservatory/补充 | 调查=DEFERRED/NOT_READY；其余无 | GZ_SZ_RECON §1.7：学生音乐会非售票，`_jsq_` JS 列表，商业值低；与「星海音乐厅」是**两个不同机构** |
| 广东民族乐团 / 广州青年交响乐团 / 广州室内乐团 | Ensemble | 调查=DEFER（古典价值低/已被星海+GSO 覆盖）；其余无 | V14_B2 §5 |
| 广东粤剧院 | Venue | 调查=REJECTED（戏曲非古典） | NEXT_REGIONS §3.1 |
| 广州友谊剧院 | Venue | 调查=RESEARCH_NEEDED（疑似 Cloudflare 劫持/停放） | GZ_SZ_RECON §1.8 |
| 海心沙 / 中体育馆 / 珠江钢琴 / Kayserburg | — | REJECTED（非古典售票厅） | — |
| **吴氏策划 / KAJIMOTO**（广州巡演） | **NATIONAL** | **不计广州地区** | 广州为 multi-city 巡演一站；星海/GSO venue 侧主办字段具名吴氏。**不重复计** |
| 广东省/广州市文旅演出审批 | 官方信息 | 调查=只读（涉外审批非全量国内名录） | 既有结论沿用，非全量国内古典供给源 |

**广州矩阵总述**：三大官方古典支柱 = GSO(adapter已有) + 星海(adapter已有) + Wu(全国)。**真正的新增缺口 = 广州大剧院 gzdjy**（adapter/runtime 已建，唯一阻塞为实时目录近空 + 提取锚点 + 票态）。广州已 `CITY_TZ` 内，推荐读路径**当前即通**——是唯一「立即可行动」的储备城市。但当前**没有任何广州事件入 current_run 正式交付**（GSO/星海/gzdjy 均不在 10 源中），广州的有效供给成熟度被「未接主链/未交付」**实际低估**——这是本部分最重要的增量结论之一。

---

## 第二部分 南京/武汉/天津/香港 增量矩阵

> 以既有报告（NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP §3 + SOURCE_RESERVE_INVESTIGATION §3）为基础，找出**报告未纳入、但可能有稳定古典供给**的来源，并指出广州以外储备城市明确遗漏。全国源（Wu/KAJIMOTO）不重复计地区。本章部分为「候选识别 + 低频只读连通性特征」，**未验证内容标 UNKNOWN，不硬刷**。

### 2.1 南京（A 梯队；报告主源=江苏大剧院 jsartcentre.org）

报告已纳入：江苏大剧院（READY_WITH_CONCERNS，unauth JSON `guide/newOperasDetail` 发现层已验证、票态需逆向麦座/HaoConnect）、南京保利（REJECTED SPA）、南京市文旅局（低值）、南艺（DEFERRED 教学）、江苏交响（不独立）、大麦（补充）。

**报告未纳入 / 可复核的潜在增量**：

| 来源 | 类型 | 本环境连通 | 潜在古典供给 | 判定 |
|---|---|---|---|---|
| 江苏演艺集团（江苏省属演艺集团/江苏交响上级） | Promoter/Group | UNVERIFIED（猜测域未枚举强证据） | 江苏交响乐季+省属院团，可能承载江苏大剧院以外的场次 | UNKNOWN；因南京古典高度集中于江苏大剧院单旗舰，增量边际低 |
| 南京保利官方域 | Venue | 报告已 REJECTED（SPA+captcha） | 经大麦/麦座覆盖 | 沿用 REJECTED |
| 江苏大剧院 venue 内「江苏大剧院 水滴影院/多功能厅」 | Venue（子厅） | 报告已覆盖（同一 adapter） | 高清放映/室内乐 | 已被江苏大剧院单 adapter 覆盖，不重复计 |

**南京明确增量**：核心就是**江苏大剧院单旗舰 Adapter**（报告已充分识别，READY_WITH_CONCERNS）。**主要缺口不在识别，而在 CITY_TZ 未含南京 + 票态逆向**——这两者决定「可行动」而非「发现」。无强遗漏。

### 2.2 武汉（A 梯队；报告主源=琴台音乐厅+大剧院 Polyt）

报告已纳入：琴台音乐厅 `qtconcerthall.polyt.cn`（READY_WITH_CONCERNS，Poly `/platform-backend` JSON 待渠道逆向）、琴台大剧院 `whqtdjy.polyt.cn`（同源）、武汉爱乐 whpo.cn（UNVERIFIED 502）、湖北省演艺集团（REJECTED）、武汉音乐学院（DEFERRED）、大麦/猫眼（补充/DEFERRED）。

**报告未纳入 / 可复核**：

| 来源 | 类型 | 本环境连通 | 潜在古典供给 | 判定 |
|---|---|---|---|---|
| 武汉爱乐乐团 `whpo.cn`/`whpo.com.cn` | Ensemble | **本会话 `http://www.whpo.cn/` → 502**（与报告一致，疑 WAF/geo 拦） | 武汉爱乐乐季（报告已识别，实际经琴台/保利平台呈现） | UNVERIFIED（环境）；乐季逐场经琴台 adapter 覆盖，不须独立接 |
| 湖北剧院 / 武汉人民剧院 / 湖北省歌舞剧院 | Venue | UNVERIFIED（低价值） | 歌剧/舞剧为主，古典交叉偶发 | 低值，不优先 |
| **琴台音乐厅 program 结构化** | 数据层 | 报告已识别（Poly API） | — | 已在主源覆盖 |

**武汉明确增量**：报告已充分覆盖（琴台双场馆一 adapter）。**唯一未决且决定性 = Poly 渠道参数逆向（`headers:E()`）+ CITY_TZ 加武汉**。无强遗漏来源。

### 2.3 天津（A 梯队；报告主源=天津演艺网 tjyy8）

报告已纳入：tjyy8.com（READY_FOR_IMPLEMENTATION，一个 adapter 覆盖市属场馆矩阵）、天津交响 tjsymphony.com（RESEARCH_NEEDED SPA）、天津大剧院保利（REJECTED SPA+captcha）、天津文旅资讯服务系统 whly.tj.gov.cn（RESEARCH_NEEDED）、天津音乐学院（DEFERRED）、天津歌舞剧院（REJECTED）。

**报告未纳入 / 可复核**：

| 来源 | 类型 | 本环境连通 | 潜在古典供给 | 判定 |
|---|---|---|---|---|
| **天津交响乐团 `tjsymphony.com`** | Ensemble | 报告=SPA 壳（万网 CDN 403） | 天津本地旗舰乐团乐季/节目策划 | REPORTED-RESEARCH_NEEDED；深爬成本高，逐场大概率经 tjyy8 覆盖。**不新增遗漏，仅为待验证主干线** |
| 天津文旅演出版 | 政府聚合 | 报告 RESEARCH_NEEDED | 结构化演出信息（第二来源交叉） | 补充层，不作主源 |
| 天津音乐厅（场地形态） | Venue | 报告=「以场地形态存在」 | 经 tjyy8 | 不重复计 |
| 津湾大剧院 / 中华剧院 / 西岸艺术馆 / 声色音乐空间 / 滨海场馆 | Venue | 报告已识别（tjyy8 覆盖矩阵） | 古典+跨界 | 全部经 tjyy8 单 adapter，不重复计 |

**天津明确增量**：报告已充分覆盖（tjyy8 一个 adapter = 整个矩阵）。本会话 `tjyy8.com` → 200（与报告 VERIFIED 一致）。**无强遗漏**；前置= C:\CITY_TZ 加天津 + CLASSICAL 过滤。

### 2.4 香港（独立市场；报告主源=HK Phil）

报告已纳入：HK Phil `hkphil.org`（READY_FOR_IMPLEMENTATION，Gatsby 静态，`/concert/{slug}`）、康文署 LCSD（READY_WITH_CONCERNS）、香港艺术节（READY_WITH_CONCERNS，SPA）、URBTIX（DEFERRED，JS 反爬）、香港小交响 hksl.org（RESEARCH_NEEDED，000）、香港中乐团 hkco.org（REJECTED 古典价值低）、西九 M+/自由空间（REJECTED/DEFERRED）、hkticketing（DEFERRED）。

**报告未纳入 / 可复核（本会话低频只读连通性特征）**：

| 来源 | 类型 | 本环境连通（本次只读） | 潜在古典供给 | 判定 |
|---|---|---|---|---|
| **HK Phil `hkphil.org`** | Ensemble | **200**（本次确认） | 全年 30+ 场国际乐季 | 主源 READY_FOR_IMPLEMENTATION |
| 香港艺术节 `hk.artsfestival.org` | Promoter | **200**（本次确认） | 年度 2-3 月音乐/歌剧 | READY_WITH_CONCERNS（SPA 需反推 API） |
| LCSD `lcsd.gov.hk` | 政府/主办 | 本会话 000（报告记录「至少一次 200」，连通不稳） | 节目单/音乐事务处 | READY_WITH_CONCERNS；海外连通需专门代理 |
| 飞跃演奏香港（Premiere Performances，室内乐 Promoter） | Promoter（室内乐） | 本会话 `premiereperformances.org` 000 | 香港室内乐巡演（国际钢琴/弦乐独奏） | **报告未纳入**；本环境不可达 → UNKNOWN，香港连通/代理下复探；室内乐供给真实但规模小于 HK Phil |
| 香港文化中心 / 香港大会堂（直连） | Venue | 本会话 lcsd Programme/音乐 `/…index.html` 000、HKCC 直连 404 | 属 LCSD 体系 | 归 LCSD/URBTIX，不独立计 |
| Musica Viva / 香港弦乐团（姚珏）等本地室内乐团 | Ensemble | UNVERIFIED（未枚举强证据） | 本地室内/弦乐 | RESEARCH_NEEDED；规模小，价值次于 HK Phil |

**香港明确增量**：主源清晰 = HK Phil。**报告未纳入但值得香港连通环境复探的候选 = 飞跃演奏香港（Premiere Performances，室内乐 Promoter）+ 香港小交响 hksl.org**（报告已列 RESEARCH_NEEDED）。香港**独立数据策略前置**（bilingual dedup、URBTIX/HK Ticketing 票务语义、`Asia/Hong_Kong` 时区、海外连通代理）是立项门槛，非来源识别缺。

### 2.5 广州以外储备城市明确遗漏（不罗列所有音乐厅）

| 城市 | 明确遗漏 / 缺口 | 判定 |
|---|---|---|
| 南京 | **无强遗漏来源**；缺口在「CITY_TZ 加南京 + 麦座/签名单票态逆向」而非「缺识别」 | 前置项=owner 扩表 + 票态逆向（一次性） |
| 武汉 | **无强遗漏来源**；唯一未决 = Poly 渠道参数逆向（一次性） | 前置项=CITY_TZ 加武汉 + 渠道逆向 |
| 天津 | **无强遗漏来源**；tjyy8 单 adapter 全覆盖 | 前置项=CITY_TZ 加天津 + CLASSICAL 过滤 |
| 香港 | **候选遗漏**：飞跃演奏香港（室内乐 Promoter）、香港小交响 hksl.org；均受海外连通限制 | 报告未纳入；需香港专用代理下复探 |
| 西安/成都/无锡/杭州/重庆 | 沿既有报告：西安 xianch.com 环境阻塞（需国内探针）；成都 cdsymphony 单源强/无票态/年份歧义；无锡量薄；杭州/重庆暂缓 | 非本轮目标城，沿用 |

---

## 第三部分 统一来源状态（每源四层独立判定）

> 四层独立看：来源调查 / Adapter / Runtime(真实运行&有效事件) / 正式交付(入 current_run)。有/无/部分。仔细区分：离线fixture vs 真实运行；独立Runtime vs 正式交付；全国 vs 地区；真实场次发现 vs 推荐资格。

### 3.1 广州相关源

| 来源 | 类型 | 来源调查 | Adapter | Runtime(真实运行&有效事件) | 正式交付(入current_run) |
|---|---|---|---|---|---|
| **广州大剧院 gzdjy** | 地区 Venue | 有（VERIFIED READY_FOR_IMPLEMENTATION，DP-1） | 有（gzdjy.py+run_gzdjy.py+25 tests+fixtures） | **有机制/无有效事件**（真实 run=ok_zero 0事件；离线 fixture=9）；提取锚点有缺陷 | 无 |
| **广州交响乐团 GSO** | 地区 Ensemble | 有（READY_FOR_IMPLEMENTATION，V14_B2 §2） | 有（gso.py 538行+test+fixtures） | **无**（无 run_gso.py，仅 smoke，未主链） | 无 |
| **星海音乐厅** | 地区 Venue | 有（READY_WITH_CONCERNS；Ticket-Easy thvendor） | 有（xinghai.py+test+fixtures） | **无**（无 run_xinghai.py，仅 smoke，未主链） | 无 |
| 广东艺术剧院/中山纪念堂 | 地区 Venue | 部分（RESEARCH_NEEDED） | 无 | 无 | 无 |
| Wu/KAJIMOTO | **NATIONAL** | 有（既有） | 有（既有） | 有（真实运行，广州为多城一站） | Wu 在 run_wu（登记非区交付）；**不计广州地区** |

### 3.2 储备城市主源（报告已识别）

| 来源 | 类型 | 来源调查 | Adapter | Runtime | 正式交付 |
|---|---|---|---|---|---|
| 江苏大剧院（南京） | 地区 Venue | 有（READY_WITH_CONCERNS，unauth JSON 发现层 VERIFIED） | 无（仅报告） | 无 | 无 |
| 琴台音乐厅+大剧院（武汉） | 地区 Venue（Poly） | 有（READY_WITH_CONCERNS，/platform-backend JSON） | 无 | 无 | 无 |
| 天津演艺网 tjyy8 | 地区 Ticket/聚合 | 有（READY_FOR_IMPLEMENTATION，服务端 HTML VERIFIED 200） | 无 | 无 | 无 |
| HK Phil（香港） | 地区 Ensemble | 有（READY_FOR_IMPLEMENTATION，VERIFIED 200） | 无 | 无 | 无 |
| 香港艺术节 / LCSD | 地区 | 有（READY_WITH_CONCERNS） | 无 | 无 | 无 |

### 3.3 关键区分提示
- **gzdjy 的「Runtime」= 有（机制验证）+ 0 有效事件**：REAL run 已执行但 ok_zero，**不能算「有效供给」**，与 GSO/星海「无 runtime」是不同层状态。
- **离线 fixture（9 事件/3 recommendable）≠ 真实有效事件**：gzdjy 离线 9 事件仅证明链路/分类/多场次正确，正式交付须真实目录非空时复采。
- **南京/武汉/天津/香港均为「报告已识别、无 adapter」**：REAL 读路径全被 CITY_TZ 门禁挡（除广州外）。
- **推荐资格 vs 真实场次**：gzdjy 离线 3 条 CLASSICAL VERIFIED rec=1，但 ticket_status 全 UNKNOWN → 「可看不可购」；这是内容发现成功、可行动性未达，二义不可混。

---

## 第四部分 增量价值排序

排序标准：①发现未覆盖真实古典演出 ②城市/日期/时间/场馆/节目 ③稳定持续供给 ④补缺 program/performers/price/票态 ⑤接入成本。P0=立即启动 / P1=近期 / P2=保留观察 / DROP=无价值或被覆盖。

| 序 | 项 | 理由（证据） | 定级 |
|---|---|---|---|
| 1 | **广州大剧院 gzdjy 正式交付前置**（实时目录非空复采 + 提取锚点修复 + owner 定 3 条入链） | 唯一「CITY_TZ 已含广州、推荐读路径即通」；adapter/runtime 已建；**只差一次非空真实采样 + 两个已知小修**。当前耗时最低的「立即产出广州有效推荐」路径 | **P0** |
| 2 | **把 GSO / 星海 接主链（run_gso.py/run_xinghai.py + 真实运行 + 交付）** | 两者 adapter 均已完整建成但**未接 Runtime/未交付**（ROADMAP 明载）——这是存量资产未兑现，非新开发；星海补 GSO 缺失的**售票态/购票**，GSO 补星海缺的**曲目/演奏/票价文案**，互补。广州覆盖缺「有效供给成熟度」主要在此 | **P0（存量激活）** |
| 3 | **南京江苏大剧院 Adapter 开发** | READY_WITH_CONCERNS；unauth JSON 发现层已验证；单旗舰覆盖南京绝大部分职业古典（江苏交响+国际独奏+新年季+室内乐）；高增量；**前置=CITY_TZ 加南京 + 麦座/签名单票态逆向** | **P1** |
| 4 | **武汉琴台双场馆 Poly Adapter** | READY_WITH_CONCERNS；Poly `/platform-backend` JSON 全字段（含票价/售态）；**一次渠道逆向**；武汉爱乐乐季+琴台音乐节高频；**前置=CITY_TZ 加武汉** | **P1** |
| 5 | **天津 tjyy8 Adapter** | READY_FOR_IMPLEMENTATION；服务端 HTML、一个 adapter 覆盖整个市属矩阵、字段全（日期/时间/双价/售票状态）；**接入成本最低**（较南京/武汉）；**前置=CITY_TZ 加天津 + CLASSICAL 过滤** | **P1** |
| 6 | **香港 HK Phil 独立接入** | 增量大、无重复、单源成规模；**但须先做独立数据策略（bilingual/时区/URBTIX/海外连通）** + CITY_TZ 含 `Asia/Hong_Kong`；工程差异化投入高于内地新城 → 排 P1 末 | **P1（独立立项）** |
| 7 | 香港候选复探（飞跃演奏香港/香港小交响 hksl） | 报告未纳入；香港室内乐真实但规模小；**本环境不可达（000）**，须香港专用代理/公网复核 | **P2（观察）** |
| 8 | 西安（xianch.com 环境阻塞，须国内探针）、成都（单源/无票态/年份歧义）、无锡（量薄 8-16 场）、杭州/重庆（暂缓） | 均沿既有报告结论，A 梯队之外；待触发条件复评 | **P2（观察/暂缓）** |
| 9 | 广东艺术剧院/中山纪念堂/星海音乐学院/广州民族乐团等 | 非售票古典源 / 大麦猫眼阻断 / 古典价值低 / 已被星海+GSO 覆盖 | **DROP / 低值** |

**增量价值总断**：
- **最大真实增量**：南京江苏大剧院（新建城、高覆盖）≈ 武汉琴台（Poly 全字段）> 天津 tjyy8（易接入）≈ 香港 HK Phil（增量大但投入高）。
- **最「立即」**：广州大剧院 gzdjy（唯一读路径已通，只差非空采样+小修）。
- **最被低估的存量**：GSO/星海 adapter 已建成但未接主链/未交付——「零新开发即可提升广州有效供给」的唯一机会。

---

## 第五部分 当前交付证据路径

- 正式交付指针：`M4_S3_CURRENT/current_run.json`（delivery_id `20261201-201121-900717`）
- 交付物：`M4_S3_RUNS/20261201-201121-900717/m4_s3_recommendations.csv`、`m4_s3_manifest.json`、`inputs/*.ndjson`（10 源）
- gzdjy 证据（未交付）：线下 `._m7_gzdjy_offline_taskA/gzdjy-f997db9…ndjson`（9 事件/3 rec）；真实 `._m7_gzdjy_real_20261202/gzdjy-38341c1…ndjson`（ok_zero）
- 来源代码：`chordin_event_crawler/sources/{gzdjy,gso,xinghai}.py`
- 来源运行入口：`scripts/run_gzdjy.py`（存在）；`scripts/run_gso.py` / `run_xinghai.py`（**不存在**，仅 `gso_smoke.py`/`xinghai_smoke.py`）
- 来源测试/fixtures：`chordin_event_crawler/tests/test_{gzdjy,gso,xinghai}_adapter.py`、`fixtures/{gzdjy,gso,xinghai}/`
- 冻结基建：`chordin_event_crawler/pipeline/recommendation_filter.py:50`（CITY_TZ）、`normalize.py:57`（_CITY_CANONICAL）、`normalize.py:22`（_KNOWN_WHOLE_VENUES 仅北京音乐厅）
- 既有调查：`NEXT_REGIONS_SOURCE_RESERVE_INVESTIGATION.md`、`NEXT_REGIONS_DOMESTIC_CITY_RESERVE_MAP.md`、`M7_GZDJY_ADAPTER_IMPLEMENTATION_REPORT.md`、`M7_GZDJY_REAL_RUN_VERIFICATION.md`、`M7_GUANGZHOU_THEATRE_ADAPTER_IMPLEMENTATION_PLAN.md`、`SOURCE_IMPLEMENTATION_ROADMAP.md`

---

## 第六部分 建议下一批实际接入任务清单（按优先级）

> 供决策，非 auto-commit；每项均在前置授权 + 真实验证通过后才做正式交付。

**第一批（当前交付下一轮，广州存量激活）**
1. **gzdjy 正式交付前置**：实时目录非空时段 `--real` 复采（验证 ok_zero→非空转变）；修复 `_extract_programme`/`_extract_performer_intro` 锚点错位（`M7_GZDJY_REAL_RUN_VERIFICATION` 未解决事项 1），使真实详情曲目/演员可落库；owner 决定离线 3 条 CLASSICAL 推荐是否入链（含 per-scene 票态仍 UNKNOWN「可看不可购」语义确认）。
2. **GSO 接主链**：新增 `scripts/run_gso.py`（复用 gso.py 现成 adapter）+ 一次真实运行验证有效事件；不改 Frozen Core。
3. **星海接主链**：新增 `scripts/run_xinghai.py`（须以「重钉 venue=星海音乐厅」模式绕开 split_venue 无白名单间隙，或 owner 授权在 normalize 增广州 whole-venue 白名单）+ 真实运行。
   - 以上 3 项完成 = 广州在 current_run 首次真正有「有效供给」（gzdjy 若非空 + GSO/星海），兑现广州「CITY_TZ 已含、读路径即通」的硬优势。

**第二批（新城，需 owner CITY_TZ 扩表前置 + 城市归一）**
4. **南京**：owner 加 `CITY_TZ["南京"]=Asia/Shanghai` + `_CITY_CANONICAL["南京市"]="南京"`；开发江苏大剧院 adapter（发现层 unauth JSON 已验证）；逆向麦座/HaoConnect 逐场票态（一次性）或接受项目级无票态。
5. **武汉**：owner 加 `CITY_TZ["武汉"]` + 归一；开发琴台双场馆 Poly adapter（routes：qtconcerthall.polyt.cn + whqtdjy.polyt.cn）；逆向 `headers:E()` 渠道参数（一次性）。
6. **天津**：owner 加 `CITY_TZ["天津"]` + 归一；开发 tjyy8 adapter（服务端 HTML，单 adapter 覆盖矩阵）+ CLASSICAL 过滤。
7. **香港**：owner 加 `CITY_TZ["香港"]=Asia/Hong_Kong` + bilingual 名匹配 + URBTIX/HK Ticketing 票务语义 + 海外连通代理策略；开发 HK Phil adapter（独立立项）。

**第三批（观察/复探，触发即复评）**
8. 西安 xianch.com 国内探针；无锡锡交 chanId=37 周期性复跑；香港飞跃演奏/ hksl 香港连通下复探；杭州 HQPO/浙江交响正确域公网复核。

---

## 第七部分 局限声明

- 本报告为**只读增量补缺**，未重做全部网络/全量审计；南京/武汉/天津/香港四个储备城市的具体 Adapter 尚未实现，其「Adapter/Runtime/交付」层状态一律「无」，来源调查层沿用既有报告结论。
- 本会话做的低频只读连通性取证仅 8 项（hksl/LCSD/香港艺术节/tjyy8/whpo/jsartcentre/premiereperformances/HKCC），用于确认香港/天津/部分汉口连通特征；多数 `.cn`/`000` 为代理/区域连通伪影（与既有报告一致），**不当作来源正式性判定**。
- gzdjy 的「Runtime 有效事件」以真实 run `ok_zero` 为准；离线 9 事件仅为链路验证，非可交付供给。GSO/星海 adapter 已建成但**未接主链、未真实运行、未交付**（ROADMAP 明载）——本报告将其标为「存量未兑现」，非凭空推断。
- 未验证来源（南京演艺集团、香港飞跃演奏详情、湖北剧院等）一律标 UNKNOWN/低值，未臆造。
- 所有推荐/INCLUDED/on_sale 数字以 `20261201-201121-900717` 实测为准。

---

*本报告为只读增量补缺审查依据；未对仓库代码/Adapter/Runtime/Frozen Core/current_run.json/历史归档/Notion/测试/fixtures 作任何改动。*
