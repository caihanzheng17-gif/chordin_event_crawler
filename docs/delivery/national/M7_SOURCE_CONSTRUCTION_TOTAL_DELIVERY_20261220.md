# M7 城市来源建设与完善阶段 —— 总交付报告（阶段 1-5）

- **Date**: 2026-12-20（北京时间）
- **任务**: M7「城市来源建设与完善阶段」连续任务（Owner 顺序授权，阶段间不逐项等确认）
- **性质**: 阶段 1 已正式发布；阶段 2-4 为只读调查（未建 Adapter / 未正式发布，遵守授权边界）
- **执行范围**: 重庆大剧院核心复核与正式发布；武汉、重庆官方审批来源调查；武汉、重庆全国来源（吴氏）覆盖；宁波、贵阳、温州新城市调查

---

## 〇、执行总览（与授权顺序逐项对照）

| 阶段 | 任务 | 结果 | 状态 |
|---|---|---|---|
| 1 | 重庆大剧院核心来源复核/修复/实现/隔离验证 | `cqdjy` Adapter + 21 场真实采集 + 隔离 M4（+21 obs/+2 rec/+1 INCLUDED 零回归） | ✅ 完成 |
| 1 | 重庆满足条件后正式采集/M4 发布/切生产指针 | delivery **`20261220-020758-110836`** 已切指针并回读确认；Git `1bce3e4` 已 push | ✅ **PUBLISHED** |
| 2 | 武汉、重庆官方审批来源调查 | 武汉 **DEFER**；重庆 **DISCOVERY_ONLY**（只读） | ✅ 完成调查 |
| 3 | 武汉、重庆全国来源覆盖（重点吴氏） | Wu 对武汉/重庆 **维持现状，无需开发**（只读） | ✅ 完成调查 |
| 4 | 宁波、贵阳、温州新城市调查 | 温州 **READY_FOR_ADAPTER**（待授权）；宁波/贵阳 **DEFER**（只读） | ✅ 完成调查 |
| 4 | 新城市 Adapter 实现与正式发布 | **不在本次授权内**，未实施 | — |
| 全程 | 修改 Frozen Core / 全局分类器 / 推荐规则 | **未改**（仅新增重庆城市时区/归一配置，Owner 授权的最小必需项） | ✅ 遵守 |

---

## 一、阶段 1：重庆大剧院 `cqdjy` 复核、修复、实现与正式发布

### 1.1 历史结论证伪（核心交付）

历史调查 `docs/reports/CHONGQING_SOURCE_SURVEY.md`（2026-12-16）判重庆大剧院「排期走公众号 + 大麦；`cqdjy` 疑似停放页；无结构化独立站」→ 重庆整体「暂缓/观望」。**本轮（2026-12-20）实证证伪**：

- `cqdjy.polyt.cn` 是与无锡 `wxdjy`、武汉 `whqt` **完全同构**的**正常运行保利 thpc-web 站点**；裸 HTML 是空 `#app` Vue 客户端渲染壳（历史误判根因）。
- 带公开 `Channel: theatre_pc` 头（官方公开 JS `app.e0613ec1.js` 明文常量，非签名非逆向）+ `City-Code: 500100` 即返回重庆大剧院真实在售逐场榜单。
- 误判根因：历史调查（2026-12-16）早于武汉琴台 2026-12-20 确认公开 `Channel` 头，从未尝试该入口。

### 1.2 实现

- `chordins_core/sources/cqdjy.py` + `scripts/run_cqdjy.py`（重庆大剧院场馆过滤，venueId=107 的大/中/小剧场+户外广场）
- `CITY_TZ["重庆"]="Asia/Shanghai"` + `_CITY_CANONICAL["重庆市"]="重庆"`（最小 +1 行，各自带测试）
- `sources/registry.py` 登记 `cqdjy` SourceCapability（Discovery/concrete_stop）
- 11 个真实 fixtures（floor_billboard + 11 个产品 shows）
- 测试 `tests/test_cqdjy_adapter.py`（13 项）+ `test_m4_s3_recommendation_filter.py` 重庆块（4 项）

### 1.3 隔离与正式验证

- 真实采集：**21 场**逐场事件（全带日期+墙钟开演时间+场馆，ticket 恒 UNKNOWN）
- 隔离 M4（27 源 = 26 基线 + cqdjy，today=2026-12-20）：958 obs/948 events/213 recommendable/75 INCLUDED
- **非重庆 211 行逐字段差异 0（零回归）**；run_id_conflicts 空；cross_fid 10（与基线一致）

### 1.4 正式发布（Owner 授权）

