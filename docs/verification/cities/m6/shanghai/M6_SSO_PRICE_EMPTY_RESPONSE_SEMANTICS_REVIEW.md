# M6 — SSO Price 空价表业务语义复核（Business-Semantics Review of the Empty Price List）

- 日期：2026-11-24
- 性质：**严格只读**业务语义复核。仅核对本次真实运行 `.m6_sso_b_real_run_20261124_1958/` 内已保留的证据、冻结 `sources/sso.py`、既有 fixtures 与测试、既有 M6 SSO 报告。
- **未发起任何网络请求**；未重跑真实采集；未修改任何代码、测试、配置、fixtures、数据或既有报告之外的文件；未改 Event Schema / Frozen Core / 共享质量规则 / 推荐规则；未发布、未改 current pointer；未用文件哈希/指纹；未新增审计机制。
- 结论：**"尚未开售 / 票价未公布"假设未被证实，亦未被排除——12 条全部归入类别 C（业务含义无法确认）；直接原因是本次运行产物未保留 Price 原始响应，证据缺失。** 现有证据仅与"尚未开售"相符，且存在同等/更远未来节目有价的**反证**，故不能据此确认业务语义。

---

## 0. 复核对象与口径

复查对象：`.m6_sso_b_real_run_20261124_1958/`（RUN_ID `5f2983eab9694e55bbab46f689858b9a`，运行时刻 2026-11-24 20:01 ~ 20:02，`--real` 模式，today=2026-11-24）：

- `audit/sso-5f2983eab9694e55bbab46f689858b9a.ndjson`：1 run_header + 77 event + 1 run_meta
- `sso.sqlite`：crawl_runs / observations / events 三表

逐条投影 `event_json` 后确认：

| 指标 | 数值 |
|---|---|
| 事件总数 | 77 |
| `ticket_price is None` | **12**（全部 `data_status=VERIFIED`、`ticket_status=UNKNOWN`、`music_scope=CLASSICAL`、`is_recommendable=1`） |
| 12 条的日期分布 | **全部为 2027 年**（01-30、03-02、03-04、03-13、03-19、03-31、04-02、04-30、05-20、05-21、06-08、06-10） |
| 窗内（[2026-11-24, 2026-12-24]）包含这 12 条 | 否（全在 2027，OUTSIDE_WINDOW） |

12 条事件名（供核对，非推断依据）：

- 2027-01-30 余隆、马友友、吴彤、吴蛮与上海交响乐团（露出用）
- 2027-03-02 无言的浪漫——沙马尤钢琴独奏会丨上海交响乐团音乐季
- 2027-03-04 马尔钦·迪拉吉他独奏会丨上海交响乐团音乐季
- 2027-03-13 朱斯坦·泰勒演奏《哥德堡变奏曲》丨上海交响乐团音乐季
- 2027-03-19 让-马克·路易萨达钢琴独奏会
- 2027-03-31 晚高峰音乐会4：三个世纪的春
- 2027-04-02 上交室内乐 6：美乐四重奏演绎法式浪漫与印象
- 2027-04-30 达内尔四重奏演绎肖斯塔科维奇
- 2027-05-20 迪尼斯·索萨、革命浪漫管弦乐团与蒙特威尔第合唱团（一）丨上海交响乐团音乐季
- 2027-05-21 迪尼斯·索萨、革命浪漫管弦乐团与蒙特威尔第合唱团
- 2027-06-08 晚高峰音乐会5：恰如其声
- 2027-06-10 上交室内乐 7：管中日月

---

## 1. 重点核实一：空价表的真实响应形态（证据缺失）

### 1.1 本次运行产物保留了哪些证据

逐一核查 `.m6_sso_b_real_run_20261124_1958/` 全部产物：

- **NDJSON event 行**：仅存 `event_json`（冻结 Event 投影）、`source_url`、`observed_at`、`snapshot_hash` 等**行级元数据**。`audit_log.append_event`（`pipeline/audit_log.py:129-162`）只写入 `event_json`，**不写原始源响应**（Discovery/Detail/Price/Schedule）。
- **SQLite 三表**：`observations` 存 `event_json` 文本 + 投影列；`events` 存投影；**无原始 payload 列**。
- **run_header / run_meta**：仅运行元数据，未指向任何 payload 存储。
- 目录内**无**任何 `.json` / `.raw` / `.payload` 缓存文件。

