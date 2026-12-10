# M3-S3-S0 — SZBO Runtime 接入只读调查与最小设计

**任务：** M3-S3-S0 — 将 SZBO（深圳滨海艺术中心）作为 Chordins 多来源 Runtime 的第三个来源，只读调查现有 adapter，形成最小 Runtime 接入设计。
**日期：** 2026-11-14
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**约束基线：** M2 冻结设计（`M2_MULTI_SOURCE_RUNTIME_DESIGN.md` + `M2_MULTI_SOURCE_RUNTIME_FREEZE_RECORD.md`）；M3-S1 SZSO Runtime（`scripts/run_szso.py` + `test_m3_szso_runtime_e2e.py`，冻结）；M3-S2 乐游上海 Runtime（`scripts/run_leyou_shanghai.py` + `test_m3_leyou_runtime_e2e.py`，冻结）。
**本阶段：** 只调查与设计，**不实施代码**。
**执行方式：** 全程只读。不修改任何生产代码 / 测试 / fixture / 设计文档 / 冻结记录；不运行真实网络采集；不创建或重建 NDJSON / SQLite 持久运行数据；不运行全量 pytest；不新增共享 helper；不做 SHA-256 / 哈希 / 字节数 / 行数核验。

---

## 0. 结论摘要（TL;DR）

- **最终结论：`READY_FOR_IMPLEMENTATION`。**
- SZBO 可通过现有 `szbo.crawl(calendar_fetch=…, sessions_fetch=…, prices_fetch=…)` 三 fetch seam + 现有 fixtures 完成最小离线 Runtime 接入，镜像 SZSO/乐游的 `start → crawl → append → finish/abort → rebuild` 三状态骨架。
- **Discovery 默认 `UNKNOWN`**：月度 `SzboError` 被静默继续（szbo.py:226-228），且 10 个月搜索范围（`_MONTH_HORIZON=10`）不是权威完整范围 → 完整性不可证 → 沿用 SZSO Route-A 的保守口径。是否在「触达上限」时改 `PARTIAL` 记为待决（U1），不改变当前保守默认。
- **Event Build 只有 `OK / FAILED`**：逐条隔离仅存在于 **fetch 层**（session-fetch 跳过、price-fetch 降级 UNKNOWN），**不存在 build-level isolation**。构建失败中止整个 `crawl`，映射 `full_failure`，**不使用 `partial_failure`**。
- **Detail（prices enrichment）用 Route-X wrapper 观测**内置 prices fetch：FULL 须有实际有效补充证据；有失败或部分有效补充则 DEGRADED；无失败但无法证明有效补充则 UNKNOWN。**`DISCOVERY_ONLY` 不适用**（prices 为 crawl 内置、恒尝试）。
- **Append failure**：State B + `abort_close`（incomplete → query_eligible=0）；**rebuild failure** 不回滚 NDJSON；**`query_eligible`** 沿用 M2 原定义（日志/投影资格，非成功/推荐标志）。
- **`source_key` 可选**（`ticket_id:session_id` 天然主键），**不作为接入前置条件**。
- **明确列出 U1–U5**（见 §9）：U1 Discovery 上限语义 / U2 Detail 观测方案 / U3 source_key 是否输出 / U4 build failure 专项测试方式 / U5 fixture 日期窗口。**U1–U3 是待确认选择，不阻塞当前实现；U4/U5 是测试设计注意事项，不阻断。**
- **不把 fetch-level isolation 描述成 Event Build 的逐条容错**；**不声称任何尚未执行的测试已经通过**（本报告为调查/设计，未运行 E2E；所有「测试」均为设计中的测试清单）。

> **对 M3-ARCH-R1 的修正（诚实记录）**：M3-ARCH-R1 曾预期 SZBO「触达 M2 §6-7b 的 PARTIAL_FAILURE 目标态」。经本阶段完整代码核对，该预期有误——SZBO 的逐条隔离仅在 **fetch 层**，**build 层失败仍整体中止**（与 SZSO/乐游一致），故 `event_build` 仍为 `OK / FAILED`，不触达 PARTIAL_FAILURE。SZBO 的新颖度在 **prices enrichment 的优雅降级**（event 存活 + UNKNOWN status），映射到 `detail` 状态位，而非 `event_build`/`partial_failure`。同时 SZBO 是**第二个 Route-A 型（discovery 不可观测）来源**，而非新的可观测维度。

