# M7-G：NJSJY start_time 根因验证（只读）

- 日期：2026-12-13
- 性质：**只读调查 + 定向隔离真实核验与接口探针**。不实施任何代码/数据变更，不运行正式 M4，不生成新 delivery，不切换指针（`current_run` 保持 `20261213-090118-704470`），不提交/推送 Git，不更新 Notion，不清理。
- 承接结论：**GZDJY** 第三阶段已完结（分页修复+完整目录验证，`M7G_GZDJY_PAGINATION_FIX_AND_LIVE_VALIDATION_20261213.md`，不重做）；**CPO** 已判定"维持观察"（`M7G_CPO_REAL_EVENT_INCREMENTAL_VALUE_REVIEW_20261213.md`，不重查）。本报告只做 **NJSJY（江苏大剧院，南京）**。
- 全部数字均从**当日（2026-12-13）真实抓取/接口探针/当前正式交付文件/源码/既有报告**直接读出。

> 证据标注约定：【实】＝当日真实抓取/接口探针或当前正式文件直接读出；【码】＝从源码能力推断（未真实触发）；【推】＝合理推断无直接证据；【报告】＝引用既有交付/审计报告。

---

## 一、结论速览

**分类判定：维持观察。**

| 维度 | 结论 |
|---|---|
| 官方是否公布具体演出开始钟点？ | **是，但仅在购票层（maitix 白标）**；发现层与官网正文均无钟点【实】 |
| 时间存在于哪一层？ | **购票 API（`jscpa.maitix.com` → `/api/pro/event`、`pro/events`、`pro/project`，字段 `eventStartTime`/`showTime`/`startTime`）**，**非**发现层 `newOperasDetail`【实】 |
| 当前 Adapter 未取 start_time 的根因？ | **发现层契约无钟点（源端事实）** + **唯一含钟点的购票接口需签名/渠道会话（逆向，任务禁止）**，**非**列表/详情解析能力不足【实】 |
| 最小修复能否让真实场次进入 Event 链？ | **当前不能（无非逆向通道）**；唯一边界 = 若官方补暴露非逆向场次 JSON 或购票接口公开可调，则单字段解析即可【推】 |
| 独立增量价值？ | **覆盖层面高且真实**（南京第一方、全正式链 `南京` 0 覆盖、`江苏大剧院` 净新增场馆、10 条真实 CLASSICAL 候选）；**可推荐层面 0**（start_time 不可达→全 NEEDS_CHECK）【实】 |
| 结论 | **维持观察**：覆盖价值明确（南京市场当前完全空缺），但推荐前置被"购票接口需逆向"锁死，与 CPO 同构（源端数据缺口）。非"值得/暂缓接入"，也非"不值得接入" |

---

## 二、A 项：官方页面与数据结构核验【实】

### 2.1 当日真实抓取/探针

| 面 | URL/接口 | 结果 |
|---|---|---|
| 官网首页 | `https://www.jsartcentre.org` | 200 但正文 **`网站升级中······`**（站点维护，无 SSR 场次页）【实】 |
| API host | `https://api.jsartcentre.org` | 200 但正文同样 **`网站升级中······`**；`swagger/v2/api-docs/damaiapi/...` 均 404【实】 |
| 发现接口 | `POST https://crmprod.jsartcentre.org:86/damaiapi/guide/newOperasDetail` | `result:ok`，当日 total=44 项目，分页稳定【实】 |
| 购票白标 | `https://jscpa.maitix.com` | 200（Maizuo/麦座 React SPA）【实】 |

### 2.2 发现层契约（Adapter 现有读取面）

`newOperasDetail` 返回项目字段：`project_id / project_img_url / location / project_name / project_start_date / project_end_date / play_time`。【实】

- **`play_time` = 节目时长（分钟）**（如音乐会 90），**非墙钟开演时间**。
- **该响应中不存在任何墙钟开始/结束时间字段**——发现层契约**无钟点**。
- 官网（SPA/维护中）无 per-project SSR 详情页（历史 R1-B 已证：任意非 hash 路径 404）。

