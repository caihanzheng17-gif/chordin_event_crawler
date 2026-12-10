# M3 — 多源 Runtime 阶段性架构复核报告

**任务：** M3-ARCH-R1 — 对 Chordins M3 多源 Runtime 当前阶段做独立、只读的架构复核。
**日期：** 2026-11-15
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`
**代码根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\chordin_event_crawler`
**复核方式：** 全程只读。不修改任何代码 / 测试 / fixture / 设计文档 / 冻结记录；不访问网络；不执行真实采集；不创建或重建 NDJSON / SQLite；不新增测试；不做 SHA-256 / 哈希 / 字节数 / 行数核验。

---

## 0. 结论摘要（TL;DR）

- **审查结论：`PASS_WITH_CONCERNS`。**
- **M2 冻结的核心抽象已被两个结构不同的来源（SZSO=SSR-HTML+crawl；乐游=JSON 两段式无 crawl）实际验证成立**：audit 四元组 outcome、三状态收尾、`query_eligible` 语义、`full_failure`（R2-1）映射在两源上均有一致代码 + 测试证据。**但**没有一项抽象被两源同时产生所有取值；discovery 各态与 detail 四态实际是**互补分布**（见 §1 验证矩阵）——这不是缺陷，恰恰证明「这些状态位必须在各来源侧本地判定、不得抽成全局分类器」。
- **不需要修改 M2 设计**。所有 M2 语义在接入后保持成立，M2 冻结记录 SHA 未被两个 Runtime 破坏；无来源特殊行为被误写成全局 Runtime 规则。
- **需要共享 Runtime helper 的判断：有条件地「是」，且仅一个窄 helper**。两个 Runtime 的「append 循环 + State A/B/C 收尾 + rebuild 回滚」三段程序已是近 150 行的同构重复（第二来源已接入、M2 R2-4 的延迟条件已满足）。但**只抽「审计收尾尾段」，绝不含 discovery/detail/outcome 选择**——后三者在两源语义实际不同，必须留在各自入口。
- **第三个来源具备接入条件：是。** 推荐 **SZBO（深圳滨海艺术中心，`sources/szbo.py`）**，原因见 §4：它是唯一「天然带逐条部分失败隔离 + 可选增强链」的已接线来源，能补上两个已接线 Runtime 都未触达的 M2 目标维度（`PARTIAL_FAILURE` / detail 增强的独立新形态），且离线 seam、fixture、测试均已具备。
- **需要先解决已有 Concern：两项必须/建议。** ① SZSO 已冻结但**从未经过正式独立运行复核**（M3-S1 冻结记录自标「等待独立复核」，且 R2 改动后未重跑测试）——在叠加第三来源前应补一次独立只读复核；② 乐游的 UNKNOWN-不可达 / 在线 page-1 二次请求两项 Concern 已记录但未消除，不阻断，作为随冻结记录的非阻断项处理即可。
- **推荐的最小下一步任务：** 对 `scripts/run_szso.py` + `test_m3_szso_runtime_e2e.py` 做一次独立只读复核（对齐 M3-S2-S3 口径），产出 PASS/Concerns 记录；随后进入 SZBO 第三来源的 S0 只读调查（发现接口、逐条隔离语义、discovery=horizon-PARTIAL 的 outcome 映射设计），**不直接实施**。

---

## 1. M2 核心抽象跨来源验证矩阵

> 证据标注：**设计** = M2 文档规定；**代码** = 各 Runtime 入口实现；**测试** = E2E 断言；**运行** = 是否被离线 E2E 实际触发/验证（本阶段不执行 pytest，以下「测试/运行」为冻结记录与独立审查报告的既有执行证据，非本次重跑）。
> 关键纪律（M2 §1、任务 §三.1）：**没有实际触发的状态，不得写成已通过运行验证**；两源有相似代码 ≠ 抽象已获验证。以下逐格如实标注。