---

## 1. SZBO 当前实现结构与真实调用链

### 1.1 身份与技术形态（szbo.py 模块说明 :1-50）

- **SOURCE_NAME = `"szbo"`**（:65）；BASE_URL `http://www.szbo.com.cn`（:66）。
- 0368/票务通（piaowutong）白标平台；`MService.asmx` ASP.NET 服务，orgid=112 / siteid=57（:71-74）。
- 三个 **POST JSON** 端点（非 SSR-HTML，非单页 JSON）：
  - `GetCalendarTicket({year,month})` → 月度全演出日历（Discovery）
  - `GetStrPriceInfoByTicketId({ticketId})` → 该剧目每个 dated session（一行 = 一个具体场次）
  - `GetPricesByPriceInfoId({priceInfoId: sessionId})` → 真实票价 + on-sale 标志
- 经典边界：venue 自有 `category == "音乐会"`（古典字幕式过滤）；`音乐_scope` 恒为冻结 `classify()` 判定，不强制。
- 「一个 dated session = 一个 Event」；多日期剧目按天展开，绝不合并。

### 1.2 数据结构

- `CalendarEntry`（:85-96）：`ticket_id / name / category / hall / day / week / time / link`。
- `Session`（:98-108）：`ticket_id / session_id / date_display / event_date / start_time / price_text / ticket_status`。
- `SzboError(RuntimeError)`（:81-83）。

### 1.3 真实调用链（三入口）

```
crawl(calendar_fetch=None, sessions_fetch=None, prices_fetch=None, today=None) -> List[Event]   # szbo.py:418-432
  └ discover(calendar_fetch=None, today=None) -> List[CalendarEntry]                            # :212-238
       └ for (y,m) in _months_until(today.year, today.month, _MONTH_HORIZON=10):                 # :200-209, :223
            try: fetch(y, m)  except SzboError: continue                                        # :224-228 静默跳过单月失败
            for entry in parse_calendar(body):
                if category != "音乐会": continue                                                # 经典边界
                if ticket_id in seen: continue                                                   # 去重
                out.append(entry)
       └ 返回 List[CalendarEntry]（无页数/终止/错误计数）
  └ for entry in discover(...):
       try: fetch_sess(entry.ticket_id)  except SzboError: continue                              # :427-430 单剧目 session 抓取失败→跳过
       events.extend(build_events(entry, sb, prices_fetch=…, today))                            # :431
         └ build_events (szbo.py:396-415):
              for session in parse_sessions(sb, entry.ticket_id):
                  try: fetch_price(session.session_id); parse_prices   except SzboError:        # :405-411 price 失败→UNKNOWN 存活
                       session.price_text=None; session.ticket_status=UNKNOWN
                  event = _build_from(entry, session, today)                                     # :412-414  无 try 保护
                  if event: out.append(event)
  └ 返回 List[Event]（一个 dated future session = 一个 Event）
```

- `_build_from`（:351-393）走**冻结** `build_event`（:372）→ `make_event_id` 重推指纹（:386-390）→ `validate`（:391）→ `apply_lifecycle`（:392）。venue 在 adapter 层 pin `深圳滨海艺术中心`（:70,375）；venue_hall 由 `_hall` 拆出（:332-339）；program 保留 calendar title（:379）。

### 1.4 关键证据定位（行号）

| 行为 | 位置 | 证据 |
|---|---|---|
| 10 个月有界发现范围 | szbo.py:78, :200-209, :223 | `_MONTH_HORIZON = 10` |
| 单月发现失败静默 continue | :224-228 | `except SzboError: continue`（发现层） |
| 经典边界 category 过滤 | :230-232 | `category != "音乐会": continue` |
| ticket_id 去重 | :233-235 | `seen` |
| 单剧目 session 抓取失败→跳过 | :427-430 | `except SzboError: continue`（crawl 层） |
| 单 session price 抓取失败→UNKNOWN 存活 | :405-411 | `except SzboError: session…=UNKNOWN` |
| build 无逐条保护 | :412-414 | `_build_from` 不在 try/except 内 |
| 走冻结 build_event/validate/lifecycle | :60-63, :372, :391-392 | 冻结链路 |

---

## 2. Discovery / Event Build / Detail Enrichment 行为证据

### 2.1 Discovery