- delivery **`20261220-020758-110836`**（local_today=2026-12-20，window 30）；current_run 已原子切换并回读确认
- 重庆净增 **+21 obs / +2 recommendable / +1 INCLUDED**（克莱德曼《爱·永恒》12-28，跨界标记「艺人单独命中，待人工复核」）
- 旧 delivery（`20261220-010631-408865` 及更早）全部保留
- 测试全量 **2207 passed / 3 skipped**；Git commit **`1bce3e4`** 已 push，HEAD==origin/master

**诚实说明**：唯一窗内冻结判 CLASSICAL 的推荐行是跨界克莱德曼；真实维也纳之声交响新年（01-01）被冻结分类器判 None/NEEDS_CHECK（词表覆盖局限，改 classify=Frozen Core 超本轮边界，留 Owner 决策）。

---

## 二、阶段 2：武汉、重庆官方审批来源调查

### 2.1 武汉 — 建议 `DEFER`（OBSERVE-on-signal）

| 维度 | 结论 |
|---|---|
| 湖北省文旅厅 `wlt.hubei.gov.cn` | 审批/通知栏要么 403(WAF) 要么 JS-SPA 无 SSR 列表，**无**广东式 `audit_newspjggg/` 时序专栏 |
| 武汉市文旅局（正确域 `wlj.wuhan.gov.cn`） | 通知公告只含罚单/质保金/旅游经营类，**零营业性演出审批列**；fdzdgknr 为 JS 壳 |
| 信用湖北/信用武汉双公示 | 仅按法人统一社会信用代码查询（湖北 API 无码即 500；武汉被 418 反爬），无法按「演出」关键词/日历枚举 |
| 独立增量（相对 whqt） | **零**：whqt 已提供琴台真实逐场（日期+开演钟点）；湖北/武汉审批面无结构化时序出口 |
| 能否产 Event/M4 | 不能（审批≠可售场次、无钟点；且连审批列表都拿不到） |

触发复评条件：湖北/武汉出现类广东 `audit_newspjggg/` 的公开 SSR 分页演出审批专栏，或信用平台开放按事项批量导出。

### 2.2 重庆 — 建议 `DISCOVERY_ONLY`

| 维度 | 结论 |
|---|---|
| 入口 `whlyw.cq.gov.cn/.../whxzxkjg/` | **HTTP 200**，SSR HTML 表格可解析，文化/行政许可结果 404 条，历史 2023-07~2026-12（index_26 末页） |
| 数据形态 | 周更批次（演出类单列）；字段=许可编号/许可对象/许可事项/演出地址/演出时间(仅日期区间)/许可日期/许可机关 |
| **开演钟点** | **无**（两台详情全文正则扫描零命中）→ 结构上不能产推荐 Event |
| 独立增量 | **有**：国泰艺术中心两场交响新年音乐会（德国杜塞尔多夫青年交响 2027-01-02、维也纳之声2027 2027-01-08），非 cqdjy 覆盖，可作窗内候选预警线索 |
| 建议 | **DISCOVERY_ONLY**：复用 `gd_whly_approval` 的 `ApprovalCandidate` + `maybe_classical` 模式（城市归一+场馆识别待 owner 决策），不改 Frozen/Event/M4，不切指针 |

---

## 三、阶段 3：武汉、重庆全国来源覆盖（重点吴氏）

**Wu Promotion（吴氏策划）对武汉 / 重庆 → 维持现状，无需开发。**

| 来源 | 武汉项目线索 | 武汉具体场次 | 重庆项目线索 | 重庆具体场次 | 建议 |
|---|---|---|---|---|---|
| **Wu Promotion** | ✅ 发现项目线索（news_1447 Vogler 点名"Wuhan"停靠城市，但巡演窗 2026-12-03..14 已过） | ❌ 未发现（无武汉 venue/日期/票链；adapter 对 1447 产出 0 event） | ❌ 未发现（全 19 篇+索引+首页 slider 零"chongqing/重庆"提及） | ❌ | 维持现状（零代码） |
| **KAJIMOTO** | ❌ | ❌（`CHINA_CITY_SET={上海,北京,香港}`） | ❌ | ❌ | 维持现状 |
| **武汉 whqt（既有 M4）** | 已进入 Event/推荐（保利逐场源，17 场/2 INCLUDED） | — | — | — | 无需 Wu |
| **重庆 cqdjy（既有 M4）** | — | — | — | 已进入 Event/推荐（保利逐场源，21 场/+1 INCLUDED） | 无需 Wu |