| M2 设计概念 | SZSO（`run_szso.py`） | 乐游上海（`run_leyou_shanghai.py`） | 本阶段判定 |
|---|---|---|---|
| **RunOutcome / CollectResult 结构** | **未成物**：M2 §2.3/§3.1 是伪接口/设计形状（R2-4）。`run_szso` 内联实现流程，无 `CollectResult`/`RunOutcome` dataclass；运行状态以 CLI stdout + audit NDJSON + 返回码承载。 | **未成物**：同左，`run_leyou_shanghai` 亦内联，无结构 dataclass；detail/discovery 状态位以打印诊断承载。 | **未作为类型被验证**（两源均未实现该抽象类型）。M2 本就把 `CollectResult`/`RunOutcome` 定为「约定/数据」，非「必须产出的公共类型」；**其语义**（outcome 映射、query_eligible 含义）两源均有验证。非阻断。 |
| **RunOutcome.query_eligible（Optional[bool]）读库来源** | 未从重建后 DB 读入任何 RunOutcome 字段；仅打印 `sqlite_store.rebuild` 的聚合计数（runs_rebuilt/observations/events_projected）。 | 同左，未读 `crawl_runs.query_eligible` 构造 RunOutcome（M2 NEEDS_DECISION-9 由两源共同保持「未做」）。 | 与 M2 R2-3「读不到填 None，不虚构接口」一致。非阻断；决策 9 仍未落地（两源都绕开了）。 |
| **RunOutcome 收尾尾段**（start→append→finish/abort→rebuild） | **实现 + 测试验证**：T1/T2/T5/T8/T8b/T9/T9b/T10。 | **实现 + 测试验证**：test_1/2/3/8/9/10。 | **两源均已实测**；这是全矩阵覆盖最充分的一项，且是真实的、可抽取的共享尾段（见 §2）。 |
| **Discovery COMPLETE** | **不产生**：Route A 恒 `discovery=UNKNOWN`（`_DISCOVERY_STATUS_ROUTE_A`，run_szso.py:78,223），**故意永不 COMPLETE**（szso.py:815-836 吞掉三类终止 → R2-2 不臆断完整）。 | **产生 + 测试验证**：test_1 从真实 `discover_candidates` 翻满权威 `data.pages` 达到 COMPLETE（leyou_shanghai.py:401-412）。 | **互补**：COMPLETE 仅乐游被实测。**不得把「COMPLETE 判定」抽成全局 helper**（SZSO 无法且不应产 COMPLETE）。 |
| **Discovery PARTIAL** | **不产生**：M3-S1 冻结明确「Discovery PARTIAL 不自动映射 partial_failure，partial_failure 本次不实现、不启用、不伪造」。 | **产生 + 测试验证**：test_2（`--max-pages 2`，declared_pages=3 > 2 → cap_reached → PARTIAL → `partial_failure`）。 | **互补**：PARTIAL 仅乐游被实测。部分发现 → `partial_failure` 的 outcome 映射仅在乐游存在；SZSO 入口刻意不产。这是**语义必须留在各入口**的直接证据。 |
| **Discovery FAILED** | **不产生**：`run_szso` 的 discovery 是模块常量、全程不再更新；crawl 抛异常走 except 后直接 `return 3`，discovery 仍是 UNKNOWN。 | **产生 + 测试验证**：test_3（`_discover` 捕获 `LeyouShanghaiError` → `DiscoveryFailed` → State A `full_failure`，discovery=FAILED）。 | **互补**：FAILED 仅乐游被实测。SZSO 无法区分「发现终止原因」因此也不报 FAILED——再次证明 discovery 判定必须来源侧本地化。 |
| **Discovery UNKNOWN** | **恒产生**：Route A 每次运行都是 UNKNOWN（测试 T3/T4 断言 UNKNOWN 且绝不 COMPLETE，验证 R2-2 纪律）。 | **实际不可达**：`_discover` 只返回 COMPLETE/PARTIAL 或抛 FAILED；`main` 默认 "UNKNOWN" 总被覆盖。**已记录**（乐游冻结 §4-3：因有权威分页契约，成功遍历必可判 COMPLETE/PARTIAL，UNKNOWN 合理不可达）。 | **互补**：UNKNOWN 仅 SZSO 被实测；乐游声明可发射但实现不可达（轻微文档/实现不一致，非缺陷，随冻结保留）。两源的「权威分页契约有无」差异**必须保留**。 |
| **Detail 四态**（DISCOVERY_ONLY/UNKNOWN/FULL/DEGRADED） | **NOT_APPLICABLE（无该阶段）**：`run_szso` 根本不打印 detail 状态；SZSO 无 detail bridge 阶段 → M2 §2.3 语义为恒 NOT_APPLICABLE。 | **四态全部实现 + 测试验证**：test_4（DISCOVERY_ONLY）/5（UNKNOWN）/6（FULL）/7（DEGRADED），经 Route X wrapper 计数（run_leyou_shanghai.py:86-166）。 | **Detail 四态是乐游独有维度**，SZSO 正确缺席。这是两源「表面相似、实际语义不同」的最强例证，**绝不可统一成共享 detail 状态机**。 |
| **Event Construction 失败** | **实现 + 测试验证（间接）**：crawl 无逐条隔离（szso.py:850-852，任一 detail/build 抛→整体抛）→ T9b（`_load_offline` 详情缺失→KeyError→crawl 抛→State A `full_failure`，追加 0，绝不 partial_failure）。注：T9b 触发点是**详情抓取（collection）**失败而非纯 build 失败。 | **实现 + 测试验证（间接）**：`records_to_events` 无逐条隔离 → test_8（`_record_to_candidates` json.dumps 抛 TypeError→整体抛→State A `full_failure`，追加 0）。注：test_8 触发点在 `discover_candidates` 内，**非纯 `records_to_events` build 失败**（乐游独立审查 Concern 4-2 已记录）。 | **映射（构造失败→full_failure，追加 0，never partial_failure）两源一致且均实测**（R2-1 跨源成立）。**但**两源的失败触发点都是「collection/候选层」而非「纯 Event build」——**「纯 build_event 失败」在两源均未被独立 E2E 直接命中**（均为已知非阻断 Concern）。 |
| **三状态收尾**（State A/B/C） | **实现 + 多测试**：T1（A?/C）、T9b（A crawl 失败）、T8/T8b（B，首次/中途 append 失败均正确 abort、不误报 A）。 | **实现 + 多测试**：test_3/8（A），test_9（B）。 | **两源一致且覆盖最全**；核心收尾语义（finish vs abort_close、append 失败必 abort）在两源完全相同。这也是 §2 所述「真实重复」的主要来源。 |
| **append_event 失败处理** | **实现 + 测试验证**：T8/T8b（State B `abort_close`→replay=incomplete→query_eligible=0；已写 obs 保留但不投影）。 | **实现 + 测试验证**：test_9（同语义）。 | **两源一致且均实测**；跨源验证成立。 |
| **SQLite rebuild** | **复用冻结 `sqlite_store.rebuild`（非新增代码）+ 测试**：T10 三表投影确定性。 | **同左 + 测试**：test_10 三表确定性。 | **共享同一条冻结重建链**——这是两个 Runtime 中**唯一真正共享的抽象**，且早已存在（非 M3 新造）。 |
| **query_eligible 语义** | **实现 + 测试**：T2（ok_zero→q=1）、T9b（full_failure→q=1，0 事件投影）、T8（abort→q=0）。 | **实现 + 测试**：test_1/2/3/8（q=1 含 full_failure 0 事件）、test_9（q=0）。 | **两源一致且均实测**；R2-3「日志/投影资格、非成功、非推荐」语义跨源成立。 |