- **范围**：从 `today` 起 **10 个月**（`_months_until(today.year, today.month, 10)`，szbo.py:223），逐月 `fetch(y,m)`。
- **终止/可观测性**：`discover` 对单月 `SzboError` **静默 continue**（:226-228），返回 `List[CalendarEntry]` **不带页数/终止原因/错误计数**（与 SZSO `discover` 同型）。
- **完整性真相**：
  - 10 个月是有界上限（非权威全集）；模块说明（:26-32）「beyond the published horizon return an empty list」→ 月度日历可能在 horizon 内已空，也可能还在出版中——**无法从返回证明已穷尽权威范围**。
  - 单月失败静默 → **静默数据缺口**，运行方无法检测「某月没抓到」。
- **异常传播**：`discover` 几乎不抛（单月错误被吞）；只有极端的 `parse_calendar` 解析失败（`_decode_d` 抛 `SzboError`，:140-150）才可能向上传播。`crawl` 亦然（session 失败被吞）。⇒ **`discovery=FAILED` 经现有接口基本不可达。**

**结论**：`discover()` 属 **Route-A 型（不可观测发现完整性）**，与 SZSO 同型。

### 2.2 Event Build

- **fetch 层隔离（存在）**：
  - 单剧目 `fetch_sess` 抛 `SzboError` → `continue`（:427-430）：该剧目被跳过（发现/集合部分丢失），其余继续。
  - 单 session `fetch_price` 抛 `SzboError` → event 仍构建，`ticket_status=UNKNOWN, price_text=None`（:405-411）：**优雅降级**，事件存活。
- **build 层隔离（不存在）**：`_build_from`（:412-414）**不在任何 try/except 内**。`build_event`/`validate`/`apply_lifecycle` 任一抛异常 → 向上传播 → `build_events` 中止 → `crawl` 中止 → **整个 crawl 抛异常、先前已构建 Event 丢失不返回**。
- **`is_past` 过滤器**：`_is_past(session.event_date, today)`（:354）过滤过去的 session（不走 crawl 异常）。

**结论**：`event_build` 只有 **`OK`（全部成功）或 `FAILED`（任一条 build 抛→整体中止）**。**fetch 层隔离不是 build 层容错**，不触达 `partial_failure`/`break PARTIAL_FAILURE`。构建失败 → `full_failure`（R2-1）。

### 2.3 Detail Enrichment（sessions + prices）

- **sessions 是 Event 展开步骤（非可选）**：`parse_sessions` 把单个剧目拆成 N 个 dated session → 构造成 N 个 Event。无 sessions 则无 Event；这是 Event 结构的一部分，不是「detail」。
- **prices 是 enrichment 步骤（内置、非 opt-in）**：`crawl` 恒对每个 session 调 `fetch_price`（:404-411），失败降级 UNKNOWN。**没有「Discovery-only 且不抓 prices」的运行时路径**（`crawl` 内部恒尝试）→ **`DISCOVERY_ONLY` 不适用**。
- **有效补充证据的可观测性**：
  - Event 输出携带 `ticket_status` / `ticket_price`：有真实票价（`ON_SALE`/`NOT_ON_SALE` + `ticket_price` 非空）即有效补充。
  - **但 price-fetch 失败与「端点真实返回空/无 sellable」不可从 Event 输出区分**：两者都得到 `ticket_status=UNKNOWN, price_text=None`（`parse_prices` :321-322 空 prices → UNKNOWN）。⇒ 降级**不可从返回值观察**，需 **Route-X wrapper**（注入 `prices_fetch` 计数）。
- **天然 source_key**：`ticket_id:session_id`（module :33-35 注释 + smoke 已用 `audit_log._encode_source_key(session.ticket_id, session.session_id)` 绑定）——可选，非接入前置。

---

## 3. 与 M2 状态语义的逐项映射

