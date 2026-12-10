# M1 — 多来源 Runtime 可接入性只读调查

**任务：** Chordins M1 — 为「统一 Runtime（多来源编排）」设计提供代码级可接入性证据。**只调查、不实现。**
**日期：** 2026-11-12
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`

---

## 1. 调查范围与合规声明

### 1.1 对象选择

依据任务约束「最多 3 个来源、候选必须基于真实代码/测试证据」，选定：

| 角色 | 来源 | 选择理由（基于证据） |
|---|---|---|
| **基准** | `sources/szyyt.py` | 唯一已完成 Phase 2 S1–S6 运行时验证者（存档化真实运行 NDJSON+SQLite 存在：`.phase2_s3_run_20261106T193911/`、`.phase2_s6_run_20261107T192809/`） |
| **候选 A** | `sources/szso.py`（深圳交响乐团官方站） | 有独立测试文件（`test_szso_adapter.py`，静态统计 **51 个测试函数**；本次未执行 pytest）+ 独立 smoke（`scripts/szso_smoke.py`）+ 历史 live smoke（2026-09-22，64 upcoming，见记忆），但**无 Runtime 真实运行证据、无存档化 NDJSON/SQLite**。同为 SSR-HTML 源，与 szyyt 结构相近但采集入口不同（双 fetcher + 分页归档列表）。 |
| **候选 B** | `sources/leyou_shanghai.py`（Meet in Shanghai）| 有独立测试文件（静态统计 **42 个测试函数**：`test_leyou_shanghai_adapter`=14 + `test_leyou_detail_bridge`=18 + `test_leyou_r2_gate`=10；本次未执行 pytest）+ 独立 smoke（`leyou_shanghai_smoke.py`/`leyou_detail_bridge_smoke.py`）+ 历史 live Discovery，但**无 Runtime 真实运行证据**。**输入结构、采集入口、数据处理方式与 szyyt 根本不同**：JSON API 记录（非 HTML）、**无 `crawl()` 函数**、city 由记录派生（非常量）、RawCandidate 直通 `build_event`。 |

> 候选 A/B 均已证实「有独立测试 + smoke + 历史 live 快照、无 Runtime 真实运行可信证据」——符合任务对候选的界定。未强行纳入其他来源。
> 候选 B 的「根本不同」判断依据：见 §2.3（leyou 无 `crawl()`、JSON dict 输入、city 派生、无常量 CANONICAL_VENUE、detail bridge 为 opt-in 可选阶段）。

### 1.2 合规声明（严格只读）

- **未修改任何文件**：生产代码、测试、fixture、配置、GSA 两份报告、冻结记录、NDJSON、SQLite 均未改动。本任务唯一交付 = 本报告（新增文件）。
- **未访问网络、未执行真实采集。**
- **未运行测试**（仅做 `grep` 只读核对测试函数存在与数量；未执行 pytest）。**未生成/覆盖 NDJSON、SQLite；未重建 SQLite；未修改历史运行目录。**
- **未修改 Event schema / Froze Core / 其冻结记录。**
- **未实现统一 Runtime 或 adapter；未做无关重构。**
- 本报告仅新增本 `.md` 文件；结论均标证据等级（代码 / 测试 / 历史 live / Runtime 实证 / UNKNOWN），「宁 UNKNOWN 不猜测」。

---

## 2. 三个来源的代码级证据

### 2.1 基准 `sources/szyyt.py`（深圳音乐厅）

**入口与参数**

| 项 | 证据 |
|---|---|
| 采集入口 | `crawl(home_html=None, fetcher=fetch, today=None) -> List[Event]`（`sources/szyyt.py:408-419`） |
| 连接点签名 | **单 fetcher**：`fetcher: Callable[[str], str]`（第 410 行），`home_html` 为首页 HTML 字符串；`today` 可注入（判过去过滤，第 416 行 `discover(home, today=today)`） |
| 返回值 | `List[Event]`（统一 Event 模型） |
| 异常传递 | 传输/结构错误抛 `SzyytError`（class，第 35 行）；`fetch` 内部 `raise SzyytError(...) from exc`（第 405 行） |
| 现成 CLI | `scripts/run_szyyt.py`（Phase 2 S2 Runtime 入口） |
| 常量 | `SOURCE_NAME="szyyt"`(:28)、`CITY="深圳"`(:30)、`CANONICAL_VENUE="深圳音乐厅"`(:31) |

**Event 输出兼容性**：直接构造统一 `Event`（`build_event`，第 364-396 行），`to_dict()` 可用（`models/event.py:72`）。必填字段由 `validate(event)`（第 394 行）强制。无额外 Event 字段（buy_url 仅挂在 `ParsedShow` 诊断对象，不落 Event；见模块 docstring :3-9 与 :339-344）。

**Pipeline 调用路径**（`build_event` :364-396）：
- **`make_event_id`**：主链直接调用（`szyyt.py:372`）→ **Runtime 主链调用** ✅
- **`validate`**：主链直接调用（`szyyt.py:394`）→ Runtime 主链 ✅
- **`classify.classify`**：主链直接调用（`szyyt.py:366`）→ Runtime 主链 ✅
- **`normalize`**：经 `build_event.py`（split_venue/collapse）间接参与 → Runtime 主链 ✅
- **生命周期**：`apply_lifecycle`（`pipeline/lifecycle.py`，`szyyt.py:395`）→ Runtime 主链 ✅
- **`recommend`**：不在 szyyt 链内直接调用；由 `sqlite_store.rebuild` 投影期 `_derive_recommendable` 调用（`sqlite_store.py:155-157`）→ **Runtime 下游** ✅

**Runtime 契约兼容性（对照 run_szyyt.py）**：szyyt 即 `run_szyyt.py` 的实现基准，天然兼容。耦合点见 §3.1。

### 2.2 候选 A `sources/szso.py`（深圳交响乐团）

**入口与参数**

| 项 | 证据 |
|---|---|
| 采集入口 | `crawl(fetch_list=None, fetch_detail=None, today=None, max_pages=MAX_DISCOVERY_PAGES) -> List[Event]`（`sources/szso.py:839-853`） |
| 连接点签名 | **双 fetcher**：`fetch_list`（列表页 HTML）+ `fetch_detail`（详情页 HTML），均为 `Callable[[str], str]`（第 846-847 行）；无 `home_html` 单参数等价物。`today`、`max_pages` 注入。发现 = 分页归档 `infolist.action?pid=305&curPage=N`（第 74 / 802-836 行），`DISCOVERY_STATUS="PARTIAL"`(:79)，`MAX_DISCOVERY_PAGES=10`(:87) |
| 返回值 | `List[Event]`（每 timed session 一个 Event；多场次拆分为多 Event，第 689-757 `build_event_from_concert`） |
| 异常传递 | 传输/HTTP 错误抛 `SZSOError`（class，第 97 行）；`_http_get` 内 `raise SZSOError(...) from exc`（第 874 行）；`discover` 遇列表页 SZSOError 即 `break`（第 819-820 行，静默停表，**与 szyyt 不同**） |
| 现成 CLI | `scripts/szso_smoke.py`（**live smoke only**，非 Runtime E2E；显式打 `LIVE_SMOKE=BLOCKED_BY_ENVIRONMENT`） |
| 常量 | `SOURCE_NAME="szso"`(:72)、`CITY="深圳"`(:81)、`CANONICAL_VENUE="深圳音乐厅"`(:80)、`ENSEMBLE`(:83) |

**Event 输出兼容性**：经 `build_event(candidate, city=CITY)`（第 725 行）构造统一 `Event`；随后 adapter 层**重 pin venue**（`:728-730 _split_venue_text`）、**回填 cast**（`:733-735`）、**保留 program**（`:738-739`）、**重算 event_id**（`:743-747`）、再 `validate`（`:754`）。`source`/`source_url` 字段来自 `RawCandidate`（`:714/716`）。**存在来源专属后处理**（venue pin / cast enrich / event_id 重导）——这些是源侧逻辑，需在接入点呈现。program 被**保留**（不同于 GSO 置 None）。

**Pipeline 调用路径**：
- `make_event_id`：adapter 显式调用（`:743-747`）+ 经 `build_event` 内部 `build_event.py:84` → Runtime 主链（若接入）✅
- `validate`：`build_event` 内部 + adapter 显式 `validate(event)`（`:754`）→ ✅
- `classify`：经 `build_event` 内部（`build_event.py:60-62 classify.classify`）→ ✅
- `normalize`：经 `build_event`（split_venue/collapse）参与，但 **venue 结果被 adapter 覆盖**（venue pin），normalize 对 venue 的结论非最终值 → 部分
- 生命周期：`apply_lifecycle(event, discovery_title=event.event_name)`（`:755`）→ ✅
- `recommend`：非链内；投影期调用 → ✅（下游）

**Runtime 契约兼容性（结构/接口层面；完整兼容性见后附 UNKNOWN 项）**：
- crawl 返回 `List[Event]`，每元素有 `to_dict()` → `audit_log.append_event(event, observed_at)` 可直接消费（`audit_log.py:129-162` 只调 `event.to_dict()` 与 `event_json.get("source"/"source_url")`）。**NDJSON 写入输入兼容（若接入）**：`source` 恒为 "szso"、`source_url` 存详情页 URL。
- **SQLite rebuild 兼容**：`sqlite_store.rebuild(audit_dir, out_db)` 是**通用读取器**（`sqlite_store.py:303`，遍历目录内 NDJSON 经 `replay` 投影），不依赖 source 具体值；观察列投影只用通用 `event_json` 键（`:139-152`）。**理论上任意 Event 均可投影。**
- **三状态收尾契约**：`start/finish/abort_close`（`audit_log.py:116-227`）与 source 无关，仅需 `source` 字符串 + Event 列表。**可保留。**
- **差异点**：①双 fetcher 而非单 fetcher；②发现产物为「候选列表」非「直接 Event」（需每行详情 fetch 确认日期）；③`DISCOVERY_STATUS=PARTIAL`（`:79`，`MAX_DISCOVERY_PAGES=10` 页面上限），**crawl 正常返回不等于发现完整**；④`discover` 对列表页错误**静默 break**（`:819-820`）——与 run_szyyt 的 State A「crawl 抛异常」语义不一致，szso 可能 `crawl()` 正常返回但只爬了部分页，**此时不得自动将运行记为完整成功**，其状态语义须在统一 Runtime 设计前显式处理（见 §5 未解决问题 2）；⑤source_url 为 `infodetail.action?id=...`，无净 URL buy 语义。
- **但上述仅为结构/接口层面判断；szso 的完整 Runtime 兼容性仍为 UNKNOWN**：迄今无经「run 式三状态收尾 + NDJSON 写入 + SQLite 重建」的离线/真实 E2E 实证，须先跑离线三状态 E2E（T1-T10 同款）验证后才可转实证。

**测试与真实证据**

| 项 | 证据 |
|---|---|
| 独立单元/adapter 测试 | `tests/test_szso_adapter.py` **51 个测试函数（静态统计，本次未执行 pytest）**（`:67-487`），覆盖离线发现（`:95 test_discover_skips_metadata_offline`）、详情解析、venue pin、多 session 拆分（`:215 test_rakhlin_splits_into_three_events`）、跨源 dedup（`:308/:321/:332`）等 |
| 相关程序测试 | `tests/test_phase2_s5_szso_program.py`（Program 提取相关） |
| 离线 E2E | 无独立「离线 Runtime E2E 跑完整 crawl→audit→rebuild」测试；adapter 层离线 E2E 停留在 `build_events_from_detail`/`build_event_from_concert` 层级（见测试名） |
| 历史 smoke | `scripts/szso_smoke.py`；记忆记录 2026-09-22 live smoke **64 upcoming**（历史快照，日期漂移） |
| 存档化真实运行证据 | **UNKNOWN——未发现**：工程内 `.ndjson`/`.sqlite` 仅存在于 `.phase2_s3_run_*`/`.phase2_s6_run_*`（szyyt 专属）。szso 无 runtime 运行产物。 |

### 2.3 候选 B `sources/leyou_shanghai.py`（Meet in Shanghai）

**入口与参数（与 szyyt 根本不同的关键）**

| 项 | 证据 |
|---|---|
| 采集入口 | **无 `crawl()` 函数**（grep `def crawl` 在 leyou_shanghai.py 无命中）。等价入口为两层：`discover_candidates(site_code, search_key, max_pages, size, limit) -> List[RawCandidate]`（`:389-413`，JSON 分页 API）+ `records_to_events(records, today=None, enrich_detail=None)`（`:305-350`，`records` 为 `List[Dict]`，**已抓取的 JSON 记录列表**） |
| 连接点 | **输入是 JSON API 记录 dict**（非 HTML 字符串）；`enrich_detail` 为**可选** detail bridge（`Callable[[Dict], Optional[DetailInfo]]`，`:308`），无则全程 Discovery-only。`fetch_page(...)` 为网络 seam（`:357-386`）。**单个统一 fetcher 概念不存在**——发现与 detail 是两个独立可选阶段 |
| 返回值 | `records_to_events -> List[Event]`（经 `build_event(candidate, city=city)`，`:341`） |
| 异常传递 | 传输/业务错误抛 `LeyouShanghaiError`（class，第 53 行）；`fetch_page` 内 `raise ... from exc`（`:385`）。**detail bridge 异常被吞**：`records_to_events` 内 `except Exception: detail=None`（`:335-337`），降级 Discovery-only |
| city 派生 | **非常量**：`_city_from_record(record)` 从 `address`/`district` 文本判断是否含「上海」→ 返回 "上海" 或 None（`:210-216`），不是模块级常量 CITY |
| 现成 CLI | `scripts/leyou_shanghai_smoke.py`（live Discovery smoke）+ `scripts/leyou_detail_bridge_smoke.py` + `scripts/leyou_shanghai_fetch.py` |
| 常量 | `SOURCE_NAME="meet-in-shanghai"`(:36)；**无 `CITY`/`CANONICAL_VENUE` 常量** |

**Event 输出兼容性**：经 `build_event(candidate, city=...)` 构造统一 `Event`；`RawCandidate` 上下文即 `_record_to_candidates`（`:227-255`，`raw_page_content=json.dumps(record)`）。无来源专属字段注入。program 在 Discovery 层为 None（无节目单字段），detail bridge 也仅补 time/price/`channel`（channel 无 Event slot，仅 `DetailInfo` 诊断，`:18-20`）。**Event 字段结构统一，但内容多字段缺省（无 program/无 performers）→ 多数 NEEDS_CHECK 是预期**。

**Pipeline 调用路径**：
- `make_event_id`：**不直接调用**；仅经 `build_event` 内部 `build_event.py:84` → 若接入 Runtime **主链** ✅（间接）
- `validate`：`build_event` 内部（`build_event.py:88`）→ ✅（间接）
- `classify`：`build_event` 内部（`build_event.py:60-62`）→ ✅（间接）
- `normalize`：经 `build_event`（split_venue/collapse）→ ✅（间接）
- 生命周期：`apply_lifecycle(event, discovery_title=event.event_name)`（`:348`）直接调用 → ✅
- `recommend`：投影期调用 → ✅（下游）
- 注：leyou 的 make_event_id/validate/classify/normalize 全走 `build_event` **间接**路径，与 szyyt（在 `szyyt.build_event(:364)` 内**直接**调用 make_event_id/classify/validate）不同——但同属「主链参与」，非「仅测试调用」。

**Runtime 契约兼容性（结构/接口层面；完整兼容性见后附 UNKNOWN 项）**：
- **结构层面（基础数据接口，不依赖来源名）**：
  - **NDJSON 写入输入兼容**：`List[Event]` → `audit_log.append_event(event, observed_at)` 可直接消费。
  - **SQLite rebuild 输入兼容**：`sqlite_store.rebuild` 为通用投影，不依赖来源名。
  - **三状态收尾**：`start/finish/abort_close` 与 source 无关（仅需 `source` 字符串 + Event 列表）。
  - **完整 Runtime 兼容性仍为 UNKNOWN**：见下方阶段边界 + 末尾 UNKNOWN 项，须经离线三状态 E2E 转实证。
- **关键不兼容点（接入需适配层）**：
  1. **无 `crawl(home_html=None, fetcher=...)` 形态**——`run_szyyt.py` 的「单一 crawl 调用注入 home_html+fetcher」模式对 leyou 不成立。leyou 是「先 JSON 抓取 → 得 records → `records_to_events(records)`」，抓取与建事件解耦成两个阶段。参数化 `run_szyyt.py` 无法直接用同一套 `--offline`/`_load_offline`（fixtures 是 HTML 文件布局 `homepage.html`+`show_*.html`，而 leyou 是 JSON `page_1.json` 等 + `MANIFEST.json`）。
  2. **`source_url` 语义**：leyou 无单 URL 抓取语义（API 记录），`source_url` 构造为 `DETAIL_BASE_URL/cn/subject/slug`（`:219-224`）。
  3. **city 非常量**：统一 Runtime 若假定每源固定 `CITY`，leyou 不满足（需按记录派生，可能 None → city=None）。
- **阶段边界（须在 M2 设计中明确，见 §5 未解决问题 3）**：leyou 为**三个独立阶段**——①JSON 网络抓取（`fetch_page`/`discover_candidates`）；②detail bridge 增强（`enrich_detail`，opt-in）；③records_to_events / Event 构建（`:305-350`）。②的异常被吞降级为 Discovery-only（`:335-337`），**既不等于整个 Runtime 失败，也不等于完整成功**。
- **但上述仅为结构/接口层面判断；leyou 的完整 Runtime 兼容性仍为 UNKNOWN**：三阶段边界、源侧状态语义、NDJSON/SQLite 在离线三状态 E2E 上的行为均未经运行验证，须离线 E2E 转实证。

**测试与真实证据**

| 项 | 证据 |
|---|---|
| 独立单元/adapter 测试 | `test_leyou_shanghai_adapter.py`=14、`test_leyou_detail_bridge.py`=18、`test_leyou_r2_gate.py`=10，共 **42 个测试函数（静态统计，本次未执行 pytest）**（离线，基于 JSON fixture） |
| 离线 E2E | 无独立「离线 Runtime E2E（records→audit→rebuild）」；离线覆盖到 `records_to_events`/`build_event` 层级 |
| 历史 smoke | `leyou_shanghai_smoke.py` live Discovery；`leyou_detail_bridge_smoke.py`（opt-in detail）。记忆记录：Meet-in-Shanghai 为已验证 Discovery 层 + 磁盘 batch fixtures |
| 存档化真实运行证据 | **UNKNOWN——未发现**：无 `.ndjson`/`.sqlite` 运行产物（工程内仅 szyyt 有两份 archive run） |

---

## 3. Runtime 契约对比与耦合点分析

### 3.1 `scripts/run_szyyt.py` 对 szyyt 的具体耦合（代码证据）

`run_szyyt.py` 是当前唯一 Runtime 入口，其对 szyyt 的耦合点如下（决定「能否直接参数化」）：

| 耦合点 | 行号 | 内容 |
|---|---|---|
| 硬 import | `:54` | `from sources import szyyt`（写死模块名） |
| source 常量 | `:126` | `audit_log.start(source=szyyt.SOURCE_NAME, ...)` |
| crawl 参数名 | `:143` | `szyyt.crawl(home_html=home_html, fetcher=fetcher, today=today)`——**kwarg 名 `home_html`/`fetcher` 为 szyyt 专属** |
| 离线加载器 | `:61-79` | `_load_offline` 硬编码 `fixtures/szyyt/homepage.html` + `fixtures/szyyt/show_*.html`（URL 规则 `https://www.szyyt.com/performance/{f.name}`，`:73`）——**fixture 布局为 szyyt 专属** |
| 缺省 fixture 目录 | `:57-58` | `Path(_CODE_ROOT) / "fixtures" / "szyyt"` |