### 2.3 购票层（含钟点的地方）

对 `jscpa.maitix.com`（江苏大剧院官方购票白标）的 SPA 源码（`app.js` v6.4.205）静态核验【实】：
- API 基址：`window.baseUrl = '' + '/api'` → 同源 `/api/*`；生产 host 解析至 `https://client.maitix.com`（默认）/站点自身。
- 关键数据接口：**`/api/pro/project`、`/api/pro/events`、`/api/pro/event`、`/api/pro/prices`、`/api/pro/getShowCalendar`**。
- **事件时间字段**：SPA 明确从响应映射 **`eventStartTime`/`showTime`/`startTime`/`eventEndTime`**（`eventStartTime=r.eventStartTime`、`showTime` 31 处引用）→ **演出开演墙钟时间就存于购票层事件响应**。
- 接口入参：`{channelToken, langType:1, projectToken/eventToken, serviceToken:""}`——`serviceToken` 空串，形式上**非用户登录签名**。

### 2.4 关键分离（与 CPO 同构，但来源分两层）
- **发现层**（`newOperasDetail`，unauth，确切可达）：**只有项目级日期 + 时长分钟，无钟点**。
- **购票层**（maitix）：**有钟点**（`eventStartTime`/`showTime`），**但接口被渠道会话/反爬门禁**——见 §B 访问实测。

---

## 三、B 项：当前 Adapter 能力核验【实】

### 3.1 逐字段（当日真实 live 运行 `run_njsjy.py --real --today 2026-12-13`）

实况：**18 个未来 Event**（发现层 total 44 → 音乐厅 + 单日守卫后），全 `NEEDS_CHECK`，全 `start_time=None`，**recommendable=0**（CLASSICAL 10 / None 7 / MIXED 1）。

| 字段 | 现状 | 属性 |
|---|---|---|
| title | ✅ `project_name` | 完整 |
| event_date | ✅ 单日 `project_start_date`（跨日守卫） | 完整 |
| **start_time** | ❌ **None** | **源端发现层无钟点（见 §A2.3 + §B2）** |
| venue / venue_hall | ✅ `江苏大剧院` / `音乐厅`（split_venue） | 完整 |
| performers/artists | ⚠️ 仅 program 回填 title | 发现层无独立演员字段 |
| program | ⚠️ 回填 title | 发现层无独立曲目/节目单 |
| ticket_status | ⚠️ UNKNOWN（不伪造） | 诚实 |
| ticket_price | ✅ 分→元区间 | 完整（min-max） |

### 3.2 唯一缺失字段 = start_time；缺失根因判定

对当日缺失的 `start_time` 做三层核验【实】：
1. **发现层响应（`newOperasDetail`）**：字段集确无任何墙钟时间 → **源端事实缺失（发现层）**，非解析遗漏。
2. **官网/新闻/详情**：官网维护中，无 SSR 详情页。
3. **购票层（maitix）**：含钟点（`eventStartTime`），但接口**不可公开直接取**（见 §B3 探针）。

结论：**当前 Adapter 未取到 start_time 不是因为它对列表/详情页解析能力不足，而是（a）它读取的唯一 public 发现接口本身无钟点；（b）唯一有钟点的 maitix 购票接口需签名/渠道门禁（任务明确禁止逆向）。** 这是**源端/接口可达性事实缺口**，非采集实现缺陷。

### 3.3 购票接口门禁实测（证明"需逆向"而非"未尝试"）【实】

