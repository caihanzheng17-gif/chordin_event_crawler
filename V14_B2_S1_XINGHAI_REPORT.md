# V1.4-B2-S1 — 星海音乐厅 Xinghai Adapter 实现与验收报告

Date: 2026-09-21
Scope: `sources/xinghai.py` + `fixtures/xinghai/*` + `tests/test_xinghai_adapter.py` + `scripts/xinghai_smoke.py`
原则：最小修改、证据优先、不改 Frozen Core、不做无关重构。

---

## IMPLEMENTATION_STATUS = COMPLETE / READY_FOR_REVIEW

## FILES_ADDED
- `chordin_event_crawler/sources/xinghai.py` (537 行)
- `chordin_event_crawler/fixtures/xinghai/` — 10 个真实 HTTP 响应 fixture
  - `discovery.json`（getHotProgramList, 60 行）
  - `detail_21945.json`（古典交响 杨洋演绎莫扎特）
  - `detail_22012.json`（民乐 李江智子琵琶独奏）
  - `detail_21886.json`（流行钢琴 Pianoboy）
  - `scheduledates_21945/22012/21886.json`
  - `sessions_21945_2026-09-30.json` / `sessions_22012_2026-10-28.json` / `sessions_21886_2026-10-16.json`
- `chordin_event_crawler/tests/test_xinghai_adapter.py` (397 行, 31 tests)
- `scripts/xinghai_smoke.py` (149 行)

## FILES_MODIFIED = 无（仅新增上述 4 类）

## CORE_CHANGES = NONE
Frozen 7 文件 SHA256 与 `V13_FREEZE_MANIFEST.md` 逐一一致（`FROZEN_OK=7/7`）：
`models/event.py` / `pipeline/dedup.py` / `identity.py` / `event_diff.py` / `event_lifecycle.py` / `quality_flags.py` / `validate.py`。`normalize.py` / `classify.py` / `lifecycle.py` 均未修改。

---

## 设计（数据流）
```
getHotProgramList(60) → Program(id=…) → getProgramById(id) → scheduleDateList(id)
   → listScheduleByDate(id,date) → Session → build_event (Event 直构, 一个 Session=一个 Event)
   → validate → classify(现有) → make_event_id → apply_lifecycle
```
- **venu 直构**：不走 `build_event/split_venue`（会把 星海音乐厅 切成 星海/音乐厅），Adapter 直接 `venue=星海音乐厅`。
- Ticket-Easy `thvendor` 平台族（同 SSO，`cmpappkey=XHwebsite`）。`_post` 用 GET-query 形式（body-params 会 500）。

## TESTS
- Xinghai: **31 passed**
- Full suite: **759 passed / 0 failed / 0 skipped / 0 error**（基线 728 → 759，delta +31）
- 覆盖 17 项要求：discovery/过滤；detail；Program→Session→Event；一 Session 一 Event；Event-ID 稳定/区分；venue identity；classify 委托（古典/民乐→CLASSICAL，流行钢琴→非 CLASSICAL）；cast 解析；ticket status（allowBuy/已约满 证据优先，availableNum==0 不判 SOLD_OUT）；price；source_url SPA 路由；data_status=VERIFIED；schedule dates/sessions；crawl_program flow；无新增字段（20 字段 schema 校验）；GSO 跨源 dedup 正/负例。

## SMOKE = live PASS（EXCEPTION_COUNT=0）
```
Discovery: programs=57 (60 raw; 3 past 已滤) | details=3 | sessions=3
DISCOVERY_COVERAGE = PARTIAL (见下)
Coverage: upcoming=57 | past=0 | Guangzhou=57
Classification: classical=2 | non_classical=0 | mixed=1 | unknown=0
Venue: 星海音乐厅=3（无异常）
Hall: 交响乐演奏大厅=2 | 室内乐演奏厅=1
Ticket: price coverage=3/3 | status={ON_SALE:3} | STATUS_MAPPING=CONSERVATIVE
Identity: F-ID unique=3 | blank=0
Anomalies: none
```

## DISCOVERY
programs=60 raw（**57 upcoming**，3 为已过档剩余）, details=3, sessions=3。

## CLASSIFICATION
classical=2（21945 交响、22012 民乐）／mixed=1（21886 流行钢琴，非古典但含「钢琴」古典信号→MIXED，正确地 **不是** CLASSICAL）／unknown=0。
→ 满足「真实非古典 fixture 不被误判为 CLASSICAL」。

## VENUE_AUDIT = PASS
`stadiumName=星海音乐厅` → 经 adapter → `venue=星海音乐厅`，全程**未**变成 `星海`+`音乐厅`。hall 独立 = `venueName`（交响乐演奏大厅/室内乐演奏厅/…）。**Adapter 层已解决，无需改 normalize.py。**

## HALL_AUDIT = PASS
hall 取 session `venueName`（回退 program hall）。live 抽样 2 厅分布正确（交响乐演奏大厅/室内乐演奏厅），另 roster 见 音乐空间、Dynaudio Riverside、大堂 等多厅。