### 1.1 矩阵的总体解读（避免过度推断）

- **没有一项 M2 抽象被两源同时产生全部取值**（discovery 各态两源互补、detail 仅乐游、UNKNOWN 仅 SZSO）。这是**设计正确**的结果：M2 R2-2/§4.2 本就要求「发现完整性由各来源自身/适配层判定」，两源权威分页契约存在与否不同，因此取值分布天然不同。
- **「两源有相似代码」在「收尾尾段」上确实是同一抽象的实现**，但在 **discovery/detail/outcome 选择**上**不是**——相似的是控制流外形，不同的是语义。据此，§2 判定哪些可抽、哪些不可抽。
- **没有任何状态被两源「未触发却写成已验证」**：上文全部 `运行` 认定均来自冻结记录/独立审查报告的既有执行结果与代码断言，未夸大。

---

## 2. 共性与差异分析

### 2.1 真实重复（有维护成本 / 语义一致的）

| 重复段 | SZSO 位置 | 乐游位置 | 说明 |
|---|---|---|---|
| **State A/B/C 判定 + 收尾**（`terminated` 分支、`finish("full_failure",…)` vs `abort_close()`、close 失败分级） | run_szso.py:266-317 | run_leyou_shanghai.py:325-372 | 结构近同构；仅「A 的非零 page_errors 传参」与「A 失败前 events 是否已设」差异。**语义一致**。 |
| **append 诚实计数循环** | run_szso.py:256-259 | run_leyou_shanghai.py:309-313 | 相同。 |
| **rebuild 失败处理（返回 2、目标不动）** | run_szso.py:322-329 | run_leyou_shanghai.py:384-391 | 相同。 |
| **CLI 骨架（--audit-dir/--out/--today + `_parse_today` + `_args`）** | run_szso.py:164-185 | run_leyou_shanghai.py:238-263 | 相同外形。 |

> 这四段累计约 **150–200 行同构重复**，且**第二来源已经接入**——正好满足 M2 R2-4 的延迟抽取条件（「等第二个来源接入后再根据真实出现的重复代码决定」）。**存在真实、已可观测的重复证据**，不是臆想。

### 2.2 表面相似、实际语义不同（不得统一）