| 探针 | 结果 | 解读 |
|---|---|---|
| GET `jscpa.maitix.com/api/pro/projects`（带浏览器 UA/Origin/Referer/Host） | **200 空 body（size=0）** | 网关静默丢弃无渠道会话/反爬 token 的请求 |
| GET `jscpa.maitix.com/api/pro/project` | 200 空 body | 同上 |
| POST `jscpa.maitix.com/api/pro/event` | 200 空 body | 同上 |
| GET `client.maitix.com/api/pro/project` | **`非法请求！未取到域名信息`**（JSON 错误） | 需渠道/域名上下文 |
| POST `client.maitix.com/api/pro/project` | 302 | 非数据响应 |

→ 无论是站点同源还是通用 host，**无浏览器渠道会话/反爬上下文取不到数据**。这与 R1-B 记载的"麦座白标/签名 HostChannel API 需逆向"一致，且本次独立复现了门禁。该路径属任务**明确禁止逆向**的范畴。

---

## 四、C 项：真实候选场次核验【实】

### 4.1 18 个真实未来场次（当日发现层 live，音乐厅单日）

| 日期 | 标题 | scope | 为何不进 VERIFIED |
|---|---|---|---|
| 2026-12-18 | 华彩绽放 2027 新年音乐会 | CLASSICAL | 缺 start_time → NEEDS_CHECK |
| 2026-12-19 | 舞夜巴黎（苏萌·古典吉他与手风琴） | None | 同上 |
| 2026-12-20 | 周末音乐会·红旗漫卷 | None | 同上 |
| 2026-12-25 | 南京市越剧团 70 周年 | None | 同上 |
| 2026-12-27 | 新年音乐会·苏韵华章 | None | 同上 |
| 2026-12-30 | 新年音乐会·英伦瑰宝（BBC 威尔士） | None | 同上 |
| 2026-12-31 | 新年音乐会·璀璨迎新·莫扎特之夜 | CLASSICAL | 同上 |
| 2026-12-31 | 工商银行·2027 新年音乐会（BBC 威尔士） | None | 同上 |
| 2027-01-01 | 一路"声"花·流行合唱 | MIXED | 同上 |
| 2027-01-10 | 巴赫《英国组曲》 | CLASSICAL | 同上 |
| 2027-01-15 | 致敬贝多芬（一）谭利华·谭小棠 | CLASSICAL | 同上 |
| 2027-01-23 | 民族乐团音乐季·丝竹传音 | CLASSICAL | 同上 |
| 2027-02-19 | 致敬贝多芬（二）李心草 | CLASSICAL | 同上 |
| 2027-02-20 | 国乐闹元宵 | CLASSICAL | 同上 |
| 2027-02-26 | 不止肖邦·雅布隆斯基 | CLASSICAL | 同上 |
| 2027-03-07 | 弦键芳华·黄滨/史博阳 | CLASSICAL | 同上 |
| 2027-03-26 | 胡笳十八拍·龚琳娜 | None | 同上 |
| 2027-03-27 | 乐圣的棱镜·孔嘉宁 | CLASSICAL | 同上 |

### 4.2 逐场验证说明
- 全部 18 场为**当日真实官方发现层数据**（接口 live，非 fixture 快照）。
- 时间字段：`event_date` 完整（单日）；**`start_time` 全 None**——因发现层无钟点、购票层不可达。
- **满足 Event V1.1 确认条件的缺口 = 唯一 `start_time`**；`music_scope` 由 frozen 分类器权威（10 CLASSICAL），未因"官方第一方/场次真实"而强行 VERIFIED；ticket 恒 UNKNOWN。
- **未修改任何分类/质量规则**。

---

## 五、D 项：独立增量价值核验（与正式来源逐场比较）【实】

### 5.1 对比基准
当前正式交付 `20261213-090118-704470`：16 源 / 953 obs / 224 可推荐。城市分布：`深圳35 北京40 上海37 广州48 天津7 香港56 苏州1`。【实】