其余 `audit_log` 链（`:125-186`）与 `sqlite_store.rebuild`（`:189-194`）是**源无关**的通用代码——append/finish/abort_close 只依赖「Event 列表 + source 字符串」。

### 3.2 通用性判断

- **`audit_log` 与 `sqlite_store` 的基础数据接口不依赖具体来源名称**：`append_event` 只调 `event.to_dict()` 与 `event_json.get("source"/"source_url")`（`audit_log.py:133/142-143`）；`rebuild` 为通用投影（`sqlite_store.py:139-268`）。三者（szyyt/szso/leyou）输出皆是 `List[Event]`、皆有 `.to_dict()`、`source` 字段皆非空——**现有代码仅支持做出「结构兼容」判断**。
- **「结构兼容」≠「完整 Runtime 兼容」**：**szso / leyou 的完整 Runtime 兼容性（三状态收尾 + NDJSON 写入 + SQLite 重建在离线/真实 E2E 上的行为）仍为 UNKNOWN，必须经离线三状态 E2E 验证后才可转实证**，不得仅凭结构推断直接上线。仅有 szyyt 已由 Phase 2 S3/S6 存档化真实运行证明其完整 Runtime 兼容。
- **耦合全部集中在「采集入口形态」**：`run_szyyt.py` 假定「单一 `crawl(...)` 调用 + szyyt 专属 kwarg + szyyt 专属 fixture 布局」。
  - szso：有 `crawl(fetch_list=, fetch_detail=, today=, max_pages=)`——形态相近但**双 fetcher**、kwarg 不同、发现产物为候选列表。
  - leyou：**无 `crawl()`**，入口是「JSON 抓取 → `records_to_events(records)`」两段式，形态根本不同。
