# P6-A Owner Review 补充验收：A1 真实来源运行 + A2 CONCRETE_EVENT 接口交接

- 日期：2026-12-12
- 前置：P6-A 原始交付 commit `06c1615`（本补充**不改动**其历史事实，另行记录验收证据）
- 范围：仅处理 Owner Review 待补项 **A1**（真实官方来源运行）与 **A2**（CONCRETE_EVENT 接口交接）；**不启动 P6-B/P6-C**，不改 Frozen Core / Event V1.1 / M4 / 正式 DB / `current_run`，不改现 HK Phil / TJYY8 独立运行方式

---

## A1：真实官方来源运行（Wu Promotion）

### 目标
使用现有 Wu Promotion 官方来源与已有 Adapter，执行一次**真实网络发现**（非 fixture），经 P6 Orchestrator 验证 P5 登记 / PROJECT_LEAD 进 P1 / 来源·身份·城市·window 规则 / 重复运行幂等。

### 真实运行方式
- 复用现有官方来源与 Adapter（未新增 Adapter）：`chordins_core/sources/wu_promotion.py`（`fetch_homepage` / `fetch_news_index` / `fetch_news` / `parse_homepage_windows`）+ `wu_project_lead.discover_project_feed`。
- 实际网络抓取（2026-12-12 实时）：首页 `http://wupromotion.com`（35,369 字节 → 20 个 Tour 窗口）+ 官方 `/en/news` 索引（18 条）→ 逐篇拉取 news 1440–1450 共 11 篇真实文章。
- 全部经 `scripts/run_p6_discovery_integration.py --mode real --sources wu` 进入 P6 Orchestrator（复用既有分发/持久化链路，无新增事实层）。

### 真实运行结果（A1-REAL-1 第一轮）

```
discovered inputs : 130
PROJECT_LEAD      : 82（多城拆分，20 个不同真实项目）
GENERAL_INFORMATION: 48（真实宣传/新闻框架条目，12 个不同身份）
discovery_results : 130    routed_events: 0
SUCCEEDED         : 130
P1 project_leads  : 20  （全部带真实 window，windowless=0）
```

**P5 登记 / P1 写入核对（按既有规则）：**

| 核对项 | 结果 |
|---|---|
| Discovery Result 写入 P5（持久化 discovery_results） | ✅ 130 条，稳定键 `(source,discovery_identity,kind,city)` |
| 合格的 PROJECT_LEAD 进入 P1 | ✅ 20 个真实巡演项目 `ProjectTrackerStore.upsert` 写入 P1 `project_leads` |
| 来源 / 身份 / 城市 / window | ✅ Web source=wu；identity=P1 project key（`wu:<group>@<window_start>`）；城市=per-city 成熟度；window=真实日期窗口 |
| 宣传/新闻条目不进 P1 | ✅ 12 个 `@nowindow` 身份（含 `Pre-sale Opens for Shenzhen Verbier Festival 2027!`、`Programme is Released!`、`Another Year for …`、`Exclusive Travels`、Berliner/Wiener 系列介绍等）→ GENERAL_INFORMATION，P1 无 `@nowindow` 行 |
| 重复运行幂等 | ✅ 重跑 A1-REAL-2：P1 仍 20、discovery_results 仍 130（零新增） |

**P1 真实项目样本（window 均真实）：** `wu:Kirill Gerstein@2026-09-16`（09-16..09-27）、`wu:Jan Lisiecki@2026-12-04`（12-04..12-13）、`wu:Jan Vogler@2026-12-03`（12-03..12-14）、`wu:Eifman Ballet of St. Petersburg 2026@2026-12-01`（12-01..12-19）、`wu:Budapest Festival Orchestra 2026@2026-03-27`、`wu:Fazil Say@2026-10-21` 等。

**诚实边界（A1-4）**：Wu Promotion 官方来源可达，出现了**符合条件的真实新样本**（上述 20 个项目），A1 验收成立；未放宽分类或生命周期规则。说明：真实 feed 中部分新闻/宣传条目未绑定到 Tour 窗口且无确认 stop，按既定 GENERAL_INFORMATION 规则分类（不强行进 P1），这与 P1 对"无窗口 announcement"的保守语义一致。

### 实际运行证据
真实运行输出见本报告 §A1 运行结果；DB 快照产物在临时验收目录（P1 `project_leads`、persistent `discovery_results`/`discovery_process`）。网络抓取所用 URL 与 Adapter 均来自既有 `wu_promotion`，无新增爬虫。

---

## A2：CONCRETE_EVENT 接口交接

### 目标
证明 P6 的 CONCRETE_EVENT 路由结果（`routed_events`）中的具体场次能够被现有 Event Pipeline **实际接收**（接口交接 + 输入兼容），不写正式 Event DB / 不改 Event V1.1 / 不改现有来源脚本。

### 先检查：现有 Event Pipeline 真实入口 / 输入结构 / 调用方式

| 项 | 实际情况 |
|---|---|
| 真实入口 | 各具体来源 run 脚本：`scripts/run_hkphil.py`、`scripts/run_tjyy8.py`（R2/R1-E 既有实现，未改动） |
| 输入结构 | 来源 Adapter 发现 → 逐 session 构建 Event：`hkphil.build_session_event(card, session)` / `tjyy8.build_session_event(detail, session)`（内部走 frozen `build_event`） |
| 调用方式 | `discover()` → 逐 session 构建 → past-date gate → `audit_log.start/.append_event/.finish` → `sqlite_store.rebuild` |
| 具体场次身份 | hkphil：`(card.slug, session.date_iso)`；tjyy8：`(detail.id, session.date_text)` |

