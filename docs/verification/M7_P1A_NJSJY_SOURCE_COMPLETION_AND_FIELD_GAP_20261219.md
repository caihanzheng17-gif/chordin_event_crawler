# M7-P1-A：江苏大剧院（NJSJY）官方来源完善与逐场字段补全 — 场次开演时间缺口技术阻塞分析（2026-12-19）

- 日期：2026-12-19
- 性质：**针对性调查（只读）+ 真实接口探针 + 隔离真实运行验证**。不实施任何依赖签名绕过/逆向的取数，不改 Frozen Core / Event 语义 / M4，不运行正式 M4，不切换指针，不改正式数据，不加代码。
- 承接：R1-B（12-09，njsjy 实施，0 推荐）→ M7-G（12-13，start_time 根因=购票接口需逆向）→ M7_NJSJY_SOURCE_REVISIT（12-18，官网已改版但新 `jsartapi` 仍签名门禁）。本任务（M7-P1-A）按 Owner 要求**重新定向为「围绕现有 NJSJY Discovery 完善来源 + 逐场字段补全」**，重点调查**官网公开详情页 / 官方微信公众号 / 官方票务入口**等既有 Discovery 之外的补充渠道。
- 证据标注：【实】＝当日（2026-12-19）真实抓取/接口探针/隔离运行直接读出；【码】＝源码能力；【推】＝合理推断。

---

## 〇、结论速览（先看这里）

**判定：维持观察（结论不变，触发条件不变）。本轮核心产出 = 一条清晰、已验证的「官方逐场开演时间技术阻塞」分析，而非代码。**

| 维度 | 结论 |
|---|---|
| 本任务四项核心目标结论 | **Task A**（现状盘点）完成；**Task B**（官方补充渠道调查）完成；**Task C**（最小实现）→ **无可靠非逆向路径，停止代码开发**，仅提交技术阻塞分析；**Task D**（测试与隔离验证）→ 既有 njsjy 无回归、隔离实跑 16 场全部 NEEDS_CHECK / 0 推荐、进入 P1–P6 的通道已就绪但前置被锁死。 |
| 江苏大剧院官方是否公布逐场开演钟点？ | **是**，但**仅**在签名门禁接口内：票务 `jsartapi`（`221.226.75.111:8081` 的 `product/session|detail|daysession|activedates`）与 CMS `djy-api.jsartcentre.org:443`（`cpa_art_activity/list`、`sys_portal_post/list`）【实】 |
| 是否存在**非逆向**官方通道可取得逐场钟点？ | **否**。全部承载钟点的官方接口均需 `Signature` 头（`jsartapi` 返回 `status:1`；`djy-api` 返回「缺少头信息：signature」）；官网为纯 SPA、无 SSR 逐场详情页；官方公众号无免凭据、可稳定重复获取的公开编程通道【实】 |
| 现有 Discovery（`guide/newOperasDetail`）能否补钟点？ | **否**。发现层非签名可达但**仅项目级**（日期/场馆/票价区间/时长分钟），无墙钟、无逐场 session、无节目单【实】 |
| 最小修复能否让真实场次进推荐链？ | **当前不能**（唯一承载钟点的层带签名门禁，任务明确禁止逆向；任何填充 start_time 的最小改法都依赖绕越门禁）【推】 |
| 独立增量价值（诚实分离） | **覆盖层面高且真实**：南京全链 0 覆盖、`江苏大剧院` 净新增场馆、9 条真实 CLASSICAL 候选（2026-12-19 实跑）、官方持续发布（37→44→45→… 项目）。**可推荐层面 0**：start_time 不可达 → 全 NEEDS_CHECK → 0 推荐 → 对既有各城 INCLUDED/OUTSIDE_WINDOW **零变化、零回归**【实】 |
| 本轮代码改动 | **无**。未新增/修改任何源码、脚本、测试。仅新增本分析报告 + 更新 docs 索引【实】 |

---

## 一、Task A：现有 NJSJY Discovery 现状盘点

### 1.1 当前发现入口