要点：
- 武汉仅 news_1447 一篇给「城市停靠线索」级信号，但无逐场结构与当前窗口增量；两城均已由第一方保利逐场源（whqt/cqdjy）官方覆盖。
- 当前 Wu Adapter 两类缺项（1447 不在默认 news id 集；武汉不在城市 token/venue 表）→ 即使处理也被静默丢弃；因属低价值且已过时，**不开发**。
- 唯一与武汉/重庆无关但值得推进的代码方向：news_1445（Khatia 2026 取消公告）→ project-lead REGRESS/CLOSED 通道。

---

## 四、阶段 4：宁波、贵阳、温州新城市调查

**排序：温州（READY_FOR_ADAPTER） ≫ 宁波 = 贵阳（DEFER）**

### 4.1 温州 — `READY_FOR_ADAPTER`（本轮唯一可据实推荐的城市）

| 维度 | 结论 |
|---|---|
| 核心剧院 | 温州大剧院（保利运营） |
| 主要官方来源 | `wzdjy.polyt.cn/platform-backend`（与 wxdjy/whqt/cqdjy 同构保利产线，City-Code 330300） |
| 发现能力 | floor-bill-board 发现 + shows 逐场 `showTime`（含墙钟开演钟点，如 2027.01.02 19:30） |
| 真实未来场次 | ~17 逐场（2026-12-28..2027-02） |
| CLASSICAL 候选 | ~3-4（格鲁吉亚国家爱乐 01-02、维也纳皇家交响 12-28、肖邦全集 01-15、奥斯卡金曲 01-16——**仅记录候选，须冻结 classify 裁决，不自标**） |
| 独立增量 | **全新城市净增量**（当前生产 27 源零温州条目，接入零回归） |
| 前置 | **owner 决策**：`CITY_TZ["温州"]=Asia/Shanghai` + `_CITY_CANONICAL["温州市"]="温州"`（否则恒 NEEDS_REVIEW） |
| 注意 | source_url=wzdjy.polyt.cn/#/detail?productId=；**按 cityName=温州 过滤**（榜单夹带杭州/宁波）；ticket 恒 UNKNOWN（showStatusName「售票中」与 stopSale=True 矛盾，不据此断言 ON_SALE） |
| ⚠️ 授权 | **新城市 Adapter 实现与正式发布不在本次授权内，需 owner 另授权** |

### 4.2 宁波 — `DEFER`

| 维度 | 结论 |
|---|---|
| 宁波大剧院 `nbdjy.com` | DNS 到加速乐 WAF，全部 000（连接被 TLS/连接层重置，连 JS 挑战页都不回） |
| 宁波交响乐团 `nbso.org.cn` | HTTP 200 但正文「站点已暂停」 |
| 宁波文化广场大剧院 | 无独立官方域（候选域全 NXDOMAIN 或 squatter） |
| 宁波文旅局 `wglyj.ningbo.gov.cn` | 门户可达，但**无营业性演出审批逐场栏目** |
| 建议 | **DEFER**（重启条件：nbdjy CDN 撤墙/出 API、nbso 恢复、或文化广场出现可达官方 outlet；可保留吴氏线索层被动观察） |

### 4.3 贵阳 — `DEFER`

| 维度 | 结论 |
|---|---|
| 贵阳交响 GYSO | **无功能性官网**（gyso.cn 404/503、gyso.net/com 均为停放页/占位），唯一主渠道=微信公众号（无法结构化抓逐场） |
| 贵阳大剧院 | 无可达后端（gzdjy 系=广州大剧院，与贵阳无关，已避坑） |
| 贵阳文旅审批 | 贵阳市/贵州省文旅厅门户可达，但**无逐场演出审批公示** |
| 建议 | **DEFER**（重启条件：GYSO/贵阳大剧院出现可逐场官源；或产品立项「大麦/猫眼按城查询」泛用票务 DISCOVERY——须单独评估，非贵阳专属） |

### 4.4 横向小观察

温州 Poly `floor-bill-board` 榜单夹带杭州/宁波产品 → 印证保利 `platform-backend` 是多城混合产线（与 whqt/wxdjy/cqdjy 同一体系）；未来若某城出现可达 Poly 子域可低成本复用（宁波当前无可达 Poly 子域）。

---

## 五、下一轮城市建设优先级

1. **温州（推荐优先）**：唯一满足「官方逐场源 + 详情页 + 开演钟点 + 可达 + 全新增量」门槛的城市。前提：owner 决策 CITY_TZ/归一扩展 + 新城市 Adapter 实现与正式发布授权。按 `wxdjy.py` 蓝图实现 `sources/wzdjy.py` → 隔离 M4 验证窗内 CLASSICAL 候选后再定正式发布。
2. **贵阳 / 宁波**：维持 DEFER，达到各自重启条件（官源落成）时复评。
3. **审批 DISCOVERY 线索层（机会项）**：重庆 `whlyw.cq.gov.cn` 已确认可作发现层（国泰两场交响），待 owner 决策是否按 `gd_whly_approval` 模式实施（仅 Discovery/ProjectLead，不产 Event）。