- 结论：**无法只靠参数化 `run_szyyt.py` 覆盖三源**，需要一个「源适配层」把「每源的采集入口」归一化为统一的 `crawl(today) -> List[Event]` 入口形态（见 §5）。

---

## 4. 最终对比表

| 比较项 | szyyt（基准） | 候选 A：szso | 候选 B：leyou_shanghai |
|---|---|---|---|
| **入口函数** | `crawl(home_html=None, fetcher=fetch, today=None)`（:408） | `crawl(fetch_list=None, fetch_detail=None, today=None, max_pages=10)`（:839） | **无 `crawl()`**；`discover_candidates(...) -> List[RawCandidate]` + `records_to_events(records, today, enrich_detail) -> List[Event]`（:389/:305） |
| **参数兼容性** | 单 fetcher + home_html 可注入 | 双 fetcher（列表/详情分开）、无 home_html | JSON records 列表输入，抓取与建事件**解耦**；detail bridge opt-in |
| **Event 输出兼容性** | 统一 Event，必填 validate，无额外字段 | 统一 Event + adapter 后处理（venue pin/cast/event_id 重导/program 保留） | 统一 Event，多字段缺省（无 program/performers → 多 NEEDS_CHECK）；无 CITY/CANONICAL_VENUE 常量 |
| **Pipeline 调用路径** | make_event_id/validate/classify **直接**（`:372/:394/:366`）+ lifecycle（`:395`）+ normalize 经 build_event | make_event_id/validate 显式（`:743/:754`）+ 经 build_event（classify/normalize）+ lifecycle（`:755`） | **全经 build_event 间接**（make_event_id/validate/classify/normalize）+ lifecycle 直接（`:348`）；recommend 均投影期调用 |
| **NDJSON 兼容性** | ✅（基准，存档实证） | 理论上 ✅（`List[Event]`+`to_dict`；无存档实证 → UNKNOWN for runtime） | 理论上 ✅（同左；无存档实证 → UNKNOWN for runtime） |
| **SQLite rebuild 兼容性** | ✅（基准，S3/S6 实证） | 理论上 ✅（通用投影；无实证） | 理论上 ✅（通用投影；无实证） |
| **离线 E2E 证据** | 存在：`test_phase2_szyyt_e2e.py`（10 个测试函数，静态统计；Phase 2 S2 历史执行记录 1179 pass 含 E2E——**历史记录，非本次运行**） | adapter 级离线（`test_szso_adapter.py` 51 个测试函数，静态统计；本次未执行），**无完整 crawl→audit→rebuild 离线 E2E** | adapter/生命周期级离线（3 文件共 42 个测试函数，静态统计；本次未执行），**无完整离线 Runtime E2E** |
| **真实运行证据** | ✅ **存档化 NDJSON+SQLite**：`.phase2_s3_run_20261106T193911/`、`.phase2_s6_run_20261107T192809/`（30/28 事件） | **UNKNOWN**：仅 live smoke（2026-09-22，64 upcoming 历史快照）；无运行产物 | **UNKNOWN**：仅 live Discovery smoke；无运行产物 |
| **接入所需改动** | 无（即基准） | 归一化「双 fetcher + 候选列表发现」→ `crawl(today)`；声明发现 PARTIAL/静默 break 语义；fixture 布局适配 | **需适配层**：把「JSON 抓取 + records_to_events 两段式」包成 `crawl(today)`；处理 city 非常量、无单 URL、程序缺省 |

