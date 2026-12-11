# M3-S2-S3 — 乐游上海 Runtime 独立只读验收审查

**任务：** M3-S2-S3 — 对 M3-S2-S2 乐游上海 Runtime 实施做独立只读审查，判定是否符合 M2 冻结设计及 M3-S2-S1 R1 设计。
**日期：** 2026-11-14
**工程根（规范绝对路径）：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler`（代码根含 `chordin_event_crawler`）
**审查对象（只读，未修改）：** `scripts/run_leyou_shanghai.py`、`tests/test_m3_leyou_runtime_e2e.py`、`M3_S2_S1_LEYOU_RUNTIME_INTEGRATION_DESIGN.md`、`M3_S2_S2_LEYOU_RUNTIME_IMPLEMENTATION_REPORT.md`
**基线：** `M2_MULTI_SOURCE_RUNTIME_DESIGN.md`、`M3_S2_S1`、`scripts/run_szso.py`、`tests/test_m3_szso_runtime_e2e.py`

**最终状态：`PASS_WITH_CONCERNS`**

> 只读审查：未修改任何文件；未访问网络；未创建/覆盖持久化 NDJSON/SQLite（仅 pytest 临时目录）；未计算 SHA-256。若干代码行为经只读 `Read` + 临时目录运行现有实现核验（不产生持久产物）。

---

## 1. 总体结论

M3-S2-S2 实现**符合 M2 冻结设计与 M3-S2-S1 R1 设计**。所有 10 个 E2E 场景均经 `run_leyou_shanghai.main()`（唯一 Runtime 入口）驱动真实 `discover_candidates()` 分页循环，三状态收尾、detail 四态、full_failure 语义均正确落地；`records_to_events`、`audit_log`、`sqlite_store`、`sources/leyou_shanghai` 及 M2/M3-S1 冻结文件**未修改**，无越界或逐条隔离。

存在 **4 项非阻断关注点**（详见 §3），均不影响正确性与安全、不违背冻结语义，但建议记录并择机改进。**满足正式冻结条件**，不需要强制最小修正。

实测数据（只读重跑，临时目录）：新增 E2E 10 passed；乐游相关 56 passed（`test_m3_leyou_runtime_e2e` + adapter/detail/lifecycle/r2）；完整 pytest 1255 passed / 1 skipped。

---

## 2. 六项核心审查结果

### 1. Discovery 与原始记录恢复 — 通过

- **一致性与保真**：`_records_from_candidates`（run_leyou_shanghai.py:173-191）从每个候选的 `raw_page_content` 反序列化原始 record。按候选顺序保留首个出现的唯一记录 → 保留**页序、唯一记录数、原始字段**。`raw_page_content` 由 `_record_to_candidates` 写入 `json.dumps(record, ensure_ascii=False, sort_keys=True)`（leyou_shanghai.py:237）——key 排序不影响 `records_to_events` / bridge 的 `.get()` 键访问，行为无损。
- **重复项处理**：多日期记录拆出多个候选、`raw_page_content` 相同，`_records_from_candidates` 以 `raw` 字符串去重（实测：2 候选同一 `raw_page_content`，恢复为 1 记录）——对 `records_to_events` 而言这是正确的（同一原始记录不应建两次事件），非丢失。无过滤、无重复追加。
- **二次请求**：恢复不发起网络（只读候选字段）；`discover_candidates` 是唯一翻页主链。
- **在线/离线同一主链**：`main()` 在线、离线都经 `_discover` → `discover_candidates`；离线只是测试把 `leyou.fetch_page`/`fetch_detail` monkeypatch 为 fixture 源。唯一差别是输入 seam。✅

### 2. Discovery 状态映射 — 通过（含 COMPLETE+零输出）

- **COMPLETE**：`discover_candidates` 跑满权威 `data.pages` 且无异常、未触 `max_pages`（run_leyou_shanghai.py:220-226）→ 由**真实遍历权威范围**证明，非照抄 fixture/MANIFEST。✅（满足 R2-2 纪律）
- **PARTIAL**：`declared_pages > max_pages`（:212, :221）→ cap_reached。✅
- **FAILED**：`_discover` 捕获 `LeyouShanghaiError` 抛 `DiscoveryFailed` → State A `full_failure`（:208-218, :325-343）。✅
- **UNKNOWN**：设计列为可发射状态，但**实现实际不可达**（见 §3-3）——不误判、但也不产生。
- **COMPLETE + 零输出**：空档案正常结束 → `COMPLETE`，`ok_zero`；main:318-321 对 COMPLETE+events==0 判 `ok_zero`。（本实现未单独以 E2E 断言空档案 `ok_zero`，但分支逻辑存在且与 M2 §6-2 一致。）✅
- **未将 UNKNOWN 错判为 COMPLETE**：COMPLETE 只由「翻满 + 无异常」触发，正确。✅

### 3. Detail Enrichment 四态 — 通过

- `_detail_status`（:146-158）严格映射 R2-5：
  - `DISCOVERY_ONLY`：bridge 未注入（:148）。
  - `UNKNOWN`：注入但 `calls==0` 或全部 `no_supplement` 且无失败（:150, :158）。
  - `FULL`：`successes==calls>0`（:156）。
  - `DEGRADED`：`failures>0` 或 `successes>0 and no_supplement>0`（:152-155）。
- **有效时间命中实际日期**：`_has_valid_supplement`（:105-118）用 `parse_date_timer(record["dateTimer"])` 取实际日期集，`info.time_map` 必须与之相交才计时间补充——与 `_enrich_candidate` 的 `time_map.get(date_text)` 命中逻辑一致（leyou:296-301）。
- **价格填补缺失**：`info.price and not record.get("price")`（:117）——Discovery 记录无价时才算。
- **`DetailInfo` 非空≠有效**：`:113-114` info None 即 False；非 None 但时间不命中/无补价也 False（落到 `no_supplement`）。✅
- **无补充≠请求失败**：`no_supplement` 与 `failures` 分开计数（:134-142）；全无补充且无失败 → `UNKNOWN` 而非 `DEGRADED`。✅
- **detail 状态不决定 Runtime 成败**：outcome 只由事件数+discovery 决定（:318-321），detail 仅诊断打印。✅

### 4. Event Construction — 通过

- **`records_to_events` 未修改**（mtime 2026-09-17，未触及）。
- **整批构建异常 → full_failure（追加 0）**：`records_to_events` 抛异常 → main `except Exception` 且 `events is None` → `finish("full_failure", 0, ...)`，`events_emitted=0`（:345-362）。观察：构建异常向上传播，`events` 赋值不完成 → 无部分 Event 可 append。✅（R2-1）
- **未追加内部部分 Event**：异常路径在 append 之前（`events is None` 分支），绝不 append。✅
- **未引入逐条隔离**：未修改来源、未加 per-record try/except。✅
- **`partial_failure` 仅用于 discovery=PARTIAL+事件**（:318-319）；构建失败绝不产生 `partial_failure`。✅
- ⚠️ 场景 8 的触发点实际在 `discover_candidates` 内部的 `_record_to_candidates`（见 §3-2）——Runtime 分支正确，但严格说不是「纯 `records_to_events` 构建失败」的独立 E2E。

### 5. Runtime 收尾 — 通过

- `audit_log.start` 先落 header+fsync（:283-292）；`finish`/`abort_close` 语义保留（未改 audit_log）。
- **append_event 失败 → abort_close**：main `except Exception` 且 `events is not None` → `abort_close()`（:363-372），绝不 finish → replay=incomplete → query_eligible=0。E2E 场景 9 验证（obs 保留 1、events 投影 0）。✅
- **rebuild 失败不回溯**：rebuild 独立 try/except，报错返回 2，不重写已 finish 的 NDJSON（:384-391）。✅
- **query_eligible ≠ 运行成功**：仅在 run_meta complete + 无 corruption 时为 1；scenario 3/8（full_failure 有 run_meta）query_eligible=1 但 0 事件投影——与 M2 §4.3 一致。✅
- **不从 SQLite 聚合推断单次运行**：状态以 outcome + discovery/detail/event_build 打印为准，SQLite 计数仅投影证据。✅

### 6. 测试充分性 — 通过（含 1 项轻微提示）

- 10 个场景全部经 `runtime.main()`（Runtime 入口），非仅调辅助函数；monkeypatch 只换网络 seam，`discover_candidates` 真实翻页循环被驱动。
- **持久化验证**：场景 1（obs/events=2、query_eligible=1）、3（0 obs）、6（event_json.start_time/price 实际落地）、8（0 obs）、9（obs 1/events 0）、10（三表确定性）都断言 NDJSON/SQLite 结果，非仅状态 stdout。✅
- 轻微提示：detail 状态场景 4/5/7 只断言 stdout 状态，未在同一测试断言 NDJSON 事件数（持久化由 1/6/10 覆盖，且 detail 是诊断非持久字段，可接受）。

---

## 3. 发现的问题及实际影响（均非阻断、不影响正确性与安全）

| # | 问题 | 证据 | 实际影响 / 建议 |
|---|---|---|---|
| 1 | **在线路径二次抓 page 1**：`_discover` 用 `fetch_page(current=1)` 读权威 `data.pages`（:204），随后 `discover_candidates` 内部又 fetch page 1。实测 currents=[1,1]。 | 只读探针 | 在线模式每次运行多 1 次 page-1 请求；离线无害。与设计「单遍」意图略有出入。**非正确性缺陷**（COMPLETE 仍来自真实遍历）。建议：或在 `_discover` 内首读契约存结果供后续使用、或接受该开销并记录；不阻断。 |
| 2 | **场景 8 失败触发点在 `discover_candidates`**（`_record_to_candidates` 的 `json.dumps` 抛 TypeError）而非 `records_to_events` 本身。 | 只读探针：set 值记录 → `discover_candidates` 抛 TypeError | Runtime 仍正确映射 full_failure + 0 追加（同一 `except Exception` 分支），R2-1 语义成立。但「纯 `records_to_events` 构建失败」未被独立 E2E 直接瞄准（该函数防御性强，自然难触发）。**轻微测试覆盖说明**，不阻断冻结。 |
| 3 | **`discovery=UNKNOWN` 实际不可达**：`_discover` 仅返回 COMPLETE/PARTIAL 或抛（FAILED）；`main` 默认 `discovery="UNKNOWN"` 总被覆盖。 | 代码走查 | 因 leyou 有权威 `data.pages`，成功遍历必可判 COMPLETE/PARTIAL，UNKNOWN 合理不可达。设计§2.6 把它列为可发射状态，实现不产生——**文档与实际的不一致（轻微）**：可在实施报告补充说明，或接受。不阻断。 |
| 4 | **detail 场景 4/5/7 未断言 NDJSON/SQLite**；`EVENT_BUILD` 在失败路径不打印（仅 TERMINATION）。 | 测试走查 | 持久化已由 1/6/10 覆盖；detail 为诊断非持久字段。可接受，属测试详略取舍，非缺陷。 |

**判断：无需强制最小修正。** 问题 1-3 均为优化/文档/测试详略级别，未造成错误状态、未违背任何冻结语义，~不影响数据正确性与安全投用。

---

## 4. 是否需要最小修正

**否（不强制）。** 若负责人希望更严谨，可选的**非阻断**跟进（不在本次审查范围内强制，也不阻塞冻结）：
- 消除在线二次 page-1 请求（问题 1）；
- 为「纯 `records_to_events` 失败」补一个独立断言（问题 2）；
- 在实施报告补充「UNKNOWN 在 leyou 场景合理不可达」说明（问题 3）。

以上均为可选项，**不构成 NEEDS_REVISION**。

---

## 5. 是否满足正式冻结条件

**满足。** 依据：
- 实现与 M2 冻结设计及 M3-S2-S1 R1 设计一致（状态机、三状态收尾、detail 四态、query_eligible、full_failure 语义）。
- 仅新增 2 个文件；`sources/leyou_shanghai.py`、`run_szso.py`、`run_szyyt.py`、`audit_log.py`、`sqlite_store.py`、Event Schema / Frozen Core 均未修改（mtime 核验）。
- 未新增通用框架、未引入逐条隔离、未做真实采集、未算哈希。
- 测试：10 E2E passed；乐游相关 56 passed；完整 1255 passed / 1 skipped。

**结论：`PASS_WITH_CONCERNS`** —— 可进入冻结流程；§3 的关注点作为非阻断记录随冻结保存，不阻塞。

---

## 6. 交付信息

- **报告完整路径：** `C:\Users\98593\Documents\Chordins\chordin_event_crawler\M3_S2_S3_LEYOU_RUNTIME_INDEPENDENT_REVIEW.md`
- **最终状态：** **`PASS_WITH_CONCERNS`**
- **只读合规声明：** 本阶段仅新增本审查报告；未修改任何代码/测试/fixture/设计/冻结记录；未访问网络；未执行真实采集；未创建/覆盖持久化 NDJSON/SQLite（仅 pytest 临时目录）；未计算 SHA-256。审查后停止，未自行动手修改代码或冻结。
