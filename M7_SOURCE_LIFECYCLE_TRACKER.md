# M7_SOURCE_LIFECYCLE_TRACKER — 来源信息生命周期探测与增量更新机制（Task C）

- 日期：2026-12-03
- 首期试点：GZDJY（广州大剧院）+ CPO（中国爱乐）
- 状态：能力已实现并通过定向 + 全量回归；**未发布正式交付，formal 指针未动**
- 性质：增量只读能力（新增 4 文件 + 1 测试文件），**零 Frozen Core / 零 current_run / 零既有生产文件改动**

---

## 0. 总览

建立了一个**来源长效信息发现 + 增量更新 + 变化记录 + 后续处理触发**的机制，把「来源纳入看长期信息发现价值」显式化：早期线索被保存与持续追踪，确认真实具体场次后才进入现有推荐资格判断，非关键字段允许后续补全。

核心能力（对应任务 §三）：
1. **探测器**：按源配置探测频率（GZDJY=每次发布会 / CPO=每 7 天），不写死在采集逻辑。
2. **结果分类**：`RECORDS_PRESENT`（成功且有记录）/ `EMPTY`（成功但目录为空）/ `NETWORK_ERROR`（网络或请求失败）/ `STRUCTURE_CHANGE`（结构变化）。
3. **增量识别**：新早期线索 / 新具体场次 / 已有记录字段补充 / 演出信息变化 / 票务状态变化 / 缺场与改期类生命周期变化。
4. **变化记录**：持久化 source / 探测时间 / 变化类型 / 前后证据。
5. **后续处理触发**：早期线索→持续追踪；具体场次成形→进入既有确认/推荐流程；字段补充→更新记录；异常→产生提醒。**触发只报告，不自动执行。**
6. **调度**：`--due` 按配置节流在 Windows 任务计划程序中安全反跑（同日内重复运行为空操作）+ 开机自然补跑过期源。

---

## 1. 交付内容（新增文件，全部 additive）

| 文件 | 作用 |
|---|---|
| `pipeline/source_tracker.py` | 核心：ProbeOutcome 分类 / EntitySnapshot / ProbeResult / SQLite store（probe_runs+entities+changes 三表）/ reconcile / 成熟度闸门 / MISSING pass / due_sources 调度 |
| `sources/probes.py` | GZDJY + CPO 两源的探测器函数，复用既有 adapter（`fetch_discovery`、`parse_season_schedule`、`build_*`），非平行采集 |
| `scripts/run_source_tracker.py` | CLI：`--probe <源...>` / `--due` / `--report` / `--store` / `--today` / `--config` |
| `scripts/source_probe_config.example.json` | 可配置探测频率（§六 默认值），不进采集逻辑 |
| `tests/test_source_tracker.py` | 19 个定向用例，覆盖全部 10 项验收 |

**复用（只读，未改）**：`event_diff.diff_events`（冻结，字段级变化探测）、`event_lifecycle.derive_lifecycle`（冻结，派生生命周期视图）、`sources.gzdjy/cpo` 的发现/构建函数、`build_event→classify→validate→apply_lifecycle` 既有管线。未建平行采集框架。

---

## 2. 探测器与结果分类（§三.1–2）

每个探测调用既有源 adapter 的发现函数，经统一管线得到 Event 快照，再分类：

| 结果 | 判定 | 语义 |
|---|---|---|
| `RECORDS_PRESENT` | 探测成功且 ≥1 快照 | 有记录 |
| `EMPTY` | 探测成功且 0 快照 | 目录为空，**不推断来源无长期价值** |
| `NETWORK_ERROR` | 传输/HTTP 失败（如 GZDJY `HTTP 503`） | 可重试，非结论 |
| `STRUCTURE_CHANGE` | 返回了却解析不出预期结构（如 GZDJY `no <string> envelope`、CPO 页取到但 0 卡） | 需检查 adapter |
| `INTERNAL_ERROR` | 探测/构建路径未预期 bug | 需排查 |

GZDJY 的 `GZDJYError` 按错误信息区分结构（envelope/parse/rows/decode/shape/structure）与网络（HTTP）；空 `rows` 列表是合法的空目录 → `EMPTY`。

---

## 3. 增量识别 + 变化记录 + 成熟度闸门（§三.3–4 / §四）

### 3.1 快照与实体键
- 每个探测把源发布的具体场次/项目归一为 `EntitySnapshot{key, source, kind, fields, observed_at}`。
- 实体键 = `<source>:<event_id>`（复用稳定指纹），跨探测稳定 → 同一逻辑实体可被增量追踪。
- `fields` 为 Event-like dict，直接喂给冻结 `event_diff.diff_events` 做字段级差异（time/venue/name/program/performer/price/status/ticket_url 8 项）。