---

## 5. 接入结论（A / B / C）

**结论：B — 可以统一 Runtime，但需要一个最薄的来源适配层。**

**证据与最小原因：**

1. **`audit_log`/`sqlite_store` 的基础数据接口不依赖来源名称**（§3.2）：三个来源都输出 `List[Event]`、都有 `.to_dict()`、`source` 非空——这支持「结构兼容」判断。**但「结构兼容」不等于「完整 Runtime 兼容」：szso / leyou 的完整三状态收尾 + NDJSON + SQLite 重建仍为 UNKNOWN，须经离线三状态 E2E（T1-T10 同款）验证后才能转实证，不得仅凭结构推断上线**。当前仅 szyyt 已有存档化真实运行证明完整 Runtime 兼容。

2. **但 `run_szyyt.py` 无法仅靠参数化覆盖三源**（§3.1 耦合点）：它硬 import `szyyt`（`:54`）、写死 szyyt 专属 kwarg `home_html`/`fetcher`（`:143`）与专属 fixture 布局 `fixtures/szyyt/`（`:57-79`）。
   - **szso**（候选 A）：有 `crawl()` 但形态不同（双 fetcher、发现=候选列表需每项详情确认日期、`DISCOVERY_STATUS=PARTIAL`、`discover` 列表页错误静默 break、venue pin/cast/event_id 重导为 adapter 层后处理）。它更接近「可直接接入」，但**不是零改动**——需归一化采集入口，并把其 PARTIAL 发现 / 静默 break / 源侧后处理的语义显式化后再接入。
   - **leyou**（候选 B）：**无 `crawl()`**，「JSON 抓取 + `records_to_events(records)`」两段式，city 非常量、无 CANONICAL_VENUE、无单 URL 抓取。**必须编织一个适配层**把它包成统一的 `crawl(today) -> List[Event]`。