| M2 语义 | SZBO 映射 | 依据 / 决定 |
|---|---|---|
| **discovery** | **默认 `UNKNOWN`** | 月度静默失败 + 10 个月非权威范围 → 完整性不可证（Route-A）。**未发现与 M2 冻结设计直接冲突的证据；保留保守 UNKNOWN**（§10 修正核实）。**不**把 `empty_page`/horizon 推为 COMPLETE；**不**因「仅音乐会」或「10 个月上限」伪造 PARTIAL/FAILED。是否在触达上限时改 PARTIAL 记为 U1，不改变保守默认。 |
| **event_build** | **`OK` / `FAILED`** | fetch 层隔离 ≠ build 层隔离；`_build_from` 无保护，构建失败整体中止。`PARTIAL_FAILURE` 不可达。 |
| **Event 构建失败 → outcome** | **`full_failure`（追加 0）** | `crawl` 抛异常 → Runtime State A `finish("full_failure", 0, …)`（R2-1）。**不使用** `partial_failure`。 |
| **append 失败** | **State B → `abort_close`** | 追加中 OSError → abort，replay=incomplete，query_eligible=0；已写 obs 保留不投影。 |
| **rebuild 失败** | **收尾后独立报错，不回滚 NDJSON** | 收尾 finish 已完成；rebuild 单独返回错误，不改已写 NDJSON（M2 §6-9）。 |
| **query_eligible** | **沿用 M2 原定义** | 仅「complete run_meta + 无 corrupt → 1」的日志/投影资格，**≠ 运行成功，≠ 事件可推荐**；交由冻结 `sqlite_store._insert_crawl_run`（sqlite_store.py:178-179）。full_failure 完整 finish 后可 q=1 但 0 事件投影。 |
| **detail** | **Route-X wrapper 观测 prices**（见 §4） | prices 内置、恒尝试 → `DISCOVERY_ONLY` 不适用；FULL/DEGRADED/UNKNOWN 三态 + [无 DISCOVERY_ONLY]。 |
| **source_name** | `"szbo"` | → `szbo-<run_id>.ndjson`（多源隔离天然成立）。 |
| **source_key** | **暂不输出** | `szbo.crawl()` 返回 `List[Event]`，Runtime 无法在不改接口 / 不重新解析的情况下自然获得每 Event 的 `session_id`（它不在 Event 上）；且非必要 → 按 M2 接入最小原则**不输出**（不改 `audit_log` 接口、不改 SZBO adapter）。决策 U3 → **不输出**。 |
| **三状态收尾骨架（start→crawl→append→finish/abort→rebuild）** | 镜像 `run_szso.py` / `run_leyou_shanghai.py` | 复用冻结 `audit_log`/`sqlite_store`；不新增抽象层（R2-4；共享 helper 第三源后统一评估）。 |

---

## 4. Detail Enrichment 四态（Route-X wrapper）

鉴于 `crawl` 内置 prices 且降级不可从返回值观察，采用 **Route-X wrapper**（M2 §5.2-3 路线 X；同乐游 `run_leyou_shanghai.py:86-166` 的 wrapper 计数法）观测。

**wrapper 是否能看到 adapter 内部捕获的失败（§10 修正核实）**：adapter 在 `build_events` 内对 `prices_fetch` 的 `SzboError` 做 `except`（szbo.py:405-411），但这**不影响 wrapper 计数**——wrapper 在把异常**重新抛出**给 adapter 之前先 `failures += 1` 并记录，因此「确认失败」可被 wrapper 捕获，「实际成功的调用」由 wrapper 返回 body 后调用 `szbo.parse_prices(body)` 判定是否构成**有效补充**（`ticket_status ∈ {ON_SALE, NOT_ON_SALE}` 或 `ticket_price` 非空）。判定语义与乐游 Route-X 一致。

### 4.1 判定规则

| 态 | 条件 |
|---|---|
| **`DISCOVERY_ONLY`** | **不适用**。prices 为 crawl 内置、恒尝试，无「不抓 prices」的运行时路径。 |
| **`UNKNOWN`** | 无失败，但无法证明有效补充（如 wrapper 零调用 / 调用皆返回无法核实的补充）。**保守默认。** |
| **`FULL`** | 所有实际价格调用均成功，**且**均有有效补充证据（Event 实际获得 `ticket_status ∈ {ON_SALE, NOT_ON_SALE}` 且 `ticket_price` 非空）。 |
| **`DEGRADED`** | 任一实际价格调用已被确认失败（`SzboError`），或部分成功部分未有效补充。 |

### 4.2 有效补充证据口径