| 入口 | 路径 | 是否非签名可达 | 承载字段 |
|---|---|---|---|
| 发现列表 | `POST https://crmprod.jsartcentre.org:86/damaiapi/guide/newOperasDetail`（form：`pageNum&pageSize`）→ PageHelper JSON | ✅ 是【实】 | `project_id / project_name / location(厅) / project_start_date / project_end_date / min_price_fen / max_price_fen / play_time(时长分钟) / project_img_url` |
| 当天演出 | `guide/getTodays?currentDate=` | ✅ 是【实】 | 仅 `project_id/name/start_date`，无钟点 |
| 可售票日期 | `guide/getRequireDates` | ✅ 是【实】 | 仅日期列表（2026-12-19 ~ 2027-05-01），无钟点 |
| 场馆列表 | `guide/getPlaces` | ✅ 是【实】 | 仅场馆名（音乐厅/歌剧厅/戏剧厅/…），无钟点 |
| 分类表 | `guide/getAllClasses` | ✅ 是【实】 | 仅分类名（音乐会=62069 等），detail 端 type 参数不生效 |

**已有字段覆盖（Adapter `sources/njsjy.py` 现行稳定取得）：**
- `title`（project_name）、`event_date`（单日 start_date，跨日守卫避免伪造多日）、`venue/venue_hall`（`江苏大剧院`/`音乐厅`，frozen `split_venue`）、`ticket_price`（分→元区间）、`city=南京`（R1 已批 CITY_TZ/_CITY_CANONICAL）。
- `source_url` = 官网首页（SPA 无逐项目 URL，诚实不伪造）。

**缺失字段（本轮逐一复核）：**
- `start_time`：**缺失根因 = 唯一承载层被签名门禁锁死**（见 §二）。
- `program`/`performers`（节目单/阵容）：发现层无独立字段，当前仅回填 title；详情/内容层（`djy-api` CMS）同样签名门禁【实】。
- `ticket_status`：恒 UNKNOWN（逐场票态在签名购票层，任务不逆向，诚实）。

### 1.2 缺失发生在哪一层

| 层 | 是否缺失 | 判定 |
|---|---|---|
| 发现阶段 | ✅ 缺失 start_time/program | 源端事实（`newOperasDetail` 契约无墙钟/无节目单），非解析遗漏【实】 |
| 详情解析阶段 | — | 官网详情页 `new_ticket_del.html` 为 Vue 空壳，数据来自签名 `product/detail`，访问亦不可得【实】 |
| 数据映射/标准化 | ✅ 无缺失 | frozen `build_event`/`split_venue`/`classify` 均正常【实】 |
| 补充渠道（本轮新查） | ✅ 全部签名门禁 | 见 §二 |

### 1.3 可复用逻辑

- 现有 Adapter 已正确复用 frozen 构建块（`build_event`/`validate`/`split_venue`/`classify`/`audit_log`/`sqlite_store`），无冻结核心改动；`run_njsjy.py` 为 offline/real 两态，隔离即可复跑。**若未来出现非逆向钟点源，Adapter 内加一字段解析即可接驳**（连通条件见 §五 T1）。

---

## 二、Task B：官方补充渠道调查（本任务核心）

围绕江苏大剧院本体，逐一调查以下官方入口（全部为当日真实探针【实】）：

### 2.1 官方公开演出详情页（官网）

| 面 | 结果 | 解读 |
|---|---|---|
| 官网首页 `https://www.jsartcentre.org` | 200 真实 HTML【实】 | 已改版恢复，非“升级中” |
| 票务列表页 `new_ticket.html` | 200【实】 | 列表由发现层 `guide/newOperasDetail` 驱动；场次由 `HaoConnect` 签名 `product/*` 驱动 |
| 票务详情页 `new_ticket_del.html` | 200【实】 | 纯 Vue 空壳，`{{item.session_start_time}}` 由 `js/new_ticket_del.js` 经**签名** `product/detail` 填充（`session_start_time/1000 → "Y-m-d H:i"`）【实】 |
| 内容页 `new_list.html` / `art_popular.html` / `club_activeList.html` | 200【实】 | 分别由 **CMS** `sys_portal_post/list`、`cpa_art_activity/list` 驱动 —— 这两个均在 `djy-api.jsartcentre.org:443`，**需 `signature` 头**【实】 |