3. **三源都不满足「C 级不接入」的硬障碍**：三者皆已输出统一 Event、皆经主链 build_event/make_event_id/validate/classify/lifecycle 参与、皆有独立测试与离线输入 seam（可注入 fetcher / JSON records）。**不存在「必须先修来源侧缺陷才能接入」的阻塞**——差异是编排/入口形态，不是数据不可用。因此排除 C。

4. **也都不满足「A 级直接参数化」**：因 §3.1 的耦合点（尤其 leyou 无 crawl），`run_szyyt.py` 须抽出「per-source 采集适配」再参数化。因此是 B 而非 A。

**最薄适配层的最小形态（仅设计建议，不实现）：**
- 定义一个最小接口 `call(today=None, offline_spec=None) -> List[Event]`（或同级约定），每源提供：
  - `szyyt`：现成 `crawl`（含离线 `_load_offline`）。
  - `szso`：封装 `discover(fetch_list=...)` + 逐项 `build_events_from_detail` 为一次调用；离线注入 `fetch_list`/`fetch_detail`。
  - `leyou`：封装 `fetch_page`/`discover_candidates` + `records_to_events`；离线注入 JSON page 读取器。
- `run_<source>.py` 或 `run_source.py --source=<name>` 仅承载「源无关」的 `audit_log` 三状态 + `sqlite_store.rebuild` 骨架，从每源适配层取 `(source_name, events)`。
- 离线 fixture 布局按源各自提供（szyyt=HTML、leyou=JSON），不强制统一目录格式。