### 5.2 增量结论
- **`南京` 在当前正式链 = 0 行**（CSV 无任何南京 venue、无南京 recommendable）。【实】
- **njsjy 不在当前正式输入**（12-13 manifest 16 源无 njsjy）。【实】
- **`江苏大剧院` 场馆**在 16 正式源内 **0 覆盖**——正式源仅覆盖深/京/沪/穗/津/港/苏，**南京市场完全空缺**。【实】
- NJSJY 是**南京第一方旗舰源**，含 10 条真实未来 CLASSICAL 候选（新年音乐会序列、致敬贝多芬、巴赫、雅布隆斯基、孔嘉宁等），为现有任何来源未覆盖。【实】

### 5.3 增量价值分离
- **覆盖增量（高、真实）**：南京第一方 + 净新增场馆 + 10 条 CLASSICAL 候选，全链唯一。
- **可推荐增量（当前 0）**：因 start_time 不可达（signed 购票接口）→ 全 NEEDS_CHECK → 0 可推荐。
- 存量 R1-B（12-09）15 场 → 现在 18 场（发现层 catalogue 增长），进一步佐证该源**持续官方价值**（连续发布新项目）。

### 5.4 与既有源结论并置（承接）
- **GZDJY（广州）**：目录完整枚举修复已验证，6 条 CLASSICAL+VERIFIED（ticket UNKNOWN），待正式接入。
- **CPO（北京）**：维持观察，13 未来全缺 start_time（源端未公布钟点）。
- **NJSJY（南京，本次）**：与 CPO 同构——覆盖价值真实、市场空缺，但 start_time 缺（此处更深一层：钟点存在于购票层但需逆向）。三者**均未纳入正式 M4**，均不做无增量代码扩张。

---

## 六、判断与建议

### 6.1 五问回答
1. **官方是否公布具体演出开始钟点？**【实】是——但**只在购票层 maitix**（`eventStartTime`/`showTime`），不在发现层/官网正文。
2. **时间在哪一层？**【实】购票 API（`jscpa.maitix.com` → `/api/pro/event`、`pro/events`、`pro/project`），非列表页/详情页（官网维护中无 SSR）。
3. **当前 Adapter 未取 start_time 的根因？**【实】发现层契约无钟点（源端事实）＋ 唯一含钟点的购票接口需签名/渠道会话（逆向，任务禁止）＝ **源端/接口可达性缺口，非解析能力不足**。
4. **最小修复能否让真实场次进 Event 链？**【推】当前**不能**（无非逆向通道）。唯一边界：若官方补暴露非逆向场次 JSON，或购票接口转为公开可调，则 Adapter 内"加一字段解析 + 补 start_time"即可达 VERIFIED+CLASSICAL（既有 City_TZ/桥路已备）。
5. **是否值得正式接入准备？**【实】覆盖独立增量价值**强且真实**（南京市场全空缺、净新增场馆、10 CLASSICAL 候选、持续发布）；但**推荐前置被源端锁死**，故不得"正式接入"。

### 6.2 分类判定：**维持观察**

| 可选判定 | 选中？ | 理由 |
|---|---|---|
| 值得接入 | ✗ | 无 start_time → VERIFIED 前置不满足 → 0 可推荐；"正式接入"无推荐产出，不符"代码带来真实增量"门槛 |
| 暂缓接入 | ✗ | 前置（钟点）不在本工程可控范围（需源端补暴露或产品批准逆向），暂缓无法推进 |
| **维持观察** | ✅ | 覆盖价值明确真实（南京空缺+净新增场馆+10 CLASSICAL）；缺字段已被证为**源端/接口可达性缺口**而非工程缺陷；触发条件清晰 |
| 不值得接入 | ✗ | 与事实相悖（真实官方场次、南京市场空缺、持续发布，价值明确） |