**关键结论**：官网并无服务端渲染的逐场详情页；所有含钟点/节目单的内容与票务数据都走签名接口（票务 `jsartapi` 或 CMS `djy-api`），无 SSR 缺口可补。

### 2.2 官方票务入口（jsartapi，承载钟点的地方）

对 `http://221.226.75.111:8081/jsartapi`（config.js `ticketApi` 正式环境）逐接口无签名探针【实】：

| 接口 | 携带字段 | 无签名结果 |
|---|---|---|
| `product/activedates`（src_id=2） | 可售票日期 | `{"status":1,...,"msg":"出错了，请稍后重试"}` |
| `product/daysession`（date=…, src_id=2） | **`session_start_time` (`H:i`)**、【实】前端 `js/new_ticket_del.js` 第 84 行映射 | `status:1` 拒绝 |
| `product/detail`（product_id=…, src_id=2） | **`sessions[].session_start_time`**（`Y-m-d H:i`） | `status:1` 拒绝 |
| `product/session` | 同上 | `status:1` 拒绝 |

- `HaoConnect.js` 对每个请求注入 `Signature` 头（`getSignature`），前端 `config.js` 明码 `secret='5vqAlGNJUGOGA4gTwO'`。
- **独立实测（只读可达性探针，非逆向）**：不带签名直接请求上述全部 `product/*` 均被 `status:1` 拒绝【实】。
- 按任务硬约束 **禁止逆向**：不计算/复现/绕过签名取数（沿用 12-18 报告边界，非解密，非绕过鉴权）。
- 结论：**官方逐场开演钟点的唯一承载层 `jsartapi` 为签名门禁，非逆向不可达**【实】。

### 2.3 官方 CMS（内容/节目单承载）

- `djy-api.jsartcentre.org:443`（config.js `djyApi` 正式环境）为 Hao API，用于 `cpa_art_activity/list`（艺术普及活动）、`sys_portal_post/list`（新闻/文章）等。
- **无签名探针**【实】：根路径与两类 list 均返回 `errorContent":"缺少头信息：signature"`，`errorCode:3`。
- 结论：**官方 CMS 内容（含潜在的节目单/阵容文案）亦全部签名门禁，非逆向不可达**【实】。
- 注：`art_popular` 的 `activityTime`（艺术普及活动的开演时间）虽携带 `H:i`，但它是「艺术普及/免费活动」，**不是音乐厅演出场次**；且该接口同样需签名，不构成补充演出钟点的通道。

### 2.4 官方微信公众号

- 官网首页仅提及公众号用于「电子钱包余额查询」（footer 文案），无公开内容订阅/跳转 URL【实】。
- 公众号图文正文为**散文/海报图片**，非结构化逐场记录；逐场钟点需人读或 OCR（本环境 `ocr` 依赖组**未安装**：`rapidocr`/`onnxruntime` 均 import 失败【实】；且 SnPAC OCR 试点已证高置信也会错核心字段，不能作 VERIFIED 自动判定）。
- 编程访问公众号内容一般需**官方公众号 API 凭据（appid/secret）或对 `mp.weixin.qq.com` 的门禁式爬取**（`/profile`、`/mp/relatedreadtemplate` 无登录上下文均 404【实】），既不提供免凭据稳定重复的公开通道，也与「标题相似度跨来源合并」禁令冲突（公众号图文 → 逐场关联需标题/日期近似匹配）。
- 结论：**官方公众号可作为人工选择性参考，但不是可自动化、可重复、免凭据、非逆向的逐场字段数据源**。任务不要求开发通用公众号爬虫，此处如实记录限制，不作为实现路径。

### 2.5 补充渠道调查汇总