**结论：本次真实运行的 Price 原始响应未保留。** 依据任务 §5「没有保留就明确标记证据缺失，不重新请求接口」，以下所有"响应形态"判断均为**信念缺失（evidence gap）**，不重请求。

### 1.2 从代码可确证的部分

`sources/sso.py` 相关链路（冻结，未改动）：

- `fetch_price(pid)` → `_post(PRICE_PATH, params={"programId": pid})`，`PRICE_PATH="/thvendor/symphony/program/getTicketPriceList.xhtml"`（sso.py:31, 334-335）。
- `_post` 只校验 HTTP 200，若 HTTP 级成功则返回 JSON dict；**业务码错误（如 1125 / 其他非 0 码）不会在 `_post` 抛错**，而是随 dict 返回（sso.py:308-323）。
- `build_events`：`price = parse_price_list(price_payload) if price_payload else None`（sso.py:249）；随后第 302-303 行 `if price_payload is None: event.data_status = NEEDS_CHECK`。
- `parse_price_list`（sso.py:185-202）：先 `_data(payload)`——`_data` 对 `code∈{1125,1125.0}` 抛 `SSOError`，对非成功码也抛 `SSOError`（sso.py:64-76）；`parse_price_list` **捕获 `SSOError` 返回 None**（sso.py:188-189）。随后对 `data` 的 list 逐行取 `price/ticketPrice/amount/value`，**提取不到任何价格 → 返回 None**（sso.py:195-199）。

因此，出现 `ticket_price=None` 且 `data_status=VERIFIED` 的反证判据（代码可证）：

> 若 `price_payload` 为 None（无响应/空响应），第 302-303 行会把 `data_status` 强置 `NEEDS_CHECK`。这 12 条却是 **VERIFIED**，故其 `price_payload` **非 None**（HTTP 200 且 JSON 可解析；否则 `_collect_events_real` 会把该 program 记为 `REAL_FAIL` 并跳过，根本不会产出 event——实际 `REAL_MODE: 0 program-level failures`）。

由此可确证：**这 12 条收到了 Price 接口的非 None 响应，但价格提取结果为空**。进一步二分（仅原始响应可区分，故为信念缺失）：

- (a) 业务成功响应、`data` 为空数组/无价格字段；
- (b) 业务错误响应（1125 或其它非成功码）令 `_data` 抛错，被 `parse_price_list` 吞掉 → None。

两种路径在本产物中**无法区分**，且都不是"HTTP 级接口异常"（那就不会产出 event）。

### 1.3 各"空价表"候补证据的一致性与缺失

| 候选 | 内容 | 是否本次 12 条的响应 |
|---|---|---|
| `fixtures/sso/getTicketPriceList_empty.json` | 2026-09-13 录得：空 body 请求 → `errcode=1102, "项目Id不能为空！"`，`data=null` | **否**。这是"缺 programId"的错误样本，不是"有效节目、价表为空"，不适用 |
| `fixtures/sso/price_21756.json` | `{"code":200,"data":[{"price":"580","name":"VIP"},…]}` | **否**。这是有价样本（正常形态），用作对照（见 §2） |
| `fixtures/sso/querySchedules_empty.json` / `getProgramMonths.json` | schedule / programMonths，非 price | 无关 |
| NDJSON / SQLite | 无 price 原始响应 | — |

**没有任何保留产物给出这 12 条 Price 响应的真实形态（空数组 / 空对象 / 缺字段 / 业务码）。**

---

## 2. 重点核实二：验证"尚未开售"假设（未证实）

任务要求寻找明确证据：未开售/待开售/预售状态、未来开售时间、价格待公布标记、或其它区分"未开售"与"接口异常"的业务字段。

### 2.1 可用证据