| 段 | SZSO 语义 | 乐游语义 | 统一风险 |
|---|---|---|---|
| **Discovery 状态判定** | 无权威分页契约 → 恒 UNKNOWN（Route A），不产 COMPLETE/PARTIAL/FAILED | 有权威 `data.pages` → 真 COMPLETE/PARTIAL/FAILED，UNKNOWN 不可达 | **若抽共享 discovery 分类器，必然让 SZSO 伪报或让乐游丢观察**。必须各入口本地。 |
| **`partial_failure` 产出** | 恒不产 | PARTIAL+事件 → `partial_failure` | outcome 选择必须来源侧，不能全局化。 |
| **Detail 状态** | 无 detail 阶段（NOT_APPLICABLE，甚至不打印） | 四态（Route X wrapper） | 必须只活在乐游侧；SZSO 无对应物。 |
| **离线注入机制** | `--offline` + `_load_offline(fixtures_dir)` 注入 `fetch_list`/`fetch_detail` | **无 `--offline`**；测试 monkeypatch 模块全局 `leyou.fetch_page`/`fetch_detail`（`discover_candidates` 无参数化注入缝） | 两源 seam 形态根本不同（szso 有参数化 fetcher，leyou 靠全局替换）。离线约定本就来源侧自取（M2-E），**不能统一**。 |
| **Event 构建失败隔离** | crawl 无逐条隔离，任一失败整体抛 | records_to_events 无逐条隔离，任一失败整体抛 | 两源**现状一致**（都无隔离→ full_failure）；但**第三来源 SZBO 有逐条隔离**（见 §4），故不可把「无隔离→full_failure」写死为全局规则——它只是当前两源的一种共性现实，不是永恒语义。 |

### 2.2 回答任务「特别检查」项

- **Discovery 状态判定是否由各来源自行负责？** **是，且已被两源证明必须如此**（§2.2 行 1）。M2 的「来源级状态位由适配层返回」方向正确，无需改。
- **Detail 四态是否具有稳定共同语义？** 是（M2 R2-5 口径在两源/设计/实现/测试一致），但**仅乐游有这一阶段**——它是「无 detail 阶段来源的 NOT_APPLICABLE + 有 detail 阶段来源的四态」这一稳定语义，不是所有来源都进四态。语义稳定，适用范围来源差异。
- **Event Construction 失败是否有必要统一抽象？** 有必要统一**映射规则**（构造失败→full_failure，追加 0，never partial_failure，R2-1——两源已验证），但**不得**把「无逐条隔离」当全局前提（SZBO 反例将出现）。统一的是「失败→outcome 的映射约定」，不是「隔离行为」。
- **Runtime 三状态收尾是否已形成稳定共享约束？** 是——两源收尾语义完全一致且覆盖最广，**这是唯一成熟到可抽取共享 helper 的部分**。
- **NDJSON 与 SQLite 操作是否应由 Runtime 入口显式组织？** 是，保持显式。两源都显式调用 start/append_event/finish/rebuild，且都复用冻结 `audit_log`/`sqlite_store`（无旁路）。M2 §3.2 的流程约定被两源原样遵循；不应抽成通用框架（R2-4 边界仍有效，只是从「不实现公共函数」演进为「可抽一个极窄 tail helper」）。

---

## 3. 冻结边界与工程约束

| 检查项 | 结论 | 证据 |
|---|---|---|
| **Event Schema 仍 Frozen V1.1（20 字段）** | ✅ 未改 | `models/event.py:2`「V1.1 frozen schema (20 fields)」；两个 impl/freeze 记录均声明未动 Event schema。 |
| **Frozen Core 7 文件** | ✅ 未改 | V13_FREEZE_MANIFEST 的 7 文件（models/event.py、pipeline/dedup、identity、event_diff、event_lifecycle、quality_flags、validate）；两 Runtime 均未列入修改清单。 |
| **M2 设计及冻结记录未被实质破坏** | ✅ 未破坏 | 两 Runtime freeze 记录、impl 报告均断言 M2 设计 SHA/冻结记录未改；本复核逐格验证 M2 语义（R2-1/2-2/2-3/2-5、三状态、query_eligible）在两源实现中均成立，无推翻。 |
| **M3-S1 与 M3-S2 冻结边界未互相扩大** | ✅ 未扩大 | M3-S1=仅 `run_szso.py` + `test_m3_szso_runtime_e2e.py`；M3-S2=仅 `run_leyou_shanghai.py` + `test_m3_leyou_runtime_e2e.py`。两者名相互排斥，未触及对方来源/设计。 |
| **未把单源特殊行为误写为全局 Runtime 规则** | ✅ 无 | 每源状态判定（Route A UNKNOWN / 乐游 COMPLETE）都锁在各自 Runtime 文件内；没有共享 discovery/detail/outcome 选择代码，故不存在「误写为全局」的载体。 |
| **（额外关注）SZSO 冻结后有无独立运行复核** | ⚠️**没有** | M3_S1 freeze：已 FROZEN 但**自标「等待独立复核」**；且 R2 将 State A 判定从 `handle.events_recorded==0 and crawled_events is None` 简化为 `crawled_events is None` 后**明确未重跑测试**。而乐游有独立 M3-S2-S3 只读复核（PASS_WITH_CONCERNS）。**这是两个来源验收流程的不对称**，见 §5.C1。 |

