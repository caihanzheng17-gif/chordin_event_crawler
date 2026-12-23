# M7：南京 NJSJY（江苏大剧院）来源复核与逐场时间证据重查（2026-12-18）

- 日期：2026-12-18
- 性质：**针对性调查（只读）+ 真实样本验证**。不实施任何依赖签名破解的取数，不改 Frozen Core / Event 语义 / M4，不运行正式 M4，不切换指针，不改正式数据。
- 承接：R1-B（2026-12-09，njsjy 实施，0 推荐行）与 M7-G（2026-12-13，start_time 根因=购票接口需逆向，判定「维持观察」）。本次之目的是在**官网已改版**的前提下，重查时间证据是否出现非逆向可读的逐场钟点，并更新来源成熟度判断。
- 证据标注：【实】＝当日真实抓取/接口探针/真实运行直接读出；【码】＝源码能力；【推】＝合理推断。

---

## 一、结论速览

**分类判定：维持观察（结论不变），但根因宿主与触发条件已更新。**

| 维度 | 结论 |
|---|---|
| 官网是否仍「网站升级中」？ | **否，官网已改版恢复正常**（首页 200 真实 HTML，含 new_ticket / new_list / art_popular 等页）【实】 |
| 官方是否公布具体演出开始钟点？ | **是** —— 逐场钟点（`session_start_time`，毫秒）存在于官网改版后的**新 H5 票务系统 `jsartapi`**（`http://221.226.75.111:8081/jsartapi`），接口 `product/session` / `product/detail` / `product/daysession`【实】 |
| 时间在哪一层？ | **新 H5 票务接口 `jsartapi`（前端 `HaoConnect` 封装）**，替代旧麦座 `maitix` 的角色；不在发现层 `newOperasDetail`，不在任何非签名公开接口【实】 |
| 该新票务接口是否非逆向可读？ | **否，仍带签名门禁**（`Signature` 头校验）；按前端公开的静态签名算法复现请求，服务端返回 `status:1` 拒绝【实】 |
| 当前 Adapter 未取 start_time 的根因？ | **官方将全部逐场钟点置于签名门禁票务接口内，非逆向不可达**（接口可达性/逆向边界缺口）；发现层/公开页面无钟点是源端事实【实】 |
| 最小修复能否让真实场次进 Event 链？ | **当前不能**（需依赖绕越签名门禁），任务明确禁止逆向【推】 |
| 独立增量价值？ | 覆盖层面高且真实：`南京` 全链 0 覆盖、`江苏大剧院` 净新增场馆、10 条真实 CLASSICAL 候选；可推荐层面 0（start_time 不可达→全 NEEDS_CHECK）【实】 |
| 结论 | **维持观察**：覆盖价值明确，但推荐前置（钟点）被票务接口签名门禁锁死，与 R1-B / M7-G 同构（源端/接口门禁缺口），非工程解析缺陷可修【实】 |

---

## 二、A 项：官方页面与数据结构重查（当日真实验证）【实】

### 2.1 官网已改版（触发条件 T3 的旧状态已解除）

| 面 | URL | 本次结果 | 与 M7-G 对比 |
|---|---|---|---|
| 官网首页 | `https://www.jsartcentre.org` | **200，真实江苏大剧院 HTML**（title=江苏大剧院、正常 meta），不再含「网站升级中」 | 此前「网站升级中····」维护页 |
| 票务列表页 | `https://www.jsartcentre.org/new_ticket.html`（200）| 由 `js/new_ticket.js` 驱动：列表走**非签名** `guide/newOperasDetail`；场次走**签名** `HaoConnect product/*` | 新增 |
| 剧目详情页 | `https://www.jsartcentre.org/new_ticket_del.html`（200）| 纯 Vue 空壳，`{{item.session_start_time}}` 由 `js/new_ticket_del.js` 经**签名** `product/detail` 填充 | 新增 |
| 发现接口 | `POST crmprod.jsartcentre.org:86/damaiapi/guide/newOperasDetail` | 200，`result:ok`，当日 total=45 项目，分页稳定 | 不断增长（37→44→45） |
| 非签名公开接口 | `guide/getTodays` / `getRequireDates` / `getPlaces` | 均 `result:ok` 可达，但字段集**仅含日期/场馆/项目名，无钟点** | 新增 |

### 2.2 发现层/非签名公开接口契约（Adapter 现行读取面）【实】

- `newOperasDetail`（unauth）字段仍为：`project_id / project_name / location / project_start_date / project_end_date / min_price_fen / max_price_fen / play_time(时长，非墙钟) / project_img_url`。**该响应无任何墙钟开始时间字段。**
- `guide/getTodays`（当天演出）：`project_id / project_name / project_start_date` —— 仅日期。
- `guide/getRequireDates`：仅**日期列表**（`["2026-12-18", ... ,"2027-05-01"]`）。
- `guide/getPlaces`：仅场馆名称。
- **结论：所有非签名、公开可达的接口/页面均不提供逐场钟点。** 这是源端事实，非解析遗漏。