- 源端 `source_url`：SSO 全 77 条 `source_url` 均为 `""`（0/77，源端不产出票价/详情落地 URL）→ **无逐场售票态证据**。
- Schedule：本次全部 1125 → `ticket_status` 恒 `UNKNOWN`（sso.py:216-220, 257）→ **无逐场开售/预售状态字段**。
- 已保留的 `event_json` 业务字段：event_name/program/performers/conductor/hall 等，均**不含**"预售/未开售/开售时间/价格待公布"标记——SSO 的 Event 投影本就不携带此类字段。

### 2.2 反证：同等与更远未来节目有价

对 77 条投影相同 `ticket_price` 后（`parse_price_list` 同源产出），有价节目同样落在远未来月份，甚至更远：

- 有价：2027-01-29（¥180–1880）、02-26/02-27、03-05/03-12/03-19(19:30)/03-26/03-27、04-03…04-29、05-02…05-30、06-04/06-12/06-18/06-25、**09-17、10-22、11-13、12-17**（¥100–580 等）。
- **同一周内无价与有价交错**：2027-03-02/04/13/19(19:15)/31 无价，而 03-05/12/19(19:30)/26/27 有价；**同日不同场**——2027-03-19 19:15 无价、同日 19:30 有价。
- 结构对比：无价样本（2027-03-04 马尔钦·迪拉）与有价样本（2027-03-05 汤沐海）在 event_json 上**除内容字段外结构完全一致**（同 event 结构、同 VERIFIED、同 UNKNOWN ticket、同 venue），无任何可区分字段。

**据此：**"远未来 ⇒ 未开票/无价"这一简单规则**被反证否定**——有价比 12 条更远的节目（2027-09~12）都返回了价格。价格缺失是**逐节目**现象，而非"日期早于某阈值"的整体现象。这进一步削弱"仅凭日期即可确认未开售"的假设。

### 2.3 复核此前的"未开票"表述

既有 `M6_SSO_B_REAL_RUN_VALIDATION_REPORT.md`（§7）将 12 条称为"2027-01~2027-06 未开票节目""稳定源端行为"。经核查，该报告**同样未保留/引用这 12 条的 Price 原始响应**——其"非 None 但空价表"来自代码推断（payload 非 None + `parse_price_list` 返回 None），"未开票"是**推断性业务表述**而非响应字段证据。本次复核不对该推断背书，也不推翻它，仅按其证据强度归类为"无法确认"。

**小结（重点核实二）：** 未找到任何明确业务字段能证明"尚未开售 / 票价未公布"。现有证据与"尚未开售"**相符但不充分**，且有价/无价交错的现实使该假设**既未被证实也未被否定**。

---

## 3. 重点核实三：对照已有正常样本

正常样本 `fixtures/sso/price_21756.json`（唯一可用、fixture 标注 REAL）：

```json
{ "code": 200, "data": [ {"price":"580","name":"VIP"}, {"price":"380"}, {"price":"180"}, {"price":"180 add-seat"}, {"price":"80"} ] }
```

对应 Adapter 测试 `test_price_list_becomes_stable_range` 断言 `parse_price_list(...) == "¥80–580"`（tests/test_sso_adapter.py:68-69），`test_complete_detail_price_schedule_builds_event` 断言该 program 得 `VERIFIED`。

可对照结论：
- 正常形态 = 顶层 `{code:200, ..., data:[价格对象数组]}`，每行含 `price` 字段 → 提取得到范围价。
- 这 12 条"非 None 响应但提取为空"，**与正常形态不同**，但差异究竟表现为 `data:[]`／`data` 无价格字段／还是业务码错误，无响应证据，无法落到具体哪个字段。
- 此对照仅证明"存在一个已知正常形态"，**不能倒推 12 条的具体异常形态**。

（按任务要求，本项为小样本对照，未扩大到全量审计。）

---

## 4. 重点核实四：对 Event 的影响判断