- **权威判据**：该 session 的 Event 实际获得 `ticket_status` 与 `ticket_price`（`parse_prices` 从真实 price rows 产出，`:300-325`）。
- `ON_SALE` = 至少一个 `issale=="1"` 且有真实面价（sellable 证据）；`NOT_ON_SALE` = 有价但无可售；`UNKNOWN` = 无 price rows 或 price fetch 失败。
- **区分「失败」与「无补充」**（乐游 S2-S2 §二-2 的纪律，此处沿用）：只把 **wrapper 捕获到的 `SzboError`** 记为失败（→ DEGRADED）；「端点真返回空 prices → UNKNOWN status」是正常无补充，**不是失败**，不强制 DEGRADED。
- **不因注入 wrapper 即判 FULL**；FULL 必须全部成功且全部有有效补充（M2 R2-5）。

### 4.3 Wrapper 注入位置

- `crawl(calendar_fetch=…, sessions_fetch=…, prices_fetch=…)` 的 `prices_fetch` seam 可注入计数 wrapper（和可选 `sessions_fetch` wrapper）。
- 离线测试注入 fixture / 故障 seam；在线测试保持真实 `fetch_prices`（但 wrapper 计数仍可观测失败）。
- 该 wrapper 属 **Runtime 入口侧实现**（非改 `szbo.py`、非通用框架）。

> **实现选择（U2）**：若要「FULL/DEGRADED」精细态，需注入 wrapper（成本低，镜像乐游）。若追求最小，可直接默认 `detail=UNKNOWN` 而**不**注入 wrapper（更省，但丢失 enrichment 可观测性）。推荐注入 wrapper 以如实报告 prices 增强层级；是否简化由负责人定（不阻断）。

---

## 5. query_eligible、append / rebuild 边界（沿用 M2）

- **State A**（crawl 抛，未 append）：`finish("full_failure", 0, page_errors=1, now)` → 完整 run_meta → query_eligible（=1 when no corrupt，但 0 事件投影）。若 meta 写失败 → 回退 `abort_close`。
- **State B**（append 中途/首次失败）：`abort_close()`（绝不 finish）→ no run_meta → incomplete → **query_eligible=0**；已写 obs 保留、不投影。
- **State C**（正常）：`finish(outcome, events_written, 0, now)`，`outcome = ok_with_output/ok_zero`；`events_written` = 实际成功 append 计数（诚实）。
- **rebuild 失败**：收尾已完成，rebuild 单独报错、返回非零，**不改已写 NDJSON**（M2 §6-9 / `sqlite_store` T15 目标不动）。
- **query_eligible 语义边界**：仅日志/投影资格；不表示运行成功，不表示事件可推荐；不从 SQLite 聚合推断单次运行成败。交由冻结 `sqlite_store.rebuild`/`_insert_crawl_run` 实现，Runtime 不重写。

---

## 6. 离线 E2E 测试方案

### 6.1 离线注入机制

- Runtime 入口（设计中的 `scripts/run_szbo.py`）**在线/离线都调 `szbo.crawl(...)`**：
  - 在线：三 fetch 走真实 `fetch_calendar/fetch_sessions/fetch_prices`。
  - 离线：测试在调用 `main()` 前 monkeypatch 或注入 fixture 版三 fetch（`test_szbo_adapter.py:238-240` 已证 `crawl(calendar_fetch=…, sessions_fetch=…, prices_fetch=…)` 离线可用，产出 8 Events）。
- **已有 fixtures**（`fixtures/szbo/`）：`cal_2026-10/11/12/2027-01.json` 5 个月日历 + 多份 `sessions_<ticket_id>_*.json` + 多份 `prices_<session_id>.json` + 若干 `detail_*.html`/`homepage.html`。`_calendar_fetch`（test :72-77）对未捕获月份返回空 tickets body，可复用。
- **运行入口**：镜像 `run_szso.py` 的 `--audit-dir/--out/--today/--offline/--fixtures-dir` + `szbo.crawl` 三 seam 注入。

### 6.2 需覆盖关键状态（设计中的 E2E 清单，未执行）