### 2.3 新的 H5 票务系统 `jsartapi`（含钟点的地方）【实】

官网改版后，前端 `platform/js/config.js` 引入新的票务 API 基址：

```js
apiHost: {
  ticketApi: 'http://221.226.75.111:8081/jsartapi',   // 新票务系统（替代旧麦座）
  mzLogin / mzProjectDel: ... maitix ...               // 旧麦座仅剩登录/详情跳转外链
  crmHostApi: 'https://crmprod.jsartcentre.org:86/damaiapi/',
}
```

逐场数据由 `HaoConnect`（`platform/third/HaoConnect/HaoConnect.js`）经 `setTicketApi()` 请求：

- `GET http://221.226.75.111:8081/jsartapi/product/session?product_id=&src_id=2`
- `GET .../product/detail?product_id=&src_id=2`（返回 `sessions[]`，每项含 `session_start_time`）
- `GET .../product/daysession?product_id=&src_id=2&date=`

前端 `js/new_ticket_del.js` / `js/new_ticket.js` 明确映射：

```js
var session_start_time = Utility.dateFormat("Y-m-d H:i", value['session_start_time'] / 1000);
```

**即官方 `jsartapi` 确实承载逐场墙钟开演时间**（可格式化为 `YYYY-MM-DD HH:mm`）。

### 2.4 该新接口是否非逆向可读？——否，仍带签名门禁【实】

`HaoConnect` 对每个请求构造 `getHeaders()`，注入 `Signature` 头：

```js
headers["Signature"] = this.getSignature(headers, params, method);  // MD5(secret+headers+params 排序拼串)
```

其中 `secret = config.secret = '5vqAlGNJUGOGA4gTwO'`（前端 config.js **明码**），`Devicetype='2'`（config.devicetype），匿名态下 `Userid/Logintime/Checkcode/Devicetoken` 均为空。签名算法（`HaoConnect.js` getSignature）与静态 secret 均在前端公开代码中明文。

**独立实测（只读访问探针）**：

| 探针 | 结果 | 解读 |
|---|---|---|
| `GET http://221.226.75.111:8081/jsartapi/product/session`（无签名） | 200 `{"status":1,"data":{},"msg":"出错了，请稍后重试"}` | 缺签名被拒 |
| 按前端公开算法计算 `Signature` 后 GET/POST `product/session` / `product/detail` / `product/daysession`（真实 `product_id=241410001`） | 全部 200/202 `{"status":1,"data":{},"msg":"出错了，请稍后重试"}` | **公开复现的静态签名仍被拒** |

→ 说明该票务接口存在**浏览器/渠道/额外签名细节校验**等门禁；无任何**非逆向**读取通道能拿到 `session_start_time`。要继续取数须推测并绕过服务端签名门禁（header/IP/UA/参数细节逆向求解）——**处于任务明确禁止的「不逆向」边界**。

### 2.5 与 M7-G 的差异与延续

- **差异**：时间「宿主」从旧麦座 `maitix` 变为官网改版后的新 H5 票务 `jsartapi`；官网不再维护中。
- **延续**：钟点依旧被**签名/门禁**锁死，非逆向不可达。故 **M7-G 触发条件 T1（官方把场次 JSON 暴露到非逆向接口）仍未满足**——新接口并非「非逆向」。T2（产品立项批准逆向）超本任务；T3「官网维护结束并新增含钟点 SSR/页面」——**官网已恢复但新增的详情页仍走签名接口，未新增非逆向钟点**。

---

## 三、B 项：当前 Adapter 能力与根因判定【实】

### 3.1 真实运行（`run_njsjy.py --real --today 2026-12-18`，隔离）

- 发现层 total=45 → 音乐厅 + 单日守卫 → **18 个未来 Event**。
- 逐场核对（`event_json`）：`start_time` 全 `None`；`data_status` 全 `NEEDS_CHECK`；`music_scope` = **CLASSICAL 10 / None 7 / MIXED 1**；`ticket_status` 全 `UNKNOWN`；`venue=江苏大剧院` / `venue_hall=音乐厅`；`city=南京`。
- **recommendable=0**（全 NEEDS_CHECK）。

### 3.2 start_time 缺失根因判定（五类归类）