| 渠道 | 是否有效 | 能否取逐场钟点 | 能否取节目单/阵容 | 能否可靠关联 Discovery 项目 |
|---|---|---|---|---|
| 官网发现层（newOperasDetail） | ✅ | ✗（无钟点） | ✗（无节目单字段） | ✅（project_id 直接） |
| 官网 SPA 详情页 | ✗（空壳） | ✗（数据签名） | ✗ | — |
| 票务 `jsartapi` product/* | ✗（签名门禁） | ⚠️ 有但**不可取**（非逆向边界内不可达） | ⚠️ 有但不可取 | project_id 可映射（但取不到数据） |
| CMS `djy-api`（活动/文章） | ✗（签名门禁） | ✗ 不可达 | ✗ 不可达 | — |
| 微信公众号 | ⚠️ 仅人工选择性 | ✗（散文/图，需 OCR/人读，非结构化） | ✗ | ✗（需标题/日期近似，触碰禁止项） |

**Technology Blockage 明确化**：江苏大剧院将全部逐场开演钟点、节目单/阵容置于**签名门禁**的票务/内容接口内；官网 SPA 无 SSR 缺口；公众号非结构化且免凭据不可编程稳定访问。**没有任何「非逆向」官方通道能补全 start_time / program**。

---

## 三、Task C：最小实现 — 无可靠路径，停止代码开发（技术阻塞）

### 3.1 判定

按任务明示「**如果没有可靠实现路径，停止代码开发，提交清晰的技术阻塞分析，不要为了完成任务而制造不可靠解析逻辑**」：

- 逐场 `start_time` 的**唯一承载层**（`jsartapi` 与 CMS `djy-api`）全部签名门禁；获得数据须「绕越/复现签名」→ 明确违反「禁止逆向」硬约束。
- 无法在「不逆向、不伪造、不置 UNKNOWN、不标题相似合并」约束下补全任何缺失字段。
- 现有 Adapter **已正确捕获全部非逆向可得的字段**（title/event_date/venue/hall/price/city），无空转解析可加。
- **因此：不写任何源码/脚本/测试改动。**

### 3.2 不引入的不可靠做法（逐条排除）

| 方案 | 排除原因 |
|---|---|
| 从订单/票价/历史惯例推断开演钟点 | 任务明确禁止“从常见场馆、历史惯例或海报标题推断开演时间” |
| 用公众号图文/OCR 填钟点 | 非结构化 + 环境无 OCR 引擎 + 高置信也错（SnPAC 试点），非可靠事实求证 |
| 标题相似度跨来源合并权威 Event | 任务明确禁止 |
| 复现/绕过 `jsartapi` 签名取数 | 任务明确禁止逆向 |
| 政府批文/项目审批线索转 Event | 任务明确禁止；且发现层已正确仅按音乐厅单日构建具体场次 |

### 3.3 保持未知字段为 UNKNOWN

- `start_time=None`、`ticket_status=UNKNOWN`、`program=title 回填`——均如实，未把未核实字段写成确定事实。

---

## 四、Task D：测试与隔离验证

### 4.1 既有 NJSJY Discovery 回归

- `tests/test_njsjy_adapter.py`：**10 passed**（发现层映射/分页/音乐厅预筛/单日守卫/ticket 诚实/NEEDS_CHECK 不推荐/city 门/event_id 稳定）【实】。
- 全量 `pytest -q`：**2170 passed, 3 skipped**（3 skip 均为本环境 symlink 权限导致的既有跳过，非本次引入）——**零回归**【实】。

### 4.2 隔离真实运行（`run_njsjy.py --real --today 2026-12-19`，隔离 scratch，不入链）

- 发现层 total 45 → 音乐厅单日 → **16 个未来 Event**【实】。
- 分布（`event_json` 实测）：`music_scope` = **CLASSICAL 9 / None 6 / MIXED 1**；`data_status` 16 全 **NEEDS_CHECK**；`start_time` 16 全 **None**；`ticket_status` 全 UNKNOWN；`venue=江苏大剧院`、`venue_hall=音乐厅`、`city=南京`。
- **recommendable = 0**（`is_recommendable = VERIFIED AND CLASSICAL`，全 NEEDS_CHECK 不满足）。
- CLASSICAL 候选（9）：莫扎特之夜 12-31（跨年）、巴赫《英国组曲》01-10、致敬贝多芬（一）01-15、丝竹传音 01-23、致敬贝多芬（二）02-19、国乐闹元宵 02-20、不止肖邦·雅布隆斯基 02-26、弦键芳华 03-07、乐圣的棱镜·孔嘉宁 03-27。
- `start_time` 为唯一缺失确认字段；`music_scope` 由 frozen 分类器权威；ticket 恒 UNKNOWN（诚实）。

### 4.3 进入 P1–P6 的通道核验

- 注册表 `sources/registry.py` 已登记 njsjy 能力（`cities=(南京,)`、`discovery_kinds=(PROJECT,)`）【码】。
- **P6-A 编排（`pipeline/discovery_integration.py`）**：njsjy 单日项目带 `time_range` → `classify_discovery` 判 **PROJECT_LEAD**（若带已确认 stop 则 CONCRETE_EVENT）；本层对 CONCRETE_EVENT 仅记「已交给现有 Event Pipeline」的握手，不写 Event【码】。
- **现有 Adapter 路径（`run_njsjy.py`）**：直接由单日音乐厅项目构建具体 Event，进入现有 Event Pipeline（NEEDS_CHECK）。
- 结论：**两个通道均已就绪**；缺口是**前置**（start_time），而非通道缺失。一旦非逆向钟点源出现（T1），Adapter 单字段解析即可让 9 条 CLASSICAL 真实验证并进入推荐【推】。

### 4.4 增量/窗口/其他城市回归

- 本轮**无代码改动** → 无新解析逻辑 → 无新增具体场次、无新增可靠钟点、无新增可靠场馆、无新增节目单/阵容。
- 真实增量分离：
  - **覆盖增量（真实）**：南京第一方全链唯一缺口市场 + `江苏大剧院` 净新增场馆 + 9 条真实未来 CLASSICAL 候选（隔离实跑）。
  - **可推荐增量（当前 0）**：全 NEEDS_CHECK → 0 推荐 → **INCLUDED / OUTSIDE_WINDOW 相对既有多城 = 0 变化**（njsjy 不进任何正式 M4 input，见 §五）【实+推】。
- 对**其他城市零回归**：njsjy 不在任何当前正式 delivery 输入（`M4_S3_RUNS` 无 njsjy manifest），全量测试 2170 通过佐证【实】。

---

## 五、触发条件（承接 12-18，更新本轮核实）

| 触发条件 | 状态（2026-12-19） |
|---|---|
| **T1**：官方把江苏大剧院场次 JSON（含钟点）暴露到**非逆向**接口（发现层或公开 json） | **未满足**——本轮新增核实：不仅票务 `jsartapi` 签名门禁，连 CMS `djy-api`（文章/活动/节目单内容）也签名门禁；官网仍无 SSR 逐场页；公众号无免凭据公开编程通道。官方全部钟点/节目单承载层均为非逆向边界内不可达【实】 |
| **T2**：产品立项批准逆向取钟点（另立项，超本任务） | 未启动 |
| **T3**：官网维护结束并新增含钟点时 SSR/页面 | 官网已恢复，但新增详情页仍走签名接口，未新增非逆向钟点 → 仍未满足【实】 |

---

## 六、后续建议（供 Owner 决策）

1. **江苏大剧院现有来源是否达到可持续发现标准？**
   - **覆盖层面：是**。非逆向发现层稳定（`newOperasDetail` 分页稳定、官方持续发布、真实单日音乐厅场次、venue/date/price 全真），可持续发现真实具体古典演出场次（本轮 16 场/9 CLASSICAL 候选）。
   - **推荐层面：否**。因 `start_time` 被签名门禁锁死 → 恒定 0 推荐。故**不得**作为可推荐正式来源交付；维持「发现层/候选证据」定位。
2. **是否仍需要官方公众号等补充渠道？**
   - **不建议作为数据源**：公众号非结构化、需凭据/门禁爬取、不可自动化稳定重复；且与「标题相似度合并」与「高置信 OCR 不可靠」约束冲突。可作**人工选择性参考**，不作工程输入。
3. **当前最主要剩余字段缺口？**
   - 唯一硬缺口 = **逐场开演钟点 `start_time`**（决定 VERIFIED→推荐）；次缺 = **节目单/阵容**（决定更细的曲目级证据，但非推荐硬门槛）。二者均在签名门禁内。
4. **是否可以进入下一步武汉琴台大剧院来源建设？**
   - **建议：可以，但应另起 M7-P1 武汉子任务**。南京本轮已确认是**源端/接口门禁缺口**而非工程可修，继续在南京上投入无代码可写；武汉（琴台）作为同批 M7-P1 目标，值得独立预检与开发（其阻塞点为鉴权 code1038，另见 R1-C，属不同来源不同机制，应单独调查）。本轮**不**为其扩大任务范围。
5. **南京保留价值**：即便不接入，`南京` + `江苏大剧院` 仍为全链唯一缺口市场/场馆与第一方候选，值得在覆盖评估中保留；触发条件 T1 任一满足即可低成本补钟点接入推荐。

---

## 七、约束遵循确认

- 全程**只读**（唯一写盘为隔离 scratch：`$CLAUDE_JOB_DIR/tmp/njsjy_b/`，untracked，不入链）。
- **未修改** Frozen Core / Event V1.1 / 分类 / 推荐 / `CITY_TZ` / `_CITY_CANONICAL` / M4；**未改** NJSJY Adapter 或任一来源；**未新增/修改任何源码、脚本、测试**。
- **未**运行正式 M4、**未**生成新 delivery、**未**切换 `current_run`。
- **未逆向** `jsartapi`/`djy-api`/`maitix`：仅对公开前端代码做静态阅读与对公开接口的**访问可达性探针**（证明其签名门禁），未解密/未复现签名绕过、未绕过鉴权取数。
- **未伪造字段**：start_time/ticket/program 如实标注；未因「官方提供钟点（虽门禁）」或「场次真实」而强行 VERIFIED；未将「项目发现记录」当作正式 Event 或推荐。
- **未触碰**其他 Agent 未提交工作；仅新增本报告 + 更新 docs 索引。

---

## 八、独立证据文件（隔离 scratch，不入链）

| 文件 | 内容 |
|---|---|
| `$CLAUDE_JOB_DIR/tmp/njsjy_b/home.html` | 官网首页（200 真实 HTML） |
| `$CLAUDE_JOB_DIR/tmp/njsjy_b/nt.html` / `ntd.html` | 票务列表/详情页模板（`session_start_time` 渲染、签名接口调用） |
| `$CLAUDE_JOB_DIR/tmp/njsjy_b/new_ticket.js` / `new_ticket_del.js` | 前端脚本（`product/*` 签名调用、`session_start_time/1000→"Y-m-d H:i"` 映射） |
| `$CLAUDE_JOB_DIR/tmp/njsjy_b/config.js` | `ticketApi='http://221.226.75.111:8081/jsartapi'`、`djyApi='djy-api.jsartcentre.org:443'`、`secret` |
| `$CLAUDE_JOB_DIR/tmp/njsjy_b/HaoConnect.js` | HaoConnect 库（`getSignature`/`getHeaders`、`setTicketApi`、默认 djyApi） |
| `$CLAUDE_JOB_DIR/tmp/njsjy_b/art_popular.js` / `new_list.js` | CMS 内容页驱动（`cpa_art_activity/list`、`sys_portal_post/list`） |
| `$CLAUDE_JOB_DIR/tmp/njsjy_b/real_20261219/audit/*.ndjson` | 隔离真实运行 16 Event 审计（全 NEEDS_CHECK / 9 CLASSICAL / 0 推荐） |
| 接口探针（本节 §二 命令行实测，输出未落库） | `jsartapi product/*` 无签名 `status:1` 拒绝；`djy-api cpa_art_activity|sys_portal_post` 无签名「缺少头信息：signature」；公众号 `/profile`、`/mp/relatedreadtemplate` 404 |

---

## 九、停止点

真实来源复核、官方补充渠道（官网详情/票务 jsartapi/CMS djy-api/公众号）逐项可达性核验、隔离真实运行与全量测试完成，证据充分。**结论为技术阻塞（无可靠非逆向补全路径），故无代码改动**。若 Owner 批准**逆向 T2** 或官方**暴露非逆向钟点 T1/T3**，后续可在既有 Adapter 上单字段接驳。已完成并停止，等待 Owner 审核。