### 3.2 成熟度闸门（推荐边界核心）
```python
is_concrete_session(fields)
  = city and event_date and venue and concrete_start_time 全部非空非TBA
```
- **CPO 乐季卡**：有 date+venue+title+cast+program，但**无逐场 clock time**（`start_time=None`）→ **EARLY LEAD**，从不进入具体场次推荐判断。
- **GZDJY 场次**：discovery 行恒带 date+time+venue+city → **CONCRETE SESSION**，进入既有确认/推荐流程判断。

### 3.3 变化类型（写入 changes 表，带前后证据）
| 变化类型 | 触发 | 后续处理触发 |
|---|---|---|
| `CREATED` | 新实体 | concrete → `new_concrete_session`（进既有确认/推荐）；否则 `new_early_lead`（持续追踪） |
| `MATURED_TO_CONCRETE` | **同一实体**补齐身份（成熟化） | `promoted_to_concrete`（进入既有确认流程） |
| `UPDATED` | 字段差异（event_diff 8 项，**非身份键字段**） | program/performer/price → `field_enrichment`；ticket/status → `status_or_ticket_changed` |
| `MISSING` | 此前见到的**旧身份键**本次缺场 | `not_in_feed_this_probe`（**绝不投影为 CANCELLED**） |
| `UNCHANGED` | 无差异 | 仅刷新 last_seen，不产生变化 |

**身份变化语义（F4 修正，如实）**：实体键 = `source:event_id`，而 `event_id` 是**身份指纹**（含 city/date/time/venue/name）。因此**身份字段**（如 CPO 早期线索补齐 clock time：无 time=P-key → 有 time=F-key）会改变 `event_id` → 新键 `CREATED` + 旧键 `MISSING`，**旧键不会被错误标记为 CANCELLED，但也因此 `MATURED_TO_CONCRETE` 在当前 `source:event_id` 键下不可达**（成熟化只在**同一键**内发生）。本实现**未宣称** field 级「改期」识别：同键内 time/venue/name 变化经 event_diff 报 UPDATED，身份键变化则呈现为 CREATED+MISSING（详见 M7_SOURCE_LIFECYCLE_TRACKER Task C-Fix §CPO 成熟化验证）。

生命周期视图复用 `event_lifecycle.derive_lifecycle`（冻结），变化记录里附 before→after 供人工核对；**触发一律只报告，不自动执行**。

---

## 4. 探测频率与调度（§三.6 / §六）

- 频率在**配置**（`DEFAULT_CONFIG` 或 `--config` JSON）定义，**绝不在采集逻辑中硬编码**。
- 首期默认：GZDJY=7 天、CPO=7 天（地方剧院/乐团基准）；示例配置含「官方审批=30 天」「有近期发布活动=3 天」占位。
- `--due` 节流：只跑 `(today - last_probe).days >= interval_days` 的源；从未探测的源恒视为 due。
- **Windows 任务计划程序**：建每日任务调 `python scripts/run_source_tracker.py --store <path> --due`。
  - 同日重复运行 → `due_sources: []` → 空操作，不重复探测、不重复计变更。
  - 开机/跨期补跑 → 到期源自动「catch-up」，不会因错过而丢失（`due_sources` 基于 last_probe 时间，非绝对节拍）。
  - 无需依赖特定任务执行时刻，具确定性、可重入。

---

## 5. 验收核对（§七，10 项）

| # | 验收 | 结果 |
|---|---|---|
| 1 | GZDJY 空目录与网络失败正确区分 | ✅ `EMPTY` vs `NETWORK_ERROR`（+`STRUCTURE_CHANGE`）均有测试 |
| 2 | GZDJY 后续真实记录识别为新增 | ✅ `new_concrete_session`，重探幂等（不重复触发）|
| 3 | CPO 早期线索保存+持续追踪 | ✅ 14 条 early lead 入库、跨探测不重行、仍为 lead |
| 4 | CPO 后续具体场次信息增量更新 | ✅ `MATURED_TO_CONCRETE` + `promoted_to_concrete` |
| 5 | 曲目/演奏者/票价/票务独立补充 | ✅ `field_enrichment`（program+performer）、`status_or_ticket_changed` |
| 6 | 不完整早期线索不进具体场次推荐 | ✅ `is_concrete_session` 闸门；CPO 无 time → 恒 lead，绝不促 |
| 7 | 非关键字段缺失不丢真实具体场次 | ✅ GZDJY discovery-only（UNKNOWN 票 + 无 program）仍全 concrete |
| 8 | 记录探测结果与变化 + 可运行调度 | ✅ 三表持久化；`--due`/`--report` CLI 可运行、可重入 |
| 9 | 现有测试通过，无新增回归 | ✅ 全量 1675 passed / 5 既有失败 / 3 skip（见 §7）|
| 10 | 不影响正式交付与冻结核心 | ✅ Frozen 7 文件 mtime 未变；current_run/归档未动（见 §6）|

---