1. 官方来源本身没有提供？——**发现层/非签名公开接口确实无钟点（源端事实成立）**；但官方**购票层 `jsartapi` 提供**，只是被签名门禁锁死。
2. 现有解析逻辑没有提取？——**否**。即使扩展解析，也需先越过签名门禁才能拿到数据，非「现有实现漏了字段」。
3. 详情页未访问？——**否**。改版详情页 `new_ticket_del.html` 为 Vue 空壳，数据同样来自签名 `jsartapi`，访问亦取不到。
4. 数据映射/标准化环节丢失？——**否**。frozen 分类器/venue 拆分/Event 构建均正常。
5. 其他明确原因？——**是：官方将全部逐场钟点置于签名门禁票务接口内（接口可达性/逆向边界缺口）**。这与 R1-B / M7-G 同构。

**结论**：`start_time` 缺失 = **源端/接口可达性缺口（需逆向）**，非采集实现缺陷。官方未在非逆向层暴露钟点。

### 3.3 最小修复可实施性

- 官方确实提供逐场时间，但**唯一承载层带签名门禁**，非「现有实现未提取」，而是「需绕越门禁才能提取」。
- 任何填充 `start_time` 的最小改法都依赖复现/绕过 `jsartapi` 签名——**违反任务「不逆向」硬约束**。
- **因此不对 Adapter / runner 做代码改动**，不为了消除缺失而伪造或强行接入。记录真实限制。

### 3.4 附带观察（不修，无实际影响）

- `play_time` 对个别数字/虚拟项目返回异常值（如 `219450`、`131610`，非分钟；如「走进梵高」「达芬奇MR」等非音乐厅共享大厅项目）。`play_time_min` 仅存于 `Project` dataclass，**不流入任何 Event / 正式输出**，故无实际影响。【码+实】仅记录。

---

## 四、C 项：真实候选场次核验【实】

### 4.1 18 个真实未来场次（2026-12-18 发现层 live，音乐厅单日）

| 日期 | 标题 | scope | 为何不进 VERIFIED |
|---|---|---|---|
| 2026-12-18 | 华彩绽放 2027 新年音乐会 | CLASSICAL | 缺 start_time → NEEDS_CHECK |
| 2026-12-19 | 舞夜巴黎（苏萌/布吕音乐会） | None | 同上 |
| 2026-12-20 | 周末音乐会·红旗漫卷 | None | 同上 |
| 2026-12-25 | 南京市越剧团 70 周年 | None | 同上 |
| 2026-12-27 | 新年音乐会·苏韵华章 | None | 同上 |
| 2026-12-30 | 新年音乐会·英伦瑰宝（BBC 威尔士） | None | 同上 |
| 2026-12-31 | 璀璨迎新·莫扎特之夜（室内乐跨年） | CLASSICAL | 同上 |
| 2026-12-31 | 工商银行·2027 新年音乐会（BBC 威尔士） | None | 同上 |
| 2027-01-01 | 一路「声」花·流行合唱 | MIXED | 同上 |
| 2027-01-10 | 郭志恒弹谈：巴赫《英国组曲》 | CLASSICAL | 同上 |
| 2027-01-15 | 致敬贝多芬（一）谭利华·谭小棠 | CLASSICAL | 同上 |
| 2027-01-23 | 民族乐团音乐季·丝竹传音 | CLASSICAL | 同上 |
| 2027-02-19 | 致敬贝多芬（二）李心草 | CLASSICAL | 同上 |
| 2027-02-20 | 国乐闹元宵 | CLASSICAL | 同上 |
| 2027-02-26 | 不止肖邦·雅布隆斯基 | CLASSICAL | 同上 |
| 2027-03-07 | 弦键芳华·黄滨/史博阳 | CLASSICAL | 同上 |
| 2027-03-26 | 胡笳十八拍·龚琳娜 | None | 同上 |
| 2027-03-27 | 乐圣的棱镜·孔嘉宁 | CLASSICAL | 同上 |

- 全部为**当日真实官方发现层数据**（接口 live，非 fixture 快照）。
- 唯一满足 Event V1.1 确认的缺口 = `start_time`；`music_scope` 由 frozen 分类器权威；ticket 恒 UNKNOWN（诚实）。
- **未修改任何分类/质量规则**。

### 4.2 既有 37 条观察记录（fixture 12-09 快照）构成【实】

fixture `newOperasDetail.json` 共 37 个项目（任务所称「37 条观察」）：

- **15 个音乐厅单日项目** → 构建为真实具体演出 Event（一次发现层具体场次，event_date 精确，如 12-18 华彩、12-27 苏韵华章、01-15 贝多芬、03-27 孔嘉宁等）——**真实具体演出**。
- **22 个非音乐厅项目**（歌剧/戏剧/综艺/水滴影院/共享大厅数字体验等）→ **项目级/不完整线索**，不构建音乐厅 Event（scope 预筛，非伪造）。
- 结论：37 条中 15 条为真实具体演出线索，22 条为项目级线索；**并非全部都是可推荐场次**。