**关键诚实结论**：现有 Event Pipeline **不读** `routed_events` —— 它独立重跑同一来源的发现并逐 session 构建 Event。因此 P6-A 的 `routed_events`（`discovery_key / event_ref / city`）是**路由/协调登记**，不是该管线的直接输入。接口交接的证明 = **身份对应 + 输入兼容**（见下），而非"管线直接消费该表"。

### 验证结果（真实 + 测试）

1. **身份对应**（routed ref ↔ 管线 session 输入 1:1）—— 真实 hkphil 83 场经 P6 路由为 CONCRETE_EVENT，`routed_events` 78 条；**每条 `event_ref`（`slug#date_iso`）都能回溯到真实 `(card.slug, session.date_iso)`**，回溯失败 = 0（测试 `test_routed_ref_maps_to_pipeline_session_input`）。
2. **输入兼容**（routed 场次可用管线同名 frozen builder 内存构建）—— 抽样 20 个 routed 场次，用 `hkphil.build_session_event`（与 `run_hkphil.py` 同款 frozen 构建）**在内存中构建成 Event**，均非空且 `event_date` / `source_url` 可解析；**未写正式 Event DB、未改 M4**（测试 `test_routed_stop_builds_into_pipeline_event_in_memory`）。
3. **身份一致性**（P6 路由身份 == 管线构建身份）—— `map_hkphil_stop.discovery_identity == f"{slug}#{date_iso}"`，kind=concrete_stop, city=香港（测试 `test_offline_vs_pipeline_identity_consistency`）。

### 真实运行结果（A2 hkphil，`--mode real --sources hkphil`）

```
discovered inputs : 83   CONCRETE_EVENT: 83
discovery_results : 78   routed_events (握手): 78   SUCCEEDED: 78
routed refs 回溯失败 = 0
```

### 差异与最小适配方案（诚实标注）

- **差异**：现有 Event Pipeline 逐 session 从来源重建 Event，输入是来源 session 身份；它**不消费** `routed_events` 表。P6-A 的 `routed_events` 是协调/路由登记。
- **最小适配方案（未实施，供 Owner 决策）**：若日后要让 Event Pipeline **直接消费**路由登记，最小做法 = 给 `run_hkphil.py`/`run_tjyy8.py` 增加一个**可选**的"场次身份清单"入口参数（`--include-sessions <slug#date,...>` 或等价过滤），让管线只对被路由的 session 构建 Event。这是对现有脚本的**增量、可选**改造；因授权书明确"不改变现有来源脚本运行流程"，本任务**未实施**，仅在报告给出方案。当前身份的 1:1 对应已验证兼容，无需改管线即可证明"路由结果可被现有管线接收"。

---

## 修改文件与测试

### 修改/新增文件（仅完成 A1/A2 必需）

| 文件 | 说明 |
|---|---|
| `scripts/run_p6_discovery_integration.py` | 扩展 `_collect_real`：真实采集 wu（复用 `wu_promotion`）/hkphil；新增 `--sources` 参数；移除"REAL 需网络"占位 |
| `tests/test_discovery_integration_p6_a2_handoff.py` | 新增：A2 接口交接三测试（身份对应 / 输入兼容内存构建 / 身份一致性） |
| `docs/verification/P6A_OWNER_REVIEW_A1A2_ACCEPTANCE_20261212.md` | 新增：本补充验收报告 |

未改动既有：Frozen Core、P1–P5、Event V1.1、M4、`sqlite_store`、`current_run`、`run_hkphil.py`、`run_tjyy8.py`、正式 DB、原始 P6-A 报告。

### 专项测试结果

```
tests/test_discovery_integration_p6.py               (原 14 项)              PASS
tests/test_discovery_integration_p6_real.py          (原 6 项)              PASS
tests/test_discovery_integration_p6_a2_handoff.py    (新增 3 项)            PASS
合计 23 passed
```

（按任务要求，不重复全量测试；本次改动仅触及 driver 与新测试，既有 P6-A 测试全套重跑以确认无回归。）

### Git commit / 工作区状态

- 提交：见下方 Git 操作；工作区仅本次 A1/A2 相关文件 + 原始他人未追踪的 `ARCHITECTURE_IMPLEMENTATION_PLAN_20261211.md`（未触碰）。
- 未推送 / 未移动正式交付指针 / 未改 `current_run`。

---

## 尚存限制

- **A1 真实性**：Wu Promotion 官方来源在本次环境可达并产生真实样本，A1 成立；但真实样本为**单一时点快照**，其 `observation_window` 计为 1（如实，未宣称两窗覆盖）。
- **A2 差异**：现有 Event Pipeline 逐 source 重建，不直接消费 `routed_events`；接口交接以"身份 1:1 对应 + 输入兼容内存构建"证明；直接消费需 Owner 决策的最小适配（session 清单参数）本任务未实施。
- 本次真实运行及产物留在临时验收目录；如需入库归档（如真实样本 JSON 快照），可另行提交，但不改任何正式数据。