---

## 六、已正式发布来源清单 / 已实现未发布 / Discovery-only / 观察 / 暂缓

### 正式生产来源（本任务新增）
- **重庆大剧院 `cqdjy`**（保利 platform-backend，逐场 concrete_stop，City-Code 500100）—— 已接入 M4，delivery `20261220-020758-110836`（27 源），current_run 已切。

### 已实现未发布（本任务）
- 无（重庆大剧院已发布；其余均为只读调查结果）。

### Discovery-only（建议，待 owner 决策）
- **重庆官方审批**（`whlyw.cq.gov.cn`）：唯一稳定/周更/官方/SSR 的审批出口，但无钟点、属「获批项目」→ 仅 Discovery/ProjectLead 线索层，可复用 `gd_whly_approval` 模式。

### 观察来源
- **吴氏武汉停靠**（news_1447 Vogler 点名 Wuhan）：仅城市停靠线索、无逐场结构、窗口已过 → 观察，不开发。
- **武汉审批 DEFER-on-signal**（若湖北/武汉出现 SSR 时序审批专栏再 OBSERVE→复评）。

### 暂缓来源（DEFER）
- 湖北/武汉官方演出审批（结构性缺失/WAF/仅法人查询）。
- 宁波（官方逐场源缺失/WAF 封）。
- 贵阳（GYSO 无官网/仅公众号）。

### READY_FOR_ADAPTER（待 owner 授权）
- **温州大剧院 `wzdjy`**（同构保利，City-Code 330300）—— 来源现成、增量真实、成本低，待 owner 授权实现 + CITY_TZ/归一扩展。

---

## 七、Git 与生产交付

- **阶段 1 正式发布已交付**：commit `1bce3e4`（feat(chongqing): cqdjy 正式接入 M4 并切换生产指针）已 push，**HEAD == origin/master == `1bce3e4`**。
- 生产指针：`M4_S3_CURRENT/current_run.json` → **`20261220-020758-110836`**（27 源，local_today=2026-12-20）。
- 旧 delivery 全部保留；M4_S3 正式数据 gitignored 不占树。
- 阶段 2-4 为只读调查，未产生 Git 提交（仅证据文件在 git 未跟踪的 `_phase*` 目录）。

## 八、测试与零回归

- 阶段 1：全量 **2207 passed / 3 skipped**（3 skip 均为环境 symlink 权限，与本次无关；基线 2190 + 本轮 17 项）。
- 隔离 M4 零回归：非重庆 211 行逐字段差异 0；无 run_id 冲突；cross_fid 10 与基线一致。
- 阶段 2-4 只读调查：无代码改动、无测试变化。

## 九、未解决问题 / 交由 Owner

1. **Frozen classify 词表覆盖局限**（武汉 8 场 + 重庆 1 场真实交响新年音乐会被判 None/NEEDS_CHECK）：`CLASSICAL_COMPOSERS` 仅 21 位不收录柴可夫斯基等 → 真实交响进不了古典推荐。改 classify=Frozen Core 超本轮边界，**待 Owner 单独决策**。
2. **温州 READY_FOR_ADAPTER**：是否授权实现 + CITY_TZ/归一扩展 + 正式发布（新城市实现不在本次授权内）。
3. **重庆审批 DISCOVERY_ONLY**：是否授权按 `gd_whly_approval` 模式实施发现层接入。
4. **吴氏 Khatia 取消公告 → project-lead REGRESS/CLOSED 通道**：唯一与城市无关但必要的代码改进方向，待 Owner 评估。
5. **Notion 同步**：由 Owner/ChatGPT 后续执行（本报告不代为声称已更新）。

---

## 十、结论

本 M7 连续任务按 Owner 授权顺序完成：
- **阶段 1**：证伪重庆大剧院「不可用」历史结论，`cqdjy` 正式接入并发布（delivery `20261220-020758-110836`，+21 obs/+1 INCLUDED 零回归，测试 2207，Git 已交付）。
- **阶段 2-4**：重庆审批→DISCOVERY_ONLY、武汉审批→DEFER、吴氏→无需开发、宁波/贵阳→DEFER、温州→READY_FOR_ADAPTER（待授权）。
- 全程遵守来源真实性、推荐准确性、生产安全优先；未为追求任务完成而牺牲来源真实性或越权。