| # | 场景 | 输入注入 | 预期 Runtime 状态 |
|---|---|---|---|
| S1 | 正常有输出 | 全部 calendar+sessions+prices fixtures，`today` 在窗口内（如 2026-10-14） | `ok_with_output`，discovery=UNKNOWN，**detail=FULL（已由 fixture 实证：全部 8 个音乐会 session 的 price 调用均成功且均有有效 ON_SALE 价格证据，见 §10 修正注）**，SQLite obs/events>0、query_eligible=1 |
| S2 | 正常零输出 | calendar 全空 / 全 past 过滤 | `ok_zero`，query_eligible=1、0 row |
| S3 | Discovery=UNKNOWN 不 COMPLETE | 正常 run | 输出 `DISCOVERY : UNKNOWN`，断言绝不 COMPLETE/PARTIAL |
| S4 | **State A**（crawl 抛） | **经验证的有效注入**：`calendar_fetch` 对某月返回**无法解析的畸形 body**（如非法 JSON）→ `discover` 的 `parse_calendar(body)`（szbo.py:229）在 try 外层、`_decode_d` 抛 `SzboError` 不被吞 → `crawl()` 整体抛。**注意：`sessions_fetch`/`prices_fetch` 抛 `SzboError` 会被 adapter 捕获（跳过/降级），不能作为 crawl 整体失败证据**（见 U4）。本注入验证的是 **Runtime 对 `crawl()` 传播的任何异常的异常边界**，不是「真实网络 session/price 错误」（后者被 adapter 吞）。 | `full_failure`、追加 0、query_eligible=1、0 事件投影 |
| S5 | **State B**（append 中途失败） | monkeypatch `audit_log._write_all` 第 N 次抛 | `abort_close`、incomplete、query_eligible=0、已写 obs 保留不投影 |
| S6 | **State B 首次 append 失败** | 第 1 次 append 抛 | State B（非 State A）、obs 0、events 0、query_eligible=0 |
| S7 | rebuild 失败 | `--out` 指向不可写路径 | 收尾 finish 完成、rebuild 单独报错、目标不动、NDJSON 完整 |
| S8 | replay/rebuild 确定性 | 两次独立 rebuild | run_id 可复现、corrupt=0、三表投影一致 |
| S9 | **价格 enrichment 态**（Route-X） | ① 全部 price 成功→**FULL**（fixture 实证）；② 某音乐会 session 的 `prices_fetch` 抛 `SzboError`→该 event 降级 UNKNOWN、其余 ON_SALE→**DEGRADED**（fixture 实证）；③ `prices_fetch` 返回空- prices body（无失败）→全 event UNKNOWN→**UNKNOWN**（fixture 实证） | 输出 `DETAIL : FULL/DEGRADED/UNKNOWN`（DISCOVERY_ONLY 不出现） |

> 以上为**设计中的测试清单，尚未执行**。本报告**不声称**任何 E2E 已通过。

### 6.3 测试注意事项（U4/U5）

- **U4**：离线 fixtures 是「正常成功」数据，`build_event` 防御性强、正常不抛。要触发 **State A（build/collection 失败）** 需一个专门故障 seam：向 `prices_fetch`/`sessions_fetch` 注入会抛 `SzboError` 的 callable（模拟真实端点失败），从而令 `crawl` 后段抛或（经 wrapper）计数降级。这是故障注入（镜像 run_szso T9b 的「缺失详情→crawl 抛」、run_leyou test_8），**非造 fixture 伪证**。纯 `_build_from`/validate 构建异常在正常数据下难触发，与 SZSO/乐游的「纯 build 失败未独立命中」同源（既有非阻断 Concern 3）。
- **U5（fixture 日期窗口）**：现有 fixtures 对应 `2026-10..2027-01` 窗口。Runtime E2E 的 `--today` 必须设在该窗口内（如 test 用的 `TODAY=2026-10-14`，mirror SZSO T1 用 `_TODAY`），否则 `_is_past` 会把窗口内事件全滤成 past → 全零输出，测试语义失真。设计时固定 `--today`（如 `2026-10-14`）注为参数。**非阻塞，仅测试时序注意。**

---

## 7. 与 SZSO、乐游上海的差异及可复用部分

### 7.1 真实差异

| 维度 | SZSO | 乐游上海 | SZBO |
|---|---|---|---|
| 技术形态 | SSR-HTML，2 GET fetcher | JSON 两段式，无 crawl | **3 POST JSON（ASMX）**，`crawl` |
| Discovery 可观测性 | **Route-A 不可观测**（吞终止原因） | 权威 `data.pages` 可观测 | **Route-A 不可观测**（静默单月失败 + 10 月非权威范围） |
| Event 展开 | 逐 detail 页 | `records_to_events` 逐 record | **sessions（每 session=1 Event）** |
| Enrichment | 无 detail 阶段（NOT_APPLICABLE） | 可选详情桥（opt-in，四态） | **prices 内置（恒尝试，优雅降级 UNKNOWN）** |
| 逐条隔离 | 无（build 整体中止） | 无（build 整体中止） | **fetch 层隔离存在**（session 跳过 / price →UNKNOWN），**build 层无** |
| Event Build 失败 | full_failure | full_failure | **full_failure（build 层无隔离）** |
| source_key | 无 | 无 | **天然 `ticket_id:session_id`（可选）** |
| DISCOVERY_ONLY | （无 detail） | 适用 | **不适用**（prices 内置） |