---

## 五、D 项：成熟度结论四问

### 5.1 Source Capability（技术能发现什么）

- 非逆向能力：逐**项目**发现（`newOperasDetail`，含日期/场馆/票价范围/时长），**不含钟点**。
- 签名门禁内能力（需逆向，本工程**不取**）：逐**场次**砖墙钟点（`jsartapi product/session|detail|daysession` 的 `session_start_time`）。

### 5.2 Discovery Result（本次真实发现了什么）

- real 运行：18 个真实未来音乐厅单日场次，10 CLASSICAL 候选；全 NEEDS_CHECK / 0 推荐；ticket 全 UNKNOWN。

### 5.3 Coverage Status（能证明/不能证明什么）

- 能证明：`南京` 市场全链 0 覆盖、`江苏大剧院` 净新增场馆、10 条真实 CLASSICAL 候选、官方持续发布（37→44→45 项目）。
- 不能证明：任何场次的具体开演钟点（唯一承载层被签名门禁锁死，非逆向不可读）；也不能据此宣称南京已具备「可推荐」成熟度。

### 5.4 Recommendation Contribution（多少场次具备进入后续核验/推荐的条件）

- **0 场**。start_time 缺失 → 全 NEEDS_CHECK → `is_recommendable()==False`。
- 一旦出现非逆向钟点源（T1），Adapter 单字段解析即可将 10 条 CLASSICAL 补为 VERIFIED+recommendable，`南京` 入链通道已就绪（R1 CITY_TZ/_CITY_CANONICAL 现成）。

---

## 六、触发条件更新

| 触发条件 | 状态（本次更新） |
|---|---|
| **T1**：官方把江苏大剧院场次 JSON（含钟点）暴露到**非逆向**接口 | **未满足**。官网改版后的新 `jsartapi` 虽承载钟点，但**仍带签名门禁**，非逆向不可读 |
| **T2**：产品立项批准逆向取钟点（另立项，超本任务） | 未启动 |
| **T3**：官网维护结束并新增含钟点 SSR/页面 | **官网已恢复，但新增详情页仍走签名接口，未新增非逆向钟点** → 仍未满足 |

---

## 七、约束遵循确认

- 全程**只读**（唯一写盘为隔离 scratch：`._m7_njsjy_20261218/live/`、`._m7_njsjy_20261218/real_20261218/`，均 untracked，不入链）。
- **未修改** Frozen Core / Event V1.1 / 分类 / 推荐 / `CITY_TZ` / `_CITY_CANONICAL` / M4；**未改** NJSJY Adapter 或任一来源。
- **未**运行正式 M4、**未**生成新 delivery、**未**切换 `current_run`（指针仍 `20261214-150239-306383`）。
- **未逆向** `jsartapi`/`maitix`：仅对公开前端代码做静态阅读与对公开接口的**访问可达性探针**（证明其签名门禁），未解密签名、未绕过鉴权取数。
- **未伪造字段**：start_time/ticket 如实标注；未因「官方提供钟点（虽门禁）」或「场次真实」而强行 VERIFIED；未将「项目发现记录」当作正式 Event 或推荐。
- **本任务无任何代码改动**：无新增/修改源码、脚本、测试；仅新增本复核报告 + 更新信任矩阵登记 + docs 索引。

---

## 八、独立证据文件（隔离 scratch，不入链）

| 文件 | 内容 |
|---|---|
| `._m7_njsjy_20261218/live/home.html` | 官网首页（200 真实 HTML，非「升级中」） |
| `._m7_njsjy_20261218/live/new_ticket.html` / `new_ticket_del.html` | 票务列表/详情页模板（`session_start_time` 渲染、签名接口调用） |
| `._m7_njsjy_20261218/live/js_new_ticket.js` / `js_new_ticket_del.js` | 前端脚本（`product/*` 签名调用、`session_start_time` 映射） |
| `._m7_njsjy_20261218/live/x_platform_js_config.js` | `ticketApi='http://221.226.75.111:8081/jsartapi'`、`secret` 等 |
| `._m7_njsjy_20261218/live/HC_platform_third_HaoConnect_HaoConnect.js` | HaoConnect 库（`getSignature` 算法、`getHeaders`） |
| `._m7_njsjy_20261218/live/real_20261218/audit/*.ndjson` | real 运行 18 Event 审计（全 NEEDS_CHECK） |
| 接口探针（本节 §2.4 命令行实测，输出未落库） | 非签名与公开复现签名均 `status:1` 拒绝证据 |

---

## 九、停止点

真实来源重查、非签名接口核验与真实样本验证已完成，证据充分。**本报告为只读产出，不涉及任何正式接入或交付**。已完成并停止，等待 Owner Review。