---

## 4. 第三个来源接入条件与推荐

### 4.1 候选评估（基于现有 adapter 代码只读）

| 候选 | Discovery 接口 | 分页/终止可观测 | 构建链可接入 | Detail 可选 | 最小 Runtime 入口 | 新增结构价值 |
|---|---|---|---|---|---|---|
| **SZBO**（`szbo.py`） | `discover(calendar_fetch,today)` 按 `_MONTH_HORIZON=10` 个月日历（szbo.py:212-251） | **有界、可证明的边界**（10 个月窗口）——比 SZSO 的「内吞 termination」更可观测；但窗口封顶 ⇒ 完整性为「horizon 触顶」=PARTIAL 类，非 COMPLETE，须诚实标注 | `crawl(calendar_fetch,sessions_fetch,prices_fetch,today)→List[Event]`（:418-）三 fetch 可注入，离线 seam 干净 | **是**：sessions+prices 为可选增强链（可 Discovery-only 恒 UNKNOWN，也可带价 → ticket_status=ON_SALE + 真实票价） | 镜像 run_szso/lerou 骨架；**不改 Frozen Core / M2**；15 测试 + 44 真实 fixture + 历史真实价 | **最高**：`crawl` 的逐会话 `except SzboError: continue`（szbo.py:435）是**唯一天然部分失败隔离**——触发 M2 §6-7b 目标态（PARTIAL_FAILURE 语义），这是两已接线源都未触达的新维度 |
| **SZDJY**（`szdjy.py`） | 单列表 HTML→逐 detail；无分页 | 弱（单页列表，`crawl` 无逐条隔离，任一失败整体抛） | 可接入 | 无（ticket_status 恒 UNKNOWN） | 最小 | 低（与 SZSO 同 SSR-HTML crawl 形态，且非古典门 0 产出，价值有限） |
| **Xinghai**（`xinghai.py`） | `discover(payload)` 单 flat JSON `getHotProgramList`；无分页 | 弱（单一列表，无分页可观测） | 可接入但**多段链式**（discovery→detail→schedule→sessions 多次网络调） | 是（session/price 链可选） | 骨架可镜像但**构建 Event 需多次 fetch 组合**，Runtime 编排明显更复杂 | 中（结构独特但复杂，Observability 弱） |
| **GSO**（`gso.py`） | `discover(fetch)` 固定 4 个 `SEASON_PATHS` 季页；无分页 | 弱（固定页集，无终止可观测边界） | `crawl_season` 双 fetch 可接入 | 无（program=None 保 dedup） | 最小 | **低**（与 SZSO 结构几乎同构：SSR-HTML + 固定枚举 + 逐场 detail）——接入它近乎重复 SZSO 路径，验证增量最小 |

### 4.2 推荐：SZBO——理由

在全部 §4.1 标准上，**SZBO 是唯一能带来真正新抽象验证的来源**：

1. **触达新语义维度（最有力）**：SZBO `crawl` 逐会场的 `except SzboError: continue` 是三个已考察来源中**唯一**「部分失败被自然保留」的实现。接入它能让 Runtime 首次面对并设计「部分 collection 失败」的 outcome 映射——这是 SZSO（吞→整体/UNKNOWN）与乐游（整体→full_failure）都未覆盖的 M2 目标态（§6-7b），能实证「partial_failure 是否该/何时该为逐条隔离产出」这一 M2 留下的开放设计点。
2. **Detail 增强为「可选、结构不同」**：sessions+prices 增强链体现「同一来源 Discovery-only 与增强态并存」——与乐游的桥不同（HTML/ASMX 双段 + 独立价格表），却再一次验证「detail 增强可选、不以 detail 定 outcome」的 M2 语义（§6-6a/b）。
3. **离线 seam 完整**：三 fetcher 全部参数化可注入，fixture 已含多份真实 cal/sessions/prices（如 `sessions_24255_wangwensheng_piano.json`、`prices_*`），可离线构造 Discovery-only / 增强 / 中途会话失败的多种运行。
4. **不破坏冻结边界**：仅需新增 `scripts/run_szbo.py` + 独立 E2E 测试，镜像现有骨架；`szbo.py`、`audit_log`、`sqlite_store`、Event schema、Frozen Core、M2 设计均无需改——除非 S3 阶段经设计评审后确需对 `szbo.py` 做最小只读诊断（可选项，非必须）。
5. **可观测性优于 SZSO**：`_MONTH_HORIZON` 是程序化可证的边界，Runtime 可诚实报 `discovery=PARTIAL`（horizon 触顶）而**不**退回 UNKNOWN——补上仅乐游有、SZSO 缺的「可见的部分发现」路径，且是 HTML 源侧的，结构上再覆盖一次。