## TICKET_STATUS_AUDIT = PASS（STATUS_MAPPING=CONSERVATIVE）
实见两态：
- **SOLD_OUT**：#21896 新加坡交响 `allowBuy=Y` 但 `usedStatusMsg=已约满`/`usedStatusCode=full`/`availableNum=0` → 按文本标记判 SOLD_OUT（非靠 availableNum=0）。
- **ON_SALE**：21945/22012/21886 `allowBuy=Y` + `comfort/充足` → ON_SALE。
- 其余（NOT_ON_SALE/FREE_RESERVATION/CLOSED）未观测 → 保守 UNKNOWN。**从未用 `availableNum==0 → SOLD_OUT`。**

## PRICE_AUDIT = PASS
`minPrice/maxPrice` → `¥80–380`（21945）、`¥99`（22012）、`¥180–980`（21886）。缺字段→None 不猜。

## EVENT_ID_AUDIT = PASS
- 同 Program/Session 重复解析 → 同 F-ID（`11cef314cdcd1f2d`）
- 同 Program 异 Session(date/time) → 异 F-ID
- 同 city/date/venue 异 Event → 异 F-ID
- 用 canonical `make_event_id`（complete-event F-key 不依赖 source/source_url）

## CROSS_SOURCE_DEDUP = PASS（未改 dedup.py, 用 `is_probable_duplicate`）
真实 GSO 数据验证：
- **POSITIVE**：GSO 乐季音乐会2（2026-09-30 杨洋演绎莫扎特 星海音乐厅, 指挥杨洋, 票价￥380/280/180/80）= 星海 #21945 → dedup=True
  - 星海 F-ID `11cef314cdcd1f2d` ≠ GSO F-ID `2d5d92d8997ce279`（F-ID 含 source 故不同），靠 dedup 判定为同一真实事件。
- **NEGATIVE-1**（异日期+异曲目）：GSO 乐季音乐会4 2026-11-05 vs 星海 #21945 → False
- **NEGATIVE-2**（同 slot 异事件：天空之城动漫音乐会 vs #21945）→ False
- city canonical：广州=广州 ✓
→ 星海 Adapter 可与下一阶段 GSO Source 共存，无 Core 修改。

## DISCOVERY_COVERAGE = PARTIAL
`getHotProgramList` 是 **60 行封顶热单**：probe `status/page/pageSize/rows/pageIndex/pageNo/offset/limit` 全部返回相同的 60 行。非完整场馆日历（星海整季数百场）。**未**为此新建通用 crawler（按指令）。后续如需全量可另评估（如 id-walk / 乐季页枚举）。

## TLS = WORKAROUND, SCOPE=LOCAL
`_ssl_context()` 惰性创建一次，`verify_mode=CERT_NONE` / `check_hostname=False`，**仅本模块的 `_post` urlopen 使用**。不污染 requests/session，不影响其他 source。Windows Schannel CRL（`CRYPT_E_REVOCATION_OFFLINE`）离线导致达 concerthall.com.cn 失败。未改全局网络层。

## GSO_CROSS_CHECK = PASS（仅只读临时脚本，未建 GSO Adapter）
见 CROSS_SOURCE_DEDUP。真实 GSO `gso.org.cn/portfolio/concert-2026-09-30/` 与 `concert-2026-11-05/` 拉取成功，字段与星海高度对应。

## FROZEN_CORE_AUDIT = PASS（7/7 SHA256 一致，normalize/classify/lifecycle 未改）

## CODE_REVIEW（只读）
- 无重复 HTTP：detail/dates 各 1 次、sessions 每日期 1 次。
- 唯一小冗余：`build_event_from_session` 内 cast/program/price 按 event 重算同一 `detail_raw`（CPU 非网络）——已记录，不作大重构。
- 无过宽 except 吞错：业务码/传输异常以 `XinghaiError` 规整，`1125` 即 recoverable；`crawl_program` 对单日期 sessions 失败降级为 0 session（文档化）。
- 无硬编码未来日期；city=广州 由 `stadiumCityCode=440100` 派生（非标题猜）；venue 不猜（前台 stadiumName）。
- source_url = SPA buy 路由（`#/ticket/detail/{id}`），无 ticket_url 字段；F-ID complete-event 不依赖 source_url。

## KNOWN_CONCERNS
1. **DISCOVERY_COVERAGE=PARTIAL**：60 行热单非完整日历（见上）。
2. **classify 噪声（共享流水线限制，非 adapter bug，未改 Core）**：#21914 香港中乐团国风音乐会被判 NON_CLASSICAL——programInfo 嵌入指挥传记含「传艺金曲奖」→「金曲」触发 NON_CLASSICAL 词。因循完整 program 文本（同 SSO 行为）。如需提升精度需改 classify（超本任务范围）。
3. **STATUS_MAPPING=CONSERVATIVE**：只实证 ON_SALE / SOLD_OUT 两态；NOT_ON_SALE 等未观测，映射为保守 UNKNOWN。
4. **venue 白名单未入 normalize**：星海「音乐厅」末尾在通用 split 下会碰撞（本 Adapter 已绕开；若未来经 build_event 引入 GSO 等源需 normalize 广州白名单——属后续 Core 决策）。
5. **repo 非 git**：Frozen 用 SHA256 manifest 对照；无 git-diff 可用。

## RECOMMENDATION = READY_FOR_REVIEW
星海 Adapter 实现完整、证据优先、零 Core 改动、零回归（759 pass）、GSO 跨源 dedup 与 venue/city/Event-ID 审计全过。可进入下一阶段（GSO Source 实现，两源互补后做完整跨源合并验证）。