> **关键差异结论**：SZBO 是**第三种技术形态**（3× POST JSON + 内置 enrichment + fetch 层隔离 + 天然 source_key），与已接两个 Runtime 都不同。它**不是**可观测 Discovery 的新维度，而是「内置 enrichment + fetch 层优雅降级 + 天然主键」的新的 Runtime 组合。

### 7.2 可复用部分

- **三状态收尾骨架**（State A/B/C、append 诚实计数、abort_close、rebuild 不回滚）——与 `run_szso.py`/`run_leyou_shanghai.py` 同构（镜像，非共享）。
- **CLI 骨架**（`--audit-dir/--out/--today` + `_parse_today`）。
- **冻结 `audit_log` / `sqlite_store`**（复用，不改）。
- **离线注入思路**（`_load_offline` / monkeypatch seam）。

> **共享 helper 暂不提取**（任务约束 + M2 R2-4）：第三来源完成后，再统一评估三份 Runtime 的公共代码，避免提前抽象。

---

## 8. 最小新增文件清单

1. `scripts/run_szbo.py`（新增）— SZBO Runtime 入口：三 fetch seam 注入、discovery=UNKNOWN（Route-A）、Route-X prices wrapper、三状态收尾、rebuild。
2. `chordin_event_crawler/tests/test_m3_szbo_runtime_e2e.py`（新增）— 离线 E2E（§6.2 清单 S1–S9）。
3. （可选）本报告后续 S 阶段的设计/冻结记录。

**明确不改**：`sources/szbo.py`、`run_szso.py`、`run_leyou_shanghai.py`、`audit_log.py`、`sqlite_store.py`、Event Schema、Frozen Core、M2/既有冻结记录。

---

## 9. 未解决问题及其影响

| # | 未决问题 | 影响 | 是否阻塞 |
|---|---|---|---|
| **U1** | Discovery 是否在「触达 10 个月上限」时报 `PARTIAL`（cap_reached）而非恒 `UNKNOWN`？当前保守默认 UNKNOWN；两者都符合 M2 R2-2。 | 影响运行输出口径；`UNKNOWN` 已可实施且与 SZSO 一致。 | **否（待确认选择）** |
| **U2** | Detail 是否注入 Route-X wrapper 上报 FULL/DEGRADED，还是最小化直接报 UNKNOWN？ | 影响 enrichment 可观测性；wrapper 成本低（镜像乐游）。 | **否（待确认选择）** |
| **U3** | Runtime 是否输出可选 `source_key`（`ticket_id:session_id`）？ | **已定：不输出**（`crawl()` 不把 `session_id` 带到 Event/Runtime，需改接口或重解析才可得，非必要；不改 `audit_log` 接口、不改 SZBO adapter）。无副作用。 | **已解决（不输出）** |
| **U4** | 纯 build（`_build_from`/validate）失败如何独立触发专项 E2E？已知：正常 fixtures 不抛；**经验证**，State A 可由「畸形 calendar body → `_decode_d` 抛 `SzboError` 不被吞 → crawl 抛」注入触发；纯 build 构造异常在正常数据下难独立命中（与 SZSO/乐游同源非阻断）。 | 影响测试对「纯 build 失败→full_failure」的直接覆盖。State A 已有可靠注入路径；纯 build 失败仍难独立命中，作已知非阻断说明。 | **否（测试设计注意事项）** |
| **U5** | fixture 日期窗口（2026-10..2027-01）与 `--today` 的关系；测试须固定窗口内 `--today` 否则全被 past 滤掉。 | 测试时序正确性；非功能缺陷。 | **否（测试设计注意事项）** |

> **不掩盖证据缺口**：U1–U2 是「参数/选择」而非「证据缺失」；U4 的「纯 build 失败未独立命中」是继承自两已接 Runtime 的既知非阻断项（SZSO 独立复核 C-3、乐游 Concern 4-2 同源）；U5 是 fixture 时序注意。**均不构成 BLOCKED 或 NEEDS_FURTHER_INVESTIGATION。**