**需要为 SZBO 预先设计的新 open question（非阻断，属 S3 设计评审内容）**：
- **horizon-PARTIAL 是否产出 `partial_failure`**：SZBO 的 10 个月窗口封顶是「cap_reached」类（M2 R2-2 → PARTIAL），与乐游 max_pages 截断同源语义 ⇒ 倾向跟随乐游：窗口触顶且 events>0 → `partial_failure`（有 run_meta、query_eligible=1）；这会第一次在 HTML 源上使用 `partial_failure`。
- **逐条会话失败如何映射 outcome**：SZBO 会「跳过失败场次、保留成功场次」，这既不是乐游的「整体 full_failure」，也不是「发现不完整 partial_failure」——需在 S3 设计里明确是新增 `event_build=PARTIAL_FAILURE`（来源已保留部分成功 → 目标态 §6-7b）还是保持最小映射。这是 S3 的核心设计任务，**不影响本阶段 Go**。

### 4.3 是否迫使改 Frozen Core 或 M2 冻结设计

**否。** SZBO 接入不需要改 Event schema / Frozen Core / `audit_log` / `sqlite_store`；M2 的映射规则（R2-1/2-2/2-5）已能容纳 SZBO 的各态（discovery 用 PARTIAL 类、detail 用 DISCOVERY_ONLY/增强、构造失败用 full_failure 或目标 PARTIAL_FAILURE）。唯一需要的是 S3 阶段对「逐条隔离→outcome」的设计补充，而 M2 §6-7b 已预留该目标语义，届时只需在 S3 设计/冻结记录里把这条开放路径落地，无需回改 M2。

---

## 5. 已知问题及其影响

### C1 —【必须，流程一致性】SZSO 冻结后无正式独立运行复核（新建发现）
- **证据**：`M3_S1_SZSO_RUNTIME_FREEZE_RECORD.md` 结论「FROZEN，等待独立复核」；其 §2 明确「M3-S1-R2 仅将 State A 判定简化…… **R2 未重新运行测试**，以下结果不得被表述为 R2 之后重新执行」。而乐游有独立 `M3_S2_S3_LEYOU_RUNTIME_INDEPENDENT_REVIEW.md`（PASS_WITH_CONCERNS）。
- **影响**：SZSO 的 Runtime 实现（尤其 R2 改动后的 State A 分支）未经过任何独立只读门槛；`run_szso.py` State A 简化（`crawled_events is None`）虽被 T9b 覆盖，但 R2 后未作独立验收/未重跑全量。这是两源验收流程不对称，**是叠加第三来源前最应补的一项**。
- **建议（非重构）**：对 `run_szso.py` + `test_m3_szso_runtime_e2e.py` 做一次对齐 M3-S2-S3 口径的独立只读复核，补一份 PASS/Concerns 记录。这是只读评审，不要求该阶段改任何代码。

### C2 —【非阻断，已记录】乐游 UNKNOWN-不可达 与 在线 page-1 二次请求
- **证据**：乐游冻结 §4-1（`_discover` 读契约 `fetch_page(1)` + `discover_candidates` 内部再 `fetch_page(1)` → 在线序列 [1,1]）、§4-3（UNKNOWN 实现不可达）。
- **影响**：在线模式多一次 page-1 请求（正确性无碍，COMPLETE 仍来自真实遍历）；UNKNOWN 列为设计可发射态但实现不产（文档/实现轻微不一致）。
- **建议**：随冻结保留即可，不阻断；若后续做 S2.5 或第三来源时顺带消除，属可选项。