**明确未解决问题（接入前需决策/证据）：**
1. **szso 发现完整性是否被接受为产出行**：`DISCOVERY_STATUS=PARTIAL`（页面上限 + 每行详情确认日期）。统一 Runtime 需决定 PARTIAL 发现是否接受为产出行，或要求完整 index（当前不是）；其状态收尾语义见未解决问题 2。
2. **szso 的 DISCOVERY_STATUS=PARTIAL 状态语义（统一 Runtime 设计前必须处理）**：
   - **crawl 正常返回 ≠ 发现完整**：szso 发现为分页归档（`MAX_DISCOVERY_PAGES=10` 页面上限 + 每项详情确认日期），`DISCOVERY_STATUS=PARTIAL`（`:79`），返回空 / 部分页均为可能的正常结果。
   - **列表页错误导致静默 break 时，不得自动将运行记为完整成功**：`discover` 遇列表页 `SZSOError` 即 `break`（`:819-820`），`crawl()` 可能正常返回但只爬了部分页——这与 run_szyyt 的 State A（crawl 抛异常→full_failure）语义不一致。
   - **须在统一 Runtime 设计中显式定义**：「提前结束 / 部分页」时 run_meta 的 outcome 与 query_eligible 如何判定（是否仍记为 complete）。
3. **leyou 的阶段边界（三个独立阶段，需在 M2 设计中明确各阶段状态）**：
   - **阶段① JSON 网络抓取**（`fetch_page`/`discover_candidates`）：网络/业务错误抛 `LeyouShanghaiError`——此阶段失败可视为整个 Runtime 的抓取失败。
   - **阶段② detail bridge 增强**（`enrich_detail`，opt-in）：**其异常被吞降级为 Discovery-only（`:335-337`）——既不等于整个 Runtime 失败，也不等于完整成功**；该阶段独立性须在统一 Runtime 中显式建模（部分记录未增强 ≠ 运行异常，但也不等同于「完整」）。
   - **阶段③ records_to_events / Event 构建**（`:305-350`）：接受 records 列表逐条建 Event。
   - leyou 的抓取可分批返回部分 records，其「完整 / 部分」边界（部分页即停 vs 跑完）需定义；各阶段失败 / 降级的 run_meta 状态须在 M2 设计。