1. **`ticket_price=None` 是否合理**：作为**观测到的字段值**合理（源接口对这批远未来节目未返回可提取价格）；但其**业务含义未证实**（§2）。合理性仅止于"诚实记录为未知"，不上升到"可解释为未开售"。
2. **`data_status=VERIFIED` 是否符合六字段+scope 规则**：**符合现有规则**。`validate()` 判定 6 字段（date/time/city/venue/name/scope）齐全且 scope∈ALL → VERIFIED；price 不属于 VERIFIED 必需的六字段（`is_recommendable = VERIFIED AND CLASSICAL`，`pipeline/recommend.py:29-34`；price 缺失的显式 NEEDS_CHECK 只在 `price_payload is None` 时触发，这 12 条非该路径）。**但**这正是方案 B 报告已记录的 CONCERN：现存 price 门禁只覆盖 `price_payload is None`，**未覆盖"空价表但 payload 非 None"路径**——后者按现有规则合法地成为 VERIFIED。
3. **`ticket_status=UNKNOWN` 是否仍准确**：**准确**。Schedule 全 1125 无 session → `map_ticket_status({})` 不命中任何分支 → UNKNOWN（既非 ON_SALE 也非 NOT_ON_SALE），未伪造任何售态。UNKNOWN 不等于无价、也不等于有售，是如实的不确定。
4. **是否有证据表明这些事件不应进入推荐资格**：
   - **进入资格（recommendable）层面**：现有规则（VERIFIED+CLASSICAL）不给这 12 条设任何价格门槛 → 12 条 `is_recommendable=1`（SQLite 实测）。这与方案 B 报告的 CONCERN 一致。
   - **实际产品输出层面**：12 条全在 2027，**全在 OUTSIDE_WINDOW**，不进入当前窗内（[2026-11-24, 2026-12-24]）推荐列表；本轮窗内 11 条 INCLUDED 全有价、price 缺失窗内 = 0（方案 B 报告 §8 已核）。当前指针仍为 `20261124-113544-948074`（NCPA 交付，local_today=2026-11-23），与本次 SSO 运行无关、未被触及。
   - **特别澄清**：无价 ≠ 未开售，无价 ≠ 已开售（`run_m4_s3_recommendations.py:80-81` 已声明"absence means unknown, not free"）。因此在"进入资格"上，12 条按现有规则可推荐、且当前窗口外无产品伤害；但**不建议据此把"空价表+VERIFIED+recommendable"固化为长期产品语义**（见 §6 建议 3/5）。

**分类到类别（任务 §三）：**

| # | 事件 | 类别 |
|---|---|---|
| 1–12 | 全部 12 条 | **C（只有空价表，业务含义无法确认）** |

- 无一条够得上 **A**（明确证明未开售/票价未公布）：缺未开售/预售状态、未来开售时间、价格待公布标记等任何明确字段；且存在更远未来节目有价的反证。
- 无一条够得上 **B**（明确证明接口或数据异常）：HTTP 层 0 失败；"非 None + 提取为空"本身不等于接口异常，且业务码路径与否不可辨。
- 无一条够得上 **D**（其它有明确证据支持的状态）：无其它明确证据。

不为凑满某一类别而推测：12 条统一判 C，是基于证据缺失的诚实归类，而非因为它们在业务上必然相同。

---

## 5. 最终回答（任务 §四）

1. **"尚未开售"假设是否得到证实？**
   **否，未证实**。现有证据与"尚未开售 / 票价未公布"相符（全部 2027 远未来、源端无逐场状态字段），但**唯一的决定性证据——Price 原始响应——未被保留**（本次运行产物、sqlite、fixtures 均无）。且同等/更远未来（2027-09~12）节目有价、同周/同日无价与有价交错，反证"远未来⇒无价"的简单规则。结论停留在"相符但无法确认"，对应类别 C。