### C3 —【非阻断，已记录】纯 build_event 失败未被独立 E2E 直接命中（两源）
- **证据**：SZSO T9b 触发点是详情抓取（collection）失败；乐游 test_8 触发点在 `discover_candidates->_record_to_candidates`（乐游冻结 §4-2）。两源的「纯 Event 构建失败」分支都因来源函数防御性强、自然难触发而未被独立瞄准。
- **影响**：R2-1「构造失败→full_failure」的**映射**被验证，但「纯构造失败」的**触发**路径未单独锁定。非阻断（同一 except 分支语义成立）。
- **建议**：可在第三来源（SZBO，构造发生在 `build_events`/`build_event_from_concert`）或后续补一处独立断言；不强制。

---

## 6. 明确判断

### 6.1 是否需要修改 M2 设计？**否。**
两源接入后，M2 全部冻结语义（audit 四元组、三状态收尾、来源级状态位、R2-1/2-2/2-5、query_eligible、离线自取、多源隔离）均成立且被两源分别实测。唯一的「待定项」是 M2 NEEDS_DECISION-9（`RunOutcome.query_eligible` 读库来源）两源都绕开——但那是「未落地」而非「设计被违反」，属流程未决，不进 M2 改成「必须」也不该删。**结论：M2 无需修改。**

### 6.2 是否需要共享 Runtime helper？**是，且有条件——仅一个窄「审计收尾尾段」helper。**
- **判断依据**：M2 R2-4 的延迟条件（接完第二个来源看真实重复）**现已满足**，且 §2.1 给出 150–200 行真实同构重复（append 循环 + State A/B/C + rebuild 回滚 + CLI 骨架）。
- **范围硬边界**：共享 helper **只含**「audit 收尾尾段」——即 start 之后到 rebuild 的 append/收尾/回滚 + `query_eligible` 读库（可选），参数化 outcome 选择、discovery、detail。**绝不含** discovery 判定、detail 态、outcome 选择（§2.2 四行已证这些必须来源侧本地）。
- **时机**：**随第三来源（SZBO）接入时一并抽**，而不是现在单独抽——因为第三个来源会再次暴露 SZSO 的「discovery=PARTIAL（horizon）」与乐游「PARTIAL+events」的 outcome 差异，届时抽取的边界（哪些参数化、哪些本地）才有足够证据固定。**现在（两源）抽取会过早固化 outcome 选择边界。**
- **禁止**：不得据此扩展到「通用 run_source 框架 / 插件系统 / 调度器 / 配置中心」——任务约束明确不做这些，且两源的 discovery/detail/离线 seam 差异决定了「通用框架」在语义上就是错的。

### 6.3 第三个来源是否具备接入条件？**是。**
- Discovery 接口明确（有界月历）；终止边界可观测（`_MONTH_HORIZON`）；RawCandidate/Event 构建链可接入（三 fetch seam）；detail 增强可选；可通过最小新增 Runtime 入口（镜像现骨架）完成；不迫使改 Frozen Core 或 M2 设计。唯一需预先设计的点是「逐条部分失败隔离 → outcome 映射」（§4.2 open question），这恰是 M3 阶段该解决的问题，不是阻断。

---

## 7. 最终结论（回答核心问题）

| 问题 | 结论 |
|---|---|
| **当前 M3 架构是否成立？** | **成立（PASS_WITH_CONCERNS）**。M2 的「薄外层适配 + 来源级状态位 + 三状态收尾 + 复用冻结 audit/sqlite」被两个结构不同的来源实际验证；无过度抽象、无冻结边界破坏、无单源语义误写为全局规则。 |
| **是否应该开始第三来源？** | **是，有条件地**。两源已满足「用第二个来源验证共性」的目的；第三来源的接入价值在验证「逐条部分失败隔离 + 可选增强」这一新维度。**但应先补 C1（SZSO 独立复核）**，使两源验收流程对称后再叠加。 |
| **如果开始，推荐哪个来源，为什么？** | **SZBO**——唯一自带逐条部分失败隔离 + 可选 sessions/prices 增强链的已接线来源，能首次触达 M2 §6-7b 目标态（PARTIAL_FAILURE）并第二次在 HTML 源上验证「可见部分发现」，验证增量最大；离线 seam 与 fixture 齐备，不破冻结边界。 |
| **是否需要先解决已有 Concern？** | **C1 必须**（SZSO 独立复核补流程对称，只读评审、不改代码）。**C2/C3 非阻断**，随冻结保留即可，不阻塞第三来源。 |

**整体 Go/No-Go 判定：带条件的 Go。**
- 对「M3 架构本阶段完成度」：**Go**（架构成立，冻结边界完好）。
- 对「立即开始第三来源实施」：**有条件 Go**——需按 §8 先完成 C1（SZSO 独立只读复核）与 SZBO 的 S0 只读调查 + 逐条隔离 outcome 设计，随后再进入实施。本任务不自行启动任何第三来源开发。

---