4. **leyou city 非常量**：统一 Runtime 若按 source 假定固定 `CITY`，leyou 不满足（city 可能 None）。需确认统一层是否需要每源 city 常量，或读 Event.city。
5. **leyou 节目单/演出者缺省**：接入后多数事件 NEEDS_CHECK 是预期（Discovery 层固有），需确认统一 Runtime 是否把「需 detail bridge」作为 leyou 的默认路径（当前 opt-in）。
6. **候选未发布 Runtime 实证**：szso/leyou 的「理论上 NDJSON/SQLite 兼容」尚未经真实运行验证，应在接入切片中先各跑一次离线三状态 E2E（T1-T10 同款）再做扩展——**不可仅凭「理论上兼容」直接上线**。

---

## 6. 后续最小实施建议

1. **先做 B 的最小切片**（一次性接入 1 个源并跑通离线三状态 E2E）：建议用 **szso**（候选 A）——它最接近 szyyt 形态（SSR HTML + 有 `crawl()`），能最小化验证「源适配层 + 参数化 run_szyyt」的通用性，不必一上来处理 leyou 的无 crawl / JSON / city 派生。切片目标：`szso → audit NDJSON → sqlite rebuild` 离线 E2E，覆盖 T1-T10 等价断言。
2. **再接入 leyou**（候选 B）以验证「最薄适配层」能兜住结构性差异（两段式、JSON、city 派生），确认适配层接口足够通用。
3. **每源先落一个「存档化离线运行产物」** 而非真实采集——在真实网络采集前，用离线 fixture 各产出一份 NDJSON+SQLite，替代当前的「理论上兼容」，消除 UNKNOWN。
4. **G6（版本控制）并行**：统一 Runtime 会新增多份脚本/适配层，建议在引入前解决 SHA 对账（引入 git 或至少自动化哈希断言），否则同一处 `run_szyyt.py` 手工耦合点复发风险高。
5. **不动作**：不实现统一 Runtime / adapter（本任务仅调查）、不改 Event schema、不改 Frozen Core、不改 admin 对 GSA 报告。

---

## 7. 报告指纹

- **报告 SHA-256：** 本文档无法自指自身尚未确定的最终哈希——遵循既有冻结记录约定（如 `PHASE2_H1_C1_FREEZE_RECORD.md` §2、`H1-V2_A2P_FREEZE_RECORD.md` §7「其自身 SHA 不在此处自指」），**本报告最终 SHA-256 由交付说明（对话外部/交付方实测）单独给出**，不在本文档内自指。
- **行数：** 287

---

## 8. 引用文件与行号（关键证据）