### 6.3 建议（供 Owner 决策，本报告不实施）
- **不做代码改动**：不扩展 Adapter、不改 runner、不进入正式 M4、不切换指针、不提交。
- **维持观察触发条件**：当出现任一**非逆向可读**的江苏大剧院场次钟点来源时——(a) 官方将场次 JSON 暴露到发现层/公开 json；或 (b) 产品立项批准逆向 maitix/HostChannel（超出本任务边界，需另立项）——则 Adapter 单字段解析即可把 10 条 CLASSICAL 真实候选补为 VERIFIED+recommendable，且 `南京` 入链通道已就绪（R1 owner 配置现成）。
- **记录价值**：`南京` + `江苏大剧院` 为当前全链唯一缺口市场/场馆，值得在覆盖评估中保留；即便不接入，该缺口也是唯一的第一方候选。

---

## 七、约束遵循确认

- 全程**只读**（唯一写盘为隔离 scratch：`._m7_njsjy_verify/live_20261213/`、`._m7_njsjy_verify/real_20261213/` 及 `/tmp` 探针文件，均 untracked，不入链、不清理冲突）。
- **未修改**任何 Frozen Core / Event V1.1 / 分类 / 推荐 / `CITY_TZ`/`_CITY_CANONICAL` / M4；**未改** NJSJY Adapter 或任一来源。
- **未**运行正式 M4、**未**生成新 delivery、**未**切换 `current_run`（指针仍 `20261213-090118-704470`，M4_S3_RUNS 仍 10 个 delivery）。
- **未**提交/推送 Git（工作树唯一 tracked 改动 = GZDJY Phase-3 已授权修复）。
- **未**更新 Notion；**未**自动跨源合并（南京全空缺，无需合并）。
- **未伪造字段**：start_time/ticket 如实标注；未因"官方第一方/场次真实"而强行 VERIFIED；未将"项目发现记录"当作正式 Event 或推荐。
- **未逆向** maitix/HostChannel：仅对公开页面结构做静态阅读与对公开接口的**访问可达性探针**（证明其门禁），未解密签名、未绕过鉴权取数据。

---

## 八、独立证据文件（隔离 scratch，不入链）

| 文件 | 内容 |
|---|---|
| `._m7_njsjy_verify/live_20261213/discovery_p1.json` | 当日 `newOperasDetail` 真实响应（total=44，字段集证明无钟点） |
| `._m7_njsjy_verify/real_20261213/njsjy-*.ndjson` | `run_njsjy.py --real --today 2026-12-13` 隔离审计（18 Event，全 NEEDS_CHECK） |
| `._m7_njsjy_verify/real_20261213/njsjy.sqlite` | 对应 SQLite 投影 |
| `/tmp/maitix_home.html`、`/tmp/maitix_app.js` | 购票白标页面 + SPA 主 bundle（`eventStartTime`/`showTime`/`/api/pro/*` 证据） |
| `/tmp/maitix_config.js` | `baseUrl='/api'` 配置证据 |
| 接口探针（本节 §3.3 全部在命令行实测，输出未落库） | maitix 门禁证据 |

---

## 九、未解决问题及后续触发条件

### 9.1 未解决/未决项
1. **maitix 购票接口的 exact 调用契约**（入参 chanelToken 值、签名/反爬机制）——因属逆向边界，未进一步取数；R1-B 已记载须签名 HostChannel API。
2. **`newOperasDetail.project_id` 与 maitix `projectToken` 的映射关系**——若未来走购票层取钟点，需建立两套 ID 的匹配（标题/日期近似映射），属额外工程，仅在批准逆向后才有意义。
3. 官网维护中（`网站升级中`）恢复后是否暴露 SSR 详情页——届时需复查是否新增非逆向钟点。

### 9.2 后续触发条件（满足其一即可重新评估接入）
- **T1**：官方把江苏大剧院场次 JSON（含钟点）暴露到**非逆向**接口（发现层或公开 json）。
- **T2**：产品立项批准**逆向** maitix/HostChannel 取钟点（另立项，超本任务）。
- **T3**：官网维护结束并新增含钟点的 SSR/页面。

---

## 十、停止点

真实来源核实与接口可达性验证已完成，证据充分。**本报告为只读产出，不涉及任何正式接入或交付**。已完成并停止，等待 Owner Review。