2. **12 条是否可以继续保持 `VERIFIED + ticket_price=None + ticket_status=UNKNOWN`？**
   **在现有规则与当前窗口内可以，但带有必须说明的条件**：
   - `UNKNOWN`：**保持准确**，不应改动。
   - `ticket_price=None`：作为诚实观测值保持**可以**，但其业务含义未证实，不可解释为"未开售"。
   - `data_status=VERIFIED`：符合现有六字段+scope 规则，但它是方案 B 已记录的 CONCERN 的产物（空价表但 payload 非 None → 门禁不触发）。**保持"可以"仅因 12 条全在窗口外、不污染当前窗内推荐**；一旦这些 2027 节目进入 30 天窗（约 2026-12 末起），"VERIFIED + 无价 + 空表"将进入推荐列表而**无任何价格可信度保障**。
   - 因此：**短期可保持，长期应把"空价表语义"交给产品/规则决策**（见建议 3/5），不应视为已闭合。

3. **当前是否需要任何代码或规则修改？**
   **本轮不需要、且不应做**。本任务为严格只读复核；是否把"投影 `ticket_price` 为 None（无论 payload 形态）"纳入 NEEDS_CHECK、或为 Price 接口增加"空表 vs 业务码"的区分，属于**产品/共享质量规则层决策**，超出本次只读范围（方案 B 报告 §11 已列明同一授权边界）。任何代码/规则改动须另立任务并获授权。

4. **是否需要等待 Schedule 恢复后再验证？**
   **部分相关，但不充分**。Schedule 恢复（1125 消失）能补回**逐场售票态**（`listSchedule` 的 `allowBuy`/`status` 等 → 判定 ON_SALE / NOT_ON_SALE / SOLD_OUT），从而对"是否可售"给出逐场证据。但**票价是否已公布**仍须看 Price 接口：即便 Schedule 恢复，Price 空表/业务码的形态仍须在**能重请求**的时机抓一次原始响应才能定论。故：等待 1125 恢复是**必要的前置之一**，但不是验证"未开售"假设的充分条件——应同时在 Price 接口重请求窗口内**留存原始响应**作证据。

5. **是否应将空价表语义作为独立业务状态留待后续产品决策？**
   **是，且强烈建议**。已有证据链显示：源端对远未来节目返回"非 None 但提取为空"的价格响应是**逐节目稳定现象**（跨基线 11-23 与本次 11-24 两次运行，12/12 恒定，见方案 B 报告 §9 的表：ticket_price 缺失 12→12 不变），且 `VERIFIED+recommendable` 已因此路径产生。若不把"空价表但 payload 非 None"从"正常无价（NEEDS_CHECK）"与"有价"中分离出来，未来进入窗口时将长期携带无价 VERIFIED 推荐。建议后续**独立立项**，并在可行时一次性抓取若干远未来节目的 `getTicketPriceList` 原始响应，确认其真实形态（空数组/空对象/缺字段/业务码）后，再决定：(i) 是否将"投影无价"整体纳入 NEEDS_CHECK，或 (ii) 引入"票价待公布"独立状态。**本轮不实施。**

---

## 6. 建议（不实施项，供审查/后续）

1. 保持 12 条 `ticket_price=None`、`ticket_status=UNKNOWN`、`data_status=VERIFIED` **不变**（当前窗口外，无产品伤害；不伪造、不降级猜断）。
2. 在后续**真实重请求窗口**内，为远未来节目留存 `getTicketPriceList` **原始响应**作为长期证据（本次与既往均缺此证据）。
3. 将"空价表但 payload 非 None"作为**独立业务状态**立项，产品规则层决策其归属，不作代码层自行加严/放宽。
4. 待 Schedule 1125 恢复后补逐场票态，用 `listSchedule` 的售态字段独立佐证"是否可售"。
5. 不因"无价"把任何节目解释为"未开售"或"已开售"——维持"未知"诚实语义。

---

## 7. 遵从性声明

- ✅ 严格只读；未发网络请求；未重跑真实采集。
- ✅ 未修改代码/测试/配置/fixtures/数据/既有报告；仅**新增**本报告一个文件。
- ✅ 未改 Event Schema / Frozen Core / 共享质量规则 / 推荐规则。
- ✅ 未发布、未改 current pointer（仍为 `20261124-113544-948074`，仅只读核验）。
- ✅ 未使用文件哈希/指纹；未新增审计机制。
- ✅ 明确标记证据缺失（Price 原始响应未保留），不重新请求接口。

**已完成并停止，等待独立审查。**