## 8. 推荐的最小下一步任务及其边界

> 仅为推荐，供负责人裁决；本任务不含任何实施。

1. **（只读，建议先做）SZSO Runtime 独立复核**：对齐 M3-S2-S3 口径，对 `scripts/run_szso.py` + `test_m3_szso_runtime_e2e.py` 做一次独立只读验收（重点：M3-S1-R2 简化后的 State A 分支、Route A discovery=UNKNOWN 纪律），产出 PASS/Concerns 记录，补平两源验收流程不对称（C1）。
2. **（只读，S3 准备）SZBO 接入调查与设计**：S0 只读确认 `szbo.crawl` 的逐条 `except SzboError: continue` 语义、`_MONTH_HORIZON` 边界、sessions/prices 可选链；设计：
   - horizon 触顶 → `discovery=PARTIAL`（cap_reached）及其 outcome（随不随乐游取 `partial_failure`）；
   - 「逐条会话失败保留成功场次」是新增 `event_build=PARTIAL_FAILURE`（目标态 §6-7b）还是保持最小映射；
   - 是否需对 `szbo.py` 做最小只读诊断（可选，非必须）。
3. **（新增）SZBO Runtime 最小接入**：新增 `scripts/run_szbo.py` + 独立 E2E 测试，镜像现有骨架；在抽共享「审计收尾尾段」helper 的时点（见下）一并落。
4. **（可选，随 3 一并）抽取窄 helper**：把 §2.1 四段同构重复抽成一个只含 audit 收尾尾段的共享函数，由 SZSO/乐游/SZBO 三入口复用；discovery/detail/outcome 选择保持各入口本地。若负责人认为「两源重复尚可承受」，也可再推迟到第三源后评估——本报告认为第三源是抽取的合适时机。

**边界（严格遵守）**：不实施通用 run_source 框架 / 插件系统 / 调度器 / 配置中心；不改 Event schema、Frozen Core、`audit_log.py`、`sqlite_store.py`、M2 设计及所有既有冻结记录；不建 NDJSON/SQLite 存档；不做真实网络采集；不在本任务内启动第三来源实施。

---

## 9. 复核依据与文件偏差说明

- **报告文件名与实际工程偏差**：任务所列 `M3_S0_*` SZSO 准备阶段报告实际存在为 `M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md`（任务书）+ `M3_S0_R1_REVIEW_EVIDENCE.md`（设计期独立证据补充，含对 Route A 的外部可观测性对抗核验）。此外存在尚未被任务列出的 `M3_S2_S0_LEYOU_RUNTIME_READONLY_INVESTIGATION.md`（乐游只读调查，S1 的基线）。均已按实际存在证据复核。
- **复核采用的一手证据**：`run_szso.py` / `run_leyou_shanghai.py` 全文；两 E2E 测试全文（SZSO 11 / 乐游 10 个测试函数）；`M2_MULTI_SOURCE_RUNTIME_DESIGN.md`；三份冻结记录（M2 / S1 / S2）；`M3_S0_SZSO_RUNTIME_E2E_PREPARATION.md`；`M3_S0_R1_REVIEW_EVIDENCE.md`；`M3_S2_S0/S1/S2/S3` 四份乐游文档；`M1_MULTI_SOURCE_RUNTIME_ADAPTABILITY_READONLY.md`；`V13_FREEZE_MANIFEST.md`（Frozen Core 7 文件）；`models/event.py`（V1.1 20 字段）；候选来源 `szbo.py`/`szdjy.py`/`xinghai.py`/`gso.py` discover/crawl 接口。
- **关键代码证据行号**：`szso.py:815-836`（三类终止内吞）、`szso.py:819-823`（`except SZSOError/if not rows: break`）、`szso.py:839-853`（crawl 无逐条隔离）、`leyou_shanghai.py:333-337`（bridge 异常吞）、`leyou_shanghai.py:338-349`（build 无逐条隔离）、`leyou_shanghai.py:401-412`（权威 data.pages 翻页）、`leyou_shanghai.py:237`（`_record_to_candidates` 写 raw_page_content）、`szbo.py:212-251`（`_MONTH_HORIZON=10` 月历发现）、`szbo.py:435`（逐会话 `except SzboError: continue` 部分隔离）。

**合规声明：** 本任务全程只读；未修改任何生产代码 / 测试 / fixture / 配置 / 数据库 / 设计文档 / 冻结记录 / Event schema / Frozen Core；未访问网络；未执行真实采集 / Runtime；未创建或重建 NDJSON / SQLite；未新增测试；未做 SHA-256 / 哈希 / 字节数 / 行数核验。本报告为唯一新增文件。