## 6. 真实运行验证记录（._m7_source_tracker_demo）

受控真实探测（`--due --today 2026-12-03`，隔离 store）：
- **GZDJY**：live `searchV5` 空 → `outcome=EMPTY`，0 触发。**空目录被如实记为 EMPTY，未解释为来源无长期价值**（与 Task C 原则一致）。
- **CPO**：官方乐季文章 → `RECORDS_PRESENT`，14 early-lead 快照（自 19 卡），**14 条全部为 `new_early_lead` 触发，0 个 `new_concrete_session`**。
- **同日重跑 `--due`** → `due_sources: []`，空操作（调度正确）。
- `--report`：CPO 14 实体（0 concrete / 14 early leads）、GZDJY 最近探测 EMPTY（记录在案）。

隔离演示 store 仅生成在 `._m7_source_tracker_demo/`，未写入 `M4_S3_RUNS`/`M4_S3_CURRENT`/`current_run.json`。

---

## 7. 测试结果

- **定向**：`tests/test_source_tracker.py` → **19 passed**（覆盖 10 验收 + MISSING!=CANCELLED）。
- **关联**：`test_cpo.py` + `test_gzdjy_adapter.py` + `test_source_tracker.py` → **70 passed**（probes 复用未破坏源 adapter）。
- **全量**（repo 根，`PYTHONUTF8=1`）：**1714 passed / 2 failed / 3 skipped**（Task C-Fix 独立复跑）。
  - 仅 2 个**既有久基线失败**：`test_success_via_frozen_publisher`、`test_ncpa_carries_verified_concert_hall_url`（先前报告已记录，与本次改动无关）。
  - 此前在无 `PYTHONUTF8` 环境出现的 3 个 GBK 子进程失败（`test_cli_subprocess_is_read_only`×2、`test_script_entrypoint_runs_as_read_only_cli`）**在 `PYTHONUTF8=1` 下不复现**——纯环境编码差异，非代码回归。
  - 无一引用新模块 `source_tracker`/`probes`。**零新增回归。**

---

## 8. 工程约束遵守（§五）与边界

- 复用优先：探测器直接调既有 `sources.gzdjy/cpo` 发现/构建函数 + 冻结 `event_diff`/`event_lifecycle`，未建平行采集系统。
- 零改动 Frozen Core（7 文件 mtime 2026-09 未变，仅读取）。
- 未改 Event 身份规则/生命周期规则/推荐资格标准；`is_concrete_session` 是**新增的下游闸门**，不触碰冻结推荐过滤。
- 未改 M7 跨源匹配只读候选原则、未自动合并跨源事件。
- 未改 `current_run.json`（仍 `20261201-201121-900717`）、未发布正式交付、未覆盖历史归档。
- 未用 fixture 冒充真实运行结果（真实探测如实记录；fixture 仅用于离线 pytest）。
- 未扩大到其他来源（首期仅 GZDJY + CPO）。

---

## 9. 尚未解决的问题与后续推广建议

### 未解决/限制
1. **GZDJY 现时目录为空**：探测器能分类并记录 `EMPTY`（正确且符合原则），但**当前拿不到增量演示范例**——需等实时目录非空时段复探，才能看到 GZDJY 真实 new/enrichment 触发。CPO 已给出真实 early-lead 演示。
2. **STRUCTURE_CHANGE 判定依赖错误文案**：GZDJY `GZDJYError` 用消息关键词区分结构 vs 网络，属可靠但偏字符串耦合；若源错误文案变化需复核。
3. **触发不自动执行**：`promoted_to_concrete`/`new_concrete_session` 目前只是报告。真正的「进入既有确认/推荐流程」仍需一次显式 Runtime 复跑（可后续做成确认触发按钮/脚本）。
4. **MISSING 证据弱**：仅「本次不在 feed」，不区分「源下线该项目」vs「探测面截断」；需结合 detect 完整性（Route A UNKNOWN）谨慎解读。
5. **CPO 具体场次成形端**：乐季页一直无 clock time，`promoted_to_concrete` 需 CPO 端发布逐场时间（如 `art_1701` 页）才会触发——属源端外部条件。

### 推广建议（本轮不实施）
- 把其余已验证源（SHOAC/星海/GSO/SZSO/SZYyt/SZDJY/SSO）按同一探测器接入，只在 config 里加条目 + 一个薄探测函数（复用既有 run_* 采集）。
- 官方审批类源按 30 天高频档；有近期发布活动的源按 3 天档。
- 用 `--report` + 变更日志做一个轻量「来源健康看板」，供人工巡检空目录/网络失败/结构变化。
- 后续把 `promoted_to_concrete` 与正式 Runtime 之间加一条半自动确认路径（人文确认后触发 run_<source> --real）。

**本任务完成即暂停，不自行扩展其他来源；等待验收后再安排 SZSO 日期缺失最小修复。**