| 文件 | 关键行号 | 证据点 |
|---|---|---|
| `scripts/run_szyyt.py` | :48-54, :57-79, :126, :143, :125-194 | Runtime 主链骨架 + 对 szyyt 的具体耦合点 |
| `chordin_event_crawler/sources/szyyt.py` | :28-31, :408-419, :364-396, :366/:372/:394/:395 | 基准 crawl 签名、SOURCE_NAME/CITY/VENUE、pipeline 直接调用 |
| `chordin_event_crawler/sources/szso.py` | :72-87, :802-836, :839-853, :689-757, :743-755 | 候选 A crawl/发现、双 fetcher、adapter 后处理、pipeline 调用 |
| `chordin_event_crawler/sources/leyou_shanghai.py` | :36-39, :305-350, :357-386, :389-413, :210-216, :227-255 | 候选 B 无 crawl、JSON records 输入、city 派生、两段式 |
| `chordin_event_crawler/sources/gso.py` | :495-510 | **（仅参考读取对象，非第四个完整调查对象）**：仅在 M1 过程中读取其双 `fetch_season_html`/`fetch_detail_html` 形态，作候选 B 备选之参考；未对其进行完整 M1 调查。 |
| `chordin_event_crawler/pipeline/build_event.py` | :51-88, :84-87 | RawCandidate→Event 统一路径，make_event_id/classify/validate 间接参与 |
| `chordin_event_crawler/pipeline/audit_log.py` | :116-227, :129-162, :197-227 | append_event/finish/abort_close/start 契约（源无关） |
| `chordin_event_crawler/pipeline/sqlite_store.py` | :139-157, :303 | 通用观察投影 / rebuild（源无关） |
| `chordin_event_crawler/models/event.py` | :72 | `Event.to_dict()` |
| `scripts/szso_smoke.py` | :37-130 | szso live smoke（非 Runtime E2E） |
| `scripts/leyou_shanghai_smoke.py` | :15-43 | leyou live Discovery smoke（非 Runtime E2E） |
| `chordin_event_crawler/tests/test_szso_adapter.py` | :67-487 | 候选 A 51 个测试函数（静态统计，本次未执行） |
| `chordin_event_crawler/tests/test_leyou_shanghai_adapter.py` / `test_leyou_detail_bridge.py` / `test_leyou_r2_gate.py` | 14+18+10 | 候选 B 42 个测试函数（静态统计，本次未执行） |
| `chordin_event_crawler/tests/test_phase2_szyyt_e2e.py` | 10 个测试函数（静态统计） | 基准离线 Runtime E2E（Phase 2 S2，历史执行记录 1179 pass 含此套件；非本次运行） |

**目录/产物证据：** `.phase2_s3_run_20261106T193911/{szyyt-*.ndjson, szyyt_run.sqlite}`、`.phase2_s6_run_20261107T192809/{szyyt-*.ndjson, szyyt_run.sqlite}`——仅 szyyt 有存档化真实运行；工程内无其他源 runtime 产物（SQLite/NDJSON）。

---

## 末：实际执行清单

- **实际读取的文件**：`scripts/run_szyyt.py`；`sources/{szyyt,szso,leyou_shanghai}.py`（`gso.py` 仅作**参考读取对象**，非第四个完整调查对象）；`pipeline/{build_event,audit_log,sqlite_store}.py`；`models/event.py`（to_dict 定位）；`scripts/{szso_smoke,leyou_shanghai_smoke}.py`；`tests/test_szso_adapter.py`（函数清单）；`tests/test_phase2_szyyt_e2e.py`（计数）；fixture 目录布局（`fixtures/szyyt/`、`fixtures/szso/`、`fixtures/leyou_shanghai/`）；运行产物目录（`.phase2_s3_run_*/`、`.phase2_s6_run_*/`）；本会话前文已读的 `H1-V2_A2P_FREEZE_RECORD.md`、`PHASE2_H1_C1_FREEZE_RECORD.md`、`PHASE2_S5_SZSO_PROGRAM_FREEZE_RECORD.md`（用于核对 szyyt 为阶段修改对象）。
- **实际执行的命令**：仅只读 `ls`/`grep`/`find`（目录列举、函数签名提取、测试函数数量核对）。**未运行 pytest、未访问网络、未生成/覆盖 NDJSON/SQLite、未重建 SQLite。**
- **测试数字口径（全文统一）**：报告中所有测试数字（51、42、10、14、18 等）均为**静态统计的「测试函数数量」**（由测试文件 `def test_` 数量核对），**本报告未执行任何一轮 pytest**，故不得将任何数字理解为「本次测试通过」。唯一提及的「1179 pass」（Phase 2 S2）为**历史执行记录**，非本次运行。
- **未读取或无法确认的事项**：
  - 三个来源的「存档化真实运行」均无（仅 szyyt 有两份 archive run）；szso/leyou 的 NDJSON/SQLite 兼容为「理论上」推断，标 UNKNOWN，未实证。
  - 各源**当前** live 实时数据（未访问网络，以历史 live smoke 快照为准，标注日期漂移）。
  - szso/leyou 的 Runtime 三状态收尾在真实/离线 E2E 上的行为（无对应 E2E 测试）。
- **是否修改了任何既有文件**：**否**。本任务仅新增本报告（`M1_MULTI_SOURCE_RUNTIME_ADAPTABILITY_READONLY.md`）一个文件；未碰 GSA 两份报告、生产代码、测试、fixture、冻结记录、NDJSON、SQLite。

**验收自评：** 结论为 B（需最薄源适配层），基于三处硬证据——①audit/sqlite 层源无关（`audit_log.py:129-162`+`sqlite_store.py:139-268`）；②run_szyyt 对 szyyt 的 4 处具体耦合（§3.1，`run_szyyt.py:54/126/143/57-79`）；③leyou 无 `crawl()` 的结构性差异（`leyou_shanghai.py` 无 `def crawl`）。UNKNOWN 项均显式标注，未推断为 PASS。