---

## 10. 本版修正与实证核实（M3-S3-S1 核对）

本版对 S0 报告作如下**核实与修正**（均为既有证据复查，未重写正文）：

1. **日期修正**：原正文「2026-11-15」为未来日期，核对实际任务时间（2026-11-14）修正为 **2026-11-14**。
2. **State A 注入方式修正（重要）**：原 S4 设计「注入某 session price 或 build 抛 → crawl 整体抛」**有误**——经验证，`sessions_fetch` / `prices_fetch` 抛 `SzboError` 会被 adapter **分别捕获**（session → 跳过该剧目 `crawl:427-430`；price → 降级 UNKNOWN `build_events:405-411`），**不会**使 `crawl()` 整体抛。**唯一可靠注入**：`calendar_fetch` 对某月返回**畸形 body** → `discover` 的 `parse_calendar(body)`（szbo.py:229）在 try 外层，`_decode_d` 抛 `SzboError` **不被吞** → `crawl()` 整体抛。该注入验证的是 **Runtime 对 `crawl()` 传播的任何异常的异常边界**，**不是**声称验证真实网络 session/price 错误（后者被 adapter 设计性吞掉）。
3. **S1 detail=FULL 实证**：非假设——已用现有 fixtures 离线运行 `szbo.crawl` 核实：全部 8 个音乐会 session 的 price 调用均成功且均有有效 `ON_SALE` + 真实票价证据 → `detail=FULL` 成立；DEGRADED（某音乐会 session price 抛 → 该 event 降级 UNKNOWN、其余 ON_SALE）与 UNKNOWN（全部 price 返回空 body、无失败 → 全 event UNKNOWN）亦经同一方式实证。
4. **Route-X wrapper 计数核实**：adapter 内部捕获 `price_fetch` 异常**不影响** wrapper 计数——wrapper 在重抛前先记 `failures`，成功调用返回 body 后经 `szbo.parse_prices(body)` 判定**有效补充**（`ON_SALE/NOT_ON_SALE` 或 `ticket_price` 非空）。判定语义与乐游一致。
5. **source_key 定案**：暂不输出（不因改接口/重解析提供它；`crawl()` 不把 `session_id` 带到 Event）。不涉及 `audit_log` 接口改动。
6. **Discovery 保留 UNKNOWN**：复查未发现与 M2 冻结设计直接冲突；保守默认不变。

---

## 11. 最终结论

**`READY_FOR_IMPLEMENTATION`。**

- SZBO 的 Discovery、Event Build、Detail Enrichment 行为已由代码证据完整确认（§1/§2）；与 M2 状态语义的逐项映射明确（§3）；离线 seam 与 fixtures 已验证可行（§6.1，`test_szbo_adapter.py:237-247` 已证 `crawl` 三 seam 离线产出 8 Events）。
- 需在实现启动前由负责人确认的**参数选择**（U1/U2/U3）不阻塞：均可在实现时以保守默认（UNKNOWN / 建议 FULL-DEGRADED wrapper / source_key 暂不输出）落地，并可后调。
- **不得把 fetch-level isolation 描述成 Event Build 容错**（event_build 仍 `OK/FAILED`，构建失败全 crawl 抛 → full_failure）。
- **不得声称尚未执行测试已通过**——前述 E2E 清单为设计，实现后须真实执行复核。

**边界重申**：本阶段仅调查与设计，未实施任何代码；未访问网络、未创建 NDJSON/SQLite 持久数据、未运行全量 pytest；未修改任何源码/测试/fixture/设计/冻结记录。共享 helper 不在本阶段提取。报告完成后停止。

---

## 12. 交付信息

- **报告完整路径：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\M3_S3_S0_SZBO_RUNTIME_READONLY_INVESTIGATION_AND_DESIGN.md`
- **最终状态：** **READY_FOR_IMPLEMENTATION**
- **只读合规声明：** 仅新增本报告；未改任何生产代码/测试/fixture/设计/冻结记录；未访问网络；未执行真实采集/Runtime；未创建或重建 NDJSON/SQLite；未新增测试；未运行全量 pytest；未做 SHA-256/哈希/字节数/行数核验；未提取共享 helper。报告写完后停止。
